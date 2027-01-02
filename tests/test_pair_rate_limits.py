"""DESIGN 7 and 8.1 v1.799 (row BUDGET2c3c, the last part of row BUDGET2c3): pairs under a rate limiter.

On an executor with a `RateLimiter`, `.call_pair` runs, and so does `.call_delegated` given a `harness`, whose pair
route runs on `.call_pair`'s attempt loop. Before each pair's ledger hold and its harness call, the pair reserves its
root and then its leaf, each at that side's input plus output tokens in the hold's estimate (the pair key's mean side
tokens when it holds them, else the task's expected sizes), batch when the task is `batchable`. A refused side makes
no hold, no harness call and no attempt and moves the call to the next pair, every later record carrying `throttled`
and `throttle_moves`, and the last pair tried refused raises its `RateLimited`. No call method is refused under a
limiter any more. The fixture is DEL1a's (tests/test_select_pair.py), whose cost-effective route is r/strong+l/cheap,
r/strong+l/mid and r/good+l/dear. Committed ahead of the code (v1.799 red commit): every pair call under a limiter
fails on v1.798, where `.call_pair` raises `call_pair cannot run under a rate_limiter in this version` and
`.call_delegated` with a harness `call_delegated with a harness cannot run under a rate_limiter in this version`.
"""

import inspect
import itertools
import json
from pathlib import Path

import pytest

import model_routing.executor as executor_module
from model_routing import (AllModelsFailed, Budget, BudgetLedger, Executor, FakeProvider, Monitor, RateLimited,
                           RateLimiter)
from model_routing.monitor import RECORD_KEYS
from test_call_delegated_pair import BRIEF, ROUTE, decide
from test_call_pair import FIRST, KEYS, MESSAGES, SIDES, TS, harness, side_cost
from test_call_pair_budget import EST, SECOND
from test_select_pair import LEAVES, ROOTS, router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
THIRD = "r/good+l/dear"
# each side at the task's expected sizes, 1,000 input and 200 output tokens, the sizes the pair's hold reads
SIDE = 1000 + 200
ALL = {model: {"rpm_limit": 100} for model in ROOTS + LEAVES}


def executor(limiter, route=None, ledger=None):
    ticks, ids = itertools.count(), itertools.count()
    monitor = Monitor()
    ex = Executor(route or router(), FakeProvider({}), monitor=monitor, clock=lambda: float(next(ticks)),
                  now=lambda: TS, id_factory=lambda: f"call-{next(ids)}", ledger=ledger, rate_limiter=limiter)
    return ex, monitor


def limiter(limits, batch_share=0.5, now=None):
    now = [0.0] if now is None else now
    return RateLimiter(limits, batch_share=batch_share, clock=lambda: now[0])


def move(entry, model, batch=False, limit="rpm_limit"):
    return {"entry": entry, "model": model, "limit": limit, "batch": batch}


def in_order(record):
    order = [key for key, _ in RECORD_KEYS]
    return all(key in order for key in record) and list(record) == sorted(record, key=order.index)


class Spy(RateLimiter):
    """A limiter that logs each reservation with what the ledger holds at that moment."""

    def __init__(self, limits, events, held):
        super().__init__(limits)
        self.events, self.held = events, held

    def reserve(self, model, tokens, *, batch=False):
        self.events.append(("reserve", model, tokens, batch, self.held()))
        return super().reserve(model, tokens, batch=batch)

    def reserve_all(self, reservations, *, batch=False):
        # from v1.816 (row BUDGET5) a pair's two sides reach the limiter in one reserve_all, logged a side each
        for model, tokens in reservations:
            self.events.append(("reserve", model, tokens, batch, self.held()))
        return super().reserve_all(reservations, batch=batch)


def test_the_side_bound_by_hand_and_the_route():
    task = router().tasks["t"]
    assert (task.expected_input_tokens, task.expected_output_tokens) == (1000, 200) and SIDE == 1200
    assert ROUTE == (FIRST, SECOND, THIRD)


# --- 7 v1.799: each pair reserves its root and then its leaf -----------------------------------------------------------

@pytest.mark.parametrize("batchable", [False, True], ids=["online", "batch"])
def test_each_pair_reserves_its_root_then_its_leaf_at_the_hold_sizes_before_the_hold_and_the_harness(batchable):
    events = []
    ledger = BudgetLedger([Budget("cap", 10.0, "warn")])
    spy = Spy(ALL, events, lambda: ledger.held_usd("cap"))
    ex, monitor = executor(spy, router(batchable=batchable), ledger)
    calls = []
    run = harness(calls, {FIRST: "outage"})

    def logged(root, leaf, messages):
        events.append(("harness", root, leaf, ledger.held_usd("cap")))
        return run(root, leaf, messages)

    result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, logged)
    assert result.model == SECOND and (result.decision.primary, *result.decision.fallbacks) == ROUTE
    assert events == [("reserve", "r/strong", SIDE, batchable, 0.0), ("reserve", "l/cheap", SIDE, batchable, 0.0),
                      ("harness", "r/strong", "l/cheap", EST[FIRST]),
                      ("reserve", "r/strong", SIDE, batchable, 0.0), ("reserve", "l/mid", SIDE, batchable, 0.0),
                      ("harness", "r/strong", "l/mid", EST[SECOND])]
    count = {"requests": 1, "tokens": SIDE, "batch_requests": int(batchable), "batch_tokens": SIDE * batchable}
    assert spy.counts("l/cheap") == spy.counts("l/mid") == count
    assert spy.counts("r/strong") == {key: 2 * value for key, value in count.items()}
    assert all("throttled" not in r for r in monitor.records)


def test_each_side_reserves_the_pair_keys_mean_side_tokens_when_it_holds_them():
    extra = {("r/strong", "l/cheap"): {"root_input_tokens": 2000, "root_output_tokens": 500,
                                       "leaf_input_tokens": 30000, "leaf_output_tokens": 3000,
                                       "side_trials": 10}}
    route = router(pair_extra=extra)
    assert route.stats.mean_side_tokens("t", FIRST) == ((200, 50), (3000, 300))
    room = limiter(ALL)
    ex, _ = executor(room, route)
    assert ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness([])).model == FIRST
    assert room.counts("r/strong")["tokens"] == 200 + 50 and room.counts("l/cheap")["tokens"] == 3000 + 300


def test_batch_pairs_take_their_share_of_a_roots_limit_and_online_ones_the_rest():
    now = [0.0]
    shared = limiter({"r/strong": {"rpm_limit": 4}}, now=now)
    batch, batch_log = executor(shared, router(batchable=True))
    online, online_log = executor(shared)
    calls = []
    run = harness(calls)
    assert [batch.call_pair("t", ROOTS, LEAVES, MESSAGES, run).model for _ in range(3)] == [FIRST, FIRST, THIRD]
    third = batch_log.records[-1]
    assert (third["model"], third["outcome"], third["final"], third["attempt"]) == (THIRD, "ok", True, 0)
    # both pairs on r/strong are refused by its batch share, so the call lands on r/good+l/dear
    assert third["throttled"] is True
    assert third["throttle_moves"] == [move(FIRST, "r/strong", True), move(SECOND, "r/strong", True)]
    assert ["throttled" in r for r in batch_log.records] == [False, False, True]
    # online pairs are never throttled by the batch share: they take the two requests left, then move
    assert [online.call_pair("t", ROOTS, LEAVES, MESSAGES, run).model for _ in range(3)] == [FIRST, FIRST, THIRD]
    assert online_log.records[-1]["throttle_moves"] == [move(FIRST, "r/strong"), move(SECOND, "r/strong")]
    assert shared.counts("r/strong") == {"requests": 4, "tokens": 4 * SIDE, "batch_requests": 2,
                                         "batch_tokens": 2 * SIDE}
    now[0] = 60.0  # the window has passed: r/strong admits again
    assert batch.call_pair("t", ROOTS, LEAVES, MESSAGES, run).model == FIRST
    assert "throttled" not in batch_log.records[-1]
    assert [(root, leaf) for root, leaf, _ in calls] == [("r/strong", "l/cheap")] * 2 + [("r/good", "l/dear")] \
        + [("r/strong", "l/cheap")] * 2 + [("r/good", "l/dear"), ("r/strong", "l/cheap")]


# --- 7 v1.799: a refused pair ------------------------------------------------------------------------------------------

def test_a_refused_leaf_makes_no_hold_or_harness_call():
    # named test_a_refused_leaf_leaves_its_roots_reservation_and_makes_no_hold_or_harness_call until v1.816 (row
    # BUDGET5), from which a refused pair counts nothing in either window (tests/test_pair_reserve_all.py)
    lim = limiter({"r/strong": {"rpm_limit": 100}, "l/cheap": {"rpm_limit": 1}})
    lim.reserve("l/cheap", 0)
    ledger = BudgetLedger([Budget("cap", 10.0, "warn")])
    ex, monitor = executor(lim, ledger=ledger)
    calls, held = [], []
    run = harness(calls)

    def logged(root, leaf, messages):
        held.append(ledger.held_usd("cap"))
        return run(root, leaf, messages)

    result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, logged, tags={"suite": "t"})
    assert result.model == SECOND and calls == [("r/strong", "l/mid", MESSAGES)]
    assert held == [EST[SECOND]]  # the refused pair held nothing
    assert ledger.spent_usd("cap") == side_cost("r/strong", "l/mid") and ledger.held_usd("cap") == 0.0
    # to v1.815 the refused pair's root stayed in its window, 2 requests here; from v1.816 it is not counted
    assert lim.counts("r/strong")["requests"] == 1 and lim.counts("l/cheap")["requests"] == 1
    [record] = monitor.records
    assert list(record) == [*KEYS, "throttled", "throttle_moves"] and in_order(record)
    assert (record["model"], record["attempt"], record["final"], record["tags"]) == (SECOND, 0, True,
                                                                                    {"suite": "t"})
    assert record["throttled"] is True and record["throttle_moves"] == [move(FIRST, "l/cheap")]
    assert {key: record[key] for key in SIDES} == SIDES


def test_a_call_whose_every_pair_is_refused_raises_rate_limited_with_no_attempt_or_harness_call_and_one_record():
    # named test_a_call_whose_every_pair_is_refused_raises_rate_limited_with_no_attempt_harness_call_or_record until
    # v1.814 (row BUDGET4b), whose throttle record is the one
    lim = limiter({"r/strong": {"rpm_limit": 1}, "r/good": {"rpm_limit": 1}}, batch_share=0)
    ledger = BudgetLedger([Budget("cap", 10.0, "warn")])
    ex, monitor = executor(lim, router(batchable=True), ledger)
    calls = []
    with pytest.raises(RateLimited) as caught:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls))
    refusal = caught.value
    assert (refusal.model, refusal.limit, refusal.batch) == ("r/good", "rpm_limit", True)
    assert refusal.attempts == () and (refusal.decision.primary, *refusal.decision.fallbacks) == ROUTE
    assert refusal.throttle_moves == (move(FIRST, "r/strong", True), move(SECOND, "r/strong", True),
                                      move(THIRD, "r/good", True))
    assert refusal.run is None
    # v1.814 (row BUDGET4b): its throttle record alone
    assert calls == [] and [r["throttle_event"] for r in monitor.records] == ["refused"]
    assert ledger.spent_usd("cap") == 0.0 and ledger.held_usd("cap") == 0.0


def test_a_refusal_after_an_error_raises_it_and_an_error_after_a_refusal_raises_all_models_failed():
    lim = limiter({"r/good": {"rpm_limit": 1}})
    lim.reserve("r/good", 0)
    ex, monitor = executor(lim)
    calls = []
    with pytest.raises(RateLimited) as caught:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls, {FIRST: "outage", SECOND: "outage"}))
    assert [(a.model, a.outcome) for a in caught.value.attempts] == [(FIRST, "error"), (SECOND, "error")]
    assert caught.value.throttle_moves == (move(THIRD, "r/good"),)
    assert monitor.records[-1]["throttle_event"] == "refused"  # v1.814 (row BUDGET4b): the call's throttle record
    assert [(r["model"], r["final"], "throttled" in r) for r in monitor.records[:-1]] == [(FIRST, False, False),
                                                                                    (SECOND, False, False)]
    assert len(calls) == 2

    lim = limiter({"l/cheap": {"rpm_limit": 1}})
    lim.reserve("l/cheap", 0)
    ex, monitor = executor(lim)
    with pytest.raises(AllModelsFailed) as failed:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness([], {SECOND: "outage", THIRD: "outage"}))
    assert [(a.model, a.outcome) for a in failed.value.attempts] == [(SECOND, "error"), (THIRD, "error")]
    assert [(r["model"], r["final"], r["throttle_moves"]) for r in monitor.records] == [
        (SECOND, False, [move(FIRST, "l/cheap")]), (THIRD, True, [move(FIRST, "l/cheap")])]


# --- 7 v1.799: a hand-off given a harness ------------------------------------------------------------------------------

def test_a_hand_off_given_a_harness_reserves_and_raises_as_call_pair_does():
    d = decide()
    assert (d.mode, (d.route.primary, *d.route.fallbacks), d.parent) == ("delegate", ROUTE, "r/weak")
    lim = limiter({"l/cheap": {"rpm_limit": 1}})
    lim.reserve("l/cheap", 0)
    ex, monitor = executor(lim, router(solo=False))
    calls = []
    result = ex.call_delegated(d, BRIEF, tags={"team": "x"}, harness=harness(calls))
    assert result.model == SECOND and result.decision is d.route and calls == [("r/strong", "l/mid", BRIEF)]
    [record] = monitor.records
    assert record["tags"] == {"team": "x", "delegated": "true", "parent": "r/weak"}
    assert record["throttled"] is True and record["throttle_moves"] == [move(FIRST, "l/cheap")]

    lim = limiter({"r/strong": {"rpm_limit": 1}, "r/good": {"rpm_limit": 1}})
    lim.reserve("r/strong", 0)
    lim.reserve("r/good", 0)
    ex, monitor = executor(lim, router(solo=False))
    with pytest.raises(RateLimited) as caught:
        ex.call_delegated(d, BRIEF, harness=harness(calls))
    assert caught.value.decision is d.route and caught.value.attempts == ()
    assert caught.value.throttle_moves == (move(FIRST, "r/strong"), move(SECOND, "r/strong"), move(THIRD, "r/good"))
    # v1.814 (row BUDGET4b): its throttle record alone
    assert [r["throttle_event"] for r in monitor.records] == ["refused"] and len(calls) == 1
    # a harness that is no callable still raises v1.685's error, now under a limiter too
    with pytest.raises(ValueError, match="harness must be None or a callable, got str"):
        ex.call_delegated(d, BRIEF, harness="not callable")


# --- 7 v1.799: unchanged without a limiter -----------------------------------------------------------------------------

def _run(lim, script):
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    ex, monitor = executor(lim, ledger=ledger)
    results = [ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness([], script), tags={"k": "v"}) for _ in range(2)]
    results.append(ex.call_delegated(decide(), BRIEF, harness=harness([], script)))
    return (json.dumps(monitor.records), [r.model for r in results],
            [json.dumps(r.decision.to_dict()) for r in results], ledger.spent_usd("w"))


@pytest.mark.parametrize("script", [{FIRST: "outage"}, {}], ids=["fallback", "first"])
def test_the_records_of_pair_calls_with_no_limiter_and_with_one_that_refuses_nothing_are_equal(script):
    without = _run(None, script)
    roomy = limiter({model: {"rpm_limit": 100, "tpm_limit": 10 ** 6} for model in ROOTS + LEAVES})
    assert _run(roomy, script) == without
    assert "throttled" not in without[0] and '"delegated": "true"' in without[0]
    # r/strong is the root of both pairs a call tries, so it reserves once per pair tried
    assert roomy.counts("r/strong") == {"requests": 6 if script else 3, "tokens": (6 if script else 3) * SIDE,
                                        "batch_requests": 0, "batch_tokens": 0}
    assert roomy.counts("l/cheap")["requests"] == 3 and roomy.counts("l/mid")["requests"] == (3 if script else 0)


# --- 7 v1.799: no method refused --------------------------------------------------------------------------------------

def test_no_call_method_is_refused_under_a_limiter():
    assert not hasattr(Executor, "_unlimited")
    assert "cannot run under a rate_limiter" not in inspect.getsource(executor_module)


# --- 7 v1.799: the docstrings ------------------------------------------------------------------------------------------

def _doc(obj):
    return " ".join(inspect.getdoc(obj).split())


def test_the_docstrings_of_executor_call_pair_and_call_delegated_name_pairs_under_a_limiter():
    assert _doc(Executor).count("and from v1.799 each pair of a ``.call_pair`` call, or of a ``.call_delegated`` "
                                "hand-off given a ``harness``, reserves its root and then its leaf at the side sizes "
                                "its ledger hold reads") == 1
    assert _doc(Executor.call_pair).count(
        "Under a ``rate_limiter`` each pair reserves its root and then its leaf, each at that side's input and output "
        "tokens in the hold's estimate, batch when the task is ``batchable``, before its hold and its harness call, a "
        "refused side moving the call to the next pair and the last pair tried refused raising :class:`RateLimited` "
        "(DESIGN 7 v1.799).") == 1
    assert _doc(Executor.call_delegated).count("and a decision given a ``harness`` reserves each pair as "
                                               ":meth:`call_pair` does (7 v1.797 and v1.799).") == 1
    assert "raises ``ValueError`` before any other check (7 v1.797)" not in _doc(Executor.call_delegated)


# --- the spec, CHANGELOG and Status lines ------------------------------------------------------------------------------

def test_design_and_changelog_state_v1_799_and_the_status_line_no_longer_holds_it():
    # one further from the end from v1.818 (row BUDGET6), whose sub-bullet ends 7
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet ends 7
    # named test_design_changelog_and_status_state_v1_799 until row T90 (at v1.808, review iter-697 nit 9's siblings):
    # v1.799's clause left the Status line at v1.804 (row BUDGET2d2), its CHANGELOG line staying
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    lines = seven.rstrip("\n").split("\n")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # forty-one further from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), one from v1.873 (row BUDGET7a); from v1.800 (row T89) v1.800's sub-bullet follows it, from v1.812 (row BUDGET3c) v1.812's,
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    last = lines[-68]
    # from v1.813 (row BUDGET4a) v1.813's, and from v1.814 (row BUDGET4b) v1.814's ends 7
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-67].startswith("  - v1.800 a pair route under a limiter and a budget (row T89, ")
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
    assert last.startswith("  - v1.799 pairs under a rate limiter (row BUDGET2c3c, the last part of row BUDGET2c3, "
                           "which closes it and row BUDGET2c): `.call_pair` on an executor with a limiter runs, ")
    for said in ("and so does `.call_delegated` given a `harness` (v1.685)",
                 "the executor reserves the pair's root and then its leaf, each "
                 "`rate_limiter.reserve(side, tokens, batch=task.batchable)`",
                 "the pair key's mean side tokens when the key holds them (4.3 v1.671), else the task's expected input "
                 "and output tokens",
                 "its `throttle_moves` object naming the pair's ID as `entry` and the refused side's model as `model`",
                 "after its four side keys (8.1 v1.678)",
                 "A leaf refused after its root was admitted leaves the root's reservation in its window",
                 "a call whose every pair is refused writes no record",
                 "Stated limit: the limiter counts one request of each side per pair run",
                 "`Executor._unlimited` is removed",
                 "Without a limiter every decision, record, budget record and exception keeps its v1.798 bytes",
                 "Tests (tests/test_pair_rate_limits.py)"):
        assert last.count(said) == 1, said
    assert len(last.encode("utf-8")) <= 6_000 and last.isascii()
    [refused] = [x for x in lines if x.startswith("  - Refused before any `select`, ID or call, ")]
    assert refused.startswith("  - Refused before any `select`, ID or call, each `ValueError`: from v1.799 no call "
                              "method (row BUDGET2c3c). `.call_pair` and `.call_delegated` with a `harness` were "
                              "refused on an executor with a limiter from v1.792 to v1.798, ")
    assert refused.count("and both run from v1.799 (below). ") == 1
    eight1 = design[design.index("### 8.1 "):design.index("### 8.2 ")]
    assert eight1.count("or from 7 v1.799 of a `.call_pair` call or a `.call_delegated` hand-off given a `harness` "
                        "(row BUDGET2c3c), written after a `rate_limiter` first refused one of its route entries") == 1
    for key in ("throttled", "throttle_moves"):
        assert eight1.count(f"| `{key}` | {'boolean' if key == 'throttled' else 'array'} | a `.call`'s, a "
                            f"`.call_pair`'s, a `.call_delegated` hand-off's or a `.call_workflow` step's attempt "
                            f"records once a `rate_limiter` has refused one of its entries | v1.792 |") == 1
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads
    # v1.799's clause came second from v1.800 (row T89)
    assert status.count("(row T89); v1.799, spec, code and tests: under a `rate_limiter`, `.call_pair` and "
                        "`.call_delegated` given a `harness` run, ") == 0
    # v1.798's clause left the line at v1.803 (row DOC66) and v1.799's ended it until it left at v1.804 (row
    # BUDGET2d2), its CHANGELOG line staying, so v1.800's ended it
    assert "(row BUDGET2c3c); v1.798, " not in status
    assert "so no call method is refused under a limiter (row BUDGET2c3c)" not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and status.isascii()
    assert "; v1.794, spec, code and tests: " not in status  # v1.794's clause left the line at v1.799
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-404].startswith("- v1.799 (2026-12-04): spec, code and tests (7, 8.1, row BUDGET2c, part "
                                    "BUDGET2c3c). Under a `rate_limiter`, `.call_pair` and `.call_delegated` given a "
                                    "`harness` run: ")
    assert changelog[-404].endswith(" Without a limiter no route, decision, record, README transcript or evidence file "
                                  "changes.")
