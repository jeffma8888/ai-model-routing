"""Test comments on the Status line's last clause, and 8.1 v1.658's Cells restated item, at v1.932 (row DOC102,
review iter-869 should-fix 1, nits 1 and 2).

Each version's clause pushes the oldest of the five off the Status line, so a comment that named a version's clause
as the line's last was false once the next version came, while the `endswith` it stood beside moved on with each
version. From v1.932 such a comment says the line's last clause is the one the `endswith` below names, and the
rename histories say what the line held then in the past tense. These tests read every comment of tests/*.py by
`tokenize`, a run of comment lines in a row as one text, and check that none names a version's clause as the one
that ends the line, that each restated comment is in place with an `endswith` after it, and DESIGN 8.1 v1.658's
Cells restated item (`Until v1.931`, the old cell quoted once) and its Tests item's pointer to it. No package
module, README transcript or evidence file changes.
"""

import io
import re
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
TESTS = ROOT / "tests"
NO_DASH = ("\u2013", "\u2014")
# a version's clause named as the line's last: `v1.925's`, `v1.915's (row ENSEMBLE3b)` or `v1.924's is the fifth
# and`, then the three words the pattern ends with
CLAIM = re.compile(r"v\d+\.\d+'s(?: clause)?(?: \(row [A-Za-z0-9]+\))?(?: is the \w+ and)? ends the line")
FORM = "the line's last clause is the one the endswith below names"


def _comment_blocks(path):
    """Each run of comment lines in a row as (first line number, text), the `#` and the spaces after it dropped."""
    blocks, last = [], None
    source = path.read_text(encoding="utf-8")
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type != tokenize.COMMENT:
            continue
        line, text = tok.start[0], tok.string.lstrip("#").strip()
        if blocks and last == line - 1 and source.split("\n")[line - 1].lstrip().startswith("#"):
            blocks[-1] = (blocks[-1][0], blocks[-1][1] + " " + text)
        else:
            blocks.append((line, text))
        last = line
    return blocks


def _all_blocks():
    return [(path.name, line, text) for path in sorted(TESTS.glob("*.py")) for line, text in _comment_blocks(path)]


# --- should-fix 1: no comment names a version's clause as the line's last ----------------------------------------

def test_the_claim_pattern_by_hand():
    for said in ("so v1.925's ends the line", "so v1.917's ends the line", "v1.908's ends the line",
                 "so v1.915's (row ENSEMBLE3b) ends the line", "so v1.924's is the fifth and ends the line",
                 "v1.925's is the fifth and ends the line", "v1.927's clause ends the line"):
        assert CLAIM.search(said), said
    for said in ("the v1.793 clause no longer ends the line: the BudgetExceeded clause follows it", FORM,
                 "so v1.924's was the fifth and last", "v1.926's `--sides` sub-bullet follows this one and ends the "
                 "report bullet", "whose CHANGELOG line ends the file"):
        assert not CLAIM.search(said), said


def test_no_comment_names_a_version_s_clause_as_the_line_s_last():
    found = [(name, line, text) for name, line, text in _all_blocks() if CLAIM.search(text)]
    assert found == []


def test_the_one_comment_left_that_says_ends_the_line_is_dated_and_on_another_line():
    found = [(name, text) for name, _, text in _all_blocks() if "ends the line" in text]
    assert found == [("test_rate_limited_trace.py", "from v1.808 (row T87) the v1.793 clause no longer ends the line: "
                                                    "the BudgetExceeded clause follows it")]


def test_every_comment_in_the_restated_form_has_an_endswith_after_it_in_its_test():
    count = 0
    for path in sorted(TESTS.glob("*.py")):
        lines = path.read_text(encoding="utf-8").split("\n")
        for line, text in _comment_blocks(path):
            if FORM not in text:
                continue
            count += 1
            rest = []
            for later in lines[line:]:
                if later.startswith("def ") or later.startswith("class "):
                    break
                rest.append(later)
            calls = [later for later in rest if ".endswith(" in later and not later.lstrip().startswith("#")]
            assert calls, (path.name, line)
    assert count >= 15, count


RESTATED = {
    "test_readme_current_prices_v1_928.py": [
        "v1.928's clause pushed v1.923's (row DEL1ia) off, and v1.929's (row DOC98) v1.924's; " + FORM],
    "test_evidence_workflow.py": [
        "(row ENSEMBLE3b); v1.921's pushed v1.916's (row DOC92) off; " + FORM,
        "v1.916's clause pushed v1.911's (row DOC90) off, and v1.921's v1.916's; " + FORM,
        "v1.917's clause pushed v1.912's (row ENSEMBLE1b) off, v1.918's v1.913's (row ENSEMBLE2) and v1.919's "
        "v1.914's (row ENSEMBLE3a); " + FORM,
        "v1.918's clause pushed v1.913's (row ENSEMBLE2) off and v1.919's v1.914's (row ENSEMBLE3a); " + FORM,
        "v1.921's clause pushed v1.916's (row DOC92) off and v1.922's v1.917's (row DOC93); " + FORM],
    "test_executor_deadline.py": ["from v1.912 (row ENSEMBLE1b), whose clause pushed v1.907's off; " + FORM],
    "test_provider_shape_redaction.py": ["from v1.912 (row ENSEMBLE1b), whose clause pushed v1.907's off; " + FORM],
    "test_executor_deadline_delegated.py": ["from v1.898 (row DOC82), whose clause pushed this one off; " + FORM],
    "test_report_sides_handoff.py": [
        "named test_the_status_line_holds_v1_924_last until v1.929 (row DOC98), whose clause pushed v1.924's off "
        "named test_the_status_line_holds_v1_924_third until v1.928 (row DOC99), whose clause pushed v1.923's off, "
        "so v1.924's was the fifth and last"],
    "test_report_side_costs.py": [
        "named test_the_changelog_holds_v1_925_and_its_clause_comes_second_in_the_status_line until v1.929 (row "
        "DOC98), whose clause pushed v1.924's off, so v1.925's was the fifth and last"],
}


def test_each_restated_comment_is_in_place():
    for name, wanted in RESTATED.items():
        texts = [text for _, text in _comment_blocks(TESTS / name)]
        for said in wanted:
            assert sum(said in text for text in texts) == 1, (name, said)


# --- nits 1 and 2: 8.1 v1.658's Cells restated item and its Tests item ------------------------------------------

def _v1_658_items():
    design = DESIGN.read_text(encoding="utf-8")
    lines = design[design.index("### 8.1 "):design.index("### 8.2 ")].split("\n")
    [head] = [n for n, line in enumerate(lines) if line.startswith("- v1.658 the record format (row LOG1): ")]
    end = next(n for n in range(head + 1, len(lines)) if not lines[n].startswith("  - "))
    return lines[head + 1:end]


def test_the_cells_restated_item_says_until_v1_931_and_quotes_the_old_cell_once():
    [item] = [line for line in _v1_658_items() if line.startswith("  - Cells restated (v1.931, ")]
    assert item.count(" Until v1.931 the `Carried by` cells of `root_input_tokens`, `root_output_tokens`, "
                      "`leaf_input_tokens` and `leaf_output_tokens` said `an attempt record of `.call_pair``, untrue "
                      "from v1.685 of a `.call_delegated` hand-off given a `harness` (v1.678 below), and from v1.931 "
                      "they name that hand-off's attempt records too; ") == 1
    assert item.count("an attempt record of `.call_pair`") == 1 and "|" not in item
    assert "At v1.931 the" not in item and "named the attempt records of `.call_pair` alone" not in item
    assert item.endswith(" (restated at v1.932, row DOC102, review iter-869 nit 1: its second sentence opened "
                         "`At v1.931` and gave the old cell in other words).")
    assert item.isascii() and not any(d in item for d in NO_DASH)
    # the old cell is quoted in this item alone: no table row holds it
    assert "| an attempt record of `.call_pair` |" not in DESIGN.read_text(encoding="utf-8")


def test_the_tests_item_points_to_the_cells_restated_item_below_it():
    items = _v1_658_items()
    [tests] = [n for n, line in enumerate(items) if line.startswith("  - Tests (tests/test_record_keys.py): ")]
    [cells] = [n for n, line in enumerate(items) if line.startswith("  - Cells restated (v1.931, ")]
    assert tests < cells
    assert items[tests].endswith(" The other cells are read against the dated bullets, not tested, but for the four "
                                 "side keys' cells, tested from v1.931 as the Cells restated item below says "
                                 "(pointer added at v1.932, row DOC102, review iter-869 nit 2).")
    assert items[tests].count("Cells restated") == 1 and items[tests].isascii()


# --- CHANGELOG and Status ----------------------------------------------------------------------------------------

def test_the_changelog_holds_v1_932_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_932_and_its_clause_comes_second_in_the_status_line until v1.936 (row
    # REC6), whose clause pushed v1.931's off
    # named test_the_changelog_ends_with_v1_932_and_the_status_line_leads_with_it until v1.933 (row DOC100), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]
    assert last == (
        "- v1.932 (2026-12-13): docs and tests (8.1, row DOC102, review iter-869 should-fix 1, nits 1 and 2). The "
        "test comments that named a version's clause as the Status line's last, each false once a later clause "
        "came, say instead that the line's last clause is the one the `endswith` below names; 8.1 v1.658's Cells "
        "restated item, restated in place, says `Until v1.931` and quotes the old cell, and its Tests item points "
        "to it. No package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.932 ") for line in changelog) == 1
    assert changelog[-6].startswith("- v1.931 (2026-12-12): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.936, 2026-12-13 (v1.936, ")  # from v1.933 (row DOC100)
    assert status.count(
        "(row DOC100); v1.932, docs and tests: the test comments that named a version's clause as the Status "
        "line's last say the `endswith` below names it, and 8.1 v1.658's Cells restated item quotes the old cell "
        "(row DOC102); earlier versions are in CHANGELOG.md)") == 1  # from v1.936 (row REC6)
    assert "; v1.931, " not in status and "(row DOC101)" not in status  # from v1.936 (row REC6)
    # v1.932's clause pushed v1.927's (row DEL1ic2) off; the line's last clause is the one the endswith below names
    assert "; v1.927, " not in status and "(row DEL1ic2)" not in status
    assert status.endswith(" (row DOC102); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
