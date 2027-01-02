"""DESIGN 4.3 v1.1004 (row STATS1b, review iter-955 should-fix 3): `Stats.save` removes its new file however the
save is stopped, the instant after `os.open` makes it included.

To v1.1003 `_save_whole` stored what `os.open` returned and then, in its next statement, the new file's name, so an
exception raised between the two, as a signal handler's is, left the `.stats-<16 hex digits>.tmp` file beside the
stats file. From v1.1004 `made.extend(map(os.open, ...))` appends the descriptor in the C call that makes the file,
and the replace is recorded the same way, so the save's removal finds every file it made and no other. A line trace
stops only between lines, so the one-step record is pinned in the source too. The test of a taken name passes at
v1.1003 too; the others fail there. Committed ahead of the code (v1.1004 red commit).

From row STATS1c (review iter-957 should-fix 2) the sweep closes the descriptor a stop leaves open by its number in
the stopped frame's ``made``, and ``descriptors`` leaves out the listing's own: ``os.listdir("/dev/fd")`` lists the
descriptor it opens for the listing, so to then the leaked descriptor took the number the first listing had used,
the difference held only the second listing's own, already closed, and the sweep's ``os.close`` of it failed with
``EBADF`` while the leaked one stayed open for the rest of the test process.
"""

import errno
import inspect
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

import pytest

import model_routing.stats as stats_module
from model_routing.stats import Stats

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
POSIX = pytest.mark.skipif(os.name != "posix", reason="POSIX signals and /dev/fd")
TEMP = re.compile(r"\.stats-[0-9a-f]{16}-[0-9a-f]{16}\.tmp")  # v1.1031's form (row STATS2); v1.1030's had no T
CODE = stats_module._save_whole.__code__
SOURCE, FIRST = inspect.getsourcelines(stats_module._save_whole)
[CLOSE_LINE] = [FIRST + i for i, x in enumerate(SOURCE) if x.strip() == "os.close(fd)"]  # the handed close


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


def listing(folder):
    return sorted(os.listdir(folder))


def has_temp(folder):
    return any(TEMP.fullmatch(name) for name in os.listdir(folder))


def is_open(fd):
    try:
        os.fstat(fd)
    except OSError as exc:
        assert exc.errno == errno.EBADF, exc
        return False
    return True


def descriptors():
    """The process's open descriptors, where the system lists them, the listing's own left out.

    The listing's own descriptor is closed once ``os.listdir`` returns, so a listed number is kept only when
    ``os.fstat`` still finds it open (row STATS1c).
    """
    if not os.path.isdir("/dev/fd"):
        return set()
    return {name for name in os.listdir("/dev/fd") if is_open(int(name))}


def traced(stop, fn):
    """``fn()`` with ``stop(frame)`` called at each line event of ``_save_whole``, the trace put back after."""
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


def at_line(k, folder, seen, held=None):
    """A ``stop`` that raises ``Cut`` at the k-th line event, noting whether the new file then exists and, in
    ``held``, the stopped save's ``made`` and ``handed`` and the line (row STATS1c)."""
    count = [0]

    def stop(frame):
        count[0] += 1
        if count[0] == k + 1:
            seen.append(has_temp(folder))
            if held is not None:
                names = frame.f_locals
                held.append((list(names.get("made", ())), names.get("handed", False), frame.f_lineno))
            raise Cut(k)
    return stop


def test_a_save_stopped_just_after_the_new_file_is_made_leaves_only_the_old_file(tmp_path):
    path, before = old_file(tmp_path)
    inode, lines = os.stat(path).st_ino, []

    def stop(frame):
        if not lines and has_temp(tmp_path):
            lines.append(frame.f_lineno)   # the first line reached once os.open has made the new file
            raise Cut("just after os.open")
    open_before = descriptors()
    with pytest.raises(Cut):
        traced(stop, lambda: rich().save(path))
    assert len(lines) == 1
    assert listing(tmp_path) == ["stats.json"]
    assert path.read_bytes() == before and os.stat(path).st_ino == inode
    assert descriptors() == open_before   # the new file's descriptor closed too


@pytest.mark.parametrize("over_old", [True, False], ids=["over an old file", "into a new path"])
def test_a_save_stopped_at_each_line_leaves_one_whole_stats_file_and_no_other(tmp_path, over_old):
    def setup(folder):
        folder.mkdir()
        return old_file(folder) if over_old else (folder / "stats.json", None)
    dry, _ = setup(tmp_path / "dry")
    count = []
    traced(lambda frame: count.append(frame.f_lineno), lambda: rich().save(dry))
    assert len(count) >= 10 and listing(dry.parent) == ["stats.json"]   # the dry run's save, not stopped
    states, seen, leaky = [], [], []
    for k in range(len(count)):
        path, before = setup(tmp_path / f"k{k}")
        open_before, held = descriptors(), []
        with pytest.raises(Cut):
            traced(at_line(k, path.parent, seen, held), lambda: rich().save(path))
        [(made, handed, line)] = held
        left = descriptors() - open_before
        if left:   # a stop after the save hands its descriptor to os.close and before the close is done
            # row STATS1c: the one left open is the stopped save's own, by its number in the frame's ``made``
            assert (left, handed, line) == ({str(made[0])}, True, CLOSE_LINE), (k, left, made, handed, line)
            leaky.append(k)
            os.close(made[0])
            with pytest.raises(OSError) as closed:
                os.fstat(made[0])
            assert closed.value.errno == errno.EBADF and descriptors() == open_before, k
        names = listing(path.parent)
        if not names:
            assert before is None, k
            states.append("none")
            continue
        assert names == ["stats.json"] and path.read_bytes() == before, (k, names)
        states.append("old")
    # a line event comes before its line runs, so every stop comes before the replace is done
    assert states == ["old" if over_old else "none"] * len(count), states
    assert len(seen) == len(count) and any(seen), seen   # the stops cover the instants the new file exists
    # where /dev/fd lists them, the stop at the handed close leaves its descriptor open (row STATS1c; to then <= 1)
    assert len(leaky) == (1 if os.path.isdir("/dev/fd") else 0), leaky


def test_a_save_whose_new_name_is_taken_raises_and_leaves_that_file(tmp_path, monkeypatch):
    path, before = old_file(tmp_path)
    # from v1.1031 (row STATS2) the name holds T, d5251caf5ff4c912 for stats.json, before os.urandom's digits
    taken = tmp_path / ".stats-d5251caf5ff4c912-0000000000000000.tmp"
    taken.write_bytes(b"another writer's file\n")
    with monkeypatch.context() as m:
        m.setattr(os, "urandom", lambda n: bytes(n))
        with pytest.raises(FileExistsError) as info:
            rich().save(path)
    assert info.value.errno == errno.EEXIST and info.value.filename == str(path)
    assert str(info.value) == f"[Errno {errno.EEXIST}] {os.strerror(errno.EEXIST)}: '{path}'"
    assert taken.read_bytes() == b"another writer's file\n" and path.read_bytes() == before
    assert listing(tmp_path) == [taken.name, "stats.json"]


def test_the_new_file_and_the_replace_are_recorded_by_the_calls_that_make_them():
    source = inspect.getsource(stats_module._save_whole)
    assert source.count("made.extend(map(os.open, (new,), (flags,), (0o666,)))") == 1
    assert source.count("moved.extend(map(os.replace, (new,), (target,)))") == 1
    assert source.count("os.open(") == 1   # v1.1000's check of an existing file, O_WRONLY alone
    assert source.count("os.replace(") == 0 and source.count("made = ") == 0


AT_MADE = """
import os, re, signal, sys
import model_routing.cli as cli
import model_routing.stats as stats
code = stats._save_whole.__code__
temp = re.compile(r"\\.stats-[0-9a-f]{16}-[0-9a-f]{16}\\.tmp")
folder = os.path.dirname(os.path.abspath(sys.argv[-1]))
fired = []
def local(frame, event, arg):
    if event == "line" and not fired and any(temp.fullmatch(x) for x in os.listdir(folder)):
        fired.append(frame.f_lineno)
        signal.raise_signal(signal.SIGTERM)   # just after os.open makes the new file
    return local
def calls(frame, event, arg):
    return local if event == "call" and frame.f_code is code else None
sys.settrace(calls)
sys.exit(cli.main(sys.argv[1:]))
"""


def files(folder):
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir())}


@POSIX
def test_a_calibrate_run_given_sigterm_just_after_the_new_file_is_made_ends_with_no_file_left(tmp_path):
    stats, _ = old_file(tmp_path)
    source = tmp_path / "results.jsonl"
    source.write_text("".join(json.dumps({"task": "t", "model": "vendor/beta", "item": f"i{n}", "correct": n % 4 != 1})
                              + "\n" for n in range(40)), encoding="utf-8")
    before = files(tmp_path)
    done = subprocess.run([sys.executable, "-c", AT_MADE, "calibrate", "--results", str(source), "--stats", str(stats)],
                          cwd=str(ROOT), capture_output=True, timeout=60)
    assert (done.returncode, done.stdout, done.stderr) == (-signal.SIGTERM, b"", b"")
    assert files(tmp_path) == before   # no LOCK and no .stats-*.tmp file


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

# from v1.1033 (row DOC113) the record and unchanged items read as v1.1033 restates them in place, the
# v1.1004 words put back in tests/test_stats_save_words_v1_1033.py
ITEMS = [
    "  - v1.1004 stop (row STATS1b, review iter-955 should-fix 3; 4.3 v1.1000): to v1.1003 the save stored what `os.open` returned and then, in its next statement, the new file's name, so an exception raised in the instant after `os.open` had made the new file and before the name was stored, as a signal handler's is when Python runs it there (a `KeyboardInterrupt`, or `calibrate`'s `_Stopped` for a SIGTERM, 10 v1.1002), passed the save's removal by and left the `.stats-<16 hex digits>.tmp` file beside a whole stats file, where nothing reads or removes it, so a folder of them grows under a scheduler that stops jobs. By the review's probe, a SIGTERM raised by a line trace just after that `os.open` ended a `calibrate` run by SIGTERM with LOCK removed and one such file left. From v1.1004 an exception at any point of the save, once the new file is made, removes it, and the save never removes a file it did not make.",
    "  - v1.1004 record: the save makes the new file by `made.extend(map(os.open, (new,), (flags,), (0o666,)))`, `made` an empty list and `flags` v1.1000's, so `list.extend`, in C, calls `os.open` and appends the descriptor it returns before any Python code runs again, and Python runs a signal handler only between steps of Python code, never inside these C calls (`os.open` runs one only when its system call is interrupted, `EINTR`, before it makes the file, while another C call may run one, as `time.sleep` does while it waits; v1.1033). So from the instant the file is made `made` holds its descriptor, and an exception before that instant, raised before `os.open` is called or by `os.open` itself, a name the folder already holds among them (`FileExistsError`, by `O_EXCL`), leaves `made` empty. It replaces the target the same way, by `moved.extend(map(os.replace, (new,), (target,)))`, so `moved` holds `None` from the instant the replace is done. The removal closes `made`'s descriptor when the save has not yet handed it to `os.close` (v1.1000) and removes the new file when `made` holds a descriptor and `moved` is empty, so a stop after the replace removes nothing, where v1.1003's called `os.unlink` on a name that no longer named the save's file.",
    '  - v1.1004 not chosen: storing the name before `os.open` is called, as the row allowed, would make the removal take a file of that name that another writer made when `os.open` raises `FileExistsError`, unless that error is told apart, and loses the descriptor of a file made just before a stop, which then stays open until the process ends. Holding signals by `signal.pthread_sigmask` is POSIX only and blocks the calling thread alone (10 v1.1003).',
    "  - v1.1004 unchanged: every save that is not stopped, so the saved bytes, the new file's name, folder and mode, every error v1.1000 raised and every v1.1000 test; a removal that fails still leaves the new file (should-fix 3), as does a second stop raised inside the removal before its `os.unlink` is done, a second `KeyboardInterrupt` say, or, while `_on_sigterm` is SIGTERM's handler under `calibrate`, a SIGTERM that comes while the `except` handles an exception that is no `_Stopped`, since only a SIGTERM after a first finds `signal.SIG_IGN` set, the descriptor left open too when the stop comes before the `except`'s `os.close` (v1.1033), and a process ended by a signal that Python does not turn into an exception, SIGKILL, or SIGTERM with its default action, still leaves it, as v1.1000's limits say. A stop in the instant after the save hands the descriptor to `os.close` and before the close is done leaves that descriptor open until the process ends, with no file left on POSIX; on Windows, where an open file cannot be removed, the new file is then left too. A stop between the `os.open` and the `os.close` of v1.1000's check of an existing file, which runs before the new file is made, leaves the stats file's descriptor open until the process ends, with no file left on any system (v1.1033). `Stats.load`, `.merge`, every result, every README transcript and `model_routing.__all__`.",
    '  - v1.1004 code: `_save_whole` (model_routing/stats.py) sets `made` and `moved` to empty lists and `handed` to False before its `try`, makes the new file and replaces the target by the two `list.extend` calls above, its only calls of `os.open` with `O_CREAT` and of `os.replace`, and sets `handed` to True just before its `os.close`; its `except BaseException` closes `made[0]` when `made` is not empty and `handed` is False and removes the new file when `made` is not empty and `moved` is empty, an `OSError` from either ignored as at v1.1000.',
    "  - v1.1004 tests (tests/test_stats_save_stop_v1_1004.py): a save stopped by an exception that a line trace raises at the first line of `_save_whole` reached once the new file exists leaving the old file's bytes and inode, no other file in the folder and no descriptor left open; a save stopped at each line of `_save_whole` in turn, over an old file and into a new path, each line event coming before its line runs and so before the replace is done, leaving the old file's bytes or, into a new path, no file, and never a `.stats-*.tmp` file, at most one stop, at the line that closes the handed descriptor, leaving a descriptor open; a `calibrate` run in a child process given SIGTERM at that first line ending by SIGTERM with nothing on stdout or stderr, no LOCK and the folder's files and bytes as they were; a save whose new file's name is taken raising v1.1000's `FileExistsError` naming the path, with that file's bytes kept; the two `list.extend` calls in `_save_whole`'s source, since a line trace stops only between lines; and the spec, CHANGELOG and Status lines. tests/test_stats_save_whole_v1_1000.py reads v1.1004's items after v1.1000's.",
]
ITEM_10 = "  - v1.1004 save (row STATS1b; 4.3 v1.1004): a SIGTERM that `_on_sigterm` turns into `_Stopped` in the instant after `Stats.save`'s `os.open` makes its new file and before the save records it, which v1.1002's SIGTERM item says leaves that `.stats-<16 hex>.tmp` file (review iter-955 should-fix 3), now removes it, since the save records the file in the step that makes it, so a run stopped there ends by SIGTERM with nothing on stderr, LOCK removed and the folder's files and bytes as they were. tests/test_calibrate_handoff_v1_1003.py reads this item after v1.1003's."
LINE = "- v1.1004 (2026-12-17): spec, code and tests (4.3, 10, row STATS1b, review iter-955 should-fix 3). `Stats.save` records its new file in the step that makes it, by `list.extend` over `os.open`, so a stop in the instant after the file is made, a SIGTERM in `calibrate` or a `KeyboardInterrupt`, removes it, where v1.1003 left a `.stats-<16 hex digits>.tmp` file beside the stats file. Every other message and output is v1.1003's."
CLAUSE = 'v1.1004, spec, code and tests: a save stopped in the instant after `Stats.save` makes its new file removes that file, where v1.1003 left a `.stats-<16 hex digits>.tmp` file beside the stats file (row STATS1b)'


def test_design_4_3_holds_v1_1004_after_v1_1000():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("### 4.3 "):text.index("### 4.4 ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1000 tests (tests/test_stats_save_whole_v1_1000.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1031 name (row STATS2, ")  # from v1.1031, before v1.1006's
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_design_10_holds_v1_1004_after_v1_1003_under_calibrate():
    # from v1.1005 (row DOC112) v1.1005's items follow, where v1.603's bullet did
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1003 tests (tests/test_calibrate_handoff_v1_1003.py): ")]
    assert lines[at + 1] == ITEM_10
    assert lines[at + 2].startswith("  - v1.1005 removal words (row DOC112, review iter-956 should-fix 2; 10 v1.1003): ")
    assert ITEM_10.isascii() and not any(d in ITEM_10 for d in NO_DASH) and text.count(ITEM_10) == 1


def test_the_changelog_holds_v1_1004_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1004_and_the_status_line_leads_with_it until v1.1005 (row DOC112),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1004_and_its_clause_comes_second_in_the_status_line until v1.1008 (row CAL7),
    # whose clause pushed v1.1003's off, so v1.1004's was the line's last, and
    # test_the_changelog_holds_v1_1004_and_its_clause_ends_the_status_line until v1.1009 (row CAL7b), whose
    # clause pushed v1.1004's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-199] == LINE
    assert changelog[-200].startswith("- v1.1003 (2026-12-16): ")
    assert sum(x.startswith("- v1.1004 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert "; v1.1004, " not in status and "(row STATS1b)" not in status and CLAUSE not in status  # from v1.1009
    assert "; v1.1003, " not in status and "(row CAL6b)" not in status  # from v1.1008 (row CAL7)
    assert "; v1.1000, " not in status and "(row STATS1)" not in status  # from v1.1005 (row DOC112)
    assert "; v1.999, " not in status and "(row CAL5)" not in status  # v1.1004's clause pushed v1.999's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
