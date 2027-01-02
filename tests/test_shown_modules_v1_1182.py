"""DESIGN 4.3 v1.1182 (row SHOWN12, with rows SHOWN6 and SHOWN7): every refusal of model_routing/registry.py,
evaluate.py, promotion.py, procedures.py and budget.py shows a value it names by `_shown`, 222 places that wrote it by
`!r` and 19 that wrote a checked value by `{}`, so a value of `10**5000`, or one whose `__repr__` raises, is refused in
its check's words, where the interpreter's digit-limit error, or the `repr`'s own, named nothing. Committed ahead of
the code (v1.1182 red commit). The delegation run is tests/test_delegation_eval.py's.
"""

import ast
import importlib
import sys
from datetime import date
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, Outcome, Registry, evaluate, outcomes_from_rows, paired_promotion, stats, tasks
from model_routing.procedures import ProcedureResult
from model_routing.registry import PriceTier, Variant
from test_delegation_eval import run as delegation_run

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PACKAGE = ROOT / "model_routing"
END = "; earlier versions are in CHANGELOG.md)"
LIMIT = getattr(sys, "get_int_max_str_digits", lambda: 0)()
HUGE = 10 ** LIMIT if LIMIT else None   # one digit past the running limit, so its repr raises
FIVE = ("registry.py", "evaluate.py", "promotion.py", "procedures.py", "budget.py")
LEAD = ("- v1.1182 every refusal of registry.py, evaluate.py, promotion.py, procedures.py and budget.py shows a value "
        "by `_shown` (row SHOWN12, ")
CLAUSE = ("v1.1182, spec, code and tests: every refusal of registry.py, evaluate.py, promotion.py, procedures.py and "
          "budget.py shows a value it names by `_shown`, so one of `10**5000` is refused in its check's words, where "
          "the interpreter's digit-limit error named nothing (row SHOWN12)")
LINE = ("- v1.1182 (2026-12-31): spec, code and tests (4.3, row SHOWN12, with rows SHOWN6 and SHOWN7). Every refusal of "
        "model_routing/registry.py, evaluate.py, promotion.py, procedures.py and budget.py shows a value it names by "
        "`_shown`, 222 places that wrote it by `!r` and 19 that wrote a checked value by `{}`, so a value of "
        "`10**5000`, or one whose `__repr__` raises, is refused in its check's words, where the interpreter's "
        "digit-limit error, or the `repr`'s own, named nothing; no command passes such a value, so every command's "
        "output is unchanged.")
MARK = "(4.3 v1.1182; restated at v1.1182, row SHOWN12)"
BASE = dict(id="v/a", family="v", price_in=1.0, price_out=2.0, context_window=8000)
IDS = ["anthropic/claude-opus-5.5", "anthropic/claude-haiku-5.5"]
OUTCOMES = [Outcome("judge", f"q{i:02d}", mid, i % 5 != 0, 0.001 if j == 0 else 0.01)
            for i in range(80) for j, mid in enumerate(IDS)]
CURRENT = {f"i{i}": True for i in range(40)}
SEEDS = "seeds must be distinct integers, got "
digits = pytest.mark.skipif(HUGE is None, reason="no int digit limit on this interpreter")


class Loud:
    def __repr__(self):
        raise RuntimeError("no repr")


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _raised(kind):
    return f"a value of type {kind} whose repr raised"


def _refused(call, text, error=ValueError):
    with pytest.raises(error) as info:
        call()
    assert info.value.args == (text,)
    return info.value


def _model(**kw):
    return Model(**{**BASE, **kw})


def _registry():
    return Registry.load(PACKAGE / "data" / "models.json")


def _module(name):
    return importlib.import_module("model_routing." + name[:-3])


# --- the syntax trees -----------------------------------------------------------------------------------------------

def _r_conversions(source):
    return sorted(node.lineno for node in ast.walk(ast.parse(source))
                  if isinstance(node, ast.FormattedValue) and node.conversion == ord("r"))


@pytest.mark.parametrize("name", FIVE + ("stats.py", "monitor.py"))
def test_no_module_of_the_seven_holds_an_r_conversion(name):
    assert _r_conversions((PACKAGE / name).read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("name", FIVE)
def test_each_module_shows_by_a_shown_that_falls_back_to_the_type_s_name(name):
    shown = _module(name)._shown
    assert shown in (tasks._shown, stats._shown)
    assert shown(Loud()) == _raised("Loud") and shown("a") == "'a'" and shown([2, 2]) == "[2, 2]"


# --- the folded rows' refusals ----------------------------------------------------------------------------------------

def _cases():
    """(name, call of the value, the message's words before it, the values it refuses: + is HUGE, - its negation,
    L an object whose repr raises, and the kind a list holding the value shows, or None)."""
    return [
        ("evaluate seeds", lambda v: evaluate(OUTCOMES, [0.7], seeds=[v, v], min_samples=10), SEEDS, "+-L", "list"),
        ("evaluate_delegation seeds", lambda v: delegation_run(seeds=[v, v]), SEEDS, "+-L", "list"),
        ("paired_promotion cheaper", lambda v: paired_promotion(CURRENT, dict(CURRENT), margin=0.1, cheaper=v),
         "cheaper must be true or false, got ", "+-L", None),
        ("paired_promotion alpha", lambda v: paired_promotion(CURRENT, dict(CURRENT), margin=0.1, alpha=v),
         "alpha must be a number strictly between 0 and 1, got ", "+-L", None),
        ("paired_promotion min_pairs", lambda v: paired_promotion(CURRENT, dict(CURRENT), margin=0.1, min_pairs=v),
         "min_pairs must be an integer of at least 1, got ", "-L", None),
        ("ProcedureResult tool_calls", lambda v: ProcedureResult("x", v, 0.0), "tool_calls must be an integer >= 0, got ",
         "-L", None),
        ("Model family", lambda v: _model(family=v),
         "model 'v/a': family must be a non-empty string with no white space at either end, got ", "+-L", None),
        ("Model pricing_basis", lambda v: _model(pricing_basis=v), "pricing_basis must be 'list' or 'self_hosted', got ",
         "+-L", None),
        ("Model deployment", lambda v: _model(deployment=v), "deployment must be 'api' or 'self_hosted', got ", "+-L",
         None),
        ("Model base_model", lambda v: _model(base_model=v), "base_model must be None or a non-empty string, got ",
         "+-L", None),
        ("Model regions", lambda v: _model(regions=v), "regions must be a tuple of non-empty strings, got ", "+-L", None),
        ("Model zero_data_retention", lambda v: _model(zero_data_retention=v),
         "zero_data_retention must be None or a bool, got ", "+-L", None),
        ("Model variant", lambda v: _model(variant=v), "variant must be None or a Variant, got ", "+-L", None),
        ("Model price_valid_until", lambda v: _model(price_valid_until=v),
         "price_valid_until must be a YYYY-MM-DD string, got ", "+-L", None),
        ("Model price_as_of", lambda v: _model(price_as_of=v), "price_as_of must be a YYYY-MM-DD string, got ", "+-L",
         None),
        ("Model price_tiers", lambda v: _model(price_tiers=v), "price_tiers must be a tuple of PriceTier, got ", "+-L",
         None),
        ("Model price_tiers entry", lambda v: _model(price_tiers=(v,)), "price_tiers must hold PriceTier values, got ",
         "+-L", None),
        ("PriceTier above_input_tokens", lambda v: PriceTier(v, 1.0, 2.0), "above_input_tokens must be an int >= 1, got ",
         "-L", None),
        ("Variant name", lambda v: Variant(v), "a variant name must match [A-Za-z0-9][A-Za-z0-9._-]*, got ", "+-L",
         None),
        ("Variant items_per_call", lambda v: Variant("v", items_per_call=v), "items_per_call must be an int >= 1, got ",
         "-L", None),
        ("Model.cost cached_input_tokens", lambda v: _model().cost(10, 10, cached_input_tokens=v),
         "cached_input_tokens must be an int >= 0, got ", "-L", None),
        ("Model.cost batch", lambda v: _model().cost(10, 10, batch=v), "batch must be a bool, got ", "+-L", None),
        ("stale_prices max_age_days", lambda v: _registry().stale_prices(date(2027, 1, 1), v),
         "max_age_days must be at least 0, got ", "-", None),
    ]


def _params(sign):
    return [c[0] for c in _cases() if sign in c[3]]


def _case(name):
    [case] = [c for c in _cases() if c[0] == name]
    return case


@digits
@pytest.mark.parametrize("name", _params("+"))
def test_a_value_past_the_digit_limit_is_refused_in_its_check_s_words(name):
    _, call, words, _, kind = _case(name)
    _refused(lambda: call(HUGE), words + _raised(kind or "int"))


@digits
@pytest.mark.parametrize("name", _params("-"))
def test_its_negation_is_refused_in_its_check_s_words(name):
    _, call, words, _, kind = _case(name)
    _refused(lambda: call(-HUGE), words + _raised(kind or "int"))


@pytest.mark.parametrize("name", _params("L"))
def test_a_value_whose_repr_raises_is_refused_in_its_check_s_words(name):
    _, call, words, _, kind = _case(name)
    _refused(lambda: call(Loud()), words + _raised(kind or "Loud"))


def _plain_cases(big):
    """The checked values the five modules wrote by `{}`, each refused with `big` in its place."""
    tier = PriceTier(big, 1.0, 2.0)
    batch_tier = PriceTier(big, 1.0, 2.0, batch_price_in=0.5, batch_price_out=1.0)
    raised = _raised("int")
    return [
        (lambda: _model(context_window=big, max_input_tokens=0),
         f"max_input_tokens must be None or an int from 1 to the context window {raised}, got 0"),
        (lambda: _model(price_tiers=(tier,)), f"price tier threshold {raised} is not below the context window 8000"),
        (lambda: _model(context_window=big * 10, price_tiers=(tier,), max_input_tokens=5),
         f"price tier threshold {raised} is not below max_input_tokens 5: no request could reach that tier"),
        (lambda: _model(context_window=big * 10, price_tiers=(tier, PriceTier(5, 1.0, 2.0))),
         f"price_tiers thresholds must rise strictly, got 5 after {raised}"),
        (lambda: _model(context_window=big * 10, price_tiers=(batch_tier,)),
         f"the tier above {raised} states batch rates and the model's batch_price_in is None: a batch call under the "
         "first threshold would have no stated rate"),
        (lambda: _model().cost(10, 10, cached_input_tokens=big),
         f"cached_input_tokens {raised} plus cache_write_tokens 0 is over input_tokens 10, which counts every input "
         "token of the call"),
        (lambda: evaluate(OUTCOMES, [0.7], seeds=[1, 2], min_samples=10, panel_oracle_k=big),
         f"panel_oracle_k {raised} is more than the 2 models that are no cascade"),
    ]


@digits
@pytest.mark.parametrize("index", range(7))
def test_a_checked_value_written_by_braces_is_shown_by_shown(index):
    call, text = _plain_cases(HUGE)[index]
    _refused(call, text)


@digits
@pytest.mark.parametrize("name", ["price_in", "price_out"])
def test_a_tier_price_past_the_digit_limit_is_refused_naming_the_field(name):
    prices = {"price_in": 1.0, "price_out": 2.0, name: HUGE}
    _refused(lambda: PriceTier(1000, prices["price_in"], prices["price_out"]),
             f"{name} must be a finite number >= 0, got {_raised('int')}")


@digits
def test_an_outcome_row_past_the_digit_limit_is_refused_in_its_words():
    row = {"task": "t", "item": "q00", "model": "a/cheap", "correct": True}
    _refused(lambda: outcomes_from_rows([dict(row, cost_usd=HUGE)]),
             "'cost_usd' must be a finite number >= 0: " + _raised("dict"))
    tokens = dict(row, model=IDS[1], input_tokens=HUGE, output_tokens=1)
    _refused(lambda: outcomes_from_rows([tokens], _registry()),
             "token counts must be integers from 0 to 2**53: " + _raised("dict"))


def _shown_cases():
    """Values ``repr`` shows, refused in their v1.1181 words."""
    return [
        (lambda: evaluate(OUTCOMES, [0.7], seeds=[2, 2], min_samples=10), SEEDS + "[2, 2]"),
        (lambda: ProcedureResult("x", -1, 0.0), "tool_calls must be an integer >= 0, got -1"),
        (lambda: paired_promotion(CURRENT, dict(CURRENT), margin=0.1, min_pairs=0),
         "min_pairs must be an integer of at least 1, got 0"),
        (lambda: _model(family=7),
         "model 'v/a': family must be a non-empty string with no white space at either end, got 7"),
        (lambda: _model(price_tiers=(PriceTier(9000, 1.0, 2.0),)),
         "price tier threshold 9000 is not below the context window 8000"),
        (lambda: _model().cost(20, 10, cached_input_tokens=30),
         "cached_input_tokens 30 plus cache_write_tokens 0 is over input_tokens 20, which counts every input token of "
         "the call"),
        (lambda: _registry().stale_prices(date(2027, 1, 1), -1), "max_age_days must be at least 0, got -1"),
        (lambda: PriceTier(1000, -1, 2.0), "price_in must be a finite number >= 0, got -1"),
    ]


@pytest.mark.parametrize("index", range(8))
def test_a_value_repr_shows_keeps_its_v1_1181_words(index):
    call, text = _shown_cases()[index]
    _refused(call, text)


def test_good_values_still_build_and_price():
    model = _model(price_tiers=(PriceTier(4000, 2.0, 4.0),), max_input_tokens=6000)
    assert model.cost(5000, 100) == (5000 * 2.0 + 100 * 4.0) / 1_000_000
    assert ProcedureResult("x", 2, 0.0).tool_calls == 2
    assert Variant("v", items_per_call=3).items_per_call == 3


# --- the code -------------------------------------------------------------------------------------------------------

def _source(name):
    return (PACKAGE / name).read_text(encoding="utf-8")


def test_the_plain_fields_are_shown_by_shown():
    registry = _source("registry.py")
    for text, n in (("{_shown(tier.above_input_tokens)}", 3), ("{_shown(previous)}", 3),
                    ("{_shown(self.context_window)}", 2), ("{_shown(cap)}", 2),
                    ('f"cached_input_tokens {_shown(cached_input_tokens)} plus cache_write_tokens "', 1),
                    ('f"{_shown(cache_write_tokens)} is over input_tokens {_shown(input_tokens)}, which counts "', 1),
                    ('f"max_age_days must be at least 0, got {_shown(max_age_days)}"', 1)):
        assert registry.count(text) == n, text
    evaluate_py = _source("evaluate.py")
    assert evaluate_py.count('f"seeds must be distinct integers, got {_shown(seeds)}"') == 1
    assert evaluate_py.count("panel_oracle_k {_shown(panel_oracle_k)} is more than") == 1
    assert evaluate_py.count("seed {_shown(seed)}: the calibration") == 2
    procedures = _source("procedures.py")
    assert procedures.count('f"{route}: {_shown(result.tool_calls)} tool calls are over "') == 1
    assert procedures.count('f"max_tool_calls {_shown(self.max_tool_calls)}"') == 1


def test_budget_py_keeps_its_lines_and_its_120_columns():
    from test_rate_limiter_key_v1_1195 import ADDED_V1_1195  # v1.1195 (row RL1): 4 lines, all budget.py
    lines = _source("budget.py").split("\n")
    from test_rate_limiter_model_v1_1199 import ADDED_V1_1199  # v1.1199 (row RL2): 5 lines, all budget.py
    assert len(lines) - 1 - ADDED_V1_1195 - ADDED_V1_1199 == 686 and max(len(x) for x in lines) <= 120  # from v1.1195 (row RL1) and v1.1199 (row RL2), the count less their lines (row L44)
    text = "\n".join(lines)
    for piece in ('raise ValueError(f"budget {_shown(self.name)} limit_usd must be above 0, got {_shown(self.limit_usd)}")',
                  'raise ValueError(f"budget {_shown(self.name)} mode must be one of {BUDGET_MODES}, got {_shown(self.mode)}")',
                  'f"got {_shown(self.task)}")', 'f"{_shown(allowed)} in the window")',
                  'f"but state different limits, {_shown(first_row)} and {_shown(row)}")'):
        assert text.count(piece) == 1, piece


def test_the_package_keeps_its_names_and_stays_under_the_readme_s_rounding():
    texts = [p.read_text(encoding="utf-8") for p in sorted(PACKAGE.glob("*.py"))]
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
    assert sum(len(t.splitlines()) for t in texts) - ADDED_V1_1189 - ADDED_V1_1190 - ADDED_V1_1191 - ADDED_V1_1193 - ADDED_V1_1194 - ADDED_V1_1195 - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_499  # from v1.1189 (row PROV1), v1.1190 (row IDX1), v1.1191 (row IDX2), v1.1193 (row REG2), v1.1194 (row EXCL2), v1.1195 (row RL1), v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)


# --- the spec -------------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1181s_in_4_3():
    # named test_the_block_ends_4_3_after_v1_1181s until v1.1183 (row SHOWN13), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_stats_monitor_shown_v1_1181.py): ")
    assert lines[end].startswith("- v1.1183 every refusal of router.py, executor.py, tasks.py, delegation_eval.py, "
                                 "delegation.py, cli.py and providers.py shows a value by `_shown` ")  # from v1.1183 (row SHOWN13)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Why one block", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_shown_modules_v1_1182.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_what_the_probe_and_the_tests_show():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    raised = _raised("int")
    for item in ("At 8860f404, by the slice's probe on 3.10.20", "`Exceeds the limit (4300) for integer string "
                 "conversion; use sys.set_int_max_str_digits() to increase the limit`",
                 "at 194 places inside a `raise` statement, registry.py 63, evaluate.py 49, promotion.py 33, "
                 "procedures.py 1 and budget.py 48", "so 222 places", "19 values a check had taken or refused",
                 "so 241 places in all", "in the first 22 of those calls",
                 f"`{SEEDS}a value of type list whose repr raised`",
                 f"`min_pairs must be an integer of at least 1, got {raised}`",
                 f"`tool_calls must be an integer >= 0, got {raised}`",
                 f"`regions must be a tuple of non-empty strings, got {raised}`",
                 f"`above_input_tokens must be an int >= 1, got {raised}`",
                 f"`max_input_tokens must be None or an int from 1 to the context window {raised}, got 0`",
                 f"`price tier threshold {raised} is not below the context window 8000`",
                 f"`batch must be a bool, got {raised}`", f"`max_age_days must be at least 0, got {raised}`",
                 "`cheaper must be true or false, got a value of type Loud whose repr raised`",
                 "Every message for a value `repr` shows keeps its v1.1181 bytes", "(row SHOWN13)",
                 "keeps its 93 names", "stays at 15,499 lines", "budget.py keeps its 686 lines",
                 "marked `from v1.1182 (row SHOWN12)`", "`test_the_block_follows_v1_1179s_in_4_3`",
                 "`test_one_digit_more_is_shown_by_shown_in_a_tier_as_in_a_models_own_price`",
                 "No other check, order or word changes.", "rows SHOWN6 (4.7 v1.1177's", "SHOWN7 (4.1 v1.1178's",
                 "only budget.py has a width rule (7 v1.1104)"):
        assert text.count(item) >= 1, item


@pytest.mark.parametrize("lead, words", [
    ("  - Messages: the refusal is v1.212's `ValueError`, ",
     "From v1.1182 the tier shows such a price by `_shown`, so it is refused as `price_in must be a finite number "
     ">= 0, got a value of type int whose repr raised` "),
    ("  - Messages: a `cost_usd` past a float's range gets the words any invalid cost gets, ",
     "From v1.1182 each row refusal of 12.1 shows the row by `_shown`, so such a row is refused in its words, "
     "`'cost_usd' must be a finite number >= 0: a value of type dict whose repr raised` "),
    ("  - Messages: a count above `2**53` is refused as `ValueError: token counts must be integers from 0 to 2**53: ",
     "From v1.1182 the row is shown by `_shown`, so such a count is refused as `token counts must be integers from 0 "
     "to 2**53: a value of type dict whose repr raised` "),
], ids=["4.1 v1.1155", "4.1 v1.1159", "4.2 v1.1160"])
def test_each_restated_item_ends_with_v1_1182s_words_and_its_mark(lead, words):
    [item] = [x for x in _lines() if x.startswith(lead)]
    assert item.endswith(" " + words + MARK + ".") and item.count(MARK) == 1
    assert "still raises the interpreter's own" not in item and "now raises the interpreter's own" not in item
    assert "of 12.1 does for such a row" not in item  # review iter-1182 nit 1: 4.1 v1.1159's says `did`
    assert item.count(" raised to v1.1181 the interpreter's own `ValueError`, ") + item.count(
        " raised from v1.1160 to v1.1181 the interpreter's own `ValueError`, ") == 1
    assert _no_dash(item) and len(item.encode("utf-8")) <= 6000


def test_v1_1159s_item_says_every_row_refusal_did_so_to_v1_1181():
    [item] = [x for x in _lines() if x.startswith("  - Messages: a `cost_usd` past a float's range gets the words ")]
    assert item.count("naming no row, as every row refusal of 12.1 did for such a row; only code") == 1  # nit 1


def test_the_mark_ends_the_three_items_and_the_block_names_it_once():
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count(MARK) == 4  # the three restated items and this block's Restated in place item
    assert text.count("marked " + MARK) == 1


def test_the_changelog_holds_v1_1182_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1182_and_the_status_line_leads_with_it until v1.1183 (row SHOWN13),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1182_and_its_clause_comes_second_in_the_status_line until v1.1186 (row PAIRTOK1),
    # whose clause made v1.1182's the line's last, and
    # test_the_changelog_holds_v1_1182_and_its_clause_ends_the_status_line until v1.1187 (row COMPTOK2),
    # whose clause pushed v1.1182's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-23] == LINE
    assert line[-24].startswith("- v1.1181 (2026-12-31): ")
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
    assert sum(x.startswith("- v1.1182 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SHOWN13); v1.1182, " not in status and CLAUSE not in status  # from v1.1187 (row COMPTOK2), whose clause pushed v1.1182's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row OVF1)" not in status and "; v1.1177, " not in status  # from v1.1204 (row CL1)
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
