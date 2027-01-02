"""DESIGN 8.2 v1.982 (row LOG8a, review iter-926 should-fix 1 and nits 1 to 3): v1.981's readers, named and run.

At v1.981 8.2 v1.981's Readers called its list of JSONL reads the one v1.967's Readers names, but v1.967 holds no
Readers sub-bullet: the list is v1.966's Readers, restated at v1.967 and v1.971, and it names no log `demo` has
written. And no test ran `promote --task --outcomes`, `promote --workflow --results`, `consensus-labels --grades`
or `evaluate --outcomes` on a file that starts with the mark, put the mark at line 2 after a blank line 1, or read a
UTF-32 mark. From v1.982 the Readers sub-bullet gains a last sentence, marked restated at v1.982, row LOG8a, its
other words keeping their v1.981 bytes (checked by sha256 with the sentence taken back), and these tests run each
of those cases. No file of model_routing/ changes; tests and docs only, so no red commit.

From v1.983 (row JSON2) v1.983's CHANGELOG line follows v1.982's, its Status clause leading, and v1.981's Readers
gains a second last sentence, marked restated at v1.983, so the Status test says v1.982's clause comes second
and the Readers test counts that sentence apart.

From v1.986 (row TASK2) v1.986's Status clause pushes v1.981's off, so the test that read v1.982's clause before
v1.981's says it is the line's last.

From v1.987 (row REC14) v1.987's Status clause pushes v1.982's off, so the Status test checks that it has left
the line.

From v1.1056 (row JSON3) v1.1056's bullet follows v1.982's in 8.2, so the spec test reads v1.982's bullet before
v1.1056's.
"""

import ast
import contextlib
import hashlib
import io
import json
import warnings
from pathlib import Path

import pytest

from model_routing import load_audits, load_logs, load_records, run_demo
from model_routing.cli import main
from test_consensus_labels_cli import A, B, PASS_TABLE, faithfulness
from test_demo_workflow import without_checks
from test_evaluate_gzip_matrix_v1_971 import TEXT as MATRIX
from test_promote_cli import STRONG, TODAY, setup, win_rows

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CLI = ROOT / "model_routing" / "cli.py"
NO_DASH = ("\u2013", "\u2014")
BOM = b"\xef\xbb\xbf"
TS = "2026-12-15T00:00:00Z"
UNEXPECTED = "invalid JSON: Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)"
MARK = "(restated at v1.982, row LOG8a)"
READERS_START = ("  - Readers: one reader serves them all, so `load_records`, `load_logs`, `load_audits` and 12.1's "
                 "`load_outcomes` read past the mark, ")
ADDED = (" v1.967 holds no Readers sub-bullet of its own: the list is v1.966's Readers as restated at v1.967 and "
         "v1.971, and the log `demo` has just written, which that list does not name, is the one `demo --budgets` "
         "reads back by `load_records` for its budgets table " + MARK + ".")
READERS_V1_981_SHA256 = "3ffecc7dd37c05fa35c5f40a07f018234dd334f5c7de88af34ca2c5b0608f2c6"  # read at 5664e1c
R983 = " From v1.983 the seven read past the mark too, by 4.8 v1.983 (restated at v1.983, row JSON2)."  # from v1.983 (row JSON2)


def run(args, **kwargs):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args, **kwargs)
    return code, out.getvalue(), err.getvalue()


def jsonl(rows):
    return "".join(json.dumps(row) + "\n" for row in rows).encode("ascii")


def write(path, data):
    path.write_bytes(data)
    return path


def raised(read, arg):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with pytest.raises(ValueError) as exc:
            read(arg)
    assert [str(w.message) for w in caught] == []
    return str(exc.value)


def logs(path):
    return load_logs([path])


def attempt(call_id, **extra):
    out = {"ts": TS, "call_id": call_id, "task": "t", "flavor": "cost_effective", "model": "a/m", "family": "a",
           "attempt": 0, "final": True, "outcome": "ok", "error": None, "latency_ms": 100.0, "input_tokens": 10,
           "output_tokens": 5, "cost_usd": 0.01, "routing_cost_usd": 0.01}
    out.update(extra)
    return out


RECORDS = [attempt("c1"), attempt("c2", model="b/m", family="b"), attempt("c3")]


# --- the four commands on a marked file and its plain twin (nit 1) --------------------------------------------------

def promote_task(tmp_path):
    argv = ["promote", "--task", "t", "--challenger", STRONG, "--margin", "0.02", "--json"] + setup(tmp_path, win_rows())
    return argv, argv.index("--outcomes") + 1, {"today": TODAY}, None


def promote_workflow(tmp_path):
    folder = tmp_path / "demo"
    run_demo(folder)
    without_checks(folder)
    rows = load_records(folder / "workflow-runs.jsonl")
    rows = [dict(row, item=f"q{i % 60:02d}") for i, row in enumerate(rows)]
    (folder / "runs-items.jsonl").write_bytes(jsonl(rows))
    assert run(["calibrate", "--results", str(folder / "runs-items.jsonl"), "--stats", str(folder / "ws.json"),
                "--workflows", str(folder / "workflows.json")])[0] == 0
    mid, nano = "demo/atlas-mid", "demo/birch-nano"
    argv = ["promote", "--workflow", "demo_review", "--workflows", str(folder / "workflows.json"),
            "--results", str(folder / "runs-items.jsonl"), "--tasks", str(folder / "workflow-tasks.json"),
            "--stats", str(folder / "ws.json"), "--current", f"demo_extract={mid},demo_verify={mid}",
            "--challenger", f"demo_extract={nano},demo_verify={mid}", "--margin", "0.10"]
    return argv, argv.index("--results") + 1, {}, None


def consensus_labels(tmp_path):
    grades = write(tmp_path / "grades.jsonl", jsonl(faithfulness()))
    out = tmp_path / "labels.jsonl"
    argv = ["consensus-labels", "--judges", f"{A},{B}", "--reruns", "2", "--out", str(out), "--grades", str(grades)]
    return argv, argv.index("--grades") + 1, {}, out


def evaluate(tmp_path):
    matrix = write(tmp_path / "matrix.jsonl", MATRIX)
    argv = ["evaluate", "--outcomes", str(matrix), "--json"]
    return argv, argv.index("--outcomes") + 1, {}, None


@pytest.mark.parametrize("case", [promote_task, promote_workflow, consensus_labels, evaluate],
                         ids=["promote-task-outcomes", "promote-workflow-results", "consensus-labels-grades",
                              "evaluate-outcomes"])
def test_each_command_reads_a_marked_file_as_its_plain_twin(tmp_path, case):
    argv, at, kwargs, written = case(tmp_path)
    plain = Path(argv[at])
    assert plain.suffix == ".jsonl" and plain.read_bytes()[:1] == b"{"  # the JSONL file the case names
    marked = write(plain.with_name("bom-" + plain.name), BOM + plain.read_bytes())
    by_plain = run(argv, **kwargs)
    assert by_plain[0] == 0 and by_plain[1] and by_plain[2] == ""
    first = None if written is None else written.read_bytes()
    if written is not None:
        written.unlink()
    by_marked = run(argv[:at] + [str(marked)] + argv[at + 1:], **kwargs)
    assert by_marked == by_plain  # v1.980: exit 2, `error: <path>:1: invalid JSON: Unexpected UTF-8 BOM ...`
    if written is not None:
        assert written.read_bytes() == first and by_plain[1].startswith(PASS_TABLE)


def test_promote_task_prints_the_hash_its_outcomes_carry_not_the_outcomes_file_s(tmp_path):
    argv, at, kwargs, _ = promote_task(tmp_path)
    results = tmp_path / "results0.jsonl"
    got = json.loads(run(argv, **kwargs)[1])
    assert got["dataset_sha256"] == hashlib.sha256(results.read_bytes()).hexdigest()
    assert got["dataset_sha256"] != hashlib.sha256(Path(argv[at]).read_bytes()).hexdigest()


def cli_calls():
    tree = ast.parse(CLI.read_text(encoding="utf-8"))
    found = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            found[node.name] = [ast.unparse(c) for c in ast.walk(node) if isinstance(c, ast.Call)
                                and getattr(c.func, "id", None) in ("load_audits", "load_records")]
    return found


def test_the_reads_held_by_their_call_sites_are_the_shared_reader_s():
    calls = cli_calls()
    assert calls["_cmd_demo"] == ["load_records(Path(args.out) / 'calls.jsonl')"]
    for name in ("_window_stats", "_cmd_pairs", "_cmd_drift"):  # select --window, pairs and drift --audits
        assert calls[name] == ["load_audits(args.audits)"], name
    source = CLI.read_text(encoding="utf-8")
    assert source.count("_window_stats(args, *bounds)") == 1 and "def _cmd_select(" in source


def test_demo_budgets_reads_the_log_it_has_just_written(tmp_path):
    budgets = write(tmp_path / "budgets.json", json.dumps(
        {"budgets": [{"name": "all", "limit_usd": 100.0, "mode": "warn"}]}).encode("ascii"))
    code, out, err = run(["demo", "--out", str(tmp_path / "out"), "--budgets", str(budgets)])
    assert (code, err) == (0, "") and "\nbudgets:\n" in out
    assert (tmp_path / "out" / "calls.jsonl").read_bytes()[:1] == b"{"  # a Monitor writes no mark (v1.981)


# --- a blank line 1 and then the mark (nit 2) -----------------------------------------------------------------------

@pytest.mark.parametrize("blank, line", [(b"\n", 2), (b"\n\r\n  \n", 4)], ids=["one-blank-line", "three-blank-lines"])
def test_the_mark_after_blank_lines_is_refused_naming_its_line(tmp_path, blank, line):
    path = write(tmp_path / "calls.jsonl", blank + BOM + jsonl(RECORDS))
    want = f"{path}:{line}: {UNEXPECTED}"
    assert raised(load_records, path) == raised(logs, path) == raised(load_audits, path) == want
    assert run(["report", "--log", str(path)]) == (2, "", f"error: {want}\n")
    plain = write(tmp_path / "plain.jsonl", blank + jsonl(RECORDS))
    assert load_records(plain) == RECORDS  # the blank lines alone are read past


# --- the two UTF-32 marks (nit 3) -----------------------------------------------------------------------------------

@pytest.mark.parametrize("data, want", [
    (b"\xff\xfe\x00\x00" + '{"call_id": "c1"}\n'.encode("utf-32-le"), "byte 0xff at offset 0"),
    (b"\x00\x00\xfe\xff" + '{"call_id": "c1"}\n'.encode("utf-32-be"), "byte 0xfe at offset 2"),
], ids=["utf-32-le", "utf-32-be"])
def test_a_utf32_mark_is_refused_as_no_utf8(tmp_path, data, want):
    path = write(tmp_path / "calls.jsonl", data)
    message = f"{path}:1: not UTF-8: {want} of the line"
    assert raised(load_records, path) == raised(logs, path) == raised(load_audits, path) == message


def test_the_big_endian_mark_s_zero_bytes_are_utf8_text():
    assert b"\x00\x00".decode("utf-8") == "\x00\x00" and b"\x00\x00\xfe".decode("utf-8", "surrogateescape")[2] == (
        "\udcfe")


# --- the restated sentence (should-fix 1) ---------------------------------------------------------------------------

def design_lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def test_v1_981_s_readers_ends_with_the_sentence_and_keeps_its_v1_981_bytes():
    found = [x for x in design_lines() if x.startswith(READERS_START)]
    assert len(found) == 1 and found[0].endswith(ADDED + R983)  # from v1.983 (row JSON2), its sentence follows
    found = [found[0][:-len(R983)]]  # counted apart
    assert len(found) == 1 and found[0].endswith(ADDED) and found[0].count(MARK) == 1
    before = found[0][:-len(ADDED)]
    assert hashlib.sha256(before.encode("utf-8")).hexdigest() == READERS_V1_981_SHA256
    assert "every read of a JSONL file that v1.967's Readers names" in before  # the words the sentence corrects
    assert ADDED.isascii() and not any(d in ADDED for d in NO_DASH) and len(found[0].encode("utf-8")) <= 6000


def test_the_lists_the_sentence_names_are_where_it_says():
    lines = design_lines()
    v1_966 = [x for x in lines if x.startswith("  - Readers: `load_records`, `load_logs` and `load_audits` all read it,")]
    assert len(v1_966) == 1
    assert "(restated at v1.967, row LOG6a)" in v1_966[0] and "(restated at v1.971, row LOG6d)" in v1_966[0]
    head = [i for i, x in enumerate(lines) if x.startswith("- v1.967 docs and tests (row LOG6a, ")]
    assert len(head) == 1
    n = next(i for i, x in enumerate(lines[head[0] + 1:]) if not x.startswith("  - "))
    subs = [x[4:].split(":", 1)[0] for x in lines[head[0] + 1:head[0] + 1 + n]]
    assert "Readers" not in subs and subs[0] == "Restated in place"
    assert "demo" not in v1_966[0] and "budget" not in v1_966[0]
    marked = [i for i, x in enumerate(lines) if MARK in x]
    assert len(marked) == 1 and DESIGN.read_text(encoding="utf-8").count(MARK) == 1


# --- the spec lines -------------------------------------------------------------------------------------------------

def section(number, after):
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index(f"\n### {number} ")
    return design[start:design.index(f"\n### {after} ", start)]


def test_design_8_2_holds_v1_982_before_v1_1056():
    # named test_design_8_2_ends_with_v1_982 until v1.1056 (row JSON3), whose bullet follows it
    lines = section("8.2", "8.3").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.982 docs and tests (row LOG8a, review iter-926 should-fix 1 and nits 1 to 3; 8.2 "
                            "v1.966, v1.967, v1.971 and v1.981): ")]
    assert len(head) == 1
    n = next(i for i, x in enumerate(lines[head[0] + 1:]) if not x.startswith("  - "))  # from v1.1056
    subs = [x[4:].split(":", 1)[0] for x in lines[head[0] + 1:head[0] + 1 + n]]
    assert subs == ["Restated in place", "Commands", "Blank line 1", "UTF-32 marks", "Code",
                    "Tests (tests/test_log_bom_readers_v1_982.py)"]
    assert lines[head[0] + 1 + len(subs)].startswith("- v1.1056 a line nested deeper than the decoder reads ")  # from v1.1056
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_log_bom_v1_981.py): ")
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("but v1.967 holds no Readers sub-bullet", "restated at v1.967 and v1.971",
                 "it names no log `demo` has written", "marked restated at v1.982, row LOG8a",
                 "Its other words keep their bytes.", "`promote --task --outcomes`, `promote --workflow --results`, "
                 "`consensus-labels --grades` and `evaluate --outcomes`, each run on a file with the mark before line 1",
                 "the `dataset_sha256` its outcomes carry", "save the `--audits` of `select`, `pairs` and `drift`",
                 "the first line that holds a record", "`<path>:2: " + UNEXPECTED + "`",
                 "the mark is refused so at line 4", "0xff 0xfe 0x00 0x00", "0x00 0x00 0xfe 0xff",
                 "`<path>:1: not UTF-8: byte 0xff at offset 0 of the line`",
                 "`<path>:1: not UTF-8: byte 0xfe at offset 2 of the line`", "two U+0000 characters",
                 "  - Code: none.", "keeps its 93 names"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body and MARK not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head[0]:head[0] + 1 + len(subs)])


LINE = (
    "- v1.982 (2026-12-15): docs and tests (8.2, row LOG8a, review iter-926 should-fix 1 and nits 1 to 3). 8.2 "
    "v1.981's Readers names its list where it stands, v1.966's Readers as restated at v1.967 and v1.971, and the "
    "demo's read of its log; `promote --task --outcomes`, `promote --workflow --results`, `consensus-labels "
    "--grades` and `evaluate --outcomes` are run on a marked file, and a blank line 1 before the mark and the "
    "UTF-32 marks are tested. No package file changes, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.982, docs and tests: 8.2 v1.981's Readers names its list where it stands, v1.966's Readers as restated at "
    "v1.967 and v1.971, and the demo's read of its log, and four more commands, a blank line 1 before the mark and "
    "the UTF-32 marks are tested (row LOG8a)")


def test_the_changelog_holds_v1_982_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_982_and_the_status_line_leads_with_it until v1.983 (row JSON2),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_982_and_its_clause_comes_second_in_the_status_line until v1.986 (row TASK2),
    # whose clause pushed v1.981's off, so v1.982's was the line's last, and
    # test_the_changelog_holds_v1_982_and_its_clause_ends_the_status_line until v1.987 (row REC14), whose clause
    # pushed v1.982's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-221] == LINE
    assert changelog[-222].startswith("- v1.981 (2026-12-15): ")
    assert sum(x.startswith("- v1.982 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = design_lines()[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert "; v1.982, " not in status and "(row LOG8a)" not in status and CLAUSE not in status  # from v1.987
    assert "; v1.977, " not in status and "(row LOG6q)" not in status  # v1.982's clause pushed v1.977's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
