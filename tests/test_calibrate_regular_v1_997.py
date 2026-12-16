"""DESIGN 10 v1.997 (row CAL4a, review iter-947 nits 1 and 2): `calibrate --outcomes FILE` refuses a FILE that is
no regular file, and one under a folder the user may not search, alike on every Python, before any write.

To v1.996 a named pipe or a device node passed v1.996's check, so the run saved the stats file and then waited on a
pipe with no reader, or appended to a pipe with one or to the null device with exit 0; and a FILE under a folder the
user may not search exited 2 with the system's line on Python 3.10 to 3.13 and with v1.996's line naming another
reason on 3.14. From v1.997 such a FILE exits 2 with `error: --outcomes FILE cannot be appended to: REASON`, REASON
`it is not a regular file` or `a folder on its path may not be searched`, nothing on stdout and no file created or
changed. Committed ahead of the code (v1.997 red commit).
"""

import os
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
def test_a_read_only_pipe_gets_the_type_reason_not_the_write_one(tmp_path):
    results = results_in(tmp_path)
    outcomes = a_pipe(tmp_path)
    outcomes.chmod(0o444)
    try:
        assert calibrate(results, tmp_path / "stats.json", outcomes) == (2, "", cannot(outcomes, NOT_REGULAR))
    finally:
        outcomes.chmod(0o644)
    assert names(tmp_path) == ["pipe", "results.jsonl"]


# --- a FILE under a folder the user may not search, alike on every Python ----------------------------------------

def in_locked(d):
    return d / "locked" / "out.jsonl"


def under_locked(d):
    return d / "locked" / "sub" / "out.jsonl"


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
@pytest.mark.parametrize("where", [in_locked, under_locked], ids=["in-it", "under-it"])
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
        assert _folded_name(in_locked(tmp_path), tmp_path / "stats.json") is False
        assert _folded_name(tmp_path / "out.jsonl", tmp_path / "locked" / "stats.json") is False
        assert _gzip_compressed(in_locked(tmp_path)) is False
    assert _append_refusal(in_locked(tmp_path)) is None  # searchable again: a missing FILE in a writable folder


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

ITEMS = [
    "  - v1.997 regular (row CAL4a, review iter-947 nits 1 and 2; 10 v1.996): to v1.996 `_append_refusal` let through an existing FILE that is no folder and that `os.access(FILE, os.W_OK)` says may be written, whatever its type, so a named pipe and a device node passed every check and the run saved the stats file before the append opened FILE: a pipe with no reader kept the run waiting for one, the stats file already written, and a pipe with a reader, or the null device (`os.devnull`), took the outcome lines with exit 0, the device keeping none of them. A FILE under a folder the user may not search, in it or in a missing folder under it, exited 2 before any write, but on Python 3.10 to 3.13 with the system's line (`error: [Errno 13] Permission denied: 'FILE'`), since v1.995's check calls `Path.exists`, which raises there, and on 3.14, whose `Path.exists` reads such a path as missing, with v1.996's line and `its folder is not writable` or `its folder does not exist`, so one FILE got two messages by Python version and neither named the folder that may not be searched.",
    "  - v1.997 check: v1.996's REASON is the first of these that holds: `a folder on its path may not be searched`, when `os.stat` of FILE once resolved raises `PermissionError`, as it does on every Python when a folder on that path is one the user may not search; then v1.996's `its folder does not exist`, `its folder is not a folder` and `it is a folder`; then `it is not a regular file`, when FILE exists and its mode, a symbolic link followed, is no regular file's by `stat.S_ISREG`, a named pipe, a device node or a socket say; then v1.996's `it is not writable` and `its folder is not writable`. v1.995's `_folded_name` and v1.968's `_gzip_compressed` read a `PermissionError` from `Path.exists` or `Path.is_file` as no match, so such a FILE reaches this check on every Python from 3.10 and exits 2 with v1.996's line and the first reason, nothing on stdout and no file created or changed.",
    "  - v1.997 limits: the check still reads the file system once, before the stats file is saved, so a FILE that becomes a pipe, or a folder that becomes one the user may not search, between the check and the append still ends the run there, as at v1.996; `PermissionError` is raised for `EACCES` and `EPERM` alike, so a path a security rule closes, not a folder's mode, gets the search reason too; and a user the system lets search and write every folder and file, root say, gets neither that reason nor v1.996's two writable ones, so it is refused by v1.996's first three reasons and `it is not a regular file` alone.",
    "  - v1.997 unchanged: a plain file the user may write, a missing one in a folder the user may write and search, and a symbolic link to either are appended to as at v1.996, with v1.996's stdout and stderr, so every README transcript and evidence file keeps its bytes; each FILE v1.996 refused with a reason, its folders ones the user may search and itself no pipe, device or socket, gets that reason, and a read-only named pipe, which v1.996 refused with `it is not writable`, gets `it is not a regular file`; an existing FILE the user may not read still exits 2 at v1.968's gzip check with the system's line; a stats file under a folder the user may not search still exits 2 with the system's line (`error: [Errno 13] Permission denied: 'STATS'`) and nothing written, on every Python from 3.10; every other message and output; `model_routing.__all__`.",
    "  - v1.997 code: `_append_refusal(path)` (model_routing/cli.py) asks `os.stat` of the resolved path first and returns `a folder on its path may not be searched` on a `PermissionError`, any other `OSError` leaving the path to v1.996's reasons, and returns `it is not a regular file` for an existing path whose `stat.S_ISREG` is false, before `os.access`; `_folded_name` and `_gzip_compressed` return False when `Path.exists` or `Path.is_file` raises `PermissionError`; `_cmd_calibrate` and `_append_outcomes` keep their bodies; no other function changes.",
    "  - v1.997 tests (tests/test_calibrate_regular_v1_997.py): a named pipe, a symbolic link to one and the null device as FILE, each refused with `it is not a regular file`, nothing on stdout and the folder's files and bytes unchanged, the stats file not created when missing and unchanged when present, a pipe held open for reading so that a run that opens it cannot wait and left empty, skipped where `os.mkfifo` is missing or `os.devnull` is no character device; a read-only named pipe refused with that reason, not `it is not writable`; a missing FILE in a folder the user may not search and a FILE in a missing folder under one, each refused with `a folder on its path may not be searched` on the running Python, and a stats file under such a folder exiting 2 with the system's line and nothing written, skipped for root and where `os.geteuid` is missing; `_append_refusal`, `_folded_name` and `_gzip_compressed` on each case; and the spec, CHANGELOG and Status lines.",
]
LINE = "- v1.997 (2026-12-16): spec, code and tests (10, row CAL4a, review iter-947 nits 1 and 2). `calibrate --outcomes FILE` refuses a FILE that exists and is no regular file with `it is not a regular file`, and one under a folder the user may not search with `a folder on its path may not be searched`, exit 2 with v1.996's line before any write on every Python from 3.10, where v1.996 saved the stats file and then waited on a pipe or wrote to a device, or gave a message by Python version. Every other message and output is v1.996's."
CLAUSE = 'v1.997, spec, code and tests: `calibrate --outcomes FILE` refuses a FILE that is no regular file, a named pipe or a device node, and one under a folder the user may not search, before any write and with one line on every Python, where v1.996 saved the stats file and then waited on a pipe, wrote to a device or gave a message by Python version (row CAL4a)'


def test_design_10_holds_v1_997_after_v1_996_under_calibrate():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.996 tests (tests/test_calibrate_append_v1_996.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("- v1.603 `promote --task T --challenger ROUTE --margin M --outcomes FILE ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_changelog_ends_with_v1_997_and_the_status_line_leads_with_it():
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-1] == LINE
    assert changelog[-2].startswith("- v1.996 (2026-12-16): ")
    assert sum(x.startswith("- v1.997 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.997, 2026-12-16 (" + CLAUSE + "; v1.996, spec, code and tests: ")
    assert "; v1.992, " not in status and "(row DOC110)" not in status  # v1.997's clause pushed v1.992's off
    assert status.endswith(" (row DOC111); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
