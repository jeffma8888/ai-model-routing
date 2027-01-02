"""DESIGN 7 v1.1145 (row EST1a, review iter-1138 should-fix 1 and nits 1 to 4): the sentences that named
`estimate_prompt_tokens` as the executor's own count, v1.507's size sentence, a ledger hold's `p` (v1.595) and a
workflow step's N, and v1.1076's Tests item each gain a parenthesis naming `_count_prompt_tokens`, the count the
executor calls unchecked from v1.1144, so a procedure handle's `str` is held at 0 input tokens, as `[]` is, where
`estimate_prompt_tokens` refuses it. v1.1144's Rule item says a generator is read up to its first item that is no
mapping, and `.call`'s and `_check_estimate_messages`' docstrings say what each does.

No function, message or output changes: each test here passes on v1.1144's model_routing/ but those that pin this
version's words.
"""

import inspect
from pathlib import Path

import pytest

from model_routing import (Budget, BudgetLedger, Completion, Executor, FakeProvider, Monitor, Procedure,
                           ProcedureResult, estimate_prompt_tokens)
from model_routing import executor as executor_module
from test_call_messages_restated_v1_1079 import PID
from test_call_messages_v1_1076 import MSG
from test_call_pair import TS
from test_executor_health import _ok, _router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
MARK = "restated at v1.1145, row EST1a, review iter-1138 "
M = {"role": "user", "content": "hello world"}
SIZE = ("When it is None the executor estimates the size with `estimate_prompt_tokens(messages)` (from v1.1144 with "
        "`_count_prompt_tokens(messages)`, the same count with no check of the messages, which `.call` checked first, "
        "v1.1076; " + MARK + "should-fix 1); either way step 1 is ")
HOLD = ("`p` is the call's `prompt_tokens` (v1.507) for `.call`'s plain and cascade entries, else "
        "`estimate_prompt_tokens` of the messages sent (from v1.1144 their `_count_prompt_tokens`, the same count "
        "unchecked, which for a procedure handle's model call reads the messages as `fn` passed them, so a `str` is "
        "held at 0 input tokens, as `[]` is, where `estimate_prompt_tokens` refuses it; " + MARK + "should-fix 1); "
        "`o` is the slice's ")
STEP = ("N the `estimate_prompt_tokens` of those messages (from v1.1144 their `_count_prompt_tokens`, the same count, "
        "since the step's messages were checked first, v1.1076; " + MARK + "should-fix 1), so the step keeps ")
TESTS = ("v1.507's 0-token estimate of a `str` (from v1.1144 by `_count_prompt_tokens`, beside "
         "`estimate_prompt_tokens`' refusal of it; " + MARK + "nit 3); and the CHANGELOG line")
RULE = ("a generator read once (and only up to its first item that is no mapping, which is refused with the rest left "
        "unread; " + MARK + "nit 2), as the annotation says, `Iterable[Mapping]` from v1.1144")
RESTATED = ("From v1.1145 (row EST1a, review iter-1138 should-fix 1 and nits 2 and 3) v1.507's size sentence, a "
            "ledger hold's `p` (v1.595), a workflow step's N and v1.1076's Tests item each gain a parenthesis naming "
            "`_count_prompt_tokens`, and the Rule item one saying where a generator's read stops; the sentences that "
            "say v1.507's estimate stay as written, since both functions share that count, and so do v1.818's "
            "sentence on a harness's own count and the demo's agent run, which call `estimate_prompt_tokens` itself.")
CODE = ("From v1.1145 (row EST1a, review iter-1138 should-fix 1 and nits 1 to 4) tests/test_estimate_restated_v1_1145.py: "
        "each restated sentence and its mark, a procedure handle's `str` held at 0 input tokens under a ledger, as `[]` "
        "is, where `estimate_prompt_tokens` refuses it, a generator read up to its first bad item, `.call`'s and "
        "`_check_estimate_messages`' docstrings, the CHANGELOG line and the Status line; and "
        "tests/test_estimate_messages_v1_1144.py's `GOOD` cases state their counts at `chars_per_token=1`.")
CLAUSE = ("v1.1145, docs and tests: DESIGN 7's size, hold and workflow-step sentences and v1.1076's Tests item name "
          "`_count_prompt_tokens`, the executor's unchecked count from v1.1144, so a procedure handle's `str` is held "
          "at 0 input tokens where `estimate_prompt_tokens` refuses it (row EST1a)")
LINE = ("- v1.1145 (2026-12-27): docs and tests (7, row EST1a, review iter-1138 should-fix 1, nits 1 to 4). DESIGN 7's "
        "size, hold and workflow-step sentences and v1.1076's Tests item gain a parenthesis naming "
        "`_count_prompt_tokens`, the executor's unchecked count from v1.1144, so a procedure handle's `str` is held "
        "at 0 input tokens where `estimate_prompt_tokens` refuses it, and v1.1144's Rule item says a generator is "
        "read up to its first bad item. No function, message or output changes.")


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _section_7():
    lines = _lines()
    a = lines.index("## 7. Execution with fallback (`executor.py`)")
    b = next(i for i in range(a + 1, len(lines)) if lines[i].startswith("## "))
    return lines[a:b]


def _one(prefix, text):
    """The one line of DESIGN 7 that starts with ``prefix`` and holds ``text`` once."""
    found = [x for x in _section_7() if x.startswith(prefix) and text in x]
    assert len(found) == 1, prefix
    assert found[0].count(text) == 1
    return found[0]


# --- should-fix 1: the size, hold and workflow-step sentences ---------------------------------------------------

def test_v1_507s_size_sentence_names_the_count_and_keeps_its_words():
    line = _one("- v1.507 per-call size (row FIT1): ", SIZE)
    assert line.endswith("is ever sent the call, primary or fallback")


def test_the_hold_sentence_names_the_count_and_a_procedure_handles_str():
    _one("  - Hold: before each provider call, ", HOLD)


def test_the_workflow_step_sentence_names_the_count():
    _one("  - The run: one `id_factory()` ID, the run's, then for each step its messages, ", STEP)


def test_v1_1076s_tests_item_names_the_count_beside_the_refusal():
    _one("  - Tests (tests/test_call_messages_v1_1076.py): ", TESTS)


def test_each_mark_is_in_section_7_once_per_restated_place():
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count(MARK) == 5
    assert sum(x.count(MARK) for x in _section_7()) == 5
    for line in _section_7():
        if MARK in line:
            assert _no_dash(line) and line.isascii() and len(line.encode("utf-8")) <= 6000 and "``" not in line


# --- nit 2 and the v1.1144 block's Restated and Code and tests items ---------------------------------------------

def test_the_v1_1144_block_says_where_a_generators_read_stops_and_names_this_version():
    _one("  - Rule: `messages` is an iterable that is no `str`, ", RULE)
    restated = _one("  - Restated in place: v1.507's estimate item, ", RESTATED)
    assert restated.endswith(RESTATED)
    code = _one("  - Code and tests (tests/test_estimate_messages_v1_1144.py): ", CODE)
    assert code.endswith(CODE)


def _gen(*items):
    yield from items


@pytest.mark.parametrize("items, index, left", [((M, None, M), 1, [M]), ((None, M, M), 0, [M, M]),
                                                ((M, M, "x", M, M), 2, [M, M])])
def test_a_generator_is_read_up_to_its_first_item_that_is_no_mapping(items, index, left):
    gen = _gen(*items)
    with pytest.raises(ValueError) as raised:
        estimate_prompt_tokens(gen)
    assert str(raised.value).startswith(f"messages item {index} must be a mapping, got ")
    assert list(gen) == left


# --- the hold the restated sentence names ----------------------------------------------------------------------

def _holds(value):
    """The ledger holds of one `.call` whose procedure's handle sends ``value`` to f/a, and what f/a was handed."""
    holds, handed = [], []

    class Ledger(BudgetLedger):
        def reserve(self, task, tags, estimate_usd, *args, **kw):
            holds.append(estimate_usd)
            return super().reserve(task, tags, estimate_usd, *args, **kw)

    def script(messages):
        handed.append(messages)
        return Completion("ok", 10, 2)

    def fn(messages, call):
        return ProcedureResult(call(value), tool_calls=0)

    proc = Procedure("p", "v1", fn, max_model_calls=1, max_tool_calls=0, model="f/a")
    router = _router()
    ex = Executor(router, FakeProvider({"f/a": script, "f/b": _ok, "f/c": _ok}), monitor=Monitor(),
                  clock=lambda: 0.0, now=lambda: TS, id_factory=lambda: "id0",
                  ledger=Ledger([Budget("d", 100.0, "downgrade")]))
    result = ex.call("o", [MSG], procedures=[proc], pin_route=PID, pinned_by="test", allow_below_bar=True)
    assert result.model == PID and handed == [value]
    return holds, router.registry.get("f/a")


def test_a_procedure_handles_str_is_held_at_0_input_tokens_as_an_empty_list_is():
    text = "x" * 400
    [held_str], model = _holds(text)
    [held_empty], _ = _holds([])
    [held_dict], _ = _holds([{"role": "user", "content": text}])
    assert held_str == held_empty
    assert held_dict == pytest.approx(held_empty + float(model.cost(100, 0)))  # 400 characters, 100 tokens
    assert executor_module._count_prompt_tokens(text) == 0
    with pytest.raises(ValueError, match="^messages must be an iterable of mappings, got str$"):
        estimate_prompt_tokens(text)


# --- nit 4 and the `.call` docstring -------------------------------------------------------------------------------

def test_the_call_and_check_docstrings_say_what_each_does():
    call = " ".join(inspect.getdoc(Executor.call).split())
    assert ("``prompt_tokens`` is the request's size in tokens; when None it is estimated as "
            ":func:`estimate_prompt_tokens` counts, unchecked, since ``messages`` was checked first "
            "(DESIGN 7 v1.1144 and v1.1145). Either way the route holds only models whose window") in call
    check = " ".join(inspect.getdoc(executor_module._check_estimate_messages).split())
    assert check == ("Return ``messages`` as a list once every item is a mapping, else raise ``ValueError`` "
                     "(DESIGN 7 v1.1144): a ``str``, ``bytes``, ``bytearray``, mapping or non-iterable is refused "
                     "whole, naming its type, and the first item that is no mapping by its index, in ``.call``'s item "
                     "words (v1.1076), a generator read up to that item.")
    source = inspect.getsource(executor_module)
    assert source.count("estimate_prompt_tokens(") == 1 and source.count("_count_prompt_tokens(messages)") == 4


# --- the CHANGELOG line and the Status line -------------------------------------------------------------------------

def test_the_changelog_holds_v1_1145_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1145_and_the_status_line_leads_with_it until v1.1146 (row SPLIT1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1145_and_its_clause_comes_second_in_the_status_line until v1.1149 (row SPLIT1a),
    # whose clause made v1.1145's the line's last, and
    # test_the_changelog_holds_v1_1145_and_its_clause_ends_the_status_line until v1.1150 (row TASK5),
    # whose clause pushed v1.1145's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-60] == LINE
    assert line[-61].startswith("- v1.1144 (2026-12-27): ")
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
    assert sum(x.startswith("- v1.1145 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SPLIT1); v1.1145, " not in status and CLAUSE not in status  # from v1.1150 (row TASK5), whose clause pushed v1.1145's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row REPBY1)" not in status and "; v1.1140, " not in status  # from v1.1204 (row CL1)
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
