"""DESIGN 8.2 v1.951 (row LOG3): a log write that fails never loses a paid answer.

At v1.950 `Monitor.record` let the `OSError` of its file's open, write or close escape, so a monitor whose log folder
could not be written made every executor call raise once its provider had answered. From v1.951 the error is caught
under the lock and counted, `.write_errors` gaining 1 and `.last_write_error` holding it, and `.record` goes on as if
the line were written; `raise_write_errors=True`, keyword-only and last, keeps v1.950's raise once it is counted. Each
executor method run under a log it cannot write returns or raises what it does under one it can, after the same
provider calls and with the same `.records`, and a procedure handle's model call treats an exception from its own
record as a provider's bug, so no later entry is tried for it. The scenario helpers are tests/test_record_keys.py's,
the workflow fixture tests/test_call_workflow_policy.py's and the anomaly helpers tests/test_cache_miss.py's.
"""

import inspect
import itertools
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetExceeded, BudgetLedger, Cascade, Completion, Executor,
                           FakeProvider, Monitor, Procedure, ProcedureResult, RateLimited, RateLimiter, Task,
                           load_records)
from test_cache_miss import attempt, stream, watched
from test_call_workflow_policy import MESSAGES as STEP_MESSAGES
from test_call_workflow_policy import SCRIPT as STEP_SCRIPT
from test_call_workflow_policy import WF
from test_call_workflow_policy import router as workflow_router
from test_record_keys import MESSAGES, MODELS, TS, cached, model, ok, outage, router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")


def missing(tmp_path):
    """A log path whose folder does not exist, so each open raises `FileNotFoundError`."""
    return tmp_path / "gone" / "log.jsonl"


# --- 8.2 v1.951: the monitor ----------------------------------------------------------------------------------------

def test_the_option_is_keyword_only_and_last_with_its_default():
    params = inspect.signature(Monitor).parameters
    assert list(params) == ["path", "keep_records", "tasks", "on_anomaly", "raise_write_errors"]
    option = params["raise_write_errors"]
    assert option.kind is inspect.Parameter.KEYWORD_ONLY and option.default is False


def test_a_monitor_starts_with_no_write_error_and_a_log_it_can_write_adds_none(tmp_path):
    path = tmp_path / "log.jsonl"
    monitor = Monitor(path)
    assert (monitor.write_errors, monitor.last_write_error, monitor.raise_write_errors) == (0, None, False)
    first, second = stream([None, None])
    monitor.record(first)
    monitor.record(second)
    assert (monitor.write_errors, monitor.last_write_error) == (0, None)
    assert load_records(path) == [first, second] == monitor.records


def test_a_path_whose_folder_is_missing_raises_nothing_and_counts_each_write(tmp_path):
    path = missing(tmp_path)
    monitor = Monitor(path)
    first, second = stream([None, None])
    monitor.record(first)
    assert monitor.write_errors == 1 and isinstance(monitor.last_write_error, FileNotFoundError)
    kept = monitor.last_write_error
    monitor.record(second)
    assert monitor.write_errors == 2 and monitor.last_write_error is not kept
    assert isinstance(monitor.last_write_error, FileNotFoundError)
    assert monitor.records == [first, second] and not path.parent.exists()


def test_a_folder_given_as_the_path_is_an_os_error_counted(tmp_path):
    monitor = Monitor(tmp_path)
    [rec] = stream([None])
    monitor.record(rec)
    assert monitor.write_errors == 1 and isinstance(monitor.last_write_error, OSError)
    assert monitor.records == [rec] and tmp_path.is_dir()


def test_without_keep_records_a_record_whose_open_fails_is_lost_and_counted(tmp_path):
    monitor = Monitor(missing(tmp_path), keep_records=False)
    for rec in stream([None, None, None]):
        monitor.record(rec)
    assert monitor.records == [] and monitor.write_errors == 3


class FaultyHandle:
    """A real append handle on the log whose write or whose close raises an `OSError`, as a full volume does.

    A failed write puts nothing in the file; a failed close raises after the whole line is flushed and closed.
    """

    def __init__(self, handle, fail, error):
        self.handle, self.fail, self.error = handle, fail, error

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.handle.close()
        if self.fail == "close" and exc_info[0] is None:
            raise self.error
        return False

    def write(self, text):
        if self.fail == "write":
            raise self.error
        return self.handle.write(text)


def faulty(monkeypatch, path, fail):
    """Make the next open of `path` alone return a `FaultyHandle`; the error it will raise."""
    real, left = Path.open, [1]
    error = OSError(28, "No space left on device")

    def open_(self, *args, **kwargs):
        handle = real(self, *args, **kwargs)
        if self == path and left[0]:
            left[0] -= 1
            return FaultyHandle(handle, fail, error)
        return handle

    monkeypatch.setattr(Path, "open", open_)
    return error


@pytest.mark.parametrize("option", [False, True])
@pytest.mark.parametrize("keep", [True, False])
@pytest.mark.parametrize("fail", ["write", "close"])
def test_a_write_or_close_that_fails_is_counted_raised_only_under_the_option_and_the_next_line_appended(
        tmp_path, monkeypatch, fail, keep, option):
    path = tmp_path / "log.jsonl"
    monitor = Monitor(path, keep_records=keep, raise_write_errors=option)
    error = faulty(monkeypatch, path, fail)
    first, second = stream([None, None])
    if option:
        with pytest.raises(OSError) as raised:
            monitor.record(first)
        assert raised.value is error
    else:
        monitor.record(first)
    assert monitor.write_errors == 1 and monitor.last_write_error is error
    assert monitor.records == ([first] if keep else [])
    written = [first] if fail == "close" else []  # a failed close follows a whole line, so the count is no loss count
    assert load_records(path) == written
    monitor.record(second)
    assert monitor.write_errors == 1 and monitor.last_write_error is error
    assert monitor.records == ([first, second] if keep else [])
    assert load_records(path) == written + [second]


def test_a_folder_that_comes_back_is_written_from_the_next_record_and_the_count_is_kept(tmp_path):
    path = missing(tmp_path)
    monitor = Monitor(path)
    first, second, third = stream([None, None, None])
    monitor.record(first)
    kept = monitor.last_write_error
    path.parent.mkdir()
    monitor.record(second)
    monitor.record(third)
    assert load_records(path) == [second, third]
    assert monitor.records == [first, second, third]
    assert monitor.write_errors == 1 and monitor.last_write_error is kept


def test_an_anomaly_record_whose_write_fails_is_counted_and_its_callback_called(tmp_path):
    seen = []
    monitor = watched(missing(tmp_path), floor=0.5, calls=2, on_anomaly=seen.append)
    records = stream([0, 0])
    for rec in records:
        monitor.record(rec)
    [anomaly] = [rec for rec in monitor.records if "anomaly" in rec]
    assert monitor.records == records[:2] + [anomaly]
    assert monitor.write_errors == 3  # two attempt records and the anomaly record
    assert seen == [anomaly] and seen[0] is not anomaly


def test_a_record_that_cannot_be_encoded_raises_type_error_before_the_file_is_opened(tmp_path):
    rec = attempt(0, None, tags={"bad": object()})
    for path in (tmp_path / "log.jsonl", missing(tmp_path)):
        monitor = Monitor(path)
        with pytest.raises(TypeError):
            monitor.record(rec)
        assert monitor.write_errors == 0 and monitor.last_write_error is None and not path.exists()


def test_the_option_counts_the_error_and_then_raises_it(tmp_path):
    monitor = Monitor(missing(tmp_path), raise_write_errors=True)
    assert monitor.raise_write_errors is True
    [rec] = stream([None])
    with pytest.raises(FileNotFoundError) as raised:
        monitor.record(rec)
    assert monitor.write_errors == 1 and monitor.last_write_error is raised.value
    assert monitor.records == [rec]


@pytest.mark.parametrize("value", [0, 1, None, "yes", "false"])
def test_an_option_that_is_no_bool_is_a_value_error_before_any_file_is_opened(tmp_path, value):
    path = tmp_path / "log.jsonl"
    with pytest.raises(ValueError, match=r"raise_write_errors must be a bool, got "):
        Monitor(path, raise_write_errors=value)
    assert not path.exists()


# --- 8.2 v1.951 (7 step 3): every executor method under a log it cannot write -----------------------------------------

def executor(route, monitor, script=None, **kwargs):
    ticks, ids = itertools.count(), itertools.count()
    provider = FakeProvider(script if script is not None else {m.id: ok for m in MODELS})
    ex = Executor(route, provider, monitor=monitor, clock=lambda: float(next(ticks)), now=lambda: TS,
                  id_factory=lambda: f"call-{next(ids)}", **kwargs)
    return ex, provider


def outcome(run):
    """What a run returned, or the type and message of what it raised."""
    try:
        return "returned", run()
    except (AllModelsFailed, BudgetExceeded, RateLimited) as exc:
        return "raised", type(exc).__name__, str(exc)


def s_call(monitor):
    ex, provider = executor(router(), monitor)
    return [outcome(lambda: ex.call("t", MESSAGES)), outcome(lambda: ex.call("t", MESSAGES, flavor="cost_blind"))], provider


def s_fallback(monitor):
    ex, provider = executor(router(), monitor, {"x/small": outage, "x/mid": ok, "x/big": ok})
    return outcome(lambda: ex.call("t", MESSAGES)), provider


def s_cascade(monitor):
    cascade = Cascade("x/small", "x/big", "sig")
    ex, provider = executor(router(counts={"x/small": 50, "x/big": 100}, cascades=(cascade,),
                                   extra_stats=[((cascade.id, 99, 100), {"escalated": 50})]), monitor)
    return outcome(lambda: ex.call("t", MESSAGES, signals={"sig": lambda text: True})), provider


def s_procedure(monitor):
    proc = Procedure("shape", "1", lambda value, call: ProcedureResult("shaped " + call(value), tool_calls=1,
                                                                       tool_cost_usd=0.0001),
                     max_model_calls=1, max_tool_calls=1, model="x/small")
    ex, provider = executor(router(counts={"x/small": 50, "x/big": 100},
                                   extra_stats=[((proc.id, 100, 100), {"cost_usd": 0.0001})]), monitor)
    return outcome(lambda: ex.call("t", MESSAGES, procedures=(proc,))), provider


def s_shadow(monitor):
    ex, provider = executor(router(shadow_rate=1.0), monitor, random=lambda: 0.0)
    return outcome(lambda: ex.call("t", MESSAGES)), provider


def s_session(monitor):
    warm = [model("x/small", 0.5, price_cached_in=0.05, price_cache_write=0.625), model("x/big", 2.0)]
    ex, provider = executor(router(models=warm, counts={"x/small": 95, "x/big": 100}), monitor,
                            {"x/small": cached, "x/big": ok})
    return [outcome(lambda: ex.call("t", MESSAGES, session_id="conversation-1")) for _ in range(2)], provider


def s_budget(monitor):
    ex, provider = executor(router(), monitor, ledger=BudgetLedger([Budget("note", 0.0000001, "warn", window="day")]))
    return outcome(lambda: ex.call("t", MESSAGES)), provider


def s_refused_budget(monitor):
    ex, provider = executor(router(), monitor, ledger=BudgetLedger([Budget("cap", 0.0000001, "refuse")]))
    return outcome(lambda: ex.call("t", MESSAGES)), provider


def s_throttle(monitor):
    limiter = RateLimiter({m.id: {"rpm_limit": 1} for m in MODELS})
    for m in MODELS:
        limiter.reserve(m.id, 0)
    ex, provider = executor(router(), monitor, rate_limiter=limiter)
    return outcome(lambda: ex.call("t", MESSAGES)), provider


def s_deadline(monitor):
    ex, provider = executor(router(), monitor, {"x/small": outage, "x/mid": ok, "x/big": ok})
    return outcome(lambda: ex.call("t", MESSAGES, deadline_s=1.5)), provider


def delegation():
    other = MODELS + [model("y/cheap", 0.1, family="y")]
    route = router(models=other, counts={"x/small": 95, "x/mid": 98, "x/big": 100, "y/cheap": 60})
    decision = route.decide_delegation("t", "y/cheap", context_tokens=2000, brief_tokens=1000, result_tokens=1000,
                                       inline_separate_call=False)
    assert (decision.mode, decision.reason) == ("delegate", "parent_below_bar")
    return route, decision, {m.id: ok for m in other}


def s_handoff(monitor):
    route, decision, script = delegation()
    ex, provider = executor(route, monitor, script)
    return outcome(lambda: ex.call_delegated(decision, MESSAGES, tags={"team": "a"})), provider


def s_pair(monitor):
    sides = {"root_input_tokens": 1000, "root_output_tokens": 200, "leaf_input_tokens": 3000, "leaf_output_tokens": 400}
    ex, provider = executor(router(extra_stats=[(("x/big+x/small", 100, 100), {})]), monitor)
    return outcome(lambda: ex.call_pair("t", ["x/big"], ["x/small"], MESSAGES,
                                        lambda root, leaf, messages: {"text": "ok", **sides})), provider


def s_workflow(monitor):
    route = workflow_router()
    ex, provider = executor(route, monitor, dict(STEP_SCRIPT))
    decision = route.select_workflow(WF)
    return outcome(lambda: ex.call_workflow(decision, STEP_MESSAGES)), provider


def s_mode(monitor):
    route, decision, script = delegation()
    ex, provider = executor(route, monitor, script)
    return outcome(lambda: ex.record_mode(decision, "inline", 4000, tags={"team": "a"})), provider


SCENARIOS = {"call": s_call, "fallback": s_fallback, "cascade": s_cascade, "procedure": s_procedure,
             "shadow": s_shadow, "session": s_session, "budget": s_budget, "refused budget": s_refused_budget,
             "throttle record": s_throttle, "deadline record": s_deadline, "hand-off": s_handoff, "pair": s_pair,
             "workflow": s_workflow, "mode record": s_mode}
# the record kind each scenario exists for, read from the log it can write
KINDS = {"fallback": lambda r: r.get("outcome") == "error", "cascade": lambda r: "cascade" in r,
         "procedure": lambda r: "procedure" in r, "shadow": lambda r: r.get("tags", {}).get("shadow") == "true",
         "session": lambda r: "session_id" in r, "budget": lambda r: r.get("budget_event") == "warn",
         "refused budget": lambda r: r.get("budget_event") == "refused",
         "throttle record": lambda r: "throttle_event" in r, "deadline record": lambda r: "deadline_event" in r,
         "hand-off": lambda r: r.get("tags", {}).get("delegated") == "true", "pair": lambda r: "root_input_tokens" in r,
         "mode record": lambda r: "advised_mode" in r}


@pytest.mark.parametrize("name", list(SCENARIOS))
def test_each_executor_method_does_under_a_log_it_cannot_write_what_it_does_under_one_it_can(tmp_path, name):
    good_path = tmp_path / "log.jsonl"
    good, bad = Monitor(good_path), Monitor(missing(tmp_path))
    good_out, good_provider = SCENARIOS[name](good)
    bad_out, bad_provider = SCENARIOS[name](bad)
    assert bad_out == good_out
    assert bad_provider.calls == good_provider.calls
    assert bad.records == good.records == load_records(good_path) and good.records
    assert (good.write_errors, bad.write_errors) == (0, len(bad.records))
    assert isinstance(bad.last_write_error, FileNotFoundError)
    if name in KINDS:
        assert any(KINDS[name](rec) for rec in good.records), name
    if name == "workflow":
        assert len(good_out[1].results) == 2 and len(good_provider.calls) == 3  # a step that fell back


def test_the_scenarios_return_and_raise_as_they_exist_to():
    kinds = {name: SCENARIOS[name](Monitor())[0] for name in ("refused budget", "throttle record", "deadline record")}
    assert [k[:2] for k in kinds.values()] == [("raised", "BudgetExceeded"), ("raised", "RateLimited"),
                                               ("raised", "AllModelsFailed")]
    assert SCENARIOS["fallback"](Monitor())[0][1].model == "x/mid"


# --- 8.2 v1.951 (7 step 2 and v1.578): under the option ---------------------------------------------------------------

def test_under_the_option_a_call_raises_after_one_provider_call_and_tries_no_fallback(tmp_path):
    monitor = Monitor(missing(tmp_path), raise_write_errors=True)
    ex, provider = executor(router(), monitor)
    with pytest.raises(FileNotFoundError):
        ex.call("t", MESSAGES)
    assert [m for m, _ in provider.calls] == ["x/small"]
    assert len(monitor.records) == 1 and monitor.records[0]["outcome"] == "ok" and monitor.write_errors == 1


def broken_route(fn):
    proc = Procedure("shape", "2", fn, max_model_calls=1, max_tool_calls=1, model="x/small")
    return proc, router(counts={"x/small": 50, "x/big": 100}, extra_stats=[((proc.id, 100, 100), {"cost_usd": 0.0001})])


def test_a_procedure_that_raised_moves_on_to_its_next_entry_under_a_log_it_can_write(tmp_path):
    def fn(value, call):
        call(value)
        raise RuntimeError("the tool is down")

    proc, route = broken_route(fn)
    ex, provider = executor(route, Monitor(tmp_path / "log.jsonl"))
    result = ex.call("t", MESSAGES, procedures=(proc,))
    assert [m for m, _ in provider.calls] == ["x/small", "x/big"] and result.model == "x/big"


def test_under_the_option_a_procedure_whose_fn_lets_its_record_s_error_out_tries_no_later_entry(tmp_path):
    path = missing(tmp_path)

    def fn(value, call):
        try:
            call(value)
        finally:
            path.parent.mkdir()  # so a closing record would be written, as at v1.950 it was before the next entry

    proc, route = broken_route(fn)
    monitor = Monitor(path, raise_write_errors=True)
    ex, provider = executor(route, monitor)
    with pytest.raises(FileNotFoundError):
        ex.call("t", MESSAGES, procedures=(proc,))
    assert [m for m, _ in provider.calls] == ["x/small"]
    assert monitor.write_errors == 1 and len(monitor.records) == 1 and not path.exists()  # no closing record


def test_a_procedure_whose_fn_lets_on_anomaly_s_error_out_tries_no_later_entry(tmp_path):
    def fn(value, call):
        return ProcedureResult("shaped " + call(value))

    def alarm(record):
        raise RuntimeError("the pager is down")

    proc, route = broken_route(fn)
    path = tmp_path / "log.jsonl"
    monitor = Monitor(path, tasks={"t": Task("t", 0.8, min_cache_hit_rate=0.5, cache_miss_calls=1)}, on_anomaly=alarm)
    script = {m.id: (lambda messages: Completion("ok", 1000, 200, cached_input_tokens=0)) for m in MODELS}
    ex, provider = executor(route, monitor, script)
    with pytest.raises(RuntimeError, match="the pager is down"):
        ex.call("t", MESSAGES, procedures=(proc,))
    assert [m for m, _ in provider.calls] == ["x/small"]
    assert [rec.get("anomaly") for rec in load_records(path)] == [None, "cache_miss"] and monitor.write_errors == 0


# --- DESIGN 7 and 8.2, CHANGELOG and Status ---------------------------------------------------------------------------

def _read(path):
    return path.read_text(encoding="utf-8")


def _section(heading, end):
    design = _read(DESIGN)
    return design[design.index("\n" + heading):design.index("\n" + end)]


HEADING = "### 8.2 `Monitor(path=None, *, keep_records=True, tasks=None, on_anomaly=None, raise_write_errors=False)`"
HEAD = "- v1.951 a log write that fails (row LOG3; v1.616, v1.656 and v1.692; 7 step 3): "
SUBS = ("  - Count: ", "  - Raise: ", "  - Executor (7 step 3): ", "  - Stated limits: ", "  - Unchanged: ",
        "  - Tests (tests/test_monitor_write_errors.py): ", "  - Not in this version: ")


def test_design_8_2_names_the_option_and_holds_v1_951_s_bullet_before_v1_952_s():
    # named test_design_8_2_names_the_option_and_ends_with_v1_951_s_bullet until v1.952 (row LOG2), whose
    # bullet follows it, tests/test_monitor_torn_line.py
    eight2 = _section("### 8.2 ", "### 8.3 ").split("\n")
    assert eight2[1] == HEADING
    [at] = [i for i, line in enumerate(eight2) if line.startswith(HEAD)]
    # from v1.1110 (row TASKN2): v1.1110's block sits between v1.692's Not in this version bullet and this one
    assert eight2[at - 1].startswith("  - Tests: tests/test_monitor_task_keys_v1_1110.py, ")
    assert any(line.startswith("  - Not in this version: the anomaly count in `report`") for line in eight2[:at])
    assert [line[:len(sub)] for line, sub in zip(eight2[at + 1:], SUBS)] == list(SUBS)
    assert eight2[at + 1 + len(SUBS)].startswith("- v1.952 a torn last line (row LOG2; ")  # from v1.952
    bullet = "\n".join(eight2[at:at + 1 + len(SUBS)])
    for words in ("From v1.951 `Monitor` gains a last keyword-only parameter, `raise_write_errors=False`, and two "
                  "attributes, `.write_errors` and `.last_write_error`.",
                  "is caught under the lock; `.write_errors`, an `int` that is 0 at construction, gains 1, and "
                  "`.last_write_error`, None at construction, is set to that exception",
                  "with `keep_records=False` it is not kept in memory, and its line may or may not be in the "
                  "file: a close that fails can come after the whole line was written, so `.write_errors` counts "
                  "failed writes, not records proven lost",
                  "a handle whose write or whose close raises an `OSError`",
                  "an anomaly record it tips is written the same way, its own failed write counted too, and "
                  "`on_anomaly` is called with its copy",
                  "Only an `OSError` is caught",
                  "with `raise_write_errors=True` the `OSError` is counted and then propagates from `.record`, as at "
                  "v1.950",
                  "one that is no `bool` (`0`, `1`, `None`, `\"yes\"`) raises `ValueError` at construction",
                  "so no fallback is tried because a write failed",
                  "A procedure handle's model call (7 v1.578) now treats an exception from its own record",
                  "a torn last line alone is row LOG2's",
                  "row LOG3b"):
        assert bullet.count(words) == 1, words
    for line in eight2[at:at + 1 + len(SUBS)]:
        assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000
    assert sum(line.startswith("- v1.951 ") for line in _read(DESIGN).split("\n")) == 1


def test_design_7_step_3_points_to_8_2_v1_951():
    seven = _section("## 7. ", "## 8. ").split("\n")
    [step] = [line for line in seven if line.startswith("  3. every attempt is passed to `monitor.record(...)` ")]
    assert step.endswith("using the record schema in 8.1; from v1.951 a log write that fails ends the call only "
                         "under `raise_write_errors=True` (8.2 v1.951)")


V1_951_LINE = (
    "- v1.951 (2026-12-13): spec, code and tests (7, 8.2, row LOG3). An `OSError` from a `Monitor`'s log file is "
    "counted in `.write_errors`, the last kept in `.last_write_error`, where `.record` raised it, so `Executor.call` "
    "and each other executor method return the answer their provider gave, after the same provider calls; "
    "`raise_write_errors=True` keeps v1.950's raise, and a procedure handle's model call raises an exception from "
    "its record as a bug, so no later entry is tried. No README transcript or evidence file changes.")
CLAUSE_V1_951 = (
    "v1.951, spec, code and tests: a monitor whose log file cannot be written counts the failed write in "
    "`.write_errors`, where it raised, so an executor call returns the answer its provider gave, and "
    "`raise_write_errors=True` keeps the raise (row LOG3)")


def test_the_changelog_holds_v1_951_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_951_and_the_status_line_leads_with_it until v1.952 (row LOG2),
    # whose line follows it and whose clause leads, then
    # test_the_changelog_holds_v1_951_and_its_clause_comes_second_in_the_status_line until v1.955 (row LOG2c),
    # whose clause pushed v1.950's off, so v1.951's was the line's last, and
    # test_the_changelog_holds_v1_951_and_its_clause_ends_the_status_line until v1.956 (row LOG2b), whose clause
    # pushed v1.951's off
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    assert changelog[-252] == V1_951_LINE
    assert changelog[-253].startswith("- v1.950 (2026-12-13): ")
    assert sum(line.startswith("- v1.951 ") for line in changelog) == 1
    assert V1_951_LINE.isascii() and not any(d in V1_951_LINE for d in NO_DASH)
    assert len(V1_951_LINE.encode("utf-8")) <= 600
    status = _read(DESIGN).split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.952 (row LOG2)
    assert "; v1.951, " not in status and "(row LOG3)" not in status and CLAUSE_V1_951 not in status  # from v1.956 (row LOG2b)
    assert "; v1.950, " not in status and "(row DOC103)" not in status  # from v1.955 (row LOG2c)
    assert "; v1.946, " not in status and "(row REC20)" not in status  # v1.951's clause pushed v1.946's off
    assert "; v1.947, " not in status and "(row REC21)" not in status  # from v1.952 (row LOG2)
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()


def test_the_package_exports_no_new_name():
    import model_routing
    assert not {"raise_write_errors", "write_errors", "last_write_error"} & set(model_routing.__all__)
