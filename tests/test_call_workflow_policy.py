"""DESIGN 7 v1.742 (row CHAIN5): a workflow run under a tenant's rules.

At v1.741 `Router.select_workflow` screened each step route of a combination by `policy` and `exclude_models`
(4.8 v1.739), but `Executor.call_workflow` took neither, and a step whose route failed fell back along its
task's own ranked route from a `select` given neither (7 v1.735), so a step could fall back onto a route the
policy bars. From v1.742 `call_workflow` takes both, refuses a step route they bar before any ID, and passes
them to each step's pinned and fallback `select`, so the next allowed route takes a barred one's place.
Committed ahead of the code (v1.742 red commit): each test fails on v1.741 at its first changed assertion.
"""

import inspect
import itertools
import re
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetLedger, Completion, Executor, FakeProvider, Model,
                           Monitor, Policy, ProviderError, Registry, Router, Stats, Task, Workflow,
                           calibrate_from_results)

ROOT = Path(__file__).resolve().parents[1]
TS = "2026-11-30T00:00:00Z"
# in price order barred < next < pick; f/barred is served in "eu" alone and states no retention
MODELS = (Model("f/barred", "b", 0.1, 0.3, 100_000, regions=("eu",)),
          Model("f/next", "n", 0.2, 0.6, 100_000, regions=("us",), zero_data_retention=True),
          Model("f/pick", "p", 1.0, 3.0, 100_000, regions=("us",), zero_data_retention=True))
WF = Workflow("intake", ["extract", "check"], 0.5)
WORKFLOWS = {"intake": WF}
PICK = (("extract", "f/pick"), ("check", "f/pick"))     # 40 of 40 at 0.01 a run: the pick
LATER = (("extract", "f/next"), ("check", "f/barred"))  # 40 of 40 at 0.05 a run: picked only with f/pick out
MESSAGES = {"extract": [{"role": "user", "content": "pull the fields"}],
            "check": [{"role": "user", "content": "check the fields"}]}


def pick(messages):
    if messages[0]["content"] == "check the fields":
        raise ProviderError("f/pick cannot serve the check step")
    return Completion("P", 1000, 100)


SCRIPT = {"f/barred": lambda messages: Completion("B", 1000, 100),
          "f/next": lambda messages: Completion("N", 1000, 100), "f/pick": pick}
FAMILY = Policy(allowed_families=("n", "p"))   # f/barred: policy_excluded
REGION = Policy(region="us")                   # f/barred: region_unavailable
RETENTION = Policy(require_zdr=True)           # f/barred: zdr_required
NAMED = Policy(region="us", name="tenant-a")


def router():
    stats = Stats()
    stats.add_workflow_runs("intake", PICK, 40, 40, 0.4)
    stats.add_workflow_runs("intake", LATER, 40, 40, 2.0)
    for task, model in (("extract", "f/pick"), ("extract", "f/next"), ("check", "f/barred"),
                        ("check", "f/next"), ("check", "f/pick")):
        stats.add(task, model, 40, 40)  # a Wilson lower bound of about 0.912 at 0.95, over the 0.8 bar
    tasks = {"extract": Task("extract", bar=0.8, min_samples=30),
             "check": Task("check", bar=0.8, min_samples=30, max_fallbacks=1)}
    return Router(Registry(list(MODELS)), tasks, stats)


def executor(r, ledger=None):
    counter = itertools.count()
    drawn = []

    def ids():
        drawn.append(f"id{next(counter)}")
        return drawn[-1]

    monitor = Monitor()
    provider = FakeProvider(dict(SCRIPT))
    ex = Executor(r, provider, monitor, clock=lambda: 0.0, now=lambda: TS, id_factory=ids, ledger=ledger)
    return ex, provider, monitor, drawn


def rows(monitor):
    return [(r["task"], r["model"], r["attempt"], r["final"], r["outcome"])
            for r in monitor.records if "budget_event" not in r]


# ---- a step's fallback under the rules ---------------------------------------------------------------------

def test_without_rules_a_step_whose_route_errs_falls_back_onto_the_cheapest_ranked_route():
    r = router()
    ex, provider, monitor, _ = executor(r)
    decision = r.select_workflow(WF)
    assert decision.chosen.routes == PICK
    run = ex.call_workflow(decision, MESSAGES)
    assert [model for model, _ in provider.calls] == ["f/pick", "f/pick", "f/barred"]
    assert run.routes == (("extract", "f/pick"), ("check", "f/barred"))
    assert run.results[1].decision.fallbacks == ("f/barred",)


@pytest.mark.parametrize("policy, exclude", [(FAMILY, ()), (REGION, ()), (RETENTION, ()), (None, ("f/barred",))],
                         ids=["family", "region", "retention", "excluded"])
def test_a_step_falls_back_past_a_route_the_rules_bar_onto_the_next_allowed_one(policy, exclude):
    r = router()
    ex, provider, monitor, _ = executor(r)
    decision = r.select_workflow(WF, policy=policy, exclude_models=exclude)
    assert decision.chosen.routes == PICK
    run = ex.call_workflow(decision, MESSAGES, policy=policy, exclude_models=exclude)
    assert [model for model, _ in provider.calls] == ["f/pick", "f/pick", "f/next"]
    assert rows(monitor) == [("extract", "f/pick", 0, True, "ok"), ("check", "f/pick", 0, False, "error"),
                             ("check", "f/next", 1, True, "ok")]
    check = run.results[1]
    assert (check.model, check.text, check.decision.primary, check.decision.fallbacks) == (
        "f/next", "N", "f/pick", ("f/next",))
    assert run.failed_step is None and run.routes == (("extract", "f/pick"), ("check", "f/next"))
    line = run.run_line(True)
    assert line["routes"] == [{"step": "extract", "route": "f/pick"}, {"step": "check", "route": "f/next"}]
    counted = calibrate_from_results([line], workflows=WORKFLOWS).workflow_runs("intake")
    assert counted == {(("extract", "f/pick"), ("check", "f/next")): (1, 1, run.cost_usd)}
    # a policy with a rule and no name is labelled by a digest of its rules (8.1 v1.642); exclusions by none
    for record in monitor.records:
        assert record.get("policy") == (None if policy is None else policy.label)
        assert ("policy" in record) is (policy is not None)


def test_rules_that_bar_every_fallback_leave_the_step_none_and_the_run_fails_there():
    r = router()
    ex, provider, monitor, _ = executor(r)
    only = Policy(allowed_routes=("f/pick",))
    decision = r.select_workflow(WF, policy=only)
    run = ex.call_workflow(decision, MESSAGES, policy=only)
    assert [model for model, _ in provider.calls] == ["f/pick", "f/pick"]
    assert rows(monitor) == [("extract", "f/pick", 0, True, "ok"), ("check", "f/pick", 0, True, "error")]
    assert run.failed_step == "check" and isinstance(run.error, AllModelsFailed)
    assert run.error.decision.fallbacks == () and run.routes == PICK
    assert run.run_line(False)["routes"] == [{"step": "extract", "route": "f/pick"},
                                             {"step": "check", "route": "f/pick"}]


def test_a_one_shot_exclude_models_serves_every_step():
    r = router()
    ex, provider, _, _ = executor(r)
    run = ex.call_workflow(r.select_workflow(WF), MESSAGES, exclude_models=(m for m in ["f/barred"]))
    assert [model for model, _ in provider.calls] == ["f/pick", "f/pick", "f/next"]
    assert run.routes == (("extract", "f/pick"), ("check", "f/next"))


def test_under_a_labelled_policy_every_record_of_the_run_names_it_its_budget_records_included():
    r = router()
    ex, _, monitor, _ = executor(r, BudgetLedger([Budget("w", 0.0002, "warn")]))
    run = ex.call_workflow(r.select_workflow(WF, policy=NAMED), MESSAGES, policy=NAMED)
    budget = [record for record in monitor.records if "budget_event" in record]
    assert budget and len(budget) < len(monitor.records)
    assert all(record["policy"] == "tenant-a" for record in monitor.records)
    assert all(record["tags"] == {"workflow": "intake", "workflow_run": run.run_id} for record in monitor.records)
    assert sorted(run.run_line(True)) == ["correct", "cost_usd", "routes", "workflow"]


def test_with_neither_and_under_policy_of_no_rule_a_run_is_v1_736_s():
    r = router()
    plain, plain_provider, plain_monitor, _ = executor(r)
    base = plain.call_workflow(r.select_workflow(WF), MESSAGES)
    for kwargs in ({"policy": Policy()}, {"policy": None, "exclude_models": ()}, {"exclude_models": []}):
        ex, provider, monitor, _ = executor(r)
        run = ex.call_workflow(r.select_workflow(WF), MESSAGES, **kwargs)
        assert (run.routes, run.cost_usd, run.run_id) == (base.routes, base.cost_usd, base.run_id)
        assert provider.calls == plain_provider.calls and monitor.records == plain_monitor.records
        assert all("policy" not in record for record in monitor.records)


# ---- the checks, before any ID, select, provider call or record --------------------------------------------

def spied(r, monkeypatch):
    selects = []
    original = r.select

    def select(*args, **kwargs):
        selects.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(r, "select", select)
    return selects


@pytest.mark.parametrize("picked, policy, exclude, message", [
    ({}, Policy(allowed_families=("n",)), (), "step 'extract' route 'f/pick' is policy_excluded"),
    ({}, None, ("f/pick",), "step 'extract' route 'f/pick' is excluded_model"),
    ({}, Policy(region="eu"), (), "step 'extract' route 'f/pick' is region_unavailable"),
    ({"exclude_models": ("f/pick",)}, REGION, (), "step 'check' route 'f/barred' is region_unavailable"),
    ({"exclude_models": ("f/pick",)}, RETENTION, (), "step 'check' route 'f/barred' is zdr_required"),
], ids=["family", "excluded", "region", "later-region", "later-retention"])
def test_a_step_route_the_rules_bar_is_refused_before_any_id_select_provider_call_or_record(
        monkeypatch, picked, policy, exclude, message):
    r = router()
    decision = r.select_workflow(WF, **picked)
    ex, provider, monitor, drawn = executor(r)
    selects = spied(r, monkeypatch)
    with pytest.raises(ValueError, match="^" + re.escape(message + " under this run's policy or exclusions") + "$"):
        ex.call_workflow(decision, MESSAGES, policy=policy, exclude_models=exclude)
    assert (drawn, selects, provider.calls, monitor.records) == ([], [], [], [])


def test_a_bad_policy_is_refused_in_call_s_words_before_any_id(monkeypatch):
    r = router()
    decision = r.select_workflow(WF)
    ex, provider, monitor, drawn = executor(r)
    selects = spied(r, monkeypatch)
    with pytest.raises(ValueError, match=r"^policy must be None or a Policy, got str$"):
        ex.call_workflow(decision, MESSAGES, policy="eu")
    with pytest.raises(ValueError, match=r"^policy must be None or a Policy, got dict$"):
        ex.call_workflow(decision, MESSAGES, policy={"region": "us"})
    assert (drawn, selects, provider.calls, monitor.records) == ([], [], [], [])


def test_the_new_checks_come_after_the_procedures_checks_and_before_step_messages():
    r = router()
    decision = r.select_workflow(WF)
    ex, _, _, drawn = executor(r)
    with pytest.raises(ValueError, match=r"^procedures must be a list or tuple of Procedure"):
        ex.call_workflow(decision, MESSAGES, procedures=None, policy="eu")
    with pytest.raises(ValueError, match=r"^policy must be None or a Policy, got str$"):
        ex.call_workflow(decision, 42, policy="eu", exclude_models=("f/pick",))
    with pytest.raises(ValueError, match=r"^step 'extract' route 'f/pick' is excluded_model under "):
        ex.call_workflow(decision, 42, exclude_models=("f/pick",))
    with pytest.raises(ValueError, match=r"^step 'extract' route 'f/pick' is excluded_model under "):
        ex.call_workflow(decision, MESSAGES, tags={"workflow": "x"}, exclude_models=("f/pick",))
    with pytest.raises(ValueError, match=r"^step_messages must be a mapping"):
        ex.call_workflow(decision, 42, exclude_models=("f/barred",))  # a fallback barred: no refusal
    assert drawn == []


def test_policy_and_exclude_models_are_keywords_after_procedures_with_call_s_defaults():
    params = inspect.signature(Executor.call_workflow).parameters
    assert list(params) == ["self", "decision", "step_messages", "tags", "validate", "signals", "procedures",
                            "policy", "exclude_models", "workflow"]  # v1.748 (row CHAIN6b) adds workflow
    call = inspect.signature(Executor.call).parameters
    for name in ("policy", "exclude_models"):
        assert params[name].kind is inspect.Parameter.KEYWORD_ONLY
        assert params[name].default == call[name].default
    assert (params["policy"].default, params["exclude_models"].default) == (None, ())


# ---- the spec, changelog and note ----------------------------------------------------------------------------

def test_the_spec_changelog_and_note_state_v1_742():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    status = design.splitlines()[2]
    # from v1.743 (row CHAIN4a) second; from v1.747 (row CHAIN6a) it has left the line, so it is in CHANGELOG.md alone
    assert "; v1.742, " not in status and "(row CHAIN5)" not in status
    # until v1.750: v1.749 (row CHAIN6c) to v1.745; v1.750 (row DEMO1) to v1.746 until v1.751; from v1.751 (row DOC59a) v1.751 to v1.747; from v1.752 (row DOC59b) v1.752 to v1.748, from v1.753 (row DOC60) v1.753 to v1.749, from v1.754 (row DOC61) v1.754 to v1.750, from v1.755 (row CHAIN7) v1.755 to v1.751 and from v1.756 (row GATE2) v1.756 to v1.752
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.802", "v1.801", "v1.800", "v1.799", "v1.798"]
    # until v1.747: from v1.746 (row CHAIN4d) v1.741's clause had left the line, which v1.742's (row CHAIN5) ended
    assert status.endswith("(row BUDGET2c3b); earlier versions are in CHANGELOG.md)")  # v1.746's from v1.750 (row DEMO1), v1.747's from v1.751, v1.748's from v1.752 (row DOC59b), v1.749's from v1.753 (row DOC60), v1.750's from v1.754 (row DOC61), v1.751's from v1.755 (row CHAIN7), v1.752's from v1.756 (row GATE2), v1.753's from v1.757 (row DOC62), v1.754's from v1.758 (row DEMO2), v1.755's from v1.759 (row CHAIN8), v1.756's from v1.760 (row CHAIN9), v1.757's from v1.761 (row T64), v1.758's from v1.762 (row DEL3a), v1.759's from v1.763 (row DEL4), v1.760's from v1.764 (row T65), v1.761's from v1.765 (row BATCH1a), v1.762's from v1.766 (row DOC63), v1.763's from v1.767 (row BATCH1b), v1.764's from v1.768 (row BATCH1d), v1.765's from v1.769 (row BATCH1e), v1.766's from v1.770 (row BATCH1c), v1.767's from v1.771 (row BATCH1g)
    seven = design[design.index("\n## 7. "):design.index("\n## 8. ")]
    assert seven.count("\n- v1.742 a workflow run under a tenant's rules (row CHAIN5, 7 v1.734 and v1.735, 4.8 "
                       "v1.739): `.call_workflow(decision, step_messages, *, tags=None, validate=None, "
                       "signals=None, procedures=(), policy=None, exclude_models=())` ") == 1
    assert seven.index("\n- v1.736 ") < seven.index("\n- v1.742 ")
    assert seven.count("as the first (v1.734's limits; from v1.742 both take `exclude_models` and `policy`, "
                       "7 v1.742).\n") == 1
    assert seven.count("(row CHAIN3 screens a pick; review iter-599 nit 1; from v1.742 it gets `exclude_models` "
                       "and `policy`, 7 v1.742)") == 1
    mine = seven[seven.index("\n- v1.742 "):]
    for kept in ("`step '<step>' route '<route>' is <reason> under this run's policy or exclusions`",
                 "`exclude_models` is read once into a tuple", "  - Tests (tests/test_call_workflow_policy.py): ",
                 "(row CHAIN6, until v1.748 gives a checking step, given the `workflow`, ",
                 # from v1.753 (row DOC60) a paragraph of its own says it, so the limit points there
                 "(review iter-611 nit 2: the paragraph is 597 of its 600 bytes, 5.2 v1.724 and v1.738), "
                 "which from v1.753 a paragraph of its own after it says (row DOC60, 5.2 v1.753)",
                 "as `cascade_unknown_model` or `procedure_unknown_model` after the "
                 "run's ID, as at v1.734 (review iter-611 nit 1)"):  # review iter-611 nits 1 and 2
        assert mine.count(kept) == 1, kept
    for line in [status] + mine.splitlines():
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    # from v1.746 (row CHAIN4d) each line below is one further from the end; from v1.747 (row CHAIN6a), v1.748
    # (row CHAIN6b) and v1.749 (row CHAIN6c) one more each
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
    assert changelog[-61].startswith("- v1.742 (2026-11-30): spec, code and tests (7, row CHAIN5). "
                                    "`Executor.call_workflow` takes keyword-only `policy` and `exclude_models`")
    assert changelog[-61].isascii() and len(changelog[-61].encode("utf-8")) <= 600
    assert changelog[-62].startswith("- v1.741 (2026-11-30): ")
    note = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    assert note.count("so a pick obeys a tenant's rules as `select` does. From v1.742 `Executor.call_workflow` "
                      "takes them too, so a step whose route fails falls back only onto routes they allow. From "
                      "v1.743 `pair_workflow_outcomes` ") == 1  # v1.743 (row CHAIN4a) names the paired check next
    doc = inspect.getdoc(Executor.call_workflow)
    assert "From v1.742 ``policy`` and ``exclude_models``" in doc and "(DESIGN 7 v1.742)" in doc
