"""DESIGN 7 v1.904 (row DEADLINE8): with a deadline, `.call` runs its inline shadow only while time is left.

On a `.call` with a `deadline_s` and no `shadow_runner`, a shadowed call reads the clock once more after its routed
call returned, before the shadow's health read, reservation, hold or provider call: with no time left the shadow is
shed, with no provider call, attempt or record, and with time left its provider call takes the time left as a route
entry's does (v1.884). A `shadow_runner`'s job, a call without a deadline and a call not shadowed are as at v1.903.
Committed ahead of the code (v1.904 red commit): on v1.903 the shadow runs past the deadline and takes no time left,
so every test that sheds one, passes one or counts the added read fails, and so do the docstring and spec tests.
"""

import math
from pathlib import Path

import pytest

from model_routing import Budget, BudgetLedger, Executor, FakeProvider, RateLimiter
from test_executor_health import MESSAGES, Clock, _down, _ok
from test_executor_time_left import ABSENT, NONE_LEFT, Reads, Timed, _executor, _slow

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
# task "s" of test_executor_health's router routes f/a, f/b, f/c under cost_effective and shadows every call on f/c
# (shadow_rate 1.0, and _executor's random draws 0.0); its call takes the ID c0 and its shadow c1


class Deferring:
    """A shadow runner that keeps each job for the test to run later."""

    def __init__(self):
        self.jobs = []

    def __call__(self, job):
        self.jobs.append(job)


class SpyLimiter(RateLimiter):
    """A ``RateLimiter`` that notes each reservation's model and batch flag."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.reserved = []

    def reserve(self, model, tokens, *, batch=False):
        self.reserved.append((model, batch))
        return super().reserve(model, tokens, batch=batch)


class SpyLedger(BudgetLedger):
    """A ``BudgetLedger`` that notes each hold's task and tags."""

    def __init__(self, budgets):
        super().__init__(budgets)
        self.reserved = []

    def reserve(self, task, tags, estimate_usd, *args, **kwargs):
        self.reserved.append((task, dict(tags)))
        return super().reserve(task, tags, estimate_usd, *args, **kwargs)


def _shadowed(clock, seconds, provider_class=FakeProvider, **kwargs):
    """A ``.call`` of task "s" whose routed f/a call takes ``seconds`` on ``clock``."""
    provider = provider_class({"f/a": _slow(clock, seconds, _ok), "f/c": _ok})
    executor, log = _executor(provider, clock, **kwargs)
    return executor, provider, log


# --- no time left: the shadow is shed --------------------------------------------------------------------------------

def test_a_shadow_past_the_deadline_is_shed_with_no_provider_call_attempt_or_record():
    # reads: the call's first (100.0), the loop's for f/a (100.0), f/a's two latency reads (100.0, 112.0), and the
    # added read once the routed call returned (112.0: 12 s have passed, at or above 10, so the shadow is shed)
    clock = Clock()
    clock.now = 100.0
    executor, provider, log = _shadowed(clock, 12.0)
    result = executor.call("s", MESSAGES, deadline_s=10.0)
    assert [m for m, _ in provider.calls] == ["f/a"] and clock.reads == 5
    # the same call with no deadline runs its shadow, and its routed result and record are the shed call's
    other = Clock()
    other.now = 100.0
    plain, plain_provider, plain_log = _shadowed(other, 12.0)
    want = plain.call("s", MESSAGES)
    assert [m for m, _ in plain_provider.calls] == ["f/a", "f/c"] and other.reads == 4
    assert result == want and result.attempts == want.attempts and result.model == "f/a"
    assert len(plain_log.records) == 2 and log.records == plain_log.records[:1]
    [record] = log.records
    assert (record["model"], record["pair_id"], record["shadow"], record["final"]) == ("f/a", "c0", False, True)


def test_elapsed_exactly_at_the_deadline_sheds_the_shadow():
    clock = Clock()
    executor, provider, log = _shadowed(clock, 10.0)
    assert executor.call("s", MESSAGES, deadline_s=10).model == "f/a"  # an int deadline as a float one
    assert [m for m, _ in provider.calls] == ["f/a"] and clock.reads == 5
    assert [r["shadow"] for r in log.records] == [False]


@pytest.mark.parametrize("seconds, shed", [(12.0, True), (4.0, False)], ids=["past", "left"])
def test_a_shed_shadow_takes_no_health_read_reservation_or_hold(seconds, shed):
    # with time left (4 s of 10) the shadow takes its health read (7 v1.839), its batch reservation (7 v1.792) and
    # its hold (7 v1.595) as at v1.903, so the spies see them; past the deadline it takes none of them. No model holds
    # an opening, so no health read reads the clock (7 v1.836)
    clock = Clock()
    limiter = SpyLimiter({"f/a": {"rpm_limit": 10}, "f/c": {"rpm_limit": 10}}, clock=lambda: 0.0)
    ledger = SpyLedger([Budget("s", 100.0, "refuse")])
    executor, provider, log = _shadowed(clock, seconds, rate_limiter=limiter, ledger=ledger, open_after_errors=1)
    health, inner = [], executor._open_models

    def spy(models, token, taken):
        health.append(tuple(models))
        return inner(models, token, taken)

    executor._open_models = spy
    assert executor.call("s", MESSAGES, deadline_s=10.0).model == "f/a"
    # reads: the call's first, the loop's for f/a, f/a's two and the added read; with time left also f/c's two
    if shed:
        assert clock.reads == 5 and [m for m, _ in provider.calls] == ["f/a"]
        assert health == [("f/a", "f/b", "f/c")]
        assert limiter.reserved == [("f/a", False)] and ledger.reserved == [("s", {})]
        assert [r.get("shadow") for r in log.records if "outcome" in r] == [False]
    else:
        assert clock.reads == 7 and [m for m, _ in provider.calls] == ["f/a", "f/c"]
        assert health == [("f/a", "f/b", "f/c"), ("f/c",)]
        assert limiter.reserved == [("f/a", False), ("f/c", True)]
        assert ledger.reserved == [("s", {}), ("s", {"shadow": "true"})]
        assert [r.get("shadow") for r in log.records if "outcome" in r] == [False, True]


# --- time left: the shadow runs and takes it ---------------------------------------------------------------------

def test_with_time_left_the_shadow_runs_and_a_provider_that_takes_it_gets_the_time_left():
    # reads: first 100.0, the loop's 100.0, f/a's 100.0 and 104.0, the added read 104.0 (6 s left), f/c's start read
    # 104.0, where its time left is taken, and its end read
    clock = Clock()
    clock.now = 100.0
    executor, provider, log = _shadowed(clock, 4.0, Timed)
    assert executor.call("s", MESSAGES, deadline_s=10.0).model == "f/a"
    assert provider.lefts == [("f/a", 10.0), ("f/c", 6.0)] and clock.reads == 7
    assert all(type(left) is float for _, left in provider.lefts)
    assert [(r["model"], r["shadow"], r["outcome"]) for r in log.records] == [("f/a", False, "ok"), ("f/c", True, "ok")]


def test_a_shadow_reached_with_no_time_left_at_its_latency_read_makes_no_call():
    # reads: first 0.0, the loop's 0.0, f/a's start 0.0 (10.0 left) and end 9.0, the added read 9.0 (1 s left, so
    # the shadow runs), f/c's start read 10.0: none left, so no call and no second read
    clock = Reads(0.0, 0.0, 0.0, 9.0, 9.0, 10.0)
    provider = Timed({"f/a": _ok, "f/c": _ok})
    executor, log = _executor(provider, clock)
    result = executor.call("s", MESSAGES, deadline_s=10.0)
    assert (result.model, result.text) == ("f/a", "ok") and clock.reads == 6
    assert provider.lefts == [("f/a", 10.0)] and [m for m, _ in provider.calls] == ["f/a"]
    routed, shadow = log.records
    assert (routed["model"], routed["shadow"], routed["outcome"]) == ("f/a", False, "ok")
    assert (shadow["model"], shadow["shadow"], shadow["outcome"], shadow["error"], shadow["latency_ms"]) == (
        "f/c", True, "error", NONE_LEFT, 0.0)
    assert (shadow["input_tokens"], shadow["output_tokens"], shadow["cost_usd"]) == (0, 0, 0.0)


def test_a_nan_elapsed_runs_the_shadow_with_no_keyword():
    # the added read is nan, so its elapsed is nan, which is not at or above the deadline, as the route loop's read
    # lets an entry through (7 v1.876); f/c's start read is nan, so its time left passes no keyword (7 v1.884)
    nan = math.nan
    clock = Reads(0.0, 0.0, 0.0, 1.0, nan, nan, nan)
    provider = Timed({"f/a": _ok, "f/c": _ok})
    executor, log = _executor(provider, clock)
    assert executor.call("s", MESSAGES, deadline_s=10.0).model == "f/a"
    assert provider.lefts == [("f/a", 10.0), ("f/c", ABSENT)] and clock.reads == 7
    assert [(r["model"], r["shadow"], r["outcome"]) for r in log.records] == [("f/a", False, "ok"), ("f/c", True, "ok")]


# --- as at v1.903 ----------------------------------------------------------------------------------------------------

def test_a_shadow_runner_s_job_takes_no_time_left_and_the_call_adds_no_read():
    clock = Clock()
    clock.now = 100.0
    runner = Deferring()
    executor, provider, log = _shadowed(clock, 12.0, Timed, shadow_runner=runner)
    assert executor.call("s", MESSAGES, deadline_s=10.0).model == "f/a"
    # reads: the call's first, the loop's and f/a's two, and none added, though 12 s have passed
    assert clock.reads == 4 and len(runner.jobs) == 1 and provider.lefts == [("f/a", 10.0)]
    assert runner.jobs.pop()() is None
    assert provider.lefts == [("f/a", 10.0), ("f/c", ABSENT)] and clock.reads == 6
    assert [(r["model"], r["shadow"], r["outcome"]) for r in log.records] == [("f/a", False, "ok"), ("f/c", True, "ok")]


def test_without_a_deadline_a_shadowed_call_reads_the_clock_as_at_v1_903():
    clock = Clock()
    executor, provider, log = _shadowed(clock, 12.0, Timed)
    assert executor.call("s", MESSAGES).model == "f/a"
    assert clock.reads == 4 and provider.lefts == [("f/a", ABSENT), ("f/c", ABSENT)]
    assert [(r["model"], r["shadow"]) for r in log.records] == [("f/a", False), ("f/c", True)]


def test_a_call_of_a_task_with_no_shadow_rate_adds_no_read():
    # task "o" has no shadow_rate, so no draw and no shadow; reads: the call's first, the loop's and f/a's two
    clock = Clock()
    clock.now = 100.0
    executor, provider, log = _shadowed(clock, 12.0, Timed)
    assert executor.call("o", MESSAGES, deadline_s=10.0).model == "f/a"
    assert clock.reads == 4 and provider.lefts == [("f/a", 10.0)]
    assert [r.get("shadow") for r in log.records] == [None]


def test_a_call_answered_on_the_shadow_route_s_model_adds_no_read():
    # f/a and f/b are down, so f/c, the shadow route's model, answers and the call is not shadowed (7 v1.609):
    # the call's first read and, for each of the three entries, the loop's read and two latency reads
    clock = Clock()
    provider = Timed({"f/a": _down, "f/b": _down, "f/c": _ok})
    executor, log = _executor(provider, clock)
    assert executor.call("s", MESSAGES, deadline_s=10.0).model == "f/c"
    assert clock.reads == 10 and [m for m, _ in provider.lefts] == ["f/a", "f/b", "f/c"]
    assert all(r["shadow"] is False for r in log.records)


# --- the documents ---------------------------------------------------------------------------------------------------

def test_the_docstring_names_the_shed_and_the_time_left():
    doc = " ".join(Executor.call.__doc__.split())
    assert ("From v1.904, with no ``shadow_runner``, a shadowed call reads the clock once more after the routed call "
            "returned: with no time left its shadow is shed, with no provider call or record, and with time left its "
            "provider call is passed the time left as a route entry's is (DESIGN 7 v1.904).") in doc


def _seven():
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring")].rstrip("\n").split("\n")


def test_design_7_holds_the_v1_904_bullet_after_v1_901_s_and_before_v1_905_s():
    # named test_design_7_ends_with_the_v1_904_bullet_after_v1_901_s until v1.905 (row DEADLINE9), whose bullet and
    # two sub-bullets follow it
    lines = _seven()
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    assert lines[-20].startswith("  - Tests (tests/test_executor_deadline_delegated_pair.py): ")
    block = lines[-19:-16]  # from v1.908 (row DEADLINE10), whose three lines end 7
    assert lines[-10].startswith("- v1.908 a procedure's `fn` reads the time left ")  # from v1.908 (row DEADLINE10)
    assert lines[-13].startswith("- v1.906 a hand-off's route checked against the registry ")  # from v1.906 (row VAL2)
    assert lines[-16].startswith("- v1.905 a deadline for a cascade's strong leg ")  # from v1.905 (row DEADLINE9)
    assert block[0].startswith("- v1.904 a deadline for an inline shadow (row DEADLINE8; v1.607, v1.617, v1.839, "
                               "v1.876 and v1.884): ")
    assert block[1].startswith("  - Stated limits: a `shadow_runner`'s job is as at v1.903, ")
    assert block[2].startswith("  - Tests (tests/test_executor_deadline_shadow.py): ")
    text = "\n".join(block)
    assert text.isascii() and not any(d in text for d in NO_DASH)
    assert sum(line.startswith("- v1.904 ") for line in lines) == 1
    for words in ("on a `.call` with a deadline and no `shadow_runner`, a call that is shadowed",
                  "reads `clock` once more after the routed call returned, before the shadow's health read (v1.839), "
                  "reservation (v1.792), hold (v1.595) or provider call",
                  "the shadow is shed: no health read, reservation, hold, provider call, attempt or record",
                  "`.call` returns the routed result as it was",
                  "its provider call takes the deadline as a route entry's does (v1.884)",
                  "an `error` attempt on the shadow's record with v1.884's message",
                  "A nan elapsed lets the shadow run"):
        assert block[0].count(words) == 1, words
    for words in ("no read for the deadline and no time left passed to its provider call",
                  "A shadow started with time left runs to its end",
                  "Why shed and not run with no time left", "Why a read of its own",
                  "The docstring of `.call` says so.",
                  "Without a deadline, with a `shadow_runner`, or on a call not shadowed, no read is added",
                  "keeps its v1.903 bytes and count"):
        assert block[1].count(words) == 1, words
    assert block[1].count("since `.call` cannot tell how a runner runs it") == 1
    assert block[1].count("a synchronous runner such as `lambda job: job()` (v1.617) runs the whole shadow on "
                          "the caller's thread, past `deadline_s` as at v1.903") == 1
    assert "the caller does not wait for it" not in block[1]


def test_design_7_v1_876_and_v1_884_point_to_v1_904():
    lines = _seven()
    [limits_876] = [x for x in lines if x.startswith("  - Stated limits: the deadline stops no entry once started, ")]
    assert limits_876.count("; a shadow runs after the routed call returned, outside its deadline (from v1.904 one run "
                            "on the caller's thread is shed once no time is left and takes the time left, v1.904; "
                            "pointer added at v1.904, row DEADLINE8); ") == 1
    [limits_884] = [x for x in lines if x.startswith("  - Stated limits: the executor stops no provider call itself: ")]
    assert limits_884.count("; from v1.904 a shadow run on the caller's thread passes it, v1.904; pointer added at "
                            "v1.904, row DEADLINE8). The docstring of `.call` says so.") == 1


def test_the_changelog_holds_v1_904_before_v1_905_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_comes_second until v1.909 (row DOC89), whose clause leads, pushing this one off
    # named test_the_changelog_ends_with_v1_904_and_the_status_line_leads_with_it until v1.905 (row DEADLINE9),
    # whose line follows it and whose clause leads
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert last[-182].startswith("- v1.903 (2026-12-11): ")  # from v1.907 (row DOC84), one further
    line = last[-181]
    assert last[-180].startswith("- v1.905 (2026-12-11): ")  # from v1.905 (row DEADLINE9)
    assert last[-179].startswith("- v1.906 (2026-12-11): ")  # from v1.906 (row VAL2)
    assert last[-178].startswith("- v1.907 (2026-12-11): ")  # from v1.907 (row DOC84)
    assert last[-177].startswith("- v1.908 (2026-12-11): ")  # from v1.908 (row DEADLINE10)
    assert last[-176].startswith("- v1.909 (2026-12-11): ")  # from v1.909 (row DOC89)
    assert last[-175].startswith("- v1.910 (2026-12-11): ")  # from v1.910 (row ENSEMBLE1a)
    assert last[-174].startswith("- v1.911 (2026-12-11): ")  # from v1.911 (row DOC90)
    assert last[-173].startswith("- v1.912 (2026-12-11): ")  # from v1.912 (row ENSEMBLE1b)
    assert line.startswith("- v1.904 (2026-12-11): spec, code and tests (7, row DEADLINE8). ")
    for words in ("a shadowed `.call` reads the clock once after its routed call returned",
                  "with no time left its shadow is shed before any health read, reservation, hold or provider call",
                  "with time left its provider call takes `time_left_s` as a route entry's does (v1.884)"):
        assert line.count(words) == 1, words
    assert line.endswith("A runner's job, a call with no deadline and one not shadowed keep their bytes and clock reads.")
    assert line.isascii() and len(line.encode("utf-8")) <= 600 and not any(d in line for d in NO_DASH)
    assert sum(x.startswith("- v1.904 ") for x in last) == 1
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")  # from v1.913 (row ENSEMBLE2), whose clause leads
    assert "; v1.907, " not in status and "(row DOC84)" not in status  # from v1.912 (row ENSEMBLE1b)
    assert "; v1.906, " not in status and "(row VAL2)" not in status  # from v1.911 (row DOC90)
    assert "; v1.905, " not in status and "(row DEADLINE9)" not in status  # from v1.910 (row ENSEMBLE1a)
    assert "; v1.904, " not in status and "(row DEADLINE8)" not in status  # from v1.909 (row DOC89)
    assert "; v1.903, " not in status and "(row DOC49)" not in status  # from v1.908 (row DEADLINE10)
    assert status.endswith("with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "(row DEADLINE6)" not in status
    assert "; v1.900, " not in status and "(row DEADLINE6b)" not in status  # from v1.905 (row DEADLINE9)
