"""DESIGN 12.1 v1.971 (row LOG6d, review iter-909 should-fix 2): `evaluate --outcomes` reads its matrix by 8.2's reader.

To v1.970 `load_outcomes`, and with it `model-routing evaluate --outcomes`, opened the outcome matrix as plain UTF-8
text by a reader of its own, so a gzip-compressed matrix, or any byte that is no UTF-8, raised the decoder's
`UnicodeDecodeError`, whose message names no file, while every other JSONL file the CLI reads is named as
`<path>:<line>`. From v1.971 `_read_rows` returns the objects of 8.2's reader (`load_records`' own), so a gzip matrix
is read as its plain twin, one cut short or holding a byte that is no UTF-8 is refused naming the file, and a bad
line's message is 8.2's. A plain UTF-8 matrix gives every v1.970 Outcome, so no README transcript or evidence file
changes.

From v1.972 (row LOG6e, review iter-909 should-fix 3 and nit 1) v1.972's CHANGELOG line follows v1.971's, its
Status clause leading, so the test that read v1.971's as last and leading says it comes second.

From v1.975 (row LOG6o, 4.8 v1.974's stated limits) v1.975's Status clause pushes v1.970's off, so the
test that read v1.971's clause before v1.970's says it ends the line.

From v1.976 (row PRICE3) v1.976's Status clause pushes v1.971's off, so the test that read v1.971's as the line's
last says it has left.
"""

import ast
import contextlib
import gzip
import io
import json
import warnings
from pathlib import Path

import pytest

from model_routing import load_outcomes, load_records
from model_routing.cli import main
from model_routing.evaluate import _read_rows

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.971, row LOG6d)"
CLAUSE = (
    "v1.971, spec, code and tests: `load_outcomes` and `evaluate --outcomes` read the outcome matrix by 8.2's "
    "reader, so a gzip-compressed matrix is read as its rows and a byte that is no UTF-8 is refused naming "
    "`<path>:<line>`, where v1.970 gave the decoder's message, which names no file (row LOG6d)")
LINE = (
    "- v1.971 (2026-12-14): spec, code and tests (12.1, row LOG6d, review iter-909 should-fix 2). `load_outcomes`, "
    "and with it `evaluate --outcomes`, reads the outcome matrix by 8.2's reader: a gzip-compressed matrix is read as "
    "its plain twin, and a byte that is no UTF-8 is refused as `<path>:<line>: not UTF-8`, where v1.970 gave the "
    "decoder's message, naming no file; a bad line's message is 8.2's. A plain UTF-8 matrix gives every v1.970 row, "
    "so no README transcript or evidence file changes.")
R_READERS = (" From v1.971 `evaluate --outcomes` reads its matrix by this reader too, by 12.1 v1.971, so a "
             "gzip-compressed matrix is read as its rows " + MARK + ".")
R_LIMITS = (" From v1.971 `evaluate --outcomes` reads the matrix by 8.2's reader, so a gzip-compressed matrix is read "
            "as its rows and a byte that is no UTF-8 is refused naming `<path>:<line>`, and the second limit no "
            "longer holds either, by 12.1 v1.971 " + MARK + ".")
R_WORKFLOWS = (" From v1.971 `evaluate --outcomes` names its file, by 12.1 v1.971, and `calibrate --workflows` still "
               "does not, row LOG6l " + MARK + ".")


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


ROWS = [{"task": "t", "item": f"q{i:02d}", "model": m, "correct": m == "a/best" or i % 4 != 0, "cost_usd": c}
        for i in range(40) for m, c in (("a/cheap", 0.001), ("a/best", 0.01))]
TEXT = "".join(json.dumps(row) + "\n" for row in ROWS).encode("ascii")


def write(path, data):
    path.write_bytes(data)
    return path


def packed(path, data, mtime=0):
    path.write_bytes(gzip.compress(data, mtime=mtime))
    assert path.read_bytes()[:2] == b"\x1f\x8b"
    return path


def refused(path, message):
    """`load_outcomes(path)` and `evaluate --outcomes path` both refuse it with `message`, naming the file."""
    with pytest.raises(ValueError) as exc:
        load_outcomes(path)
    assert str(exc.value) == message
    assert run(["evaluate", "--outcomes", str(path)]) == (2, "", f"error: {message}\n")
    assert str(path) in message


# --- a gzip matrix is read as its plain twin ---------------------------------------------------------------------

@pytest.mark.parametrize("name", ["matrix.jsonl.gz", "matrix.gz", "matrix.jsonl"])
@pytest.mark.parametrize("mtime", [0, 1765000000])
def test_load_outcomes_reads_a_gzip_matrix_as_its_plain_twin(tmp_path, name, mtime):
    plain = write(tmp_path / "plain.jsonl", TEXT)
    gz = packed(tmp_path / name, TEXT, mtime)
    assert load_outcomes(gz) == load_outcomes(plain)
    assert len(load_outcomes(gz)) == 80
    assert _read_rows(gz) == _read_rows(plain) == ROWS


@pytest.mark.parametrize("extra", [[], ["--json"], ["--bar", "0.9", "--seeds", "3"]])
def test_evaluate_prints_for_a_gzip_matrix_what_it_prints_for_its_plain_twin(tmp_path, extra):
    plain = write(tmp_path / "matrix.jsonl", TEXT)
    want = run(["evaluate", "--outcomes", str(plain)] + extra)
    assert want[0] == 0 and want[1] and want[2] == ""
    for mtime in (0, 1765000000):
        gz = packed(tmp_path / f"matrix-{mtime}.jsonl.gz", TEXT, mtime)
        assert run(["evaluate", "--outcomes", str(gz)] + extra) == want


def test_a_gzip_matrix_keeps_blank_lines_and_line_ends_as_its_plain_twin(tmp_path):
    lines = [json.dumps(row) for row in ROWS]
    data = ("\n\n".join(lines[:3]) + "\r\n" + "\r\n".join(lines[3:]) + "\n\n").encode("ascii")
    assert load_outcomes(packed(tmp_path / "m.jsonl.gz", data)) == load_outcomes(write(tmp_path / "m.jsonl", TEXT))


def test_read_rows_returns_what_load_records_reads(tmp_path):
    for path in (write(tmp_path / "m.jsonl", TEXT), packed(tmp_path / "m.jsonl.gz", TEXT)):
        assert _read_rows(path) == load_records(path)


# --- refusals name the file --------------------------------------------------------------------------------------

def test_a_gzip_matrix_cut_short_names_the_file_and_the_lines_read(tmp_path):
    gz = write(tmp_path / "m.jsonl.gz", gzip.compress(TEXT, mtime=0)[:-6])
    with pytest.raises(ValueError) as exc:
        load_records(gz)
    message = str(exc.value)
    assert message.startswith(f"{gz}: a gzip-compressed file that cannot be read after line ")
    refused(gz, message)


def test_a_matrix_compressed_twice_is_refused_at_line_1(tmp_path):
    twice = packed(tmp_path / "m.jsonl.gz.gz", gzip.compress(TEXT, mtime=0))
    refused(twice, f"{twice}:1: not UTF-8: byte 0x8b at offset 1 of the line")


def test_evaluate_on_a_gzip_matrix_no_longer_gives_the_decoder_s_message(tmp_path):
    gz = packed(tmp_path / "m.jsonl.gz", TEXT)
    code, out, err = run(["evaluate", "--outcomes", str(gz)])
    assert code == 0 and "codec" not in err  # v1.970: error: 'utf-8' codec can't decode byte 0x8b in position 1


@pytest.mark.parametrize("pack", [False, True])
def test_a_byte_that_is_no_utf_8_on_line_2_is_refused_naming_the_line_and_offset(tmp_path, pack):
    bad = TEXT.split(b"\n")
    assert bad[1].startswith(b'{"task": "t"')
    bad[1] = b'{"task": "t\xe9"' + bad[1][len(b'{"task": "t"'):]
    data = b"\n".join(bad)
    path = packed(tmp_path / "m.jsonl.gz", data) if pack else write(tmp_path / "m.jsonl", data)
    refused(path, f"{path}:2: not UTF-8: byte 0xe9 at offset 11 of the line")


def test_a_line_that_is_no_json_names_the_error_with_its_place(tmp_path):
    path = write(tmp_path / "m.jsonl", TEXT.split(b"\n", 1)[0] + b"\n\n{not json\n")
    with pytest.raises(json.JSONDecodeError) as exc:
        json.loads("{not json\n")
    assert " (char 1)" in str(exc.value)
    refused(path, f"{path}:3: invalid JSON: {exc.value}")  # v1.970 gave the error's message alone


@pytest.mark.parametrize("line, kind", [(b"[1, 2]", "list"), (b'"x"', "str"), (b"3", "int"), (b"null", "NoneType")])
def test_a_line_that_is_no_object_names_its_type(tmp_path, line, kind):
    path = write(tmp_path / "m.jsonl", line + b"\n")
    refused(path, f"{path}:1: expected a JSON object, got {kind}")  # v1.970 named no type


def test_a_cut_last_line_is_refused_at_its_line_with_no_warning(tmp_path):
    path = write(tmp_path / "m.jsonl", TEXT + b'{"task": "t", "it')
    with pytest.raises(json.JSONDecodeError) as exc:
        json.loads('{"task": "t", "it')
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        refused(path, f"{path}:81: invalid JSON: {exc.value}")


def test_a_missing_matrix_raises_file_not_found_as_before(tmp_path):
    path = tmp_path / "none.jsonl"
    with pytest.raises(FileNotFoundError):
        load_outcomes(path)
    assert run(["evaluate", "--outcomes", str(path)]) == (
        2, "", f"error: [Errno 2] No such file or directory: '{path}'\n")


def test_read_rows_returns_the_objects_of_the_shared_reader():
    source = (ROOT / "model_routing" / "evaluate.py").read_text(encoding="utf-8")
    reader = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == "_read_rows"][0]
    calls = [ast.unparse(n) for n in ast.walk(reader) if isinstance(n, ast.Call)]
    assert calls == ["_numbered_objects(path)"]
    body = ast.get_source_segment(source, reader)
    assert "open(" not in body and "json.loads" not in body


# --- the spec lines ----------------------------------------------------------------------------------------------

def section(number, after):
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index(f"\n### {number} ")
    return design[start:design.index(f"\n### {after} ", start)]


def test_design_12_1_holds_v1_971_before_v1_1143():
    # named test_design_12_1_ends_with_v1_971 until v1.1143 (row OUTC1), whose block follows it
    lines = section("12.1", "12.2").split("\n")
    head = [i for i, x in enumerate(lines) if x.startswith("- v1.971 reader (row LOG6d, review iter-909 should-fix 2; ")]
    assert len(head) == 1
    end = next(i for i in range(head[0] + 1, len(lines)) if not lines[i].startswith("  - "))  # from v1.1143 (row OUTC1)
    subs = [x[4:].split(":", 1)[0] for x in lines[head[0] + 1:end]]
    assert subs == ["Read", "Messages", "Unchanged", "Not in this version", "Code",
                    "Tests (tests/test_evaluate_gzip_matrix_v1_971.py)"]
    assert lines[head[0] + 1 + len(subs)].startswith("- v1.1143 outcome values (row OUTC1, ")  # from v1.1143 (row OUTC1)
    assert lines[head[0] - 1].startswith("  - Not in this version: the table in `model-routing evaluate` (row DEL1f, ")
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("opened the matrix as plain UTF-8 text by a reader of its own",
                 "`'utf-8' codec can't decode byte 0x8b in position 1: invalid start byte` for a gzip file",
                 "the one `load_records` reads by", "whatever its gzip header",
                 "`<path>: a gzip-compressed file that cannot be read after line <n>: <the error>`",
                 "`<path>:<line>: not UTF-8: byte 0x<hh> at offset <k> of the line`",
                 "`<path>:1: not UTF-8: byte 0x8b at offset 1 of the line`",
                 "`<path>:<line>: invalid JSON: <the JSON error>`", "where v1.970 gave the error's message alone",
                 "`<path>:<line>: expected a JSON object, got <type>`", "where v1.970 named no type",
                 "every README transcript and evidence file keeps its bytes", "`FileNotFoundError`",
                 "are `load_logs`' alone", "10 v1.969's stated limits, row LOG6l",  # from v1.974 (row LOG6l)
                 "`_numbered_objects(path)`", "keeps its 93 names",
                 "v1.967's limit test is restated as the gzip read"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    start = body.index("`<path>:1: not UTF-8") + 1
    assert body[start:body.index("`", start)] == "<path>:1: not UTF-8: byte 0x8b at offset 1 of the line"


def test_the_three_restated_sentences_and_their_marks():
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count(MARK) == 3
    lines = design.split("\n")
    readers = [x for x in section("8.2", "8.3").split("\n")
               if x.startswith("  - Readers: `load_records`, `load_logs` and `load_audits` all read it, ")]
    assert len(readers) == 1 and readers[0].endswith(
        " which reads plain UTF-8 alone (restated at v1.967, row LOG6a)." + R_READERS)
    limits = [x for x in lines if x.startswith("  - Stated limits: `calibrate --outcomes FILE` appends plain lines")]
    assert len(limits) == 1 and limits[0].endswith(" (restated at v1.968, row LOG6c)." + R_LIMITS)
    ten = design[design.index("\n## 10. "):design.index("\n## 11. ")]
    workflows = [x for x in ten.split("\n") if x.startswith("  - v1.969 stated limits: ")]
    assert len(workflows) == 1 and workflows[0].count(  # from v1.974 (row LOG6l) a restated sentence follows
        " as 8.2 v1.967's Stated limits says of `evaluate --outcomes`." + R_WORKFLOWS + " From v1.974 ") == 1
    for text in (R_READERS, R_LIMITS, R_WORKFLOWS):
        assert text.isascii() and not any(d in text for d in NO_DASH)


def test_the_changelog_holds_v1_971_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_971_and_the_status_line_leads_with_it until v1.972 (row LOG6e),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_971_and_its_clause_comes_second_in_the_status_line until v1.975 (row LOG6o),
    # whose clause pushed v1.970's off, so v1.971's was the line's last, and
    # test_the_changelog_holds_v1_971_and_its_clause_ends_the_status_line until v1.976 (row PRICE3), whose clause
    # pushed v1.971's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-232] == LINE
    assert changelog[-233].startswith("- v1.970 (2026-12-14): ")
    assert sum(x.startswith("- v1.971 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.971, " not in status and "(row LOG6d)" not in status  # from v1.976
    assert "; v1.966, " not in status and "(row LOG6)" not in status  # v1.971's clause pushed v1.966's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
