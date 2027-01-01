"""DESIGN 6 v1.881 (row REDACT2, review iter-794 nit 3): every form of a redacted value is redacted.

`OpenAICompatibleProvider.complete` replaces each value v1.1 redacts, the API key, the base URL password and each base
URL query value of at least 8 characters, in any letter case, and each span of the base URL that percent-decodes to
one, in every message it raises. Every message shows a URL with its host lower-cased and its path as written, so a key
in the host in another case, or percent-encoded in the path, showed until v1.880. A message holding no such form keeps
v1.880's bytes.
"""

import io
import itertools
import json
import random
import re
import urllib.error
import urllib.parse
from pathlib import Path

import pytest
from model_routing import (AllModelsFailed, Completion, Executor, OpenAICompatibleProvider, ProviderError, Registry,
                           Router, Stats)
from model_routing import providers

ROOT = Path(__file__).resolve().parents[1]
MESSAGES = [{"role": "user", "content": "Judge this fictional answer."}]
GOOD = {"choices": [{"message": {"content": "fine"}}], "usage": {"prompt_tokens": 3, "completion_tokens": 2}}
SHAPE = {"choices": [{"message": {"content": None}}], "usage": {"prompt_tokens": 3, "completion_tokens": 2}}
UNPARSEABLE = ("JSONDecodeError: Expecting property name enclosed in double quotes: line 1 column 2 (char 1)")
HOST_URL = "https://[redacted].example.org/v1/chat/completions"
PATH_URL = "https://example.org/[redacted]/v1/chat/completions"
# (base URL, key, the URL a message shows, the forms that must not show, compared lower-cased)
CASES = {
    "key in the host": ("https://Fake-Key-Host.example.org/v1", "Fake-Key-Host", HOST_URL, ["fake-key-host"]),
    "key in the host upper": ("https://FAKE-KEY-HOST.example.org/v1", "Fake-Key-Host", HOST_URL, ["fake-key-host"]),
    "key encoded in the path": ("https://example.org/a%2Fb/v1", "a/b", PATH_URL, ["a/b", "a%2fb"]),
    "key encoded in lower hex": ("https://example.org/fake%2fkey%2B1/v1", "fake/key+1", PATH_URL,
                                 ["fake/key+1", "fake%2fkey%2b1"]),
    "key encoded in another case": ("https://example.org/FAKE%2FKEY%2b1/v1", "fake/key+1", PATH_URL,
                                    ["fake/key+1", "fake%2fkey%2b1"]),
    "key encoded in the host": ("https://Fake%2Fkey.example.org/v1", "fake/KEY", HOST_URL, ["fake/key", "fake%2fkey"]),
}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tests inject an opener, never the network")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


def serving(body):
    def opener(request, timeout):
        return io.BytesIO(body)
    return opener


def http_error(body=b"upstream down"):
    def opener(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 502, "Bad Gateway", {}, io.BytesIO(body))
    return opener


def failing(request, timeout):
    raise OSError("boom")


# each message kind: (opener, needs a time left, the message for a shown URL)
KINDS = {
    "http error": (http_error(), False, "request to {url} failed: HTTPError 502: Bad Gateway: upstream down"),
    "opener failure": (failing, False, "request to {url} failed: OSError: boom"),
    "time left": (serving(json.dumps(GOOD).encode("utf-8")), True,
                  "request to {url} ran out of its time left of 5.0 s after 0 body bytes"),
    "unparseable": (serving(b"{nope"), False, "unparseable response from {url}: " + UNPARSEABLE),
    "shape": (serving(json.dumps(SHAPE).encode("utf-8")), False, "unexpected response shape from {url}"),
}


def raised(base, opener, time_left_s=None, clock=None):
    provider = OpenAICompatibleProvider(base, opener=opener, clock=clock or (lambda: 0.0))
    with pytest.raises(ProviderError) as caught:
        if time_left_s is None:
            provider.complete("fiction/amber", MESSAGES, 30)
        else:
            provider.complete("fiction/amber", MESSAGES, 30, time_left_s=time_left_s)
    return caught.value


def kind_error(base, kind, time_left_s):
    opener, needs_time, _ = KINDS[kind]
    if needs_time:
        reads = iter([0.0, 10.0])
        return raised(base, opener, 5.0, lambda: next(reads))
    return raised(base, opener, time_left_s)


def assert_clean(error, *forms):
    for form in forms:
        for text in (str(error), repr(error), str(error.args)):
            assert form.lower() not in text.lower(), (form, text)
    assert error.__cause__ is None and error.__suppress_context__


KIND_RUNS = [(kind, left) for kind in sorted(KINDS) for left in ([5.0] if KINDS[kind][1] else [None, 5.0])]


# a key in the host in another case, or percent-encoded in the path, in every message kind

@pytest.mark.parametrize("kind, time_left_s", KIND_RUNS)
@pytest.mark.parametrize("case", sorted(CASES))
def test_a_key_in_another_form_is_redacted_from_every_message(monkeypatch, case, kind, time_left_s):
    base, key, url, forms = CASES[case]
    monkeypatch.setenv("OPENAI_API_KEY", key)
    error = kind_error(base, kind, time_left_s)
    assert str(error) == KINDS[kind][2].format(url=url)
    assert_clean(error, key, *forms)


def test_the_two_forms_of_the_review_show_redacted(monkeypatch):
    # review iter-794 nit 3: v1.880 gave these two URLs with the key in them
    monkeypatch.setenv("OPENAI_API_KEY", "Fake-Key-Host")
    error = raised("https://Fake-Key-Host.example.org/v1", failing)
    assert str(error) == f"request to {HOST_URL} failed: OSError: boom"
    monkeypatch.setenv("OPENAI_API_KEY", "a/b")
    error = raised("https://example.org/a%2Fb/v1", failing)
    assert str(error) == f"request to {PATH_URL} failed: OSError: boom"


# the password and a query value, in each form

@pytest.mark.parametrize("base, url, forms", [
    ("https://user:" + "Fake-Pass" + "@Fake-Pass.example.org/v1", HOST_URL, ["fake-pass"]),
    ("https://user:" + "fake%2Fpass" + "@example.org/fake%2F%70ass/v1", PATH_URL, ["fake/pass", "fake%2f%70ass"]),
    ("https://Tenant-Fake1234.example.org/v1?token=Tenant-Fake1234", HOST_URL, ["tenant-fake1234"]),
    ("https://example.org/tenant%2Dfake1234/v1?token=tenant-fake1234", PATH_URL,
     ["tenant-fake1234", "tenant%2dfake1234"]),
    ("https://example.org/TENANT%2fFAKE1234/v1?token=tenant%2Ffake1234", PATH_URL, ["tenant/fake1234"])])
@pytest.mark.parametrize("kind", ["http error", "shape"])
def test_the_password_and_a_query_value_in_another_form_are_redacted(base, url, forms, kind):
    error = kind_error(base, kind, None)
    assert str(error) == KINDS[kind][2].format(url=url)
    assert_clean(error, *forms)


def test_a_short_query_value_is_still_kept_in_every_form():
    # v1.1: a query value under 8 characters is never redacted, nor is a span that decodes to it
    error = raised("https://example.org/V%31/beta?v=v1", failing)
    assert str(error) == "request to https://example.org/V%31/beta/chat/completions failed: OSError: boom"


# the body's 200-character cut never ends inside a value in another case

def test_a_key_in_another_case_across_the_body_cut_is_redacted_whole(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "Fake-Key-Host")
    body = ("x" * 195 + "FAKE-KEY-HOST tail").encode("utf-8")
    error = raised("https://example.org/v1", http_error(body))
    assert str(error) == ("request to https://example.org/v1/chat/completions failed: HTTPError 502: Bad Gateway: "
                          + "x" * 195 + "[redacted]")
    assert_clean(error, "fake-key-host", "fake-")


def test_an_encoded_key_across_the_body_cut_is_redacted_whole(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fake/key+1")
    body = ("y" * 190 + "fake%2Fkey%2B1 tail").encode("utf-8")
    error = raised("https://example.org/fake%2Fkey%2B1/v1", http_error(body))
    assert str(error) == f"request to {PATH_URL} failed: HTTPError 502: Bad Gateway: " + "y" * 190 + "[redacted]"


# the spans found, set beside a search of every span

def every_span(url, value):
    """Each span of ``url`` from and to a point outside its escapes, holding one, whose decoded bytes are ``value``'s
    in either ASCII case, found by reading every span."""
    escapes = [m.span() for m in re.finditer("%[0-9A-Fa-f]{2}", url)]
    inside = {k for a, b in escapes for k in range(a + 1, b)}
    points = [k for k in range(len(url) + 1) if k not in inside]
    target = value.encode("utf-8").lower()
    found = set()
    for i, j in itertools.combinations(points, 2):
        span = url[i:j]
        if re.search("%[0-9A-Fa-f]{2}", span) and urllib.parse.unquote(span).encode("utf-8").lower() == target:
            found.add(span)
    return found


@pytest.mark.parametrize("seed", range(40))
def test_the_spans_found_are_those_of_a_search_of_every_span(seed):
    rng = random.Random(seed)
    alphabet = ["a", "A", "b", "/", "%", "2", "F", "f", "%2F", "%2f", "%41", "%61", "%C3%A9", "\u00e9", "%C3", "x"]
    for _ in range(25):
        url = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 14)))
        value = rng.choice(["a/b", "A", "ab", "/", "\u00e9", "a\u00e9", "%2F", "b/", "x%"])
        got = providers._encoded_spans(url, value)
        assert set(got) == every_span(url, value), (url, value)
        for span in got:
            assert re.search("%[0-9A-Fa-f]{2}", span) and urllib.parse.unquote(span).lower() == value.lower()


@pytest.mark.parametrize("url, value, spans", [
    ("%%41", "A", ["%41"]),
    ("%4%41", "a", ["%41"]),
    ("x/%C3%A9/y", "\u00e9", ["%C3%A9"]),
    ("x/\u00e9/%C3%A9", "\u00e9", ["%C3%A9"]),
    ("%2F%41", "FA", []),
    ("%2F%41", "/a", ["%2F%41"]),
    ("%C3%89", "\u00e9", []),
    ("%41%41", "A", ["%41", "%41"])])
def test_the_span_rule_on_hand_examples(url, value, spans):
    # review iter-795 nit 1: the rule pinned without the search of every span; a span never starts inside an escape
    # (`F%41` is no span of `%2F%41`), and only ASCII letters compare in either case (`%C3%89` is no span of `\u00e9`)
    assert providers._encoded_spans(url, value) == spans


def test_no_span_without_a_percent_sign_or_for_a_key_utf_8_cannot_hold():
    assert providers._encoded_spans("https://example.org/a/b/v1", "a/b") == []
    assert providers._encoded_spans("https://example.org/%ED%A0%80/v1", "\ud800") == []
    assert providers._encoded_spans("https://example.org/a%2Fb/a%2fb/v1", "A/B") == ["a%2Fb", "a%2fb"]


# a message holding no such form keeps v1.880's bytes

@pytest.mark.parametrize("base, url", [
    ("https://example.org/v1", "https://example.org/v1/chat/completions"),
    ("https://EXAMPLE.org:443/v1/", "https://example.org:443/v1/chat/completions"),
    ("https://[2001:db8::1]:8443/v1", "https://[2001:db8::1]:8443/v1/chat/completions"),
    ("http://example.org", "http://example.org/chat/completions"),
    ("https://user:" + "fake-pass-word" + "@example.org/v1?v=1#frag", "https://example.org/v1/chat/completions"),
    ("https://example.org/a%20b/Fake%2Dkey/v1", "https://example.org/a%20b/Fake%2Dkey/v1/chat/completions"),
    ("https://Example.org/v1?token=tenant-fake1234", "https://example.org/v1/chat/completions")])
@pytest.mark.parametrize("kind, time_left_s", KIND_RUNS)
def test_without_such_a_form_every_message_keeps_its_bytes(monkeypatch, base, url, kind, time_left_s):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-elsewhere")
    error = kind_error(base, kind, time_left_s)
    assert str(error) == KINDS[kind][2].format(url=url)


def test_a_good_completion_and_the_request_keep_their_bytes(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "Fake-Key-Host")
    seen = []

    def opener(request, timeout):
        seen.append((request.full_url, request.get_header("Authorization"), request.data, timeout))
        return io.BytesIO(json.dumps(GOOD).encode("utf-8"))

    provider = OpenAICompatibleProvider("https://Fake-Key-Host.example.org/a%2Fb/v1?v=1", opener=opener)
    assert provider.complete("fiction/amber", MESSAGES, 30) == Completion("fine", 3, 2)
    assert seen == [("https://Fake-Key-Host.example.org/a%2Fb/v1/chat/completions?v=1", "Bearer Fake-Key-Host",
                     json.dumps({"model": "fiction/amber", "messages": MESSAGES}).encode("utf-8"), 30)]
    assert provider.display_url == "https://fake-key-host.example.org/a%2Fb/v1/chat/completions"


# the executor's attempt error is built from the message

def test_the_executor_attempt_error_is_cleaned_with_the_message(monkeypatch, model_factory, task_factory):
    monkeypatch.setenv("OPENAI_API_KEY", "Fake-Key-Host")
    registry = Registry([model_factory("fiction/amber")])
    stats = Stats()
    stats.add("judge", "fiction/amber", 100, 100)
    router = Router(registry, {"judge": task_factory(max_fallbacks=0)}, stats)
    provider = OpenAICompatibleProvider("https://Fake-Key-Host.example.org/v1", opener=failing)
    executor = Executor(router, provider, clock=lambda: 0.0, now=lambda: "2026-12-09T00:00:00Z",
                        id_factory=lambda: "fiction-call")
    with pytest.raises(AllModelsFailed) as caught:
        executor.call("judge", MESSAGES)
    (attempt,) = caught.value.attempts
    assert attempt.outcome == "error"
    assert attempt.error == f"ProviderError: request to {HOST_URL} failed: OSError: boom"
    assert "fake-key-host" not in str(caught.value).lower() and "fake-key-host" not in repr(caught.value).lower()


# the spec

def test_design_6_states_v1_881_before_v1_882():
    # from v1.889 (row DOC79), whose bullet ends DESIGN 6, each line here is one further from the end
    # named test_design_6_ends_with_v1_881 until v1.882 (row T128), whose two lines follow these two, and v1.883
    # (row T129) adds two more
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    six = design[design.index("## 6. Providers"):design.index("## 7. ")].rstrip("\n").split("\n")
    # one further from the end of 6 from v1.937 (row REC5), whose item ends it
    # five further from the end of 6 from v1.1152 (row RW2), whose five lines follow v1.881's Tests item
    # five further from the end of 6 from v1.1184 (row RW3), whose five lines follow v1.1152's Tests item
    # six further from the end of 6 from v1.1189 (row PROV1), whose six lines follow v1.1184's Tests item
    assert six[-24].startswith("- v1.881 every form of a redacted value (row REDACT2, review iter-794 nit 3): "
                              "`OpenAICompatibleProvider.complete` replaces each value v1.1 redacts")
    assert six[-23].startswith("  - Tests (tests/test_provider_case_redaction.py): ")
    assert six[-25].startswith("  - Tests (tests/test_provider_shape_redaction.py): ")
    assert six[-22].startswith("- v1.1152 an `HTTPError` closed once read (row RW2; ")  # from v1.1152 (row RW2)
    assert six[-6].startswith("- v1.882 a body cut short (row T128, ")
    assert six[-4].startswith("- v1.883 what one chunk read may wait for (row T129, ")
    bullet = "\n".join(six[-24:-22])
    assert bullet.isascii() and "\u2013" not in bullet and "\u2014" not in bullet
    for words in ("the API key, the base URL password in both its forms and each base URL query value of at least 8 "
                  "characters in both its forms, with `[redacted]` in any letter case, matched as `re.IGNORECASE` "
                  "matches it and as `str.lower()` writes it",
                  "each span of `base_url` that starts and ends outside its percent escapes",
                  "read from the left as `urllib.parse.unquote` reads them",
                  "decodes, as UTF-8, to one of those values, ASCII letters compared in either case",
                  "with the host lower-cased up to any `%`, as `urllib.parse` gives it, and the path as written",
                  "a key `Fake-Key-Host` in the base URL's host showed as `fake-key-host`",
                  "a key `a/b` written `a%2Fb` in its path showed as `a%2Fb`",
                  "this is a fix of v1.1's contract, numbered v1.881 as every change here is",
                  "whose first 200 characters of the body still never end inside a value",
                  "A message in which no such value occurs in another letter case or as such a span keeps v1.880's "
                  "bytes", "Not covered: a value written as the base URL's port"):
        assert bullet.count(words) == 1, words


def test_the_changelog_holds_v1_881_before_v1_882_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_ends_the_status_line until v1.886 (row DOC78), whose clause pushed v1.881's off
    # named ..._and_its_clause_comes_second until v1.885 (row DOC77), whose clause pushed v1.880's off
    # named test_the_changelog_ends_with_v1_881_and_the_status_line_leads_with_it until v1.882 (row T128), whose
    # line ends the file and whose clause leads
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-310].startswith("- v1.881 (2026-12-09): spec, code and tests (6, row REDACT2, review iter-794 "
                                    "nit 3). `OpenAICompatibleProvider.complete` redacts each value v1.1 redacts")
    assert "a fix of v1.1's contract" in changelog[-310] and "keeps v1.880's bytes" in changelog[-310]
    assert changelog[-311].startswith("- v1.880 (2026-12-09): ")
    assert changelog[-309].startswith("- v1.882 (2026-12-09): ")
    assert changelog[-308].startswith("- v1.883 (2026-12-09): ")
    assert changelog[-307].startswith("- v1.884 (2026-12-09): ")  # from v1.887 (row T130)
    assert len(changelog[-310].encode("utf-8")) <= 600 and changelog[-310].isascii()
    status = (ROOT / "DESIGN.md").read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1190, 2027-01-01 (v1.1190, ")  # the newest version leads (each version moves this pin)
    assert "; v1.881, " not in status and "(row REDACT2)" not in status  # from v1.886 (row DOC78)
    assert "; v1.880, " not in status and "(row REDACT1)" not in status  # from v1.885 (row DOC77)
    assert status.endswith("provider completion's counts are (row PAIRTOK1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "(row DEADLINE1b2)" not in status and status.isascii()
