"""DESIGN 7 v1.871 (row HEALTH2): a provider's HTTP 503 that names a retry time closes its model.

RFC 9110's Retry-After field reads a 503's Retry-After as how long the service is expected to be unavailable. Under a
`rate_limiter`, a `ProviderError` whose `status` is the int 503 and whose `retry_after` names a time closes the model
it called for that time, capped at `max_close_s`, as v1.812 closes on a 429; a 503 naming no time closes nothing,
where a 429's closes for `close_s`. A 429 and every other status are as at v1.812. Committed ahead of the code
(v1.871 red commit): on v1.870 a 503 closes nothing, so every test that expects a close fails.
"""

import inspect
import json
import re
from pathlib import Path

import pytest

from model_routing import (Cascade, Completion, Executor, FakeProvider, Model, Procedure, ProcedureResult,
                           ProviderError, RateLimited, RateLimiter, Registry, Router, Stats, Task)
from test_call_pair import FIRST, MESSAGES as PAIR_MESSAGES, SIDES, TS
from test_call_pair_budget import SECOND
from test_executor_rate_limit_close import (CLOSED, MESSAGES, Clock, Flaky, Log, _busy, _call, _called, _executor,
                                            _limiter, _ok, _router)
from test_select_pair import LEAVES, ROOTS, router as pair_router
from test_workflow_rate_limits import SCRIPT as STEP_SCRIPT, _executor as step_executor
from test_workflow_rate_limits import _run as run_workflow

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"


def _down(retry_after=None, status=503):
    return _busy(retry_after, status)


def _until(limiter, model="f/a"):
    """The end of ``model``'s close, or None when a reservation of it is admitted."""
    try:
        limiter.reserve(model, 0)
    except RateLimited as exc:
        assert exc.limit == "closed"
        return exc.until
    return None


# --- 7 v1.871: a 503 that names a time closes the model it called ---------------------------------------------------

def test_a_503_naming_30_s_moves_the_next_30_s_past_the_model_and_then_calls_it_again():
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": Flaky(30, 503), "f/b": _ok})
    first = _call(executor)
    assert (first.model, _called(provider)) == ("f/b", ["f/a", "f/b"])
    assert [a.outcome for a in first.attempts] == ["error", "ok"]
    assert first.attempts[0].error == "ProviderError: too many requests"
    assert "throttled" not in log.records[-1]  # the closing call's own records are as before
    clock.now = 29.9
    second = _call(executor)
    assert (second.model, _called(provider)) == ("f/b", ["f/a", "f/b", "f/b"])
    assert [a.model for a in second.attempts] == ["f/b"]
    assert log.records[-1]["throttled"] is True and log.records[-1]["throttle_moves"] == [CLOSED]
    clock.now = 30.0
    third = _call(executor)
    assert (third.model, _called(provider)) == ("f/a", ["f/a", "f/b", "f/b", "f/a"])
    assert "throttled" not in log.records[-1]


def test_the_503_close_ends_where_the_limiter_says():
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": _down(30), "f/b": _ok})
    clock.now = 5.0
    _call(executor)
    assert _until(limiter) == 35.0
    assert _until(limiter, "f/b") is None  # the fallback is not closed


@pytest.mark.parametrize("seconds, until", [(3600, 300.0), (300.5, 300.0), (299.5, 299.5)])
def test_a_503_naming_more_than_the_cap_is_capped(seconds, until):
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": _down(seconds), "f/b": _ok})
    _call(executor)
    assert _until(limiter) == until


def test_max_close_s_caps_a_503s_named_time():
    limiter, clock = _limiter(max_close_s=20)
    executor, provider, log = _executor(limiter, {"f/a": _down(30), "f/b": _ok})
    _call(executor)
    assert _until(limiter) == 20.0


@pytest.mark.parametrize("close_s", [60.0, 10])
def test_a_503_naming_no_time_closes_nothing(close_s):
    limiter, clock = _limiter(close_s=close_s)
    executor, provider, log = _executor(limiter, {"f/a": Flaky(None, 503), "f/b": _ok})
    _call(executor)
    assert _until(limiter) is None
    assert _call(executor).model == "f/a"
    assert _called(provider) == ["f/a", "f/b", "f/a"]
    assert "throttled" not in log.records[-1]


def test_a_503_naming_0_s_closes_nothing():
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": Flaky(0, 503), "f/b": _ok})
    _call(executor)
    assert _call(executor).model == "f/a"
    assert _called(provider) == ["f/a", "f/b", "f/a"]


def test_a_503_with_no_retry_after_attribute_closes_nothing():
    class NoRetry(ProviderError):
        def __init__(self):
            Exception.__init__(self, "unavailable")
            self.status = 503

    def run(messages):
        raise NoRetry()

    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": run, "f/b": _ok})
    _call(executor)
    assert _until(limiter) is None


@pytest.mark.parametrize("value", ["30", -1.0, float("nan"), float("inf"), True, 10 ** 400],
                         ids=["str", "negative", "nan", "inf", "bool", "huge-int"])
def test_a_503_whose_retry_after_its_own_check_refuses_closes_nothing(value):
    class Odd(ProviderError):
        def __init__(self):
            super().__init__("unavailable", 503)
            self.retry_after = value  # set after construction, past ProviderError's check

    def run(messages):
        raise Odd()

    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": run, "f/b": _ok})
    _call(executor)
    assert _until(limiter) is None


@pytest.mark.parametrize("status", [500, 502, 504, 503.0, "503", None],
                         ids=["500", "502", "504", "float-equal", "str", "none"])
def test_any_other_status_naming_30_s_closes_nothing(status):
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": Flaky(30, status), "f/b": _ok})
    _call(executor)
    assert _call(executor).model == "f/a"
    assert _called(provider) == ["f/a", "f/b", "f/a"]
    assert "throttled" not in log.records[-1]


def test_a_429_naming_no_time_still_closes_for_close_s():
    limiter, clock = _limiter(close_s=10)
    executor, provider, log = _executor(limiter, {"f/a": _busy(None), "f/b": _ok})
    _call(executor)
    assert _until(limiter) == 10.0


def test_a_503_without_a_limiter_closes_nothing():
    executor, provider, log = _executor(None, {"f/a": Flaky(30, 503), "f/b": _ok})
    _call(executor)
    assert _call(executor).model == "f/a"
    assert _called(provider) == ["f/a", "f/b", "f/a"]


def test_the_503_calls_records_and_result_are_equal_with_no_limiter_and_with_one():
    runs = []
    for limiter in (None, _limiter()[0]):
        executor, provider, log = _executor(limiter, {"f/a": _down(30), "f/b": _ok})
        result = _call(executor)
        runs.append((json.dumps(log.records, sort_keys=False), result.text, result.model, result.attempts))
    assert runs[0] == runs[1]


# --- every call path that calls the provider ------------------------------------------------------------------------

def _cascade_router():
    cascade = Cascade("f/c", "f/s", "sig")
    models = [Model("f/c", "fc", 1.0, 2.0, 100_000), Model("f/s", "fs", 10.0, 30.0, 100_000),
              Model("f/p", "fp", 8.0, 24.0, 100_000)]
    stats = Stats()
    stats.add("t", "f/c", 60, 100)
    stats.add("t", "f/s", 98, 100)
    stats.add("t", "f/p", 90, 100)
    stats.add("t", cascade.id, 95, 100, escalated=20)
    return Router(Registry(models), {"t": Task("t", 0.8, cascades=(cascade,))}, stats), cascade.id


def test_a_cascades_cheap_leg_503_closes_the_cheap_model():
    router, cid = _cascade_router()
    limiter = RateLimiter({}, clock=Clock())
    executor, provider, log = _executor(limiter, {"f/c": _down(30), "f/s": _ok, "f/p": _ok}, router)
    signals = {"sig": lambda text: False}
    assert _call(executor, "t", signals=signals).model == "f/s"  # the 503 hands the call up, as before
    second = _call(executor, "t", signals=signals)
    assert (second.model, _called(provider)[2:]) == ("f/p", ["f/p"])
    assert log.records[-1]["throttle_moves"] == [{"entry": cid, "model": "f/c", "limit": "closed", "batch": False}]


def test_a_procedures_503_closes_its_model_and_its_retry_is_refused_into_fn():
    pid = "proc:poll@v1+f/m"
    models = [Model("f/m", "fm", 1.0, 2.0, 100_000), Model("f/b", "fb", 10.0, 30.0, 100_000)]
    stats = Stats()
    stats.add("t", "f/b", 98, 100)
    stats.add("t", pid, 95, 100, cost_usd=0.02)
    router = Router(Registry(models), {"t": Task("t", 0.8)}, stats)
    seen = []

    def fn(value, call):
        for _ in range(2):
            try:
                return ProcedureResult(call(value))
            except (ProviderError, RateLimited) as exc:
                seen.append(type(exc).__name__)
        return ProcedureResult("gave up")

    proc = Procedure("poll", "v1", fn, max_model_calls=2, max_tool_calls=0, model="f/m")
    limiter = RateLimiter({}, clock=Clock())
    executor, provider, log = _executor(limiter, {"f/m": _down(30), "f/b": _ok}, router)
    result = _call(executor, "t", procedures=[proc])
    assert (seen, _called(provider), result.text) == (["ProviderError", "RateLimited"], ["f/m"], "gave up")


def test_a_shadows_503_closes_the_shadow_model():
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": _ok, "f/b": _down(30)})
    assert _call(executor, "s").model == "f/a"
    assert _called(provider) == ["f/a", "f/b"]  # the routed call, then its shadow on f/b
    assert _until(limiter, "f/b") == 30.0
    _call(executor, "s")
    assert _called(provider) == ["f/a", "f/b", "f/a"]  # the next shadow is shed


def test_a_hand_offs_503_closes_its_entry():
    limiter, clock = _limiter()
    executor, provider, log = _executor(limiter, {"f/a": Flaky(30, 503), "f/b": _ok})

    def hand_off():
        decision = executor.router.decide_delegation("o", "f/b", "cost_effective", context_tokens=5000,
                                                     brief_tokens=100, result_tokens=20)
        assert (decision.route.primary, decision.route.fallbacks) == ("f/a", ("f/b",))
        return executor.call_delegated(decision, MESSAGES)

    assert hand_off().model == "f/b"
    assert hand_off().model == "f/b"
    assert _called(provider) == ["f/a", "f/b", "f/b"]
    assert log.records[-1]["throttle_moves"] == [CLOSED]


def test_a_workflow_steps_503_closes_its_model():
    limiter = RateLimiter({}, clock=Clock())
    executor, provider, log = step_executor(limiter, {"f/small": STEP_SCRIPT["f/small"], "f/large": _down(30)})
    run_workflow(executor)
    assert _called(provider).count("f/large") == 1
    assert _until(limiter, "f/large") == 30.0
    before = len(provider.calls)
    run_workflow(executor)
    assert "f/large" not in _called(provider)[before:]
    assert {"entry": "f/large", "model": "f/large", "limit": "closed", "batch": False} in \
        log.records[-1]["throttle_moves"]


def test_a_pairs_harness_503_closes_nothing():
    limiter = RateLimiter({model: {"rpm_limit": 100} for model in ROOTS + LEAVES}, clock=Clock())
    calls = []

    def harness(root, leaf, messages):
        calls.append(f"{root}+{leaf}")
        if f"{root}+{leaf}" == FIRST and len(calls) == 1:
            raise ProviderError("unavailable", 503, retry_after=30)
        return {"text": "answer", **SIDES}

    ids = iter(f"call-{i}" for i in range(10))
    executor = Executor(pair_router(), FakeProvider({}), clock=lambda: 0.0, now=lambda: TS,
                        id_factory=lambda: next(ids), rate_limiter=limiter)
    assert executor.call_pair("t", ROOTS, LEAVES, PAIR_MESSAGES, harness).model == SECOND
    assert executor.call_pair("t", ROOTS, LEAVES, PAIR_MESSAGES, harness).model == FIRST
    assert calls == [FIRST, SECOND, FIRST]
    root, leaf = FIRST.split("+")
    assert (_until(limiter, root), _until(limiter, leaf)) == (None, None)


# --- with the health rule (7 v1.836) --------------------------------------------------------------------------------

def test_under_a_health_rule_a_503_is_skipped_while_open_then_refused_by_the_close():
    clock = Clock()  # one clock for the executor and the limiter
    limiter = RateLimiter({"f/a": {"rpm_limit": 100}, "f/b": {"rpm_limit": 100}}, clock=clock)
    log, ids = Log(), iter(f"c{i}" for i in range(10))
    provider = FakeProvider({"f/a": Flaky(30, 503), "f/b": _ok})
    executor = Executor(_router(), provider, monitor=log, clock=clock, now=lambda: "2026-12-09T00:00:00Z",
                        id_factory=lambda: next(ids), random=lambda: 0.0, rate_limiter=limiter,
                        open_after_errors=1, open_for_s=10)
    assert _call(executor).model == "f/b"  # at 0 s the 503 opens f/a until 10 s and closes it until 30 s
    clock.now = 5.0
    assert _call(executor).model == "f/b"
    assert log.records[-1]["health_moves"] == [{"entry": "f/a", "model": "f/a", "until": 10.0}]
    assert "throttled" not in log.records[-1]  # skipped before any reservation
    clock.now = 20.0
    assert _call(executor).model == "f/b"
    assert log.records[-1]["throttle_moves"] == [CLOSED] and "health_moves" not in log.records[-1]
    clock.now = 30.0
    assert _call(executor).model == "f/a"
    assert _called(provider) == ["f/a", "f/b", "f/b", "f/b", "f/a"]


# --- the docstrings and the spec ------------------------------------------------------------------------------------

def test_the_docstrings_name_the_503_close():
    executor_doc = " ".join(inspect.getdoc(Executor).split())
    call_doc = " ".join(inspect.getdoc(Executor.call).split())
    assert executor_doc.count("closes nothing (DESIGN 7 v1.812). From v1.871 a 503 whose ``retry_after`` names a "
                              "time closes its model the same way for that time, and one naming none closes nothing "
                              "(DESIGN 7 v1.871).") == 1
    # "for that time capped at ``max_close_s``" until v1.874 (row T126, review iter-785 nit 3)
    assert call_doc.count("(DESIGN 7 v1.812). A 503 closes it only when its ``retry_after`` names a time, for that "
                          "time, a :class:`RateLimiter` capping it at its ``max_close_s`` (DESIGN 7 v1.871).") == 1


def _seven():
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")].split("\n")


def test_design_7_states_v1_871_after_v1_812():
    lines = _seven()
    at = [i for i, line in enumerate(lines) if line.startswith("  - v1.871 ")]
    assert len(at) == 1
    bullet = lines[at[0]]
    assert bullet.startswith("  - v1.871 a 503 that names a time closes its model (row HEALTH2; RFC 9110's "
                             "Retry-After field, https://www.rfc-editor.org/rfc/rfc9110#field.retry-after: ")
    assert lines[at[0] - 1].startswith("  - v1.812 a 429 closes its model (row BUDGET3, part BUDGET3c, ")
    assert lines[at[0] + 1].startswith("  - v1.813 a refused call's ID (row BUDGET4, part BUDGET4a): ")
    assert bullet.isascii() and len(bullet.encode("utf-8")) <= 6_000
    for words in ("\"When sent with a 503 (Service Unavailable) response, Retry-After indicates how long the service "
                  "is expected to be unavailable to the client\"",
                  "a `ProviderError` whose `status` is the int 503, from any provider call v1.812 names",
                  "`rate_limiter.close(model, seconds)` with `seconds` that `retry_after`, capped at `max_close_s`",
                  "before the ledger settles the hold and before any record",
                  "A 503 whose `retry_after` is None, absent or refused by `ProviderError`'s own check closes "
                  "nothing, where a 429's closes for `close_s`",
                  "A 503 naming 0 seconds closes nothing (4.6 v1.811)",
                  "A 429 keeps every v1.812 decision, record and exception",
                  "the float `503.0` and the str `\"503\"`, closes nothing",
                  "while both hold the model a call's move is the health skip",
                  "A pair's harness error closes nothing",
                  "names the 503 close beside the 429's from v1.872 (5.2, row DOC76)",  # restated by v1.872
                  "Tests (tests/test_executor_503_close.py): "):
        assert bullet.count(words) == 1, words


def test_changelog_holds_v1_871():
    # named test_changelog_ends_with_v1_871 until v1.872 (row DOC76), whose line follows it
    lines = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    line = [x for x in lines if x.startswith("- v1.871 (")]
    assert line == [lines[-5]]  # from v1.875 (row BUDGET7b), whose line follows v1.874's
    assert line[0].startswith("- v1.871 (2026-12-09): spec, code and tests (7, row HEALTH2). Under a `rate_limiter`, "
                              "a `ProviderError` whose `status` is the int 503 and whose `retry_after` names a time "
                              "closes the model it called for that time, capped at `max_close_s`, as v1.812 closes "
                              "on a 429")
    assert line[0].endswith("; a 503 naming no time closes nothing, and a 429 and every other status are as at "
                            "v1.812.")
    assert line[0].isascii() and len(line[0].encode("utf-8")) <= 600


def test_the_status_line_ends_with_v1_871():
    # named test_the_status_line_holds_v1_871_fourth until v1.875 (row BUDGET7b), whose clause pushed v1.870's off
    # named test_the_status_line_leads_with_v1_871 until v1.872 (row DOC76), whose clause leads, then
    # test_the_status_line_holds_v1_871_second until v1.874 (row T126), behind v1.874's, v1.873's and v1.872's
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.875, 2026-12-09 (v1.875, ")
    assert status.count("; v1.871, spec, code and tests: a 503 that names a retry time closes its model in the rate "
                        "limiter as a 429 does, and one naming none closes nothing (row HEALTH2); earlier versions "
                        "are in CHANGELOG.md)") == 1
    leads = re.findall(r"(?:^Status: v1[.]875, 2026-12-09 [(]|; )(v1[.][0-9]+), (?:spec|docs|CI|tests)", status)
    assert leads == ["v1.875", "v1.874", "v1.873", "v1.872", "v1.871"]
    assert status.endswith("(row HEALTH2); earlier versions are in CHANGELOG.md)") and status.isascii()
