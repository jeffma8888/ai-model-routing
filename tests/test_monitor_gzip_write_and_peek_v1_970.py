"""DESIGN 8.2 v1.970 (row LOG6b, review iter-908 should-fix 2 and 3): v1.966's Write and Stated limits, by behaviour.

8.2 v1.966 says a `Monitor` writes plain ASCII lines, never gzip, and that the reader takes a file's first two bytes
from one `peek` of its read buffer, so a pipe whose first read gives one byte is read as text. Its tests held the
first by a check that `Monitor`'s source names no `gzip`, which a writer that compressed under another name would
pass, and the second by its words alone. These run a `Monitor` on paths named `.gz`, and read logs through streams
that are no file: a stream object that gives its bytes in the parts it is given and refuses a seek, handed to the
reader by a patched `Path.open`, and pipes named by their `/dev/fd` paths. They pin behaviour v1.966 already has, so
tests and spec lines only, no red commit.

From v1.971 (row LOG6d, review iter-909 should-fix 2) v1.971's CHANGELOG line follows v1.970's, its Status
clause leading, so the test that read v1.970's as last and leading says it comes second.

From v1.973 (row LOG6j, review iter-913 nit 6) v1.973's bullet follows v1.970's in 8.2, so the spec test that read
v1.970's as 8.2's last reads it before v1.973's.

From v1.974 (row LOG6l, row LOG6d's iter 912 note) v1.974's Status clause pushes v1.969's off, so the test that
read v1.970's clause before v1.969's says it ends the line.

From v1.975 (row LOG6o, 4.8 v1.974's stated limits) v1.975's Status clause pushes v1.970's off, so the
test that read v1.970's as the line's last says it has left.
"""

import gzip
import io
import os
import struct
import sys
import threading
import time
from pathlib import Path

import pytest

from model_routing import Monitor, load_audits, load_logs, load_records
from test_monitor_gzip_logs_v1_966 import AUDITS, RECORDS, quiet, raised, run, text

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
NAMES = ["calls.jsonl.gz", "calls.gz", "calls.jsonl.GZ"]
LOG = gzip.compress(text(RECORDS), mtime=0)
AUDIT_LOG = gzip.compress(text(AUDITS), mtime=0)
WANT_AUDITS = {f"c{n}": n % 2 == 0 for n in range(1, 5)}
PIPES = pytest.mark.skipif(sys.platform == "win32" or not Path("/dev/fd").is_dir(),
                           reason="no /dev/fd path names a pipe here")


# --- the write ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("keep", [True, False])
@pytest.mark.parametrize("name", NAMES)
def test_a_monitor_on_a_gz_named_path_writes_the_plain_lines_load_logs_reads_back(tmp_path, name, keep):
    path = tmp_path / name
    monitor = Monitor(path, keep_records=keep)
    for rec in RECORDS:
        monitor.record(rec)
    data = path.read_bytes()
    assert data == text(RECORDS)  # each record's json.dumps and "\n", as on a plain name
    assert data[:1] == b"{" and data[:2] != b"\x1f\x8b" and data.isascii()
    assert quiet(load_logs, [path]) == RECORDS == quiet(load_records, path)
    assert monitor.write_errors == 0 and monitor.records == (RECORDS if keep else [])


def test_report_prints_for_a_gz_named_log_what_it_prints_for_its_plain_twin(tmp_path):
    named, plain = tmp_path / "calls.jsonl.gz", tmp_path / "calls.jsonl"
    for path in (named, plain):
        monitor = Monitor(path, keep_records=False)
        for rec in RECORDS:
            monitor.record(rec)
    assert named.read_bytes() == plain.read_bytes()
    for extra in ([], ["--json"]):
        want = run(["report", "--log", str(plain)] + extra)
        assert want[0] == 0 and want[1] and want[2] == ""
        assert run(["report", "--log", str(named)] + extra) == want


# --- a stream that cannot seek --------------------------------------------------------------------------------------

class Parts(io.RawIOBase):
    """A stream that is no file: each read gives the next of ``parts`` (as much of it as the read holds), and it
    cannot seek, as a pipe cannot. ``reads`` keeps what each read gave."""

    mode = "rb"

    def __init__(self, parts):
        super().__init__()
        self.parts = [bytes(part) for part in parts if part]
        self.reads = []

    def readable(self):
        return True

    def seekable(self):
        return False

    def readinto(self, buffer):
        if not self.parts:
            self.reads.append(b"")
            return 0
        part = self.parts.pop(0)
        size = min(len(buffer), len(part))
        buffer[:size] = part[:size]
        if size < len(part):
            self.parts.insert(0, part[size:])
        self.reads.append(part[:size])
        return size


class Unseekable(io.BufferedReader):
    """The read buffer the reader is given: a call to ``seek`` or ``tell`` is kept in ``calls``, then refused."""

    def __init__(self, raw):
        super().__init__(raw)
        self.calls = []

    def seek(self, *args):
        self.calls.append(("seek",) + args)
        raise io.UnsupportedOperation("seek")

    def tell(self):
        self.calls.append(("tell",))
        raise io.UnsupportedOperation("tell")


def given(monkeypatch, path, parts):
    """The reader's binary open of ``path`` gives an ``Unseekable`` over ``Parts(parts)``; any other open is real.
    ``path`` is never created, so a reader that opened it some other way would fail."""
    stream = Unseekable(Parts(parts))
    real = Path.open

    def opened(self, mode="r", *args, **kwargs):
        if str(self) == str(path):
            assert mode == "rb", mode
            return stream
        return real(self, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", opened)
    return stream


READERS = {
    "load_records": (load_records, lambda path: path, LOG, RECORDS),
    "load_logs": (load_logs, lambda path: [path], LOG, RECORDS),
    "load_audits": (load_audits, lambda path: path, AUDIT_LOG, WANT_AUDITS),
}
BOTH_FIRST = {
    "whole": lambda data: [data],
    "two_then_the_rest": lambda data: [data[:2], data[2:]],
    "two_then_one_byte_per_read": lambda data: [data[:2]] + [data[i:i + 1] for i in range(2, len(data))],
}


@pytest.mark.parametrize("reader", list(READERS))
def test_a_stream_whose_first_read_gives_0x1f_alone_is_read_as_text_and_refused_at_line_1(monkeypatch, tmp_path,
                                                                                       reader):
    read, arg, data, _ = READERS[reader]
    path = tmp_path / "calls.jsonl"
    stream = given(monkeypatch, path, [data[:1], data[1:]])
    assert raised(read, arg(str(path))) == f"{path}:1: not UTF-8: byte 0x8b at offset 1 of the line"
    assert stream.raw.reads[0] == b"\x1f" and stream.calls == []
    assert not path.exists()


def test_report_on_that_stream_exits_2_naming_line_1(monkeypatch, tmp_path):
    path = tmp_path / "calls.jsonl"
    stream = given(monkeypatch, path, [LOG[:1], LOG[1:]])
    assert run(["report", "--log", str(path)]) == (
        2, "", f"error: {path}:1: not UTF-8: byte 0x8b at offset 1 of the line\n")
    assert stream.raw.reads[0] == b"\x1f" and stream.calls == []


@pytest.mark.parametrize("parts", list(BOTH_FIRST))
@pytest.mark.parametrize("reader", list(READERS))
def test_a_stream_whose_first_read_gives_both_bytes_is_read_as_gzip_with_no_seek(monkeypatch, tmp_path, reader,
                                                                                parts):
    read, arg, data, want = READERS[reader]
    path = tmp_path / "calls.jsonl"
    stream = given(monkeypatch, path, BOTH_FIRST[parts](data))
    assert quiet(read, arg(str(path))) == want
    assert stream.raw.reads[0] == data[:len(stream.raw.reads[0])] and len(stream.raw.reads[0]) >= 2
    assert stream.raw.parts == [] and stream.calls == []


def test_report_through_a_stream_whose_first_read_gives_both_bytes_prints_the_plain_log_s_report(monkeypatch,
                                                                                                 tmp_path):
    plain = tmp_path / "plain.jsonl"
    plain.write_bytes(text(RECORDS))
    want = run(["report", "--log", str(plain)])
    assert want[0] == 0 and want[1] and want[2] == ""
    path = tmp_path / "calls.jsonl"
    stream = given(monkeypatch, path, [LOG[:2], LOG[2:]])
    assert run(["report", "--log", str(path)]) == want
    assert stream.raw.parts == [] and stream.calls == []


def test_a_plain_log_given_one_byte_per_read_is_read_as_its_records(monkeypatch, tmp_path):
    data = text(RECORDS)
    path = tmp_path / "calls.jsonl"
    stream = given(monkeypatch, path, [data[i:i + 1] for i in range(len(data))])
    assert quiet(load_logs, [str(path)]) == RECORDS
    assert stream.raw.reads[0] == b"{" and stream.raw.parts == [] and stream.calls == []


# --- pipes ----------------------------------------------------------------------------------------------------------

def whole_pipe(data):
    """The read end of a pipe that holds ``data`` and whose write end is closed."""
    read_end, write_end = os.pipe()
    try:
        assert os.write(write_end, data) == len(data)
    except BaseException:
        os.close(read_end)
        raise
    finally:
        os.close(write_end)
    return read_end


@PIPES
@pytest.mark.parametrize("by", ["load_logs", "report"])
def test_a_gzip_log_written_whole_to_a_pipe_is_read_as_its_records(tmp_path, by):
    plain = tmp_path / "calls.jsonl"
    plain.write_bytes(text(RECORDS))
    want = run(["report", "--log", str(plain)])
    assert want[0] == 0 and want[1] and want[2] == ""
    read_end = whole_pipe(LOG)
    path = f"/dev/fd/{read_end}"
    try:
        if by == "load_logs":
            assert quiet(load_logs, [path]) == RECORDS
        else:
            assert run(["report", "--log", path]) == want
    finally:
        os.close(read_end)


@PIPES
def test_a_pipe_whose_first_read_gives_0x1f_alone_is_read_as_text_and_refused_at_line_1():
    fcntl = pytest.importorskip("fcntl")
    termios = pytest.importorskip("termios")
    read_end, write_end = os.pipe()
    try:
        assert os.write(write_end, LOG[:1]) == 1
    except BaseException:
        os.close(read_end)
        os.close(write_end)
        raise
    seen = {}

    def left():
        return struct.unpack("i", fcntl.ioctl(read_end, termios.FIONREAD, b"\0\0\0\0"))[0]

    def write_the_rest():  # once the reader's first read has taken the one byte, so that read gave it alone
        try:
            deadline = time.monotonic() + 30
            while left() and time.monotonic() < deadline:
                time.sleep(0.005)
            seen["taken"] = left() == 0
            os.write(write_end, LOG[1:])
        finally:
            os.close(write_end)

    writer = threading.Thread(target=write_the_rest)
    writer.start()
    path = f"/dev/fd/{read_end}"
    try:
        message = raised(load_records, path)
    finally:
        writer.join()
        os.close(read_end)
    assert seen == {"taken": True}
    assert message == f"{path}:1: not UTF-8: byte 0x8b at offset 1 of the line"


# --- the spec lines -------------------------------------------------------------------------------------------------

def section_82():
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index("\n### 8.2 ")
    return design[start:design.index("\n### 8.3 ", start)]


def test_design_8_2_holds_v1_970_before_v1_973():
    # named test_design_8_2_ends_with_v1_970 until v1.973 (row LOG6j), whose bullet follows it
    lines = section_82().split("\n")
    head = [i for i, line in enumerate(lines) if line.startswith("- v1.970 tests (row LOG6b, ")]
    assert len(head) == 1
    subs = []
    for line in lines[head[0] + 1:]:
        if not line.startswith("  - "):
            break
        subs.append(line[4:].split(":", 1)[0])
    assert subs == ["Write", "Stated limits", "Code", "Tests (tests/test_monitor_gzip_write_and_peek_v1_970.py)"]
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_cli_gzip_inputs_v1_967.py): ")
    assert lines[head[0] + len(subs) + 1].startswith("- v1.973 a `Monitor` on a gzip-compressed file (row LOG6j, ")
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("review iter-908 should-fix 2 and 3", "which a writer that compressed under another name would pass",
                 "by their words alone", "`calls.jsonl.gz`, `calls.gz` or `calls.jsonl.GZ`",
                 "keeping its records or not", "so the file starts with `{`",
                 "prints for it what it prints for its plain twin", "A path's name decides no write",
                 "whose first read gives 0x1f alone", "`<path>:1: not UTF-8: byte 0x8b at offset 1 of the line`",
                 "the message of a file compressed twice", "`report --log` exits 2 with it",
                 "two bytes and then one byte per read", "with no call to its `seek` or `tell`",
                 "a plain log given one byte per read", "named by its `/dev/fd` path",
                 "waited until the reader's first read had taken it", "Code: none.", "keeps its 93 names",
                 "a patched `Path.open`", "skipped on win32 or where there is no `/dev/fd`",
                 "the threaded one also where there is no `fcntl` or `termios`",
                 "check of `Monitor`'s source stays"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body


LINE = (
    "- v1.970 (2026-12-14): tests (8.2, row LOG6b, review iter-908 should-fix 2 and 3). A `Monitor` on a path named "
    "`.gz` writes the plain lines it writes on any name, which `load_logs` reads back, and a stream that cannot seek, "
    "a pipe included, is read as text and refused at line 1 when its first read gives 0x1f alone, and as gzip "
    "when it gives both bytes, the reader calling no seek, as 8.2 v1.966 says. No function, record or message "
    "changes, so every README transcript and evidence file keeps its bytes.")
CLAUSE = (
    "v1.970, tests: a `Monitor` on a `.gz`-named path writes the plain lines `load_logs` reads back, and a stream "
    "that cannot seek, a pipe included, is read as text when its first read gives 0x1f alone and as gzip when it "
    "gives both bytes, the reader calling no seek, so 8.2 v1.966's Write and Stated limits are held by behaviour "
    "(row LOG6b)")


def test_the_changelog_holds_v1_970_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_970_and_the_status_line_leads_with_it until v1.971 (row LOG6d),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_970_and_its_clause_comes_second_in_the_status_line until v1.974 (row LOG6l),
    # whose clause pushed v1.969's off, so v1.970's was the line's last, and
    # test_the_changelog_holds_v1_970_and_its_clause_ends_the_status_line until v1.975 (row LOG6o), whose clause
    # pushed v1.970's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-235] == LINE
    assert changelog[-236].startswith("- v1.969 (2026-12-14): ")
    assert sum(x.startswith("- v1.970 ") for x in changelog) == 1
    assert LINE.isascii() and not any(x in LINE for x in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.970, " not in status and "(row LOG6b)" not in status  # from v1.975
    assert "; v1.965, " not in status and "(row LOG5i)" not in status  # v1.970's clause pushed v1.965's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
