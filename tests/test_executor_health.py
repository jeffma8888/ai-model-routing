"""DESIGN 7 v1.836 (row HEALTH1, part HEALTH1a): a model whose provider calls keep failing is skipped for a time.

`Executor(..., open_after_errors=N, open_for_s=S)`: N `ProviderError`s on a model with no completion between open it
for S seconds on the executor's clock, and a call's route loop skips an open plain entry with no reservation, hold,
provider call, attempt or record, each skip on the call's later attempt records as `health_moves`; the first call at
or after the opening's end tries the model again, a completion closing it and an error opening it again. An invalid
output is no provider error. Committed ahead of the code (v1.836 red commit): on v1.835 `Executor` takes neither
parameter, so every test that builds one fails.

From v1.837 (row T107, review iter-741 should-fix 1 to 3, nits 1 to 7) it also pins what v1.836 states and left
unpinned: a skip leaves a downgrade move, so a call raises its `BudgetExceeded`; a hand-off given no `harness` and a
workflow step skip an open model with `health_moves` on their records; a cascade's and a procedure's records after a
plain skip carry it and a shadow's never does; a skip after a call's last record is on no record or exception; and
`open_for_s` is kept as a float. The v1.837 red commit fails two tests on v1.836: an error that would shorten an
opening (v1.836 keeps the latest error's end, not the later one) and the `Executor` docstring's thread paragraph.

From v1.838 (row T108, review iter-742 should-fix 1 and 2, nits 1 to 3), a docs-and-tests version, it pins v1.837's
CHANGELOG line and Status clause restated (a skip after a call's last record is on no record and on no exception but
`AllModelsFailed`), a shadow's record with and without a `shadow_runner`, an error after an opening ended opening it
from that error with the ended end still held, and the route loop's clock read under the health lock.
"""

import inspect
import json
import math
import re
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetExceeded, BudgetLedger, Completion, Executor,
                           FakeProvider, Model, ProcedureResult, ProviderError, RateLimited, RateLimiter, Registry,
                           Router, Stats, Task)
from test_cascade_rate_limits import CID, _router as cascade_router
from test_delegated_rate_limits import BRIEF, _decision as delegate_decision, _router as delegated_router
from test_procedure_rate_limits import PID, SMALL, _proc, _router as procedure_router
from test_workflow_rate_limits import MESSAGES as STEP_MESSAGES, WF, _router as workflow_router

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
                                         + re.escape(repr(value)) + "$"):
        _executor({"f/a": _ok}, open_after_errors=value)


@pytest.mark.parametrize("value", [0, 0.0, -1, -0.5, math.nan, math.inf, True, "60", None, 10 ** 400])
def test_open_for_s_must_be_a_finite_number_above_0_even_with_no_rule(value):
    with pytest.raises(ValueError, match=r"^open_for_s must be a finite number above 0, got "
                                         + re.escape(repr(value)) + "$"):
        _executor({"f/a": _ok}, open_for_s=value)


@pytest.mark.parametrize("errors,seconds", [(1, 0.5), (3, 60), (2, 1e-9), (5, 10 ** 6)])
def test_valid_values_are_taken(errors, seconds):
    executor, *_ = _executor({"f/a": _ok}, open_after_errors=errors, open_for_s=seconds)
    assert type(executor.open_for_s) is float and executor.open_for_s == seconds  # review iter-741 nit 5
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


def test_an_opening_is_read_only_with_its_model_on_the_route_and_one_found_ended_is_tried():  # iter-741 nit 6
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
    assert status.startswith("Status: v1.838, 2026-12-06 (v1.838, ")
    assert "(row T107); v1.836, spec, code and tests: `Executor` takes `open_after_errors` and `open_for_s`" in status
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    # from v1.837 (row T107) the v1.836 line is one further from the end, and v1.837's clause leads the Status line;
    # from v1.838 (row T108) one further again, and v1.838's leads
    assert changelog[-3].startswith("- v1.836 (2026-12-06): spec, code and tests (7, 8.1, row HEALTH1, part HEALTH1a). ")
    assert len(changelog[-3].encode("utf-8")) <= 600


# --- v1.837 (row T107, review iter-741 should-fix 1 to 3, nits 1 to 7) ----------------------------------------------

def test_a_skip_leaves_a_downgrade_move_so_the_call_raises_its_budget_exceeded():
    # should-fix 3: with the skip below the move check, the skip of f/b would drop f/a's move and the call would raise
    # AllModelsFailed; a downgrade budget of 0.003 admits f/b's hold of 0.002 at 0 prompt tokens and refuses f/a's of
    # 0.011 at 10,000
    ledger = BudgetLedger([Budget("d", 0.003, "downgrade")])
    executor, provider, log, clock = _executor({"f/a": _ok, "f/b": _down, "f/c": _ok}, open_after_errors=1,
                                               ledger=ledger)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/c"], prompt_tokens=0)  # f/b's error opens it
    del provider.calls[:]
    del log.records[:]
    with pytest.raises(BudgetExceeded) as raised:
        executor.call("o", MESSAGES, exclude_models=["f/c"], prompt_tokens=10_000)
    assert raised.value.model == "f/a" and raised.value.budget.name == "d" and provider.calls == []
    # nit 4: the skip came after the call's last record, so no record and no exception holds it
    assert not hasattr(raised.value, "health_moves")
    assert [r.get("budget_event") for r in log.records] == ["refused"]
    assert all("health_moves" not in r for r in log.records)


def test_a_skip_after_the_last_record_is_on_no_record_or_exception_and_an_entry_after_the_answer_is_not_skipped():
    limiter = RateLimiter({"f/a": {"rpm_limit": 1}}, clock=lambda: 0.0)
    executor, provider, log, clock = _executor({"f/a": _ok, "f/b": _down, "f/c": _ok}, open_after_errors=1,
                                               rate_limiter=limiter)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/c"])  # f/b's error opens it
    del log.records[:]
    assert executor.call("o", MESSAGES, exclude_models=["f/c"]).model == "f/a"  # f/b, after the answer, not reached
    assert _health(log.records) == [None]
    del log.records[:]
    with pytest.raises(RateLimited) as raised:  # f/a's one request in the window is used
        executor.call("o", MESSAGES, exclude_models=["f/c"])
    assert raised.value.model == "f/a" and not hasattr(raised.value, "health_moves")
    assert [r.get("throttle_event") for r in log.records] == ["refused"]  # v1.814's throttle record, without it
    assert all("health_moves" not in r for r in log.records)


def test_a_hand_off_given_no_harness_skips_an_open_model_and_its_records_carry_health_moves():
    executor, provider, log, clock = _executor({"f/a": _down, "f/b": _ok}, router=delegated_router(),
                                               open_after_errors=1)
    assert executor.call_delegated(delegate_decision(executor), BRIEF).model == "f/b"  # f/a's error opens it
    del provider.calls[:]
    del log.records[:]
    assert executor.call_delegated(delegate_decision(executor), BRIEF).model == "f/b"
    assert _called(provider) == ["f/b"]
    [record] = log.records
    assert record["tags"]["delegated"] == "true" and record["final"] is True
    assert record["health_moves"] == [{"entry": "f/a", "model": "f/a", "until": 60.0}]


def test_a_workflow_step_skips_an_open_model_and_its_records_carry_health_moves():
    executor, provider, log, clock = _executor({"f/small": _ok, "f/large": _down}, router=workflow_router(),
                                               open_after_errors=1)
    first = executor.call_workflow(executor.router.select_workflow(WF, "cost_effective"), STEP_MESSAGES)
    assert first.routes == (("extract", "f/small"), ("check", "f/small"))  # the check step's f/large error opens it
    del provider.calls[:]
    del log.records[:]
    run = executor.call_workflow(executor.router.select_workflow(WF, "cost_effective"), STEP_MESSAGES)
    assert run.error is None and run.routes == first.routes and _called(provider) == ["f/small", "f/small"]
    assert [(r["task"], r.get("health_moves")) for r in log.records] == [
        ("extract", None), ("check", [{"entry": "f/large", "model": "f/large", "until": 60.0}])]


def test_a_cascade_record_after_a_plain_skip_carries_health_moves():
    # under cost_blind the route is (f/s, the cascade, f/p); f/s, the cascade's strong leg, is never handed up to
    executor, provider, log, clock = _executor({"f/c": _ok, "f/s": _down, "f/p": _ok}, router=cascade_router(),
                                               open_after_errors=1)
    signals = {"sig": lambda text: False}
    executor.call("t", MESSAGES, "cost_blind", signals=signals, prompt_tokens=1000)  # f/s's error opens it
    assert _called(provider) == ["f/s", "f/c"]
    del provider.calls[:]
    del log.records[:]
    executor.call("t", MESSAGES, "cost_blind", signals=signals, prompt_tokens=1000)
    assert _called(provider) == ["f/c"]
    [record] = log.records
    assert (record["model"], record["cascade"]) == ("f/c", CID)
    assert record["health_moves"] == [{"entry": "f/s", "model": "f/s", "until": 60.0}]


def test_a_procedure_record_after_a_plain_skip_carries_health_moves():
    # under cost_blind the route is (f/b, the procedure)
    procedures = [_proc(lambda value, call: ProcedureResult(call(SMALL)), max_model_calls=1)]
    executor, provider, log, clock = _executor({"f/m": _ok, "f/b": _down}, router=procedure_router(),
                                               open_after_errors=1)
    executor.call("t", MESSAGES, "cost_blind", procedures=procedures)  # f/b's error opens it
    assert _called(provider) == ["f/b", "f/m"]
    del provider.calls[:]
    del log.records[:]
    assert executor.call("t", MESSAGES, "cost_blind", procedures=procedures).model == PID
    assert _called(provider) == ["f/m"]
    assert [r["model"] for r in log.records] == ["f/m", PID]
    assert _health(log.records) == [[{"entry": "f/b", "model": "f/b", "until": 60.0}]] * 2


@pytest.mark.parametrize("by_runner", [False, True], ids=["inline", "shadow_runner"])
def test_a_shadows_record_never_carries_health_moves(by_runner):
    # should-fix 2: the shadow runs no route loop, so its record has no `health_moves` even after its call's skip;
    # from v1.838 (row T108, review iter-742 should-fix 2) inline and by a `shadow_runner` that queues the job, run
    # once the call has returned, as DESIGN 7 v1.837's "run by a `shadow_runner` or not" says
    jobs = []
    executor, provider, log, clock = _executor({"f/a": _down, "f/b": _ok, "f/c": _ok}, open_after_errors=1,
                                               shadow_runner=jobs.append if by_runner else None)
    executor.call("o", MESSAGES)  # f/a's error opens it
    del provider.calls[:]
    del log.records[:]
    assert executor.call("s", MESSAGES).model == "f/b"
    assert _called(provider) == (["f/b"] if by_runner else ["f/b", "f/c"])
    assert len(jobs) == (1 if by_runner else 0)
    for job in jobs:
        job()
    assert _called(provider) == ["f/b", "f/c"]
    routed, shadow = log.records
    assert routed["shadow"] is False and routed["health_moves"] == [{"entry": "f/a", "model": "f/a", "until": 60.0}]
    assert (shadow["shadow"], shadow["model"]) == (True, "f/c") and "health_moves" not in shadow


def test_an_error_never_shortens_an_opening_the_model_holds():
    # nit 1: two threads' latency reads may reach the lock out of order; a clock set back stands in for the later one
    script = {"f/a": _ok, "f/b": _ok, "f/c": _down}
    executor, provider, log, clock = _executor(script, open_after_errors=1, open_for_s=10)
    clock.now = 100.0
    executor.call("s", MESSAGES)  # the shadow's error on f/c opens it until 110
    clock.now = 50.0
    executor.call("s", MESSAGES)  # a shadow still calls an open model (row HEALTH1b): an error read at 50
    assert _called(provider) == ["f/a", "f/c", "f/a", "f/c"]
    clock.now = 70.0
    del provider.calls[:]
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/b"])
    assert provider.calls == []
    assert raised.value.health_moves == ({"entry": "f/c", "model": "f/c", "until": 110.0},)
    # v1.838 (row T108, review iter-742 nit 3): an error after the opening ended opens it from that error with the
    # ended end still held: the route loop reads 105, before 110, so it keeps the end, and f/a's call moves the clock
    # to 120 before the shadow's error on f/c, so `max` meets 110 and keeps 130, holding no stale end

    def ok_at_120(messages):
        clock.now = 120.0
        return _ok(messages)

    script["f/a"] = ok_at_120
    clock.now = 105.0
    del provider.calls[:]
    executor.call("s", MESSAGES)
    assert _called(provider) == ["f/a", "f/c"] and clock.now == 120.0
    clock.now = 129.5
    del provider.calls[:]
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/b"])
    assert provider.calls == []
    assert raised.value.health_moves == ({"entry": "f/c", "model": "f/c", "until": 130.0},)


def test_the_route_loops_clock_read_holds_the_health_lock():
    # v1.838 (row T108, review iter-742 nit 2): DESIGN 7 v1.837 says the health lock is held while the route loop
    # reads the clock; a clock that records whether the lock is held shows it at that read and at no latency read
    held = []

    class LockClock(Clock):
        def __call__(self):
            held.append(executor._health_lock.locked())
            return super().__call__()

    executor, provider, log, clock = _executor({"f/a": _down, "f/b": _ok, "f/c": _ok}, clock=LockClock(),
                                               open_after_errors=1)
    executor.call("o", MESSAGES)  # no opening held at the loop's start, so no read there; f/a's error opens it
    assert held == [False] * 4  # f/a's and f/b's latency reads
    del held[:]
    executor.call("o", MESSAGES)
    assert _called(provider) == ["f/a", "f/b", "f/b"]
    assert held == [True, False, False]  # the route loop's read under the lock, then f/b's latency reads


def test_the_executor_docstring_names_the_health_table_among_what_a_call_sets():
    # should-fix 1 and nit 2
    doc = " ".join(Executor.__doc__.split())
    assert ("sets no attribute of the executor or its router, except a session's last attempt, kept under a lock "
            "(DESIGN 7 v1.697), and under a health rule each model's run of provider errors and its opening, kept "
            "under a lock of its own that a route loop holds while it reads ``clock`` (DESIGN 7 v1.837)") in doc


def test_design_7_states_v1_837_in_the_v1_836_bullet_and_a_sub_bullet_after_it():
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    [at] = [n for n, line in enumerate(lines)
            if line.startswith("- v1.836 a model whose provider calls keep failing is skipped for a time ")]
    bullet, sub = lines[at], lines[at + 1]
    assert lines[at + 2].startswith("## 8. ")  # the sub-bullet ends 7
    for words in ("so the entry is no longer skipped (v1.837), a completion closing it",
                  "and a cascade's or a procedure's records carry `health_moves` only after a skip of a plain entry, "
                  "a shadow's never (v1.837); "):
        assert bullet.count(words) == 1, words
    assert "so the entry is tried, " not in bullet and "and their records carry `health_moves`" not in bullet
    assert sub.startswith("  - v1.837 the health rule's edges (row T107, review iter-741 should-fix 1 to 3, nits 1 "
                          "to 7): an error at the count never shortens an opening its model holds: ")
    for words in ("the later of the held end and the new one is kept, as a close never shortens another (4.6 "
                  "v1.811), ",
                  "The health lock is held while the route loop reads the clock, so a clock that blocks holds up "
                  "every thread's count and read, ",
                  "a skip after a call's last record, before the call raises a downgrade move's `BudgetExceeded` or "
                  "the last refusal's `RateLimited`, is on no record, throttle record (v1.814) or exception, ",
                  "an entry after the one that answers is never reached, so never skipped. ",
                  "A shadow's record never carries `health_moves`, run by a `shadow_runner` or not, ",
                  "The `Executor` docstring's thread paragraph names the health table and its lock ",
                  "Without a rule every byte is as at v1.836. "):
        assert sub.count(words) == 1, words
    for line in (bullet, sub):
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000


def test_the_changelog_and_status_lines_hold_v1_837():
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-2].startswith("- v1.837 (2026-12-06): spec, code and tests (7, row T107, review iter-741 "
                                    "should-fix 1 to 3, nits 1 to 7). An error never shortens an opening ")
    assert changelog[-2].isascii() and len(changelog[-2].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.837 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.838, 2026-12-06 (v1.838, ")
    # from v1.838 (row T108, review iter-742 should-fix 1) its CHANGELOG line and Status clause keep DESIGN 7's
    # qualifier: a call that ends in `AllModelsFailed` carries a skip after its last record on the exception
    assert ("v1.837, spec, code and tests: an error never shortens a model's opening, the `Executor` docstring names "
            "the health table, and DESIGN 7 says a shadow's record never carries `health_moves` and a skip after a "
            "call's last record is on no record and on no exception but `AllModelsFailed` (row T107); ") in status
    assert ("a skip after a call's last record is on no record and on no exception but `AllModelsFailed`, and an "
            "opening found ended is no longer skipped. ") in changelog[-2]
    assert "is on none" not in status and "is on no record or exception" not in changelog[-2]


# --- v1.838 (row T108, review iter-742 should-fix 1 and 2, nits 1 to 3) ---------------------------------------------

def test_design_7_states_v1_838_in_the_v1_837_sub_bullet_which_still_ends_7():
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    [at] = [n for n, line in enumerate(lines) if line.startswith("  - v1.837 the health rule's edges (row T107, ")]
    sub = lines[at]
    assert lines[at + 1].startswith("## 8. ")
    for words in ("with a clock that runs forward the new end is the later when the reads reach the lock in the order "
                  "they were taken (v1.838), so v1.836's \"opens the model again from that error\" holds then, and an "
                  "error after an opening has ended opens it from that error whether or not a route loop has dropped "
                  "the ended end (v1.838). ",
                  "and a shadow's never, with or without a `shadow_runner` (v1.838); ",
                  "a skip after the last record before a `RateLimited` on no record or exception (qualified at "
                  "v1.838); ",
                  "and one after an opening ended opening it from that error with the ended end still held (v1.838); "
                  "the route loop's clock read under the health lock (v1.838); "):
        assert sub.count(words) == 1, words
    assert sub.endswith(" v1.838 (row T108, review iter-742 should-fix 1 and 2, nits 1 to 3) restates v1.837's "
                        "CHANGELOG line and Status clause, which dropped this sub-bullet's qualifier, so each says a "
                        "skip after a call's last record is on no record and on no exception but `AllModelsFailed`, "
                        "as a call that ends in `AllModelsFailed` carries it there; no package module changes.")
    assert "with a clock that runs forward the new end is the later, so " not in sub
    assert sub.isascii() and len(sub.encode("utf-8")) <= 6_000


def test_the_changelog_and_status_lines_hold_v1_838():
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-1].startswith("- v1.838 (2026-12-06): docs and tests (7, row T108, review iter-742 should-fix 1 "
                                    "and 2, nits 1 to 3). The v1.837 CHANGELOG line and Status clause say a skip ")
    assert changelog[-1].isascii() and len(changelog[-1].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.838 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.838, 2026-12-06 (v1.838, docs and tests: the v1.837 CHANGELOG line and "
                             "Status clause say a skip after a call's last record is on no record and on no exception "
                             "but `AllModelsFailed`, and tests pin a shadow's record under a `shadow_runner`, the "
                             "route loop's clock read under the health lock and an error after an opening ended "
                             "opening it again (row T108); v1.837, ")
