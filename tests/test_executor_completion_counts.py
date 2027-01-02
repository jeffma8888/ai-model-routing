"""DESIGN 7 v1.937 (row REC5, review iter-873 should-fix 2): the executor writes no attempt record that v1.934's
`report` refuses for a provider's token counts or an injected clock's latency.

At v1.936 `Executor` wrote a completion's `input_tokens` and `output_tokens` as its provider gave them, since
`Model.cost` checks neither, and each latency as `float((clock() - start) * 1000.0)`, below 0 under a clock that
steps back and NaN under one that gives NaN, so one such attempt made `report` refuse the whole log. From v1.937 a
completion whose `input_tokens` or `output_tokens` is no `int` >= 0 (a `bool` is not one), or is one too large for a
float, raises `ValueError` naming the model and the key before its attempt is recorded, and a latency that is not a
finite number above 0 is written as 0.0. Committed ahead of the code (v1.937 red commit): every test below that
passes a refused count, a clock that steps back or gives NaN or an infinity, or reads a docstring fails on v1.936.
"""

import itertools
import math
from pathlib import Path

import pytest

from model_routing import (Budget, BudgetLedger, Cascade, Completion, Executor, FakeProvider, Monitor, Procedure,
                           ProcedureResult, Variant, opportunities, report)
from model_routing.budget import billing_bound
from test_call_pair import LEAVES, ROOTS, harness
from test_record_keys import COUNTS, MESSAGES, MODELS, TS, model, ok, outage, router
from test_select_pair import router as pair_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
KEYS = ("input_tokens", "output_tokens")
REFUSED = [12.5, 12.0, -1, True, "12", None]
HUGE = 10 ** 309
VAST = 10 ** 5000   # past the digit limit of int repr on every Python the CI runs
SMALL = model("x/small", 0.5)


def executor(route=None, script=None, clock=None, **kwargs):
    ticks, ids = itertools.count(), itertools.count()
    monitor = Monitor()
    provider = FakeProvider(script if script is not None else {m.id: ok for m in MODELS})
    ex = Executor(route or router(), provider, monitor=monitor, clock=clock or (lambda: float(next(ticks))),
                  now=lambda: TS, id_factory=lambda: f"call-{next(ids)}", **kwargs)
    return ex, monitor, provider


def one_model(*models):
    models = models or (SMALL,)
    return router(models=list(models), counts={m.id: 95 for m in models})


def giving(input_tokens=1000, output_tokens=200):
    return lambda messages: Completion("ok", input_tokens, output_tokens)


def refused(model_id, key, value):
    return f"provider completion of {model_id!r}: {key} must be an int >= 0, got {value!r}"


def too_large(model_id, key, value):
    return f"provider completion of {model_id!r}: {key} is too large for a float to price, got {value!r}"


def bad(key, value):
    return giving(**{key: value})


def attempts(records):
    return [rec for rec in records if "outcome" in rec]


def passes(records):
    """Every record passes `report`, routed and shadow, and `opportunities` (8.3 v1.934)."""
    report(records)
    report(records, shadow=True)
    opportunities(records)
    return True


# --- counts ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("value", REFUSED, ids=repr)
def test_a_refused_count_raises_the_named_message_with_no_record(key, value):
    ex, monitor, provider = executor(one_model(), {"x/small": bad(key, value)})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == refused("x/small", key, value)
    assert type(caught.value) is ValueError
    assert monitor.records == [] and [m for m, _ in provider.calls] == ["x/small"]


@pytest.mark.parametrize("key", KEYS)
def test_a_count_too_large_for_a_float_raises_its_own_message(key):
    ex, monitor, _ = executor(one_model(), {"x/small": bad(key, HUGE)})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == too_large("x/small", key, HUGE)
    assert monitor.records == []


class _NoRepr:
    def __repr__(self):
        raise RuntimeError("no repr")


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("value, says", [(-VAST, "must be an int >= 0"), (VAST, "is too large for a float to price"),
                                         (_NoRepr(), "must be an int >= 0")], ids=["minus-vast", "vast", "no-repr"])
def test_a_count_whose_repr_raises_is_shown_by_its_type(key, value, says):
    with pytest.raises(Exception):
        repr(value)
    ex, monitor, provider = executor(one_model(), {"x/small": bad(key, value)})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == (f"provider completion of 'x/small': {key} {says}, "
                                 f"got a value of type {type(value).__name__} whose repr raised")
    assert type(caught.value) is ValueError and caught.value.__cause__ is None
    assert monitor.records == [] and [m for m, _ in provider.calls] == ["x/small"]


def test_a_count_a_float_holds_above_2_53_is_refused_by_the_v1_1185_ceiling():
    # named test_a_count_a_float_holds_passes_the_check_and_an_inf_cost_is_left_to_rec9 until v1.1185 (row
    # COMPTOK1): 2 ** 1023 converts, and to v1.1184 its list-price cost at 8 USD per 1M output tokens passed the
    # largest float, so the record held `cost_usd` inf; from v1.1185 the count is above 2**53 and refused first
    ex, monitor, _ = executor(one_model(model("x/pricey", 4.0)), {"x/pricey": giving(2, 2 ** 1023)})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == ("provider completion of 'x/pricey': output_tokens must be at most 2**53, "
                                 f"got {2 ** 1023!r}")
    assert monitor.records == []


@pytest.mark.parametrize("counts, key, message", [
    ((-1, 2.5), "input_tokens", refused),
    ((HUGE, -1), "input_tokens", too_large),
    ((5, HUGE), "output_tokens", too_large),
    ((5, True), "output_tokens", refused),
])
def test_the_first_key_is_named_each_checked_whole(counts, key, message):
    ex, _, _ = executor(one_model(), {"x/small": giving(*counts)})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == message("x/small", key, dict(zip(KEYS, counts))[key])


def test_after_a_fallback_the_error_record_stays_and_no_later_entry_runs():
    ex, monitor, provider = executor(router(), {"x/small": outage, "x/mid": bad("input_tokens", 12.5),
                                                "x/big": ok})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == refused("x/mid", "input_tokens", 12.5)
    assert [m for m, _ in provider.calls] == ["x/small", "x/mid"]
    assert [(r["model"], r["outcome"]) for r in monitor.records] == [("x/small", "error")]
    assert passes(monitor.records)


def test_valid_counts_are_written_as_before():
    for counts in ((0, 0), (1000, 200), (2 ** 53, 7)):  # 2 ** 60 until v1.1185 (row COMPTOK1), above its ceiling
        ex, monitor, _ = executor(one_model(), {"x/small": giving(*counts)})
        ex.call("t", MESSAGES)
        [rec] = monitor.records
        assert (rec["input_tokens"], rec["output_tokens"]) == counts
        assert type(rec["input_tokens"]) is int and type(rec["output_tokens"]) is int
        assert rec["cost_usd"] == SMALL.cost(*counts) and passes(monitor.records)


def test_a_cache_count_model_cost_refuses_still_follows_the_two_checks():
    def both(messages):
        return Completion("ok", -1, 200, cached_input_tokens=-5)
    ex, _, _ = executor(one_model(), {"x/small": both})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == refused("x/small", "input_tokens", -1)

    def cache_only(messages):
        return Completion("ok", 1000, 200, cached_input_tokens=-5)
    ex, monitor, _ = executor(one_model(), {"x/small": cache_only})
    with pytest.raises(ValueError, match=r"^cached_input_tokens must be an int >= 0, got -5$"):
        ex.call("t", MESSAGES)
    assert monitor.records == []


def test_call_delegated_raises_the_same():
    other = MODELS + [model("y/cheap", 0.1, family="y")]
    route = router(models=other, counts=dict(COUNTS, **{"y/cheap": 60}))
    decision = route.decide_delegation("t", "y/cheap", context_tokens=2000, brief_tokens=1000, result_tokens=1000,
                                       inline_separate_call=False)
    assert decision.mode == "delegate"
    ex, monitor, provider = executor(route, {m.id: bad("output_tokens", -1) for m in other})
    with pytest.raises(ValueError) as caught:
        ex.call_delegated(decision, MESSAGES)
    [called] = [m for m, _ in provider.calls]
    assert str(caught.value) == refused(called, "output_tokens", -1)
    assert attempts(monitor.records) == [] and passes(monitor.records)


def test_a_cascade_s_cheap_leg_raises_the_same():
    cascade = Cascade("x/small", "x/big", "sig")
    route = router(counts={"x/small": 50, "x/big": 100}, cascades=(cascade,),
                   extra_stats=[((cascade.id, 99, 100), {"escalated": 50})])
    ex, monitor, provider = executor(route, {"x/small": bad("input_tokens", True), "x/mid": ok, "x/big": ok})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES, signals={"sig": lambda text: True})
    assert str(caught.value) == refused("x/small", "input_tokens", True)
    assert [m for m, _ in provider.calls] == ["x/small"] and monitor.records == []


def test_a_procedure_s_model_call_leaves_call_once_the_run_has_ended():
    seen = []

    def shape(value, call):
        try:
            return ProcedureResult(call(value), tool_calls=0)
        except ValueError as exc:
            seen.append(str(exc))
            raise

    proc = Procedure("shape", "1", shape, max_model_calls=1, max_tool_calls=0, model="x/small")
    route = router(counts={"x/small": 50, "x/big": 100}, extra_stats=[((proc.id, 100, 100), {"cost_usd": 0.0})])
    ex, monitor, _ = executor(route, {"x/small": bad("input_tokens", "12"), "x/mid": ok, "x/big": ok})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES, procedures=(proc,))
    assert str(caught.value) == refused("x/small", "input_tokens", "12") == seen[0]
    assert monitor.records == []


def test_a_shadow_raises_after_the_routed_record_is_written():
    script = {"x/small": ok, "x/mid": bad("input_tokens", 12.5), "x/big": bad("input_tokens", 12.5)}
    ex, monitor, provider = executor(router(shadow_rate=1.0), script, random=lambda: 0.0)
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    [routed, shadow] = [m for m, _ in provider.calls]
    assert routed == "x/small" and shadow in ("x/mid", "x/big")
    assert str(caught.value) == refused(shadow, "input_tokens", 12.5)
    assert [(r["model"], r["outcome"]) for r in monitor.records] == [("x/small", "ok")]
    assert passes(monitor.records)


def test_the_health_count_reads_the_refused_completion_as_an_answer():
    steps = iter([outage, bad("input_tokens", -1)])
    route = one_model(SMALL, model("x/big", 2.0))
    ex, _, _ = executor(route, {"x/small": lambda messages: next(steps)(messages), "x/big": ok},
                        open_after_errors=2)
    ex.call("t", MESSAGES)
    assert ex._health["x/small"] == [1, None]
    with pytest.raises(ValueError):
        ex.call("t", MESSAGES)
    assert "x/small" not in ex._health


def test_a_warn_budget_s_hold_settles_at_zero():
    ledger = BudgetLedger([Budget("w", 100.0, "warn")])
    ex, _, _ = executor(one_model(), {"x/small": bad("input_tokens", 12.5)}, ledger=ledger)
    with pytest.raises(ValueError):
        ex.call("t", MESSAGES)
    assert ledger.spent_usd("w") == 0.0 and ledger.held_usd("w") == 0.0


def test_a_strict_budget_s_hold_settles_at_its_bound_as_any_raised_call_s():
    bounded = model("x/small@capped", 0.5, variant=Variant("capped", provider_options={"max_tokens": 500}))
    spent = []
    for script, raised in (({bounded.id: bad("output_tokens", None)}, ValueError),
                           ({bounded.id: _raises_runtime_error}, RuntimeError)):
        ledger = BudgetLedger([Budget("s", 100.0, "refuse", strict=True)])
        ex, _, provider = executor(one_model(bounded), script, ledger=ledger)
        with pytest.raises(raised) as caught:
            ex.call("t", MESSAGES)
        assert type(caught.value) is raised and [m for m, _ in provider.calls] == [bounded.id]
        assert ledger.held_usd("s") == 0.0
        spent.append(ledger.spent_usd("s"))
    assert spent[0] == spent[1] == billing_bound(bounded) > 0


def _raises_runtime_error(messages):
    raise RuntimeError("not a provider error")


# --- latency ----------------------------------------------------------------------------------------------------

def backward():
    ticks = itertools.count()
    return lambda: -float(next(ticks))


def at_inf():
    reads = itertools.chain([0.0], itertools.repeat(math.inf))
    return lambda: next(reads)


def at_nan():
    return lambda: math.nan


CLOCKS = pytest.mark.parametrize("clock", [backward, at_nan, at_inf], ids=["back", "nan", "inf"])


@CLOCKS
def test_an_ok_and_an_error_attempt_write_zero(clock):
    ex, monitor, _ = executor(router(), {"x/small": outage, "x/mid": ok, "x/big": ok}, clock=clock())
    ex.call("t", MESSAGES)
    assert [(r["outcome"], r["latency_ms"]) for r in monitor.records] == [("error", 0.0), ("ok", 0.0)]
    assert all(type(r["latency_ms"]) is float for r in monitor.records) and passes(monitor.records)


def test_a_clock_that_moves_forward_keeps_its_latency():
    ex, monitor, _ = executor(router(), {"x/small": outage, "x/mid": ok, "x/big": ok})
    ex.call("t", MESSAGES)
    assert [r["latency_ms"] for r in monitor.records] == [1000.0, 1000.0]
    reads = iter([5.0, 5.25])
    ex, monitor, _ = executor(one_model(), {"x/small": ok}, clock=lambda: next(reads))
    ex.call("t", MESSAGES)
    assert [r["latency_ms"] for r in monitor.records] == [250.0]


@CLOCKS
def test_a_pair_attempt_writes_zero(clock):
    ex, monitor, _ = executor(pair_router(), {}, clock=clock())
    ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness([]))
    [rec] = monitor.records
    assert rec["latency_ms"] == 0.0 and rec["outcome"] == "ok" and passes(monitor.records)


def _procedure_run(clock=None):
    proc = Procedure("shape", "1", lambda value, call: ProcedureResult("shaped " + call(value), tool_calls=1,
                                                                       tool_cost_usd=0.0001),
                     max_model_calls=1, max_tool_calls=1, model="x/small")
    route = router(counts={"x/small": 50, "x/big": 100}, extra_stats=[((proc.id, 100, 100), {"cost_usd": 0.0001})])
    ex, monitor, _ = executor(route, clock=clock)
    ex.call("t", MESSAGES, procedures=(proc,))
    return monitor.records


@CLOCKS
def test_a_procedure_s_attempts_write_zero(clock):
    records = _procedure_run(clock())
    assert len(records) == 2 and [r["latency_ms"] for r in records] == [0.0, 0.0]
    assert passes(records)


def test_a_pair_and_a_procedure_under_a_clock_that_moves_forward_keep_their_latency():
    ex, monitor, _ = executor(pair_router(), {})
    ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness([]))
    # the default clock reads 0.0, 1.0, 2.0 and so on, as at v1.936
    assert [r["latency_ms"] for r in monitor.records] == [1000.0]
    assert [r["latency_ms"] for r in _procedure_run()] == [1000.0, 3000.0]


# --- docstrings and spec ----------------------------------------------------------------------------------------

def test_the_docstrings_name_v1_937():
    assert " ".join(Completion.__doc__.split()).count(
        "The executor checks them, and from v1.937 ``input_tokens`` and ``output_tokens`` too (DESIGN 7 "
        "v1.937).") == 1
    doc = " ".join(Executor._provider_call.__doc__.split())
    assert doc.count(
        "From v1.937 a completion whose ``input_tokens`` or ``output_tokens`` is no ``int`` >= 0, or is one too large "
        "for a float, raises ``ValueError`` naming the model and the key, after the health count and before "
        "``Model.cost``, and a latency that is not a finite number above 0 is written as 0.0 (DESIGN 7 "
        "v1.937).") == 1
    assert " ".join(Executor.__doc__.split()).count(
        "``clock`` returns seconds for latency timing, a latency that is not a finite number above 0, as a clock "
        "that steps back gives, written as 0.0 (DESIGN 7 v1.937),") == 1


def _section(start, end):
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index(start):design.index(end)]


def test_design_7_states_v1_937_last():
    lines = _section("## 7. Execution with fallback", "## 8. Monitoring").rstrip("\n").split("\n")
    lead = ("- v1.937 a provider's counts and the clock's latency (row REC5, review iter-873 should-fix 2; v1.578, "
            "v1.589, v1.595, v1.597, v1.607, v1.678, v1.836, v1.884 and 8.3 v1.934): ")
    [mine] = [line for line in lines if line.startswith(lead)]
    at = lines.index(mine)
    subs = lines[at + 1:]
    assert [line.split(":", 1)[0] for line in subs] == [
        "  - Counts", "  - What the call does", "  - Latency", "  - Why refuse a count and floor a latency",
        "  - Not in this version", "  - Tests (tests/test_executor_completion_counts.py)"]
    assert lines[at - 1].startswith("  - Tests (tests/test_procedure_time_left.py): ")   # v1.908's last sub-bullet
    text = "\n".join([mine] + subs)
    for kept in ("From v1.937 the executor writes neither.",
                 "after the latency read and v1.836's health count, which reads it as an answer, and before "
                 "`Model.cost` prices it",
                 "the first of its `input_tokens` and `output_tokens`, in that order, each checked whole before the "
                 "next",
                 "(`provider completion of <model>: <key> must be an int >= 0, got <value>`)",
                 "(`provider completion of <model>: <key> is too large for a float to price, got <value>`)",
                 "So `12.5`, `12.0`, `-1`, `True`, `\"12\"` and `None` are refused",
                 "shown as `a value of type <type> whose repr raised`, so the message still names the model and "
                 "the key (review iter-876 must-fix 1)",
                 "(and `10 ** 5000` of each sign and an object whose `repr` raises, each shown by its type)",
                 "`Model.cost`'s check of the two cache counts (v1.589) follows these two, unchanged.",
                 "it propagates from the call (step 2) before its attempt is recorded and no fallback runs",
                 "(v1.595 and v1.597: at 0.0, or at a strict budget's bound)",
                 "which raises after the routed call's records are written",
                 "is `(clock() - start) * 1000.0` as a `float` when that is above 0 and finite, else 0.0",
                 "both row REC9", "`model_routing.__all__` are unchanged"):
        assert text.count(kept) == 1, kept
    for line in [mine] + subs:
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000 and not any(d in line for d in NO_DASH)


def test_design_6_states_v1_937_last():
    lines = _section("## 6. Providers", "## 7. Execution with fallback").rstrip("\n").split("\n")
    assert lines[-1].startswith("- v1.937 the counts the executor checks (row REC5; v1.589, v1.594 and 7 v1.937): "
                                "`Completion` still checks no value")
    assert lines[-2].startswith("- v1.889 README redaction (row DOC79; ")
    assert lines[-1].count("raises `ValueError` naming the model and the key before its attempt is recorded "
                           "(7 v1.937)") == 1
    assert lines[-1].isascii() and not any(d in lines[-1] for d in NO_DASH)


def test_v1_934_s_checked_item_points_to_7_v1_937():
    assert _section("### 8.3 ", "## 9. ").count(
        "and the values `Executor` writes (7), which from v1.937 refuses a provider's token count that is no such "
        "value and writes 0.0 for a latency that is not a finite number above 0 (7 v1.937; restated at v1.937, row "
        "REC5). A key the record lacks still reads as 0.") == 1


def test_the_changelog_holds_v1_937_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_937_and_its_clause_ends_the_status_line until v1.942 (row REC12), whose
    # clause pushed it off
    # named test_the_changelog_holds_v1_937_and_its_clause_comes_second_in_the_status_line until v1.941 (row
    # REC10), whose clause pushed v1.936's off
    # named test_the_changelog_ends_with_v1_937_and_the_status_line_leads_with_it until v1.938 (row REC2), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-266]
    assert last == (
        "- v1.937 (2026-12-13): spec, code and tests (6, 7, 8.3, row REC5, review iter-873 should-fix 2). The "
        "executor refuses a completion whose `input_tokens` or `output_tokens` is no `int` >= 0, or is too large for "
        "a float, with a `ValueError` naming the model and the key before its attempt is recorded, and writes a "
        "latency that is not a finite number above 0 as 0.0, where each wrote a record `report` refuses or raised a "
        "bare `TypeError`. Int counts under a forward clock give the same records, and so do every README "
        "transcript and evidence file.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.937 ") for line in changelog) == 1
    assert changelog[-267].startswith("- v1.936 (2026-12-13): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.938 (row REC2)
    assert "; v1.937, " not in status and "(row REC5)" not in status  # from v1.942 (row REC12)
    assert "; v1.936, " not in status and "(row REC6)" not in status  # from v1.941 (row REC10)
    assert "; v1.933, " not in status and "(row DOC100)" not in status  # from v1.938 (row REC2)
    # v1.937's clause pushed v1.932's (row DOC102) off; the line's last clause is the one the endswith below names
    assert "; v1.932, " not in status and "(row DOC102)" not in status
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
