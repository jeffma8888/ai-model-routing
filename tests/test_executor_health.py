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

From v1.839 (row HEALTH1, part HEALTH1b) a cascade leg, a procedure handle's model call and a shadow meet an open model:
an open cheap leg hands up and an open strong leg ends its entry, a cascade whose two legs are open is skipped whole,
a handle call on an open model raises a `ProviderError` into `fn`, each skip a `health_moves` move, and a shadow on an
open model is shed, all with no provider call. The v1.839 red commit fails each of those tests on v1.838, which calls
the open model, and the document and docstring tests.

From v1.840 (row HEALTH1, part HEALTH1c) an opening found ended is held for one trial: the first read to find it ended
takes the model's trial and every other read skips the model as open, its move's `until` null, until a provider call on
the model answers or the route loop or shadow that took it ends and gives the trial back. The v1.840 red commit fails
the thread test, the nested call's skip, each give-back test and the document and docstring tests on v1.839, which
drops an ended opening at the first read and keeps no trial; the green commit adds the tests of another call's
provider call answering a trial and of a give-back keyed by its loop's token, and restates "the taking call" as the
loop that took it.

From v1.841 (row T109, review iter-745 should-fix 1 and 2, nits 1 to 5) it pins the trial's stated limits: a call made
inside another call's provider call skips a recovered model whose trial the outer call's read took, and an ended end
is read by each call naming its model until an answer; a shadow shed by the rate limiter or by its own budget gives
back the trial its read took. The v1.841 red commit fails, on v1.840, the tests of a read that raises after taking a
trial (each read then sat outside the `try` that gives back), `_skipped`'s annotation, the docstrings and the
document tests.
"""

import inspect
import json
import math
import re
import threading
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


def test_an_opening_found_ended_is_read_again_by_each_call_until_an_answer_or_error_follows():
    # named test_an_opening_found_ended_is_not_read_again_when_no_answer_or_error_follows until v1.840 (row HEALTH1c):
    # from v1.840 the read that finds the opening ended takes the model's trial, and a call that raises before its
    # trial answers gives the trial back with the ended end held, so the next call's read finds it ended again
    def bug(messages):
        raise KeyError("bug")

    script = {"f/a": _down, "f/b": _ok, "f/c": _ok}
    executor, provider, log, clock = _executor(script, open_after_errors=1, open_for_s=10)
    executor.call("o", MESSAGES)
    clock.now = 10.0
    script["f/a"] = bug  # a bug counts nothing and answers no trial
    for _ in range(2):
        reads = clock.reads
        with pytest.raises(KeyError):
            executor.call("o", MESSAGES)
        assert clock.reads - reads == 2  # the read that finds the opening ended and takes the trial, then the start
        assert executor._trials == {} and executor._health["f/a"] == [1, 10.0]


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


def test_the_spec_and_changelog_hold_v1_836_and_its_clause_left_the_status_line():
    design = DESIGN.read_text(encoding="utf-8")
    assert "- v1.836 a model whose provider calls keep failing is skipped for a time (row HEALTH1, part HEALTH1a; " in design
    assert "- v1.836 `health_moves` (array), right after any `throttle_moves` and before `prompt_tokens`" in design
    assert ("| `health_moves` | array | a `.call`'s, a `.call_delegated` hand-off's or a `.call_workflow` step's "
            "attempt records once a health rule has skipped one of its entries | v1.836 |") in design
    status = next(line for line in design.splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    # its clause ended the line from v1.840 (row HEALTH1c) and left it at v1.841 (row T109), so v1.837's ended
    # it; the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert "; v1.836, " not in status and status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    # from v1.837 (row T107) the v1.836 line is one further from the end, and v1.837's clause led the Status line;
    # from v1.838 (row T108) one further again, and v1.838's led; the newest version leads
    assert changelog[-369].startswith("- v1.836 (2026-12-06): spec, code and tests (7, 8.1, row HEALTH1, part HEALTH1a). ")
    assert len(changelog[-369].encode("utf-8")) <= 600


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
    # nit 4: the skip came after the call's last record, so no record holds it, and until v1.1120 (row HEALTH4) no
    # exception either; from v1.1120 the BudgetExceeded carries it in .health_moves
    assert raised.value.health_moves == ({"entry": "f/b", "model": "f/b", "until": 60.0},)
    assert [r.get("budget_event") for r in log.records] == ["refused"]
    assert all("health_moves" not in r for r in log.records)


def test_a_skip_after_the_last_record_is_on_the_rate_limited_and_its_throttle_record_and_after_the_answer_none():
    # named test_a_skip_after_the_last_record_is_on_no_record_or_exception_and_an_entry_after_the_answer_is_not_skipped
    # until v1.1103 (row HEALTH3), from which the closing RateLimited and its throttle record carry the skip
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
    assert raised.value.model == "f/a"
    # to v1.1102 the skip of f/b, after f/a's refusal, was on no record or exception; from v1.1103 (row HEALTH3)
    assert raised.value.health_moves == ({"entry": "f/b", "model": "f/b", "until": 60.0},)
    assert [r.get("throttle_event") for r in log.records] == ["refused"]  # v1.814's throttle record
    assert _health(log.records) == [[{"entry": "f/b", "model": "f/b", "until": 60.0}]]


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
    # nit 1: two threads' latency reads may reach the lock out of order; a clock set back stands in for the later one.
    # From v1.839 (row HEALTH1b) a shadow on an open model is shed, so the error made while an opening is held comes
    # from a procedure handle's second call in one run, whose route loop read the health table before the first call's
    # error opened the model; each call of f/m sets the clock to the next time, then raises
    times = []

    def down_at(messages):
        clock.now = times.pop(0)
        raise ProviderError("outage")

    def fn(value, call):
        for _ in range(2):
            try:
                call(SMALL)
            except ProviderError:
                pass
        return ProcedureResult("done")

    procedures = [_proc(fn, max_model_calls=2)]
    executor, provider, log, clock = _executor({"f/m": down_at, "f/b": _ok}, router=procedure_router(),
                                               open_after_errors=1, open_for_s=10)
    times[:] = [100.0, 50.0]
    _procedure_call(executor, procedures)  # the error read at 100 opens f/m until 110; the one read at 50 keeps 110
    assert _called(provider) == ["f/m", "f/m"]
    clock.now = 70.0
    del provider.calls[:]
    del log.records[:]
    _procedure_call(executor, procedures)
    assert provider.calls == []
    assert log.records[-1]["health_moves"] == [{"entry": PID, "model": "f/m", "until": 110.0}] * 2
    # v1.838 (row T108, review iter-742 nit 3): an error after the opening ended opens it from that error with the
    # ended end still held: no route loop reads the clock between the error read at 100 and the one at 120, so the
    # ended end 110 is still held when the second meets `max`, which keeps 130, holding no stale end
    executor, provider, log, clock = _executor({"f/m": down_at, "f/b": _ok}, router=procedure_router(),
                                               open_after_errors=1, open_for_s=10)
    times[:] = [100.0, 120.0]
    _procedure_call(executor, procedures)
    assert _called(provider) == ["f/m", "f/m"] and clock.now == 120.0
    assert executor._health["f/m"] == [2, 130.0]
    clock.now = 129.5
    del provider.calls[:]
    del log.records[:]
    _procedure_call(executor, procedures)
    assert provider.calls == []
    assert log.records[-1]["health_moves"] == [{"entry": PID, "model": "f/m", "until": 130.0}] * 2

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


def _joined(lines, at, count):
    """The text of a DESIGN line v1.862 (row DOC71) split at sentence boundaries: its first line whole and each line
    after it less its `  - `, joined by spaces, so the v1.836 bullet is ``_joined(lines, at, 6)`` and the v1.837
    sub-bullet, with v1.838's sentences, v1.839's and v1.840's, ``_joined(lines, at + 6, 3)``."""
    return " ".join([lines[at]] + [line.removeprefix("  - ") for line in lines[at + 1:at + count]])


def test_design_7_states_v1_837_in_the_v1_836_bullet_and_a_sub_bullet_after_it():
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    [at] = [n for n, line in enumerate(lines)
            if line.startswith("- v1.836 a model whose provider calls keep failing is skipped for a time ")]
    bullet, sub = _joined(lines, at, 6), _joined(lines, at + 6, 3)  # lines[at] and lines[at + 1] until v1.862
    # (row DOC71)
    # the sub-bullet ended 7 until v1.841 (row T109), whose own sub-bullet follows it, and v1.876's bullet (row
    # DEADLINE1a) follows that
    assert lines[at + 9].startswith("  - v1.841 ") and lines[at + 10].startswith("- v1.876 ")  # +7 from v1.862
    # from v1.839 (row HEALTH1b) the Stated limits clause says until when, and v1.839 ends the sub-bullet
    for words in ("so the entry is no longer skipped (v1.837), a completion closing it",
                  "and a cascade's or a procedure's records carried `health_moves` only after a skip of a plain entry "
                  "until v1.839, a shadow's never (v1.837); "):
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
    # review iter-769 should-fix 1: from v1.862 (row DOC71) the size check reads each line of the rule, as the
    # joined text is no line of DESIGN.md
    for line in lines[at:at + 9]:
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000


def test_the_changelog_holds_v1_837_and_its_clause_left_the_status_line():
    # named test_the_changelog_and_status_lines_hold_v1_837 until v1.842 (row CI40), whose clause pushed v1.837's out
    # of the Status line
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-368].startswith("- v1.837 (2026-12-06): spec, code and tests (7, row T107, review iter-741 "
                                    "should-fix 1 to 3, nits 1 to 7). An error never shortens an opening ")
    assert changelog[-368].isascii() and len(changelog[-368].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.837 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    # from v1.838 (row T108, review iter-742 should-fix 1) its CHANGELOG line and Status clause keep DESIGN 7's
    # qualifier: a call that ends in `AllModelsFailed` carries a skip after its last record on the exception
    assert ("v1.837, spec, code and tests: an error never shortens a model's opening, the `Executor` docstring names "
            "the health table, and DESIGN 7 says a shadow's record never carries `health_moves` and a skip after a "
            "call's last record is on no record and on no exception but `AllModelsFailed` (row T107); ") not in status
    assert "; v1.837, " not in status and "(row T107)" not in status  # out of the line from v1.842 (row CI40)
    assert ("a skip after a call's last record is on no record and on no exception but `AllModelsFailed`, and an "
            "opening found ended is no longer skipped. ") in changelog[-368]
    assert "is on none" not in status and "is on no record or exception" not in changelog[-368]


# --- v1.838 (row T108, review iter-742 should-fix 1 and 2, nits 1 to 3) ---------------------------------------------

def test_design_7_states_v1_838_in_the_v1_837_sub_bullet_which_still_ends_7():
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    [at] = [n for n, line in enumerate(lines) if line.startswith("  - v1.837 the health rule's edges (row T107, ")]
    sub = _joined(lines, at, 3)  # lines[at] until v1.862 (row DOC71)
    # it ended 7 until v1.841 (row T109), whose own sub-bullet follows it, after v1.839's and v1.840's from v1.862
    assert lines[at + 3].startswith("  - v1.841 ") and lines[at + 4].startswith("- v1.876 ")  # from v1.876 (row DEADLINE1a)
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
    # from v1.839 (row HEALTH1b) v1.839's sentences follow it, so 7 keeps its line count
    assert sub.count(" v1.838 (row T108, review iter-742 should-fix 1 and 2, nits 1 to 3) restates v1.837's "
                     "CHANGELOG line and Status clause, which dropped this sub-bullet's qualifier, so each says a "
                     "skip after a call's last record is on no record and on no exception but `AllModelsFailed`, "
                     "as a call that ends in `AllModelsFailed` carries it there; no package module changes. "
                     "v1.839 ") == 1
    assert "with a clock that runs forward the new end is the later, so " not in sub
    # review iter-769 should-fix 1: from v1.862 (row DOC71) the size check reads each line of the rule, as the
    # joined text is no line of DESIGN.md
    for line in lines[at:at + 3]:
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000


def test_the_changelog_holds_v1_838_and_its_clause_left_the_status_line():
    # named test_the_changelog_and_status_lines_hold_v1_838 until v1.843 (row T110), whose clause pushed v1.838's out
    # of the Status line
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-367].startswith("- v1.838 (2026-12-06): docs and tests (7, row T108, review iter-742 should-fix 1 "
                                    "and 2, nits 1 to 3). The v1.837 CHANGELOG line and Status clause say a skip ")
    assert changelog[-367].isascii() and len(changelog[-367].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.838 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    # from v1.839 (row HEALTH1b) v1.839's clause led the Status line and v1.838's came second
    assert ("(row HEALTH1b); v1.838, docs and tests: the v1.837 CHANGELOG line and "
            "Status clause say a skip after a call's last record is on no record and on no exception "
            "but `AllModelsFailed`, and tests pin a shadow's record under a `shadow_runner`, the "
            "route loop's clock read under the health lock and an error after an opening ended "
            "opening it again (row T108); ") not in status
    assert "; v1.838, " not in status and "(row T108)" not in status  # out of the line from v1.843 (row T110)


# --- v1.839 (row HEALTH1, part HEALTH1b): a cascade leg, a procedure handle's model call and a shadow ------------

LEGS = (A, B, C)  # the plain router's models, for the shadow tests


def _sig(fire, seen=None):
    def signal(text):
        if seen is not None:
            seen.append(text)
        return fire

    return {"sig": signal}


def _cascade_call(executor, fire, seen=None, **kwargs):
    # under cost_effective the route is (the cascade, f/p, f/s), or (the cascade, f/s) with f/p excluded
    return executor.call("t", MESSAGES, "cost_effective", signals=_sig(fire, seen), prompt_tokens=1000, **kwargs)


def _open_f_s(executor):
    # under cost_blind with f/p excluded the route is (f/s, the cascade): f/s's error opens it and f/c answers
    return executor.call("t", MESSAGES, "cost_blind", signals=_sig(False), prompt_tokens=1000, exclude_models=["f/p"])


def test_an_open_cheap_leg_hands_up_with_no_provider_call_record_or_signal_read():
    executor, provider, log, clock = _executor({"f/c": _down, "f/s": _ok, "f/p": _ok}, router=cascade_router(),
                                               open_after_errors=1)
    assert _cascade_call(executor, False).model == "f/s"  # f/c's error as the cheap leg opens it
    assert _called(provider) == ["f/c", "f/s"]
    del provider.calls[:]
    del log.records[:]
    seen, reads = [], clock.reads
    assert _cascade_call(executor, True, seen).model == "f/s"
    assert (_called(provider), seen) == (["f/s"], [])
    assert clock.reads - reads == 3  # the one health read, then f/s's two latency reads
    [record] = log.records
    assert (record["model"], record["cascade"], record["escalated"], record["final"]) == ("f/s", CID, True, True)
    assert record["health_moves"] == [{"entry": CID, "model": "f/c", "until": 60.0}]


def test_an_open_strong_leg_ends_its_entry_when_the_call_hands_up():
    executor, provider, log, clock = _executor({"f/c": _ok, "f/s": _down, "f/p": _ok}, router=cascade_router(),
                                               open_after_errors=1)
    assert _open_f_s(executor).model == "f/c"
    del provider.calls[:]
    del log.records[:]
    assert _cascade_call(executor, True).model == "f/p"  # f/c hands up onto f/s, open, so the entry ends
    assert _called(provider) == ["f/c", "f/p"]
    cheap, plain = log.records
    assert (cheap["model"], cheap["escalated"], cheap["final"], "health_moves" in cheap) == ("f/c", True, False, False)
    assert (plain["model"], plain["final"]) == ("f/p", True)
    assert plain["health_moves"] == [{"entry": CID, "model": "f/s", "until": 60.0}]
    del provider.calls[:]
    assert _cascade_call(executor, False).model == "f/c"  # no hand-up: the open strong leg is never met
    assert _called(provider) == ["f/c"] and "health_moves" not in log.records[-1]


def test_a_cheap_legs_record_is_final_when_an_open_strong_leg_follows_it_on_the_last_entry():
    executor, provider, log, clock = _executor({"f/c": _ok, "f/s": _down, "f/p": _ok}, router=cascade_router(),
                                               open_after_errors=1)
    _open_f_s(executor)
    del provider.calls[:]
    del log.records[:]
    with pytest.raises(AllModelsFailed) as raised:  # (the cascade, f/s): f/s, open, is skipped, so the cascade is last
        _cascade_call(executor, True, exclude_models=["f/p"])
    assert _called(provider) == ["f/c"]
    [cheap] = log.records
    assert (cheap["model"], cheap["escalated"], cheap["final"], "health_moves" in cheap) == ("f/c", True, True, False)
    assert list(raised.value.health_moves) == [{"entry": CID, "model": "f/s", "until": 60.0},
                                               {"entry": "f/s", "model": "f/s", "until": 60.0}]
    assert str(raised.value) == "all 1 routed models failed for task 't'; 2 skipped while open"


def test_a_cascade_whose_two_legs_are_open_is_skipped_whole_as_a_plain_entry_is():
    executor, provider, log, clock = _executor({"f/c": _down, "f/s": _down, "f/p": _ok}, router=cascade_router(),
                                               open_after_errors=1)
    with pytest.raises(AllModelsFailed):
        _open_f_s(executor)  # f/s's error opens it, and f/c's as the cheap leg; f/s, read before, is called again
    assert _called(provider) == ["f/s", "f/c", "f/s"]
    del provider.calls[:]
    del log.records[:]
    legs = [{"entry": CID, "model": "f/c", "until": 60.0}, {"entry": CID, "model": "f/s", "until": 60.0}]
    assert _cascade_call(executor, False).model == "f/p"
    assert _called(provider) == ["f/p"]
    [record] = log.records
    assert (record["model"], record["final"], record["health_moves"]) == ("f/p", True, legs)
    del provider.calls[:]
    with pytest.raises(AllModelsFailed) as raised:
        _cascade_call(executor, False, exclude_models=["f/p"])
    assert provider.calls == [] and len(log.records) == 1
    assert list(raised.value.health_moves) == legs + [{"entry": "f/s", "model": "f/s", "until": 60.0}]
    assert str(raised.value) == "all 0 routed models failed for task 't'; 3 skipped while open"



# from v1.1103 (row HEALTH3): f/s's skip, then the cascade's two open legs, cheap then strong (v1.839)
HEALTH3_CASCADE_MOVES = [("f/s", "f/s"), (CID, "f/c"), (CID, "f/s")]


def test_a_cascade_skipped_whole_leaves_the_last_refusal_so_the_call_raises_the_entry_before():
    # a dearer plain model f/d ahead of the cascade: under cost_blind the route is (f/d, f/s, the cascade)
    from test_cascade_rate_limits import C, MODELS
    stats, tasks = Stats(), {"t": Task("t", 0.8, cascades=(C,))}
    for model, successes in (("f/c", 60), ("f/s", 98), ("f/p", 90), ("f/d", 99)):
        stats.add("t", model, successes, 100)
    stats.add("t", CID, 95, 100, escalated=20)
    router = Router(Registry(MODELS + [Model("f/d", "fd", 20.0, 60.0, 100_000)]), tasks, stats)
    limiter = RateLimiter({"f/d": {"rpm_limit": 1}}, clock=lambda: 0.0)
    limiter.reserve("f/d", 0)  # f/d's one request in the window is used, so each call's f/d entry is refused
    executor, provider, log, clock = _executor({"f/c": _down, "f/s": _down, "f/d": _ok}, router=router,
                                               open_after_errors=1, rate_limiter=limiter)
    call = dict(signals=_sig(False), prompt_tokens=1000)
    with pytest.raises(AllModelsFailed):
        executor.call("t", MESSAGES, "cost_blind", **call)  # f/s's error opens it, and f/c's as the cheap leg
    assert _called(provider) == ["f/s", "f/c", "f/s"]
    del provider.calls[:]
    with pytest.raises(RateLimited) as raised:  # f/s and the cascade skipped, so f/d's refusal is the last
        executor.call("t", MESSAGES, "cost_blind", **call)
    assert raised.value.model == "f/d" and provider.calls == []
    # no health_moves on it to v1.1102; from v1.1103 (row HEALTH3) each skip of the call, in route order
    assert [(m["entry"], m["model"]) for m in raised.value.health_moves] == HEALTH3_CASCADE_MOVES

def _procedure_call(executor, procedures):
    # under cost_effective with f/b excluded the route is (the procedure)
    return executor.call("t", MESSAGES, "cost_effective", procedures=procedures, exclude_models=["f/b"])


def test_a_handle_call_on_an_open_model_raises_a_provider_error_into_fn_with_no_provider_call():
    caught = []

    def fn(value, call):
        try:
            return ProcedureResult(call(SMALL))
        except ProviderError as exc:
            caught.append(exc)
            return ProcedureResult("shaped without the model")

    procedures = [_proc(fn, max_model_calls=1)]
    executor, provider, log, clock = _executor({"f/m": _down, "f/b": _ok}, router=procedure_router(),
                                               open_after_errors=1)
    assert _procedure_call(executor, procedures).model == PID  # the handle call's error opens f/m
    assert _called(provider) == ["f/m"] and str(caught[0]) == "outage"
    del provider.calls[:]
    del log.records[:]
    result = _procedure_call(executor, procedures)
    assert (result.model, result.text, provider.calls) == (PID, "shaped without the model", [])
    exc = caught[1]
    assert type(exc) is ProviderError and (exc.status, exc.retry_after) == (None, None)
    assert str(exc) == "model 'f/m' is open until 60.0: no provider call"
    [record] = log.records
    assert (record["model"], record["model_calls"], record["final"]) == (PID, 0, True)
    assert record["health_moves"] == [{"entry": PID, "model": "f/m", "until": 60.0}]


def test_each_handle_call_on_an_open_model_is_a_move_and_one_fn_lets_through_fails_the_entry():
    def fn(value, call):
        try:
            call(SMALL)
        except ProviderError:
            pass
        return ProcedureResult(call(SMALL))

    procedures = [_proc(fn, max_model_calls=2)]
    executor, provider, log, clock = _executor({"f/m": _down, "f/b": _ok}, router=procedure_router(),
                                               open_after_errors=1)
    with pytest.raises(AllModelsFailed):
        _procedure_call(executor, procedures)  # the first handle call's error opens f/m; the second still calls it
    assert _called(provider) == ["f/m", "f/m"]
    del provider.calls[:]
    del log.records[:]
    with pytest.raises(AllModelsFailed) as raised:
        _procedure_call(executor, procedures)
    move = {"entry": PID, "model": "f/m", "until": 60.0}
    assert provider.calls == []
    [record] = log.records
    assert (record["model"], record["outcome"], record["model_calls"]) == (PID, "error", 0)
    assert record["health_moves"] == [move, move]
    assert list(raised.value.health_moves) == [move, move]
    assert str(raised.value) == "all 1 routed models failed for task 't'; 2 skipped while open"
    errors = [attempt.error for attempt in raised.value.attempts]
    assert errors == ["ProviderError: model 'f/m' is open until 60.0: no provider call"]


@pytest.mark.parametrize("by_runner", [False, True], ids=["inline", "shadow_runner"])
def test_a_shadow_on_an_open_model_is_shed_with_no_reservation_call_or_record(by_runner):
    jobs = []
    limiter = RateLimiter({"f/c": {"rpm_limit": 2}}, clock=lambda: 0.0)
    executor, provider, log, clock = _executor({"f/a": _ok, "f/b": _ok, "f/c": _down}, open_after_errors=1,
                                               shadow_runner=jobs.append if by_runner else None, rate_limiter=limiter)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/b"])  # f/c's error opens it; one of its two requests
    del provider.calls[:]
    del log.records[:]
    assert executor.call("s", MESSAGES).model == "f/a"
    assert len(jobs) == (1 if by_runner else 0)
    for job in jobs:
        job()
    assert _called(provider) == ["f/a"]
    [routed] = log.records
    assert routed["shadow"] is False and "health_moves" not in routed
    limiter.reserve("f/c", 0)  # the shed shadow reserved nothing, so the window's second request is still free
    with pytest.raises(RateLimited):
        limiter.reserve("f/c", 0)


@pytest.mark.parametrize("by_runner", [False, True], ids=["inline", "shadow_runner"])
def test_a_shadow_reads_its_models_opening_when_it_runs_and_one_found_ended_is_tried(by_runner):
    jobs = []
    script = {"f/a": _ok, "f/b": _ok, "f/c": _down}
    executor, provider, log, clock = _executor(script, open_after_errors=1, open_for_s=10,
                                               shadow_runner=jobs.append if by_runner else None)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/b"])  # opens f/c until 10.0
    script["f/c"] = _ok
    del provider.calls[:]
    clock.now = 5.0
    reads = clock.reads
    assert executor.call("s", MESSAGES).model == "f/a"
    # the route loop's health read, f/a's two latency reads; then the shadow's own health read, at 5.0, sheds it
    assert clock.reads - reads == (3 if by_runner else 4)
    for job in jobs:
        job()
    assert clock.reads - reads == 4 and _called(provider) == ["f/a"]
    jobs.clear()
    clock.now = 9.0
    reads = clock.reads
    executor.call("s", MESSAGES)  # at 9.0 the route loop's read finds f/c open, and skips it
    clock.now = 10.0
    for job in jobs:
        job()  # at 10.0 the shadow's own read finds f/c's opening ended, drops it, and calls f/c
    if by_runner:  # the route loop's read, f/a's two; the job's read, f/c's two, and its completion closes f/c
        assert clock.reads - reads == 1 + 2 + 1 + 2 and _called(provider) == ["f/a", "f/a", "f/c"]
        assert log.records[-1]["shadow"] is True and "f/c" not in executor._health
    else:  # inline the shadow reads at 9.0 too, so it is shed
        assert clock.reads - reads == 1 + 2 + 1 and _called(provider) == ["f/a", "f/a"]
        assert executor._health["f/c"] == [1, 10.0]
    plain, *_, plain_clock = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok})
    ruled, *_, ruled_clock = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok}, open_after_errors=1)
    for each in (plain, ruled):
        each.call("s", MESSAGES)
    assert ruled_clock.reads == plain_clock.reads  # no opening held: no health read, the shadow's included

def test_without_a_rule_a_cascade_leg_a_handle_call_and_a_shadow_call_a_model_that_erred():
    def run(**kwargs):
        cascade, cp, cl, _ = _executor({"f/c": _down, "f/s": _ok, "f/p": _ok}, router=cascade_router(), **kwargs)
        procedure, pp, pl, _ = _executor({"f/m": _down, "f/b": _ok}, router=procedure_router(), **kwargs)
        shadowed, sp, sl, _ = _executor({"f/a": _ok, "f/b": _ok, "f/c": _down}, **kwargs)
        procedures = [_proc(lambda value, call: ProcedureResult(call(SMALL)), max_model_calls=1)]
        for _ in range(2):
            _cascade_call(cascade, False)
            with pytest.raises(AllModelsFailed):
                _procedure_call(procedure, procedures)
            shadowed.call("s", MESSAGES)
        return _called(cp), _called(pp), _called(sp), json.dumps([cl.records, pl.records, sl.records])

    plain = run()
    assert plain[:3] == (["f/c", "f/s"] * 2, ["f/m"] * 2, ["f/a", "f/c"] * 2)
    assert run(open_after_errors=None, open_for_s=5) == plain


def test_design_7_states_v1_839_after_v1_837s_sentences_and_8_1_names_its_moves():
    # named ..._v1_839_at_the_end_of_the_v1_837_sub_bullet_... until v1.862 (row DOC71), which gave v1.839's
    # sentences a sub-bullet of their own after it
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    [at] = [n for n, line in enumerate(lines)
            if line.startswith("- v1.836 a model whose provider calls keep failing is skipped for a time ")]
    bullet, sub = _joined(lines, at, 6), _joined(lines, at + 6, 3)  # lines[at] and lines[at + 1] until v1.862
    # (row DOC71)
    # v1.839 ended the v1.837 sub-bullet, which ended 7 until v1.841 (row T109), whose own sub-bullet follows it,
    # then v1.876's bullet (row DEADLINE1a)
    assert lines[at + 9].startswith("  - v1.841 ") and lines[at + 10].startswith("- v1.876 ")  # +7 from v1.862
    for words in ("and some entry of the route that is a model, not a cascade or procedure ID, has an opening (from "
                  "v1.839 a cascade's leg or a procedure's model too), ",
                  "Stated limits: a cascade leg, a procedure handle's model call and a shadow on an open model called "
                  "it until v1.839 (row HEALTH1b), "):
        assert bullet.count(words) == 1, words
    assert "on an open model still call it (row HEALTH1b)" not in bullet
    start = sub.index(" v1.839 a cascade leg, a procedure handle's model call and a shadow meet an open model (row "
                      "HEALTH1, part HEALTH1b): ")
    assert start > sub.index("; no package module changes.")
    v1839 = sub[start:]
    for words in ("the route loop's one clock read (v1.836) covers each model of the route, a plain entry's, a "
                  "cascade's two legs and a procedure's model, and is still taken only when one of them holds an "
                  "opening. ",
                  "A cascade whose cheap leg is open hands up at once, with no reservation, hold, provider call, "
                  "attempt or record for that leg and no signal read, ",
                  "one whose strong leg is open ends the entry when the call hands up, ",
                  "one whose two legs are open is skipped as a plain entry is, leaving a downgrade move and the last "
                  "refusal as they were, ",
                  "a cheap leg's record being `final` when an open strong leg follows it on that entry. ",
                  "A procedure handle's call on an open model raises a `ProviderError` into `fn`, its `status` and "
                  "`retry_after` None and its message `model '<id>' is open until <end>: no provider call`, ",
                  "while the handle's bound counts the call (4.5), as a refusal's (v1.795). ",
                  "`entry` the cascade's or procedure's route ID and `model` the leg's or the procedure's model, ",
                  "and on an open model is shed as a refusal sheds it (v1.792), before its reservation: ",
                  "None of these skips counts toward a run, which a provider call alone does. ",
                  "Without a rule every byte is as at v1.838. ",
                  "v1.837's never-shortens test moved onto a procedure handle's second call, as a shadow on an open "
                  "model is now shed, "):
        assert v1839.count(words) == 1, words
    # from v1.840 (row HEALTH1c) v1.840's sentences follow v1.839's, so 7 keeps its line count
    assert v1839.count(" and without a rule each called as before. v1.840 one trial at a time (row HEALTH1, part "
                       "HEALTH1c): ") == 1
    [eight] = [line for line in lines if line.startswith("- v1.836 `health_moves` (array), right after any ")]
    assert eight.count("; with no skip the key is absent, so a record keeps its v1.835 bytes. From 7 v1.839 a move "
                       "may be a cascade leg's or a procedure handle call's, `entry` the cascade's or procedure's "
                       "route ID and `model` the leg's or the procedure's model. ") == 1
    # review iter-769 should-fix 1: from v1.862 (row DOC71) the size check reads each line of the rule, as the
    # joined text is no line of DESIGN.md
    for line in lines[at:at + 9]:
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000


def test_the_changelog_and_docstrings_hold_v1_839_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_status_and_docstrings_hold_v1_839 until row T131a (at v1.1134, review iter-1124
    # should-fix 2)
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-366].startswith("- v1.839 (2026-12-06): spec, code and tests (7, 8.1, row HEALTH1, part HEALTH1b). "
                                    "Under a health rule an open cheap leg of a cascade hands up, an open strong leg "
                                    "ends its entry, ")
    assert changelog[-366].endswith(" Without the rule no byte changes.")
    assert changelog[-366].isascii() and len(changelog[-366].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.839 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    # from v1.840 (row HEALTH1c) v1.840's clause led the Status line and v1.839's came second; it ended the line
    # from v1.843 (row T110) and left it at v1.844 (row E28e); the newest version leads
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.839, " not in status and "an open strong leg ends its entry" not in status
    assert "DESIGN 7 v1.839" in Executor.__doc__ and "DESIGN 7 v1.839" in Executor.call.__doc__


# --- v1.840 (row HEALTH1, part HEALTH1c): one trial at a time once an opening ends ------------------------------

def _open_f_a():
    # f/a's error opens it until 10.0 on the fake clock, and f/b answers
    script = {"f/a": _down, "f/b": _ok, "f/c": _ok}
    executor, provider, log, clock = _executor(script, open_after_errors=1, open_for_s=10)
    assert executor.call("o", MESSAGES).model == "f/b"
    del provider.calls[:]
    del log.records[:]
    return executor, provider, log, clock, script


def test_threads_that_find_an_opening_ended_make_one_trial_and_the_others_skip_the_model():
    executor, provider, log, clock, script = _open_f_a()
    clock.now = 10.0  # the opening has ended
    n, release, answered, others = 8, threading.Event(), threading.Condition(), []

    def trial(messages):  # the one trial of f/a waits until every other caller has answered
        release.wait(5)
        return Completion("trial", 1000, 200)

    def other(messages):
        with answered:
            others.append(1)
            answered.notify_all()
        return Completion("ok", 1000, 200)

    script["f/a"], script["f/b"] = trial, other
    results, errors = [], []

    def caller():
        try:
            results.append(executor.call("o", MESSAGES))
        except Exception as exc:  # reported by the assertions below
            errors.append(exc)

    threads = [threading.Thread(target=caller) for _ in range(n)]
    for thread in threads:
        thread.start()
    with answered:
        assert answered.wait_for(lambda: len(others) == n - 1, timeout=5)  # v1.841 (review iter-745 nit 3)
    release.set()
    for thread in threads:
        thread.join(10)
    assert errors == [] and not any(thread.is_alive() for thread in threads)
    assert sorted(_called(provider)) == ["f/a"] + ["f/b"] * (n - 1)
    assert sorted(result.text for result in results) == ["ok"] * (n - 1) + ["trial"]
    skipped = [record for record in log.records if record["model"] == "f/b"]
    assert len(skipped) == n - 1
    assert all(record["health_moves"] == [{"entry": "f/a", "model": "f/a", "until": None}] for record in skipped)
    [tried] = [record for record in log.records if record["model"] == "f/a"]
    assert tried["outcome"] == "ok" and "health_moves" not in tried
    assert "f/a" not in executor._health and executor._trials == {}  # the trial's completion closed f/a
    del provider.calls[:]
    script["f/a"] = _ok
    reads = clock.reads
    assert executor.call("o", MESSAGES).model == "f/a"
    assert clock.reads - reads == 2  # no opening held: f/a's two latency reads alone


def test_a_call_made_while_another_holds_the_trial_skips_the_model_and_the_trials_error_opens_it_again():
    executor, provider, log, clock, script = _open_f_a()
    clock.now = 10.0
    inner, depth = [], []

    def trial(messages):  # the outer call's trial of f/a: a call made in it meets the trial held
        if depth:  # only where a nested call reaches f/a too
            raise ProviderError("nested")
        depth.append(1)
        inner.append(executor.call("o", MESSAGES))
        raise ProviderError("still down")

    script["f/a"] = trial
    assert executor.call("o", MESSAGES).model == "f/b"
    assert [result.model for result in inner] == ["f/b"]
    assert _called(provider) == ["f/a", "f/b", "f/b"]
    nested, tried, fallback = log.records  # the nested call's record is written inside the trial
    assert (nested["model"], nested["health_moves"]) == ("f/b", [{"entry": "f/a", "model": "f/a", "until": None}])
    assert (tried["model"], tried["outcome"], "health_moves" in tried) == ("f/a", "error", False)
    assert (fallback["model"], "health_moves" in fallback) == ("f/b", False)
    assert executor._health["f/a"] == [2, 20.0] and executor._trials == {}  # the trial's error opened it from 10.0
    del provider.calls[:]
    del log.records[:]
    clock.now = 19.0
    assert executor.call("o", MESSAGES).model == "f/b"
    assert _called(provider) == ["f/b"]
    assert log.records[0]["health_moves"] == [{"entry": "f/a", "model": "f/a", "until": 20.0}]


def test_a_call_that_answers_before_it_reaches_its_trial_gives_the_trial_back():
    script = {"f/a": _ok, "f/b": _down, "f/c": _ok}
    executor, provider, log, clock = _executor(script, open_after_errors=1, open_for_s=10)
    assert executor.call("o", MESSAGES, exclude_models=["f/a"]).model == "f/c"  # f/b's error opens it until 10.0
    clock.now = 10.0
    del provider.calls[:]
    reads = clock.reads
    assert executor.call("o", MESSAGES).model == "f/a"  # its read takes f/b's trial; f/a answers first
    assert clock.reads - reads == 3  # the read, then f/a's two latency reads
    assert executor._trials == {} and executor._health["f/b"] == [1, 10.0]
    script["f/a"], script["f/b"] = _down, _ok
    assert executor.call("o", MESSAGES).model == "f/b"  # the next read takes the trial given back
    assert _called(provider) == ["f/a", "f/a", "f/b"]
    assert "f/b" not in executor._health and executor._trials == {}


def test_a_handle_call_on_a_model_whose_trial_another_call_holds_raises_into_fn_with_a_null_until():
    caught = []

    def fn(value, call):
        try:
            return ProcedureResult(call(SMALL))
        except ProviderError as exc:
            caught.append(exc)
            return ProcedureResult("shaped without the model")

    procedures = [_proc(fn, max_model_calls=1)]
    executor, provider, log, clock = _executor({"f/m": _down, "f/b": _ok}, router=procedure_router(),
                                               open_after_errors=1, open_for_s=10)
    _procedure_call(executor, procedures)  # the handle call's error opens f/m until 10.0
    clock.now = 10.0
    holder = object()
    executor._trials["f/m"] = holder  # another call holds f/m's trial
    del provider.calls[:]
    del log.records[:]
    result = _procedure_call(executor, procedures)
    assert (result.model, result.text, provider.calls) == (PID, "shaped without the model", [])
    assert type(caught[1]) is ProviderError and (caught[1].status, caught[1].retry_after) == (None, None)
    assert str(caught[1]) == "model 'f/m' has a trial in another call: no provider call"
    [record] = log.records
    assert record["health_moves"] == [{"entry": PID, "model": "f/m", "until": None}]
    assert executor._trials == {"f/m": holder}  # a call gives back only a trial it took


def test_a_cascade_leg_whose_trial_another_call_holds_hands_up_with_a_null_until():
    executor, provider, log, clock = _executor({"f/c": _down, "f/s": _ok, "f/p": _ok}, router=cascade_router(),
                                               open_after_errors=1, open_for_s=10)
    assert _cascade_call(executor, False).model == "f/s"  # f/c's error as the cheap leg opens it until 10.0
    clock.now = 10.0
    executor._trials["f/c"] = object()
    del provider.calls[:]
    del log.records[:]
    assert _cascade_call(executor, True).model == "f/s"
    assert _called(provider) == ["f/s"]
    [record] = log.records
    assert record["health_moves"] == [{"entry": CID, "model": "f/c", "until": None}]


def test_a_shadow_meets_a_trial_another_call_holds_as_open_and_gives_back_one_it_takes():
    def bug(messages):
        raise KeyError("bug")

    script = {"f/a": _ok, "f/b": _ok, "f/c": _down}
    executor, provider, log, clock = _executor(script, open_after_errors=1, open_for_s=10)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/b"])  # f/c's error opens it until 10.0
    clock.now = 10.0
    holder = object()
    executor._trials["f/c"] = holder  # another call holds f/c's trial
    del provider.calls[:]
    del log.records[:]
    assert executor.call("s", MESSAGES).model == "f/a"
    assert _called(provider) == ["f/a"] and len(log.records) == 1  # the shadow is shed: no call, no record
    assert executor._trials == {"f/c": holder}
    del executor._trials["f/c"]
    script["f/c"] = bug  # a bug answers no trial, so the shadow gives back the trial it took
    with pytest.raises(KeyError):
        executor.call("s", MESSAGES)
    assert _called(provider) == ["f/a", "f/a", "f/c"]
    assert executor._trials == {} and executor._health["f/c"] == [1, 10.0]


@pytest.mark.parametrize("answer", ["completion", "error"])
def test_another_calls_provider_call_answers_a_trial_whichever_call_made_it(answer):
    # a procedure's route loop read f/m with no opening held, so its second handle call reaches the provider while
    # another read holds f/m's trial: a completion closes f/m and an error opens it again, either one answering it
    def second(messages):
        if answer == "error":
            raise ProviderError("outage")
        return Completion("ok", 1000, 200)

    def fn(value, call):
        call(SMALL)
        executor._health["f/m"] = [1, 5.0]  # f/m opened and its opening ended at 5.0
        clock.now = 10.0
        executor._trials["f/m"] = object()  # another read holds its trial
        script["f/m"] = second
        try:
            call(SMALL)
        except ProviderError:
            pass
        return ProcedureResult("done")

    script = {"f/m": _ok, "f/b": _ok}
    procedures = [_proc(fn, max_model_calls=2)]
    executor, provider, log, clock = _executor(script, router=procedure_router(), open_after_errors=1, open_for_s=10)
    assert _procedure_call(executor, procedures).model == PID
    assert _called(provider) == ["f/m", "f/m"] and executor._trials == {}
    if answer == "error":
        assert executor._health["f/m"] == [2, 20.0]  # opened again from the error read at 10.0
    else:
        assert "f/m" not in executor._health


def test_a_loop_gives_back_only_the_trial_it_still_holds():
    # the loop takes f/a's trial at 10.0 and f/a's error answers it (opening it until 20.0); while f/b answers, another
    # read holds a new trial of f/a, which the loop's give-back, keyed by its own token, leaves in place
    executor, provider, log, clock, script = _open_f_a()
    clock.now = 10.0
    holder = object()

    def fallback(messages):
        assert executor._trials == {}  # f/a's error answered the loop's trial
        executor._trials["f/a"] = holder
        return Completion("ok", 1000, 200)

    script["f/b"] = fallback
    assert executor.call("o", MESSAGES).model == "f/b"
    assert _called(provider) == ["f/a", "f/b"]
    assert executor._trials == {"f/a": holder} and executor._health["f/a"] == [2, 20.0]


def test_design_7_states_v1_840_after_v1_839s_sentences_and_8_1_names_the_null_until():
    # named ..._v1_840_at_the_end_of_the_v1_837_sub_bullet_... until v1.862 (row DOC71), which gave v1.840's
    # sentences a sub-bullet of their own after v1.839's
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    [at] = [n for n, line in enumerate(lines)
            if line.startswith("- v1.836 a model whose provider calls keep failing is skipped for a time ")]
    bullet, sub = _joined(lines, at, 6), _joined(lines, at + 6, 3)  # lines[at] and lines[at + 1] until v1.862
    # (row DOC71)
    # v1.840 ends the v1.837 sub-bullet, which ended 7 until v1.841 (row T109), whose own sub-bullet follows it,
    # then v1.876's bullet (row DEADLINE1a)
    assert lines[at + 9].startswith("  - v1.841 ") and lines[at + 10].startswith("- v1.876 ")  # +7 from v1.862
    for words in ("an opening found ended at the read is dropped (held for one trial from v1.840), the model's run "
                  "kept, so the entry is no longer skipped (v1.837), ",
                  "under threads every call that starts after an opening ends and before its trial answers may try "
                  "the model until v1.840 (row HEALTH1c); "):
        assert bullet.count(words) == 1, words
    v1840 = sub[sub.index(" v1.840 one trial at a time (row HEALTH1, part HEALTH1c): "):]
    for words in ("a route loop's or a shadow's read that finds a model's opening ended takes the model's trial "
                  "unless another read holds it, and while one holds it every other read skips the model as open, ",
                  "the move's `until` null and a handle call's message `model '<id>' has a trial in another call: no "
                  "provider call`. ",
                  "The ended end is held until a provider call on the model answers, whichever call made it: a "
                  "completion closes the model and a `ProviderError` opens it again. ",
                  "A route loop or shadow that ends with its trial unanswered, having answered first, raised or been "
                  "shed (v1.841), gives the trial back, so the next read takes it, and one that reaches the model "
                  "late holds other "
                  "reads off it until then. ",
                  "Without a rule every byte is as at v1.839. "):
        assert v1840.count(words) == 1, words
    assert v1840.endswith(" Tests: threads making one trial, a nested call's skip, a trial given back or answered "
                          "by another call, the null `until`.")
    [eight] = [line for line in lines if line.startswith("- v1.836 `health_moves` (array), right after any ")]
    assert eight.endswith(" From 7 v1.840 `until` is null when the model's opening has ended and another call holds "
                          "its trial.")
    # review iter-769 should-fix 1: from v1.862 (row DOC71) the size check reads each line of the rule, as the
    # joined text is no line of DESIGN.md
    for line in lines[at:at + 9]:
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000


def test_the_changelog_and_docstrings_hold_v1_840_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_status_and_docstrings_hold_v1_840 until row T131a (at v1.1134, review iter-1124
    # should-fix 2)
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-365].startswith("- v1.840 (2026-12-06): spec, code and tests (7, 8.1, row HEALTH1, part HEALTH1c). "
                                    "Under a health rule the first route loop or shadow to find a model's opening "
                                    "ended takes its one trial, ")
    assert changelog[-365].endswith(" or the loop that took it ends with the trial unanswered and gives it back. "
                                  "Without the rule no byte changes.")
    assert changelog[-365].isascii() and len(changelog[-365].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.840 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads
    # v1.840's clause came second from v1.841 (row T109), ended the line from v1.844 (row E28e) and left it at
    # v1.845 (row T111); the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert "; v1.840, " not in status and "the first read to find a model's opening ended" not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and status.count("; v1.") == 4
    assert "; v1.835, " not in status
    doc = " ".join(Executor.__doc__.split())
    assert ("From v1.840 the first read to find a model's opening ended takes its one trial, and other reads skip it "
            "until a provider call on it answers or the loop that took it ends (DESIGN 7 v1.840).") in doc
    assert ("its opening, kept under a lock of its own that a route loop holds while it reads ``clock`` (DESIGN 7 "
            "v1.837), and the trial a call holds of a model whose opening ended, under the same lock (DESIGN 7 "
            "v1.840)") in doc
    assert "DESIGN 7 v1.840" in Executor.call.__doc__


# --- v1.841 (row T109, review iter-745 should-fix 1 and 2, nits 1 to 5): the trial's limits -------------------------

def _open_f_b():
    # f/b's error opens it until 10.0 on the fake clock, f/a excluded, and f/c answers
    script = {"f/a": _ok, "f/b": _down, "f/c": _ok}
    executor, provider, log, clock = _executor(script, open_after_errors=1, open_for_s=10)
    assert executor.call("o", MESSAGES, exclude_models=["f/a"]).model == "f/c"
    del provider.calls[:]
    del log.records[:]
    return executor, provider, log, clock, script


def _watched(executor):
    # each read's models and the trials it took, the read itself unchanged
    reads, real = [], executor._open_models

    def read(models, token, taken):
        opened = real(models, token, taken)
        reads.append((tuple(models), list(taken)))
        return opened

    executor._open_models = read
    return reads


def test_a_call_made_inside_another_skips_a_recovered_model_whose_trial_the_outer_call_holds():
    # should-fix 1, a stated limit: the outer call's read takes f/b's trial though its f/a answers first, so a call
    # made inside that f/a provider call, whose own f/a errs, skips the recovered f/b and raises
    executor, provider, log, clock, script = _open_f_b()
    clock.now = 10.0
    script["f/b"] = _ok  # f/b has recovered
    inner, depth = [], []

    def outer_f_a(messages):
        if depth:  # the nested call's f/a
            raise ProviderError("nested")
        depth.append(1)
        with pytest.raises(AllModelsFailed) as raised:
            executor.call("o", MESSAGES, exclude_models=["f/c"])
        inner.append(raised.value)
        return Completion("ok", 1000, 200)

    script["f/a"] = outer_f_a
    assert executor.call("o", MESSAGES).model == "f/a"
    [failed] = inner
    assert str(failed) == "all 1 routed models failed for task 'o'; 1 skipped while open"
    assert failed.health_moves == ({"entry": "f/b", "model": "f/b", "until": None},)
    assert _called(provider) == ["f/a", "f/a"]  # the recovered f/b is never called
    assert executor._trials == {} and executor._health["f/b"] == [1, 10.0]  # given back unanswered, still held


def test_an_ended_end_has_no_time_bound_and_each_call_naming_its_model_reads_the_clock_until_an_answer():
    # should-fix 1, the second limit: an ended end counts as held, so v1.836's "reads no clock" leaves such a route
    executor, provider, log, clock, script = _open_f_b()
    for now in (10.0, 1_000.0, 1_000_000.0):
        clock.now = now
        reads = clock.reads
        assert executor.call("o", MESSAGES).model == "f/a"  # f/a answers before f/b is reached
        assert clock.reads - reads == 3  # the health read, then f/a's two latency reads
        assert executor._health["f/b"] == [1, 10.0] and executor._trials == {}
    reads = clock.reads
    assert executor.call("o", MESSAGES, exclude_models=["f/b"]).model == "f/a"
    assert clock.reads - reads == 2  # a route that does not name f/b reads no health clock
    script["f/a"], script["f/b"] = _down, _ok
    assert executor.call("o", MESSAGES).model == "f/b"  # the trial, made at last: its completion closes f/b
    assert "f/b" not in executor._health and executor._trials == {}


def test_a_shadow_shed_by_the_rate_limiter_gives_back_the_trial_its_read_took():
    # should-fix 2: f/c's one request a minute went to the call that opened it, so the shadow's batch reservation is
    # refused after its read took f/c's trial; a try begun after the limiter block would keep the trial
    limiter = RateLimiter({"f/c": {"rpm_limit": 1}}, clock=lambda: 0.0)
    script = {"f/a": _ok, "f/b": _ok, "f/c": _down}
    executor, provider, log, clock = _executor(script, open_after_errors=1, open_for_s=10, rate_limiter=limiter)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/b"])  # f/c's error opens it until 10.0
    clock.now = 10.0
    del provider.calls[:]
    del log.records[:]
    reads = _watched(executor)
    assert executor.call("s", MESSAGES).model == "f/a"
    assert reads[-1] == (("f/c",), ["f/c"])  # the shadow's read took f/c's trial
    assert _called(provider) == ["f/a"] and len(log.records) == 1  # then the limiter shed it: no call, no record
    assert executor._trials == {} and executor._health["f/c"] == [1, 10.0]


def test_a_shadow_shed_by_its_own_budget_gives_back_the_trial_its_read_took():
    # should-fix 2: a refuse budget of 0.0025 admits f/a's hold of 0.001 at 0 prompt tokens and refuses the shadow's
    # f/c hold of 0.003, after the shadow's read took f/c's trial
    ledger = BudgetLedger([Budget("r", 0.0025, "refuse")])
    executor, provider, log, clock = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok}, open_after_errors=1,
                                               open_for_s=10, ledger=ledger)
    executor._health["f/c"] = [1, 5.0]  # f/c opened and its opening ended at 5.0
    clock.now = 10.0
    reads = _watched(executor)
    assert executor.call("s", MESSAGES, prompt_tokens=0).model == "f/a"
    assert reads[-1] == (("f/c",), ["f/c"])  # the shadow's read took f/c's trial
    assert _called(provider) == ["f/a"]
    assert [(record.get("shadow"), record.get("budget_event")) for record in log.records] == [
        (False, None), (True, "refused")]
    assert executor._trials == {} and executor._health["f/c"] == [1, 5.0]


@pytest.mark.parametrize("where", ["route loop", "shadow"])
def test_a_read_that_raises_after_taking_a_trial_leaves_none_held(where):
    # nit 2: each read sits inside the try whose finally gives back, so no trial outlives an exception after a read
    executor, provider, log, clock = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok}, open_after_errors=1,
                                               open_for_s=10)
    model = "f/a" if where == "route loop" else "f/c"
    executor._health[model] = [1, 5.0]
    clock.now = 10.0
    real = executor._open_models

    def read(models, token, taken):
        opened = real(models, token, taken)
        if taken and (len(tuple(models)) == 1) == (where == "shadow"):
            raise RuntimeError("after the read")
        return opened

    executor._open_models = read
    with pytest.raises(RuntimeError, match="^after the read$"):
        executor.call("o" if where == "route loop" else "s", MESSAGES)
    assert executor._trials == {} and executor._health[model] == [1, 5.0]
    assert _called(provider) == ([] if where == "route loop" else ["f/a"])


def test_skipped_annotates_its_map_with_the_null_until():
    # nit 1: from v1.840 the map's value is None for a model whose trial another read holds
    from model_routing import executor as module

    assert inspect.signature(module._skipped).parameters["opened"].annotation == "Dict[str, Optional[float]]"


def test_the_health_docstrings_name_the_trial_and_the_executor_and_call_docstrings_the_first_limit():
    # nit 5, and DESIGN 7 v1.841's "The `Executor` and `.call` docstrings state the first limit."
    for method in (Executor._health_error, Executor._health_answer):
        assert "answers any trial of the model, whichever call made it (DESIGN 7 v1.840)" in " ".join(
            method.__doc__.split())
    doc = " ".join(Executor.__doc__.split())
    assert ("A loop takes those trials at its read and holds them until it ends, so other reads skip a model it may "
            "never reach (DESIGN 7 v1.841).") in doc
    call = " ".join(Executor.call.__doc__.split())
    assert ("A loop holds each trial its read took until it ends, even of a model it never reaches (DESIGN 7 "
            "v1.841).") in call


def test_design_7_states_v1_841_in_a_sub_bullet_of_its_own_before_v1_876s_bullet():
    # named ..._that_ends_7 until v1.876 (row DEADLINE1a), whose bullet follows it
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    [at] = [n for n, line in enumerate(lines)
            if line.startswith("- v1.836 a model whose provider calls keep failing is skipped for a time ")]
    # lines[at], lines[at + 1] and lines[at + 2] until v1.862 (row DOC71)
    bullet, sub, own = _joined(lines, at, 6), _joined(lines, at + 6, 3), lines[at + 9]
    assert lines[at + 10].startswith("- v1.876 ")
    assert own.startswith("  - v1.841 the trial's limits (row T109, review iter-745 should-fix 1 and 2, nits 1 to 5): ")
    for words in ("a route loop takes the trial of each model of its route that its one read finds ended (v1.840), "
                  "before it reaches that model's entry, leg or handle call, and holds it until the loop ends or a "
                  "provider call on the model answers, ",
                  "while it does every other call that falls back onto that model skips it, the move's `until` null, "
                  "and may raise `AllModelsFailed` though the model has recovered. ",
                  "Taking the trial when the loop reaches the model is not done in this version, a stated limit: ",
                  "so a skip found only on reaching an entry could leave a call with no `final` record; ",
                  "An ended end counts as held: it has no time bound and stays until a provider call on its model "
                  "answers, ",
                  "A shadow whose read took the trial gives it back when the rate limiter or its own budget then sheds "
                  "it, having neither answered nor raised, ",
                  "sits inside the `try` whose `finally` gives back, so an exception raised once a read has taken a "
                  "trial leaves none held. ",
                  "The `Executor` and `.call` docstrings state the first limit. ",
                  "Without a rule every byte is as at v1.840. "):
        assert own.count(words) == 1, words
    assert own.endswith(" leaving none held; `_skipped`'s annotation; the docstrings.")
    # nit 4: the v1.836 bullet's Tests list names the v1.840 reading, and should-fix 2 widens v1.840's give-back
    assert bullet.count("; an opening found ended held at each read until an answer or error (v1.840); ") == 1
    assert "dropped at the read;" not in bullet
    assert sub.count("having answered first, raised or been shed (v1.841), gives the trial back, ") == 1
    assert "having answered first or raised" not in sub
    # review iter-769 should-fix 1: from v1.862 (row DOC71) the size check reads each line of the rule, as the
    # joined text is no line of DESIGN.md
    for line in lines[at:at + 10]:
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000


def test_the_changelog_holds_v1_841_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_and_status_lines_hold_v1_841 until row T131a (at v1.1134, review iter-1124 should-fix 2)
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-364].startswith("- v1.841 (2026-12-06): spec, code and tests (7, row T109, review iter-745 "
                                    "should-fix 1 and 2, nits 1 to 5). DESIGN 7 states two limits of v1.840's trial: ")
    assert changelog[-364].endswith(" Without the rule no byte changes.")
    assert changelog[-364].isascii() and len(changelog[-364].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.841 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    # from v1.842 (row CI40), whose clause led the line, v1.841's came second; it ended the line from v1.845
    # (row T111) and left it at v1.846 (row CI25); the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.841, " not in status and "a route loop holds the trials its read took" not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and status.count("; v1.") == 4
    assert "; v1.836, " not in status and status.isascii()
