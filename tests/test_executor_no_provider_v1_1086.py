"""DESIGN 7 v1.1086 (row EXEC1a, review iter-1064 should-fix 1 and 2): on an executor whose ``provider`` is None,
``.call``, ``.call_workflow`` and a ``.call_delegated`` given no ``harness`` raise a ``ValueError`` as their first
step, before any argument check, ``select``, clock read, ``now()``, ID, ledger hold, rate limiter reservation or
record, so a strict budget is no longer charged a billing bound for a call no provider made; ``.record_mode``,
``.call_pair`` and a ``.call_delegated`` given a ``harness`` read no provider and still run."""
import re
from pathlib import Path

import pytest

from model_routing import (Budget, BudgetExceeded, BudgetLedger, Completion, Executor, FakeProvider, Model, Monitor,
                           Registry, Router, Stats, Task, Variant)
from test_call_delegated_pair import BRIEF, decide
from test_call_pair import FIRST, TS, harness
from test_record_mode import delegated
from test_select_pair import LEAVES, ROOTS, router as pair_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
MESSAGES = [{"role": "user", "content": "x"}]
V1_691 = "- v1.691 the depth in a hand-off's tags (row DEL3, 13.1 and 13.6 v1.691): "
WORDS = ("{} needs a provider: this executor has provider None, so only record_mode, call_pair and call_delegated "
         "with a harness can run on it")
CHEAP, CAPPED = "fiction/cheap", "fiction/cheap@capped"


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _refusal(method):
    return "^" + re.escape(WORDS.format(method)) + "$"


class _Ledger(BudgetLedger):
    """A ledger that logs each hold and settle it is asked for."""

    def __init__(self, budgets):
        super().__init__(budgets)
        self.log = []

    def reserve(self, *args, **kwargs):
        self.log.append(("reserve", kwargs.get("bound_usd")))
        return super().reserve(*args, **kwargs)

    def settle(self, hold, cost_usd):
        self.log.append(("settle", cost_usd))
        return super().settle(hold, cost_usd)

    def settle_unpriced(self, hold):
        self.log.append(("settle_unpriced",))
        return super().settle_unpriced(hold)


class _Limiter:
    """A rate limiter double that logs each call the executor makes on it (v1.873's three methods)."""

    def __init__(self):
        self.log = []

    def reserve(self, *args, **kwargs):
        self.log.append(("reserve", args))

    def reserve_all(self, *args, **kwargs):
        self.log.append(("reserve_all", args))

    def close(self, *args, **kwargs):
        self.log.append(("close", args))


class _Counted:
    """An executor with no provider whose clock, ``now`` and ``id_factory`` count their calls."""

    def __init__(self, route, **kwargs):
        self.reads, self.stamps, self.ids = [], [], []
        self.monitor = Monitor()
        self.ex = Executor(route, None, monitor=self.monitor, clock=self.clock, now=self.now,
                           id_factory=self.new_id, **kwargs)

    def clock(self):
        self.reads.append(1)
        return 0.0

    def now(self):
        self.stamps.append(TS)
        return TS

    def new_id(self):
        self.ids.append(f"c{len(self.ids)}")
        return self.ids[-1]

    def untouched(self):
        return self.reads == [] and self.stamps == [] and self.ids == [] and self.monitor.records == []


def _router(capped):
    model_id = CAPPED if capped else CHEAP
    variant = Variant("capped", provider_options={"max_tokens": 100}) if capped else None
    registry = Registry([Model(id=model_id, family="small", price_in=1.0, price_out=2.0, context_window=8000,
                               variant=variant)])
    stats = Stats()
    stats.add("judge", model_id, 90, 100)
    task = Task(name="judge", bar=0.7, min_samples=10, expected_input_tokens=1000, expected_output_tokens=200)
    return Router(registry, {"judge": task}, stats)


# --- the probe cases: each guard of .call, refused before it acts ---------------------------------

@pytest.mark.parametrize("capped, budget", [
    (True, Budget("all", 10.0, "refuse", strict=True)),   # to v1.1085: the $0.0081 bound held and charged
    (False, Budget("all", 10.0, "refuse", strict=True)),  # to v1.1085: refused with one budget record
    (True, Budget("all", 10.0, "refuse")),                # to v1.1085: held, then settled 0.0
    (False, Budget("all", 10.0, "downgrade")),
], ids=["strict-capped", "strict-uncapped", "refuse-capped", "downgrade-uncapped"])
def test_a_call_under_a_ledger_is_refused_with_no_hold_settle_or_record(capped, budget):
    ledger = _Ledger([budget])
    counted = _Counted(_router(capped), ledger=ledger)
    with pytest.raises(ValueError, match=_refusal("call")):
        counted.ex.call("judge", MESSAGES)
    assert ledger.log == [] and ledger.events == () and counted.untouched()


def test_the_strict_capped_bound_is_the_one_v1_1085_charged():
    """The $0.0081 v1.1086's lead names: the capped model's billing bound (4.6 v1.597), 7,900 input tokens and 100
    output at 1.0 and 2.0 USD per million."""
    import model_routing
    model = _router(True).registry.get(CAPPED)
    assert model_routing.billing_bound(model) == pytest.approx((7900 * 1.0 + 100 * 2.0) / 1e6) == pytest.approx(0.0081)


def test_a_call_under_a_rate_limiter_is_refused_with_no_reservation():
    limiter = _Limiter()
    counted = _Counted(_router(False), rate_limiter=limiter)
    with pytest.raises(ValueError, match=_refusal("call")):
        counted.ex.call("judge", MESSAGES)
    assert limiter.log == [] and counted.untouched()


def test_a_call_with_a_deadline_is_refused_with_no_clock_read():
    counted = _Counted(_router(False))
    with pytest.raises(ValueError, match=_refusal("call")):
        counted.ex.call("judge", MESSAGES, deadline_s=5)
    assert counted.untouched()


def test_the_provider_is_named_before_a_bad_argument():
    counted = _Counted(_router(False))
    for kwargs in ({"messages": "x"}, {"messages": MESSAGES, "tags": 5}, {"messages": MESSAGES, "deadline_s": -1}):
        with pytest.raises(ValueError, match=_refusal("call")):
            counted.ex.call("judge", **kwargs)
        with pytest.raises(ValueError, match=_refusal("call")):
            counted.ex.call("no such task", **kwargs)
    assert counted.untouched()


# --- .call_workflow and .call_delegated ---------------------------------------------------------

def test_call_workflow_is_refused_before_its_decision_check():
    counted = _Counted(_router(False))
    with pytest.raises(ValueError, match=_refusal("call_workflow")):
        counted.ex.call_workflow(None, {})
    assert counted.untouched()


def test_a_hand_off_given_no_harness_is_refused_under_a_strict_ledger_and_before_its_mode_check():
    route, decision = delegated()
    ledger = _Ledger([Budget("all", 10.0, "refuse", strict=True)])
    counted = _Counted(route, ledger=ledger)
    with pytest.raises(ValueError, match=_refusal("call_delegated")):
        counted.ex.call_delegated(decision, BRIEF)
    with pytest.raises(ValueError, match=_refusal("call_delegated")):
        counted.ex.call_delegated(None, BRIEF)  # no decision read: the provider check comes first
    assert ledger.log == [] and counted.untouched()


# --- what reads no provider still runs ----------------------------------------------------------

def test_call_pair_and_a_hand_off_given_a_harness_run_with_no_provider():
    calls = []
    ex = Executor(pair_router(solo=False), None, monitor=Monitor(), now=lambda: TS)
    result = ex.call_pair("t", ROOTS, LEAVES, BRIEF, harness(calls))
    assert (result.text, result.model) == ("answer", FIRST) and len(ex.monitor.records) == 1
    result = ex.call_delegated(decide(), BRIEF, harness=harness(calls))
    assert (result.text, result.model) == ("answer", FIRST) and len(ex.monitor.records) == 2
    assert [call[:2] for call in calls] == [("r/strong", "l/cheap")] * 2


def test_record_mode_still_runs_with_no_provider():
    route, decision = delegated()
    monitor = Monitor()
    record = Executor(route, None, monitor=monitor, now=lambda: TS).record_mode(decision, "inline", 5000)
    assert record["actual_mode"] == "inline" and monitor.records == [record]


def test_a_provider_set_after_the_build_is_read_when_the_call_starts():
    paid = []
    ex = Executor(_router(False), None, monitor=Monitor(), clock=lambda: 0.0)
    ex.provider = FakeProvider({CHEAP: lambda received: paid.append(received) or Completion("ok", 31, 7)})
    assert ex.call("judge", MESSAGES).model == CHEAP and len(paid) == 1
    ex.provider = None
    with pytest.raises(ValueError, match=_refusal("call")):
        ex.call("judge", MESSAGES)
    assert len(paid) == 1 and len(ex.monitor.records) == 1


def test_a_strict_ledger_with_a_provider_still_charges_as_before():
    """The refusal is the provider check alone: with a provider, v1.597's strict budget still refuses a model with
    no output maximum, as at v1.1085."""
    ex = Executor(_router(False), FakeProvider({CHEAP: lambda received: Completion("ok", 31, 7)}), monitor=Monitor(),
                  ledger=BudgetLedger([Budget("all", 10.0, "refuse", strict=True)]))
    with pytest.raises(BudgetExceeded, match="is strict and refuses a call of 'fiction/cheap'"):
        ex.call("judge", MESSAGES)


def test_the_docstrings_say_so():
    doc = " ".join(Executor.__doc__.split())
    assert ("From v1.1086 ``.call``, ``.call_workflow`` and a ``.call_delegated`` given no ``harness`` refuse, as their "
            "first step, an executor whose ``provider`` is None, while ``.record_mode``, ``.call_pair`` and a "
            "``.call_delegated`` given a ``harness`` run on it (DESIGN 7 v1.1086).") in doc
    for method in (Executor.call, Executor.call_workflow, Executor.call_delegated):
        assert "(DESIGN 7 v1.1086)" in " ".join(method.__doc__.split()), method.__name__


# --- DESIGN, CHANGELOG and the Status line ------------------------------------------------------

def _block():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [k for k, x in enumerate(lines) if x.startswith("- v1.1086 ")]
    [end] = [k for k, x in enumerate(lines) if x.startswith("- v1.1088 ")]  # from v1.1088 (row EXEC2), V1_691 before
    assert lines[end + 5].startswith("- v1.1089 ")  # from v1.1089 (row EXEC3), after v1.1088's block
    assert lines[end + 50].startswith(V1_691)  # from v1.1191 (row IDX2), whose five lines follow v1.1190's five, which follow v1.1186's six, v1.1185's six, v1.1120's eight, v1.1113's four and v1.1103's five
    return lines[start:end], lines[start - 1]


def test_design_7_states_v1_1086_after_v1_1085s_block_and_before_v1_1088s_bullet():
    # named test_design_7_states_v1_1086_after_v1_1085s_block_and_before_v1_691s_bullet until v1.1088 (row EXEC2),
    # whose bullet follows v1.1086's block, v1.691's next after it
    block, before = _block()
    assert before.startswith("  - Tests (tests/test_executor_args_v1_1085.py): ")
    assert len(block) == 5 and all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in block)
    assert block[0].startswith("- v1.1086 an executor with no provider refuses the calls that need one (row EXEC1a, "
                               "review iter-1064 should-fix 1 and 2; ")
    heads = ["  - Checks: ", "  - The rule: ", "  - Changed: ", "  - Tests (tests/test_executor_no_provider_v1_1086.py): "]
    assert all(x.startswith(head) for x, head in zip(block[1:], heads))
    text = DESIGN.read_text(encoding="utf-8")
    seven = text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring and cost attribution")]
    assert seven.count("- v1.1086 ") == 1


def test_the_block_names_each_probe_case_and_the_words():
    block = _block()[0]
    for said in ("held the call's billing bound, $0.0081, and `settle_unpriced` charged it, with no record",
                 "refused the call with one budget record (v1.598)", "held the call's estimate and settled 0.0",
                 "one reservation of the model at 201 tokens", "a `deadline_s` read the clock 3 times (v1.876)",
                 # restated at v1.1087 (row EXEC1b, review iter-1065 nit 6), where it read "On c3024836: "
                 "At v1.1085 (restated at v1.1087, row EXEC1b, review iter-1065 nit 6, where it named the probe's "
                 "commit, as no other probe here does): "):
        assert said in block[0], said
    assert "`" + WORDS.format("<method>") + "`" in block[1]
    assert "before v1.11's mode check, so a call that also has a bad argument names the provider" in block[1]
    assert "not the value the executor was built with" in block[1]
    assert "refused, not documented (the row's other way)" in block[2]
    # restated at v1.1087 (row EXEC1b, review iter-1065 should-fix 1): The rule now names a `.call_workflow` too and
    # quotes these words, so the pin reads them in the quote and the new words beside it
    assert "where it said \"A `.call` whose routed entries are all procedures (v1.578) whose `fn` makes no model call " \
           "needs no provider either" in block[2]
    assert "and a `.call_workflow` each of whose steps is so answered (v1.734), need no provider either" in block[2]


def test_v1_1085s_items_gain_forward_marks():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [k for k, x in enumerate(lines) if x.startswith("- v1.1085 ")]
    assert lines[start + 2].startswith("  - The rule: ")
    assert lines[start + 2].endswith("a strict budget's refusal and its record among them (row EXEC1a); from v1.1086 "
                                     "`.call`, `.call_workflow` and a `.call_delegated` given no `harness` refuse such "
                                     "an executor first, with no hold, reservation or record (v1.1086). `clock`, `now` "
                                     "and `id_factory` are checked by `callable` alone: the executor calls each with no "
                                     "argument, and calling one when it is built would move a fake clock or an ID "
                                     "sequence the caller steps. `now` is checked with no monitor and no ledger too, "
                                     "though such an executor calls it only in `.record_mode`, which builds the record "
                                     "it returns from it.")
    assert lines[start + 5].startswith("  - Tests (tests/test_executor_args_v1_1085.py): ")
    assert ("a `provider` of None taken, its plain `.call` raising the `AttributeError` with no record, from v1.1086 "
            "v1.1086's `ValueError`;") in lines[start + 5]


def test_the_changelog_holds_v1_1086_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1086_and_the_status_line_leads_with_it until v1.1087 (row EXEC1b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1086_and_its_clause_comes_second_in_the_status_line until v1.1090 (row EXEC3a),
    # whose clause made v1.1086's the line's last, and
    # test_the_changelog_holds_v1_1086_and_its_clause_ends_the_status_line until v1.1091 (row EXCL1),
    # whose clause pushed v1.1086's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-119].startswith("- v1.1086 (2026-12-22): spec, code and tests (7, row EXEC1a, review iter-1064 "
                               "should-fix 1 and 2). ")
    assert line[-119].endswith(" `.record_mode`, `.call_pair` and a hand-off given a harness still run.")
    assert line[-120].startswith("- v1.1085 (2026-12-22): ")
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
    assert sum(x.startswith("- v1.1086 ") for x in line) == 1
    assert _no_dash(line[-119]) and len(line[-119].encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    # restated at v1.1087 (row EXEC1b, review iter-1065 nit 2), where it said "on an executor built with provider
    # None", since the check reads the attribute when the call starts; the CHANGELOG line keeps v1.1086's words
    clause = ("v1.1086, spec, code and tests: on an executor whose `provider` is None, `.call`, `.call_workflow` and "
              "a `.call_delegated` given no `harness` raise a `ValueError` first, before any hold, reservation, clock "
              "read, ID or record, so such an executor no longer charges a strict budget's billing bound for a call "
              "no provider made, while `.record_mode`, `.call_pair` and a hand-off given a harness still run "
              "(row EXEC1a)")
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert clause not in status and "; v1.1086, " not in status and "(row EXEC1a)" not in status  # from v1.1091 (row EXCL1)
    assert status.endswith(" (row STATSKEY1)" + END)  # from v1.1204 (row CL1)
    assert "; v1.1081, " not in status and "(row MSG1c)" not in status  # v1.1086's clause pushed v1.1081's off
    assert "; v1.1082, " not in status and "(row ROUTER1)" not in status  # from v1.1087 (row EXEC1b)
    assert "; v1.1085, " not in status and "(row EXEC1)" not in status  # from v1.1090 (row EXEC3a)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
