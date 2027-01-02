"""DESIGN 7 v1.812 (row BUDGET3, part BUDGET3c, which closes it): a provider's HTTP 429 closes its model.

Under a `rate_limiter`, each provider call the executor makes through its provider that raises a `ProviderError`
whose `status` is 429 closes the model it called in the limiter (4.6 v1.811), for the error's `retry_after`
(6 v1.810) or, when it names none, the limiter's `close_s`, capped at its `max_close_s`. The attempt, its record and
the fallback stay as they are; until the close ends a later call meets the model as a throttle move with `limit`
"closed" and no provider call. A pair's harness error names no side and closes nothing. Committed ahead of the code
(v1.812 red commit): on v1.811 nothing closes a model, so every test that expects a close fails.
"""

import dataclasses
import inspect
import json
import re
from pathlib import Path

import pytest

from model_routing import (Cascade, Completion, Executor, FakeProvider, Model, Procedure, ProcedureResult,
                           ProviderError, RateLimited, RateLimiter, Registry, Router, Stats, Task, Variant)
from test_call_pair import FIRST, MESSAGES as PAIR_MESSAGES, SIDES, TS
from test_call_pair_budget import SECOND
from test_select_pair import LEAVES, ROOTS, router as pair_router
from test_workflow_rate_limits import MESSAGES as STEP_MESSAGES, SCRIPT as STEP_SCRIPT, _executor as step_executor
from test_workflow_rate_limits import _run as run_workflow

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MESSAGES = [{"role": "user", "content": "x"}]
CLOSED = {"entry": "f/a", "model": "f/a", "limit": "closed", "batch": False}

# fiction prices, USD per 1M tokens: f/a is the cheaper of two models that both clear, so it routes first and f/b
# falls back
A = Model("f/a", "fa", 1.0, 5.0, 100_000)
B = Model("f/b", "fb", 3.0, 15.0, 100_000)


class Log:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def _router(models=(A, B), tasks=None):
    stats = Stats()
    tasks = tasks or {"o": Task("o", 0.8), "s": Task("s", 0.8, shadow_rate=1.0, shadow_route="f/b")}
    for name in tasks:
        stats.add(name, "f/a", 95, 100)
        stats.add(name, "f/b", 98, 100)
    return Router(Registry(list(models)), tasks, stats)


def _ok(messages):
    return Completion("ok", 1000, 200)


def _busy(retry_after=None, status=429):
    def run(messages):
        raise ProviderError("too many requests", status, retry_after=retry_after)
    return run


def _limiter(**kwargs):
    clock = Clock()
    return RateLimiter({"f/a": {"rpm_limit": 100}, "f/b": {"rpm_limit": 100}}, clock=clock, **kwargs), clock


def _executor(limiter, script, router=None):
    log, ids = Log(), iter(f"c{i}" for i in range(100))
    provider = FakeProvider(script)
    executor = Executor(router or _router(), provider, monitor=log, clock=lambda: 0.0,
                        now=lambda: "2026-12-05T00:00:00Z", id_factory=lambda: next(ids), random=lambda: 0.0,
                        rate_limiter=limiter)
    return executor, provider, log


def _called(provider):
    return [model for model, _ in provider.calls]


def _call(executor, task="o", **kwargs):
    return executor.call(task, MESSAGES, prompt_tokens=10, **kwargs)


class Flaky:
    """f/a answers 429 on its first call only, then answers."""

    def __init__(self, retry_after=None, status=429):
        self.n, self.retry_after, self.status = 0, retry_after, status

    def __call__(self, messages):
        self.n += 1
        if self.n == 1:
            raise ProviderError("too many requests", self.status, retry_after=self.retry_after)
        return Completion("ok", 1000, 200)


# --- 7 v1.812: a 429 closes the model it called --------------------------------------------------------------------

def test_a_429_naming_30_s_moves_the_next_30_s_past_the_model_and_then_calls_it_again():
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": Flaky(30), "f/b": _ok})
    first = _call(executor)
    assert (first.model, _called(provider)) == ("f/b", ["f/a", "f/b"])
    assert [a.outcome for a in first.attempts] == ["error", "ok"]
    assert first.attempts[0].error == "ProviderError: too many requests"
    clock.now = 29.9
    second = _call(executor)
    assert (second.model, _called(provider)) == ("f/b", ["f/a", "f/b", "f/b"])
    assert [a.model for a in second.attempts] == ["f/b"]
    assert log.records[-1]["throttled"] is True and log.records[-1]["throttle_moves"] == [CLOSED]
    clock.now = 30.0
    third = _call(executor)
    assert (third.model, _called(provider)) == ("f/a", ["f/a", "f/b", "f/b", "f/a"])
    assert "throttled" not in log.records[-1]


def test_the_close_ends_where_the_limiter_says():
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": _busy(30), "f/b": _ok})
    clock.now = 5.0
    _call(executor)
    with pytest.raises(RateLimited) as caught:
        limiter.reserve("f/a", 0)
    assert (caught.value.limit, caught.value.until) == ("closed", 35.0)
    limiter.reserve("f/b", 0)  # the fallback is not closed


def test_a_429_naming_no_time_closes_for_the_default_minute():
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": Flaky(None), "f/b": _ok})
    _call(executor)
    clock.now = 59.9
    assert _call(executor).model == "f/b"
    clock.now = 60.0
    assert _call(executor).model == "f/a"
    assert _called(provider) == ["f/a", "f/b", "f/b", "f/a"]


def test_a_429_naming_no_time_closes_for_a_given_close_s():
    limiter, clock = _limiter(close_s=10)
    executor, provider, log = _executor(limiter, {"f/a": _busy(None), "f/b": _ok})
    _call(executor)
    with pytest.raises(RateLimited) as caught:
        limiter.reserve("f/a", 0)
    assert caught.value.until == 10.0


@pytest.mark.parametrize("seconds, until", [(3600, 300.0), (300.5, 300.0), (299.5, 299.5)])
def test_a_time_above_the_cap_is_capped(seconds, until):
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": _busy(seconds), "f/b": _ok})
    _call(executor)
    with pytest.raises(RateLimited) as caught:
        limiter.reserve("f/a", 0)
    assert caught.value.until == until


def test_max_close_s_caps_the_named_time():
    limiter, clock = _limiter(max_close_s=20)
    executor, provider, log = _executor(limiter, {"f/a": _busy(30), "f/b": _ok})
    _call(executor)
    with pytest.raises(RateLimited) as caught:
        limiter.reserve("f/a", 0)
    assert caught.value.until == 20.0


def test_a_429_naming_0_s_closes_nothing():
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": Flaky(0), "f/b": _ok})
    _call(executor)
    assert _call(executor).model == "f/a"
    assert _called(provider) == ["f/a", "f/b", "f/a"]


# 503 left this list at v1.871 (row HEALTH2): one naming a time closes from then (tests/test_executor_503_close.py)
@pytest.mark.parametrize("status", [500, 400, None, "429", 429.5, 429.0],
                         ids=["500", "400", "none", "str", "float", "float-equal"])  # review iter-713 should-fix 2
def test_any_other_status_closes_nothing(status):
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": Flaky(30, status), "f/b": _ok})
    _call(executor)
    assert _call(executor).model == "f/a"
    assert _called(provider) == ["f/a", "f/b", "f/a"]
    assert "throttled" not in log.records[-1]


def test_a_provider_error_with_no_status_attribute_closes_nothing():
    class Bare(ProviderError):
        def __init__(self):  # sets neither status nor retry_after
            Exception.__init__(self, "bare")

    def run(messages):
        raise Bare()

    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": run, "f/b": _ok})
    _call(executor)
    _call(executor)
    assert _called(provider) == ["f/a", "f/b", "f/a", "f/b"]


def test_a_429_with_no_retry_after_attribute_closes_for_the_default():
    class NoRetry(ProviderError):  # review iter-713 nit 3: the getattr default of retry_after
        def __init__(self):
            Exception.__init__(self, "too many requests")
            self.status = 429

    def run(messages):
        raise NoRetry()

    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": run, "f/b": _ok})
    _call(executor)
    with pytest.raises(RateLimited) as caught:
        limiter.reserve("f/a", 0)
    assert caught.value.until == 60.0


class Loud(ProviderError):
    """A provider error whose status and retry_after raise when read (review iter-713 nits 2 and 4)."""

    def __init__(self):
        Exception.__init__(self, "loud")

    @property
    def status(self):
        raise LookupError("status read")

    @property
    def retry_after(self):
        raise LookupError("retry_after read")


def _loud(messages):
    raise Loud()


def test_with_no_limiter_neither_attribute_is_read():
    executor, provider, log = _executor(None, {"f/a": _loud, "f/b": _ok})
    result = _call(executor)
    assert (result.model, result.attempts[0].error) == ("f/b", "Loud: loud")


def test_under_a_limiter_an_attribute_that_raises_leaves_the_call_with_no_record():
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": _loud, "f/b": _ok})
    with pytest.raises(LookupError, match="status read"):
        _call(executor)
    assert (_called(provider), log.records) == (["f/a"], [])


@pytest.mark.parametrize("value", ["30", -1.0, float("nan"), float("inf"), True, 10 ** 400],
                         ids=["str", "negative", "nan", "inf", "bool", "huge-int"])
def test_a_retry_after_its_own_check_refuses_is_read_as_none(value):
    class Odd(ProviderError):
        def __init__(self):
            super().__init__("too many requests", 429)
            self.retry_after = value  # set after construction, past ProviderError's check

    def run(messages):
        raise Odd()

    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": run, "f/b": _ok})
    _call(executor)
    with pytest.raises(RateLimited) as caught:
        limiter.reserve("f/a", 0)
    assert caught.value.until == 60.0


def test_a_429_without_a_limiter_closes_nothing():
    executor, provider, log = _executor(None, {"f/a": Flaky(30), "f/b": _ok})
    _call(executor)
    assert _call(executor).model == "f/a"
    assert _called(provider) == ["f/a", "f/b", "f/a"]


def test_the_429_calls_records_and_result_are_equal_with_no_limiter_and_with_one():
    runs = []
    for limiter in (None, _limiter()[0]):
        executor, provider, log = _executor(limiter, {"f/a": _busy(30), "f/b": _ok})
        result = _call(executor)
        runs.append((json.dumps(log.records, sort_keys=False), result.text, result.model, result.attempts))
    assert runs[0] == runs[1]


def test_a_model_the_limiter_holds_no_limit_for_closes_too():
    clock = Clock()
    limiter = RateLimiter({}, clock=clock)
    executor, provider, log = _executor(limiter, {"f/a": Flaky(30), "f/b": _ok})
    _call(executor)
    assert _call(executor).model == "f/b"
    assert log.records[-1]["throttle_moves"] == [CLOSED]


def test_a_variant_closes_its_base_under_from_registry():
    base = Model("f/a", "fa", 1.0, 5.0, 100_000, rpm_limit=100)
    low = dataclasses.replace(base, id="f/a@low", variant=Variant("low"))
    registry = Registry([base, low, B])
    clock = Clock()
    limiter = RateLimiter.from_registry(registry, clock=clock)
    tasks = {"o": Task("o", 0.8)}
    stats = Stats()
    stats.add("o", "f/a@low", 95, 100)
    stats.add("o", "f/b", 98, 100)
    router = Router(registry, tasks, stats)
    log, ids = Log(), iter(f"c{i}" for i in range(10))
    provider = FakeProvider({"f/a@low": _busy(30), "f/b": _ok})
    executor = Executor(router, provider, monitor=log, clock=lambda: 0.0, now=lambda: "2026-12-05T00:00:00Z",
                        id_factory=lambda: next(ids), random=lambda: 0.0, rate_limiter=limiter)
    assert _call(executor).attempts[0].model == "f/a@low"
    with pytest.raises(RateLimited) as caught:
        limiter.reserve("f/a", 0)
    assert (caught.value.model, caught.value.limit, caught.value.until) == ("f/a", "closed", 30.0)


# --- every call path that calls the provider ------------------------------------------------------------------------

def test_a_cascades_cheap_leg_429_closes_the_cheap_model():
    cascade = Cascade("f/c", "f/s", "sig")
    cid = "f/c>f/s@sig"
    models = [Model("f/c", "fc", 1.0, 2.0, 100_000), Model("f/s", "fs", 10.0, 30.0, 100_000),
              Model("f/p", "fp", 8.0, 24.0, 100_000)]
    stats = Stats()
    stats.add("t", "f/c", 60, 100)
    stats.add("t", "f/s", 98, 100)
    stats.add("t", "f/p", 90, 100)
    stats.add("t", cid, 95, 100, escalated=20)
    router = Router(Registry(models), {"t": Task("t", 0.8, cascades=(cascade,))}, stats)
    clock = Clock()
    limiter = RateLimiter({}, clock=clock)
    executor, provider, log = _executor(limiter, {"f/c": _busy(30), "f/s": _ok, "f/p": _ok}, router)
    signals = {"sig": lambda text: False}
    first = _call(executor, "t", signals=signals)
    assert (first.model, _called(provider)) == ("f/s", ["f/c", "f/s"])  # the 429 hands the call up, as before
    second = _call(executor, "t", signals=signals)
    assert _called(provider)[2:] == ["f/p"]  # the cheap leg refused, so the call moves to the next entry
    assert second.model == "f/p"
    assert log.records[-1]["throttle_moves"] == [{"entry": cid, "model": "f/c", "limit": "closed", "batch": False}]


def test_a_cascades_strong_leg_429_closes_the_strong_model():
    # review iter-713 nit 5: the strong leg's call takes the same path
    cascade = Cascade("f/c", "f/s", "sig")
    cid = "f/c>f/s@sig"
    models = [Model("f/c", "fc", 1.0, 2.0, 100_000), Model("f/s", "fs", 10.0, 30.0, 100_000),
              Model("f/p", "fp", 8.0, 24.0, 100_000)]
    stats = Stats()
    stats.add("t", "f/c", 60, 100)
    stats.add("t", "f/s", 98, 100)
    stats.add("t", "f/p", 90, 100)
    stats.add("t", cid, 95, 100, escalated=20)
    router = Router(Registry(models), {"t": Task("t", 0.8, cascades=(cascade,))}, stats)
    limiter = RateLimiter({}, clock=Clock())
    executor, provider, log = _executor(limiter, {"f/c": _ok, "f/s": _busy(30), "f/p": _ok}, router)
    signals = {"sig": lambda text: True}  # every cheap answer hands the call up
    assert _call(executor, "t", signals=signals).model == "f/p"
    assert _called(provider) == ["f/c", "f/s", "f/p"]
    assert _call(executor, "t", signals=signals).model == "f/p"
    assert _called(provider)[3:] == ["f/c", "f/p"]  # the strong leg refused after the hand-up
    assert log.records[-1]["throttle_moves"] == [{"entry": cid, "model": "f/s", "limit": "closed", "batch": False}]


def test_a_procedures_429_closes_its_model_and_its_retry_is_refused_into_fn():
    pid = "proc:poll@v1+f/m"
    models = [Model("f/m", "fm", 1.0, 2.0, 100_000), Model("f/b", "fb", 10.0, 30.0, 100_000)]
    stats = Stats()
    stats.add("t", "f/b", 98, 100)
    stats.add("t", pid, 95, 100, cost_usd=0.02)
    router = Router(Registry(models), {"t": Task("t", 0.8)}, stats)
    seen = []

    def fn(value, call):
        for _ in range(2):
            try:
                return ProcedureResult(call(value))
            except (ProviderError, RateLimited) as exc:
                seen.append(type(exc).__name__)
        return ProcedureResult("gave up")

    proc = Procedure("poll", "v1", fn, max_model_calls=2, max_tool_calls=0, model="f/m")
    limiter = RateLimiter({}, clock=Clock())
    executor, provider, log = _executor(limiter, {"f/m": _busy(30), "f/b": _ok}, router)
    result = _call(executor, "t", procedures=[proc])
    assert seen == ["ProviderError", "RateLimited"]
    assert _called(provider) == ["f/m"]  # the retry never reached the provider
    assert result.text == "gave up"


def test_a_shadows_429_closes_the_shadow_model():
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": _ok, "f/b": _busy(30)})
    assert _call(executor, "s").model == "f/a"
    assert _called(provider) == ["f/a", "f/b"]  # the routed call, then its shadow on f/b
    with pytest.raises(RateLimited) as caught:
        limiter.reserve("f/b", 0)
    assert (caught.value.limit, caught.value.until) == ("closed", 30.0)
    _call(executor, "s")
    assert _called(provider) == ["f/a", "f/b", "f/a"]  # the next shadow is shed


def test_a_hand_offs_429_closes_its_entry():
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": Flaky(30), "f/b": _ok})

    def hand_off():
        decision = executor.router.decide_delegation("o", "f/b", "cost_effective", context_tokens=5000,
                                                     brief_tokens=100, result_tokens=20)
        assert (decision.route.primary, decision.route.fallbacks) == ("f/a", ("f/b",))
        return executor.call_delegated(decision, MESSAGES)

    assert hand_off().model == "f/b"
    assert hand_off().model == "f/b"
    assert _called(provider) == ["f/a", "f/b", "f/b"]
    assert log.records[-1]["throttle_moves"] == [CLOSED]


def test_a_workflow_steps_429_closes_its_model():
    # review iter-713 should-fix 3: a step runs its entries through .call's, so its provider call closes too
    limiter = RateLimiter({}, clock=Clock())
    script = {"f/small": STEP_SCRIPT["f/small"], "f/large": _busy(30)}
    executor, provider, log = step_executor(limiter, script)
    run_workflow(executor)
    assert _called(provider).count("f/large") == 1
    with pytest.raises(RateLimited) as caught:
        limiter.reserve("f/large", 0)
    assert (caught.value.limit, caught.value.until) == ("closed", 30.0)
    before = len(provider.calls)
    run_workflow(executor)
    assert "f/large" not in _called(provider)[before:]
    assert {"entry": "f/large", "model": "f/large", "limit": "closed", "batch": False} in \
        log.records[-1]["throttle_moves"]
    assert STEP_MESSAGES["check"][0]["content"] == "check them"


def test_a_pairs_harness_429_closes_nothing():
    clock = Clock()
    limiter = RateLimiter({model: {"rpm_limit": 100} for model in ROOTS + LEAVES}, clock=clock)
    calls = []

    def harness(root, leaf, messages):
        calls.append(f"{root}+{leaf}")
        if f"{root}+{leaf}" == FIRST and len(calls) == 1:
            raise ProviderError("too many requests", 429, retry_after=30)
        return {"text": "answer", **SIDES}

    ids = iter(f"call-{i}" for i in range(10))
    executor = Executor(pair_router(), FakeProvider({}), clock=lambda: 0.0, now=lambda: TS,
                        id_factory=lambda: next(ids), rate_limiter=limiter)
    assert executor.call_pair("t", ROOTS, LEAVES, PAIR_MESSAGES, harness).model == SECOND
    assert executor.call_pair("t", ROOTS, LEAVES, PAIR_MESSAGES, harness).model == FIRST
    assert calls == [FIRST, SECOND, FIRST]
    root, leaf = FIRST.split("+")
    limiter.reserve(root, 0)
    limiter.reserve(leaf, 0)


# --- the docstrings and the spec ------------------------------------------------------------------------------------

def test_the_docstrings_name_the_close():
    executor_doc = " ".join(inspect.getdoc(Executor).split())
    call_doc = " ".join(inspect.getdoc(Executor.call).split())
    assert executor_doc.count("from v1.812 a provider call that raises a ``ProviderError`` whose ``status`` is 429 "
                              "closes the model it called in the limiter") == 1
    # "the limiter's ``close_s``, capped at ``max_close_s``" until v1.874 (row T126, review iter-785 nit 3)
    assert call_doc.count("A ``ProviderError`` whose ``status`` is 429 closes the model called in the limiter for "
                          "its ``retry_after`` or a :class:`RateLimiter`'s ``close_s``, capped at its "
                          "``max_close_s`` (DESIGN 7 v1.812).") == 1


def test_design_7_states_v1_812():
    # one further from the end from v1.818 (row BUDGET6), whose sub-bullet ends 7
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet ends 7
    # named test_design_7_states_v1_812_last until v1.813 (row BUDGET4a), whose sub-bullet follows it, and from
    # v1.814 (row BUDGET4b) v1.814's
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    lines = seven.rstrip("\n").split("\n")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    assert lines[-66].startswith("  - v1.812 a 429 closes its model (row BUDGET3, part BUDGET3c, which closes it): ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-67].startswith("  - v1.800 a pair route under a limiter and a budget (row T89, ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-64].startswith("  - v1.813 a refused call's ID (row BUDGET4, part BUDGET4a): ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-63].startswith("  - v1.814 a call refused whole leaves a record (row BUDGET4, part BUDGET4b): ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # one further from the end of 7 from v1.871 (row HEALTH2), whose sub-bullet follows v1.812's
    # forty-one further from the end of 7 from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), whose
    # bullets
    # and sub-bullets end it
    bullet = lines[-66]  # one further from the end of 7 from v1.873 (row BUDGET7a), whose sub-bullet follows v1.821's
    assert bullet.isascii()
    for words in ("whose `status` is the int 429 calls `rate_limiter.close(model, seconds)` (4.6 v1.811)",
                  "`seconds` is the error's `retry_after` (6 v1.810), or None when it names none",
                  "capped at the limiter's `max_close_s` (300 by default)",
                  "before the ledger settles the call's hold (v1.595) and before any record",
                  "a pair's 429 closes nothing",
                  "a `retry_after` that `ProviderError`'s own check refuses",
                  "A 429 naming 0 seconds closes nothing",
                  "keeps its v1.811 bytes",
                  "Tests (tests/test_executor_rate_limit_close.py): "):
        assert bullet.count(words) == 1, words


def test_changelog_line_v1_812():
    # one further from the end from v1.820 (row DOC67), whose CHANGELOG line ends the file
    # one further from the end from v1.819 (row T99), whose CHANGELOG line ends the file
    # one further from the end from v1.818 (row BUDGET6), whose CHANGELOG line ends the file
    # one further from the end from v1.817 (row T97), whose CHANGELOG line ends the file
    # one further from the end from v1.816 (row BUDGET5), whose CHANGELOG line ends the file
    changelog = CHANGELOG.read_text(encoding="utf-8").split("\n")
    line = [x for x in changelog if x.startswith("- v1.812 (")]
    assert len(line) == 1
    assert line[0].startswith("- v1.812 (2026-12-05): spec, code and tests (7, row BUDGET3, part BUDGET3c, which "
                              "closes it). ")
    assert line[0].isascii() and len(line[0].encode("utf-8")) <= 600
    # v1.813's follows (row BUDGET4a), v1.814's (row BUDGET4b), v1.815's (row BUDGET4c), v1.816's (row BUDGET5),
    # v1.817's (row T97), v1.818's (row BUDGET6) and v1.819's (row T99)
    # one further from the end from v1.821 (row T100), whose CHANGELOG line ends the file
    # one further from the end from v1.822 (row E28a), whose CHANGELOG line ends the file
    # one further from the end from v1.823 (row T101), whose CHANGELOG line ends the file
    # one further from the end from v1.824 (row E28b), whose CHANGELOG line ends the file
    # one further from the end from v1.825 (row E28c), whose CHANGELOG line ends the file
    # one further from the end from v1.826 (row DOC68), whose CHANGELOG line ends the file
    # one further from the end from v1.827 (row DOC69a), whose CHANGELOG line ends the file
    # one further from the end from v1.828 (row DOC69b), whose CHANGELOG line ends the file
    # one further from the end from v1.829 (row DOC69c), whose CHANGELOG line ends the file
    # one further from the end from v1.830 (row T102), whose CHANGELOG line ends the file
    # one further from the end from v1.831 (row T103), whose CHANGELOG line ends the file
    # one further from the end from v1.832 (row E28d), whose CHANGELOG line ends the file
    # one further from the end from v1.833 (row CI39), whose CHANGELOG line ends the file
    # one further from the end from v1.834 (row T104), whose CHANGELOG line ends the file
    # one further from the end from v1.835 (row T105), whose CHANGELOG line ends the file
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    assert CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-391] == line[0]


def test_v1_812s_clause_left_the_status_line():
    # named test_the_status_line_leads_with_v1_812 until v1.813 (row BUDGET4a), whose clause led it; third from
    # v1.814 (row BUDGET4b), fourth from v1.815 (row BUDGET4c); test_the_status_line_holds_v1_812 until v1.817 (row
    # T97), whose clause took the line's fifth place from it
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    assert "; v1.812, " not in status and "a provider's HTTP 429 closes the model it called" not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and status.isascii()
    # the version the line opens with moved to v1.824 at v1.824 (row E28b), to v1.825 at v1.825 (row E28c), whose
    # clause opens with CI, to v1.826 at v1.826 (row DOC68), to v1.827 at v1.827 (row DOC69a), to v1.828 at v1.828
    # (row DOC69b), to v1.829 at v1.829 (row DOC69c), to v1.830 at v1.830 (row T102), to v1.831 at v1.831 (row
    # T103), to v1.832 at v1.832 (row E28d), to v1.833 at v1.833 (row CI39), to v1.834 at v1.834 (row T104), to
    # v1.835 at v1.835 (row T105), to v1.836 at v1.836 (row HEALTH1a), to v1.837 at v1.837 (row T107) and to v1.838
    # at v1.838 (row T108), to v1.839 at v1.839 (row HEALTH1b), to v1.840 at v1.840 (row HEALTH1c) and to v1.841 at
    # v1.841 (row T109) and to v1.842 at v1.842 (row CI40) and to v1.843 at v1.843 (row T110) and to v1.844 at v1.844
    # (row E28e) and to v1.845 at v1.845 (row T111)
    # and to v1.846 at v1.846 (row CI25), to v1.847 at v1.847 (row T112), to v1.848 at v1.848 (row T113), to
    # v1.849 at v1.849 (row T114) and to v1.850 at v1.850 (row DOC70) and to v1.851 at v1.851 (row T115) and to
    # v1.852 at v1.852 (row T116) and to v1.853 at v1.853 (row T117) and to v1.854 at v1.854 (row E28f) and to v1.855
    # at v1.855 (row T119) and to v1.856 at v1.856 (row T120) and to v1.857 at v1.857 (row E29a) and to v1.858 at
    # v1.858 (row E29b) and to v1.859 at v1.859 (row T121) and to v1.860 at v1.860 (row T122) and to v1.861 at
    # v1.861 (row E29c) and to v1.862 at v1.862 (row DOC71) and to v1.863 at v1.863 (row E30a) and to v1.864 at
    # v1.864 (row T124) and to v1.865 at v1.865 (row DOC75) and to v1.866 at v1.866 (row T125), whose clause's kind
    # is `tests`, so the kinds read gain it, and to v1.867 at v1.867 (row E30b), and to v1.868 at v1.868 (row E30c)
    # and to v1.869 at v1.869 (row DOC72) and to v1.870 at v1.870 (row DOC73)
    leads = re.findall(r"(?:^Status: v1[.]1202, 2027-01-02 [(]|; )(v1[.][0-9]+), (?:spec|docs|CI|tests)", status)
    assert leads == ["v1.1202", "v1.1201", "v1.1200", "v1.1199", "v1.1198"]
