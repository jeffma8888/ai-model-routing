"""DESIGN 8.1 v1.678 and 8.3 v1.923 restated at v1.929 (row DOC98, review iter-862 nits 1 to 6).

8.1 v1.678 named `.call_pair`'s attempt records alone as the ones holding the four side keys and said no other record
has them, untrue from v1.685, whose `.call_delegated` given a `harness` writes the record `.call_pair` would write on
the same route with the same tags (7 v1.685). 8.3 v1.923 said a group with no pair call has 0 in each side sum, untrue
of a group whose side records are all such hand-offs, dropped 7 v1.685's `on the same route with the same tags`, said
`it counts` for v1.729's unpriced count under an `added at` marker, and named no reason for `opportunities` reading
no side key. The code is v1.923's and v1.925's; these tests pin what it does beside the restated clauses, `report`'s
docstring, the CHANGELOG line and the Status line.
"""

import inspect
from pathlib import Path

from model_routing import opportunities, report
from test_report_sides import SIDE_KEYS, by_group, pair_log, sides_of
from test_report_sides_handoff import handoff_log

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
TESTS = ROOT / "tests"
FOUR = SIDE_KEYS[1:]
NO_DASH = ("\u2013", "\u2014")


def _design():
    return DESIGN.read_text(encoding="utf-8")


def _section(start, end):
    design = _design()
    return design[design.index(start):design.index(end)]


def _bullet(section, head):
    [line] = [line for line in section.split("\n") if line.startswith(head)]
    return line


def _v1_923():
    eight3 = _section("### 8.3 ", "## 9. Data files")
    return eight3[eight3.index("\n- v1.923 `report("):eight3.index("\n- v1.925 `report(")]


def _v1_925():
    eight3 = _section("### 8.3 ", "## 9. Data files")
    start = eight3.index("\n- v1.925 `report(")
    end = eight3.find("\n- ", start + 1)  # v1.925's is 8.3's last bullet, so the section's end ends it
    return eight3[start:] if end == -1 else eight3[start:end]


# --- 8.1 v1.678 (nit 4) -----------------------------------------------------------------------------------------

def test_8_1_v1_678_names_the_hand_off_records_beside_call_pair_s():
    line = _bullet(_section("### 8.1 ", "### 8.2 "), "- v1.678 `root_input_tokens`, ")
    assert line.count("on every attempt record `.call_pair` writes, and from v1.685 on every one `.call_delegated` "
                      "given a `harness` writes, each the record `.call_pair` would write on the same route with the "
                      "same tags (7 v1.685), the tokens its harness returned for each side of the pair, 0 on an "
                      "`error` attempt;") == 1
    assert line.endswith("No other record has them, so every other record keeps v1.677's keys (restated at v1.929, "
                         "row DOC98, review iter-862 nit 4: it named `.call_pair`'s records alone, so from v1.685 its "
                         "`No other record has them` was untrue of a hand-off given a `harness`).")
    assert "on every attempt record `.call_pair` writes, the tokens" not in line
    assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000


def test_the_hand_off_and_pair_records_hold_the_four_keys_and_a_plain_record_none():
    hand_offs = handoff_log()
    assert len(hand_offs) == 4 and all(all(k in r for k in FOUR) for r in hand_offs)
    assert sum(r["tags"].get("delegated") == "true" for r in hand_offs) == 3
    records, _, plain = pair_log()
    plain_records = [r for r in records if r["model"] == plain]
    assert len(plain_records) == 1 and not any(k in plain_records[0] for k in FOUR)
    assert all(all(k in r for k in FOUR) for r in records if r["model"] != plain)


# --- 8.3 v1.923 (nits 1, 6, 3 and 2) -----------------------------------------------------------------------------

def test_8_3_v1_923_sums_say_no_side_record_and_keep_7_v1_685_s_words():
    body = _v1_923()
    for clause in (
            "and of `.call_delegated` given a `harness`, each the record `.call_pair` would write on the same route "
            "with the same tags (7 v1.685; `on the same route with the same tags` added at v1.929, row DOC98, review "
            "iter-862 nit 6), are side records,",
            "Every record that is no side record adds 0 to all five, so a group with no side record has 0 in each "
            "(restated at v1.929, row DOC98, review iter-862 nit 1: it said no pair call, untrue of a group whose side "
            "records are all hand-offs given a `harness`);"):
        assert body.count(clause) == 1, clause
    assert "a group with no pair call" not in _design()
    assert "would write (7 v1.685)" not in body


def test_a_group_with_no_pair_call_has_side_sums_when_its_records_are_hand_offs():
    # nit 1's case: the hand-offs alone, with `.call_pair`'s call-2 left out
    hand_offs = [r for r in handoff_log() if r["tags"].get("delegated") == "true"]
    [row] = report(hand_offs, by="task", sides=True)
    assert sides_of(row) == [3, 2400, 600, 10000, 1600]
    records, _, plain = pair_log()
    rows = by_group(report(records, sides=True))
    assert sides_of(rows[plain]) == [0, 0, 0, 0, 0]


def test_8_3_v1_923_not_in_this_version_names_v1_729_with_a_registry_and_a_pointer_marker():
    body = _v1_923()
    assert body.count("since a pair ID is no registry model, given a `registry` v1.729 counts each one in "
                      "`unpriced_attempts` and `unpriced_models`, so a group holding one has "
                      "`cost_at_current_prices_usd` None; pointer added at v1.924, row DOC97, review iter-861 nit 1, "
                      "restated at v1.929, row DOC98, review iter-862 nit 3, where it said `it counts` and `added at`; "
                      "from v1.925") == 1
    assert "model it counts each one" not in body and "None; added at v1.924" not in body


def test_without_a_registry_report_gives_no_current_price_key():
    # nit 3: v1.729's count runs only with a registry
    records, _, _ = pair_log()
    for row in report(records, sides=True):
        assert "unpriced_attempts" not in row and "cost_at_current_prices_usd" not in row


def test_both_opportunities_items_give_the_reason():
    reason = ("`opportunities` reading the side keys (no row yet: its rows give each task's whole `cost_usd`, both "
              "sides of a pair together, and a saving per side needs a design call first; reason added at v1.929, "
              "row DOC98, review iter-862 nit 2). `model_routing.__all__` is unchanged.")
    assert _v1_923().count(reason) == 1
    assert _v1_925().count("`opportunities` reading the side keys (no row yet, for 8.3 v1.923's reason; added at "
                           "v1.929, row DOC98, review iter-862 nit 2). `model_routing.__all__` is unchanged.") == 1
    assert "`opportunities` reading the side keys." not in _section("### 8.3 ", "## 9. Data files")


def test_opportunities_reads_no_side_key_and_keeps_each_task_s_whole_cost():
    records = handoff_log()
    [row] = opportunities(records)
    assert not any(k in row for k in SIDE_KEYS)
    [whole] = report(records, by="task")
    assert row["task"] == whole["group"] and row["cost_usd"] == whole["cost_usd"] and row["calls"] == whole["calls"]


def test_8_3_v1_923_s_tests_point_to_this_file():
    assert _v1_923().count("from v1.929 (row DOC98) tests/test_design_side_records_v1_929.py: the restated clauses of "
                           "8.1 v1.678 and 8.3 v1.923 and the `opportunities` items of 8.3 v1.923 and v1.925 (pointer "
                           "added at v1.929).") == 1


def test_the_docstring_says_no_side_record():
    doc = inspect.getdoc(report)
    assert doc.count("any other record adds 0, so a group with no side record has 0 in\nall five.") == 1
    assert "no pair call" not in doc


# --- review iter-862 nit 5 and the iter 863 ride-along -----------------------------------------------------------

def test_the_renamed_tests_say_where_their_clauses_are():
    panel = (TESTS / "test_readme_panel_bound_v1_922.py").read_text(encoding="utf-8")
    llm = (TESTS / "test_evidence_llmrouterbench_panel.py").read_text(encoding="utf-8")
    costs = (TESTS / "test_report_side_costs.py").read_text(encoding="utf-8")
    for text, version in ((panel, "922"), (llm, "920")):
        assert text.count(f"def test_the_changelog_holds_v1_{version}_and_its_clause_has_left_the_status_line():") == 1
        assert text.count(f"    # named test_the_changelog_holds_v1_{version}_and_its_clause_comes_second_in_the_"
                          "status_line until v1.929 (row DOC98, review iter-862 nit 5)") == 1
        assert f"def test_the_changelog_holds_v1_{version}_and_its_clause_comes_second" not in text
    assert "# from v1.923 (row DEL1ia)" not in panel
    assert costs.count("def test_an_id_whose_leaf_holds_a_plus_splits_one_way_and_is_priced():") == 1
    assert "def test_an_id_whose_root_holds_a_plus" not in costs


# --- CHANGELOG and Status ----------------------------------------------------------------------------------------

def test_the_changelog_holds_v1_929_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_929_and_its_clause_comes_second_in_the_status_line until v1.933 (row
    # DOC100), whose clause pushed v1.928's off
    # named test_the_changelog_ends_with_v1_929_and_the_status_line_leads_with_it until v1.930 (row PRICE1f), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]
    assert last == ("- v1.929 (2026-12-12): docs and tests (8.1, 8.3, row DOC98, review iter-862 nits 1 to 6). DESIGN "
                    "8.1 v1.678, restated in place, names the records of `.call_delegated` given a `harness` beside "
                    "`.call_pair`'s as those holding the four side keys, where it named `.call_pair`'s alone and said "
                    "no other record has them, untrue from v1.685, and 8.3 v1.923 says a group with no side record "
                    "has 0 in each, where it said no pair call, as `report`'s docstring now does, and why "
                    "`opportunities` reads no side key. No README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.929 ") for line in changelog) == 1
    assert changelog[-6].startswith("- v1.928 (2026-12-12): ")
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.933, 2026-12-13 (v1.933, ")  # from v1.930 (row PRICE1f)
    assert status.count("(row PRICE1f); v1.929, docs and tests: 8.1 v1.678 names the records of `.call_delegated` "
                        "given a `harness` beside `.call_pair`'s as those holding the four side keys, and 8.3 "
                        "v1.923's sums and left items are made exact (row DOC98); earlier versions are in "
                        "CHANGELOG.md)") == 1  # from v1.933 (row DOC100)
    assert "; v1.928, " not in status and "(row DOC99)" not in status  # from v1.933 (row DOC100)
    # v1.929's clause pushed v1.924's (row DOC97) off; the line's last clause is the one the endswith below names
    assert "; v1.924, " not in status and "(row DOC97)" not in status
    assert status.endswith(" (row DOC98); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
