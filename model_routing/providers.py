"""Model providers: a scripted fake for tests and an OpenAI-compatible HTTP client."""

from __future__ import annotations

import http.client
import json
import math
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Protocol, Tuple
from .tasks import _shown


@dataclass(frozen=True)
class Completion:
    """A model response with its billed token counts.

    ``cached_input_tokens`` and ``cache_write_tokens`` are the input tokens the provider says the
    call read from its prompt cache and wrote to it, each counted inside ``input_tokens``; ``None``
    means it did not say, unknown and never 0 (DESIGN 6 v1.589). The executor checks them, and from v1.937
    ``input_tokens`` and ``output_tokens`` too (DESIGN 7 v1.937).
    """

    text: str
    input_tokens: int
    output_tokens: int
    cached_input_tokens: Optional[int] = None
    cache_write_tokens: Optional[int] = None


class ProviderError(Exception):
    """A failure that a fallback should handle: timeout, rate limit, 5xx, bad response.

    ``status`` is the HTTP status code when the failure was an HTTP error,
    else ``None``. ``retry_after`` is the seconds the provider asked the caller to wait
    before its next request, a float of at least 0, or ``None`` when it named none; any
    value but ``None`` or an int or a float (never a bool) of at least 0 that is finite as
    a float raises ``ValueError`` (DESIGN 6 v1.810).
    """

    def __init__(self, message: str = "", status: Optional[int] = None, *,
                 retry_after: Optional[float] = None):
        super().__init__(message)
        self.status = status
        seconds = None if retry_after is None else _seconds(retry_after)
        if retry_after is not None and seconds is None:
            try:
                shown = repr(retry_after)
            except Exception:  # an int with more digits than repr() writes (3.11 and later), or a repr that raises
                shown = f"a value of type {type(retry_after).__name__} whose repr raised"
            raise ValueError(f"retry_after must be None or a finite number of seconds of at least 0, "
                             f"got {shown}")
        self.retry_after = seconds


def _seconds(value) -> Optional[float]:
    """``value`` as a float of at least 0 when it is an int or a float, never a bool, finite as a
    float, else ``None``; ``-0.0`` gives ``0.0`` (DESIGN 6 v1.810)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        seconds = float(value)
    except OverflowError:
        return None
    if not math.isfinite(seconds) or seconds < 0:
        return None
    return seconds + 0.0


class Provider(Protocol):
    """Anything that can complete a chat for a model ID.

    A provider that serves a route with provider options also takes them as the keyword
    ``options``; the executor passes it only on such a route (DESIGN 6 and 7 v1.574).
    """

    def complete(self, model_id: str, messages: List[dict], timeout_s: float) -> Completion:
        """Return a completion or raise :class:`ProviderError`."""
        ...


class FakeProvider:
    """A provider driven by a script of per-model callables.

    Exceptions raised by a script callable propagate unchanged; a model ID
    missing from the script raises :class:`ProviderError`. ``calls`` records
    ``(model_id, messages)`` in call order, and ``call_options`` each call's
    ``options``: ``None`` when it passed none, else a deep copy (DESIGN 6 v1.574). A ``script`` that is no
    mapping of ``str`` to callables raises ``ValueError`` when the fake is built, naming the type it holds; the
    script is kept as given, so an entry added to it later is not checked (DESIGN 6 v1.1189).
    """

    def __init__(self, script: Dict[str, Callable[[List[dict]], Completion]]):
        _check_script(script)  # DESIGN 6 v1.1189
        self.script = script
        self.calls: List[Tuple[str, List[dict]]] = []
        self.call_options: List[Optional[dict]] = []

    def complete(self, model_id: str, messages: List[dict], timeout_s: float, *,
                 options: Optional[Mapping] = None) -> Completion:
        """Record the call and return ``script[model_id](messages)``."""
        self.calls.append((model_id, messages))
        self.call_options.append(None if options is None else deepcopy(options))
        if model_id not in self.script:
            raise ProviderError(f"no scripted response for model {_shown(model_id)}")
        return self.script[model_id](messages)


def _check_script(script) -> None:
    """Refuse a ``FakeProvider`` script that is no mapping of ``str`` to callables (DESIGN 6 v1.1189)."""
    if not isinstance(script, Mapping):
        raise ValueError(f"script must be a mapping of str to callables, got {type(script).__name__}")
    for model_id, respond in script.items():
        if not isinstance(model_id, str):
            raise ValueError(f"script must map str to callables, got a key of type {type(model_id).__name__}")
        if not callable(respond):
            raise ValueError(f"script must map str to callables, got a value of type {type(respond).__name__} "
                             f"for model {_shown(model_id)}")


def _check_arguments(api_key_env, model_map, opener, clock) -> None:
    """Refuse an ``OpenAICompatibleProvider`` argument of the wrong type, in the signature's order, naming the
    argument and a type alone, never a value, which may be a key (DESIGN 6 v1.1189)."""
    if not isinstance(api_key_env, str):
        raise ValueError(f"api_key_env must be a str naming an environment variable, "
                         f"got {type(api_key_env).__name__}")
    if model_map is not None:
        if not isinstance(model_map, Mapping):
            raise ValueError(f"model_map must be None or a mapping of non-empty str to non-empty str, "
                             f"got {type(model_map).__name__}")
        for key, value in model_map.items():
            for part, item in (("key", key), ("value", value)):
                if not isinstance(item, str):
                    raise ValueError(f"model_map must map non-empty str to non-empty str, got a {part} of "
                                     f"type {type(item).__name__}")
                if not item:
                    raise ValueError(f"model_map must map non-empty str to non-empty str, got an empty {part}")
    if opener is not None and not callable(opener):
        raise ValueError(f"opener must be None or callable, got {type(opener).__name__}")
    if not callable(clock):
        raise ValueError(f"clock must be callable, got {type(clock).__name__}")


class OpenAICompatibleProvider:
    """A client for any endpoint that implements ``POST /chat/completions``.

    ``model_map`` maps registry IDs to the endpoint's model IDs (unmapped IDs
    are sent as is). The API key is read from ``api_key_env`` at call time;
    when that variable is unset no Authorization header is sent, which suits
    local servers. ``opener`` defaults to ``urllib.request.urlopen`` and
    exists so tests never touch the network.

    ``base_url`` must be an http or https URL with a host, else the
    constructor raises ``ValueError`` (the message never echoes the URL).
    Error messages show every URL as ``scheme://host[:port]/path`` and replace
    the API key, the base URL password and every base URL query parameter
    value of at least 8 characters with ``[redacted]``, in any letter case and
    in each percent-encoded form the base URL writes them (DESIGN 6 v1.881).

    ``clock``, keyword-only, returns the seconds :meth:`complete` reads a ``time_left_s`` against
    (DESIGN 6 v1.879).

    After ``base_url``, the constructor refuses with ``ValueError``, naming the argument and a type and never a
    value, an ``api_key_env`` that is no ``str`` (an empty one names a variable never set), a ``model_map``
    that is not None and no mapping of non-empty ``str`` to non-empty ``str``, an ``opener`` that is not None
    and not callable, and a ``clock`` that is not callable (DESIGN 6 v1.1189).
    """

    def __init__(self, base_url: str, api_key_env: str = "OPENAI_API_KEY",
                 model_map: Optional[Dict[str, str]] = None,
                 opener: Optional[Callable] = None, *,
                 clock: Callable[[], float] = time.monotonic):
        _validate_base_url(base_url)
        _check_arguments(api_key_env, model_map, opener, clock)  # DESIGN 6 v1.1189
        self.base_url = base_url
        self.api_key_env = api_key_env
        self.model_map = dict(model_map or {})
        self.opener = opener
        self.clock = clock

    @property
    def url(self) -> str:
        """The full chat completions URL, with any base_url query kept after the path."""
        head, _, query = self.base_url.split("#", 1)[0].partition("?")
        return head.rstrip("/") + "/chat/completions" + (f"?{query}" if query else "")

    @property
    def display_url(self) -> str:
        """The chat completions URL without userinfo, query string or fragment."""
        return _strip_url(self.base_url).rstrip("/") + "/chat/completions"

    def _secrets(self, key: str) -> List[str]:
        parts = urllib.parse.urlsplit(self.base_url)
        password = parts.password or ""
        secrets = [key, password, urllib.parse.unquote(password)]
        raw = [piece.partition("=")[2] for piece in parts.query.split("&")]
        decoded = [value for _, value in
                   urllib.parse.parse_qsl(parts.query, keep_blank_values=True)]
        secrets += [value for value in raw + decoded if len(value) >= MIN_QUERY_SECRET_CHARS]
        secrets = [x for x in secrets if x]
        # DESIGN 6 v1.881: each span of the base URL that percent-decodes to a value is redacted too
        return secrets + [span for x in secrets for span in _encoded_spans(self.base_url, x)]

    def _clean(self, text: str, key: str) -> str:
        return _redact_values(_strip_urls(text), self._secrets(key))

    def complete(self, model_id: str, messages: List[dict], timeout_s: float, *,
                 options: Optional[Mapping] = None, time_left_s: Optional[float] = None) -> Completion:
        """POST the messages and parse the first choice and the token usage.

        ``usage.prompt_tokens_details.cached_tokens`` is the completion's ``cached_input_tokens``,
        ``None`` when absent or null; a malformed one, or one above ``prompt_tokens``, is a bad
        response. The usage object reports no cache write, so ``cache_write_tokens`` is ``None``
        (DESIGN 6 v1.589).

        Every :class:`ProviderError` raised here has the API key value
        replaced with ``[redacted]``, in any letter case and in each percent-encoded
        form the base URL writes it (DESIGN 6 v1.881), shows URLs without userinfo,
        query string or fragment, and carries no exception chain.
        ``timeout_s`` bounds each blocking socket operation, not the total call.
        ``options`` (a variant's provider options, DESIGN 6 v1.574) follow ``model`` and
        ``messages`` in the body; options that are not a mapping, or that hold a key of
        ``RESERVED_OPTIONS``, raise ``ValueError`` before any request, naming no value.
        ``time_left_s``, None or a finite number above 0 (else ``ValueError`` after the options
        checks, naming only its type), is the seconds the call may take on ``clock``: with one the
        opener's timeout is at most it, the body is read in chunks by ``read1`` when the response
        has it, else ``read``, and once the time since the clock's read before the opener reaches it
        no further chunk is read and :class:`ProviderError` is raised; without one no clock is read
        and the body is read by one ``read()`` (DESIGN 6 v1.879). A body cut short of its length
        gives the ``IncompleteRead`` failure with a time left as without (DESIGN 6 v1.882).
        An ``HTTPError`` from the opener or a read is closed once its ``ProviderError`` is built (DESIGN 6 v1.1152),
        whatever its body read gave; a ``close`` that raises an ``Exception`` is ignored.
        """
        request_body = {"model": self.model_map.get(model_id, model_id), "messages": messages}
        if options is not None:
            if not isinstance(options, Mapping):
                raise ValueError(f"options must be None or a mapping, got {type(options).__name__}")
            refused = [key for key in options if key in RESERVED_OPTIONS]
            if refused:
                raise ValueError(f"option {_shown(refused[0])} is refused: the adapter sets model and "
                                 f"messages and reads one JSON response, not a stream")
            request_body.update(options)
        left = None if time_left_s is None else _time_left(time_left_s)  # DESIGN 6 v1.879
        body = json.dumps(request_body).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        key = os.environ.get(self.api_key_env) or ""
        if key:
            headers["Authorization"] = f"Bearer {key}"
        request = urllib.request.Request(self.url, data=body, headers=headers, method="POST")
        opener = self.opener if self.opener is not None else urllib.request.urlopen
        failure: Optional[ProviderError] = None
        stopped = None  # DESIGN 6 v1.879: the body bytes read when the time left ran out, else None
        try:
            if left is None:
                response = opener(request, timeout=timeout_s)
            else:
                start = self.clock()
                response = opener(request, timeout=min(timeout_s, left))
            try:
                if left is None:
                    payload = response.read()
                else:
                    payload, stopped = _read_in_time(response, self.clock, start, left)
            finally:
                close = getattr(response, "close", None)
                if close is not None:
                    close()
        except urllib.error.HTTPError as exc:
            try:
                snippet = _redacted_prefix(_read_body(exc), self._secrets(key), BODY_SNIPPET_CHARS)
                failure = ProviderError(
                    self._clean(f"request to {self.display_url} failed: HTTPError {exc.code}: "
                                + _describe(exc.reason) + (f": {snippet}" if snippet else ""), key),
                    status=exc.code, retry_after=_retry_after(exc))
            finally:
                _close_error(exc)  # DESIGN 6 v1.1152: its body is the HTTP response, closed once read
        except ProviderError as exc:
            failure = ProviderError(self._clean(_describe(exc, type(exc).__name__), key),
                                    status=getattr(exc, "status", None),
                                    retry_after=_seconds(getattr(exc, "retry_after", None)))
        except Exception as exc:
            failure = ProviderError(self._clean(f"request to {self.display_url} failed: "
                                                + _name_and_detail(exc), key))
        if failure is None and stopped is not None:
            failure = ProviderError(self._clean(f"request to {self.display_url} ran out of its time left of "
                                                f"{_shown(left)} s after {stopped} body bytes", key))
        if failure is not None:
            raise failure from None
        try:
            data = json.loads(payload)
            text = data["choices"][0]["message"]["content"]
            usage = data["usage"]
            input_tokens = usage["prompt_tokens"]
            output_tokens = usage["completion_tokens"]
            shape_ok = isinstance(text, str) and _is_count(input_tokens) \
                and _is_count(output_tokens)
            details = usage.get("prompt_tokens_details")
            cached = None
            if details is not None:  # DESIGN 6 v1.589: absent or null is unknown
                if isinstance(details, dict):
                    cached = details.get("cached_tokens")
                    if cached is not None and shape_ok:
                        shape_ok = _is_count(cached) and cached <= input_tokens
                else:
                    shape_ok = False
        except Exception as exc:
            failure = ProviderError(self._clean(f"unparseable response from {self.display_url}: "
                                                + _name_and_detail(exc), key))
        else:
            if not shape_ok:
                failure = ProviderError(self._clean(f"unexpected response shape from {self.display_url}",
                                                    key))  # DESIGN 6 v1.880
        if failure is not None:
            raise failure from None
        return Completion(text, input_tokens, output_tokens, cached)


BODY_SNIPPET_CHARS = 200
# DESIGN 6 v1.879: the most a chunk read of a body with a time left asks for
BODY_CHUNK_BYTES = 65_536
# DESIGN 6 v1.574: the body keys the adapter sets, and `stream`, which it does not read
RESERVED_OPTIONS = ("model", "messages", "stream")
REDACTED = "[redacted]"
# Shorter base_url query values (v=1, beta=true) cannot carry a credential.
MIN_QUERY_SECRET_CHARS = 8


def _time_left(value) -> float:
    """``time_left_s`` as a float above 0, else ``ValueError`` naming only its type (DESIGN 6 v1.879)."""
    seconds = _seconds(value)
    if seconds is None or seconds == 0:
        raise ValueError(f"time_left_s must be None or a finite number of seconds above 0, "
                         f"got a value of type {type(value).__name__}")
    return seconds


def _read_in_time(response, clock: Callable[[], float], start: float, left: float):
    """The body and None, or None and the bytes read once ``clock`` reaches ``start + left``: the clock is read once
    the opener has returned and after each chunk that is not empty, each chunk by ``read1`` when the response has it,
    else ``read``, of at most ``BODY_CHUNK_BYTES`` (DESIGN 6 v1.879). An empty chunk while the response's ``length``
    is an int above 0, a body cut short of its ``Content-Length``, raises the ``IncompleteRead`` v1.878's one
    ``read()`` raises for it (DESIGN 6 v1.882)."""
    read = getattr(response, "read1", None)
    if read is None:
        read = response.read
    chunks: List[bytes] = []
    size = 0
    if clock() - start >= left:
        return None, size
    while True:
        chunk = read(BODY_CHUNK_BYTES)
        if not chunk:
            owed = getattr(response, "length", None)
            if _is_count(owed) and owed > 0:  # DESIGN 6 v1.882: the bytes still owed when the socket closed
                raise http.client.IncompleteRead(b"".join(chunks), owed)
            return b"".join(chunks), None
        chunks.append(chunk)
        size += len(chunk)
        if clock() - start >= left:
            return None, size


def _retry_after(error: "urllib.error.HTTPError") -> Optional[float]:
    """The seconds of an HTTP error's one ``Retry-After`` field when it is RFC 9110's delay-seconds
    (``delay-seconds = 1*DIGIT``), its spaces and tabs at both ends trimmed, else ``None``:
    absent or sent more than once, empty, an HTTP-date or any other text, too large for a float,
    or headers that are missing or raise when read (DESIGN 6 v1.810)."""
    try:
        headers = error.headers
        if headers is None:
            return None
        get_all = getattr(headers, "get_all", None)
        if get_all is not None:  # an http.client.HTTPMessage, which matches the name in any case
            values = list(get_all("Retry-After") or ())
        else:
            value = headers.get("Retry-After")
            values = [] if value is None else [value]
    except Exception:
        return None
    if len(values) != 1 or not isinstance(values[0], str):
        return None
    text = values[0].strip(" \t")
    if not text or not text.isascii() or not text.isdigit():
        return None
    try:
        return _seconds(int(text))
    except ValueError:  # more digits than int() reads from a str (3.11 and later)
        return None


def _close_error(error: "urllib.error.HTTPError") -> None:
    """Close ``error`` once its body and fields are read, ignoring a ``close`` that raises an ``Exception``.

    DESIGN 6 v1.1152: an ``HTTPError`` left open is closed by the garbage collector, which Python 3.14 does with
    ``ResourceWarning: Implicitly cleaning up <HTTPError ...>``. Another ``BaseException`` from ``close`` propagates.
    """
    try:
        error.close()
    except Exception:
        pass


def _read_body(error: "urllib.error.HTTPError") -> str:
    try:
        raw = error.read()
    except Exception:
        return ""
    if not raw:
        return ""
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace")
    return str(raw)


def _secret_pattern(secrets: List[str]) -> "Optional[re.Pattern[str]]":
    """Return a pattern of the secrets in any letter case, longest first, else None (DESIGN 6 v1.881).

    Each secret is matched as ``re.IGNORECASE`` matches it and as ``str.lower()`` writes it,
    the form ``urllib.parse`` gives a host in."""
    forms = set()
    for value in secrets:
        if value:
            forms.update((value, value.lower()))
    if not forms:
        return None
    ordered = sorted(forms, key=lambda x: (-len(x), x))
    return re.compile("|".join(re.escape(x) for x in ordered), re.IGNORECASE)


def _redacted_prefix(text: str, secrets: List[str], limit: int) -> str:
    """Return the first ``limit`` characters of ``text`` with every secret occurrence
    that starts inside them replaced whole, so no partial secret survives the cut."""
    pattern = _secret_pattern(secrets)
    out = []
    i = 0
    while i < min(limit, len(text)):
        found = pattern.match(text, i) if pattern is not None else None
        if found:
            out.append(REDACTED)
            i = found.end()
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


_URL_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9+.\-]*://[^\s'\"<>`]+")
_TRAILING = ".,;:!?)]}"


def _validate_base_url(base_url: object) -> None:
    ok = False
    if isinstance(base_url, str):
        try:
            parts = urllib.parse.urlsplit(base_url)
            parts.port
            ok = parts.scheme in ("http", "https") and bool(parts.hostname)
        except ValueError:
            ok = False
    if not ok:
        raise ValueError("base_url must be an http or https URL with a host") from None


def _strip_url(url: str) -> str:
    """Return ``url`` as ``scheme://host[:port]/path``."""
    scheme = url.split("://", 1)[0]
    try:
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname or ""
        port = parts.port
    except ValueError:
        return f"{scheme}://{REDACTED}"
    if ":" in host:
        host = f"[{host}]"
    netloc = host + (f":{port}" if port is not None else "")
    return f"{parts.scheme}://{netloc}{parts.path}"


def _strip_urls(text: str) -> str:
    def rewrite(match: "re.Match[str]") -> str:
        token = match.group(0)
        stripped = token.rstrip(_TRAILING)
        return _strip_url(stripped) + token[len(stripped):]
    return _URL_TOKEN.sub(rewrite, text)


def _redact_values(text: str, secrets: List[str]) -> str:
    pattern = _secret_pattern(secrets)  # DESIGN 6 v1.881: in any letter case
    return text if pattern is None else pattern.sub(REDACTED, text)


_ESCAPE = re.compile(r"%[0-9A-Fa-f]{2}")


def _encoded_spans(url: str, value: str) -> List[str]:
    """Return each span of ``url`` that starts and ends outside its percent escapes, read from the left
    as ``urllib.parse.unquote`` reads them, holds at least one and decodes, as UTF-8, to ``value``, ASCII letters
    compared in either case (DESIGN 6 v1.881)."""
    if "%" not in url:
        return []
    try:
        target = value.encode("utf-8").lower()
    except UnicodeEncodeError:
        return []
    data = bytearray()
    raw_at = {}  # the offset in ``url`` of each decoded byte offset that starts a character or an escape
    i = 0
    while i < len(url):
        raw_at[len(data)] = i
        if _ESCAPE.match(url, i):
            data.append(int(url[i + 1:i + 3], 16))
            i += 3
        else:
            data += url[i].encode("utf-8", "surrogatepass")
            i += 1
    raw_at[len(data)] = len(url)
    decoded = bytes(data).lower()
    spans = []
    at = decoded.find(target)
    while at != -1:
        end = at + len(target)
        if at in raw_at and end in raw_at:
            span = url[raw_at[at]:raw_at[end]]
            if _ESCAPE.search(span):
                spans.append(span)
        at = decoded.find(target, at + 1)
    return spans


def _describe(value: object, fallback: str = "") -> str:
    """Return ``str(value)``, or ``fallback`` when formatting it raises."""
    try:
        text = str(value)
    except Exception:
        return fallback
    return text if isinstance(text, str) else fallback


def _name_and_detail(exc: BaseException) -> str:
    """Return ``Class: detail``, or only the class name when the detail cannot be formatted."""
    name = type(exc).__name__
    try:
        detail = str(exc)
    except Exception:
        return name
    return f"{name}: {detail}"


def _is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0
