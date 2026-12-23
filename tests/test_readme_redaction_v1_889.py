"""DESIGN 6 v1.889 (row DOC79): README's `## Use it in code` states the OpenAI-compatible adapter's redaction rule.

The list after the section's first snippet says the executor falls back on a `ProviderError` and logs every attempt,
and from v1.889 ends with one bullet (6 v1.1, v1.880 and v1.881): `OpenAICompatibleProvider` replaces the API key, the
base URL password and each base URL query value of 8 or more characters with `[redacted]` in every `ProviderError` it
raises, in any letter case and percent-encoded as the base URL writes it, so no attempt `error` built from one shows
them. Each name in it is checked against the code here, and a call through `Executor.call` under a monitor, on a fake
opener, logs an attempt `error` that holds none of those values in any of those forms. The bullet is outside `## Running
it in production`, which keeps v1.888's bytes and room; the README less the bullet is v1.888's byte for byte
(without_v1_889), and every README transcript keeps its bytes. A docs slice: no package module changes. From
v1.890 (row T133, review iter-805 nits 3 to 5) the echo holds the key as written too, the forms checked leave out a
repeat, and the texts checked leave out `AllModelsFailed`'s own (worded so from v1.891, row T134, review iter-806
nit 2); DESIGN 6's bullet names the letter-case bound (tests/test_redaction_case_limit_v1_890.py and, from v1.891,
tests/test_redaction_case_limit_v1_891.py).
"""

import dataclasses
import hashlib
import io
import json
import re
import urllib.error
from pathlib import Path

import pytest

import model_routing
from model_routing import (AllModelsFailed, Executor, Monitor, OpenAICompatibleProvider, ProviderError, Registry,
                           Router, Stats)
from model_routing import providers
from model_routing.executor import Attempt
from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import (ADDED_V1_889, ADDED_V1_897, ATTEMPTS_V1_888, README_SHA256_V1_887,
                              README_SHA256_V1_888, REDACTION_V1_889, SWAPS_V1_889, without_v1_888, without_v1_889)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION = "## Use it in code"
SECTION_V1_888, ROOM_V1_888 = 29_998, 2
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
CODE = re.compile(r"`([^`]+)`")
MESSAGES = [{"role": "user", "content": "Judge this fictional answer."}]
KEY, PASSWORD, QUERY = "Fake-Key-Host", "Fake-Pass-77", "Tenant-Fake1234"
# the key in the host in another letter case and percent-encoded in the path (`%46` is `F`), beside a password and a
# query value of at least 8 characters; the userinfo literal is split as every test of the repo splits one
BASE = "https://user:" + PASSWORD + "@FAKE-KEY-HOST.example.org/%46ake-Key-Host/v1?token=" + QUERY
SHOWN = "https://[redacted].example.org/[redacted]/v1/chat/completions"
# each form that must not show, compared lower-cased, so the key covers the lower-cased host the message writes:
# the three values and the key's percent-encoded span of the base URL
FORMS = [KEY, PASSWORD, QUERY, "%46ake-Key-Host"]
ECHO = b"rejected FAKE-KEY-HOST at /%46AKE-KEY-HOST with fake-pass-77 for TENANT-FAKE1234 as Fake-Key-Host"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tests inject an opener, never the network")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.setenv("OPENAI_API_KEY", KEY)


def failing(request, timeout):
    raise OSError("boom")


def echoing(request, timeout):
    # a gateway whose error body echoes the values back in other letter cases, the key's encoded span and the key as
    # written
    raise urllib.error.HTTPError(request.full_url, 502, "Bad Gateway", {}, io.BytesIO(ECHO))


OPENERS = {
    "opener failure": (failing, f"request to {SHOWN} failed: OSError: boom", 2),
    "http error": (echoing, f"request to {SHOWN} failed: HTTPError 502: Bad Gateway: rejected [redacted] at "
                            "/[redacted] with [redacted] for [redacted] as [redacted]", 7),
}


def _readme():
    return README.read_text(encoding="utf-8")


def _design():
    return DESIGN.read_text(encoding="utf-8")


def _section(text):
    return text.split(f"\n{SECTION}\n", 1)[1].split("\n## ", 1)[0]


def _first_list(text):
    after = _section(text).split("```\n\n", 1)[1]
    block = after.split("\n\n", 1)[0]
    return block.split("\n")


def _call(opener, tmp_path, model_factory, task_factory):
    registry = Registry([model_factory("fiction/amber")])
    stats = Stats()
    stats.add("judge", "fiction/amber", 100, 100)
    router = Router(registry, {"judge": task_factory(max_fallbacks=0)}, stats)
    provider = OpenAICompatibleProvider(BASE, opener=opener)
    log = tmp_path / "calls.jsonl"
    monitor = Monitor(log)
    executor = Executor(router, provider, monitor=monitor, clock=lambda: 0.0, now=lambda: "2026-12-09T00:00:00Z",
                        id_factory=lambda: "fiction-call")
    with pytest.raises(AllModelsFailed) as caught:
        executor.call("judge", MESSAGES)
    return provider, monitor, log, caught.value


def _assert_clean(text):
    for form in FORMS:
        assert form.lower() not in text.lower(), (form, text)


# --- the README words -------------------------------------------------------------------------------------------

def test_the_bullet_ends_the_list_after_the_first_snippet():
    text = _readme()
    items = _first_list(text)
    assert len(items) == 5 and all(item.startswith("- ") for item in items)
    assert items[-2] + "\n" == ATTEMPTS_V1_888 and items[-1] + "\n" == REDACTION_V1_889
    assert items[0].startswith("- For a task that checks nothing, leave out `generator_model`")
    after = _section(text).split(REDACTION_V1_889, 1)[1]
    assert after.startswith("\nTo act on an [inline or sub-agent](#inline-or-sub-agent) decision, run the hand-off ")
    # README names the redaction nowhere else
    assert text.count(REDACTION_V1_889) == 1 and text.count("[redacted]") == 1 and text.lower().count("redact") == 1
    assert _first_list(without_v1_889(text)) == items[:-1]


def test_only_the_stated_bullet_was_added():
    assert SWAPS_V1_889 == ((ATTEMPTS_V1_888, ATTEMPTS_V1_888 + REDACTION_V1_889),)
    assert ADDED_V1_889 == len(REDACTION_V1_889.encode("utf-8")) == 295
    bullet = REDACTION_V1_889.rstrip("\n")
    assert bullet.isascii() and "\n" not in bullet and "v1." not in bullet and not bullet.endswith(".")
    for words in ("replaces the API key, the base URL password and each base URL query value of 8 or more characters "
                  "with `[redacted]`",
                  "in every `ProviderError` it raises",
                  "in any letter case and percent-encoded as the base URL writes it",
                  "so no attempt `error` built from one shows them"):
        assert bullet.count(words) == 1, words


def test_each_name_in_the_bullet_is_the_code_s():
    bullet = REDACTION_V1_889
    assert CODE.findall(bullet) == ["OpenAICompatibleProvider", "[redacted]", "ProviderError", "error"]
    assert {"OpenAICompatibleProvider", "ProviderError"} <= set(model_routing.__all__)
    assert providers.REDACTED == "[redacted]"
    assert providers.MIN_QUERY_SECRET_CHARS == 8 and bullet.count("of 8 or more characters") == 1
    assert "error" in [field.name for field in dataclasses.fields(Attempt)]


# --- the claim, on a call through the executor --------------------------------------------------------------------

@pytest.mark.parametrize("kind", sorted(OPENERS))
def test_a_logged_attempt_error_holds_no_form_of_a_redacted_value(kind, tmp_path, model_factory, task_factory):
    opener, message, redactions = OPENERS[kind]
    provider, monitor, log, failed = _call(opener, tmp_path, model_factory, task_factory)
    (attempt,) = failed.attempts
    assert attempt.outcome == "error" and attempt.error == f"ProviderError: {message}"
    assert attempt.error.count("[redacted]") == redactions
    # the attempt error is built from the adapter's own message
    with pytest.raises(ProviderError) as raised:
        provider.complete("fiction/amber", MESSAGES, 30)
    assert attempt.error == f"ProviderError: {raised.value}"
    # the monitor's attempt record and the log line it wrote hold the same error
    [record] = [r for r in monitor.records if r.get("outcome") == "error"]
    assert record["error"] == attempt.error
    lines = log.read_text(encoding="utf-8").splitlines()
    assert [json.loads(line).get("error") for line in lines if json.loads(line).get("outcome") == "error"] == [
        attempt.error]
    # `AllModelsFailed`'s own text names only the task and the pair count, so no redaction miss could show there;
    # it is not checked (review iter-805 nit 4)
    for text in (attempt.error, record["error"], log.read_text(encoding="utf-8"), str(raised.value),
                 repr(raised.value)):
        _assert_clean(text)


def test_the_values_are_in_the_base_url_and_the_echo_in_the_stated_forms():
    # so the call above checks what the bullet says: the key in another letter case in the host and percent-encoded
    # in the path, beside the password and a query value of at least 8 characters; the echo holds the key as written
    # too
    assert BASE.count("FAKE-KEY-HOST.") == 1 and KEY not in BASE.split("@", 1)[1].split("/", 1)[0]
    assert "/%46ake-Key-Host/" in BASE and "%46ake-Key-Host".replace("%46", "F") == KEY
    assert len(PASSWORD) >= 8 and len(QUERY) >= providers.MIN_QUERY_SECRET_CHARS and BASE.endswith("?token=" + QUERY)
    echo = ECHO.decode("ascii")
    assert "FAKE-KEY-HOST" in echo and "%46AKE-KEY-HOST" in echo and PASSWORD.lower() in echo and QUERY.upper() in echo
    assert echo.count(KEY) == 1 and echo.endswith(" as " + KEY) and PASSWORD not in echo and QUERY not in echo


# --- the README's bytes ---------------------------------------------------------------------------------------------

def test_the_production_section_keeps_v1_888s_bytes_and_room():
    text = _readme()
    # from v1.898 (row DOC82), whose swaps take GROWN_V1_898 (-33) off the section
    assert size(text, PRODUCTION) - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == size(without_v1_889(text), PRODUCTION) == SECTION_V1_888
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_888 == ROOM_V1_888
    assert REDACTION_V1_889 not in text.split(f"\n{PRODUCTION}\n", 1)[1]


def test_the_readme_less_v1_889_has_v1_888s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_889(text).encode("utf-8")).hexdigest() == README_SHA256_V1_888
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_889(text)) != []
    # v1.897 (row DOC81): without_v1_889 reads through without_v1_897, so its paragraph is out too
    # v1.919 (row DOC91): ADDED_V1_919, its `--panel-oracle-k` bullet in the evaluate subsection (tests/test_readme_panel_bound_v1_919.py)
    # v1.922 (row ENSEMBLE4c): GROWN_V1_922, the `--panel-oracle-k` bullet's LLMRouterBench words (tests/test_readme_panel_bound_v1_922.py)
    assert len(text.encode("utf-8")) == len(without_v1_889(text).encode("utf-8")) + ADDED_V1_889 + ADDED_V1_897 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980 + ADDED_V1_919 + GROWN_V1_922  # from v1.898 (row DOC82)
    # without_v1_888 reads through without_v1_889, so it still gives v1.887's bytes
    assert hashlib.sha256(without_v1_888(text).encode("utf-8")).hexdigest() == README_SHA256_V1_887


def test_without_v1_889_returns_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_889(without_v1_889(text)) == without_v1_889(text) != text
    assert without_v1_889("no such words") == "no such words"


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_6_holds_v1_889_after_v1_883():
    # named test_design_6_ends_with_v1_889_after_v1_883 until v1.937 (row REC5), whose item follows it
    design = _design()
    six = design.split("\n## 6. Providers (`providers.py`)\n", 1)[1].split("\n## 7. ", 1)[0].rstrip("\n").split("\n")
    # one further from the end of 6 from v1.937 (row REC5), whose item ends it
    mine = six[-2]
    assert six[-3].startswith("  - Tests (tests/test_provider_chunked_reads.py): ")
    assert six[-4].startswith("- v1.883 what one chunk read may wait for (row T129, ")
    assert mine.startswith("- v1.889 README redaction (row DOC79; 6 v1.1, v1.880 and v1.881, 7): README `## Use it in "
                           "code`'s list after its first snippet, which says the executor falls back on a "
                           "`ProviderError` and logs every attempt, gains one last bullet: ")
    assert mine.count(REDACTION_V1_889[2:].rstrip("\n") + ".") == 1
    for words in ("Each name in it is checked against the code by a test: `REDACTED` and `MIN_QUERY_SECRET_CHARS` in "
                  "providers.py, the `error` field of `Attempt` and of an attempt record (8.1), and both classes in "
                  "`model_routing.__all__`",
                  "a call through `Executor.call` under a monitor, on a fake opener, with a fake key in the base URL's "
                  "host in another letter case and percent-encoded in its path, beside a password and a query value, "
                  "logs an attempt `error` that holds none of them in any of those forms, for an opener failure and for "
                  "an HTTP error whose body echoes them",
                  "it leaves out v1.881's one case not covered, a value written as the base URL's port with a leading "
                  "zero;",  # zero, until v1.890 (row T133), whose letter-case bound follows
                  "No README test caps `## Use it in code`",
                  "which keeps the bytes and the room v1.888's room sentence states (5.2)",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_readme_redaction_v1_889.py.") and mine.isascii()
    assert len(mine.encode("utf-8")) <= 6_000
    assert sum(line.startswith("- v1.889 ") for line in design.split("\n")) == 1
    # the rule the bullet states is DESIGN 6's, and its one stated gap is there too
    assert design.count("with `[redacted]` in any letter case, matched as `re.IGNORECASE` matches it") == 1
    assert design.count("Not covered: a value written as the base URL's port with a leading zero") == 1
    assert design.count("Room, as of v1.1041: ") == 1


def test_the_changelog_holds_v1_889_before_v1_890_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_ends_the_status_line until v1.894 (row DEADLINE4), whose line follows v1.893's and
    # whose clause leads, pushing this one off
    # named ..._and_its_clause_comes_fourth until v1.893 (row DEADLINE3), whose line follows v1.892's and whose
    # clause leads, pushing v1.888's off
    # named ..._and_its_clause_comes_third until v1.892 (row DEADLINE2), whose line follows v1.891's and whose
    # clause leads
    # named ..._and_its_clause_comes_second until v1.891 (row T134), whose line follows v1.890's and whose clause
    # leads
    # named test_the_changelog_ends_with_v1_889_and_the_status_line_leads_with_it until v1.890 (row T133), whose
    # line follows it and whose clause leads; from v1.890 this clause says the password and query values (nit 2)
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-196]  # from v1.896 (row DEADLINE5), whose line follows v1.895's
    assert changelog[-195].startswith("- v1.890 (2026-12-10): ")
    assert changelog[-194].startswith("- v1.891 (2026-12-10): ")  # from v1.891 (row T134)
    assert changelog[-193].startswith("- v1.892 (2026-12-10): ")  # from v1.892 (row DEADLINE2)
    assert changelog[-192].startswith("- v1.893 (2026-12-10): ")  # from v1.893 (row DEADLINE3)
    assert changelog[-191].startswith("- v1.894 (2026-12-10): ")  # from v1.894 (row DEADLINE4)
    assert changelog[-190].startswith("- v1.895 (2026-12-10): ")  # from v1.895 (row DOC80)
    assert changelog[-189].startswith("- v1.896 (2026-12-10): ")  # from v1.896 (row DEADLINE5)
    assert last.startswith("- v1.889 (2026-12-09): docs and tests (6, row DOC79). README's `## Use it in code` gains "
                           "one bullet on the OpenAI-compatible adapter's redaction: ")
    assert last.count(REDACTION_V1_889[2:].rstrip("\n")) == 1
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.889 ") for line in changelog) == 1
    assert changelog[-197].startswith("- v1.888 (2026-12-09): ")
    status = _design().split("\n")[2]
    # from v1.896 (row DEADLINE5), whose clause leads the line and pushed v1.891's off, so v1.892's ends it; this
    # one left the line at v1.894 (row DEADLINE4)
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")
    assert "; v1.889, " not in status and "(row DOC79)" not in status
    # the base URL's credentials until v1.890: its user name is not redacted as a value (review iter-805 nit 2)
    assert "credentials" not in status
    assert status.count("; v1.") == 4 and status.isascii() and "(row DOC79)" not in status  # from v1.895 (row DOC80)
    assert status.endswith("`OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")  # from v1.912 (row ENSEMBLE1b)
