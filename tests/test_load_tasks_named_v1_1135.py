"""DESIGN 4.2 v1.1135 (row TASK3, SCOUT iter 930 probe; 4.2, 4.1, 4.2 v1.984, v1.986, v1.1099, v1.1106, v1.1114,
v1.1123 and v1.1126, 4.3 v1.1133): `load_tasks` names its file on every refused task row, as `Registry.load` names its
file on every refused model row, so a `ValueError` from `Task(...)` is raised again as `<path>: <words>`, the task's
name, field and value kept in the words; the `TypeError` form, `Task(...)`'s own words and the file's other refusals
keep their words. Committed ahead of the code (v1.1135 red commit).
"""

import contextlib
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import DATA_DIR, Task, load_tasks
from model_routing import tasks as tasks_module
from model_routing.cli import main
from model_routing.demo import run_demo

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
NAN = float("nan")
DEMO_TASK = "demo_faithfulness_judge"
MARK = "restated at v1.1135, row TASK3"
PAREN = "(from v1.1135 it names the file first, `<path>: <words>`, 4.2 v1.1135; " + MARK + ")"
# the probe's three cases (SCOUT iter 930, probe6), each with the words `Task(...)` gives
PROBE = [
    ({"name": "x", "bar": NAN}, "task 'x': bar must be a finite number in [0, 1] that is not a bool, got nan"),
    ({"name": "x", "bar": 0.8, "slices": {"hard": {"bar": 2}}}, "task 'x': slice 'hard' has invalid bar 2"),
    ({"name": "x", "bar": 0.8, "on_no_model": "explode"},
     "task 'x': on_no_model must be one of ('refuse', 'best_available')"),
]
PROBE_IDS = ["nan-bar", "slice-bar-2", "on_no_model-explode"]
# TASK1's five fields (4.2 v1.984), TASK2's timeout (v1.986) and the later form checks, one refused value each
OTHERS = {
    "bar-true": {"bar": True},
    "min_samples-2.5": {"min_samples": 2.5},
    "expected_input_tokens-nan": {"expected_input_tokens": NAN},
    "expected_output_tokens-true": {"expected_output_tokens": True},
    "max_fallbacks-inf": {"max_fallbacks": float("inf")},
    "timeout_s-nan": {"timeout_s": NAN},
    "confidence-2": {"confidence": 2},
    "padded-name": {"name": " x"},
    "name-at": {"name": "x @hard"},
    "padded-slice": {"slices": {"hard ": {"bar": 0.9}}},
    "padded-prior-category": {"prior_category": " code"},
    "padded-shadow-route": {"shadow_rate": 0.5, "shadow_route": " fiction/strong"},
    "families-string": {"exclude_families": "small"},
}
CLAUSE = ("v1.1135, spec, code and tests: `load_tasks` names its file on every refused task row, `<path>: task 'x': "
          "bar must be a finite number in [0, 1] that is not a bool, got nan` say, as `Registry.load` names its file on "
          "every refused model row, so a service that loads several tasks files reads which file holds the task (row TASK3)")
LINE = ("- v1.1135 (2026-12-26): spec, code and tests (4.2, row TASK3, SCOUT iter 930 probe). `load_tasks` names its "
        "file on every refused task row, raising a `Task` refusal as `<path>: <words>`, so a NaN `bar` gives "
        "`<path>: task 'x': bar must be a finite number in [0, 1] that is not a bool, got nan`, as `Registry.load` "
        "names a model row's file; `Task(...)`'s words and the `TypeError` form are unchanged.")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _write(path, rows):
    path.write_text(json.dumps({"tasks": rows}), encoding="utf-8")  # NaN and Infinity as the parser reads them
    return path


def _task_words(row):
    values = {k: tuple(v) if isinstance(v, list) else v for k, v in row.items()}
    with pytest.raises(ValueError) as caught:
        Task(**values)
    return str(caught.value)


def _load_refused(path):
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    return caught.value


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


def _select(demo, tasks):
    return run(["select", DEMO_TASK, "--flavor", "cost_effective", "--registry", str(demo / "models.json"),
                "--tasks", str(tasks), "--stats", str(demo / "stats.json"), "--json"])


def _demo_tasks(demo, tmp_path, **fields):
    raw = json.loads((demo / "tasks.json").read_text(encoding="utf-8"))
    assert [t["name"] for t in raw["tasks"]] == [DEMO_TASK]
    raw["tasks"][0].update(fields)
    return _write(tmp_path / "tasks.json", raw["tasks"])


# --- load_tasks ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("row, words", PROBE, ids=PROBE_IDS)
def test_task_gives_the_probe_words_with_no_path(row, words):
    assert _task_words(row) == words


@pytest.mark.parametrize("row, words", PROBE, ids=PROBE_IDS)
def test_load_tasks_names_its_file_on_each_probe_case(tmp_path, row, words):
    path = _write(tmp_path / "tasks.json", [row])
    exc = _load_refused(path)
    assert str(exc) == f"{path}: {words}"  # to v1.1134: the words alone
    assert type(exc) is ValueError


@pytest.mark.parametrize("row, words", PROBE, ids=PROBE_IDS)
def test_the_refusal_is_the_cause(tmp_path, row, words):
    exc = _load_refused(_write(tmp_path / "tasks.json", [row]))
    assert type(exc.__cause__) is ValueError and str(exc.__cause__) == words


@pytest.mark.parametrize("fields", OTHERS.values(), ids=OTHERS.keys())
def test_each_other_task_refusal_is_the_path_and_the_task_words(tmp_path, fields):
    row = {"name": "x", "bar": 0.8} | fields
    words = _task_words(row)
    assert str(tmp_path) not in words
    path = _write(tmp_path / "tasks.json", [row])
    assert str(_load_refused(path)) == f"{path}: {words}"


def test_the_refused_row_is_named_after_rows_that_load(tmp_path):
    path = _write(tmp_path / "tasks.json", [{"name": "a", "bar": 0.8}, {"name": "x", "bar": NAN}])
    assert str(_load_refused(path)) == f"{path}: {PROBE[0][1]}"


def test_the_path_is_the_argument_as_str_formats_it(tmp_path, monkeypatch):
    _write(tmp_path / "tasks.json", [PROBE[0][0]])
    monkeypatch.chdir(tmp_path)
    assert str(_load_refused("tasks.json")) == "tasks.json: " + PROBE[0][1]
    assert str(_load_refused(Path("tasks.json"))) == "tasks.json: " + PROBE[0][1]


def test_the_type_error_form_is_unchanged(tmp_path):
    path = _write(tmp_path / "tasks.json", [{"bar": 0.8}])
    text = str(_load_refused(path))
    assert text.startswith(f"{path}: invalid task {{'bar': 0.8}}: ") and "'name'" in text
    assert text.count(str(path)) == 1


@pytest.mark.parametrize("rows, want", [
    ([{"name": "x", "bar": 0.8, "bogus": 1}], ": unknown task fields ['bogus']"),
    ([{"name": "x", "bar": 0.8}, {"name": "x", "bar": 0.9}], ": duplicate task name 'x'"),
    ([5], ": each task must be an object"),
    ([{"name": "x", "bar": 0.8, "cascades": [{"cheap": " fiction/cheap", "strong": "fiction/strong", "signal": "json"}]}],
     ": cascade cheap model ID must have no white space at either end, got ' fiction/cheap'"),
], ids=["unknown-field", "duplicate", "not-an-object", "cascade"])
def test_the_files_other_refusals_name_it_once(tmp_path, rows, want):
    path = _write(tmp_path / "tasks.json", rows)
    text = str(_load_refused(path))
    assert text == f"{path}{want}" and text.count(str(path)) == 1


def test_a_file_every_check_takes_loads_as_before(tmp_path):
    packaged = DATA_DIR / "example_tasks.json"
    raw = json.loads(packaged.read_text(encoding="utf-8"))
    tasks = load_tasks(packaged)
    assert list(tasks) == [t["name"] for t in raw["tasks"]]
    path = _write(tmp_path / "tasks.json", [{"name": "x", "bar": 0.8, "slices": {"hard": {"bar": 0.9}}}])
    assert load_tasks(path)["x"] == Task(name="x", bar=0.8, slices={"hard": {"bar": 0.9}})


# --- commands -----------------------------------------------------------------------------------------------------

def test_select_on_the_demo_files_still_selects(demo):
    code, out, err = _select(demo, demo / "tasks.json")
    assert (code, err) == (0, "") and json.loads(out)["primary"]


@pytest.mark.parametrize("fields, words", [
    ({"bar": NAN}, f"task {DEMO_TASK!r}: bar must be a finite number in [0, 1] that is not a bool, got nan"),
    ({"slices": {"hard": {"bar": 2}}}, f"task {DEMO_TASK!r}: slice 'hard' has invalid bar 2"),
    ({"on_no_model": "explode"}, f"task {DEMO_TASK!r}: on_no_model must be one of ('refuse', 'best_available')"),
    ({"expected_input_tokens": NAN},
     f"task {DEMO_TASK!r}: expected_input_tokens must be an int >= 0 that is not a bool, got nan"),
], ids=PROBE_IDS + ["task1-nan-tokens"])
def test_select_exits_2_with_one_error_line_naming_the_file(demo, tmp_path, fields, words):
    path = _demo_tasks(demo, tmp_path, **fields)
    code, out, err = _select(demo, path)
    assert (code, out, err) == (2, "", f"error: {path}: {words}\n")


def test_a_router_refusal_still_names_no_file(demo, tmp_path):
    path = _demo_tasks(demo, tmp_path, shadow_rate=0.5, shadow_route="fiction/absent")
    code, out, err = _select(demo, path)
    assert code == 2 and out == "" and err.count("\n") == 1 and str(path) not in err and "fiction/absent" in err


# --- code and spec ------------------------------------------------------------------------------------------------

def test_the_code_catches_value_error_after_type_error():
    src = inspect.getsource(tasks_module.load_tasks)
    a = src.index("        except TypeError as exc:\n")
    b = src.index("        except ValueError as exc:\n")
    assert a < b and 'raise ValueError(f"{path}: {exc}") from exc' in src[b:]


def test_the_docstring_names_the_rule():
    doc = tasks_module.load_tasks.__doc__
    assert "DESIGN 4.2 v1.1135" in doc and "names its file" in doc


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "load_tasks" in model_routing.__all__


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1135 a tasks file named on each refused task row "
                                                         "(row TASK3, ")]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1127s_and_precedes_v1_1136s():
    # named test_the_block_follows_v1_1127s_and_ends_4_2 until v1.1136 (row TASK4), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_cascade_models_v1_1127.py): ")
    assert lines[end].startswith("- v1.1136 a task's refused confidence names its value (row TASK4, ")  # from v1.1136
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.2 Task (`tasks.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Commands", "  - Earlier sentences", "  - Not in this version",
        "  - No major version", "  - Unchanged", "  - Restated in place", "  - Code",
        "  - Tests (tests/test_load_tasks_named_v1_1135.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives(tmp_path, monkeypatch):
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    monkeypatch.chdir(tmp_path)
    for row, words in PROBE + [({"name": " x", "bar": 0.8}, None)]:
        _write(tmp_path / "tasks.json", [row])
        got = str(_load_refused("tasks.json"))
        assert "`" + got + "`" in text, got
        if words:
            assert "`" + words + "`" in text  # the to-v1.1134 words, in the opening item
    assert "`<path>: <words>`" in text and "`<path>: invalid task {...}: <words>`" in text
    assert "`ValueError(f\"{path}: {exc}\") from exc`" in text
    assert "`budget 'b' limit_usd must be above 0, got -1`" in text and "row BUDF1" in text


def test_the_budget_words_the_block_quotes_name_the_file_from_v1_1138(tmp_path):
    # named test_the_budget_words_the_block_quotes_still_name_no_file until v1.1138 (row BUDF1), which names it
    from model_routing.budget import load_budgets
    path = tmp_path / "b.json"
    path.write_text(json.dumps({"budgets": [{"name": "b", "limit_usd": -1, "mode": "refuse"}]}), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        load_budgets(path)
    assert str(caught.value) == f"{path}: budget 'b' limit_usd must be above 0, got -1"  # from v1.1138 (row BUDF1)


def test_the_eight_stated_limits_gain_their_restated_parentheses():
    lines = _lines()
    starts = {
        "v1.984": "  - Commands: `select` and every command that loads a tasks file print the refusal on one `error:` "
                  "line on stderr and exit 2, as they print a tasks file's other refusals; ",
        "v1.986": "  - Commands: `select` and every command that loads a tasks file print the refusal on one `error:` "
                  "line on stderr and exit 2, as they print v1.984's; ",
    }
    for version, start in starts.items():
        [item] = [x for x in lines if x.startswith(start)]
        assert item.endswith("The line names the task and not the file, row TASK3 " + PAREN + "."), version
    assert sum(("row TASK3 " + PAREN) in x for x in lines) == 7
    v1123 = [x for x in lines if ("row TASK3 (from v1.1135 the task's refusal names the file first, `<path>: <words>`, "
                                  "and the router's still names none, 4.2 v1.1135; " + MARK + ")") in x]
    assert len(v1123) == 1 and v1123[0].startswith("  - Commands: `load_tasks` passes the task's refusal on ")
    assert sum(MARK in x for x in lines) == 9  # eight restated items and v1.1135's own restated item


def test_the_changelog_holds_v1_1135_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1135_and_the_status_line_leads_with_it until v1.1136 (row TASK4),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1135_and_its_clause_comes_second_in_the_status_line until v1.1139 (row ITEMS1),
    # whose clause made v1.1135's the line's last, and
    # test_the_changelog_holds_v1_1135_and_its_clause_ends_the_status_line until v1.1140 (row REPBY1),
    # whose clause pushed v1.1135's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-70] == LINE
    assert line[-71].startswith("- v1.1134 (2026-12-26): ")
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
    assert sum(x.startswith("- v1.1135 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row TASK4); v1.1135, " not in status and CLAUSE not in status  # from v1.1140 (row REPBY1), whose clause pushed v1.1135's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row CI38e)" not in status and "; v1.1130, " not in status  # from v1.1204 (row CL1)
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
