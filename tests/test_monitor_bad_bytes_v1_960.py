"""DESIGN 8.2 v1.960 (row LOG5): a log byte that is not UTF-8 is refused naming its file and line.

Through v1.959 the line reader under `load_records`, `load_logs` and `load_audits` read its file as UTF-8 text, so a
byte that is not UTF-8 raised the decoder's `UnicodeDecodeError` from the read, outside the check that names
`<path>:<line number>`, and `model-routing report --log` printed the decoder's message, naming no file or line; a
gzip-compressed log gave the same error on its byte 0x8b. From v1.960 such a line raises `ValueError` naming the file,
the line, the line's first bad byte and its offset, and a file that starts with the gzip bytes 0x1f 0x8b is named a
gzip-compressed file. `load_logs` refuses such a line even as a cut last line or a marked one, since a monitor writes
ASCII. Committed ahead of the code (v1.960 red commit).

From v1.962 (row LOG5b, review iter-902 should-fix 2 to 4) four more cases pin three rules v1.960's Read
states: the offset counts bytes, a line names its first bad byte, and only a file whose line 1 starts with
0x1f 0x8b is named gzip-compressed, so the same bytes on line 3 or after line 1's first byte are a bad byte.

From v1.963 (row LOG5e, review iter-904 should-fix 1) a line 1 that starts with 0x1f then a bad byte other
than 0x8b is a bad byte too, so the pair 0x1f 0x8b names a gzip file, not 0x1f alone.

From v1.964 (row LOG5g, review iter-905 should-fix 1) a line 1 whose second byte is 0x8b after a first
byte other than 0x1f is a bad byte too, so the pair names a gzip file, not 0x8b alone either.

From v1.965 (row LOG5i, review iter-906 should-fix 2) a line 1 that starts with 0x1f and holds 0x8b
later, or starts with 0x8b then 0x1f, is a bad byte too, so the pair names a gzip file only side by side
and in that order.

From v1.966 (row LOG6) a file that starts with 0x1f 0x8b is read as gzip-compressed text, not refused, so the gzip
test asserts the log read; the cases above still hold, since each file they write is plain text.
"""

import contextlib
import gzip
import inspect
import io
import json
import warnings
from pathlib import Path

import pytest

import model_routing
from model_routing import load_audits, load_logs, load_records
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
MARK = "\x18"
TS = "2026-12-14T00:00:00Z"
GZIP = ": a gzip-compressed file (its first two bytes are 0x1f 0x8b), not UTF-8 text: decompress it to read it"


def attempt(call_id, **extra):
    out = {"ts": TS, "call_id": call_id, "task": "t", "flavor": "cost_effective", "model": "a/m", "family": "a",
           "attempt": 0, "final": True, "outcome": "ok", "error": None, "latency_ms": 100.0, "input_tokens": 10,
           "output_tokens": 5, "cost_usd": 0.01, "routing_cost_usd": 0.01}
    out.update(extra)
    return out


RECORDS = [attempt("c1"), attempt("c2", model="b/m", family="b"), attempt("c3"), attempt("c4")]
AUDITS = [{"call_id": f"c{n}", "correct": n % 2 == 0} for n in range(1, 5)]


def bad_log(records, end="\n", byte=b"\xff"):
    """The records' lines with `end` after each, and the `c` of line 3's call id replaced by `byte`; returns the
    file's bytes and that byte's offset in line 3."""
    lines = [json.dumps(rec).encode("ascii") for rec in records]
    at = lines[2].index(b'"c3"') + 1
    lines[2] = lines[2][:at] + byte + lines[2][at + 1:]
    return end.encode("ascii").join(lines) + end.encode("ascii"), at


def bad(path, offset, byte="0xff", number=3):
    return f"{path}:{number}: not UTF-8: byte {byte} at offset {offset} of the line"


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def refused(read, arg, message):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with pytest.raises(ValueError) as exc:
            read(arg)
    assert str(exc.value) == message
    assert not isinstance(exc.value, UnicodeError)
    assert [str(w.message) for w in caught] == []


# --- the read -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("end", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("reader", ["load_records", "load_logs", "load_audits"])
def test_a_bad_byte_on_line_3_is_refused_naming_the_file_line_byte_and_offset(tmp_path, reader, end):
    path = tmp_path / "file.jsonl"
    data, at = bad_log(AUDITS if reader == "load_audits" else RECORDS, end)
    path.write_bytes(data)
    read = {"load_records": load_records, "load_audits": load_audits,
            "load_logs": lambda p: load_logs([p])}[reader]
    refused(read, path, bad(path, at))
    refused(read, str(path), bad(str(path), at))


def test_the_first_bad_byte_of_the_line_is_named_with_its_own_offset(tmp_path):
    path = tmp_path / "calls.jsonl"
    data, at = bad_log(RECORDS, byte=b"\xe9")  # a lead byte with no continuation after it
    path.write_bytes(data.replace(b'"t"', b'"\xfe"', 1))  # line 1's task value: a byte 0xfe on line 1
    lines = data.split(b"\n")
    first = lines[0].index(b'"t"') + 1
    refused(lambda p: load_logs([p]), path, bad(path, first, "0xfe", 1))
    path.write_bytes(data)
    refused(lambda p: load_logs([p]), path, bad(path, at, "0xe9"))


# --- from v1.962 (row LOG5b): the offset in bytes, the first of two bad bytes, the gzip rule's line 1 start ---------

def test_the_offset_is_counted_in_bytes_after_a_two_byte_character(tmp_path):
    path = tmp_path / "calls.jsonl"
    lines = [json.dumps(rec).encode("ascii") for rec in RECORDS]
    lines[2] = lines[2].replace(b'"c3"', '"caf\u00e9 '.encode("utf-8") + b'\xff"', 1)
    path.write_bytes(b"\n".join(lines) + b"\n")
    at = lines[2].index(b"\xff")
    assert at == len(lines[2][:at].decode("utf-8")) + 1  # one more than its index in characters
    refused(lambda p: load_logs([p]), path, bad(path, at))
    refused(load_records, path, bad(path, at))


@pytest.mark.parametrize("pair, first", [(b"\xfe\xff", "0xfe"), (b"\xff\xfe", "0xff")])
def test_a_line_with_two_bad_bytes_names_the_first(tmp_path, pair, first):
    path = tmp_path / "calls.jsonl"
    data, at = bad_log(RECORDS, byte=pair)
    path.write_bytes(data)
    refused(lambda p: load_logs([p]), path, bad(path, at, first))
    refused(load_records, path, bad(path, at, first))


def test_a_line_3_that_starts_with_the_gzip_bytes_is_a_bad_byte_not_a_gzip_file(tmp_path):
    path = tmp_path / "calls.jsonl"
    lines = [json.dumps(rec).encode("ascii") for rec in RECORDS]
    lines[2] = b"\x1f\x8b" + lines[2]
    path.write_bytes(b"\n".join(lines) + b"\n")
    message = bad(path, 1, "0x8b")
    assert message == f"{path}:3: not UTF-8: byte 0x8b at offset 1 of the line"
    refused(lambda p: load_logs([p]), path, message)
    refused(load_records, path, message)
    assert run(["report", "--log", str(path)]) == (2, "", f"error: {message}\n")


@pytest.mark.parametrize("where", ["after a space", "inside the call id"])
def test_a_line_1_that_holds_the_gzip_bytes_after_its_first_byte_is_a_bad_byte(tmp_path, where):
    path = tmp_path / "calls.jsonl"
    lines = [json.dumps(rec).encode("ascii") for rec in RECORDS]
    at = 1 if where == "after a space" else lines[0].index(b'"c1"') + 1
    lines[0] = (b" " + lines[0])[:at] + b"\x1f\x8b" + (b" " + lines[0])[at:] if at == 1 else (
        lines[0][:at] + b"\x1f\x8b" + lines[0][at:])
    path.write_bytes(b"\n".join(lines) + b"\n")
    assert not path.read_bytes().startswith(b"\x1f\x8b") and b"\x1f\x8b" in path.read_bytes().split(b"\n")[0]
    message = bad(path, at + 1, "0x8b", 1)
    refused(lambda p: load_logs([p]), path, message)
    refused(load_records, path, message)
    refused(load_audits, path, message)


# --- from v1.963 (row LOG5e): a line 1 that starts with 0x1f then a bad byte other than 0x8b --------------------------

@pytest.mark.parametrize("second", [b"\xff", b"\x8a"])
def test_a_line_1_that_starts_with_0x1f_then_another_bad_byte_is_a_bad_byte_not_a_gzip_file(tmp_path, second):
    path = tmp_path / "calls.jsonl"
    lines = [json.dumps(rec).encode("ascii") for rec in RECORDS]
    lines[0] = b"\x1f" + second + lines[0]
    path.write_bytes(b"\n".join(lines) + b"\n")
    assert path.read_bytes()[:1] == b"\x1f" and path.read_bytes()[:2] != b"\x1f\x8b"
    message = bad(path, 1, f"0x{second[0]:02x}", 1)
    assert message == f"{path}:1: not UTF-8: byte 0x{second[0]:02x} at offset 1 of the line"
    refused(lambda p: load_logs([p]), path, message)
    refused(load_records, path, message)
    refused(load_audits, path, message)
    assert run(["report", "--log", str(path)]) == (2, "", f"error: {message}\n")


# --- from v1.964 (row LOG5g): a line 1 whose second byte is 0x8b after a first byte other than 0x1f -------------------

@pytest.mark.parametrize("first", [b" ", b"\x1e"])
def test_a_line_1_whose_second_byte_is_0x8b_after_another_first_byte_is_a_bad_byte_not_a_gzip_file(tmp_path, first):
    path = tmp_path / "calls.jsonl"
    lines = [json.dumps(rec).encode("ascii") for rec in RECORDS]
    lines[0] = first + b"\x8b" + lines[0]
    path.write_bytes(b"\n".join(lines) + b"\n")
    assert path.read_bytes()[1:2] == b"\x8b" and path.read_bytes()[:1] != b"\x1f"
    message = bad(path, 1, "0x8b", 1)
    assert message == f"{path}:1: not UTF-8: byte 0x8b at offset 1 of the line"
    refused(lambda p: load_logs([p]), path, message)
    refused(load_records, path, message)
    refused(load_audits, path, message)
    assert run(["report", "--log", str(path)]) == (2, "", f"error: {message}\n")


# --- from v1.965 (row LOG5i): a line 1 that holds 0x1f and 0x8b, not side by side in that order -----------------------

@pytest.mark.parametrize("start, offset", [(b"\x1f \x8b", 2), (b"\x8b\x1f", 0)])
def test_a_line_1_that_holds_0x1f_and_0x8b_not_side_by_side_in_order_is_a_bad_byte_not_a_gzip_file(tmp_path, start, offset):
    path = tmp_path / "calls.jsonl"
    lines = [json.dumps(rec).encode("ascii") for rec in RECORDS]
    lines[0] = start + lines[0]
    path.write_bytes(b"\n".join(lines) + b"\n")
    data = path.read_bytes()
    assert b"\x1f" in data[:2] and data.index(b"\x8b") == offset and data[:2] != b"\x1f\x8b"
    message = bad(path, offset, "0x8b", 1)
    assert message == f"{path}:1: not UTF-8: byte 0x8b at offset {offset} of the line"
    refused(lambda p: load_logs([p]), path, message)
    refused(load_records, path, message)
    refused(load_audits, path, message)
    assert run(["report", "--log", str(path)]) == (2, "", f"error: {message}\n")


def test_a_multibyte_character_cut_at_the_file_s_end_is_refused_not_left_out(tmp_path):
    path = tmp_path / "calls.jsonl"
    whole = "".join(json.dumps(rec) + "\n" for rec in RECORDS[:2]).encode("ascii")
    part = '{"call_id": "caf\u00e9'.encode("utf-8")[:-1]  # the first byte of a two-byte character, no line end
    path.write_bytes(whole + part)
    refused(lambda p: load_logs([p]), path, bad(path, len(part) - 1, "0xc3"))
    refused(load_records, path, bad(path, len(part) - 1, "0xc3"))


def test_a_marked_line_that_holds_a_bad_byte_is_refused(tmp_path):
    path = tmp_path / "calls.jsonl"
    part = b'{"call_id": "\xff'
    lines = [json.dumps(rec).encode("ascii") for rec in RECORDS]
    path.write_bytes(b"\n".join(lines[:2] + [part + MARK.encode("ascii")] + lines[2:]) + b"\n")
    refused(lambda p: load_logs([p]), path, bad(path, len(part) - 1))


def test_a_gzip_compressed_log_is_read_alone_and_as_the_first_of_three(tmp_path):
    # named test_a_gzip_compressed_log_is_named_alone_and_as_the_first_of_three until v1.966 (row LOG6), which
    # reads such a file where v1.960 refused it by the GZIP message
    gz, a, b = tmp_path / "calls.jsonl.1.gz", tmp_path / "calls.jsonl.1", tmp_path / "calls.jsonl"
    gz.write_bytes(gzip.compress("".join(json.dumps(rec) + "\n" for rec in RECORDS[:2]).encode("ascii"), mtime=0))
    a.write_text(json.dumps(RECORDS[2]) + "\n", encoding="utf-8")
    b.write_text(json.dumps(RECORDS[3]) + "\n", encoding="utf-8")
    assert gz.read_bytes()[:2] == b"\x1f\x8b"
    plain = tmp_path / "plain.jsonl"
    plain.write_text("".join(json.dumps(rec) + "\n" for rec in RECORDS), encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert load_logs([gz]) == RECORDS[:2] == load_records(gz)
        assert load_logs([gz, a, b]) == RECORDS
        audits = tmp_path / "audits.jsonl.gz"
        audits.write_bytes(gzip.compress("".join(json.dumps(x) + "\n" for x in AUDITS).encode("ascii"), mtime=0))
        assert load_audits(audits) == {"c1": False, "c2": True, "c3": False, "c4": True}
    assert run(["report", "--log", str(gz)])[0] == 0
    whole = run(["report", "--log", str(plain)])
    assert whole[0] == 0 and run(["report", "--log", str(gz), "--log", str(a), "--log", str(b)]) == whole
    assert run(["report", "--log", str(a), "--log", str(b)])[0] == 0
    assert all(GZIP[2:] not in str(x) for x in (whole, load_logs([gz])))


def test_report_names_the_file_and_line_of_a_bad_byte_among_two_logs(tmp_path):
    good, damaged = tmp_path / "calls.jsonl.1", tmp_path / "calls.jsonl"
    good.write_text("".join(json.dumps(attempt(f"g{n}")) + "\n" for n in range(3)), encoding="utf-8")
    data, at = bad_log(RECORDS)
    damaged.write_bytes(data)
    for extra in ([], ["--json"]):
        assert run(["report", "--log", str(good), "--log", str(damaged)] + extra) == (
            2, "", f"error: {bad(damaged, at)}\n")
    assert run(["report", "--log", str(good)])[0] == 0


# --- unchanged ------------------------------------------------------------------------------------------------------

def test_crlf_cr_and_utf8_logs_read_as_before(tmp_path):
    lf = tmp_path / "lf.jsonl"
    lf.write_bytes("".join(json.dumps(rec) + "\n" for rec in RECORDS).encode("ascii"))
    want = load_logs([lf])
    assert want == RECORDS
    for end in ("\r\n", "\r"):
        path = tmp_path / f"{len(end)}.jsonl"
        path.write_bytes("".join(json.dumps(rec) + end for rec in RECORDS).encode("ascii"))
        assert load_logs([path]) == want and load_records(path) == want
    path = tmp_path / "utf8.jsonl"
    named = RECORDS[:2] + [attempt("caf\u00e9", task="r\u00e9sum\u00e9 \u4e2d")]
    path.write_bytes("".join(json.dumps(rec, ensure_ascii=False) + "\r\n" for rec in named).encode("utf-8"))
    assert load_logs([path]) == named and load_records(path) == named
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        cut = tmp_path / "cut.jsonl"
        cut.write_bytes(lf.read_bytes() + b'{"call_id": "c')  # an ASCII cut last line is left out, as at v1.952
        with pytest.warns(UserWarning, match=r"cut\.jsonl:5: left out a last line with no line end"):
            assert load_logs([cut]) == RECORDS


def test_signatures_and_exports_are_unchanged():
    assert list(inspect.signature(load_records).parameters) == ["path"]
    assert list(inspect.signature(load_logs).parameters) == ["paths"]
    assert list(inspect.signature(load_audits).parameters) == ["path"]
    assert len(model_routing.__all__) == 93
    assert not {"load_gzip_logs", "NOT_UTF8"} & set(model_routing.__all__)


# --- the spec lines -------------------------------------------------------------------------------------------------

def section_82():
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index("\n### 8.2 ")
    return design[start:design.index("\n### 8.3 ", start)]


def test_design_8_2_states_v1_960():
    # named test_design_8_2_ends_with_v1_960 until v1.961 (row LOG5a), whose item follows it
    lines = section_82().split("\n")
    head = [i for i, text in enumerate(lines) if text.startswith("- v1.960 a byte that is not UTF-8 (row LOG5; ")]
    assert len(head) == 1
    subs = []
    for text in lines[head[0] + 1:]:
        if not text.startswith("  - "):
            break
        subs.append(text[4:].split(":", 1)[0])
    assert subs == ["Read", "Readers", "Cut line", "Unchanged", "Stated limits",
                    "Tests (tests/test_monitor_bad_bytes_v1_960.py)", "Not in this version"]
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_design_write_errors_limits_v1_959.py): ")
    assert lines[head[0] + len(subs) + 1].startswith("- v1.961 docs, code and tests (row LOG5a, ")  # from v1.961
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("`error: 'utf-8' codec can't decode byte 0xff in position 1195: invalid start byte`",
                 "`<path>:<line number>: not UTF-8: byte 0x<two hex digits> at offset <n> of the line`",
                 "counted from 0", "`<path>:1: a gzip-compressed file (its first two bytes are 0x1f 0x8b), not UTF-8 "
                 "text: decompress it to read it`", "a file's last line with no line end and a line ending with "
                 "v1.954's mark too", "a `Monitor` writes ASCII", "`\\r\\n` and `\\r` read as line ends",
                 "the read stops at the first line that holds one", "reading a gzip-compressed log (row LOG6)",
                 "`model_routing.__all__` are unchanged"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    limits = [text for text in lines if text.startswith("  - Stated limits: a cut inside a multibyte character ")]
    assert limits == ["  - Stated limits: a cut inside a multibyte character is refused, from v1.960 by a "
                      "`ValueError` naming its line, where the decoder's error named none (restated at v1.960, row "
                      "LOG5); a `Monitor` writes ASCII (`json.dumps` escapes the rest), so a line it writes cannot be "
                      "cut there. A record whose write a crash cut is lost, and the warning is its only trace."]
    assert "raises the decoder's error as before" not in DESIGN.read_text(encoding="utf-8")


V1_960_LINE = (
    "- v1.960 (2026-12-14): spec, code and tests (8.2, row LOG5). A log line whose bytes are not UTF-8 raises "
    "`ValueError` naming `<path>:<line number>`, the line's first bad byte and its offset, and a file that starts with "
    "a gzip header is named a gzip-compressed file, under `load_records`, `load_logs` and `load_audits` and so "
    "every `--log` read, where the decoder's error named no file or line; `load_logs` refuses such a line even as a "
    "cut last line, since a monitor writes ASCII. A UTF-8 file, with `\\r\\n` or `\\r` line ends too, reads as before.")
CLAUSE_V1_960 = (
    "v1.960, spec, code and tests: a log line whose bytes are not UTF-8 raises `ValueError` naming its file, line and "
    "first bad byte, and a gzip-compressed file is named as one, under `load_records`, `load_logs`, `load_audits` and "
    "every `--log` read, where the decoder's error named no file or line (row LOG5)")


def test_the_changelog_holds_v1_960_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_960_and_the_status_line_leads_with_it until v1.961 (row LOG5a),
    # whose line follows it and whose clause leads, then
    # test_the_changelog_holds_v1_960_and_its_clause_comes_second_in_the_status_line until v1.964 (row LOG5g),
    # whose clause pushed v1.959's off, so v1.960's was the line's last, and
    # test_the_changelog_holds_v1_960_and_its_clause_ends_the_status_line until v1.965 (row LOG5i), whose clause
    # pushed v1.960's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-243] == V1_960_LINE
    assert changelog[-244].startswith("- v1.959 (2026-12-14): ")
    assert sum(line.startswith("- v1.960 ") for line in changelog) == 1
    assert V1_960_LINE.isascii() and not any(d in V1_960_LINE for d in NO_DASH)
    assert len(V1_960_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.961 (row LOG5a)
    assert "; v1.960, " not in status and "(row LOG5)" not in status and CLAUSE_V1_960 not in status  # from v1.965 (row LOG5i)
    assert "; v1.959, " not in status and "(row LOG3c)" not in status  # from v1.964 (row LOG5g)
    assert "; v1.955, " not in status and "(row LOG2c)" not in status  # v1.960's clause pushed v1.955's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
