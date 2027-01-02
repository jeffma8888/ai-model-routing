"""DESIGN 7 v1.1089 restated at v1.1090 (row EXEC3a, review iter-1068 should-fix 1 to 3): when a route model holds a
health opening, a call's first clock read is the health rule's read of the route's openings, before any hold or
reservation; a procedure entry's run start read follows no hold or reservation of the entry's own; a bad end read
after a 429 or a 503 is refused before the rate limiter's close and the health rule's error count; and a bad value at
a session's keep read, a procedure's end read and a handle's ``time_left_s()`` read is refused where it is read."""
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetLedger, Completion, Executor, FakeProvider, Model, Monitor,
                           Procedure, ProcedureResult, ProviderError, RateLimiter, Registry, Router, Stats, Task)
from test_call_pair import TS
from test_executor_clock_v1_1089 import BAD, CHEAP, END, MESSAGES, _no_dash, _refusal
from test_procedure_rate_limits import PID, SMALL, _ok, _proc, _router as procedure_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
HERE = "tests/test_executor_clock_restated_v1_1090.py"


class _Clock:
    """Returns ``values`` in turn, then ``after`` at each later read, counting every read."""

    def __init__(self, *values, after=1.0):
        self.values, self.after, self.reads = list(values), after, 0

    def __call__(self):
        self.reads += 1
        return self.values.pop(0) if self.values else self.after


class _Ledger(BudgetLedger):
    """A ledger that counts the holds it is asked for."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.holds = 0

    def reserve(self, *args, **kwargs):
        self.holds += 1
        return super().reserve(*args, **kwargs)


class _Limiter(RateLimiter):
    """A rate limiter that counts the closes it is asked for."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.closes = []

    def close(self, model, seconds=None):
        self.closes.append((model, seconds))
        return super().close(model, seconds)


def _budget():
    return _Ledger([Budget("b", 1.0, "refuse", window="total")])


def _executor(clock, first=None, **kwargs):
    """v1.1089's executor: one model with 90 of 100 trials, its provider counting calls; ``first``, an exception,
    is what its first call raises, and each other call answers."""
    stats = Stats()
    stats.add("judge", CHEAP, 90, 100)
    router = Router(Registry([Model(CHEAP, "small", 1.0, 2.0, 8000)]),
                    {"judge": Task("judge", bar=0.7, min_samples=10, expected_input_tokens=1000,
                                   expected_output_tokens=200)}, stats)
    calls = []

    def answer(received):
        calls.append(received)
        if first is not None and len(calls) == 1:
            raise first
        return Completion("ok", 31, 7)
    ex = Executor(router, FakeProvider({CHEAP: answer}), monitor=Monitor(), now=lambda: TS, clock=clock, **kwargs)
    return ex, calls


def _procedure_executor(clock, **kwargs):
    """``cost_effective`` routes the procedure first and f/b after it, each model answering."""
    provider = FakeProvider({"f/m": _ok, "f/b": _ok})
    ex = Executor(procedure_router(), provider, monitor=Monitor(), now=lambda: TS, clock=clock, **kwargs)
    return ex, provider


def _limits():
    return {"f/m": {"rpm_limit": 5}, "f/b": {"rpm_limit": 5}}


# --- a call's first read (should-fix 1) --------------------------------------------------------

@pytest.mark.parametrize("value", BAD)
def test_a_health_openings_read_comes_before_any_hold_or_reservation(value):
    state = {"seconds": 1.0}
    ledger, limiter = _budget(), RateLimiter({CHEAP: {"rpm_limit": 5}}, clock=lambda: 0.0)
    ex, calls = _executor(lambda: state["seconds"], ProviderError("outage"), ledger=ledger, rate_limiter=limiter,
                          open_after_errors=1)
    with pytest.raises(AllModelsFailed):
        ex.call("judge", MESSAGES)  # the outage opens the one model until 1.0 plus open_for_s
    assert ledger.holds == 1 and limiter.counts(CHEAP)["requests"] == 1
    state["seconds"] = value
    with pytest.raises(ValueError, match=_refusal(value)):
        ex.call("judge", MESSAGES)
    assert ledger.holds == 1 and limiter.counts(CHEAP)["requests"] == 1  # the first call's alone
    assert len(calls) == 1 and len(ex.monitor.records) == 1


@pytest.mark.parametrize("value", BAD)
def test_a_procedure_entrys_start_read_follows_no_hold_or_reservation_of_its_own(value):
    runs = []

    def fn(v, handle):
        runs.append(v)
        return ProcedureResult(handle(SMALL))
    ledger, limiter = _budget(), RateLimiter(_limits(), clock=lambda: 0.0)
    ex, provider = _procedure_executor(lambda: value, ledger=ledger, rate_limiter=limiter)
    with pytest.raises(ValueError, match=_refusal(value)):
        ex.call("t", MESSAGES, "cost_effective", procedures=[_proc(fn)])
    assert runs == [] and provider.calls == [] and ex.monitor.records == []
    assert ledger.holds == 0 and [limiter.counts(m)["requests"] for m in ("f/m", "f/b")] == [0, 0]


@pytest.mark.parametrize("value", BAD)
def test_a_model_entrys_start_read_follows_its_hold_and_its_reservation(value):
    ledger, limiter = _budget(), RateLimiter({CHEAP: {"rpm_limit": 5}}, clock=lambda: 0.0)
    ex, calls = _executor(lambda: value, ledger=ledger, rate_limiter=limiter)
    with pytest.raises(ValueError, match=_refusal(value)):
        ex.call("judge", MESSAGES)
    assert calls == [] and ex.monitor.records == []
    assert ledger.holds == 1 and limiter.counts(CHEAP)["requests"] == 1
    assert ledger.held_usd("b") == 0.0 and ledger.spent_usd("b") == 0.0


# --- a bad end read after a 429 or a 503 (should-fix 2) ----------------------------------------

@pytest.mark.parametrize("value", BAD)
@pytest.mark.parametrize("status", [429, 503])
def test_a_bad_end_read_after_a_429_or_a_503_comes_before_the_close_and_the_error_count(value, status):
    clock = _Clock(1.0, value)  # the provider call's start read, then its end read
    limiter = _Limiter({CHEAP: {"rpm_limit": 5}}, clock=lambda: 0.0)
    ex, calls = _executor(clock, ProviderError("busy", status, retry_after=5), rate_limiter=limiter,
                          open_after_errors=1)
    with pytest.raises(ValueError, match=_refusal(value)):
        ex.call("judge", MESSAGES)
    assert len(calls) == 1 and ex.monitor.records == [] and clock.reads == 2
    assert limiter.closes == [] and limiter.counts(CHEAP)["requests"] == 1  # the reservation kept
    # had the close run, the model would be closed until 5.0 on the limiter's clock, refusing this call; and a count
    # of the error taken at the bad end read would raise a TypeError on "a" and None, failing the raise above, and
    # open the model until True plus open_for_s, 61.0, on True, refusing this call (review iter-1069 nit 2)
    assert ex.call("judge", MESSAGES).text == "ok"
    assert len(calls) == 2 and limiter.closes == [] and limiter.counts(CHEAP)["requests"] == 2


@pytest.mark.parametrize("status", [429, 503])
def test_a_good_end_read_after_a_429_or_a_503_closes_and_counts(status):
    limiter = _Limiter({CHEAP: {"rpm_limit": 5}}, clock=lambda: 0.0)
    ex, calls = _executor(_Clock(), ProviderError("busy", status, retry_after=5), rate_limiter=limiter,
                          open_after_errors=1)
    with pytest.raises(AllModelsFailed):
        ex.call("judge", MESSAGES)
    assert limiter.closes == [(CHEAP, 5.0)] and len(calls) == 1 and len(ex.monitor.records) == 1
    with pytest.raises(AllModelsFailed) as skipped:  # the error counted: the health rule skips the model, before
        ex.call("judge", MESSAGES)  # any reservation (review iter-1069 nit 1, from v1.1096, row EXEC3b)
    assert [dict(move) for move in skipped.value.health_moves] == [{"entry": CHEAP, "model": CHEAP, "until": 61.0}]
    assert len(calls) == 1 and limiter.counts(CHEAP)["requests"] == 1 and len(ex.monitor.records) == 1


# --- a bad value at a later read (should-fix 3) ------------------------------------------------

@pytest.mark.parametrize("value", BAD)
def test_a_bad_session_keep_read_raises_after_the_one_provider_call_with_no_record_and_no_session_kept(value):
    clock = _Clock(1.0, 1.0, value)  # the provider call's two reads, then the keep read
    ex, calls = _executor(clock)
    with pytest.raises(ValueError, match=_refusal(value)):
        ex.call("judge", MESSAGES, session_id="s")
    assert len(calls) == 1 and ex.monitor.records == [] and clock.reads == 3
    assert ex.call("judge", MESSAGES, session_id="s").text == "ok"
    assert clock.reads == 6  # no gap read, since no session was kept: the provider call's two reads and the keep


def _shape(runs):
    def fn(v, handle):
        runs.append(v)
        return ProcedureResult("shaped in code")
    return Procedure("shape", "v2", fn, max_model_calls=0, max_tool_calls=0)


def _poll(runs):
    def fn(v, handle):
        runs.append(v)
        return ProcedureResult(handle(SMALL))
    return _proc(fn)


@pytest.mark.parametrize("value", BAD)
@pytest.mark.parametrize("make, reads, models", [(_shape, 1, []), (_poll, 3, ["f/m"])], ids=["no-model", "one-model"])
def test_a_bad_procedure_end_read_raises_after_its_one_run_with_no_closing_record(value, make, reads, models):
    runs = []
    clock = _Clock(*([1.0] * reads), value)  # the run's start read and any model call's two, then its end read
    ex, provider = _procedure_executor(clock)
    with pytest.raises(ValueError, match=_refusal(value)):
        ex.call("t", MESSAGES, "cost_effective", procedures=[make(runs)])
    assert len(runs) == 1 and clock.reads == reads + 1
    assert [model for model, _ in provider.calls] == models  # no fallback to f/b
    assert [(r["model"], r["outcome"]) for r in ex.monitor.records] == [(m, "ok") for m in models]  # none closing


@pytest.mark.parametrize("value", BAD)
def test_a_bad_time_left_read_the_procedure_catches_and_retries_is_raised_by_the_call(value):
    caught = []

    def fn(v, handle):
        for read in (handle.time_left_s, handle.time_left_s, lambda: handle(SMALL)):
            try:
                read()
            except ValueError as exc:
                caught.append(exc)
        return ProcedureResult("swallowed")
    clock = _Clock(0.0, 0.0, 0.0, value)  # the call's deadline start, the loop's deadline, the run's start, fn's read
    ex, provider = _procedure_executor(clock)
    with pytest.raises(ValueError, match=_refusal(value)) as raised:
        ex.call("t", MESSAGES, "cost_effective", procedures=[_proc(fn)], deadline_s=10.0)
    assert len(caught) == 3 and all(exc is raised.value for exc in caught)  # the one stored bug, raised again
    assert clock.reads == 4 and provider.calls == [] and ex.monitor.records == []  # no end read, no fallback


# --- the words ---------------------------------------------------------------------------------

def _block():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [k for k, x in enumerate(lines) if x.startswith("- v1.1089 ")]
    return lines[start:start + 6]


def test_the_rule_is_restated_in_place_with_a_v1_1090_mark():
    block = _block()
    assert block[2].startswith("  - The rule: ") and len(block[2].encode("utf-8")) <= 6000 and _no_dash(block[2])
    # from v1.1096 (row EXEC3b), which names the routes that make the health read and says a pair route makes none
    assert ("with a deadline or a session's last attempt that read comes before `select`; otherwise, on a `.call`, a "
            "`.call_delegated` hand-off given no harness or a `.call_workflow` step, ") in block[2]
    assert ("before any entry, hold or reservation, while a pair route, a `.call_pair`'s or a hand-off's given a "
            "harness, reads no openings, ") in block[2]
    assert ("holds one; and otherwise it is the first route entry's start read, which for a model entry, a cascade or "
            "a pair comes after that entry's ledger hold, ") in block[2]
    assert ("with no record, and after any rate limiter's reservation of that entry (v1.792 and v1.799), which stays "
            "counted, ") in block[2]  # review iter-1069 nit 3, from v1.1096 (row EXEC3b)
    assert ("and for a procedure entry is its run's start read, after no hold or reservation of the entry's own, "
            "since each model call of its handle takes its own (v1.795) (restated at v1.1090, row EXEC3a, review "
            "iter-1068 should-fix 1, where it said \"and otherwise it is the first route entry's start read, after "
            "that entry's ledger hold\", ") in block[2]
    assert "after a rate limiter's reservation of that entry (v1.792), which" not in block[2]
    assert ("which a health opening's read comes before and a procedure entry has none of, and \"after a rate "
            "limiter's reservation of that entry (v1.792)\"; ") in block[2]  # the mark's second quote (nit 3, v1.1096)


def test_the_tests_item_names_this_file():
    block = _block()
    assert block[5].startswith("  - Tests (tests/test_executor_clock_v1_1089.py): ")
    assert f" From v1.1090 (row EXEC3a, review iter-1068 should-fix 1 to 3), {HERE}: " in block[5]
    assert ", which the call raises, with no provider call and no record. From v1.1096 (row EXEC3b, " in block[5]
    # the item's end until v1.1096 (row EXEC3b), whose sentence follows it
    assert len(block[5].encode("utf-8")) <= 6000 and _no_dash(block[5])


def test_the_changelog_holds_v1_1090_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1090_and_the_status_line_leads_with_it until v1.1091 (row EXCL1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1090_and_its_clause_comes_second_in_the_status_line until v1.1094 (row JSONV1b),
    # whose clause made v1.1090's the line's last, and
    # test_the_changelog_holds_v1_1090_and_its_clause_ends_the_status_line until v1.1095 (row STKEY1),
    # whose clause pushed v1.1090's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-115].startswith("- v1.1090 (2026-12-23): docs and tests (7, row EXEC3a, review iter-1068 should-fix 1 "
                               "to 3). ")
    assert line[-115].endswith(" No function, message or output changes.")
    assert line[-116].startswith("- v1.1089 (2026-12-23): ")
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
    assert _no_dash(line[-115]) and len(line[-115].encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row EXCL1); v1.1090, " not in status  # from v1.1095 (row STKEY1), whose clause pushed v1.1090's off
    assert "`time_left_s()` read (row EXEC3a)" not in status and "(row EXEC1)" not in status  # from v1.1095 (row STKEY1)
    assert "; v1.1086, " not in status and "(row EXEC1a)" not in status  # from v1.1091 (row EXCL1)
    assert "; v1.1087, " not in status and "(row EXEC1b)" not in status  # from v1.1092 (row JSONV1)
    assert "; v1.1088, " not in status and "(row EXEC2)" not in status  # from v1.1093 (row JSONV1a)
    assert "; v1.1089, " not in status and "(row EXEC3)" not in status  # from v1.1094 (row JSONV1b)
    assert "; v1.1090, " not in status and "(row EXEC3a)" not in status  # from v1.1095 (row STKEY1)
    assert "; v1.1091, " not in status and "(row EXCL1)" not in status  # from v1.1096 (row EXEC3b)
    assert "; v1.1092, " not in status and "(row JSONV1)" not in status  # from v1.1097 (row MSG1d)
    assert "; v1.1093, " not in status and "(row JSONV1a)" not in status  # from v1.1098 (row CAL3c)
    assert "; v1.1094, " not in status and "(row JSONV1b)" not in status  # from v1.1099 (row FAMEX1)
    assert "; v1.1095, " not in status and "(row STKEY1)" not in status  # from v1.1100 (row FAM1)
    assert "; v1.1096, " not in status and "(row EXEC3b)" not in status  # from v1.1101 (row CAL3d)
    assert "; v1.1097, " not in status and "(row MSG1d)" not in status  # from v1.1102 (row STKEY1a)
    assert "; v1.1098, " not in status and "(row CAL3c)" not in status  # from v1.1103 (row HEALTH3)
    assert "; v1.1099, " not in status and "(row FAMEX1)" not in status  # from v1.1104 (row HEALTH3c)
    assert "; v1.1100, " not in status and "(row FAM1)" not in status  # from v1.1105 (row HEALTH3d)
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
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
