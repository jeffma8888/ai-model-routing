"""DESIGN 7 v1.736 (row CHAIN2d, review iter-602 should-fix 2): a step task's cascade whose id is a registry model.

At v1.734 and v1.735, given `signals`, each step's `select` got `cascades=True` and refused a step whose task
holds a cascade whose `id` is a registry model, so a later step's refusal came after the run's ID was drawn and
after earlier steps ran and were billed. From v1.736 `Executor.call_workflow` refuses it before any ID,
`select`, provider call or record, in `select`'s words. Committed ahead of the code (v1.736 red commit).
"""

import dataclasses
import itertools
import re
from pathlib import Path

import pytest

from model_routing import (Cascade, Completion, Executor, FakeProvider, Model, Monitor, Procedure, ProcedureResult,
                           Registry, Router, Task, Workflow, calibrate_from_results)

ROOT = Path(__file__).resolve().parents[1]
TS = "2026-11-29T00:00:00Z"
PRICES = {"f/small": (0.2, 0.6), "f/large": (5.0, 15.0)}
CASCADE = Cascade("f/small", "f/large", "sig")
CASCADE_ID = "f/small>f/large@sig"
WF = Workflow("intake", ["extract", "check"], 0.5)
WORKFLOWS = {"intake": WF}
ROUTES = (("extract", "f/small"), ("check", "f/small"))
MESSAGES = {"extract": [{"role": "user", "content": "pull the fields"}],
            "check": [{"role": "user", "content": "check the fields"}]}
SCRIPT = {"f/small": lambda messages: Completion("E", 1000, 100),
          "f/large": lambda messages: Completion("C", 2000, 300),
          CASCADE_ID: lambda messages: Completion("M", 500, 50)}
FIRES = {"sig": lambda text: text == "E"}


def poll(value, call):
    return ProcedureResult("shaped " + call(value), tool_calls=1, tool_cost_usd=0.0001)


POLL = Procedure("poll", "v1", poll, max_model_calls=1, max_tool_calls=3, model="f/small")
PROC_ID = "proc:poll@v1+f/small"


def registry(clash):
    models = [Model(m, m.split("/")[1], *PRICES[m], 100_000) for m in PRICES]
    return Registry(models + ([Model(CASCADE_ID, "x", 1.0, 1.0, 100_000)] if clash else []))


def tasks(holder="check"):
    """Both steps' tasks; ``holder``'s task holds the cascade."""
    return {name: Task(name, bar=0.8, min_samples=30, cascades=(CASCADE,) if name == holder else ())
            for name in ("extract", "check")}


def stats():
    rows = [{"workflow": "intake", "routes": [{"step": s, "route": r} for s, r in ROUTES], "correct": True,
             "cost_usd": 0.01} for _ in range(40)]
    return calibrate_from_results(rows, workflows=WORKFLOWS)


def decision(routes=None):
    d = Router(registry(False), tasks(), stats()).select_workflow(WF, "cost_effective")
    assert d.chosen.routes == ROUTES and d.chosen.admitted is True
    if routes is None:
        return d
    return dataclasses.replace(d, chosen=dataclasses.replace(d.chosen, routes=routes))


def executor(clash=True, holder="check"):
    """An executor that counts every ID it draws and every `select` its router makes."""
    router = Router(registry(clash), tasks(holder), stats())
    selects = []

    def select(*args, **kwargs):
        selects.append(args[0] if args else kwargs.get("task_name"))
        return Router.select(router, *args, **kwargs)

    router.select = select
    counter = itertools.count()
    drawn = []
    provider = FakeProvider(dict(SCRIPT))
    ex = Executor(router, provider, Monitor(), clock=lambda: 0.0, now=lambda: TS,
                  id_factory=lambda: drawn.append(1) or f"id{next(counter)}")
    return ex, provider, drawn, selects


CLASH_TEXT = re.escape(f"registry model {CASCADE_ID!r} has the id of a cascade of task 'check'")


@pytest.mark.parametrize("route, procedures", [("f/small", ()), (CASCADE_ID, ()), (PROC_ID, [POLL])])
def test_a_later_step_s_clashing_cascade_is_refused_before_any_id_select_call_or_record(route, procedures):
    ex, provider, drawn, selects = executor()
    d = decision((("extract", "f/small"), ("check", route)))
    with pytest.raises(ValueError, match=CLASH_TEXT):
        ex.call_workflow(d, MESSAGES, signals=FIRES, procedures=procedures)
    assert (provider.calls, ex.monitor.records, drawn, selects) == ([], [], [], [])


def test_a_first_step_s_clashing_cascade_is_refused_before_any_id():
    ex, provider, drawn, selects = executor(holder="extract")
    with pytest.raises(ValueError, match=re.escape(f"registry model {CASCADE_ID!r} has the id of a cascade "
                                                   "of task 'extract'")):
        ex.call_workflow(decision(), MESSAGES, signals=FIRES)
    assert (provider.calls, ex.monitor.records, drawn, selects) == ([], [], [], [])


@pytest.mark.parametrize("routes", [ROUTES, (("extract", "f/small"), ("check", CASCADE_ID))])
def test_with_signals_none_the_run_is_as_at_v1_734(routes):
    ex, provider, _, _ = executor()
    run = ex.call_workflow(decision(routes), MESSAGES)
    assert run.failed_step is None and run.routes == routes
    assert [model for model, _ in provider.calls] == [route for _, route in routes]
    if routes == ROUTES:  # the same run on a registry with no clashing model
        plain, plain_provider, _, _ = executor(clash=False)
        again = plain.call_workflow(decision(), MESSAGES)
        assert ex.monitor.records == plain.monitor.records and provider.calls == plain_provider.calls
        assert (run.routes, run.cost_usd, run.run_id) == (again.routes, again.cost_usd, again.run_id)
    else:  # the clashing id runs as the registry model it is: (500 * 1.0 + 50 * 1.0) / 1e6
        assert ex.monitor.records[-1]["model"] == CASCADE_ID and run.results[1].text == "M"
        assert "cascade" not in ex.monitor.records[-1]


@pytest.mark.parametrize("routes, kwargs, match", [
    # the procedures checks come first
    (None, {"signals": FIRES, "procedures": (POLL, POLL)}, "two procedures have the id"),
    (None, {"signals": 42}, "signals must be None or a mapping"),
    # and the route check after the clash
    ((("extract", "f/small"), ("check", "x/none")), {"signals": FIRES}, CLASH_TEXT),
    ((("extract", "x/none"), ("check", "f/small")), {"signals": FIRES}, CLASH_TEXT),
])
def test_the_clash_check_is_after_the_procedures_checks_and_before_the_route_check(routes, kwargs, match):
    ex, provider, drawn, selects = executor()
    with pytest.raises(ValueError, match=match):
        ex.call_workflow(decision(routes), MESSAGES, **kwargs)
    assert (provider.calls, ex.monitor.records, drawn, selects) == ([], [], [], [])


def test_design_and_changelog_state_v1_736():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    seven = design[design.index("## 7. "):design.index("## 8. ")]
    assert seven.count("\n- v1.736 a cascade whose `id` is a registry model, refused before any ID (row CHAIN2d, "
                       "review iter-602 should-fix 2, 7 v1.734): ") == 1
    assert "  - Tests (tests/test_call_workflow_clash.py): " in seven
    [checks] = [line for line in seven.splitlines() if line.startswith("  - Checks: v1.732's, in its order, with these")]
    assert checks.endswith("; from v1.736, with `signals` not None, a cascade of any step's task whose `id` is a "
                           "registry model is refused before any ID too, after the `procedures` checks (7 v1.736).")
    status = design.splitlines()[2]
    # from v1.737 (row CHAIN2b) the v1.736 clause comes second, after v1.737's, and v1.733's ends the line; from
    # v1.738 (row DOC57) third, and v1.734's ends it; from v1.739 (row CHAIN3a) fourth, and v1.735's ends it;
    # from v1.740 (row CHAIN3b) fifth, the last; from v1.741 (row CHAIN3c) it is in CHANGELOG.md alone, and
    # v1.737's ends the line
    assert "; v1.736, " not in status and "(row CHAIN2d)" not in status
    # until v1.750: v1.749 (row CHAIN6c) to v1.745; v1.750 (row DEMO1) to v1.746 until v1.751; from v1.751 (row DOC59a) v1.751 to v1.747; from v1.752 (row DOC59b) v1.752 to v1.748, from v1.753 (row DOC60) v1.753 to v1.749, from v1.754 (row DOC61) v1.754 to v1.750, from v1.755 (row CHAIN7) v1.755 to v1.751 and from v1.756 (row GATE2) v1.756 to v1.752
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.803", "v1.802", "v1.801", "v1.800", "v1.799"]
    # until v1.747: from v1.746 (row CHAIN4d) v1.741's clause had left the line, which v1.742's (row CHAIN5) ended
    assert status.endswith("(row BUDGET2c3c); earlier versions are in CHANGELOG.md)")  # v1.746's from v1.750 (row DEMO1), v1.747's from v1.751, v1.748's from v1.752 (row DOC59b), v1.749's from v1.753 (row DOC60), v1.750's from v1.754 (row DOC61), v1.751's from v1.755 (row CHAIN7), v1.752's from v1.756 (row GATE2), v1.753's from v1.757 (row DOC62), v1.754's from v1.758 (row DEMO2), v1.755's from v1.759 (row CHAIN8), v1.756's from v1.760 (row CHAIN9), v1.757's from v1.761 (row T64), v1.758's from v1.762 (row DEL3a), v1.759's from v1.763 (row DEL4), v1.760's from v1.764 (row T65), v1.761's from v1.765 (row BATCH1a), v1.762's from v1.766 (row DOC63), v1.763's from v1.767 (row BATCH1b), v1.764's from v1.768 (row BATCH1d), v1.765's from v1.769 (row BATCH1e), v1.766's from v1.770 (row BATCH1c), v1.767's from v1.771 (row BATCH1g)
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    [entry] = [line for line in changelog if line.startswith("- v1.736 ")]  # v1.737 (row CHAIN2b) follows it
    assert entry.startswith("- v1.736 (2026-11-29): spec, code and tests (7, row CHAIN2d). ")
    for text in [entry, status] + [x for x in seven.splitlines() if "v1.736" in x]:
        assert text.isascii() and len(text.encode("utf-8")) <= 6_000
        assert "\u2014" not in text and "\u2013" not in text
    assert len(entry.encode("utf-8")) <= 600
