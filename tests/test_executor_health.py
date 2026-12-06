"""DESIGN 7 v1.836 (row HEALTH1, part HEALTH1a): a model whose provider calls keep failing is skipped for a time.

`Executor(..., open_after_errors=N, open_for_s=S)`: N `ProviderError`s on a model with no completion between open it
for S seconds on the executor's clock, and a call's route loop skips an open plain entry with no reservation, hold,
provider call, attempt or record, each skip on the call's later attempt records as `health_moves`; the first call at
or after the opening's end tries the model again, a completion closing it and an error opening it again. An invalid
output is no provider error. Committed ahead of the code (v1.836 red commit): on v1.835 `Executor` takes neither
parameter, so every test that builds one fails.
"""

import inspect
import json
import math
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Completion, Executor, FakeProvider, Model, ProviderError,
                           RateLimited, RateLimiter, Registry, Router, Stats, Task)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MESSAGES = [{"role": "user", "content": "x"}]

# fiction prices, USD per 1M tokens: f/a is the cheapest of three that clear, so it routes first, then f/b, then f/c
A = Model("f/a", "fa", 1.0, 5.0, 100_000)
B = Model("f/b", "fb", 2.0, 10.0, 100_000)
C = Model("f/c", "fc", 3.0, 15.0, 100_000)


class Log:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


class Clock:
    def __init__(self):
        self.now = 0.0
        self.reads = 0

    def __call__(self):
        self.reads += 1
        return self.now


def _router(models=(A, B, C)):
    stats = Stats()
    tasks = {"o": Task("o", 0.8), "s": Task("s", 0.8, shadow_rate=1.0, shadow_route="f/c")}
    for name in tasks:
        for model, successes in (("f/a", 95), ("f/b", 97), ("f/c", 99)):
            stats.add(name, model, successes, 100)
    return Router(Registry(list(models)), tasks, stats)


def _ok(messages):
    return Completion("ok", 1000, 200)


def _down(messages):
    raise ProviderError("outage")


def _executor(script, clock=None, router=None, **kwargs):
    log, ids = Log(), iter(f"c{i}" for i in range(1000))
    provider = FakeProvider(script)
    clock = clock or Clock()
    executor = Executor(router or _router(), provider, monitor=log, clock=clock,
                        now=lambda: "2026-12-06T00:00:00Z", id_factory=lambda: next(ids), random=lambda: 0.0,
                        **kwargs)
    return executor, provider, log, clock


def _called(provider):
    return [model for model, _ in provider.calls]


def _health(records):
    return [record.get("health_moves") for record in records]


# --- the parameters --------------------------------------------------------------------------------------------

def test_both_parameters_are_keyword_only_after_rate_limiter_with_their_defaults():
    params = list(inspect.signature(Executor.__init__).parameters.values())
    names = [p.name for p in params]
    at = names.index("rate_limiter")
    assert names[at + 1:at + 3] == ["open_after_errors", "open_for_s"]
    for name, default in (("open_after_errors", None), ("open_for_s", 60.0)):
        param = params[names.index(name)]
        assert param.kind is inspect.Parameter.KEYWORD_ONLY and param.default == default
        assert type(param.default) is type(default)


@pytest.mark.parametrize("value", [0, -1, True, False, 1.0, "3", 2.5])
def test_open_after_errors_must_be_none_or_an_int_of_at_least_1(value):
    with pytest.raises(ValueError, match=r"^open_after_errors must be None or an int >= 1, got "
                                         + __import__("re").escape(repr(value)) + "$"):
        _executor({"f/a": _ok}, open_after_errors=value)


@pytest.mark.parametrize("value", [0, 0.0, -1, -0.5, math.nan, math.inf, True, "60", None, 10 ** 400])
def test_open_for_s_must_be_a_finite_number_above_0_even_with_no_rule(value):
    with pytest.raises(ValueError, match=r"^open_for_s must be a finite number above 0, got "
                                         + __import__("re").escape(repr(value)) + "$"):
        _executor({"f/a": _ok}, open_for_s=value)


@pytest.mark.parametrize("errors,seconds", [(1, 0.5), (3, 60), (2, 1e-9), (5, 10 ** 6)])
def test_valid_values_are_taken(errors, seconds):
    executor, *_ = _executor({"f/a": _ok}, open_after_errors=errors, open_for_s=seconds)
    assert executor.call("o", MESSAGES).text == "ok"


# --- opening, skipping and trying again -------------------------------------------------------------------------

def test_three_errors_open_a_model_and_calls_before_the_end_skip_it_with_no_provider_call():
    executor, provider, log, clock = _executor({"f/a": _down, "f/b": _ok, "f/c": _ok},
                                               open_after_errors=3, open_for_s=100)
    for _ in range(3):
        assert executor.call("o", MESSAGES).model == "f/b"
    assert _called(provider) == ["f/a", "f/b"] * 3
    assert all("health_moves" not in record for record in log.records)
    del provider.calls[:]
    del log.records[:]
    clock.now = 99.5
    result = executor.call("o", MESSAGES)
    assert result.model == "f/b" and [a.model for a in result.attempts] == ["f/b"]
    assert _called(provider) == ["f/b"]
    [record] = log.records
    assert record["health_moves"] == [{"entry": "f/a", "model": "f/a", "until": 100.0}]
    assert record["final"] is True and record["attempt"] == 0
    keys = list(record)
    assert keys.index("health_moves") == keys.index("prompt_tokens") - 1


def test_the_first_call_at_the_opening_end_tries_the_model_and_a_completion_closes_it():
    script = {"f/a": _down, "f/b": _ok, "f/c": _ok}
    executor, provider, log, clock = _executor(script, open_after_errors=3, open_for_s=100)
    for _ in range(3):
        executor.call("o", MESSAGES)
    clock.now = 100.0
    script["f/a"] = _ok
    del provider.calls[:]
    assert executor.call("o", MESSAGES).model == "f/a"
    script["f/a"] = _down
    for _ in range(2):  # the run starts again from 0, so two errors do not open it
        assert executor.call("o", MESSAGES).model == "f/b"
    assert _called(provider) == ["f/a", "f/a", "f/b", "f/a", "f/b"]
    executor.call("o", MESSAGES)  # the third error opens it again
    del provider.calls[:]
    executor.call("o", MESSAGES)
    assert _called(provider) == ["f/b"]


def test_an_error_after_an_opening_ends_opens_it_again_at_once_from_that_error():
    executor, provider, log, clock = _executor({"f/a": _down, "f/b": _ok, "f/c": _ok},
                                               open_after_errors=3, open_for_s=100)
    for _ in range(3):
        executor.call("o", MESSAGES)
    clock.now = 150.0
    del provider.calls[:]
    executor.call("o", MESSAGES)
    assert _called(provider) == ["f/a", "f/b"]
    del provider.calls[:]
    del log.records[:]
    clock.now = 249.0
    executor.call("o", MESSAGES)
    assert _called(provider) == ["f/b"]
    assert log.records[0]["health_moves"] == [{"entry": "f/a", "model": "f/a", "until": 250.0}]


def test_a_completion_between_errors_starts_the_count_again():
    calls = iter([_down, _down, _ok, _down, _down, _down])
    script = {"f/a": lambda messages: next(calls)(messages), "f/b": _ok, "f/c": _ok}
    executor, provider, log, clock = _executor(script, open_after_errors=3, open_for_s=100)
    for _ in range(5):
        executor.call("o", MESSAGES)
    assert _called(provider).count("f/a") == 5
    executor.call("o", MESSAGES)  # the third error in a row since the completion
    del provider.calls[:]
    executor.call("o", MESSAGES)
    assert _called(provider) == ["f/b"]


def test_an_invalid_output_adds_nothing_to_a_run():
    executor, provider, log, clock = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok},
                                               open_after_errors=1, open_for_s=100)
    for _ in range(4):
        with pytest.raises(AllModelsFailed):
            executor.call("o", MESSAGES, validate=lambda text: False)
    assert _called(provider) == ["f/a", "f/b", "f/c"] * 4
    assert all("health_moves" not in record for record in log.records)


def test_a_bug_counts_nothing():
    def bug(messages):
        raise KeyError("bug")

    executor, provider, log, clock = _executor({"f/a": bug, "f/b": _ok, "f/c": _ok}, open_after_errors=1)
    for _ in range(2):
        with pytest.raises(KeyError):
            executor.call("o", MESSAGES)
    assert _called(provider) == ["f/a", "f/a"]


def test_open_after_one_error_with_the_default_open_for_s():
    executor, provider, log, clock = _executor({"f/a": _down, "f/b": _ok, "f/c": _ok}, open_after_errors=1)
    executor.call("o", MESSAGES)
    del log.records[:]
    clock.now = 59.0
    executor.call("o", MESSAGES)
    assert log.records[0]["health_moves"] == [{"entry": "f/a", "model": "f/a", "until": 60.0}]
    clock.now = 60.0
    del provider.calls[:]
    executor.call("o", MESSAGES)
    assert _called(provider) == ["f/a", "f/b"]


def test_an_opening_found_ended_is_not_read_again_when_no_answer_or_error_follows():
    def bug(messages):
        raise KeyError("bug")

    script = {"f/a": _down, "f/b": _ok, "f/c": _ok}
    executor, provider, log, clock = _executor(script, open_after_errors=1, open_for_s=10)
    executor.call("o", MESSAGES)
    clock.now = 10.0
    script["f/a"] = bug  # a bug counts nothing and clears nothing, so only the drop at the read ends the opening
    reads = clock.reads
    with pytest.raises(KeyError):
        executor.call("o", MESSAGES)
    assert clock.reads - reads == 2  # the read that finds the opening ended, then the call's start
    reads = clock.reads
    with pytest.raises(KeyError):
        executor.call("o", MESSAGES)
    assert clock.reads - reads == 1  # the call's start alone: the opening was dropped


# --- what a call raises and records ----------------------------------------------------------------------------

def test_every_entry_skipped_raises_all_models_failed_with_no_provider_call():
    executor, provider, log, clock = _executor({"f/a": _down, "f/b": _down, "f/c": _down}, open_after_errors=1)
    with pytest.raises(AllModelsFailed) as first:
        executor.call("o", MESSAGES)
    assert str(first.value) == "all 3 routed models failed for task 'o'"
    assert first.value.health_moves == ()
    del provider.calls[:]
    del log.records[:]
    with pytest.raises(AllModelsFailed) as second:
        executor.call("o", MESSAGES)
    assert str(second.value) == "all 0 routed models failed for task 'o'; 3 skipped while open"
    assert second.value.attempts == () and provider.calls == [] and log.records == []
    assert second.value.health_moves == tuple({"entry": m, "model": m, "until": 60.0} for m in ("f/a", "f/b", "f/c"))


def test_the_last_entry_not_skipped_writes_the_final_record():
    script = {"f/a": _ok, "f/b": _ok, "f/c": _down}
    executor, provider, log, clock = _executor(script, open_after_errors=1)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/b"])  # opens f/c
    script["f/a"] = script["f/b"] = _down
    del log.records[:]
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES)
    assert [(r["model"], r["final"]) for r in log.records] == [("f/a", False), ("f/b", True)]
    assert _health(log.records) == [None, None]
    assert str(raised.value) == "all 2 routed models failed for task 'o'; 1 skipped while open"


def test_all_models_failed_with_no_skip_keeps_its_message_and_an_empty_health_moves():
    executor, *_ = _executor({"f/a": _down, "f/b": _down, "f/c": _down})
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES)
    assert str(raised.value) == "all 3 routed models failed for task 'o'"
    assert raised.value.health_moves == ()


def test_a_skip_leaves_the_last_refusal_so_the_call_raises_the_entry_before():
    limiter = RateLimiter({"f/a": {"rpm_limit": 1}}, clock=lambda: 0.0)
    script = {"f/a": _ok, "f/b": _down, "f/c": _ok}
    executor, provider, log, clock = _executor(script, open_after_errors=1, rate_limiter=limiter)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/c"])  # opens f/b
    limiter.reserve("f/a", 0)  # f/a's one request in the window is used
    del provider.calls[:]
    with pytest.raises(RateLimited) as raised:
        executor.call("o", MESSAGES, exclude_models=["f/c"])
    assert raised.value.model == "f/a" and provider.calls == []
    assert [move["model"] for move in raised.value.throttle_moves] == ["f/a"]


def test_a_shadows_error_counts_toward_its_models_run():
    executor, provider, log, clock = _executor({"f/a": _ok, "f/b": _ok, "f/c": _down}, open_after_errors=1)
    assert executor.call("s", MESSAGES).model == "f/a"
    assert _called(provider) == ["f/a", "f/c"]  # the shadow's call of f/c raised, which opens it
    del provider.calls[:]
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/b"])
    assert str(raised.value) == "all 0 routed models failed for task 'o'; 1 skipped while open"
    assert provider.calls == []


def test_a_completion_that_fails_validate_still_ends_the_run():
    calls = iter([_down, lambda messages: Completion("bad", 1000, 200), _down])
    script = {"f/a": lambda messages: next(calls)(messages), "f/b": _ok, "f/c": _ok}
    executor, provider, log, clock = _executor(script, open_after_errors=2)
    for _ in range(3):
        assert executor.call("o", MESSAGES, validate=lambda text: text != "bad").model == "f/b"
    assert [r["outcome"] for r in log.records if r["model"] == "f/a"] == ["error", "invalid", "error"]
    script["f/a"] = _ok
    assert executor.call("o", MESSAGES).model == "f/a"  # two errors, but the invalid completion came between


def test_an_opening_found_ended_is_dropped_so_later_calls_read_no_clock_for_it():
    script = {"f/a": _down, "f/b": _ok, "f/c": _ok}
    executor, provider, log, clock = _executor(script, open_after_errors=1, open_for_s=10)
    executor.call("o", MESSAGES)
    clock.now = 10.0
    script["f/a"] = _ok
    reads = clock.reads
    executor.call("o", MESSAGES, exclude_models=["f/a"])  # f/a not on the route: no read
    assert clock.reads - reads == 2  # the f/b call's two latency reads
    reads = clock.reads
    executor.call("o", MESSAGES, exclude_models=["f/b"])  # the read that finds the opening ended, then f/a's call
    assert clock.reads - reads == 3 and _called(provider)[-1] == "f/a"


def test_with_no_model_open_the_route_loop_reads_no_clock():
    plain, *_, plain_clock = _executor({"f/a": _ok})
    ruled, *_, ruled_clock = _executor({"f/a": _ok}, open_after_errors=1)
    for executor in (plain, ruled):
        executor.call("o", MESSAGES)
        executor.call("o", MESSAGES)
    assert ruled_clock.reads == plain_clock.reads


def test_with_no_rule_records_and_messages_are_unchanged_by_the_parameters():
    def run(**kwargs):
        executor, provider, log, clock = _executor({"f/a": _down, "f/b": _down, "f/c": _ok}, **kwargs)
        for _ in range(3):
            executor.call("o", MESSAGES)
        return json.dumps(log.records), _called(provider), clock.reads

    assert run() == run(open_after_errors=None, open_for_s=5) == run(open_after_errors=4)


# --- the documents ---------------------------------------------------------------------------------------------

def test_the_docstrings_name_the_rule():
    assert "open_after_errors" in Executor.__doc__ and "open_for_s" in Executor.__doc__
    assert "DESIGN 7 v1.836" in Executor.__doc__ and "DESIGN 7 v1.836" in Executor.call.__doc__


def test_the_spec_changelog_and_status_lines_hold_v1_836():
    design = DESIGN.read_text(encoding="utf-8")
    assert "- v1.836 a model whose provider calls keep failing is skipped for a time (row HEALTH1, part HEALTH1a; " in design
    assert "- v1.836 `health_moves` (array), right after any `throttle_moves` and before `prompt_tokens`" in design
    assert ("| `health_moves` | array | a `.call`'s, a `.call_delegated` hand-off's or a `.call_workflow` step's "
            "attempt records once a health rule has skipped one of its entries | v1.836 |") in design
    status = next(line for line in design.splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.836, 2026-12-06 (v1.836, spec, code and tests: `Executor` takes "
                             "`open_after_errors` and `open_for_s`")
    last = CHANGELOG.read_text(encoding="utf-8").splitlines()[-1]
    assert last.startswith("- v1.836 (2026-12-06): spec, code and tests (7, 8.1, row HEALTH1, part HEALTH1a). ")
    assert len(last.encode("utf-8")) <= 600
