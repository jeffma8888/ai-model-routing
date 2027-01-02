"""DESIGN 4.1 v1.1159 (row OUTC2, 12.1 v1.1143's Not in this version item; 12.1, v1.573 and v1.1143, 4.1 v1.1155):
`outcomes_from_rows` and `load_outcomes` refuse a row whose `cost_usd` is an `int` too large for a float in the words any
invalid cost gets, `'cost_usd' must be a finite number >= 0: <row>`, where `isfinite` raised `OverflowError: int too
large to convert to float`, and a token-form row whose cost is not finite, naming the row, where it was returned as an
`Outcome` of cost `inf`. Committed ahead of the code (v1.1159 red commit).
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
from model_routing import load_outcomes, main, outcomes_from_rows
from model_routing import delegation_eval as delegation_module
from model_routing.registry import Model, Registry, Variant
evaluate_module = importlib.import_module("model_routing.evaluate")  # the package's `evaluate` is the function

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
EDGE = 2 ** 1024 - 2 ** 970  # the least int that float() refuses, written apart from the code
HUGE = 10 ** 5000  # more digits than the interpreter's limit for integer string conversion
COST = "'cost_usd' must be a finite number >= 0: "
TOKENS = "token counts must give a finite cost >= 0 at the registry's prices: "
CLAUSE = ("v1.1159, spec, code and tests: `outcomes_from_rows` and `load_outcomes` refuse a row whose `cost_usd` is an "
          "`int` too large for a float in the words any invalid cost gets, and a token-form row whose cost is not "
          "finite, naming the row, where the first ended in `OverflowError` and the second was returned (row OUTC2)")
LINE = ("- v1.1159 (2026-12-29): spec, code and tests (4.1, 12.1, row OUTC2). `outcomes_from_rows` and `load_outcomes` "
        "refuse a row whose `cost_usd` is an `int` too large for a float, `'cost_usd' must be a finite number >= 0: "
        "<row>`, and a token-form row whose cost is not finite, naming the row, so `model-routing evaluate "
        "--outcomes` prints one `error:` line, exit 2, where the first ended in `OverflowError` and the second was "
        "returned as an `Outcome` of cost `inf`.")
PAST = [2 * 10 ** 308, EDGE, 10 ** 400, -10 ** 400]
PAST_IDS = ["2*10**308", "2**1024-2**970", "10**400", "-10**400"]
CHEAP, BEST = "a/cheap", "a/best"


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _row(cost, **kw):
    return dict({"task": "t", "item": "q00", "model": CHEAP, "correct": True, "cost_usd": cost}, **kw)


def _matrix():
    """40 items of task `t`: the cheap model right on 30 at 0.001, the best on all at 0.01 (v1.971's gzip matrix)."""
    return [{"task": "t", "item": f"q{i:02d}", "model": m, "correct": m == BEST or i % 4 != 0, "cost_usd": c}
            for i in range(40) for m, c in ((CHEAP, 0.001), (BEST, 0.01))]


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


class _NanFloat(float):
    """A `float` subclass of value 1.0 whose `float()` is NaN (review iter-1156 must-fix 1)."""
    def __float__(self):
        return float("nan")


class _NegativeProduct(int):
    """An `int` subclass whose products are -1.0 (review iter-1156 must-fix 1)."""
    def __mul__(self, other):
        return -1.0
    __rmul__ = __mul__


def _registry(price_in=1e300, price_out=1.0, **kw):
    return Registry([Model(id=CHEAP, family="a", price_in=price_in, price_out=price_out, context_window=1000, **kw)])


def _tokens(tin=10 ** 12, tout=0, model=CHEAP, **kw):
    return dict({"task": "t", "item": "q00", "model": model, "correct": True, "input_tokens": tin,
                 "output_tokens": tout}, **kw)


@pytest.mark.parametrize("value", PAST, ids=PAST_IDS)
def test_a_cost_past_a_floats_range_is_refused_in_the_cost_words(value):
    row = _row(value)
    _refused(lambda: outcomes_from_rows([row]), COST + repr(row))


def test_the_309_digit_cost_has_309_digits_and_the_edge_is_the_least_int_float_refuses():
    assert len(str(2 * 10 ** 308)) == 309 and len(str(10 ** 400)) == 401
    with pytest.raises(OverflowError):
        float(EDGE)
    assert float(EDGE - 1) == sys.float_info.max


@pytest.mark.parametrize("value", PAST, ids=PAST_IDS)
def test_the_row_is_refused_wherever_it_stands(value):
    rows = _matrix()
    rows[37] = dict(rows[37], cost_usd=value)
    _refused(lambda: outcomes_from_rows(rows), COST + repr(rows[37]))


@pytest.mark.parametrize("value", PAST, ids=PAST_IDS)
def test_load_outcomes_refuses_it_naming_the_row(tmp_path, value):
    rows = _matrix()
    rows[3] = dict(rows[3], cost_usd=value)
    path = _write(tmp_path, rows)
    _refused(lambda: load_outcomes(path), COST + repr(rows[3]))


@pytest.mark.parametrize("value", PAST, ids=PAST_IDS)
def test_evaluate_outcomes_prints_one_error_line_and_exits_2(tmp_path, value):
    rows = _matrix()
    rows[3] = dict(rows[3], cost_usd=value)
    code, out, err = _run(["evaluate", "--outcomes", str(_write(tmp_path, rows))])
    assert code == 2 and out == ""
    assert err == "error: " + COST + repr(rows[3]) + "\n"
    assert "Traceback" not in err and "OverflowError" not in err


def test_the_matrix_without_such_a_cost_still_evaluates(tmp_path):
    code, out, err = _run(["evaluate", "--outcomes", str(_write(tmp_path, _matrix()))])
    assert code == 0 and out.startswith("bar 0.8, cost_effective\n") and err == ""


@pytest.mark.parametrize("value, want", [(10 ** 308, 1e308), (EDGE - 1, sys.float_info.max), (0, 0.0), (7, 7.0)],
                         ids=["10**308", "2**1024-2**970-1", "0", "7"])
def test_a_cost_a_float_holds_is_taken_as_its_float(value, want):
    [o] = outcomes_from_rows([_row(value)])
    assert type(o.cost_usd) is float and o.cost_usd == want
    assert repr(float(EDGE - 1)) == "1.7976931348623157e+308"


def test_an_int_past_the_repr_limit_is_refused_with_its_row_shown_by_shown(tmp_path):
    # named test_an_int_past_the_repr_limit_raises_the_interpreters_value_error until v1.1182 (row SHOWN12), whose
    # row refusals show the row by _shown, where the interpreter's digit-limit words were pinned
    with pytest.raises(ValueError) as info:
        outcomes_from_rows([_row(HUGE)])
    assert str(info.value) == ("'cost_usd' must be a finite number >= 0: a value of type dict whose repr "
                               "raised")  # from v1.1182 (row SHOWN12)
    assert type(info.value) is ValueError
    path = tmp_path / "long.jsonl"
    path.write_text('{"task": "t", "item": "q00", "model": "a/cheap", "correct": true, "cost_usd": 1'
                    + "0" * 5000 + "}\n", encoding="utf-8")
    with pytest.raises(ValueError) as info:
        load_outcomes(path)
    assert str(info.value).startswith(f"{path}:1: invalid JSON: Exceeds the limit (4300")


@pytest.mark.parametrize("value", [-1, -0.5, float("nan"), float("inf"), float("-inf"), True, False, "0.1", None,
                                   [0.1]], ids=["-1", "-0.5", "nan", "inf", "-inf", "True", "False", "str", "None",
                                                "list"])
def test_each_control_value_keeps_its_words(value):
    row = _row(value)
    _refused(lambda: outcomes_from_rows([row]), COST + repr(row))


@pytest.mark.parametrize("row", [_tokens(), _tokens(0, 10 ** 12, ), _tokens(10 ** 6, 10 ** 6)],
                         ids=["input", "output", "the-sum"])
def test_a_token_form_cost_that_is_not_finite_is_refused_naming_the_row(row):
    registry = _registry(1e300, 1e300) if row["output_tokens"] == 10 ** 12 else (
        _registry(1.5e302, 1.5e302) if row["input_tokens"] == 10 ** 6 else _registry())
    model = registry.get(CHEAP)
    assert model.cost(row["input_tokens"], row["output_tokens"]) == float("inf")
    if row["input_tokens"] == 10 ** 6:
        assert 10 ** 6 * 1.5e302 < sys.float_info.max  # each side finite, their sum not
    _refused(lambda: outcomes_from_rows([row], registry), TOKENS + repr(row))
    rows = [r for r in _matrix() if r["model"] == CHEAP]
    rows[5] = dict(row, item=rows[5]["item"])
    _refused(lambda: outcomes_from_rows(rows, registry), TOKENS + repr(rows[5]))


def test_a_float_subclass_whose_float_is_no_cost_is_refused():
    value = _NanFloat(1.0)
    assert value == 1.0 and float(value) != float(value) and evaluate_module._is_cost(value)
    row = _row(value)
    _refused(lambda: outcomes_from_rows([row]), COST + repr(row))
    both = _row(value, slice=" bad")  # its cost before its slice (the Order item)
    _refused(lambda: outcomes_from_rows([both], slice_by="slice"), COST + repr(both))


def test_a_count_whose_product_is_below_0_is_refused():
    count = _NegativeProduct(1)
    registry = _registry(1.0, 1.0)
    assert registry.get(CHEAP).cost(count, 0) == -1e-06
    row = _tokens(count, 0)
    _refused(lambda: outcomes_from_rows([row], registry), TOKENS + repr(row))


def test_a_token_form_cost_of_inf_comes_before_a_repeat_and_a_later_row():
    # review iter-1156 should-fix 1: v1.1158 refused the repeat and the later row, returning the row
    first, second = _tokens(10 ** 6), _tokens()
    assert (first["task"], first["item"], first["model"]) == (second["task"], second["item"], second["model"])
    _refused(lambda: outcomes_from_rows([first, second], _registry()), TOKENS + repr(second))
    later = {"task": "t", "item": "q01", "model": CHEAP, "correct": 2, "cost_usd": 0.1}
    _refused(lambda: outcomes_from_rows([second, later], _registry()), TOKENS + repr(second))
    _refused(lambda: outcomes_from_rows([first, later], _registry()), "'correct' must be true or false: " + repr(later))


def test_inside_a_callers_except_the_refusal_holds_the_callers_exception():
    # review iter-1156 should-fix 2
    row = _row(10 ** 400)
    try:
        raise OverflowError("the caller's")
    except OverflowError as caller:
        with pytest.raises(ValueError) as info:
            outcomes_from_rows([row])
        assert info.value.__context__ is caller and str(info.value) == COST + repr(row)


def test_load_outcomes_and_evaluate_refuse_a_token_form_cost_of_inf(tmp_path):
    rows = _matrix()
    rows[2] = _tokens(item=rows[2]["item"])
    path = _write(tmp_path, rows)
    _refused(lambda: load_outcomes(path, _registry()), TOKENS + repr(rows[2]))
    registry = tmp_path / "models.json"
    registry.write_text(json.dumps({"models": [
        {"id": CHEAP, "family": "a", "price_in": 1e300, "price_out": 1.0, "context_window": 1000},
        {"id": BEST, "family": "a", "price_in": 1.0, "price_out": 1.0, "context_window": 1000}]}), encoding="utf-8")
    code, out, err = _run(["evaluate", "--outcomes", str(path), "--registry", str(registry)])
    # from v1.1202 (row REG4) the file is refused as it loads, its price_in above 1000000, so no loaded price
    # reaches the token-form inf refusal (4.1 v1.1202); the in-code registry above still does
    assert code == 2 and out == "" and err.startswith(f"error: {registry}: invalid model row ")
    assert err.endswith(": price_in must be at most 1000000 USD per 1M tokens, got 1e+300\n")


def test_a_route_with_items_per_call_is_checked_on_the_items_share():
    route = "a/cheap@x4"
    registry = Registry([Model(id=route, family="a", price_in=1e300, price_out=1.0, context_window=1000,
                               variant=Variant(name="x4", items_per_call=4))])
    assert registry.get(route).items_per_call == 4
    row = _tokens(model=route)
    _refused(lambda: outcomes_from_rows([row], registry), TOKENS + repr(row))
    [o] = outcomes_from_rows([_tokens(10 ** 6, model=route)], registry)
    assert o.cost_usd == 1e300 / 4


def test_a_finite_token_form_cost_is_taken():
    [o] = outcomes_from_rows([_tokens(10 ** 6)], _registry())
    assert o.cost_usd == 1e300
    [o] = outcomes_from_rows([_tokens(10 ** 6, 10 ** 6)], _registry(1e302, 5e301))
    assert o.cost_usd == (10 ** 6 * 1e302 + 10 ** 6 * 5e301) / 1_000_000


def test_the_order_of_the_checks():
    # a check v1.1158 made first keeps its words
    _refused(lambda: outcomes_from_rows([_row(10 ** 400, correct=2)]),
             "'correct' must be true or false: " + repr(_row(10 ** 400, correct=2)))
    cascade = {"task": "t", "item": "q00", "model": "a/cheap>a/best@format_ok", "correct": True, "cost_usd": 10 ** 400}
    _refused(lambda: outcomes_from_rows([cascade]), "a cascade row needs 'escalated' true or false: " + repr(cascade))
    _refused(lambda: outcomes_from_rows([dict(cascade, escalated=True)]),
             COST + repr(dict(cascade, escalated=True)))
    stray = _tokens(model="a/other")
    _refused(lambda: outcomes_from_rows([stray], _registry()), "token-form row needs a registry that has 'a/other'")
    negative = _tokens(-1)
    _refused(lambda: outcomes_from_rows([negative], _registry()), "token counts must be integers >= 0: " + repr(negative))
    # the cost before the slice: a row with both faults is refused for its cost
    both = _row(10 ** 400, slice=" bad")
    _refused(lambda: outcomes_from_rows([both], slice_by="slice"), COST + repr(both))
    both = _tokens(slice=" bad")
    _refused(lambda: outcomes_from_rows([both], _registry(), slice_by="slice"), TOKENS + repr(both))
    # a cost_usd is used and token counts are ignored (12.1), so a token-form fault beside it is not read
    with_counts = _row(0.5, input_tokens=10 ** 12, output_tokens=0)
    [o] = outcomes_from_rows([with_counts], _registry())
    assert o.cost_usd == 0.5


def test_evaluate_delegation_reads_no_cost_usd():
    source = inspect.getsource(delegation_module._row)
    assert "cost_usd" not in source
    row = {"task": "t", "item": "q00", "model": CHEAP, "correct": True, "input_tokens": 5, "output_tokens": 3,
           "cost_usd": 10 ** 400}
    assert delegation_module._row(row) == ("t", "q00", CHEAP, (True, 5, 3, None))


def test_the_code():
    source = inspect.getsource(evaluate_module._row_to_outcome)
    assert source.count("if not _is_cost(cost) or not _is_cost(cost := float(cost)):") == 1
    assert source.count("if not _is_cost(cost):") == 1 and "isfinite(cost)" not in source
    assert "isinstance(cost, bool)" not in source and "v1.1159" in source and "cost = float(cost)" not in source
    assert source.index("cost = model.cost(tin, tout) / model.items_per_call") < source.index(
        "if not _is_cost(cost):") < source.index("name = None if slice_by is None")
    assert "v1.1159" in evaluate_module._is_cost.__doc__


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1159 an outcome row's cost past a float's range "
                                                         "(row OUTC2, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1155s_in_4_1():
    # named test_the_block_ends_4_1_after_v1_1155s until v1.1178 (row SHOWN2), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_tier_prices_overflow_v1_1155.py): ")
    assert lines[end].startswith("- v1.1178 a model's prices and limits, `self_hosted_prices`, ")  # from v1.1178 (row SHOWN2)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.1 Model and Registry (`registry.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - Why 4.1 and not 12.1", "  - No major version",
        "  - Delegation rows", "  - Not in this version", "  - Unchanged", "  - Restated in place", "  - Code",
        "  - Tests (tests/test_outcome_cost_overflow_v1_1159.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_the_rule_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("`OverflowError: int too large to convert to float`", "`2 * 10**308` (309 digits)",
                  "`2**1024 - 2**970` (the least `int` that `float` refuses)", "`10**400` or `-10**400`",
                  "`10**308` and `2**1024 - 2**970 - 1` were taken as `1e+308` and `1.7976931348623157e+308`",
                  "a `price_in` of `1e300` and `input_tokens` of `10**12`", "`Outcome` of cost `inf`",
                  "`'cost_usd' must be a finite number >= 0: <row>`",
                  "`ValueError: " + TOKENS + "<row>`", "one `error:` line, exit 2 and nothing on stdout",
                  "`Exceeds the limit (4300) for integer string conversion`", "`<path>:<line>: invalid JSON: ...`",
                  "15,900 bytes of its 16,000-byte cap", "(row EVTOK1)", "row REG4's",
                  "`model_routing.__all__` keeps its 93 names", "tests/test_outcome_cost_overflow_v1_1159.py",
                  "`from v1.1159 (row OUTC2)`", "review iter-1156 must-fix 1", "review iter-1156 should-fix 1",
                  "review iter-1156 should-fix 2", "no matrix that `evaluate` scored at v1.1158",
                  "`__float__` returns NaN", "`__mul__` returns -1.0", "NaN or `-1e-06`"):
        assert text.count(words) >= 1, words
    row = _row(10 ** 400)
    with pytest.raises(ValueError) as info:
        outcomes_from_rows([row])
    assert str(info.value) == COST + repr(row) and COST.endswith(": ")
    assert "`" + COST + "<row>`" in text
    row = _tokens()
    with pytest.raises(ValueError) as info:
        outcomes_from_rows([row], _registry())
    assert str(info.value) == TOKENS + repr(row)


def test_the_12_1_not_in_this_version_item_is_restated_in_place():
    [item] = [x for x in _lines() if x.startswith("  - Not in this version: an item of `outcomes` that is no "
                                                  "`Outcome`, a `dict` say, still ends in an `AttributeError`; ")]
    assert item.endswith("and `evaluate` now refuses it in these words (row OUTC2; review iter-1137 should-fix 2; "
                         "from v1.1159 both rows are refused, 4.1 v1.1159; restated at v1.1159).")
    assert item.count("still raises `OverflowError` from `isfinite`") == 1


def test_the_changelog_holds_v1_1159_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1159_and_the_status_line_leads_with_it until v1.1160 (row EVTOK1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1159_and_its_clause_comes_second_in_the_status_line until v1.1163 (row STCNT3),
    # whose clause made v1.1159's the line's last, and
    # test_the_changelog_holds_v1_1159_and_its_clause_ends_the_status_line until v1.1164 (row STTOK1),
    # whose clause pushed v1.1159's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-46] == LINE
    assert line[-47].startswith("- v1.1158 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1159 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row EVTOK1); v1.1159, " not in status and CLAUSE not in status  # from v1.1164 (row STTOK1), whose clause pushed v1.1159's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row RW2b)" not in status and "; v1.1154, " not in status  # from v1.1204 (row CL1)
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
