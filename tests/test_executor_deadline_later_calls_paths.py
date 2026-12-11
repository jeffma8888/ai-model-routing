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
`KeyError` before it is written or a fallback tried, with and without a deadline; these pin the code as it is. From
row DOC86 (review iter-835 should-fix 1) a provider that answers the ID makes the cost lookup raise `KeyError`, monitor
or not, with no fallback tried; with a ledger the ID's hold is priced and settled at 0.0, so no budget record is
written, not even by a warn budget already at a share, and a strict budget refuses the ID before any provider call.
From row DOC87 (review iter-837 should-fix 1, nits 1 and 2) the hold is released before the record's `KeyError` when
the provider fails the ID and as the cost lookup's `KeyError` leaves the attempt when it answers; a warn budget whose
limit is `5e-324`, the smallest `Budget` takes, writes its 0.5 share's record at the ID's 0.0 add, the only limit and
share whose product is 0.0, and only at its window's first add; and a `refuse` or `downgrade` budget whose spend
already passes its limit refuses the ID's 0.0 hold, the `downgrade` one moving the call on. From row DOC88 (review
iter-838 nits 1 and 2) a strict `downgrade` budget's refusal of the ID for its missing bound moves the call on too.
From row T144 (review iter-837 should-fix 2, review iter-838 nit 4) a ledger holding a strict budget that does not
apply, another task's, holds the ID at 0.0 with the bound None and, when the provider answers it, releases the hold
through `.settle_unpriced`, adding 0.0, and through `.settle` at 0.0 when it fails it; a warn budget already at a
share writes no record, and one of `5e-324` its 0.5 share's record, either way.
"""

import dataclasses
import inspect
import itertools
import math
import sys
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetExceeded, BudgetLedger, Completion, Executor, FakeProvider,
                           Procedure, ProcedureResult, ProviderError)
from model_routing.budget import WARN_SHARES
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


def _hand_built(entry, fallbacks=(), monitor=None, answer_id=False, ledger=None):
    """decide_delegation's hand-off for task t (route f/p then f/s), its route's primary replaced by ``entry`` and
    its fallbacks by ``fallbacks``; every registry model answers "ok" at once, and with ``answer_id`` the ID too
    (row DOC86); ``ledger`` is the executor's."""
    router = cascade_router()
    decision = router.decide_delegation("t", "f/s", "cost_effective", context_tokens=5000, brief_tokens=100,
                                        result_tokens=20)
    decision = dataclasses.replace(decision, route=dataclasses.replace(decision.route, primary=entry,
                                                                        fallbacks=fallbacks))
    clock, ok = Clock(), (lambda messages: Completion("ok", 1000, 200))
    scripts = {"f/c": ok, "f/s": ok, "f/p": ok}
    if answer_id:
        scripts[entry] = ok
    provider = FakeProvider(scripts)
    executor = Executor(router, provider, monitor=monitor, clock=clock, now=lambda: TS, id_factory=lambda: "h0",
                        ledger=ledger)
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


# --- from row DOC86 (review iter-835 should-fix 1): a provider that answers the ID, and a ledger ----------------------

MONITORS = pytest.mark.parametrize("monitored", [False, True], ids=["no-monitor", "monitor"])
ANSWERS = pytest.mark.parametrize("answer_id", [False, True], ids=["provider-fails-it", "provider-answers-it"])


def _raised_in(raised):
    """The last two functions of the traceback: the caller of ``Registry.get`` and ``get``."""
    return [frame.name for frame in raised.traceback][-2:]


class _Spy(BudgetLedger):
    """A ledger that keeps each hold's model, estimate and bound keyword, and each release, priced or not, with the
    type of the exception on its way out at that release, or None (row DOC87)."""

    def __init__(self, budgets):
        super().__init__(budgets)
        self.held, self.settled, self.leaving = [], [], []

    def reserve(self, task, tags, estimate_usd, model=None, **extra):
        self.held.append((model, estimate_usd, extra.get("bound_usd", "unset")))
        return super().reserve(task, tags, estimate_usd, model, **extra)

    def settle(self, hold, cost_usd):
        self.settled.append(cost_usd)
        self.leaving.append(sys.exc_info()[0])  # in a `finally` run by a raise, the exception it lets out
        return super().settle(hold, cost_usd)

    def settle_unpriced(self, hold):
        self.settled.append("unpriced")
        self.leaving.append(sys.exc_info()[0])
        return super().settle_unpriced(hold)


def test_a_budget_limit_of_0_is_refused_at_construction():
    # so a share times a limit is 0.0 only when it rounds to 0.0, as the 0.5 share of 5e-324 alone does (row DOC87)
    with pytest.raises(ValueError, match="limit_usd must be above 0"):
        Budget("w", 0.0, "warn")


@IDS
@DEADLINES
@MONITORS
def test_a_provider_that_answers_the_id_raises_key_error_at_the_cost_lookup_monitor_or_not(entry, deadline_s,
                                                                                           monitored):
    log = Log() if monitored else None
    executor, decision, provider, clock = _hand_built(entry, ("f/p",), monitor=log, answer_id=True)
    with pytest.raises(KeyError) as raised:
        executor.call_delegated(decision, BRIEF, **_kwargs(deadline_s))
    assert raised.value.args == (f"unknown model: {entry!r}",)
    assert _raised_in(raised) == ["_provider_call", "get"]  # the cost lookup after the answer (v1.574)
    assert provider.calls == [(entry, BRIEF)]  # answered, then no fallback tried
    assert log is None or log.records == []
    # the attempt's start and latency reads; a deadline adds the hand-off's start read and the loop's read
    assert clock.reads == (2 if deadline_s is None else 4)


@IDS
@ANSWERS
def test_with_a_ledger_the_id_s_hold_is_priced_and_settled_at_0_and_writes_no_budget_record(entry, answer_id):
    ledger = _Spy([Budget("w", 1.0, "warn"), Budget("r", 1.0, "refuse")])
    # the warn budget sits at its 0.5 share, which fired at this charge
    assert ledger.charge("t", {}, 0.5) == ({"budget": "w", "share": 0.5, "spent_usd": 0.5, "limit_usd": 1.0},)
    log = Log()
    executor, decision, provider, clock = _hand_built(entry, ("f/p",), monitor=log, answer_id=answer_id,
                                                      ledger=ledger)
    with pytest.raises(KeyError) as raised:
        executor.call_delegated(decision, BRIEF)
    assert raised.value.args == (f"unknown model: {entry!r}",)
    assert _raised_in(raised) == (["_provider_call", "get"] if answer_id else ["_record", "get"])
    # one hold at 0.0 with no bound keyword (no strict budget), released at 0.0; no budget or attempt record
    assert ledger.held == [(entry, 0.0, "unset")] and ledger.settled == [0.0]
    assert provider.calls == [(entry, BRIEF)] and log.records == []
    assert [(ledger.spent_usd(name), ledger.held_usd(name)) for name in ("w", "r")] == [(0.5, 0.0), (0.5, 0.0)]
    assert len(ledger.events) == 1


@IDS
def test_a_strict_budget_that_applies_refuses_the_id_before_any_provider_call(entry):
    ledger = _Spy([Budget("s", 1.0, "refuse", strict=True)])
    log = Log()
    executor, decision, provider, clock = _hand_built(entry, ("f/p",), monitor=log, answer_id=True, ledger=ledger)
    with pytest.raises(BudgetExceeded) as raised:
        executor.call_delegated(decision, BRIEF)
    error = raised.value
    assert (error.unbounded, error.model, error.estimate_usd, error.attempts) == (True, entry, 0.0, ())
    # the hold asked at 0.0 with the bound None (7 v1.597), refused, so no provider call and nothing to release
    assert ledger.held == [(entry, 0.0, None)] and ledger.settled == [] and provider.calls == []
    assert [(r["budget_event"], r["budget"], r["model"], r["estimate_usd"], r["unbounded"]) for r in log.records] == [
        ("refused", "s", entry, 0.0, True)]
    assert ledger.spent_usd("s") == 0.0 and ledger.held_usd("s") == 0.0


# --- from row DOC87 (review iter-837 should-fix 1, nits 1 and 2): the release, a share of 0.0, a budget past its limit

@IDS
@ANSWERS
def test_the_id_s_hold_is_released_as_the_cost_lookup_s_key_error_leaves_or_before_the_record_s(entry, answer_id):
    ledger = _Spy([Budget("w", 1.0, "warn")])
    executor, decision, provider, clock = _hand_built(entry, ("f/p",), monitor=Log(), answer_id=answer_id,
                                                      ledger=ledger)
    with pytest.raises(KeyError) as raised:
        executor.call_delegated(decision, BRIEF)
    assert _raised_in(raised) == (["_provider_call", "get"] if answer_id else ["_record", "get"])
    # answered: `_attempt`'s `finally` releases the hold with the cost lookup's KeyError on its way out; failed: with
    # no exception in flight, the record's KeyError raised after it
    assert ledger.settled == [0.0] and ledger.leaving == ([KeyError] if answer_id else [None])


def test_only_the_0_5_share_of_5e_324_is_0_0_and_it_fires_at_a_window_s_first_add_alone():
    # 5e-324 is the smallest float above 0; 0.5 times it rounds to 0.0 and every other share to it, and every share
    # of the next float, 1e-323, is above 0, so of any larger limit too
    assert 5e-324 == math.ulp(0.0) and math.nextafter(5e-324, 1.0) == 1e-323
    assert WARN_SHARES == (0.5, 0.8, 1.0) and [share * 5e-324 for share in WARN_SHARES] == [0.0, 5e-324, 5e-324]
    assert all(share * 1e-323 > 0.0 for share in WARN_SHARES)
    ledger = BudgetLedger([Budget("w", 5e-324, "warn"), Budget("x", 1e-323, "warn"),
                           Budget("d", 5e-324, "warn", window="day")])
    first = ledger.charge("t", {}, 0.0, at="2026-12-11T09:00:00Z")
    assert first == ({"budget": "w", "share": 0.5, "spent_usd": 0.0, "limit_usd": 5e-324},
                     {"budget": "d", "share": 0.5, "spent_usd": 0.0, "limit_usd": 5e-324, "window": "2026-12-11"})
    assert ledger.charge("t", {}, 0.0, at="2026-12-11T10:00:00Z") == ()  # fired, and a 0.0 add moves no spend
    assert ledger.charge("t", {}, 0.0, at="2026-12-12T09:00:00Z") == (  # the day budget's next window, a first add
        {"budget": "d", "share": 0.5, "spent_usd": 0.0, "limit_usd": 5e-324, "window": "2026-12-12"},)


@IDS
@ANSWERS
def test_a_warn_budget_of_5e_324_writes_its_0_5_share_s_record_at_the_id_s_0_0_add(entry, answer_id):
    ledger = _Spy([Budget("w", 5e-324, "warn")])
    log = Log()
    executor, decision, provider, clock = _hand_built(entry, ("f/p",), monitor=log, answer_id=answer_id,
                                                      ledger=ledger)
    with pytest.raises(KeyError) as raised:
        executor.call_delegated(decision, BRIEF)
    assert _raised_in(raised) == (["_provider_call", "get"] if answer_id else ["_record", "get"])
    assert ledger.held == [(entry, 0.0, "unset")] and ledger.settled == [0.0] and provider.calls == [(entry, BRIEF)]
    # the window's first add, of 0.0, reaches the 0.5 share, so its warn record is written before the KeyError
    assert ledger.events == ({"budget": "w", "share": 0.5, "spent_usd": 0.0, "limit_usd": 5e-324},)
    assert [(r["budget_event"], r["budget"], r["mode"], r["window"], r["share"], r["spent_usd"], r["limit_usd"])
            for r in log.records] == [("warn", "w", "warn", None, 0.5, 0.0, 5e-324)]
    assert ledger.spent_usd("w") == 0.0 and ledger.held_usd("w") == 0.0


@IDS
def test_a_refuse_budget_past_its_limit_refuses_the_id_s_0_0_hold(entry):
    ledger = _Spy([Budget("r", 1.0, "refuse")])
    assert ledger.charge("t", {}, 1.5) == ()  # a charge never refuses, so the spend passes the limit
    log = Log()
    executor, decision, provider, clock = _hand_built(entry, ("f/p",), monitor=log, answer_id=True, ledger=ledger)
    with pytest.raises(BudgetExceeded) as raised:
        executor.call_delegated(decision, BRIEF)
    error = raised.value
    assert (error.unbounded, error.model, error.spent_usd, error.held_usd, error.estimate_usd, error.attempts) == (
        False, entry, 1.5, 0.0, 0.0, ())
    assert ledger.held == [(entry, 0.0, "unset")] and ledger.settled == [] and provider.calls == []
    assert [(r["budget_event"], r["budget"], r["mode"], r["model"], r["spent_usd"], r["estimate_usd"], r["unbounded"])
            for r in log.records] == [("refused", "r", "refuse", entry, 1.5, 0.0, False)]


@IDS
def test_a_downgrade_budget_past_its_limit_refuses_the_id_s_0_0_hold_and_the_call_moves_on(entry):
    ledger = _Spy([Budget("d", 1.0, "downgrade")])
    assert ledger.charge("t", {}, 1.5) == ()
    log = Log()
    executor, decision, provider, clock = _hand_built(entry, ("f/p",), monitor=log, answer_id=True, ledger=ledger)
    with pytest.raises(BudgetExceeded) as raised:
        executor.call_delegated(decision, BRIEF)
    # the ID's 0.0 hold refused, the call moved on to f/p, whose hold the same budget refused too, so no provider call
    assert [model for model, _, _ in ledger.held] == [entry, "f/p"] and ledger.held[0] == (entry, 0.0, "unset")
    assert ledger.held[1][1] > 0.0 and ledger.settled == [] and provider.calls == []
    assert (raised.value.model, raised.value.estimate_usd) == ("f/p", ledger.held[1][1])
    assert [(r["budget_event"], r["budget"], r["mode"], r["model"], r["estimate_usd"]) for r in log.records] == [
        ("refused", "d", "downgrade", entry, 0.0), ("refused", "d", "downgrade", "f/p", ledger.held[1][1])]


# --- from row DOC88 (review iter-838 nit 2): a strict `downgrade` budget's refusal for the missing bound ------------

@IDS
def test_a_strict_downgrade_budget_refuses_the_id_for_its_missing_bound_and_the_call_moves_on(entry):
    ledger = _Spy([Budget("d", 1.0, "downgrade", strict=True)])
    log = Log()
    executor, decision, provider, clock = _hand_built(entry, ("f/p",), monitor=log, answer_id=True, ledger=ledger)
    with pytest.raises(BudgetExceeded) as raised:
        executor.call_delegated(decision, BRIEF)
    # the ID's hold asked at 0.0 with the bound None (7 v1.597) and refused; the call moved on to f/p, whose registry
    # row holds no output maximum, so its bound is None too and the same budget refused it: no provider call
    assert ledger.held == [(entry, 0.0, None), ("f/p", ledger.held[1][1], None)] and ledger.held[1][1] > 0.0
    assert ledger.settled == [] and provider.calls == []
    assert (raised.value.model, raised.value.unbounded, raised.value.estimate_usd) == ("f/p", True, ledger.held[1][1])
    assert [(r["budget_event"], r["budget"], r["mode"], r["model"], r["estimate_usd"], r["unbounded"])
            for r in log.records] == [("refused", "d", "downgrade", entry, 0.0, True),
                                      ("refused", "d", "downgrade", "f/p", ledger.held[1][1], True)]
    assert ledger.spent_usd("d") == 0.0 and ledger.held_usd("d") == 0.0


# --- from row T144 (review iter-837 should-fix 2, review iter-838 nit 4): a strict budget that does not apply ---------

OTHER = Budget("s", 1.0, "refuse", strict=True, task="other")  # strict, so the ledger is strict, but not task t's


@IDS
@ANSWERS
def test_under_a_strict_budget_that_does_not_apply_an_answered_id_s_hold_is_settled_unpriced(entry, answer_id):
    assert not OTHER.applies("t", {})
    ledger = _Spy([OTHER, Budget("w", 1.0, "warn")])
    # the warn budget sits at its 0.5 share, which fired at this charge; the strict one is not charged
    assert ledger.charge("t", {}, 0.5) == ({"budget": "w", "share": 0.5, "spent_usd": 0.5, "limit_usd": 1.0},)
    log = Log()
    executor, decision, provider, clock = _hand_built(entry, ("f/p",), monitor=log, answer_id=answer_id,
                                                      ledger=ledger)
    with pytest.raises(KeyError) as raised:
        executor.call_delegated(decision, BRIEF)
    assert raised.value.args == (f"unknown model: {entry!r}",)
    assert _raised_in(raised) == (["_provider_call", "get"] if answer_id else ["_record", "get"])
    # the hold asked at 0.0 with the bound None (7 v1.597), not refused, since no strict budget applies; answered,
    # the cost lookup's KeyError leaves the provider call before a cost is read, so `.settle_unpriced` releases the
    # hold, adding 0.0 (4.6 v1.597); failed, the error attempt's cost 0.0 is read and `.settle` adds it
    assert ledger.held == [(entry, 0.0, None)] and ledger.settled == (["unpriced"] if answer_id else [0.0])
    assert ledger.leaving == ([KeyError] if answer_id else [None])
    assert provider.calls == [(entry, BRIEF)] and log.records == []
    assert [(ledger.spent_usd(name), ledger.held_usd(name)) for name in ("s", "w")] == [(0.0, 0.0), (0.5, 0.0)]
    assert len(ledger.events) == 1


@IDS
@ANSWERS
def test_under_a_strict_budget_that_does_not_apply_the_id_s_0_0_add_fires_a_5e_324_warn_budget(entry, answer_id):
    ledger = _Spy([OTHER, Budget("w", 5e-324, "warn")])
    log = Log()
    executor, decision, provider, clock = _hand_built(entry, ("f/p",), monitor=log, answer_id=answer_id,
                                                      ledger=ledger)
    with pytest.raises(KeyError) as raised:
        executor.call_delegated(decision, BRIEF)
    assert _raised_in(raised) == (["_provider_call", "get"] if answer_id else ["_record", "get"])
    assert ledger.held == [(entry, 0.0, None)] and ledger.settled == (["unpriced"] if answer_id else [0.0])
    assert provider.calls == [(entry, BRIEF)]
    # the window's first add, of 0.0, reaches the 0.5 share whichever release makes it, so its warn record is
    # written before the KeyError
    assert ledger.events == ({"budget": "w", "share": 0.5, "spent_usd": 0.0, "limit_usd": 5e-324},)
    assert [(r["budget_event"], r["budget"], r["mode"], r["window"], r["share"], r["spent_usd"], r["limit_usd"])
            for r in log.records] == [("warn", "w", "warn", None, 0.5, 0.0, 5e-324)]
    assert [(ledger.spent_usd(name), ledger.held_usd(name)) for name in ("s", "w")] == [(0.0, 0.0), (0.0, 0.0)]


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
                        "(v1.11): neither leg nor the procedure's model is called, and the provider is sent the ID "
                        "itself as a model. ") == 1
    # from row DOC86 (review iter-835 should-fix 1): the answered case and the ledger case
    assert limits.count("The registry has no row for the ID, as for any route entry outside it (row VAL2), so when "
                        "the provider answers, the cost lookup raises `KeyError` (`unknown model`), monitor or not "
                        "(v1.574), and when the provider fails it, under a monitor that attempt's record raises that "
                        "`KeyError` before the record is written, while with no monitor the call moves on as after "
                        "any failed entry; a `KeyError` ends the call with no fallback tried. With a ledger the "
                        "attempt's hold is priced at 0.0 (v1.595); ") == 1
    # from row DOC87 (review iter-837 should-fix 1, nits 1 and 2): the release's place, a share of 0.0, a budget past
    # its limit
    assert limits.count("With a ledger the attempt's hold is priced at 0.0 (v1.595); a strict budget that applies "
                        "refuses the entry before the call, since the ID has no bound (v1.597), and so does a `refuse` "
                        "or `downgrade` budget whose spend and holds already pass its limit (4.6); a `downgrade` "
                        "budget's refusal moves the call on along the route either way, a strict one's for the "
                        "missing bound and one's past its limit alike (v1.596, v1.597). A hold taken is released when "
                        "the attempt ends, adding 0.0 to every budget it was held on: when the provider fails the ID, "
                        "before a monitor's record of the attempt raises the `KeyError`, and when it answers, as the "
                        "cost lookup's `KeyError` leaves the attempt. A 0.0 add leaves each spend as it was, so it "
                        "writes "
                        "a warn record only as the first add to a warn budget's window and only for a share that times "
                        "the limit gives 0.0, and only the 0.5 share of `5e-324`, the smallest limit `Budget` takes, "
                        "does (4.6). README's production sentence") == 1
    assert "before any `KeyError`" not in limits and "a limit is above 0, 4.6" not in limits
    assert "(v1.595), so a strict budget" not in limits
    # from row DOC88 (review iter-838 nits 1 and 2): the release's place, both kinds of `downgrade` refusal
    assert "a `downgrade` refusal moving the call on along the route" not in limits
    assert "`KeyError` leaves the call" not in limits and "`KeyError` leaves the call" not in tests
    assert "before the record is written or a fallback tried" not in limits
    assert tests.count("its route holding no cascade for a task whose `select` picks one; from row T143 a decision "
                       "built by hand whose route names a cascade's ID and then a procedure's, with and without a "
                       "deadline, calling neither leg nor the procedure's model and sending the ID itself, failing as "
                       "an unscripted model does, with its attempt, message and clock reads, a plain fallback after it "
                       "answering, and under a monitor the record's `KeyError` with no record written and no fallback "
                       "tried; from row DOC86 a provider that answers the ID raising `KeyError` at the cost lookup, "
                       "monitor or not, with no fallback tried, and with a ledger and a monitor the ID's hold priced "
                       "and settled at 0.0 with no budget record, a warn budget already at a share firing none, and a "
                       "strict budget refusing the ID before any provider call, with its refused budget record; from "
                       "row DOC87 the hold released as the cost lookup's `KeyError` leaves the attempt when the "
                       "provider "
                       "answers and with none in flight when it fails the ID, a warn budget of `5e-324` writing its "
                       "0.5 share's record at the ID's 0.0 add, provider failing or answering, the other shares of "
                       "`5e-324`, every share of `1e-323` and a second add writing none, and a `refuse` budget past "
                       "its limit refusing the ID's 0.0 hold, a `downgrade` one moving the call on to its fallback, "
                       "whose hold it refuses too; from row DOC88 a strict `downgrade` budget refusing the ID for "
                       "its missing bound and moving the call on to its fallback, whose hold it refuses too; from row "
                       "T144 a ledger holding a strict budget that does not apply, another task's, holding the ID at "
                       "0.0 with the bound None and releasing it through `.settle_unpriced`, adding 0.0, when the "
                       "provider answers and through `.settle` at 0.0 when it fails the ID, a warn budget already at "
                       "a share writing no record and one of `5e-324` its 0.5 share's record, provider failing or "
                       "answering; the docstring;") == 1
    assert tests.endswith("; the docstring; the spec, CHANGELOG and Status lines.")
    for line in (bullet, limits, tests):
        assert line.isascii() and not any(d in line for d in NO_DASH)
