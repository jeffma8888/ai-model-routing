"""DESIGN 10 v1.1008 (row CAL7, SCOUT iter 960): `calibrate --take-stale-lock` takes over a lock file that a process
of this host left and that is no longer running, with one warning line, and merges.

To v1.1007 such a lock refused every later run with v1.1002's stale line, exit 2, until a person removed it, so a
scheduled job whose run was killed stalled. From v1.1008 a run given the option renames the lock aside, removes the
moved file once v1.1002's check names it too, makes its own lock by v1.1001's `O_EXCL` and goes on; a lock the check
does not name is refused as at v1.1007, and of two runs that read one stale lock one merges and the other is refused.
Committed ahead of the code (v1.1008 red commit).
"""

import contextlib
import errno
import io
import json
import os
import re
import subprocess
import sys
import time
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
OPTION = "--take-stale-lock"
STALE = '{stats} is locked by {lock}, left by process {pid} of this host, which is no longer running, so nothing was merged or written; remove {lock} and run again'
HELD = '{stats} is in use by another calibrate run: {lock} exists, so nothing was read or written; run again once that run ends, or remove {lock} if no calibrate run is in flight, since a killed run leaves it'
WARNING = "warning: took over {lock}, left by process {pid} of this host, which is no longer running"
ASIDE = re.compile(r"stats\.json\.lock\.[0-9a-f]{16}\.stale")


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


def warning(lock, pid):
    return WARNING.format(lock=lock, pid=pid) + "\n"


@pytest.fixture
def start():
    """``_HELD`` as the test starts, so a text another test left there fails no test here."""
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


def running_pid(request):
    """The process ID of a child that runs until the test ends."""
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    request.addfinalizer(lambda: (child.kill(), child.wait()))
    return child.pid


# --- without the option: v1.1007's lines -----------------------------------------------------------------------

@POSIX
@pytest.mark.parametrize("who", ["ended", "own"])
def test_without_the_option_a_lock_the_check_names_gets_the_stale_line_as_at_v1_1007(tmp_path, start, merged, who):
    stats, source, lock = merged
    pid = ended_pid() if who == "ended" else os.getpid()
    lock.write_text(text_of(pid), encoding="ascii")
    before = files(tmp_path)
    assert calibrate(source, stats) == stale(stats, lock, pid)
    assert files(tmp_path) == before   # LOCK read and left
    assert cli._HELD == start


# --- with the option: taken over ---------------------------------------------------------------------------------

@POSIX
@pytest.mark.parametrize("outcomes", [False, True])
@pytest.mark.parametrize("who", ["ended", "own"])
def test_with_the_option_a_lock_the_check_names_is_taken_over_and_the_run_merges(tmp_path, start, merged, who,
                                                                                   outcomes):
    stats, source, lock = merged
    extra = ["--outcomes", str(tmp_path / "o.jsonl")] if outcomes else []
    saved = stats.read_bytes()
    code, out, err = calibrate(source, stats, *extra)   # the same run with no LOCK, for its stdout and its files
    assert (code, err) == (0, "")
    want = files(tmp_path)
    stats.write_bytes(saved)
    if outcomes:
        (tmp_path / "o.jsonl").unlink()
    pid = ended_pid() if who == "ended" else os.getpid()
    lock.write_text(text_of(pid), encoding="ascii")
    assert calibrate(source, stats, OPTION, *extra) == (0, out, warning(lock, pid))
    assert files(tmp_path) == want   # merged as a run that found no LOCK, and no LOCK or ASIDE left
    assert Stats.load(stats).get("t", "vendor/alpha") == (36, 40)
    assert cli._HELD == start


@POSIX
@pytest.mark.parametrize("case", ["running", "other host", "dash", "v1.1001 text", "empty", "folder", "link", "held"])
def test_with_the_option_a_lock_the_check_does_not_name_gets_the_held_line(tmp_path, start, merged, request, case):
    stats, source, lock = merged
    made = None
    if case == "running":
        lock.write_text(text_of(running_pid(request)), encoding="ascii")
    elif case == "other host":
        lock.write_text(text_of(ended_pid(), "other-host"), encoding="ascii")
    elif case == "dash":
        lock.write_text(text_of(ended_pid(), "-"), encoding="ascii")
    elif case == "v1.1001 text":
        lock.write_text(f"{ended_pid()} {'ab' * 8}\n", encoding="ascii")
    elif case == "empty":
        lock.write_bytes(b"")
    elif case == "folder":
        lock.mkdir()
    elif case == "link":
        target = tmp_path / "target.txt"
        target.write_text(text_of(ended_pid()), encoding="ascii")
        lock.symlink_to(target)
    else:
        made = cli._stats_lock(str(stats), None)   # a LOCK a run of this process holds
    before = files(tmp_path)
    try:
        assert calibrate(source, stats, OPTION) == held(stats, lock)
        assert files(tmp_path) == before   # nothing renamed for good, merged or written
    finally:
        if made is not None:
            cli._drop_lock(*made)
    assert cli._HELD == start


@POSIX
def test_a_lock_made_again_by_a_running_process_after_the_read_is_renamed_back(tmp_path, start, merged, request,
                                                                                 monkeypatch):
    stats, source, lock = merged
    pid = ended_pid()
    lock.write_text(text_of(pid), encoding="ascii")
    live = text_of(running_pid(request))
    real = cli._gone_holder
    calls = []
    inode = []

    def reading(path):
        found = real(path)
        calls.append((os.path.basename(path), found))
        if len(calls) == 1:   # another run takes the stale LOCK over and makes its own after this read
            os.unlink(path)
            Path(path).write_text(live, encoding="ascii")
            inode.append(os.stat(path).st_ino)
        return found
    monkeypatch.setattr(cli, "_gone_holder", reading)
    assert calibrate(source, stats, OPTION) == held(stats, lock)
    assert [found for _, found in calls] == [pid, None, None]   # LOCK, then ASIDE, then LOCK again
    assert calls[0][0] == calls[2][0] == "stats.json.lock" and ASIDE.fullmatch(calls[1][0])
    assert lock.read_text(encoding="ascii") == live and os.stat(lock).st_ino == inode[0]   # the same file put back
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl", "b.jsonl", "stats.json", "stats.json.lock"]
    assert Stats.load(stats).get("t", "vendor/alpha") == (0, 0)
    assert cli._HELD == start


@POSIX
def test_a_first_rename_that_fails_gives_the_stale_line_and_no_warning(tmp_path, start, merged, monkeypatch):
    stats, source, lock = merged
    pid = ended_pid()
    lock.write_text(text_of(pid), encoding="ascii")
    before = files(tmp_path)
    real = os.rename

    def renaming(src, dst, *args, **kwargs):
        if os.fspath(src) == str(lock):
            raise PermissionError(errno.EACCES, "Permission denied", os.fspath(src))
        return real(src, dst, *args, **kwargs)
    monkeypatch.setattr(cli.os, "rename", renaming)
    assert calibrate(source, stats, OPTION) == stale(stats, lock, pid)
    assert files(tmp_path) == before
    assert cli._HELD == start


# --- two runs that read one stale LOCK ---------------------------------------------------------------------------

CHILD = """
import os, sys, time
from pathlib import Path
import model_routing.cli as cli
cli.socket.gethostname = lambda: "box-1.example"
sig, mode = Path(sys.argv[1]), sys.argv[2]
def mark(name):
    (sig / name).write_text("", encoding="ascii")
def wait(name):
    end = time.monotonic() + 60
    while not (sig / name).exists():
        if time.monotonic() > end:
            os._exit(9)
        time.sleep(0.005)
real_read = cli._gone_holder
paused = []
def reading(lock):
    found = real_read(lock)
    if mode == "after read" and not paused:   # hold after the stale read, before the rename
        paused.append(lock)
        mark("b-read")
        wait("b-go")
    return found
cli._gone_holder = reading
real_load = cli.load_records
def loading(path):
    mark("b-body")   # hold the body while the other run tries
    wait("b-end")
    return real_load(path)
cli.load_records = loading
sys.exit(cli.main(sys.argv[3:]))
"""


def wait_for(path, child):
    end = time.monotonic() + 60
    while not path.exists():
        if child.poll() is not None:
            pytest.fail(f"the child ended first, exit {child.returncode}: {child.communicate()[1]}")
        if time.monotonic() > end:
            pytest.fail(f"no {path.name} in 60 s")
        time.sleep(0.005)


@POSIX
@pytest.mark.parametrize("order", ["b took it over first", "a renamed it first"])
def test_two_runs_that_read_one_stale_lock_leave_one_merged_run_and_one_refused(tmp_path, start, host, monkeypatch,
                                                                                  request, order):
    data, sig = tmp_path / "data", tmp_path / "sig"
    data.mkdir()
    sig.mkdir()
    stats, lock = data / "stats.json", data / "stats.json.lock"
    assert calibrate(results(data / "b.jsonl", "vendor/beta"), stats)[0] == 0
    ours, theirs = results(data / "a.jsonl", "vendor/alpha"), results(data / "c.jsonl", "vendor/gamma")
    pid = ended_pid()
    lock.write_text(text_of(pid), encoding="ascii")
    mode = "body" if order == "b took it over first" else "after read"
    real = cli._gone_holder
    calls, child = [], []

    def finish():
        for name in ("b-go", "b-end"):
            (sig / name).write_text("", encoding="ascii")
        for c in child:
            if c.poll() is None:
                c.kill()
            c.communicate()
    request.addfinalizer(finish)

    def reading(path):
        found = real(path)
        calls.append(found)
        if len(calls) == 1:   # this run has read the stale LOCK: the other run starts
            child.append(subprocess.Popen(
                [sys.executable, "-c", CHILD, str(sig), mode, "calibrate", "--results", str(theirs), "--stats",
                 str(stats), OPTION], cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
            wait_for(sig / ("b-body" if mode == "body" else "b-read"), child[0])
        elif len(calls) == 2 and mode == "after read":   # ours renamed it aside first: theirs renames now
            (sig / "b-go").write_text("", encoding="ascii")
            wait_for(sig / "b-body", child[0])
        return found
    monkeypatch.setattr(cli, "_gone_holder", reading)
    code, out, err = calibrate(ours, stats, OPTION)
    (sig / "b-end").write_text("", encoding="ascii")
    their_out, their_err = child[0].communicate(timeout=120)
    if mode == "body":   # theirs took it over and holds LOCK: ours moves that live file aside, back, and is refused
        assert (code, out, err) == held(stats, lock)
        assert calls == [pid, None, None]
        assert (child[0].returncode, their_err) == (0, warning(lock, pid))
    else:   # ours took it over, theirs found LOCK gone and made it first: ours is refused after its warning
        assert (code, out, err) == (2, "", warning(lock, pid) + held(stats, lock)[2])
        assert calls == [pid, pid, None]
        assert (child[0].returncode, their_err) == (0, "")
    assert their_out != ""
    merged = Stats.load(stats)
    assert merged.get("t", "vendor/gamma") == (36, 40) and merged.get("t", "vendor/alpha") == (0, 0)
    assert merged.get("t", "vendor/beta") == (36, 40)
    assert sorted(os.listdir(data)) == ["a.jsonl", "b.jsonl", "c.jsonl", "stats.json"]   # no LOCK and no ASIDE
    assert cli._HELD == start


# --- the parser ---------------------------------------------------------------------------------------------------

def test_the_option_is_a_flag_off_by_default():
    parser = cli._build_parser()
    sub = next(a for a in parser._actions if hasattr(a, "choices") and isinstance(a.choices, dict))
    [option] = [a for a in sub.choices["calibrate"]._actions if OPTION in a.option_strings]
    assert (option.option_strings, option.dest, option.default, option.const, option.nargs) == (
        [OPTION], "take_stale_lock", False, True, 0)


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1008 take over (row CAL7, SCOUT iter 960; 10 v1.1002, v1.1007): to v1.1007 a LOCK that v1.1002's stale check, with v1.1007's for the reading run's own ID, names as left by a process of this host that is no longer running refused every later run with the stale line, exit 2, until a person or a job removed it, so a scheduled job whose run was killed, by a memory limit or the loss of its machine say, stalled. From v1.1008 a run given `--take-stale-lock` takes such a LOCK over, with one warning line, and goes on; a LOCK the check does not name, every LOCK of another host or `-` among them, is refused as at v1.1007 (an age the caller states, for those, is row CAL7b).",
    "  - v1.1008 the option: `--take-stale-lock`, a flag, off by default. When the run's `os.open` with `O_EXCL` fails because LOCK exists and the check names LOCK, the run renames LOCK to ASIDE, LOCK's name followed by a dot, 16 hex digits of `os.urandom(8)` and `.stale`, in LOCK's folder, and runs the check on ASIDE. When the check names ASIDE as left by process PID, the run removes ASIDE and writes one line on stderr, `warning: took over LOCK, left by process PID of this host, which is no longer running`; when it does not, the run renames ASIDE back to LOCK. Then, and also when the first rename fails, LOCK gone or the folder one the user may not write say, the run calls v1.1001's `os.open` once more: when it makes LOCK the run goes on as a run that found none, so a merge exits 0 with v1.1007's stdout and removes LOCK as it ends; when LOCK exists again the run gives the held or stale line by the check, exit 2, nothing merged or written, and takes no second LOCK over; and on any other `OSError` or `ValueError` it goes on without a lock, as v1.1001 no lock. A run whose second `os.open` finds LOCK after it took one over writes the warning line and then the error line.",
    "  - v1.1008 two takers: two runs that read one stale LOCK do not both merge. One file is renamed away from LOCK once, so of two runs that rename it the second finds LOCK gone, and each then makes LOCK by `O_EXCL`, which one of them wins; the other gets the held line, as the winner is running. A run that renames a LOCK another run made after the stale text was read moves a live file: the check on ASIDE finds its process running, or, for a text of this process, in `_HELD`, so the run renames it back and is refused with the held line, and the run that made it goes on. This is v1.1002 not chosen's case, a LOCK that a third run made after the stale text was read, which a run that removed LOCK by its name would remove: a taking run removes only ASIDE, a name no other run makes, and only once the check names the file under it.",
    "  - v1.1008 limits: while a live LOCK is aside, between a run's two renames, a run that starts then finds no LOCK and makes one, and the rename back replaces it, as a POSIX rename replaces its target, so two runs hold the stats file at once, v1.1000's loss; that takes a run starting inside that instant, after another run took the stale LOCK over between this run's read and its first rename. A run whose LOCK is aside as it ends removes none, since `_drop_lock` finds no LOCK there, so the rename back leaves a LOCK whose process has ended, which the check then names. A run killed between its first rename and the removal leaves ASIDE, which no run reads and a user may remove, and one killed between the removal and its own `os.open` leaves no LOCK. The option is unsafe where the check reads a live LOCK as stale: two hosts or containers of one host name that share the stats file's volume, each with its own process IDs (v1.1002 not chosen) or giving their runs one ID (v1.1007 limits); there, with the option, a run takes the other's live LOCK over and both merge into the stats file at once, v1.1000's loss, where without it the run is refused (review iter-962 should-fix 3(b)). The remedy is the caller's: a host name for each host or container that shares the volume, or the option left off. On Windows `_gone_holder` returns None, so no LOCK is taken over.",
    "  - v1.1008 earlier words: v1.1001 held's `when LOCK exists the run exits 2`, v1.1001 a lock left's `every later run into that stats file is refused with v1.1001's line until a user removes it` and `calibrate never removes a lock file it did not make`, and v1.1002 not chosen's `calibrate does not remove a stale LOCK itself` hold from v1.1008 for a run without `--take-stale-lock`, and with it for a LOCK the check does not name; v1.1001 code's `_stats_lock(args.stats, args.outcomes)` is `_stats_lock(args.stats, args.outcomes, args.take_stale_lock)` from v1.1008.",
    "  - v1.1008 unchanged: every run without `--take-stale-lock`; with it, every run that finds no LOCK, and every LOCK the check does not name, another host's or `-`, a running process's or one the user may not signal, a text of another form, a folder or a link, which gets the held line with no file renamed for good; the lock text, the stale, held and outcomes lines and the exit codes; `Stats` and its file; every README transcript and evidence file; `model_routing.__all__`; every other command.",
    '  - v1.1008 code: `calibrate`\'s parser (model_routing/cli.py) gains `--take-stale-lock`, `action="store_true"`; `_calibrate_locked` passes `args.take_stale_lock` to `_stats_lock(stats, outcomes, take=False)`, which calls `os.open` in a loop: on `FileExistsError`, when `_gone_holder(lock)` gives a PID, `take` is set and no takeover has run, it calls `_take_lock(lock)`, writes the warning line when that returns a PID and calls `os.open` again; otherwise `_refuse_locked(stats, lock, gone)`, v1.1002\'s two raises as a function of their own, raises the stale line for a PID and the held line for None. `_take_lock(lock)` renames LOCK to ASIDE, returning None when that raises `OSError`, sets `gone` to `_gone_holder(ASIDE)`, removes ASIDE when `gone` is a PID and renames it back when it is None, an `OSError` there ignored, and returns `gone`.',
    "  - v1.1008 tests (tests/test_calibrate_take_stale_v1_1008.py): without the option a LOCK of an ended child and one of the test process's own ID given the stale line, LOCK left; with it, each taken over, exit 0, the warning line on stderr, v1.1007's stdout, the stats file merged as a run that found no LOCK, and no LOCK or ASIDE left, with `--outcomes` too; with it, a running child's LOCK, another host's, `-`'s, a text of another form, an empty file, a folder, a link and a LOCK that `_stats_lock` holds in this process each given the held line with every file unchanged; a LOCK made again by a running process between the read and the rename renamed back, the held line and no warning; a first rename that fails giving the stale line and no warning; two runs in two processes that read one stale LOCK, in both orders of their renames, leaving one merged run, exit 0, and one refused with the held line, exit 2, the stats file holding one run's rows and no LOCK or ASIDE; the parser's flag; and the spec, CHANGELOG and Status lines. tests/test_calibrate_lock_v1_1001.py's pin on `_calibrate_locked`'s body and tests/test_calibrate_workflows.py's set of `calibrate` flags name the option.",
]
LINE = "- v1.1008 (2026-12-17): spec, code and tests (10, row CAL7, SCOUT iter 960). `calibrate --take-stale-lock` takes over a lock file that a process of this host left and that is no longer running, with one warning line on stderr, and merges, exit 0, where v1.1007 refused every run with exit 2 until a person removed the file. Without the option, and with it for a lock of another host or of a running process, every line, exit code and file is v1.1007's."
CLAUSE = 'v1.1008, spec, code and tests: `calibrate --take-stale-lock` takes over a lock file that a process of this host left and that is no longer running, with a warning line, where v1.1007 refused the run with exit 2 (row CAL7)'


def test_design_10_holds_v1_1008_after_v1_1007_under_calibrate():
    # from v1.1009 (row CAL7b) v1.1009's items follow, where v1.603's bullet did
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1007 tests (tests/test_calibrate_own_id_v1_1007.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1009 by age (row CAL7b, row CAL7 split; 10 v1.1008): ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_warning_line_and_the_aside_name_are_the_spec_s():
    [option] = [x for x in ITEMS if x.startswith("  - v1.1008 the option: ")]
    assert "`" + WARNING.format(lock="LOCK", pid="PID") + "`" in option
    assert "LOCK's name followed by a dot, 16 hex digits of `os.urandom(8)` and `.stale`" in option
    text = DESIGN.read_text(encoding="utf-8")
    assert ("`error: " + STALE.format(stats="STATS", lock="LOCK", pid="PID") + "`") in text
    assert ("`error: " + HELD.format(stats="STATS", lock="LOCK") + "`") in text


def test_the_changelog_holds_v1_1008_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1008_and_the_status_line_leads_with_it until v1.1009 (row CAL7b),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1008_and_its_clause_comes_second_in_the_status_line until v1.1012 (row CAL7d),
    # whose clause pushed v1.1007's off, so v1.1008's was the line's last, and
    # test_the_changelog_holds_v1_1008_and_its_clause_ends_the_status_line until v1.1013 (row CAL7e), whose
    # clause pushed v1.1008's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-197] == LINE
    assert changelog[-198].startswith("- v1.1007 (2026-12-17): ")
    assert sum(x.startswith("- v1.1008 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1008, " not in status and "(row CAL7)" not in status  # from v1.1013 (row CAL7e)
    assert "; v1.1007, " not in status and "(row CAL6e)" not in status  # from v1.1012 (row CAL7d)
    assert "; v1.1004, " not in status and "(row STATS1b)" not in status  # from v1.1009 (row CAL7b)
    assert "; v1.1003, " not in status and "(row CAL6b)" not in status  # v1.1008's clause pushed v1.1003's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
