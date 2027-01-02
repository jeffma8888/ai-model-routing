"""DESIGN 10 v1.1027 (row CAL10a): `calibrate --outcomes FILE` cuts a cut last line whose bytes start one of the
records the run appends, as a run of the same RESULTS stopped inside its append leaves it, inside its append, with
one `warning:` line once the stats file is saved; any other cut line keeps v1.1017's refusal, and an error or a stop
after the cut puts the line back. Every case runs in-process and pins no value by a digest (4.3 v1.715): FILE's bytes
are pinned against the bytes a run appends to a missing FILE, and the stdout and stats file against the same command
on FILE cut by hand. Committed ahead of the code (v1.1027 red commit).
"""

import ast
import codecs
import contextlib
import errno
import io
import json
import os
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main
from model_routing.monitor import load_records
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


def rows(model="a/m"):
    return "".join(json.dumps({"task": "t", "model": model, "item": f"q{n}", "correct": n % 4 != 0}) + "\n"
                   for n in range(8))


def calibrate(folder, outcomes, model="a/m"):
    results, stats = folder / "r.jsonl", folder / "s.json"
    results.write_text(rows(model), encoding="utf-8")
    return run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)])


def records(tmp_path, model="a/m"):
    """The bytes a run appends to a missing FILE, in a folder of its own: eight records, each with its line end."""
    folder = tmp_path / ("whole-" + model.replace("/", "-"))
    folder.mkdir()
    code, out, err = calibrate(folder, folder / "o.jsonl", model)
    assert (code, err) == (0, ""), err
    return (folder / "o.jsonl").read_bytes()


def snapshot(folder):
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir()) if p.is_file()}


def other_stats(folder):
    """A stats file that holds another results file, as a run into it of model `b/n` leaves it."""
    (folder / "b.jsonl").write_text(rows("b/n"), encoding="utf-8")
    code, out, err = run(["calibrate", "--results", str(folder / "b.jsonl"), "--stats", str(folder / "s.json")])
    assert (code, err) == (0, ""), err


def warning(outcomes, results, number, count, offset):
    return (f"warning: --outcomes {outcomes} ended in a cut line: line {number}, {count} bytes with no line end, the "
            f"first {count} bytes of a record this run appends, as an append of {results} stopped inside a record "
            f"leaves them, so the run cut the file to its first {offset} bytes, its whole lines, and appended its "
            "records after them\n")


def refusal(outcomes, number, count, offset):
    return (f"error: --outcomes {outcomes} ends in a cut line: line {number}, {count} bytes with no line end, is no "
            f"JSON, as an append stopped inside a record leaves it, and records appended after it would leave it "
            f"inside the file, where promote stops: cut the file to its first {offset} bytes, its whole lines, and "
            f"run again\n")


def changed(outcomes, number, count, offset):
    return (f"error: --outcomes {outcomes} changed after the run read its cut line, line {number} of {count} bytes "
            f"after its first {offset} bytes, so the run cut nothing and wrote nothing: run again\n")


def stopped(rec, cut):
    """FILE as a run of the same RESULTS stopped inside its append leaves it: ``(bytes, N, K, B)``."""
    lines = rec.splitlines(keepends=True)
    assert len(lines) == 8 and all(len(x) > 101 for x in lines)
    if cut == "first-record":   # the first record cut to 50 bytes: FILE is one cut line, K 0
        return lines[0][:50], 1, 0, 50
    whole = b"".join(lines[:-1])
    last = lines[-1].rstrip(b"\r\n")
    count = {"probe": 100, "one-byte": 1, "all-but-one": len(last) - 1}[cut]
    return whole + last[:count], 8, len(whole), count


# --- a stopped append of the same RESULTS is cut ------------------------------------------------------------------

CUTS = ["probe", "one-byte", "all-but-one", "first-record"]


@pytest.mark.parametrize("stats_held", ["none", "other"])
@pytest.mark.parametrize("cut", CUTS)
def test_a_stopped_append_is_cut_and_the_records_appended(tmp_path, cut, stats_held):
    rec = records(tmp_path)
    data, number, offset, count = stopped(rec, cut)
    runs = {}
    for name in ("run", "by-hand"):
        folder = tmp_path / name
        folder.mkdir()
        if stats_held == "other":
            other_stats(folder)
        outcomes = folder / "o.jsonl"
        outcomes.write_bytes(data if name == "run" else data[:offset])
        runs[name] = folder, calibrate(folder, outcomes)
    folder, (code, out, err) = runs["run"]
    hand, (hand_code, hand_out, hand_err) = runs["by-hand"]
    outcomes = folder / "o.jsonl"
    assert (code, err) == (0, warning(outcomes, folder / "r.jsonl", number, count, offset))
    assert (hand_code, hand_err) == (0, "")
    assert out.replace(str(folder), "FOLDER") == hand_out.replace(str(hand), "FOLDER")
    assert outcomes.read_bytes() == data[:offset] + rec == (hand / "o.jsonl").read_bytes()
    assert (folder / "s.json").read_bytes() == (hand / "s.json").read_bytes()
    assert sorted(p.name for p in folder.iterdir()) == sorted(p.name for p in hand.iterdir())
    assert len(load_records(str(outcomes))) == (number - 1) + 8


# --- any other cut line is still refused --------------------------------------------------------------------------

def refused_bytes(tmp_path, case):
    rec = records(tmp_path)
    lines = rec.splitlines(keepends=True)
    whole, last = b"".join(lines[:-1]), lines[-1].rstrip(b"\r\n")
    if case == "other-model":   # the probe of model c/o's records, whose eighth line starts none of the run's
        other = records(tmp_path, "c/o").splitlines(keepends=True)
        return b"".join(other[:-1]) + other[-1][:100], 8, len(b"".join(other[:-1])), 100
    if case == "last-byte-changed":   # the probe with its hundredth byte, a digit or letter of the digest, changed
        return whole + last[:99] + b"#", 8, len(whole), 100
    if case == "bom":   # a byte order mark and then the start of the first record: line 1, K 0, B 53
        return codecs.BOM_UTF8 + lines[0][:50], 1, 0, 53
    assert case == "longer"   # the whole eighth record and one byte more, which is no JSON and starts no record
    return whole + last + b"x", 8, len(whole), len(last) + 1


@pytest.mark.parametrize("case", ["other-model", "last-byte-changed", "bom", "longer"])
def test_a_cut_line_that_starts_no_record_of_the_run_is_refused(tmp_path, case):
    data, number, offset, count = refused_bytes(tmp_path, case)
    folder = tmp_path / "run"
    folder.mkdir()
    outcomes = folder / "o.jsonl"
    outcomes.write_bytes(data)
    (folder / "r.jsonl").write_text(rows(), encoding="utf-8")
    before = snapshot(folder)
    code, out, err = calibrate(folder, outcomes)
    assert (code, out, err) == (2, "", refusal(outcomes, number, count, offset))
    assert snapshot(folder) == before and not (folder / "s.json").exists()


# --- an error or a stop after the cut puts the line back ----------------------------------------------------------

@pytest.mark.parametrize("fault", ["fsync", "save", "stop"])
def test_an_error_or_a_stop_after_the_cut_puts_the_cut_line_back(tmp_path, monkeypatch, fault):
    rec = records(tmp_path)
    data, number, offset, count = stopped(rec, "probe")
    folder = tmp_path / "run"
    folder.mkdir()
    outcomes = folder / "o.jsonl"
    outcomes.write_bytes(data)
    (folder / "r.jsonl").write_text(rows(), encoding="utf-8")
    before = snapshot(folder)
    inode = outcomes.stat().st_ino
    if fault == "fsync":
        real_fsync = os.fsync

        def fsync(fd):
            if os.fstat(fd).st_ino == inode:
                raise OSError(errno.EIO, os.strerror(errno.EIO))
            return real_fsync(fd)
        monkeypatch.setattr(os, "fsync", fsync)
    elif fault == "save":
        def save(self, path):
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
        monkeypatch.setattr(Stats, "save", save)
    else:   # the first write of the records writes 30 bytes, the second raises
        real_write, calls = os.write, []

        def write(fd, view):
            if os.fstat(fd).st_ino != inode:
                return real_write(fd, view)
            calls.append(len(view))
            if len(calls) == 1:
                return real_write(fd, bytes(view[:30]))
            if len(calls) == 2:
                raise KeyboardInterrupt
            return real_write(fd, view)   # the cut back's, which writes the line back
        monkeypatch.setattr(os, "write", write)
    if fault == "stop":
        with pytest.raises(KeyboardInterrupt):
            calibrate(folder, outcomes)
        # the records with no line end first, the rest after the 30 bytes, and the cut back's line written back
        assert calls == [len(rec), len(rec) - 30, count]
    else:
        code, out, err = calibrate(folder, outcomes)
        name = f": {str(outcomes)!r}" if fault == "fsync" else ""
        number_ = errno.EIO if fault == "fsync" else errno.ENOSPC
        assert (code, out, err) == (2, "", f"error: [Errno {number_}] {os.strerror(number_)}{name}\n")
    assert snapshot(folder) == before and outcomes.read_bytes() == data
    assert not (folder / "s.json").exists() and not list(folder.glob("*.lock"))


# --- another process's write between the check and the append -------------------------------------------------------

@pytest.mark.parametrize("change", ["grown", "removed"])
def test_a_file_changed_after_the_check_is_not_cut(tmp_path, monkeypatch, change):
    data, number, offset, count = stopped(records(tmp_path), "probe")
    folder = tmp_path / "run"
    folder.mkdir()
    outcomes = folder / "o.jsonl"
    outcomes.write_bytes(data)
    real = cli._append_outcomes

    def append(path, recs, appended):
        if change == "grown":
            with open(path, "ab") as handle:
                handle.write(b"x")
        else:
            os.remove(path)
        return real(path, recs, appended)
    monkeypatch.setattr(cli, "_append_outcomes", append)
    code, out, err = calibrate(folder, outcomes)
    assert (code, out, err) == (2, "", changed(outcomes, number, count, offset))
    assert not (folder / "s.json").exists()
    if change == "grown":
        assert outcomes.read_bytes() == data + b"x"
    else:
        assert not outcomes.exists()


# --- the helper ---------------------------------------------------------------------------------------------------

def test_the_helper_gives_the_cut_line_or_none(tmp_path, monkeypatch):
    data, number, offset, count = stopped(records(tmp_path), "probe")
    folder = tmp_path / "run"
    folder.mkdir()
    outcomes, results = folder / "o.jsonl", folder / "r.jsonl"
    outcomes.write_bytes(data)
    results.write_text(rows(), encoding="utf-8")
    parsed = [json.loads(x) for x in rows().splitlines()]
    assert cli._stopped_append(outcomes, offset, count, results, parsed) == data[offset:]
    other = [json.loads(x) for x in rows("c/o").splitlines()]
    assert cli._stopped_append(outcomes, offset, count, results, other) is None
    assert cli._stopped_append(outcomes, offset, count - 1, results, parsed) is None   # FILE is not K + B bytes
    assert cli._stopped_append(outcomes, offset, count, folder / "missing.jsonl", parsed) is None
    itemless = [dict(r) for r in parsed]
    del itemless[7]["item"]
    assert cli._stopped_append(outcomes, offset, count, results, itemless) is None

    def stop(*a, **k):
        raise KeyboardInterrupt
    monkeypatch.setattr(cli, "item_outcomes", stop)
    with pytest.raises(KeyboardInterrupt):
        cli._stopped_append(outcomes, offset, count, results, parsed)


# --- the code -----------------------------------------------------------------------------------------------------

def test_the_cut_line_block_asks_the_proof_and_the_append_cuts_on_its_descriptor():
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    [block] = [n for n in ast.walk(funcs["_cmd_calibrate"]) if isinstance(n, ast.If)
               and ast.unparse(n.test) == "cut is not None"]
    calls = [ast.unparse(n) for n in ast.walk(block) if isinstance(n, ast.Call)
             and ast.unparse(n.func) == "_stopped_append"]
    assert calls == ["_stopped_append(outcomes_path, offset, count, Path(args.results), rows)"]
    assert [ast.unparse(h.type) for h in ast.walk(funcs["_stopped_append"])
            if isinstance(h, ast.ExceptHandler)] == ["Exception"]
    append = ast.unparse(funcs["_append_outcomes"])
    assert "appended['trimmed'].extend(map(os.ftruncate, (fd,), (offset,)))" in append
    assert "appended.get('trim')" in append and "appended.get('trimmed')" in ast.unparse(funcs["_cut_outcomes"])


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

ITEMS = [
    "  - v1.1027 a stopped append cut (row CAL10a; 10 v1.1015, v1.1016, v1.1017, v1.1024): to v1.1026 every FILE whose last line has no line end and is no JSON got v1.1017's refusal, exit 2, so after a run ended inside its append by SIGKILL or a power loss a person had to cut FILE before `calibrate` and `promote` worked again, although from v1.1015 such a run leaves the stats file as it was and the same command writes every record of RESULTS again. From v1.1027, when v1.1024's helper gives None (no stats file, one that records no digest of RESULTS, or one the run cannot read) and the cut line's B bytes are the first B bytes of `json.dumps` of one of the records this run appends, as UTF-8 (`item_outcomes` of RESULTS's rows with RESULTS's sha256, as v1.602 appends them), the run does not refuse: it goes on to its later checks and, in its append, cuts FILE to its first K bytes and writes its records after them with no line end first. Once the stats file is saved it writes one line on stderr, before its tables: `warning: --outcomes FILE ended in a cut line: line N, B bytes with no line end, the first B bytes of a record this run appends, as an append of RESULTS stopped inside a record leaves them, so the run cut the file to its first K bytes, its whole lines, and appended its records after them`, FILE and RESULTS as given and N, B and K v1.1017's. Its exit code, stdout and stats file are those of the same command on FILE cut to K bytes by hand, and FILE holds its first K bytes and then the records.",
    "  - v1.1027 the proof: the line is v1.1017's last line, found by v1.1017's line ends, and is compared byte for byte, a byte order mark included, so a line 1 that starts with one never passes, since `json.dumps` writes ASCII; a whole record is JSON, so a line that passes is shorter than the record it starts. The run reads the line again right after v1.1017's check, B bytes from K, and a FILE whose size is then no longer K + B gives no proof. Any `Exception` of reading FILE or RESULTS or of `item_outcomes`, a row with no `item` among them (v1.1026), gives no proof and keeps v1.1017's refusal and words; a `KeyboardInterrupt` or `_Stopped` is raised. A stats file that records RESULTS's digest keeps v1.1024's and v1.1025's merged words and is not asked for a proof, since no run of the same command appends; a line that starts no record of the run keeps v1.1017's line. The B bytes are the start of one of the run's own lines, so the cut drops no byte the run does not write again.",
    "  - v1.1027 the cut in the append: the cut is made on the append's descriptor (v1.1016), once it is open and its `os.fstat` taken, by `os.ftruncate` to K, kept inside the one C call that makes it as v1.1016 keeps each write, and only when the run did not make FILE and the size at the open is K + B. Otherwise another process has written, cut or removed FILE since the check, and the run ends exit 2 with `error: --outcomes FILE changed after the run read its cut line, line N of B bytes after its first K bytes, so the run cut nothing and wrote nothing: run again`, FILE as v1.1021 names it, nothing on stdout, a FILE the run made removed (v1.1016 cut back) and the stats file as it was. The later checks (v1.990's, v1.999's, v1.1006's) still come before the append, so a run one of them refuses leaves FILE as it was, its cut line in it, with that check's line.",
    "  - v1.1027 the cut back: v1.1016's cut back, on an `Exception` or a stop of the append or an `Exception` of the save, counts from K once the cut is made: when `os.fstat` gives K plus the bytes the run wrote, it truncates FILE to K and writes the B bytes back by `os.write` until all are written, so FILE's bytes are as they were before the run, its cut line included; before the cut it is v1.1016's. Its `OSError` is still not raised, so such an error may leave FILE at its first K bytes, its whole lines, or with part of the line written back. A run that does not end exit 0 writes no warning line.",
    '  - v1.1027 limits: the run cannot tell a stopped append from another process\'s append in progress whose bytes so far pass; the cut then puts that writer\'s later bytes after the run\'s records, a line at which `promote` stops, so a FILE with two writers at once, which v1.1016 limits leaves to its writers, is not covered here either. Bytes another process appends between the open\'s `os.fstat` and the cut are cut with the line, as v1.1016 limits says of its check and cut, and the open compares FILE\'s size, not its bytes, so a FILE rewritten to the same size is cut. A short line such as `{"task": "` starts every record of every run and passes; its bytes are written again whole either way. A second stop inside the cut back may leave part of the line written back, a cut line the next run reads again. The run reads RESULTS twice more when FILE ends in a cut line, once for v1.1024\'s helper and once for the proof. FILE\'s folder is not synced (v1.1018 limits).',
    "  - v1.1027 earlier words and unchanged: v1.1017 limits' `The run does not cut FILE itself: a cut line may be another writer's or a person's, and only a person, or a job that knows its FILE has no other writer, knows it is a stopped append's (row CAL10a)` holds to v1.1026; from v1.1027 the run cuts a cut line whose bytes start one of its own records, and a person cuts any other. v1.1017 the run again's `once FILE is cut to its first K bytes, the same command merges RESULTS` holds for a cut made by hand; from v1.1027 the run makes that cut itself when the line starts one of its records. Unchanged: v1.1017's line and v1.1024's and v1.1025's words in every case without a proof; every byte, line and exit code of a run on a FILE with no cut line, so every README transcript and evidence file; `promote`, `load_records`, every check before v1.1017's and its order, and `model_routing.__all__`.",
    "  - v1.1027 code and tests: `_stopped_append(path, offset, count, results, rows)` (model_routing/cli.py) returns the cut line's bytes when the proof holds, else None, and None on any `Exception`; `_cmd_calibrate`'s `if cut is not None:` block asks it when `_merged_already` gives None, raises v1.1017's line on None and else keeps `(N, K, line)` as `trim`, which `appended` holds with a `trimmed` list; `_append_outcomes` writes no line end before the records then, checks the size and cuts, recording the cut in `trimmed` inside one C call; `_cut_outcomes` counts from K and writes the line back once the cut is made; `_cmd_calibrate` writes the warning after the save. Tests (tests/test_calibrate_stopped_append_v1_1027.py): a cut line of the run's eighth record cut to 100 bytes, to 1 byte and to all but its last byte, and a FILE that is the first record cut to 50 bytes (K 0), each with no stats file and with one that holds another results file, exiting 0 with the warning line, FILE its first K bytes and then the bytes a run appends to a missing FILE, and the stdout and stats file of the same command on FILE cut by hand; a cut line of another model's records, of the run's record with its last byte changed, after a byte order mark, and a whole record followed by one byte, each refused by v1.1017's line with the folder as it was; the sync patched to raise `EIO`, the save patched to raise `ENOSPC`, and a `KeyboardInterrupt` raised by the second write after a first that wrote part, each leaving FILE's bytes as they were, its cut line included, and no stats file; a FILE grown by one byte or removed between the check and the append, refused by the changed line, the grown FILE as it was and the removed one missing; the helper's results, a `KeyboardInterrupt` of its `item_outcomes` raised; the code's calls; and these items, the CHANGELOG line and the Status clause. tests/test_calibrate_cut_line_v1_1017.py's probe, reader and run-again tests and tests/test_calibrate_cut_line_merged_v1_1024.py's other-cases and no-JSON tests take their cut line from another model's records, so it starts no record of the run and is still refused; tests/test_calibrate_own_bytes_v1_1016.py reads `appended`'s two new keys and tests/test_design_hash_as_stored_v1_972.py reads `item_outcomes`'s third caller.",
]
LINE = '- v1.1027 (2026-12-18): spec, code and tests (10, row CAL10a). `calibrate --outcomes FILE` cuts a cut last line whose bytes start one of the records the run appends, as a run of the same RESULTS stopped inside its append leaves it, inside its append, and writes one `warning:` line once the stats file is saved, where v1.1026 refused it, exit 2, until a person cut the file; an error or a stop after the cut puts the line back. Every other cut line is still refused, and every README transcript and evidence file is unchanged.'
CLAUSE = 'v1.1027, spec, code and tests: `calibrate --outcomes FILE` cuts a cut last line whose bytes start one of the records it appends, as a stopped append of RESULTS leaves it, with one warning line, where v1.1026 refused it (row CAL10a)'


def test_the_items_follow_v1_1026_s():
    # named test_the_items_follow_v1_1026_s_and_precede_promote until v1.1029 (row CAL10e), whose items follow them
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines)
            if x.startswith("  - v1.1026 tests: tests/test_calibrate_cut_line_words_v1_1025.py gains a helper test")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1029 a stop inside the save (row CAL10e, ")  # from v1.1029
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1027_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1027_and_the_status_line_leads_with_it until v1.1028 (row ARGS2),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1027_and_its_clause_comes_second_in_the_status_line until v1.1032 (row DOC114),
    # whose clause pushed v1.1027's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-174] == LINE
    assert changelog[-175].startswith("- v1.1026 (2026-12-18): ")
    assert changelog[-173].startswith("- v1.1028 (2026-12-18): ")  # from v1.1028 (row ARGS2)
    assert sum(x.startswith("- v1.1027 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1022, " not in status and "(row OUT4)" not in status  # v1.1027's clause pushed v1.1022's off
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029 (row CAL10e)
    assert "; v1.1023, " not in status and "(row OUT4b)" not in status  # from v1.1028 (row ARGS2)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
