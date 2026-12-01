"""DESIGN 4.8 v1.747 (row CHAIN6a, the selection part of row CHAIN6): a checking step kept off the
model of the step it checks.

A `Workflow` may name, per step, the earlier step it checks (`checks`), and `Router.select_workflow`
applies 5.2 rule 3 between the two routes of each combination when the checking step's task has
`independent_of_generator`: a shared model refuses with `generator`, a shared family with
`generator_family`, and routes whose models cannot be read with `generator_unknown`. Committed ahead
of the code (v1.747 red commit), so each test that builds a `Workflow` with `checks` fails on v1.746.
"""

import contextlib
import dataclasses
import io
import json
from datetime import date
from pathlib import Path

import pytest

from model_routing import (GENERATOR, GENERATOR_FAMILY, Cascade, Model, NoModelClearsBar, Procedure,
                           ProcedureResult, Registry, Router, Stats, Task, Workflow, load_workflows)
from model_routing.cli import main
from model_routing import router as router_module

ROOT = Path(__file__).resolve().parents[1]
GENERATOR_UNKNOWN = "generator_unknown"  # router.GENERATOR_UNKNOWN, not in __all__ (v1.747)


def shape(value, call):
    return ProcedureResult("shaped")


MODELS = (Model("f/small", "small", 0.2, 0.6, 100_000),
          Model("f/mid", "mid", 1.0, 3.0, 100_000),
          Model("f/mid-2", "mid", 1.2, 3.6, 100_000),  # another model of f/mid's family
          Model("g/large", "large", 5.0, 15.0, 100_000))
TWIN = Cascade("f/small", "g/large", "unsure")
RULES = Procedure("rules", "v1", shape, max_model_calls=1, max_tool_calls=0, model="f/mid-2")
CODE = Procedure("code", "v1", shape, max_model_calls=0, max_tool_calls=1)  # calls no model
PROCS = (RULES, CODE)


def wf():
    """The fiction workflow: its second step checks its first."""
    return Workflow("review", ["extract", "verify"], 0.5, checks={"verify": "extract"})


# name: (routes, successes, trials, mean cost per run); in cost order U < S < F < K < P < N < X < L
COMBOS = {
    "U": ((("extract", "f/small"), ("verify", "x/ghost")), 40, 40, 0.001),  # x/ghost: not in the registry
    "S": ((("extract", "f/small"), ("verify", "f/small")), 40, 40, 0.002),
    "F": ((("extract", "f/mid"), ("verify", "f/mid-2")), 40, 40, 0.003),
    "K": ((("extract", "f/small"), ("verify", TWIN.id)), 40, 40, 0.0035),
    "P": ((("extract", "f/mid"), ("verify", RULES.id)), 40, 40, 0.0036),
    "N": ((("extract", "f/small"), ("verify", CODE.id)), 40, 40, 0.0037),
    "X": ((("extract", "f/small"), ("verify", "f/mid")), 40, 40, 0.004),
    "L": ((("extract", "f/mid"), ("verify", "g/large")), 40, 40, 0.02),
}


def router(independent=True, combos=COMBOS):
    held = Stats()
    for routes, successes, trials, mean in combos.values():
        held.add_workflow_runs("review", routes, successes, trials, mean * trials)
    tasks = {"extract": Task("extract", bar=0.8, min_samples=30),
             "verify": Task("verify", bar=0.8, min_samples=30, independent_of_generator=independent,
                            cascades=(TWIN,))}
    return Router(Registry(list(MODELS)), tasks, held)


def name_of(candidate):
    return next(name for name, (routes, *_rest) in COMBOS.items() if routes == candidate.routes)


def reasons(candidates):
    return {name_of(c): c.reason for c in candidates}


def weighed(pick, workflow=None, **kwargs):
    """The candidates of a decision, or of the NoModelClearsBar raised when none is admitted."""
    try:
        return pick.select_workflow(workflow or wf(), **kwargs).candidates
    except NoModelClearsBar as caught:
        return caught.candidates


# the field


def test_checks_is_the_sixth_field_and_defaults_to_empty():
    names = [f.name for f in dataclasses.fields(Workflow)]
    assert names == ["id", "steps", "bar", "min_samples", "confidence", "checks"]
    assert Workflow("w", ["a", "b"], 0.5).checks == ()


def test_a_mapping_and_its_pairs_are_one_workflow_stored_in_step_order():
    steps = ["a", "b", "c"]
    mapped = Workflow("w", steps, 0.5, checks={"c": "a", "b": "a"})
    paired = Workflow("w", steps, 0.5, checks=[["b", "a"], ("c", "a")])
    assert mapped.checks == paired.checks == (("b", "a"), ("c", "a"))
    assert type(mapped.checks) is tuple and all(type(pair) is tuple for pair in mapped.checks)
    assert mapped == paired and hash(mapped) == hash(paired)
    assert dataclasses.replace(mapped, bar=0.6).checks == mapped.checks


@pytest.mark.parametrize("checks, says", [
    ("b=a", "checks must be a mapping"),
    (None, "checks must be a mapping"),
    ([("b", "a", "c")], "pair of a checking step and the step it checks"),
    (["ba"], "pair of a checking step and the step it checks"),
    ({"b": "z"}, "'z' is not a step"),
    ({"z": "a"}, "'z' is not a step"),
    ({1: "a"}, "1 is not a step"),
    ({"a": "b"}, "is not an earlier step"),
    ({"b": "b"}, "is not an earlier step"),
    ([("c", "a"), ("c", "b")], "names step 'c' twice"),
    ([("c", "a"), ("c", "z")], "'z' is not a step"),  # two faults: the earlier check's words (review iter-617 nit 2)
    ([("a", "b"), ("x",)], "pair of a checking step and the step it checks"),
    ([("a", "b"), ("c", "z")], "'z' is not a step"),
    ([("c", "a"), ("b", "c")], "is not an earlier step"),
    ([("a", "c"), ("c", "a"), ("c", "b")], "is not an earlier step"),
])
def test_a_bad_check_is_refused_naming_the_workflow(checks, says):
    with pytest.raises(ValueError, match="workflow 'w'") as caught:
        Workflow("w", ["a", "b", "c"], 0.5, checks=checks)
    assert says in str(caught.value)


def test_the_checks_are_read_after_the_v1_709_fields():
    with pytest.raises(ValueError, match="bar must be"):
        Workflow("w", ["a", "b"], 2, checks="bad")


def test_a_workflows_file_reads_checks_and_one_without_them_reads_as_at_v1_709(tmp_path):
    path = tmp_path / "workflows.json"
    path.write_text(json.dumps({"workflows": [
        {"id": "review", "steps": ["extract", "verify"], "bar": 0.5, "checks": {"verify": "extract"}},
        {"id": "plain", "steps": ["extract", "verify"], "bar": 0.5}]}), encoding="utf-8")
    loaded = load_workflows(path)
    assert loaded["review"] == wf() and loaded["review"].checks == (("verify", "extract"),)
    path.write_text(json.dumps({"workflows": [  # a list of pairs too (review iter-617 nit 5)
        {"id": "review", "steps": ["extract", "verify"], "bar": 0.5, "checks": [["verify", "extract"]]}]}),
        encoding="utf-8")
    assert load_workflows(path)["review"] == wf()
    assert loaded["plain"] == Workflow("plain", ("extract", "verify"), 0.5) and loaded["plain"].checks == ()


def test_a_workflows_file_with_a_bad_check_names_the_file(tmp_path):
    path = tmp_path / "workflows.json"
    path.write_text(json.dumps({"workflows": [
        {"id": "review", "steps": ["extract", "verify"], "bar": 0.5, "checks": {"extract": "verify"}}]}),
        encoding="utf-8")
    with pytest.raises(ValueError, match=r"workflows\.json: workflow 'review'.*not an earlier step"):
        load_workflows(path)


# the rule


@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
def test_a_checker_sharing_the_checked_model_or_family_is_refused_and_the_next_admitted_one_picked(flavor):
    decision = router().select_workflow(wf(), flavor, procedures=PROCS)
    assert reasons(decision.candidates) == {
        "U": GENERATOR_UNKNOWN, "S": GENERATOR, "F": GENERATOR_FAMILY, "K": GENERATOR, "P": GENERATOR_FAMILY,
        "N": None, "X": None, "L": None}
    assert (GENERATOR, GENERATOR_FAMILY, router_module.GENERATOR_UNKNOWN) == (
        "generator", "generator_family", GENERATOR_UNKNOWN)
    assert "GENERATOR_UNKNOWN" not in __import__("model_routing").__all__
    assert name_of(decision.chosen) == "N"  # cheapest admitted; every bound is 40 of 40, so cost_blind takes it too


def test_a_procedure_route_without_procedures_cannot_be_read():
    found = reasons(weighed(router()))
    assert found["P"] == found["N"] == found["U"] == GENERATOR_UNKNOWN
    assert name_of(router().select_workflow(wf()).chosen) == "X"


def test_counts_bounds_and_costs_keep_their_values():
    plain = {name_of(c): c for c in router().select_workflow(dataclasses.replace(wf(), checks=())).candidates}
    for c in weighed(router(), procedures=PROCS):
        same = plain[name_of(c)]
        assert (c.successes, c.trials, c.quality_lb, c.mean_cost_usd) == \
            (same.successes, same.trials, same.quality_lb, same.mean_cost_usd)
        assert c.admitted is (c.reason is None)


def test_a_workflow_without_checks_picks_as_at_v1_741():
    decision = router().select_workflow(dataclasses.replace(wf(), checks=()), procedures=PROCS)
    assert set(reasons(decision.candidates).values()) == {None} and name_of(decision.chosen) == "U"


def test_a_checking_task_that_need_not_be_independent_is_unaffected():
    decision = router(independent=False).select_workflow(wf(), procedures=PROCS)
    assert set(reasons(decision.candidates).values()) == {None} and name_of(decision.chosen) == "U"


def test_the_screen_comes_first_and_the_rule_before_the_runs():
    few = dict(COMBOS, S=(COMBOS["S"][0], 3, 5, 0.002), X=(COMBOS["X"][0], 4, 5, 0.004),
               K=(COMBOS["K"][0], 10, 40, 0.0035), L=(COMBOS["L"][0], 10, 40, 0.02))
    found = reasons(weighed(router(combos=few), exclude_models=("x/ghost", "f/mid-2"), procedures=PROCS))
    assert found["U"] == found["F"] == "excluded_model"  # v1.739's screen before this rule
    assert found["S"] == GENERATOR  # this rule before insufficient_samples
    assert found["X"] == "insufficient_samples"
    assert found["K"] == GENERATOR and found["L"] == "below_bar"  # and before below_bar (review iter-617 nit 1)


def test_steps_changed_stays_first_and_the_pick_stands():
    held = Stats()  # review iter-617 should-fix 2: a combination of other steps under a workflow with checks
    for routes, successes, trials, mean in COMBOS.values():
        held.add_workflow_runs("review", routes, successes, trials, mean * trials)
    older = (("extract", "f/small"), ("check", "f/small"))  # the same model at both steps, other step names
    held.add_workflow_runs("review", older, 40, 40, 0.0001 * 40)
    tasks = {"extract": Task("extract", bar=0.8, min_samples=30),
             "verify": Task("verify", bar=0.8, min_samples=30, cascades=(TWIN,))}
    decision = Router(Registry(list(MODELS)), tasks, held).select_workflow(wf(), procedures=PROCS)
    [stale] = [c for c in decision.candidates if c.routes == older]
    assert stale.reason == "steps_changed" and not stale.admitted
    assert name_of(decision.chosen) == "N"


def test_none_admitted_raises_with_every_reason():
    refused = {name: COMBOS[name] for name in ("U", "S", "F")}
    with pytest.raises(NoModelClearsBar) as caught:
        router(combos=refused).select_workflow(wf())
    assert reasons(caught.value.candidates) == {"U": GENERATOR_UNKNOWN, "S": GENERATOR, "F": GENERATOR_FAMILY}


def test_a_check_on_a_middle_step_reads_only_its_pair():
    flow = Workflow("chain", ["extract", "verify", "final"], 0.5, checks={"final": "verify"})
    held = Stats()
    same_first = (("extract", "f/small"), ("verify", "f/mid"), ("final", "f/small"))  # final shares extract only
    same_pair = (("extract", "f/small"), ("verify", "f/mid"), ("final", "f/mid-2"))
    held.add_workflow_runs("chain", same_first, 40, 40, 0.1)
    held.add_workflow_runs("chain", same_pair, 40, 40, 0.05)
    tasks = {name: Task(name, bar=0.8, min_samples=30) for name in flow.steps}
    decision = Router(Registry(list(MODELS)), tasks, held).select_workflow(flow)
    assert [c.reason for c in decision.candidates] == [GENERATOR_FAMILY, None]
    assert decision.chosen.routes == same_first


def test_the_packaged_demo_workflow_names_its_check(tmp_path):
    # until v1.750 it named none; from v1.750 (row DEMO1, DESIGN 11 v1.750) its verify step checks its extract step
    from model_routing import demo
    text = demo._workflow_files()["workflows.json"]  # the file `model-routing demo` writes
    (tmp_path / "workflows.json").write_text(text, encoding="utf-8")
    [(key, flow)] = load_workflows(tmp_path / "workflows.json").items()
    assert key == "demo_review" and flow.checks == (("demo_verify", "demo_extract"),)
    assert json.loads(text)["workflows"][0]["checks"] == {"demo_verify": "demo_extract"}


# the command


def test_select_workflow_names_the_reason_of_a_workflows_file_check(tmp_path):
    common = {"bar": 0.8, "min_samples": 30, "expected_input_tokens": 1000, "expected_output_tokens": 200}
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [dict(common, name="extract"),
                                                               dict(common, name="verify")]}), encoding="utf-8")
    (tmp_path / "workflows.json").write_text(json.dumps({"workflows": [
        {"id": "review", "steps": ["extract", "verify"], "bar": 0.5, "checks": {"verify": "extract"}}]}),
        encoding="utf-8")
    (tmp_path / "models.json").write_text(json.dumps({"models": [
        {"id": m.id, "family": m.family, "price_in": m.price_in, "price_out": m.price_out,
         "context_window": m.context_window} for m in MODELS]}), encoding="utf-8")
    held = Stats()
    for name in ("S", "F", "X"):
        routes, successes, trials, mean = COMBOS[name]
        held.add_workflow_runs("review", routes, successes, trials, mean * trials)
    held.save(tmp_path / "stats.json")
    argv = ["select-workflow", "review", "--workflows", str(tmp_path / "workflows.json"),
            "--tasks", str(tmp_path / "tasks.json"), "--stats", str(tmp_path / "stats.json"),
            "--registry", str(tmp_path / "models.json")]
    for extra in ([], ["--json"]):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv + extra, today=date(2026, 11, 30))
        assert (code, err.getvalue()) == (0, "")
        text = out.getvalue()
        assert text.count(GENERATOR_FAMILY) == 1
        if extra:
            shown = json.loads(text)
            assert sorted(c["reason"] or "admitted" for c in shown["candidates"]) == \
                ["admitted", GENERATOR, GENERATOR_FAMILY] and text.count('"generator"') == 1
        else:
            assert "chosen:    extract=f/small, verify=f/mid\n" in text and text.count(" generator\n") == 1
