"""DESIGN 4.6, 7 and 8.1 v1.798 (row BUDGET2c3b, the second part of row BUDGET2c3): `.call_workflow` under a limiter.

On an executor with a `RateLimiter`, `.call_workflow` runs: each step runs its route with its fallbacks through
`.call`'s entries, so each attempt of a route entry reserves its model at that step's own bound, its messages'
estimated prompt tokens plus its task's expected output tokens, batch when the step's task is `batchable`, before
the entry's hold and its provider call. A refused entry makes no hold, no call and no attempt and moves the step on,
every later record of that step carrying `throttled` and `throttle_moves` beside the run's tags, and a step whose
last entry tried is refused raises its `RateLimited`, whose new `.run` is the `WorkflowRun` so far. Without a limiter
every record keeps its bytes. Committed ahead of the code (v1.798 red commit): every run under a limiter fails on
v1.797, where `.call_workflow` raises `call_workflow cannot run under a rate_limiter in this version` before any
other check, and `RateLimited` has no `.run`.

From row T88 (review iter-692 should-fix 1, test-only) it also runs inside a step the paths `.call`'s own tests cover:
a cascade's strong leg refused after its paid cheap leg, a procedure handle's call reserved at its own bound and
refused, a sliced task's step, callable `step_messages`, a refusal at the first step and a budget refusal, each test
failing on a hand-made mutant of the path it covers.

From v1.801 (row DOC65, review iter-694 should-fix 1, docs and tests) DESIGN 7's v1.798 sub-bullet states a step's
bound with its task's own expected output tokens, a step being routed with no slice, where it named a routed
slice's, which the sliced task's test shows `.call_workflow` never meets.
"""

import dataclasses
import inspect
import itertools
import json
import math
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetExceeded, BudgetLedger, Cascade, Completion, Executor,
                           FakeProvider, Model, Procedure, ProcedureResult, ProviderError, RateLimited, RateLimiter,
                           Registry, Router, Task, Workflow, WorkflowRun, calibrate_from_results,
                           estimate_prompt_tokens)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
TS = "2026-12-04T00:00:00Z"
# fiction prices, USD per 1M tokens
PRICES = {"f/small": (0.2, 0.6), "f/large": (5.0, 15.0)}
WF = Workflow("intake", ["extract", "check"], 0.5)
PICK = (("extract", "f/small"), ("check", "f/large"))  # the only combination with runs: 40 of 40
MESSAGES = {"extract": [{"role": "user", "content": "pull the fields from the form"}],
            "check": [{"role": "user", "content": "check them"}]}
# 29 characters at 4 per token round up to 8, plus the default 200 expected output tokens; 10 round up to 3, plus
# the check task's own 50
EXTRACT_BOUND, CHECK_BOUND = 8 + 200, 3 + 50
SCRIPT = {"f/small": lambda messages: Completion("E", 1000, 100),
          "f/large": lambda messages: Completion("C", 2000, 300)}
OVER, UNDER = (40, 40), (10, 40)  # Wilson lower bounds of about 0.912 and 0.14 at 0.95, over and under the 0.8 bar
CASCADE = Cascade("f/small", "f/large", "sig")
CASCADE_ID = "f/small>f/large@sig"


class Log:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


def _fail(messages):
    raise ProviderError("down")


LARGE_DOWN = {"f/small": SCRIPT["f/small"], "f/large": _fail}


def _router(batchable=False, trials=None, **check):
    rows = [{"workflow": "intake", "routes": [{"step": s, "route": r} for s, r in PICK], "correct": True,
             "cost_usd": 0.01} for _ in range(40)]
    stats = calibrate_from_results(rows, workflows={"intake": WF})
    every = {(task, model): OVER for task in ("extract", "check") for model in PRICES}
    for (task, model), (successes, n) in {**every, **(trials or {})}.items():
        # a cascade key needs its escalation count; this cascade never handed up
        stats.add(task, model, successes, n, **({"escalated": 0} if model == CASCADE_ID else {}))
    tasks = {"extract": Task("extract", bar=0.8, min_samples=30),
             "check": Task("check", bar=0.8, min_samples=30, expected_output_tokens=50, batchable=batchable,
                           **check)}
    registry = Registry([Model(m, m.split("/")[1], *PRICES[m], 100_000) for m in PRICES])
    return Router(registry, tasks, stats)


def _executor(limiter, script=SCRIPT, ledger=None, router=None):
    log, counter = Log(), itertools.count()
    provider = FakeProvider(dict(script))
    executor = Executor(router or _router(), provider, monitor=log, clock=lambda: 0.0, now=lambda: TS,
                        id_factory=lambda: f"id{next(counter)}", ledger=ledger, rate_limiter=limiter)
    return executor, provider, log


def _limiter(limits, batch_share=0.5, now=None):
    now = [0.0] if now is None else now
    return RateLimiter(limits, batch_share=batch_share, clock=lambda: now[0])


def _run(executor, **kwargs):
    decision = executor.router.select_workflow(WF, "cost_effective")
    assert decision.chosen.routes == PICK
    return executor.call_workflow(decision, MESSAGES, **kwargs)


def _move(model, batch=False):
    return {"entry": model, "model": model, "limit": "rpm_limit", "batch": batch}


def test_the_bounds_are_each_steps_estimated_prompt_tokens_plus_its_tasks_expected_output():
    assert estimate_prompt_tokens(MESSAGES["extract"]) + 200 == EXTRACT_BOUND == 208
    assert estimate_prompt_tokens(MESSAGES["check"]) + 50 == CHECK_BOUND == 53


# --- 7 v1.798: each step reserves at its own bound ---------------------------------------------------------------------

def test_each_step_reserves_at_its_own_bound_batch_for_a_batchable_steps_task_alone():
    limiter = _limiter({"f/small": {"rpm_limit": 100}, "f/large": {"rpm_limit": 100}})
    executor, provider, _ = _executor(limiter, router=_router(batchable=True))
    run = _run(executor)
    assert run.routes == PICK and run.error is None
    assert limiter.counts("f/small") == {"requests": 1, "tokens": EXTRACT_BOUND, "batch_requests": 0,
                                         "batch_tokens": 0}
    assert limiter.counts("f/large") == {"requests": 1, "tokens": CHECK_BOUND, "batch_requests": 1,
                                         "batch_tokens": CHECK_BOUND}
    # a step that falls back reserves its fallback at the step's bound and batch flag
    executor, provider, _ = _executor(limiter, LARGE_DOWN, router=_router(batchable=True))
    run = _run(executor)
    assert run.routes == (("extract", "f/small"), ("check", "f/small"))
    assert [model for model, _ in provider.calls] == ["f/small", "f/large", "f/small"]
    assert limiter.counts("f/small") == {"requests": 3, "tokens": 2 * EXTRACT_BOUND + CHECK_BOUND,
                                         "batch_requests": 1, "batch_tokens": CHECK_BOUND}
    assert limiter.counts("f/large") == {"requests": 2, "tokens": 2 * CHECK_BOUND, "batch_requests": 2,
                                         "batch_tokens": 2 * CHECK_BOUND}


def test_batch_steps_take_their_share_and_online_steps_the_rest_of_the_limit():
    now = [0.0]
    limiter = _limiter({"f/large": {"rpm_limit": 4}}, now=now)
    batch, _, log = _executor(limiter, router=_router(batchable=True))
    assert [_run(batch).routes[1][1] for _ in range(3)] == ["f/large", "f/large", "f/small"]
    checks = [r for r in log.records if r["task"] == "check"]
    assert ["throttled" in r for r in checks] == [False, False, True]
    assert (checks[2]["model"], checks[2]["final"], checks[2]["throttle_moves"]) == (
        "f/small", True, [_move("f/large", batch=True)])
    assert not any("throttled" in r for r in log.records if r["task"] == "extract")
    # online steps are never throttled by the batch share: they take the two requests left, then move
    online, _, online_log = _executor(limiter)
    assert [_run(online).routes[1][1] for _ in range(3)] == ["f/large", "f/large", "f/small"]
    assert online_log.records[-1]["throttle_moves"] == [_move("f/large")]
    assert limiter.counts("f/large") == {"requests": 4, "tokens": 4 * CHECK_BOUND, "batch_requests": 2,
                                         "batch_tokens": 2 * CHECK_BOUND}
    now[0] = 60.0  # the window has passed: f/large admits the batch step again
    assert _run(batch).routes[1][1] == "f/large" and "throttled" not in log.records[-1]


# --- 7 v1.798: a refused entry -----------------------------------------------------------------------------------------

def test_a_refused_entry_holds_nothing_and_its_move_is_on_that_steps_later_records_alone():
    limiter = _limiter({"f/small": {"rpm_limit": 1}})
    limiter.reserve("f/small", 0)
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    executor, provider, log = _executor(limiter, ledger=ledger)
    run = _run(executor, tags={"suite": "t"})
    assert run.routes == (("extract", "f/large"), ("check", "f/large")) and run.error is None
    assert [model for model, _ in provider.calls] == ["f/large", "f/large"]
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in log.records)
    assert abs(ledger.spent_usd("w") - run.cost_usd) < 1e-15 and ledger.held_usd("w") == 0.0
    first, second = log.records
    assert (first["task"], first["model"], first["final"], first["throttled"]) == ("extract", "f/large", True, True)
    assert first["throttle_moves"] == [_move("f/small")]
    assert first["basis"] == "workflow"
    assert first["tags"] == second["tags"] == {"suite": "t", "workflow": "intake", "workflow_run": "id0"}
    # the check step is its own call: none of the extract step's moves reach its records
    assert second["task"] == "check" and "throttled" not in second and "throttle_moves" not in second
    assert first["call_id"] != second["call_id"]


def test_a_step_whose_every_entry_is_refused_raises_rate_limited_with_the_run_so_far():
    limiter = _limiter({"f/small": {"rpm_limit": 1}, "f/large": {"rpm_limit": 1}})
    limiter.reserve("f/large", 0)
    executor, provider, log = _executor(limiter)
    with pytest.raises(RateLimited) as caught:
        _run(executor)
    refused = caught.value
    assert (refused.model, refused.limit, refused.batch) == ("f/small", "rpm_limit", False)
    assert refused.attempts == () and refused.throttle_moves == (_move("f/large"), _move("f/small"))
    step = refused.decision
    assert (step.task, step.primary, step.fallbacks, step.basis) == ("check", "f/large", ("f/small",), "workflow")
    run = refused.run
    assert isinstance(run, WorkflowRun)
    assert (run.workflow, run.run_id, run.routes, run.failed_step) == ("intake", "id0", PICK, "check")
    assert run.error is refused
    [extract] = run.results
    assert (extract.model, extract.text) == ("f/small", "E")
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in log.records if "throttle_event" not in r)
    assert run.cost_usd == extract.attempts[0].cost_usd
    assert [model for model, _ in provider.calls] == ["f/small"]
    # the refused step wrote no record until v1.814 (row BUDGET4b), and writes its throttle record alone from it
    assert [(r["task"], "throttle_event" in r) for r in log.records] == [("extract", False), ("check", True)]
    with pytest.raises(ValueError, match="failed at step 'check', so it cannot pass"):
        run.run_line(True)


@pytest.mark.parametrize("limited", [False, True], ids=["no-limiter", "limiter"])
def test_a_rate_limited_that_is_not_the_steps_own_refusal_propagates_unchanged(limited):
    # review iter-692 must-fix 1: one a provider raises, and one a nested run raised with its own run so far
    roomy = {"f/small": {"rpm_limit": 100}, "f/large": {"rpm_limit": 100}}
    foreign = RateLimited("x/y", "rpm_limit", False, 1, 1.0)

    def raises(messages):
        raise foreign

    executor, _, _ = _executor(_limiter(roomy) if limited else None,
                               {"f/small": SCRIPT["f/small"], "f/large": raises})
    with pytest.raises(RateLimited) as caught:
        _run(executor)
    assert caught.value is foreign
    assert (foreign.run, foreign.attempts, foreign.decision, foreign.throttle_moves) == (None, (), None, ())

    full = _limiter({"f/small": {"rpm_limit": 1}, "f/large": {"rpm_limit": 1}})
    full.reserve("f/small", 0)
    full.reserve("f/large", 0)
    inner, _, _ = _executor(full)
    executor, _, _ = _executor(_limiter(roomy) if limited else None,
                               {"f/small": SCRIPT["f/small"], "f/large": lambda messages: _run(inner)})
    with pytest.raises(RateLimited) as caught:
        _run(executor)
    run = caught.value.run  # the inner run's, refused at its first step, and not the outer run's
    assert (run.failed_step, run.results, run.cost_usd, run.error) == ("extract", (), 0.0, caught.value)
    assert caught.value.decision.task == "extract" and caught.value.attempts == ()


def test_a_refusal_after_an_error_raises_and_an_error_after_a_refusal_ends_the_run_as_before():
    limiter = _limiter({"f/small": {"rpm_limit": 1}})
    executor, provider, log = _executor(limiter, LARGE_DOWN)
    with pytest.raises(RateLimited) as caught:
        _run(executor)
    assert [(a.model, a.outcome) for a in caught.value.attempts] == [("f/large", "error")]
    run = caught.value.run
    assert ([r.model for r in run.results], run.failed_step) == (["f/small"], "check")
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in log.records if "throttle_event" not in r)
    assert log.records[-1]["throttle_event"] == "refused"  # v1.814 (row BUDGET4b): the step's throttle record
    assert [(r["task"], r["model"], r["final"]) for r in log.records[:-1]] == [("extract", "f/small", True),
                                                                                ("check", "f/large", False)]
    # a paid answer that fails its check before the refusal counts in the run's cost
    executor, provider, log = _executor(_limiter({"f/small": {"rpm_limit": 1}}))
    with pytest.raises(RateLimited) as caught:
        _run(executor, validate={"check": lambda text: text != "C"})
    assert [(a.model, a.outcome) for a in caught.value.attempts] == [("f/large", "invalid")]
    paid = caught.value.run.results[0].attempts[0].cost_usd + caught.value.attempts[0].cost_usd
    # v1.814 (row BUDGET4b): the step's throttle record bills nothing
    assert caught.value.run.cost_usd == math.fsum(r["cost_usd"] for r in log.records if "throttle_event" not in r)
    assert caught.value.run.cost_usd == paid
    assert caught.value.attempts[0].cost_usd > 0.0

    limiter = _limiter({"f/large": {"rpm_limit": 1}})
    limiter.reserve("f/large", 0)
    executor, provider, log = _executor(limiter)
    run = _run(executor, validate={"check": lambda text: False})
    assert run.failed_step == "check" and isinstance(run.error, AllModelsFailed)
    assert [(a.model, a.outcome) for a in run.error.attempts] == [("f/small", "invalid")]
    last = log.records[-1]
    assert (last["task"], last["model"], last["outcome"], last["final"], last["throttled"]) == (
        "check", "f/small", "invalid", True, True)


def test_a_cascade_steps_legs_reserve_as_calls_do():
    trials = {("check", "f/small"): UNDER, ("check", CASCADE_ID): OVER}
    limiter = _limiter({"f/large": {"rpm_limit": 1}, "f/small": {"rpm_limit": 100}})
    limiter.reserve("f/large", 0)
    executor, provider, log = _executor(limiter, router=_router(trials=trials, cascades=(CASCADE,)))
    run = _run(executor, signals={"sig": lambda text: False})
    assert run.routes == (("extract", "f/small"), ("check", CASCADE_ID))
    assert [model for model, _ in provider.calls] == ["f/small", "f/small"]
    assert limiter.counts("f/small") == {"requests": 2, "tokens": EXTRACT_BOUND + CHECK_BOUND, "batch_requests": 0,
                                         "batch_tokens": 0}
    last = log.records[-1]
    assert (last["model"], last["cascade"], last["escalated"], last["throttled"]) == ("f/small", CASCADE_ID, False,
                                                                                      True)
    assert last["throttle_moves"] == [_move("f/large")]


def test_a_bad_run_is_still_refused_before_any_reservation():
    executor, provider, log = _executor(_limiter({"f/small": {"rpm_limit": 1}}))
    with pytest.raises(ValueError, match="decision must be a WorkflowDecision"):
        executor.call_workflow(None, MESSAGES)
    assert provider.calls == [] and log.records == []
    assert executor.rate_limiter.counts("f/small")["requests"] == 0


def test_run_is_none_on_a_refusal_that_reserve_or_call_raises():
    limiter = _limiter({"f/small": {"rpm_limit": 1}, "f/large": {"rpm_limit": 1}})
    limiter.reserve("f/small", 0)
    with pytest.raises(RateLimited) as reserved:
        limiter.reserve("f/small", 0)
    assert reserved.value.run is None
    limiter.reserve("f/large", 0)
    executor, provider, _ = _executor(limiter)
    with pytest.raises(RateLimited) as called:
        executor.call("check", MESSAGES["check"])
    assert called.value.run is None and len(called.value.throttle_moves) == 2 and provider.calls == []


# --- row T88 (review iter-692 should-fix 1): .call's paths inside a step -----------------------------------------------

def _pinned(executor, routes):
    # the chosen combination with its routes replaced, as tests/test_call_workflow_routes.py pins a cascade or a
    # procedure
    decision = executor.router.select_workflow(WF, "cost_effective")
    return dataclasses.replace(decision, chosen=dataclasses.replace(decision.chosen, routes=routes))


def _poll(value, call):
    # 406 characters at 4 per token round up to 102, so a handle call reserves 102 plus the check task's 50
    text = call([{"role": "user", "content": "poll: " + "q" * 400}])
    return ProcedureResult("shaped " + text, tool_calls=2, tool_cost_usd=0.0005)


POLL = Procedure("poll", "v1", _poll, max_model_calls=1, max_tool_calls=3, model="f/large")
POLL_ID, POLL_BOUND = "proc:poll@v1+f/large", 102 + 50


def test_a_cascade_steps_strong_leg_refused_after_its_paid_cheap_leg_counts_that_leg_in_the_runs_cost():
    # mutant: the strong leg reserves the cheap model, so it is admitted and the step answers
    limiter = _limiter({"f/large": {"rpm_limit": 1}, "f/small": {"rpm_limit": 100}})
    limiter.reserve("f/large", 0)
    executor, provider, log = _executor(limiter, router=_router(cascades=(CASCADE,), max_fallbacks=0))
    routes = (("extract", "f/small"), ("check", CASCADE_ID))
    with pytest.raises(RateLimited) as caught:
        executor.call_workflow(_pinned(executor, routes), MESSAGES, signals={"sig": lambda text: True})
    refused = caught.value
    assert (refused.model, refused.decision.primary, refused.decision.fallbacks) == ("f/large", CASCADE_ID, ())
    assert refused.throttle_moves == ({"entry": CASCADE_ID, "model": "f/large", "limit": "rpm_limit", "batch": False},)
    [cheap] = refused.attempts  # the cheap leg answered and was paid before its hand-up was refused
    assert (cheap.model, cheap.outcome, cheap.cost_usd) == ("f/small", "ok", (1000 * 0.2 + 100 * 0.6) / 1e6)
    run = refused.run
    assert (run.routes, run.failed_step, [r.model for r in run.results]) == (routes, "check", ["f/small"])
    assert run.cost_usd == math.fsum([run.results[0].attempts[0].cost_usd, cheap.cost_usd])
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in log.records if "throttle_event" not in r)  # v1.814
    assert cheap.cost_usd > 0.0
    assert [model for model, _ in provider.calls] == ["f/small", "f/small"]  # f/large never called
    # the cheap leg's record is written before the refusal, so it carries no throttle keys
    # and from v1.814 (row BUDGET4b) the step's throttle record follows it
    attempts = log.records[:-1]
    assert [(r["task"], r["model"], r.get("escalated"), r["final"], "throttled" in r) for r in attempts] == [
        ("extract", "f/small", None, True, False), ("check", "f/small", True, False, False)]
    assert (log.records[-1]["throttle_event"], log.records[-1]["attempts"]) == ("refused", 1)
    assert limiter.counts("f/small")["tokens"] == EXTRACT_BOUND + CHECK_BOUND
    assert limiter.counts("f/large")["requests"] == 1  # the reservation made before the run, no other


def test_a_procedure_steps_handle_call_reserves_at_its_own_bound_and_a_refused_one_fails_its_run():
    # mutants: the handle call reserves at the step's bound, or reserves nothing
    limiter = _limiter({"f/large": {"rpm_limit": 2}})
    executor, provider, log = _executor(limiter, router=_router(batchable=True, max_fallbacks=0))
    routes = (("extract", "f/small"), ("check", POLL_ID))
    run = executor.call_workflow(_pinned(executor, routes), MESSAGES, procedures=[POLL])
    assert (run.routes, run.error, run.results[1].text) == (routes, None, "shaped C")
    assert POLL_BOUND != CHECK_BOUND
    assert limiter.counts("f/large") == {"requests": 1, "tokens": POLL_BOUND, "batch_requests": 1,
                                         "batch_tokens": POLL_BOUND}
    # the batch share, 0.5 of rpm_limit 2, admits one batch request a window: the next handle call is refused
    executor, provider, log = _executor(limiter, router=_router(batchable=True, max_fallbacks=0))
    run = executor.call_workflow(_pinned(executor, routes), MESSAGES, procedures=[POLL])
    # the refusal is raised into fn, which lets it out, so the procedure's run fails and the step ends as before
    assert (run.routes, run.failed_step, [r.model for r in run.results]) == (routes, "check", ["f/small"])
    assert isinstance(run.error, AllModelsFailed) and not isinstance(run.error, RateLimited)
    [closing] = run.error.attempts
    assert (closing.model, closing.outcome, closing.cost_usd) == (POLL_ID, "error", 0.0)
    assert closing.error == ("RateLimited: 'f/large' would pass the batch share of its rpm_limit: 1 used of 1.0 in "
                             "the window")
    assert [model for model, _ in provider.calls] == ["f/small"]
    last = log.records[-1]
    assert (last["task"], last["model"], last["final"], last["model_calls"], last["throttled"]) == (
        "check", POLL_ID, True, 0, True)
    assert last["throttle_moves"] == [{"entry": POLL_ID, "model": "f/large", "limit": "rpm_limit", "batch": True}]
    assert limiter.counts("f/large")["requests"] == 1


def test_a_sliced_tasks_step_reserves_at_its_tasks_own_expected_output_since_a_step_routes_no_slice():
    # `.call_workflow`'s select names no slice, so a step's decision has none and its bound reads the task's own
    # expected output tokens, 50, never a slice's 500; mutant: the bound reads the task's first slice
    limiter = _limiter({"f/small": {"rpm_limit": 10}, "f/large": {"rpm_limit": 10}})
    router = _router(slices={"long": {"expected_output_tokens": 500}})
    executor, provider, log = _executor(limiter, router=router)
    run = _run(executor)
    assert run.routes == PICK and [result.decision.slice for result in run.results] == [None, None]
    assert router.tasks["check"].slices == {"long": {"expected_output_tokens": 500}}
    assert limiter.counts("f/large")["tokens"] == CHECK_BOUND == 3 + 50
    assert limiter.counts("f/small")["tokens"] == EXTRACT_BOUND
    assert [r["slice"] for r in log.records] == [None, None]


def test_callable_step_messages_give_each_step_the_bound_of_the_messages_it_returns():
    # mutant: the callable is given no results, so the check step's messages and bound change
    seen = []

    def step_messages(step, results):
        seen.append((step, tuple(result.text for result in results)))
        if step == "extract":
            return [{"role": "user", "content": "a" * 400}]  # 100 tokens
        # extract's text "E" 800 times: 800 characters, 200 tokens
        return [{"role": "user", "content": "".join(result.text for result in results) * 800}]

    limiter = _limiter({"f/small": {"rpm_limit": 10}, "f/large": {"rpm_limit": 10}})
    executor, provider, log = _executor(limiter, router=_router(batchable=True))
    run = executor.call_workflow(executor.router.select_workflow(WF, "cost_effective"), step_messages)
    assert run.routes == PICK and seen == [("extract", ()), ("check", ("E",))]
    assert [len(messages[0]["content"]) for _, messages in provider.calls] == [400, 800]
    extract_bound, check_bound = 100 + 200, 200 + 50  # each step's prompt tokens plus its task's expected output
    assert limiter.counts("f/small") == {"requests": 1, "tokens": extract_bound, "batch_requests": 0,
                                         "batch_tokens": 0}
    assert limiter.counts("f/large") == {"requests": 1, "tokens": check_bound, "batch_requests": 1,
                                         "batch_tokens": check_bound}


def test_a_refusal_at_the_first_step_raises_a_run_with_no_results_and_the_whole_combination():
    # mutant: a refusal before any step returned gains no run
    limiter = _limiter({"f/small": {"rpm_limit": 1}, "f/large": {"rpm_limit": 1}})
    limiter.reserve("f/small", 0)
    limiter.reserve("f/large", 0)
    executor, provider, log = _executor(limiter)
    with pytest.raises(RateLimited) as caught:
        _run(executor)
    refused = caught.value
    assert (refused.model, refused.decision.task, refused.attempts) == ("f/large", "extract", ())
    assert refused.throttle_moves == (_move("f/small"), _move("f/large"))
    run = refused.run
    assert isinstance(run, WorkflowRun)
    assert (run.routes, run.results, run.failed_step, run.cost_usd, run.error) == (PICK, (), "extract", 0.0, refused)
    # v1.814 (row BUDGET4b): its throttle record alone
    assert provider.calls == [] and [r["throttle_event"] for r in log.records] == ["refused"]


def test_a_budget_refusal_from_a_step_propagates_unchanged_with_no_run():
    # a refuse budget of 0.001 USD: extract's hold fits and it spends 0.00026, then check's hold on f/large, its 3
    # prompt and 50 output tokens priced at 5 and 15 per 1M, is 0.000765, and 0.00026 + 0.000765 = 0.001025 > 0.001;
    # mutant: call_workflow's RateLimited handler also takes BudgetExceeded, whose .decision is the step's too
    limiter = _limiter({"f/small": {"rpm_limit": 10}, "f/large": {"rpm_limit": 10}})
    ledger = BudgetLedger([Budget("cap", 0.001, "refuse")])
    executor, provider, log = _executor(limiter, ledger=ledger)
    with pytest.raises(BudgetExceeded) as caught:
        _run(executor)
    refused = caught.value
    assert not isinstance(refused, RateLimited) and not hasattr(refused, "run")
    assert (refused.model, refused.decision.task, refused.decision.basis, refused.attempts) == (
        "f/large", "check", "workflow", ())
    assert [model for model, _ in provider.calls] == ["f/small"]
    assert [(r["task"], r["model"], r.get("budget_event")) for r in log.records] == [
        ("extract", "f/small", None), ("check", "f/large", "refused")]
    assert ledger.spent_usd("cap") == (1000 * 0.2 + 100 * 0.6) / 1e6 and ledger.held_usd("cap") == 0.0
    # the limiter reserves before the ledger's hold and has no release, so the refused hold's request stays counted
    assert limiter.counts("f/large") == {"requests": 1, "tokens": CHECK_BOUND, "batch_requests": 0, "batch_tokens": 0}


# --- 7 v1.798: unchanged without a limiter -----------------------------------------------------------------------------

def _records(limiter, script):
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    executor, provider, log = _executor(limiter, script, ledger=ledger, router=_router(batchable=True))
    runs = [_run(executor, tags={"k": "v"}) for _ in range(2)]
    return (json.dumps(log.records), [run.routes for run in runs], [run.cost_usd for run in runs],
            [model for model, _ in provider.calls],
            [json.dumps(result.decision.to_dict()) for run in runs for result in run.results], ledger.spent_usd("w"))


@pytest.mark.parametrize("script", [SCRIPT, LARGE_DOWN], ids=["first", "fallback"])
def test_the_records_of_runs_with_no_limiter_and_with_one_that_refuses_nothing_are_equal(script):
    without = _records(None, script)
    roomy = _limiter({"f/small": {"rpm_limit": 100, "tpm_limit": 10 ** 6}, "f/large": {"rpm_limit": 100}})
    assert _records(roomy, script) == without
    assert "throttled" not in without[0] and '"workflow": "intake"' in without[0]
    assert roomy.counts("f/large") == {"requests": 2, "tokens": 2 * CHECK_BOUND, "batch_requests": 2,
                                       "batch_tokens": 2 * CHECK_BOUND}
    # f/small answers each extract step, and each check step that falls back to it
    assert roomy.counts("f/small")["requests"] == (4 if script is LARGE_DOWN else 2)


# --- 4.6 and 7 v1.798: the docstrings ----------------------------------------------------------------------------------

def _doc(obj):
    return " ".join(inspect.getdoc(obj).split())


def test_the_docstrings_name_a_workflow_under_a_limiter():
    # restated at v1.799 (row BUDGET2c3c), whose pair clause follows it
    assert _doc(Executor).count("from v1.798 each step of a ``.call_workflow`` run reserves at that step's own "
                                "bound, a step whose last entry tried is refused raising its ``RateLimited`` with "
                                "the run so far as ``.run``, and from v1.799 ") == 1
    assert _doc(Executor.call_workflow).count(
        "From v1.798, under a ``rate_limiter``, each step's route entries reserve at the step's own bound, its "
        "messages' estimated prompt tokens plus its task's expected output, batch when its task is ``batchable``, a "
        "refused entry moving the step on; a step whose last entry tried is refused raises that :class:`RateLimited`, "
        "its ``.run`` the :class:`WorkflowRun` so far, with the step as ``failed_step`` and the refusal as ``error`` "
        "(DESIGN 7 v1.798), while any other ``RateLimited`` propagates unchanged.") == 1
    assert _doc(WorkflowRun).count(
        "or from v1.798 the step a rate limiter refused and its :class:`RateLimited`, on the run that "
        "``.call_workflow`` raises it with as its ``.run`` (DESIGN 7 v1.798), else None.") == 1
    assert _doc(RateLimited).count(
        "``run``, None, is what ``Executor.call_workflow`` sets on the one it raises when a step's last entry tried "
        "is refused: the run so far (7 v1.798).") == 1
    assert not hasattr(Executor, "_unlimited")  # removed at v1.799 (row BUDGET2c3c), no method left refused


# --- the spec, CHANGELOG and Status lines ------------------------------------------------------------------------------

def test_design_and_changelog_state_v1_798_and_the_status_line_no_longer_holds_it():
    # one further from the end from v1.818 (row BUDGET6), whose sub-bullet ends 7
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet ends 7
    # named test_design_changelog_and_status_state_v1_798 until row T90 (at v1.808, review iter-697 nit 9's siblings):
    # v1.798's clause left the Status line at v1.803 (row DOC66), its CHANGELOG line staying
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    lines = seven.rstrip("\n").split("\n")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # forty-one further from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), one from v1.873 (row BUDGET7a); v1.799's sub-bullet (row BUDGET2c3c) follows it, from v1.800 (row T89) v1.800's, from
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    last = lines[-69]
    # v1.812 (row BUDGET3c) v1.812's, from v1.813 (row BUDGET4a) v1.813's, and from v1.814 (row BUDGET4b) v1.814's
    # ends 7
    assert last.startswith("  - v1.798 workflow steps under a rate limiter (row BUDGET2c3b, the second part of row "
                           "BUDGET2c3): `.call_workflow` on an executor with a limiter runs, ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-70].startswith("  - v1.797 a hand-off under a rate limiter (row BUDGET2c3a, ")
    for said in ("`rate_limiter.reserve(entry, tokens, batch=task.batchable)` before the entry's hold and its "
                 "provider call, `task` the step's own task and `tokens` that step's bound",
                 "its messages' estimated prompt tokens (v1.507), the `prompt_tokens` its `select` and its records "
                 "read, plus the step task's own expected output tokens, a step being routed with no slice "
                 "(restated at v1.801, row DOC65, review iter-694 should-fix 1: its `select` and its fallbacks' "
                 "`select` name none, so its decision's `slice` is None and a slice's `expected_output_tokens` "
                 "never enters the bound), the size the ledger's hold of the step reads (v1.595)",
                 "a `batchable` step's entries take the batch share while the run's other steps stay online",
                 "A step's cascade entry reserves its legs (v1.794) and its procedure entry each model call of its "
                 "handle (v1.795)",
                 "beside its `basis` `\"workflow\"` and its `workflow` and `workflow_run` tags",
                 "so its moves are its own and no record of a later step carries an earlier step's",
                 "`.decision`, the step's routed decision",
                 "and with `.run`, the `WorkflowRun` so far",
                 "`failed_step` the refused step and `error` the `RateLimited` itself",
                 "Only the step's own refusal gains `.run`, the one whose `.decision` is the step's routed decision: "
                 "any other `RateLimited` that leaves a step, one a provider, a check, a signal or a monitor raises, "
                 "a nested `.call_workflow`'s included, propagates unchanged",
                 "The run is raised and not returned",
                 "a caller that writes a run line (v1.710) for each returned run writes none for a throttled one",
                 "`WorkflowRun.error` is annotated `Optional[Exception]`",
                 "A step runs no shadow (v1.732)",
                 "Without a limiter every decision, record, budget record and exception keeps its v1.797 bytes",
                 "Tests (tests/test_workflow_rate_limits.py)"):
        assert last.count(said) == 1, said
    assert len(last.encode("utf-8")) <= 6_000 and last.isascii()
    [refused] = [x for x in lines if x.startswith("  - Refused before any `select`, ID or call, ")]
    assert refused.startswith("  - Refused before any `select`, ID or call, each `ValueError`: from v1.799 no call "
                              "method (row BUDGET2c3c). `.call_pair` and `.call_delegated` with a `harness` were "
                              "refused on an executor with a limiter from v1.792 to v1.798, ")  # restated at v1.799
    assert refused.count("`.call_workflow` was refused at v1.792 (`call_workflow cannot run under a rate_limiter in "
                         "this version`) and runs from v1.798 (below; row BUDGET2c3b). ") == 1
    assert design.count("which `.call` sets on the one it raises (row T86). From 7 v1.798 it also has `.run`, None, "
                        "which `.call_workflow` sets on the one it raises to the run so far (row BUDGET2c3b).") == 1
    eight1 = design[design.index("### 8.1 "):design.index("### 8.2 ")]
    assert eight1.count("on every attempt record of a `.call`, from 7 v1.797 of a `.call_delegated` hand-off (row "
                        "BUDGET2c3a), from 7 v1.798 of a `.call_workflow` step (row BUDGET2c3b), or from 7 v1.799 "
                        "of a `.call_pair` call") == 1  # restated at v1.799 (row BUDGET2c3c)
    for key in ("throttled", "throttle_moves"):
        assert eight1.count(f"| `{key}` | {'boolean' if key == 'throttled' else 'array'} | a `.call`'s, a "
                            f"`.call_pair`'s, a `.call_delegated` hand-off's or a `.call_workflow` step's attempt "
                            f"records once a `rate_limiter` has refused one of its entries | v1.792 |") == 1
    status = design.split("\n")[2]
    # v1.798's clause second from v1.799 (row BUDGET2c3c), third from v1.800 (row T89), fourth from v1.801 (row DOC65)
    # and fifth, the last, from v1.802 (row BUDGET2d1), when v1.797's left the line, and it left the line at v1.803
    # (row DOC66), its CHANGELOG line staying, as v1.799's did at v1.804 (row BUDGET2d2), so v1.800's ended it
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert status.count("(row BUDGET2c3c); v1.798, spec, code and tests: under a `rate_limiter`, "
                        "`.call_workflow` runs, ") == 0
    assert status.count("raising `RateLimited` with the run so far as `.run` (row BUDGET2c3b); v1.797, spec, code and "
                        "tests: ") == 0
    assert "with the run so far as `.run` (row BUDGET2c3b)" not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and status.isascii()
    assert "v1.793, spec, code and tests: " not in status  # v1.793's clause left the line at v1.798
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-407].startswith("- v1.798 (2026-12-04): spec, code and tests (4.6, 7, 8.1, row BUDGET2c, part "
                                    "BUDGET2c3b). Under a `rate_limiter`, `.call_workflow` runs: ")
    assert changelog[-407].endswith(" Without a limiter no route, decision, record, README transcript or evidence file "
                                  "changes.")


def test_design_and_changelog_state_v1_801_and_the_status_line_no_longer_holds_it():
    # named test_design_changelog_and_status_state_v1_801 until row T90 (at v1.808, review iter-697 nit 9's siblings):
    # v1.801's clause left the Status line at v1.806 (row CACHE6a), its CHANGELOG line staying
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    [bullet] = [x for x in seven.split("\n") if x.startswith("  - v1.798 workflow steps under a rate limiter (row ")]
    assert bullet.count("its messages' estimated prompt tokens (v1.507), the `prompt_tokens` its `select` and its "
                        "records read, plus the step task's own expected output tokens, a step being routed with no "
                        "slice (restated at v1.801, row DOC65, review iter-694 should-fix 1: its `select` and its "
                        "fallbacks' `select` name none, so its decision's `slice` is None and a slice's "
                        "`expected_output_tokens` never enters the bound), the size the ledger's hold of the step reads "
                        "(v1.595). So each step reserves at its own size and priority: ") == 1
    assert "routed slice" not in design and "when the slice states them" not in bullet  # the v1.798 words left
    # `.call_workflow`'s docstring already said its task's expected output at v1.798 (row DOC65 checked it)
    assert _doc(Executor.call_workflow).count("its messages' estimated prompt tokens plus its task's expected "
                                              "output, batch when its task is ``batchable``") == 1
    status = design.split("\n")[2]
    # from v1.802 (row BUDGET2d1) its clause was second, third from v1.803 (row DOC66), fourth from v1.804 (row BUDGET2d2)
    # and fifth, the last kept, at v1.805 (row FIT2)
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    # v1.801's clause ended the line at v1.805 (row FIT2) and left it at v1.806 (row CACHE6a), its CHANGELOG line
    # staying; named with the words it held until v1.806
    assert status.count("v1.801, docs and tests: DESIGN 7's v1.798 sub-bullet states a workflow step's bound") == 0
    # v1.796's clause left the line at v1.801, v1.797's at v1.802 (row BUDGET2d1), v1.798's at v1.803 (row DOC66),
    # v1.799's at v1.804 (row BUDGET2d2), v1.800's at v1.805 (row FIT2) and v1.801's at v1.806, so v1.802's ended it
    assert "v1.796, spec, code and tests: " not in status and status.isascii()
    assert "v1.797, spec, code and tests: " not in status and "v1.798, spec, code and tests: " not in status
    assert "v1.799, spec, code and tests: " not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-404].startswith("- v1.801 (2026-12-04): docs and tests (7, row DOC65, review iter-694 should-fix "
                                    "1). DESIGN 7's v1.798 sub-bullet states a workflow step's bound as its messages' "
                                    "estimated prompt tokens plus its task's own expected output tokens, a step being "
                                    "routed with no slice, ")
    assert changelog[-404].endswith(" No code behaviour, route, decision, record, README transcript or evidence file "
                                  "changes.")
    assert len(changelog[-404].encode("utf-8")) <= 600 and changelog[-404].isascii()
