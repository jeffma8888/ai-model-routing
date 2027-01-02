"""DESIGN 7 v1.896 (row DEADLINE5): a whole-call deadline for a workflow run.

`.call_workflow(..., deadline_s=None)` takes the deadline `.call` takes (v1.876), checked the same way after the
checks `.call_workflow` made before v1.896, and read once at the run's start: each step runs its route under it as
`.call` does, its time counted from the run's read, so the cut before an entry (v1.876), `.deadline_cut` on what the
step raises (v1.877), one deadline record under a monitor with the run's tags (v1.878) and the time left to a provider
whose `complete` takes it (v1.884). A cut step ends the run as a failed step does and no later step runs. Committed
ahead of the code (v1.896 red commit): on v1.895 `.call_workflow` takes no `deadline_s`, so every test that passes one
fails, and so do the parameter and docstring tests.
"""

import inspect
import itertools
import json
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Completion, Executor, FakeProvider, Policy, RateLimited, RateLimiter
from test_executor_deadline import Reads, Ticking, _slow
from test_executor_health import Clock
from test_executor_time_left import Timed
from test_workflow_rate_limits import LARGE_DOWN, MESSAGES, PICK, SCRIPT, TS, WF, Log, _fail, _router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
# from v1.904 (row DEADLINE8)
S904 = "; from v1.904 a shadow run on the caller's thread passes it, v1.904; pointer added at v1.904, row DEADLINE8"
NO_DASH = ("\u2013", "\u2014")
RUN_TAGS = {"workflow": "intake", "workflow_run": "id0"}


def _executor(script=SCRIPT, clock=None, provider=None, **kwargs):
    """test_workflow_rate_limits' router (extract on f/small then f/large, check on f/large then f/small) with a
    clock that counts its reads and an ID factory that keeps each ID it draws."""
    log, counter, drawn = Log(), itertools.count(), []

    def ids():
        drawn.append(f"id{next(counter)}")
        return drawn[-1]
    clock = clock or Clock()
    provider = provider or FakeProvider(dict(script))
    executor = Executor(_router(), provider, monitor=log, clock=clock, now=lambda: TS, id_factory=ids, **kwargs)
    return executor, provider, log, clock, drawn


def _decision(executor):
    decision = executor.router.select_workflow(WF, "cost_effective")
    assert decision.chosen.routes == PICK
    return decision


def _called(provider):
    return [model for model, _ in provider.calls]


def _json(records):
    return [json.dumps(record, sort_keys=True) for record in records]


def _answer(text):
    return lambda messages: Completion(text, 1000, 100)


# --- the parameter -----------------------------------------------------------------------------------------------

def test_deadline_s_is_the_last_parameter_keyword_only_after_workflow_with_default_none():
    params = list(inspect.signature(Executor.call_workflow).parameters.values())
    assert [p.name for p in params[-2:]] == ["workflow", "deadline_s"]
    assert params[-1].kind is inspect.Parameter.KEYWORD_ONLY and params[-1].default is None


def test_call_pair_and_call_delegated_take_one():
    # named test_call_pair_still_takes_no_deadline_and_call_delegated_takes_one until v1.899 (row DEADLINE6),
    # which gives `.call_pair` one (tests/test_executor_deadline_pair.py)
    assert "deadline_s" in inspect.signature(Executor.call_pair).parameters
    assert "deadline_s" in inspect.signature(Executor.call_delegated).parameters


BAD = [0, 0.0, -1, float("nan"), float("inf"), 10 ** 400, True, "1", [1]]


@pytest.mark.parametrize("value", BAD, ids=[f"bad{i}" for i in range(len(BAD))])
def test_a_bad_deadline_is_refused_before_any_clock_read_id_select_or_call(value):
    executor, provider, log, clock, drawn = _executor()
    decision = _decision(executor)
    selects = []
    select = executor.router.select
    executor.router.select = lambda *args, **kwargs: selects.append(args) or select(*args, **kwargs)
    with pytest.raises(ValueError) as raised:
        executor.call_workflow(decision, MESSAGES, deadline_s=value)
    assert str(raised.value) == f"deadline_s must be None or a finite number above 0, got {value!r}"
    assert (clock.reads, drawn, selects, provider.calls, log.records) == (0, [], [], [], [])
    assert executor.call_workflow(decision, MESSAGES).run_id == "id0"  # no ID was drawn


def test_the_checks_before_v1_896_come_first():
    executor, provider, log, clock, drawn = _executor()
    decision = _decision(executor)
    with pytest.raises(ValueError) as raised:
        executor.call_workflow(decision, MESSAGES, tags={"workflow": "x"}, deadline_s=0)
    assert str(raised.value) == "tag names workflow are set by call_workflow; pass other names"
    with pytest.raises(ValueError) as raised:  # the last check before v1.896
        executor.call_workflow(decision, MESSAGES, validate="x", deadline_s=0)
    assert str(raised.value) == "validate must be None, a callable or a mapping of step to callable, got str"
    assert (clock.reads, drawn, provider.calls, log.records) == (0, [], [], [])


@pytest.mark.parametrize("value", [1, 0.25, 10 ** 6])
def test_a_good_deadline_is_taken(value):
    executor, provider, log, clock, drawn = _executor()
    run = executor.call_workflow(_decision(executor), MESSAGES, deadline_s=value)
    assert run.routes == PICK and run.error is None


# --- the cut -------------------------------------------------------------------------------------------------------

def test_a_first_step_answering_past_the_deadline_leaves_the_second_step_no_entry_to_start():
    clock = Clock()
    executor, provider, log, _, drawn = _executor({"f/small": _slow(clock, 5.0, _answer("E")),
                                                   "f/large": _answer("C")}, clock=clock)
    run = executor.call_workflow(_decision(executor), MESSAGES, deadline_s=3.0)
    assert _called(provider) == ["f/small"]
    assert [result.text for result in run.results] == ["E"]  # the deadline stops no entry once started
    assert run.routes == (("extract", "f/small"), ("check", "f/large")) and run.failed_step == "check"
    error = run.error
    assert isinstance(error, AllModelsFailed) and error.attempts == ()
    assert error.deadline_cut == ("f/large", "f/small")
    assert str(error) == "all 0 routed models failed for task 'check'; 2 not tried past the deadline"
    assert run.cost_usd == run.results[0].attempts[0].cost_usd
    assert drawn == ["id0", "id1", "id2"]  # the run, then each step's call
    assert [(r["call_id"], r.get("model"), r.get("deadline_event")) for r in log.records] == [
        ("id1", "f/small", None), ("id2", None, "cut")]
    # the start read, the read before f/small, its two latency reads and the read before f/large, then none
    assert clock.reads == 5


def test_a_cut_inside_the_first_step_runs_no_later_step():
    clock = Clock()
    executor, provider, log, _, drawn = _executor({"f/small": _slow(clock, 5.0, _fail), "f/large": _answer("C")},
                                                  clock=clock)
    built = []

    def step_messages(step, results):
        built.append(step)
        return MESSAGES[step]
    run = executor.call_workflow(_decision(executor), step_messages, deadline_s=3.0)
    assert built == ["extract"] and _called(provider) == ["f/small"]
    assert run.results == () and run.routes == PICK and run.failed_step == "extract"
    assert [(a.model, a.outcome) for a in run.error.attempts] == [("f/small", "error")]
    assert run.error.deadline_cut == ("f/large",)
    assert str(run.error) == "all 1 routed models failed for task 'extract'; 1 not tried past the deadline"
    assert drawn == ["id0", "id1"]  # no ID for the step not run
    assert [(r["call_id"], r.get("outcome") or r.get("deadline_event")) for r in log.records] == [
        ("id1", "error"), ("id1", "cut")]
    assert clock.reads == 5


def test_elapsed_exactly_at_the_deadline_cuts_and_under_it_the_next_step_runs():
    clock = Clock()
    executor, provider, log, _, _ = _executor({"f/small": _slow(clock, 3.0, _answer("E")),
                                               "f/large": _answer("C")}, clock=clock)
    run = executor.call_workflow(_decision(executor), MESSAGES, deadline_s=3.0)
    assert run.failed_step == "check" and run.error.deadline_cut == ("f/large", "f/small")
    clock = Clock()
    executor, provider, log, _, _ = _executor({"f/small": _slow(clock, 2.5, _answer("E")),
                                               "f/large": _answer("C")}, clock=clock)
    run = executor.call_workflow(_decision(executor), MESSAGES, deadline_s=3.0)
    assert run.error is None and run.routes == PICK and _called(provider) == ["f/small", "f/large"]


def test_a_cut_after_a_refused_entry_raises_its_rate_limited_with_the_run_and_the_cut():
    limiter = RateLimiter({"f/large": {"rpm_limit": 1}}, clock=lambda: 0.0)
    limiter.reserve("f/large", 0)  # f/large's one request in the window is used
    clock = Ticking()  # start 0, before f/small 1, its latency 2 and 3, before f/large 4, before f/small 5
    executor, provider, log, _, _ = _executor(clock=clock, rate_limiter=limiter)
    with pytest.raises(RateLimited) as raised:
        executor.call_workflow(_decision(executor), MESSAGES, deadline_s=4.5)
    assert raised.value.model == "f/large" and raised.value.deadline_cut == ("f/small",)
    run = raised.value.run
    assert run.failed_step == "check" and run.error is raised.value and [r.text for r in run.results] == ["E"]
    assert _called(provider) == ["f/small"]
    assert [r.get("outcome") or r.get("throttle_event") or r.get("deadline_event") for r in log.records] == [
        "ok", "refused", "cut"]
    assert log.records[-1]["deadline_cut"] == ["f/small"] and log.records[-1]["elapsed_s"] == 5.0
    assert clock.reads == 6


# --- the record ----------------------------------------------------------------------------------------------------

def test_the_deadline_record_holds_the_step_s_id_and_task_the_policy_label_and_the_run_s_tags():
    clock = Clock()
    policy = Policy(name="tenant-a")
    assert policy.label == "tenant-a"
    executor, provider, log, _, _ = _executor({"f/small": _slow(clock, 5.0, _answer("E")),
                                               "f/large": _answer("C")}, clock=clock)
    run = executor.call_workflow(_decision(executor), MESSAGES, tags={"team": "x"}, policy=policy, deadline_s=3)
    assert run.failed_step == "check"
    record = log.records[-1]
    assert record == {"ts": TS, "call_id": "id2", "task": "check", "flavor": "cost_effective", "policy": "tenant-a",
                      "tags": {"team": "x", **RUN_TAGS}, "deadline_event": "cut", "deadline_s": 3.0,
                      "elapsed_s": 5.0, "deadline_cut": ["f/large", "f/small"]}
    assert list(record) == ["ts", "call_id", "task", "flavor", "policy", "tags", "deadline_event", "deadline_s",
                            "elapsed_s", "deadline_cut"]
    assert list(record["tags"]) == ["team", "workflow", "workflow_run"] and type(record["deadline_s"]) is float
    assert all(r["tags"] == record["tags"] and r["policy"] == "tenant-a" for r in log.records)


# --- the time left -------------------------------------------------------------------------------------------------

def test_each_step_s_provider_calls_get_the_run_s_time_left():
    clock = Clock()
    provider = Timed({"f/small": _slow(clock, 4.0, _answer("E")), "f/large": _answer("C")})
    executor, _, log, _, _ = _executor(clock=clock, provider=provider)
    run = executor.call_workflow(_decision(executor), MESSAGES, deadline_s=10.0)
    assert run.error is None and run.routes == PICK
    assert provider.lefts == [("f/small", 10.0), ("f/large", 6.0)]
    assert clock.reads == 7  # the start read, then a loop read and two latency reads per step


def test_a_provider_call_reached_with_no_time_left_is_not_made():
    # start, before f/small, its latency start and end, before f/large, f/large's latency start, before f/small
    clock = Reads(0.0, 0.0, 0.0, 2.0, 2.0, 3.0, 3.0)
    provider = Timed(SCRIPT)
    executor, _, log, _, _ = _executor(clock=clock, provider=provider)
    run = executor.call_workflow(_decision(executor), MESSAGES, deadline_s=3.0)
    assert provider.lefts == [("f/small", 3.0)] and _called(provider) == ["f/small"]
    assert run.failed_step == "check"
    [attempt] = run.error.attempts
    assert (attempt.model, attempt.outcome) == ("f/large", "error")
    assert attempt.error == "ProviderError: deadline of 3.0 s reached before the provider call"
    assert run.error.deadline_cut == ("f/small",)
    assert [r.get("outcome") or r.get("deadline_event") for r in log.records] == ["ok", "error", "cut"]
    assert clock.reads == 7


# --- without a deadline, or one not reached ------------------------------------------------------------------------

def test_a_deadline_not_reached_leaves_the_run_and_every_record_as_without_one():
    outcomes = []
    for deadline in (None, 100.0):
        clock = Clock()
        script = {"f/small": _slow(clock, 2.0, SCRIPT["f/small"]), "f/large": LARGE_DOWN["f/large"]}
        executor, provider, log, _, drawn = _executor(script, clock=clock)
        run = executor.call_workflow(_decision(executor), MESSAGES, tags={"team": "x"}, deadline_s=deadline)
        outcomes.append((run.routes, [(r.call_id, r.model, r.text) for r in run.results], run.cost_usd,
                         run.failed_step, run.error, _called(provider), drawn, _json(log.records), clock.reads))
    assert outcomes[0][:8] == outcomes[1][:8]
    assert outcomes[0][0] == (("extract", "f/small"), ("check", "f/small"))  # check fell back after f/large failed
    # two latency reads per provider call; with the deadline the start read and one loop read per entry started
    assert outcomes[0][8] == 6 and outcomes[1][8] == 10


def test_without_a_deadline_a_provider_that_takes_time_left_is_given_none():
    provider = Timed(SCRIPT)
    executor, _, _, _, _ = _executor(provider=provider)
    executor.call_workflow(_decision(executor), MESSAGES)
    assert [(model, repr(left)) for model, left in provider.lefts] == [("f/small", "ABSENT"), ("f/large", "ABSENT")]


# --- the docstring and the documents -------------------------------------------------------------------------------

def test_the_docstring_says_the_run_takes_one_deadline_across_its_steps():
    doc = " ".join(Executor.call_workflow.__doc__.split())
    assert "From v1.896 ``deadline_s``, checked as :meth:`call`'s is, bounds the whole run" in doc
    assert "no later step runs (DESIGN 7 v1.896)" in doc


def _seven():
    text = DESIGN.read_text(encoding="utf-8")
    start = text.index("\n## 7. Execution with fallback")
    return text[start:text.index("\n## 8. Monitoring", start)].strip("\n").split("\n")


def test_design_7_holds_the_v1_896_bullet_its_limits_and_its_tests_before_v1_899_s():
    # from v1.901 (row DEADLINE7) v1.901's bullet and two sub-bullets follow v1.900's
    # from v1.900 (row DEADLINE6b) v1.900's bullet and two sub-bullets follow v1.899's
    # named test_design_7_ends_with_the_v1_896_bullet_its_limits_and_its_tests until v1.899 (row DEADLINE6),
    # whose bullet and two sub-bullets follow them
    lines = _seven()
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    bullet, limits, tests = lines[-31:-28]  # from v1.908 (row DEADLINE10), whose three lines end 7
    assert lines[-10].startswith("- v1.908 a procedure's `fn` reads the time left ")  # from v1.908 (row DEADLINE10)
    assert lines[-13].startswith("- v1.906 a hand-off's route checked against the registry ")  # from v1.906 (row VAL2)
    assert lines[-16].startswith("- v1.905 a deadline for a cascade's strong leg ")  # from v1.905 (row DEADLINE9)
    assert lines[-19].startswith("- v1.904 a deadline for an inline shadow ")  # from v1.904 (row DEADLINE8)
    assert lines[-32].startswith("  - Tests (tests/test_executor_deadline_delegated.py): ")
    assert lines[-28].startswith("- v1.899 a deadline for a pair call ")  # from v1.899 (row DEADLINE6)
    assert lines[-25].startswith("- v1.900 the time left reaches a harness ")  # from v1.900 (row DEADLINE6b)
    assert lines[-22].startswith("- v1.901 a deadline for a hand-off given a harness ")  # from v1.901 (row DEADLINE7)
    assert bullet.startswith("- v1.896 a deadline for a workflow run (row DEADLINE5; v1.876 to v1.878, v1.884 and "
                             "v1.893): ")
    for words in ("`.call_workflow` gains a last keyword-only parameter, `deadline_s=None`, after `workflow`",
                  "any other value raises v1.876's `ValueError` after the checks `.call_workflow` made before v1.896 "
                  "and before any clock read, ID, `select` or call",
                  "the run reads `clock` once right after its checks, before the run's ID",
                  "with the step's `call_id` and `task`, any `policy` label and the run's tags, `workflow` and "
                  "`workflow_run` among them, its `elapsed_s` from the run's read (v1.878)",
                  "and no later step runs: no `step_messages` call, `select`, ID, provider call or record."):
        assert bullet.count(words) == 1, words
    assert limits.startswith("  - Stated limits: the run reads the deadline only in its steps' route loops")
    assert limits.count("`.call_pair` and a hand-off given a `harness` still take no deadline (v1.893; from v1.899 "
                        "`.call_pair` takes one, v1.899" + "; pointer added at v1.899, row DEADLINE6; from v1.901 a "
                        "hand-off given a `harness` takes one, v1.901; pointer added at v1.901, row DEADLINE7)") == 1  # from v1.901 (row DEADLINE7)
    assert tests.startswith("  - Tests (tests/test_executor_deadline_workflow.py): ")
    for line in (bullet, limits, tests):
        assert line.isascii() and not any(d in line for d in NO_DASH)


def test_the_six_statements_that_call_workflow_takes_no_deadline_point_to_v1_896():
    text = DESIGN.read_text(encoding="utf-8")
    # from v1.899 (row DEADLINE6) each is followed by v1.899's pointer inside the parentheses
    pointer = "; pointer added at v1.896, row DEADLINE5"
    assert text.count(pointer + ")") == 0 and text.count(pointer + "; from v1.899 ") == 6
    p6 = "; pointer added at v1.899, row DEADLINE6)"
    # from v1.901 (row DEADLINE7) the hand-off given a harness gains v1.901's pointer after v1.899's or v1.900's
    p7 = "; pointer added at v1.899, row DEADLINE6; from v1.901 a hand-off given a `harness` takes one, v1.901"
    p7 += "; pointer added at v1.901, row DEADLINE7)"
    p7w = "; pointer added at v1.899, row DEADLINE6; from v1.901 a cut hand-off given a `harness` writes one, "
    p7w += "v1.901; pointer added at v1.901, row DEADLINE7)"
    p7r = "; pointer added at v1.899, row DEADLINE6; from v1.901 also by a `.call_delegated` hand-off given a "
    p7r += "`harness`, 7 v1.901; pointer added at v1.901, row DEADLINE7)"
    # from v1.900 (row DEADLINE6b) the time-left statement gains v1.900's pointer after v1.899's
    p6b = "; pointer added at v1.899, row DEADLINE6; from v1.900 it passes a harness that takes it the time left, v1.900; pointer added at "
    p6b += "v1.900, row DEADLINE6b; from v1.901 a hand-off given a `harness` passes it as `.call_pair` does, "
    p6b += "v1.901; pointer added at v1.901, row DEADLINE7)"
    after = "; pointer added at v1.893, row DEADLINE3; from v1.896 "
    for words in (after + "`.call_workflow` takes one, v1.896" + pointer + "; from v1.899 `.call_pair` takes one, "
                  "v1.899" + p7 + ";",
                  after + "`.call_workflow` takes one, v1.896" + pointer + "; from v1.899 `.call_pair` takes one, "
                  "v1.899" + p7 + ".",
                  after + "a `.call_workflow` step cut writes one, v1.896" + pointer + "; from v1.899 a cut "
                  "`.call_pair` call writes one, v1.899" + p7w + ",",
                  after + "`.call_workflow` passes it, v1.896" + pointer + "; from v1.899 `.call_pair` takes one "
                  "but passes none, v1.899" + p6b[:-1] + S904 + ").",  # from v1.904 (row DEADLINE8)
                  "(row DEADLINE5 takes `.call_workflow`; from v1.896 it takes one, v1.896" + pointer + "; from "
                  "v1.899 `.call_pair` takes one, its raises carrying the cut",
                  after + "also by a `.call_workflow` step, 7 v1.896" + pointer + "; from v1.899 also by a "
                  "`.call_pair` call, 7 v1.899" + p7r + ", once for each call"):
        assert text.count(words) == 1, words


def test_the_changelog_holds_v1_896_before_v1_897_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_ends_the_status_line until v1.901 (row DEADLINE7), whose line follows v1.900's and
    # whose clause leads, pushing this one off
    # named ..._and_its_clause_comes_fourth until v1.900 (row DEADLINE6b), whose line follows v1.899's and whose
    # clause leads, pushing v1.895's off
    # named ..._and_its_clause_comes_third until v1.899 (row DEADLINE6), whose line follows v1.898's and whose
    # clause leads
    # named ..._and_its_clause_comes_second until v1.898 (row DOC82), whose line follows v1.897's and whose
    # clause leads
    # named test_the_changelog_ends_with_v1_896_and_the_status_line_leads_with_it until v1.897 (row DOC81),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-309]  # from v1.903 (row DOC49)
    assert last.startswith("- v1.896 (2026-12-10): spec, code and tests (7, 8.1, row DEADLINE5). `.call_workflow` "
                           "takes a keyword-only `deadline_s`, checked as `.call`'s is and read once at the run's "
                           "start")
    assert last.count("a cut step ends the run as a failed step does, no later step run") == 1
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.896 ") for line in changelog) == 1
    assert changelog[-310].startswith("- v1.895 (2026-12-10): ")
    assert changelog[-308].startswith("- v1.897 (2026-12-10): ")  # from v1.897 (row DOC81)
    assert changelog[-307].startswith("- v1.898 (2026-12-10): ")  # from v1.898 (row DOC82)
    assert changelog[-306].startswith("- v1.899 (2026-12-10): ")  # from v1.899 (row DEADLINE6)
    assert changelog[-305].startswith("- v1.900 (2026-12-10): ")  # from v1.900 (row DEADLINE6b)
    assert changelog[-304].startswith("- v1.901 (2026-12-10): ")  # from v1.901 (row DEADLINE7)
    assert changelog[-303].startswith("- v1.902 (2026-12-11): ")  # from v1.902 (row DOC83)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.913 (row ENSEMBLE2), whose clause leads
    assert status.count("(row CL1); v1.1203, spec, code and tests: ") == 1  # v1.1203's second
    assert status.count("(row CAL2); v1.1202, spec, code and tests: ") == 1  # v1.1202's third
    assert status.count("(row REG4); v1.1201, spec, code and tests: ") == 1  # v1.1201's fourth
    assert status.count("(row SESS4); v1.1200, spec, code and tests: ") == 1  # v1.1200's fifth
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1191, " not in status and "(row IDX2)" not in status  # from v1.1196 (row WFSTEP1)
    assert "; v1.1190, " not in status and "(row IDX1)" not in status  # from v1.1195 (row RL1)
    assert "; v1.1189, " not in status and "(row PROV1)" not in status  # from v1.1194 (row EXCL2)
    assert "; v1.1188, " not in status and "(row PAIRTOK4)" not in status  # from v1.1193 (row REG2)
    assert "; v1.1187, " not in status and "(row COMPTOK2)" not in status  # from v1.1192 (row IDX3)
    assert "; v1.1186, " not in status and "(row PAIRTOK1)" not in status  # from v1.1191 (row IDX2)
    assert "; v1.1185, " not in status and "(row COMPTOK1)" not in status  # from v1.1190 (row IDX1)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1182, " not in status and "(row SHOWN12)" not in status  # from v1.1187 (row COMPTOK2)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1171, " not in status and "(row PROCOVF1)" not in status  # from v1.1176 (row EST2)
    assert "; v1.1170, " not in status and "(row WFOVF1)" not in status  # from v1.1175 (row PAIRC1)
    assert "; v1.1169, " not in status and "(row PRTDIG1)" not in status  # from v1.1174 (row DELOVF4)
    assert "; v1.1168, " not in status and "(row BRFST1)" not in status  # from v1.1173 (row DELOVF3)
    assert "; v1.1167, " not in status and "(row DELOVF1)" not in status  # from v1.1172 (row DELOVF2)
    assert "; v1.1166, " not in status and "(row CALTOK1)" not in status  # from v1.1171 (row PROCOVF1)
    assert "; v1.1165, " not in status and "(row STTOK2)" not in status  # from v1.1170 (row WFOVF1)
    assert "; v1.1164, " not in status and "(row STTOK1)" not in status  # from v1.1169 (row PRTDIG1)
    assert "; v1.1163, " not in status and "(row STCNT3)" not in status  # from v1.1168 (row BRFST1)
    assert "; v1.1162, " not in status and "(row STCNT2)" not in status  # from v1.1167 (row DELOVF1)
    assert "; v1.1161, " not in status and "(row STCNT1)" not in status  # from v1.1166 (row CALTOK1)
    assert "; v1.1160, " not in status and "(row EVTOK1)" not in status  # from v1.1165 (row STTOK2)
    assert "; v1.1159, " not in status and "(row OUTC2)" not in status  # from v1.1164 (row STTOK1)
    assert "; v1.1158, " not in status and "(row WIL1)" not in status  # from v1.1163 (row STCNT3)
    assert "; v1.1157, " not in status and "(row DELEV1)" not in status  # from v1.1162 (row STCNT2)
    assert "; v1.1156, " not in status and "(row TASKTOK1)" not in status  # from v1.1161 (row STCNT1)
    assert "; v1.1155, " not in status and "(row TIER1)" not in status  # from v1.1160 (row EVTOK1)
    assert "; v1.1154, " not in status and "(row RW2b)" not in status  # from v1.1159 (row OUTC2)
    assert "; v1.1153, " not in status and "(row RW2a)" not in status  # from v1.1158 (row WIL1)
    assert "; v1.1152, " not in status and "(row RW2)" not in status  # from v1.1157 (row DELEV1)
    assert "; v1.1151, " not in status and "(row TASK5a)" not in status  # from v1.1156 (row TASKTOK1)
    assert "; v1.1150, " not in status and "(row TASK5)" not in status  # from v1.1155 (row TIER1)
    assert "; v1.1149, " not in status and "(row SPLIT1a)" not in status  # from v1.1154 (row RW2b)
    assert "; v1.1148, " not in status and "(row CI38i)" not in status  # from v1.1153 (row RW2a)
    assert "; v1.1147, " not in status and "(row CI38h)" not in status  # from v1.1152 (row RW2)
    assert "; v1.1146, " not in status and "(row SPLIT1)" not in status  # from v1.1151 (row TASK5a)
    assert "; v1.1145, " not in status and "(row EST1a)" not in status  # from v1.1150 (row TASK5)
    assert "; v1.1144, " not in status and "(row EST1)" not in status  # from v1.1149 (row SPLIT1a)
    assert "; v1.1143, " not in status and "(row OUTC1)" not in status  # from v1.1148 (row CI38i)
    assert "; v1.1142, " not in status and "(row CI38g)" not in status  # from v1.1147 (row CI38h)
    assert "; v1.1141, " not in status and "(row CI38f)" not in status  # from v1.1146 (row SPLIT1)
    assert "; v1.1140, " not in status and "(row REPBY1)" not in status  # from v1.1145 (row EST1a)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
    assert "; v1.1134, " not in status and "(row BUD4)" not in status  # from v1.1139 (row ITEMS1)
    assert "; v1.1133, " not in status and "(row STKEY3)" not in status  # from v1.1138 (row BUDF1)
    assert "; v1.1132, " not in status and "(row STKEY2)" not in status  # from v1.1137 (row JSON6)
    assert "; v1.1131, " not in status and "(row BUD3)" not in status  # from v1.1136 (row TASK4)
    assert "; v1.1130, " not in status and "(row CI38e)" not in status  # from v1.1135 (row TASK3)
    assert "; v1.1129, " not in status and "(row CI38d)" not in status  # from v1.1134 (row BUD4)
    assert "; v1.1128, " not in status and "(row SCOPE3)" not in status  # from v1.1133 (row STKEY3)
    assert "; v1.1127, " not in status and "(row CASC1)" not in status  # from v1.1132 (row STKEY2)
    assert "; v1.1126, " not in status and "(row PRIOR1)" not in status  # from v1.1131 (row BUD3)
    assert "; v1.1125, " not in status and "(row PRIOR2)" not in status  # from v1.1130 (row CI38e)
    assert "; v1.1124, " not in status and "(row WF1)" not in status  # from v1.1129 (row CI38d)
    assert "; v1.1123, " not in status and "(row SHADOW1)" not in status  # from v1.1128 (row SCOPE3)
    assert "; v1.1122, " not in status and "(row POL3)" not in status  # from v1.1127 (row CASC1)
    assert "; v1.1121, " not in status and "(row FAM1b)" not in status  # from v1.1126 (row PRIOR1)
    assert "; v1.1120, " not in status and "(row HEALTH4)" not in status  # from v1.1125 (row PRIOR2)
    assert "; v1.1119, " not in status and "(row SCOPE2)" not in status  # from v1.1124 (row WF1)
    assert "; v1.1118, " not in status and "(row SLICE4)" not in status  # from v1.1123 (row SHADOW1)
    assert "; v1.1117, " not in status and "(row SLICE3)" not in status  # from v1.1122 (row POL3)
    assert "; v1.1116, " not in status and "(row CI38c)" not in status  # from v1.1121 (row FAM1b)
    assert "; v1.1115, " not in status and "(row SLICE2)" not in status  # from v1.1120 (row HEALTH4)
    assert "; v1.1114, " not in status and "(row SLICE1)" not in status  # from v1.1119 (row SCOPE2)
    assert "; v1.1113, " not in status and "(row HEALTH3f)" not in status  # from v1.1118 (row SLICE4)
    assert "; v1.1112, " not in status and "(row TASKN2a)" not in status  # from v1.1117 (row SLICE3)
    assert "; v1.1111, " not in status and "(row TASKN3)" not in status  # from v1.1116 (row CI38c)
    assert "; v1.1110, " not in status and "(row TASKN2)" not in status  # from v1.1115 (row SLICE2)
    assert "; v1.1109, " not in status and "(row BUD2)" not in status  # from v1.1114 (row SLICE1)
    assert "; v1.1108, " not in status and "(row BUD1)" not in status  # from v1.1113 (row HEALTH3f)
    assert "; v1.1107, " not in status and "(row CI38a)" not in status  # from v1.1112 (row TASKN2a)
    assert "; v1.1106, " not in status and "(row TASKN1)" not in status  # from v1.1111 (row TASKN3)
    assert "; v1.1105, " not in status and "(row HEALTH3d)" not in status  # from v1.1110 (row TASKN2)
    assert "; v1.1104, " not in status and "(row HEALTH3c)" not in status  # from v1.1109 (row BUD2)
    assert "; v1.1103, " not in status and "(row HEALTH3)" not in status  # from v1.1108 (row BUD1)
    assert "; v1.1102, " not in status and "(row STKEY1a)" not in status  # from v1.1107 (row CI38a)
    assert "; v1.1101, " not in status and "(row CAL3d)" not in status  # from v1.1106 (row TASKN1)
    assert "; v1.1100, " not in status and "(row FAM1)" not in status  # from v1.1105 (row HEALTH3d)
    assert "; v1.1099, " not in status and "(row FAMEX1)" not in status  # from v1.1104 (row HEALTH3c)
    assert "; v1.1098, " not in status and "(row CAL3c)" not in status  # from v1.1103 (row HEALTH3)
    assert "; v1.1097, " not in status and "(row MSG1d)" not in status  # from v1.1102 (row STKEY1a)
    assert "; v1.1096, " not in status and "(row EXEC3b)" not in status  # from v1.1101 (row CAL3d)
    assert "; v1.1095, " not in status and "(row STKEY1)" not in status  # from v1.1100 (row FAM1)
    assert "; v1.1094, " not in status and "(row JSONV1b)" not in status  # from v1.1099 (row FAMEX1)
    assert "; v1.1093, " not in status and "(row JSONV1a)" not in status  # from v1.1098 (row CAL3c)
    assert "; v1.1092, " not in status and "(row JSONV1)" not in status  # from v1.1097 (row MSG1d)
    assert "; v1.1091, " not in status and "(row EXCL1)" not in status  # from v1.1096 (row EXEC3b)
    assert "; v1.1090, " not in status and "(row EXEC3a)" not in status  # from v1.1095 (row STKEY1)
    assert "; v1.1089, " not in status and "(row EXEC3)" not in status  # from v1.1094 (row JSONV1b)
    assert "; v1.1088, " not in status and "(row EXEC2)" not in status  # from v1.1093 (row JSONV1a)
    assert "; v1.1087, " not in status and "(row EXEC1b)" not in status  # from v1.1092 (row JSONV1)
    assert "; v1.1086, " not in status and "(row EXEC1a)" not in status  # from v1.1091 (row EXCL1)
    assert "; v1.1085, " not in status and "(row EXEC1)" not in status  # from v1.1090 (row EXEC3a)
    assert "; v1.1084, " not in status and "(row ROUTER1b)" not in status  # from v1.1089 (row EXEC3)
    assert "; v1.1083, " not in status and "(row ROUTER1a)" not in status  # from v1.1088 (row EXEC2)
    assert "; v1.1082, " not in status and "(row ROUTER1)" not in status  # from v1.1087 (row EXEC1b)
    assert "; v1.1081, " not in status and "(row MSG1c)" not in status  # from v1.1086 (row EXEC1a)
    assert "; v1.1080, " not in status and "(row MSG1b)" not in status  # from v1.1085 (row EXEC1)
    assert "; v1.1079, " not in status and "(row MSG1a)" not in status  # from v1.1084 (row ROUTER1b)
    assert "; v1.1078, " not in status and "(row TAG1c)" not in status  # from v1.1083 (row ROUTER1a)
    assert "; v1.1077, " not in status and "(row TAG2)" not in status  # from v1.1082 (row ROUTER1)
    assert "; v1.1076, " not in status and "(row MSG1)" not in status  # from v1.1081 (row MSG1c)
    assert "; v1.1075, " not in status and "(row TAG1b)" not in status  # from v1.1080 (row MSG1b)
    assert "; v1.1074, " not in status and "(row TAG1a)" not in status  # from v1.1079 (row MSG1a)
    assert "; v1.1073, " not in status and "(row COUNT1)" not in status  # from v1.1078 (row TAG1c)
    assert "; v1.1072, " not in status and "(row CAL3a)" not in status  # from v1.1077 (row TAG2)
    assert "; v1.1071, " not in status and "(row NUM2)" not in status  # from v1.1076 (row MSG1)
    assert "; v1.1070, " not in status and "(row SAME4e)" not in status  # from v1.1075 (row TAG1b)
    assert "; v1.1069, " not in status and "(row SAME4d)" not in status  # from v1.1074 (row TAG1a)
    assert "; v1.1068, " not in status and "(row SAME4c)" not in status  # from v1.1073 (row COUNT1)
    assert "; v1.1067, " not in status and "(row SAME4b)" not in status  # from v1.1072 (row CAL3a)
    assert "; v1.1066, " not in status and "(row SAME4a)" not in status  # from v1.1071 (row NUM2)
    assert "; v1.1065, " not in status and "(row SAME4)" not in status  # from v1.1070 (row SAME4e)
    assert "; v1.1064, " not in status and "(row NUM1b)" not in status  # from v1.1069 (row SAME4d)
    assert "; v1.1063, " not in status and "(row NUM1a)" not in status  # from v1.1068 (row SAME4c)
    assert "; v1.1062, " not in status and "(row NUM1)" not in status  # from v1.1067 (row SAME4b)
    assert "; v1.1061, " not in status and "(row SAME3)" not in status  # from v1.1066 (row SAME4a)
    assert "; v1.1060, " not in status and "(row JSON5)" not in status  # from v1.1065 (row SAME4)
    assert "; v1.1059, " not in status and "(row JSON4a)" not in status  # from v1.1064 (row NUM1b)
    assert "; v1.1058, " not in status and "(row JSON4)" not in status  # from v1.1063 (row NUM1a)
    assert "; v1.1057, " not in status and "(row CI43)" not in status  # from v1.1062 (row NUM1)
    assert "; v1.1056, " not in status and "(row JSON3)" not in status  # from v1.1061 (row SAME3)
    assert "; v1.1055, " not in status and "(row SAME2)" not in status  # from v1.1060 (row JSON5)
    assert "; v1.1054, " not in status and "(row ARGS6b)" not in status  # from v1.1059 (row JSON4a)
    assert "; v1.1053, " not in status and "(row ARGS5b)" not in status  # from v1.1058 (row JSON4)
    assert "; v1.1052, " not in status and "(row ARGS5a)" not in status  # from v1.1057 (row CI43)
    assert "; v1.1051, " not in status and "(row ARGS6a)" not in status  # from v1.1056 (row JSON3)
    assert "; v1.1050, " not in status and "(row ARGS6)" not in status  # from v1.1055 (row SAME2)
    assert "; v1.1049, " not in status and "(row ARGS5)" not in status  # from v1.1054 (row ARGS6b)
    assert "; v1.1048, " not in status and "(row CAL5a)" not in status  # from v1.1053 (row ARGS5b)
    assert "; v1.1047, " not in status and "(row ARGS3b)" not in status  # from v1.1052 (row ARGS5a)
    assert "; v1.1046, " not in status and "(row OPP3a)" not in status  # from v1.1051 (row ARGS6a)
    assert "; v1.1045, " not in status and "(row ARGS4b)" not in status  # from v1.1050 (row ARGS6)
    assert "; v1.1044, " not in status and "(row ARGS4a)" not in status  # from v1.1049 (row ARGS5)
    assert "; v1.1043, " not in status and "(row ARGS4)" not in status  # from v1.1048 (row CAL5a)
    assert "; v1.1042, " not in status and "(row ARGS3a)" not in status  # from v1.1047 (row ARGS3b)
    assert "; v1.1041, " not in status and "(row DOC117)" not in status  # from v1.1046 (row OPP3a)
    assert "; v1.1040, " not in status and "(row STATS1d)" not in status  # from v1.1045 (row ARGS4b)
    assert "; v1.1039, " not in status and "(row T148)" not in status  # from v1.1044 (row ARGS4a)
    assert "; v1.1038, " not in status and "(row CAL6d)" not in status  # from v1.1043 (row ARGS4)
    assert "; v1.1037, " not in status and "(row OPP3)" not in status  # from v1.1042 (row ARGS3a)
    assert "; v1.1036, " not in status and "(row ARGS3)" not in status  # from v1.1041 (row DOC117)
    assert "; v1.1035, " not in status and "(row DOC116)" not in status  # from v1.1040 (row STATS1d)
    assert "; v1.1034, " not in status and "(row DOC115)" not in status  # from v1.1039 (row T148)
    assert "; v1.1033, " not in status and "(row DOC113)" not in status  # from v1.1038 (row CAL6d)
    assert "; v1.1032, " not in status and "(row DOC114)" not in status  # from v1.1037 (row OPP3)
    assert "; v1.1031, " not in status and "(row STATS2)" not in status  # from v1.1036 (row ARGS3)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029 (row CAL10e)
    assert "; v1.1023, " not in status and "(row OUT4b)" not in status  # from v1.1028 (row ARGS2)
    assert "; v1.1022, " not in status and "(row OUT4)" not in status  # from v1.1027 (row CAL10a)
    assert "; v1.1021, " not in status and "(row OUT3)" not in status  # from v1.1026 (row CAL10d)
    assert "; v1.1020, " not in status and "(row ARGS1)" not in status  # from v1.1025 (row CAL10c)
    assert "; v1.1019, " not in status and "(row CAL9d)" not in status  # from v1.1024 (row CAL10b)
    assert "; v1.1018, " not in status and "(row CAL9c)" not in status  # from v1.1023 (row OUT4b)
    assert "; v1.1017, " not in status and "(row CAL10)" not in status  # from v1.1022 (row OUT4)
    assert "; v1.1016, " not in status and "(row CAL9b)" not in status  # from v1.1021 (row OUT3)
    assert "; v1.1015, " not in status and "(row CAL9)" not in status  # from v1.1020 (row ARGS1)
    assert "; v1.1014, " not in status and "(row CAL8b)" not in status  # from v1.1019 (row CAL9d)
    assert "; v1.1013, " not in status and "(row CAL7e)" not in status  # from v1.1018 (row CAL9c)
    assert "; v1.1012, " not in status and "(row CAL7d)" not in status  # from v1.1017 (row CAL10)
    assert "; v1.1011, " not in status and "(row CAL8a)" not in status  # from v1.1016 (row CAL9b)
    assert "; v1.1010, " not in status and "(row CAL7c)" not in status  # from v1.1015 (row CAL9)
    assert "; v1.1009, " not in status and "(row CAL7b)" not in status  # from v1.1014 (row CAL8b)
    assert "; v1.1008, " not in status and "(row CAL7)" not in status  # from v1.1013 (row CAL7e)
    assert "; v1.1007, " not in status and "(row CAL6e)" not in status  # from v1.1012 (row CAL7d)
    assert "; v1.1006, " not in status and "(row CAL8)" not in status  # from v1.1011 (row CAL8a)
    assert "; v1.1005, " not in status and "(row DOC112)" not in status  # from v1.1010 (row CAL7c)
    assert "; v1.1004, " not in status and "(row STATS1b)" not in status  # from v1.1009 (row CAL7b)
    assert "; v1.1003, " not in status and "(row CAL6b)" not in status  # from v1.1008 (row CAL7)
    assert "; v1.1002, " not in status and "(row CAL6a)" not in status  # from v1.1007 (row CAL6e)
    assert "; v1.1001, " not in status and "(row CAL6)" not in status  # from v1.1006 (row CAL8)
    assert "; v1.1000, " not in status and "(row STATS1)" not in status  # from v1.1005 (row DOC112)
    assert "; v1.999, " not in status and "(row CAL5)" not in status  # from v1.1004 (row STATS1b)
    assert "; v1.998, " not in status and "(row SAME1)" not in status  # from v1.1003 (row CAL6b)
    assert "; v1.997, " not in status and "(row CAL4a)" not in status  # from v1.1002 (row CAL6a)
    assert "; v1.996, " not in status and "(row CAL4)" not in status  # from v1.1001 (row CAL6)
    assert "; v1.995, " not in status and "(row CAL3b)" not in status  # from v1.1000 (row STATS1)
    assert "; v1.994, " not in status and "(row CAL3)" not in status  # from v1.999 (row CAL5)
    assert "; v1.993, " not in status and "(row DOC111)" not in status  # from v1.998 (row SAME1)
    assert "; v1.992, " not in status and "(row DOC110)" not in status  # from v1.997 (row CAL4a)
    assert "; v1.991, " not in status and "(row DOC109)" not in status  # from v1.996 (row CAL4)
    assert "; v1.990, " not in status and "(row CAL1)" not in status  # from v1.995 (row CAL3b)
    assert "; v1.989, " not in status and "(row DOC108)" not in status  # from v1.994 (row CAL3)
    assert "; v1.988, " not in status and "(row REC14a)" not in status  # from v1.993 (row DOC111)
    assert "; v1.987, " not in status and "(row REC14)" not in status  # from v1.992 (row DOC110)
    assert "; v1.986, " not in status and "(row TASK2)" not in status  # from v1.991 (row DOC109)
    assert "; v1.985, " not in status and "(row REG3)" not in status  # from v1.990 (row CAL1)
    assert "; v1.984, " not in status and "(row TASK1)" not in status  # from v1.989 (row DOC108)
    assert "; v1.983, " not in status and "(row JSON2)" not in status  # from v1.988 (row REC14a)
    assert "; v1.982, " not in status and "(row LOG8a)" not in status  # from v1.987 (row REC14)
    assert "; v1.981, " not in status and "(row LOG8)" not in status  # from v1.986 (row TASK2)
    assert "; v1.980, " not in status and "(row LOG7)" not in status  # from v1.985 (row REG3)
    assert "; v1.979, " not in status and "(row JSON1)" not in status  # from v1.984 (row TASK1)
    assert "; v1.978, " not in status and "(row LOG6s)" not in status  # from v1.983 (row JSON2)
    assert "; v1.977, " not in status and "(row LOG6q)" not in status  # from v1.982 (row LOG8a)
    assert "; v1.976, " not in status and "(row PRICE3)" not in status  # from v1.981 (row LOG8)
    assert "; v1.975, " not in status and "(row LOG6o)" not in status  # from v1.980 (row LOG7)
    assert "; v1.974, " not in status and "(row LOG6l)" not in status  # from v1.979 (row JSON1)
    assert "; v1.973, " not in status and "(row LOG6j)" not in status  # from v1.978 (row LOG6s)
    assert "; v1.972, " not in status and "(row LOG6e)" not in status  # from v1.977 (row LOG6q)
    assert "; v1.971, " not in status and "(row LOG6d)" not in status  # from v1.976 (row PRICE3)
    assert "; v1.970, " not in status and "(row LOG6b)" not in status  # from v1.975 (row LOG6o)
    assert "; v1.969, " not in status and "(row LOG6g)" not in status  # from v1.974 (row LOG6l)
    assert "; v1.968, " not in status and "(row LOG6c)" not in status  # from v1.973 (row LOG6j)
    assert "; v1.967, " not in status and "(row LOG6a)" not in status  # from v1.972 (row LOG6e)
    assert "; v1.966, " not in status and "(row LOG6)" not in status  # from v1.971 (row LOG6d)
    assert "; v1.965, " not in status and "(row LOG5i)" not in status  # from v1.970 (row LOG6b)
    assert "; v1.964, " not in status and "(row LOG5g)" not in status  # from v1.969 (row LOG6g)
    assert "; v1.963, " not in status and "(row LOG5e)" not in status  # from v1.968 (row LOG6c)
    assert "; v1.962, " not in status and "(row LOG5b)" not in status  # from v1.967 (row LOG6a)
    assert "; v1.961, " not in status and "(row LOG5a)" not in status  # from v1.966 (row LOG6)
    assert "; v1.960, " not in status and "(row LOG5)" not in status  # from v1.965 (row LOG5i)
    assert "; v1.959, " not in status and "(row LOG3c)" not in status  # from v1.964 (row LOG5g)
    assert "; v1.958, " not in status and "(row LOG2e)" not in status  # from v1.963 (row LOG5e)
    assert "; v1.957, " not in status and "(row LOG2d)" not in status  # from v1.962 (row LOG5b)
    assert "; v1.956, " not in status and "(row LOG2b)" not in status  # from v1.961 (row LOG5a)
    assert "; v1.955, " not in status and "(row LOG2c)" not in status  # from v1.960 (row LOG5)
    assert "; v1.954, " not in status and "(row LOG4)" not in status  # from v1.959 (row LOG3c)
    assert "; v1.953, " not in status and "(row LOG3b)" not in status  # from v1.958 (row LOG2e)
    assert "; v1.952, " not in status and "(row LOG2)" not in status  # from v1.957 (row LOG2d)
    assert "; v1.951, " not in status and "(row LOG3)" not in status  # from v1.956 (row LOG2b)
    assert "; v1.950, " not in status and "(row DOC103)" not in status  # from v1.955 (row LOG2c)
    assert "; v1.949, " not in status and "(row REC23)" not in status  # from v1.954 (row LOG4)
    assert "; v1.948, " not in status and "(row REC22)" not in status  # from v1.953 (row LOG3b)
    assert "; v1.947, " not in status and "(row REC21)" not in status  # from v1.952 (row LOG2)
    assert "; v1.946, " not in status and "(row REC20)" not in status  # from v1.951 (row LOG3)
    assert "; v1.945, " not in status and "(row REC19)" not in status  # from v1.950 (row DOC103)
    assert "; v1.944, " not in status and "(row REC18)" not in status  # from v1.949 (row REC23)
    assert "; v1.943, " not in status and "(row REC17)" not in status  # from v1.948 (row REC22)
    assert "; v1.942, " not in status and "(row REC12)" not in status  # from v1.947 (row REC21)
    assert "; v1.941, " not in status and "(row REC10)" not in status  # from v1.946 (row REC20)
    assert "; v1.940, " not in status and "(row REC7)" not in status  # from v1.945 (row REC19)
    assert "; v1.939, " not in status and "(row REC3)" not in status  # from v1.944 (row REC18)
    assert "; v1.938, " not in status and "(row REC2)" not in status  # from v1.943 (row REC17)
    assert "; v1.937, " not in status and "(row REC5)" not in status  # from v1.942 (row REC12)
    assert "; v1.936, " not in status and "(row REC6)" not in status  # from v1.941 (row REC10)
    assert "; v1.935, " not in status and "(row REC4)" not in status  # from v1.940 (row REC7)
    assert "; v1.934, " not in status and "(row REC1)" not in status  # from v1.939 (row REC3)
    assert "; v1.933, " not in status and "(row DOC100)" not in status  # from v1.938 (row REC2)
    assert "; v1.932, " not in status and "(row DOC102)" not in status  # from v1.937 (row REC5)
    assert "; v1.931, " not in status and "(row DOC101)" not in status  # from v1.936 (row REC6)
    assert "; v1.930, " not in status and "(row PRICE1f)" not in status  # from v1.935 (row REC4)
    assert "; v1.929, " not in status and "(row DOC98)" not in status  # from v1.934 (row REC1)
    assert "; v1.928, " not in status and "(row DOC99)" not in status  # from v1.933 (row DOC100)
    assert "; v1.927, " not in status and "(row DEL1ic2)" not in status  # from v1.932 (row DOC102)
    assert "; v1.926, " not in status and "(row DEL1ic1)" not in status  # from v1.931 (row DOC101)
    assert "; v1.925, " not in status and "(row DEL1ib)" not in status  # from v1.930 (row PRICE1f)
    assert "; v1.907, " not in status and "(row DOC84)" not in status  # from v1.912 (row ENSEMBLE1b)
    assert "; v1.906, " not in status and "(row VAL2)" not in status  # from v1.911 (row DOC90)
    assert "; v1.905, " not in status and "(row DEADLINE9)" not in status  # from v1.910 (row ENSEMBLE1a)
    assert "; v1.904, " not in status and "(row DEADLINE8)" not in status  # from v1.909 (row DOC89)
    assert "; v1.903, " not in status and "(row DOC49)" not in status  # from v1.908 (row DEADLINE10)
    assert "; v1.902, " not in status and "(row DOC83)" not in status  # from v1.907 (row DOC84)
    # v1.908's fifth and last, from v1.912 (row ENSEMBLE1b)
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert "; v1.901, " not in status and "(row DEADLINE7)" not in status  # from v1.906 (row VAL2)
    assert "; v1.899, " not in status and "(row DEADLINE6)" not in status  # from v1.904 (row DEADLINE8)
    assert "; v1.900, " not in status and "(row DEADLINE6b)" not in status  # from v1.905 (row DEADLINE9)
    assert "; v1.898, " not in status and "(row DOC82)" not in status  # from v1.903 (row DOC49)
    assert "; v1.896, " not in status and "(row DEADLINE5)" not in status  # from v1.901 (row DEADLINE7)
    assert "; v1.897, " not in status and "(row DOC81)" not in status  # from v1.902 (row DOC83)
    assert "; v1.895, " not in status and "(row DOC80)" not in status  # from v1.900 (row DEADLINE6b)
    assert status.count("; v1.") == 4 and status.isascii() and "(row DEADLINE3)" not in status  # from v1.898
