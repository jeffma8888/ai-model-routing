"""DESIGN 4.3 v1.1179 (row SHOWN3, SCOUT iter 1170 probe): the refusals on `Stats.add`'s path show a refused value
by stats.py's `_shown`, and `split_items` refuses a seed whose text cannot be written, so a value of `10**5000`, or
one whose `__repr__` raises, is refused as the `ValueError` naming the field, where the interpreter's digit-limit
error, or the `repr`'s own, named nothing. Committed ahead of the code (v1.1179 red commit).
"""

import enum
import hashlib
import importlib
import inspect
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import Outcome, Stats, evaluate, split_items
from model_routing import stats

evaluate_module = importlib.import_module("model_routing.evaluate")   # the package's `evaluate` is the function

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PACKAGE = ROOT / "model_routing"
END = "; earlier versions are in CHANGELOG.md)"
LIMIT = getattr(sys, "get_int_max_str_digits", lambda: 0)()
HUGE = 10 ** LIMIT if LIMIT else None   # one digit past the running limit, so its repr raises
LEAD = ("- v1.1179 a stats key's refused values and a split's seed shown by `_shown` (row SHOWN3, SCOUT iter 1170 "
        "probe; ")
CLAUSE = ("v1.1179, spec, code and tests: `Stats.add`'s refusals show a refused value by `_shown` and `split_items` "
          "refuses a seed whose text cannot be written, so one of `10**5000` is refused naming the field, where the "
          "interpreter's digit-limit error named nothing (row SHOWN3)")
LINE = ("- v1.1179 (2026-12-31): spec, code and tests (4.3, row SHOWN3). `Stats.add`'s refusals show a refused value "
        "by `_shown`, and `split_items` refuses a seed whose text cannot be written, so a value of `10**5000`, or one "
        "whose `__repr__` raises, is refused as the `ValueError` naming the field, where the interpreter's digit-limit "
        "error, or the `repr`'s own, named nothing; no command passes such a value, so every command's output is "
        "unchanged.")
CASCADE = "fiction/cheap>fiction/best@public-test-failed"
PROC = "proc:p" + "@1"   # a procedure key
SEED_WORDS = "seed must be an integer whose text can be written, got "
ITEMS = ["a", "b", "c", "d", "e", "f", "g", "h"]
needs_limit = pytest.mark.skipif(not LIMIT, reason="no digit limit: every int's repr returns")


class Loud(int):
    """An int whose repr raises, as one of more digits than the interpreter's limit does."""

    def __repr__(self):
        raise RuntimeError("no repr")


class N(enum.IntEnum):
    TWO = 2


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


def _add(task="t", model="a/b", successes=1, trials=1, **kw):
    return lambda: Stats().add(task, model, successes, trials, **kw)


T = {"input_tokens": 10, "output_tokens": 1}
SIDES = {"root_input_tokens": 1, "root_output_tokens": 1, "leaf_input_tokens": 1, "leaf_output_tokens": 1}
OVER = "which counts every input token"
# (label, call of the value, the words before it, the words after it, the values refused: "big" an int past the
# limit, "neg" its negation, "loud" a Loud int, "plain" an int repr shows)
SITES = [
    ("input_tokens", lambda v: _add(input_tokens=v, output_tokens=1), "input_tokens must be an integer >= 0, got ", "",
     {"neg": True, "loud": -5, "plain": -1}),
    ("output_tokens", lambda v: _add(input_tokens=1, output_tokens=v), "output_tokens must be an integer >= 0, got ",
     "", {"neg": True, "loud": -5, "plain": -1}),
    ("token_trials", lambda v: _add(token_trials=v, **T), "token_trials must be an integer from 1 to trials=1, got ",
     "", {"big": True, "loud": 5, "plain": 2}),
    ("escalated", lambda v: _add(model=CASCADE, escalated=v),
     f"escalated must be an integer from 0 to trials=1 on cascade {CASCADE!r}, got ", "",
     {"big": True, "neg": True, "loud": 5, "plain": 2}),
    ("cost_usd", lambda v: _add(model=PROC, cost_usd=v), f"cost_usd must be a finite number >= 0 on procedure {PROC!r}, got ",
     "", {"big": True, "neg": True, "loud": -5, "plain": -1}),
    ("cost_usd at 0 trials", lambda v: _add(model=PROC, successes=0, trials=0, cost_usd=v),
     f"cost_usd must be 0 with 0 trials on procedure {PROC!r}, got ", "", {"loud": 5, "plain": 2}),
    ("cached_input_tokens", lambda v: _add(cached_input_tokens=v, **T), "cached_input_tokens must be an integer >= 0, got ",
     "", {"neg": True, "loud": -5, "plain": -1}),
    ("cache_write_tokens", lambda v: _add(cache_write_tokens=v, **T), "cache_write_tokens must be an integer >= 0, got ",
     "", {"neg": True, "loud": -5, "plain": -1}),
    ("cached_trials", lambda v: _add(cached_input_tokens=1, cached_trials=v, **T),
     "cached_trials must be an integer from 1 to token_trials=1, got ", "", {"big": True, "loud": 5, "plain": 2}),
    ("cache_write_trials", lambda v: _add(cache_write_tokens=1, cache_write_trials=v, **T),
     "cache_write_trials must be an integer from 1 to token_trials=1, got ", "", {"big": True, "loud": 5, "plain": 2}),
    ("cached over input", lambda v: _add(cached_input_tokens=v, **T), "cached_input_tokens ",
     f" plus cache_write_tokens 0 is over input_tokens 10, {OVER}", {"big": True, "loud": 11, "plain": 11}),
    ("write over input", lambda v: _add(cache_write_tokens=v, **T), "cached_input_tokens 0 plus cache_write_tokens ",
     f" is over input_tokens 10, {OVER}", {"big": True, "loud": 11, "plain": 11}),
    ("root_input_tokens", lambda v: _add(**dict(SIDES, root_input_tokens=v)), "root_input_tokens must be an integer >= 0, got ",
     "", {"neg": True, "loud": -5, "plain": -1}),
    ("leaf_output_tokens", lambda v: _add(**dict(SIDES, leaf_output_tokens=v)),
     "leaf_output_tokens must be an integer >= 0, got ", "", {"neg": True, "loud": -5, "plain": -1}),
    ("side_trials", lambda v: _add(side_trials=v, **SIDES), "side_trials must be an integer from 1 to trials=1, got ", "",
     {"big": True, "loud": 5, "plain": 2}),
    ("latencies_ms", lambda v: _add(latencies_ms=v), "latencies_ms must be a list or tuple of times, got ", "",
     {"big": True, "loud": 5, "plain": 5}),
    ("latencies_ms value", lambda v: _add(latencies_ms=[v]), "latencies_ms values must be finite numbers >= 0, got ", "",
     {"big": True, "neg": True, "loud": -5, "plain": -1}),
    ("label_sources", lambda v: _add(label_sources=v),
     "label_sources must be a dict of one or more sources to trial counts, got ", "", {"big": True, "loud": 5, "plain": 5}),
    ("label_sources key", lambda v: _add(label_sources={v: 1}), "label_sources keys must be non-empty strings, got ", "",
     {"big": True, "loud": 5, "plain": 5}),
    ("label_sources count", lambda v: _add(label_sources={"human": v}),
     "label_sources counts must be integers from 1 to trials=1, got ", " for 'human'",
     {"big": True, "neg": True, "loud": 5, "plain": 2}),
    ("rerun_items alone", lambda v: _add(rerun_items=v), "rerun_items and consistent_items go together, got ", " and None",
     {"big": True, "loud": 5, "plain": 5}),
    ("consistent_items alone", lambda v: _add(consistent_items=v),
     "rerun_items and consistent_items go together, got None and ", "", {"big": True, "loud": 5, "plain": 5}),
    ("rerun_items beside a str", lambda v: _add(rerun_items=v, consistent_items="x"),
     "rerun_items and consistent_items must be integers, got ", " and 'x'", {"big": True, "loud": 5, "plain": 5}),
    ("rerun_items range", lambda v: _add(rerun_items=v, consistent_items=0),
     "rerun_items must be at least 1 and consistent_items from 0 to rerun_items, got ", " and 0",
     {"neg": True, "loud": -5, "plain": 0}),
    ("consistent_items range", lambda v: _add(rerun_items=1, consistent_items=v),
     "rerun_items must be at least 1 and consistent_items from 0 to rerun_items, got 1 and ", "",
     {"big": True, "neg": True, "loud": 5, "plain": 2}),
]
# (label, call of a trials value t, the words before it, the words after it): `trials` named as a bound
BOUNDS = [
    ("token_trials", lambda t: _add(successes=0, trials=t, token_trials=0, **T),
     "token_trials must be an integer from 1 to trials=", ", got 0"),
    ("escalated", lambda t: _add(model=CASCADE, successes=0, trials=t, escalated=-1),
     "escalated must be an integer from 0 to trials=", f" on cascade {CASCADE!r}, got -1"),
    ("side_trials", lambda t: _add(successes=0, trials=t, side_trials=0, **SIDES),
     "side_trials must be an integer from 1 to trials=", ", got 0"),
    ("latencies_ms length", lambda t: _add(successes=0, trials=t, latencies_ms=[]),
     "latencies_ms must hold 1 to trials=", " times, got 0"),
    ("label_sources count", lambda t: _add(successes=0, trials=t, label_sources={"human": 0}),
     "label_sources counts must be integers from 1 to trials=", ", got 0 for 'human'"),
    ("cached_trials", lambda t: _add(successes=0, trials=t, cached_input_tokens=1, cached_trials=0, **T),
     "cached_trials must be an integer from 1 to token_trials=", ", got 0"),
    ("cache_write_trials", lambda t: _add(successes=0, trials=t, cache_write_tokens=1, cache_write_trials=0, **T),
     "cache_write_trials must be an integer from 1 to token_trials=", ", got 0"),
]


def _cases(kind):
    return [(s[0], s[1], s[2], s[3], s[4][kind]) for s in SITES if kind in s[4]]


@needs_limit
@pytest.mark.parametrize("label, call, before, after, _", _cases("big"), ids=[c[0] for c in _cases("big")])
def test_a_value_past_the_digit_limit_is_refused_naming_the_field(label, call, before, after, _):
    info = _refused(call(HUGE), before + "a value of type int whose repr raised" + after)
    assert info.__context__ is None


@needs_limit
@pytest.mark.parametrize("label, call, before, after, _", _cases("neg"), ids=[c[0] for c in _cases("neg")])
def test_its_negation_is_refused_naming_the_field(label, call, before, after, _):
    _refused(call(-HUGE), before + "a value of type int whose repr raised" + after)


@pytest.mark.parametrize("label, call, before, after, value", _cases("loud"), ids=[c[0] for c in _cases("loud")])
def test_a_value_whose_repr_raises_is_refused_as_a_value_error(label, call, before, after, value):
    _refused(call(Loud(value)), before + "a value of type Loud whose repr raised" + after)


@pytest.mark.parametrize("label, call, before, after, value", _cases("plain"), ids=[c[0] for c in _cases("plain")])
def test_each_refusal_of_a_value_repr_shows_keeps_its_v1_1178_words(label, call, before, after, value):
    _refused(call(value), before + repr(value) + after)
    if LIMIT:
        big = 10 ** (LIMIT - 1) if value > 0 else -10 ** (LIMIT - 1)   # LIMIT digits, the most repr writes
        if not (label.endswith("at 0 trials") or label in ("rerun_items range",)):
            _refused(call(big), before + repr(big) + after)


@pytest.mark.parametrize("label, call, before, after", BOUNDS, ids=[b[0] for b in BOUNDS])
def test_a_trials_bound_is_shown_by_shown(label, call, before, after):
    _refused(call(5), before + "5" + after)
    _refused(call(Loud(5)), before + "a value of type Loud whose repr raised" + after)
    if LIMIT:
        _refused(call(HUGE), before + "a value of type int whose repr raised" + after)


def test_the_totals_add_computes_are_shown_by_shown():
    _refused(_add(rerun_items=2, consistent_items=0), "rerun_items would be 2 on 'a/b' on 't', over its trials=1")
    _refused(_add(rerun_items=Loud(5), consistent_items=0), "rerun_items would be 5 on 'a/b' on 't', over its trials=1")
    _refused(_add(successes=0, trials=Loud(5), label_sources={"h": Loud(5), "g": 1}),
             "label_sources counts sum to 6, over trials=a value of type Loud whose repr raised")
    if LIMIT:
        raised = "a value of type int whose repr raised"
        _refused(_add(rerun_items=HUGE, consistent_items=HUGE), f"rerun_items would be {raised} on 'a/b' on 't', over its trials=1")
        _refused(_add(successes=0, trials=HUGE, rerun_items=HUGE + 1, consistent_items=0),
                 f"rerun_items would be {raised} on 'a/b' on 't', over its trials={raised}")
        _refused(_add(successes=0, trials=HUGE, label_sources={"h": HUGE, "g": 1}),
                 f"label_sources counts sum to {raised}, over trials={raised}")


def test_an_int_enum_at_a_format_place_is_shown_by_its_repr():
    two = repr(N.TWO)
    assert two != format(N.TWO, "") == "2"
    _refused(_add(trials=N.TWO, rerun_items=N.TWO, consistent_items=3),
             f"rerun_items must be at least 1 and consistent_items from 0 to rerun_items, got {two} and 3")
    _refused(_add(trials=N.TWO, token_trials=3, input_tokens=1, output_tokens=1),
             f"token_trials must be an integer from 1 to trials={two}, got 3")
    _refused(_add(cached_input_tokens=N.TWO, input_tokens=1, output_tokens=1),
             f"cached_input_tokens {two} plus cache_write_tokens 0 is over input_tokens 1, {OVER}")


def test_values_the_checks_take_still_add():
    s = Stats()
    s.add("t", "a/b", 1, 2, input_tokens=10, output_tokens=1, cached_input_tokens=Loud(3), latencies_ms=[10 ** 300],
          label_sources={"human": 2}, rerun_items=2, consistent_items=Loud(1), **SIDES)
    assert s.get("t", "a/b") == (1, 2) and s.consistency("t", "a/b") == (2, 1)
    s.add("t", CASCADE, 1, 1, escalated=Loud(1))
    s.add("t", PROC, 1, 1, cost_usd=Loud(3))
    assert s.get("t", PROC) == (1, 1)


# --- split_items' seed --------------------------------------------------------------------------------------------

def _by_hand(items, seed, fraction=0.5):
    """12.2's split, computed from its sentence: sha256 of f"{seed}:{item}", first 8 bytes, against fraction * 2**64."""
    cal = [i for i in sorted(set(items))
           if int.from_bytes(hashlib.sha256(f"{seed}:{i}".encode("utf-8")).digest()[:8], "big") < fraction * 2 ** 64]
    return tuple(cal), tuple(i for i in sorted(set(items)) if i not in cal)


@needs_limit
@pytest.mark.parametrize("items", [ITEMS, [], "abc"], ids=["items", "no items", "a str"])
def test_a_seed_past_the_digit_limit_is_refused_naming_it(items):
    for seed in (HUGE, -HUGE):
        info = _refused(lambda: split_items(items, seed), SEED_WORDS + "a value of type int whose repr raised")
        assert info.__cause__ is None and info.__suppress_context__


@pytest.mark.parametrize("items", [ITEMS, []], ids=["items", "no items"])
def test_a_seed_whose_text_raises_is_refused_naming_it(items):
    _refused(lambda: split_items(items, Loud(5)), SEED_WORDS + "a value of type Loud whose repr raised")


@pytest.mark.parametrize("items", [None, ["a", 1], "abc"], ids=["None", "a mixed list", "a str"])
def test_such_a_seed_is_refused_before_a_bad_items(items):
    # review iter-1178 should-fix 1: at v1.1178 these were set's and the sort's TypeError and the items refusal
    _refused(lambda: split_items(items, Loud(5)), SEED_WORDS + "a value of type Loud whose repr raised")
    if LIMIT:
        _refused(lambda: split_items(items, HUGE), SEED_WORDS + "a value of type int whose repr raised")


def test_the_seed_text_check_comes_after_the_fraction_and_type_checks_and_before_items():
    big = Loud(5) if not LIMIT else HUGE
    _refused(lambda: split_items(ITEMS, big, 2.0), "calibration_fraction must be in (0, 1), got 2.0")
    _refused(lambda: split_items(ITEMS, True), "seed must be an integer, got True")
    _refused(lambda: split_items("abc", 1), "items must be an iterable of item IDs, got str")


@pytest.mark.parametrize("seed", [0, 1, -7, 2 ** 64, 10 ** 400, N.TWO], ids=["0", "1", "-7", "2**64", "10**400", "IntEnum"])
def test_every_seed_v1_1178_split_by_splits_as_it_did(seed):
    assert split_items(ITEMS, seed) == _by_hand(ITEMS, seed)
    assert split_items(ITEMS, seed, 0.25) == _by_hand(ITEMS, seed, 0.25)
    assert split_items([], seed) == ((), ())


@needs_limit
def test_evaluate_refuses_such_a_seed_in_split_items_words():
    outcomes = [Outcome("judge", f"q{i:02d}", model, right, 0.1) for i in range(40)
                for model, right in (("fiction/a", True), ("fiction/b", False))]
    _refused(lambda: evaluate(outcomes, bars=[0.5], seeds=[HUGE]), SEED_WORDS + "a value of type int whose repr raised")


# --- the code -----------------------------------------------------------------------------------------------------

def test_the_refusals_show_their_values_by_shown():
    assert evaluate_module._shown is model_routing.tasks._shown
    # _check_cost 2, _check_escalated 2 and _check_sides 3 until v1.1181 (row SHOWN11), whose rewrite shows the
    # task and model they name by _shown too
    for fn, n in ((stats._check_cost, 7), (stats._check_escalated, 6), (stats._check_tokens, 3),
                  (stats._check_cache, 6), (stats._check_sides, 4), (stats._check_latencies, 3),
                  (stats._check_label_sources, 7), (stats._check_consistency, 6)):
        src = inspect.getsource(fn)
        assert src.count("_shown(") == n, fn.__name__
        assert "trials={trials}" not in src and "token_trials={n}" not in src, fn.__name__
    for fn in (stats._check_tokens, stats._check_latencies, stats._check_label_sources, stats._check_consistency):
        assert "!r}" not in inspect.getsource(fn), fn.__name__
    add = inspect.getsource(Stats.add)
    assert 'f"rerun_items would be {_shown(total)} on {_shown(model_id)} on {_shown(task)}, over "' in add  # from v1.1181 (row SHOWN11)
    assert 'f"its trials={_shown(held_trials)}")' in add
    split = inspect.getsource(split_items)
    assert 'head = f"{seed}:"' in split and 'f"{head}{item}"' in split and 'f"{seed}:{item}"' not in split
    assert f'raise ValueError(f"{SEED_WORDS}{{_shown(seed)}}") from None' in split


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


# --- the spec -----------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1171s_in_4_3():
    # named test_the_block_ends_4_3_after_v1_1171s until v1.1181 (row SHOWN11), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_procedure_mean_cost_v1_1171.py): ")
    assert lines[end].startswith("- v1.1181 every refusal of stats.py and monitor.py shows a value by "
                                 "`_shown` ")  # from v1.1181 (row SHOWN11)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Why 4.3", "  - No major version", "  - Not in this version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_stats_add_shown_v1_1179.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_what_the_probe_and_the_tests_show():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    raised = "a value of type int whose repr raised"
    for item in ("At f9593dd2, by the slice's probe on 3.10.20", "`Exceeds the limit (4300) for integer string "
                 "conversion; use sys.set_int_max_str_digits() to increase the limit`",
                 f"`latencies_ms values must be finite numbers >= 0, got {raised}`",
                 f"`label_sources counts must be integers from 1 to trials=1, got {raised} for 'human'`",
                 f"`rerun_items would be {raised} on 'a/b' on 't', over its trials=1`",
                 f"`cached_input_tokens {raised} plus cache_write_tokens 0 is over input_tokens 10, {OVER}`",
                 f"`{SEED_WORDS}{raised}`", "where v1.1178 returned `((), ())`",
                 f"`invalid counts: successes={raised}, trials=1` (4.3 v1.1161)", "(4.8 v1.1137)",
                 "`<N.TWO: 2>`", "`format(value, \"\")`", "(row SHOWN8)", "row SHOWN6's", "keeps its 93 names",
                 "stays at 15,499 lines", "marked `from v1.1179 (row SHOWN3)`",
                 "`test_the_block_follows_v1_1170s_in_4_3`", "`head = f\"{seed}:\"`", "`f\"{head}{item}\"`",
                 "Restated in place: 12.2 v1.1146's Not in this version item", "marked restated at v1.1179, row SHOWN3",
                 "so such a seed is refused before a bad `items` too", "`split_items(['a', 1], 10**5000)`",
                 "no other check, order or word changes, the seed text check's place being the Rule item's"):
        assert text.count(item) >= 1, item


def test_the_changelog_holds_v1_1179_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1179_and_the_status_line_leads_with_it until v1.1180 (row SHOWN4),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1179_and_its_clause_comes_second_in_the_status_line until v1.1183 (row SHOWN13),
    # whose clause made v1.1179's the line's last, and
    # test_the_changelog_holds_v1_1179_and_its_clause_ends_the_status_line until v1.1184 (row RW3),
    # whose clause pushed v1.1179's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-26] == LINE
    assert line[-27].startswith("- v1.1178 (2026-12-30): ")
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
    assert sum(x.startswith("- v1.1179 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SHOWN4); v1.1179, " not in status and CLAUSE not in status  # from v1.1184 (row RW3), whose clause pushed v1.1179's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row DELOVF4)" not in status and "; v1.1174, " not in status  # from v1.1204 (row CL1)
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


def test_v1_1146s_not_in_this_version_item_holds_its_v1_1179_mark_once():
    lines = _lines()
    [item] = [x for x in lines if x.startswith("  - Not in this version: an item that is no `str` is still split by its text ")]
    assert item.endswith("and an `int` seed too long for `str`, 5,001 digits say, ended in the interpreter's conversion "
                         "`ValueError` to v1.1178, from `split_items` and from `evaluate` alike, naming no argument (from "
                         "v1.1179 it is refused as `seed must be an integer whose text can be written, got a value of type "
                         "int whose repr raised`, 4.3 v1.1179; restated at v1.1179, row SHOWN3).")
    assert "still ends in the interpreter's conversion" not in item
    text = "\n".join(lines)
    assert text.count("restated at v1.1179, row SHOWN3") == 2  # the mark and this block's item naming it
    assert text.count("marked restated at v1.1179, row SHOWN3") == 1
