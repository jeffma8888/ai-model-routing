"""DESIGN 4.8 v1.974 (row LOG6l, row LOG6d's iter 912 note): a workflows file that is no UTF-8 text names its file.

To v1.973 `load_workflows` read its file with `read_text(encoding="utf-8")` and turned only `json.JSONDecodeError`
into a `ValueError` naming the file, so a gzip-compressed workflows file, or any byte that is no UTF-8, raised the
decoder's `UnicodeDecodeError`, and `calibrate --workflows`, `select-workflow` and `promote --workflow` exited 2 with
its message, which names no file. From v1.974 it decodes the file's bytes itself and refuses such a byte as
`<path>: not UTF-8: byte 0x<hh> at offset <k>`, the offset counted in the file; a UTF-8 file, its line ends read as
`read_text` read them, gives v1.973's workflows and messages.

From v1.975 (row LOG6o, 4.8 v1.974's stated limits) v1.975's bullet follows v1.974's in 4.8, and v1.974's
Stated limits gains a sentence marked restated at v1.975, so the spec test that read v1.974's as 4.8's last
reads it before v1.975's and counts the row LOG6o its mark adds; v1.975's CHANGELOG line follows v1.974's, its
Status clause leading, so the test that read v1.974's as last and leading says it comes second.

From v1.977 (row LOG6q) `load_workflows` parses by `_json_value`, whose error on a file that is no JSON is a
`json.JSONDecodeError`, that subclass of `ValueError`, its message v1.973's, so the no-JSON test catches that
type and the code test reads the parse in `_json_value`.

From v1.978 (row LOG6s) 4.8 v1.709's `load_workflows` item gains a sentence after v1.974's, marked restated at
v1.978, so the restated-sentence test reads the item as ending with both; v1.978's Status clause pushes
v1.973's off, so the test that read v1.974's clause before v1.973's says it ends the line.

From v1.979 (row JSON1) `_json_value` parses `json.loads(text, object_pairs_hook=_one_name_each)` of
`text = _json_text(path)`, so the code test reads those; v1.979's Status clause pushes v1.974's off, so the
Status test checks that it has left the line.

From v1.983 (row JSON2) `_json_text` drops a byte order mark at the text's start, so the no-JSON test's mark case
puts the mark before a text that is no JSON and gives its plain twin's message; v1.974's Line ends and Tests
each gain a sentence marked restated at v1.983, which the spec test's words do not count.
"""

import ast
import gzip
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import load_workflows
from test_cli_gzip_outcomes_v1_968 import RESULTS, jsonl, run

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
TASKS = ROOT / "model_routing" / "tasks.py"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.974, row LOG6l)"
EMPTY = b'{"workflows": []}'
ONE = {"workflows": [{"id": "w", "steps": ["a", "b"], "bar": 0.5}]}
PAD = b'{"workflows": [], "note": "' + b"a" * 20000


def refused(path):
    with pytest.raises(ValueError) as caught:
        load_workflows(path)
    assert type(caught.value) is ValueError  # no longer the decoder's UnicodeDecodeError
    return str(caught.value)


# --- the read ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("data, byte, offset", [
    (gzip.compress(EMPTY, mtime=0), 0x8B, 1),
    (b'{"workflows": [], "note": "\xff"}', 0xFF, 27),
    (PAD + b'\xe9"}', 0xE9, 20027),
    (EMPTY + b"\xe2\x82", 0xE2, 17),
    (b"\x1f\x8b", 0x8B, 1),
], ids=["gzip", "0xff", "late", "cut-character", "gzip-start-alone"])
def test_a_byte_that_is_no_utf_8_is_refused_naming_the_file_the_byte_and_its_offset(tmp_path, data, byte, offset):
    path = tmp_path / "workflows.json"
    path.write_bytes(data)
    assert data[offset] == byte
    assert refused(path) == f"{path}: not UTF-8: byte 0x{byte:02x} at offset {offset}"


def test_the_path_is_named_as_the_caller_gave_it(tmp_path, monkeypatch):
    (tmp_path / "w.json").write_bytes(gzip.compress(EMPTY, mtime=0))
    monkeypatch.chdir(tmp_path)
    assert refused("w.json") == "w.json: not UTF-8: byte 0x8b at offset 1"
    assert refused(Path("w.json")) == "w.json: not UTF-8: byte 0x8b at offset 1"


def v1_973_message(path):
    """The message v1.973's read gave: ``read_text`` and ``json.loads``, its error named with the file."""
    try:
        json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return f"{path}: not JSON: {exc}"
    raise AssertionError("expected no JSON")


@pytest.mark.parametrize("data", [
    b'{\r\n  "workflows": [\r\n  ,\r\n]}', b'{\r  "workflows": [\r  ,\r]}', b'{\n\r\n\r "workflows": x}',
    b'\xef\xbb\xbf{"workflows": [,]}',  # from v1.983 (row JSON2) the mark before a text that is no JSON
], ids=["crlf", "cr", "mixed", "byte-order-mark"])
def test_a_file_that_is_no_json_gives_v1_973_s_message(tmp_path, data):
    path = tmp_path / "workflows.json"
    path.write_bytes(data)
    twin = tmp_path / "twin.json"  # from v1.983 (row JSON2) the mark is read past: the plain twin's message
    twin.write_bytes(data[3:] if data.startswith(b"\xef\xbb\xbf") else data)
    expected = v1_973_message(twin).replace(str(twin), str(path), 1)
    with pytest.raises(json.JSONDecodeError) as caught:  # from v1.977 (row LOG6q), a ValueError as before
        load_workflows(path)
    assert type(caught.value) is json.JSONDecodeError and str(caught.value) == expected
    assert expected.startswith(f"{path}: not JSON: ")
    if data.startswith(b"\xef\xbb\xbf"):
        assert expected == f"{path}: not JSON: Expecting value: line 1 column 16 (char 15)"  # from v1.983 (row JSON2)
    else:
        assert " line 3 " in expected or " line 4 " in expected  # the line ends counted as read_text read them


@pytest.mark.parametrize("end", ["\n", "\r\n", "\r"])
def test_a_utf_8_file_reads_as_its_plain_twin(tmp_path, end):
    text = json.dumps({**ONE, "note": "caf\u00e9 \u2192 \u6d4b"}, indent=2, ensure_ascii=False).replace("\n", end)
    path = tmp_path / "workflows.json"
    path.write_bytes(text.encode("utf-8"))
    twin = tmp_path / "twin.json"
    twin.write_text(json.dumps(ONE), encoding="utf-8")
    assert not path.read_bytes().isascii()
    assert load_workflows(path) == load_workflows(twin)
    assert list(load_workflows(path)) == ["w"]


def test_a_missing_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_workflows(tmp_path / "missing.json")


# --- the three commands -----------------------------------------------------------------------------------------

def commands(tmp_path, workflows):
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    return {
        "calibrate": ["calibrate", "--results", str(results), "--stats", str(tmp_path / "stats.json"),
                      "--workflows", str(workflows)],
        "select-workflow": ["select-workflow", "w", "--workflows", str(workflows)],
        "promote": ["promote", "--workflow", "w", "--workflows", str(workflows), "--results", str(results),
                    "--current", "a=x", "--challenger", "a=y", "--margin", "0.05"],
    }


@pytest.mark.parametrize("command", ["calibrate", "select-workflow", "promote"])
@pytest.mark.parametrize("data, byte, offset", [(gzip.compress(EMPTY, mtime=0), 0x8B, 1),
                                                (b'{"workflows": [], "note": "\xff"}', 0xFF, 27)],
                         ids=["gzip", "0xff"])
def test_each_command_prints_the_refusal_on_one_error_line(tmp_path, command, data, byte, offset):
    workflows = tmp_path / "workflows.json"
    workflows.write_bytes(data)
    args = commands(tmp_path, workflows)[command]
    before = sorted(p.name for p in tmp_path.iterdir())
    assert run(args) == (2, "", f"error: {workflows}: not UTF-8: byte 0x{byte:02x} at offset {offset}\n")
    assert sorted(p.name for p in tmp_path.iterdir()) == before and workflows.read_bytes() == data


# --- the code ---------------------------------------------------------------------------------------------------

def functions():
    tree = ast.parse(TASKS.read_text(encoding="utf-8"))
    return {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}


def test_load_workflows_parses_the_text_json_text_returns():
    found = functions()
    load, text = found["load_workflows"], found["_json_text"]
    calls = [ast.unparse(n) for n in ast.walk(load) if isinstance(n, ast.Call)]
    assert "_json_value(path)" in calls  # from v1.977 (row LOG6q), which parses json.loads(_json_text(path))
    parsed = [ast.unparse(n) for n in ast.walk(found["_json_value"]) if isinstance(n, (ast.Call, ast.Assign))]
    assert "text = _json_text(path)" in parsed  # from v1.979 (row JSON1), where the parse was
    assert "json.loads(text, object_pairs_hook=_one_name_each)" in parsed  # json.loads(_json_text(path))
    assert not any("read_text" in c or "read_bytes" in c for c in calls)
    body = ast.unparse(text)
    for part in ("Path(path).read_bytes()", "data.decode('utf-8')", "except UnicodeDecodeError as exc:",
                 "data[exc.start]:02x", "at offset {exc.start}", "from None",
                 "text.replace('\\r\\n', '\\n').replace('\\r', '\\n')"):
        assert part in body, part
    assert "_json_text" not in model_routing.__all__ and len(model_routing.__all__) == 93


# --- the spec lines ---------------------------------------------------------------------------------------------

def bullet():
    design = DESIGN.read_text(encoding="utf-8")
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. Routing")]
    lines = four.split("\n")
    head = [i for i, x in enumerate(lines) if x.startswith("- v1.974 a workflows file that is no UTF-8 text (row LOG6l, ")]
    assert len(head) == 1
    return lines, head[0]


def test_design_4_8_holds_v1_974_before_v1_975():
    # named test_design_4_8_ends_with_v1_974 until v1.975 (row LOG6o), whose bullet follows it
    lines, head = bullet()
    n = next(i for i, x in enumerate(lines[head + 1:]) if not x.startswith("  - "))  # from v1.975
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:head + 1 + n]]
    assert subs == ["Read", "Refused, not read", "Line ends", "Messages", "Type", "Unchanged", "Stated limits",
                    "Restated in place", "Code", "Tests (tests/test_workflows_not_utf8_v1_974.py)"]
    assert lines[head + 1 + len(subs)].startswith("- v1.975 the other files read whole as JSON ")  # from v1.975
    assert lines[head - 1].startswith("  - Tests (tests/test_select_workflow_refusal.py): ")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    for word in ("row LOG6d's iter 912 note; 4.8 v1.709, 10 v1.969, 12.1 v1.971",
                 "`'utf-8' codec can't decode byte 0x8b in position 1: invalid start byte` for a gzip file",
                 "`<path>: not UTF-8: byte 0x<hh> at offset <k>`, `<path>` as the caller gave it",
                 "`<path>: not UTF-8: byte 0x8b at offset 1`", "names that character's first byte",
                 "names an offset in the file and no line", "refused, not decompressed",
                 "`\\r\\n` and `\\r` read as `\\n`", "`<path>: not JSON: <the error>`", "byte order mark is kept",
                 "`error: <path>: not UTF-8: byte 0x<hh> at offset <k>`", "still before any `--outcomes` check",
                 "no longer its subclass `UnicodeDecodeError`", "`FileNotFoundError`", "keeps its 93 names",
                 "`load_tasks`, `Registry.load`, `Priors.load`, `Stats.load`, `load_budgets`",
                 "naming no file, row LOG6o.",  # from v1.975 (row LOG6o) its mark names the row too
                 "`_json_text(path)`", "is not in `__all__`", "restated as the refusal"):
        assert body.count(word) == 1, word
    assert body.count("row LOG6o") == 2 and body.count("(restated at v1.975, row LOG6o)") == 1  # from v1.975
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


R_LOAD = (" From v1.974 a file whose bytes are not UTF-8 raises `ValueError` naming the file too, by v1.974 below "
          + MARK + ".")
R_FILE = (" From v1.974 `load_workflows` refuses a byte that is no UTF-8 naming the file, by 4.8 v1.974, so that FILE "
          "exits 2 with `error: FILE: not UTF-8: byte 0x8b at offset 1`, still before any `--outcomes` check "
          + MARK + ".")
R_LIMITS = (" From v1.974 `calibrate --workflows` names its file too, by 4.8 v1.974, so the limit no longer holds "
            + MARK + ".")
R_NOT = " From v1.974 it names its file, by 4.8 v1.974 " + MARK + "."
R978_LOAD = (" From v1.977 the error on a file that is not JSON is a `json.JSONDecodeError`, that subclass of "
             "`ValueError`, its message unchanged, by v1.977 below (restated at v1.978, row LOG6s).")  # from v1.978


def test_the_four_restated_sentences_and_their_marks():
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count(MARK) == 4
    lines = design.split("\n")
    for start, end, text in (
            ("- `load_workflows(path, tasks=None) -> dict[str, Workflow]` reads ",
             " with `tasks` None no step is checked.", R_LOAD + R978_LOAD),  # from v1.978 (row LOG6s)
            ("  - v1.969 workflows file: `load_workflows` reads the workflows file whole ",
             " and before the hash and `item_outcomes`.", R_FILE),
            ("  - v1.969 stated limits: `calibrate --workflows FILE` on a gzip-compressed ",
             " still does not, row LOG6l (restated at v1.971, row LOG6d).", R_LIMITS),
            ("  - Not in this version: `calibrate --workflows`, whose file `load_workflows` ",
             " naming no file (10 v1.969's stated limits, row LOG6l).", R_NOT)):
        found = [x for x in lines if x.startswith(start)]
        assert len(found) == 1 and found[0].endswith(end + text), start
        assert text.isascii() and not any(d in text for d in NO_DASH) and text.count(MARK) == 1
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. Routing")]
    ten = design[design.index("\n## 10. "):design.index("\n## 11. ")]
    twelve = design[design.index("\n### 12.1 "):design.index("\n### 12.2 ")]
    assert four.count(MARK) == 1 and ten.count(MARK) == 2 and twelve.count(MARK) == 1


LINE = (
    "- v1.974 (2026-12-15): spec, code and tests (4.8, row LOG6l, row LOG6d's iter 912 note). `load_workflows` "
    "refuses a byte that is no UTF-8 as `<path>: not UTF-8: byte 0x<hh> at offset <k>`, so `calibrate --workflows`, "
    "`select-workflow` and `promote --workflow` name the workflows file when it is gzip-compressed or holds any "
    "other byte that is no UTF-8, where v1.973 gave the decoder's message, naming no file. A UTF-8 file reads as at "
    "v1.973, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.974, spec, code and tests: `load_workflows`, and with it `calibrate --workflows`, `select-workflow` and "
    "`promote --workflow`, refuses a workflows file that is no UTF-8 text, a gzip-compressed one included, as "
    "`<path>: not UTF-8: byte 0x<hh> at offset <k>`, where v1.973 gave the decoder's message, which names no file "
    "(row LOG6l)")


def test_the_changelog_holds_v1_974_and_its_clause_left_the_status_line():
    # named test_the_changelog_holds_v1_974_and_its_clause_ends_the_status_line until v1.979 (row JSON1), whose
    # clause pushed v1.974's off
    # named test_the_changelog_ends_with_v1_974_and_the_status_line_leads_with_it until v1.975 (row LOG6o),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_974_and_its_clause_comes_second_in_the_status_line until v1.978 (row LOG6s),
    # whose clause pushed v1.973's off, so v1.974's is the line's last
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-231] == LINE
    assert changelog[-232].startswith("- v1.973 (2026-12-15): ")
    assert sum(x.startswith("- v1.974 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.975 (row LOG6o)
    assert "; v1.974, " not in status and "(row LOG6l)" not in status and CLAUSE not in status  # from v1.979
    assert "; v1.969, " not in status and "(row LOG6g)" not in status  # v1.974's clause pushed v1.969's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
