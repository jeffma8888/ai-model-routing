"""DESIGN 12.4 v1.922 (row ENSEMBLE4c, review iter-857 should-fix 2): LLMRouterBench's panel bound beside RouterBench's.

From v1.919 README's `--panel-oracle-k` bullet (tests/test_readme_panel_bound_v1_919.py) and from v1.913 the research
note's Fusion line quoted RouterBench's bound alone, at bars 0.7 and 0.8 in the note, the two bars where
LLMRouterBench's bound (v1.920, `evidence/llmrouterbench/RESULTS.md` `## Panel bound`) reads the other way: dearer than
`best_on_calibration` at 0.7 where RouterBench's is cheaper, and its success above at 0.8 where RouterBench's is
below. From v1.922 the bullet goes on to LLMRouterBench's bound at the bars both matrices hold (0.6, 0.7 and 0.8) and
the note's line quotes it at 0.7 and 0.8 after RouterBench's sentence, each with a link to that section. Every number
is built here from `evidence/llmrouterbench/panel.json`'s `cost_effective` rows; the README less v1.922's words is
v1.921's byte for byte, and every README transcript keeps its bytes. A docs slice: no package module changes.
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

from test_readme_evidence_budget import CAPS, measure
from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, anchors, link_problems, size
from test_readme_trim import (GROWN_V1_922, LLMROUTERBENCH_PANEL_V1_922, PANEL_BULLET_V1_919, PANEL_BULLET_V1_922,
                              README_SHA256_V1_921, without_v1_922)
from test_readme_trim import GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980  # v1.927 (row DEL1ic2)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NOTE = ROOT / "research" / "production-lessons.md"
PANEL = ROOT / "evidence" / "llmrouterbench" / "panel.json"
RB_PANEL = ROOT / "evidence" / "routerbench" / "panel.json"
LRB_RESULTS = ROOT / "evidence" / "llmrouterbench" / "results.json"
LRB_MD = ROOT / "evidence" / "llmrouterbench" / "RESULTS.md"
SUBSECTION = "### Check the choice on items the router never saw"
NEXT = "### Inline or sub-agent"
FUSION = "### A panel of models can beat the best single model: score both on the same items, at their cost\n"
SHARED = ("0.6", "0.7", "0.8")  # the bars both panel files hold
NOTE_BARS = ("0.7", "0.8")
RB_SENTENCE_END = "at bar 0.8 (288 cells): a ceiling on picking a member's own answer, never a fused panel's score. "
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
ROUTERBENCH_V1_921, PRODUCTION_V1_921 = 4_567, 29_970  # v1.919's sizes, which v1.922 keeps


def _read(path):
    return path.read_text(encoding="utf-8")


def listed(words):
    return ", ".join(words[:-1]) + " and " + words[-1]


def _row(data, bar, flavor="cost_effective"):
    [row] = [r for r in data["panel_oracle"] if (r["bar"], r["flavor"]) == (float(bar), flavor)]
    return row


def _s(row, strategy):
    return f"{row['success'][strategy]:.3f}"


def _c(row, strategy):
    return f"{row['cost_per_item_usd'][strategy]:.6f}"


def readme_words(data, tasks):
    """LLMROUTERBENCH_PANEL_V1_922 from panel.json: each shared bar's `cost_effective` row, whose bound,
    `best_on_calibration` and cells its `cost_blind` row repeats, since neither reads the flavor."""
    rows = [_row(data, b) for b in SHARED]
    for bar, row in zip(SHARED, rows):
        other = _row(data, bar, "cost_blind")
        assert other["cells"] == row["cells"], bar
        for strategy in ("panel_oracle", "best_on_calibration"):
            assert (_s(other, strategy), _c(other, strategy)) == (_s(row, strategy), _c(row, strategy)), (bar, strategy)
    assert {r["k"] for r in rows} == {3}
    total = tasks * len(data["config"]["seeds"])
    return (f", and on LLMRouterBench, at the bars both matrices hold, {listed(list(SHARED))} "
            f"({listed([str(r['cells']) for r in rows])} of its {total} task and seed cells), it gives "
            f"{listed([_s(r, 'panel_oracle') for r in rows])} at {listed([_c(r, 'panel_oracle') for r in rows])} USD "
            f"an item, against {listed([_s(r, 'best_on_calibration') for r in rows])} at "
            f"{listed([_c(r, 'best_on_calibration') for r in rows])} "
            "([RESULTS.md](evidence/llmrouterbench/RESULTS.md#panel-bound)), so whether the bound is above "
            "`best_on_calibration`, and at what cost, depends on the matrix and the bar")


def note_sentence(data, rb):
    """The Fusion line's LLMRouterBench sentence from the two panel files; the readings it states are asserted."""
    seeds = len(data["config"]["seeds"])
    assert seeds == len(rb["config"]["seeds"]) == 50
    (k,) = {r["k"] for r in data["panel_oracle"]}
    h7, h8 = (_row(data, b) for b in NOTE_BARS)
    r7, r8 = (_row(rb, b) for b in NOTE_BARS)
    # 0.7: dearer here, cheaper there; 0.8: success above here, below there
    assert float(_c(h7, "panel_oracle")) > float(_c(h7, "best_on_calibration"))
    assert float(_c(r7, "panel_oracle")) < float(_c(r7, "best_on_calibration"))
    assert float(_s(h8, "panel_oracle")) > float(_s(h8, "best_on_calibration"))
    assert float(_s(r8, "panel_oracle")) < float(_s(r8, "best_on_calibration"))
    return (f"On LLMRouterBench, counted the same way at k {k} over {seeds} seeds "
            "([its RESULTS.md](../evidence/llmrouterbench/RESULTS.md#panel-bound)), the bound is "
            f"{_s(h7, 'panel_oracle')} at {_c(h7, 'panel_oracle')} USD an item against {_s(h7, 'best_on_calibration')} "
            f"at {_c(h7, 'best_on_calibration')} at bar 0.7 ({h7['cells']} cells), and {_s(h8, 'panel_oracle')} at "
            f"{_c(h8, 'panel_oracle')} against {_s(h8, 'best_on_calibration')} at {_c(h8, 'best_on_calibration')} at "
            f"bar 0.8 ({h8['cells']} cells): dearer than the best model on calibration at 0.7, where RouterBench's is "
            "cheaper, and its success above at 0.8, where RouterBench's is below, so which is ahead, and at what cost, "
            "depends on the matrix and the bar.")


def _tasks():
    return len(json.loads(_read(LRB_RESULTS))["tasks"])


def fusion_line(note):
    lesson = note.split(FUSION, 1)[1].split("\n### ", 1)[0]
    [line] = [l for l in lesson.split("\n") if l.startswith("- In this library:")]
    return line


def changelog_line(version):
    lines = [line for line in _read(CHANGELOG).split("\n") if line.startswith(f"- {version} (")]
    assert len(lines) == 1, version
    return lines[0]


def design_12_4():
    design = _read(DESIGN)
    assert design.count("\n### 12.4 CLI\n") == 1
    return design.split("\n### 12.4 CLI\n", 1)[1].split("\n### ", 1)[0]


# --- the README bullet --------------------------------------------------------------------------------------------

def test_the_bullet_s_llmrouterbench_words_are_built_from_panel_json():
    assert readme_words(json.loads(_read(PANEL)), _tasks()) == LLMROUTERBENCH_PANEL_V1_922
    assert PANEL_BULLET_V1_922 == PANEL_BULLET_V1_919 + LLMROUTERBENCH_PANEL_V1_922


def test_the_readme_s_reading_it_list_ends_with_the_v1_922_bullet():
    text = _read(README)
    body = text.split("\n" + SUBSECTION + "\n", 1)[1].split("\n### ", 1)[0]
    assert body.rstrip("\n").split("\n")[-1] == PANEL_BULLET_V1_922
    assert text.count(PANEL_BULLET_V1_922) == 1
    assert ("\n" + PANEL_BULLET_V1_922 + "\n\n" + NEXT + "\n") in text


def test_both_links_of_the_bullet_resolve_to_a_panel_bound_section():
    assert link_problems(PANEL_BULLET_V1_922) == []
    assert "panel-bound" in anchors(_read(LRB_MD))
    assert PANEL_BULLET_V1_922.count("RESULTS.md#panel-bound)") == 2
    assert "\u2013" not in PANEL_BULLET_V1_922 and "\u2014" not in PANEL_BULLET_V1_922


def test_the_readme_less_v1_922_has_v1_921_s_bytes_and_every_transcript_its_own():
    text = _read(README)
    assert hashlib.sha256(without_v1_922(text).encode("utf-8")).hexdigest() == README_SHA256_V1_921
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_922(text)) != []
    assert len(text.encode("utf-8")) - len(without_v1_922(text).encode("utf-8")) == GROWN_V1_922 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980  # from v1.927
    assert without_v1_922(without_v1_922(text)) == without_v1_922(text) != text
    assert without_v1_922("no such bullet") == "no such bullet"


def test_the_capped_sections_keep_their_bytes():
    text, before = _read(README), without_v1_922(_read(README))
    assert [dict(measure(t))["RouterBench"] for t in (text, before)] == [ROUTERBENCH_V1_921] * 2
    assert [size(t, PRODUCTION) for t in (text, before)] == [PRODUCTION_V1_921 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035, PRODUCTION_V1_921]  # from v1.927 (row DEL1ic2)
    assert CAPS["routing"] == 4_600 and PRODUCTION_CAP_V1_629 == 30_000


@pytest.mark.parametrize("bar, flavor, key, strategy", [
    ("0.6", "cost_effective", "cells", None),
    ("0.7", "cost_effective", "success", "panel_oracle"),
    ("0.8", "cost_effective", "cost_per_item_usd", "best_on_calibration"),
])
def test_a_changed_number_in_panel_json_changes_the_bullet(bar, flavor, key, strategy):
    """Each change is made in both flavors' rows of its bar, which share the number, so the words are built and
    differ."""
    data = json.loads(_read(PANEL))
    for f in ("cost_effective", "cost_blind"):
        row = _row(data, bar, f)
        if strategy is None:
            row[key] += 1
        else:
            row[key][strategy] += 0.001
    assert readme_words(data, _tasks()) != LLMROUTERBENCH_PANEL_V1_922


def test_a_cost_blind_row_that_disagrees_is_refused():
    data = json.loads(_read(PANEL))
    _row(data, "0.7", "cost_blind")["success"]["panel_oracle"] += 0.001
    with pytest.raises(AssertionError, match=re.escape("('0.7', 'panel_oracle')")):
        readme_words(data, _tasks())


# --- the note's Fusion line ---------------------------------------------------------------------------------------

def test_the_fusion_line_quotes_llmrouterbench_s_bound_after_routerbench_s_sentence():
    line = fusion_line(_read(NOTE))
    sentence = note_sentence(json.loads(_read(PANEL)), json.loads(_read(RB_PANEL)))
    assert line.count(RB_SENTENCE_END + sentence + " A cascade, ") == 1
    assert link_problems(sentence, root=NOTE.parent) == []
    assert "\u2013" not in sentence and "\u2014" not in sentence


def test_the_note_s_readings_follow_the_files():
    rb = json.loads(_read(RB_PANEL))
    data = json.loads(_read(PANEL))
    _row(data, "0.8", "cost_effective")["success"]["panel_oracle"] = 0.8
    with pytest.raises(AssertionError):
        note_sentence(data, rb)
    data = json.loads(_read(PANEL))
    _row(data, "0.7", "cost_effective")["cost_per_item_usd"]["best_on_calibration"] += 0.001
    assert note_sentence(data, rb) != note_sentence(json.loads(_read(PANEL)), rb)


# --- DESIGN 12.4 and the changelog ----------------------------------------------------------------------------------

def test_design_12_4_states_v1_922_in_the_v1_919_bullet_and_v1_913_names_the_routerbench_sentence():
    lines = design_12_4().split("\n")
    [v1_919] = [l for l in lines if l.startswith("- v1.919 README (row DOC91")]
    assert ("From v1.922 (row ENSEMBLE4c, review iter-857 should-fix 2) the bullet goes on to LLMRouterBench's bound "
            "(v1.920) at the bars both matrices hold, 0.6, 0.7 and 0.8: ") in v1_919
    assert "`tests/test_readme_panel_bound_v1_922.py` builds both from that file. " in v1_919
    [v1_913] = [l for l in lines if l.startswith("- v1.913 RouterBench panel bound (row ENSEMBLE2")]
    assert "of `research/production-lessons.md`'s Fusion line's RouterBench sentence from the blocks" in v1_913
    assert "Fusion line from the blocks" not in v1_913


def test_the_changelog_holds_v1_922_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_922_and_its_clause_comes_second_in_the_status_line until v1.929 (row DOC98, review iter-862 nit 5)
    # named test_the_changelog_ends_with_v1_922_and_the_status_line_leads_with_it until v1.923 (row DEL1ia), whose
    # line follows it and whose clause leads
    line = changelog_line("v1.922")
    assert _read(CHANGELOG).rstrip("\n").split("\n")[-279] == line  # from v1.1200 (row STATSKEY1)
    assert line.startswith("- v1.922 (2026-12-12): docs and tests (12.4, row ENSEMBLE4c, review iter-857 should-fix "
                           "2). README's `--panel-oracle-k` bullet goes on to LLMRouterBench's panel bound ")
    assert line.endswith(" No package module, README transcript or results file changes.")
    assert len(line.encode("utf-8")) <= 600 and not re.search(r"\d+ bytes", line)
    status = next(l for l in _read(DESIGN).split("\n") if l.startswith("Status: "))
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")
    # v1.922's clause ended the line from v1.926 (row DEL1ic1), which pushed v1.921's off, until v1.927's (row
    # DEL1ic2) pushed it off; the line's last clause is the one the endswith below names
    assert "; v1.922, " not in status and "(row ENSEMBLE4c)" not in status
    assert status.endswith(" (row WFSTEP1); earlier versions are in CHANGELOG.md)")
    assert "; v1.917, " not in status and "(row DOC93)" not in status
