"""DESIGN 7 v1.905 (row T142, review iter-833 must-fix 1, tests and spec, no version): the paths beside `.call`.

v1.905 (row DEADLINE9) makes a cascade's strong leg and each model call of a procedure's handle that are reached with
no time left at their start read make no provider call, whatever the provider's signature, but
tests/test_executor_deadline_later_calls.py runs them under `.call` alone. Here each step of `.call_workflow`
(v1.896) runs them: a cascade step whose cheap leg ends past the deadline hands up to no strong call and the run ends
at that step as a cut step does, and a procedure step's later model call with none left raises into `fn`; each with
time left calls as before. A `.call_delegated` hand-off given no `harness` runs neither: it takes no `signals` or
`procedures`, and its decision's route, chosen with neither, holds no cascade or procedure even for a task whose
`select` picks a cascade. Each strong-leg and procedure test fails on v1.904's model_routing/executor.py, where a
provider that takes no `time_left_s` is called past the deadline. From row T143 (review iter-834 should-fix 2) a
decision built by hand whose route names a cascade's or a procedure's ID runs that ID as a plain entry: neither leg nor
the procedure's model is called, the provider is sent the ID itself, and under a monitor the attempt's record raises
`KeyError` before it is written or a fallback tried, with and without a deadline; these pin the code as it is.
"""

import dataclasses
import inspect
import itertools
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Completion, Executor, FakeProvider, Procedure, ProcedureResult,
                           ProviderError)
from test_cascade_rate_limits import CID, _router as cascade_router
from test_executor_health import Clock
from test_executor_time_left import NONE_LEFT, _attempts
from test_workflow_rate_limits import CASCADE, CASCADE_ID, MESSAGES, TS, WF, Log, _router

DESIGN = Path(__file__).resolve().parents[1] / "DESIGN.md"
NO_DASH = ("\u2013", "\u2014")
RUN_TAGS = {"workflow": "intake", "workflow_run": "id0"}
UP = {"sig": lambda text: True}  # a truthy signal hands the cheap leg's answer up to the strong leg
CHECK = MESSAGES["check"][0]["content"]


def _executor(clock, check_seconds, router):
    """test_workflow_rate_limits' router with ``clock``: f/small answers "E", taking ``check_seconds`` on the check
    step's messages and none on the extract step's, and f/large answers "C" at once."""
    def small(messages):
        if messages[0]["content"] == CHECK:
            clock.now += check_seconds
        return Completion("E", 1000, 100)
    log, counter = Log(), itertools.count()
    provider = FakeProvider({"f/small": small, "f/large": lambda messages: Completion("C", 2000, 300)})
    executor = Executor(router, provider, monitor=log, clock=clock, now=lambda: TS,
                        id_factory=lambda: f"id{next(counter)}")
    return executor, provider, log


def _pinned(executor, routes):
    decision = executor.router.select_workflow(WF, "cost_effective")
    return dataclasses.replace(decision, chosen=dataclasses.replace(decision.chosen, routes=routes))


def _called(provider):
    return [model for model, _ in provider.calls]


# --- a cascade step's strong leg -----------------------------------------------------------------------------------

CASCADE_ROUTES = (("extract", "f/small"), ("check", CASCADE_ID))


def _cascade_run(seconds):
    clock = Clock()
    executor, provider, log = _executor(clock, seconds, _router(cascades=(CASCADE,)))
    run = executor.call_workflow(_pinned(executor, CASCADE_ROUTES), MESSAGES, signals=UP, deadline_s=10.0)
    return run, provider, log, clock.reads


def test_a_cascade_step_whose_cheap_leg_ends_past_the_deadline_hands_up_to_no_strong_call():
    # reads: the run's first (0.0); extract: the loop's (0.0), f/small's two (0.0, 0.0); check: the loop's for the
    # cascade (0.0), the cheap leg's two (0.0, 12.0), the strong leg's start read (12.0: none left, so no call and no
    # second read) and the loop's for the step's first fallback, f/small (12.0: cut)
    run, provider, log, reads = _cascade_run(12.0)
    assert _called(provider) == ["f/small", "f/small"] and reads == 9
    # the run ends at the cut step as v1.896's failed step does: its error, the step that answered and no other
    assert (run.routes, run.failed_step, [r.text for r in run.results]) == (CASCADE_ROUTES, "check", ["E"])
    error = run.error
    assert type(error) is AllModelsFailed and error.deadline_cut == ("f/small", "f/large")
    assert str(error) == "all 2 routed models failed for task 'check'; 2 not tried past the deadline"
    assert [(a.model, a.outcome, a.error) for a in error.attempts] == [("f/small", "ok", None),
                                                                       ("f/large", "error", NONE_LEFT)]
    strong = error.attempts[1]
    assert (strong.latency_ms, strong.input_tokens, strong.output_tokens, strong.cost_usd) == (0.0, 0, 0, 0.0)
    # extract's plain entry writes no cascade keys, so .get reads them as None there
    assert [(r["call_id"], r["task"], r["model"], r["outcome"], r["error"], r.get("cascade"), r.get("escalated"),
             r["final"]) for r in _attempts(log.records)] == [
        ("id1", "extract", "f/small", "ok", None, None, None, True),
        ("id2", "check", "f/small", "ok", None, CASCADE_ID, True, False),
        ("id2", "check", "f/large", "error", NONE_LEFT, CASCADE_ID, True, False)]
    assert all(r["tags"] == RUN_TAGS for r in log.records)
    cut = log.records[-1]  # the step's deadline record, last, with the run's tags (v1.896)
    assert (cut["call_id"], cut["task"], cut["deadline_event"], cut["deadline_cut"], cut["elapsed_s"]) == (
        "id2", "check", "cut", ["f/small", "f/large"], 12.0)
    assert len(log.records) == 4


def test_a_cascade_step_with_time_left_calls_its_strong_leg_as_before():
    # FakeProvider.complete takes no time_left_s, so a keyword passed to it would raise a TypeError
    run, provider, log, reads = _cascade_run(3.0)
    assert (run.error, run.failed_step, [r.text for r in run.results]) == (None, None, ["E", "C"])
    assert run.results[1].model == "f/large" and _called(provider) == ["f/small", "f/small", "f/large"]
    assert reads == 9  # the run's, extract's three, then the cascade loop read and two reads for each leg
    assert [(r["model"], r["outcome"], r["final"]) for r in _attempts(log.records)] == [
        ("f/small", "ok", True), ("f/small", "ok", False), ("f/large", "ok", True)]
    assert not any("deadline_event" in r for r in log.records)


# --- a procedure step's model calls --------------------------------------------------------------------------------

def _twice(value, call):
    first = call([{"role": "user", "content": CHECK}])
    try:
        second = call([{"role": "user", "content": CHECK}])
    except ProviderError as exc:
        return ProcedureResult(first + " then " + str(exc), tool_calls=1)
    return ProcedureResult(first + " then " + second, tool_calls=1)


TWICE = Procedure("twice", "v1", _twice, max_model_calls=2, max_tool_calls=3, model="f/small")
TWICE_ID = "proc:twice@v1+f/small"
PROCEDURE_ROUTES = (("extract", "f/small"), ("check", TWICE_ID))


def _procedure_run(seconds):
    clock = Clock()
    executor, provider, log = _executor(clock, seconds, _router(max_fallbacks=0))
    run = executor.call_workflow(_pinned(executor, PROCEDURE_ROUTES), MESSAGES, procedures=[TWICE], deadline_s=10.0)
    return run, provider, log, clock.reads


def test_a_procedure_step_s_later_model_call_with_no_time_left_raises_into_fn():
    run, provider, log, reads = _procedure_run(12.0)
    # the handle's first call takes 12 s on the check step's messages, so its second has none left: no call, and the
    # ProviderError raised into fn, which returns it in its text, so the step answers
    assert (run.error, run.failed_step) == (None, None)
    assert run.results[1].model == TWICE_ID
    assert run.results[1].text == "E then deadline of 10.0 s reached before the provider call"
    assert _called(provider) == ["f/small", "f/small"]  # extract's call and the handle's first, no third
    assert [(r["task"], r["model"], r["outcome"], r.get("error")) for r in _attempts(log.records)] == [
        ("extract", "f/small", "ok", None), ("check", "f/small", "ok", None),
        ("check", "f/small", "error", NONE_LEFT), ("check", TWICE_ID, "ok", None)]
    closing = _attempts(log.records)[-1]
    assert (closing["model_calls"], closing["final"], closing["tags"]) == (2, True, RUN_TAGS)


def test_a_procedure_step_s_model_calls_with_time_left_are_made_as_before():
    run, provider, log, reads = _procedure_run(2.0)
    assert (run.error, run.results[1].text) == (None, "E then E")
    assert _called(provider) == ["f/small", "f/small", "f/small"]
    assert [r["outcome"] for r in _attempts(log.records)] == ["ok", "ok", "ok", "ok"]
    assert _attempts(log.records)[-1]["model_calls"] == 2


# --- a hand-off runs neither ---------------------------------------------------------------------------------------

def test_a_hand_off_takes_no_signals_or_procedures():
    parameters = inspect.signature(Executor.call_delegated).parameters
    assert "signals" not in parameters and "procedures" not in parameters
    # the signature the route loop could be given a cascade or a procedure through is .call's
    assert {"signals", "procedures"} <= set(inspect.signature(Executor.call).parameters)


def test_a_hand_off_s_route_holds_no_cascade_even_for_a_task_whose_select_picks_one():
    router = cascade_router()  # task t carries the cascade CID, which select ranks first given cascades
    assert router.select("t", "cost_effective", cascades=True, prompt_tokens=1000).primary == CID
    decision = router.decide_delegation("t", "f/s", "cost_effective", context_tokens=5000, brief_tokens=100,
                                        result_tokens=20)
    assert decision.mode == "delegate"
    entries = (decision.route.primary, *decision.route.fallbacks)
    assert entries == ("f/p", "f/s")
    assert not any(">" in entry or entry.startswith("proc:") for entry in entries)


# --- a hand-built decision naming a cascade's or a procedure's ID (row T143) ---------------------------------------

BRIEF = [{"role": "user", "content": "the brief"}]
NAMED = Procedure("named", "v1", lambda value, call: ProcedureResult(call(BRIEF)), max_model_calls=1,
                  max_tool_calls=0, model="f/s")
NAMED_ID = "proc:named@v1+f/s"  # its model is the cascade's strong leg, so a call of it would show
IDS = pytest.mark.parametrize("entry", [CID, NAMED_ID], ids=["cascade", "procedure"])
DEADLINES = pytest.mark.parametrize("deadline_s", [None, 10.0], ids=["no-deadline", "deadline"])


def _hand_built(entry, fallbacks=(), monitor=None):
    """decide_delegation's hand-off for task t (route f/p then f/s), its route's primary replaced by ``entry`` and
    its fallbacks by ``fallbacks``; every registry model answers "ok" at once."""
    router = cascade_router()
    decision = router.decide_delegation("t", "f/s", "cost_effective", context_tokens=5000, brief_tokens=100,
                                        result_tokens=20)
    decision = dataclasses.replace(decision, route=dataclasses.replace(decision.route, primary=entry,
                                                                        fallbacks=fallbacks))
    clock, ok = Clock(), (lambda messages: Completion("ok", 1000, 200))
    provider = FakeProvider({"f/c": ok, "f/s": ok, "f/p": ok})
    executor = Executor(router, provider, monitor=monitor, clock=clock, now=lambda: TS, id_factory=lambda: "h0")
    return executor, decision, provider, clock


def _kwargs(deadline_s):
    return {} if deadline_s is None else {"deadline_s": deadline_s}


def test_the_ids_are_a_cascade_s_and_a_procedure_s_of_this_router():
    assert NAMED.id == NAMED_ID and cascade_router().tasks["t"].cascades[0].cheap == "f/c"
    assert all(entry not in cascade_router().registry for entry in (CID, NAMED_ID))


@IDS
@DEADLINES
def test_a_hand_built_hand_off_naming_the_id_sends_the_id_itself_and_calls_no_leg(entry, deadline_s):
    executor, decision, provider, clock = _hand_built(entry)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call_delegated(decision, BRIEF, **_kwargs(deadline_s))
    # the ID run as a plain entry: one provider call naming it, so neither f/c nor f/s (either leg, or the
    # procedure's model) is called, and the fake fails it as a model it has no script for
    assert provider.calls == [(entry, BRIEF)]
    error = raised.value
    assert str(error) == "all 1 routed models failed for task 't'"
    assert [(a.model, a.outcome, a.error, a.latency_ms, a.input_tokens, a.output_tokens, a.cost_usd)
            for a in error.attempts] == [
        (entry, "error", f"ProviderError: no scripted response for model {entry!r}", 0.0, 0, 0, 0.0)]
    assert error.deadline_cut == () and error.decision is decision.route
    # the attempt's two reads; a deadline adds the hand-off's start read and the loop's read before the entry
    assert clock.reads == (2 if deadline_s is None else 4)


@IDS
@DEADLINES
def test_a_plain_fallback_after_the_id_answers_as_after_any_failed_entry(entry, deadline_s):
    executor, decision, provider, clock = _hand_built(entry, ("f/p",))
    result = executor.call_delegated(decision, BRIEF, **_kwargs(deadline_s))
    assert (result.model, result.text) == ("f/p", "ok")
    assert [model for model, _ in provider.calls] == [entry, "f/p"]
    assert [(a.model, a.outcome) for a in result.attempts] == [(entry, "error"), ("f/p", "ok")]
    assert clock.reads == (4 if deadline_s is None else 7)


@IDS
@DEADLINES
def test_under_a_monitor_the_id_s_record_raises_key_error_before_any_record_or_fallback(entry, deadline_s):
    log = Log()
    executor, decision, provider, clock = _hand_built(entry, ("f/p",), monitor=log)
    with pytest.raises(KeyError) as raised:
        executor.call_delegated(decision, BRIEF, **_kwargs(deadline_s))
    # the record reads the attempt's model from the registry (8.1), which has no row for the ID
    assert raised.value.args == (f"unknown model: {entry!r}",)
    assert provider.calls == [(entry, BRIEF)] and log.records == []
    assert clock.reads == (2 if deadline_s is None else 4)


# --- the spec ------------------------------------------------------------------------------------------------------

def _v1_905():
    text = DESIGN.read_text(encoding="utf-8")
    seven = text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring")].split("\n")
    [at] = [i for i, line in enumerate(seven) if line.startswith("- v1.905 ")]
    return seven[at:at + 3]


def test_design_7_v1_905_names_these_tests_and_says_a_hand_off_runs_neither():
    bullet, limits, tests = _v1_905()
    assert bullet.count("The rule holds wherever the route loop runs these calls: `.call` and each step of "
                        "`.call_workflow` (v1.896), a cascade or procedure step running as a pinned `.call` (v1.734); "
                        "a `.call_delegated` hand-off given no `harness` (v1.893) runs neither, since it takes no "
                        "`signals` or `procedures` and its route is a `select` given neither (13.3), so it holds no "
                        "cascade or procedure.") == 1
    assert "(row T142)" not in limits and "No test runs a strong leg" not in limits
    assert limits.count("README's production sentence still says the deadline `stops none started` (row DOC84).") == 1
    assert tests.startswith("  - Tests (tests/test_executor_deadline_later_calls.py, and "
                            "tests/test_executor_deadline_later_calls_paths.py from row T142): ")
    assert tests.count("under `.call_workflow` a cascade step whose cheap leg ends past the deadline making no strong "
                       "call") == 1
    assert tests.count("a procedure step's later model call with none left raising into `fn`") == 1
    assert tests.count("a hand-off taking no `signals` or `procedures`") == 1
    # from row T143 (review iter-834 should-fix 2): a decision built by hand naming a cascade's or a procedure's ID
    assert limits.count("A `.call_delegated` decision built by hand (13.6's fields are public) whose route names a "
                        "cascade's or a procedure's ID runs that ID as it runs any route entry, as a plain one "
                        "(v1.11): neither leg nor the procedure's model is called, the provider is sent the ID itself "
                        "as a model, and under a monitor that attempt's record raises `KeyError` (`unknown model`), "
                        "the registry having no row for it, before the record is written or a fallback tried, as for "
                        "any route entry outside the registry (row VAL2). README's production sentence") == 1
    assert tests.count("its route holding no cascade for a task whose `select` picks one; from row T143 a decision "
                       "built by hand whose route names a cascade's ID and then a procedure's, with and without a "
                       "deadline, calling neither leg nor the procedure's model and sending the ID itself, failing as "
                       "an unscripted model does, with its attempt, message and clock reads, a plain fallback after it "
                       "answering, and under a monitor the record's `KeyError` with no record written and no fallback "
                       "tried; the docstring;") == 1
    assert tests.endswith("; the docstring; the spec, CHANGELOG and Status lines.")
    for line in (bullet, limits, tests):
        assert line.isascii() and not any(d in line for d in NO_DASH)
