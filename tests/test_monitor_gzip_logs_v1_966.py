"""DESIGN 8.2 v1.966 (row LOG6): a gzip-compressed log is read where it lies.

Through v1.965 the line reader under `load_records`, `load_logs` and `load_audits` refused a file whose first two
bytes are 0x1f 0x8b by v1.960's gzip-compressed message, so a rotation that compresses a log's older files left
`model-routing report --log` unable to read them. From v1.966 such a file is read as gzip-compressed UTF-8 JSONL by a
plain file's rules (its line numbers counted in its text; the bad-byte, cut-line, mark and two-file checks), and a
gzip file that cannot be read whole raises `ValueError` naming the file and the lines read before the error.
Committed ahead of the code (v1.966 red commit).

From v1.967 (row LOG6a) v1.967's item follows v1.966's in 8.2 and its CHANGELOG line follows v1.966's, its Status
clause leading, so the tests that read v1.966's as last or leading say they come before those.

From v1.971 (row LOG6d, review iter-909 should-fix 2) v1.971's Status clause pushes v1.966's off, so the test
that read v1.966's as the line's last says it has left the line.

From v1.973 (row LOG6j, review iter-913 nit 6) `Monitor`'s docstring and its refusal of a gzip file name gzip,
so the check that a monitor never writes gzip reads its code, no name `gzip` or `zlib`, not its words.
"""

import ast
import contextlib
import gzip
import inspect
import io
import json
import sys
import warnings
from pathlib import Path

import pytest

import model_routing
from model_routing import Monitor, load_audits, load_logs, load_records
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
MARK = "\x18"
TS = "2026-12-14T00:00:00Z"


def attempt(call_id, **extra):
    out = {"ts": TS, "call_id": call_id, "task": "t", "flavor": "cost_effective", "model": "a/m", "family": "a",
           "attempt": 0, "final": True, "outcome": "ok", "error": None, "latency_ms": 100.0, "input_tokens": 10,
           "output_tokens": 5, "cost_usd": 0.01, "routing_cost_usd": 0.01}
    out.update(extra)
    return out


RECORDS = [attempt("c1"), attempt("c2", model="b/m", family="b"), attempt("c3"), attempt("c4")]
AUDITS = [{"call_id": f"c{n}", "correct": n % 2 == 0} for n in range(1, 5)]


def text(records, end="\n"):
    return "".join(json.dumps(rec) + end for rec in records).encode("ascii")


def packed(path, data):
    path.write_bytes(gzip.compress(data, mtime=0))
    assert path.read_bytes()[:2] == b"\x1f\x8b"
    return path


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def quiet(read, arg):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return read(arg)


def raised(read, arg):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with pytest.raises(ValueError) as exc:
            read(arg)
    assert [str(w.message) for w in caught] == []
    return str(exc.value)


def warned(read, arg):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        got = read(arg)
    return got, [str(w.message) for w in caught]


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    assert run(["demo", "--out", str(out)])[0] == 0
    return out / "calls.jsonl"


# --- the read -------------------------------------------------------------------------------------------------------

def test_a_rotation_whose_oldest_file_is_gzip_compressed_reads_as_the_unrotated_log(demo, tmp_path):
    lines = demo.read_bytes().splitlines(keepends=True)
    assert len(lines) == 456
    gz, a, b = tmp_path / "calls.jsonl.2.gz", tmp_path / "calls.jsonl.1", tmp_path / "calls.jsonl"
    packed(gz, b"".join(lines[:200]))
    a.write_bytes(b"".join(lines[200:400]))
    b.write_bytes(b"".join(lines[400:]))
    want = quiet(load_records, demo)
    assert len(want) == 456
    assert quiet(lambda p: load_logs([p, a, b]), gz) == want
    assert quiet(lambda p: load_logs([p]), gz) == want[:200] == quiet(load_records, gz)
    for extra in ([], ["--json"]):
        whole = run(["report", "--log", str(demo)] + extra)
        assert whole[0] == 0 and whole[1] and whole[2] == ""
        assert run(["report", "--log", str(gz), "--log", str(a), "--log", str(b)] + extra) == whole


def test_load_records_and_load_audits_read_a_gzip_file(tmp_path):
    assert quiet(load_records, packed(tmp_path / "calls.jsonl.gz", text(RECORDS))) == RECORDS
    audits = packed(tmp_path / "audits.jsonl.gz", text(AUDITS))
    assert quiet(load_audits, audits) == {f"c{n}": n % 2 == 0 for n in range(1, 5)}
    assert quiet(load_audits, str(audits)) == quiet(load_audits, audits)


@pytest.mark.parametrize("end", ["\r\n", "\r"])
def test_a_gzip_file_s_line_ends_read_as_a_plain_file_s(tmp_path, end):
    gz = packed(tmp_path / "calls.jsonl.gz", text(RECORDS, end))
    assert quiet(lambda p: load_logs([p]), gz) == RECORDS == quiet(load_records, gz)


def test_a_file_of_two_gzip_members_reads_as_their_texts_in_order(tmp_path):
    gz = tmp_path / "calls.jsonl.gz"
    gz.write_bytes(gzip.compress(text(RECORDS[:2]), mtime=0) + gzip.compress(text(RECORDS[2:]), mtime=0))
    assert quiet(lambda p: load_logs([p]), gz) == RECORDS == quiet(load_records, gz)


def twin(tmp_path, data, read):
    """The message `read` raises on `data` as a plain file and as a gzip file, the plain file's path made the gzip
    file's, so the two are compared word for word."""
    plain, gz = tmp_path / "plain.jsonl", tmp_path / "packed.jsonl.gz"
    plain.write_bytes(data)
    packed(gz, data)
    return raised(read, plain).replace(str(plain), str(gz)), raised(read, gz), gz


def test_line_3_of_a_gzip_file_is_named_by_its_number_in_the_text(tmp_path):
    lines = text(RECORDS).split(b"\n")
    lines[2] = lines[2][:-1]  # no closing brace: line 3 is no JSON
    want, got, gz = twin(tmp_path, b"\n".join(lines), load_records)
    assert got == want and got.startswith(f"{gz}:3: invalid JSON: ")
    lines = text(RECORDS).split(b"\n")
    at = lines[2].index(b'"c3"') + 1
    lines[2] = lines[2][:at] + b"\xff" + lines[2][at + 1:]
    for read in (load_records, lambda p: load_logs([p])):
        want, got, gz = twin(tmp_path, b"\n".join(lines), read)
        assert got == want == f"{gz}:3: not UTF-8: byte 0xff at offset {at} of the line"


def test_a_gzip_file_s_cut_last_line_is_left_out_and_named_as_a_plain_file_s(tmp_path):
    data = text(RECORDS) + b'{"call_id": "c'
    plain, gz = tmp_path / "plain.jsonl", packed(tmp_path / "packed.jsonl.gz", data)
    plain.write_bytes(data)
    got, messages = warned(lambda p: load_logs([p]), gz)
    want, plain_messages = warned(lambda p: load_logs([p]), plain)
    assert got == want == RECORDS
    assert messages == [m.replace(str(plain), str(gz)) for m in plain_messages]
    assert len(messages) == 1 and messages[0].startswith(f"{gz}:5: left out a last line with no line end that is no "
                                                        f"JSON, read as a write in progress: ")
    assert raised(load_records, gz) == raised(load_records, plain).replace(str(plain), str(gz))
    assert raised(load_records, gz).startswith(f"{gz}:5: invalid JSON: ")


def test_a_gzip_file_s_marked_line_is_left_out_and_named_as_a_plain_file_s(tmp_path):
    lines = text(RECORDS).split(b"\n")
    data = b"\n".join(lines[:2] + [b'{"call_id": "c' + MARK.encode("ascii")] + lines[2:])
    plain, gz = tmp_path / "plain.jsonl", packed(tmp_path / "packed.jsonl.gz", data)
    plain.write_bytes(data)
    got, messages = warned(lambda p: load_logs([p]), gz)
    want, plain_messages = warned(lambda p: load_logs([p]), plain)
    assert got == want == RECORDS
    assert messages == [m.replace(str(plain), str(gz)) for m in plain_messages]
    assert len(messages) == 1 and messages[0].startswith(f"{gz}:3: left out a cut line a later write ended with the "
                                                        f"mark, read as a write a crash cut: ")
    assert raised(load_records, gz).startswith(f"{gz}:3: invalid JSON: ")


def test_a_record_in_a_gzip_file_and_a_plain_one_is_named_in_both(tmp_path):
    gz, plain = packed(tmp_path / "calls.jsonl.1.gz", text(RECORDS[:2])), tmp_path / "calls.jsonl"
    plain.write_bytes(text(RECORDS[1:3]))
    assert raised(lambda p: load_logs([p, plain]), gz) == (
        f"{plain}:1: the same record as {gz}:2: a log given twice, or a copy of one, would count it twice")


# --- a gzip file that cannot be read whole ---------------------------------------------------------------------------

def broken(good, more):
    """Gzip files that cannot be read whole, made from `good`, the gzip file of four lines, and `more`, a plain line:
    each with the lines read before its error and a word of that error."""
    return {
        "truncated in its stream": (good[:12], 0, "Compressed file ended before the end-of-stream marker was reached"),
        "truncated in its trailer": (good[:-4], 4, "Compressed file ended before the end-of-stream marker was reached"),
        "a failed CRC check": (good[:-8] + b"\0\0\0\0" + good[-4:], 4, "CRC check failed"),
        "a bad block": (good[:10] + b"\xff" * 8 + good[18:], 0, "invalid block type"),
        "a bad header": (b"\x1f\x8b\x09" + good[3:], 0, "Unknown compression method"),
        "plain lines after the member": (good + more, 4, "Not a gzipped file"),
    }


CASES = list(broken(b"", b""))


@pytest.mark.parametrize("case", CASES)
def test_a_gzip_file_that_cannot_be_read_whole_is_refused_naming_the_file_and_the_lines_read(tmp_path, case):
    gz, plain = tmp_path / "calls.jsonl.1.gz", tmp_path / "calls.jsonl"
    data, lines, detail = broken(gzip.compress(text(RECORDS), mtime=0), text([attempt("c9")]))[case]
    gz.write_bytes(data)
    plain.write_bytes(text([attempt("p1")]))
    head = f"{gz}: a gzip-compressed file that cannot be read after line {lines}: "
    for read in (load_records, lambda p: load_logs([p]), lambda p: load_logs([p, plain]),
                 lambda p: load_logs([plain, p])):
        message = raised(read, gz)
        assert message.startswith(head) and detail in message[len(head):], (case, message)
    message = raised(load_records, gz)
    for args in (["--log", str(gz)], ["--log", str(gz), "--log", str(plain)], ["--log", str(plain), "--log", str(gz)]):
        assert run(["report"] + args) == (2, "", f"error: {message}\n")
    audits = tmp_path / "audits.jsonl.gz"
    audits.write_bytes(broken(gzip.compress(text(AUDITS), mtime=0), text([{"call_id": "c9", "correct": True}]))[case][0])
    message = raised(load_audits, audits)
    head = f"{audits}: a gzip-compressed file that cannot be read after line {lines}: "
    assert message.startswith(head) and detail in message[len(head):], (case, message)


def test_a_file_compressed_twice_is_read_once_and_its_line_1_named_a_bad_byte(tmp_path):
    gz = tmp_path / "calls.jsonl.gz.gz"
    gz.write_bytes(gzip.compress(gzip.compress(text(RECORDS), mtime=0), mtime=0))
    message = raised(load_records, gz)
    assert message == f"{gz}:1: not UTF-8: byte 0x8b at offset 1 of the line"
    assert raised(lambda p: load_logs([p]), gz) == message
    assert run(["report", "--log", str(gz)]) == (2, "", f"error: {message}\n")


def test_a_plain_file_that_starts_with_0x1f_alone_is_still_a_bad_byte(tmp_path):
    path = tmp_path / "calls.jsonl"
    path.write_bytes(b"\x1f\xff" + text(RECORDS))
    assert raised(load_records, path) == f"{path}:1: not UTF-8: byte 0xff at offset 1 of the line"


# --- unchanged ------------------------------------------------------------------------------------------------------

def test_model_routing_imports_the_standard_library_alone():
    found = set()
    for path in sorted((ROOT / "model_routing").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                found.add(node.module.split(".")[0])
    assert found and found <= set(sys.stdlib_module_names), found - set(sys.stdlib_module_names)
    monitor = ast.parse((ROOT / "model_routing" / "monitor.py").read_text(encoding="utf-8"))
    top = {alias.name for node in monitor.body if isinstance(node, ast.Import) for alias in node.names}
    assert {"gzip", "io", "zlib"} <= top


def test_a_monitor_never_writes_gzip():
    # from v1.973 (row LOG6j) Monitor's docstring and its refusal of a gzip file name gzip, so this reads its code,
    # where it asserted that its source held no word "gzip"
    tree = ast.parse(inspect.getsource(Monitor))
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    assert not names & {"gzip", "zlib"} and "GzipFile" not in {n.attr for n in ast.walk(tree)
                                                              if isinstance(n, ast.Attribute)}


def test_signatures_and_exports_are_unchanged():
    assert list(inspect.signature(load_records).parameters) == ["path"]
    assert list(inspect.signature(load_logs).parameters) == ["paths"]
    assert list(inspect.signature(load_audits).parameters) == ["path"]
    assert len(model_routing.__all__) == 93
    assert "a gzip-compressed file (its first two bytes" not in inspect.getsource(model_routing.monitor)


def test_the_docstrings_name_the_gzip_read():
    from model_routing.monitor import _numbered_objects
    assert "From v1.966 (DESIGN 8.2, row LOG6)" in load_logs.__doc__
    assert "0x1f 0x8b" in load_records.__doc__ and "gzip" in load_records.__doc__
    assert "DESIGN 8.2 v1.966" in _numbered_objects.__doc__


# --- the spec lines -------------------------------------------------------------------------------------------------

def section_82():
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index("\n### 8.2 ")
    return design[start:design.index("\n### 8.3 ", start)]


def test_design_8_2_states_v1_966():
    # named test_design_8_2_ends_with_v1_966 until v1.967 (row LOG6a), whose item follows it
    lines = section_82().split("\n")
    head = [i for i, line in enumerate(lines) if line.startswith("- v1.966 a gzip-compressed log (row LOG6; ")]
    assert len(head) == 1
    subs = []
    for line in lines[head[0] + 1:]:
        if not line.startswith("  - "):
            break
        subs.append(line[4:].split(":", 1)[0])
    assert subs == ["Read", "Readers", "Errors", "Write", "Unchanged", "Stated limits", "Restated in place", "Code",
                    "Tests (tests/test_monitor_gzip_logs_v1_966.py)"]
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_design_gzip_pair_order_v1_965.py): ")
    assert lines[head[0] + len(subs) + 1].startswith("- v1.967 docs and tests (row LOG6a, ")  # from v1.967
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("logrotate's `compress` option", "as gzip-compressed UTF-8 JSONL",
                 "`<path>: a gzip-compressed file that cannot be read after line <n>: <the error>`",
                 "`EOFError`", "`gzip.BadGzipFile` or `zlib.error`", "0 when none",
                 "`<path>:1: not UTF-8: byte 0x8b at offset 1 of the line`", "never gzip",
                 "`model_routing.__all__` (93 names) are unchanged", "one `peek` of the file's read buffer",
                 "the demo log split 200, 200 and 56 records"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body


def test_v1_960_s_three_texts_are_restated_and_their_other_words_kept():
    lines = section_82().split("\n")
    read = [line for line in lines if line.startswith("  - Read: from v1.960 each line is checked before it is parsed")]
    assert len(read) == 1 and read[0].endswith(
        "raises `<path>:1: a gzip-compressed file (its first two bytes are 0x1f 0x8b), not UTF-8 text: decompress it "
        "to read it` instead. From v1.966 such a file is read as gzip-compressed text by 8.2 v1.966's rules, not "
        "refused (restated at v1.966, row LOG6).")
    tests = [line for line in lines if line.startswith("  - Tests (tests/test_monitor_bad_bytes_v1_960.py): ")]
    assert len(tests) == 1 and tests[0].endswith(
        "`load_audits` and `model-routing report --log` (restated at v1.965, row LOG5i). From v1.966 its "
        "gzip-compressed log, alone and as the first of three files, is read, not refused, by `load_logs`, "
        "`load_records`, `load_audits` and `model-routing report --log` (restated at v1.966, row LOG6).")
    assert tests[0].count("(named gzip-compressed, exit 2)") == 1  # v1.960's words keep their bytes
    assert lines.count("  - Not in this version: reading a gzip-compressed log (row LOG6), which v1.966 reads "
                       "(restated at v1.966).") == 1
    assert "  - Not in this version: reading a gzip-compressed log (row LOG6)." not in lines


LINE = (
    "- v1.966 (2026-12-14): spec, code and tests (8.2, row LOG6). `load_logs`, `load_records` and `load_audits`, and "
    "so every `--log` read, read a file whose first two bytes are 0x1f 0x8b as gzip-compressed UTF-8 JSONL by a plain "
    "file's rules (line numbers in its text, the bad-byte, cut-line, mark and two-file checks), where v1.960 refused "
    "it, so a log rotated with compression is read where it lies; a gzip file that cannot be read whole raises "
    "`ValueError` naming the file. A plain file reads as before.")
CLAUSE = (
    "v1.966, spec, code and tests: `load_logs`, `load_records`, `load_audits` and every `--log` read a file whose "
    "first two bytes are 0x1f 0x8b as gzip-compressed text by a plain file's rules, where v1.960 refused it, and a "
    "gzip file that cannot be read whole raises `ValueError` naming the file (row LOG6)")


def test_the_changelog_holds_v1_966_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_966_and_the_status_line_leads_with_it until v1.967 (row LOG6a),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_966_and_its_clause_comes_second_in_the_status_line until v1.970 (row LOG6b),
    # whose clause pushed v1.965's off, so v1.966's was the line's last, and
    # test_the_changelog_holds_v1_966_and_its_clause_ends_the_status_line until v1.971 (row LOG6d), whose clause
    # pushed v1.966's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-239] == LINE
    assert changelog[-240].startswith("- v1.965 (2026-12-14): ")
    assert sum(line.startswith("- v1.966 ") for line in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.967 (row LOG6a)
    assert CLAUSE not in status and "; v1.966, " not in status and "(row LOG6)" not in status  # from v1.971
    assert "; v1.961, " not in status and "(row LOG5a)" not in status
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
