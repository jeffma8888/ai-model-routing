"""DESIGN 12.4 v1.919 (row DOC91): README names `--panel-oracle-k` and what RouterBench's panel bound found.

From v1.912 `model-routing evaluate --panel-oracle-k K` prints a panel bound (12.4 v1.912, 12.3 v1.910) and from v1.913
evidence/routerbench/RESULTS.md `## Panel bound` commits it on RouterBench, but no README line named the option or the
bound. From v1.919 the Reading it list of `### Check the choice on items the router never saw`, where the README names
`evaluate`'s options, ends with one bullet (PANEL_BULLET_V1_919): what the option adds, its scope (a ceiling on picking
a member's own answer, never a fused panel's score, 12.3 v1.911), and each bar's cells, bound and `best_on_calibration`
success and cost per prompt, built here from RESULTS.md's `cost_effective` blocks, with a link to that section. No cap
holds that subsection; `### RouterBench` (12.8 v1.473) and `## Running it in production` were 33 and 30 bytes under
theirs. The README less the bullet is v1.918's byte for byte (without_v1_919), and every README transcript keeps its
bytes. A docs slice: no package module changes.
"""

import hashlib
import re
from pathlib import Path

import pytest

from test_readme_evidence_budget import CAPS, SECTION, measure
from test_readme_production import CHOSEN, PRODUCTION, PRODUCTION_CAP_V1_629, anchors, link_problems, size
from test_readme_trim import GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980  # v1.927 (row DEL1ic2)
from test_readme_trim import (COST_PER_CORRECT_LEAD, GROWN_V1_922, PANEL_BULLET_V1_919, README_SHA256_V1_908,
                              README_SHA256_V1_918, without_v1_909, without_v1_919, without_v1_922)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
RESULTS = ROOT / "evidence" / "routerbench" / "RESULTS.md"
NOTE = ROOT / "research" / "production-lessons.md"
SUBSECTION = "### Check the choice on items the router never saw"
NEXT = "### Inline or sub-agent"
SCOPE = "a ceiling on picking a member's own answer, never a fused panel's score"
ROUTERBENCH_V1_918, PRODUCTION_V1_918 = 4_567, 29_970  # DESIGN 12.4 v1.919's stated sizes
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
HEAD = re.compile(r"bar (\S+), (cost_effective|cost_blind), panel oracle k=(\d+)")
ROW = re.compile(r"(panel_oracle|routed|oracle|best_on_calibration) +(\d\.\d{3}) +(\d\.\d{6})")
CELLS = re.compile(r"cells: (\d+), pooled over their held-out items, not the table above's means over seeds")
TOTAL = re.compile(r"1,810 of the ([\d,]+) \((\d+) evals, (\d+) seeds\) at bar 0\.6")
TEMPLATE = (
    "- `--panel-oracle-k K` adds, after each table, a bound on a panel of K models: in each (task, seed) cell where at "
    "least K models clear the bar on the calibration half, the K cheapest of them by mean calibration cost, a held-out "
    "item counted right when any member got it right, every member's cost charged and no judge's, pooled over the "
    "cells' held-out items; it is " + SCOPE + " (`DESIGN.md` 12.3), and on RouterBench `--panel-oracle-k {k}` at bars "
    "{bars} ({cells} of its {total} eval and seed cells) gives {ps} at {pc} USD a prompt, against {bs} at {bc} for "
    "`best_on_calibration` on the same cells ([RESULTS.md](evidence/routerbench/RESULTS.md#panel-bound))")


def _read(path):
    return path.read_text(encoding="utf-8")


def listed(words):
    return ", ".join(words[:-1]) + " and " + words[-1]


def panel_section(md):
    assert md.count("\n## Panel bound\n") == 1
    return md.split("\n## Panel bound\n", 1)[1].split("\n## ", 1)[0]


def blocks(md):
    """Each panel block of RESULTS.md's `## Panel bound` text block as (bar, flavor, k, rows, cells), in its order;
    rows maps a strategy to its (success, cost) words as printed."""
    section = panel_section(md)
    text = section.split("\n```text\n", 1)[1].split("\n```", 1)[0]
    found = []
    for block in text.split("\n\n"):
        lines = block.split("\n")
        head = HEAD.fullmatch(lines[0])
        assert head, lines[0]
        rows = {m[1]: (m[2], m[3]) for m in (ROW.fullmatch(line) for line in lines[3:7]) if m}
        assert list(rows) == ["panel_oracle", "routed", "oracle", "best_on_calibration"], lines[0]
        cells = CELLS.fullmatch(lines[7])
        assert cells, lines[7]
        found.append((head[1], head[2], int(head[3]), rows, int(cells[1])))
    return found


def built(md):
    """PANEL_BULLET_V1_919 from RESULTS.md: the `cost_effective` block of each bar, in order, whose bound and
    `best_on_calibration` rows and cells the bar's `cost_blind` block repeats, since neither reads the flavor."""
    found = blocks(md)
    effective = [b for b in found if b[1] == "cost_effective"]
    blind = {b[0]: b for b in found if b[1] == "cost_blind"}
    assert [b[0] for b in effective] == list(blind)
    for bar, _, k, rows, cells in effective:
        other = blind[bar]
        assert (other[2], other[4]) == (k, cells), bar
        for strategy in ("panel_oracle", "best_on_calibration", "oracle"):
            assert other[3][strategy] == rows[strategy], (bar, strategy)
    (k,) = {b[2] for b in effective}
    total = TOTAL.search(panel_section(md))
    assert total and int(total[1].replace(",", "")) == int(total[2]) * int(total[3])
    return TEMPLATE.format(
        k=k, bars=listed([b[0] for b in effective]), cells=listed([f"{b[4]:,}" for b in effective]), total=total[1],
        ps=listed([b[3]["panel_oracle"][0] for b in effective]), pc=listed([b[3]["panel_oracle"][1] for b in effective]),
        bs=listed([b[3]["best_on_calibration"][0] for b in effective]),
        bc=listed([b[3]["best_on_calibration"][1] for b in effective]))


def changelog_line(version):
    lines = [line for line in _read(CHANGELOG).split("\n") if line.startswith(f"- {version} (")]
    assert len(lines) == 1, version
    return lines[0]


def design_12_4():
    design = _read(DESIGN)
    assert design.count("\n### 12.4 CLI\n") == 1
    return design.split("\n### 12.4 CLI\n", 1)[1].split("\n### ", 1)[0]


# --- the bullet, from RESULTS.md --------------------------------------------------------------------------------------

def test_the_bullet_is_built_from_results_md_s_panel_blocks():
    md = _read(RESULTS)
    assert [(b[0], b[1]) for b in blocks(md)] == [(bar, flavor) for bar in ("0.6", "0.7", "0.8", "0.9")
                                                  for flavor in ("cost_effective", "cost_blind")]
    assert built(md) == PANEL_BULLET_V1_919


def test_the_readme_s_reading_it_list_ends_with_the_bullet():
    # from v1.922 (row ENSEMBLE4c) the bullet goes on to LLMRouterBench's bound
    # (tests/test_readme_panel_bound_v1_922.py), so this reads it as v1.919 had it
    text = without_v1_922(_read(README))
    assert text.count("\n" + SUBSECTION + "\n") == 1
    body = text.split("\n" + SUBSECTION + "\n", 1)[1].split("\n### ", 1)[0]
    lines = body.rstrip("\n").split("\n")
    assert lines[-1] == PANEL_BULLET_V1_919 and lines[-2].startswith(COST_PER_CORRECT_LEAD)
    assert text.count(PANEL_BULLET_V1_919) == 1
    assert ("\n" + PANEL_BULLET_V1_919 + "\n\n" + NEXT + "\n") in text


def test_the_bullet_s_link_resolves_to_the_panel_bound_section():
    assert link_problems(PANEL_BULLET_V1_919) == []
    assert "panel-bound" in anchors(_read(RESULTS))
    assert PANEL_BULLET_V1_919.endswith("([RESULTS.md](evidence/routerbench/RESULTS.md#panel-bound))")


def test_the_scope_is_the_one_design_and_the_note_state():
    assert SCOPE in PANEL_BULLET_V1_919
    assert "so it is a ceiling on picking a member's own answer, which a fused answer can beat" in _read(DESIGN)
    assert ": " + SCOPE + "." in _read(NOTE)
    assert "\u2013" not in PANEL_BULLET_V1_919 and "\u2014" not in PANEL_BULLET_V1_919


@pytest.mark.parametrize("old, new, count", [
    ("panel_oracle         0.941    0.000542", "panel_oracle         0.942    0.000542", 2),
    ("best_on_calibration  0.958    0.000872", "best_on_calibration  0.958    0.000873", 2),
    ("cells: 288, pooled", "cells: 289, pooled", 2),
    ("1,810 of the 3,250 (65 evals", "1,810 of the 3,300 (66 evals", 1),
])
def test_a_changed_number_in_results_md_changes_the_bullet(old, new, count):
    """Each change is made in both blocks of its bar, which share the number, so the bullet is built and differs."""
    md = _read(RESULTS)
    assert md.count(old) == count
    assert built(md.replace(old, new)) != PANEL_BULLET_V1_919


def test_a_cost_blind_block_that_disagrees_is_refused():
    """Each mutant keeps every block's layout (blocks reads all eight), so the error is built's own check: the
    bar's two flavors disagree on the bound, or the total is not evals times seeds. Until review iter-856
    should-fix 1 the first splice also cut the row's newline, so blocks' row check raised instead."""
    md = _read(RESULTS)
    first = md.index("bar 0.7, cost_blind, panel oracle k=3")
    old, new = "panel_oracle         0.941    0.000542", "panel_oracle         0.940    0.000542"
    at = md.index(old, first)
    mutant = md[:at] + new + md[at + len(old):]
    assert len(mutant) == len(md) and len(blocks(mutant)) == 8
    with pytest.raises(AssertionError, match=re.escape("('0.7', 'panel_oracle')")):
        built(mutant)
    mutant = md.replace("1,810 of the 3,250 (65 evals, 50 seeds)", "1,810 of the 3,251 (65 evals, 50 seeds)")
    assert mutant != md and len(blocks(mutant)) == 8
    with pytest.raises(AssertionError):
        built(mutant)


# --- the README less the bullet, and the caps ---------------------------------------------------------------------

def test_the_readme_less_v1_919_has_v1_918_s_bytes_and_every_transcript_its_own():
    text = _read(README)
    assert hashlib.sha256(without_v1_919(text).encode("utf-8")).hexdigest() == README_SHA256_V1_918
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_919(text)) != []
    # without_v1_909 reads through without_v1_919, so it still gives v1.908's bytes
    assert hashlib.sha256(without_v1_909(text).encode("utf-8")).hexdigest() == README_SHA256_V1_908


def test_without_v1_919_returns_a_text_without_the_bullet_as_it_is():
    text = _read(README)
    assert without_v1_919(without_v1_919(text)) == without_v1_919(text) != text
    assert without_v1_919("no such bullet") == "no such bullet"
    # from v1.922 (row ENSEMBLE4c) without_v1_919 also takes off v1.922's words (GROWN_V1_922), and from v1.927
    # (row DEL1ic2) v1.927's (GROWN_V1_927)
    assert len(text.encode("utf-8")) - len(without_v1_919(text).encode("utf-8")) == len(
        (PANEL_BULLET_V1_919 + "\n").encode("utf-8")) + GROWN_V1_922 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980


def test_the_capped_sections_keep_their_bytes_and_design_states_them():
    text, before = _read(README), without_v1_919(_read(README))
    routerbench = [dict(measure(t))["RouterBench"] for t in (text, before)]
    production = [size(t, PRODUCTION) for t in (text, before)]
    assert routerbench == [ROUTERBENCH_V1_918] * 2 and CAPS["routing"] == 4_600
    assert production == [PRODUCTION_V1_918 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035, PRODUCTION_V1_918] and PRODUCTION_CAP_V1_629 == 30_000  # from v1.927
    assert [size(t, CHOSEN) for t in (text, before)][0] == size(before, CHOSEN)
    assert [size(t, SECTION) for t in (text, before)][0] == size(before, SECTION)
    assert SUBSECTION not in (CHOSEN, PRODUCTION, SECTION)
    bullet = [line for line in design_12_4().split("\n") if line.startswith("- v1.919 README (row DOC91")]
    assert len(bullet) == 1
    assert f"`### RouterBench`, {ROUTERBENCH_V1_918:,} of its {CAPS['routing']:,}-byte cap (12.8 v1.473)" in bullet[0]
    assert f"`## Running it in production`, {PRODUCTION_V1_918:,} of its {PRODUCTION_CAP_V1_629:,}," in bullet[0]
    line = changelog_line("v1.919")
    gaps = (CAPS["routing"] - ROUTERBENCH_V1_918, PRODUCTION_CAP_V1_629 - PRODUCTION_V1_918)
    assert gaps == (33, 30) and "have no room for it under their caps" in line
    # CHANGELOG.md's header keeps byte counts in DESIGN, the tests and the commit message (review iter-856
    # should-fix 2), so the line names no number of bytes
    assert not re.search(r"\d+ bytes", line)


def test_design_12_4_holds_the_v1_919_bullet_and_the_changelog_names_it():
    # named test_design_12_4_ends_with_the_v1_919_bullet_and_the_changelog_names_it until v1.920 (row ENSEMBLE4a),
    # whose bullet follows it
    lines = [line for line in design_12_4().strip("\n").split("\n") if line.startswith("- ")][:-1]
    assert lines[-1].startswith("- v1.919 README (row DOC91, SCOUT iter 850): the Reading it list of "
                                "`### Check the choice on items the router never saw` ends with one bullet on "
                                "`--panel-oracle-k K` (v1.912)")
    assert lines[-2].startswith("- v1.915 RouterBench panel rerun (row ENSEMBLE3b")
    assert lines[-1].endswith("`tests/test_readme_panel_bound_v1_919.py` builds the bullet from those blocks and "
                              "checks it byte for byte, and that the README less the bullet is v1.918's")
    line = changelog_line("v1.919")
    assert line.startswith("- v1.919 (2026-12-12): docs and tests (12.4, row DOC91). README's `evaluate` Reading it "
                           "list ends with a bullet naming `--panel-oracle-k K`, its scope, a ceiling on picking a "
                           "member's own answer and never a fused panel's score, ")
    assert line.endswith(" No package module, README transcript or results file changes.")
    assert len(line.encode("utf-8")) <= 600
