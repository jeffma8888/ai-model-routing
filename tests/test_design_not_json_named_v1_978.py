"""DESIGN 4.8 and 10 v1.978 (row LOG6s, review iter-922 should-fix 1 and nits 1 to 4): no spec sentence says a file
that is no JSON is named nowhere.

At v1.977 four sentences said what v1.977 changed as it stood before it: 10 v1.722's tests bullet said the line
`select` prints for a stats file that is not JSON names no path, 4.8 v1.975's Tests said its no-JSON tests give the
error `read_text` and `json.loads` give, 4.8 v1.709's `load_workflows` item named that file's error a `ValueError`
alone, and 4.8 v1.977's Tests left out four of its file's test groups. From v1.978 each gains a last sentence, marked
restated at v1.978, row LOG6s, and its other words keep their v1.977 bytes (checked by sha256 with the sentence
taken back). No file of model_routing/ changes.

From v1.979 (row JSON1) v1.979's CHANGELOG line follows v1.978's, its Status clause leading, and its bullet follows
v1.978's in 4.8, so the Status test says v1.978's clause comes second and the spec test reads v1.978's bullet
before v1.979's.

From v1.982 (row LOG8a) v1.982's Status clause pushes v1.977's off, so the test that read v1.978's clause before
v1.977's says it is the line's last.

From v1.983 (row JSON2) v1.983's Status clause pushes v1.978's off, so the Status test checks that it has left
the line, and 4.8 v1.975's and v1.977's Tests each gain a sentence after v1.978's, marked restated at v1.983,
so the restated-sentence test takes it back before it reads v1.978's.
"""

import hashlib
import json
from pathlib import Path

import pytest

from test_select_workflow_cli import make_files, pick, run

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.978, row LOG6s)"
R983_T = (" From v1.983 its byte order mark case puts the mark before a text that is no JSON and gives its "
          "plain twin's message, by v1.983 below (restated at v1.983, row JSON2).")  # from v1.983 (row JSON2)

# (the line's start, the sentence v1.978 adds, the sha256 of the line's v1.977 bytes, read at 456e210)
RESTATED = (
    ("- `load_workflows(path, tasks=None) -> dict[str, Workflow]` reads ",
     " From v1.977 the error on a file that is not JSON is a `json.JSONDecodeError`, that subclass of `ValueError`, "
     "its message unchanged, by v1.977 below " + MARK + ".",
     "f6a7b7959a9c2df51629670f439a77124cd5c58314bd19ba576049278d3b93b9"),
    ("  - Tests (tests/test_json_files_not_utf8_v1_975.py): ",
     " From v1.977 its no-JSON tests give `<path>: not JSON: ` and that error, and its code tests read the parse in "
     "`_json_value`, by v1.977's Tests below " + MARK + ".",
     "476934a3aab0e84535d5a509141c91cabd275c8b84f774f047c0ea1740dcddde"),
    ("  - Tests (tests/test_json_files_not_json_v1_977.py): ",
     " It also holds a missing file, a byte that is no UTF-8 refused before the parse, the error caught as a "
     "`ValueError` and pickled, and the workflows commands' `error:` lines " + MARK + ".",
     "6ddf43de43b7efa7b12626869ab14eec83a51b627a9cc25cf8d82b4ae562f68b"),
    ("  - v1.722 tests (row T44, review iter-585 should-fix 2 and nit 5): ",
     " From v1.977 that line names the stats file, as `error: <path>: not JSON: <the error>`, since `Stats.load` "
     "names it for every caller (4.8 v1.977), so the test checks the whole line; a test of each command that reads a "
     "stats file is still row T45 " + MARK + ".",
     "882dc3f6911ab78430ad5f916e79de9d01204656bda8f88e711a919f3b0a9b71"),
)


def design_lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def section(lines, start, stop):
    a = [i for i, x in enumerate(lines) if x.startswith(start)]
    b = [i for i, x in enumerate(lines) if x.startswith(stop)]
    assert len(a) == 1 and len(b) == 1 and a[0] < b[0]
    return a[0], b[0]


# --- the restated sentences -------------------------------------------------------------------------------------

@pytest.mark.parametrize("start, sentence, digest", RESTATED, ids=["load_workflows", "v1.975-tests", "v1.977-tests",
                                                                    "v1.722-tests"])
def test_each_restated_sentence_ends_its_line_and_the_rest_keeps_its_v1_977_bytes(start, sentence, digest):
    found = [x for x in design_lines() if x.startswith(start)]
    assert len(found) == 1 and found[0].endswith(R983_T) == start.startswith("  - Tests ")  # from v1.983
    found = [x[:-len(R983_T)] if x.endswith(R983_T) else x for x in found]  # v1.983's sentence, taken back
    assert len(found) == 1 and found[0].endswith(sentence) and found[0].count(MARK) == 1
    before = found[0][:-len(sentence)]
    assert hashlib.sha256(before.encode("utf-8")).hexdigest() == digest
    assert sentence.isascii() and not any(d in sentence for d in NO_DASH) and len(found[0].encode("utf-8")) <= 6000


def test_the_four_marks_sit_where_the_bullet_says():
    lines = design_lines()
    four = section(lines, "### 4.8 Workflows (`tasks.py`, v1.709, row CHAIN1a)", "## 5. Routing")
    ten = section(lines, "## 10. CLI ", "## 11. ")
    marked = [i for i, x in enumerate(lines) if MARK in x]
    assert len(marked) == 4 and "\n".join(lines).count(MARK) == 4
    assert sum(four[0] < i < four[1] for i in marked) == 3 and sum(ten[0] < i < ten[1] for i in marked) == 1


def test_the_v1_977_tests_sentence_names_test_groups_its_file_holds():
    tests = (ROOT / "tests" / "test_json_files_not_json_v1_977.py").read_text(encoding="utf-8")
    for name in ("def test_a_missing_file_raises_file_not_found(",
                 "def test_a_byte_that_is_no_utf_8_is_still_refused_before_the_parse(",
                 "def test_the_error_is_caught_as_a_value_error_and_survives_pickling(",
                 "def test_each_workflows_command_prints_v1_976_s_line("):
        assert tests.count(name) == 1, name


# --- the line a stats file that is not JSON gives (10 v1.722, named from v1.977) ---------------------------------

def decoder_message(text):
    try:
        json.loads(text)
    except json.JSONDecodeError as exc:
        return str(exc)
    raise AssertionError("expected no JSON")


@pytest.mark.parametrize("more", [[], ["--flavor", "cheap"]], ids=["known-flavor", "unknown-flavor"])
def test_select_workflow_and_select_name_a_stats_file_that_is_not_json(tmp_path, more):
    files = make_files(tmp_path)
    bad = files / "bad.json"
    bad.write_text("{", encoding="utf-8")
    want = f"error: {bad}: not JSON: {decoder_message('{')}\n"
    assert pick(files, "review", *more, stats="bad.json") == (2, "", want)
    assert run(["select", "draft", "--tasks", str(files / "tasks.json"), "--stats", str(bad)]) == (2, "", want)
    assert want == f"error: {bad}: not JSON: Expecting property name enclosed in double quotes: line 1 column 2 (char 1)\n"


# --- the spec lines ---------------------------------------------------------------------------------------------

def test_design_4_8_holds_v1_978_before_v1_979():
    # named test_design_4_8_ends_with_v1_978 until v1.979 (row JSON1), whose bullet follows it
    lines = design_lines()
    four = section(lines, "### 4.8 Workflows (`tasks.py`, v1.709, row CHAIN1a)", "## 5. Routing")
    part = lines[four[0]:four[1]]
    head = [i for i, x in enumerate(part) if x.startswith("- v1.978 spec sentences on a file that is no JSON (row "
                                                          "LOG6s, ")]
    assert len(head) == 1
    head = head[0]
    n = next(i for i, x in enumerate(part[head + 1:]) if not x.startswith("  - "))  # from v1.979
    subs = [x[4:].split(":", 1)[0] for x in part[head + 1:head + 1 + n]]
    assert subs == ["Restated in place", "Test", "Unchanged", "Not in this version", "Code",
                    "Tests (tests/test_design_not_json_named_v1_978.py)"]
    assert part[head + 1 + len(subs)].startswith("- v1.979 a name given twice in one object of a file read whole ")  # from v1.979
    assert part[head - 1].startswith("  - Tests (tests/test_json_files_not_json_v1_977.py): ")
    body = "\n".join(part[head:head + 1 + len(subs)])
    for word in ("(row LOG6s, review iter-922 should-fix 1 and nits 1 to 4; 4.8 v1.709, v1.975 and v1.977, 10 v1.722)",
                 "names no path", "the error `read_text` and `json.loads` give", "a `ValueError` alone",
                 "left out four of its file's test groups", "marked restated at v1.978, row LOG6s",
                 "`json.loads(_json_text(path))`", "(review iter-922 nit 4)", "the whole `error:` line",
                 "no file of model_routing/ changes", "keeps its 93 names", "row T45", "(review iter-922 nit 5)",
                 "  - Code: none."):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body and MARK not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in part[head:head + 1 + len(subs)])


LINE = (
    "- v1.978 (2026-12-15): docs and tests (4.8, 10, row LOG6s, review iter-922 should-fix 1 and nits 1 to 4). "
    "10 v1.722's tests bullet, 4.8 v1.709's `load_workflows` item and 4.8 v1.975's and v1.977's Tests each gain a "
    "sentence saying what v1.977 changed, so no spec sentence says a file that is no JSON is named nowhere; v1.977's "
    "JSON-file test compares a read with v1.976's parse. No package file changes, so no README transcript or "
    "evidence file changes.")
CLAUSE = (
    "v1.978, docs and tests: 4.8 v1.709's `load_workflows` item, v1.975's and v1.977's Tests and 10 v1.722's tests "
    "bullet say what v1.977 changed, so no spec sentence says a file that is no JSON is named nowhere, and v1.977's "
    "JSON-file test compares a read with v1.976's parse (row LOG6s)")


def test_the_changelog_holds_v1_978_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_978_and_the_status_line_leads_with_it until v1.979 (row JSON1),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_978_and_its_clause_comes_second_in_the_status_line until v1.982 (row LOG8a),
    # whose clause pushed v1.977's off, so v1.978's was the line's last, and
    # test_the_changelog_holds_v1_978_and_its_clause_ends_the_status_line until v1.983 (row JSON2), whose clause
    # pushed v1.978's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-227] == LINE
    assert changelog[-228].startswith("- v1.977 (2026-12-15): ")
    assert sum(x.startswith("- v1.978 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = design_lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.978, " not in status and "(row LOG6s)" not in status and CLAUSE not in status  # from v1.983
    assert "; v1.973, " not in status and "(row LOG6j)" not in status  # v1.978's clause pushed v1.973's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
