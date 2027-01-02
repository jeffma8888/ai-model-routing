"""DESIGN 8.2 v1.1112 (row TASKN2a, review iter-1097 should-fix 1): 8.2 v1.1110's Unchanged bullet says which mappings
a monitor holds and floors as at v1.1109, one whose `items()` lists the pairs v1.1109's `dict(tasks)` copied, and that
on one whose `items()` lists another task than that copy held, `.tasks` now holds the listed task where v1.1109 held the
copied one.

A docs-and-tests version: the code is v1.1110's, so there is no red commit. To v1.1109 the constructor held
`dict(tasks)`, so a monitor built on that copy, a plain `dict`, holds and floors as a v1.1109 monitor on the mapping did;
each case the sentence names is run against it. This file also pins the sentence's place and the CHANGELOG and Status
lines.
"""

import inspect
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

import pytest

from model_routing import Monitor, Task

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.1112, row TASKN2a)"
UNCHANGED = ("  - Unchanged: a monitor built with no `tasks`, or on a mapping each of whose keys is its task's name, records "
             "and flags as at v1.1109, so every record, anomaly record and file line keeps its bytes; the demo and every "
             "evidence and research script build no monitor with `tasks`, so every evidence file and README transcript "
             "keeps its bytes; `model_routing.__all__` keeps its 93 names.")
SENTENCE = "That mapping is one whose `items()` lists the pairs v1.1109's `dict(tasks)` copied (review iter-1097 should-fix 1), such as a plain `dict`, a `types.MappingProxyType` of one, or a mapping that is no `dict` whose `keys()` and `[]` answer as its `items()` lists; on a mapping each of whose keys is its task's name whose `items()` lists other pairs than that copy held, such as a mapping that is no `dict` whose `[]` answers another task than its `items()` lists, or whose `keys()` lists other keys than its `items()`, or a `dict` subclass whose `items()` lists other pairs than it holds, v1.1109's `.tasks` held the copied pairs and v1.1110's holds the listed ones (Read once), so a task's records are floored by the task the listed pairs give its name, or by none if they give it none, where v1.1109 floored them by the task the copy gave it, or by none (tests/test_monitor_task_keys_restated_v1_1112.py) (restated at v1.1112, row TASKN2a)."
CLAUSE = "v1.1112, docs and tests: DESIGN 8.2 v1.1110's Unchanged bullet says a monitor holds and floors as at v1.1109 on a mapping whose `items()` lists the pairs v1.1109's `dict(tasks)` copied, and that on one whose `items()` lists other pairs than that copy held `.tasks` now holds the listed pairs where v1.1109 held the copied ones (row TASKN2a)"
LINE = "- v1.1112 (2026-12-25): docs and tests (8.2, row TASKN2a, review iter-1097 should-fix 1). DESIGN 8.2 v1.1110's Unchanged bullet says a monitor holds and floors as at v1.1109 on a mapping whose `items()` lists the pairs v1.1109's `dict(tasks)` copied, and that on one whose `items()` lists other pairs than that copy held, a mapping that is no `dict` whose `[]` or `keys()` answers otherwise or a `dict` subclass whose `items()` does, `.tasks` now holds the listed pairs where v1.1109 held the copied ones. No function, message or output changes."

FLOOR = Task("judge", bar=0.7, min_cache_hit_rate=0.8, cache_miss_calls=1)  # floors a cache miss
PLAIN = Task("judge", bar=0.7)  # floors nothing
OTHER = Task("other", bar=0.7, min_cache_hit_rate=0.8, cache_miss_calls=1)
REC = {"call_id": "c1", "task": "judge", "model": "fiction/cheap", "input_tokens": 10, "cached_input_tokens": 0}


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _floors(tasks, task="judge"):
    """Whether a monitor on ``tasks`` writes a cache-miss anomaly record for one attempt of ``task`` with no cached
    input token."""
    monitor = Monitor(tasks=tasks)
    monitor.record(dict(REC, task=task))
    anomalies = [r.get("anomaly") for r in monitor.records]
    assert anomalies in ([None], [None, "cache_miss"])
    return anomalies == [None, "cache_miss"]


class Plain(Mapping):
    """A mapping that is no dict, whose ``keys()`` and ``[]`` answer as its ``items()`` lists."""

    def __init__(self, pairs):
        self._pairs = dict(pairs)

    def __getitem__(self, key):
        return self._pairs[key]

    def __iter__(self):
        return iter(self._pairs)

    def __len__(self):
        return len(self._pairs)


class Answers(Plain):
    """A mapping that is no dict: its ``items()`` lists one pair and its ``[]`` answers another task."""

    def __init__(self, listed, answered):
        super().__init__(listed)
        self.answered = answered

    def __getitem__(self, key):
        return self.answered

    def items(self):
        return iter(list(self._pairs.items()))


class Keys(Plain):
    """A mapping that is no dict whose ``keys()`` lists other keys than its ``items()``, which ``Mapping`` builds on
    ``__iter__`` and ``[]``; its ``[]`` answers ``extra`` for a key it does not hold."""

    def __init__(self, held, keys, extra=None):
        super().__init__(held)
        self._keys = list(keys)
        self.extra = extra

    def keys(self):
        return list(self._keys)

    def __getitem__(self, key):
        return self._pairs[key] if key in self._pairs else self.extra


class Lists(dict):
    """A ``dict`` subclass whose ``items()`` lists other pairs than it holds."""

    def __init__(self, held, listed):
        super().__init__(held)
        self.listed = dict(listed)

    def items(self):
        return iter(list(self.listed.items()))


# --- the sentence -------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1110 a monitor's tasks keyed by their names ")]
    end = at + 1
    while lines[end].startswith("  - "):
        end += 1
    return lines, at, end


def test_v1_1110s_unchanged_bullet_ends_with_the_v1_1112_sentence():
    lines, at, end = _block()
    [unchanged] = [x for x in lines[at + 1:end] if x.startswith("  - Unchanged: ")]
    assert unchanged == UNCHANGED + " " + SENTENCE  # its earlier words keep their bytes
    assert _no_dash(unchanged) and len(unchanged.encode("utf-8")) <= 6000
    text = "\n".join(lines)
    assert text.count(SENTENCE) == 1 and text.count(MARK) == 1


def test_the_sentence_names_the_cases_and_this_file():
    for words in ("such as a plain `dict`, a `types.MappingProxyType` of one, or a mapping that is no `dict` whose "
                  "`keys()` and `[]` answer as its `items()` lists",
                  "a mapping that is no `dict` whose `[]` answers another task than its `items()` lists",
                  "or whose `keys()` lists other keys than its `items()`",
                  "a `dict` subclass whose `items()` lists other pairs than it holds",
                  "v1.1109's `.tasks` held the copied pairs and v1.1110's holds the listed ones (Read once)",
                  "or by none if they give it none",
                  "(tests/test_monitor_task_keys_restated_v1_1112.py)"):
        assert words in SENTENCE, words


def test_the_read_once_bullet_still_says_what_v1_1109_held():
    lines, at, end = _block()
    [read_once] = [x for x in lines[at + 1:end] if x.startswith("  - Read once: ")]
    assert ("To v1.1109 the type check read `items()` and `dict(tasks)` read the mapping again, by its `keys()` and "
            "`[]` for a mapping that is no `dict`") in read_once


# --- the cases, against v1.1109's copy ----------------------------------------------------------------------------

@pytest.mark.parametrize("make", [dict, MappingProxyType, Plain], ids=["dict", "proxy", "plain"])
def test_a_mapping_whose_items_list_the_copied_pairs_holds_and_floors_as_at_v1_1109(make):
    tasks = make({"judge": FLOOR})
    assert dict(tasks) == dict(tasks.items()) == {"judge": FLOOR}
    assert Monitor(tasks=tasks).tasks == dict(tasks)
    assert _floors(tasks) and _floors(dict(tasks))


def test_a_mapping_that_is_no_dict_whose_brackets_answer_another_task_holds_the_listed_one():
    tasks = Answers({"judge": FLOOR}, PLAIN)
    assert dict(tasks) == {"judge": PLAIN}  # what v1.1109 held
    assert Monitor(tasks=tasks).tasks == {"judge": FLOOR}  # the listed task, from v1.1110
    assert _floors(tasks) and not _floors(dict(tasks))


def test_the_other_way_round_the_listed_task_floors_nothing_where_the_copied_one_floored():
    tasks = Answers({"judge": PLAIN}, FLOOR)
    assert dict(tasks) == {"judge": FLOOR}
    assert Monitor(tasks=tasks).tasks == {"judge": PLAIN}
    assert not _floors(tasks) and _floors(dict(tasks))


def test_a_mapping_whose_keys_list_no_key_held_nothing_and_now_floors_the_listed_task():
    tasks = Keys({"judge": FLOOR}, keys=[])
    assert dict(tasks) == {}  # v1.1109 held no task, so floored nothing
    assert Monitor(tasks=tasks).tasks == {"judge": FLOOR}
    assert _floors(tasks) and not _floors(dict(tasks))


def test_a_mapping_whose_keys_list_another_key_floored_it_and_now_floors_it_no_more():
    tasks = Keys({"judge": FLOOR}, keys=["judge", "other"], extra=OTHER)
    assert dict(tasks) == {"judge": FLOOR, "other": OTHER}  # what v1.1109 held
    assert Monitor(tasks=tasks).tasks == {"judge": FLOOR}  # the listed pairs, from v1.1110
    assert _floors(tasks) and _floors(dict(tasks))
    assert not _floors(tasks, "other") and _floors(dict(tasks), "other")


def test_a_dict_subclass_whose_items_list_other_pairs_holds_the_listed_ones():
    tasks = Lists({"judge": PLAIN}, {"judge": FLOOR})
    assert dict(tasks) == {"judge": PLAIN}  # a dict's own entries, what v1.1109 held
    assert Monitor(tasks=tasks).tasks == {"judge": FLOOR}
    assert _floors(tasks) and not _floors(dict(tasks))


def test_the_code_is_v1_1110s():
    # this docs-and-tests version leaves the constructor as v1.1110 wrote it; a later version that changes it moves
    # these pins, as each version moves the Status pins
    source = inspect.getsource(Monitor.__init__)
    assert "pairs = tuple(tasks.items()) if isinstance(tasks, Mapping) else None" in source
    assert "self.tasks = None if tasks is None else dict(pairs)" in source
    assert "dict(tasks)" not in source


# --- the CHANGELOG and Status lines -------------------------------------------------------------------------------

def test_the_changelog_holds_v1_1112_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1112_and_the_status_line_leads_with_it until v1.1113 (row HEALTH3f),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1112_and_its_clause_comes_second_in_the_status_line until v1.1116 (row CI38c),
    # whose clause made v1.1112's the line's last, and
    # test_the_changelog_holds_v1_1112_and_its_clause_ends_the_status_line until v1.1117 (row SLICE3),
    # whose clause pushed v1.1112's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-93] == LINE
    assert line[-94].startswith("- v1.1111 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1112 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row HEALTH3f); v1.1112, " not in status and CLAUSE not in status  # from v1.1117 (row SLICE3), whose clause pushed v1.1112's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row CI38a)" not in status and "; v1.1107, " not in status  # from v1.1204 (row CL1)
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
