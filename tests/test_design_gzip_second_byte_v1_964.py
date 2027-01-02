"""DESIGN 8.2 v1.964 (row LOG5g, review iter-905 should-fix 1 and 2): the spec lines of one more v1.960 case.

At v1.963 every test of tests/test_monitor_bad_bytes_v1_960.py passed on a reader that named a gzip file wherever
line 1's second byte was 0x8b, whatever byte came first, since no line 1 of its cases held 0x8b second after a byte
other than 0x1f. From v1.964 that file holds a line 1 that starts with a space then 0x8b, and one with 0x1e then
0x8b, each refused as a bad byte at offset 1, and 8.2 v1.960's Tests sub-bullet names the case. And from v1.964
tests/test_design_gzip_first_byte_v1_963.py checks the sub-bullet's words before v1.963's sentence, as 8.2 v1.963's
Tests sub-bullet says it does. No function, record or message changes; tests only, so no red commit.

From v1.965 (row LOG5i) v1.965's sentence follows v1.964's in v1.960's Tests sub-bullet and v1.965's item
follows v1.964's in 8.2, so the tests that read them as last say they come before those.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CASES = ROOT / "tests" / "test_monitor_bad_bytes_v1_960.py"
V1_963_FILE = ROOT / "tests" / "test_design_gzip_first_byte_v1_963.py"
NO_DASH = ("\u2013", "\u2014")
RESTATED = "(restated at v1.964, row LOG5g)"
SENTENCE = (
    "From v1.964 it also holds a line 1 that starts with a space then 0x8b and one that starts with 0x1e then 0x8b, "
    "each named by the bad-byte message at offset 1, not the gzip message, by `load_logs`, `load_records`, "
    "`load_audits` and `model-routing report --log` (restated at v1.964, row LOG5g).")
SENTENCE_V1_963 = (
    "From v1.963 it also holds a line 1 that starts with 0x1f then 0xff and one that starts with 0x1f then 0x8a, "
    "each named by the bad-byte message at offset 1, not the gzip message, by `load_logs`, `load_records`, "
    "`load_audits` and `model-routing report --log` (restated at v1.963, row LOG5e).")
V1_964_LINE = (
    "- v1.964 (2026-12-14): tests (8.2, row LOG5g, review iter-905 should-fix 1 and 2). "
    "tests/test_monitor_bad_bytes_v1_960.py gains a case v1.960's Read states and no test held: a line 1 whose "
    "second byte is 0x8b after a first byte other than 0x1f is named 0x8b at offset 1, not a gzip file, by "
    "`load_logs`, `load_records`, `load_audits` and `report --log`, and DESIGN 8.2 v1.960's Tests sub-bullet names "
    "it; v1.963's design test now checks the sub-bullet's words before its sentence. No package module, README "
    "transcript or evidence file changes.")
CLAUSE_V1_964 = (
    "v1.964, tests: 8.2 v1.960's Tests names one more case, a line 1 whose second byte is 0x8b after a first byte "
    "other than 0x1f (0x8b named at offset 1, not a gzip file), and v1.963's design test checks the sub-bullet's "
    "words before its sentence (row LOG5g)")
NEW_TEST = "test_a_line_1_whose_second_byte_is_0x8b_after_another_first_byte_is_a_bad_byte_not_a_gzip_file"


def section_82():
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index("\n### 8.2 ")
    return design[start:design.index("\n### 8.3 ", start)]


def test_v1_960_s_tests_sub_bullet_is_restated_at_v1_964_after_v1_963_s_sentence():
    lines = section_82().split("\n")
    found = [x for x in lines if x.startswith("  - Tests (tests/test_monitor_bad_bytes_v1_960.py): ")]
    assert len(found) == 1
    # from v1.965 (row LOG5i) v1.965's sentence follows it, so it no longer ends the sub-bullet
    assert found[0].count(SENTENCE) == 1 and found[0].count(SENTENCE_V1_963 + " " + SENTENCE + " From v1.965 ") == 1
    assert DESIGN.read_text(encoding="utf-8").count(RESTATED) == 1 and section_82().count(RESTATED) == 1


def test_v1_963_s_design_test_checks_the_words_before_its_sentence():
    text = V1_963_FILE.read_text(encoding="utf-8")
    tree = ast.parse(text)
    names = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
             if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in
             ("TESTS_AT_V1_962", "SENTENCE")}
    assert names["SENTENCE"] == SENTENCE_V1_963
    found = [x for x in section_82().split("\n")
             if x.startswith("  - Tests (tests/test_monitor_bad_bytes_v1_960.py): ")]
    # from v1.965 (row LOG5i) v1.965's sentence follows, so the words through v1.964's open the sub-bullet
    assert found[0].startswith(names["TESTS_AT_V1_962"] + " " + SENTENCE_V1_963 + " " + SENTENCE + " From v1.965 ")
    node = [n for n in tree.body if isinstance(n, ast.FunctionDef)
            and n.name == "test_v1_960_s_tests_sub_bullet_is_restated_at_v1_963_after_v1_962_s_sentence"]
    assert len(node) == 1
    body = ast.get_source_segment(text, node[0])
    assert body.count('assert found[0][:found[0].index(" " + SENTENCE)] == TESTS_AT_V1_962') == 1


def test_the_case_the_sentence_names_is_in_the_v1_960_file_after_v1_963_s_case():
    text = CASES.read_text(encoding="utf-8")
    tree = ast.parse(text)
    names = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
    assert names.count(NEW_TEST) == 1
    assert names[names.index(NEW_TEST) - 1] == (
        "test_a_line_1_that_starts_with_0x1f_then_another_bad_byte_is_a_bad_byte_not_a_gzip_file")
    node = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == NEW_TEST][0]
    params = [d for d in node.decorator_list if isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "parametrize"]
    assert len(params) == 1 and ast.literal_eval(params[0].args[1]) == [b" ", b"\x1e"]
    body = ast.get_source_segment(text, node)
    for call in ('lines[0] = first + b"\\x8b" + lines[0]', 'message = bad(path, 1, "0x8b", 1)',
                 "refused(lambda p: load_logs([p]), path, message)", "refused(load_records, path, message)",
                 "refused(load_audits, path, message)", 'run(["report", "--log", str(path)])'):
        assert body.count(call) == 1, call


def test_design_8_2_states_v1_964():
    # named test_design_8_2_ends_with_v1_964 until v1.965 (row LOG5i), whose item follows it
    lines = section_82().split("\n")
    head = [i for i, text in enumerate(lines) if text.startswith("- v1.964 tests (row LOG5g, ")]
    assert len(head) == 1
    subs = []
    for text in lines[head[0] + 1:]:
        if not text.startswith("  - "):
            break
        subs.append(text[4:].split(":", 1)[0])
    assert subs == ["Restated in place", "Case (tests/test_monitor_bad_bytes_v1_960.py)",
                    "Words kept (tests/test_design_gzip_first_byte_v1_963.py)", "Code",
                    "Tests (tests/test_design_gzip_second_byte_v1_964.py)"]
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_design_gzip_first_byte_v1_963.py): ")
    assert lines[head[0] + len(subs) + 1].startswith("- v1.965 tests (row LOG5i, ")  # from v1.965
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("review iter-905 should-fix 1 and 2", "wherever line 1's second byte was 0x8b, whatever byte came first",
                 "no line 1 of its cases held 0x8b second after a byte other than 0x1f",
                 "not its second byte alone, was held by no test", "the 66 characters that end v1.962's sentence",
                 "the case below, after v1.963's", "marked restated at v1.964, row LOG5g", "Its other words keep their bytes",
                 "`<path>:1: not UTF-8: byte 0x8b at offset 1 of the line`", "with exit 2",
                 "It fails on the reader above and passes on v1.960's", "through v1.962's sentence",
                 "Code: none.", "keeps its 93 names"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body


def test_the_changelog_holds_v1_964_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_964_and_the_status_line_leads_with_it until v1.965 (row LOG5i),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_964_and_its_clause_comes_second_in_the_status_line until v1.968 (row LOG6c),
    # whose clause pushed v1.963's off, so v1.964's was the line's last, and
    # test_the_changelog_holds_v1_964_and_its_clause_ends_the_status_line until v1.969 (row LOG6g), whose clause
    # pushed v1.964's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-239] == V1_964_LINE
    assert changelog[-240].startswith("- v1.963 (2026-12-14): ")
    assert sum(line.startswith("- v1.964 ") for line in changelog) == 1
    assert V1_964_LINE.isascii() and not any(d in V1_964_LINE for d in NO_DASH)
    assert len(V1_964_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.965 (row LOG5i)
    assert CLAUSE_V1_964 not in status and "; v1.964, " not in status and "(row LOG5g)" not in status  # from v1.969
    assert "; v1.959, " not in status and "(row LOG3c)" not in status  # v1.964's clause pushed v1.959's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
