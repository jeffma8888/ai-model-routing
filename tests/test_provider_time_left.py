"""DESIGN 6 v1.879 (row DEADLINE1c, part DEADLINE1c1): the OpenAI-compatible provider stops at a time left.

`OpenAICompatibleProvider` takes a keyword-only `clock` and its `complete` a `time_left_s`, None or an int or a float
(never a bool) above 0 that is finite as a float. With one the adapter reads its clock right before the opener, gives
the opener `min(timeout_s, time_left_s)` as its timeout, reads the body in chunks of at most `BODY_CHUNK_BYTES` by the
response's `read1` when it has one, else its `read`, reads the clock once the opener returns and after each chunk that
is not empty, and raises `ProviderError` once the time since its first read reaches the time left. Without one the
adapter is v1.878's: no clock read, `timeout_s` as is, one `read()`. The executor passed no time left until v1.884
(row DEADLINE1c2, tests/test_executor_time_left.py), and passes none on a call without a deadline.
"""

import http.client
import inspect
import io
import json
import math
import time
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError

import pytest
from model_routing import Executor, FakeProvider, OpenAICompatibleProvider, ProviderError, Registry, Router, Stats
from model_routing import providers

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://example.org/v1"
URL = "https://example.org/v1/chat/completions"
MESSAGES = [{"role": "user", "content": "Judge this fictional answer."}]
BODY = json.dumps({"choices": [{"message": {"content": "fine"}}],
                   "usage": {"prompt_tokens": 3, "completion_tokens": 2}}).encode("utf-8")
PIECES = [BODY[:20], BODY[20:40], BODY[40:60], BODY[60:]]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tests inject an opener, never the network")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


class Clock:
    """A fake clock: ``now`` moves only when a test or a response moves it; ``reads`` counts the calls."""

    def __init__(self, now=0.0):
        self.now, self.reads = now, 0

    def __call__(self):
        self.reads += 1
        return self.now


def no_clock():
    raise AssertionError("the clock is read only with a time left")


class Plain:
    """A response with ``read`` alone, whose body arrives in ``pieces``; each read moves ``clock`` by ``step``."""

    def __init__(self, pieces, clock=None, step=0.0, error=None):
        self.pieces, self.clock, self.step, self.error = list(pieces), clock, step, error
        self.reads, self.closed = [], 0

    def _next(self, method, n):
        self.reads.append((method, n))
        if self.error is not None:
            raise self.error
        if self.clock is not None:
            self.clock.now += self.step
        return self.pieces.pop(0) if self.pieces else b""

    def read(self, *args):
        if not args:  # v1.878's one read: the whole body
            self.reads.append(("read", None))
            if self.error is not None:
                raise self.error
            whole, self.pieces = b"".join(self.pieces), []
            return whole
        return self._next("read", args[0])

    def close(self):
        self.closed += 1


class Chunked(Plain):
    """A response that also has ``read1``, as an ``http.client.HTTPResponse`` has."""

    def read1(self, n):
        return self._next("read1", n)


def adapter(response, clock=None, timeouts=None, opener_step=0.0):
    def opener(request, timeout):
        if timeouts is not None:
            timeouts.append(timeout)
        if clock is not None:
            clock.now += opener_step
        return response
    if clock is None:
        return OpenAICompatibleProvider(BASE, opener=opener)
    return OpenAICompatibleProvider(BASE, opener=opener, clock=clock)


def stopped(provider, left, timeout_s=30):
    with pytest.raises(ProviderError) as caught:
        provider.complete("fiction/a", MESSAGES, timeout_s, time_left_s=left)
    return caught.value


# a body past its time left

def test_a_body_whose_chunks_arrive_past_the_time_left_is_stopped():
    clock = Clock()
    response = Chunked(PIECES, clock, step=1.0)
    error = stopped(adapter(response, clock), 2.5)
    read = len(PIECES[0]) + len(PIECES[1]) + len(PIECES[2])
    assert str(error) == f"request to {URL} ran out of its time left of 2.5 s after {read} body bytes"
    assert error.status is None and error.retry_after is None
    assert error.__cause__ is None and error.__suppress_context__ is True
    assert response.reads == [("read1", providers.BODY_CHUNK_BYTES)] * 3  # no read after the time left
    assert response.closed == 1 and len(response.pieces) == 1
    assert clock.reads == 5  # before the opener, once it returns, after each of the three chunks


def test_the_time_left_reached_when_the_opener_returns_reads_no_body():
    clock = Clock()
    response = Chunked(PIECES, clock, step=1.0)
    error = stopped(adapter(response, clock, opener_step=2.0), 2)
    assert str(error) == f"request to {URL} ran out of its time left of 2.0 s after 0 body bytes"
    assert response.reads == [] and response.closed == 1 and clock.reads == 2


def test_a_chunk_that_ends_at_the_time_left_stops_the_read():
    clock = Clock()
    response = Chunked(PIECES, clock, step=1.0)
    error = stopped(adapter(response, clock), 1.0)
    assert str(error).endswith(f"after {len(PIECES[0])} body bytes") and len(response.reads) == 1



def test_the_api_key_is_redacted_from_the_time_left_message(monkeypatch):
    # review iter-793 should-fix 3: the message is cleaned as every v1.1 message is, so a key in the path never shows
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-in-path")
    clock = Clock()
    response = Chunked(PIECES, clock, step=1.0)
    provider = OpenAICompatibleProvider("https://example.org/fake-key-in-path/v1",
                                        opener=lambda request, timeout: response, clock=clock)
    error = stopped(provider, 2.5)
    assert str(error) == ("request to https://example.org/[redacted]/v1/chat/completions ran out of its time left "
                          "of 2.5 s after 60 body bytes")
    assert "fake-key-in-path" not in str(error) and "fake-key-in-path" not in repr(error)


# a body read in time

def test_a_body_read_in_time_gives_the_completion_of_one_read():
    clock = Clock()
    response = Chunked(PIECES, clock, step=0.5)
    got = adapter(response, clock).complete("fiction/a", MESSAGES, 30, time_left_s=10.0)
    plain = adapter(Plain(PIECES)).complete("fiction/a", MESSAGES, 30)
    assert got == plain and got.text == "fine" and (got.input_tokens, got.output_tokens) == (3, 2)
    assert response.reads == [("read1", providers.BODY_CHUNK_BYTES)] * 5  # four chunks, then the empty one
    assert response.closed == 1 and clock.reads == 6  # no read after the empty chunk


def test_read_is_used_with_the_chunk_size_when_the_response_has_no_read1():
    clock = Clock()
    response = Plain(PIECES, clock, step=0.5)
    got = adapter(response, clock).complete("fiction/a", MESSAGES, 30, time_left_s=10)
    assert got.text == "fine" and response.reads == [("read", 65_536)] * 5
    assert providers.BODY_CHUNK_BYTES == 65_536


def test_read1_comes_before_read():
    response = Chunked(PIECES, Clock(), step=0.0)
    adapter(response, Clock()).complete("fiction/a", MESSAGES, 30, time_left_s=1)
    assert {method for method, _ in response.reads} == {"read1"}


@pytest.mark.parametrize("timeout_s, left, given", [(30, 2.5, 2.5), (1, 5, 1), (2.0, 2, 2.0), (0.5, 0.25, 0.25)])
def test_the_opener_gets_the_smaller_of_timeout_s_and_the_time_left(timeout_s, left, given):
    timeouts = []
    adapter(Chunked(PIECES), Clock(), timeouts).complete("fiction/a", MESSAGES, timeout_s, time_left_s=left)
    assert timeouts == [given]


@pytest.mark.parametrize("value", [1, 0.001, 2 ** 53, 1e300, 5e-324])
def test_accepted_time_left_values(value):
    got = adapter(Chunked(PIECES), Clock()).complete("fiction/a", MESSAGES, 30, time_left_s=value)
    assert got.text == "fine"


# refused values

@pytest.mark.parametrize("value", [
    0, 0.0, -0.0, -1, -0.5, math.nan, math.inf, -math.inf, True, False, "1", b"1", [1], Decimal("1"), 10 ** 400,
], ids=["0", "0.0", "-0.0", "-1", "-0.5", "nan", "inf", "-inf", "True", "False", "str", "bytes", "list",
        "Decimal", "10**400"])
def test_a_refused_time_left_raises_value_error_before_any_request_or_clock_read(value):
    response = Chunked(PIECES)
    timeouts = []
    provider = OpenAICompatibleProvider(BASE, opener=lambda request, timeout: timeouts.append(timeout) or response,
                                        clock=no_clock)
    with pytest.raises(ValueError) as caught:
        provider.complete("fiction/a", MESSAGES, 30, time_left_s=value)
    assert str(caught.value) == ("time_left_s must be None or a finite number of seconds above 0, "
                                 f"got a value of type {type(value).__name__}")
    assert timeouts == [] and response.reads == []


def test_the_options_are_checked_before_the_time_left():
    provider = OpenAICompatibleProvider(BASE, opener=lambda request, timeout: Chunked(PIECES), clock=no_clock)
    with pytest.raises(ValueError) as caught:
        provider.complete("fiction/a", MESSAGES, 30, options={"stream": True}, time_left_s=0)
    assert str(caught.value).startswith("option 'stream' is refused")


# v1.878's failures with a time left

def failure(opener, **kwargs):
    with pytest.raises(ProviderError) as caught:
        OpenAICompatibleProvider(BASE, opener=opener, clock=Clock()).complete("fiction/a", MESSAGES, 30, **kwargs)
    return caught.value


def test_an_http_error_with_a_time_left_is_the_v1_878_failure():
    def opener(request, timeout):
        headers = http.client.HTTPMessage()
        headers["Retry-After"] = "7"
        raise HTTPError(URL, 429, "too many requests", headers, io.BytesIO(b"slow down"))
    timed, plain = failure(opener, time_left_s=5.0), failure(opener)
    assert (str(timed), timed.status, timed.retry_after) == (str(plain), plain.status, plain.retry_after)
    assert timed.status == 429 and timed.retry_after == 7.0


def test_a_chunk_read_failure_is_the_v1_878_failure():
    def opener(request, timeout):
        return Chunked(PIECES, error=TimeoutError("timed out"))
    timed, plain = failure(opener, time_left_s=5.0), failure(opener)
    assert str(timed) == str(plain) == f"request to {URL} failed: TimeoutError: timed out"


def test_a_bad_body_read_in_time_is_the_v1_878_bad_response():
    def opener(request, timeout):
        return Chunked([b"not ", b"json"])
    timed, plain = failure(opener, time_left_s=5.0), failure(opener)
    assert str(timed) == str(plain) and str(timed).startswith(f"unparseable response from {URL}: ")


# without a time left: v1.878's adapter

@pytest.mark.parametrize("kwargs", [{}, {"time_left_s": None}])
def test_without_a_time_left_the_clock_is_never_read_and_the_body_is_read_once(kwargs):
    response = Chunked(PIECES)
    timeouts = []
    timeout_s = 12.5
    provider = OpenAICompatibleProvider(BASE, opener=lambda request, timeout: timeouts.append(timeout) or response,
                                        clock=no_clock)
    got = provider.complete("fiction/a", MESSAGES, timeout_s, **kwargs)
    assert got.text == "fine" and response.reads == [("read", None)] and response.closed == 1
    assert len(timeouts) == 1 and timeouts[0] is timeout_s


def test_the_clock_is_keyword_only_and_defaults_to_the_monotonic_clock():
    parameter = inspect.signature(OpenAICompatibleProvider).parameters["clock"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY and parameter.default is time.monotonic
    assert list(inspect.signature(OpenAICompatibleProvider).parameters) == [
        "base_url", "api_key_env", "model_map", "opener", "clock"]
    assert OpenAICompatibleProvider(BASE).clock is time.monotonic
    with pytest.raises(TypeError):
        OpenAICompatibleProvider(BASE, "OPENAI_API_KEY", None, None, time.monotonic)


def test_complete_takes_time_left_s_as_a_keyword_and_the_others_keep_their_signatures():
    parameter = inspect.signature(OpenAICompatibleProvider.complete).parameters["time_left_s"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY and parameter.default is None
    assert "time_left_s" in OpenAICompatibleProvider.complete.__doc__
    assert list(inspect.signature(providers.Provider.complete).parameters) == [
        "self", "model_id", "messages", "timeout_s"]
    assert "time_left_s" not in inspect.signature(FakeProvider.complete).parameters


# a real http.client.HTTPResponse

class Trickle(io.RawIOBase):
    """A socket stream whose bytes arrive one piece per read, each read moving ``clock`` by one second."""

    def __init__(self, pieces, clock):
        self.pieces, self.clock, self.reads = list(pieces), clock, 0

    def readable(self):
        return True

    def readinto(self, buffer):
        self.reads += 1
        self.clock.now += 1.0
        if not self.pieces:
            return 0
        piece = self.pieces.pop(0)
        buffer[:len(piece)] = piece
        return len(piece)


class Socket:
    def __init__(self, stream):
        self.stream = stream

    def makefile(self, mode, *args, **kwargs):
        assert mode == "rb"
        return io.BufferedReader(self.stream)


def real_opener(stream):
    def opener(request, timeout):
        response = http.client.HTTPResponse(Socket(stream))
        response.begin()  # the status line and headers: the first piece
        return response
    return opener


HEAD = (b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
        + str(len(BODY)).encode("ascii") + b"\r\n\r\n")


def test_a_real_http_response_is_read_as_its_pieces_arrive():
    clock = Clock()
    stream = Trickle([HEAD] + PIECES[:3], clock)
    provider = OpenAICompatibleProvider(BASE, opener=real_opener(stream), clock=clock)
    error = stopped(provider, 2.5)
    assert str(error) == (f"request to {URL} ran out of its time left of 2.5 s after "
                          f"{len(PIECES[0]) + len(PIECES[1])} body bytes")  # header at 1 s, pieces at 2 and 3 s
    assert stream.reads == 3 and stream.pieces == [PIECES[2]]


def test_a_real_http_response_read_in_time_gives_the_completion():
    clock = Clock()
    stream = Trickle([HEAD] + PIECES, clock)
    got = OpenAICompatibleProvider(BASE, opener=real_opener(stream), clock=clock).complete(
        "fiction/a", MESSAGES, 30, time_left_s=60)
    assert got.text == "fine" and stream.reads == 5 and stream.pieces == []  # no read past the length


# the executor passes no time left without a deadline

def test_the_executor_passes_no_time_left_without_a_deadline(model_factory, task_factory):
    # named test_the_executor_passes_no_time_left_yet, with a deadline_s of 100.0, until v1.884 (row DEADLINE1c2),
    # from which a call with a deadline passes one (tests/test_executor_time_left.py)
    registry = Registry([model_factory("fiction/amber")])
    stats = Stats()
    stats.add("judge", "fiction/amber", 100, 100)
    router = Router(registry, {"judge": task_factory(max_fallbacks=0)}, stats)
    response, timeouts = Chunked(PIECES), []
    provider = OpenAICompatibleProvider(BASE, opener=lambda request, timeout: timeouts.append(timeout) or response,
                                        clock=no_clock)
    executor = Executor(router, provider, clock=lambda: 0.0, now=lambda: "2026-12-09T00:00:00Z",
                        id_factory=lambda: "fiction-call")
    result = executor.call("judge", MESSAGES)
    assert result.text == "fine" and response.reads == [("read", None)] and timeouts == [60.0]


# the spec

def test_design_6_states_v1_879_before_v1_880():
    # from v1.889 (row DOC79), whose bullet ends DESIGN 6, each line here is one further from the end
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    six = design[design.index("## 6. Providers"):design.index("## 7. ")].rstrip("\n").split("\n")
    # v1.880 (row REDACT1) adds its two lines after these four, v1.881 (row REDACT2) two more, v1.882
    # (row T128) two more and v1.883 (row T129) two more
    # one further from the end of 6 from v1.937 (row REC5), whose item ends it
    # five further from the end of 6 from v1.1152 (row RW2), whose five lines follow v1.881's Tests item
    # five further from the end of 6 from v1.1184 (row RW3), whose five lines follow v1.1152's Tests item
    # six further from the end of 6 from v1.1189 (row PROV1), whose six lines follow v1.1184's Tests item
    assert six[-30].startswith("- v1.879 time left (row DEADLINE1c, part DEADLINE1c1): `OpenAICompatibleProvider` "
                              "takes a keyword-only `clock: Callable[[], float] = time.monotonic` after `opener`")
    assert six[-29].startswith("  - Any failure of the opener or of a chunk read, an `HTTPError` among them, ")
    assert six[-28].startswith("  - Not in this version: the executor passes no time left, ")
    assert six[-27].startswith("  - Tests (tests/test_provider_time_left.py): ")
    assert six[-26].startswith("- v1.880 shape message redacted (row REDACT1, ")
    bullet = "\n".join(six[-30:-26])
    assert bullet.isascii() and "\u2013" not in bullet and "\u2014" not in bullet
    for words in ("the keyword `time_left_s=None`", "naming its type and never its value",
                  "passes the opener `min(timeout_s, time_left_s)` as `timeout`",
                  "`BODY_CHUNK_BYTES` (65,536), by the response's `read1` when it has one",
                  "else by its `read`, until a chunk is empty",
                  "once the opener returns and after each chunk that is not empty",
                  "`request to <url> ran out of its time left of <seconds> s after <n> body bytes`",
                  "redacted by v1.1's rules as every message is, `status` and `retry_after` None",
                  "it never reads its clock, passes `timeout_s` as is and reads "
                  "the body by one `read()`", "`Provider` and `FakeProvider` are unchanged", "row DEADLINE1c2"):
        assert bullet.count(words) == 1, words


def test_the_changelog_holds_v1_879_before_v1_880_and_the_status_line_no_longer_does():
    # named test_the_changelog_holds_v1_879_before_v1_880_and_the_status_line_names_it until v1.884
    # (row DEADLINE1c2), whose clause pushed v1.879's off
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-319].startswith("- v1.879 (2026-12-09): spec, code and tests (6, row DEADLINE1c, part "
                                    "DEADLINE1c1). `OpenAICompatibleProvider` takes a keyword-only `clock`")
    assert changelog[-320].startswith("- v1.878 (2026-12-09): ")
    assert len(changelog[-319].encode("utf-8")) <= 600 and changelog[-319].isascii()
    status = (ROOT / "DESIGN.md").read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1197, 2027-01-01 (v1.1197, ")  # the newest version leads (each version moves this pin)
    # v1.879's clause ended the line from v1.883 (row T129) until v1.884 (row DEADLINE1c2) pushed it off; the
    # oldest clause kept ends it (v1.891's at v1.895, row T134), which the end pin below names
    assert "(row DEADLINE1c1)" not in status and "; v1.879, " not in status and "`time_left_s`, past which" not in status
    assert status.endswith("every call `policy_excluded` (row REG2); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "(row DEADLINE1b2)" not in status and status.isascii()
