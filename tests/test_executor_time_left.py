"""DESIGN 7 v1.884 (row DEADLINE1, part DEADLINE1c2): the executor passes a call's time left to its provider.

On a `.call` with a `deadline_s`, each provider call of a route entry, a plain entry's, a cascade's cheap and strong
legs and each model call of a procedure's handle, takes its time left, `deadline_s` less the time since the call's
first read, at the clock read the executor already makes right before the provider call for its latency, and passes
it as `time_left_s` only when the provider's `complete` names that keyword (by signature). A time left at or below 0
makes no provider call: the attempt is `error`. A time left that is not finite passes no keyword. Without a deadline
no signature is read and every call is as at v1.883. Committed ahead of the code (v1.884 red commit): on v1.883 the
executor passes no time left, so every test that reads one, or a call not made, fails, and so does the docstring test.
"""

import math
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetLedger, Completion, Executor, FakeProvider, Model,
                           OpenAICompatibleProvider, ProcedureResult, ProviderError, RateLimiter, Registry, Router,
                           Stats, Task, Variant, billing_bound)
from model_routing import executor as executor_module
from test_cascade_rate_limits import CID, _router as cascade_router
from test_executor_health import MESSAGES, Clock, Log, _called, _down, _ok, _router
from test_procedure_rate_limits import PID, SMALL, _proc, _router as procedure_router
from test_provider_time_left import BASE, PIECES, Chunked

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
NONE_LEFT = "ProviderError: deadline of 10.0 s reached before the provider call"


class _Absent:
    def __repr__(self):
        return "ABSENT"


ABSENT = _Absent()  # the default of Timed.complete's time_left_s: the executor passed none


class Timed(FakeProvider):
    """A ``FakeProvider`` whose ``complete`` takes ``time_left_s``; ``lefts`` holds each call's model and value."""

    def __init__(self, script):
        super().__init__(script)
        self.lefts = []

    def complete(self, model_id, messages, timeout_s, *, options=None, time_left_s=ABSENT):
        self.lefts.append((model_id, time_left_s))
        return super().complete(model_id, messages, timeout_s, options=options)


class Kwargs(FakeProvider):
    """A ``FakeProvider`` whose ``complete`` takes ``**kwargs`` alone; ``kwargs`` holds each call's."""

    def __init__(self, script):
        super().__init__(script)
        self.kwargs = []

    def complete(self, model_id, messages, timeout_s, **kwargs):
        self.kwargs.append(dict(kwargs))
        return super().complete(model_id, messages, timeout_s)


class Unreadable:
    """A callable whose signature ``inspect.signature`` cannot read: it raises ``error``."""

    def __init__(self, inner, error):
        self.inner, self.error, self.kwargs = inner, error, []

    @property
    def __signature__(self):
        raise self.error

    def __call__(self, model_id, messages, timeout_s, **kwargs):
        self.kwargs.append(dict(kwargs))
        return self.inner(model_id, messages, timeout_s)


class Reads:
    """A clock that returns its values in turn and fails a read past them."""

    def __init__(self, *values):
        self.values, self.reads = list(values), 0

    def __call__(self):
        if self.reads == len(self.values):
            raise AssertionError(f"clock read {self.reads + 1} past the {len(self.values)} expected")
        self.reads += 1
        return self.values[self.reads - 1]


def _slow(clock, seconds, then):
    """A script entry whose provider call takes ``seconds`` on ``clock`` before it answers as ``then`` does."""
    def run(messages):
        clock.now += seconds
        return then(messages)
    return run


def _executor(provider, clock, router=None, **kwargs):
    log, ids = Log(), iter(f"c{i}" for i in range(1000))
    executor = Executor(router or _router(), provider, monitor=log, clock=clock, now=lambda: "2026-12-09T00:00:00Z",
                        id_factory=lambda: next(ids), random=lambda: 0.0, **kwargs)
    return executor, log


def _attempts(records):
    return [r for r in records if "outcome" in r]


# --- the time left reaches the provider ----------------------------------------------------------------------------

def test_a_plain_entry_and_the_next_one_after_a_failure_get_their_time_left():
    clock = Clock()
    clock.now = 100.0  # the time left is the deadline less the time since the call's first read
    provider = Timed({"f/a": _slow(clock, 4.0, _down), "f/b": _ok})
    executor, log = _executor(provider, clock)
    assert executor.call("o", MESSAGES, deadline_s=10.0).model == "f/b"
    assert provider.lefts == [("f/a", 10.0), ("f/b", 6.0)]
    assert all(type(left) is float for _, left in provider.lefts)


def test_an_int_deadline_passes_a_float():
    clock = Clock()
    provider = Timed({"f/a": _ok})
    executor, log = _executor(provider, clock)
    executor.call("o", MESSAGES, deadline_s=7)
    assert provider.lefts == [("f/a", 7.0)] and type(provider.lefts[0][1]) is float


def test_a_cascade_s_cheap_and_strong_legs_get_their_time_left():
    # under cost_effective the route is (the cascade, f/p, f/s); a truthy signal hands the call up to f/s
    clock = Clock()
    clock.now = 50.0
    provider = Timed({"f/c": _slow(clock, 3.0, _ok), "f/s": _ok, "f/p": _ok})
    executor, log = _executor(provider, clock, router=cascade_router())
    result = executor.call("t", MESSAGES, "cost_effective", signals={"sig": lambda text: True}, prompt_tokens=1000,
                           deadline_s=10.0)
    assert result.model == "f/s" and provider.lefts == [("f/c", 10.0), ("f/s", 7.0)]
    assert [(r["model"], r["cascade"], r["escalated"]) for r in _attempts(log.records)] == [
        ("f/c", CID, True), ("f/s", CID, True)]


def test_each_model_call_of_a_procedure_gets_its_time_left():
    # under cost_effective with f/b excluded the route is (the procedure)
    clock = Clock()
    provider = Timed({"f/m": _slow(clock, 2.0, _ok)})
    executor, log = _executor(provider, clock, router=procedure_router())
    procedures = [_proc(lambda value, call: ProcedureResult(call(SMALL) + call(SMALL)))]
    result = executor.call("t", MESSAGES, "cost_effective", procedures=procedures, exclude_models=["f/b"],
                           deadline_s=10.0)
    assert result.model == PID and result.text == "okok"
    assert provider.lefts == [("f/m", 10.0), ("f/m", 8.0)]


# a router whose one model holds provider options, an output maximum among them, so a strict budget can hold it
O, Q = "f/o@capped", "f/q@capped"
OPT = Model(O, "fo", 1.0, 2.0, 100_000,
            variant=Variant("capped", provider_options={"max_tokens": 100, "temperature": 0.5}))
TOP = Model(Q, "fq", 4.0, 8.0, 100_000, variant=Variant("capped", provider_options={"max_tokens": 100}))


def _options_router():
    stats = Stats()
    for model, successes in ((O, 95), (Q, 97)):
        stats.add("o", model, successes, 100)
    return Router(Registry([OPT, TOP]), {"o": Task("o", 0.8)}, stats)


def test_a_route_with_provider_options_passes_them_and_the_time_left():
    clock = Clock()
    provider = Timed({O: _ok})
    executor, log = _executor(provider, clock, router=_options_router())
    assert executor.call("o", MESSAGES, deadline_s=10.0).model == O
    assert provider.call_options == [{"max_tokens": 100, "temperature": 0.5}]
    assert provider.lefts == [(O, 10.0)]


# --- a provider without the keyword --------------------------------------------------------------------------------

def _clock_reads(provider_class):
    clock = Clock()
    provider = provider_class({"f/a": _slow(clock, 4.0, _down), "f/b": _ok})
    executor, log = _executor(provider, clock)
    result = executor.call("o", MESSAGES, deadline_s=10.0)
    return provider, log, result, clock.reads


def test_a_fake_provider_is_called_as_before_and_reads_the_clock_as_often():
    plain, plain_log, plain_result, plain_reads = _clock_reads(FakeProvider)
    timed, timed_log, timed_result, timed_reads = _clock_reads(Timed)
    assert _called(plain) == _called(timed) == ["f/a", "f/b"] and plain.call_options == [None, None]
    assert plain_reads == timed_reads == 7  # the start read, then per entry the loop read and two attempt reads
    assert plain_log.records == timed_log.records and plain_result == timed_result


def test_a_provider_without_the_keyword_is_called_with_no_time_left_too():
    clock = Reads(0.0, 5.0, 10.0, 11.0)  # the first read, the loop's for f/a, f/a's start read and its end read
    provider = FakeProvider({"f/a": _ok})
    executor, log = _executor(provider, clock)
    assert executor.call("o", MESSAGES, deadline_s=10.0).model == "f/a"
    assert _called(provider) == ["f/a"] and clock.reads == 4


def test_a_provider_whose_complete_takes_kwargs_alone_gets_no_keyword():
    provider, log, result, reads = _clock_reads(Kwargs)
    assert result.model == "f/b" and provider.kwargs == [{}, {}]


class Kinds(FakeProvider):
    """``FakeProvider`` subclasses whose ``complete`` names ``time_left_s`` in each kind (review iter-798
    should-fix 3); ``got`` holds what each call received for it, ``None`` when it received nothing."""

    def __init__(self, script):
        super().__init__(script)
        self.got = []


class ByKeyword(Kinds):
    def complete(self, model_id, messages, timeout_s, time_left_s=None, options=None):
        self.got.append(time_left_s)
        return FakeProvider.complete(self, model_id, messages, timeout_s, options=options)


class PositionalOnly(Kinds):
    def complete(self, model_id, messages, timeout_s, time_left_s=None, /):
        self.got.append(time_left_s)
        return FakeProvider.complete(self, model_id, messages, timeout_s)


class Star(Kinds):
    def complete(self, model_id, messages, timeout_s, *time_left_s, options=None):
        self.got.append(time_left_s or None)
        return FakeProvider.complete(self, model_id, messages, timeout_s, options=options)


class StarStar(Kinds):
    def complete(self, model_id, messages, timeout_s, **time_left_s):
        self.got.append(time_left_s or None)
        return FakeProvider.complete(self, model_id, messages, timeout_s)


@pytest.mark.parametrize("kind, got", [(ByKeyword, [10.0, 6.0]), (PositionalOnly, [None, None]),
                                       (Star, [None, None]), (StarStar, [None, None])],
                         ids=["positional-or-keyword", "positional-only", "star", "star-star"])
def test_only_a_time_left_s_a_keyword_can_pass_is_given_one(kind, got):
    provider, log, result, reads = _clock_reads(kind)
    assert result.model == "f/b" and provider.got == got and reads == 7


@pytest.mark.parametrize("error", [ValueError("no signature"), TypeError("not a signature")],
                         ids=["value-error", "type-error"])
def test_a_provider_whose_signature_cannot_be_read_is_called_as_before(error):
    clock = Clock()
    inner = FakeProvider({"f/a": _slow(clock, 4.0, _down), "f/b": _ok})
    provider = FakeProvider({})
    provider.complete = Unreadable(inner.complete, error)
    executor, log = _executor(provider, clock)
    assert executor.call("o", MESSAGES, deadline_s=10.0).model == "f/b"
    assert provider.complete.kwargs == [{}, {}] and _called(inner) == ["f/a", "f/b"]


# --- no time left ----------------------------------------------------------------------------------------------------

def test_a_plain_entry_reached_with_no_time_left_makes_no_provider_call():
    # reads: the call's first (0.0), the loop's for f/a (5.0, let through), f/a's start read (10.0: none left, so no
    # second read), the loop's for f/b (10.0: cut)
    clock = Reads(0.0, 5.0, 10.0, 10.0)
    provider = Timed({"f/a": _ok, "f/b": _ok, "f/c": _ok})
    executor, log = _executor(provider, clock)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=10.0)
    assert provider.calls == [] and provider.lefts == [] and clock.reads == 4
    [attempt] = raised.value.attempts
    assert (attempt.model, attempt.outcome, attempt.error, attempt.latency_ms) == ("f/a", "error", NONE_LEFT, 0.0)
    assert (attempt.input_tokens, attempt.output_tokens, attempt.cost_usd) == (0, 0, 0.0)
    assert raised.value.deadline_cut == ("f/b", "f/c")
    assert str(raised.value) == "all 1 routed models failed for task 'o'; 2 not tried past the deadline"
    [record] = _attempts(log.records)
    assert (record["model"], record["outcome"], record["error"], record["latency_ms"], record["final"]) == (
        "f/a", "error", NONE_LEFT, 0.0, False)
    assert log.records[-1]["deadline_cut"] == ["f/b", "f/c"]


@pytest.mark.parametrize("start", [10.5, math.inf], ids=["past", "inf"])
def test_a_time_left_below_0_makes_no_provider_call_either(start):
    clock = Reads(0.0, 5.0, start, 10.5)
    provider = Timed({"f/a": _ok, "f/b": _ok, "f/c": _ok})
    executor, log = _executor(provider, clock)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=10.0)
    assert provider.calls == [] and [a.error for a in raised.value.attempts] == [NONE_LEFT]


def test_no_time_left_counts_nothing_toward_the_health_rule():
    # the first call's f/a attempt is made with no time left; with open_after_errors=1 a provider error would open it
    clock = Reads(0.0, 5.0, 10.0, 10.0, 20.0, 20.0, 20.0)
    provider = Timed({"f/a": _ok, "f/b": _ok, "f/c": _ok})
    executor, log = _executor(provider, clock, open_after_errors=1)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, deadline_s=10.0)
    assert executor.call("o", MESSAGES).model == "f/a"  # not open: the provider was never called
    assert _called(provider) == ["f/a"] and provider.lefts == [("f/a", ABSENT)]


def test_a_cascade_s_strong_leg_reached_with_no_time_left_is_not_made():
    clock = Clock()
    provider = Timed({"f/c": _slow(clock, 12.0, _ok), "f/s": _ok, "f/p": _ok})
    executor, log = _executor(provider, clock, router=cascade_router())
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("t", MESSAGES, "cost_effective", signals={"sig": lambda text: True}, prompt_tokens=1000,
                      deadline_s=10.0)
    assert provider.lefts == [("f/c", 10.0)] and _called(provider) == ["f/c"]
    assert [(a.model, a.outcome, a.error) for a in raised.value.attempts] == [
        ("f/c", "ok", None), ("f/s", "error", NONE_LEFT)]
    assert raised.value.deadline_cut == ("f/p", "f/s")


def test_a_cascade_s_cheap_leg_reached_with_no_time_left_hands_up_to_a_strong_leg_with_none_either():
    clock = Reads(0.0, 5.0, 10.0, 10.0, 10.0)  # first, loop, cheap start, strong start, loop for f/p (cut)
    provider = Timed({"f/c": _ok, "f/s": _ok, "f/p": _ok})
    executor, log = _executor(provider, clock, router=cascade_router())
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("t", MESSAGES, "cost_effective", signals={"sig": lambda text: False}, prompt_tokens=1000,
                      deadline_s=10.0)
    assert provider.calls == [] and clock.reads == 5
    assert [(a.model, a.error) for a in raised.value.attempts] == [("f/c", NONE_LEFT), ("f/s", NONE_LEFT)]
    assert [(r["model"], r["escalated"]) for r in _attempts(log.records)] == [("f/c", True), ("f/s", True)]


def test_a_procedure_s_model_call_with_no_time_left_raises_into_fn():
    clock = Clock()
    provider = Timed({"f/m": _slow(clock, 12.0, _ok)})
    executor, log = _executor(provider, clock, router=procedure_router())
    seen = []

    def fn(value, call):
        first = call(SMALL)
        try:
            call(SMALL)
        except ProviderError as exc:
            seen.append(exc)
            return ProcedureResult(first + " then " + str(exc))
        raise AssertionError("the second call has no time left")

    result = executor.call("t", MESSAGES, "cost_effective", procedures=[_proc(fn)], exclude_models=["f/b"],
                           deadline_s=10.0)
    assert result.model == PID and result.text == "ok then deadline of 10.0 s reached before the provider call"
    assert provider.lefts == [("f/m", 10.0)] and type(seen[0]) is ProviderError
    assert (seen[0].status, seen[0].retry_after) == (None, None)
    assert [(r["model"], r["outcome"], r.get("error")) for r in _attempts(log.records)] == [
        ("f/m", "ok", None), ("f/m", "error", NONE_LEFT), (PID, "ok", None)]
    assert _attempts(log.records)[-1]["model_calls"] == 2  # the call not made has a record, so it counts


def test_a_strict_budget_s_hold_settles_at_0_for_a_call_not_made():
    ledger = BudgetLedger([Budget("s", 100.0, "refuse", strict=True)])
    clock = Reads(0.0, 5.0, 10.0, 10.0)
    provider = Timed({O: _ok, Q: _ok})
    executor, log = _executor(provider, clock, router=_options_router(), ledger=ledger)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, deadline_s=10.0)
    assert provider.calls == [] and ledger.spent_usd("s") == 0.0 and ledger.held_usd("s") == 0.0


def test_a_strict_budget_adds_its_bound_for_a_provider_bug_beside_it():
    # the contrast (review iter-798 should-fix 2): a provider exception other than ProviderError leaves the call
    # with no known cost, so a strict budget adds the bound it held; a call not made settles at its 0.0 instead
    def bug(messages):
        raise RuntimeError("a bug, not an outage")
    ledger = BudgetLedger([Budget("s", 100.0, "refuse", strict=True)])
    clock = Clock()
    provider = Timed({O: bug, Q: _ok})
    executor, log = _executor(provider, clock, router=_options_router(), ledger=ledger)
    with pytest.raises(RuntimeError):
        executor.call("o", MESSAGES, deadline_s=10.0)
    assert provider.lefts == [(O, 10.0)]
    assert ledger.spent_usd("s") == billing_bound(OPT) > 0.0 and ledger.held_usd("s") == 0.0


def test_a_call_not_made_keeps_its_rate_limiter_reservation():
    # review iter-798 should-fix 1: f/a's one request in the window is reserved before the call not made, so the
    # next call's f/a entry is refused and it moves to f/b
    limiter = RateLimiter({"f/a": {"rpm_limit": 1}}, clock=lambda: 0.0)
    clock = Reads(0.0, 5.0, 10.0, 10.0, 20.0, 20.0)
    provider = Timed({"f/a": _ok, "f/b": _ok, "f/c": _ok})
    executor, log = _executor(provider, clock, rate_limiter=limiter)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=10.0)
    assert provider.calls == [] and [a.error for a in raised.value.attempts] == [NONE_LEFT]
    result = executor.call("o", MESSAGES)
    assert result.model == "f/b" and _called(provider) == ["f/b"] and clock.reads == 6
    assert [move["model"] for move in _attempts(log.records)[-1]["throttle_moves"]] == ["f/a"]


# --- a time left that is not finite ----------------------------------------------------------------------------------

@pytest.mark.parametrize("start", [math.nan, -math.inf], ids=["clock-nan", "clock-minus-inf"])
def test_a_time_left_that_is_not_finite_passes_no_keyword(start):
    clock = Reads(0.0, 0.0, start, 1.0)
    provider = Timed({"f/a": _ok})
    executor, log = _executor(provider, clock)
    assert executor.call("o", MESSAGES, deadline_s=10.0).model == "f/a"
    assert provider.lefts == [("f/a", ABSENT)] and clock.reads == 4


# --- without a deadline ----------------------------------------------------------------------------------------------

def test_without_a_deadline_no_keyword_is_passed_and_no_signature_read(monkeypatch):
    def forbidden(provider):
        raise AssertionError("no signature read without a deadline")
    monkeypatch.setattr(executor_module, "_takes_time_left", forbidden)
    clock = Clock()
    provider = Timed({"f/a": _slow(clock, 4.0, _down), "f/b": _ok})
    executor, log = _executor(provider, clock)
    assert executor.call("o", MESSAGES).model == "f/b"
    assert provider.lefts == [("f/a", ABSENT), ("f/b", ABSENT)] and clock.reads == 4


def test_with_a_deadline_the_signature_is_read_at_each_provider_call(monkeypatch):
    seen = []
    real = executor_module._takes_time_left

    def counted(provider):
        seen.append(provider)
        return real(provider)
    monkeypatch.setattr(executor_module, "_takes_time_left", counted)
    clock = Clock()
    provider = Timed({"f/a": _slow(clock, 4.0, _down), "f/b": _ok})
    executor, log = _executor(provider, clock)
    executor.call("o", MESSAGES, deadline_s=10.0)
    assert seen == [provider, provider]


def test_a_shadow_on_the_caller_s_thread_takes_the_time_left_from_v1_904():
    # named test_a_shadow_passes_no_time_left until v1.904 (row DEADLINE8), whose inline shadow takes the time left
    # as a route entry does (7 v1.904; tests/test_executor_deadline_shadow.py holds the rest)
    # task s shadows each call to f/c at rate 1.0; the shadow runs after the routed call returned
    clock = Clock()
    provider = Timed({"f/a": _ok, "f/c": _ok})
    executor, log = _executor(provider, clock)
    executor.call("s", MESSAGES, deadline_s=10.0)
    assert provider.lefts == [("f/a", 10.0), ("f/c", 10.0)]


# --- the OpenAI-compatible adapter through .call ---------------------------------------------------------------------

def test_the_adapter_stops_a_slow_body_at_the_call_s_deadline_and_the_next_entry_is_cut(model_factory, task_factory):
    # the executor and the adapter share one clock; each body chunk takes 2 s, so with 5 s left the third read
    # (at 6 s) stops the body, and the loop's read for the second entry, at 6 s, cuts it
    registry = Registry([model_factory("fiction/amber"), model_factory("fiction/basalt", price_in=2.0)])
    stats = Stats()
    stats.add("judge", "fiction/amber", 100, 100)
    stats.add("judge", "fiction/basalt", 100, 100)
    router = Router(registry, {"judge": task_factory(max_fallbacks=1)}, stats)
    clock, timeouts = Clock(), []

    def opener(request, timeout):
        timeouts.append(timeout)
        return Chunked(PIECES, clock=clock, step=2.0)
    provider = OpenAICompatibleProvider(BASE, opener=opener, clock=clock)
    executor = Executor(router, provider, clock=clock, now=lambda: "2026-12-09T00:00:00Z",
                        id_factory=lambda: "fiction-call")
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("judge", MESSAGES, deadline_s=5.0)
    assert timeouts == [5.0] and clock.now == 6.0
    [attempt] = raised.value.attempts
    assert attempt.model == "fiction/amber" and attempt.error == (
        "ProviderError: request to https://example.org/v1/chat/completions ran out of its time left of 5.0 s after "
        "60 body bytes")
    assert raised.value.deadline_cut == ("fiction/basalt",)


def test_the_adapter_reads_a_body_in_time_and_gives_its_completion(model_factory, task_factory):
    registry = Registry([model_factory("fiction/amber")])
    stats = Stats()
    stats.add("judge", "fiction/amber", 100, 100)
    router = Router(registry, {"judge": task_factory(max_fallbacks=0)}, stats)
    clock, timeouts = Clock(), []

    def opener(request, timeout):
        timeouts.append(timeout)
        return Chunked(PIECES, clock=clock, step=0.5)
    provider = OpenAICompatibleProvider(BASE, opener=opener, clock=clock)
    executor = Executor(router, provider, clock=clock, now=lambda: "2026-12-09T00:00:00Z",
                        id_factory=lambda: "fiction-call")
    assert executor.call("judge", MESSAGES, deadline_s=30.0).text == "fine"
    assert timeouts == [30.0]  # min(timeout_s, time left): the time left, 30 s, is the smaller (review iter-798
    # should-fix 5: with no keyword passed the opener would get the task's 60 s)


# --- the documents ---------------------------------------------------------------------------------------------------

def test_the_docstring_names_the_time_left():
    doc = " ".join(Executor.call.__doc__.split())
    assert ("From v1.884 each provider call of a route entry is passed the time left as ``time_left_s`` when the "
            "provider's ``complete`` takes it, and one reached with no time left is not made (DESIGN 7 v1.884).") in doc


def _seven():
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring")].rstrip("\n").split("\n")


def test_design_7_holds_the_v1_884_bullet_after_v1_878_s():
    # named test_design_7_ends_with_the_v1_884_bullet_after_v1_878_s until v1.893 (row DEADLINE3), whose bullet
    # and two sub-bullets follow it
    lines = _seven()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.884 ")]
    assert lines[at - 1].startswith("  - Tests (tests/test_deadline_records.py): ")
    block = lines[at:at + 3]
    assert len(block) == 3 and lines[at + 3].startswith("- v1.893 a deadline for a hand-off ")  # from v1.893
    assert block[0].startswith("- v1.884 the time left reaches the provider (row DEADLINE1, part DEADLINE1c2): ")
    assert block[1].startswith("  - Stated limits: the executor stops no provider call itself: ")
    assert block[2].startswith("  - Tests (tests/test_executor_time_left.py): ")
    text = "\n".join(block)
    assert text.isascii() and not any(d in text for d in NO_DASH)
    for words in ("each provider call of a route entry, a plain entry's, a cascade's cheap and strong legs and each "
                  "model call of a procedure's handle",
                  "at the clock read the executor already makes right before the provider call for its latency",
                  "`inspect.signature(provider.complete)` names a parameter `time_left_s` that a keyword can pass",
                  "a `**kwargs` alone, or a signature `inspect.signature` cannot read",
                  "To a provider that takes it, a time left at or below 0 makes no provider call",
                  "`ProviderError: deadline of <seconds> s reached before the provider call`",
                  "a strict budget's hold settles at 0",
                  "its closing record's `model_calls` counting it as a model call with a record",
                  "neither counts toward the health rule (v1.836) nor reaches the rate limiter's close (v1.812; its "
                  "`status` is None)",
                  "goes back at the loop's end as one no provider call answered does (v1.840)",
                  "A time left of nan or +inf, from a clock that reads nan or -inf, passes no keyword",
                  "a rate limiter's reservation of the model (v1.792, v1.795) stays counted in its window",
                  "unless it sets `__wrapped__`, which `inspect.signature` follows",
                  "so it gives it a default",
                  "`FakeProvider` is unchanged (6)",
                  "A shadow (v1.876), `.call_pair`, `.call_delegated` and `.call_workflow` pass none",
                  "Without a deadline no signature is read"):
        assert text.count(words) == 1, words


def test_the_changelog_holds_v1_884_and_its_clause_left_the_status_line():
    # every line here one further from the end from v1.912 (row ENSEMBLE1b), whose line follows v1.911's, as
    # from v1.911 (row DOC90), whose line follows v1.910's, as
    # from v1.910 (row ENSEMBLE1a), whose line follows v1.909's, as
    # from v1.909 (row DOC89), whose line follows v1.908's, as from
    # v1.908 (row DEADLINE10), whose line follows v1.907's, as
    # from v1.907 (row DOC84), whose line follows v1.906's, as from
    # v1.897 (row DOC81), whose line follows v1.896's, as from
    # v1.896 (row DEADLINE5), whose line follows v1.895's, as from
    # v1.895 (row DOC80), whose line follows v1.894's, as from
    # v1.894 (row DEADLINE4), whose line follows v1.893's, as from
    # v1.893 (row DEADLINE3), whose line follows v1.892's, and from
    # v1.892 (row DEADLINE2), whose line follows v1.891's, and from
    # v1.891 (row T134), whose line follows v1.890's, and from v1.890
    # (row T133), whose line follows v1.889's
    # named ..._its_clause_ends_the_status_line until v1.889 (row DOC79), whose line follows v1.888's and whose
    # clause leads, pushing this one off
    # named ..._its_clause_comes_fourth_in_the_status_line until v1.888 (row T131), whose line follows v1.887's and
    # whose clause leads, pushing v1.883's off
    # named ..._its_clause_comes_third_in_the_status_line until v1.887 (row T130), whose line follows v1.886's and
    # whose clause leads
    # named ..._its_clause_comes_second_in_the_status_line until v1.886 (row DOC78), whose line follows v1.885's and
    # whose clause leads
    # named test_the_changelog_ends_with_v1_884_and_the_status_line_leads_with_it until v1.885 (row DOC77), whose
    # line follows it and whose clause leads
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert last[-201].startswith("- v1.884 (2026-12-09): spec, code and tests (7, row DEADLINE1, part DEADLINE1c2). ")
    assert last[-202].startswith("- v1.883 (2026-12-09): ")
    assert last[-200].startswith("- v1.885 (2026-12-09): ")
    assert last[-199].startswith("- v1.886 (2026-12-09): ")
    assert last[-198].startswith("- v1.887 (2026-12-09): ")  # from v1.887 (row T130)
    assert last[-197].startswith("- v1.888 (2026-12-09): ")  # from v1.888 (row T131)
    assert last[-196].startswith("- v1.889 (2026-12-09): ")  # from v1.889 (row DOC79)
    assert last[-195].startswith("- v1.890 (2026-12-10): ")  # from v1.890 (row T133)
    assert last[-194].startswith("- v1.891 (2026-12-10): ")  # from v1.891 (row T134)
    assert last[-193].startswith("- v1.892 (2026-12-10): ")  # from v1.892 (row DEADLINE2)
    assert last[-192].startswith("- v1.893 (2026-12-10): ")  # from v1.893 (row DEADLINE3)
    assert last[-191].startswith("- v1.894 (2026-12-10): ")  # from v1.894 (row DEADLINE4)
    assert last[-190].startswith("- v1.895 (2026-12-10): ")  # from v1.895 (row DOC80)
    assert last[-189].startswith("- v1.896 (2026-12-10): ")  # from v1.896 (row DEADLINE5)
    assert last[-188].startswith("- v1.897 (2026-12-10): ")  # from v1.897 (row DOC81)
    assert last[-187].startswith("- v1.898 (2026-12-10): ")  # from v1.898 (row DOC82)
    assert last[-186].startswith("- v1.899 (2026-12-10): ")  # from v1.899 (row DEADLINE6)
    assert last[-185].startswith("- v1.900 (2026-12-10): ")  # from v1.900 (row DEADLINE6b)
    assert last[-184].startswith("- v1.901 (2026-12-10): ")  # from v1.901 (row DEADLINE7)
    assert last[-183].startswith("- v1.902 (2026-12-11): ")  # from v1.902 (row DOC83)
    assert last[-182].startswith("- v1.903 (2026-12-11): ")  # from v1.903 (row DOC49)
    assert last[-181].startswith("- v1.904 (2026-12-11): ")  # from v1.904 (row DEADLINE8)
    assert last[-180].startswith("- v1.905 (2026-12-11): ")  # from v1.905 (row DEADLINE9)
    assert last[-179].startswith("- v1.906 (2026-12-11): ")  # from v1.906 (row VAL2)
    assert last[-178].startswith("- v1.907 (2026-12-11): ")  # from v1.907 (row DOC84)
    assert last[-177].startswith("- v1.908 (2026-12-11): ")  # from v1.908 (row DEADLINE10)
    assert last[-176].startswith("- v1.909 (2026-12-11): ")  # from v1.909 (row DOC89)
    assert last[-175].startswith("- v1.910 (2026-12-11): ")  # from v1.910 (row ENSEMBLE1a)
    assert last[-174].startswith("- v1.911 (2026-12-11): ")  # from v1.911 (row DOC90)
    assert last[-173].startswith("- v1.912 (2026-12-11): ")  # from v1.912 (row ENSEMBLE1b)
    assert last[-201].isascii() and len(last[-201].encode("utf-8")) <= 600 and not any(d in last[-201] for d in NO_DASH)
    assert sum(line.startswith("- v1.884 ") for line in last) == 1
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")  # from v1.913 (row ENSEMBLE2), whose clause leads
    assert "; v1.884, " not in status and "(row DEADLINE1c2)" not in status  # from v1.889 (row DOC79)
    # from v1.905 (row DEADLINE9)
    assert status.endswith("with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6_000
