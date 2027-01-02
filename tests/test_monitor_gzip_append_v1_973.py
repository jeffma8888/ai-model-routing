"""DESIGN 8.2 v1.973 (row LOG6j, review iter-913 nit 6): a `Monitor` writes nothing to a gzip-compressed file.

To v1.972 `record` appended its line to whatever file its path named, so on a file whose first two bytes are 0x1f
0x8b, a gzip log named by mistake, v1.954's check read the gzip trailer's last byte as the end of a cut line, the
monitor wrote the mark and a plain line after the last member and counted no write error, and from then every reader
refused the whole file. From v1.973 `_write` reads the file's first two bytes in the open v1.954's check makes, and on
0x1f 0x8b counts the write as v1.951 counts an `OSError`, writing nothing: the record is kept, and the file keeps its
bytes and reads as before. Any other file, whatever its name, is written as at v1.972.

From v1.974 (row LOG6l, row LOG6d's iter 912 note) v1.974's CHANGELOG line follows v1.973's, its Status
clause leading, so the test that read v1.973's as last and leading says it comes second.

From v1.977 (row LOG6q) v1.977's Status clause pushes v1.972's off, so the test that read v1.973's clause before
v1.972's says it ends the line.

From v1.978 (row LOG6s) v1.978's Status clause pushes v1.973's off, so the test that read v1.973's as the line's
last says it has left.

From v1.980 (row LOG7) v1.980's item follows v1.973's in 8.2, so the spec test reads v1.973's item before
v1.980's.
"""

import ast
import gzip
import inspect
import io
import os
import sys
import textwrap
from pathlib import Path

import pytest

import model_routing
from model_routing import Monitor, load_logs, load_records
from model_routing import monitor as monitor_module
from test_cache_miss import stream, watched
from test_monitor_gzip_logs_v1_966 import RECORDS, attempt, quiet, run, text

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.973, row LOG6j)"
MSG = "{}: a gzip-compressed log (its first two bytes are 0x1f 0x8b), to which a Monitor appends no plain line"
LOG = gzip.compress(text(RECORDS), mtime=0)
NEW = [attempt("c5"), attempt("c6", model="b/m", family="b")]
LINES = text(NEW)
CLAUSE = (
    "v1.973, spec, code and tests: a `Monitor` writes nothing to a file whose first two bytes are 0x1f 0x8b, a "
    "gzip-compressed log, and counts each such write as a write error, so the file keeps its bytes and its records, "
    "where v1.972 appended v1.954's mark and a plain line after the last member, which left the whole file "
    "unreadable (row LOG6j)")
LINE = (
    "- v1.973 (2026-12-15): spec, code and tests (8.2, row LOG6j, review iter-913 nit 6). A `Monitor` writes nothing "
    "to a file whose first two bytes are 0x1f 0x8b: each write is counted in `.write_errors`, `.last_write_error` "
    "holds its `OSError`, raised only under `raise_write_errors=True`, and the record is kept, where v1.972 appended "
    "the mark and a plain line after the last member, which left the file unreadable. The check shares v1.954's read "
    "of the file, so no README transcript or evidence file changes.")
WRITE_V1_966 = "  - Write: a `Monitor` writes plain ASCII lines as before, never gzip."
LIMITS_V1_954 = ("  - Stated limits: a record whose write a crash cut is still lost, and its warning is its only trace; "
                 "each record's write reads one byte of its file first.")
R_WRITE = (" From v1.973 it writes nothing to a file whose first two bytes are 0x1f 0x8b and counts the write as a "
           "write error, by 8.2 v1.973 (restated at v1.973, row LOG6j).")
R_LIMITS = (" From v1.973 it reads the file's first two bytes too, in the same open, by 8.2 v1.973 (restated at "
            "v1.973, row LOG6j).")


def gzip_log(tmp_path, name="calls.jsonl.1.gz"):
    path = tmp_path / name
    path.write_bytes(LOG)
    assert quiet(load_logs, [path]) == RECORDS
    return path


# --- a gzip file ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("keep", [True, False])
@pytest.mark.parametrize("name", ["calls.jsonl.1.gz", "calls.jsonl"])
def test_a_monitor_on_a_gzip_log_writes_nothing_counts_each_write_and_keeps_the_records(tmp_path, name, keep):
    path = gzip_log(tmp_path, name)
    monitor = Monitor(path, keep_records=keep)
    for rec in NEW:
        monitor.record(rec)  # returns: a log that cannot be written never loses the caller's answer
    assert path.read_bytes() == LOG  # not one byte written, the mark included
    assert monitor.write_errors == 2
    error = monitor.last_write_error
    assert type(error) is OSError and error.args == (MSG.format(path),) and str(error) == MSG.format(path)
    assert monitor.records == (NEW if keep else [])
    assert quiet(load_logs, [path]) == RECORDS == quiet(load_records, path)


def test_report_reads_the_gzip_log_after_the_refused_writes_as_it_read_it_before(tmp_path):
    path = gzip_log(tmp_path)
    want = [run(["report", "--log", str(path)] + extra) for extra in ([], ["--json"])]
    assert all(code == 0 and out and err == "" for code, out, err in want)
    monitor = Monitor(path, keep_records=False)
    for rec in NEW:
        monitor.record(rec)
    assert monitor.write_errors == 2
    assert [run(["report", "--log", str(path)] + extra) for extra in ([], ["--json"])] == want


def test_under_raise_write_errors_the_refusal_is_counted_and_then_raised(tmp_path):
    path = gzip_log(tmp_path)
    monitor = Monitor(path, raise_write_errors=True)
    with pytest.raises(OSError) as caught:
        monitor.record(NEW[0])
    assert caught.value is monitor.last_write_error and str(caught.value) == MSG.format(path)
    assert monitor.write_errors == 1 and monitor.records == NEW[:1] and path.read_bytes() == LOG


def test_an_anomaly_record_on_a_gzip_log_is_refused_and_counted_and_on_anomaly_still_called(tmp_path):
    path = gzip_log(tmp_path, "calls.jsonl")
    seen = []
    monitor = watched(path, floor=0.5, calls=2, on_anomaly=seen.append)
    records = stream([0, 0])
    for rec in records:
        monitor.record(rec)
    [anomaly] = [rec for rec in monitor.records if "anomaly" in rec]
    assert monitor.records == records + [anomaly]
    assert monitor.write_errors == 3  # two attempt records and the anomaly record
    assert seen == [anomaly] and path.read_bytes() == LOG


# --- every other file -------------------------------------------------------------------------------------------

CUT = b'{"ts": "2026-12-14T00:00:00Z", "call'
OTHERS = {  # name, bytes before (None: no file), bytes the two records leave
    "plain": ("calls.jsonl", text(RECORDS), text(RECORDS) + LINES),
    "empty": ("calls.jsonl", b"", LINES),
    "missing": ("calls.jsonl", None, LINES),
    "0x1f alone": ("calls.jsonl", b"\x1f", b"\x1f\x18\n" + LINES),
    "0x1f and a space": ("calls.jsonl", b"\x1f \x8b\n", b"\x1f \x8b\n" + LINES),
    "0x8b then 0x1f": ("calls.jsonl", b"\x8b\x1f\n", b"\x8b\x1f\n" + LINES),
    "cut plain": ("calls.jsonl", text(RECORDS) + CUT, text(RECORDS) + CUT + b"\x18\n" + LINES),
    "gz-named plain": ("calls.jsonl.gz", text(RECORDS), text(RECORDS) + LINES),
    "gz-named empty": ("calls.gz", b"", LINES),
}


@pytest.mark.parametrize("case", sorted(OTHERS))
def test_any_other_file_whatever_its_name_is_written_as_at_v1_972(tmp_path, case):
    name, before, after = OTHERS[case]
    path = tmp_path / name
    if before is not None:
        path.write_bytes(before)
    monitor = Monitor(path)
    for rec in NEW:
        monitor.record(rec)
    assert path.read_bytes() == after
    assert monitor.write_errors == 0 and monitor.last_write_error is None and monitor.records == NEW


@pytest.mark.skipif(sys.platform == "win32" or not hasattr(os, "geteuid") or os.geteuid() == 0,
                    reason="a file mode that refuses a read needs a POSIX user who is not root")
def test_a_gzip_file_that_cannot_be_opened_for_reading_is_left_to_the_append(tmp_path):
    path = gzip_log(tmp_path)
    path.chmod(0o200)  # write only: the check cannot read it, so it is no gzip file to the check
    try:
        monitor = Monitor(path)
        monitor.record(NEW[0])
    finally:
        path.chmod(0o600)
    assert path.read_bytes() == LOG + text(NEW[:1])  # no mark either: v1.954's read failed too
    assert monitor.write_errors == 0 and monitor.last_write_error is None


# --- the cost --------------------------------------------------------------------------------------------------

class Handle:
    """A binary file handle that notes each read and seek in ``calls``."""

    def __init__(self, handle, calls):
        self.handle, self.calls = handle, calls

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.handle.close()
        return False

    def read(self, size=-1):
        data = self.handle.read(size)
        self.calls.append(("read", size, len(data)))
        return data

    def seek(self, offset, whence=0):
        self.calls.append(("seek", offset, whence))
        return self.handle.seek(offset, whence)

    def __getattr__(self, name):
        return getattr(self.handle, name)


class NoSeek(Handle):
    """A handle that cannot seek, as a pipe's or a terminal's cannot."""

    def seek(self, offset, whence=0):
        self.calls.append(("seek", offset, whence))
        raise io.UnsupportedOperation("seek")


def spied(monkeypatch, calls, handle_type=None):
    real_open, real_path_open = open, Path.open

    def module_open(file, mode="r", *args, **kwargs):
        calls.append(("open", mode))
        handle = real_open(file, mode, *args, **kwargs)
        return (handle_type or Handle)(handle, calls) if "b" in mode else handle

    def path_open(self, mode="r", *args, **kwargs):
        calls.append(("open", mode))
        handle = real_path_open(self, mode, *args, **kwargs)
        return Handle(handle, calls) if "b" in mode else handle

    monkeypatch.setattr(monitor_module, "open", module_open, raising=False)
    monkeypatch.setattr(Path, "open", path_open)


READ_ALL = [("open", "rb"), ("seek", 0, 2), ("seek", -1, 2), ("read", 1, 1), ("seek", 0, 0), ("read", 2, 2)]


@pytest.mark.parametrize("case, before, want", [
    ("plain", text(RECORDS), READ_ALL + [("open", "a")]),
    ("gzip", LOG, READ_ALL),
    ("one byte", b"\n", [("open", "rb"), ("seek", 0, 2), ("seek", -1, 2), ("read", 1, 1), ("seek", 0, 0),
                         ("read", 2, 1), ("open", "a")]),
    ("empty", b"", [("open", "rb"), ("seek", 0, 2), ("open", "a")]),
    ("missing", None, [("open", "rb"), ("open", "a")]),
])
def test_each_write_opens_the_file_once_to_read_it_and_reads_at_most_three_bytes(tmp_path, monkeypatch, case,
                                                                                    before, want):
    path = tmp_path / "calls.jsonl"
    if before is not None:
        path.write_bytes(before)
    calls = []
    monitor = Monitor(path, keep_records=False)
    with monkeypatch.context() as patch:
        spied(patch, calls)
        monitor.record(NEW[0])
    assert calls == want
    assert sum(size for what, _, size in [c for c in calls if c[0] == "read"]) <= 3


def test_a_stream_that_cannot_seek_is_read_no_further_and_appended_to_as_at_v1_954(tmp_path, monkeypatch):
    path = tmp_path / "calls.jsonl"
    path.write_bytes(LOG)  # the bytes of a gzip file, which the check never reaches
    calls = []
    monitor = Monitor(path, keep_records=False)
    with monkeypatch.context() as patch:
        spied(patch, calls, NoSeek)
        monitor.record(NEW[0])
    assert calls == [("open", "rb"), ("seek", 0, 2), ("open", "a")]  # no read: v1.954's first seek raised too
    assert path.read_bytes() == LOG + text(NEW[:1]) and monitor.write_errors == 0


# --- the code ---------------------------------------------------------------------------------------------------

def test_write_reads_the_file_once_and_raises_the_refusal_inside_v1_951_s_try():
    source = inspect.getsource(monitor_module)
    assert "_ends_cut" not in source and source.count("def _file_ends(path: Path)") == 1
    write = textwrap.dedent(inspect.getsource(Monitor._write))
    assert write.count("_file_ends(self.path)") == 1
    [trial] = [n for n in ast.walk(ast.parse(write)) if isinstance(n, ast.Try)]
    raises = [ast.unparse(n.exc) for n in ast.walk(ast.Module(body=trial.body, type_ignores=[]))
              if isinstance(n, ast.Raise)]
    assert len(raises) == 1 and raises[0].startswith("OSError(")
    assert [ast.unparse(h.type) for h in trial.handlers] == ["OSError"]
    ends = inspect.getsource(monitor_module._file_ends)
    assert ends.count("_GZIP_START") >= 1 and ends.count("open(") == 1


def test_the_signature_and_the_names_are_unchanged():
    params = inspect.signature(Monitor).parameters
    assert list(params) == ["path", "keep_records", "tasks", "on_anomaly", "raise_write_errors"]
    assert len(model_routing.__all__) == 93


# --- the spec lines ---------------------------------------------------------------------------------------------

def section(number, after):
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index(f"\n### {number} ")
    return design[start:design.index(f"\n### {after} ", start)]


def test_design_8_2_holds_v1_973_before_v1_980():
    # named test_design_8_2_ends_with_v1_973 until v1.980 (row LOG7), whose item follows it
    lines = section("8.2", "8.3").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.973 a `Monitor` on a gzip-compressed file (row LOG6j, review iter-913 nit 6; ")]
    assert len(head) == 1
    n = next(i for i, x in enumerate(lines[head[0] + 1:]) if not x.startswith("  - "))  # from v1.980
    subs = [x[4:].split(":", 1)[0] for x in lines[head[0] + 1:head[0] + 1 + n]]
    assert subs == ["Write", "Which files", "Cost", "Unchanged", "Stated limits", "Restated in place", "Code",
                    "Tests (tests/test_monitor_gzip_append_v1_973.py)"]
    assert lines[head[0] + 1 + len(subs)].startswith("- v1.980 what a log read holds in memory (row LOG7, ")  # from v1.980
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_monitor_gzip_write_and_peek_v1_970.py): ")
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("whatever the file held", "0x00 for a text under 16 MiB",
                 "`<path>: a gzip-compressed file that cannot be read after line <n>: Not a gzipped file (b'\\x18\\n')`",
                 "the reader's `_GZIP_START` (v1.966)", "`" + MSG.format("<path>") + "`",
                 "under `raise_write_errors=True` it is raised once counted", "as v1.951 keeps one whose write failed",
                 "`on_anomaly` is still called", "never its name", "`calls.jsonl` included",
                 "0x1f and then a byte other than 0x8b", "a plain file named `calls.jsonl.gz`",
                 "cannot be opened for reading is no gzip file to the check", "seeks to its start and reads at most two bytes",
                 "a stream that cannot seek, whose first seek raises", "a pipe named as the path is never read from",
                 "the two opens of v1.972", "reads at most three bytes of the file first, where v1.972 read one",
                 "(93 names)", "(10 v1.968), which exits 2", "as two writers are not guarded (v1.616)",
                 "`_file_ends(path)`", "which replaces v1.954's `_ends_cut`", "`Monitor`'s docstring says so",
                 "no name `gzip` or `zlib` in it, where it read its words", "v1.960's gone message"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body


def test_the_spec_s_message_is_the_one_the_code_gives(tmp_path):
    path = gzip_log(tmp_path)
    monitor = Monitor(path)
    monitor.record(NEW[0])
    body = section("8.2", "8.3")
    start = body.index("whose message is `<path>: a gzip-compressed log (its first") + len("whose message is `")
    spec = body[start:body.index("`", start)]
    assert spec.replace("<path>", str(path)) == str(monitor.last_write_error)


def test_the_two_restated_sentences_and_their_marks():
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count(MARK) == 2
    lines = section("8.2", "8.3").split("\n")
    assert lines.count(WRITE_V1_966 + R_WRITE) == 1 and WRITE_V1_966 not in lines
    assert lines.count(LIMITS_V1_954 + R_LIMITS) == 1 and LIMITS_V1_954 not in lines
    for text_ in (R_WRITE, R_LIMITS):
        assert text_.isascii() and not any(d in text_ for d in NO_DASH) and text_.count(MARK) == 1


def test_the_changelog_holds_v1_973_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_973_and_the_status_line_leads_with_it until v1.974 (row LOG6l),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_973_and_its_clause_comes_second_in_the_status_line until v1.977 (row LOG6q),
    # whose clause pushed v1.972's off, so v1.973's was the line's last, and
    # test_the_changelog_holds_v1_973_and_its_clause_ends_the_status_line until v1.978 (row LOG6s), whose clause
    # pushed v1.973's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-232] == LINE
    assert changelog[-233].startswith("- v1.972 (2026-12-15): ")
    assert sum(x.startswith("- v1.973 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.974 (row LOG6l)
    assert CLAUSE not in status and "; v1.973, " not in status and "(row LOG6j)" not in status  # from v1.978
    assert "; v1.968, " not in status and "(row LOG6c)" not in status  # v1.973's clause pushed v1.968's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
