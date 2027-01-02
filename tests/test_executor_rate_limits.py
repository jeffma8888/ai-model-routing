"""DESIGN 7 and 8.1 v1.792 (row BUDGET2c1, the first part of row BUDGET2c): a rate limiter on `.call`.

`Executor` gains a last keyword-only `rate_limiter=None`. With a `RateLimiter`, each attempt of a plain route entry of
`.call` reserves its model at the call's prompt tokens plus the task's expected output tokens, batch when the task is
`batchable`, before the ledger's hold and the provider call; a refused entry makes no hold, no call and no attempt and
moves the call to the next entry, every later attempt record carrying `throttled` and `throttle_moves`, and the last
entry refused raises its `RateLimited` with `.attempts` and `.decision`. A shadow reserves as batch and is shed when
refused. `signals`, `procedures`, `.call_pair`, `.call_delegated` and `call_workflow` are refused under a limiter in
this version. Without a limiter every record keeps its bytes. Committed ahead of the code (v1.792 red commit): every
test that builds an executor with `rate_limiter` fails on v1.791 with a `TypeError`.
"""

import inspect
import json
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetExceeded, BudgetLedger, Completion, Executor, FakeProvider,
                           Model, ProviderError, RateLimited, RateLimiter, Registry, Router,
                           Stats, Task, estimate_prompt_tokens)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MESSAGES = [{"role": "user", "content": "x"}]
SIZE = 1000  # every call below passes prompt_tokens=SIZE, so with the default 200 output tokens its bound is 1,200
BOUND = SIZE + 200

# fiction prices, USD per 1M tokens: f/a is the cheaper of two models that both clear, so it routes first and f/b falls back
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
    tasks = {"o": Task("o", 0.8), "b": Task("b", 0.8, batchable=True),
             "s": Task("s", 0.8, shadow_rate=1.0, shadow_route="f/b")}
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
    provider = FakeProvider(script or {"f/a": _ok, "f/b": _ok})
    executor = Executor(_router(), provider, monitor=log, clock=lambda: 0.0, now=lambda: "2026-12-04T00:00:00Z",
                        id_factory=lambda: next(ids), ledger=ledger, random=lambda: 0.0, rate_limiter=limiter)
    return executor, provider, log


def _limiter(limits, batch_share=0.5, now=None):
    now = [0.0] if now is None else now
    return RateLimiter(limits, batch_share=batch_share, clock=lambda: now[0])


def _call(executor, task="o", **kwargs):
    return executor.call(task, MESSAGES, prompt_tokens=SIZE, **kwargs)


# --- 7 v1.792: the parameter -------------------------------------------------------------------------------------------

def test_rate_limiter_is_a_keyword_only_parameter_after_max_sessions_none_by_default_and_checked():
    # named test_rate_limiter_is_the_last_keyword_only_parameter_none_by_default_and_checked until v1.836 (row
    # HEALTH1a), whose open_after_errors and open_for_s follow it
    params = inspect.signature(Executor.__init__).parameters
    assert list(params)[-4:] == ["max_sessions", "rate_limiter", "open_after_errors", "open_for_s"]
    assert params["rate_limiter"].kind is inspect.Parameter.KEYWORD_ONLY
    assert params["rate_limiter"].default is None
    assert Executor(_router(), FakeProvider({})).rate_limiter is None
    for bad, name in (({}, "dict"), ("x", "str"), (RateLimiter, "type"), (BudgetLedger(), "BudgetLedger")):
        with pytest.raises(ValueError) as caught:
            Executor(_router(), FakeProvider({}), rate_limiter=bad)
        # from v1.873 (row BUDGET7a), whose check takes any object with callable reserve, reserve_all and close
        assert str(caught.value) == ("rate_limiter must be None, a RateLimiter or an object with callable reserve, "
                                     f"reserve_all and close, got {name}")


# --- 7 v1.792: batch work takes its share, online work the rest --------------------------------------------------------

def test_batch_calls_take_their_share_and_online_calls_the_rest_of_the_limit():
    now = [0.0]
    limiter = _limiter({"f/a": {"rpm_limit": 4}}, now=now)
    executor, provider, log = _executor(limiter)
    assert [_call(executor, "b").model for _ in range(3)] == ["f/a", "f/a", "f/b"]
    assert limiter.counts("f/a") == {"requests": 2, "tokens": 2 * BOUND, "batch_requests": 2,
                                     "batch_tokens": 2 * BOUND}
    batch_move = {"entry": "f/a", "model": "f/a", "limit": "rpm_limit", "batch": True}
    assert ["throttled" in r for r in log.records] == [False, False, True]
    third = log.records[2]
    assert (third["model"], third["outcome"], third["final"], third["attempt"]) == ("f/b", "ok", True, 0)
    assert third["throttled"] is True and third["throttle_moves"] == [batch_move]
    keys = list(third)
    assert keys.index("throttle_moves") == keys.index("throttled") + 1
    assert keys.index("prompt_tokens") == keys.index("throttle_moves") + 1
    # online work is never throttled by the batch share: it takes the two requests left of the limit, then moves
    assert [_call(executor, "o").model for _ in range(3)] == ["f/a", "f/a", "f/b"]
    assert log.records[-1]["throttle_moves"] == [{"entry": "f/a", "model": "f/a", "limit": "rpm_limit",
                                                  "batch": False}]
    assert limiter.counts("f/a")["requests"] == 4
    now[0] = 60.0  # the window has passed: f/a admits again
    assert _call(executor, "b").model == "f/a" and "throttled" not in log.records[-1]
    assert [model for model, _ in provider.calls] == ["f/a", "f/a", "f/b", "f/a", "f/a", "f/b", "f/a"]


def test_the_bound_is_the_prompt_tokens_plus_the_expected_output_given_or_estimated():
    limiter = _limiter({"f/a": {"tpm_limit": 2 * BOUND}})
    executor, _, log = _executor(limiter)
    assert [_call(executor).model for _ in range(3)] == ["f/a", "f/a", "f/b"]
    assert log.records[-1]["throttle_moves"] == [{"entry": "f/a", "model": "f/a", "limit": "tpm_limit",
                                                  "batch": False}]
    estimating = _limiter({"f/a": {"tpm_limit": 10 ** 6}})
    executor, _, _ = _executor(estimating)
    executor.call("o", MESSAGES)
    assert estimating.counts("f/a")["tokens"] == estimate_prompt_tokens(MESSAGES) + 200


# --- 7 v1.792: the last refused raises ---------------------------------------------------------------------------------

def test_a_call_whose_every_entry_is_refused_raises_rate_limited_with_no_attempt_and_no_provider_call():
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/b": {"rpm_limit": 1}}, batch_share=0)
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    executor, provider, log = _executor(limiter, ledger=ledger)
    with pytest.raises(RateLimited) as caught:
        _call(executor, "b")
    assert (caught.value.model, caught.value.limit, caught.value.batch) == ("f/b", "rpm_limit", True)
    assert caught.value.attempts == ()
    assert (caught.value.decision.primary, caught.value.decision.fallbacks) == ("f/a", ("f/b",))
    # v1.814 (row BUDGET4b): its throttle record alone
    assert provider.calls == [] and [r["throttle_event"] for r in log.records] == ["refused"]
    assert ledger.spent_usd("w") == 0.0 and ledger.held_usd("w") == 0.0


def test_a_refusal_after_an_error_raises_it_and_an_error_after_a_refusal_raises_all_models_failed():
    limiter = _limiter({"f/b": {"rpm_limit": 1}})
    limiter.reserve("f/b", 0)
    executor, provider, log = _executor(limiter, {"f/a": _fail, "f/b": _ok})
    with pytest.raises(RateLimited) as caught:
        _call(executor)
    assert [(a.model, a.outcome) for a in caught.value.attempts] == [("f/a", "error")]
    assert [(r["model"], r["final"]) for r in log.records[:-1]] == [("f/a", False)]
    assert log.records[-1]["throttle_event"] == "refused"  # v1.814 (row BUDGET4b): the call's throttle record
    assert [model for model, _ in provider.calls] == ["f/a"]

    limiter = _limiter({"f/a": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    executor, provider, log = _executor(limiter, {"f/a": _ok, "f/b": _fail})
    with pytest.raises(AllModelsFailed) as failed:
        _call(executor)
    assert [(a.model, a.outcome) for a in failed.value.attempts] == [("f/b", "error")]
    [record] = log.records
    assert (record["model"], record["final"], record["throttled"]) == ("f/b", True, True)
    assert record["throttle_moves"] == [{"entry": "f/a", "model": "f/a", "limit": "rpm_limit", "batch": False}]


def test_a_refused_entry_holds_nothing_on_the_ledger():
    limiter = _limiter({"f/a": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    executor, provider, _ = _executor(limiter, ledger=ledger)
    result = _call(executor)
    assert result.model == "f/b" and [a.cost_usd for a in result.attempts] == [B_COST]
    assert ledger.spent_usd("w") == B_COST and ledger.held_usd("w") == 0.0
    assert [model for model, _ in provider.calls] == ["f/b"]


def test_a_reservation_the_ledger_then_refuses_stays_in_its_window():
    # review iter-685 should-fix 3: the limiter reserves before the ledger's hold and has no release
    limiter = _limiter({"f/a": {"rpm_limit": 100}})
    ledger = BudgetLedger([Budget("none", 1e-9, "refuse")])
    executor, provider, _ = _executor(limiter, ledger=ledger)
    with pytest.raises(BudgetExceeded) as caught:
        _call(executor)
    assert caught.value.model == "f/a" and provider.calls == []
    assert limiter.counts("f/a") == {"requests": 1, "tokens": BOUND, "batch_requests": 0, "batch_tokens": 0}


def test_a_throttle_after_a_downgrade_move_ends_the_move_as_a_provider_error_does():
    # review iter-685 should-fix 1: g/p and g/f clear the bar, g/w is a fallback under it; under cost_blind they route
    # in that order, and a downgrade budget of 0.001 refuses g/p's hold (0.02) and g/f's (0.01) but not g/w's (0.0002)
    models = [Model("g/p", "gp", 10.0, 50.0, 100_000), Model("g/f", "gf", 5.0, 25.0, 100_000),
              Model("g/w", "gw", 0.1, 0.5, 100_000)]
    stats = Stats()
    for model, wins in (("g/p", 98), ("g/f", 95), ("g/w", 60)):
        stats.add("m", model, wins, 100)
    router = Router(Registry(models), {"m": Task("m", 0.8, fallback_below_bar=True)}, stats)

    def run(limiter):
        log = Log()
        provider = FakeProvider({m.id: _ok for m in models})
        executor = Executor(router, provider, monitor=log, ledger=BudgetLedger([Budget("d", 0.001, "downgrade")]),
                            rate_limiter=limiter)
        return executor.call("m", MESSAGES, flavor="cost_blind", prompt_tokens=SIZE), log, provider

    with pytest.raises(BudgetExceeded) as caught:  # the ledger alone: the move never lands under the bar
        run(None)
    assert caught.value.model == "g/f"
    limiter = _limiter({"g/f": {"rpm_limit": 1}})
    limiter.reserve("g/f", 0)
    result, log, provider = run(limiter)
    assert result.model == "g/w" and [m for m, _ in provider.calls] == ["g/w"]
    record = log.records[-1]
    assert (record["model"], record["below_bar_fallback"]) == ("g/w", True)
    assert record["budget_moves"] == [{"entry": "g/p", "model": "g/p", "budget": "d"}]
    assert record["throttle_moves"] == [{"entry": "g/f", "model": "g/f", "limit": "rpm_limit", "batch": False}]


# --- 7 v1.792: shadows reserve as batch and are shed -------------------------------------------------------------------

def test_a_shadow_reserves_as_batch_and_is_shed_when_refused():
    limiter = _limiter({"f/b": {"rpm_limit": 2}})  # a batch share of one request
    executor, provider, log = _executor(limiter)
    assert _call(executor, "s").model == "f/a"
    assert [(r["model"], r["shadow"]) for r in log.records] == [("f/a", False), ("f/b", True)]
    assert limiter.counts("f/b") == {"requests": 1, "tokens": BOUND, "batch_requests": 1, "batch_tokens": BOUND}
    assert _call(executor, "s").model == "f/a"  # its shadow is refused by the batch share: shed, with no record
    assert [(r["model"], r["shadow"]) for r in log.records[2:]] == [("f/a", False)]
    assert [model for model, _ in provider.calls] == ["f/a", "f/b", "f/a"]
    assert limiter.counts("f/b")["requests"] == 1
    assert _call(executor, "o", exclude_models=["f/a"]).model == "f/b"  # online work keeps the rest of the limit


# --- 7 v1.792: refused before any call ---------------------------------------------------------------------------------

def test_no_other_call_method_is_refused_under_a_limiter_from_v1_799():
    # named test_the_other_call_methods_are_refused_under_a_limiter_before_any_call until v1.799 (row BUDGET2c3c);
    # restated at v1.794 (row BUDGET2c2a), when `signals` ran under a limiter (tests/test_cascade_rate_limits.py), and
    # at v1.795 (row BUDGET2c2b), when `procedures` did (tests/test_procedure_rate_limits.py): `.call` refuses neither;
    # and at v1.797 (row BUDGET2c3a), when `.call_delegated` ran a decision given no harness
    # (tests/test_delegated_rate_limits.py): with a harness it is refused under its own name; and at v1.798 (row
    # BUDGET2c3b), when `.call_workflow` ran (tests/test_workflow_rate_limits.py); and at v1.799 (row BUDGET2c3c),
    # when `.call_pair` and `.call_delegated` with a harness ran (tests/test_pair_rate_limits.py): none is refused,
    # so `.call_pair` meets its own first check
    executor, provider, log = _executor(_limiter({"f/a": {"rpm_limit": 1}}))
    assert not hasattr(executor, "_unlimited")
    with pytest.raises(ValueError, match="harness must be a callable, got str"):
        executor.call_pair("o", ["f/a"], ["f/b"], MESSAGES, "not callable")
    assert provider.calls == [] and log.records == []
    assert executor.rate_limiter.counts("f/a")["requests"] == 0


# --- 7 v1.792: unchanged without a limiter -----------------------------------------------------------------------------

def _run(limiter, script):
    ledger = BudgetLedger([Budget("w", 1.0, "warn")])
    executor, provider, log = _executor(limiter, dict(script), ledger=ledger)
    results = [_call(executor, task) for task in ("o", "b", "s")]
    executor.call("o", MESSAGES)
    return (json.dumps(log.records), [r.model for r in results], [m for m, _ in provider.calls],
            [json.dumps(r.decision.to_dict()) for r in results], ledger.spent_usd("w"))


def _roomy():
    return _limiter({"f/a": {"rpm_limit": 100, "tpm_limit": 10 ** 6}, "f/b": {"rpm_limit": 100}})


def test_the_records_of_a_call_with_no_limiter_and_with_one_that_refuses_nothing_are_equal():
    without = _run(None, {"f/a": _fail, "f/b": _ok})
    roomy = _roomy()
    assert _run(roomy, {"f/a": _fail, "f/b": _ok}) == without
    assert "throttled" not in without[0] and without[2] == ["f/a", "f/b", "f/a", "f/b", "f/a", "f/b", "f/a", "f/b"]
    # each model once per call; a batch request only for the batchable call, task "s" answering on its shadow route
    assert roomy.counts("f/a")["requests"] == roomy.counts("f/b")["requests"] == 4
    assert roomy.counts("f/a")["batch_requests"] == roomy.counts("f/b")["batch_requests"] == 1


def test_the_records_with_a_shadow_sent_are_equal_with_no_limiter_and_with_one_that_refuses_nothing():
    # review iter-685 should-fix 2: f/a answers each call, so task "s" sends its shadow on f/b
    without = _run(None, {"f/a": _ok, "f/b": _ok})
    roomy = _roomy()
    assert _run(roomy, {"f/a": _ok, "f/b": _ok}) == without
    assert without[2] == ["f/a", "f/a", "f/a", "f/b", "f/a"]
    assert [json.loads(without[0])[i]["shadow"] for i in (2, 3)] == [False, True]
    assert roomy.counts("f/a") == {"requests": 4, "tokens": 3 * BOUND + estimate_prompt_tokens(MESSAGES) + 200,
                                   "batch_requests": 1, "batch_tokens": BOUND}
    assert roomy.counts("f/b") == {"requests": 1, "tokens": BOUND, "batch_requests": 1, "batch_tokens": BOUND}


# --- the spec, CHANGELOG and Status lines ------------------------------------------------------------------------------

def test_design_and_changelog_state_v1_792_and_the_status_line_no_longer_holds_it():
    # one further from the end from v1.820 (row DOC67), whose CHANGELOG line ends the file
    # one further from the end from v1.819 (row T99), whose CHANGELOG line ends the file
    # one further from the end from v1.818 (row BUDGET6), whose sub-bullet and CHANGELOG line ends 7 and the file
    # one further from the end from v1.817 (row T97), whose CHANGELOG line ends the file
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet and CHANGELOG line ends 7 and the file
    # named test_design_changelog_and_status_state_v1_792 until row T90 (at v1.808, review iter-697 nit 9's siblings):
    # v1.792's clause left the Status line at v1.797 (row BUDGET2c3a), its CHANGELOG line staying
    # from v1.793 (row T86) its seventh sub-bullet is v1.793's, from v1.794 (row BUDGET2c2a) its eighth v1.794's, and
    # from v1.795 (row BUDGET2c2b) its ninth v1.795's, from v1.797 (row BUDGET2c3a) its tenth v1.797's, and from
    # v1.798 (row BUDGET2c3b) its eleventh, v1.798's, ends 7; its Status clause left the line at v1.797 and its
    # CHANGELOG line is seventh from last, eighth from v1.799 (row BUDGET2c3c); from v1.800 (row T89) its thirteenth,
    # v1.800's, ends 7 and its CHANGELOG line is ninth from last; from v1.812 (row BUDGET3c) its fourteenth,
    # v1.812's, ends 7, from v1.813 (row BUDGET4a) its fifteenth, v1.813's, and from v1.814 (row BUDGET4b) its
    # sixteenth, v1.814's
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    lines = seven.rstrip("\n").split("\n")
    [head] = [x for x in lines if x.startswith("- v1.792 a rate limiter on `.call` (row BUDGET2c1, ")]
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # one further from the end of 7 from v1.871 (row HEALTH2), whose sub-bullet follows v1.812's
    # one further from the end of 7 from v1.873 (row BUDGET7a), whose sub-bullet follows v1.821's
    # forty-one further from the end of 7 from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), whose
    # bullets
    # and sub-bullets end it
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    assert lines.index(head) == len(lines) - 80  # its twenty-one sub-bullets, v1.873's last
    for said in ("`rate_limiter=None`, None or a `RateLimiter`",
                 "`rate_limiter.reserve(entry, tokens, batch=task.batchable)`, before the ledger's hold"):
        assert head.count(said) == 1, said
    body = "\n".join(lines[lines.index(head):])
    for said in ("`throttled: true` and `throttle_moves`", "a refused shadow is shed",
                 "so under a limiter a `pair_id` with no shadow record is a skipped pair (8.1 v1.609) or a shadow the "
                 "limiter shed, which the records alone do not tell apart",
                 "A refusal after a `downgrade` move (v1.596) ends the move as a provider error does",
                 # restated at v1.793 (row T86) and at v1.815 (row BUDGET4c), when the record and the count came
                 "and a call whose every entry is refused writes one throttle record (8.1 v1.814) and no other, so a "
                 "monitor that reads the records counts the calls a limiter refused whole",
                 # restated at v1.794 and at v1.795 (row BUDGET2c2b)
                 "`.call` refused `signals` or `procedures` under a limiter at v1.792 (`a rate_limiter cannot run "
                 "with signals or procedures in this version`) and `procedures` alone at v1.794 (`a rate_limiter "
                 "cannot run with procedures in this version`), and refuses neither from v1.795",
                 # restated at v1.797 (row BUDGET2c3a), at v1.798 (row BUDGET2c3b) and at v1.799 (row BUDGET2c3c)
                 "`<method> cannot run under a rate_limiter in this version`, `<method>` being `call_pair` for "
                 "the first",
                 "a reservation the ledger then refuses stays in its window",
                 "Tests (tests/test_executor_rate_limits.py)"):
        assert body.count(said) == 1, said
    assert design.count("a skipped pair, whose answer is the shadow route's own, or, under a rate limiter, a shadow it "
                        "shed (7 v1.792).") == 1  # 8.1 v1.609, review iter-685 must-fix 1
    assert design.count("(7 v1.609: the routed answer came from the shadow route's model; 7 v1.792: a rate limiter shed "
                        "it)") == 1
    # 4.6 v1.786, review nit 1; from v1.802 (row BUDGET2d1) the clause says v1.799 ends it, and from v1.803
    # (row DOC66) it names its restatement
    assert design.count("(row BUDGET2c; restated at v1.803, row DOC66), which 7 v1.792 begins for `.call` and "
                        "v1.799 ends, ") == 1
    eight1 = design[design.index("### 8.1 "):design.index("### 8.2 ")]
    assert eight1.count("- v1.792 `throttled` (bool) and `throttle_moves` (array), in that order right after any "
                        "`budget_moves` and before `prompt_tokens` (row BUDGET2c1, 7 v1.792): ") == 1
    rows = eight1.split("\n")
    at = rows.index("| `budget_moves` | array | a call's records once a `downgrade` budget has moved it | v1.596 |")
    # from v1.836 (row HEALTH1a) the `health_moves` row sits between `throttle_moves` and `prompt_tokens`
    assert [r.split(" | ")[0] for r in rows[at + 1:at + 5]] == ["| `throttled`", "| `throttle_moves`",
                                                                "| `health_moves`", "| `prompt_tokens`"]
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    # v1.792's clause left the line at v1.797 (row BUDGET2c3a), its CHANGELOG line staying
    assert status.count("v1.792, spec, code and tests: `Executor` gains a keyword-only `rate_limiter`, ") == 0
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")  # the oldest clause kept ends it
    # one further from the end from v1.821 (row T100), whose CHANGELOG line ends the file
    # one further from the end from v1.822 (row E28a), whose CHANGELOG line ends the file
    # one further from the end from v1.823 (row T101), whose CHANGELOG line ends the file
    # one further from the end from v1.824 (row E28b), whose CHANGELOG line ends the file
    # one further from the end from v1.825 (row E28c), whose CHANGELOG line ends the file
    # one further from the end from v1.826 (row DOC68), whose CHANGELOG line ends the file
    # one further from the end from v1.827 (row DOC69a), whose CHANGELOG line ends the file
    # one further from the end from v1.828 (row DOC69b), whose CHANGELOG line ends the file
    # one further from the end from v1.829 (row DOC69c), whose CHANGELOG line ends the file
    # one further from the end from v1.830 (row T102), whose CHANGELOG line ends the file
    # one further from the end from v1.831 (row T103), whose CHANGELOG line ends the file
    # one further from the end from v1.832 (row E28d), whose CHANGELOG line ends the file
    # one further from the end from v1.833 (row CI39), whose CHANGELOG line ends the file
    # one further from the end from v1.834 (row T104), whose CHANGELOG line ends the file
    # one further from the end from v1.835 (row T105), whose CHANGELOG line ends the file
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-411]  # v1.793 to v1.820 follow
    assert last.startswith("- v1.792 (2026-12-04): spec, code and tests (7, 8.1, row BUDGET2c, part BUDGET2c1). ")
