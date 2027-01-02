"""DESIGN 4.6 v1.1105 (row HEALTH3d, review iter-1086 should-fix 1 to 3): v1.873's contract, restated in place.

To v1.1104 the contract's sentence on what the executor sets on the refusal a call raises named `.attempts`,
`.decision`, `.throttle_moves`, `.run` and `.call_id`, but neither `.deadline_cut` (7 v1.877 and v1.899) nor
`.health_moves` (7 v1.1103), and of what it reads back for the throttle record `.attempts` and `.throttle_moves`
alone, though from v1.1103 that record reads `.health_moves` on every path. Only `.call`'s route loop sets
`.health_moves`, so on the pair path, `.call_pair` and a hand-off given a `harness`, the record reads the
constructor's `()` unless the refusal holds its own. From v1.1105 the sentence names both fields and says so, and
that a refusal class that never runs `RateLimited.__init__` and holds no `.health_moves` of its own is outside the
contract: under a monitor its pair refusal ends the call in an `AttributeError`
from v1.1103, where to v1.1102 it was raised with its throttle record, and with no monitor, or through the route
loop, it is raised as before. 7 v1.1103's lead keeps its words.

No function, message or output changes: the behaviour tests here passed on v1.1103's model_routing/, and the docs tests
pinned this version's words. From v1.1113 (row HEALTH3f) the pair loop sets `.health_moves` to `()` before the
throttle record, so the pair tests here expect that class raised as itself, under a monitor with its record, and the
4.6 test pins what the restated sentence keeps (tests/test_pair_refusal_health_moves_v1_1113.py pins the rest).
"""

import inspect
import itertools
from pathlib import Path

import pytest

from model_routing import Executor, FakeProvider, RateLimited
from test_call_delegated_pair import BRIEF as PAIR_BRIEF, decide
from test_call_pair import MESSAGES as PAIR_MESSAGES, TS, harness
from test_executor_rate_limit_close import MESSAGES, _router as call_router
from test_rate_limited_health_v1_1103 import Log, _CallersLimiter
from test_select_pair import LEAVES as PAIR_LEAVES, ROOTS as PAIR_ROOTS, router as pair_router
from test_throttle_records import KEYS as V1_814_KEYS

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
FIELDS = ("attempts", "decision", "throttle_moves", "run", "call_id", "deadline_cut", "health_moves")


class _NoInit(RateLimited):
    """A refusal class of a caller's own limiter that never runs `RateLimited.__init__`, outside 4.6 v1.873's
    contract."""

    def __init__(self, model):
        Exception.__init__(self, f"{model!r} refused by the caller's store")
        self.model, self.limit, self.batch = model, "rpm_limit", False


class _RefusesEach:
    """A limiter of the caller's own (4.6 v1.873) that refuses each reservation with a new `_NoInit`."""

    def __init__(self):
        self.raised = []

    def reserve(self, model, tokens, *, batch):
        self.raised.append(_NoInit(model))
        raise self.raised[-1]

    def reserve_all(self, reservations, *, batch):
        raise AssertionError(".call reserves one model at a time (7 v1.792)")

    def close(self, model, seconds):
        raise AssertionError("no provider call is made")


def _pair_executor(path, monitor):
    limiter, counter = _CallersLimiter(_NoInit), itertools.count()
    executor = Executor(pair_router(solo=path == "call_pair"), FakeProvider({}), monitor=monitor, clock=lambda: 0.0,
                        now=lambda: TS, id_factory=lambda: f"id{next(counter)}", rate_limiter=limiter)
    if path == "call_pair":
        return limiter, lambda: executor.call_pair("t", PAIR_ROOTS, PAIR_LEAVES, PAIR_MESSAGES, harness([]))
    return limiter, lambda: executor.call_delegated(decide(), PAIR_BRIEF, harness=harness([]))


PATHS = pytest.mark.parametrize("path", ["call_pair", "call_delegated"])


@PATHS
def test_under_a_monitor_a_pair_refusal_that_never_ran_the_constructor_is_raised_with_its_record(path):
    # named test_under_a_monitor_a_pair_refusal_that_never_ran_the_constructor_ends_in_an_attribute_error until
    # v1.1113 (row HEALTH3f), whose pair loop sets `.health_moves` to `()` before the record
    log = Log()
    limiter, go = _pair_executor(path, log)
    with pytest.raises(_NoInit) as raised:
        go()
    last = limiter.raised[-1]
    assert raised.value is last and len(limiter.raised) == 3 and last.call_id == "id0"
    assert last.health_moves == () and [r["throttle_event"] for r in log.records] == ["refused"]  # from v1.1113


@PATHS
def test_with_no_monitor_that_pair_refusal_is_raised_as_before(path):
    limiter, go = _pair_executor(path, None)
    with pytest.raises(_NoInit) as raised:
        go()
    assert raised.value is limiter.raised[-1] and len(limiter.raised) == 3
    assert raised.value.call_id == "id0" and raised.value.health_moves == ()  # from v1.1113 (row HEALTH3f)
    # the pair loop sets the rest of what 4.6 names, `.deadline_cut` among them (7 v1.899; review iter-1089 nit 2)
    assert raised.value.deadline_cut == () and raised.value.attempts == () and len(raised.value.throttle_moves) == 3


@pytest.mark.parametrize("monitored", [True, False], ids=["monitor", "no monitor"])
def test_through_the_route_loop_that_refusal_is_raised_as_itself(monitored):
    limiter, log, counter = _RefusesEach(), Log(), itertools.count()
    executor = Executor(call_router(), FakeProvider({}), monitor=log if monitored else None, clock=lambda: 0.0,
                        now=lambda: TS, id_factory=lambda: f"id{next(counter)}", rate_limiter=limiter)
    with pytest.raises(_NoInit) as raised:
        executor.call("o", MESSAGES)
    exc = raised.value
    assert exc is limiter.raised[-1] and [r.model for r in limiter.raised] == ["f/a", "f/b"]
    assert exc.health_moves == () and exc.deadline_cut == () and exc.call_id == "id0"  # the route loop sets them
    if not monitored:
        assert log.records == []
        return
    [record] = log.records
    assert list(record) == [key for key in V1_814_KEYS if key != "policy"] and "health_moves" not in record
    assert (record["throttle_event"], record["attempts"], record["call_id"]) == ("refused", 0, "id0")


def test_the_constructor_sets_each_field_the_contract_names():
    refusal = RateLimited("f/a", "rpm_limit", False, 1, 1.0)
    assert {name: getattr(refusal, name) for name in FIELDS} == {
        "attempts": (), "decision": None, "throttle_moves": (), "run": None, "call_id": None, "deadline_cut": (),
        "health_moves": ()}
    source = inspect.getsource(Executor)
    assert source.count("limited.health_moves = ") == 2  # the route loop (7 v1.1103) and the pair loop (7 v1.1113)
    assert source.count("limited.deadline_cut = ") == 2  # the route loop (7 v1.877) and the pair loop (7 v1.899)
    assert source.count("[dict(move) for move in limited.health_moves]") == 1  # the throttle record (8.1 v1.1103)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _plain(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


SAID = ("it sets `.attempts`, `.decision`, `.throttle_moves`, `.run`, `.call_id`, `.deadline_cut` and `.health_moves` "
        "on the one a call raises (7 v1.793, v1.798, v1.813, v1.877, v1.899 and v1.1103) and reads some back, "
        "`.attempts`, `.throttle_moves` and `.health_moves` for the throttle record (7 v1.814 and v1.1103) and in "
        "`.call_workflow` `.decision` of any that reaches it",
        "the constructor's None and `()` until a call sets them (7 v1.798; restated at v1.875, review iter-786 nit 1); "
        "`.call`'s route loop sets `.health_moves` to the call's skips (7 v1.1103)",  # from v1.1113 (row HEALTH3f)
        "at v1.1105, row HEALTH3d, review iter-1086 should-fix 1 to 3, the sentence gained `.deadline_cut` and "
        "`.health_moves`; 7 v1.1103's lead keeps its words, since it states what a call sets and this contract what a "
        "limiter of the caller's own keeps); a pair of a reserving harness")  # from v1.1113 (row HEALTH3f)


def test_design_4_6_v1_873_names_both_fields():
    # named test_design_4_6_v1_873_names_both_fields_and_the_pair_paths_reliance_on_the_constructor until v1.1113
    # (row HEALTH3f), whose restated sentence says the pair loop sets `.health_moves`
    lines = _lines()
    start = next(i for i, x in enumerate(lines) if x.startswith("### 4.6 Budgets "))
    stop = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("### 4.7 "))
    [at] = [i for i in range(start, stop) if lines[i].startswith("  - v1.873 a limiter of the caller's own (row ")]
    line = lines[at]
    assert at == stop - 2 - 10 - 10 and lines[stop - 1] == ""  # from v1.1195 (row RL1), v1.1195's block of ten lines
    # follows it, and from v1.1199 (row RL2) v1.1199's block of ten lines follows that and ends 4.6, so it is
    # v1.786's last sub-bullet
    assert lines[at + 11].startswith("- v1.1199 a `RateLimiter` method's `model` ")  # from v1.1199 (row RL2)
    assert lines[at + 1].startswith("- v1.1195 a `RateLimiter` key ")
    for said in SAID:
        assert line.count(said) == 1, said[:80]
    assert "`.run` and `.call_id` on the one a call raises (7 v1.793, v1.798 and v1.813)" not in line  # v1.873's
    assert "`.attempts` and `.throttle_moves` for the throttle record (7 v1.814)" not in line
    assert "only `.call`'s route loop sets `.health_moves` (7 v1.1103)" not in line  # v1.1105's, gone from v1.1113
    assert _plain(line) and len(line.encode("utf-8")) <= 6_000
    seven = lines[next(i for i, x in enumerate(lines) if x.startswith("## 7. Execution with fallback")):
                  next(i for i, x in enumerate(lines) if x.startswith("## 8. Monitoring"))]
    [lead] = [x for x in seven if x.startswith("- v1.1103 a skip kept on a closing `RateLimited` (row HEALTH3, ")]
    # 7 v1.1103's lead keeps its words, which tests/test_rate_limited_health_v1_1103.py pins (review iter-1089 nit 4)
    assert "AttributeError" not in lead and "v1.1105" not in lead


LINE = ("- v1.1105 (2026-12-24): docs and tests (4.6, row HEALTH3d, review iter-1086 should-fix 1 to 3). DESIGN 4.6 "
        "v1.873's contract names `.deadline_cut` and `.health_moves` among the fields the executor sets on a refusal "
        "and `.health_moves` among those its throttle record reads back, and says a refusal class that never runs "
        "`RateLimited.__init__` and holds no `.health_moves` of its own is outside it, its pair refusal ending in "
        "an `AttributeError` under a monitor from v1.1103. No function, message or output changes.")
CLAUSE = ("v1.1105, docs and tests: DESIGN 4.6 v1.873's contract names `.deadline_cut` and `.health_moves` among the "
          "fields the executor sets on a refusal and `.health_moves` among those the throttle record reads back, and "
          "says a refusal class that never runs `RateLimited.__init__` and holds no `.health_moves` of its own ends a "
          "pair call under a monitor in an `AttributeError` from v1.1103 (row HEALTH3d)")


def test_the_changelog_holds_v1_1105_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1105_and_the_status_line_leads_with_it until v1.1106 (row TASKN1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1105_and_its_clause_comes_second_in_the_status_line until v1.1109 (row BUD2),
    # whose clause made v1.1105's the line's last, and
    # test_the_changelog_holds_v1_1105_and_its_clause_ends_the_status_line until v1.1110 (row TASKN2),
    # whose clause pushed v1.1105's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-100] == LINE
    assert line[-101].startswith("- v1.1104 (2026-12-24): ")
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
    assert sum(x.startswith("- v1.1105 ") for x in line) == 1
    assert _plain(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    # the newest version leads (each version moves this pin)
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "(row TASKN1); v1.1105, " not in status and CLAUSE not in status  # from v1.1110 (row TASKN2), whose clause pushed v1.1105's off
    # from v1.1195 (row RL1)
    assert status.endswith("(row STATSKEY1)" + END) and "(row FAM1)" not in status and "; v1.1100, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1101, " not in status and "(row CAL3d)" not in status  # from v1.1106 (row TASKN1)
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
    assert status.count("; v1.") == 4 and _plain(status) and len(status.encode("utf-8")) <= 6000
