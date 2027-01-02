"""DESIGN 4.3 v1.1181 (row SHOWN11, with rows SHOWN5, SHOWN8 and SHOWN10): every refusal of model_routing/stats.py and
model_routing/monitor.py shows a value it names by stats.py's `_shown`, 289 places that wrote it by `!r`, so a value
of `10**5000`, or one whose `__repr__` raises, is refused in its check's words, where the interpreter's digit-limit
error, or the `repr`'s own, named nothing. Committed ahead of the code (v1.1181 red commit). The pairs and records are
tests/test_pair_costs_shown_v1_1175.py's.
"""

import ast
import inspect
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import Registry, Stats, audited_results, monitor, pair_results, stats
from model_routing.stats import consensus_labels
from test_pair_costs_shown_v1_1175 import CASCADE, CHEAP, POLLING, pairs_of, rec, shadow_rec

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PACKAGE = ROOT / "model_routing"
END = "; earlier versions are in CHANGELOG.md)"
LIMIT = getattr(sys, "get_int_max_str_digits", lambda: 0)()
HUGE = 10 ** LIMIT if LIMIT else None   # one digit past the running limit, so its repr raises
LEAD = "- v1.1181 every refusal of stats.py and monitor.py shows a value by `_shown` (row SHOWN11, "
CLAUSE = ("v1.1181, spec, code and tests: every refusal of stats.py and monitor.py shows a value it names by `_shown`, "
          "so one of `10**5000` is refused in its check's words, where the interpreter's digit-limit error named "
          "nothing (row SHOWN11)")
LINE = ("- v1.1181 (2026-12-31): spec, code and tests (4.3, row SHOWN11, with rows SHOWN5, SHOWN8 and SHOWN10). Every "
        "refusal of model_routing/stats.py and model_routing/monitor.py shows a value it names by `_shown`, 289 places "
        "that wrote it by `!r` and 8 that wrote a checked `int` by `{}`, so a value of `10**5000`, or one whose "
        "`__repr__` raises, is refused in its check's "
        "words, where the interpreter's digit-limit error, or the `repr`'s own, named nothing; no command passes such "
        "a value, so every command's output is unchanged.")
ROUTES = "routes must be None or a list or tuple of two different non-empty strings, got "
ESCALATED = "pair 1: its routed cascade's final record's escalated must be true or false, got "
CALLS = "pair 1: its routed procedure's closing record's model_calls must be an integer >= 0, got "
CLOSING = "call_id 'c0': its procedure's closing record's cost_usd must be a finite number >= 0, got "
AUDIT_CALLS = "call_id 'c0': its procedure's closing record's model_calls must be an integer >= 0, got "
WORKFLOW_COST = "cost_usd must be a finite number >= 0 that is not a bool, got "
WF = [("a", "x/y"), ("b", "x/z")]
digits = pytest.mark.skipif(HUGE is None, reason="no int digit limit on this interpreter")


class Loud:
    def __repr__(self):
        raise RuntimeError("no repr")


class LoudStr(str):
    def __repr__(self):
        raise RuntimeError("no repr")


class LoudFloat(float):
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


def _earlier(shown):
    return (f"call_id 'c0': a record of its procedure {POLLING!r} before its closing one has cost_usd {shown}, "
            "not a finite number >= 0")


def _procedure(closing=0.0005, *, earlier=0.001, calls=1):
    return [rec(CHEAP, earlier, final=False, cascade=False, procedure="poll", procedure_version="v1"),
            rec(POLLING, closing, attempt=1, cascade=False, procedure="poll", procedure_version="v1", model_calls=calls)]


def _routed_procedure(calls):
    return _procedure(calls=calls) + [shadow_rec()]


def _summed(cost):
    held = Stats()
    held.add_workflow_runs("w", WF, 1, 2, 1.7e308)
    return lambda: held.add_workflow_runs("w", WF, 1, 2, cost)


def _registry():
    return Registry.load(PACKAGE / "data" / "models.json")


# --- the syntax trees -----------------------------------------------------------------------------------------------

def _r_conversions(source):
    return sorted(node.lineno for node in ast.walk(ast.parse(source))
                  if isinstance(node, ast.FormattedValue) and node.conversion == ord("r"))


@pytest.mark.parametrize("name", ["stats.py", "monitor.py"])
def test_neither_module_holds_an_r_conversion(name):
    assert _r_conversions((PACKAGE / name).read_text(encoding="utf-8")) == []


def test_the_syntax_tree_check_finds_an_r_conversion_inside_a_raise_or_an_exception_built_outside_one():
    source = ('def f(x):\n    if x:\n        raise ValueError(f"bad {x!r}")\n'
              '    return ValueError(f"also {x!r} and {x}")\n')
    assert _r_conversions(source) == [3, 4]
    assert _r_conversions('def f(x):\n    raise ValueError(f"bad {_shown(x)}")\n') == []


def test_each_module_shows_by_stats_own_shown():
    assert monitor._shown is stats._shown
    assert stats._shown(Loud()) == _raised("Loud") and stats._shown("a") == "'a'"


# --- the folded rows' refusals ----------------------------------------------------------------------------------------

def _cases(big):
    """(name, call, the message's words before the value, the value's kind); ``big`` is HUGE or its negation."""
    lst = [big]
    return [
        ("record", lambda: pair_results(pairs_of(CHEAP), records=[big]), "record 1 must be a mapping, got ", "int"),
        ("record list", lambda: pair_results(pairs_of(CHEAP), records=[lst]), "record 1 must be a mapping, got ", "list"),
        ("pair", lambda: pair_results([big]), "pair 1 must be a mapping, got ", "int"),
        ("pair list", lambda: pair_results([lst]), "pair 1 must be a mapping, got ", "list"),
        ("routes", lambda: pair_results(pairs_of(CHEAP), routes=big), ROUTES, "int"),
        ("routes list", lambda: pair_results(pairs_of(CHEAP), routes=[big, "a"]), ROUTES, "list"),
        ("escalated", lambda: pair_results(pairs_of(CASCADE), records=[rec(CHEAP, 0.001, escalated=big), shadow_rec()]),
         ESCALATED, "int"),
        ("audited closing cost", lambda: audited_results(_procedure(big), {"c0": True}), CLOSING, "int"),
        ("workflow cost", lambda: Stats().add_workflow_runs("w", WF, 1, 2, big), WORKFLOW_COST, "int"),
    ]


def _negative_cases(big):
    """The refusals a negative int reaches past the ones it shares with a positive one."""
    return [
        ("model_calls", lambda: pair_results(pairs_of(POLLING), records=_routed_procedure(big)), CALLS, "int"),
        ("audited model_calls", lambda: audited_results(_procedure(calls=big), {"c0": True}), AUDIT_CALLS, "int"),
    ]


NAMES = [c[0] for c in _cases(0)]
NEGATIVE_NAMES = [c[0] for c in _negative_cases(0)]


@digits
@pytest.mark.parametrize("sign", [1, -1], ids=["10**limit", "-10**limit"])
@pytest.mark.parametrize("name", NAMES)
def test_a_value_past_the_digit_limit_is_refused_in_its_check_s_words(name, sign):
    [(_, call, words, kind)] = [c for c in _cases(sign * HUGE) if c[0] == name]
    _refused(call, words + _raised(kind))


@digits
@pytest.mark.parametrize("name", NEGATIVE_NAMES)
def test_a_negative_count_past_the_digit_limit_is_refused_in_its_check_s_words(name):
    [(_, call, words, kind)] = [c for c in _negative_cases(-HUGE) if c[0] == name]
    _refused(call, words + _raised(kind))


@digits
def test_an_earlier_procedure_cost_past_the_digit_limit_is_refused_naming_the_call():
    for big in (HUGE, -HUGE):
        _refused(lambda: audited_results(_procedure(earlier=big), {"c0": True}), _earlier(_raised("int")))


@pytest.mark.parametrize("name", NAMES + NEGATIVE_NAMES)
def test_a_value_whose_repr_raises_is_refused_in_its_check_s_words(name):
    loud = Loud()
    [(_, call, words, kind)] = [c for c in _cases(loud) + _negative_cases(loud) if c[0] == name]
    _refused(call, words + _raised("Loud" if kind == "int" else kind))


def test_an_earlier_procedure_cost_whose_repr_raises_is_refused_naming_the_call():
    _refused(lambda: audited_results(_procedure(earlier=Loud()), {"c0": True}), _earlier(_raised("Loud")))


def test_a_workflow_cost_float_subclass_whose_repr_raises_is_refused_in_its_words():
    _refused(lambda: Stats().add_workflow_runs("w", WF, 0, 0, LoudFloat(0.5)),
             "cost_usd must be 0 with 0 trials, got " + _raised("LoudFloat"))
    _refused(_summed(LoudFloat(1.7e308)), f"cost_usd {_raised('LoudFloat')} would take the summed cost of workflow "
                                          "'w' on (('a', 'x/y'), ('b', 'x/z')) past the largest float")


def test_consensus_labels_refuses_a_str_subclass_whose_repr_raises_naming_the_argument():
    registry = _registry()
    ids = [m.id for m in registry.models]
    _refused(lambda: consensus_labels([], ids[:2], reruns=1, registry=registry, generator_model=LoudStr("x")),
             f"generator_model {_raised('LoudStr')} is not a model of the registry")
    _refused(lambda: consensus_labels([], [LoudStr("a"), ids[1]], reruns=1, registry=registry, generator_model=ids[0]),
             f"reference judge {_raised('LoudStr')} is not a model of the registry")


def _shown_cases():
    """Values ``repr`` shows, refused in their v1.1180 words."""
    return [
        (lambda: pair_results(pairs_of(CHEAP), records=[3]), "record 1 must be a mapping, got 3"),
        (lambda: pair_results(["p"]), "pair 1 must be a mapping, got 'p'"),
        (lambda: pair_results(pairs_of(CHEAP), routes=["a", "a"]), ROUTES + "['a', 'a']"),
        (lambda: pair_results(pairs_of(CASCADE), records=[rec(CHEAP, 0.001, escalated="yes"), shadow_rec()]),
         ESCALATED + "'yes'"),
        (lambda: pair_results(pairs_of(POLLING), records=_routed_procedure(-1)), CALLS + "-1"),
        (lambda: audited_results(_procedure(-1.5), {"c0": True}), CLOSING + "-1.5"),
        (lambda: audited_results(_procedure(earlier=None), {"c0": True}), _earlier("None")),
        (lambda: audited_results(_procedure(calls=True), {"c0": True}), AUDIT_CALLS + "True"),
        (lambda: Stats().add_workflow_runs("w", WF, 1, 2, -1), WORKFLOW_COST + "-1"),
        (lambda: Stats().add_workflow_runs("w", WF, 0, 0, 0.5), "cost_usd must be 0 with 0 trials, got 0.5"),
        (_summed(1.7e308), "cost_usd 1.7e+308 would take the summed cost of workflow 'w' on "
                           "(('a', 'x/y'), ('b', 'x/z')) past the largest float"),
    ]


@pytest.mark.parametrize("index", range(len(_shown_cases())))
def test_a_value_repr_shows_keeps_its_v1_1180_words(index):
    call, text = _shown_cases()[index]
    _refused(call, text)


def test_consensus_labels_keeps_its_v1_1180_words_for_an_id_repr_shows():
    registry = _registry()
    ids = [m.id for m in registry.models]
    _refused(lambda: consensus_labels([], ids[:2], reruns=1, registry=registry, generator_model="x/y"),
             "generator_model 'x/y' is not a model of the registry")
    _refused(lambda: consensus_labels([], ["no/such", ids[1]], reruns=1, registry=registry, generator_model=ids[0]),
             "reference judge 'no/such' is not a model of the registry")


def _grade(rerun):
    return {"task": "t", "item": "i", "judge": "j/a", "rerun": rerun, "grade": True}


RERUN = "task 't', item 'i', judge 'j/a': rerun "


@digits
def test_consensus_labels_shows_a_checked_rerun_past_the_digit_limit_by_shown():
    judges = ["j/a", "j/b"]
    raised = _raised("int")
    for big in (HUGE, -HUGE):
        _refused(lambda: consensus_labels([_grade(big)], judges, reruns=1), f"{RERUN}{raised} is outside 0 to 0")
    _refused(lambda: consensus_labels([_grade(-1)], judges, reruns=10 * HUGE), f"{RERUN}-1 is outside 0 to {raised}")
    _refused(lambda: consensus_labels([_grade(HUGE), _grade(HUGE)], judges, reruns=HUGE + 1),
             f"{RERUN}{raised} is graded twice")


def test_consensus_labels_keeps_its_v1_1180_rerun_words():
    _refused(lambda: consensus_labels([_grade(5)], ["j/a", "j/b"], reruns=1), RERUN + "5 is outside 0 to 0")


@digits
def test_a_procedure_model_calls_past_the_digit_limit_is_shown_by_shown_in_its_count_refusals():
    raised = _raised("int")
    _refused(lambda: pair_results(pairs_of(POLLING), records=_routed_procedure(HUGE)),
             f"pair 1: its routed procedure {POLLING!r} made {raised} model calls, and the log holds 1 record of them")
    _refused(lambda: audited_results(_procedure(calls=HUGE), {"c0": True}),
             f"call_id 'c0': its procedure {POLLING!r} made {raised} model calls, and the call holds 1 record of them")
    _refused(lambda: audited_results(_procedure(calls=3), {"c0": True}),
             f"call_id 'c0': its procedure {POLLING!r} made 3 model calls, and the call holds 1 record of them")


def test_good_values_still_add_pair_and_audit():
    held = Stats()
    held.add_workflow_runs("w", WF, 1, 2, 0.25)
    assert held.workflow_runs("w") == {(("a", "x/y"), ("b", "x/z")): (1, 2, 0.25)}
    assert [r["cost_usd"] for r in audited_results(_procedure(), {"c0": True})] == [0.0015]
    rows = pair_results(pairs_of(CHEAP), records=[rec(CHEAP, 0.001, cascade=False), shadow_rec(0.25)])
    assert [r["cost_usd"] for r in rows] == [0.001, 0.25]


# --- the code -------------------------------------------------------------------------------------------------------

def test_the_named_places_show_their_values_by_shown():
    assert "{_shown(cost_usd)}" in inspect.getsource(Stats.add_workflow_runs)
    labels = inspect.getsource(consensus_labels)
    assert 'f"generator_model {_shown(generator_model)} is not a model of the registry"' in labels
    assert 'f"reference judge {_shown(judge)} is not a model of the registry"' in labels
    for fn in (stats._over_ceiling, stats._side_over_ceiling):
        assert "{_shown(row)}" in inspect.getsource(fn), fn.__name__
    assert 'f"{_shown(rerun)} is given twice")' in inspect.getsource(stats.calibrate_from_results)
    assert inspect.getsource(monitor).count("({_shown(size)}), got ") == 2  # review iter-1181 must-fix 1
    for fn in (monitor.pair_results, monitor._pair_costs, monitor._audited_procedure):
        assert "!r}" not in inspect.getsource(fn), fn.__name__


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


def test_the_block_follows_v1_1179s_in_4_3():
    # named test_the_block_ends_4_3_after_v1_1179s until v1.1182 (row SHOWN12), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_stats_add_shown_v1_1179.py): ")
    assert lines[end].startswith("- v1.1182 every refusal of registry.py, evaluate.py, promotion.py, procedures.py "
                                 "and budget.py shows a value by `_shown` ")  # from v1.1182 (row SHOWN12)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Why one block", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_stats_monitor_shown_v1_1181.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_what_the_probe_and_the_tests_show():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    raised = _raised("int")
    for item in ("At 56863aac, by the slice's probe on 3.10.20", "`Exceeds the limit (4300) for integer string "
                 "conversion; use sys.set_int_max_str_digits() to increase the limit`",
                 "at 155 places inside a `raise` statement", "and model_routing/monitor.py at 127 inside a `raise`",
                 "289 places, and the two modules wrote by `{}` 8 `int`s", "so 297 places in all", f"`{ROUTES}{raised}`", f"`record 1 must be a mapping, got {raised}`",
                 f"`{ESCALATED}{raised}`", f"`{CALLS}{raised}`", f"`{CLOSING}{raised}`",
                 f"`{_earlier(raised)}`", f"`{WORKFLOW_COST}{raised}`",
                 "`cost_usd must be 0 with 0 trials, got a value of type LoudFloat whose repr raised`",
                 "`generator_model a value of type LoudStr whose repr raised is not a model of the registry`",
                 "`reference judge a value of type LoudStr whose repr raised is not a model of the registry`",
                 "(review iter-1181 should-fix 1)", "review iter-1181 must-fix 1", "At c367d8c5",
                 f"`task 't', item 'i', judge 'j/a': rerun {raised} is outside 0 to 0`", "(rows SHOWN12 and SHOWN13)", "keeps its 93 names", "stays at 15,499 lines",
                 "marked `from v1.1181 (row SHOWN11)`", "`test_the_block_follows_v1_1171s_in_4_3`",
                 "Restated in place: none.", "Every message for a value `repr` shows keeps its v1.1180 bytes.",
                 "No other check, order or word changes.", "rows SHOWN5 (8.3's pair and audit readers)"):
        assert text.count(item) >= 1, item


def test_the_changelog_holds_v1_1181_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1181_and_the_status_line_leads_with_it until v1.1182 (row SHOWN12),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1181_and_its_clause_comes_second_in_the_status_line until v1.1185 (row COMPTOK1),
    # whose clause made v1.1181's the line's last, and
    # test_the_changelog_holds_v1_1181_and_its_clause_ends_the_status_line until v1.1186 (row PAIRTOK1),
    # whose clause pushed v1.1181's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-24] == LINE
    assert line[-25].startswith("- v1.1180 (2026-12-31): ")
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
    assert sum(x.startswith("- v1.1181 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SHOWN12); v1.1181, " not in status and CLAUSE not in status  # from v1.1186 (row PAIRTOK1), whose clause pushed v1.1181's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row EST2)" not in status and "; v1.1176, " not in status  # from v1.1204 (row CL1)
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
