"""DESIGN 4.8 v1.983 (row JSON2, SCOUT iter 920; 4.8 v1.974, v1.975 and v1.977, 8.2 v1.981): a UTF-8 byte order mark
at the start of a file read whole as JSON is read past.

To v1.982 `_json_text` kept the mark, so each of the seven readers of a whole JSON file refused a file an editor
saved with one, as `<path>: not JSON: Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)`.
From v1.983 `_json_text` drops one U+FEFF from the start of the decoded text, so a marked file reads as its plain
twin, and a refusal's line, column, char and `doc` are its plain twin's; a byte that is no UTF-8 is still named by
its offset in the file. Committed ahead of the code (v1.983 red commit).

From v1.984 (row TASK1) v1.984's CHANGELOG line follows v1.983's, its Status clause leading, so the Status test
says v1.983's clause comes second.

From v1.987 (row REC14) v1.987's Status clause pushes v1.982's off, so the test that read v1.983's clause before
v1.982's says it is the line's last.

From v1.988 (row REC14a) v1.988's Status clause pushes v1.983's off, so the Status test checks that it has left
the line.

From v1.1056 (row JSON3) v1.1056's bullet follows v1.983's in 4.8, so the spec test reads v1.983's bullet before
v1.1056's.
"""

import ast
import hashlib
import json
from pathlib import Path

import pytest

import model_routing
from model_routing.tasks import _json_text, _json_value
from test_cli_gzip_outcomes_v1_968 import run
from test_json_files_not_json_v1_977 import NAMES, READ
from test_json_files_not_utf8_v1_975 import NOTE, command, plain
from test_json_names_once_v1_979 import committed_json_files
from test_workflows_not_utf8_v1_974 import ONE, commands

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PKG = ROOT / "model_routing"
NO_DASH = ("\u2013", "\u2014")
BOM = b"\xef\xbb\xbf"
MARK = "(restated at v1.983, row JSON2)"
UNEXPECTED = "Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)"


def text_of(name):
    """A file each reader takes, as text, and the view of what it reads that two reads compare by."""
    if name == "load_workflows":
        return json.dumps(ONE, indent=2), (lambda w: {k: vars(v) for k, v in w.items()})
    obj, view = plain(name)
    return json.dumps(obj, indent=2, ensure_ascii=False), view


# --- the read ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("end", ["\n", "\r\n", "\r"], ids=["lf", "crlf", "cr"])
def test_each_reader_reads_a_marked_file_as_its_plain_twin(tmp_path, name, end):
    text, view = text_of(name)
    data = text.replace("\n", end).encode("utf-8")
    marked, twin = tmp_path / "marked.json", tmp_path / "twin.json"
    marked.write_bytes(BOM + data)
    twin.write_bytes(data)
    read = view(READ[name](marked))
    assert read and read == view(READ[name](twin))
    assert repr(read) == repr(view(READ[name](twin)))  # the same order too
    if name != "load_workflows":
        assert NOTE in repr(read)  # the text after the mark is decoded as UTF-8


def test_json_text_returns_the_plain_twin_s_text(tmp_path):
    for data in (b'{"a": 1}', b'{\r\n"a": 1\r\n}', b"", "{\"caf\u00e9\": 1}".encode("utf-8")):
        marked, twin = tmp_path / "m.json", tmp_path / "t.json"
        marked.write_bytes(BOM + data)
        twin.write_bytes(data)
        assert _json_text(marked) == _json_text(twin) and not _json_text(marked).startswith("\ufeff")


def refusal(path):
    with pytest.raises(ValueError) as caught:
        _json_value(path)
    return caught.value


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("data, tail", [
    (b'{"x": ,}', "not JSON: Expecting value: line 1 column 7 (char 6)"),
    (b'{\r\n  "x": [\r\n  ,\r\n]}', "not JSON: Expecting value: line 3 column 3 (char 13)"),  # \r\n read as \n
    (b'{"a": 1, "a": 2}', "duplicate name 'a' in one object: line 1 column 10 (char 9)"),
], ids=["no-json", "crlf", "name-twice"])
def test_a_marked_file_is_refused_with_its_plain_twin_s_message(tmp_path, name, data, tail):
    marked, twin = tmp_path / "a" / "file.json", tmp_path / "b" / "file.json"
    for path, body in ((marked, BOM + data), (twin, data)):
        path.parent.mkdir()
        path.write_bytes(body)
    got = {}
    for path in (marked, twin):
        with pytest.raises(json.JSONDecodeError) as caught:
            READ[name](path)
        exc = caught.value
        assert type(exc) is json.JSONDecodeError and exc.__cause__ is None and exc.__suppress_context__
        assert str(exc) == f"{path}: {tail}"
        got[path] = (exc.msg[len(str(path)):], exc.lineno, exc.colno, exc.pos, exc.doc)
    assert got[marked] == got[twin] and not got[marked][-1].startswith("\ufeff")


@pytest.mark.parametrize("name", NAMES)
def test_a_byte_that_is_no_utf_8_after_the_mark_is_named_by_its_offset_in_the_file(tmp_path, name):
    path = tmp_path / "file.json"
    path.write_bytes(BOM + b'{"x": "\xff"}')
    with pytest.raises(ValueError) as caught:
        READ[name](path)
    assert type(caught.value) is ValueError and str(caught.value) == f"{path}: not UTF-8: byte 0xff at offset 10"
    path.write_bytes(b'{"x": "\xff"}')
    assert str(refusal(path)) == f"{path}: not UTF-8: byte 0xff at offset 7"  # the plain twin's


# (the file's bytes, and the refusal after `<path>: `)
ONLY_THE_START = {
    "second-mark": (BOM + BOM + b"{}", "not JSON: " + UNEXPECTED),
    "after-a-space": (b" " + BOM + b"{}", "not JSON: Expecting value: line 1 column 2 (char 1)"),
    "after-a-line-end": (b"\n" + BOM + b"{}", "not JSON: Expecting value: line 2 column 1 (char 1)"),
    "after-a-brace": (b"{" + BOM + b"}", "not JSON: Expecting property name enclosed in double quotes: line 1 "
                                         "column 2 (char 1)"),
    "after-the-value": (BOM + b"{}" + BOM, "not JSON: Extra data: line 1 column 3 (char 2)"),
    "alone": (BOM, "not JSON: Expecting value: line 1 column 1 (char 0)"),
    "cut-to-two": (BOM[:2], "not UTF-8: byte 0xef at offset 0"),
    "cut-to-one": (BOM[:1], "not UTF-8: byte 0xef at offset 0"),
    "utf-16-le": (b"\xff\xfe{\x00}\x00", "not UTF-8: byte 0xff at offset 0"),
    "utf-16-be": (b"\xfe\xff\x00{\x00}", "not UTF-8: byte 0xfe at offset 0"),
    "utf-32-le": (b"\xff\xfe\x00\x00{\x00\x00\x00", "not UTF-8: byte 0xff at offset 0"),
    "utf-32-be": (b"\x00\x00\xfe\xff\x00\x00\x00{", "not UTF-8: byte 0xfe at offset 2"),
}


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("case", list(ONLY_THE_START))
def test_only_one_mark_at_the_text_s_start_is_dropped(tmp_path, name, case):
    data, tail = ONLY_THE_START[case]
    path = tmp_path / "file.json"
    path.write_bytes(data)
    with pytest.raises(ValueError) as caught:
        READ[name](path)
    assert str(caught.value) == f"{path}: {tail}"
    assert type(caught.value) is (ValueError if tail.startswith("not UTF-8") else json.JSONDecodeError)


def test_an_empty_file_gives_what_the_mark_alone_gives(tmp_path):
    path = tmp_path / "file.json"
    path.write_bytes(b"")
    assert str(refusal(path)) == f"{path}: not JSON: Expecting value: line 1 column 1 (char 0)"


def test_a_mark_inside_a_string_is_a_character_of_it(tmp_path):
    path = tmp_path / "file.json"
    path.write_bytes(BOM + '{"a\ufeff": "\ufeffb"}'.encode("utf-8"))
    assert _json_value(path) == {"a\ufeff": "\ufeffb"}
    path.write_bytes('{"a\ufeff": "\ufeffb"}'.encode("utf-8"))
    assert _json_value(path) == {"a\ufeff": "\ufeffb"}


@pytest.mark.parametrize("name", NAMES)
def test_a_missing_file_still_raises_file_not_found(tmp_path, name):
    with pytest.raises(FileNotFoundError):
        READ[name](tmp_path / "missing.json")


def test_every_committed_json_file_starts_with_no_mark_and_parses_as_v1_982_parsed_it():
    files = committed_json_files()
    assert len(files) >= 43
    for path in files:
        assert not path.read_bytes().startswith(BOM), path
        assert not path.read_bytes().startswith(b"\xff\xfe") and not path.read_bytes().startswith(b"\xfe\xff"), path
        assert _json_value(path) == json.loads(path.read_text(encoding="utf-8")), path


# --- the commands -----------------------------------------------------------------------------------------------

def both(tmp_path, build, keep=()):
    """The exit status, stdout, stderr and files written of one command run on a marked file and on its plain
    twin, each in a folder of its own, the folder's path read as DIR; ``keep`` names the input files to compare."""
    got = {}
    for kind in ("marked", "plain"):
        folder = tmp_path / kind
        folder.mkdir()
        inputs = build(folder, kind == "marked")
        code, out, err = run(inputs)
        files = {p.relative_to(folder).as_posix(): p.read_bytes().replace(str(folder).encode(), b"DIR")
                 for p in sorted(folder.rglob("*")) if p.is_file() and (p.name != "file.json" or p.name in keep)}
        got[kind] = (code, out.replace(str(folder), "DIR"), err.replace(str(folder), "DIR"), files)
    assert "BOM" not in got["marked"][2] and "not JSON" not in got["marked"][2]
    return got


@pytest.mark.parametrize("name", [n for n in NAMES if n != "load_workflows"])
def test_each_command_reads_a_marked_file_as_its_plain_twin(tmp_path, name):
    text, _view = text_of(name)

    def build(folder, marked):
        path = folder / "file.json"
        path.write_bytes((BOM if marked else b"") + text.encode("utf-8"))
        return command(folder, name, path)
    got = both(tmp_path, build)
    assert got["marked"] == got["plain"]


@pytest.mark.parametrize("which", ["calibrate", "select-workflow", "promote"])
def test_each_workflows_command_reads_a_marked_file_as_its_plain_twin(tmp_path, which):
    def build(folder, marked):
        path = folder / "file.json"
        path.write_bytes((BOM if marked else b"") + json.dumps(ONE, indent=2).encode("utf-8"))
        return commands(folder, path)[which]
    got = both(tmp_path, build)
    assert got["marked"] == got["plain"]
    if which == "calibrate":
        assert got["plain"][0] == 0
    else:  # read past the mark, then refused for a step the bundled tasks lack, as the plain twin is
        assert got["plain"][:3] == (2, "", "error: DIR/file.json: workflow 'w' step 'a' is not a task\n")


def test_select_reads_the_bundled_tasks_with_the_mark_as_the_bundled_file(tmp_path):
    tasks = (PKG / "data" / "example_tasks.json").read_bytes()

    def build(folder, marked):
        path = folder / "file.json"
        path.write_bytes((BOM if marked else b"") + tasks)
        return ["select", "faithfulness_judge", "--tasks", str(path), "--stats", str(folder / "none.json")]
    got = both(tmp_path, build)
    assert got["marked"] == got["plain"]
    assert got["plain"][2].startswith("error: no model clears the bar 0.85 for task 'faithfulness_judge'\n")


def test_calibrate_writes_a_marked_stats_file_back_without_the_mark(tmp_path):
    stats = json.dumps(plain("Stats.load")[0], indent=2).encode("utf-8")
    workflows = json.dumps(ONE, indent=2).encode("utf-8")

    def build(folder, marked):
        (folder / "stats.json").write_bytes((BOM if marked else b"") + stats)
        (folder / "workflows.json").write_bytes(workflows)
        return commands(folder, folder / "workflows.json")["calibrate"]
    got = both(tmp_path, build)
    assert got["marked"] == got["plain"] and got["plain"][0] == 0
    written = got["marked"][3]["stats.json"]
    assert not written.startswith(BOM) and written != stats and json.loads(written)["stats"]
    assert NOTE in json.loads(written.decode("utf-8"))["stats"][-1]["task"] or any(
        row["task"] == NOTE for row in json.loads(written)["stats"])  # the old row is kept in the merge


# --- the code ---------------------------------------------------------------------------------------------------

def test_json_text_drops_one_mark_between_the_decode_and_the_line_ends():
    tree = ast.parse((PKG / "tasks.py").read_text(encoding="utf-8"))
    found = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_json_text"]
    assert len(found) == 1
    body = [ast.unparse(s) for s in found[0].body]
    drop = "if text.startswith('\\ufeff'):\n    text = text[1:]"
    assert body.count(drop) == 1
    at = body.index(drop)
    assert "text = data.decode('utf-8')" in body[at - 1]
    assert body[at + 1] == "return text.replace('\\r\\n', '\\n').replace('\\r', '\\n')"
    package = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
               and (n.level or (n.module or "").startswith("model_routing"))]
    assert package == []  # tasks.py imports no module of the package (4.8 v1.975's Code)
    assert "_json_text" not in model_routing.__all__ and len(model_routing.__all__) == 93


# --- the spec lines ---------------------------------------------------------------------------------------------

R_A = (" From v1.983 `_json_text` drops the mark before the parse, so such a file reads as its plain twin, by v1.983 "
       "below " + MARK + ".")
R_B = (" From v1.983 `_json_text` drops the mark before the parse, so each of the six reads such a file as its plain "
       "twin, by v1.983 below " + MARK + ".")
R_C = (" From v1.983 `_json_text` drops the mark, so each of the seven reads such a file as its plain twin, by v1.983 "
       "below " + MARK + ".")
R_D = " From v1.983 the seven read past the mark too, by 4.8 v1.983 " + MARK + "."
R_T = (" From v1.983 its byte order mark case puts the mark before a text that is no JSON and gives its plain twin's "
       "message, by v1.983 below " + MARK + ".")
# (the line's start, the sentence v1.983 adds, the sha256 of the line's v1.982 bytes, read at 4d428aa)
RESTATED = (
    ("  - Line ends: the decoded text has `\\r\\n` and `\\r` read as `\\n` before it is parsed, ", R_A,
     "8839e9448eb119ceccc201bcde281c66c12904038c9887a259380e791b49efa5"),
    ("  - Tests (tests/test_workflows_not_utf8_v1_974.py): ", R_T,
     "da972b6fec1a896c2cbe898d6badc73cc4ad5b8086e9c9c6a038786f4cf76363"),
    ("  - Line ends: as v1.974's, `\\r\\n` and `\\r` are read as `\\n` before the parse, ", R_B,
     "5ed2380ff82705f010a1a1ca23d5023ab537cfa70d89f5a0c79620b17fa2890d"),
    ("  - Tests (tests/test_json_files_not_utf8_v1_975.py): ", R_T,
     "2ab5d15ec7cbff3a2a5f16dd057a0de621bd9c2d72272cab3931b1c41b99a579"),
    ("  - Byte order mark: `_json_text` still keeps a UTF-8 byte order mark (4.8 v1.974), ", R_C,
     "15a09b61d31d9e7a8cbf55e6e6a6e8f79fffda331a09f7a18a8c252b6b94e698"),
    ("  - Tests (tests/test_json_files_not_json_v1_977.py): ", R_T,
     "8c60548b6ab550cd38034769654dc81ba6378e40c9eaac82ce3a13d5ceabe3b3"),
    ("  - Readers: one reader serves them all, so `load_records`, `load_logs`, `load_audits` and 12.1's ", R_D,
     "b1cff3bb912201cdd41806cd2ff35cd4336040f7d7209ea449589ed995d1201e"),
)


def design_lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


@pytest.mark.parametrize("start, sentence, digest", RESTATED,
                         ids=["v1.974-line-ends", "v1.974-tests", "v1.975-line-ends", "v1.975-tests",
                              "v1.977-byte-order-mark", "v1.977-tests", "v1.981-readers"])
def test_each_restated_sentence_ends_its_line_and_the_rest_keeps_its_v1_982_bytes(start, sentence, digest):
    found = [x for x in design_lines() if x.startswith(start)]
    assert len(found) == 1 and found[0].endswith(sentence) and found[0].count(MARK) == 1
    assert hashlib.sha256(found[0][:-len(sentence)].encode("utf-8")).hexdigest() == digest
    assert sentence.isascii() and not any(d in sentence for d in NO_DASH) and len(found[0].encode("utf-8")) <= 6000


def section(start, stop):
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index(start):design.index(stop)]


def test_the_seven_marks_sit_in_4_8_and_8_2():
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 7
    assert section("\n### 4.8 ", "\n## 5. Routing").count(MARK) == 6
    assert section("\n### 8.2 ", "\n### 8.3 ").count(MARK) == 1


def test_design_4_8_holds_v1_983_before_v1_1056():
    # named test_design_4_8_ends_with_v1_983 until v1.1056 (row JSON3), whose bullet follows it
    lines = section("\n### 4.8 ", "\n## 5. Routing").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.983 a byte order mark at the start of a file read whole (row JSON2, ")]
    assert len(head) == 1
    head = head[0]
    n = next(i for i, x in enumerate(lines[head + 1:]) if not x.startswith("  - "))  # from v1.1056
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:head + 1 + n]]
    assert subs == ["Read", "Counts", "Only the start", "Other marks", "Messages", "Write", "Unchanged",
                    "Restated in place", "Code", "Tests (tests/test_json_files_bom_v1_983.py)"]
    assert lines[head + 1 + len(subs)].startswith("- v1.1056 a text nested deeper than the decoder reads ")  # from v1.1056
    assert lines[head - 1].startswith("  - Tests (tests/test_json_names_once_v1_979.py): ")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    for word in ("(row JSON2, SCOUT iter 920; 4.8 v1.974, v1.975 and v1.977, 8.2 v1.981)",
                 "the three bytes 0xef 0xbb 0xbf (U+FEFF)",
                 "`<path>: not JSON: Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)` (4.8 "
                 "v1.977's Byte order mark)",
                 "`The RFC permits, but does not require, JSON deserializers to ignore an initial BOM in their input. "
                 "This module's deserializer raises a ValueError when an initial BOM is present`",
                 "(https://docs.python.org/3/library/json.html, Character Encodings)",
                 "`implementations that parse JSON texts MAY ignore the presence of a byte order mark rather than "
                 "treating it as an error` (https://www.rfc-editor.org/rfc/rfc8259#section-8.1)",
                 "then drops one U+FEFF from the start of the decoded text", "reads as its plain twin, the file",
                 "`<path>: not JSON: Expecting value: line 1 column 7 (char 6)`",
                 "`<path>: duplicate name 'a' in one object: line 1 column 10 (char 9)`",
                 "`<path>: not UTF-8: byte 0xff at offset 10`, where the plain twin gives offset 7",
                 "`<path>: not JSON: Expecting value: line 1 column 2 (char 1)` after a space",
                 "`<path>: not JSON: Expecting value: line 1 column 1 (char 0)`",
                 "`<path>: not UTF-8: byte 0xef at offset 0`", "`<path>: not UTF-8: byte 0xff at offset 0`",
                 "`<path>: not UTF-8: byte 0xfe at offset 0`", "`<path>: not UTF-8: byte 0xfe at offset 2`",
                 "prints what it prints on the bundled file", "`Stats.save`", "the `FileNotFoundError` it raised",
                 "keeps its 93 names", "marked restated at v1.983, row JSON2",
                 "`if text.startswith(\"\\ufeff\"): text = text[1:]`", "not monitor.py's `_BOM`",
                 "are restated in place"):
        assert body.count(word) == 1, word
    assert body.count(SEVEN) == 1 and body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert MARK not in body and all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


SEVEN = ("`load_tasks`, `load_workflows`, `Registry.load`, `Priors.load`, `Stats.load`, `load_budgets` and the CLI's "
         "`--policy` reader")


def test_the_spec_examples_are_what_the_code_gives(tmp_path):
    path = tmp_path / "file.json"
    for data, tail in [(BOM + b'{"x": ,}', "not JSON: Expecting value: line 1 column 7 (char 6)"),
                       (BOM + b'{"a": 1, "a": 2}', "duplicate name 'a' in one object: line 1 column 10 (char 9)"),
                       (BOM + b'{"x": "\xff"}', "not UTF-8: byte 0xff at offset 10")] + list(ONLY_THE_START.values()):
        path.write_bytes(data)
        assert str(refusal(path)) == f"{path}: {tail}"


LINE = (
    "- v1.983 (2026-12-15): spec, code and tests (4.8, row JSON2, SCOUT iter 920). `_json_text` drops a UTF-8 byte "
    "order mark from the start of a file's text, so the seven readers of a whole JSON file, and every command that "
    "reads a tasks, workflows, registry, priors, stats, budgets or policy file, read a file that starts with one as "
    "its plain twin, as RFC 8259 section 8.1 allows, where v1.982 refused it. A file that starts with no mark reads "
    "as at v1.982, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.983, spec, code and tests: the seven readers of a whole JSON file read past a UTF-8 byte order mark at the "
    "start of a file, as RFC 8259 section 8.1 lets a parser do and as v1.981 reads a log, so a tasks or registry file "
    "an editor saved with one reads as its plain twin, where v1.982 refused it as `<path>: not JSON: Unexpected UTF-8 "
    "BOM (decode using utf-8-sig)` (row JSON2)")


def test_the_changelog_holds_v1_983_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_983_and_the_status_line_leads_with_it until v1.984 (row TASK1),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_983_and_its_clause_comes_second_in_the_status_line until v1.987 (row REC14),
    # whose clause pushed v1.982's off, so v1.983's was the line's last, and
    # test_the_changelog_holds_v1_983_and_its_clause_ends_the_status_line until v1.988 (row REC14a), whose clause
    # pushed v1.983's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-222] == LINE
    assert changelog[-223].startswith("- v1.982 (2026-12-15): ")
    assert sum(x.startswith("- v1.983 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = design_lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.983, " not in status and "(row JSON2)" not in status and CLAUSE not in status  # from v1.988
    assert "; v1.978, " not in status and "(row LOG6s)" not in status  # v1.983's clause pushed v1.978's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
