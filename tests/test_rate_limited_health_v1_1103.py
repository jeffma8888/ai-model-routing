"""DESIGN 7 and 8.1 v1.1103 (row HEALTH3, iter 1078 probe, review iter-1078 nit 6): a call that ends on the last
refusal's `RateLimited` after a health rule skipped one of its entries keeps that skip.

To v1.1102 such a skip was noted only on an attempt record written after it, so in a call that wrote none, its route
f/a then f/b with f/a open and f/b refused or f/a refused and f/b open, the skip was on no record and on no exception.
From v1.1103 the `RateLimited` that `.call`'s route loop raises (a `.call`, a `.call_delegated` hand-off given no
`harness`, a `.call_workflow` step) carries `.health_moves`, a copy of each skip in route order, `()` with none, and
its throttle record a `health_moves` key, its last, only after a skip, so a record with no skip keeps its bytes.
Committed ahead of the code (v1.1103 red commit): every test below that reads a raised refusal's `.health_moves`, a
throttle record's `health_moves`, `THROTTLE_RECORD_KEYS` or a docstring fails on v1.1102.
"""

import itertools
from pathlib import Path

import pytest

from model_routing import Executor, FakeProvider, RateLimited
from model_routing import monitor as monitor_module
from test_call_messages_restated_v1_1097 import LIMITED, OPEN, _move, _run, _skipped
from test_record_keys import table
from test_throttle_records import KEYS as V1_814_KEYS
from test_workflow_rate_limits import MESSAGES as STEP_MESSAGES, SCRIPT, WF, _fail, _limiter
from test_workflow_rate_limits import _router as workflow_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
TS = "2026-12-04T00:00:00Z"
ENTRIES = pytest.mark.parametrize("entry", ["call", "call_delegated"])
MIXED = pytest.mark.parametrize("case, refused, skipped", [("health+limiter", "f/b", "f/a"),
                                                           ("limiter+health", "f/a", "f/b")])


def _skip(model, until=60.0):
    return {"entry": model, "model": model, "until": until}


class Log:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


# --- 7 v1.1103: the exception ----------------------------------------------------------------------------------

def test_the_class_sets_an_empty_health_moves_beside_throttle_moves():
    refusal = RateLimited("f/a", "rpm_limit", False, 1, 1.0)
    assert refusal.health_moves == () and refusal.throttle_moves == ()
    closed = RateLimited("f/a", "closed", False, None, None, until=5.0)
    assert closed.health_moves == ()


@MIXED
@ENTRIES
def test_a_refusal_beside_a_health_skip_carries_the_skip_on_the_exception_and_its_throttle_record(entry, case,
                                                                                                   refused, skipped):
    assert LIMITED[case] == (refused,) and OPEN[case] == (skipped,)
    ex, opened, monitor = _skipped(case)
    with pytest.raises(RateLimited) as raised:
        _run(ex, entry, "dict")
    exc = raised.value
    assert type(exc) is RateLimited and exc.model == refused and exc.attempts == () and opened == []
    assert str(exc) == f"'{refused}' would pass the rpm_limit: 1 used of 1.0 in the window"  # the message unchanged
    assert isinstance(exc.health_moves, tuple) and [type(m) for m in exc.health_moves] == [dict]
    assert list(exc.health_moves) == [_skip(skipped)]
    assert [dict(m) for m in exc.throttle_moves] == [_move(refused)]
    [record] = monitor.records  # the throttle record, the call's only one
    assert list(record)[-3:] == ["attempts", "throttle_moves", "health_moves"]
    assert (record["throttle_event"], record["attempts"]) == ("refused", 0)
    assert record["throttle_moves"] == [_move(refused)] and record["health_moves"] == [_skip(skipped)]
    assert record["call_id"] == exc.call_id
    assert all(own is not copy for own, copy in zip(exc.health_moves, record["health_moves"]))
    exc.health_moves[0]["until"] = -1.0  # a change to the raised refusal's move leaves the record's as written
    assert record["health_moves"] == [_skip(skipped)]


@ENTRIES
def test_a_refusal_with_no_health_rule_keeps_an_empty_tuple_and_the_v1_1102_record(entry):
    ex, opened, monitor = _skipped("limiter")
    with pytest.raises(RateLimited) as raised:
        _run(ex, entry, "dict")
    assert raised.value.health_moves == ()
    [record] = monitor.records
    assert list(record) == [key for key in V1_814_KEYS if key != "policy"] and "health_moves" not in record


def _rule_executor(limiter, script):
    log, counter = Log(), itertools.count()
    provider = FakeProvider(dict(script))
    executor = Executor(workflow_router(), provider, monitor=log, clock=lambda: 0.0, now=lambda: TS,
                        id_factory=lambda: f"id{next(counter)}", rate_limiter=limiter, open_after_errors=1)
    return executor, provider, log


def _run_wf(executor):
    return executor.call_workflow(executor.router.select_workflow(WF, "cost_effective"), STEP_MESSAGES)


def test_a_refusal_under_a_rule_with_no_skip_keeps_an_empty_tuple_and_the_v1_1102_record():
    limiter = _limiter({"f/small": {"rpm_limit": 1}, "f/large": {"rpm_limit": 1}})
    limiter.reserve("f/large", 0)
    executor, provider, log = _rule_executor(limiter, SCRIPT)
    with pytest.raises(RateLimited) as raised:
        _run_wf(executor)  # the extract step answers on f/small, the check step's f/large and f/small are refused
    assert raised.value.health_moves == () and raised.value.run.failed_step == "check"
    record = log.records[-1]
    assert list(record) == [key for key in V1_814_KEYS if key != "policy"] and "health_moves" not in record


@pytest.mark.parametrize("limit, step, order", [(3, "check", "skip, then refusal"), (2, "extract", "refusal, then skip")])
def test_a_workflow_step_that_ends_on_a_refusal_after_a_skip_carries_it(limit, step, order):
    # the check step's route is f/large then f/small; a first run's f/large error opens it, f/small answering both
    # steps, so the second run's f/small has limit - 2 requests left in the window
    limiter = _limiter({"f/small": {"rpm_limit": limit}})
    executor, provider, log = _rule_executor(limiter, {"f/small": SCRIPT["f/small"], "f/large": _fail})
    first = _run_wf(executor)
    assert first.error is None and first.routes == (("extract", "f/small"), ("check", "f/small"))
    del provider.calls[:]
    del log.records[:]
    with pytest.raises(RateLimited) as raised:
        _run_wf(executor)
    exc = raised.value
    assert exc.run.failed_step == step and exc.decision.task == step and exc.model == "f/small"
    assert list(exc.health_moves) == [_skip("f/large")] and [dict(m) for m in exc.throttle_moves] == [
        {"entry": "f/small", "model": "f/small", "limit": "rpm_limit", "batch": False}]
    record = log.records[-1]
    assert (record["throttle_event"], record["task"], record["call_id"]) == ("refused", step, exc.call_id)
    assert list(record)[-2:] == ["throttle_moves", "health_moves"] and record["health_moves"] == [_skip("f/large")]
    assert [model for model, _ in provider.calls] == (["f/small"] if step == "check" else [])


# --- 8.1 v1.1103: the record's key ------------------------------------------------------------------------------

def test_the_code_list_ends_with_health_moves_and_the_table_lists_it_last():
    listed = monitor_module.THROTTLE_RECORD_KEYS
    assert [key for key, _ in listed] == V1_814_KEYS + ["health_moves"]
    assert listed[-1] == ("health_moves", ("array",))
    rows = table("Throttle records:")
    assert [(key, types) for key, types, _, _ in rows] == list(listed)
    assert [since for _, _, since, _ in rows] == ["v1.814"] * 9 + ["v1.1103"]
    assert rows[-1][3] == "a throttle record of a call whose health rule skipped an entry before the refusal"


# --- docstrings ---------------------------------------------------------------------------------------------------

def test_the_docstrings_name_the_skips_on_the_refusal():
    doc = " ".join(RateLimited.__doc__.split())
    assert doc.count("``health_moves``") == 1 and "7 v1.1103" in doc
    assert "``throttle_moves``" in doc and doc.count("``throttle_moves``") == 1  # v1.793's own pin holds
    call = " ".join(Executor.call.__doc__.split())
    assert "From v1.1103 its ``.health_moves`` holds each entry a health rule skipped in the call" in call
    assert "8.1 v1.1103" in Executor._throttled.__doc__


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

def _seven():
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring")].rstrip("\n").split("\n")


HEAD = ("- v1.1103 a skip kept on a closing `RateLimited` (row HEALTH3, iter 1078 probe, review iter-1078 nit 6; "
        "v1.792, v1.793, v1.814, v1.836 and v1.837): to v1.1102 ")


def test_design_7_holds_the_v1_1103_block_after_v1_1089s():
    lines = _seven()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.1103 ")]
    assert lines[at].startswith(HEAD)
    assert lines[at - 1].startswith("  - Tests (tests/test_executor_clock_v1_1089.py): ")
    assert lines[at + 5].startswith("- v1.691 the depth in a hand-off's tags (row DEL3, ")
    heads = ["  - The record: ", "  - Which readers and README lines change: none. ", "  - Not in this version: ",
             "  - Tests (tests/test_rate_limited_health_v1_1103.py): "]
    assert all(line.startswith(h) for line, h in zip(lines[at + 1:], heads))
    for words in ("From v1.1103 the `RateLimited` that route loop raises carries `.health_moves`, a tuple of a copy "
                  "of each skip of the call so far, in route order, as `{\"entry\", \"model\", \"until\"}`",
                  "set where the loop sets `.throttle_moves` (v1.793) and before its throttle record is written "
                  "(v1.814)", "Every other `RateLimited` keeps `()`, the value the class sets"):
        assert lines[at].count(words) == 1, words
    assert "only when the tuple is not empty (8.1 v1.1103)" in lines[at + 1]
    assert "The exception's message is unchanged" in lines[at + 1]
    assert "`THROTTLE_RECORD_KEYS` (model_routing/monitor.py) gains as its last" in lines[at + 2]
    assert "a downgrade move's `BudgetExceeded`" in lines[at + 3] and "(row HEALTH4)" in lines[at + 3]
    for line in lines[at:at + 5]:
        assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000
    assert sum(line.startswith("- v1.1103 ") for line in lines) == 1


def test_the_block_bounds_v1_837s_sentence_and_v1_1097s_taken_item_is_restated_in_place():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [sub] = [x for x in lines if x.startswith("  - v1.837 the health rule's edges (row T107, ")]  # its words kept
    assert sub.count("A skip is on the attempt records written after it and on an `AllModelsFailed` alone: ") == 1
    [lead] = [x for x in lines if x.startswith(HEAD)]
    assert lead.count("So v1.837's sentence that a skip is on the attempt records written after it and on an "
                      "`AllModelsFailed` alone, and that one after a call's last record before the last refusal's "
                      "`RateLimited` is on no record, throttle record or exception, holds for that `RateLimited` to "
                      "v1.1102 only. ") == 1
    [taken] = [x for x in lines if x.startswith("  - Taken, left to the provider or harness: ")]
    assert taken.count("and a health rule's on a closing `AllModelsFailed` (v1.836) and, from v1.1103, a closing "
                       "`RateLimited` and its throttle record, none of which that call reaches") == 1
    assert taken.count("so in such a call a health rule's skip beside a refusal is on that `RateLimited` and its "
                       "throttle record; ") == 1
    assert "is on no record and on neither exception; " not in taken
    assert taken.endswith("; restated at v1.1103, row HEALTH3, where it said such a skip is on no record and on "
                          "neither exception).")
    for x in (sub, taken):
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6_000


def test_design_8_1_holds_the_v1_1103_bullet_after_v1_878s():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1103 `health_moves` on a throttle record ")]
    assert lines[at - 1].startswith("- v1.878 deadline records (row DEADLINE1b2, 7 v1.878): ")
    assert lines[at + 1] == "" and lines[at + 2] == "Attempt records:"
    assert "with no skip the key is absent, so such a record keeps its v1.1102 bytes" in lines[at]
    assert lines[at].isascii() and len(lines[at].encode("utf-8")) <= 6_000


LINE = ("- v1.1103 (2026-12-24): spec, code and tests (7 and 8.1, row HEALTH3, iter 1078 probe, review iter-1078 nit "
        "6). A `RateLimited` that `.call`'s route loop raises after a health rule skipped an entry carries "
        "`.health_moves`, `()` with none, and its throttle record a `health_moves` key after `throttle_moves` only "
        "after a skip, so a `.call`, a hand-off given no harness or a workflow step that ends on a refusal keeps the "
        "skip.")
CLAUSE = ("v1.1103, spec, code and tests: a `RateLimited` that `.call`'s route loop raises after a health rule "
          "skipped an entry carries `.health_moves`, and its throttle record a `health_moves` key after "
          "`throttle_moves`, so a `.call`, a hand-off given no harness or a workflow step that ends on a refusal keeps "
          "the skip (row HEALTH3)")


def test_the_changelog_ends_with_v1_1103_and_the_status_line_leads_with_it():
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-1] == LINE
    assert line[-2].startswith("- v1.1102 (2026-12-23): ")
    assert sum(x.startswith("- v1.1103 ") for x in line) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1103, 2026-12-24 (" + CLAUSE + "; v1.1102, spec, code and tests: ")
    assert status.endswith("(row FAMEX1)" + END) and "(row CAL3c)" not in status and "; v1.1098, " not in status
    assert status.count("; v1.") == 4 and not any(d in status for d in NO_DASH)
    assert len(status.encode("utf-8")) <= 6000
