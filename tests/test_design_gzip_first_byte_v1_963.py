"""DESIGN 8.2 v1.963 (row LOG5e, review iter-904 should-fix 1): the spec lines of one more v1.960 case.

At v1.962 every test of tests/test_monitor_bad_bytes_v1_960.py passed on a reader that named a gzip file wherever
line 1 started with 0x1f, whatever byte came next, since the only line 1 of its cases that started with 0x1f was a
gzip file's. From v1.963 that file holds a line 1 that starts with 0x1f then 0xff, and one with 0x1f then 0x8a, each
refused as a bad byte at offset 1, and 8.2 v1.960's Tests sub-bullet names the case. No function, record or message
changes; tests only, so no red commit.

From v1.964 (row LOG5g, review iter-905 should-fix 2) the sentence test also asserts the sub-bullet's words
before v1.963's sentence, those through v1.962's, which this file's Tests sub-bullet says it keeps and at v1.963
it checked only by their last 66 characters.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CASES = ROOT / "tests" / "test_monitor_bad_bytes_v1_960.py"
NO_DASH = ("\u2013", "\u2014")
RESTATED = "(restated at v1.963, row LOG5e)"
SENTENCE = (
    "From v1.963 it also holds a line 1 that starts with 0x1f then 0xff and one that starts with 0x1f then 0x8a, "
    "each named by the bad-byte message at offset 1, not the gzip message, by `load_logs`, `load_records`, "
    "`load_audits` and `model-routing report --log` (restated at v1.963, row LOG5e).")
V1_962_END = "named by the bad-byte message too (restated at v1.962, row LOG5b)."
TESTS_AT_V1_962 = (
    "  - Tests (tests/test_monitor_bad_bytes_v1_960.py): a byte 0xff on line 3 by `load_records`, `load_logs` and "
    "`load_audits` (refused, the file, line 3, the byte and its offset named), with `\\r\\n` and `\\r` line ends "
    "too; a cut multibyte character ending a file with no line end, and a marked line that holds a bad byte, by "
    "`load_logs` (refused, no warning); a gzip-compressed log alone and as the first of three files, by `load_logs` "
    "and `model-routing report --log` (named gzip-compressed, exit 2); `report --log` on a log with a bad byte on "
    "line 3 among two files (exit 2, the file and line named); a log with `\\r\\n` line ends and one that holds a "
    "UTF-8 character outside ASCII (read as before); the readers' signatures and `model_routing.__all__` "
    "(unchanged); and the spec, CHANGELOG and Status lines. From v1.962 it also holds a line whose bad byte follows "
    "a two-byte character (the offset counted in bytes, not characters), a line that holds 0xfe then 0xff and one "
    "that holds 0xff then 0xfe (the first named), a line 3 that starts with 0x1f 0x8b (`not UTF-8: byte 0x8b at "
    "offset 1`, not the gzip message) and a line 1 that holds 0x1f 0x8b after its first byte, named by the bad-byte "
    "message too (restated at v1.962, row LOG5b).")  # from v1.964 (row LOG5g)
V1_963_LINE = (
    "- v1.963 (2026-12-14): tests (8.2, row LOG5e, review iter-904 should-fix 1). "
    "tests/test_monitor_bad_bytes_v1_960.py gains a case v1.960's Read states and no test held: a line 1 that starts "
    "with 0x1f then a bad byte other than 0x8b is named that bad byte at offset 1, not a gzip file, by `load_logs`, "
    "`load_records`, `load_audits` and `report --log`, and DESIGN 8.2 v1.960's Tests sub-bullet names it. No package "
    "module, README transcript or evidence file changes.")
CLAUSE_V1_963 = (
    "v1.963, tests: 8.2 v1.960's Tests names one more case, a line 1 that starts with 0x1f then a bad byte other "
    "than 0x8b (that byte named at offset 1, not a gzip file) (row LOG5e)")
NEW_TEST = "test_a_line_1_that_starts_with_0x1f_then_another_bad_byte_is_a_bad_byte_not_a_gzip_file"


def section_82():
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index("\n### 8.2 ")
    return design[start:design.index("\n### 8.3 ", start)]


def test_v1_960_s_tests_sub_bullet_is_restated_at_v1_963_after_v1_962_s_sentence():
    lines = section_82().split("\n")
    found = [x for x in lines if x.startswith("  - Tests (tests/test_monitor_bad_bytes_v1_960.py): ")]
    assert len(found) == 1
    # from v1.964 (row LOG5g) v1.964's sentence follows it, so it no longer ends the sub-bullet
    assert found[0].count(SENTENCE) == 1 and found[0].count(V1_962_END + " " + SENTENCE + " From v1.964 ") == 1
    # from v1.964 (row LOG5g, review iter-905 should-fix 2) the words before it, as 8.2 v1.963's Tests says
    assert found[0][:found[0].index(" " + SENTENCE)] == TESTS_AT_V1_962
    assert DESIGN.read_text(encoding="utf-8").count(RESTATED) == 1 and section_82().count(RESTATED) == 1
    assert "0x1f then 0x8b" not in found[0]


def test_the_case_the_sentence_names_is_in_the_v1_960_file_after_v1_962_s_cases():
    text = CASES.read_text(encoding="utf-8")
    tree = ast.parse(text)
    names = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
    assert names.count(NEW_TEST) == 1
    assert names[names.index(NEW_TEST) - 1] == "test_a_line_1_that_holds_the_gzip_bytes_after_its_first_byte_is_a_bad_byte"
    node = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == NEW_TEST][0]
    params = [d for d in node.decorator_list if isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "parametrize"]
    assert len(params) == 1 and ast.literal_eval(params[0].args[1]) == [b"\xff", b"\x8a"]
    body = ast.get_source_segment(text, node)
    for call in ("refused(lambda p: load_logs([p]), path, message)", "refused(load_records, path, message)",
                 "refused(load_audits, path, message)", 'run(["report", "--log", str(path)])'):
        assert body.count(call) == 1, call


def test_design_8_2_states_v1_963():
    # named test_design_8_2_ends_with_v1_963 until v1.964 (row LOG5g), whose item follows it
    lines = section_82().split("\n")
    head = [i for i, text in enumerate(lines) if text.startswith("- v1.963 tests (row LOG5e, ")]
    assert len(head) == 1
    subs = []
    for text in lines[head[0] + 1:]:
        if not text.startswith("  - "):
            break
        subs.append(text[4:].split(":", 1)[0])
    assert subs == ["Restated in place", "Case (tests/test_monitor_bad_bytes_v1_960.py)", "Code",
                    "Tests (tests/test_design_gzip_first_byte_v1_963.py)"]
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_design_bad_bytes_tests_v1_962.py): ")
    assert lines[head[0] + len(subs) + 1].startswith("- v1.964 tests (row LOG5g, ")  # from v1.964
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("review iter-904 should-fix 1", "wherever line 1 started with 0x1f, whatever byte came next",
                 "the only line 1 of its cases that started with 0x1f was a gzip file's",
                 "not its first byte alone, was held by no test", "after v1.962's",
                 "marked restated at v1.963, row LOG5e", "Its other words keep their bytes",
                 "`<path>:1: not UTF-8: byte 0x<that byte> at offset 1 of the line`", "with exit 2",
                 "It fails on the reader above and passes on v1.960's", "Code: none.", "keeps its 93 names"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body


def test_the_changelog_holds_v1_963_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_963_and_the_status_line_leads_with_it until v1.964 (row LOG5g),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_963_and_its_clause_comes_second_in_the_status_line until v1.967 (row LOG6a),
    # whose clause pushed v1.962's off, so v1.963's was the line's last, and
    # test_the_changelog_holds_v1_963_and_its_clause_ends_the_status_line until v1.968 (row LOG6c), whose clause
    # pushed v1.963's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-242] == V1_963_LINE
    assert changelog[-243].startswith("- v1.962 (2026-12-14): ")
    assert sum(line.startswith("- v1.963 ") for line in changelog) == 1
    assert V1_963_LINE.isascii() and not any(d in V1_963_LINE for d in NO_DASH)
    assert len(V1_963_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.964 (row LOG5g)
    assert CLAUSE_V1_963 not in status and "; v1.963, " not in status and "(row LOG5e)" not in status  # from v1.968
    assert "; v1.958, " not in status and "(row LOG2e)" not in status  # v1.963's clause pushed v1.958's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
