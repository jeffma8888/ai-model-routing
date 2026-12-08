"""DESIGN 4.8 v1.759 (row CHAIN8): with none admitted, `Router.select_workflow` keeps v1.711's message, which names
the workflow's bar, only when a weighed combination is `below_bar` or none is weighed. Otherwise the message names
each reason with its count, the most first and equal counts in name order, so the demo under
`--exclude demo/birch-nano` says what refused its three combinations instead of naming a bar that refused none.
`select-workflow` prints it after `error: ` (10 v1.721); README's v1.752 transcript is checked in
tests/test_select_workflow_exclude_docs.py.
"""

import contextlib
import dataclasses
import io
from pathlib import Path

import pytest

from model_routing import (DATA_DIR, NoModelClearsBar, Registry, Router, Stats, calibrate_from_results, load_records,
                           load_tasks, load_workflows, run_demo)
from model_routing.cli import main
from model_routing import router as router_module
from model_routing.stats import workflow_candidates

ROOT = Path(__file__).resolve().parents[1]
NANO, MID = "demo/birch-nano", "demo/atlas-mid"
STEPS = ("demo_extract", "demo_verify")
ATLAS_ATLAS, NANO_ATLAS, NANO_NANO = (tuple(zip(STEPS, pair)) for pair in ((MID, MID), (NANO, MID), (NANO, NANO)))
EXCLUDED = "no combination of workflow 'demo_review' is admitted (3 weighed: 2 excluded_model, 1 generator)"


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    workflows = load_workflows(out / "workflows.json")
    stats = calibrate_from_results(load_records(out / "workflow-runs.jsonl"), workflows=workflows)
    return out, workflows["demo_review"], stats


def refused(demo, workflow=None, registry=None, stats=None, **rules):
    out, review, demo_stats = demo
    router = Router(Registry.load(registry or out / "models.json"), load_tasks(out / "workflow-tasks.json"),
                    demo_stats if stats is None else stats)
    with pytest.raises(NoModelClearsBar) as caught:
        router.select_workflow(workflow or review, "cost_effective", **rules)
    return str(caught.value), {c.routes: c.reason for c in caught.value.candidates}


# ---- the new message: no combination below the bar ------------------------------------------------------------------

def test_the_demo_under_the_exclusion_names_two_excluded_model_and_one_generator(demo):
    message, reasons = refused(demo, exclude_models=[NANO])
    assert message == EXCLUDED
    assert reasons == {ATLAS_ATLAS: "generator", NANO_ATLAS: "excluded_model", NANO_NANO: "excluded_model"}
    assert "bar" not in message and "0.8" not in message


def test_each_exclusion_and_the_packaged_registry_give_their_own_counts(demo):
    # excluding demo/atlas-mid bars both combinations with it; the one-model combination left is the check's
    message, reasons = refused(demo, exclude_models=[MID])
    assert message == EXCLUDED and reasons[NANO_NANO] == "generator"
    message, _ = refused(demo, exclude_models=[NANO, MID])
    assert message == "no combination of workflow 'demo_review' is admitted (3 weighed: 3 excluded_model)"
    # the packaged registry lacks the demo's models, so the check cannot read any route (4.8 v1.747)
    message, reasons = refused(demo, registry=DATA_DIR / "models.json")
    assert message == "no combination of workflow 'demo_review' is admitted (3 weighed: 3 generator_unknown)"
    assert set(reasons.values()) == {"generator_unknown"}


def test_insufficient_samples_is_a_reason_named_with_its_count(demo):
    _, review, _ = demo
    short = dataclasses.replace(review, min_samples=61)   # each combination has 60 runs
    message, reasons = refused(demo, workflow=short)
    assert message == "no combination of workflow 'demo_review' is admitted (3 weighed: 2 generator, 1 insufficient_samples)"
    assert reasons[NANO_ATLAS] == "insufficient_samples"


# ---- v1.711's message kept ------------------------------------------------------------------------------------------

def test_a_below_bar_combination_among_refused_ones_keeps_the_bar(demo):
    _, review, _ = demo
    high = dataclasses.replace(review, bar=0.95)   # the mixed combination's bound, 0.863, is under it
    message, reasons = refused(demo, workflow=high)
    assert message == "no combination of workflow 'demo_review' clears its bar 0.95 (3 weighed)"
    assert reasons == {ATLAS_ATLAS: "generator", NANO_ATLAS: "below_bar", NANO_NANO: "generator"}
    message, reasons = refused(demo, workflow=dataclasses.replace(high, checks=()))
    assert message == "no combination of workflow 'demo_review' clears its bar 0.95 (3 weighed)"
    assert set(reasons.values()) == {"below_bar"}


def test_none_weighed_keeps_the_bar(demo):
    message, reasons = refused(demo, stats=Stats(), exclude_models=[NANO])
    assert (message, reasons) == ("no combination of workflow 'demo_review' clears its bar 0.8 (0 weighed)", {})


# ---- the order of the counts ----------------------------------------------------------------------------------------

def test_the_most_first_then_equal_counts_in_name_order(demo):
    _, review, stats = demo
    three = tuple(workflow_candidates(review, stats))
    _workflow_refusal = router_module._workflow_refusal   # 4.8 v1.759's message, read at run time
    as_ = lambda *names: tuple(dataclasses.replace(c, admitted=False, reason=r) for c, r in zip(three, names))
    head = "no combination of workflow 'demo_review' is admitted "
    assert _workflow_refusal(review, as_("zdr_required", "generator", "excluded_model")) == \
        head + "(3 weighed: 1 excluded_model, 1 generator, 1 zdr_required)"
    assert _workflow_refusal(review, as_("zdr_required", "generator", "zdr_required")) == \
        head + "(3 weighed: 2 zdr_required, 1 generator)"
    assert _workflow_refusal(review, as_("steps_changed", "generator")) == \
        head + "(2 weighed: 1 generator, 1 steps_changed)"
    assert _workflow_refusal(review, as_("generator", "below_bar", "zdr_required")) == \
        "no combination of workflow 'demo_review' clears its bar 0.8 (3 weighed)"
    assert _workflow_refusal(review, ()) == "no combination of workflow 'demo_review' clears its bar 0.8 (0 weighed)"


# ---- the command ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("more", [[], ["--json"]])
def test_select_workflow_prints_the_new_line_then_the_table_and_exits_3(demo, tmp_path, more):
    out, _, stats = demo
    stats.save(tmp_path / "workflow-stats.json")
    argv = ["select-workflow", "demo_review", "--workflows", str(out / "workflows.json"), "--tasks",
            str(out / "workflow-tasks.json"), "--stats", str(tmp_path / "workflow-stats.json"), "--registry",
            str(out / "models.json"), "--exclude", NANO, *more]
    buffer, errors = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(errors):
        code = main(argv)
    lines = errors.getvalue().splitlines()
    assert (code, buffer.getvalue()) == (3, "")
    assert lines[0] == "error: " + EXCLUDED and lines[1].startswith("routes ") and len(lines) == 6


def test_the_spec_states_v1_759():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    [mine] = [line for line in design.splitlines() if line.startswith("- v1.759 the refusal names what refused (row CHAIN8")]
    for words in ("only when at least one weighed combination's reason is `below_bar` or none was weighed",
                  "the most first and equal counts in name order",
                  "`no combination of workflow W is admitted (N weighed: C1 R1, C2 R2, ...)`",
                  "`no combination of workflow 'demo_review' is admitted (3 weighed: 2 excluded_model, 1 generator)`"):
        assert mine.count(words) == 1, words
    assert design.count("  - who shows it: `select-workflow` prints `error: ` and the message on stderr") == 1
    assert design.count("never call `select_workflow`, so they do not share the wording") == 1
    assert design.index(mine) < design.index("## 5. Routing (`router.py`)")
    [readme] = [line for line in design.splitlines() if line.startswith("- v1.759 README refusal line (row CHAIN8")]
    assert "the section keeps its 8,518 bytes of its 9,000" in readme
    assert design.index("### 5.2 ") < design.index(readme) < design.index("## 6. ")
    status = design.splitlines()[2]
    # from v1.760 (row CHAIN9) its clause came second, right after v1.760's, and at v1.763 (row DEL4) it ended the
    # line; from v1.764 (row T65) it is in CHANGELOG.md alone
    assert "; v1.759, " not in status and "(row CHAIN8)" not in status
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    assert changelog[-108].startswith("- v1.759 (2026-12-01): spec, code, docs and tests (4.8, 5.2, row CHAIN8). ")
    for text in (mine, readme, status, changelog[-108]):
        assert text.isascii() and "\u2014" not in text and "\u2013" not in text
