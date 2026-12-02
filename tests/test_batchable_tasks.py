"""DESIGN 4.2, 5.1 and 5.2 v1.767 (row BATCH1b, the second part of BATCH1): `batchable` and `select` at batch rates.

`Task.batchable` (default False) says the task's work need not be answered at once. Under `cost_effective`, `select`
prices a batchable task's registry models with `Model.cost(..., batch=True)` (4.1 v1.765), so a model with batch
rates is ranked at them and one without keeps its standard rates, and each candidate names `price_kind`. Under
`cost_blind`, or on a task that is not batchable, every decision keeps its v1.766 bytes. Cascades, procedures, pairs,
workflows, the delegation decision and the executor stay at standard rates in this version (rows BATCH1d, BATCH1e).
"""

import dataclasses
import json
import math
from pathlib import Path

import pytest

from model_routing import Cascade, Model, Procedure, ProcedureResult, Registry, Router, Stats, Task, load_tasks
from model_routing.cli import main
from model_routing.delegation import decide_delegation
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


# --- 5.2 v1.767: the paths kept at standard rates ---------------------------------------------------------------------

def _poll(call, item):
    return ProcedureResult(output="ok")


PROC = Procedure("poll", "v1", _poll, max_model_calls=1, max_tool_calls=0, model="f/a")


def test_a_procedure_candidate_stays_at_standard_rates_and_says_so():
    def run(batchable):
        stats = _stats()
        stats.add("t", PROC.id, 99, 100, cost_usd=0.5)
        return _by_id(_router(batchable, stats).select("t", "cost_effective", procedures=[PROC]))[PROC.id]
    plain, batch = run(False), run(True)
    assert batch.list_cost == plain.list_cost == pytest.approx(0.005, rel=1e-12)
    assert (plain.price_kind, batch.price_kind) == (None, "standard")


def test_an_unmeasured_procedure_is_one_call_of_its_model_at_standard_rates():
    # no trials and so no mean cost on its key, so its cost is one call of f/a at the task's 1,000 input and 200
    # output tokens (5.2 v1.577): 0.006 at standard rates, where f/a's batch rates would give 0.0009 (row T70)
    def run(batchable):
        return _by_id(_router(batchable).select("t", "cost_effective", procedures=[PROC]))[PROC.id]
    plain, batch = run(False), run(True)
    assert batch.trials == 0
    assert batch.list_cost == batch.routing_cost == plain.list_cost == pytest.approx(0.006, rel=1e-12)
    assert (plain.price_kind, batch.price_kind) == (None, "standard")


# f/a on one leg each, so a batch rate passed to either leg moves the cost; 20 of the cascade's 100 trials escalated,
# and the strong leg reads the 1,000 input and the cheap leg's 200 output tokens and writes 200 (DESIGN 7 v1.536)
CASCADES = {
    # 0.006 + 0.2 * (1200 * 1.0 + 200 * 5.0) / 1e6; f/a's batch rates would give 0.0009 + 0.00044 = 0.00134
    "cheap": (Cascade("f/a", "f/b", "low"), 0.00644),
    # 0.002 + 0.2 * (1200 * 3.0 + 200 * 15.0) / 1e6; f/a's batch rates would give 0.002 + 0.0002 = 0.0022
    "strong": (Cascade("f/b", "f/a", "low"), 0.00332),
}


@pytest.mark.parametrize("leg", ["cheap", "strong"])
def test_a_batchable_task_s_cascade_stays_at_standard_rates_on_each_leg(leg):
    cascade, expected = CASCADES[leg]

    def run(batchable):
        stats = _stats()
        stats.add("t", cascade.id, 99, 100, escalated=20)
        router = _router(batchable, stats, cascades=(cascade,))
        return _by_id(router.select("t", "cost_effective", cascades=True))[cascade.id]
    plain, batch = run(False), run(True)
    assert batch.list_cost == batch.routing_cost == plain.list_cost == pytest.approx(expected, rel=1e-12)
    assert (plain.price_kind, batch.price_kind) == (None, "standard")


# a session rebuilds each cascade and procedure candidate (5.2 v1.700) and names it standard a second time (v1.767);
# with no cache count on any key the session moves no price, so each is its by-hand cost of the tests above (row T71)
SESSION_ROUTES = {"cheap": CASCADES["cheap"], "strong": CASCADES["strong"], "procedure": (PROC, 0.006)}


@pytest.mark.parametrize("warm", [False, True])
@pytest.mark.parametrize("route", ["cheap", "strong", "procedure"])
def test_a_batchable_task_s_cascade_and_procedure_under_a_session_stay_at_standard_rates(route, warm):
    item, expected = SESSION_ROUTES[route]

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
    assert b.list_cost == b.routing_cost == p.list_cost == pytest.approx(expected, rel=1e-12)
    assert (p.price_kind, b.price_kind) == (None, "standard")
    assert batch.session_pricing == plain.session_pricing == ("warm" if warm else "conservative")
    assert (_by_id(batch)["f/a"].price_kind, _by_id(batch)["f/b"].price_kind) == ("batch", "standard")


# select_pair prices each side at its standard rates (5.2 v1.670 and v1.671, its Stated limits v1.767, row BATCH1d):
# at the task's 1,000 input and 200 output tokens 0.006 + 0.002 either way round, where f/a's batch rates would give
# 0.0029; at the pair key's mean side tokens, the root 3,000 in and 500 out, the leaf 1,000 in and 200 out,
# f/a+f/b is (3000 * 3.0 + 500 * 15.0 + 1000 * 1.0 + 200 * 5.0) / 1e6 = 0.0185 (0.0045 with f/a's batch rates) and
# f/b+f/a is (3000 * 1.0 + 500 * 5.0 + 1000 * 3.0 + 200 * 15.0) / 1e6 = 0.0115 (0.0064)
PAIRS = {
    ("f/a", "f/b", False): 0.008,
    ("f/b", "f/a", False): 0.008,
    ("f/a", "f/b", True): 0.0185,
    ("f/b", "f/a", True): 0.0115,
}


@pytest.mark.parametrize("root, leaf, sides", list(PAIRS))
def test_a_batchable_task_s_pairs_stay_at_standard_rates(root, leaf, sides):
    pair_id = f"{root}+{leaf}"

    def run(batchable):
        stats = _stats()
        side_tokens = dict(root_input_tokens=300_000, root_output_tokens=50_000, leaf_input_tokens=100_000,
                           leaf_output_tokens=20_000, side_trials=100) if sides else {}
        stats.add("t", pair_id, 99, 100, **side_tokens)
        return _router(batchable, stats).select_pair("t", [root], [leaf], "cost_effective")
    plain, batch = run(False), run(True)
    assert plain == batch and _bytes(plain) == _bytes(batch)
    (c,) = batch.candidates
    assert batch.primary == c.model_id == pair_id
    assert c.list_cost == c.routing_cost == pytest.approx(PAIRS[root, leaf, sides], rel=1e-12)
    assert c.price_kind is None


@pytest.mark.parametrize("work_calls", [1, 2, 3])
def test_the_delegation_decision_stays_at_standard_rates(work_calls):
    # one work call is priced by the per-call delegate router, two or more by the work-calls one (13.3), each of
    # whose _at_batch_rates is False in this version (row T70)
    kwargs = dict(context_tokens=20_000, brief_tokens=2_000, result_tokens=300, work_calls=work_calls)
    plain = decide_delegation(_router(False), "t", "f/a", **kwargs)
    batch = decide_delegation(_router(True), "t", "f/a", **kwargs)
    assert plain == batch
    assert batch.route is not None and [c.price_kind for c in batch.route.candidates] == [None, None]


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
    for phrase in ("  - Unchanged: under `cost_blind`, or on a task that is not batchable,",
                   "  - Stated limits, each at standard rates in this version:",
                   "(row BATCH1d)", "(row BATCH1e)", "`select` is the first caller that passes `batch=True`"):
        assert five_two.count(phrase) == 1, phrase
    assert five_two.rstrip().endswith("only the caller knows whether its work can wait.")


def test_the_changelog_ends_with_v1_767_and_the_status_line_leads_with_it():
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-1].startswith("- v1.767 (2026-12-01): spec, code and tests (4.2, 5.1, 5.2, row BATCH1b). ")
    assert changelog[-1].endswith("Without `batchable`, or under `cost_blind`, every decision keeps its bytes.")
    assert changelog[-1].isascii() and len(changelog[-1].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.767 ") for line in changelog) == 1
    status = DESIGN.read_text(encoding="utf-8").splitlines()[2]
    assert status.startswith("Status: v1.767, 2026-12-01 (v1.767, spec, code and tests: a task gains `batchable`, ")
    assert status.count("stay at standard rates in this version (row BATCH1b); v1.766, ") == 1
