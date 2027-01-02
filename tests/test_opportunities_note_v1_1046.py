"""DESIGN 10 v1.1046 (row OPP3a, review iter-1002 should-fix 1 and 2, nits 1 to 3): the savings note's pins.

v1.1037's tests left two mutants of the note's condition alive: a test of the target's truth, `if target and rows:`,
since every run with a row used a target of 0.001, and a note printed after the header alone under `--stats`, since
tests/test_opportunities_route.py's `body` stops at the first empty line. From v1.1046
tests/test_opportunities_note_v1_1037.py runs a target of 0 on a log with a row and checks its NOTE against
`model_routing.cli._SAVING_NOTE`, and the route file's run with no routed record counts two lines; no code changes.
This file pins DESIGN 10 v1.1037's sentence restated in place, its added sentences, the CHANGELOG line and the Status
line.
"""

from pathlib import Path

import test_opportunities_note_v1_1037 as v1_1037

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
# v1.1037's sentence on the empty line, to v1.1045
OLD = (
    "The empty line sets it off from the rows, as `demo` sets off its last line, and each of the table's lines keeps "
    'its bytes.')
RESTATED = (
    "The empty line sets it off from the rows, and each of the table's lines keeps its bytes; the table's lines are "
    'those of stdout up to its first empty line, or all of them when it has none, so a reader that takes the rows by '
    'position, from the third line on, stops at that empty line (restated at v1.1046, row OPP3a, review iter-1002 nits '
    "1 and 2, where this sentence also likened the empty line to `demo`'s, though `demo` puts one before each block "
    'after its first, and did not say where the table ends).')
ADDED = (
    ' The note follows any target the option accepts, 0 included, since the code asks whether a target was given and '
    'not whether it is nonzero. Tests: tests/test_opportunities_note_v1_1037.py runs `--target-cost-per-call 0` on a '
    "log with a row, its last two lines the empty line and the note, so a code that tests the target's truth fails it, "
    "and checks its note against `model_routing.cli._SAVING_NOTE`; tests/test_opportunities_route.py's run of `--stats`"
    ' with a target of 0 on a log with no routed record finds two lines, the header and its rule, so a note printed '
    'there fails it; tests/test_opportunities_note_v1_1046.py pins these words, the CHANGELOG line and the Status line '
    '(sentences added at v1.1046, row OPP3a, review iter-1002 should-fix 1 and 2 and nit 3).')
LINE = (
    '- v1.1046 (2026-12-19): docs and tests (10, row OPP3a, review iter-1002 should-fix 1 and 2, nits 1 to 3). DESIGN '
    "10 v1.1037 says the savings table's lines end at stdout's first empty line and no longer likens that line to "
    "`demo`'s; tests pin the note after a table with a row under a target of 0 and no note under `--stats` with a "
    'target and no routed record, and check the note against `_SAVING_NOTE`. No code or README transcript changes.')
CLAUSE = (
    'v1.1046, docs and tests: DESIGN 10 says where the savings table ends, and tests pin the note under a target of 0 '
    "with a row and no note under `--stats` with a target and no routed record, where a test of the target's truth, or "
    'a note there, passed every v1.1037 test (row OPP3a)')


def item():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1037 the savings note (row OPP3, ")]
    assert lines[at - 1].startswith("  - v1.646 ") and lines[at + 1].startswith("  - v1.689 ")
    return lines[at]


def test_the_v1_1037_sub_bullet_restates_its_sentence_on_the_empty_line_in_place():
    ten = item()
    assert ten.count(RESTATED) == 1 and OLD not in ten and "as `demo` sets off" not in ten
    assert "so it holds with `--stats` too. " + RESTATED + " A table with no row, " in ten
    assert RESTATED.startswith("The empty line sets it off from the rows, and each of the table's lines keeps its "
                               "bytes")
    assert RESTATED.isascii() and not any(d in RESTATED for d in NO_DASH)


def test_the_v1_1037_sub_bullet_ends_with_the_added_sentences():
    ten = item()
    assert ten.endswith(" is of its output less the empty line and the note." + ADDED)
    assert ten == v1_1037.TEN
    assert ADDED.isascii() and not any(d in ADDED for d in NO_DASH) and len(ten.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1046_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1046_and_the_status_line_leads_with_it until v1.1047 (row ARGS3b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1046_and_its_clause_comes_second_in_the_status_line until v1.1050 (row ARGS6),
    # whose clause made v1.1046's the line's last, and
    # test_the_changelog_holds_v1_1046_and_its_clause_ends_the_status_line until v1.1051 (row ARGS6a),
    # whose clause pushed v1.1046's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-155] == LINE
    assert changelog[-156].startswith("- v1.1045 (2026-12-19): ")
    assert changelog[-154].startswith("- v1.1047 (2026-12-19): ")  # from v1.1047 (row ARGS3b)
    assert sum(x.startswith("- v1.1046 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1046, " not in status and "(row OPP3a)" not in status  # from v1.1051 (row ARGS6a)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1041, " not in status and "(row DOC117)" not in status
    assert "; v1.1042, " not in status and "(row ARGS3a)" not in status  # from v1.1047 (row ARGS3b)
    assert "; v1.1045, " not in status and "(row ARGS4b)" not in status  # from v1.1050 (row ARGS6)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
