"""DESIGN 6 v1.890 (row T133, review iter-805 should-fix 1 and nit 2): v1.889's bullet names the letter-case bound.

v1.881 replaces each value v1.1 redacts in any letter case as `re.IGNORECASE` matches it and as `str.lower()` writes
it, so a value holding a letter whose other case is not one character shows in that case: a key holding a sharp s
(U+00DF), which a body echoes upper-cased with `SS`. DESIGN 6's v1.889 bullet said README's redaction bullet claims no
more than v1.1, v1.880 and v1.881 state; from v1.890, restated in place, it names that bound beside the port case among
what the README bullet leaves out. The probe here, a call through `Executor.call` under a monitor on a fake opener,
shows the case, beside the same key echoed in each case that is one character and redacted. v1.889's Status clause
says the base URL's password and query values, where it said its credentials. A docs slice: no package module or
README byte changes. From v1.891 (row T134, review iter-806 should-fix 1) the restated sentence names a letter whose
upper case, as `str.upper()` writes it, is more than one character, since U+0130's lower case is two characters
and it is redacted (tests/test_redaction_case_limit_v1_891.py); the DESIGN pin finds the bullet by its start (nit 3).
"""

import hashlib
import io
import json
import urllib.error
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Executor, Monitor, OpenAICompatibleProvider, Registry, Router, Stats
from test_readme_trim import without_v1_895  # v1.895 (row DOC80)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README_SHA256_V1_889 = "7731d45c6f8b116aedf469e943b434384936d5fd552c38a27db4768e571e9df2"  # bc4933a's README.md
MESSAGES = [{"role": "user", "content": "Judge this fictional answer."}]
KEY = "Stra\u00dfe-Fake-Key"  # a sharp s, whose upper case is the two letters `SS`
BASE = "https://host.example.org/v1"
URL = "https://host.example.org/v1/chat/completions"
# from v1.891 (row T134, review iter-806 should-fix 1) the bound names a letter whose upper case is longer, where
# it said a letter whose other case is not one character
RESTATED = ("The bullet claims no more than v1.1, v1.880 and v1.881 state: it leaves out v1.881's one case not covered, "
            "a value written as the base URL's port with a leading zero; the bound v1.881 sets on `in any letter "
            "case`, what `re.IGNORECASE` matches and `str.lower()` writes, so a value holding a letter whose upper "
            "case, as `str.upper()` writes it, is more than one character shows when a body echoes it upper-cased "
            "(a key holding a sharp s, U+00DF, shows with `SS`, as one holding U+0149 or U+FB01 does, while one "
            "holding U+0130, whose lower case is two characters, is redacted echoed upper- or lower-cased; stated "
            "from v1.890, row T133, and worded so from v1.891, row T134, where it said a letter whose other case is "
            "not one character; tests/test_redaction_case_limit_v1_890.py and "
            "tests/test_redaction_case_limit_v1_891.py); and v1.1's showing of each URL without userinfo, query "
            "string or fragment.")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tests inject an opener, never the network")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.setenv("OPENAI_API_KEY", KEY)


def _echoing(body):
    def opener(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 502, "Bad Gateway", {}, io.BytesIO(body.encode("utf-8")))
    return opener


def _logged_error(body, tmp_path, model_factory, task_factory):
    registry = Registry([model_factory("fiction/amber")])
    stats = Stats()
    stats.add("judge", "fiction/amber", 100, 100)
    router = Router(registry, {"judge": task_factory(max_fallbacks=0)}, stats)
    log = tmp_path / "calls.jsonl"
    monitor = Monitor(log)
    executor = Executor(router, OpenAICompatibleProvider(BASE, opener=_echoing(body)), monitor=monitor,
                        clock=lambda: 0.0, now=lambda: "2026-12-10T00:00:00Z", id_factory=lambda: "fiction-call")
    with pytest.raises(AllModelsFailed) as caught:
        executor.call("judge", MESSAGES)
    (attempt,) = caught.value.attempts
    [record] = [r for r in monitor.records if r.get("outcome") == "error"]
    logged = [json.loads(line)["error"] for line in log.read_text(encoding="utf-8").splitlines()
              if json.loads(line).get("outcome") == "error"]
    assert attempt.outcome == "error" and record["error"] == attempt.error and logged == [attempt.error]
    return attempt.error


def test_the_probe_key_s_upper_case_is_longer_and_its_lower_case_is_itself():
    assert KEY.upper() == "STRASSE-FAKE-KEY" and len(KEY.upper()) == len(KEY) + 1
    assert KEY.lower() == "stra\u00dfe-fake-key" and KEY.isascii() is False


def test_a_key_echoed_upper_cased_with_ss_shows_in_the_logged_attempt_error(tmp_path, model_factory, task_factory):
    error = _logged_error("echo " + KEY.upper(), tmp_path, model_factory, task_factory)
    assert error == f"ProviderError: request to {URL} failed: HTTPError 502: Bad Gateway: echo STRASSE-FAKE-KEY"
    assert "[redacted]" not in error


@pytest.mark.parametrize("echoed", [KEY, KEY.lower(), "STRA\u00dfE-FAKE-KEY", "STRA\u1e9eE-FAKE-KEY"],
                         ids=["as written", "lower-cased", "upper-cased keeping the sharp s", "capital sharp s"])
def test_the_key_in_a_case_of_one_character_per_letter_is_redacted(echoed, tmp_path, model_factory, task_factory):
    # each echo has the key's length, so every letter's other case is one character, and v1.881 redacts it
    assert len(echoed) == len(KEY)
    error = _logged_error("echo " + echoed, tmp_path, model_factory, task_factory)
    assert error == f"ProviderError: request to {URL} failed: HTTPError 502: Bad Gateway: echo [redacted]"


def test_design_6_s_v1_889_bullet_names_the_bound_beside_the_port_case():
    design = DESIGN.read_text(encoding="utf-8")
    six = design.split("\n## 6. Providers (`providers.py`)\n", 1)[1].split("\n## 7. ", 1)[0].rstrip("\n").split("\n")
    # restated in place, so v1.890 and v1.891 add no DESIGN 6 line; found by its start, where it read six[-1] until
    # v1.891 (review iter-806 nit 3)
    [bullet] = [line for line in six if line.startswith("- v1.889 README redaction (row DOC79; ")]
    assert bullet.count(RESTATED) == 1
    assert bullet.isascii() and len(bullet.encode("utf-8")) <= 6_000
    assert not any(line.startswith(("- v1.890 ", "- v1.891 ")) for line in design.split("\n"))
    # the bound is v1.881's own words, and its one stated gap is the port
    assert design.count("with `[redacted]` in any letter case, matched as `re.IGNORECASE` matches it and as "
                        "`str.lower()` writes it") == 1
    assert design.count("Not covered: a value written as the base URL's port with a leading zero") == 1


def test_the_changelog_holds_v1_890_before_v1_891_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_ends_the_status_line until v1.895 (row DOC80), whose line follows v1.894's and
    # whose clause leads, pushing this one off
    # named ..._and_its_clause_comes_fourth until v1.894 (row DEADLINE4), whose line follows v1.893's and whose
    # clause leads, pushing v1.889's off
    # named ..._and_its_clause_comes_third until v1.893 (row DEADLINE3), whose line follows v1.892's and whose
    # clause leads
    # named ..._and_its_clause_comes_second until v1.892 (row DEADLINE2), whose line follows v1.891's and whose
    # clause leads
    # named test_the_changelog_ends_with_v1_890_and_the_status_line_leads_with_it until v1.891 (row T134), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-195]  # from v1.896 (row DEADLINE5)
    assert changelog[-194].startswith("- v1.891 (2026-12-10): ")
    assert changelog[-193].startswith("- v1.892 (2026-12-10): ")  # from v1.892 (row DEADLINE2)
    assert changelog[-192].startswith("- v1.893 (2026-12-10): ")  # from v1.893 (row DEADLINE3)
    assert changelog[-191].startswith("- v1.894 (2026-12-10): ")  # from v1.894 (row DEADLINE4)
    assert changelog[-190].startswith("- v1.895 (2026-12-10): ")  # from v1.895 (row DOC80)
    assert changelog[-189].startswith("- v1.896 (2026-12-10): ")  # from v1.896 (row DEADLINE5)
    assert last.startswith("- v1.890 (2026-12-10): docs and tests (6, row T133, review iter-805 should-fix 1 and nits 2 "
                           "to 5). DESIGN 6's v1.889 bullet, restated in place, names among what README's redaction "
                           "bullet leaves out v1.881's bound on `in any letter case`")
    assert last.count("so a value holding a letter whose other case is not one character shows in that case") == 1
    assert last.count("v1.889's Status clause says the base URL's password and query values") == 1
    assert last.endswith("; no package module, README byte or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.890 ") for line in changelog) == 1
    assert changelog[-196].startswith("- v1.889 (2026-12-09): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    # from v1.896 (row DEADLINE5), whose clause leads the line and pushed v1.891's off, so v1.892's ends it; this
    # one left the line at v1.895 (row DOC80)
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")
    assert "; v1.890, " not in status and "(row T133)" not in status
    assert status.count("; v1.") == 4 and status.isascii()
    assert status.endswith("end with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")  # from v1.912 (row ENSEMBLE1b)


def test_the_readme_less_v1_895_keeps_v1_889_s_bytes():
    # named test_the_readme_keeps_v1_889_s_bytes until v1.895 (row DOC80), which changes README words
    text = without_v1_895(README.read_text(encoding="utf-8"))
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == README_SHA256_V1_889
