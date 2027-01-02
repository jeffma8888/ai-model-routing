"""DESIGN 4.5 and 7 v1.908 (row DEADLINE10): a procedure's `fn` reads the time left of the call's deadline.

`Procedure.run` takes a keyword-only `time_left`, None or a callable taking no argument, and the handle it passes `fn`
has a method `handle.time_left_s()` that returns what `time_left()` returns, or None when `run` was given none. On a
call with `deadline_s` the executor passes one that reads its clock once per call and returns `deadline_s` less the
time since the call's first read, so `fn` can stop its own tool calls and parsing between model calls at the caller's
deadline; with no deadline it passes none, so the method returns None and no clock is read. An `fn(value, handle)` that
never calls it runs as at v1.907. Committed ahead of the code (v1.908 red commit): on v1.907 the handle has no
`time_left_s` and `Procedure.run` takes no `time_left`, so every test that reads it fails, and so do the docstring tests.
"""

import math
from pathlib import Path

import pytest

from model_routing import Completion, Executor, FakeProvider, Procedure, ProcedureLimitError, ProcedureResult
from test_executor_deadline_later_calls_paths import _pinned, MESSAGES as WORKFLOW_MESSAGES
from test_executor_health import MESSAGES, Clock, _called, _ok
from test_executor_time_left import Reads, _attempts, _executor, _slow
from test_procedure_rate_limits import PID, SMALL, _proc, _router as procedure_router
from test_workflow_rate_limits import TS, Log, _router as workflow_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")


def _call(clock, fn, seconds=3.0, **kwargs):
    """``.call`` routed to the procedure on f/m (f/b excluded), whose model call takes ``seconds`` on ``clock``."""
    provider = FakeProvider({"f/m": _slow(clock, seconds, _ok)})
    executor, log = _executor(provider, clock, router=procedure_router())
    result = executor.call("t", MESSAGES, "cost_effective", procedures=[_proc(fn)], exclude_models=["f/b"], **kwargs)
    return result, provider, log


# --- the time left, read by fn --------------------------------------------------------------------------------------

def test_fn_sees_deadline_s_less_the_elapsed_time_at_each_read():
    # reads: the call's first (0.0), the loop's for the entry (0.0), the run's latency start (0.0), fn's (0.0), fn's
    # after its own 1.5 s tool step (1.5), the model call's two (1.5, 4.5), fn's (4.5) and the latency end (4.5)
    clock = Clock()
    seen = []

    def fn(value, handle):
        seen.append(handle.time_left_s())
        clock.now += 1.5  # a tool step of fn's own
        seen.append(handle.time_left_s())
        text = handle(SMALL)
        seen.append(handle.time_left_s())
        return ProcedureResult(text)

    result, provider, log = _call(clock, fn, deadline_s=10.0)
    assert seen == [10.0, 8.5, 5.5] and all(type(left) is float for left in seen)
    assert result.model == PID and result.text == "ok" and _called(provider) == ["f/m"]
    assert clock.reads == 9


def test_the_reads_add_one_clock_read_each_and_no_record():
    def run(reads_left):
        clock = Clock()

        def fn(value, handle):
            for _ in range(reads_left):
                handle.time_left_s()
            text = handle(SMALL)
            for _ in range(reads_left):
                handle.time_left_s()
            return ProcedureResult(text)
        result, provider, log = _call(clock, fn, deadline_s=10.0)
        return result, log.records, clock.reads

    plain, reading = run(0), run(2)
    assert reading[0] == plain[0] and reading[1] == plain[1]  # the result and every record, byte for byte
    assert plain[2] == 6 and reading[2] == plain[2] + 4
    assert [(r["model"], r["outcome"]) for r in _attempts(plain[1])] == [("f/m", "ok"), (PID, "ok")]
    assert _attempts(plain[1])[-1]["model_calls"] == 1


@pytest.mark.parametrize("spent, left", [(10.0, 0.0), (12.0, -2.0)])
def test_a_read_at_or_past_the_deadline_gives_0_or_below_and_fn_still_returns(spent, left):
    clock = Clock()

    def fn(value, handle):
        clock.now += spent  # fn's own tools take the time
        remaining = handle.time_left_s()
        return ProcedureResult(f"stopped with {remaining!r} s left")

    result, provider, log = _call(clock, fn, deadline_s=10)  # an int deadline
    assert result.text == f"stopped with {left!r} s left" and _called(provider) == []
    assert [(r["model"], r["outcome"]) for r in _attempts(log.records)] == [(PID, "ok")]
    assert _attempts(log.records)[-1]["model_calls"] == 0


def test_a_nan_clock_read_is_passed_as_it_is():
    clock = Reads(0.0, 0.0, 0.0, math.nan, 0.0)  # the call's first, the loop's, the latency start, fn's, latency end
    seen = []

    def fn(value, handle):
        seen.append(handle.time_left_s())
        return ProcedureResult("done")

    provider = FakeProvider({"f/m": _ok})
    executor, log = _executor(provider, clock, router=procedure_router())
    result = executor.call("t", MESSAGES, "cost_effective", procedures=[_proc(fn)], exclude_models=["f/b"],
                           deadline_s=10.0)
    assert result.text == "done" and len(seen) == 1 and math.isnan(seen[0]) and clock.reads == 5


# --- with no deadline, and an fn that reads none ---------------------------------------------------------------

def test_with_no_deadline_fn_reads_none_and_no_clock():
    def run(read):
        clock = Clock()
        seen = []

        def fn(value, handle):
            if read:
                seen.append(handle.time_left_s())
            text = handle(SMALL)
            if read:
                seen.append(handle.time_left_s())
            return ProcedureResult(text)
        result, provider, log = _call(clock, fn)
        return seen, result, log.records, clock.reads

    reading, plain = run(True), run(False)
    assert reading[0] == [None, None]
    assert reading[1:] == plain[1:]  # the result, every record and the clock reads (v1.907's)
    assert plain[3] == 4  # the latency start, the model call's two and the latency end: no deadline read


def test_under_a_deadline_an_fn_that_reads_none_keeps_v1_907_s_clock_reads():
    # the call's first, the loop's, the latency start, the model call's two (v1.905's start read) and the latency end
    clock = Clock()
    result, provider, log = _call(clock, lambda value, handle: ProcedureResult(handle(SMALL)), deadline_s=10.0)
    assert result.text == "ok" and clock.reads == 6


# --- the handle's end and a clock that raises -----------------------------------------------------------------

def test_a_handle_kept_past_its_run_raises_from_time_left_s():
    kept = []

    def fn(value, handle):
        kept.append(handle)
        return ProcedureResult(str(handle.time_left_s()))

    clock = Clock()
    result, provider, log = _call(clock, fn, deadline_s=10.0)
    assert result.text == "10.0"
    reads = clock.reads
    with pytest.raises(ProcedureLimitError, match=r"^proc:poll@v1\+f/m: call handle used after its run ended$"):
        kept[0].time_left_s()
    assert clock.reads == reads  # refused before any read
    run = _proc(fn).run("v", lambda messages: "ok")  # no time_left: the kept handle refuses all the same
    assert run.output == "None"
    with pytest.raises(ProcedureLimitError, match=r"call handle used after its run ended$"):
        kept[1].time_left_s()


class _Broken(Clock):
    """A Clock whose read number ``at`` raises."""

    def __init__(self, at):
        super().__init__()
        self.at = at

    def __call__(self):
        if self.reads + 1 == self.at:
            self.reads += 1
            raise RuntimeError("clock broke")
        return super().__call__()


def test_a_clock_that_raises_in_the_read_is_a_bug_that_leaves_call():
    clock = _Broken(4)  # the call's first, the loop's, the latency start, then fn's read
    caught = []

    def fn(value, handle):
        for read in (handle.time_left_s, handle.time_left_s, lambda: handle(SMALL)):
            try:
                read()
            except RuntimeError as exc:
                caught.append(exc)
        return ProcedureResult("swallowed")

    provider = FakeProvider({"f/m": _ok})
    executor, log = _executor(provider, clock, router=procedure_router())
    with pytest.raises(RuntimeError, match="^clock broke$") as raised:
        executor.call("t", MESSAGES, "cost_effective", procedures=[_proc(fn)], exclude_models=["f/b"],
                      deadline_s=10.0)
    assert len(caught) == 3 and all(exc is raised.value for exc in caught)  # raised again with no read
    assert clock.reads == 4 and _called(provider) == []
    assert _attempts(log.records) == []  # no model call, no closing record


def test_past_the_handle_s_bound_the_handle_refuses_first_while_time_left_s_raises_the_bug():
    # review iter-844 should-fix 1: Procedure.run checks the bound before the executor's call sees the stored bug
    # (4.5's order); reads: the call's first, the loop's, the latency start, the one model call's two, then fn's
    clock = _Broken(6)
    caught = []

    def fn(value, handle):
        handle(SMALL)  # the one call max_model_calls=1 allows
        for read in (handle.time_left_s, lambda: handle(SMALL), handle.time_left_s):
            try:
                read()
            except (RuntimeError, ProcedureLimitError) as exc:
                caught.append(exc)
        return ProcedureResult("swallowed")

    provider = FakeProvider({"f/m": _ok})
    executor, log = _executor(provider, clock, router=procedure_router())
    with pytest.raises(RuntimeError, match="^clock broke$") as raised:
        executor.call("t", MESSAGES, "cost_effective", procedures=[_proc(fn, max_model_calls=1)],
                      exclude_models=["f/b"], deadline_s=10.0)
    assert [type(exc) for exc in caught] == [RuntimeError, ProcedureLimitError, RuntimeError]
    assert caught[0] is raised.value and caught[2] is raised.value
    assert str(caught[1]) == "proc:poll@v1+f/m: model call 2 is over max_model_calls 1"
    assert clock.reads == 6 and _called(provider) == ["f/m"]
    assert [(r["model"], r["outcome"]) for r in _attempts(log.records)] == [("f/m", "ok")]  # no closing record


# --- Procedure.run itself -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [3.0, "10", object()])
def test_run_refuses_a_time_left_that_is_not_callable_before_fn_runs(bad):
    ran = []
    proc = Procedure("poll", "v1", lambda value, handle: ran.append(value), max_model_calls=0, max_tool_calls=0)
    with pytest.raises(ValueError, match=r"^proc:poll@v1: time_left must be None or a callable taking no argument, "
                                         r"got "):
        proc.run("v", lambda messages: "ok", time_left=bad)
    assert ran == []


def test_run_given_no_time_left_gives_none_and_given_one_its_value_as_it_is():
    values = iter([7, -1.5, "odd"])
    proc = Procedure("poll", "v1", lambda value, handle: ProcedureResult(
        repr([handle.time_left_s() for _ in range(3)])), max_model_calls=0, max_tool_calls=0)
    assert proc.run("v", lambda messages: "ok").output == "[None, None, None]"
    assert proc.run("v", lambda messages: "ok", time_left=lambda: next(values)).output == "[7, -1.5, 'odd']"
    assert proc.run("v", lambda messages: "ok", time_left=None).output == "[None, None, None]"


# --- a workflow's procedure step ---------------------------------------------------------------------------------

def test_a_workflow_procedure_step_reads_the_run_s_time_left():
    # reads: the run's first (0.0); extract: the loop's and f/small's two (0.0, 3.0); check: the loop's (3.0), the
    # latency start (3.0), fn's (3.0), the model call's two (3.0, 5.0), fn's (5.0) and the latency end (5.0); the
    # extract step's 3 s are spent from the run's deadline, not a step's (review iter-844 should-fix 2)
    seen = []

    def fn(value, handle):
        seen.append(handle.time_left_s())
        text = handle(value)
        seen.append(handle.time_left_s())
        return ProcedureResult(text)

    proc = Procedure("twice", "v1", fn, max_model_calls=2, max_tool_calls=3, model="f/small")
    clock = Clock()
    check = WORKFLOW_MESSAGES["check"][0]["content"]

    def small(messages):  # 3 s on the extract step's messages, 2 s on the check step's
        clock.now += 2.0 if messages[0]["content"] == check else 3.0
        return Completion("E", 1000, 100)
    ids = iter(f"id{i}" for i in range(100))
    executor = Executor(workflow_router(max_fallbacks=0), FakeProvider({"f/small": small}), monitor=Log(),
                        clock=clock, now=lambda: TS, id_factory=lambda: next(ids))
    routes = (("extract", "f/small"), ("check", proc.id))
    run = executor.call_workflow(_pinned(executor, routes), WORKFLOW_MESSAGES, procedures=[proc], deadline_s=10.0)
    assert (run.error, run.results[1].model, run.results[1].text) == (None, proc.id, "E")
    assert seen == [7.0, 5.0] and clock.reads == 11


# --- the docstrings and the spec --------------------------------------------------------------------------------

def test_the_docstrings_name_the_method():
    assert "``handle.time_left_s()``" in Procedure.__doc__ and "(DESIGN 4.5 v1.908)" in Procedure.__doc__
    doc = Procedure.run.__doc__
    assert "``time_left``" in doc and "``handle.time_left_s()``" in doc and "(DESIGN 4.5 and 7 v1.908)" in doc


def _section(text, head, end):
    return text[text.index(head):text.index(end)]


def test_design_4_5_and_7_v1_908_and_the_changelog_line():
    design = DESIGN.read_text(encoding="utf-8")
    four_five = _section(design, "### 4.5 Procedures", "### 4.6 Budgets")
    [run] = [line for line in four_five.split("\n") if line.startswith("- `Procedure.run(value, call) -> ProcedureRun`")]
    assert run.endswith(". From v1.908 (row DEADLINE10) `run` takes a keyword-only `time_left`, None by default or a "
                        "callable taking no argument, any other value raising `ValueError` before `fn` runs, and the "
                        "handle has a method `handle.time_left_s()` that returns what `time_left()` returns, as it is, "
                        "or None when `run` was given none, calling nothing else; once the run has ended it raises "
                        "`ProcedureLimitError` as `handle(messages)` does. An `fn(value, handle)` that never calls it "
                        "runs as before; the executor passes `time_left` on a call with a deadline (7 v1.908)")
    seven = _section(design, "## 7. Execution with fallback", "## 8. Monitoring").rstrip("\n").split("\n")
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    bullet, limits, tests = seven[-10:-7]
    assert bullet.startswith("- v1.908 a procedure's `fn` reads the time left (row DEADLINE10; 4.5 v1.576, v1.578, "
                             "v1.876, v1.896 and v1.905): ")
    assert bullet.count("Why a method on the handle (row DEADLINE10's second option)") == 1
    assert bullet.count("Not a breaking change by the Engineering rule") == 1
    assert limits.startswith("  - Stated limits: the executor still stops no code of `fn`")
    assert limits.count("README's production deadline sentence does not name the method yet (row DOC89).") == 1
    assert tests.startswith("  - Tests (tests/test_procedure_time_left.py): ")
    [p905] = [line for line in seven if line.startswith("  - Stated limits: a plain entry's call and a cascade's "
                                                        "cheap leg keep v1.884's rule")]
    assert p905.endswith(" From v1.908 a procedure's `fn` can read the time left through `handle.time_left_s()`, "
                         "while its own code between model calls still runs with no deadline the executor enforces "
                         "(v1.908; pointer added at v1.908, row DEADLINE10).")
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.913 (row ENSEMBLE2), whose clause leads
    # last from v1.912 (row ENSEMBLE1b); from v1.913 (row ENSEMBLE2) v1.908's clause left the line
    assert "; v1.908, " not in status and "(row DEADLINE10)" not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert "; v1.907, " not in status and "(row DOC84)" not in status  # from v1.912 (row ENSEMBLE1b)
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    line = last[-295]  # from v1.913 (row ENSEMBLE2), whose line follows v1.912's, as from v1.912 (row ENSEMBLE1b)
    assert last[-294].startswith("- v1.909 (2026-12-11): ")  # from v1.909 (row DOC89)
    assert last[-293].startswith("- v1.910 (2026-12-11): ")  # from v1.910 (row ENSEMBLE1a)
    assert last[-292].startswith("- v1.911 (2026-12-11): ")  # from v1.911 (row DOC90)
    assert last[-291].startswith("- v1.912 (2026-12-11): ")  # from v1.912 (row ENSEMBLE1b)
    assert line.startswith("- v1.908 (2026-12-11): spec, code and tests (4.5, 7, row DEADLINE10). ")
    assert len(line.encode("utf-8")) <= 600
    for text in (run, bullet, limits, tests, line):
        assert not any(dash in text for dash in NO_DASH) and text.isascii()
