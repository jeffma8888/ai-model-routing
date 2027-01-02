"""DESIGN 4.8 v1.975 (row LOG6o, 4.8 v1.974's stated limits): the other files read whole as JSON name their file.

To v1.974 `load_tasks`, `Registry.load`, `Priors.load`, `Stats.load`, `load_budgets` and the CLI's `--policy` reader
each read their file with `read_text(encoding="utf-8")`, so a gzip-compressed file, or any byte that is no UTF-8,
raised the decoder's `UnicodeDecodeError`, and every command that reads such a file exited 2 with its message, which
names no file. From v1.975 each parses the text v1.974's `_json_text` returns, so such a byte is refused as
`<path>: not UTF-8: byte 0x<hh> at offset <k>`; a UTF-8 file, its line ends read as `read_text` read them, reads as
at v1.974, and one that is no JSON still raises the decoder's `json.JSONDecodeError`, naming no file (checked here).

From v1.976 (row PRICE3) v1.976's CHANGELOG line follows v1.975's, its Status clause leading, so the test that read
v1.975's as last and leading says it comes second.

From v1.977 (row LOG6q) a file that is no JSON is refused as `<path>: not JSON: <the error>`, still a
`json.JSONDecodeError`, so the two tests that checked it named no file check that it names it; each reader
calls `_json_value(path)`, which parses `json.loads(_json_text(path))`, and the other modules import it in place
of `_json_text`; v1.977's bullet follows v1.975's in 4.8, and four of v1.975's sub-bullets gain a sentence
marked restated at v1.977, so the spec test that read v1.975's as 4.8's last reads it before v1.977's and counts
its words without those sentences.

From v1.978 (row LOG6s) v1.975's Tests sub-bullet gains a sentence marked restated at v1.978, so the spec test counts
it apart too.

From v1.979 (row JSON1) `_json_value` parses `json.loads(text, object_pairs_hook=_one_name_each)` of
`text = _json_text(path)`, so the code test reads those; v1.979's Status clause pushes v1.974's off, so the test
that read v1.975's clause before v1.974's says it is the line's last.

From v1.980 (row LOG7) v1.980's Status clause pushes v1.975's off, so the Status test checks that it has left
the line.

From v1.983 (row JSON2) `_json_text` drops a byte order mark at the text's start, so the no-JSON test's mark case
puts the mark before a text that is no JSON and gives its plain twin's error; v1.975's Line ends and Tests each
gain a sentence marked restated at v1.983, so the spec test counts them apart.
"""

import ast
import gzip
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import DATA_DIR, Priors, Registry, Stats, load_budgets, load_tasks
from model_routing.cli import _load_policy
from test_cli_gzip_outcomes_v1_968 import run

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PKG = ROOT / "model_routing"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.975, row LOG6o)"
NAMES = ("load_tasks", "Registry.load", "Priors.load", "Stats.load", "load_budgets", "_load_policy")
READ = {"load_tasks": load_tasks, "Registry.load": Registry.load, "Priors.load": Priors.load,
        "Stats.load": Stats.load, "load_budgets": load_budgets, "_load_policy": _load_policy}
PAD = b'{"note": "' + b"a" * 20000


def refused(name, path):
    with pytest.raises(ValueError) as caught:
        READ[name](path)
    assert type(caught.value) is ValueError  # no longer the decoder's UnicodeDecodeError
    return str(caught.value)


# --- the read ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("data, byte, offset", [
    (gzip.compress(b'{"x": []}', mtime=0), 0x8B, 1),
    (b'{"x": [], "note": "\xff"}', 0xFF, 19),
    (PAD + b'\xe9"}', 0xE9, 20010),
    (b'{"x": []}' + b"\xe2\x82", 0xE2, 9),
    (b"\x1f\x8b", 0x8B, 1),
], ids=["gzip", "0xff", "late", "cut-character", "gzip-start-alone"])
def test_a_byte_that_is_no_utf_8_is_refused_naming_the_file_the_byte_and_its_offset(tmp_path, name, data, byte,
                                                                                      offset):
    path = tmp_path / "file.json"
    path.write_bytes(data)
    assert data[offset] == byte
    assert refused(name, path) == f"{path}: not UTF-8: byte 0x{byte:02x} at offset {offset}"


@pytest.mark.parametrize("name", NAMES)
def test_the_path_is_named_as_the_caller_gave_it(tmp_path, monkeypatch, name):
    (tmp_path / "f.json").write_bytes(gzip.compress(b"{}", mtime=0))
    monkeypatch.chdir(tmp_path)
    assert refused(name, "f.json") == "f.json: not UTF-8: byte 0x8b at offset 1"


def v1_974_error(path):
    """The error v1.974's read gave on a file that is no JSON: ``read_text`` and ``json.loads``."""
    try:
        json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return str(exc)
    raise AssertionError("expected no JSON")


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("data", [
    b'{"x": ,}', b'{\r\n  "x": [\r\n  ,\r\n]}', b'{\r  "x": [\r  ,\r]}', b'{\n\r\n\r "x": y}',
    b'\xef\xbb\xbf{"x": ,}',  # from v1.983 (row JSON2) the mark before a text that is no JSON
], ids=["plain", "crlf", "cr", "mixed", "byte-order-mark"])
def test_a_file_that_is_no_json_raises_the_decoders_error_naming_the_file(tmp_path, name, data):
    # named test_a_file_that_is_no_json_still_raises_the_decoders_error_naming_no_file until v1.977 (row LOG6q)
    path = tmp_path / "file.json"
    path.write_bytes(data)
    twin = tmp_path / "twin.json"  # from v1.983 (row JSON2) the mark is read past: the plain twin's error
    twin.write_bytes(data[3:] if data.startswith(b"\xef\xbb\xbf") else data)
    expected = v1_974_error(twin)
    with pytest.raises(json.JSONDecodeError) as caught:
        READ[name](path)
    assert str(caught.value) == f"{path}: not JSON: {expected}"  # from v1.977 (row LOG6q)
    assert str(path) not in expected and "file.json" not in expected  # the decoder's own message names no file
    if data == b'{"x": ,}':
        assert expected == "Expecting value: line 1 column 7 (char 6)"
    elif data.startswith(b"\xef\xbb\xbf"):
        assert expected == "Expecting value: line 1 column 7 (char 6)"  # from v1.983 (row JSON2)
    else:
        assert " line 3 " in expected or " line 4 " in expected  # the line ends counted as read_text read them


NOTE = "caf\u00e9 \u2192 \u6d4b"


def bundled(name):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def plain(name):
    """A file each reader takes, as a JSON object, and the view of what it reads that two reads compare by.

    `NOTE` sits in a field the reader keeps, so a wrong decoding shows in the view: the first task's name, the
    first model row's alias, a priors category's name, a stats row's task, a budget's name and the policy's name
    (review iter-918 should-fix 1: in a top-level key four of the six ignore, a latin-1 decode passed for those four).
    """
    if name == "load_tasks":
        obj = bundled("example_tasks.json")
        obj["tasks"] = [{**obj["tasks"][0], "name": NOTE}] + obj["tasks"][1:]
    elif name == "Registry.load":
        obj = bundled("models.json")
        obj["models"] = [{**obj["models"][0], "aliases": {"gateway": NOTE}}] + obj["models"][1:]
    elif name == "Priors.load":
        obj = bundled("priors.json")
        obj["categories"] = {**obj["categories"], NOTE: obj["categories"]["code"]}
    elif name == "Stats.load":
        obj = {"stats": [{"task": NOTE, "model": "a/m", "successes": 3, "trials": 4}]}
    elif name == "load_budgets":
        obj = {"budgets": [{"name": NOTE, "limit_usd": 1.0, "mode": "warn"}]}
    else:
        obj = {"name": NOTE, "region": "eu"}
    view = {"Registry.load": lambda r: r.models, "Priors.load": lambda p: p.categories,
            "Stats.load": vars}.get(name, lambda x: x)
    return obj, view


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("end", ["\n", "\r\n", "\r"])
def test_a_utf_8_file_reads_as_its_plain_twin(tmp_path, name, end):
    obj, view = plain(name)
    path = tmp_path / "file.json"
    path.write_bytes(json.dumps(obj, indent=2, ensure_ascii=False).replace("\n", end).encode("utf-8"))
    twin = tmp_path / "twin.json"
    twin.write_text(json.dumps(obj), encoding="utf-8")
    assert not path.read_bytes().isascii() and twin.read_bytes().isascii()
    read = view(READ[name](path))
    assert NOTE in repr(read)  # the text is in what the reader keeps, decoded
    assert read == view(READ[name](twin))


@pytest.mark.parametrize("name", NAMES)
def test_a_missing_file_raises_file_not_found(tmp_path, name):
    with pytest.raises(FileNotFoundError):
        READ[name](tmp_path / "missing.json")


# --- a command per reader ---------------------------------------------------------------------------------------

def command(tmp_path, name, path):
    select = ["select", "faithfulness_judge", "--stats", str(tmp_path / "none.json")]
    return {"load_tasks": select + ["--tasks", str(path)], "Registry.load": select + ["--registry", str(path)],
            "Priors.load": select + ["--priors", str(path)],
            "Stats.load": ["select", "faithfulness_judge", "--stats", str(path)],
            "load_budgets": ["demo", "--out", str(tmp_path / "out"), "--budgets", str(path)],
            "_load_policy": select + ["--policy", str(path)]}[name]


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("data, byte, offset", [(gzip.compress(b"{}", mtime=0), 0x8B, 1), (b'{"x": "\xff"}', 0xFF, 7)],
                         ids=["gzip", "0xff"])
def test_each_command_prints_the_refusal_on_one_error_line_and_writes_nothing(tmp_path, name, data, byte, offset):
    path = tmp_path / "file.json"
    path.write_bytes(data)
    before = sorted(p.name for p in tmp_path.iterdir())
    assert run(command(tmp_path, name, path)) == (2, "", f"error: {path}: not UTF-8: byte 0x{byte:02x} at offset {offset}\n")
    assert sorted(p.name for p in tmp_path.iterdir()) == before and path.read_bytes() == data


@pytest.mark.parametrize("name", NAMES)
def test_each_command_on_a_file_that_is_no_json_names_the_file(tmp_path, name):
    # named test_each_command_on_a_file_that_is_no_json_prints_the_decoders_message_alone until v1.977 (row LOG6q)
    path = tmp_path / "file.json"
    path.write_bytes(b'{"x": ,}')
    assert run(command(tmp_path, name, path)) == (
        2, "", f"error: {path}: not JSON: Expecting value: line 1 column 7 (char 6)\n")  # from v1.977 (row LOG6q)


# --- the code ---------------------------------------------------------------------------------------------------

WHERE = {"load_tasks": ("tasks.py", None), "Registry.load": ("registry.py", "Registry"),
         "Priors.load": ("priors.py", "Priors"), "Stats.load": ("stats.py", "Stats"),
         "load_budgets": ("budget.py", None), "_load_policy": ("cli.py", None)}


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


@pytest.mark.parametrize("name", NAMES)
def test_each_reader_parses_the_text_json_text_returns(name):
    calls = [ast.unparse(n) for n in ast.walk(function(name)) if isinstance(n, ast.Call)]
    assert "_json_value(path)" in calls  # from v1.977 (row LOG6q), which parses json.loads(_json_text(path))
    value = [n for n in tree("tasks.py").body if isinstance(n, ast.FunctionDef) and n.name == "_json_value"]
    parsed = [ast.unparse(n) for n in ast.walk(value[0]) if isinstance(n, (ast.Call, ast.Assign))]
    assert "text = _json_text(path)" in parsed  # from v1.979 (row JSON1), where the parse was
    assert "json.loads(text, object_pairs_hook=_one_name_each)" in parsed  # json.loads(_json_text(path))
    assert not any("read_text" in c or "read_bytes" in c for c in calls)


@pytest.mark.parametrize("module", ["registry.py", "priors.py", "stats.py", "budget.py", "cli.py"])
def test_the_other_modules_import_their_parse_from_tasks(module):
    # named test_the_other_modules_import_json_text_from_tasks until v1.977 (row LOG6q), whose _json_value they import
    imports = [n for n in tree(module).body if isinstance(n, ast.ImportFrom) and n.level == 1 and n.module == "tasks"]
    assert len(imports) == 1 and "_json_value" in [a.name for a in imports[0].names]  # _json_text to v1.976
    mod = __import__("model_routing." + module[:-3], fromlist=["_json_value"])
    assert mod._json_value is model_routing.tasks._json_value


def test_tasks_imports_no_module_of_the_package_and_json_text_stays_private():
    assert not [n for n in ast.walk(tree("tasks.py")) if isinstance(n, ast.ImportFrom) and n.level]
    assert "_json_text" not in model_routing.__all__ and len(model_routing.__all__) == 93


# --- the spec lines ---------------------------------------------------------------------------------------------

SIX = "`load_tasks`, `Registry.load`, `Priors.load`, `Stats.load`, `load_budgets` and the CLI's `--policy` reader"


MARK_977 = "(restated at v1.977, row LOG6q)"
R977 = (  # from v1.977 (row LOG6q): the four sentences v1.977 adds to v1.975's sub-bullets
    " From v1.977 that error names the file, as `<path>: not JSON: <the error>`, by v1.977 below " + MARK_977 + ".",
    " From v1.977 each of the six names the file, by v1.977 below " + MARK_977 + ".",
    " From v1.977 each of them names it, by v1.977 below " + MARK_977 + ".",
    " From v1.977 each calls `_json_value(path)` there instead, by v1.977 below " + MARK_977 + ".",
)


R978 = (" From v1.977 its no-JSON tests give `<path>: not JSON: ` and that error, and its code tests read the "
        "parse in `_json_value`, by v1.977's Tests below (restated at v1.978, row LOG6s).")  # from v1.978


R983_B = (" From v1.983 `_json_text` drops the mark before the parse, so each of the six reads such a file as "
          "its plain twin, by v1.983 below (restated at v1.983, row JSON2).")  # from v1.983 (row JSON2)
R983_T = (" From v1.983 its byte order mark case puts the mark before a text that is no JSON and gives its "
          "plain twin's message, by v1.983 below (restated at v1.983, row JSON2).")  # from v1.983 (row JSON2)


def bullet():
    design = DESIGN.read_text(encoding="utf-8")
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. Routing")]
    lines = four.split("\n")
    head = [i for i, x in enumerate(lines) if x.startswith("- v1.975 the other files read whole as JSON that are no "
                                                           "UTF-8 text (row LOG6o, ")]
    assert len(head) == 1
    return lines, head[0]


def test_design_4_8_holds_v1_975_before_v1_977():
    # named test_design_4_8_ends_with_v1_975 until v1.977 (row LOG6q), whose bullet follows it
    lines, head = bullet()
    n = next(i for i, x in enumerate(lines[head + 1:]) if not x.startswith("  - "))  # from v1.977
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:head + 1 + n]]
    assert subs == ["Read", "Messages", "Line ends", "No JSON, checked", "Type", "Unchanged", "Stated limits",
                    "Restated in place", "Code", "Tests (tests/test_json_files_not_utf8_v1_975.py)"]
    assert lines[head + 1 + len(subs)].startswith("- v1.977 a file read whole that is no JSON ")  # from v1.977
    assert lines[head - 1].startswith("  - Tests (tests/test_workflows_not_utf8_v1_974.py): ")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    for sentence in R977:  # from v1.977 (row LOG6q), counted apart
        assert body.count(sentence) == 1, sentence
        body = body.replace(sentence, "")
    assert body.count(R978) == 1 and lines[head + len(subs)].endswith(R978 + R983_T)  # from v1.978 (row LOG6s), apart
    body = body.replace(R978, "")
    for sentence in (R983_B, R983_T):  # from v1.983 (row JSON2), counted apart
        assert body.count(sentence) == 1, sentence
        body = body.replace(sentence, "")
    for word in ("(row LOG6o, 4.8 v1.974's stated limits; 4.1, 4.2, 4.3, 4.4, 4.6, 10 v1.625)",
                 "`'utf-8' codec can't decode byte 0x8b in position 1: invalid start byte` for a gzip file",
                 "the text v1.974's `_json_text` returns", "`<path>: not UTF-8: byte 0x<hh> at offset <k>`, as",
                 "`<path>: not UTF-8: byte 0x8b at offset 1`", "refused, not decompressed",
                 "`error: <path>: not UTF-8: byte 0x<hh> at offset <k>`", "(10 v1.599), so no file is written",
                 "`\\r\\n` and `\\r` are read as `\\n`", "`Unexpected UTF-8 BOM (decode using utf-8-sig)`",
                 "still raises `json.JSONDecodeError`", "`error: Expecting value: line 1 column 7 (char 6)`",
                 "`<path>: not JSON: <the error>` (4.8 v1.709)", "no longer its subclass `UnicodeDecodeError`",
                 "`FileNotFoundError`", "keeps its 93 names", "row LOG6q", "every reader in the package",
                 "`json.loads(_json_text(path))`", "so no import cycle is made", MARK[1:-1].split(", ")[0]):
        assert body.count(word) == 1, word
    assert body.count(SIX) == 1 and body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


R_LIMITS = " From v1.975 each of them names the file too, by v1.975 below " + MARK + "."


def test_the_restated_sentence_and_its_mark():
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count(MARK) == 1
    found = [x for x in design.split("\n") if x.startswith("  - Stated limits: the other files read whole as JSON, ")]
    assert len(found) == 1
    assert found[0].endswith(" on a byte that is no UTF-8, naming no file, row LOG6o." + R_LIMITS)
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. Routing")]
    assert four.count(MARK) == 1 and R_LIMITS.isascii() and not any(d in R_LIMITS for d in NO_DASH)


LINE = (
    "- v1.975 (2026-12-15): spec, code and tests (4.8, row LOG6o, 4.8 v1.974's stated limits). " + SIX
    + " refuse a byte that is no UTF-8 as `<path>: not UTF-8: byte 0x<hh> at offset <k>`, so every command that "
    "reads such a file names it, a gzip-compressed one included, where v1.974 gave the decoder's message, naming no "
    "file. A UTF-8 file reads as at v1.974, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.975, spec, code and tests: " + SIX + " refuse a file that is no UTF-8 text, a gzip-compressed one included, "
    "as `<path>: not UTF-8: byte 0x<hh> at offset <k>`, by v1.974's read, where v1.974 gave the decoder's message, "
    "which names no file (row LOG6o)")


def test_the_changelog_holds_v1_975_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_975_and_the_status_line_leads_with_it until v1.976 (row PRICE3),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_975_and_its_clause_comes_second_in_the_status_line until v1.979 (row JSON1),
    # whose clause pushed v1.974's off, so v1.975's was the line's last, and
    # test_the_changelog_holds_v1_975_and_its_clause_ends_the_status_line until v1.980 (row LOG7), whose clause
    # pushed v1.975's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-228] == LINE
    assert changelog[-229].startswith("- v1.974 (2026-12-15): ")
    assert sum(x.startswith("- v1.975 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert "; v1.975, " not in status and "(row LOG6o)" not in status and CLAUSE not in status  # from v1.980
    assert "; v1.970, " not in status and "(row LOG6b)" not in status  # v1.975's clause pushed v1.970's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
