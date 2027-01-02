"""DESIGN 4.8 and 8.2 v1.1056 (row JSON3, SCOUT iter 920 and iter 1030): a JSON text nested deeper than Python's
decoder reads is refused naming its file, and its line in a JSON lines file, exit 2, not a `RecursionError`
traceback, exit 1.

To v1.1055 `_json_value`, under the seven readers of a whole JSON file, and the line reader under `load_records`,
`load_logs`, `load_audits` and `load_outcomes` let the decoder's `RecursionError` out, a type no `except ValueError`
catches and the CLI's `main` does not catch. From v1.1056 a file read whole is refused as `<path>: not JSON: nested too
deep` and a line as `<path>:<n>: invalid JSON: nested too deep`, or left out as a cut or marked line. The depth at
which the decoder gives up differs by Python version, by the build and by the stack in use, so no test pins it: each
test nests 1,000,000 deep, which tests/test_json_nested_depth_v1_1057.py checks the running decoder refuses (100,000
to v1.1057, row CI43, which CI's 3.14.10 reads). Committed ahead of the code (v1.1056 red commit).
"""

import ast
import json
import warnings
from pathlib import Path

import pytest

from model_routing import load_audits, load_logs, load_outcomes, load_records
from model_routing.monitor import _MARK
from test_json_files_not_json_v1_977 import NAMES, READ
from test_log_bom_v1_981 import AUDITS, RECORDS, raised, run, text
from test_evaluate_gzip_matrix_v1_971 import TEXT as MATRIX

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
TASKS = ROOT / "model_routing" / "tasks.py"
MONITOR = ROOT / "model_routing" / "monitor.py"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
DEPTH = 1_000_000  # past the decoder's depth on every version CI runs, as tests/test_json_nested_depth_v1_1057.py
# checks; that depth itself is pinned nowhere (100,000 to v1.1057, row CI43, which CI's 3.14.10 reads)
ARRAY = "[" * DEPTH + "]" * DEPTH
OBJECT = '{"a": ' * DEPTH + "1" + "}" * DEPTH
SHAPES = {"array": ARRAY, "object": OBJECT}
TWICE = '{"a": 1, "a": 2}'


def refused(name, path):
    with pytest.raises(ValueError) as caught:
        READ[name](path)
    return caught.value


# --- a file read whole (4.8 v1.1056) ------------------------------------------------------------------------------

@pytest.mark.parametrize("shape", sorted(SHAPES))
@pytest.mark.parametrize("name", NAMES)
def test_each_reader_refuses_a_file_nested_too_deep_naming_it(tmp_path, name, shape):
    path = tmp_path / "deep.json"
    path.write_text(SHAPES[shape], encoding="utf-8")
    got = refused(name, path)
    assert type(got) is ValueError  # not json.JSONDecodeError: the decoder gives no place (4.8 v1.1056 Type)
    assert str(got) == f"{path}: not JSON: nested too deep"
    assert got.__cause__ is None and got.__suppress_context__  # raised from None


def test_the_path_is_named_as_the_caller_gave_it(tmp_path, monkeypatch):
    (tmp_path / "f.json").write_text(ARRAY, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert str(refused("load_tasks", "f.json")) == "f.json: not JSON: nested too deep"
    assert str(refused("Registry.load", Path("f.json"))) == "f.json: not JSON: nested too deep"


@pytest.mark.parametrize("data, want", [
    ("[" + TWICE + ", " + ARRAY + "]", "duplicate name 'a' in one object: line 1 column 11 (char 10)"),
    ("[1 2, " + ARRAY + "]", "not JSON: Expecting ',' delimiter: line 1 column 4 (char 3)"),
    ("[" + ARRAY + ", " + TWICE + "]", "not JSON: nested too deep"),
    ("[" + ARRAY + ", 1 2]", "not JSON: nested too deep"),
], ids=["twice-first", "no-json-first", "deep-then-twice", "deep-then-no-json"])
def test_the_decoder_meets_the_depth_as_it_reads(tmp_path, data, want):
    path = tmp_path / "f.json"
    path.write_text(data, encoding="utf-8")
    got = refused("load_tasks", path)
    assert str(got) == f"{path}: {want}"
    assert type(got) is (ValueError if want.endswith("nested too deep") else json.JSONDecodeError)


@pytest.mark.parametrize("option", ["--tasks", "--registry", "--policy"])
def test_select_prints_one_error_line_and_exits_2(tmp_path, option):
    path = tmp_path / "deep.json"
    path.write_text(ARRAY, encoding="utf-8")
    assert run(["select", "faithfulness_judge", option, str(path)]) == (2, "", f"error: {path}: not JSON: nested too deep\n")


def test_json_value_turns_the_recursion_error_into_its_refusal():
    tree = ast.parse(TASKS.read_text(encoding="utf-8"))
    [fn] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_json_value"]
    [handle] = [n for n in fn.body if isinstance(n, ast.Try)]
    assert [ast.unparse(h.type) for h in handle.handlers] == ["json.JSONDecodeError", "_NameTwice", "RecursionError",
                                                              "ValueError"]  # from v1.1137 (row JSON6), the fourth
    deep = handle.handlers[2]  # the last to v1.1136, the third from v1.1137 (row JSON6)
    assert deep.name is None and [ast.unparse(x) for x in deep.body] == [
        "raise ValueError(f'{path}: not JSON: nested too deep') from None"]


# --- a JSON lines file (8.2 v1.1056) ------------------------------------------------------------------------------

LINES = {"load_records": (load_records, text(RECORDS)), "load_logs": (lambda p: load_logs([p]), text(RECORDS)),
         "load_audits": (load_audits, text(AUDITS)), "load_outcomes": (load_outcomes, MATRIX)}


@pytest.mark.parametrize("shape", sorted(SHAPES))
@pytest.mark.parametrize("before", ["line-1", "after-whole-lines"])
@pytest.mark.parametrize("name", sorted(LINES))
def test_each_line_reader_refuses_a_line_nested_too_deep_naming_it(tmp_path, name, before, shape):
    read, good = LINES[name]
    head = b"" if before == "line-1" else good
    path = tmp_path / "f.jsonl"
    path.write_bytes(head + SHAPES[shape].encode("ascii") + b"\n" + good)
    number = head.count(b"\n") + 1
    assert raised(read, str(path)) == f"{path}:{number}: invalid JSON: nested too deep"  # no warning either


def left_out(path):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        records = load_logs([str(path)])
    return records, [str(w.message) for w in caught]


def test_load_logs_leaves_out_a_last_line_nested_too_deep_with_no_line_end(tmp_path):
    path = tmp_path / "calls.jsonl"
    path.write_bytes(text(RECORDS) + ARRAY.encode("ascii"))
    assert left_out(path) == (RECORDS, [f"{path}:5: left out a last line with no line end that is no JSON, read as a "
                                        "write in progress: nested too deep"])


def test_load_logs_leaves_out_a_line_nested_too_deep_before_the_mark(tmp_path):
    path = tmp_path / "calls.jsonl"
    path.write_bytes(text(RECORDS[:2]) + ARRAY.encode("ascii") + _MARK.encode("ascii") + b"\n" + text(RECORDS[2:]))
    assert left_out(path) == (RECORDS, [f"{path}:3: left out a cut line a later write ended with the mark, read as a "
                                        "write a crash cut: nested too deep"])


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    assert run(["demo", "--out", str(out)])[0] == 0
    return out / "calls.jsonl"


def test_report_refuses_the_demo_log_with_a_line_nested_too_deep(demo, tmp_path):
    data = demo.read_bytes()
    assert data.count(b"\n") == 456 and data.endswith(b"\n")
    log = tmp_path / "calls.jsonl"
    log.write_bytes(data + ARRAY.encode("ascii") + b"\n")
    assert run(["report", "--log", str(log)]) == (2, "", f"error: {log}:457: invalid JSON: nested too deep\n")


def test_report_leaves_out_that_line_with_no_line_end_after_it(demo, tmp_path):
    code, plain, err = run(["report", "--log", str(demo)])
    assert (code, err) == (0, "") and plain
    log = tmp_path / "calls.jsonl"
    log.write_bytes(demo.read_bytes() + ARRAY.encode("ascii"))
    assert run(["report", "--log", str(log)]) == (0, plain, f"warning: {log}:457: left out a last line with no line "
                                                            "end that is no JSON, read as a write in progress: nested "
                                                            "too deep\n")


def test_the_line_reader_parses_each_line_by_line_value():
    tree = ast.parse(MONITOR.read_text(encoding="utf-8"))
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    calls = [ast.unparse(n) for n in ast.walk(funcs["_numbered_lines"]) if isinstance(n, ast.Call)
             and ast.unparse(n.func) in ("json.loads", "_line_value")]
    assert calls == ["_line_value(line)"]
    [handle] = [n for n in funcs["_line_value"].body if isinstance(n, ast.Try)]
    assert [ast.unparse(x) for x in handle.body] == ["value = json.loads(line)"]  # from v1.1060 (row JSON5), its
    # depth check after the try
    assert [ast.unparse(h.type) for h in handle.handlers] == ["RecursionError"]
    assert [ast.unparse(x) for x in handle.handlers[0].body] == ["raise ValueError('nested too deep') from None"]


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

HEAD48 = "- v1.1056 a text nested deeper than the decoder reads (row JSON3, SCOUT iter 920 and iter 1030; 4.8 v1.977 and v1.979, 8.2 v1.1056): to v1.1055 the seven readers of a whole JSON file, `load_tasks`, `load_workflows`, `Registry.load`, `Priors.load`, `Stats.load`, `load_budgets` and the CLI's `--policy` reader, let the decoder's `RecursionError` out of `_json_value` on a text nested deeper than the decoder reads, a type that no `except ValueError` catches and that the CLI's `main` does not catch, so `model-routing select faithfulness_judge --tasks FILE`, FILE 100,000 `[` and then 100,000 `]`, exited 1 with a Python traceback ending `RecursionError: maximum recursion depth exceeded while decoding a JSON array from a unicode string` on Python 3.10.20 and `RecursionError: Stack overflow (used 8144 kB) while decoding a JSON array from a unicode string` on 3.14.4. RFC 8259 section 9 says `An implementation may set limits on the maximum depth of nesting` (https://www.rfc-editor.org/rfc/rfc8259#section-9)."
ITEMS48 = [
    '  - Read: from v1.1056 `_json_value` reads a `RecursionError` of its `json.loads` as a text that is no JSON and raises `<path>: not JSON: nested too deep`, `<path>` as the caller gave it, from None, so each of the seven refuses such a file naming it, a nested array or a nested object alike, on every Python version CI runs.',
    "  - Type: the error is a `ValueError`, not v1.977's `json.JSONDecodeError`, since the decoder's `RecursionError` gives no place in the text: the message states no line, column or char, and the decoder's own words, which differ by version, are not kept. A caller that catches `ValueError` catches it; one that catches `json.JSONDecodeError` alone, as research/per_item_delegation.py does around `Registry.load`, does not, as it did not catch the `RecursionError` to v1.1055.",
    "  - Why no stated depth: the readers turn the decoder's own refusal into theirs rather than check a depth of their own before the parse, so every text a version's decoder reads still reads on that version and no reader makes a second pass over its text; a stated depth would refuse texts some versions read today, or would have to sit under the lowest depth any version's decoder reads, which also falls as the caller's own stack grows. That depth differs by Python version, by the build and by the stack in use at the call: a tasks file whose `tasks` list holds one array 5,000 deep is refused as nested too deep on 3.10 and 3.11 and read on 3.12, 3.13 and 3.14, whose next check refuses it (`each task must be an object`), and from 3.14 the decoder's check is the room left on the thread's stack, not a count, so an array 100,000 deep, refused on the 3.14.4 v1.1056 was written on, is read on the 3.14.10 CI's 3.14 job ran at 2918c00b. So no test pins that depth, and each test nests 1,000,000 deep, which a test first checks the running decoder refuses, an array and an object (restated at v1.1057, row CI43, where it said each test nests 100,000 deep, which every version CI runs refuses)."
    ' From v1.1060 a reader checks a depth of its own after the parse, 1,000, since from 3.14 the decoder reads deeper than a later step of a reader does, by v1.1060 below (restated at v1.1060, row JSON5).',  # from v1.1060 (row JSON5)
    '  - Order: the decoder meets the depth as it reads, so a text that is no JSON, or holds a name twice in an object the decoder closes, before the place where it gives up is refused as v1.977 or v1.979 says, and one nested too deep before either is refused as nested too deep: with N an array nested 1,000,000 deep, `[{"a": 1, "a": 2}, N]` is refused as `duplicate name \'a\' in one object` and `[1 2, N]` as `not JSON: Expecting \',\' delimiter`, while `[N, {"a": 1, "a": 2}]` and `[N, 1 2]` are refused as nested too deep, on a version whose decoder refuses N, as every version CI runs refuses an array 1,000,000 deep (restated at v1.1057, row CI43, where N was 100,000 deep, which CI\'s 3.14.10 reads).',
    "  - Messages: a command that reads one of these files prints `error: <path>: not JSON: nested too deep` on one `error:` line on stderr, exit 2, nothing on stdout, as it prints v1.977's refusals: `select faithfulness_judge --tasks FILE` on the file above prints `error: FILE: not JSON: nested too deep` on a version whose decoder refuses that file, as 3.10.20 and 3.14.4 do, and `select`'s `--registry` and `--policy` on it print that line too (restated at v1.1057, row CI43, where it named no version, though CI's 3.14.10 reads the file and refuses it by the reader's next check).",
    '  - Unchanged: a text the decoder reads reads as at v1.1055, and every other refusal keeps its words, so every README transcript and evidence file keeps its bytes; a missing file raises the `FileNotFoundError` it raised; `model_routing.__all__` keeps its 93 names.'
    ' From v1.1060 a text the decoder reads whose value nests deeper than 1,000 is refused as nested too deep, by v1.1060 below (restated at v1.1060, row JSON5).',  # from v1.1060 (row JSON5)
    "  - Stated limits: a model's output that 7's `json_validator` parses is no file and is read as at v1.1055, so one nested too deep still lets a `RecursionError` out of the validator (row JSON4); a provider's response body nested too deep is already a `ProviderError`, `unparseable response`, since 6 reads it under `except Exception`."
    " From v1.1058 the validator returns False on such an output, as on any text that is no JSON, by 7 v1.1058 (restated at v1.1058, row JSON4).",  # from v1.1058 (row JSON4)
    "  - Restated in place: 4.8 v1.977's Not in this version gains a last sentence saying what v1.1056 changes, marked restated at v1.1056, row JSON3. Its other words keep their bytes.",
    '  - Code: `_json_value` (model_routing/tasks.py) gains `except RecursionError: raise ValueError(f"{path}: not JSON: nested too deep") from None` after its v1.977 and v1.979 handlers, and its docstring a v1.1056 sentence; no reader changes.',
    '  - Tests (tests/test_json_nested_v1_1056.py): each of the seven on an array and on an object nested 1,000,000 deep, a depth tests/test_json_nested_depth_v1_1057.py checks the running decoder refuses (restated at v1.1057, row CI43, where they nested 100,000 deep), each message whole, its type and that it is raised from None; the four order cases; `select --tasks`, `--registry` and `--policy` on such a file, one `error:` line, exit 2, nothing on stdout; the code by its syntax tree; the restated sentence and its mark; and the spec, CHANGELOG and Status lines.',
]
HEAD82 = "- v1.1056 a line nested deeper than the decoder reads (row JSON3; 8.2 v1.952, v1.954 and v1.981, 4.8 v1.1056): to v1.1055 the line reader under `load_records`, `load_logs`, `load_audits` and 12.1's `load_outcomes` let the decoder's `RecursionError` out on a line nested deeper than the decoder reads, so `model-routing report --log FILE`, FILE the log `model-routing demo --out DIR` writes with a line of 100,000 `[` and then 100,000 `]` after its 456 lines, exited 1 with a traceback on 3.10.20 and on 3.14.4, as a file read whole did (4.8 v1.1056)."
ITEMS82 = [
    "  - Read: from v1.1056 that reader reads a `RecursionError` of its `json.loads` of a line as a line that is no JSON whose error is `nested too deep`, so it refuses such a line as `<path>:<n>: invalid JSON: nested too deep`, and, by v1.952's and v1.954's rules, leaves it out, as any line that is no JSON, when it is a last line with no line end or a line that ends with the mark, its message ending `: nested too deep`.",
    "  - Messages: on a version whose decoder refuses that line, as 3.10.20 and 3.14.4 do, `report --log FILE` on the log above prints `error: FILE:457: invalid JSON: nested too deep` on one line, exit 2, nothing on stdout; with no line end after that line, `report` leaves it out, prints `warning: FILE:457: left out a last line with no line end that is no JSON, read as a write in progress: nested too deep` on stderr and on stdout the report it prints for the demo log, exit 0, as for any cut last line (restated at v1.1057, row CI43, review iter-1032 should-fix 1, where it named no version, though CI's 3.14.10 reads the line, which the reader's next check then refuses as `FILE:457: expected a JSON object, got list`, exit 2, with a line end after it or not).",
    "  - Unchanged: a line the decoder reads reads as at v1.1055, and every other line keeps its message, so every README transcript and evidence file keeps its bytes; `calibrate --outcomes`' cut-line check (10 v1.1017) already read such a last line as no JSON; `model_routing.__all__` keeps its 93 names."
    ' From v1.1060 a line the decoder reads whose value nests deeper than 1,000 is refused as nested too deep, and the cut-line check reads it so too, by v1.1060 below (restated at v1.1060, row JSON5).',  # from v1.1060 (row JSON5)
    '  - Code: `_numbered_lines` (model_routing/monitor.py) parses each line by a new `_line_value(line)`, `json.loads(line)` with a `RecursionError` raised as `ValueError("nested too deep")` from None, in place of its `json.loads`; no other function changes.',
    '  - Tests (tests/test_json_nested_v1_1056.py): `load_records`, `load_logs`, `load_audits` and `load_outcomes` on an array and an object nested 1,000,000 deep as line 1 and after whole lines (restated at v1.1057, row CI43, where they nested 100,000 deep); `load_logs` leaving out such a last line with no line end, and such a line before the mark, each with its warning; `report --log` on the two logs above; the code by its syntax tree; and the 8.2 bullet.',
]
R977_OLD = "  - Not in this version: a name given twice in one object (row JSON1) and a text nested deeper than the decoder reads (row JSON3), each of which `_json_value` reads as v1.976's six read it. From v1.979 a name given twice is refused naming the file and the name, by v1.979 below (restated at v1.979, row JSON1)."
MARK = '(restated at v1.1056, row JSON3)'
R977_ADD = ' From v1.1056 a text nested deeper than the decoder reads is refused naming the file, by v1.1056 below (restated at v1.1056, row JSON3).'
LINE = "- v1.1056 (2026-12-20): spec, code and tests (4.8, 8.2, row JSON3). A JSON file read whole that is nested deeper than Python's decoder reads is refused as `<path>: not JSON: nested too deep`, and such a JSONL line as `<path>:<n>: invalid JSON: nested too deep`, or left out as a cut last line, where v1.1055 let the decoder's `RecursionError` out with a traceback, exit 1. Every other message and output is v1.1055's."
CLAUSE = "v1.1056, spec, code and tests: a JSON file read whole, or a log line, nested deeper than Python's decoder reads is refused naming the file (and the line), exit 2, where v1.1055 let a `RecursionError` traceback out, exit 1 (row JSON3)"


def section(start, stop):
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index(start):design.index(stop)]


@pytest.mark.parametrize("start, stop, head, items, before", [
    ("\n### 4.8 ", "\n## 5. Routing", HEAD48, ITEMS48, "  - Tests (tests/test_json_files_bom_v1_983.py): "),
    ("\n### 8.2 ", "\n### 8.3 ", HEAD82, ITEMS82, "  - Tests (tests/test_log_bom_readers_v1_982.py): "),
], ids=["4.8", "8.2"])
def test_the_section_ends_with_v1_1056(start, stop, head, items, before):
    lines = section(start, stop).split("\n")
    [at] = [i for i, x in enumerate(lines) if x == head]
    assert lines[at + 1:at + 1 + len(items)] == items
    assert lines[at + 1 + len(items)].startswith("- v1.1060 ")  # from v1.1060 (row JSON5), whose bullet follows
    assert lines[at - 1].startswith(before)
    for x in [head] + items:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_v1_977s_not_in_this_version_gains_the_restated_sentence():
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count(MARK) == 1 and design.count(R977_OLD + R977_ADD + "\n") == 1
    assert section("\n### 4.8 ", "\n## 5. Routing").count(R977_OLD + R977_ADD) == 1


def test_the_changelog_holds_v1_1056_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1056_and_the_status_line_leads_with_it until v1.1057 (row CI43),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1056_and_its_clause_comes_second_in_the_status_line until v1.1060 (row JSON5),
    # whose clause made v1.1056's the line's last, and
    # test_the_changelog_holds_v1_1056_and_its_clause_ends_the_status_line until v1.1061 (row SAME3),
    # whose clause pushed v1.1056's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-145] == LINE
    assert changelog[-146].startswith("- v1.1055 (2026-12-20): ")
    assert changelog[-144].startswith("- v1.1057 (2026-12-20): ")  # from v1.1057 (row CI43)
    assert sum(x.startswith("- v1.1056 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1056, " not in status and "(row JSON3)" not in status  # from v1.1061 (row SAME3)
    assert "; v1.1055, " not in status and "(row SAME2)" not in status  # from v1.1060 (row JSON5)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1051, " not in status and "(row ARGS6a)" not in status
    assert "; v1.1052, " not in status and "(row ARGS5a)" not in status  # from v1.1057 (row CI43)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
