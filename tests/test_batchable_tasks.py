"""DESIGN 4.2, 5.1 and 5.2 v1.767 (row BATCH1b, the second part of BATCH1): `batchable` and `select` at batch rates.

`Task.batchable` (default False) says the task's work need not be answered at once. Under `cost_effective`, `select`
prices a batchable task's registry models with `Model.cost(..., batch=True)` (4.1 v1.765), so a model with batch
rates is ranked at them and one without keeps its standard rates, and each candidate names `price_kind`. Under
`cost_blind`, or on a task that is not batchable, every decision keeps its v1.766 bytes. Cascades, procedures, pairs,
workflows, the delegation decision and the executor stay at standard rates in this version (rows BATCH1d, BATCH1e).

From DESIGN 5.1 and 5.2 v1.768 (row BATCH1d, the third part of BATCH1) a batchable task's cascades, procedures and
`select_pair`'s pairs leave that list under `cost_effective`: each model they call is priced at its own batch rates
where it has them, each candidate naming `price_kind`, `batch` when one of its models has batch rates, while a
procedure whose key holds a recorded cost keeps that mean, `standard`. Workflows, the delegation decision (its
pairs too) and the executor stay at standard rates (row BATCH1e).

From DESIGN 5.2 v1.769 (row BATCH1e, the fourth part of BATCH1) those stay at standard rates as a rule, each for
a stated reason: `select_workflow` reads recorded run costs, the delegation decision's parent waits on each call,
the executor (its records, ledger estimate, settled cost and `billing_bound`) calls the provider at once, the
monitor reprices records made at standard rates, and the evaluator prices dataset calls made at them.
Review iter-648 must-fix 1 and should-fix 1 restate three reasons: the delegation decision models a live parent
that waits on each call, an assumption of 13.2; `select_workflow` and the evaluator read a recorded cost as given; and
the monitor and the evaluator price tokens at standard rates since a record or a row names no endpoint.
"""

import dataclasses
import json
import math
from pathlib import Path

import pytest

from model_routing import (Budget, BudgetExceeded, BudgetLedger, Cascade, Completion, Executor, FakeProvider, Model,
                           Monitor, Procedure, ProcedureResult, Registry, Router, Stats, Task, Variant, Workflow,
                           load_tasks, report)
from model_routing.budget import billing_bound
from model_routing.cli import main
from model_routing.delegation import decide_delegation
from model_routing.evaluate import _routed_router, _row_to_outcome
from model_routing.executor import estimate_prompt_tokens
from model_routing.demo import _tasks_json

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"

# fiction prices, USD per 1M tokens: f/a is dearer at standard rates and cheaper at its batch rates than f/b
A = Model("f/a", "fa", 3.0, 15.0, 100_000, batch_price_in=0.5, batch_price_out=2.0)
B = Model("f/b", "fb", 1.0, 5.0, 100_000)
# at the task's expected 1,000 input and 200 output tokens:
A_STANDARD = (1000 * 3.0 + 200 * 15.0) / 1_000_000  # 0.006
A_BATCH = (1000 * 0.5 + 200 * 2.0) / 1_000_000  # 0.0009
B_STANDARD = (1000 * 1.0 + 200 * 5.0) / 1_000_000  # 0.002


def _stats():
    stats = Stats()
    stats.add("t", "f/a", 95, 100)  # Wilson lower bound about 0.888
    stats.add("t", "f/b", 98, 100)  # about 0.930, so cost_blind picks f/b
    return stats


def _router(batchable, stats=None, **task):
    return Router(Registry([A, B]), {"t": Task("t", 0.8, batchable=batchable, **task)},
                  _stats() if stats is None else stats)


def _by_id(decision):
    return {c.model_id: c for c in decision.candidates}


def _bytes(decision):
    return json.dumps(decision.to_dict(), sort_keys=False)


# --- 4.2 v1.767: the field --------------------------------------------------------------------------------------------

def test_batchable_is_the_last_field_and_defaults_to_false():
    names = [f.name for f in dataclasses.fields(Task)]
    assert names[-3:] == ["min_cache_hit_rate", "cache_miss_calls", "batchable"]
    assert Task("t", 0.5).batchable is False
    assert Task("t", 0.5, batchable=True).batchable is True


@pytest.mark.parametrize("value", [1, 0, "true", None, 1.0])
def test_batchable_is_a_bool(value):
    with pytest.raises(ValueError, match=r"task 't': batchable must be a bool"):
        Task("t", 0.5, batchable=value)


def test_load_tasks_reads_it_and_a_row_without_it_gets_false(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": [{"name": "w", "bar": 0.5, "batchable": True},
                                          {"name": "x", "bar": 0.5, "batchable": False},
                                          {"name": "y", "bar": 0.5}]}), encoding="utf-8")
    tasks = load_tasks(path)
    assert [tasks[n].batchable for n in "wxy"] == [True, False, False]
    path.write_text(json.dumps({"tasks": [{"name": "z", "bar": 0.5, "batchable": "yes"}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="batchable must be a bool"):
        load_tasks(path)


def test_the_packaged_tasks_are_not_batchable():
    assert not any(t.batchable for t in load_tasks(ROOT / "model_routing" / "data" / "example_tasks.json").values())


def test_the_demo_tasks_file_holds_the_key_only_when_true():
    assert "batchable" not in _tasks_json(Task("t", 0.5))
    assert json.loads(_tasks_json(Task("t", 0.5, batchable=True)))["tasks"][0]["batchable"] is True


# --- 5.2 v1.767: the cost_effective primary flips on batchable alone --------------------------------------------------

def test_the_cost_effective_primary_flips_on_batchable_alone():
    plain = _router(False).select("t", "cost_effective")
    batch = _router(True).select("t", "cost_effective")
    assert (plain.primary, plain.fallbacks) == ("f/b", ("f/a",))
    assert (batch.primary, batch.fallbacks) == ("f/a", ("f/b",))
    a, b = _by_id(batch)["f/a"], _by_id(batch)["f/b"]
    assert a.list_cost == a.routing_cost == pytest.approx(A_BATCH, rel=1e-12) and a.price_kind == "batch"
    assert b.list_cost == b.routing_cost == pytest.approx(B_STANDARD, rel=1e-12) and b.price_kind == "standard"
    assert _by_id(plain)["f/a"].list_cost == pytest.approx(A_STANDARD, rel=1e-12)
    assert all(c.price_kind is None for c in plain.candidates)


def test_cost_blind_picks_the_same_and_keeps_every_byte():
    plain = _router(False).select("t", "cost_blind")
    batch = _router(True).select("t", "cost_blind")
    assert plain.primary == batch.primary == "f/b"
    assert _bytes(plain) == _bytes(batch)
    assert all(c.price_kind is None for c in batch.candidates)
    assert _by_id(batch)["f/a"].list_cost == pytest.approx(A_STANDARD, rel=1e-12)


def test_a_task_that_is_not_batchable_writes_no_price_kind_key():
    data = _router(False).select("t", "cost_effective").to_dict()
    assert all("price_kind" not in c for c in data["candidates"])


def test_price_kind_is_written_after_reason_and_before_the_time():
    data = _router(True).select("t", "cost_effective").to_dict()
    for c in data["candidates"]:
        assert list(c)[-2:] == ["reason", "price_kind"]
    timed = _router(True, max_p95_ms=1000.0).select("t", "cost_effective").to_dict()
    assert list(timed["candidates"][0])[-2:] == ["price_kind", "p95_latency_ms"]


def test_a_slice_takes_the_tasks_batchable():
    stats = _stats()
    stats.add("t@s", "f/a", 95, 100)
    stats.add("t@s", "f/b", 98, 100)
    router = Router(Registry([A, B]), {"t": Task("t", 0.8, batchable=True, slices={"s": {"bar": 0.8}})}, stats)
    decision = router.select("t", "cost_effective", slice="s")
    assert decision.primary == "f/a" and _by_id(decision)["f/a"].price_kind == "batch"


def test_cost_per_success_is_at_the_batch_rate():
    decision = _router(True, failure_policy="retry_same").select("t", "cost_effective")
    a = _by_id(decision)["f/a"]
    assert decision.primary == "f/a"
    assert decision.expected_cost_per_success_usd == pytest.approx(A_BATCH / a.quality_lb, rel=1e-12)


# --- 5.2 v1.767: measured sizes and cache counts at batch rates -------------------------------------------------------

def _cached_stats():
    stats = Stats()  # mean 2,000 input and 100 output tokens a call, 1,500 of the input read from the cache
    stats.add("t", "f/a", 95, 100, input_tokens=200_000, output_tokens=10_000, cached_input_tokens=150_000,
              cached_trials=100)
    stats.add("t", "f/b", 98, 100)
    return stats


def test_a_breakdown_holds_its_parts_at_the_batch_rates():
    a = _by_id(_router(True, _cached_stats()).select("t", "cost_effective"))["f/a"]
    # every token at the batch rates, the cached reads at batch_price_in: (2000 * 0.5 + 100 * 2.0) / 1e6
    assert a.list_cost == pytest.approx(0.0012, rel=1e-12)
    assert a.cost_breakdown == pytest.approx((500 * 0.5 / 1e6, 1500 * 0.5 / 1e6, 0.0, 100 * 2.0 / 1e6), rel=1e-12)
    assert math.fsum(a.cost_breakdown) == pytest.approx(a.list_cost, rel=1e-12)
    assert a.cache_price_unknown == ("price_cached_in",) and a.price_kind == "batch"
    plain = _by_id(_router(False, _cached_stats()).select("t", "cost_effective"))["f/a"]
    assert plain.list_cost == pytest.approx((2000 * 3.0 + 100 * 15.0) / 1e6, rel=1e-12)
    assert plain.cost_breakdown == pytest.approx((500 * 3.0 / 1e6, 1500 * 3.0 / 1e6, 0.0, 100 * 15.0 / 1e6), rel=1e-12)


def test_a_cold_session_price_is_at_the_batch_rates_too():
    decision = _router(True, _cached_stats()).select("t", "cost_effective", session_route="f/b")
    a = _by_id(decision)["f/a"]
    assert a.list_cost == pytest.approx(0.0012, rel=1e-12)
    assert a.cost_breakdown == pytest.approx((2000 * 0.5 / 1e6, 0.0, 0.0, 100 * 2.0 / 1e6), rel=1e-12)
    assert a.price_kind == "batch" and decision.session_pricing == "conservative"


# --- 5.2 v1.768: cascades, procedures and pairs at batch rates (row BATCH1d) ------------------------------------------

def _poll(call, item):
    return ProcedureResult(output="ok")


PROC = Procedure("poll", "v1", _poll, max_model_calls=1, max_tool_calls=0, model="f/a")
C = Model("f/c", "fc", 2.0, 8.0, 100_000)  # fiction too, and like f/b without batch rates


def _flip_stats():
    stats = Stats()
    stats.add("t", "f/a", 50, 100)  # below the 0.8 bar alone, so f/a is priced only inside the route under test
    stats.add("t", "f/b", 98, 100)  # about 0.930
    return stats


def test_a_procedure_with_a_recorded_cost_keeps_its_mean_and_says_standard():
    def run(batchable):
        stats = _stats()
        stats.add("t", PROC.id, 99, 100, cost_usd=0.5)
        return _by_id(_router(batchable, stats).select("t", "cost_effective", procedures=[PROC]))[PROC.id]
    plain, batch = run(False), run(True)
    assert batch.list_cost == plain.list_cost == pytest.approx(0.005, rel=1e-12)
    assert (plain.price_kind, batch.price_kind) == (None, "standard")


def test_an_unmeasured_procedure_is_one_call_of_its_model_at_its_batch_rates():
    # no trials and so no mean cost on its key, so its cost is one call of f/a at the task's 1,000 input and 200
    # output tokens (5.2 v1.577): 0.0009 at f/a's batch rates, where its standard rates give 0.006 (v1.768)
    def run(batchable):
        return _by_id(_router(batchable).select("t", "cost_effective", procedures=[PROC]))[PROC.id]
    plain, batch = run(False), run(True)
    assert batch.trials == 0
    assert batch.list_cost == batch.routing_cost == pytest.approx(A_BATCH, rel=1e-12)
    assert plain.list_cost == plain.routing_cost == pytest.approx(A_STANDARD, rel=1e-12)
    assert (plain.price_kind, batch.price_kind) == (None, "batch")


def test_a_procedure_s_own_price_moves_only_while_it_has_no_trial():
    # a procedure key with trials holds a recorded cost (4.3 v1.577), so the one priced at f/a's batch rates has no
    # trial and 5.3 never chooses it, while a measured one keeps its recorded mean (5.2 v1.768's Unchanged); with
    # f/a below the bar no route it is weighed against moves either (review iter-647-fallback must-fix 1)
    with pytest.raises(ValueError, match="cost_usd must be a finite number >= 0 on procedure"):
        Stats().add("t", PROC.id, 99, 100)

    def run(batchable, flavor, measured, on_no_model="refuse"):
        stats = _flip_stats()
        if measured:
            stats.add("t", PROC.id, 99, 100, cost_usd=0.1)  # 0.001 a trial, under f/b's 0.002
        return _router(batchable, stats, on_no_model=on_no_model).select("t", flavor, procedures=[PROC])
    for flavor in ("cost_effective", "cost_blind"):
        plain, batch = run(False, flavor, False), run(True, flavor, False)
        assert (plain.primary, plain.fallbacks) == (batch.primary, batch.fallbacks) == ("f/b", ())
        plain, batch = run(False, flavor, True), run(True, flavor, True)
        assert plain.primary == batch.primary == PROC.id and plain.fallbacks == batch.fallbacks == ("f/b",)
        assert _by_id(batch)[PROC.id].list_cost == _by_id(plain)[PROC.id].list_cost == pytest.approx(0.001)
    # with no route passing, best_available reads only routes with trials: f/a's 50 of 100 over f/b's 40
    stats = Stats()
    stats.add("t", "f/a", 50, 100)
    stats.add("t", "f/b", 40, 100)
    decision = _router(True, stats, on_no_model="best_available").select("t", "cost_effective", procedures=[PROC])
    assert decision.below_bar and PROC.id not in (decision.primary,) + decision.fallbacks
    assert _by_id(decision)[PROC.id].list_cost == pytest.approx(A_BATCH, rel=1e-12)


def test_a_measured_procedure_loses_to_a_cascade_at_batch_rates_on_batchable_alone():
    # its recorded mean stays, but a route it is weighed against moves (review iter-647-fallback must-fix 1)
    cascade = CASCADES["cheap"][0]

    def run(batchable, flavor):
        stats = _flip_stats()
        stats.add("t", cascade.id, 99, 100, escalated=20)
        stats.add("t", PROC.id, 99, 100, cost_usd=0.15)  # 0.0015 a trial at either rate
        router = _router(batchable, stats, cascades=(cascade,))
        return router.select("t", flavor, cascades=True, procedures=[PROC])
    plain, batch = run(False, "cost_effective"), run(True, "cost_effective")
    # poll's 0.0015 under f/b's 0.002 and the cascade's 0.00644 at standard rates, over the cascade's 0.00134
    assert (plain.primary, batch.primary) == (PROC.id, cascade.id)
    proc = _by_id(batch)[PROC.id]
    assert proc.list_cost == _by_id(plain)[PROC.id].list_cost == pytest.approx(0.0015, rel=1e-12)
    assert proc.price_kind == "standard"
    assert _by_id(batch)[cascade.id].list_cost == pytest.approx(0.00134, rel=1e-12)
    blind_plain, blind_batch = run(False, "cost_blind"), run(True, "cost_blind")
    assert blind_plain.primary == blind_batch.primary and _bytes(blind_plain) == _bytes(blind_batch)


# f/a on one leg each, so a batch rate on either leg moves the cost; 20 of the cascade's 100 trials escalated, and the
# strong leg reads the 1,000 input and the cheap leg's 200 output tokens and writes 200 (DESIGN 7 v1.536)
CASCADES = {
    # 0.006 + 0.2 * (1200 * 1.0 + 200 * 5.0) / 1e6 at standard rates; 0.0009 + 0.00044 at f/a's batch rates
    "cheap": (Cascade("f/a", "f/b", "low"), 0.00644, 0.00134),
    # 0.002 + 0.2 * (1200 * 3.0 + 200 * 15.0) / 1e6 at standard rates; 0.002 + 0.2 * (1200 * 0.5 + 200 * 2.0) / 1e6
    "strong": (Cascade("f/b", "f/a", "low"), 0.00332, 0.0022),
}


@pytest.mark.parametrize("leg", ["cheap", "strong"])
def test_a_batchable_task_s_cascade_is_at_batch_rates_on_each_leg(leg):
    cascade, standard, batch_cost = CASCADES[leg]

    def run(batchable):
        stats = _stats()
        stats.add("t", cascade.id, 99, 100, escalated=20)
        router = _router(batchable, stats, cascades=(cascade,))
        return _by_id(router.select("t", "cost_effective", cascades=True))[cascade.id]
    plain, batch = run(False), run(True)
    assert plain.list_cost == plain.routing_cost == pytest.approx(standard, rel=1e-12)
    assert batch.list_cost == batch.routing_cost == pytest.approx(batch_cost, rel=1e-12)
    assert (plain.price_kind, batch.price_kind) == (None, "batch")


def test_a_cascade_whose_cheap_leg_has_batch_rates_wins_on_batchable_alone():
    cascade = CASCADES["cheap"][0]

    def run(batchable, flavor):
        stats = _flip_stats()
        stats.add("t", cascade.id, 99, 100, escalated=20)
        return _router(batchable, stats, cascades=(cascade,)).select("t", flavor, cascades=True)
    plain, batch = run(False, "cost_effective"), run(True, "cost_effective")
    # f/b's 0.002 under the cascade's 0.00644 at standard rates, and over its 0.00134 at f/a's batch rates
    assert (plain.primary, batch.primary) == ("f/b", cascade.id)
    assert _by_id(batch)[cascade.id].list_cost == pytest.approx(0.00134, rel=1e-12)
    blind_plain, blind_batch = run(False, "cost_blind"), run(True, "cost_blind")
    assert blind_plain.primary == blind_batch.primary == cascade.id  # 99 of 100 over f/b's 98
    assert _bytes(blind_plain) == _bytes(blind_batch)


def test_a_cascade_s_and_a_procedure_s_breakdown_hold_their_parts_at_the_batch_rates():
    # f/a's mean call is 2,000 input and 100 output tokens, 1,500 of the input read from the cache (_cached_stats)
    cascade = CASCADES["cheap"][0]
    stats = _cached_stats()
    stats.add("t", cascade.id, 99, 100, escalated=20)
    decision = _router(True, stats, cascades=(cascade,)).select("t", "cost_effective", cascades=True,
                                                                procedures=[PROC])
    c, proc = _by_id(decision)[cascade.id], _by_id(decision)[PROC.id]
    # the cheap leg (2000 * 0.5 + 100 * 2.0) / 1e6 = 0.0012, every input token at batch_price_in; the strong leg f/b
    # reads 2,100 and writes 100 at its standard rates, 0.0026, on 20 of 100 trials
    assert c.list_cost == pytest.approx(0.0012 + 0.2 * 0.0026, rel=1e-12)
    assert c.cost_breakdown == pytest.approx((500 * 0.5 / 1e6 + 0.2 * 2100 / 1e6, 1500 * 0.5 / 1e6, 0.0,
                                              100 * 2.0 / 1e6 + 0.2 * 100 * 5.0 / 1e6), rel=1e-12)
    assert math.fsum(c.cost_breakdown) == pytest.approx(c.list_cost, rel=1e-12)
    assert c.cache_price_unknown == ("price_cached_in",) and c.price_kind == "batch"
    # one call of f/a at the task's 1,000 input and 200 output tokens, its 1,500 cached reads fitted to 1,000 (v1.591)
    assert proc.list_cost == pytest.approx((1000 * 0.5 + 200 * 2.0) / 1e6, rel=1e-12)
    assert proc.cost_breakdown == pytest.approx((0.0, 1000 * 0.5 / 1e6, 0.0, 200 * 2.0 / 1e6), rel=1e-12)
    assert proc.price_kind == "batch"


def test_routes_none_of_whose_models_has_batch_rates_say_standard():
    plain_cascade, unknown = Cascade("f/b", "f/c", "low"), Cascade("f/a", "f/x", "low")
    on_b = Procedure("poll-b", "v1", _poll, max_model_calls=1, max_tool_calls=0, model="f/b")
    bare = Procedure("tool", "v1", _poll, max_model_calls=0, max_tool_calls=1)

    def run(batchable):
        task = Task("t", 0.8, batchable=batchable, cascades=(plain_cascade, unknown))
        return Router(Registry([A, B, C]), {"t": task}, _stats()).select("t", "cost_effective", cascades=True,
                                                                          procedures=[on_b, bare])
    plain, batch = run(False), run(True)
    assert {c.model_id: c.price_kind for c in batch.candidates} == {
        "f/a": "batch", "f/b": "standard", "f/c": "standard", plain_cascade.id: "standard", unknown.id: "standard",
        on_b.id: "standard", bare.id: "standard"}
    for route in (plain_cascade.id, unknown.id, on_b.id, bare.id):
        assert _by_id(batch)[route].list_cost == _by_id(plain)[route].list_cost
    assert _by_id(batch)[unknown.id].reason == "cascade_unknown_model"
    assert all(c.price_kind is None for c in plain.candidates)


# a session rebuilds each cascade and procedure candidate (5.2 v1.700) at the batch rates too (v1.768); with no cache
# count on any key the session moves no price, so each is its by-hand cost of the tests above (row T71)
SESSION_ROUTES = {"cheap": CASCADES["cheap"], "strong": CASCADES["strong"], "procedure": (PROC, 0.006, 0.0009)}


@pytest.mark.parametrize("warm", [False, True])
@pytest.mark.parametrize("route", ["cheap", "strong", "procedure"])
def test_a_batchable_task_s_cascade_and_procedure_under_a_session_are_at_batch_rates(route, warm):
    item, standard, batch_cost = SESSION_ROUTES[route]

    def run(batchable):
        stats = _stats()
        if route == "procedure":
            router, routes = _router(batchable, stats), {"procedures": [PROC]}
        else:
            stats.add("t", item.id, 99, 100, escalated=20)
            router, routes = _router(batchable, stats, cascades=(item,)), {"cascades": True}
        return router.select("t", "cost_effective", session_route="f/b", session_warm=warm, **routes)
    plain, batch = run(False), run(True)
    p, b = _by_id(plain)[item.id], _by_id(batch)[item.id]
    assert p.list_cost == p.routing_cost == pytest.approx(standard, rel=1e-12)
    assert b.list_cost == b.routing_cost == pytest.approx(batch_cost, rel=1e-12)
    assert (p.price_kind, b.price_kind) == (None, "batch")
    assert batch.session_pricing == plain.session_pricing == ("warm" if warm else "conservative")
    assert (_by_id(batch)["f/a"].price_kind, _by_id(batch)["f/b"].price_kind) == ("batch", "standard")


# select_pair prices each side at its own rates (5.2 v1.670 and v1.671), at batch rates for a batchable task (v1.768):
# at the task's 1,000 input and 200 output tokens 0.006 + 0.002 either way round at standard rates and 0.0009 + 0.002
# at f/a's batch rates; at the pair key's mean side tokens, the root 3,000 in and 500 out, the leaf 1,000 in and 200
# out, f/a+f/b is (3000 * 3.0 + 500 * 15.0 + 1000 * 1.0 + 200 * 5.0) / 1e6 = 0.0185, and 0.0045 with f/a's batch
# rates, and f/b+f/a is (3000 * 1.0 + 500 * 5.0 + 1000 * 3.0 + 200 * 15.0) / 1e6 = 0.0115, and 0.0064
PAIRS = {
    ("f/a", "f/b", False): (0.008, 0.0029),
    ("f/b", "f/a", False): (0.008, 0.0029),
    ("f/a", "f/b", True): (0.0185, 0.0045),
    ("f/b", "f/a", True): (0.0115, 0.0064),
}


@pytest.mark.parametrize("root, leaf, sides", list(PAIRS))
def test_a_batchable_task_s_pairs_are_at_batch_rates_on_each_side(root, leaf, sides):
    pair_id = f"{root}+{leaf}"
    standard, batch_cost = PAIRS[root, leaf, sides]

    def run(batchable):
        stats = _stats()
        side_tokens = dict(root_input_tokens=300_000, root_output_tokens=50_000, leaf_input_tokens=100_000,
                           leaf_output_tokens=20_000, side_trials=100) if sides else {}
        stats.add("t", pair_id, 99, 100, **side_tokens)
        return _router(batchable, stats).select_pair("t", [root], [leaf], "cost_effective")
    plain, batch = run(False), run(True)
    (p,), (b,) = plain.candidates, batch.candidates
    assert plain.primary == batch.primary == pair_id
    assert p.list_cost == p.routing_cost == pytest.approx(standard, rel=1e-12)
    assert b.list_cost == b.routing_cost == pytest.approx(batch_cost, rel=1e-12)
    assert (p.price_kind, b.price_kind) == (None, "batch")


def test_a_pair_whose_root_has_batch_rates_wins_on_batchable_alone():
    def run(batchable, flavor):
        stats = _flip_stats()
        stats.add("t", "f/a+f/b", 99, 100)
        stats.add("t", "f/b+f/b", 98, 100)
        return _router(batchable, stats).select_pair("t", ["f/a", "f/b"], ["f/b"], flavor)
    plain, batch = run(False, "cost_effective"), run(True, "cost_effective")
    # f/b+f/b's 0.004 under f/a+f/b's 0.008 at standard rates, and over its 0.0029 at f/a's batch rates
    assert (plain.primary, batch.primary) == ("f/b+f/b", "f/a+f/b")
    pairs = _by_id(batch)
    assert pairs["f/a+f/b"].list_cost == pytest.approx(A_BATCH + B_STANDARD, rel=1e-12)
    assert pairs["f/b+f/b"].list_cost == pytest.approx(2 * B_STANDARD, rel=1e-12)
    assert (pairs["f/a+f/b"].price_kind, pairs["f/b+f/b"].price_kind) == ("batch", "standard")
    assert all(c.price_kind is None for c in plain.candidates)
    blind_plain, blind_batch = run(False, "cost_blind"), run(True, "cost_blind")
    assert blind_plain.primary == blind_batch.primary == "f/a+f/b"  # 99 of 100 over 98
    assert _bytes(blind_plain) == _bytes(blind_batch)
    assert all("price_kind" not in c for c in blind_batch.to_dict()["candidates"])
    assert all("price_kind" not in c for c in plain.to_dict()["candidates"])


@pytest.mark.parametrize("work_calls", [1, 2, 3])
def test_the_delegation_decision_stays_at_standard_rates(work_calls):
    # one work call is priced by the per-call delegate router, two or more by the work-calls one (13.3), each of
    # whose _at_batch_rates is False (row T70), as a rule from 5.2 v1.769: the parent waits on each call
    kwargs = dict(context_tokens=20_000, brief_tokens=2_000, result_tokens=300, work_calls=work_calls)
    plain = decide_delegation(_router(False), "t", "f/a", **kwargs)
    batch = decide_delegation(_router(True), "t", "f/a", **kwargs)
    assert plain == batch
    assert batch.route is not None and [c.price_kind for c in batch.route.candidates] == [None, None]


@pytest.mark.parametrize("sides", [False, True])
@pytest.mark.parametrize("work_calls", [1, 2])
def test_the_delegation_decision_s_pairs_stay_at_standard_rates(work_calls, sides):
    # the delegate routers' select_pair reads their _at_batch_rates, False (5.2 v1.768, a rule from v1.769);
    # with side tokens one work call reaches Router._pair_cost through _PerCallRouter's override, whose _side_cost
    # takes no batch keyword (review iter-647-fallback should-fix 1)
    kwargs = dict(context_tokens=20_000, brief_tokens=2_000, result_tokens=300, work_calls=work_calls,
                  delegate_roots=["f/a"], delegate_leaves=["f/b"])

    def run(batchable):
        stats = _stats()
        side_tokens = dict(root_input_tokens=300_000, root_output_tokens=50_000, leaf_input_tokens=100_000,
                           leaf_output_tokens=20_000, side_trials=100) if sides else {}
        stats.add("t", "f/a+f/b", 99, 100, **side_tokens)
        return decide_delegation(_router(batchable, stats), "t", "f/a", **kwargs)
    plain, batch = run(False), run(True)
    assert plain == batch
    assert batch.route is not None and [c.price_kind for c in batch.route.candidates] == [None]


def test_select_json_names_price_kind(tmp_path, capsys):
    (tmp_path / "models.json").write_text(json.dumps({"models": [dataclasses.asdict(A), dataclasses.asdict(B)]}),
                                          encoding="utf-8")
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [{"name": "t", "bar": 0.8, "batchable": True}]}),
                                         encoding="utf-8")
    _stats().save(tmp_path / "stats.json")
    code = main(["select", "t", "--registry", str(tmp_path / "models.json"), "--tasks", str(tmp_path / "tasks.json"),
                 "--stats", str(tmp_path / "stats.json"), "--json"])
    data = json.loads(capsys.readouterr().out)
    assert code == 0 and data["primary"] == "f/a"
    assert [c["price_kind"] for c in data["candidates"]] == ["batch", "standard"]


# --- the spec ---------------------------------------------------------------------------------------------------------

def test_design_states_v1_767():
    text = DESIGN.read_text(encoding="utf-8")
    four_two = text[text.index("### 4.2 Task"):text.index("### 4.3 ")]
    five_one = text[text.index("### 5.1 Types"):text.index("### 5.2 ")]
    five_two = text[text.index("### 5.2 "):text.index("### 5.3 Choosing")]
    assert four_two.count("- v1.767 batchable work (row BATCH1b, the second part of BATCH1): `Task` gains a last "
                          "field, after `cache_miss_calls`") == 1
    assert five_one.count("- v1.767 price kind (row BATCH1b): `Candidate` gains a last field, after "
                          "`p95_latency_ms`, `price_kind: str | None = None`") == 1
    assert five_two.count("- v1.767 batch rates in `select` (row BATCH1b, the second part of BATCH1)") == 1
    v1_767 = five_two[:five_two.index("- v1.768 batch rates ")]  # the bullet v1.768 (row BATCH1d) adds after it
    for phrase in ("  - Unchanged: under `cost_blind`, or on a task that is not batchable,",
                   "  - Stated limits, each at standard rates in this version:",
                   "(row BATCH1d)", "(row BATCH1e)", "`select` is the first caller that passes `batch=True`"):
        assert v1_767.count(phrase) == 1, phrase
    # the v1.767 block's last line until v1.768 (row BATCH1d) adds its bullet after it
    assert five_two.count("can be cheaper on a route that loses at standard rates, and only the caller knows whether "
                          "its work can wait.\n- v1.768 batch rates on a cascade, a procedure and a pair ") == 1


def test_the_changelog_holds_v1_767_before_v1_768_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_767_before_v1_768_and_the_status_line_its_clause_fourth until row T131 (at
    # v1.1134, review iter-944 nit 1)
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    # from v1.768 (row BATCH1d) the line was one further from the end, and its Status clause was second; from v1.769
    # (row BATCH1e) two further, and its clause third; from v1.770 (row BATCH1c) three further, and its clause fourth;
    # from v1.771 (row BATCH1g) four further, and its clause fifth, the last; from v1.772 (row P2c2) five further,
    # and its clause has left the Status line, which v1.768's ended
    assert changelog[-436].startswith("- v1.767 (2026-12-01): spec, code and tests (4.2, 5.1, 5.2, row BATCH1b). ")
    assert changelog[-436].endswith("Without `batchable`, or under `cost_blind`, every decision keeps its bytes.")
    assert changelog[-436].isascii() and len(changelog[-436].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.767 ") for line in changelog) == 1
    status = DESIGN.read_text(encoding="utf-8").splitlines()[2]
    assert "; v1.767, " not in status and "(row BATCH1b)" not in status
    # from v1.773 (row P2c3) v1.768's clause has left the line too, which v1.769's ended
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and "(row BATCH1d)" not in status


def test_design_states_v1_768():
    text = DESIGN.read_text(encoding="utf-8")
    five_one = text[text.index("### 5.1 Types"):text.index("### 5.2 ")]
    five_two = text[text.index("### 5.2 "):text.index("### 5.3 Choosing")]
    assert five_one.count("- v1.768 price kind of a cascade, a procedure and a pair (row BATCH1d, the third part of "
                          "BATCH1): amends v1.767's `price_kind`.") == 1
    assert five_two.count("- v1.768 batch rates on a cascade, a procedure and a pair (row BATCH1d, the third part of "
                          "BATCH1): on v1.767's terms") == 1
    for phrase in ("This amends v1.767's Stated limits: a cascade, a procedure and `select_pair`'s pairs leave them.",
                   "a measured procedure's choice still turns on `batchable` through the routes it is weighed "
                   "against, which may be priced at batch rates.",
                   "  - Unchanged: a procedure whose key holds a recorded cost is priced at the mean its trials ",
                   "The delegate routers (13.3) price their pairs at standard rates whatever `batchable`",
                   "  - Why: a cascade's legs, a procedure's call and a pair's sides are calls of registry models"):
        assert five_two.count(phrase) == 1, phrase
    # the v1.768 block's last line until v1.769 (row BATCH1e) adds its bullet after it
    assert five_two.count("single model that it beats at the rates the work would pay.\n- v1.769 standard rates on "
                          "the other paths ") == 1


def test_the_changelog_holds_v1_768_before_v1_769_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_768_before_v1_769_and_the_status_line_its_clause_third until row T131 (at
    # v1.1134, review iter-944 nit 1)
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    # from v1.769 (row BATCH1e) the line was one further from the end, and its Status clause was second; from v1.770
    # (row BATCH1c) two further, and its clause was third
    assert changelog[-435].startswith("- v1.768 (2026-12-02): spec, code and tests (5.1, 5.2, row BATCH1d). ")
    assert changelog[-435].endswith("Without `batchable`, or under `cost_blind`, every decision keeps its bytes.")
    assert changelog[-435].isascii() and len(changelog[-435].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.768 ") for line in changelog) == 1
    status = DESIGN.read_text(encoding="utf-8").splitlines()[2]
    # from v1.773 (row P2c3) the line held v1.773 to v1.769, so v1.768's clause is in CHANGELOG.md alone
    assert "; v1.768, " not in status and "(row BATCH1d)" not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")


# --- 5.2 v1.769 (row BATCH1e): the paths that keep standard rates as a rule -----------------------------------------

def _workflow_router(batchable):
    # step s1's task is batchable or not; f/a is the cheaper model of s1 at batch rates, f/b at standard ones
    tasks = {"s1": Task("s1", 0.8, batchable=batchable), "s2": Task("s2", 0.8)}
    stats = Stats()
    # 40 whole runs of each combination, all passing; the f/a combination recorded 0.4 in all (0.01 a run), the f/b
    # one 0.2 (0.005 a run)
    stats.add_workflow_runs("w", (("s1", "f/a"), ("s2", "f/b")), 40, 40, 0.4)
    stats.add_workflow_runs("w", (("s1", "f/b"), ("s2", "f/b")), 40, 40, 0.2)
    return Router(Registry([A, B]), tasks, stats)


def test_select_workflow_weighs_recorded_run_costs_whatever_a_step_s_batchable():
    workflow = Workflow("w", ["s1", "s2"], 0.5)
    plain = _workflow_router(False).select_workflow(workflow, "cost_effective")
    batch = _workflow_router(True).select_workflow(workflow, "cost_effective")
    assert plain == batch
    assert batch.chosen.routes == (("s1", "f/b"), ("s2", "f/b"))
    # at batch rates s1 on f/a (0.0009) is cheaper than on f/b (0.002), but no step is priced again
    assert A.cost(1000, 200, batch=True) < B.cost(1000, 200)
    assert sorted(c.mean_cost_usd for c in batch.candidates) == [0.005, 0.01]


def _provider():
    return FakeProvider({"f/a": lambda messages: Completion("ok", 1000, 200),
                         "f/b": lambda messages: Completion("ok", 1000, 200)})


def test_the_executor_records_a_batchable_call_at_standard_rates():
    # from 7 v1.785 (row BATCH1f) the executor routes the batchable task at standard rates, so f/b (tests/
    # test_live_rates.py); with f/b excluded it routes f/a and makes the call at once: its attempt, record cost and
    # record routing cost are f/a's standard 0.006, not 0.0009
    monitor = Monitor()
    executor = Executor(_router(True), _provider(), monitor=monitor, now=lambda: "2026-01-02T03:04:05Z",
                        id_factory=lambda: "c1")
    result = executor.call("t", [{"role": "user", "content": "x"}], exclude_models=("f/b",))
    assert result.decision.primary == "f/a" and result.model == "f/a"
    assert [a.cost_usd for a in result.attempts] == [A_STANDARD]
    assert [(r["cost_usd"], r["routing_cost_usd"]) for r in monitor.records] == [(A_STANDARD, A_STANDARD)]


def test_the_ledger_holds_a_batchable_call_s_estimate_at_standard_rates():
    # the estimate is f/a's standard cost of the prompt's estimated tokens and the task's 200 output tokens, over the
    # 0.002 limit, where the same tokens at f/a's batch rates are under it
    messages = [{"role": "user", "content": "x"}]
    size_in = estimate_prompt_tokens(messages)
    executor = Executor(_router(True), _provider(), ledger=BudgetLedger([Budget("b", 0.002, "refuse")]))
    with pytest.raises(BudgetExceeded) as caught:  # f/b excluded, as above (7 v1.785)
        executor.call("t", messages, exclude_models=("f/b",))
    assert caught.value.estimate_usd == A.cost(size_in, 200) == (size_in * 3.0 + 200 * 15.0) / 1_000_000
    assert A.cost(size_in, 200, batch=True) < 0.002 < caught.value.estimate_usd


def test_the_ledger_settles_a_batchable_call_at_standard_rates():
    # review iter-648 must-fix 2: the call goes through, and the ledger settles f/a's standard 0.006, not 0.0009
    ledger = BudgetLedger([Budget("b", 1.0, "refuse")])
    result = Executor(_router(True), _provider(), ledger=ledger).call("t", [{"role": "user", "content": "x"}],
                                                                      exclude_models=("f/b",))  # 7 v1.785
    assert result.model == "f/a"
    assert ledger.spent_usd("b") == A_STANDARD and ledger.held_usd("b") == 0.0


def _pair_router():
    stats = _stats()
    stats.add("t", "f/a+f/b", 99, 100)  # no side tokens, so the hold is at the task's sizes
    return _router(True, stats)


def _pair_harness(root, leaf, messages):
    return {"text": "answer", "root_input_tokens": 1000, "root_output_tokens": 200, "leaf_input_tokens": 1000,
            "leaf_output_tokens": 200}


def test_a_batchable_pair_s_hold_is_at_standard_rates():
    # review iter-648 must-fix 2: the hold is f/a's 0.006 plus f/b's 0.002 at the task's 1,000 and 200 tokens, over a
    # 0.005 limit, where at f/a's batch rates it would be 0.0009 + 0.002 = 0.0029, under it
    executor = Executor(_pair_router(), FakeProvider({}), ledger=BudgetLedger([Budget("b", 0.005, "refuse")]))
    with pytest.raises(BudgetExceeded) as caught:
        executor.call_pair("t", ["f/a"], ["f/b"], [{"role": "user", "content": "x"}], _pair_harness)
    assert caught.value.estimate_usd == A_STANDARD + B_STANDARD
    assert A_BATCH + B_STANDARD < 0.005 < caught.value.estimate_usd


def test_a_batchable_pair_settles_its_side_cost_at_standard_rates():
    ledger = BudgetLedger([Budget("b", 1.0, "refuse")])
    result = Executor(_pair_router(), FakeProvider({}), ledger=ledger).call_pair(
        "t", ["f/a"], ["f/b"], [{"role": "user", "content": "x"}], _pair_harness)
    assert result.model == "f/a+f/b"
    assert ledger.spent_usd("b") == A_STANDARD + B_STANDARD and ledger.held_usd("b") == 0.0


def test_billing_bound_is_at_standard_rates():
    capped = Variant("capped", provider_options={"max_tokens": 1000})
    with_batch = Model("f/a@capped", "fa", 3.0, 15.0, 100_000, variant=capped, batch_price_in=0.5,
                       batch_price_out=2.0)
    without = dataclasses.replace(with_batch, batch_price_in=None, batch_price_out=None)
    # 99,000 input tokens uncached at 3.0 and 1,000 output at 15.0
    assert billing_bound(with_batch) == billing_bound(without) == (99_000 * 3.0 + 1000 * 15.0) / 1_000_000


def test_the_monitor_reprices_a_record_at_standard_rates():
    rec = {"ts": "2026-11-29T10:00:00Z", "call_id": "c1", "task": "t", "flavor": "cost_effective", "model": "f/a",
           "family": "fa", "attempt": 0, "final": True, "outcome": "ok", "error": None, "latency_ms": 5.0,
           "input_tokens": 1000, "output_tokens": 200, "cost_usd": A_STANDARD, "routing_cost_usd": A_STANDARD,
           "below_bar": False, "basis": "measured", "tags": {}}
    rows = report([rec], registry=Registry([A, B]))
    assert [row["cost_at_current_prices_usd"] for row in rows] == [A_STANDARD]


def test_the_evaluator_prices_a_token_row_at_standard_rates():
    row = {"task": "t", "item": "i1", "model": "f/a", "correct": True, "input_tokens": 1000, "output_tokens": 200}
    assert _row_to_outcome(row, Registry([A, B])).cost_usd == A_STANDARD


def test_the_evaluator_routes_a_cell_over_a_task_that_is_not_batchable():
    # review iter-648 should-fix 2: the cell's own task, built by _routed_router, is never batchable
    split = {"succ": {"f/a": 9, "f/b": 8}, "n_cal": 10, "mean_cost": {"f/a": 0.006, "f/b": 0.002},
             "cal_escalated": {}}
    router, cascades = _routed_router(split, ["f/a", "f/b"], "t", "t", 0.5, 5, 0.95)
    assert cascades == () and router.tasks["t"].batchable is False


def test_design_states_v1_769():
    text = DESIGN.read_text(encoding="utf-8")
    five_two = text[text.index("### 5.2 "):text.index("### 5.3 Choosing")]
    assert five_two.count("- v1.769 standard rates on the other paths (row BATCH1e, the fourth part of BATCH1): amends "
                          "v1.767's and v1.768's Stated limits") == 1
    for phrase in ("each keeps standard rates, or a cost recorded before it, as this version's contract, for the "
                   "reason given here, and no code path changes.",
                   "`select_workflow` (4.8 v1.711) weighs a combination at the mean cost per run its whole runs "
                   "recorded",
                   "The delegation decision (13.2) models one live parent turn that waits on each call of either "
                   "path, an assumption of its model",
                   "and the parent reads the result in its next call and in the `carry_turns` calls after it (13.1)",
                   "A caller that sends delegated work to a batch endpoint and resumes the parent when the batch "
                   "returns is outside that model",
                   "so it reads that cost as given, at whatever rates those runs paid,",
                   "under `cost_effective`, its record's `routing_cost_usd` (0.0 under `cost_blind`, 8.1)",
                   "since a record names no endpoint.",
                   "The evaluator (12.3) takes a row's `cost_usd` as given and prices a token-form row at standard "
                   "rates, which assumes the dataset's calls paid them",
                   "The executor (7) sends each attempt to the provider at once, never to a batch endpoint "
                   "(4.2 v1.767)",
                   "a strict budget's `billing_bound` (4.6 v1.597), and a pair's hold and settled side cost "
                   "(7 v1.681).",
                   "budgeted at standard ones (row BATCH1f).",
                   "The monitor's `cost_at_current_prices_usd` (8.3 v1.729) reprices a record's tokens at standard "
                   "rates",
                   "  - Unchanged: every package module but two docstrings of model_routing/delegation.py",
                   "  - Why: a batch rate is the price of work a caller submits to a batch endpoint and collects "
                   "later"):
        assert five_two.count(phrase) == 1, phrase
    # from v1.785 (row BATCH1f) v1.785's bullet follows this one and ends the section
    assert five_two.count("so none of these paths has a call it can price at batch rates.\n- v1.785 a live call "
                          "(row BATCH1f") == 1
    assert all(line.isascii() for line in five_two.splitlines() if "v1.769" in line)


def test_the_changelog_holds_v1_769_before_v1_770_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_769_before_v1_770_and_the_status_line_its_clause_second until row T131 (at
    # v1.1134, review iter-944 nit 1)
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-434].startswith("- v1.769 (2026-12-02): spec, code and tests (5.2, row BATCH1e). ")
    assert changelog[-434].endswith("the code change is two docstrings. Every decision, record, transcript and evidence "
                                  "file keeps its bytes.")
    assert changelog[-434].count("a live parent assumed to wait on each call") == 1
    assert changelog[-434].isascii() and len(changelog[-434].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.769 ") for line in changelog) == 1
    status = DESIGN.read_text(encoding="utf-8").splitlines()[2]
    # from v1.770 (row BATCH1c) the line was one further from the end, and its Status clause was second
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    # from v1.774 (row PRICE2a) its clause has left the line for CHANGELOG.md alone, so v1.770's ended it
    assert "; v1.769, " not in status and "(row BATCH1e)" not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and "; v1.764, " not in status
