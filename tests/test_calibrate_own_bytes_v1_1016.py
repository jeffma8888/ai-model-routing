"""DESIGN 10 v1.1016 (row CAL9b, review iter-973): `calibrate --outcomes FILE` appends on a descriptor of its own and
cuts FILE back by its own bytes only while no other process has written to that file, on an error or a stop in the
append too.

To v1.1015 the cut took FILE to the size read by path before the append, or removed it when there was none, so it cut
another process's lines, removed or cut a FILE another process put in its place and filled a shorter one with NUL
bytes; and an append that raised was outside the cut's cover, so it left the records written so far. Every case here
runs in-process with one call patched, a save or `os.write` or the cut's own calls, so it pins no value by a hash
(4.3 v1.715); tests/test_calibrate_append_first_bytes_v1_1015.py still pins the bytes of a run not ended. Committed
ahead of the code (v1.1016 red commit).
"""

import ast
import contextlib
import io
import json
import os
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
BEFORE = b'{"task": "x"}\n'
OTHER = b'{"other": "process"}\n'
HELD = [None, b"", BEFORE, b'{"task": "x"}']
HELD_IDS = ["no-file", "empty", "line-end", "no-line-end"]
LINKS = pytest.mark.skipif(not hasattr(os, "symlink") or sys.platform == "win32", reason="a symbolic link")
POSIX_REPLACE = pytest.mark.skipif(sys.platform == "win32", reason="os.replace onto a file a descriptor holds open")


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


def records(tmp_path):
    """The bytes a run not ended appends to a missing FILE, in a folder of its own."""
    folder = tmp_path / "whole"
    folder.mkdir()
    (code, out, err), _ = calibrate(folder, folder / "o.jsonl")
    assert (code, err) == (0, ""), err
    return (folder / "o.jsonl").read_bytes()


def full_volume(self, path):
    raise OSError(28, "No space left on device", str(path))


def full(stats):
    return (2, "", f"error: [Errno 28] No space left on device: '{stats}'\n")


def ours(data):
    return b'"dataset_sha256"' in bytes(data)   # FILE's records, not the lock's text


def held_file(outcomes, held):
    if held is not None:
        outcomes.write_bytes(held)


def as_before(outcomes, held):
    return outcomes.read_bytes() == held if held is not None else not os.path.lexists(outcomes)


# --- another writer ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("held", [None, BEFORE], ids=["made", "line-end"])
def test_another_process_s_line_after_the_run_s_records_is_kept(tmp_path, monkeypatch, held):
    rec, outcomes = records(tmp_path), tmp_path / "o.jsonl"
    held_file(outcomes, held)

    def save(self, path):
        with open(outcomes, "ab") as handle:
            handle.write(OTHER)
        full_volume(self, path)
    monkeypatch.setattr(Stats, "save", save)
    result, stats = calibrate(tmp_path, outcomes)
    assert result == full(stats)
    assert outcomes.read_bytes() == (held or b"") + rec + OTHER   # v1.1015: as before, the other line cut too


@pytest.mark.parametrize("held", [None, BEFORE], ids=["made", "line-end"])
def test_another_process_s_line_before_the_run_s_records_is_kept(tmp_path, monkeypatch, held):
    rec, outcomes = records(tmp_path), tmp_path / "o.jsonl"
    held_file(outcomes, held)
    real, done = os.write, []

    def write(fd, data):
        if ours(data) and not done:
            done.append(fd)
            with open(outcomes, "ab") as handle:
                handle.write(OTHER)
        return real(fd, data)
    monkeypatch.setattr(os, "write", write)
    monkeypatch.setattr(Stats, "save", full_volume)
    result, stats = calibrate(tmp_path, outcomes)
    assert result == full(stats) and len(done) == 1   # v1.1015 wrote FILE through its text layer, not os.write
    assert outcomes.read_bytes() == (held or b"") + OTHER + rec


@POSIX_REPLACE
@pytest.mark.parametrize("held", [None, BEFORE], ids=["made", "line-end"])
@pytest.mark.parametrize("other", [b'{"a": 1}\n', b'{"long": "' + b"y" * 5000 + b'"}\n'], ids=["shorter", "longer"])
def test_a_file_another_process_put_in_file_s_place_is_left_byte_for_byte(tmp_path, monkeypatch, held, other):
    outcomes = tmp_path / "o.jsonl"
    held_file(outcomes, held)

    def save(self, path):
        aside = tmp_path / "aside.jsonl"
        aside.write_bytes(other)
        os.replace(aside, outcomes)
        full_volume(self, path)
    monkeypatch.setattr(Stats, "save", save)
    result, stats = calibrate(tmp_path, outcomes)
    assert result == full(stats)
    data = outcomes.read_bytes()
    assert data == other and b"\0" not in data   # v1.1015: removed, cut at the old size, or NUL-filled up to it


# --- an append that raises or is stopped ------------------------------------------------------------------------

def failing_write(monkeypatch, error):
    """``os.write`` of FILE's records writes 100 bytes, then raises ``error``."""
    real, calls = os.write, []

    def write(fd, data):
        if not ours(data):
            return real(fd, data)
        calls.append(fd)
        if len(calls) == 1:
            return real(fd, bytes(data)[:100])
        raise error
    monkeypatch.setattr(os, "write", write)
    return calls


@pytest.mark.parametrize("held", HELD, ids=HELD_IDS)
def test_an_append_that_raises_cuts_file_back_and_prints_nothing(tmp_path, monkeypatch, held):
    outcomes = tmp_path / "o.jsonl"
    held_file(outcomes, held)
    calls = failing_write(monkeypatch, OSError(28, "No space left on device"))
    result, stats = calibrate(tmp_path, outcomes)
    # from v1.1021 (row OUT3) the line names FILE; to v1.1020 `error: [Errno 28] No space left on device`
    assert result == (2, "", f"error: [Errno 28] No space left on device: '{outcomes}'\n") and len(calls) == 2
    assert as_before(outcomes, held) and not stats.exists()   # v1.1015: 100 bytes more, the last record torn
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(["r.jsonl"] + (["o.jsonl"] if held is not None else []))


@pytest.mark.parametrize("held", HELD, ids=HELD_IDS)
def test_a_stop_inside_the_append_cuts_file_back(tmp_path, monkeypatch, held):
    outcomes = tmp_path / "o.jsonl"
    held_file(outcomes, held)
    calls = failing_write(monkeypatch, KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        calibrate(tmp_path, outcomes)
    assert len(calls) == 2 and as_before(outcomes, held) and not (tmp_path / "s.json").exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(["r.jsonl"] + (["o.jsonl"] if held is not None else []))


def test_a_stop_in_the_save_never_cuts(tmp_path, monkeypatch):
    rec, outcomes = records(tmp_path), tmp_path / "o.jsonl"
    outcomes.write_bytes(BEFORE)

    def stop(self, path):
        raise KeyboardInterrupt
    monkeypatch.setattr(Stats, "save", stop)
    with pytest.raises(KeyboardInterrupt):
        calibrate(tmp_path, outcomes)
    assert outcomes.read_bytes() == BEFORE + rec and not (tmp_path / "s.json").exists()


# --- the cut's own errors and links -----------------------------------------------------------------------------

@pytest.mark.parametrize("held", [None, BEFORE], ids=["made", "line-end"])
def test_a_cut_that_raises_keeps_the_records_and_raises_the_save_s_error(tmp_path, monkeypatch, held):
    rec, outcomes = records(tmp_path), tmp_path / "o.jsonl"
    held_file(outcomes, held)
    real_remove = os.remove

    def refuse(*args):
        raise OSError(13, "Permission denied")

    def remove(path, *args, **kwargs):
        if os.path.basename(path) == "o.jsonl":
            refuse()
        return real_remove(path, *args, **kwargs)
    monkeypatch.setattr(os, "ftruncate", refuse)
    monkeypatch.setattr(os, "truncate", refuse)
    monkeypatch.setattr(os, "remove", remove)
    monkeypatch.setattr(Stats, "save", full_volume)
    result, stats = calibrate(tmp_path, outcomes)
    assert result == full(stats)   # the save's error, not the cut's
    assert outcomes.read_bytes() == (held or b"") + rec


@pytest.mark.skipif(not hasattr(os, "link"), reason="a hard link")
def test_a_second_hard_link_to_file_reads_the_cut(tmp_path, monkeypatch):
    outcomes, second = tmp_path / "o.jsonl", tmp_path / "second.jsonl"
    outcomes.write_bytes(BEFORE)
    os.link(outcomes, second)
    monkeypatch.setattr(Stats, "save", full_volume)
    result, stats = calibrate(tmp_path, outcomes)
    assert result == full(stats)
    assert outcomes.read_bytes() == BEFORE and second.read_bytes() == BEFORE and os.path.samefile(outcomes, second)


@pytest.mark.skipif(not hasattr(os, "link"), reason="a hard link")
def test_a_hard_link_another_process_made_to_a_file_the_run_made_keeps_the_records(tmp_path, monkeypatch):
    rec, outcomes, other = records(tmp_path), tmp_path / "o.jsonl", tmp_path / "other.jsonl"

    def save(self, path):
        os.link(outcomes, other)
        full_volume(self, path)
    monkeypatch.setattr(Stats, "save", save)
    result, stats = calibrate(tmp_path, outcomes)
    assert result == full(stats)
    assert not os.path.lexists(outcomes) and other.read_bytes() == rec   # only FILE's name is removed


def fds_of(monkeypatch, name="o.jsonl"):
    """Each descriptor ``os.open`` returns for a path named ``name``, with its device and inode."""
    real, seen = os.open, []

    def opener(path, *args, **kwargs):
        fd = real(path, *args, **kwargs)
        if os.path.basename(os.fspath(path)) == name:
            info = os.fstat(fd)
            seen.append((fd, info.st_dev, info.st_ino))
        return fd
    monkeypatch.setattr(os, "open", opener)
    return seen


def caller():
    """The name of the function that called the patched function's caller."""
    return sys._getframe(2).f_code.co_name


def closed(fd, dev, ino):
    try:
        info = os.fstat(fd)
    except OSError:
        return True
    return (info.st_dev, info.st_ino) != (dev, ino)   # the number reused by another file, so this one was closed


def test_a_stop_at_the_open_s_fstat_of_a_file_the_run_made_leaves_no_file(tmp_path, monkeypatch):
    outcomes, seen = tmp_path / "o.jsonl", fds_of(monkeypatch)
    real, stopped = os.fstat, []

    def fstat(fd, *args, **kwargs):
        if seen and fd == seen[0][0] and not stopped and len(seen) == 1 and caller() == "_append_outcomes":
            stopped.append(fd)
            raise KeyboardInterrupt
        return real(fd, *args, **kwargs)
    monkeypatch.setattr(os, "fstat", fstat)
    with pytest.raises(KeyboardInterrupt):
        calibrate(tmp_path, outcomes)
    assert len(stopped) == 1 and not os.path.lexists(outcomes) and not (tmp_path / "s.json").exists()
    assert closed(*seen[0])


@pytest.mark.parametrize("case", ["not-ended", "save-raises", "append-raises", "made-save-raises"])
def test_the_descriptor_is_closed_after_every_run(tmp_path, monkeypatch, case):
    outcomes = tmp_path / "o.jsonl"
    if case != "made-save-raises":
        outcomes.write_bytes(BEFORE)
    seen = fds_of(monkeypatch)
    if case in ("save-raises", "made-save-raises"):
        monkeypatch.setattr(Stats, "save", full_volume)
    if case == "append-raises":
        failing_write(monkeypatch, OSError(28, "No space left on device"))
    result, stats = calibrate(tmp_path, outcomes)
    assert result[0] == (0 if case == "not-ended" else 2)
    assert len(seen) == 1 and closed(*seen[0])


def test_a_file_the_run_made_is_removed_only_once_its_descriptor_is_closed(tmp_path, monkeypatch):
    outcomes, seen = tmp_path / "o.jsonl", fds_of(monkeypatch)
    real, removals = os.remove, []

    def remove(path, *args, **kwargs):
        if os.path.basename(os.fspath(path)) == "o.jsonl":
            removals.append(closed(*seen[0]))   # Windows refuses to remove a file a descriptor holds open
        return real(path, *args, **kwargs)
    monkeypatch.setattr(os, "remove", remove)
    monkeypatch.setattr(Stats, "save", full_volume)
    result, stats = calibrate(tmp_path, outcomes)
    assert result == full(stats) and removals == [True] and not os.path.lexists(outcomes)


@LINKS
def test_a_file_the_run_made_through_a_link_to_a_folder_is_removed_and_the_link_kept(tmp_path, monkeypatch):
    real = tmp_path / "real"
    real.mkdir()
    via = tmp_path / "via"
    via.symlink_to(real, target_is_directory=True)
    monkeypatch.setattr(Stats, "save", full_volume)
    result, stats = calibrate(tmp_path, via / "o.jsonl")
    assert result == full(stats)
    assert via.is_symlink() and list(real.iterdir()) == []


@LINKS
def test_a_file_the_run_made_through_a_dangling_link_is_removed_and_the_link_kept(tmp_path, monkeypatch):
    link = tmp_path / "o.jsonl"
    link.symlink_to("target.jsonl")
    monkeypatch.setattr(Stats, "save", full_volume)
    result, stats = calibrate(tmp_path, link)
    assert result == full(stats)
    assert link.is_symlink() and not (tmp_path / "target.jsonl").exists()


def test_a_run_not_ended_appends_as_v1_1015(tmp_path):
    rec, outcomes = records(tmp_path), tmp_path / "o.jsonl"
    outcomes.write_bytes(b'{"task": "x"}')
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert (code, err) == (0, "") and stats.is_file()
    assert outcomes.read_bytes() == b'{"task": "x"}' + os.linesep.encode() + rec


# --- the code ---------------------------------------------------------------------------------------------------

TRY = ("try:\n    if records is not None:\n        try:\n            _append_outcomes(outcomes_path, records, appended)\n"
       "        except BaseException:\n            _cut_outcomes(outcomes_path, appended)\n            raise\n"
       "    try:\n        merged.save(stats_path)\n    except Exception:\n        if records is not None:\n"
       "            _cut_outcomes(outcomes_path, appended)\n        raise\nfinally:\n    _close_outcomes(appended)")


def test_the_append_and_the_save_sit_in_one_try_that_closes_the_descriptor():
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    [func] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_calibrate"]
    texts = [ast.unparse(n) for n in func.body]
    [at] = [i for i, x in enumerate(texts) if x == TRY]
    # from v1.1027 (row CAL10a) with the cut line to cut, `trim`, and the record of its cut, `trimmed`
    assert texts[at - 1] == ("appended = {'made': [], 'opened': [], 'at_open': [], 'wrote': [], 'closed': [], "
                             "'trim': trim, 'trimmed': []}")
    assert texts[at - 2] == "merged.record_items(keys)"
    assert not hasattr(cli, "_outcomes_size")
    source = ast.unparse([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_append_outcomes"][0])
    assert "os.O_EXCL" in source and "os.linesep" in source and "map(os.write" in source and ".open(" in source


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1016 own bytes (row CAL9b, review iter-973; 10 v1.1015): v1.1015's cut back took FILE to the size `_outcomes_size` read by path before the append, or removed FILE when there was none, so it also cut another process's lines appended after that read, removed a FILE another process made in that instant, cut a FILE another process replaced by a longer one at the old size, likely inside a record, and filled one replaced by a shorter one with NUL bytes up to that size, a FILE at which `promote --outcomes FILE` stops with exit 2; when the other writer is a `calibrate` into another stats file whose save is done, its records are cut and its rerun refused by v1.990's line, v1.1014's loss back. And v1.1015's append was outside the cut's cover, so an append that raised, a full volume say, left the records written so far, the last perhaps cut short with no line end, and the stats file as it was, exit 2 with nothing on stdout.",
    "  - v1.1016 append: the run opens FILE on a descriptor of its own by `os.open`, with `O_WRONLY | O_APPEND | O_CREAT | O_EXCL` first, so whether the run made FILE comes from the open, then, when FILE exists, with `O_WRONLY | O_APPEND`, and, when that finds no file because FILE is a dangling link, with the first flags on `os.path.realpath(FILE)`, the link's target, which the run then made; `O_BINARY` where the platform has it, and mode `0o666` less the umask, as v1.1015's open made it. It takes `os.fstat` of the descriptor once it is open, and writes v1.602's line end, when FILE's last byte, read as at v1.1015, is no line end, and every record as UTF-8 bytes by `os.write` until all are written, each line end `os.linesep`, as v1.1015's text layer wrote it, so FILE's bytes are v1.1015's on every platform; no text layer holds bytes past a failed write to write them at its close, after a cut. The descriptor, the stat and each count `os.write` returns are kept inside the one C call that makes them (`list.extend` over `map`), as 4.3 v1.1004's save keeps its descriptor, so no stop falls between a call and its record (on CPython, for a stop a Python signal handler raises).",
    "  - v1.1016 cut back: an `Exception` of the append, a stop inside it (`_Stopped` or `KeyboardInterrupt`, which comes before the save starts, so before its replace) or an `Exception` of the save cuts FILE back on that descriptor before its close: `os.fstat` of it, and only when that size is the size at the open (0 for a FILE the run made, which `O_EXCL` made empty, so a stop or error before the open's `os.fstat` is kept still cuts) plus the bytes the run wrote, so no process has added a byte to that file since the open, before or after the run's bytes, `os.ftruncate` to the size at the open, or, when the run made FILE, the descriptor closed and `os.path.realpath(FILE)` removed only while `os.stat` of it gives the descriptor's device and inode. Otherwise FILE is left as it is: the run's records beside another process's lines, and a FILE another process replaced or made is never cut or removed, since the descriptor's file is not the one FILE names (a replaced FILE's old file is cut, which only another name of it reads). The run then raises the error or the stop it met, so an append that raises exits 2 with its error line and nothing on stdout, and FILE as it was. A stop from the save's start on never cuts, as at v1.1015, since after the replace a cut would bring back v1.1014's loss: a stop from the append's end to the replace leaves FILE holding the records once and the stats file as it was, and one after the replace the new stats file with the digest and FILE the records.",
    "  - v1.1016 limits: the check and the cut are two calls, so a byte another process appends between them is cut too, and a byte it appends to a FILE the run made, between the device and inode check and the removal, is removed with it. A FILE the check leaves holds the run's records, so that run does not write nothing: the run again appends them a second time, which `promote` reads once (v1.1015 a record twice), as after the cut's own `OSError`, which is still not raised, the run's error is. A second hard link to FILE reads the cut, since the file is cut, and a hard link another process made to a FILE the run made keeps the records, since only FILE's name is removed. `os.path.realpath` is taken at the cut, so a link changed after the open is followed to where it points then, and the device and inode check leaves a file that is not the descriptor's. On Windows `st_ino` may be 0 on some volumes, so there the check passes for any file, and a file another process holds may refuse the cut or the removal, its error not raised. FILE is not `fsync`ed (row CAL9c).",
    "  - v1.1016 earlier words: v1.1015 order's `cuts FILE back to its bytes before the append, or removes it, a link's target, when the run made it` and v1.1015 code's `_outcomes_size`, `_cut_outcomes(FILE, size)` and `_append_outcomes(FILE, records)`, with v1.1015 unchanged's `_append_outcomes`, hold to v1.1015; from v1.1016 `_outcomes_size` is gone, `_append_outcomes` takes `appended` and writes on its own descriptor, and the cut is v1.1016's. v1.1015 limits' `a run ended inside its append, by SIGKILL, a power loss or a full volume, leaves the records it has written` holds from v1.1016 for SIGKILL and a power loss, while a full volume's error and a stop inside the append cut back. v1.1014 printed on an append error the tables and `wrote` first and had saved the stats file, since its append came after the save; v1.1015 printed nothing and saved no stats file, and v1.1016 prints nothing and cuts FILE back, so writes nothing, as v1.1015 order says of a save that raises. v1.1015 order's `which 4.3 v1.1000's .save does only before its replace` holds for a stats path that is a regular file or missing, not for one that exists and is no regular file, which `.save` writes by `write_text` and which may raise after writing part, nor for an `Exception` a caller's own signal handler raises after the replace, after which the cut drops records whose digest the stats file holds. v1.1015 tests' `and, on 3.14, one under a folder the user may not search` names no test of tests/test_calibrate_append_first_v1_1015.py: that case is tests/test_calibrate_regular_v1_997.py's `test_a_stats_file_under_a_folder_the_user_may_not_search_still_gets_the_systems_line`, which on every Python finds no FILE made and no byte changed.",
    "  - v1.1016 unchanged: every check, refusal, line, exit code and byte of a run that meets no error and no stop, FILE's bytes among them, so every README transcript and evidence file; every run without `--outcomes`; a run ended by SIGKILL or a power loss, and a stop from the save's start on, as at v1.1015; `model_routing.__all__`.",
    "  - v1.1016 code: `_cmd_calibrate` (model_routing/cli.py) keeps one dict, `appended` (not `held`, the v1.999 prefix's digest), and in one `try` whose `finally` calls `_close_outcomes(appended)` calls, when `--outcomes` is given, `_append_outcomes(FILE, records, appended)` in a `try` whose `except BaseException` calls `_cut_outcomes(FILE, appended)` and raises, and then `merged.save(stats_path)` in v1.1015's `try`, whose `except Exception` calls `_cut_outcomes(FILE, appended)`; `_append_outcomes` opens and writes as v1.1016 append says, `_cut_outcomes` cuts as v1.1016 cut back says, with an `OSError` swallowed, and `_close_outcomes` closes the descriptor once.",
    "  - v1.1016 tests (tests/test_calibrate_own_bytes_v1_1016.py): a save that raises, patched to an `OSError` of a full volume, with another process's line appended to FILE before the run's records and after them, FILE existing or made by the run, each leaving FILE the bytes before, the run's records and that line in their order; a hard link another process made to a FILE the run made keeping the records; FILE replaced in the save by a shorter file and by a longer one, each left byte for byte with no NUL byte, a FILE the run made among them; an append patched to write part of its bytes and then raise a full volume's `OSError`, and one patched to raise `KeyboardInterrupt`, each exiting 2 with the error line and nothing on stdout, or raising the stop, FILE's bytes as they were and no FILE when the run made it; the cut's `os.ftruncate` and `os.remove` patched to raise, the save's error raised and FILE holding the records; a second hard link to FILE reading the cut, and a FILE reached through a link to a folder removed when the run made it, the link kept; a stop in the save leaving FILE holding the records; a stop at the open's `os.fstat` of a FILE the run made leaving no FILE; the descriptor closed after every run and before a made FILE's removal; the code's statements; and the spec, CHANGELOG and Status lines. FILE's bytes of a run not ended are still pinned by tests/test_calibrate_append_first_bytes_v1_1015.py.",
]
LINE = "- v1.1016 (2026-12-17): spec, code and tests (10, row CAL9b, review iter-973 should-fix 1, 2, 3 and 5). `calibrate --outcomes FILE` appends on a descriptor of its own and, on an error or a stop in the append or an error of the save, cuts FILE back by the bytes it wrote only while that file holds no other process's bytes, so another writer's lines and a FILE replaced or made meanwhile are left as they are. An append that raises now writes nothing, and every README transcript and evidence file is unchanged."
CLAUSE = "v1.1016, spec, code and tests: `calibrate --outcomes FILE` cuts FILE back by its own bytes only while no other process has written to it, and on an error or a stop in the append too (row CAL9b)"


def test_the_spec_items_follow_v1_1015_s_and_precede_promote():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1015 tests (tests/test_calibrate_append_first_v1_1015.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1017 (row CAL10) its items follow v1.1016's, before v1.603's promote bullet
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1017 cut last line (row CAL10, SCOUT iter 970; ")
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1016_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_line_ends_the_file_and_the_status_line_leads_with_v1_1016 until v1.1017 (row
    # CAL10), whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1016_and_its_clause_comes_second_in_the_status_line until v1.1020 (row ARGS1),
    # whose clause pushed v1.1015's off, so v1.1016's was the line's last, and
    # test_the_changelog_holds_v1_1016_and_its_clause_ends_the_status_line until v1.1021 (row OUT3), whose
    # clause pushed v1.1016's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-187] == LINE and len(LINE.encode("utf-8")) <= 600 and LINE.isascii()
    assert changelog[-186].startswith("- v1.1017 (2026-12-17): ")
    assert not any(d in LINE for d in NO_DASH)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1016, " not in status and "(row CAL9b)" not in status  # from v1.1021 (row OUT3)
    assert "; v1.1015, " not in status and "(row CAL9)" not in status  # from v1.1020 (row ARGS1)
    assert status.count("; v1.") == 4 and status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert "; v1.1011, " not in status and "(row CAL8a)" not in status
    assert "; v1.1012, " not in status and "(row CAL7d)" not in status  # from v1.1017 (row CAL10)
