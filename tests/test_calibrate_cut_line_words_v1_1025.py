"""DESIGN 10 v1.1025 (row CAL10c, review iter-985 should-fix 1 to 3, nits 1 to 3): `calibrate --outcomes FILE`'s
v1.1024 merged-case words end `that --outcomes FILE lacks`, FILE as given, and are given only when RESULTS's rows pass
v1.602's row check too, which comes before v1.990's, so a RESULTS with a row with no `item` keeps v1.1017's `, and run
again`.

To v1.1024 the words ended `that the file lacks` right after they named STATS, and such a RESULTS got them although
the run after the cut exited 2 with v1.602's row line, not v1.990's. Every case runs in-process and takes RESULTS's
digest from the stats file the run reads, so this file names no hash call (4.3 v1.715). Committed ahead of the code
(v1.1025 red commit).
"""

import ast
import contextlib
import io
import json
import os
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main
from model_routing.stats import Stats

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


def row_list(count=8, model="a/m", without_item=()):
    """The rows of RESULTS: item ``q<n>`` each, but none for the row numbers in ``without_item``."""
    rows = [{"task": "t", "model": model, "item": f"q{n}", "correct": n % 4 != 0} for n in range(count)]
    for n in without_item:
        del rows[n]["item"]
    return rows


def text(rows):
    return "".join(json.dumps(r) + "\n" for r in rows)


def calibrate(results, stats, outcomes=None):
    args = ["calibrate", "--results", str(results), "--stats", str(stats)]
    return run(args + ([] if outcomes is None else ["--outcomes", str(outcomes)]))


def probe(tmp_path):
    """SCOUT iter 970's probe: the eight records a run appends to a missing FILE, the last cut to its first 100 bytes
    with no line end; returns FILE's bytes, the cut line's number and the bytes before it."""
    folder = tmp_path / "whole"
    folder.mkdir()
    (folder / "r.jsonl").write_text(text(row_list()), encoding="utf-8")
    code, out, err = calibrate(folder / "r.jsonl", folder / "s.json", folder / "o.jsonl")
    assert (code, err) == (0, ""), err
    lines = (folder / "o.jsonl").read_bytes().splitlines(keepends=True)
    assert len(lines) == 8 and all(len(x) > 101 for x in lines)
    whole = b"".join(lines[:-1])
    return whole + lines[-1][:100], 8, len(whole)


def head(outcomes, number, count, offset):
    """v1.1017's line to its `its whole lines`, which every ending shares."""
    return (f"error: --outcomes {outcomes} ends in a cut line: line {number}, {count} bytes with no line end, is no "
            f"JSON, as an append stopped inside a record leaves it, and records appended after it would leave it "
            f"inside the file, where promote stops: cut the file to its first {offset} bytes, its whole lines")


def snapshot(folder):
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir()) if p.is_file()}


def held(stats):
    [digest] = Stats.load(stats).results_sha256()
    return digest


# --- the words name --outcomes FILE, each path as given (should-fix 2 and 3) ---------------------------------------

def test_the_merged_case_names_outcomes_file_and_keeps_each_path_as_given(tmp_path, monkeypatch):
    data, number, offset = probe(tmp_path)
    folder = tmp_path / "run"
    folder.mkdir()
    monkeypatch.chdir(folder)
    (folder / "r.jsonl").write_text(text(row_list()), encoding="utf-8")
    code, out, err = calibrate("./r.jsonl", "./s.json")
    assert (code, err) == (0, ""), err
    (folder / "o.jsonl").write_bytes(data)
    before = snapshot(folder)
    code, out, err = calibrate("./r.jsonl", "./s.json", "./o.jsonl")
    digest = held(folder / "s.json")
    words = WORDS.replace("FILE", "./o.jsonl").replace("RESULTS", "./r.jsonl").replace("STATS", "./s.json")
    assert (code, out, err) == (2, "", head("./o.jsonl", number, 100, offset) + words.replace("HEX", digest) + "\n")
    assert err.endswith(f"; the same command is then refused, since ./r.jsonl is merged into ./s.json already (results "
                        f"sha256 {digest}), so no run of it writes the records of ./r.jsonl that --outcomes ./o.jsonl "
                        "lacks\n")
    assert snapshot(folder) == before   # FILE and the stats file as they were, and no lock file left
    os.truncate(folder / "o.jsonl", offset)   # the run after the cut: v1.990's line, the paths as given too
    code, out, err = calibrate("./r.jsonl", "./s.json", "./o.jsonl")
    assert (code, out, err) == (2, "", f"error: ./r.jsonl is merged into ./s.json already (results sha256 {digest}), "
                                       "so calibrating it again would count its trials twice\n")
    assert snapshot(folder) == {**before, "o.jsonl": data[:offset]}   # review iter-986 nit 3: nothing written


# --- a RESULTS row with no item: v1.602's row check comes first (should-fix 1) --------------------------------------

@pytest.fixture
def itemless(tmp_path):
    """RESULTS whose fourth row has no `item`, merged by `calibrate` with no `--outcomes`, and the probe's FILE."""
    data, number, offset = probe(tmp_path)
    folder = tmp_path / "run"
    folder.mkdir()
    results, stats, outcomes = folder / "r.jsonl", folder / "s.json", folder / "o.jsonl"
    results.write_text(text(row_list(without_item=(3,))), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, ""), err
    held(stats)   # the stats file records RESULTS's digest, as in v1.1024's merged case
    outcomes.write_bytes(data)
    return folder, results, stats, outcomes, data, number, offset


def test_a_merged_results_with_a_row_with_no_item_keeps_v1_1017_s_words(itemless):
    folder, results, stats, outcomes, data, number, offset = itemless
    before = snapshot(folder)
    code, out, err = calibrate(results, stats, outcomes)
    assert (code, out, err) == (2, "", head(outcomes, number, 100, offset) + ", and run again\n")
    assert "the same command is then refused" not in err
    assert snapshot(folder) == before


def test_its_run_after_the_cut_is_refused_by_v1_602_s_row_line(itemless):
    folder, results, stats, outcomes, data, number, offset = itemless
    assert calibrate(results, stats, outcomes)[0] == 2
    os.truncate(outcomes, offset)
    before = snapshot(folder)
    code, out, err = calibrate(results, stats, outcomes)
    bad = {"task": "t", "model": "a/m", "correct": True}
    assert (code, out, err) == (2, "", f"error: an outcome row needs a non-empty string 'item': {bad!r}\n")
    assert "is merged into" not in err
    assert snapshot(folder) == before and outcomes.read_bytes() == data[:offset]


# --- the helper ---------------------------------------------------------------------------------------------------

def test_merged_already_asks_the_row_check_once_the_digest_is_recorded(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(row_list(without_item=(3,))), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    assert cli._merged_already(results, stats, row_list(without_item=(3,))) is None   # v1.602's ValueError
    assert cli._merged_already(results, stats, row_list()) == held(stats)   # rows that pass it
    assert cli._merged_already(results, stats, [{"task": "t", "model": "a/m", "item": "", "correct": True}]) is None


def test_the_helper_asks_item_outcomes_after_the_digest_and_catches_exception_alone():
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    [helper] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_merged_already"]
    assert [a.arg for a in helper.args.args] == ["results", "stats_path", "rows"]
    calls = [ast.unparse(n) for n in ast.walk(helper)
             if isinstance(n, ast.Call) and ast.unparse(n.func) == "item_outcomes"]
    assert calls == ["item_outcomes(rows, dataset_sha256=digest)"]
    assert [ast.unparse(h.type) for h in ast.walk(helper) if isinstance(h, ast.ExceptHandler)] == ["Exception"]
    # from v1.1026 (row CAL10d, review iter-986 nit 7) by the calls' places in the syntax tree, which no comment or
    # docstring moves, where v1.1025 read source.index over the helper's text
    place = {}
    for n in ast.walk(helper):
        if isinstance(n, ast.Call):
            place.setdefault(ast.unparse(n.func), []).append((n.lineno, n.col_offset))
    order = ["stats_path.exists", "results.read_bytes", "Stats.load", "item_outcomes"]
    assert [len(place.get(name, ())) for name in order] == [1, 1, 1, 1]
    assert sorted(order, key=lambda name: place[name]) == order   # review iter-985 nit 1: the order the items state


def test_merged_already_gives_none_for_a_non_string_item_and_raises_a_keyboard_interrupt(tmp_path, monkeypatch):
    # v1.1026 (row CAL10d, review iter-986 nit 4): `item` 7, which calibrate with no --outcomes merges and v1.602's
    # check refuses, and a KeyboardInterrupt of that check, which `except Exception` lets through
    rows = row_list()
    rows[3]["item"] = 7
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(rows), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, ""), err   # merged with no --outcomes
    assert cli._merged_already(results, stats, rows) is None
    asked = []

    def interrupted(rows, dataset_sha256):
        asked.append(dataset_sha256)
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "item_outcomes", interrupted)
    with pytest.raises(KeyboardInterrupt):
        cli._merged_already(results, stats, rows)
    assert asked == [held(stats)]   # raised by the row check, once the stats file records the digest


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

WORDS = "; the same command is then refused, since RESULTS is merged into STATS already (results sha256 HEX), so no run of it writes the records of RESULTS that --outcomes FILE lacks"
ITEMS = [
    "  - v1.1025 the merged case's words (row CAL10c, review iter-985 should-fix 2 and 3; 10 v1.1024): v1.1024's merged-case words ended `that the file lacks` right after they named STATS, so a reader could take the file for the stats file, where it is FILE. From v1.1025 they end `that --outcomes FILE lacks`, as the line's first words name FILE, so the words after `its whole lines` are `; the same command is then refused, since RESULTS is merged into STATS already (results sha256 HEX), so no run of it writes the records of RESULTS that --outcomes FILE lacks`, RESULTS, STATS and FILE the paths as given, a leading `./` kept, and HEX the digest.",
    "  - v1.1025 the row check (row CAL10c, review iter-985 should-fix 1; 10 v1.602, v1.990, v1.1024): on every run with `--outcomes`, v1.602's row check (`item_outcomes`, which refuses a row whose `task`, `model` or `item` is no non-empty string) comes before v1.990's check, and `calibrate` with no `--outcomes` merges a RESULTS whose rows have no `item`. So to v1.1024 such a RESULTS, once merged, got the merged words, and the same command after the cut exited 2 with v1.602's `an outcome row needs a non-empty string 'item'` line, not with v1.990's. From v1.1025, once the stats file records RESULTS's digest, the run asks v1.602's row check of RESULTS's rows too, and any `Exception` of it keeps v1.1017's `, and run again`, as v1.1024 the other cases' later checks do; the run after the cut then exits 2 with v1.602's line, as at v1.1024. So the merged words are given only when the same command run after the cut, on the files as read at the refusal (v1.1024 limits), passes every check before v1.990's and is refused by it.",
    "  - v1.1025 the order (review iter-985 nit 1): v1.1024 the merged case's `reads RESULTS's sha256 and, when the stats file exists, loads it` names the steps the other way round from the code: the run asks whether the stats file exists, and only then reads RESULTS's sha256 and loads the stats file, and from v1.1025, when that file records the digest, runs v1.602's row check; with no stats file it reads neither file again and keeps v1.1017's words.",
    "  - v1.1025 unchanged: the refusal's place, its words to `its whole lines`, exit 2, nothing on stdout, FILE and the stats file as they were and no lock file left (v1.1017); v1.1017's `, and run again` in every case where the stats file is missing, cannot be read or records no digest of RESULTS; every byte, line and exit code of a run on a FILE with no cut line; every README transcript and evidence file, `promote`, `load_records` and `model_routing.__all__`.",
    "  - v1.1025 code and tests: `_merged_already(results, stats, rows)` (model_routing/cli.py) returns RESULTS's sha256 when the stats file exists and records it and `item_outcomes(rows, dataset_sha256=digest)` raises nothing, else None, and None on any `Exception` of its reads or of that check; `_cmd_calibrate`'s `if cut is not None:` block calls it with RESULTS, the stats path and the rows it read. Tests (tests/test_calibrate_cut_line_words_v1_1025.py): the merged case run from its folder with `./r.jsonl`, `./s.json` and `./o.jsonl`, its stderr keeping each `./`; a RESULTS with a row with no `item` merged with no `--outcomes`, its run with v1.1017's words and, after the cut, exit 2 with v1.602's line and the folder as it was; the helper's None for such rows; and these items, the CHANGELOG line and the Status clause. tests/test_calibrate_cut_line_merged_v1_1024.py: its merged-case tests read v1.1025's words, its helper tests pass the rows, the `prefix` case's run after the cut asserts v1.999's stdout line (review iter-985 nit 2), and the stats file that is no JSON is cut and run again to meet the load's error (nit 3). tests/test_design_hash_as_stored_v1_972.py reads `item_outcomes`'s two calls in cli.py, `_cmd_calibrate`'s and `_merged_already`'s, which only `_cmd_calibrate` calls.",
]
LINE = "- v1.1025 (2026-12-18): spec, code and tests (10, row CAL10c, review iter-985 should-fix 1 to 3). `calibrate --outcomes FILE`'s v1.1024 merged-case words end `that --outcomes FILE lacks`, where `that the file lacks` followed STATS, and are given only when RESULTS's rows pass v1.602's row check too, which comes before v1.990's: a RESULTS with a row with no `item` keeps v1.1017's `, and run again`. Every other line, the exit code and every README transcript and evidence file are unchanged."
CLAUSE = "v1.1025, spec, code and tests: `calibrate --outcomes FILE`'s cut-line refusal says the records are the ones --outcomes FILE lacks, and says the same command is then refused only when RESULTS's rows pass v1.602's row check too, which comes before v1.990's, where v1.1024 said it of a RESULTS with a row with no `item` (row CAL10c)"


def test_the_spec_items_follow_v1_1024_s_and_precede_promote():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1024 code and tests: `_merged_already(results, stats)` ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1026 (row CAL10d) its items follow v1.1025's, before v1.603's promote bullet
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1026 the row check's place (row CAL10d, review iter-986 ")
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000
    assert ITEMS[0].count("`" + WORDS + "`") == 1   # the words the merged-case test reads from the run


def test_the_changelog_holds_v1_1025_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1025_and_the_status_line_leads_with_it until v1.1026 (row CAL10d),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1025_and_its_clause_comes_second_in_the_status_line until v1.1030 (row OUT5),
    # whose clause pushed v1.1025's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-176] == LINE
    assert changelog[-177].startswith("- v1.1024 (2026-12-18): ")
    assert changelog[-175].startswith("- v1.1026 (2026-12-18): ")  # from v1.1026 (row CAL10d)
    assert sum(x.startswith("- v1.1025 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030
    assert "; v1.1020, " not in status and "(row ARGS1)" not in status  # v1.1025's clause pushed v1.1020's off
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029 (row CAL10e)
    assert "; v1.1023, " not in status and "(row OUT4b)" not in status  # from v1.1028 (row ARGS2)
    assert "; v1.1022, " not in status and "(row OUT4)" not in status  # from v1.1027 (row CAL10a)
    assert "; v1.1021, " not in status and "(row OUT3)" not in status  # from v1.1026 (row CAL10d)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
