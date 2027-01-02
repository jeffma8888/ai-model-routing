"""DESIGN 7 v1.1094 (row JSONV1b, review iter-1073 should-fix 1 to 3): v1.1093's raising-`validate` rule gains the
records made before the raise and a `BudgetExceeded` the caller's own `validate` raises. A procedure entry's model
calls are settled and recorded as they return, and its `validate` runs on the output once the run has ended, so the
closing attempt has no record and its tool cost is never charged; an earlier entry's `invalid` attempt and a
cascade's cheap leg stay recorded; a failed run's `cost_usd` holds none of that step's own attempts; and a
`BudgetExceeded` propagates as the caller's own, `.call`, `.call_delegated` on a model route and `.call_workflow`
setting its `attempts` and `decision` when a route entry's `validate` raises it, `.call_pair`, a hand-off given a
harness and a shadow's own `validate` leaving both. No function, message or output changes.

Row JSONV1c (review iter-1074 nits 2 and 4), tests only, no version: a procedure that makes no model call,
whose raising `validate` leaves no record and nothing spent or held, its tool cost never charged, and the
procedure, `invalid`-first and cascade cases under `warn`, `downgrade` and `refuse` budgets of 10.0, not the
`warn` one alone, each leaving the model calls' cost alone spent and no hold.
"""

import dataclasses
import math

import pytest

from model_routing import (AllModelsFailed, Attempt, Budget, BudgetExceeded, BudgetLedger, Cascade, Completion,
                           Executor,
                           FakeProvider, Model, Monitor, Procedure, ProcedureResult, Registry, Router, Stats, Task,
                           Workflow)
from model_routing.router import RouteDecision

from test_validate_raises_v1_1093 import (CHANGELOG, DESIGN, END, NO_DASH, ONE, PAIR, RAISED, RAISED_IDS,
                                          _all_failed, _harness, _raising, _zero_division)

MESSAGES = [{"role": "user", "content": "hi"}]
STEP_MESSAGES = {"judge": MESSAGES, "draft": MESSAGES}
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
STRONG_ONE = 1000 * 5.0 / 1e6 + 200 * 10.0 / 1e6   # one fiction/strong answer of 1,000 in and 200 out: 0.007
TOOL = 0.25                                         # the procedure's own tool cost
CASCADE = Cascade(CHEAP, STRONG, "sig")
UP = {"sig": lambda text: True}                     # a truthy signal hands the cheap leg up to the strong leg
BUDGETS = ["warn", "downgrade", "refuse"]           # review iter-1074 nit 4: each mode of a budget


def _once(value, handle):
    return ProcedureResult("proc:" + handle([{"role": "user", "content": "q"}]), tool_calls=1, tool_cost_usd=TOOL)


PROC = Procedure("once", "v1", _once, max_model_calls=1, max_tool_calls=1, model=CHEAP)
PROC_ID = "proc:once@v1+" + CHEAP


def _router():
    registry = Registry([Model(id=CHEAP, family="small", price_in=1.0, price_out=2.0, context_window=8000),
                         Model(id=STRONG, family="big", price_in=5.0, price_out=10.0, context_window=8000)])
    tasks = {name: Task(name=name, bar=0.7, min_samples=10, expected_input_tokens=1000, expected_output_tokens=200,
                        cascades=(CASCADE,)) for name in ("judge", "draft")}
    stats = Stats()
    for name in tasks:
        stats.add(name, CHEAP, 90, 100)
        stats.add(name, STRONG, 95, 100)
        stats.add(name, CASCADE.id, 95, 100, escalated=0)
        stats.add(name, f"{CHEAP}+{STRONG}", 95, 100)
    stats.add_workflow_runs("w", (("judge", CHEAP), ("draft", CHEAP)), 40, 40, 0.01 * 40)
    return Router(registry, tasks, stats)


def _executor(mode="warn"):
    calls = []
    provider = FakeProvider({m: (lambda m: lambda _: calls.append(m) or Completion("ok", 1000, 200))(m)
                             for m in (CHEAP, STRONG)})
    monitor = Monitor()
    ledger = None if mode is None else BudgetLedger([Budget("all", 10.0, mode)])
    return Executor(_router(), provider, monitor=monitor, ledger=ledger), calls, monitor, ledger


def _pinned(executor, routes):
    decision = executor.router.select_workflow(Workflow("w", ["judge", "draft"], 0.5))
    return dataclasses.replace(decision, chosen=dataclasses.replace(decision.chosen, routes=routes))


def _seen(make, raised, seen):
    inner = _raising(make, raised)

    def validate(text):
        seen.append(text)
        return inner(text)
    return validate


def _false_then(make, raised):
    seen = []

    def validate(text):
        seen.append(text)
        if len(seen) == 1:
            return False   # the first entry's answer is `invalid`, paid and recorded
        exc = make()
        raised.append(exc)
        raise exc
    return validate


def _outcomes(monitor):
    return [(r["task"], r["model"], r["outcome"]) for r in monitor.records]


# --- a procedure entry: its model calls recorded, its closing attempt and tool cost not ---------------------------

@pytest.mark.parametrize("mode", BUDGETS)
@pytest.mark.parametrize("kind,make", RAISED, ids=RAISED_IDS)
def test_call_on_a_procedure_entry_keeps_the_model_calls_record_and_charges_no_tool_cost(kind, make, mode):
    executor, calls, monitor, ledger = _executor(mode)
    raised, seen = [], []
    with pytest.raises(kind) as excinfo:
        executor.call("judge", MESSAGES, pin_route=PROC_ID, pinned_by="test", allow_below_bar=True,
                      procedures=[PROC], validate=_seen(make, raised, seen))
    assert excinfo.value is raised[0] and seen == ["proc:ok"]   # validate ran once, on the procedure's output
    assert calls == [CHEAP]
    assert _outcomes(monitor) == [("judge", CHEAP, "ok")]       # the handle's model call alone, not final
    assert monitor.records[0]["final"] is False and monitor.records[0]["procedure"] == "once"
    assert not any(r["model"] == PROC_ID for r in monitor.records)   # no closing record
    assert math.isclose(ledger.spent_usd("all"), ONE)            # the model call's cost, not the tool cost
    assert ledger.held_usd("all") == 0.0


@pytest.mark.parametrize("mode", BUDGETS)
def test_the_control_a_procedure_whose_validate_returns_false_closes_and_charges_its_tool_cost(mode):
    executor, calls, monitor, ledger = _executor(mode)
    with pytest.raises(AllModelsFailed):   # review iter-1074 nit 3: the control's own outcome
        executor.call("judge", MESSAGES, pin_route=PROC_ID, pinned_by="test", allow_below_bar=True,
                      procedures=[PROC], validate=lambda text: False)
    assert calls == [CHEAP]
    assert _outcomes(monitor) == [("judge", CHEAP, "ok"), ("judge", PROC_ID, "invalid")]
    assert monitor.records[1]["cost_usd"] == TOOL
    assert math.isclose(ledger.spent_usd("all"), ONE + TOOL) and ledger.held_usd("all") == 0.0


@pytest.mark.parametrize("routes,step,cost", [
    ((("judge", PROC_ID), ("draft", CHEAP)), "judge", 0.0),
    ((("judge", CHEAP), ("draft", PROC_ID)), "draft", ONE),
], ids=["first-step", "second-step"])
@pytest.mark.parametrize("mode", BUDGETS)
def test_call_workflow_on_a_procedure_step_returns_a_run_without_the_model_calls_cost(routes, step, cost, mode):
    executor, calls, monitor, ledger = _executor(mode)
    raised = []
    run = executor.call_workflow(_pinned(executor, routes), STEP_MESSAGES, procedures=[PROC],
                                 validate={step: _raising(_all_failed, raised)})
    assert run.failed_step == step and run.error is raised[0]
    assert math.isclose(run.cost_usd, cost) if cost else run.cost_usd == 0.0   # none of that step's own attempts
    assert calls == [CHEAP] * len(routes[:[s for s, _ in routes].index(step) + 1])
    assert _outcomes(monitor)[-1] == (step, CHEAP, "ok") and not any(r["model"] == PROC_ID for r in monitor.records)
    assert math.isclose(ledger.spent_usd("all"), ONE * len(calls))   # the step's model call kept spent, no tool cost
    assert ledger.held_usd("all") == 0.0


# --- an earlier entry's `invalid` attempt and a cascade's cheap leg stay recorded --------------------------------

@pytest.mark.parametrize("mode", BUDGETS)
@pytest.mark.parametrize("kind,make", RAISED, ids=RAISED_IDS)
def test_call_after_an_invalid_first_entry_keeps_its_record(kind, make, mode):
    executor, calls, monitor, ledger = _executor(mode)
    raised = []
    with pytest.raises(kind) as excinfo:
        executor.call("judge", MESSAGES, validate=_false_then(make, raised))
    assert excinfo.value is raised[0]
    assert calls == [CHEAP, STRONG] and _outcomes(monitor) == [("judge", CHEAP, "invalid")]
    assert math.isclose(ledger.spent_usd("all"), ONE + STRONG_ONE) and ledger.held_usd("all") == 0.0


@pytest.mark.parametrize("step,cost,records", [
    ("judge", 0.0, [("judge", CHEAP, "invalid")]),
    ("draft", ONE, [("judge", CHEAP, "ok"), ("draft", CHEAP, "invalid")]),
], ids=["first-step", "second-step"])
@pytest.mark.parametrize("mode", BUDGETS)
def test_call_workflow_leaves_the_steps_own_invalid_attempt_out_of_the_runs_cost(step, cost, records, mode):
    executor, calls, monitor, ledger = _executor(mode)
    raised = []
    decision = executor.router.select_workflow(Workflow("w", ["judge", "draft"], 0.5))
    run = executor.call_workflow(decision, STEP_MESSAGES, validate={step: _false_then(_all_failed, raised)})
    assert run.failed_step == step and run.error is raised[0]
    assert math.isclose(run.cost_usd, cost) if cost else run.cost_usd == 0.0
    assert _outcomes(monitor) == records   # the step's `invalid` attempt is recorded, yet not in the run's cost
    assert math.isclose(ledger.spent_usd("all"), cost + ONE + STRONG_ONE) and ledger.held_usd("all") == 0.0


@pytest.mark.parametrize("mode", BUDGETS)
@pytest.mark.parametrize("kind,make", RAISED, ids=RAISED_IDS)
def test_call_on_a_cascade_whose_strong_legs_validate_raises_keeps_the_cheap_legs_record(kind, make, mode):
    executor, calls, monitor, ledger = _executor(mode)
    raised = []
    with pytest.raises(kind) as excinfo:
        executor.call("judge", MESSAGES, pin_route=CASCADE.id, pinned_by="test", signals=UP,
                      validate=_raising(make, raised))
    assert excinfo.value is raised[0]
    assert calls == [CHEAP, STRONG] and _outcomes(monitor) == [("judge", CHEAP, "ok")]
    assert monitor.records[0]["final"] is False
    assert math.isclose(ledger.spent_usd("all"), ONE + STRONG_ONE) and ledger.held_usd("all") == 0.0


@pytest.mark.parametrize("mode", BUDGETS)
def test_call_workflow_on_a_cascade_step_leaves_the_cheap_leg_out_of_the_runs_cost(mode):
    executor, calls, monitor, ledger = _executor(mode)
    raised = []
    run = executor.call_workflow(_pinned(executor, (("judge", CASCADE.id), ("draft", CHEAP))), STEP_MESSAGES,
                                 signals=UP, validate={"judge": _raising(_all_failed, raised)})
    assert run.failed_step == "judge" and run.error is raised[0] and run.cost_usd == 0.0
    assert calls == [CHEAP, STRONG] and _outcomes(monitor) == [("judge", CHEAP, "ok")]
    assert math.isclose(ledger.spent_usd("all"), ONE + STRONG_ONE) and ledger.held_usd("all") == 0.0


# --- a procedure entry that makes no model call: no record at all, nothing spent (review iter-1074 nit 2) ------------

def _none(value, handle):
    return ProcedureResult("proc:none", tool_calls=1, tool_cost_usd=TOOL)


NONE = Procedure("none", "v1", _none, max_model_calls=0, max_tool_calls=1)
NONE_ID = "proc:none@v1"


@pytest.mark.parametrize("mode", BUDGETS)
@pytest.mark.parametrize("kind,make", RAISED, ids=RAISED_IDS)
def test_call_on_a_procedure_with_no_model_call_leaves_no_record_and_spends_nothing(kind, make, mode):
    executor, calls, monitor, ledger = _executor(mode)
    raised, seen = [], []
    with pytest.raises(kind) as excinfo:
        executor.call("judge", MESSAGES, pin_route=NONE_ID, pinned_by="test", allow_below_bar=True,
                      procedures=[NONE], validate=_seen(make, raised, seen))
    assert NONE.id == NONE_ID and excinfo.value is raised[0] and seen == ["proc:none"]
    assert calls == [] and monitor.records == []   # no model call and no closing record
    assert ledger.spent_usd("all") == 0.0 and ledger.held_usd("all") == 0.0   # the tool cost never charged


@pytest.mark.parametrize("mode", BUDGETS)
def test_the_control_a_procedure_with_no_model_call_whose_validate_returns_false_charges_its_tool_cost(mode):
    executor, calls, monitor, ledger = _executor(mode)
    with pytest.raises(AllModelsFailed):
        executor.call("judge", MESSAGES, pin_route=NONE_ID, pinned_by="test", allow_below_bar=True,
                      procedures=[NONE], validate=lambda text: False)
    assert calls == [] and _outcomes(monitor) == [("judge", NONE_ID, "invalid")]
    assert monitor.records[0]["cost_usd"] == TOOL and monitor.records[0]["final"] is True
    assert ledger.spent_usd("all") == TOOL and ledger.held_usd("all") == 0.0


@pytest.mark.parametrize("mode", BUDGETS)
@pytest.mark.parametrize("routes,step,cost", [
    ((("judge", NONE_ID), ("draft", CHEAP)), "judge", 0.0),
    ((("judge", CHEAP), ("draft", NONE_ID)), "draft", ONE),
], ids=["first-step", "second-step"])
def test_call_workflow_on_a_procedure_step_with_no_model_call_holds_nothing_of_it(routes, step, cost, mode):
    executor, calls, monitor, ledger = _executor(mode)
    raised = []
    run = executor.call_workflow(_pinned(executor, routes), STEP_MESSAGES, procedures=[NONE],
                                 validate={step: _raising(_all_failed, raised)})
    assert run.failed_step == step and run.error is raised[0]
    assert math.isclose(run.cost_usd, cost) if cost else run.cost_usd == 0.0   # the earlier step's alone
    first = step == "judge"
    assert calls == ([] if first else [CHEAP])
    assert _outcomes(monitor) == ([] if first else [("judge", CHEAP, "ok")])   # nothing of the failed step
    assert math.isclose(ledger.spent_usd("all"), cost) if cost else ledger.spent_usd("all") == 0.0
    assert ledger.held_usd("all") == 0.0


# --- a `BudgetExceeded` the caller's validate raises ----------------------------------------------------------------

MODES = [None, "warn", "downgrade", "refuse"]


def _foreign(raised):
    def validate(text):
        exc = BudgetExceeded(Budget("other", 1.0, "refuse"), 0.0, 0.0, 0.0, "x/y")
        exc.attempts, exc.decision = ("set by the caller",), "set by the caller"
        raised.append(exc)
        raise exc
    return validate


def _foreign_after_false(raised):
    seen = []
    inner = _foreign(raised)

    def validate(text):
        seen.append(text)
        return False if len(seen) == 1 else inner(text)
    return validate


@pytest.mark.parametrize("mode", MODES)
def test_call_lets_it_out_with_its_attempts_and_decision_set(mode):
    executor, calls, monitor, ledger = _executor(mode)
    raised = []
    with pytest.raises(BudgetExceeded) as excinfo:
        executor.call("judge", MESSAGES, validate=_foreign(raised))
    exc = excinfo.value
    assert exc is raised[0] and exc.budget.name == "other"
    assert calls == [CHEAP] and monitor.records == []   # no move along the route, even under a downgrade budget
    assert exc.attempts == () and isinstance(exc.decision, RouteDecision)
    assert (exc.decision.task, exc.decision.primary, exc.decision.fallbacks) == ("judge", CHEAP, (STRONG,))


@pytest.mark.parametrize("mode", MODES)
def test_call_sets_its_attempts_to_the_attempts_before_it(mode):
    executor, calls, monitor, ledger = _executor(mode)
    raised = []
    with pytest.raises(BudgetExceeded) as excinfo:
        executor.call("judge", MESSAGES, validate=_foreign_after_false(raised))
    exc = excinfo.value
    assert exc is raised[0] and calls == [CHEAP, STRONG]
    assert [(a.model, a.outcome) for a in exc.attempts] == [(CHEAP, "invalid")] and isinstance(exc.attempts[0], Attempt)
    assert _outcomes(monitor) == [("judge", CHEAP, "invalid")] and exc.decision.primary == CHEAP


@pytest.mark.parametrize("mode", MODES)
def test_call_delegated_on_a_model_route_sets_them_too(mode):
    executor, calls, monitor, ledger = _executor(mode)
    decision = executor.router.decide_delegation("judge", STRONG, context_tokens=100, brief_tokens=10,
                                                 result_tokens=10)
    assert decision.mode == "delegate"
    raised = []
    with pytest.raises(BudgetExceeded) as excinfo:
        executor.call_delegated(decision, MESSAGES, validate=_foreign(raised))
    exc = excinfo.value
    assert exc is raised[0] and calls == [CHEAP] and monitor.records == []
    assert exc.attempts == () and exc.decision is decision.route


@pytest.mark.parametrize("mode", MODES)
def test_call_workflow_lets_it_out_with_the_steps_route(mode):
    executor, calls, monitor, ledger = _executor(mode)
    decision = executor.router.select_workflow(Workflow("w", ["judge", "draft"], 0.5))
    raised = []
    with pytest.raises(BudgetExceeded) as excinfo:
        executor.call_workflow(decision, STEP_MESSAGES, validate={"draft": _foreign(raised)})
    exc = excinfo.value
    assert exc is raised[0] and calls == [CHEAP, CHEAP]   # raised, not returned as a failed run
    assert _outcomes(monitor) == [("judge", CHEAP, "ok")]
    assert exc.attempts == () and isinstance(exc.decision, RouteDecision) and exc.decision.task == "draft"


@pytest.mark.parametrize("mode", MODES)
def test_call_pair_and_a_hand_off_given_a_harness_leave_them_as_the_caller_set_them(mode):
    executor, calls, monitor, ledger = _executor(mode)
    raised, runs = [], []
    with pytest.raises(BudgetExceeded) as excinfo:
        executor.call_pair("judge", [CHEAP], [STRONG], MESSAGES, _harness(runs), validate=_foreign(raised))
    assert excinfo.value is raised[0]
    decision = executor.router.decide_delegation("judge", STRONG, context_tokens=100, brief_tokens=10,
                                                 result_tokens=10, delegate_roots=[CHEAP], delegate_leaves=[STRONG])
    assert decision.mode == "delegate" and decision.route.primary == f"{CHEAP}+{STRONG}"
    with pytest.raises(BudgetExceeded) as second:
        executor.call_delegated(decision, MESSAGES, validate=_foreign(raised), harness=_harness(runs))
    assert second.value is raised[1]
    for exc in raised:
        assert exc.attempts == ("set by the caller",) and exc.decision == "set by the caller"
    assert runs == [(CHEAP, STRONG)] * 2 and calls == [] and monitor.records == []
    if ledger is not None:
        assert math.isclose(ledger.spent_usd("all"), 2 * PAIR)


@pytest.mark.parametrize("mode", [None, "warn"])
def test_a_shadows_own_validate_leaves_them_as_the_caller_set_them(mode):
    # review iter-1074 should-fix 1: with no shadow_runner `.call` runs the shadow's `validate` after its routed
    # answer, outside the handler that sets them (the shadow's rule)
    executor, calls, monitor, ledger = _executor(mode)
    executor.router.tasks["judge"] = dataclasses.replace(executor.router.tasks["judge"], shadow_rate=1.0,
                                                         shadow_route=STRONG)
    raised, seen = [], []
    inner = _foreign(raised)

    def validate(text):
        seen.append(text)
        return True if len(seen) == 1 else inner(text)   # the routed answer passes, the shadow's raises

    with pytest.raises(BudgetExceeded) as excinfo:
        executor.call("judge", MESSAGES, validate=validate)
    exc = excinfo.value
    assert exc is raised[0] and exc.attempts == ("set by the caller",) and exc.decision == "set by the caller"
    assert calls == [CHEAP, STRONG] and _outcomes(monitor) == [("judge", CHEAP, "ok")]   # the routed record alone
    if ledger is not None:
        assert math.isclose(ledger.spent_usd("all"), ONE + STRONG_ONE)

# --- .call_delegated given a harness --------------------------------------------------------------------------------

@pytest.mark.parametrize("kind,make", RAISED, ids=RAISED_IDS)
def test_call_delegated_given_a_harness_lets_it_out_with_no_record(kind, make):
    executor, calls, monitor, ledger = _executor()
    decision = executor.router.decide_delegation("judge", STRONG, context_tokens=100, brief_tokens=10,
                                                 result_tokens=10, delegate_roots=[CHEAP], delegate_leaves=[STRONG])
    raised, runs = [], []
    with pytest.raises(kind) as excinfo:
        executor.call_delegated(decision, MESSAGES, validate=_raising(make, raised), harness=_harness(runs))
    assert excinfo.value is raised[0] and len(raised) == 1
    assert runs == [(CHEAP, STRONG)] and calls == [] and monitor.records == []
    assert math.isclose(ledger.spent_usd("all"), PAIR)


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

def _design():
    return DESIGN.read_text(encoding="utf-8")


def _rule():
    lines = _design().split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1092 each key checked when the helper is called ")]
    return lines[at + 2], lines[at + 6]


def test_the_rule_names_the_records_before_the_raise_and_a_budget_exceeded():
    rule, _ = _rule()
    assert rule.startswith("    - The rule: ")
    first = rule.index("A caller's own `validate` that raises after a paid provider call or harness run propagates ")
    added = rule.index("The records made before it stay: ")
    workflow = rule.index("It propagates from `.call_workflow` too, ")
    assert first < added < workflow
    assert ("The records made before it stay: an earlier route entry's `invalid` attempt, a cascade's cheap leg when "
            "the strong leg's `validate` raises, and each model call of a procedure entry's handle, settled and "
            "recorded as it returns, since a procedure's `validate` runs on its output once its run has ended, so "
            "that entry's closing attempt under the procedure's ID has no record and its tool cost is never charged, "
            "a budget keeping the model calls' cost alone spent. ") in rule
    assert ("A `BudgetExceeded` it raises propagates as the caller's own, never read as a downgrade refusal of the "
            "call's, and, when a route entry's `validate` raises it, `.call`, `.call_delegated` on a model route and "
            "`.call_workflow` set its `attempts` to the call's attempts before it and its `decision` to the route the "
            "call ran (a step's own in a run), as they set them on a refusal of the call's own (v1.595), while "
            "`.call_pair`, a hand-off given a harness and a shadow's own run of `validate`, which `.call` makes after "
            "its routed answer when it has no `shadow_runner` (the shadow's rule), leave both as the caller set them "
            "(from v1.1094, row JSONV1b, review iter-1073 should-fix 1 and 3, and review iter-1074 should-fix 1 for "
            "the shadow). It propagates from `.call_workflow` too, ") in rule
    assert ("and its `cost_usd` sums the earlier steps' attempts and those the exception holds, so none of that "
            "step's own, the paid attempt or one recorded before it (restated at v1.1094, row JSONV1b, review "
            "iter-1073 should-fix 2, where it said \"so not the paid attempt's\"), which a budget keeps spent "
            "(restated at v1.1093, ") in rule


def test_the_marks_and_the_line_bounds():
    rule, _ = _rule()
    assert rule.count("restated at v1.") == 2 and rule.count("(from v1.1094, ") == 1
    assert rule.count("so not the paid attempt's") == 1   # only inside the v1.1094 mark's quote
    assert len(rule.encode("utf-8")) <= 6000 and rule.isascii() and not any(d in rule for d in NO_DASH)


def test_the_tests_item_names_this_file():
    _, tests = _rule()
    assert tests.startswith("    - Tests (tests/test_json_validator_keys_v1_1092.py): ")
    assert tests.count(" From v1.1093 (row JSONV1a, review iter-1072 should-fix 3), ") == 1
    assert tests.endswith(" From v1.1094 (row JSONV1b, review iter-1073 should-fix 1 to 3), "
                          "tests/test_validate_raises_restated_v1_1094.py: a `validate` raising on a procedure entry's "
                          "output, after an earlier entry's `invalid` attempt and on a cascade's strong leg, through "
                          "`.call` and `.call_workflow`, each with its provider calls, records, a budget's spent and "
                          "the run's `cost_usd`; a `BudgetExceeded` it raises through each entry point under each "
                          "budget mode and from a shadow's run, the same object with its `attempts` and `decision`; "
                          "`.call_delegated` given a harness; the sentences and their marks, the CHANGELOG line and "
                          "the Status line.")
    assert len(tests.encode("utf-8")) <= 6000 and tests.isascii()


def test_the_changelog_holds_v1_1094_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1094_and_the_status_line_leads_with_it until v1.1095 (row STKEY1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1094_and_its_clause_comes_second_in_the_status_line until v1.1098 (row CAL3c),
    # whose clause made v1.1094's the line's last, and
    # test_the_changelog_holds_v1_1094_and_its_clause_ends_the_status_line until v1.1099 (row FAMEX1),
    # whose clause pushed v1.1094's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-111].startswith("- v1.1094 (2026-12-23): docs and tests (7, row JSONV1b, review iter-1073 "
                               "should-fix 1 to 3). ")
    assert line[-111].endswith(" No function, message or output changes.")
    assert line[-112].startswith("- v1.1093 (2026-12-23): ")
    assert line[-110].startswith("- v1.1095 (2026-12-23): ")  # from v1.1095 (row STKEY1)
    assert line[-109].startswith("- v1.1096 (2026-12-23): ")  # from v1.1096 (row EXEC3b)
    assert line[-108].startswith("- v1.1097 (2026-12-23): ")  # from v1.1097 (row MSG1d)
    assert line[-107].startswith("- v1.1098 (2026-12-23): ")  # from v1.1098 (row CAL3c)
    assert line[-106].startswith("- v1.1099 (2026-12-23): ")  # from v1.1099 (row FAMEX1)
    assert line[-105].startswith("- v1.1100 (2026-12-23): ")  # from v1.1100 (row FAM1)
    assert line[-104].startswith("- v1.1101 (2026-12-23): ")  # from v1.1101 (row CAL3d)
    assert line[-103].startswith("- v1.1102 (2026-12-23): ")  # from v1.1102 (row STKEY1a)
    assert line[-102].startswith("- v1.1103 (2026-12-24): ")  # from v1.1103 (row HEALTH3)
    assert line[-101].startswith("- v1.1104 (2026-12-24): ")  # from v1.1104 (row HEALTH3c)
    assert line[-100].startswith("- v1.1105 (2026-12-24): ")  # from v1.1105 (row HEALTH3d)
    assert line[-99].startswith("- v1.1106 (2026-12-24): ")  # from v1.1106 (row TASKN1)
    assert line[-98].startswith("- v1.1107 (2026-12-24): ")  # from v1.1107 (row CI38a)
    assert line[-97].startswith("- v1.1108 (2026-12-25): ")  # from v1.1108 (row BUD1)
    assert line[-96].startswith("- v1.1109 (2026-12-25): ")  # from v1.1109 (row BUD2)
    assert line[-95].startswith("- v1.1110 (2026-12-25): ")  # from v1.1110 (row TASKN2)
    assert line[-94].startswith("- v1.1111 (2026-12-25): ")  # from v1.1111 (row TASKN3)
    assert line[-93].startswith("- v1.1112 (2026-12-25): ")  # from v1.1112 (row TASKN2a)
    assert line[-92].startswith("- v1.1113 (2026-12-25): ")  # from v1.1113 (row HEALTH3f)
    assert line[-91].startswith("- v1.1114 (2026-12-25): ")  # from v1.1114 (row SLICE1)
    assert line[-90].startswith("- v1.1115 (2026-12-25): ")  # from v1.1115 (row SLICE2)
    assert line[-89].startswith("- v1.1116 (2026-12-25): ")  # from v1.1116 (row CI38c)
    assert line[-88].startswith("- v1.1117 (2026-12-25): ")  # from v1.1117 (row SLICE3)
    assert line[-87].startswith("- v1.1118 (2026-12-25): ")  # from v1.1118 (row SLICE4)
    assert line[-86].startswith("- v1.1119 (2026-12-25): ")  # from v1.1119 (row SCOPE2)
    assert line[-85].startswith("- v1.1120 (2026-12-25): ")  # from v1.1120 (row HEALTH4)
    assert line[-84].startswith("- v1.1121 (2026-12-25): ")  # from v1.1121 (row FAM1b)
    assert line[-83].startswith("- v1.1122 (2026-12-25): ")  # from v1.1122 (row POL3)
    assert line[-82].startswith("- v1.1123 (2026-12-25): ")  # from v1.1123 (row SHADOW1)
    assert line[-81].startswith("- v1.1124 (2026-12-25): ")  # from v1.1124 (row WF1)
    assert line[-80].startswith("- v1.1125 (2026-12-25): ")  # from v1.1125 (row PRIOR2)
    assert line[-79].startswith("- v1.1126 (2026-12-26): ")  # from v1.1126 (row PRIOR1)
    assert line[-78].startswith("- v1.1127 (2026-12-26): ")  # from v1.1127 (row CASC1)
    assert line[-77].startswith("- v1.1128 (2026-12-26): ")  # from v1.1128 (row SCOPE3)
    assert line[-76].startswith("- v1.1129 (2026-12-26): ")  # from v1.1129 (row CI38d)
    assert line[-75].startswith("- v1.1130 (2026-12-26): ")  # from v1.1130 (row CI38e)
    assert line[-74].startswith("- v1.1131 (2026-12-26): ")  # from v1.1131 (row BUD3)
    assert line[-73].startswith("- v1.1132 (2026-12-26): ")  # from v1.1132 (row STKEY2)
    assert line[-72].startswith("- v1.1133 (2026-12-26): ")  # from v1.1133 (row STKEY3)
    assert line[-71].startswith("- v1.1134 (2026-12-26): ")  # from v1.1134 (row BUD4)
    assert line[-70].startswith("- v1.1135 (2026-12-26): ")  # from v1.1135 (row TASK3)
    assert line[-69].startswith("- v1.1136 (2026-12-26): ")  # from v1.1136 (row TASK4)
    assert line[-68].startswith("- v1.1137 (2026-12-26): ")  # from v1.1137 (row JSON6)
    assert line[-67].startswith("- v1.1138 (2026-12-26): ")  # from v1.1138 (row BUDF1)
    assert line[-66].startswith("- v1.1139 (2026-12-26): ")  # from v1.1139 (row ITEMS1)
    assert line[-65].startswith("- v1.1140 (2026-12-26): ")  # from v1.1140 (row REPBY1)
    assert line[-64].startswith("- v1.1141 (2026-12-26): ")  # from v1.1141 (row CI38f)
    assert line[-63].startswith("- v1.1142 (2026-12-26): ")  # from v1.1142 (row CI38g)
    assert line[-62].startswith("- v1.1143 (2026-12-27): ")  # from v1.1143 (row OUTC1)
    assert line[-61].startswith("- v1.1144 (2026-12-27): ")  # from v1.1144 (row EST1)
    assert line[-60].startswith("- v1.1145 (2026-12-27): ")  # from v1.1145 (row EST1a)
    assert line[-59].startswith("- v1.1146 (2026-12-27): ")  # from v1.1146 (row SPLIT1)
    assert line[-58].startswith("- v1.1147 (2026-12-27): ")  # from v1.1147 (row CI38h)
    assert line[-57].startswith("- v1.1148 (2026-12-27): ")  # from v1.1148 (row CI38i)
    assert line[-56].startswith("- v1.1149 (2026-12-27): ")  # from v1.1149 (row SPLIT1a)
    assert line[-55].startswith("- v1.1150 (2026-12-27): ")  # from v1.1150 (row TASK5)
    assert line[-54].startswith("- v1.1151 (2026-12-28): ")  # from v1.1151 (row TASK5a)
    assert line[-53].startswith("- v1.1152 (2026-12-29): ")  # from v1.1152 (row RW2)
    assert line[-52].startswith("- v1.1153 (2026-12-29): ")  # from v1.1153 (row RW2a)
    assert line[-51].startswith("- v1.1154 (2026-12-29): ")  # from v1.1154 (row RW2b)
    assert line[-50].startswith("- v1.1155 (2026-12-29): ")  # from v1.1155 (row TIER1)
    assert line[-49].startswith("- v1.1156 (2026-12-29): ")  # from v1.1156 (row TASKTOK1)
    assert line[-48].startswith("- v1.1157 (2026-12-29): ")  # from v1.1157 (row DELEV1)
    assert line[-47].startswith("- v1.1158 (2026-12-29): ")  # from v1.1158 (row WIL1)
    assert line[-46].startswith("- v1.1159 (2026-12-29): ")  # from v1.1159 (row OUTC2)
    assert line[-45].startswith("- v1.1160 (2026-12-29): ")  # from v1.1160 (row EVTOK1)
    assert line[-44].startswith("- v1.1161 (2026-12-29): ")  # from v1.1161 (row STCNT1)
    assert line[-43].startswith("- v1.1162 (2026-12-29): ")  # from v1.1162 (row STCNT2)
    assert line[-42].startswith("- v1.1163 (2026-12-29): ")  # from v1.1163 (row STCNT3)
    assert line[-41].startswith("- v1.1164 (2026-12-29): ")  # from v1.1164 (row STTOK1)
    assert line[-40].startswith("- v1.1165 (2026-12-29): ")  # from v1.1165 (row STTOK2)
    assert line[-39].startswith("- v1.1166 (2026-12-29): ")  # from v1.1166 (row CALTOK1)
    assert line[-38].startswith("- v1.1167 (2026-12-29): ")  # from v1.1167 (row DELOVF1)
    assert line[-37].startswith("- v1.1168 (2026-12-29): ")  # from v1.1168 (row BRFST1)
    assert line[-36].startswith("- v1.1169 (2026-12-29): ")  # from v1.1169 (row PRTDIG1)
    assert line[-35].startswith("- v1.1170 (2026-12-30): ")  # from v1.1170 (row WFOVF1)
    assert line[-34].startswith("- v1.1171 (2026-12-30): ")  # from v1.1171 (row PROCOVF1)
    assert line[-33].startswith("- v1.1172 (2026-12-30): ")  # from v1.1172 (row DELOVF2)
    assert line[-32].startswith("- v1.1173 (2026-12-30): ")  # from v1.1173 (row DELOVF3)
    assert line[-31].startswith("- v1.1174 (2026-12-30): ")  # from v1.1174 (row DELOVF4)
    assert line[-30].startswith("- v1.1175 (2026-12-30): ")  # from v1.1175 (row PAIRC1)
    assert line[-29].startswith("- v1.1176 (2026-12-30): ")  # from v1.1176 (row EST2)
    assert line[-28].startswith("- v1.1177 (2026-12-30): ")  # from v1.1177 (row OVF1)
    assert line[-27].startswith("- v1.1178 (2026-12-30): ")  # from v1.1178 (row SHOWN2)
    assert line[-26].startswith("- v1.1179 (2026-12-31): ")  # from v1.1179 (row SHOWN3)
    assert line[-25].startswith("- v1.1180 (2026-12-31): ")  # from v1.1180 (row SHOWN4)
    assert line[-24].startswith("- v1.1181 (2026-12-31): ")  # from v1.1181 (row SHOWN11)
    assert line[-23].startswith("- v1.1182 (2026-12-31): ")  # from v1.1182 (row SHOWN12)
    assert line[-22].startswith("- v1.1183 (2026-12-31): ")  # from v1.1183 (row SHOWN13)
    assert line[-21].startswith("- v1.1184 (2026-12-31): ")  # from v1.1184 (row RW3)
    assert line[-20].startswith("- v1.1185 (2026-12-31): ")  # from v1.1185 (row COMPTOK1)
    assert line[-19].startswith("- v1.1186 (2026-12-31): ")  # from v1.1186 (row PAIRTOK1)
    assert line[-18].startswith("- v1.1187 (2026-12-31): ")  # from v1.1187 (row COMPTOK2)
    assert line[-17].startswith("- v1.1188 (2027-01-01): ")  # from v1.1188 (row PAIRTOK4)
    assert line[-16].startswith("- v1.1189 (2027-01-01): ")  # from v1.1189 (row PROV1)
    assert line[-15].startswith("- v1.1190 (2027-01-01): ")  # from v1.1190 (row IDX1)
    assert line[-14].startswith("- v1.1191 (2027-01-01): ")  # from v1.1191 (row IDX2)
    assert line[-13].startswith("- v1.1192 (2027-01-01): ")  # from v1.1192 (row IDX3)
    assert line[-12].startswith("- v1.1193 (2027-01-01): ")  # from v1.1193 (row REG2)
    assert line[-11].startswith("- v1.1194 (2027-01-01): ")  # from v1.1194 (row EXCL2)
    assert line[-10].startswith("- v1.1195 (2027-01-01): ")  # from v1.1195 (row RL1)
    assert line[-9].startswith("- v1.1196 (2027-01-01): ")  # from v1.1196 (row WFSTEP1)
    assert line[-8].startswith("- v1.1197 (2027-01-01): ")  # from v1.1197 (row PROMEX1)
    assert line[-7].startswith("- v1.1198 (2027-01-02): ")  # from v1.1198 (row PROMCOMB1)
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")  # from v1.1199 (row RL2)
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert line[-111].isascii() and not any(d in line[-111] for d in NO_DASH) and len(line[-111].encode("utf-8")) <= 600
    assert " bytes" not in line[-111]  # a CHANGELOG line holds no byte count (15 v1.361)
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row STKEY1); v1.1094, " not in status  # from v1.1099 (row FAMEX1), whose clause pushed v1.1094's off
    assert "its tests pin each (row JSONV1b)" not in status  # from v1.1099 (row FAMEX1)
    assert status.endswith("(row STATSKEY1)" + END) and "(row EXEC3)" not in status and "; v1.1089, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1090, " not in status and "(row EXEC3a)" not in status  # from v1.1095 (row STKEY1)
    assert "; v1.1091, " not in status and "(row EXCL1)" not in status  # from v1.1096 (row EXEC3b)
    assert "; v1.1092, " not in status and "(row JSONV1)" not in status  # from v1.1097 (row MSG1d)
    assert "; v1.1093, " not in status and "(row JSONV1a)" not in status  # from v1.1098 (row CAL3c)
    assert "; v1.1094, " not in status and "(row JSONV1b)" not in status  # from v1.1099 (row FAMEX1)
    assert "; v1.1095, " not in status and "(row STKEY1)" not in status  # from v1.1100 (row FAM1)
    assert "; v1.1096, " not in status and "(row EXEC3b)" not in status  # from v1.1101 (row CAL3d)
    assert "; v1.1097, " not in status and "(row MSG1d)" not in status  # from v1.1102 (row STKEY1a)
    assert "; v1.1098, " not in status and "(row CAL3c)" not in status  # from v1.1103 (row HEALTH3)
    assert "; v1.1099, " not in status and "(row FAMEX1)" not in status  # from v1.1104 (row HEALTH3c)
    assert "; v1.1100, " not in status and "(row FAM1)" not in status  # from v1.1105 (row HEALTH3d)
    assert "; v1.1101, " not in status and "(row CAL3d)" not in status  # from v1.1106 (row TASKN1)
    assert "; v1.1102, " not in status and "(row STKEY1a)" not in status  # from v1.1107 (row CI38a)
    assert "; v1.1103, " not in status and "(row HEALTH3)" not in status  # from v1.1108 (row BUD1)
    assert "; v1.1104, " not in status and "(row HEALTH3c)" not in status  # from v1.1109 (row BUD2)
    assert "; v1.1105, " not in status and "(row HEALTH3d)" not in status  # from v1.1110 (row TASKN2)
    assert "; v1.1106, " not in status and "(row TASKN1)" not in status  # from v1.1111 (row TASKN3)
    assert "; v1.1107, " not in status and "(row CI38a)" not in status  # from v1.1112 (row TASKN2a)
    assert "; v1.1108, " not in status and "(row BUD1)" not in status  # from v1.1113 (row HEALTH3f)
    assert "; v1.1109, " not in status and "(row BUD2)" not in status  # from v1.1114 (row SLICE1)
    assert "; v1.1110, " not in status and "(row TASKN2)" not in status  # from v1.1115 (row SLICE2)
    assert "; v1.1111, " not in status and "(row TASKN3)" not in status  # from v1.1116 (row CI38c)
    assert "; v1.1112, " not in status and "(row TASKN2a)" not in status  # from v1.1117 (row SLICE3)
    assert "; v1.1113, " not in status and "(row HEALTH3f)" not in status  # from v1.1118 (row SLICE4)
    assert "; v1.1114, " not in status and "(row SLICE1)" not in status  # from v1.1119 (row SCOPE2)
    assert "; v1.1115, " not in status and "(row SLICE2)" not in status  # from v1.1120 (row HEALTH4)
    assert "; v1.1116, " not in status and "(row CI38c)" not in status  # from v1.1121 (row FAM1b)
    assert "; v1.1117, " not in status and "(row SLICE3)" not in status  # from v1.1122 (row POL3)
    assert "; v1.1118, " not in status and "(row SLICE4)" not in status  # from v1.1123 (row SHADOW1)
    assert "; v1.1119, " not in status and "(row SCOPE2)" not in status  # from v1.1124 (row WF1)
    assert "; v1.1120, " not in status and "(row HEALTH4)" not in status  # from v1.1125 (row PRIOR2)
    assert "; v1.1121, " not in status and "(row FAM1b)" not in status  # from v1.1126 (row PRIOR1)
    assert "; v1.1122, " not in status and "(row POL3)" not in status  # from v1.1127 (row CASC1)
    assert "; v1.1123, " not in status and "(row SHADOW1)" not in status  # from v1.1128 (row SCOPE3)
    assert "; v1.1124, " not in status and "(row WF1)" not in status  # from v1.1129 (row CI38d)
    assert "; v1.1125, " not in status and "(row PRIOR2)" not in status  # from v1.1130 (row CI38e)
    assert "; v1.1126, " not in status and "(row PRIOR1)" not in status  # from v1.1131 (row BUD3)
    assert "; v1.1127, " not in status and "(row CASC1)" not in status  # from v1.1132 (row STKEY2)
    assert "; v1.1128, " not in status and "(row SCOPE3)" not in status  # from v1.1133 (row STKEY3)
    assert "; v1.1129, " not in status and "(row CI38d)" not in status  # from v1.1134 (row BUD4)
    assert "; v1.1130, " not in status and "(row CI38e)" not in status  # from v1.1135 (row TASK3)
    assert "; v1.1131, " not in status and "(row BUD3)" not in status  # from v1.1136 (row TASK4)
    assert "; v1.1132, " not in status and "(row STKEY2)" not in status  # from v1.1137 (row JSON6)
    assert "; v1.1133, " not in status and "(row STKEY3)" not in status  # from v1.1138 (row BUDF1)
    assert "; v1.1134, " not in status and "(row BUD4)" not in status  # from v1.1139 (row ITEMS1)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
    assert "; v1.1140, " not in status and "(row REPBY1)" not in status  # from v1.1145 (row EST1a)
    assert "; v1.1141, " not in status and "(row CI38f)" not in status  # from v1.1146 (row SPLIT1)
    assert "; v1.1142, " not in status and "(row CI38g)" not in status  # from v1.1147 (row CI38h)
    assert "; v1.1143, " not in status and "(row OUTC1)" not in status  # from v1.1148 (row CI38i)
    assert "; v1.1144, " not in status and "(row EST1)" not in status  # from v1.1149 (row SPLIT1a)
    assert "; v1.1145, " not in status and "(row EST1a)" not in status  # from v1.1150 (row TASK5)
    assert "; v1.1146, " not in status and "(row SPLIT1)" not in status  # from v1.1151 (row TASK5a)
    assert "; v1.1147, " not in status and "(row CI38h)" not in status  # from v1.1152 (row RW2)
    assert "; v1.1148, " not in status and "(row CI38i)" not in status  # from v1.1153 (row RW2a)
    assert "; v1.1149, " not in status and "(row SPLIT1a)" not in status  # from v1.1154 (row RW2b)
    assert "; v1.1150, " not in status and "(row TASK5)" not in status  # from v1.1155 (row TIER1)
    assert "; v1.1151, " not in status and "(row TASK5a)" not in status  # from v1.1156 (row TASKTOK1)
    assert "; v1.1152, " not in status and "(row RW2)" not in status  # from v1.1157 (row DELEV1)
    assert "; v1.1153, " not in status and "(row RW2a)" not in status  # from v1.1158 (row WIL1)
    assert "; v1.1154, " not in status and "(row RW2b)" not in status  # from v1.1159 (row OUTC2)
    assert "; v1.1155, " not in status and "(row TIER1)" not in status  # from v1.1160 (row EVTOK1)
    assert "; v1.1156, " not in status and "(row TASKTOK1)" not in status  # from v1.1161 (row STCNT1)
    assert "; v1.1157, " not in status and "(row DELEV1)" not in status  # from v1.1162 (row STCNT2)
    assert "; v1.1158, " not in status and "(row WIL1)" not in status  # from v1.1163 (row STCNT3)
    assert "; v1.1159, " not in status and "(row OUTC2)" not in status  # from v1.1164 (row STTOK1)
    assert "; v1.1160, " not in status and "(row EVTOK1)" not in status  # from v1.1165 (row STTOK2)
    assert "; v1.1161, " not in status and "(row STCNT1)" not in status  # from v1.1166 (row CALTOK1)
    assert "; v1.1162, " not in status and "(row STCNT2)" not in status  # from v1.1167 (row DELOVF1)
    assert "; v1.1163, " not in status and "(row STCNT3)" not in status  # from v1.1168 (row BRFST1)
    assert "; v1.1164, " not in status and "(row STTOK1)" not in status  # from v1.1169 (row PRTDIG1)
    assert "; v1.1165, " not in status and "(row STTOK2)" not in status  # from v1.1170 (row WFOVF1)
    assert "; v1.1166, " not in status and "(row CALTOK1)" not in status  # from v1.1171 (row PROCOVF1)
    assert "; v1.1167, " not in status and "(row DELOVF1)" not in status  # from v1.1172 (row DELOVF2)
    assert "; v1.1168, " not in status and "(row BRFST1)" not in status  # from v1.1173 (row DELOVF3)
    assert "; v1.1169, " not in status and "(row PRTDIG1)" not in status  # from v1.1174 (row DELOVF4)
    assert "; v1.1170, " not in status and "(row WFOVF1)" not in status  # from v1.1175 (row PAIRC1)
    assert "; v1.1171, " not in status and "(row PROCOVF1)" not in status  # from v1.1176 (row EST2)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
    assert "; v1.1182, " not in status and "(row SHOWN12)" not in status  # from v1.1187 (row COMPTOK2)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
    assert "; v1.1185, " not in status and "(row COMPTOK1)" not in status  # from v1.1190 (row IDX1)
    assert "; v1.1186, " not in status and "(row PAIRTOK1)" not in status  # from v1.1191 (row IDX2)
    assert "; v1.1187, " not in status and "(row COMPTOK2)" not in status  # from v1.1192 (row IDX3)
    assert "; v1.1188, " not in status and "(row PAIRTOK4)" not in status  # from v1.1193 (row REG2)
    assert "; v1.1189, " not in status and "(row PROV1)" not in status  # from v1.1194 (row EXCL2)
    assert "; v1.1190, " not in status and "(row IDX1)" not in status  # from v1.1195 (row RL1)
    assert "; v1.1191, " not in status and "(row IDX2)" not in status  # from v1.1196 (row WFSTEP1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
