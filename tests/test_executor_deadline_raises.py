"""DESIGN 7 v1.877 (row DEADLINE1, part DEADLINE1b1): a cut named on a `BudgetExceeded` or `RateLimited`.

At v1.876 a call whose whole-call deadline cut entries named the cut only on the `AllModelsFailed` it raised; a
pending downgrade move's `BudgetExceeded` or the last refusal's `RateLimited` it raised after its route loop named
none. From v1.877 both classes carry `.deadline_cut`, `()` as built, and the route loop that cut entries sets it on
the one it raises after the loop to the IDs of the entries not started, in route order; one raised before any cut,
without a deadline or by another call method keeps `()`, and no message or record changes. Committed ahead of the
code (v1.877 red commit): on v1.876 neither class has `.deadline_cut`, so every test that reads it fails, and so do
the docstring tests.
"""

import json
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetExceeded, BudgetLedger, Executor, FakeProvider, Monitor,
                           RateLimited, RateLimiter, Router, Stats, Task)
from test_budget_strict import BEST_CAPPED, CAPPED, REGISTRY, _poll
from test_budget_strict import ok as _strict_ok
from test_executor_deadline import Reads, Ticking, _slow
from test_executor_health import MESSAGES, Clock, _called, _down, _executor, _ok
from test_workflow_rate_limits import _executor as _workflow_executor
from test_workflow_rate_limits import _limiter as _workflow_limiter
from test_workflow_rate_limits import _run

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
TINY = 1e-9  # USD: every model's hold at 1,000 prompt tokens passes it, so each entry is refused


def _keys_with_deadline(records):
    return [key for record in records for key in record if "deadline" in key]


def _json(records):
    return [json.dumps(record, sort_keys=True) for record in records]


# --- the attribute -------------------------------------------------------------------------------------------------

def test_each_class_built_alone_has_an_empty_cut():
    refusal = BudgetExceeded(Budget("cap", 1.0, "refuse"), 0.0, 0.0, 2.0, "f/a")
    assert refusal.deadline_cut == ()
    assert RateLimited("f/a", "rpm_limit", False, 1, 1.0).deadline_cut == ()
    assert RateLimited("f/a", "closed", False, None, None, until=5.0).deadline_cut == ()  # a close's (4.6 v1.811)


# --- a pending downgrade move ----------------------------------------------------------------------------------------

def _downgrading(clock):
    return _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok}, clock=clock,
                     ledger=BudgetLedger([Budget("cap", TINY, "downgrade")]))


def test_a_downgrade_move_pending_at_a_cut_is_raised_after_the_loop_with_the_cut():
    # review iter-788 should-fix 2: f/a's hold is refused and the call moves on; the read before f/b is past the
    # deadline, so f/b and f/c are cut and f/a's refusal, still pending, is raised after the loop
    clock = Reads(0.0, 0.0, 5.0)  # the start read, before f/a, before f/b: none for f/c once cut
    executor, provider, log, _ = _downgrading(clock)
    with pytest.raises(BudgetExceeded) as raised:
        executor.call("o", MESSAGES, prompt_tokens=1000, deadline_s=3.0)
    exc = raised.value
    assert (exc.model, exc.budget.name, exc.deadline_cut) == ("f/a", "cap", ("f/b", "f/c"))
    assert exc.attempts == () and exc.decision.primary == "f/a" and provider.calls == []
    assert str(exc).startswith("budget 'cap' (1e-09 USD) refuses a call of 'f/a': ") and "deadline" not in str(exc)
    # from v1.878 (row DEADLINE1b2) the call's deadline record follows its budget record
    assert [(r["budget_event"], r["model"]) for r in log.records[:-1]] == [("refused", "f/a")]
    assert _keys_with_deadline(log.records[:-1]) == [] and clock.reads == 3
    assert log.records[-1]["deadline_event"] == "cut"


def test_the_same_call_without_a_deadline_raises_the_last_move_with_an_empty_cut():
    executor, provider, log, clock = _downgrading(Clock())
    with pytest.raises(BudgetExceeded) as raised:
        executor.call("o", MESSAGES, prompt_tokens=1000)
    assert (raised.value.model, raised.value.deadline_cut) == ("f/c", ())
    assert [r["model"] for r in log.records] == ["f/a", "f/b", "f/c"] and provider.calls == []


def test_a_deadline_not_reached_leaves_the_last_move_and_its_records_as_without_one():
    with_deadline, _, log_with, _ = _downgrading(Clock())
    without, _, log_without, _ = _downgrading(Clock())
    with pytest.raises(BudgetExceeded) as first:
        with_deadline.call("o", MESSAGES, prompt_tokens=1000, deadline_s=100.0)
    with pytest.raises(BudgetExceeded) as second:
        without.call("o", MESSAGES, prompt_tokens=1000)
    assert first.value.model == second.value.model == "f/c" and first.value.deadline_cut == ()
    assert str(first.value) == str(second.value) and _json(log_with.records) == _json(log_without.records)


def test_a_refuse_budgets_refusal_inside_the_loop_keeps_an_empty_cut():
    executor, provider, log, _ = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok}, clock=Clock(),
                                           ledger=BudgetLedger([Budget("cap", TINY, "refuse")]))
    with pytest.raises(BudgetExceeded) as raised:
        executor.call("o", MESSAGES, prompt_tokens=1000, deadline_s=100.0)
    assert (raised.value.model, raised.value.deadline_cut) == ("f/a", ()) and provider.calls == []


# --- a strict budget's refusal of a procedure entry ------------------------------------------------------------------

def _strict_procedure_call(clock, **deadline):
    """A call routed proc, CAPPED, BEST_CAPPED (each above the bar) under one strict `downgrade` budget of TINY: the
    procedure's tool cost has no bound, so `_strict_refusal` refuses it before its run (DESIGN 7 v1.597), and each
    capped model's bound is past the limit, so `BudgetLedger.reserve` refuses it. Returns what the call raised."""
    seen = []
    proc = _poll(seen)
    stats = Stats()
    stats.add("t", BEST_CAPPED, 98, 100)
    stats.add("t", CAPPED, 97, 100)
    stats.add("t", proc.id, 95, 100, cost_usd=0.0001)
    router = Router(REGISTRY, {"t": Task("t", bar=0.8, min_samples=10)}, stats)
    provider, log = FakeProvider({CAPPED: _strict_ok(), BEST_CAPPED: _strict_ok()}), Monitor()
    executor = Executor(router, provider, monitor=log, clock=clock, now=lambda: "2026-11-23T00:00:00Z",
                        id_factory=lambda: "call-1", ledger=BudgetLedger([Budget("s", TINY, "downgrade", strict=True)]))
    with pytest.raises(BudgetExceeded) as raised:
        executor.call("t", MESSAGES, procedures=[proc], **deadline)
    return raised.value, proc, seen, provider, log


def test_a_strict_refusal_of_a_procedure_entry_pending_at_a_cut_is_raised_with_the_cut():
    # row T127, review iter-789 should-fix 2: the strict refusal of the procedure entry, the move's second source
    # beside an entry's own refusal, is pending when the read before CAPPED is past the deadline, so CAPPED and
    # BEST_CAPPED are cut and that refusal is raised after the loop with them
    clock = Reads(0.0, 0.0, 5.0)  # the start read, before the procedure entry, before CAPPED: none once cut
    exc, proc, seen, provider, log = _strict_procedure_call(clock, deadline_s=3.0)
    assert (exc.decision.primary, exc.decision.fallbacks) == (proc.id, (CAPPED, BEST_CAPPED))
    assert (exc.model, exc.unbounded, exc.budget.name) == (proc.id, True, "s")
    assert exc.deadline_cut == (CAPPED, BEST_CAPPED) and exc.attempts == ()
    assert seen == [] and provider.calls == [] and clock.reads == 3  # no tool call, no provider call
    # from v1.878 (row DEADLINE1b2) the call's deadline record follows its budget record
    assert [(r["budget_event"], r["model"], r["unbounded"]) for r in log.records[:-1]] == [
        ("refused", proc.id, True)]
    assert _keys_with_deadline(log.records[:-1]) == [] and "deadline" not in str(exc)
    assert log.records[-1]["deadline_cut"] == [CAPPED, BEST_CAPPED]


def test_the_same_strict_call_without_a_cut_raises_the_last_entrys_refusal_with_an_empty_cut():
    # with no deadline, or one not reached, the call moves past the procedure entry and CAPPED, so the last move
    # raised is BEST_CAPPED's bounded refusal, with `()`, as before v1.877, and the deadline changes no record
    without, _, seen, provider, log_without = _strict_procedure_call(Clock())
    unreached, proc, _, _, log_unreached = _strict_procedure_call(Clock(), deadline_s=100.0)
    for exc in (without, unreached):
        assert (exc.model, exc.unbounded, exc.deadline_cut) == (BEST_CAPPED, False, ())
    assert seen == [] and provider.calls == [] and str(without) == str(unreached)
    assert [r["model"] for r in log_without.records] == [proc.id, CAPPED, BEST_CAPPED]
    assert _json(log_unreached.records) == _json(log_without.records)


# --- the last refusal ------------------------------------------------------------------------------------------------

def _limited(clock):
    limiter = RateLimiter({"f/b": {"rpm_limit": 1}, "f/c": {"rpm_limit": 1}}, clock=lambda: 0.0)
    limiter.reserve("f/b", 0)  # f/b's and f/c's one request in the window are used
    limiter.reserve("f/c", 0)
    return _executor({"f/a": _down, "f/b": _ok, "f/c": _ok}, clock=clock, rate_limiter=limiter)


def test_a_refusal_after_a_cut_carries_the_cut_and_its_throttle_record_keeps_its_keys():
    clock = Ticking()  # start 0, before f/a 1, f/a's reads 2 and 3, before f/b 4, before f/c 5
    executor, provider, log, _ = _limited(clock)
    with pytest.raises(RateLimited) as raised:
        executor.call("o", MESSAGES, deadline_s=4.5)
    cut = raised.value
    assert (cut.model, cut.deadline_cut, cut.call_id) == ("f/b", ("f/c",), "c0") and _called(provider) == ["f/a"]
    assert [move["model"] for move in cut.throttle_moves] == ["f/b"] and clock.reads == 6
    assert str(cut) == str(RateLimited("f/b", "rpm_limit", False, cut.used, cut.allowed))

    plain, _, plain_log, _ = _limited(Clock())
    with pytest.raises(RateLimited) as uncut:
        plain.call("o", MESSAGES)
    assert (uncut.value.model, uncut.value.deadline_cut) == ("f/c", ())
    [throttle] = [r for r in log.records if "throttle_event" in r]
    [plain_throttle] = [r for r in plain_log.records if "throttle_event" in r]
    # log.records[-1] is throttle until v1.878 (row DEADLINE1b2), whose deadline record follows it
    assert log.records[-2] is throttle and sorted(throttle) == sorted(plain_throttle)
    assert throttle["throttle_moves"] == [dict(move) for move in cut.throttle_moves]
    assert _keys_with_deadline(log.records[:-1]) == [] and log.records[-1]["deadline_event"] == "cut"


def test_a_refused_last_entry_before_a_deadline_not_reached_keeps_an_empty_cut():
    executor, provider, log, _ = _limited(Clock())
    with pytest.raises(RateLimited) as raised:
        executor.call("o", MESSAGES, deadline_s=100.0)
    assert (raised.value.model, raised.value.deadline_cut) == ("f/c", ())
    assert _called(provider) == ["f/a"] and _keys_with_deadline(log.records) == []


class Same:
    """A limiter of the caller's own that refuses f/b and f/c with one `RateLimited` object each, raised again on
    each refusal, against 4.6 v1.874's "a new one for each refusal", and admits f/a."""

    def __init__(self):
        self.refusals = {model: RateLimited(model, "rpm_limit", False, 1, 1.0) for model in ("f/b", "f/c")}

    def reserve(self, model, tokens, *, batch):
        if model in self.refusals:
            raise self.refusals[model]

    def reserve_all(self, reservations, *, batch):
        for model, tokens in reservations:
            self.reserve(model, tokens, batch=batch)

    def close(self, model, seconds, /):
        pass


def test_a_refusal_object_raised_again_in_an_uncut_call_carries_no_earlier_cut():
    # review iter-789 should-fix 1: the route loop sets `.deadline_cut` whether or not it cut
    limiter = Same()
    clock = Ticking()  # start 0, before f/a 1, f/a's reads 2 and 3, before f/b 4, before f/c 5
    executor, provider, log, _ = _executor({"f/a": _down, "f/b": _ok, "f/c": _ok}, clock=clock, rate_limiter=limiter)
    with pytest.raises(RateLimited) as cut:
        executor.call("o", MESSAGES, deadline_s=4.5)
    assert cut.value is limiter.refusals["f/b"] and cut.value.deadline_cut == ("f/c",)
    limiter.refusals["f/c"] = cut.value  # f/c now refused with the object that carried the cut
    with pytest.raises(RateLimited) as again:
        executor.call("o", MESSAGES)
    assert again.value is cut.value and again.value.deadline_cut == ()
    assert [move["model"] for move in again.value.throttle_moves] == ["f/b", "f/b"]


def test_a_workflow_steps_refusal_keeps_an_empty_cut():
    # `.call_workflow` takes no deadline (DESIGN 7 v1.876), so no route loop of its steps cuts an entry
    limiter = _workflow_limiter({"f/small": {"rpm_limit": 1}, "f/large": {"rpm_limit": 1}})
    limiter.reserve("f/large", 0)
    executor, provider, log = _workflow_executor(limiter)
    with pytest.raises(RateLimited) as raised:
        _run(executor)
    assert raised.value.model == "f/small" and raised.value.deadline_cut == ()


# --- a trial the deadline cut ----------------------------------------------------------------------------------------

def test_a_trial_a_health_read_took_for_a_cut_entry_goes_back():
    # review iter-788 should-fix 2: f/b's error opens it until 60.0; at 100.0 the deadline call's one health read
    # finds that opening ended and takes f/b's trial, f/a runs past the deadline, so f/b is cut with its trial held,
    # and `_entries`' `finally` gives it back, so the next call's read takes it and f/b answers
    clock = Clock()
    script = {"f/a": _down, "f/b": _down, "f/c": _ok}
    executor, provider, log, _ = _executor(script, clock=clock, open_after_errors=1)
    with pytest.raises(AllModelsFailed):  # review iter-789 nit 1: the class named, as for the call below
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/c"])  # opens f/b until 60.0
    assert executor._health["f/b"] == [1, 60.0]
    clock.now = 100.0
    script["f/a"] = _slow(clock, 5.0, _down)
    del provider.calls[:]
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert raised.value.deadline_cut == ("f/b", "f/c") and _called(provider) == ["f/a"]
    assert executor._trials == {} and executor._health["f/b"] == [1, 60.0]  # given back, its ended end held
    script["f/b"] = _ok
    del provider.calls[:]
    assert executor.call("o", MESSAGES).model == "f/b"  # f/a is open, so the next read takes f/b's trial
    assert _called(provider) == ["f/b"] and executor._trials == {}


# --- the documents ---------------------------------------------------------------------------------------------------

def test_the_docstrings_name_the_cut_on_both_classes():
    doc = " ".join(Executor.call.__doc__.split())
    assert "DESIGN 7 v1.877" in doc
    assert ("a ``BudgetExceeded`` or ``RateLimited`` a cut call raises after its route loop carries the cut entries "
            "in ``.deadline_cut`` too" in doc)
    # "no record names the cut and ..." until v1.878 (row DEADLINE1b2), whose deadline record names it
    assert "the last attempt before a cut keeps ``final`` false" in doc
    for cls in (BudgetExceeded, RateLimited):
        text = " ".join(cls.__doc__.split())
        assert "``deadline_cut``, ``()``," in text and "(7 v1.877)" in text


def _seven():
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring")].rstrip("\n").split("\n")


def test_design_7_holds_the_v1_877_bullet_by_its_tag_after_v1_876s():
    lines = _seven()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.877 ")]
    assert lines[at - 1].startswith("  - Tests (tests/test_executor_deadline.py): ")
    block = lines[at:at + 3]  # lines[at:] until v1.878 (row DEADLINE1b2), whose bullet follows
    assert lines[at + 3].startswith("- v1.878 ")
    assert block[0].startswith("- v1.877 a cut named on a `BudgetExceeded` or `RateLimited` (row DEADLINE1, part "
                               "DEADLINE1b1; review iter-788 should-fix 2): ")
    for words in ("Both classes gain `.deadline_cut`, `()` as `BudgetLedger.reserve` or a limiter builds one",
                  "loop sets it on the one it raises after the loop to the IDs of the entries not started, in route "
                  "order, the tuple `AllModelsFailed.deadline_cut` would hold, `()` when it cut none",
                  "One raised before any cut keeps `()`", "`.call_pair`, `.call_delegated` and `.call_workflow`",
                  "the throttle record written right before a `RateLimited` raises (v1.814) included"):
        assert words in block[0], words
    assert block[1].startswith("  - Stated limits: still no record names the cut and the last attempt before it "
                               "keeps `final` false (row DEADLINE1b2); ")
    assert "v1.876 bytes and count" in block[1]
    assert block[2].startswith("  - Tests (tests/test_executor_deadline_raises.py): ")
    assert all(len(line.encode("utf-8")) <= 6_000 and line.isascii() for line in block)
    assert not any(d in line for line in block for d in NO_DASH)


def test_changelog_holds_v1_877_and_the_status_line_no_longer_does():
    # named test_changelog_and_status_lead_with_v1_877 until v1.878 (row DEADLINE1b2), whose CHANGELOG line ended
    # the file and whose Status clause led; named ..._second until v1.881 (row REDACT2), whose clause pushed
    # v1.876's off, so v1.877's ended the line; named test_changelog_and_status_hold_v1_877 until v1.882
    # (row T128), whose clause pushed v1.877's off, so v1.878's ended it; the oldest clause kept ends it
    # (v1.891's at v1.895, row T134)
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-208]
    # row DEADLINE1b, part DEADLINE1b1: tests/test_changelog_file.py's form takes a row ID with one letter after
    # its number
    assert last.startswith("- v1.877 (2026-12-09): spec, code and tests (7, row DEADLINE1b, part DEADLINE1b1, "
                           "review iter-788 should-fix 2). ")
    assert "`.deadline_cut`" in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")
    assert "(row DEADLINE1b1)" not in status and "v1.877, " not in status
    assert status.endswith("points end with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
