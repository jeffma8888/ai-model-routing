"""DESIGN 6 v1.891 (row T134, review iter-806 should-fix 1): the letter-case bound names the letter that shows.

v1.881 replaces each value v1.1 redacts in any letter case as `re.IGNORECASE` matches it and as `str.lower()` writes
it. From v1.890 DESIGN 6's v1.889 bullet named that bound as letting a value holding a letter whose other case is not
one character show in that case, which is too broad: U+0130's lower case is two characters (`i` and U+0307), yet a
key holding it is redacted echoed upper- or lower-cased, since `value.lower()` is a form and `re.IGNORECASE` maps it.
From v1.891, restated in place, the bullet says a value holding a letter whose upper case, as `str.upper()` writes
it, is more than one character shows when a body echoes it upper-cased: the sharp s (U+00DF, to `SS`), U+0149 (to
U+02BC and `N`) and U+FB01 (to `FI`). The probes here are calls through `Executor.call` under a monitor on a fake
opener, and every code point whose upper case is longer is checked against the adapter's redaction. A docs slice: no
package module or README byte changes.
"""

import hashlib
import io
import json
import urllib.error
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Executor, Monitor, OpenAICompatibleProvider, Registry, Router, Stats
from model_routing import providers
from test_readme_trim import without_v1_895  # v1.895 (row DOC80)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README_SHA256_V1_889 = "7731d45c6f8b116aedf469e943b434384936d5fd552c38a27db4768e571e9df2"  # bc4933a's README.md
MESSAGES = [{"role": "user", "content": "Judge this fictional answer."}]
BASE = "https://host.example.org/v1"
URL = "https://host.example.org/v1/chat/completions"
PREFIX = f"ProviderError: request to {URL} failed: HTTPError 502: Bad Gateway: echo "
APOSTROPHE_N = "Fake-\u0149-Key-0149"  # U+0149, whose upper case is U+02BC and `N`
FI_LIGATURE = "Fake-\ufb01le-Key"  # U+FB01, whose upper case is `FI`
DOTTED_I = "Fake-\u0130stanbul-Key"  # U+0130, whose lower case is `i` and U+0307 and whose upper case is itself
WORDED = ("so a value holding a letter whose upper case, as `str.upper()` writes it, is more than one character shows "
          "when a body echoes it upper-cased (a key holding a sharp s, U+00DF, shows with `SS`, as one holding U+0149 "
          "or U+FB01 does, while one holding U+0130, whose lower case is two characters, is redacted echoed upper- or "
          "lower-cased; stated from v1.890, row T133, and worded so from v1.891, row T134, where it said a letter "
          "whose other case is not one character; tests/test_redaction_case_limit_v1_890.py and "
          "tests/test_redaction_case_limit_v1_891.py)")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tests inject an opener, never the network")
    monkeypatch.setattr("urllib.request.urlopen", forbidden)


def _echoing(body):
    def opener(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 502, "Bad Gateway", {}, io.BytesIO(body.encode("utf-8")))
    return opener


def _logged_error(key, body, monkeypatch, tmp_path, model_factory, task_factory):
    monkeypatch.setenv("OPENAI_API_KEY", key)
    registry = Registry([model_factory("fiction/amber")])
    stats = Stats()
    stats.add("judge", "fiction/amber", 100, 100)
    router = Router(registry, {"judge": task_factory(max_fallbacks=0)}, stats)
    log = tmp_path / f"calls-{len(list(tmp_path.iterdir()))}.jsonl"  # one log per call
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


def test_the_probe_keys_cases_are_as_the_docstring_says():
    assert APOSTROPHE_N.upper() == "FAKE-\u02bcN-KEY-0149" and FI_LIGATURE.upper() == "FAKE-FILE-KEY"
    assert len(APOSTROPHE_N.upper()) == len(APOSTROPHE_N) + 1 and len(FI_LIGATURE.upper()) == len(FI_LIGATURE) + 1
    assert DOTTED_I.lower() == "fake-i\u0307stanbul-key" and len(DOTTED_I.lower()) == len(DOTTED_I) + 1
    assert DOTTED_I.upper() == "FAKE-\u0130STANBUL-KEY" and len(DOTTED_I.upper()) == len(DOTTED_I)


@pytest.mark.parametrize("key", [APOSTROPHE_N, FI_LIGATURE], ids=["U+0149", "U+FB01"])
def test_a_key_whose_upper_case_is_longer_shows_echoed_upper_cased(key, monkeypatch, tmp_path, model_factory,
                                                                   task_factory):
    error = _logged_error(key, "echo " + key.upper(), monkeypatch, tmp_path, model_factory, task_factory)
    assert error == PREFIX + key.upper() and "[redacted]" not in error
    # the same key echoed as written or lower-cased is redacted
    for echoed in (key, key.lower()):
        error = _logged_error(key, "echo " + echoed, monkeypatch, tmp_path, model_factory, task_factory)
        assert error == PREFIX + "[redacted]"


@pytest.mark.parametrize("echoed", [DOTTED_I.lower(), DOTTED_I.upper(), "FAKE-ISTANBUL-KEY", DOTTED_I],
                         ids=["lower-cased", "upper-cased", "upper-cased with a plain I", "as written"])
def test_a_key_whose_lower_case_is_longer_is_redacted(echoed, monkeypatch, tmp_path, model_factory, task_factory):
    error = _logged_error(DOTTED_I, "echo " + echoed, monkeypatch, tmp_path, model_factory, task_factory)
    assert error == PREFIX + "[redacted]"


def test_every_code_point_whose_upper_case_is_longer_shows_echoed_upper_cased():
    longer = [chr(cp) for cp in range(0x110000)
              if not 0xD800 <= cp <= 0xDFFF and len(chr(cp).upper()) > 1]
    assert {"\u00df", "\u0149", "\ufb01"} <= set(longer) and "\u0130" not in longer
    for letter in longer:
        value = "Fake-Key-" + letter + "-0001"
        assert providers._redact_values("echo " + value.upper(), [value]) == "echo " + value.upper()
        assert providers._redact_values("echo " + value.lower(), [value]) == "echo [redacted]"
        assert providers._redact_values("echo " + value, [value]) == "echo [redacted]"


def test_design_6_s_v1_889_bullet_names_the_letter_whose_upper_case_is_longer():
    design = DESIGN.read_text(encoding="utf-8")
    six = design.split("\n## 6. Providers (`providers.py`)\n", 1)[1].split("\n## 7. ", 1)[0].rstrip("\n").split("\n")
    [bullet] = [line for line in six if line.startswith("- v1.889 README redaction (row DOC79; ")]
    assert bullet.count(WORDED) == 1 and bullet.isascii()
    assert "a letter whose other case is not one character shows in that case" not in design
    assert not any(line.startswith("- v1.891 ") for line in design.split("\n"))


def test_the_changelog_holds_v1_891_before_v1_892_and_its_clause_ends_the_status_line():
    # named ..._and_its_clause_comes_fourth until v1.895 (row DOC80), whose line follows v1.894's and whose
    # clause leads, pushing v1.890's off
    # named ..._and_its_clause_comes_third until v1.894 (row DEADLINE4), whose line follows v1.893's and whose
    # clause leads
    # named ..._and_its_clause_comes_second until v1.893 (row DEADLINE3), whose line follows v1.892's and whose
    # clause leads
    # named test_the_changelog_ends_with_v1_891_and_the_status_line_leads_with_it until v1.892 (row DEADLINE2),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]  # from v1.895 (row DOC80)
    assert changelog[-4].startswith("- v1.892 (2026-12-10): ")  # from v1.892 (row DEADLINE2)
    assert changelog[-3].startswith("- v1.893 (2026-12-10): ")  # from v1.893 (row DEADLINE3)
    assert changelog[-2].startswith("- v1.894 (2026-12-10): ")  # from v1.894 (row DEADLINE4)
    assert changelog[-1].startswith("- v1.895 (2026-12-10): ")  # from v1.895 (row DOC80)
    assert last.startswith("- v1.891 (2026-12-10): docs and tests (6, row T134, review iter-806 should-fix 1 and nits 2 "
                           "and 3). DESIGN 6's v1.889 bullet, restated in place, says the value v1.881's letter-case "
                           "bound shows holds a letter whose upper case, as `str.upper()` writes it, is more than one "
                           "character, echoed upper-cased")
    assert last.count("where v1.890 said a letter whose other case is not one character, as U+0130 is though it is "
                      "redacted") == 1
    assert last.endswith("; no package module, README byte or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.891 ") for line in changelog) == 1
    assert changelog[-6].startswith("- v1.890 (2026-12-10): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.895, 2026-12-10 (v1.895, ")  # from v1.895 (row DOC80), whose clause leads
    assert status.count("(row DOC80); v1.894, spec, code and tests: ") == 1  # v1.894's second
    assert status.count("(row DEADLINE4); v1.893, spec, code and tests: ") == 1  # v1.893's third
    assert status.count("(row DEADLINE3); v1.892, spec, code and tests: ") == 1  # v1.892's fourth, this one fifth and last
    assert status.count("(row DEADLINE2); v1.891, docs and tests: DESIGN 6's letter-case limit names a letter "
                        "whose upper case is more than one character (row T134); earlier versions are in "
                        "CHANGELOG.md)") == 1
    assert status.count("; v1.") == 4 and status.isascii() and "(row T133)" not in status  # from v1.895
    assert status.endswith("more than one character (row T134); earlier versions are in CHANGELOG.md)")  # from v1.895 (row DOC80)


def test_the_readme_less_v1_895_keeps_v1_889_s_bytes():
    # named test_the_readme_keeps_v1_889_s_bytes until v1.895 (row DOC80), which changes README words
    text = without_v1_895(README.read_text(encoding="utf-8"))
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == README_SHA256_V1_889
