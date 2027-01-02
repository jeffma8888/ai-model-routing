"""DESIGN 5.2 v1.1082 (row ROUTER1, SCOUT iter 1060 probe): ``Router`` refuses, when it is built, a ``tasks`` entry
whose key is not its task's ``name`` or whose value is no ``Task``, and a ``registry``, ``tasks``, ``stats`` or
``priors`` of the wrong type, each with a ``ValueError``; a subclass of each passes, and a later change to the
caller's mapping is read unchecked."""
import dataclasses
import re
from pathlib import Path
from types import MappingProxyType

import pytest

from model_routing import (Completion, Executor, FakeProvider, Model, Monitor, Priors, Registry, Router, Stats, Task,
                           load_tasks)
from model_routing.delegation import _PerCallRouter, _WorkCallsRouter

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
DATA = ROOT / "model_routing" / "data"
END = "; earlier versions are in CHANGELOG.md)"


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _registry():
    return Registry([Model(id="fiction/cheap", family="small", price_in=1.0, price_out=2.0, context_window=8000),
                     Model(id="fiction/mid", family="medium", price_in=3.0, price_out=6.0, context_window=8000)])


def _task(name="judge", **kw):
    return Task(name=name, bar=0.7, min_samples=10, expected_input_tokens=1000, expected_output_tokens=200, **kw)


def _stats():
    """The probe's stats: `judge` clears on fiction/cheap, `other` only on fiction/mid."""
    stats = Stats()
    stats.add("judge", "fiction/cheap", 90, 100)
    stats.add("other", "fiction/cheap", 1, 100)
    stats.add("other", "fiction/mid", 99, 100)
    return stats


JUDGE = _task()
REFUSED = [
    ("registry 5", lambda: (5, {"judge": JUDGE}, _stats(), None), "registry must be a Registry, got int"),
    ("registry list", lambda: (list(_registry().models), {"judge": JUDGE}, _stats(), None),
     "registry must be a Registry, got list"),
    ("tasks 5", lambda: (_registry(), 5, _stats(), None), "tasks must be a mapping of task name to Task, got int"),
    ("tasks list", lambda: (_registry(), [JUDGE], _stats(), None),
     "tasks must be a mapping of task name to Task, got list"),
    ("tasks None", lambda: (_registry(), None, _stats(), None),
     "tasks must be a mapping of task name to Task, got NoneType"),
    ("value 5", lambda: (_registry(), {"judge": 5}, _stats(), None), "tasks['judge'] must be a Task, got int"),
    ("value dict", lambda: (_registry(), {"judge": dataclasses.asdict(JUDGE)}, _stats(), None),
     "tasks['judge'] must be a Task, got dict"),
    ("key other", lambda: (_registry(), {"other": JUDGE}, _stats(), None),
     "tasks key 'other' is not its task's name 'judge'"),
    ("key 5", lambda: (_registry(), {5: JUDGE}, _stats(), None), "tasks key 5 is not its task's name 'judge'"),
    ("key padded", lambda: (_registry(), {" judge": JUDGE}, _stats(), None),
     "tasks key ' judge' is not its task's name 'judge'"),
    ("stats 5", lambda: (_registry(), {"judge": JUDGE}, 5, None), "stats must be a Stats, got int"),
    ("stats dict", lambda: (_registry(), {"judge": JUDGE}, {}, None), "stats must be a Stats, got dict"),
    ("priors 5", lambda: (_registry(), {"judge": JUDGE}, _stats(), 5), "priors must be None or a Priors, got int"),
    ("priors dict", lambda: (_registry(), {"judge": JUDGE}, _stats(), {}),
     "priors must be None or a Priors, got dict"),
]


@pytest.mark.parametrize("label, args, words", REFUSED, ids=[r[0] for r in REFUSED])
def test_each_probe_case_is_refused_when_the_router_is_built_with_its_words(label, args, words):
    with pytest.raises(ValueError) as info:
        Router(*args())
    assert str(info.value) == words


@pytest.mark.parametrize("label, args, words", REFUSED, ids=[r[0] for r in REFUSED])
def test_a_refused_router_sets_no_attribute(label, args, words):
    router = Router.__new__(Router)
    with pytest.raises(ValueError, match="^" + re.escape(words) + "$"):  # re.escape from v1.1083 (row ROUTER1a)
        router.__init__(*args())
    assert vars(router) == {}


def test_the_checks_come_in_argument_order_and_the_entries_in_the_mappings_order():
    def words(*args):
        with pytest.raises(ValueError) as info:
            Router(*args)
        return str(info.value)
    assert words(5, 5, 5, 5) == "registry must be a Registry, got int"
    assert words(_registry(), 5, 5, 5) == "tasks must be a mapping of task name to Task, got int"
    assert words(_registry(), {"judge": 5, "other": JUDGE}, 5, 5) == "tasks['judge'] must be a Task, got int"
    assert words(_registry(), {"other": JUDGE, "judge": 5}, 5, 5) == "tasks key 'other' is not its task's name 'judge'"
    assert words(_registry(), {"judge": JUDGE}, 5, 5) == "stats must be a Stats, got int"


def test_the_probes_router_is_refused_before_any_executor_so_no_provider_call_or_record():
    calls = []
    provider = FakeProvider({"fiction/cheap": lambda m: calls.append("cheap") or Completion("ok", 3, 1),
                             "fiction/mid": lambda m: calls.append("mid") or Completion("ok", 3, 1)})
    monitor = Monitor()
    with pytest.raises(ValueError, match=r"^tasks key 'other' is not its task's name 'judge'$"):
        Executor(Router(_registry(), {"other": JUDGE}, _stats()), provider, monitor=monitor)
    assert calls == [] and monitor.records == []
    # keyed by its name, the task `other` routes on its own trials, and `judge` on its own
    other = Executor(Router(_registry(), {"other": _task("other")}, _stats()), provider, monitor=monitor)
    result = other.call("other", [{"role": "user", "content": "x"}])
    assert (result.model, monitor.records[-1]["task"]) == ("fiction/mid", "other")
    assert Router(_registry(), {"judge": JUDGE}, _stats()).select("judge").primary == "fiction/cheap"


def test_a_subclass_of_each_argument_a_read_only_mapping_an_empty_one_and_priors_are_taken():
    class MyRegistry(Registry):
        pass

    class MyStats(Stats):
        pass

    class MyPriors(Priors):
        pass

    @dataclasses.dataclass(frozen=True)
    class MyTask(Task):
        pass
    stats = _stats()
    mine = MyStats()
    mine.add("judge", "fiction/cheap", 90, 100)
    task = MyTask(**{f.name: getattr(JUDGE, f.name) for f in dataclasses.fields(Task)})
    router = Router(MyRegistry(_registry().models), {"judge": task}, mine, MyPriors({}))
    assert router.select("judge").primary == "fiction/cheap"
    proxy = MappingProxyType({"judge": JUDGE})
    assert Router(_registry(), proxy, stats).tasks is proxy
    assert Router(_registry(), proxy, stats).select("judge").primary == "fiction/cheap"
    assert Router(_registry(), {"judge": dataclasses.replace(JUDGE, bar=0.5)}, stats, Priors({})).select(
        "judge").primary == "fiction/cheap"
    empty = Router(_registry(), {}, stats)
    with pytest.raises(KeyError, match="unknown task: 'judge'"):
        empty.select("judge")


def test_tasks_is_the_callers_mapping_so_a_later_change_is_read_unchecked():
    tasks = {"judge": JUDGE}
    router = Router(_registry(), tasks, _stats())
    assert router.tasks is tasks
    tasks["other"] = JUDGE
    decision = router.select("other")
    assert (decision.primary, decision.task) == ("fiction/cheap", "judge")


def test_the_bundled_registry_with_the_example_tasks_and_the_delegation_sub_routers_build():
    registry = Registry.load(DATA / "models.json")
    tasks = load_tasks(DATA / "example_tasks.json")
    assert tasks and all(key == task.name for key, task in tasks.items())
    router = Router(registry, tasks, Stats())
    assert router.tasks is tasks
    small = Router(_registry(), {"judge": JUDGE}, _stats())
    per_call = _PerCallRouter(small, JUDGE, dataclasses.replace(JUDGE, expected_input_tokens=1500), small.stats)
    work_calls = _WorkCallsRouter(small, JUDGE, 100, 2)
    assert list(per_call.tasks) == list(work_calls.tasks) == ["judge"]
    assert work_calls.tasks["judge"].expected_input_tokens == 100 + 2 * 1000 + 200


# --- the spec ---------------------------------------------------------------------------------------------------------

def _block():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    start = next(i for i, x in enumerate(lines) if x.startswith("- v1.1082 "))
    end = next(i for i in range(start + 1, len(lines)) if not lines[i].startswith("  - "))  # from v1.1091 (row EXCL1)
    return lines[start:end], lines[start - 1]


def test_the_v1_1082_block_comes_after_v1_806s_bullet_and_before_v1_1091s_block():
    # named test_design_5_2_ends_with_the_v1_1082_block_before_5_3 until v1.1091 (row EXCL1), whose block
    # follows it
    block, before = _block()
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    assert lines[lines.index(block[-1]) + 1].startswith("- v1.1091 `exclude_models` checked where it is read ")
    assert before.startswith("- v1.806 batch cache prices (row CACHE6, part CACHE6a; 4.1 v1.806): ")
    assert len(block) == 7 and all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in block)
    assert block[0].startswith("- v1.1082 a router's tasks keyed by their names (row ROUTER1, SCOUT iter 1060 probe; ")
    heads = ["  - Checks, ", "  - The rule: ", "  - A later change: ",
             "  - The other entry points that take a `tasks` mapping: ", "  - Changed: ",
             "  - Tests (tests/test_router_tasks_v1_1082.py): "]
    assert all(x.startswith(head) for x, head in zip(block[1:], heads))
    text = DESIGN.read_text(encoding="utf-8")
    five_two = text[text.index("### 5.2 "):text.index("### 5.3 Choosing")]
    assert five_two.count("- v1.1082 ") == 1


def test_the_checks_item_names_every_refusal_in_the_codes_words():
    checks = _block()[0][1]
    for label, args, words in REFUSED:
        head = words.split(", got ")[0] if ", got " in words else None
        if head is not None and head.startswith("tasks["):
            head = "must be a Task"
        if head is not None:
            assert head in checks, label
    assert "`tasks key <key repr> is not its task's name <name repr>`" in checks
    assert "before any attribute is set, in argument order" in checks


def test_the_changelog_holds_v1_1082_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1082_and_the_status_line_leads_with_it until v1.1083 (row ROUTER1a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1082_and_its_clause_comes_second_in_the_status_line until v1.1086 (row EXEC1a),
    # whose clause made v1.1082's the line's last, and
    # test_the_changelog_holds_v1_1082_and_its_clause_ends_the_status_line until v1.1087 (row EXEC1b),
    # whose clause pushed v1.1082's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-123].startswith("- v1.1082 (2026-12-22): spec, code and tests (5.2, row ROUTER1, SCOUT iter 1060 probe). ")
    assert line[-124].startswith("- v1.1081 (2026-12-22): ")
    assert line[-122].startswith("- v1.1083 (2026-12-22): ")  # from v1.1083 (row ROUTER1a)
    assert line[-121].startswith("- v1.1084 (2026-12-22): ")  # from v1.1084 (row ROUTER1b)
    assert line[-120].startswith("- v1.1085 (2026-12-22): ")  # from v1.1085 (row EXEC1)
    assert line[-119].startswith("- v1.1086 (2026-12-22): ")  # from v1.1086 (row EXEC1a)
    assert line[-118].startswith("- v1.1087 (2026-12-23): ")  # from v1.1087 (row EXEC1b)
    assert line[-117].startswith("- v1.1088 (2026-12-23): ")  # from v1.1088 (row EXEC2)
    assert line[-116].startswith("- v1.1089 (2026-12-23): ")  # from v1.1089 (row EXEC3)
    assert line[-115].startswith("- v1.1090 (2026-12-23): ")  # from v1.1090 (row EXEC3a)
    assert line[-114].startswith("- v1.1091 (2026-12-23): ")  # from v1.1091 (row EXCL1)
    assert line[-113].startswith("- v1.1092 (2026-12-23): ")  # from v1.1092 (row JSONV1)
    assert line[-112].startswith("- v1.1093 (2026-12-23): ")  # from v1.1093 (row JSONV1a)
    assert line[-111].startswith("- v1.1094 (2026-12-23): ")  # from v1.1094 (row JSONV1b)
    assert line[-110].startswith("- v1.1095 (2026-12-23): ")  # from v1.1095 (row STKEY1)
    assert line[-109].startswith("- v1.1096 (2026-12-23): ")  # from v1.1096 (row EXEC3b)
    assert line[-108].startswith("- v1.1097 (2026-12-23): ")  # from v1.1097 (row MSG1d)
    assert line[-107].startswith("- v1.1098 (2026-12-23): ")  # from v1.1098 (row CAL3c)
    assert line[-106].startswith("- v1.1099 (2026-12-23): ")  # from v1.1099 (row FAMEX1)
    assert line[-105].startswith("- v1.1100 (2026-12-23): ")  # from v1.1100 (row FAM1)
    assert line[-104].startswith("- v1.1101 (2026-12-23): ")  # from v1.1101 (row CAL3d)
    assert line[-103].startswith("- v1.1102 (2026-12-23): ")  # from v1.1102 (row STKEY1a)
    assert line[-102].startswith("- v1.1103 (2026-12-24): ")  # from v1.1103 (row HEALTH3)
    assert line[-101].startswith("- v1.1104 (2026-12-24): ")  # from v1.1104 (row HEALTH3c)
    assert line[-100].startswith("- v1.1105 (2026-12-24): ")  # from v1.1105 (row HEALTH3d)
    assert line[-99].startswith("- v1.1106 (2026-12-24): ")  # from v1.1106 (row TASKN1)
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
    assert sum(x.startswith("- v1.1082 ") for x in line) == 1
    assert _no_dash(line[-123]) and len(line[-123].encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    # restated at v1.1083 (row ROUTER1a, review iter-1061 should-fix 1), where it said "so a task is never routed on
    # another task's trials"
    clause = ("v1.1082, spec, code and tests: `Router` refuses, when it is built, a `tasks` entry whose key is not its "
              "task's `name`, so no router is built on a mapping that, as given, routes a task on another task's "
              "trials, and a `registry`, `tasks`, `stats` or `priors` of the wrong type, each with a `ValueError` "
              "(row ROUTER1)")
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert clause not in status and "; v1.1082, " not in status and "(row ROUTER1)" not in status  # from v1.1087 (row EXEC1b)
    assert status.endswith(" (row STATSKEY1)" + END)  # from v1.1204 (row CL1)
    assert "; v1.1077, " not in status and "(row TAG2)" not in status  # v1.1082's clause pushed v1.1077's off
    assert "; v1.1078, " not in status and "(row TAG1c)" not in status  # from v1.1083 (row ROUTER1a)
    assert "; v1.1081, " not in status and "(row MSG1c)" not in status  # from v1.1086 (row EXEC1a)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
