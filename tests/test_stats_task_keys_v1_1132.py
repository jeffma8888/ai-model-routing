"""DESIGN 4.3 v1.1132 (row STKEY2, SCOUT iter 1120 probe; 4.3 v1.1095, 4.2 v1.1106, v1.1114 and v1.1115): `Stats.add`
and `Stats.load` refuse a task key with white space at either end, ` judge` or `judge@hard ` say, the form no `Task`
reads, so counts written under such a key are no longer kept where no `select` reads them; white space inside a key,
`judge@ hard` and `judge @hard` included, and a padded model key are still taken. Committed ahead of the code (v1.1132
red commit).
"""

import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, Outcome, Registry, Router, Stats, Task, calibrate_from_results, evaluate
from model_routing.delegation_eval import evaluate_delegation
from model_routing import stats as stats_module
from model_routing.stats import item_outcomes

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
REG = Registry([Model(id=CHEAP, family="small", price_in=1.0, price_out=2.0, context_window=8000),
                Model(id=STRONG, family="large", price_in=10.0, price_out=20.0, context_window=8000)])
PADDED_WORDS = "task must have no white space at either end, got "
MARK = "restated at v1.1132, row STKEY2"
PROBE_KEYS = [" judge", "judge ", "judge\t", "judge@hard ", " judge@hard", "\tjudge", " ", "\t", "judge\n"]
TAKEN_KEYS = ["judge", "judge task", "judge task@hard", "judge@hard", "\u200bjudge", "judge\u200b"]  # judge@ hard and
# judge @hard until v1.1133 (row STKEY3), which refuses white space beside an @ (tests/test_task_name_at_v1_1133.py)
CLAUSE = ("v1.1132, spec, code and tests: `Stats.add` and `Stats.load` refuse a task key with white space at either "
          "end, ` judge` or `judge@hard ` say, the form no `Task` reads from 4.2 v1.1106 and v1.1114, so counts written "
          "under such a key are no longer kept where no `select` reads them while the task routes as if its model had "
          "no trials (row STKEY2)")
LINE = ("- v1.1132 (2026-12-26): spec, code and tests (4.3, row STKEY2, SCOUT iter 1120 probe). `Stats.add` and "
        "`Stats.load` refuse a task key with white space at either end, ` judge` or `judge@hard ` say, as `task must "
        "have no white space at either end, got <repr>`, since from 4.2 v1.1106 and v1.1114 no `Task` reads such a key; "
        "white space inside a key, `judge@ hard` included, and a padded model key are still taken.")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


# --- Stats.add ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("task", PROBE_KEYS)
def test_add_refuses_a_padded_task_key_and_adds_nothing(task):
    stats = Stats()
    with pytest.raises(ValueError) as info:
        stats.add(task, CHEAP, 95, 100, input_tokens=10, output_tokens=5)
    assert str(info.value) == PADDED_WORDS + repr(task)
    assert stats.items() == [] and stats.get(task, CHEAP) == (0, 0) and stats.tokens(task, CHEAP) == (0, 0, 0)


def test_the_probe_words_in_full():
    with pytest.raises(ValueError) as info:
        Stats().add(" judge", CHEAP, 95, 100)
    assert str(info.value) == "task must have no white space at either end, got ' judge'"


def test_the_task_is_checked_before_the_model_and_the_counts():
    with pytest.raises(ValueError, match="^task must have no white space at either end, got 'judge '$"):
        Stats().add("judge ", None, -1, 0)
    with pytest.raises(ValueError, match="^task must be a non-empty string, got ''$"):  # v1.1095's words kept
        Stats().add("", " x", 1, 2)
    with pytest.raises(ValueError, match="^task must be a non-empty string, got 5$"):
        Stats().add(5, CHEAP, 1, 2)
    with pytest.raises(ValueError, match="^model_id must be a non-empty string, got None$"):
        Stats().add("judge", None, 1, 2)


def test_a_str_subclass_keeps_v1_1095s_words_padded_or_not():
    class Name(str):
        pass
    with pytest.raises(ValueError) as info:
        Stats().add(Name(" judge"), CHEAP, 1, 2)
    assert str(info.value) == "task must be a non-empty string, got ' judge' of type Name"


@pytest.mark.parametrize("task", TAKEN_KEYS)
def test_a_key_the_rule_allows_is_kept_by_a_save_and_a_load(tmp_path, task):
    stats = Stats()
    stats.add(task, CHEAP, 9, 10)
    path = tmp_path / "s.json"
    stats.save(path)
    loaded = Stats.load(path)
    assert loaded.get(task, CHEAP) == (9, 10) and loaded.items() == stats.items() == [((task, CHEAP), (9, 10))]


def test_a_padded_model_key_is_refused_from_v1_1200():
    # named test_a_padded_model_key_is_still_taken until v1.1200 (row STATSKEY1), which refuses it (4.3 v1.1200)
    for model in (" fiction/cheap", "fiction/cheap "):
        stats = Stats()
        with pytest.raises(ValueError) as info:
            stats.add("judge", model, 9, 10)
        assert str(info.value) == "model_id must have no white space at either end, got " + repr(model) and stats.items() == []


def test_merge_meets_no_padded_key():
    left, right = Stats(), Stats()
    left.add("judge", CHEAP, 1, 2)
    with pytest.raises(ValueError, match="^task must have no white space at either end, got 'judge '$"):
        right.add("judge ", CHEAP, 3, 4)
    right.add("judge", CHEAP, 3, 4)
    assert left.merge(right).items() == [(("judge", CHEAP), (4, 6))]


def test_get_reads_nothing_for_a_padded_key():
    stats = Stats()
    stats.add("judge", CHEAP, 9, 10)
    assert stats.get(" judge", CHEAP) == (0, 0) and stats.get("judge ", CHEAP) == (0, 0)


# --- Stats.load ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("task", [" judge", "judge ", "judge@hard ", "judge\t", " "])
def test_load_refuses_a_padded_task_naming_the_file_and_the_row(tmp_path, task):
    row = {"task": task, "model": CHEAP, "successes": 95, "trials": 100}
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"stats": [{"task": "judge", "model": STRONG, "successes": 1, "trials": 2}, row]}),
                    encoding="utf-8")
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert str(info.value) == f"{path}: task must have no white space at either end: {row!r}"


def test_load_checks_the_padded_task_before_the_counts_and_after_v1_1095s_check(tmp_path):
    path = tmp_path / "s.json"
    bad_counts = {"task": "judge ", "model": CHEAP, "successes": "x", "trials": 2.5}
    path.write_text(json.dumps({"stats": [bad_counts]}), encoding="utf-8")
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert str(info.value) == f"{path}: task must have no white space at either end: {bad_counts!r}"
    no_trials = {"task": "judge ", "model": CHEAP, "successes": 1}  # the four required keys come first (review
    path.write_text(json.dumps({"stats": [no_trials]}), encoding="utf-8")  # iter-1121 nit 1)
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert str(info.value) == f"{path}: stats row missing 'trials': {no_trials!r}"
    no_model = {"task": "judge ", "model": "", "successes": 1, "trials": 2}
    path.write_text(json.dumps({"stats": [no_model]}), encoding="utf-8")
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert str(info.value) == f"{path}: task and model must be non-empty strings: {no_model!r}"


@pytest.mark.parametrize("task", ["judge task@hard", "judge task"])  # judge@ hard and judge @hard until v1.1133
def test_load_takes_inner_white_space(tmp_path, task):
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"stats": [{"task": task, "model": CHEAP, "successes": 1, "trials": 2}]}),
                    encoding="utf-8")
    assert Stats.load(path).items() == [((task, CHEAP), (1, 2))]


# --- routing --------------------------------------------------------------------------------------------------------

def test_the_probes_select_control_routes_to_the_cheap_model():
    stats = Stats()
    stats.add("judge", CHEAP, 95, 100)
    stats.add("judge", STRONG, 99, 100)
    assert Router(REG, {"judge": Task(name="judge", bar=0.7)}, stats).select("judge").primary == CHEAP


def test_a_task_named_with_an_at_and_inner_white_space_routes_on_its_counts():
    # judge @hard until v1.1133 (row STKEY3), which refuses white space beside an @; judge task@hard holds it away
    stats = Stats()
    stats.add("judge task@hard", CHEAP, 95, 100)
    stats.add("judge task@hard", STRONG, 99, 100)
    task = Task(name="judge task@hard", bar=0.7)
    assert Router(REG, {"judge task@hard": task}, stats).select("judge task@hard").primary == CHEAP


# --- other writers ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("row", [{"task": " t", "model": "m/x", "correct": True},
                                 {"task": "t ", "model": "m/x", "correct": True, "slice": "hard"},
                                 {"task": "t\t", "model": "m/x", "prediction": "a", "gold": "a", "item": "i"},
                                 # its rerun path (review iter-1121 should-fix 2): rerun 0 adds to the Stats, a
                                 # later rerun to a scratch Stats, and each runs .add's checks
                                 {"task": "t ", "model": "m/x", "correct": True, "item": "i", "rerun": 0},
                                 {"task": "t ", "model": "m/x", "correct": True, "item": "i", "rerun": 1}])
def test_calibrate_from_results_refuses_a_padded_task_naming_the_row(row):
    # named test_calibrate_from_results_refuses_a_padded_task_in_adds_words until v1.1203 (row CAL2), which names the row (4.3 v1.1203)
    with pytest.raises(ValueError) as info:
        calibrate_from_results([{"task": "t", "model": "m/x", "correct": True}, row])
    assert str(info.value) == "'task' " + PADDED_WORDS[len("task "):] + repr(row["task"]) + ": " + repr(row)


def test_calibrate_from_results_takes_a_sliced_row_on_a_plain_task():
    stats = calibrate_from_results([{"task": "t", "model": "m/x", "correct": True, "slice": "hard"}])
    assert stats.items() == [(("t", "m/x"), (1, 1)), (("t@hard", "m/x"), (1, 1))]


def test_item_outcomes_refuses_a_padded_task_naming_the_row():
    # named test_item_outcomes_refuses_a_padded_task_in_adds_words until v1.1203 (row CAL2), which names the row (4.3 v1.1203)
    row = {"task": " t", "model": "m/x", "item": "i", "correct": True}
    with pytest.raises(ValueError) as info:
        item_outcomes([row], dataset_sha256="0" * 64)
    assert str(info.value) == "'task' must have no white space at either end, got ' t': " + repr(row)


def test_evaluate_refuses_a_padded_matrix_task_in_adds_words():
    outcomes = [Outcome(" t", str(i), CHEAP, True, 0.1) for i in range(30)]
    with pytest.raises(ValueError) as info:
        evaluate(outcomes, bars=[0.5], seeds=[0])
    assert str(info.value) == "task must have no white space at either end, got ' t'"
    with pytest.raises(ValueError) as info:  # restated at v1.1143 (row OUTC1): 12.1 v1.1143's check comes first
        evaluate([Outcome(5, str(i), CHEAP, True, 0.1) for i in range(30)], bars=[0.5], seeds=[0])
    assert str(info.value) == "outcome for task 5, item '0', model 'fiction/cheap': task must be a non-empty " \
                              "string, got 5"
    assert "`_routed_router` (model_routing/evaluate.py) adds a cell's counts under the matrix task before" in "\n".join(_lines())


def _delegation_matrix(task):
    right = {"fiction/big": True, "fiction/small": True, "fiction/weak": False}
    return [{"task": task, "item": f"q{i}", "model": m, "correct": right[m], "input_tokens": 1000,
             "output_tokens": 200} for i in range(1, 9) for m in right]


@pytest.mark.parametrize("task", [" work", "work "])
def test_the_delegation_evaluation_refuses_a_padded_matrix_task_in_adds_words(task):
    # review iter-1121 should-fix 1: its _calibrate adds the counts before _router builds the Task
    registry = Registry([Model("fiction/big", "large", 10.0, 40.0, 1_000_000),
                         Model("fiction/small", "small", 1.0, 4.0, 1_000_000),
                         Model("fiction/weak", "tiny", 0.1, 0.4, 1_000_000)])
    point = {"context_tokens": 0, "brief_tokens": 500, "result_tokens": 300, "carry_turns": 0,
             "inline_separate_call": False}
    run = lambda t: evaluate_delegation(_delegation_matrix(t), registry, [0.4], [point], seeds=[0, 1], min_samples=3)
    assert {cell["task"] for cell in run("work")["cells"]} == {"work"}  # the control
    with pytest.raises(ValueError) as info:
        run(task)
    assert str(info.value) == PADDED_WORDS + repr(task)
    assert "The delegation evaluation (13, `evaluate_delegation`) refuses one in `.add`'s words too" in "\n".join(_lines())


def test_a_workflows_counts_are_untouched():
    stats = Stats()
    stats.add_workflow_runs("w", [("a", CHEAP), ("b", STRONG)], 3, 4, 0.5)
    assert stats.workflow_ids() == ["w"] and stats.items() == []


# --- the code, the docs -----------------------------------------------------------------------------------------

def test_the_code_checks_the_task_by_its_own_helper():
    assert stats_module._check_task_key("judge") is None
    with pytest.raises(ValueError, match="^task must have no white space at either end, got 'judge '$"):
        stats_module._check_task_key("judge ")
    assert "_check_task_key(task)" in Path(stats_module.__file__).read_text(encoding="utf-8")


def test_the_docstring_names_the_rule():
    doc = " ".join(Stats.add.__doc__.split())
    assert "From v1.1132 ``task`` must also have no white space at either end (DESIGN 4.3 v1.1132)" in doc
    assert ("``task`` and ``model_id`` must each be a non-empty str, checked first (DESIGN 4.3 v1.1095), and a "
            "str subclass is refused." in doc)


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "_check_task_key" not in model_routing.__all__


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1132 stats task keys in a task name's form ")]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1095s_in_4_3():
    # named test_the_block_follows_v1_1095s_and_ends_4_3 until v1.1133 (row STKEY3), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - v1.1095 code and tests: ")
    assert lines[end].startswith("- v1.1133 no white space beside an `@` ")  # from v1.1133 (row STKEY3)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - v1.1132 the rule", "  - v1.1132 messages", "  - v1.1132 readers", "  - v1.1132 not in this version",
        "  - v1.1132 no major version", "  - v1.1132 unchanged", "  - v1.1132 restated in place",
        "  - v1.1132 code and tests"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    assert "`task must have no white space at either end, got <repr>`" in text
    assert "`ValueError: task must have no white space at either end, got ' judge'`" in text
    assert "`<path>: task must have no white space at either end: <row>`" in text
    assert "`task must be a non-empty string, got <value>`" in text
    assert "row STKEY3" in text and "row REG2" in text and "row CAL2's" in text
    assert "`_check_task_key(value)`" in text and "tests/test_stats_task_keys_v1_1132.py" in text


def test_v1_1095s_two_items_gain_their_restated_parentheses():
    lines = _lines()
    rule = next(x for x in lines if x.startswith("  - v1.1095 the rule: "))
    assert ("which refuse a padded one where it is read (from v1.1132 a key whose task part has white space at either "
            "end is refused, 4.3 v1.1132; " + MARK + ") (from v1.1200 ") in rule  # from v1.1200 (row STATSKEY1)
    tests = next(x for x in lines if x.startswith("  - v1.1095 code and tests: "))
    assert ("a padded key taken and kept by a save and a load (from v1.1132 a padded model key, 4.3 v1.1132; "
            + MARK + ") (to v1.1199; ") in tests  # from v1.1200 (row STATSKEY1), whose parenthesis follows
    assert sum(MARK in x for x in lines if x.startswith("  - v1.1095 ")) == 2  # and v1.1132's restated item
    other = next(x for x in lines if x.startswith("  - Other builders: `evaluate` (12.3) builds a `Task` named by "))
    assert ("where v1.1105 routed it under that name (from v1.1132 in 4.3 v1.1132's words, `_routed_router` adding a "
            "cell's counts under the task before it builds the `Task`, as the delegation evaluation's `_calibrate` "
            "adds them before `_router` builds its own, 4.3 v1.1132; " + MARK + ");") in other
    assert sum(MARK in x for x in lines) == 4  # three restated items and v1.1132's own restated item


def test_the_changelog_holds_v1_1132_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1132_and_the_status_line_leads_with_it until v1.1133 (row STKEY3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1132_and_its_clause_comes_second_in_the_status_line until v1.1136 (row TASK4),
    # whose clause made v1.1132's the line's last, and
    # test_the_changelog_holds_v1_1132_and_its_clause_ends_the_status_line until v1.1137 (row JSON6),
    # whose clause pushed v1.1132's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-73] == LINE
    assert line[-74].startswith("- v1.1131 (2026-12-26): ")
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
    assert sum(x.startswith("- v1.1132 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row STKEY3); v1.1132, " not in status and CLAUSE not in status  # from v1.1137 (row JSON6), whose clause pushed v1.1132's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row CASC1)" not in status and "; v1.1127, " not in status  # from v1.1204 (row CL1)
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
