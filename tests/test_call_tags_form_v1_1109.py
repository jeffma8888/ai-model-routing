"""DESIGN 7 v1.1109 (row BUD2, review iter-1094 should-fix 3; 7 v1.1074, 4.6 v1.1108, 4.2 v1.1106): `.call`,
`.call_pair`, `.call_delegated`, `.call_workflow` and `.record_mode` refuse a `tags` key or value that is empty, padded
or a `str` subclass, in 4.6 v1.1108's words with no budget named, on v1.1074's copy and before any select, read,
provider or harness call or record, so a call tagged `{"team ": "x"}` no longer passes a `refuse` budget on
`{"team": "x"}`; an empty key, taken from v1.1074, is refused. `Budget`'s refusals take review iter-1094 nits 1 and 4.
Committed ahead of the code (v1.1109 red commit).
"""

import sys
from pathlib import Path
from types import MappingProxyType

import pytest

import model_routing
import test_budget_scope_v1_1108 as B
from model_routing import Budget
from model_routing import budget as budget_module
from model_routing import executor as executor_module
from model_routing import tasks as tasks_module
from test_call_tags_v1_1074 import ENTRIES, Run, _record_mode_message

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WORDS = "tags keys and values must be non-empty strings with no white space at either end, got "
MARK = "(restated at v1.1109, row BUD2)"
CLAUSE = 'v1.1109, spec, code and tests: the call methods and `.record_mode` refuse a `tags` key or value that is empty, padded or no plain `str`, as a `Budget` does from v1.1108, before any select or record, so a call tagged `{"team ": "x"}` no longer passes a `refuse` budget on `{"team": "x"}` (row BUD2)'
LINE = '- v1.1109 (2026-12-25): spec, code and tests (7, row BUD2, review iter-1094 should-fix 3). `.call`, `.call_pair`, `.call_delegated`, `.call_workflow` and `.record_mode` refuse a `tags` key or value that is empty, padded or a `str` subclass, in 4.6 v1.1108\'s words with no budget named, before any select or record, so a call tagged `{"team ": "x"}` no longer passes a `refuse` budget on `{"team": "x"}`; an empty key, taken from v1.1074, is refused.'


class Name(str):
    pass


class Other(str):
    pass


class LoudName(str):
    def __repr__(self):
        raise RuntimeError("no repr")


class Big(int):
    pass


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


# each a mapping of str to str, so v1.1074's type check passes it, with a key or value not in 4.2 v1.1106's form
PLAIN_REFUSED = [{"": "x"}, {"team": ""}, {" team": "x"}, {"team ": "x"}, {"team": " x"}, {"team": "x\n"},
                 {"\tteam": "x"}, {"team": "x", "env ": "prod"}, MappingProxyType({"team ": "x"})]
SUBCLASS_REFUSED = [{Name("team"): "x"}, {"team": Name("x")}, {Name("team"): Other("x")}]
GOOD = [None, {}, {"team": "x"}, {"team": "team a"}, MappingProxyType({"team": "x", "env": "prod"})]


def _expected(tags):
    shown = repr(dict(tags))
    types = sorted({type(x).__name__ for pair in dict(tags).items() for x in pair
                    if isinstance(x, str) and type(x) is not str})  # the code's rule (review iter-1095 nit 1)
    return WORDS + shown + (" with a key or value of type " + ", ".join(types) if types else "")


# --- the refusal, through each entry point ---------------------------------------------------------------------

@pytest.mark.parametrize("tags", PLAIN_REFUSED + SUBCLASS_REFUSED,
                         ids=[f"bad{i}" for i in range(len(PLAIN_REFUSED + SUBCLASS_REFUSED))])
@pytest.mark.parametrize("entry", ENTRIES)
def test_a_tag_not_in_a_task_names_form_is_refused_before_any_read_select_call_or_record(entry, tags):
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run(tags=tags)
    assert type(raised.value) is ValueError
    assert str(raised.value) == _expected(tags) == _record_mode_message(tags)
    assert run.untouched()


def test_the_words_for_the_scouts_padded_key_and_the_subclass_types():
    assert _expected({"team ": "x"}) == WORDS + "{'team ': 'x'}"
    assert _expected({"team": Name("x")}) == WORDS + "{'team': 'x'} with a key or value of type Name"
    assert _expected({Name("team"): Other("x")}) == WORDS + "{'team': 'x'} with a key or value of type Name, Other"
    run = Run("call")
    with pytest.raises(ValueError, match=r"^tags keys and values must be non-empty strings with no white space at "
                                         r"either end, got \{'team ': 'x'\}$"):
        run(tags={"team ": "x"})


@pytest.mark.parametrize("entry", ENTRIES)
def test_a_subclass_whose_repr_raises_is_shown_by_its_type(entry):
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run(tags={"team": LoudName("x")})
    assert str(raised.value) == WORDS + "a value of type dict whose repr raised"
    assert run.untouched()


@pytest.mark.parametrize("entry,tags", [("call_delegated", {"delegated": "true", "team ": "x"}),
                                        ("call_workflow", {"workflow": "w", "team ": "x"})])
def test_the_form_check_comes_before_the_reserved_name_check(entry, tags):
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run(tags=tags)
    assert str(raised.value) == _expected(tags) and run.untouched()


@pytest.mark.parametrize("tags", [{"team": 7}, ["a"], {"team ": 7}])
@pytest.mark.parametrize("entry", ENTRIES)
def test_v1_1074s_type_check_still_comes_first(entry, tags):
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run(tags=tags)
    assert str(raised.value) == f"tags must be None or a mapping of str to str, got {tags!r}" and run.untouched()


@pytest.mark.parametrize("tags", GOOD, ids=[f"good{i}" for i in range(len(GOOD))])
@pytest.mark.parametrize("entry", ENTRIES)
def test_plain_tags_and_inner_white_space_are_taken_and_copied(entry, tags):
    run = Run(entry)
    run(tags=tags)
    records = run.monitor.records
    assert records and all({**rec["tags"], **dict(tags or {})} == rec["tags"] for rec in records)
    assert all(rec["tags"] is not tags for rec in records)


def test_record_mode_takes_plain_tags():
    run = Run("call_delegated")
    for tags in GOOD:
        rec = run.executor.record_mode(run.decision, "delegate", 100, tags=tags)
        assert rec["tags"] == dict(tags or {})


# --- the probe: a budget on the plain tag ----------------------------------------------------------------------

@pytest.mark.parametrize("tags", [{"team ": "x"}, {"team": " x"}, {"": "x"}])
def test_a_padded_call_tag_no_longer_passes_a_refuse_budget_on_the_plain_one(tags):
    executor, provider = B._executor(Budget("b", 0.00001, "refuse", tags={"team": "x"}))
    for _ in range(3):
        with pytest.raises(ValueError) as raised:
            executor.call("judge", B.MSG, tags=tags)
        assert str(raised.value) == _expected(tags)
    assert provider.calls == []


def test_the_plain_call_tag_is_still_refused_by_the_budget():
    executor, provider = B._executor(Budget("b", 0.00001, "refuse", tags={"team": "x"}))
    assert B._three(executor, tags={"team": "x"}) == [("refused", "b")] * 3 and provider.calls == []


# --- Budget: review iter-1094 nits 1 and 4 ---------------------------------------------------------------------

def test_a_budget_tags_subclass_is_named_by_its_type():
    assert B._refused(B.TAGS_WORDS, tags={"team": Name("x")}) == B.TAGS_WORDS + "{'team': 'x'} with a key or value of type Name"
    assert B._refused(B.TAGS_WORDS, tags={Name("team"): Other("x")}) == \
        B.TAGS_WORDS + "{'team': 'x'} with a key or value of type Name, Other"
    assert B._refused(B.TAGS_WORDS, tags={"team": LoudName("x")}) == B.TAGS_WORDS + "a value of type dict whose repr raised"
    assert B._refused(B.TAGS_WORDS, tags={"team ": "x"}) == B.TAGS_WORDS + "{'team ': 'x'}"


def test_a_budget_tags_mapping_that_is_no_dict_with_a_padded_key_is_refused():
    assert B._refused(B.TAGS_WORDS, tags=MappingProxyType({"team ": "x"})) == \
        B.TAGS_WORDS + "mappingproxy({'team ': 'x'})"


def test_a_negative_int_subclass_limit_is_refused_as_0_is():
    assert B._refused(B.LIMIT_WORDS, limit_usd=Big(-1), mode="warn") == B.LIMIT_WORDS + "-1"


def test_a_huge_negative_limit_is_refused_naming_the_budget():
    value = -10 ** 5000
    message = B._refused(B.LIMIT_WORDS, limit_usd=value, mode="warn")
    assert message == B.LIMIT_WORDS + tasks_module._shown(value)
    if getattr(sys, "get_int_max_str_digits", lambda: 0)() not in (0,) and sys.get_int_max_str_digits() < 5000:
        assert message == B.LIMIT_WORDS + "a value of type int whose repr raised"


# --- code and docs -----------------------------------------------------------------------------------------------

def test_the_executor_shares_the_budget_modules_form_and_words():
    assert executor_module._plain is budget_module._plain
    assert executor_module._tags_shown is budget_module._tags_shown
    assert budget_module._tags_shown({"a": "b"}) == "{'a': 'b'}"
    assert budget_module._tags_shown({"a": Name("b")}) == "{'a': 'b'} with a key or value of type Name"


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1109 a call's tags in a task name's form ")]
    end = at + 1
    while lines[end].startswith("  - "):
        end += 1
    return lines, at, end


def test_the_block_follows_v1_1077s_and_precedes_v1_1085():
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_plain_call_handoff_tags_v1_1077.py): ")
    assert lines[end].startswith("- v1.1085 an executor's first six arguments checked when it is built (row EXEC1")
    heads = [x.split(":", 1)[0] for x in lines[at + 1:end]]
    assert heads == ["  - Rule", "  - Where", "  - Message", "  - Entry points",
                     "  - Budget refusals (review iter-1094 nits 1 and 4, both taken)", "  - Changed", "  - Unchanged",
                     "  - Restated in place", "  - Code", "  - Tests"]
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in lines[at:end])


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    block = "\n".join(lines[at:end])
    assert "`tags keys and values must be non-empty strings with no white space at either end, got <tags>`" in block
    run = Run("call")
    with pytest.raises(ValueError) as raised:
        run(tags={"team ": "x"})
    assert "is refused as `" + str(raised.value) + "`." in block
    assert "` with a key or value of type <type>`" in block
    assert "`budget '<name>' limit_usd must be above 0, got a value of type int whose repr raised`" in block
    assert "the package has no async call method" in block
    assert not [n for n in dir(executor_module.Executor) if n.startswith(("acall", "async"))]


def test_the_restated_sentences():
    lines = _lines()
    [empty] = [x for x in lines if x.startswith("  - An empty key is taken: ")]
    assert empty.endswith(" From v1.1109 an empty key is refused, with an empty or padded key or value and a `str` "
                          "subclass (7 v1.1109), as `Budget` refuses one from v1.1108 (4.6 v1.1108) " + MARK + ".")
    [later] = [x for x in lines if x.startswith("  - Not in this version: the call side. ")]
    assert later.endswith("since no budget holds one; row BUD2. Taken at v1.1109: the call methods and `.record_mode` "
                          "refuse such a tag (7 v1.1109) " + MARK + ".")
    [words] = [x for x in lines if x.startswith("  - Messages, each a `ValueError` at construction: `budget '<name>' task ")]
    assert words.endswith("so `-10**5000` is refused naming the budget (7 v1.1109, review iter-1094 nits 1 and 4) " + MARK + ".")
    assert "\n".join(lines).count(MARK) == 3


def test_the_changelog_holds_v1_1109_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1109_and_the_status_line_leads_with_it until v1.1110 (row TASKN2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1109_and_its_clause_comes_second_in_the_status_line until v1.1113 (row HEALTH3f),
    # whose clause made v1.1109's the line's last, and
    # test_the_changelog_holds_v1_1109_and_its_clause_ends_the_status_line until v1.1114 (row SLICE1),
    # whose clause pushed v1.1109's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-96] == LINE
    assert line[-97].startswith("- v1.1108 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1109 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row TASKN2); v1.1109, " not in status and CLAUSE not in status  # from v1.1114 (row SLICE1), whose clause pushed v1.1109's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row HEALTH3c)" not in status and "; v1.1104, " not in status  # from v1.1204 (row CL1)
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
