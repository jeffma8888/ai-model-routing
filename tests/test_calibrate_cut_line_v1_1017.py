"""DESIGN 10 v1.1017 (row CAL10, SCOUT iter 970): `calibrate --outcomes FILE` refuses a FILE whose last line has no
line end and is no JSON, as a run ended inside its append leaves it, naming the line and the bytes to cut FILE to.

To v1.1016 the run wrote v1.602's line end after such a line and then its records, exit 0, so the cut line sat between
whole records and every later `promote --outcomes FILE` stopped at it with exit 2. Every case runs in-process and pins
no value by a digest (4.3 v1.715); FILE's bytes of a run not refused are pinned against the bytes a run appends to a
missing FILE. Committed ahead of the code (v1.1017 red commit).
"""

import ast
import codecs
import contextlib
import io
import json
import os
import sys
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main
from model_routing.monitor import load_records

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def results_rows(path, model="a/m"):
    path.write_text("".join(json.dumps({"task": "t", "model": model, "item": f"q{n}", "correct": n % 4 != 0}) + "\n"
                            for n in range(8)), encoding="utf-8")
    return path


def calibrate(folder, outcomes, model="a/m"):
    results, stats = results_rows(folder / "r.jsonl", model), folder / "s.json"
    return run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)]), stats


def records(tmp_path, model="a/m"):
    """The bytes a run appends to a missing FILE, in a folder of its own: eight records, each with its line end.
    From v1.1027 (row CAL10a) the run cuts a cut line that starts one of its own records, so a refusal case takes
    its cut line from another model's records (`c/o`), which starts none of the run's (`a/m`)."""
    folder = tmp_path / ("whole" if model == "a/m" else "whole-" + model.replace("/", "-"))
    folder.mkdir()
    (code, out, err), _ = calibrate(folder, folder / "o.jsonl", model)
    assert (code, err) == (0, ""), err
    return (folder / "o.jsonl").read_bytes()


def refusal(outcomes, number, count, offset):
    return (f"error: --outcomes {outcomes} ends in a cut line: line {number}, {count} bytes with no line end, is no "
            f"JSON, as an append stopped inside a record leaves it, and records appended after it would leave it "
            f"inside the file, where promote stops: cut the file to its first {offset} bytes, its whole lines, and "
            f"run again\n")


def probe_bytes(rec):
    """SCOUT iter 970's probe: whole records and then the first 100 bytes of the next, with no line end."""
    lines = rec.splitlines(keepends=True)
    assert len(lines) == 8 and all(len(x) > 101 for x in lines)
    whole = b"".join(lines[:-1])
    return whole + lines[-1][:100], len(lines), len(whole)


def snapshot(folder):
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir()) if p.is_file()}


# --- the refusal ------------------------------------------------------------------------------------------------

# the "merged" case, a stats file that holds RESULTS already, has its own words from v1.1024 (row CAL10b):
# tests/test_calibrate_cut_line_merged_v1_1024.py
@pytest.mark.parametrize("stats_held", ["none", "other"])
def test_the_probe_s_cut_line_is_refused_with_nothing_written(tmp_path, stats_held):
    rec = records(tmp_path, "c/o")   # from v1.1027 (row CAL10a): a cut line that starts no record of the run
    data, number, offset = probe_bytes(rec)
    folder = tmp_path / "run"
    folder.mkdir()
    if stats_held != "none":   # "other": the stats file holds another results file
        results = results_rows(folder / "r.jsonl", "b/n")
        code, out, err = run(["calibrate", "--results", str(results), "--stats", str(folder / "s.json")])
        assert (code, err) == (0, ""), err
    outcomes = folder / "o.jsonl"
    outcomes.write_bytes(data)
    results_rows(folder / "r.jsonl")
    before = snapshot(folder)
    (code, out, err), stats = calibrate(folder, outcomes)
    assert (code, out, err) == (2, "", refusal(outcomes, number, 100, offset))
    assert snapshot(folder) == before   # FILE and the stats file as they were, and no lock file left
    assert stats.exists() == (stats_held != "none")


CASES = {
    "one-line": (b'{"task": "x", "mo', 1, 17, 0),
    "crlf": (b'{"a": 1}\r\n{"b": 2}\r\n{"c": ', 3, 6, 20),
    "not-utf8": (b'{"a": 1}\n\xff\xfe{"b', 2, 5, 9),
    "blank-before": (b'{"a": 1}\n\n\n{"b": ', 4, 6, 11),
    "bom-cut": (codecs.BOM_UTF8 + b'{"a": ', 1, 9, 0),
    "spaces": (b'{"a": 1}\n  {"b"', 2, 6, 9),
    "cr-lines": (b'{}\r{"b": ', 2, 6, 3),   # review iter-975 must-fix 1: a lone \r ends a line, as the reader reads it
    "cr-mixed": (b'{}\r\n{}\r{}\n{"d', 4, 3, 10),
    # review iter-975 must-fix 2: a line nested past json's depth raises RecursionError, which `_cut_last_line` reads
    # as no JSON too. 2,000 brackets pass that depth on 3.10 and 3.11, whose C scanner stops at the recursion limit
    # (1,000), so CI's 3.10 and 3.11 jobs pin the RecursionError arm; from 3.12 the C scanner nests deeper (on one
    # machine, of ten depths from 1,000 to 1,000,000 brackets the first to raise RecursionError was 10,000 on 3.12
    # and 3.13 and 100,000 on 3.14), so there the line ends inside the nesting and raises ValueError (review
    # iter-985 nit 5, row T153)
    "deep": (b'{}\n' + b"[" * 2000, 2, 2000, 3),
}


@pytest.mark.parametrize("case", list(CASES))
def test_each_cut_line_is_named_by_its_number_bytes_and_place(tmp_path, case):
    data, number, count, offset = CASES[case]
    assert len(data) - offset == count
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(data)
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert (code, out, err) == (2, "", refusal(outcomes, number, count, offset))
    assert outcomes.read_bytes() == data and not stats.exists()
    with pytest.raises((ValueError, RecursionError)) as caught:
        load_records(str(outcomes))
    if caught.type is ValueError:   # the reader names the line the refusal names
        assert str(caught.value).startswith(f"{outcomes}:{number}: ")


def test_a_file_over_one_mebibyte_is_counted_across_its_reads(tmp_path):
    # 64-byte lines, so the 16384th line's line end is the last byte of the first 1 MiB read
    line = lambda n: b'{"n": "%08d", "pad": "' % n + b"x" * 35 + b'"}\n'
    assert len(line(0)) == 64 and 16384 * 64 == 1 << 20
    whole = b"".join(line(n) for n in range(20000))
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(whole + b'{"n": 2')
    (code, out, err), _ = calibrate(tmp_path, outcomes)
    assert (code, out, err) == (2, "", refusal(outcomes, 20001, 7, len(whole)))
    assert outcomes.read_bytes() == whole + b'{"n": 2'


def test_a_cut_line_longer_than_a_read_after_a_read_that_ends_in_a_line_end(tmp_path):
    # review iter-975 nit: the first 1 MiB read ends in \n and the next reads hold none, so the offset it set stays
    line = lambda n: b'{"n": "%08d", "pad": "' % n + b"x" * 35 + b'"}\n'
    whole = b"".join(line(n) for n in range(16384))
    tail = b'{"n": "' + b"y" * ((1 << 20) + 10)
    assert len(whole) == 1 << 20
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(whole + tail)
    (code, out, err), _ = calibrate(tmp_path, outcomes)
    assert (code, out, err) == (2, "", refusal(outcomes, 16385, len(tail), 1 << 20))


def test_a_crlf_split_between_two_reads_is_one_line_end(tmp_path):
    # the 16384th line ends in \r\n with its \r the last byte of the first 1 MiB read and its \n the next read's first
    line = lambda n: b'{"n": "%08d", "pad": "' % n + b"x" * 35 + b'"}\n'
    whole = b"".join(line(n) for n in range(16383)) + b'{"n": "99999999", "pad": "' + b"x" * 35 + b'"}\r\n'
    assert whole[(1 << 20) - 1:(1 << 20) + 1] == b"\r\n"
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(whole + b'{"n": 3')
    (code, out, err), _ = calibrate(tmp_path, outcomes)
    assert (code, out, err) == (2, "", refusal(outcomes, 16385, 7, len(whole)))
    with pytest.raises(ValueError) as caught:
        load_records(str(outcomes))
    assert str(caught.value).startswith(f"{outcomes}:16385: ")


def test_a_lone_cr_ending_a_read_before_a_byte_that_is_no_lf_ends_its_line(tmp_path):
    # review iter-985 should-fix 4 (row T153): the 16384th line ends in a lone \r, the last byte of the first 1 MiB
    # read, and the next read starts with the cut line's first byte, so that read takes no line end off for the \r;
    # a count that took one off for every read after a \r, `- split` alone, would name line 16384
    line = lambda n: b'{"n": "%08d", "pad": "' % n + b"x" * 35 + b'"}\n'
    whole = b"".join(line(n) for n in range(16383)) + b'{"n": "99999999", "pad": "' + b"x" * 35 + b'"}\r'
    assert len(whole) == 1 << 20 and whole[-1:] == b"\r"
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(whole + b'{"n": 4')
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert (code, out, err) == (2, "", refusal(outcomes, 16385, 7, 1 << 20))
    assert outcomes.read_bytes() == whole + b'{"n": 4' and not stats.exists()
    assert cli._cut_last_line(outcomes) == (16385, 1 << 20, 7)
    with pytest.raises(ValueError) as caught:
        load_records(str(outcomes))
    assert str(caught.value).startswith(f"{outcomes}:16385: ")


@pytest.mark.skipif(sys.platform == "win32" or not hasattr(os, "geteuid") or os.geteuid() == 0,
                    reason="a file the user may not write")
def test_a_file_that_may_not_be_written_gets_v1_996_s_line_first(tmp_path):
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(b'{"a": 1}\n{"b"')
    outcomes.chmod(0o444)
    try:
        (code, out, err), _ = calibrate(tmp_path, outcomes)
    finally:
        outcomes.chmod(0o644)
    assert (code, out, err) == (2, "", f"error: --outcomes {outcomes} cannot be appended to: it is not writable\n")


# --- the reader and the run again -------------------------------------------------------------------------------

def test_load_records_stops_at_the_line_the_refusal_names(tmp_path):
    data, number, offset = probe_bytes(records(tmp_path, "c/o"))   # from v1.1027 (row CAL10a), as above
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(data)
    (code, out, err), _ = calibrate(tmp_path, outcomes)
    assert (code, err) == (2, refusal(outcomes, number, 100, offset))
    with pytest.raises(ValueError) as caught:
        load_records(str(outcomes))
    assert str(caught.value).startswith(f"{outcomes}:{number}: ")


def test_the_run_again_after_the_cut_appends_after_the_whole_lines(tmp_path):
    rec = records(tmp_path)
    data, number, offset = probe_bytes(records(tmp_path, "c/o"))   # from v1.1027 (row CAL10a), as above
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(data)
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert code == 2 and not stats.exists()
    os.truncate(outcomes, offset)
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert (code, err) == (0, "") and stats.is_file()
    assert outcomes.read_bytes() == data[:offset] + rec
    assert len(load_records(str(outcomes))) == 7 + 8


# --- a FILE with no cut line appends as at v1.1016 ----------------------------------------------------------------

NOT_CUT = {
    "missing": (None, False),
    "empty": (b"", False),
    "line-end": (b'{"task": "x"}\n', False),
    "whole-record": (b'{"task": "x"}', True),
    "carriage-return": (b'{"task": "x"}\r', True),
    "blank-last": (b'{"task": "x"}\n   ', True),
    "json-no-object": (b'{"task": "x"}\n42', True),
    "bom-one-line": (codecs.BOM_UTF8 + b'{"task": "x"}', True),
    "cr-records": (b'{}\r{"task": "x"}', True),   # review iter-975 must-fix 1: two whole lines to the reader
}


@pytest.mark.parametrize("case", list(NOT_CUT))
def test_a_file_with_no_cut_line_appends_as_at_v1_1016(tmp_path, case):
    held, lead = NOT_CUT[case]
    rec = records(tmp_path)
    outcomes = tmp_path / "o.jsonl"
    if held is not None:
        outcomes.write_bytes(held)
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert (code, err) == (0, "") and stats.is_file()
    assert outcomes.read_bytes() == (held or b"") + (os.linesep.encode() if lead else b"") + rec


# --- the code ---------------------------------------------------------------------------------------------------

def test_the_check_comes_right_after_v1_996_s_refusal():
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    [func] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_calibrate"]
    [block] = [n for n in func.body if isinstance(n, ast.If) and ast.unparse(n.test) == "args.outcomes is not None"]
    texts = [ast.unparse(n) for n in block.body]
    [at] = [i for i, x in enumerate(texts) if x == "refusal = _append_refusal(outcomes_path)"]
    assert texts[at + 1].startswith("if refusal is not None:\n    raise _BadInput(")
    assert texts[at + 2] == "cut = _cut_last_line(outcomes_path)"
    assert texts[at + 3].startswith("if cut is not None:\n")
    assert "raise _BadInput(" in texts[at + 3]
    assert callable(getattr(cli, "_cut_last_line", None))


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1017 cut last line (row CAL10, SCOUT iter 970; 10 v1.602, v1.1015 limits): to v1.1016 a FILE whose last line has no line end and is no JSON, as a run ended inside its append by SIGKILL or a power loss leaves it (v1.1016 earlier words), got v1.602's line end and then the run's records, exit 0 with no word of it, so the cut line sat between whole records and `promote --outcomes FILE` stopped at it with exit 2 on every later run (`error: FILE:N: invalid JSON: ...`) until a person found and removed that line inside FILE. From v1.1017 the run, right after v1.996's check, reads FILE's last byte and, when it is no `\\n` and no `\\r`, FILE's last line: the bytes after its last line end, `\\n`, `\\r\\n` or `\\r` as `load_records` reads them in text mode (review iter-975 must-fix 1), or the whole file when it holds none, a UTF-8 byte order mark at the start of line 1 read past as `load_records` reads one. When that line is not blank and `json.loads` of it, decoded as UTF-8 with `surrogateescape`, raises `ValueError`, or `RecursionError` for a line nested past the decoder's depth, which `load_records` cannot read either (row JSON3; review iter-975 must-fix 2), the run ends exit 2 with nothing on stdout, FILE and the stats file as they were and no lock file left, and one line on stderr: `error: --outcomes FILE ends in a cut line: line N, B bytes with no line end, is no JSON, as an append stopped inside a record leaves it, and records appended after it would leave it inside the file, where promote stops: cut the file to its first K bytes, its whole lines, and run again`, N the line's number (the line ends before it, plus one, so `load_records` names the same line), B its bytes and K the bytes before it. A last line with no line end that is JSON, or blank, still gets v1.602's line end first and then the records, as at v1.1016, and a FILE that is missing, empty or ends in `\\n` or `\\r` is read no further than that byte.",
    "  - v1.1017 the run again: once FILE is cut to its first K bytes, the same command merges RESULTS and appends its records after FILE's whole lines, all of which `promote` reads. After a run ended inside its append from v1.1015 on the stats file is as it was, so the run again merges, and FILE then holds the records the stopped run wrote whole and the run again's, which `promote` reads once (v1.1015 a record twice). A cut line that a run ended after its save left, as at v1.1014, is refused the same way, and once FILE is cut the run again meets v1.990's line, the stopped run's unwritten records lost as v1.1015 says. `promote --outcomes FILE` and `load_records` are unchanged: on a FILE the run refused they stop at the cut line, by the number the refusal names, since it is still FILE's last line.",
    "  - v1.1017 limits: the check reads FILE once, before the append, so a line another process cuts after the read is left to the next run; a write another process has in progress at the read whose bytes so far are no JSON is refused as a cut line, which leaves that record whole where v1.1016 would have put v1.602's line end inside it, while one paused after a whole JSON value and before its line end is not, and one that ends between the read of the last byte and the read of the line is read as it is then (review iter-975 should-fix 1). A last line that is JSON but no object, `42` say, which `load_records` refuses too, is not refused here, nor is a line before the last. The run does not cut FILE itself: a cut line may be another writer's or a person's, and only a person, or a job that knows its FILE has no other writer, knows it is a stopped append's (row CAL10a). FILE is read past its last byte only when that byte is no `\\n` and no `\\r`, in reads of 1 MiB, to count its line ends, a `\\r\\n` split between two reads counted once. The refusal's `run again` is the same command; when the stats file holds RESULTS already, the v1.1014 case above, that run is refused by v1.990's line once FILE is cut (row CAL10b).",
    "  - v1.1017 earlier words and unchanged: v1.1015 limits' `the run again writes v1.602's line end first and then every record, so FILE holds the cut line between whole records, at which promote --outcomes FILE stops with exit 2` holds to v1.1016; from v1.1017 the run again is refused with FILE as it was. Unchanged: every byte, line and exit code of a run on a FILE that is missing or empty, ends in `\\n` or `\\r`, or whose last line has no line end and is JSON or blank, so every README transcript and evidence file; every run without `--outcomes`; every check before v1.1017's and its order; `model_routing.__all__`.",
    "  - v1.1017 code and tests: `_cmd_calibrate` (model_routing/cli.py) calls `_cut_last_line(outcomes_path)` right after v1.996's refusal and, on a tuple `(N, K, B)`, raises the line above; `_cut_last_line` returns that tuple or None. Tests (tests/test_calibrate_cut_line_v1_1017.py): the SCOUT iter 970 probe's case, whole records and then the first 100 bytes of the next with no line end, refused with the bytes of FILE and of a stats file there or none, and the folder's names, as they were; a FILE that is one cut line (K 0), a cut line after `\\r\\n` lines or after `\\r` lines, a cut line that is not UTF-8, one nested 2,000 deep, a FILE over 1 MiB, one whose first 1 MiB ends in `\\n` and whose cut line is longer than 1 MiB, and one with a `\\r\\n` split between two reads, each with its N, B and K and `load_records` naming line N; a FILE that may not be written, refused by v1.996's line first; `load_records` on a refused FILE stopping at line N, and the run again after the cut appending after the whole lines, `load_records` then reading every line; a FILE ending in `\\n`, in a whole record with no line end, after `\\r` lines too, in `\\r`, in a blank line with no line end or in `42`, and a FILE of one line with a byte order mark and no line end, each appended byte for byte as at v1.1016; the code's statements; and the spec, CHANGELOG and Status lines.",
]
LINE = "- v1.1017 (2026-12-17): spec, code and tests (10, row CAL10). `calibrate --outcomes FILE` refuses, exit 2 with nothing written, a FILE whose last line has no line end and is no JSON, as a run ended inside its append leaves it, naming the line and the bytes to cut FILE to, where v1.1016 appended after it and left the cut line inside FILE, at which every later `promote` stopped. A FILE ending in a line end, or in a whole record, appends as before, and every README transcript and evidence file is unchanged."
CLAUSE = "v1.1017, spec, code and tests: `calibrate --outcomes FILE` refuses a FILE whose last line has no line end and is no JSON, a record an append stopped inside, naming the line and the bytes to cut FILE to (row CAL10)"


def test_the_spec_items_follow_v1_1016_s_and_precede_promote():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1016 tests (tests/test_calibrate_own_bytes_v1_1016.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1018 (row CAL9c) its items follow v1.1017's, before v1.603's promote bullet
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1018 FILE synced (row CAL9c, review iter-973 should-fix 4; ")
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1017_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_line_ends_the_file_and_the_status_line_leads_with_v1_1017 until v1.1018 (row
    # CAL9c), whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1017_and_its_clause_comes_second_in_the_status_line until v1.1021 (row OUT3),
    # whose clause pushed v1.1016's off, so v1.1017's was the line's last, and
    # test_the_changelog_holds_v1_1017_and_its_clause_ends_the_status_line until v1.1022 (row OUT4), whose
    # clause pushed v1.1017's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-188] == LINE and len(LINE.encode("utf-8")) <= 600 and LINE.isascii()
    assert changelog[-187].startswith("- v1.1018 (2026-12-17): ")
    assert not any(d in LINE for d in NO_DASH)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1017, " not in status and "(row CAL10)" not in status  # from v1.1022 (row OUT4)
    assert "; v1.1016, " not in status and "(row CAL9b)" not in status  # from v1.1021 (row OUT3)
    assert status.count("; v1.") == 4 and status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert "; v1.1012, " not in status and "(row CAL7d)" not in status
    assert "; v1.1013, " not in status and "(row CAL7e)" not in status  # from v1.1018 (row CAL9c)
