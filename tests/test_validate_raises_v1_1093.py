"""DESIGN 7 v1.1093 (row JSONV1a, review iter-1072 should-fix 3): v1.1092's rule restated in place. A caller's own
`validate` that raises after a paid provider call or harness run propagates from `.call`, `.call_pair` and
`.call_delegated` with no record of that attempt, whatever it raises, a `ProviderError` included, and from
`.call_workflow` too, after the earlier steps' records, but for an `AllModelsFailed`, which `.call_workflow` reads
as the step's failure: it returns the run with that step as its `failed_step` and the caller's exception as its
`error`, no record of that attempt, and a `cost_usd` without the paid attempt's cost, which a budget keeps spent.
No function, message or output changes.
"""

import math
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Attempt, Budget, BudgetLedger, Completion, Executor, FakeProvider, Model,
                           Monitor, ProviderError, RateLimited, Registry, Router, Stats, Task, Workflow, WorkflowRun)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
MESSAGES = [{"role": "user", "content": "hi"}]
STEP_MESSAGES = {"judge": MESSAGES, "draft": MESSAGES}
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
ONE = 1000 * 1.0 / 1e6 + 200 * 2.0 / 1e6           # one fiction/cheap answer of 1,000 in and 200 out: 0.0014
PAIR = ONE + 1000 * 5.0 / 1e6 + 200 * 10.0 / 1e6   # a cheap root and a strong leaf, each 1,000 in and 200 out: 0.0084
NO_DASH = ("\u2013", "\u2014")


def _zero_division():
    return ZeroDivisionError("the caller's bug")


def _rate_limited():
    return RateLimited(CHEAP, "rpm_limit", False, 1, 1.0)


def _provider_error():
    return ProviderError("raised by the caller's validate")


def _all_failed():
    return AllModelsFailed("raised by the caller's validate", (), None)


RAISED = [(ZeroDivisionError, _zero_division), (RateLimited, _rate_limited), (ProviderError, _provider_error),
          (AllModelsFailed, _all_failed)]
RAISED_IDS = ["ZeroDivisionError", "RateLimited", "ProviderError", "AllModelsFailed"]
LET_OUT = RAISED[:3]   # what .call_workflow lets out; it returns a run on the fourth
LET_OUT_IDS = RAISED_IDS[:3]


def _router():
    registry = Registry([Model(id=CHEAP, family="small", price_in=1.0, price_out=2.0, context_window=8000),
                         Model(id=STRONG, family="big", price_in=5.0, price_out=10.0, context_window=8000)])
    tasks = {name: Task(name=name, bar=0.7, min_samples=10, expected_input_tokens=1000, expected_output_tokens=200)
             for name in ("judge", "draft")}
    stats = Stats()
    for name in tasks:
        stats.add(name, CHEAP, 90, 100)
        stats.add(name, STRONG, 95, 100)
    stats.add("judge", f"{CHEAP}+{STRONG}", 95, 100)
    stats.add_workflow_runs("w", (("judge", CHEAP), ("draft", CHEAP)), 40, 40, 0.01 * 40)
    return Router(registry, tasks, stats)


def _executor():
    calls = []
    provider = FakeProvider({m: (lambda m: lambda _: calls.append(m) or Completion("ok", 1000, 200))(m)
                             for m in (CHEAP, STRONG)})
    monitor = Monitor()
    ledger = BudgetLedger([Budget("all", 10.0, "warn")])
    return Executor(_router(), provider, monitor=monitor, ledger=ledger), calls, monitor, ledger


def _raising(make, raised):
    def validate(text):
        exc = make()
        raised.append(exc)
        raise exc
    return validate


def _harness(runs):
    def harness(root, leaf, messages):
        runs.append((root, leaf))
        return {"text": "ok", "root_input_tokens": 1000, "root_output_tokens": 200, "leaf_input_tokens": 1000,
                "leaf_output_tokens": 200}
    return harness


def _workflow(executor):
    decision = executor.router.select_workflow(Workflow("w", ["judge", "draft"], 0.5))
    assert decision.chosen.routes == (("judge", CHEAP), ("draft", CHEAP))
    return decision


# --- .call, .call_pair and .call_delegated: whatever it raises propagates, with no record -------------------------

@pytest.mark.parametrize("kind,make", RAISED, ids=RAISED_IDS)
def test_call_lets_it_out_after_the_paid_call_with_no_record(kind, make):
    executor, calls, monitor, ledger = _executor()
    raised = []
    with pytest.raises(kind) as excinfo:
        executor.call("judge", MESSAGES, validate=_raising(make, raised))
    assert excinfo.value is raised[0] and len(raised) == 1   # no fallback: the second route model is never called
    assert calls == [CHEAP] and monitor.records == []
    assert math.isclose(ledger.spent_usd("all"), ONE)   # the paid attempt's cost stays spent (v1.595)


@pytest.mark.parametrize("kind,make", RAISED, ids=RAISED_IDS)
def test_call_pair_lets_it_out_after_the_harness_run_with_no_record(kind, make):
    executor, calls, monitor, ledger = _executor()
    raised, runs = [], []
    with pytest.raises(kind) as excinfo:
        executor.call_pair("judge", [CHEAP], [STRONG], MESSAGES, _harness(runs), validate=_raising(make, raised))
    assert excinfo.value is raised[0] and len(raised) == 1
    assert runs == [(CHEAP, STRONG)] and calls == [] and monitor.records == []
    assert math.isclose(ledger.spent_usd("all"), PAIR)


@pytest.mark.parametrize("kind,make", RAISED, ids=RAISED_IDS)
def test_call_delegated_lets_it_out_after_the_paid_call_with_no_record(kind, make):
    executor, calls, monitor, ledger = _executor()
    decision = executor.router.decide_delegation("judge", STRONG, context_tokens=100, brief_tokens=10,
                                                 result_tokens=10)
    assert decision.mode == "delegate" and decision.route.primary == CHEAP
    raised = []
    with pytest.raises(kind) as excinfo:
        executor.call_delegated(decision, MESSAGES, validate=_raising(make, raised))
    assert excinfo.value is raised[0] and len(raised) == 1
    assert calls == [CHEAP] and monitor.records == []
    assert math.isclose(ledger.spent_usd("all"), ONE)


# --- .call_workflow: let out but for an AllModelsFailed -------------------------------------------------------------

@pytest.mark.parametrize("kind,make", LET_OUT, ids=LET_OUT_IDS)
@pytest.mark.parametrize("form", ["one callable", "a mapping for the first step"])
def test_call_workflow_lets_it_out_at_the_first_step_with_no_record(kind, make, form):
    executor, calls, monitor, ledger = _executor()
    raised = []
    validate = _raising(make, raised)
    with pytest.raises(kind) as excinfo:
        executor.call_workflow(_workflow(executor), STEP_MESSAGES,
                               validate=validate if form == "one callable" else {"judge": validate})
    assert excinfo.value is raised[0] and len(raised) == 1
    assert calls == [CHEAP] and monitor.records == []
    assert math.isclose(ledger.spent_usd("all"), ONE)


@pytest.mark.parametrize("kind,make", LET_OUT, ids=LET_OUT_IDS)
def test_call_workflow_lets_it_out_at_the_second_step_after_the_first_steps_record(kind, make):
    executor, calls, monitor, ledger = _executor()
    raised = []
    with pytest.raises(kind) as excinfo:
        executor.call_workflow(_workflow(executor), STEP_MESSAGES, validate={"draft": _raising(make, raised)})
    assert excinfo.value is raised[0] and len(raised) == 1
    assert calls == [CHEAP, CHEAP]
    assert [(r["task"], r["model"], r["outcome"]) for r in monitor.records] == [("judge", CHEAP, "ok")]
    assert math.isclose(ledger.spent_usd("all"), 2 * ONE)


def test_a_rate_limited_from_validate_is_let_out_with_no_run_set():
    executor, calls, monitor, ledger = _executor()
    raised = []
    with pytest.raises(RateLimited) as excinfo:
        executor.call_workflow(_workflow(executor), STEP_MESSAGES, validate=_raising(_rate_limited, raised))
    assert excinfo.value is raised[0] and excinfo.value.run is None   # not the step's own refusal (v1.798)


@pytest.mark.parametrize("form", ["one callable", "a mapping for the first step"])
def test_call_workflow_returns_a_failed_run_on_an_all_models_failed_at_the_first_step(form):
    executor, calls, monitor, ledger = _executor()
    raised = []
    validate = _raising(_all_failed, raised)
    run = executor.call_workflow(_workflow(executor), STEP_MESSAGES,
                                 validate=validate if form == "one callable" else {"judge": validate})
    assert isinstance(run, WorkflowRun) and len(raised) == 1
    assert run.failed_step == "judge" and run.error is raised[0] and run.results == ()
    assert run.routes == (("judge", CHEAP), ("draft", CHEAP))
    assert run.cost_usd == 0.0   # the paid attempt's cost is not in the run's cost
    assert calls == [CHEAP] and monitor.records == []   # one paid call, no record of it
    assert math.isclose(ledger.spent_usd("all"), ONE)   # which the budget keeps spent


def test_call_workflow_returns_a_failed_run_on_an_all_models_failed_at_the_second_step():
    executor, calls, monitor, ledger = _executor()
    raised = []
    run = executor.call_workflow(_workflow(executor), STEP_MESSAGES, validate={"draft": _raising(_all_failed, raised)})
    assert run.failed_step == "draft" and run.error is raised[0] and len(run.results) == 1
    assert run.results[0].model == CHEAP and run.results[0].text == "ok"
    assert math.isclose(run.cost_usd, ONE)   # the first step's attempt alone
    assert calls == [CHEAP, CHEAP]
    assert [(r["task"], r["model"], r["outcome"]) for r in monitor.records] == [("judge", CHEAP, "ok")]
    assert math.isclose(ledger.spent_usd("all"), 2 * ONE)


def test_the_runs_cost_sums_the_attempts_the_callers_exception_holds():
    executor, calls, monitor, ledger = _executor()
    held = Attempt("fiction/other", "error", "made up by the caller", 1.0, 0, 0, 0.5)

    def validate(text):
        raise AllModelsFailed("raised by the caller's validate", (held,), None)

    run = executor.call_workflow(_workflow(executor), STEP_MESSAGES, validate=validate)
    assert run.failed_step == "judge" and run.error.attempts == (held,)
    assert run.cost_usd == 0.5   # the caller's attempt, not the paid one
    assert monitor.records == [] and math.isclose(ledger.spent_usd("all"), ONE)


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

def _design():
    return DESIGN.read_text(encoding="utf-8")


def _rule():
    lines = _design().split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1092 each key checked when the helper is called ")]
    return lines[at + 2], lines[at + 6]


def test_the_rule_names_each_entry_points_outcome():
    rule, _ = _rule()
    assert rule.startswith("    - The rule: ")
    assert ("A caller's own `validate` that raises after a paid provider call or harness run propagates from "
            "`.call`, `.call_pair` and `.call_delegated` with no record of that attempt, whatever it raises, a "
            "`ProviderError` included, since `validate` runs once the call or run has returned, outside step 2's "
            "handler, ") in rule
    assert ("It propagates from `.call_workflow` too, after the earlier steps' records, but for an `AllModelsFailed`, "
            "which v1.732 reads as the step's failure: the run is returned with that step as its `failed_step` and "
            "the caller's exception as its `error`, with no record of that attempt, and its `cost_usd` sums the "
            "earlier steps' attempts and those the exception holds, so none of that step's own, the paid attempt or "
            "one recorded before it (restated at v1.1094, row JSONV1b, review iter-1073 should-fix 2, where it said "
            "\"so not the paid attempt's\"), which a budget keeps spent ") in rule  # from v1.1094 (row JSONV1b)
    assert rule.count("still propagates from the call") == 1   # only inside the mark's quote


def test_the_restated_sentence_carries_its_mark_and_the_v1_1092_words_after_it():
    rule, _ = _rule()
    mark = ("(restated at v1.1093, row JSONV1a, review iter-1072 should-fix 3, where it said \"still propagates from "
            "the call with no record of that attempt\", which a step's `AllModelsFailed` does not do); from v1.1092 a "
            "validator `json_validator` builds is not such a case ")
    assert rule.count(mark) == 1
    assert rule.count("restated at v1.") == 2  # from v1.1094 (row JSONV1b), whose mark is the second
    assert len(rule.encode("utf-8")) <= 6000 and rule.isascii() and not any(d in rule for d in NO_DASH)


def test_the_tests_item_names_this_file():
    _, tests = _rule()
    assert tests.startswith("    - Tests (tests/test_json_validator_keys_v1_1092.py): ")
    assert tests.count(" From v1.1093 (row JSONV1a, review iter-1072 should-fix 3), "
                       "tests/test_validate_raises_v1_1093.py: a `validate` raising a `ZeroDivisionError`, a "
                       "`RateLimited`, a `ProviderError` or an `AllModelsFailed` through `.call`, `.call_pair`, "
                       "`.call_delegated` and `.call_workflow`, there as one callable and as a mapping for the first "
                       "or the second step, each with its provider calls or harness runs, its records and a "
                       "budget's spent, and the run's `failed_step`, `error` and `cost_usd`; the restated sentence "
                       "and its mark, the CHANGELOG line and the Status line. From v1.1094 ") == 1  # from v1.1094 (row JSONV1b)
    assert len(tests.encode("utf-8")) <= 6000 and tests.isascii()


def test_the_changelog_holds_v1_1093_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1093_and_the_status_line_leads_with_it until v1.1094 (row JSONV1b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1093_and_its_clause_comes_second_in_the_status_line until v1.1097 (row MSG1d),
    # whose clause made v1.1093's the line's last, and
    # test_the_changelog_holds_v1_1093_and_its_clause_ends_the_status_line until v1.1098 (row CAL3c),
    # whose clause pushed v1.1093's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-112].startswith("- v1.1093 (2026-12-23): docs and tests (7, row JSONV1a, review iter-1072 "
                               "should-fix 3). ")
    assert line[-112].endswith(" No function, message or output changes.")
    assert line[-113].startswith("- v1.1092 (2026-12-23): ")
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
    assert line[-112].isascii() and not any(d in line[-112] for d in NO_DASH) and len(line[-112].encode("utf-8")) <= 600
    assert " bytes" not in line[-112]  # a CHANGELOG line holds no byte count (15 v1.361)
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row JSONV1b); v1.1093, " not in status  # from v1.1098 (row CAL3c), whose clause pushed v1.1093's off
    assert "its tests pin each (row JSONV1a)" not in status  # from v1.1098 (row CAL3c)
    assert status.endswith("(row STATSKEY1)" + END) and "(row EXEC2)" not in status and "; v1.1088, " not in status  # from v1.1204 (row CL1)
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
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
