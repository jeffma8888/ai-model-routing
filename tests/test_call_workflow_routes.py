"""DESIGN 7 v1.734 (row CHAIN2a, its first part): a workflow step whose route is a cascade or a procedure.

At v1.732 `Executor.call_workflow` refused a cascade or procedure route before any call, although a
combination may name one (4.8 v1.710). From v1.734 it takes `signals` and `procedures` as `.call` does and
runs such a step as a pinned `.call` runs it, with no fallback, so the run line names that route and
`calibrate --workflows` counts it under the combination that ran. Committed ahead of the code (v1.734 red
commit): the API is read at call time, so each test fails on v1.733 instead of the module failing to import.
"""

import dataclasses
import inspect
import itertools
import math
import re
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetLedger, Cascade, Completion, Executor, FakeProvider,
                           Model, Monitor, Procedure, ProcedureResult, Registry, Router, Task, Workflow,
                           calibrate_from_results)

ROOT = Path(__file__).resolve().parents[1]
TS = "2026-11-29T00:00:00Z"
PRICES = {"f/small": (0.2, 0.6), "f/large": (5.0, 15.0)}
CASCADE = Cascade("f/small", "f/large", "sig")
CASCADE_ID = "f/small>f/large@sig"
WF = Workflow("intake", ["extract", "check"], 0.5)
WORKFLOWS = {"intake": WF}
MESSAGES = {"extract": [{"role": "user", "content": "pull the fields"}],
            "check": [{"role": "user", "content": "check the fields"}]}
# f/small answers (1000 * 0.2 + 100 * 0.6) / 1e6 = 0.00026, f/large (2000 * 5 + 300 * 15) / 1e6 = 0.0145
SCRIPT = {"f/small": lambda messages: Completion("E", 1000, 100),
          "f/large": lambda messages: Completion("C", 2000, 300)}
FIRES = {"sig": lambda text: text == "E"}        # the cheap model's "E" hands the step up
QUIET = {"sig": lambda text: False}


def poll(value, call):
    text = call([{"role": "user", "content": "poll: " + value[-1]["content"]}])
    return ProcedureResult("shaped " + text, tool_calls=2, tool_cost_usd=0.0005)


def crash(value, call):
    raise RuntimeError("the tool is down")


POLL = Procedure("poll", "v1", poll, max_model_calls=1, max_tool_calls=3, model="f/small")
PROC_ID = "proc:poll@v1+f/small"
ROUTES = (("extract", CASCADE_ID), ("check", PROC_ID))


def registry():
    return Registry([Model(m, m.split("/")[1], *PRICES[m], 100_000) for m in PRICES])


def tasks():
    return {"extract": Task("extract", bar=0.8, min_samples=30, cascades=(CASCADE,)),
            "check": Task("check", bar=0.8, min_samples=30)}


def run_rows(routes, successes, cost, n=40):
    return [{"workflow": "intake", "routes": [{"step": s, "route": r} for s, r in routes],
             "correct": i < successes, "cost_usd": cost} for i in range(n)]


def router():
    return Router(registry(), tasks(), calibrate_from_results(run_rows(ROUTES, 40, 0.01), workflows=WORKFLOWS))


def ids():
    counter = itertools.count()
    return lambda: f"id{next(counter)}"


def executor(script=None, ledger=None, r=None):
    monitor = Monitor()
    provider = FakeProvider(dict(SCRIPT if script is None else script))
    ex = Executor(router() if r is None else r, provider, monitor, clock=lambda: 0.0, now=lambda: TS, id_factory=ids(),
                  ledger=ledger)
    return ex, provider, monitor


def decision(routes=None):
    d = router().select_workflow(WF, "cost_effective")
    assert d.chosen.routes == ROUTES and d.chosen.admitted is True
    if routes is None:
        return d
    return dataclasses.replace(d, chosen=dataclasses.replace(d.chosen, routes=routes))


def call_workflow(ex, *args, **kwargs):
    return ex.call_workflow(*args, **kwargs)


def attempts_of(records):
    return [r for r in records if "budget_event" not in r]


# ---- the done-criteria tests ----------------------------------------------------------------

def test_a_cascade_step_that_hands_up_and_a_procedure_step_run_their_routes():
    ex, provider, monitor = executor()
    run = call_workflow(ex, decision(), MESSAGES, signals=FIRES, procedures=[POLL])
    assert [(model, messages) for model, messages in provider.calls] == [
        ("f/small", MESSAGES["extract"]), ("f/large", MESSAGES["extract"]),
        ("f/small", [{"role": "user", "content": "poll: check the fields"}])]
    records = monitor.records
    assert [(r["task"], r["model"], r["attempt"], r["final"], r["outcome"]) for r in records] == [
        ("extract", "f/small", 0, False, "ok"), ("extract", "f/large", 1, True, "ok"),
        ("check", "f/small", 0, False, "ok"), ("check", PROC_ID, 1, True, "ok")]
    assert [(r["cascade"], r["escalated"]) for r in records[:2]] == [(CASCADE_ID, True), (CASCADE_ID, True)]
    assert all("procedure" not in r for r in records[:2])
    assert [(r["procedure"], r["procedure_version"]) for r in records[2:]] == [("poll", "v1"), ("poll", "v1")]
    assert (records[3]["model_calls"], records[3]["tool_calls"], records[3]["tool_cost_usd"]) == (1, 2, 0.0005)
    assert all("cascade" not in r for r in records[2:])
    assert run.run_id == "id0" and [r["call_id"] for r in records] == ["id1", "id1", "id2", "id2"]
    for record in records:
        assert record["basis"] == "workflow" and "pinned_by" not in record
        assert record["tags"] == {"workflow": "intake", "workflow_run": "id0"}
    assert [result.text for result in run.results] == ["C", "shaped E"]
    assert [result.model for result in run.results] == ["f/large", PROC_ID]
    assert [result.decision.basis for result in run.results] == ["workflow", "workflow"]
    assert (run.routes, run.failed_step, run.error) == (ROUTES, None, None)


def test_a_cascade_whose_signal_does_not_fire_runs_its_cheap_model_alone():
    ex, provider, monitor = executor()
    run = call_workflow(ex, decision(), MESSAGES, signals=QUIET, procedures=[POLL])
    assert [model for model, _ in provider.calls] == ["f/small", "f/small"]
    first = monitor.records[0]
    assert (first["model"], first["final"], first["cascade"], first["escalated"]) == (
        "f/small", True, CASCADE_ID, False)
    assert run.results[0].model == "f/small" and run.results[0].text == "E"
    # 0.00026 for the cheap leg, then 0.00026 + 0.0005 for the procedure: 0.00102
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in monitor.records)
    assert abs(run.cost_usd - 0.00102) < 1e-15


def test_each_step_s_records_are_a_pinned_call_s_with_the_same_signals_and_procedures():
    ex, _, monitor = executor()
    call_workflow(ex, decision(), MESSAGES, tags={"team": "a"}, signals=FIRES, procedures=[POLL])
    steps = monitor.records
    pinned = []
    for step, route in ROUTES:
        pinned_ex, _, pinned_monitor = executor()
        pinned_ex.call(step, MESSAGES[step], tags={"team": "a"}, signals=FIRES, procedures=[POLL],
                       pin_route=route, pinned_by="me", allow_below_bar=True)
        pinned += [dict(r) for r in pinned_monitor.records]
    assert len(steps) == len(pinned) == 4
    for step_record, pinned_record in zip(steps, pinned):
        assert pinned_record["basis"] == "pinned" and pinned_record.pop("pinned_by") == "me"
        assert list(step_record) == list(pinned_record)
        assert step_record["tags"] == {"team": "a", "workflow": "intake", "workflow_run": "id0"}
        for key in set(step_record) - {"basis", "tags", "call_id"}:
            assert step_record[key] == pinned_record[key], key


def test_the_run_cost_is_hand_summed_and_its_line_counts_under_the_combination_that_ran():
    ex, _, monitor = executor()
    run = call_workflow(ex, decision(), MESSAGES, signals=FIRES, procedures=[POLL])
    assert [r["cost_usd"] for r in monitor.records] == [pytest.approx(0.00026, abs=1e-15),
                                                        pytest.approx(0.0145, abs=1e-15),
                                                        pytest.approx(0.00026, abs=1e-15), 0.0005]
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in monitor.records)
    # 0.00026 + 0.0145 for the cascade, 0.00026 + 0.0005 for the procedure: 0.01552
    assert abs(run.cost_usd - 0.01552) < 1e-15
    line = run.run_line(True)
    assert line["routes"] == [{"step": "extract", "route": CASCADE_ID}, {"step": "check", "route": PROC_ID}]
    stats = calibrate_from_results([line], workflows=WORKFLOWS)
    assert stats.workflow_runs("intake") == {ROUTES: (1, 1, run.cost_usd)}


def test_a_procedure_step_that_raises_ends_the_run_with_no_fallback():
    crashing = Procedure("poll", "v1", crash, max_model_calls=1, max_tool_calls=3, model="f/small")
    ex, provider, monitor = executor()
    run = call_workflow(ex, decision(), MESSAGES, signals=FIRES, procedures=[crashing])
    assert [model for model, _ in provider.calls] == ["f/small", "f/large"]
    assert [(r["task"], r["model"], r["outcome"]) for r in monitor.records] == [
        ("extract", "f/small", "ok"), ("extract", "f/large", "ok"), ("check", PROC_ID, "error")]
    assert run.failed_step == "check" and isinstance(run.error, AllModelsFailed)
    assert [result.model for result in run.results] == ["f/large"]
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in monitor.records)
    with pytest.raises(ValueError, match="failed at step 'check'"):
        run.run_line(True)
    stats = calibrate_from_results([run.run_line(False)], workflows=WORKFLOWS)
    assert stats.workflow_runs("intake") == {ROUTES: (0, 1, run.cost_usd)}


def test_a_validate_mapping_without_a_step_leaves_that_step_unchecked():
    ex, _, monitor = executor()
    seen = []
    run = call_workflow(ex, decision(), MESSAGES, signals=FIRES, procedures=[POLL],
                        validate={"check": lambda text: seen.append(text) or True})
    assert seen == ["shaped E"] and run.failed_step is None
    assert [r["outcome"] for r in monitor.records] == ["ok", "ok", "ok", "ok"]


def test_a_step_s_budget_records_carry_the_workflow_and_the_run():
    ledger = BudgetLedger([Budget("w", 0.0002, "warn")])
    ex, _, monitor = executor(ledger=ledger)
    run = call_workflow(ex, decision(), MESSAGES, signals=FIRES, procedures=[POLL])
    budget = [r for r in monitor.records if "budget_event" in r]
    assert budget and all(r["budget_event"] == "warn" for r in budget)
    step_ids = {r["call_id"] for r in attempts_of(monitor.records)}
    for record in budget:
        assert record["tags"] == {"workflow": "intake", "workflow_run": run.run_id}
        assert record["call_id"] in step_ids


CLASH = Procedure("clash", "v1", poll, max_model_calls=1, max_tool_calls=3, model="f/small")


@pytest.mark.parametrize("routes, kwargs, match", [
    (None, {"signals": 42, "procedures": [POLL]}, "signals must be None or a mapping"),
    (None, {"signals": FIRES, "procedures": None}, "procedures must be a list or tuple of Procedure"),
    (None, {"signals": FIRES, "procedures": [POLL, 42]}, "procedures must be a list or tuple of Procedure"),
    (None, {"signals": FIRES, "procedures": (POLL, POLL)}, "two procedures have the id"),
    (None, {"procedures": [POLL]}, "'extract'.*'f/small>f/large@sig'.*'sig'"),
    (None, {"signals": {}, "procedures": [POLL]}, "'extract'.*'f/small>f/large@sig'.*'sig'"),
    (None, {"signals": {"sig": 42}, "procedures": [POLL]}, "'extract'.*'f/small>f/large@sig'.*'sig'"),
    (None, {"signals": FIRES, "procedures": ()}, "'check'.*" + re.escape(repr(PROC_ID))),
    ((("extract", "f/small"), ("check", CASCADE_ID)), {"signals": FIRES}, "'check'.*'f/small>f/large@sig'"),
    # the signals and procedures checks come before the route check
    ((("extract", "f/small"), ("check", "x/none")), {"signals": 42}, "signals must be None"),
    ((("extract", "f/small"), ("check", "x/none")), {"procedures": None}, "procedures must be"),
])
def test_each_new_check_runs_before_any_id_select_call_or_record(routes, kwargs, match):
    ex, provider, monitor = executor()
    drawn = []
    ex.id_factory = lambda: drawn.append(1) or "id"
    d = decision(routes)
    with pytest.raises(ValueError, match=match):
        call_workflow(ex, d, MESSAGES, **kwargs)
    assert (provider.calls, monitor.records, drawn) == ([], [], [])


def test_a_procedure_whose_id_is_a_registry_model_is_refused_before_any_id():
    clashing = Registry(list(registry().models) + [Model(CLASH.id, "x", 1.0, 1.0, 100_000)])
    ex, provider, monitor = executor(r=Router(clashing, tasks(), router().stats))
    drawn = []
    ex.id_factory = lambda: drawn.append(1) or "id"
    with pytest.raises(ValueError, match="has the id of a procedure"):
        call_workflow(ex, decision(), MESSAGES, signals=FIRES, procedures=[POLL, CLASH])
    assert (provider.calls, monitor.records, drawn) == ([], [], [])


def test_signals_and_procedures_are_keywords_after_validate():
    params = inspect.signature(Executor.call_workflow).parameters
    # from v1.742 (row CHAIN5) policy and exclude_models follow them
    assert list(params) == ["self", "decision", "step_messages", "tags", "validate", "signals", "procedures",
                            "policy", "exclude_models", "workflow", "deadline_s"]  # v1.748 (row CHAIN6b) adds
    # workflow, v1.896 (row DEADLINE5) deadline_s
    assert [(params[n].kind, params[n].default) for n in ("signals", "procedures")] == [
        (inspect.Parameter.KEYWORD_ONLY, None), (inspect.Parameter.KEYWORD_ONLY, ())]


def test_design_and_changelog_state_v1_734():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    seven = design[design.index("## 7. "):design.index("## 8. ")]
    assert seven.count("\n- v1.734 a cascade or procedure step route (row CHAIN2a, its first part, 7 v1.732): "
                       "`.call_workflow(decision, step_messages, *, tags=None, validate=None, signals=None, "
                       "procedures=())` ") == 1
    assert "  - Tests (tests/test_call_workflow_routes.py): " in seven
    # from v1.735 (row CHAIN2c) both clauses that named the row point to its bullet
    assert seven.count("(from v1.735, below).\n") == 2 and "(row CHAIN2a).\n" not in seven
    four = design[design.index("### 4.8 "):design.index("## 5. ")]
    assert "  - Not in this version: a cascade or procedure step route (from v1.734, 7 v1.734) and a step's " \
           "fallback, with the run line naming the route that answered (from v1.735, 7 v1.735); " in four
    status = design.splitlines()[2]
    # from v1.735 (row CHAIN2c) the v1.734 clause came second, after v1.735's; from v1.739 (row CHAIN3a) it is in
    # CHANGELOG.md alone
    assert "; v1.734, " not in status and "(row CHAIN2a)" not in status
    # until v1.750: v1.749 (row CHAIN6c) to v1.745; v1.750 (row DEMO1) to v1.746 until v1.751; from v1.751 (row DOC59a) v1.751 to v1.747; from v1.752 (row DOC59b) v1.752 to v1.748, from v1.753 (row DOC60) v1.753 to v1.749, from v1.754 (row DOC61) v1.754 to v1.750, from v1.755 (row CHAIN7) v1.755 to v1.751 and from v1.756 (row GATE2) v1.756 to v1.752 until v1.757
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.1073", "v1.1072", "v1.1071", "v1.1070", "v1.1069"]
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    [entry] = [line for line in changelog if line.startswith("- v1.734 ")]  # v1.735 (row CHAIN2c) follows it
    assert entry.startswith("- v1.734 (2026-11-29): spec, code and tests (4.8, 7, row CHAIN2a). ")
    note = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    # from v1.735 (row CHAIN2c) the sentence goes on to a step's fallback, and the change is README's paragraph
    assert note.count(" From v1.734 a step's route may also be a cascade or a procedure, run as "
                      "`Executor.call` runs one, and from v1.735 ") == 1
    for text in [entry, status] + [x for x in seven.splitlines() if "v1.734" in x]:
        assert text.isascii() and len(text.encode("utf-8")) <= 6_000
