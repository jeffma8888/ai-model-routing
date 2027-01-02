"""DESIGN 4.8 v1.979 (row JSON1, SCOUT iter 920; 4.8 v1.977): a name given twice in one object of a file read whole
is refused, naming the file and the name.

To v1.978 the seven readers of a whole JSON file parsed by `_json_value`, whose `json.loads` kept the last value of
a name an object gave twice, so a task that gave `bar` twice read the second, with no error and exit 0. From v1.979
`_json_value` parses with an `object_pairs_hook` that refuses such an object, at any depth, as a
`json.JSONDecodeError` whose text is `<path>: duplicate name <name> in one object` and the line, column and char of
the first name, in the text's order, that its object already holds.

From v1.980 (row LOG7) v1.980's CHANGELOG line follows v1.979's, its Status clause leading, so the test that read
v1.979's as last and leading says it comes second.

From v1.983 (row JSON2) v1.983's bullet follows v1.979's in 4.8, so the spec test reads v1.979's bullet before
v1.983's, and v1.983's Status clause pushes v1.978's off, so the test that read v1.979's clause before v1.978's
says it is the line's last.

From v1.984 (row TASK1) v1.984's Status clause pushes v1.979's off, so the Status test checks that it has left
the line.

From v1.1056 (row JSON3) v1.977's Not in this version gains a sentence marked restated at v1.1056, after v1.979's,
so the restated-sentence test reads both.
"""

import ast
import importlib
import json
import pickle
import tempfile
from pathlib import Path

import pytest

import model_routing
from model_routing import Registry, load_tasks
from model_routing.tasks import _json_text, _json_value
from test_cli_gzip_outcomes_v1_968 import run
from test_json_files_not_json_v1_977 import NAMES, PARSERS, READ, v1_976_parse
from test_json_files_not_utf8_v1_975 import NOTE, command, plain
from test_workflows_not_utf8_v1_974 import ONE, commands

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PKG = ROOT / "model_routing"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.979, row JSON1)"


def twice(name, path):
    with pytest.raises(json.JSONDecodeError) as caught:
        READ[name](path)
    assert type(caught.value) is json.JSONDecodeError
    return caught.value


# --- the read ---------------------------------------------------------------------------------------------------

# (the file's bytes, the name, and its line, column and char, each counted by hand in the text _json_text returns)
CASES = {
    "top-level": (b'{"a": 1, "a": 2}', "a", 1, 10, 9),
    "nested": (b'{"x": {"k": 1, "k": 2}}', "k", 1, 16, 15),
    "in-a-list": (b'{"x": [{}, {"k": 1, "k": 2}]}', "k", 1, 21, 20),
    "crlf": (b'{\r\n  "a": 1,\r\n  "a": 2\r\n}', "a", 3, 3, 14),
    "cr": (b'{\r  "a": 1,\r  "a": 2\r}', "a", 3, 3, 14),
    "non-ascii": ('{"caf\u00e9": 1, "caf\u00e9": 2}'.encode("utf-8"), "caf\u00e9", 1, 13, 12),
    "three-times": (b'{"a": 1, "b": 2, "a": 3, "a": 4}', "a", 1, 18, 17),
}


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("case", list(CASES))
def test_a_name_given_twice_is_refused_naming_the_file_and_the_name(tmp_path, name, case):
    data, twin, line, column, char = CASES[case]
    path = tmp_path / "file.json"
    path.write_bytes(data)
    got = twice(name, path)
    assert str(got) == f"{path}: duplicate name {twin!r} in one object: line {line} column {column} (char {char})"
    assert got.msg == f"{path}: duplicate name {twin!r} in one object"
    assert (got.lineno, got.colno, got.pos) == (line, column, char)
    assert got.doc == _json_text(path) and got.doc[char] == '"'
    assert got.__cause__ is None and got.__suppress_context__  # raised from None


def test_the_first_name_in_the_text_s_order_is_named():
    assert error('{"a": 1, "a": {"b": 1, "b": 2}}') == ("a", 9)  # the inner object closes first
    assert error('{"b": {"c": 1, "c": 2}, "a": 1, "a": 2}') == ("c", 15)
    assert error('[{"s": "{\\"q\\": [", "s": 1}]') == ("s", 20)  # brackets and a quote inside a string
    assert error('{"a": {"a": {"a": 1, "a": 2}}}') == ("a", 21)  # one name in three objects, twice in the third


def error(text):
    """The name and offset `_json_value` names on ``text``, or its `not JSON` message and offset."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "f.json"
        path.write_text(text, encoding="utf-8")
        with pytest.raises(json.JSONDecodeError) as caught:
            _json_value(path)
    msg = caught.value.msg
    if ": duplicate name " not in msg:
        return msg[len(str(path)) + 2:], caught.value.pos
    return ast.literal_eval(msg.split(": duplicate name ", 1)[1][:-len(" in one object")]), caught.value.pos


def test_two_spellings_of_one_name_are_one_name():
    assert error('{"bar": 1, "b\\u0061r": 2}') == ("bar", 11)
    assert error('{"\\u00e9": 1, "\u00e9": 2}') == ("\u00e9", 14)


def test_the_decoder_meets_the_first_of_the_two_errors_first():
    assert error('{"a": 1, "a": 2, ,}') == (
        "not JSON: Expecting property name enclosed in double quotes", 17)  # no JSON before the object closes
    assert error('{"a": {"b": 1, "b": 2}, ,}') == ("b", 15)  # no JSON only after the inner object closes


def test_one_name_in_many_objects_reads():
    text = '{"a": {"a": {"a": 1}}, "b": [{"a": 1}, {"a": 2}], "c": {}}'
    assert error_free(text) == json.loads(text)


def error_free(text):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "f.json"
        path.write_text(text, encoding="utf-8")
        return _json_value(path)


@pytest.mark.parametrize("name", NAMES)
def test_the_path_is_named_as_the_caller_gave_it(tmp_path, monkeypatch, name):
    (tmp_path / "f.json").write_bytes(b'{"a": 1, "a": 2}')
    monkeypatch.chdir(tmp_path)
    want = "f.json: duplicate name 'a' in one object: line 1 column 10 (char 9)"
    assert str(twice(name, "f.json")) == want and str(twice(name, Path("f.json"))) == want


@pytest.mark.parametrize("name", NAMES)
def test_the_error_is_caught_as_a_value_error_and_survives_pickling(tmp_path, name):
    path = tmp_path / "file.json"
    path.write_bytes(b'{"a": 1, "a": 2}')
    try:
        READ[name](path)
    except ValueError as exc:
        caught = exc
    else:
        raise AssertionError("expected an error")
    again = pickle.loads(pickle.dumps(caught))
    assert type(again) is json.JSONDecodeError and str(again) == str(caught) and again.pos == caught.pos == 9


@pytest.mark.parametrize("name", NAMES)
def test_a_file_that_holds_each_name_once_reads_as_v1_978_read_it(tmp_path, monkeypatch, name):
    if name == "load_workflows":
        obj, view, kept = ONE, (lambda w: {k: vars(v) for k, v in w.items()}), "'a', 'b'"
    else:
        (obj, view), kept = plain(name), NOTE
    path = tmp_path / "file.json"
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")
    read = view(READ[name](path))
    for module in PARSERS:  # v1.978 parsed a JSON file as v1.976 did: json.loads(_json_text(path))
        monkeypatch.setattr(importlib.import_module("model_routing." + module), "_json_value", v1_976_parse)
    before = view(READ[name](path))
    assert read and read == before and kept in repr(read)


def committed_json_files():
    return sorted([*(PKG / "data").glob("*.json"), *(ROOT / "evidence").glob("*/*.json"),
                   *(ROOT / "tests").glob("*.json")])


def test_every_committed_json_file_parses_as_v1_978_parsed_it():
    files = committed_json_files()
    assert len(files) >= 43  # 43 at v1.979: 3 bundled, 39 under evidence/, tests/pinned_models.json
    for path in files:
        value = _json_value(path)
        assert value == json.loads(_json_text(path)), path
        assert json.dumps(value) == json.dumps(json.loads(_json_text(path))), path  # the same order


def test_the_bundled_and_evidence_registries_and_the_bundled_tasks_load():
    registries = [PKG / "data" / "models.json", *sorted((ROOT / "evidence").glob("*/registry.json"))]
    assert len(registries) >= 2
    for path in registries:
        assert Registry.load(path).models, path
    assert load_tasks(PKG / "data" / "example_tasks.json")


def test_a_task_that_gives_its_bar_twice_and_a_row_its_price_twice_are_refused(tmp_path):
    tasks = json.loads((PKG / "data" / "example_tasks.json").read_text(encoding="utf-8"))
    plain_text = json.dumps(tasks, indent=2)
    assert plain_text.count('"bar": 0.85') == 1  # the first task's, faithfulness_judge
    at = plain_text.index('"bar": 0.85')
    text = plain_text.replace('"bar": 0.85', '"bar": 0.85, "bar": 0.10')  # the SCOUT iter 920 probe: v1.978 read 0.1
    path = tmp_path / "tasks.json"
    path.write_text(text, encoding="utf-8")
    second = at + len('"bar": 0.85, ')
    assert text[second:].startswith('"bar": 0.10')
    line, column = text.count("\n", 0, second) + 1, second - text.rfind("\n", 0, second)
    want = f"error: {path}: duplicate name 'bar' in one object: line {line} column {column} (char {second})\n"
    args = ["select", tasks["tasks"][0]["name"], "--tasks", str(path), "--stats", str(tmp_path / "none.json")]
    assert run(args) == (2, "", want)
    path.write_text(plain_text, encoding="utf-8")  # the same file with the name once: no stats, so no model clears
    code, out, err = run(args)
    assert (code, out) == (3, "") and err.startswith("error: no model clears the bar 0.85 for task 'faithfulness_judge'\n")
    models = (PKG / "data" / "models.json").read_text(encoding="utf-8")
    at = models.index('"price_in": ')
    registry = tmp_path / "models.json"
    registry.write_text(models[:at] + '"price_in": 0.0001, ' + models[at:], encoding="utf-8")
    with pytest.raises(json.JSONDecodeError) as caught:
        Registry.load(registry)
    assert caught.value.msg == f"{registry}: duplicate name 'price_in' in one object"
    assert caught.value.pos == at + len('"price_in": 0.0001, ')


# --- a command per reader ---------------------------------------------------------------------------------------

LINE_A = "duplicate name 'a' in one object: line 1 column 10 (char 9)"


@pytest.mark.parametrize("name", [n for n in NAMES if n != "load_workflows"])
def test_each_command_names_the_file_and_the_name_on_one_error_line_and_writes_nothing(tmp_path, name):
    path = tmp_path / "file.json"
    path.write_bytes(b'{"a": 1, "a": 2}')
    before = sorted(p.name for p in tmp_path.iterdir())
    assert run(command(tmp_path, name, path)) == (2, "", f"error: {path}: {LINE_A}\n")
    assert sorted(p.name for p in tmp_path.iterdir()) == before


@pytest.mark.parametrize("which", ["calibrate", "select-workflow", "promote"])
def test_each_workflows_command_names_the_file_and_the_name(tmp_path, which):
    workflows = tmp_path / "workflows.json"
    workflows.write_bytes(b'{"a": 1, "a": 2}')
    assert run(commands(tmp_path, workflows)[which]) == (2, "", f"error: {workflows}: {LINE_A}\n")


# --- the code ---------------------------------------------------------------------------------------------------

def tasks_functions():
    tree = ast.parse((PKG / "tasks.py").read_text(encoding="utf-8"))
    return tree, {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}


def test_json_value_parses_with_the_hook_and_names_a_name_given_twice():
    _tree, found = tasks_functions()
    body = ast.unparse(found["_json_value"])
    # from v1.1060 (row JSON5) the parse is `value = ...`, its depth check after the try
    for part in ("text = _json_text(path)", "value = json.loads(text, object_pairs_hook=_one_name_each)",
                 "except json.JSONDecodeError as exc:", "except _NameTwice:", "_name_twice(text)",
                 "raise json.JSONDecodeError(f'{path}: duplicate name {_shown(name)} in one object', text, pos) "
                 "from None"):  # from v1.1183 (row SHOWN13)
        assert body.count(part) == 1, part


def test_the_hook_builds_the_dict_of_its_pairs_and_raises_a_private_error():
    from model_routing.tasks import _NameTwice, _one_name_each
    assert _one_name_each([("b", 1), ("a", 2)]) == {"b": 1, "a": 2}
    assert list(_one_name_each([("b", 1), ("a", 2)])) == ["b", "a"]
    with pytest.raises(_NameTwice):
        _one_name_each([("a", 1), ("a", 1)])
    assert issubclass(_NameTwice, Exception) and not issubclass(_NameTwice, ValueError)  # no reader catches it


def test_name_twice_decodes_each_name_by_json_loads_and_the_four_stay_private():
    tree, found = tasks_functions()
    calls = [ast.unparse(n.func) for n in ast.walk(found["_name_twice"]) if isinstance(n, ast.Call)]
    assert calls.count("json.loads") == 1
    every = [ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)]
    assert every.count("json.loads") == 2  # the parse in _json_value and a name's decode here
    for name in ("_json_value", "_one_name_each", "_name_twice", "_NameTwice"):
        assert name in found and name not in model_routing.__all__
    assert len(model_routing.__all__) == 93


# --- the spec lines ---------------------------------------------------------------------------------------------

RESTATED = (
    ("  - Not in this version: a name given twice in one object (row JSON1) and a text nested deeper ",
     " each of which `_json_value` reads as v1.976's six read it.",
     " From v1.979 a name given twice is refused naming the file and the name, by v1.979 below " + MARK + "."
     + " From v1.1056 a text nested deeper than the decoder reads is refused naming the file, by v1.1056 below "
     "(restated at v1.1056, row JSON3)."),  # from v1.1056 (row JSON3), v1.1056's sentence follows v1.979's
    ("  - Code: `_json_value` (model_routing/tasks.py, beside `_json_text`, not in `__all__`) holds the one ",
     " the other four modules importing it from tasks.py in place of `_json_text`.",
     " From v1.979 that `json.loads` passes `object_pairs_hook=_one_name_each`, and `_name_twice` beside it "
     "decodes a name by a second, by v1.979 below " + MARK + "."),
)


def four_eight():
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index("\n### 4.8 "):design.index("\n## 5. Routing")].split("\n")


def test_the_two_restated_sentences_and_their_marks():
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 2
    lines = four_eight()
    for start, end, text in RESTATED:
        found = [x for x in lines if x.startswith(start)]
        assert len(found) == 1 and found[0].endswith(end + text), start
        assert text.isascii() and not any(d in text for d in NO_DASH) and text.count(MARK) == 1
    assert "\n".join(lines).count(MARK) == 2


def test_design_4_8_holds_v1_979_before_v1_983():
    # named test_design_4_8_ends_with_v1_979 until v1.983 (row JSON2), whose bullet follows it
    lines = four_eight()
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.979 a name given twice in one object of a file read whole (row JSON1, ")]
    assert len(head) == 1
    head = head[0]
    n = next(i for i, x in enumerate(lines[head + 1:]) if not x.startswith("  - "))  # from v1.983
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:head + 1 + n]]
    assert subs == ["Read", "Type", "Which name", "Order", "Messages", "Unchanged", "Stated limits",
                    "Restated in place", "Code", "Tests (tests/test_json_names_once_v1_979.py)"]
    assert lines[head + 1 + len(subs)].startswith("- v1.983 a byte order mark at the start of a file read whole ")  # from v1.983
    assert lines[head - 1].startswith("  - Tests (tests/test_design_not_json_named_v1_978.py): ")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    for word in ("(row JSON1, SCOUT iter 920; 4.8 v1.977)", "`\"bar\": 0.85` and then `\"bar\": 0.10`",
                 "https://docs.python.org/3/library/json.html", "https://www.rfc-editor.org/rfc/rfc8259",
                 "SHOULD be unique", "`object_pairs_hook`, `_one_name_each`", "`\"b\\u0061r\"`",
                 "`<path>: duplicate name <name> in one object`", "research/per_item_delegation.py",
                 "`<path>: duplicate name 'a' in one object: line 1 column 10 (char 9)`",
                 "it names `'a'` at char 9", "line 1 column 18 (char 17)", "names `'b'` at char 15",
                 "`error: FILE: duplicate name 'a' in one object: line 1 column 10 (char 9)`", "(10 v1.599)",
                 "keeps its 93 names", "row JSON3", "marked restated at v1.979, row JSON1",
                 "`json.loads(text, object_pairs_hook=_one_name_each)`", "`_NameTwice`", "`_name_twice(text)`"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body and MARK not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


def test_the_spec_examples_are_what_the_code_gives():
    assert error('{"a": 1, "a": 2}') == ("a", 9)
    assert error('{"a": 1, "a": {"b": 1, "b": 2}}') == ("a", 9)
    assert error('{"a": 1, "a": 2, ,}') == ("not JSON: Expecting property name enclosed in double quotes", 17)
    assert error('{"a": {"b": 1, "b": 2}, ,}') == ("b", 15)


LINE = (
    "- v1.979 (2026-12-15): spec, code and tests (4.8, row JSON1). The seven readers of a whole JSON file refuse an "
    "object that holds a name twice, at any depth, as `<path>: duplicate name '<name>' in one object` with the line, "
    "column and char of its second time, a `json.JSONDecodeError`, where v1.978 read the name's last value, so a bar "
    "or a price given twice changed a pick with no error. A file that holds each name once reads as at v1.978, so no "
    "README transcript or evidence file changes.")
CLAUSE = (
    "v1.979, spec, code and tests: the seven readers of a whole JSON file refuse an object that holds a name twice, "
    "at any depth, as `<path>: duplicate name '<name>' in one object` and the place of its second time, still a "
    "`json.JSONDecodeError`, where v1.978 read the name's last value, so a bar or a price given twice changed a pick "
    "with no error (row JSON1)")


def test_the_changelog_holds_v1_979_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_979_and_the_status_line_leads_with_it until v1.980 (row LOG7),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_979_and_its_clause_comes_second_in_the_status_line until v1.983 (row JSON2),
    # whose clause pushed v1.978's off, so v1.979's was the line's last, and
    # test_the_changelog_holds_v1_979_and_its_clause_ends_the_status_line until v1.984 (row TASK1), whose clause
    # pushed v1.979's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-226] == LINE
    assert changelog[-227].startswith("- v1.978 (2026-12-15): ")
    assert sum(x.startswith("- v1.979 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.979, " not in status and "(row JSON1)" not in status and CLAUSE not in status  # from v1.984
    assert "; v1.974, " not in status and "(row LOG6l)" not in status  # v1.979's clause pushed v1.974's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
