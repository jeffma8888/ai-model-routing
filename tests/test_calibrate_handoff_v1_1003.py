"""DESIGN 10 v1.1003 (row CAL6b, review iter-955 should-fix 1): a SIGTERM while `calibrate` makes its lock file,
hands it to the run or removes it ends the run by SIGTERM with the lock file removed.

At v1.1002 `_on_sigterm` raised `_Stopped` at once, so a SIGTERM just after `os.open` made the lock file, just after
`_stats_lock` returned and before the run stored what it returned, or while `_drop_lock` ran after the body, ended the
run with the lock file left, and every later run into the stats file was refused. From v1.1003 a SIGTERM while
`_stats_lock` runs and its result is stored is held by `_TermHeld` and raised once the lock is stored, and the run's
`except _Stopped` removes the lock again. The test of a lock another run holds passes at v1.1002 too; the others fail
there. Committed ahead of the code (v1.1003 red commit). From row CAL6c (review iter-956 should-fix 1, test only), a
lock file another run makes between the run's two removals, in a new inode or in the same one with other text, is
left as it is by the second, and the stats file is loaded to check both runs' trials (nit 1). From v1.1038 (row
CAL6d, review iter-958 should-fix 2 and nit 1, test and docs) a third case makes the lock again in a new inode
holding the run's own text, so only `_drop_lock`'s inode comparison leaves it, and the wrapper takes the other
run's text from `OTHER`.
"""

import contextlib
import io
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main
from model_routing.stats import Stats

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
POSIX = pytest.mark.skipif(os.name != "posix", reason="POSIX signals")


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def results(path, model):
    """40 rows of task ``t`` for ``model``, 36 correct, as v1.1002's tests write them."""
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


def child(script, source, stats, *head):
    """``calibrate`` in a child process that runs ``script``'s wrapper, ``head`` before the command, with a bound on
    its time."""
    return subprocess.run([sys.executable, "-c", script, *head, "calibrate", "--results", str(source), "--stats",
                           str(stats)], cwd=str(ROOT), capture_output=True, timeout=60)


@pytest.fixture
def default_sigterm():
    """SIGTERM's handler is ``signal.SIG_DFL`` for the test and what it was after it."""
    old = signal.signal(signal.SIGTERM, signal.SIG_DFL)
    yield
    if old is not None:
        signal.signal(signal.SIGTERM, old)


AT_OPEN = """
import os, signal, sys
import model_routing.cli as cli
real = os.open
def opened(path, flags, *args, **kwargs):
    fd = real(path, flags, *args, **kwargs)
    if str(path).endswith(".lock") and flags & os.O_EXCL:
        signal.raise_signal(signal.SIGTERM)   # just after os.open makes LOCK
    return fd
os.open = opened
sys.exit(cli.main(sys.argv[1:]))
"""

AT_RETURN = """
import signal, sys
import model_routing.cli as cli
real = cli._stats_lock
def handed(*args):
    got = real(*args)
    signal.raise_signal(signal.SIGTERM)   # review iter-955 should-fix 1: just after _stats_lock returns
    return got
cli._stats_lock = handed
sys.exit(cli.main(sys.argv[1:]))
"""

AT_DROP = """
import signal, sys
import model_routing.cli as cli
real = cli._drop_lock
def dropping(*args):
    signal.raise_signal(signal.SIGTERM)   # as _drop_lock starts, the body ended
    return real(*args)
cli._drop_lock = dropping
sys.exit(cli.main(sys.argv[1:]))
"""

AT_UNLINK = """
import os, signal, sys
import model_routing.cli as cli
real = os.unlink
def unlinking(path, *args, **kwargs):
    if str(path).endswith(".lock"):
        signal.raise_signal(signal.SIGTERM)   # just before _drop_lock's os.unlink
    return real(path, *args, **kwargs)
os.unlink = unlinking
sys.exit(cli.main(sys.argv[1:]))
"""

AT_READ = """
import signal, sys
import model_routing.cli as cli
real = cli._gone_holder
def reading(lock):
    signal.raise_signal(signal.SIGTERM)   # while _stats_lock reads a LOCK another run holds
    return real(lock)
cli._gone_holder = reading
sys.exit(cli.main(sys.argv[1:]))
"""

OTHER = b"4242 " + b"cd" * 8 + b" -\n"   # another run's lock text

# review iter-958 nit 1: the wrapper takes the other run's text from OTHER, its one definition
AGAIN = """
import os, signal, sys
import model_routing.cli as cli
how = sys.argv.pop(1)
real = cli._drop_lock
other = OTHER_TEXT
calls = []
def dropping(lock, made, text):
    calls.append(lock)
    os.write(2, b"drop %d\\n" % len(calls))
    if len(calls) > 1:
        return real(lock, made, text)
    put = text if how == "new inode, own text" else other   # row CAL6d: the bytes the run wrote, its third argument
    if how.startswith("new inode"):
        old = os.open(lock, os.O_RDONLY)   # holds the run's inode, so the lock made again gets another one
        real(lock, made, text)
        fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)   # as _stats_lock makes a lock
        os.write(fd, put)
        os.close(fd)
        os.close(old)
    else:
        os.link(lock, lock + ".held")   # holds the run's inode under another name
        real(lock, made, text)
        with open(lock + ".held", "r+b") as handle:   # other text in that inode
            handle.write(other)
            handle.truncate()
        os.rename(lock + ".held", lock)
    now = os.lstat(lock)
    os.write(2, b"same inode\\n" if (now.st_dev, now.st_ino) == made else b"new inode\\n")
    os.write(2, put)   # the bytes the lock made again holds, so the test can compare them
    signal.raise_signal(signal.SIGTERM)   # review iter-956 should-fix 1: after the first removal, before it returns
cli._drop_lock = dropping
sys.exit(cli.main(sys.argv[1:]))
""".replace("OTHER_TEXT", repr(OTHER))


@POSIX
@pytest.mark.parametrize("script", [AT_OPEN, AT_RETURN], ids=["just after os.open", "just after _stats_lock returns"])
def test_a_sigterm_while_the_lock_is_made_and_handed_over_ends_the_run_with_no_lock(tmp_path, script):
    stats = tmp_path / "stats.json"
    assert calibrate(results(tmp_path / "b.jsonl", "vendor/beta"), stats)[0] == 0
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    before = files(tmp_path)
    got = child(script, source, stats)
    assert (got.returncode, got.stdout, got.stderr) == (-signal.SIGTERM, b"", b"")
    assert files(tmp_path) == before   # no lock file, and the stats file's bytes as they were


@POSIX
@pytest.mark.parametrize("script", [AT_DROP, AT_UNLINK], ids=["as _drop_lock starts", "just before os.unlink"])
def test_a_sigterm_while_the_lock_is_removed_ends_the_run_with_no_lock(tmp_path, script):
    stats = tmp_path / "stats.json"
    assert calibrate(results(tmp_path / "b.jsonl", "vendor/beta"), stats)[0] == 0
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    got = child(script, source, stats)
    assert (got.returncode, got.stderr) == (-signal.SIGTERM, b"")
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl", "b.jsonl", "stats.json"]   # no lock file and no new file
    merged = Stats.load(stats)   # review iter-956 nit 1: the body saved both runs' trials before the stop
    assert merged.get("t", "vendor/alpha") == (36, 40) and merged.get("t", "vendor/beta") == (36, 40)
    assert len(merged.results_sha256()) == 2
    code, out, err = calibrate(results(tmp_path / "c.jsonl", "vendor/gamma"), stats)
    assert (code, err) == (0, "")   # a later run into the stats file is not refused


@POSIX
@pytest.mark.parametrize("how", ["new inode", "same inode", "new inode, own text"])
def test_a_lock_another_run_makes_between_the_two_removals_is_left_by_the_second(tmp_path, how):
    # review iter-956 should-fix 1: the first _drop_lock removes the run's lock, another run's is made at once, in
    # a new inode or in the run's freed one (as ext4 may give it) with other text, and a SIGTERM before that call
    # returns makes except _Stopped call _drop_lock again, which must leave the other run's lock. From v1.1038
    # (row CAL6d, review iter-958 should-fix 2) the lock made again in a new inode may hold the run's own text,
    # the bytes _drop_lock's byte check passes, so only its (st_dev, st_ino) comparison leaves that lock
    stats, lock = tmp_path / "stats.json", tmp_path / "stats.json.lock"
    assert calibrate(results(tmp_path / "b.jsonl", "vendor/beta"), stats)[0] == 0
    got = child(AGAIN, results(tmp_path / "a.jsonl", "vendor/alpha"), stats, how)
    assert got.returncode == -signal.SIGTERM
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl", "b.jsonl", "stats.json", "stats.json.lock"]
    left = lock.read_bytes()   # the wrapper writes on stderr the bytes it put in the lock made again
    assert got.stderr == b"drop 1\n" + how.split(",")[0].encode("ascii") + b"\n" + left + b"drop 2\n"
    if how == "new inode, own text":   # the run's own text, as _stats_lock wrote it, left byte for byte
        assert left != OTHER and re.fullmatch(rb"[0-9]+ [0-9a-f]{16} [^\n]+\n", left)
    else:
        assert left == OTHER   # the other run's lock, byte for byte
    merged = Stats.load(stats)   # the body saved both runs' trials before the stop
    assert merged.get("t", "vendor/alpha") == (36, 40) and merged.get("t", "vendor/beta") == (36, 40)
    assert len(merged.results_sha256()) == 2


@POSIX
def test_a_sigterm_while_another_run_s_lock_is_read_ends_the_run_and_leaves_that_lock(tmp_path):
    stats, lock = tmp_path / "stats.json", tmp_path / "stats.json.lock"
    assert calibrate(results(tmp_path / "b.jsonl", "vendor/beta"), stats)[0] == 0
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    lock.write_text(f"{os.getpid()} {'ab' * 8} -\n", encoding="ascii")   # a running process's: the held line's case
    before = files(tmp_path)
    got = child(AT_READ, source, stats)
    assert (got.returncode, got.stdout, got.stderr) == (-signal.SIGTERM, b"", b"")   # not the held line
    assert files(tmp_path) == before   # that lock left, nothing created or changed


def test_term_held_holds_a_sigterm_on_sigterm_gets_and_raises_stopped_at_its_end(default_sigterm):
    signal.signal(signal.SIGTERM, cli._on_sigterm)
    ran = []
    with pytest.raises(cli._Stopped):
        with cli._TermHeld(True):
            assert cli._TermHeld.holding is True
            signal.raise_signal(signal.SIGTERM)   # _on_sigterm notes it and returns
            ran.append(cli._TermHeld.came)
    assert ran == [True]   # the body ran on after the SIGTERM
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_IGN   # set by _on_sigterm, as at v1.1002
    assert (cli._TermHeld.holding, cli._TermHeld.came) == (False, False)


def test_term_held_with_no_sigterm_raises_nothing_and_off_holds_none(default_sigterm):
    signal.signal(signal.SIGTERM, cli._on_sigterm)
    with cli._TermHeld(True):
        assert cli._TermHeld.holding is True
    assert (cli._TermHeld.holding, cli._TermHeld.came) == (False, False)
    assert signal.getsignal(signal.SIGTERM) is cli._on_sigterm
    with cli._TermHeld(False):
        assert cli._TermHeld.holding is False
        with pytest.raises(cli._Stopped):
            signal.raise_signal(signal.SIGTERM)   # not held: raised at once, as at v1.1002
    assert (cli._TermHeld.holding, cli._TermHeld.came) == (False, False)
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_IGN


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1003 hand-off (row CAL6b, review iter-955 should-fix 1; 10 v1.1002): at v1.1002 a SIGTERM that `_on_sigterm` turned into `_Stopped` left LOCK in the three instants its SIGTERM item names, after `os.open` made LOCK and before the `try` of `_stats_lock` was entered, after that `try` had ended and before the `try` of `_calibrate_locked` that removes LOCK was entered, and while `_drop_lock` ran after the body had ended, since `_Stopped` then passed no `finally` that removes LOCK, or cut that removal short. By the review's probe, a SIGTERM raised by a line trace at the return of `_stats_lock` ended the run by SIGTERM with LOCK left, so every later run into that stats file was refused with v1.1001's held line until a user removed it. From v1.1003 a SIGTERM in any of the three ends the run by SIGTERM with LOCK removed.",
    "  - v1.1003 held: while `_stats_lock` runs, from before it reads any file until what it returns is stored in the run's `lock`, a SIGTERM that `_on_sigterm` gets is held: the handler sets `signal.SIG_IGN`, as at v1.1002, notes the signal and returns, so `_stats_lock` and the store go on. Once the store is done, or `_stats_lock` has raised, the run raises `_Stopped`, so it removes the LOCK it made and ends by SIGTERM as at v1.1002, and a run that would have given v1.1001's held or outcomes line or v1.1002's stale line, whose LOCK is another run's or none, gives no line and ends by SIGTERM with no file created or changed. The hold lasts the few system calls `_stats_lock` makes on STATS's folder, the links at the end of STATS read, LOCK made or read and its text written, so a SIGTERM while one of them waits, on a network volume say, takes effect when it returns. A SIGTERM before the hold, just after the handler is set, ends the run by SIGTERM with no LOCK made, as at v1.1002.",
    "  - v1.1003 removal: the run removes LOCK in the `finally` of the `try` that holds `_stats_lock` and the body, before it sets `signal.SIG_DFL` back, and its `except _Stopped` calls `_drop_lock` again, when `lock` is not None, before it ends the process, so a SIGTERM after the body has ended, before or while the first `_drop_lock` runs, ends the run by SIGTERM with LOCK removed, the stats file as the body saved it. The second call is safe: after a stop that cut the `finally` short, in or after its `_drop_lock` and before it set `signal.SIG_DFL` back, SIGTERM is still ignored, since `_on_sigterm` set `signal.SIG_IGN` before it raised `_Stopped`, so no second one comes and that call runs to its end; after a held stop or a stop in the body the `finally` has run whole, removing LOCK and setting `signal.SIG_DFL` back, so a SIGTERM while the second call runs ends the process by its default action, the end the run was to reach, with LOCK already removed (v1.1005). Either way `_drop_lock` removes only the file the run made, by v1.1001's rule, so a LOCK the first call removed, or one a later run made again between the two, is left as it is.",  # restated in place at v1.1005 (row DOC112)
    '  - v1.1003 not chosen: a list that `_stats_lock` appends LOCK to inside its own `try`, as the row sketched, still leaves the instant between `os.open` and the append, which the hold closes. `signal.pthread_sigmask`, which Windows lacks, blocks SIGTERM on the calling thread only, so in a process with other threads one of them may take a SIGTERM sent to the process, and Python then runs the handler on the main thread at its next check, inside the instant it was to close.',
    "  - v1.1003 unchanged: a `KeyboardInterrupt` is not held, so one in the instant after `os.open` makes LOCK and before the `try` of `_stats_lock` is entered, after `_stats_lock` returns and before what it returns is stored, or during the removal still leaves LOCK, as v1.1001 says, and so does a SIGTERM while a handler the caller set is SIGTERM's, or off the main thread, as v1.1002 says, since only `_on_sigterm` is held and only `_Stopped` removes LOCK again. Every run that gets no SIGTERM, so every README transcript, evidence file and v1.1002 test but the pin of `_calibrate_locked`'s body, with v1.1002's stdout, stderr, exit codes, lock text and stats file bytes; `Stats` and its file; `model_routing.__all__`; every other command.",
    "  - v1.1003 code: `_calibrate_locked(args)` (model_routing/cli.py) sets `caught` to False and `lock` to None and then, in a `try` whose `except _Stopped` calls `_drop_lock(*lock)` when `lock` is not None, sets `signal.SIG_DFL` and calls `signal.raise_signal(signal.SIGTERM)`, runs `caught = _catch_sigterm()`, `lock = _stats_lock(args.stats, args.outcomes)` inside `with _TermHeld(caught):`, and `return _cmd_calibrate(args)`, in a `try` whose `finally` calls `_drop_lock(*lock)` when `lock` is not None and then sets `signal.SIG_DFL` when `caught` is True. `_TermHeld(on)` is a context manager whose class attributes `holding` and `came` are False outside it; when `on` is True its `__enter__` sets `came` to False and `holding` to True, and its `__exit__` sets `holding` to False and, when `came` is True, sets `came` to False and raises `_Stopped`; when `on` is False it does nothing. `_on_sigterm` sets `signal.SIG_IGN` and then, when `_TermHeld.holding` is True, sets `came` to True and returns, and otherwise raises `_Stopped` as at v1.1002. `_stats_lock`, `_drop_lock` and `_catch_sigterm` are v1.1002's.",
    "  - v1.1003 tests (tests/test_calibrate_handoff_v1_1003.py): runs in a child process given SIGTERM by a wrapper just after `os.open` makes LOCK and just after the real `_stats_lock` returns, each ending by SIGTERM with nothing on stdout or stderr, no LOCK and the folder's files and bytes as they were, and as `_drop_lock` starts and just before its `os.unlink`, each ending by SIGTERM with nothing on stderr, no LOCK, the stats file saved and a later run into it exiting 0; one given SIGTERM while `_stats_lock` reads a LOCK another run holds ending by SIGTERM with nothing on stderr, that LOCK left and the folder as it was; `_TermHeld(True)` holding a SIGTERM raised while `_on_sigterm` is the handler and raising `_Stopped` at its end, after its body has run, holding none and raising nothing when none comes, `_TermHeld(False)` holding none, and each leaving `holding` and `came` False; and the spec, CHANGELOG and Status lines. tests/test_calibrate_lock_v1_1001.py reads `_calibrate_locked`'s v1.1003 body, and tests/test_calibrate_stop_v1_1002.py v1.1003's items after v1.1002's.",
]
LINE = "- v1.1003 (2026-12-16): spec, code and tests (10, row CAL6b, review iter-955 should-fix 1). A SIGTERM while `calibrate` makes its lock file and hands it to the run is held until the run has stored it, and one while the run removes it after the body has ended makes the run remove it again, so both end the run by SIGTERM with no lock file left, where v1.1002 left it and every later run into the stats file was refused. Every other message and output is v1.1002's."
CLAUSE = 'v1.1003, spec, code and tests: a SIGTERM while `calibrate` makes, hands over or removes its lock file ends the run by SIGTERM with the lock file removed, where v1.1002 left it in those instants (row CAL6b)'


def test_design_10_holds_v1_1003_after_v1_1002_under_calibrate():
    # from v1.1004 (row STATS1b) v1.1004's item follows, where v1.603's bullet did
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1002 tests (tests/test_calibrate_stop_v1_1002.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1004 save (row STATS1b; 4.3 v1.1004): ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_changelog_holds_v1_1003_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1003_and_the_status_line_leads_with_it until v1.1004 (row STATS1b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1003_and_its_clause_comes_second_in_the_status_line until v1.1007 (row CAL6e),
    # whose clause pushed v1.1002's off, so v1.1003's was the line's last, and
    # test_the_changelog_holds_v1_1003_and_its_clause_ends_the_status_line until v1.1008 (row CAL7), whose
    # clause pushed v1.1003's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-202] == LINE
    assert changelog[-203].startswith("- v1.1002 (2026-12-16): ")
    assert sum(x.startswith("- v1.1003 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.1003, " not in status and "(row CAL6b)" not in status and CLAUSE not in status  # from v1.1008
    assert "; v1.1002, " not in status and "(row CAL6a)" not in status  # from v1.1007 (row CAL6e)
    assert "; v1.999, " not in status and "(row CAL5)" not in status  # from v1.1004 (row STATS1b)
    assert "; v1.998, " not in status and "(row SAME1)" not in status  # v1.1003's clause pushed v1.998's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
