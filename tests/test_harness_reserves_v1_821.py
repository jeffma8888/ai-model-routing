"""DESIGN 7 and 8.3 v1.821 (row T100, review iter-722 nits 1 to 7): v1.819's wordings of the reserving harness.

7 v1.818 cites v1.681 beside v1.678 for a let-out refusal's settled hold, says a late refusal's move shows only on
records written after it, and says what the docstrings of `Executor`, `.call_pair` and `.call_delegated` state rather
than "say so"; its Tests clause moves, word for word, to a v1.821 sub-bullet that now ends 7, which leaves v1.818's
sub-bullet room under the 6,000 bytes its pins allow; 8.3 v1.815's Not-in-this-version bullet points to a call a
reserving harness's refusals end; tests/test_harness_reserves_pins.py drops an unused import and
tests/test_throttle_records.py a muddled comment. No behaviour changes, so every test here reads a file.
"""

import ast
import inspect
from pathlib import Path

from model_routing import Executor

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
V1_818 = "  - v1.818 a harness reserves its own side calls (row BUDGET6, review iter-693 should-fix 3): "
V1_821 = "  - v1.821 the tests of v1.818's reserving harness (row T100, review iter-722 nit 4): "
# v1.819's Tests clause of the v1.818 sub-bullet, as it stood at v1.820, less its final period
TESTS_V1_819 = (
    "Tests (tests/test_harness_reserves.py): the parameter's place, default and checks on both methods; a harness "
    "calling its leaf three times reserving three requests at its tokens and its root, never called, none; batch for "
    "a batchable task; a refused call raised into the harness with its move on the pair's record, caught and "
    "answered, or let out and falling back, and on the last pair raising `AllModelsFailed` with no throttle record; "
    "another `RateLimited` leaving the call; `reserve`'s checks and a late call; no `reserve_all` with it True; a "
    "hand-off given a reserving harness; a three-argument harness reserving as at v1.817; the records with no "
    "limiter for False and True, and with a limiter that refuses nothing, equal; the docstrings; the spec, CHANGELOG "
    "and Status lines; from v1.819 (row T99, tests/test_harness_reserves_pins.py), another `RateLimited` raised "
    "after a caught refusal, a `ProviderError` raised after one, a reserving pair under a ledger, a late call's "
    "check order and the annotation")


def _design():
    return DESIGN.read_text(encoding="utf-8")


# every section-7 read by place below is three further from the end from v1.877 (row DEADLINE1b1), whose
# bullet and two sub-bullets end 7, after five further from v1.876 (row DEADLINE1a)
def _seven():
    design = _design()
    return design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")].rstrip("\n").split(
        "\n")


def _doc(obj):
    return " ".join(inspect.getdoc(obj).split())


# --- nit 4: v1.818's tests in a sub-bullet of their own ---------------------------------------------------------------

def test_the_v1_821_sub_bullet_ends_7_after_v1_818s():
    seven = _seven()
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # one further from the end of 7 from v1.873 (row BUDGET7a), whose sub-bullet follows this one
    # three further from the end of 7 from v1.878 (row DEADLINE1b2), whose bullet and sub-bullets end it
    # three further from the end of 7 from v1.884 (row DEADLINE1c2), whose bullet and sub-bullets end it
    # three further from the end of 7 from v1.893 (row DEADLINE3), whose bullet and sub-bullets end it
    # three further from the end of 7 from v1.896 (row DEADLINE5), whose bullet and sub-bullets end it
    # three further from the end of 7 from v1.899 (row DEADLINE6), whose bullet and sub-bullets end it
    # three further from the end of 7 from v1.900 (row DEADLINE6b), whose bullet and sub-bullets end it
    # three further from the end of 7 from v1.901 (row DEADLINE7), whose bullet and sub-bullets end it
    # three further from the end of 7 from v1.904 (row DEADLINE8), whose bullet and sub-bullets end it
    # three further from the end of 7 from v1.905 (row DEADLINE9), whose bullet and sub-bullets end it
    # three further from the end of 7 from v1.906 (row VAL2), whose bullet and sub-bullets end it
    # three further from the end of 7 from v1.908 (row DEADLINE10), whose bullet and sub-bullets end it
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    assert seven[-60].startswith(V1_821) and seven[-61].startswith(V1_818)
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert seven[-62].startswith("  - v1.816 a pair reserves both sides or neither (row BUDGET5, ")
    assert sum(1 for x in seven if x.startswith(V1_821)) == 1


def test_the_tests_clause_moved_word_for_word():
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    moved, bullet = _seven()[-60], _seven()[-61]
    assert moved.count(" " + TESTS_V1_819 + "; from v1.821 (row T100, tests/test_harness_reserves_v1_821.py), ") == 1
    assert "Tests (tests/test_harness_reserves.py)" not in bullet and _design().count(TESTS_V1_819) == 1
    assert moved.count("moved out of v1.818's sub-bullet (above), which held 5,914 of the 6,000 bytes its pins "
                       "allow, so its restatements have room; the list is v1.819's, word for word, to its last "
                       "clause. ") == 1
    assert moved.endswith(", the docstrings against the narrowed claim, the two test-file fixes, and the CHANGELOG "
                          "and Status lines.")
    assert bullet.endswith(" Its tests are listed in the v1.821 sub-bullet below (moved at v1.821, row T100).")


def test_v1_818s_sub_bullet_has_room_again():
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    bullet, moved = _seven()[-61], _seven()[-60]
    assert len(bullet.encode("utf-8")) == 5_357 and 6_000 - len(bullet.encode("utf-8")) >= 600
    assert len(moved.encode("utf-8")) <= 2_000
    assert bullet.isascii() and moved.isascii()
    for text in (bullet, moved):
        assert "\u2014" not in text and "\u2013" not in text


# --- nits 2, 3 and 6: the clauses v1.821 restates in v1.818's sub-bullet ----------------------------------------------

def test_a_let_out_refusals_settled_hold_cites_v1_681():
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    bullet = _seven()[-61]
    assert bullet.count("leaves, as a pair's `ProviderError` does (v1.678 and v1.681; v1.681 cited from v1.821, row "
                        "T100), an `error` attempt of zero tokens and cost 0.0, its hold settled at 0.0, ") == 1
    assert "does (v1.678), an" not in bullet
    design = _design()
    # the cited clauses: v1.678 the error attempt's tokens and cost, v1.681's hold the settle at 0.0
    assert design.count("A `ProviderError` gives an `error` attempt with its tokens and cost 0, and the next pair "
                        "is tried") == 1
    assert design.count("After the harness the hold settles at the attempt's `cost_usd`: an `ok` or `invalid` "
                        "attempt's side cost, 0.0 for a `ProviderError`") == 1


def test_a_late_refusals_move_shows_only_on_later_records():
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    bullet = _seven()[-61]
    assert bullet.count("may be counted, and its refusal's move added to the call's `throttle_moves`, after its "
                        "pair's record is written, so a harness ends its threads first (added at v1.819, row T99); "
                        "such a move shows only on records written after it, a later pair's, never its own pair's, "
                        "and on none when that pair was the call's last (added at v1.821, row T100). ") == 1


def test_the_docstrings_claim_says_what_they_state():
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    bullet = _seven()[-61]
    assert bullet.count("The docstrings of `Executor`, `.call_pair` and `.call_delegated` say what "
                        "`harness_reserves=True` does, and `Executor`'s that a pair's harness error closes nothing, "
                        "but none states the other limits (narrowed at v1.821, row T100). ") == 1
    assert "`.call_delegated` say so." not in bullet
    docs = [_doc(Executor), _doc(Executor.call_pair), _doc(Executor.call_delegated)]
    assert all("harness_reserves=True" in doc for doc in docs)
    assert docs[0].count("while a pair's harness error closes nothing (DESIGN 7 v1.812)") == 1
    # the other stated limits of 7 v1.818 are in none of them
    for limit in ("what the harness says it sends", "without reserving", "billing bound", "may have billed",
                  "stay counted"):
        assert not any(limit in doc for doc in docs), limit


# --- nit 7: 8.3's pointer ---------------------------------------------------------------------------------------------

def test_8_3_points_to_a_call_a_reserving_harness_ends():
    design = _design()
    eight3 = design[design.index("\n### 8.3 "):design.index("\n## 9. ")]
    [line] = [x for x in eight3.split("\n") if x.startswith("  - Not in this version: a count per model refused, ")]
    assert line.count("drop throttle records (8.1 v1.814). A call its reserving harness's refusals end is in no "
                      "`rate_limited_calls` either (7 v1.818, from v1.819): it raises `AllModelsFailed` and writes no "
                      "throttle record, though its attempt records carry `throttled` (pointer added at v1.821, row "
                      "T100). `model_routing.__all__` is unchanged.") == 1
    assert line.isascii() and len(line.encode("utf-8")) == 540
    # what it points to, in 7 v1.818
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    assert _seven()[-61].count("raises `AllModelsFailed`, never `RateLimited`, and writes no throttle record (v1.814), "
                              "so `report(..., rate_limited=True)` counts it in no `rate_limited_calls`, which 8.3 "
                              "v1.815 reads from throttle records alone, though its attempt records carry "
                              "`throttled` (added at v1.819, row T99). ") == 1


# --- nits 1 and 5: the two test files ---------------------------------------------------------------------------------

def test_the_pins_file_imports_only_names_it_uses():
    tree = ast.parse((ROOT / "tests" / "test_harness_reserves_pins.py").read_text(encoding="utf-8"))
    imported = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            imported |= {(alias.asname or alias.name).split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported |= {alias.asname or alias.name for alias in node.names}
    used = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    assert "re" not in imported
    assert imported - used == set()


def test_the_throttle_records_comment_says_what_v1_819_did():
    text = (ROOT / "tests" / "test_throttle_records.py").read_text(encoding="utf-8")
    assert text.count("whose clause pushed v1.814's out of the line") == 1
    assert "took the line's" not in text


# --- the CHANGELOG and Status lines -----------------------------------------------------------------------------------

def test_the_changelog_holds_v1_821_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_821_and_the_status_line_leads_with_it until v1.822 (row E28a), whose
    # CHANGELOG line followed it and whose Status clause led; test_the_changelog_and_the_status_line_hold_v1_821
    # until v1.826 (row DOC68), whose clause pushed v1.821's off the line
    # one further from the end from v1.822 (row E28a), whose CHANGELOG line ends the file
    # one further from the end from v1.823 (row T101), whose CHANGELOG line ends the file
    # one further from the end from v1.824 (row E28b), whose CHANGELOG line ends the file
    # one further from the end from v1.825 (row E28c), whose CHANGELOG line ends the file
    # one further from the end from v1.826 (row DOC68), whose CHANGELOG line ends the file
    # one further from the end from v1.827 (row DOC69a), whose CHANGELOG line ends the file
    # one further from the end from v1.828 (row DOC69b), whose CHANGELOG line ends the file
    # one further from the end from v1.829 (row DOC69c), whose CHANGELOG line ends the file
    # one further from the end from v1.830 (row T102), whose CHANGELOG line ends the file
    # one further from the end from v1.831 (row T103), whose CHANGELOG line ends the file
    # one further from the end from v1.832 (row E28d), whose CHANGELOG line ends the file
    # one further from the end from v1.833 (row CI39), whose CHANGELOG line ends the file
    # one further from the end from v1.834 (row T104), whose CHANGELOG line ends the file
    # one further from the end from v1.835 (row T105), whose CHANGELOG line ends the file
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-382]
    assert line.startswith("- v1.821 (2026-12-05): docs and tests (7, 8.3, row T100, review iter-722 nits 1 to 7). "
                           "DESIGN 7 v1.818 cites v1.681 beside v1.678 for a let-out refusal's settled hold, ")
    assert line.endswith("8.3 v1.815 points to a call a reserving harness's refusals end. No package module, README "
                         "transcript or evidence file changes.")
    assert len(line.encode("utf-8")) <= 600 and line.isascii()
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    # v1.825 (row E28c): v1.820's clause left the line, so v1.821's ended it; v1.826 (row DOC68): v1.821's left it,
    # so v1.822's ended it; the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert "; v1.821, " not in status and "reserving harness's refusals end (row T100)" not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "; v1.817, " not in status and "; v1.820, " not in status


def test_the_lines_of_this_file_are_at_most_120_columns():
    assert max(len(line) for line in Path(__file__).read_text(encoding="utf-8").split("\n")) <= 120
