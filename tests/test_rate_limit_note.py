"""DESIGN 4.6 v1.802 (row BUDGET2d1, the first part of row BUDGET2d): the note's Grab line states the shipped limits.

From v1.802 `research/production-lessons.md`'s Grab `In this library` line drops "but no rate limit" and its planned
change, which moved batch work "to the next route that clears the bar", and states what the library does from v1.786 to
v1.799 (4.6 and 7): a `RateLimiter` holding each model to its requests and tokens per window and a task's batch work to a
share of each, `RateLimiter.from_registry` building one from a registry's `rpm_limit` and `tpm_limit` (restated at
v1.809, row T91: this said the limits were read from a registry row, v1.802's words, which v1.803 replaced), and an
executor that reserves each attempt's model before the call, moves a refused attempt on as after a provider error, a
fallback under the bar included, or raises `RateLimited`, and sheds a refused shadow. DESIGN 4.6's v1.600 and v1.786
Not-in-this-version clauses are restated in place to match, and README's paragraph is row BUDGET2d2's. A docs slice: no
package module or README byte changes, so these tests check the text, and the defaults and names the line states
against the package itself.

From v1.803 (row DOC66, review iter-697 should-fix 1 and 2, nits 1, 2 and 4) the line and 4.6's v1.802 sub-bullet say
what each call path does: `throttled` on later attempt records alone, a workflow's per step (8.1 v1.792); a plain,
cascade or pair entry moved on, a procedure's refused model call raised into its `fn` (7 v1.795); a row's limits read
by `RateLimiter.from_registry` alone (4.1 v1.789); one request of each side counted per pair run whatever its harness
sends (7 v1.799). The v1.786 clause says `throttled` is on the later attempt records. Each fact is checked by a run.

From v1.809 (row T91, review iter-698 nits 1 to 5) the line and 4.6's v1.802 sub-bullet say "so nothing waits" before
the procedure clause, and 4.6's v1.803 sub-bullet says a shadow's record carries no `throttled` and what its pair
clause leaves out, a harness reserving each side call it makes; `Log` is tests/test_executor_rate_limits.py's.

Row T93 (review iter-701 nit 1) checks "so nothing waits" by the syntax tree of model_routing/executor.py and
model_routing/budget.py too, which the string check cannot see under another name: no import of a name `sleep`, no
call of a name or attribute `sleep` or `wait` (`threading.Event().wait(t)`, `Condition.wait(t)`), and no `acquire`
given a timeout (`Lock.acquire(timeout=t)`); the walk is checked on each form it finds and on what it lets pass.
"""

import ast
import dataclasses
import inspect
from pathlib import Path

import pytest

import model_routing
from model_routing import (Budget, BudgetLedger, Executor, FakeProvider, Model, ProcedureResult, RateLimited,
                           RateLimiter, Registry, Router, Stats, Task)
from test_call_pair import FIRST, SIDES
from test_call_pair import MESSAGES as PAIR_MESSAGES
from test_executor_rate_limits import A, B, B_COST, Log, _call, _executor, _limiter, _ok
from test_pair_rate_limits import ALL, SIDE
from test_pair_rate_limits import executor as pair_executor
from test_pair_rate_limits import limiter as pair_limiter
from test_procedure_rate_limits import PID, SMALL, _proc, _refusing
from test_procedure_rate_limits import _call as procedure_call
from test_procedure_rate_limits import _executor as procedure_executor
from test_select_pair import LEAVES, ROOTS
from test_workflow_rate_limits import _executor as workflow_executor
from test_workflow_rate_limits import _limiter as workflow_limiter
from test_workflow_rate_limits import _run as workflow_run

ROOT = Path(__file__).resolve().parents[1]
NOTE = ROOT / "research" / "production-lessons.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
HEADING = "### Count cost per request and per service, and keep batch work off online work's limits"
# the line's sentences from v1.803 (row DOC66), in order, the second's "so nothing waits" moved before its procedure
# clause at v1.809 (row T91, review iter-698 nit 4)
SAID = (
    "It has an in-process budget (v1.595) with the day and month windows of the Uber lesson on spend tiers (v1.596), "
    "and from v1.786 a rate limiter, `RateLimiter`, that holds each model to the requests and tokens it may use per "
    "window, a minute by default, and the work a task marks as batch to a share of each, half by default, which leaves "
    "the rest to online work; from v1.789 `RateLimiter.from_registry` builds one from the registry rows that state "
    "`rpm_limit` or `tpm_limit`, a row alone limiting nothing. ",
    "From v1.792 an executor given the limiter reserves each attempt's model before the call, as batch work when the "
    "task is `batchable` and for every shadow call, which is shed when refused; a plain, cascade or pair entry the "
    "limiter refuses moves the call to its next route entry as a provider error does, a fallback under the bar "
    "included, or raises `RateLimited` when the last entry tried is refused, so nothing waits, while a procedure's "
    "refused model call is raised into the procedure's function; each later attempt record of the call, or of a "
    "workflow's step, carries `throttled`. ",
    "From v1.799 every call method runs under the limiter, a pair run counted as one request of each side whatever "
    "its harness sends. ",
)
# the v1.802 words v1.803 replaces (review iter-697 should-fix 1 and 2, nits 1 and 2)
REPLACED = ("from v1.789 it reads those limits from a registry row's `rpm_limit` and `tpm_limit`.",
            "and an attempt the limiter refuses moves the call",
            "each later record of the call carries `throttled`.",
            "From v1.799 every call method runs under the limiter. The budget")
# the v1.803 words v1.809 replaces (row T91, review iter-698 nit 4): "so nothing waits" read as the procedure's alone
REPLACED_V1_809 = ("is refused, while a procedure's refused model call is raised into the procedure's function, so "
                   "nothing waits;",)
# the planned words v1.802 drops, as v1.786 to v1.801 kept them
GONE = ("but no rate limit.",
        "The change: request and token limits per route in the registry, with the work a task marks as batch held to a "
        "share of a route's limit, so it moves to the next route that clears the bar instead of taking the online "
        "work's quota.")


def grab_line():
    lines = NOTE.read_text(encoding="utf-8").split("\n")
    at = lines.index(HEADING)
    end = next(i for i in range(at + 1, len(lines)) if lines[i].startswith("#"))
    [line] = [x for x in lines[at + 1:end] if x.startswith("- In this library: ")]
    return line


def test_the_grab_line_states_the_shipped_rate_limits():
    line = grab_line()
    assert [line.count(s) for s in SAID] == [1, 1, 1]
    assert line.index(SAID[0]) < line.index(SAID[1]) < line.index(SAID[2])
    # what it kept: the showback sentence before, the one-process sentence after
    assert line.startswith("- In this library: the monitor records each attempt's cost, and `report --by tag:<key>` "
                           "sums spend, failures and fallbacks by a tag the caller passes with each call, such as a "
                           "team or a service, so showback per service needs no gateway. " + SAID[0])
    assert line.endswith(SAID[2] + "The budget and those limits hold inside one process; a limit shared by many "
                         "services still needs a gateway or the provider's own.")
    note = NOTE.read_text(encoding="utf-8")
    for gone in GONE + REPLACED + REPLACED_V1_809:
        assert gone not in note, gone
    assert "no rate limit" not in note and "clears the bar instead of taking" not in note
    assert line.isascii() and "\u2014" not in line and "\u2013" not in line


def test_no_other_line_of_the_note_names_the_limiter():
    # named test_no_other_line_of_the_note_names_a_rate_limit until row T90 (at v1.808, review iter-697 nit 6):
    # the Grab section's Mechanism, Result and source lines name Grab's own rate limits, which this does not read
    lines = NOTE.read_text(encoding="utf-8").split("\n")
    markers = ("RateLimited", "rpm_limit", "tpm_limit")
    named = [x for x in lines if "limiter" in x.lower() or any(m in x for m in markers)]
    assert named == [grab_line()]


def test_the_line_states_the_package_as_it_is():
    # "a minute by default" and "half by default": the constructor's and from_registry's defaults
    for fn in (RateLimiter, RateLimiter.from_registry):
        params = inspect.signature(fn).parameters
        assert (params["batch_share"].default, params["window_s"].default) == (0.5, 60.0), fn
    assert {"rpm_limit", "tpm_limit"} <= {f.name for f in dataclasses.fields(Model)}
    assert inspect.signature(Executor).parameters["rate_limiter"].default is None
    # the line names both as the package's own (review iter-697 nit 5: an issubclass check could not fail)
    assert {"RateLimiter", "RateLimited"} <= set(model_routing.__all__)
    source = (ROOT / "model_routing" / "executor.py").read_text(encoding="utf-8")
    assert '"throttled"' in source
    # "so nothing waits": no sleep in the executor or in budget.py, where `RateLimiter.reserve` lives
    for name in ("executor.py", "budget.py"):
        text = (ROOT / "model_routing" / name).read_text(encoding="utf-8")
        assert "time.sleep" not in text and "sleep(" not in text and "import sleep" not in text, name


# "so nothing waits" by the syntax tree (row T93, review iter-701 nit 1): the string check above misses a wait
# under another name, `threading.Event().wait(t)`, `Condition.wait(t)` and `Lock.acquire(timeout=t)`
WAITS = ("sleep", "wait")


def waits(source):
    """The lines of `source` that import a name `sleep`, call a name or attribute `sleep` or `wait`, or call
    `acquire` given a timeout: a `timeout` keyword, a `**` mapping, a second argument or a starred one."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if any("sleep" in (alias.name.rsplit(".", 1)[-1], alias.asname) for alias in node.names):
                found.append(node.lineno)
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
            timed = (len(node.args) > 1 or any(isinstance(arg, ast.Starred) for arg in node.args)
                     or any(keyword.arg in ("timeout", None) for keyword in node.keywords))
            if name in WAITS or (name == "acquire" and timed):
                found.append(node.lineno)
    return sorted(found)


def test_nothing_in_the_executor_or_the_limiter_sleeps_or_waits():
    for name in ("executor.py", "budget.py"):  # `.call` and `RateLimiter.reserve`
        assert waits((ROOT / "model_routing" / name).read_text(encoding="utf-8")) == [], name


@pytest.mark.parametrize("line", [
    "from time import sleep", "from time import sleep as nap", "time.sleep(0)", "sleep(1)", "asyncio.sleep(1)",
    "threading.Event().wait(0)", "self._ready.wait(timeout=1)", "self._lock.acquire(timeout=0)",
    "self._lock.acquire(True, 1)", "self._lock.acquire(*args)", "self._lock.acquire(**kwargs)",
])
def test_the_walk_finds_each_wait(line):
    assert waits(f"x = 1\n{line}\n") == [2]


@pytest.mark.parametrize("line", [
    "once.acquire(blocking=False)", "self._lock.acquire()", "self._lock.acquire(False)",
    "with self._lock:\n    pass", '"""it never sleeps or waits"""', "time.monotonic()", "sleep = 0",
])
def test_the_walk_lets_pass_what_does_not_wait(line):
    assert waits(f"x = 1\n{line}\n") == []


def test_design_4_6_states_the_limits_as_shipped():
    design = DESIGN.read_text(encoding="utf-8")
    four6 = design.split("### 4.6 Budgets", 1)[1].split("\n### ", 1)[0]
    lines = four6.split("\n")
    [v1_600] = [x for x in lines if x.startswith("- Not in this version: a limit shared across processes (14), ")]
    assert v1_600.startswith("- Not in this version: a limit shared across processes (14), request and token limits "
                             "per route being v1.786's `RateLimiter` and v1.789's registry fields, below, and the "
                             "executor's use of them from 7 v1.792 to v1.799 (row BUDGET2; restated at v1.802, row "
                             "BUDGET2d1); the README paragraph and its code block are v1.600's (row B1d); ")
    [v1_786] = [x for x in lines if x.startswith("  - Not in this version: the registry's `rpm_limit` and `tpm_limit` "
                                                 "(row BUDGET2b), which v1.789 adds (below); ")]
    assert v1_786.count("the executor reserving each attempt and moving a refused one to the next route entry, "
                        "`throttled` then on the call's later attempt records (row BUDGET2c; restated at v1.803, row "
                        "DOC66), which 7 v1.792 begins for `.call` and v1.799 ends, "
                        "every call method then running under a limiter; README (row BUDGET2d2), which v1.804 adds "
                        "(below); "
                        "`research/production-lessons.md`'s Grab line, which said the library had no rate limit, true "
                        "of `select`, and of the executor until 7 v1.792, restated at v1.802 (below; row BUDGET2d1). "
                        "A reservation counts the tokens it states, ") == 1
    for gone in ("whose Grab line still says", "to the next admitted route", "which v1.786's `RateLimiter`, below, "
                 "begins", "(row BUDGET2d)", "with `throttled` in its record", "each later record of the call carrying",
                 "it reads the limits from a registry row's", "and an attempt it refuses moves",
                 "(7 v1.795), so nothing waits, each later attempt record"):  # the last until v1.809 (row T91)
        assert gone not in four6, gone
    # the v1.802 sub-bullet follows v1.796's, and v1.803's (row DOC66) follows it, ending 4.6 until v1.804's (row
    # BUDGET2d2) followed it, which ended 4.6 until v1.809's (row T91) followed it, which ended 4.6 until v1.811's
    # (row BUDGET3b) followed it
    at = [i for i, x in enumerate(lines) if x.startswith("  - v1.802 the note (row BUDGET2d1, the first part of row ")]
    assert len(at) == 1 and lines[at[0] - 1].startswith("  - v1.796 share, sums and tests (row BUDGET2c2c")
    mine = lines[at[0]]
    assert lines[at[0] + 1].startswith("  - v1.803 each call path (row DOC66, ")
    assert lines[at[0] + 2].startswith("  - v1.804 README (row BUDGET2d2, ")
    assert lines[at[0] + 3].startswith("  - v1.820 README restated (row DOC67): ")  # from v1.820, after v1.804's
    assert lines[at[0] + 4].startswith("  - v1.809 wordings (row T91, ")
    assert lines[at[0] + 5].startswith("  - v1.811 a close (row BUDGET3, part BUDGET3b): ")
    assert lines[at[0] + 6].startswith("  - v1.816 several models at once (row BUDGET5, ")  # ended 4.6 to v1.872
    assert lines[at[0] + 7].startswith("  - v1.873 a limiter of the caller's own (row BUDGET7, ")  # ended 4.6 to v1.1194
    # from v1.1195 (row RL1), whose block of ten lines ended 4.6 to v1.1198
    assert lines[at[0] + 8].startswith("- v1.1195 a `RateLimiter` key ")
    assert lines[at[0] + 18].startswith("- v1.1199 a `RateLimiter` method's `model` ")  # from v1.1199 (row RL2), whose block of ten lines ends 4.6
    assert all(not x.strip() for x in lines[at[0] + 28:])
    for said in ("drops \"but no rate limit\" and its planned change, which moved batch work \"to the next route that "
                 "clears the bar\", and states what the library does (restated at v1.803 and v1.809, below; rows "
                 "DOC66 and T91): ",
                 "and from v1.789 `RateLimiter.from_registry` builds one from a registry's `rpm_limit` and "
                 "`tpm_limit`; ",
                 "a plain, cascade or pair entry it refuses moves the call to its next route entry as a provider error "
                 "does, a fallback under the bar included (7 v1.792), or raises `RateLimited` when the last entry "
                 "tried is refused, so nothing waits, a procedure's refused model call being raised into its `fn` (7 "
                 "v1.795) and each later attempt record of the call, or of a workflow's step, carrying `throttled` "
                 "(8.1 v1.792); from 7 v1.799 every call method runs under it, a pair run counted as one request of "
                 "each side whatever its harness sends. ",
                 "The line keeps its one-process sentence, and no other line of the note names a rate limit as "
                 "planned. ",
                 "No package module, README byte, route, decision, record, README transcript or evidence file "
                 "changes; README's paragraph is row BUDGET2d2's. ",
                 "Tests (tests/test_rate_limit_note.py): "):
        assert mine.count(said) == 1, said
    assert mine.isascii() and "\u2014" not in mine and "\u2013" not in mine


def test_design_and_changelog_state_v1_802_and_the_status_line_no_longer_holds_it():
    # named test_design_changelog_and_status_state_v1_802 until row T90 (at v1.808, review iter-697 nit 9's siblings):
    # v1.802's clause left the Status line at v1.807 (row CACHE6b), its CHANGELOG line staying
    design = DESIGN.read_text(encoding="utf-8")
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads
    # its clause came second from v1.803 (row DOC66), ended the line from v1.806 (row CACHE6a) and left it at
    # v1.807 (row CACHE6b), its CHANGELOG line staying
    assert "; v1.802, docs and tests: " not in status and "(row BUDGET2d1)" not in status
    # v1.797's clause left the line at v1.802, v1.798's at v1.803 (row DOC66), v1.799's at v1.804 (row
    # BUDGET2d2), v1.800's at v1.805 (row FIT2), v1.801's at v1.806 (row CACHE6a) and v1.802's at v1.807 (row
    # CACHE6b), and from v1.809 (row T91), where v1.804's left it, v1.805's ended it; the oldest clause kept ends it
    # (v1.891's at v1.895, row T134), which the end pin below names
    assert "v1.797, spec, code and tests: " not in status and status.isascii()
    assert "v1.798, spec, code and tests: " not in status and "v1.799, spec, code and tests: " not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-403].startswith("- v1.802 (2026-12-04): docs and tests (4.6, row BUDGET2d, part BUDGET2d1). "
                                    "`research/production-lessons.md`'s Grab `In this library` line drops "
                                    "\"but no rate limit\" and its planned change ")
    assert changelog[-403].endswith(" No code behaviour, route, decision, record, README byte or evidence file changes.")
    assert len(changelog[-403].encode("utf-8")) <= 600 and changelog[-403].isascii()


# --- 4.6 v1.803 (row DOC66): each fact the restated words state, checked by a run -------------------------------------

def test_throttled_is_on_the_later_attempt_records_alone_and_a_refused_entry_writes_none():
    # f/a's window holds its one request, so the call moves to f/b, whose 0.006 crosses half of the 0.01 warn budget
    limiter = _limiter({"f/a": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    ledger = BudgetLedger([Budget("w", 0.01, "warn")])
    executor, provider, log = _executor(limiter, ledger=ledger)
    assert _call(executor).model == "f/b" and [model for model, _ in provider.calls] == ["f/b"]
    assert abs(ledger.spent_usd("w") - B_COST) < 1e-15
    [attempt] = [r for r in log.records if "budget_event" not in r]  # no record of the refused f/a
    [budget] = [r for r in log.records if "budget_event" in r]
    assert (attempt["model"], attempt["throttled"]) == ("f/b", True)
    assert (budget["budget_event"], budget["share"]) == ("warn", 0.5)
    assert "throttled" not in budget and "throttle_moves" not in budget


def test_a_workflows_later_step_carries_no_throttled():
    limiter = workflow_limiter({"f/small": {"rpm_limit": 1}})
    limiter.reserve("f/small", 0)
    executor, provider, log = workflow_executor(limiter)
    assert workflow_run(executor).routes == (("extract", "f/large"), ("check", "f/large"))
    first, second = log.records
    assert (first["task"], first["throttled"]) == ("extract", True)
    assert second["task"] == "check" and "throttled" not in second


def test_a_procedures_refused_model_call_is_met_inside_fn_and_neither_moves_nor_ends_the_call():
    seen = []

    def catching(value, call):
        try:
            call(SMALL)
        except RateLimited as exc:
            seen.append(exc)
            return ProcedureResult("handled")
        return ProcedureResult("called")

    executor, provider, log = procedure_executor(_refusing())
    result = procedure_call(executor, "t", [_proc(catching)])
    assert (result.model, result.text) == (PID, "handled") and provider.calls == []
    assert [type(exc) for exc in seen] == [RateLimited] and seen[0].model == "f/m"


def test_a_rows_limits_limit_nothing_without_a_limiter_and_from_registry_reads_them():
    registry = Registry([dataclasses.replace(A, rpm_limit=1), B])
    stats = Stats()
    stats.add("o", "f/a", 95, 100)
    stats.add("o", "f/b", 98, 100)
    log = Log()  # tests/test_executor_rate_limits.py's; this defined its own until row T91 (review iter-698 nit 2)
    executor = Executor(Router(registry, {"o": Task("o", 0.8)}, stats), FakeProvider({"f/a": _ok, "f/b": _ok}),
                        monitor=log, clock=lambda: 0.0, now=lambda: "2026-12-04T00:00:00Z")
    assert [_call(executor).model for _ in range(3)] == ["f/a", "f/a", "f/a"]
    assert len(log.records) == 3 and all("throttled" not in r for r in log.records)
    limiter = RateLimiter.from_registry(registry, clock=lambda: 0.0)
    limiter.reserve("f/a", 0)
    with pytest.raises(RateLimited):
        limiter.reserve("f/a", 0)
    with pytest.raises(ValueError):
        limiter.counts("f/b")  # a row that states neither is counted nowhere


def test_a_pair_counts_one_request_of_each_side_whatever_its_harness_reports():
    lim = pair_limiter(ALL)
    ex, monitor = pair_executor(lim)

    def loud(root, leaf, messages):  # reports ten times each side's tokens
        return {"text": "answer", **{key: 10 * value for key, value in SIDES.items()}}

    assert ex.call_pair("t", ROOTS, LEAVES, PAIR_MESSAGES, loud).model == FIRST
    [record] = monitor.records
    assert record["root_input_tokens"] == 10 * SIDES["root_input_tokens"]
    one = {"requests": 1, "tokens": SIDE, "batch_requests": 0, "batch_tokens": 0}
    assert lim.counts("r/strong") == lim.counts("l/cheap") == one


def test_design_4_6_v1_803_states_each_call_path():
    design = DESIGN.read_text(encoding="utf-8")
    four6 = design.split("### 4.6 Budgets", 1)[1].split("\n### ", 1)[0]
    [mine] = [x for x in four6.split("\n") if x.startswith("  - v1.803 each call path (row DOC66, review iter-697 "
                                                           "should-fix 1 and 2, nits 1, 2 and 4): ")]
    for said in ("`throttled` is on attempt records alone (8.1 v1.792), the executor's budget records written without "
                 "it, and a shadow's record, written under its own `call_id` after the routed call, without it even "
                 "when the routed call was throttled (restated at v1.809, row T91), and in `.call_workflow` on the "
                 "later attempt records of the step whose entry was refused, never a later step's, ",
                 "A procedure entry's refused model call is raised into its `fn` (7 v1.795), never moving the call or "
                 "raising `RateLimited` whole, ",
                 "A row's `rpm_limit` and `tpm_limit` are read by `RateLimiter.from_registry` alone (4.1 v1.789), so "
                 "an executor given no limiter routes and calls a row that states them as one that states neither, ",
                 "one request of each side per pair run, at its hold's sizes, whatever its harness sends, a harness "
                 "reserving each side call it makes not being in this version (restated at v1.809, row T91, where it "
                 "named the row alone). ",
                 "The v1.786 Not-in-this-version clause above says `throttled` is on the call's later attempt "
                 "records, where it said in its record, since a refused attempt writes none (7 v1.792). ",
                 "No package module, README byte, route, decision, record, README transcript or evidence file "
                 "changes; README's paragraph is row BUDGET2d2's. ",
                 "Tests (tests/test_rate_limit_note.py): "):
        assert mine.count(said) == 1, said
    assert mine.isascii() and len(mine.encode("utf-8")) <= 6_000
    assert "whatever its harness sends (row BUDGET6)" not in design  # until v1.809 (row T91, review iter-698 nit 1)


def test_design_and_changelog_state_v1_803_and_the_status_line_no_longer_holds_it():
    # named test_design_changelog_and_status_state_v1_803 until row T90 (at v1.808, review iter-697 nit 9's siblings):
    # v1.803's clause left the Status line at v1.808 (row T87), its CHANGELOG line staying
    design = DESIGN.read_text(encoding="utf-8")
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads
    # its clause came second from v1.804 (row BUDGET2d2), ended the line from v1.807 (row CACHE6b), where v1.802's
    # clause left it, and left it at v1.808 (row T87), its CHANGELOG line staying
    assert "; v1.803, docs and tests: " not in status and "(row DOC66)" not in status
    assert status.count("; v1.") == 4 and status.isascii()  # five clauses, the five newest versions
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-402].startswith("- v1.803 (2026-12-04): docs and tests (4.6, row DOC66, review iter-697 should-fix "
                                    "1 and 2, nits 1, 2 and 4). `research/production-lessons.md`'s Grab line and "
                                    "DESIGN 4.6's v1.786 clause and v1.802 sub-bullet say `throttled` is on later "
                                    "attempt records alone, a workflow's per step, ")
    assert changelog[-402].endswith(" No code behaviour, route, decision, record, README byte or evidence file changes.")
    assert len(changelog[-402].encode("utf-8")) <= 600 and changelog[-402].isascii()


# --- 4.6 v1.809 (row T91, review iter-698 nits 1 to 5): the restated wordings -----------------------------------------

def test_the_grab_line_says_nothing_waits_before_the_procedure_clause():
    line = grab_line()
    moved = line.index("tried is refused, so nothing waits, while a procedure's refused model call is raised into "
                       "the ")
    assert moved < line.index("procedure's function; each later attempt record of the call")
    assert line.count("waits") == 1


def test_this_file_reads_the_executor_tests_log_and_its_docstring_no_v1_802_words():
    import test_executor_rate_limits
    assert Log is test_executor_rate_limits.Log
    source = Path(__file__).read_text(encoding="utf-8")
    assert not [x for x in source.split("\n") if x.lstrip().startswith("class Log")]
    assert "its limits read from a registry row's" not in __doc__
    assert __doc__.count("`RateLimiter.from_registry` building one from a registry's `rpm_limit` and `tpm_limit` "
                         "(restated at\nv1.809, row T91: ") == 1


def test_design_4_6_v1_809_states_its_wordings():
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet ends 4.6
    # named test_design_4_6_v1_809_states_its_wordings_last until v1.811 (row BUDGET3b), whose sub-bullet follows it
    # and ends 4.6
    design = DESIGN.read_text(encoding="utf-8")
    four6 = design.split("### 4.6 Budgets", 1)[1].split("\n### ", 1)[0]
    # from v1.1195 (row RL1): 4.6 up to v1.1195's block, which follows v1.873's sub-bullet and ends 4.6
    rows = [x for x in four6.split("\n- v1.1195 a `RateLimiter` key ", 1)[0].split("\n") if x]
    # one further from the end from v1.873 (row BUDGET7a), whose sub-bullet ends 4.6
    assert rows[-3].startswith("  - v1.811 a close (row BUDGET3, part BUDGET3b): ")
    mine = rows[-4]
    assert mine.startswith("  - v1.809 wordings (row T91, review iter-698 nits 1, 3, 4 and 5; nit 2 is a test's): ")
    assert rows[-5].startswith("  - v1.820 README restated (row DOC67): ")  # from v1.820, after v1.804's
    assert rows[-6].startswith("  - v1.804 README (row BUDGET2d2, ")
    for said in ("three places above are restated, each marked. ",
                 "The v1.803 sub-bullet says a shadow's record carries no `throttled` or `throttle_moves`: it is "
                 "written under its own `call_id` after the routed call (7, Shadows), so it is no attempt record of "
                 "that call, and 8.1 v1.792 gives either key to no other record, so it has neither even when the "
                 "routed call was throttled, ",
                 "tests/test_rate_limit_readme.py `test_a_shadow_sent_after_a_routed_refusal_carries_neither_key`, "
                 "row T92, runs it). ",
                 "Its pair clause says what it leaves out, a harness reserving each side call it makes, where it "
                 "named a row no other text explains (nit 1). ",
                 "The Grab line and the v1.802 sub-bullet put \"so nothing waits\" right after the `RateLimited` "
                 "clause and before the procedure clause, to which it read as bound alone (nit 4). ",
                 "No package module, README byte, route, decision, record, README transcript or evidence file "
                 "changes. ",
                 "Tests (tests/test_rate_limit_note.py): "):
        assert mine.count(said) == 1, said
    assert mine.isascii() and "\u2014" not in mine and "\u2013" not in mine and len(mine.encode("utf-8")) <= 6_000
    # 8.1 v1.792, which the sub-bullet reads: no record but the attempt records named carries either key
    [eight] = [x for x in design.split("\n") if x.startswith("- v1.792 `throttled` (bool) and `throttle_moves` ")]
    assert eight.endswith("No other record has either key, so a call no limiter refused keeps v1.791's keys.")
    assert design.count("shadow route under the routed call's decision, with its own `call_id`, ") == 1  # 7, Shadows


def test_design_and_changelog_state_v1_809_and_its_clause_has_left_the_status_line():
    # named test_design_changelog_and_status_state_v1_809 until row T131a (at v1.1134, review iter-1124 should-fix 2)
    design = DESIGN.read_text(encoding="utf-8")
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads
    # its clause came second from v1.810 (row BUDGET3a), was the last from v1.813 (row BUDGET4a) and left the line
    # at v1.814 (row BUDGET4b), its CHANGELOG line staying
    assert "; v1.809, " not in status and "(row T91)" not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and status.count("; v1.") == 4
    assert "; v1.804, " not in status and status.isascii()  # v1.804's clause left the line at v1.809
    assert "; v1.805, " not in status  # and v1.805's at v1.810
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-396].startswith("- v1.809 (2026-12-05): docs and tests (4.6, row T91, review iter-698 nits 1 to "
                                    "5). DESIGN 4.6's v1.803 sub-bullet says a shadow's record, written under its own "
                                    "`call_id`, carries no `throttled` even when the routed call was throttled, ")
    assert changelog[-396].endswith(" No code behaviour, route, decision, record, README transcript or evidence file "
                                  "changes.")
    assert len(changelog[-396].encode("utf-8")) <= 600 and changelog[-396].isascii()
    assert changelog[-397].startswith("- v1.808 (2026-12-05): ")
