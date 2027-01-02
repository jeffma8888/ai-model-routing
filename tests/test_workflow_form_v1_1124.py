"""DESIGN 4.8 v1.1124 (row WF1, SCOUT iter 1100 probe; 4.8 v1.709, 4.2 v1.1106, 8.2 v1.1110, 4.8 v1.1102): a
`Workflow`'s `id` and each step are in a task name's form, a `str` whose type is `str` itself with no white space at
either end, refused when the workflow is built and when `load_workflows` reads it, and `load_workflows`'s `tasks` is
None or a mapping of `str` to `Task` keyed by each task's name, read once by `items()` and checked before the file is
read, so a `str` or a list given as `tasks` no longer passes a step by a substring or by name alone. Committed ahead of
the code (v1.1124 red commit).
"""

import contextlib
import inspect
import io
import json
from collections.abc import Mapping
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats, Task, Workflow, load_workflows
from model_routing import tasks as tasks_module
from model_routing.cli import main
from model_routing.demo import run_demo
from model_routing.tasks import load_tasks

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
IDW = "id must be a non-empty string without '@'"
PADW = " and with no white space at either end"
STW = "each step must be a non-empty string"
NOWS = " with no white space at either end"
TM = "tasks must be None or a mapping of str to Task, got "
MARK = "restated at v1.1124, row WF1"
TASKS = {"judge": Task("judge", bar=0.7), "extract": Task("extract", bar=0.7)}


class Name(str):
    pass


class BadRepr(str):
    def __repr__(self):
        raise RuntimeError("no repr")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def refused(**change):
    values = dict(id="w", steps=["judge", "extract"], bar=0.7)
    values.update(change)
    with pytest.raises(ValueError) as caught:
        Workflow(**values)
    return str(caught.value)


def write(tmp_path, steps=("judge", "extract"), wid="w", name="workflows.json"):
    path = tmp_path / name
    path.write_text(json.dumps({"workflows": [{"id": wid, "steps": list(steps), "bar": 0.7}]}), encoding="utf-8")
    return path


# --- the id ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("wid", [" w", "w ", " w ", "\tw", "w\n", "\u00a0w"])
def test_a_padded_id_is_refused_in_its_words(wid):
    assert refused(id=wid) == f"workflow {wid!r}: {IDW}{PADW}"


def test_a_str_subclass_id_is_refused_by_its_type():
    assert refused(id=Name("w")) == f"workflow 'w' of type Name: {IDW}{PADW}"
    assert refused(id=Name(" w")) == f"workflow ' w' of type Name: {IDW}{PADW}"
    assert refused(id=BadRepr("w")) == f"workflow a value of type BadRepr whose repr raised: {IDW}{PADW}"


@pytest.mark.parametrize("wid,shown", [("", "''"), (None, "None"), (3, "3"), ("w@1", "'w@1'"), (" w@1 ", "' w@1 '")])
def test_v1_709s_id_refusals_keep_their_words_and_come_first(wid, shown):
    assert refused(id=wid) == f"workflow {shown}: {IDW}"


def test_the_id_is_checked_before_the_steps():
    assert refused(id=" w", steps=["judge ", "extract"]) == f"workflow ' w': {IDW}{PADW}"


# --- the steps ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("step", ["judge ", " judge", "\tjudge", "judge\n", " judge "])
def test_a_padded_step_is_refused_in_its_words(step):
    assert refused(steps=[step, "extract"]) == f"workflow 'w': {STW}{NOWS}, got {step!r}"
    assert refused(steps=["extract", step]) == f"workflow 'w': {STW}{NOWS}, got {step!r}"


def test_a_padded_copy_of_a_step_is_refused_as_padded_not_as_a_repeat():
    assert refused(steps=["judge", "judge "]) == f"workflow 'w': {STW}{NOWS}, got 'judge '"
    assert refused(steps=["judge", "judge"]) == "workflow 'w': steps name a task twice: ('judge', 'judge')"


def test_a_str_subclass_step_is_refused_by_its_type():
    assert refused(steps=[Name("judge"), "extract"]) == f"workflow 'w': {STW}{NOWS}, got 'judge' of type Name"
    assert refused(steps=["judge", BadRepr("x")]) == \
        f"workflow 'w': {STW}{NOWS}, got a value of type BadRepr whose repr raised"


@pytest.mark.parametrize("step,shown", [("", "''"), (3, "3"), (None, "None")])
def test_v1_709s_step_refusals_keep_their_words(step, shown):
    assert refused(steps=["judge", step]) == f"workflow 'w': {STW}, got {shown}"


def test_each_step_is_checked_in_order():
    assert refused(steps=["judge ", ""]) == f"workflow 'w': {STW}{NOWS}, got 'judge '"
    assert refused(steps=["judge", "", "extract "]) == f"workflow 'w': {STW}, got ''"


# --- what the rule allows -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("wid,steps", [
    ("my flow", ["judge task", "extract"]), ("Flow", ["Judge", "judge"]), ("w", ["a@b", "c"]),
    ("w\u200b", ["\u200bjudge", "extract\u200b"]), ("w", ("judge", "extract", "check"))])
def test_values_the_rule_allows_are_stored_as_given(wid, steps):
    workflow = Workflow(id=wid, steps=steps, bar=0.7)
    assert workflow.id == wid and type(workflow.id) is str
    assert workflow.steps == tuple(steps) and all(type(s) is str for s in workflow.steps)


# --- load_workflows -------------------------------------------------------------------------------------------------

def test_load_names_its_file_on_a_padded_id_or_step(tmp_path):
    path = write(tmp_path, wid=" w ")
    with pytest.raises(ValueError) as caught:
        load_workflows(path)
    assert str(caught.value) == f"{path}: workflow ' w ': {IDW}{PADW}"
    path = write(tmp_path, steps=("judge ", "extract"), name="step.json")
    with pytest.raises(ValueError) as caught:
        load_workflows(path, TASKS)
    assert str(caught.value) == f"{path}: workflow 'w': {STW}{NOWS}, got 'judge '"


@pytest.mark.parametrize("tasks,kind", [
    ("judge extract", "str"), (["judge", "extract"], "list"), (("judge", "extract"), "tuple"),
    ({"judge", "extract"}, "set"), (5, "int"), ({"judge": 5, "extract": "x"}, "dict"),
    ({5: Task("judge", bar=0.7)}, "dict"), (b"judge", "bytes")])
def test_a_tasks_that_is_no_mapping_of_str_to_task_is_refused(tmp_path, tasks, kind):
    path = write(tmp_path, steps=("dge ex", "tract") if kind == "str" else ("judge", "extract"))
    with pytest.raises(ValueError) as caught:
        load_workflows(path, tasks)
    assert str(caught.value) == TM + kind


def test_a_key_that_is_not_its_tasks_name_is_refused(tmp_path):
    swapped = {"judge": Task("extract", bar=0.7), "extract": Task("judge", bar=0.7)}
    with pytest.raises(ValueError) as caught:
        load_workflows(write(tmp_path), swapped)
    assert str(caught.value) == "tasks key 'judge' is not its task's name 'extract'"
    with pytest.raises(ValueError) as caught:
        load_workflows(write(tmp_path), {"judge": Task("judge", bar=0.7), "extract ": Task("extract", bar=0.7)})
    assert str(caught.value) == "tasks key 'extract ' is not its task's name 'extract'"


def test_tasks_is_checked_before_the_file_is_read(tmp_path):
    missing = tmp_path / "missing.json"
    with pytest.raises(ValueError) as caught:
        load_workflows(missing, "judge extract")
    assert str(caught.value) == TM + "str"
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        load_workflows(tmp_path / "bad.json", ["judge"])
    assert str(caught.value) == TM + "list"


def test_a_mapping_keyed_by_its_tasks_names_keeps_v1_709s_step_check(tmp_path):
    assert load_workflows(write(tmp_path), TASKS)["w"].steps == ("judge", "extract")
    path = write(tmp_path, steps=("dge ex", "tract"), name="sub.json")
    with pytest.raises(ValueError) as caught:
        load_workflows(path, TASKS)
    assert str(caught.value) == f"{path}: workflow 'w' step 'dge ex' is not a task"
    assert load_workflows(path)["w"].steps == ("dge ex", "tract")  # tasks None checks no step, as at v1.709
    with pytest.raises(ValueError) as caught:
        load_workflows(path, {})
    assert str(caught.value) == f"{path}: workflow 'w' step 'dge ex' is not a task"


class Once(Mapping):
    """A mapping read only by ``items()``: any lookup, iteration or membership test by key fails the test."""

    def __init__(self, pairs):
        self.pairs, self.reads = dict(pairs), 0

    def __getitem__(self, key):
        raise AssertionError("read by key")

    def __iter__(self):
        raise AssertionError("iterated")

    def __len__(self):
        return len(self.pairs)

    def items(self):
        self.reads += 1
        return list(self.pairs.items())


def test_the_mapping_is_read_once_by_items(tmp_path):
    once = Once(TASKS)
    assert load_workflows(write(tmp_path), once)["w"].steps == ("judge", "extract")
    assert once.reads == 1


class Shifty(Once):
    def items(self):
        self.reads += 1
        return list(self.pairs.items()) if self.reads == 1 else [("judge", 5)]


def test_the_steps_are_tested_against_the_pairs_checked(tmp_path):
    shifty = Shifty({"judge": TASKS["judge"]})
    path = write(tmp_path)
    with pytest.raises(ValueError) as caught:
        load_workflows(path, shifty)
    assert str(caught.value) == f"{path}: workflow 'w' step 'extract' is not a task" and shifty.reads == 1


def test_a_subclass_key_equal_to_its_tasks_name_and_a_dict_subclass_are_taken(tmp_path):
    keyed = {Name("judge"): TASKS["judge"], "extract": TASKS["extract"]}
    assert load_workflows(write(tmp_path), keyed)["w"].steps == ("judge", "extract")

    class Tasks(dict):
        pass
    assert load_workflows(write(tmp_path), Tasks(TASKS))["w"].steps == ("judge", "extract")


# --- commands -------------------------------------------------------------------------------------------------------

def _cli(tmp_path, steps, wid="review"):
    common = {"bar": 0.8, "min_samples": 30, "expected_input_tokens": 1000, "expected_output_tokens": 200}
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [dict(common, name="draft"), dict(common, name="check")]}),
                                         encoding="utf-8")
    path = write(tmp_path, steps=steps, wid=wid)
    Stats().save(tmp_path / "stats.json")
    out, err = io.StringIO(), io.StringIO()
    argv = ["select-workflow", "review", "--workflows", str(path), "--tasks", str(tmp_path / "tasks.json"),
            "--stats", str(tmp_path / "stats.json")]
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return path, code, out.getvalue(), err.getvalue()


def test_select_workflow_exits_2_on_a_padded_step(tmp_path):
    path, code, out, err = _cli(tmp_path, ("draft ", "check"))
    assert (code, out) == (2, "")
    assert err == f"error: {path}: workflow 'review': {STW}{NOWS}, got 'draft '\n"


def test_select_workflow_exits_2_on_a_padded_id(tmp_path):
    path, code, out, err = _cli(tmp_path, ("draft", "check"), wid="review ")
    assert (code, out) == (2, "")
    assert err == f"error: {path}: workflow 'review ': {IDW}{PADW}\n"


def test_the_demos_workflows_load_with_its_tasks(tmp_path):
    run_demo(tmp_path)
    tasks = load_tasks(tmp_path / "workflow-tasks.json")
    workflows = load_workflows(tmp_path / "workflows.json", tasks)
    assert list(workflows) == ["demo_review"] and all(step in tasks for step in workflows["demo_review"].steps)


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def test_the_checks_are_in_their_places_and_the_docstrings_name_the_rule():
    post = inspect.getsource(Workflow.__post_init__)
    assert "DESIGN 4.8 v1.1124" in post and post.count("_shown_slice(") == 2  # review iter-1112 nit 1
    assert post.index('"@" in self.id') < post.index("self.id != self.id.strip()") < post.index("for step in steps:")
    assert post.index("for step in steps:") < post.index("step != step.strip()") < post.index("len(set(steps))")
    load = inspect.getsource(load_workflows)
    assert load.index("_workflow_tasks(tasks)") < load.index("_json_value(path)")
    assert "4.8 v1.1124" in " ".join(Workflow.__doc__.split()) and "4.8 v1.1124" in load_workflows.__doc__
    check = inspect.getsource(tasks_module._workflow_tasks)
    assert "tuple(tasks.items())" in check and "is not its task's name" in check


# --- the spec -------------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith(
        "- v1.1124 a workflow's id and steps in a task name's form, and its `tasks` read as a monitor's (row WF1, ")]
    return lines, at


def test_the_block_follows_v1_1102s_block_and_precedes_v1_1137s():
    # named test_the_block_follows_v1_1102s_block_and_ends_4_8 until v1.1137 (row JSON6), whose block follows it
    lines, at = _block()
    k = at - 1
    while lines[k].startswith("  - "):
        k -= 1
    assert lines[k].startswith("- v1.1102 workflow keys (row STKEY1a, ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Order", "Tasks", "Messages", "Commands", "No major version", "Unchanged",
                    "Restated in place", "Code", "Tests (tests/test_workflow_form_v1_1124.py)"]
    assert lines[k].startswith("- v1.1137 a number with more digits than the interpreter converts (row JSON6, ")  # from v1.1137
    assert lines.index("### 4.8 Workflows (`tasks.py`, v1.709, row CHAIN1a)") < at
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    text = "\n".join(lines[at:at + 11])
    padded_id = f"workflow ' w ': {IDW}{PADW}"
    padded_step = f"workflow 'w': {STW}{NOWS}, got 'judge '"
    for words in (padded_id, padded_step, f"workflow <id shown>: {IDW}{PADW}",
                  f"workflow <id repr>: {STW}{NOWS}, got <step shown>", TM + "<type>", TM + "str",
                  "tasks key <key repr> is not its task's name <name repr>", "step 'dge ex' is not a task",
                  "TypeError: argument of type 'int' is not iterable", "error:", '"my flow"', '"judge task"'):
        assert "`" + words + "`" in text, words
    for words in ("U+200B", "exit 2", "keeps its 93 names", "8.2 v1.1110", "5.2 v1.1082", "4.2 v1.1106",
                  "each step shown by `_shown_slice`",  # review iter-1112 nit 1: the helper the code calls
                  "No committed JSON file holds a `workflows` list", "before the file is read"):
        assert words in text, words
    assert refused(id=" w ") == padded_id and refused(steps=["judge ", "extract"]) == padded_step


R24 = "(4.8 v1.1124; " + MARK + ")"


@pytest.mark.parametrize("prefix,words", [
    ("- `@dataclass(frozen=True) class Workflow`: ",
     "NaN and the infinities fail the ranges. From v1.1124 the `id` and each step are in 4.2 v1.1106's form for a "
     "task's name too, a `str` whose type is `str` itself with no white space at either end " + R24 + "."),
    ("  - v1.1102 unchanged: ",
     "built from one read of it. From v1.1124 `Workflow` refuses an `id` or a step that is a `str` subclass when it is "
     "built " + R24 + ", so such an `id` reaches `calibrate_from_results` only when set after the build."),
], ids=["4.8 v1.709", "4.8 v1.1102"])
def test_the_sentences_are_restated_in_place(prefix, words):
    [line] = [x for x in _lines() if x.startswith(prefix)]
    after = {"- `@dataclass(frozen=True) class Workflow`: ": " From v1.1150 "}.get(prefix)  # from v1.1150 (row TASK5)
    assert line.count(words) == 1 and (line.endswith(words) if after is None else line.count(words + after) == 1)


def test_the_mark_is_in_the_two_restated_sentences_and_the_blocks_restated_item_alone():
    lines, at = _block()
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 3
    assert "\n".join(lines[at:at + 11]).count(MARK) == 1


LINE = ("- v1.1124 (2026-12-25): spec, code and tests (4.8, row WF1, SCOUT iter 1100 probe). A `Workflow`'s `id` and "
        "each step are refused when padded or a `str` subclass, and `load_workflows` refuses, before it reads the file, "
        "a `tasks` that is no mapping of `str` to `Task` keyed by each task's name, so a padded step or a list of "
        "names no longer passes the load check. No results file changes.")
CLAUSE = ("v1.1124, spec, code and tests: a `Workflow`'s `id` and steps are refused when padded or no plain `str`, "
          "and `load_workflows` refuses a `tasks` that is no mapping of names to their tasks, so a padded step or a "
          "list of names no longer passes the load check (row WF1)")


def test_the_changelog_holds_v1_1124_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1124_and_the_status_line_leads_with_it until v1.1125 (row PRIOR2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1124_and_its_clause_comes_second_in_the_status_line until v1.1128 (row SCOPE3),
    # whose clause made v1.1124's the line's last, and
    # test_the_changelog_holds_v1_1124_and_its_clause_ends_the_status_line until v1.1129 (row CI38d),
    # whose clause pushed v1.1124's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-81] == LINE
    assert line[-82].startswith("- v1.1123 (2026-12-25): ")
    assert line[-80].startswith("- v1.1125 (2026-12-25): ")  # from v1.1125 (row PRIOR2)
    assert line[-79].startswith("- v1.1126 (2026-12-26): ")  # from v1.1126 (row PRIOR1)
    assert line[-78].startswith("- v1.1127 (2026-12-26): ")  # from v1.1127 (row CASC1)
    assert line[-77].startswith("- v1.1128 (2026-12-26): ")  # from v1.1128 (row SCOPE3)
    assert line[-76].startswith("- v1.1129 (2026-12-26): ")  # from v1.1129 (row CI38d)
    assert line[-75].startswith("- v1.1130 (2026-12-26): ")  # from v1.1130 (row CI38e)
    assert line[-74].startswith("- v1.1131 (2026-12-26): ")  # from v1.1131 (row BUD3)
    assert line[-73].startswith("- v1.1132 (2026-12-26): ")  # from v1.1132 (row STKEY2)
    assert line[-72].startswith("- v1.1133 (2026-12-26): ")  # from v1.1133 (row STKEY3)
    assert line[-71].startswith("- v1.1134 (2026-12-26): ")  # from v1.1134 (row BUD4)
    assert line[-70].startswith("- v1.1135 (2026-12-26): ")  # from v1.1135 (row TASK3)
    assert line[-69].startswith("- v1.1136 (2026-12-26): ")  # from v1.1136 (row TASK4)
    assert line[-68].startswith("- v1.1137 (2026-12-26): ")  # from v1.1137 (row JSON6)
    assert line[-67].startswith("- v1.1138 (2026-12-26): ")  # from v1.1138 (row BUDF1)
    assert line[-66].startswith("- v1.1139 (2026-12-26): ")  # from v1.1139 (row ITEMS1)
    assert line[-65].startswith("- v1.1140 (2026-12-26): ")  # from v1.1140 (row REPBY1)
    assert line[-64].startswith("- v1.1141 (2026-12-26): ")  # from v1.1141 (row CI38f)
    assert line[-63].startswith("- v1.1142 (2026-12-26): ")  # from v1.1142 (row CI38g)
    assert line[-62].startswith("- v1.1143 (2026-12-27): ")  # from v1.1143 (row OUTC1)
    assert line[-61].startswith("- v1.1144 (2026-12-27): ")  # from v1.1144 (row EST1)
    assert line[-60].startswith("- v1.1145 (2026-12-27): ")  # from v1.1145 (row EST1a)
    assert line[-59].startswith("- v1.1146 (2026-12-27): ")  # from v1.1146 (row SPLIT1)
    assert line[-58].startswith("- v1.1147 (2026-12-27): ")  # from v1.1147 (row CI38h)
    assert line[-57].startswith("- v1.1148 (2026-12-27): ")  # from v1.1148 (row CI38i)
    assert line[-56].startswith("- v1.1149 (2026-12-27): ")  # from v1.1149 (row SPLIT1a)
    assert line[-55].startswith("- v1.1150 (2026-12-27): ")  # from v1.1150 (row TASK5)
    assert line[-54].startswith("- v1.1151 (2026-12-28): ")  # from v1.1151 (row TASK5a)
    assert line[-53].startswith("- v1.1152 (2026-12-29): ")  # from v1.1152 (row RW2)
    assert line[-52].startswith("- v1.1153 (2026-12-29): ")  # from v1.1153 (row RW2a)
    assert line[-51].startswith("- v1.1154 (2026-12-29): ")  # from v1.1154 (row RW2b)
    assert line[-50].startswith("- v1.1155 (2026-12-29): ")  # from v1.1155 (row TIER1)
    assert line[-49].startswith("- v1.1156 (2026-12-29): ")  # from v1.1156 (row TASKTOK1)
    assert line[-48].startswith("- v1.1157 (2026-12-29): ")  # from v1.1157 (row DELEV1)
    assert line[-47].startswith("- v1.1158 (2026-12-29): ")  # from v1.1158 (row WIL1)
    assert line[-46].startswith("- v1.1159 (2026-12-29): ")  # from v1.1159 (row OUTC2)
    assert line[-45].startswith("- v1.1160 (2026-12-29): ")  # from v1.1160 (row EVTOK1)
    assert line[-44].startswith("- v1.1161 (2026-12-29): ")  # from v1.1161 (row STCNT1)
    assert line[-43].startswith("- v1.1162 (2026-12-29): ")  # from v1.1162 (row STCNT2)
    assert line[-42].startswith("- v1.1163 (2026-12-29): ")  # from v1.1163 (row STCNT3)
    assert line[-41].startswith("- v1.1164 (2026-12-29): ")  # from v1.1164 (row STTOK1)
    assert line[-40].startswith("- v1.1165 (2026-12-29): ")  # from v1.1165 (row STTOK2)
    assert line[-39].startswith("- v1.1166 (2026-12-29): ")  # from v1.1166 (row CALTOK1)
    assert line[-38].startswith("- v1.1167 (2026-12-29): ")  # from v1.1167 (row DELOVF1)
    assert line[-37].startswith("- v1.1168 (2026-12-29): ")  # from v1.1168 (row BRFST1)
    assert line[-36].startswith("- v1.1169 (2026-12-29): ")  # from v1.1169 (row PRTDIG1)
    assert line[-35].startswith("- v1.1170 (2026-12-30): ")  # from v1.1170 (row WFOVF1)
    assert line[-34].startswith("- v1.1171 (2026-12-30): ")  # from v1.1171 (row PROCOVF1)
    assert line[-33].startswith("- v1.1172 (2026-12-30): ")  # from v1.1172 (row DELOVF2)
    assert line[-32].startswith("- v1.1173 (2026-12-30): ")  # from v1.1173 (row DELOVF3)
    assert line[-31].startswith("- v1.1174 (2026-12-30): ")  # from v1.1174 (row DELOVF4)
    assert line[-30].startswith("- v1.1175 (2026-12-30): ")  # from v1.1175 (row PAIRC1)
    assert line[-29].startswith("- v1.1176 (2026-12-30): ")  # from v1.1176 (row EST2)
    assert line[-28].startswith("- v1.1177 (2026-12-30): ")  # from v1.1177 (row OVF1)
    assert line[-27].startswith("- v1.1178 (2026-12-30): ")  # from v1.1178 (row SHOWN2)
    assert line[-26].startswith("- v1.1179 (2026-12-31): ")  # from v1.1179 (row SHOWN3)
    assert line[-25].startswith("- v1.1180 (2026-12-31): ")  # from v1.1180 (row SHOWN4)
    assert line[-24].startswith("- v1.1181 (2026-12-31): ")  # from v1.1181 (row SHOWN11)
    assert line[-23].startswith("- v1.1182 (2026-12-31): ")  # from v1.1182 (row SHOWN12)
    assert line[-22].startswith("- v1.1183 (2026-12-31): ")  # from v1.1183 (row SHOWN13)
    assert line[-21].startswith("- v1.1184 (2026-12-31): ")  # from v1.1184 (row RW3)
    assert line[-20].startswith("- v1.1185 (2026-12-31): ")  # from v1.1185 (row COMPTOK1)
    assert line[-19].startswith("- v1.1186 (2026-12-31): ")  # from v1.1186 (row PAIRTOK1)
    assert line[-18].startswith("- v1.1187 (2026-12-31): ")  # from v1.1187 (row COMPTOK2)
    assert line[-17].startswith("- v1.1188 (2027-01-01): ")  # from v1.1188 (row PAIRTOK4)
    assert line[-16].startswith("- v1.1189 (2027-01-01): ")  # from v1.1189 (row PROV1)
    assert line[-15].startswith("- v1.1190 (2027-01-01): ")  # from v1.1190 (row IDX1)
    assert line[-14].startswith("- v1.1191 (2027-01-01): ")  # from v1.1191 (row IDX2)
    assert line[-13].startswith("- v1.1192 (2027-01-01): ")  # from v1.1192 (row IDX3)
    assert line[-12].startswith("- v1.1193 (2027-01-01): ")  # from v1.1193 (row REG2)
    assert line[-11].startswith("- v1.1194 (2027-01-01): ")  # from v1.1194 (row EXCL2)
    assert line[-10].startswith("- v1.1195 (2027-01-01): ")  # from v1.1195 (row RL1)
    assert line[-9].startswith("- v1.1196 (2027-01-01): ")  # from v1.1196 (row WFSTEP1)
    assert line[-8].startswith("- v1.1197 (2027-01-01): ")  # from v1.1197 (row PROMEX1)
    assert line[-7].startswith("- v1.1198 (2027-01-02): ")  # from v1.1198 (row PROMCOMB1)
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")  # from v1.1199 (row RL2)
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1124 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row PRIOR2); v1.1124, " not in status and CLAUSE not in status  # from v1.1129 (row CI38d), whose clause pushed v1.1124's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SCOPE2)" not in status and "; v1.1119, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1120, " not in status and "(row HEALTH4)" not in status  # from v1.1125 (row PRIOR2)
    assert "; v1.1121, " not in status and "(row FAM1b)" not in status  # from v1.1126 (row PRIOR1)
    assert "; v1.1122, " not in status and "(row POL3)" not in status  # from v1.1127 (row CASC1)
    assert "; v1.1123, " not in status and "(row SHADOW1)" not in status  # from v1.1128 (row SCOPE3)
    assert "; v1.1124, " not in status and "(row WF1)" not in status  # from v1.1129 (row CI38d)
    assert "; v1.1125, " not in status and "(row PRIOR2)" not in status  # from v1.1130 (row CI38e)
    assert "; v1.1126, " not in status and "(row PRIOR1)" not in status  # from v1.1131 (row BUD3)
    assert "; v1.1127, " not in status and "(row CASC1)" not in status  # from v1.1132 (row STKEY2)
    assert "; v1.1128, " not in status and "(row SCOPE3)" not in status  # from v1.1133 (row STKEY3)
    assert "; v1.1129, " not in status and "(row CI38d)" not in status  # from v1.1134 (row BUD4)
    assert "; v1.1130, " not in status and "(row CI38e)" not in status  # from v1.1135 (row TASK3)
    assert "; v1.1131, " not in status and "(row BUD3)" not in status  # from v1.1136 (row TASK4)
    assert "; v1.1132, " not in status and "(row STKEY2)" not in status  # from v1.1137 (row JSON6)
    assert "; v1.1133, " not in status and "(row STKEY3)" not in status  # from v1.1138 (row BUDF1)
    assert "; v1.1134, " not in status and "(row BUD4)" not in status  # from v1.1139 (row ITEMS1)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
    assert "; v1.1140, " not in status and "(row REPBY1)" not in status  # from v1.1145 (row EST1a)
    assert "; v1.1141, " not in status and "(row CI38f)" not in status  # from v1.1146 (row SPLIT1)
    assert "; v1.1142, " not in status and "(row CI38g)" not in status  # from v1.1147 (row CI38h)
    assert "; v1.1143, " not in status and "(row OUTC1)" not in status  # from v1.1148 (row CI38i)
    assert "; v1.1144, " not in status and "(row EST1)" not in status  # from v1.1149 (row SPLIT1a)
    assert "; v1.1145, " not in status and "(row EST1a)" not in status  # from v1.1150 (row TASK5)
    assert "; v1.1146, " not in status and "(row SPLIT1)" not in status  # from v1.1151 (row TASK5a)
    assert "; v1.1147, " not in status and "(row CI38h)" not in status  # from v1.1152 (row RW2)
    assert "; v1.1148, " not in status and "(row CI38i)" not in status  # from v1.1153 (row RW2a)
    assert "; v1.1149, " not in status and "(row SPLIT1a)" not in status  # from v1.1154 (row RW2b)
    assert "; v1.1150, " not in status and "(row TASK5)" not in status  # from v1.1155 (row TIER1)
    assert "; v1.1151, " not in status and "(row TASK5a)" not in status  # from v1.1156 (row TASKTOK1)
    assert "; v1.1152, " not in status and "(row RW2)" not in status  # from v1.1157 (row DELEV1)
    assert "; v1.1153, " not in status and "(row RW2a)" not in status  # from v1.1158 (row WIL1)
    assert "; v1.1154, " not in status and "(row RW2b)" not in status  # from v1.1159 (row OUTC2)
    assert "; v1.1155, " not in status and "(row TIER1)" not in status  # from v1.1160 (row EVTOK1)
    assert "; v1.1156, " not in status and "(row TASKTOK1)" not in status  # from v1.1161 (row STCNT1)
    assert "; v1.1157, " not in status and "(row DELEV1)" not in status  # from v1.1162 (row STCNT2)
    assert "; v1.1158, " not in status and "(row WIL1)" not in status  # from v1.1163 (row STCNT3)
    assert "; v1.1159, " not in status and "(row OUTC2)" not in status  # from v1.1164 (row STTOK1)
    assert "; v1.1160, " not in status and "(row EVTOK1)" not in status  # from v1.1165 (row STTOK2)
    assert "; v1.1161, " not in status and "(row STCNT1)" not in status  # from v1.1166 (row CALTOK1)
    assert "; v1.1162, " not in status and "(row STCNT2)" not in status  # from v1.1167 (row DELOVF1)
    assert "; v1.1163, " not in status and "(row STCNT3)" not in status  # from v1.1168 (row BRFST1)
    assert "; v1.1164, " not in status and "(row STTOK1)" not in status  # from v1.1169 (row PRTDIG1)
    assert "; v1.1165, " not in status and "(row STTOK2)" not in status  # from v1.1170 (row WFOVF1)
    assert "; v1.1166, " not in status and "(row CALTOK1)" not in status  # from v1.1171 (row PROCOVF1)
    assert "; v1.1167, " not in status and "(row DELOVF1)" not in status  # from v1.1172 (row DELOVF2)
    assert "; v1.1168, " not in status and "(row BRFST1)" not in status  # from v1.1173 (row DELOVF3)
    assert "; v1.1169, " not in status and "(row PRTDIG1)" not in status  # from v1.1174 (row DELOVF4)
    assert "; v1.1170, " not in status and "(row WFOVF1)" not in status  # from v1.1175 (row PAIRC1)
    assert "; v1.1171, " not in status and "(row PROCOVF1)" not in status  # from v1.1176 (row EST2)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
    assert "; v1.1182, " not in status and "(row SHOWN12)" not in status  # from v1.1187 (row COMPTOK2)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
    assert "; v1.1185, " not in status and "(row COMPTOK1)" not in status  # from v1.1190 (row IDX1)
    assert "; v1.1186, " not in status and "(row PAIRTOK1)" not in status  # from v1.1191 (row IDX2)
    assert "; v1.1187, " not in status and "(row COMPTOK2)" not in status  # from v1.1192 (row IDX3)
    assert "; v1.1188, " not in status and "(row PAIRTOK4)" not in status  # from v1.1193 (row REG2)
    assert "; v1.1189, " not in status and "(row PROV1)" not in status  # from v1.1194 (row EXCL2)
    assert "; v1.1190, " not in status and "(row IDX1)" not in status  # from v1.1195 (row RL1)
    assert "; v1.1191, " not in status and "(row IDX2)" not in status  # from v1.1196 (row WFSTEP1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
