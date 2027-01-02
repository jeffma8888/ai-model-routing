"""DESIGN 4.8 and 8.2 v1.1060 (row JSON5, iter 1032 probe): a JSON file read whole, or a JSON lines line, whose value
holds lists and objects more than 1,000 deep is refused as nested too deep, naming the file (and the line), on every
Python version, where from 3.14 the decoder reads deeper and a refusal's `repr` of the value let a `RecursionError` out.

3.10's and 3.11's decoders give up before 1,000 (993 at a script's top), so there v1.1056's refusal already held and
the depth tests pass at v1.1059 too; from 3.12 the decoder reads 1,001, and from 3.14 a refusal's `repr` may not read
what the decoder read (30,000 deep on 3.14.4). Committed ahead of the code (v1.1060 red commit).
"""

import ast
import json
import warnings
from pathlib import Path

import pytest

from model_routing import Registry, load_audits, load_logs, load_outcomes, load_records, load_tasks
from test_calibrate_cut_line_v1_1017 import calibrate, refusal
from test_json_files_not_json_v1_977 import NAMES, READ
from test_json_files_not_utf8_v1_975 import plain
from test_json_names_once_v1_979 import committed_json_files
from test_json_nested_v1_1056 import CHANGELOG, DESIGN, END, NO_DASH, section
from test_log_bom_v1_981 import AUDITS, RECORDS, raised, run, text
from test_evaluate_gzip_matrix_v1_971 import TEXT as MATRIX
from test_workflows_not_utf8_v1_974 import ONE

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "model_routing"
SHAPES = ("array", "object")
DEPTHS = (1_001, 30_000)  # one past the bound, and one 3.14.4's decoder reads and its `repr` does not
TASKS_FILE = PKG / "data" / "example_tasks.json"


def deep(shape, depth):
    return "[" * depth + "]" * depth if shape == "array" else '{"a": ' * depth + "1" + "}" * depth


def built(shape, depth):
    """A value ``depth`` lists or objects deep, built without the decoder or recursion."""
    value = [] if shape == "array" else {"a": 1}
    for _ in range(depth - 1):
        value = [value] if shape == "array" else {"a": value}
    return value


def decoder_reads(data):
    try:
        json.loads(data)
    except RecursionError:
        return False
    return True


def with_deep(obj, key, data):
    """``obj`` as JSON with the value of top-level ``key`` (added when missing) the text ``data``."""
    marked = json.dumps({**obj, key: "@@deep@@"})
    assert marked.count('"@@deep@@"') == 1
    return marked.replace('"@@deep@@"', data)


def good(name):
    return ONE if name == "load_workflows" else plain(name)[0]


def refused(name, path):
    with pytest.raises(ValueError) as caught:
        READ[name](path)
    return caught.value


# --- the check ----------------------------------------------------------------------------------------------------

def test_the_bound_is_one_thousand():
    from model_routing import tasks
    assert tasks._DEEPEST == 1_000


@pytest.mark.parametrize("shape", ["array", "object", "mixed"])
def test_too_deep_counts_lists_and_objects_one_inside_another(shape):
    from model_routing.tasks import _too_deep

    def nest(depth):
        value = 1
        for i in range(depth):
            kind = shape if shape != "mixed" else SHAPES[i % 2]
            value = [value] if kind == "array" else {"a": value}
        return value
    brackets = "[" * 1_001
    assert _too_deep(brackets, nest(1_000)) is False
    assert _too_deep(brackets, nest(1_001)) is True
    assert _too_deep(brackets, [1, {"b": [nest(999)]}, "x"]) is True  # 1 + 1 + 1 + 999 = 1,002 deep
    assert _too_deep(brackets, [1, {"b": [nest(997)]}, "x"]) is False  # 1,000 deep


def test_too_deep_walks_100_000_levels_without_recursion():
    from model_routing.tasks import _too_deep
    for shape in SHAPES:
        assert _too_deep("[" * 100_001, built(shape, 100_000)) is True


def test_a_text_of_1_000_brackets_or_fewer_is_not_walked():
    from model_routing.tasks import _too_deep
    assert _too_deep("[" * 500 + "{" * 500, built("array", 5_000)) is False  # the text bounds the depth
    assert _too_deep("[" * 501 + "{" * 500, built("array", 5_000)) is True


# --- a file read whole (4.8 v1.1060) ------------------------------------------------------------------------------

@pytest.mark.parametrize("depth", DEPTHS)
@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("place", ["whole", "field"])
@pytest.mark.parametrize("name", NAMES)
def test_each_reader_refuses_a_value_past_the_bound_naming_the_file(tmp_path, name, place, shape, depth):
    path = tmp_path / "deep.json"
    data = deep(shape, depth) if place == "whole" else with_deep(good(name), "note", deep(shape, depth))
    path.write_text(data, encoding="utf-8")
    got = refused(name, path)
    assert type(got) is ValueError and str(got) == f"{path}: not JSON: nested too deep"


def test_a_checked_field_past_the_bound_is_refused_before_its_check(tmp_path):
    obj = json.loads(TASKS_FILE.read_text(encoding="utf-8"))
    marked = json.dumps({**obj, "tasks": [{**obj["tasks"][0], "bar": "@@deep@@"}] + obj["tasks"][1:]})
    for depth in DEPTHS:
        path = tmp_path / f"tasks-{depth}.json"
        path.write_text(marked.replace('"@@deep@@"', deep("array", depth)), encoding="utf-8")
        assert str(refused("load_tasks", path)) == f"{path}: not JSON: nested too deep"


@pytest.mark.parametrize("shape", SHAPES)
def test_a_value_1_000_deep_reads_where_the_decoder_reads_it(tmp_path, shape):
    if not decoder_reads(deep(shape, 1_000)):
        pytest.skip("this decoder gives up before 1,000 (3.10 and 3.11)")
    path = tmp_path / "registry.json"  # the file's object holds a value 999 deep, so the file is 1,000 deep
    path.write_text(with_deep(plain("Registry.load")[0], "as_of", deep(shape, 999)), encoding="utf-8")
    assert Registry.load(path).models  # read, its models kept


def test_the_order_follows_the_parse(tmp_path):
    part = deep("array", 1_001)
    path = tmp_path / "f.json"
    path.write_text("[" + part + ", 1 2]", encoding="utf-8")
    got = str(refused("load_tasks", path))
    if decoder_reads(part):
        assert got.startswith(f"{path}: not JSON: Expecting ',' delimiter: line 1 column ")
    else:
        assert got == f"{path}: not JSON: nested too deep"


def test_select_prints_one_error_line_and_exits_2(tmp_path):
    obj = json.loads(TASKS_FILE.read_text(encoding="utf-8"))
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({**obj, "tasks": [{**obj["tasks"][0], "bar": "@@deep@@"}] + obj["tasks"][1:]})
                    .replace('"@@deep@@"', deep("array", 30_000)), encoding="utf-8")
    assert run(["select", "faithfulness_judge", "--tasks", str(path)]) == (
        2, "", f"error: {path}: not JSON: nested too deep\n")


def test_every_committed_json_file_is_under_the_bound():
    from model_routing.tasks import _json_text, _too_deep
    files = committed_json_files()
    assert len(files) == 43
    for path in files:
        value = json.loads(_json_text(path))
        assert _too_deep(_json_text(path), value) is False, path
    held = [p for p in files if _json_text(p).count("[") + _json_text(p).count("{") > 1_000]
    assert len(held) == 1  # walked, the one


# --- a JSON lines file (8.2 v1.1060) ------------------------------------------------------------------------------

LINES = {"load_records": (load_records, RECORDS), "load_logs": (lambda p: load_logs([p]), RECORDS),
         "load_audits": (load_audits, AUDITS),
         "load_outcomes": (load_outcomes, [json.loads(x) for x in MATRIX.decode("ascii").splitlines()])}


@pytest.mark.parametrize("depth", DEPTHS)
@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("place", ["whole", "field"])
@pytest.mark.parametrize("before", ["line-1", "after-whole-lines"])
@pytest.mark.parametrize("name", sorted(LINES))
def test_each_line_reader_refuses_a_line_past_the_bound_naming_it(tmp_path, name, before, place, shape, depth):
    read, rows = LINES[name]
    head = b"" if before == "line-1" else text(rows)
    first = next(iter(rows[0]))  # the row's first key: `ts`, `call_id` or `task`
    line = deep(shape, depth) if place == "whole" else with_deep(rows[0], first, deep(shape, depth))
    path = tmp_path / "f.jsonl"
    path.write_bytes(head + line.encode("ascii") + b"\n" + text(rows))
    number = head.count(b"\n") + 1
    assert raised(read, str(path)) == f"{path}:{number}: invalid JSON: nested too deep"  # no warning either


@pytest.mark.parametrize("shape", SHAPES)
def test_a_line_1_000_deep_reads_where_the_decoder_reads_it(tmp_path, shape):
    if not decoder_reads(deep(shape, 1_000)):
        pytest.skip("this decoder gives up before 1,000 (3.10 and 3.11)")
    path = tmp_path / "calls.jsonl"  # the line's object holds a value 999 deep, so the line is 1,000 deep
    path.write_bytes(with_deep(RECORDS[0], "ts", deep(shape, 999)).encode("ascii") + b"\n" + text(RECORDS[1:]))
    got = load_records(str(path))
    assert len(got) == len(RECORDS) and got[1:] == RECORDS[1:]


def test_load_logs_leaves_out_a_last_line_past_the_bound_with_no_line_end(tmp_path):
    path = tmp_path / "calls.jsonl"
    path.write_bytes(text(RECORDS) + deep("array", 1_001).encode("ascii"))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        records = load_logs([str(path)])
    assert (records, [str(w.message) for w in caught]) == (RECORDS, [
        f"{path}:5: left out a last line with no line end that is no JSON, read as a write in progress: nested too "
        "deep"])


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    assert run(["demo", "--out", str(out)])[0] == 0
    return out / "calls.jsonl"


def test_report_refuses_the_demo_log_with_a_line_past_the_bound(demo, tmp_path):
    data = demo.read_bytes()
    assert data.count(b"\n") == 456 and data.endswith(b"\n")
    first = json.loads(data.split(b"\n", 1)[0])
    log = tmp_path / "calls.jsonl"
    log.write_bytes(data + with_deep(first, "task", deep("array", 30_000)).encode("ascii") + b"\n")
    assert run(["report", "--log", str(log)]) == (2, "", f"error: {log}:457: invalid JSON: nested too deep\n")


@pytest.mark.parametrize("shape", SHAPES)
def test_calibrate_refuses_a_file_that_ends_in_such_a_line(tmp_path, shape):
    data = b"{}\n" + deep(shape, 1_001).encode("ascii")
    outcomes = tmp_path / "o.jsonl"
    outcomes.write_bytes(data)
    (code, out, err), stats = calibrate(tmp_path, outcomes)
    assert (code, out, err) == (2, "", refusal(outcomes, 2, len(data) - 3, 3))
    assert outcomes.read_bytes() == data and not stats.exists()


# --- the code -----------------------------------------------------------------------------------------------------

def functions(module):
    tree = ast.parse((PKG / module).read_text(encoding="utf-8"))
    return {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}


def test_json_value_checks_the_depth_after_the_parse():
    fn = functions("tasks.py")["_json_value"]
    [at] = [i for i, n in enumerate(fn.body) if isinstance(n, ast.Try)]
    assert [ast.unparse(x) for x in fn.body[at].body] == [
        "value = json.loads(text, object_pairs_hook=_one_name_each)"]
    assert [ast.unparse(x) for x in fn.body[at + 1:]] == [
        "if _too_deep(text, value):\n    raise ValueError(f'{path}: not JSON: nested too deep')", "return value"]


def test_line_value_checks_the_depth_after_the_parse():
    fn = functions("monitor.py")["_line_value"]
    [at] = [i for i, n in enumerate(fn.body) if isinstance(n, ast.Try)]
    assert [ast.unparse(x) for x in fn.body[at].body] == ["value = json.loads(line)"]
    assert [ast.unparse(x) for x in fn.body[at + 1:]] == [
        "if _too_deep(line, value):\n    raise ValueError('nested too deep')", "return value"]


def test_too_deep_counts_before_it_walks():
    fn = functions("tasks.py")["_too_deep"]
    body = [n for n in fn.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
    assert ast.unparse(body[0]) == "if text.count('[') + text.count('{') <= _DEEPEST:\n    return False"
    calls = [ast.unparse(n.func) for n in ast.walk(fn) if isinstance(n, ast.Call)]
    assert "_too_deep" not in calls  # no recursion


def test_cut_last_line_parses_by_line_value():
    fn = functions("cli.py")["_cut_last_line"]
    calls = [ast.unparse(n) for n in ast.walk(fn) if isinstance(n, ast.Call)
             and ast.unparse(n.func) in ("json.loads", "_line_value")]
    assert calls == ["_line_value(text)"]
    [handle] = [n for n in ast.walk(fn) if isinstance(n, ast.Try)]
    assert [ast.unparse(h.type) for h in handle.handlers] == ["ValueError"]


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

HEAD48 = "- v1.1060 a value nested deeper than 1,000 (row JSON5, iter 1032 probe; 4.8 v1.1056, 8.2 v1.1060): to v1.1059 a reader of a whole JSON file took any value Python's decoder read, and from 3.14 the decoder reads deeper than a reader's later steps do, since its check is the room left on the thread's stack: at a script's top on 3.14.4 the decoder reads an array or an object 52,078 deep, while `repr` gives up past 28,933 for an array and 37,199 for an object and `json.dumps` past 34,719 for an object (3.10.20 and 3.11.15: 993 for each; 3.12.7: 9,997, and `repr` of an object 9,996; 3.13.0: 9,998, and 9,997). So at 482182dd on 3.14.4, with an array or an object 44,266 deep put at each place of a good file in turn, six of the seven readers, all but `Priors.load`, let `RecursionError: Stack overflow (used 8144 kB) while getting the repr of an object` out of a refusal that shows the value, `load_tasks` at 48 of its file's places and `Registry.load` at 208 for the array, and `model-routing select faithfulness_judge --tasks FILE`, FILE the bundled tasks with the first task's `bar` an array 30,000 deep, exited 1 with that traceback, where 3.10.20 printed `error: FILE: not JSON: nested too deep`, exit 2; at 26,039 deep no reader raised, but such refusals ran to 52,158 characters (`load_tasks`, a `bar`) and 104,663 (`Registry.load`, a `price_in`)."
ITEMS48 = [
    '  - Read: from v1.1060 `_json_value` refuses a value it parsed that holds lists and objects more than 1,000 deep, one inside another, as it refuses a text the decoder gives up on, `<path>: not JSON: nested too deep`, `<path>` as the caller gave it, a `ValueError`, so each of the seven refuses such a file naming it on every Python version CI runs, wherever in the file the value sits, in a field the reader checks or in one it ignores. A value 1,000 deep or less reads as at v1.1059.',
    "  - Why 1,000: it is Python's default recursion limit, and 3.10 and 3.11's decoders, which count against that limit, never read so deep (993 at a script's top, less under a caller's frames), so on them no file that read at v1.1059 is refused; on 3.12, 3.13 and 3.14, `repr`, `json.dumps` and `==` each read 9,996 deep or more at a script's top, so no later step of a reader, a refusal's `repr` or a command's own work on what it read, meets a value deeper than its stack holds. A caller that raises the recursion limit with `sys.setrecursionlimit` is still held to 1,000, so on 3.10 and 3.11 a value its decoder then reads past 1,000 is refused.",
    '  - Check: the depth is checked after the parse, and costs two `str.count` calls on a text that holds 1,000 `[` and `{` or fewer in all, strings included; a text that holds more is walked once, with a list of its own in place of recursion, so no depth makes the check raise `RecursionError`. Of the 43 committed `.json` files, one holds more than 1,000 and the deepest nests 5 levels (tests/pinned_models.json).',
    "  - Order: on a version whose decoder reads the deep part, the parse runs to the end first, so a file that is also no JSON or holds a name twice anywhere is refused as v1.977 or v1.979 says; where the decoder gives up on it, as 3.10 and 3.11 do on any part 1,001 deep, v1.1056's order holds: with D an array 1,001 deep, `[D, 1 2]` is refused as `not JSON: Expecting ',' delimiter` on a version whose decoder reads D and as nested too deep on one whose decoder gives up on it.",
    '  - Messages: `select faithfulness_judge --tasks FILE` on the file above prints `error: FILE: not JSON: nested too deep` on one `error:` line on stderr, exit 2, nothing on stdout, on every Python version CI runs, as 3.10.20 printed it at v1.1059.',
    '  - Unchanged: a value 1,000 deep or less reads as at v1.1059, and every message keeps its words, so every README transcript and evidence file keeps its bytes; a refusal that shows a value shows it whole, as at v1.1059; a missing file raises the `FileNotFoundError` it raised; `model_routing.__all__` keeps its 93 names.',
    "  - Stated limits: the width of a value a refusal shows is not bounded, so a string or a list as long as the file holds is shown whole, as at v1.1059. 7's `json_validator` is unchanged, so a model's output deeper than 1,000 that the decoder reads still passes it as JSON (7 v1.1058). The bound is no parameter.",
    "  - Restated in place: 4.8 v1.1056's Why no stated depth and Unchanged and 8.2 v1.1056's Unchanged each gain a last sentence saying what v1.1060 changes, marked restated at v1.1060, row JSON5. Their other words keep their bytes.",
    '  - Code: model_routing/tasks.py gains `_DEEPEST = 1_000` and `_too_deep(text, value)`, the check above; `_json_value` parses into `value` and, after its v1.977, v1.979 and v1.1056 handlers, raises `ValueError(f"{path}: not JSON: nested too deep")` when `_too_deep(text, value)`, and its docstring gains a v1.1060 sentence.',
    '  - Tests (tests/test_json_depth_v1_1060.py): `_too_deep` at 1,000 and 1,001 levels, an array, an object and the two mixed, at 100,000 levels built without the decoder, and on a text of too few brackets; each of the seven on an array and an object 1,001 and 30,000 deep, the whole file and in a field; a value 1,000 deep read where the decoder reads it; the order case; `select --tasks` on the file above; every committed `.json` file under the bound; the code by its syntax tree; the restated sentences and their marks; and the spec, CHANGELOG and Status lines.',
]
HEAD82 = "- v1.1060 a line nested deeper than 1,000 (row JSON5; 8.2 v1.1056, 4.8 v1.1060): to v1.1059 the line reader under `load_records`, `load_logs`, `load_audits` and 12.1's `load_outcomes` took any line the decoder read, so at 482182dd on 3.14.4, with an array or an object 44,266 deep put at each place of a good line 1 in turn, `load_audits` and `load_outcomes` let `RecursionError` out of a refusal that shows the value, and `model-routing report --log FILE`, FILE the log `model-routing demo --out DIR` writes with a 457th line whose `task` is an array 30,000 deep, exited 1 with that traceback after 620 bytes of its report on stdout, where 3.10.20 printed `error: FILE:457: invalid JSON: nested too deep`, exit 2."
ITEMS82 = [
    '  - Read: from v1.1060 `_line_value` refuses a line it parsed whose value holds lists and objects more than 1,000 deep, by 4.8 v1.1060\'s check, as `ValueError("nested too deep")`, the error v1.1056 gives a line the decoder gives up on, so the reader refuses such a line as `<path>:<n>: invalid JSON: nested too deep` and, by v1.952\'s and v1.954\'s rules, leaves it out when it is a last line with no line end or a line that ends with the mark, on every Python version CI runs.',
    "  - Cut line: `calibrate --outcomes`' check of FILE's last line (10 v1.1017) parses that line by `_line_value` in place of `json.loads`, so a last line with no line end that nests deeper than 1,000 is a cut line to it, as to the reader, and `calibrate` refuses FILE by v1.1017's message on every Python version CI runs, where to v1.1059 it was one only where the decoder gave up on the line.",
    '  - Messages: `report --log FILE` on the log above prints `error: FILE:457: invalid JSON: nested too deep` on one line, exit 2, nothing on stdout, on every Python version CI runs.',
    '  - Unchanged: a line 1,000 deep or less reads as at v1.1059, and every message keeps its words; `model_routing.__all__` keeps its 93 names.',
    '  - Code: `_line_value` (model_routing/monitor.py) parses into `value` and raises `ValueError("nested too deep")` when 4.8\'s `_too_deep(line, value)`, which monitor.py imports from tasks.py; `_cut_last_line` (model_routing/cli.py) parses by `_line_value` and catches `ValueError` alone.',
    '  - Tests (tests/test_json_depth_v1_1060.py): the four readers on a line 1,001 and 30,000 deep, the whole line and in a field, as line 1 and after whole lines; a line 1,000 deep read where the decoder reads it; `load_logs` leaving out such a last line with no line end; `report --log` on the log above; `calibrate --outcomes` on a FILE that ends in such a line; the code by its syntax tree; and this bullet.',
]
MARK = '(restated at v1.1060, row JSON5)'
WHY_ADD = ' From v1.1060 a reader checks a depth of its own after the parse, 1,000, since from 3.14 the decoder reads deeper than a later step of a reader does, by v1.1060 below (restated at v1.1060, row JSON5).'
UNCH48_ADD = ' From v1.1060 a text the decoder reads whose value nests deeper than 1,000 is refused as nested too deep, by v1.1060 below (restated at v1.1060, row JSON5).'
UNCH82_ADD = ' From v1.1060 a line the decoder reads whose value nests deeper than 1,000 is refused as nested too deep, and the cut-line check reads it so too, by v1.1060 below (restated at v1.1060, row JSON5).'
CLAUSE = 'v1.1060, spec, code and tests: a JSON file read whole, or a log line, whose value nests lists and objects more than 1,000 deep is refused as nested too deep on every Python version, where from 3.14 the decoder read it and a refusal that showed the value let a `RecursionError` traceback out, exit 1 (row JSON5)'
LINE = '- v1.1060 (2026-12-20): spec, code and tests (4.8, 8.2, row JSON5). A JSON file read whole, or a JSONL line, whose value holds lists and objects more than 1,000 deep is refused as nested too deep, naming the file (and the line), exit 2, on every Python version, where from 3.14 the decoder read it and a refusal that showed the value let a `RecursionError` out, exit 1. A value 1,000 deep or less reads as at v1.1059.'
RESTATED = [
    ("\n### 4.8 ", "\n## 5. Routing", "  - Why no stated depth: the readers turn ", WHY_ADD),
    ("\n### 4.8 ", "\n## 5. Routing", "  - Unchanged: a text the decoder reads reads as at v1.1055", UNCH48_ADD),
    ("\n### 8.2 ", "\n### 8.3 ", "  - Unchanged: a line the decoder reads reads as at v1.1055", UNCH82_ADD),
]


@pytest.mark.parametrize("start, stop, head, items", [
    ("\n### 4.8 ", "\n## 5. Routing", HEAD48, ITEMS48),
    ("\n### 8.2 ", "\n### 8.3 ", HEAD82, ITEMS82),
], ids=["4.8", "8.2"])
def test_the_section_ends_with_v1_1060_or_its_block_comes_right_before_v1_1102s(start, stop, head, items):
    # named test_the_section_ends_with_v1_1060 until v1.1102 (row STKEY1a), whose block follows v1.1060's and
    # ends 4.8
    lines = section(start, stop).split("\n")
    [at] = [i for i, x in enumerate(lines) if x == head]
    tail = lines[at + 1:]
    if start == "\n### 4.8 ":  # from v1.1102 (row STKEY1a)
        assert tail[len(items)].startswith("- v1.1102 workflow keys (row STKEY1a, ")
        tail = tail[:len(items)] + [""]
    assert tail == items + [""]
    assert lines[at - 1].startswith("  - Tests (tests/test_json_nested_v1_1056.py): ")
    for x in [head] + items:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_restated_sentences_end_their_items_once():
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count(MARK) == 3
    for start, stop, lead, add in RESTATED:
        part = section(start, stop).split("\n")
        [line] = [x for x in part if x.startswith(lead)]
        assert line.endswith(add) and design.count(add) == 1


def test_the_changelog_holds_v1_1060_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1060_and_the_status_line_leads_with_it until v1.1061 (row SAME3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1060_and_its_clause_comes_second_in_the_status_line until v1.1064 (row NUM1b),
    # whose clause made v1.1060's the line's last, and
    # test_the_changelog_holds_v1_1060_and_its_clause_ends_the_status_line until v1.1065 (row SAME4),
    # whose clause pushed v1.1060's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-141] == LINE
    assert changelog[-142].startswith("- v1.1059 (2026-12-20): ")
    assert changelog[-140].startswith("- v1.1061 (2026-12-20): ")  # from v1.1061 (row SAME3)
    assert sum(x.startswith("- v1.1060 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1060, " not in status and "(row JSON5)" not in status  # from v1.1065 (row SAME4)
    assert "; v1.1059, " not in status and "(row JSON4a)" not in status  # from v1.1064 (row NUM1b)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1055, " not in status and "(row SAME2)" not in status
    assert "; v1.1056, " not in status and "(row JSON3)" not in status  # from v1.1061 (row SAME3)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
