"""DESIGN 8.2 v1.1110 (row TASKN2, review iter-1092 should-fix 1; 8.2 v1.692, 5.2 v1.1082, 4.2 v1.1106):
`Monitor(..., tasks=...)` refuses an entry whose key is not its task's `name`, in 5.2 v1.1082's words, when it is
built, so a padded key no longer floors nothing and a key that names another task no longer applies the mapped
task's cache-hit floor to that task's records; the mapping's `items()` is read once and `.tasks` holds those pairs.
Committed ahead of the code (v1.1110 red commit).
"""

import inspect
import re
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

import pytest

import model_routing
from model_routing import Completion, Executor, FakeProvider, Monitor, Task
from model_routing import monitor as monitor_module
from test_record_keys import router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.1110, row TASKN2)"
CLAUSE = "v1.1110, spec, code and tests: `Monitor(..., tasks=...)` refuses an entry whose key is not its task's `name`, as a `Router` does from v1.1082, so a padded key no longer floors nothing and a key that names another task no longer applies that task's cache-hit floor to the other's records (row TASKN2)"
LINE = "- v1.1110 (2026-12-25): spec, code and tests (8.2, row TASKN2, review iter-1092 should-fix 1). `Monitor(..., tasks=...)` refuses an entry whose key is not its task's `name`, in 5.2 v1.1082's words, when it is built, so a padded key no longer floors nothing and a key that names another task no longer applies the mapped task's floor to that task's records; the mapping's `items()` is read once and `.tasks` holds those pairs."

JUDGE = Task("judge", bar=0.7, min_cache_hit_rate=0.8, cache_miss_calls=1)  # the probe's task
OTHER = Task("other", bar=0.7, min_cache_hit_rate=0.8, cache_miss_calls=1)
REC = {"call_id": "c1", "task": "judge", "model": "fiction/cheap", "input_tokens": 10, "cached_input_tokens": 0}


class Name(str):
    pass


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _words(key, name):
    return f"tasks key {key!r} is not its task's name {name!r}"


def _refused(tasks, **kwargs):
    with pytest.raises(ValueError) as raised:
        Monitor(tasks=tasks, **kwargs)
    assert type(raised.value) is ValueError
    return str(raised.value)


def _flags(monitor, task):
    monitor.record(dict(REC, task=task))
    return [r.get("anomaly") for r in monitor.records[-2:]] == [None, "cache_miss"]


# --- the probe's two monitors -----------------------------------------------------------------------------------

def test_a_key_that_names_another_task_is_refused_and_no_file_is_written(tmp_path):
    path = tmp_path / "calls.jsonl"
    with pytest.raises(ValueError) as raised:
        Monitor(path, tasks={"other": JUDGE})
    assert str(raised.value) == "tasks key 'other' is not its task's name 'judge'"
    assert not path.exists()


@pytest.mark.parametrize("key", [" judge ", "judge ", " judge", "\tjudge", "judge\n", "", " ", "Judge", "judge task",
                                 "other"])
def test_a_key_that_is_not_its_tasks_name_is_refused_in_the_routers_words(key):
    assert _refused({key: JUDGE}) == _words(key, "judge")


def test_the_padded_key_of_the_probe_is_refused_by_its_words():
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
    assert Monitor(tasks=make({"judge": JUDGE})).tasks == {"judge": JUDGE}


# --- the order of the checks --------------------------------------------------------------------------------------

def test_v1_692s_type_check_comes_first():
    words = "tasks must be None or a mapping of str to Task, got dict"
    assert _refused({"other": JUDGE, "x": 5}) == words
    assert _refused({"other": JUDGE, 5: OTHER}) == words


def test_the_key_check_comes_before_the_on_anomaly_and_raise_write_errors_checks():
    assert _refused({"other": JUDGE}, on_anomaly=5) == _words("other", "judge")
    assert _refused({"other": JUDGE}, raise_write_errors="yes") == _words("other", "judge")


def test_keep_records_is_still_checked_before_tasks():
    assert _refused({"other": JUDGE}, keep_records="no") == "keep_records must be a bool, got 'no'"


# --- what is taken --------------------------------------------------------------------------------------------------

def test_a_key_that_is_its_tasks_name_is_taken_and_flags_that_tasks_records():
    monitor = Monitor(tasks={"judge": JUDGE, "other": OTHER})
    assert monitor.tasks == {"judge": JUDGE, "other": OTHER}
    assert _flags(monitor, "judge") and _flags(monitor, "other")
    assert monitor.records[1]["task"] == "judge" and monitor.records[3]["task"] == "other"


def test_a_key_no_router_holds_is_taken_and_floors_nothing_else():
    monitor = Monitor(tasks={"nobody": Task("nobody", 0.5, min_cache_hit_rate=0.5, cache_miss_calls=1)})
    monitor.record(dict(REC))
    assert [r.get("anomaly") for r in monitor.records] == [None]


def test_a_str_subclass_key_equal_to_its_tasks_name_is_taken_as_a_router_takes_one():
    monitor = Monitor(tasks={Name("judge"): JUDGE})
    assert _flags(monitor, "judge")


def test_an_empty_mapping_and_none_are_taken():
    assert Monitor(tasks={}).tasks == {}
    assert Monitor().tasks is None


# --- read once ------------------------------------------------------------------------------------------------------

class TwoFaced(Plain):
    """Its ``items()`` lists one pair and its ``[]`` answers another task; ``items()`` calls are counted."""

    def __init__(self, listed, answered):
        super().__init__(listed)
        self.answered = answered
        self.calls = 0

    def __getitem__(self, key):
        return self.answered

    def items(self):
        self.calls += 1
        return iter(list(self._pairs.items()))  # a one-shot iterator: a second read would find it spent


def test_the_pairs_are_read_once_and_held_as_checked():
    tasks = TwoFaced({"judge": JUDGE}, OTHER)
    monitor = Monitor(tasks=tasks)
    assert tasks.calls == 1
    assert monitor.tasks == {"judge": JUDGE}
    assert _flags(monitor, "judge")
    assert not _flags(monitor, "other")


def test_a_listed_pair_that_is_refused_is_refused_whatever_its_brackets_answer():
    tasks = TwoFaced({"other": JUDGE}, OTHER)
    assert _refused(tasks) == _words("other", "judge")
    assert tasks.calls == 1


def test_the_callers_later_change_is_not_read_and_a_later_entry_in_dot_tasks_is_read_unchecked():
    tasks = {"judge": JUDGE}
    monitor = Monitor(tasks=tasks)
    tasks["x"] = OTHER
    assert monitor.tasks == {"judge": JUDGE}
    monitor.tasks["x"] = OTHER  # put into .tasks after the build: read and not checked (5.2 v1.1083 for a router)
    assert _flags(monitor, "x")
    assert monitor.records[-1]["task"] == "x"


# --- end to end -----------------------------------------------------------------------------------------------------

def test_a_monitor_on_a_routers_tasks_is_taken_and_watches_its_calls():
    route = router(min_cache_hit_rate=0.5, cache_miss_calls=1)
    monitor = Monitor(tasks=route.tasks)
    provider = FakeProvider({"x/small": lambda messages: Completion("ok", 1000, 200, cached_input_tokens=0)})
    executor = Executor(route, provider, monitor=monitor, now=lambda: "2026-12-25T00:00:00Z", id_factory=lambda: "c")
    executor.call("t", [{"role": "user", "content": "hi"}])
    assert [r.get("anomaly") for r in monitor.records] == [None, "cache_miss"]
    route.tasks["u"] = route.tasks["t"]  # an entry a router reads unchecked after its build (5.2 v1.1083)
    assert _refused(route.tasks) == _words("u", "t")


# --- code and docs --------------------------------------------------------------------------------------------------

def test_the_code_reads_the_items_once_and_says_so():
    source = inspect.getsource(Monitor.__init__)
    assert source.count("tasks.items()") == 1 and "dict(tasks)" not in source and "dict(pairs)" in source
    doc = " ".join(Monitor.__doc__.split())
    assert ("From v1.1110 (DESIGN 8.2) each key of ``tasks`` is its task's ``name``, as a ``Router`` asks (5.2 "
            "v1.1082), else a ``ValueError`` when the monitor is built, and the mapping's ``items()`` is read once, so "
            "``.tasks`` holds the pairs checked.") in doc
    assert monitor_module.Monitor is Monitor


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1110 a monitor's tasks keyed by their names ")]
    end = at + 1
    while lines[end].startswith("  - "):
        end += 1
    return lines, at, end


def test_the_block_follows_v1_692s_and_precedes_v1_951():
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Not in this version: the anomaly count in `report` and the CLI (row CACHE2b, ")
    assert lines[end].startswith("- v1.951 a log write that fails (row LOG3; ")
    text = "\n".join(lines)
    assert text.index("\n### 8.2 ") < text.index("\n" + lines[at] + "\n") < text.index("\n### 8.3 ")
    heads = [x.split(":", 1)[0] for x in lines[at + 1:end]]
    assert heads == ["  - Rule", "  - Read once", "  - Order", "  - Message", "  - Changed", "  - Unchanged",
                     "  - Not in this version", "  - Restated in place", "  - Code", "  - Tests"]
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in lines[at:end])
    assert sum(x.startswith("- v1.1110 ") for x in lines) == 1


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    block = "\n".join(lines[at:end])
    assert "`tasks key <key repr> is not its task's name <name repr>`" in block
    assert "is refused as `" + _refused({"other": Task("judge", 0.7)}) + "` and writes no file" in block
    assert "as `" + _refused({" judge ": Task("judge", 0.7)}) + "`." in block
    assert "at 785c4f43 `Monitor(tasks={\"other\": Task(\"judge\", bar=0.7, min_cache_hit_rate=0.8, " \
           "cache_miss_calls=1)})`" in lines[at]
    assert "(row TASKN3)" in block and "tests/test_monitor_task_keys_v1_1110.py" in block


def test_the_restated_sentences():
    lines = _lines()
    [checks] = [x for x in lines if x.startswith("  - Checks, each a `ValueError`: at construction, before any file "
                                                 "is opened, `tasks` not None and not a mapping of `str` keys")]
    assert checks.endswith(" as `report --cache` refuses it (8.3 v1.590). From v1.1110 also, at construction, a "
                           "`tasks` key that is not its task's `name`, in 5.2 v1.1082's words (8.2 v1.1110) " + MARK + ".")
    [other] = [x for x in lines if x.startswith("  - The other entry points that take a `tasks` mapping: ")]
    assert (" Not in this version: those three keep their checks as at v1.1081. From v1.1110 a `Monitor` "
            "refuses such a key when it is built (8.2 v1.1110), and `delegation_follow` still takes one "
            "(row TASKN3) " + MARK + ". From v1.1111 ") in other  # v1.1111 (row TASKN3) adds a last sentence
    [item] = [x for x in lines if x.startswith("  - Router, workflows and monitors: ")]
    assert item.endswith(" A `Budget`'s `task` is row BUD1. Taken at v1.1110: a `Monitor` refuses, when it is built, a "
                         "`tasks` key that is not its task's `name`, so a padded key or one that names another task is "
                         "refused there (8.2 v1.1110) " + MARK + ".")
    assert "\n".join(lines).count(MARK) == 3


def test_the_changelog_holds_v1_1110_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1110_and_the_status_line_leads_with_it until v1.1111 (row TASKN3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1110_and_its_clause_comes_second_in_the_status_line until v1.1114 (row SLICE1),
    # whose clause made v1.1110's the line's last, and
    # test_the_changelog_holds_v1_1110_and_its_clause_ends_the_status_line until v1.1115 (row SLICE2),
    # whose clause pushed v1.1110's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-95] == LINE
    assert line[-96].startswith("- v1.1109 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1110 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row TASKN3); v1.1110, " not in status and CLAUSE not in status  # from v1.1115 (row SLICE2), whose clause pushed v1.1110's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row HEALTH3d)" not in status and "; v1.1105, " not in status  # from v1.1204 (row CL1)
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
