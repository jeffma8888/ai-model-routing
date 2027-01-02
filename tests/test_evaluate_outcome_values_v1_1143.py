"""DESIGN 12.1 v1.1143 (row OUTC1, SCOUT iter 1080 probe; 12.3 v1.538, 4.2 v1.1118, 4.3 v1.1095): `evaluate`
checks each `Outcome` as `outcomes_from_rows` checks a row, naming the outcome: its `task`, `item` and `model` each a
non-empty `str`, its `correct` a `bool` and its `cost_usd` an `int` or `float` that is not a bool, finite and `>= 0`,
in that order, each outcome's ahead of its cascade-row rules (v1.538) and slice check (v1.1118), and all before any
sort, table, count or split. To v1.1142 a `cost_usd` of `True` or a `correct` of `2` was counted, a NaN cost refused in a price's words, and
a `task` of `5` among valid ones ended in a sort's bare `TypeError`. `Outcome` itself is unchanged. Committed ahead of
the code (v1.1143 red commit); review iter-1137's must-fix 1 and should-fixes 1 to 4 pinned after it.
"""

import importlib
import inspect
import json
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

import model_routing
from model_routing import Outcome, evaluate, outcomes_from_rows
from model_routing import delegation_eval as delegation_module
from model_routing.registry import Model, Registry
evaluate_module = importlib.import_module("model_routing.evaluate")  # the package's `evaluate` is the function

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
LEAD = "- v1.1143 outcome values (row OUTC1, SCOUT iter 1080 probe; 12.3 v1.538, 4.2 v1.1118, 4.3 v1.1095): "
CLAUSE = ("v1.1143, spec, code and tests: `evaluate` checks each `Outcome` as `outcomes_from_rows` checks a row, naming "
          "it, so a `cost_usd` of `True` or a `correct` of `2` is refused, not counted, and a `task` of `5` no longer "
          "ends in a sort's bare `TypeError` (row OUTC1)")
LINE = ("- v1.1143 (2026-12-27): spec, code and tests (12.1, row OUTC1, SCOUT iter 1080 probe). `evaluate` checks each "
        "`Outcome` as `outcomes_from_rows` checks a row, its `task`, `item` and `model` non-empty strings, `correct` a "
        "`bool` and `cost_usd` a finite number >= 0, naming the outcome, so a cost of `True` or a `correct` of `2` is "
        "refused, not counted, a NaN cost on an item a seed holds out no longer reaches the result, and a `task` of `5` "
        "no longer ends in a sort's bare `TypeError`; `Outcome` itself is unchanged.")
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
LONG = 10 ** 5000
HUGE = 10 ** 400
RAISED = "a value of type int whose repr raised"
FORMS = {"task": "a non-empty string", "item": "a non-empty string", "model": "a non-empty string",
         "correct": "True or False", "cost_usd": "a finite number >= 0"}


def _repr_or_raised(value):
    """The value's repr, or the words for one whose repr raises (`10**5000`'s raises under the default 4,300-digit
    limit; review iter-1134 should-fix 1)."""
    try:
        return repr(value)
    except ValueError:
        return RAISED


def _base():
    """The probe's matrix: 80 items of task `judge`, the cheap model right on 72 at 0.001, the strong on all at 0.01."""
    out = []
    for i in range(80):
        out.append(Outcome("judge", f"q{i:02d}", CHEAP, i % 10 != 0, 0.001))
        out.append(Outcome("judge", f"q{i:02d}", STRONG, True, 0.01))
    return out


def _run(outcomes, **kw):
    return evaluate(outcomes, [0.7], seeds=range(2), min_samples=10, **kw)


def _words(o, field, value):
    return (f"outcome for task {_repr_or_raised(o.task)}, item {_repr_or_raised(o.item)}, model "
            f"{_repr_or_raised(o.model)}: {field} must be {FORMS[field]}, got {_repr_or_raised(value)}")


# (id, field, value): the probe's cases, and a bool, str, None, list and too-large int cost and the like
BAD = [("cost nan", "cost_usd", float("nan")), ("cost inf", "cost_usd", float("inf")),
       ("cost -inf", "cost_usd", float("-inf")), ("cost -5.0", "cost_usd", -5.0), ("cost -1", "cost_usd", -1),
       ("cost True", "cost_usd", True), ("cost False", "cost_usd", False), ("cost str", "cost_usd", "0.1"),
       ("cost None", "cost_usd", None), ("cost list", "cost_usd", [0.1]), ("cost 10**400", "cost_usd", HUGE),
       ("cost 10**5000", "cost_usd", LONG),
       ("correct 2", "correct", 2), ("correct 1", "correct", 1), ("correct 0", "correct", 0),
       ("correct 1.0", "correct", 1.0), ("correct no", "correct", "no"), ("correct None", "correct", None),
       ("task 5", "task", 5), ("task empty", "task", ""), ("task None", "task", None),
       ("item 0", "item", 0), ("item empty", "item", ""), ("item None", "item", None),
       ("model None", "model", None), ("model empty", "model", ""), ("model 5", "model", 5)]


@pytest.mark.parametrize("field, value", [(f, v) for _, f, v in BAD], ids=[i for i, _, _ in BAD])
def test_one_bad_outcome_in_a_valid_list_is_refused_naming_it(field, value):
    outs = _base()
    outs[0] = replace(outs[0], **{field: value})
    with pytest.raises(ValueError) as info:
        _run(outs)
    assert str(info.value) == _words(outs[0], field, value)


@pytest.mark.parametrize("at", [1, 77, 159])
def test_the_outcome_is_refused_wherever_it_stands(at):
    outs = _base()
    outs[at] = replace(outs[at], cost_usd=float("nan"))
    with pytest.raises(ValueError) as info:
        _run(outs)
    assert str(info.value) == _words(outs[at], "cost_usd", float("nan"))


def test_the_probe_cases_no_longer_end_in_a_type_error_or_a_price_refusal():
    for field, value in (("correct", "no"), ("task", 5), ("item", 0), ("model", None), ("cost_usd", "0.1"),
                         ("cost_usd", HUGE), ("cost_usd", float("nan")), ("cost_usd", -5.0)):
        outs = _base()
        outs[0] = replace(outs[0], **{field: value})
        with pytest.raises(ValueError) as info:
            _run(outs)
        assert str(info.value).startswith("outcome for task ") and "price_in" not in str(info.value)


def test_the_checks_in_one_outcome_run_task_item_model_correct_cost():
    first = _base()[0]
    order = [("task", 5), ("item", 0), ("model", None), ("correct", 2), ("cost_usd", float("nan"))]
    for k, (field, value) in enumerate(order):
        bad = replace(first, **dict(order[k:]))
        outs = [bad] + _base()[1:]
        with pytest.raises(ValueError) as info:
            _run(outs)
        assert str(info.value) == _words(bad, field, value)


def test_the_first_bad_outcome_in_the_order_given_is_refused():
    outs = _base()
    outs[5] = replace(outs[5], cost_usd=-1.0)
    outs[2] = replace(outs[2], correct=2)
    with pytest.raises(ValueError) as info:
        _run(outs)
    assert str(info.value) == _words(outs[2], "correct", 2)
    with pytest.raises(ValueError) as info:
        _run(list(reversed(outs)))
    assert str(info.value) == _words(outs[5], "cost_usd", -1.0)


# review iter-1137 must-fix 1: forms v1.1142 ran to a result, the flags' and the costs' that of the bool and float matrix
WHOLE = [("int flags", "correct", lambda o: int(o.correct)), ("int items", "item", lambda o: int(o.item[1:])),
         ("Decimal costs", "cost_usd", lambda o: Decimal(str(o.cost_usd))),
         ("Fraction costs", "cost_usd", lambda o: Fraction(str(o.cost_usd)))]


@pytest.mark.parametrize("field, make", [(f, m) for _, f, m in WHOLE], ids=[i for i, _, _ in WHOLE])
def test_a_whole_matrix_in_a_form_outcome_does_not_annotate_is_refused(field, make):
    outs = [replace(o, **{field: make(o)}) for o in _base()]
    with pytest.raises(ValueError) as info:
        _run(outs)
    assert str(info.value) == _words(outs[0], field, getattr(outs[0], field))


def test_the_recovery_the_block_names_gives_the_bool_and_float_result():
    flags = [replace(o, correct=bool(int(o.correct)), cost_usd=float(Decimal(str(o.cost_usd)))) for o in _base()]
    assert json.dumps(_run(flags), sort_keys=True) == json.dumps(_run(_base()), sort_keys=True)


def test_a_nan_cost_on_an_item_one_seed_holds_out_is_refused():
    # review iter-1137 should-fix 1: with seeds=[0] v1.1142 returned this one's NaN in the result
    outs = _base()
    outs[2] = replace(outs[2], cost_usd=float("nan"))
    assert (outs[2].item, outs[2].model) == ("q01", CHEAP)
    with pytest.raises(ValueError) as info:
        evaluate(outs, [0.7], seeds=[0], min_samples=10)
    assert str(info.value) == _words(outs[2], "cost_usd", float("nan"))


def test_an_earlier_outcomes_cascade_refusal_comes_before_a_later_outcomes_value():
    # review iter-1137 should-fix 4: the three checks run per outcome in one loop
    outs = _base()
    outs[0] = replace(outs[0], escalated=True)
    outs[1] = replace(outs[1], cost_usd=float("nan"))
    with pytest.raises(ValueError) as info:
        _run(outs)
    assert str(info.value) == ("outcome for task 'judge', item 'q00', model 'fiction/cheap': only a cascade outcome "
                               "carries escalated")
    outs = _base()
    outs[0] = replace(outs[0], cost_usd=float("nan"))
    outs[1] = replace(outs[1], escalated=True)
    with pytest.raises(ValueError) as info:
        _run(outs)
    assert str(info.value) == _words(outs[0], "cost_usd", float("nan"))


def test_a_token_form_cost_that_overflows_is_refused_naming_the_row_and_evaluate_refuses_one_built_in_code():
    # named test_a_token_form_cost_that_overflows_is_returned_and_evaluate_refuses_it until v1.1159 (row OUTC2),
    # whose row check refuses the row (4.1 v1.1159); review iter-1137 should-fix 2
    registry = Registry([Model(id=CHEAP, family="fiction", price_in=1e300, price_out=1.0, context_window=1000)])
    rows = [{"task": o.task, "item": o.item, "model": o.model, "correct": o.correct, "cost_usd": o.cost_usd}
            for o in _base()]
    rows[0] = {"task": "judge", "item": "q00", "model": CHEAP, "correct": False, "input_tokens": 10 ** 12,
               "output_tokens": 0}
    with pytest.raises(ValueError) as info:  # from v1.1159 (row OUTC2)
        outcomes_from_rows(rows, registry)
    assert str(info.value) == "token counts must give a finite cost >= 0 at the registry's prices: " + repr(rows[0])
    outs = list(outcomes_from_rows(rows[1:], registry))
    outs.insert(0, Outcome("judge", "q00", CHEAP, False, float("inf")))  # such an Outcome built in code
    with pytest.raises(ValueError) as info:
        _run(outs)
    assert str(info.value) == _words(outs[0], "cost_usd", float("inf"))


def test_the_values_come_before_the_cascade_rules_and_the_slice():
    outs = _base()
    outs[0] = replace(outs[0], model="a>b>c", cost_usd=float("nan"))
    with pytest.raises(ValueError) as info:
        _run(outs)
    assert str(info.value) == _words(outs[0], "cost_usd", float("nan"))
    outs = _base()
    outs[0] = replace(outs[0], slice=" hard", correct=None)
    with pytest.raises(ValueError) as info:
        _run(outs)
    assert str(info.value) == _words(outs[0], "correct", None)
    outs = _base()
    outs[0] = replace(outs[0], escalated=True)
    with pytest.raises(ValueError, match="only a cascade outcome carries escalated"):
        _run(outs)


def test_the_run_options_are_checked_first():
    outs = _base()
    outs[0] = replace(outs[0], cost_usd=float("nan"))
    with pytest.raises(ValueError, match="bars must be distinct finite numbers"):
        evaluate(outs, [2.0], seeds=range(2), min_samples=10)
    with pytest.raises(ValueError, match="min_samples must be an integer >= 1"):
        evaluate(outs, [0.7], seeds=range(2), min_samples=0)
    with pytest.raises(ValueError, match="^no outcomes$"):
        evaluate([], [0.7])


def test_int_and_float_costs_give_the_same_result():
    floats = _run(_base())
    ints = [replace(o, cost_usd=0 if o.model == CHEAP else 1) for o in _base()]
    as_floats = [replace(o, cost_usd=0.0 if o.model == CHEAP else 1.0) for o in _base()]
    assert json.dumps(_run(ints), sort_keys=True) == json.dumps(_run(as_floats), sort_keys=True)
    assert "NaN" not in json.dumps(floats) and "Infinity" not in json.dumps(floats)


def test_a_str_subclass_item_is_taken_and_gives_the_same_result():
    class Name(str):
        pass
    plain = _run(_base())
    sub = _run([replace(o, item=Name(o.item)) for o in _base()])
    assert json.dumps(sub, sort_keys=True) == json.dumps(plain, sort_keys=True)


def test_a_str_subclass_task_is_still_refused_later_in_adds_words():
    class Name(str):
        pass
    with pytest.raises(ValueError) as info:
        _run([replace(o, task=Name(o.task)) for o in _base()])
    assert str(info.value) == "task must be a non-empty string, got 'judge' of type Name"


def test_a_str_subclass_model_is_still_refused_later_in_adds_words():
    # review iter-1137 should-fix 3
    class Name(str):
        pass
    with pytest.raises(ValueError) as info:
        _run([replace(o, model=Name(o.model)) for o in _base()])
    assert str(info.value) == "model_id must be a non-empty string, got 'fiction/cheap' of type Name"


def test_outcomes_from_rows_give_outcomes_that_pass():
    rows = [{"task": o.task, "item": o.item, "model": o.model, "correct": o.correct, "cost_usd": o.cost_usd}
            for o in _base()]
    assert json.dumps(_run(outcomes_from_rows(rows)), sort_keys=True) == json.dumps(_run(_base()), sort_keys=True)


def test_outcome_itself_is_unchanged():
    assert "__post_init__" not in vars(Outcome)
    o = Outcome(5, 0, None, "no", float("nan"))
    assert (o.task, o.item, o.model, o.correct, o.slice, o.escalated) == (5, 0, None, "no", None, None)


def test_the_code_checks_the_values_ahead_of_the_cascade_rules():
    src = inspect.getsource(evaluate_module.evaluate)
    assert src.count("_check_outcome_values(o)") == 1
    assert src.index("_check_outcome_values(o)") < src.index("_check_cascade_outcome(o)") \
        < src.index("_check_outcome_slice(o)") < src.index("models = sorted(")
    assert callable(evaluate_module._check_outcome_values) and callable(evaluate_module._is_cost)
    assert "_check_outcome_values" not in inspect.getsource(delegation_module)


@pytest.mark.parametrize("value, ok", [(0, True), (0.0, True), (1, True), (2.5, True), (HUGE, False), (LONG, False),
                                       (float("nan"), False), (float("inf"), False), (-0.5, False), (True, False),
                                       (False, False), ("1", False), (None, False), (Decimal("0.1"), False),
                                       (Fraction(1, 10), False)],
                         ids=["0", "0.0", "1", "2.5", "10**400", "10**5000", "nan", "inf", "-0.5", "True", "False",
                              "str", "None", "Decimal", "Fraction"])
def test_is_cost(value, ok):
    assert evaluate_module._is_cost(value) is ok


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "Outcome" in model_routing.__all__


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


def test_the_block_follows_v1_971s_and_ends_12_1():
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_evaluate_gzip_matrix_v1_971.py): ")
    assert lines[end] == "" and lines[end + 1] == "### 12.2 Split"
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 12.1 Outcome matrix"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Why in `evaluate` and not in `Outcome`", "  - Unchanged",
        "  - No major version", "  - Not in this version", "  - Restated in place", "  - Code and tests"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    outs = _base()
    outs[0] = replace(outs[0], cost_usd=float("nan"))
    with pytest.raises(ValueError) as info:
        _run(outs)
    assert "`ValueError: " + str(info.value) + "`" in text
    assert "`outcome for task <task>, item <item>, model <model>: <field> must be <form>, got <value>`" in text
    for form in ("`a non-empty string`", "`True or False`", "`a finite number >= 0`",
                 "`a value of type <type> whose repr raised`"):
        assert form in text
    assert "(tests/test_evaluate_outcome_values_v1_1143.py)" in text and "row OUTC2" in text
    for named in ("`seeds=[0]`", "`decimal.Decimal`", "`fractions.Fraction`", "`str(item)`, `bool(correct)` and "
                  "`float(cost)`", "review iter-1137 must-fix 1", "`model_id must be a non-empty string, got "
                  "'fiction/cheap' of type Name`", "`'NoneType' and 'str'`"):
        assert named in text


def test_the_4_3_v1_1095_and_v1_1132_sentences_are_restated_in_place():
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count("is refused there with `.add`'s words, where to v1.1094 it was counted (from v1.1143 "
                      "`evaluate` refuses such an `Outcome` before any sort or count, naming it and its field, `task` "
                      "or `model`, in `.add`'s form, 12.1 v1.1143; restated at v1.1143, row OUTC1); `outcomes_from_rows` "
                      "already refuses "
                      "such a row (review iter-1076 should-fix 5).") == 1
    assert text.count("`evaluate` given a hand-built `Outcome` of task `5` or model `\"\"` (from v1.1143 refused in "
                      "12.1 v1.1143's words, the outcome and its field named in `.add`'s form; restated at v1.1143, "
                      "row OUTC1); the words,") == 1
    assert text.count("as `.add`'s words come first for a matrix task `5` from v1.1095 (from v1.1143 12.1 v1.1143's "
                      "outcome check comes first for one, naming its outcome; restated at v1.1143, row OUTC1); no cell "
                      "is routed.") == 1


def test_the_changelog_holds_v1_1143_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1143_and_the_status_line_leads_with_it until v1.1144 (row EST1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1143_and_its_clause_comes_second_in_the_status_line until v1.1147 (row CI38h),
    # whose clause made v1.1143's the line's last, and
    # test_the_changelog_holds_v1_1143_and_its_clause_ends_the_status_line until v1.1148 (row CI38i),
    # whose clause pushed v1.1143's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-62] == LINE
    assert line[-63].startswith("- v1.1142 (2026-12-26): ")
    assert line[-61].startswith("- v1.1144 (2026-12-27): ")  # from v1.1144 (row EST1)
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
    assert sum(x.startswith("- v1.1143 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row EST1); v1.1143, " not in status and CLAUSE not in status  # from v1.1148 (row CI38i), whose clause pushed v1.1143's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row BUDF1)" not in status and "; v1.1138, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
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
