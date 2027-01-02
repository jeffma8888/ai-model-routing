"""DESIGN 7 v1.800 (row T89, review iter-693 should-fix 1): a pair route under a rate limiter and a budget.

v1.799 runs `.call_pair` under a `RateLimiter`, and its tests pin a call's end for the limiter's refusal and for
`AllModelsFailed`; these pin how a pair route meets a `downgrade` or `refuse` budget under a limiter, the behaviour
v1.799 already has. A pair the limiter refuses after a `downgrade` move ends the move, as a refused entry ends
`.call`'s (7 v1.792), since `_run_pair`'s `moving` check comes before the pair's reservations: so the call may land on
a pair under the bar where the ledger alone ends it, and a move that stops at the bar reserves nothing for the pair it
never tries. A throttled pair followed by a `downgrade` refusal ends in `BudgetExceeded`, and a `refuse` budget meeting
a pair after both its sides reserved leaves both reservations in their windows. The fixture is DEL1a's
(tests/test_select_pair.py) with two of its pairs' counts lowered so the cost-blind route ends under the bar.
"""

from pathlib import Path

import pytest

from model_routing import Budget, BudgetExceeded, BudgetLedger, RateLimited
from test_call_pair import FIRST, KEYS, MESSAGES, harness
from test_call_pair_budget import EST, SECOND
from test_pair_rate_limits import ALL, SIDE, THIRD, executor, limiter, move
from test_select_pair import LEAVES, PAIRS, ROOTS, cost, router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
# r/good+l/dear and r/strong+l/cheap at 30 of 40 fall under the 0.8 bar, so the cost-blind route is r/strong+l/dear and
# r/strong+l/mid above it and r/good+l/mid under it, a fallback the route keeps with `fallback_below_bar`
BLIND = "r/strong+l/dear"
UNDER = "r/good+l/mid"
LIMITS = {model: {"rpm_limit": 100} for model in ("r/strong", "r/good", "l/mid", "l/dear")}


def blind_route():
    return router(pairs={**PAIRS, ("r/good", "l/dear"): 30, ("r/strong", "l/cheap"): 30}, fallback_below_bar=True)


def requests(lim, *models):
    return [lim.counts(model)["requests"] for model in models]


def test_the_routes_and_the_estimates_by_hand():
    d = blind_route().select_pair("t", ROOTS, LEAVES, "cost_blind")
    assert (d.primary, d.fallbacks, d.below_bar, d.below_bar_fallbacks) == (BLIND, (SECOND, UNDER), False, (UNDER,))
    # at 1,000 input and 200 output tokens a side: 0.032, 0.0176 and 0.0048 + 0.0016 = 0.0064
    assert (EST[BLIND], EST[SECOND]) == (0.032, 0.0176) and cost("r/good") + cost("l/mid") == pytest.approx(0.0064)
    assert EST[FIRST] == pytest.approx(0.01616) and EST[THIRD] == pytest.approx(0.0208)


# --- 7 v1.800: a throttle after a downgrade move -----------------------------------------------------------------------

def test_a_pair_throttled_after_a_downgrade_move_ends_it_so_the_call_lands_under_the_bar():
    # the 0.01 cap refuses r/strong+l/dear (0.032) and r/strong+l/mid (0.0176) and holds r/good+l/mid (0.0064)
    lim = limiter({**LIMITS, "r/strong": {"rpm_limit": 1}})
    ledger = BudgetLedger([Budget("cap", 0.01, "downgrade")])
    ex, monitor = executor(lim, blind_route(), ledger)
    calls = []
    result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls), flavor="cost_blind")
    assert result.model == UNDER and calls == [("r/good", "l/mid", MESSAGES)]
    # the move off r/strong+l/dear ended at r/strong+l/mid, above the bar, before its root reserved; that root is
    # refused by r/strong+l/dear's own reservation, which the ledger then refused and which stays in its window
    refused, attempt = monitor.records
    assert (refused["budget_event"], refused["mode"], refused["model"], refused["estimate_usd"]) == (
        "refused", "downgrade", BLIND, EST[BLIND])
    assert "throttled" not in refused
    at = KEYS.index("below_bar") + 1  # an answer under the bar names it (8.1), before its moves and its throttle
    assert list(attempt) == [*KEYS[:at], "below_bar_fallback", *KEYS[at:], "budget_moves", "throttled",
                             "throttle_moves"]
    assert attempt["below_bar_fallback"] is True
    assert (attempt["model"], attempt["outcome"], attempt["attempt"], attempt["final"]) == (UNDER, "ok", 0, True)
    assert attempt["budget_moves"] == [{"entry": BLIND, "model": BLIND, "budget": "cap"}]
    assert attempt["throttled"] is True and attempt["throttle_moves"] == [move(SECOND, "r/strong")]
    assert requests(lim, "r/strong", "l/dear", "l/mid", "r/good") == [1, 1, 1, 1]
    assert ledger.spent_usd("cap") == attempt["cost_usd"] and ledger.held_usd("cap") == 0.0

    # without the limiter the ledger refuses r/strong+l/mid too, and the move stops at the bar
    ledger = BudgetLedger([Budget("cap", 0.01, "downgrade")])
    ex, monitor = executor(None, blind_route(), ledger)
    with pytest.raises(BudgetExceeded) as caught:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls), flavor="cost_blind")
    assert caught.value.model == SECOND and caught.value.attempts == () and len(calls) == 1
    assert [(r["budget_event"], r["model"]) for r in monitor.records] == [("refused", BLIND), ("refused", SECOND)]


def test_a_move_that_stops_at_the_bar_reserves_nothing_for_the_pair_it_never_tries():
    pairs = {**PAIRS, ("r/strong", "l/mid"): 30, ("r/strong", "l/dear"): 30, ("r/good", "l/dear"): 30}
    route = router(pairs=pairs, fallback_below_bar=True)
    decision = route.select_pair("t", ROOTS, LEAVES)
    assert (decision.primary, decision.fallbacks) == (FIRST, decision.below_bar_fallbacks) == (FIRST, (UNDER,
                                                                                                    "r/fair+l/dear"))
    lim = limiter(ALL)
    ex, monitor = executor(lim, route, BudgetLedger([Budget("cap", 0.01, "downgrade")]))
    calls = []
    with pytest.raises(BudgetExceeded) as caught:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls))
    assert caught.value.model == FIRST and caught.value.attempts == () and calls == []
    assert [r["budget_event"] for r in monitor.records] == ["refused"]
    # r/strong+l/cheap reserved both its sides before the ledger refused it; r/good+l/mid, under the bar, reserved none
    assert requests(lim, "r/strong", "l/cheap", "r/good", "l/mid") == [1, 1, 0, 0]


# --- 7 v1.800: a downgrade refusal after a throttle --------------------------------------------------------------------

def test_a_throttled_pair_then_a_downgrade_refusal_ends_the_call_in_budget_exceeded():
    lim = limiter({**LIMITS, "l/dear": {"rpm_limit": 1}})
    lim.reserve("l/dear", 0)
    ex, monitor = executor(lim, blind_route(), BudgetLedger([Budget("cap", 0.01, "downgrade")]))
    calls = []
    with pytest.raises(BudgetExceeded) as caught:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls), flavor="cost_blind")
    # r/strong+l/dear's leaf is throttled, r/strong+l/mid's hold is refused, and the move stops at the bar: the call
    # ends with what its last pair met, the budget's refusal, never the earlier RateLimited
    exc = caught.value
    assert not isinstance(exc, RateLimited) and (exc.model, exc.budget.name, exc.attempts) == (SECOND, "cap", ())
    assert (exc.decision.primary, *exc.decision.fallbacks) == (BLIND, SECOND, UNDER)
    assert calls == [] and [(r["budget_event"], r["model"]) for r in monitor.records] == [("refused", SECOND)]
    assert "throttled" not in monitor.records[0]
    # from v1.816 (row BUDGET5) the throttled pair counts nothing, so r/strong holds r/strong+l/mid's reservation
    # alone, the one the budget's refusal leaves (v1.800); to v1.815 its refused leaf left r/strong at 2
    assert requests(lim, "r/strong", "l/dear", "l/mid", "r/good") == [1, 1, 1, 0]


# --- 7 v1.800: a refuse budget after both sides reserved ---------------------------------------------------------------

def test_a_refuse_budget_meeting_a_pair_after_both_sides_reserved_leaves_both_reservations_in_their_windows():
    now = [0.0]
    lim = limiter({**ALL, "r/strong": {"rpm_limit": 1}, "l/cheap": {"rpm_limit": 1}}, now=now)
    ledger = BudgetLedger([Budget("cap", 0.01, "refuse")])
    ex, monitor = executor(lim, ledger=ledger)
    calls = []
    with pytest.raises(BudgetExceeded) as caught:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls))
    assert (caught.value.model, caught.value.estimate_usd, caught.value.attempts) == (FIRST, EST[FIRST], ())
    assert calls == [] and [r["budget_event"] for r in monitor.records] == ["refused"]
    assert ledger.spent_usd("cap") == 0.0 and ledger.held_usd("cap") == 0.0
    count = {"requests": 1, "tokens": SIDE, "batch_requests": 0, "batch_tokens": 0}
    assert lim.counts("r/strong") == lim.counts("l/cheap") == count
    # a later call in the window meets both reservations: r/strong is refused for both pairs it roots
    later, log = executor(lim)
    assert later.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls)).model == THIRD
    assert log.records[-1]["throttle_moves"] == [move(FIRST, "r/strong"), move(SECOND, "r/strong")]
    now[0] = 60.0  # the window has passed
    assert later.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls)).model == FIRST
    assert [(root, leaf) for root, leaf, _ in calls] == [("r/good", "l/dear"), ("r/strong", "l/cheap")]


# --- the spec, CHANGELOG and Status lines ------------------------------------------------------------------------------

def test_design_and_changelog_state_v1_800_and_the_status_line_no_longer_holds_it():
    # one further from the end from v1.818 (row BUDGET6), whose sub-bullet ends 7
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet ends 7
    # named test_design_changelog_and_status_state_v1_800 until row T90 (at v1.808, review iter-697 nit 9's siblings):
    # v1.800's clause left the Status line at v1.805 (row FIT2), its CHANGELOG line staying
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    lines = seven.rstrip("\n").split("\n")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # forty-one further from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), one from v1.873 (row BUDGET7a); from v1.812 (row BUDGET3c) v1.812's sub-bullet follows it, from v1.813 (row BUDGET4a) v1.813's,
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    last = lines[-67]
    # and from v1.814 (row BUDGET4b) v1.814's ends 7
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-66].startswith("  - v1.812 a 429 closes its model (row BUDGET3, part BUDGET3c, ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-64].startswith("  - v1.813 a refused call's ID (row BUDGET4, part BUDGET4a): ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-63].startswith("  - v1.814 a call refused whole leaves a record (row BUDGET4, part BUDGET4b): ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-68].startswith("  - v1.799 pairs under a rate limiter (row BUDGET2c3c, ")
    assert last.startswith("  - v1.800 a pair route under a limiter and a budget (row T89, review iter-693 should-fix "
                           "1): ")
    for said in ("a pair the limiter refuses after a `downgrade` move (v1.681) ends the move, as a refused entry "
                 "ends `.call`'s (v1.792)",
                 "the `moving` check comes before the pair's reservations",
                 "the call may then land on a pair under the bar where, without the limiter, the ledger's refusal of "
                 "the throttled pair would have ended it",
                 "its record carrying `below_bar_fallback`, `budget_moves` and then `throttled` and `throttle_moves` "
                 "(8.1 v1.792)",
                 "A move that stops at the bar ends the call before the pair it never tries reserves either side.",
                 "never the earlier `RateLimited`",
                 "with both reservations staying in their windows",
                 "No code changes",
                 "Without a limiter every decision, record, budget record and exception keeps its v1.799 bytes",
                 "Tests (tests/test_pair_rate_limit_budgets.py)"):
        assert last.count(said) == 1, said
    assert len(last.encode("utf-8")) <= 3_000 and last.isascii()
    status = design.split("\n")[2]
    # its clause was second from v1.801 (row DOC65) and left the line at v1.805 (row FIT2), its CHANGELOG line staying
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert status.count("v1.800, docs and tests: DESIGN 7 states that under a `rate_limiter` a pair route meets a "
                        "budget as `.call` does, ") == 0
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("(row T89); v1.799, spec, code and tests: ") == 0  # v1.799's clause left the line at v1.804
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and status.isascii()
    assert "(row BUDGET2c2b)" not in status  # v1.795's clause left the line at v1.800
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-405].startswith("- v1.800 (2026-12-04): docs and tests (7, row T89). DESIGN 7 states for a pair "
                                    "route under a `rate_limiter` and a budget what v1.799 does: ")
    assert changelog[-405].endswith(" No code behaviour, route, decision, record, README transcript or evidence file "
                                  "changes.")
    assert len(changelog[-405].encode("utf-8")) <= 600 and changelog[-405].isascii()
    assert changelog[-406].startswith("- v1.799 (2026-12-04): ")
