"""DESIGN 10 v1.1009 (row CAL7b, row CAL7 split): `calibrate --stale-lock-after SECONDS` takes over a lock file that
has not been modified for more than SECONDS seconds, whatever host it names, with one warning line, and merges.

To v1.1008 a lock that v1.1002's stale check does not name, one of another host or `-` among them, refused every
later run with the held line, exit 2, until a person removed it. From v1.1009 a run given the option renames an old
lock aside as v1.1008 does, removes the moved file once the age check names it too, makes its own lock by v1.1001's
`O_EXCL` and goes on; a younger lock is refused as at v1.1008, and of two runs that read one old lock one merges and
the other is refused. Committed ahead of the code (v1.1009 red commit).
"""

import contextlib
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
POSIX = pytest.mark.skipif(os.name != "posix", reason="POSIX os.kill(pid, 0) and rename, as v1.1008's tests")
HOST = "box-1.example"
OPTION = "--stale-lock-after"
TAKE = "--take-stale-lock"
AGE = "60"
OLD = 3600   # seconds before now, so older than AGE
STALE = '{stats} is locked by {lock}, left by process {pid} of this host, which is no longer running, so nothing was merged or written; remove {lock} and run again'
HELD = '{stats} is in use by another calibrate run: {lock} exists, so nothing was read or written; run again once that run ends, or remove {lock} if no calibrate run is in flight, since a killed run leaves it'
WARNING = "warning: took over {lock}, left by process {pid} of this host, which is no longer running"
AGED = "warning: took over {lock}, last modified more than {seconds} seconds ago"
USAGE = "error: argument --stale-lock-after: must be an integer >= 1, got {text!r}"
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


def aged(path, seconds=OLD):
    """Set ``path``'s own mtime, a link's and not its target's, ``seconds`` before now (after it, when negative)."""
    when = time.time() - seconds
    os.utime(path, (when, when), follow_symlinks=False)


def stale(stats, lock, pid):
    return (2, "", "error: " + STALE.format(stats=stats, lock=lock, pid=pid) + "\n")


def held(stats, lock):
    return (2, "", "error: " + HELD.format(stats=stats, lock=lock) + "\n")


def warning(lock, pid):
    return WARNING.format(lock=lock, pid=pid) + "\n"


def by_age(lock, seconds=AGE):
    return AGED.format(lock=lock, seconds=seconds) + "\n"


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


# --- without the option: v1.1008's lines -------------------------------------------------------------------------

@POSIX
@pytest.mark.parametrize("case,take", [("other host", False), ("other host", True), ("dash", False), ("dash", True),
                                       ("ended", False)])
def test_without_the_option_an_old_lock_gets_v1_1008_s_line(tmp_path, start, merged, case, take):
    stats, source, lock = merged
    pid = ended_pid()
    lock.write_text(text_of(pid, {"other host": "other-host", "dash": "-", "ended": HOST}[case]), encoding="ascii")
    aged(lock)
    before = files(tmp_path)
    want = stale(stats, lock, pid) if case == "ended" else held(stats, lock)
    assert calibrate(source, stats, *([TAKE] if take else [])) == want
    assert files(tmp_path) == before   # LOCK read and left, nothing merged or written
    assert cli._HELD == start


# --- with the option: an old LOCK taken over ---------------------------------------------------------------------

@POSIX
@pytest.mark.parametrize("outcomes", [False, True])
@pytest.mark.parametrize("case", ["other host", "dash", "ended", "running", "v1.1001 text", "empty"])
def test_with_the_option_an_old_lock_is_taken_over_whatever_it_names_and_the_run_merges(tmp_path, start, merged,
                                                                                          request, case, outcomes):
    stats, source, lock = merged
    extra = ["--outcomes", str(tmp_path / "o.jsonl")] if outcomes else []
    saved = stats.read_bytes()
    code, out, err = calibrate(source, stats, *extra)   # the same run with no LOCK, for its stdout and its files
    assert (code, err) == (0, "")
    want = files(tmp_path)
    stats.write_bytes(saved)
    if outcomes:
        (tmp_path / "o.jsonl").unlink()
    if case == "other host":
        lock.write_text(text_of(ended_pid(), "other-host"), encoding="ascii")
    elif case == "dash":
        lock.write_text(text_of(ended_pid(), "-"), encoding="ascii")
    elif case == "ended":   # v1.1002's check names it, but --take-stale-lock is not given
        lock.write_text(text_of(ended_pid()), encoding="ascii")
    elif case == "running":   # v1.1009 a live run's LOCK: a run longer than SECONDS loses its LOCK
        lock.write_text(text_of(running_pid(request)), encoding="ascii")
    elif case == "v1.1001 text":
        lock.write_text(f"{ended_pid()} {'ab' * 8}\n", encoding="ascii")
    else:
        lock.write_bytes(b"")
    aged(lock)
    assert calibrate(source, stats, OPTION, AGE, *extra) == (0, out, by_age(lock))
    assert files(tmp_path) == want   # merged as a run that found no LOCK, and no LOCK or ASIDE left
    assert Stats.load(stats).get("t", "vendor/alpha") == (36, 40)
    assert cli._HELD == start


@POSIX
@pytest.mark.parametrize("case", ["ended", "other host"])
def test_with_both_options_v1_1008_s_check_goes_first(tmp_path, start, merged, case):
    stats, source, lock = merged
    saved = stats.read_bytes()
    code, out, err = calibrate(source, stats)
    assert (code, err) == (0, "")
    want = files(tmp_path)
    stats.write_bytes(saved)
    pid = ended_pid()
    lock.write_text(text_of(pid, HOST if case == "ended" else "other-host"), encoding="ascii")
    aged(lock)
    line = warning(lock, pid) if case == "ended" else by_age(lock)
    assert calibrate(source, stats, TAKE, OPTION, AGE) == (0, out, line)
    assert files(tmp_path) == want
    assert cli._HELD == start


# --- with the option: refused as at v1.1008 ------------------------------------------------------------------------

@POSIX
@pytest.mark.parametrize("case", ["other host now", "other host 30 s", "other host ahead", "ended now", "folder",
                                  "link"])
def test_with_the_option_a_younger_lock_a_folder_or_a_link_gets_v1_1008_s_line(tmp_path, start, merged, case):
    stats, source, lock = merged
    pid = ended_pid()
    want = held(stats, lock)
    if case == "other host now":
        lock.write_text(text_of(pid, "other-host"), encoding="ascii")
    elif case == "other host 30 s":
        lock.write_text(text_of(pid, "other-host"), encoding="ascii")
        aged(lock, 30)
    elif case == "other host ahead":   # an mtime ahead of the run's clock is younger than any age
        lock.write_text(text_of(pid, "other-host"), encoding="ascii")
        aged(lock, -OLD)
    elif case == "ended now":
        lock.write_text(text_of(pid), encoding="ascii")
        want = stale(stats, lock, pid)
    elif case == "folder":
        lock.mkdir()
        aged(lock)
    else:
        target = tmp_path / "target.txt"
        target.write_text(text_of(pid, "other-host"), encoding="ascii")
        aged(target)
        lock.symlink_to(target)
        aged(lock)
    before = files(tmp_path)
    assert calibrate(source, stats, OPTION, AGE) == want
    assert files(tmp_path) == before   # nothing renamed for good, merged or written
    assert cli._HELD == start


@POSIX
def test_a_lock_made_again_after_the_read_is_renamed_back(tmp_path, start, merged, request, monkeypatch):
    stats, source, lock = merged
    lock.write_text(text_of(ended_pid(), "other-host"), encoding="ascii")
    aged(lock)
    live = text_of(running_pid(request))
    real = cli._lock_older
    calls, inode = [], []

    def reading(path, after):
        found = real(path, after)
        calls.append((os.path.basename(path), after, found))
        if len(calls) == 1:   # another run takes the old LOCK over and makes its own after this read
            os.unlink(path)
            Path(path).write_text(live, encoding="ascii")
            inode.append(os.stat(path).st_ino)
        return found
    monkeypatch.setattr(cli, "_lock_older", reading)
    assert calibrate(source, stats, OPTION, AGE) == held(stats, lock)
    assert [(after, bool(found)) for _, after, found in calls] == [(60, True), (60, False)]   # LOCK, then ASIDE
    assert calls[0][0] == "stats.json.lock" and ASIDE.fullmatch(calls[1][0])
    assert lock.read_text(encoding="ascii") == live and os.stat(lock).st_ino == inode[0]   # the same file put back
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl", "b.jsonl", "stats.json", "stats.json.lock"]
    assert Stats.load(stats).get("t", "vendor/alpha") == (0, 0)
    assert cli._HELD == start


@POSIX
@pytest.mark.parametrize("check", ["v1.1008's", "age"])
def test_the_window_a_lock_made_while_a_live_one_is_aside_is_replaced_by_the_rename_back(tmp_path, start, merged,
                                                                                          request, monkeypatch, check):
    # review iter-963 nit 1: v1.1008 limits' loss, driven. Between this run's read of the stale or old LOCK and its
    # first rename another run takes it over and makes its own (taken); this run moves that live file aside, a third
    # run then makes LOCK (third), and the rename back replaces it, so the third run's LOCK is lost
    stats, source, lock = merged
    if check == "age":
        lock.write_text(text_of(ended_pid(), "other-host"), encoding="ascii")
        aged(lock)
        options = [OPTION, AGE]
    else:
        lock.write_text(text_of(ended_pid()), encoding="ascii")
        options = [TAKE]
    taken, third = text_of(running_pid(request)), text_of(running_pid(request))
    real = os.rename
    moved = []

    def renaming(src, dst, *args, **kwargs):
        if os.fspath(src) == str(lock) and not moved:
            os.unlink(lock)
            lock.write_text(taken, encoding="ascii")
            real(src, dst, *args, **kwargs)
            moved.append(os.fspath(dst))
            lock.write_text(third, encoding="ascii")
            return None
        return real(src, dst, *args, **kwargs)
    monkeypatch.setattr(cli.os, "rename", renaming)
    assert calibrate(source, stats, *options) == held(stats, lock)
    assert len(moved) == 1 and ASIDE.fullmatch(os.path.basename(moved[0]))
    assert lock.read_text(encoding="ascii") == taken   # the third run's LOCK replaced: v1.1008 limits' loss
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl", "b.jsonl", "stats.json", "stats.json.lock"]
    assert Stats.load(stats).get("t", "vendor/alpha") == (0, 0)
    assert cli._HELD == start


# --- two runs that read one old LOCK -----------------------------------------------------------------------------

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
real_old = cli._lock_older
paused = []
def reading(lock, after):
    found = real_old(lock, after)
    if mode == "after read" and not paused:   # hold after the age read, before the rename
        paused.append(lock)
        mark("b-read")
        wait("b-go")
    return found
cli._lock_older = reading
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
def test_two_runs_that_read_one_old_lock_leave_one_merged_run_and_one_refused(tmp_path, start, host, monkeypatch,
                                                                               request, order):
    data, sig = tmp_path / "data", tmp_path / "sig"
    data.mkdir()
    sig.mkdir()
    stats, lock = data / "stats.json", data / "stats.json.lock"
    assert calibrate(results(data / "b.jsonl", "vendor/beta"), stats)[0] == 0
    ours, theirs = results(data / "a.jsonl", "vendor/alpha"), results(data / "c.jsonl", "vendor/gamma")
    lock.write_text(text_of(ended_pid(), "other-host"), encoding="ascii")
    aged(lock)
    mode = "body" if order == "b took it over first" else "after read"
    real = cli._lock_older
    calls, child = [], []

    def finish():
        for name in ("b-go", "b-end"):
            (sig / name).write_text("", encoding="ascii")
        for c in child:
            if c.poll() is None:
                c.kill()
            c.communicate()
    request.addfinalizer(finish)

    def reading(path, after):
        found = real(path, after)
        calls.append(bool(found))
        if len(calls) == 1:   # this run has read the old LOCK: the other run starts
            child.append(subprocess.Popen(
                [sys.executable, "-c", CHILD, str(sig), mode, "calibrate", "--results", str(theirs), "--stats",
                 str(stats), OPTION, AGE], cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
            wait_for(sig / ("b-body" if mode == "body" else "b-read"), child[0])
        elif len(calls) == 2 and mode == "after read":   # ours renamed it aside first: theirs renames now
            (sig / "b-go").write_text("", encoding="ascii")
            wait_for(sig / "b-body", child[0])
        return found
    monkeypatch.setattr(cli, "_lock_older", reading)
    code, out, err = calibrate(ours, stats, OPTION, AGE)
    (sig / "b-end").write_text("", encoding="ascii")
    their_out, their_err = child[0].communicate(timeout=120)
    if mode == "body":   # theirs took it over and holds LOCK: ours moves that young file aside, back, and is refused
        assert (code, out, err) == held(stats, lock)
        assert calls == [True, False]
        assert (child[0].returncode, their_err) == (0, by_age(lock))
    else:   # ours took it over, theirs found LOCK gone and made it first: ours is refused after its warning
        assert (code, out, err) == (2, "", by_age(lock) + held(stats, lock)[2])
        assert calls == [True, True]
        assert (child[0].returncode, their_err) == (0, "")
    assert their_out != ""
    both = Stats.load(stats)
    assert both.get("t", "vendor/gamma") == (36, 40) and both.get("t", "vendor/alpha") == (0, 0)
    assert both.get("t", "vendor/beta") == (36, 40)
    assert sorted(os.listdir(data)) == ["a.jsonl", "b.jsonl", "c.jsonl", "stats.json"]   # no LOCK and no ASIDE
    assert cli._HELD == start


# --- the parser ---------------------------------------------------------------------------------------------------

def test_the_option_takes_a_whole_number_of_seconds_off_by_default():
    parser = cli._build_parser()
    sub = next(a for a in parser._actions if hasattr(a, "choices") and isinstance(a.choices, dict))
    [option] = [a for a in sub.choices["calibrate"]._actions if OPTION in a.option_strings]
    assert (option.option_strings, option.dest, option.default, option.metavar, option.type) == (
        [OPTION], "stale_lock_after", None, "SECONDS", cli._lock_age)
    assert parser.parse_args(["calibrate", "--results", "r", "--stats", "s", OPTION, "60"]).stale_lock_after == 60
    assert parser.parse_args(["calibrate", "--results", "r", "--stats", "s"]).stale_lock_after is None


@pytest.mark.parametrize("text", ["0", "-1", "1.5", "sixty", ""])
def test_any_other_value_is_a_usage_error(tmp_path, capsys, text):
    # _Parser.error raises _BadInput, which main turns into exit 2 (no SystemExit is raised; review iter-964 nit 2)
    assert main(["calibrate", "--results", str(tmp_path / "r.jsonl"), "--stats", str(tmp_path / "s.json"), OPTION,
                 text]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err.rstrip("\n").split("\n")[-1].endswith(USAGE.format(text=text))
    assert os.listdir(tmp_path) == []


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1009 by age (row CAL7b, row CAL7 split; 10 v1.1008): to v1.1008 a LOCK that v1.1002's stale check does not name, every LOCK of another host or `-` among them, refused every later run with the held line, exit 2, `--take-stale-lock` or not, until a person or a job removed it, so a job given a new host name on each run, or one whose LOCK another host left on a shared volume, stalled. From v1.1009 a run given `--stale-lock-after SECONDS` takes over a LOCK that has not been modified for more than SECONDS seconds, whatever its text names, with one warning line, and goes on; a younger LOCK is refused as at v1.1008.",
    "  - v1.1009 the option: `--stale-lock-after SECONDS`, a whole number of seconds, 1 or more, off by default; any other value, `0`, `-1` or `1.5` say, is a usage error, exit 2, with argparse's line `argument --stale-lock-after: must be an integer >= 1, got 'TEXT'`. The age check names a path that `os.lstat` gives as a regular file whose `st_mtime` is more than SECONDS seconds before the run's clock, `datetime.now(timezone.utc).timestamp()`, at the check; a folder, a link or an `OSError` it does not name. When the run's `os.open` with `O_EXCL` fails because LOCK exists, no LOCK has been taken over, v1.1008's takeover does not run (it runs first, for a LOCK v1.1002's check names when `--take-stale-lock` is given), and the age check names LOCK, the run renames LOCK to ASIDE, v1.1008's name, and runs the age check on ASIDE, which keeps LOCK's mtime through the rename. When it names ASIDE the run removes ASIDE and writes one line on stderr, `warning: took over LOCK, last modified more than SECONDS seconds ago`; when it does not, the run renames ASIDE back to LOCK. Then, as after v1.1008's takeover, the run calls `os.open` once more with v1.1008's outcomes and takes no second LOCK over. A LOCK the age check does not name gets the held or stale line by v1.1002's check, exit 2, as at v1.1008.",
    "  - v1.1009 a live run's LOCK: `calibrate` does not refresh its LOCK's mtime while it runs, so the age check tells a LOCK a killed run left from a live run's only by the age the caller states, which must be above the longest `calibrate` run into that stats file plus the largest gap between the clocks of the hosts that share its volume, since the mtime is set by the clock of the host or file server that made the file. A run that lasts longer than SECONDS has its live LOCK taken over by a later run with the option, and both merge into the stats file at once, v1.1000's loss. A refresh, a thread that sets LOCK's mtime every few seconds while the run holds it, is not in this version: it adds a thread to every `calibrate` run, and a scheduled job knows its runs' longest time, so an age above it serves; a job whose runs have no such bound leaves the option off. A LOCK whose mtime is ahead of the run's clock is younger than any age, so it is refused.",
    "  - v1.1009 two takers: as at v1.1008, two runs that read one old LOCK do not both merge: one renames it away, the other's rename finds LOCK gone, and of their two `os.open` calls one makes LOCK and the other gets the held line. A run that renames a LOCK another run made after the old one was read moves a file the age check does not name, since it was made since, so the run renames it back and is refused with the held line. v1.1008 limits' window, a live LOCK aside while a run that starts then makes LOCK, which the rename back replaces, holds for the age check too, and from v1.1009 a test drives it for both checks (review iter-963 nit 1).",
    "  - v1.1009 limits: the option is unsafe wherever a run outlasts SECONDS, or one host's clock runs behind another's by more than the margin the caller left, and there a run takes a live LOCK over, v1.1000's loss; the remedy is the caller's, an age above the longest run plus the clocks' gap, or the option left off. A LOCK whose mtime a user or a tool set back is taken over as old. On Windows the age check runs as on POSIX, while v1.1008's check names no LOCK there.",
    "  - v1.1009 earlier words: v1.1008 take over's `a LOCK the check does not name, every LOCK of another host or `-` among them, is refused as at v1.1007` and v1.1008 unchanged's `every LOCK the check does not name ... which gets the held line with no file renamed for good` hold from v1.1009 for a run without `--stale-lock-after`, and with it for a LOCK the age check does not name either; v1.1008 code's `_stats_lock(args.stats, args.outcomes, args.take_stale_lock)` is `_stats_lock(args.stats, args.outcomes, args.take_stale_lock, args.stale_lock_after)` from v1.1009.",
    "  - v1.1009 unchanged: every run without `--stale-lock-after`, `--take-stale-lock`'s among them; with it, every run that finds no LOCK and every LOCK the age check does not name, a younger one, a folder or a link, which gets v1.1008's line with no file renamed for good; v1.1008's takeover of a LOCK v1.1002's check names when both options are given; the lock text, the stale, held and outcomes lines, v1.1008's warning line and the exit codes; `Stats` and its file; every README transcript and evidence file; `model_routing.__all__`; every other command.",
    '  - v1.1009 code: `calibrate`\'s parser (model_routing/cli.py) gains `--stale-lock-after`, `type=_lock_age`, `default=None`, `metavar="SECONDS"`, where `_lock_age` gives the integer or raises the usage error; `_calibrate_locked` passes `args.stale_lock_after` to `_stats_lock(stats, outcomes, take=False, after=None)`, whose loop, on `FileExistsError`, when no takeover has run, v1.1008\'s does not run, `after` is set and `_lock_older(lock, after)` is true, calls `_take_lock(lock, after)`, writes the age warning line when that returns a value and calls `os.open` again. `_lock_older(path, after)` is the age check, false on an `OSError` or `ValueError`; `_take_lock(lock, after=None)` runs it on ASIDE in place of `_gone_holder` when `after` is set and then returns `after` when it names ASIDE, else None.',
    "  - v1.1009 tests (tests/test_calibrate_stale_age_v1_1009.py): without the option, with `--take-stale-lock` and without it, an old LOCK of another host, of `-` and of an ended process of this host given v1.1008's lines with every file unchanged; with it, an old LOCK of another host, of `-`, of an ended process of this host, of a text of another form and an empty one each taken over, exit 0, the age warning line, the stdout and files of a run that found no LOCK and no LOCK or ASIDE left, with `--outcomes` too; with both options a LOCK v1.1002's check names given v1.1008's warning line and an old LOCK of another host the age line; with it, a younger LOCK of another host and of an ended process of this host, an old folder and an old link given the held or stale line with every file unchanged; a LOCK made again after the read renamed back, the held line and no warning; the window, a LOCK made while a live LOCK is aside replaced by the rename back, for both checks; two runs in two processes that read one old LOCK, in both orders of their renames, leaving one merged run and one refused with the held line; the parser's option and its usage errors; and the spec, CHANGELOG and Status lines. tests/test_calibrate_lock_v1_1001.py's pin on `_calibrate_locked`'s body and tests/test_calibrate_workflows.py's set of `calibrate` flags name the option.",
]
LINE = "- v1.1009 (2026-12-17): spec, code and tests (10, row CAL7b, row CAL7 split). `calibrate --stale-lock-after SECONDS` takes over a lock file that has not been modified for more than SECONDS seconds, whatever host it names, with one warning line on stderr, and merges, exit 0, where v1.1008 refused a lock of another host with exit 2 until a person removed it. Without the option, and with it for a younger lock, every line, exit code and file is v1.1008's."
CLAUSE = 'v1.1009, spec, code and tests: `calibrate --stale-lock-after SECONDS` takes over a lock file unmodified for more than SECONDS seconds, whatever host it names, with a warning line, where v1.1008 refused one of another host with exit 2 (row CAL7b)'


def test_design_10_holds_v1_1009_after_v1_1008_under_calibrate():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1008 tests (tests/test_calibrate_take_stale_v1_1008.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1012 (row CAL7d) v1.1012's items follow, where v1.603's `promote` bullet did
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1012 margin (row CAL7d, review iter-964 should-fix 1; 10 v1.1009): ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_warning_and_usage_lines_are_the_spec_s():
    [option] = [x for x in ITEMS if x.startswith("  - v1.1009 the option: ")]
    assert "`" + AGED.format(lock="LOCK", seconds="SECONDS") + "`" in option
    assert "`" + USAGE.format(text="TEXT")[len("error: "):] + "`" in option
    assert "`datetime.now(timezone.utc).timestamp()`" in option and "`st_mtime`" in option
    text = DESIGN.read_text(encoding="utf-8")
    assert ("`" + WARNING.format(lock="LOCK", pid="PID") + "`") in text
    assert ("`error: " + HELD.format(stats="STATS", lock="LOCK") + "`") in text


def test_the_changelog_holds_v1_1009_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1009_and_the_status_line_leads_with_it until v1.1010 (row CAL7c),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1009_and_its_clause_comes_second_in_the_status_line until v1.1013 (row CAL7e),
    # whose clause pushed v1.1008's off, so v1.1009's was the line's last, and
    # test_the_changelog_holds_v1_1009_and_its_clause_ends_the_status_line until v1.1014 (row CAL8b), whose
    # clause pushed v1.1009's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-196] == LINE
    assert changelog[-197].startswith("- v1.1008 (2026-12-17): ")
    assert sum(x.startswith("- v1.1009 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1009, " not in status and "(row CAL7b)" not in status  # from v1.1014 (row CAL8b)
    assert "; v1.1008, " not in status and "(row CAL7)" not in status  # from v1.1013 (row CAL7e)
    assert "; v1.1004, " not in status and "(row STATS1b)" not in status  # v1.1009's clause pushed v1.1004's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
