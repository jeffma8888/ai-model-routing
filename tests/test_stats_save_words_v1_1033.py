"""DESIGN 4.3 v1.1033 (row DOC113, review iter-957 should-fix 1 and 3, nit 1): v1.1004's record and unchanged items
restated in place, with no code change.

To v1.1032 v1.1004 unchanged said of two instants that on Windows the new file is then left too, but v1.1000's check
of an existing file runs before the `try`, before the new file is made, so a stop there leaves only the stats file's
descriptor; it listed no second stop inside the save's own removal, which leaves the new file; and v1.1004 record said
a signal handler never runs inside a C call, which holds for the calls it names alone. These tests pin each case on
the code as it stands, so they pass at v1.1032's code too; the spec tests fail there.
"""

import errno
import inspect
import os
import re
import signal
from pathlib import Path

import pytest

import model_routing.cli as cli
import model_routing.stats as stats_module
from model_routing.stats import Stats

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
POSIX = pytest.mark.skipif(os.name != "posix", reason="POSIX signals")
TEMP = re.compile(r"\.stats-[0-9a-f]{16}-[0-9a-f]{16}\.tmp")  # v1.1031's form (row STATS2)
CODE = stats_module._save_whole.__code__
SOURCE, FIRST = inspect.getsourcelines(stats_module._save_whole)


def line_of(text):
    [n] = [FIRST + i for i, x in enumerate(SOURCE) if x.strip() == text]
    return n


class Cut(BaseException):
    """A stop such as a signal handler raises: no ``except Exception`` catches it."""


def rich():
    s = Stats()
    s.add("t", "v/a", 9, 10, input_tokens=1200, output_tokens=300, token_trials=10)
    s.add("t", "v/b", 4, 5)
    return s


def old_file(folder):
    """A stats file of one row in ``folder`` and its bytes."""
    path = folder / "stats.json"
    small = Stats()
    small.add("t", "v/a", 1, 2)
    small.save(path)
    return path, path.read_bytes()


def temps(folder):
    return sorted(name for name in os.listdir(folder) if TEMP.fullmatch(name))


def is_open(fd):
    try:
        os.fstat(fd)
    except OSError as exc:
        assert exc.errno == errno.EBADF, exc
        return False
    return True


def traced(stop, fn):
    """``fn()`` with ``stop(frame)`` called at each line event of ``_save_whole``; a trace that raises is unset by
    Python, so ``stop`` raises at most once, and the trace is put back after."""
    import sys

    def local(frame, event, arg):
        if event == "line":
            stop(frame)
        return local

    def calls(frame, event, arg):
        return local if event == "call" and frame.f_code is CODE else None
    before = sys.gettrace()
    sys.settrace(calls)
    try:
        fn()
    finally:
        sys.settrace(before)


def first_stop(monkeypatch, raise_first):
    """The save's ``os.fsync`` raises the first stop, once the new file is made and written, as a full disk would."""
    def fsync(fd):
        raise_first()
        raise AssertionError("raise_first raised nothing")
    monkeypatch.setattr(os, "fsync", fsync)


@pytest.mark.parametrize("where", ["os.unlink(new)", "os.close(made[0])"])
def test_a_second_stop_inside_the_removal_leaves_the_new_file(tmp_path, monkeypatch, where):
    path, before = old_file(tmp_path)
    line, held = line_of(where), []

    def stop(frame):
        if frame.f_lineno == line and not held:
            held.append(list(frame.f_locals["made"]))
            raise Cut("second")

    def first():
        raise Cut("first")
    with monkeypatch.context() as m:
        first_stop(m, first)
        with pytest.raises(Cut) as info:
            traced(stop, lambda: rich().save(path))
    assert info.value.args == ("second",) and info.value.__context__.args == ("first",)
    [[fd]] = held
    [left] = temps(tmp_path)
    try:
        assert sorted(os.listdir(tmp_path)) == sorted(["stats.json", left]) and path.read_bytes() == before
        if where == "os.close(made[0])":   # before the except's close: the descriptor is left open too
            assert os.fstat(fd).st_ino == os.stat(tmp_path / left).st_ino
        else:
            assert not is_open(fd)
    finally:
        if where == "os.close(made[0])":
            os.close(fd)
        os.unlink(tmp_path / left)


@POSIX
@pytest.mark.parametrize("by_sigterm", [False, True], ids=["after a stop that is no _Stopped", "after a SIGTERM"])
def test_a_sigterm_inside_the_removal_under_on_sigterm(tmp_path, monkeypatch, by_sigterm):
    path, before = old_file(tmp_path)
    unlink, handlers = line_of("os.unlink(new)"), []

    def stop(frame):
        if frame.f_lineno == unlink and not handlers:
            handlers.append(signal.getsignal(signal.SIGTERM))
            signal.raise_signal(signal.SIGTERM)

    def first():
        if by_sigterm:
            signal.raise_signal(signal.SIGTERM)   # _on_sigterm sets SIG_IGN and raises _Stopped
        raise Cut("first")
    assert cli._TermHeld.holding is False
    previous = signal.signal(signal.SIGTERM, cli._on_sigterm)
    try:
        with monkeypatch.context() as m:
            first_stop(m, first)
            with pytest.raises(BaseException) as info:
                traced(stop, lambda: rich().save(path))
    finally:
        signal.signal(signal.SIGTERM, previous)
    assert type(info.value) is cli._Stopped and path.read_bytes() == before
    if by_sigterm:   # the second SIGTERM finds SIG_IGN, so the removal runs to its end
        assert handlers == [signal.SIG_IGN] and os.listdir(tmp_path) == ["stats.json"]
    else:   # the first SIGTERM raises _Stopped inside the removal, before its os.unlink
        assert handlers == [cli._on_sigterm] and type(info.value.__context__) is Cut
        [left] = temps(tmp_path)
        os.unlink(tmp_path / left)


def test_a_stop_as_the_check_of_an_existing_file_calls_os_close_leaves_its_descriptor_and_no_file(tmp_path,
                                                                                              monkeypatch):
    path, before = old_file(tmp_path)
    inode, real, caught = os.stat(path).st_ino, os.close, []

    def close(fd):
        if not caught and os.fstat(fd).st_ino == inode:
            caught.append(fd)
            raise Cut("as the check calls os.close")
        real(fd)
    with monkeypatch.context() as m:
        m.setattr(os, "close", close)
        with pytest.raises(Cut):
            rich().save(path)
    [fd] = caught
    try:
        assert os.fstat(fd).st_ino == inode   # the stats file's own descriptor, left open
        assert os.listdir(tmp_path) == ["stats.json"] and path.read_bytes() == before and temps(tmp_path) == []
    finally:
        real(fd)
    source = "".join(SOURCE)
    check = source.index("os.close(os.open(given, os.O_WRONLY))")
    body = source.index("\n    try:\n        target = _link_end(given)\n")
    assert check < body < source.index("made.extend(map(os.open, ")   # before the try and the new file


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

V1_1004_RECORD = (
    "  - v1.1004 record: the save makes the new file by `made.extend(map(os.open, (new,), (flags,), "
    "(0o666,)))`, `made` an empty list and `flags` v1.1000's, so `list.extend`, in C, calls `os.open` and "
    "appends the descriptor it returns before any Python code runs again, and Python runs a signal handler "
    "only between steps of Python code, never inside a C call (`os.open` runs one only when its system call "
    "is interrupted, `EINTR`, before it makes the file). So from the instant the file is made `made` holds "
    "its descriptor, and an exception before that instant, raised before `os.open` is called or by `os.open` "
    "itself, a name the folder already holds among them (`FileExistsError`, by `O_EXCL`), leaves `made` "
    "empty. It replaces the target the same way, by `moved.extend(map(os.replace, (new,), (target,)))`, so "
    "`moved` holds `None` from the instant the replace is done. The removal closes `made`'s descriptor when "
    "the save has not yet handed it to `os.close` (v1.1000) and removes the new file when `made` holds a "
    "descriptor and `moved` is empty, so a stop after the replace removes nothing, where v1.1003's called "
    "`os.unlink` on a name that no longer named the save's file.")
V1_1004_UNCHANGED = (
    "  - v1.1004 unchanged: every save that is not stopped, so the saved bytes, the new file's name, folder "
    "and mode, every error v1.1000 raised and every v1.1000 test; a removal that fails still leaves the new "
    "file (should-fix 3), and a process ended by a signal that Python does not turn into an exception, "
    "SIGKILL, or SIGTERM with its default action, still leaves it, as v1.1000's limits say. A stop in the "
    "instant after the save hands the descriptor to `os.close` and before the close is done, or between the "
    "`os.open` and the `os.close` of v1.1000's check of an existing file, leaves that descriptor open until "
    "the process ends, with no file left on POSIX; on Windows, where an open file cannot be removed, the new "
    "file is then left too. `Stats.load`, `.merge`, every result, every README transcript and "
    "`model_routing.__all__`.")
RESTATED = [   # (v1.1004's words, v1.1033's), each in the item it names
    ("never inside a C call (`os.open` runs one only when its system call is interrupted, `EINTR`, before it "
     "makes the file).",
     "never inside these C calls (`os.open` runs one only when its system call is interrupted, `EINTR`, before "
     "it makes the file, while another C call may run one, as `time.sleep` does while it waits; v1.1033)."),
    ("a removal that fails still leaves the new file (should-fix 3), and a process ended by a signal that "
     "Python does not turn into an exception",
     "a removal that fails still leaves the new file (should-fix 3), as does a second stop raised inside the "
     "removal before its `os.unlink` is done, a second `KeyboardInterrupt` say, or, while `_on_sigterm` is "
     "SIGTERM's handler under `calibrate`, a SIGTERM that comes while the `except` handles an exception that "
     "is no `_Stopped`, since only a SIGTERM after a first finds `signal.SIG_IGN` set, the descriptor left "
     "open too when the stop comes before the `except`'s `os.close` (v1.1033), and a process ended by a signal "
     "that Python does not turn into an exception"),
    ("A stop in the instant after the save hands the descriptor to `os.close` and before the close is done, or "
     "between the `os.open` and the `os.close` of v1.1000's check of an existing file, leaves that descriptor "
     "open until the process ends, with no file left on POSIX; on Windows, where an open file cannot be "
     "removed, the new file is then left too.",
     "A stop in the instant after the save hands the descriptor to `os.close` and before the close is done "
     "leaves that descriptor open until the process ends, with no file left on POSIX; on Windows, where an "
     "open file cannot be removed, the new file is then left too. A stop between the `os.open` and the "
     "`os.close` of v1.1000's check of an existing file, which runs before the new file is made, leaves the "
     "stats file's descriptor open until the process ends, with no file left on any system (v1.1033)."),
]
ITEMS = [
    "  - v1.1033 words (row DOC113, review iter-957 should-fix 1 and 3, nit 1; 4.3 v1.1004): to v1.1032 "
    "v1.1004 unchanged joined the instant after the save hands its descriptor to `os.close` and the stop "
    "between the `os.open` and the `os.close` of v1.1000's check of an existing file, and said of both that "
    "on Windows the new file is then left too, which holds for the first alone: that check runs before the "
    "`try`, before the new file is made, so a stop there leaves the stats file's descriptor open and no file "
    "on every system. v1.1004 stop's `an exception at any point of the save, once the new file is made, "
    "removes it` had one exception more than unchanged listed: a second stop raised while the `except` "
    "removes the file, before its `os.unlink` is done, leaves it, a second `KeyboardInterrupt` say, or under "
    "`calibrate` a SIGTERM while the `except` handles an exception that is no `_Stopped`, since `_on_sigterm` "
    "sets `signal.SIG_IGN` only when it gets a SIGTERM, so it ignores the second of two SIGTERMs and not a "
    "first. And v1.1004 record's `never inside a C call` holds for the calls it names, `list.extend`, `map`, "
    "`os.open` past its `EINTR` retry and `os.replace`, not for every C call: `time.sleep` runs a handler "
    "while it waits.",
    "  - v1.1033 restated in place: v1.1004 record's clause, now `never inside these C calls` with "
    "`time.sleep` named in its parenthesis, its mark there; v1.1004 unchanged's clause on a removal that "
    "fails, now with the second stop, and its sentence on the two instants, now one sentence each, the "
    "Windows case the first's, each with its mark. The other words of both items keep their bytes, and "
    "v1.1004 stop's last sentence stands, unchanged naming its exceptions.",
    "  - v1.1033 unchanged: every function, check, message, exit code and output, so `_save_whole`, every "
    "save and every stop v1.1004 states, every README transcript and evidence file; v1.1004's other items and "
    "every v1.1031 item; `model_routing.__all__`.",
    "  - v1.1033 tests (tests/test_stats_save_words_v1_1033.py): a save whose `os.fsync` raises a stop and "
    "that a second stop cuts short at the `except`'s `os.unlink` leaving the new file beside the old file's "
    "bytes, its descriptor closed, and one cut short at the `except`'s `os.close` leaving the descriptor open "
    "too; with `_on_sigterm` as SIGTERM's handler, a SIGTERM at that `os.unlink` after a first stop that is "
    "no `_Stopped` raising `_Stopped` and leaving the new file, and one there after a SIGTERM's `_Stopped` "
    "ignored, the file removed; a stop as v1.1000's check calls `os.close` leaving the stats file's "
    "descriptor open, its bytes kept and no `.stats-*.tmp` file; the restated items, and each with the "
    "v1.1004 words put back equal to v1.1004's; and the spec, CHANGELOG and Status lines. "
    "tests/test_stats_save_stop_v1_1004.py reads the restated items, and "
    "tests/test_stats_leftovers_v1_1031.py and tests/test_calibrate_changed_v1_1006.py find these items "
    "between v1.1031's and v1.1006's.",
]
LINE = (
    "- v1.1033 (2026-12-18): docs and tests (4.3, row DOC113, review iter-957 should-fix 1 and 3). DESIGN 4.3 "
    "v1.1004's items give the Windows leftover to the instant the save hands its descriptor to `os.close` "
    "alone, since the check of an existing file runs before the new file is made, and say that a second stop "
    "inside the save's removal, before its unlink, still leaves the new file, where v1.1004's words, "
    "unchanged to v1.1032, gave both instants the leftover and listed no such stop. No function or output "
    "changes.")
CLAUSE = (
    "v1.1033, docs and tests: DESIGN 4.3 v1.1004's items give the Windows leftover to the descriptor's "
    "hand-over alone and say a second stop inside the save's removal leaves the new file, where v1.1004's "
    "words gave both instants the leftover and listed no second stop (row DOC113)")


def test_design_4_3_restates_v1_1004_record_and_unchanged_in_place():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [record] = [x for x in lines if x.startswith("  - v1.1004 record: ")]
    [unchanged] = [x for x in lines if x.startswith("  - v1.1004 unchanged: ")]
    old, new = record, unchanged
    for (was, now), item in zip(RESTATED, ["record", "unchanged", "unchanged"]):
        assert was.isascii() and now.isascii() and now.count("(v1.1033)") + now.count("; v1.1033)") == 1
        if item == "record":
            assert old.count(now) == 1 and old.count(was) == 0
            old = old.replace(now, was)
        else:
            assert new.count(now) == 1 and new.count(was) == 0
            new = new.replace(now, was)
    assert old == V1_1004_RECORD and new == V1_1004_UNCHANGED   # v1.1004's words put back give v1.1004's lines
    assert unchanged.count("v1.1033") == 2 and record.count("v1.1033") == 1
    for x in (record, unchanged):
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000


def test_design_4_3_holds_v1_1033_after_v1_1031_and_before_v1_1040():
    # named test_design_4_3_holds_v1_1033_after_v1_1031_and_before_v1_1006 until v1.1040 (row STATS1d), whose
    # items come between these and v1.1006's
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("### 4.3 "):text.index("### 4.4 ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1031 code and tests: `_temp_tie(name)` ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1040 words (row STATS1d, ")  # from v1.1040
    for x in ITEMS:
        assert text.count(x) == 1 and x.isascii() and not any(d in x for d in NO_DASH)
        assert len(x.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1033_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1033_and_the_status_line_leads_with_it until v1.1034 (row DOC115),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1033_and_its_clause_comes_second_in_the_status_line until v1.1038 (row CAL6d),
    # whose clause pushed v1.1033's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-172] == LINE
    assert changelog[-173].startswith("- v1.1032 (2026-12-18): ")
    assert changelog[-171].startswith("- v1.1034 (2026-12-18): ")  # from v1.1034 (row DOC115)
    assert sum(x.startswith("- v1.1033 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1033, " not in status and "(row DOC113)" not in status  # from v1.1038 (row CAL6d)
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")  # from v1.1034 (row DOC115)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # v1.1033's clause pushed v1.1028's off
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
