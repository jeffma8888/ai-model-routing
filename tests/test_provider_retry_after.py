"""DESIGN 6 v1.810 (row BUDGET3, part BUDGET3a): a `ProviderError` carries the retry time a provider names.

`ProviderError` takes a keyword-only `retry_after`, None or an int or a float (never a bool) of at least 0 that is
finite as a float, kept as a float; `OpenAICompatibleProvider` sets it from an `HTTPError`'s one `Retry-After` field
when the field is RFC 9110's delay-seconds (`delay-seconds = 1*DIGIT`), and reads None for an HTTP-date, a
repeated field or any other value. Nothing reads it yet: the message, `status` and the executor's attempts and
records keep their bytes.
"""

import http.client
import io
import json
import math
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError

import pytest
from model_routing import AllModelsFailed, Executor, FakeProvider, Monitor, OpenAICompatibleProvider, ProviderError
from model_routing import Registry, Router, Stats

ROOT = Path(__file__).resolve().parents[1]
URL = "https://example.org/v1/chat/completions"
MESSAGES = [{"role": "user", "content": "Judge this fictional answer."}]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tests inject an opener, never the network")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


def failure(error):
    """The `ProviderError` the adapter raises when its opener raises ``error``."""
    def opener(request, timeout):
        raise error
    provider = OpenAICompatibleProvider("https://example.org/v1", opener=opener)
    with pytest.raises(ProviderError) as caught:
        provider.complete("fiction/a", MESSAGES, 1)
    return caught.value


def headers(*values, name="Retry-After"):
    """An `http.client.HTTPMessage`, as urllib gives, with one field per value (assignment appends)."""
    message = http.client.HTTPMessage()
    for value in values:
        message[name] = value
    return message


def http_error(code, hdrs, body=b"slow down"):
    return HTTPError(URL, code, "too many requests", hdrs, io.BytesIO(body))


# the constructor

def test_retry_after_is_none_unless_given():
    assert ProviderError().retry_after is None
    assert ProviderError("busy").retry_after is None
    assert ProviderError("busy", 429).retry_after is None
    assert ProviderError("busy", status=429, retry_after=None).retry_after is None


@pytest.mark.parametrize("value, kept", [
    (0, 0.0), (30, 30.0), (1.5, 1.5), (0.0, 0.0), (2 ** 53, 9007199254740992.0), (10 ** 300, 1e300),
])
def test_retry_after_is_kept_as_a_float(value, kept):
    error = ProviderError("busy", status=429, retry_after=value)
    assert type(error.retry_after) is float and error.retry_after == kept


def test_negative_zero_is_kept_as_zero():
    error = ProviderError("busy", retry_after=-0.0)
    assert error.retry_after == 0.0 and math.copysign(1.0, error.retry_after) == 1.0


@pytest.mark.parametrize("value", [
    -1, -0.001, math.inf, -math.inf, math.nan, True, False, "30", b"30", [30], Decimal("30"), 10 ** 400,
])
def test_retry_after_refuses_any_other_value(value):
    with pytest.raises(ValueError, match="retry_after"):
        ProviderError("busy", status=429, retry_after=value)


class Unshowable:
    def __repr__(self):
        raise RuntimeError("no repr")


def test_a_refused_value_whose_repr_raises_is_named_by_its_type():  # review iter-711 nit 1
    with pytest.raises(ValueError, match="^retry_after must be None or a finite number of seconds of at least 0, "
                                         "got a value of type Unshowable whose repr raised$"):
        ProviderError("busy", retry_after=Unshowable())


def test_retry_after_is_keyword_only():
    with pytest.raises(TypeError):
        ProviderError("busy", 429, 30)


def test_message_status_and_args_keep_their_bytes():
    plain, timed = ProviderError("busy", status=429), ProviderError("busy", status=429, retry_after=30)
    assert (str(timed), repr(timed), timed.args, timed.status) == (str(plain), repr(plain), plain.args, plain.status)
    assert timed.args == ("busy",)


# the adapter

@pytest.mark.parametrize("value, seconds", [
    ("120", 120.0), ("0", 0.0), ("007", 7.0), (" 7 ", 7.0), ("\t7\t", 7.0), ("9" * 300, float("9" * 300)),
])
def test_delay_seconds_are_read(value, seconds):
    error = failure(http_error(429, headers(value)))
    assert type(error.retry_after) is float and error.retry_after == seconds
    assert error.status == 429


@pytest.mark.parametrize("value", [
    "Fri, 31 Dec 1999 23:59:59 GMT", "1.5", "-1", "+5", "", "   ", "1e3", "12 s", "12s", "0x10", "1_000",
    "\u0661", "\u00b2", "\uff11", "9" * 400, "9" * 5000,
])
def test_any_other_value_is_read_as_none(value):
    error = failure(http_error(429, headers(value)))
    assert error.retry_after is None and error.status == 429


def test_absent_field_and_absent_headers_are_none():
    assert failure(http_error(429, headers())).retry_after is None
    assert failure(http_error(429, {})).retry_after is None
    assert failure(http_error(429, None)).retry_after is None


def test_a_repeated_field_is_none():
    assert failure(http_error(429, headers("30", "30"))).retry_after is None
    assert failure(http_error(429, headers("30", "60"))).retry_after is None


def test_the_name_matches_in_any_case_and_a_mapping_is_read_by_get():
    assert failure(http_error(429, headers("30", name="retry-after"))).retry_after == 30.0
    assert failure(http_error(429, headers("30", name="RETRY-AFTER"))).retry_after == 30.0
    assert failure(http_error(429, {"Retry-After": "45"})).retry_after == 45.0
    assert failure(http_error(429, {"Retry-After": 45})).retry_after is None  # no str (review iter-711 nit 3)


class Raising:
    def get_all(self, name, failobj=None):
        raise RuntimeError("headers unreadable")


def test_headers_that_raise_give_none_and_the_same_error():
    raising, plain = failure(http_error(429, Raising())), failure(http_error(429, headers()))
    assert raising.retry_after is None
    assert (str(raising), raising.status) == (str(plain), plain.status)


@pytest.mark.parametrize("code", [429, 503, 500, 400])
def test_the_field_is_read_on_any_status_and_changes_no_text(code):
    timed, plain = failure(http_error(code, headers("120"))), failure(http_error(code, headers()))
    assert timed.retry_after == 120.0 and plain.retry_after is None
    assert (str(timed), timed.status, timed.args) == (str(plain), plain.status, plain.args)
    assert timed.status == code and str(code) in str(timed)


class Bad(ProviderError):
    pass


def test_an_opener_s_provider_error_keeps_a_valid_retry_after():
    kept = failure(ProviderError("busy", status=429, retry_after=12))
    assert kept.retry_after == 12.0 and kept.status == 429
    assert failure(ProviderError("busy", status=429)).retry_after is None
    bad = Bad("busy", status=429)
    bad.retry_after = "soon"
    assert failure(bad).retry_after is None
    nan = Bad("busy")
    nan.retry_after = math.nan
    assert failure(nan).retry_after is None


@pytest.mark.parametrize("error", [TimeoutError("timeout"), OSError("connection closed")])
def test_any_other_failure_gives_none(error):
    assert failure(error).retry_after is None


# nothing reads it yet

def run(tmp_path, model_factory, task_factory, error):
    registry = Registry([model_factory("fiction/amber"), model_factory("fiction/basalt")])
    stats = Stats()
    stats.add("judge", "fiction/amber", 100, 100)
    stats.add("judge", "fiction/basalt", 100, 100)
    router = Router(registry, {"judge": task_factory(max_fallbacks=1)}, stats)

    def fail(messages):
        raise error

    provider = FakeProvider({"fiction/amber": fail, "fiction/basalt": fail})
    path = tmp_path / f"calls-{error.retry_after}.jsonl"
    executor = Executor(router, provider, monitor=Monitor(path), clock=lambda: 0.0,
                        now=lambda: "2026-12-05T00:00:00Z", id_factory=lambda: "fiction-call")
    with pytest.raises(AllModelsFailed) as caught:
        executor.call("judge", MESSAGES)
    return caught.value.attempts, path.read_text(encoding="utf-8"), provider.calls


def test_executor_attempts_and_records_keep_their_bytes(tmp_path, model_factory, task_factory):
    timed = run(tmp_path, model_factory, task_factory, ProviderError("busy", status=429, retry_after=30))
    plain = run(tmp_path, model_factory, task_factory, ProviderError("busy", status=429))
    assert timed == plain
    assert len(timed[0]) == 2 and [json.loads(x)["error"] for x in timed[1].splitlines()] == ["ProviderError: busy"] * 2


# the spec

def test_design_6_states_v1_810():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    six = design[design.index("## 6. Providers"):design.index("## 7. ")]
    lines = six.rstrip("\n").split("\n")
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.810 retry time (row BUDGET3, part BUDGET3a): ")]
    # v1.879's four lines (row DEADLINE1c1), v1.880's two (row REDACT1), v1.881's two (row REDACT2), v1.882's
    # two (row T128), v1.883's two (row T129) and v1.889's one (row DOC79) follow it
    # one further from the end of 6 from v1.937 (row REC5), whose item ends it
    # five further from the end of 6 from v1.1152 (row RW2), whose five lines follow v1.881's Tests item
    # five further from the end of 6 from v1.1184 (row RW3), whose five lines follow v1.1152's Tests item
    # six further from the end of 6 from v1.1189 (row PROV1), whose six lines follow v1.1184's Tests item
    assert len(at) == 1 and at[0] == len(lines) - 34
    assert lines[at[0] - 1].startswith("  - Not in this version: the delegation costs of 13.2 read no measured cache")
    bullet = "\n".join(lines[at[0]:])
    assert bullet.isascii()
    for words in ("`ProviderError(message=\"\", status=None, *, retry_after=None)`",
                  "https://www.rfc-editor.org/rfc/rfc9110#field.retry-after", "`delay-seconds = 1*DIGIT`",
                  "https://www.rfc-editor.org/rfc/rfc6585#section-4", "sent more than once, or is no str, ",
                  "  - Not in this version: an HTTP-date is read as `None`",
                  "  - Tests (tests/test_provider_retry_after.py): "):
        assert words in bullet, words


def test_changelog_line_v1_810():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").split("\n")
    line = [x for x in changelog if x.startswith("- v1.810 (")]
    assert len(line) == 1
    assert line[0].startswith("- v1.810 (2026-12-05): spec, code and tests (6, row BUDGET3, part BUDGET3a). ")
    assert line[0].isascii() and len(line[0].encode("utf-8")) <= 600
