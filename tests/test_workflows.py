"""DESIGN 4.8 v1.709 (row CHAIN1a): a workflow, the tasks one run calls in order and one bar
for the whole run.

``Workflow(id, steps, bar, min_samples=30, confidence=0.95)`` checks every field at
construction and ``load_workflows(path, tasks=None)`` reads ``{"workflows": [...]}``. Nothing
routes on a workflow in this version (rows CHAIN1b to CHAIN1d). Committed ahead of the code
(v1.709 red commit): the tests of the API read the names through ``model_routing`` at call time,
so each fails on v1.708 instead of the module failing to import, while the source and spec guards
pass before and after it (review iter-572 nit 2). A file that is not JSON is named too (review
iter-572 must-fix 1), and the note's Harvey per-step line names the bar (should-fix 1).
"""

import dataclasses
import inspect
import json
import math
from pathlib import Path

import pytest

import model_routing
from model_routing import Task

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"


def Workflow(*args, **kwargs):
    return model_routing.Workflow(*args, **kwargs)


def load_workflows(*args, **kwargs):
    return model_routing.load_workflows(*args, **kwargs)


def _write(tmp_path, value, name="workflows.json"):
    path = tmp_path / name
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


# ---- the type ---------------------------------------------------------------------------------

def test_defaults_and_stored_types():
    flow = Workflow("draft", ["plan", "write", "check"], 0.8)
    assert flow.id == "draft"
    assert flow.steps == ("plan", "write", "check") and type(flow.steps) is tuple
    assert flow.bar == 0.8 and type(flow.bar) is float
    assert flow.min_samples == 30 and flow.confidence == 0.95
    whole = Workflow("w", ("a", "b"), 1, min_samples=1, confidence=0.9)
    assert whole.bar == 1.0 and type(whole.bar) is float
    assert whole.steps == ("a", "b") and whole.min_samples == 1 and whole.confidence == 0.9
    assert type(Workflow("w", ["a", "b"], 0, confidence=0.5).confidence) is float


class _Float(float):
    """A float subclass, so the stored values' exact ``float`` type is the conversion's (iter-572 nit 1)."""


def test_bar_and_confidence_are_stored_as_exact_floats():
    flow = Workflow("w", ["a", "b"], _Float(0.8), confidence=_Float(0.9))
    assert type(flow.bar) is float and flow.bar == 0.8
    assert type(flow.confidence) is float and flow.confidence == 0.9


def test_the_fields_in_order():
    names = [f.name for f in dataclasses.fields(model_routing.Workflow)]
    assert names == ["id", "steps", "bar", "min_samples", "confidence", "checks"]  # v1.747 (row CHAIN6a) adds checks
    assert Workflow("w", ["a", "b"], 0.5, 7, 0.9) == Workflow("w", ("a", "b"), 0.5, min_samples=7,
                                                             confidence=0.9)


def test_frozen_and_hashable():
    flow = Workflow("w", ["a", "b"], 0.5)
    with pytest.raises(dataclasses.FrozenInstanceError):
        flow.bar = 0.9
    assert hash(flow) == hash(Workflow("w", ("a", "b"), 0.5))
    assert {flow: 1}[Workflow("w", ["a", "b"], 0.5)] == 1


BAD = {
    "empty id": (dict(id=""), "''"),
    "id None": (dict(id=None), "None"),
    "id int": (dict(id=3), "3"),
    "id with @": (dict(id="w@1"), "'w@1'"),
    "steps str": (dict(steps="ab"), "'w'"),
    "steps set": (dict(steps={"a", "b"}), "'w'"),
    "steps None": (dict(steps=None), "'w'"),
    "steps empty": (dict(steps=[]), "'w'"),
    "one step": (dict(steps=["a"]), "'w'"),
    "a step twice": (dict(steps=["a", "b", "a"]), "'w'"),
    "an empty step": (dict(steps=["a", ""]), "'w'"),
    "a step not str": (dict(steps=["a", 3]), "'w'"),
    "a step None": (dict(steps=("a", None)), "'w'"),
    "bar bool": (dict(bar=True), "'w'"),
    "bar str": (dict(bar="0.8"), "'w'"),
    "bar None": (dict(bar=None), "'w'"),
    "bar below 0": (dict(bar=-0.1), "'w'"),
    "bar above 1": (dict(bar=1.5), "'w'"),
    "bar nan": (dict(bar=math.nan), "'w'"),
    "bar inf": (dict(bar=math.inf), "'w'"),
    "bar huge int": (dict(bar=10 ** 400), "'w'"),
    "min_samples 0": (dict(min_samples=0), "'w'"),
    "min_samples bool": (dict(min_samples=True), "'w'"),
    "min_samples float": (dict(min_samples=30.0), "'w'"),
    "min_samples str": (dict(min_samples="30"), "'w'"),
    "confidence 0": (dict(confidence=0), "'w'"),
    "confidence 1": (dict(confidence=1), "'w'"),
    "confidence bool": (dict(confidence=True), "'w'"),
    "confidence above 1": (dict(confidence=1.2), "'w'"),
    "confidence nan": (dict(confidence=math.nan), "'w'"),
    "confidence str": (dict(confidence="0.9"), "'w'"),
}


@pytest.mark.parametrize("name", sorted(BAD))
def test_an_invalid_field_raises_value_error_naming_the_workflow(name):
    change, shown = BAD[name]
    values = dict(id="w", steps=["a", "b"], bar=0.8)
    values.update(change)
    with pytest.raises(ValueError) as caught:
        Workflow(**values)
    assert f"workflow {shown}" in str(caught.value)


# ---- the file ---------------------------------------------------------------------------------

def test_load_reads_every_row_in_file_order(tmp_path):
    path = _write(tmp_path, {"workflows": [
        {"id": "review", "steps": ["extract", "summarize", "check"], "bar": 0.7},
        {"id": "answer", "steps": ["retrieve", "answer"], "bar": 0.9, "min_samples": 50,
         "confidence": 0.9},
    ]})
    flows = load_workflows(path)
    assert list(flows) == ["review", "answer"]
    assert flows["review"] == Workflow("review", ("extract", "summarize", "check"), 0.7)
    assert flows["answer"] == Workflow("answer", ("retrieve", "answer"), 0.9, 50, 0.9)
    assert type(flows["review"].steps) is tuple
    assert load_workflows(str(path)) == flows
    assert load_workflows(_write(tmp_path, {"workflows": []}, "none.json")) == {}


BAD_FILES = {
    "a list": [],
    "no workflows key": {"tasks": []},
    "workflows not a list": {"workflows": {"id": "w"}},
    "a row not an object": {"workflows": [["w", ["a", "b"], 0.8]]},
    "no id": {"workflows": [{"steps": ["a", "b"], "bar": 0.8}]},
    "no steps": {"workflows": [{"id": "w", "bar": 0.8}]},
    "no bar": {"workflows": [{"id": "w", "steps": ["a", "b"]}]},
    "an unknown key": {"workflows": [{"id": "w", "steps": ["a", "b"], "bar": 0.8, "timeout_s": 5}]},
    "a refused row": {"workflows": [{"id": "w", "steps": ["a", "b"], "bar": 2}]},
    "steps a string": {"workflows": [{"id": "w", "steps": "ab", "bar": 0.8}]},
    "a repeated id": {"workflows": [{"id": "w", "steps": ["a", "b"], "bar": 0.8},
                                    {"id": "w", "steps": ["c", "d"], "bar": 0.5}]},
}


@pytest.mark.parametrize("name", sorted(BAD_FILES))
def test_a_bad_file_raises_value_error_naming_the_file(tmp_path, name):
    path = _write(tmp_path, BAD_FILES[name])
    with pytest.raises(ValueError) as caught:
        load_workflows(path)
    assert str(path) in str(caught.value)


@pytest.mark.parametrize("text", ["{", "", "{\"workflows\": [}", "not json"])
def test_a_file_that_is_not_json_raises_value_error_naming_the_file(tmp_path, text):
    path = tmp_path / "broken.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        load_workflows(path)
    assert str(path) in str(caught.value) and "not JSON" in str(caught.value)


def test_a_repeated_id_is_named(tmp_path):
    path = _write(tmp_path, BAD_FILES["a repeated id"])
    with pytest.raises(ValueError, match="duplicate workflow 'w'"):
        load_workflows(path)


TASKS = {name: Task(name, bar=0.8) for name in ("extract", "summarize", "check")}


def test_with_tasks_each_step_must_be_a_task(tmp_path):
    good = {"id": "review", "steps": ["extract", "summarize", "check"], "bar": 0.7}
    bad = {"id": "loose", "steps": ["extract", "translate"], "bar": 0.7}
    assert list(load_workflows(_write(tmp_path, {"workflows": [good]}, "good.json"), TASKS)) == ["review"]
    path = _write(tmp_path, {"workflows": [good, bad]})
    with pytest.raises(ValueError) as caught:
        load_workflows(path, tasks=TASKS)
    message = str(caught.value)
    assert str(path) in message and "'loose'" in message and "'translate'" in message
    assert list(load_workflows(path)) == ["review", "loose"]  # tasks None checks no step
    assert list(load_workflows(path, None)) == ["review", "loose"]


# ---- the API and the spec ---------------------------------------------------------------------

def test_exported_after_consensus_labels():
    names = model_routing.__all__
    assert names[names.index("consensus_labels") + 1:names.index("consensus_labels") + 3] == [
        "Workflow", "load_workflows"]
    assert model_routing.Workflow is model_routing.tasks.Workflow
    assert model_routing.load_workflows is model_routing.tasks.load_workflows


def test_no_routing_path_reads_a_workflow_in_this_version():
    """DESIGN 4.8 v1.709: no Router, Executor, select path or CLI command reads a workflow, so every
    decision keeps its v1.708 bytes; rows CHAIN1b to CHAIN1d change this test when one does. From
    v1.710 (row CHAIN1b) stats.py reads one, to check a run line and admit a combination, and from
    v1.711 (row CHAIN1c) router.py reads both, in `select_workflow`, and from v1.721 (row CHAIN1e) cli.py
    reads a workflow, for `select-workflow`, but never a combination itself; still no other module does.
    From v1.723 (row CHAIN1f) cli.py reads combinations in `calibrate` alone, to print those of the stats
    file it writes, so `select-workflow` and `_shown_products` still read neither name and cli.py never
    `workflow_candidates`. From v1.732 (row CHAIN2) executor.py reads a `WorkflowDecision`, in `call_workflow`,
    and still never a combination itself. From v1.743 (row CHAIN4a) promotion.py reads a `Workflow`, in
    `pair_workflow_outcomes`, to check run lines as stats.py does, and never a combination's counts. From
    v1.745 (row CHAIN4b, review iter-615 must-fix 1) cli.py reads `workflow_candidates` in `_promote_workflow`
    alone, for the challenger's admission, so `select-workflow` and `_shown_products` still read neither name."""
    package = ROOT / "model_routing"
    readers = sorted(p.name for p in package.glob("*.py")
                     if p.name not in ("__init__.py", "tasks.py")
                     and ("Workflow" in p.read_text(encoding="utf-8")
                          or "load_workflows" in p.read_text(encoding="utf-8")))
    assert readers == ["cli.py", "executor.py", "promotion.py", "router.py", "stats.py"]
    combination_readers = sorted(p.name for p in package.glob("*.py")
                                 if p.name not in ("__init__.py", "stats.py")
                                 and ("workflow_candidates" in p.read_text(encoding="utf-8")
                                      or "workflow_runs" in p.read_text(encoding="utf-8")))
    assert combination_readers == ["cli.py", "router.py"]
    from model_routing import cli
    for function in (cli._cmd_select_workflow, cli._shown_products):
        source = inspect.getsource(function)
        assert "workflow_runs" not in source and "workflow_candidates" not in source
    promote = inspect.getsource(cli._promote_workflow)
    assert "workflow_candidates(workflow, stats)" in promote and "workflow_runs(" in promote  # the RESULTS means
    rest = (package / "cli.py").read_text(encoding="utf-8").replace(promote, "")
    assert [line.strip() for line in rest.splitlines() if "workflow_candidates" in line] == [
        "items_needed, wilson_lower_bound, workflow_candidates)"]  # the import line alone
    assert "workflow_runs" in inspect.getsource(cli._combination_table)   # calibrate's second table


HARVEY_STEP_LINE = (
    "- In this library: each task has its own bar, and the router takes the cheapest model whose Wilson lower "
    "bound clears it. From v1.709 a `Workflow` states one bar for a chain of steps (`load_workflows` reads "
    "them), from v1.710 `workflow_candidates` admits a combination of step routes on its own whole-run "
    "outcomes against that bar, and from v1.711 `Router.select_workflow` picks an admitted one, the cheapest "
    "under `cost_effective` and the best under `cost_blind`, so a step may run a stronger model than its own "
    "bar asks for, since three steps that each pass 0.8 of the time pass about 0.51 together. From v1.721 "
    "`model-routing select-workflow` prints that pick from the command line, and from v1.723 `calibrate "
    "--workflows` writes the stats of a caller's whole runs, so neither needs code. From v1.732 "
    "`Executor.call_workflow` runs a picked combination, each step on its model route, and builds the run line "
    "that `calibrate` counts, a run that failed at a step counting as a failed run. From v1.734 a step's "
    "route may also be a cascade or a procedure, run as `Executor.call` runs one, and from v1.735 a step whose "
    "route fails falls back along its own task's ranked route, the run line naming the route that answered. "
    "From v1.737 the README says how to run a pick with `Executor.call_workflow`. From v1.739 "
    "`Router.select_workflow` takes the policy and exclusions `select` takes, from v1.740 `select-workflow` "
    "takes them as `--policy` and `--exclude`, and from v1.741, given `procedures`, a procedure step is "
    "screened by its named model, so a pick obeys a tenant's rules as `select` does. From v1.742 "
    "`Executor.call_workflow` takes them too, so a step whose route fails falls back only onto routes they "
    "allow. From v1.743 `pair_workflow_outcomes` reads two combinations' outcomes on the items both ran, for "
    "`paired_promotion`, so a challenger combination is checked against the pick on paired whole runs, and from "
    "v1.745 `model-routing promote --workflow` runs that check from the command line. "
    "From v1.747 a workflow names the earlier step each step checks, and `Router.select_workflow` refuses a "
    "combination whose checking route shares a model or family with the checked route, and from v1.748 "
    "`Executor.call_workflow`, given the workflow, keeps a checking step's fallbacks off the model that answered "
    "the step it checks and its family.")
# v1.732 (row CHAIN2), v1.734 (row CHAIN2a), v1.735 (row CHAIN2c), v1.737 (row CHAIN2b), v1.738 (row DOC57),
# v1.741 (row CHAIN3c), v1.742 (row CHAIN5), v1.743 (row CHAIN4a)


def test_the_note_names_what_the_library_does_for_a_workflow():
    """DESIGN 4.8 v1.709 (review iter-572 should-fix 1): the Harvey per-step line names the shipped bar,
    and from v1.711 the admission and the pick, never calling a shipped change planned."""
    note = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    section = note[note.index("### No single best model: route per task and per step\n"):]
    section = section[:section.index("\n### ")]
    [line] = [x for x in section.splitlines() if x.startswith("- In this library: ")]
    assert line == HARVEY_STEP_LINE
    assert "It sets no bar for a chain of steps" not in note
    assert "nothing routes on one yet" not in note and "it routes per task today" not in note


def test_design_and_changelog_state_v1_709():
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count("\n### 4.8 Workflows (`tasks.py`, v1.709, row CHAIN1a)\n") == 1
    section = design[design.index("### 4.8 "):design.index("## 5. ")]
    assert "- `@dataclass(frozen=True) class Workflow`: `Workflow(id, steps, bar, min_samples=30, " \
           "confidence=0.95)`." in section
    assert "- `load_workflows(path, tasks=None) -> dict[str, Workflow]` reads " in section
    assert "- `model_routing.__all__` gains `Workflow` and `load_workflows`, after `consensus_labels`.\n" in section
    assert "  tasks.py        Task, Cascade (v1.535), load_tasks, Workflow, load_workflows (v1.709, 4.8)\n" in design
    changelog = CHANGELOG.read_text(encoding="utf-8")
    assert changelog.count("\n- v1.709 (2026-11-28): spec, code and tests (3, 4.8, row CHAIN1a).") == 1
