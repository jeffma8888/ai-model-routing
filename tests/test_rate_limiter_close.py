"""DESIGN 4.6 v1.811 (row BUDGET3, part BUDGET3b): `RateLimiter` closes a model until a clock time.

`.close(model, seconds=None)` closes a model until `now + min(seconds, max_close_s)`, `seconds` None read as the
limiter's keyword-only `close_s`, in the window the model counts in (a key of `limits` alone; under `from_registry`
every model of the registry, one that states no limit included, in the window of its `base_id`). A reservation of a
closed model raises `RateLimited` with `.limit` "closed" and `.until` before any window check, counting nothing, and
the first one at or after `until` is checked as before. Nothing in the package closed a model until v1.812 (row
BUDGET3c), from which the executor closes one on a provider's 429 (tests/test_executor_rate_limit_close.py).
"""

import dataclasses
import inspect
import math
from pathlib import Path

import pytest

from model_routing import (Completion, Executor, FakeProvider, Model, RateLimited, RateLimiter, Registry, Router,
                           Stats, Task, Variant)

ROOT = Path(__file__).resolve().parents[1]
MESSAGES = [{"role": "user", "content": "x"}]


class Clock:
    def __init__(self, now=0.0):
        self.now = now
        self.reads = 0

    def __call__(self):
        self.reads += 1
        return self.now


def limiter(limits=None, **kwargs):
    clock = Clock()
    return RateLimiter({"f/a": {"rpm_limit": 3}, "f/b": {"rpm_limit": 3}} if limits is None else limits,
                       clock=clock, **kwargs), clock


def refused(rl, model, tokens=0, batch=False):
    with pytest.raises(RateLimited) as caught:
        rl.reserve(model, tokens, batch=batch)
    return caught.value


# --- the close and its end ------------------------------------------------------------------------------------------

def test_a_close_of_30_s_refuses_at_29_9_s_and_admits_at_30_s():
    rl, clock = limiter()
    assert rl.close("f/a", 30) == 30.0
    clock.now = 29.9
    refusal = refused(rl, "f/a")
    assert (refusal.model, refusal.limit, refusal.batch, refusal.used, refusal.allowed) == ("f/a", "closed", False,
                                                                                            None, None)
    assert refusal.until == 30.0 and type(refusal.until) is float
    assert str(refusal) == "'f/a' is closed until 30.0 on the limiter's clock"
    assert rl.counts("f/a")["requests"] == 0  # the refusal counted nothing
    clock.now = 30.0
    assert rl.reserve("f/a", 5) is None
    assert rl.counts("f/a") == {"requests": 1, "tokens": 5, "batch_requests": 0, "batch_tokens": 0}


def test_the_close_starts_at_the_clock_read_under_the_lock():
    clock, held = Clock(100.0), []

    def read():  # review iter-712 nit 2: each read records whether the limiter's lock is held
        held.append(rl._lock.locked())
        return clock()

    rl = RateLimiter({"f/a": {"rpm_limit": 3}}, clock=read)
    assert rl.close("f/a", 2.5) == 102.5
    assert held == [True]
    clock.now = 102.4
    assert refused(rl, "f/a").until == 102.5
    rl.close("f/z", 1)
    refused(rl, "f/z")  # a model limits lacks, closed, reads it with the lock held too
    clock.now = 102.5
    rl.reserve("f/a", 0)
    assert held == [True] * 5


def test_the_first_reservation_after_the_end_is_checked_as_before():
    rl, clock = limiter({"f/a": {"rpm_limit": 1}})
    rl.close("f/a", 10)
    clock.now = 10.0
    rl.reserve("f/a", 0)
    refusal = refused(rl, "f/a")  # the window, not the close, refuses the second
    assert (refusal.limit, refusal.used, refusal.allowed, refusal.until) == ("rpm_limit", 1, 1.0, None)
    assert str(refusal) == "'f/a' would pass the rpm_limit: 1 used of 1.0 in the window"


def test_a_batch_reservation_of_a_closed_model_is_refused_with_batch_false():
    rl, clock = limiter()
    rl.close("f/a", 30)
    refusal = refused(rl, "f/a", batch=True)
    assert (refusal.limit, refusal.batch, refusal.until) == ("closed", False, 30.0)


def test_the_close_comes_before_any_window_check():
    rl, clock = limiter({"f/a": {"rpm_limit": 1, "tpm_limit": 10}})
    rl.reserve("f/a", 10)
    rl.close("f/a", 5)
    assert refused(rl, "f/a", tokens=11).limit == "closed"
    assert rl.counts("f/a") == {"requests": 1, "tokens": 10, "batch_requests": 0, "batch_tokens": 0}


def test_the_argument_checks_come_before_the_close():
    rl, clock = limiter()
    rl.close("f/a", 30)
    with pytest.raises(ValueError, match="^tokens must be an int >= 0, got -1$"):
        rl.reserve("f/a", -1)
    with pytest.raises(ValueError, match="^batch must be a bool, got 1$"):
        rl.reserve("f/a", 0, batch=1)


# --- the default and the cap ----------------------------------------------------------------------------------------

def test_a_close_naming_no_time_lasts_the_default_minute():
    rl, clock = limiter()
    assert rl.close("f/a") == 60.0
    clock.now = 59.9
    assert refused(rl, "f/a").until == 60.0
    clock.now = 60.0
    rl.reserve("f/a", 0)


def test_close_s_sets_the_default():
    rl, clock = limiter(close_s=12)
    assert rl.close("f/a") == 12.0
    assert rl.close("f/b", None) == 12.0


@pytest.mark.parametrize("seconds", [300, 301, 10 ** 6, 1e300, 10 ** 400])
def test_a_close_is_capped_at_five_minutes(seconds):
    rl, clock = limiter()
    assert rl.close("f/a", seconds) == 300.0
    clock.now = 299.9
    refused(rl, "f/a")
    clock.now = 300.0
    rl.reserve("f/a", 0)


def test_max_close_s_caps_the_default_and_a_named_time():
    rl, clock = limiter(max_close_s=5)
    assert rl.close("f/a") == 5.0
    assert rl.close("f/b", 30) == 5.0


def test_a_max_close_s_of_0_closes_nothing():
    rl, clock = limiter(max_close_s=0)
    assert rl.close("f/a", 30) == 0.0
    rl.reserve("f/a", 0)


def test_a_close_of_0_seconds_refuses_nothing():
    rl, clock = limiter()
    clock.now = 7.0
    assert rl.close("f/a", 0) == 7.0
    rl.reserve("f/a", 0)


def test_a_close_never_shortens_another():
    rl, clock = limiter()
    assert rl.close("f/a", 100) == 100.0
    clock.now = 20.0
    assert rl.close("f/a", 10) == 100.0
    clock.now = 50.0
    assert refused(rl, "f/a").until == 100.0
    assert rl.close("f/a", 80) == 130.0  # a later end replaces it
    clock.now = 129.9
    assert refused(rl, "f/a").until == 130.0


def test_from_registry_takes_close_s_and_max_close_s():
    base = Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=3)
    clock = Clock()
    rl = RateLimiter.from_registry(Registry([base]), clock=clock, close_s=7, max_close_s=20)
    assert rl.close("v/a") == 7.0
    assert rl.close("v/a", 50) == 20.0


# --- where a model closes -------------------------------------------------------------------------------------------

def test_another_model_is_unaffected():
    rl, clock = limiter()
    rl.close("f/a", 30)
    rl.reserve("f/b", 4)
    assert rl.counts("f/b") == {"requests": 1, "tokens": 4, "batch_requests": 0, "batch_tokens": 0}
    rl.reserve("f/z", 0)  # a model limits lacks, not closed, is admitted and counted nowhere


def test_a_model_with_no_limits_closes():
    rl, clock = limiter()
    assert rl.close("f/z", 30) == 30.0
    refusal = refused(rl, "f/z")
    assert (refusal.model, refusal.limit, refusal.until) == ("f/z", "closed", 30.0)
    clock.now = 30.0
    rl.reserve("f/z", 0)
    with pytest.raises(ValueError, match="^no limits for model 'f/z'$"):
        rl.counts("f/z")


def test_with_no_close_held_a_model_with_no_limits_reads_no_clock():
    rl, clock = limiter()
    rl.reserve("f/z", 0)
    assert clock.reads == 0
    rl.close("f/a", 30)
    rl.reserve("f/z", 0)
    assert clock.reads == 2  # the close, and the reservation that checks for one


def test_the_first_reservation_after_the_end_drops_the_close():
    rl, clock = limiter()
    rl.close("f/a", 10)
    clock.now = 10.0
    rl.reserve("f/a", 0)
    reads = clock.reads
    rl.reserve("f/z", 0)
    assert clock.reads == reads  # the limiter holds no close, so a model limits lacks reads no clock again


def test_each_key_of_limits_closes_alone():
    rl, clock = limiter({"v/a": {"rpm_limit": 3}, "v/a@high": {"rpm_limit": 3}})
    rl.close("v/a", 30)
    rl.reserve("v/a@high", 0)
    refused(rl, "v/a")


def test_a_variant_and_its_base_share_a_close():
    base = Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=3, tpm_limit=30)
    high = dataclasses.replace(base, id="v/a@high", variant=Variant("high"))
    clock = Clock()
    rl = RateLimiter.from_registry(Registry([base, high]), clock=clock)
    rl.close("v/a@high", 30)
    assert (refused(rl, "v/a").model, refused(rl, "v/a@high").model) == ("v/a", "v/a@high")
    clock.now = 30.0
    rl.reserve("v/a", 0)
    rl.close("v/a", 10)
    assert refused(rl, "v/a@high").until == 40.0


def test_two_variants_routed_without_their_base_share_its_close():
    base = Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=2)
    one = dataclasses.replace(base, id="v/a@one", variant=Variant("one"))
    two = dataclasses.replace(base, id="v/a@two", variant=Variant("two"))
    rl = RateLimiter.from_registry(Registry([one, two]), clock=Clock())
    rl.close("v/a@one", 30)
    assert refused(rl, "v/a@two").until == 30.0
    assert refused(rl, "v/a").until == 30.0  # the base's own ID names that window


def test_a_registry_model_that_states_no_limit_and_its_variant_share_a_close():
    base = Model("v/a", "v", 1.0, 2.0, 100_000)
    high = dataclasses.replace(base, id="v/a@high", variant=Variant("high"))
    other = Model("w/b", "w", 1.0, 2.0, 100_000, rpm_limit=3)
    rl = RateLimiter.from_registry(Registry([base, high, other]), clock=Clock())
    rl.close("v/a", 30)
    assert refused(rl, "v/a@high").until == 30.0
    rl.reserve("w/b", 0)
    rl.reserve("x/unknown", 0)
    rl.close("x/unknown", 5)
    assert refused(rl, "x/unknown").until == 5.0


# --- refused values -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", [-1, -0.5, math.inf, -math.inf, math.nan, True, False, "30", [30]])
def test_close_refuses_any_other_seconds(value):
    rl, clock = limiter()
    with pytest.raises(ValueError, match="^seconds must be None or a finite number of at least 0, got "):
        rl.close("f/a", value)
    rl.reserve("f/a", 0)  # nothing closed


@pytest.mark.parametrize("model", [None, 1, b"f/a"])
def test_close_refuses_a_model_that_is_no_str(model):
    rl, clock = limiter()
    with pytest.raises(ValueError, match="^model must be a str, got "):
        rl.close(model, 30)


@pytest.mark.parametrize("name", ["close_s", "max_close_s"])
@pytest.mark.parametrize("value", [-1, -0.5, math.inf, math.nan, 10 ** 400, True, "60", None])
def test_close_s_and_max_close_s_refuse_any_other_value(name, value):
    with pytest.raises(ValueError, match=f"^{name} must be a number of at least 0 that is finite as a float, got "):
        RateLimiter({"f/a": {"rpm_limit": 1}}, **{name: value})
    with pytest.raises(ValueError, match=f"^{name} must be a number of at least 0 that is finite as a float, got "):
        RateLimiter.from_registry(Registry([Model("v/a", "v", 1.0, 2.0, 100_000)]), **{name: value})


@pytest.mark.parametrize("name, default", [("close_s", 60.0), ("max_close_s", 300.0)])
def test_close_s_and_max_close_s_are_keyword_only(name, default):
    # review iter-712 nit 1: each name, on both constructors, where one positional call checked neither
    for built in (RateLimiter.__init__, RateLimiter.from_registry):
        parameter = inspect.signature(built).parameters[name]
        assert (parameter.kind, parameter.default) == (inspect.Parameter.KEYWORD_ONLY, default)
    with pytest.raises(TypeError):
        RateLimiter({"f/a": {"rpm_limit": 1}}, 0.5, 60.0, None, 30)


# --- the refusal's attributes ---------------------------------------------------------------------------------------

def test_every_other_rate_limited_has_until_none_and_keeps_its_bytes():
    built = RateLimited("f/a", "tpm_limit", True, 7, 2.5)
    assert built.until is None
    assert str(built) == "'f/a' would pass the batch share of its tpm_limit: 7 used of 2.5 in the window"
    assert (built.model, built.limit, built.batch, built.used, built.allowed) == ("f/a", "tpm_limit", True, 7, 2.5)
    closed = RateLimited("f/a", "closed", False, None, None, until=4.5)
    assert str(closed) == "'f/a' is closed until 4.5 on the limiter's clock" and closed.until == 4.5
    assert (closed.attempts, closed.decision, closed.throttle_moves, closed.run) == ((), None, (), None)
    with pytest.raises(TypeError):
        RateLimited("f/a", "closed", False, None, None, 4.5)


def test_the_docstrings_name_the_close():
    assert RateLimiter.close.__doc__.count("4.6 v1.811") == 1
    assert "``close``" in RateLimiter.__doc__ and "4.6 v1.811" in RateLimiter.__doc__
    assert "``until``" in RateLimited.__doc__ and "4.6 v1.811" in RateLimited.__doc__


# --- an executor meets a closed model as any refusal ----------------------------------------------------------------

class Log:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


def test_an_executor_moves_past_a_closed_model_with_no_provider_call():
    a = Model("f/a", "fa", 1.0, 5.0, 100_000)
    b = Model("f/b", "fb", 3.0, 15.0, 100_000)
    stats = Stats()
    stats.add("o", "f/a", 95, 100)
    stats.add("o", "f/b", 97, 100)
    router = Router(Registry([a, b]), {"o": Task("o", 0.8)}, stats)
    clock = Clock()
    rl = RateLimiter({"f/a": {"rpm_limit": 100}}, clock=clock)
    rl.close("f/a", 30)
    log, ids = Log(), iter(f"c{i}" for i in range(10))
    provider = FakeProvider({"f/a": lambda m: Completion("ok", 10, 2), "f/b": lambda m: Completion("ok", 10, 2)})
    executor = Executor(router, provider, monitor=log, clock=lambda: 0.0, now=lambda: "2026-12-05T00:00:00Z",
                        id_factory=lambda: next(ids), random=lambda: 0.0, rate_limiter=rl)
    result = executor.call("o", MESSAGES, prompt_tokens=10)
    assert [model for model, _ in provider.calls] == ["f/b"]
    assert result.model == "f/b"
    assert log.records[-1]["throttle_moves"] == [{"entry": "f/a", "model": "f/a", "limit": "closed", "batch": False}]
    clock.now = 30.0
    executor.call("o", MESSAGES, prompt_tokens=10)
    assert [model for model, _ in provider.calls] == ["f/b", "f/a"]


# --- the spec -------------------------------------------------------------------------------------------------------

def test_design_4_6_states_v1_811():
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet ends 4.6
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    # from v1.1195 (row RL1): 4.6 up to v1.1195's block, which follows v1.873's sub-bullet and ends 4.6
    four6 = design[design.index("### 4.6 Budgets"):design.index("\n- v1.1195 a `RateLimiter` key ")]
    lines = four6.rstrip("\n").split("\n")
    # one further from the end from v1.873 (row BUDGET7a), whose sub-bullet ends 4.6
    assert lines[-3].startswith("  - v1.811 a close (row BUDGET3, part BUDGET3b): ")
    assert lines[-4].startswith("  - v1.809 wordings (row T91, ")
    bullet = lines[-3]
    assert bullet.isascii()
    for words in ("`RateLimiter(limits, batch_share=0.5, window_s=60.0, clock=None, *, close_s=60.0, "
                  "max_close_s=300.0)`", "`.close(model, seconds=None) -> float`", "`now + min(seconds, max_close_s)`",
                  "so a close never shortens another", "in the one window of its `base_id`",
                  "`'<model>' is closed until <until> on the limiter's clock`",
                  "`RateLimited(model, limit, batch, used, allowed, *, until=None)`",
                  "Not in this version: the executor closing a model on a 429",
                  "Tests (tests/test_rate_limiter_close.py): "):
        assert bullet.count(words) == 1, words


def test_changelog_line_v1_811():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").split("\n")
    line = [x for x in changelog if x.startswith("- v1.811 (")]
    assert len(line) == 1
    assert line[0].startswith("- v1.811 (2026-12-05): spec, code and tests (4.6, row BUDGET3, part BUDGET3b). ")
    assert line[0].isascii() and len(line[0].encode("utf-8")) <= 600


def test_v1_811s_clause_left_the_status_line():
    # named test_the_status_line_leads_with_v1_811 until v1.812 (row BUDGET3c), whose clause led it, and
    # test_the_status_line_holds_v1_811 until v1.816 (row BUDGET5), whose clause took the line's fifth place from it
    status = (ROOT / "DESIGN.md").read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.811, " not in status and "`RateLimiter.close` closes " not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and status.isascii()
