"""DESIGN 4.3 v1.1000 (row STATS1, SCOUT iter 950): `Stats.save` writes the stats file whole or not at all.

To v1.999 `.save` wrote by one `Path(path).write_text`, truncating the file and writing into it in place, so a second
process loading it during a save could read it empty (a SCOUT iter 950 probe: 3 of 188 loads failed with `not JSON`)
and a save cut short left a cut file. From v1.1000 it writes v1.999's bytes to a new file in the target's folder,
`fsync`s it and `os.replace`s it over the target, a symbolic link followed; any failure removes the new file and
leaves the old one, and an `OSError` names the stats file as given. Committed ahead of the code (v1.1000 red commit).

From review iter-952 (must-fix 1, should-fix 1 to 3) a link at the end is followed by `os.readlink`, never
`os.path.realpath`, so a `..` after a missing folder is walked as v1.999's open walked it; the new file's name is
`.stats-<16 hex digits>.tmp` whatever the target's; the mode is copied after the write; and a failed removal of
the new file leaves it.
"""

import errno
import os
import re
import stat
import sys
from pathlib import Path

import pytest

from model_routing.cli import main
from model_routing.stats import Stats

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
POSIX = pytest.mark.skipif(os.name != "posix", reason="POSIX modes, links and open files")
POSIX_USER = pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0,
                                reason="a POSIX user other than root, whom no mode refuses")
# from v1.1031 (row STATS2) T, 16 hex digits of the sha256 of the target's name, and then os.urandom's 16, so 44
# bytes whatever the target's name; to v1.1030 r"\.stats-[0-9a-f]{16}\.tmp", 27 bytes
TEMP = re.compile(r"\.stats-[0-9a-f]{16}-[0-9a-f]{16}\.tmp")


def rich():
    s = Stats()
    s.add("t", "v/a", 9, 10, input_tokens=1200, output_tokens=300, token_trials=10)
    s.add("t", "v/b", 4, 5)
    s.add_workflow_runs("w", (("draft", "v/a"), ("check", "v/b")), 3, 4, 0.25)
    s.record_results("ab" * 32)
    return s


SAVED = b'{\n  "stats": [\n    {\n      "task": "t",\n      "model": "v/a",\n      "successes": 9,\n      "trials": 10,\n      "input_tokens": 1200,\n      "output_tokens": 300,\n      "token_trials": 10\n    },\n    {\n      "task": "t",\n      "model": "v/b",\n      "successes": 4,\n      "trials": 5\n    }\n  ],\n  "workflow_runs": [\n    {\n      "workflow": "w",\n      "routes": [\n        {\n          "step": "draft",\n          "route": "v/a"\n        },\n        {\n          "step": "check",\n          "route": "v/b"\n        }\n      ],\n      "successes": 3,\n      "trials": 4,\n      "cost_usd": 0.25\n    }\n  ],\n  "results_sha256": [\n    "abababababababababababababababababababababababababababababababab"\n  ]\n}\n'  # v1.999's `.save` of rich(), each "\n" as os.linesep


def saved():
    return SAVED.replace(b"\n", os.linesep.encode("ascii"))


def old_file(folder):
    """A stats file of one row in ``folder``, its bytes and its inode."""
    path = folder / "stats.json"
    small = Stats()
    small.add("t", "v/a", 1, 2)
    small.save(path)
    return path, path.read_bytes(), os.stat(path).st_ino


def listing(folder):
    return sorted(os.listdir(folder))


def oserror_naming(exc, code, path):
    assert exc.errno == code and exc.filename == str(path) and exc.filename2 is None
    assert str(exc) == f"[Errno {code}] {os.strerror(code)}: '{path}'"
    assert isinstance(exc.__cause__, OSError)


def test_the_bytes_are_v1_999_s_for_a_new_file_and_over_an_old_one(tmp_path):
    new = tmp_path / "stats.json"
    rich().save(new)
    assert new.read_bytes() == saved() and listing(tmp_path) == ["stats.json"]
    rich().save(new)
    assert new.read_bytes() == saved() and listing(tmp_path) == ["stats.json"]


def test_the_new_file_is_beside_the_target_and_replaces_it(tmp_path, monkeypatch):
    path, _, _ = old_file(tmp_path)
    real, seen = os.replace, []

    def spy(src, dst, *args, **kwargs):
        seen.append((os.fspath(src), os.fspath(dst), Path(src).read_bytes()))
        return real(src, dst, *args, **kwargs)
    with monkeypatch.context() as m:
        m.setattr(os, "replace", spy)
        rich().save(path)
    [(src, dst, data)] = seen
    assert TEMP.fullmatch(Path(src).name) and Path(src).parent == path.parent
    assert dst == os.fspath(path) and data == saved()
    assert path.read_bytes() == saved() and listing(tmp_path) == ["stats.json"]


def _part_then_full(real, calls):
    def write(fd, data):
        if not calls:
            calls.append(real(fd, bytes(data[:100])))
            return calls[-1]
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
    return write


def _raise(code, *names):
    def fail(*args, **kwargs):
        raise OSError(code, os.strerror(code), *names)
    return fail


@pytest.mark.parametrize("step", ["write", "fsync", "replace"])
def test_a_save_that_fails_leaves_the_old_file_and_no_other_and_names_the_path(tmp_path, monkeypatch, step):
    path, before, inode = old_file(tmp_path)
    calls = []
    if step == "write":
        patch, code = _part_then_full(os.write, calls), errno.ENOSPC
    elif step == "fsync":
        patch, code = _raise(errno.EIO), errno.EIO
    else:
        patch, code = _raise(errno.EBUSY, "a", "b"), errno.EBUSY
    with monkeypatch.context() as m:
        m.setattr(os, step, patch)
        with pytest.raises(OSError) as info:
            rich().save(path)
    oserror_naming(info.value, code, path)
    assert path.read_bytes() == before and os.stat(path).st_ino == inode
    assert listing(tmp_path) == ["stats.json"]
    assert calls == ([100] if step == "write" else [])


def test_a_failed_removal_leaves_the_new_file_and_raises_the_first_error(tmp_path, monkeypatch):
    path, before, inode = old_file(tmp_path)
    with monkeypatch.context() as m:
        m.setattr(os, "fsync", _raise(errno.EIO))
        m.setattr(os, "unlink", _raise(errno.EACCES))
        with pytest.raises(OSError) as info:
            rich().save(path)
    oserror_naming(info.value, errno.EIO, path)
    [left] = [x for x in listing(tmp_path) if x != "stats.json"]
    assert TEMP.fullmatch(left) and (tmp_path / left).read_bytes() == saved()
    assert path.read_bytes() == before and os.stat(path).st_ino == inode


@POSIX
def test_a_file_opened_before_a_save_reads_the_old_bytes_after_it(tmp_path):
    path, before, inode = old_file(tmp_path)
    with open(path, "rb") as handle:
        rich().save(path)
        assert handle.read() == before
    assert path.read_bytes() == saved() and os.stat(path).st_ino != inode


@POSIX
def test_a_save_through_a_link_keeps_the_link_and_replaces_its_target(tmp_path):
    target, before, inode = old_file(tmp_path)
    link = tmp_path / "link.json"
    link.symlink_to(target.name)
    rich().save(link)
    assert link.is_symlink() and os.readlink(link) == target.name
    assert target.read_bytes() == saved() and os.stat(target).st_ino != inode
    assert listing(tmp_path) == ["link.json", "stats.json"]


@POSIX
def test_a_save_through_a_dangling_link_makes_its_target(tmp_path):
    link = tmp_path / "link.json"
    link.symlink_to("stats.json")
    rich().save(link)
    assert link.is_symlink() and (tmp_path / "stats.json").read_bytes() == saved()
    assert listing(tmp_path) == ["link.json", "stats.json"]


@POSIX
def test_a_path_through_a_missing_folder_and_dotdot_raises_as_at_v1_999(tmp_path):
    path, before, inode = old_file(tmp_path)
    given = os.path.join(str(tmp_path), "missing", "..", "stats.json")
    with pytest.raises(FileNotFoundError) as info:
        rich().save(given)
    assert str(info.value) == f"[Errno 2] No such file or directory: '{given}'"
    assert path.read_bytes() == before and os.stat(path).st_ino == inode and listing(tmp_path) == ["stats.json"]


@POSIX
def test_a_dangling_link_through_a_missing_folder_and_dotdot_raises_as_at_v1_999(tmp_path):
    path, before, inode = old_file(tmp_path)
    link = tmp_path / "link.json"
    link.symlink_to(os.path.join("missing", "..", "stats.json"))
    with pytest.raises(FileNotFoundError) as info:
        rich().save(link)
    assert str(info.value) == f"[Errno 2] No such file or directory: '{link}'"
    assert path.read_bytes() == before and os.stat(path).st_ino == inode
    assert link.is_symlink() and os.readlink(link) == os.path.join("missing", "..", "stats.json")
    assert listing(tmp_path) == ["link.json", "stats.json"]


def test_a_name_of_255_bytes_is_saved_new_and_over_itself(tmp_path):
    path = tmp_path / ("s" * 250 + ".json")
    rich().save(path)
    rich().save(path)
    assert path.read_bytes() == saved() and listing(tmp_path) == [path.name]


@POSIX
def test_a_hard_link_keeps_the_old_bytes(tmp_path):
    path, before, _ = old_file(tmp_path)
    other = tmp_path / "other.json"
    os.link(path, other)
    rich().save(path)
    assert other.read_bytes() == before and path.read_bytes() == saved()


@POSIX
def test_an_old_file_s_mode_is_kept_and_a_new_file_s_is_write_text_s(tmp_path):
    path, _, _ = old_file(tmp_path)
    os.chmod(path, 0o640)
    rich().save(path)
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o640
    fresh, plain = tmp_path / "fresh.json", tmp_path / "plain.json"
    rich().save(fresh)
    plain.write_text("x", encoding="utf-8")
    assert stat.S_IMODE(os.stat(fresh).st_mode) == stat.S_IMODE(os.stat(plain).st_mode)


@POSIX_USER
def test_a_set_user_id_mode_is_kept(tmp_path):
    path, _, _ = old_file(tmp_path)
    os.chmod(path, 0o4755)
    if stat.S_IMODE(os.stat(path).st_mode) != 0o4755:
        pytest.skip("this file system keeps no set-user-ID bit")
    rich().save(path)
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o4755


@POSIX_USER
def test_a_file_the_user_may_not_write_is_refused_as_at_v1_999(tmp_path):
    path, before, inode = old_file(tmp_path)
    os.chmod(path, 0o444)
    with pytest.raises(PermissionError) as info:
        rich().save(path)
    assert str(info.value) == f"[Errno 13] Permission denied: '{path}'"
    assert path.read_bytes() == before and os.stat(path).st_ino == inode and listing(tmp_path) == ["stats.json"]


def test_a_folder_and_a_missing_folder_raise_as_at_v1_999(tmp_path):
    folder = tmp_path / "folder"
    folder.mkdir()
    with pytest.raises(IsADirectoryError if os.name == "posix" else OSError):
        rich().save(folder)
    missing = tmp_path / "missing" / "stats.json"
    with pytest.raises(FileNotFoundError) as info:
        rich().save(missing)
    assert str(info.value) == f"[Errno 2] No such file or directory: '{missing}'"
    assert listing(tmp_path) == ["folder"] and listing(folder) == []


def test_the_null_device_takes_the_bytes_as_at_v1_999():
    rich().save(os.devnull)
    assert os.path.exists(os.devnull) and not os.path.isfile(os.devnull)


class Unwritable:
    """The folder made readable and searchable but not writable, then writable again."""

    def __init__(self, folder):
        self.folder = folder

    def __enter__(self):
        self.folder.chmod(0o500)
        return self.folder

    def __exit__(self, *exc):
        self.folder.chmod(0o700)
        return False


@POSIX_USER
def test_a_stats_file_in_a_folder_the_user_may_not_write_is_refused_by_save(tmp_path):
    folder = tmp_path / "locked"
    folder.mkdir()
    path, before, inode = old_file(folder)
    with Unwritable(folder):
        with pytest.raises(PermissionError) as info:
            rich().save(path)
    oserror_naming(info.value, errno.EACCES, path)
    assert path.read_bytes() == before and os.stat(path).st_ino == inode and listing(folder) == ["stats.json"]


@POSIX_USER
def test_calibrate_into_a_stats_file_in_a_folder_the_user_may_not_write_exits_2_naming_it(tmp_path, capsys):
    folder = tmp_path / "locked"
    folder.mkdir()
    stats = folder / "stats.json"
    first, second = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    first.write_text('{"task": "t", "model": "v/a", "correct": true}\n', encoding="utf-8")
    second.write_text('{"task": "t", "model": "v/a", "correct": false}\n', encoding="utf-8")
    assert main(["calibrate", "--results", str(first), "--stats", str(stats)]) == 0
    capsys.readouterr()
    before = stats.read_bytes()
    with Unwritable(folder):
        code = main(["calibrate", "--results", str(second), "--stats", str(stats)])
    out, err = capsys.readouterr()
    assert (code, out, err) == (2, "", f"error: [Errno 13] Permission denied: '{stats}'\n")
    assert stats.read_bytes() == before and listing(folder) == ["stats.json"]


ITEMS = [
    '- v1.1000 a stats file saved whole (row STATS1, SCOUT iter 950): to v1.999 `.save(path)` wrote the file by one `Path(path).write_text`, which truncates it and writes into it in place, so a second process loading it during a save could read it empty or cut, and a save cut short, by a full disk or a killed process, left a cut file where the counts were. By a SCOUT iter 950 probe, with a stats file of 20,000 keys (2,284,910 bytes) saved 150 times in 10 s while a second process called `Stats.load` on it in a loop, 185 loads passed and 3 failed with `not JSON: Expecting value: line 1 column 1 (char 0)`. From v1.1000 `.save` writes the file whole or not at all.',
    "  - v1.1000 save: `.save` builds v1.999's text and writes its bytes, each line feed as `os.linesep` and the whole in UTF-8, as v1.999's `write_text` wrote them, so the file's bytes are v1.999's for the same Stats. It follows each symbolic link at the end of the path by `os.readlink`, joined to the link's folder as given and never normalized, so every folder is walked by the system as v1.999's open walked it, a `..` after a missing folder too (review iter-952 must-fix 1), and makes a new file in the folder of the path so found, named `.stats-<16 hex digits>.tmp`, 27 bytes whatever the target's name, so a name its folder allows is never made too long (should-fix 1), by `os.open` with `O_WRONLY | O_CREAT | O_EXCL` (and `O_BINARY` where `os` has it) and mode `0o666`, so it gets the mode a new file got at v1.999, `0o666` less the umask; when the target exists the new file gets its mode by `os.chmod` once every byte is written by `os.write`, since a write may clear the set-user-ID and set-group-ID bits (should-fix 2). It calls `os.fsync` on it, closes it and `os.replace`s it over the target, so a link stays a link and its target is the new file.",
    "  - v1.1000 checks, before the new file: `os.stat(path)`, which follows a link as v1.999's open did, so its `OSError`, for a folder on the path the user may not search or a loop of links, is raised as it comes, and a missing path, a dangling link's too, makes a new file where its folder, as walked, exists. A path that exists and is no regular file, a folder, a device such as the null device or a named pipe, is written by v1.999's one `write_text`, since none of them can be replaced whole: a folder raises v1.999's `IsADirectoryError`, and a device or a pipe takes the bytes as at v1.999. An existing regular file is opened by `os.open(path, os.O_WRONLY)` and closed, nothing written, so one the user may not write raises v1.999's `PermissionError` naming the path and is never replaced.",
    "  - v1.1000 failure: an exception from the new file's creation to the replace, a full disk in `os.write` say, closes and removes the new file, so the folder holds what it held unless that removal fails too, when the new file is left (should-fix 3), and the stats file keeps its bytes, mode and inode; an `OSError` among them is raised again as `OSError(errno, strerror, path)`, the path as given, which Python makes the subclass of that errno, with the first as its cause, so `calibrate`'s `error:` line names the stats file and never the new file, and a missing folder gives v1.999's `[Errno 2] No such file or directory: '<path>'`.",
    "  - v1.1000 readers and links: a process that opened the old file before the replace reads the old bytes whole, and one that opens the path after it the new ones, so a router that reloads the file while `calibrate` saves it reads one or the other; a hard link to the old file keeps the old bytes, since from the replace the path names a new file; the new file belongs to the user who saved it, with the group the folder gives a new file, and the old file's extended attributes and access lists are not carried.",
    "  - v1.1000 limits: the folder is not `fsync`ed, so the rename's durability is not promised: a power loss soon after a save may leave the old file, whole, or, for a stats file that did not exist, no file (should-fix 3); a process killed between the new file's creation and the replace leaves the new file beside a whole stats file, and nothing reads or removes it; a stats file in a folder the user may not write, which v1.999 wrote in place, and one that cannot be renamed over, such as a single file mounted into a container, now raise the `OSError` naming the path, the stats file unchanged; on Windows a save while another process holds the file open raises `PermissionError`; and two saves at once each write a whole file and the later replace wins, so the other's trials are lost (row CAL6).",
    "  - v1.1000 not in this version: `pairs`' and `consensus-labels`' outputs (10 v1.615) still open every path first and then truncate and write each in place, since v1.615 leaves every file as it was when one cannot be opened and lets a device serve, and a router does not reload them; `calibrate --outcomes` still appends to FILE, since an append never rewrites the lines before it, so a cut append can cut only its own lines. `.save` is the one writer of a stats file in model_routing/, called by `calibrate` and by the demo.",
    "  - v1.1000 unchanged: the saved bytes, `Stats.load`, `.merge`, every `select`, `plan`, `promote`, `drift`, `report` and `evaluate` result, every README transcript and the demo's files, since the bytes are v1.999's; every save v1.999 made and every error it raised, but for a stats file in a folder the user may not write or one that cannot be renamed over; `model_routing.__all__`.",
    "  - v1.1000 docs: README's package line says `about 14,000 lines`, since model_routing/*.py is 13,551 lines, past the 13,500 that rounds to `about 13,000` (5.2's package-line rule, tests/test_health_readme.py, tests/test_readme_trim.py's `without_v1_1000`).",
    '  - v1.1000 code: `.save` hands its text to `_save_whole(path, text)` (model_routing/stats.py), which makes the checks, the write and the replace above, finding the path that ends in no link by `_link_end(path)`; the 16 hex digits are `os.urandom(8).hex()`.',
    "  - v1.1000 tests (tests/test_stats_save_whole_v1_1000.py): the bytes of a Stats with tokens, a workflow run and a results digest are v1.999's, for a new file and over an old one, and no other file is left; a save whose `os.write` raises `ENOSPC` after some bytes, one whose `os.fsync` raises and one whose `os.replace` raises each leave the old file's bytes and inode and no other file in the folder, raising the error naming only the path; the new file's name and folder; a file opened before a save reads the old bytes after it, the path the new ones, by a new inode; a save through a symbolic link keeps the link and replaces its target, and one through a dangling link makes the target; a path through a missing folder and `..`, and a dangling link to one, raise v1.999's error naming the path with the file the folder walk skips unchanged; a 255-byte name is saved; a set-user-ID mode is kept; a hard link keeps the old bytes; an old file's mode is kept and a new file's is `write_text`'s; a file the user may not write, a folder, a missing folder and the null device as at v1.999; an existing stats file in a folder the user may not write refused by `.save` and by `calibrate`, exit 2, naming it; and this clause, the CHANGELOG line and the Status line.",
]
LINE = "- v1.1000 (2026-12-16): spec, code, docs and tests (4.3, 5.2, row STATS1, SCOUT iter 950). `Stats.save` writes the stats file's bytes to a new file in its folder, a symbolic link followed, `fsync`s it and `os.replace`s it over the path, so a process loading it during a save reads the old or the new file whole and a save that fails leaves the old file, where v1.999 truncated and wrote it in place. The bytes and every other output are v1.999's, but a stats file in a folder the user may not write is refused, and README's package line says `about 14,000 lines` (5.2 v1.850)."
CLAUSE = 'v1.1000, spec, code, docs and tests: `Stats.save` writes the stats file to a new file beside it and renames it over the path, so a process loading it during a save reads a whole file and a save that fails leaves the old one, where v1.999 truncated it and wrote it in place (row STATS1)'


def test_design_4_3_holds_v1_1000_after_v1_990():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("### 4.3 "):text.index("### 4.4 ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - Unchanged: every `select`, `plan`, `promote`, `drift`, "
                                                           "`report` and `evaluate` result, since no rule reads the record;")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1004 (row STATS1b) v1.1004's items follow, then the blank lines before 4.4
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1004 stop (row STATS1b, review iter-955 should-fix 3; 4.3 v1.1000): ")
    assert lines[-2:] == ["", ""]
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_changelog_holds_v1_1000_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1000_and_the_status_line_leads_with_it until v1.1001 (row CAL6),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1000_and_its_clause_comes_second_in_the_status_line until v1.1004 (row STATS1b),
    # whose clause pushed v1.999's off, so v1.1000's was the line's last, and
    # test_the_changelog_holds_v1_1000_and_its_clause_ends_the_status_line until v1.1005 (row DOC112), whose
    # clause pushed v1.1000's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-205] == LINE
    assert changelog[-206].startswith("- v1.999 (2026-12-16): ")
    assert sum(x.startswith("- v1.1000 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.1000, " not in status and "(row STATS1)" not in status and CLAUSE not in status  # from v1.1005
    assert "; v1.999, " not in status and "(row CAL5)" not in status  # from v1.1004 (row STATS1b)
    assert "; v1.996, " not in status and "(row CAL4)" not in status  # from v1.1001 (row CAL6)
    assert "; v1.995, " not in status and "(row CAL3b)" not in status  # v1.1000's clause pushed v1.995's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
