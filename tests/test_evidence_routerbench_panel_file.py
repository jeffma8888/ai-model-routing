"""DESIGN 12.4 v1.914 (row ENSEMBLE3a, the first part of row ENSEMBLE3, review iter-849 should-fix 4): RouterBench's
panel bound as a results file.

`python evidence/routerbench/panel.py --matrix PATH --out PATH` calls `evaluate` as `model-routing evaluate
--panel-oracle-k 3` does at bars 0.6 to 0.9 over 50 seeds and writes `evidence/routerbench/panel.json`: `source`,
`config` and the 8 `panel_oracle` rows; `--table PATH` prints each row's block in the CLI's layout, reading no
registry, so the file prints the blocks that `evidence/routerbench/RESULTS.md`'s `## Panel bound` quotes. These tests check the
committed file, that it prints those blocks byte for byte, the script on a hand matrix against `evaluate` and the
CLI, its command-line rules, and, with `ROUTERBENCH_PKL` set (a convert and a run of about 15 s), that the pinned
file regenerates the file byte for byte. The `evidence` workflow lines are v1.915's (row ENSEMBLE3b,
tests/test_evidence_workflow.py).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path

import pytest

from model_routing import evaluate, load_outcomes, outcomes_from_rows
from model_routing.cli import main as cli_main
from test_evaluate_panel_oracle import _rows
from test_evidence_routerbench_panel import BARS, COMMAND, FLAVORS, text_block

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "evidence" / "routerbench" / "panel.py"
FILE = ROOT / "evidence" / "routerbench" / "panel.json"
RATE_LIMITS = ROOT / "evidence" / "routerbench" / "rate-limits.json"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
# the committed file's bytes; restate only with a fresh `panel.py --matrix` run, which the gated test compares
FILE_BYTES = 8_684
FILE_SHA256 = "58089218cc2d0cb21f6cf590b624980f258b32e01f3a7aa7f1daba578cb8b8ca"
ROW_KEYS = ["bar", "flavor", "k", "cells", "members", "success", "cost_per_item_usd", "real_panel", "race"]


def _script():
    spec = importlib.util.spec_from_file_location("_routerbench_panel", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def panel():
    return _script()


def _committed():
    return json.loads(FILE.read_text(encoding="utf-8"))


def _write(tmp_path, rows, name="m.jsonl"):
    path = tmp_path / name
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def test_the_file_keeps_its_bytes_and_is_the_script_s_own_dump():
    raw = FILE.read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (FILE_BYTES, FILE_SHA256)
    assert raw.decode("ascii") == json.dumps(_committed(), indent=2) + "\n" and len(raw) < 300_000


def test_the_file_holds_source_config_and_the_eight_rows_in_that_order(panel):
    data = _committed()
    assert list(data) == ["source", "config", "panel_oracle"]
    assert [(r["bar"], r["flavor"]) for r in data["panel_oracle"]] == [(float(b), f) for b in BARS for f in FLAVORS]
    assert all(list(r) == ROW_KEYS and r["k"] == 3 for r in data["panel_oracle"])
    assert data["source"] == panel.SOURCE and panel.COMMAND == COMMAND == data["source"]["command"]


def test_the_source_is_rate_limits_dataset_with_this_command_and_its_two_regenerate_lines():
    source, other = _committed()["source"], json.loads(RATE_LIMITS.read_text(encoding="utf-8"))["source"]
    assert {k: v for k, v in source.items() if k not in ("command", "regenerate")} == \
        {k: v for k, v in other.items() if k != "regenerate"}
    assert list(source) == ["dataset", "file", "revision", "licence", "command", "regenerate"]
    assert source["regenerate"] == [
        "python evidence/routerbench/convert.py --out routerbench-matrix.jsonl",
        "python evidence/routerbench/panel.py --matrix routerbench-matrix.jsonl --out evidence/routerbench/panel.json"]


def test_the_config_is_evaluate_s_at_the_command_s_bars_and_seeds_with_k_last():
    config = _committed()["config"]
    assert config == {"bars": [0.6, 0.7, 0.8, 0.9], "seeds": list(range(50)), "flavors": list(FLAVORS),
                      "calibration_fraction": 0.5, "min_samples": 30, "confidence": 0.95, "panel_oracle_k": 3}
    assert list(config)[-1] == "panel_oracle_k"


def test_the_table_prints_the_blocks_results_md_quotes_byte_for_byte(panel, tmp_path, capsys):
    assert panel.table(_committed()) == text_block()
    capsys.readouterr()
    assert panel.main(["--table", str(FILE)]) == 0
    assert capsys.readouterr().out == text_block() + "\n"


def test_on_a_hand_matrix_run_keeps_evaluate_s_config_and_rows(panel):
    rows = _rows()
    got = panel.run(outcomes_from_rows(rows), bars=(0.3, 0.6), seeds=4, k=2)
    want = evaluate(outcomes_from_rows(rows), bars=[0.3, 0.6], seeds=range(4), panel_oracle_k=2)
    assert got == {"source": panel.SOURCE, "config": {**want["config"], "panel_oracle_k": 2},
                   "panel_oracle": want["panel_oracle"]}
    assert any(r["cells"] > 0 for r in got["panel_oracle"]) and any(r["cells"] == 0 for r in got["panel_oracle"])


def test_on_a_hand_matrix_the_table_is_the_cli_s_panel_blocks(panel, tmp_path, capsys):
    path = _write(tmp_path, _rows())
    capsys.readouterr()
    assert cli_main(["evaluate", "--outcomes", str(path), "--bar", "0.3", "0.6", "--seeds", "4",
                     "--panel-oracle-k", "2"]) == 0
    out = capsys.readouterr().out.rstrip("\n").split("\n")
    starts = [i for i, line in enumerate(out) if line.endswith(", panel oracle k=2")]
    assert len(starts) == 4
    blocks = "\n\n".join("\n".join(out[i:i + 10]) for i in starts)
    assert panel.table(panel.run(load_outcomes(path), bars=(0.3, 0.6), seeds=4, k=2)) == blocks
    lines = blocks.split("\n")  # a row with no cell prints `-` for each number and no member, as the CLI does
    assert lines.count("panel_oracle         -        -") == 2 and lines.count("members: none") == 2
    assert lines.count("cells: 0, pooled over their held-out items, not the table above's means over seeds") == 2


def test_main_writes_the_run_at_the_command_s_bars_seeds_and_k_through_a_part_file(panel, tmp_path):
    path = _write(tmp_path, _rows())
    out = tmp_path / "panel.json"
    assert panel.main(["--matrix", str(path), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == json.dumps(panel.run(load_outcomes(path)), indent=2) + "\n"
    assert not (tmp_path / "panel.json.part").exists()
    assert (panel.BARS, panel.SEEDS, panel.K) == ((0.6, 0.7, 0.8, 0.9), 50, 3)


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


def test_design_12_4_and_the_changelog_state_v1_914():
    design = DESIGN.read_text(encoding="utf-8")
    sub = design.split("\n### 12.4 CLI\n", 1)[1].split("\n### ", 1)[0]
    lines = sub.rstrip("\n").split("\n")
    # from v1.915 (row ENSEMBLE3b), whose bullet follows it, v1.914's is 12.4's second last
    assert lines[-2].startswith("- v1.914 RouterBench panel file (row ENSEMBLE3a, the first part of row ENSEMBLE3, "
                                "review iter-849 should-fix 4): `python evidence/routerbench/panel.py --matrix PATH "
                                "--out PATH` calls `evaluate` (12.3) as v1.913's command does, ")
    assert lines[-2].endswith("Its `evidence` workflow lines and Compare entry are v1.915's. The clause sits "
                              "here beside v1.913's, since 12.7 is 7 bytes under its 13,500-byte hold (v1.827)")
    assert lines[-3].startswith("- v1.913 RouterBench panel bound (row ENSEMBLE2, ")
    assert lines[-1].startswith("- v1.915 RouterBench panel rerun (row ENSEMBLE3b, ")
    assert "`tests/test_evidence_routerbench_panel_file.py` checks the file's bytes, keys, source and config" in lines[-2]
    status = next(l for l in design.split("\n") if l.startswith("Status: "))
    # from v1.915 (row ENSEMBLE3b) v1.914's clause was the Status line's second, and from v1.918 (row DOC94) it is its
    # fifth and last
    assert status.count("(row ENSEMBLE3b); v1.914, spec, code, docs and tests: "
                        "`evidence/routerbench/panel.py` writes RouterBench's panel bound to `panel.json`, whose "
                        "`--table` prints the blocks RESULTS.md quotes (row ENSEMBLE3a); earlier versions are in "
                        "CHANGELOG.md)") == 1
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-5]
    assert line.startswith("- v1.914 (2026-12-12): spec, code, docs and tests (12.4, row ENSEMBLE3a, review iter-849 "
                           "should-fix 4). ")
    assert line.endswith(" No package module, README transcript or other results file changes, and its `evidence` "
                         "workflow line is row ENSEMBLE3b.")
    assert line.isascii() and len(line.encode("utf-8")) <= 600


@pytest.mark.skipif(not os.environ.get("ROUTERBENCH_PKL"),
                    reason="set ROUTERBENCH_PKL to the pinned file (a convert and a run of about 15 s)")
def test_the_pinned_file_regenerates_the_file_byte_for_byte(panel, tmp_path):
    if importlib.util.find_spec("pandas") is None:
        pytest.fail("ROUTERBENCH_PKL is set but pandas is not installed")
    spec = importlib.util.spec_from_file_location("_routerbench_convert_panel_file",
                                                  ROOT / "evidence" / "routerbench" / "convert.py")
    cv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cv)
    path = Path(os.environ["ROUTERBENCH_PKL"])
    cv.verify(path)
    rows, _ = cv.convert(cv.frame_columns(cv.load_frame(path)))
    matrix = tmp_path / "routerbench-matrix.jsonl"
    cv.write_jsonl(rows, matrix)
    out = tmp_path / "panel.json"
    assert panel.main(["--matrix", str(matrix), "--out", str(out)]) == 0
    assert out.read_bytes() == FILE.read_bytes()
