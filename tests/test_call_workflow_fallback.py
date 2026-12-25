"""DESIGN 7 v1.735 (row CHAIN2c, CHAIN2a's second part): a workflow step's fallback.

At v1.734 `Executor.call_workflow` ran each step's route alone, so one provider error failed the run although
the step's task allows `max_fallbacks` (4.2). From v1.735 a step whose route fails falls back along its own
task's ranked route, when that route clears the task's bar, and the run's `routes` and line name the route
that answered, so `calibrate --workflows` counts the run under the combination that ran. Committed ahead of
the code (v1.735 red commit): each test fails on v1.734 at its first changed assertion.
"""

import itertools
import math
import re
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Cascade, Completion, Executor, FakeProvider, Model, Monitor,
                           Registry, Router, Task, Workflow, calibrate_from_results)

ROOT = Path(__file__).resolve().parents[1]
TS = "2026-11-29T00:00:00Z"
PRICES = {"f/small": (0.2, 0.6), "f/large": (5.0, 15.0)}
STEPS = ("extract", "check")
WF = Workflow("intake", list(STEPS), 0.5)
WORKFLOWS = {"intake": WF}
PICK = (("extract", "f/small"), ("check", "f/large"))   # the only combination with runs: 40 of 40
MESSAGES = {"extract": [{"role": "user", "content": "pull the fields"}],
            "check": [{"role": "user", "content": "check the fields"}]}
# f/small answers (1000 * 0.2 + 100 * 0.6) / 1e6 = 0.00026, f/large (2000 * 5 + 300 * 15) / 1e6 = 0.0145
SCRIPT = {"f/small": lambda messages: Completion("E", 1000, 100),
          "f/large": lambda messages: Completion("C", 2000, 300)}
SMALL_ONLY = {"f/small": SCRIPT["f/small"]}             # f/large has no script: a ProviderError
CASCADE = Cascade("f/small", "f/large", "sig")
CASCADE_ID = "f/small>f/large@sig"
QUIET = {"sig": lambda text: False}
# 40 of 40 has a Wilson lower bound of about 0.912 at 0.95, over the 0.8 bar; 10 of 40 about 0.14, under it
OVER, UNDER = (40, 40), (10, 40)
BOTH_OVER = {("extract", "f/small"): OVER, ("extract", "f/large"): OVER,
             ("check", "f/small"): OVER, ("check", "f/large"): OVER}


def registry():
    return Registry([Model(m, m.split("/")[1], *PRICES[m], 100_000) for m in PRICES])


def router(trials=BOTH_OVER, **check):
    rows = [{"workflow": "intake", "routes": [{"step": s, "route": r} for s, r in PICK], "correct": True,
             "cost_usd": 0.01} for _ in range(40)]
    stats = calibrate_from_results(rows, workflows=WORKFLOWS)
    for (task, model), (successes, n) in trials.items():
        # a cascade key needs its escalation count; none of these cascades handed up
        stats.add(task, model, successes, n, **({"escalated": 0} if model == CASCADE_ID else {}))
    tasks = {"extract": Task("extract", bar=0.8, min_samples=30),
             "check": Task("check", bar=0.8, min_samples=30, **check)}
    return Router(registry(), tasks, stats)


def ids():
    counter = itertools.count()
    return lambda: f"id{next(counter)}"


def executor(r, script=SCRIPT):
    monitor = Monitor()
    provider = FakeProvider(dict(script))
    ex = Executor(r, provider, monitor, clock=lambda: 0.0, now=lambda: TS, id_factory=ids())
    return ex, provider, monitor


def run_of(r, script=SCRIPT, **kwargs):
    ex, provider, monitor = executor(r, script)
    d = r.select_workflow(WF, "cost_effective")
    assert d.chosen.routes == PICK
    return ex.call_workflow(d, MESSAGES, **kwargs), provider, monitor


def rows(monitor):
    return [(r["task"], r["model"], r["attempt"], r["final"], r["outcome"]) for r in monitor.records]


def combination(run, correct):
    return calibrate_from_results([run.run_line(correct)], workflows=WORKFLOWS).workflow_runs("intake")


# ---- a step's fallback answering --------------------------------------------------------------------------

def test_a_step_whose_route_errs_falls_back_and_its_line_names_the_route_that_answered():
    run, provider, monitor = run_of(router(), SMALL_ONLY)
    assert [model for model, _ in provider.calls] == ["f/small", "f/large", "f/small"]
    assert rows(monitor) == [("extract", "f/small", 0, True, "ok"), ("check", "f/large", 0, False, "error"),
                             ("check", "f/small", 1, True, "ok")]
    # one ID for the run, one per step: the fallback is an attempt of the step's own call
    assert run.run_id == "id0" and [r["call_id"] for r in monitor.records] == ["id1", "id2", "id2"]
    for record in monitor.records:
        assert record["basis"] == "workflow" and "pinned_by" not in record
        assert record["tags"] == {"workflow": "intake", "workflow_run": "id0"}
        assert record["below_bar"] is False and "below_bar_fallback" not in record
    assert run.failed_step is None and run.error is None
    assert run.routes == (("extract", "f/small"), ("check", "f/small"))
    check = run.results[1]
    assert (check.model, check.text, check.decision.primary, check.decision.fallbacks) == (
        "f/small", "E", "f/large", ("f/small",))
    # 0.00026 at extract, 0 for the error, 0.00026 for the fallback's answer
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in monitor.records)
    assert abs(run.cost_usd - 0.00052) < 1e-15
    line = run.run_line(True)
    assert line["routes"] == [{"step": "extract", "route": "f/small"}, {"step": "check", "route": "f/small"}]
    assert combination(run, True) == {(("extract", "f/small"), ("check", "f/small")): (1, 1, run.cost_usd)}


def test_a_route_that_fails_its_validator_falls_back_and_the_run_pays_both_answers():
    run, provider, monitor = run_of(router(), validate={"check": lambda text: text != "C"})
    assert rows(monitor) == [("extract", "f/small", 0, True, "ok"), ("check", "f/large", 0, False, "invalid"),
                             ("check", "f/small", 1, True, "ok")]
    # 0.00026 + 0.0145 for the invalid answer + 0.00026 = 0.01502
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in monitor.records)
    assert abs(run.cost_usd - 0.01502) < 1e-15
    assert run.routes == (("extract", "f/small"), ("check", "f/small"))
    assert combination(run, False) == {(("extract", "f/small"), ("check", "f/small")): (0, 1, run.cost_usd)}


def test_a_cascade_fallback_is_named_by_its_id_whichever_model_answered():
    trials = {**BOTH_OVER, ("check", "f/small"): UNDER, ("check", CASCADE_ID): OVER}
    run, provider, monitor = run_of(router(trials, cascades=(CASCADE,)), SMALL_ONLY, signals=QUIET)
    assert [model for model, _ in provider.calls] == ["f/small", "f/large", "f/small"]
    check = [r for r in monitor.records if r["task"] == "check"]
    assert [(r["model"], r["final"], r["outcome"], r.get("cascade"), r.get("escalated")) for r in check] == [
        ("f/large", False, "error", None, None), ("f/small", True, "ok", CASCADE_ID, False)]
    assert run.results[1].model == "f/small"
    assert run.routes == (("extract", "f/small"), ("check", CASCADE_ID))
    assert combination(run, True) == {(("extract", "f/small"), ("check", CASCADE_ID)): (1, 1, run.cost_usd)}


def test_a_below_bar_fallback_the_task_allows_carries_its_mark():
    trials = {**BOTH_OVER, ("check", "f/small"): UNDER}
    run, _, monitor = run_of(router(trials, fallback_below_bar=True), SMALL_ONLY)
    route, fallback = [r for r in monitor.records if r["task"] == "check"]
    assert (route["model"], route["outcome"], route["below_bar"]) == ("f/large", "error", False)
    assert "below_bar_fallback" not in route
    assert (fallback["model"], fallback["outcome"], fallback["below_bar_fallback"]) == ("f/small", "ok", True)
    assert run.results[1].decision.below_bar_fallbacks == ("f/small",)
    assert run.routes[1] == ("check", "f/small")


def test_fallbacks_are_the_task_s_own_route_without_the_step_s_route_at_most_max_fallbacks():
    trials = {**BOTH_OVER, ("check", CASCADE_ID): OVER}
    # the route answers: v1.734's calls and records, and the step's decision holds its fallbacks
    run, provider, monitor = run_of(router(trials, cascades=(CASCADE,)), signals=QUIET)
    assert [model for model, _ in provider.calls] == ["f/small", "f/large"]
    assert rows(monitor) == [("extract", "f/small", 0, True, "ok"), ("check", "f/large", 0, True, "ok")]
    own = router(trials, cascades=(CASCADE,)).select("check", prompt_tokens=4, cascades=True)
    assert own.primary == "f/small" and set(own.fallbacks) == {CASCADE_ID, "f/large"}
    assert run.results[1].decision.fallbacks == ("f/small", CASCADE_ID)
    assert run.routes == PICK
    run, _, _ = run_of(router(trials, cascades=(CASCADE,), max_fallbacks=1), signals=QUIET)
    assert run.results[1].decision.fallbacks == ("f/small",)


def test_each_step_s_second_select_is_unpinned_with_the_step_s_size_and_none_at_max_fallbacks_0():
    for check, expected in (({}, [("extract", "f/small"), ("extract", None), ("check", "f/large"),
                                  ("check", None)]),
                            ({"max_fallbacks": 0}, [("extract", "f/small"), ("extract", None),
                                                    ("check", "f/large")])):
        r = router(**check)
        d = r.select_workflow(WF, "cost_effective")
        seen, select = [], r.select

        def spy(task, **kwargs):
            seen.append((task, kwargs.get("pin_route"), kwargs.get("prompt_tokens"), kwargs.get("cascades"),
                         kwargs.get("procedures")))
            return select(task, **kwargs)

        r.select = spy
        ex, _, _ = executor(r)
        ex.call_workflow(d, MESSAGES)
        assert [(task, pin) for task, pin, *_ in seen] == expected
        # "pull the fields" and "check the fields" are 15 and 16 characters: 4 tokens each
        assert {(size, cascades, procedures) for _, _, size, cascades, procedures in seen} == {(4, False, ())}


# ---- a step with no fallback runs as at v1.734 ------------------------------------------------------------

@pytest.mark.parametrize("trials, check", [
    (BOTH_OVER, {"max_fallbacks": 0}),                                                     # none allowed
    ({**BOTH_OVER, ("check", "f/small"): UNDER, ("check", "f/large"): UNDER}, {}),   # own select refuses
    ({**BOTH_OVER, ("check", "f/small"): UNDER, ("check", "f/large"): UNDER},
     {"on_no_model": "best_available"}),                                                   # own route under the bar
])
def test_a_step_with_no_fallback_fails_as_at_v1_734(trials, check):
    run, provider, monitor = run_of(router(trials, **check), SMALL_ONLY)
    assert [model for model, _ in provider.calls] == ["f/small", "f/large"]
    assert rows(monitor) == [("extract", "f/small", 0, True, "ok"), ("check", "f/large", 0, True, "error")]
    assert run.failed_step == "check" and isinstance(run.error, AllModelsFailed)
    assert run.error.decision.fallbacks == () and run.routes == PICK
    assert combination(run, False) == {PICK: (0, 1, run.cost_usd)}


def test_a_failed_step_s_line_names_the_chosen_route_and_an_earlier_step_s_fallback():
    # extract's route fails its check and f/large answers it; check's route and its fallback both fail theirs
    run, provider, monitor = run_of(router(), validate={"extract": lambda text: text != "E",
                                                        "check": lambda text: False})
    assert rows(monitor) == [("extract", "f/small", 0, False, "invalid"), ("extract", "f/large", 1, True, "ok"),
                             ("check", "f/large", 0, False, "invalid"), ("check", "f/small", 1, True, "invalid")]
    assert run.failed_step == "check" and [result.model for result in run.results] == ["f/large"]
    assert run.routes == (("extract", "f/large"), ("check", "f/large"))
    with pytest.raises(ValueError, match="failed at step 'check'"):
        run.run_line(True)
    # 0.00026 + 0.0145 at extract, then 0.0145 + 0.00026 at check: 0.02952
    assert run.cost_usd == math.fsum(r["cost_usd"] for r in monitor.records)
    assert abs(run.cost_usd - 0.02952) < 1e-15
    assert combination(run, False) == {(("extract", "f/large"), ("check", "f/large")): (0, 1, run.cost_usd)}


def test_a_below_bar_step_route_s_fallback_records_keep_the_step_s_below_bar():
    trials = {**BOTH_OVER, ("check", "f/large"): UNDER}
    run, _, monitor = run_of(router(trials), SMALL_ONLY)
    check = [r for r in monitor.records if r["task"] == "check"]
    assert [(r["model"], r["outcome"], r["below_bar"]) for r in check] == [
        ("f/large", "error", True), ("f/small", "ok", True)]
    assert all("below_bar_fallback" not in r for r in check)
    assert run.routes[1] == ("check", "f/small")


def test_a_cascade_fallback_whose_signal_is_missing_is_refused_before_the_step_s_first_call():
    trials = {**BOTH_OVER, ("check", "f/small"): UNDER, ("check", CASCADE_ID): OVER}
    ex, provider, monitor = executor(router(trials, cascades=(CASCADE,)))
    d = ex.router.select_workflow(WF, "cost_effective")
    with pytest.raises(ValueError, match=re.escape(f"routed cascade {CASCADE_ID!r} needs a callable for its "
                                                   f"signal 'sig' in signals")):
        ex.call_workflow(d, MESSAGES, signals={"other": lambda text: False})
    assert [model for model, _ in provider.calls] == ["f/small"] and rows(monitor) == [
        ("extract", "f/small", 0, True, "ok")]


# ---- the spec ---------------------------------------------------------------------------------------------

def test_design_changelog_and_note_state_v1_735():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    seven = design[design.index("## 7. "):design.index("## 8. ")]
    assert seven.count("\n- v1.735 a step's fallback (row CHAIN2c, CHAIN2a's second part, 7 v1.732 and v1.734): ") == 1
    assert "  - Tests (tests/test_call_workflow_fallback.py): " in seven
    assert seven.count("(from v1.735, below).\n") == 2 and "(row CHAIN2c).\n" not in seven
    # from v1.736 (row CHAIN2d) its bullet follows this line, which ends v1.735's
    # from v1.737 (row CHAIN2b) it points to 5.2 v1.737
    assert seven.count("  - Not in this version: README's paragraph (from v1.737, 5.2 v1.737).\n- v1.736 ") == 1
    status = design.splitlines()[2]
    # from v1.736 (row CHAIN2d) the v1.735 clause came second, after v1.736's; from v1.740 (row CHAIN3b) it is in
    # CHANGELOG.md alone
    assert "; v1.735, " not in status and "(row CHAIN2c)" not in status
    # until v1.750: v1.749 (row CHAIN6c) to v1.745; v1.750 (row DEMO1) to v1.746 until v1.751; from v1.751 (row DOC59a) v1.751 to v1.747; from v1.752 (row DOC59b) v1.752 to v1.748, from v1.753 (row DOC60) v1.753 to v1.749, from v1.754 (row DOC61) v1.754 to v1.750, from v1.755 (row CHAIN7) v1.755 to v1.751 and from v1.756 (row GATE2) v1.756 to v1.752 until v1.757
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.1113", "v1.1112", "v1.1111", "v1.1110", "v1.1109"]
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    [entry] = [line for line in changelog if line.startswith("- v1.735 ")]  # v1.736 (row CHAIN2d) follows it
    assert entry.startswith("- v1.735 (2026-11-29): spec, code and tests (7, row CHAIN2c). ")
    note = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    assert note.count(" and from v1.735 a step whose route fails falls back along its own task's ranked route, "
                      "the run line naming the route that answered. From v1.737 the README says how to run a "
                      "pick with `Executor.call_workflow`. From v1.739 `Router.select_workflow` takes the "
                      "policy ") == 1  # v1.738 (row DOC57) names the subject; v1.741 (row CHAIN3c) the screen
    for text in [entry, status] + [x for x in seven.splitlines() if "v1.735" in x]:
        assert text.isascii() and len(text.encode("utf-8")) <= 6_000
    assert len(entry.encode("utf-8")) <= 600
