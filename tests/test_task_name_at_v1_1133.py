"""DESIGN 4.3 v1.1133 (row STKEY3, review iter-1121 should-fix 3; 4.3 v1.1132, 4.2 v1.1106, v1.511 and v1.1114): a
task's name and a stats task key refuse white space right before or after an `@`, `judge @hard` or `judge@ hard` say,
a key no slice makes, since it reads like the task `judge` and the slice `hard` with a space typed beside the `@`; a
name may still hold `@`, as `support@deep` does. Committed ahead of the code (v1.1133 red commit).
"""

import contextlib
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import (Model, Outcome, Registry, Router, Stats, Task, calibrate_from_results, evaluate,
                           load_tasks, outcomes_from_rows)
from model_routing import stats as stats_module
from model_routing import tasks as tasks_module
from model_routing.cli import main
from model_routing.delegation_eval import evaluate_delegation
from model_routing.stats import item_outcomes

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
REG = Registry([Model(id=CHEAP, family="small", price_in=1.0, price_out=2.0, context_window=8000),
                Model(id=STRONG, family="large", price_in=10.0, price_out=20.0, context_window=8000)])
NAME_WORDS = "task name must have no white space beside '@', got "
KEY_WORDS = "task must have no white space beside '@', got "
MARK = "restated at v1.1133, row STKEY3"
PROBE = ["judge @hard", "judge@ hard", "judge\t@hard", "a @ b", "judge@\nhard", "a@b @c", "judge\u3000@hard"]
TAKEN = ["judge@hard", "a@b", "support@deep", "judge task@hard", "judge task", "@hard", "judge@", "a@@b",
         "judge\u200b@hard", "judge@\u200bhard"]
CLAUSE = ("v1.1133, spec, code and tests: a task's name and a stats task key refuse white space right before or after "
          "an `@`, `judge @hard` or `judge@ hard` say, a key no slice makes, so counts a caller meant for the task "
          "`judge` and the slice `hard` are no longer kept where only a task so named reads them (row STKEY3)")
LINE = ("- v1.1133 (2026-12-26): spec, code and tests (4.3, row STKEY3, review iter-1121 should-fix 3). `Task`, "
        "`Stats.add` and `Stats.load` refuse a task name or a stats task key with white space right before or after an "
        "`@`, `judge @hard` or `judge@ hard` say, as `task name must have no white space beside '@', got <repr>` and "
        "`task must have no white space beside '@', got <repr>`, since no slice makes such a key; a name may still hold "
        "`@`, as `support@deep` does.")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(args)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


# --- a task's name ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", PROBE)
def test_task_refuses_white_space_beside_an_at(name):
    with pytest.raises(ValueError) as info:
        Task(name=name, bar=0.7)
    assert str(info.value) == NAME_WORDS + repr(name)


def test_the_probe_name_words_in_full():
    with pytest.raises(ValueError) as info:
        Task(name="judge @hard", bar=0.7)
    assert str(info.value) == "task name must have no white space beside '@', got 'judge @hard'"


def test_the_name_is_checked_after_v1_1106s_check_and_before_bar():
    with pytest.raises(ValueError, match="^task name must have no white space beside '@', got 'judge @hard'$"):
        Task(name="judge @hard", bar=2)
    with pytest.raises(ValueError) as info:  # white space at either end keeps v1.1106's words
        Task(name="judge @hard ", bar=0.7)
    assert str(info.value) == "task name must be a non-empty string with no white space at either end, got 'judge @hard '"

    class Name(str):
        pass
    with pytest.raises(ValueError) as info:  # a str subclass keeps v1.1106's words
        Task(name=Name("judge @hard"), bar=0.7)
    assert str(info.value) == ("task name must be a non-empty string with no white space at either end, "
                               "got 'judge @hard' of type Name")


@pytest.mark.parametrize("name", TAKEN)
def test_the_names_the_rule_allows_build_as_given(name):
    task = Task(name=name, bar=0.7)
    assert task.name == name and type(task.name) is str


def test_a_name_with_an_at_still_has_no_slices():
    with pytest.raises(ValueError) as info:
        Task(name="a@b", bar=0.7, slices={"hard": {}})
    assert str(info.value) == "task 'a@b': a task whose name holds '@' has no slices"


def test_load_tasks_passes_the_refusal_on(tmp_path):
    path = tmp_path / "t.json"
    path.write_text(json.dumps({"tasks": [{"name": "judge", "bar": 0.7}, {"name": "judge @hard", "bar": 0.7}]}),
                    encoding="utf-8")
    with pytest.raises(ValueError) as info:
        load_tasks(path)
    assert str(info.value) == f"{path}: " + NAME_WORDS + "'judge @hard'"  # from v1.1135 (row TASK3): the file first


def test_the_select_command_exits_2_on_one_error_line(tmp_path):
    path = tmp_path / "t.json"
    path.write_text(json.dumps({"tasks": [{"name": "judge @hard", "bar": 0.7}]}), encoding="utf-8")
    code, out, err = run(["select", "--tasks", str(path), "judge @hard"])
    assert code == 2 and out == ""
    assert err == f"error: {path}: task name must have no white space beside '@', got 'judge @hard'\n"  # from v1.1135 (row TASK3): the file first


def test_select_given_such_a_name_raises_keyerror():
    router = Router(REG, {"judge": Task(name="judge", bar=0.7)}, Stats())
    with pytest.raises(KeyError, match="unknown task"):
        router.select("judge @hard")


# --- a stats task key -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("task", PROBE)
def test_add_refuses_the_key_and_adds_nothing(task):
    stats = Stats()
    with pytest.raises(ValueError) as info:
        stats.add(task, CHEAP, 95, 100, input_tokens=10, output_tokens=5)
    assert str(info.value) == KEY_WORDS + repr(task)
    assert stats.items() == [] and stats.get(task, CHEAP) == (0, 0)


def test_add_checks_the_key_after_v1_1132s_check_and_before_the_model():
    with pytest.raises(ValueError, match="^task must have no white space beside '@', got 'judge @hard'$"):
        Stats().add("judge @hard", None, -1, 0)
    with pytest.raises(ValueError, match="^task must have no white space at either end, got 'judge @hard '$"):
        Stats().add("judge @hard ", CHEAP, 1, 2)
    with pytest.raises(ValueError, match="^task must be a non-empty string, got 5$"):
        Stats().add(5, CHEAP, 1, 2)


@pytest.mark.parametrize("task", TAKEN)
def test_a_key_the_rule_allows_is_kept_by_a_save_and_a_load(tmp_path, task):
    stats = Stats()
    stats.add(task, CHEAP, 9, 10)
    path = tmp_path / "s.json"
    stats.save(path)
    assert Stats.load(path).items() == stats.items() == [((task, CHEAP), (9, 10))]


@pytest.mark.parametrize("task", ["judge @hard", "judge@ hard", "a @ b"])
def test_load_refuses_the_key_naming_the_file_and_the_row(tmp_path, task):
    row = {"task": task, "model": CHEAP, "successes": 95, "trials": 100}
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"stats": [{"task": "judge", "model": STRONG, "successes": 1, "trials": 2}, row]}),
                    encoding="utf-8")
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert str(info.value) == f"{path}: task must have no white space beside '@': {row!r}"


def test_load_checks_the_key_after_v1_1132s_check_and_before_the_counts(tmp_path):
    path = tmp_path / "s.json"
    bad_counts = {"task": "judge @hard", "model": CHEAP, "successes": "x", "trials": 2.5}
    path.write_text(json.dumps({"stats": [bad_counts]}), encoding="utf-8")
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert str(info.value) == f"{path}: task must have no white space beside '@': {bad_counts!r}"
    padded = {"task": "judge @hard ", "model": CHEAP, "successes": 1, "trials": 2}
    path.write_text(json.dumps({"stats": [padded]}), encoding="utf-8")
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert str(info.value) == f"{path}: task must have no white space at either end: {padded!r}"


# --- routing ----------------------------------------------------------------------------------------------------------

def _sliced():
    return {"judge": Task(name="judge", bar=0.7, slices={"hard": {}})}


def test_the_probes_slip_is_refused_where_it_is_written():
    stats = Stats()
    with pytest.raises(ValueError, match="^task must have no white space beside '@', got 'judge @hard'$"):
        stats.add("judge @hard", CHEAP, 95, 100)
    stats.add("judge@hard", STRONG, 99, 100)
    assert stats.items() == [(("judge@hard", STRONG), (99, 100))]


def test_the_probes_select_control_routes_to_the_cheap_model():
    stats = Stats()
    stats.add("judge@hard", CHEAP, 95, 100)
    stats.add("judge@hard", STRONG, 99, 100)
    assert Router(REG, _sliced(), stats).select("judge", slice="hard").primary == CHEAP


@pytest.mark.parametrize("name", ["a@b", "judge task@hard", "support@deep"])
def test_a_task_the_rule_allows_routes_on_its_counts(name):
    stats = Stats()
    stats.add(name, CHEAP, 95, 100)
    stats.add(name, STRONG, 99, 100)
    assert Router(REG, {name: Task(name=name, bar=0.7)}, stats).select(name).primary == CHEAP


# --- other writers ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("row", [{"task": "judge @hard", "model": "m/x", "correct": True},
                                 {"task": "a@ b", "model": "m/x", "prediction": "a", "gold": "a", "item": "i"},
                                 {"task": "a @b", "model": "m/x", "correct": True, "item": "i", "rerun": 0},
                                 {"task": "a @b", "model": "m/x", "correct": True, "item": "i", "rerun": 1}])  # both
# rerun paths, the Stats and a scratch one (review iter-1122 nit 2)
def test_calibrate_from_results_refuses_the_key_naming_the_row(row):
    # named test_calibrate_from_results_refuses_the_key_in_adds_words until v1.1203 (row CAL2), which names the row (4.3 v1.1203)
    with pytest.raises(ValueError) as info:
        calibrate_from_results([{"task": "t", "model": "m/x", "correct": True}, row])
    assert str(info.value) == "'task' " + KEY_WORDS[len("task "):] + repr(row["task"]) + ": " + repr(row)


def test_a_sliced_row_on_such_a_task_is_refused_naming_the_row_before_its_slice():
    # named test_a_sliced_row_on_such_a_task_keeps_v1_511s_refusal until v1.1203 (row CAL2), which checks the task
    # right after it is read, before the slice (4.3 v1.1203); a task holding '@' with no white space beside it
    # keeps v1.511's refusal (tests/test_calibrate_row_keys_v1_1203.py)
    row = {"task": "a @b", "model": "m/x", "correct": True, "slice": "hard"}
    with pytest.raises(ValueError) as info:
        calibrate_from_results([row])
    assert str(info.value) == "'task' " + KEY_WORDS[len("task "):] + "'a @b': " + repr(row)


def test_item_outcomes_refuses_the_key_naming_the_row():
    # named test_item_outcomes_refuses_the_key_in_adds_words until v1.1203 (row CAL2), which names the row (4.3 v1.1203)
    row = {"task": "a@ b", "model": "m/x", "item": "i", "correct": True}
    with pytest.raises(ValueError) as info:
        item_outcomes([row], dataset_sha256="0" * 64)
    assert str(info.value) == "'task' " + KEY_WORDS[len("task "):] + "'a@ b': " + repr(row)


def test_evaluate_refuses_such_a_matrix_task_in_adds_words():
    with pytest.raises(ValueError) as info:
        evaluate([Outcome("a @b", str(i), CHEAP, True, 0.1) for i in range(30)], bars=[0.5], seeds=[0])
    assert str(info.value) == KEY_WORDS + "'a @b'"
    cells = evaluate([Outcome("a@b", str(i), CHEAP, True, 0.1) for i in range(30)], bars=[0.5], seeds=[0])["cells"]
    assert {cell["task"] for cell in cells} == {"a@b"}  # the control


def test_outcomes_from_rows_keeps_such_a_task_as_written():
    rows = outcomes_from_rows([{"task": "a @b", "item": "i", "model": "m/x", "correct": True, "cost_usd": 0.1}])
    assert [o.task for o in rows] == ["a @b"]


def test_the_delegation_evaluation_refuses_such_a_matrix_task_in_adds_words():
    registry = Registry([Model("fiction/big", "large", 10.0, 40.0, 1_000_000),
                         Model("fiction/small", "small", 1.0, 4.0, 1_000_000),
                         Model("fiction/weak", "tiny", 0.1, 0.4, 1_000_000)])
    right = {"fiction/big": True, "fiction/small": True, "fiction/weak": False}
    point = {"context_tokens": 0, "brief_tokens": 500, "result_tokens": 300, "carry_turns": 0,
             "inline_separate_call": False}

    def go(task):
        matrix = [{"task": task, "item": f"q{i}", "model": m, "correct": right[m], "input_tokens": 1000,
                   "output_tokens": 200} for i in range(1, 9) for m in right]
        return evaluate_delegation(matrix, registry, [0.4], [point], seeds=[0, 1], min_samples=3)
    assert {cell["task"] for cell in go("w@x")["cells"]} == {"w@x"}  # the control
    with pytest.raises(ValueError) as info:
        go("w @x")
    assert str(info.value) == KEY_WORDS + "'w @x'"


# --- the code, the docs -----------------------------------------------------------------------------------------

def test_the_code_checks_by_one_helper():
    spaced = tasks_module._spaced_at
    assert [spaced(x) for x in PROBE] == [True] * len(PROBE)
    assert [spaced(x) for x in TAKEN] == [False] * len(TAKEN)
    assert stats_module._spaced_at is spaced
    assert stats_module._check_task_key("a@b") is None
    with pytest.raises(ValueError, match="^task must have no white space beside '@', got 'a @b'$"):
        stats_module._check_task_key("a @b")


def test_the_docstrings_name_the_rule():
    doc = " ".join(Task.__doc__.split())
    assert "From v1.1133 a name holds no white space right before or after an ``@`` (DESIGN 4.3 v1.1133)" in doc
    add = " ".join(Stats.add.__doc__.split())
    assert "From v1.1133 ``task`` must also hold no white space right before or after an ``@`` (DESIGN 4.3 v1.1133)" in add


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "_spaced_at" not in model_routing.__all__


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1133 no white space beside an `@` in a task's name ")]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1132s_and_precedes_v1_1139s():
    # named test_the_block_follows_v1_1132s_and_ends_4_3 until v1.1139 (row ITEMS1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - v1.1132 code and tests: ")
    assert lines[end].startswith("- v1.1139 `items_needed` scans from a start count (row ITEMS1, ")  # from v1.1139 (row ITEMS1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - v1.1133 the rule", "  - v1.1133 messages", "  - v1.1133 readers", "  - v1.1133 not in this version",
        "  - v1.1133 no major version", "  - v1.1133 unchanged", "  - v1.1133 restated in place",
        "  - v1.1133 code and tests"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    assert "`task name must have no white space beside '@', got <repr>`" in text
    assert "`ValueError: task name must have no white space beside '@', got 'judge @hard'`" in text
    assert "`task must have no white space beside '@', got <repr>`" in text
    assert "`<path>: task must have no white space beside '@': <row>`" in text
    assert "row BUD4" in text and "row REG2" in text and "row TASK3" in text
    assert "`_spaced_at(value)`" in text and "tests/test_task_name_at_v1_1133.py" in text


def test_four_items_gain_their_restated_parentheses():
    lines = _lines()
    rule = next(x for x in lines if x.startswith("  - Rule: from v1.1106 a task's `name` is a `str` "))
    assert ("A name that holds `@` is taken, as at v1.1105 (a task so named has no slices, v1.511) (from v1.1133 not "
            "one with white space right before or after an `@`, 4.3 v1.1133; " + MARK + ").") in rule
    key = next(x for x in lines if x.startswith("  - v1.1132 the rule: "))
    assert ("refusing such a key would refuse the counts of a task v1.1106 builds (from v1.1133 no `Task` is so named "
            "and a key with white space right before or after an `@` is refused, 4.3 v1.1133; " + MARK + ").") in key
    later = next(x for x in lines if x.startswith("  - v1.1132 not in this version: "))
    assert ("is row STKEY3 (taken at v1.1133: such a name and its key are refused, while a name may still hold `@`, "
            "4.3 v1.1133; " + MARK + "). A padded model key is still taken, row REG2 (to v1.1199; ") in later  # from
    # v1.1200 (row STATSKEY1), which restates the item's last sentence
    tests = next(x for x in lines if x.startswith("  - v1.1132 code and tests: "))  # review iter-1122 should-fix 1
    assert ("a `Task` named `judge @hard` routing on its counts (from v1.1133 one named `judge task@hard`, since 4.3 "
            "v1.1133 refuses `judge @hard`; " + MARK + ");") in tests
    assert sum(MARK in x for x in lines) == 5  # four restated items and v1.1133's own restated item


def test_the_changelog_holds_v1_1133_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1133_and_the_status_line_leads_with_it until v1.1134 (row BUD4),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1133_and_its_clause_comes_second_in_the_status_line until v1.1137 (row JSON6),
    # whose clause made v1.1133's the line's last, and
    # test_the_changelog_holds_v1_1133_and_its_clause_ends_the_status_line until v1.1138 (row BUDF1),
    # whose clause pushed v1.1133's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-72] == LINE
    assert line[-73].startswith("- v1.1132 (2026-12-26): ")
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
    assert sum(x.startswith("- v1.1133 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row BUD4); v1.1133, " not in status and CLAUSE not in status  # from v1.1138 (row BUDF1), whose clause pushed v1.1133's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SCOPE3)" not in status and "; v1.1128, " not in status  # from v1.1204 (row CL1)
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
