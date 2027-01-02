"""DESIGN 4.2 v1.1114 (row SLICE1, SCOUT iter 1100 probe; 4.2 v1.511, 4.2 v1.1106, 5.2): each key of a task's `slices`
is a slice name in a task name's form, a `str` whose type is `str` itself, not empty, with no white space at either
end and no `@`, refused naming the task and the name when a `Task` is built and when `load_tasks` reads it, so a slice
named `"hard "` no longer leaves a call's `slice="hard"` routed on the task's own bar. `select`'s own slice check and
`is_slice_name` keep their v1.511 rule (to v1.1115, row SLICE2, whose form the tests of both take from then).
Committed ahead of the code (v1.1114 red commit).
"""

import contextlib
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, Registry, Router, Stats, Task
from model_routing import tasks as tasks_module
from model_routing.cli import main
from model_routing.demo import run_demo
from model_routing.router import NoModelClearsBar
from model_routing.tasks import is_slice_name, load_tasks

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WORDS = "task 'judge': slice name must be a non-empty string without '@' and with no white space at either end, got "
NAME_WORDS = "task name must be a non-empty string with no white space at either end, got "
CALL_WORDS = "slice must be a non-empty string without '@', got "
# from v1.1115 (row SLICE2)
CALL_WORDS_V1_1115 = "slice must be a non-empty string without '@' and with no white space at either end, got "
DEMO_TASK = "demo_faithfulness_judge"


class Name(str):
    pass


class LoudName(str):
    def __repr__(self):
        raise RuntimeError("no repr")


class Loud:
    def __repr__(self):
        raise RuntimeError("no repr")


BAD = ["hard ", " hard", " hard ", "\t", " ", "hard\n", "\u00a0hard", "", "a@b", " a@b", 3, 3.5, None, True, b"hard",
       ("hard",)]
BAD_IDS = ["trailing", "leading", "both", "tab", "space", "trailing-newline", "leading-nbsp", "empty", "at", "padded-at",
           "int", "float", "None", "true", "bytes", "tuple"]
BAD_JSON = ["hard ", " hard", "", "  ", "\t", "a@b"]
BAD_JSON_IDS = ["trailing", "leading", "empty", "spaces", "tab", "at"]
GOOD = ["hard", "Hard", "very hard", "x", "a.b_c", "\u00e9t\u00e9", "\u200bhard", "hard\ufeff"]


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _model(model_id, family, price_in, price_out):
    return Model(id=model_id, family=family, price_in=price_in, price_out=price_out, context_window=8000)


def _router(slice_name):
    registry = Registry([_model("fiction/cheap", "small", 1.0, 2.0), _model("fiction/strong", "large", 10.0, 20.0)])
    stats = Stats()
    for key in ("judge", "judge@hard"):  # and "judge@ hard" until v1.1133 (row STKEY3), whose .add refuses it
        stats.add(key, "fiction/cheap", 80, 100)
        stats.add(key, "fiction/strong", 99, 100)
    task = Task(name="judge", bar=0.7, min_samples=10, slices={slice_name: {"bar": 0.95}})
    return Router(registry, {"judge": task}, stats)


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
def test_task_refuses_the_slice_name_in_its_words(value):
    with pytest.raises(ValueError) as raised:
        Task(name="judge", bar=0.7, slices={value: {"bar": 0.95}})
    assert str(raised.value) == WORDS + repr(value)


def test_the_probe_name_is_refused_as_the_spec_quotes():
    with pytest.raises(ValueError) as raised:
        Task(name="judge", bar=0.7, slices={"hard ": {}})
    assert str(raised.value) == WORDS + "'hard '"


def test_a_str_subclass_is_refused_by_its_type():
    with pytest.raises(ValueError) as raised:
        Task(name="judge", bar=0.7, slices={Name("hard"): {}})
    assert str(raised.value) == WORDS + "'hard' of type Name"


def test_a_value_whose_repr_raises_is_named_by_its_type():
    with pytest.raises(ValueError) as raised:
        Task(name="judge", bar=0.7, slices={LoudName("hard"): {}})
    assert str(raised.value) == WORDS + "a value of type LoudName whose repr raised"
    with pytest.raises(ValueError) as raised:  # review iter-1101 nit 1: a key that is no str
        Task(name="judge", bar=0.7, slices={Loud(): {}})
    assert str(raised.value) == WORDS + "a value of type Loud whose repr raised"


def test_the_first_bad_name_is_named_and_a_good_one_before_it_is_no_shield():
    with pytest.raises(ValueError) as raised:
        Task(name="judge", bar=0.7, slices={"hard": {"bar": 0.95}, "hard ": {"bar": 0.5}})
    assert str(raised.value) == WORDS + "'hard '"


def test_the_slices_other_refusals_keep_their_words():
    with pytest.raises(ValueError) as raised:
        Task(name="judge", bar=0.7, slices={"hard": {"confidence": 0.9}})
    assert str(raised.value) == "task 'judge': slice 'hard' has unknown key 'confidence'"
    with pytest.raises(ValueError) as raised:
        Task(name="judge", bar=0.7, slices={"hard": []})
    assert str(raised.value) == "task 'judge': slice 'hard' must be a mapping"
    with pytest.raises(ValueError) as raised:
        Task(name="a@b", bar=0.7, slices={"hard ": {}})
    assert str(raised.value) == "task 'a@b': a task whose name holds '@' has no slices"


@pytest.mark.parametrize("value", GOOD)
def test_the_names_the_rule_allows_are_stored_as_given(value):
    task = Task(name="judge", bar=0.7, slices={value: {"bar": 0.9}})
    assert list(task.slices) == [value] and type(list(task.slices)[0]) is str


# --- load_tasks and the commands --------------------------------------------------------------------------------

@pytest.mark.parametrize("value", BAD_JSON, ids=BAD_JSON_IDS)
def test_load_tasks_passes_the_refusal_on(tmp_path, value):
    path = write_tasks(tmp_path, [{"name": "judge", "bar": 0.7, "slices": {value: {"bar": 0.95}}}])
    with pytest.raises(ValueError) as raised:
        load_tasks(path)
    assert str(raised.value) == f"{path}: " + WORDS + repr(value)  # from v1.1135 (row TASK3): the file first


def test_load_tasks_no_longer_keeps_two_slices_side_by_side(tmp_path):
    path = write_tasks(tmp_path, [{"name": "judge", "bar": 0.7,
                                   "slices": {"hard": {"bar": 0.95}, "hard ": {"bar": 0.5}}}])
    with pytest.raises(ValueError) as raised:
        load_tasks(path)
    assert str(raised.value) == f"{path}: " + WORDS + "'hard '"  # from v1.1135 (row TASK3): the file first


def test_load_tasks_keeps_the_names_the_rule_allows(tmp_path):
    path = write_tasks(tmp_path, [{"name": "judge", "bar": 0.7,
                                   "slices": {"hard": {"bar": 0.95}, "very hard": {"bar": 0.99}}}])
    assert list(load_tasks(path)["judge"].slices) == ["hard", "very hard"]


@pytest.mark.parametrize("value", ["hard ", " hard", ""], ids=["trailing", "leading", "empty"])
def test_select_exits_2_with_one_error_line(demo, tmp_path, value):
    raw = json.loads((demo / "tasks.json").read_text(encoding="utf-8"))
    assert [t["name"] for t in raw["tasks"]] == [DEMO_TASK] and "slices" not in raw["tasks"][0]
    raw["tasks"][0]["slices"] = {value: {"bar": 0.95}}
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    code, out, err = run(["select", DEMO_TASK, "--flavor", "cost_effective", "--registry", str(demo / "models.json"),
                          "--tasks", str(path), "--stats", str(demo / "stats.json"), "--json"])
    assert code == 2 and out == "" and err.count("\n") == 1
    assert err == f"error: {path}: " + WORDS.replace("'judge'", repr(DEMO_TASK)) + repr(value) + "\n"  # from v1.1135 (row TASK3): the file first


def test_the_demo_files_still_select(demo):
    code, out, err = run(["select", DEMO_TASK, "--flavor", "cost_effective", "--registry", str(demo / "models.json"),
                          "--tasks", str(demo / "tasks.json"), "--stats", str(demo / "stats.json"), "--json"])
    assert code == 0 and err == "" and json.loads(out)["primary"]


def test_no_packaged_task_has_a_slice():
    path = Path(model_routing.__file__).with_name("data") / "example_tasks.json"
    tasks = load_tasks(path)
    assert len(tasks) == 8 and all(task.slices == {} for task in tasks.values())


# --- select ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", ["hard ", " hard"], ids=["trailing", "leading"])
def test_the_probe_router_is_refused_when_its_task_is_built(value):
    with pytest.raises(ValueError) as raised:
        _router(value)
    assert str(raised.value) == WORDS + repr(value)


def test_the_control_raises_on_the_slices_bar():
    with pytest.raises(NoModelClearsBar) as raised:
        _router("hard").select("judge", slice="hard")
    assert str(raised.value) == "no model clears the bar 0.95 for task 'judge' slice 'hard'"
    assert _router("hard").select("judge").primary == "fiction/cheap"


@pytest.mark.parametrize("value", ["", "a@b", 3, b"hard"])
def test_selects_own_check_takes_v1_1115s_words(value):
    # named test_selects_own_check_keeps_its_v1_511_words until v1.1115 (row SLICE2), whose words it gives
    with pytest.raises(ValueError) as raised:
        _router("hard").select("judge", slice=value)
    assert str(raised.value) == CALL_WORDS_V1_1115 + repr(value)


def test_a_call_slice_padded_at_its_end_is_refused_by_selects_own_check():
    # named test_a_call_slice_padded_at_its_end_is_refused_by_its_key_as_at_v1_1113 until v1.1115 (row SLICE2)
    with pytest.raises(ValueError) as raised:
        _router("hard").select("judge", slice="hard ")
    assert str(raised.value) == CALL_WORDS_V1_1115 + "'hard '"


def test_a_call_slice_padded_at_its_start_is_refused_by_selects_own_check():
    # named test_a_call_slice_padded_at_its_start_routes_on_the_tasks_values_as_at_v1_1113 until v1.1115 (row
    # SLICE2), to which the key judge@ hard took v1.1106's form, so the call routed as a slice the task does not name
    with pytest.raises(ValueError) as raised:
        _router("hard").select("judge", slice=" hard")
    assert str(raised.value) == CALL_WORDS_V1_1115 + "' hard'"


def test_is_slice_name_takes_v1_1115s_form():
    # named test_is_slice_name_keeps_its_v1_511_meaning until v1.1115 (row SLICE2), whose form it takes
    assert not is_slice_name("hard ") and not is_slice_name(" ") and not is_slice_name(Name("hard"))
    assert not is_slice_name("") and not is_slice_name("a@b") and not is_slice_name(3)


# --- the code -----------------------------------------------------------------------------------------------------

def test_the_check_function_reads_the_form_and_is_called_first():
    source = inspect.getsource(tasks_module._check_slice_name)
    assert "is_slice_name(value)" in source and "_shown_slice(value)" in source  # from v1.1115 (row SLICE2)
    body = [x.strip() for x in inspect.getsource(tasks_module._check_slice).split("\n")[1:] if x.strip()]
    assert body[0].startswith("_check_slice_name(task_name, name)")
    assert "is_slice_name(" not in inspect.getsource(tasks_module._check_slice)


def test_the_docstring_names_the_rule():
    doc = " ".join(Task.__doc__.split())
    assert ("From v1.1114 each key of ``slices`` is a slice name in that form that holds no ``@`` "
            "(DESIGN 4.2 v1.1114).") in doc


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


# --- the spec -----------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith("- v1.1114 a slice's name in a task name's form ")]
    return lines, at


def test_the_block_follows_v1_1106s_tests_item():
    # named test_the_block_ends_4_2_after_v1_1106s_tests_item until v1.1115 (row SLICE2), whose block follows it
    lines, at = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_task_name_v1_1106.py): ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Messages", "Commands", "Calls", "No major version", "Unchanged", "Restated in place",
                    "Code", "Tests (tests/test_slice_names_v1_1114.py)"]
    assert lines[k].startswith("- v1.1115 a call's slice in a slice name's form ")  # from v1.1115 (row SLICE2)
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_no_major_version_item_names_the_subclass():
    lines, at = _block()
    [item] = [x for x in lines[at:at + 10] if x.startswith("  - No major version: ")]
    assert item.count("a `str` subclass as a key, which those words took and which routed at v1.1113 when it "
                      "overrides nothing, is refused for the reason the Rule item gives") == 1


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    text = "\n".join(lines[at:at + 10])
    shown = WORDS.replace("task 'judge': ", "")
    assert "`task '<name>': " + shown + "<value>`" in text and "`" + WORDS + "'hard '`" in text
    assert "`a value of type <type> whose repr raised`" in text and "` of type <type>`" in text
    assert "`" + CALL_WORDS + "<repr>`" in text and "`ValueError: " + NAME_WORDS + "'judge@hard '`" in text
    assert "`NoModelClearsBar: no model clears the bar 0.95 for task 'judge' slice 'hard'`" in text
    assert "row SLICE2" in text and "row TASK3" in text


def test_v1_511s_sentence_is_restated_in_place():
    lines = _lines()
    [line] = [x for x in lines if x.startswith("- v1.511 slices (row STRAT1): `Task` gains a last field, ")]
    assert line.count("A slice name is a non-empty `str` that holds no `@` (from v1.1114 one whose type is `str` "
                      "itself and that has no white space at either end, 4.2 v1.1114; restated at v1.1114, row "
                      "SLICE1); `bar` is a finite real number in [0, 1]") == 1


LINE = ("- v1.1114 (2026-12-25): spec, code and tests (4.2, row SLICE1). A task's slice name takes a task name's form "
        "(4.2 v1.1106): a `str` whose type is `str` itself, not empty, with no white space at either end and no `@`, "
        "refused naming the task and the name when a `Task` is built and when `load_tasks` reads it, so a slice named "
        "`\"hard \"` no longer leaves a call's `slice=\"hard\"` routed on the task's own bar. `select`'s own slice check "
        "and `is_slice_name` are unchanged.")
CLAUSE = ("v1.1114, spec, code and tests: a task's slice name is refused, naming the task and the name, when it is "
          "empty, padded, holds `@` or is no plain `str`, when a `Task` is built and when `load_tasks` reads it, so a "
          "slice named `\"hard \"` no longer leaves a call's `slice=\"hard\"` routed on the task's own bar (row SLICE1)")


def test_the_changelog_holds_v1_1114_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1114_and_the_status_line_leads_with_it until v1.1115 (row SLICE2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1114_and_its_clause_comes_second_in_the_status_line until v1.1118 (row SLICE4),
    # whose clause made v1.1114's the line's last, and
    # test_the_changelog_holds_v1_1114_and_its_clause_ends_the_status_line until v1.1119 (row SCOPE2),
    # whose clause pushed v1.1114's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-91] == LINE
    assert line[-92].startswith("- v1.1113 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1114 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SLICE2); v1.1114, " not in status and CLAUSE not in status  # from v1.1119 (row SCOPE2), whose clause pushed v1.1114's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row BUD2)" not in status and "; v1.1109, " not in status  # from v1.1204 (row CL1)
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
