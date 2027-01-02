"""DESIGN 10 v1.1002 (row CAL6a, review iter-953 should-fix 4): a `calibrate` run stopped by SIGTERM removes its lock
file and ends by SIGTERM, and a lock file that a process of this host left after it ended is named as such.

To v1.1001 SIGTERM's default action ended a run with no `finally`, so the lock file stayed and every later run into the
stats file exited 2 with the held line until a user removed it. From v1.1002 the run turns SIGTERM into an exception on
the main thread when no other handler is set, removes the lock file, puts the default back and raises SIGTERM again;
the lock file holds this host's name, and a run that finds one of this host whose process has ended exits 2 with a
line that says so and that it may be removed. Committed ahead of the code (v1.1002 red commit).
"""

import contextlib
import io
import json
import os
import re
import select
import signal
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
POSIX = pytest.mark.skipif(os.name != "posix", reason="POSIX signals and os.kill(pid, 0)")
HOST = "box-1.example"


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


def spy(monkeypatch, seen):
    """Record SIGTERM's handler and the lock file's text as ``_cmd_calibrate`` starts, then run the body."""
    body = cli._cmd_calibrate

    def spied(args):
        lock = Path(str(args.stats) + ".lock")
        seen.append((signal.getsignal(signal.SIGTERM), lock.read_text(encoding="ascii") if lock.exists() else None))
        return body(args)
    monkeypatch.setattr(cli, "_cmd_calibrate", spied)


@pytest.fixture
def default_sigterm():
    """SIGTERM's handler is ``signal.SIG_DFL`` for the test and what it was after it."""
    old = signal.signal(signal.SIGTERM, signal.SIG_DFL)
    yield
    if old is not None:
        signal.signal(signal.SIGTERM, old)


def ended_pid():
    """The process ID of a child that has ended and been waited for, which no process has."""
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait()
    try:
        os.kill(child.pid, 0)
    except ProcessLookupError:
        return child.pid
    pytest.skip("the ended child's process ID was taken again")


EARLY = """
import signal, sys
import model_routing.cli as cli
real = cli._catch_sigterm
def early():
    caught = real()
    signal.raise_signal(signal.SIGTERM)   # review iter-955 must-fix 1: just after the handler is set
    return caught
cli._catch_sigterm = early
sys.exit(cli.main(sys.argv[1:]))
"""

CHILD = """
import sys, time
import model_routing.cli as cli
body = cli._cmd_calibrate
def slow(args):
    print("ready", flush=True)
    time.sleep(120)
    return body(args)
cli._cmd_calibrate = slow
sys.exit(cli.main(sys.argv[1:]))
"""


@POSIX
def test_a_run_stopped_by_sigterm_removes_its_lock_file_and_ends_by_sigterm(tmp_path):
    stats = tmp_path / "stats.json"
    assert calibrate(results(tmp_path / "b.jsonl", "vendor/beta"), stats)[0] == 0
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    before = files(tmp_path)
    child = subprocess.Popen([sys.executable, "-c", CHILD, "calibrate", "--results", str(source), "--stats", str(stats)],
                             cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        assert select.select([child.stdout], [], [], 60)[0]   # review iter-955 should-fix 2: a bounded wait
        assert child.stdout.readline() == b"ready\n"
        assert (tmp_path / "stats.json.lock").is_file()   # the body runs under the lock
        child.send_signal(signal.SIGTERM)
        out, err = child.communicate(timeout=60)
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
    assert child.returncode == -signal.SIGTERM
    assert (out, err) == (b"", b"")
    assert files(tmp_path) == before   # no lock file, and the stats file's bytes as they were


@POSIX
def test_a_sigterm_just_after_the_handler_is_set_ends_the_run_by_sigterm(tmp_path):
    stats = tmp_path / "stats.json"
    assert calibrate(results(tmp_path / "b.jsonl", "vendor/beta"), stats)[0] == 0
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    before = files(tmp_path)
    child = subprocess.run([sys.executable, "-c", EARLY, "calibrate", "--results", str(source), "--stats", str(stats)],
                           cwd=str(ROOT), capture_output=True, timeout=60)
    assert (child.returncode, child.stdout, child.stderr) == (-signal.SIGTERM, b"", b"")
    assert files(tmp_path) == before


@pytest.mark.parametrize("how", ["the held line", "a check", "an exception"])
def test_the_default_is_put_back_after_a_refused_or_failed_run(tmp_path, monkeypatch, default_sigterm, how):
    stats = tmp_path / "stats.json"
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    if how == "the held line":
        (tmp_path / "stats.json.lock").write_text("4242\n", encoding="utf-8")
        assert calibrate(source, stats)[0] == 2
    elif how == "a check":
        assert calibrate(tmp_path / "missing.jsonl", stats)[0] == 2
    else:
        def stop(args):
            assert signal.getsignal(signal.SIGTERM) is cli._on_sigterm
            raise RuntimeError("stopped")
        monkeypatch.setattr(cli, "_cmd_calibrate", stop)
        with pytest.raises(RuntimeError):
            calibrate(source, stats)
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL


def test_the_handler_is_set_during_the_run_and_the_default_put_back(tmp_path, monkeypatch, default_sigterm):
    seen = []
    spy(monkeypatch, seen)
    code, out, err = calibrate(results(tmp_path / "a.jsonl", "vendor/alpha"), tmp_path / "stats.json")
    assert (code, err) == (0, "")
    assert [handler for handler, _ in seen] == [cli._on_sigterm]
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl", "stats.json"]


@pytest.mark.parametrize("theirs", ["a handler", "SIG_IGN"])
def test_a_handler_the_caller_set_is_kept(tmp_path, monkeypatch, default_sigterm, theirs):
    def handler(signum, frame):
        pass
    kept = handler if theirs == "a handler" else signal.SIG_IGN
    signal.signal(signal.SIGTERM, kept)
    seen = []
    spy(monkeypatch, seen)
    code, out, err = calibrate(results(tmp_path / "a.jsonl", "vendor/alpha"), tmp_path / "stats.json")
    assert (code, err) == (0, "")
    assert [h for h, _ in seen] == [kept]
    assert signal.getsignal(signal.SIGTERM) is kept


def test_a_run_off_the_main_thread_sets_no_handler(tmp_path, monkeypatch, default_sigterm):
    seen, got = [], []
    spy(monkeypatch, seen)
    source, stats = results(tmp_path / "a.jsonl", "vendor/alpha"), tmp_path / "stats.json"
    worker = threading.Thread(target=lambda: got.append(calibrate(source, stats)))
    worker.start()
    worker.join(120)
    assert [code for code, _, _ in got] == [0]
    assert [h for h, _ in seen] == [signal.SIG_DFL]
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL


def test_on_sigterm_ignores_a_second_sigterm_and_raises_stopped(default_sigterm):
    assert issubclass(cli._Stopped, BaseException) and not issubclass(cli._Stopped, Exception)
    with pytest.raises(cli._Stopped):
        cli._on_sigterm(signal.SIGTERM, None)
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_IGN


@pytest.mark.parametrize("name, field", [
    (HOST, HOST), ("a b", "-"), ("", "-"), ("-", "-"), ("h" * 255, "h" * 255), ("h" * 256, "-"), ("caf\u00e9", "-"),
    (OSError, "-")], ids=["a name", "a space", "empty", "a dash", "255", "256", "not ASCII", "raises"])
def test_the_lock_text_names_this_host(tmp_path, monkeypatch, name, field):
    def gethostname():
        if name is OSError:
            raise OSError("no name")
        return name
    monkeypatch.setattr(cli.socket, "gethostname", gethostname)
    assert cli._lock_host() == field
    seen = []
    spy(monkeypatch, seen)
    assert calibrate(results(tmp_path / "a.jsonl", "vendor/alpha"), tmp_path / "stats.json")[0] == 0
    [(_, text)] = seen
    assert re.fullmatch(f"{os.getpid()} [0-9a-f]{{16}} {re.escape(field)}\n", text) and text.isascii()


@POSIX
def test_a_lock_file_this_host_s_ended_process_left_is_named_as_such(tmp_path, monkeypatch):
    monkeypatch.setattr(cli.socket, "gethostname", lambda: HOST)
    pid = ended_pid()
    stats, lock = tmp_path / "stats.json", tmp_path / "stats.json.lock"
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    lock.write_text(f"{pid} {'ab' * 8} {HOST}\n", encoding="ascii")
    before = files(tmp_path)
    assert calibrate(source, stats) == (2, "", "error: " + STALE.format(stats=stats, lock=lock, pid=pid) + "\n")
    assert files(tmp_path) == before
    assert calibrate(source, stats, "--outcomes", str(tmp_path / "o.jsonl"))[0] == 2 and files(tmp_path) == before


@POSIX
@pytest.mark.parametrize("case", ["running", "may not signal", "another host", "a dash", "v1.1001's text", "a link"])
def test_every_other_lock_file_gives_v1_1001_s_held_line(tmp_path, monkeypatch, request, case):
    monkeypatch.setattr(cli.socket, "gethostname", lambda: "a b" if case == "a dash" else HOST)
    child = None
    if case == "running":   # from v1.1007 (row CAL6e) a running child, since the own ID is named stale
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        request.addfinalizer(lambda: (child.kill(), child.wait()))
    pid = child.pid if case == "running" else ended_pid()
    stats, lock = tmp_path / "stats.json", tmp_path / "stats.json.lock"
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    host = {"another host": "box-2.example", "a dash": "-"}.get(case, HOST)
    text = f"{pid} {'ab' * 8}\n" if case == "v1.1001's text" else f"{pid} {'ab' * 8} {host}\n"
    if case == "a link":
        (tmp_path / "held.txt").write_text(text, encoding="ascii")
        os.symlink(tmp_path / "held.txt", lock)
    else:
        lock.write_text(text, encoding="ascii")
    if case == "may not signal":
        def kill(target, sig):
            raise PermissionError(1, "Operation not permitted")
        monkeypatch.setattr(cli.os, "kill", kill)
    before = files(tmp_path)
    assert calibrate(source, stats) == (2, "", "error: " + HELD.format(stats=stats, lock=lock) + "\n")
    assert files(tmp_path) == before


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1002 stop (row CAL6a, review iter-953 should-fix 4; 10 v1.1001): to v1.1001 a `calibrate` run ended by SIGTERM with its default action left LOCK, since Python runs no `finally` for it, and LOCK named no host, so every later run into that stats file was refused with v1.1001's held line until a user removed LOCK, though schedulers stop jobs by SIGTERM, at a timeout, a preemption or a container stop. From v1.1002 such a run removes LOCK and then ends by SIGTERM, and a run that finds a LOCK that a process of this host left, after that process ended, says so in its line.",
    "  - v1.1002 SIGTERM: when the run is on the main thread and SIGTERM's handler is `signal.SIG_DFL` (`signal.getsignal`), `_calibrate_locked` sets `_on_sigterm` as SIGTERM's handler before LOCK is made and sets `signal.SIG_DFL` back when the run ends, both inside a `try` whose `except _Stopped` ends the process as below, so a SIGTERM just after the handler is set, or while it is put back, ends the process by SIGTERM too (review iter-955 must-fix 1). `_on_sigterm` sets SIGTERM to `signal.SIG_IGN`, so a second SIGTERM does not cut the removal short, and raises `_Stopped`, a `BaseException` that no `except Exception` catches, so the run unwinds as for `KeyboardInterrupt`: `Stats.save` removes its new file (4.3 v1.1000), but for a stop in the instant after its `os.open` makes that file and before the save records it, which leaves that `.stats-<16 hex>.tmp` file (review iter-955 should-fix 3), so the stats file is the old one or, once its `os.replace` is done, the new one whole, LOCK is removed by v1.1001's rule, and a stop after the save leaves what the run has appended to an `--outcomes` FILE, as an exception there does at v1.1001. The run then sets `signal.SIG_DFL` and calls `signal.raise_signal(signal.SIGTERM)`, so the process ends by SIGTERM as at v1.1001, with the exit status a scheduler reads there, nothing on stderr, and any stdout lines Python still buffers lost. A handler the caller set, `signal.SIG_IGN` included, is left as it is, and a run off the main thread, where `signal.signal` raises `ValueError`, sets none; then a SIGTERM that ends the process leaves LOCK, as v1.1001 says, and one that the caller's handler turns into an exception removes it. A SIGTERM in the instant after `os.open` makes LOCK and before the `try` of `_stats_lock` is entered, in the instant after that `try` has ended and before the `try` of `_calibrate_locked` that removes LOCK is entered (review iter-955 should-fix 1), or a first SIGTERM while `_drop_lock` runs after the body has ended, leaves LOCK, as a `KeyboardInterrupt` there does. On Windows the handler is set the same way, but `os.kill` and the task manager end a process by `TerminateProcess`, which runs no handler, so LOCK is left there as at v1.1001.",
    "  - v1.1002 lock text: LOCK holds v1.1001's text with a space and this host's name before its line feed, so the process ID in decimal, a space, 16 hex digits of `os.urandom(8)`, a space, the name and a line feed. The name (`_lock_host`) is `socket.gethostname()` when that is 1 to 255 characters, each from `!` to `~`, and not `-`, and `-` otherwise, an `OSError` from the call included, so the text stays one line of ASCII.",
    "  - v1.1002 stale: when LOCK exists, the run, on POSIX, reads it before it gives v1.1001's held line. When `os.lstat` gives a regular file whose first 300 bytes, read by `os.open` with `O_RDONLY`, `O_NOFOLLOW` and `O_NONBLOCK`, are one whole lock text, 1 to 10 digits not led by `0`, a space, 16 hex digits in lower case, a space, a name of 1 to 255 characters each from `!` to `~` and a line feed, whose name is this host's and not `-`, and `os.kill(PID, 0)` raises `ProcessLookupError`, the run exits 2 with one line on stderr in place of the held line, `error: STATS is locked by LOCK, left by process PID of this host, which is no longer running, so nothing was merged or written; remove LOCK and run again`, STATS as given, nothing on stdout, and no file created or changed, LOCK read and left. In every other case, another host's name or `-`, a process that is running or that the user may not signal (`PermissionError`), any other `OSError`, an `OverflowError` or `ValueError`, a text of another form, v1.1001's included, a folder or a link, and on Windows, where `os.kill` stops a process rather than testing it, the run exits 2 with v1.1001's held line, as at v1.1001.",
    "  - v1.1002 not chosen: `calibrate` does not remove a stale LOCK itself, since a run that removes one and makes its own can remove a LOCK that a third run made after the stale text was read, and then two runs hold the stats file at once, v1.1000's loss; the line says that LOCK may be removed, which a person or a job does. A busy stats file gets no exit code of its own: exit 2 stays, as the docstring of `main` gives it for bad input, so a job tells the held and stale lines from other refusals by their fixed text (review iter-953 nit 9). A process ID may be reused, so a LOCK whose process ended and whose ID another process now has is held as live, and two hosts or containers of one name, each with its own process IDs, that share a volume can read a live LOCK as stale.",
    "  - v1.1002 unchanged: every run that finds no LOCK and gets no SIGTERM, so every README transcript, evidence file and v1.1001 test but the lock text's form, with v1.1001's stdout, stderr and stats file bytes and the folder's files once the run ends; v1.1001's held and outcomes lines; the exit codes; `Stats` and its file; `model_routing.__all__`; every other command, none of which sets a handler.",
    "  - v1.1002 code: `_calibrate_locked(args)` (model_routing/cli.py) sets `caught` to False and then, in a `try` whose `except _Stopped` sets `signal.SIG_DFL` and calls `signal.raise_signal(signal.SIGTERM)`, runs a `try` whose `finally` sets `signal.SIG_DFL` when `caught` is True around `caught = _catch_sigterm()`, which sets `_on_sigterm` and returns True only in the case above, v1.1001's `_stats_lock` and its `try` around `_cmd_calibrate`; `_stats_lock` writes the v1.1002 text, with `_lock_host()`, and on `FileExistsError` raises the stale line when `_gone_holder(lock)` returns a process ID and v1.1001's held line when it returns None.",
    "  - v1.1002 tests (tests/test_calibrate_stop_v1_1002.py): a run in a child process stopped by SIGTERM in its body ending by SIGTERM with nothing on stderr, no LOCK and the stats file and folder as they were, and one that gets SIGTERM just after the handler is set ending so too (review iter-955 must-fix 1); `_on_sigterm` set during a run and `signal.SIG_DFL` after it, after a run the held line refuses, after a check's refusal and after an exception (should-fix 4), a handler the caller set and `signal.SIG_IGN` kept, and none set off the main thread; `_on_sigterm` setting `signal.SIG_IGN` and raising `_Stopped`; the lock text with this host's name, and `-` for a name with a space, an empty name, `-`, a name of 256 characters, one outside ASCII and a call that raises; the stale line for this host's name and a process that has ended, and the held line for a running process, one the user may not signal, another host's name, `-`, v1.1001's text and a link; and the spec, CHANGELOG and Status lines. tests/test_calibrate_lock_v1_1001.py reads v1.1002's lock text and `_calibrate_locked`'s v1.1002 body.",
]
LINE = "- v1.1002 (2026-12-16): spec, code and tests (10, row CAL6a, review iter-953 should-fix 4). A `calibrate` run stopped by SIGTERM removes its lock file and then ends by SIGTERM, where v1.1001 left it, so every later run into the stats file was refused; the lock file names this host, and a run that finds one left by a process of this host that is no longer running says so and that it may be removed, exit 2. Every other message and output is v1.1001's."
CLAUSE = 'v1.1002, spec, code and tests: a `calibrate` run stopped by SIGTERM removes its lock file and ends by SIGTERM, and a run that finds a lock file left by a process of this host that is no longer running says it may be removed, exit 2, where v1.1001 left the lock on SIGTERM and gave only its held line (row CAL6a)'
STALE = '{stats} is locked by {lock}, left by process {pid} of this host, which is no longer running, so nothing was merged or written; remove {lock} and run again'
HELD = '{stats} is in use by another calibrate run: {lock} exists, so nothing was read or written; run again once that run ends, or remove {lock} if no calibrate run is in flight, since a killed run leaves it'


def test_design_10_holds_v1_1002_after_v1_1001_under_calibrate():
    # from v1.1003 (row CAL6b) v1.1003's sub-bullets follow, where v1.603's bullet did
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1001 tests (tests/test_calibrate_lock_v1_1001.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1003 hand-off (row CAL6b, review iter-955 should-fix 1; 10 v1.1002): ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_stale_line_is_the_spec_s_and_the_held_line_v1_1001_s():
    [stale_item] = [x for x in ITEMS if x.startswith("  - v1.1002 stale: ")]
    assert ("`error: " + STALE.format(stats="STATS", lock="LOCK", pid="PID") + "`") in stale_item
    assert ("`error: " + HELD.format(stats="STATS", lock="LOCK") + "`") in DESIGN.read_text(encoding="utf-8")


def test_the_changelog_holds_v1_1002_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1002_and_the_status_line_leads_with_it until v1.1003 (row CAL6b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1002_and_its_clause_comes_second_in_the_status_line until v1.1006 (row CAL8),
    # whose clause pushed v1.1001's off, so v1.1002's was the line's last, and
    # test_the_changelog_holds_v1_1002_and_its_clause_ends_the_status_line until v1.1007 (row CAL6e), whose
    # clause pushed v1.1002's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-201] == LINE
    assert changelog[-202].startswith("- v1.1001 (2026-12-16): ")
    assert sum(x.startswith("- v1.1002 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert "; v1.1002, " not in status and "(row CAL6a)" not in status and CLAUSE not in status  # from v1.1007
    assert "; v1.1001, " not in status and "(row CAL6)" not in status  # from v1.1006 (row CAL8)
    assert "; v1.998, " not in status and "(row SAME1)" not in status  # from v1.1003 (row CAL6b)
    assert "; v1.997, " not in status and "(row CAL4a)" not in status  # v1.1002's clause pushed v1.997's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
