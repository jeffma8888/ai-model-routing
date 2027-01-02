"""DESIGN 4.2 v1.1150, restated at v1.1151 (row TASK5a, review iter-1145 should-fix 1 and 2, nits 1 and 2): a value
whose `__repr__` raises an `Exception` is refused as the `ValueError`, while one that raises a `BaseException` that is
no `Exception` still ends the refusal in it, since `_shown` catches `Exception` alone; the five refusals the review
named and the nine cases v1.1150's test skips are each pinned in their words. No function, message or output change.
"""

from pathlib import Path

import pytest

from model_routing import Cascade, Task, Workflow

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
MARK = "restated at v1.1151, row TASK5a, review iter-1145 should-fix 1"
CLAUSE = ("v1.1151, docs and tests: DESIGN 4.2's v1.1150 block says a value whose `__repr__` raises an `Exception` is "
          "refused as the `ValueError`, while one that raises another `BaseException` still ends the refusal in it, "
          "and the `_shown` count test pins each function's calls exactly (row TASK5a)")
LINE = ("- v1.1151 (2026-12-28): docs and tests (4.2, row TASK5a, review iter-1145 should-fix 1 and 2, nit 2). DESIGN "
        "4.2's v1.1150 block says a value whose `__repr__` raises an `Exception` is refused as the `ValueError`, while "
        "one that raises another `BaseException`, `KeyboardInterrupt` say, still ends the refusal in it; v1.1150's "
        "count test pins each function's `_shown` calls exactly, and five refusals the review named and nine skipped "
        "cases gain a test. No function, message or output changes.")
ODD = "a value of type Odd whose repr raised"
LOUD = "a value of type Loud whose repr raised"


class Exit:
    """A value whose own `__repr__` raises `SystemExit`, a `BaseException` that is no `Exception`."""

    def __repr__(self):
        raise SystemExit("no repr")


class Interrupt:
    """A value whose own `__repr__` raises `KeyboardInterrupt`."""

    def __repr__(self):
        raise KeyboardInterrupt("no repr")


class Odd(str):
    """A `str` subclass whose `repr` raises a `RuntimeError`, so a refusal that names it shows it by `_shown`."""

    def __repr__(self):
        raise RuntimeError("no repr")


class Loud:
    """A value whose `__repr__` raises a `RuntimeError` and whose negation is itself (nit 2)."""

    def __repr__(self):
        raise RuntimeError("no repr")

    def __neg__(self):
        return self


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1150 a task's, a cascade's and a workflow's refused "
                                                         "value shown by `_shown` (row TASK5, ")]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines[at:end]


def _item(head):
    [line] = [x for x in _block() if x.startswith("  - " + head + ": ") or x.startswith("  - " + head + " (")]
    return line


def _task(**kw):
    kw.setdefault("bar", 0.9)
    return Task(name="x", **kw)


def _workflow(**kw):
    base = {"id": "w", "steps": ["a", "b"], "bar": 0.7}
    base.update(kw)
    return Workflow(**base)


def _refusal(build, **kw):
    with pytest.raises(ValueError) as caught:
        build(**kw)
    return str(caught.value)


@pytest.mark.parametrize("build,kw", [
    (_task, {"bar": Exit()}),
    (_task, {"confidence": Exit()}),
    (_task, {"exclude_families": ["acme", Exit()]}),
    (_workflow, {"bar": Exit()}),
    (_workflow, {"steps": ["a", Exit()]}),
    (lambda **kw: Cascade(**kw), {"cheap": Exit(), "strong": "b/strong", "signal": "s"}),
], ids=["task bar", "task confidence", "task families item", "workflow bar", "workflow step", "cascade cheap"])
def test_a_repr_that_raises_system_exit_still_ends_the_refusal_in_it(build, kw):
    with pytest.raises(SystemExit) as caught:
        build(**kw)
    assert caught.value.args == ("no repr",)


def test_a_repr_that_raises_keyboard_interrupt_still_ends_the_refusal_in_it():
    with pytest.raises(KeyboardInterrupt) as caught:
        _task(bar=Interrupt())
    assert caught.value.args == ("no repr",)


FAMILIES = "task 'x': exclude_families must be an iterable of non-empty strings, not a str or bytes, got "


@pytest.mark.parametrize("build,kw,message", [
    (_task, {"exclude_families": Odd("abc")}, FAMILIES + ODD),
    (_task, {"exclude_families": ["acme", Odd(" b")]},
     FAMILIES + "a value of type list whose repr raised, which holds " + ODD + ", with white space at either end"),
    (_task, {"shadow_route": Odd(" a")},
     "task 'x': shadow_route must be None or a non-empty str, got " + ODD + ", with white space at either end"),
    (_workflow, {"checks": [(Odd("a"), Odd("b"))]},
     "workflow 'w': step " + ODD + " checks " + ODD + ", which is not an earlier step"),
    (_workflow, {"steps": ["a", "b", "c"], "checks": [(Odd("c"), "a"), (Odd("c"), "b")]},
     "workflow 'w': checks names step " + ODD + " twice as a checking step"),
    (_workflow, {"checks": [("b", Loud())]},
     "workflow 'w': check a value of type tuple whose repr raised: " + LOUD + " is not a step"),
], ids=["families a str subclass", "padded families item", "padded shadow route", "check of a later step",
        "checking step twice", "check of no step"])
def test_the_refusals_the_review_named_show_a_value_whose_repr_raises_by_shown(build, kw, message):
    assert _refusal(build, **kw) == message


NEGATED = [
    ("bar-", {"bar": -Loud()}, "bar must be a finite number in [0, 1] that is not a bool, got "),
    ("min_samples", {"min_samples": -Loud()}, "min_samples must be an int >= 1 that is not a bool, got "),
    ("expected_input_tokens", {"expected_input_tokens": -Loud()},
     "expected_input_tokens must be an int >= 0 that is not a bool, got "),
    ("expected_output_tokens", {"expected_output_tokens": -Loud()},
     "expected_output_tokens must be an int >= 0 that is not a bool, got "),
    ("max_fallbacks", {"max_fallbacks": -Loud()}, "max_fallbacks must be an int >= 0 that is not a bool, got "),
    ("max_p95_ms", {"max_p95_ms": -Loud()},
     "max_p95_ms must be None or a finite number above 0 that is not a bool, got "),
    ("max_delegation_depth", {"max_delegation_depth": -Loud()},
     "max_delegation_depth must be None or an int >= 0 that is not a bool, got "),
    ("cache_miss_calls", {"cache_miss_calls": -Loud()}, "cache_miss_calls must be an int >= 1 that is not a bool, got "),
]


@pytest.mark.parametrize("field,kw,words", NEGATED, ids=[c[0] for c in NEGATED])
def test_the_negated_task_cases_v1_1150_skips_refuse_such_a_value_as_a_value_error(field, kw, words):
    assert _refusal(_task, **kw) == "task 'x': " + words + LOUD


def test_the_negated_workflow_case_v1_1150_skips_refuses_such_a_value_as_a_value_error():
    assert _refusal(_workflow, min_samples=-Loud()) == (
        "workflow 'w': min_samples must be an int >= 1 that is not a bool, got " + LOUD)


def test_the_restated_items_say_what_shown_catches():
    rule = _item("Rule")
    assert "the value's `repr` or, when that raises an `Exception`, `a value of type <type> whose repr raised` " \
           "(`_shown` catches `Exception` alone, as the Messages item says; " + MARK + ")," in rule
    messages = _item("Messages")
    assert "as a `ValueError`, whatever `Exception` its `__repr__` raised (one that raises a `BaseException` that " \
           "is no `Exception`, `KeyboardInterrupt` or `SystemExit` say, still ends the refusal in it, as at v1.1149, " \
           "since `_shown` catches `Exception` alone and an interrupt or an exit is no fault of the value; " \
           + MARK + ")." in messages
    assert "whatever its `__repr__` raised" not in messages
    major = _item("No major version")
    assert "and a value whose `__repr__` raised another `Exception` now gets the `ValueError` the docstrings state " \
           "(one whose `__repr__` raises a `BaseException` that is no `Exception` raises it as at v1.1149; " \
           + MARK + ")." in major
    assert "raised another type" not in major


def test_the_mark_is_in_the_three_restated_items_alone():
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 1 + 1 + 1
    assert [x.split(":", 1)[0] for x in _block() if MARK in x] == ["  - Rule", "  - Messages", "  - No major version"]


def test_the_restated_in_place_and_tests_items_name_v1_1151():
    restated = _item("Restated in place")
    assert restated.endswith(
        "each marked `from v1.1150 (row TASK5)`. From v1.1151 (row TASK5a, review iter-1145 should-fix 1 and 2, nits "
        "1 and 2) the Rule, Messages and No major version items each gain a parenthesis on a `__repr__` that raises a "
        "`BaseException` that is no `Exception`; no function, message or output changes, and the class docstrings "
        "keep their words. v1.1150's Status clause, CHANGELOG line and test constant stay as written, the clause "
        "quoting the interpreter's words with no interpreter named, which this block's lead names, Python 3.10.20, "
        "and a later interpreter may word otherwise (nit 1).")
    tests = _item("Tests")
    assert tests.startswith("  - Tests (tests/test_task_values_shown_v1_1150.py): ")
    assert tests.endswith(
        "the Status line and the CHANGELOG line. From v1.1151 (row TASK5a, review iter-1145 should-fix 1 and 2, nit "
        "2) v1.1150's count test pins each of the six functions' `_shown` calls with `==`, marked `from v1.1151 (row "
        "TASK5a)`, and tests/test_task_values_restated_v1_1151.py holds: each restated item and its mark; a "
        "`__repr__` that raises `SystemExit` or `KeyboardInterrupt` ending a `Task`'s, a `Cascade`'s and a "
        "`Workflow`'s refusal in it; the five refusals the review named, an `exclude_families` that is a `str` "
        "subclass whose `repr` raises, a padded such item, a padded such `shadow_route`, and `checks` naming such "
        "steps, one checking a later step and one named twice, each in its words with `_shown`'s text; the nine cases "
        "v1.1150's test skips, run with a value whose `__repr__` raises and whose negation is itself; the CHANGELOG "
        "line and the Status line.")
    for x in _block():
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_changelog_holds_v1_1151_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1151_and_the_status_line_leads_with_it until v1.1152 (row RW2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1151_and_its_clause_comes_second_in_the_status_line until v1.1155 (row TIER1),
    # whose clause made v1.1151's the line's last, and
    # test_the_changelog_holds_v1_1151_and_its_clause_ends_the_status_line until v1.1156 (row TASKTOK1),
    # whose clause pushed v1.1151's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-54] == LINE
    assert line[-55].startswith("- v1.1150 (2026-12-27): ")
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
    assert sum(x.startswith("- v1.1151 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row RW2); v1.1151, " not in status and CLAUSE not in status  # from v1.1156 (row TASKTOK1), whose clause pushed v1.1151's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SPLIT1)" not in status and "; v1.1146, " not in status  # from v1.1204 (row CL1)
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
