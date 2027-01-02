"""DESIGN 10 v1.997 (row CAL4a, review iter-947 nits 1 and 2): `calibrate --outcomes FILE` refuses a FILE that is
no regular file, and one under a folder the user may not search, alike on every Python, before any write.

To v1.996 a named pipe or a device node passed v1.996's check, so the run saved the stats file and then waited on a
pipe with no reader, or appended to a pipe with one or to the null device with exit 0; and a FILE under a folder the
user may not search exited 2 with the system's line on Python 3.10 to 3.13 and with v1.996's line naming another
reason on 3.14. From v1.997 such a FILE exits 2 with `error: --outcomes FILE cannot be appended to: REASON`, REASON
`it is not a regular file` or `a folder on its path may not be searched`, nothing on stdout and no file created or
changed. Committed ahead of the code (v1.997 red commit).

From review iter-948 (must-fix 1, should-fix 1 to 3) v1.997 also asks v1.996's folder questions of FILE's folder as
given, so `missing/../FILE`, `afile/../FILE` and `locked/../FILE`, which the open walks through that folder while
`Path.resolve()` drops it, are refused before any write; the stats file is read as at v1.996; and a bound Unix
socket and a read-only pipe held open for reading are cases too. Committed ahead of that code.

From v1.998 (row SAME1) v1.998's CHANGELOG line follows v1.997's and its Status clause leads, so the Status test
says v1.997's clause comes second; v1.998's sub-bullets are under v1.612, so v1.997's still end 10's calibrate
bullet.

From v1.999 (row CAL5) v1.999's sub-bullets follow v1.997's under 10's calibrate bullet, so the placement
test says so.
"""

import os
import socket
import stat
import sys
from pathlib import Path

import pytest

from test_calibrate_append_v1_996 import POSIX_USER, calibrate, cannot, first_stats, names, results_in
from test_cli_gzip_outcomes_v1_968 import snapshot

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
FIFO = pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs os.mkfifo")
UNIX = pytest.mark.skipif(not hasattr(socket, "AF_UNIX"), reason="needs AF_UNIX sockets")
NOT_REGULAR = "it is not a regular file"
SEARCH = "a folder on its path may not be searched"


def null_device():
    """``os.devnull`` as a Path, or a skip where it is no character device."""
    try:
        is_char = stat.S_ISCHR(os.stat(os.devnull).st_mode)
    except OSError:
        is_char = False
    if not is_char:
        pytest.skip("os.devnull is no character device here")
    return Path(os.devnull)


def a_pipe(d):
    os.mkfifo(d / "pipe")
    return d / "pipe"


def link_to_a_pipe(d):
    os.mkfifo(d / "pipe")
    (d / "link").symlink_to(d / "pipe")
    return d / "link"


def held_open(path):
    """A reader on the pipe, so that a run which opens it for writing does not wait for one."""
    return os.open(path, os.O_RDONLY | os.O_NONBLOCK)


def drained(fd):
    try:
        return os.read(fd, 65536)
    except BlockingIOError:
        return b""


# --- a FILE that is no regular file is refused before any write ---------------------------------------------------

@FIFO
@pytest.mark.parametrize("stats_present", [False, True], ids=["no-stats", "stats"])
@pytest.mark.parametrize("make", [a_pipe, link_to_a_pipe], ids=["pipe", "link-to-pipe"])
def test_a_named_pipe_is_refused_before_any_write(tmp_path, make, stats_present):
    stats = first_stats(tmp_path) if stats_present else tmp_path / "stats.json"
    results = results_in(tmp_path)
    outcomes = make(tmp_path)
    fd = held_open(tmp_path / "pipe")
    try:
        before, listed = snapshot(tmp_path), names(tmp_path)
        assert calibrate(results, stats, outcomes) == (2, "", cannot(outcomes, NOT_REGULAR))
        assert snapshot(tmp_path) == before and names(tmp_path) == listed
        assert stats.exists() is stats_present
        assert drained(fd) == b""
    finally:
        os.close(fd)


@pytest.mark.parametrize("stats_present", [False, True], ids=["no-stats", "stats"])
def test_the_null_device_is_refused_before_any_write(tmp_path, stats_present):
    device = null_device()
    stats = first_stats(tmp_path) if stats_present else tmp_path / "stats.json"
    results = results_in(tmp_path)
    before, listed = snapshot(tmp_path), names(tmp_path)
    assert calibrate(results, stats, device) == (2, "", cannot(device, NOT_REGULAR))
    assert snapshot(tmp_path) == before and names(tmp_path) == listed
    assert stats.exists() is stats_present


@FIFO
@POSIX_USER
def test_a_read_only_pipe_gets_the_type_reason_not_the_write_one(tmp_path):
    results = results_in(tmp_path)
    outcomes = a_pipe(tmp_path)
    fd = held_open(outcomes)
    outcomes.chmod(0o444)
    try:
        assert not os.access(outcomes, os.W_OK)  # so the write reason would hold, were it asked first
        assert calibrate(results, tmp_path / "stats.json", outcomes) == (2, "", cannot(outcomes, NOT_REGULAR))
        assert drained(fd) == b""
    finally:
        outcomes.chmod(0o644)
        os.close(fd)
    assert names(tmp_path) == ["pipe", "results.jsonl"]


@UNIX
def test_a_bound_unix_socket_is_refused_before_any_write(tmp_path, monkeypatch):
    from model_routing.cli import _append_refusal
    results = results_in(tmp_path)
    monkeypatch.chdir(tmp_path)  # bound by a relative name, since a socket's path has a short length limit
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.bind("sock")
        outcomes = tmp_path / "sock"
        assert stat.S_ISSOCK(os.stat(outcomes).st_mode)
        before, listed = snapshot(tmp_path), names(tmp_path)
        assert calibrate(results, tmp_path / "stats.json", outcomes) == (2, "", cannot(outcomes, NOT_REGULAR))
        assert snapshot(tmp_path) == before and names(tmp_path) == listed
        assert _append_refusal(outcomes) == NOT_REGULAR
    finally:
        sock.close()


# --- a FILE whose folder as given is missing, which Path.resolve() drops -----------------------------------------

def dotdot_missing(d):
    return d / "missing" / ".." / "out.jsonl"


def dotdot_file(d):
    (d / "afile").write_bytes(b"x\n")
    return d / "afile" / ".." / "out.jsonl"


@pytest.mark.parametrize("make", [dotdot_missing, dotdot_file], ids=["missing-dotdot", "file-dotdot"])
def test_a_file_whose_folder_as_given_is_missing_is_refused_before_any_write(tmp_path, make):
    from model_routing.cli import _append_refusal
    results = results_in(tmp_path)
    outcomes = make(tmp_path)
    assert ".." in outcomes.parts and outcomes.resolve().parent == tmp_path.resolve()
    before, listed = snapshot(tmp_path), names(tmp_path)
    reason = "its folder does not exist"
    assert calibrate(results, tmp_path / "stats.json", outcomes) == (2, "", cannot(outcomes, reason))
    assert snapshot(tmp_path) == before and names(tmp_path) == listed
    assert _append_refusal(outcomes) == reason


# --- a FILE under a folder the user may not search, alike on every Python ----------------------------------------

def in_locked(d):
    return d / "locked" / "out.jsonl"


def under_locked(d):
    return d / "locked" / "sub" / "out.jsonl"


def dotdot_locked(d):
    return d / "locked" / ".." / "out.jsonl"


def exists_raises(path):
    """Whether ``Path.exists`` raises ``PermissionError`` for ``path`` on the running Python (3.10 to 3.13 do)."""
    try:
        path.exists()
    except PermissionError:
        return True
    return False


class Locked:
    """``d / "locked"`` made a folder its owner may read and write but not search (mode 0o600) for the block."""

    def __init__(self, d):
        self.folder = d / "locked"
        self.folder.mkdir(exist_ok=True)

    def __enter__(self):
        self.folder.chmod(0o600)
        return self.folder

    def __exit__(self, *exc):
        self.folder.chmod(0o700)
        return False


@POSIX_USER
@pytest.mark.parametrize("where", [in_locked, under_locked, dotdot_locked], ids=["in-it", "under-it", "dotdot"])
def test_a_file_under_a_folder_the_user_may_not_search_is_refused_on_this_python(tmp_path, where):
    results = results_in(tmp_path)
    outcomes = where(tmp_path)
    lock = Locked(tmp_path)
    before, listed = snapshot(tmp_path), names(tmp_path)
    with lock:
        code, out, err = calibrate(results, tmp_path / "stats.json", outcomes)
    assert (code, out, err) == (2, "", cannot(outcomes, SEARCH)), sys.version_info[:2]
    assert snapshot(tmp_path) == before and names(tmp_path) == listed


@POSIX_USER
def test_a_stats_file_under_a_folder_the_user_may_not_search_still_gets_the_systems_line(tmp_path):
    results = results_in(tmp_path)
    stats = tmp_path / "locked" / "stats.json"
    outcomes = tmp_path / "out.jsonl"
    lock = Locked(tmp_path)
    before, listed = snapshot(tmp_path), names(tmp_path)
    with lock:
        code, out, err = calibrate(results, stats, outcomes)
    assert (code, out, err) == (2, "", f"error: [Errno 13] Permission denied: '{stats}'\n"), sys.version_info[:2]
    assert snapshot(tmp_path) == before and names(tmp_path) == listed


@POSIX_USER
def test_a_stats_file_under_a_folder_the_user_may_not_search_beside_a_file_in_a_missing_folder_reads_as_at_v1_996(
        tmp_path):
    results = results_in(tmp_path)
    stats = tmp_path / "locked" / "stats.json"
    outcomes = tmp_path / "missing" / "out.jsonl"
    lock = Locked(tmp_path)
    before, listed = snapshot(tmp_path), names(tmp_path)
    with lock:
        raises = exists_raises(stats)
        got = calibrate(results, stats, outcomes)
    if sys.version_info[:2] <= (3, 14):
        assert raises is (sys.version_info[:2] < (3, 14))
    want = cannot(outcomes, "its folder does not exist")  # from v1.1061 (row SAME3) on every version, where 3.10 to
    # 3.13 gave the stats file's line, `raises` above
    assert got == (2, "", want), sys.version_info[:2]
    assert snapshot(tmp_path) == before and names(tmp_path) == listed


# --- the helpers --------------------------------------------------------------------------------------------------

@FIFO
@pytest.mark.parametrize("make", [a_pipe, link_to_a_pipe], ids=["pipe", "link-to-pipe"])
def test_append_refusal_names_a_pipe(tmp_path, make):
    from model_routing.cli import _append_refusal
    assert _append_refusal(make(tmp_path)) == NOT_REGULAR


def test_append_refusal_names_the_null_device():
    from model_routing.cli import _append_refusal
    assert _append_refusal(null_device()) == NOT_REGULAR


@POSIX_USER
def test_the_helpers_on_a_folder_the_user_may_not_search(tmp_path):
    from model_routing.cli import _append_refusal, _folded_name, _gzip_compressed
    with Locked(tmp_path):
        assert _append_refusal(in_locked(tmp_path)) == SEARCH
        assert _append_refusal(under_locked(tmp_path)) == SEARCH
        assert _append_refusal(dotdot_locked(tmp_path)) == SEARCH
        assert _folded_name(in_locked(tmp_path), tmp_path / "stats.json") is False
        assert _folded_name(dotdot_locked(tmp_path), tmp_path / "stats.json") is False
        locked_stats = tmp_path / "locked" / "stats.json"
        if exists_raises(locked_stats):  # the stats file's read is v1.996's: raised where Path.exists raises
            with pytest.raises(PermissionError):
                _folded_name(tmp_path / "out.jsonl", locked_stats)
        else:
            assert _folded_name(tmp_path / "out.jsonl", locked_stats) is False
        assert _gzip_compressed(in_locked(tmp_path)) is False
        assert _gzip_compressed(dotdot_locked(tmp_path)) is False
    assert _append_refusal(in_locked(tmp_path)) is None  # searchable again: a missing FILE in a writable folder


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

ITEMS = [
    "  - v1.997 regular (row CAL4a, review iter-947 nits 1 and 2; 10 v1.996): to v1.996 `_append_refusal` let through an existing FILE that is no folder and that `os.access(FILE, os.W_OK)` says may be written, whatever its type, so a named pipe and a device node passed every check and the run saved the stats file before the append opened FILE: a pipe with no reader kept the run waiting for one, the stats file already written, and a pipe with a reader, or the null device (`os.devnull`), took the outcome lines with exit 0, the device keeping none of them. A FILE under a folder the user may not search, in it or in a missing folder under it, exited 2 before any write, but on Python 3.10 to 3.13 with the system's line (`error: [Errno 13] Permission denied: 'FILE'`), since v1.995's check calls `Path.exists`, which raises there, and on 3.14, whose `Path.exists` reads such a path as missing, with v1.996's line and `its folder is not writable` or `its folder does not exist`, so one FILE got two messages by Python version and neither named the folder that may not be searched. And a FILE whose path as given walks `..` out of a folder that is missing, no folder, or one the user may not search (`missing/../FILE`, `afile/../FILE`, `locked/../FILE`) passed v1.996's check, which asks only of the path resolved, from which `Path.resolve()` drops that folder: the run saved the stats file and then the append, which walks the path as given, exited 2 with the system's line (`[Errno 2]`, `[Errno 20]` or `[Errno 13]`), on every Python for the first two and on 3.14 for the third, which 3.10 to 3.13 refused before any write with the system's line from v1.995's check (review iter-948 must-fix 1).",
    "  - v1.997 check: v1.996's REASON is the first of these that holds: `a folder on its path may not be searched`, when `os.stat` of FILE as given or once resolved raises `PermissionError`, as it does on every Python when a folder on that path is one the user may not search; then v1.996's `its folder does not exist` and `its folder is not a folder`, by `Path.exists` and `Path.is_dir`, asked first of FILE's folder as given (`Path(FILE).parent`, whose `..` the open walks through the folder before it) and then, as at v1.996, of its folder once resolved; then `it is a folder`; then `it is not a regular file`, when FILE exists and its mode, a symbolic link followed, is no regular file's by `stat.S_ISREG`, a named pipe, a device node or a socket say; then v1.996's `it is not writable` and `its folder is not writable`. v1.995's `_folded_name` reads a `PermissionError` from `Path.exists` of FILE as no match, and v1.968's `_gzip_compressed` one from `Path.is_file` of FILE, so such a FILE reaches this check on every Python from 3.10 and exits 2 with v1.996's line and the first reason, nothing on stdout and no file created or changed.",
    "  - v1.997 limits: the check still reads the file system once, before the stats file is saved, so, as at v1.996, a FILE that becomes a named pipe between the check and the append still keeps the run waiting at the append with no reader, or takes the outcome lines with exit 0 with one, and a folder on its path that becomes one the user may not search still ends the run at the append, each after the stats file is saved; `PermissionError` is raised for `EACCES` and `EPERM` alike, so a path a security rule closes, not a folder's mode, gets the search reason too; and a user the system lets search and write every folder and file, root say, gets neither that reason nor v1.996's two writable ones, so it is refused by v1.996's first three reasons and `it is not a regular file` alone.",
    "  - v1.997 unchanged: a plain file the user may write, a missing one in a folder the user may write and search, and a symbolic link to either are appended to as at v1.996, with v1.996's stdout and stderr, so every README transcript and evidence file keeps its bytes; each FILE v1.996 refused with a reason, its folders ones the user may search and itself no pipe, device or socket, gets that reason, and a read-only named pipe, which v1.996 refused with `it is not writable`, gets `it is not a regular file`; an existing FILE the user may not read still exits 2 at v1.968's gzip check with the system's line; the stats file is read as at v1.996, so one under a folder the user may not search still exits 2 with the system's line (`error: [Errno 13] Permission denied: 'STATS'`) and nothing written, where it is first asked: on 3.10 to 3.13 by v1.995's check when FILE does not exist, before the FILE checks after it; otherwise, and on every run on 3.14, whose `Path.exists` reads it as missing, after them; so beside a missing FILE one of those checks refuses, one in a missing folder say, 3.10 to 3.13 still give the stats file's line and 3.14 the FILE's; every other message and output; `model_routing.__all__`."
    " From v1.1061 v1.995's check reads that stats file's `PermissionError` as no match on 3.10 to 3.13 too, so on every version it is first asked after the FILE checks, and beside a FILE one of them refuses every version gives the FILE's line, by v1.1061 below (restated at v1.1061, row SAME3).",  # from v1.1061 (row SAME3)
    "  - v1.997 code: `_append_refusal(path)` (model_routing/cli.py) asks `os.stat` of the path as given and then of the resolved path first and returns `a folder on its path may not be searched` on a `PermissionError`, any other `OSError` leaving the path to the reasons after; asks v1.996's two folder questions of `path.parent` and then of the resolved folder; and returns `it is not a regular file` for an existing path whose `stat.S_ISREG` is false, before `os.access`; `_folded_name` returns False when `Path.exists` of its first path raises `PermissionError`, the second's still raised, and `_gzip_compressed` returns False when `Path.is_file` raises it; `_cmd_calibrate` and `_append_outcomes` keep their bodies; no other function changes.",
    "  - v1.997 tests (tests/test_calibrate_regular_v1_997.py): a named pipe, a symbolic link to one, the null device and a bound Unix socket as FILE, each refused with `it is not a regular file`, nothing on stdout and the folder's files and bytes unchanged, the stats file not created when missing and unchanged when present, a pipe held open for reading so that a run that opens it cannot wait and left empty, skipped where `os.mkfifo` or `socket.AF_UNIX` is missing or `os.devnull` is no character device; a read-only named pipe, held open too, refused with that reason, not `it is not writable`, skipped for root; FILE `missing/../out.jsonl` and `afile/../out.jsonl` refused with `its folder does not exist`, nothing written; a missing FILE in a folder the user may not search and a FILE in a missing folder under one, and `locked/../out.jsonl`, each refused with `a folder on its path may not be searched` on the running Python, and a stats file under such a folder, alone and beside a FILE in a missing folder, getting v1.996's line on the running Python and nothing written, skipped for root and where `os.geteuid` is missing; `_append_refusal`, `_folded_name` (its second path's `PermissionError` raised where `Path.exists` raises it) and `_gzip_compressed` on each case; and the spec, CHANGELOG and Status lines.",
]
LINE = "- v1.997 (2026-12-16): spec, code and tests (10, row CAL4a, review iter-947 nits 1 and 2, iter-948 must-fix 1). `calibrate --outcomes FILE` refuses with v1.996's line, before any write and alike on every Python from 3.10, a FILE that is no regular file, one under a folder the user may not search and one whose folder as given, `..` walked as the open walks it, is missing, where v1.996 saved the stats file and then waited, wrote to a device or failed. Every other message and output is v1.996's."
CLAUSE = 'v1.997, spec, code and tests: `calibrate --outcomes FILE` refuses a FILE that is no regular file, a named pipe or a device node, one under a folder the user may not search and one whose folder as given is missing, before any write and with one line on every Python, where v1.996 saved the stats file and then waited on a pipe, wrote to a device or failed (row CAL4a)'


def test_design_10_holds_v1_997_after_v1_996_under_calibrate():
    # from v1.999 (row CAL5) v1.999's sub-bullets follow, where v1.603's bullet did
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.996 tests (tests/test_calibrate_append_v1_996.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.999 grown file (row CAL5, SCOUT iter 950; 10 v1.990): ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_changelog_holds_v1_997_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_997_and_the_status_line_leads_with_it until v1.998 (row SAME1),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_997_and_its_clause_comes_second_in_the_status_line until v1.1001 (row CAL6),
    # whose clause pushed v1.996's off, so v1.997's was the line's last, and
    # test_the_changelog_holds_v1_997_and_its_clause_ends_the_status_line until v1.1002 (row CAL6a), whose
    # clause pushed v1.997's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-208] == LINE
    assert changelog[-209].startswith("- v1.996 (2026-12-16): ")
    assert sum(x.startswith("- v1.997 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.997, " not in status and "(row CAL4a)" not in status and CLAUSE not in status  # from v1.1002
    assert "; v1.996, " not in status and "(row CAL4)" not in status  # from v1.1001 (row CAL6)
    assert "; v1.993, " not in status and "(row DOC111)" not in status  # from v1.998 (row SAME1)
    assert "; v1.992, " not in status and "(row DOC110)" not in status  # v1.997's clause pushed v1.992's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
