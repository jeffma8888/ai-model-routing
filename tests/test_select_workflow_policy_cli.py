"""DESIGN 10 v1.740 (row CHAIN3b, the command part of row CHAIN3): `select-workflow --policy --exclude --registry`.

The command passes `policy` and `exclude_models` to `Router.select_workflow` (4.8 v1.739), so a combination
with a step route a tenant's policy or the caller's exclusions bar shows its reason in the table and in
`--json`, and the next admitted one is picked, or the command exits 3. `--registry` (default the packaged
models.json) is the registry the policy's family, region and retention rules read; no `--exclude` ID is
checked against it. Without the options, and with a policy of `{}`, every output keeps its bytes. Committed
ahead of the code (v1.740 red commit), so each test that passes an option fails on v1.739 with a usage error.
"""

import contextlib
import io
import json
from datetime import date
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Policy, Registry, Router, Stats, load_tasks, load_workflows
from model_routing.cli import _build_parser, main

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 11, 30)
RULES = "local/rules"  # a procedure's ID: a step route the registry lacks
MODELS = [  # family, regions, retention: f/large states no retention
    {"id": "f/small", "family": "small", "price_in": 0.2, "price_out": 0.6, "context_window": 100000,
     "regions": ["us"], "zero_data_retention": True},
    {"id": "f/mid", "family": "mid", "price_in": 1.0, "price_out": 3.0, "context_window": 100000,
     "regions": ["us", "eu"], "zero_data_retention": True},
    {"id": "f/large", "family": "large", "price_in": 5.0, "price_out": 15.0, "context_window": 100000,
     "regions": ["eu"]},
]
# name: (routes, successes, trials, mean cost per run), in cost order E < A < B < C, all over the 0.5 bar
COMBOS = {
    "E": ((("extract", RULES), ("draft", "f/mid")), 40, 40, 0.004),
    "A": ((("extract", "f/small"), ("draft", "f/mid")), 36, 40, 0.01),
    "B": ((("extract", "f/small"), ("draft", "f/large")), 38, 40, 0.03),
    "C": ((("extract", "f/mid"), ("draft", "f/large")), 39, 40, 0.05),
}
SHOWN = {name: ", ".join(f"{step}={route}" for step, route in routes) for name, (routes, *_) in COMBOS.items()}
OPTIONS = {"-h", "--help", "--workflows", "--flavor", "--max-combinations", "--exclude", "--policy", "--registry",
           "--tasks", "--stats", "--json"}
HELP = "given --policy or --exclude, a combination with a step route they bar is weighed but not admitted"


def run(argv):
    """`main(argv)` at TODAY as (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=TODAY)
    return code, out.getvalue(), err.getvalue()


def write_stats(path, combos=COMBOS):
    stats = Stats()
    for routes, successes, trials, mean in combos.values():
        stats.add_workflow_runs("intake", routes, successes, trials, mean * trials)
    stats.save(path)


@pytest.fixture
def d(tmp_path):
    common = {"bar": 0.8, "min_samples": 30, "expected_input_tokens": 1000, "expected_output_tokens": 200}
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [dict(common, name="extract"),
                                                               dict(common, name="draft")]}), encoding="utf-8")
    (tmp_path / "workflows.json").write_text(json.dumps({"workflows": [
        {"id": "intake", "steps": ["extract", "draft"], "bar": 0.5}]}), encoding="utf-8")
    (tmp_path / "models.json").write_text(json.dumps({"models": MODELS}), encoding="utf-8")
    write_stats(tmp_path / "stats.json")
    return tmp_path


def policy_file(d, data, name="policy.json"):
    path = d / name
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return str(path)


def base(d, registry=True):
    files = ["--workflows", str(d / "workflows.json"), "--tasks", str(d / "tasks.json"),
             "--stats", str(d / "stats.json")]
    return files + (["--registry", str(d / "models.json")] if registry else [])


def pick(d, *more, registry=True):
    return run(["select-workflow", "intake", *base(d, registry), *more])


def reasons(out):
    """Each fixture combination's reason column in the text table, by name."""
    found = {}
    for line in out.splitlines():
        for name, shown in SHOWN.items():
            if line.startswith(shown + "  "):
                found[name] = line.split()[-1]
    return found


def by_name(candidates):
    """Each fixture combination's reason in a decision's candidates, by name, ``admitted`` for None."""
    names = {routes: name for name, (routes, *_) in COMBOS.items()}
    return {names[c.routes]: c.reason or "admitted" for c in candidates}


def expected(d, policy=None, exclude=(), flavor="cost_effective", registry=None):
    tasks = load_tasks(d / "tasks.json")
    router = Router(Registry.load(registry or d / "models.json"), tasks, Stats.load(d / "stats.json"))
    return router.select_workflow(load_workflows(d / "workflows.json", tasks)["intake"], flavor,
                                  policy=policy, exclude_models=exclude)


def subparser():
    parser = _build_parser()
    sub = next(a for a in parser._actions if hasattr(a, "choices") and isinstance(a.choices, dict))
    return sub.choices["select-workflow"]


# --- the options -------------------------------------------------------------------------------

def test_the_command_takes_the_three_options_as_select_takes_them():
    command = subparser()
    assert {flag for action in command._actions for flag in action.option_strings} == OPTIONS
    by_flag = {flag: action for action in command._actions for flag in action.option_strings}
    assert (by_flag["--exclude"].nargs, by_flag["--exclude"].default, by_flag["--exclude"].metavar) == ("+", [], "MODEL")
    assert (by_flag["--policy"].default, by_flag["--policy"].metavar) == (None, "FILE")
    assert (by_flag["--registry"].default, by_flag["--registry"].metavar) == (str(DATA_DIR / "models.json"), "PATH")
    select = {flag: action for action in subparser_of("select")._actions for flag in action.option_strings}
    assert by_flag["--policy"].help == select["--policy"].help
    assert by_flag["--registry"].default == select["--registry"].default


def subparser_of(name):
    parser = _build_parser()
    sub = next(a for a in parser._actions if hasattr(a, "choices") and isinstance(a.choices, dict))
    return sub.choices[name]


def test_the_help_says_what_the_options_screen():
    text = " ".join(subparser().format_help().split())
    assert HELP in text and "a combination is not screened against" not in text
    assert "a step route to refuse; give one or more" in text
    assert ("the registry whose models the policy's family, region and retention rules read (default the "
            "packaged models.json)") in text


# --- each rule refuses a combination, and the next admitted one is picked ---------------------------

@pytest.mark.parametrize("data, chosen, refused", [
    ({"allowed_families": ["small", "mid"]}, "A", {"E": "policy_excluded", "B": "policy_excluded",
                                                   "C": "policy_excluded"}),
    ({"region": "eu"}, "C", {"E": "region_unavailable", "A": "region_unavailable", "B": "region_unavailable"}),
    ({"require_zdr": True}, "A", {"E": "zdr_required", "B": "zdr_required", "C": "zdr_required"}),
    ({"region": "us"}, "A", {"E": "region_unavailable", "B": "region_unavailable", "C": "region_unavailable"}),
    ({"allowed_routes": [RULES, "f/mid"]}, "E", {"A": "policy_excluded", "B": "policy_excluded",
                                                 "C": "policy_excluded"}),
])
def test_a_policy_refuses_combinations_by_each_rule_in_the_text(d, data, chosen, refused):
    code, out, err = pick(d, "--policy", policy_file(d, data))
    assert (code, err) == (0, "")
    assert out.splitlines()[2] == "chosen:    " + SHOWN[chosen]
    assert reasons(out) == {name: refused.get(name, "admitted") for name in COMBOS}
    assert by_name(expected(d, policy=Policy(**data)).candidates) == reasons(out)


@pytest.mark.parametrize("data, exclude, chosen, refused", [  # review iter-608 must-fix 1: each reason in --json
    ({"allowed_families": ["small", "mid"]}, [], "A", {"E": "policy_excluded", "B": "policy_excluded",
                                                       "C": "policy_excluded"}),
    ({"region": "eu"}, ["f/mid@none"], "C", {"E": "region_unavailable", "A": "region_unavailable",
                                             "B": "region_unavailable"}),
    ({"require_zdr": True}, [], "A", {"E": "zdr_required", "B": "zdr_required", "C": "zdr_required"}),
    (None, [RULES, "f/small"], "C", {"E": "excluded_model", "A": "excluded_model", "B": "excluded_model"}),
])
@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
def test_json_names_each_reason_as_select_workflow_gives_it(d, flavor, data, exclude, chosen, refused):
    more = [] if data is None else ["--policy", policy_file(d, data)]
    for model_id in exclude:
        more += ["--exclude", model_id]
    code, out, err = pick(d, *more, "--flavor", flavor, "--json")
    assert (code, err) == (0, "")
    found = json.loads(out)
    names = {routes: name for name, (routes, *_) in COMBOS.items()}
    shown = {names[tuple((r["step"], r["route"]) for r in c["routes"])]: c for c in found["candidates"]}
    assert {name: c["reason"] or "admitted" for name, c in shown.items()} == {
        name: refused.get(name, "admitted") for name in COMBOS}
    assert all(c["admitted"] is (c["reason"] is None) for c in found["candidates"])
    assert found["chosen"] == shown[chosen] and found["chosen"]["reason"] is None
    decision = expected(d, policy=None if data is None else Policy(**data), exclude=tuple(exclude), flavor=flavor)
    assert [c["reason"] for c in found["candidates"]] == [c.reason for c in decision.candidates]
    assert decision.chosen.routes == COMBOS[chosen][0]


def test_exclude_refuses_a_model_and_a_route_the_registry_lacks_given_twice(d):
    code, out, err = pick(d, "--exclude", RULES)
    assert (code, err) == (0, "") and out.splitlines()[2] == "chosen:    " + SHOWN["A"]
    assert reasons(out) == {"E": "excluded_model", "A": "admitted", "B": "admitted", "C": "admitted"}
    code, out, err = pick(d, "--exclude", RULES, "--exclude", "f/small")
    assert (code, err) == (0, "") and out.splitlines()[2] == "chosen:    " + SHOWN["C"]
    assert reasons(out) == {"E": "excluded_model", "A": "excluded_model", "B": "excluded_model", "C": "admitted"}
    assert by_name(expected(d, exclude=(RULES, "f/small")).candidates) == reasons(out)


def test_an_excluded_id_is_not_checked_against_the_registry(d):
    # select exits 2 on an --exclude ID the registry lacks; select-workflow excludes nothing with it
    code, out, err = pick(d, "--exclude", "x/none")
    assert (code, err) == (0, "") and out == pick(d)[1]
    code, _, err = run(["select", "extract", "--registry", str(d / "models.json"), "--tasks", str(d / "tasks.json"),
                        "--stats", str(d / "stats.json"), "--exclude", "x/none"])
    assert code == 2 and err.startswith("error: ")


def test_every_combination_refused_exits_3_with_the_reasons_on_stderr(d):
    code, out, err = pick(d, "--policy", policy_file(d, {"region": "ap"}))
    assert (code, out) == (3, "")
    lines = err.splitlines()
    assert lines[0] == "error: no combination of workflow 'intake' is admitted (4 weighed: 4 region_unavailable)"  # 4.8 v1.759
    assert reasons(err) == {name: "region_unavailable" for name in COMBOS}
    assert "step_bound_product" not in err
    code, out, err = pick(d, "--policy", policy_file(d, {"region": "ap"}), "--json")
    assert (code, out) == (3, "") and err.startswith("error: no combination of workflow 'intake' ")


def test_a_policy_without_registry_reads_the_packaged_one(d):
    packaged = Registry.load(DATA_DIR / "models.json").models[0]
    # the fixture's routes are not in the packaged registry, so a retention rule refuses every one
    code, out, err = pick(d, "--policy", policy_file(d, {"require_zdr": True}), registry=False)
    assert (code, out) == (3, "") and reasons(err) == {name: "zdr_required" for name in COMBOS}
    write_stats(d / "stats.json", {"P": (((("extract", packaged.id), ("draft", packaged.id))), 40, 40, 0.01)})
    families = policy_file(d, {"allowed_families": [packaged.family]})
    code, out, err = pick(d, "--policy", families, registry=False)
    assert (code, err) == (0, "") and out.splitlines()[2] == f"chosen:    extract={packaged.id}, draft={packaged.id}"
    # the fixture's registry lacks it, so the same rule refuses it there
    code, out, err = pick(d, "--policy", families)
    assert (code, out) == (3, "") and err.splitlines()[3].split()[-1] == "policy_excluded"


# --- bad files, in order ------------------------------------------------------------------------

def select_line(d, *more):
    code, out, err = run(["select", "extract", "--tasks", str(d / "tasks.json"), "--stats", str(d / "stats.json"),
                          *more])
    assert (code, out) == (2, "")
    return err.splitlines()[-1]


@pytest.mark.parametrize("data", ["[1]", "{", json.dumps({"regon": "eu"}), json.dumps({"region": 3}),
                                  json.dumps({"name": "sha256:x"})])
def test_a_bad_policy_file_exits_2_with_select_s_line(d, data):
    path = policy_file(d, data)
    code, out, err = pick(d, "--policy", path)
    assert (code, out) == (2, "") and err.splitlines() == [select_line(d, "--policy", path)]


def test_a_bad_registry_exits_2_with_select_s_line_after_the_stats_file_and_before_the_policy(d):
    missing = str(d / "nope.json")
    code, out, err = run(["select-workflow", "intake", *base(d, registry=False), "--registry", missing])
    assert (code, out) == (2, "") and err.splitlines() == [select_line(d, "--registry", missing)]
    (d / "bad.json").write_text("{", encoding="utf-8")
    code, out, err = run(["select-workflow", "intake", *base(d, registry=False), "--registry", str(d / "bad.json")])
    assert (code, out) == (2, "") and err.splitlines() == [select_line(d, "--registry", str(d / "bad.json"))]
    # the registry comes before the policy and the flavor, the stats file before the registry
    bad_policy = policy_file(d, "[1]")
    code, _, err = run(["select-workflow", "intake", *base(d, registry=False), "--registry", missing,
                        "--policy", bad_policy, "--flavor", "nope"])
    assert code == 2 and err.splitlines() == [select_line(d, "--registry", missing)]
    code, _, err = pick(d, "--policy", bad_policy, "--flavor", "nope")
    assert code == 2 and err.splitlines() == [select_line(d, "--policy", bad_policy)]
    (d / "stats.json").write_text("{", encoding="utf-8")
    code, _, err = run(["select-workflow", "intake", *base(d, registry=False), "--registry", missing])
    assert code == 2 and "nope.json" not in err and len(err.splitlines()) == 1


# --- without the options ------------------------------------------------------------------------

@pytest.mark.parametrize("more", [[], ["--json"], ["--flavor", "cost_blind"]])
def test_an_empty_policy_and_no_option_give_the_same_bytes(d, more):
    plain = pick(d, *more, registry=False)
    assert plain[0] == 0 and plain == pick(d, *more)
    assert pick(d, *more, "--policy", policy_file(d, {})) == plain
    assert pick(d, *more, "--policy", policy_file(d, {"name": "tenant-a"}), registry=False) == plain


def test_an_empty_policy_keeps_the_exit_3_bytes(d):
    write_stats(d / "stats.json", {"E": COMBOS["E"][:1] + (4, 40, 0.004)})
    plain = pick(d, registry=False)
    assert plain[0] == 3 and pick(d, "--policy", policy_file(d, {})) == plain
