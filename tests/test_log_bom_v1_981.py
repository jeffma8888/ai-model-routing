"""DESIGN 8.2 v1.981 (row LOG8, SCOUT iter 910): a UTF-8 byte order mark at a log's start is read past.

To v1.980 the line reader under `load_records`, `load_logs` and `load_audits` parsed line 1 of a file that starts
with the three bytes 0xef 0xbb 0xbf, the UTF-8 byte order mark (U+FEFF), with the mark, so the decoder refused line
1 and `model-routing report --log` refused the whole file, exit 2. RFC 8259 section 8.1 lets a JSON parser ignore
the mark. From v1.981 the reader drops one U+FEFF from the start of line 1 before any check of the line, so a plain
or gzip-compressed file whose text starts with the mark reads as its plain twin, every line keeping its number, and
a mark anywhere else, at the start of a later line or right after the first, is refused or left out naming its line
by v1.951's and v1.952's rules. Committed ahead of the code (v1.981 red commit).

From v1.982 (row LOG8a) v1.982's CHANGELOG line follows v1.981's, its Status clause leading, its item follows
v1.981's in 8.2, and v1.981's Readers gains a last sentence marked restated at v1.982, so the Status test says
v1.981's clause comes second and the spec test reads v1.981's item before v1.982's.

From v1.983 (row JSON2) v1.981's Readers gains a last sentence marked restated at v1.983, row JSON2, so the spec
test counts it apart.

From v1.985 (row REG3) v1.985's Status clause pushes v1.980's off, so the test that read v1.981's clause before
v1.980's says it is the line's last.

From v1.986 (row TASK2) v1.986's Status clause pushes v1.981's off, so the Status test checks that it has left
the line.
"""

import ast
import contextlib
import gzip
import hashlib
import io
import json
import warnings
from pathlib import Path

import pytest

import model_routing
from model_routing import Monitor, load_audits, load_logs, load_outcomes, load_records
from model_routing.cli import main
from test_evaluate_gzip_matrix_v1_971 import TEXT as MATRIX

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MONITOR = ROOT / "model_routing" / "monitor.py"
NO_DASH = ("\u2013", "\u2014")
BOM = b"\xef\xbb\xbf"
TS = "2026-12-15T00:00:00Z"
UNEXPECTED = "invalid JSON: Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)"


def attempt(call_id, **extra):
    out = {"ts": TS, "call_id": call_id, "task": "t", "flavor": "cost_effective", "model": "a/m", "family": "a",
           "attempt": 0, "final": True, "outcome": "ok", "error": None, "latency_ms": 100.0, "input_tokens": 10,
           "output_tokens": 5, "cost_usd": 0.01, "routing_cost_usd": 0.01}
    out.update(extra)
    return out


RECORDS = [attempt("c1"), attempt("c2", model="b/m", family="b"), attempt("c3"), attempt("c4")]
AUDITS = [{"call_id": f"c{n}", "correct": n % 2 == 0} for n in range(1, 5)]
RESULTS = [{"task": "t", "model": "a/m", "item": f"q{i}", "correct": i % 3 != 0} for i in range(9)]


def text(rows):
    return "".join(json.dumps(row) + "\n" for row in rows).encode("ascii")


def write(path, data):
    path.write_bytes(data)
    return path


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


def logs(path):
    return load_logs([path])


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    assert run(["demo", "--out", str(out)])[0] == 0
    return out / "calls.jsonl"


# --- the read -------------------------------------------------------------------------------------------------------

def test_the_demo_log_with_the_mark_before_line_1_reads_as_its_plain_twin(demo, tmp_path):
    marked = write(tmp_path / "bom.jsonl", BOM + demo.read_bytes())
    assert marked.read_bytes()[:4] == b"\xef\xbb\xbf{"
    want = quiet(load_records, demo)
    assert len(want) == 456
    assert quiet(load_records, marked) == want and quiet(logs, marked) == want
    for extra in ([], ["--json"]):
        plain = run(["report", "--log", str(demo)] + extra)
        assert plain[0] == 0 and plain[1] and plain[2] == ""
        assert run(["report", "--log", str(marked)] + extra) == plain  # v1.980: exit 2, `<path>:1: invalid JSON`


def test_a_gzip_file_whose_text_starts_with_the_mark_reads_as_its_plain_twin(demo, tmp_path):
    gz = packed(tmp_path / "bom.jsonl.gz", BOM + demo.read_bytes())
    want = quiet(load_records, demo)
    assert quiet(load_records, gz) == want and quiet(logs, gz) == want
    for extra in ([], ["--json"]):
        assert run(["report", "--log", str(gz)] + extra) == run(["report", "--log", str(demo)] + extra)


def test_a_rotation_of_marked_files_reads_as_the_unrotated_log(demo, tmp_path):
    lines = demo.read_bytes().splitlines(keepends=True)
    gz = packed(tmp_path / "calls.jsonl.2.gz", BOM + b"".join(lines[:200]))
    a = write(tmp_path / "calls.jsonl.1", BOM + b"".join(lines[200:400]))
    b = write(tmp_path / "calls.jsonl", BOM + b"".join(lines[400:]))
    assert quiet(lambda p: load_logs([p, a, b]), gz) == quiet(load_records, demo)
    args = ["report", "--log", str(gz), "--log", str(a), "--log", str(b)]
    assert run(args) == run(["report", "--log", str(demo)])


def test_an_audits_file_with_the_mark_reads_as_its_plain_twin(tmp_path):
    plain = write(tmp_path / "audits.jsonl", text(AUDITS))
    marked = write(tmp_path / "bom-audits.jsonl", BOM + text(AUDITS))
    assert load_audits(marked) == load_audits(plain) == {"c1": False, "c2": True, "c3": False, "c4": True}
    log = write(tmp_path / "calls.jsonl", text(RECORDS))
    want = run(["report", "--log", str(log), "--audits", str(plain)])
    assert want[0] == 0 and want[2] == ""
    assert run(["report", "--log", str(log), "--audits", str(marked)]) == want


def test_calibrate_reads_a_marked_results_file_as_its_plain_twin_the_hash_aside(tmp_path):
    plain = write(tmp_path / "results.jsonl", text(RESULTS))
    marked = write(tmp_path / "bom-results.jsonl", BOM + text(RESULTS))
    got = {}
    for name, results in (("one", plain), ("two", marked)):
        folder = tmp_path / name
        folder.mkdir()
        got[name] = run(["calibrate", "--results", str(results), "--stats", str(folder / "stats.json"),
                         "--outcomes", str(folder / "outcomes.jsonl")])
        assert got[name][0] == 0 and got[name][2] == ""
    one, two = tmp_path / "one", tmp_path / "two"
    sha = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (plain, marked)}
    assert sha[plain] != sha[marked]  # the bytes as stored, the mark included (8.2 v1.967)
    # from v1.990 (row CAL1) each stats file records its own results file's sha256 (4.3 v1.990), the hash aside too
    stats_one, stats_two = (one / "stats.json").read_bytes(), (two / "stats.json").read_bytes()
    assert stats_one == stats_two.replace(sha[marked].encode(), sha[plain].encode()) and stats_one != stats_two
    assert json.loads(stats_one)["results_sha256"] == [sha[plain]]
    assert json.loads(stats_two)["results_sha256"] == [sha[marked]]
    by_plain, by_marked = load_records(one / "outcomes.jsonl"), load_records(two / "outcomes.jsonl")
    assert {r["dataset_sha256"] for r in by_plain} == {sha[plain]} and {r["dataset_sha256"] for r in by_marked} == {
        sha[marked]}
    assert [dict(r, dataset_sha256=None) for r in by_plain] == [dict(r, dataset_sha256=None) for r in by_marked]
    assert got["two"][1] == got["one"][1].replace(str(one), str(two)).replace(sha[plain], sha[marked])


def test_load_outcomes_reads_a_marked_matrix_as_its_plain_twin(tmp_path):
    plain = write(tmp_path / "matrix.jsonl", MATRIX)
    marked = write(tmp_path / "bom-matrix.jsonl", BOM + MATRIX)
    assert load_outcomes(marked) == load_outcomes(plain) and len(load_outcomes(plain)) == 80


# --- line 1 after the mark ------------------------------------------------------------------------------------------

def test_every_line_keeps_its_number_after_the_mark(tmp_path):
    data = BOM + text(RECORDS[:2]) + b'{"call_id": ]\n' + text(RECORDS[2:])
    path = write(tmp_path / "calls.jsonl", data)
    want = f"{path}:3: invalid JSON: Expecting value: line 1 column 13 (char 12)"
    assert raised(load_records, path) == raised(logs, path) == want
    assert run(["report", "--log", str(path)]) == (2, "", f"error: {want}\n")


def test_a_bad_byte_in_line_1_is_counted_from_the_byte_after_the_mark(tmp_path):
    path = write(tmp_path / "calls.jsonl", BOM + b'{"call_id": "c\xff"}\n')
    want = f"{path}:1: not UTF-8: byte 0xff at offset 14 of the line"  # 17 counted from the mark's first byte
    assert raised(load_records, path) == raised(logs, path) == raised(load_audits, path) == want
    assert run(["report", "--log", str(path)]) == (2, "", f"error: {want}\n")


def test_a_line_1_that_is_no_json_is_named_with_the_column_after_the_mark(tmp_path):
    path = write(tmp_path / "calls.jsonl", BOM + b'{"call_id" "c1"}\n' + text(RECORDS[1:]))
    want = f"{path}:1: invalid JSON: Expecting ':' delimiter: line 1 column 12 (char 11)"
    assert raised(load_records, path) == raised(logs, path) == want
    array = write(tmp_path / "array.jsonl", BOM + b"[1, 2]\n")
    assert raised(load_records, array) == f"{array}:1: expected a JSON object, got list"


@pytest.mark.parametrize("data", [BOM, BOM + b"\n", BOM + b"\r\n\n  \n"], ids=["alone", "blank", "blanks"])
def test_the_mark_alone_or_with_blank_lines_reads_as_no_records(tmp_path, data):
    path = write(tmp_path / "calls.jsonl", data)
    assert quiet(load_records, path) == quiet(logs, path) == [] and quiet(load_audits, path) == {}


def test_the_mark_then_records_after_a_blank_line_1(tmp_path):
    path = write(tmp_path / "calls.jsonl", BOM + b"\n" + text(RECORDS))
    assert quiet(load_records, path) == RECORDS


def test_a_marked_single_line_cut_short_is_left_out_by_load_logs(tmp_path):
    path = write(tmp_path / "calls.jsonl", BOM + b'{"call_id": "c1", "ta')
    got, messages = warned(logs, path)
    assert got == [] and messages == [
        f"{path}:1: left out a last line with no line end that is no JSON, read as a write in progress: "
        "Unterminated string starting at: line 1 column 19 (char 18)"]
    assert raised(load_records, path).startswith(f"{path}:1: invalid JSON: Unterminated string starting at: ")


def test_a_marked_file_whose_line_1_ends_with_the_monitor_mark(tmp_path):
    path = write(tmp_path / "calls.jsonl", BOM + b'{"call_id": "c0", "ta\x18\n' + text(RECORDS))
    got, messages = warned(logs, path)
    assert got == RECORDS and messages == [
        f"{path}:1: left out a cut line a later write ended with the mark, read as a write a crash cut: "
        "Unterminated string starting at: line 1 column 19 (char 18)"]


# --- the mark anywhere else -----------------------------------------------------------------------------------------

def test_the_mark_at_the_start_of_line_2_is_refused_naming_line_2(tmp_path):
    path = write(tmp_path / "calls.jsonl", text(RECORDS[:1]) + BOM + text(RECORDS[1:]))
    want = f"{path}:2: {UNEXPECTED}"
    assert raised(load_records, path) == raised(logs, path) == want
    assert run(["report", "--log", str(path)]) == (2, "", f"error: {want}\n")
    audits = write(tmp_path / "audits.jsonl", text(AUDITS[:1]) + BOM + text(AUDITS[1:]))
    assert raised(load_audits, audits) == f"{audits}:2: {UNEXPECTED}"


def test_two_marked_files_joined_by_cat_are_refused_at_the_second_s_first_line_and_read_as_two(tmp_path):
    a, b = BOM + text(RECORDS[:2]), BOM + text(RECORDS[2:])
    joined = write(tmp_path / "joined.jsonl", a + b)
    want = f"{joined}:3: {UNEXPECTED}"
    assert raised(load_records, joined) == raised(logs, joined) == want
    assert run(["report", "--log", str(joined)]) == (2, "", f"error: {want}\n")
    one, two = write(tmp_path / "a.jsonl", a), write(tmp_path / "b.jsonl", b)
    assert quiet(lambda p: load_logs([p, two]), one) == RECORDS  # the stated limit's way round it
    gz = tmp_path / "joined.jsonl.gz"
    gz.write_bytes(gzip.compress(a, mtime=0) + gzip.compress(b, mtime=0))
    assert raised(load_records, gz) == f"{gz}:3: {UNEXPECTED}"


def test_a_last_line_with_no_line_end_that_starts_with_the_mark_is_left_out_by_load_logs(tmp_path):
    path = write(tmp_path / "calls.jsonl", text(RECORDS[:2]) + BOM + json.dumps(RECORDS[2]).encode("ascii"))
    got, messages = warned(logs, path)
    assert got == RECORDS[:2] and messages == [
        f"{path}:3: left out a last line with no line end that is no JSON, read as a write in progress: "
        "Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)"]
    assert raised(load_records, path) == f"{path}:3: {UNEXPECTED}"


def test_a_second_mark_right_after_the_first_is_refused_at_line_1(tmp_path):
    path = write(tmp_path / "calls.jsonl", BOM + BOM + text(RECORDS))
    assert raised(load_records, path) == raised(logs, path) == f"{path}:1: {UNEXPECTED}"


@pytest.mark.parametrize("data, byte", [(b"\xef\xbb", "0xef"), (b"\xef", "0xef"), (b"\xef\xbb{}\n", "0xef")],
                         ids=["two-bytes", "one-byte", "cut-then-json"])
def test_a_file_cut_inside_the_mark_is_refused_as_no_utf8(tmp_path, data, byte):
    path = write(tmp_path / "calls.jsonl", data)
    want = f"{path}:1: not UTF-8: byte {byte} at offset 0 of the line"
    assert raised(load_records, path) == raised(logs, path) == want  # utf-8-sig would read it as no records


@pytest.mark.parametrize("data, want", [
    (b"\xff\xfe" + '{"call_id": "c1"}\n'.encode("utf-16-le"), "byte 0xff at offset 0"),
    (b"\xfe\xff" + '{"call_id": "c1"}\n'.encode("utf-16-be"), "byte 0xfe at offset 0"),
], ids=["utf-16-le", "utf-16-be"])
def test_a_utf16_mark_is_still_refused_as_no_utf8(tmp_path, data, want):
    path = write(tmp_path / "calls.jsonl", data)
    assert raised(load_records, path) == f"{path}:1: not UTF-8: {want} of the line"


# --- the writer -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("keep", [True, False])
def test_a_monitor_appends_to_a_marked_file_and_its_records_read_back(tmp_path, keep):
    path = write(tmp_path / "calls.jsonl", BOM + text(RECORDS[:2]))
    monitor = Monitor(path, keep_records=keep)
    for rec in RECORDS[2:]:
        monitor.record(rec)
    assert monitor.write_errors == 0
    assert path.read_bytes() == BOM + text(RECORDS)
    assert quiet(load_records, path) == quiet(logs, path) == RECORDS


def test_a_monitor_on_a_file_of_the_mark_alone_writes_the_cut_mark_first(tmp_path):
    path = write(tmp_path / "calls.jsonl", BOM)
    monitor = Monitor(path)
    monitor.record(RECORDS[0])
    assert monitor.write_errors == 0
    assert path.read_bytes() == BOM + b"\x18\n" + text(RECORDS[:1])  # v1.954: its last byte, 0xbf, is no line end
    assert quiet(logs, path) == RECORDS[:1]
    assert raised(load_records, path) == f"{path}:1: invalid JSON: Expecting value: line 1 column 1 (char 0)"


def test_a_monitor_writes_no_mark(tmp_path):
    path = tmp_path / "calls.jsonl"
    monitor = Monitor(path)
    for rec in RECORDS:
        monitor.record(rec)
    assert path.read_bytes() == text(RECORDS)


# --- the code -------------------------------------------------------------------------------------------------------

def monitor_functions():
    tree = ast.parse(MONITOR.read_text(encoding="utf-8"))
    return tree, {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}


def test_numbered_lines_drops_the_mark_from_line_1_before_the_utf8_check():
    tree, found = monitor_functions()
    consts = [node for node in tree.body if isinstance(node, ast.Assign)
              and [getattr(t, "id", None) for t in node.targets] == ["_BOM"]]
    assert len(consts) == 1 and ast.literal_eval(consts[0].value) == "\ufeff"
    body = ast.unparse(found["_numbered_lines"])
    drop = "if number == 1 and line.startswith(_BOM):\n            line = line[len(_BOM):]"
    assert body.count(drop) == 1
    assert body.index("number += 1") < body.index(drop) < body.index("if not line.isascii():")
    assert ast.unparse(found["_numbered_objects"]).count('encoding="utf-8"') + ast.unparse(
        found["_numbered_objects"]).count("encoding='utf-8'") == 1
    codecs = [k.value.value for node in ast.walk(tree) if isinstance(node, ast.Call) for k in node.keywords
              if k.arg == "encoding" and isinstance(k.value, ast.Constant)]
    assert "utf-8-sig" not in codecs and "utf_8_sig" not in codecs  # its decoder drops a cut mark with no error
    for name in ("load_records", "load_logs", "load_audits", "_numbered_objects"):
        doc = ast.get_docstring(found[name])
        assert doc.count("v1.981") == 1 and "byte order mark" in doc, name
    assert model_routing.load_records is not None and len(model_routing.__all__) == 93


# --- the spec lines -------------------------------------------------------------------------------------------------

def section(number, after):
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index(f"\n### {number} ")
    return design[start:design.index(f"\n### {after} ", start)]


R983 = " From v1.983 the seven read past the mark too, by 4.8 v1.983 (restated at v1.983, row JSON2)."  # from v1.983 (row JSON2)


def test_design_8_2_holds_v1_981_before_v1_982():
    # named test_design_8_2_ends_with_v1_981 until v1.982 (row LOG8a), whose item follows it
    lines = section("8.2", "8.3").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.981 a byte order mark at a log's start (row LOG8, SCOUT iter 910; 8.2 v1.951, "
                            "v1.960 and v1.966): ")]
    assert len(head) == 1
    n = next(i for i, x in enumerate(lines[head[0] + 1:]) if not x.startswith("  - "))  # from v1.982
    subs = [x[4:].split(":", 1)[0] for x in lines[head[0] + 1:head[0] + 1 + n]]
    assert subs == ["Read", "Readers", "Only the start", "Write", "Hash", "Unchanged", "Stated limits", "Code",
                    "Tests (tests/test_log_bom_v1_981.py)"]
    assert lines[head[0] + 1 + len(subs)].startswith("- v1.982 docs and tests (row LOG8a, ")  # from v1.982
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_log_memory_v1_980.py): ")
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    assert body.count(R983) == 1  # from v1.983 (row JSON2), v1.983's sentence on the Readers line, counted apart
    body = body.replace(R983, "")
    for word in ("the three bytes 0xef 0xbb 0xbf (U+FEFF)",
                 "`error: <path>:1: invalid JSON: Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 "
                 "(char 0)` and read none of its 456 records",
                 "RFC 8259 section 8.1 (https://www.rfc-editor.org/rfc/rfc8259#section-8.1)",
                 "`implementations that parse JSON texts MAY ignore the presence of a byte order mark rather than "
                 "treating it as an error`",
                 "drops one U+FEFF from the start of a file's text, the start of its line 1, before any check of "
                 "that line", "counted from the first byte after the mark", "Every line keeps its number.",
                 "a gzip file whose text starts with the mark reads as its plain twin too",
                 "reads as no records, as an empty file does",
                 "`load_records`, `load_logs`, `load_audits` and 12.1's `load_outcomes` read past the mark",
                 "none is left out", "row JSON2", "is refused naming that line",
                 "a second mark right after the first is refused so at line 1",
                 "a `Monitor` writes no mark", "0xef 0xbb, which are no gzip start",
                 "`record` writes v1.954's mark and a line end first, as on any cut file",
                 "the mark included, so a results file with the mark and its plain twin give two hashes",
                 "`<path>:1: not UTF-8: byte 0xef at offset 0 of the line`", "keeps its bytes", "(93 names)",
                 "give them to `load_logs` or `report` as two files", "(row LOG9)",
                 "drops `_BOM`, U+FEFF, from the start of line 1 before v1.960's check",
                 "not `utf-8-sig`, whose decoder also drops the mark but", "(Python 3.10 to 3.14)"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head[0]:head[0] + 1 + len(subs)])


def test_the_rfc_clause_the_spec_quotes_is_the_one_the_reader_follows():
    # RFC 8259 section 8.1, https://www.rfc-editor.org/rfc/rfc8259#section-8.1 (its text read at SCOUT iter 910)
    assert json.loads(json.dumps(RECORDS[0])) == RECORDS[0]
    with pytest.raises(json.JSONDecodeError) as exc:
        json.loads("\ufeff" + json.dumps(RECORDS[0]))  # the decoder alone treats it as an error
    assert str(exc.value) == UNEXPECTED[len("invalid JSON: "):]


LINE = (
    "- v1.981 (2026-12-15): spec, code and tests (8.2, row LOG8, SCOUT iter 910). The line reader under "
    "`load_records`, `load_logs` and `load_audits`, and so every CLI read of a JSONL file, reads past a UTF-8 byte "
    "order mark at the start of a file's text, plain or gzip-compressed, as RFC 8259 section 8.1 allows, where "
    "v1.980 refused the whole file at line 1; a mark at a later line's start is still refused naming its line. "
    "A file that starts with no mark reads as at v1.980, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.981, spec, code and tests: the line reader under `load_records`, `load_logs` and `load_audits`, and so "
    "every CLI read of a JSONL file, reads past a UTF-8 byte order mark at the start of a file's text, plain or "
    "gzip-compressed, as RFC 8259 section 8.1 lets a parser do, where v1.980 refused the whole file at line 1; "
    "a mark at the start of a later line is still refused naming its line (row LOG8)")


def test_the_changelog_holds_v1_981_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_981_and_the_status_line_leads_with_it until v1.982 (row LOG8a),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_981_and_its_clause_comes_second_in_the_status_line until v1.985 (row REG3),
    # whose clause pushed v1.980's off, so v1.981's was the line's last, and
    # test_the_changelog_holds_v1_981_and_its_clause_ends_the_status_line until v1.986 (row TASK2), whose clause
    # pushed v1.981's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-224] == LINE
    assert changelog[-225].startswith("- v1.980 (2026-12-15): ")
    assert sum(x.startswith("- v1.981 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.981, " not in status and "(row LOG8)" not in status and CLAUSE not in status  # from v1.986
    assert "; v1.976, " not in status and "(row PRICE3)" not in status  # v1.981's clause pushed v1.976's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
