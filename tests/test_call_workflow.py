"""DESIGN 7 v1.732 (row CHAIN2): `Executor.call_workflow` runs a picked combination and builds its run line.

`Router.select_workflow` (4.8 v1.711) picks a combination of step routes on whole runs; this method runs
each step of that pick on its route, tags every record with the workflow and the run, sums the run's cost
from its attempts and gives the v1.710 run line, so the line `calibrate --workflows` counts comes from the
run itself. Committed ahead of the code (v1.732 red commit): the API is read through ``model_routing`` and
the executor at call time, so each test fails on v1.731 instead of the module failing to import.
"""

import dataclasses
import itertools
import math
import re
from pathlib import Path

import pytest

import model_routing
from model_routing import (AllModelsFailed, Completion, Executor, FakeProvider, Model, Monitor,
                           NoModelClearsBar, Registry, Router, Task, Workflow, calibrate_from_results)

ROOT = Path(__file__).resolve().parents[1]
TS = "2026-11-29T00:00:00Z"
PRICES = {"f/small": (0.2, 0.6), "f/large": (5.0, 15.0)}
STEPS = ("extract", "check")
WF = Workflow("intake", list(STEPS), 0.5)
WORKFLOWS = {"intake": WF}
PICK = (("extract", "f/small"), ("check", "f/large"))   # cheapest admitted: 35 of 40 at 0.01
BEST = (("extract", "f/large"), ("check", "f/large"))   # highest bound: 40 of 40 at 0.05
LOW = (("extract", "f/small"), ("check", "f/small"))    # below the bar: 10 of 40
MESSAGES = {"extract": [{"role": "user", "content": "pull the fields"}],
            "check": [{"role": "user", "content": "check the fields"}]}
# extract on f/small: (1000 * 0.2 + 100 * 0.6) / 1e6 = 0.00026; check on f/large: (2000 * 5 + 300 * 15) / 1e6 = 0.0145
SCRIPT = {"f/small": lambda messages: Completion("E", 1000, 100),
          "f/large": lambda messages: Completion("C", 2000, 300)}


def registry():
    return Registry([Model(m, m.split("/")[1], *PRICES[m], 100_000) for m in PRICES])


def tasks():
    return {name: Task(name, bar=0.8, min_samples=30) for name in STEPS}


def run_rows(routes, successes, cost):
    return [{"workflow": "intake", "routes": [{"step": s, "route": r} for s, r in routes],
             "correct": i < successes, "cost_usd": cost} for i in range(40)]


def router(task_map=None):
    rows = run_rows(PICK, 35, 0.01) + run_rows(BEST, 40, 0.05) + run_rows(LOW, 10, 0.001)
    return Router(registry(), tasks() if task_map is None else task_map,
                  calibrate_from_results(rows, workflows=WORKFLOWS))


def ids():
    counter = itertools.count()
    return lambda: f"id{next(counter)}"


def executor(script=None, task_map=None, r=None):
    monitor = Monitor()
    provider = FakeProvider(dict(SCRIPT if script is None else script))
    ex = Executor(router(task_map) if r is None else r, provider, monitor, clock=lambda: 0.0, now=lambda: TS,
                  id_factory=ids())
    return ex, provider, monitor


def decision(flavor="cost_effective"):
    return router().select_workflow(WF, flavor)


def call_workflow(ex, *args, **kwargs):
    return ex.call_workflow(*args, **kwargs)


# ---- the done-criteria tests ----------------------------------------------------------------

def test_a_two_step_run_calls_each_route_in_step_order_and_tags_every_record():
    ex, provider, monitor = executor()
    d = decision()
    assert d.chosen.routes == PICK
    run = call_workflow(ex, d, MESSAGES)
    assert [(model, messages) for model, messages in provider.calls] == [
        ("f/small", MESSAGES["extract"]), ("f/large", MESSAGES["check"])]
    records = monitor.records
    assert [(r["task"], r["model"], r["attempt"], r["final"], r["outcome"]) for r in records] == [
        ("extract", "f/small", 0, True, "ok"), ("check", "f/large", 0, True, "ok")]
    # one ID for the run, then one per step's call, each from the executor's id_factory
    assert run.run_id == "id0" and [r["call_id"] for r in records] == ["id1", "id2"]
    for record in records:
        assert record["basis"] == "workflow" and "pinned_by" not in record
        assert record["tags"] == {"workflow": "intake", "workflow_run": "id0"}
        # no step task key has a trial, so each step runs under its own task's bar
        assert record["below_bar"] is True and record["flavor"] == "cost_effective"
        assert record["prompt_tokens_estimated"] is True
    assert [result.text for result in run.results] == ["E", "C"]
    assert [result.model for result in run.results] == ["f/small", "f/large"]
    assert [result.decision.basis for result in run.results] == ["workflow", "workflow"]
    assert (run.workflow, run.routes, run.failed_step, run.error) == ("intake", PICK, None, None)


def test_the_run_cost_is_the_hand_summed_cost_of_its_attempt_records():
    ex, _, monitor = executor()
    run = call_workflow(ex, decision(), MESSAGES)
    assert [r["cost_usd"] for r in monitor.records] == [pytest.approx(0.00026, abs=1e-15),
                                                        pytest.approx(0.0145, abs=1e-15)]
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in monitor.records)
    assert abs(run.cost_usd - 0.01476) < 1e-15


def test_the_run_line_is_counted_by_calibrate_into_the_picked_combination():
    ex, _, _ = executor()
    run = call_workflow(ex, decision(), MESSAGES)
    line = run.run_line(True)
    assert line == {"workflow": "intake",
                    "routes": [{"step": "extract", "route": "f/small"}, {"step": "check", "route": "f/large"}],
                    "correct": True, "cost_usd": run.cost_usd}
    assert list(line) == ["workflow", "routes", "correct", "cost_usd"]
    stats = calibrate_from_results([line], workflows=WORKFLOWS)
    assert stats.workflow_runs("intake") == {PICK: (1, 1, run.cost_usd)}
    # merged into the stats the pick was made on, the picked combination gains the run
    merged = ex.router.stats.merge(stats)
    successes, trials, cost = merged.workflow_runs("intake")[PICK]
    assert (successes, trials) == (36, 41) and cost == pytest.approx(0.4 + run.cost_usd)


def test_each_call_of_run_line_gives_a_new_dict_and_correct_must_be_a_bool():
    ex, _, _ = executor()
    run = call_workflow(ex, decision(), MESSAGES)
    first = run.run_line(False)
    first["routes"].append({"step": "x", "route": "y"})
    first["cost_usd"] = 9.0
    assert run.run_line(False) == {"workflow": "intake",
                                   "routes": [{"step": "extract", "route": "f/small"},
                                              {"step": "check", "route": "f/large"}],
                                   "correct": False, "cost_usd": run.cost_usd}
    for bad in (1, 0, "true", None):
        with pytest.raises(ValueError, match="correct must be a bool"):
            run.run_line(bad)


def test_cost_blind_runs_its_own_pick_and_logs_no_routing_cost():
    ex, provider, monitor = executor()
    d = decision("cost_blind")
    assert d.chosen.routes == BEST
    run = call_workflow(ex, d, MESSAGES)
    assert [model for model, _ in provider.calls] == ["f/large", "f/large"]
    assert [r["flavor"] for r in monitor.records] == ["cost_blind", "cost_blind"]
    assert [r["routing_cost_usd"] for r in monitor.records] == [0.0, 0.0]
    # f/large answers (2000 * 5 + 300 * 15) / 1e6 = 0.0145 at each step, 0.029 for the run
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in monitor.records)
    assert abs(run.cost_usd - 0.029) < 1e-15
    assert run.run_line(True)["routes"] == [{"step": s, "route": r} for s, r in BEST]


def test_a_callable_builds_each_step_s_messages_from_the_earlier_results():
    ex, provider, _ = executor()
    seen = []

    def step_messages(step, results):
        seen.append((step, tuple(result.text for result in results)))
        return [{"role": "user", "content": step + ":" + ",".join(result.text for result in results)}]

    call_workflow(ex, decision(), step_messages)
    assert seen == [("extract", ()), ("check", ("E",))]
    assert [messages[0]["content"] for _, messages in provider.calls] == ["extract:", "check:E"]


def test_a_callable_that_returns_no_list_is_refused_before_that_step_s_select():
    ex, provider, monitor = executor()
    with pytest.raises(ValueError, match="'check'"):
        call_workflow(ex, decision(), lambda step, results: MESSAGES[step] if step == "extract" else "text")
    assert [model for model, _ in provider.calls] == ["f/small"] and len(monitor.records) == 1


def test_a_validator_for_every_step_and_one_per_step():
    ex, _, monitor = executor()
    run = call_workflow(ex, decision(), MESSAGES, validate=lambda text: text in ("E", "C"))
    assert run.failed_step is None and [r["outcome"] for r in monitor.records] == ["ok", "ok"]
    ex, provider, monitor = executor()
    run = call_workflow(ex, decision(), MESSAGES, validate={"check": lambda text: False})
    assert [r["outcome"] for r in monitor.records] == ["ok", "invalid"]
    assert run.failed_step == "check" and isinstance(run.error, AllModelsFailed)


def test_a_failed_step_ends_the_run_and_its_line_can_only_fail():
    script = {"f/small": SCRIPT["f/small"]}   # f/large has no script: a ProviderError
    ex, provider, monitor = executor(script, r=router())
    d = decision("cost_blind")                # BEST: f/large at both steps, so the first step fails
    run = call_workflow(ex, d, MESSAGES)
    assert [model for model, _ in provider.calls] == ["f/large"]
    assert run.failed_step == "extract" and isinstance(run.error, AllModelsFailed)
    assert run.results == () and run.cost_usd == 0.0 and run.routes == BEST
    assert [(r["task"], r["outcome"]) for r in monitor.records] == [("extract", "error")]
    with pytest.raises(ValueError, match="failed at step 'extract'"):
        run.run_line(True)
    stats = calibrate_from_results([run.run_line(False)], workflows=WORKFLOWS)
    assert stats.workflow_runs("intake") == {BEST: (0, 1, 0.0)}


def test_a_later_step_s_failure_keeps_the_earlier_step_s_cost_in_the_run():
    ex, provider, monitor = executor({"f/small": SCRIPT["f/small"]})
    run = call_workflow(ex, decision(), MESSAGES)
    assert run.failed_step == "check" and [result.model for result in run.results] == ["f/small"]
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in monitor.records)
    assert abs(run.cost_usd - 0.00026) < 1e-15
    assert run.error.attempts[0].model == "f/large" and run.error.attempts[0].outcome == "error"


def test_a_step_s_select_refusal_propagates_after_the_first_step_ran():
    ex, provider, monitor = executor()
    long = {"extract": MESSAGES["extract"], "check": [{"role": "user", "content": "x" * 400_004}]}
    with pytest.raises(NoModelClearsBar, match="'f/large'"):
        call_workflow(ex, decision(), long)
    assert [model for model, _ in provider.calls] == ["f/small"] and len(monitor.records) == 1


def bad_route():
    d = decision()
    chosen = dataclasses.replace(d.chosen, routes=(("extract", "f/small"), ("check", "intake/cascade")))
    return dataclasses.replace(d, chosen=chosen)


def not_admitted():
    d = decision()
    [low] = [c for c in d.candidates if c.routes == LOW]
    assert not low.admitted
    return dataclasses.replace(d, chosen=low)


@pytest.mark.parametrize("make, args, kwargs, error, match", [
    (lambda: "intake", (MESSAGES,), {}, ValueError, "WorkflowDecision"),
    (not_admitted, (MESSAGES,), {}, ValueError, "not admitted"),
    (bad_route, (MESSAGES,), {}, ValueError, "'check'.*'intake/cascade'"),
    (decision, (42,), {}, ValueError, "step_messages"),
    (decision, ({"extract": MESSAGES["extract"]},), {}, ValueError, "step_messages"),
    (decision, (dict(MESSAGES, draft=[]),), {}, ValueError, "step_messages"),
    (decision, (dict(MESSAGES, check="text"),), {}, ValueError, "'check'"),
    (decision, (MESSAGES,), {"tags": {"workflow": "x"}}, ValueError, "workflow"),
    (decision, (MESSAGES,), {"tags": {"team": "a", "workflow_run": "x"}}, ValueError, "workflow_run"),
    (decision, (MESSAGES,), {"validate": 42}, ValueError, "validate"),
    (decision, (MESSAGES,), {"validate": {"draft": bool}}, ValueError, "validate"),
    (decision, (MESSAGES,), {"validate": {"check": 42}}, ValueError, "validate"),
])
def test_every_check_runs_before_any_id_select_call_or_record(make, args, kwargs, error, match):
    ex, provider, monitor = executor()
    drawn = []
    ex.id_factory = lambda: drawn.append(1) or "id"
    d = make()
    with pytest.raises(error, match=match):
        call_workflow(ex, d, *args, **kwargs)
    assert (provider.calls, monitor.records, drawn) == ([], [], [])


def test_a_step_that_is_no_task_raises_key_error_before_any_call():
    d = decision()
    ex, provider, monitor = executor(task_map={"extract": Task("extract", bar=0.8)})
    with pytest.raises(KeyError, match="check"):
        call_workflow(ex, d, MESSAGES)
    assert (provider.calls, monitor.records) == ([], [])


def test_a_step_record_is_a_pinned_call_s_but_for_basis_pinned_by_and_tags():
    ex, _, monitor = executor()
    call_workflow(ex, decision(), MESSAGES, tags={"team": "a"})
    pinned_ex, _, pinned_monitor = executor()
    pinned_ex.call("extract", MESSAGES["extract"], tags={"team": "a"}, pin_route="f/small", pinned_by="me",
                   allow_below_bar=True)
    step, pinned = monitor.records[0], dict(pinned_monitor.records[0])
    assert pinned["basis"] == "pinned" and pinned.pop("pinned_by") == "me"
    assert list(step) == list(pinned)
    assert step["tags"] == {"team": "a", "workflow": "intake", "workflow_run": "id0"}
    assert step["basis"] == "workflow"
    for key in set(step) - {"basis", "tags", "call_id"}:
        assert step[key] == pinned[key], key


def test_the_run_is_frozen_with_its_fields_in_order_and_exported_after_workflow_decision():
    run_type = model_routing.WorkflowRun
    assert run_type is model_routing.executor.WorkflowRun
    assert [field.name for field in dataclasses.fields(run_type)] == [
        "workflow", "run_id", "routes", "results", "cost_usd", "failed_step", "error"]
    names = model_routing.__all__
    assert names[names.index("WorkflowDecision") + 1] == "WorkflowRun"
    ex, _, _ = executor()
    run = call_workflow(ex, decision(), MESSAGES)
    assert isinstance(run, run_type)
    with pytest.raises(dataclasses.FrozenInstanceError):
        run.cost_usd = 0.0


def test_design_and_changelog_state_v1_732():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    four = design[design.index("### 4.8 "):design.index("## 5. ")]
    assert four.count("\n- v1.732 running a picked combination (row CHAIN2, its first part): ") == 1
    assert "  - `model_routing.__all__` gains `WorkflowRun`, after `WorkflowDecision`.\n" in four
    seven = design[design.index("## 7. "):design.index("## 8. ")]
    assert seven.count("\n- v1.732 a workflow run (row CHAIN2, 4.8 v1.732): `.call_workflow(decision, step_messages, "
                       "*, tags=None, validate=None) -> WorkflowRun` ") == 1
    assert "  - Tests (tests/test_call_workflow.py): " in seven
    eight = design[design.index("### 8.1 "):design.index("### 8.2 ")]
    assert eight.count("\n- v1.732 a workflow step's records (row CHAIN2, 7 v1.732): ") == 1
    assert "  executor.py     Attempt, CallResult, Executor, AllModelsFailed, WorkflowRun (v1.732, 7)\n" in design
    status = design.splitlines()[2]
    # from v1.733 (row PRICE1e) the v1.732 clause came second, after v1.733's; from v1.737 (row CHAIN2b) it is in
    # CHANGELOG.md alone
    assert "; v1.732, " not in status and "(row CHAIN2);" not in status
    # from v1.734 (row CHAIN2a) v1.734 to v1.730; from v1.735 (row CHAIN2c) v1.735 to v1.731; from v1.736 (row
    # CHAIN2d) v1.736 to v1.732; from v1.737 (row CHAIN2b) v1.737 to v1.733; from v1.738 (row DOC57) v1.738 to v1.734;
    # from v1.739 (row CHAIN3a) v1.739 to v1.735; from v1.740 (row CHAIN3b) v1.740 to v1.736; from v1.741 (row
    # CHAIN3c) v1.741 to v1.737
    # from v1.742 (row CHAIN5) v1.742 to v1.738
    # until v1.750: v1.749 (row CHAIN6c) to v1.745; v1.750 (row DEMO1) to v1.746 until v1.751; from v1.751 (row DOC59a) v1.751 to v1.747; from v1.752 (row DOC59b) v1.752 to v1.748, from v1.753 (row DOC60) v1.753 to v1.749, from v1.754 (row DOC61) v1.754 to v1.750, from v1.755 (row CHAIN7) v1.755 to v1.751 and from v1.756 (row GATE2) v1.756 to v1.752 until v1.757
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.1096", "v1.1095", "v1.1094", "v1.1093", "v1.1092"]
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    [line] = [x for x in changelog.splitlines() if x.startswith("- v1.732 ")]
    assert line.startswith("- v1.732 (2026-11-29): spec, code and tests (3, 4.8, 7, 8.1, row CHAIN2). ")
    for text in (line, status) + tuple(x for x in (four + seven + eight).splitlines() if "v1.732" in x):
        assert text.isascii() and len(text.encode("utf-8")) <= 6_000
