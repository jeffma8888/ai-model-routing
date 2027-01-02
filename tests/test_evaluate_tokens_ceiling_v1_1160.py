"""DESIGN 4.2 v1.1160 (row EVTOK1, review iter-1154 should-fix 3; 4.2 v1.1156 and v1.1157, 4.1 v1.1159, 12.1 v1.573):
`outcomes_from_rows` and `load_outcomes` refuse a token-form row whose `input_tokens` or `output_tokens` is above
`2**53`, naming the row, `token counts must be integers from 0 to 2**53: <row>`, where a count of `10**400` ended in
`OverflowError: int too large to convert to float` from `Model.cost` and `2**53 + 1` was priced through a float that
had lost its last digit. Committed ahead of the code (v1.1160 red commit).
"""

import contextlib
import importlib
import inspect
import io
import json
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import Registry, load_outcomes, main, outcomes_from_rows
from model_routing import tasks as tasks_module
from model_routing.registry import Model
evaluate_module = importlib.import_module("model_routing.evaluate")  # the package's `evaluate` is the function

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MODELS = ROOT / "model_routing" / "data" / "models.json"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
CEILING = 2 ** 53
ABOVE = [2 ** 53 + 1, 10 ** 400]
ABOVE_IDS = ["2**53+1", "10**400"]
KEYS = ["input_tokens", "output_tokens"]
HAIKU, LUNA = "anthropic/claude-haiku-5.5", "openai/gpt-6-luna"
WORDS = "token counts must be integers from 0 to 2**53: "
AT_LEAST_0 = "token counts must be integers >= 0: "
MARK = "refused naming the row from v1.1160 (4.2 v1.1160; restated at v1.1160)"
CLAUSE = ("v1.1160, spec, code and tests: `outcomes_from_rows` and `load_outcomes` refuse a token-form row whose "
          "`input_tokens` or `output_tokens` is above `2**53`, naming the row, where `10**400` ended in `OverflowError` "
          "from `Model.cost` and `2**53 + 1` was priced as `2**53`, which no float tells apart from it (row EVTOK1)")
LINE = ("- v1.1160 (2026-12-29): spec, code and tests (4.2, 12.1, row EVTOK1). `outcomes_from_rows` and `load_outcomes` "
        "refuse a token-form row whose `input_tokens` or `output_tokens` is above `2**53`, `token counts must be "
        "integers from 0 to 2**53: <row>`, so `model-routing evaluate --outcomes` prints one `error:` line, exit 2, "
        "where `10**400` ended in `OverflowError` from `Model.cost` and `2**53 + 1` was priced through a float.")


class _SaysSmall(int):
    """An `int` subclass whose comparisons say it is no larger than anything."""
    def __gt__(self, other):
        return False

    def __ge__(self, other):
        return False

    def __le__(self, other):
        return True


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _registry():
    return Registry.load(MODELS)


def _row(**kw):
    return dict({"task": "judge", "item": "q00", "model": HAIKU, "correct": True, "input_tokens": 10,
                 "output_tokens": 10}, **kw)


def _matrix():
    """40 items of task `judge` on the two bundled models, 100 tokens in and 10 out (the iter 1157 probe's)."""
    return [{"task": "judge", "item": f"q{i:02d}", "model": m, "correct": i % 3 != 0, "input_tokens": 100,
             "output_tokens": 10} for i in range(40) for m in (HAIKU, LUNA)]


def _write(tmp_path, rows):
    path = tmp_path / "matrix.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def _run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def _refused(call, words):
    with pytest.raises(ValueError) as info:
        call()
    assert str(info.value) == words
    assert info.value.__context__ is None and info.value.__cause__ is None
    return info.value


def _limit():
    get = getattr(sys, "get_int_max_str_digits", None)
    return 0 if get is None else get()


@pytest.mark.parametrize("key", KEYS)
def test_a_count_of_2_53_is_kept_and_priced_as_model_cost_prices_it(key):
    registry = _registry()
    row = _row(**{key: CEILING})
    [out] = outcomes_from_rows([row], registry)
    model = registry.get(HAIKU)
    assert out.cost_usd == model.cost(row["input_tokens"], row["output_tokens"]) / model.items_per_call


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("value", ABOVE, ids=ABOVE_IDS)
def test_a_count_above_2_53_is_refused_in_the_rows_words(key, value):
    row = _row(**{key: value})
    _refused(lambda: outcomes_from_rows([row], _registry()), WORDS + repr(row))


def test_both_counts_above_it_get_the_one_message():
    row = _row(input_tokens=10 ** 400, output_tokens=2 ** 53 + 1)
    _refused(lambda: outcomes_from_rows([row], _registry()), WORDS + repr(row))


@pytest.mark.parametrize("value", ABOVE, ids=ABOVE_IDS)
def test_the_row_is_refused_wherever_it_stands(value):
    rows = _matrix()
    rows[37] = dict(rows[37], output_tokens=value)
    _refused(lambda: outcomes_from_rows(rows, _registry()), WORDS + repr(rows[37]))


@pytest.mark.parametrize("value", ABOVE, ids=ABOVE_IDS)
def test_load_outcomes_refuses_it_naming_the_row(tmp_path, value):
    rows = _matrix()
    rows[5] = dict(rows[5], input_tokens=value)
    path = _write(tmp_path, rows)
    _refused(lambda: load_outcomes(path, _registry()), WORDS + repr(rows[5]))


@pytest.mark.parametrize("value", ABOVE, ids=ABOVE_IDS)
def test_evaluate_outcomes_prints_one_error_line_and_exits_2(tmp_path, value):
    rows = _matrix()
    rows[5] = dict(rows[5], input_tokens=value)
    code, out, err = _run(["evaluate", "--outcomes", str(_write(tmp_path, rows))])
    assert code == 2 and out == ""
    assert err == "error: " + WORDS + repr(rows[5]) + "\n"
    assert "Traceback" not in err and "OverflowError" not in err


def test_a_matrix_within_the_ceiling_still_evaluates(tmp_path):
    rows = _matrix()
    rows[5] = dict(rows[5], input_tokens=CEILING)
    code, out, err = _run(["evaluate", "--outcomes", str(_write(tmp_path, rows))])
    assert code == 0 and out.startswith("bar ") and err == ""
    code, out, err = _run(["evaluate", "--outcomes", str(_write(tmp_path, _matrix()))])
    assert code == 0 and out.startswith("bar ") and err == ""


def test_a_count_below_0_keeps_its_words_beside_one_above_the_ceiling():
    row = _row(input_tokens=-1, output_tokens=10 ** 400)
    _refused(lambda: outcomes_from_rows([row], _registry()), AT_LEAST_0 + repr(row))
    row = _row(input_tokens=10 ** 400, output_tokens=True)
    _refused(lambda: outcomes_from_rows([row], _registry()), AT_LEAST_0 + repr(row))


def test_a_row_with_no_registry_or_a_model_it_lacks_keeps_its_words():
    row = _row(input_tokens=10 ** 400)
    _refused(lambda: outcomes_from_rows([row]), f"token-form row needs a registry that has {HAIKU!r}")
    row = _row(input_tokens=10 ** 400, model="x/y")
    _refused(lambda: outcomes_from_rows([row], _registry()), "token-form row needs a registry that has 'x/y'")


def test_the_ceiling_comes_before_the_slice_the_repeat_and_a_later_row():
    registry = _registry()
    row = _row(input_tokens=CEILING + 1, slice="")
    _refused(lambda: outcomes_from_rows([row], registry, slice_by="slice"), WORDS + repr(row))
    first, again = _row(), _row(input_tokens=CEILING + 1)
    _refused(lambda: outcomes_from_rows([first, again], registry), WORDS + repr(again))
    later = {"task": "judge", "item": "q01", "model": HAIKU}
    _refused(lambda: outcomes_from_rows([again, later], registry), WORDS + repr(again))
    with pytest.raises(ValueError) as info:  # the controls: within the ceiling, each keeps its v1.1159 words
        outcomes_from_rows([first, _row()], registry)
    assert str(info.value).startswith("repeated outcome for task 'judge', item 'q00'")
    with pytest.raises(ValueError) as info:
        outcomes_from_rows([_row(slice="")], registry, slice_by="slice")
    assert str(info.value).startswith("a slice must be a non-empty string")


def test_the_ceiling_comes_before_the_cost_check():
    # review iter-1157 nit 1: at a price of 1e300 per million, 2**53 tokens cost inf, refused in 4.1 v1.1159's words,
    # and 2**53 + 1 tokens, whose cost v1.1159 refused in those words, are refused for the count
    registry = Registry([Model(id="a/cheap", family="a", price_in=1e300, price_out=1.0, context_window=1000)])
    row = _row(model="a/cheap", input_tokens=CEILING)
    _refused(lambda: outcomes_from_rows([row], registry),
             "token counts must give a finite cost >= 0 at the registry's prices: " + repr(row))
    row = _row(model="a/cheap", input_tokens=CEILING + 1)
    _refused(lambda: outcomes_from_rows([row], registry), WORDS + repr(row))


def test_an_int_subclass_whose_comparisons_say_it_is_small_is_refused_by_its_value():
    big = _SaysSmall(10 ** 400)
    assert not big > CEILING and big <= CEILING
    row = _row(input_tokens=big)
    _refused(lambda: outcomes_from_rows([row], _registry()), WORDS + repr(row))
    small = _SaysSmall(CEILING)
    [out] = outcomes_from_rows([_row(output_tokens=small)], _registry())
    assert out.cost_usd > 0


def test_a_row_with_a_cost_usd_reads_no_token_count():
    row = _row(input_tokens=10 ** 400, output_tokens=CEILING + 1, cost_usd=0.5)
    [out] = outcomes_from_rows([row], _registry())
    assert out.cost_usd == 0.5


def test_a_count_past_the_repr_limit_is_refused_with_its_row_shown_by_shown():
    # named test_a_count_past_the_repr_limit_raises_the_interpreters_value_error until v1.1182 (row SHOWN12), whose
    # row refusals show the row by _shown, where the interpreter's digit-limit words were pinned
    if not _limit():
        pytest.skip("no limit on int to str conversion")
    row = _row(input_tokens=10 ** _limit())
    with pytest.raises(ValueError) as info:
        outcomes_from_rows([row], _registry())
    assert str(info.value) == WORDS + "a value of type dict whose repr raised"  # from v1.1182 (row SHOWN12)


def test_the_block_s_cost_for_2_53_is_what_model_cost_gives():
    model = _registry().get(HAIKU)
    assert model.items_per_call == 1
    assert model.cost(CEILING, 10) == 4503599627.370521 == model.cost(CEILING + 1, 10)


def test_the_code():
    assert evaluate_module._MAX_TOKENS is tasks_module._MAX_TOKENS
    source = inspect.getsource(evaluate_module._row_to_outcome)
    assert "DESIGN 4.2 v1.1160" in source and "_MAX_TOKENS" in source and "operator.index" in source
    assert source.index('raise ValueError(f"token-form row needs a registry that has') < source.index(
        "_MAX_TOKENS") < source.index("cost = model.cost(tin, tout) / model.items_per_call")


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1160 an outcome row's token counts at most `2**53` "
                                                         "(row EVTOK1, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1157s_tests_item_in_4_2():
    # named test_the_block_ends_4_2_after_v1_1157s_tests_item until v1.1173 (row DELOVF3), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_outcome_tokens_ceiling_v1_1157.py): ")
    assert lines[end].startswith("- v1.1173 a point's counts at most `2**53` (row DELOVF3, ")  # from v1.1173 (row DELOVF3)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.2 Task (`tasks.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - No major version", "  - Unchanged", "  - Restated in place",
        "  - Code", "  - Tests (tests/test_evaluate_tokens_ceiling_v1_1160.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_the_rule_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("`OverflowError: int too large to convert to float`", "`anthropic/claude-haiku-5.5`",
                  "`4503599627.370521` for `input_tokens`", "a count of `2**53 + 1` was taken",
                  "an integer from 0 to `2**53` that is not a `bool`, v1.1156's ceiling", "`2**53` itself is kept.",
                  "`operator.index(count)`", "A row with a `cost_usd` reads no token count",
                  "after the `>= 0` check and the registry check and before the cost is computed",
                  "`ValueError: " + WORDS + "<row>`", "`" + AT_LEAST_0 + "<row>`",
                  "one `error:` line, exit 2 and nothing on stdout",
                  "`Exceeds the limit (4300) for integer string conversion`",
                  "more than 8.5 billion times the largest bundled `context_window`",
                  "`model_routing.__all__` keeps its 93 names", "tests/test_evaluate_tokens_ceiling_v1_1160.py",
                  "`from v1.1160 (row EVTOK1)`", "review iter-1154 should-fix 3", "`float(2**53 + 1)` is `2**53`",
                  "review iter-1157 should-fix 1", "review iter-1157 nit 1", "review iter-1157 nit 2",
                  "review iter-1157 nit 3", "counts whose value a float holds exactly"):
        assert text.count(words) >= 1, words
    row = _row(input_tokens=CEILING + 1)
    with pytest.raises(ValueError) as info:
        outcomes_from_rows([row], _registry())
    assert str(info.value) == WORDS + repr(row)
    assert "`ValueError: " + str(info.value)[:-len(repr(row))] + "<row>`" in text


def test_the_three_places_are_restated():
    lines = _lines()
    [n57] = [x for x in lines if x.startswith("  - Not in this version: a ceiling on a point's counts (`context_tokens`, ")]
    assert n57.endswith("`OverflowError` from `Model.cost` at a count of `10**400` (row EVTOK1), " + MARK + ".")
    [n59] = [x for x in lines if x.startswith("  - Not in this version: a token-form row whose `input_tokens` or ")]
    assert n59 == ("  - Not in this version: a token-form row whose `input_tokens` or `output_tokens` is an `int` too "
                   "large for a float still ends in `OverflowError` from `Model.cost` (row EVTOK1), " + MARK + ".")
    text = "\n".join(lines)
    assert text.count(MARK) == 3  # the two items and this block's Restated in place item
    assert text.count("both `input_tokens` and `output_tokens` (integers from 0 to `2**53` that are not bools, 4.2 "
                      "v1.1160), priced with ") == 1
    assert "(integers `>= 0` that are not bools)" not in text


def test_the_changelog_holds_v1_1160_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1160_and_the_status_line_leads_with_it until v1.1161 (row STCNT1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1160_and_its_clause_comes_second_in_the_status_line until v1.1164 (row STTOK1),
    # whose clause made v1.1160's the line's last, and
    # test_the_changelog_holds_v1_1160_and_its_clause_ends_the_status_line until v1.1165 (row STTOK2),
    # whose clause pushed v1.1160's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-45] == LINE
    assert line[-46].startswith("- v1.1159 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1160 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row STCNT1); v1.1160, " not in status and CLAUSE not in status  # from v1.1165 (row STTOK2), whose clause pushed v1.1160's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row TIER1)" not in status and "; v1.1155, " not in status  # from v1.1204 (row CL1)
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
