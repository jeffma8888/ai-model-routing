"""Budget records in the monitor log and budget_report (DESIGN 4.6, 7, 8.1 and 8.3 v1.598, row B1e)."""

import math
from pathlib import Path

import pytest
import model_routing
from model_routing import (
    Budget, BudgetExceeded, BudgetLedger, Cascade, Completion, Executor, FakeProvider, Model,
    Monitor, Procedure, ProcedureResult, Registry, Router, Stats, Task, report,
)

ROOT = Path(__file__).resolve().parent.parent
MESSAGES = [{"role": "user", "content": "judge"}]
CHEAP, MID, BEST = "fiction/cheap", "fiction/mid", "fiction/best"
REGISTRY = Registry([
    Model(CHEAP, "small", 1.0, 2.0, 8000),
    Model(MID, "medium", 3.0, 6.0, 8000),
    Model(BEST, "large", 10.0, 20.0, 8000),
])
WARN_KEYS = ["ts", "call_id", "task", "tags", "budget_event", "budget", "mode", "window",
             "share", "spent_usd", "limit_usd"]
REFUSED_KEYS = ["ts", "call_id", "task", "tags", "budget_event", "budget", "mode", "window",
                "model", "spent_usd", "held_usd", "estimate_usd", "limit_usd", "unbounded"]


def cost(model_id):
    """A hold at 1,000 prompt tokens and the task's 200 output: 0.0014, 0.0042 and 0.014."""
    return REGISTRY.get(model_id).cost(1000, 200)


def ok(messages):
    return Completion("ok", 1000, 200)


def judge_router():
    """cost_effective routes cheap first; cost_blind routes (best, mid, cheap)."""
    task = Task("judge", bar=0.7, min_samples=10)
    stats = Stats()
    for model_id, (successes, trials) in ((CHEAP, (90, 100)), (MID, (95, 100)), (BEST, (100, 100))):
        stats.add(task.name, model_id, successes, trials)
    return Router(REGISTRY, {task.name: task}, stats)


def make(route, provider, ledger, monitor=None, now=None):
    ticks = iter(float(i) for i in range(1000))
    return Executor(route, provider, monitor=monitor, clock=lambda: next(ticks),
                    now=now if now is not None else (lambda: "2026-11-22T00:00:00Z"),
                    id_factory=lambda: "call-1", ledger=ledger)


def attempts_of(records):
    return [rec for rec in records if "budget_event" not in rec]


def budget_records(records):
    return [rec for rec in records if "budget_event" in rec]


# --- the ledger ---------------------------------------------------------------------------

def test_settle_and_charge_return_the_warn_events_their_add_appended():
    ledger = BudgetLedger([Budget("w", 2.0, "warn"), Budget("r", 9.0, "refuse")])
    hold = ledger.reserve("t", {}, 1.0)
    first = ledger.settle(hold, 1.0)
    assert first == ({"budget": "w", "share": 0.5, "spent_usd": 1.0, "limit_usd": 2.0},)
    assert ledger.charge("t", {}, 1.0) == (
        {"budget": "w", "share": 0.8, "spent_usd": 2.0, "limit_usd": 2.0},
        {"budget": "w", "share": 1.0, "spent_usd": 2.0, "limit_usd": 2.0})
    assert ledger.settle(ledger.reserve("t", {}, 0.5), 0.5) == ()
    assert ledger.settle_unpriced(ledger.reserve("t", {}, 0.5)) == ()
    assert ledger.events == first + ledger.events[1:3] and len(ledger.events) == 3
    first[0]["share"] = 9
    assert ledger.events[0]["share"] == 0.5                       # a new dict, not the entry


def test_settle_unpriced_returns_a_warn_event_only_at_a_5e_324_window_s_first_add():
    # 4.6 v1.598 as row DOC88 restates it (review iter-838 should-fix 1): a warn budget is never
    # strict, so it gains 0.0, which moves no spend; only a window's first add can then reach a
    # share, and of every limit and share only 0.5 times 5e-324, the smallest limit, is 0.0
    with pytest.raises(ValueError, match="strict"):
        Budget("w", 1.0, "warn", strict=True)
    assert 5e-324 == math.ulp(0.0) and 0.5 * 5e-324 == 0.0 and 0.8 * 5e-324 == 5e-324
    ledger = BudgetLedger([Budget("w", 5e-324, "warn")])
    assert ledger.settle_unpriced(ledger.reserve("t", {}, 0.0)) == (
        {"budget": "w", "share": 0.5, "spent_usd": 0.0, "limit_usd": 5e-324},)
    assert ledger.settle_unpriced(ledger.reserve("t", {}, 0.0)) == ()
    assert ledger.spent_usd("w") == 0.0 and len(ledger.events) == 1
    # every share of the next float is above 0.0, and a later 0.0 add finds each share the
    # spend reaches fired by the add that took it there
    later = BudgetLedger([Budget("x", 1e-323, "warn"), Budget("y", 2.0, "warn")])
    assert later.settle_unpriced(later.reserve("t", {}, 0.0)) == ()
    fired = later.settle(later.reserve("t", {}, 1.0), 1.0)
    assert [(event["budget"], event["share"]) for event in fired] == [
        ("x", 0.5), ("x", 0.8), ("x", 1.0), ("y", 0.5)]
    assert later.settle_unpriced(later.reserve("t", {}, 0.0)) == ()
    # beside a strict budget, which adds the bound it held (v1.597), and in each day's window
    day = BudgetLedger([Budget("s", 1.0, "refuse", strict=True),
                        Budget("d", 5e-324, "warn", window="day")])
    def unpriced(at):
        return day.settle_unpriced(day.reserve("t", {}, 0.0, bound_usd=0.25, at=at))
    assert unpriced("2026-12-11T09:00:00Z") == ({"budget": "d", "share": 0.5, "spent_usd": 0.0,
                                                 "limit_usd": 5e-324, "window": "2026-12-11"},)
    assert day.spent_usd("s") == 0.25
    assert unpriced("2026-12-11T10:00:00Z") == ()
    assert unpriced("2026-12-12T09:00:00Z") == ({"budget": "d", "share": 0.5, "spent_usd": 0.0,
                                                 "limit_usd": 5e-324, "window": "2026-12-12"},)
    assert day.spent_usd("s") == 0.75 and day.held_usd("s") == 0.0


def test_a_refusal_names_the_window_its_check_read():
    for window, label in (("total", None), ("day", "2026-11-22"), ("month", "2026-11")):
        ledger = BudgetLedger([Budget("b", 1.0, "refuse", window=window)])
        with pytest.raises(BudgetExceeded) as caught:
            ledger.reserve("t", {}, 2.0, "m", at="2026-11-22T10:00:00Z")
        assert caught.value.window == label
    plain = BudgetExceeded(Budget("b", 1.0, "refuse"), 0.0, 0.0, 2.0, "m")
    assert plain.window is None


# --- the executor's records ----------------------------------------------------------------

def test_a_refusal_that_ends_the_call_writes_one_refused_record():
    ledger = BudgetLedger([Budget("two", 2 * cost(CHEAP), "refuse")])
    monitor = Monitor()
    ex = make(judge_router(), FakeProvider({CHEAP: ok}), ledger, monitor)
    for _ in range(2):
        ex.call("judge", MESSAGES, prompt_tokens=1000, tags={"s": "t"})
    with pytest.raises(BudgetExceeded):
        ex.call("judge", MESSAGES, prompt_tokens=1000, tags={"s": "t"})
    assert len(attempts_of(monitor.records)) == 2
    [refused] = budget_records(monitor.records)
    assert monitor.records[-1] is refused
    assert list(refused) == REFUSED_KEYS
    assert refused == {
        "ts": "2026-11-22T00:00:00Z", "call_id": "call-1", "task": "judge", "tags": {"s": "t"},
        "budget_event": "refused", "budget": "two", "mode": "refuse", "window": None,
        "model": CHEAP, "spent_usd": cost(CHEAP) + cost(CHEAP), "held_usd": 0.0,
        "estimate_usd": cost(CHEAP), "limit_usd": 2 * cost(CHEAP), "unbounded": False}


def test_each_warn_crossing_is_written_right_after_the_settle_that_made_it():
    ledger = BudgetLedger([Budget("two", 2 * cost(CHEAP), "warn", window="day")])
    monitor = Monitor()
    ex = make(judge_router(), FakeProvider({CHEAP: ok}), ledger, monitor)
    for _ in range(3):
        ex.call("judge", MESSAGES, prompt_tokens=1000)
    kinds = [rec.get("budget_event", "attempt") for rec in monitor.records]
    assert kinds == ["warn", "attempt", "warn", "warn", "attempt", "attempt"]
    warns = budget_records(monitor.records)
    assert all(list(rec) == WARN_KEYS for rec in warns)
    assert warns[0] == {
        "ts": "2026-11-22T00:00:00Z", "call_id": "call-1", "task": "judge", "tags": {},
        "budget_event": "warn", "budget": "two", "mode": "warn", "window": "2026-11-22",
        "share": 0.5, "spent_usd": cost(CHEAP), "limit_usd": 2 * cost(CHEAP)}
    assert [rec["share"] for rec in warns] == [0.5, 0.8, 1.0]
    assert [{k: v for k, v in rec.items() if k not in ("ts", "call_id", "task", "tags",
                                                        "budget_event", "mode")}
            for rec in warns] == [dict(event) for event in ledger.events]


def test_a_downgrade_move_writes_one_refused_record_before_the_moved_attempt():
    ledger = BudgetLedger([Budget("d", 0.005, "downgrade")])
    monitor = Monitor()
    result = make(judge_router(), FakeProvider({BEST: ok, MID: ok}), ledger, monitor).call(
        "judge", MESSAGES, flavor="cost_blind", prompt_tokens=1000)
    assert result.model == MID
    refused, attempt = monitor.records
    assert (refused["budget_event"], refused["mode"], refused["model"]) == ("refused", "downgrade", BEST)
    assert refused["estimate_usd"] == cost(BEST) and refused["unbounded"] is False
    assert "budget_event" not in attempt and attempt["budget_moves"] == [
        {"entry": BEST, "model": BEST, "budget": "d"}]


def test_a_strict_refusal_of_a_procedure_entry_is_written_unbounded():
    def poll(value, call):
        call([{"role": "user", "content": "hi"}])
        return ProcedureResult("shaped", tool_calls=1, tool_cost_usd=0.0005)

    proc = Procedure("poll", "v1", poll, max_model_calls=2, max_tool_calls=5, model=CHEAP)
    stats = Stats()
    stats.add("t", BEST, 98, 100)
    stats.add("t", proc.id, 95, 100, cost_usd=0.001)
    route = Router(REGISTRY, {"t": Task("t", bar=0.8, min_samples=10)}, stats)
    assert route.select("t", procedures=[proc]).primary == proc.id
    monitor = Monitor()
    with pytest.raises(BudgetExceeded):
        make(route, FakeProvider({CHEAP: ok, BEST: ok}),
             BudgetLedger([Budget("s", 1.0, "refuse", strict=True)]), monitor).call(
            "t", MESSAGES, procedures=[proc])
    [refused] = monitor.records
    assert (refused["model"], refused["unbounded"], refused["estimate_usd"]) == (proc.id, True, 0.0)


def test_a_budget_exceeded_the_provider_raises_writes_no_record():
    foreign = BudgetExceeded(Budget("elsewhere", 1.0, "refuse"), 0.0, 0.0, 2.0, "m")

    def raises(messages):
        raise foreign

    monitor = Monitor()
    with pytest.raises(BudgetExceeded) as caught:
        make(judge_router(), FakeProvider({CHEAP: raises}),
             BudgetLedger([Budget("d", 1.0, "downgrade")]), monitor).call(
            "judge", MESSAGES, prompt_tokens=1000)
    assert caught.value is foreign and budget_records(monitor.records) == []


def test_without_a_monitor_the_ledger_still_runs_and_nothing_is_written():
    ledger = BudgetLedger([Budget("two", 2 * cost(CHEAP), "warn")])
    ex = make(judge_router(), FakeProvider({CHEAP: ok}), ledger)
    for _ in range(3):
        ex.call("judge", MESSAGES, prompt_tokens=1000)
    assert len(ledger.events) == 3


def _proc_route(proc):
    stats = Stats()
    stats.add("t", BEST, 98, 100)
    stats.add("t", proc.id, 95, 100, cost_usd=0.001)
    route = Router(REGISTRY, {"t": Task("t", bar=0.8, min_samples=10)}, stats)
    decision = route.select("t", procedures=[proc])
    assert (decision.primary, decision.fallbacks) == (proc.id, (BEST,))
    return route


def _poll(value, call):
    call([{"role": "user", "content": "hi"}])
    return ProcedureResult("shaped", tool_calls=1, tool_cost_usd=0.0005)


def test_a_procedure_writes_warn_records_after_its_model_call_and_its_closing_charge():
    # review iter-446 should-fix 3a: the model call's settle crosses half, the tool cost the rest
    proc = Procedure("poll", "v1", _poll, max_model_calls=2, max_tool_calls=5, model=CHEAP)
    ledger = BudgetLedger([Budget("w", cost(CHEAP) + 0.0005, "warn")])
    monitor = Monitor()
    make(_proc_route(proc), FakeProvider({CHEAP: ok, BEST: ok}), ledger, monitor).call(
        "t", MESSAGES, procedures=[proc])
    kinds = [(rec.get("budget_event"), rec.get("share"), rec["model"] if "model" in rec else None)
             for rec in monitor.records]
    assert kinds == [("warn", 0.5, None), (None, None, CHEAP), ("warn", 0.8, None),
                     ("warn", 1.0, None), (None, None, proc.id)]


def test_a_strict_downgrade_check_of_a_procedure_entry_writes_its_refused_record():
    # review iter-446 should-fix 3b: the entry moves on, and the unbounded fallback is refused too
    proc = Procedure("poll", "v1", _poll, max_model_calls=2, max_tool_calls=5, model=CHEAP)
    monitor = Monitor()
    with pytest.raises(BudgetExceeded):
        make(_proc_route(proc), FakeProvider({CHEAP: ok, BEST: ok}),
             BudgetLedger([Budget("s", 1.0, "downgrade", strict=True, window="day")]),
             monitor).call("t", MESSAGES, procedures=[proc])
    assert [(r["model"], r["mode"], r["window"], r["unbounded"]) for r in monitor.records] == [
        (proc.id, "downgrade", "2026-11-22", True), (BEST, "downgrade", "2026-11-22", True)]


def test_a_day_budget_refusal_through_the_executor_names_its_window():
    # review iter-446 should-fix 3d
    monitor = Monitor()
    with pytest.raises(BudgetExceeded):
        make(judge_router(), FakeProvider({CHEAP: ok}),
             BudgetLedger([Budget("d", 0.001, "refuse", window="day")]), monitor).call(
            "judge", MESSAGES, prompt_tokens=1000)
    [refused] = monitor.records
    assert (refused["window"], refused["model"], refused["estimate_usd"]) == (
        "2026-11-22", CHEAP, cost(CHEAP))


@pytest.mark.parametrize("escalate", [False, True])
def test_a_cascade_leg_refused_by_a_downgrade_budget_writes_a_record(escalate):
    # review iter-446 should-fix 3c: best is refused, the cascade runs its cheap leg, and a
    # hand-up's strong leg is refused in its turn
    cascade = Cascade(CHEAP, BEST, "sig")
    stats = Stats()
    stats.add("t", CHEAP, 60, 100)
    stats.add("t", BEST, 98, 100)
    stats.add("t", cascade.id, 95, 100, escalated=20)
    route = Router(REGISTRY, {"t": Task("t", bar=0.8, min_samples=10, cascades=(cascade,))}, stats)
    monitor = Monitor()
    ex = make(route, FakeProvider({CHEAP: ok, BEST: ok}),
              BudgetLedger([Budget("move", 2 * cost(CHEAP), "downgrade")]), monitor)

    def run():
        return ex.call("t", MESSAGES, flavor="cost_blind", prompt_tokens=1000,
                       signals={"sig": lambda text: escalate})

    if escalate:
        with pytest.raises(BudgetExceeded):
            run()
    else:
        assert run().model == CHEAP
    seen = [(r.get("budget_event"), r["model"]) for r in monitor.records]
    assert seen == [("refused", BEST), (None, CHEAP)] + ([("refused", BEST)] if escalate else [])


def test_a_delegated_calls_budget_records_carry_its_tags(router):
    # review iter-446 should-fix 3e: the conftest router, as tests/test_budget.py's delegated test
    ledger = BudgetLedger([Budget("run", 1e-9, "warn", tags={"run": "r1"})])
    monitor = Monitor()
    ex = make(router, FakeProvider({CHEAP: ok, BEST: ok}), ledger, monitor)
    decision = router.decide_delegation("judge", BEST, "cost_effective", context_tokens=5000,
                                        brief_tokens=100, result_tokens=20)
    assert decision.mode == "delegate"
    ex.call_delegated(decision, [{"role": "user", "content": "brief"}], tags={"run": "r1"})
    warns = budget_records(monitor.records)
    assert [rec["share"] for rec in warns] == [0.5, 0.8, 1.0]
    assert all(rec["tags"] == {"run": "r1", "delegated": "true", "parent": BEST} for rec in warns)


def test_now_is_called_as_before_without_a_monitor_and_once_per_budget_record_with_one():
    # review iter-446 should-fix 2
    def counting():
        stamps = []

        def now():
            stamps.append(len(stamps))
            return f"2026-11-22T00:00:{len(stamps) - 1:02d}Z"
        return stamps, now

    def run(monitor, ledger):
        stamps, now = counting()
        ex = make(judge_router(), FakeProvider({CHEAP: ok}), ledger, monitor, now=now)
        for _ in range(3):
            try:
                ex.call("judge", MESSAGES, prompt_tokens=1000)
            except BudgetExceeded:
                pass
        return stamps

    def budgets():
        return BudgetLedger([Budget("w", 2 * cost(CHEAP), "warn"),
                             Budget("r", 2 * cost(CHEAP), "refuse")])

    assert run(None, budgets()) == [] == run(None, None)
    monitor = Monitor()
    stamps = run(monitor, budgets())
    assert len(stamps) == len(monitor.records) == 6               # 2 attempts, 3 warns, 1 refusal
    assert [r.get("budget_event", "attempt") for r in monitor.records] == [
        "warn", "attempt", "warn", "warn", "attempt", "refused"]
    assert [r["ts"] for r in monitor.records] == [f"2026-11-22T00:00:{i:02d}Z" for i in range(6)]


# --- report and budget_report --------------------------------------------------------------

def _log():
    ledger = BudgetLedger([Budget("w", 2 * cost(CHEAP), "warn"),
                           Budget("r", 2.5 * cost(CHEAP), "refuse", tags={"tool": "a"})])
    monitor = Monitor()
    ids = iter(f"c{i}" for i in range(10))
    ticks = iter(float(i) for i in range(1000))
    ex = Executor(judge_router(), FakeProvider({CHEAP: ok}), monitor=monitor, clock=lambda: next(ticks),
                  now=lambda: "2026-11-22T00:00:00Z", id_factory=lambda: next(ids), ledger=ledger)
    for _ in range(4):
        try:
            ex.call("judge", MESSAGES, prompt_tokens=1000, tags={"tool": "a"})
        except BudgetExceeded:
            pass
    ex.call("judge", MESSAGES, prompt_tokens=1000, tags={"tool": "b"})
    return ledger, monitor.records


def test_report_reads_the_attempt_records_alone():
    _, records = _log()
    assert budget_records(records) and len(attempts_of(records)) == 3
    audits = {"c0": True, "c4": False}
    for by in ("model", "task", "flavor", "family", "pricing_basis", "tag:tool"):
        assert report(records, by=by) == report(attempts_of(records), by=by)
    assert report(records, audits=audits, cache=True) == report(
        attempts_of(records), audits=audits, cache=True)


def test_budget_report_gives_the_total_budgets_spend_and_counts():
    ledger, records = _log()
    budgets = list(ledger.budgets)
    rows = model_routing.budget_report(records, budgets)
    spent_w = math.fsum([cost(CHEAP)] * 3)
    spent_r = math.fsum([cost(CHEAP)] * 2)
    assert rows == [
        {"budget": "w", "window": None, "mode": "warn", "limit_usd": 2 * cost(CHEAP),
         "spent_usd": round(spent_w, 6), "budget_used_pct": round(100 * spent_w / (2 * cost(CHEAP)), 6),
         "warn_records": 3, "refused_records": 0},
        {"budget": "r", "window": None, "mode": "refuse", "limit_usd": 2.5 * cost(CHEAP),
         "spent_usd": round(spent_r, 6), "budget_used_pct": round(100 * spent_r / (2.5 * cost(CHEAP)), 6),
         "warn_records": 0, "refused_records": 2},
    ]
    assert rows[0]["budget_used_pct"] == 150.0 and rows[1]["budget_used_pct"] == 80.0
    assert list(rows[0]) == ["budget", "window", "mode", "limit_usd", "spent_usd",
                             "budget_used_pct", "warn_records", "refused_records"]


def test_budget_report_splits_a_day_budget_by_each_records_ts():
    records = [
        {"ts": "2026-11-23T00:00:01Z", "call_id": "b", "task": "t", "tags": {}, "outcome": "ok", "cost_usd": 0.25},
        {"ts": "2026-11-22T23:59:59Z", "call_id": "a", "task": "t", "tags": {}, "outcome": "ok", "cost_usd": 0.5},
        {"ts": "2026-11-22T12:00:00+02:00", "call_id": "c", "task": "t", "tags": {}, "outcome": "ok"},
        {"ts": "x", "call_id": "d", "task": "t", "budget_event": "refused", "budget": "day",
         "mode": "refuse", "window": "2026-11-24"},
        {"ts": "x", "call_id": "e", "task": "t", "budget_event": "warn", "budget": "gone",
         "mode": "warn", "window": None},
        {"ts": "2026-11-22T00:00:00Z", "call_id": "f", "task": "other", "tags": {}, "outcome": "ok", "cost_usd": 9.0},
    ]
    rows = model_routing.budget_report(records, (Budget("day", 1.0, "refuse", task="t",
                                                         window="day"),))
    assert [(r["window"], r["spent_usd"], r["budget_used_pct"], r["refused_records"])
            for r in rows] == [("2026-11-22", 0.5, 50.0, 0), ("2026-11-23", 0.25, 25.0, 0),
                               ("2026-11-24", 0.0, 0.0, 1)]
    month = model_routing.budget_report(records, [Budget("m", 2.0, "warn", window="month")])
    assert [(r["window"], r["spent_usd"]) for r in month] == [("2026-11", 9.75)]
    assert model_routing.budget_report([], [Budget("m", 2.0, "warn", window="month")]) == []
    assert model_routing.budget_report([], [Budget("t", 2.0, "warn")])[0]["spent_usd"] == 0.0


def test_budget_report_refuses_bad_budgets_and_an_unreadable_ts():
    for budgets in ("b", [Budget("a", 1.0, "warn"), Budget("a", 2.0, "refuse")], [object()]):
        with pytest.raises(ValueError):
            model_routing.budget_report([], budgets)
    bad = [{"ts": "yesterday", "call_id": "q1", "task": "t", "tags": {}, "outcome": "ok", "cost_usd": 0.1}]
    assert model_routing.budget_report(bad, [Budget("t", 1.0, "warn")])[0]["spent_usd"] == 0.1
    with pytest.raises(ValueError, match="q1"):
        model_routing.budget_report(bad, [Budget("d", 1.0, "warn", window="day")])


# --- exports, spec and the note -------------------------------------------------------------

def test_budget_report_is_exported_after_report():
    names = model_routing.__all__
    assert names[names.index("report") + 1] == "budget_report"
    assert model_routing.budget_report is model_routing.monitor.budget_report


def test_design_and_the_note_state_the_records_as_shipped():
    text = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    four6 = text[text.index("### 4.6 Budgets"):text.index("## 5. ")]
    assert four6.count("  - v1.598 records (row B1e): ") == 1
    assert "; the crossings and refusals " \
        "in the monitor log and `budget_used_pct` are v1.598's (7 and 8, row B1e)," in four6  # v1.599, v1.600
    assert text[text.index("## 7. "):text.index("## 8. ")].count("- v1.598 budget records (row B1e): ") == 1
    eight = text[text.index("## 8. "):text.index("## 9. ")]
    assert eight.count("- v1.598 budget records (row B1e") == 2
    assert "  monitor.py      Monitor, load_records, load_audits, report, budget_report (v1.598), "\
        "shadow_pairs (v1.610), pair_results (v1.613), audited_results (v1.632), drift_check (v1.633)\n" \
        in text  # v1.610, v1.613, v1.632, v1.633
    note = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    [spend] = [line for line in note.splitlines()
               if line.startswith("- In this library: ") and "`BudgetExceeded`" in line]
    assert "The change still planned: warn crossings and refusals" not in spend
    assert spend.endswith("From v1.598 the executor writes each warn crossing and each refusal "
                          "to the monitor log as a budget record, which `report` skips, and "
                          "`budget_report` gives each budget's spend in each window as a percent "
                          "of its limit.")
    [line] = [line for line in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
              if line.startswith("- v1.598 (2026-11-23): ")]
    assert "row B1e" in line


def test_design_4_6_v1_598_says_when_settle_unpriced_returns_a_warn_event():
    # row DOC88 (review iter-838 should-fix 1): in place of `always returns ()`
    text = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    four6 = text[text.index("### 4.6 Budgets"):text.index("## 5. ")]
    [line] = [line for line in four6.splitlines()
              if line.startswith("  - v1.598 records (row B1e): ")]
    assert line.count(
        "`.settle_unpriced` adds 0.0 to every `warn` budget (none is strict, v1.597); a 0.0 add "
        "leaves the spend as it was, and every add checks each share against the spend it leaves, "
        "so `.settle_unpriced` returns a warn event only when its add is the first to a `warn` "
        "budget's window and only for a share that times the limit gives 0.0, which only the 0.5 "
        "share of `5e-324`, the smallest limit `Budget` takes, does (`0.5 * 5e-324 == 0.0`); "
        "otherwise it returns `()` (review iter-446 nit 6; row DOC88, review iter-838 should-fix "
        "1); `.reserve`, `.events` and every amount are v1.597's.") == 1
    assert "always returns" not in text
    assert line.isascii() and "\u2013" not in line and "\u2014" not in line


def test_no_evidence_script_runs_a_ledger_and_the_demo_only_with_budgets():
    paths = [*sorted((ROOT / "evidence").rglob("*.py")), *sorted((ROOT / "research").rglob("*.py"))]
    assert len(paths) > 2
    for path in paths:
        source = path.read_text(encoding="utf-8")
        assert "BudgetLedger" not in source and "budget_report" not in source, path
    # v1.599 (row B1f): the demo builds a ledger only from a budgets value and the CLI reports one
    # only with --budgets, so without them their outputs keep their bytes (tests/test_demo_budgets.py)
    demo = (ROOT / "model_routing" / "demo.py").read_text(encoding="utf-8")
    assert demo.count("BudgetLedger(") == 1
    assert "    ledger = None if budgets is None else BudgetLedger(budgets)" in demo
    cli = (ROOT / "model_routing" / "cli.py").read_text(encoding="utf-8")
    assert cli.count("BudgetLedger") == 0 and cli.count("budget_report(") == 1
    assert cli.count("    if budgets is not None:  # DESIGN 10 v1.599") == 1
    assert cli.count("run_demo(args.out) if budgets is None else run_demo(args.out, budgets=budgets)") == 1
