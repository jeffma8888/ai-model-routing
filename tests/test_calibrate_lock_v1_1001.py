"""DESIGN 10 v1.1001 (row CAL6, SCOUT iter 950): `calibrate` holds a lock file over the whole command.

To v1.1000 `calibrate` loaded the stats file, merged and saved it with nothing held between, so two runs into one stats
file at once both exited 0 and the later save wrote over the other's trials (a SCOUT iter 950 probe: 5 of 5 rounds
lost one run's 40 trials). From v1.1001, before it reads any file, a run makes the stats file's name with `.lock`
after it in its folder by `O_CREAT | O_EXCL`, a link at the end followed, writes its process ID into it and removes it
when it ends; a run that finds it exits 2 with one line naming both, nothing read or written; a lock file that cannot
be made for another reason leaves the run to go on as v1.1000's. Committed ahead of the code (v1.1001 red commit).
"""

import ast
import contextlib
import errno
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
POSIX = pytest.mark.skipif(os.name != "posix", reason="POSIX links and names of 255 bytes")


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def results(path, model):
    """40 rows of task ``t`` for ``model``, 36 correct, as SCOUT iter 950's probe wrote for each run."""
    path.write_text("".join(json.dumps({"task": "t", "model": model, "item": f"i{n}", "correct": n % 10 != 3}) + "\n"
                            for n in range(40)), encoding="utf-8")
    return path


def calibrate(source, stats, *extra):
    return run(["calibrate", "--results", str(source), "--stats", str(stats), *extra])


def held(stats, lock):
    return (2, "", "error: " + HELD.format(stats=stats, lock=lock) + "\n")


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


def spy(monkeypatch, before=None):
    """Put a spy in front of ``_cmd_calibrate``: it calls ``before(args)``, if given, records the stats folder's
    names and the lock file's text as the body starts, and runs the body."""
    seen = []
    body = cli._cmd_calibrate

    def spied(args):
        if before is not None:
            before(args)
        folder = Path(args.stats).parent
        lock = Path(str(args.stats) + ".lock")
        try:
            text = lock.read_text(encoding="utf-8")
        except OSError:   # missing, or a name too long to ask
            text = None
        seen.append((sorted(os.listdir(folder)), text))
        return body(args)
    monkeypatch.setattr(cli, "_cmd_calibrate", spied)
    return seen


@pytest.mark.parametrize("with_stats", [False, True], ids=["no stats file", "a stats file"])
def test_a_run_while_the_lock_file_exists_exits_2_and_changes_nothing(tmp_path, with_stats):
    stats = tmp_path / "stats.json"
    if with_stats:
        assert calibrate(results(tmp_path / "b.jsonl", "vendor/beta"), stats)[0] == 0
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    lock = tmp_path / "stats.json.lock"
    lock.write_text("4242\n", encoding="utf-8")
    before = files(tmp_path)
    assert calibrate(source, stats) == held(stats, lock)
    assert files(tmp_path) == before
    assert calibrate(source, stats, "--outcomes", str(tmp_path / "outcomes.jsonl")) == held(stats, lock)
    assert files(tmp_path) == before   # no --outcomes FILE created either


@pytest.mark.parametrize("kind", ["a folder", "a dangling link"])
def test_a_lock_name_that_is_a_folder_or_a_dangling_link_holds_too(tmp_path, kind):
    if kind == "a dangling link" and os.name != "posix":
        pytest.skip("POSIX links")
    stats, lock = tmp_path / "stats.json", tmp_path / "stats.json.lock"
    if kind == "a folder":
        lock.mkdir()
    else:
        os.symlink(tmp_path / "nowhere", lock)
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    before = files(tmp_path)
    assert calibrate(source, stats) == held(stats, lock)
    assert files(tmp_path) == before


def test_the_lock_file_holds_the_process_id_during_the_run_and_is_gone_after(tmp_path, monkeypatch):
    seen = spy(monkeypatch)
    stats = tmp_path / "stats.json"
    code, out, err = calibrate(results(tmp_path / "a.jsonl", "vendor/alpha"), stats)
    assert (code, err) == (0, "") and out.endswith(f"\nwrote {stats}\n")
    assert seen == [(["a.jsonl", "stats.json.lock"], f"{os.getpid()}\n")]
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl", "stats.json"]
    assert Stats.load(stats).get("t", "vendor/alpha") == (36, 40)


def test_the_lock_file_is_gone_after_a_check_refuses_the_run(tmp_path):
    stats = tmp_path / "stats.json"
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    assert calibrate(source, stats)[0] == 0
    before = files(tmp_path)
    code, out, err = calibrate(source, stats)   # v1.990: merged already
    assert (code, out) == (2, "") and " is merged into " in err and "in use by another calibrate run" not in err
    assert files(tmp_path) == before


@pytest.mark.parametrize("raised", [RuntimeError, KeyboardInterrupt])
def test_the_lock_file_is_gone_after_an_exception(tmp_path, monkeypatch, raised):
    def stop(args):
        raise raised("stopped")
    seen = spy(monkeypatch, stop)
    stats = tmp_path / "stats.json"
    with pytest.raises(raised):
        main(["calibrate", "--results", str(results(tmp_path / "a.jsonl", "vendor/alpha")), "--stats", str(stats)])
    assert seen == []
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl"]


def test_a_run_started_inside_a_run_is_refused_by_the_first_run_s_lock(tmp_path, monkeypatch):
    stats, lock = tmp_path / "stats.json", tmp_path / "stats.json.lock"
    second = results(tmp_path / "b.jsonl", "vendor/beta")
    inner = []
    seen = spy(monkeypatch, lambda args: inner.append(calibrate(second, stats)) if not inner else None)
    code, out, err = calibrate(results(tmp_path / "a.jsonl", "vendor/alpha"), stats)
    assert (code, err) == (0, "")
    assert inner == [held(stats, lock)]
    assert seen == [(["a.jsonl", "b.jsonl", "stats.json.lock"], f"{os.getpid()}\n")]
    merged = Stats.load(stats)
    assert merged.get("t", "vendor/alpha") == (36, 40) and merged.get("t", "vendor/beta") == (0, 0)
    assert len(merged.results_sha256()) == 1
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl", "b.jsonl", "stats.json"]


def test_two_runs_one_after_the_other_merge_both(tmp_path):
    stats = tmp_path / "stats.json"
    for name, model in (("a", "vendor/alpha"), ("b", "vendor/beta")):
        code, out, err = calibrate(results(tmp_path / f"{name}.jsonl", model), stats)
        assert (code, err) == (0, "") and out.endswith(f"\nwrote {stats}\n")
        assert sorted(os.listdir(tmp_path)) == sorted([f"{name}.jsonl", "stats.json"] + (["a.jsonl"] if name == "b" else []))
    merged = Stats.load(stats)
    assert merged.get("t", "vendor/alpha") == (36, 40) and merged.get("t", "vendor/beta") == (36, 40)
    assert len(merged.results_sha256()) == 2


@POSIX
def test_a_stats_file_named_by_a_link_is_locked_beside_the_link_s_target(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    target, link = real / "stats.json", tmp_path / "link.json"
    os.symlink(target, link)
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    beside_target = real / "stats.json.lock"
    beside_target.write_text("4242\n", encoding="utf-8")
    before = files(tmp_path)
    assert calibrate(source, link) == held(link, beside_target)
    assert files(tmp_path) == before
    beside_target.unlink()
    beside_link = tmp_path / "link.json.lock"
    beside_link.write_text("4242\n", encoding="utf-8")   # not the lock: the link at the end is followed
    code, out, err = calibrate(source, link)
    assert (code, err) == (0, "")
    assert sorted(os.listdir(real)) == ["stats.json"] and beside_link.read_text(encoding="utf-8") == "4242\n"
    assert link.is_symlink() and Stats.load(target).get("t", "vendor/alpha") == (36, 40)


def test_a_lock_file_removed_by_hand_and_made_again_is_left_in_place(tmp_path, monkeypatch):
    lock = tmp_path / "stats.json.lock"

    def again(args):
        lock.unlink()
        lock.write_text("99999\n", encoding="utf-8")
    spy(monkeypatch, again)
    code, out, err = calibrate(results(tmp_path / "a.jsonl", "vendor/alpha"), tmp_path / "stats.json")
    assert (code, err) == (0, "")
    assert lock.read_text(encoding="utf-8") == "99999\n"
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl", "stats.json", "stats.json.lock"]


def test_a_missing_folder_runs_without_a_lock_and_gives_v1_1000_s_line(tmp_path):
    stats = tmp_path / "missing" / "stats.json"
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    assert calibrate(source, stats) == (2, "", f"error: [Errno 2] No such file or directory: '{stats}'\n")
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl"]


@POSIX
def test_a_name_too_long_for_the_lock_runs_without_one(tmp_path, monkeypatch):
    name = "s" * 250 + ".json"   # 255 bytes, so the lock file's name would be 260
    seen = spy(monkeypatch)
    stats = tmp_path / name
    code, out, err = calibrate(results(tmp_path / "a.jsonl", "vendor/alpha"), stats)
    assert (code, err) == (0, "") and out.endswith(f"\nwrote {stats}\n")
    assert seen == [(["a.jsonl"], None)]
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl", name]


def test_a_lock_file_whose_process_id_cannot_be_written_is_removed_and_the_run_goes_on(tmp_path, monkeypatch):
    writes = []
    real_write = os.write

    def full(fd, data):
        writes.append(bytes(data))
        if len(writes) == 1:
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
        return real_write(fd, data)
    monkeypatch.setattr(os, "write", full)
    seen = spy(monkeypatch)
    stats = tmp_path / "stats.json"
    code, out, err = calibrate(results(tmp_path / "a.jsonl", "vendor/alpha"), stats)
    assert (code, err) == (0, "")
    assert writes[0] == f"{os.getpid()}\n".encode("ascii")
    assert seen == [(["a.jsonl"], None)]
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl", "stats.json"]


def test_the_calibrate_command_is_the_locked_one_and_its_body_takes_no_lock():
    assert cli._COMMANDS["calibrate"] is cli._calibrate_locked
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    names = {n.func.id for n in ast.walk(funcs["_cmd_calibrate"]) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "_stats_lock" not in names and "_drop_lock" not in names
    texts = [ast.unparse(n) for n in funcs["_calibrate_locked"].body if not isinstance(n, ast.Expr)]
    assert texts == ["lock = _stats_lock(args.stats)",
                     "try:\n    return _cmd_calibrate(args)\nfinally:\n    if lock is not None:\n        _drop_lock(*lock)"]


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1001 lock (row CAL6, SCOUT iter 950; 10 v1.999, 4.3 v1.1000): to v1.1000 `calibrate` loaded the stats file, merged and saved it with nothing held between, so two runs into one stats file at once each loaded the same old file, and the one that saved last wrote over the other's trials and digest, both with exit 0 and nothing on stderr. By a SCOUT iter 950 probe, two runs started together into a copy of a stats file of 20,000 keys, each with a results file of 40 rows of a model of its own, left in 5 of 5 rounds one model's 40 trials, no row of the other's and one recorded digest. From v1.1001 a run holds a lock file over the whole command, so a second run into that stats file while one is in flight is refused with nothing written, and runs one after the other merge both.",
    "  - v1.1001 lock file: before it reads any file, `calibrate` makes LOCK, the stats file's name with `.lock` after it, in the stats file's folder, each symbolic link at the end of STATS followed first as 4.3 v1.1000's save follows it (`_link_end`), so a run naming a link and one naming its target make one lock file. It makes it by `os.open` with `O_WRONLY | O_CREAT | O_EXCL` (and `O_BINARY` where `os` has it) and mode `0o666`, which makes the file or fails when the name exists, whatever is there, a file, a folder or a link, as one step on every platform, and writes into it this process's ID in decimal and a line feed, so a user can see which process holds it. The run then does all of v1.1000's work, every check, the load, the merge, the save, the stdout lines and the `--outcomes` append, and removes LOCK when it ends, by exit 0, by an `error:` line or by any exception, `KeyboardInterrupt` included, but only while that path is still the file it made, by device and inode, so a lock file removed by hand and made again by a later run is left to that run. v1.602's every check before any write holds for the files a run leaves: a run a check refuses removes LOCK, so its folder is as it was. `fcntl.flock` is not used, since Windows has no `fcntl`, and a lock file is one test, its name existing, on every platform.",
    '  - v1.1001 held: when LOCK exists the run exits 2 with one line on stderr, `error: STATS is in use by another calibrate run: LOCK exists, so nothing was read or written; run again once that run ends, or remove LOCK if no calibrate run is in flight, since a killed run leaves it`, STATS as given, nothing on stdout, and no file read, created or changed, LOCK included. It does not wait, so a job that calibrates into a shared stats file runs again on exit 2: a wait would hold a second run as long as the first ran on a long results file, and forever behind a lock a killed run left, so it needs a bound and a rule for a stale lock, which this version does not choose.',
    "  - v1.1001 a lock left: a run ended by a signal that Python does not turn into an exception, SIGKILL, or SIGTERM with its default action, say, or by a power loss leaves LOCK, and every later run into that stats file is refused with v1.1001's line until a user removes it; the line names it, and the process ID in it tells whether that run may still be in flight (an ID may be reused, so a live process of that ID may be another program). `calibrate` never removes a lock file it did not make, and takes no lock file as stale by its age.",
    "  - v1.1001 no lock: when LOCK cannot be made for any reason but its name existing, an `OSError` from `_link_end` or from `os.open`, a missing folder, a folder the user may not write or search, a name the folder takes but not with `.lock` added, or a read-only volume, say, or its process ID cannot be written into it, when it is removed, the run goes on without a lock, as v1.1000's, and gives v1.1000's result: a missing folder still `[Errno 2] No such file or directory: 'STATS'` from the save, and a folder the user may not write `[Errno 13] Permission denied: 'STATS'` (4.3 v1.1000). Such a run holds nothing off, but where LOCK cannot be made the save's new file cannot be made either, in the same folder, but for a name too long for `.lock`, whose new file of 27 bytes is made.",
    '  - v1.1001 limits: LOCK is one name in one folder, so any two paths that reach that folder and name share it, through a link to a folder on the path or, on a volume that folds case, another case of the name, but a hard link to the stats file under another name or in another folder makes another LOCK and holds nothing off, and on a network volume whose `O_EXCL` is not one step (NFS before version 3) two runs may both make it. `Stats.load` and `.save` called in code take no lock, and nor does any other program that writes the file.',
    "  - v1.1001 unchanged: every run that finds no LOCK, so every README transcript, evidence file and v1.1000 test, with v1.1000's stdout, stderr and stats file bytes, and the folder's files once the run ends, since LOCK is removed; `Stats` and its file; `model_routing.__all__`; every other command, none of which writes a stats file a user names, so none takes the lock, and one that reads the stats file while `calibrate` holds it reads a whole file by 4.3 v1.1000's save.",
    '  - v1.1001 code: `_COMMANDS["calibrate"]` (model_routing/cli.py) is `_calibrate_locked(args)`, which calls `_stats_lock(args.stats)` and then, in a `try` whose `finally` calls `_drop_lock` with what it returned when that is not None, `_cmd_calibrate(args)`, whose body is v1.1000\'s; `_stats_lock(stats)` makes LOCK and returns its path and `(st_dev, st_ino)` by `os.fstat`, raises v1.1001\'s line on `FileExistsError` and returns None on any other `OSError`; `_drop_lock(lock, made)` removes the path when `os.lstat` gives `made`, an `OSError` ignored.',
    '  - v1.1001 tests (tests/test_calibrate_lock_v1_1001.py): a run while LOCK exists refused with its line, nothing on stdout and the folder\'s files and bytes unchanged, LOCK\'s included, with and without a stats file and with a new `--outcomes` FILE; LOCK during a run, holding the process ID, beside a link\'s target when STATS is a link, and gone after exit 0, after a check\'s refusal and after an exception; a run started inside a run refused by the first\'s LOCK; two runs one after the other merging both, 40 and 40 trials and two digests; a lock file removed by hand and made again left in place; a missing folder and a name too long for `.lock` running without a lock with v1.1000\'s result; `_COMMANDS["calibrate"]`; and the spec, CHANGELOG and Status lines.',
]
LINE = "- v1.1001 (2026-12-16): spec, code and tests (10, row CAL6, SCOUT iter 950). `calibrate` makes a lock file, the stats file's name with `.lock` after it, by `O_CREAT | O_EXCL` before it reads any file and removes it when it ends, so a second run into that stats file while one is in flight exits 2 with one line naming the stats file and the lock file, nothing written, where v1.1000's two runs at once both exited 0 and one run's trials were lost. Every other message and output is v1.1000's."
CLAUSE = "v1.1001, spec, code and tests: `calibrate` holds a lock file beside the stats file from before it reads any file until it ends, so a second run into that stats file while one is in flight exits 2 naming both, nothing written, where v1.1000's two runs at once both exited 0 and one run's trials were lost (row CAL6)"
HELD = ('{stats} is in use by another calibrate run: {lock} exists, so nothing was read or written; run again once that run ends, or remove {lock} if no calibrate run is in flight, since a killed run leaves it')


def test_design_10_holds_v1_1001_after_v1_999_under_calibrate():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.999 tests (tests/test_calibrate_grown_v1_999.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("- v1.603 `promote --task T --challenger ROUTE --margin M --outcomes FILE ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_held_line_is_the_spec_s():
    [held_item] = [x for x in ITEMS if x.startswith("  - v1.1001 held: ")]
    assert ("`error: " + HELD.format(stats="STATS", lock="LOCK") + "`") in held_item


def test_the_changelog_ends_with_v1_1001_and_the_status_line_leads_with_it():
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-1] == LINE
    assert changelog[-2].startswith("- v1.1000 (2026-12-16): ")
    assert sum(x.startswith("- v1.1001 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1001, 2026-12-16 (" + CLAUSE + "; v1.1000, spec, code, docs and tests: ")
    assert "; v1.996, " not in status and "(row CAL4)" not in status  # v1.1001's clause pushed v1.996's off
    assert status.endswith(" (row CAL4a); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
