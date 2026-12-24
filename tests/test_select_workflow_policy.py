"""DESIGN 4.8 v1.739 (row CHAIN3a): `Router.select_workflow` takes `policy` and `exclude_models`.

A combination with a step route a tenant's policy or the caller's exclusions bar is weighed but not
admitted, its reason after `steps_changed` and before `insufficient_samples` and `below_bar`, so the
next admitted combination is picked. A registry model is screened by rules 1 and 5b to 5d, a cascade
of its step's task as `select` screens one, and any other route by its ID, the policy failing closed
on what the registry does not state. Without them every decision is v1.711's. Committed ahead of the
code (v1.739 red commit), so each API test fails on v1.738 with a TypeError.
"""

import dataclasses
import inspect
from pathlib import Path

import pytest

from model_routing import (Cascade, Model, NoModelClearsBar, Policy, Registry, Router, Stats, Task,
                           Variant, Workflow)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"

MODELS = (Model("f/small", "small", 0.2, 0.6, 100_000, regions=("us",), zero_data_retention=True),
          Model("f/mid", "mid", 1.0, 3.0, 100_000, regions=("us", "eu"), zero_data_retention=True),
          Model("f/large", "large", 5.0, 15.0, 100_000, regions=("eu",)))  # retention not stated
CASCADE = Cascade("f/small", "f/large", "low-conf")
RULES = "local/rules"  # a procedure's ID: no registry model and no cascade of its step's task
WF = Workflow("intake", ["extract", "draft"], 0.5)
# name: (routes, successes, trials, mean cost per run); in cost order E < A < D < B < C
COMBOS = {
    "E": ((("extract", RULES), ("draft", "f/mid")), 40, 40, 0.004),
    "A": ((("extract", "f/small"), ("draft", "f/mid")), 36, 40, 0.01),
    "D": ((("extract", "f/small"), ("draft", CASCADE.id)), 37, 40, 0.02),
    "B": ((("extract", "f/small"), ("draft", "f/large")), 38, 40, 0.03),
    "C": ((("extract", "f/mid"), ("draft", "f/large")), 39, 40, 0.05),
}
MORE = {  # one each of v1.710's reasons
    "F": ((("extract", "f/large"), ("draft", "f/large")), 9, 10, 0.06),    # insufficient_samples
    "G": ((("extract", "f/large"), ("draft", "f/mid")), 10, 40, 0.02),     # below_bar
    "H": ((("extract", "f/large"), ("review", "f/large")), 40, 40, 0.01),  # steps_changed
}


def tasks(*cascades):
    return {"extract": Task("extract", bar=0.8, min_samples=30),
            "draft": Task("draft", bar=0.8, min_samples=30, cascades=(CASCADE,) + cascades)}


def stats(combos):
    held = Stats()
    for routes, successes, trials, mean in combos.values():
        held.add_workflow_runs("intake", routes, successes, trials, mean * trials)
    return held


def router(combos=COMBOS, models=MODELS, task_map=None):
    return Router(Registry(list(models)), task_map or tasks(), stats(combos))


def reasons(candidates, combos=COMBOS):
    names = {routes: name for name, (routes, *_rest) in combos.items()}
    return {names[c.routes]: c.reason for c in candidates}


def name_of(candidate, combos=COMBOS):
    return next(name for name, (routes, *_rest) in combos.items() if routes == candidate.routes)


def test_select_workflow_takes_policy_and_exclude_models_keyword_only():
    params = inspect.signature(Router.select_workflow).parameters
    assert list(params)[-3:-1] == ["policy", "exclude_models"]  # from v1.741 (row CHAIN3c) `procedures` follows
    assert params["policy"].kind is inspect.Parameter.KEYWORD_ONLY and params["policy"].default is None
    assert params["exclude_models"].kind is inspect.Parameter.KEYWORD_ONLY
    assert params["exclude_models"].default == ()


@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
def test_without_a_policy_or_exclusions_every_decision_is_v1_711s(flavor):
    base = router().select_workflow(WF, flavor)
    assert name_of(base.chosen) == ("E" if flavor == "cost_effective" else "E")
    assert set(reasons(base.candidates).values()) == {None}
    for kwargs in ({"policy": None}, {"exclude_models": ()}, {"exclude_models": []},
                   {"policy": Policy()}, {"policy": Policy(), "exclude_models": ()}):
        assert router().select_workflow(WF, flavor, **kwargs) == base
    # with neither, no route is read against the registry: an empty one gives the same decision
    empty = Router(Registry([]), tasks(), stats(COMBOS))
    assert empty.select_workflow(WF, flavor, policy=None, exclude_models=()) == base


def test_an_excluded_model_refuses_each_combination_whose_step_runs_it_and_the_next_is_picked():
    for excluded in (["f/mid"], ("f/mid",), iter(["f/mid"]), {"f/mid"}):
        decision = router().select_workflow(WF, exclude_models=excluded)
        assert reasons(decision.candidates) == {"E": "excluded_model", "A": "excluded_model", "D": None,
                                                "B": None, "C": "excluded_model"}
        assert name_of(decision.chosen) == "D" and decision.chosen.admitted
        assert [c.admitted for c in decision.candidates] == [c.reason is None for c in decision.candidates]


def test_a_family_rule_refuses_a_step_model_and_a_route_the_registry_lacks_fails_closed():
    decision = router().select_workflow(WF, policy=Policy(allowed_families=("small", "large")))
    assert reasons(decision.candidates) == {"E": "policy_excluded", "A": "policy_excluded", "D": None,
                                            "B": None, "C": "policy_excluded"}
    assert name_of(decision.chosen) == "D"


@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
def test_a_region_rule_reads_each_step_model_and_a_cascade_s_two_models(flavor):
    decision = router().select_workflow(WF, flavor, policy=Policy(region="eu"))
    assert reasons(decision.candidates) == {"E": "region_unavailable", "A": "region_unavailable",
                                            "D": "region_unavailable", "B": "region_unavailable", "C": None}
    assert name_of(decision.chosen) == "C"


def test_a_retention_rule_refuses_a_model_that_states_none_and_a_cascade_s_strong_model():
    decision = router().select_workflow(WF, policy=Policy(require_zdr=True))
    assert reasons(decision.candidates) == {"E": "zdr_required", "A": None, "D": "zdr_required",
                                            "B": "zdr_required", "C": "zdr_required"}
    assert name_of(decision.chosen) == "A"


def test_allowed_routes_read_a_route_s_id_and_a_cascade_s_id_and_its_models():
    decision = router().select_workflow(WF, policy=Policy(allowed_routes=("f/small", "f/mid", RULES)))
    assert reasons(decision.candidates) == {"E": None, "A": None, "D": "policy_excluded",
                                            "B": "policy_excluded", "C": "policy_excluded"}
    assert name_of(decision.chosen) == "E"
    decision = router().select_workflow(WF, policy=Policy(allowed_routes=("f/small", "f/large", CASCADE.id)))
    assert reasons(decision.candidates) == {"E": "policy_excluded", "A": "policy_excluded", "D": None,
                                            "B": None, "C": "policy_excluded"}
    assert name_of(decision.chosen) == "D"
    # the cascade's models are allowed but not its own ID, so it is refused, as `select` refuses it
    decision = router().select_workflow(WF, policy=Policy(allowed_routes=("f/small", "f/large")))
    assert reasons(decision.candidates)["D"] == "policy_excluded" and name_of(decision.chosen) == "B"


def test_every_combination_refused_raises_no_model_clears_bar_with_v1_711s_message():
    with pytest.raises(NoModelClearsBar) as caught:
        router().select_workflow(WF, policy=Policy(allowed_families=("none",)))
    assert str(caught.value) == "no combination of workflow 'intake' is admitted (5 weighed: 5 policy_excluded)"  # 4.8 v1.759
    assert set(reasons(caught.value.candidates).values()) == {"policy_excluded"}
    assert not any(c.admitted for c in caught.value.candidates)


def test_the_screen_comes_after_steps_changed_and_before_samples_and_bar():
    combos = {**COMBOS, **MORE}
    plain = router(combos).select_workflow(WF)
    assert {k: v for k, v in reasons(plain.candidates, combos).items() if k in MORE} == {
        "F": "insufficient_samples", "G": "below_bar", "H": "steps_changed"}
    screened = router(combos).select_workflow(WF, policy=Policy(region="us"))
    assert reasons(screened.candidates, combos) == {
        "E": "region_unavailable", "A": None, "D": "region_unavailable", "B": "region_unavailable",
        "C": "region_unavailable", "F": "region_unavailable", "G": "region_unavailable",
        "H": "steps_changed"}
    assert name_of(screened.chosen, combos) == "A"
    # a screened candidate keeps its counts, bound and mean cost, and its step-bound product
    assert screened.step_bound_products == plain.step_bound_products
    for before, after in zip(plain.candidates, screened.candidates):
        assert dataclasses.replace(after, admitted=before.admitted, reason=before.reason) == before


def test_the_first_step_in_order_gives_the_reason_and_rule_1_comes_first_within_a_step():
    # within a step: f/large is excluded and outside the region, and rule 1 comes first
    decision = router().select_workflow(WF, policy=Policy(region="us"), exclude_models=["f/large"])
    assert reasons(decision.candidates)["B"] == "excluded_model"
    assert reasons(decision.candidates)["C"] == "excluded_model"
    # across steps: the first step's reason, whatever a later step's would be; each refuses every combination
    with pytest.raises(NoModelClearsBar) as caught:
        router().select_workflow(WF, policy=Policy(region="us"), exclude_models=["f/small"])
    assert reasons(caught.value.candidates)["B"] == "excluded_model"  # draft f/large: region_unavailable
    with pytest.raises(NoModelClearsBar) as caught:
        router().select_workflow(WF, policy=Policy(region="eu"), exclude_models=["f/large"])
    assert reasons(caught.value.candidates)["B"] == "region_unavailable"  # draft f/large: excluded_model
    assert reasons(caught.value.candidates)["C"] == "excluded_model"  # extract f/mid serves eu


def test_a_variant_by_its_base_and_a_cascade_by_its_id_and_its_models():
    ghost = Cascade("f/small", "x/ghost", "sig")  # its strong model is not in the registry
    variant = Model("f/mid@fast", "mid", 1.0, 3.0, 100_000, regions=("us",), zero_data_retention=True,
                    variant=Variant("fast"))
    combos = {**COMBOS, "V": ((("extract", "f/small"), ("draft", "f/mid@fast")), 40, 40, 0.01),
              "W": ((("extract", "f/mid"), ("draft", ghost.id)), 40, 40, 0.01)}
    pick = router(combos, MODELS + (variant,), tasks(ghost))
    assert reasons(pick.select_workflow(WF, exclude_models=["f/mid"]).candidates, combos)["V"] == "excluded_model"
    assert reasons(pick.select_workflow(WF, exclude_models=["f/mid@fast"]).candidates, combos)["A"] is None
    assert reasons(pick.select_workflow(WF, exclude_models=[CASCADE.id]).candidates, combos) == {
        "E": None, "A": None, "D": "excluded_model", "B": None, "C": None, "V": None, "W": None}
    assert reasons(pick.select_workflow(WF, exclude_models=["f/small"]).candidates, combos) == {
        "E": None, "A": "excluded_model", "D": "excluded_model", "B": "excluded_model", "C": None,
        "V": "excluded_model", "W": "excluded_model"}
    assert reasons(pick.select_workflow(WF, exclude_models=["x/ghost"]).candidates, combos)["W"] == "excluded_model"
    assert reasons(pick.select_workflow(WF, policy=Policy(region="us")).candidates, combos)["W"] == "region_unavailable"
    allowed = Policy(allowed_routes=("f/mid", "f/small", "x/ghost", ghost.id))
    assert reasons(pick.select_workflow(WF, policy=allowed).candidates, combos)["W"] is None


def test_a_bad_policy_raises_in_select_s_words_after_max_combinations_and_before_an_unknown_step():
    with pytest.raises(ValueError, match=r"^policy must be None or a Policy, got str$"):
        router().select_workflow(WF, policy="eu")
    with pytest.raises(ValueError, match=r"^max_combinations must be"):
        router().select_workflow(WF, max_combinations=0, policy="eu")
    with pytest.raises(ValueError, match=r"^policy must be None or a Policy, got dict$"):
        router().select_workflow(Workflow("other", ["extract", "nope"], 0.5), policy={})
    with pytest.raises(ValueError, match=r"^policy must be None or a Policy, got str$"):
        router().select_workflow(WF, max_combinations=1, policy="eu")  # before the count's check
    with pytest.raises(ValueError, match=r"^policy must be None or a Policy, got str$"):
        router().select("extract", policy="eu")


def test_the_spec_changelog_and_readme_state_v1_739():
    # one further from the end from v1.820 (row DOC67), whose CHANGELOG line ends the file
    # one further from the end from v1.819 (row T99), whose CHANGELOG line ends the file
    # one further from the end from v1.818 (row BUDGET6), whose CHANGELOG line ends the file
    # one further from the end from v1.817 (row T97), whose CHANGELOG line ends the file
    # one further from the end from v1.816 (row BUDGET5), whose CHANGELOG line ends the file
    design = DESIGN.read_text(encoding="utf-8")
    # from v1.740 (row CHAIN3b) the v1.739 clause came second, after v1.740's; from v1.741 (row CHAIN3c) third;
    # from v1.742 (row CHAIN5) fourth
    assert design.splitlines()[2].startswith("Status: v1.1099, 2026-12-23 (v1.1099, ")  # the newest version leads (each version moves this pin)
    # from v1.744 (row CHAIN4c) the v1.739 clause has left the line, so it is in CHANGELOG.md alone
    assert "; v1.739, " not in design.splitlines()[2] and "(row CHAIN3a)" not in design.splitlines()[2]
    assert "\n- v1.739 a tenant's rules on a combination (row CHAIN3a, the library part of row CHAIN3): " in design
    assert design.index("\n- v1.739 a tenant's rules") < design.index("\n## 5. Routing")
    assert "step's task key enters it (a policy and exclusions from v1.739, which refuse a combination " in design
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
    assert CHANGELOG.read_text(encoding="utf-8").splitlines()[-361].startswith(  # v1.740 to v1.820 follow (row DOC67), to v1.912 (row ENSEMBLE1b)
        "- v1.739 (2026-11-30): spec, code and tests (4.8, row CHAIN3a). `Router.select_workflow` takes "
        "keyword-only `policy` and `exclude_models`")
    readme = README.read_text(encoding="utf-8")
    assert "no policy, region, exclusion or registry screens a combination" not in readme
    # from v1.740 (row CHAIN3b) the command takes the options, and the clause says so (10 v1.740)
    assert "only `Router.select_workflow` screens by policy or exclusion" not in readme
    assert ("Your harness writes each run line, and `--policy FILE` and `--exclude MODEL` screen each step "
            "route (`DESIGN.md` 4.8 and 10).") in readme
