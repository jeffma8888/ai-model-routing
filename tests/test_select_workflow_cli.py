"""DESIGN 10 and 4.8 v1.721 (row CHAIN1e, the first part of row CHAIN1d): `model-routing select-workflow`.

`select-workflow WORKFLOW --workflows FILE` prints `Router.select_workflow`'s pick (4.8 v1.711): the chosen
combination of step routes, its whole-run bound and mean cost per run, then a table of every combination
with its reason and the product of its steps' own bounds, labelled as a diagnostic; `--json` gives the
decision as an object; with none admitted it exits 3 with the table on stderr. It reads no priors and
writes no file; from v1.740 it reads a registry and a policy for the screen alone (tests/test_select_workflow_policy_cli.py). The fixture: tasks `draft` and `check`, workflow `review` over
them at bar 0.8 and 30 runs, and four combinations, one below the bar, one short of 30 runs and two
admitted, the cheaper per run at the lower bound.

DESIGN 10 and 4.8 v1.722 (row T44, review iter-585): a combination with a step at 0 trials of its own shows
its step-bound product as `n/a`, `null` in `--json`, where `select_workflow` gives 0.0, and a stats file
that is not JSON is checked after the workflow and before the flavor, with the line `select` gives it.
"""

import contextlib
import io
import json
import re
from datetime import date
from pathlib import Path

import pytest

from model_routing import Registry, Router, Stats, load_tasks, load_workflows
from model_routing.cli import _build_parser, main
from model_routing.router import FLAVORS

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 11, 29)
# from v1.740 (row CHAIN3b) with --exclude, --policy and --registry (tests/test_select_workflow_policy_cli.py)
OPTIONS = {"-h", "--help", "--workflows", "--flavor", "--max-combinations", "--exclude", "--policy",
           "--registry", "--tasks", "--stats", "--json"}
CHEAP_CHEAP = (("draft", "v/cheap"), ("check", "v/cheap"))
CHEAP_STRONG = (("draft", "v/cheap"), ("check", "v/strong"))
STRONG_CHEAP = (("draft", "v/strong"), ("check", "v/cheap"))
STRONG_STRONG = (("draft", "v/strong"), ("check", "v/strong"))
# successes, trials, summed cost: below the bar, admitted, too few runs, admitted
RUNS = {CHEAP_CHEAP: (28, 40, 0.8), CHEAP_STRONG: (39, 40, 2.0), STRONG_CHEAP: (10, 10, 0.3),
        STRONG_STRONG: (40, 40, 4.0)}
STEPS = {("draft", "v/cheap"): 36, ("draft", "v/strong"): 40, ("check", "v/cheap"): 30, ("check", "v/strong"): 39}
DIAGNOSTIC = ("step_bound_product multiplies each step's own bound: a diagnostic of independence that no "
              "admission or pick reads; n/a where the steps changed or a step has no trials of its own")


def run(argv):
    """`main(argv)` at TODAY as (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=TODAY)
    return code, out.getvalue(), err.getvalue()


def write_stats(path, runs=RUNS, steps=STEPS):
    stats = Stats()
    for (task, route), wins in steps.items():
        stats.add(task, route, wins, 40)
    for routes, (successes, trials, cost) in runs.items():
        stats.add_workflow_runs("review", routes, successes, trials, cost)
    stats.save(path)
    return path


def make_files(d, runs=RUNS):
    common = {"bar": 0.8, "min_samples": 30, "expected_input_tokens": 1000, "expected_output_tokens": 200}
    (d / "tasks.json").write_text(json.dumps({"tasks": [dict(common, name="draft"), dict(common, name="check")]}),
                                  encoding="utf-8")
    (d / "workflows.json").write_text(json.dumps({"workflows": [
        {"id": "review", "steps": ["draft", "check"], "bar": 0.8},
        {"id": "loose", "steps": ["draft", "check"], "bar": 0.5, "min_samples": 5}]}), encoding="utf-8")
    write_stats(d / "stats.json", runs)
    return d


@pytest.fixture
def files(tmp_path):
    return make_files(tmp_path)


def base(d, stats="stats.json"):
    return ["--workflows", str(d / "workflows.json"), "--tasks", str(d / "tasks.json"), "--stats", str(d / stats)]


def pick(d, workflow="review", *more, stats="stats.json"):
    return run(["select-workflow", workflow, *base(d, stats), *more])


def wilson(wins, n, z=1.959963984540054):
    """The Wilson score interval's lower end written out, z the 0.975 normal quantile."""
    p = wins / n
    return (p + z * z / (2 * n) - z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)


def decision(d, flavor, stats="stats.json"):
    tasks = load_tasks(d / "tasks.json")
    router = Router(Registry([]), tasks, Stats.load(d / stats))
    return router.select_workflow(load_workflows(d / "workflows.json", tasks)["review"], flavor)


def as_object(candidate, product):
    return {"workflow": candidate.workflow,
            "routes": [{"step": step, "route": route} for step, route in candidate.routes],
            "successes": candidate.successes, "trials": candidate.trials, "cost_usd": candidate.cost_usd,
            "quality_lb": candidate.quality_lb, "mean_cost_usd": candidate.mean_cost_usd,
            "admitted": candidate.admitted, "reason": candidate.reason, "step_bound_product": product}


# --- the command and its options -----------------------------------------------------------------

def subparser():
    parser = _build_parser()
    sub = next(a for a in parser._actions if hasattr(a, "choices") and isinstance(a.choices, dict))
    return sub.choices["select-workflow"]


def test_the_command_takes_exactly_its_options():
    command = subparser()
    assert {flag for action in command._actions for flag in action.option_strings} == OPTIONS
    assert {action.dest for action in command._actions if action.required} == {"workflow", "workflows"}
    cap = next(a for a in command._actions if "--max-combinations" in a.option_strings)
    assert (cap.default, cap.metavar) == (100, "N")


def test_the_help_states_what_a_combination_is_screened_against():
    text = " ".join(subparser().format_help().split())
    # from v1.740 (row CHAIN3b) the options screen it (10 v1.740)
    assert "a combination is not screened against a policy, region, exclusions or the registry" not in text
    assert ("given --policy or --exclude, a combination with a step route they bar is weighed but not "
            "admitted") in text


@pytest.mark.parametrize("flag, value", [("--priors", "p.json"), ("--slice", "s")])  # v1.740 takes the others
def test_select_s_other_options_are_unrecognized(files, flag, value):
    code, out, err = pick(files, "review", flag, value)
    assert (code, out) == (2, "")
    assert err.startswith("usage: model-routing select-workflow [-h]")   # the top usage to v1.1035 (row ARGS3)
    assert err.endswith(f"error: unrecognized arguments: {flag} {value}\n")


# --- the output ----------------------------------------------------------------------------------

def test_the_four_bounds_and_products_by_hand():
    # the numbers the text below prints, from the Wilson formula written out
    assert [f"{wilson(s, t):.3f}" for s, t, _ in RUNS.values()] == ["0.546", "0.871", "0.722", "0.912"]
    products = [wilson(STEPS[a], 40) * wilson(STEPS[b], 40) for a, b in RUNS]
    assert [f"{p:.3f}" for p in products] == ["0.460", "0.670", "0.546", "0.795"]


TEXT = (
    "workflow:  review\n"
    "flavor:    cost_effective\n"
    "chosen:    draft=v/cheap, check=v/strong\n"
    "runs:      39/40\n"
    "bound:     0.871\n"
    "cost:      $0.050000 per run\n"
    "\n"
    "routes                          runs   quality_lb  mean_cost_usd  step_bound_product  reason\n"
    "------------------------------  -----  ----------  -------------  ------------------  --------------------\n"
    "draft=v/cheap, check=v/cheap    28/40  0.546       0.020000       0.460               below_bar\n"
    "draft=v/cheap, check=v/strong   39/40  0.871       0.050000       0.670               admitted\n"
    "draft=v/strong, check=v/cheap   10/10  0.722       0.030000       0.546               insufficient_samples\n"
    "draft=v/strong, check=v/strong  40/40  0.912       0.100000       0.795               admitted\n"
    + DIAGNOSTIC + "\n")


def test_the_text_output_byte_for_byte_and_no_file_written(files):
    before = sorted(p.name for p in files.iterdir())
    assert pick(files) == (0, TEXT, "")
    assert pick(files, "review", "--flavor", "cost_effective") == (0, TEXT, "")
    assert sorted(p.name for p in files.iterdir()) == before


def test_cost_blind_picks_the_highest_bound(files):
    code, out, err = pick(files, "review", "--flavor", "cost_blind")
    assert (code, err) == (0, "")
    assert out.splitlines()[:6] == ["workflow:  review", "flavor:    cost_blind",
                                    "chosen:    draft=v/strong, check=v/strong", "runs:      40/40",
                                    "bound:     0.912", "cost:      $0.100000 per run"]
    assert out.splitlines()[7:] == TEXT.splitlines()[7:]   # the same table and diagnostic line


@pytest.mark.parametrize("flavor", FLAVORS)
def test_json_is_the_decision_of_select_workflow(files, flavor):
    code, out, err = pick(files, "review", "--flavor", flavor, "--json")
    assert (code, err) == (0, "")
    d = decision(files, flavor)
    expected = {"workflow": d.workflow, "flavor": d.flavor,
                "chosen": as_object(d.chosen, d.step_bound_products[d.candidates.index(d.chosen)]),
                "candidates": [as_object(c, p) for c, p in zip(d.candidates, d.step_bound_products)]}
    assert out == json.dumps(expected, indent=2) + "\n"
    data = json.loads(out)
    assert list(data) == ["workflow", "flavor", "chosen", "candidates"]
    assert data["chosen"] in data["candidates"]
    assert [c["reason"] for c in data["candidates"]] == ["below_bar", None, "insufficient_samples", None]


def test_a_changed_step_and_a_combination_with_no_runs_print_n_a(tmp_path):
    runs = {CHEAP_STRONG: (39, 40, 2.0), (("draft", "v/cheap"), ("polish", "v/cheap")): (35, 40, 1.0),
            STRONG_STRONG: (0, 0, 0.0)}
    make_files(tmp_path, runs)
    code, out, err = pick(tmp_path)
    assert (code, err) == (0, "")
    rows = [line.split("  ") for line in out.splitlines()[9:12]]
    cells = [[cell.strip() for cell in row if cell.strip()] for row in rows]
    assert cells == [["draft=v/cheap, check=v/strong", "39/40", "0.871", "0.050000", "0.670", "admitted"],
                     ["draft=v/cheap, polish=v/cheap", "35/40", f"{wilson(35, 40):.3f}", "0.025000", "n/a",
                      "steps_changed"],
                     ["draft=v/strong, check=v/strong", "0/0", "0.000", "n/a", "0.795", "insufficient_samples"]]
    data = json.loads(pick(tmp_path, "review", "--json")[1])
    assert [c["step_bound_product"] for c in data["candidates"]][1] is None
    assert data["candidates"][2]["mean_cost_usd"] is None


def no_product(text, rows, cell="n/a"):
    """`text` with the `step_bound_product` cell of each table row in `rows` (0 to 3) shown as `cell`."""
    lines = text.split("\n")
    for index in rows:
        line = lines[9 + index]
        lines[9 + index] = line[:66] + cell.ljust(18) + line[84:]
    return "\n".join(lines)


def test_the_product_cells_sit_where_no_product_writes():
    assert [line[66:84].rstrip() for line in TEXT.split("\n")[9:13]] == ["0.460", "0.670", "0.546", "0.795"]


def test_a_step_route_with_no_trials_of_its_own_shows_no_product(tmp_path):
    # DESIGN 10 v1.722: `check=v/strong` has no step trials, so the two rows that run it show `n/a`, where
    # select_workflow's own product is 0.0 (4.8 v1.711); the other two rows and the pick keep their bytes
    make_files(tmp_path)
    write_stats(tmp_path / "stats.json", steps={k: v for k, v in STEPS.items() if k != ("check", "v/strong")})
    assert pick(tmp_path) == (0, no_product(TEXT, (1, 3)), "")
    d = decision(tmp_path, "cost_effective")
    assert (d.step_bound_products[1], d.step_bound_products[3]) == (0.0, 0.0)
    data = json.loads(pick(tmp_path, "review", "--json")[1])
    assert [c["step_bound_product"] for c in data["candidates"]] == [
        d.step_bound_products[0], None, d.step_bound_products[2], None]
    assert data["chosen"]["step_bound_product"] is None


def test_a_step_route_with_trials_and_no_successes_keeps_its_product(tmp_path):
    # review iter-586 should-fix 1: 0 of 40 is a measured bound of 0.0, not missing data, so its rows print 0.000
    make_files(tmp_path)
    steps = dict(STEPS)
    steps[("check", "v/strong")] = 0
    write_stats(tmp_path / "stats.json", steps=steps)
    assert f"{wilson(0, 40):.3f}" == "0.000"
    assert pick(tmp_path) == (0, no_product(TEXT, (1, 3), "0.000"), "")
    d = decision(tmp_path, "cost_effective")
    data = json.loads(pick(tmp_path, "review", "--json")[1])
    assert [c["step_bound_product"] for c in data["candidates"]] == list(d.step_bound_products)
    assert (d.step_bound_products[1], d.step_bound_products[3]) == (0.0, 0.0)


@pytest.mark.parametrize("flavor", FLAVORS)
def test_a_stats_file_of_whole_runs_alone_shows_no_product(tmp_path, flavor):
    # what Stats.save gives from run lines alone: every product is n/a and the pick is unchanged
    make_files(tmp_path)
    write_stats(tmp_path / "stats.json", steps={})
    code, out, err = pick(tmp_path, "review", "--flavor", flavor)
    (tmp_path / "full").mkdir()
    full = pick(make_files(tmp_path / "full"), "review", "--flavor", flavor)[1]   # steps of 40 trials
    assert (code, err) == (0, "")
    assert out == no_product(full, (0, 1, 2, 3)) and "0.000" not in out
    assert decision(tmp_path, flavor).step_bound_products == (0.0, 0.0, 0.0, 0.0)
    data = json.loads(pick(tmp_path, "review", "--flavor", flavor, "--json")[1])
    assert [c["step_bound_product"] for c in data["candidates"]] == [None] * 4


# --- exit 3 --------------------------------------------------------------------------------------

NO_PRODUCT = (   # the routes column is as wide as its widest cell, 29 here, as select's table is
    "routes                         runs   quality_lb  mean_cost_usd  reason\n"
    "-----------------------------  -----  ----------  -------------  --------------------\n"
    "draft=v/cheap, check=v/cheap   28/40  0.546       0.020000       below_bar\n"
    "draft=v/strong, check=v/cheap  10/10  0.722       0.030000       insufficient_samples\n")


@pytest.mark.parametrize("more", [[], ["--json"], ["--flavor", "cost_blind"]])
def test_none_admitted_exits_3_with_the_table_on_stderr(tmp_path, more):
    make_files(tmp_path, {CHEAP_CHEAP: RUNS[CHEAP_CHEAP], STRONG_CHEAP: RUNS[STRONG_CHEAP]})
    code, out, err = pick(tmp_path, "review", *more)
    assert (code, out) == (3, "")
    assert err == "error: no combination of workflow 'review' clears its bar 0.8 (2 weighed)\n" + NO_PRODUCT


def test_a_workflow_with_no_combination_exits_3(files):
    code, out, err = pick(files, "review", stats="missing.json")   # a missing stats file is empty stats
    assert (code, out) == (3, "")
    assert err == ("error: no combination of workflow 'review' clears its bar 0.8 (0 weighed)\n"
                   "routes  runs  quality_lb  mean_cost_usd  reason\n"
                   "------  ----  ----------  -------------  ------\n")


def test_the_other_workflow_is_picked_on_its_own_bar(files):
    # `loose` has no combination of its own in the stats: the runs of `review` are not its runs
    assert pick(files, "loose")[0] == 3


# --- bad input -----------------------------------------------------------------------------------

@pytest.mark.parametrize("more, line", [
    (["--max-combinations", "0"], "error: argument --max-combinations: must be an integer >= 1, got '0'"),
    (["--max-combinations", "x"], "error: argument --max-combinations: must be an integer >= 1, got 'x'"),
    (["--max-combinations", "3"], "error: workflow 'review' has 4 combinations in stats, over max_combinations=3"),
    (["--flavor", "cheap"], f"error: unknown flavor 'cheap'; expected one of {FLAVORS}"),
])
def test_bad_options_exit_2(files, more, line):
    code, out, err = pick(files, "review", *more)
    assert (code, out) == (2, "")
    assert err.endswith(line + "\n") and err.count("error:") == 1
    usage = more[0] == "--max-combinations" and more[1] in ("0", "x")
    assert err.startswith("usage: model-routing select-workflow") == usage


def test_the_cap_admits_exactly_the_count(files):
    assert pick(files, "review", "--max-combinations", "4") == (0, TEXT, "")


def test_a_missing_workflows_option_is_a_usage_error(files):
    code, out, err = run(["select-workflow", "review", "--tasks", str(files / "tasks.json")])
    assert (code, out) == (2, "")
    assert err.startswith("usage: model-routing select-workflow")
    assert err.endswith("error: the following arguments are required: --workflows\n")


def test_an_unknown_workflow_names_the_file(files):
    code, out, err = pick(files, "nope")
    assert (code, out) == (2, "")
    assert err == f"error: unknown workflow: 'nope' (not in {files / 'workflows.json'})\n"


def test_a_step_that_is_not_a_task_names_the_file(files):
    path = files / "workflows.json"
    path.write_text(json.dumps({"workflows": [{"id": "review", "steps": ["draft", "polish"], "bar": 0.8}]}),
                    encoding="utf-8")
    code, out, err = pick(files)
    assert (code, out) == (2, "")
    assert err == f"error: {path}: workflow 'review' step 'polish' is not a task\n"


def test_a_workflows_file_that_is_not_json_names_the_file(files):
    path = files / "workflows.json"
    path.write_text("{", encoding="utf-8")
    code, out, err = pick(files)
    assert (code, out) == (2, "")
    assert err.startswith(f"error: {path}: not JSON: ") and err.count("\n") == 1


def test_the_tasks_file_is_read_before_the_workflows_file(tmp_path):
    code, out, err = run(["select-workflow", "review", "--workflows", str(tmp_path / "w.json"),
                          "--tasks", str(tmp_path / "t.json"), "--stats", str(tmp_path / "s.json")])
    assert (code, out) == (2, "")
    assert "t.json" in err and "w.json" not in err and err.count("\n") == 1


@pytest.mark.parametrize("workflow, more, first", [
    ("review", [], "stats"),                       # a known workflow: the stats file's line
    ("nope", [], "workflow"),                      # WORKFLOW is checked before the stats file is read
    ("review", ["--flavor", "cheap"], "stats"),    # the stats file is read before the flavor is checked
])
def test_a_stats_file_that_is_not_json_comes_after_the_workflow_and_before_the_flavor(files, workflow, more,
                                                                                     first):
    # DESIGN 10 v1.722: the stats file is read as `select` reads it, so its line is select's for that file
    (files / "bad.json").write_text("{", encoding="utf-8")
    code, out, err = pick(files, workflow, *more, stats="bad.json")
    assert (code, out) == (2, "")
    select = run(["select", "draft", "--tasks", str(files / "tasks.json"), "--stats", str(files / "bad.json")])
    assert select[:2] == (2, "") and select[2].startswith("error: ") and select[2].count("\n") == 1
    try:  # from v1.978 (row LOG6s): the whole line, which names the stats file from v1.977 (row LOG6q)
        json.loads("{")
    except json.JSONDecodeError as exc:
        assert select[2] == f"error: {files / 'bad.json'}: not JSON: {exc}\n"
    else:
        raise AssertionError("expected no JSON")
    unknown = f"error: unknown workflow: 'nope' (not in {files / 'workflows.json'})\n"
    assert err == (select[2] if first == "stats" else unknown)
    assert "cheap" not in err
    if first == "workflow":   # the stats file is not read; the stats line itself is select's (row T45)
        assert "bad.json" not in err


def test_no_price_warning_on_an_expired_registry(files):
    # the command uses no price (from v1.740 it reads the registry for the screen alone, review iter-608 nit 1),
    # so the packaged prices' end dates never print a warning
    code, out, err = run(["select-workflow", "review", *base(files)])
    assert (code, err) == (0, "")
    assert "warning:" not in out


# --- the docs ------------------------------------------------------------------------------------

def test_readme_layout_names_the_command_and_one_transcript_runs_it():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert ("  cli.py        model-routing select | calibrate | report | demo | evaluate | delegate | plan | promote "
            "| pairs | drift | consensus-labels | select-pair | select-workflow | prices\n") in readme  # v1.730 adds prices
    # v1.725 (row CHAIN1h): one transcript, on the demo's workflow runs (tests/test_demo_workflow.py); none until then;
    # v1.752 (row DOC59b) a second, with `--exclude demo/birch-nano` (tests/test_select_workflow_exclude_docs.py)
    assert readme.count("$ model-routing select-workflow") == 2
    assert readme.count("\n```text\n$ model-routing select-workflow demo_review --workflows demo-run/workflows.json ") == 2


def test_design_and_changelog_state_v1_721():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    ten = design[design.index("\n## 10. CLI "):design.index("\n## 11. ")]
    assert ten.count("\n- v1.721 `select-workflow WORKFLOW --workflows FILE [--flavor cost_effective|cost_blind] "
                     "[--max-combinations N] [--tasks PATH] [--stats PATH] [--json]` (row CHAIN1e, ") == 1
    assert "`delegate`, and from v1.721 on `select-workflow` no admitted combination, on `plan`" in ten
    assert DIAGNOSTIC in ten
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. ")]
    assert four.count("\n- v1.721 the command (row CHAIN1e, the first part of row CHAIN1d): ") == 1
    status = re.match(r"Status: v1\.(\d+), ", design.splitlines()[2])
    assert status and int(status.group(1)) >= 721   # v1.722 (row T44, review iter-585 nit 5)
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    assert sum(line.startswith("- v1.721 (2026-11-29): spec, code and tests (4.8, 10, row CHAIN1e, the first "
                               "part of row CHAIN1d). ") for line in changelog) == 1


def test_design_and_changelog_state_v1_722():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    ten = design[design.index("\n## 10. CLI "):design.index("\n## 11. ")]
    for opening in ("\n  - v1.722 (row T44, review iter-585 should-fix 1): ",
                    "\n  - v1.722 (row T44, review iter-585 nit 6): ",
                    "\n  - v1.722 tests (row T44, review iter-585 should-fix 2 and nit 5): "):
        assert ten.count(opening) == 1
    assert "A step with trials and no successes keeps its 0.000, a measured bound" in ten
    assert ("`step_bound_product` (3 decimals, `n/a` for a `steps_changed` combination and, from v1.722, for one "
            "with a step at 0 trials of its own)") in ten
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. ")]
    assert four.count("\n  - v1.722 (row T44): cli.py also reads each step's own counts with "
                      "`Stats.get(step, route)`, ") == 1
    status = re.match(r"Status: v1\.(\d+), ", design.splitlines()[2])
    assert status and int(status.group(1)) >= 722
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    assert sum(line.startswith("- v1.722 (2026-11-29): spec, code and tests (4.8, 10, row T44, review "
                               "iter-585). ") for line in changelog) == 1
