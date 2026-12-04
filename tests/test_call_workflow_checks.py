"""DESIGN 7 v1.748 and 5.2 v1.748 (row CHAIN6b, the run part of row CHAIN6): a checking step run off the
model that answered the step it checks.

From v1.747 a `Workflow` names, as `checks`, the earlier step each step checks, and `Router.select_workflow`
keeps a checking route off the checked route's model and family (4.8 v1.747), but `Executor.call_workflow`
gave no step's `select` a `generator_model`, so a checking step whose route failed could fall back onto the
model of the step it checks. From v1.748 `call_workflow(..., workflow=W)` refuses a chosen combination the
checks bar before any ID and gives each checking step's pinned and fallback `select` the model that answered
the checked step. Committed ahead of the code (v1.748 red commit): each test that passes `workflow` fails on
v1.747 with a `TypeError`.
"""

import dataclasses
import inspect
import itertools
from pathlib import Path

import pytest

from model_routing import (Cascade, Completion, Executor, FakeProvider, Model, Monitor, NoModelClearsBar, Procedure,
                           ProcedureResult, ProviderError, Registry, Router, Stats, Task, Workflow,
                           calibrate_from_results)
from test_readme_trim import (ADDED_V1_757, ADDED_V1_758, ADDED_V1_752, ADDED_V1_753, GROWN_V1_750, GROWN_V1_754, PAIRED_LEAD_V1_746, WORKFLOWS,
                              WORKFLOWS_CAP, size, without_v1_752, without_v1_754)

ROOT = Path(__file__).resolve().parents[1]
TS = "2026-11-30T00:00:00Z"
# in price order x < a < a-mini < d < c; f/a-mini shares f/a's family
MODELS = (Model("f/x", "x", 0.05, 0.15, 100_000),
          Model("f/a", "a", 0.1, 0.3, 100_000),
          Model("f/a-mini", "a", 0.2, 0.6, 100_000),
          Model("f/d", "d", 0.4, 1.2, 100_000),
          Model("f/c", "c", 1.0, 3.0, 100_000))
WF = Workflow("review", ["extract", "check"], 0.5, checks={"check": "extract"})
PLAIN = Workflow("review", ["extract", "check"], 0.5)
PICK = (("extract", "f/a"), ("check", "f/c"))  # families a and c: admitted under the checks
MESSAGES = {"extract": [{"role": "user", "content": "pull the fields"}],
            "check": [{"role": "user", "content": "check the fields"}]}
TWIN = Cascade("f/x", "f/a", "unsure")         # cheap f/x, strong f/a
FIRES = {"unsure": lambda text: True}           # hands the step up to f/a
QUIET = {"unsure": lambda text: False}          # f/x answers


def pull(value, call):
    return ProcedureResult("pulled " + call([{"role": "user", "content": "pull: " + value[-1]["content"]}]))


def tool(value, call):
    return ProcedureResult("tooled")


NAMED = Procedure("pull", "v1", pull, max_model_calls=1, max_tool_calls=0, model="f/a")
NONE = Procedure("tool", "v1", tool, max_model_calls=0, max_tool_calls=1)  # names no model


def fc(messages):
    if messages[0]["content"] == "check the fields":
        raise ProviderError("f/c cannot serve the check step")
    return Completion("C", 1000, 100)


SCRIPT = {"f/x": lambda messages: Completion("X", 1000, 100), "f/a": lambda messages: Completion("A", 1000, 100),
          "f/a-mini": lambda messages: Completion("M", 1000, 100),
          "f/d": lambda messages: Completion("D", 1000, 100), "f/c": fc}


def router(independent=True):
    stats = Stats()
    stats.add_workflow_runs("review", PICK, 40, 40, 0.4)
    for task, model in (("extract", "f/a"), ("extract", "f/c"), ("check", "f/a"), ("check", "f/a-mini"),
                        ("check", "f/d"), ("check", "f/c")):
        stats.add(task, model, 40, 40)  # a Wilson lower bound of about 0.912 at 0.95, over the 0.8 bar
    tasks = {"extract": Task("extract", bar=0.8, min_samples=30, max_fallbacks=1, cascades=(TWIN,)),
             "check": Task("check", bar=0.8, min_samples=30, max_fallbacks=2,
                           independent_of_generator=independent)}
    return Router(Registry(list(MODELS)), tasks, stats)


def executor(r, script=None):
    counter = itertools.count()
    drawn = []

    def ids():
        drawn.append(f"id{next(counter)}")
        return drawn[-1]

    monitor = Monitor()
    provider = FakeProvider(dict(SCRIPT if script is None else script))
    ex = Executor(r, provider, monitor, clock=lambda: 0.0, now=lambda: TS, id_factory=ids)
    return ex, provider, monitor, drawn


def decision(r, routes=None):
    d = r.select_workflow(WF)
    assert d.chosen.routes == PICK and d.chosen.admitted is True
    if routes is None:
        return d
    return dataclasses.replace(d, chosen=dataclasses.replace(d.chosen, routes=routes))


def rows(monitor):
    return [(r["task"], r["model"], r["attempt"], r["final"], r["outcome"]) for r in monitor.records]


# ---- the done-criteria tests -------------------------------------------------------------------------------

def test_a_checking_step_falls_back_past_the_checked_steps_model_and_family_onto_the_next_allowed_one():
    r = router()
    ex, provider, monitor, _ = executor(r)
    run = ex.call_workflow(decision(r), MESSAGES, workflow=WF)
    assert [model for model, _ in provider.calls] == ["f/a", "f/c", "f/d"]
    assert rows(monitor) == [("extract", "f/a", 0, True, "ok"), ("check", "f/c", 0, False, "error"),
                             ("check", "f/d", 1, True, "ok")]
    check = run.results[1]
    assert (check.model, check.text, check.decision.primary, check.decision.fallbacks) == ("f/d", "D", "f/c", ("f/d",))
    assert run.failed_step is None and run.routes == (("extract", "f/a"), ("check", "f/d"))
    line = run.run_line(True)
    assert line["routes"] == [{"step": "extract", "route": "f/a"}, {"step": "check", "route": "f/d"}]
    counted = calibrate_from_results([line], workflows={"review": WF}).workflow_runs("review")
    assert counted == {(("extract", "f/a"), ("check", "f/d")): (1, 1, run.cost_usd)}


@pytest.mark.parametrize("given", [{}, {"workflow": None}, {"workflow": PLAIN}], ids=["absent", "none", "no-checks"])
def test_without_checks_the_checking_step_falls_back_onto_the_checked_steps_model_as_at_v1_742(given):
    r = router()
    ex, provider, monitor, _ = executor(r)
    run = ex.call_workflow(decision(r), MESSAGES, **given)
    assert [model for model, _ in provider.calls] == ["f/a", "f/c", "f/a"]
    assert run.results[1].decision.fallbacks == ("f/a", "f/a-mini")
    assert run.routes == (("extract", "f/a"), ("check", "f/a"))
    plain_ex, _, plain_monitor, _ = executor(router())
    plain = plain_ex.call_workflow(decision(router()), MESSAGES)
    assert monitor.records == plain_monitor.records and run.routes == plain.routes


def test_a_checking_task_with_independent_of_generator_false_is_unaffected():
    r = router(independent=False)
    ex, provider, monitor, _ = executor(r)
    run = ex.call_workflow(decision(r), MESSAGES, workflow=WF)
    assert [model for model, _ in provider.calls] == ["f/a", "f/c", "f/a"]
    assert run.results[1].decision.fallbacks == ("f/a", "f/a-mini")
    # and the check before any ID skips its pair: a chosen check on the checked step's own model runs
    ex2, provider2, _, _ = executor(r)
    same = ex2.call_workflow(decision(router(), (("extract", "f/a"), ("check", "f/a"))), MESSAGES, workflow=WF)
    assert [model for model, _ in provider2.calls] == ["f/a", "f/a"] and same.failed_step is None


@pytest.mark.parametrize("signals, calls, fallbacks, answered", [
    (FIRES, ["f/x", "f/a", "f/c", "f/d"], ("f/d",), "f/d"),             # f/a, the strong leg, answered
    (QUIET, ["f/x", "f/c", "f/a"], ("f/a", "f/a-mini"), "f/a"),          # f/x, the cheap leg, answered
], ids=["handed-up", "cheap-answered"])
def test_a_cascade_as_the_checked_step_gives_the_leg_that_answered(signals, calls, fallbacks, answered):
    r = router()
    ex, provider, _, _ = executor(r)
    run = ex.call_workflow(decision(r, (("extract", TWIN.id), ("check", "f/c"))), MESSAGES, signals=signals,
                           workflow=WF)
    assert [model for model, _ in provider.calls] == calls
    assert run.results[1].decision.fallbacks == fallbacks and run.routes[1] == ("check", answered)


@pytest.mark.parametrize("proc, calls, fallbacks", [
    (NAMED, ["f/a", "f/c", "f/d"], ("f/d",)),           # its named model, f/a
    (NONE, ["f/c", "f/a"], ("f/a", "f/a-mini")),        # names none, so no generator
], ids=["named", "none"])
def test_a_procedure_as_the_checked_step_gives_its_named_model_or_none(proc, calls, fallbacks):
    r = router()
    ex, provider, _, _ = executor(r)
    run = ex.call_workflow(decision(r, (("extract", proc.id), ("check", "f/c"))), MESSAGES, procedures=[proc],
                           workflow=WF)
    assert [model for model, _ in provider.calls] == calls
    assert run.results[1].decision.fallbacks == fallbacks


def test_a_pin_the_checked_steps_fallback_bars_raises_after_the_earlier_steps_records():
    def fa(messages):
        if messages[0]["content"] == "pull the fields":
            raise ProviderError("f/a cannot serve the extract step")
        return Completion("A", 1000, 100)

    r = router()
    ex, provider, monitor, _ = executor(r, dict(SCRIPT, **{"f/a": fa}))
    with pytest.raises(NoModelClearsBar, match="pinned route 'f/c' is generator for task 'check'"):
        ex.call_workflow(decision(r), MESSAGES, workflow=WF)
    assert [model for model, _ in provider.calls] == ["f/a", "f/c"]  # extract fell back onto f/c
    assert rows(monitor) == [("extract", "f/a", 0, False, "error"), ("extract", "f/c", 1, True, "ok")]


@pytest.mark.parametrize("routes, reason", [
    ((("extract", "f/a"), ("check", "f/a")), "generator"),
    ((("extract", "f/a"), ("check", "f/a-mini")), "generator_family"),
    ((("extract", "f/a"), ("check", Cascade("f/c", "f/ghost", "unsure").id)), "generator_unknown"),
], ids=["model", "family", "unknown"])
def test_a_chosen_pair_the_checks_bar_is_refused_before_any_id(routes, reason):
    r = router()
    if reason == "generator_unknown":  # a cascade of the check task naming a model the registry lacks
        ghost = Cascade("f/c", "f/ghost", "unsure")
        r.tasks["check"] = dataclasses.replace(r.tasks["check"], cascades=(ghost,))
    ex, provider, monitor, drawn = executor(r)
    with pytest.raises(ValueError) as info:
        ex.call_workflow(decision(router(), routes), MESSAGES, signals=QUIET, workflow=WF)
    assert str(info.value) == (f"step 'check' route '{routes[1][1]}' is {reason} for step 'extract' route 'f/a' "
                               f"under the workflow's checks")
    assert drawn == [] and provider.calls == [] and monitor.records == []


@pytest.mark.parametrize("workflow, message", [
    ("review", "workflow must be None or a Workflow, got str"),
    (Workflow("other", ["extract", "check"], 0.5), "workflow 'other' is not the decision's workflow 'review'"),
    (Workflow("review", ["check", "extract"], 0.5),
     "workflow 'review' has the steps ['check', 'extract'], not the decision's ['extract', 'check']"),
], ids=["type", "id", "steps"])
def test_a_bad_workflow_is_refused_before_any_id(workflow, message):
    r = router()
    ex, provider, monitor, drawn = executor(r)
    with pytest.raises(ValueError) as info:
        ex.call_workflow(decision(r), MESSAGES, workflow=workflow)
    assert str(info.value) == message
    assert drawn == [] and provider.calls == [] and monitor.records == []


# ---- three steps: the third checks the first, the second checks none (review iter-618 should-fix 1) ---------

WF3 = Workflow("triple", ["extract", "summarize", "check"], 0.5, checks={"check": "extract"})
MESSAGES3 = dict(MESSAGES, summarize=[{"role": "user", "content": "sum the fields"}])


def router3():
    r = router()
    r.stats.add_workflow_runs("triple", (("extract", "f/a"), ("summarize", "f/d"), ("check", "f/c")), 40, 40, 0.4)
    for model in ("f/a", "f/d", "f/c"):
        r.stats.add("summarize", model, 40, 40)
    r.tasks["summarize"] = Task("summarize", bar=0.8, min_samples=30, max_fallbacks=1)
    return r


def decision3(r, routes):
    d = r.select_workflow(WF3)
    return dataclasses.replace(d, chosen=dataclasses.replace(d.chosen, routes=routes))


def test_in_three_steps_the_checking_step_gets_the_checked_steps_answer_not_the_one_before_it():
    r = router3()
    ex, provider, _, _ = executor(r)
    run = ex.call_workflow(decision3(r, (("extract", "f/a"), ("summarize", "f/d"), ("check", "f/c"))), MESSAGES3,
                           workflow=WF3)
    # the generator is extract's f/a, so f/a and f/a-mini are left out; summarize's f/d would leave f/d out instead
    assert [model for model, _ in provider.calls] == ["f/a", "f/d", "f/c", "f/d"]
    assert run.results[2].decision.fallbacks == ("f/d",) and run.routes[2] == ("check", "f/d")


def test_in_three_steps_a_step_that_checks_none_gets_no_generator():
    def fc_both(messages):
        raise ProviderError("f/c cannot serve this step")

    r = router3()
    ex, provider, _, _ = executor(r, dict(SCRIPT, **{"f/c": fc_both}))
    run = ex.call_workflow(decision3(r, (("extract", "f/a"), ("summarize", "f/c"), ("check", "f/c"))), MESSAGES3,
                           workflow=WF3)
    # summarize checks none, so its fallback is its cheapest ranked route, f/a, the model extract answered on
    assert run.results[1].decision.fallbacks == ("f/a",) and run.routes[1] == ("summarize", "f/a")
    assert [model for model, _ in provider.calls] == ["f/a", "f/c", "f/a", "f/c", "f/d"]
    assert run.results[2].decision.fallbacks == ("f/d",) and run.failed_step is None


def test_the_four_checks_run_in_their_order_and_the_pair_after_the_policy_screen():
    r = router()
    ex, provider, monitor, drawn = executor(r)
    shared = decision(router(), (("extract", "f/a"), ("check", "f/a")))   # the pair refuses it with generator
    with pytest.raises(ValueError, match="under this run's policy or exclusions"):  # review iter-618 nit 3
        ex.call_workflow(shared, MESSAGES, exclude_models=["f/a"], workflow=WF)
    with pytest.raises(ValueError, match="is not the decision's workflow"):   # the id before the steps
        ex.call_workflow(shared, MESSAGES, workflow=Workflow("other", ["check", "extract"], 0.5))
    with pytest.raises(ValueError, match="has the steps"):                    # the steps before the pair
        ex.call_workflow(shared, MESSAGES,
                         workflow=Workflow("review", ["extract", "check", "x"], 0.5, checks={"check": "extract"}))
    with pytest.raises(ValueError, match="is generator for step 'extract'"):
        ex.call_workflow(shared, MESSAGES, workflow=WF)
    assert drawn == [] and provider.calls == [] and monitor.records == []


def test_the_workflow_checks_come_after_v1_742s_and_before_the_step_messages_check():
    r = router()
    ex, *_ = executor(r)
    with pytest.raises(ValueError, match="under this run's policy or exclusions"):
        ex.call_workflow(decision(r), MESSAGES, exclude_models=["f/c"], workflow="review")
    with pytest.raises(ValueError, match="workflow must be None or a Workflow"):
        ex.call_workflow(decision(r), {"extract": []}, workflow="review")


def test_the_signature_gains_keyword_only_workflow_last():
    params = inspect.signature(Executor.call_workflow).parameters
    assert list(params)[-3:] == ["policy", "exclude_models", "workflow"]
    assert params["workflow"].kind is inspect.Parameter.KEYWORD_ONLY and params["workflow"].default is None


# ---- the spec, CHANGELOG line, README paragraph and note ----------------------------------------------------

# review iter-618 should-fix 2: it names both refusals, the chosen combination's before any call and a pin's after
PARAGRAPH = ("A workflows file may name, as `checks`, the earlier step each step checks. Unless the checking task sets "
             "`independent_of_generator` false, `select-workflow` then refuses a combination whose two routes share a "
             "model or family, and `Executor.call_workflow(decision, step_messages, workflow=W)` refuses such a "
             "chosen combination before any call, then a checking route on the model that answered the checked step "
             "or its family, and its fallbacks skip them (`DESIGN.md` 4.8 and 7).")


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def test_readme_ends_its_workflow_section_with_the_paragraph_on_checks():
    text = read("README.md")
    # v1.754 (row DOC61): the paragraph grows in place, so it is read as v1.753 left it (without_v1_754)
    assert len(PARAGRAPH.encode("utf-8")) == 476 and without_v1_754(text).count(PARAGRAPH) == 1 and text.count(PARAGRAPH) == 0
    # v1.752 (row DOC59b): a sentence and its transcript follow it and end the section, so it is the last of the rest
    v1_751 = without_v1_752(text)
    section = v1_751[v1_751.index("\n" + WORKFLOWS + "\n"):]
    section = section[:section.index("\n## ", 1)]
    paragraphs = [p for p in section.strip("\n").split("\n\n")]
    assert paragraphs[-1] == PARAGRAPH and paragraphs[-2].startswith(PAIRED_LEAD_V1_746)
    # v1.750 (row DEMO1): the moved sentence and select-workflow transcript grow by GROWN_V1_750 (tests/test_demo_workflow.py)
    # v1.752 (row DOC59b): the sentence and transcript after it add ADDED_V1_752 under the cap 5.2 v1.752 raises
    # v1.753 (row DOC60): the paragraph after them adds ADDED_V1_753 (tests/test_call_workflow_rules_docs.py)
    # v1.754 (row DOC61): v1.748's paragraph on `checks` grows in place by GROWN_V1_754 (tests/test_promote_workflow_checks_docs.py)
    assert size(text, WORKFLOWS) - GROWN_V1_750 - ADDED_V1_752 - ADDED_V1_753 - GROWN_V1_754 - ADDED_V1_757 - ADDED_V1_758 == 4_319 + 476 + 2 == 4_797 and size(text, WORKFLOWS) <= WORKFLOWS_CAP == 9_000
    assert "\u2014" not in PARAGRAPH and "\u2013" not in PARAGRAPH and PARAGRAPH.isascii()
    # each claim on the library: the field, the flag's default, the keyword and the reasons
    assert [f.name for f in dataclasses.fields(Workflow)][-1] == "checks"
    assert Task("t", bar=0.5).independent_of_generator is True
    assert "workflow" in inspect.signature(Executor.call_workflow).parameters


def test_design_changelog_and_note_state_v1_748():
    design = read("DESIGN.md")
    status = design.splitlines()[2]
    # until v1.749 it led; from v1.749 (row CHAIN6c) it comes second and v1.745's ends the line; from v1.750 (row
    # DEMO1) third, and v1.746's ends the line
    # from v1.753 (row DOC60) its clause has left the line, so it is in CHANGELOG.md alone and v1.749's ends it,
    # and from v1.754 (row DOC61) v1.750's
    assert "; v1.748, spec, code, docs and tests: `Executor.call_workflow` " not in status
    assert status.endswith("(row BUDGET2c2b); earlier versions are in CHANGELOG.md)") and "; v1.744, " not in status  # v1.751's from v1.755 (row CHAIN7), v1.752's from v1.756 (row GATE2), v1.753's from v1.757 (row DOC62), v1.754's from v1.758 (row DEMO2), v1.755's from v1.759 (row CHAIN8), v1.756's from v1.760 (row CHAIN9), v1.757's from v1.761 (row T64), v1.758's from v1.762 (row DEL3a), v1.759's from v1.763 (row DEL4), v1.760's from v1.764 (row T65), v1.761's from v1.765 (row BATCH1a), v1.762's from v1.766 (row DOC63), v1.763's from v1.767 (row BATCH1b), v1.764's from v1.768 (row BATCH1d), v1.765's from v1.769 (row BATCH1e), v1.766's from v1.770 (row BATCH1c), v1.767's from v1.771 (row BATCH1g)
    assert status.isascii() and len(status.encode("utf-8")) <= 6_000
    seven = design[design.index("\n## 7. "):design.index("\n## 8. ")]
    mine = seven[seven.index("\n- v1.748 "):]
    for kept in ("`workflow must be None or a Workflow, got <type>`",
                 "`workflow '<id>' is not the decision's workflow '<workflow>'`",
                 "`workflow '<id>' has the steps [...], not the decision's [...]`",
                 "`step '<checking>' route '<route>' is <reason> for step '<checked>' route '<route>' under the "
                 "workflow's checks`", "or none when it names none", "`NoModelClearsBar` naming `generator` or "
                 "`generator_family`", "  - Tests (tests/test_call_workflow_checks.py): "):
        assert mine.count(kept) == 1, kept
    assert seven.count("(row CHAIN6, until v1.748 gives a checking step, given the `workflow`, the model that "
                       "answered the step it checks, 7 v1.748);") == 1
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. Routing")]
    assert four.count("README's sentence on `checks` (row CHAIN6b). From v1.748 both are in (7 v1.748 and 5.2 "
                      "v1.748).") == 1
    five = design[design.index("\n### 5.2 "):design.index("\n### 5.3 ")]
    assert five.count("\n- v1.748 README checks (row CHAIN6b, ") == 1
    assert five.count("The paragraph is 476 bytes, so with its blank line the section is 4,797 bytes, 203 under its "
                      "5,000-byte cap") == 1
    for line in (status, mine, five[five.index("\n- v1.748 "):]):
        assert "\u2014" not in line and "\u2013" not in line
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    # from v1.749 (row CHAIN6c) each line below is one further from the end
    # from v1.750 (row DEMO1) each changelog line below is one further from the end
    # from v1.751 (row DOC59a) each changelog line below is one further from the end
    # from v1.755 (row CHAIN7) each changelog line below is one further from the end
    # from v1.756 (row GATE2) each changelog line below is one further from the end
    # from v1.757 (row DOC62) each changelog line below is one further from the end
    # from v1.758 (row DEMO2) each changelog line below is one further from the end
    # from v1.759 (row CHAIN8) each changelog line below is one further from the end
    # from v1.760 (row CHAIN9) each changelog line below is one further from the end
    # from v1.761 (row T64) each changelog line below is one further from the end
    # from v1.762 (row DEL3a) each changelog line below is one further from the end
    # from v1.763 (row DEL4) each changelog line below is one further from the end
    # from v1.764 (row T65) each changelog line below is one further from the end
    # from v1.765 (row BATCH1a) each changelog line below is one further from the end
    # from v1.766 (row DOC63) each changelog line below is one further from the end
    # from v1.767 (row BATCH1b) each changelog line below is one further from the end
    # from v1.768 (row BATCH1d) each changelog line below is one further from the end
    # from v1.769 (row BATCH1e) each changelog line below is one further from the end
    # from v1.770 (row BATCH1c) each changelog line below is one further from the end
    # from v1.771 (row BATCH1g) each changelog line below is one further from the end
    assert changelog[-52].startswith("- v1.748 (2026-11-30): spec, code, docs and tests (5.2, 7, row CHAIN6b). ")
    assert changelog[-52].isascii() and len(changelog[-52].encode("utf-8")) <= 600
    assert changelog[-53].startswith("- v1.747 (2026-11-30): ")
    note = read("research/production-lessons.md")
    assert note.count("and from v1.745 `model-routing promote --workflow` runs that check from the command line. "
                      "From v1.747 a workflow names the earlier step each step checks, and `Router.select_workflow` "
                      "refuses a combination whose checking route shares a model or family with the checked route, "
                      "and from v1.748 `Executor.call_workflow`, given the workflow, keeps a checking step's fallbacks "
                      "off the model that answered the step it checks and its family.\n") == 1
    assert "The change: a step that checks an earlier step kept off that step's model." not in note
