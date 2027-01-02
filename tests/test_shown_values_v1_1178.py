"""DESIGN 4.1 v1.1178 (row SHOWN2, SCOUT iter 1150 and iter 1170 probes): `Model`'s price and limit checks,
`self_hosted_prices`, a budget's amounts (`_amount`) and `Procedure` show a refused value by tasks.py's `_shown`, so a
value of `10**5000`, or one whose `__repr__` raises, is refused as the `ValueError` naming the field, where the
interpreter's digit-limit error, or the `repr`'s own, named nothing. Committed ahead of the code (v1.1178 red commit).
"""

import enum
import inspect
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import Budget, BudgetLedger, Model, Procedure, self_hosted_prices
from model_routing import budget, procedures, registry

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PACKAGE = ROOT / "model_routing"
END = "; earlier versions are in CHANGELOG.md)"
LIMIT = getattr(sys, "get_int_max_str_digits", lambda: 0)()
HUGE = 10 ** LIMIT if LIMIT else None   # one digit past the running limit, so its repr raises
LEAD = ("- v1.1178 a model's prices and limits, `self_hosted_prices`, a budget's amounts and a procedure's values "
        "shown by `_shown` (row SHOWN2, SCOUT iter 1150 and iter 1170 probes; ")
CLAUSE = ("v1.1178, spec, code and tests: `Model`'s price and limit checks, `self_hosted_prices`, a budget's amounts "
          "and `Procedure` show a refused value by `_shown`, so one of `10**5000` is refused naming the field, where "
          "the interpreter's digit-limit error named nothing (row SHOWN2)")
LINE = ("- v1.1178 (2026-12-30): spec, code and tests (4.1, row SHOWN2). `Model`'s price and limit checks, "
        "`self_hosted_prices`, a budget's amounts and `Procedure` show a refused value by `_shown`, so a value of "
        "`10**5000`, or one whose `__repr__` raises, is refused as the `ValueError` naming the field, where the "
        "interpreter's digit-limit error, or the `repr`'s own, named nothing; no command passes such a value, so every "
        "command's output is unchanged.")
EXACTLY = "a procedure names a model exactly when max_model_calls is above 0, got model "
MODEL_WORDS = "procedure model must be None or a registry route ID without '+', whitespace or a 'proc:' start, got "
NAME_WORDS = "must match [A-Za-z0-9][A-Za-z0-9._-]*, got "
needs_limit = pytest.mark.skipif(not LIMIT, reason="no digit limit: every int's repr returns")


class Loud(int):
    """An int whose repr raises, as one of more digits than the interpreter's limit does."""

    def __repr__(self):
        raise RuntimeError("no repr")


class LoudFloat(float):
    def __repr__(self):
        raise RuntimeError("no repr")


class LoudStr(str):
    def __repr__(self):
        raise RuntimeError("no repr")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _shown(value):
    """`_shown`'s text, written apart from the code."""
    try:
        return repr(value)
    except Exception:
        return f"a value of type {type(value).__name__} whose repr raised"


def _refused(call, text):
    with pytest.raises(ValueError) as info:
        call()
    assert str(info.value) == text
    return info.value


def _model(**kw):
    args = dict(id="a/b", family="a", price_in=1.0, price_out=2.0, context_window=1000)
    args.update(kw)
    return Model(**args)


BATCH = {"batch_price_in": 1.0, "batch_price_out": 1.0}
# (label, call of the value, the words before it, the words after it)
SITES = [
    ("context_window", lambda v: _model(context_window=v), "context_window must be an int >= 1, got ", ""),
    ("price_in", lambda v: _model(price_in=v), "price_in must be a finite number >= 0, got ", ""),
    ("price_out", lambda v: _model(price_out=v), "price_out must be a finite number >= 0, got ", ""),
    ("price_cached_in", lambda v: _model(price_cached_in=v),
     "price_cached_in must be None or a finite number >= 0, got ", ""),
    ("price_cache_write", lambda v: _model(price_cache_write=v),
     "price_cache_write must be None or a finite number >= 0, got ", ""),
    ("batch_price_in", lambda v: _model(batch_price_in=v, batch_price_out=1.0),
     "batch_price_in must be None or a finite number >= 0, got ", ""),
    ("batch_price_out", lambda v: _model(batch_price_in=1.0, batch_price_out=v),
     "batch_price_out must be None or a finite number >= 0, got ", ""),
    ("batch_price_in alone", lambda v: _model(batch_price_in=v),
     "batch_price_in and batch_price_out are set together or not at all, got ", " and None"),
    ("batch_price_cached_in", lambda v: _model(batch_price_cached_in=v, price_cached_in=0.5, **BATCH),
     "batch_price_cached_in must be None or a finite number >= 0, got ", ""),
    ("batch_price_cache_write", lambda v: _model(batch_price_cache_write=v, price_cache_write=0.5, **BATCH),
     "batch_price_cache_write must be None or a finite number >= 0, got ", ""),
    ("cache_ttl_s", lambda v: _model(cache_ttl_s=v),
     "cache_ttl_s must be None or a finite number of seconds above 0, got ", ""),
    ("max_input_tokens", lambda v: _model(max_input_tokens=v),
     "max_input_tokens must be None or an int from 1 to the context window 1000, got ", ""),
    ("rpm_limit", lambda v: _model(rpm_limit=v), "rpm_limit must be None or an int from 1 to 2**53, got ", ""),
    ("tpm_limit", lambda v: _model(tpm_limit=v), "tpm_limit must be None or an int from 1 to 2**53, got ", ""),
    ("usd_per_hour", lambda v: self_hosted_prices(v, 1e6, 1e6, 0.5, 0.5),
     "usd_per_hour must be a finite number >= 0, got ", ""),
    ("tokens_per_hour_in", lambda v: self_hosted_prices(1.0, v, 1e6, 0.5, 0.5),
     "tokens_per_hour_in must be a finite number >= 0, got ", ""),
    ("tokens_per_hour_out", lambda v: self_hosted_prices(1.0, 1e6, v, 0.5, 0.5),
     "tokens_per_hour_out must be a finite number >= 0, got ", ""),
    ("utilization", lambda v: self_hosted_prices(1.0, 1e6, 1e6, v, 0.5),
     "utilization must be a finite number >= 0, got ", ""),
    ("input_cost_share", lambda v: self_hosted_prices(1.0, 1e6, 1e6, 0.5, v),
     "input_cost_share must be a finite number >= 0, got ", ""),
    ("estimate_usd", lambda v: BudgetLedger([Budget("b", 10.0, "warn")]).reserve("t", {}, v),
     "estimate_usd must be a finite number >= 0, got ", ""),
    ("bound_usd", lambda v: BudgetLedger([Budget("b", 10.0, "warn")]).reserve("t", {}, 0.1, bound_usd=v),
     "bound_usd must be a finite number >= 0, got ", ""),
    ("charge cost_usd", lambda v: BudgetLedger([Budget("b", 10.0, "warn")]).charge("t", {}, v),
     "cost_usd must be a finite number >= 0, got ", ""),
    ("max_model_calls", lambda v: Procedure("p", "1", len, max_model_calls=v, max_tool_calls=1),
     "max_model_calls must be an integer >= 0, got ", ""),
    ("max_tool_calls", lambda v: Procedure("p", "1", len, max_model_calls=0, max_tool_calls=v),
     "max_tool_calls must be an integer >= 0, got ", ""),
    ("model", lambda v: Procedure("p", "1", len, max_model_calls=1, max_tool_calls=1, model=v), MODEL_WORDS, ""),
]
TAKEN_LARGE = ("context_window", "max_model_calls", "max_tool_calls")   # an int >= 1 or >= 0 at any size is taken


def _settle(v):
    ledger = BudgetLedger([Budget("b", 10.0, "warn")])
    hold = ledger.reserve("t", {}, 0.1)
    return ledger.settle(hold, v)


# --- a value whose repr raises ----------------------------------------------------------------------------------

@needs_limit
@pytest.mark.parametrize("label, call, before, after", [s for s in SITES if s[0] not in TAKEN_LARGE],
                         ids=[s[0] for s in SITES if s[0] not in TAKEN_LARGE])
def test_a_value_past_the_digit_limit_is_refused_naming_the_field(label, call, before, after):
    _refused(lambda: call(HUGE), before + "a value of type int whose repr raised" + after)


@needs_limit
@pytest.mark.parametrize("label, call, before, after", SITES, ids=[s[0] for s in SITES])
def test_its_negation_is_refused_naming_the_field(label, call, before, after):
    _refused(lambda: call(-HUGE), before + "a value of type int whose repr raised" + after)


@needs_limit
def test_a_settled_cost_past_the_digit_limit_is_refused_naming_it():
    for value in (HUGE, -HUGE):
        _refused(lambda: _settle(value), "cost_usd must be a finite number >= 0, got a value of type int whose repr "
                                         "raised")


@needs_limit
def test_a_budget_limit_past_the_digit_limit_is_refused_naming_the_budget():
    _refused(lambda: Budget("b", HUGE, "warn"),
             "budget 'b' limit_usd must be a finite number >= 0, got a value of type int whose repr raised")
    _refused(lambda: Budget("b", -HUGE, "warn"),   # 4.6 v1.1109's words, kept
             "budget 'b' limit_usd must be above 0, got a value of type int whose repr raised")


@needs_limit
def test_a_model_call_bound_past_the_digit_limit_with_no_model_is_refused_in_the_model_call_words():
    _refused(lambda: Procedure("p", "1", len, max_model_calls=HUGE, max_tool_calls=1),
             EXACTLY + "None and max_model_calls a value of type int whose repr raised")
    assert Procedure("p", "1", len, max_model_calls=0, max_tool_calls=HUGE).max_tool_calls == HUGE  # taken


@pytest.mark.parametrize("label, call, before, after", SITES, ids=[s[0] for s in SITES])
def test_a_value_whose_repr_raises_is_refused_as_a_value_error(label, call, before, after):
    value = Loud(-1)
    info = _refused(lambda: call(value), before + "a value of type Loud whose repr raised" + after)
    assert info.__context__ is None  # the repr's error stays inside _shown (review iter-1177 nit 1)


@pytest.mark.parametrize("label, call, before, after", [s for s in SITES if s[0] not in (
    "max_input_tokens", "rpm_limit", "tpm_limit", "max_model_calls", "max_tool_calls", "model")],
    ids=[s[0] for s in SITES if s[0] not in (
        "max_input_tokens", "rpm_limit", "tpm_limit", "max_model_calls", "max_tool_calls", "model")])
def test_a_float_whose_repr_raises_is_refused_as_a_value_error(label, call, before, after):
    _refused(lambda: call(LoudFloat(-1.0)), before + "a value of type LoudFloat whose repr raised" + after)


def test_the_other_refusals_of_values_that_pass_the_finite_check_show_them_by_shown():
    loud = "a value of type Loud whose repr raised"
    _refused(lambda: self_hosted_prices(1.0, Loud(0), 1e6, 0.5, 0.5), "tokens_per_hour_in must be above 0, got " + loud)
    _refused(lambda: self_hosted_prices(1.0, 1e6, Loud(0), 0.5, 0.5), "tokens_per_hour_out must be above 0, got " + loud)
    _refused(lambda: self_hosted_prices(1.0, 1e6, 1e6, Loud(2), 0.5), "utilization must be in (0, 1], got " + loud)
    _refused(lambda: self_hosted_prices(1.0, 1e6, 1e6, 0.5, Loud(2)), "input_cost_share must be in [0, 1], got " + loud)
    _refused(lambda: Budget("b", Loud(0), "warn"), "budget 'b' limit_usd must be above 0, got " + loud)
    _refused(lambda: _model(batch_price_out=Loud(1)),
             "batch_price_in and batch_price_out are set together or not at all, got None and " + loud)
    _refused(lambda: _settle(Loud(-1)), "cost_usd must be a finite number >= 0, got " + loud)
    _refused(lambda: Procedure("p", "1", len, max_model_calls=Loud(2), max_tool_calls=1),
             EXACTLY + "None and max_model_calls " + loud)
    _refused(lambda: Procedure("p", "1", len, max_model_calls=0, max_tool_calls=1, model=LoudStr("a/b")),
             EXACTLY + "a value of type LoudStr whose repr raised and max_model_calls 0")
    _refused(lambda: Procedure(LoudStr("p q"), "1", len, max_model_calls=0, max_tool_calls=1),
             "procedure name " + NAME_WORDS + "a value of type LoudStr whose repr raised")
    _refused(lambda: Procedure("p", LoudStr("1 2"), len, max_model_calls=0, max_tool_calls=1),
             "procedure version " + NAME_WORDS + "a value of type LoudStr whose repr raised")
    _refused(lambda: Procedure("p", "1", len, max_model_calls=1, max_tool_calls=1, model=LoudStr("a b")),
             MODEL_WORDS + "a value of type LoudStr whose repr raised")


# --- values repr shows keep their v1.1177 words -----------------------------------------------------------------

@pytest.mark.parametrize("value", [-1, -0.5, float("nan"), float("inf"), True, "1", None, 10 ** 400, -10 ** 400],
                         ids=["-1", "-0.5", "nan", "inf", "True", "str", "None", "10**400", "-10**400"])
@pytest.mark.parametrize("label, call, before, after", SITES, ids=[s[0] for s in SITES])
def test_each_refusal_of_a_value_repr_shows_keeps_its_v1_1177_words(label, call, before, after, value):
    if value is None and label not in ("price_in", "price_out", "usd_per_hour", "tokens_per_hour_in",
                                       "tokens_per_hour_out", "utilization", "input_cost_share", "estimate_usd",
                                       "charge cost_usd", "max_model_calls", "max_tool_calls"):
        pytest.skip("None is taken there")
    if label == "model" and isinstance(value, str):
        pytest.skip("'1' is a route ID")
    if label in TAKEN_LARGE and value == 10 ** 400:
        pytest.skip("a count at any size is taken")
    try:
        call(value)
    except ValueError as error:
        assert str(error) == before + repr(value) + after
    else:
        pytest.fail(f"{label} took {value!r}")


def test_the_model_call_message_and_the_budget_keep_their_v1_1177_words():
    _refused(lambda: Procedure("p", "1", len, max_model_calls=2, max_tool_calls=1), EXACTLY + "None and max_model_calls 2")
    _refused(lambda: Procedure("p", "1", len, max_model_calls=0, max_tool_calls=1, model="a/b"),
             EXACTLY + "'a/b' and max_model_calls 0")
    _refused(lambda: Budget("b", 0, "warn"), "budget 'b' limit_usd must be above 0, got 0")
    _refused(lambda: Budget("b", 10 ** 400, "warn"), "budget 'b' limit_usd must be a finite number >= 0, got " + str(10 ** 400))
    _refused(lambda: self_hosted_prices(1.0, 0, 1e6, 0.5, 0.5), "tokens_per_hour_in must be above 0, got 0")
    _refused(lambda: self_hosted_prices(1.0, 1e6, 1e6, 2, 0.5), "utilization must be in (0, 1], got 2")
    _refused(lambda: self_hosted_prices(1.0, 1e6, 1e6, 0.5, 2), "input_cost_share must be in [0, 1], got 2")
    _refused(lambda: _model(batch_price_in=1.5), "batch_price_in and batch_price_out are set together or not at all, "
                                                 "got 1.5 and None")


class N(enum.IntEnum):
    TWO = 2


def test_an_int_enum_bound_is_shown_by_its_repr_in_the_model_call_message():
    # review iter-1177 must-fix 1: `{}` gave format(value, ""), which differs from repr for such a member
    assert format(N.TWO, "") == "2" and repr(N.TWO) == "<N.TWO: 2>"
    _refused(lambda: Procedure("p", "1", len, max_model_calls=N.TWO, max_tool_calls=1),
             EXACTLY + "None and max_model_calls <N.TWO: 2>")
    _refused(lambda: Procedure("p", "1", len, max_model_calls=-1, max_tool_calls=N.TWO, model="a/b"),
             "max_model_calls must be an integer >= 0, got -1")  # the count message was !r already


def test_values_the_checks_take_still_build():
    assert _model(price_in=10 ** 300, rpm_limit=2 ** 53, max_input_tokens=1000, cache_ttl_s=300).price_in == 1e300
    assert self_hosted_prices(2.0, 1e6, 1e6, 1, 0.5) == (1.0, 1.0)
    assert Budget("b", 10 ** 300, "warn").limit_usd == 1e300
    assert Procedure("p", "1", len, max_model_calls=10 ** 400, max_tool_calls=0, model="a/b").max_model_calls == 10 ** 400


# --- the code -----------------------------------------------------------------------------------------------------

def test_the_refusals_show_their_values_by_shown():
    assert registry._shown is model_routing.tasks._shown and budget._shown is model_routing.tasks._shown
    assert procedures._shown is model_routing.tasks._shown
    hosted = inspect.getsource(registry.self_hosted_prices)
    assert "!r}" not in hosted and hosted.count("_shown(") == 4
    post_init = inspect.getsource(Model.__post_init__)
    for text in ('f"{name} must be a finite number >= 0, got {_shown(value)}"', "got {_shown(life)}",
                 "context_window must be an int >= 1, got {_shown(window)}",
                 "{_shown(self.batch_price_in)} and {_shown(self.batch_price_out)}",
                 "{_shown(self.context_window)}, got {_shown(cap)}",  # {self.context_window} until v1.1182 (row SHOWN12)
                 "must be None or an int from 1 to 2**53, got {_shown(value)}"):
        assert post_init.count(text) == 1, text
    assert post_init.count("must be None or a finite number >= 0, got {_shown(value)}") == 3
    amount = inspect.getsource(budget._amount)
    assert "!r}" not in amount and amount.count("got {_shown(value)}") == 3
    assert "got {_shown(self.limit_usd)}" in inspect.getsource(Budget.__post_init__)
    proc = inspect.getsource(Procedure.__post_init__)
    assert "!r}" not in proc and "{self.max_model_calls}" not in proc
    assert "got model {_shown(model)} and max_model_calls {_shown(self.max_model_calls)}" in proc
    assert proc.count("_shown(") == 5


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
    assert sum(len(t.splitlines()) for t in texts) - ADDED_V1_1189 - ADDED_V1_1190 - ADDED_V1_1191 - ADDED_V1_1193 - ADDED_V1_1194 - ADDED_V1_1195 - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 < 15_500  # from v1.1189 (row PROV1), v1.1190 (row IDX1), v1.1191 (row IDX2), v1.1193 (row REG2), v1.1194 (row EXCL2), v1.1195 (row RL1), v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)


# --- the spec -----------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1159s_in_4_1():
    # named test_the_block_ends_4_1_after_v1_1159s until v1.1193 (row REG2), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_outcome_cost_overflow_v1_1159.py): ")
    assert lines[end].startswith("- v1.1193 a model's id is a non-empty string with no white space at either end ")  # from v1.1193 (row REG2)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.1 Model and Registry (`registry.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - No major version", "  - Not in this version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_shown_values_v1_1178.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_what_the_probe_and_the_tests_show():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("At 2dd1491d, by the slice's probe on 3.10.20", "`Exceeds the limit (4300) for integer string "
                 "conversion; use sys.set_int_max_str_digits() to increase the limit`",
                 "`price_in must be a finite number >= 0, got a value of type int whose repr raised`",
                 "`usd_per_hour must be a finite number >= 0, got a value of type int whose repr raised`",
                 "`budget 'b' limit_usd must be a finite number >= 0, got a value of type int whose repr raised`",
                 "`max_model_calls must be an integer >= 0, got a value of type int whose repr raised`",
                 "got model None and max_model_calls a value of type int whose repr raised`",
                 "`budget 'b' limit_usd must be above 0, got a value of type int whose repr raised` (4.6 v1.1109)",
                 "(row SHOWN7)", "row SHOWN3", "row SHOWN4", "(4.8 v1.1137)", "keeps its 93 names",
                 "stays at 15,499 lines", "no line is added", "Restated in place: v1.1155's Messages item",
                 "marked `from v1.1178 (row SHOWN2)`", "`<N.TWO: 2>` (review iter-1177 must-fix 1)",
                 "`format(value, \"\")`", "`regions`, by `_check_regions`", "(review iter-1177 should-fix 1)"):
        assert text.count(item) >= 1, item


def test_the_changelog_holds_v1_1178_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1178_and_the_status_line_leads_with_it until v1.1179 (row SHOWN3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1178_and_its_clause_comes_second_in_the_status_line until v1.1182 (row SHOWN12),
    # whose clause made v1.1178's the line's last, and
    # test_the_changelog_holds_v1_1178_and_its_clause_ends_the_status_line until v1.1183 (row SHOWN13),
    # whose clause pushed v1.1178's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-27] == LINE
    assert line[-28].startswith("- v1.1177 (2026-12-30): ")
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
    assert sum(x.startswith("- v1.1178 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SHOWN3); v1.1178, " not in status and CLAUSE not in status  # from v1.1183 (row SHOWN13), whose clause pushed v1.1178's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row DELOVF3)" not in status and "; v1.1173, " not in status  # from v1.1204 (row CL1)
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


def test_v1_1155s_messages_item_holds_its_v1_1178_mark_once():
    lines = _lines()
    [item] = [x for x in lines if x.startswith("  - Messages: the refusal is v1.212's `ValueError`, ")]
    assert item.count("from that `!r`, naming no field, as a model's own price did to v1.1177 (from v1.1178 a model's "
                      "own price is shown by `_shown`, 4.1 v1.1178; restated at v1.1178, row SHOWN2); only code") == 1
    assert "as a model's own price does" not in item
    text = "\n".join(lines)
    assert text.count("restated at v1.1178, row SHOWN2") == 2  # the mark and this block's item naming it
    assert text.count("marked restated at v1.1178, row SHOWN2") == 1
