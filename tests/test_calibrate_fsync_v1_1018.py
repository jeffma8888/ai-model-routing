"""DESIGN 10 v1.1018 (row CAL9c, review iter-973 should-fix 4): `calibrate --outcomes FILE` `fsync`s FILE's
descriptor after its last write and before it saves the stats file, and an error or a stop in that sync cuts FILE
back as one in the append does.

To v1.1017 FILE's descriptor was never synced while the stats file's new file was, so the system could write the new
stats file out first and a power loss after the save could leave it recording the results file's digest with FILE
lacking the records. Every case runs in-process with `os.write`, `os.fsync` or `Stats.save` patched to record a call
or to raise, so it pins no value by a digest (4.3 v1.715); tests/test_calibrate_append_first_bytes_v1_1015.py still
pins the bytes of a run not ended. Committed ahead of the code (v1.1018 red commit).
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
BEFORE = b'{"task": "x"}\n'
HELD = [None, b"", BEFORE, b'{"task": "x"}']
HELD_IDS = ["no-file", "empty", "line-end", "no-line-end"]


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def results_rows(path):
    path.write_text("".join(json.dumps({"task": "t", "model": "a/m", "item": f"q{n}", "correct": n % 4 != 0}) + "\n"
                            for n in range(8)), encoding="utf-8")
    return path


def calibrate(folder, outcomes):
    results, stats = results_rows(folder / "r.jsonl"), folder / "s.json"
    return run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)]), stats


def records(tmp_path):
    """The bytes a run appends to a missing FILE, in a folder of its own, with nothing patched."""
    folder = tmp_path / "whole"
    folder.mkdir()
    (code, out, err), _ = calibrate(folder, folder / "o.jsonl")
    assert (code, err) == (0, ""), err
    return (folder / "o.jsonl").read_bytes()


def held_file(outcomes, held):
    if held is not None:
        outcomes.write_bytes(held)


def as_before(outcomes, held):
    return outcomes.read_bytes() == held if held is not None else not os.path.lexists(outcomes)


def node(fd):
    """A descriptor's file by its device and inode, or None for a descriptor ``os.fstat`` cannot read."""
    try:
        st = os.fstat(fd)
    except OSError:
        return None
    return (st.st_dev, st.st_ino)


def named(path):
    st = os.stat(path)
    return (st.st_dev, st.st_ino)


def recorder(monkeypatch):
    """``os.write``, ``os.fsync`` and ``Stats.save`` record each call, a descriptor by its file, then do the call."""
    events = []
    real_write, real_fsync, real_save = os.write, os.fsync, Stats.save

    def write(fd, data):
        events.append(("write", node(fd)))
        return real_write(fd, data)

    def fsync(fd):
        events.append(("fsync", node(fd)))
        return real_fsync(fd)

    def save(self, path):
        events.append(("save", None))
        return real_save(self, path)
    monkeypatch.setattr(os, "write", write)
    monkeypatch.setattr(os, "fsync", fsync)
    monkeypatch.setattr(Stats, "save", save)
    return events


# --- the sync's place -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("held", HELD, ids=HELD_IDS)
def test_file_is_synced_after_its_last_write_and_before_the_save(tmp_path, monkeypatch, held):
    rec, outcomes = records(tmp_path), tmp_path / "o.jsonl"
    held_file(outcomes, held)
    events = recorder(monkeypatch)
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert (code, err) == (0, ""), err
    f, s = named(outcomes), named(stats)
    assert f != s
    seen = [e for e in events if e[0] == "save" or e[1] in (f, s)]
    at = seen.index(("save", None))
    writes = seen[:at - 1]
    assert writes and set(writes) == {("write", f)}   # FILE's records, v1.602's line end among them
    assert seen[at - 1] == ("fsync", f)   # v1.1017: no sync of FILE, so the stats file's write came next
    after = seen[at + 1:]
    assert after[-1] == ("fsync", s) and after[:-1] and set(after[:-1]) == {("write", s)}
    assert [e for e in events if e[0] == "fsync"] == [("fsync", f), ("fsync", s)]
    lead = os.linesep.encode("ascii") if held and not held.endswith(b"\n") else b""
    assert outcomes.read_bytes() == (held or b"") + lead + rec   # as at v1.1017


def test_file_is_synced_once_after_the_last_of_many_short_writes(tmp_path, monkeypatch):
    # review iter-978 should-fix 1: with one write the run cannot tell a sync after the loop from one inside it
    rec, outcomes = records(tmp_path), tmp_path / "o.jsonl"
    outcomes.write_bytes(BEFORE)
    events = recorder(monkeypatch)
    recorded, f = os.write, named(outcomes)

    def short(fd, data):   # FILE's bytes 7 at a time; every other write whole
        return recorded(fd, bytes(data)[:7] if node(fd) == f else data)
    monkeypatch.setattr(os, "write", short)
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert (code, err) == (0, ""), err
    seen = [e for e in events if e[0] == "save" or e[1] == f]
    at = seen.index(("save", None))
    assert seen[at - 1] == ("fsync", f) and set(seen[:at - 1]) == {("write", f)} and seen[at + 1:] == []
    assert len(seen[:at - 1]) == -(-len(rec) // 7) > 1   # every byte written, 7 at a time, before the one sync
    assert outcomes.read_bytes() == BEFORE + rec


def test_a_run_without_outcomes_syncs_only_the_stats_file_s_new_file(tmp_path, monkeypatch):
    events = recorder(monkeypatch)
    results, stats = results_rows(tmp_path / "r.jsonl"), tmp_path / "s.json"
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(stats)])
    assert (code, err) == (0, ""), err
    assert [e for e in events if e[0] == "fsync"] == [("fsync", named(stats))]


# --- an error or a stop in the sync -----------------------------------------------------------------------------

def failing_sync(monkeypatch, outcomes, error):
    """``os.fsync`` of FILE's descriptor raises ``error``; every other sync, the stats file's, is done."""
    real, calls = os.fsync, []

    def fsync(fd):
        if os.path.exists(outcomes) and node(fd) == named(outcomes):
            calls.append(fd)
            raise error
        return real(fd)
    monkeypatch.setattr(os, "fsync", fsync)
    return calls


@pytest.mark.parametrize("held", HELD, ids=HELD_IDS)
def test_an_error_of_file_s_sync_cuts_file_back_and_prints_nothing(tmp_path, monkeypatch, held):
    outcomes = tmp_path / "o.jsonl"
    held_file(outcomes, held)
    calls = failing_sync(monkeypatch, outcomes, OSError(5, "Input/output error"))
    result, stats = calibrate(tmp_path, outcomes)
    # from v1.1021 (row OUT3) the line names FILE; to v1.1020 `error: [Errno 5] Input/output error`
    assert result == (2, "", f"error: [Errno 5] Input/output error: '{outcomes}'\n") and len(calls) == 1
    assert as_before(outcomes, held) and not stats.exists()   # v1.1017: exit 0, FILE and the stats file written
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(["r.jsonl"] + (["o.jsonl"] if held is not None else []))


@pytest.mark.parametrize("held", HELD, ids=HELD_IDS)
def test_a_stop_inside_file_s_sync_cuts_file_back(tmp_path, monkeypatch, held):
    outcomes = tmp_path / "o.jsonl"
    held_file(outcomes, held)
    calls = failing_sync(monkeypatch, outcomes, KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        calibrate(tmp_path, outcomes)
    assert len(calls) == 1 and as_before(outcomes, held) and not (tmp_path / "s.json").exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(["r.jsonl"] + (["o.jsonl"] if held is not None else []))


# --- the code ---------------------------------------------------------------------------------------------------

def test_the_append_ends_with_the_sync_inside_the_try_that_cuts_back():
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    [append] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_append_outcomes"]
    named = append.body[-1]   # from v1.1021 (row OUT3) the descriptor's calls sit in one try that names FILE
    assert isinstance(named, ast.Try) and ast.unparse(named.body[-1]) == "os.fsync(fd)"
    assert isinstance(named.body[-2], ast.While) and ast.unparse(named.body[-2].test) == "view"
    assert [ast.unparse(n) for n in append.body].count("fd = _held_fd(appended)") == 1
    assert Path(cli.__file__).read_text(encoding="utf-8").count("os.fsync(") == 1
    [calibrate_fn] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_calibrate"]
    tries = [n for n in ast.walk(calibrate_fn) if isinstance(n, ast.Try)
             and [ast.unparse(x) for x in n.body] == ["_append_outcomes(outcomes_path, records, appended)"]]
    assert len(tries) == 1 and len(tries[0].handlers) == 1
    [handler] = tries[0].handlers
    assert ast.unparse(handler.type) == "BaseException"
    assert [ast.unparse(x) for x in handler.body] == ["_cut_outcomes(outcomes_path, appended)", "raise"]


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1018 FILE synced (row CAL9c, review iter-973 should-fix 4; 10 v1.1015, v1.1016 limits): to v1.1017 the run wrote FILE's records by `os.write` and then saved the stats file, whose new file 4.3 v1.1000's save `fsync`s before its replace, while FILE's descriptor was never `fsync`ed, so v1.1015's append first ordered the two writes in the run but not on the disk: the system could write the new stats file's bytes out before FILE's, and a power loss in that gap, after the save, could leave the stats file recording RESULTS's digest and FILE without the records, every run again refused by v1.990's line, the loss v1.1015 set out to end. From v1.1018 the append, once `os.write` has written every byte, v1.602's line end among them, calls `os.fsync` on FILE's descriptor, before the save starts, so FILE's records are on the disk, as far as `os.fsync` puts them there (v1.1018 limits), before any byte of the new stats file is written; a FILE the run made is synced the same way.",
    "  - v1.1018 an error of the sync: an `OSError` of that `os.fsync`, `EIO` say, is an `Exception` of the append, and a stop inside it a stop inside the append, so each cuts FILE back as v1.1016 cut back says, by the run's bytes while no other process has added one, or removes FILE when the run made it; the stats file is not saved, and the run ends exit 2 with the error line and nothing on stdout, or raises the stop, so it writes nothing, but in v1.1016 limits' cases, where the cut leaves FILE holding the records (review iter-978 nit 1). A volume whose `os.fsync` refuses every descriptor, as some network or user-space file systems may, so refuses every run with `--outcomes` FILE there, where v1.1017 appended, as 4.3 v1.1000's save already refuses a stats file there.",
    "  - v1.1018 limits: FILE's folder is not `fsync`ed, as 4.3 v1.1000 limits says of the stats file's, so the sync orders FILE's bytes before the stats file's, not FILE's name before the stats file's new name: after a power loss a FILE the run made may be missing, its bytes synced, beside a stats file that records RESULTS's digest, since neither name is promised. `os.fsync` is the call the stats file's save makes, and on macOS it moves the bytes to the drive without asking the drive to write them from its own cache, which may write them later and out of order (`fcntl` with `F_FULLFSYNC` asks that, and neither write uses it), so there the order holds against a crash of the system but not against a power loss that the drive's cache does not survive. A run ended inside its append, before the sync, by SIGKILL or a power loss, still leaves the records written so far (v1.1016 earlier words), a cut last line that v1.1017's check names on the run again. The sync waits for the disk once per run, while the run holds the stats file's lock when it holds one (v1.1001; review iter-978 nit 2).",
    "  - v1.1018 earlier words and unchanged: v1.1016 limits' last sentence, that FILE is not synced (row CAL9c), holds to v1.1017; from v1.1018 FILE's bytes are and its folder is not. Unchanged: every byte, line and exit code of a run whose sync succeeds, FILE's and the stats file's bytes among them, so every README transcript and evidence file; every run without `--outcomes`, which syncs only the stats file's new file, as at v1.1017; every check before the append and its order; v1.1016's cut back and its limits; `model_routing.__all__`.",
    "  - v1.1018 code and tests: `_append_outcomes` (model_routing/cli.py) ends with `os.fsync(fd)` after its write loop, so inside `_cmd_calibrate`'s `try` whose `except BaseException` calls `_cut_outcomes` (v1.1016 code). Tests (tests/test_calibrate_fsync_v1_1018.py): `os.write`, `os.fsync` and `Stats.save` patched to record their calls, each descriptor by its device and inode, FILE's one sync after its last write and before the save starts and the stats file's own sync inside the save, for a FILE missing, empty, ending in a line end and ending in a whole record with no line end, FILE then holding its bytes before, v1.602's line end when due and the records, as at v1.1017; FILE's records written 7 bytes at a time, every write before the one sync (review iter-978 should-fix 1); a run without `--outcomes` syncing only the stats file's new file; FILE's sync patched to raise `EIO`, exit 2 with `error: [Errno 5] Input/output error` and nothing on stdout, and to raise `KeyboardInterrupt`, the stop raised, each with FILE's bytes as they were, no FILE when the run made it and no stats file; the code's statements; and the spec, CHANGELOG and Status lines.",
]
LINE = "- v1.1018 (2026-12-17): spec, code and tests (10, row CAL9c, review iter-973 should-fix 4). `calibrate --outcomes FILE` `fsync`s FILE's descriptor after its last write and before it saves the stats file, so FILE's records are on the disk before the new stats file's bytes are written, where v1.1017 left that order to the system. An `OSError` or a stop in the sync cuts FILE back as one in the append does, so the run writes nothing; FILE's folder is not synced, and every README transcript and evidence file is unchanged."
CLAUSE = "v1.1018, spec, code and tests: `calibrate --outcomes FILE` `fsync`s FILE's descriptor after its append and before it saves the stats file, and an error of the sync cuts FILE back (row CAL9c)"


def test_the_spec_items_follow_v1_1017_s_and_precede_promote():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1017 code and tests: `_cmd_calibrate` (model_routing/cli.py) ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1019 (row CAL9d) its items follow v1.1018's, before v1.603's promote bullet
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1019 the close (row CAL9d, review iter-974 nit 1; ")
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000
    [limits] = [x for x in lines if x.startswith("  - v1.1016 limits: ")]
    assert limits.endswith(" FILE is not `fsync`ed (row CAL9c).")   # the earlier words v1.1018's fourth item names
    assert ITEMS[3].startswith("  - v1.1018 earlier words and unchanged: v1.1016 limits' last sentence, that FILE is "
                               "not synced (row CAL9c), holds to v1.1017; ")


def test_the_changelog_holds_v1_1018_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_line_ends_the_file_and_the_status_line_leads_with_v1_1018 until v1.1019 (row
    # CAL9d), whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1018_and_its_clause_comes_second_in_the_status_line until v1.1022 (row OUT4),
    # whose clause pushed v1.1017's off, so v1.1018's is the line's last, and
    # test_the_changelog_holds_v1_1018_and_its_clause_ends_the_status_line until v1.1023 (row OUT4b), whose clause
    # pushed v1.1018's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-187] == LINE and len(LINE.encode("utf-8")) <= 600 and LINE.isascii()
    assert changelog[-186].startswith("- v1.1019 (2026-12-17): ")
    assert changelog[-188].startswith("- v1.1017 (2026-12-17): ")
    assert not any(d in LINE for d in NO_DASH)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1018, " not in status and "(row CAL9c)" not in status  # from v1.1023 (row OUT4b)
    assert "; v1.1017, " not in status and "(row CAL10)" not in status  # from v1.1022 (row OUT4)
    assert status.count("; v1.") == 4 and status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert "; v1.1013, " not in status and "(row CAL7e)" not in status
    assert "; v1.1014, " not in status and "(row CAL8b)" not in status  # from v1.1019 (row CAL9d)
