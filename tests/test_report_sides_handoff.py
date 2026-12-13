"""DESIGN 8.3 v1.924 (row DOC97, review iter-861 should-fix 1 and 2, nits 1, 3, 4 and 6): v1.923's reasons restated.

`.call_delegated` given a `harness` writes the record `.call_pair` would write on its route (7 v1.685), the four side
keys included, so `report(..., sides=True)` sums a hand-off's sides as it sums a pair call's. A side record holds no
`pricing_basis` or `pinned_by` (7 v1.678), so it groups as an attempt record without them does, and v1.729 counts each
pair record unpriced. The code is v1.923's: these tests pin what it does, beside the restated spec, CHANGELOG lines,
Status line and docstring.
"""

import inspect
from pathlib import Path

from model_routing import report
from test_call_delegated_pair import BRIEF, TAGS, decide, executor
from test_call_pair import FIRST, LEAVES, ROOTS, SIDES, harness
from test_report_sides import SIDE_KEYS, V1_922_KEYS, by_group, pair_log, sides_of
from test_select_pair import router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MID = "r/strong+l/mid"
ONE = [1, 1200, 300, 5000, 800]  # one answered pair attempt: SIDES
NO_DASH = ("\u2013", "\u2014")


def handoff_log():
    """call-0: a hand-off whose FIRST fails (0 sides) and whose MID answers; call-1: a hand-off FIRST answers; call-2:
    a `.call_pair` call on the same executor that FIRST answers, with no hand-off tags."""
    ex, monitor, _ = executor()
    ex.call_delegated(decide(), BRIEF, tags={"team": "a"}, harness=harness([], {FIRST: "outage"}))
    ex.call_delegated(decide(), BRIEF, tags={"team": "a"}, harness=harness([]))
    ex.call_pair("t", ROOTS, LEAVES, BRIEF, harness([]), tags={"team": "b"})
    return monitor.records


def test_the_log_holds_three_hand_off_attempts_and_one_pair_call_attempt():
    records = handoff_log()
    assert [(r["call_id"], r["model"], r["outcome"], r["tags"].get("delegated")) for r in records] == [
        ("call-0", FIRST, "error", "true"), ("call-0", MID, "ok", "true"), ("call-1", FIRST, "ok", "true"),
        ("call-2", FIRST, "ok", None)]
    assert [[r[k] for k in SIDE_KEYS[1:]] for r in records] == [[0, 0, 0, 0]] + [list(SIDES.values())] * 3
    assert [r["tags"] for r in records[:3]] == [{"team": "a", **TAGS}] * 3
    # 7 v1.678 and v1.685: no shadow, pair_id, pricing_basis, pinned_by or policy key on any of them
    for key in ("shadow", "pair_id", "pricing_basis", "pinned_by", "policy"):
        assert all(key not in r for r in records), key


def test_by_tag_delegated_the_hand_offs_sum_their_sides_apart_from_the_pair_call():
    rows = by_group(report(handoff_log(), by="tag:delegated", sides=True))
    assert set(rows) == {"true", "(none)"}
    # call-0's error attempt (0 sides), its MID answer and call-1's answer: 2 x (1200, 300, 5000, 800)
    assert sides_of(rows["true"]) == [3, 2400, 600, 10000, 1600]
    assert sides_of(rows["(none)"]) == ONE
    parents = by_group(report(handoff_log(), by="tag:parent", sides=True))
    assert sides_of(parents["r/weak"]) == [3, 2400, 600, 10000, 1600] and sides_of(parents["(none)"]) == ONE
    for row in list(rows.values()) + list(parents.values()):
        assert list(row) == V1_922_KEYS + SIDE_KEYS
        assert row["root_input_tokens"] + row["leaf_input_tokens"] == row["input_tokens"]
        assert row["root_output_tokens"] + row["leaf_output_tokens"] == row["output_tokens"]


def test_by_model_a_hand_off_and_a_pair_call_on_one_pair_share_its_row():
    rows = by_group(report(handoff_log(), sides=True))
    assert set(rows) == {FIRST, MID}
    # FIRST: call-0's error (0 sides), call-1's and call-2's answers
    assert sides_of(rows[FIRST]) == [3, 2400, 600, 10000, 1600] and rows[FIRST]["attempts"] == 3
    assert sides_of(rows[MID]) == ONE


def test_a_side_record_groups_under_list_and_none_as_a_plain_record_does():
    # should-fix 1: a side record holds no pricing_basis or pinned_by, so by those keys it falls where a plain
    # record without them falls, and with no labelled policy under (none) by policy
    [basis] = report(handoff_log(), by="pricing_basis", sides=True)
    assert basis["group"] == "list" and sides_of(basis) == [4, 3600, 900, 15000, 2400]
    for by in ("pinned_by", "policy"):
        [row] = report(handoff_log(), by=by, sides=True)
        assert row["group"] == "(none)" and sides_of(row) == [4, 3600, 900, 15000, 2400], by
    # on v1.923's log the plain `.call` record shares those groups with the pair records
    records, _, _ = pair_log()
    [mixed] = report(records, by="pricing_basis", sides=True)
    assert (mixed["group"], mixed["attempts"], sides_of(mixed)) == ("list", 4, [3, 2400, 600, 10000, 1600])


def test_v1_729_counts_each_pair_record_unpriced():
    # nit 1: a pair ID is no registry model, so a group with one pair record has no current-price cost
    records, second, plain = pair_log()
    rows = by_group(report(records, registry=router().registry, sides=True))
    for group, n in ((FIRST, 2), (second, 1)):
        assert (rows[group]["cost_at_current_prices_usd"], rows[group]["unpriced_attempts"],
                rows[group]["unpriced_models"]) == (None, n, [group])
    assert rows[plain]["unpriced_attempts"] == 0 and rows[plain]["cost_at_current_prices_usd"] is not None
    [task] = report(handoff_log(), by="task", registry=router().registry, sides=True)
    assert (task["cost_at_current_prices_usd"], task["unpriced_attempts"], task["unpriced_models"]) == (
        None, 4, sorted([FIRST, MID]))


def test_with_their_flags_off_anomaly_throttle_and_deadline_records_are_dropped():
    # nit 6: v1.923's test reads them with their three flags on; with the flags off none makes a row or adds a side
    records, _, _ = pair_log()
    extra = [{"anomaly": "cache_miss", "task": "a", "model": FIRST, **SIDES},
             {"throttle_event": "refused", "task": "r", "call_id": "call-7", **SIDES},
             {"deadline_event": "cut", "task": "d", "call_id": "call-6", **SIDES}]
    assert report(records + extra, by="task", sides=True) == report(records, by="task", sides=True)
    [row] = report(records + extra, by="task", sides=True)
    assert row["group"] == "t" and sides_of(row) == [3, 2400, 600, 10000, 1600]


def test_the_docstring_names_the_hand_off_records():
    doc = inspect.getdoc(report)
    assert doc.count("as each attempt record of ``Executor.call_pair`` and of ``Executor.call_delegated`` given\n"
                     "a ``harness`` does (8.1 v1.678, 7 v1.685)") == 1
    assert "``Executor.call_pair`` does (8.1 v1.678)" not in doc


# --- the spec ----------------------------------------------------------------------------------------------------

def _v1_923_bullet():
    design = DESIGN.read_text(encoding="utf-8")
    eight3 = design[design.index("### 8.3 "):design.index("## 9. Data files")]
    return eight3[eight3.index("\n- v1.923 `report("):eight3.index("\n- v1.925 `report(")]  # v1.925's follows it


def test_design_8_3_v1_923_is_restated_at_v1_924():
    body = _v1_923_bullet()
    bullet = body.strip("\n").split("\n")
    assert len(bullet) == 8 and all(line.startswith("  - ") for line in bullet[1:])
    for clause in (
            "so the attempt records of `.call_pair` (8.1 v1.678) and of `.call_delegated` given a `harness`, each the "
            "record `.call_pair` would write on the same route with the same tags (7 v1.685; ",  # from v1.929 (row
            # DOC98, review iter-862 nit 6), which restores 7 v1.685's last words
            "an executor's side record's `input_tokens` and `output_tokens` are its sides' sums (8.1 v1.678)",
            "(restated at v1.924, row DOC97, review iter-861 should-fix 2 and nit 4: it named `.call_pair`'s records "
            "alone, and said every side record's tokens are its sides' sums, where a record the executor did not "
            "write may hold other counts)",
            "Any `by` is allowed, since a side record is an attempt record and groups as one with no `pricing_basis` "
            "or `pinned_by` key does: `model` the pair ID, `family` the root's, by `pricing_basis` under `list` and by "
            "`pinned_by` under `(none)` (7 v1.678; restated at v1.924, row DOC97, review iter-861 should-fix 1: it "
            "said a side record holds every key `report` groups by, but a pair record holds no `pricing_basis` or "
            "`pinned_by`).",
            "a record of `.call_pair` or of `.call_delegated` given a `harness` holds neither a `shadow` nor a "
            "`pair_id` key (7 v1.678 and v1.685)",
            "the routed call's records and the shadow call's final record (v1.614)",
            "(restated at v1.924, row DOC97, review iter-861 should-fix 2 and nit 3: it named `.call_pair`'s records "
            "alone and left out the shadow call's final record)",
            "since a pair ID is no registry model, given a `registry` v1.729 counts each one in `unpriced_attempts` "
            "and `unpriced_models`, so a group holding one has `cost_at_current_prices_usd` None; pointer added at "
            "v1.924, row DOC97, review iter-861 nit 1, restated at v1.929",  # from v1.929 (row DOC98, review
            # iter-862 nit 3); from v1.925 (row DEL1ib) its pointer follows
            "from v1.924 (row DOC97) tests/test_report_sides_handoff.py: a log of `.call_delegated` hand-offs given a "
            "`harness` beside a `.call_pair` call"):
        assert body.count(clause) == 1, clause
    # the false reason and the `.call_pair`-only wording are gone
    for old in ("since a side record holds every key `report` groups by, `model`", "a `.call_pair` record holds "
                "neither", "so the attempt records of `.call_pair` (8.1 v1.678) are side records",
                "a side record's `input_tokens` and `output_tokens`"):
        assert old not in body, old
    assert body.isascii() and not any(d in body for d in NO_DASH)
    assert all(len(line.encode("utf-8")) <= 6_000 for line in body.split("\n"))


def test_the_changelog_holds_v1_924_and_restates_v1_923_s_line_in_place():
    # named test_the_changelog_ends_with_v1_924_and_restates_v1_923_s_line_in_place until v1.925 (row DEL1ib), whose
    # line follows it
    lines = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last, v1_923 = lines[-7], lines[-8]  # from v1.930 (row PRICE1f), whose line follows v1.929's
    assert last == ("- v1.924 (2026-12-12): docs and tests (8.3, 15, row DOC97, review iter-861 should-fix 1 and 2, "
                    "nits 1, 3, 4 and 6). DESIGN 8.3 v1.923 says a side record groups as an attempt record with no "
                    "`pricing_basis` or `pinned_by` does, where it said one holds every key `report` groups by, and "
                    "names the records of `.call_delegated` given a `harness` beside `.call_pair`'s, as `report`'s "
                    "docstring now does; v1.923's line, restated in place, says its sums are over side records, where "
                    "it said over `.call_pair` records.")
    assert v1_923.startswith("- v1.923 (2026-12-12): ")
    assert "the sums of the four side token keys over its side records, those of `.call_pair` and of " \
           "`.call_delegated` given a `harness`, so a service" in v1_923
    assert "over its `.call_pair` records" not in v1_923
    for line in (last, v1_923):
        assert line.isascii() and len(line.encode("utf-8")) <= 600 and not any(d in line for d in NO_DASH)
    assert sum(line.startswith("- v1.924 ") for line in lines) == 1


def test_v1_924_s_clause_has_left_the_status_line():
    # named test_the_status_line_holds_v1_924_last until v1.929 (row DOC98), whose clause pushed v1.924's off, so
    # v1.925's ends the line
    # named test_the_status_line_holds_v1_924_third until v1.928 (row DOC99), whose clause pushed v1.923's off, so
    # v1.924's is the fifth and ends the line
    # named test_the_status_line_holds_v1_924_second until v1.926 (row DEL1ic1), whose clause leads
    # named test_the_status_line_leads_with_v1_924 until v1.925 (row DEL1ib), whose clause leads
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.930, 2026-12-12 (v1.930, ")
    assert "; v1.924, " not in status and "(row DOC97)" not in status  # from v1.929 (row DOC98)
    assert "; v1.923, " not in status and "(row DEL1ia)" not in status  # from v1.928 (row DOC99)
    assert status.count("; v1.") == 4 and status.isascii() and not any(d in status for d in NO_DASH)
    assert "; v1.919, " not in status and "(row DOC91)" not in status  # v1.924's clause pushed v1.919's off
    assert status.endswith("(row DEL1ic1); earlier versions are in CHANGELOG.md)")
