"""DESIGN 7 v1.1086, restated at v1.1087 (row EXEC1b, review iter-1065 should-fix 1 and 2, nits 1 to 6): a `.call`
and a `.call_workflow` that a procedure making no model call answers needed no provider to v1.1085 and are refused
too on an executor whose ``provider`` is None, with an executor whose provider double's ``complete`` raises as the
way out; such an executor answers no call that reaches a model; and `.call`'s provider check comes before each
argument check it makes ahead of v1.1076's ``messages`` check, not only before that one."""
import inspect
import re
from pathlib import Path

import pytest

from model_routing import (Executor, FakeProvider, Model, Monitor, Procedure, ProcedureResult, Registry, Router,
                           Stats, Task, Workflow)
from model_routing.executor import _check_provided
from test_executor_no_provider_v1_1086 import MESSAGES, _Counted, _no_dash, _refusal

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
V1_691 = "- v1.691 the depth in a hand-off's tags (row DEL3, 13.1 and 13.6 v1.691): "
RUNS = []


def _shape(value, call):
    RUNS.append(value)
    return ProcedureResult("shaped in code", tool_calls=2)


CODE = Procedure("shape", "v2", _shape, max_model_calls=0, max_tool_calls=2)   # proc:shape@v2, names no model
STEP_MESSAGES = {"extract": [{"role": "user", "content": "pull"}], "check": [{"role": "user", "content": "check"}]}


class _Raising:
    """A provider double whose ``complete`` raises: the way out v1.1086's The rule names."""

    def __init__(self):
        self.calls = 0

    def complete(self, model, messages, **kwargs):
        self.calls += 1
        raise RuntimeError("no model call is made on this executor")


def _call_router():
    """A task whose route is the procedure alone: a model is registered, but only the procedure has trials."""
    stats = Stats()
    stats.add("t", CODE.id, 95, 100, cost_usd=0.01)
    return Router(Registry([Model("fiction/best", "fam-c", 10.0, 30.0, 100_000)]),
                  {"t": Task("t", bar=0.8, min_samples=10)}, stats)


def _workflow():
    """A two-step workflow whose admitted pick routes each step to the procedure alone."""
    stats = Stats()
    stats.add_workflow_runs("review", (("extract", CODE.id), ("check", CODE.id)), 40, 40, 0.4)
    for step in ("extract", "check"):
        stats.add(step, CODE.id, 40, 40, cost_usd=0.01)
    tasks = {"extract": Task("extract", bar=0.8, min_samples=30), "check": Task("check", bar=0.8, min_samples=30)}
    router = Router(Registry([Model("f/a", "a", 0.1, 0.3, 100_000)]), tasks, stats)
    decision = router.select_workflow(Workflow("review", ["extract", "check"], 0.5), procedures=[CODE])
    return router, decision


def test_the_routes_are_the_procedure_alone():
    decision = _call_router().select("t", procedures=[CODE])
    assert (decision.primary, decision.fallbacks) == (CODE.id, ())
    _, picked = _workflow()
    assert picked.chosen.admitted is True and picked.chosen.routes == (("extract", CODE.id), ("check", CODE.id))


# --- should-fix 1: the two calls that needed no provider, refused, and the way out ----------------------

def test_a_call_a_procedure_answers_is_refused_on_no_provider_with_no_fn_run():
    RUNS.clear()
    counted = _Counted(_call_router())
    with pytest.raises(ValueError, match=_refusal("call")):
        counted.ex.call("t", MESSAGES, procedures=[CODE])
    assert RUNS == [] and counted.untouched()


def test_a_workflow_of_procedure_steps_is_refused_on_no_provider_with_no_fn_run():
    RUNS.clear()
    router, decision = _workflow()
    counted = _Counted(router)
    with pytest.raises(ValueError, match=_refusal("call_workflow")):
        counted.ex.call_workflow(decision, STEP_MESSAGES, procedures=[CODE])
    assert RUNS == [] and counted.untouched()


def test_each_runs_on_a_provider_double_whose_complete_raises_with_no_provider_call():
    RUNS.clear()
    provider, monitor = _Raising(), Monitor()
    ex = Executor(_call_router(), provider, monitor=monitor, clock=lambda: 0.0, now=lambda: "2026-12-23T00:00:00Z")
    result = ex.call("t", MESSAGES, procedures=[CODE])
    assert (result.model, result.text) == (CODE.id, "shaped in code") and len(monitor.records) == 1
    router, decision = _workflow()
    ex = Executor(router, provider, monitor=monitor, clock=lambda: 0.0, now=lambda: "2026-12-23T00:00:00Z")
    run = ex.call_workflow(decision, STEP_MESSAGES, procedures=[CODE])
    assert [(r.model, r.text) for r in run.results] == [(CODE.id, "shaped in code")] * 2
    assert provider.calls == 0 and len(RUNS) == 3 and len(monitor.records) == 3


# --- should-fix 2: the provider is named before each argument check ahead of messages ------------------

@pytest.mark.parametrize("kwargs, own", [
    ({"pin_route": 5}, "pin_route must be None or a non-empty string, got 5"),
    ({"pinned_by": ""}, "pinned_by must be None or a non-empty string, got ''"),
    ({"pin_route": "fiction/best"}, "a pinned call needs a pinned_by tag"),
    ({"pinned_by": "x"}, "pinned_by needs a pin_route"),
    ({"prompt_tokens": -1}, "prompt_tokens must be an integer >= 0, got -1"),
    ({"signals": 5}, "signals must be None or a mapping, got int"),
    ({"session_id": ""}, "session_id must be None or a non-empty string, got ''"),
    # review iter-1066 should-fix 1: the eighth, v1.697's check after _check_session_id
    ({"session_id": "s", "procedures": [CODE]}, "a session_id cannot run with signals or procedures in this version"),
], ids=["pin_route", "pinned_by", "pin-without-pinned_by", "pinned_by-without-pin", "prompt_tokens", "signals",
        "session_id", "session_id-with-procedures"])
def test_call_names_the_provider_before_each_argument_check_ahead_of_messages(kwargs, own):
    provided = Executor(_call_router(), FakeProvider({}), monitor=Monitor(), clock=lambda: 0.0)
    with pytest.raises(ValueError, match="^" + re.escape(own) + "$"):  # each is a bad argument with a provider
        provided.call("t", MESSAGES, **kwargs)
    counted = _Counted(_call_router())
    with pytest.raises(ValueError, match=_refusal("call")):
        counted.ex.call("t", MESSAGES, **kwargs)
    assert counted.untouched()


# --- nits 1 and 4: the annotation and the docstring -----------------------------------------------------

def test_the_provider_parameter_is_annotated_optional():
    assert inspect.signature(Executor).parameters["provider"].annotation == "Optional[Provider]"


def test_check_provideds_docstring_names_the_leads_list():
    doc = " ".join(_check_provided.__doc__.split())
    assert "draws" not in doc
    assert ("makes no ``select``, clock read, ``now()``, ID, ledger hold, rate limiter reservation or record for a "
            "call no provider can make (v1.1086's lead's list, from v1.1087)") in doc


# --- DESIGN, CHANGELOG and the Status line ------------------------------------------------------------

def _block():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [k for k, x in enumerate(lines) if x.startswith("- v1.1086 ")]
    assert lines[start + 5].startswith("- v1.1088 ")  # from v1.1088 (row EXEC2), whose block follows v1.1086's
    assert lines[start + 10].startswith("- v1.1089 ")  # from v1.1089 (row EXEC3), whose block follows v1.1088's
    assert lines[start + 55].startswith(V1_691)  # from v1.1191 (row IDX2), whose five lines follow v1.1190's five, which follow v1.1186's six, v1.1185's six, v1.1120's eight, v1.1113's four and v1.1103's five
    return lines[start:start + 5]


def test_the_lead_is_restated_in_place():
    lead = _block()[0]
    assert ("the three entry points whose route can make provider calls (restated at v1.1087, row EXEC1b, review "
            "iter-1065 should-fix 1, where it said \"whose route makes provider calls\", which a route a procedure "
            "answers with no model call does not), raise a `ValueError`") in lead
    assert ("The row asked for `.call`, `.call_pair` and `.call_delegated`: `.call_workflow` is in the list, since "
            "each of its steps runs `_execute` as a `.call` does, and `.call_pair` is not, since `_run_pair` never "
            "reads the provider (from v1.1087, row EXEC1b, review iter-1065 nit 5). To v1.1085 ") in lead
    assert "At v1.1085 (restated at v1.1087, row EXEC1b, review iter-1065 nit 6, " in lead
    assert re.search(r"\bOn [0-9a-f]{8}: ", DESIGN.read_text(encoding="utf-8")) is None  # no probe dated by hash


def test_the_rule_is_restated_in_place():
    rule = _block()[2]
    # review iter-1066 nit 1: "through its provider", since `.call_pair` and a harness hand-off are still answered
    assert ("since such an executor answers no call that reaches a model through its provider (restated at v1.1087, "
            "row EXEC1b, review iter-1065 should-fix 1, where it said \"answers no call\"), so what a guard did") in rule
    assert ("A `.call` that a procedure (v1.578) whose `fn` makes no model call answers before any model of its "
            "route is tried, as one whose routed entries are all such procedures is, and a `.call_workflow` each of "
            "whose steps is so answered (v1.734), need no provider either, and to v1.1085 each ran on an executor "
            "whose `provider` was None; but `select` picks a route only after the point the check comes before, so "
            "each is refused too, and an executor built for one takes any object with a callable `complete`, such "
            "as a double whose `complete` raises, which such a call never calls (restated at v1.1087, row EXEC1b, "
            "review iter-1065 should-fix 1, where it said \"A `.call` whose routed entries are all procedures "
            "(v1.578) whose `fn` makes no model call needs no provider either, but `select` picks the route only "
            "after the point the check comes before, so such a call is refused too, and an executor built for it "
            "takes any object with a callable `complete`\").") in rule
    assert rule.count("such an executor answers no call") == 1


def test_changed_and_tests_name_v1_1087():
    changed, tests = _block()[3], _block()[4]
    assert ("From v1.1087 (row EXEC1b, review iter-1065 nits 1, 2 and 4) `Executor`'s `provider` parameter is "
            "annotated `Optional[Provider]`, as v1.1085 takes None;") in changed
    assert changed.endswith(" No function, message or output changes.")
    assert ("the provider named before a bad `messages`, `tags` or `deadline_s` and an unknown task (restated at "
            "v1.1087, row EXEC1b, review iter-1065 nit 3, where it said \"before a bad `messages`\");") in tests
    assert "the $0.0081 bound by `billing_bound`, a strict ledger with a provider still refusing as at v1.1085" in tests
    assert "tests/test_executor_no_provider_restated_v1_1087.py: " in tests
    assert ("`.call` given `pin_route=5`, `pinned_by=\"\"`, a `pin_route` with no `pinned_by` or a `pinned_by` with no "
            "`pin_route`, `prompt_tokens=-1`, `signals=5`, `session_id=\"\"` or a `session_id` with `procedures`, the "
            "eight argument checks it makes before v1.1076's `messages` check (the eighth from review iter-1066 "
            "should-fix 1), each first shown to raise its own `ValueError` on an executor with a provider and then "
            "refused naming the provider;") in tests
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in _block())


def test_the_changelog_holds_v1_1087_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1087_and_the_status_line_leads_with_it until v1.1088 (row EXEC2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1087_and_its_clause_comes_second_in_the_status_line until v1.1091 (row EXCL1),
    # whose clause made v1.1087's the line's last, and
    # test_the_changelog_holds_v1_1087_and_its_clause_ends_the_status_line until v1.1092 (row JSONV1),
    # whose clause pushed v1.1087's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-118].startswith("- v1.1087 (2026-12-23): docs and tests (7, row EXEC1b, review iter-1065 should-fix "
                               "1 and 2, nits 1 to 6). ")
    assert line[-118].endswith(" No function, message or output changes.")
    assert line[-119].startswith("- v1.1086 (2026-12-22): ")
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
    assert sum(x.startswith("- v1.1087 ") for x in line) == 1
    assert _no_dash(line[-118]) and len(line[-118].encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    clause = ("v1.1087, docs and tests: DESIGN 7 v1.1086 names a `.call` and a `.call_workflow` that a procedure "
              "making no model call answers as calls that needed no provider and are refused too, says such an "
              "executor answers no call that reaches a model through its provider, and its tests pin both, the way "
              "out and `.call`'s check before every argument check (row EXEC1b)")
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert clause not in status and "; v1.1087, " not in status and "(row EXEC1b)" not in status  # from v1.1092 (row JSONV1)
    assert status.endswith(" (row STATSKEY1)" + END)  # from v1.1204 (row CL1)
    assert "; v1.1082, " not in status and "(row ROUTER1)" not in status  # v1.1087's clause pushed v1.1082's off
    assert "; v1.1083, " not in status and "(row ROUTER1a)" not in status  # from v1.1088 (row EXEC2)
    assert "; v1.1086, " not in status and "(row EXEC1a)" not in status  # from v1.1091 (row EXCL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
