"""DESIGN 4.3 and 10 v1.1031 (row STATS2, SCOUT iter 970): `Stats.save`'s new file is named for its stats file, and a
`calibrate` run that holds the stats file's lock removes the files that killed saves of that stats file left.

To v1.1030 the new file was `.stats-<16 hex digits>.tmp`, named by random digits alone, and a run killed by SIGKILL
inside its save left it beside the stats file for good, one copy of the whole file per killed run. From v1.1031 it is
`.stats-<T>-<16 hex digits>.tmp`, T 16 hex digits of the sha256 of the stats file's name, and a run that holds the
lock removes each regular file of that form with its stats file's T before its body reads any file.
Committed ahead of the code (v1.1031 red commit).
"""

import contextlib
import io
import json
import os
import re
import stat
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
END = "; earlier versions are in CHANGELOG.md)"
POSIX = pytest.mark.skipif(os.name != "posix", reason="POSIX os.kill(pid, 0), as v1.1008's takeover, and links")
TIE = "d5251caf5ff4c912"   # the first 16 of the 64 hex digits of sha256(b"stats.json"), a literal, not the code's call
FORM = re.compile(r"\.stats-([0-9a-f]{16})-[0-9a-f]{16}\.tmp")
WARNING = "warning: took over {lock}, left by process {pid} of this host, which is no longer running\n"
HELD = "error: {stats} is in use by another calibrate run: "
KILLED = (   # the SCOUT iter 970 probe's child: the save's os.replace ends the process, as a SIGKILL there would
    "import os, sys\n"
    "import model_routing.cli as cli, model_routing.stats as stats\n"
    "def die(*args, **kwargs):\n"
    "    os._exit(137)\n"
    "stats.os.replace = die\n"
    "sys.exit(cli.main(sys.argv[1:]))\n")


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def results(path):
    """40 rows of task ``t`` for one model, 36 correct, as v1.1008's tests write them."""
    path.write_text("".join(json.dumps({"task": "t", "model": "vendor/a", "item": f"i{n}", "correct": n % 10 != 3})
                            + "\n" for n in range(40)), encoding="utf-8")
    return path


def calibrate(source, stats, *extra):
    return run(["calibrate", "--results", str(source), "--stats", str(stats), *extra])


def leftover(folder, tie=TIE, digits="0123456789abcdef", data=b"a killed save's bytes\n"):
    """A file of v1.1031's form in ``folder``, as a save killed before its replace leaves it."""
    path = folder / f".stats-{tie}-{digits}.tmp"
    path.write_bytes(data)
    return path


def files(folder):
    """Every name in ``folder`` with its bytes, None for a folder, ("link", target) for a symbolic link and
    ("pipe",) for a pipe, which is never opened."""
    out = {}
    for path in sorted(folder.iterdir()):
        if path.is_symlink():
            out[path.name] = ("link", os.readlink(path))
        elif stat.S_ISFIFO(path.lstat().st_mode):
            out[path.name] = ("pipe",)
        elif path.is_dir():
            out[path.name] = None
        else:
            out[path.name] = path.read_bytes()
    return out


def formed(folder):
    return sorted(name for name in os.listdir(folder) if FORM.fullmatch(name))


# --- the name (4.3 v1.1031) ---------------------------------------------------------------------------------------

def test_the_tie_is_the_first_16_hex_digits_of_the_sha256_of_the_name():
    from model_routing.stats import _temp_tie   # v1.1031 (row STATS2)
    # literal digits, no sha256 call: a call would make this file one of tests/test_moved_z_gate.py's gate files,
    # which run no process of their own (4.3 v1.715), and the probe's case runs four
    assert _temp_tie("stats.json") == TIE
    assert _temp_tie("other.json") == "039e73f18601494e"
    assert _temp_tie("s.json") == "4413a2b42f1e9470"


def _saved_names(path, monkeypatch):
    real, seen = os.replace, []

    def spy(src, dst, *args, **kwargs):
        seen.append((os.fspath(src), os.fspath(dst)))
        return real(src, dst, *args, **kwargs)
    s = Stats()
    s.add("t", "v/a", 9, 10)
    with monkeypatch.context() as m:
        m.setattr(os, "replace", spy)
        s.save(path)
    return seen


def test_a_save_names_its_new_file_by_the_stats_file_s_name(tmp_path, monkeypatch):
    [(src, dst)] = _saved_names(tmp_path / "stats.json", monkeypatch)
    name = Path(src).name
    found = FORM.fullmatch(name)
    assert found and found.group(1) == TIE and len(name.encode("ascii")) == 44
    assert Path(src).parent == tmp_path and dst == os.fspath(tmp_path / "stats.json")
    assert sorted(os.listdir(tmp_path)) == ["stats.json"]


@POSIX
def test_a_save_through_a_link_names_its_new_file_by_the_target_s_name_in_its_folder(tmp_path, monkeypatch):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (tmp_path / "a" / "link.json").symlink_to(tmp_path / "b" / "stats.json")
    [(src, dst)] = _saved_names(tmp_path / "a" / "link.json", monkeypatch)
    found = FORM.fullmatch(Path(src).name)
    assert found and found.group(1) == TIE and Path(src).parent == tmp_path / "b"
    assert sorted(os.listdir(tmp_path / "b")) == ["stats.json"]


# --- the removal (10 v1.1031) -------------------------------------------------------------------------------------

@POSIX
def test_three_killed_runs_and_then_one_not_stopped_leave_no_file_of_the_form(tmp_path):
    folder = tmp_path / "jobs"
    folder.mkdir()
    source = results(folder / "r.jsonl")
    stats = folder / "s.json"
    tie = "4413a2b42f1e9470"   # _temp_tie("s.json"), a literal as TIE is
    lock = Path(str(stats) + ".lock")
    left, pid = [], None
    for k in range(3):
        done = subprocess.run([sys.executable, "-c", KILLED, "calibrate", "--results", str(source), "--stats",
                               str(stats), "--take-stale-lock"], cwd=str(ROOT), capture_output=True, timeout=60)
        assert (done.returncode, done.stdout) == (137, b""), k
        assert done.stderr.decode() == ("" if pid is None else WARNING.format(lock=lock, pid=pid)), k
        names = formed(folder)
        assert len(names) == 1 and FORM.fullmatch(names[0]).group(1) == tie and names[0] not in left, (k, names)
        left.append(names[0])
        pid = int(lock.read_bytes().split(b" ")[0])
        assert sorted(os.listdir(folder)) == sorted(["r.jsonl", "s.json.lock", names[0]]), k
    code, out, err = calibrate(source, stats, "--take-stale-lock")
    assert (code, err) == (0, WARNING.format(lock=lock, pid=pid))
    assert sorted(os.listdir(folder)) == ["r.jsonl", "s.json"]
    clean = tmp_path / "clean"
    clean.mkdir()
    code, _, err = calibrate(results(clean / "r.jsonl"), clean / "s.json")
    assert (code, err) == (0, "") and sorted(os.listdir(clean)) == ["r.jsonl", "s.json"]
    assert stats.read_bytes() == (clean / "s.json").read_bytes()


def test_a_file_of_the_form_a_person_made_is_removed_before_the_body_by_a_run_with_no_lock_option(tmp_path,
                                                                                                     monkeypatch):
    source = results(tmp_path / "r.jsonl")
    stats = tmp_path / "stats.json"
    leftover(tmp_path)
    real, at_body = cli._cmd_calibrate, []

    def body(args):
        at_body.append(sorted(os.listdir(tmp_path)))
        return real(args)
    monkeypatch.setattr(cli, "_cmd_calibrate", body)
    code, out, err = calibrate(source, stats)
    assert (code, err) == (0, "") and out
    assert at_body == [["r.jsonl", "stats.json.lock"]]   # removed once LOCK is held, before the body reads a file
    assert sorted(os.listdir(tmp_path)) == ["r.jsonl", "stats.json"]


def test_a_run_from_the_stats_file_s_folder_removes_its_files_there(tmp_path, monkeypatch):
    source = results(tmp_path / "r.jsonl")
    leftover(tmp_path)
    leftover(tmp_path, digits="fedcba9876543210")
    monkeypatch.chdir(tmp_path)
    code, _, err = calibrate("r.jsonl", "stats.json")   # LOCK's path names no folder
    assert (code, err) == (0, "")
    assert sorted(os.listdir(tmp_path)) == ["r.jsonl", "stats.json"]


@POSIX
def test_another_stats_file_s_files_old_names_parts_links_folders_and_pipes_are_kept(tmp_path):
    source = results(tmp_path / "r.jsonl")
    stats = tmp_path / "stats.json"
    outside = tmp_path / "outside"
    outside.mkdir()
    target = outside / "target.json"
    target.write_bytes(b"a link's target\n")
    leftover(tmp_path, tie="039e73f18601494e", data=b"other.json's save\n")
    (tmp_path / ".stats-0123456789abcdef.tmp").write_bytes(b"a v1.1030 save's bytes\n")   # v1.1000's form
    (tmp_path / f".stats-{TIE}-1111111111111111.tmp").symlink_to(target)
    folder = tmp_path / f".stats-{TIE}-2222222222222222.tmp"
    folder.mkdir()
    (folder / "inside").write_bytes(b"kept\n")
    leftover(tmp_path, digits="333333333333333", data=b"15 digits\n")   # one digit short of the form
    # hex digits are lowercase; other digits than mine below, which a volume that folds case would take for this name
    leftover(tmp_path, digits="FEDCBA9876543210", data=b"capitals\n")
    (tmp_path / f"stats-{TIE}-4444444444444444.tmp").write_bytes(b"no leading dot\n")
    # review iter-994 should-fix 2: the whole name is the form, not a part of it
    (tmp_path / f".stats-{TIE}-5555555555555555.tmp.old").write_bytes(b"more after the form\n")
    (tmp_path / f"x.stats-{TIE}-6666666666666666.tmp").write_bytes(b"more before the form\n")
    os.mkfifo(tmp_path / f".stats-{TIE}-7777777777777777.tmp")   # should-fix 3: a pipe of the form, never opened
    before = files(tmp_path)
    mine = leftover(tmp_path)
    code, _, err = calibrate(source, stats)
    assert (code, err) == (0, "")
    after = files(tmp_path)
    assert mine.name not in after and after.pop("stats.json") == stats.read_bytes()
    assert after == before
    assert target.read_bytes() == b"a link's target\n" and (folder / "inside").read_bytes() == b"kept\n"


def test_a_run_refused_by_the_held_line_removes_nothing(tmp_path):
    source = results(tmp_path / "r.jsonl")
    stats = tmp_path / "stats.json"
    (tmp_path / "stats.json.lock").write_bytes(b"a lock no check names\n")
    leftover(tmp_path)
    before = files(tmp_path)
    code, out, err = calibrate(source, stats, "--take-stale-lock")
    assert (code, out) == (2, "") and err.startswith(HELD.format(stats=stats))
    assert files(tmp_path) == before


def test_a_run_that_gets_no_lock_removes_nothing(tmp_path, monkeypatch):
    # review iter-994 nit 4: v1.1001's run without a lock, as after a failed write of LOCK
    source = results(tmp_path / "r.jsonl")
    stats = tmp_path / "stats.json"
    mine = leftover(tmp_path)
    monkeypatch.setattr(cli, "_stats_lock", lambda *args, **kwargs: None)
    code, out, err = calibrate(source, stats)
    assert (code, err) == (0, "") and out
    assert sorted(os.listdir(tmp_path)) == sorted(["r.jsonl", "stats.json", mine.name])
    assert mine.read_bytes() == b"a killed save's bytes\n"


def test_a_stop_inside_the_removal_reaches_the_caller_with_lock_removed(tmp_path, monkeypatch):
    # review iter-994 nit 4: a KeyboardInterrupt, as a stop, inside _drop_leftovers
    source = results(tmp_path / "r.jsonl")
    stats = tmp_path / "stats.json"
    mine = leftover(tmp_path)
    seen = []

    def stop(lock):
        seen.append((lock, sorted(os.listdir(tmp_path))))
        raise KeyboardInterrupt
    monkeypatch.setattr(cli, "_drop_leftovers", stop)
    with pytest.raises(KeyboardInterrupt):
        calibrate(source, stats)
    assert seen == [(str(stats) + ".lock", sorted(["r.jsonl", "stats.json.lock", mine.name]))]
    assert sorted(os.listdir(tmp_path)) == sorted(["r.jsonl", mine.name])


def test_the_removal_is_called_once_lock_is_stored_and_inside_the_try_that_removes_it():
    import ast
    import inspect
    tree = ast.parse(inspect.getsource(cli._calibrate_locked))
    [inner] = [n for n in ast.walk(tree) if isinstance(n, ast.Try) and n.finalbody
               and any(isinstance(s, ast.With) for s in n.body)]
    texts = [ast.unparse(s) for s in inner.body]
    assert texts[-2:] == ["if lock is not None:\n    _drop_leftovers(lock[0])", "return _cmd_calibrate(args)"]


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

QUOTED = [   # earlier words the items cite, each in the item it names
    ("  - v1.1000 limits: ", "and nothing reads or removes it"),
    ("  - v1.1004 unchanged: ", "the new file's name"),
    ("  - v1.1000 save: ", "named `.stats-<16 hex digits>.tmp`, 27 bytes whatever the target's name"),
    ("  - v1.1002 SIGTERM: ", "leaves that `.stats-<16 hex>.tmp` file"),   # review iter-994 nit 3
    ("  - v1.1004 save (row STATS1b; 4.3 v1.1004): ", "says leaves that `.stats-<16 hex>.tmp` file"),
]
ITEMS_43 = [
    "  - v1.1031 name (row STATS2, SCOUT iter 970; 4.3 v1.1000, v1.1004; 10 v1.1031): to v1.1030 the new file was `.stats-<16 hex digits>.tmp`, the digits those of `os.urandom(8)` and no part of the target's name, so a file a save left could not be told from another stats file's in the same folder. From v1.1031 it is `.stats-<T>-<16 hex digits>.tmp`, T the first 16 of the 64 hex digits of the sha256 of the target's name, the last part of the path `_link_end` gives, in the bytes `os.fsencode` gives, and the last 16 hex digits those of `os.urandom(8)` as before, so the name is 44 bytes whatever the target's, as v1.1000's was 27: `stats.json` gives T `d5251caf5ff4c912`. A name of v1.1000's form has `.tmp` right after its first 16 hex digits and one of v1.1031's has a `-` there, so no name has both forms, and 10 v1.1031 removes, of the files saves left, only those of v1.1031's form whose T is its stats file's.",
    "  - v1.1031 not chosen: the target's name itself in the new name, `.stats.json.<16 hex digits>.tmp` say, which a person reads at a glance, would make a name its folder allows too long once it passes 233 bytes, which v1.1000 save's fixed length avoids (should-fix 1 there); and a digest of the whole path would give one stats file two T when it is named as `s.json` and as `./s.json`, while its name is the same in every path that names it in its folder.",
    "  - v1.1031 limits: T stands for a name, not a file, so two names of one stats file, a hard link or another case of its name on a volume that folds case, give two T, and a run into one leaves the other's files; two names in one folder share a T only when their digests' first 64 bits agree, a chance of 1 in 2 to the power 64 for a pair. A process killed between the new file's creation and the replace still leaves the new file (v1.1000 limits, v1.1004 unchanged); from v1.1031 the next `calibrate` run into that stats file that holds its lock removes it (10 v1.1031), and nothing else does, `.save` included.",
    "  - v1.1031 earlier words and unchanged: v1.1000 save's name, `.stats-<16 hex digits>.tmp`, 27 bytes whatever the target's name, holds to v1.1030, as do v1.1000 limits' `and nothing reads or removes it`, v1.1004 unchanged's `the new file's name` and the `.stats-<16 hex>.tmp` file of 10 v1.1002 SIGTERM and 10 v1.1004 save. Unchanged: the new file's folder, flags and mode, every check, the saved bytes, every error and every stop v1.1000 and v1.1004 state, and that `.save` never removes a file it did not make; `Stats.load`, `.merge`, every result, every README transcript and `model_routing.__all__`.",
    "  - v1.1031 code and tests: `_temp_tie(name)` (model_routing/stats.py) returns T for a name, and `_save_whole` names its new file `.stats-` and `_temp_tie(os.path.basename(target))`, a `-`, the 16 hex digits of `os.urandom(8)` and `.tmp`, in the target's folder. tests/test_stats_leftovers_v1_1031.py pins the name of a save of `stats.json`, by the path and through a link at its end, by T's literal digits; tests/test_stats_save_whole_v1_1000.py's and tests/test_stats_save_stop_v1_1004.py's name pins read v1.1031's form, and tests/test_stats_save_stop_v1_1004.py's and tests/test_calibrate_changed_v1_1006.py's 4.3 tests find these items between v1.1004's and v1.1006's.",
]
ITEMS_10 = [
    "  - v1.1031 leftovers (row STATS2, SCOUT iter 970; 10 v1.1001, v1.1008, v1.1009; 4.3 v1.1031): to v1.1030 a `calibrate` run killed by SIGKILL inside its save, as a scheduler kills a job past its limit, left the save's new file, a copy of the whole stats file (about 24 MB at a million item keys, 4.3 v1.1006 limits), and no run removed it, so the folder gained one per killed run. From v1.1031 a run that holds the stats file's lock, once it holds it, any v1.1008 or v1.1009 takeover done, and before `_cmd_calibrate` reads any file, removes by `os.unlink` each entry of LOCK's folder whose name is `.stats-<T>-<16 hex digits>.tmp`, T the stats file's (4.3 v1.1031), and which `os.lstat` gives as a regular file. An `OSError` of the listing, an `os.lstat` or a removal is ignored, and the run writes no line for it, so every message, exit code and output is v1.1030's. By the SCOUT's probe, three runs with `--take-stale-lock` each ended at the save's `os.replace` by `os._exit(137)`, as a SIGKILL there ends one, and then one not stopped left three such files to v1.1030 and leave none from v1.1031.",
    "  - v1.1031 kept: another stats file's files, whose T differs, which that file's own runs remove; a file of v1.1000's form, `.stats-<16 hex digits>.tmp`, which names no stats file, so neither which file's it is nor whether a save of v1.1030 or earlier still writes it can be told, and which a person removes; a name with more before or after the form, `.stats-<T>-<16 hex digits>.tmp.old` say, since only a whole name of the form is removed; and an entry of v1.1031's form that is no regular file, a symbolic link, a folder or a pipe say, which no save makes, so a link's target is never touched. A run that gets no lock (v1.1001: in a folder it may not write, say, it goes on as v1.1000's), a run refused by the held or stale line and a run whose lock check raises remove nothing.",
    "  - v1.1031 every run: the removal runs on every run that holds LOCK, not only after a takeover, since a killed run's LOCK is often removed by a person, as v1.1001's and v1.1002's lines say to, and the next run then takes nothing over. While a run holds LOCK no other `calibrate` run that holds LOCK saves that stats file (v1.1001), so each file of the form there is one a save left when it ended with neither its replace nor its removal done, or the new file of a save LOCK does not hold back (v1.1031 limits).",
    "  - v1.1031 limits: LOCK is `calibrate`'s, not `Stats.save`'s, and a `calibrate` run that gets no lock saves without one (v1.1001: after a failed write or close of LOCK, say), so a `.save` of the caller's own code into the same stats file, or such a run's save, while a run holds LOCK may find its new file removed: its `os.replace` then raises `FileNotFoundError` naming the path and the stats file is as it was (4.3 v1.1000 failure), where to v1.1030 the later of the two replaces won and the other's trials were lost (4.3 v1.1000 limits). Files of v1.1000's form stay until a person removes them. A run lists LOCK's folder once, so a folder of many files costs one listing per run.",
    "  - v1.1031 code and tests: `_drop_leftovers(lock)` (model_routing/cli.py) lists the folder of LOCK's path, or the working folder when that path names none, and removes the files above, T taken from LOCK's name less `.lock`; `_calibrate_locked` calls it right after `_stats_lock` returns a lock, in the `try` whose `finally` removes LOCK, so a stop during it removes LOCK as one in the body does. tests/test_stats_leftovers_v1_1031.py: the probe's case, three runs with `--take-stale-lock` in child processes, each ended by `os._exit(137)` at the save's `os.replace` and leaving LOCK and one file of the form, then a fourth exiting 0 with v1.1008's warning, no such file left and the stats file's bytes those of the same run in a folder that holds none; a file of the form a person made, removed by a run with neither lock option before the body starts; another stats file's file, a file of v1.1000's form, names with more before or after the form, and a link, a folder and a pipe of the form kept byte for byte, the link's target too; a run refused by the held line and a run that gets no lock removing nothing; a `KeyboardInterrupt` inside the removal reaching the caller with LOCK removed; and these items, the CHANGELOG line and the Status clause. tests/test_calibrate_lock_v1_1001.py's body test reads the call, and tests/test_calibrate_stopped_append_words_v1_1029.py's items test finds these items after its own.",
]
LINE = "- v1.1031 (2026-12-18): spec, code and tests (4.3, 10, row STATS2, SCOUT iter 970). `Stats.save`'s new file is `.stats-<T>-<16 hex digits>.tmp`, T 16 hex digits of the sha256 of the stats file's name, and a `calibrate` run that holds the stats file's lock removes each regular file of that form with its stats file's T, where v1.1030 named the file by random digits alone and a save killed by SIGKILL left it for good. Another stats file's files, those of the old form and every message, exit code and output are kept as at v1.1030."
CLAUSE = "v1.1031, spec, code and tests: a `calibrate` run that holds a stats file's lock removes the files a killed save of that stats file left, each now named `.stats-<T>-<16 hex digits>.tmp` with T from the stats file's name, where v1.1030 left them for good (row STATS2)"


def test_design_4_3_holds_v1_1031_after_v1_1004():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("### 4.3 "):text.index("### 4.4 ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1004 tests (tests/test_stats_save_stop_v1_1004.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS_43)] == ITEMS_43
    assert lines[at + 1 + len(ITEMS_43)].startswith("  - v1.1033 words (row DOC113, ")  # from v1.1033, before v1.1006's
    for x in ITEMS_43:
        assert text.count(x) == 1 and x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
    assert ITEMS_43[0].count("`stats.json` gives T `" + TIE + "`") == 1
    every = text.split("\n")   # 4.3's items and 10's v1.1002 and v1.1004 ones
    for start, words in QUOTED:
        [cited] = [x for x in every if x.startswith(start)]
        assert cited.count(words) == 1, words


def test_design_10_holds_v1_1031_after_v1_1029():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text.split("\n")
    [at] = [i for i, x in enumerate(lines)
            if x.startswith("  - v1.1029 tests (tests/test_calibrate_stopped_append_words_v1_1029.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS_10)] == ITEMS_10
    assert lines[at + 1 + len(ITEMS_10)].startswith("  - v1.1061 a name too long (row SAME3, ")  # from v1.1061 (row SAME3), whose
    # sub-bullets follow
    assert text.index("## 10. ") < text.index(ITEMS_10[0]) < text.index("## 11. ")
    for x in ITEMS_10:
        assert text.count(x) == 1 and x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1031_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1031_and_the_status_line_leads_with_it until v1.1032 (row DOC114),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1031_and_its_clause_comes_second_in_the_status_line until v1.1036 (row ARGS3),
    # whose clause pushed v1.1031's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-170] == LINE
    assert changelog[-171].startswith("- v1.1030 (2026-12-18): ")
    assert changelog[-169].startswith("- v1.1032 (2026-12-18): ")  # from v1.1032 (row DOC114)
    assert sum(x.startswith("- v1.1031 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1031, " not in status and "(row STATS2)" not in status  # from v1.1036 (row ARGS3)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # v1.1031's clause pushed v1.1026's off
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
