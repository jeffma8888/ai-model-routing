"""DESIGN 7 v1.794 (row BUDGET2c2a, the first part of row BUDGET2c2): a cascade under a rate limiter.

`.call` on an executor with a `rate_limiter` takes `signals`. A cascade entry reserves its cheap leg at the call's bound
before the cheap call and its strong leg only on a hand-up, after the cheap leg's record and before the strong call; a
refused leg makes no hold, call or attempt and moves the call on as a refused plain entry does, its `throttle_moves`
object naming the cascade's ID as `entry` and the leg as `model`. Each entry tried clears the limiter's last refusal
(review iter-685 nit 2), the bound is written once (nit 4), and `procedures` stay refused. Committed ahead of the code
(v1.794 red commit): every test that passes `signals` under a limiter fails on v1.793 with v1.792's `ValueError`.
"""

import json
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetExceeded, BudgetLedger, Cascade, Completion, Executor,
                           FakeProvider, Model, Procedure, ProcedureResult, ProviderError, RateLimited, RateLimiter,
                           Registry, Router, Stats, Task)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MESSAGES = [{"role": "user", "content": "x"}]
SIZE = 1000  # every call below passes prompt_tokens=SIZE, so with the default 200 output tokens its bound is 1,200
BOUND = SIZE + 200

# fiction prices, USD per 1M tokens; with the counts below `cost_effective` routes (CID, f/p, f/s) for tasks "t"
# and "tb"
C = Cascade("f/c", "f/s", "sig")
CID = "f/c>f/s@sig"
MODELS = [Model("f/c", "fc", 1.0, 2.0, 100_000), Model("f/s", "fs", 10.0, 30.0, 100_000),
          Model("f/p", "fp", 8.0, 24.0, 100_000)]
P_COST = (1000 * 8.0 + 200 * 24.0) / 1_000_000  # 0.0128, f/p's call at the scripted 1,000 and 200 tokens


class Log:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


def _router():
    stats = Stats()
    tasks = {"t": Task("t", 0.8, cascades=(C,)), "tb": Task("tb", 0.8, cascades=(C,), batchable=True)}
    for name in tasks:
        stats.add(name, "f/c", 60, 100)
        stats.add(name, "f/s", 98, 100)
        stats.add(name, "f/p", 90, 100)
        stats.add(name, CID, 95, 100, escalated=20)
    return Router(Registry(MODELS), tasks, stats)


def _ok(messages):
    return Completion("ok", 1000, 200)


def _fail(messages):
    raise ProviderError("down")


def _executor(limiter, script=None, ledger=None, router=None):
    log, ids = Log(), iter(f"c{i}" for i in range(100))
    provider = FakeProvider(script or {"f/c": _ok, "f/s": _ok, "f/p": _ok})
    executor = Executor(router or _router(), provider, monitor=log, clock=lambda: 0.0,
                        now=lambda: "2026-12-04T00:00:00Z", id_factory=lambda: next(ids), ledger=ledger,
                        random=lambda: 0.0, rate_limiter=limiter)
    return executor, provider, log


def _limiter(limits, batch_share=0.5):
    return RateLimiter(limits, batch_share=batch_share, clock=lambda: 0.0)


def _call(executor, task="t", escalate=False, **kwargs):
    return executor.call(task, MESSAGES, prompt_tokens=SIZE, signals={"sig": lambda text: escalate}, **kwargs)


def _move(model, batch=False):
    return {"entry": CID, "model": model, "limit": "rpm_limit", "batch": batch}


def _roomy():
    return _limiter({m.id: {"rpm_limit": 100} for m in MODELS})


# --- 7 v1.794: each leg reserves at the bound, the strong leg only on a hand-up ----------------------------------------

def test_a_cascade_reserves_its_cheap_leg_and_its_strong_leg_only_on_a_hand_up():
    limiter = _roomy()
    executor, provider, log = _executor(limiter, {"f/c": _ok, "f/s": _ok, "f/p": _ok})
    assert executor.call("tb", MESSAGES, prompt_tokens=SIZE, signals={"sig": lambda text: False}).model == "f/c"
    assert executor.router.select("t", cascades=True, prompt_tokens=SIZE).primary == CID
    assert limiter.counts("f/c") == {"requests": 1, "tokens": BOUND, "batch_requests": 1, "batch_tokens": BOUND}
    assert limiter.counts("f/s")["requests"] == 0  # no hand-up, so the strong leg reserved nothing
    assert _call(executor, escalate=True).model == "f/s"  # a truthy signal hands the call up
    assert limiter.counts("f/c") == {"requests": 2, "tokens": 2 * BOUND, "batch_requests": 1, "batch_tokens": BOUND}
    assert limiter.counts("f/s") == {"requests": 1, "tokens": BOUND, "batch_requests": 0, "batch_tokens": 0}
    assert [model for model, _ in provider.calls] == ["f/c", "f/c", "f/s"]
    assert all("throttled" not in record for record in log.records)


def test_a_provider_error_of_the_cheap_leg_hands_up_and_reserves_the_strong_leg():
    limiter = _roomy()
    executor, provider, log = _executor(limiter, {"f/c": _fail, "f/s": _ok, "f/p": _ok})
    assert executor.call("tb", MESSAGES, prompt_tokens=SIZE, signals={"sig": lambda text: False}).model == "f/s"
    assert limiter.counts("f/s") == {"requests": 1, "tokens": BOUND, "batch_requests": 1, "batch_tokens": BOUND}
    assert [(r["model"], r["outcome"], r["escalated"]) for r in log.records] == [("f/c", "error", True),
                                                                                  ("f/s", "ok", True)]


# --- 7 v1.794: a refused leg moves the call on -------------------------------------------------------------------------

def test_a_refused_cheap_leg_makes_no_hold_call_or_attempt_and_moves_the_call_on():
    limiter = _limiter({"f/c": {"rpm_limit": 1}, "f/s": {"rpm_limit": 100}})
    limiter.reserve("f/c", 0)
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    executor, provider, log = _executor(limiter, ledger=ledger)
    result = _call(executor)
    assert result.model == "f/p" and [(a.model, a.outcome) for a in result.attempts] == [("f/p", "ok")]
    assert [model for model, _ in provider.calls] == ["f/p"]
    [record] = log.records
    assert (record["model"], record["final"], record["throttled"]) == ("f/p", True, True)
    assert record["throttle_moves"] == [_move("f/c")]
    assert "cascade" not in record
    assert limiter.counts("f/s")["requests"] == 0
    assert ledger.spent_usd("w") == P_COST and ledger.held_usd("w") == 0.0


@pytest.mark.parametrize("cheap", [_ok, _fail], ids=["signal", "error"])
def test_a_refused_strong_leg_keeps_the_cheap_legs_record_and_moves_the_call_on(cheap):
    limiter = _limiter({"f/s": {"rpm_limit": 1}})
    limiter.reserve("f/s", 0)
    executor, provider, log = _executor(limiter, {"f/c": cheap, "f/s": _ok, "f/p": _ok})
    result = _call(executor, escalate=True)
    assert result.model == "f/p"
    assert [a.model for a in result.attempts] == ["f/c", "f/p"]
    assert [model for model, _ in provider.calls] == ["f/c", "f/p"]
    first, second = log.records
    assert (first["model"], first["cascade"], first["escalated"], first["final"]) == ("f/c", CID, True, False)
    assert "throttled" not in first  # written before the strong leg's refusal
    assert (second["model"], second["final"], second["throttled"]) == ("f/p", True, True)
    assert second["throttle_moves"] == [_move("f/s")]


# --- 7 v1.794: a pinned call runs its pin alone, so a refused pin raises (review iter-685 nit 7) -----------------------

def test_a_pinned_cascade_raises_the_refusal_of_its_cheap_leg_with_no_attempt():
    limiter = _limiter({"f/c": {"rpm_limit": 1}})
    limiter.reserve("f/c", 0)
    executor, provider, log = _executor(limiter)
    with pytest.raises(RateLimited) as caught:
        _call(executor, pin_route=CID, pinned_by="ops")
    assert (caught.value.model, caught.value.limit, caught.value.batch) == ("f/c", "rpm_limit", False)
    assert caught.value.attempts == () and caught.value.throttle_moves == (_move("f/c"),)
    assert (caught.value.decision.primary, caught.value.decision.fallbacks) == (CID, ())
    # v1.814 (row BUDGET4b): its throttle record alone
    assert provider.calls == [] and [r["throttle_event"] for r in log.records] == ["refused"]


def test_a_pinned_cascade_raises_the_refusal_of_its_strong_leg_with_the_cheap_legs_attempt():
    limiter = _limiter({"f/s": {"rpm_limit": 1}}, batch_share=0)
    executor, provider, log = _executor(limiter)
    with pytest.raises(RateLimited) as caught:
        executor.call("tb", MESSAGES, prompt_tokens=SIZE, signals={"sig": lambda text: True}, pin_route=CID,
                      pinned_by="ops")
    assert (caught.value.model, caught.value.batch) == ("f/s", True)  # a batch share of 0 refuses all batch work
    assert [(a.model, a.outcome) for a in caught.value.attempts] == [("f/c", "ok")]
    assert caught.value.throttle_moves == (_move("f/s", batch=True),)
    record, throttle = log.records  # v1.814 (row BUDGET4b): the call's throttle record follows the cheap leg's
    assert (record["model"], record["escalated"], record["final"], record["pinned_by"]) == ("f/c", True, False, "ops")
    assert (throttle["throttle_event"], throttle["attempts"], throttle["call_id"]) == ("refused", 1, record["call_id"])
    assert [model for model, _ in provider.calls] == ["f/c"]


def test_a_refused_plain_pin_raises_with_no_call_and_its_throttle_record_alone():
    # named test_a_refused_plain_pin_raises_with_no_call_and_no_record until v1.814 (row BUDGET4b)
    limiter = _limiter({"f/p": {"rpm_limit": 1}})
    limiter.reserve("f/p", 0)
    executor, provider, log = _executor(limiter)
    with pytest.raises(RateLimited) as caught:
        executor.call("t", MESSAGES, prompt_tokens=SIZE, pin_route="f/p", pinned_by="ops")
    assert caught.value.model == "f/p" and caught.value.attempts == ()
    assert caught.value.throttle_moves == ({"entry": "f/p", "model": "f/p", "limit": "rpm_limit", "batch": False},)
    assert (caught.value.decision.primary, caught.value.decision.fallbacks) == ("f/p", ())
    # v1.814 (row BUDGET4b): its throttle record alone
    assert provider.calls == [] and [r["throttle_event"] for r in log.records] == ["refused"]


# --- 7 v1.794: each entry tried clears the limiter's last refusal (review iter-685 nits 2 and 3) -----------------------

def _second_router():
    # f/q clears the bar and is cheaper than the cascade; f/s alone is under the bar, so `cost_effective` routes
    # (f/q, CID): f/q's call costs 0.0042, f/c's 0.0014 and f/s's 0.016 at 1,000 and 200 tokens
    stats = Stats()
    stats.add("u", "f/c", 60, 100)
    stats.add("u", "f/s", 70, 100)
    stats.add("u", "f/q", 90, 100)
    stats.add("u", CID, 95, 100, escalated=20)
    models = MODELS[:2] + [Model("f/q", "fq", 3.0, 6.0, 100_000)]
    return Router(Registry(models), {"u": Task("u", 0.8, cascades=(C,))}, stats)


def _second(limiter, script, ledger=None):
    executor, provider, log = _executor(limiter, script, ledger=ledger, router=_second_router())
    decision = executor.router.select("u", cascades=True, prompt_tokens=SIZE)
    assert (decision.primary, decision.fallbacks) == ("f/q", (CID,))
    return executor, provider, log


def _refusing_f_q():
    limiter = _limiter({"f/q": {"rpm_limit": 1}})
    limiter.reserve("f/q", 0)
    return limiter


def test_a_cascade_that_fails_after_a_refused_entry_raises_all_models_failed():
    executor, provider, log = _second(_refusing_f_q(), {"f/c": _fail, "f/s": _fail, "f/q": _ok})
    with pytest.raises(AllModelsFailed) as failed:
        _call(executor, "u")
    assert [(a.model, a.outcome) for a in failed.value.attempts] == [("f/c", "error"), ("f/s", "error")]
    assert [r["throttle_moves"] for r in log.records] == [[{"entry": "f/q", "model": "f/q", "limit": "rpm_limit",
                                                           "batch": False}]] * 2
    assert [r["final"] for r in log.records] == [False, True]


def test_a_downgrade_refusal_of_the_last_entry_after_a_throttle_raises_budget_exceeded():
    # a downgrade budget of 0.001 refuses f/c's hold of 0.0014; f/q, refused by the limiter first, holds nothing
    ledger = BudgetLedger([Budget("d", 0.001, "downgrade")])
    executor, provider, _ = _second(_refusing_f_q(), {"f/c": _ok, "f/s": _ok, "f/q": _ok}, ledger)
    with pytest.raises(BudgetExceeded) as caught:
        _call(executor, "u")
    assert caught.value.model == "f/c" and provider.calls == []


def test_a_throttle_of_the_last_entry_after_a_downgrade_move_raises_rate_limited():
    # a downgrade budget of 0.002 refuses f/q's hold of 0.0042 and moves the call onto the cascade, whose cheap leg the
    # limiter refuses
    limiter = _limiter({"f/c": {"rpm_limit": 1}})
    limiter.reserve("f/c", 0)
    ledger = BudgetLedger([Budget("d", 0.002, "downgrade")])
    executor, provider, log = _second(limiter, {"f/c": _ok, "f/s": _ok, "f/q": _ok}, ledger)
    with pytest.raises(RateLimited) as caught:
        _call(executor, "u")
    assert caught.value.model == "f/c" and caught.value.attempts == ()
    assert caught.value.throttle_moves == (_move("f/c"),)
    assert provider.calls == []
    assert [(r["budget_event"], r["model"]) for r in log.records[:-1]] == [("refused", "f/q")]
    assert log.records[-1]["throttle_event"] == "refused"  # v1.814 (row BUDGET4b): the call's throttle record


# --- 7 v1.794: procedures stay refused, restated at v1.795 ----------------------------------------------------------

def test_procedures_run_under_a_limiter_with_or_without_signals():
    # restated at v1.795 (row BUDGET2c2b): procedures run under a limiter (tests/test_procedure_rate_limits.py); this
    # one has no counts, so no route holds it and each call routes as with no procedures
    proc = Procedure("poll", "v1", lambda call, item: ProcedureResult(output="ok"), max_model_calls=1,
                     max_tool_calls=0, model="f/c")
    limiter = _roomy()
    executor, provider, log = _executor(limiter)
    assert executor.call("t", MESSAGES, prompt_tokens=SIZE, procedures=[proc]).model == "f/p"
    assert executor.call("t", MESSAGES, prompt_tokens=SIZE, procedures=[proc],
                         signals={"sig": lambda text: False}).model == "f/c"
    assert [model for model, _ in provider.calls] == ["f/p", "f/c"]
    assert [limiter.counts(m.id)["requests"] for m in MODELS] == [1, 0, 1]


# --- 7 v1.794: unchanged without a limiter -----------------------------------------------------------------------------

def _run(limiter):
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    script = {"f/c": _ok, "f/s": _ok, "f/p": _ok}
    executor, provider, log = _executor(limiter, script, ledger=ledger)
    results = [_call(executor), _call(executor, escalate=True), _call(executor, "tb", escalate=True)]
    script["f/c"] = _fail
    results.append(_call(executor, "tb"))
    script["f/s"] = _fail
    results.append(_call(executor))
    return (json.dumps(log.records), [r.model for r in results], [m for m, _ in provider.calls],
            [json.dumps(r.decision.to_dict()) for r in results], ledger.spent_usd("w"))


def test_cascade_records_are_equal_with_no_limiter_and_with_one_that_refuses_nothing():
    without = _run(None)
    roomy = _roomy()
    assert _run(roomy) == without
    assert without[1] == ["f/c", "f/s", "f/s", "f/s", "f/p"]
    assert without[2] == ["f/c", "f/c", "f/s", "f/c", "f/s", "f/c", "f/s", "f/c", "f/s", "f/p"]
    assert "throttled" not in without[0]
    assert roomy.counts("f/c")["requests"] == 5 and roomy.counts("f/s")["requests"] == 4
    assert roomy.counts("f/p")["requests"] == 1
    assert roomy.counts("f/c")["batch_requests"] == roomy.counts("f/s")["batch_requests"] == 2


# --- 7 v1.794: the bound written once (review iter-685 nit 4) ----------------------------------------------------------

def test_the_bound_and_the_expected_output_are_each_written_once_in_the_executor():
    source = (ROOT / "model_routing" / "executor.py").read_text(encoding="utf-8")
    assert source.count('"expected_output_tokens", task.expected_output_tokens)') == 1
    # read estimate_prompt_tokens until v1.1144 (row EST1), from which the executor counts by _count_prompt_tokens
    assert source.count("_count_prompt_tokens(messages) if size is None else size[0]") == 1


# --- the spec, CHANGELOG and Status lines ------------------------------------------------------------------------------

def test_design_and_changelog_state_v1_794_and_the_status_line_no_longer_holds_it():
    # one further from the end from v1.818 (row BUDGET6), whose sub-bullet ends 7
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet ends 7
    # named test_design_changelog_and_status_state_v1_794 until row T90 (at v1.808, review iter-697 nit 9's siblings):
    # v1.794's clause left the Status line at v1.799 (row BUDGET2c3c), its CHANGELOG line staying
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    # from v1.795 (row BUDGET2c2b) v1.795's sub-bullet follows it, from v1.797 (row BUDGET2c3a) v1.797's, from
    # v1.798 (row BUDGET2c3b) v1.798's, from v1.799 (row BUDGET2c3c) v1.799's, from v1.800 (row T89) v1.800's, and
    # from v1.812 (row BUDGET3c) v1.812's, from v1.813 (row BUDGET4a) v1.813's, and from v1.814 (row BUDGET4b)
    # v1.814's ends 7
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # forty-one further from the end of 7 from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), whose
    # bullets
    # and sub-bullets end it
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    last = seven.rstrip("\n").split("\n")[-72]  # one further from the end of 7 from v1.873 (row BUDGET7a), whose sub-bullet follows v1.821's
    assert last.startswith("  - v1.794 a cascade under a rate limiter (row BUDGET2c2a, the first part of row "
                           "BUDGET2c2; "
                           "review iter-685 nits 2, 3, 4 and 7): ")
    for said in ("`.call` on an executor with a limiter takes `signals`",
                 "its cheap leg before the cheap call, and its strong leg only when the call is handed up, by a truthy "
                 "signal or a `ProviderError`, after the cheap leg's record and before the strong call",
                 "its `throttle_moves` object naming the cascade's ID as `entry` and the refused leg's model as "
                 "`model`",
                 "A strong leg refused after a hand-up keeps the cheap leg's attempt and its record, `escalated: true` "
                 "and `final: false`",
                 "a cascade pinned (v1.639) runs alone, so a refused leg of it raises",
                 "Each route entry tried clears the limiter's last refusal, as it clears a `downgrade` move (v1.596)",
                 "one entry meets at most one of the two refusals",
                 "`procedures` stay refused under a limiter (above, restated; row BUDGET2c2b)",
                 "Without a limiter every decision, record, budget record and exception keeps its v1.793 bytes",
                 "Tests (tests/test_cascade_rate_limits.py)"):
        assert last.count(said) == 1, said
    [refused] = [x for x in seven.split("\n") if x.startswith("  - Refused before any `select`, ID or call, ")]
    # restated at v1.795 (row BUDGET2c2b), which lifts the refusal of `procedures`
    assert refused.count("and `procedures` alone at v1.794 (`a rate_limiter cannot run with procedures in this "
                         "version`), and refuses neither from v1.795") == 1
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads
    # v1.794's clause came second from v1.795 (row BUDGET2c2b) and left the line at v1.799 (row BUDGET2c3c),
    # its CHANGELOG line staying
    assert status.count("(row BUDGET2c2b); v1.794, spec, code and tests: under a `rate_limiter`, `.call` takes "
                        "`signals`, ") == 0
    # v1.793's clause left the line at v1.798 (row BUDGET2c3b), v1.794's at v1.799, v1.795's at v1.800 (row T89)
    # and v1.796's at v1.801 (row DOC65), so v1.797's ended it
    assert status.count("(row BUDGET2c2a); v1.793, spec, code and tests: ") == 0
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and status.isascii()
    assert "(row BUDGET2b); earlier versions" not in status  # v1.789's clause dropped
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-409].startswith("- v1.794 (2026-12-04): spec, code and tests (7, row BUDGET2c, part BUDGET2c2a). "
                                    "Under a `rate_limiter`, `.call` takes `signals`: ")
    assert changelog[-409].endswith(" Without a limiter no route, decision, record, README transcript or evidence file "
                                  "changes.")
    assert len(changelog[-409].encode("utf-8")) <= 600 and changelog[-409].isascii()
    assert changelog[-410].startswith("- v1.793 (2026-12-04): ")
