"""DESIGN 4.2 v1.1157 (row DELEV1, review iter-1153 should-fix 2; 4.2 v1.1156, 13.9 v1.19, v1.35 and v1.74):
`evaluate_delegation` refuses an outcome row whose `input_tokens` or `output_tokens` is above `2**53`, naming the row,
so the medians `_router` builds its task from stay within v1.1156's ceiling, where such a median ended in that task's
field message, naming no row, and `10**400` ended v1.1155's run in `OverflowError`. Committed ahead of the code
(v1.1157 red commit).
"""

import inspect
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import Registry, evaluate_delegation
from model_routing import delegation_eval, tasks as tasks_module

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MODELS = ROOT / "model_routing" / "data" / "models.json"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
PAIR = ("anthropic/claude-haiku-5.5", "openai/gpt-6-luna")
POINT = {"context_tokens": 1000, "brief_tokens": 100, "result_tokens": 50, "carry_turns": 1,
         "inline_separate_call": False}
KEYS = ["input_tokens", "output_tokens"]
CEILING = 2 ** 53
ABOVE = [2 ** 53 + 1, 10 ** 400]
ABOVE_IDS = ["2**53+1", "10**400"]
NO_FIT = "no model fits the delegated work: task 't', parent 'anthropic/claude-haiku-5.5', point 0"
CLAUSE = ("v1.1157, spec, code and tests: `evaluate_delegation` refuses an outcome row whose `input_tokens` or "
          "`output_tokens` is above `2**53`, naming the row, so the medians its task is built from stay within "
          "v1.1156's ceiling, where such a median ended in that task's field message (row DELEV1)")
LINE = ("- v1.1157 (2026-12-29): spec, code and tests (4.2, row DELEV1). `evaluate_delegation` refuses an outcome row "
        "whose `input_tokens` or `output_tokens` is above `2**53`, naming the row, so the medians its task is built "
        "from stay within v1.1156's ceiling, where such a median ended in that task's `expected_input_tokens` or "
        "`expected_output_tokens` message, naming no row, and `10**400` ended v1.1155's run in `OverflowError`.")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1157 ")]
    assert len(at) == 1
    end = at[0] + 1
    while lines[end].startswith("  - "):
        end += 1
    return at[0], lines[at[0]:end]


def _limit():
    get = getattr(sys, "get_int_max_str_digits", None)
    return 0 if get is None else get()


def _rows(change=None, items=6):
    """The probe's matrix: the pair on six items, every row correct, 10 tokens in and out, `change` applied."""
    out = []
    for i in range(items):
        for m in PAIR:
            row = {"task": "t", "item": f"i{i}", "model": m, "correct": True, "input_tokens": 10,
                   "output_tokens": 10}
            if change is not None:
                change(row)
            out.append(row)
    return out


def _per_call(key, value):
    """A per-call matrix (13.9 v1.74): one call per row, `key`'s count and its call's value at `value`."""
    def change(row):
        row.update(input_tokens=1, output_tokens=1, call_input_tokens=[1], call_output_tokens=[1])
        row[key] = value
        row["call_" + key] = [value]
    return _rows(change)


def _run(rows):
    return evaluate_delegation(rows, Registry.load(MODELS), bars=[0.5], points=[POINT], seeds=[0], min_samples=1)


def _ceiling_words(key, row):
    return f"{key!r} must be an integer from 0 to 2**53: {row!r}"


@pytest.mark.parametrize("key", KEYS)
def test_a_count_of_2_53_is_kept_and_the_matrix_reaches_what_it_reached(key):
    rows = _rows(lambda r: r.update({key: CEILING}))
    assert delegation_eval._row(rows[0])[3][1:3] == ((CEILING, 10) if key == "input_tokens" else (10, CEILING))
    with pytest.raises(ValueError) as err:
        _run(rows)
    assert str(err.value) == NO_FIT


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("value", ABOVE, ids=ABOVE_IDS)
def test_a_count_above_2_53_is_refused_naming_the_row(key, value):
    rows = _rows(lambda r: r.update({key: value}))
    with pytest.raises(ValueError) as err:
        _run(rows)
    assert str(err.value) == _ceiling_words(key, rows[0])
    assert "expected_" not in str(err.value) and "no model fits" not in str(err.value)


@pytest.mark.parametrize("key", KEYS)
def test_one_row_above_2_53_is_refused_where_the_median_stays_within_it(key):
    rows = _rows()
    rows[5][key] = CEILING + 1
    with pytest.raises(ValueError) as err:
        _run(rows)
    assert str(err.value) == _ceiling_words(key, rows[5])


@pytest.mark.parametrize("key", KEYS)
def test_a_per_call_count_of_2_53_is_kept(key):
    rows = _per_call(key, CEILING)
    assert delegation_eval._row(rows[0])[3][3] is not None
    with pytest.raises(ValueError) as err:
        _run(rows)
    assert str(err.value) == NO_FIT


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("value", ABOVE, ids=ABOVE_IDS)
def test_a_per_call_count_above_2_53_is_refused_naming_the_row(key, value):
    rows = _per_call(key, value)
    with pytest.raises(ValueError) as err:
        _run(rows)
    assert str(err.value) == _ceiling_words(key, rows[0])


def test_both_counts_above_the_ceiling_are_refused_naming_the_input_count():
    rows = _rows(lambda r: r.update(input_tokens=CEILING + 1, output_tokens=10 ** 400))
    with pytest.raises(ValueError) as err:
        _run(rows)
    assert str(err.value) == _ceiling_words("input_tokens", rows[0])


def test_an_input_count_below_0_is_named_before_an_output_count_above_the_ceiling():
    rows = _rows(lambda r: r.update(input_tokens=-1, output_tokens=CEILING + 1))
    with pytest.raises(ValueError) as err:
        _run(rows)
    assert str(err.value) == f"'input_tokens' must be an integer >= 0: {rows[0]!r}"


def test_an_input_count_above_the_ceiling_is_named_before_an_output_count_below_0():
    # review iter-1154 should-fix 2: a second loop after both >= 0 checks would name output_tokens here
    rows = _rows(lambda r: r.update(input_tokens=CEILING + 1, output_tokens=-1))
    with pytest.raises(ValueError) as err:
        _run(rows)
    assert str(err.value) == _ceiling_words("input_tokens", rows[0])


@pytest.mark.parametrize("lists", [([1], [1]), ("x", [1]), ([1], None)], ids=["inconsistent", "malformed", "one list"])
def test_a_count_above_the_ceiling_is_named_before_the_per_call_lists(lists):
    # review iter-1154 should-fix 2: a ceiling after _calls(row) would give v1.74's words here
    def change(row):
        row.update(input_tokens=CEILING + 1, output_tokens=1, call_input_tokens=lists[0])
        if lists[1] is not None:
            row["call_output_tokens"] = lists[1]
    rows = _rows(change)
    with pytest.raises(ValueError) as err:
        _run(rows)
    assert str(err.value) == _ceiling_words("input_tokens", rows[0])


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("value", [-1, True, 1.0, float(2 ** 53)], ids=["-1", "True", "1.0", "float(2**53)"])
def test_the_controls_keep_their_words(key, value):
    rows = _rows(lambda r: r.update({key: value}))
    with pytest.raises(ValueError) as err:
        _run(rows)
    assert str(err.value) == f"{key!r} must be an integer >= 0: {rows[0]!r}"


def test_a_list_value_above_2_53_beside_counts_within_it_keeps_v1_74s_words():
    rows = _rows(lambda r: r.update(input_tokens=5, output_tokens=1, call_input_tokens=[CEILING + 1],
                                    call_output_tokens=[1]))
    with pytest.raises(ValueError) as err:
        _run(rows)
    assert str(err.value) == (f"'input_tokens' must be what the row's calls read, {CEILING + 1}, and "
                              f"'output_tokens' what they write, 1: {rows[0]!r}")


@pytest.mark.parametrize("key", KEYS)
def test_a_count_past_the_repr_limit_is_refused_with_its_row_shown_by_shown(key):
    # named test_a_count_past_the_repr_limit_raises_the_interpreters_value_error until v1.1183 (row SHOWN13), whose
    # row refusals show the row by _shown, where the interpreter's digit-limit words were pinned
    if not _limit():
        pytest.skip("no limit on int to str conversion")
    rows = _rows(lambda r: r.update({key: 10 ** _limit()}))
    with pytest.raises(ValueError) as info:
        _run(rows)
    assert str(info.value) == (f"{key!r} must be an integer from 0 to 2**53: a value of type dict whose repr "
                               "raised")  # from v1.1183 (row SHOWN13)


def test_a_small_matrix_evaluates_as_it_did():
    result = _run(_rows())
    assert len(result["cells"]) == 4
    cell = result["cells"][0]
    assert (cell["mode"], cell["model"], cell["reason"]) == ("inline", "anthropic/claude-haiku-5.5", "none_clear")
    assert cell["expected_input_tokens"] == 10 and cell["expected_output_tokens"] == 10
    assert cell["cost_usd"] == {"decision": 3.2e-05, "inline": 3.2e-05, "delegate": 0.000384}


def test_the_block_quotes_the_message_the_code_gives():
    rows = _rows(lambda r: r.update(input_tokens=CEILING + 1))
    with pytest.raises(ValueError) as err:
        _run(rows)
    _, block = _block()
    text = "\n".join(block)
    assert text.count("`" + str(err.value) + "`") == 1


def test_the_code_checks_the_ceiling():
    assert delegation_eval._MAX_TOKENS is tasks_module._MAX_TOKENS
    row = inspect.getsource(delegation_eval._row)
    assert "_MAX_TOKENS" in row and "DESIGN 4.2 v1.1157" in row
    router = inspect.getsource(delegation_eval._router)
    assert 'expected_input_tokens=calibration["s_in"]' in router
    assert 'expected_output_tokens=calibration["s_out"]' in router


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def test_the_block_follows_v1_1156s_tests_item_and_v1_1160s_follows_it():
    # named test_the_block_ends_4_2_after_v1_1156s_tests_item until v1.1160 (row EVTOK1), whose block follows it
    at, block = _block()
    lines = _lines()
    assert lines[at - 1].startswith("  - Tests (tests/test_task_tokens_ceiling_v1_1156.py): ")
    assert lines[at + len(block)].startswith("- v1.1160 an outcome row's token counts at most `2**53` (row EVTOK1, ")  # from v1.1160 (row EVTOK1)
    assert block[0].startswith("- v1.1157 the delegation evaluator's token counts at most `2**53` (row DELEV1, "
                               "review iter-1153 should-fix 2; 4.2 v1.1156, 13.9 v1.19, v1.35 and v1.74): to v1.1156 "
                               "`evaluate_delegation` (13.9) checked ")
    heads = [x.split(":")[0] for x in block[1:]]
    assert heads == ["  - Rule", "  - Order", "  - Messages", "  - No major version", "  - Not in this version",
                     "  - Unchanged", "  - Code", "  - Tests (tests/test_outcome_tokens_ceiling_v1_1157.py)"]
    text = "\n".join(block)
    assert _no_dash(text) and all(len(x.encode("utf-8")) <= 6000 for x in block)


def test_the_block_states_the_words_the_code_gives():
    _, block = _block()
    text = "\n".join(block)
    for words in ("`" + NO_FIT + "`",
                  "`task 't': expected_input_tokens must be an int from 0 to 2**53, got 9007199254740993`",
                  "`OverflowError: int too large to convert to float`",
                  "are each an integer from 0 to `2**53` that is not a `bool`, v1.1156's ceiling",
                  "`2**53` itself is kept.",
                  "is refused naming `input_tokens`",
                  "`'<key>' must be an integer from 0 to 2**53: <row>`",
                  "so a list value above `2**53` beside counts within it is refused in v1.74's words",
                  "raised to v1.1182 the interpreter's own `ValueError` from the message's `!r`, naming no key",  # from v1.1183
                  "more than 8.5 billion times the largest bundled `context_window`",
                  "evaluated at both, reading that row's count through a float that had lost digits, and is "
                  "refused from v1.1157 in the row's words",
                  "every message but this block's for a count above `2**53`",
                  "`OverflowError` from `Model.cost` at a count of `10**400` (row EVTOK1)",
                  "each median token count `_calibrate` takes",
                  "(row DELOVF1)",
                  "keeps its 93 names",
                  "checked right after its `>= 0` check, in the keys' order and before the per-call lists"):
        assert text.count(words) == 1, words


def test_the_changelog_holds_v1_1157_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1157_and_the_status_line_leads_with_it until v1.1158 (row WIL1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1157_and_its_clause_comes_second_in_the_status_line until v1.1161 (row STCNT1),
    # whose clause made v1.1157's the line's last, and
    # test_the_changelog_holds_v1_1157_and_its_clause_ends_the_status_line until v1.1162 (row STCNT2),
    # whose clause pushed v1.1157's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-48] == LINE
    assert line[-49].startswith("- v1.1156 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1157 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row WIL1); v1.1157, " not in status and CLAUSE not in status  # from v1.1162 (row STCNT2), whose clause pushed v1.1157's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row RW2)" not in status and "; v1.1152, " not in status  # from v1.1204 (row CL1)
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
