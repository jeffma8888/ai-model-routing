"""DESIGN 8.3 v1.925 (row DEL1ib, the second part of row DEL1i, review iter-861 should-fix 3): each side's cost.

From v1.923 `report(..., sides=True)` sums a pair call's four side token keys per row, but no row said how much of
the cost fell on the root and how much on the leaf, and v1.729 counts each pair record unpriced. With `sides=True`
and a `registry` each row gains `root_cost_usd`, `leaf_cost_usd` and `unpriced_pair_attempts`, right after v1.923's
five and before v1.729's three. A side record names its pair ID alone, so its root and leaf are found by the one split
of that ID at a `+` into two registry IDs, as `.call_delegated` given a `harness` finds a route entry's (7 v1.685).
Committed ahead of the code (v1.925 red commit): every test below that passes both `sides` and `registry`, or reads
the docstring, fails on v1.924.
"""

import inspect
from pathlib import Path

import pytest

from model_routing import Model, Registry, report
from test_call_pair import FIRST, SIDES
from test_report_sides import SIDE_KEYS, V1_922_KEYS, BYS, by_group, pair_log
from test_report_sides_handoff import handoff_log
from test_select_pair import LEAVES, PRICES, ROOTS, registry, router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
COST_KEYS = ["root_cost_usd", "leaf_cost_usd", "unpriced_pair_attempts"]
PRICE_KEYS = ["cost_at_current_prices_usd", "unpriced_attempts", "unpriced_models"]
MID = "r/strong+l/mid"
NO_DASH = ("\u2013", "\u2014")
# by hand at the DEL1a fixture's prices (USD per 1M): r/strong 10.0 and 30.0, l/cheap 0.1 and 0.3, l/mid 1.0 and 3.0
ROOT_STRONG = (1200 * 10.0 + 300 * 30.0) / 1_000_000   # 0.021
LEAF_CHEAP = (5000 * 0.1 + 800 * 0.3) / 1_000_000      # 0.00074
LEAF_MID = (5000 * 1.0 + 800 * 3.0) / 1_000_000        # 0.0074


def costs_of(row):
    return [row[key] for key in COST_KEYS]


def side_record(model, **extra):
    """call-1's answered side record (SIDES) under another `model`."""
    records, _, _ = pair_log()
    return dict(records[2], call_id=f"call-{model!r}", model=model, **extra)


# --- the hand-computed costs -----------------------------------------------------------------------------------

def test_the_hand_values():
    assert (round(ROOT_STRONG, 6), round(LEAF_CHEAP, 6), round(LEAF_MID, 6)) == (0.021, 0.00074, 0.0074)


def test_by_model_each_side_is_priced_at_the_fixture_prices():
    records, second, plain = pair_log()
    assert second == MID
    rows = by_group(report(records, sides=True, registry=registry()))
    # FIRST: the error attempt (0 in each count, so 0.0) and call-1's answer
    assert costs_of(rows[FIRST]) == [0.021, 0.00074, 0]
    assert costs_of(rows[MID]) == [0.021, 0.0074, 0]
    assert costs_of(rows[plain]) == [0.0, 0.0, 0]
    for row in rows.values():
        assert list(row) == V1_922_KEYS + SIDE_KEYS + COST_KEYS + PRICE_KEYS


def test_by_task_and_tag_the_costs_sum_over_the_group():
    records, _, _ = pair_log()
    [row] = report(records, by="task", sides=True, registry=registry())
    assert costs_of(row) == [0.042, 0.00814, 0]
    teams = by_group(report(records, by="tag:team", sides=True, registry=registry()))
    assert costs_of(teams["a"]) == [0.042, 0.00814, 0] and costs_of(teams["b"]) == [0.0, 0.0, 0]


def test_at_the_logged_prices_the_two_costs_sum_to_cost_usd():
    records, _, _ = pair_log()
    rows = by_group(report(records, sides=True, registry=registry()))
    for group in (FIRST, MID):
        row = rows[group]
        assert row["root_cost_usd"] + row["leaf_cost_usd"] == pytest.approx(row["cost_usd"], abs=1e-6)
    assert rows[FIRST]["cost_usd"] == 0.02174 and rows[MID]["cost_usd"] == 0.0284


def test_the_root_s_prices_halved_halve_the_root_cost_alone():
    records, _, _ = pair_log()
    halved = Registry([Model(m, m.split("/")[1], *((5.0, 15.0) if m == "r/strong" else PRICES[m]), 100_000)
                       for m in ROOTS + LEAVES])
    rows = by_group(report(records, sides=True, registry=halved))
    assert costs_of(rows[FIRST]) == [0.0105, 0.00074, 0] and costs_of(rows[MID]) == [0.0105, 0.0074, 0]
    # cost_usd keeps the logged prices
    assert rows[FIRST]["cost_usd"] == 0.02174


def test_a_hand_off_s_side_records_are_priced_as_a_pair_call_s():
    rows = by_group(report(handoff_log(), by="tag:delegated", sides=True, registry=router().registry))
    assert costs_of(rows["true"]) == [0.042, 0.00814, 0]
    [other] = [row for group, row in rows.items() if group != "true"]
    assert costs_of(other) == [0.021, 0.00074, 0]


# --- sides found by the one split ------------------------------------------------------------------------------

def test_an_id_that_splits_two_ways_is_counted_unpriced():
    extra = [Model("a/x", "x", 1.0, 3.0, 100_000), Model("b/y+c/z", "y", 2.0, 4.0, 100_000),
             Model("a/x+b/y", "x", 1.0, 3.0, 100_000), Model("c/z", "z", 2.0, 4.0, 100_000)]
    records, _, _ = pair_log()
    rows = by_group(report(records + [side_record("a/x+b/y+c/z")], sides=True, registry=registry(extra=extra)))
    assert costs_of(rows["a/x+b/y+c/z"]) == [None, None, 1]
    assert costs_of(rows[FIRST]) == [0.021, 0.00074, 0]
    [task] = report(records + [side_record("a/x+b/y+c/z")], by="task", sides=True, registry=registry(extra=extra))
    assert costs_of(task) == [None, None, 1] and task["pair_attempts"] == 4


def test_an_id_whose_leaf_holds_a_plus_splits_one_way_and_is_priced():
    # named test_an_id_whose_root_holds_a_plus_splits_one_way_and_is_priced until v1.929 (row DOC98, review iter-863
    # nit 1): the `+` is in the leaf
    # the registry holds a/x and b/y+c/z, not a/x+b/y or c/z, so a/x+b/y+c/z splits once: root a/x, leaf b/y+c/z
    extra = [Model("a/x", "x", 1.0, 3.0, 100_000), Model("b/y+c/z", "y", 2.0, 4.0, 100_000)]
    [row] = report([side_record("a/x+b/y+c/z")], sides=True, registry=registry(extra=extra))
    assert costs_of(row) == [round((1200 * 1.0 + 300 * 3.0) / 1e6, 6), round((5000 * 2.0 + 800 * 4.0) / 1e6, 6), 0]
    assert costs_of(row) == [0.0021, 0.0132, 0]


# a JSON array and a JSON object from v1.930 (row PRICE1f): through v1.929 v1.729's keys asked `model in registry`,
# which raised TypeError for either, whatever `sides` was, so the list stopped at JSON scalars
@pytest.mark.parametrize("model", ["x/gone+l/cheap", "r/strong+x/gone", "r/strong", "l/cheap", "nosplit", 7, None,
                                   ["r/strong", "l/cheap"], {"root": "r/strong", "leaf": "l/cheap"}])
def test_a_side_record_with_no_one_split_has_no_sides_to_price(model):
    records, _, _ = pair_log()
    log = records + [side_record(model)]
    [task] = report(log, by="task", sides=True, registry=registry())
    assert costs_of(task) == [None, None, 1] and task["pair_attempts"] == 4
    rows = by_group(report(log, sides=True, registry=registry()))
    assert costs_of(rows[str(model)])[2] == 1 and rows[str(model)]["root_cost_usd"] is None
    assert costs_of(rows[MID]) == [0.021, 0.0074, 0]


def test_a_record_that_is_no_side_record_is_neither_priced_nor_counted():
    records, _, plain = pair_log()
    partial = {k: v for k, v in records[2].items() if k != "leaf_output_tokens"}
    rows = by_group(report(records[3:] + [dict(partial, model="x/gone+l/cheap")], sides=True, registry=registry()))
    assert costs_of(rows["x/gone+l/cheap"]) == [0.0, 0.0, 0] and costs_of(rows[plain]) == [0.0, 0.0, 0]


def test_a_side_record_s_cache_counts_are_not_read():
    cached = [Model(m, m.split("/")[1], *PRICES[m], 100_000, price_cached_in=PRICES[m][0] / 10,
                    price_cache_write=PRICES[m][0] * 2) for m in ROOTS + LEAVES]
    [row] = report([side_record(FIRST, cached_input_tokens=1000, cache_write_tokens=100)], sides=True,
                   registry=Registry(cached))
    assert costs_of(row) == [0.021, 0.00074, 0]


# --- defaults and the keys' place -----------------------------------------------------------------------------

@pytest.mark.parametrize("by", BYS)
def test_without_sides_or_without_registry_every_row_is_v1_924_s(by):
    records, _, _ = pair_log()
    reg = registry()
    priced = report(records, by=by, registry=reg)
    summed = report(records, by=by, sides=True)
    assert all(list(row) == V1_922_KEYS + PRICE_KEYS for row in priced)
    assert all(list(row) == V1_922_KEYS + SIDE_KEYS for row in summed)
    both = report(records, by=by, sides=True, registry=reg)
    assert [{k: v for k, v in row.items() if k not in COST_KEYS} for row in both] == [
        {**s, **{k: p[k] for k in PRICE_KEYS}} for s, p in zip(summed, priced)]
    assert all(list(row)[-6:] == COST_KEYS + PRICE_KEYS for row in both)


def test_the_three_keys_come_right_after_the_five_and_before_the_registry_three_with_every_option():
    records, _, _ = pair_log()
    options = dict(audits={"call-0": True, "call-1": True, "call-2": True}, cache=True, shadow=True, anomalies=True,
                   registry=registry(), rate_limited=True, deadline_cut=True)
    [base] = report(records, by="task", **options)
    [row] = report(records, by="task", sides=True, **options)
    keys = list(base)
    assert list(row) == keys[:-3] + SIDE_KEYS + COST_KEYS + keys[-3:]
    assert {k: v for k, v in row.items() if k not in SIDE_KEYS + COST_KEYS} == base
    assert costs_of(row) == [0.042, 0.00814, 0]


def test_shadow_anomaly_throttle_and_deadline_groups_have_zero_costs():
    records, _, _ = pair_log()
    shadow = dict(records[2], call_id="call-9", task="s", shadow=True, pair_id="call-8")
    extra = [shadow, {"anomaly": "cache_miss", "task": "a", "model": FIRST, **SIDES},
             {"throttle_event": "refused", "task": "r", "call_id": "call-7", **SIDES},
             {"deadline_event": "cut", "task": "d", "call_id": "call-6", **SIDES}]
    rows = by_group(report(records + extra, by="task", shadow=True, anomalies=True, rate_limited=True,
                           deadline_cut=True, sides=True, registry=registry()))
    assert set(rows) == {"t", "s", "a", "r", "d"}
    assert costs_of(rows["t"]) == [0.042, 0.00814, 0]
    for group in "sard":
        assert costs_of(rows[group]) == [0.0, 0.0, 0]


def test_no_new_keyword():
    params = inspect.signature(report).parameters
    assert list(params)[-7:] == ["cache", "shadow", "anomalies", "registry", "rate_limited", "deadline_cut", "sides"]


def test_the_docstring_names_the_three_keys():
    doc = inspect.getdoc(report)
    assert doc.count("With ``sides=True`` and a ``registry`` (DESIGN 8.3, v1.925)") == 1
    for key in COST_KEYS:
        assert doc.count(f"``{key}``") >= 1, key


# --- the spec ----------------------------------------------------------------------------------------------------

def _eight3():
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index("### 8.3 "):design.index("## 9. Data files")]


def test_design_8_3_states_v1_925():
    eight3 = _eight3()
    start = eight3.index("\n- v1.925 `report(records, by=\"model\", audits=None, cache=False, shadow=False, "
                         "anomalies=False, registry=None, rate_limited=False, deadline_cut=False, sides=False)` "
                         "(row DEL1ib, the second part of row DEL1i, review iter-861 should-fix 3, ")
    body = eight3[start:eight3.index("\n- v1.930 `report(")]  # from v1.930 (row PRICE1f), whose bullet ends 8.3
    bullet = body.strip("\n").split("\n")
    assert bullet[0].startswith("- v1.925 `report(") and all(line.startswith("  - ") for line in bullet[1:])
    assert len(bullet) == 8  # the head and its seven sub-bullets
    for clause in ("With `sides=False` or `registry=None`, the defaults, every row is v1.924's, key for key.",
                   "a row finds a side record's two models as `.call_delegated` given a `harness` finds a route "
                   "entry's (7 v1.685)",
                   "splits at exactly one of its `+` characters into a registry ID before it, the root, and a registry "
                   "ID after it, the leaf",
                   "review iter-861 should-fix 3, decided for the split",
                   "each row gains three keys, right after v1.923's five and before v1.729's three, which stay last",
                   "`root_cost_usd`", "`leaf_cost_usd`", "`unpriced_pair_attempts`",
                   "a group with no side record has 0.0, 0.0 and 0",
                   "a record's `cached_input_tokens` and `cache_write_tokens` are not read",
                   "Checks: none new",
                   "Tests (tests/test_report_side_costs.py)",
                   "side cache counts (row DEL1k)",
                   "a `report --sides` option and line in the CLI (row DEL1ic",  # from v1.926 (row DEL1ic1) a pointer follows
                   "`model_routing.__all__` is unchanged."):
        assert body.count(clause) == 1, clause
    assert body.isascii() and not any(d in body for d in NO_DASH)
    assert all(len(line.encode("utf-8")) <= 6_000 for line in body.split("\n"))


def test_v1_923_and_v1_729_point_to_v1_925():
    eight3 = _eight3()
    # from v1.929 (row DOC98, review iter-862 nit 3) v1.924's marker is restated before v1.925's pointer
    assert eight3.count("where it said `it counts` and `added at`; from v1.925 `sides=True` with a `registry` gives "
                        "each row "
                        "`root_cost_usd`, `leaf_cost_usd` and `unpriced_pair_attempts`, 8.3 v1.925; pointer added at "
                        "v1.925, row DEL1ib); a `report --sides` option") == 1
    assert eight3.count("  - Not in this version: a pair record priced per side from its four side keys (from v1.925 "
                        "`report(..., sides=True)` given a `registry` prices each side in its own keys, while these "
                        "three still count a pair record unpriced, 8.3 v1.925; pointer added at v1.925, row DEL1ib), "
                        "a procedure's tool cost") == 1


def test_the_changelog_holds_v1_925_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_925_and_its_clause_ends_the_status_line until v1.930 (row PRICE1f), whose
    # clause pushed v1.925's off
    # named test_the_changelog_holds_v1_925_and_its_clause_comes_second_in_the_status_line until v1.929 (row DOC98),
    # whose clause pushed v1.924's off, so v1.925's is the fifth and ends the line
    # named test_the_changelog_ends_with_v1_925_and_the_status_line_leads_with_it until v1.926 (row DEL1ic1), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-6]
    assert last.startswith("- v1.925 (2026-12-12): spec, code and tests (8.3, row DEL1i, part DEL1ib, review "
                           "iter-861 should-fix 3). `report(..., sides=True)` given a `registry` gives each row "
                           "`root_cost_usd` and `leaf_cost_usd`")
    assert last.endswith("Unless both are given, each row keeps its bytes, and so do the CLI's `report`, every "
                         "README transcript and evidence file.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.925 ") for line in changelog) == 1
    assert changelog[-7].startswith("- v1.924 (2026-12-12): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.930, 2026-12-12 (v1.930, ")
    assert "; v1.925, " not in status and "(row DEL1ib)" not in status  # from v1.930 (row PRICE1f)
    # v1.925's clause pushed v1.920's (row ENSEMBLE4a) off, and v1.926's v1.921's (row ENSEMBLE4b); from v1.929
    # (row DOC98) v1.924's is off too
    assert "; v1.924, " not in status and "(row DOC97)" not in status
    assert "; v1.920, " not in status and "(row ENSEMBLE4a)" not in status
    assert "; v1.921, " not in status and "(row ENSEMBLE4b)" not in status
    assert status.count("; v1.") == 4 and status.isascii()
    assert status.endswith("(row DEL1ic1); earlier versions are in CHANGELOG.md)")
