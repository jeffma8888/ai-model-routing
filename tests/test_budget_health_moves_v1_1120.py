"""DESIGN 7 v1.1120 (row HEALTH4, 7 v1.1103's Not in this version, review iter-1085 nit 2): a call that ends on a
`BudgetExceeded` after a health rule skipped one of its entries keeps that skip.

To v1.1119 such a skip was noted only on an attempt record written after it, so in a call that wrote none, a route of
f/a then f/b under a budget that refuses each hold with f/a open (skipped, then f/b refused) or f/b open (f/a refused,
then f/b skipped), the skip was on no record and on no exception, which held no `.health_moves` at all. From v1.1120
`BudgetExceeded` holds `.health_moves`, `()` as the class sets it, and the handler of `.call`, of a hand-off given no
`harness` and of a workflow step that sets `.attempts` and `.decision` on a `BudgetExceeded` leaving the call sets it
right after them to a copy of each skip of the call so far, in route order. The `refused` budget record keeps its keys.
Committed ahead of the code (v1.1120 red commit): every test below that reads a raised `BudgetExceeded`'s
`.health_moves`, a docstring or the spec fails on v1.1119.
"""

import inspect
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Budget, BudgetExceeded, BudgetLedger, Executor, FakeProvider
from model_routing import budget as budget_module
from model_routing import executor as executor_module
from test_call_delegated_pair import BRIEF as PAIR_BRIEF, decide
from test_call_pair import MESSAGES as PAIR_MESSAGES, harness
from test_delegated_rate_limits import BRIEF, _decision as delegate_decision, _router as delegated_router
from test_executor_health import MESSAGES, _down, _executor, _ok
from test_procedure_rate_limits import PID, SMALL, _proc, _router as procedure_router, _two_calls
from test_select_pair import LEAVES as PAIR_LEAVES, ROOTS as PAIR_ROOTS, router as pair_router
from test_workflow_rate_limits import MESSAGES as STEP_MESSAGES, SCRIPT, WF, _router as workflow_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
TAGS = {"k": "v"}  # the budget applies to the tagged call alone, so an untagged call can open a model first
MODES = pytest.mark.parametrize("mode", ["downgrade", "refuse"])


def _skip(model, until=60.0):
    return {"entry": model, "model": model, "until": until}


def _ledger(mode):
    return BudgetLedger([Budget("d", 1e-9, mode, tags=TAGS)])  # refuses each hold of a tagged call


def _expected(mode, opened, first, second):
    """The model whose refusal the call raises and its `.health_moves`, for a route of ``first`` then ``second``."""
    if opened == first:  # skipped, then the second refused: a move raised at the route's end, or the refusal
        return second, (_skip(first),)
    if mode == "downgrade":  # the first refused and moved past, then the second skipped
        return first, (_skip(second),)
    return first, ()  # a refuse budget raises at the first entry, before the skip


def _opened_call(mode, opened, rule=1):
    executor, provider, log, clock = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok}, open_after_errors=rule,
                                               ledger=_ledger(mode))
    if rule is not None:
        provider.script[opened] = _down
        with pytest.raises(AllModelsFailed):  # an untagged call on the one model: its error opens it
            executor.call("o", MESSAGES, exclude_models=[m for m in ("f/a", "f/b", "f/c") if m != opened])
        provider.script[opened] = _ok
        del provider.calls[:]
        del log.records[:]
    return executor, provider, log


def _check(exc, log, provider, model, moves):
    assert type(exc) is BudgetExceeded and exc.model == model and exc.budget.name == "d" and provider.calls == []
    assert exc.attempts == () and exc.decision is not None
    assert isinstance(exc.health_moves, tuple) and all(type(m) is dict for m in exc.health_moves)
    assert list(exc.health_moves) == list(moves)
    assert [r.get("budget_event") for r in log.records if "budget_event" in r][-1] == "refused"
    assert all("health_moves" not in r for r in log.records)  # the refused budget record keeps its v1.1119 keys


# --- 7 v1.1120: the class ----------------------------------------------------------------------------------------

def test_the_class_sets_an_empty_health_moves_beside_deadline_cut():
    refusal = BudgetExceeded(Budget("d", 1.0, "refuse"), 0.0, 0.0, 0.5, "f/a")
    assert refusal.health_moves == () and refusal.deadline_cut == ()
    strict = BudgetExceeded(Budget("s", 1.0, "refuse", strict=True), 0.0, 0.0, 0.0, "f/a", unbounded=True)
    assert strict.health_moves == ()


def test_a_ledger_reserve_refusal_to_its_caller_holds_an_empty_tuple():
    ledger = BudgetLedger([Budget("d", 1e-9, "refuse")])
    with pytest.raises(BudgetExceeded) as raised:
        ledger.reserve("o", {}, 0.5, "f/a")
    assert raised.value.health_moves == ()


# --- through .call -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("opened", ["f/a", "f/b"])
@MODES
def test_a_call_ending_on_a_budget_refusal_carries_the_skips_so_far(mode, opened):
    executor, provider, log = _opened_call(mode, opened)
    with pytest.raises(BudgetExceeded) as raised:
        executor.call("o", MESSAGES, exclude_models=["f/c"], tags=TAGS)
    model, moves = _expected(mode, opened, "f/a", "f/b")
    _check(raised.value, log, provider, model, moves)
    # the message is unchanged: it names the budget and the model, not the skips
    assert str(raised.value).startswith(f"budget 'd' (1e-09 USD) refuses a call of '{model}': ")


@MODES
def test_a_call_with_no_health_rule_holds_an_empty_tuple(mode):
    executor, provider, log = _opened_call(mode, None, rule=None)
    with pytest.raises(BudgetExceeded) as raised:
        executor.call("o", MESSAGES, exclude_models=["f/c"], tags=TAGS)
    # a downgrade budget moves past f/a and raises f/b's refusal, the last; a refuse budget raises f/a's at once
    assert raised.value.health_moves == () and raised.value.model == ("f/b" if mode == "downgrade" else "f/a")


def test_two_calls_each_carry_their_own_skips():
    executor, provider, log = _opened_call("downgrade", "f/a")
    with pytest.raises(BudgetExceeded) as first:
        executor.call("o", MESSAGES, exclude_models=["f/c"], tags=TAGS)
    with pytest.raises(BudgetExceeded) as second:
        executor.call("o", MESSAGES, exclude_models=["f/c"], tags=TAGS)
    assert first.value is not second.value
    assert list(first.value.health_moves) == list(second.value.health_moves) == [_skip("f/a")]
    assert first.value.health_moves[0] is not second.value.health_moves[0]


# --- through a hand-off given no harness ---------------------------------------------------------------------------

@pytest.mark.parametrize("opened", ["f/a", "f/b"])
@MODES
def test_a_hand_off_given_no_harness_ending_on_a_budget_refusal_carries_the_skips_so_far(mode, opened):
    executor, provider, log, clock = _executor({"f/a": _ok, "f/b": _ok}, router=delegated_router(),
                                               open_after_errors=1, ledger=_ledger(mode))
    provider.script[opened] = _down
    with pytest.raises(AllModelsFailed):
        executor.call("o", BRIEF, exclude_models=["f/b" if opened == "f/a" else "f/a"])
    provider.script[opened] = _ok
    del provider.calls[:]
    del log.records[:]
    with pytest.raises(BudgetExceeded) as raised:
        executor.call_delegated(delegate_decision(executor), BRIEF, tags=TAGS)  # its route f/a then f/b
    model, moves = _expected(mode, opened, "f/a", "f/b")
    _check(raised.value, log, provider, model, moves)


# --- through a workflow step ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("opened", ["f/small", "f/large"])
@MODES
def test_a_workflow_step_ending_on_a_budget_refusal_carries_its_own_calls_skips(mode, opened):
    executor, provider, log, clock = _executor(dict(SCRIPT), router=workflow_router(), open_after_errors=1,
                                               ledger=_ledger(mode))
    provider.script[opened] = _down
    with pytest.raises(AllModelsFailed):
        executor.call("extract", STEP_MESSAGES["extract"],
                      exclude_models=["f/large" if opened == "f/small" else "f/small"])
    provider.script[opened] = SCRIPT[opened]
    del provider.calls[:]
    del log.records[:]
    decision = executor.router.select_workflow(WF, "cost_effective")
    with pytest.raises(BudgetExceeded) as raised:
        executor.call_workflow(decision, STEP_MESSAGES, tags=TAGS)  # the extract step's route, f/small then f/large
    model, moves = _expected(mode, opened, "f/small", "f/large")
    _check(raised.value, log, provider, model, moves)
    assert raised.value.decision.task == "extract"  # the step's own call


# --- a strict budget's refusal of a procedure entry (7 v1.597) ---------------------------------------------------

@MODES
def test_a_strict_budgets_refusal_of_a_procedure_entry_after_a_skip_carries_the_skip(mode):
    # under cost_blind the route is f/b then the procedure; f/b, open, is skipped, and a strict budget refuses the
    # procedure entry, whose tool cost has no bound: a refuse budget at once, a downgrade one as the call's last move
    ledger = BudgetLedger([Budget("s", 1.0, mode, strict=True, tags=TAGS)])
    executor, provider, log, clock = _executor({"f/m": _ok, "f/b": _down}, router=procedure_router(),
                                               open_after_errors=1, ledger=ledger)
    with pytest.raises(AllModelsFailed):  # an untagged call on f/b alone: its error opens it
        executor.call("t", SMALL, "cost_blind", exclude_models=[PID])
    provider.script["f/b"] = _ok
    del provider.calls[:]
    with pytest.raises(BudgetExceeded) as raised:
        executor.call("t", SMALL, "cost_blind", procedures=[_proc(_two_calls)], tags=TAGS)
    exc = raised.value
    assert exc.model == PID and exc.unbounded and exc.budget.name == "s" and provider.calls == []
    assert isinstance(exc.health_moves, tuple) and list(exc.health_moves) == [_skip("f/b")]


# --- the pair path keeps the class's () ---------------------------------------------------------------------------

@MODES
@pytest.mark.parametrize("path", ["call_pair", "call_delegated"])
def test_a_pair_refusal_keeps_an_empty_tuple_under_a_health_rule(path, mode):
    executor = Executor(pair_router(solo=path == "call_pair"), FakeProvider({}), clock=lambda: 0.0,
                        ledger=BudgetLedger([Budget("d", 1e-9, mode)]), open_after_errors=1)
    with pytest.raises(BudgetExceeded) as raised:
        if path == "call_pair":
            executor.call_pair("t", PAIR_ROOTS, PAIR_LEAVES, PAIR_MESSAGES, harness([]))
        else:
            executor.call_delegated(decide(), PAIR_BRIEF, harness=harness([]))
    assert raised.value.health_moves == ()


# --- the code and its docstrings ------------------------------------------------------------------------------------

def test_the_handler_sets_the_field_right_after_attempts_and_decision():
    source = inspect.getsource(executor_module.Executor._execute)
    at = source.index("        except BudgetExceeded as exc:\n")
    body = source[at:].split("\n")[1:4]
    assert body[0] == "            exc.attempts, exc.decision = tuple(attempts), decision"
    assert body[1].startswith("            exc.health_moves = tuple(dict(move) for move in health or ())")
    assert body[2] == "            raise"
    init = inspect.getsource(budget_module.BudgetExceeded.__init__)
    assert init.count("self.health_moves: tuple = ()") == 1
    assert init.index("self.deadline_cut") < init.index("self.health_moves")


def test_the_docstrings_name_the_field():
    doc = " ".join(BudgetExceeded.__doc__.split())
    assert ("``health_moves``, ``()``, is what the handler of ``Executor.call``, of a hand-off given no ``harness`` "
            "and of a workflow step sets on the one leaving the call, right after ``attempts`` and ``decision``: a "
            "copy of each skip of the call so far, in route order, as ``AllModelsFailed`` holds them (7 v1.1120).") in doc
    call = " ".join(Executor.call.__doc__.split())
    assert ("From v1.1120 a :class:`BudgetExceeded` it raises holds ``.health_moves`` the same way, each skip of the "
            "call so far, ``()`` with none (DESIGN 7 v1.1120).") in call


# --- the spec -----------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


HEAD_7 = "- v1.1120 a skip kept on a closing `BudgetExceeded` (row HEALTH4, 7 v1.1103's Not in this version, "
SUBS = ["Which refusals", "Records", "Stated limits", "Unchanged", "Restated in place", "Code",
        "Tests (tests/test_budget_health_moves_v1_1120.py)"]


def test_design_7_v1_1120_follows_v1_1113s_tests_item_and_states_each_part():
    lines = _lines()
    seven = next(i for i, x in enumerate(lines) if x.startswith("## 7. Execution with fallback"))
    eight = next(i for i, x in enumerate(lines) if x.startswith("## 8. Monitoring"))
    [at] = [i for i in range(seven, eight) if lines[i].startswith(HEAD_7)]
    assert lines[at - 1].startswith("  - Tests (tests/test_pair_refusal_health_moves_v1_1113.py): ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == SUBS and lines[k].startswith("- v1.1185 a provider's counts within `2**53` ")  # v1.691's until v1.1185 (row COMPTOK1)
    lead = lines[at]
    for words in ("From v1.1120 `BudgetExceeded` holds `.health_moves`, `()` as the class sets it, ",
                  "sets `.health_moves` right after them, to a tuple of a copy of each skip of the call so far, in "
                  "route order, ",
                  "holds for that `BudgetExceeded` to v1.1119 only."):
        assert lead.count(words) == 1, words
    which = lines[at + 1]
    assert "A refusal raised before the call's first skip holds `()`" in which
    assert "Every other `BudgetExceeded` keeps `()`, the value the class sets: " in which
    assert "keeps its v1.1119 keys, with no `health_moves`" in lines[at + 2]
    for x in lines[at:k]:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000


def test_design_7_v1_1103s_not_in_this_version_item_is_restated_in_place():
    lines = _lines()
    [x] = [x for x in lines if x.startswith("  - Not in this version: a downgrade move's `BudgetExceeded` that a "
                                            "route loop raises after a skip (v1.596) ")]
    assert x.endswith("there, as v1.837 says (row HEALTH4), to v1.1119; from v1.1120 that exception, and every other "
                      "`BudgetExceeded` such a call raises, carries the call's skips in `.health_moves` (7 v1.1120; "
                      "restated at v1.1120, row HEALTH4).")


LINE = ("- v1.1120 (2026-12-25): spec, code and tests (7, row HEALTH4, review iter-1085 nit 2). `BudgetExceeded` gains "
        "`.health_moves`, `()` with no skip, which `.call`, a hand-off given no `harness` and a workflow step set to "
        "the call's health skips so far on each one that leaves the call, a downgrade move or a `refuse` budget's "
        "refusal, so a skip after the call's last attempt record is no longer lost. No record changes.")
CLAUSE = ("v1.1120, spec, code and tests: a `BudgetExceeded` that ends a `.call`, a hand-off given no `harness` or a "
          "workflow step after a health rule skipped one of its entries carries the skip in `.health_moves`, as a "
          "closing `RateLimited` does from v1.1103, so a skip with no attempt record after it is no longer lost "
          "(row HEALTH4)")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def test_the_changelog_holds_v1_1120_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1120_and_the_status_line_leads_with_it until v1.1121 (row FAM1b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1120_and_its_clause_comes_second_in_the_status_line until v1.1124 (row WF1),
    # whose clause made v1.1120's the line's last, and
    # test_the_changelog_holds_v1_1120_and_its_clause_ends_the_status_line until v1.1125 (row PRIOR2),
    # whose clause pushed v1.1120's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-85] == LINE
    assert line[-86].startswith("- v1.1119 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1120 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row FAM1b); v1.1120, " not in status and CLAUSE not in status  # from v1.1125 (row PRIOR2), whose clause pushed v1.1120's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SLICE2)" not in status and "; v1.1115, " not in status  # from v1.1204 (row CL1)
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
