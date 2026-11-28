"""DESIGN 4.8 v1.711 (row CHAIN1c): `Router.select_workflow` picks among admitted combinations.

A workflow's combinations of step routes are weighed on their own whole runs (v1.710): among the
admitted ones the pick is the lowest mean cost per run under `cost_effective` and the highest
whole-run bound under `cost_blind`. The product of each step's own bound is reported beside each
candidate only as an independence diagnostic and never decides anything. Committed ahead of the code
(v1.711 red commit): the API is read through ``model_routing`` and the router at call time, so each
API test fails on v1.710 instead of the module failing to import.
"""

import dataclasses
import json
import math
from pathlib import Path

import pytest

import model_routing
import model_routing.stats as stats_module
from decision_hash import PLATFORM_Z, FixedZ, decision_sha256
from model_routing import (Model, NoModelClearsBar, Registry, Router, Stats, Task, Workflow,
                           calibrate_from_results, wilson_lower_bound, workflow_candidates)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"

PRICES = {"f/small": (0.2, 0.6), "f/mid": (1.0, 3.0), "f/large": (5.0, 15.0)}
STEPS = ("extract", "check", "draft")
WF = Workflow("intake", list(STEPS), 0.5)
WORKFLOWS = {"intake": WF}
# successes of 40 trials on each step's own task key
STEP_WINS = {("extract", "f/small"): 39, ("extract", "f/mid"): 40, ("extract", "f/large"): 40,
             ("check", "f/small"): 30, ("check", "f/mid"): 39, ("check", "f/large"): 40,
             ("draft", "f/small"): 20, ("draft", "f/mid"): 33, ("draft", "f/large"): 40}
RISKY = (("extract", "f/small"), ("check", "f/mid"), ("draft", "f/large"))   # cheapest, runs fail
PICK = (("extract", "f/small"), ("check", "f/large"), ("draft", "f/large"))  # cheapest admitted
BEST = (("extract", "f/large"), ("check", "f/large"), ("draft", "f/large"))  # highest bound


def registry():
    return Registry([Model(m, m.split("/")[1], *PRICES[m], 100_000) for m in PRICES])


def tasks(**confidence):
    return {name: Task(name, bar=0.8, min_samples=30, confidence=confidence.get(name, 0.95))
            for name in STEPS}


def trial_rows():
    return [{"task": task, "model": model, "correct": i < wins}
            for (task, model), wins in STEP_WINS.items() for i in range(40)]


def run_rows(routes, successes, costs):
    return [{"workflow": "intake", "routes": [{"step": s, "route": r} for s, r in routes],
             "correct": i < successes, "cost_usd": cost} for i, cost in enumerate(costs)]


def chain_rows():
    """RISKY 15 of 40 at 0.0625 a run; PICK 30 of 40 at a mean of 0.25; BEST 39 of 40 at 0.75."""
    return (run_rows(RISKY, 15, [0.0625] * 40) + run_rows(PICK, 30, [0.125, 0.375] * 20)
            + run_rows(BEST, 39, [0.75] * 40))


def router(rows=None, task_map=None):
    rows = trial_rows() + chain_rows() if rows is None else rows
    stats = calibrate_from_results(rows, workflows=WORKFLOWS)
    return Router(registry(), task_map or tasks(), stats)


def select_workflow(r, *args, **kwargs):
    return r.select_workflow(*args, **kwargs)


def index(decision, routes):
    [at] = [k for k, c in enumerate(decision.candidates) if c.routes == routes]
    return at


# ---- the done-criteria tests ----------------------------------------------------------------

def test_whole_run_evidence_above_the_bar_is_picked_at_its_measured_cost():
    r = router()
    decision = select_workflow(r, WF, "cost_effective")
    assert decision.workflow == "intake" and decision.flavor == "cost_effective"
    assert decision.chosen.routes == PICK
    assert decision.chosen.mean_cost_usd == 0.25 and decision.chosen.admitted is True
    assert decision.chosen.quality_lb == wilson_lower_bound(30, 40, 0.95) >= WF.bar
    blind = select_workflow(r, WF, "cost_blind")
    assert blind.chosen.routes == BEST and blind.chosen.mean_cost_usd == 0.75
    assert blind.chosen.quality_lb == wilson_lower_bound(39, 40, 0.95)


def test_a_cheaper_combination_whose_step_product_passes_and_runs_fail_is_never_picked():
    r = router()
    for flavor in ("cost_effective", "cost_blind"):
        decision = select_workflow(r, WF, flavor)
        risky = decision.candidates[index(decision, RISKY)]
        assert risky.mean_cost_usd == 0.0625 < decision.chosen.mean_cost_usd
        assert (risky.admitted, risky.reason) == (False, "below_bar")
        assert decision.step_bound_products[index(decision, RISKY)] > WF.bar  # passes, and is no evidence
        assert decision.chosen.routes != RISKY
    alone = router(trial_rows() + run_rows(RISKY, 15, [0.0625] * 40))
    with pytest.raises(NoModelClearsBar):
        select_workflow(alone, WF, "cost_effective")


def combinations(n, admitted_at=0):
    stats = Stats()
    for i in range(n):
        routes = (("extract", f"f/m{i:03d}"), ("check", "f/small"), ("draft", "f/small"))
        stats.add_workflow_runs("intake", routes, 40 if i == admitted_at else 0, 40, 4.0)
    return Router(registry(), tasks(), stats)


def test_the_cap_error_fires_one_past_the_cap():
    assert len(select_workflow(combinations(3), WF, max_combinations=3).candidates) == 3
    with pytest.raises(ValueError, match=r"workflow 'intake' has 4 combinations in stats, over max_combinations=3"):
        select_workflow(combinations(4), WF, max_combinations=3)
    assert len(select_workflow(combinations(100), WF).candidates) == 100
    with pytest.raises(ValueError, match=r"'intake' has 101 combinations in stats, over max_combinations=100"):
        select_workflow(combinations(101), WF)


def test_the_cap_counts_every_combination_whatever_its_reason():
    """Review iter-574 should-fix 3: a `steps_changed` and an `insufficient_samples` combination count."""
    r = combinations(2)  # one admitted, one below the bar
    r.stats.add_workflow_runs("intake", (("pull", "f/small"), ("check", "f/small"), ("draft", "f/small")),
                              40, 40, 4.0)  # steps_changed
    assert len(select_workflow(r, WF, max_combinations=3).candidates) == 3
    r.stats.add_workflow_runs("intake", (("extract", "f/new"), ("check", "f/small"), ("draft", "f/small")),
                              1, 1, 0.1)  # insufficient_samples
    assert sorted(c.reason or "admitted" for c in workflow_candidates(WF, r.stats)) == [
        "admitted", "below_bar", "insufficient_samples", "steps_changed"]
    with pytest.raises(ValueError, match=r"has 4 combinations in stats, over max_combinations=3"):
        select_workflow(r, WF, max_combinations=3)


def decisions(r):
    return [r.select(name, flavor).to_dict() for name in STEPS for flavor in ("cost_effective", "cost_blind")]


def decisions_json(r):
    return json.dumps(decisions(r))


# v1.710's six decisions at 9ce4edd through tests/decision_hash.py (DESIGN 4.3 v1.712, row CI33), the
# same there under both platform values of `z`; their exact JSON hashed 433ec558... under the first
# and 00780e91... under the second, the CI runners', so the v1.711 pin of the exact bytes failed there
SELECT_SHA256 = "efb2696f5c50cc45fa7418cd7dca239ad2850487478eb78dc2fff2739a17357c"


def test_with_no_workflow_every_select_decision_keeps_its_bytes():
    plain = router(trial_rows())
    assert decision_sha256(decisions(plain)) == SELECT_SHA256
    assert decisions_json(router()) == decisions_json(plain)  # combinations in stats change no select


def test_the_select_pin_holds_under_both_platform_values_of_z(monkeypatch):
    """DESIGN 4.3 v1.712 (row CI33): the bounds differ in their last bit, the pin does not."""
    bounds = []
    for z in PLATFORM_Z:
        monkeypatch.setattr(stats_module, "NormalDist", FixedZ(z))
        values = decisions(router(trial_rows()))
        assert decision_sha256(values) == SELECT_SHA256
        bounds.append([c["quality_lb"] for d in values for c in d["candidates"]])
    assert bounds[0] != bounds[1]  # the patch is live: some bound takes both values


# ---- the pick -------------------------------------------------------------------------------

def test_none_admitted_raises_no_model_clears_bar_with_the_candidates():
    r = router(trial_rows() + run_rows(RISKY, 15, [0.0625] * 40) + run_rows(BEST, 29, [0.75] * 29))
    with pytest.raises(NoModelClearsBar, match=r"no combination of workflow 'intake' clears its bar 0\.5 \(2 weighed\)") as caught:
        select_workflow(r, WF, "cost_blind")
    assert caught.value.candidates == tuple(workflow_candidates(WF, r.stats))
    assert [c.reason for c in caught.value.candidates] == ["insufficient_samples", "below_bar"]
    empty = Router(registry(), tasks(), Stats())
    with pytest.raises(NoModelClearsBar, match=r"\(0 weighed\)") as caught:
        select_workflow(empty, WF)
    assert caught.value.candidates == ()


def tie_router(entries):
    stats = Stats()
    for routes, successes, cost in entries:
        stats.add_workflow_runs("intake", routes, successes, 40, cost)
    return Router(registry(), tasks(), stats)


def test_ties_break_on_the_other_measure_then_on_routes_order():
    a = (("extract", "f/a"), ("check", "f/a"), ("draft", "f/a"))
    b = (("extract", "f/b"), ("check", "f/a"), ("draft", "f/a"))
    c = (("extract", "f/c"), ("check", "f/a"), ("draft", "f/a"))
    same_cost = tie_router([(a, 35, 8.0), (b, 38, 8.0), (c, 40, 20.0)])
    assert select_workflow(same_cost, WF).chosen.routes == b  # cost tie: the higher bound
    assert select_workflow(same_cost, WF, "cost_blind").chosen.routes == c
    same_bound = tie_router([(a, 38, 9.0), (b, 38, 8.0), (c, 30, 1.0)])
    assert select_workflow(same_bound, WF, "cost_blind").chosen.routes == b  # bound tie: the lower cost
    full_tie = tie_router([(b, 38, 8.0), (a, 38, 8.0)])
    for flavor in ("cost_effective", "cost_blind"):
        assert select_workflow(full_tie, WF, flavor).chosen.routes == a  # the first in routes order


def test_the_default_flavor_is_cost_effective_and_candidates_are_workflow_candidates():
    r = router()
    decision = select_workflow(r, WF)
    assert decision.flavor == "cost_effective" and decision.chosen.routes == PICK
    assert decision.candidates == tuple(workflow_candidates(WF, r.stats))
    assert decision.chosen is decision.candidates[index(decision, PICK)]
    assert len(decision.step_bound_products) == len(decision.candidates)


# ---- the diagnostic -------------------------------------------------------------------------

def test_the_step_bound_product_is_each_step_bound_at_its_task_confidence_in_step_order():
    renamed = (("pull", "f/small"), ("check", "f/large"), ("draft", "f/large"))
    unseen = (("extract", "f/none"), ("check", "f/large"), ("draft", "f/large"))
    rows = trial_rows() + chain_rows()
    stats = calibrate_from_results(rows, workflows=WORKFLOWS)
    stats.add_workflow_runs("intake", renamed, 40, 40, 1.0)
    stats.add_workflow_runs("intake", unseen, 40, 40, 1.0)
    r = Router(registry(), tasks(check=0.8), stats)
    decision = select_workflow(r, WF)
    want = math.prod([wilson_lower_bound(39, 40, 0.95), wilson_lower_bound(40, 40, 0.8),
                      wilson_lower_bound(40, 40, 0.95)])
    assert decision.step_bound_products[index(decision, PICK)] == want
    assert decision.step_bound_products[index(decision, renamed)] is None  # steps_changed
    assert decision.step_bound_products[index(decision, unseen)] == 0.0  # a step key with no trials
    assert type(decision.step_bound_products[index(decision, unseen)]) is float


def test_the_diagnostic_never_changes_the_pick():
    with_steps = router()
    without = router(chain_rows())
    for flavor in ("cost_effective", "cost_blind"):
        a, b = select_workflow(with_steps, WF, flavor), select_workflow(without, WF, flavor)
        assert (a.chosen, a.candidates) == (b.chosen, b.candidates)
        assert a.step_bound_products != b.step_bound_products
        assert set(b.step_bound_products) == {0.0}


def test_the_diagnostic_breaks_no_tie():
    """Review iter-574 nit 2: two combinations tied on cost and bound whose step products differ keep
    the first in routes order, whether its product is the lower or the higher one."""
    first = (("extract", "f/a"), ("check", "f/large"), ("draft", "f/large"))
    second = (("extract", "f/b"), ("check", "f/large"), ("draft", "f/large"))
    for wins_a, wins_b in ((20, 40), (40, 20)):
        rows = (trial_rows() + [{"task": "extract", "model": "f/a", "correct": i < wins_a} for i in range(40)]
                + [{"task": "extract", "model": "f/b", "correct": i < wins_b} for i in range(40)]
                + run_rows(first, 38, [0.25] * 40) + run_rows(second, 38, [0.25] * 40))
        r = router(rows)
        for flavor in ("cost_effective", "cost_blind"):
            decision = select_workflow(r, WF, flavor)
            assert [c.routes for c in decision.candidates] == [first, second]
            low_first = decision.step_bound_products[0] < decision.step_bound_products[1]
            assert low_first is (wins_a < wins_b)
            assert decision.chosen.routes == first


# ---- the checks -----------------------------------------------------------------------------

@pytest.mark.parametrize("args, kwargs, match", [
    (("intake",), {}, "workflow must be a Workflow"),
    ((WF, "cheapest"), {}, "unknown flavor"),
    ((WF,), {"max_combinations": 0}, "max_combinations must be an int of at least 1"),
    ((WF,), {"max_combinations": True}, "max_combinations must be an int of at least 1"),
    ((WF,), {"max_combinations": 2.0}, "max_combinations must be an int of at least 1"),
    ((WF,), {"max_combinations": "3"}, "max_combinations must be an int of at least 1"),
])
def test_a_bad_argument_raises_value_error(args, kwargs, match):
    with pytest.raises(ValueError, match=match):
        select_workflow(router(), *args, **kwargs)


def test_a_step_that_is_no_task_raises_key_error_and_the_checks_run_in_order():
    short = {name: task for name, task in tasks().items() if name != "draft"}
    r = Router(registry(), short, combinations(4).stats)
    with pytest.raises(KeyError, match="draft"):
        select_workflow(r, WF, max_combinations=3)  # the step check before the cap
    with pytest.raises(ValueError, match="unknown flavor"):
        select_workflow(r, WF, "cheapest")  # the argument checks before the step check
    with pytest.raises(ValueError, match="max_combinations"):
        select_workflow(r, WF, max_combinations=0)


# ---- the API and the spec -------------------------------------------------------------------

def test_the_decision_is_frozen_with_its_fields_in_order():
    names = [f.name for f in dataclasses.fields(model_routing.WorkflowDecision)]
    assert names == ["workflow", "flavor", "chosen", "candidates", "step_bound_products"]
    decision = select_workflow(router(), WF)
    assert type(decision) is model_routing.WorkflowDecision
    assert type(decision.candidates) is tuple and type(decision.step_bound_products) is tuple
    with pytest.raises(dataclasses.FrozenInstanceError):
        decision.flavor = "cost_blind"


def test_exported_after_workflow_candidates():
    names = model_routing.__all__
    assert names[names.index("workflow_candidates") + 1] == "WorkflowDecision"
    assert model_routing.WorkflowDecision is model_routing.router.WorkflowDecision


def test_design_and_changelog_state_v1_711():
    design = DESIGN.read_text(encoding="utf-8")
    section = design[design.index("### 4.8 "):design.index("## 5. ")]
    assert section.count("\n- v1.711 routing on a combination (row CHAIN1c): ") == 1
    assert ("  - `Router.select_workflow(workflow, flavor=\"cost_effective\", *, max_combinations=100) "
            "-> WorkflowDecision`") in section
    assert "only as an independence diagnostic: no admission, rule or pick reads it" in section
    assert "  - `model_routing.__all__` gains `WorkflowDecision`, after `workflow_candidates`.\n" in section
    assert "(row CHAIN1c, which v1.711 below ships)" in section
    assert "  router.py       Candidate, RouteDecision, Router, NoModelClearsBar, reason codes, " \
           "WorkflowDecision (v1.711, 4.8)\n" in design
    assert "\n- v1.711 a workflow's pick (row CHAIN1c): " in design[design.index("### 5.1 "):design.index("### 5.2 ")]
    changelog = CHANGELOG.read_text(encoding="utf-8")
    assert changelog.count("\n- v1.711 (2026-11-28): spec, code and tests (3, 4.8, 5.1, row CHAIN1c).") == 1


def test_design_and_changelog_state_v1_712():
    design = DESIGN.read_text(encoding="utf-8")
    four = design[design.index("### 4.3 "):design.index("### 4.4 ")]
    assert four.count("\n  - v1.712 (row CI33): a pin that hashes a decision in two steps (its JSON bound "
                      "to a name, then hashed) needs the helper as much, ") == 1
    assert "it is recomputed through `decision_sha256` at 9ce4edd, its stated version, " in four
    # the Status line is tests/test_design_status.py's, so no pin here names its head
    changelog = CHANGELOG.read_text(encoding="utf-8")
    assert changelog.count("\n- v1.712 (2026-11-28): spec and tests (4.3, row CI33).") == 1
