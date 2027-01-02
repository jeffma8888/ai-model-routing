"""DESIGN 8.3 v1.1111 (row TASKN3; 8.3 v1.688, 8.2 v1.1110, 5.2 v1.1082, 4.2 v1.1106):
`delegation_follow(..., tasks=...)` refuses an entry whose key is not its task's `name`, in 5.2 v1.1082's words, before
it reads any record, so a padded key no longer drops a task's `min_delegation_follow` and a key that names another task
no longer applies that task's minimum to the other's rows; the mapping's `items()` is read once.
Committed ahead of the code (v1.1111 red commit).
"""

import inspect
import json
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

import pytest

import model_routing
from model_routing import Task, delegation_follow, load_tasks
from model_routing import monitor as monitor_module
from test_opportunities import run, write_log
from test_record_keys import router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.1111, row TASKN3)"
CLAUSE = "v1.1111, spec, code and tests: `delegation_follow(..., tasks=...)` refuses an entry whose key is not its task's `name`, as a `Monitor` does from v1.1110, so a padded key no longer drops a task's follow minimum and a key that names another task no longer applies that task's minimum to the other's rows (row TASKN3)"
LINE = "- v1.1111 (2026-12-25): spec, code and tests (8.3, row TASKN3, 8.2 v1.1110's Not in this version). `delegation_follow(..., tasks=...)` refuses an entry whose key is not its task's `name`, in 5.2 v1.1082's words, before it reads any record, so a padded key no longer drops a task's `min_delegation_follow` and a key that names another task no longer applies that task's minimum to the other's rows; `items()` is read once."

JUDGE = Task("judge", bar=0.7, min_delegation_follow=0.5)  # the probe's task
OTHER = Task("other", bar=0.7, min_delegation_follow=0.9)


class Name(str):
    pass


def rec(task="judge", actual="inline", n=1, parent="p"):
    """A mode record advised `delegate` (8.1 v1.687)."""
    return {"call_id": f"c{n}", "task": task, "parent": parent, "advised_mode": "delegate", "actual_mode": actual,
            "work_input_tokens": 10}


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _words(key, name):
    return f"tasks key {key!r} is not its task's name {name!r}"


def _refused(tasks, records=()):
    with pytest.raises(ValueError) as raised:
        delegation_follow(records, tasks=tasks)
    assert type(raised.value) is ValueError
    return str(raised.value)


def _floor(rows):
    return [(r["task"], r.get("min_delegation_follow"), r.get("below_follow"), "min_delegation_follow" in r)
            for r in rows]


# --- the probe's three mappings -------------------------------------------------------------------------------------

def test_a_key_that_names_another_task_is_refused():
    assert _refused({"other": JUDGE}, [rec("other", "delegate")]) == "tasks key 'other' is not its task's name 'judge'"


def test_a_padded_key_is_refused():
    assert _refused({" judge ": JUDGE}, [rec()]) == "tasks key ' judge ' is not its task's name 'judge'"


def test_a_key_that_is_its_tasks_name_flags_the_row_as_at_v1_1110():
    assert _floor(delegation_follow([rec()], tasks={"judge": JUDGE})) == [("judge", 0.5, True, True)]


@pytest.mark.parametrize("key", [" judge ", "judge ", " judge", "\tjudge", "judge\n", "", " ", "Judge", "judge task",
                                 "other"])
def test_a_key_that_is_not_its_tasks_name_is_refused_in_the_routers_words(key):
    assert _refused({key: JUDGE}) == _words(key, "judge")


def test_the_probe_words_of_the_spec():
    assert _refused({"other": Task("judge", 0.7)}) == "tasks key 'other' is not its task's name 'judge'"
    assert _refused({" judge ": Task("judge", 0.7)}) == "tasks key ' judge ' is not its task's name 'judge'"


def test_two_tasks_under_each_others_names_are_refused_naming_the_first():
    assert _refused({"judge": OTHER, "other": JUDGE}) == _words("judge", "other")
    assert _refused({"judge": JUDGE, "x": OTHER, "y": Task("z", 0.5)}) == _words("x", "other")


class Plain(Mapping):
    """A mapping that is no dict."""

    def __init__(self, pairs):
        self._pairs = dict(pairs)

    def __getitem__(self, key):
        return self._pairs[key]

    def __iter__(self):
        return iter(self._pairs)

    def __len__(self):
        return len(self._pairs)


@pytest.mark.parametrize("make", [MappingProxyType, Plain], ids=["proxy", "plain"])
def test_a_mapping_that_is_no_dict_is_checked_too(make):
    assert _refused(make({"other": JUDGE})) == _words("other", "judge")
    assert _floor(delegation_follow([rec()], tasks=make({"judge": JUDGE}))) == [("judge", 0.5, True, True)]


# --- the order of the checks ----------------------------------------------------------------------------------------

def test_v1_688s_type_check_comes_first_in_its_words():
    for tasks in ({"other": JUDGE, "x": 5}, {"other": JUDGE, 5: OTHER}):
        assert _refused(tasks) == f"tasks must be None or a mapping of str to Task, got {tasks!r}"


@pytest.mark.parametrize("tasks", [["judge"], "judge", 5, (("judge", JUDGE),)], ids=["list", "str", "int", "pairs"])
def test_a_tasks_that_is_no_mapping_is_refused_in_v1_688s_whole_words(tasks):
    # review iter-1097 nit 3: the non-mapping branch, pinned whole
    assert _refused(tasks, [rec()]) == f"tasks must be None or a mapping of str to Task, got {tasks!r}"


def test_the_key_check_comes_before_any_record_is_read():
    read = []

    def records():
        read.append(1)
        yield rec()

    gen = records()
    assert _refused({"other": JUDGE}, gen) == _words("other", "judge")
    assert read == []  # the generator was never started
    assert list(gen) == [rec()] and read == [1]


def test_a_bad_mode_record_after_a_bad_key_is_refused_in_the_key_words():
    bad = dict(rec(), advised_mode="maybe")
    assert _refused({"other": JUDGE}, [bad]) == _words("other", "judge")
    assert _refused({"judge": JUDGE}, [bad]) == "mode record 'c1': advised_mode must be 'inline' or 'delegate', got 'maybe'"


# --- what is taken --------------------------------------------------------------------------------------------------

def test_keys_that_are_their_tasks_names_are_taken_and_flag_their_rows():
    rows = delegation_follow([rec("judge", "inline", 1), rec("other", "delegate", 2)],
                             tasks={"judge": JUDGE, "other": OTHER})
    assert _floor(rows) == [("judge", 0.5, True, True), ("other", 0.9, False, True)]


def test_a_key_no_record_names_is_taken_and_flags_no_row():
    rows = delegation_follow([rec()], tasks={"nobody": Task("nobody", 0.5, min_delegation_follow=0.5)})
    assert _floor(rows) == [("judge", None, None, False)]


def test_a_str_subclass_key_equal_to_its_tasks_name_is_taken_as_a_router_takes_one():
    assert _floor(delegation_follow([rec()], tasks={Name("judge"): JUDGE})) == [("judge", 0.5, True, True)]


def test_an_empty_mapping_and_none_are_taken():
    assert _floor(delegation_follow([rec()], tasks={})) == [("judge", None, None, False)]
    assert _floor(delegation_follow([rec()])) == [("judge", None, None, False)]


# --- read once ------------------------------------------------------------------------------------------------------

class TwoFaced(Plain):
    """Its ``items()`` lists one pair and its ``[]`` answers another task; ``items()`` calls are counted."""

    def __init__(self, listed, answered):
        super().__init__(listed)
        self.answered = answered
        self.calls = 0

    def __getitem__(self, key):
        return self.answered

    def __contains__(self, key):
        return True

    def items(self):
        self.calls += 1
        return iter(list(self._pairs.items()))  # one-shot: iterating the returned object twice finds it spent; a
        # second call is counted


def test_the_pairs_are_read_once_and_each_rows_minimum_comes_from_them():
    tasks = TwoFaced({"judge": JUDGE}, OTHER)
    rows = delegation_follow([rec("judge", "inline", 1), rec("other", "delegate", 2)], tasks=tasks)
    assert tasks.calls == 1
    assert _floor(rows) == [("judge", 0.5, True, True), ("other", None, None, False)]


def test_a_listed_pair_that_is_refused_is_refused_whatever_its_brackets_answer():
    tasks = TwoFaced({"other": JUDGE}, OTHER)
    assert _refused(tasks) == _words("other", "judge")
    assert tasks.calls == 1


def test_a_change_to_the_callers_mapping_while_records_are_read_is_not_read():
    tasks = {"judge": JUDGE}

    def records():
        yield rec("judge", "inline", 1)
        tasks["other"] = OTHER
        yield rec("other", "delegate", 2)

    rows = delegation_follow(records(), tasks=tasks)
    assert "other" in tasks
    assert _floor(rows) == [("judge", 0.5, True, True), ("other", None, None, False)]


# --- end to end -----------------------------------------------------------------------------------------------------

def test_a_routers_tasks_are_taken_and_an_entry_added_after_its_build_with_another_key_is_refused():
    route = router(min_delegation_follow=0.5)
    assert _floor(delegation_follow([rec("t")], tasks=route.tasks)) == [("t", 0.5, True, True)]
    route.tasks["u"] = route.tasks["t"]  # an entry a router reads unchecked after its build (5.2 v1.1083)
    assert _refused(route.tasks, [rec("t")]) == _words("u", "t")


def test_report_delegation_builds_its_tasks_by_load_tasks_and_cannot_reach_the_refusal(tmp_path):
    log = write_log(tmp_path, [rec("judge", "inline", 1), rec("other", "delegate", 2)])
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": [{"name": "judge", "bar": 0.7, "min_delegation_follow": 0.5},
                                          {"name": "other", "bar": 0.7}]}), encoding="utf-8")
    assert all(key == task.name for key, task in load_tasks(path).items())  # review iter-1097 nit 2: why it cannot
    code, out, err = run(["report", "--log", log, "--delegation", "--tasks", str(path), "--json"])
    assert (code, err) == (0, "")
    assert _floor(json.loads(out)) == [("judge", 0.5, True, True), ("other", None, None, False)]


# --- code and docs --------------------------------------------------------------------------------------------------

def test_the_code_reads_the_items_once_and_says_so():
    source = inspect.getsource(delegation_follow)
    assert source.count("tasks.items()") == 1 and "tasks[task]" not in source and "dict(pairs)" in source
    assert "task in tasks" not in source
    doc = " ".join(delegation_follow.__doc__.split())
    assert ("From v1.1111 (DESIGN 8.3) each key of ``tasks`` is its task's ``name``, as a ``Router`` asks (5.2 "
            "v1.1082), else a ``ValueError`` before any record is read, and the mapping's ``items()`` is read once, so "
            "each row's minimum comes from the pairs checked.") in doc
    assert monitor_module.delegation_follow is delegation_follow


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1111 `delegation_follow`'s tasks keyed by their names ")]
    end = at + 1
    while lines[end].startswith("  - "):
        end += 1
    return lines, at, end


def test_the_block_follows_v1_688s_and_precedes_v1_692s_log_readers():
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Not in this version: `report --delegation` (row DEL2b), which v1.689 adds ")
    assert lines[end].startswith("- v1.692 anomaly records in a log (row CACHE2a, 8.1 v1.692): ")
    text = "\n".join(lines)
    assert text.index("\n### 8.3 ") < text.index("\n" + lines[at] + "\n") < text.index("\n## 9. ")
    heads = [x.split(":", 1)[0] for x in lines[at + 1:end]]
    assert heads == ["  - Rule", "  - Read once", "  - Order", "  - Message", "  - CLI", "  - Changed", "  - Unchanged",
                     "  - Restated in place", "  - Code", "  - Tests"]
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in lines[at:end])
    assert sum(x.startswith("- v1.1111 ") for x in lines) == 1


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    block = "\n".join(lines[at:end])
    assert "`tasks key <key repr> is not its task's name <name repr>`" in block
    assert "is refused as `" + _refused({"other": Task("judge", 0.7)}) + "`, and" in block
    assert "as `" + _refused({" judge ": Task("judge", 0.7)}) + "`." in block
    assert "at 25989cf1, with `judge` a `Task(\"judge\", bar=0.7, min_delegation_follow=0.5)`" in lines[at]
    assert "tests/test_delegation_follow_task_keys_v1_1111.py" in block


def test_the_restated_sentences():
    lines = _lines()
    [checks] = [x for x in lines if x.startswith("  - Checks, each a `ValueError` before any row is returned: `tasks` "
                                                 "not None and not a mapping of `str` keys to `Task` values; a mode ")]
    assert checks.endswith(" so no share is read off a record that is not a mode record of 7 v1.687. From v1.1111 also a "
                           "`tasks` key that is not its task's `name`, in 5.2 v1.1082's words, before any record is read "
                           "(8.3 v1.1111) " + MARK + ".")
    [other] = [x for x in lines if x.startswith("  - The other entry points that take a `tasks` mapping: ")]
    assert other.endswith(" and `delegation_follow` still takes one (row TASKN3) (restated at v1.1110, row TASKN2). From "
                          "v1.1111 `delegation_follow` refuses one too, before it reads any record (8.3 v1.1111) " + MARK + ".")
    [nv] = [x for x in lines if x.startswith("  - Not in this version: `delegation_follow(..., tasks=...)` (8.3) still "
                                             "takes a key that is not its task's `name` ")]
    assert nv.endswith(" as at v1.1109 (row TASKN3). Taken at v1.1111: `delegation_follow` refuses such a key before it "
                       "reads any record (8.3 v1.1111) " + MARK + ".")
    assert "\n".join(lines).count(MARK) == 3


def test_the_changelog_holds_v1_1111_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1111_and_the_status_line_leads_with_it until v1.1112 (row TASKN2a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1111_and_its_clause_comes_second_in_the_status_line until v1.1115 (row SLICE2),
    # whose clause made v1.1111's the line's last, and
    # test_the_changelog_holds_v1_1111_and_its_clause_ends_the_status_line until v1.1116 (row CI38c),
    # whose clause pushed v1.1111's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-94] == LINE
    assert line[-95].startswith("- v1.1110 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1111 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row TASKN2a); v1.1111, " not in status and CLAUSE not in status  # from v1.1116 (row CI38c), whose clause pushed v1.1111's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row TASKN1)" not in status and "; v1.1106, " not in status  # from v1.1204 (row CL1)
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
