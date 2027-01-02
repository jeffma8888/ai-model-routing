"""DESIGN 7 and 8.1 v1.797 (row BUDGET2c3a, the first part of row BUDGET2c3): `.call_delegated` under a rate limiter.

On an executor with a `RateLimiter`, `.call_delegated` runs a decision given no `harness`: its hand-off runs the
decision's route as `.call` runs a plain route, so each attempt of a route entry reserves its model at the brief's
estimated prompt tokens plus the task's expected output tokens, batch when the task is `batchable`, before the
entry's hold and its provider call. A refused entry makes no hold, no call and no attempt and moves the hand-off on,
every later record carrying `throttled` and `throttle_moves` beside the `delegated` and `parent` tags, and the last
entry refused raises its `RateLimited`. A decision given a `harness` still raises before any other check, now
`call_delegated with a harness cannot run under a rate_limiter in this version`. Without a limiter every record keeps
its bytes. Committed ahead of the code (v1.797 red commit): every hand-off under a limiter fails on v1.796, where
`.call_delegated` raises `call_delegated cannot run under a rate_limiter in this version` before any other check.
"""

import inspect
import json
from dataclasses import replace
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetLedger, Completion, Executor, FakeProvider, Model,
                           ProviderError, RateLimited, RateLimiter, Registry, Router, Stats, Task,
                           estimate_prompt_tokens)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
BRIEF = [{"role": "user", "content": "Brief: judge whether this one answer is faithful."}]
# 49 characters at 4 per token round up to 13, and the tasks' default expected output is 200 tokens
BOUND = 13 + 200

# fiction prices, USD per 1M tokens: a parent on f/b delegates to the cheaper f/a, with f/b its fallback
A = Model("f/a", "fa", 1.0, 5.0, 100_000)
B = Model("f/b", "fb", 3.0, 15.0, 100_000)
B_COST = (1000 * 3.0 + 200 * 15.0) / 1_000_000  # 0.006, f/b's call at the scripted 1,000 and 200 tokens


class Log:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


def _router():
    stats = Stats()
    tasks = {"o": Task("o", 0.8), "b": Task("b", 0.8, batchable=True)}
    for name in tasks:
        stats.add(name, "f/a", 95, 100)
        stats.add(name, "f/b", 98, 100)
    return Router(Registry([A, B]), tasks, stats)


def _ok(messages):
    return Completion("ok", 1000, 200)


def _fail(messages):
    raise ProviderError("down")


def _executor(limiter, script=None, ledger=None):
    log, ids = Log(), iter(f"c{i}" for i in range(100))
    router = _router()
    provider = FakeProvider(script or {"f/a": _ok, "f/b": _ok})
    executor = Executor(router, provider, monitor=log, clock=lambda: 0.0, now=lambda: "2026-12-04T00:00:00Z",
                        id_factory=lambda: next(ids), ledger=ledger, random=lambda: 0.0, rate_limiter=limiter)
    return executor, provider, log


def _limiter(limits, batch_share=0.5, now=None):
    now = [0.0] if now is None else now
    return RateLimiter(limits, batch_share=batch_share, clock=lambda: now[0])


def _decision(executor, task="o", depth=None):
    decision = executor.router.decide_delegation(task, "f/b", "cost_effective", context_tokens=5000,
                                                 brief_tokens=100, result_tokens=20, depth=depth)
    assert (decision.mode, decision.reason, decision.parent) == ("delegate", "delegate_cheaper", "f/b")
    assert (decision.route.primary, decision.route.fallbacks) == ("f/a", ("f/b",))
    return decision


def _hand_off(executor, task="o", **kwargs):
    return executor.call_delegated(_decision(executor, task), BRIEF, **kwargs)


def test_the_bound_is_the_briefs_estimated_prompt_tokens_plus_the_expected_output():
    assert estimate_prompt_tokens(BRIEF) + 200 == BOUND == 213


# --- 7 v1.797: each entry reserves -------------------------------------------------------------------------------------

def test_each_entry_reserves_at_the_briefs_bound_batch_for_a_batchable_task():
    limiter = _limiter({"f/a": {"rpm_limit": 100}, "f/b": {"rpm_limit": 100}})
    executor, provider, _ = _executor(limiter, {"f/a": _fail, "f/b": _ok})
    assert _hand_off(executor, "o").model == "f/b"
    online = {"requests": 1, "tokens": BOUND, "batch_requests": 0, "batch_tokens": 0}
    assert limiter.counts("f/a") == limiter.counts("f/b") == online
    assert _hand_off(executor, "b").model == "f/b"
    both = {"requests": 2, "tokens": 2 * BOUND, "batch_requests": 1, "batch_tokens": BOUND}
    assert limiter.counts("f/a") == limiter.counts("f/b") == both
    assert [model for model, _ in provider.calls] == ["f/a", "f/b", "f/a", "f/b"]


def test_batch_hand_offs_take_their_share_and_online_ones_the_rest_of_the_limit():
    now = [0.0]
    limiter = _limiter({"f/a": {"rpm_limit": 4}}, now=now)
    executor, provider, log = _executor(limiter)
    assert [_hand_off(executor, "b").model for _ in range(3)] == ["f/a", "f/a", "f/b"]
    batch_move = {"entry": "f/a", "model": "f/a", "limit": "rpm_limit", "batch": True}
    assert ["throttled" in r for r in log.records] == [False, False, True]
    third = log.records[2]
    assert (third["model"], third["outcome"], third["final"], third["attempt"]) == ("f/b", "ok", True, 0)
    assert third["throttled"] is True and third["throttle_moves"] == [batch_move]
    # online hand-offs are never throttled by the batch share: they take the two requests left, then move
    assert [_hand_off(executor, "o").model for _ in range(3)] == ["f/a", "f/a", "f/b"]
    assert log.records[-1]["throttle_moves"] == [{"entry": "f/a", "model": "f/a", "limit": "rpm_limit",
                                                  "batch": False}]
    assert limiter.counts("f/a") == {"requests": 4, "tokens": 4 * BOUND, "batch_requests": 2,
                                     "batch_tokens": 2 * BOUND}
    now[0] = 60.0  # the window has passed: f/a admits again
    assert _hand_off(executor, "b").model == "f/a" and "throttled" not in log.records[-1]
    assert [model for model, _ in provider.calls] == ["f/a", "f/a", "f/b", "f/a", "f/a", "f/b", "f/a"]


# --- 7 v1.797: a refused entry -----------------------------------------------------------------------------------------

def test_a_refused_entry_holds_nothing_and_its_move_is_on_the_later_records_with_the_hand_off_tags():
    limiter = _limiter({"f/a": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    executor, provider, log = _executor(limiter, ledger=ledger)
    decision = _decision(executor, depth=0)
    result = executor.call_delegated(decision, BRIEF, tags={"suite": "t"})
    assert result.model == "f/b" and result.decision is decision.route
    assert [a.cost_usd for a in result.attempts] == [B_COST]
    assert ledger.spent_usd("w") == B_COST and ledger.held_usd("w") == 0.0
    assert [model for model, _ in provider.calls] == ["f/b"]
    [record] = log.records
    assert record["tags"] == {"suite": "t", "delegated": "true", "parent": "f/b", "depth": "1"}
    assert (record["model"], record["final"], record["throttled"]) == ("f/b", True, True)
    assert record["throttle_moves"] == [{"entry": "f/a", "model": "f/a", "limit": "rpm_limit", "batch": False}]


def test_a_hand_off_whose_every_entry_is_refused_raises_rate_limited_with_no_attempt_or_call_and_one_record():
    # named test_a_hand_off_whose_every_entry_is_refused_raises_rate_limited_with_no_attempt_call_or_record until
    # v1.814 (row BUDGET4b), whose throttle record is the one
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/b": {"rpm_limit": 1}}, batch_share=0)
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    executor, provider, log = _executor(limiter, ledger=ledger)
    decision = _decision(executor, "b")
    with pytest.raises(RateLimited) as caught:
        executor.call_delegated(decision, BRIEF)
    assert (caught.value.model, caught.value.limit, caught.value.batch) == ("f/b", "rpm_limit", True)
    assert caught.value.attempts == () and caught.value.decision is decision.route
    assert caught.value.throttle_moves == ({"entry": "f/a", "model": "f/a", "limit": "rpm_limit", "batch": True},
                                           {"entry": "f/b", "model": "f/b", "limit": "rpm_limit", "batch": True})
    # v1.814 (row BUDGET4b): its throttle record alone
    assert provider.calls == [] and [r["throttle_event"] for r in log.records] == ["refused"]
    assert ledger.spent_usd("w") == 0.0 and ledger.held_usd("w") == 0.0


def test_a_refusal_after_an_error_raises_it_and_an_error_after_a_refusal_raises_all_models_failed():
    limiter = _limiter({"f/b": {"rpm_limit": 1}})
    limiter.reserve("f/b", 0)
    executor, provider, log = _executor(limiter, {"f/a": _fail, "f/b": _ok})
    with pytest.raises(RateLimited) as caught:
        _hand_off(executor)
    assert [(a.model, a.outcome) for a in caught.value.attempts] == [("f/a", "error")]
    assert [(r["model"], r["final"], r["tags"]["delegated"]) for r in log.records[:-1]] == [("f/a", False, "true")]
    assert (log.records[-1]["throttle_event"], log.records[-1]["tags"]["delegated"]) == ("refused", "true")  # v1.814
    assert [model for model, _ in provider.calls] == ["f/a"]

    limiter = _limiter({"f/a": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    executor, provider, log = _executor(limiter, {"f/a": _ok, "f/b": _fail})
    with pytest.raises(AllModelsFailed) as failed:
        _hand_off(executor)
    assert [(a.model, a.outcome) for a in failed.value.attempts] == [("f/b", "error")]
    [record] = log.records
    assert (record["model"], record["final"], record["throttled"]) == ("f/b", True, True)


# --- 7 v1.797, restated at v1.799: a harness meets its own checks ------------------------------------------------------

def test_a_harness_meets_its_own_checks_under_a_limiter_from_v1_799():
    # named test_a_harness_is_refused_under_a_limiter_before_any_other_check until v1.799 (row BUDGET2c3c): from
    # v1.797 to v1.798 a harness was refused before any other check; from v1.799 it runs a pair decision
    # (tests/test_pair_rate_limits.py) and meets v1.685's checks as without a limiter
    executor, provider, log = _executor(_limiter({"f/a": {"rpm_limit": 1}}))
    decision = _decision(executor)
    with pytest.raises(ValueError, match="harness must be None or a callable, got str"):
        executor.call_delegated(decision, BRIEF, harness="not callable")
    with pytest.raises(ValueError, match="delegate route 'f/a' is no pair of a registry root and leaf"):
        executor.call_delegated(decision, BRIEF, harness=lambda root, leaf, messages: {})
    assert provider.calls == [] and log.records == []
    assert executor.rate_limiter.counts("f/a")["requests"] == 0


def test_an_inline_decision_is_still_refused_before_any_call():
    executor, provider, _ = _executor(_limiter({"f/a": {"rpm_limit": 1}}))
    inline = replace(_decision(executor), mode="inline")
    with pytest.raises(ValueError, match="inline work happens in the parent's own call"):
        executor.call_delegated(inline, BRIEF)
    assert provider.calls == [] and executor.rate_limiter.counts("f/a")["requests"] == 0


# --- 7 v1.797: unchanged without a limiter -----------------------------------------------------------------------------

def _run(limiter, script):
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    executor, provider, log = _executor(limiter, dict(script), ledger=ledger)
    results = [executor.call_delegated(_decision(executor, task, depth), BRIEF, tags={"k": "v"})
               for task, depth in (("o", None), ("b", None), ("o", 2))]
    return (json.dumps(log.records), [r.model for r in results], [m for m, _ in provider.calls],
            [json.dumps(r.decision.to_dict()) for r in results], ledger.spent_usd("w"))


@pytest.mark.parametrize("script", [{"f/a": _fail, "f/b": _ok}, {"f/a": _ok, "f/b": _ok}], ids=["fallback", "first"])
def test_the_records_of_hand_offs_with_no_limiter_and_with_one_that_refuses_nothing_are_equal(script):
    without = _run(None, script)
    roomy = _limiter({"f/a": {"rpm_limit": 100, "tpm_limit": 10 ** 6}, "f/b": {"rpm_limit": 100}})
    assert _run(roomy, script) == without
    assert "throttled" not in without[0] and '"delegated": "true"' in without[0]
    assert roomy.counts("f/a") == {"requests": 3, "tokens": 3 * BOUND, "batch_requests": 1, "batch_tokens": BOUND}
    # f/b reserves once per hand-off that falls back to it
    assert roomy.counts("f/b")["requests"] == (3 if script["f/a"] is _fail else 0)


# --- 7 v1.797: the docstrings ------------------------------------------------------------------------------------------

def _doc(obj):
    return " ".join(inspect.getdoc(obj).split())


def test_the_docstrings_of_executor_and_call_delegated_name_the_hand_off_under_a_limiter():
    assert _doc(Executor).count("from v1.797 each route entry of a ``.call_delegated`` hand-off given no "
                                "``harness`` reserves as a plain entry does") == 1
    assert _doc(Executor.call_delegated).count(
        "Under a ``rate_limiter`` each route entry reserves its model at the brief's estimated prompt tokens plus "
        "the task's expected output, batch when the task is ``batchable``, a refused entry moving the hand-off on "
        "and the last refused raising :class:`RateLimited`, and a decision given a ``harness`` reserves each pair "
        "as :meth:`call_pair` does (7 v1.797 and v1.799).") == 1  # restated at v1.799 (row BUDGET2c3c)


# --- the spec, CHANGELOG and Status lines ------------------------------------------------------------------------------

def test_design_and_changelog_state_v1_797_and_the_status_line_no_longer_holds_it():
    # one further from the end from v1.818 (row BUDGET6), whose sub-bullet ends 7
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet ends 7
    # named test_design_changelog_and_status_state_v1_797 until row T90 (at v1.808, review iter-697 nit 9):
    # v1.797's clause left the Status line at v1.802 (row BUDGET2d1), its CHANGELOG line staying
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    lines = seven.rstrip("\n").split("\n")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # forty-one further from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), one from v1.873 (row BUDGET7a); v1.798's (row BUDGET2c3b) and v1.799's (row BUDGET2c3c) sub-bullets follow it, from
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    last = lines[-70]
    # v1.800 (row T89) v1.800's, from v1.812 (row BUDGET3c) v1.812's, from v1.813 (row BUDGET4a) v1.813's, and
    # from v1.814 (row BUDGET4b) v1.814's ends 7
    assert last.startswith("  - v1.797 a hand-off under a rate limiter (row BUDGET2c3a, the first part of row "
                           "BUDGET2c3): `.call_delegated` on an executor with a limiter runs a decision given no "
                           "`harness`, ")
    for said in ("`rate_limiter.reserve(entry, tokens, batch=task.batchable)` before the entry's hold and its "
                 "provider call",
                 "the brief's estimated prompt tokens (v1.507) plus the task's expected output tokens",
                 "the size the ledger's hold of the hand-off reads (v1.595), since `.call_delegated` takes no "
                 "`prompt_tokens`",
                 "not the `brief_tokens` given to `decide_delegation`, which the decision does not keep",
                 "beside its `delegated` and `parent` tags, and `depth` when the decision has one (v1.691)",
                 "`.decision`, the decision's route",
                 "a hand-off whose every entry is refused writes no record",
                 "A hand-off runs no shadow, cascade or procedure",
                 "now `call_delegated with a harness cannot run under a rate_limiter in this version` (above, "
                 "restated; row BUDGET2c3c)",
                 "Without a limiter every decision, record, budget record and exception keeps its v1.796 bytes",
                 "Tests (tests/test_delegated_rate_limits.py)"):
        assert last.count(said) == 1, said
    assert len(last.encode("utf-8")) <= 6_000 and last.isascii()
    [refused] = [x for x in lines if x.startswith("  - Refused before any `select`, ID or call, ")]
    assert refused.startswith("  - Refused before any `select`, ID or call, each `ValueError`: from v1.799 no call "
                              "method (row BUDGET2c3c). `.call_pair` and `.call_delegated` with a `harness` were "
                              "refused on an executor with a limiter from v1.792 to v1.798, ")  # restated at v1.799
    assert refused.count("`.call_delegated` was refused with or without a `harness` at v1.792 (`call_delegated cannot "
                         "run under a rate_limiter in this version`) and runs a decision given none from v1.797 "
                         "(below; row BUDGET2c3a). ") == 1
    eight1 = design[design.index("### 8.1 "):design.index("### 8.2 ")]
    # restated at v1.798 (row BUDGET2c3b), which names a `.call_workflow` step's records too, and at v1.799
    assert eight1.count("on every attempt record of a `.call`, from 7 v1.797 of a `.call_delegated` hand-off "
                        "(row BUDGET2c3a), from 7 v1.798 of a `.call_workflow` step (row BUDGET2c3b), ") == 1
    for key in ("throttled", "throttle_moves"):
        assert eight1.count(f"| `{key}` | {'boolean' if key == 'throttled' else 'array'} | a `.call`'s, a "
                            f"`.call_pair`'s, a `.call_delegated` hand-off's or a `.call_workflow` step's attempt "
                            f"records once a `rate_limiter` has refused one of its entries | v1.792 |") == 1
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads
    # v1.797's clause came second from v1.798 (row BUDGET2c3b) and left the line at v1.802 (row BUDGET2d1), its
    # CHANGELOG line staying, so v1.798's ended it
    assert status.count("(row BUDGET2c3b); v1.797, spec, code and tests: under a `rate_limiter`, "
                        "`.call_delegated` runs a decision given no `harness`, ") == 0
    # v1.796's clause left the line at v1.801 (row DOC65)
    assert status.count("a `harness` stays refused (row BUDGET2c3a); v1.796, spec, code and tests: ") == 0
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and status.isascii()
    assert "v1.792, spec, code and tests: " not in status  # v1.792's clause left the line at v1.797
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-408].startswith("- v1.797 (2026-12-04): spec, code and tests (7, 8.1, row BUDGET2c, part "
                                    "BUDGET2c3a). Under a `rate_limiter`, `.call_delegated` runs a decision given no "
                                    "`harness`: ")
    assert changelog[-408].endswith(" Without a limiter no route, decision, record, README transcript or evidence file "
                                  "changes.")
