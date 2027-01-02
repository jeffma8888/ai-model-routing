"""DESIGN 7 v1.1092 (row JSONV1, SCOUT iter 1070 probe): `json_validator(*required_keys)` refuses a key that is no
`str` when it is called, with a `ValueError` naming the key and its type, so a list of keys passed where the keys go
fails before any provider call, where to v1.1091 it paid one and then raised a bare `TypeError` with no record, and a
key of `5` or None failed every route's paid answer. An empty key and no key at all are taken. Committed ahead of the
code (v1.1092 red commit).
"""

import ast
from pathlib import Path

import pytest

import model_routing
from model_routing import (Completion, Executor, FakeProvider, Model, Monitor, Registry, Router, Stats, Task,
                           json_validator)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
EXECUTOR = ROOT / "model_routing" / "executor.py"
END = "; earlier versions are in CHANGELOG.md)"
WORDS = 'json_validator keys must each be a str, passed one by one as json_validator("a", "b"), got '
DOC = ("Each key must be a str, passed one by one, else a ValueError naming the key and its type is raised when "
       "this is called, before the validator reaches any call (DESIGN 7 v1.1092).")
MESSAGES = [{"role": "user", "content": "hi"}]
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
BAD = [(["a"], "['a'] (list)"), (("a",), "('a',) (tuple)"), ({"a"}, "{'a'} (set)"), (5, "5 (int)"),
       (None, "None (NoneType)"), (b"a", "b'a' (bytes)"), (True, "True (bool)")]
IDS = ["list", "tuple", "set", "int", "None", "bytes", "bool"]
NO_DASH = ("\u2013", "\u2014")


VAST = 10 ** 5000   # past the digit limit of int repr on every Python the CI runs


class Key(str):
    """A `str` subclass: taken, as any `str` is."""


class BadHash(str):
    """A `str` subclass whose `__hash__` raises: taken, and its `__hash__` raises from the validator."""

    def __hash__(self):
        raise RuntimeError("no hash")


class Unshowable:
    """A key whose `__repr__` raises."""

    def __repr__(self):
        raise RuntimeError("no repr")


class LikeA:
    """No `str`, but equal to the key `"a"` and hashed as it is, so a `dict` holding `"a"` would find it."""

    def __eq__(self, other):
        return other == "a"

    def __hash__(self):
        return hash("a")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _executor():
    registry = Registry([Model(id=CHEAP, family="small", price_in=1.0, price_out=2.0, context_window=8000),
                         Model(id=STRONG, family="big", price_in=5.0, price_out=10.0, context_window=8000)])
    tasks = {"judge": Task(name="judge", bar=0.7, min_samples=10, expected_input_tokens=1000,
                           expected_output_tokens=200)}
    stats = Stats()
    stats.add("judge", CHEAP, 90, 100)
    stats.add("judge", STRONG, 95, 100)
    calls, monitor = [], Monitor()
    provider = FakeProvider({m: (lambda m: lambda _: calls.append(m) or Completion('{"a": 1}', 1, 1))(m)
                             for m in (CHEAP, STRONG)})
    return Executor(Router(registry, tasks, stats), provider, monitor=monitor), calls, monitor


# --- the refusal ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("key,shown", BAD, ids=IDS)
def test_each_bad_key_is_refused_when_the_helper_is_called(key, shown):
    with pytest.raises(ValueError) as excinfo:
        json_validator(key)
    assert str(excinfo.value) == WORDS + shown


@pytest.mark.parametrize("key,shown", BAD, ids=IDS)
def test_a_bad_key_after_a_str_key_is_refused_too(key, shown):
    with pytest.raises(ValueError) as excinfo:
        json_validator("a", key)
    assert str(excinfo.value) == WORDS + shown


@pytest.mark.parametrize("key,shown", [(VAST, "a value of type int whose repr raised (int)"),
                                       (Unshowable(), "a value of type Unshowable whose repr raised (Unshowable)")],
                         ids=["vast-int", "unshowable"])
def test_a_key_whose_repr_raises_is_refused_and_shown_by_its_type(key, shown):
    # review iter-1072 must-fix 1: `key!r` raised before the ValueError was built
    with pytest.raises(ValueError) as excinfo:
        json_validator("a", key)
    assert str(excinfo.value) == WORDS + shown


def test_an_object_that_equals_a_str_key_is_refused():
    # review iter-1072 should-fix 2: such a key would find "a" in a dict, and is refused as no str
    assert LikeA() in {"a": 1}
    with pytest.raises(ValueError) as excinfo:
        json_validator(LikeA())
    assert str(excinfo.value).startswith(WORDS) and str(excinfo.value).endswith(" (LikeA)")


def test_a_str_subclass_whose_hash_raises_is_taken_and_raises_from_the_validator():
    # review iter-1072 should-fix 1: a str subclass keeps its own __hash__, as at v1.1091 (Not in this version)
    validate = json_validator(BadHash("a"))
    assert validate("[1]") is False and validate("x") is False
    with pytest.raises(RuntimeError, match="no hash"):
        validate('{"a": 1}')


def test_the_first_bad_key_in_order_is_named():
    with pytest.raises(ValueError) as excinfo:
        json_validator("a", 5, None, ["b"])
    assert str(excinfo.value) == WORDS + "5 (int)"


@pytest.mark.parametrize("key,shown", BAD, ids=IDS)
def test_a_call_given_a_bad_key_makes_no_provider_call_and_writes_no_record(key, shown):
    executor, calls, monitor = _executor()
    with pytest.raises(ValueError) as excinfo:
        executor.call("judge", MESSAGES, validate=json_validator(key))
    assert str(excinfo.value) == WORDS + shown
    assert calls == [] and monitor.records == []


def test_the_probe_list_of_keys_no_longer_pays_a_call_and_then_raises_a_type_error():
    executor, calls, monitor = _executor()
    with pytest.raises(Exception) as excinfo:
        executor.call("judge", MESSAGES, validate=json_validator(["a"]))
    assert type(excinfo.value) is ValueError and not isinstance(excinfo.value, TypeError)
    assert calls == [] and monitor.records == []


# --- the keys taken, as at v1.1091 ------------------------------------------------------------------------------------

TEXTS = ['{"a": 1}', '{"": 1}', '{"b": 1}', '{"a": 1, "b": 2}', "[1]", "x", "", "null"]
TAKEN = {  # by hand: True only on a JSON object holding every key
    "a": (("a",), [True, False, False, True, False, False, False, False]),
    "empty": (("",), [False, True, False, False, False, False, False, False]),
    "none": ((), [True, True, True, True, False, False, False, False]),
    "subclass": ((Key("a"),), [True, False, False, True, False, False, False, False]),
    "a-b": (("a", "b"), [False, False, False, True, False, False, False, False]),
}


@pytest.mark.parametrize("name", sorted(TAKEN))
def test_each_str_key_is_taken_with_its_v1_1091_results(name):
    keys, expected = TAKEN[name]
    validate = json_validator(*keys)
    assert [validate(text) for text in TEXTS] == expected


@pytest.mark.parametrize("keys", [("a",), (), (Key("a"),)], ids=["a", "none", "subclass"])
def test_a_call_with_str_keys_answers_on_the_first_route_model(keys):
    executor, calls, monitor = _executor()
    result = executor.call("judge", MESSAGES, validate=json_validator(*keys))
    assert (result.model, result.text) == (CHEAP, '{"a": 1}')
    assert calls == [CHEAP] and [(r["model"], r["outcome"]) for r in monitor.records] == [(CHEAP, "ok")]


def test_a_callers_own_validate_that_raises_still_propagates_with_no_record():
    executor, calls, monitor = _executor()

    def validate(text):
        raise ZeroDivisionError("the caller's bug")

    with pytest.raises(ZeroDivisionError):
        executor.call("judge", MESSAGES, validate=validate)
    assert calls == [CHEAP] and monitor.records == []


# --- the code ---------------------------------------------------------------------------------------------------------

def _factory():
    tree = ast.parse(EXECUTOR.read_text(encoding="utf-8"))
    [factory] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "json_validator"]
    return [n for n in factory.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]


def test_the_factory_checks_each_key_before_it_defines_the_validator():
    body = _factory()
    assert [type(n).__name__ for n in body] == ["For", "FunctionDef", "Return"]
    check = body[0]
    assert ast.unparse(check.target) == "key" and ast.unparse(check.iter) == "required_keys"
    [test] = check.body
    assert isinstance(test, ast.If) and ast.unparse(test.test) == "not isinstance(key, str)" and test.orelse == []
    [raise_] = test.body
    assert isinstance(raise_, ast.Raise) and ast.unparse(raise_.exc.func) == "ValueError"
    assert body[1].name == "validate" and ast.unparse(body[2]) == "return validate"


def test_the_docstring_names_the_check():
    assert " ".join(json_validator.__doc__.split()).count(DOC) == 1
    assert _no_dash(DOC)


def test_the_package_keeps_its_names():
    assert "json_validator" in model_routing.__all__ and len(model_routing.__all__) == 93


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------------

def _design():
    return DESIGN.read_text(encoding="utf-8")


def _section7():
    design = _design()
    a = design.index("\n## 7. Execution with fallback")
    return design[a:design.index("\n## 8. Monitoring", a)].split("\n")


def _block():
    lines = _section7()
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1092 ")]
    return lines, at


def test_the_block_sits_under_the_helper_after_v1_1058s_and_before_v1_11s_bullet():
    lines, at = _block()
    assert lines[at - 1].startswith("    - Tests (tests/test_json_validator_nested_v1_1058.py): ")
    assert [x.split(":")[0] for x in lines[at + 1:at + 7]] == [
        "    - Checks", "    - The rule", "    - Not in this version", "    - Changed", "    - Code",
        "    - Tests (tests/test_json_validator_keys_v1_1092.py)"]
    assert lines[at + 7].startswith("- v1.11: `.call_delegated(decision, messages, tags=None, validate=None) ")
    helper = [i for i, x in enumerate(lines) if x.startswith("- Helper `json_validator(*required_keys) ")]
    assert helper == [max(i for i in range(at) if lines[i].startswith("- "))]  # the helper line is its parent
    for x in lines[at:at + 7]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    assert lines[at].startswith("  - v1.1092 each key checked when the helper is called (row JSONV1, SCOUT iter 1070 "
                                "probe; step 2, v1.595 and v1.1058): `json_validator(*required_keys)` refuses a key "
                                "that is no `str`, with a `ValueError` naming the key and its type, when it is called")
    assert lines[at + 1].startswith("    - Checks: `" + WORDS + "<key repr> (<type name>)` for the first key in order "
                                    "that is no `str`, a `str` subclass taken. ")
    rule = lines[at + 2]
    assert "An empty key is taken: " in rule and "No key at all is taken: " in rule
    # restated at v1.1093 (row JSONV1a), where it said "still propagates from the call with no record of that attempt"
    assert "A caller's own `validate` that raises after a paid provider call or harness run propagates from " \
           "`.call`, `.call_pair` and `.call_delegated` with no record of that attempt" in rule  # from v1.1093 (row JSONV1a)


def test_the_changelog_holds_v1_1092_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1092_and_the_status_line_leads_with_it until v1.1093 (row JSONV1a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1092_and_its_clause_comes_second_in_the_status_line until v1.1096 (row EXEC3b),
    # whose clause made v1.1092's the line's last, and
    # test_the_changelog_holds_v1_1092_and_its_clause_ends_the_status_line until v1.1097 (row MSG1d),
    # whose clause pushed v1.1092's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-113].startswith("- v1.1092 (2026-12-23): spec, code and tests (7, row JSONV1, SCOUT iter 1070 "
                               "probe). ")
    assert line[-113].endswith(" An empty key and no key at all are taken.")
    assert line[-114].startswith("- v1.1091 (2026-12-23): ")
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
    assert _no_dash(line[-113]) and len(line[-113].encode("utf-8")) <= 600
    assert " bytes" not in line[-113]  # a CHANGELOG line holds no byte count (15 v1.361)
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row JSONV1a); v1.1092, " not in status  # from v1.1097 (row MSG1d), whose clause pushed v1.1092's off
    assert "every route's paid answer (row JSONV1)" not in status  # from v1.1097 (row MSG1d)
    assert status.endswith("(row STATSKEY1)" + END) and "(row EXEC1b)" not in status  # from v1.1204 (row CL1)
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
