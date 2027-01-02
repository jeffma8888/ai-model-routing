"""DESIGN 4.8 v1.977 (row LOG6q, 4.8 v1.975's stated limits): a file read whole that is no JSON is named.

To v1.976 `load_tasks`, `Registry.load`, `Priors.load`, `Stats.load`, `load_budgets` and the CLI's `--policy` reader
let the decoder's `json.JSONDecodeError` reach their caller as it stood, so a command on such a file printed the
decoder's message alone, naming no file, while `load_workflows` named it as `<path>: not JSON: <the error>`. From
v1.977 the seven readers parse by one function, `_json_value`, whose error is still a `json.JSONDecodeError`, its
text `<path>: not JSON: <the error>`, its line, column and char the decoder's.

From v1.978 (row LOG6s) v1.978's CHANGELOG line follows v1.977's, its Status clause leading, and its bullet follows
v1.977's in 4.8, whose Tests gain a sentence marked restated at v1.978, so the Status test says v1.977's clause
comes second and the spec test reads v1.977's bullet before v1.978's, counting that sentence apart. The JSON-file
test compares a read with the one v1.976's parse gives, where it compared two reads of one file (review iter-922
nit 4).

From v1.979 (row JSON1) v1.977's Not in this version and Code each gain a sentence marked restated at v1.979, so
the spec test counts them apart, and `_json_value` parses `json.loads(text, object_pairs_hook=_one_name_each)`
of `text = _json_text(path)`, with a second `json.loads` in `_name_twice`, so the code test reads those.

From v1.981 (row LOG8) v1.981's Status clause pushes v1.976's off, so the test that read v1.977's clause before
v1.976's says it is the line's last.

From v1.982 (row LOG8a) v1.982's Status clause pushes v1.977's off, so the Status test checks that it has left
the line.

From v1.983 (row JSON2) `_json_text` drops a byte order mark at the text's start, so the no-JSON test's mark case
puts the mark before a text that is no JSON and gives its plain twin's error; v1.977's Byte order mark and Tests
and v1.975's Line ends each gain a sentence marked restated at v1.983, so the spec tests count them apart.

From v1.1056 (row JSON3) v1.977's Not in this version gains a sentence marked restated at v1.1056, after v1.979's,
so the spec test reads it with v1.979's.
"""

import ast
import importlib
import json
import pickle
from pathlib import Path

import pytest

import model_routing
from model_routing import Priors, Registry, Stats, load_budgets, load_tasks, load_workflows
from model_routing.cli import _load_policy
from model_routing.tasks import _json_text
from test_cli_gzip_outcomes_v1_968 import run
from test_json_files_not_utf8_v1_975 import NOTE, command, plain
from test_workflows_not_utf8_v1_974 import ONE, commands

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PKG = ROOT / "model_routing"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.977, row LOG6q)"
NAMES = ("load_tasks", "load_workflows", "Registry.load", "Priors.load", "Stats.load", "load_budgets",
         "_load_policy")
READ = {"load_tasks": load_tasks, "load_workflows": load_workflows, "Registry.load": Registry.load,
        "Priors.load": Priors.load, "Stats.load": Stats.load, "load_budgets": load_budgets,
        "_load_policy": _load_policy}


def decoder_error(path):
    """The decoder's own error on the file, its line ends read as ``read_text`` reads them (v1.974)."""
    try:
        json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return exc
    raise AssertionError("expected no JSON")


def refused(name, path):
    with pytest.raises(json.JSONDecodeError) as caught:
        READ[name](path)
    assert type(caught.value) is json.JSONDecodeError
    return caught.value


# --- the read ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("data", [
    b'{"x": ,}', b'{\r\n  "x": [\r\n  ,\r\n]}', b'{\r  "x": [\r  ,\r]}', b'{\n\r\n\r "x": y}',
    b'\xef\xbb\xbf{"x": ,}', b"", b"   \n", b'{"x": []} {}', b'{"x": [1, 2', b"not json",  # v1.983: a mark, no JSON
    '{"note": "caf\u00e9", "x": ,}'.encode("utf-8"),
], ids=["plain", "crlf", "cr", "mixed", "byte-order-mark", "empty", "blank", "extra-data", "cut", "word",
        "non-ascii"])
def test_a_file_that_is_no_json_is_refused_naming_the_file(tmp_path, name, data):
    path = tmp_path / "file.json"
    path.write_bytes(data)
    twin = tmp_path / "twin.json"  # from v1.983 (row JSON2) the mark is read past: the plain twin's error
    twin.write_bytes(data[3:] if data.startswith(b"\xef\xbb\xbf") else data)
    want = decoder_error(twin)
    got = refused(name, path)
    assert str(got) == f"{path}: not JSON: {want}"
    assert got.msg == f"{path}: not JSON: {want.msg}"
    assert (got.lineno, got.colno, got.pos, got.doc) == (want.lineno, want.colno, want.pos, want.doc)
    assert got.__cause__ is None and got.__suppress_context__  # raised from None
    if data == b'{"x": ,}':
        assert str(got) == f"{path}: not JSON: Expecting value: line 1 column 7 (char 6)"
    elif data.startswith(b"\xef\xbb\xbf"):
        assert str(got) == f"{path}: not JSON: Expecting value: line 1 column 7 (char 6)"  # from v1.983 (row JSON2)
    elif b"\r" in data:
        assert " line 3 " in str(got) or " line 4 " in str(got)  # the line ends counted as read_text reads them


@pytest.mark.parametrize("name", NAMES)
def test_the_path_is_named_as_the_caller_gave_it(tmp_path, monkeypatch, name):
    (tmp_path / "f.json").write_bytes(b'{"x": ,}')
    monkeypatch.chdir(tmp_path)
    assert str(refused(name, "f.json")) == "f.json: not JSON: Expecting value: line 1 column 7 (char 6)"
    assert str(refused(name, Path("f.json"))) == "f.json: not JSON: Expecting value: line 1 column 7 (char 6)"


@pytest.mark.parametrize("name", NAMES)
def test_the_error_is_caught_as_a_value_error_and_survives_pickling(tmp_path, name):
    path = tmp_path / "file.json"
    path.write_bytes(b'{"x": ,}')
    try:
        READ[name](path)
    except ValueError as exc:
        caught = exc
    else:
        raise AssertionError("expected an error")
    again = pickle.loads(pickle.dumps(caught))
    assert type(again) is json.JSONDecodeError and str(again) == str(caught) and again.pos == caught.pos == 6


@pytest.mark.parametrize("name", NAMES)
def test_a_byte_that_is_no_utf_8_is_still_refused_before_the_parse(tmp_path, name):
    path = tmp_path / "file.json"
    path.write_bytes(b'{"x": ,"\xff"}')
    with pytest.raises(ValueError) as caught:
        READ[name](path)
    assert type(caught.value) is ValueError
    assert str(caught.value) == f"{path}: not UTF-8: byte 0xff at offset 8"


@pytest.mark.parametrize("name", NAMES)
def v1_976_parse(path):
    """The parse the six readers made to v1.976, ``json.loads(_json_text(path))`` (4.8 v1.975's Code)."""
    return json.loads(_json_text(path))


PARSERS = ("tasks", "registry", "priors", "stats", "budget", "cli")  # the modules whose readers call _json_value


@pytest.mark.parametrize("name", NAMES)
def test_a_json_file_reads_as_before(tmp_path, monkeypatch, name):
    # from v1.978 (row LOG6s, review iter-922 nit 4) the read is compared with the one v1.976's parse gives, where
    # it was compared with a second read of the same file, which checked only that the file reads
    if name == "load_workflows":
        obj, view, kept = ONE, (lambda w: {k: vars(v) for k, v in w.items()}), "'a', 'b'"
    else:
        (obj, view), kept = plain(name), NOTE
    path = tmp_path / "file.json"
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_bytes(b'{"x": ,}')
    read = view(READ[name](path))
    for module in PARSERS:
        monkeypatch.setattr(importlib.import_module("model_routing." + module), "_json_value", v1_976_parse)
    with pytest.raises(json.JSONDecodeError) as caught:  # the reader parses by v1.976's parse now: no file named
        READ[name](bad)
    assert str(caught.value) == "Expecting value: line 1 column 7 (char 6)"
    before = view(READ[name](path))
    assert read and read == before and kept in repr(read)


@pytest.mark.parametrize("name", NAMES)
def test_a_missing_file_raises_file_not_found(tmp_path, name):
    with pytest.raises(FileNotFoundError):
        READ[name](tmp_path / "missing.json")


# --- a command per reader ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", [n for n in NAMES if n != "load_workflows"])
def test_each_command_names_the_file_on_one_error_line_and_writes_nothing(tmp_path, name):
    path = tmp_path / "file.json"
    path.write_bytes(b'{"x": ,}')
    before = sorted(p.name for p in tmp_path.iterdir())
    assert run(command(tmp_path, name, path)) == (
        2, "", f"error: {path}: not JSON: Expecting value: line 1 column 7 (char 6)\n")
    assert sorted(p.name for p in tmp_path.iterdir()) == before


@pytest.mark.parametrize("which", ["calibrate", "select-workflow", "promote"])
def test_each_workflows_command_prints_v1_976_s_line(tmp_path, which):
    workflows = tmp_path / "workflows.json"
    workflows.write_bytes(b'{"x": ,}')
    args = commands(tmp_path, workflows)[which]
    assert run(args) == (2, "", f"error: {workflows}: not JSON: Expecting value: line 1 column 7 (char 6)\n")


# --- the code ---------------------------------------------------------------------------------------------------

WHERE = {"load_tasks": ("tasks.py", None), "load_workflows": ("tasks.py", None),
         "Registry.load": ("registry.py", "Registry"), "Priors.load": ("priors.py", "Priors"),
         "Stats.load": ("stats.py", "Stats"), "load_budgets": ("budget.py", None), "_load_policy": ("cli.py", None)}


def tree(module):
    return ast.parse((PKG / module).read_text(encoding="utf-8"))


def function(name):
    module, cls = WHERE[name]
    body = tree(module).body
    if cls is not None:
        body = [n for n in body if isinstance(n, ast.ClassDef) and n.name == cls][0].body
    found = [n for n in body if isinstance(n, ast.FunctionDef) and n.name == name.split(".")[-1]]
    assert len(found) == 1, name
    return found[0]


def test_json_value_holds_the_one_parse_and_its_handling():
    found = [n for n in tree("tasks.py").body if isinstance(n, ast.FunctionDef) and n.name == "_json_value"]
    assert len(found) == 1
    body = ast.unparse(found[0])
    # from v1.979 (row JSON1) the parse is json.loads(text, object_pairs_hook=_one_name_each) of
    # text = _json_text(path), where it was json.loads(_json_text(path))
    for part in ("text = _json_text(path)", "json.loads(text, object_pairs_hook=_one_name_each)",
                 "except json.JSONDecodeError as exc:",
                 "raise json.JSONDecodeError(f'{path}: not JSON: {exc.msg}', exc.doc, exc.pos) from None"):
        assert body.count(part) == 1, part
    calls = [ast.unparse(n.func) for n in ast.walk(tree("tasks.py")) if isinstance(n, ast.Call)]
    assert calls.count("json.loads") == 2  # from v1.979 (row JSON1): the parse, and a name's decode in _name_twice


@pytest.mark.parametrize("name", NAMES)
def test_each_reader_calls_json_value_and_parses_nothing_itself(name):
    calls = [ast.unparse(n) for n in ast.walk(function(name)) if isinstance(n, ast.Call)]
    assert calls.count("_json_value(path)") == 1
    assert not any(c.startswith(("json.loads(", "_json_text(")) or "read_text" in c or "read_bytes" in c
                   for c in calls)
    assert not [n for n in ast.walk(function(name)) if isinstance(n, ast.ExceptHandler)
                and "JSONDecodeError" in ast.unparse(n.type or ast.Constant(None))]


@pytest.mark.parametrize("module", ["registry.py", "priors.py", "stats.py", "budget.py", "cli.py"])
def test_the_other_modules_import_json_value_from_tasks_in_place_of_json_text(module):
    imports = [n for n in tree(module).body if isinstance(n, ast.ImportFrom) and n.level == 1 and n.module == "tasks"]
    assert len(imports) == 1
    names = [a.name for a in imports[0].names]
    assert "_json_value" in names and "_json_text" not in names
    mod = __import__("model_routing." + module[:-3], fromlist=["_json_value"])
    assert mod._json_value is model_routing.tasks._json_value


def test_json_value_stays_private():
    assert "_json_value" not in model_routing.__all__ and len(model_routing.__all__) == 93


# --- the spec lines ---------------------------------------------------------------------------------------------

SIX = "`load_tasks`, `Registry.load`, `Priors.load`, `Stats.load`, `load_budgets` and the CLI's `--policy` reader"


def four_eight():
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index("\n### 4.8 "):design.index("\n## 5. Routing")].split("\n")


MARK_978 = "(restated at v1.978, row LOG6s)"
R978 = (" It also holds a missing file, a byte that is no UTF-8 refused before the parse, the error caught as a "
        "`ValueError` and pickled, and the workflows commands' `error:` lines " + MARK_978 + ".")  # from v1.978


MARK_979 = "(restated at v1.979, row JSON1)"
R1056 = (" From v1.1056 a text nested deeper than the decoder reads is refused naming the file, by v1.1056 below "
         "(restated at v1.1056, row JSON3).")  # from v1.1056 (row JSON3)
R979 = {  # from v1.979 (row JSON1), each the last sentence of its sub-bullet
    "Not in this version": " From v1.979 a name given twice is refused naming the file and the name, by v1.979 "
                             "below " + MARK_979 + "." + R1056,  # from v1.1056 (row JSON3), v1.1056's sentence follows
    "Code": " From v1.979 that `json.loads` passes `object_pairs_hook=_one_name_each`, and `_name_twice` beside "
            "it decodes a name by a second, by v1.979 below " + MARK_979 + ".",
}


R983_B = (" From v1.983 `_json_text` drops the mark before the parse, so each of the six reads such a file as "
          "its plain twin, by v1.983 below (restated at v1.983, row JSON2).")  # from v1.983 (row JSON2)
R983_C = (" From v1.983 `_json_text` drops the mark, so each of the seven reads such a file as its plain twin, "
          "by v1.983 below (restated at v1.983, row JSON2).")  # from v1.983 (row JSON2)
R983_T = (" From v1.983 its byte order mark case puts the mark before a text that is no JSON and gives its "
          "plain twin's message, by v1.983 below (restated at v1.983, row JSON2).")  # from v1.983 (row JSON2)


def test_design_4_8_holds_v1_977_before_v1_978():
    # named test_design_4_8_ends_with_v1_977 until v1.978 (row LOG6s), whose bullet follows it
    lines = four_eight()
    head = [i for i, x in enumerate(lines) if x.startswith("- v1.977 a file read whole that is no JSON (row LOG6q, ")]
    assert len(head) == 1
    head = head[0]
    n = next(i for i, x in enumerate(lines[head + 1:]) if not x.startswith("  - "))  # from v1.978
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:head + 1 + n]]
    assert subs == ["Read", "Type", "Messages", "Byte order mark", "Unchanged", "Not in this version",
                    "Restated in place", "Code", "Tests (tests/test_json_files_not_json_v1_977.py)"]
    assert lines[head + 1 + len(subs)].startswith("- v1.978 spec sentences on a file that is no JSON ")  # from v1.978
    assert lines[head - 1].startswith("  - Tests (tests/test_json_files_not_utf8_v1_975.py): ")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    assert body.count(R978) == 1 and lines[head + len(subs)].endswith(R978 + R983_T)  # from v1.978 (row LOG6s), counted apart
    body = body.replace(R978, "")
    for sentence in (R983_C, R983_T):  # from v1.983 (row JSON2), counted apart
        assert body.count(sentence) == 1, sentence
        body = body.replace(sentence, "")
    for sub, sentence in R979.items():  # from v1.979 (row JSON1), counted apart
        line = lines[head + 1 + subs.index(sub)]
        assert line.endswith(sentence) and body.count(sentence) == 1 and sentence.isascii(), sub
        body = body.replace(sentence, "")
    for word in ("(row LOG6q, 4.8 v1.975's stated limits; 4.8 v1.709 and v1.974)",
                 "`error: Expecting value: line 1 column 7 (char 6)` for the file `{\"x\": ,}`",
                 "`_json_value(path)`, which parses the text v1.974's `_json_text` returns",
                 "`<path>: not JSON: Expecting value: line 1 column 7 (char 6)`",
                 "the type the six raised to v1.976", "research/per_item_delegation.py",
                 "`lineno`, `colno`, `pos` and `doc` are the decoder's", "a plain `ValueError` to v1.976",
                 "`error: FILE: not JSON: Expecting value: line 1 column 7 (char 6)`", "(10 v1.599)",
                 "`<path>: not JSON: Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)`",
                 "row JSON2", "row JSON1", "row JSON3", "`FileNotFoundError`", "keeps its 93 names",
                 "marked restated at v1.977, row LOG6q", "raising from None", "in place of `_json_text`"):
        assert body.count(word) == 1, word
    assert body.count(SIX) == 1 and body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


RESTATED = (
    ("  - Code: `load_workflows` (model_routing/tasks.py) parses the text `_json_text(path)` returns, ",
     " its `json.JSONDecodeError` handling is v1.973's, and `_json_text` is not in `__all__`.",
     " From v1.977 it calls `_json_value(path)`, which parses that text and holds that handling for the seven "
     "readers, by v1.977 below " + MARK + "."),
    ("  - Line ends: as v1.974's, `\\r\\n` and `\\r` are read as `\\n` before the parse, ",
     " raises the decoder's `Unexpected UTF-8 BOM (decode using utf-8-sig)` error, as at v1.974.",
     " From v1.977 that error names the file, as `<path>: not JSON: <the error>`, by v1.977 below " + MARK + "."
     + R983_B),  # from v1.983 (row JSON2), v1.983's sentence follows v1.977's
    ("  - No JSON, checked: a UTF-8 file that is no JSON still raises `json.JSONDecodeError` from each of the six, ",
     " where `load_workflows` names it as `<path>: not JSON: <the error>` (4.8 v1.709).",
     " From v1.977 each of the six names the file, by v1.977 below " + MARK + "."),
    ("  - Stated limits: a file that is no JSON names no file, from any of the six (No JSON, checked, above), ",
     " the others parse a log line, a response body or a model's output text.",
     " From v1.977 each of them names it, by v1.977 below " + MARK + "."),
    ("  - Code: `load_tasks` (model_routing/tasks.py), `Registry.load` (registry.py), `Priors.load` (priors.py), ",
     " so no import cycle is made; no other line of the six changes.",
     " From v1.977 each calls `_json_value(path)` there instead, by v1.977 below " + MARK + "."),
)


def test_the_five_restated_sentences_and_their_marks():
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count(MARK) == 5
    lines = four_eight()
    for start, end, text in RESTATED:
        found = [x for x in lines if x.startswith(start)]
        assert len(found) == 1 and found[0].endswith(end + text), start
        assert text.isascii() and not any(d in text for d in NO_DASH) and text.count(MARK) == 1
    assert "\n".join(lines).count(MARK) == 5


LINE = (
    "- v1.977 (2026-12-15): spec, code and tests (4.8, row LOG6q, 4.8 v1.975's stated limits). " + SIX
    + " refuse a file that is no JSON as `<path>: not JSON: <the error>`, `load_workflows`'s words, still a "
    "`json.JSONDecodeError`, so every command that reads such a file names it, where v1.976 gave the decoder's "
    "message alone. A JSON file reads as at v1.976, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.977, spec, code and tests: " + SIX + " refuse a file that is no JSON as `<path>: not JSON: <the error>`, "
    "`load_workflows`'s words, still a `json.JSONDecodeError`, and the seven readers parse by one function, where "
    "v1.976 gave the decoder's message, which names no file (row LOG6q)")


def test_the_changelog_holds_v1_977_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_977_and_the_status_line_leads_with_it until v1.978 (row LOG6s),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_977_and_its_clause_comes_second_in_the_status_line until v1.981 (row LOG8),
    # whose clause pushed v1.976's off, so v1.977's was the line's last, and
    # test_the_changelog_holds_v1_977_and_its_clause_ends_the_status_line until v1.982 (row LOG8a), whose clause
    # pushed v1.977's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-228] == LINE
    assert changelog[-229].startswith("- v1.976 (2026-12-15): ")
    assert sum(x.startswith("- v1.977 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.977, " not in status and "(row LOG6q)" not in status and CLAUSE not in status  # from v1.982
    assert "; v1.972, " not in status and "(row LOG6e)" not in status  # v1.977's clause pushed v1.972's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
