"""DESIGN 10 v1.1019 (row CAL9d, review iter-974 nits 1 and 2): `calibrate --outcomes FILE` swallows an `OSError`
of FILE's descriptor's close, and tries its two opens of FILE once more when another process removes FILE between
them.

To v1.1018 an error of that close after a save that was done ended the run exit 2 with FILE and the stats file
written, and a FILE removed between the open with `O_EXCL` and the open without it ended the run exit 2 with nothing
written. Every case runs in-process with `os.close`, `os.open`, `os.write` or `Stats.save` patched, so it pins no
value by a digest (4.3 v1.715); tests/test_calibrate_append_first_bytes_v1_1015.py still pins the bytes of a run
not ended. Committed ahead of the code (v1.1019 red commit).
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
from model_routing.monitor import load_records
from model_routing.stats import Stats

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
BEFORE = b'{"task": "x"}\n'
NO_END = b'{"task": "x"}'
OTHER = b'{"task": "other"}\n'
EIO = (5, "Input/output error")
ENOSPC = (28, "No space left on device")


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


def whole(tmp_path, held):
    """stdout, the stats file's bytes and FILE's bytes of a run with nothing patched, in a folder of its own, FILE
    holding ``held`` before it (None: no FILE); the folder's path in stdout read as FOLDER."""
    folder = tmp_path / "whole"
    folder.mkdir()
    outcomes = folder / "o.jsonl"
    if held is not None:
        outcomes.write_bytes(held)
    (code, out, err), stats = calibrate(folder, outcomes)
    assert (code, err) == (0, ""), err
    return out.replace(str(folder), "FOLDER"), stats.read_bytes(), outcomes.read_bytes()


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


def names(folder):
    return sorted(p.name for p in folder.iterdir() if p.name != "whole")


def full_volume(self, path):
    raise OSError(*ENOSPC)


# --- the close ---------------------------------------------------------------------------------------------------

def failing_close(monkeypatch, outcomes, error):
    """``os.close`` of FILE's descriptor closes it and then raises ``error``; every other close is done as it is."""
    real, calls = os.close, []

    def close(fd):
        hit = os.path.exists(outcomes) and node(fd) == named(outcomes)
        real(fd)
        if hit:
            calls.append(fd)
            raise error
    monkeypatch.setattr(os, "close", close)
    return calls


@pytest.mark.parametrize("held", [None, BEFORE], ids=["no-file", "line-end"])
def test_an_error_of_file_s_close_after_a_save_that_is_done_ends_the_run_exit_0(tmp_path, monkeypatch, held):
    out0, stats0, file0 = whole(tmp_path, held)
    outcomes = tmp_path / "o.jsonl"
    if held is not None:
        outcomes.write_bytes(held)
    calls = failing_close(monkeypatch, outcomes, OSError(*EIO))
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert (code, err) == (0, ""), err   # v1.1018: exit 2, `error: [Errno 5] Input/output error`, nothing on stdout
    assert len(calls) == 1 and out.replace(str(tmp_path), "FOLDER") == out0
    assert stats.read_bytes() == stats0 and outcomes.read_bytes() == file0


def test_an_error_of_the_close_in_the_cut_back_of_a_file_the_run_made_still_removes_it(tmp_path, monkeypatch):
    outcomes = tmp_path / "o.jsonl"
    monkeypatch.setattr(Stats, "save", full_volume)
    calls = failing_close(monkeypatch, outcomes, OSError(*EIO))
    result, stats = calibrate(tmp_path, outcomes)
    assert result == (2, "", "error: [Errno 28] No space left on device\n") and len(calls) == 1
    assert not os.path.lexists(outcomes) and not stats.exists()   # v1.1018: FILE kept the records
    assert names(tmp_path) == ["r.jsonl"]


def test_an_error_of_the_close_after_an_existing_file_s_cut_back_leaves_the_save_s_error(tmp_path, monkeypatch):
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(BEFORE)
    monkeypatch.setattr(Stats, "save", full_volume)
    calls = failing_close(monkeypatch, outcomes, OSError(*EIO))
    result, stats = calibrate(tmp_path, outcomes)
    assert result == (2, "", "error: [Errno 28] No space left on device\n") and len(calls) == 1   # v1.1018: Errno 5
    assert outcomes.read_bytes() == BEFORE and not stats.exists()
    assert names(tmp_path) == ["o.jsonl", "r.jsonl"]


def test_an_error_of_the_close_after_a_stop_in_the_append_leaves_the_stop(tmp_path, monkeypatch):
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(BEFORE)
    real_write, f = os.write, named(outcomes)

    def write(fd, data):
        if node(fd) == f:
            raise KeyboardInterrupt
        return real_write(fd, data)
    monkeypatch.setattr(os, "write", write)
    calls = failing_close(monkeypatch, outcomes, OSError(*EIO))
    with pytest.raises(KeyboardInterrupt):   # v1.1018: the close's OSError, exit 2
        calibrate(tmp_path, outcomes)
    assert len(calls) == 1 and outcomes.read_bytes() == BEFORE and not (tmp_path / "s.json").exists()
    assert names(tmp_path) == ["o.jsonl", "r.jsonl"]


# --- FILE removed between the opens ------------------------------------------------------------------------------

def removing_open(monkeypatch, outcomes, before_first=False, again=False, remade=False):
    """``os.open`` of FILE's path, each call's ``O_EXCL`` kept in order: another process removes FILE before the
    run's first open without ``O_EXCL``, or, with ``before_first``, before its first open; with ``again`` it also
    makes FILE once more before the second ``O_EXCL`` open and removes it before the second open without it, and
    with ``remade`` it makes FILE once more before the second ``O_EXCL`` open and leaves it."""
    real, seen, target = os.open, [], os.fspath(outcomes)

    def open_(path, flags, *args, **kwargs):
        if os.fspath(path) == target:
            excl = bool(flags & os.O_EXCL)
            seen.append(excl)
            if before_first and len(seen) == 1:
                os.remove(target)
            elif not excl and len(seen) in ((2, 4) if again else (2,)):
                os.remove(target)
            elif excl and (again or remade) and len(seen) == 3:
                Path(target).write_bytes(OTHER)
        return real(path, flags, *args, **kwargs)
    monkeypatch.setattr(os, "open", open_)
    return seen


@pytest.mark.parametrize("held", [BEFORE, NO_END], ids=["line-end", "no-line-end"])
def test_a_file_removed_between_the_two_opens_is_made_by_the_run(tmp_path, monkeypatch, held):
    out0, stats0, file0 = whole(tmp_path, None)
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(held)
    seen = removing_open(monkeypatch, outcomes)
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert (code, err) == (0, ""), err   # v1.1018: exit 2, `error: [Errno 2] No such file or directory: ...`
    assert seen == [True, False, True]
    assert outcomes.read_bytes() == file0   # the records alone, as a run into a missing FILE writes them
    assert out.replace(str(tmp_path), "FOLDER") == out0 and stats.read_bytes() == stats0
    assert len(load_records(outcomes)) == file0.count(b"\n") > 0


def test_a_file_removed_before_the_first_open_gets_no_line_end_first(tmp_path, monkeypatch):
    out0, stats0, file0 = whole(tmp_path, None)
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(NO_END)   # read before the opens: its last byte is no line end
    seen = removing_open(monkeypatch, outcomes, before_first=True)
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert (code, err) == (0, ""), err
    assert seen == [True]
    assert outcomes.read_bytes() == file0   # v1.1018: v1.602's line end first, a blank line
    assert out.replace(str(tmp_path), "FOLDER") == out0 and stats.read_bytes() == stats0


def test_a_file_removed_again_in_the_second_pass_ends_the_run_with_the_open_s_error(tmp_path, monkeypatch):
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(BEFORE)
    seen = removing_open(monkeypatch, outcomes, again=True)
    result, stats = calibrate(tmp_path, outcomes)
    assert result == (2, "", f"error: [Errno 2] No such file or directory: '{outcomes}'\n")
    assert seen == [True, False, True, False]   # v1.1018: [True, False], the first pass's error
    assert not os.path.lexists(outcomes) and not stats.exists() and names(tmp_path) == ["r.jsonl"]


def test_a_file_made_again_before_the_second_pass_is_appended_to(tmp_path, monkeypatch):
    # review iter-979 nit 2: the second pass's O_EXCL open finds the other process's FILE, so the run opens it
    out0, stats0, file0 = whole(tmp_path, None)
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(BEFORE)
    seen = removing_open(monkeypatch, outcomes, remade=True)
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert (code, err) == (0, ""), err
    assert seen == [True, False, True, False]
    assert outcomes.read_bytes() == OTHER + file0   # that file's line, then the records, no line end between
    assert out.replace(str(tmp_path), "FOLDER") == out0 and stats.read_bytes() == stats0


# --- the code ---------------------------------------------------------------------------------------------------

def test_the_close_swallows_its_error_and_the_opens_run_in_two_passes():
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    tries = [n for n in ast.walk(fns["_close_outcomes"]) if isinstance(n, ast.Try)]
    assert len(tries) == 1 and [ast.unparse(x) for x in tries[0].body] == ["os.close(fd)"]
    [handler] = tries[0].handlers
    assert ast.unparse(handler.type) == "OSError" and [ast.unparse(x) for x in handler.body] == ["pass"]
    assert ast.unparse(fns["_close_outcomes"]).count("os.close(") == 1
    append = fns["_append_outcomes"]
    [loop] = [n for n in append.body if isinstance(n, ast.For)]
    assert ast.unparse(loop.iter) == "(False, True)"
    source = ast.unparse(loop)
    assert source.count("os.O_EXCL") == 2 and source.count("continue") == 1 and source.count("break") == 1
    at = append.body.index(loop)
    assert ast.unparse(append.body[at + 1]) == "fd = _held_fd(appended)"
    after = append.body[at + 1:]
    # from v1.1021 (row OUT3) in its try; where `data = ` sits is free, the pin is the left-out line end (review
    # iter-982 nit 4)
    after += [x for n in after if isinstance(n, ast.Try) for x in n.body]
    data = [ast.unparse(n) for n in after if ast.unparse(n).startswith("data = ")]
    assert len(data) == 1 and "appended['made']" in data[0]   # the line end left out on a made descriptor


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1019 the close (row CAL9d, review iter-974 nit 1; 10 v1.1016 code, v1.1018): to v1.1018 `_close_outcomes` called `os.close` on FILE's descriptor with no guard, in the cut back before a made FILE's removal and in the `finally` of `_cmd_calibrate`'s `try`, after the save. An `OSError` of that close, `EIO` say, which a network file system may report at a close, so ended a run whose save was done exit 2 with its error line and nothing on stdout, the stats file saved with RESULTS's digest and FILE holding the records, synced by v1.1018, so the run again was refused by v1.990's line: no record lost, but an exit code and an empty stdout that said the run had written nothing. In the cut back the close's error, swallowed there with the cut's own, skipped a made FILE's removal, so FILE kept the records of a run whose stats file was not saved; and in the `finally`, during an error or a stop, it replaced the error or the stop the run met. From v1.1019 `_close_outcomes` swallows an `OSError` of `os.close`: a run whose save is done exits 0 with its stdout, the cut back goes on to the removal, and the error or the stop the run met is the one raised. The descriptor is marked closed before the call, as at v1.1016, so it is never closed twice.",
    "  - v1.1019 FILE removed between the opens (row CAL9d, review iter-974 nit 2; 10 v1.1016 append): to v1.1018, when the open with `O_EXCL` found FILE and another process removed FILE before the open without `O_EXCL`, that open's `FileNotFoundError`, for a FILE that is no link, ended the run exit 2 with `error: [Errno 2] No such file or directory: 'FILE'` and nothing written, where v1.1015's text-mode open for append made FILE. From v1.1019 the run then tries the two opens once more, `O_EXCL` first, so a FILE removed in that instant is made by the run, as a FILE missing at the first open is, and the run goes on as v1.1016 append says. On a descriptor the run made, which `O_EXCL` made empty, it writes no v1.602 line end before the records, the line end it adds after a last line with no line end, read before the opens from a FILE since removed, so a FILE the run made holds the records alone, as one missing at that read does; to v1.1018 a FILE removed between that read and the first open got that line end first, a blank line `load_records` skips.",
    "  - v1.1019 limits: the two opens are tried twice, not until one holds, so a FILE another process removes again between the second try's two opens ends the run as at v1.1018, exit 2 with that open's error and nothing written. A FILE removed while the run reads its last byte, before the opens, still ends the run exit 2 with that read's `FileNotFoundError`, and v1.1017's check of its last line, before that, reads FILE as v1.1017 says. A dangling link whose target another process makes between the open without `O_EXCL` and the open of the target still ends the run exit 2 with `FileExistsError`, as at v1.1016. The close's `OSError` is not printed: it comes after v1.1018's `os.fsync` returned, so FILE's bytes are on the disk as far as that call puts them there, or in a cut back, whose own errors are swallowed too (v1.1016 limits). POSIX leaves a descriptor's state after an error of `close` unspecified; Linux and macOS free it, and on a system that keeps it open the run holds it until the process exits.",
    "  - v1.1019 earlier words and unchanged: v1.1016 code's words that `_close_outcomes` closes the descriptor once hold, and from v1.1019 it also swallows the close's `OSError`. v1.1016 append's open `with O_WRONLY | O_APPEND` when FILE exists holds to v1.1018 for a FILE removed before that open; from v1.1019 the run then tries both opens again. Unchanged: every byte, line and exit code of a run whose close raises nothing and whose FILE no other process removes during the opens, so every README transcript and evidence file; every run without `--outcomes`; v1.1016's cut back and its limits, v1.1017's check and v1.1018's sync; `model_routing.__all__`.",
    "  - v1.1019 code and tests: `_close_outcomes` (model_routing/cli.py) calls `os.close` in a `try` whose `except OSError` passes; `_append_outcomes` makes its two opens in a `for` of two passes, whose open without `O_EXCL`, finding no file and no link, ends the first pass by `continue` and raises in the second, and builds its bytes once a descriptor is open, with no v1.602 line end on one in `appended`'s `made` list. Tests (tests/test_calibrate_close_race_v1_1019.py): `os.close` patched to close FILE's descriptor and then raise `EIO`, after a save that is done, for a FILE missing and one ending in a line end, the run exiting 0 with the stdout, the stats file's bytes and FILE's bytes of a run not patched; that close in the cut back of a FILE the run made, after a save patched to raise a full volume's `OSError`, the save's error line and no FILE; that close in the `finally` on an existing FILE, after that save and after an append patched to raise `KeyboardInterrupt`, the save's error line or the stop raised and FILE as it was; `os.open` patched to remove FILE before the open without `O_EXCL`, for a FILE ending in a line end and one ending in a whole record with no line end, and to remove it before the first open, the run exiting 0 and FILE holding the records alone; FILE removed again in the second pass, exit 2 with the open's error line, nothing on stdout, no FILE and no stats file, and made again by another process before the second pass, the run appending its records after that file's line (review iter-979 nit 2); the code's statements; and the spec, CHANGELOG and Status lines.",
]
LINE = "- v1.1019 (2026-12-17): spec, code and tests (10, row CAL9d, review iter-974 nits 1 and 2). `calibrate --outcomes FILE` swallows an `OSError` of FILE's descriptor's close, which comes after the sync, so a run whose save is done exits 0 where v1.1018 exited 2, and tries its two opens of FILE once more when another process removes FILE between them, so it makes FILE, holding the records alone, where v1.1018 exited 2. Every README transcript and evidence file is unchanged."
CLAUSE = "v1.1019, spec, code and tests: `calibrate --outcomes FILE` swallows an error of FILE's descriptor's close, and makes FILE when another process removes it between the run's two opens (row CAL9d)"


def test_the_spec_items_follow_v1_1018_s_and_precede_promote():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1018 code and tests: `_append_outcomes` (model_routing/cli.py) ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1021 (row OUT3) its items follow v1.1019's, before v1.603's promote bullet
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1021 FILE named (row OUT3, SCOUT iter 980, ")
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1019_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_line_ends_the_file_and_the_status_line_leads_with_v1_1019 until v1.1020 (row
    # ARGS1), whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1019_and_its_clause_comes_second_in_the_status_line until v1.1023 (row OUT4b),
    # whose clause pushed v1.1018's off, so v1.1019's was the line's last, and
    # test_the_changelog_holds_v1_1019_and_its_clause_ends_the_status_line until v1.1024 (row CAL10b), whose
    # clause pushed v1.1019's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-182] == LINE and len(LINE.encode("utf-8")) <= 600 and LINE.isascii()
    assert changelog[-181].startswith("- v1.1020 (2026-12-18): ")
    assert changelog[-183].startswith("- v1.1018 (2026-12-17): ")
    assert not any(d in LINE for d in NO_DASH)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1019, " not in status and "(row CAL9d)" not in status  # from v1.1024
    assert "; v1.1018, " not in status and "(row CAL9c)" not in status  # from v1.1023 (row OUT4b)
    assert status.count("; v1.") == 4 and status.endswith("(row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029 (row CAL10e)
    assert "; v1.1023, " not in status and "(row OUT4b)" not in status  # from v1.1028 (row ARGS2)
    assert "; v1.1022, " not in status and "(row OUT4)" not in status  # from v1.1027 (row CAL10a)
    assert "; v1.1021, " not in status and "(row OUT3)" not in status  # from v1.1026 (row CAL10d)
    assert "; v1.1020, " not in status and "(row ARGS1)" not in status  # from v1.1025 (row CAL10c)
    assert "; v1.1014, " not in status and "(row CAL8b)" not in status
    assert "; v1.1015, " not in status and "(row CAL9)" not in status  # from v1.1020 (row ARGS1)
    assert "; v1.1016, " not in status and "(row CAL9b)" not in status  # from v1.1021 (row OUT3)
    assert "; v1.1017, " not in status and "(row CAL10)" not in status  # from v1.1022 (row OUT4)
