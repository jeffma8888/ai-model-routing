"""DESIGN 7 v1.795 (row BUDGET2c2b, the second part of row BUDGET2c2): procedures under a rate limiter.

`.call` on an executor with a `rate_limiter` takes `procedures`. Each model call of a procedure entry's handle reserves
the procedure's model at that call's own bound (its messages' estimated prompt tokens plus the expected output) before
its hold and its provider call; a refused one makes no hold, call, attempt or record, appends a move naming the
procedure's ID as `entry`, and is raised into `fn` as the `RateLimited` itself. The handle counts it toward
`max_model_calls`, the closing record's `model_calls` does not, and the entry is never refused whole, so a procedure
tried last whose run fails raises `AllModelsFailed`. Committed ahead of the code (v1.795 red commit): every test that
passes `procedures` under a limiter fails on v1.794 with its `ValueError`.
"""

import json
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetExceeded, BudgetLedger, Completion, Executor, FakeProvider,
                           Model, Procedure, ProcedureResult, ProviderError, RateLimited, RateLimiter, Registry, Router,
                           Stats, Task)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MESSAGES = [{"role": "user", "content": "x"}]
SIZE = 1000  # every call below passes prompt_tokens=SIZE, so with the default 200 output tokens its own bound is 1,200
SMALL = [{"role": "user", "content": "y" * 400}]  # estimated at 100 tokens, so a handle call on it reserves 300
LARGE = [{"role": "user", "content": "z" * 800}]  # 200 tokens, so 400

# fiction prices, USD per 1M tokens; `cost_effective` routes (PID, f/b), (CODE_ID, f/b) or (CODE_ID, PID, f/b)
MODELS = [Model("f/m", "fm", 1.0, 2.0, 100_000), Model("f/b", "fb", 10.0, 30.0, 100_000)]
PID, CODE_ID = "proc:poll@v1+f/m", "proc:shape@v2"


class Log:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


def _router():
    stats = Stats()
    tasks = {"t": Task("t", 0.8), "tb": Task("tb", 0.8, batchable=True)}
    for name in tasks:
        stats.add(name, "f/b", 98, 100)
        stats.add(name, PID, 95, 100, cost_usd=0.02)
        stats.add(name, CODE_ID, 95, 100, cost_usd=0.0)
    return Router(Registry(MODELS), tasks, stats)


def _ok(messages):
    return Completion("ok", 1000, 200)


def _fail(messages):
    raise ProviderError("down")


def _executor(limiter, script=None, ledger=None):
    log, ids = Log(), iter(f"c{i}" for i in range(100))
    provider = FakeProvider(script or {"f/m": _ok, "f/b": _ok})
    executor = Executor(_router(), provider, monitor=log, clock=lambda: 0.0, now=lambda: "2026-12-04T00:00:00Z",
                        id_factory=lambda: next(ids), ledger=ledger, random=lambda: 0.0, rate_limiter=limiter)
    return executor, provider, log


def _limiter(limits):
    return RateLimiter(limits, batch_share=0.5, clock=lambda: 0.0)


def _roomy():
    return _limiter({m.id: {"rpm_limit": 100} for m in MODELS})


def _refusing():
    limiter = _limiter({"f/m": {"rpm_limit": 1}, "f/b": {"rpm_limit": 100}})
    limiter.reserve("f/m", 0)  # the window's one request, so every reservation of f/m is refused
    return limiter


def _proc(fn, max_model_calls=2):
    return Procedure("poll", "v1", fn, max_model_calls=max_model_calls, max_tool_calls=0, model="f/m")


def _two_calls(value, call):
    return ProcedureResult(call(SMALL) + call(LARGE))


def _code(value, call):
    return ProcedureResult("shaped in code")


CODE = Procedure("shape", "v2", _code, max_model_calls=0, max_tool_calls=0)


def _call(executor, task, procedures, **kwargs):
    return executor.call(task, MESSAGES, prompt_tokens=SIZE, procedures=procedures, **kwargs)


def _move(batch=False):
    return {"entry": PID, "model": "f/m", "limit": "rpm_limit", "batch": batch}


REFUSED = "RateLimited: 'f/m' would pass the rpm_limit: 1 used of 1.0 in the window"


# --- 7 v1.795: each model call reserves at its own bound --------------------------------------------------------------

def test_each_model_call_of_a_procedure_reserves_its_model_at_its_own_bound():
    limiter = _roomy()
    executor, provider, log = _executor(limiter)
    result = _call(executor, "tb", [_proc(_two_calls)])
    assert (result.model, result.text) == (PID, "okok")
    # 300 and 400, not the call's bound of 1,200 twice
    assert limiter.counts("f/m") == {"requests": 2, "tokens": 700, "batch_requests": 2, "batch_tokens": 700}
    assert _call(executor, "t", [_proc(_two_calls)]).model == PID
    assert limiter.counts("f/m") == {"requests": 4, "tokens": 1400, "batch_requests": 2, "batch_tokens": 700}
    assert limiter.counts("f/b")["requests"] == 0  # the closing attempt reserves nothing
    assert [model for model, _ in provider.calls] == ["f/m"] * 4
    assert all("throttled" not in record for record in log.records)


def test_a_procedure_with_no_model_reserves_nothing():
    limiter = _roomy()
    executor, provider, log = _executor(limiter)
    result = _call(executor, "t", [CODE])
    assert (result.model, result.text) == (CODE_ID, "shaped in code")
    assert limiter.counts("f/m")["requests"] == limiter.counts("f/b")["requests"] == 0
    assert provider.calls == [] and [r["model"] for r in log.records] == [CODE_ID]


# --- 7 v1.795: a refused model call is raised into fn -----------------------------------------------------------------

def test_a_refused_model_call_is_raised_into_fn_as_rate_limited_with_no_hold_call_or_record():
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    seen = []

    def catching(value, call):
        try:
            call(SMALL)
        except Exception as exc:  # noqa: BLE001 - the test reads what fn meets
            seen.append(exc)
            return ProcedureResult("handled")
        return ProcedureResult("called")

    limiter = _refusing()
    executor, provider, log = _executor(limiter, ledger=ledger)
    result = _call(executor, "t", [_proc(catching)])
    assert (result.model, result.text) == (PID, "handled")
    [exc] = seen
    assert type(exc) is RateLimited and not isinstance(exc, ProviderError)
    assert (exc.model, exc.limit, exc.batch, exc.used, exc.allowed) == ("f/m", "rpm_limit", False, 1, 1.0)
    assert (exc.attempts, exc.decision, exc.throttle_moves) == ((), None, ())
    assert provider.calls == [] and ledger.spent_usd("w") == 0.0 and ledger.held_usd("w") == 0.0
    [closing] = log.records  # no record of the refused call
    assert (closing["model"], closing["outcome"], closing["model_calls"]) == (PID, "ok", 0)
    assert closing["throttled"] is True and closing["throttle_moves"] == [_move()]
    assert limiter.counts("f/m")["requests"] == 1


def test_a_call_refused_after_an_admitted_one_is_named_on_the_later_records_only():
    def twice(value, call):
        first = call(SMALL)
        try:
            call(LARGE)
        except RateLimited:
            return ProcedureResult(first + " alone")
        return ProcedureResult("both")

    # a batch share of 0.5 of 2 requests admits the first call and refuses the second, a refusal by the share
    limiter = _limiter({"f/m": {"rpm_limit": 2}, "f/b": {"rpm_limit": 100}})
    executor, provider, log = _executor(limiter)
    result = _call(executor, "tb", [_proc(twice)])
    assert (result.model, result.text) == (PID, "ok alone")
    assert [(r["model"], r.get("throttle_moves")) for r in log.records] == [("f/m", None),
                                                                          (PID, [_move(batch=True)])]
    assert log.records[1]["model_calls"] == 1
    assert [model for model, _ in provider.calls] == ["f/m"]
    assert limiter.counts("f/m") == {"requests": 1, "tokens": 300, "batch_requests": 1, "batch_tokens": 300}


def test_a_caught_token_refusal_and_a_smaller_call_admitted_in_the_same_window():
    # review iter-688 must-fix 1: at one clock reading a tpm_limit of 600 admits SMALL (300), refuses LARGE (300 + 400
    # passes 600) and admits SMALL again (300 + 300), so a refusal does not hold for every later call of the window
    refused = []

    def shrinking(value, call):
        first = call(SMALL)
        try:
            call(LARGE)
        except RateLimited as exc:
            refused.append(exc)
            return ProcedureResult(first + call(SMALL))
        return ProcedureResult("both")

    limiter = _limiter({"f/m": {"tpm_limit": 600}, "f/b": {"rpm_limit": 100}})
    executor, provider, log = _executor(limiter)
    result = _call(executor, "t", [_proc(shrinking, max_model_calls=3)])
    assert (result.model, result.text) == (PID, "okok")
    [exc] = refused
    assert (exc.model, exc.limit, exc.batch, exc.used, exc.allowed) == ("f/m", "tpm_limit", False, 300, 600.0)
    move = {"entry": PID, "model": "f/m", "limit": "tpm_limit", "batch": False}
    assert [(r["model"], r.get("throttle_moves")) for r in log.records] == [("f/m", None), ("f/m", [move]),
                                                                          (PID, [move])]
    assert log.records[-1]["model_calls"] == 2 and log.records[-1]["throttled"] is True
    assert [model for model, _ in provider.calls] == ["f/m", "f/m"]
    assert limiter.counts("f/m") == {"requests": 2, "tokens": 600, "batch_requests": 0, "batch_tokens": 0}


def test_a_run_that_lets_the_refusal_out_ends_error_and_the_call_falls_back():
    limiter = _refusing()
    executor, provider, log = _executor(limiter)
    result = _call(executor, "t", [_proc(_two_calls)])
    assert result.model == "f/b"
    assert [(r["model"], r["outcome"], r["error"]) for r in log.records] == [(PID, "error", REFUSED),
                                                                             ("f/b", "ok", None)]
    assert [r["throttle_moves"] for r in log.records] == [[_move()]] * 2
    assert [model for model, _ in provider.calls] == ["f/b"]
    assert limiter.counts("f/b") == {"requests": 1, "tokens": SIZE + 200, "batch_requests": 0, "batch_tokens": 0}


def test_a_procedure_tried_last_whose_run_lets_the_refusal_out_raises_all_models_failed():
    executor, provider, log = _executor(_refusing())
    with pytest.raises(AllModelsFailed) as failed:
        _call(executor, "t", [_proc(_two_calls)], exclude_models=["f/b"])
    assert not isinstance(failed.value, RateLimited)
    assert [(a.model, a.outcome, a.error) for a in failed.value.attempts] == [(PID, "error", REFUSED)]
    assert provider.calls == [] and [r["throttle_moves"] for r in log.records] == [[_move()]]


def test_the_handle_counts_a_refused_call_toward_max_model_calls_and_model_calls_does_not():
    def retrying(value, call):
        for _ in range(3):
            try:
                return ProcedureResult(call(SMALL))
            except RateLimited:
                continue
        return ProcedureResult("never")

    executor, provider, log = _executor(_refusing())
    assert _call(executor, "t", [_proc(retrying, max_model_calls=2)]).model == "f/b"
    closing = log.records[0]
    assert (closing["model"], closing["outcome"]) == (PID, "error")
    assert closing["error"] == "ProcedureLimitError: proc:poll@v1+f/m: model call 3 is over max_model_calls 2"
    assert closing["model_calls"] == 0 and closing["throttle_moves"] == [_move(), _move()]
    assert [model for model, _ in provider.calls] == ["f/b"]


# --- 7 v1.795: a strict budget first, and with signals ----------------------------------------------------------------

def test_a_strict_budgets_refusal_of_a_procedure_entry_comes_before_any_reservation():
    limiter = _roomy()
    ledger = BudgetLedger([Budget("s", 1.0, "refuse", strict=True)])
    executor, provider, log = _executor(limiter, ledger=ledger)
    with pytest.raises(BudgetExceeded) as caught:
        _call(executor, "t", [_proc(_two_calls)])
    assert caught.value.model == PID
    assert limiter.counts("f/m")["requests"] == limiter.counts("f/b")["requests"] == 0
    assert provider.calls == []


def test_procedures_run_under_a_limiter_with_signals():
    limiter = _roomy()
    executor, provider, log = _executor(limiter)
    result = _call(executor, "t", [CODE, _proc(_two_calls)], signals={"sig": lambda text: False},
                   exclude_models=["f/b"])
    assert (result.model, result.text) == (CODE_ID, "shaped in code")
    executor, provider, log = _executor(_refusing())
    result = _call(executor, "t", [CODE, _proc(_two_calls)], signals={}, exclude_models=[CODE_ID])
    assert result.model == "f/b" and log.records[0]["throttle_moves"] == [_move()]


# --- 7 v1.795: unchanged without a limiter ----------------------------------------------------------------------------

def _run(limiter):
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    script = {"f/m": _ok, "f/b": _ok}
    executor, provider, log = _executor(limiter, script, ledger=ledger)
    results = [_call(executor, "t", [_proc(_two_calls)]), _call(executor, "tb", [_proc(_two_calls)]),
               _call(executor, "t", [CODE])]
    script["f/m"] = _fail  # a ProviderError raised into fn, which lets it out, so the call falls back to f/b
    results.append(_call(executor, "t", [_proc(_two_calls)]))
    return (json.dumps(log.records), [r.model for r in results], [m for m, _ in provider.calls],
            [json.dumps(r.decision.to_dict()) for r in results], ledger.spent_usd("w"))


def test_procedure_records_are_equal_with_no_limiter_and_with_one_that_refuses_nothing():
    without = _run(None)
    roomy = _roomy()
    assert _run(roomy) == without
    assert without[1] == [PID, PID, CODE_ID, "f/b"]
    assert without[2] == ["f/m", "f/m", "f/m", "f/m", "f/m", "f/b"]
    assert "throttled" not in without[0]
    assert roomy.counts("f/m") == {"requests": 5, "tokens": 1700, "batch_requests": 2, "batch_tokens": 700}
    assert roomy.counts("f/b") == {"requests": 1, "tokens": SIZE + 200, "batch_requests": 0, "batch_tokens": 0}


# --- 7 v1.795: the docstrings -----------------------------------------------------------------------------------------

def test_the_executor_and_call_docstrings_state_procedures_under_a_limiter():
    for doc in (Executor.__doc__, Executor.call.__doc__):
        assert "v1.795" in doc and "procedure's handle" in doc
    assert "raise ``ValueError`` under a limiter" not in Executor.call.__doc__


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------------

def test_design_and_changelog_state_v1_795_and_the_status_line_no_longer_holds_it():
    # one further from the end from v1.818 (row BUDGET6), whose sub-bullet ends 7
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet ends 7
    # named test_design_changelog_and_status_state_v1_795 until row T90 (at v1.808, review iter-697 nit 9's siblings):
    # v1.795's clause left the Status line at v1.800 (row T89), its CHANGELOG line staying
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    lines = seven.rstrip("\n").split("\n")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # forty-one further from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), one from v1.873 (row BUDGET7a); v1.797's (row BUDGET2c3a), v1.798's and v1.799's sub-bullets follow it, from v1.800
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    last = lines[-71]
    # (row T89) v1.800's, from v1.812 (row BUDGET3c) v1.812's, from v1.813 (row BUDGET4a) v1.813's, and from
    # v1.814 (row BUDGET4b) v1.814's ends 7
    assert last.startswith("  - v1.795 procedures under a rate limiter (row BUDGET2c2b, the second part of row "
                           "BUDGET2c2): ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-72].startswith("  - v1.794 a cascade under a rate limiter (row BUDGET2c2a, ")
    for said in ("`.call` on an executor with a limiter takes `procedures`",
                 "`rate_limiter.reserve(model, tokens, batch=task.batchable)`, before its hold and its provider call, "
                 "`tokens` that call's own bound",
                 "and not the call's prompt tokens, which size the call's messages and not the ones `fn` sends",
                 "appends a `throttle_moves` object naming the procedure's ID as `entry` and its model as `model`, and "
                 "is raised into `fn` as the `RateLimited` itself",
                 "a retry at the same bound is refused again until the window drops older reservations, while one "
                 "at a smaller bound may pass the `tpm_limit` that refused the larger (review iter-688 must-fix 1)",
                 "The handle counts a refused call toward `max_model_calls`",
                 "`model_calls` counts only the calls that reached the provider",
                 "The entry is never refused whole before its run",
                 "a procedure entry tried last whose run fails raises `AllModelsFailed`",
                 "a procedure with no model reserves nothing",
                 "A strict budget's refusal of a procedure entry (v1.597) still comes before any reservation",
                 "refuses neither `signals` nor `procedures` under a limiter (above, restated)",
                 "Without a limiter every decision, record, budget record and exception keeps its v1.794 bytes",
                 "Tests (tests/test_procedure_rate_limits.py)"):
        assert last.count(said) == 1, said
    assert len(last.encode("utf-8")) <= 6_000 and last.isascii()
    assert "refuses each call until its window moves" not in design  # review iter-688 must-fix 1
    [refused] = [x for x in lines if x.startswith("  - Refused before any `select`, ID or call, ")]
    assert refused.startswith("  - Refused before any `select`, ID or call, each `ValueError`: from v1.799 no call "
                              "method (row BUDGET2c3c). `.call_pair` and `.call_delegated` with a `harness` were "
                              "refused on an executor with a limiter from v1.792 to v1.798, ")  # restated at v1.799
    assert refused.count("and refuses neither from v1.795 (below, restated; row BUDGET2c2b)") == 1
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    # v1.795's clause led the line at v1.795, was second from v1.796 (row BUDGET2c2c) and left it at v1.800 (row T89),
    # its CHANGELOG line staying
    assert status.count("(row BUDGET2c2c); v1.795, spec, code and tests: under a `rate_limiter`, "
                        "`.call` takes `procedures`, ") == 0
    assert status.count("(row BUDGET2c2b); v1.794, spec, code and tests: ") == 0  # v1.794's left at v1.799
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and status.isascii()
    assert "(row T83); earlier versions" not in status  # v1.790's clause dropped
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-410].startswith("- v1.795 (2026-12-04): spec, code and tests (7, row BUDGET2c, part BUDGET2c2b). "
                                    "Under a `rate_limiter`, `.call` takes `procedures`: ")
    assert changelog[-410].endswith(" Without a limiter no route, decision, record, README transcript or evidence file "
                                  "changes.")
    assert len(changelog[-410].encode("utf-8")) <= 600 and changelog[-410].isascii()
    assert changelog[-411].startswith("- v1.794 (2026-12-04): ")
