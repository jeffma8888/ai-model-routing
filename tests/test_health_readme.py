"""DESIGN 5.2 v1.850 (row DOC70, review iter-756 must-fix 1 and 2): README says how the executor skips a failing model.

From v1.850 `## Running it in production` holds, right after its paragraph on rate limits (4.6 v1.804, restated at
v1.820) and before the one on judging a challenger route, one paragraph of 508 bytes on the health rule of 7 v1.836
to v1.841: off by default, `Executor(..., open_after_errors=N, open_for_s=60.0)` opens a model after N
`ProviderError`s in a row; a route starting while it is open passes it with no provider call, each skip in
`health_moves`, and a shadow on it is shed; then one trial at a time; pair harnesses ignore it; with a link to DESIGN 7
and one to Harvey's lesson. The section stays under its PRODUCTION_CAP_V1_629 (5.2 v1.629), 3 bytes to spare, and every link
resolves. README.md:5's package line gives model_routing/*.py's line count rounded to the nearest thousand, a half
rounding up, which tests/test_readme.py's 10 percent band also allows. The README less v1.850's two changes is
v1.849's byte for byte (without_v1_850). A docs slice: no package module changes.
"""

import hashlib
import inspect
import re
from pathlib import Path

import pytest

from model_routing import Executor
from model_routing.monitor import RECORD_KEYS
from test_readme import package_lines
from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, link_problems, paragraphs, size
from test_readme_trim import (ADDED_V1_850, HEALTH_LEAD, PACKAGE_LINE_V1_850, PACKAGE_LINE_V1_900, PACKAGE_LINE_V1_1000,
                              PACKAGE_LINE_V1_1075, PACKAGE_LINE_V1_1189, RATE_LEAD, README_SHA256_V1_849, without_v1_850,
                              without_v1_851, without_v1_900, without_v1_1000, without_v1_1075, without_v1_1189)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
HEALTH = ("Off by default, `Executor(..., open_after_errors=N, open_for_s=60.0)` opens a model after N "
          "`ProviderError`s in a row: a route starting in the next `open_for_s` seconds passes it with no provider "
          "call, each skip in `health_moves`, and a shadow on it is shed; then one trial at a time: an answer closes "
          "it, an error reopens it. Pair harnesses ignore it ([DESIGN 7](DESIGN.md#7-execution-with-fallback-"
          "executorpy), [Harvey](research/production-lessons.md#tenant-policy-and-provider-health-are-routing-inputs)).")
SECTION_V1_849 = 29_487  # the production section at v1.820 to v1.849 (CHANGELOG v1.820)
PACKAGE_LINE = re.compile(r"- Python 3[.]10[+], standard library only, about ([0-9]{1,3}(?:,[0-9]{3})*) lines you can "
                          r"read in an afternoon")


def nearest_thousand(lines):
    """`lines` rounded to the nearest thousand, a half rounding up (12,500 to 13,000)."""
    return (lines + 500) // 1000 * 1000


def test_the_health_paragraph_follows_the_one_on_rate_limits():
    # v1.851 (row T115): v1.850's words, read through without_v1_851 (tests/test_health_readme_v1_851.py)
    found = paragraphs(without_v1_851(README.read_text(encoding="utf-8")), PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(RATE_LEAD)]
    assert found[at + 1] == HEALTH and HEALTH.startswith(HEALTH_LEAD)
    assert found[at + 2].startswith("Judge a challenger route against the current one only on the items ")
    assert sum(p.startswith(HEALTH_LEAD) for p in found) == 1


def test_it_names_both_parameters_the_skip_record_and_the_trial():
    # review iter-756 must-fix 1: the rule's scope (a route's one read, a shed shadow, pair harnesses), should-fix 1
    # and 2 in part (one trial at a time, off by default); must-fix 2: a link to DESIGN 7
    for words in ("Off by default, ", "open_after_errors=N", "open_for_s=60.0", "after N `ProviderError`s in a row",
                  "a route starting in the next `open_for_s` seconds passes it with no provider call",
                  "each skip in `health_moves`", "a shadow on it is shed", "then one trial at a time",
                  "an answer closes it, an error reopens it", "Pair harnesses ignore it",
                  "[DESIGN 7](DESIGN.md#7-execution-with-fallback-executorpy)"):
        assert HEALTH.count(words) == 1, words
    assert HEALTH.isascii() and len(HEALTH.encode("utf-8")) + 2 == ADDED_V1_850 == 510
    # the names and the default it shows are the executor's and the record schema's
    parameters = inspect.signature(Executor.__init__).parameters
    assert parameters["open_after_errors"].default is None and parameters["open_after_errors"].kind.name == "KEYWORD_ONLY"
    assert parameters["open_for_s"].default == 60.0
    assert "health_moves" in [key for key, _ in RECORD_KEYS]


def test_the_section_stays_under_its_cap_and_its_links_resolve():
    text = README.read_text(encoding="utf-8")
    # v1.851 (row T115): v1.850's section read through without_v1_851; v1.851's own is 29,747
    # (tests/test_health_readme_v1_851.py)
    assert size(without_v1_851(text), PRODUCTION) == SECTION_V1_849 + ADDED_V1_850 == 29_997 <= PRODUCTION_CAP_V1_629 == 30_000
    assert "\n## 7. Execution with fallback (`executor.py`)\n" in DESIGN.read_text(encoding="utf-8")
    assert link_problems(text) == []
    # the lesson it links holds Harvey's outage quote
    lessons = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    # review iter-756 nit 1: bounded by the next heading of either level
    lesson = lessons.split("\n### Tenant policy and provider health are routing inputs\n", 1)[1].split("\n#", 1)[0]
    assert "or an outage, Harvey can route work to an alternative model without disrupting" in lesson


@pytest.mark.parametrize("lines, rounded", [(11_499, 11_000), (11_500, 12_000), (12_146, 12_000), (12_499, 12_000),
                                            (12_500, 13_000)])
def test_nearest_thousand_rounds_a_half_up(lines, rounded):
    assert nearest_thousand(lines) == rounded


def test_the_package_line_is_the_line_count_rounded_to_the_nearest_thousand():
    line = README.read_text(encoding="utf-8").split("\n")[4]  # README.md:5
    stated = int(PACKAGE_LINE.fullmatch(line)[1].replace(",", ""))
    assert stated == nearest_thousand(package_lines(ROOT / "model_routing"))
    # v1.850: 12,146 lines (`wc -l`), so `about 12,000`; from v1.900 (row DEADLINE6b) 12,514, so `about 13,000`,
    # and v1.850's line is one step back (without_v1_900, tests/test_executor_time_left_pair.py); from v1.1000
    # (row STATS1) 13,551, so `about 14,000`, and v1.900's line is one step back (without_v1_1000); from v1.1075
    # (row TAG1b) 14,518, so `about 15,000`, and v1.1000's line is one step back (without_v1_1075); from v1.1189
    # (row PROV1) 15,543, so `about 16,000`, and v1.1075's line is one step back (without_v1_1189)
    assert line + "\n" == PACKAGE_LINE_V1_1189 and without_v1_1189(line + "\n") == PACKAGE_LINE_V1_1075
    assert without_v1_1075(line + "\n") == PACKAGE_LINE_V1_1000  # without_v1_1075 reads through without_v1_1189
    assert without_v1_1000(line + "\n") == PACKAGE_LINE_V1_900  # without_v1_1000 reads through without_v1_1075
    assert without_v1_900(line + "\n") == PACKAGE_LINE_V1_850  # without_v1_900 reads through without_v1_1000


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
    # v1.851 (row T115): its bullet comes right after this one (tests/test_health_readme_v1_851.py)
    assert lines[at + 1].startswith("- v1.851 README room and the health rule's scope (row T115, ")
    # v1.852 (row T116): its bullet comes after v1.851's (tests/test_health_readme_v1_852.py)
    assert lines[at + 2].startswith("- v1.852 README pair sentence and a routed call's trial give-back (row T116, ")
    # v1.853 (row T117): its bullet comes after v1.852's (tests/test_design_5_2_v1_853.py)
    assert lines[at + 3].startswith("- v1.853 v1.852's amended clauses and its test tidy-ups (row T117, ")
    # v1.869 (row DOC72): its bullet comes after v1.853's (tests/test_readme_room_v1_869.py)
    assert lines[at + 4].startswith("- v1.869 README room (row DOC72, ")
    assert lines[at + 6].startswith("- v1.872 README 503 close (row DOC76, ")  # v1.870 (row DOC73): its bullet before
    assert lines[at + 7].startswith("- v1.875 README a limiter of your own (row BUDGET7b, ")  # from v1.875
    assert lines[at + 8].startswith("- v1.885 README outage replay (row DOC77; ")  # from v1.885
    assert lines[at + 9].startswith("- v1.886 README whole-call deadline (row DOC78, ")  # from v1.886
    assert lines[at + 10].startswith("- v1.887 README deadline record under a monitor (row T130, ")  # from v1.887
    assert lines[at + 11].startswith("- v1.888 README deadline runs on (row T131, ")  # from v1.888
    assert lines[at + 12].startswith("- v1.895 README deadline count (row DOC80; ")  # from v1.895
    assert lines[at + 13].startswith("- v1.897 README workflow deadline (row DOC81; ")  # from v1.897
    assert lines[at + 14].startswith("- v1.898 README hand-off deadline (row DOC82; ")  # from v1.898
    assert lines[at + 15].startswith("- v1.902 README pair deadline (row DOC83; ")  # from v1.902
    assert lines[at + 16].startswith("- v1.907 README later-call deadline (row DOC84; ")  # from v1.907
    assert lines[at + 17].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909
    assert lines[at + 18].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 19].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 21].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 22].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 23].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 24].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 25].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 26].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 27].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 28].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 29].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 30].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")  # v1.872 (row DOC76), v1.875 (row BUDGET7b) and v1.885 (row DOC77): their bullets before
    assert mine.startswith("- v1.850 README health rule (row DOC70, review iter-756 must-fix 1 and 2; 7 v1.836 to "
                           "v1.841): `## Running it in production` gains one paragraph of 508 bytes, right after the "
                           "one on rate limits (4.6 v1.804, restated at v1.820) ")
    for words in ("that the rule is off by default;",
                  "opens a model after N `ProviderError`s in a row, with no answer between (7 v1.836)",
                  "each skip in `health_moves`, since a route reads its open models once (7 v1.841)",
                  "and that a shadow on it is shed (7 v1.839)",
                  "then one trial at a time may call it, an answer closing it and an error opening it again (7 v1.840)",
                  "a pair's harness calls neither read nor feed the rule;",
                  "The section is then 29,997 of its 30,000-byte cap (v1.629), so the README sentence row HEALTH2 or "
                  "BUDGET7 adds needs room made first.",
                  "README's package line says `about 12,000 lines`, since model_routing/*.py is 12,146 lines",
                  "rounded to the nearest thousand, a half rounding up",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_health_readme.py.") and mine.isascii()
    assert len(mine.encode("utf-8")) <= 5_000
    seven = DESIGN.read_text(encoding="utf-8").split("\n## 7. ", 1)[1].split("\n## 8. ", 1)[0]
    assert "v1.850" not in seven


def test_the_changelog_holds_v1_850_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_850_and_the_status_line_leads_with_it until v1.851 (row T115), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.852 (row T116), then
    # ..._comes_third_in_the_status_line until v1.853 (row T117), then ..._comes_fourth_in_the_status_line until
    # v1.854 (row E28f), then ..._comes_fifth_in_the_status_line until v1.855 (row T119), whose clause pushed it off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-341]
    assert last.startswith("- v1.850 (2026-12-07): docs and tests (5.2, row DOC70). README's production section "
                           "gains one paragraph after the one on rate limits: the health rule, off by default, ")
    for words in ("opens a model after `open_after_errors` errors in a row,",
                  "a route starting while it is open passes it, each skip in `health_moves`,",
                  "a shadow on it is shed, pair harnesses ignore it and one trial at a time may call it.",
                  " The package line says `about 12,000 lines`, model_routing/*.py being 12,146,",
                  "rounded to the nearest thousand;"):
        assert last.count(words) == 1, words
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    # review iter-756 should-fix 3: byte counts stay in DESIGN, the tests and the commit message (CHANGELOG.md:5)
    assert "bytes" not in last and "29,99" not in last
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.850 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    # v1.851 (row T115) led the Status line with v1.850 second (tests/test_health_readme_v1_851.py); the newest
    # version leads (each version moves this pin)
    assert status.startswith("Status: v1.1190, 2027-01-01 (v1.1190, ")
    # from v1.854 (row E28f) its clause ended the Status line; from v1.855 (row T119) it has left it, and v1.851's
    # ends it; from v1.856 (row T120) v1.852's
    assert "; v1.850, " not in status and "and its package line says about 12,000 lines (row DOC70)" not in status
    # from v1.857 (row E29a) v1.852's clause has left the line too, and v1.853's ends it
    # from v1.858 (row E29b) v1.853's clause has left the line too, and v1.854's ends it
    # from v1.859 (row T121) v1.854's clause has left the line too, and v1.855's ends it
    # from v1.860 (row T122) v1.855's clause has left the line too, and v1.856's ends it
    # from v1.861 (row E29c) v1.856's clause has left the line too, and v1.857's ends it
    # from v1.862 (row DOC71) v1.857's clause has left the line too, and v1.858's ends it
    # from v1.863 (row E30a) v1.858's clause has left the line too, and v1.859's ends it
    # from v1.864 (row T124) v1.859's clause has left the line too, and v1.860's ends it
    # from v1.865 (row DOC75) v1.860's clause has left the line too, and v1.861's ends it
    # from v1.866 (row T125) v1.861's clause has left the line too, and v1.862's ends it
    # later versions pushed more off; the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert status.endswith("recorded, as a provider completion's counts are (row PAIRTOK1); earlier versions are in "
                           "CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and "; v1.845, " not in status
