"""DESIGN 12.4 v1.920 (row ENSEMBLE4a, the first part of row ENSEMBLE4, SCOUT iter 850): LLMRouterBench's panel
bound as a results file and a RESULTS.md section.

`python evidence/llmrouterbench/panel.py --matrix PATH --out PATH` runs RouterBench's panel script
(`evidence/routerbench/panel.py`, v1.914), loaded by file path, at the 8 bars of `evidence/llmrouterbench/results.json`
over 50 seeds with `panel_oracle_k=3`, and writes `evidence/llmrouterbench/panel.json` with its own `source`;
`--table PATH` prints the 16 blocks that `evidence/llmrouterbench/RESULTS.md`'s `## Panel bound` quotes. These tests
check the committed file, that it prints those blocks byte for byte, every number of the section's readings from
this file and RouterBench's, the section's place and its `bash` block, the script on a hand matrix against
`evaluate` and the CLI, its command-line rules, the spec, and, with `LLMROUTERBENCH_PANEL` set and the pinned file
cached (a convert of about 13 s and a run of about 7 s), that the pinned file regenerates the file byte for byte.
From v1.921 (row ENSEMBLE4b) the `evidence` workflow reruns the section's lines, which
`tests/test_evidence_workflow.py` checks.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest

from model_routing import evaluate, load_outcomes, outcomes_from_rows
from model_routing.cli import main as cli_main
from test_evaluate_panel_oracle import _rows

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "evidence" / "llmrouterbench" / "panel.py"
RB_SCRIPT = ROOT / "evidence" / "routerbench" / "panel.py"
FILE = ROOT / "evidence" / "llmrouterbench" / "panel.json"
RB_FILE = ROOT / "evidence" / "routerbench" / "panel.json"
RESULTS = ROOT / "evidence" / "llmrouterbench" / "results.json"
RATE_LIMITS = ROOT / "evidence" / "llmrouterbench" / "rate-limits.json"
RESULTS_MD = ROOT / "evidence" / "llmrouterbench" / "RESULTS.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
# the committed file's bytes; restate only with a fresh `panel.py --matrix` run, which the gated test compares
FILE_BYTES = 17_000
FILE_SHA256 = "5ae4cb596b81cebdaadcc9eeabd560bc43c8b10290afa3ff9b154ea273de0e6b"
# RouterBench's file, which this slice leaves as v1.914 wrote it
RB_FILE_SHA256 = "58089218cc2d0cb21f6cf590b624980f258b32e01f3a7aa7f1daba578cb8b8ca"
BARS = ("0.1", "0.2", "0.3", "0.4", "0.5", "0.6", "0.7", "0.8")
FLAVORS = ("cost_effective", "cost_blind")
ROW_KEYS = ["bar", "flavor", "k", "cells", "members", "success", "cost_per_item_usd", "real_panel", "race"]
COMMAND = ("model-routing evaluate --outcomes llmrouterbench-matrix.jsonl --bar 0.1 0.2 0.3 0.4 0.5 0.6 0.7 0.8 "
           "--seeds 50 --panel-oracle-k 3")
MATRIX_LINE = ("python evidence/llmrouterbench/panel.py --matrix llmrouterbench-matrix.jsonl "
               "--out evidence/llmrouterbench/panel.json")
TABLE_LINE = "python evidence/llmrouterbench/panel.py --table evidence/llmrouterbench/panel.json"
CONVERT_LINE = "python evidence/llmrouterbench/convert.py --out llmrouterbench-matrix.jsonl"
HEADING = "## Panel bound"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def panel():
    return _load(SCRIPT, "_llmrouterbench_panel")


def _committed():
    return json.loads(FILE.read_text(encoding="utf-8"))


def _rb():
    return json.loads(RB_FILE.read_text(encoding="utf-8"))


def _write(tmp_path, rows, name="m.jsonl"):
    path = tmp_path / name
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def _section():
    text = RESULTS_MD.read_text(encoding="utf-8")
    assert text.count(f"\n{HEADING}\n") == 1
    start = text.index(f"\n{HEADING}\n") + 1
    return text[start:text.index("\n## ", start + len(HEADING)) + 1]


def text_block():
    [block] = re.findall(r"```text\n(.*?)\n```", _section(), re.S)
    return block


def _row(data, bar, flavor="cost_effective"):
    [row] = [r for r in data["panel_oracle"] if (r["bar"], r["flavor"]) == (float(bar), flavor)]
    return row


def _s(row, strategy):
    return f"{row['success'][strategy]:.3f}"


def _c(row, strategy):
    return f"{row['cost_per_item_usd'][strategy]:.6f}"


def readings(data, rb):
    """The section's bullets that hold numbers, built from the two files (v1.920)."""
    cells = [_row(data, b)["cells"] for b in BARS]
    tasks = len(json.loads(RESULTS.read_text(encoding="utf-8"))["tasks"])
    seeds = len(data["config"]["seeds"])
    parts = [f"{cells[0]} of the {tasks * seeds} ({tasks} tasks, {seeds} seeds) at bar {BARS[0]}"]
    parts += [f"{n} at {b}" for n, b in zip(cells[1:-1], BARS[1:-1])]
    first = ("- Only the cells with 3 passing models count (`cells`), so each bar has its own: " + ", ".join(parts)
             + f" and {cells[-1]} at {BARS[-1]}")
    rows = [_row(data, b) for b in BARS]
    pairs = [f"{_s(r, 'panel_oracle')} at {_c(r, 'panel_oracle')} against {_s(r, 'best_on_calibration')} at "
             f"{_c(r, 'best_on_calibration')}" for r in rows]
    gaps = [round(float(_s(r, "panel_oracle")) - float(_s(r, "best_on_calibration")), 3) for r in rows]
    assert all(g > 0 for g in gaps)
    lo, hi = gaps.index(min(gaps)), gaps.index(max(gaps))
    dearer = [b for b, r in zip(BARS, rows) if float(_c(r, "panel_oracle")) >= float(_c(r, "best_on_calibration"))]
    assert dearer == ["0.7"]
    per_bar = [f"at bar {BARS[0]} the bound is {pairs[0]}"] + [f"at {b} {p}" for b, p in zip(BARS[1:-1], pairs[1:-1])]
    fifth = ("- Beside `best_on_calibration` on the same cells, success and USD an item: " + ", ".join(per_bar)
             + f", and at {BARS[-1]} {pairs[-1]}. Its success is the higher at all 8 bars, by {min(gaps):.3f} "
             f"(bar {BARS[lo]}) to {max(gaps):.3f} (bar {BARS[hi]}), and its cost the lower at all but bar "
             f"{dearer[0]}")
    r6, r7, r8 = (_row(rb, b) for b in ("0.6", "0.7", "0.8"))
    h6, h7, h8 = (_row(data, b) for b in ("0.6", "0.7", "0.8"))
    assert float(_c(r6, "panel_oracle")) > float(_c(r6, "best_on_calibration"))
    assert float(_c(h6, "panel_oracle")) < float(_c(h6, "best_on_calibration"))
    assert float(_c(r7, "panel_oracle")) < float(_c(r7, "best_on_calibration"))
    assert float(_c(h7, "panel_oracle")) > float(_c(h7, "best_on_calibration"))
    assert float(_s(r8, "panel_oracle")) < float(_s(r8, "best_on_calibration"))
    assert float(_s(h8, "panel_oracle")) > float(_s(h8, "best_on_calibration"))
    sixth = ("- Beside RouterBench's bound ([its RESULTS.md](../routerbench/RESULTS.md#panel-bound)), at the three "
             "bars both files hold: at bar 0.6 the bound costs more than `best_on_calibration` there "
             f"({_c(r6, 'panel_oracle')} against {_c(r6, 'best_on_calibration')}) and less here; at 0.7 less there "
             f"({_c(r7, 'panel_oracle')} against {_c(r7, 'best_on_calibration')}) and more here; and at 0.8 its "
             f"success is lower there ({_s(r8, 'panel_oracle')} against {_s(r8, 'best_on_calibration')}) and higher "
             "here. So whether the bound on a panel of the 3 cheapest passing models is above the best model on "
             "calibration, and at what cost, depends on the matrix and the bar; neither bound prices the judge a real "
             "panel needs")
    return [first, fifth, sixth]


# --- the committed file -------------------------------------------------------------------------------------------


def test_the_file_keeps_its_bytes_and_is_the_script_s_own_dump():
    raw = FILE.read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (FILE_BYTES, FILE_SHA256)
    assert raw.decode("ascii") == json.dumps(_committed(), indent=2) + "\n" and len(raw) < 300_000


def test_routerbench_s_file_keeps_v1_914_s_bytes():
    assert hashlib.sha256(RB_FILE.read_bytes()).hexdigest() == RB_FILE_SHA256


def test_the_file_holds_source_config_and_the_sixteen_rows_in_that_order(panel):
    data = _committed()
    assert list(data) == ["source", "config", "panel_oracle"]
    assert [(r["bar"], r["flavor"]) for r in data["panel_oracle"]] == [(float(b), f) for b in BARS for f in FLAVORS]
    assert all(list(r) == ROW_KEYS and r["k"] == 3 for r in data["panel_oracle"])
    assert all(sum(r["members"].values()) == 3 * r["cells"] for r in data["panel_oracle"])
    for bar in BARS:  # the panel does not depend on the flavor, so the two rows differ only in `routed`
        a, b = (_row(data, bar, f) for f in FLAVORS)
        assert {k: v for k, v in a.items() if k not in ("flavor", "success", "cost_per_item_usd")} == \
            {k: v for k, v in b.items() if k not in ("flavor", "success", "cost_per_item_usd")}
        for key in ("success", "cost_per_item_usd"):
            assert {s: v for s, v in a[key].items() if s != "routed"} == \
                {s: v for s, v in b[key].items() if s != "routed"}
    assert data["source"] == panel.SOURCE and panel.COMMAND == COMMAND == data["source"]["command"]


def test_the_source_is_rate_limits_dataset_with_this_command_and_its_two_regenerate_lines():
    source, other = _committed()["source"], json.loads(RATE_LIMITS.read_text(encoding="utf-8"))["source"]
    assert {k: v for k, v in source.items() if k not in ("command", "regenerate")} == \
        {k: v for k, v in other.items() if k != "regenerate"}
    assert list(source) == ["dataset", "file", "revision", "licence", "command", "regenerate"]
    assert source["regenerate"] == [CONVERT_LINE, MATRIX_LINE]


def test_the_config_is_evaluate_s_at_results_json_s_bars_and_seeds_with_k_last():
    config = _committed()["config"]
    assert config == {"bars": [float(b) for b in BARS], "seeds": list(range(50)), "flavors": list(FLAVORS),
                      "calibration_fraction": 0.5, "min_samples": 30, "confidence": 0.95, "panel_oracle_k": 3}
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    assert results["config"]["bars"] == config["bars"] and results["config"]["seeds"] == config["seeds"]


def test_the_table_prints_the_blocks_results_md_quotes_byte_for_byte(panel, capsys):
    assert panel.table(_committed()) == text_block()
    assert text_block().count(", panel oracle k=3\n") == 16
    capsys.readouterr()
    assert panel.main(["--table", str(FILE)]) == 0
    assert capsys.readouterr().out == text_block() + "\n"


# --- the script ---------------------------------------------------------------------------------------------------


def test_the_script_runs_routerbench_s_panel_script_loaded_by_path_and_kept_out_of_sys_modules(panel):
    assert Path(panel.RB.__file__).resolve() == RB_SCRIPT.resolve()
    assert panel.RB.__name__ == "_routerbench_panel" and "_routerbench_panel" not in sys.modules
    assert panel.table is panel.RB.table
    assert (panel.BARS, panel.SEEDS, panel.K) == (tuple(float(b) for b in BARS), 50, 3)
    assert panel.RB.SOURCE["dataset"] == "https://huggingface.co/datasets/withmartian/routerbench"


def test_on_a_hand_matrix_run_is_evaluate_s_config_and_rows_with_this_source(panel):
    rows = _rows()
    got = panel.run(outcomes_from_rows(rows))
    want = evaluate(outcomes_from_rows(rows), bars=list(panel.BARS), seeds=range(50), panel_oracle_k=3)
    assert got == {"source": panel.SOURCE, "config": {**want["config"], "panel_oracle_k": 3},
                   "panel_oracle": want["panel_oracle"]}
    assert got["source"] is not panel.SOURCE and list(got) == ["source", "config", "panel_oracle"]
    assert panel.RB.SOURCE["file"] == "routerbench_0shot.pkl"  # the copy leaves RouterBench's source as it was
    assert any(r["cells"] > 0 for r in got["panel_oracle"]) and any(r["cells"] == 0 for r in got["panel_oracle"])


def test_on_a_hand_matrix_the_table_is_the_cli_s_panel_blocks(panel, tmp_path, capsys):
    path = _write(tmp_path, _rows())
    capsys.readouterr()
    assert cli_main(["evaluate", "--outcomes", str(path), "--bar", *BARS, "--seeds", "50",
                     "--panel-oracle-k", "3"]) == 0
    out = capsys.readouterr().out.rstrip("\n").split("\n")
    starts = [i for i, line in enumerate(out) if line.endswith(", panel oracle k=3")]
    assert len(starts) == 16
    assert panel.table(panel.run(load_outcomes(path))) == "\n\n".join("\n".join(out[i:i + 10]) for i in starts)


def test_main_writes_the_run_through_a_part_file(panel, tmp_path):
    path = _write(tmp_path, _rows())
    out = tmp_path / "panel.json"
    assert panel.main(["--matrix", str(path), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == json.dumps(panel.run(load_outcomes(path)), indent=2) + "\n"
    assert not (tmp_path / "panel.json.part").exists()


@pytest.mark.parametrize("argv", [["--table", "x.json", "--matrix", "m.jsonl"], ["--table", "x.json", "--out", "o"],
                                  ["--matrix", "m.jsonl"], ["--out", "o"], []])
def test_the_command_line_takes_matrix_with_out_or_table_alone(panel, argv, capsys):
    with pytest.raises(SystemExit) as raised:
        panel.main(argv)
    assert raised.value.code == 2 and "error:" in capsys.readouterr().err


def test_a_missing_matrix_is_one_error_line_and_no_file(panel, tmp_path, capsys):
    out = tmp_path / "panel.json"
    assert panel.main(["--matrix", str(tmp_path / "none.jsonl"), "--out", str(out)]) == 2
    err = capsys.readouterr().err
    assert err.startswith("error: ") and err.count("\n") == 1
    assert not out.exists() and not (tmp_path / "panel.json.part").exists()


# --- RESULTS.md `## Panel bound` ----------------------------------------------------------------------------------


def test_the_section_sits_between_regenerate_and_under_a_request_limit_which_ends_the_file():
    text = RESULTS_MD.read_text(encoding="utf-8")
    headings = [line for line in text.split("\n") if line.startswith("## ")]
    assert headings == ["## Source and licence", "## Results", "## Reading it", "## Regenerate", HEADING,
                        "## Under a request limit"]


def test_every_number_of_the_readings_is_built_from_the_two_files():
    bullets = [line for line in _section().split("\n") if line.startswith("- ")]
    assert len(bullets) == 6
    first, fifth, sixth = readings(_committed(), _rb())
    assert (bullets[0], bullets[4], bullets[5]) == (first, fifth, sixth)
    assert bullets[1].startswith("- `success` and `cost_per_item_usd` are per item, pooled over the held-out items ")
    assert bullets[2].startswith("- It is a bound and never a panel to deploy: ")
    assert bullets[3].startswith("- `members` counts the cells whose panel holds each model, so its counts sum to 3 ")
    assert all(line.isascii() for line in _section().split("\n"))


@pytest.mark.parametrize("mutant", ["cells", "pair", "gap"])
def test_a_changed_number_fails_the_readings(mutant):
    data = json.loads(json.dumps(_committed()))
    row = _row(data, "0.4")
    if mutant == "cells":
        row["cells"] += 1
    elif mutant == "pair":
        row["cost_per_item_usd"]["best_on_calibration"] += 0.001
    else:
        row["success"]["panel_oracle"] += 0.01
    bullets = [line for line in _section().split("\n") if line.startswith("- ")]
    assert readings(data, _rb()) != [bullets[0], bullets[4], bullets[5]]


def test_the_line_after_the_blocks_names_the_file_and_the_bash_block_holds_the_regenerate_lines():
    section = _section()
    after = section.split("\n```\n", 1)[1].lstrip("\n").split("\n", 1)[0]
    assert after.startswith("[panel.json](panel.json) holds the 16 rows these blocks print, ")
    # `the `evidence` workflow does not rerun them yet` until v1.921 (row ENSEMBLE4b)
    assert ("the `evidence` workflow reruns these commands on GitHub and fails if `panel.json` changes by a byte "
            "(`DESIGN.md` 12.13, v1.921). ") in after and "does not rerun" not in after
    assert "`LLMROUTERBENCH_PANEL`" in after
    [bash] = re.findall(r"```bash\n(.*?)```", section, re.S)
    assert bash.split("\n")[:-1] == ["python -m pip install -e .", CONVERT_LINE, COMMAND, MATRIX_LINE, TABLE_LINE]


# --- the spec -----------------------------------------------------------------------------------------------------


def _changelog_line(version):
    found = [line for line in CHANGELOG.read_text(encoding="utf-8").split("\n") if line.startswith(f"- {version} ")]
    assert len(found) == 1, (version, len(found))
    return found[0]


def test_design_12_4_ends_with_v1_920_s_bullet():
    design = DESIGN.read_text(encoding="utf-8")
    sub = design.split("\n### 12.4 CLI\n", 1)[1].split("\n### ", 1)[0]
    lines = sub.rstrip("\n").split("\n")
    assert lines[-1].startswith("- v1.920 LLMRouterBench panel file (row ENSEMBLE4a, the first part of row ENSEMBLE4, "
                                "SCOUT iter 850): `python evidence/llmrouterbench/panel.py --matrix PATH --out PATH` "
                                "runs v1.914's script, loaded by file path and kept out of `sys.modules`, ")
    assert lines[-2].startswith("- v1.919 README (row DOC91, ")
    for phrase in (f"the command `{COMMAND}`", "the 16 `panel_oracle` rows",
                   "`## Panel bound` between `## Regenerate` and `## Under a request limit`, which 12.7 v1.858 says "
                   "ends the file",
                   # `the `evidence` workflow lines and Compare entry are row ENSEMBLE4b` until v1.921 (row ENSEMBLE4b)
                   "From v1.921 (row ENSEMBLE4b) the `evidence` workflow runs the section's `evaluate` line and the "
                   "script's two after RouterBench's and `Compare` checks `panel.json` (12.13). ",
                   "since 12.19 is 13 bytes under its 15,000-byte cap and 12.7 7 under its hold"):
        assert phrase in lines[-1], phrase
    assert lines[-1].isascii()


def test_the_changelog_holds_v1_920_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_920_and_its_clause_comes_second_in_the_status_line until v1.929 (row DOC98, review iter-862 nit 5)
    # named test_the_changelog_ends_with_v1_920_and_the_status_line_leads_with_it until v1.921 (row ENSEMBLE4b)
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-285]
    assert last == _changelog_line("v1.920")
    assert last.startswith("- v1.920 (2026-12-12): spec, code, docs and tests (12.4, row ENSEMBLE4a, SCOUT iter 850). ")
    assert last.endswith(" No package module, README transcript or other results file changes, and its `evidence` "
                         "workflow line is row ENSEMBLE4b.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    status = next(line for line in DESIGN.read_text(encoding="utf-8").split("\n") if line.startswith("Status: "))
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    # from v1.924 (row DOC97) v1.920's clause was the line's fifth and last, and v1.925's (row DEL1ib) pushed it off
    assert "; v1.920, " not in status and "(row ENSEMBLE4a)" not in status
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")


@pytest.mark.skipif(not os.environ.get("LLMROUTERBENCH_PANEL"),
                    reason="set LLMROUTERBENCH_PANEL to regenerate the file from the pinned matrix")
def test_the_pinned_file_regenerates_the_file_byte_for_byte(panel, llmrouterbench_pinned, tmp_path):
    code, _report, path = llmrouterbench_pinned
    assert code == 0
    out = tmp_path / "panel.json"
    assert panel.main(["--matrix", str(path), "--out", str(out)]) == 0
    assert out.read_bytes() == FILE.read_bytes()
