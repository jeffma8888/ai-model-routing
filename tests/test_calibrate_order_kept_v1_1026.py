"""DESIGN 10 v1.1026 (row CAL10d, review iter-986 nits 1, 2, 4 and 7): `calibrate --outcomes FILE` keeps v1.1017's
cut-line refusal before v1.602's row check, so a RESULTS with a row with no `item` meets the refusal first, with
`, and run again`, with or without a stats file, and the run after the cut meets v1.602's line; and v1.1025's
merged-case words stay. No package module changes. Every case runs in-process and reads no hash, so this file names
no hash call (4.3 v1.715).
"""

import ast
import contextlib
import io
import json
import os
from pathlib import Path

import model_routing.cli as cli
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def text(rows):
    return "".join(json.dumps(r) + "\n" for r in rows)


def row_list(without_item=()):
    rows = [{"task": "t", "model": "a/m", "item": f"q{n}", "correct": n % 4 != 0} for n in range(8)]
    for n in without_item:
        del rows[n]["item"]
    return rows


def calibrate(results, stats, outcomes=None):
    args = ["calibrate", "--results", str(results), "--stats", str(stats)]
    return run(args + ([] if outcomes is None else ["--outcomes", str(outcomes)]))


def snapshot(folder):
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir()) if p.is_file()}


# --- nit 1: the order kept ------------------------------------------------------------------------------------------

def test_an_itemless_results_with_no_stats_file_meets_the_cut_line_refusal_first(tmp_path):
    whole = tmp_path / "whole"
    whole.mkdir()
    (whole / "r.jsonl").write_text(text(row_list()), encoding="utf-8")
    assert calibrate(whole / "r.jsonl", whole / "s.json", whole / "o.jsonl")[0] == 0
    lines = (whole / "o.jsonl").read_bytes().splitlines(keepends=True)
    assert len(lines) == 8 and all(len(x) > 101 for x in lines)
    offset = len(b"".join(lines[:-1]))
    data = b"".join(lines[:-1]) + lines[-1][:100]   # SCOUT iter 970's probe FILE: its eighth line cut to 100 bytes
    folder = tmp_path / "run"
    folder.mkdir()
    results, stats, outcomes = folder / "r.jsonl", folder / "s.json", folder / "o.jsonl"
    results.write_text(text(row_list(without_item=(3,))), encoding="utf-8")
    outcomes.write_bytes(data)
    before = snapshot(folder)
    assert not stats.exists()
    code, out, err = calibrate(results, stats, outcomes)
    assert (code, out) == (2, "")
    assert err == (f"error: --outcomes {outcomes} ends in a cut line: line 8, 100 bytes with no line end, is no JSON, "
                   "as an append stopped inside a record leaves it, and records appended after it would leave it "
                   f"inside the file, where promote stops: cut the file to its first {offset} bytes, its whole lines, "
                   "and run again\n")
    assert snapshot(folder) == before
    os.truncate(outcomes, offset)
    before = snapshot(folder)
    code, out, err = calibrate(results, stats, outcomes)
    bad = {"task": "t", "model": "a/m", "correct": True}
    assert (code, out, err) == (2, "", f"error: an outcome row needs a non-empty string 'item': {bad!r}\n")
    assert snapshot(folder) == before and not stats.exists()


def test_calibrate_asks_the_cut_line_before_the_row_check():
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    [func] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_calibrate"]
    place = {}
    for n in ast.walk(func):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            place.setdefault(n.func.id, []).append(n.lineno)
    assert len(place["_cut_last_line"]) == 1 and len(place["item_outcomes"]) == 1
    assert place["_cut_last_line"][0] < place["item_outcomes"][0]


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

ITEMS = [
    "  - v1.1026 the row check's place (row CAL10d, review iter-986 nit 1; 10 v1.602, v1.1017, v1.1025): a RESULTS with a row whose `item` is missing or no non-empty string passes no run with `--outcomes`, with or without a stats file, since v1.602's row check refuses it on every such run; when FILE ends in a cut line, v1.1017's refusal comes first and ends `, and run again` (v1.1025 the row check), and the run after the cut exits 2 with v1.602's line. v1.1026 keeps that order and those words: no run with `--outcomes FILE` passes without the cut v1.1017's line asks for, whatever RESULTS holds, so the cut is no wasted step; `, and run again` names the next step, not a run that passes, as a later check of that run (v1.602's row check, v1.990's or v1.999's) may still refuse it; and asking the row check first would change only which of two refusals, both to be met, comes first, each exiting 2 with nothing written. The merged words stay the one case whose line names the refusal that follows, since there no run of the same command writes the records --outcomes FILE lacks.",
    "  - v1.1026 the words kept (review iter-986 nit 2; 10 v1.1024, v1.1025): v1.1025's merged-case words stay as they are. `the same command` is the command that wrote the line to stderr, the one v1.1017's `, and run again` asks to run again, and in `so no run of it writes` `it` is that command, since a run is of a command, not of RESULTS or STATS. New words would change the bytes v1.1024 and v1.1025 pin, in their items and their tests, and state no fact the line lacks.",
    "  - v1.1026 unchanged: every byte of model_routing/, so every line, exit code and file of every `calibrate` run and the order of its checks; every README transcript and evidence file, `promote`, `load_records` and `model_routing.__all__`; v1.1025's items as written.",
    "  - v1.1026 tests: tests/test_calibrate_cut_line_words_v1_1025.py gains a helper test, a RESULTS whose fourth row's `item` is `7`, which `calibrate` with no `--outcomes` merges and v1.602's check refuses, giving None, and a `KeyboardInterrupt` that `item_outcomes` raises once the digest is recorded raised by the helper (review iter-986 nit 4); its order test reads the helper's calls by their places in its syntax tree, `stats_path.exists`, `results.read_bytes`, `Stats.load` and `item_outcomes`, each once and in that order, where v1.1025 read `source.index` over its text, which a comment or docstring naming a call moves (nit 7); its items test reads v1.1026's first item after v1.1025's last. tests/test_calibrate_order_kept_v1_1026.py: a RESULTS with a row with no `item` and no stats file, its run on the cut FILE refused by v1.1017's line with `, and run again` and the run after the cut by v1.602's line, the folder as it was after each; these items, the CHANGELOG line and the Status clause.",
]
LINE = "- v1.1026 (2026-12-18): docs and tests (10, row CAL10d, review iter-986 nits 1, 2, 4 and 7). DESIGN 10 says why `calibrate --outcomes FILE` keeps v1.1017's cut-line refusal before v1.602's row check, so a RESULTS with a row with no `item` meets the refusal first with or without a stats file, and why v1.1025's merged-case words stay, and the v1.1025 tests pin a non-string `item`, a `KeyboardInterrupt` of the row check and the helper's order by its calls. No package module, README transcript or evidence file changes."
CLAUSE = "v1.1026, docs and tests: DESIGN 10 says why `calibrate --outcomes FILE`'s cut-line refusal stays before v1.602's row check and why its merged-case words stay, and the v1.1025 tests pin a non-string `item` and the helper's order by its calls (row CAL10d)"


def test_the_items_follow_v1_1025_s_and_precede_promote():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines)
            if x.startswith("  - v1.1025 code and tests: `_merged_already(results, stats, rows)` ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1027 (row CAL10a) its items follow v1.1026's, before v1.603's promote bullet
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1027 a stopped append cut (row CAL10a; ")
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1026_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1026_and_the_status_line_leads_with_it until v1.1027 (row CAL10a),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1026_and_its_clause_comes_second_in_the_status_line until v1.1031 (row STATS2),
    # whose clause pushed v1.1026's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-175] == LINE
    assert changelog[-176].startswith("- v1.1025 (2026-12-18): ")
    assert changelog[-174].startswith("- v1.1027 (2026-12-18): ")  # from v1.1027 (row CAL10a)
    assert sum(x.startswith("- v1.1026 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031
    assert "; v1.1021, " not in status and "(row OUT3)" not in status  # v1.1026's clause pushed v1.1021's off
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029 (row CAL10e)
    assert "; v1.1023, " not in status and "(row OUT4b)" not in status  # from v1.1028 (row ARGS2)
    assert "; v1.1022, " not in status and "(row OUT4)" not in status  # from v1.1027 (row CAL10a)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
