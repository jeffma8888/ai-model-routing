"""DESIGN 4.2 v1.1106 (row TASKN1, SCOUT iter 1090 probe; 4.2, 4.1 v1.1100, 4.3 v1.1095, 5.2 v1.1082): a task's `name`
is a non-empty `str` whose type is `str` itself, with no white space at either end, refused when a `Task` is built and
checked first, so `load_tasks` no longer loads and routes a task named `" judge "` or `""` that no stats row, budget or
workflow step names, and `evaluate` refuses a matrix whose task is padded. Case, inner white space and `@` are kept.
Committed ahead of the code (v1.1106 red commit).
"""

import contextlib
import importlib
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Task
from model_routing import tasks as tasks_module
from model_routing.cli import main
from model_routing.demo import run_demo
from model_routing.evaluate import Outcome, evaluate
from model_routing.tasks import load_tasks

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WORDS = "task name must be a non-empty string with no white space at either end, got "
MARK = "(restated at v1.1106, row TASKN1)"
DEMO_TASK = "demo_faithfulness_judge"


class Name(str):
    pass


class LoudName(str):
    def __repr__(self):
        raise RuntimeError("no repr")


class Loud:
    def __repr__(self):
        raise RuntimeError("no repr")


BAD = [" judge ", "judge ", " judge", "", " ", "\t", "\tjudge", "judge\n", "\u00a0judge", 5, 5.0, None, True, False,
       b"judge", ["judge"], ("judge",)]
BAD_IDS = ["both", "trailing", "leading", "empty", "space", "tab", "leading-tab", "trailing-newline", "leading-nbsp",
           "int", "float", "None", "true", "false", "bytes", "list", "tuple"]
BAD_JSON = [" judge ", "judge ", "", "  ", 5, 5.5, None, True, ["judge"], {"judge": 1}]
BAD_JSON_IDS = ["both", "trailing", "empty", "spaces", "number", "float", "null", "true", "array", "object"]
GOOD = ["judge", "Judge", "judge task", "judge@x", "a.b_c", "x", "\u00e9t\u00e9", "\u200bjudge", "judge\ufeff"]


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    return out


def write_tasks(tmp_path, rows):
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": rows}), encoding="utf-8")
    return path


# --- refused when a task is built -------------------------------------------------------------------------------

@pytest.mark.parametrize("value", BAD, ids=BAD_IDS)
def test_task_refuses_the_name_in_its_words(value):
    with pytest.raises(ValueError) as raised:
        Task(name=value, bar=0.7)
    assert str(raised.value) == WORDS + repr(value)


def test_the_probe_names_are_refused_as_the_spec_quotes():
    with pytest.raises(ValueError) as raised:
        Task(name=" judge ", bar=0.7)
    assert str(raised.value) == WORDS + "' judge '"
    with pytest.raises(ValueError) as raised:
        Task(name=5, bar=0.7)
    assert str(raised.value) == WORDS + "5"


def test_a_str_subclass_is_refused_by_its_type():
    with pytest.raises(ValueError) as raised:
        Task(name=Name("judge"), bar=0.7)
    assert str(raised.value) == WORDS + "'judge' of type Name"


def test_a_value_whose_repr_raises_is_named_by_its_type():
    with pytest.raises(ValueError) as raised:
        Task(name=Loud(), bar=0.7)
    assert str(raised.value) == WORDS + "a value of type Loud whose repr raised"
    with pytest.raises(ValueError) as raised:
        Task(name=LoudName("judge"), bar=0.7)
    assert str(raised.value) == WORDS + "a value of type LoudName whose repr raised"


def test_the_name_is_checked_before_bar():
    with pytest.raises(ValueError) as raised:
        Task(name=" j ", bar=2)
    assert str(raised.value) == WORDS + "' j '"
    with pytest.raises(ValueError) as raised:
        Task(name="j", bar=2)
    assert str(raised.value).startswith("task 'j': bar must be ")


@pytest.mark.parametrize("value", GOOD)
def test_the_names_the_rule_allows_are_stored_as_given(value):
    task = Task(name=value, bar=0.7)
    assert task.name == value and type(task.name) is str


# --- load_tasks and the commands --------------------------------------------------------------------------------

@pytest.mark.parametrize("value", BAD_JSON, ids=BAD_JSON_IDS)
def test_load_tasks_passes_the_refusal_on(tmp_path, value):
    path = write_tasks(tmp_path, [{"name": value, "bar": 0.7}])
    with pytest.raises(ValueError) as raised:
        load_tasks(path)
    shown = repr(tuple(value) if isinstance(value, list) else value)
    assert str(raised.value) == f"{path}: " + WORDS + shown  # from v1.1135 (row TASK3): the file first


def test_a_row_with_no_name_is_still_the_type_error_named_by_the_row(tmp_path):
    path = write_tasks(tmp_path, [{"bar": 0.7}])
    with pytest.raises(ValueError) as raised:
        load_tasks(path)
    assert str(raised.value) == (f"{path}: invalid task {{'bar': 0.7}}: Task.__init__() missing 1 required "
                                 "positional argument: 'name'")


def test_load_tasks_keeps_a_name_the_rule_allows(tmp_path):
    path = write_tasks(tmp_path, [{"name": "judge task", "bar": 0.7}, {"name": "Judge", "bar": 0.7}])
    assert list(load_tasks(path)) == ["judge task", "Judge"]


@pytest.mark.parametrize("value", [" " + DEMO_TASK, DEMO_TASK + " ", ""], ids=["leading", "trailing", "empty"])
def test_select_exits_2_with_one_error_line(demo, tmp_path, value):
    raw = json.loads((demo / "tasks.json").read_text(encoding="utf-8"))
    assert [t["name"] for t in raw["tasks"]] == [DEMO_TASK]
    raw["tasks"][0]["name"] = value
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    code, out, err = run(["select", value, "--flavor", "cost_effective", "--registry", str(demo / "models.json"),
                          "--tasks", str(path), "--stats", str(demo / "stats.json"), "--json"])
    assert code == 2 and out == "" and err.count("\n") == 1
    assert err == f"error: {path}: " + WORDS + repr(value) + "\n"  # from v1.1135 (row TASK3): the file first


def test_the_demo_files_still_select(demo):
    code, out, err = run(["select", DEMO_TASK, "--flavor", "cost_effective", "--registry", str(demo / "models.json"),
                          "--tasks", str(demo / "tasks.json"), "--stats", str(demo / "stats.json"), "--json"])
    assert code == 0 and err == "" and json.loads(out)["primary"]


def test_every_packaged_task_loads_with_its_name():
    path = Path(model_routing.__file__).with_name("data") / "example_tasks.json"
    tasks = load_tasks(path)
    assert len(tasks) == 8
    for name, task in tasks.items():
        assert task.name == name and name == name.strip() and name and type(name) is str


# --- evaluate -----------------------------------------------------------------------------------------------------

def _matrix(task):
    rows = []
    for i in range(40):
        rows.append(Outcome(task, f"i{i}", "fiction/cheap", True, 0.001))
        rows.append(Outcome(task, f"i{i}", "fiction/strong", i % 2 == 0, 0.002))
    return rows


def test_evaluate_refuses_a_matrix_whose_task_is_padded():
    with pytest.raises(ValueError) as raised:
        evaluate(_matrix(" judge "), [0.7], seeds=range(1), min_samples=5)
    # from v1.1132 (row STKEY2) in 4.3 v1.1132's words: _routed_router adds a cell's counts before it builds the Task
    assert str(raised.value) == "task must have no white space at either end, got ' judge '"


def test_the_evaluate_control_still_routes():
    result = evaluate(_matrix("judge"), [0.7], seeds=range(1), min_samples=5)
    assert {cell["task"] for cell in result["cells"]} == {"judge"}
    assert {cell["models"]["routed"] for cell in result["cells"]} == {"fiction/cheap"}


# --- the code -----------------------------------------------------------------------------------------------------

def test_the_name_check_is_the_first_statement_of_post_init():
    source = inspect.getsource(Task.__post_init__)
    body = [x.strip() for x in source.split("\n")[1:] if x.strip()]
    assert body[0].startswith("_check_task_name(self.name)")
    assert source.count("_check_task_name(") == 1


def test_the_check_function_and_its_shown_copy():
    source = inspect.getsource(tasks_module._check_task_name)
    assert "type(value) is str" in source and "value.strip()" in source and "_shown(value)" in source
    assert tasks_module._shown(Loud()) == "a value of type Loud whose repr raised"
    assert tasks_module._shown(" a ") == "' a '"


def test_the_docstring_names_the_rule():
    doc = " ".join(Task.__doc__.split())
    assert ("From v1.1106 ``name`` is a non-empty ``str`` whose type is ``str`` itself, with no white space at either "
            "end, checked first (DESIGN 4.2 v1.1106).") in doc


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


# --- the spec -----------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith("- v1.1106 a task's name is a non-empty string ")]
    return lines, at


def test_the_block_follows_v1_1099s_tests_item():
    # named test_the_block_ends_4_2_after_v1_1099s_tests_item until v1.1114 (row SLICE1), whose block follows it
    lines, at = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_task_families_v1_1099.py): ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Messages", "Commands", "Other builders", "Router, workflows and monitors",
                    "No major version", "Unchanged", "Restated in place", "Code",
                    "Tests (tests/test_task_name_v1_1106.py)"]
    assert lines[k].startswith("- v1.1114 a slice's name in a task name's form ")  # from v1.1114 (row SLICE1)
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    text = "\n".join(lines[at:at + 12])
    assert "`" + WORDS + "<value>`" in text
    assert "`" + WORDS + "' judge '`" in text and "`" + WORDS + "5`" in text
    assert "`a value of type <type> whose repr raised`" in text and "` of type <type>`" in text
    assert "it is checked first, before `bar`" in text.lower()
    assert "row TASKN2" in text and "row BUD1" in text and "row TASK3" in text


def test_the_block_states_review_iter_1092s_corrections():
    lines, at = _block()
    [item] = [x for x in lines[at:at + 12] if x.startswith("  - Router, workflows and monitors: ")]
    assert "refuses, when the router is built, a mapping entry whose key is not its task's `name`" in item
    assert "an entry the caller adds to that mapping after the router is built is read and not checked" in item
    assert "a key that names another task applies the mapped task's floor to that other task's records" in item
    assert "(review iter-1092 should-fix 1)" in item and "(review iter-1092 should-fix 2)" in item
    [other] = [x for x in lines[at:at + 12] if x.startswith("  - Other builders: ")]
    assert "(`_routed_router`, model_routing/evaluate.py)" in other
    assert "(`_router`, model_routing/evaluate.py)" not in other
    assert "def _routed_router(" in inspect.getsource(importlib.import_module("model_routing.evaluate"))


def test_4_2s_line_of_invalid_values_gains_the_restated_clause():
    lines = _lines()
    [line] = [x for x in lines if x.startswith("- Invalid values raise `ValueError` at construction: bar outside")]
    assert line.count(MARK) == 1 and MARK + "; from v1.1136 " in line  # from v1.1136 (row TASK4), whose clause follows it
    assert ("by v1.1099 below (restated at v1.1099, row FAMEX1); from v1.1106 `name` must be a non-empty `str` whose "
            "type is `str` itself, with no white space at either end, checked first, by v1.1106 below " + MARK) in line


def test_4_3_v1_1095s_rule_item_gains_the_restated_sentence():
    lines = _lines()
    [line] = [x for x in lines if x.startswith("  - v1.1095 the rule: a key is matched exactly")]
    assert line.count(MARK) == 1 and line.endswith(MARK + ".")
    assert ("as it adds any two such rows. From v1.1106 `Task` refuses a `name` that is no `str`, a `str` subclass, "
            "`\"\"` or one with white space at either end (4.2 v1.1106), so no `Task` is named `5`") in line
    assert "a `Task` named `5`, since `Task` does not check its `name`, read the counts added under `5`" in line


LINE = ("- v1.1106 (2026-12-24): spec, code and tests (4.2, 4.3, row TASKN1, SCOUT iter 1090 probe). `Task` refuses a "
        "`name` that is no `str`, a `str` subclass, empty or with white space at either end, with a `ValueError` naming "
        "the value, checked first, so `load_tasks` no longer loads and routes a task named `\" judge \"` or `\"\"` that "
        "no stats row, budget or workflow step names, and `evaluate` refuses a matrix whose task is padded. Case and "
        "inner white space are kept.")
CLAUSE = ("v1.1106, spec, code and tests: `Task` refuses a `name` that is no `str`, a `str` subclass, empty or with white "
          "space at either end, naming the value, checked first, so `load_tasks` no longer loads and routes a task named "
          "`\" judge \"` or `\"\"` that no stats row, budget or workflow step names, and `evaluate` refuses a matrix "
          "whose task is padded (row TASKN1)")


def test_the_changelog_holds_v1_1106_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1106_and_the_status_line_leads_with_it until v1.1107 (row CI38a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1106_and_its_clause_comes_second_in_the_status_line until v1.1110 (row TASKN2),
    # whose clause made v1.1106's the line's last, and
    # test_the_changelog_holds_v1_1106_and_its_clause_ends_the_status_line until v1.1111 (row TASKN3),
    # whose clause pushed v1.1106's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-99] == LINE
    assert line[-100].startswith("- v1.1105 (2026-12-24): ")
    assert line[-98].startswith("- v1.1107 (2026-12-24): ")  # from v1.1107 (row CI38a)
    assert line[-97].startswith("- v1.1108 (2026-12-25): ")  # from v1.1108 (row BUD1)
    assert line[-96].startswith("- v1.1109 (2026-12-25): ")  # from v1.1109 (row BUD2)
    assert line[-95].startswith("- v1.1110 (2026-12-25): ")  # from v1.1110 (row TASKN2)
    assert line[-94].startswith("- v1.1111 (2026-12-25): ")  # from v1.1111 (row TASKN3)
    assert line[-93].startswith("- v1.1112 (2026-12-25): ")  # from v1.1112 (row TASKN2a)
    assert line[-92].startswith("- v1.1113 (2026-12-25): ")  # from v1.1113 (row HEALTH3f)
    assert line[-91].startswith("- v1.1114 (2026-12-25): ")  # from v1.1114 (row SLICE1)
    assert line[-90].startswith("- v1.1115 (2026-12-25): ")  # from v1.1115 (row SLICE2)
    assert line[-89].startswith("- v1.1116 (2026-12-25): ")  # from v1.1116 (row CI38c)
    assert line[-88].startswith("- v1.1117 (2026-12-25): ")  # from v1.1117 (row SLICE3)
    assert line[-87].startswith("- v1.1118 (2026-12-25): ")  # from v1.1118 (row SLICE4)
    assert line[-86].startswith("- v1.1119 (2026-12-25): ")  # from v1.1119 (row SCOPE2)
    assert line[-85].startswith("- v1.1120 (2026-12-25): ")  # from v1.1120 (row HEALTH4)
    assert line[-84].startswith("- v1.1121 (2026-12-25): ")  # from v1.1121 (row FAM1b)
    assert line[-83].startswith("- v1.1122 (2026-12-25): ")  # from v1.1122 (row POL3)
    assert line[-82].startswith("- v1.1123 (2026-12-25): ")  # from v1.1123 (row SHADOW1)
    assert line[-81].startswith("- v1.1124 (2026-12-25): ")  # from v1.1124 (row WF1)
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
    assert sum(x.startswith("- v1.1106 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row CI38a); v1.1106, " not in status and CLAUSE not in status  # from v1.1111 (row TASKN3), whose clause pushed v1.1106's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row CAL3d)" not in status and "; v1.1101, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1102, " not in status and "(row STKEY1a)" not in status  # from v1.1107 (row CI38a)
    assert "; v1.1103, " not in status and "(row HEALTH3)" not in status  # from v1.1108 (row BUD1)
    assert "; v1.1104, " not in status and "(row HEALTH3c)" not in status  # from v1.1109 (row BUD2)
    assert "; v1.1105, " not in status and "(row HEALTH3d)" not in status  # from v1.1110 (row TASKN2)
    assert "; v1.1106, " not in status and "(row TASKN1)" not in status  # from v1.1111 (row TASKN3)
    assert "; v1.1107, " not in status and "(row CI38a)" not in status  # from v1.1112 (row TASKN2a)
    assert "; v1.1108, " not in status and "(row BUD1)" not in status  # from v1.1113 (row HEALTH3f)
    assert "; v1.1109, " not in status and "(row BUD2)" not in status  # from v1.1114 (row SLICE1)
    assert "; v1.1110, " not in status and "(row TASKN2)" not in status  # from v1.1115 (row SLICE2)
    assert "; v1.1111, " not in status and "(row TASKN3)" not in status  # from v1.1116 (row CI38c)
    assert "; v1.1112, " not in status and "(row TASKN2a)" not in status  # from v1.1117 (row SLICE3)
    assert "; v1.1113, " not in status and "(row HEALTH3f)" not in status  # from v1.1118 (row SLICE4)
    assert "; v1.1114, " not in status and "(row SLICE1)" not in status  # from v1.1119 (row SCOPE2)
    assert "; v1.1115, " not in status and "(row SLICE2)" not in status  # from v1.1120 (row HEALTH4)
    assert "; v1.1116, " not in status and "(row CI38c)" not in status  # from v1.1121 (row FAM1b)
    assert "; v1.1117, " not in status and "(row SLICE3)" not in status  # from v1.1122 (row POL3)
    assert "; v1.1118, " not in status and "(row SLICE4)" not in status  # from v1.1123 (row SHADOW1)
    assert "; v1.1119, " not in status and "(row SCOPE2)" not in status  # from v1.1124 (row WF1)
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
