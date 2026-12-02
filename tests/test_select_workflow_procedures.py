"""DESIGN 4.8 v1.741 (row CHAIN3c): `Router.select_workflow` takes `procedures`.

Given a policy or exclusions, a step route that is the `id` of one of `procedures` is screened as
`select` screens a procedure: rule 1 and `allowed_routes` on its own ID, then its named model, if any,
as a route, a model the registry lacks by its ID alone, failing closed. Without `procedures` a
procedure route is screened by its ID alone, as at v1.739. Committed ahead of the code (v1.741 red
commit), so each API test fails on v1.740 with a TypeError, and the signature test on its assertion.
"""

import inspect
from pathlib import Path

import pytest

from model_routing import (Executor, FakeProvider, Model, NoModelClearsBar, Policy, Procedure,
                           ProcedureResult, Registry, Router, Stats, Task, Workflow)

ROOT = Path(__file__).resolve().parents[1]


def shape(value, call):
    return ProcedureResult("shaped")


MODELS = (Model("f/small", "small", 0.2, 0.6, 100_000, regions=("us",), zero_data_retention=True),
          Model("f/mid", "mid", 1.0, 3.0, 100_000, regions=("us", "eu"), zero_data_retention=True),
          Model("f/large", "large", 5.0, 15.0, 100_000, regions=("eu",)))  # retention not stated
RULES = Procedure("rules", "v1", shape, max_model_calls=1, max_tool_calls=0, model="f/small")
SHAPE = Procedure("shape", "v1", shape, max_model_calls=0, max_tool_calls=2)  # calls no model
GHOST = Procedure("ghost", "v1", shape, max_model_calls=1, max_tool_calls=0, model="x/ghost")  # not in the registry
HEAVY = Procedure("rules", "v2", shape, max_model_calls=1, max_tool_calls=0, model="f/large")
PROCS = (RULES, SHAPE, GHOST, HEAVY)
WF = Workflow("intake", ["extract", "draft"], 0.5)
# name: (routes, successes, trials, mean cost per run); in cost order R < S < G < H < A < C
COMBOS = {
    "R": ((("extract", RULES.id), ("draft", "f/mid")), 40, 40, 0.003),
    "S": ((("extract", SHAPE.id), ("draft", "f/mid")), 40, 40, 0.004),
    "G": ((("extract", GHOST.id), ("draft", "f/mid")), 40, 40, 0.005),
    "H": ((("extract", HEAVY.id), ("draft", "f/mid")), 40, 40, 0.006),
    "A": ((("extract", "f/small"), ("draft", "f/mid")), 36, 40, 0.01),
    "C": ((("extract", "f/mid"), ("draft", "f/large")), 39, 40, 0.05),
}


def router(models=MODELS):
    held = Stats()
    for routes, successes, trials, mean in COMBOS.values():
        held.add_workflow_runs("intake", routes, successes, trials, mean * trials)
    tasks = {"extract": Task("extract", bar=0.8, min_samples=30), "draft": Task("draft", bar=0.8, min_samples=30)}
    return Router(Registry(list(models)), tasks, held)


def reasons(candidates):
    names = {routes: name for name, (routes, *_rest) in COMBOS.items()}
    return {names[c.routes]: c.reason for c in candidates}


def weighed(pick, **kwargs):
    """The candidates of a decision, or of the NoModelClearsBar raised when none is admitted."""
    try:
        return pick.select_workflow(WF, **kwargs).candidates
    except NoModelClearsBar as caught:
        return caught.candidates


def name_of(candidate):
    return next(name for name, (routes, *_rest) in COMBOS.items() if routes == candidate.routes)


def test_select_workflow_takes_procedures_keyword_only_after_exclude_models():
    params = inspect.signature(Router.select_workflow).parameters
    assert list(params)[-3:] == ["policy", "exclude_models", "procedures"]
    assert params["procedures"].kind is inspect.Parameter.KEYWORD_ONLY and params["procedures"].default == ()


@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
def test_a_procedure_route_is_admitted_under_a_region_its_model_serves_and_refused_under_one_it_does_not(flavor):
    us = router().select_workflow(WF, flavor, policy=Policy(region="us"), procedures=PROCS)
    assert reasons(us.candidates) == {"R": None, "S": None, "G": "region_unavailable", "H": "region_unavailable",
                                      "A": None, "C": "region_unavailable"}
    assert name_of(us.chosen) == "R"  # cost_blind: R and S tie on their bound, and R costs less
    eu = router().select_workflow(WF, flavor, policy=Policy(region="eu"), procedures=PROCS)
    assert reasons(eu.candidates) == {"R": "region_unavailable", "S": None, "G": "region_unavailable", "H": None,
                                      "A": "region_unavailable", "C": None}
    assert name_of(eu.chosen) == "S"
    # v1.739: without procedures each procedure route is screened by its ID alone and refused
    plain = router().select_workflow(WF, flavor, policy=Policy(region="us"))
    assert reasons(plain.candidates) == {"R": "region_unavailable", "S": "region_unavailable",
                                         "G": "region_unavailable", "H": "region_unavailable", "A": None,
                                         "C": "region_unavailable"}
    assert name_of(plain.chosen) == "A"


def test_a_procedure_naming_no_model_is_admitted_under_a_family_rule():
    decision = router().select_workflow(WF, policy=Policy(allowed_families=("mid",)), procedures=PROCS)
    assert reasons(decision.candidates) == {"R": "policy_excluded", "S": None, "G": "policy_excluded",
                                            "H": "policy_excluded", "A": "policy_excluded", "C": "policy_excluded"}
    assert name_of(decision.chosen) == "S" and decision.chosen.admitted
    with pytest.raises(NoModelClearsBar) as caught:  # v1.739: every procedure route fails closed by its ID
        router().select_workflow(WF, policy=Policy(allowed_families=("mid",)))
    assert str(caught.value) == "no combination of workflow 'intake' is admitted (6 weighed: 6 policy_excluded)"  # 4.8 v1.759
    assert set(reasons(caught.value.candidates).values()) == {"policy_excluded"}


def test_a_retention_rule_reads_a_procedure_s_model():
    decision = router().select_workflow(WF, policy=Policy(require_zdr=True), procedures=PROCS)
    assert reasons(decision.candidates) == {"R": None, "S": None, "G": "zdr_required", "H": "zdr_required",
                                            "A": None, "C": "zdr_required"}
    assert name_of(decision.chosen) == "R"


def test_exclusions_read_a_procedure_s_own_id_and_its_model():
    pick = router()
    assert reasons(pick.select_workflow(WF, exclude_models=["f/small"], procedures=PROCS).candidates) == {
        "R": "excluded_model", "S": None, "G": None, "H": None, "A": "excluded_model", "C": None}
    # v1.739: by its ID alone, so excluding its model does not refuse it
    assert reasons(pick.select_workflow(WF, exclude_models=["f/small"]).candidates)["R"] is None
    for excluded, name in ((RULES.id, "R"), (SHAPE.id, "S"), ("x/ghost", "G"), (GHOST.id, "G"), ("f/large", "H")):
        got = reasons(pick.select_workflow(WF, exclude_models=[excluded], procedures=PROCS).candidates)
        assert got[name] == "excluded_model", excluded
        assert [n for n in "RSGH" if got[n] is not None] == [name], excluded


def test_allowed_routes_read_a_procedure_s_own_id_and_then_its_model():
    pick = router()
    got = reasons(pick.select_workflow(WF, policy=Policy(allowed_routes=(RULES.id, SHAPE.id, "f/mid")),
                                       procedures=PROCS).candidates)
    assert got == {"R": "policy_excluded", "S": None, "G": "policy_excluded", "H": "policy_excluded",
                   "A": "policy_excluded", "C": "policy_excluded"}  # R's model f/small is not allowed
    got = reasons(pick.select_workflow(WF, policy=Policy(allowed_routes=(RULES.id, "f/small", "f/mid")),
                                       procedures=PROCS).candidates)
    assert got == {"R": None, "S": "policy_excluded", "G": "policy_excluded", "H": "policy_excluded",
                   "A": None, "C": "policy_excluded"}
    # its model is allowed but not its own ID, so it is refused, as `select` refuses it
    got = reasons(pick.select_workflow(WF, policy=Policy(allowed_routes=("f/small", "f/mid")),
                                       procedures=PROCS).candidates)
    assert got["R"] == "policy_excluded"
    # a model the registry lacks: rule 1 and allowed_routes on its ID, and no other rule to fail closed on
    allowed = Policy(allowed_routes=(GHOST.id, "x/ghost", "f/mid"))
    assert reasons(pick.select_workflow(WF, policy=allowed, procedures=PROCS).candidates)["G"] is None
    allowed = Policy(allowed_routes=(GHOST.id, "f/mid"))
    assert reasons(weighed(pick, policy=allowed, procedures=PROCS))["G"] == "policy_excluded"


def test_within_a_procedure_step_its_own_id_comes_before_its_model_and_rule_1_before_the_policy():
    pick = router()
    got = reasons(pick.select_workflow(WF, policy=Policy(region="eu"), exclude_models=[RULES.id],
                                       procedures=PROCS).candidates)
    assert got["R"] == "excluded_model"  # its model f/small is region_unavailable under eu
    got = reasons(weighed(pick, policy=Policy(allowed_routes=("f/small", "f/mid"), region="eu"),
                          procedures=PROCS))
    assert got["R"] == "policy_excluded"  # its own ID first, not its model's region
    got = reasons(pick.select_workflow(WF, policy=Policy(region="us"), exclude_models=["f/large"],
                                       procedures=PROCS).candidates)
    assert got["H"] == "excluded_model"  # its model f/large is excluded and outside the region
    got = reasons(pick.select_workflow(WF, policy=Policy(region="us"), exclude_models=["x/ghost"],
                                       procedures=PROCS).candidates)
    assert got["G"] == "excluded_model"


@pytest.mark.parametrize("kwargs", [
    {"policy": Policy(region="us")}, {"policy": Policy(region="eu")}, {"policy": Policy(require_zdr=True)},
    {"policy": Policy(allowed_families=("mid",))}, {"policy": Policy(allowed_families=("small", "mid"))},
    {"policy": Policy(allowed_routes=(RULES.id, "f/small", "f/mid"))}, {"exclude_models": ["f/small"]},
    {"exclude_models": [HEAVY.id]}, {"policy": Policy(region="eu"), "exclude_models": ["f/large"]},
    {"policy": Policy(allowed_routes=(RULES.id, SHAPE.id, "f/mid"))},  # review iter-609 nit 3
])
def test_a_procedure_step_is_refused_for_the_reason_select_gives_it(kwargs):
    pick = router()
    got = reasons(pick.select_workflow(WF, procedures=PROCS, **kwargs).candidates)
    try:
        decision = pick.select("extract", procedures=list(PROCS), **kwargs)
        candidates = decision.candidates
    except NoModelClearsBar as caught:
        candidates = caught.candidates
    by_id = {c.model_id: c.reason for c in candidates}
    for name, proc in (("R", RULES), ("S", SHAPE), ("H", HEAVY)):  # GHOST: `select` gives procedure_unknown_model
        # the step's reason is `select`'s when the screen refuses it, else `select` refuses it only by its own
        # counts (rules 6 to 8: no trials on the step's task key), which the screen never reads
        if got[name] is None:
            assert by_id[proc.id] == "insufficient_samples", (name, kwargs)
        else:
            assert by_id[proc.id] == got[name], (name, kwargs)
    assert by_id[GHOST.id] == "procedure_unknown_model"


@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
def test_without_procedures_every_decision_is_v1_739s_and_without_a_rule_v1_711s(flavor):
    pick = router()
    unnamed = [Procedure("other", "v1", shape, max_model_calls=0, max_tool_calls=0)]  # no route names it
    for kwargs in ({"policy": Policy(region="us")}, {"policy": Policy(require_zdr=True)},
                   {"exclude_models": ["f/small"]}, {"policy": Policy(allowed_families=("small", "mid"))}):
        base = pick.select_workflow(WF, flavor, **kwargs)
        for procedures in ((), [], unnamed):
            assert pick.select_workflow(WF, flavor, procedures=procedures, **kwargs) == base
    # review iter-609 should-fix 2: v1.739's values, each procedure route screened by its ID alone
    us = pick.select_workflow(WF, flavor, policy=Policy(region="us"))
    assert reasons(us.candidates) == {"R": "region_unavailable", "S": "region_unavailable",
                                      "G": "region_unavailable", "H": "region_unavailable", "A": None,
                                      "C": "region_unavailable"} and name_of(us.chosen) == "A"
    small = pick.select_workflow(WF, flavor, exclude_models=["f/small"])
    assert reasons(small.candidates) == {"R": None, "S": None, "G": None, "H": None, "A": "excluded_model",
                                         "C": None} and name_of(small.chosen) == "R"
    plain = pick.select_workflow(WF, flavor)
    assert set(reasons(plain.candidates).values()) == {None} and name_of(plain.chosen) == "R"
    for kwargs in ({}, {"policy": None}, {"exclude_models": ()}, {"policy": Policy()}):
        assert pick.select_workflow(WF, flavor, procedures=PROCS, **kwargs) == plain


def bad_procedures():
    return [("x", "procedures must be a list or tuple of Procedure, got str"),
            ([RULES, "x"], "procedures must be a list or tuple of Procedure, got list"),
            (None, "procedures must be a list or tuple of Procedure, got NoneType"),
            ((RULES, RULES, SHAPE), "two procedures have the id 'proc:rules@v1+f/small'"),  # before SHAPE's clash
            ((SHAPE, RULES, RULES), "registry model 'proc:shape@v1' has the id of a procedure"),  # one pass
            ([SHAPE], "registry model 'proc:shape@v1' has the id of a procedure")]


@pytest.mark.parametrize("procedures, message", bad_procedures())
def test_the_procedures_checks_raise_in_call_workflow_s_words(procedures, message):
    clashing = MODELS + (Model(SHAPE.id, "x", 1.0, 1.0, 100_000),)
    pick = router(clashing)
    with pytest.raises(ValueError) as caught:
        pick.select_workflow(WF, procedures=procedures)  # with no policy or exclusions too
    assert str(caught.value) == message
    with pytest.raises(ValueError) as caught:
        pick.select_workflow(WF, policy=Policy(region="us"), procedures=procedures)
    assert str(caught.value) == message
    decision = pick.select_workflow(WF)
    executor = Executor(pick, FakeProvider({}), clock=lambda: 0.0, now=lambda: "2026-11-30T00:00:00Z",
                        id_factory=lambda: "id")
    with pytest.raises(ValueError) as called:
        executor.call_workflow(decision, {"extract": [], "draft": []}, procedures=procedures)
    assert str(called.value) == message


def test_the_procedures_checks_come_after_a_bad_policy_and_before_an_unknown_step():
    pick = router()
    with pytest.raises(ValueError, match=r"^policy must be None or a Policy, got str$"):
        pick.select_workflow(WF, policy="eu", procedures="x")
    with pytest.raises(ValueError, match=r"^max_combinations must be"):
        pick.select_workflow(WF, max_combinations=0, procedures="x")
    with pytest.raises(ValueError, match=r"^procedures must be a list or tuple of Procedure, got str$"):
        pick.select_workflow(Workflow("other", ["extract", "nope"], 0.5), procedures="x")
    with pytest.raises(ValueError, match=r"^procedures must be a list or tuple of Procedure, got str$"):
        pick.select_workflow(WF, max_combinations=1, procedures="x")  # before the count's check
    with pytest.raises(KeyError, match="nope"):
        pick.select_workflow(Workflow("other", ["extract", "nope"], 0.5), procedures=PROCS)


def test_the_spec_changelog_and_note_state_v1_741():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    status = design.splitlines()[2]
    # from v1.742 (row CHAIN5) its clause comes second, after v1.742's, and v1.738's ends the line
    # from v1.743 (row CHAIN4a) third; v1.744 (row CHAIN4c) fourth; v1.745 (row CHAIN4b) fifth, the last; from
    # v1.746 (row CHAIN4d) it is in CHANGELOG.md alone, and v1.742's (row CHAIN5) ends the line; from v1.747 (row
    # CHAIN6a) v1.743's ends it, from v1.748 (row CHAIN6b) v1.744's and from v1.749 (row CHAIN6c) v1.745's
    assert status.startswith("Status: v1.772, 2026-12-02 (v1.772, ")  # v1.768 (row BATCH1d) leads, v1.767 (row BATCH1b) and v1.766 (row DOC63) before it
    assert "; v1.741, " not in status and "(row CHAIN3c)" not in status
    assert status.endswith("(row BATCH1d); earlier versions are in CHANGELOG.md)")  # v1.746's from v1.750 (row DEMO1), v1.747's from v1.751, v1.748's from v1.752 (row DOC59b), v1.749's from v1.753 (row DOC60), v1.750's from v1.754 (row DOC61), v1.751's from v1.755 (row CHAIN7), v1.752's from v1.756 (row GATE2), v1.753's from v1.757 (row DOC62), v1.754's from v1.758 (row DEMO2), v1.755's from v1.759 (row CHAIN8), v1.756's from v1.760 (row CHAIN9), v1.757's from v1.761 (row T64), v1.758's from v1.762 (row DEL3a), v1.759's from v1.763 (row DEL4), v1.760's from v1.764 (row T65), v1.761's from v1.765 (row BATCH1a), v1.762's from v1.766 (row DOC63), v1.763's from v1.767 (row BATCH1b), v1.764's from v1.768 (row BATCH1d), v1.765's from v1.769 (row BATCH1e), v1.766's from v1.770 (row BATCH1c), v1.767's from v1.771 (row BATCH1g)
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. Routing")]
    assert four.count("\n- v1.741 a procedure step route screened by its named model (row CHAIN3c, the last part "
                      "of row CHAIN3): ") == 1
    assert four.index("\n- v1.739 a tenant's rules") < four.index("\n- v1.741 a procedure step route")
    assert four.count("so a policy with a family, region or retention rule refuses it (until v1.741, given "
                      "`procedures`).\n") == 1
    assert four.count("a `procedures` argument, so a procedure step route is screened by its named model "
                      "(row CHAIN3c, which v1.741 below ships).\n") == 1
    mine = four[four.index("\n- v1.741 "):]
    for kept in ("in `call_workflow`'s words (7 v1.734)", "These checks run whether or not a `policy` or exclusions "
                 "are given.", "a model the registry lacks by its ID alone, as v1.739 screens a cascade's "
                 "model the registry lacks: a family, region or retention rule refuses it, failing closed, while "
                 "exclusions that name neither ID, or `allowed_routes` that names both, admit it",
                 "`select-workflow` (10 v1.740) passes no `procedures`"):
        assert mine.count(kept) == 1, kept
    for line in mine.splitlines():
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    # from v1.742 (row CHAIN5) the one before the last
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
    assert changelog[-32].startswith("- v1.741 (2026-11-30): spec, code and tests (4.8, row CHAIN3c). "
                                    "`Router.select_workflow` takes keyword-only `procedures`")
    assert changelog[-32].isascii() and len(changelog[-32].encode("utf-8")) <= 600
    assert changelog[-33].startswith("- v1.740 (2026-11-30): ")
    note = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    assert note.count("and from v1.741, given `procedures`, a procedure step is screened by its named model, so a "
                      "pick obeys a tenant's rules as `select` does. From v1.742 `Executor.call_workflow` takes them "
                      "too, so a step whose route fails falls back only onto routes they allow. From v1.743 "
                      "`pair_workflow_outcomes` reads two combinations' outcomes on the items both ran, ") == 1
    assert "The change: a pick that obeys the policy and exclusions `select` obeys." not in note
