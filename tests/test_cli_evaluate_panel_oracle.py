"""v1.912 (DESIGN 12.4, row ENSEMBLE1b, the last part of row ENSEMBLE1): ``model-routing evaluate --panel-oracle-k K``.

The option passes ``panel_oracle_k=K`` to ``evaluate`` (12.3 v1.910). The parser checks K as it checks ``--seeds``, so
a K that is not an integer or is below 2 is a usage error before any file is read; a K above the models that are no
cascade is ``evaluate``'s ``ValueError``, bad input. ``--json`` keeps ``panel_oracle``; in text, after each (bar,
flavor) table and, on a sliced run, its slices table, a block with the row's four strategies, success and cost per
item, then its cells, members, ``real_panel`` and ``race``. Without the option every output is v1.911's, bit for bit
(the digests below are of v1.911's output on these fixtures). The fixture is ``test_evaluate_panel_oracle``'s: on
``qa`` ``v/even`` and ``v/odd`` are right on alternate items, so at bar 0.1 the two cheapest passing models are those
two and the panel is right on every item at 0.001 + 0.002 per item; on ``hard`` only ``v/top`` passes, so no panel;
at bar 0.99 no model passes on 30 to 37 calibration items (37 of 37 has a 95% Wilson lower bound of about
0.906), so the row has no cell.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

import pytest

from model_routing import evaluate, outcomes_from_rows
from model_routing.cli import main
from test_evaluate_panel_oracle import _right, _rows

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 12, 11)
RUN = ["--bar", "0.1", "0.99", "--seeds", "4", "--min-samples", "5"]
STRATEGIES = ["panel_oracle", "routed", "oracle", "best_on_calibration"]
# sha256 of the stdout of main(["evaluate", "--outcomes", PATH, *RUN], today=TODAY) at a62a5382 (v1.911), before
# v1.912 changed the command, with "--json" after RUN for the json form; PATH is the file _write makes of
# _rows_for(fixture), that is of tests/test_evaluate_panel_oracle.py's _rows(cascade=fixture == "cascade"), as
# test_without_the_option_every_output_is_v1_911s builds it
V1_911 = {
    ("plain", "text"): "41ea0ac78de8cbeb5232b688dc488a0cb83a4090e54371631205680d5ea0b627",
    ("plain", "json"): "0b3f994e36e3b207c5021a74011c5052dc08b5663dc2f5a960f2172717253370",
    ("cascade", "text"): "e3bafc4b8aaf3e7f099b164a80d434fce025235834186db891976992c4132a38",
    ("cascade", "json"): "e1e296a4aae71e03e94d7cb1acdc0acc133420a7c321afa281e356668e9e0ede",
}
CELLS_LINE = "cells: {}, pooled over their held-out items, not the table above's means over seeds"


def _write(tmp_path, rows, name="m.jsonl"):
    path = tmp_path / name
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def _run(capsys, *argv):
    code = main(["evaluate", *argv], today=TODAY)
    out, err = capsys.readouterr()
    return code, out, err


def _rows_for(fixture):
    return _rows(cascade=fixture == "cascade")


def _panel_rows(rows, k, **kwargs):
    result = evaluate(outcomes_from_rows(rows, **kwargs), bars=[0.1, 0.99], seeds=range(4), min_samples=5,
                      panel_oracle_k=k)
    return result["panel_oracle"]


def _block(row):
    """A panel block as 12.4 v1.912 states it, the column widths written out: `best_on_calibration` is 19 wide,
    `success` 7 and `cost_per_item_usd` 17, each wider than any value the formats give."""
    lines = [f"bar {row['bar']}, {row['flavor']}, panel oracle k={row['k']}",
             "strategy             success  cost_per_item_usd",
             "-------------------  -------  -----------------"]
    for s in STRATEGIES:
        success, cost = row["success"][s], row["cost_per_item_usd"][s]
        success = "-" if success is None else f"{success:.3f}"
        cost = "-" if cost is None else f"{cost:.6f}"
        lines.append(f"{s:<19}  {success:<7}  {cost}".rstrip())
    lines.append(CELLS_LINE.format(row["cells"]))
    lines.append("members: " + (", ".join(f"{m} {n}" for m, n in row["members"].items()) or "none"))
    lines.append(f"real_panel: {row['real_panel']}, race: {row['race']}")
    return "\n".join(lines)


@pytest.mark.parametrize("fixture", ["plain", "cascade"])
@pytest.mark.parametrize("form", ["text", "json"])
def test_without_the_option_every_output_is_v1_911s(tmp_path, capsys, fixture, form):
    path = _write(tmp_path, _rows_for(fixture))
    code, out, err = _run(capsys, "--outcomes", str(path), *RUN, *(["--json"] if form == "json" else []))
    assert (code, err) == (0, "")
    assert hashlib.sha256(out.encode("utf-8")).hexdigest() == V1_911[fixture, form]


@pytest.mark.parametrize("fixture", ["plain", "cascade"])
def test_json_keeps_panel_oracle_as_its_last_key(tmp_path, capsys, fixture):
    rows = _rows_for(fixture)
    path = _write(tmp_path, rows)
    _, before, _ = _run(capsys, "--outcomes", str(path), *RUN, "--json")
    code, out, err = _run(capsys, "--outcomes", str(path), *RUN, "--json", "--panel-oracle-k", "2")
    assert (code, err) == (0, "")
    given, without = json.loads(out), json.loads(before)
    assert list(given) == list(without) + ["panel_oracle"] and "cells" not in given
    assert {key: given[key] for key in without} == without
    assert given["panel_oracle"] == json.loads(json.dumps(_panel_rows(rows, 2)))


@pytest.mark.parametrize("fixture", ["plain", "cascade"])
def test_each_bar_and_flavor_table_is_followed_by_its_panel_block(tmp_path, capsys, fixture):
    rows = _rows_for(fixture)
    path = _write(tmp_path, rows)
    _, before, _ = _run(capsys, "--outcomes", str(path), *RUN)
    code, out, err = _run(capsys, "--outcomes", str(path), *RUN, "--panel-oracle-k", "2")
    assert (code, err) == (0, "")
    tables = before.rstrip("\n").split("\n\n")
    panels = _panel_rows(rows, 2)
    assert len(tables) == len(panels) == 4  # two bars, two flavors, in config order
    for table, row in zip(tables, panels):
        assert table.startswith(f"bar {row['bar']}, {row['flavor']}\n")
    assert out == "\n\n".join(part for pair in zip(tables, map(_block, panels)) for part in pair) + "\n"


def test_the_panel_of_the_low_bar_is_the_two_alternating_models_by_hand(tmp_path, capsys):
    # bar 0.1: v/even and v/odd are the two cheapest passing models on qa, right together on every item, at 0.003 an
    # item; on hard only v/top passes, so the 4 cells are qa's 4 seeds. Bar 0.99: no model passes, no cell
    path = _write(tmp_path, _rows())
    code, out, _ = _run(capsys, "--outcomes", str(path), *RUN, "--panel-oracle-k", "2")
    assert code == 0
    blocks = out.rstrip("\n").split("\n\n")
    for flavor, block in zip(("cost_effective", "cost_blind"), (blocks[1], blocks[3])):
        lines = block.split("\n")
        assert lines[0] == f"bar 0.1, {flavor}, panel oracle k=2"
        assert lines[3] == "panel_oracle         1.000    0.003000"
        assert lines[-3:] == [CELLS_LINE.format(4), "members: v/even 4, v/odd 4",
                              "real_panel: unavailable, race: unavailable"]
    for flavor, block in zip(("cost_effective", "cost_blind"), (blocks[5], blocks[7])):
        assert block.split("\n") == [
            f"bar 0.99, {flavor}, panel oracle k=2",
            "strategy             success  cost_per_item_usd",
            "-------------------  -------  -----------------",
            "panel_oracle         -        -",
            "routed               -        -",
            "oracle               -        -",
            "best_on_calibration  -        -",
            CELLS_LINE.format(0), "members: none", "real_panel: unavailable, race: unavailable"]


def test_a_sliced_run_puts_the_panel_block_after_its_slices_table(tmp_path, capsys):
    rows = [dict(row, lane="a" if int(row["item"][1:]) % 2 == 0 else "b") for row in _rows()]
    path = _write(tmp_path, rows)
    _, before, _ = _run(capsys, "--outcomes", str(path), *RUN, "--slice-by", "lane")
    code, out, err = _run(capsys, "--outcomes", str(path), *RUN, "--slice-by", "lane", "--panel-oracle-k", "2")
    assert (code, err) == (0, "")
    tables = before.rstrip("\n").split("\n\n")
    panels = _panel_rows(rows, 2, slice_by="lane")
    assert len(tables) == 8 and len(panels) == 4
    assert [t.split("\n", 1)[0].endswith(", slices") for t in tables] == [False, True] * 4
    parts = []
    for i, row in enumerate(panels):
        parts += [tables[2 * i], tables[2 * i + 1], _block(row)]
    assert out == "\n\n".join(parts) + "\n"


def test_the_pair_tables_stay_last(tmp_path, capsys):
    # the pair row of test_evaluate_panel_oracle's pair test: right where v/top is, at v/even's and v/top's costs
    rows = _rows() + [{"task": task, "item": f"{task[0]}{i:02d}", "model": "v/even+v/top",
                       "correct": _right(task, "v/top", i), "cost_usd": 0.011}
                      for task, n in (("qa", 60), ("hard", 40)) for i in range(n)]
    path = _write(tmp_path, rows)
    pair = ["--root", "v/even", "--leaf", "v/top"]
    _, before, _ = _run(capsys, "--outcomes", str(path), *RUN, *pair)
    code, out, err = _run(capsys, "--outcomes", str(path), *RUN, *pair, "--panel-oracle-k", "2")
    assert (code, err) == (0, "")
    tables, blocks = before.rstrip("\n").split("\n\n"), out.rstrip("\n").split("\n\n")
    pairs = [t for t in tables if t.startswith("pairs, ")]
    assert pairs and tables[-len(pairs):] == pairs and blocks[-len(pairs):] == pairs
    assert [b for b in blocks if ", panel oracle k=2\n" not in b] == tables


@pytest.mark.parametrize("bad", ["1", "0", "-3", "two", "2.5", ""])
def test_a_bad_k_is_a_usage_error_before_any_file_is_read(tmp_path, capsys, bad):
    code, out, err = _run(capsys, "--outcomes", str(tmp_path / "missing.jsonl"), "--panel-oracle-k", bad)
    assert (code, out) == (2, "")
    assert err.startswith("usage: ") and "No such file" not in err
    assert err.endswith(f"error: argument --panel-oracle-k: must be an integer >= 2, got {bad!r}\n")


@pytest.mark.parametrize("fixture, models", [("plain", 5), ("cascade", 5)])
def test_a_k_above_the_models_that_are_no_cascade_is_bad_input(tmp_path, capsys, fixture, models):
    path = _write(tmp_path, _rows_for(fixture))
    code, out, err = _run(capsys, "--outcomes", str(path), *RUN, "--panel-oracle-k", str(models + 1))
    assert (code, out) == (2, "")
    assert err == f"error: panel_oracle_k {models + 1} is more than the {models} models that are no cascade\n"
    code, out, err = _run(capsys, "--outcomes", str(path), *RUN, "--panel-oracle-k", str(models))
    assert (code, err) == (0, "") and ", panel oracle k=5\n" in out


def _subsection(design, heading):
    return design.split(f"\n### {heading} ", 1)[1].split("\n### ", 1)[0]


def test_design_and_changelog_state_v1_912():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    cli = _subsection(design, "12.4")
    lead = "- v1.912 `--panel-oracle-k K` (row ENSEMBLE1b, the last part of row ENSEMBLE1) passes `panel_oracle_k=K` "
    assert design.count(lead) == 1 and lead in cli
    clause = next(line for line in cli.split("\n") if line.startswith(lead))
    for words in ("`error: argument --panel-oracle-k: must be an integer >= 2, got '<value>'` (exit 2), before any "
                  "file is read", "its one `error: panel_oracle_k ...` line on stderr and nothing on stdout (exit 2)",
                  "`--json` keeps `panel_oracle`, its last key", "the heading `bar <bar>, <flavor>, panel oracle k=<k>`",
                  "`strategy`, `success` and `cost_per_item_usd`", "success to 3 decimals and the cost to 6",
                  "`" + CELLS_LINE.format("<cells>") + "` (review iter-846 nits 2 and 3)", "(`members: none` with none)",
                  "`real_panel: <real_panel>, race: <race>`", "The pair tables stay last",
                  "Without the option every output is v1.911's, bit for bit"):
        assert words in clause, words
    assert clause.endswith("Without the option every output is v1.911's, bit for bit")
    assert "[--root MODEL [MODEL ...] --leaf MODEL [MODEL ...]] [--panel-oracle-k K] [--json]`\n" in cli
    assert "  - CLI: `--panel-oracle-k K`, 12.4 v1.912 (row ENSEMBLE1b)\n" in _subsection(design, "12.3")
    assert "Not in this version: the CLI option and the run on the RouterBench matrix" not in design
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-212].startswith("- v1.912 (2026-12-11): spec, code and tests (12.3, 12.4, row ENSEMBLE1b, the "
                                    "last part of row ENSEMBLE1, review iter-846 nits 2 and 3). `model-routing "
                                    "evaluate` takes `--panel-oracle-k K` and passes `panel_oracle_k=K`, a K below 2 ")
    assert changelog[-212].endswith(", every output keeping its bytes without the option. No README transcript or "
                                  "evidence file changes.")
    assert changelog[-212].isascii() and len(changelog[-212].encode("utf-8")) <= 600
    # from v1.913 (row ENSEMBLE2) v1.912's clause is the Status line's second, from v1.916 (row DOC92) its fifth and
    # last, and from v1.917 (row DOC93) it is off the line
    assert "; v1.912, " not in design.split("\n", 3)[2] and "(row ENSEMBLE1b)" not in design.split("\n", 3)[2]
