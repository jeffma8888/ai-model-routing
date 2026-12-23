"""DESIGN 7 v1.905 (row DEADLINE9): a cascade's strong leg and a procedure's model calls start only while time is left.

On a call with a `deadline_s`, a cascade's strong leg and each model call of a procedure's handle take v1.884's no-call
check whatever the provider's signature: at the clock read the executor already makes right before the provider call,
a time left at or below 0 makes no provider call, the `error` attempt of v1.884, while `time_left_s` is still passed
only to a provider that takes it. A plain entry's call and a cascade's cheap leg keep v1.884's rule, and a call with no
deadline is as at v1.904. Committed ahead of the code (v1.905 red commit): on v1.904 a provider that takes no
`time_left_s` is called past the deadline, so every test that makes no call there fails, and so does the docstring test.
"""

import math
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, Executor, FakeProvider, ProcedureResult, ProviderError,
                           RateLimiter)
from model_routing import executor as executor_module
from test_cascade_rate_limits import CID, _router as cascade_router
from test_executor_deadline_shadow import SpyLedger, SpyLimiter
from test_executor_health import MESSAGES, Clock, _called, _ok
from test_executor_time_left import NONE_LEFT, Reads, Timed, _attempts, _executor, _slow
from test_procedure_rate_limits import PID, SMALL, _proc, _router as procedure_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
UP = {"sig": lambda text: True}  # a truthy signal hands the cheap leg's answer up to the strong leg
# under cost_effective the cascade router's route is (the cascade f/c>f/s, f/p, f/s); the procedure router's, with f/b
# excluded, is (the procedure on f/m)


def _cascade(clock, seconds, provider_class=FakeProvider, **kwargs):
    """A cascade call whose cheap f/c call takes ``seconds`` on ``clock`` and hands up."""
    provider = provider_class({"f/c": _slow(clock, seconds, _ok), "f/s": _ok, "f/p": _ok})
    executor, log = _executor(provider, clock, router=cascade_router(), **kwargs)
    return executor, provider, log


def _cut_cascade(provider_class):
    clock = Clock()
    executor, provider, log = _cascade(clock, 12.0, provider_class)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("t", MESSAGES, "cost_effective", signals=UP, prompt_tokens=1000, deadline_s=10.0)
    return provider, log, raised.value, clock.reads


# --- a cascade's strong leg ----------------------------------------------------------------------------------------

def test_a_cheap_leg_that_ends_past_the_deadline_hands_up_to_no_strong_call():
    # reads: the call's first (0.0), the loop's for the cascade (0.0), f/c's two (0.0, 12.0), f/s's start read (12.0:
    # none left, so no call and no second read) and the loop's for f/p (12.0: cut)
    provider, log, raised, reads = _cut_cascade(FakeProvider)
    assert _called(provider) == ["f/c"] and reads == 6
    assert [(a.model, a.outcome, a.error) for a in raised.attempts] == [("f/c", "ok", None), ("f/s", "error", NONE_LEFT)]
    strong = raised.attempts[1]
    assert (strong.latency_ms, strong.input_tokens, strong.output_tokens, strong.cost_usd) == (0.0, 0, 0, 0.0)
    assert raised.deadline_cut == ("f/p", "f/s")
    assert str(raised) == "all 2 routed models failed for task 't'; 2 not tried past the deadline"
    assert [(r["model"], r["outcome"], r["error"], r["cascade"], r["escalated"], r["final"])
            for r in _attempts(log.records)] == [("f/c", "ok", None, CID, True, False),
                                                 ("f/s", "error", NONE_LEFT, CID, True, False)]
    assert log.records[-1]["deadline_cut"] == ["f/p", "f/s"] and log.records[-1]["elapsed_s"] == 12.0


def test_a_provider_that_takes_the_keyword_writes_the_same_records_as_at_v1_904():
    # v1.884 already made no strong call to it; from v1.905 a provider without the keyword ends the same way
    fake, fake_log, fake_raised, fake_reads = _cut_cascade(FakeProvider)
    timed, timed_log, timed_raised, timed_reads = _cut_cascade(Timed)
    assert timed.lefts == [("f/c", 10.0)] and _called(timed) == _called(fake) == ["f/c"]
    assert timed_log.records == fake_log.records and timed_raised.attempts == fake_raised.attempts
    assert timed_raised.deadline_cut == fake_raised.deadline_cut and timed_reads == fake_reads == 6


def test_elapsed_exactly_at_the_deadline_makes_no_strong_call():
    clock = Clock()
    executor, provider, log = _cascade(clock, 10.0)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("t", MESSAGES, "cost_effective", signals=UP, prompt_tokens=1000, deadline_s=10)  # an int
    assert _called(provider) == ["f/c"] and [a.error for a in raised.value.attempts] == [None, NONE_LEFT]


def test_a_strong_leg_with_time_left_is_called_with_no_keyword():
    # FakeProvider.complete takes no time_left_s, so a keyword passed to it would raise a TypeError
    clock = Clock()
    executor, provider, log = _cascade(clock, 3.0)
    result = executor.call("t", MESSAGES, "cost_effective", signals=UP, prompt_tokens=1000, deadline_s=10.0)
    assert result.model == "f/s" and _called(provider) == ["f/c", "f/s"] and clock.reads == 6
    assert [(r["model"], r["outcome"]) for r in _attempts(log.records)] == [("f/c", "ok"), ("f/s", "ok")]


def test_a_nan_time_left_lets_the_strong_leg_be_called():
    clock = Reads(0.0, 0.0, 0.0, 1.0, math.nan, 2.0)  # first, loop, cheap start and end, strong start and end
    executor, log = _executor(FakeProvider({"f/c": _ok, "f/s": _ok, "f/p": _ok}), clock, router=cascade_router())
    result = executor.call("t", MESSAGES, "cost_effective", signals=UP, prompt_tokens=1000, deadline_s=10.0)
    assert result.model == "f/s" and clock.reads == 6


def test_a_strong_leg_not_made_keeps_its_reservation_settles_its_hold_at_0_and_counts_no_error():
    clock = Clock()
    limiter = SpyLimiter({"f/c": {"rpm_limit": 10}, "f/s": {"rpm_limit": 10}}, clock=lambda: 0.0)
    ledger = SpyLedger([Budget("t", 100.0, "refuse")])
    executor, provider, log = _cascade(clock, 12.0, rate_limiter=limiter, ledger=ledger, open_after_errors=1)
    with pytest.raises(AllModelsFailed):
        executor.call("t", MESSAGES, "cost_effective", signals=UP, prompt_tokens=1000, deadline_s=10.0)
    assert limiter.reserved == [("f/c", False), ("f/s", False)] and ledger.reserved == [("t", {}), ("t", {})]
    assert ledger.spent_usd("t") == pytest.approx((1000 * 1.0 + 200 * 2.0) / 1_000_000)  # f/c's call alone
    assert ledger.held_usd("t") == 0.0
    # with open_after_errors=1 one provider error would open f/s; the call not made counts none, so the next call,
    # with no deadline, reaches it
    assert executor.call("t", MESSAGES, "cost_effective", signals=UP, prompt_tokens=1000).model == "f/s"
    assert _called(provider) == ["f/c", "f/c", "f/s"]


# --- a procedure's model calls -------------------------------------------------------------------------------------

def _procedure(clock, fn, seconds=12.0):
    provider = FakeProvider({"f/m": _slow(clock, seconds, _ok)})
    executor, log = _executor(provider, clock, router=procedure_router())
    result = executor.call("t", MESSAGES, "cost_effective", procedures=[_proc(fn)], exclude_models=["f/b"],
                           deadline_s=10.0)
    return result, provider, log


def test_a_procedure_s_later_model_call_with_no_time_left_raises_into_fn():
    clock = Clock()
    seen = []

    def fn(value, call):
        first = call(SMALL)
        try:
            call(SMALL)
        except ProviderError as exc:
            seen.append(exc)
            return ProcedureResult(first + " then " + str(exc))
        raise AssertionError("the second call has no time left")

    result, provider, log = _procedure(clock, fn)
    assert result.model == PID and result.text == "ok then deadline of 10.0 s reached before the provider call"
    assert _called(provider) == ["f/m"] and type(seen[0]) is ProviderError
    assert (seen[0].status, seen[0].retry_after) == (None, None)
    assert [(r["model"], r["outcome"], r.get("error")) for r in _attempts(log.records)] == [
        ("f/m", "ok", None), ("f/m", "error", NONE_LEFT), (PID, "ok", None)]
    assert _attempts(log.records)[-1]["model_calls"] == 2  # the call not made has a record, so it counts


def test_a_procedure_s_first_model_call_after_its_handle_spent_the_time_is_not_made_either():
    # the handle's own code (a tool, say) takes 12 s before its first model call; that call is no nearer the route
    # loop's read than a later one, so it takes the same check (7 v1.905's Stated limits)
    clock = Clock()

    def fn(value, call):
        clock.now += 12.0
        try:
            call(SMALL)
        except ProviderError as exc:
            return ProcedureResult("tools ran long: " + str(exc))
        raise AssertionError("the first call has no time left")

    result, provider, log = _procedure(clock, fn)
    assert result.text == "tools ran long: deadline of 10.0 s reached before the provider call"
    assert _called(provider) == []
    assert [(r["model"], r["outcome"]) for r in _attempts(log.records)] == [("f/m", "error"), (PID, "ok")]
    assert _attempts(log.records)[-1]["model_calls"] == 1


def test_a_procedure_s_model_calls_with_time_left_are_made_as_before():
    clock = Clock()
    result, provider, log = _procedure(clock, lambda value, call: ProcedureResult(call(SMALL) + call(SMALL)), 2.0)
    assert result.text == "okok" and _called(provider) == ["f/m", "f/m"]


# --- what keeps v1.884's rule --------------------------------------------------------------------------------------

def test_a_plain_entry_reached_with_none_left_is_still_called():
    clock = Reads(0.0, 5.0, 10.0, 11.0)  # the first read, the loop's for f/a, f/a's start read and its end read
    provider = FakeProvider({"f/a": _ok})
    executor, log = _executor(provider, clock)
    assert executor.call("o", MESSAGES, deadline_s=10.0).model == "f/a"
    assert _called(provider) == ["f/a"] and clock.reads == 4


def test_a_cheap_leg_reached_with_none_left_is_still_called():
    clock = Reads(0.0, 5.0, 10.0, 10.0)  # first, the loop's for the cascade, the cheap leg's start and end reads
    provider = FakeProvider({"f/c": _ok, "f/s": _ok, "f/p": _ok})
    executor, log = _executor(provider, clock, router=cascade_router())
    result = executor.call("t", MESSAGES, "cost_effective", signals={"sig": lambda text: False}, prompt_tokens=1000,
                           deadline_s=10.0)
    assert result.model == "f/c" and _called(provider) == ["f/c"] and clock.reads == 4


def test_without_a_deadline_a_late_strong_leg_is_called_with_no_added_read_or_signature_read(monkeypatch):
    def forbidden(provider):
        raise AssertionError("no signature read without a deadline")
    monkeypatch.setattr(executor_module, "_takes_time_left", forbidden)
    clock = Clock()
    executor, provider, log = _cascade(clock, 12.0)
    result = executor.call("t", MESSAGES, "cost_effective", signals=UP, prompt_tokens=1000)
    assert result.model == "f/s" and _called(provider) == ["f/c", "f/s"] and clock.reads == 4
    # the records as at v1.904: the cheap leg's hand-up, the strong leg's answer (final), and no deadline record
    assert [(r["model"], r["outcome"], r["latency_ms"], r["cascade"], r["escalated"], r["final"])
            for r in _attempts(log.records)] == [("f/c", "ok", 12000.0, CID, True, False),
                                                 ("f/s", "ok", 0.0, CID, True, True)]
    assert len(log.records) == 2 and not any("deadline_event" in r for r in log.records)


# --- the docstring and the spec ------------------------------------------------------------------------------------

def test_the_docstring_says_so():
    doc = " ".join(Executor.call.__doc__.split())
    assert doc.count("From v1.905 a cascade's strong leg and each model call of a procedure's handle reached with no "
                     "time left are not made, whatever the provider's signature, while ``time_left_s`` still goes only "
                     "to a provider that takes it (DESIGN 7 v1.905).") == 1


def _seven():
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring")].rstrip("\n").split("\n")


def test_design_7_holds_the_v1_905_bullet_after_v1_904_s_and_before_v1_906_s():
    # named test_design_7_ends_with_the_v1_905_bullet_after_v1_904_s until v1.906 (row VAL2), whose bullet and two
    # sub-bullets follow it
    lines = _seven()
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    assert lines[-19].startswith("- v1.904 a deadline for an inline shadow ")
    bullet, limits, tests = lines[-16:-13]  # from v1.908 (row DEADLINE10), whose three lines end 7
    assert lines[-10].startswith("- v1.908 a procedure's `fn` reads the time left ")  # from v1.908 (row DEADLINE10)
    assert lines[-13].startswith("- v1.906 a hand-off's route checked against the registry ")  # from v1.906 (row VAL2)
    assert bullet.startswith("- v1.905 a deadline for a cascade's strong leg and a procedure's model calls (row "
                             "DEADLINE9; v1.537, v1.578, v1.876 and v1.884): ")
    for words in ("a cascade's strong leg and each model call of a procedure's handle take v1.884's no-call check "
                  "whatever the provider's signature",
                  "at the clock read the executor already makes right before the provider call for its latency",
                  "`time_left_s` is still passed only to a provider that takes it",
                  "A plain entry's call and a cascade's cheap leg keep v1.884's rule.",
                  # from row T142 (review iter-833 must-fix 1): a hand-off runs neither
                  "`.call` and each step of `.call_workflow` (v1.896), a cascade or procedure step running as a "
                  "pinned `.call` (v1.734); a `.call_delegated` hand-off given no `harness` (v1.893) runs neither"):
        assert bullet.count(words) == 1, words
    assert limits.startswith("  - Stated limits: a plain entry's call and a cascade's cheap leg keep v1.884's rule, ")
    for words in ("Why every model call of a procedure, its first among them: ",
                  "Why at the start read and not a read of its own: it adds no clock read",
                  "A shadow's provider call keeps v1.904's rule.", "The docstring of `.call` says so."):
        assert limits.count(words) == 1, words
    # from row T142 (review iter-833 must-fix 1) the sub-bullet names this file and the paths one
    assert tests.startswith("  - Tests (tests/test_executor_deadline_later_calls.py, and "
                            "tests/test_executor_deadline_later_calls_paths.py from row T142): ")
    for line in (bullet, limits, tests):
        assert line.isascii() and not any(d in line for d in NO_DASH)
    assert sum(x.startswith("- v1.905 ") for x in lines) == 1


def test_design_7_v1_876_and_v1_884_point_to_v1_905():
    lines = _seven()
    [limits_876] = [x for x in lines if x.startswith("  - Stated limits: the deadline stops no entry once started, ")]
    assert limits_876.count("a procedure's model calls run as before (from v1.905 a strong leg or a procedure's model "
                            "call reached with no time left is not made, whatever the provider, v1.905; pointer added "
                            "at v1.905, row DEADLINE9), and `timeout_s` still") == 1
    [limits_884] = [x for x in lines if x.startswith("  - Stated limits: the executor stops no provider call itself: ")]
    assert limits_884.count("and a provider without it runs as long as at v1.883 (from v1.905 a cascade's strong leg "
                            "or a procedure's model call reached with none left is not made under it either, v1.905; "
                            "pointer added at v1.905, row DEADLINE9). A call not made keeps") == 1


def test_the_changelog_holds_v1_905_before_v1_906_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_comes_second until v1.910 (row ENSEMBLE1a), whose clause leads, pushing this one off
    # named test_the_changelog_ends_with_v1_905_and_the_status_line_leads_with_it until v1.906 (row VAL2),
    # whose line follows it and whose clause leads
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert last[-181].startswith("- v1.904 (2026-12-11): ")  # from v1.907 (row DOC84), one further
    line = last[-180]
    assert last[-179].startswith("- v1.906 (2026-12-11): ")  # from v1.906 (row VAL2)
    assert last[-178].startswith("- v1.907 (2026-12-11): ")  # from v1.907 (row DOC84)
    assert last[-177].startswith("- v1.908 (2026-12-11): ")  # from v1.908 (row DEADLINE10)
    assert last[-176].startswith("- v1.909 (2026-12-11): ")  # from v1.909 (row DOC89)
    assert last[-175].startswith("- v1.910 (2026-12-11): ")  # from v1.910 (row ENSEMBLE1a)
    assert last[-174].startswith("- v1.911 (2026-12-11): ")  # from v1.911 (row DOC90)
    assert last[-173].startswith("- v1.912 (2026-12-11): ")  # from v1.912 (row ENSEMBLE1b)
    assert line.startswith("- v1.905 (2026-12-11): spec, code and tests (7, row DEADLINE9). ")
    for words in ("a cascade's strong leg and each model call of a procedure's handle take v1.884's no-call check "
                  "whatever the provider's signature",
                  "`time_left_s` still goes only to a provider that takes it"):
        assert line.count(words) == 1, words
    assert line.isascii() and len(line.encode("utf-8")) <= 600 and not any(d in line for d in NO_DASH)
    assert sum(x.startswith("- v1.905 ") for x in last) == 1
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")  # from v1.913 (row ENSEMBLE2), whose clause leads
    assert "; v1.907, " not in status and "(row DOC84)" not in status  # from v1.912 (row ENSEMBLE1b)
    assert "; v1.906, " not in status and "(row VAL2)" not in status  # from v1.911 (row DOC90)
    assert "; v1.905, " not in status and "(row DEADLINE9)" not in status  # from v1.910 (row ENSEMBLE1a)
    assert "; v1.904, " not in status and "(row DEADLINE8)" not in status  # from v1.909 (row DOC89)
    assert status.endswith("with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "(row DEADLINE6b)" not in status and status.isascii()
    assert "; v1.901, " not in status and "(row DEADLINE7)" not in status  # from v1.906 (row VAL2)
