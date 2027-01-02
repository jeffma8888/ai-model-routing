"""DESIGN 4.2 v1.1136 (row TASK4, SCOUT iter 1050 probe; 4.2, 4.2 v1.984, v1.986 and v1.1135, 4.3 v1.1073): a task's
refused `confidence` names its value, `task '<name>': confidence must be a finite number in (0, 1) that is not a bool,
got <value>`, as its `bar`, `min_samples` and `timeout_s` refusals do; a string, None, a `Fraction` or a `Decimal` is
refused in those words where the task is built. Committed ahead of the code (v1.1136 red commit).
"""

import contextlib
import dataclasses
import inspect
import io
import json
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

import model_routing
from model_routing import DATA_DIR, Registry, Router, Stats, Task, load_tasks
from model_routing.cli import main
from model_routing.demo import run_demo
from model_routing.stats import wilson_lower_bound

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
NAN = float("nan")
INF = float("inf")
DEMO_TASK = "demo_faithfulness_judge"
MARK = "restated at v1.1136, row TASK4"
WORDS = "confidence must be a finite number in (0, 1) that is not a bool, got "
OLD_WORDS = "confidence must be in (0, 1)"  # v1.1135's, naming no value


class Rate(float):
    pass


# the probe's four values (SCOUT iter 1050, probe_api.txt), each refused at v1.1135 as `task 't': ` + OLD_WORDS
PROBE = [NAN, 0, 1, 1.5]
PROBE_IDS = ["nan", "0", "1", "1.5"]
# each other value the rule refuses, with its v1.1135 outcome in the id
OTHERS = {
    "inf-was-range": INF, "minus-inf-was-range": -INF, "negative-was-range": -0.5, "two-was-range": 2,
    "true-was-range": True, "false-was-range": False, "string-was-type-error": "0.9", "none-was-type-error": None,
    "tuple-was-type-error": (0.9,), "fraction-was-built": Fraction(19, 20), "decimal-was-built": Decimal("0.95"),
}
ALLOWED = [0.5, 0.95, 5e-324, 1 - 2 ** -53, 1e-9, Rate(0.9)]
CLAUSE = ("v1.1136, spec, code and tests: a task's refused `confidence` names its value, `task 't': confidence must be "
          "a finite number in (0, 1) that is not a bool, got nan` say, as its `bar`, `min_samples` and `timeout_s` "
          "refusals do, and a string, None or a `Fraction` is refused in those words where the task is built (row TASK4)")
LINE = ("- v1.1136 (2026-12-26): spec, code and tests (4.2, row TASK4, SCOUT iter 1050 probe). A task's refused "
        "`confidence` names its value, `task 't': confidence must be a finite number in (0, 1) that is not a bool, "
        "got nan`, as `bar`'s refusal does; a string, None, a `Fraction` or a `Decimal` is refused in those words "
        "where the task is built, and every value `select` can read is taken as before.")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _refused(value, name="t"):
    with pytest.raises(ValueError) as caught:
        Task(name=name, bar=0.8, confidence=value)
    return str(caught.value)


def _write(path, rows):
    path.write_text(json.dumps({"tasks": rows}), encoding="utf-8")  # NaN and Infinity as the parser reads them
    return path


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


# --- Task(...) ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", PROBE, ids=PROBE_IDS)
def test_each_probe_value_is_refused_naming_it(value):
    assert _refused(value) == f"task 't': {WORDS}{value!r}"  # to v1.1135: "task 't': " + OLD_WORDS


@pytest.mark.parametrize("value", OTHERS.values(), ids=OTHERS.keys())
def test_each_other_value_is_refused_naming_it(value):
    assert _refused(value) == f"task 't': {WORDS}{value!r}"


def test_the_words_name_the_task():
    assert _refused(NAN, name="judge") == "task 'judge': " + WORDS + "nan"


def test_the_refusal_is_a_value_error_with_no_type_error_cause():
    with pytest.raises(ValueError) as caught:
        Task(name="t", bar=0.8, confidence="0.9")
    assert type(caught.value) is ValueError and caught.value.__cause__ is None
    assert "not supported between" not in str(caught.value)


@pytest.mark.parametrize("value", ALLOWED, ids=["0.5", "0.95", "least-float", "below-1", "1e-9", "float-subclass"])
def test_the_values_the_rule_allows_are_stored_as_given(value):
    task = Task(name="t", bar=0.8, confidence=value)
    assert task.confidence == value and type(task.confidence) is type(value)


def test_the_default_is_still_0_95():
    assert Task(name="t", bar=0.8).confidence == 0.95


def test_a_fraction_is_still_refused_by_wilson_lower_bound():
    # why refusing it where the task is built loses no route: select reads the value through wilson_lower_bound
    with pytest.raises(ValueError, match=r"^confidence must be a finite number in \(0, 1\), got Fraction\(19, 20\)$"):
        wilson_lower_bound(9, 10, Fraction(19, 20))
    assert wilson_lower_bound(9, 10, 0.95) == wilson_lower_bound(9, 10, float(Fraction(19, 20)))


def test_the_check_keeps_its_place_between_min_samples_and_exclude_families():
    with pytest.raises(ValueError, match="^task 't': min_samples must be "):
        Task("t", bar=0.5, min_samples=True, confidence=NAN)
    with pytest.raises(ValueError, match=r"^task 't': confidence must be a finite number in \(0, 1\) "):
        Task("t", bar=0.5, confidence="0.9", exclude_families="small")
    with pytest.raises(ValueError, match="^task 't': bar must be "):
        Task("t", bar=NAN, confidence=NAN)


# --- load_tasks and commands --------------------------------------------------------------------------------------

@pytest.mark.parametrize("value, shown", [(NAN, "nan"), (INF, "inf"), (0, "0"), (1, "1"), (1.5, "1.5"),
                                          (True, "True"), (False, "False"), ("0.9", "'0.9'"), (None, "None"),
                                          ([0.9], "(0.9,)")],
                         ids=["nan", "infinity", "0", "1", "1.5", "true", "false", "string", "null", "array"])
def test_load_tasks_names_the_file_the_task_and_the_value(tmp_path, value, shown):
    path = _write(tmp_path / "tasks.json", [{"name": "x", "bar": 0.8, "confidence": value}])
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    assert str(caught.value) == f"{path}: task 'x': {WORDS}{shown}"


def test_the_packaged_tasks_load_with_the_default():
    packaged = DATA_DIR / "example_tasks.json"
    raw = json.loads(packaged.read_text(encoding="utf-8"))
    assert all("confidence" not in row for row in raw["tasks"])
    assert {t.confidence for t in load_tasks(packaged).values()} == {0.95}


def test_select_on_the_demo_files_still_selects(demo):
    raw = json.loads((demo / "tasks.json").read_text(encoding="utf-8"))
    assert raw["tasks"][0]["confidence"] == 0.95  # the demo writes the default
    code, out, err = _select(demo, demo / "tasks.json")
    assert (code, err) == (0, "") and json.loads(out)["primary"] == "demo/atlas-mid"


@pytest.mark.parametrize("value, shown", [(NAN, "nan"), (True, "True"), ("0.9", "'0.9'"), (None, "None")],
                         ids=["nan", "true", "string", "null"])
def test_select_exits_2_with_one_error_line(demo, tmp_path, value, shown):
    path = _demo_tasks(demo, tmp_path, confidence=value)
    code, out, err = _select(demo, path)
    assert (code, out, err) == (2, "", f"error: {path}: task {DEMO_TASK!r}: {WORDS}{shown}\n")


def test_a_demo_task_with_an_allowed_confidence_still_routes(demo, tmp_path):
    path = _demo_tasks(demo, tmp_path, confidence=0.9)
    code, out, err = _select(demo, path)
    assert (code, err) == (0, "") and json.loads(out)["primary"]


def test_the_probes_fraction_now_fails_where_the_task_is_built(demo):
    registry = Registry.load(demo / "models.json")
    stats = Stats.load(demo / "stats.json")
    base = load_tasks(demo / "tasks.json")[DEMO_TASK]
    assert Router(registry, {DEMO_TASK: base}, stats).select(DEMO_TASK, "cost_effective").primary == "demo/atlas-mid"
    with pytest.raises(ValueError) as caught:
        dataclasses.replace(base, confidence=Fraction(19, 20))
    assert str(caught.value) == f"task {DEMO_TASK!r}: {WORDS}Fraction(19, 20)"


# --- code and spec ------------------------------------------------------------------------------------------------

def test_the_code_checks_by_type_and_range_with_no_type_error_catch():
    body = inspect.getsource(Task.__post_init__)
    assert OLD_WORDS not in body and 'raise ValueError(f"task {self.name!r}: {exc}") from exc' not in body
    at = body.index("confidence must be a finite number in (0, 1) that is not a bool, ")
    assert body.index("min_samples must be an int >= 1") < at < body.index("_check_families(")
    assert "DESIGN 4.2 v1.1136" in body


def test_the_docstring_names_the_rule():
    assert "DESIGN 4.2 v1.1136" in " ".join(Task.__doc__.split())


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "Task" in model_routing.__all__


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1136 a task's refused confidence names its value "
                                                         "(row TASK4, ")]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1135s_and_comes_before_v1_1150s():
    # named test_the_block_follows_v1_1135s_and_ends_4_2 until v1.1150 (row TASK5), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_load_tasks_named_v1_1135.py): ")
    assert lines[end].startswith("- v1.1150 a task's, a cascade's and a workflow's refused value shown by `_shown` "
                                 "(row TASK5, ")  # from v1.1150 (row TASK5), where the blank line and 4.3's head were
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.2 Task (`tasks.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Commands", "  - Earlier sentences", "  - No major version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_task_confidence_v1_1136.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives(tmp_path, monkeypatch):
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    assert "the packaged tasks (model_routing/data/example_tasks.json) state no `confidence` and take the default 0.95, the demo's tasks file states the default, 0.95," in text.lower()
    for value in (NAN, True, "0.9"):
        assert "`" + _refused(value) + "`" in text
    assert "`task '<name>': " + WORDS + "<value>`" in text
    assert "`task 't': " + OLD_WORDS + "`" in text  # the v1.1135 words, in the opening item
    assert "`task 't': '<' not supported between instances of 'float' and 'str'`" in text
    monkeypatch.chdir(tmp_path)
    _write(tmp_path / "tasks.json", [{"name": "x", "bar": 0.8, "confidence": NAN}])
    with pytest.raises(ValueError) as caught:
        load_tasks("tasks.json")
    assert "`" + str(caught.value) + "`" in text
    with pytest.raises(ValueError) as caught:
        wilson_lower_bound(9, 10, Fraction(19, 20))
    assert "`" + str(caught.value) + "`" in text


def test_the_v1_1135_words_are_quoted_nowhere_else():
    for path in [ROOT / "README.md", CHANGELOG] + sorted((ROOT / "evidence").rglob("*.md")):
        assert OLD_WORDS not in path.read_text(encoding="utf-8"), path
    lines, at, end = _block()
    assert "\n".join(lines).count(OLD_WORDS) == "\n".join(lines[at:end]).count(OLD_WORDS) == 2


def test_4_2s_line_of_invalid_values_gains_the_restated_clause():
    lines = _lines()
    [line] = [x for x in lines if x.startswith("- Invalid values raise `ValueError` at construction: bar outside")]
    clause = ("; from v1.1136 `confidence` must be a finite number in (0, 1) that is not a bool, by v1.1136 below ("
              + MARK + ")")
    assert line.count("by v1.1106 below (restated at v1.1106, row TASKN1)" + clause + "; from v1.1150 ") == 1  # from v1.1150 (row TASK5), whose clause follows it
    assert "confidence outside (0, 1), unknown `on_no_model`" in line
    assert sum(MARK in x for x in lines) == 2  # the restated clause and the block's Restated in place item


def test_the_changelog_holds_v1_1136_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1136_and_the_status_line_leads_with_it until v1.1137 (row JSON6),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1136_and_its_clause_comes_second_in_the_status_line until v1.1140 (row REPBY1),
    # whose clause made v1.1136's the line's last, and
    # test_the_changelog_holds_v1_1136_and_its_clause_ends_the_status_line until v1.1141 (row CI38f),
    # whose clause pushed v1.1136's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-69] == LINE
    assert line[-70].startswith("- v1.1135 (2026-12-26): ")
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
    assert sum(x.startswith("- v1.1136 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row JSON6); v1.1136, " not in status and CLAUSE not in status  # from v1.1141 (row CI38f), whose clause pushed v1.1136's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row BUD3)" not in status and "; v1.1131, " not in status  # from v1.1204 (row CL1)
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
