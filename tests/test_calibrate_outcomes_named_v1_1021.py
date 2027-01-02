"""DESIGN 10 v1.1021 (row OUT3, SCOUT iter 980, review iter-978 nit 3): an `OSError` of a call on
`calibrate --outcomes FILE`'s descriptor, the `os.fstat` at the open, an `os.write` or the `os.fsync`, is raised
again naming FILE, so its error line ends `: 'FILE'`, as the stats file's save names its path.

To v1.1020 such an error, which Python raises with no file name, ended the run exit 2 with `error: [Errno 28] No
space left on device` or `error: [Errno 5] Input/output error`, naming no file. Every case runs in-process with
`os.write`, `os.fsync`, `os.fstat`, `os.open` or `os.replace` patched, so it pins no value by a digest (4.3 v1.715).
Committed ahead of the code (v1.1021 red commit).
"""

import ast
import contextlib
import errno
import io
import json
import os
import sys
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
BEFORE = b'{"task": "x"}\n'
HELD = [None, BEFORE, b'{"task": "x"}']
HELD_IDS = ["no-file", "line-end", "no-line-end"]
EIO = (5, "Input/output error")
ENOSPC = (28, "No space left on device")
REAL_FSTAT = os.fstat
LINKS = pytest.mark.skipif(not hasattr(os, "symlink") or sys.platform == "win32", reason="a symbolic link")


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


def node(fd):
    """A descriptor's file by its device and inode, or None for a descriptor ``os.fstat`` cannot read."""
    try:
        st = REAL_FSTAT(fd)
    except OSError:
        return None
    return (st.st_dev, st.st_ino)


def is_file_s(fd, outcomes):
    """Whether ``fd`` holds the file FILE names now (through a link, its target)."""
    if not os.path.exists(outcomes):
        return False
    st = os.stat(outcomes)
    return node(fd) == (st.st_dev, st.st_ino)


def held_file(path, held):
    if held is not None:
        path.write_bytes(held)


def as_before(path, held):
    return not os.path.lexists(path) if held is None else path.read_bytes() == held


def names(folder):
    return sorted(p.name for p in folder.iterdir())


def failing_write(monkeypatch, outcomes, error):
    """``os.write`` of FILE's descriptor writes 10 bytes, then raises ``error``; every other write is done."""
    real, calls = os.write, []

    def write(fd, data):
        if not is_file_s(fd, outcomes):
            return real(fd, data)
        calls.append(fd)
        if len(calls) == 1:
            return real(fd, bytes(data)[:10])
        raise error
    monkeypatch.setattr(os, "write", write)
    return calls


def failing_sync(monkeypatch, outcomes, error):
    """``os.fsync`` of FILE's descriptor raises ``error``; every other sync, the stats file's, is done."""
    real, calls = os.fsync, []

    def fsync(fd):
        if is_file_s(fd, outcomes):
            calls.append(fd)
            raise error
        return real(fd)
    monkeypatch.setattr(os, "fsync", fsync)
    return calls


def failing_fstat(monkeypatch, outcomes, error):
    """The first ``os.fstat`` of FILE's descriptor, the open's, raises ``error``; every later one is done."""
    calls = []

    def fstat(fd):
        if not calls and is_file_s(fd, outcomes):
            calls.append(fd)
            raise error
        return REAL_FSTAT(fd)
    monkeypatch.setattr(os, "fstat", fstat)
    return calls


def full_replace(monkeypatch):
    """``os.replace``, the save's last call, raises a full volume's ``OSError`` with no file name."""
    calls = []

    def replace(src, dst, *args, **kwargs):
        calls.append(dst)
        raise OSError(*ENOSPC)
    monkeypatch.setattr(os, "replace", replace)
    return calls


# --- a write, the sync and the stat named ------------------------------------------------------------------------

@pytest.mark.parametrize("held", HELD, ids=HELD_IDS)
def test_an_error_of_file_s_write_names_file(tmp_path, monkeypatch, held):
    outcomes = tmp_path / "o.jsonl"
    held_file(outcomes, held)
    calls = failing_write(monkeypatch, outcomes, OSError(*ENOSPC))
    result, stats = calibrate(tmp_path, outcomes)
    # to v1.1020: `error: [Errno 28] No space left on device`, naming no file
    assert result == (2, "", f"error: [Errno 28] No space left on device: '{outcomes}'\n") and len(calls) == 2
    assert as_before(outcomes, held) and not stats.exists()
    assert names(tmp_path) == sorted(["r.jsonl"] + (["o.jsonl"] if held is not None else []))


@pytest.mark.parametrize("held", HELD, ids=HELD_IDS)
def test_an_error_of_file_s_sync_names_file(tmp_path, monkeypatch, held):
    outcomes = tmp_path / "o.jsonl"
    held_file(outcomes, held)
    calls = failing_sync(monkeypatch, outcomes, OSError(*EIO))
    result, stats = calibrate(tmp_path, outcomes)
    # to v1.1020: `error: [Errno 5] Input/output error`, naming no file
    assert result == (2, "", f"error: [Errno 5] Input/output error: '{outcomes}'\n") and len(calls) == 1
    assert as_before(outcomes, held) and not stats.exists()
    assert names(tmp_path) == sorted(["r.jsonl"] + (["o.jsonl"] if held is not None else []))


@pytest.mark.parametrize("held", [None, BEFORE], ids=["no-file", "line-end"])
def test_an_error_of_the_open_s_stat_names_file(tmp_path, monkeypatch, held):
    # the stat comes before the bytes are built, so a FILE with no line end adds no case (review iter-982 nit 3)
    outcomes = tmp_path / "o.jsonl"
    held_file(outcomes, held)
    calls = failing_fstat(monkeypatch, outcomes, OSError(*EIO))
    result, stats = calibrate(tmp_path, outcomes)
    assert result == (2, "", f"error: [Errno 5] Input/output error: '{outcomes}'\n") and len(calls) == 1
    assert as_before(outcomes, held) and not stats.exists()


def test_file_and_stats_are_named_as_a_path_reads_them(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    results_rows(tmp_path / "r.jsonl")
    args = ["calibrate", "--results", "./r.jsonl", "--stats", "./s.json", "--outcomes", "./o.jsonl"]
    failing_sync(monkeypatch, tmp_path / "o.jsonl", OSError(*EIO))
    assert run(args) == (2, "", "error: [Errno 5] Input/output error: 'o.jsonl'\n")
    monkeypatch.undo()
    monkeypatch.chdir(tmp_path)
    full_replace(monkeypatch)
    assert run(args) == (2, "", "error: [Errno 28] No space left on device: 's.json'\n")   # the save, as at v1.1020
    assert names(tmp_path) == ["r.jsonl"]


def test_an_error_with_no_errno_is_raised_as_it_is(tmp_path, monkeypatch):
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(BEFORE)
    failing_sync(monkeypatch, outcomes, OSError("the volume went away"))
    result, stats = calibrate(tmp_path, outcomes)
    assert result == (2, "", "error: the volume went away\n")
    assert outcomes.read_bytes() == BEFORE and not stats.exists()


@pytest.mark.parametrize("raised, kind", [(EIO, OSError), ((errno.EPIPE, "Broken pipe"), BrokenPipeError),
                                          (EIO + ("other.jsonl",), OSError)],
                         ids=["eio", "epipe", "names-another-file"])
def test_the_error_raised_again_names_file_and_holds_the_first(tmp_path, monkeypatch, raised, kind):
    outcomes = tmp_path / "o.jsonl"
    first = OSError(*raised)
    failing_sync(monkeypatch, outcomes, first)
    appended = {"made": [], "opened": [], "at_open": [], "wrote": [], "closed": []}
    try:
        with pytest.raises(OSError) as info:
            cli._append_outcomes(outcomes, [{"task": "t"}], appended)
    finally:
        cli._close_outcomes(appended)
    error = info.value
    assert type(error) is kind and error is not first
    # an error that names a file already is named FILE too (review iter-982 should-fix 2)
    assert (error.errno, error.strerror, error.filename, error.filename2) == (raised[0], raised[1], str(outcomes), None)
    assert error.__cause__ is first and error.__suppress_context__


@LINKS
def test_a_dangling_link_is_named_as_the_link_and_its_made_target_removed(tmp_path, monkeypatch):
    outcomes, target = tmp_path / "o.jsonl", tmp_path / "t.jsonl"
    os.symlink(target.name, outcomes)
    calls = failing_write(monkeypatch, outcomes, OSError(*ENOSPC))
    result, stats = calibrate(tmp_path, outcomes)
    assert result == (2, "", f"error: [Errno 28] No space left on device: '{outcomes}'\n") and len(calls) == 2
    assert os.path.islink(outcomes) and not os.path.lexists(target) and not stats.exists()


# --- the lines v1.1021 leaves ------------------------------------------------------------------------------------

@LINKS
def test_an_error_of_an_open_keeps_the_name_os_open_gives_it(tmp_path, monkeypatch):
    outcomes, target = tmp_path / "o.jsonl", tmp_path / "t.jsonl"
    os.symlink(target.name, outcomes)
    real, made = os.open, os.path.realpath(outcomes)

    def open_(path, flags, *args, **kwargs):
        if os.fspath(path) == made:   # the open of the link's target, which names the target
            raise PermissionError(errno.EACCES, "Permission denied", os.fspath(path))
        return real(path, flags, *args, **kwargs)
    monkeypatch.setattr(os, "open", open_)
    result, stats = calibrate(tmp_path, outcomes)
    assert result == (2, "", f"error: [Errno 13] Permission denied: '{made}'\n")
    assert os.path.islink(outcomes) and not os.path.lexists(target) and not stats.exists()


@pytest.mark.parametrize("held", [None, BEFORE], ids=["no-file", "line-end"])
def test_an_error_of_the_save_still_names_the_stats_file(tmp_path, monkeypatch, held):
    outcomes = tmp_path / "o.jsonl"
    held_file(outcomes, held)
    calls = full_replace(monkeypatch)
    result, stats = calibrate(tmp_path, outcomes)
    assert result == (2, "", f"error: [Errno 28] No space left on device: '{stats}'\n") and len(calls) == 1
    assert as_before(outcomes, held) and not stats.exists()
    assert names(tmp_path) == sorted(["r.jsonl"] + (["o.jsonl"] if held is not None else []))


# --- the code ---------------------------------------------------------------------------------------------------

def test_the_descriptor_s_calls_sit_in_one_try_that_names_file():
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    [append] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_append_outcomes"]
    named = append.body[-1]
    assert isinstance(named, ast.Try) and not named.orelse and not named.finalbody
    assert ast.unparse(append.body[-2]) == "fd = _held_fd(appended)"
    body = [ast.unparse(n) for n in named.body]
    assert body[0] == "appended['at_open'].extend(map(os.fstat, (fd,)))" and body[-1] == "os.fsync(fd)"
    assert isinstance(named.body[-2], ast.While) and "map(os.write, (fd,), (view,))" in body[-2]
    [handler] = named.handlers
    assert ast.unparse(handler.type) == "OSError" and handler.name == "exc"
    assert [ast.unparse(x) for x in handler.body] == [
        "if exc.errno is None:\n    raise", "raise OSError(exc.errno, exc.strerror, os.fspath(path)) from exc"]
    source = ast.unparse(append)
    assert source.count("os.fstat(") + source.count("map(os.fstat") == 1 and source.count("os.fsync(") == 1


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1021 FILE named (row OUT3, SCOUT iter 980, review iter-978 nit 3; 10 v1.1016 append, v1.1018): to v1.1020 an `OSError` of a call on FILE's descriptor, the `os.fstat` at the open, an `os.write` or v1.1018's `os.fsync`, which Python raises with no file name, ended the run exit 2 with `error: [Errno 28] No space left on device` or `error: [Errno 5] Input/output error`, naming no file, while an error of 4.3 v1.1000's save ends `: 'STATS'`, since `_save_whole` raises it again naming the path as given, and an error of FILE's open ends with the path it opens, since `os.open` names it: `: 'FILE'`, or the target's path for a dangling link whose target the run makes. From v1.1015 FILE's append comes right before the save, so a scheduled job's one error line could be either file's, and a person reading `[Errno 28]` alone could not tell which volume was full when FILE and the stats file sit on two. From v1.1021 such an error whose `errno` is set is raised again as `OSError(errno, strerror, FILE)`, the first error its `__cause__`, FILE the path `--outcomes` gave read as a `Path`, as the save names the stats file (`--outcomes ./o.jsonl` names `o.jsonl`), so the line is `error: [Errno 28] No space left on device: 'FILE'`; one whose `errno` is None is raised as it is, as the save raises it. A FILE that is a dangling link, whose target the run made (v1.1016 append), is named as the link, as given, by an error of a call on the descriptor, while an error of the open of its target still names the target (review iter-982 should-fix 1).",
    "  - v1.1021 the rest as v1.1016 and v1.1018 give it: the error raised again is an `Exception` of the append, so the run cuts FILE back as v1.1016 cut back says, by the run's bytes while no other process has added one, or removes FILE when the run made it, saves no stats file and exits 2 with that one line and nothing on stdout, but in v1.1016 limits' cases. The error's class is the one `OSError` gives its `errno` (a plain `OSError` for `ENOSPC` and `EIO`, a subclass such as `BrokenPipeError` for an `errno` that has one), so `main` prints it as an `OSError`, as before. A FILE the run made and the cut back removed is named too, since the line says which file the call failed on.",
    "  - v1.1021 limits: only the calls on the descriptor are named. FILE's reads before the opens, v1.1017's check of its last line and the read of its last byte for v1.602's line end, raise their errors as they come, so an `EIO` of such a read, which Python's buffered reader raises with no file name, still names none, while their opens and `stat` calls name FILE as at v1.1020. An `OSError` that names a file already, which `os.fstat`, `os.write` and `os.fsync` never raise, is named FILE too, as the save names its path for every error of its own calls. On Windows an `os.fstat` error may hold a `winerror`, which the error raised again drops, as the save's does (review iter-982 nit 2). The cut back's own errors and the close's are still swallowed (v1.1016 limits, v1.1019).",
    "  - v1.1021 earlier words and unchanged: v1.1018 code and tests' `_append_outcomes ... ends with os.fsync(fd) after its write loop` holds to v1.1020; from v1.1021 the function ends with the `try` whose body ends with that call, where tests/test_calibrate_fsync_v1_1018.py and tests/test_calibrate_close_race_v1_1019.py read the write loop, the sync and the bytes. v1.1018 tests' `exit 2 with error: [Errno 5] Input/output error` holds to v1.1020; from v1.1021 tests/test_calibrate_fsync_v1_1018.py and tests/test_calibrate_own_bytes_v1_1016.py pin the line that ends `: 'FILE'`. Unchanged: every byte, line and exit code of a run whose descriptor calls raise nothing, so every README transcript and evidence file; the lines of FILE's opens, of every refusal before the append and of the save; every run without `--outcomes`; v1.1016's cut back, v1.1017's check, v1.1018's sync and v1.1019's close; `model_routing.__all__`.",
    "  - v1.1021 code and tests: `_append_outcomes` (model_routing/cli.py) makes its calls on the descriptor, the `os.fstat` at the open, the write loop and the `os.fsync`, in one `try`, its last statement, whose `except OSError` raises the error again as `OSError(exc.errno, exc.strerror, os.fspath(path))` from it when `exc.errno` is not None and raises it as it is otherwise; each call is still kept inside the one C call that makes it (v1.1016 append). Tests (tests/test_calibrate_outcomes_named_v1_1021.py): `os.write` of FILE's records patched to write part and then raise `ENOSPC`, and `os.fsync` of FILE's descriptor patched to raise `EIO`, for a FILE missing, ending in a line end and ending in a whole record with no line end, exit 2 with the line ending `: 'FILE'`, nothing on stdout, FILE's bytes as they were, no FILE when the run made it and no stats file; FILE and STATS given as `./o.jsonl` and `./s.json`, named `o.jsonl` and `s.json`; the open's `os.fstat` patched to raise `EIO`, named the same way; an `OSError` with no `errno` raised as it is; the error's class, `filename`, `errno`, `strerror` and `__cause__`, one that names another file among them (review iter-982 should-fix 2); a dangling link named as the link, its made target removed; FILE's open patched to raise as `os.open` does and the save's `os.replace` patched to raise `ENOSPC`, their lines as at v1.1020; the code's statements; and the spec, CHANGELOG and Status lines.",
]
LINE = "- v1.1021 (2026-12-18): spec, code and tests (10, row OUT3, SCOUT iter 980, review iter-978 nit 3). An `OSError` of a call on `calibrate --outcomes FILE`'s descriptor, its `os.fstat`, an `os.write` or the `os.fsync`, which Python raises with no file name, is raised again naming FILE, so a full volume's line is `error: [Errno 28] No space left on device: 'FILE'`, as the stats file's save names its path, where v1.1020 named no file. The exit code, the cut back and every README transcript and evidence file are unchanged."
CLAUSE = "v1.1021, spec, code and tests: an `OSError` of a call on `calibrate --outcomes FILE`'s descriptor, a write, the sync or the open's `os.fstat`, names FILE in its error line, as the stats file's save names its path (row OUT3)"


def test_the_spec_items_follow_v1_1019_s_and_precede_promote():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1019 code and tests: `_close_outcomes` (model_routing/cli.py) ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1024 (row CAL10b) its items follow v1.1021's, before v1.603's promote bullet
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1024 the merged case (row CAL10b, review iter-975 should-fix 2; ")
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1021_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_line_ends_the_file_and_the_status_line_leads_with_v1_1021 until v1.1022 (row
    # OUT4), whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1021_and_its_clause_comes_second_in_the_status_line until v1.1025 (row
    # CAL10c), whose clause pushed v1.1020's off, so v1.1021's was the line's last, and
    # test_the_changelog_holds_v1_1021_and_its_clause_ends_the_status_line until v1.1026 (row CAL10d), whose
    # clause pushed v1.1021's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-180] == LINE and len(LINE.encode("utf-8")) <= 600 and LINE.isascii()
    assert changelog[-179].startswith("- v1.1022 (2026-12-18): ")
    assert changelog[-181].startswith("- v1.1020 (2026-12-18): ")
    assert not any(d in LINE for d in NO_DASH)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1021, " not in status and "(row OUT3)" not in status  # from v1.1026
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
    assert "; v1.1020, " not in status and "(row ARGS1)" not in status  # from v1.1025 (row CAL10c)
    assert "; v1.1019, " not in status and "(row CAL9d)" not in status  # from v1.1024 (row CAL10b)
    assert "; v1.1016, " not in status and "(row CAL9b)" not in status
    assert "; v1.1017, " not in status and "(row CAL10)" not in status  # from v1.1022 (row OUT4)
