"""DESIGN 10 v1.1007 (row CAL6e, SCOUT iter 960): a `calibrate` lock file naming this host and the running process's
own ID, which no run of this process holds, is named as left by an ended process, not as in use by another run.

To v1.1006 v1.1002's stale check called `os.kill(PID, 0)` for every lock text of this host, so a text naming the
reading run's own ID, as one a restarted container's earlier run left, found that ID running and gave v1.1001's held
line. From v1.1007 the run compares PID with its own ID first: a text that no run of this process holds (`_HELD`)
gets v1.1002's stale line, and one a run of this process holds, on another thread or a run started inside a run's
body, still gets the held line. Committed ahead of the code (v1.1007 red commit).
"""

import contextlib
import errno
import io
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main
from model_routing.stats import Stats

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
POSIX = pytest.mark.skipif(os.name != "posix", reason="POSIX os.kill(pid, 0), as v1.1002's stale check")
HOST = "box-1.example"
STALE = '{stats} is locked by {lock}, left by process {pid} of this host, which is no longer running, so nothing was merged or written; remove {lock} and run again'
HELD = '{stats} is in use by another calibrate run: {lock} exists, so nothing was read or written; run again once that run ends, or remove {lock} if no calibrate run is in flight, since a killed run leaves it'


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def results(path, model):
    """40 rows of task ``t`` for ``model``, 36 correct, as v1.1001's tests write them."""
    path.write_text("".join(json.dumps({"task": "t", "model": model, "item": f"i{n}", "correct": n % 10 != 3}) + "\n"
                            for n in range(40)), encoding="utf-8")
    return path


def calibrate(source, stats, *extra):
    return run(["calibrate", "--results", str(source), "--stats", str(stats), *extra])


def files(folder):
    """Every name in ``folder`` and below with its bytes (None for a folder, the target for a link)."""
    found = {}
    for path in sorted(folder.rglob("*")):
        name = str(path.relative_to(folder))
        if path.is_symlink():
            found[name] = ("link", os.readlink(path))
        elif path.is_dir():
            found[name] = None
        else:
            found[name] = path.read_bytes()
    return found


def text_of(pid, host=HOST):
    return f"{pid} {'ab' * 8} {host}\n"


def stale(stats, lock, pid):
    return (2, "", "error: " + STALE.format(stats=stats, lock=lock, pid=pid) + "\n")


def held(stats, lock):
    return (2, "", "error: " + HELD.format(stats=stats, lock=lock) + "\n")


@pytest.fixture
def start():
    """``_HELD`` as the test starts, so a text another test left there fails no test here (review iter-962
    should-fix 4)."""
    return set(cli._HELD)


@pytest.fixture
def host(monkeypatch):
    monkeypatch.setattr(cli.socket, "gethostname", lambda: HOST)


@pytest.fixture
def merged(tmp_path, host):
    """A stats file holding vendor/beta's 36 of 40, the results file of vendor/alpha and the lock file's path."""
    stats = tmp_path / "stats.json"
    assert calibrate(results(tmp_path / "b.jsonl", "vendor/beta"), stats)[0] == 0
    return stats, results(tmp_path / "a.jsonl", "vendor/alpha"), tmp_path / "stats.json.lock"


def ended_pid():
    """The process ID of a child that has ended and been waited for, which no process has."""
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait()
    try:
        os.kill(child.pid, 0)
    except ProcessLookupError:
        return child.pid
    pytest.skip("the ended child's process ID was taken again")


@POSIX
def test_a_lock_naming_this_host_and_the_run_s_own_id_is_named_as_left_by_an_ended_process(tmp_path, start, merged):
    stats, source, lock = merged
    lock.write_text(text_of(os.getpid()), encoding="ascii")
    before = files(tmp_path)
    assert calibrate(source, stats) == stale(stats, lock, os.getpid())
    assert files(tmp_path) == before   # LOCK read and left, the stats file's bytes the first run's
    assert calibrate(source, stats, "--outcomes", str(tmp_path / "o.jsonl")) == stale(stats, lock, os.getpid())
    assert files(tmp_path) == before   # no --outcomes FILE made
    assert cli._HELD == start
    assert Stats.load(stats).get("t", "vendor/alpha") == (0, 0)


@POSIX
def test_gone_holder_gives_the_own_id_without_calling_os_kill(tmp_path, host, monkeypatch):
    lock = tmp_path / "stats.json.lock"
    lock.write_text(text_of(os.getpid()), encoding="ascii")
    calls = []

    def kill(pid, sig):
        calls.append((pid, sig))
        raise AssertionError("os.kill called for the run's own ID")
    monkeypatch.setattr(cli.os, "kill", kill)
    assert cli._gone_holder(str(lock)) == os.getpid()
    assert calls == []


@POSIX
def test_a_lock_a_run_of_this_process_holds_gives_the_held_line(tmp_path, start, merged, monkeypatch):
    stats, source, lock = merged
    calls = []
    monkeypatch.setattr(cli.os, "kill", lambda pid, sig: calls.append((pid, sig)))   # review iter-962 nit 5
    made = cli._stats_lock(str(stats), None)
    try:
        assert made is not None and made[0] == str(lock) and made[2] in cli._HELD
        assert lock.read_bytes() == made[2] and made[2].startswith(f"{os.getpid()} ".encode("ascii"))
        before = files(tmp_path)
        assert cli._gone_holder(str(lock)) is None
        assert calibrate(source, stats) == held(stats, lock)
        assert files(tmp_path) == before and calls == []
    finally:
        cli._drop_lock(*made)
    assert cli._HELD == start and sorted(os.listdir(tmp_path)) == ["a.jsonl", "b.jsonl", "stats.json"]


@POSIX
def test_a_run_on_another_thread_gets_the_held_line_while_a_run_s_body_runs(tmp_path, start, merged, monkeypatch):
    stats, source, lock = merged
    other = results(tmp_path / "c.jsonl", "vendor/gamma")
    body, got, seen = cli._cmd_calibrate, [], []

    def spied(args):
        if threading.current_thread() is threading.main_thread():
            seen.append((set(cli._HELD), lock.read_bytes()))
            worker = threading.Thread(target=lambda: got.append(calibrate(other, stats)))
            worker.start()
            worker.join(120)
        return body(args)
    monkeypatch.setattr(cli, "_cmd_calibrate", spied)
    code, out, err = calibrate(source, stats)
    assert (code, err) == (0, "")
    assert got == [held(stats, lock)]
    [(texts, text)] = seen
    assert texts == start | {text} and text not in start and text.startswith(f"{os.getpid()} ".encode("ascii")) and text.endswith(f" {HOST}\n".encode("ascii"))
    assert cli._HELD == start and sorted(os.listdir(tmp_path)) == ["a.jsonl", "b.jsonl", "c.jsonl", "stats.json"]
    loaded = Stats.load(stats)
    assert loaded.get("t", "vendor/alpha") == (36, 40) and loaded.get("t", "vendor/gamma") == (0, 0)


@POSIX
@pytest.mark.parametrize("case", ["another host", "a dash", "a running child", "this host named -"])
def test_every_other_lock_of_a_live_or_unknown_holder_gives_the_held_line(tmp_path, merged, monkeypatch, case):
    stats, source, lock = merged
    if case == "this host named -":   # review iter-962 nit 4: the reading run's own name is `-`, its own ID
        monkeypatch.setattr(cli.socket, "gethostname", lambda: "a b")
    child = None
    try:
        if case == "a running child":
            child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
            lock.write_text(text_of(child.pid), encoding="ascii")
        else:
            lock.write_text(text_of(os.getpid(), {"another host": "box-2.example", "a dash": "-", "this host named -": "-"}[case]),
                            encoding="ascii")
        before = files(tmp_path)
        assert calibrate(source, stats) == held(stats, lock)
        assert files(tmp_path) == before
    finally:
        if child is not None:
            child.kill()
            child.wait()


@POSIX
def test_an_ended_child_s_id_still_gives_the_stale_line(tmp_path, merged):
    stats, source, lock = merged
    pid = ended_pid()
    lock.write_text(text_of(pid), encoding="ascii")
    before = files(tmp_path)
    assert calibrate(source, stats) == stale(stats, lock, pid)
    assert files(tmp_path) == before


def test_held_is_as_it_was_after_a_run_and_after_a_run_the_held_line_refuses(tmp_path, start):
    stats, lock = tmp_path / "stats.json", tmp_path / "stats.json.lock"
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    assert calibrate(source, stats)[0] == 0 and cli._HELD == start
    lock.write_text("4242\n", encoding="utf-8")
    assert calibrate(source, stats) == held(stats, lock) and cli._HELD == start


@pytest.mark.parametrize("raised", ["OSError", "KeyboardInterrupt"])
def test_a_failed_write_or_an_exception_while_the_lock_is_written_leaves_no_text_in_held(tmp_path, monkeypatch, start, raised):
    stats, lock = tmp_path / "stats.json", tmp_path / "stats.json.lock"
    writes = []

    def full(fd, data):
        writes.append(bytes(data))
        if raised == "OSError":
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
        raise KeyboardInterrupt
    with monkeypatch.context() as m:
        m.setattr(os, "write", full)
        if raised == "OSError":
            assert cli._stats_lock(str(stats), None) is None
        else:
            with pytest.raises(KeyboardInterrupt):
                cli._stats_lock(str(stats), None)
    assert len(writes) == 1 and writes[0].startswith(f"{os.getpid()} ".encode("ascii"))
    assert cli._HELD == start and not lock.exists() and os.listdir(tmp_path) == []


@POSIX
def test_the_text_is_in_held_before_the_lock_file_holds_it(tmp_path, host, monkeypatch, start):
    # review iter-962 should-fix 1: a thread that reads LOCK right after the first write gets the held line
    stats, lock = tmp_path / "stats.json", tmp_path / "stats.json.lock"
    real_write, seen = os.write, []

    def write(fd, data):
        if seen:
            return real_write(fd, data)
        seen.append(bytes(data) in cli._HELD)
        wrote = real_write(fd, data)
        seen.append(cli._gone_holder(str(lock)))
        return wrote
    with monkeypatch.context() as m:
        m.setattr(os, "write", write)
        made = cli._stats_lock(str(stats), None)
    try:
        assert seen == [True, None] and lock.read_bytes() == made[2]
    finally:
        cli._drop_lock(*made)
    assert cli._HELD == start and os.listdir(tmp_path) == []


@POSIX
@pytest.mark.parametrize("then", ["removed", "made again"])
def test_a_lock_removed_or_made_again_before_the_held_check_is_not_named_stale(tmp_path, host, monkeypatch, then):
    # review iter-962 should-fix 2: a run of this process removes LOCK and takes its text out of _HELD between
    # _gone_holder's first read and its _HELD check, and another run may make LOCK again at once
    lock = tmp_path / "stats.json.lock"
    lock.write_text(text_of(os.getpid()), encoding="ascii")

    class Racing(set):
        def __contains__(self, item):
            lock.unlink()
            if then == "made again":
                lock.write_text(f"{os.getpid()} {'cd' * 8} {HOST}\n", encoding="ascii")
            return False
    monkeypatch.setattr(cli, "_HELD", Racing())
    assert cli._gone_holder(str(lock)) is None


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1007 own ID (row CAL6e, SCOUT iter 960; 10 v1.1002): to v1.1006 a LOCK naming this host and the reading run's own process ID got v1.1001's held line, since v1.1002's `os.kill(PID, 0)` finds that ID running, the reading run's own. A container restarted under its host name, or a job that runs `calibrate` as the same numbered process each time, the first process of its container say, runs it again under the ID its killed run had, so the line said another calibrate run held the stats file when none did. From v1.1007 such a LOCK gets v1.1002's stale line, unless a run of this process holds it.",
    "  - v1.1007 check: in v1.1002's stale check, once the text read is a whole lock text naming this host, not `-`, the run compares PID with `os.getpid()` before any `os.kill`. When they are equal, the text is not in `_HELD`, the lock texts that `calibrate` runs of this process hold (below), and LOCK, read again the same way, still holds that text, the run exits 2 with v1.1002's stale line, PID its own ID, nothing on stdout and no file created or changed, LOCK read and left; when they are equal and the text is in `_HELD`, or LOCK is gone or holds other bytes at the second read, it exits 2 with v1.1001's held line, as at v1.1006. The second read closes the instant in which a run of this process removes LOCK and takes its text out of `_HELD` after the first read (review iter-962 should-fix 2): a run does both in that order, so a LOCK that still holds the text once the text has left the set is one no run holds. The run reads LOCK only after its own `os.open` with `O_EXCL` has failed, so LOCK is not its own, and no other running process of this host has its ID, so a text with its ID that no run of this process holds was written by an ended process that had the ID, or by an ended run of this process (v1.1007 limits). Any other PID goes to v1.1002's `os.kill` as before.",
    "  - v1.1007 held texts: `_HELD` (model_routing/cli.py) is a set of lock texts as bytes. `_stats_lock` adds its text once `os.open` has made LOCK and `os.fstat` has read it, before its first `os.write`, and `_drop_lock` takes the text it is given out of the set as it returns, whether it removed LOCK, found another file there or met an `OSError`; `_stats_lock`'s two failure paths pass it the text, so a failed write or close, or an exception while LOCK is written, leaves no text in the set. So a run on another thread of this process, which v1.1002 allows, finds LOCK empty, holding part of a text, which is no whole text, or holding a text in `_HELD`, and gets the held line at every instant until LOCK is removed. A child made by `os.fork` keeps a copy of the parent's set, whose texts name the parent's ID, not the child's, so the child reads them by `os.kill` as v1.1002 does. `set.add`, `set.discard` and `in` each run whole, under the GIL or, in a free-threaded build, under the set's own lock (PEP 703, and the free-threading HOWTO of Python's documentation: built-in types like dict, list and set use internal locks).",
    "  - v1.1007 limits: a LOCK that a run of this process left gets the stale line, though the process it names runs on: one whose removal met an `OSError` that `_drop_lock` ignores, a folder made read-only during the run say; its remedy holds, as no run holds LOCK. A `KeyboardInterrupt` after `_stats_lock` returns and before what it returns is stored, an instant v1.1003 unchanged names as leaving LOCK, leaves its text in `_HELD` too, so a later run of this process gets the held line for that LOCK, as at v1.1006; one before `_stats_lock`'s `try` is entered leaves no text there, since the text is added inside it, nor does one inside `_drop_lock` once its `try` is entered, since its `finally` takes the text out. v1.1002 not chosen's two limits change only for the reading run's own ID: a LOCK whose process ended and whose ID the reading run now has is named stale, where v1.1006 held it as live. Two containers of one host name that share a volume and give their runs one ID, each run the first process of its container say, under a fixed `--hostname` or in pods on the host's network, read each other's live LOCK as stale from v1.1007, where v1.1006's `os.kill` found the reading run itself and so held it as live by chance, and the stale line's `remove LOCK and run again` is unconditional, where the held line's remedy holds only `if no calibrate run is in flight`, so a person who follows it lets two runs merge into one stats file, v1.1000's loss (review iter-962 should-fix 3). Such containers read a live LOCK of another ID as stale at v1.1002 already, and no lock text tells them apart, so the remedy is theirs: a host name for each container that shares the volume. `_HELD` is module state, so two copies of `model_routing.cli` in one process, in two subinterpreters or after a reload of the module, read each other's held LOCK as stale, where v1.1006 held it (nit 2).",
    "  - v1.1007 earlier words: v1.1002 stale's `a process that is running` among the held line's cases holds from v1.1007 for a process other than the reading run; v1.1002 not chosen's `a LOCK whose process ended and whose ID another process now has is held as live` holds for an ID that a process other than the reading run has; v1.1002 tests' `the held line for a running process` holds for a running child process, since tests/test_calibrate_stop_v1_1002.py wrote the test process's own ID there, which v1.1007 names stale, and from v1.1007 writes the ID of a child process that runs until the case ends.",
    "  - v1.1007 unchanged: a LOCK naming another host or `-`, another process of this host, running, ended or one the user may not signal, a text of another form, a folder or a link, and every LOCK on Windows, where `_gone_holder` returns None before it reads LOCK, gives v1.1002's lines; every run that finds no LOCK, so every README transcript and evidence file; the lock text; v1.1001's held and outcomes lines; the exit codes; `Stats` and its file; `model_routing.__all__`; every other command.",
    '  - v1.1007 code: `_lock_bytes(lock)` (model_routing/cli.py) is v1.1002\'s read of LOCK as a function of its own, None for a file that is not regular, an `OSError` or a `ValueError`; `_gone_holder(lock)` reads by it and, before its `os.kill`, when PID is `os.getpid()`, returns None when the text read is in `_HELD`, else PID when `_lock_bytes(lock)` gives that text again and None when it does not; `_stats_lock` sets its text to `b""` before its `try`, adds the text it writes to `_HELD` after `os.fstat` and before the write loop, and passes the text to `_drop_lock` on its two failure paths, where v1.1006 passed `b""`; `_drop_lock` takes its `text` out of `_HELD` in a `finally`.',
    "  - v1.1007 tests (tests/test_calibrate_own_id_v1_1007.py): a LOCK naming this host and the test process's own ID, which no run holds, giving the stale line through `cli.main`, exit 2, nothing on stdout, LOCK's bytes and every other file unchanged, with `--outcomes` too, and through `_gone_holder` with no `os.kill` call; a LOCK that `_stats_lock` made in this process, not yet dropped, giving the held line, and a run on another thread, started while a run's body runs, given the held line; the own ID with another host's name or `-`, and a running child's ID, giving the held line, and an ended child's the stale line; `_HELD` holding the run's text while its body runs and as it was after the run, after a run the held line refuses, after a failed write and after an exception while LOCK is written, each compared with its value at the test's start (review iter-962 should-fix 4); the text in `_HELD` at the first `os.write` and `_gone_holder` giving None right after it (should-fix 1); a LOCK removed, or made again with another text, between the first read and the `_HELD` check giving None (should-fix 2); the own ID read by a run whose host name is `-` giving the held line, and the held case calling no `os.kill` (nits 4 and 5); and the spec, CHANGELOG and Status lines. tests/test_calibrate_stop_v1_1002.py's held case for a running process writes a running child's ID.",
]
LINE = "- v1.1007 (2026-12-17): spec, code and tests (10, row CAL6e, SCOUT iter 960). A `calibrate` run that finds a lock file naming this host and its own process ID, which no run of this process holds, names it as left by a process that is no longer running, exit 2, where v1.1006 said another calibrate run held the stats file, for example when a restarted container gives its run the ID its killed run had. A lock held by another thread's run of this process or by another running process still gets the held line, and every other message and output is v1.1006's."
CLAUSE = "v1.1007, spec, code and tests: a `calibrate` lock file naming this host and the run's own process ID, which no run of this process holds, gets the stale line, exit 2, where v1.1006 named it in use by another run (row CAL6e)"


def test_design_10_holds_v1_1007_after_v1_1006_under_calibrate():
    # from v1.1008 (row CAL7) v1.1008's items follow, where v1.603's bullet did
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1006 tests (tests/test_calibrate_changed_v1_1006.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1008 take over (row CAL7, SCOUT iter 960; 10 v1.1002, v1.1007): ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_stale_and_held_lines_are_v1_1002_s_and_v1_1001_s():
    text = DESIGN.read_text(encoding="utf-8")
    assert ("`error: " + STALE.format(stats="STATS", lock="LOCK", pid="PID") + "`") in text
    assert ("`error: " + HELD.format(stats="STATS", lock="LOCK") + "`") in text
    [check] = [x for x in ITEMS if x.startswith("  - v1.1007 check: ")]
    assert "v1.1002's stale line, PID its own ID" in check and "v1.1001's held line, as at v1.1006" in check


def test_the_changelog_holds_v1_1007_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1007_and_the_status_line_leads_with_it until v1.1008 (row CAL7),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1007_and_its_clause_comes_second_in_the_status_line until v1.1011 (row CAL8a),
    # whose clause pushed v1.1006's off, so v1.1007's was the line's last, and
    # test_the_changelog_holds_v1_1007_and_its_clause_ends_the_status_line until v1.1012 (row CAL7d), whose
    # clause pushed v1.1007's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-198] == LINE
    assert changelog[-199].startswith("- v1.1006 (2026-12-17): ")
    assert sum(x.startswith("- v1.1007 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1007, " not in status and "(row CAL6e)" not in status  # from v1.1012 (row CAL7d)
    assert "; v1.1006, " not in status and "(row CAL8)" not in status  # from v1.1011 (row CAL8a)
    assert "; v1.1003, " not in status and "(row CAL6b)" not in status  # from v1.1008 (row CAL7)
    assert "; v1.1002, " not in status and "(row CAL6a)" not in status  # v1.1007's clause pushed v1.1002's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
