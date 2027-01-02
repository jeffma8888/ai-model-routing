"""DESIGN 5.2 v1.1091 (row EXCL1, SCOUT iter 1070 probe): ``exclude_models`` must be an iterable of non-empty strings
that is not a ``str`` or ``bytes``, else a ``ValueError`` naming the value, in ``select``, ``select_pair``,
``select_workflow`` and ``decide_delegation``, and with them ``Executor.call``, ``.call_pair`` and ``.call_workflow``,
so ``exclude_models="vendor/model"`` fails before any provider call, where it was read letter by letter and the call
was paid and recorded on the model it names."""
import re
from pathlib import Path

import pytest

from model_routing import (Completion, Executor, FakeProvider, Model, Monitor, Registry, Router, Stats, Task,
                           Workflow)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
WORDS = "exclude_models must be an iterable of non-empty strings, not a str or bytes, got "
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
MESSAGES = [{"role": "user", "content": "hi"}]
# value, the end of the message after WORDS
BAD = [
    ("fiction/cheap", "'fiction/cheap'"),
    ("", "''"),
    (b"fiction/cheap", "b'fiction/cheap'"),
    (5, "5"),
    (None, "None"),
    ([5], "[5], which holds 5"),
    ([""], "[''], which holds ''"),
    ([CHEAP, None], "['fiction/cheap', None], which holds None"),
    ((CHEAP, b"x"), "('fiction/cheap', b'x'), which holds b'x'"),
]
IDS = ["str", "empty-str", "bytes", "int", "None", "int-item", "empty-item", "None-item", "bytes-item"]


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _router(cls=Router):
    registry = Registry([Model(id=CHEAP, family="small", price_in=1.0, price_out=2.0, context_window=8000),
                         Model(id=STRONG, family="big", price_in=5.0, price_out=10.0, context_window=8000)])
    tasks = {name: Task(name=name, bar=0.7, min_samples=10, expected_input_tokens=1000, expected_output_tokens=200)
             for name in ("judge", "draft")}
    stats = Stats()
    for name in tasks:
        stats.add(name, CHEAP, 90, 100)
        stats.add(name, STRONG, 95, 100)
    stats.add("judge", f"{CHEAP}+{STRONG}", 95, 100)
    stats.add("judge", f"{STRONG}+{STRONG}", 95, 100)
    stats.add_workflow_runs("w", (("judge", CHEAP), ("draft", CHEAP)), 40, 40, 0.01 * 40)
    stats.add_workflow_runs("w", (("judge", STRONG), ("draft", STRONG)), 40, 40, 0.05 * 40)
    return cls(registry, tasks, stats)


WORKFLOW = Workflow("w", ["judge", "draft"], 0.5)


def _executor(router=None):
    calls, ids = [], []
    provider = FakeProvider({m: (lambda m: lambda _: calls.append(m) or Completion("ok", 1, 1))(m)
                             for m in (CHEAP, STRONG)})
    monitor = Monitor()
    ex = Executor(router or _router(), provider, monitor=monitor,
                  id_factory=lambda: ids.append(1) or f"id-{len(ids)}")
    return ex, calls, monitor, ids


def _harness(runs):
    def harness(root, leaf, messages):
        runs.append((root, leaf))
        return {"text": "ok", "root_input_tokens": 1, "root_output_tokens": 1, "leaf_input_tokens": 1,
                "leaf_output_tokens": 1}
    return harness


def _refused(excinfo, tail):
    assert str(excinfo.value) == WORDS + tail


# --- each probe case refused, at every entry point -------------------------------------------------------------

@pytest.mark.parametrize("value,tail", BAD, ids=IDS)
def test_select_refuses_each_bad_value(value, tail):
    with pytest.raises(ValueError) as excinfo:
        _router().select("judge", exclude_models=value)
    _refused(excinfo, tail)


@pytest.mark.parametrize("value,tail", BAD, ids=IDS)
def test_select_pair_refuses_each_bad_value(value, tail):
    with pytest.raises(ValueError) as excinfo:
        _router().select_pair("judge", [CHEAP], [STRONG], exclude_models=value)
    _refused(excinfo, tail)


@pytest.mark.parametrize("value,tail", BAD, ids=IDS)
def test_select_workflow_refuses_each_bad_value(value, tail):
    with pytest.raises(ValueError) as excinfo:
        _router().select_workflow(WORKFLOW, exclude_models=value)
    _refused(excinfo, tail)


@pytest.mark.parametrize("value,tail", BAD, ids=IDS)
def test_decide_delegation_refuses_each_bad_value(value, tail):
    with pytest.raises(ValueError) as excinfo:
        _router().decide_delegation("judge", STRONG, exclude_models=value, context_tokens=100, brief_tokens=10,
                                    result_tokens=10)
    _refused(excinfo, tail)


@pytest.mark.parametrize("value,tail", BAD, ids=IDS)
def test_call_refuses_each_bad_value_with_no_provider_call_id_or_record(value, tail):
    ex, calls, monitor, ids = _executor()
    with pytest.raises(ValueError) as excinfo:
        ex.call("judge", MESSAGES, exclude_models=value)
    _refused(excinfo, tail)
    assert calls == [] and monitor.records == [] and ids == []


@pytest.mark.parametrize("value,tail", BAD, ids=IDS)
def test_call_pair_refuses_each_bad_value_with_no_harness_call_id_or_record(value, tail):
    ex, calls, monitor, ids = _executor()
    runs = []
    with pytest.raises(ValueError) as excinfo:
        ex.call_pair("judge", [CHEAP], [STRONG], MESSAGES, _harness(runs), exclude_models=value)
    _refused(excinfo, tail)
    assert runs == [] and calls == [] and monitor.records == [] and ids == []


@pytest.mark.parametrize("value,tail", BAD, ids=IDS)
def test_call_workflow_refuses_each_bad_value_with_no_provider_call_id_or_record(value, tail):
    router = _router()
    decision = router.select_workflow(WORKFLOW)
    assert decision.chosen.routes == (("judge", CHEAP), ("draft", CHEAP))
    ex, calls, monitor, ids = _executor(router)
    with pytest.raises(ValueError) as excinfo:
        ex.call_workflow(decision, {"judge": MESSAGES, "draft": MESSAGES}, exclude_models=value)
    _refused(excinfo, tail)
    assert calls == [] and monitor.records == [] and ids == []


def test_the_probe_str_no_longer_routes_pays_or_records_the_model_it_names():
    ex, calls, monitor, _ = _executor()
    with pytest.raises(ValueError):
        ex.call("judge", MESSAGES, exclude_models=CHEAP)
    assert calls == [] and monitor.records == []
    result = ex.call("judge", MESSAGES, exclude_models=[CHEAP])  # the list form excludes it, as to v1.1090
    assert result.model == STRONG and calls == [STRONG] and [r["model"] for r in monitor.records] == [STRONG]


def test_a_generator_with_a_bad_item_is_named_by_the_item():
    with pytest.raises(ValueError) as excinfo:
        _router().select("judge", exclude_models=(x for x in [CHEAP, 5]))
    message = str(excinfo.value)
    assert message.startswith(WORDS + "<generator object ") and message.endswith(", which holds 5")


def test_an_object_iter_refuses_is_refused():
    class Opaque:
        pass
    value = Opaque()
    with pytest.raises(ValueError) as excinfo:
        _router().select("judge", exclude_models=value)
    _refused(excinfo, repr(value))


# --- what is taken -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("make", [lambda: [CHEAP], lambda: (CHEAP,), lambda: {CHEAP}, lambda: frozenset([CHEAP]),
                                  lambda: {CHEAP: "why"}, lambda: (x for x in [CHEAP]), lambda: iter([CHEAP])],
                         ids=["list", "tuple", "set", "frozenset", "mapping", "generator", "iterator"])
def test_each_iterable_of_ids_is_taken(make):
    router = _router()
    assert router.select("judge", exclude_models=make()).primary == STRONG
    assert router.select_pair("judge", [CHEAP, STRONG], [STRONG], exclude_models=make()).primary == f"{STRONG}+{STRONG}"
    assert router.select_workflow(WORKFLOW, exclude_models=make()).chosen.routes == (("judge", STRONG), ("draft", STRONG))
    delegated = router.decide_delegation("judge", STRONG, exclude_models=make(), context_tokens=100, brief_tokens=10,
                                         result_tokens=10)
    assert delegated.route is not None and delegated.route.primary == STRONG
    assert router.select("judge", exclude_models=()).primary == CHEAP


def test_a_generator_is_read_once_and_excludes_at_every_workflow_step():
    seen = []

    class Spy(Router):
        def select(self, *args, **kwargs):
            seen.append(kwargs.get("exclude_models"))
            return super().select(*args, **kwargs)

    router = _router(Spy)
    decision = router.select_workflow(WORKFLOW, exclude_models=[CHEAP])
    ex, calls, monitor, _ = _executor(router)
    run = ex.call_workflow(decision, {"judge": MESSAGES, "draft": MESSAGES}, exclude_models=(x for x in [CHEAP]))
    assert run.routes == (("judge", STRONG), ("draft", STRONG)) and calls == [STRONG, STRONG]
    assert len(seen) >= 2 and all(x == (CHEAP,) for x in seen)  # each step's selects get the one tuple read


def test_a_generator_exclusion_still_screens_the_chosen_routes():
    router = _router()
    decision = router.select_workflow(WORKFLOW)
    ex, calls, monitor, ids = _executor(router)
    with pytest.raises(ValueError, match=re.escape("step 'judge' route 'fiction/cheap' is excluded_model")):
        ex.call_workflow(decision, {"judge": MESSAGES, "draft": MESSAGES}, exclude_models=(x for x in [CHEAP]))
    assert calls == [] and monitor.records == [] and ids == []


def test_an_id_no_registry_model_holds_is_taken():
    router = _router()
    assert router.select("judge", exclude_models=["nope/x"]).primary == CHEAP
    with pytest.raises(ValueError, match="with white space at either end"):  # from v1.1194 (row EXCL2): refused
        router.select("judge", exclude_models=[" fiction/cheap"])
    ex, calls, monitor, _ = _executor(router)
    assert ex.call("judge", MESSAGES, exclude_models=["nope/x"]).model == CHEAP and calls == [CHEAP]


# --- where the check runs ------------------------------------------------------------------------------------------

def test_the_checks_before_the_read_keep_their_order():
    router = _router()
    with pytest.raises(ValueError, match="unknown flavor"):
        router.select("judge", flavor="nope", exclude_models=CHEAP)
    with pytest.raises(KeyError, match="unknown task"):
        router.select("nope", exclude_models=CHEAP)
    with pytest.raises(ValueError, match="roots must be"):
        router.select_pair("judge", CHEAP, [STRONG], exclude_models=CHEAP)
    with pytest.raises(KeyError):
        router.decide_delegation("judge", "nope/parent", exclude_models=CHEAP, context_tokens=1, brief_tokens=1,
                                 result_tokens=1)
    ex, calls, monitor, ids = _executor(router)
    with pytest.raises(ValueError, match="policy must be None or a Policy"):
        ex.call_workflow(router.select_workflow(WORKFLOW), {"judge": MESSAGES, "draft": MESSAGES}, policy="p",
                         exclude_models=CHEAP)
    with pytest.raises(ValueError, match="messages must be"):
        ex.call("judge", "hi", exclude_models=CHEAP)


def test_the_read_comes_before_the_generator_lookup_in_select():
    with pytest.raises(ValueError) as excinfo:
        _router().select("judge", generator_model="nope/gen", exclude_models=CHEAP)
    _refused(excinfo, "'fiction/cheap'")


# --- the words ---------------------------------------------------------------------------------------------------

def _design():
    return DESIGN.read_text(encoding="utf-8")


def _block():
    lines = _design().split("\n")
    start = next(i for i, x in enumerate(lines) if x.startswith("- v1.1091 `exclude_models` checked where it is read "))
    end = lines.index("### 5.3 Choosing")
    return lines[start - 1], lines[start:end]


def test_the_block_sits_after_v1_1082s_and_v1_1194s_follows_it():
    # named test_the_block_sits_after_v1_1082s_and_ends_5_2 until v1.1194 (row EXCL2), whose block follows it
    before, block = _block()
    assert before.startswith("  - Tests (tests/test_router_tasks_v1_1082.py): ")
    assert block[6].startswith("- v1.1194 an `exclude_models` item with no white space at either end ")
    assert [x.split(":")[0] for x in block[1:6]] == ["  - Checks", "  - The rule", "  - Not in this version",
                                                     "  - Changed", "  - Tests (tests/test_router_exclude_v1_1091.py)"]
    assert all(_no_dash(x) for x in block[:6])


def test_the_block_states_the_words_the_code_gives():
    _, block = _block()
    assert "`exclude_models must be an iterable of non-empty strings, not a str or bytes, got <value repr>`" in block[1]
    assert "`, which holds <item repr>`" in block[1]
    assert WORDS.startswith("exclude_models must be an iterable of non-empty strings, not a str or bytes, got ")
    assert "None is refused, as `select` refuses a `procedures` of None (v1.577)" in block[2]
    assert "An ID that no registry model holds is taken, as to v1.1090" in block[2]
    assert "`model-routing select --exclude` (10) still ends on an unknown ID" in block[2]


def test_rule_1_points_to_the_block():
    # from v1.1194 (row EXCL2), whose clause it adds
    assert ("\n1. ID in `exclude_models`: `excluded_model` (from v1.1091 an iterable of non-empty strings that is not "
            "a `str` or `bytes`, checked where it is read, v1.1091 below; from v1.1194 each item with no white space "
            "at either end, v1.1194 below; restated at v1.1194, row EXCL2)\n") in _design()


def test_selects_docstring_names_the_refusal():
    doc = " ".join(Router.select.__doc__.split())
    assert ("an ``exclude_models`` that is a ``str`` or ``bytes``, is no iterable or holds an item that is no "
            "non-empty ``str`` (5.2 v1.1091)") in doc


def test_the_changelog_holds_v1_1091_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1091_and_the_status_line_leads_with_it until v1.1092 (row JSONV1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1091_and_its_clause_comes_second_in_the_status_line until v1.1095 (row STKEY1),
    # whose clause made v1.1091's the line's last, and
    # test_the_changelog_holds_v1_1091_and_its_clause_ends_the_status_line until v1.1096 (row EXEC3b),
    # whose clause pushed v1.1091's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-114].startswith("- v1.1091 (2026-12-23): spec, code and tests (5.2, row EXCL1, SCOUT iter 1070 "
                               "probe). ")
    assert line[-114].endswith(" None is refused; an ID no registry model holds is taken.")
    assert line[-115].startswith("- v1.1090 (2026-12-23): ")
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
    assert _no_dash(line[-114]) and len(line[-114].encode("utf-8")) <= 600
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row JSONV1); v1.1091, " not in status  # from v1.1096 (row EXEC3b), whose clause pushed v1.1091's off
    assert "the model it names (row EXCL1)" not in status  # from v1.1096 (row EXEC3b)
    assert status.endswith("(row STATSKEY1)" + END) and "(row EXEC1a)" not in status  # from v1.1204 (row CL1)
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
