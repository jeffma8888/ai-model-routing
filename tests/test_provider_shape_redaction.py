"""DESIGN 6 v1.880 (row REDACT1, review iter-793 should-fix 3): the shape message is redacted.

`OpenAICompatibleProvider.complete` cleans its `unexpected response shape from <url>` message by v1.1's rules, as it
cleans every other message, so an API key whose value sits in the base URL's host or path, and a base URL query value
v1.1 redacts, never show in it. A shape message in which none of those values occurs keeps v1.879's bytes, and every
other message and result keeps them too. The executor's attempt `error` is built from the message, so it is cleaned
with it.
"""

import io
import json
from pathlib import Path

import pytest
from model_routing import (AllModelsFailed, Completion, Executor, OpenAICompatibleProvider, ProviderError, Registry,
                           Router, Stats)

ROOT = Path(__file__).resolve().parents[1]
KEY = "fake-key-in-path"
MESSAGES = [{"role": "user", "content": "Judge this fictional answer."}]
GOOD = {"choices": [{"message": {"content": "fine"}}], "usage": {"prompt_tokens": 3, "completion_tokens": 2}}
SHAPES = {
    "content not a str": {"choices": [{"message": {"content": None}}],
                          "usage": {"prompt_tokens": 3, "completion_tokens": 2}},
    "prompt count signed": {"choices": [{"message": {"content": "fine"}}],
                            "usage": {"prompt_tokens": -1, "completion_tokens": 2}},
    "output count a str": {"choices": [{"message": {"content": "fine"}}],
                           "usage": {"prompt_tokens": 3, "completion_tokens": "2"}},
    "cached above prompt": {"choices": [{"message": {"content": "fine"}}],
                            "usage": {"prompt_tokens": 3, "completion_tokens": 2,
                                      "prompt_tokens_details": {"cached_tokens": 4}}},
    "details not a dict": {"choices": [{"message": {"content": "fine"}}],
                           "usage": {"prompt_tokens": 3, "completion_tokens": 2, "prompt_tokens_details": [1]}},
}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tests inject an opener, never the network")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


def serving(body):
    """An opener whose response is ``body`` as JSON, read by ``read()`` or ``read1``."""
    def opener(request, timeout):
        return io.BytesIO(json.dumps(body).encode("utf-8"))
    return opener


def shape_error(base, body, time_left_s=None):
    provider = OpenAICompatibleProvider(base, opener=serving(body))
    with pytest.raises(ProviderError) as caught:
        if time_left_s is None:
            provider.complete("fiction/amber", MESSAGES, 30)
        else:
            provider.complete("fiction/amber", MESSAGES, 30, time_left_s=time_left_s)
    return caught.value


def assert_clean(error, *values):
    for value in values:
        assert value not in str(error) and value not in repr(error) and value not in str(error.args)
    assert error.status is None and error.retry_after is None
    assert error.__cause__ is None and error.__suppress_context__


# the key in the base URL's path or host

@pytest.mark.parametrize("time_left_s", [None, 5.0])
@pytest.mark.parametrize("shape", sorted(SHAPES))
def test_a_key_in_the_base_url_path_is_redacted_from_the_shape_message(monkeypatch, shape, time_left_s):
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    error = shape_error(f"https://example.org/{KEY}/v1", SHAPES[shape], time_left_s)
    assert str(error) == "unexpected response shape from https://example.org/[redacted]/v1/chat/completions"
    assert_clean(error, KEY)


def test_a_key_in_the_base_url_host_is_redacted_from_the_shape_message(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-in-host")
    error = shape_error("https://fake-key-in-host.example.org/v1", SHAPES["content not a str"])
    assert str(error) == "unexpected response shape from https://[redacted].example.org/v1/chat/completions"
    assert_clean(error, "fake-key-in-host")


def test_a_short_key_is_redacted_whatever_its_length(monkeypatch):
    # v1.1: the API key is redacted whatever its length, as in every other message
    monkeypatch.setenv("OPENAI_API_KEY", "k9")
    error = shape_error("https://example.org/k9/v1", SHAPES["details not a dict"])
    assert str(error) == "unexpected response shape from https://example.org/[redacted]/v1/chat/completions"


def test_a_query_value_in_the_path_is_redacted_from_the_shape_message():
    error = shape_error("https://example.org/tenant-fake1234/v1?token=tenant-fake1234", SHAPES["cached above prompt"])
    assert str(error) == "unexpected response shape from https://example.org/[redacted]/v1/chat/completions"
    assert_clean(error, "tenant-fake1234")


def test_the_base_url_password_in_the_path_is_redacted_from_the_shape_message():
    # review iter-794 should-fix 2: the password v1.1 redacts, built by concatenation as below
    base = "https://user:" + "fake-pass-word" + "@example.org/fake-pass-word/v1"
    error = shape_error(base, SHAPES["content not a str"])
    assert str(error) == "unexpected response shape from https://example.org/[redacted]/v1/chat/completions"
    assert_clean(error, "fake-pass-word")


def test_a_short_query_value_in_the_path_is_kept():
    # v1.1: a query value under 8 characters cannot carry a credential and is never redacted
    error = shape_error("https://example.org/v1/beta?v=v1", SHAPES["content not a str"])
    assert str(error) == "unexpected response shape from https://example.org/v1/beta/chat/completions"


# without such a value the message keeps v1.879's bytes

@pytest.mark.parametrize("base, url", [
    ("https://example.org/v1", "https://example.org/v1/chat/completions"),
    ("https://EXAMPLE.org:443/v1/", "https://example.org:443/v1/chat/completions"),
    ("https://[2001:db8::1]:8443/v1", "https://[2001:db8::1]:8443/v1/chat/completions"),
    ("http://example.org", "http://example.org/chat/completions"),
    ("https://user:" + "fake-pass-word" + "@example.org/v1?v=1#frag", "https://example.org/v1/chat/completions"),
    ("https://example.org/it's/v1", "https://example.org/it's/v1/chat/completions"),
    ("https://example.org./a,b;c/v1", "https://example.org./a,b;c/v1/chat/completions")])
def test_without_such_a_value_the_shape_message_is_the_display_url_one(monkeypatch, base, url):
    # review iter-794 nit 1: the URL is a literal, so a change in `display_url` would fail here
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-elsewhere")
    assert OpenAICompatibleProvider(base).display_url == url
    error = shape_error(base, SHAPES["prompt count signed"])
    assert str(error) == f"unexpected response shape from {url}"
    assert_clean(error, "fake-key-elsewhere", "fake-pass-word")


@pytest.mark.parametrize("base, url", [
    ("https://example.org/it's/x://u" + ":p@h/v1", "https://example.org/it's/x://h/v1/chat/completions"),
    ("https://example.org/a b/x://u@h/v1", "https://example.org/a b/x://h/v1/chat/completions"),
    ("https://example.org/it's/x://[", "https://example.org/it's/x://[redacted]")])
def test_a_second_url_after_a_cut_character_in_the_path_is_rewritten(base, url):
    # review iter-794 should-fix 1: v1.1 reads what follows a space or a quote as a URL of its own
    provider = OpenAICompatibleProvider(base)
    assert provider.display_url != url
    error = shape_error(base, SHAPES["content not a str"])
    assert str(error) == f"unexpected response shape from {url}"


def test_without_a_key_the_shape_message_keeps_its_bytes():
    error = shape_error("https://example.org/v1", SHAPES["output count a str"], 5.0)
    assert str(error) == "unexpected response shape from https://example.org/v1/chat/completions"


# every other message and result keeps its bytes

def test_the_other_messages_and_a_good_completion_keep_their_bytes(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    base = f"https://example.org/{KEY}/v1"
    url = "https://example.org/[redacted]/v1/chat/completions"
    got = OpenAICompatibleProvider(base, opener=serving(GOOD)).complete("fiction/amber", MESSAGES, 30)
    assert got == Completion("fine", 3, 2) and got.cached_input_tokens is None

    def broken(request, timeout):
        return io.BytesIO(b"{nope")

    with pytest.raises(ProviderError) as caught:
        OpenAICompatibleProvider(base, opener=broken).complete("fiction/amber", MESSAGES, 30)
    assert str(caught.value) == (f"unparseable response from {url}: JSONDecodeError: Expecting property name "
                                 "enclosed in double quotes: line 1 column 2 (char 1)")

    def failing(request, timeout):
        raise OSError("boom")

    with pytest.raises(ProviderError) as caught:
        OpenAICompatibleProvider(base, opener=failing).complete("fiction/amber", MESSAGES, 30)
    assert str(caught.value) == f"request to {url} failed: OSError: boom"


# the executor's attempt error is built from the message

def test_the_executor_attempt_error_is_cleaned_with_the_message(monkeypatch, model_factory, task_factory):
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    registry = Registry([model_factory("fiction/amber")])
    stats = Stats()
    stats.add("judge", "fiction/amber", 100, 100)
    router = Router(registry, {"judge": task_factory(max_fallbacks=0)}, stats)
    provider = OpenAICompatibleProvider(f"https://example.org/{KEY}/v1", opener=serving(SHAPES["content not a str"]))
    executor = Executor(router, provider, clock=lambda: 0.0, now=lambda: "2026-12-09T00:00:00Z",
                        id_factory=lambda: "fiction-call")
    with pytest.raises(AllModelsFailed) as caught:
        executor.call("judge", MESSAGES)
    (attempt,) = caught.value.attempts
    assert attempt.outcome == "error"
    assert attempt.error == ("ProviderError: unexpected response shape from "
                             "https://example.org/[redacted]/v1/chat/completions")
    assert KEY not in str(caught.value) and KEY not in repr(caught.value.attempts)


# the spec

def test_design_6_states_v1_880_before_v1_881():
    # from v1.889 (row DOC79), whose bullet ends DESIGN 6, each line here is one further from the end
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    six = design[design.index("## 6. Providers"):design.index("## 7. ")].rstrip("\n").split("\n")
    # v1.881 (row REDACT2) adds its two lines after these two, v1.882 (row T128) two more and v1.883 (row T129)
    # two more
    # one further from the end of 6 from v1.937 (row REC5), whose item ends it
    # five further from the end of 6 from v1.1152 (row RW2), whose five lines follow v1.881's Tests item
    # five further from the end of 6 from v1.1184 (row RW3), whose five lines follow v1.1152's Tests item
    # six further from the end of 6 from v1.1189 (row PROV1), whose six lines follow v1.1184's Tests item
    assert six[-26].startswith("- v1.880 shape message redacted (row REDACT1, review iter-793 should-fix 3): "
                              "`OpenAICompatibleProvider.complete` cleans its `unexpected response shape from <url>` "
                              "message by v1.1's rules, as it cleans every other message")
    assert six[-25].startswith("  - Tests (tests/test_provider_shape_redaction.py): ")
    assert six[-27].startswith("  - Tests (tests/test_provider_time_left.py): ")
    assert six[-24].startswith("- v1.881 every form of a redacted value (row REDACT2, ")
    bullet = "\n".join(six[-26:-24])
    assert bullet.isascii() and "\u2013" not in bullet and "\u2014" not in bullet
    for words in ("the API key value and any base URL password or query value v1.1 redacts are replaced with "
                  "`[redacted]` in it too", "v1.1 to v1.879 built that message from `display_url` alone",
                  "a key whose value sits in the base URL's host or path showed in it",
                  "This is a fix of v1.1's contract, numbered v1.880 as every change here is, since the versions "
                  "carry no third number", "keeps v1.879's bytes, since cleaning leaves a `display_url` as it is, "
                  "but for one case: when the base URL's path holds whitespace, a quote, an angle bracket or a "
                  "backtick and after it a second `scheme://`", "or as `scheme://[redacted]` when it does not parse",
                  "Every other message, `status`, `retry_after`, completion, request and read keeps v1.879's bytes",
                  "`ProviderError: <message>` (7), is cleaned with it"):
        assert bullet.count(words) == 1, words


def test_the_changelog_holds_v1_880_before_v1_881_and_its_clause_left_the_status_line():
    # named ..._and_the_status_line_names_it until v1.885 (row DOC77), whose clause pushed this one off
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-311].startswith("- v1.880 (2026-12-09): spec, code and tests (6, row REDACT1, review iter-793 "
                                    "should-fix 3). `OpenAICompatibleProvider.complete` redacts its `unexpected "
                                    "response shape from <url>` message by v1.1's rules")
    assert "a fix of v1.1's contract" in changelog[-311]
    assert changelog[-311].count("unless the base URL's path holds a second URL after a space, quote, angle "
                               "bracket or backtick") == 1
    assert changelog[-312].startswith("- v1.879 (2026-12-09): ")
    assert changelog[-310].startswith("- v1.881 (2026-12-09): ")
    assert changelog[-309].startswith("- v1.882 (2026-12-09): ")
    assert changelog[-308].startswith("- v1.883 (2026-12-09): ")
    assert changelog[-307].startswith("- v1.884 (2026-12-09): ")  # from v1.885 (row DOC77)
    assert len(changelog[-311].encode("utf-8")) <= 600 and changelog[-311].isascii()
    status = (ROOT / "DESIGN.md").read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1190, 2027-01-01 (v1.1190, ")  # the newest version leads (each version moves this pin)
    # from v1.912 (row ENSEMBLE1b), whose clause pushed v1.907's off; the line's last clause is the one the endswith
    # below names
    assert "; v1.880, " not in status and "(row REDACT1)" not in status
    assert "(row DEADLINE1c1)" not in status
    assert status.endswith("a provider completion's counts are (row PAIRTOK1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "(row DEADLINE1b2)" not in status and status.isascii()
