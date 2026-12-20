"""DESIGN 12.4 v1.913 (row ENSEMBLE2, review iter-848 should-fix 1): RouterBench's panel bound as public evidence.

`evidence/routerbench/RESULTS.md` gains `## Panel bound`, between `## Sensitivity: graded evals` and `## Caveats`:
what `model-routing evaluate --panel-oracle-k 3` (12.4 v1.912) bounds at bars 0.6 to 0.9 over 50 seeds, its scope,
a reading per bar, the 8 panel blocks of that output verbatim and a `bash` block of the commands. No results file
holds the blocks and the `evidence` workflow does not rerun them, so these tests check the blocks' layout and sums,
build every number of the section's bullets and of the research note's Fusion line from them, and, with
`ROUTERBENCH_PKL` set (a convert and an evaluate of about 15 s), rebuild them from the pinned file byte for byte.
From v1.914 (row ENSEMBLE3a) `evidence/routerbench/panel.json` holds the blocks' rows and its `--table` prints them
(tests/test_evidence_routerbench_panel_file.py), so the section's line after the blocks names it and its `bash`
block ends with the script's two lines. From v1.915 (row ENSEMBLE3b) the `evidence` workflow reruns those commands
(tests/test_evidence_workflow.py), so that line says so and 12.4's v1.913 bullet no longer says it does not.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "evidence" / "routerbench" / "RESULTS.md"
NOTE = ROOT / "research" / "production-lessons.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
HEADING = "Panel bound"
BARS = ("0.6", "0.7", "0.8", "0.9")
FLAVORS = ("cost_effective", "cost_blind")
STRATEGIES = ("panel_oracle", "routed", "oracle", "best_on_calibration")
COMMAND = ("model-routing evaluate --outcomes routerbench-matrix.jsonl --bar 0.6 0.7 0.8 0.9 --seeds 50 "
           "--panel-oracle-k 3")
CELLS_TEXT = ", pooled over their held-out items, not the table above's means over seeds"
# the text block's bytes, so a hand edit of the quoted output fails without the pinned file (review iter-849
# should-fix 3); restate only with a fresh run of COMMAND, which the gated test below compares byte for byte
BLOCK_BYTES = 5_220
BLOCK_SHA256 = "0b587e1d41aae9ec1b3443337bb29e90e5f4090597d17bb115273728f4df2920"
FUSION = "### A panel of models can beat the best single model: score both on the same items, at their cost\n"


def text():
    return NOTES.read_text(encoding="utf-8")


def section():
    md = text()
    assert md.count(f"\n## {HEADING}\n") == 1
    return md.split(f"\n## {HEADING}\n", 1)[1].split("\n## ", 1)[0]


def text_block():
    found = re.findall(r"```text\n(.*?)```", section(), re.S)
    assert len(found) == 1
    return found[0].rstrip("\n")


def blocks():
    """The 8 blocks, each parsed: heading parts, rows {strategy: (success, cost)}, cells, members and the raw lines."""
    parsed = []
    for raw in text_block().split("\n\n"):
        lines = raw.split("\n")
        assert len(lines) == 10, raw
        head = re.fullmatch(r"bar (\S+), (\S+), panel oracle k=3", lines[0])
        assert head, lines[0]
        assert lines[1] == "strategy             success  cost_per_item_usd"
        assert lines[2] == "-------------------  -------  -----------------"
        rows = {}
        for strategy, line in zip(STRATEGIES, lines[3:7]):
            match = re.fullmatch(rf"{strategy} +(\d\.\d{{3}}) +(\d\.\d{{6}})", line)
            assert match and line.index(match.group(1)) == 21, line
            rows[strategy] = (match.group(1), match.group(2))
        cells = re.fullmatch(rf"cells: (\d+){re.escape(CELLS_TEXT)}", lines[7])
        assert cells, lines[7]
        assert lines[8].startswith("members: ")
        members = {}
        for part in lines[8][len("members: "):].split(", "):
            model, count = part.rsplit(" ", 1)
            members[model] = int(count)
        assert lines[9] == "real_panel: unavailable, race: unavailable"
        parsed.append({"bar": head.group(1), "flavor": head.group(2), "rows": rows, "cells": int(cells.group(1)),
                       "members": members, "lines": lines})
    return parsed


def by_bar():
    return {b["bar"]: b for b in blocks() if b["flavor"] == "cost_effective"}


def test_the_section_sits_between_the_sensitivity_run_and_the_caveats():
    md = text()
    assert md.index("\n## Sensitivity: graded evals\n") < md.index(f"\n## {HEADING}\n") < md.index("\n## Caveats\n")
    assert md.count("\n## Caveats\n") == 1 and md.isascii()


def test_the_text_block_keeps_the_bytes_of_the_run_it_quotes():
    block = text_block().encode("utf-8")
    assert (len(block), hashlib.sha256(block).hexdigest()) == (BLOCK_BYTES, BLOCK_SHA256)


def test_the_blocks_are_the_eight_bar_and_flavor_pairs_in_the_cli_s_order():
    assert [(b["bar"], b["flavor"]) for b in blocks()] == [(bar, flavor) for bar in BARS for flavor in FLAVORS]


def test_each_members_line_sums_to_three_times_its_cells_in_id_order():
    for b in blocks():
        assert sum(b["members"].values()) == 3 * b["cells"], (b["bar"], b["flavor"])
        assert list(b["members"]) == sorted(b["members"]) and all(n > 0 for n in b["members"].values())


def test_a_bar_s_two_blocks_differ_only_in_the_routed_row():
    parsed = blocks()
    for effective, blind in zip(parsed[0::2], parsed[1::2]):
        assert effective["bar"] == blind["bar"]
        differ = [i for i, (a, b) in enumerate(zip(effective["lines"], blind["lines"])) if a != b]
        assert set(differ) <= {0, 4}, effective["bar"]


def test_the_bound_never_beats_the_oracle_and_the_cells_fall_as_the_bar_rises():
    parsed = by_bar()
    for b in parsed.values():
        assert float(b["rows"]["panel_oracle"][0]) <= float(b["rows"]["oracle"][0])
    cells = [parsed[bar]["cells"] for bar in BARS]
    assert cells == sorted(cells, reverse=True) and cells[0] <= 65 * 50


def test_the_scope_bullets_hold_the_cells_and_the_wording():
    part = section()
    cells = by_bar()
    assert (f"- Only the cells with 3 passing models count (`cells`), so each bar has its own: {cells['0.6']['cells']:,} "
            f"of the {65 * 50:,} (65 evals, 50 seeds) at bar 0.6, {cells['0.7']['cells']:,} at 0.7, "
            f"{cells['0.8']['cells']:,} at 0.8 and {cells['0.9']['cells']:,} at 0.9\n") in part
    for needle in ("pooled over the held-out prompts of those cells, not means over seeds, so no row here compares",
                   "It is a bound and never a panel to deploy: it picks a member's own answer with hindsight, and "
                   "its cost is the 3 members' calls alone, with no judge's call, so a real panel of these members "
                   "costs more",
                   "so its counts sum to 3 times `cells`", "the two blocks differ only in `routed`"):
        assert needle in part, needle
    lines = part.split("\n")
    assert not any(line.startswith("- ") and line.endswith(".") for line in lines)


def test_the_reading_bullet_takes_its_numbers_from_the_blocks():
    b = by_bar()
    p7, c7 = b["0.7"]["rows"]["panel_oracle"], b["0.7"]["rows"]["best_on_calibration"]
    p8, c8 = b["0.8"]["rows"]["panel_oracle"], b["0.8"]["rows"]["best_on_calibration"]
    p6, c6 = b["0.6"]["rows"]["panel_oracle"], b["0.6"]["rows"]["best_on_calibration"]
    p9, c9 = b["0.9"]["rows"]["panel_oracle"], b["0.9"]["rows"]["best_on_calibration"]
    assert float(p7[0]) > float(c7[0]) and 2 * float(p7[1]) < float(c7[1])
    assert float(p8[0]) < float(c8[0]) and float(p6[0]) > float(c6[0]) and float(p6[1]) > float(c6[1])
    # review iter-849 should-fix 1: a reading at every bar; at 0.9 every cell's panel is the same 3 models
    assert all(n == b["0.9"]["cells"] for n in b["0.9"]["members"].values()) and len(b["0.9"]["members"]) == 3
    assert (f"- At bar 0.7 the bound is {p7[0]} at {p7[1]} USD a prompt against {c7[0]} at {c7[1]} for "
            f"`best_on_calibration`, at less than half its cost. At bar 0.8 it is {p8[0]} at {p8[1]}, below "
            f"`best_on_calibration`'s {c8[0]} at {c8[1]}; at bar 0.6 {p6[0]} at {p6[1]}, above its {c6[0]} but at "
            f"more cost ({c6[1]}); and at bar 0.9, where the same 3 models are the panel of all "
            f"{b['0.9']['cells']} cells, {p9[0]} at {p9[1]} against its {c9[0]} at {c9[1]}\n") in section()


def test_the_regenerate_block_is_install_convert_the_command_and_the_file_s_two_lines():
    # v1.914 (row ENSEMBLE3a): panel.py's two lines after the command, and the line before names the file
    found = re.findall(r"```bash\n(.*?)```", section(), re.S)
    assert found == ['python -m pip install -e ".[evidence]"\n'
                     "python evidence/routerbench/convert.py --out routerbench-matrix.jsonl\n"
                     f"{COMMAND}\n"
                     "python evidence/routerbench/panel.py --matrix routerbench-matrix.jsonl "
                     "--out evidence/routerbench/panel.json\n"
                     "python evidence/routerbench/panel.py --table evidence/routerbench/panel.json\n"]
    # v1.915 (row ENSEMBLE3b): the line names the workflow's rerun where v1.914's said it did not rerun it yet
    assert ("[panel.json](panel.json) holds the 8 rows these blocks print, and its `--table` line below prints "
            "them byte for byte; the `evidence` workflow reruns these commands on GitHub and fails if `panel.json` "
            "changes by a byte (`DESIGN.md` 12.13, v1.915). "
            "`tests/test_evidence_routerbench_panel.py` checks their layout and sums") in section()
    assert "does not rerun it yet" not in section()
    assert "No results file holds these blocks" not in section()


def test_the_fusion_line_quotes_the_bar_0_7_and_0_8_bounds_with_their_scope():
    note = NOTE.read_text(encoding="utf-8")
    lesson = note.split(FUSION, 1)[1].split("\n### ", 1)[0]
    line = next(l for l in lesson.split("\n") if l.startswith("- In this library:"))
    b = by_bar()
    p7, c7 = b["0.7"]["rows"]["panel_oracle"], b["0.7"]["rows"]["best_on_calibration"]
    p8, c8 = b["0.8"]["rows"]["panel_oracle"], b["0.8"]["rows"]["best_on_calibration"]
    assert ("On RouterBench at k 3 over 50 seeds (`evidence/routerbench/RESULTS.md`, `## Panel bound`), counting only "
            "the cells where 3 models pass on calibration and pooling their held-out prompts, the bound is "
            f"{p7[0]} at {p7[1]} USD a prompt against {c7[0]} at {c7[1]} for the best model on calibration at bar 0.7 "
            f"({b['0.7']['cells']} cells), and {p8[0]} at {p8[1]} against {c8[0]} at {c8[1]} at bar 0.8 "
            f"({b['0.8']['cells']} cells): a ceiling on picking a member's own answer, never a fused panel's score.") in line
    # never set beside the summary's means over seeds (the 10-seed run's 0.808 and 0.820, or this file's)
    assert "0.808" not in line and "0.820" not in line and "0.819" not in line


def test_design_12_4_and_the_changelog_state_v1_913():
    # in 12.4, after the v1.912 bullet: 12.7 keeps v1.827's 1,500 bytes of room (tests/test_design_budget.py)
    design = DESIGN.read_text(encoding="utf-8")
    sub = design.split("\n### 12.4 CLI\n", 1)[1].split("\n### ", 1)[0]
    lines = sub.rstrip("\n").split("\n")
    # from v1.914 (row ENSEMBLE3a) and v1.915 (row ENSEMBLE3b), whose bullets follow it, v1.913's was 12.4's third
    # last, from v1.919 (row DOC91), whose bullet follows v1.915's, the fourth last, and from v1.920 (row ENSEMBLE4a),
    # whose bullet follows v1.919's, it is the fifth last
    assert lines[-5].startswith("- v1.913 RouterBench panel bound (row ENSEMBLE2, review iter-848 should-fix 1): "
                                "`evidence/routerbench/RESULTS.md` (12.7) gains `## Panel bound`, ")
    assert lines[-6].startswith("- v1.912 `--panel-oracle-k K` (row ENSEMBLE1b, ")
    assert "`tests/test_evidence_routerbench_panel.py` checks the blocks' layout and order" in sub
    # its v1.913 sentence that no results file holds the blocks and the workflow does not rerun them is restated
    assert ("From v1.914 `panel.json` holds the blocks' rows and from v1.915 the `evidence` workflow reruns them "
            "(12.13). ") in lines[-5]
    assert "does not rerun them" not in lines[-5]
    status = next(l for l in design.split("\n") if l.startswith("Status: "))
    # from v1.914 (row ENSEMBLE3a) and v1.915 (row ENSEMBLE3b) v1.913's clause was the Status line's third, from
    # v1.917 (row DOC93) its fifth and last, and from v1.918 (row DOC94) it is off the line
    assert "; v1.913, " not in status and "(row ENSEMBLE2)" not in status
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-150]
    assert line.startswith("- v1.913 (2026-12-11): docs and tests (12.4, row ENSEMBLE2, review iter-848 should-fix 1). ")
    assert line.endswith(" No package module, README transcript or results file changes.")


@pytest.mark.skipif(not os.environ.get("ROUTERBENCH_PKL"),
                    reason="set ROUTERBENCH_PKL to the pinned file (a convert and an evaluate of about 15 s)")
def test_the_pinned_file_rebuilds_the_blocks_byte_for_byte(tmp_path, capsys):
    if importlib.util.find_spec("pandas") is None:
        pytest.fail("ROUTERBENCH_PKL is set but pandas is not installed")
    spec = importlib.util.spec_from_file_location("_routerbench_convert_panel",
                                                  ROOT / "evidence" / "routerbench" / "convert.py")
    cv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cv)
    path = Path(os.environ["ROUTERBENCH_PKL"])
    cv.verify(path)
    rows, _ = cv.convert(cv.frame_columns(cv.load_frame(path)))
    matrix = tmp_path / "routerbench-matrix.jsonl"
    cv.write_jsonl(rows, matrix)
    from model_routing.cli import main
    argv = COMMAND.split()[1:]
    argv[argv.index("routerbench-matrix.jsonl")] = str(matrix)
    capsys.readouterr()
    assert main(argv) == 0
    out = capsys.readouterr().out.split("\n")
    starts = [i for i, line in enumerate(out) if line.endswith(", panel oracle k=3")]
    assert len(starts) == 8
    assert "\n\n".join("\n".join(out[i:i + 10]) for i in starts) == text_block()
