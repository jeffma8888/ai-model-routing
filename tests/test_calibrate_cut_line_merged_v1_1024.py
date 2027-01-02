"""DESIGN 10 v1.1024 (row CAL10b, review iter-975 should-fix 2): when the stats file records RESULTS already,
`calibrate --outcomes FILE`'s v1.1017 cut-line refusal says the same command is then refused, so no run of it writes
the records of RESULTS that the file lacks, where v1.1023 said to cut the file and run again.

To v1.1023 the line ended `and run again` whatever the stats file held, and in this case the run after the cut exited
2 with v1.990's line. Every case runs in-process and takes RESULTS's digest from the stats file the run reads, so this
file names no hash call (4.3 v1.715). Committed ahead of the code (v1.1024 red commit).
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


def rows(count=8, model="a/m"):
    return "".join(json.dumps({"task": "t", "model": model, "item": f"q{n}", "correct": n % 4 != 0}) + "\n"
                   for n in range(count))


def calibrate(results, stats, outcomes=None):
    args = ["calibrate", "--results", str(results), "--stats", str(stats)]
    return run(args + ([] if outcomes is None else ["--outcomes", str(outcomes)]))


def probe(tmp_path, model="a/m"):
    """SCOUT iter 970's probe: the eight records a run appends to a missing FILE, the last cut to its first 100 bytes
    with no line end; returns FILE's bytes, the cut line's number and the bytes before it. From v1.1027 (row
    CAL10a) a run whose stats file records no digest of RESULTS cuts a cut line that starts one of its own records,
    so the cases that keep v1.1017's words take the records of another model (`c/o`), which start none of the
    run's (`a/m`); the merged case keeps the run's own, which v1.1024's words still refuse."""
    folder = tmp_path / "whole"
    folder.mkdir()
    (folder / "r.jsonl").write_text(rows(model=model), encoding="utf-8")
    code, out, err = calibrate(folder / "r.jsonl", folder / "s.json", folder / "o.jsonl")
    assert (code, err) == (0, ""), err
    lines = (folder / "o.jsonl").read_bytes().splitlines(keepends=True)
    assert len(lines) == 8 and all(len(x) > 101 for x in lines)
    whole = b"".join(lines[:-1])
    return whole + lines[-1][:100], 8, len(whole)


def head(outcomes, number, count, offset):
    """v1.1017's line to its `its whole lines`, which both endings share."""
    return (f"error: --outcomes {outcomes} ends in a cut line: line {number}, {count} bytes with no line end, is no "
            f"JSON, as an append stopped inside a record leaves it, and records appended after it would leave it "
            f"inside the file, where promote stops: cut the file to its first {offset} bytes, its whole lines")


def snapshot(folder):
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir()) if p.is_file()}


def parsed(text):
    return [json.loads(x) for x in text.splitlines()]


def held(stats):
    [digest] = Stats.load(stats).results_sha256()
    return digest


def folder_of(tmp_path):
    folder = tmp_path / "run"
    folder.mkdir()
    return folder, folder / "r.jsonl", folder / "s.json", folder / "o.jsonl"


# --- the merged case ----------------------------------------------------------------------------------------------

@pytest.fixture
def merged(tmp_path):
    """A stats file that records RESULTS, as a run to v1.1014 left it once its save was done, and the probe's FILE."""
    data, number, offset = probe(tmp_path)
    folder, results, stats, outcomes = folder_of(tmp_path)
    results.write_text(rows(), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, ""), err
    outcomes.write_bytes(data)
    return folder, results, stats, outcomes, data, number, offset


def test_the_merged_case_says_the_same_command_is_then_refused(merged):
    folder, results, stats, outcomes, data, number, offset = merged
    before = snapshot(folder)
    code, out, err = calibrate(results, stats, outcomes)
    # from v1.1025 (row CAL10c) the words end `that --outcomes FILE lacks`
    words = WORDS_V1_1025.replace("FILE", str(outcomes)).replace("RESULTS", str(results))
    words = words.replace("STATS", str(stats)).replace("HEX", held(stats))
    assert (code, out, err) == (2, "", head(outcomes, number, 100, offset) + words + "\n")
    assert err.endswith(f"; the same command is then refused, since {results} is merged into {stats} already "
                        f"(results sha256 {held(stats)}), so no run of it writes the records of {results} that "
                        f"--outcomes {outcomes} lacks\n")  # from v1.1025 (row CAL10c)
    assert snapshot(folder) == before   # FILE and the stats file as they were, and no lock file left


def test_the_run_after_the_cut_is_refused_by_v1_990_s_line_as_the_refusal_says(merged):
    folder, results, stats, outcomes, data, number, offset = merged
    assert calibrate(results, stats, outcomes)[0] == 2
    os.truncate(outcomes, offset)
    before = snapshot(folder)
    code, out, err = calibrate(results, stats, outcomes)
    assert (code, out, err) == (2, "", f"error: {results} is merged into {stats} already (results sha256 "
                                       f"{held(stats)}), so calibrating it again would count its trials twice\n")
    assert snapshot(folder) == before and outcomes.read_bytes() == data[:offset]


# --- the other cases keep v1.1017's words -------------------------------------------------------------------------

@pytest.mark.parametrize("case", ["none", "other", "prefix"])
def test_a_stats_file_that_records_no_digest_of_results_keeps_v1_1017_s_words(tmp_path, case):
    data, number, offset = probe(tmp_path, "c/o")   # from v1.1027 (row CAL10a)
    folder, results, stats, outcomes = folder_of(tmp_path)
    first = None
    if case != "none":   # "other": another results file; "prefix": RESULTS's first four lines, read past by v1.999
        results.write_text(rows(model="b/n") if case == "other" else rows(4), encoding="utf-8")
        code, out, err = calibrate(results, stats)
        assert (code, err) == (0, ""), err
        first = held(stats)
    results.write_text(rows(), encoding="utf-8")
    outcomes.write_bytes(data)
    before = snapshot(folder)
    code, out, err = calibrate(results, stats, outcomes)
    assert (code, out, err) == (2, "", head(outcomes, number, 100, offset) + ", and run again\n")
    assert snapshot(folder) == before
    os.truncate(outcomes, offset)
    code, out, err = calibrate(results, stats, outcomes)   # the run again the words name merges RESULTS
    assert (code, err) == (0, ""), err
    assert outcomes.read_bytes()[:offset] == data[:offset] and outcomes.stat().st_size > offset
    # review iter-985 nit 2 (v1.1025, row CAL10c): only the prefix case merges RESULTS from line 5, by v1.999
    v1_999 = (f"\nmerged {results} from line 5: lines 1 to 4, its first {len(rows(4).encode())} bytes, are merged "
              f"already (results sha256 {first})\n")
    assert (v1_999 in out) == (case == "prefix") and (f"merged {results} from line" in out) == (case == "prefix")


def test_a_stats_file_the_run_cannot_load_keeps_v1_1017_s_words(tmp_path):
    data, number, offset = probe(tmp_path, "c/o")   # from v1.1027 (row CAL10a)
    folder, results, stats, outcomes = folder_of(tmp_path)
    results.write_text(rows(), encoding="utf-8")
    stats.write_bytes(b'{"stats": ')
    outcomes.write_bytes(data)
    before = snapshot(folder)
    code, out, err = calibrate(results, stats, outcomes)
    assert (code, out, err) == (2, "", head(outcomes, number, 100, offset) + ", and run again\n")
    assert snapshot(folder) == before
    # review iter-985 nit 3 (v1.1025, row CAL10c): the run after the cut meets the load's error where v1.990 reads
    with pytest.raises(ValueError) as load:
        Stats.load(stats)
    os.truncate(outcomes, offset)
    before = snapshot(folder)
    code, out, err = calibrate(results, stats, outcomes)
    assert (code, out, err) == (2, "", f"error: {load.value}\n")
    assert snapshot(folder) == before and outcomes.read_bytes() == data[:offset]


# --- the helper ---------------------------------------------------------------------------------------------------

def test_merged_already_gives_the_recorded_digest_or_none(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(rows(), encoding="utf-8")
    assert cli._merged_already(results, stats, parsed(rows())) is None   # no stats file; the rows from v1.1025
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, ""), err
    assert cli._merged_already(results, stats, parsed(rows())) == held(stats)
    results.write_text(rows(model="b/n"), encoding="utf-8")
    assert cli._merged_already(results, stats, parsed(rows(model="b/n"))) is None   # another results file
    assert cli._merged_already(tmp_path / "missing.jsonl", stats, parsed(rows())) is None   # an OSError of the read
    stats.write_bytes(b"[")
    assert cli._merged_already(results, stats, parsed(rows(model="b/n"))) is None   # a ValueError of the load


def test_a_keyboard_interrupt_of_the_load_is_raised(tmp_path, monkeypatch):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(rows(), encoding="utf-8")
    stats.write_text('{"stats": []}', encoding="utf-8")

    def stop(cls, path):
        raise KeyboardInterrupt

    monkeypatch.setattr(Stats, "load", classmethod(stop))
    with pytest.raises(KeyboardInterrupt):
        cli._merged_already(results, stats, parsed(rows()))


def test_a_file_with_no_cut_line_never_asks_the_helper(tmp_path, monkeypatch):
    def ask(*args):
        raise AssertionError("asked")

    monkeypatch.setattr(cli, "_merged_already", ask)
    results, stats, outcomes = tmp_path / "r.jsonl", tmp_path / "s.json", tmp_path / "o.jsonl"
    results.write_text(rows(), encoding="utf-8")
    outcomes.write_bytes(b'{"task": "x"}\n')
    code, out, err = calibrate(results, stats, outcomes)
    assert (code, err) == (0, ""), err


# --- the code -----------------------------------------------------------------------------------------------------

def test_the_cut_line_block_asks_the_helper_with_results_and_the_stats_path():
    # from v1.1025 (row CAL10c) with RESULTS's rows too, by the call pinned below (review iter-986 nit 5)
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    [func] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_calibrate"]
    [block] = [n for n in ast.walk(func) if isinstance(n, ast.If) and ast.unparse(n.test) == "cut is not None"]
    calls = [ast.unparse(n) for n in ast.walk(block)
             if isinstance(n, ast.Call) and ast.unparse(n.func) == "_merged_already"]
    assert calls == ["_merged_already(Path(args.results), stats_path, rows)"]  # from v1.1025 (row CAL10c), the rows too
    [helper] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_merged_already"]
    assert [ast.unparse(h.type) for h in ast.walk(helper) if isinstance(h, ast.ExceptHandler)] == ["Exception"]


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

WORDS = "; the same command is then refused, since RESULTS is merged into STATS already (results sha256 HEX), so no run of it writes the records of RESULTS that the file lacks"
WORDS_V1_1025 = WORDS.replace(" that the file lacks", " that --outcomes FILE lacks")  # DESIGN 10 v1.1025 (row CAL10c)
ITEMS = [
    "  - v1.1024 the merged case (row CAL10b, review iter-975 should-fix 2; 10 v1.990, v1.1017): to v1.1023 v1.1017's refusal ended `cut the file to its first K bytes, its whole lines, and run again` whatever the stats file held, so when that file recorded RESULTS's digest already, as a run that saved it and then stopped inside its append leaves it, the order of every run to v1.1014 (v1.1015 append first), the same command run after the cut exited 2 with v1.990's `is merged into ... already` line, and a person who read only the refusal did not learn that no run of it writes the records of RESULTS that FILE lacks. From v1.1024, on a cut line the run reads RESULTS's sha256 and, when the stats file exists, loads it, as v1.990's check does once the stats file is read, and when that file records the digest the line's words after `its whole lines` are `; the same command is then refused, since RESULTS is merged into STATS already (results sha256 HEX), so no run of it writes the records of RESULTS that the file lacks`, RESULTS and STATS the paths as given and HEX the digest, as v1.990's line names them. The rest of the line, exit 2, nothing on stdout, FILE and the stats file as they were and no lock file left are v1.1017's, so the refusal still comes before v1.990's.",
    "  - v1.1024 the other cases: a stats file that is missing, that records no digest of RESULTS, or that records only the digest of a first part of RESULTS, whose lines after it v1.999 merges, keeps v1.1017's `, and run again`, since v1.990's check does not refuse that run, though a later check may, v1.1006's rows merged already say, which this refusal does not ask. So does a stats file the run cannot read: any `Exception` of reading RESULTS or loading the stats file keeps v1.1017's words, and the run after the cut meets that error where v1.990's check reads the file, as at v1.1023. Only a run with a cut line reads the stats file early; a FILE with no cut line has it read once, where v1.990 reads it.",
    "  - v1.1024 limits: the words are the stats file's as read at the refusal, so a stats file changed before the run again changes what that run meets. The run does not tell a stopped append of RESULTS from a cut line another writer or a person left, so the words say what the same command does, not which records FILE lacks: in the merged case no run of it writes any record of RESULTS, and v1.1017 the run again's `the stopped run's unwritten records lost` is the case of a stopped append of it. The words name no other way to write those records.",
    "  - v1.1024 earlier words and unchanged: v1.1017 cut last line's line, which ends `its whole lines, and run again`, and v1.1017 limits' last sentence, that the refusal's `run again` is the same command and in the merged case is refused by v1.990's line once FILE is cut (row CAL10b), hold to v1.1023 for every stats file; from v1.1024 the merged case's line says so. Unchanged: v1.1017's line in every other case, so every byte, line and exit code of a run on a FILE with no cut line or whose stats file records no digest of RESULTS, every README transcript and evidence file, `promote`, `load_records`, every check before v1.1017's and its order, and `model_routing.__all__`.",
    "  - v1.1024 code and tests: `_merged_already(results, stats)` (model_routing/cli.py) returns RESULTS's sha256 when the stats file exists and records it, else None, and None on any `Exception` of its reads; `_cmd_calibrate`'s `if cut is not None:` block calls it with RESULTS and the stats path and ends the line with v1.1017's `, and run again` on None and with the words above on a digest. Tests (tests/test_calibrate_cut_line_merged_v1_1024.py): SCOUT iter 970's probe case with a stats file that records RESULTS, its stderr the line above, nothing on stdout, exit 2 and the folder's bytes as they were, and FILE then cut to its first K bytes and the same command exiting 2 with v1.990's line, as the refusal says; a stats file that is missing, records another results file or a first part of RESULTS, each with v1.1017's words and the run after the cut exiting 0, and one that is no JSON with v1.1017's words; the helper's results, a `KeyboardInterrupt` of its load raised, and a FILE with no cut line never calling it; and these items, the CHANGELOG line and the Status clause. tests/test_calibrate_cut_line_v1_1017.py's probe test keeps its `none` and `other` cases, its `merged` case moved here.",
]
LINE = "- v1.1024 (2026-12-18): spec, code and tests (10, row CAL10b, review iter-975 should-fix 2). When the stats file records RESULTS's digest already, `calibrate --outcomes FILE`'s v1.1017 cut-line refusal says the same command is then refused, by v1.990's line, so no run of it writes the records of RESULTS that the file lacks, where v1.1023 said to cut the file and run again. Every other case's line, the exit code and every README transcript and evidence file are unchanged."
CLAUSE = "v1.1024, spec, code and tests: `calibrate --outcomes FILE`'s cut-line refusal, when the stats file records RESULTS already, says the same command is then refused, so no run of it writes the records the file lacks, where v1.1023 said to run again (row CAL10b)"


def test_the_spec_items_follow_v1_1021_s_and_precede_promote():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1021 code and tests: `_append_outcomes` (model_routing/cli.py) ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1025 (row CAL10c) its items follow v1.1024's, before v1.603's promote bullet
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1025 the merged case's words (row CAL10c, review iter-985 ")
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000
    assert ITEMS[0].count("`" + WORDS + "`") == 1   # the words the merged-case test reads from the run


def test_the_changelog_holds_v1_1024_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1024_and_the_status_line_leads_with_it until v1.1025 (row CAL10c),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1024_and_its_clause_comes_second_in_the_status_line until v1.1029 (row CAL10e),
    # whose clause pushed v1.1024's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-177] == LINE
    assert changelog[-178].startswith("- v1.1023 (2026-12-18): ")
    assert changelog[-176].startswith("- v1.1025 (2026-12-18): ")  # from v1.1025 (row CAL10c)
    assert sum(x.startswith("- v1.1024 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029
    assert "; v1.1019, " not in status and "(row CAL9d)" not in status  # v1.1024's clause pushed v1.1019's off
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert "; v1.1023, " not in status and "(row OUT4b)" not in status  # from v1.1028 (row ARGS2)
    assert "; v1.1022, " not in status and "(row OUT4)" not in status  # from v1.1027 (row CAL10a)
    assert "; v1.1021, " not in status and "(row OUT3)" not in status  # from v1.1026 (row CAL10d)
    assert "; v1.1020, " not in status and "(row ARGS1)" not in status  # from v1.1025 (row CAL10c)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
