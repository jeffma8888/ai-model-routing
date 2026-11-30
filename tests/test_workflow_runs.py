"""DESIGN 4.8 v1.710 (row CHAIN1b): whole-run outcomes and a combination's admission.

A results row that carries `workflow` is one whole run of a workflow: each step's route in step
order, its end-to-end `correct` and its total `cost_usd`. It counts under its combination of step
routes, never as a task's trial, and `workflow_candidates` admits a combination on its own runs by
the Wilson rule against the workflow's bar, never on the product of its steps' bounds. Committed
ahead of the code (v1.710 red commit): the API is read through ``model_routing`` at call time, so
each API test fails on v1.709 instead of the module failing to import.
"""

import hashlib
import json
import math
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats, Workflow, calibrate_from_results, item_outcomes, wilson_lower_bound

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
HASH = hashlib.sha256(b"labeled file").hexdigest()

WF = Workflow("intake", ["extract", "check", "draft"], 0.5)
WORKFLOWS = {"intake": WF}
ROUTES = (("extract", "fiction/small"), ("check", "fiction/small"), ("draft", "fiction/large"))


def workflow_candidates(*args, **kwargs):
    return model_routing.workflow_candidates(*args, **kwargs)


def run(correct=True, cost=0.25, routes=ROUTES, workflow="intake", **extra):
    row = {"workflow": workflow, "routes": [{"step": s, "route": r} for s, r in routes],
           "correct": correct, "cost_usd": cost}
    row.update(extra)
    return row


def runs(successes, trials, cost=0.25, routes=ROUTES):
    return [run(i < successes, cost, routes) for i in range(trials)]


def trials(task, model, successes, n):
    return [{"task": task, "model": model, "correct": i < successes} for i in range(n)]


# ---- the two done-criteria tests ------------------------------------------------------------

def test_step_bounds_and_their_product_pass_but_whole_runs_fail_so_it_is_not_admitted():
    rows = (trials("extract", "fiction/small", 95, 100) + trials("check", "fiction/small", 95, 100)
            + trials("draft", "fiction/large", 95, 100) + runs(15, 40))
    stats = calibrate_from_results(rows, workflows=WORKFLOWS)
    bounds = [wilson_lower_bound(*stats.get(step, route), 0.95) for step, route in ROUTES]
    assert all(b > 0.8 for b in bounds)
    assert math.prod(bounds) > WF.bar  # 0.7008...: the product would pass, and is no evidence
    [candidate] = workflow_candidates(WF, stats)
    assert (candidate.successes, candidate.trials) == (15, 40)
    assert candidate.quality_lb == wilson_lower_bound(15, 40, 0.95) < WF.bar
    assert candidate.admitted is False
    assert candidate.reason == "below_bar"


def test_whole_runs_above_the_bar_admit_it_at_its_measured_mean_cost_per_run():
    rows = [run(i < 36, 0.25 if i % 2 else 0.75) for i in range(40)]
    [candidate] = workflow_candidates(WF, calibrate_from_results(rows, workflows=WORKFLOWS))
    assert candidate.admitted is True and candidate.reason is None
    assert candidate.workflow == "intake" and candidate.routes == ROUTES
    assert (candidate.successes, candidate.trials, candidate.cost_usd) == (36, 40, 20.0)
    assert candidate.mean_cost_usd == 0.5
    assert candidate.quality_lb == wilson_lower_bound(36, 40, 0.95) >= WF.bar


def test_the_bound_is_at_the_workflow_confidence_and_min_samples_gate_first():
    loose = Workflow("intake", WF.steps, 0.5, min_samples=30, confidence=0.8)
    stats = calibrate_from_results(runs(29, 29), workflows=WORKFLOWS)
    [short] = workflow_candidates(loose, stats)
    assert (short.admitted, short.reason) == (False, "insufficient_samples")
    assert short.quality_lb == wilson_lower_bound(29, 29, 0.8)
    stats.add_workflow_runs("intake", ROUTES, 1, 1, 0.25)
    [enough] = workflow_candidates(loose, stats)
    assert (enough.trials, enough.admitted, enough.reason) == (30, True, None)


# ---- a combination is its own key -----------------------------------------------------------

def test_a_run_line_adds_no_trial_to_any_task_key():
    plain = trials("extract", "fiction/small", 3, 5)
    mixed = calibrate_from_results(plain + runs(2, 4), workflows=WORKFLOWS)
    assert mixed.items() == calibrate_from_results(plain).items()
    assert calibrate_from_results(runs(2, 4), workflows=WORKFLOWS).items() == []
    assert mixed.workflow_runs("intake") == {ROUTES: (2, 4, 1.0)}


def test_a_changed_route_or_a_renamed_step_is_a_new_combination():
    other = (("extract", "fiction/small"), ("check", "fiction/large"), ("draft", "fiction/large"))
    stats = calibrate_from_results(runs(30, 30) + runs(1, 2, 0.5, other), workflows=WORKFLOWS)
    assert stats.workflow_runs("intake") == {ROUTES: (30, 30, 7.5), other: (1, 2, 1.0)}
    renamed = (("pull", "fiction/small"), ("check", "fiction/small"), ("draft", "fiction/large"))
    stats.add_workflow_runs("intake", renamed, 40, 40, 4.0)
    by_routes = {c.routes: c for c in workflow_candidates(WF, stats)}
    assert list(by_routes) == sorted(by_routes)
    assert (by_routes[ROUTES].admitted, by_routes[other].reason) == (True, "insufficient_samples")
    assert (by_routes[renamed].admitted, by_routes[renamed].reason) == (False, "steps_changed")


def test_workflow_runs_is_sorted_by_routes_and_empty_for_an_unknown_workflow():
    stats = Stats()
    b = (("extract", "b/x"), ("check", "a/x"), ("draft", "a/x"))
    a = (("extract", "a/x"), ("check", "b/x"), ("draft", "a/x"))
    stats.add_workflow_runs("intake", b, 1, 1, 1)
    stats.add_workflow_runs("intake", list(map(list, a)), 0, 1, 0.5)
    assert list(stats.workflow_runs("intake")) == [a, b]
    assert stats.workflow_runs("intake")[b] == (1, 1, 1.0) and type(stats.workflow_runs("intake")[b][2]) is float
    assert stats.workflow_runs("other") == {}
    assert workflow_candidates(Workflow("other", ["x", "y"], 0.5), stats) == []


def test_a_combination_at_zero_trials_has_no_mean_cost():
    stats = Stats()
    stats.add_workflow_runs("intake", ROUTES, 0, 0, 0)
    [candidate] = workflow_candidates(WF, stats)
    assert (candidate.quality_lb, candidate.mean_cost_usd, candidate.reason) == (0.0, None, "insufficient_samples")


# ---- run-line checks ------------------------------------------------------------------------

BAD_LINES = [
    (run(routes=(ROUTES[0], ROUTES[0], ROUTES[2])), "named twice"),
    (run(routes=ROUTES[:2]), r"missing steps \['draft'\]"),
    (run(routes=ROUTES + (("send", "fiction/small"),)), "is outside workflow"),
    (run(routes=(ROUTES[1], ROUTES[0], ROUTES[2])), "out of the workflow's order"),
    ({**run(), "routes": {s: r for s, r in ROUTES}}, "must be a JSON array"),
    ({**run(), "routes": [list(p) for p in ROUTES]}, "each routes entry"),
    ({**run(), "routes": [{"step": s, "route": r, "note": 1} for s, r in ROUTES]}, "each routes entry"),
    (run(routes=(ROUTES[0], ("check", ""), ROUTES[2])), "each routes entry"),
    (run(routes=(ROUTES[0], ("check", 7), ROUTES[2])), "each routes entry"),
    (run(correct="true"), "must be true or false"),
    (run(correct=1), "must be true or false"),
    (run(cost=-0.01), "'cost_usd' must be a finite number"),
    (run(cost=float("nan")), "'cost_usd' must be a finite number"),
    (run(cost=float("inf")), "'cost_usd' must be a finite number"),
    (run(cost=True), "'cost_usd' must be a finite number"),
    (run(cost="0.1"), "'cost_usd' must be a finite number"),
    (run(workflow="unknown"), "not one of the workflows"),
    (run(task="extract"), r"also got \['task'\]"),
    (run(model="fiction/small"), r"also got \['model'\]"),
    (run(item=""), "'item' must be a non-empty string"),   # v1.743 (row CHAIN4a): an item is allowed
    (run(item=7), "'item' must be a non-empty string"),
    (run(slice="long"), r"also got \['slice'\]"),
    ({k: v for k, v in run().items() if k != "cost_usd"}, r"missing \['cost_usd'\]"),
    ({k: v for k, v in run().items() if k != "correct"}, r"missing \['correct'\]"),
    ({k: v for k, v in run().items() if k != "routes"}, r"missing \['routes'\]"),
]


@pytest.mark.parametrize("line, word", BAD_LINES)
def test_a_bad_run_line_raises_value_error(line, word):  # review iter-573 nit 4: the name says what it observes
    with pytest.raises(ValueError, match=word):
        calibrate_from_results([run()] + [line], workflows=WORKFLOWS)


def test_a_run_past_the_largest_float_is_refused_naming_the_row():
    """Review iter-573 should-fix 2: the guard fires inside calibrate_from_results too, naming the row."""
    with pytest.raises(ValueError, match="largest float") as caught:
        calibrate_from_results([run(cost=1.7e308), run(False, 1.7e308)], workflows=WORKFLOWS)
    assert repr(run(False, 1.7e308)) in str(caught.value)


def test_merge_refuses_a_summed_cost_past_the_largest_float():
    a, b = Stats(), Stats()
    a.add_workflow_runs("intake", ROUTES, 1, 1, 1.7e308)
    b.add_workflow_runs("intake", ROUTES, 1, 1, 1.7e308)
    with pytest.raises(ValueError, match="largest float"):
        a.merge(b)


def test_a_run_line_needs_the_workflows():
    with pytest.raises(ValueError, match="needs workflows="):
        calibrate_from_results([run()])


def test_item_outcomes_refuses_a_run_line():
    with pytest.raises(ValueError, match="needs workflows="):
        item_outcomes([run()], dataset_sha256=HASH)


@pytest.mark.parametrize("workflows", [[WF], {"intake": "intake"}, {"other": WF}, "intake"])
def test_workflows_is_none_or_a_mapping_of_id_to_workflow(workflows):
    with pytest.raises(ValueError, match="workflows must be None or a mapping"):
        calibrate_from_results([], workflows=workflows)


def test_an_int_cost_and_a_run_of_three_steps_are_read():
    stats = calibrate_from_results([run(cost=1), run(False, 0)], workflows=WORKFLOWS)
    assert stats.workflow_runs("intake") == {ROUTES: (1, 2, 1.0)}


# ---- Stats.add_workflow_runs, merge, save and load ------------------------------------------

BAD_ADDS = [
    (("", ROUTES, 1, 1, 0.1), "workflow_id must be"),
    (("in@take", ROUTES, 1, 1, 0.1), "workflow_id must be"),
    ((3, ROUTES, 1, 1, 0.1), "workflow_id must be"),
    (("intake", "extract", 1, 1, 0.1), r"at least two \(step, route\) pairs"),
    (("intake", ROUTES[:1], 1, 1, 0.1), r"at least two \(step, route\) pairs"),
    (("intake", (("extract", "a/x", "b/y"), ROUTES[1]), 1, 1, 0.1), r"at least two \(step, route\) pairs"),
    (("intake", (("extract", 1), ROUTES[1]), 1, 1, 0.1), r"at least two \(step, route\) pairs"),
    (("intake", (("", "a/x"), ROUTES[1]), 1, 1, 0.1), r"at least two \(step, route\) pairs"),
    (("intake", (ROUTES[0], ROUTES[0]), 1, 1, 0.1), "named twice"),
    (("intake", ROUTES, 2, 1, 0.1), "invalid counts"),
    (("intake", ROUTES, True, 1, 0.1), "counts must be ints"),
    (("intake", ROUTES, 1, 1.0, 0.1), "counts must be ints"),
    (("intake", ROUTES, 1, 1, -1), "cost_usd must be a finite number"),
    (("intake", ROUTES, 1, 1, float("nan")), "cost_usd must be a finite number"),
    (("intake", ROUTES, 0, 0, 0.1), "cost_usd must be 0 with 0 trials"),
    (("intake", ROUTES, 1, 1, None), "cost_usd must be a finite number"),
]


@pytest.mark.parametrize("args, word", BAD_ADDS)
def test_add_workflow_runs_refuses_and_adds_nothing(args, word):
    stats = Stats()
    stats.add_workflow_runs("intake", ROUTES, 1, 2, 0.5)
    with pytest.raises(ValueError, match=word):
        stats.add_workflow_runs(*args)
    assert stats.workflow_runs("intake") == {ROUTES: (1, 2, 0.5)}


def test_a_summed_cost_past_the_largest_float_is_refused():
    stats = Stats()
    stats.add_workflow_runs("intake", ROUTES, 1, 1, 1.7e308)
    with pytest.raises(ValueError, match="largest float"):
        stats.add_workflow_runs("intake", ROUTES, 1, 1, 1.7e308)
    assert stats.workflow_runs("intake") == {ROUTES: (1, 1, 1.7e308)}


def test_merge_sums_each_combination():
    a, b = Stats(), Stats()
    a.add_workflow_runs("intake", ROUTES, 1, 2, 0.5)
    b.add_workflow_runs("intake", ROUTES, 3, 3, 0.25)
    b.add("extract", "fiction/small", 1, 1)
    merged = a.merge(b)
    assert merged.workflow_runs("intake") == {ROUTES: (4, 5, 0.75)}
    assert merged.items() == [(("extract", "fiction/small"), (1, 1))]


def test_save_writes_the_combinations_after_the_stats_and_load_reads_them(tmp_path):
    stats = calibrate_from_results(trials("extract", "fiction/small", 1, 2) + runs(1, 2), workflows=WORKFLOWS)
    path = tmp_path / "stats.json"
    stats.save(path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert list(raw) == ["stats", "workflow_runs"]
    assert raw["workflow_runs"] == [{
        "workflow": "intake",
        "routes": [{"step": s, "route": r} for s, r in ROUTES],
        "successes": 1, "trials": 2, "cost_usd": 0.5}]
    assert list(raw["workflow_runs"][0]) == ["workflow", "routes", "successes", "trials", "cost_usd"]
    loaded = Stats.load(path)
    assert loaded.workflow_runs("intake") == stats.workflow_runs("intake")
    assert loaded.items() == stats.items()
    again = tmp_path / "again.json"
    loaded.save(again)
    assert again.read_bytes() == path.read_bytes()


GOOD_FILE_ROW = {"workflow": "intake", "routes": [{"step": s, "route": r} for s, r in ROUTES],
                 "successes": 1, "trials": 2, "cost_usd": 0.5}
BAD_FILE_ROWS = [
    ({"stats": [], "workflow_runs": {}}, "'workflow_runs' must be a list"),
    ({"stats": [], "workflow_runs": [["intake"]]}, "each workflow_runs row must be an object"),
    ({"stats": [], "workflow_runs": [{k: v for k, v in GOOD_FILE_ROW.items() if k != "trials"}]},
     r"missing \['trials'\]"),
    ({"stats": [], "workflow_runs": [{**GOOD_FILE_ROW, "note": "x"}]}, r"other \['note'\]"),
    ({"stats": [], "workflow_runs": [{**GOOD_FILE_ROW, "routes": [["extract", "a/x"], ["check", "a/x"]]}]},
     "each routes entry"),
    ({"stats": [], "workflow_runs": [{**GOOD_FILE_ROW, "routes": 7}]}, "each routes entry"),  # review iter-573 nit 1
    ({"stats": [], "workflow_runs": [{**GOOD_FILE_ROW, "routes": GOOD_FILE_ROW["routes"][:1]}]},
     r"at least two \(step, route\) pairs"),
    ({"stats": [], "workflow_runs": [{**GOOD_FILE_ROW, "successes": True}]}, "counts must be ints"),
    ({"stats": [], "workflow_runs": [{**GOOD_FILE_ROW, "cost_usd": None}]}, "cost_usd must be a finite number"),
]


@pytest.mark.parametrize("value, word", BAD_FILE_ROWS)
def test_load_refuses_a_bad_workflow_runs_row_naming_the_file(tmp_path, value, word):
    path = tmp_path / "bad-stats.json"
    path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError, match=word) as caught:
        Stats.load(path)
    assert str(path) in str(caught.value)


def test_two_file_rows_of_one_combination_load_as_their_sum(tmp_path):
    """Review iter-573 nit 2: as stats rows of one key do."""
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({"stats": [], "workflow_runs": [GOOD_FILE_ROW, GOOD_FILE_ROW]}), encoding="utf-8")
    assert Stats.load(path).workflow_runs("intake") == {ROUTES: (2, 4, 1.0)}


# ---- unchanged without a run line -----------------------------------------------------------

PIN_ROWS = [
    {"task": "extract", "model": "fiction/small", "correct": True, "input_tokens": 120, "output_tokens": 30},
    {"task": "extract", "model": "fiction/small", "prediction": "a", "gold": "b"},
    {"task": "check", "model": "fiction/small", "correct": True, "slice": "long", "latency_ms": 250},
    {"task": "draft", "model": "proc:draft@v1", "correct": True, "cost_usd": 0.002},
]
PIN_SHA256 = "18fe2dd7ced14eaea1b45c6bcaa13fdf77e785f01eb4fe4bf2d26a20c82767bd"  # v1.709's bytes, d848b37


@pytest.mark.parametrize("workflows", [None, {}, WORKFLOWS])
def test_with_no_run_line_a_stats_file_keeps_its_v1_709_bytes(tmp_path, workflows):
    path = tmp_path / "stats.json"
    calibrate_from_results(PIN_ROWS, workflows=workflows).save(path)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == PIN_SHA256
    assert "workflow_runs" not in json.loads(path.read_text(encoding="utf-8"))
    Stats.load(path).save(tmp_path / "again.json")
    assert (tmp_path / "again.json").read_bytes() == path.read_bytes()


# ---- the API and the spec -------------------------------------------------------------------

def test_exported_after_load_workflows():
    names = model_routing.__all__
    at = names.index("load_workflows")
    assert names[at + 1:at + 3] == ["WorkflowCandidate", "workflow_candidates"]
    assert model_routing.WorkflowCandidate is model_routing.stats.WorkflowCandidate
    assert model_routing.workflow_candidates is model_routing.stats.workflow_candidates


@pytest.mark.parametrize("args", [(("intake",), Stats()), (WF, {}), (WF, None)])
def test_workflow_candidates_needs_a_workflow_and_a_stats(args):
    with pytest.raises(ValueError, match="must be a (Workflow|Stats)"):
        workflow_candidates(*args)


def test_the_candidate_is_frozen_with_its_fields_in_order():
    import dataclasses
    names = [f.name for f in dataclasses.fields(model_routing.WorkflowCandidate)]
    assert names == ["workflow", "routes", "successes", "trials", "cost_usd", "quality_lb",
                     "mean_cost_usd", "admitted", "reason"]
    stats = Stats()
    stats.add_workflow_runs("intake", ROUTES, 1, 1, 0.1)
    [candidate] = workflow_candidates(WF, stats)
    with pytest.raises(dataclasses.FrozenInstanceError):
        candidate.admitted = True


def test_design_and_changelog_state_v1_710():
    design = DESIGN.read_text(encoding="utf-8")
    section = design[design.index("### 4.8 "):design.index("## 5. ")]
    assert section.count("\n- v1.710 whole-run outcomes (row CHAIN1b): ") == 1
    assert ("before the returned `Stats` exists, in this order: a run line while `workflows` is None, a missing one "
            "of the four keys, any other key") in section
    assert "summed cost past the largest float (review iter-573 should-fix 1 and 2).\n" in section
    assert "  - admission: `workflow_candidates(workflow, stats) -> list[WorkflowCandidate]`, " in section
    assert "  - `model_routing.__all__` gains `WorkflowCandidate` and `workflow_candidates`, after `load_workflows`.\n" in section
    assert ("consensus_labels (v1.660, 4.3), WorkflowCandidate, workflow_candidates (v1.710, 4.8)\n") in design
    assert design.startswith("# ")  # v1.711 moves the Status line on; tests/test_design_status.py checks its clauses
    changelog = CHANGELOG.read_text(encoding="utf-8")
    assert changelog.count("\n- v1.710 (2026-11-28): spec, code and tests (3, 4.3, 4.8, row CHAIN1b).") == 1
