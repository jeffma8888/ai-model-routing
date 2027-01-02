"""DESIGN 7 v1.1085 (row EXEC1, SCOUT iter 1060 probe): ``Executor`` refuses, when it is built, a ``router`` that is
no ``Router``, a ``provider`` or ``monitor`` that is not None and is a class or has no callable ``complete`` or
``record``, a ``clock`` that is not callable and a ``now`` or ``id_factory`` that is neither None nor callable, each
with a ``ValueError`` naming the argument and its type, before any attribute is set and so before any provider call; a
subclass and a test double still pass (review iter-1064 nit 2)."""
import functools
import re
from pathlib import Path

import pytest

import model_routing.executor as executor_module
from model_routing import Budget, BudgetLedger, Completion, Executor, FakeProvider, Model, Monitor, Registry, Router, \
    Stats, Task
from model_routing.delegation import _PerCallRouter, _WorkCallsRouter

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
MESSAGES = [{"role": "user", "content": "x"}]


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _registry():
    return Registry([Model(id="fiction/cheap", family="small", price_in=1.0, price_out=2.0, context_window=8000),
                     Model(id="fiction/mid", family="medium", price_in=3.0, price_out=6.0, context_window=8000)])


def _router(cls=Router):
    stats = Stats()
    stats.add("judge", "fiction/cheap", 90, 100)
    stats.add("judge", "fiction/mid", 95, 100)
    task = Task(name="judge", bar=0.7, min_samples=10, expected_input_tokens=1000, expected_output_tokens=200)
    return cls(_registry(), {"judge": task}, stats)


PAID = []


def _answer(received):
    PAID.append(received)
    return Completion("accepted", 31, 7)


def _provider():
    return FakeProvider({"fiction/cheap": _answer, "fiction/mid": _answer})


class _ProviderDouble:
    """A provider of the caller's own: no `Provider` subclass, one `complete`."""

    def __init__(self):
        self.calls = []

    def complete(self, model_id, messages, timeout_s, **kwargs):
        self.calls.append(model_id)
        return Completion("accepted", 31, 7)


class _MonitorDouble:
    """A monitor that is no `Monitor` (DESIGN 7 v1.616): one `record`."""

    def __init__(self):
        self.records = []

    def record(self, rec):
        self.records.append(rec)


class _CompleteIsNoCallable:
    complete = "a str, not a method"


class _RecordIsNoCallable:
    record = 5


R = "router must be a Router, got "
P = "provider must be None or an object with a callable complete, got "
M = "monitor must be None or an object with a callable record, got "
C = "clock must be a callable, got "
N = "now must be None or a callable, got "
I = "id_factory must be None or a callable, got "
REFUSED = [
    ("router 5", lambda: ((5, _provider()), {}), R + "int"),
    ("router None", lambda: ((None, _provider()), {}), R + "NoneType"),
    ("router the Router class", lambda: ((Router, _provider()), {}), R + "type"),
    ("router a tasks dict", lambda: (({"judge": 1}, _provider()), {}), R + "dict"),
    ("provider 5", lambda: ((_router(), 5), {}), P + "int"),
    ("provider object()", lambda: ((_router(), object()), {}), P + "object"),
    ("provider the FakeProvider class", lambda: ((_router(), FakeProvider), {}), P + "type"),
    ("provider whose complete is no callable", lambda: ((_router(), _CompleteIsNoCallable()), {}),
     P + "_CompleteIsNoCallable"),
    ("monitor the path README's Monitor takes", lambda: ((_router(), _provider()), {"monitor": "calls.jsonl"}),
     M + "str"),
    ("monitor 5", lambda: ((_router(), _provider()), {"monitor": 5}), M + "int"),
    ("monitor object()", lambda: ((_router(), _provider()), {"monitor": object()}), M + "object"),
    ("monitor the Monitor class", lambda: ((_router(), _provider()), {"monitor": Monitor}), M + "type"),
    ("monitor whose record is no callable", lambda: ((_router(), _provider()), {"monitor": _RecordIsNoCallable()}),
     M + "_RecordIsNoCallable"),
    ("clock 5", lambda: ((_router(), _provider()), {"clock": 5}), C + "int"),
    ("clock None", lambda: ((_router(), _provider()), {"clock": None}), C + "NoneType"),
    ("now 5", lambda: ((_router(), _provider()), {"now": 5, "monitor": Monitor()}), N + "int"),
    ("now a timestamp str", lambda: ((_router(), _provider()), {"now": "2026-12-22T00:00:00Z"}), N + "str"),
    ("id_factory 5", lambda: ((_router(), _provider()), {"id_factory": 5}), I + "int"),
    ("id_factory a str", lambda: ((_router(), _provider()), {"id_factory": "abc"}), I + "str"),
]


@pytest.mark.parametrize("label, given, words", REFUSED, ids=[x[0] for x in REFUSED])
def test_each_probe_value_is_refused_when_the_executor_is_built_with_its_words(label, given, words):
    args, kwargs = given()
    PAID.clear()
    with pytest.raises(ValueError, match="^" + re.escape(words) + "$"):
        Executor(*args, **kwargs)
    assert PAID == []


@pytest.mark.parametrize("label, given, words", REFUSED, ids=[x[0] for x in REFUSED])
def test_a_refused_executor_sets_no_attribute(label, given, words):
    args, kwargs = given()
    executor = Executor.__new__(Executor)
    with pytest.raises(ValueError, match="^" + re.escape(words) + "$"):
        executor.__init__(*args, **kwargs)
    assert vars(executor) == {}


def test_the_readme_path_as_monitor_is_refused_with_no_provider_call_and_no_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    provider = _ProviderDouble()
    with pytest.raises(ValueError, match="^" + re.escape(M + "str") + "$"):
        Executor(_router(), provider, monitor="calls.jsonl")
    assert provider.calls == [] and list(tmp_path.iterdir()) == []


def test_a_bad_now_is_refused_before_any_record():
    monitor = _MonitorDouble()
    with pytest.raises(ValueError, match="^" + re.escape(N + "int") + "$"):
        Executor(_router(), _ProviderDouble(), monitor=monitor, now=5)
    assert monitor.records == []


def test_the_checks_come_in_argument_order_and_before_the_ledger_check():
    bad = {"monitor": 5, "clock": 5, "now": 5, "id_factory": 5}
    with pytest.raises(ValueError, match="^" + re.escape(R + "int") + "$"):
        Executor(5, 5, **bad)
    with pytest.raises(ValueError, match="^" + re.escape(P + "int") + "$"):
        Executor(_router(), 5, **bad)
    order = [("monitor", M), ("clock", C), ("now", N), ("id_factory", I)]
    for k, (name, words) in enumerate(order):
        kwargs = dict(bad)
        for done, _ in order[:k]:
            kwargs.pop(done)
        with pytest.raises(ValueError, match="^" + re.escape(words + "int") + "$"):
            Executor(_router(), _provider(), **kwargs)
    with pytest.raises(ValueError, match="^" + re.escape(M + "int") + "$"):
        Executor(_router(), _provider(), monitor=5, ledger=5)
    with pytest.raises(ValueError, match="^" + re.escape(I + "int") + "$"):
        Executor(_router(), _provider(), id_factory=5, ledger=5)
    with pytest.raises(ValueError, match="^ledger must be None or a BudgetLedger, got int$"):
        Executor(_router(), _provider(), ledger=5)


def test_a_subclass_a_provider_double_a_monitor_double_and_callables_are_taken_and_answer():
    class SubRouter(Router):
        pass

    provider, monitor = _ProviderDouble(), _MonitorDouble()
    executor = Executor(_router(SubRouter), provider, monitor=monitor, clock=functools.partial(float, 0),
                        now=lambda: "2026-12-22T00:00:00Z", id_factory=lambda: "c1")
    result = executor.call("judge", MESSAGES)
    assert (result.model, result.call_id, provider.calls) == ("fiction/cheap", "c1", ["fiction/cheap"])
    assert [(r["call_id"], r["ts"]) for r in monitor.records] == [("c1", "2026-12-22T00:00:00Z")]
    PAID.clear()
    real = Monitor()
    result = Executor(_router(), _provider(), monitor=real, clock=lambda: 0.0).call("judge", MESSAGES)
    assert result.model == "fiction/cheap" and len(PAID) == 1 and len(real.records) == 1


def test_a_provider_of_none_is_taken_for_record_mode_and_its_call_is_refused_with_no_record():
    # named test_a_provider_of_none_is_taken_for_record_mode_and_its_call_raises_with_no_record until v1.1086 (row
    # EXEC1a), whose check refuses the call first with a ValueError where v1.1085 raised an AttributeError
    monitor = _MonitorDouble()
    executor = Executor(_router(), None, monitor=monitor)
    assert executor.provider is None
    with pytest.raises(ValueError, match="^call needs a provider: this executor has provider None, "):
        executor.call("judge", MESSAGES)
    assert monitor.records == []


def test_now_and_id_factory_none_take_their_defaults():
    executor = Executor(_router(), _provider(), now=None, id_factory=None)
    assert executor.now is executor_module._utc_now and executor.id_factory is executor_module._new_id
    assert Executor(_router(), _provider()).clock is executor_module.time.monotonic


def test_a_ledger_and_the_delegation_sub_routers_still_pass():
    ledger = BudgetLedger([Budget("all", 10.0, "refuse")])
    assert Executor(_router(), _provider(), ledger=ledger).ledger is ledger
    assert issubclass(_PerCallRouter, Router) and issubclass(_WorkCallsRouter, Router)


def test_the_class_docstring_names_the_checks():
    doc = " ".join(Executor.__doc__.split())
    assert ("From v1.1085 the constructor refuses, with a ``ValueError`` naming the argument and its type, a "
            "``router`` that is no :class:`Router`, a ``provider`` or ``monitor`` that is neither None nor an object, "
            "not a class, with a callable ``complete`` or ``record``, a ``clock`` that is not callable and a ``now`` "
            "or ``id_factory`` that is neither None nor callable, before any attribute is set (DESIGN 7 v1.1085).") in doc


V1_691 = "- v1.691 the depth in a hand-off's tags (row DEL3, 13.1 and 13.6 v1.691): "
V1_1086 = "- v1.1086 an executor with no provider refuses the calls that need one (row EXEC1a, "  # from v1.1086


def _block():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [k for k, x in enumerate(lines) if x.startswith("- v1.1085 ")]
    [end] = [k for k, x in enumerate(lines) if x.startswith(V1_1086)]  # from v1.1086 (row EXEC1a), V1_691 before
    return lines[start:end], lines[start - 1]


def test_design_7_states_v1_1085_after_v1_1109s_block_and_before_v1_1086s_bullet():
    # named test_design_7_states_v1_1085_after_v1_1077s_block_and_before_v1_691s_bullet until v1.1086 (row EXEC1a),
    # whose bullet follows v1.1085's block, v1.691's next after it, and
    # test_design_7_states_v1_1085_after_v1_1077s_block_and_before_v1_1086s_bullet until v1.1109 (row BUD2),
    # whose block comes between v1.1077's and v1.1085's
    block, before = _block()
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [k for k, x in enumerate(lines) if x.startswith(V1_1086)]
    assert lines[at + 5].startswith("- v1.1088 ")  # from v1.1088 (row EXEC2), whose block follows v1.1086's
    assert lines[at + 10].startswith("- v1.1089 ")  # from v1.1089 (row EXEC3), whose block follows v1.1088's
    assert lines[at + 55].startswith(V1_691)  # from v1.1191 (row IDX2), whose five lines follow v1.1190's five, which follow v1.1186's six, v1.1185's six, v1.1120's eight, v1.1113's four and v1.1103's five
    assert before.startswith("  - Tests: tests/test_call_tags_form_v1_1109.py, ")  # from v1.1109 (row BUD2)
    assert len(block) == 6 and all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in block)
    assert block[0].startswith("- v1.1085 an executor's first six arguments checked when it is built (row EXEC1, "
                               "SCOUT iter 1060 probe; ")
    heads = ["  - Checks, ", "  - The rule: ", "  - Not in this version: ", "  - Changed: ",
             "  - Tests (tests/test_executor_args_v1_1085.py): "]
    assert all(x.startswith(head) for x, head in zip(block[1:], heads))
    text = DESIGN.read_text(encoding="utf-8")
    seven = text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring and cost attribution")]
    assert seven.count("- v1.1085 ") == 1


def test_the_checks_item_names_every_refusal_in_the_codes_words():
    checks = _block()[0][1]
    for words in (R, P, M, C, N, I):
        assert "`" + words + "<type>`" in checks
    assert "before any attribute is set and before v1.595's `ledger` check, in argument order" in checks
    assert "a bad `monitor` and a bad `ledger` names the `monitor`, where to v1.1084 it named the `ledger`" in checks


def test_the_lead_names_each_probe_case_and_not_in_this_version_names_rows_exec2_and_exec3():
    block = _block()[0]
    for said in ("`Executor(router, provider, monitor=\"calls.jsonl\")`", "`AttributeError: 'str' object has no "
                 "attribute 'record'`", "`now=5` paid the provider call", "`clock=5`, `clock=None` and "
                 "`id_factory=5` raised a `TypeError` before any provider call",
                 "`Executor(5, provider)` and `Executor(router, 5)` built"):
        assert said in block[0], said
    assert "(row EXEC3)" in block[3] and "(row EXEC2)" in block[3]
    # review iter-1064 should-fix 1, 3 and 4 and nits 1 and 3
    assert "a strict budget's refusal and its record among them (row EXEC1a)" in block[2]
    assert "calls it only in `.record_mode`, which builds the record it returns from it" in block[2]
    assert "unless the class makes it a static or class method" in block[2]
    assert "which a file-backed `Monitor` writes when JSON can encode it (row EXEC2)" in block[3]
    assert "a `record` after the provider call it logs is paid" in block[3]


def test_the_changelog_holds_v1_1085_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1085_and_the_status_line_leads_with_it until v1.1086 (row EXEC1a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1085_and_its_clause_comes_second_in_the_status_line until v1.1089 (row EXEC3),
    # whose clause made v1.1085's the line's last, and
    # test_the_changelog_holds_v1_1085_and_its_clause_ends_the_status_line until v1.1090 (row EXEC3a),
    # whose clause pushed v1.1085's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-120].startswith("- v1.1085 (2026-12-22): spec, code and tests (7, row EXEC1, SCOUT iter 1060 probe). ")
    assert line[-120].endswith(" A subclass and a test double still pass.")
    assert line[-121].startswith("- v1.1084 (2026-12-22): ")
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
    assert sum(x.startswith("- v1.1085 ") for x in line) == 1
    assert _no_dash(line[-120]) and len(line[-120].encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    clause = ("v1.1085, spec, code and tests: `Executor` refuses, when it is built, a `router` that is no `Router`, a "
              "`provider` or `monitor` that is not None and has no callable `complete` or `record`, a `clock` that is "
              "not callable and a `now` or `id_factory` that is neither None nor callable, each with a `ValueError`, "
              "so an executor given one of these fails before its first provider call (row EXEC1)")
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert clause not in status and "; v1.1085, " not in status and "(row EXEC1)" not in status  # from v1.1090 (row EXEC3a)
    assert status.endswith(" (row STATSKEY1)" + END)  # from v1.1204 (row CL1)
    assert "; v1.1080, " not in status and "(row MSG1b)" not in status  # v1.1085's clause pushed v1.1080's off
    assert "; v1.1081, " not in status and "(row MSG1c)" not in status  # from v1.1086 (row EXEC1a)
    assert "; v1.1084, " not in status and "(row ROUTER1b)" not in status  # from v1.1089 (row EXEC3)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
