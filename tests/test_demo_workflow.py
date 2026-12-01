"""DESIGN 11 v1.725 and 5.2 v1.725 (row CHAIN1h, the last part of row CHAIN1d): the demo's workflow files.

`run_demo` also writes a two-step workflow, its steps' tasks and 180 whole runs, drawn with no random number, so
`calibrate --workflows` and `select-workflow` run on the demo's output and README shows both. Every count, bound,
cost and failing run here is worked by hand from the fixtures DESIGN 11 v1.725 states. Committed red ahead of the
code: on v1.724 the demo writes none of the three files and README holds no `select-workflow` transcript. Row T47
(review iter-589 nits 4 to 6) adds that the three files are the same for every `seed`, that 7 is prime to the run
count, and that the stats file the README example writes is no demo output and unnamed before its transcript.

DESIGN 11 v1.750 and 5.2 v1.750 (row DEMO1): the workflow names `checks`, its `demo_verify` step checking
`demo_extract`, so on the demo's registry both one-model combinations are refused with `generator` and README's
`select-workflow` command names that registry. Its expectations were committed red ahead of the code.
"""

import contextlib
import dataclasses
import hashlib
import io
import json
import math
import re
from pathlib import Path

import pytest
from test_cascade_types import V1_534_DEMO_SHA256, V1_534_SUMMARY_SHA256, sha
from test_readme_production import PRODUCTION, paragraphs
from test_readme_trim import CLAUSE_V1_750, REGISTRY_V1_750, WORKFLOWS, workflow_paragraphs

from model_routing import (
    NoModelClearsBar, Registry, Router, Workflow, calibrate_from_results, load_records, load_tasks,
    load_workflows, run_demo,
)
from model_routing import demo
from model_routing.cli import main
from model_routing.stats import wilson_lower_bound

ROOT = Path(__file__).resolve().parents[1]
NEW = ("workflows.json", "workflow-tasks.json", "workflow-runs.jsonl")
NANO, MID = "demo/birch-nano", "demo/atlas-mid"
STEPS = ("demo_extract", "demo_verify")
# each combination's routes in step order, its passing runs of 60, and its cost per run worked by hand: a step at
# 1,000 input and 200 output tokens costs 0.0002 USD on birch-nano (0.10 and 0.50 per 1M) and 0.004 on atlas-mid
COMBINATIONS = [((NANO, NANO), 42, 0.0004), ((NANO, MID), 57, 0.0042), ((MID, MID), 59, 0.008)]
WORKFLOWS_JSON_V1_725 = ('{\n  "workflows": [\n    {\n      "id": "demo_review",\n      "steps": [\n'
                         '        "demo_extract",\n        "demo_verify"\n      ],\n      "bar": 0.8\n    }\n  ]\n}\n')
# v1.750 (row DEMO1): `checks` is the workflow's fourth key, its verify step checking its extract step
CHECKS = (("demo_verify", "demo_extract"),)
WORKFLOWS_JSON = ('{\n  "workflows": [\n    {\n      "id": "demo_review",\n      "steps": [\n        "demo_extract",\n'
                  '        "demo_verify"\n      ],\n      "bar": 0.8,\n      "checks": {\n        "demo_verify": '
                  '"demo_extract"\n      }\n    }\n  ]\n}\n')
TASKS_JSON = ('{\n  "tasks": [\n    {\n      "name": "demo_extract",\n      "bar": 0.9\n    },\n    {\n'
              '      "name": "demo_verify",\n      "bar": 0.9\n    }\n  ]\n}\n')


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    folder = tmp_path_factory.mktemp("demo")
    run_demo(folder)
    return folder


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def without_checks(folder):
    """Write v1.725's bytes, a workflow with no `checks`, over the demo's `workflows.json` in `folder` (DESIGN 11
    v1.750), so a test of `promote --workflow` (10 v1.745, v1.749) that reads the demo's workflow as one without
    checks still reads one; the file must hold v1.750's bytes first."""
    path = Path(folder) / "workflows.json"
    assert path.read_text(encoding="utf-8") == WORKFLOWS_JSON
    path.write_text(WORKFLOWS_JSON_V1_725, encoding="utf-8")


def test_outputs_name_the_three_files_after_the_five():
    assert demo.OUTPUTS == ("calls.jsonl", "stats.json", "outcomes.jsonl", "models.json", "tasks.json") + NEW
    assert (demo.WORKFLOW_ID, demo.WORKFLOW_STEPS, demo.WORKFLOW_BAR, demo.WORKFLOW_STEP_BAR, demo.WORKFLOW_RUNS) == (
        "demo_review", STEPS, 0.8, 0.9, 60)
    assert demo.WORKFLOW_COMBINATIONS == tuple((routes, passes) for routes, passes, _ in COMBINATIONS)
    assert demo.WORKFLOW_CHECKS == CHECKS  # v1.750 (row DEMO1)


def test_the_workflow_and_its_tasks_files_at_their_bytes(out):
    assert (out / "workflows.json").read_text(encoding="utf-8") == WORKFLOWS_JSON
    assert (out / "workflow-tasks.json").read_text(encoding="utf-8") == TASKS_JSON
    tasks = load_tasks(out / "workflow-tasks.json")
    assert list(tasks) == list(STEPS) and all(task.bar == 0.9 for task in tasks.values())
    assert load_workflows(out / "workflows.json", tasks) == {
        "demo_review": Workflow("demo_review", STEPS, 0.8, checks=CHECKS)}
    # v1.750 (row DEMO1): v1.725's object with `checks` as its fourth key
    old, new = json.loads(WORKFLOWS_JSON_V1_725), json.loads(WORKFLOWS_JSON)
    assert list(new["workflows"][0]) == ["id", "steps", "bar", "checks"]
    assert new["workflows"][0].pop("checks") == {"demo_verify": "demo_extract"} and new == old


def test_without_checks_writes_v1_725_s_workflow(tmp_path):
    run_demo(tmp_path)
    without_checks(tmp_path)
    assert (tmp_path / "workflows.json").read_text(encoding="utf-8") == WORKFLOWS_JSON_V1_725
    assert load_workflows(tmp_path / "workflows.json") == {"demo_review": Workflow("demo_review", STEPS, 0.8)}
    with pytest.raises(AssertionError):
        without_checks(tmp_path)  # a second call finds v1.725's bytes, not v1.750's


def test_the_runs_file_holds_180_run_lines_in_order(out):
    text = (out / "workflow-runs.jsonl").read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    assert len(lines) == 180 and all(line.endswith("}\n") for line in lines)
    rows = [json.loads(line) for line in lines]
    # v1.758 (row DEMO2, 11 v1.758): each line ends with `item`, run i of every combination answering doc-<i + 1>
    assert all(list(row) == ["workflow", "routes", "correct", "cost_usd", "item"] for row in rows)
    assert [row["item"] for row in rows] == [f"doc-{i + 1:02d}" for i in range(60)] * 3
    assert rows[0]["item"] == "doc-01" and rows[59]["item"] == "doc-60" and len({row["item"] for row in rows}) == 60
    assert all(json.dumps(row) + "\n" == line for row, line in zip(rows, lines))
    # (7 * i) % WORKFLOW_RUNS takes each of its values once only while 7 is prime to the run count, so exactly
    # `passes` runs pass below (review iter-589 nit 6)
    assert math.gcd(7, demo.WORKFLOW_RUNS) == 1
    for k, (routes, passes, cost) in enumerate(COMBINATIONS):
        block = rows[60 * k:60 * (k + 1)]
        steps = [{"step": step, "route": route} for step, route in zip(STEPS, routes)]
        assert all(row["workflow"] == "demo_review" and row["routes"] == steps for row in block)
        assert sum(row["correct"] for row in block) == passes
        # the sum of each step model's .cost(1000, 200), in step order
        models = {model.id: model for model, _ in demo.JUDGES}
        assert all(row["cost_usd"] == models[routes[0]].cost(1000, 200) + models[routes[1]].cost(1000, 200)
                   for row in block)
        assert math.isclose(block[0]["cost_usd"], cost, rel_tol=1e-12)
    # (7 * i) % 60 < p: 43 is 7's inverse mod 60, so 59 fails run 59 * 43 % 60 = 17, and 57 fails runs 51, 34 and 17
    assert [i for i, row in enumerate(rows[120:]) if not row["correct"]] == [17]
    assert [i for i, row in enumerate(rows[60:120]) if not row["correct"]] == [17, 34, 51]
    assert sum(not row["correct"] for row in rows[:60]) == 18


def test_the_runs_count_by_combination_and_the_mixed_one_is_picked(out):
    workflows = load_workflows(out / "workflows.json")
    stats = calibrate_from_results(load_records(out / "workflow-runs.jsonl"), workflows=workflows)
    runs = stats.workflow_runs("demo_review")
    assert {routes: held[:2] for routes, held in runs.items()} == {
        tuple(zip(STEPS, routes)): (passes, 60) for routes, passes, _ in COMBINATIONS}
    # Wilson at 0.95: 42 of 60 under the 0.8 bar, 57 and 59 over it
    assert [round(wilson_lower_bound(p, 60), 4) for _, p, _ in COMBINATIONS] == [0.5749, 0.8630, 0.9114]
    tasks = load_tasks(out / "workflow-tasks.json")
    assert all(task.independent_of_generator for task in tasks.values())
    # v1.750 (row DEMO1): the check reads each route's model and family, so the router holds the demo's registry
    router = Router(Registry.load(out / "models.json"), tasks, stats)
    picked = router.select_workflow(workflows["demo_review"], "cost_effective")
    assert picked.chosen.routes == tuple(zip(STEPS, (NANO, MID))) and picked.chosen.successes == 57
    assert math.isclose(picked.chosen.mean_cost_usd, 0.0042, rel_tol=1e-12)
    reasons = {c.routes: c.reason for c in picked.candidates}
    # one model at the checked and the checking step is `generator`, a rule ahead of `below_bar` (4.8 v1.747); the
    # mixed one, families birch and atlas, is admitted
    assert [reasons[tuple(zip(STEPS, r))] for r in ((NANO, NANO), (NANO, MID), (MID, MID))] == [
        "generator", None, "generator"]
    assert [m.family for m in (router.registry.get(NANO), router.registry.get(MID))] == ["birch", "atlas"]
    blind = router.select_workflow(workflows["demo_review"], "cost_blind")
    assert blind.chosen.routes == tuple(zip(STEPS, (NANO, MID))) and blind.chosen.successes == 57
    # with `checks` taken out every decision is v1.725's
    plain = dataclasses.replace(workflows["demo_review"], checks=())
    picked = router.select_workflow(plain, "cost_effective")
    assert picked.chosen.routes == tuple(zip(STEPS, (NANO, MID)))
    reasons = {c.routes: c.reason for c in picked.candidates}
    assert [reasons[tuple(zip(STEPS, r))] for r in ((NANO, NANO), (NANO, MID), (MID, MID))] == [
        "below_bar", None, None]
    blind = router.select_workflow(plain, "cost_blind")
    assert blind.chosen.routes == tuple(zip(STEPS, (MID, MID))) and blind.chosen.successes == 59
    # on a registry without the demo's models the check reads no model, so nothing is admitted
    with pytest.raises(NoModelClearsBar):
        Router(Registry([]), tasks, stats).select_workflow(workflows["demo_review"], "cost_effective")


def test_the_three_files_are_the_same_for_every_seed(out, tmp_path):
    # review iter-589 nit 5: DESIGN 11 v1.725 says they draw no random number, so seed 8 writes seed 7's bytes for
    # them while the seeded calls differ
    run_demo(tmp_path, seed=8)
    assert {n: (tmp_path / n).read_bytes() for n in NEW} == {n: (out / n).read_bytes() for n in NEW}
    assert (tmp_path / "calls.jsonl").read_bytes() != (out / "calls.jsonl").read_bytes()


def test_every_other_output_keeps_its_bytes(tmp_path):
    folder = tmp_path / "demo"
    summary = run_demo(folder)
    names = sorted(p.name for p in folder.iterdir())
    assert names == sorted(list(V1_534_DEMO_SHA256) + list(NEW))
    assert {n: hashlib.sha256((folder / n).read_bytes()).hexdigest() for n in V1_534_DEMO_SHA256} == V1_534_DEMO_SHA256
    assert sha(summary) == V1_534_SUMMARY_SHA256


@pytest.mark.parametrize("name", NEW)
def test_a_folder_with_a_new_file_and_no_marker_is_refused(tmp_path, name):
    (tmp_path / name).write_text("mine\n", encoding="utf-8")
    with pytest.raises(FileExistsError, match=name):
        run_demo(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == [name]
    assert (tmp_path / name).read_text(encoding="utf-8") == "mine\n"


def test_with_the_marker_each_new_file_is_replaced(tmp_path):
    run_demo(tmp_path)
    for name in NEW:
        (tmp_path / name).write_text("stale\n", encoding="utf-8")
    run_demo(tmp_path)
    assert (tmp_path / "workflows.json").read_text(encoding="utf-8") == WORKFLOWS_JSON
    assert (tmp_path / "workflow-tasks.json").read_text(encoding="utf-8") == TASKS_JSON
    assert len((tmp_path / "workflow-runs.jsonl").read_text(encoding="utf-8").splitlines()) == 180


def test_the_commands_run_on_the_demo_output(out, tmp_path):
    stats = tmp_path / "workflow-stats.json"
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = main(["calibrate", "--results", str(out / "workflow-runs.jsonl"), "--stats", str(stats),
                     "--workflows", str(out / "workflows.json")])
    assert code == 0 and "0.5749" in buffer.getvalue() and "0.8630" in buffer.getvalue()
    argv = ["select-workflow", "demo_review", "--workflows", str(out / "workflows.json"),
            "--tasks", str(out / "workflow-tasks.json"), "--stats", str(stats)]
    # v1.750 (row DEMO1): the packaged registry lacks the demo's models, so the check refuses every combination
    buffer, errors = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(errors):
        code = main(argv)
    assert code == 3 and buffer.getvalue() == ""
    # 4.8 v1.759 (row CHAIN8): no combination is below_bar, so the line names the reason and not the bar
    assert errors.getvalue().startswith("error: no combination of workflow 'demo_review' is admitted "
                                        "(3 weighed: 3 generator_unknown)\n")
    assert errors.getvalue().count("generator_unknown") == 4   # the line and each of the table's three rows
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = main(argv + ["--registry", str(out / "models.json"), "--json"])
    assert code == 0
    chosen = json.loads(buffer.getvalue())["chosen"]
    assert chosen["routes"] == [{"step": "demo_extract", "route": NANO}, {"step": "demo_verify", "route": MID}]
    assert chosen["step_bound_product"] is None


# --- README (5.2 v1.725) -------------------------------------------------------------------------------------------

# restated at v1.726 (row CHAIN1i): the sentence says the example calibrates once and why (tests/test_calibrate_once_docs.py)
LEAD = ("After `model-routing demo --out ./demo-run` these two commands pick a route per step for its `demo_review` "
        "workflow from 60 runs of each of three combinations, calibrating once into a stats file of their own "
        "(`calibrate` adds to `workflow-stats.json`, and a new demo run keeps it, so delete it before a rerun). "
        "`demo/birch-nano` at both steps passes 42 runs, under the 0.8 bar, so `cost_effective` takes it for the first "
        "step with `demo/atlas-mid` for the second, at about half the cost per run of `demo/atlas-mid` at both"
        + CLAUSE_V1_750 + ":")   # v1.750 (row DEMO1): the clause
CALIBRATE = ("$ model-routing calibrate --results demo-run/workflow-runs.jsonl --stats demo-run/workflow-stats.json "
             "--workflows demo-run/workflows.json")
SELECT = ("$ model-routing select-workflow demo_review --workflows demo-run/workflows.json --tasks "
          "demo-run/workflow-tasks.json --stats demo-run/workflow-stats.json" + REGISTRY_V1_750)  # v1.750, row DEMO1


def test_the_stats_file_is_no_demo_output_and_no_earlier_text_names_it(out):
    # review iter-589 nit 4, as tests/test_promote_docs.py does for `paired-stats.json`: the demo writes no
    # `workflow-stats.json`, and before the `calibrate` transcript README names it only in the sentence's rerun note
    text = read("README.md")
    assert text.count(CALIBRATE + "\n") == 1
    before = text.split(CALIBRATE + "\n", 1)[0]
    assert "workflow-stats.json" not in demo.OUTPUTS and not (out / "workflow-stats.json").exists()
    assert "demo-run/workflow-stats.json" not in before
    assert before.count("workflow-stats.json") == LEAD.count("workflow-stats.json") == 1 and before.count(LEAD) == 1


def test_the_quickstart_names_the_three_files():
    text = read("README.md")
    assert text.count("its registry and task as `models.json` and `tasks.json`, and a two-step workflow, its steps' "
                      "tasks and 180 whole runs as `workflows.json`, `workflow-tasks.json` and `workflow-runs.jsonl` "
                      "(used in [Route each step of a workflow](#route-each-step-of-a-workflow)).") == 1


def test_the_sentence_and_the_two_transcripts_come_before_the_executor_paragraph():
    text = read("README.md")
    found = paragraphs(text, WORKFLOWS)   # v1.727 (row DOC55): the example's own section, after the production one
    # v1.752 (row DOC59b): a sentence and its transcript end the section after the paragraph on `checks`
    found = workflow_paragraphs(text)
    at = found.index(LEAD)
    assert found[at - 1].startswith("A `Workflow(id, steps, bar)` from `load_workflows` ")
    # v1.737 (row CHAIN2b): the paragraph on `Executor.call_workflow` follows them and ends the section
    # v1.746 (row CHAIN4d): the paragraph on paired whole runs follows it and ends the section
    # v1.748 (row CHAIN6b): the paragraph on `checks` follows that one and ends the section
    assert found[-3].startswith("`Executor.call_workflow(decision, step_messages)` runs the pick of ")
    assert found[-2].startswith("Before a cheaper combination replaces the pick, give each run its input's ID as ")
    assert found[-1].startswith("A workflows file may name, as `checks`, the earlier step each step checks. ")
    tail = "\n\n".join(found[at + 1:-3])
    calibrate, select = tail.split("\n```\n\n```text\n")
    assert calibrate.startswith("```text\n" + CALIBRATE + "\n") and select.startswith(SELECT + "\n")
    assert select.endswith("\n```") and text.count(CALIBRATE + "\n") == text.count(SELECT + "\n") == 1


def test_the_sentence_states_the_transcripts_numbers():
    text = read("README.md")
    tail = text[text.index(SELECT + "\n"):]
    shown = dict(line.split(":", 1) for line in tail.split("\n")[1:7])
    assert shown["chosen"].strip() == "demo_extract=demo/birch-nano, demo_verify=demo/atlas-mid"
    assert shown["runs"].strip() == "57/60" and shown["cost"].strip() == "$0.004200 per run"
    rows = {line.split()[0] + " " + line.split()[1]: line.split()[2:] for line in tail.split("\n")[10:13]}
    nano = rows["demo_extract=demo/birch-nano, demo_verify=demo/birch-nano"]
    mid = rows["demo_extract=demo/atlas-mid, demo_verify=demo/atlas-mid"]
    mixed = rows["demo_extract=demo/birch-nano, demo_verify=demo/atlas-mid"]
    # v1.750 (row DEMO1): both one-model rows show `generator`, the clause's word, and the mixed one is admitted
    assert nano[-1] == mid[-1] == "generator" and mixed[-1] == "admitted" and mixed[0] == "57/60"
    assert LEAD.endswith(CLAUSE_V1_750 + ":") and LEAD.count("`generator`") == 1
    assert CLAUSE_V1_750 == ("; since `demo_verify` checks `demo_extract`, each combination of one model at both "
                             "steps shows `generator`") and demo.WORKFLOW_CHECKS == (("demo_verify", "demo_extract"),)
    assert SELECT.endswith(" --registry demo-run/models.json") and "models.json" in demo.OUTPUTS
    assert nano[0] == "42/60" and "passes 42 runs, under the 0.8 bar" in LEAD
    # about half: 0.004200 against 0.008000 a run
    assert mid[0] == "59/60" and math.isclose(float(shown["cost"].strip()[1:7]) / float(mid[2]), 0.525)
    assert "at about half the cost per run of `demo/atlas-mid` at both" in LEAD


def test_design_and_changelog_state_v1_725():
    design = read("DESIGN.md")
    eleven = design[design.index("\n## 11. Demo "):design.index("\n## 12. ")]
    assert eleven.count("\n- v1.725 (row CHAIN1h, the last part of row CHAIN1d): `run_demo` also writes ") == 1
    for kept in ("Run `i`, 0 to 59, of a combination with `p` passing runs is correct when `(7 * i) % 60 < p`",
                 "(with 57, all but runs 17, 34 and 51)", "so 0.0004, 0.0042 and 0.008 USD",
                 "0.5749, 0.8630 and 0.9114", "`OUTPUTS` gains `workflows.json`, `workflow-tasks.json` and "
                 "`workflow-runs.jsonl`, in that order"):
        assert eleven.count(kept) == 1, kept
    five2 = design[design.index("\n### 5.2 "):design.index("\n### 5.3 ")]
    assert five2.count("\n- v1.725 README workflow example (row CHAIN1h, ") == 1
    assert "are 2,426 bytes, so the section is 28,746 bytes by the 12.8 measure, 1,254 under" in five2
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. ")]
    assert "`select-workflow` (row CHAIN1h, which v1.725 adds in 5.2 and 11); `Executor.call_workflow`" in four
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.725 (")]
    assert line.startswith("- v1.725 (2026-11-29): spec, code and tests (5.2, 11, row CHAIN1h, ")
    assert len(line.encode("utf-8")) <= 600 and line.isascii()


def test_design_and_changelog_state_v1_750():
    design = read("DESIGN.md")
    eleven = design[design.index("\n## 11. Demo "):design.index("\n## 12. ")]
    [mine] = [x for x in eleven.splitlines() if x.startswith("- v1.750 the demo's workflow names its check (row DEMO1; ")]
    assert eleven.endswith(mine + "\n" + "\n".join(eleven.split(mine + "\n", 1)[1].splitlines()) + "\n")
    for kept in ("`workflows.json` now holds `checks`, `{\"demo_verify\": \"demo_extract\"}`, as the workflow's fourth key, "
                 "after `bar`", "`((\"demo_verify\", \"demo_extract\"),)`",
                 "`Workflow(\"demo_review\", WORKFLOW_STEPS, 0.8, checks=WORKFLOW_CHECKS)`",
                 "so both flavors pick it, `cost_blind` too, where v1.725's picked `demo/atlas-mid` at both",
                 "every combination is `generator_unknown`", "With `checks` taken out every decision is v1.725's",
                 "(tests/test_demo_workflow.py `without_checks`, which checks the file holds v1.750's bytes first)",
                 "  - Not in this version: `promote --workflow` on the demo's own files"):
        assert eleven.count(kept) == 1, kept
    five2 = design[design.index("\n### 5.2 "):design.index("\n### 5.3 ")]
    lines = five2.splitlines()
    [b52] = [x for x in lines if x.startswith("- v1.750 README demo check (row DEMO1; ")]
    assert lines[lines.index(b52) - 1].startswith("- v1.748 README checks (row CHAIN6b, ")
    for kept in ("command gains `--registry demo-run/models.json`", "grow by 33 bytes, to 1,169",
                 "with one clause of 106 bytes, \"" + CLAUSE_V1_750 + "\"", "their 139 bytes",
                 "The section is 4,936 bytes, 64 under its 5,000-byte cap, which stays",
                 "`## Running it in production` (26,724 bytes) keep their bytes"):
        assert b52.count(kept) == 1, kept
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. ")]
    assert four.count("The packaged demo workflow names no check (until v1.750, when its verify step checks its "
                      "extract step, 11 v1.750), so") == 1
    assert int(re.match(r"Status: v1\.(\d+), ", design.splitlines()[2])[1]) >= 750
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.750 (")]
    assert line.startswith("- v1.750 (2026-11-30): spec, code, docs and tests (11, 5.2, row DEMO1). ")
    assert len(line.encode("utf-8")) <= 600 and line.isascii()
    for text in (mine, b52, line):
        assert "\u2014" not in text and "\u2013" not in text
