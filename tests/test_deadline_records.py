"""DESIGN 7 and 8.1 v1.878 (row DEADLINE1, part DEADLINE1b2): a cut call leaves a record.

To v1.877 a cut was named only on the exception a cut call raised (`.deadline_cut`, 7 v1.876 and v1.877), the last
attempt before it kept `final` false and no record said the call was cut. From v1.878, under a monitor, a `.call` whose
route loop cut one entry or more writes one deadline record, a sixth record kind marked by `deadline_event`, right
before it raises, after every other record of the call: the call's ID, task, flavor, any policy label and tags, then
`deadline_event` `cut`, `deadline_s`, `elapsed_s` and `deadline_cut`. Every reader of a log drops it where it drops
throttle records, so each gives on a log with deadline records what it gives without them.
Committed ahead of the code (v1.878 red commit): every test below that runs a cut call under a monitor, reads
`DEADLINE_RECORD_KEYS` or runs a reader on a log holding a deadline record fails on v1.877, and so do the docstring
test and the spec tests' table read.
"""

import json
from pathlib import Path

import pytest

import model_routing
from model_routing import (AllModelsFailed, BudgetExceeded, Executor, FakeProvider, Policy, RateLimited, demo,
                           delegation_follow, report)
from model_routing import monitor as monitor_module
from test_cache_miss import anomalies, run as run_monitor, stream, watched
from test_executor_deadline import Reads, Ticking, _slow
from test_executor_deadline_raises import _downgrading, _limited
from test_executor_health import MESSAGES, Clock, _called, _down, _executor, _ok, _router
from test_record_keys import JSON_TYPES, scenarios, table
from test_record_mode import DAY2, readers, result

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
KEYS = ["ts", "call_id", "task", "flavor", "policy", "tags", "deadline_event", "deadline_s", "elapsed_s",
        "deadline_cut"]
TS = "2026-12-06T00:00:00Z"  # the now() of test_executor_health.py's executor


def cut_records(records):
    return [rec for rec in records if "deadline_event" in rec]


def holds_its_keys(rec):
    listed = dict(monitor_module.DEADLINE_RECORD_KEYS)
    order = [key for key, _ in monitor_module.DEADLINE_RECORD_KEYS]
    assert all(key in listed for key in rec) and list(rec) == sorted(rec, key=order.index)
    assert all(any(JSON_TYPES[name](rec[key]) for name in listed[key]) for key in rec)
    return True


def _json(records):
    return [json.dumps(record, sort_keys=True) for record in records]


def _failing(clock):
    """f/a's provider call takes 5 s on ``clock`` and fails; f/b and f/c answer."""
    return _executor({"f/a": _slow(clock, 5.0, _down), "f/b": _ok, "f/c": _ok}, clock=clock)


# --- 8.1 v1.878: the table -------------------------------------------------------------------------------------------

def test_the_deadline_table_equals_the_code_list():
    listed = getattr(monitor_module, "DEADLINE_RECORD_KEYS", None)
    assert isinstance(listed, tuple)
    rows = table("Deadline records:")
    assert [(key, types) for key, types, _, _ in rows] == list(listed)
    assert [key for key, _ in listed] == KEYS
    assert all(since == "v1.878" for _, _, since, _ in rows)
    assert "DEADLINE_RECORD_KEYS" not in model_routing.__all__


# --- 7 v1.878: a cut call writes one, last -----------------------------------------------------------------------

def test_a_cut_call_that_raises_all_models_failed_writes_one_record_last():
    clock = Clock()
    executor, provider, log, _ = _failing(clock)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    attempt, rec = log.records
    assert (attempt["model"], attempt["final"], attempt["outcome"]) == ("f/a", False, "error")
    assert list(rec) == [key for key in KEYS if key != "policy"] and holds_its_keys(rec)
    assert rec == {"ts": TS, "call_id": "c0", "task": "o", "flavor": "cost_effective", "tags": {},
                   "deadline_event": "cut", "deadline_s": 3.0, "elapsed_s": 5.0, "deadline_cut": ["f/b", "f/c"]}
    assert rec["deadline_cut"] == list(raised.value.deadline_cut) and _called(provider) == ["f/a"]
    assert clock.reads == 5  # as at v1.876: the record takes no clock read of its own


def test_a_cut_before_the_first_entry_writes_the_record_alone():
    clock = Reads(10.0, 14.0)  # the start read, the read before f/a
    executor, provider, log, _ = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok}, clock=clock)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=4)
    assert raised.value.attempts == () and raised.value.deadline_cut == ("f/a", "f/b", "f/c")
    [rec] = log.records
    assert holds_its_keys(rec) and (rec["elapsed_s"], rec["deadline_cut"]) == (4.0, ["f/a", "f/b", "f/c"])
    assert type(rec["deadline_s"]) is float and json.dumps(rec["deadline_s"]) == "4.0"  # an int deadline, as a float
    assert provider.calls == [] and clock.reads == 2


def test_a_cut_call_that_raises_rate_limited_writes_it_after_the_throttle_record():
    clock = Ticking()  # start 0, before f/a 1, f/a's reads 2 and 3, before f/b 4, before f/c 5
    executor, provider, log, _ = _limited(clock)
    with pytest.raises(RateLimited) as raised:
        executor.call("o", MESSAGES, deadline_s=4.5)
    attempt, throttle, rec = log.records
    assert attempt["model"] == "f/a" and attempt["final"] is False and throttle["throttle_event"] == "refused"
    assert sorted(throttle) == ["attempts", "call_id", "flavor", "tags", "task", "throttle_event", "throttle_moves",
                                "ts"]
    assert holds_its_keys(rec) and rec == {"ts": TS, "call_id": "c0", "task": "o", "flavor": "cost_effective",
                                           "tags": {}, "deadline_event": "cut", "deadline_s": 4.5, "elapsed_s": 5.0,
                                           "deadline_cut": ["f/c"]}
    assert rec["call_id"] == raised.value.call_id and rec["deadline_cut"] == list(raised.value.deadline_cut)
    assert clock.reads == 6


def test_a_cut_call_that_raises_a_pending_downgrade_move_writes_it_after_the_budget_record():
    clock = Reads(0.0, 0.0, 5.0)  # the start read, before f/a, before f/b
    executor, provider, log, _ = _downgrading(clock)
    with pytest.raises(BudgetExceeded) as raised:
        executor.call("o", MESSAGES, prompt_tokens=1000, deadline_s=3.0)
    budget, rec = log.records
    assert (budget["budget_event"], budget["model"]) == ("refused", "f/a")
    assert holds_its_keys(rec) and (rec["elapsed_s"], rec["deadline_cut"]) == (5.0, ["f/b", "f/c"])
    assert raised.value.deadline_cut == ("f/b", "f/c") and provider.calls == [] and clock.reads == 3


def test_a_call_under_a_named_policy_with_tags_writes_them_on_its_record():
    clock = Clock()  # cost_blind routes f/c, f/b, f/a: f/c fails after 5 s, so f/b and f/a are cut
    slow = _slow(clock, 5.0, _down)
    executor, provider, log, _ = _executor({"f/a": slow, "f/b": slow, "f/c": slow}, clock=clock)
    tags = {"team": "a"}
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, "cost_blind", tags=tags, policy=Policy(name="tenant-1"), deadline_s=3.0)
    rec = log.records[-1]
    assert list(rec) == KEYS and holds_its_keys(rec)
    assert (rec["flavor"], rec["policy"], rec["tags"]) == ("cost_blind", "tenant-1", {"team": "a"})
    assert rec["tags"] is not tags and rec["policy"] == log.records[0]["policy"]
    assert rec["deadline_cut"] == ["f/b", "f/a"] and _called(provider) == ["f/c"]


def test_two_cut_calls_write_one_record_each_under_its_own_id():
    clock = Clock()
    executor, provider, log, _ = _failing(clock)
    for _ in range(2):
        with pytest.raises(AllModelsFailed):
            executor.call("o", MESSAGES, deadline_s=3.0)
    assert [(r["call_id"], r["deadline_event"]) for r in cut_records(log.records)] == [("c0", "cut"), ("c1", "cut")]
    assert [r["call_id"] for r in log.records] == ["c0", "c0", "c1", "c1"]


# --- 7 v1.878: no record without a cut -----------------------------------------------------------------------------

def test_a_deadline_not_reached_writes_no_record_and_keeps_every_record_as_without_one():
    for script in ({"f/a": _down, "f/b": _ok, "f/c": _ok}, {"f/a": _down, "f/b": _down, "f/c": _down}):
        logs = []
        for deadline in ({"deadline_s": 100.0}, {}):
            executor, provider, log, _ = _executor(dict(script))
            try:
                executor.call("o", MESSAGES, **deadline)
            except AllModelsFailed as exc:
                assert exc.deadline_cut == ()
            logs.append(log.records)
        assert cut_records(logs[0]) == [] and _json(logs[0]) == _json(logs[1]) and logs[0]


def test_a_pending_move_or_refusal_with_no_cut_writes_no_record():
    executor, provider, log, _ = _downgrading(Clock())
    with pytest.raises(BudgetExceeded):
        executor.call("o", MESSAGES, prompt_tokens=1000, deadline_s=100.0)
    limited, _, limited_log, _ = _limited(Clock())
    with pytest.raises(RateLimited):
        limited.call("o", MESSAGES, deadline_s=100.0)
    assert cut_records(log.records) == [] and cut_records(limited_log.records) == []
    assert len(log.records) == 3 and limited_log.records[-1]["throttle_event"] == "refused"


def test_no_record_without_a_monitor_and_the_exception_is_v1_877_s():
    clock = Clock()
    executor = Executor(_router(), FakeProvider({"f/a": _slow(clock, 5.0, _down), "f/b": _ok, "f/c": _ok}),
                        clock=clock, id_factory=lambda: "c0")
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert raised.value.deadline_cut == ("f/b", "f/c") and clock.reads == 5
    assert str(raised.value) == "all 1 routed models failed for task 'o'; 2 not tried past the deadline"


class Refusing:
    """A monitor whose ``record`` raises on a deadline record, keeping every other record it is given."""

    def __init__(self):
        self.records = []

    def record(self, rec):
        if "deadline_event" in rec:
            raise OSError("log full")
        self.records.append(rec)


def test_an_exception_the_monitor_raises_writing_it_propagates_in_place_of_the_call_s():
    clock = Clock()
    log = Refusing()
    executor = Executor(_router(), FakeProvider({"f/a": _slow(clock, 5.0, _down), "f/b": _ok, "f/c": _ok}),
                        monitor=log, clock=clock, now=lambda: TS, id_factory=lambda: "c0")
    with pytest.raises(OSError, match="log full"):
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert [(r["model"], r["final"]) for r in log.records] == [("f/a", False)]


# --- 8.1 v1.878: every reader passes deadline records by -------------------------------------------------------------

def marks(clean):
    """Deadline records: one on a call of the log, one on a day no record has, one of another task."""
    first = next((rec["call_id"] for rec in clean if isinstance(rec.get("call_id"), str)), "none")
    base = {"ts": "2026-11-25T00:00:00Z", "call_id": first, "task": "t", "flavor": "cost_effective",
            "tags": {"team": "a"}, "deadline_event": "cut", "deadline_s": 3.0, "elapsed_s": 5.0,
            "deadline_cut": ["x/small"]}
    return [base, dict(base, ts=DAY2, call_id="mode-1", policy="p", elapsed_s=3.0),
            dict(base, call_id="deadline-3", task="other", flavor="cost_blind", tags={})]


def mixed(records):
    found = marks(records)
    return [found[0]] + records[:1] + [found[1]] + records[1:] + [found[2]]


@pytest.fixture(scope="module")
def logs(tmp_path_factory):
    return scenarios(tmp_path_factory.mktemp("deadline-records"))


@pytest.mark.parametrize("reader", list(readers([])))
def test_each_reader_gives_on_a_log_with_deadline_records_what_it_gives_without_them(logs, reader):
    differ, filled = [], []
    for name, clean in logs.items():
        fn = readers(clean)[reader]
        found = result(fn, clean)
        if result(fn, mixed(clean)) != found:
            differ.append(name)
        if found[0] == "ok" and found[1]:
            filled.append(name)
    assert differ == []
    assert filled


def test_report_with_anomalies_or_rate_limited_and_delegation_follow_pass_them_by(logs):
    for clean in logs.values():
        for by in ("model", "task"):
            assert result(lambda r: report(r, by=by, anomalies=True), mixed(clean)) == result(
                lambda r: report(r, by=by, anomalies=True), clean)
        for by in ("task", "flavor", "policy", "tag:team"):
            assert result(lambda r: report(r, by=by, rate_limited=True), mixed(clean)) == result(
                lambda r: report(r, by=by, rate_limited=True), clean)
        assert delegation_follow(mixed(clean)) == delegation_follow(clean)


def test_the_demo_s_filter_and_a_watching_monitor_pass_them_by(logs):
    clean = logs["plain"]
    assert demo._attempts(mixed(clean)) == demo._attempts(clean) and demo._attempts(clean)
    records = stream([800] * 20 + [0] * 10)
    plain, marked = watched(), watched()
    run_monitor(plain, records)
    run_monitor(marked, mixed(records))
    assert anomalies(marked.records) == anomalies(plain.records) and len(anomalies(plain.records)) == 1
    assert len(cut_records(marked.records)) == 3 and marked._windows.keys() == plain._windows.keys()


def test_a_real_log_reports_the_attempts_alone():
    clock = Clock()
    executor, provider, log, _ = _executor({"f/a": _slow(clock, 5.0, _down), "f/b": _ok, "f/c": _ok}, clock=clock)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, deadline_s=3.0)  # f/a fails after 5 s; f/b and f/c are cut
    executor.call("o", MESSAGES)  # f/a fails at once, f/b answers
    assert len(cut_records(log.records)) == 1 and len(log.records) == 4
    rows = report(log.records)
    assert rows == report([r for r in log.records if "deadline_event" not in r]) and rows


# --- the documents ---------------------------------------------------------------------------------------------------

def test_the_docstring_names_the_record():
    doc = " ".join(Executor.call.__doc__.split())
    assert ("From v1.878, under a monitor, a cut call writes one deadline record right before it raises, after every "
            "other record of the call (DESIGN 7 and 8.1 v1.878); the last attempt before a cut keeps ``final`` "
            "false.") in doc
    assert "in this version no record names the cut" not in doc


def _seven():
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring")].rstrip("\n").split("\n")


def test_design_7_holds_the_v1_878_bullet_after_v1_877_s():
    # named test_design_7_ends_with_the_v1_878_bullet_after_v1_877_s, with lines[at:], until v1.884
    # (row DEADLINE1c2), whose bullet follows it
    lines = _seven()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.878 ")]
    assert lines[at - 1].startswith("  - Tests (tests/test_executor_deadline_raises.py): ")
    block = lines[at:at + 3]
    assert len(block) == 3 and lines[at + 3].startswith("- v1.884 the time left reaches the provider ")
    assert block[0].startswith("- v1.878 a cut leaves a record (row DEADLINE1, part DEADLINE1b2): ")
    for words in ("writes one deadline record (8.1 v1.878) right before it raises, after every other record of the "
                  "call, the throttle record written before a `RateLimited` raises (v1.814) included",
                  "a pending downgrade move's `BudgetExceeded`, the last refusal's `RateLimited` or `AllModelsFailed`",
                  "`deadline_event` `cut`, `deadline_s` the call's deadline as a float, `elapsed_s` the route loop's "
                  "read that cut less the call's first read",
                  "a list equal to the raised exception's `.deadline_cut`",
                  "It takes no clock read of its own",
                  "A call whose deadline cut no entry, a call without a deadline and the other call methods write none",
                  "an exception the monitor raises writing it propagates in place of the call's own"):
        assert block[0].count(words) == 1, words
    assert block[1].startswith("  - Stated limits: the last attempt before a cut keeps `final` false, ")
    assert "v1.877 bytes and count" in block[1] and "none counts cut calls in this version" in block[1]
    assert block[2].startswith("  - Tests (tests/test_deadline_records.py): ")
    assert all(len(line.encode("utf-8")) <= 6_000 and line.isascii() for line in block)
    assert not any(d in line for line in block for d in NO_DASH)


def test_8_1_names_the_deadline_record_its_readers_and_its_place():
    design = DESIGN.read_text(encoding="utf-8")
    eight1 = design[design.index("### 8.1 "):design.index("### 8.2 ")]
    bullet_81 = "- v1.878 deadline records (row DEADLINE1b2, 7 v1.878): "
    [bullet] = [line for line in eight1.splitlines() if line.startswith(bullet_81)]
    for clause in ("a record with a `deadline_event` key is a deadline record",
                   "neither an attempt, a budget, a mode, an anomaly nor a throttle record",
                   "The sixth table below, Deadline records, after the Throttle records table",
                   "model_routing/monitor.py holds the table as `DEADLINE_RECORD_KEYS`",
                   "Every reader of a monitor log drops each record with a `deadline_event` key where it drops "
                   "throttle records (v1.814)",
                   "`rate_limited` (which counts throttle records alone)"):
        assert bullet.count(clause) == 1, clause
    lines = eight1.splitlines()
    assert lines[lines.index(bullet) - 1].startswith("- v1.836 `health_moves` (array), ")
    assert eight1.index(bullet_81) < eight1.index("\nAttempt records:\n")
    assert eight1.index("\nThrottle records:\n") < eight1.index("\nDeadline records:\n")
    assert eight1.rstrip("\n").endswith("| `deadline_cut` | array | every deadline record: the entries not started, in "
                                        "route order | v1.878 |")
    assert bullet.isascii() and not any(d in bullet for d in NO_DASH)


def test_changelog_holds_v1_878_and_the_status_line_no_longer_does():
    # named test_changelog_and_status_lead_with_v1_878 until v1.879 (row DEADLINE1c1), whose line follows it
    # and whose clause leads; named ..._and_its_clause_comes_second_in_the_status_line until v1.882 (row T128),
    # whose clause pushed v1.877's off, so v1.878's ended the line; named
    # test_changelog_holds_v1_878_and_its_clause_ends_the_status_line until v1.883 (row T129), whose clause
    # pushed v1.878's off
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-152]
    assert last.startswith("- v1.878 (2026-12-09): spec, code and tests (7, 8.1, row DEADLINE1b, part DEADLINE1b2). ")
    assert "`deadline_event` `cut`" in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1029, 2026-12-18 (v1.1029, ")
    assert "(row DEADLINE1b2)" not in status and "; v1.878, " not in status
    assert "; v1.877, " not in status and status.count("; v1.") == 4
