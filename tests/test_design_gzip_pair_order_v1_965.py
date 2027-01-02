"""DESIGN 8.2 v1.965 (row LOG5i, review iter-906 should-fix 1 and 2): the spec lines of one more v1.960 case.

At v1.964 every test of tests/test_monitor_bad_bytes_v1_960.py passed on a reader that named a gzip file wherever
line 1 started with 0x1f and held 0x8b anywhere after it, and on one that named it for 0x8b then 0x1f too, since no
line 1 of its cases started with 0x1f and held 0x8b past its second byte, and none started with 0x8b. From v1.965
that file holds a line 1 that starts with 0x1f, a space, then 0x8b (refused as a bad byte at offset 2) and one that
starts with 0x8b then 0x1f (at offset 0), and 8.2 v1.960's Tests sub-bullet names the case. And from v1.965 8.2
v1.964's Tests sub-bullet names its check of v1.963's design test. No function, record or message changes; tests
only, so no red commit.

From v1.966 (row LOG6) v1.966's sentence follows v1.965's in v1.960's Tests sub-bullet and v1.966's item
follows v1.965's in 8.2, so the tests that read them as last say they come before those.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CASES = ROOT / "tests" / "test_monitor_bad_bytes_v1_960.py"
V1_964_FILE = ROOT / "tests" / "test_design_gzip_second_byte_v1_964.py"
NO_DASH = ("\u2013", "\u2014")
RESTATED = "(restated at v1.965, row LOG5i)"
SENTENCE = (
    "From v1.965 it also holds a line 1 that starts with 0x1f, a space, then 0x8b (0x8b named at offset 2) and one "
    "that starts with 0x8b then 0x1f (0x8b named at offset 0), each named by the bad-byte message, not the gzip "
    "message, by `load_logs`, `load_records`, `load_audits` and `model-routing report --log` (restated at v1.965, "
    "row LOG5i).")
SENTENCE_V1_964 = (
    "From v1.964 it also holds a line 1 that starts with a space then 0x8b and one that starts with 0x1e then 0x8b, "
    "each named by the bad-byte message at offset 1, not the gzip message, by `load_logs`, `load_records`, "
    "`load_audits` and `model-routing report --log` (restated at v1.964, row LOG5g).")
TESTS_V1_964_HEAD = (
    "  - Tests (tests/test_design_gzip_second_byte_v1_964.py): the restated sentence and its mark, v1.963's sentence "
    "before it, ")
CLAUSE_ADDED = ("v1.963's design test's check of the words before that sentence (its `TESTS_AT_V1_962` and the assert "
                "that reads it), ")
TESTS_V1_964_TAIL = "the case in the v1.960 file after v1.963's, and the spec, CHANGELOG and Status lines"
V1_964_CHECK = "test_v1_963_s_design_test_checks_the_words_before_its_sentence"
V1_965_LINE = (
    "- v1.965 (2026-12-14): tests (8.2, row LOG5i, review iter-906 should-fix 1 and 2). "
    "tests/test_monitor_bad_bytes_v1_960.py gains a case v1.960's Read states and no test held: a line 1 that starts "
    "with 0x1f, a space, then 0x8b is named 0x8b at offset 2, and one that starts with 0x8b then 0x1f is named 0x8b "
    "at offset 0, not a gzip file, by `load_logs`, `load_records`, `load_audits` and `report --log`, and DESIGN 8.2 "
    "v1.960's Tests sub-bullet names it; v1.964's Tests sub-bullet names its check of v1.963's design test. No "
    "package module, README transcript or evidence file changes.")
CLAUSE_V1_965 = (
    "v1.965, tests: 8.2 v1.960's Tests names two more cases, a line 1 that starts with 0x1f and holds 0x8b later and "
    "one that starts with 0x8b then 0x1f (0x8b named at its offset, not a gzip file), and v1.964's Tests names its "
    "check of v1.963's design test (row LOG5i)")
NEW_TEST = "test_a_line_1_that_holds_0x1f_and_0x8b_not_side_by_side_in_order_is_a_bad_byte_not_a_gzip_file"


def section_82():
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index("\n### 8.2 ")
    return design[start:design.index("\n### 8.3 ", start)]


def test_v1_960_s_tests_sub_bullet_is_restated_at_v1_965_after_v1_964_s_sentence():
    lines = section_82().split("\n")
    found = [x for x in lines if x.startswith("  - Tests (tests/test_monitor_bad_bytes_v1_960.py): ")]
    assert len(found) == 1
    # from v1.966 (row LOG6) v1.966's sentence follows it, so it no longer ends the sub-bullet
    assert found[0].count(SENTENCE) == 1 and found[0].count(SENTENCE_V1_964 + " " + SENTENCE + " From v1.966 ") == 1
    assert found[0].count(RESTATED) == 1


def test_v1_964_s_tests_sub_bullet_names_its_check_of_v1_963_s_design_test():
    lines = section_82().split("\n")
    found = [x for x in lines if x.startswith("  - Tests (tests/test_design_gzip_second_byte_v1_964.py): ")]
    assert len(found) == 1
    assert found[0] == TESTS_V1_964_HEAD + CLAUSE_ADDED + TESTS_V1_964_TAIL + " " + RESTATED + "."
    # its other words keep their bytes: the clause and the mark taken out give v1.964's text
    assert found[0].replace(CLAUSE_ADDED, "").replace(" " + RESTATED, "") == TESTS_V1_964_HEAD + TESTS_V1_964_TAIL + "."
    assert DESIGN.read_text(encoding="utf-8").count(RESTATED) == 2 and section_82().count(RESTATED) == 2
    # the clause names what that test reads: v1.963's file's TESTS_AT_V1_962 and the assert that compares it
    text = V1_964_FILE.read_text(encoding="utf-8")
    node = [n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == V1_964_CHECK]
    assert len(node) == 1
    body = ast.get_source_segment(text, node[0])
    assert body.count('names["TESTS_AT_V1_962"]') == 1 and body.count("V1_963_FILE.read_text") == 1
    assert body.count('found[0][:found[0].index(\" \" + SENTENCE)] == TESTS_AT_V1_962') == 1


def test_the_case_the_sentence_names_is_in_the_v1_960_file_after_v1_964_s_case():
    text = CASES.read_text(encoding="utf-8")
    tree = ast.parse(text)
    names = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
    assert names.count(NEW_TEST) == 1
    assert names[names.index(NEW_TEST) - 1] == (
        "test_a_line_1_whose_second_byte_is_0x8b_after_another_first_byte_is_a_bad_byte_not_a_gzip_file")
    node = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == NEW_TEST][0]
    params = [d for d in node.decorator_list if isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "parametrize"]
    assert len(params) == 1 and ast.literal_eval(params[0].args[1]) == [(b"\x1f \x8b", 2), (b"\x8b\x1f", 0)]
    body = ast.get_source_segment(text, node)
    for call in ("lines[0] = start + lines[0]", 'message = bad(path, offset, "0x8b", 1)',
                 "refused(lambda p: load_logs([p]), path, message)", "refused(load_records, path, message)",
                 "refused(load_audits, path, message)", 'run(["report", "--log", str(path)])'):
        assert body.count(call) == 1, call


def test_design_8_2_states_v1_965():
    # named test_design_8_2_ends_with_v1_965 until v1.966 (row LOG6), whose item follows it
    lines = section_82().split("\n")
    head = [i for i, text in enumerate(lines) if text.startswith("- v1.965 tests (row LOG5i, ")]
    assert len(head) == 1
    subs = []
    for text in lines[head[0] + 1:]:
        if not text.startswith("  - "):
            break
        subs.append(text[4:].split(":", 1)[0])
    assert subs == ["Restated in place", "Case (tests/test_monitor_bad_bytes_v1_960.py)", "Code",
                    "Tests (tests/test_design_gzip_pair_order_v1_965.py)"]
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_design_gzip_second_byte_v1_964.py): ")
    assert lines[head[0] + len(subs) + 1].startswith("- v1.966 a gzip-compressed log (row LOG6; ")  # from v1.966
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("review iter-906 should-fix 1 and 2", "started with 0x1f and held 0x8b anywhere after it",
                 "named it for 0x8b then 0x1f too", "held 0x8b past its second byte, and none started with 0x8b",
                 "in that order and side by side, was held by no test", "named no word of its test",
                 "the case below, after v1.964's", "a clause naming its check of v1.963's design test",
                 "marked restated at v1.965, row LOG5i", "Their other words keep their bytes",
                 "`<path>:1: not UTF-8: byte 0x8b at offset 2 of the line`",
                 "`<path>:1: not UTF-8: byte 0x8b at offset 0 of the line`", "with exit 2",
                 "It fails on the readers above and passes on v1.960's", "Code: none.", "keeps its 93 names",
                 "the two restated texts and their marks"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body


def test_the_changelog_holds_v1_965_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_965_and_the_status_line_leads_with_it until v1.966 (row LOG6),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_965_and_its_clause_comes_second_in_the_status_line until v1.969 (row LOG6g),
    # whose clause pushed v1.964's off, so v1.965's was the line's last, and
    # test_the_changelog_holds_v1_965_and_its_clause_ends_the_status_line until v1.970 (row LOG6b), whose clause
    # pushed v1.965's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-240] == V1_965_LINE
    assert changelog[-241].startswith("- v1.964 (2026-12-14): ")
    assert sum(line.startswith("- v1.965 ") for line in changelog) == 1
    assert V1_965_LINE.isascii() and not any(d in V1_965_LINE for d in NO_DASH)
    assert len(V1_965_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.966 (row LOG6)
    assert CLAUSE_V1_965 not in status and "; v1.965, " not in status and "(row LOG5i)" not in status  # from v1.970
    assert "; v1.960, " not in status and "(row LOG5)" not in status  # v1.965's clause pushed v1.960's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
