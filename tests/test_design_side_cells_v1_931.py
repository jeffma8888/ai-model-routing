"""DESIGN 8.1's Attempt records table restated at v1.931 (row DOC101, review iter-867 nits 1 and 2).

The `Carried by` cells of the four side keys named the attempt records of `.call_pair` alone, untrue from v1.685,
whose `.call_delegated` given a `harness` writes them on every attempt too (7 v1.685), as 8.1 v1.678 has said since
v1.929. A table row holds no marker, so 8.1 v1.658 gains an item that says where a restated cell is named. These tests
read the four cells and that item, check that the records of both writers hold the four keys and that those of a
plain `.call` and of a hand-off given no `harness` hold none, and pin nit 2's restated comments, the CHANGELOG line
and the Status line. No package module changes.
"""

from pathlib import Path

from model_routing import Completion, FakeProvider
from test_call_delegated_pair import BRIEF, SIZES, executor
from test_design_side_records_v1_929 import FOUR
from test_report_sides import pair_log
from test_report_sides_handoff import handoff_log
from test_select_pair import router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
TESTS = ROOT / "tests"
NO_DASH = ("\u2013", "\u2014")
CELL = "an attempt record of `.call_pair` or of a `.call_delegated` hand-off given a `harness`"


def _design():
    return DESIGN.read_text(encoding="utf-8")


def _eight1():
    design = _design()
    return design[design.index("### 8.1 "):design.index("### 8.2 ")]


def _attempt_rows():
    text = _eight1()
    rows = text.split("\nAttempt records:\n\n| Key | JSON type | Carried by | Since |\n|---|---|---|---|\n", 1)[1]
    return rows.split("\n\n", 1)[0].split("\n")


# --- the four cells (nit 1) --------------------------------------------------------------------------------------

def test_the_four_cells_name_both_writers():
    rows = _attempt_rows()
    assert FOUR == ["root_input_tokens", "root_output_tokens", "leaf_input_tokens", "leaf_output_tokens"]
    for key in FOUR:
        assert rows.count(f"| `{key}` | integer | {CELL} | v1.678 |") == 1, key
    # the four rows stay together, right after `tool_cost_usd`'s and before `budget_moves`'s
    i = next(n for n, row in enumerate(rows) if row.startswith("| `root_input_tokens` |"))
    assert [row.split(" | ")[0] for row in rows[i - 1:i + 5]] == [
        "| `tool_cost_usd`", "| `root_input_tokens`", "| `root_output_tokens`", "| `leaf_input_tokens`",
        "| `leaf_output_tokens`", "| `budget_moves`"]
    assert "| an attempt record of `.call_pair` |" not in _design()
    assert _design().count(CELL) == 4


def test_the_records_of_both_writers_hold_the_four_keys():
    hand_offs = handoff_log()
    delegated = [r for r in hand_offs if r["tags"].get("delegated") == "true"]
    assert len(delegated) == 3 and all(all(k in r for k in FOUR) for r in delegated)
    records, _, plain = pair_log()
    pairs = [r for r in records if r["model"] != plain]
    assert pairs and all(all(k in r for k in FOUR) for r in pairs)
    assert all(r["tags"].get("delegated") is None for r in pairs)


def test_a_plain_call_and_a_hand_off_given_no_harness_hold_none_of_them():
    records, _, plain = pair_log()
    plain_records = [r for r in records if r["model"] == plain]
    assert len(plain_records) == 1 and not any(k in plain_records[0] for k in FOUR)
    rt = router()
    decision = rt.decide_delegation("t", "r/strong", **{**SIZES, "context_tokens": 50_000})
    answer = {"l/cheap": lambda m: Completion("ok", 900, 120), "r/weak": lambda m: Completion("ok", 50, 5)}
    ex, monitor, _ = executor(rt, FakeProvider(dict(answer)))
    ex.call_delegated(decision, BRIEF, tags={"k": "v"})
    hand_off = monitor.records
    assert hand_off and all(r["tags"].get("delegated") == "true" for r in hand_off)
    assert not any(k in r for r in hand_off for k in FOUR)


# --- the v1.658 item on a restated cell --------------------------------------------------------------------------

def test_8_1_v1_658_says_where_a_restated_cell_is_named():
    lines = _eight1().split("\n")
    [i] = [n for n, line in enumerate(lines) if line.startswith("  - Cells restated (v1.931, ")]
    # restated at v1.932 (row DOC102, review iter-869 nit 1): `Until v1.931` and the old cell quoted, where it said
    # `At v1.931` and gave the old cell in other words (tests/test_status_last_clause_v1_932.py)
    assert lines[i] == (
        "  - Cells restated (v1.931, row DOC101, review iter-867 nit 1): a table row holds no marker, so a cell "
        "restated in place is named in this item, with what it said and what it says now, and in the CHANGELOG "
        "line of the version that restates it. Until v1.931 the `Carried by` cells of `root_input_tokens`, "
        "`root_output_tokens`, `leaf_input_tokens` and `leaf_output_tokens` said `an attempt record of "
        "`.call_pair``, untrue from v1.685 of a `.call_delegated` hand-off given a `harness` (v1.678 below), "
        "and from v1.931 they name that hand-off's attempt records too; tests/test_design_side_cells_v1_931.py "
        "reads the four cells and checks that the records of both writers hold the four keys, so those cells are "
        "tested beside the ones the Tests item above names (restated at v1.932, row DOC102, review iter-869 nit "
        "1: its second sentence opened `At v1.931` and gave the old cell in other words).")
    # the last item of v1.658's bullet: after its Not-in-this-version item, before v1.678's bullet
    assert lines[i - 1].startswith("  - Not in this version: a check of a record in the package ")
    assert lines[i + 1].startswith("- v1.678 `root_input_tokens`, `root_output_tokens`, ")
    head = next(n for n in range(i, -1, -1) if lines[n].startswith("- v1."))
    assert lines[head].startswith("- v1.658 the record format (row LOG1): ")
    assert lines[i].isascii() and not any(d in lines[i] for d in NO_DASH)


def test_8_1_v1_678_s_bullet_keeps_its_v1_929_words():
    [line] = [line for line in _eight1().split("\n") if line.startswith("- v1.678 `root_input_tokens`, ")]
    assert line.count("on every attempt record `.call_pair` writes, and from v1.685 on every one `.call_delegated` "
                      "given a `harness` writes") == 1
    assert line.endswith("`No other record has them` was untrue of a hand-off given a `harness`).")


# --- nit 2: the comments name no last clause a later version moves ----------------------------------------------

def test_the_two_comments_name_no_line_s_last_clause():
    sides = (TESTS / "test_report_sides.py").read_text(encoding="utf-8")
    v1_927 = (TESTS / "test_readme_report_sides_v1_927.py").read_text(encoding="utf-8")
    assert "v1.924's ends the line" not in sides and "v1.924's ends the" not in v1_927
    assert "v1.923's ends the line" not in sides and "v1.920's ends the line" not in sides
    assert sides.count("    # v1.928's clause (row DOC99) pushed v1.923's (row DEL1ia) off\n") == 1
    assert v1_927.count("    # v1.927's clause pushed v1.922's (row ENSEMBLE4c) off, and v1.928's v1.923's (row "
                        "DEL1ia); the line's last\n    # clause is the one the endswith below names\n") == 1


# --- CHANGELOG and Status ----------------------------------------------------------------------------------------

def test_the_changelog_holds_v1_931_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_931_and_its_clause_comes_second_in_the_status_line until v1.935 (row
    # REC4), whose clause pushed v1.930's off
    # named test_the_changelog_ends_with_v1_931_and_the_status_line_leads_with_it until v1.932 (row DOC102), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]
    assert last == (
        "- v1.931 (2026-12-12): docs and tests (8.1, row DOC101, review iter-867 nits 1 and 2). The four side keys' "
        "`Carried by` cells in 8.1's Attempt records table, restated in place, name the attempt records of a "
        "`.call_delegated` hand-off given a `harness` beside `.call_pair`'s, where they named `.call_pair`'s alone, "
        "untrue from v1.685, and 8.1 v1.658 says a cell restated in place is named with its old words in 8.1 and "
        "in its version's CHANGELOG line, since a table row holds no marker. No package module, README transcript "
        "or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.931 ") for line in changelog) == 1
    assert changelog[-6].startswith("- v1.930 (2026-12-12): ")
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.935, 2026-12-13 (v1.935, ")  # from v1.932 (row DOC102)
    assert status.count(
        "(row DOC102); v1.931, docs and tests: the four side keys' `Carried by` cells in 8.1's Attempt records "
        "table name the hand-off records given a `harness` beside `.call_pair`'s (row DOC101); earlier versions are "
        "in CHANGELOG.md)") == 1  # from v1.935 (row REC4)
    assert "; v1.930, " not in status and "(row PRICE1f)" not in status  # from v1.935 (row REC4)
    # v1.931's clause pushed v1.926's (row DEL1ic1) off; the line's last clause is the one the endswith below names
    assert "; v1.926, " not in status and "(row DEL1ic1)" not in status
    assert status.endswith(" (row DOC101); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
