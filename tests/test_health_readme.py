"""DESIGN 5.2 v1.850 (row DOC70): README says how the executor skips a model whose calls keep failing.

From v1.850 `## Running it in production` holds, right after its paragraph on rate limits (4.6 v1.804, restated at
v1.820) and before the one on judging a challenger route, one paragraph of 476 bytes on the health rule of 7 v1.836
to v1.841: `Executor(..., open_after_errors=N, open_for_s=60.0)`, what opens a model (N `ProviderError`s with no
answer between), that calls pass an open model with no provider call, each skip in `health_moves`, and the one trial
once an opening ends, with a pointer to DESIGN 7 and a link to Harvey's lesson. The section stays under its
PRODUCTION_CAP (5.2 v1.629), and every link resolves. README.md:5's package line gives model_routing/*.py's line count
rounded to the nearest thousand, a half rounding up, which tests/test_readme.py's 10 percent band also allows. The
README less v1.850's two changes is v1.849's byte for byte (without_v1_850). A docs slice: no package module changes.
"""

import hashlib
import inspect
import re
from pathlib import Path

import pytest

from model_routing import Executor
from model_routing.monitor import RECORD_KEYS
from test_readme import package_lines
from test_readme_production import PRODUCTION, PRODUCTION_CAP, link_problems, paragraphs, size
from test_readme_trim import (ADDED_V1_850, HEALTH_LEAD, PACKAGE_LINE_V1_850, RATE_LEAD, README_SHA256_V1_849,
                              without_v1_850)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
HEALTH = ("`Executor(..., open_after_errors=N, open_for_s=60.0)` skips a model whose calls keep failing: N "
          "`ProviderError`s on it with no answer between open it for `open_for_s` seconds, in which calls pass it "
          "with no provider call, each skip in `health_moves` on their later records; then one call tries it, an "
          "answer closing it and an error opening it again (`DESIGN.md` 7; Harvey's [outage lesson]"
          "(research/production-lessons.md#tenant-policy-and-provider-health-are-routing-inputs)).")
SECTION_V1_849 = 29_487  # the production section at v1.820 to v1.849 (CHANGELOG v1.820)
PACKAGE_LINE = re.compile(r"- Python 3[.]10[+], standard library only, about ([0-9]{1,3}(?:,[0-9]{3})*) lines you can "
                          r"read in an afternoon")


def nearest_thousand(lines):
    """`lines` rounded to the nearest thousand, a half rounding up (12,500 to 13,000)."""
    return (lines + 500) // 1000 * 1000


def test_the_health_paragraph_follows_the_one_on_rate_limits():
    found = paragraphs(README.read_text(encoding="utf-8"), PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(RATE_LEAD)]
    assert found[at + 1] == HEALTH and HEALTH.startswith(HEALTH_LEAD)
    assert found[at + 2].startswith("Judge a challenger route against the current one only on the items ")
    assert sum(p.startswith(HEALTH_LEAD) for p in found) == 1


def test_it_names_both_parameters_the_skip_record_and_the_trial():
    for words in ("open_after_errors=N", "open_for_s=60.0", "open it for `open_for_s` seconds",
                  "with no provider call", "each skip in `health_moves`", "then one call tries it",
                  "an answer closing it and an error opening it again", "(`DESIGN.md` 7; "):
        assert HEALTH.count(words) == 1, words
    assert HEALTH.isascii() and len(HEALTH.encode("utf-8")) + 2 == ADDED_V1_850 == 478
    # the names and the default it shows are the executor's and the record schema's
    parameters = inspect.signature(Executor.__init__).parameters
    assert parameters["open_after_errors"].default is None and parameters["open_after_errors"].kind.name == "KEYWORD_ONLY"
    assert parameters["open_for_s"].default == 60.0
    assert "health_moves" in [key for key, _ in RECORD_KEYS]


def test_the_section_stays_under_its_cap_and_its_links_resolve():
    text = README.read_text(encoding="utf-8")
    assert size(text, PRODUCTION) == SECTION_V1_849 + ADDED_V1_850 == 29_965 <= PRODUCTION_CAP == 30_000
    assert link_problems(text) == []
    # the lesson it links holds Harvey's outage quote
    lessons = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    lesson = lessons.split("\n### Tenant policy and provider health are routing inputs\n", 1)[1].split("\n## ", 1)[0]
    assert "or an outage, Harvey can route work to an alternative model without disrupting" in lesson


@pytest.mark.parametrize("lines, rounded", [(11_499, 11_000), (11_500, 12_000), (12_146, 12_000), (12_499, 12_000),
                                            (12_500, 13_000)])
def test_nearest_thousand_rounds_a_half_up(lines, rounded):
    assert nearest_thousand(lines) == rounded


def test_the_package_line_is_the_line_count_rounded_to_the_nearest_thousand():
    line = README.read_text(encoding="utf-8").split("\n")[4]  # README.md:5
    stated = int(PACKAGE_LINE.fullmatch(line)[1].replace(",", ""))
    assert stated == nearest_thousand(package_lines(ROOT / "model_routing"))
    # v1.850: 12,146 lines (`wc -l`), so `about 12,000`
    assert line + "\n" == PACKAGE_LINE_V1_850


def test_the_readme_less_v1_850_has_v1_849s_bytes():
    text = README.read_text(encoding="utf-8")
    assert hashlib.sha256(without_v1_850(text).encode("utf-8")).hexdigest() == README_SHA256_V1_849
    assert without_v1_850(without_v1_850(text)) == without_v1_850(text)


def test_design_5_2_states_v1_850_after_v1_773s_readme_bullet():
    # in 5.2, with the README production-section bullets (v1.604 to v1.773), not at the end of 7, whose last line
    # tests/test_executor_health.py pins as v1.841's
    five_two = DESIGN.read_text(encoding="utf-8").split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    lines = five_two.split("\n")
    [mine] = [line for line in lines if line.startswith("- v1.850 ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("- v1.773 README refreshed price (row P2c, part P2c3; ")
    assert lines[at + 1].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert mine.startswith("- v1.850 README health rule (row DOC70; 7 v1.836 to v1.841): `## Running it in production` "
                           "gains one paragraph of 476 bytes, right after the one on rate limits (4.6 v1.804, restated "
                           "at v1.820) ")
    for words in ("N `ProviderError`s on it with no answer between open it for `open_for_s` seconds (7 v1.836)",
                  "each skip in `health_moves` on their later records",
                  "then one call tries it, an answer closing it and an error opening it again (7 v1.840)",
                  "The section is then 29,965 of its 30,000-byte cap (v1.629).",
                  "README's package line says `about 12,000 lines`, since model_routing/*.py is 12,146 lines",
                  "rounded to the nearest thousand, a half rounding up",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_health_readme.py.") and mine.isascii()
    assert len(mine.encode("utf-8")) <= 5_000
    seven = DESIGN.read_text(encoding="utf-8").split("\n## 7. ", 1)[1].split("\n## 8. ", 1)[0]
    assert "v1.850" not in seven


def test_the_changelog_ends_with_v1_850_and_the_status_line_leads_with_it():
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-1]
    assert last.startswith("- v1.850 (2026-12-07): docs and tests (5.2, row DOC70). README's production section "
                           "gains one paragraph after the one on rate limits: ")
    for words in ("`Executor(..., open_after_errors=N, open_for_s=60.0)` skips a model",
                  "each skip in `health_moves`, then one call tries it, and the section is 29,965 of its 30,000 bytes.",
                  " The package line says `about 12,000 lines`, model_routing/*.py being 12,146,",
                  "rounded to the nearest thousand;"):
        assert last.count(words) == 1, words
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.850 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.850, 2026-12-07 (v1.850, docs and tests: README's production section says "
                             "how the executor skips a model whose calls keep failing, by `open_after_errors` and "
                             "`open_for_s`, and its package line says about 12,000 lines (row DOC70); v1.849, ")
    assert status.count("; v1.") == 4 and status.isascii() and "; v1.845, " not in status
