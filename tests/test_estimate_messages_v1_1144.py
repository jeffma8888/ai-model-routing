"""DESIGN 7 v1.1144 (row EST1, SCOUT iter 1130 probe; v1.507 and v1.1076): `estimate_prompt_tokens` refuses a
`messages` that is a `str`, `bytes`, `bytearray` or mapping, or that is no iterable, and one holding an item that is
no mapping, each with a `ValueError` naming the type (and the item's index), after its `chars_per_token` check and
before any count. To v1.1143 a `str`, `bytes`, one message `dict` or a list of `str` estimated 0 tokens, so a caller
that passed the estimate to `select(prompt_tokens=...)` had every model fit, and `None` ended in a bare `TypeError`.
A list, a tuple and a generator of mappings are counted as before, and the executor's own estimates, which count by
`_count_prompt_tokens` unchecked, are unchanged. Committed ahead of the code (v1.1144 red commit).
"""

import inspect
from pathlib import Path
from types import MappingProxyType

import pytest

import model_routing
from model_routing import Executor, FakeProvider, Monitor, estimate_prompt_tokens
from model_routing import executor as executor_module
from test_executor_health import _ok, _router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
LEAD = "- v1.1144 the estimate's messages (row EST1, SCOUT iter 1130 probe; v1.507 and v1.1076): "
CLAUSE = ("v1.1144, spec, code and tests: `estimate_prompt_tokens` refuses a `messages` that is no iterable of "
          "mappings, naming its type, where a `str`, a message `dict` or a list of `str` estimated 0 tokens and "
          "`None` ended in a bare `TypeError` (row EST1)")
LINE = ("- v1.1144 (2026-12-27): spec, code and tests (7, row EST1, SCOUT iter 1130 probe). `estimate_prompt_tokens` "
        "refuses a `messages` that is a `str`, `bytes`, a mapping or no iterable, or holds an item that is no "
        "mapping, with a `ValueError` naming the type, where a `str`, a message `dict` or a list of `str` estimated 0 "
        "tokens and `None` ended in a bare `TypeError`; a tuple or generator of mappings is taken, and the executor's "
        "own estimates are unchanged.")
M = {"role": "user", "content": "hello world"}  # 11 characters, 3 tokens at the default 4.0


class Text(str):
    pass


def _gen(*items):
    yield from items


WHOLE = [("hello world", "str"), ("", "str"), (Text("hello"), "Text"), (b"hello", "bytes"), (b"", "bytes"),
         (bytearray(b"hi"), "bytearray"), (M, "dict"), ({}, "dict"), (MappingProxyType(M), "mappingproxy"),
         (None, "NoneType"), (5, "int"), (4.0, "float"), (True, "bool"), (object(), "object")]
ITEMS = [(["hello world"], 0, "str"), ([M, None], 1, "NoneType"), ((M, "x"), 1, "str"), ([M, M, 7, "x"], 2, "int"),
         ([[("role", "user")]], 0, "list"), ([b"hi"], 0, "bytes"), ([("role", "user")], 0, "tuple")]


def _refused(messages, **kw):
    with pytest.raises(ValueError) as raised:
        estimate_prompt_tokens(messages, **kw)
    assert type(raised.value) is ValueError
    return str(raised.value)


@pytest.mark.parametrize("messages, name", WHOLE, ids=[n for _, n in WHOLE])
def test_a_messages_that_is_no_iterable_of_mappings_is_refused_whole(messages, name):
    assert _refused(messages) == f"messages must be an iterable of mappings, got {name}"


@pytest.mark.parametrize("messages, index, name", ITEMS)
def test_the_first_item_that_is_no_mapping_is_named(messages, index, name):
    assert _refused(messages) == f"messages item {index} must be a mapping, got {name}"


def test_a_generator_with_a_bad_item_is_refused_by_its_index():
    assert _refused(_gen(M, M, None)) == "messages item 2 must be a mapping, got NoneType"


def test_the_probe_cases_are_refused_where_they_estimated_0_or_raised_a_type_error():
    for value, words in (("hello world", "messages must be an iterable of mappings, got str"),
                         (b"hello", "messages must be an iterable of mappings, got bytes"),
                         ({"role": "user", "content": "hello world"}, "messages must be an iterable of mappings, got dict"),
                         (["hello world"], "messages item 0 must be a mapping, got str"),
                         (None, "messages must be an iterable of mappings, got NoneType")):
        assert _refused(value) == words
        if value is not None:
            assert executor_module._count_prompt_tokens(value) == 0  # what v1.1143 returned


GOOD = [([M], 3, 11), ((M,), 3, 11), ([M, M], 6, 22), ([], 0, 0), ((), 0, 0),
        ([MappingProxyType(M)], 3, 11),  # 0 and 0 until v1.1176 (row EST2), which counts a mapping as a dict
        ([{"content": 42}], 0, 0), ([{"role": "tool"}], 0, 0),
        ([{"content": [{"type": "text", "text": "abcde"}, "part"]}], 2, 5)]  # the last count at 1, from v1.1145


@pytest.mark.parametrize("messages, expected, at_one", GOOD)
def test_a_list_or_tuple_of_mappings_is_counted_as_before(messages, expected, at_one):
    assert estimate_prompt_tokens(messages) == expected == executor_module._count_prompt_tokens(messages)
    # from v1.1145 (row EST1a, review iter-1138 nit 1): the count at chars_per_token=1 is stated, not only compared
    assert estimate_prompt_tokens(messages, chars_per_token=1) == at_one == executor_module._count_prompt_tokens(messages, 1)


def test_a_generator_of_mappings_is_counted_once_and_read_once():
    gen = _gen(M, M)
    assert estimate_prompt_tokens(gen) == 6
    assert list(gen) == []
    assert estimate_prompt_tokens(iter([])) == 0
    assert estimate_prompt_tokens({"a": M}.values()) == 3


def test_chars_per_token_is_checked_first():
    assert _refused(None, chars_per_token=0) == "chars_per_token must be a finite number above 0, got 0"
    assert _refused("hi", chars_per_token=True) == "chars_per_token must be a finite number above 0, got True"
    assert _refused(["hi"], chars_per_token=2.0) == "messages item 0 must be a mapping, got str"


def test_the_executors_own_count_is_unchecked_as_at_v1_1143():
    count = executor_module._count_prompt_tokens
    assert count("x" * 40) == 0 and count([M, None, "x"]) == 3 and count([{"content": "x" * 40}]) == 10
    with pytest.raises(TypeError) as raised:
        count(None)
    assert str(raised.value) == "'NoneType' object is not iterable"


def test_calls_size_is_the_count_as_before():
    monitor = Monitor()
    ex = Executor(_router(), FakeProvider({"f/a": _ok, "f/b": _ok, "f/c": _ok}), monitor=monitor)
    messages = [{"role": "user", "content": "x" * 41}, {"role": "assistant", "content": [{"type": "text", "text": "yz"}]}]
    ex.call("o", messages)
    [record] = monitor.records
    assert record["prompt_tokens"] == 11 == estimate_prompt_tokens(messages)
    assert record["prompt_tokens_estimated"] is True


def test_the_executor_calls_the_count_not_the_public_estimate():
    source = inspect.getsource(executor_module)
    assert source.count("estimate_prompt_tokens(") == 1  # its def line alone
    assert source.count("_count_prompt_tokens(messages)") == 4 and "_count_prompt_tokens(messages) if" in source
    assert "_count_prompt_tokens(messages) if size is None" in inspect.getsource(executor_module._bound)


def test_the_annotation_and_the_package_names():
    sig = inspect.signature(estimate_prompt_tokens)
    assert str(sig.parameters["messages"].annotation) == "Iterable[Mapping]"
    assert len(model_routing.__all__) == 93 and "estimate_prompt_tokens" in model_routing.__all__
    assert "_count_prompt_tokens" not in model_routing.__all__
    doc = estimate_prompt_tokens.__doc__
    assert "DESIGN 7 v1.1144" in doc and "iterable of mappings" in doc and "rough heuristic" in doc


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_507s_items_and_comes_before_v1_1176s():
    # named test_the_block_follows_v1_507s_items_and_comes_before_v1_511 until v1.1176 (row EST2), whose block
    # comes between them
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - `.call_delegated` is unchanged: its route was checked against the brief's ")
    assert lines[at - 2].startswith("  - `estimate_prompt_tokens(messages, chars_per_token=4.0) -> int`, exported: ")
    assert lines[end].startswith("- v1.1176 a mapping's content is counted (row EST2, ")  # from v1.1176 (row EST2)
    head = max(i for i in range(at) if lines[i].startswith("## "))
    assert lines[head] == "## 7. Execution with fallback (`executor.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Checks", "  - Counted as at v1.1143 (v1.507)", "  - Unchanged", "  - No major version",
        "  - Not in this version", "  - Restated in place", "  - Code and tests (tests/test_estimate_messages_v1_1144.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and x.isascii() and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    whole = _refused("hello").replace("got str", "got <type>")
    item = _refused([M, None]).replace("item 1", "item <index>").replace("got NoneType", "got <type>")
    assert "`ValueError: " + whole + "`" in text and "`ValueError: " + item + "`" in text
    for named in ("`estimate_prompt_tokens(\"hello world\")`", "`(b\"hello\")`", "`([\"hello world\"])`",
                  "`TypeError: 'NoneType' object is not iterable`", "`TypeError: 'int' object is not iterable`",
                  "`Iterable[Mapping]`", "`Iterable[object]`", "`_count_prompt_tokens`", "`_check_estimate_messages`",
                  "row EST2", "`[message]`"):
        assert named in text, named


def test_v1_507s_estimate_item_is_restated_in_place():
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count("Other parts, a message that is not a dict (from v1.1144 one that is no mapping is refused, and "
                      "a mapping that is no `dict` still adds 0, v1.1144; restated at v1.1144, row EST1; from v1.1176 "
                      "such a mapping is counted as a `dict` is, v1.1176; restated at v1.1176, row EST2), a `content` "  # from v1.1176 (row EST2)
                      "that is missing, `None` or of any other type, and an empty message list add 0") == 1


def test_the_changelog_holds_v1_1144_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1144_and_the_status_line_leads_with_it until v1.1145 (row EST1a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1144_and_its_clause_comes_second_in_the_status_line until v1.1148 (row CI38i),
    # whose clause made v1.1144's the line's last, and
    # test_the_changelog_holds_v1_1144_and_its_clause_ends_the_status_line until v1.1149 (row SPLIT1a),
    # whose clause pushed v1.1144's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-61] == LINE
    assert line[-62].startswith("- v1.1143 (2026-12-27): ")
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
    assert sum(x.startswith("- v1.1144 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row EST1a); v1.1144, " not in status and CLAUSE not in status  # from v1.1149 (row SPLIT1a), whose clause pushed v1.1144's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row ITEMS1)" not in status and "; v1.1139, " not in status  # from v1.1204 (row CL1)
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
