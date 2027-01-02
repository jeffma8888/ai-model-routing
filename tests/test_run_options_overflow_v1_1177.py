"""DESIGN 4.7 v1.1177 (row OVF1, SCOUT iter 1140 probe): `evaluate`'s and `evaluate_delegation`'s bars and
`confidence`, `paired_promotion`'s `margin` and `ProcedureResult`'s `tool_cost_usd` refuse an `int` too large for a
float in their check's own words, the value shown by `_shown`, where `isfinite` raised `OverflowError`. Committed ahead
of the code (v1.1177 red commit).
"""

import importlib
import inspect
import math
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import Outcome, ProcedureResult, evaluate, paired_promotion
from model_routing import procedures, promotion

evaluate_module = importlib.import_module("model_routing.evaluate")  # the package's name is the function

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PACKAGE = ROOT / "model_routing"
END = "; earlier versions are in CHANGELOG.md)"
BIG = 10 ** 400
EDGE = 2 ** 1024 - 2 ** 970   # the least int float() refuses, written apart from the code
TOP = 2 ** 1024 - 2 ** 971    # the largest finite float's value
HUGE = 10 ** 5000             # its repr raises at the interpreter's default limit
PAST = [BIG, -BIG, EDGE]
LEAD = ("- v1.1177 numbers past a float's range in four checks (row OVF1, SCOUT iter 1140 probe; 12.3's checks, "
        "13.9, 4.5 and this section's `paired_promotion` item; 4.3 v1.1158): ")
CLAUSE = ("v1.1177, spec, code and tests: `evaluate`'s and `evaluate_delegation`'s bars and `confidence`, "
          "`paired_promotion`'s `margin` and `ProcedureResult`'s `tool_cost_usd` refuse an `int` too large for a "
          "float in their own words, the value shown by `_shown`, where `isfinite` raised `OverflowError` (row OVF1)")
LINE = ("- v1.1177 (2026-12-30): spec, code and tests (4.7, row OVF1). `evaluate`'s and `evaluate_delegation`'s bars "
        "and `confidence`, `paired_promotion`'s `margin` and `ProcedureResult`'s `tool_cost_usd` refuse an `int` too "
        "large for a float, such as `10**400`, in their check's own words, the value shown by `_shown`, where "
        "`isfinite` raised `OverflowError`; no command passes such a value, so every command's output is unchanged.")
MARK = ("stored as a `float` (from v1.1177 an `int` too large for a float is none, 4.7 v1.1177; restated at v1.1177, "
        "row OVF1);")
BARS = "bars must be distinct finite numbers in [0, 1], got "
CONF = "confidence must be a finite number in (0, 1), got "
MARGIN = "margin must be a number in [0, 1), got "
COST = "tool_cost_usd must be a finite number >= 0, got "


class Loud(int):
    """An int whose repr raises, as one of more digits than the interpreter's limit does."""

    def __repr__(self):
        raise RuntimeError("no repr")


class InfInt(int):
    """An int whose float is inf (review iter-1176 must-fix 1)."""

    def __float__(self):
        return float("inf")


class TrueNan(float):
    """A float holding NaN whose comparisons all give True."""

    def __lt__(self, other):
        return True

    __le__ = __gt__ = __ge__ = __lt__


class ZeroInt(int):
    """An int whose float is 0.0, whatever its value."""

    def __float__(self):
        return 0.0


class Opaque:
    def __repr__(self):
        raise RuntimeError("no repr")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _refused(call, text):
    with pytest.raises(ValueError) as info:
        call()
    assert str(info.value) == text
    return info.value


def _shown(value):
    """`_shown`'s text, written apart from the code."""
    try:
        return repr(value)
    except Exception:
        return f"a value of type {type(value).__name__} whose repr raised"


OUTCOMES = [Outcome("judge", f"q{i:02d}", model, i % 5 != 0, 0.001 if j == 0 else 0.01)
            for i in range(80) for j, model in enumerate(("anthropic/claude-opus-5.5", "anthropic/claude-haiku-5.5"))]


def _evaluate(**kw):
    args = {"bars": [0.7], "seeds": range(2), "min_samples": 10}
    args.update(kw)
    return evaluate(OUTCOMES, **args)


def _delegation(**kw):
    from test_delegation_eval import run  # its hand-checked matrix and registry
    return run(**kw)


RUNS = {"evaluate": _evaluate, "evaluate_delegation": _delegation}
SHARED = {f"i{i}": True for i in range(40)}


# --- the float's edge, by a check written apart from the code ----------------------------------------------------

def test_the_edge_is_the_least_int_float_refuses_and_the_one_below_it_is_the_largest_float():
    with pytest.raises(OverflowError):
        float(EDGE)
    assert float(EDGE - 1) == float(TOP) == sys.float_info.max
    with pytest.raises(OverflowError):
        math.isfinite(EDGE)


# --- evaluate and evaluate_delegation ------------------------------------------------------------------------------

@pytest.mark.parametrize("run", sorted(RUNS))
@pytest.mark.parametrize("value", PAST, ids=["10**400", "-10**400", "edge"])
def test_a_bar_too_large_for_a_float_is_refused_in_the_bars_words(run, value):
    _refused(lambda: RUNS[run](bars=[value]), BARS + "[" + repr(value) + "]")
    _refused(lambda: RUNS[run](bars=[0.5, value]), BARS + "[0.5, " + repr(value) + "]")


@pytest.mark.parametrize("run", sorted(RUNS))
@pytest.mark.parametrize("value", PAST, ids=["10**400", "-10**400", "edge"])
def test_a_confidence_too_large_for_a_float_is_refused_in_its_words(run, value):
    _refused(lambda: RUNS[run](confidence=value), CONF + repr(value))


@pytest.mark.parametrize("run", sorted(RUNS))
@pytest.mark.parametrize("value", [HUGE, -HUGE, Loud(BIG), Opaque()], ids=["10**5000", "-10**5000", "loud", "opaque"])
def test_a_value_whose_repr_raises_is_shown_by_shown(run, value):
    assert _shown(value) == f"a value of type {type(value).__name__} whose repr raised"
    _refused(lambda: RUNS[run](bars=[value]), BARS + "a value of type list whose repr raised")
    _refused(lambda: RUNS[run](confidence=value), CONF + _shown(value))


@pytest.mark.parametrize("run", sorted(RUNS))
@pytest.mark.parametrize("bars", [[2], [-1], [float("nan")], [float("inf")], [True], ["0.5"], [0.5, 0.5], (2, 0.5)],
                         ids=["2", "-1", "nan", "inf", "true", "str", "repeated", "tuple"])
def test_the_bars_controls_keep_their_v1_1176_words(run, bars):
    _refused(lambda: RUNS[run](bars=bars), BARS + f"{list(bars)}")  # bars are listed before the check


@pytest.mark.parametrize("run", sorted(RUNS))
@pytest.mark.parametrize("value", [2, 0, 1, -1, float("nan"), float("inf"), -float("inf"), True, "0.9", None],
                         ids=["2", "0", "1", "-1", "nan", "inf", "-inf", "true", "str", "none"])
def test_the_confidence_controls_keep_their_v1_1176_words(run, value):
    _refused(lambda: RUNS[run](confidence=value), CONF + f"{value!r}")


def test_ints_at_the_ends_pass_the_run_options_exactly():
    assert evaluate_module._check_run_options([0, 1, 0.5], [0], ["cost_effective"], 1, 0.5, 0.5) is None
    assert evaluate_module._check_run_options([0.7], [0], ["cost_blind"], 1, 0.999999, 0.5) is None
    assert _evaluate()["config"]["bars"] == [0.7]
    assert _delegation()["config"]["bars"] == [0.4]


def test_the_check_order_is_kept():
    _refused(lambda: _evaluate(bars=[BIG], confidence=BIG), BARS + "[" + repr(BIG) + "]")
    with pytest.raises(ValueError, match="^seeds must be distinct integers"):
        _evaluate(seeds=[], confidence=BIG)
    _refused(lambda: _evaluate(min_samples=0, confidence=BIG), "min_samples must be an integer >= 1, got 0")


# --- paired_promotion ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", PAST + [HUGE, Loud(BIG), Opaque()],
                         ids=["10**400", "-10**400", "edge", "10**5000", "loud", "opaque"])
def test_a_margin_too_large_for_a_float_is_refused_in_its_words(value):
    _refused(lambda: paired_promotion(SHARED, dict(SHARED), margin=value), MARGIN + _shown(value))


@pytest.mark.parametrize("value", [2, 1, -1, float("nan"), float("inf"), -float("inf"), True, "0.1", None],
                         ids=["2", "1", "-1", "nan", "inf", "-inf", "true", "str", "none"])
def test_the_margin_controls_keep_their_v1_1176_words(value):
    _refused(lambda: paired_promotion(SHARED, dict(SHARED), margin=value), MARGIN + f"{value!r}")


def test_a_margin_in_range_is_taken_and_alpha_keeps_its_words():
    assert paired_promotion(SHARED, dict(SHARED), margin=0).margin == 0.0
    assert type(paired_promotion(SHARED, dict(SHARED), margin=0).margin) is float
    assert paired_promotion(SHARED, dict(SHARED), margin=0.5).margin == 0.5
    _refused(lambda: paired_promotion(SHARED, dict(SHARED), margin=0.1, alpha=BIG),
             "alpha must be a number strictly between 0 and 1, got " + repr(BIG))
    _refused(lambda: paired_promotion(SHARED, dict(SHARED), margin=BIG, alpha=BIG), MARGIN + repr(BIG))


# --- ProcedureResult -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", PAST + [HUGE, -HUGE, Loud(BIG), Opaque()],
                         ids=["10**400", "-10**400", "edge", "10**5000", "-10**5000", "loud", "opaque"])
def test_a_tool_cost_too_large_for_a_float_is_refused_in_its_words(value):
    _refused(lambda: ProcedureResult("x", 0, value), COST + _shown(value))


@pytest.mark.parametrize("value", [-1, -0.5, float("nan"), float("inf"), -float("inf"), True, "1", None],
                         ids=["-1", "-0.5", "nan", "inf", "-inf", "true", "str", "none"])
def test_the_tool_cost_controls_keep_their_v1_1176_words(value):
    _refused(lambda: ProcedureResult("x", 0, value), COST + f"{value!r}")


@pytest.mark.parametrize("value, stored", [(EDGE - 1, sys.float_info.max), (TOP, sys.float_info.max),
                                           (2 ** 1023, 8.98846567431158e+307), (sys.float_info.max, sys.float_info.max),
                                           (0, 0.0), (3, 3.0), (0.25, 0.25), (-0.0, -0.0)],
                         ids=["edge-1", "top", "2**1023", "max-float", "0", "3", "quarter", "minus-zero"])
def test_every_cost_a_float_holds_is_taken_and_stored_as_that_float(value, stored):
    result = ProcedureResult("x", 0, value)
    assert type(result.tool_cost_usd) is float and result.tool_cost_usd == stored
    assert math.copysign(1.0, result.tool_cost_usd) == math.copysign(1.0, stored)  # review iter-1176 nit 1


# --- subclasses: each check keeps its v1.1176 outcome where isfinite returned (review iter-1176 must-fix 1) ---

@pytest.mark.parametrize("run", sorted(RUNS))
@pytest.mark.parametrize("value, shown", [(InfInt(0), "0"), (TrueNan("nan"), "nan"), (ZeroInt(BIG), repr(BIG))],
                         ids=["inf-int", "true-nan", "zero-int"])
def test_a_subclass_bar_or_confidence_is_refused_as_at_v1_1176(run, value, shown):
    _refused(lambda: RUNS[run](bars=[value]), BARS + "[" + shown + "]")
    _refused(lambda: RUNS[run](confidence=value), CONF + shown)


@pytest.mark.parametrize("value, shown", [(InfInt(0), "0"), (TrueNan("nan"), "nan"), (ZeroInt(BIG), repr(BIG))],
                         ids=["inf-int", "true-nan", "zero-int"])
def test_a_subclass_margin_is_refused_as_at_v1_1176(value, shown):
    _refused(lambda: paired_promotion(SHARED, dict(SHARED), margin=value), MARGIN + shown)


@pytest.mark.parametrize("value, shown", [(InfInt(0), "0"), (TrueNan("nan"), "nan")], ids=["inf-int", "true-nan"])
def test_a_subclass_cost_that_is_not_finite_is_refused_as_at_v1_1176(value, shown):
    _refused(lambda: ProcedureResult("x", 0, value), COST + shown)


def test_an_int_subclass_whose_float_is_finite_is_taken_as_a_cost_as_at_v1_1176():
    result = ProcedureResult("x", 0, ZeroInt(BIG))
    assert type(result.tool_cost_usd) is float and result.tool_cost_usd == 0.0


@pytest.mark.parametrize("value, finite", [(0, True), (1, True), (0.5, True), (-0.0, True), (-3, True),
                                            (EDGE - 1, True), (sys.float_info.max, True), (BIG, False),
                                            (-BIG, False), (EDGE, False), (-EDGE, False), (HUGE, False),
                                            (float("nan"), False), (float("inf"), False), (-float("inf"), False),
                                            (True, False), (False, False), ("1", False), (None, False),
                                            (InfInt(0), False), (TrueNan("nan"), False), (ZeroInt(BIG), True)],
                         ids=["0", "1", "half", "minus-zero", "-3", "edge-1", "max-float", "10**400",
                              "-10**400", "edge", "-edge", "10**5000", "nan", "inf", "-inf", "true", "false",
                              "str", "none", "inf-int", "true-nan", "zero-int"])
def test_finite_number_is_isfinite_on_an_int_or_float_and_false_where_it_overflows(value, finite):
    assert model_routing.tasks._finite_number(value) is finite


def test_finite_number_lets_any_other_error_of_a_float_conversion_through():
    class Broken(int):
        def __float__(self):
            raise RuntimeError("no float")

    with pytest.raises(RuntimeError, match="^no float$"):
        model_routing.tasks._finite_number(Broken(0))


# --- the code ------------------------------------------------------------------------------------------------------

def test_the_run_options_test_by_finite_number_and_show_by_shown():
    source = inspect.getsource(evaluate_module._check_run_options)
    assert "isfinite" not in source and "_real_in_unit" not in source
    assert "not _finite_number(b) or not 0.0 <= b <= 1.0" in source
    assert "not _finite_number(confidence) or not 0.0 < confidence < 1.0" in source
    assert "got {_shown(bars)}" in source and "got {_shown(confidence)}" in source
    assert evaluate_module._finite_number is model_routing.tasks._finite_number


def test_paired_promotion_tests_margin_by_finite_number_and_shows_it_by_shown():
    source = inspect.getsource(promotion.paired_promotion)
    assert "isfinite(margin)" not in source and "got {_shown(margin)}" in source
    assert "not _finite_number(margin) or not 0 <= margin < 1" in source
    assert promotion._finite_number is model_routing.tasks._finite_number
    assert promotion._shown is model_routing.stats._shown


def test_procedure_result_tests_the_cost_by_finite_number():
    source = inspect.getsource(procedures)
    assert "isfinite" not in source and "import math\n" not in source
    post_init = inspect.getsource(ProcedureResult.__post_init__)
    assert "not _finite_number(cost) or cost < 0" in post_init and "got {_shown(cost)}" in post_init
    assert procedures._finite_number is model_routing.tasks._finite_number
    assert procedures._shown is model_routing.tasks._shown


def test_the_package_holds_thirty_one_isfinite_lines_and_stays_under_the_readme_s_rounding():
    texts = [p.read_text(encoding="utf-8") for p in sorted(PACKAGE.glob("*.py"))]
    assert sum(1 for t in texts for line in t.splitlines() if "isfinite(" in line) == 31
    helper = inspect.getsource(model_routing.tasks._finite_number)
    assert len(helper.splitlines()) == 5 and helper.count("math.isfinite(value)") == 1
    assert "    except OverflowError:" in helper
    assert len(model_routing.__all__) == 93
    from test_provider_args_v1_1189 import ADDED_V1_1189  # v1.1189 (row PROV1): 44 lines, all providers.py
    from test_executor_count_index_v1_1190 import ADDED_V1_1190  # v1.1190 (row IDX1): 5 lines, all executor.py
    from test_pair_sum_index_v1_1191 import ADDED_V1_1191  # v1.1191 (row IDX2): 3 lines, all executor.py
    from test_model_id_v1_1193 import ADDED_V1_1193  # v1.1193 (row REG2): 20 lines, registry.py and router.py
    from test_exclude_padded_v1_1194 import ADDED_V1_1194  # v1.1194 (row EXCL2): 5 lines, all router.py
    from test_rate_limiter_key_v1_1195 import ADDED_V1_1195  # v1.1195 (row RL1): 4 lines, all budget.py
    from test_workflow_step_route_v1_1196 import ADDED_V1_1196  # v1.1196 (row WFSTEP1): 7 lines, all stats.py
    from test_promote_exclude_v1_1197 import ADDED_V1_1197  # v1.1197 (row PROMEX1): 2 lines, all cli.py
    from test_promote_combination_v1_1198 import ADDED_V1_1198  # v1.1198 (row PROMCOMB1): 5 lines, all cli.py
    from test_rate_limiter_model_v1_1199 import ADDED_V1_1199  # v1.1199 (row RL2): 5 lines, all budget.py
    from test_stats_model_keys_v1_1200 import ADDED_V1_1200  # v1.1200 (row STATSKEY1): 12 lines, all stats.py
    from test_session_route_v1_1201 import ADDED_V1_1201  # v1.1201 (row SESS4): 5 lines, all router.py
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert sum(len(t.splitlines()) for t in texts) - ADDED_V1_1189 - ADDED_V1_1190 - ADDED_V1_1191 - ADDED_V1_1193 - ADDED_V1_1194 - ADDED_V1_1195 - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 < 15_500  # from v1.1189 (row PROV1), v1.1190 (row IDX1), v1.1191 (row IDX2), v1.1193 (row REG2), v1.1194 (row EXCL2), v1.1195 (row RL1), v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)


# --- the spec ------------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_743s_item_and_comes_before_4_7s_not_in_this_version_item():
    lines, at, end = _block()
    assert lines[at - 1].startswith("- v1.743 (row CHAIN4a, 4.8 v1.743): ")
    assert lines[end].startswith("- Not in this version: the labeled file's hash and a file of per-item outcomes ")
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.7 Promotion checks (`promotion.py`, v1.601, row GATE1a)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Order", "  - No major version", "  - Not in this version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_run_options_overflow_v1_1177.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_what_the_probe_and_the_tests_show():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("`OverflowError: int too large to convert to float`", "At 59a2519d, by the slice's probe on 3.10",
                 "`bars must be distinct finite numbers in [0, 1], got [2]`",
                 "`confidence must be a finite number in (0, 1), got 2`", "`margin must be a number in [0, 1), got 2`",
                 "`tool_cost_usd must be a finite number >= 0, got -1`", "`8.98846567431158e+307`",
                 "`2**1024 - 2**970`, the least `int` that `float` refuses (4.3 v1.1158)", "`_finite_number`",
                 "(review iter-1176 must-fix 1)", "`a value of type list whose repr raised`",
                 "of the 31 lines by `rg -n 'isfinite[(]' model_routing/` (34 at v1.1176", "(row SHOWN6)",
                 "one is `_finite_number`'s own", "stored as 0.0", "stays at 15,499 lines",
                 "(10 v1.1071)", "keeps its 93 names"):
        assert text.count(item) >= 1, item


def test_the_restated_procedure_result_item_holds_its_v1_1177_mark_once():
    lines = _lines()
    [item] = [x for x in lines if x.startswith("- `@dataclass(frozen=True) class ProcedureResult`: ")]
    assert item.count(MARK) == 1
    assert "\n".join(lines).count("restated at v1.1177, row OVF1") == 2  # the mark and 4.7's item naming it
    assert "\n".join(lines).count("marked restated at v1.1177, row OVF1") == 1


def test_12_3_keeps_its_bytes_under_its_cap():
    design = DESIGN.read_text(encoding="utf-8")
    sub = design.split("\n### 12.3 ", 1)[1].split("\n### ", 1)[0]
    assert len(("### 12.3 " + sub).encode("utf-8")) <= 16_000
    assert "v1.1177" not in sub


def test_the_changelog_holds_v1_1177_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1177_and_the_status_line_leads_with_it until v1.1178 (row SHOWN2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1177_and_its_clause_comes_second_in_the_status_line until v1.1181 (row SHOWN11),
    # whose clause made v1.1177's the line's last, and
    # test_the_changelog_holds_v1_1177_and_its_clause_ends_the_status_line until v1.1182 (row SHOWN12),
    # whose clause pushed v1.1177's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-28] == LINE
    assert line[-29].startswith("- v1.1176 (2026-12-30): ")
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
    assert sum(x.startswith("- v1.1177 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SHOWN2); v1.1177, " not in status and CLAUSE not in status  # from v1.1182 (row SHOWN12), whose clause pushed v1.1177's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row DELOVF2)" not in status and "; v1.1172, " not in status  # from v1.1204 (row CL1)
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
