"""DESIGN 7 v1.1113 (row HEALTH3f, review iter-1089 nit 5): the pair loop sets `.health_moves` on its refusal.

To v1.1112 the pair loop of `.call_pair` and of a hand-off given a `harness` set `.attempts`, `.decision`,
`.throttle_moves`, `.call_id` and `.deadline_cut` on the refusal it raised, but not `.health_moves`, which the throttle
record reads from v1.1103. So under a monitor a refusal class that never ran `RateLimited.__init__` ended the call in an
`AttributeError` before any record (4.6 v1.1105 called it outside the contract), and a refusal holding a
`.health_moves` of its own put those moves on the pair's record and exception. From v1.1113 the loop sets `()` right
after `.deadline_cut` and before the record, so both are raised as a constructor-built refusal is, with v1.1102's
record, and DESIGN 4.6 v1.873's contract says so.
"""

import inspect
import itertools
from pathlib import Path

import pytest

from model_routing import Executor, FakeProvider, RateLimited
from test_call_delegated_pair import BRIEF as PAIR_BRIEF, decide
from test_call_pair import MESSAGES as PAIR_MESSAGES, TS, harness
from test_limiter_contract_fields_v1_1105 import _NoInit
from test_rate_limited_health_v1_1103 import Log, _CallersLimiter
from test_select_pair import LEAVES as PAIR_LEAVES, ROOTS as PAIR_ROOTS, router as pair_router
from test_throttle_records import KEYS as V1_814_KEYS

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
OWN = ({"entry": "f/x", "model": "f/x", "until": 99.0},)  # moves a refusal holds of its own, from no call


def _with_own(build):
    """A refusal built by ``build`` that holds ``OWN`` as its `.health_moves` before the executor sees it."""
    def make(model):
        refusal = build(model)
        refusal.health_moves = OWN
        return refusal
    return make


def _constructed(model):
    return RateLimited(model, "rpm_limit", False, 1, 1.0)


def _run(path, build, monitor):
    limiter, counter = _CallersLimiter(build), itertools.count()
    executor = Executor(pair_router(solo=path == "call_pair"), FakeProvider({}), monitor=monitor, clock=lambda: 0.0,
                        now=lambda: TS, id_factory=lambda: f"id{next(counter)}", rate_limiter=limiter)
    with pytest.raises(RateLimited) as raised:
        if path == "call_pair":
            executor.call_pair("t", PAIR_ROOTS, PAIR_LEAVES, PAIR_MESSAGES, harness([]))
        else:
            executor.call_delegated(decide(), PAIR_BRIEF, harness=harness([]))
    return limiter, raised.value


PATHS = pytest.mark.parametrize("path", ["call_pair", "call_delegated"])
BUILDS = pytest.mark.parametrize("build", [_NoInit, _with_own(_NoInit), _with_own(_constructed)],
                                 ids=["no constructor", "no constructor, own moves", "constructor, own moves"])


def _check_record(limiter, exc, log):
    [record] = log.records  # the throttle record, the call's only one, since no pair was admitted
    assert list(record) == [key for key in V1_814_KEYS if key != "policy"] and "health_moves" not in record
    assert (record["throttle_event"], record["attempts"], record["call_id"]) == ("refused", 0, "id0")
    assert record["throttle_moves"] == [{"entry": move["entry"], "model": refusal.model, "limit": "rpm_limit",
                                         "batch": False} for move, refusal in zip(exc.throttle_moves, limiter.raised)]


@PATHS
@BUILDS
def test_under_a_monitor_the_pair_refusal_is_raised_as_itself_with_an_empty_tuple_and_its_v1_1102_record(path, build):
    log = Log()
    limiter, exc = _run(path, build, log)
    assert exc is limiter.raised[-1] and len(limiter.raised) == len(exc.throttle_moves) == 3  # a new one each pair
    assert exc.health_moves == () and exc.attempts == () and exc.deadline_cut == () and exc.call_id == "id0"
    _check_record(limiter, exc, log)


@PATHS
@BUILDS
def test_with_no_monitor_the_pair_refusal_is_raised_with_an_empty_tuple(path, build):
    limiter, exc = _run(path, build, None)
    assert exc is limiter.raised[-1] and len(limiter.raised) == 3
    assert exc.health_moves == () and exc.call_id == "id0" and exc.deadline_cut == ()
    assert OWN[0] == {"entry": "f/x", "model": "f/x", "until": 99.0}  # the own moves replaced, not changed


@PATHS
def test_a_constructor_built_pair_refusal_keeps_its_v1_1112_exception_and_record(path):
    log = Log()
    limiter, exc = _run(path, _constructed, log)
    assert exc is limiter.raised[-1] and exc.health_moves == () and type(exc) is RateLimited
    _check_record(limiter, exc, log)


def _pair_block():
    source = inspect.getsource(Executor)
    start = source.index("        if limited is not None:  # DESIGN 7 v1.799: the last pair tried was refused\n")
    return source, source[start:source.index("            raise limited\n", start)]


def test_the_pair_loop_sets_the_field_once_after_deadline_cut_and_before_its_throttle_record():
    source, block = _pair_block()
    assert source.count("limited.health_moves = ") == 2  # the route loop's skips (7 v1.1103) and this ()
    assert block.count("limited.health_moves = ()") == 1
    cut = block.index("limited.deadline_cut = tuple(cut or ())")
    at = block.index("limited.health_moves = ()")
    record = block.index("self._throttled(call_id, decision, label, call_tags, limited)")
    assert cut < at < record


def test_the_call_pair_docstring_says_its_refusal_holds_an_empty_tuple():
    doc = " ".join(Executor.call_pair.__doc__.split())
    assert doc.count("From v1.1113 the :class:`RateLimited` it raises holds ``.health_moves`` ``()``, set before "
                     "its throttle record, as does the one a hand-off given a ``harness`` raises (DESIGN 7 "
                     "v1.1113).") == 1
    lines = inspect.getsource(Executor.call_pair).split("\n")
    assert all(len(x) <= 120 for x in lines)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _plain(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


SAID_4_6 = ("the constructor's None and `()` until a call sets them (7 v1.798; restated at v1.875, review iter-786 nit "
            "1); `.call`'s route loop sets `.health_moves` to the call's skips (7 v1.1103) and, from v1.1113, the pair "
            "loop of `.call_pair` and of a hand-off given a `harness` sets it to `()`, each before the throttle record "
            "reads it (7 v1.1113), so on the pair path a refusal class that never runs `RateLimited.__init__` is "
            "raised under a monitor with its throttle record, as to v1.1102, and a pair refusal's record holds no "
            "`health_moves` key, a `.health_moves` the refusal held of its own replaced (restated at v1.1113, row "
            "HEALTH3f, review iter-1089 nit 5, where from v1.1105 this sentence said only `.call`'s route loop set it, "
            "so a pair refusal's record read the constructor's `()` or the refusal's own and such a class, holding "
            "none, was outside this contract, its pair refusal ending the call under a monitor in an `AttributeError` "
            "from v1.1103; at v1.1105, row HEALTH3d, review iter-1086 should-fix 1 to 3, the sentence gained "
            "`.deadline_cut` and `.health_moves`; 7 v1.1103's lead keeps its words, since it states what a call sets "
            "and this contract what a limiter of the caller's own keeps); a pair of a reserving harness")


def test_design_4_6_v1_873_says_the_pair_loop_sets_it_and_drops_v1_1105s_outside_the_contract_words():
    lines = _lines()
    start = next(i for i, x in enumerate(lines) if x.startswith("### 4.6 Budgets "))
    stop = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("### 4.7 "))
    [line] = [x for x in lines[start:stop] if x.startswith("  - v1.873 a limiter of the caller's own (row ")]
    assert line.count(SAID_4_6) == 1
    assert "only `.call`'s route loop sets `.health_moves` (7 v1.1103)" not in line  # v1.1105's words
    assert "and holds no `.health_moves` of its own is outside this contract" not in line
    assert _plain(line) and len(line.encode("utf-8")) <= 6_000


HEAD_7 = ("- v1.1113 `.health_moves` set on a pair refusal (row HEALTH3f, review iter-1089 nit 5; v1.799, v1.814, "
          "v1.1103, 4.6 v1.873 and v1.1105): ")
RULE_7 = ("From v1.1113 that loop sets `.health_moves` to `()` right after `.deadline_cut` and before the throttle "
          "record, as the route loop sets the call's skips there (v1.1103), so such a class is raised under a monitor "
          "with its v1.1102 throttle record, and the refusal a pair call raises holds `()` and its record no "
          "`health_moves` key whatever the refusal held.")


def test_design_7_v1_1113_follows_the_v1_1103_bullet_and_states_why_and_what_is_unchanged():
    lines = _lines()
    seven = next(i for i, x in enumerate(lines) if x.startswith("## 7. Execution with fallback"))
    eight = next(i for i, x in enumerate(lines) if x.startswith("## 8. Monitoring"))
    [at] = [i for i in range(seven, eight) if lines[i].startswith(HEAD_7)]
    assert lines[at - 1].startswith("  - Tests (tests/test_rate_limited_health_v1_1103.py): ")
    assert lines[at].endswith(RULE_7) and lines[at].count("`AttributeError` before any record") == 1
    assert lines[at + 1].startswith("  - Why set, not documented: the contract (4.6 v1.873) asks a limiter of the ")
    assert "Grab's gateway limits calls per key (`research/production-lessons.md`)" in lines[at + 1]
    assert lines[at + 2].startswith("  - Unchanged: a refusal built with the constructor holds `()` on the pair path ")
    assert "7 v1.1103's lead keeps its words" in lines[at + 2]
    assert lines[at + 3].startswith("  - Tests (tests/test_pair_refusal_health_moves_v1_1113.py): ")
    assert lines[at + 4].startswith("- v1.1120 a skip kept on a closing `BudgetExceeded` (row HEALTH4, ")  # from v1.1120
    assert lines[at + 34].startswith("- v1.691 the depth in a hand-off's tags (row DEL3, ")  # lines[at + 4] to v1.1119, lines[at + 12] to v1.1184, lines[at + 18] to v1.1185, lines[at + 24] to v1.1189, lines[at + 29] to v1.1190
    assert sum(x.startswith("- v1.1113 ") for x in lines) == 1
    for x in lines[at:at + 4]:
        assert _plain(x) and len(x.encode("utf-8")) <= 6_000


LINE = ("- v1.1113 (2026-12-25): spec, code and tests (7, 4.6, row HEALTH3f, review iter-1089 nit 5). The pair loop of "
        "`.call_pair` and of a hand-off given a `harness` sets `.health_moves` to `()` on the refusal it raises, "
        "before its throttle record, so a refusal class that never runs `RateLimited.__init__` is raised under a "
        "monitor with that record as to v1.1102, not ended in an `AttributeError`, and a refusal's own "
        "`.health_moves` no longer reaches a pair's record. DESIGN 4.6 v1.873's contract is restated.")
CLAUSE = ("v1.1113, spec, code and tests: the pair loop sets `.health_moves` to `()` on the refusal it raises, before "
          "its throttle record, so a caller's refusal class that never runs `RateLimited.__init__` is raised under a "
          "monitor with that record as to v1.1102, not ended in an `AttributeError` (row HEALTH3f)")


def test_the_changelog_holds_v1_1113_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1113_and_the_status_line_leads_with_it until v1.1114 (row SLICE1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1113_and_its_clause_comes_second_in_the_status_line until v1.1117 (row SLICE3),
    # whose clause made v1.1113's the line's last, and
    # test_the_changelog_holds_v1_1113_and_its_clause_ends_the_status_line until v1.1118 (row SLICE4),
    # whose clause pushed v1.1113's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-92] == LINE
    assert line[-93].startswith("- v1.1112 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1113 ") for x in line) == 1
    assert _plain(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SLICE1); v1.1113, " not in status and CLAUSE not in status  # from v1.1118 (row SLICE4), whose clause pushed v1.1113's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row BUD1)" not in status and "; v1.1108, " not in status  # from v1.1204 (row CL1)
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
