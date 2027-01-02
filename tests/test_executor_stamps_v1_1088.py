"""DESIGN 7 v1.1088 (row EXEC2, SCOUT iter 1060 probe): each value an executor's ``now`` returns must be a ``str``
that 4.6 reads as a budget's ``at`` and each value its ``id_factory`` returns a non-empty ``str``; the executor checks
each where it reads it and raises a ``ValueError`` naming the callable and the value, so no record holds a ``ts`` or
``call_id`` 8.1 does not give."""
import re
from pathlib import Path

import pytest

from model_routing import (Budget, BudgetLedger, Completion, Executor, FakeProvider, Model, Monitor, Registry, Router,
                           Stats, Task)
from test_call_delegated_pair import BRIEF, decide
from test_call_pair import TS, harness
from test_executor_no_provider_restated_v1_1087 import CODE, RUNS, STEP_MESSAGES, _Raising, _workflow
from test_record_mode import delegated
from test_select_pair import LEAVES, ROOTS, router as pair_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
V1_691 = "- v1.691 the depth in a hand-off's tags (row DEL3, 13.1 and 13.6 v1.691): "
MESSAGES = [{"role": "user", "content": "x"}]
CHEAP = "fiction/cheap"
BAD_NOW = ["yesterday", 5, None, ""]
BAD_IDS = [5, "", None, True]


def _now_refusal(value):
    return "^" + re.escape(f"now must return an ISO 8601 timestamp str, got {value!r}") + "$"


def _id_refusal(value):
    return "^" + re.escape(f"id_factory must return a non-empty str, got {value!r}") + "$"


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _executor(window=None, monitor=True, **kwargs):
    """The SCOUT iter 1060 probe's executor: one model with 90 of 100 trials, its provider counting calls."""
    stats = Stats()
    stats.add("judge", CHEAP, 90, 100)
    router = Router(Registry([Model(CHEAP, "small", 1.0, 2.0, 8000)]),
                    {"judge": Task("judge", bar=0.7, min_samples=10, expected_input_tokens=1000,
                                   expected_output_tokens=200)}, stats)
    calls = []
    provider = FakeProvider({CHEAP: lambda received: calls.append(received) or Completion("ok", 31, 7)})
    ledger = None if window is None else BudgetLedger([Budget("b", 1.0, "refuse", window=window)])
    ex = Executor(router, provider, monitor=Monitor() if monitor else None, ledger=ledger, **kwargs)
    return ex, calls, ledger


# --- now ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", BAD_NOW)
@pytest.mark.parametrize("window", [None, "total"])
def test_a_bad_now_with_no_window_read_raises_at_the_first_record_after_its_provider_call(value, window):
    ex, calls, ledger = _executor(window, now=lambda: value)
    with pytest.raises(ValueError, match=_now_refusal(value)):
        ex.call("judge", MESSAGES)
    assert len(calls) == 1 and ex.monitor.records == []
    if ledger is not None:  # v1.681: the attempt's settle ran before the record it could not write
        assert ledger.held_usd("b") == 0.0 and ledger.spent_usd("b") > 0.0


@pytest.mark.parametrize("value", BAD_NOW)
@pytest.mark.parametrize("window", ["day", "month"])
def test_a_bad_now_under_a_day_or_month_budget_is_refused_before_any_provider_call(value, window):
    ex, calls, ledger = _executor(window, now=lambda: value)
    with pytest.raises(ValueError, match=_now_refusal(value)):
        ex.call("judge", MESSAGES)
    assert calls == [] and ex.monitor.records == [] and ledger.held_usd("b", "2026-12-23T00:00:00Z") == 0.0


@pytest.mark.parametrize("value", ["2026-12-22", "2026-12-22T10:00:00Z", "2026-12-22T10:00:00+02:00"])
@pytest.mark.parametrize("window", [None, "day"])
def test_a_stamp_4_6_reads_is_written_unchanged(value, window):
    ex, calls, _ = _executor(window, now=lambda: value)
    assert ex.call("judge", MESSAGES).text == "ok"
    assert len(calls) == 1 and [r["ts"] for r in ex.monitor.records] == [value]


def test_the_default_now_passes_its_own_check():
    ex, calls, _ = _executor("day")
    ex.call("judge", MESSAGES)
    assert len(calls) == 1 and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", ex.monitor.records[0]["ts"])


@pytest.mark.parametrize("value", BAD_NOW)
def test_no_monitor_and_no_window_reads_no_now(value):
    ex, calls, _ = _executor(None, monitor=False, now=lambda: value)
    assert ex.call("judge", MESSAGES).text == "ok" and len(calls) == 1


def test_record_mode_refuses_a_bad_now_with_no_record():
    route, decision = delegated()
    monitor = Monitor()
    with pytest.raises(ValueError, match=_now_refusal("yesterday")):
        Executor(route, None, monitor=monitor, now=lambda: "yesterday").record_mode(decision, "inline", 5000)
    assert monitor.records == []


# --- id_factory -----------------------------------------------------------------------------------

@pytest.mark.parametrize("value", BAD_IDS)
@pytest.mark.parametrize("window", [None, "day"])
def test_a_bad_call_id_is_refused_before_any_provider_call(value, window):
    ex, calls, _ = _executor(window, now=lambda: TS, id_factory=lambda: value)
    with pytest.raises(ValueError, match=_id_refusal(value)):
        ex.call("judge", MESSAGES)
    assert calls == [] and ex.monitor.records == []


@pytest.mark.parametrize("value", BAD_IDS)
def test_call_pair_and_a_hand_off_given_a_harness_refuse_a_bad_id_before_the_harness(value):
    calls = []
    ex = Executor(pair_router(solo=False), None, monitor=Monitor(), now=lambda: TS, id_factory=lambda: value)
    with pytest.raises(ValueError, match=_id_refusal(value)):
        ex.call_pair("t", ROOTS, LEAVES, BRIEF, harness(calls))
    with pytest.raises(ValueError, match=_id_refusal(value)):
        ex.call_delegated(decide(), BRIEF, harness=harness(calls))
    assert calls == [] and ex.monitor.records == []


@pytest.mark.parametrize("value", BAD_IDS)
def test_a_workflow_run_with_a_bad_run_id_runs_no_step(value):
    RUNS.clear()
    router, decision = _workflow()
    ex = Executor(router, _Raising(), monitor=Monitor(), now=lambda: TS, id_factory=lambda: value)
    with pytest.raises(ValueError, match=_id_refusal(value)):
        ex.call_workflow(decision, STEP_MESSAGES, procedures=[CODE])
    assert RUNS == [] and ex.monitor.records == [] and ex.provider.calls == 0


def test_a_workflow_steps_bad_id_raises_at_its_start_after_the_earlier_step_ran():
    RUNS.clear()
    router, decision = _workflow()
    ids = iter(["run-1", "step-1", 5])
    ex = Executor(router, _Raising(), monitor=Monitor(), now=lambda: TS, id_factory=lambda: next(ids))
    with pytest.raises(ValueError, match=_id_refusal(5)):
        ex.call_workflow(decision, STEP_MESSAGES, procedures=[CODE])
    assert len(RUNS) == 1 and [r["call_id"] for r in ex.monitor.records] == ["step-1"]


@pytest.mark.parametrize("value", BAD_IDS)
def test_record_mode_refuses_a_bad_id_with_no_record(value):
    route, decision = delegated()
    monitor = Monitor()
    ex = Executor(route, None, monitor=monitor, now=lambda: TS, id_factory=lambda: value)
    with pytest.raises(ValueError, match=_id_refusal(value)):
        ex.record_mode(decision, "inline", 5000)
    assert monitor.records == []


def test_two_calls_given_one_id_both_answer():
    ex, calls, _ = _executor(None, now=lambda: TS, id_factory=lambda: "same")
    ex.call("judge", MESSAGES)
    ex.call("judge", MESSAGES)
    assert len(calls) == 2 and [r["call_id"] for r in ex.monitor.records] == ["same", "same"]


# --- the words ------------------------------------------------------------------------------------

def _block():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [k for k, x in enumerate(lines) if x.startswith("- v1.1088 ")]
    [end] = [k for k, x in enumerate(lines) if x.startswith("- v1.1089 ")]  # from v1.1089 (row EXEC3), V1_691 before
    assert lines[end + 45].startswith(V1_691)  # from v1.1191 (row IDX2), whose five lines follow v1.1190's five, which follow v1.1186's six, v1.1185's six, v1.1120's eight, v1.1113's four and v1.1103's five
    return lines[start:end], lines[start - 1]


def test_design_7_states_v1_1088_after_v1_1086s_block_and_before_v1_1089s_bullet():
    # named test_design_7_states_v1_1088_after_v1_1086s_block_and_before_v1_691s_bullet until v1.1089 (row EXEC3),
    # whose bullet follows v1.1088's block, v1.691's next after it
    block, before = _block()
    assert before.startswith("  - Tests (tests/test_executor_no_provider_v1_1086.py): ")
    assert len(block) == 5 and all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in block)
    assert block[0].startswith("- v1.1088 a record's `ts` and `call_id` checked where the executor reads them "
                               "(row EXEC2, SCOUT iter 1060 probe; ")
    heads = ["  - Checks: ", "  - The rule: ", "  - Changed: ", "  - Tests (tests/test_executor_stamps_v1_1088.py): "]
    assert all(x.startswith(head) for x, head in zip(block[1:], heads))


def test_the_block_names_the_words_the_reads_and_the_rule():
    block, _ = _block()
    assert "`now must return an ISO 8601 timestamp str, got <repr>`" in block[1]
    assert "`id_factory must return a non-empty str, got <repr>`" in block[1]
    assert "under a `day` budget the ledger refused `5`, `\"yesterday\"` and `\"\"` before any provider call" in block[0]
    assert "its record is not written and its answer is lost" in block[2]
    assert "Two calls given one `call_id` are not refused" in block[2]


def test_8_1_and_v1_1085_point_to_v1_1088():
    text = DESIGN.read_text(encoding="utf-8")
    assert ("adds `delegated` and `parent`, 7). From v1.1088 the executor writes a `ts` 4.6 reads as a budget's `at` "
            "and a non-empty `call_id`, each checked where it reads it (7 v1.1088).\n") in text
    assert ("which a file-backed `Monitor` writes when JSON can encode it (row EXEC2), from v1.1088 refused where it "
            "is read (v1.1088).") in text


def test_the_class_docstring_says_so():
    doc = " ".join(Executor.__doc__.split())
    assert ("From v1.1088 each value ``now`` returns must be an ISO 8601 timestamp ``str`` that 4.6 reads as a "
            "budget's ``at``, and each value ``id_factory`` returns a non-empty ``str``") in doc


def test_the_changelog_holds_v1_1088_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1088_and_the_status_line_leads_with_it until v1.1089 (row EXEC3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1088_and_its_clause_comes_second_in_the_status_line until v1.1092 (row JSONV1),
    # whose clause made v1.1088's the line's last, and
    # test_the_changelog_holds_v1_1088_and_its_clause_ends_the_status_line until v1.1093 (row JSONV1a),
    # whose clause pushed v1.1088's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-117].startswith("- v1.1088 (2026-12-23): spec, code and tests (7, 8.1, row EXEC2, SCOUT iter 1060 "
                               "probe). ")
    assert line[-118].startswith("- v1.1087 (2026-12-23): ")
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
    assert _no_dash(line[-117]) and len(line[-117].encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row EXEC3); v1.1088, " not in status  # from v1.1093 (row JSONV1a), whose clause pushed v1.1088's off
    assert "a `call_id` that is no `str` (row EXEC2)" not in status and "; v1.1088, " not in status  # from v1.1093 (row JSONV1a)
    assert status.endswith("(row STATSKEY1)" + END) and "(row ROUTER1a)" not in status  # from v1.1204 (row CL1)
    assert "; v1.1084, " not in status and "(row ROUTER1b)" not in status  # from v1.1089 (row EXEC3)
    assert "; v1.1085, " not in status and "(row EXEC1)" not in status  # from v1.1090 (row EXEC3a)
    assert "; v1.1086, " not in status and "(row EXEC1a)" not in status  # from v1.1091 (row EXCL1)
    assert "; v1.1087, " not in status and "(row EXEC1b)" not in status  # from v1.1092 (row JSONV1)
