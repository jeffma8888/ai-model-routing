"""DESIGN 8.2 v1.962 (row LOG5b, review iter-902 should-fix 2 to 4): the spec lines of four new v1.960 cases.

At v1.961 every test of tests/test_monitor_bad_bytes_v1_960.py passed on a reader that counted a bad byte's offset in
characters, on one that named a line's last bad byte, and on one that named a gzip file on any line or wherever line 1
held 0x1f 0x8b. From v1.962 that file holds four cases that fail on each, and 8.2 v1.960's Tests sub-bullet names
them. No function, record or message changes; tests only, so no red commit.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CASES = ROOT / "tests" / "test_monitor_bad_bytes_v1_960.py"
NO_DASH = ("\u2013", "\u2014")
RESTATED = "(restated at v1.962, row LOG5b)"
SENTENCE = (
    "From v1.962 it also holds a line whose bad byte follows a two-byte character (the offset counted in bytes, "
    "not characters), a line that holds 0xfe then 0xff and one that holds 0xff then 0xfe (the first named), a "
    "line 3 that starts with 0x1f 0x8b (`not UTF-8: byte 0x8b at offset 1`, not the gzip message) and a line 1 "
    "that holds 0x1f 0x8b after its first byte, named by the bad-byte message too (restated at v1.962, row "
    "LOG5b).")
TESTS_AT_V1_961 = (
    "  - Tests (tests/test_monitor_bad_bytes_v1_960.py): a byte 0xff on line 3 by `load_records`, `load_logs` "
    "and `load_audits` (refused, the file, line 3, the byte and its offset named), with `\\r\\n` and `\\r` line "
    "ends too; a cut multibyte character ending a file with no line end, and a marked line that holds a bad "
    "byte, by `load_logs` (refused, no warning); a gzip-compressed log alone and as the first of three files, "
    "by `load_logs` and `model-routing report --log` (named gzip-compressed, exit 2); `report --log` on a log "
    "with a bad byte on line 3 among two files (exit 2, the file and line named); a log with `\\r\\n` line ends "
    "and one that holds a UTF-8 character outside ASCII (read as before); the readers' signatures and "
    "`model_routing.__all__` (unchanged); and the spec, CHANGELOG and Status lines.")
V1_962_LINE = (
    "- v1.962 (2026-12-14): tests (8.2, row LOG5b, review iter-902 should-fix 2 to 4). "
    "tests/test_monitor_bad_bytes_v1_960.py gains four cases v1.960's Read states and no test held: a bad byte "
    "after a two-byte character, its offset counted in bytes; a line with two bad bytes, the first named; and "
    "0x1f 0x8b at line 3's start or after line 1's first byte, each named a bad byte, not a gzip file, and "
    "DESIGN 8.2 v1.960's Tests sub-bullet names them. No package module, README transcript or evidence file "
    "changes.")
CLAUSE_V1_962 = (
    "v1.962, tests: 8.2 v1.960's Tests names four more cases, a bad byte after a two-byte character (its offset "
    "counted in bytes), a line with two bad bytes (the first named) and 0x1f 0x8b at line 3's start or after "
    "line 1's first byte (named a bad byte, not a gzip file) (row LOG5b)")
NEW_TESTS = ["test_the_offset_is_counted_in_bytes_after_a_two_byte_character",
             "test_a_line_with_two_bad_bytes_names_the_first",
             "test_a_line_3_that_starts_with_the_gzip_bytes_is_a_bad_byte_not_a_gzip_file",
             "test_a_line_1_that_holds_the_gzip_bytes_after_its_first_byte_is_a_bad_byte"]


def section_82():
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index("\n### 8.2 ")
    return design[start:design.index("\n### 8.3 ", start)]


def test_v1_960_s_tests_sub_bullet_is_restated_at_v1_962_and_keeps_its_other_words():
    lines = section_82().split("\n")
    found = [x for x in lines if x.startswith("  - Tests (tests/test_monitor_bad_bytes_v1_960.py): ")]
    assert len(found) == 1
    # from v1.963 (row LOG5e) v1.963's sentence follows it, so it no longer ends the sub-bullet
    assert found[0].count(SENTENCE) == 1 and found[0].count(" " + SENTENCE + " From v1.963 ") == 1
    assert found[0][:found[0].index(" " + SENTENCE)] == TESTS_AT_V1_961
    assert DESIGN.read_text(encoding="utf-8").count(RESTATED) == 1 and section_82().count(RESTATED) == 1


def test_the_cases_the_sentence_names_are_in_the_v1_960_file():
    tree = ast.parse(CASES.read_text(encoding="utf-8"))
    names = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
    assert [name for name in names if name in NEW_TESTS] == NEW_TESTS
    first = names.index("test_the_first_bad_byte_of_the_line_is_named_with_its_own_offset")
    assert names[first + 1:first + 5] == NEW_TESTS


def test_design_8_2_states_v1_962():
    # named test_design_8_2_ends_with_v1_962 until v1.963 (row LOG5e), whose item follows it
    lines = section_82().split("\n")
    head = [i for i, text in enumerate(lines) if text.startswith("- v1.962 tests (row LOG5b, ")]
    assert len(head) == 1
    subs = []
    for text in lines[head[0] + 1:]:
        if not text.startswith("  - "):
            break
        subs.append(text[4:].split(":", 1)[0])
    assert subs == ["Restated in place", "Cases (tests/test_monitor_bad_bytes_v1_960.py)", "Code",
                    "Tests (tests/test_design_bad_bytes_tests_v1_962.py)"]
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_monitor_cut_line_utf8_v1_961.py): ")
    assert lines[head[0] + len(subs) + 1].startswith("- v1.963 tests (row LOG5e, ")  # from v1.963
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("review iter-902 should-fix 2 to 4", "counted a bad byte's offset in characters, not bytes",
                 "named a line's last bad byte, not its first", "wherever line 1 held 0x1f 0x8b",
                 "three rules v1.960's Read states were held by no test", "marked restated at v1.962, row LOG5b",
                 "Its other words keep their bytes", "one more than its index in characters",
                 "`<path>:3: not UTF-8: byte 0x8b at offset 1 of the line`",
                 "Each fails on one of the three readers above and passes on v1.960's", "Code: none.",
                 "keeps its 93 names"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body


def test_the_changelog_holds_v1_962_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_962_and_the_status_line_leads_with_it until v1.963 (row LOG5e),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_962_and_its_clause_comes_second_in_the_status_line until v1.966 (row LOG6),
    # whose clause pushed v1.961's off, so v1.962's was the line's last, and
    # test_the_changelog_holds_v1_962_and_its_clause_ends_the_status_line until v1.967 (row LOG6a), whose clause
    # pushed v1.962's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-241] == V1_962_LINE
    assert changelog[-242].startswith("- v1.961 (2026-12-14): ")
    assert sum(line.startswith("- v1.962 ") for line in changelog) == 1
    assert V1_962_LINE.isascii() and not any(d in V1_962_LINE for d in NO_DASH)
    assert len(V1_962_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.963 (row LOG5e)
    assert CLAUSE_V1_962 not in status and "; v1.962, " not in status and "(row LOG5b)" not in status  # from v1.967
    assert "; v1.961, " not in status and "(row LOG5a)" not in status  # from v1.966 (row LOG6)
    assert "; v1.957, " not in status and "(row LOG2d)" not in status  # v1.962's clause pushed v1.957's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
