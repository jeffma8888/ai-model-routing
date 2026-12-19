"""DESIGN 5.2 v1.724 (row CHAIN1g, the third part of row CHAIN1d): a workflow's whole-run bar in README
`## Running it in production`, and `## Layout`'s `tasks.py` entry.

No code changes. The section ends with one paragraph of at most 600 bytes, right after the one on following
delegation advice (v1.690), on a `Workflow` (4.8 v1.709), `calibrate --workflows FILE` (10 v1.723) and
`select-workflow` (10 v1.721), with one pointer to DESIGN.md and a link to the Harvey lesson on routing per step.
Each claim is checked here on the library and the command line beside the words that state it, on a two-step
workflow of two packaged example tasks with four runs of one combination, all passing. The bytes are
tests/test_readme_trim.py's v1.724 entries, and every README transcript keeps its bytes (gates.py): no command
writes a workflows file where the transcripts run, so a transcript is row CHAIN1h's. From v1.725 (DESIGN 11, row
CHAIN1h) the demo writes one, and two transcripts follow the paragraph (tests/test_demo_workflow.py).
"""

import argparse
import contextlib
import dataclasses
import io
import json
import re
from datetime import date
from pathlib import Path

from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, link_problems, paragraphs, size
from test_readme_trim import WORKFLOWS, WORKFLOWS_CAP, ends_with_the_prices_check

from model_routing import Executor, Stats, Workflow, load_workflows
from model_routing.cli import _build_parser, main

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 11, 29)
FOLLOW_LEAD = "An agent's hand-offs can be checked against the advice: "
LESSON = "No single best model: route per task and per step"
ANCHOR = "research/production-lessons.md#no-single-best-model-route-per-task-and-per-step"
PARAGRAPH = (
    "A `Workflow(id, steps, bar)` from `load_workflows` holds a chain of steps to one bar per run. "
    "`calibrate --workflows FILE` counts each results line holding a `workflow` as one run; "
    "`select-workflow WORKFLOW --workflows FILE` picks a combination of step routes admitted on its own runs, "
    "or exits 3, a missing `--stats` file weighing none. "
    "Your harness writes each run line, and `--policy FILE` and `--exclude MODEL` screen each step route "
    "(`DESIGN.md` 4.8 and 10). "
    f"For Harvey [three steps at 80% pass about half]({ANCHOR}).")
LAYOUT_LINE = ("  tasks.py      task definitions (bar, min_samples, isolation, fallbacks) and workflows "
               "(Workflow, load_workflows)\n")
STEPS = ["support_ticket_triage", "invoice_field_extraction"]   # two tasks of the packaged example file
ROUTES = [{"step": STEPS[0], "route": "v/cheap"}, {"step": STEPS[1], "route": "v/strong"}]


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def says(words):
    assert words in PARAGRAPH, words


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=TODAY)
    return code, out.getvalue(), err.getvalue()


def files(tmp_path, runs=4):
    workflows = tmp_path / "workflows.json"
    workflows.write_text(json.dumps({"workflows": [{"id": "triage", "steps": STEPS, "bar": 0.3, "min_samples": 3}]}),
                         encoding="utf-8")
    results = tmp_path / "runs.jsonl"
    results.write_text("".join(json.dumps({"workflow": "triage", "routes": ROUTES, "correct": True, "cost_usd": 0.25})
                               + "\n" for _ in range(runs)), encoding="utf-8")
    return workflows, results, tmp_path / "stats.json"


def subparser(name):
    for action in _build_parser()._actions:
        if isinstance(action, argparse._SubParsersAction):
            return action.choices[name]
    raise AssertionError("cli.py defines no subcommands")


def test_the_paragraph_opens_its_section_after_the_one_on_delegation_advice_inside_the_caps():
    text = read("README.md")
    # v1.727 (row DOC55): the paragraph and the demo's example after it move byte for byte to a section of their own
    # right after `## Running it in production`, whose last paragraph was still the one on delegation advice, and
    # from v1.731 (row PRICE1d) is the sentence on `prices --check` and its transcript, right after that one
    found = paragraphs(text, WORKFLOWS)
    assert text.count(PARAGRAPH) == 1 and found.count(PARAGRAPH) == 1 and found[0] == PARAGRAPH
    assert ends_with_the_prices_check(paragraphs(text, PRODUCTION))
    assert text.count("\n\n" + WORKFLOWS + "\n\n" + PARAGRAPH + "\n\n") == 1
    # from v1.739 (row CHAIN3a) its clause is restated, 2 bytes shorter, and from v1.740 (row CHAIN3b) again in
    # as many bytes
    assert len(PARAGRAPH.encode("utf-8")) == 593 == 595 - 2 <= 600
    assert size(text, PRODUCTION) <= PRODUCTION_CAP and PRODUCTION_CAP_V1_629 == 30_000 and size(text, WORKFLOWS) <= WORKFLOWS_CAP == 9_000  # 5,000 until v1.752
    assert PARAGRAPH.isascii() and "```" not in PARAGRAPH and "v1." not in PARAGRAPH
    assert link_problems(text) == []


def test_a_workflow_is_its_first_three_fields_and_load_workflows_reads_one(tmp_path):
    says("A `Workflow(id, steps, bar)` from `load_workflows` holds a chain of steps to one bar per run.")
    assert [f.name for f in dataclasses.fields(Workflow)][:3] == ["id", "steps", "bar"]
    workflows, _, _ = files(tmp_path)
    [(key, workflow)] = load_workflows(workflows).items()
    assert key == workflow.id == "triage" and workflow.steps == tuple(STEPS) and workflow.bar == 0.3


def test_calibrate_counts_each_line_holding_a_workflow_as_one_run(tmp_path):
    says("`calibrate --workflows FILE` counts each results line holding a `workflow` as one run;")
    workflows, results, stats = files(tmp_path)
    code, _, err = run(["calibrate", "--results", str(results), "--stats", str(stats), "--workflows", str(workflows)])
    assert (code, err) == (0, "")
    saved = Stats.load(stats)
    # four lines, four runs of the one combination, and no trial on either step's own task key
    assert saved.workflow_runs("triage") == {((STEPS[0], "v/cheap"), (STEPS[1], "v/strong")): (4, 4, 1.0)}
    assert list(saved.items()) == []


def test_select_workflow_picks_a_combination_admitted_on_its_own_runs(tmp_path):
    says("`select-workflow WORKFLOW --workflows FILE` picks a combination of step routes admitted on its own runs,")
    workflows, results, stats = files(tmp_path)
    assert run(["calibrate", "--results", str(results), "--stats", str(stats), "--workflows", str(workflows)])[0] == 0
    code, out, err = run(["select-workflow", "triage", "--workflows", str(workflows), "--stats", str(stats), "--json"])
    assert (code, err) == (0, "")
    chosen = json.loads(out)["chosen"]
    assert chosen["routes"] == ROUTES and (chosen["successes"], chosen["trials"]) == (4, 4)
    assert chosen["admitted"] is True and chosen["reason"] is None


def test_it_exits_3_and_a_missing_stats_file_weighs_none(tmp_path):
    says("or exits 3, a missing `--stats` file weighing none.")
    workflows, results, stats = files(tmp_path, runs=1)
    assert run(["calibrate", "--results", str(results), "--stats", str(stats), "--workflows", str(workflows)])[0] == 0
    # one run is short of min_samples 3, so none is admitted
    code, out, err = run(["select-workflow", "triage", "--workflows", str(workflows), "--stats", str(stats)])
    # 4.8 v1.759 (row CHAIN8): with none below_bar the line names the reason and its count
    assert (code, out) == (3, "") and "(1 weighed: 1 insufficient_samples)" in err.splitlines()[0]
    # a mistyped path reads as empty stats: no combination, and a table of its header alone (review iter-585 nit 1)
    code, out, err = run(["select-workflow", "triage", "--workflows", str(workflows),
                          "--stats", str(tmp_path / "stats.jsno")])
    assert (code, out) == (3, "")
    assert err.splitlines()[0] == "error: no combination of workflow 'triage' clears its bar 0.3 (0 weighed)"
    assert len(err.splitlines()) == 3 and err.splitlines()[1].startswith("routes ")


def test_the_harness_writes_each_run_line_and_the_options_screen_a_combination():
    # from v1.739 (row CHAIN3a) `Router.select_workflow` takes `policy` and `exclude_models`, and from v1.740
    # (row CHAIN3b) the command passes them
    says("Your harness writes each run line, and `--policy FILE` and `--exclude MODEL` screen each step route")
    assert "no policy, region, exclusion or registry screens a combination" not in read("README.md")
    assert "only `Router.select_workflow` screens by policy or exclusion" not in read("README.md")
    # from v1.732 (row CHAIN2) `call_workflow` runs a combination and builds its run line, which the harness
    # still writes; it is the one executor method on workflows
    assert [name for name in dir(Executor) if "workflow" in name] == ["call_workflow"]
    options = {o for action in subparser("select-workflow")._actions for o in action.option_strings}
    assert options & {"--policy", "--region", "--exclude", "--registry"} == {"--policy", "--exclude", "--registry"}
    assert "--registry" in {o for action in subparser("select")._actions for o in action.option_strings}
    help_text = " ".join(subparser("select-workflow").format_help().split())
    assert ("given --policy or --exclude, a combination with a step route they bar is weighed but not "
            "admitted") in help_text


def test_the_options_are_the_parser_s_and_the_pointer_is_to_both_sections():
    for name, option in (("calibrate", "--workflows"), ("select-workflow", "--workflows"),
                         ("select-workflow", "--stats")):
        [action] = [a for a in subparser(name)._actions if option in a.option_strings]
        if option == "--workflows":
            assert action.metavar == "FILE", (name, option)
    assert [a.dest for a in subparser("select-workflow")._actions if not a.option_strings] == ["workflow"]
    says("(`DESIGN.md` 4.8 and 10).")
    design = read("DESIGN.md")
    assert "\n### 4.8 Workflows " in design and "\n## 10. CLI " in design


def test_the_link_is_the_lesson_that_holds_harvey_s_per_step_finding():
    says("For Harvey [three steps at 80% pass about half]")
    assert PARAGRAPH.count("](") == 1 and PARAGRAPH.endswith(f"]({ANCHOR}).")
    note = read("research/production-lessons.md")
    lesson = note.split(f"\n### {LESSON}\n", 1)[1].split("\n### ", 1)[0]
    [result] = [line for line in lesson.splitlines() if line.startswith("- Result: ")]
    assert ("Even on a relatively straightforward three-step process, completing 80% of the work at each step means "
            "only completing about half of the overall work.") in result
    # the paragraph quotes no source, so the note alone holds the quote
    assert '"' not in PARAGRAPH


def test_layout_names_the_workflow_names_on_the_tasks_line():
    assert read("README.md").count(LAYOUT_LINE) == 1
    import model_routing.tasks as tasks
    assert tasks.Workflow is Workflow and tasks.load_workflows is load_workflows


def test_design_and_changelog_state_v1_724():
    design = read("DESIGN.md")
    status = re.match(r"Status: v1\.(\d+), ", design.splitlines()[2])
    assert status and int(status.group(1)) >= 724
    five = design[design.index("\n### 5.2 "):design.index("\n### 5.3 ")]
    assert five.count("\n- v1.724 README workflows (row CHAIN1g, the third part of row CHAIN1d; ") == 1
    assert "The new paragraph is 595 bytes, the thirteenth entry of tests/test_readme_trim.py's `LATER`" in five
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. ")]
    # review iter-587 nit 1
    assert "and so does the `calibrate` command (10), which passes none (until v1.723's `--workflows`)." in four
    assert "(row CHAIN1g, which v1.724 adds in 5.2); a README transcript of `calibrate --workflows` and " in four
    changelog = read("CHANGELOG.md").splitlines()
    [line] = [x for x in changelog if x.startswith("- v1.724 (")]
    assert line.startswith("- v1.724 (2026-11-29): docs and tests (4.8, 5.2, row CHAIN1g, ")
