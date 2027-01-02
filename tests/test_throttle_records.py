"""DESIGN 7 and 8.1 v1.814 (row BUDGET4, part BUDGET4b): a call the rate limiter refuses whole writes one record.

Until v1.813 a call whose every entry or pair the limiter refused wrote no record, so a monitor reading the log could
not see it, and only the raised `RateLimited` named it, from v1.813 with its `.call_id`. From v1.814, under a monitor,
a call that raises its own `RateLimited` (`.call`, `.call_pair`, `.call_delegated` with or without a `harness`, a
`.call_workflow` step) writes one throttle record, a fifth record kind marked by `throttle_event`, right before it
raises: refused whole it writes exactly that one, refused after attempts that did not answer it writes it after their
records. Every reader of a log drops it, so each gives on a log with throttle records what it gives without them.
Committed ahead of the code (v1.814 red commit): every test below that runs an executor under a limiter, reads
`THROTTLE_RECORD_KEYS` or runs a reader on a log holding a throttle record fails on v1.813.
From row T96 (review iter-715 should-fix 1, nits 1 and 2), tests only, two more of 7 and 8.1 v1.814's claims by
behaviour: a monitor whose `record` raises writing the throttle record makes `.call` and `.call_pair` raise that
exception in place of the `RateLimited` (7), the records it stored before kept, each `final` false; and a change to
the raised refusal's `throttle_moves` after the raise leaves the record's moves as written, since the record holds
copies (8.1).
"""

from pathlib import Path

import pytest

import model_routing
from model_routing import (AllModelsFailed, Executor, FakeProvider, Monitor, Policy, ProcedureResult, RateLimited,
                           demo, delegation_follow, report)
from model_routing import monitor as monitor_module
from test_cache_miss import anomalies, run as run_monitor, stream, watched
from test_call_delegated_pair import BRIEF as PAIR_BRIEF, decide
from test_call_pair import LEAVES as PAIR_LEAVES, ROOTS as PAIR_ROOTS, harness
from test_delegated_rate_limits import BRIEF, _decision
from test_delegated_rate_limits import _executor as delegated_executor
from test_executor_rate_limits import _call as shadow_call, _executor as shadow_executor
from test_pair_rate_limits import FIRST, MESSAGES as PAIR_MESSAGES, SECOND, THIRD
from test_pair_rate_limits import executor as pair_executor, limiter as pair_limiter
from test_procedure_rate_limits import SMALL, _two_calls
from test_procedure_rate_limits import _call as procedure_call, _executor as procedure_executor
from test_procedure_rate_limits import _proc as procedure, _refusing as procedure_refusing
from test_rate_limited_trace import MESSAGES, SIZE, _executor, _fail, _limiter, _ok, _router
from test_record_keys import JSON_TYPES, scenarios, table
from test_record_mode import DAY2, readers, result
from test_select_pair import router as pair_router
from test_workflow_rate_limits import _executor as workflow_executor, _limiter as workflow_limiter, _run

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
KEYS = ["ts", "call_id", "task", "flavor", "policy", "tags", "throttle_event", "attempts", "throttle_moves"]
BULLET_7 = "  - v1.814 a call refused whole leaves a record (row BUDGET4, part BUDGET4b): "
BULLET_81 = "- v1.814 throttle records (row BUDGET4b, 7 v1.814): "
TS = "2026-12-04T00:00:00Z"  # the now() of test_rate_limited_trace.py's executor


def throttled(records):
    return [rec for rec in records if "throttle_event" in rec]


def holds_its_keys(rec):
    listed = dict(monitor_module.THROTTLE_RECORD_KEYS)
    order = [key for key, _ in monitor_module.THROTTLE_RECORD_KEYS]
    assert all(key in listed for key in rec) and list(rec) == sorted(rec, key=order.index)
    assert all(any(JSON_TYPES[name](rec[key]) for name in listed[key]) for key in rec)
    return True


def _all_refused():
    return _limiter({"f/a": {"rpm_limit": 1}, "f/b": {"rpm_limit": 1}, "f/c": {"tpm_limit": 10 ** 6}}, batch_share=0)


# --- 8.1 v1.814: the table -------------------------------------------------------------------------------------------

def test_the_throttle_table_equals_the_code_list():
    listed = getattr(monitor_module, "THROTTLE_RECORD_KEYS", None)
    assert isinstance(listed, tuple)
    rows = table("Throttle records:")
    assert [(key, types) for key, types, _, _ in rows] == list(listed)
    # from v1.1103 (row HEALTH3) the list and the table end with `health_moves`, after the nine of v1.814
    assert [key for key, _ in listed] == KEYS + ["health_moves"]
    assert all(since == "v1.814" for _, _, since, _ in rows[:-1]) and rows[-1][2] == "v1.1103"
    assert "THROTTLE_RECORD_KEYS" not in model_routing.__all__


# --- 7 v1.814: .call -------------------------------------------------------------------------------------------------

def test_a_call_refused_whole_writes_one_record_holding_its_keys_in_order():
    executor, provider, log = _executor(_all_refused())
    with pytest.raises(RateLimited) as caught:
        executor.call("b", MESSAGES, prompt_tokens=SIZE)
    [rec] = log.records
    assert list(rec) == [key for key in KEYS if key != "policy"] and holds_its_keys(rec)
    assert rec == {"ts": TS, "call_id": "c0", "task": "b", "flavor": "cost_effective", "tags": {},
                   "throttle_event": "refused", "attempts": 0,
                   "throttle_moves": [dict(move) for move in caught.value.throttle_moves]}
    assert len(rec["throttle_moves"]) == 3 and rec["call_id"] == caught.value.call_id and provider.calls == []
    assert all(move is not own for move, own in zip(rec["throttle_moves"], caught.value.throttle_moves))


def test_two_calls_refused_whole_write_one_record_each_under_its_own_id():
    executor, provider, log = _executor(_all_refused())
    for _ in range(2):
        with pytest.raises(RateLimited):
            executor.call("b", MESSAGES, prompt_tokens=SIZE)
    assert [(r["call_id"], r["throttle_event"], r["attempts"]) for r in log.records] == [
        ("c0", "refused", 0), ("c1", "refused", 0)]


def test_a_call_under_a_named_policy_with_tags_writes_them_on_its_record():
    executor, provider, log = _executor(_all_refused())
    tags = {"team": "a"}
    with pytest.raises(RateLimited):
        executor.call("b", MESSAGES, "cost_blind", tags=tags, prompt_tokens=SIZE, policy=Policy(name="tenant-1"))
    [rec] = log.records
    assert list(rec) == KEYS and holds_its_keys(rec)
    assert (rec["flavor"], rec["policy"], rec["tags"]) == ("cost_blind", "tenant-1", {"team": "a"})
    assert rec["tags"] is not tags


def test_a_call_refused_after_an_error_writes_its_record_after_the_error_s():
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/c": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    limiter.reserve("f/c", 0)
    executor, provider, log = _executor(limiter, {"f/a": _ok, "f/b": _fail, "f/c": _ok})
    with pytest.raises(RateLimited) as caught:
        executor.call("o", MESSAGES, prompt_tokens=SIZE)
    error, rec = log.records
    assert (error["model"], error["outcome"], error["final"]) == ("f/b", "error", False)
    assert error["call_id"] == rec["call_id"] == caught.value.call_id == "c0"
    assert (rec["throttle_event"], rec["attempts"]) == ("refused", 1) and holds_its_keys(rec)
    assert [m["model"] for m in rec["throttle_moves"]] == ["f/a", "f/c"]


def test_no_record_without_a_monitor_and_the_refusal_is_v1_813_s():
    executor = Executor(_router(), FakeProvider({"f/a": _ok, "f/b": _ok, "f/c": _ok}), clock=lambda: 0.0,
                        id_factory=lambda: "c0", rate_limiter=_all_refused())
    with pytest.raises(RateLimited) as caught:
        executor.call("b", MESSAGES, prompt_tokens=SIZE)
    assert caught.value.call_id == "c0" and caught.value.attempts == () and len(caught.value.throttle_moves) == 3


def test_the_records_of_calls_with_no_limiter_and_with_one_that_refuses_nothing_are_equal():
    logs = []
    for limiter in (None, _limiter({"f/a": {"rpm_limit": 100}})):
        executor, provider, log = _executor(limiter, {"f/a": _fail, "f/b": _ok, "f/c": _ok})
        executor.call("o", MESSAGES, prompt_tokens=SIZE)
        executor.call("b", MESSAGES, prompt_tokens=SIZE)
        logs.append(log.records)
    assert logs[0] == logs[1] and len(logs[0]) == 4 and throttled(logs[0]) == []


# --- 7 v1.814: what writes none --------------------------------------------------------------------------------------

def test_an_error_after_a_refusal_ends_in_all_models_failed_and_writes_no_throttle_record():
    limiter = _limiter({"f/a": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    executor, provider, log = _executor(limiter, {"f/a": _ok, "f/b": _fail, "f/c": _fail})
    with pytest.raises(AllModelsFailed) as caught:
        executor.call("o", MESSAGES, prompt_tokens=SIZE)
    assert not isinstance(caught.value, RateLimited)
    assert [r["model"] for r in log.records] == ["f/b", "f/c"] and throttled(log.records) == []


def test_a_refusal_raised_into_a_procedure_s_fn_writes_no_throttle_record():
    def catching(value, call):
        try:
            call(SMALL)
        except RateLimited:
            return ProcedureResult("handled")
        return ProcedureResult("called")

    executor, provider, log = procedure_executor(procedure_refusing())
    assert procedure_call(executor, "t", [procedure(catching)]).text == "handled"
    assert throttled(log.records) == [] and [r["call_id"] for r in log.records] == ["c0"]
    executor, provider, log = procedure_executor(procedure_refusing())
    with pytest.raises(AllModelsFailed):
        procedure_call(executor, "t", [procedure(_two_calls)], exclude_models=["f/b"])
    assert throttled(log.records) == []


def test_a_shed_shadow_writes_no_record():
    executor, provider, log = shadow_executor(_limiter({"f/b": {"rpm_limit": 2}}))
    shadow_call(executor, "s")
    shadow_call(executor, "s")  # its shadow is refused by the batch share and shed
    assert [(r["model"], r["shadow"]) for r in log.records] == [("f/a", False), ("f/b", True), ("f/a", False)]
    assert throttled(log.records) == []


# --- 7 v1.814: .call_pair and .call_delegated ------------------------------------------------------------------------

def test_a_pair_call_refused_whole_and_one_refused_after_errors_write_one_record_each():
    lim = pair_limiter({"r/strong": {"rpm_limit": 1}, "r/good": {"rpm_limit": 1}}, batch_share=0)
    ex, monitor = pair_executor(lim, pair_router(batchable=True))
    with pytest.raises(RateLimited) as whole:
        ex.call_pair("t", PAIR_ROOTS, PAIR_LEAVES, PAIR_MESSAGES, harness([]), tags={"team": "a"})
    [rec] = monitor.records
    assert (rec["call_id"], rec["task"], rec["tags"], rec["attempts"]) == ("call-0", "t", {"team": "a"}, 0)
    assert rec["throttle_moves"] == [dict(move) for move in whole.value.throttle_moves] and holds_its_keys(rec)

    lim = pair_limiter({"r/good": {"rpm_limit": 1}})
    lim.reserve("r/good", 0)
    ex, monitor = pair_executor(lim)
    with pytest.raises(RateLimited) as after:
        ex.call_pair("t", PAIR_ROOTS, PAIR_LEAVES, PAIR_MESSAGES,
                     harness([], {FIRST: "outage", SECOND: "outage"}))
    *errors, rec = monitor.records
    assert [r["model"] for r in errors] == [FIRST, SECOND] and [r["final"] for r in errors] == [False, False]
    assert (rec["call_id"], rec["attempts"], rec["throttle_moves"][-1]["entry"]) == ("call-0", 2, THIRD)
    assert after.value.call_id == rec["call_id"] and holds_its_keys(rec)


def test_a_hand_off_refused_whole_writes_one_record_with_or_without_a_harness():
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/b": {"rpm_limit": 1}}, batch_share=0)
    executor, provider, log = delegated_executor(limiter)
    decision = _decision(executor, "b")
    with pytest.raises(RateLimited) as plain:
        executor.call_delegated(decision, BRIEF)
    [rec] = log.records
    assert (rec["call_id"], rec["attempts"]) == (plain.value.call_id, 0) and "policy" not in rec
    assert rec["tags"]["delegated"] == "true" and rec["tags"]["parent"] == decision.parent and holds_its_keys(rec)

    d = decide()
    lim = pair_limiter({"r/strong": {"rpm_limit": 1}, "r/good": {"rpm_limit": 1}})
    lim.reserve("r/strong", 0)
    lim.reserve("r/good", 0)
    ex, monitor = pair_executor(lim, pair_router(solo=False))
    with pytest.raises(RateLimited) as paired:
        ex.call_delegated(d, PAIR_BRIEF, harness=harness([]))
    [rec] = monitor.records
    assert (rec["call_id"], rec["attempts"]) == (paired.value.call_id, 0)
    assert rec["tags"]["delegated"] == "true" and rec["tags"]["parent"] == d.parent and holds_its_keys(rec)


# --- 7 v1.814: a .call_workflow step ---------------------------------------------------------------------------------

def test_a_refused_workflow_step_writes_its_record_under_its_own_call_id():
    limiter = workflow_limiter({"f/small": {"rpm_limit": 1}, "f/large": {"rpm_limit": 1}})
    limiter.reserve("f/large", 0)
    executor, provider, log = workflow_executor(limiter)
    with pytest.raises(RateLimited) as caught:
        _run(executor)
    extract, rec = log.records
    assert (extract["task"], extract["call_id"]) == ("extract", "id1")
    assert (rec["task"], rec["call_id"], rec["attempts"]) == ("check", "id2", 0) and holds_its_keys(rec)
    assert rec["tags"]["workflow"] == extract["tags"]["workflow"] and rec["tags"]["workflow_run"] == "id0"
    assert caught.value.run.run_id == "id0" and caught.value.call_id == "id2"


# --- 7 and 8.1 v1.814 by behaviour (row T96): the monitor's exception and the record's copies ------------------------

class LogDown(Exception):
    """What `Failing` raises writing a throttle record, a type no part of the executor raises."""


class Failing(Monitor):
    """A monitor whose log write fails on a throttle record: `tries` counts those writes, and it stores every other."""

    def __init__(self):
        super().__init__()
        self.tries = 0

    def record(self, rec):
        if "throttle_event" in rec:
            self.tries += 1
            raise LogDown("the log is full")
        super().record(rec)


def test_an_exception_the_monitor_raises_writing_the_record_reaches_the_caller_of_call_in_place_of_rate_limited():
    executor, provider, log = _executor(_all_refused())
    executor.monitor = failing = Failing()
    with pytest.raises(LogDown):
        executor.call("b", MESSAGES, prompt_tokens=SIZE)
    assert (failing.tries, failing.records, provider.calls, log.records) == (1, [], [], [])

    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/c": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    limiter.reserve("f/c", 0)
    executor, provider, log = _executor(limiter, {"f/a": _ok, "f/b": _fail, "f/c": _ok})
    executor.monitor = failing = Failing()
    with pytest.raises(LogDown):
        executor.call("o", MESSAGES, prompt_tokens=SIZE)
    [error] = failing.records
    assert (error["model"], error["outcome"], error["final"], error["call_id"]) == ("f/b", "error", False, "c0")
    assert failing.tries == 1 and [model for model, _ in provider.calls] == ["f/b"]


def test_an_exception_the_monitor_raises_writing_the_record_reaches_the_caller_of_call_pair_in_place_of_rate_limited():
    lim = pair_limiter({"r/strong": {"rpm_limit": 1}, "r/good": {"rpm_limit": 1}}, batch_share=0)
    ex, monitor = pair_executor(lim, pair_router(batchable=True))
    ex.monitor = failing = Failing()
    calls = []
    with pytest.raises(LogDown):
        ex.call_pair("t", PAIR_ROOTS, PAIR_LEAVES, PAIR_MESSAGES, harness(calls))
    assert (failing.tries, failing.records, calls, monitor.records) == (1, [], [], [])

    lim = pair_limiter({"r/good": {"rpm_limit": 1}})
    lim.reserve("r/good", 0)
    ex, monitor = pair_executor(lim)
    ex.monitor = failing = Failing()
    with pytest.raises(LogDown):
        ex.call_pair("t", PAIR_ROOTS, PAIR_LEAVES, PAIR_MESSAGES, harness([], {FIRST: "outage", SECOND: "outage"}))
    assert [(r["model"], r["outcome"], r["final"]) for r in failing.records] == [
        (FIRST, "error", False), (SECOND, "error", False)]
    assert failing.tries == 1 and {r["call_id"] for r in failing.records} == {"call-0"}


def test_a_change_to_the_raised_refusal_s_moves_leaves_the_record_s_as_written():
    executor, provider, log = _executor(_all_refused())
    with pytest.raises(RateLimited) as called:
        executor.call("b", MESSAGES, prompt_tokens=SIZE)
    lim = pair_limiter({"r/strong": {"rpm_limit": 1}, "r/good": {"rpm_limit": 1}}, batch_share=0)
    ex, monitor = pair_executor(lim, pair_router(batchable=True))
    with pytest.raises(RateLimited) as paired:
        ex.call_pair("t", PAIR_ROOTS, PAIR_LEAVES, PAIR_MESSAGES, harness([]))
    for refusal, [rec] in ((called.value, log.records), (paired.value, monitor.records)):
        written = [dict(move) for move in rec["throttle_moves"]]
        assert written == [dict(move) for move in refusal.throttle_moves] and len(written) >= 2
        for move in refusal.throttle_moves:
            move["model"], move["limit"], move["seen"] = "x/changed", "tpm_limit", True
        assert rec["throttle_moves"] == written
        assert all(move["model"] == "x/changed" for move in refusal.throttle_moves)


# --- 8.1 v1.814: every reader passes throttle records by -------------------------------------------------------------

def marks(clean):
    """Throttle records: one on a call of the log, one audited on a day no record has, one of another task."""
    first = next((rec["call_id"] for rec in clean if isinstance(rec.get("call_id"), str)), "none")
    base = {"ts": "2026-11-25T00:00:00Z", "call_id": first, "task": "t", "flavor": "cost_effective",
            "tags": {"team": "a"}, "throttle_event": "refused", "attempts": 0,
            "throttle_moves": [{"entry": "x/small", "model": "x/small", "limit": "rpm_limit", "batch": False}]}
    return [base, dict(base, ts=DAY2, call_id="mode-1", policy="p", attempts=1),
            dict(base, call_id="throttle-3", task="other", flavor="cost_blind", tags={})]


def mixed(records):
    found = marks(records)
    return [found[0]] + records[:1] + [found[1]] + records[1:] + [found[2]]


@pytest.fixture(scope="module")
def logs(tmp_path_factory):
    return scenarios(tmp_path_factory.mktemp("throttle-records"))


@pytest.mark.parametrize("reader", list(readers([])))
def test_each_reader_gives_on_a_log_with_throttle_records_what_it_gives_without_them(logs, reader):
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


def test_report_with_anomalies_and_delegation_follow_pass_them_by(logs):
    for clean in logs.values():
        for by in ("model", "task"):
            assert result(lambda r: report(r, by=by, anomalies=True), mixed(clean)) == result(
                lambda r: report(r, by=by, anomalies=True), clean)
        assert delegation_follow(mixed(clean)) == delegation_follow(clean)


def test_the_demo_s_filter_and_a_watching_monitor_pass_them_by(logs):
    clean = logs["plain"]
    assert demo._attempts(mixed(clean)) == demo._attempts(clean) and demo._attempts(clean)
    records = stream([800] * 20 + [0] * 10)
    plain, marked = watched(), watched()
    run_monitor(plain, records)
    run_monitor(marked, mixed(records))
    assert anomalies(marked.records) == anomalies(plain.records) and len(anomalies(plain.records)) == 1
    assert len(throttled(marked.records)) == 3 and marked._windows.keys() == plain._windows.keys()


def test_a_real_log_reports_the_answered_calls_alone():
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/b": {"rpm_limit": 1}, "f/c": {"rpm_limit": 1}}, batch_share=0)
    executor, provider, log = _executor(limiter)
    executor.call("o", MESSAGES, prompt_tokens=SIZE)  # f/a answers
    with pytest.raises(RateLimited):
        executor.call("b", MESSAGES, prompt_tokens=SIZE)  # f/b and f/c refused by the batch share 0, f/a by its limit
    assert len(throttled(log.records)) == 1 and len(log.records) == 2
    assert report(log.records) == report([r for r in log.records if "throttle_event" not in r])


# --- the spec --------------------------------------------------------------------------------------------------------

def test_design_7_holds_v1_814_and_says_what_writes_one():
    # one further from the end from v1.818 (row BUDGET6), whose sub-bullet ends 7
    # named test_design_7_ends_with_v1_814_and_says_what_writes_one until v1.816 (row BUDGET5), whose sub-bullet
    # follows it and ends 7, so each index below is one further from the end
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring and cost attribution")]
    lines = seven.rstrip("\n").split("\n")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # one further from the end of 7 from v1.873 (row BUDGET7a), whose sub-bullet follows v1.821's
    # forty-one further from the end of 7 from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), whose
    # bullets
    # and sub-bullets end it
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    assert lines[-63].startswith(BULLET_7) and design.count(BULLET_7) == 1
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-64].startswith("  - v1.813 a refused call's ID (row BUDGET4, part BUDGET4a): ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # forty-one further from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), one from v1.873 (row BUDGET7a)
    last = lines[-63]
    for clause in ("writes one throttle record (8.1 v1.814) right before it raises, after every other record of the "
                   "call, so a call refused whole, which wrote none to v1.813, writes exactly this one",
                   "writes one too, after their records and joined to them by its `call_id`, its `attempts` their "
                   "number",
                   "Nothing else writes one: a `RateLimited` raised into a procedure's `fn` (v1.795), a shed shadow "
                   "(v1.792), a call ended by `AllModelsFailed` after a refusal or by a `BudgetExceeded` (v1.808)",
                   "An exception the monitor raises writing it propagates in place of the `RateLimited`",
                   "`report` counts them from row BUDGET4c",
                   "so every decision, record, budget record and exception keeps its v1.813 bytes",
                   "Tests (tests/test_throttle_records.py)"):
        assert last.count(clause) == 1, clause
    assert last.isascii() and "\u2014" not in last and "\u2013" not in last


def test_8_1_names_the_throttle_record_its_readers_and_its_place():
    design = DESIGN.read_text(encoding="utf-8")
    eight1 = design[design.index("### 8.1 "):design.index("### 8.2 ")]
    [bullet] = [line for line in eight1.splitlines() if line.startswith(BULLET_81)]
    for clause in ("a record with a `throttle_event` key is a throttle record",
                   "model_routing/monitor.py holds the table as `THROTTLE_RECORD_KEYS`",
                   "Every reader of a monitor log drops each record with a `throttle_event` key where it drops "
                   "anomaly records (8.3 v1.692)",
                   "until row BUDGET4c's `report` counts them"):
        assert bullet.count(clause) == 1, clause
    assert eight1.index(BULLET_81) < eight1.index("\nAttempt records:\n")
    assert eight1.index("\nAnomaly records:\n") < eight1.index("\nThrottle records:\n")
    assert bullet.isascii() and "\u2014" not in bullet and "\u2013" not in bullet


def test_the_changelog_holds_v1_814_and_its_clause_left_the_status_line():
    # one further from the end from v1.820 (row DOC67), whose CHANGELOG line ends the file
    # named test_the_changelog_and_the_status_line_hold_v1_814 until v1.819 (row T99),
    # whose clause pushed v1.814's out of the line
    # one further from the end from v1.819 (row T99), whose CHANGELOG line ends the file
    # one further from the end from v1.818 (row BUDGET6), whose CHANGELOG line ends the file
    # one further from the end from v1.817 (row T97), whose CHANGELOG line ends the file
    # one further from the end from v1.816 (row BUDGET5), whose CHANGELOG line ends the file
    # named test_the_changelog_ends_with_v1_814_and_the_status_line_leads_with_it until v1.815 (row BUDGET4c), whose
    # CHANGELOG line follows it and whose Status clause leads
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
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-389]
    assert line.startswith("- v1.814 (2026-12-05): spec, code and tests (7, 8.1, row BUDGET4, part BUDGET4b). ")
    assert "writes one throttle record" in line and line.isascii()
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    assert "; v1.814, " not in status and "a fifth record kind every log reader drops" not in status  # from v1.819
    assert status.count("; v1.") == 4 and "; v1.810, " not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")
