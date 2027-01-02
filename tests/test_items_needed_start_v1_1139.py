"""DESIGN 4.3 v1.1139 (row ITEMS1, SCOUT iter 1130 probe; 4.3 v1.140, v1.141 and v1.1073): `items_needed` scans from
the smaller of `max_items` and a start count past which every count clears, and returns bar 0's answer and that of a
success below the bar at once, so for a gap of at least 10**-9 its time no longer grows with `max_items`, where to
v1.1138 it computed one bound per count from `max_items` down; every answer is v1.1138's. Committed ahead of the code
(v1.1139 red commit); review iter-1133's fixes added after it.
"""

import ast
import contextlib
import inspect
import io
import itertools
import math
import time
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

import pytest

import model_routing
from model_routing import items_needed, wilson_lower_bound
from model_routing import stats as stats_module
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
MARK = "restated at v1.1139, row ITEMS1"
CAP = 200_000  # a scan past this many bounds is the v1.1138 one; the stand-in ends it
CLAUSE = ("v1.1139, spec, code and tests: `items_needed` scans from the smaller of `max_items` and a start count past "
          "which every count clears, so `items_needed(0.9, 0.8, 0.95, 10**12)` answers 74 after 22 bounds where it "
          "would have computed about 10**12, and every answer is as before (row ITEMS1)")
LINE = ("- v1.1139 (2026-12-26): spec, code and tests (4.3, row ITEMS1, SCOUT iter 1130 probe). `items_needed` scans "
        "from the smaller of `max_items` and a start count, set by the success, the bar and the confidence, past which "
        "every count clears, and returns bar 0's answer and that of a success below the bar at once, so for a gap of "
        "at least 10**-9 its time no longer grows with `max_items`; `plan --max-items 1000000000000` answers at once, "
        "and every answer is as before.")
SUCCESSES = [0.0, 0.05, 0.1, 0.29, 0.3, 0.5, 0.6, 0.7, 0.73, 0.8, 0.81, 0.85, 0.9, 0.95, 0.99, 1.0]
BARS = [0.0, 0.05, 0.205, 0.3, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0]
CONFIDENCES = [0.5, 0.8, 0.9, 0.95, 0.99, 0.999999]


class _Stopped(Exception):
    """Raised by the stand-in bound once a scan passes CAP bounds."""


@pytest.fixture
def bounds(monkeypatch):
    """Counts the Wilson bounds `items_needed` computes, through the name it calls, and ends a scan past CAP."""
    real = stats_module.wilson_lower_bound
    count = [0]

    def counted(successes, trials, confidence=0.95):
        count[0] += 1
        if count[0] > CAP:
            raise _Stopped(f"over {CAP} bounds: the scan runs from max_items")
        return real(successes, trials, confidence)

    monkeypatch.setattr(stats_module, "wilson_lower_bound", counted)
    return count


def v1_1138(success, bar, confidence, max_items):
    """v1.1138's `items_needed` after its argument checks: one bound per count from `max_items` down (4.3 v1.140)."""
    s = Fraction(repr(float(success)))
    needed = None
    for n in range(max_items, 0, -1):
        if wilson_lower_bound(math.floor(n * s), n, confidence) < bar:
            break
        needed = n
    return needed


def holds(success, bar, confidence, n):
    """The rule item's two inequalities at the count n, written apart from the code (4.3 v1.1139)."""
    gap = Fraction(repr(float(success))) - Fraction(bar)
    d, f = gap * 9 / 10, Fraction(bar) + gap / 10
    z = Fraction(NormalDist().inv_cdf(1 - (1 - confidence) / 2))
    a = d * n - 1
    return a > 0 and a * a >= z * z * f * (1 - f) * n


def least(success, bar, confidence):
    return next(n for n in itertools.count(1) if holds(success, bar, confidence, n))


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


# --- the probe and the time -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("max_items", [10**6, 10**12, 2**63], ids=["1e6", "1e12", "2**63"])
def test_the_probe_calls_answer_74_within_a_second_after_22_bounds(bounds, max_items):
    began = time.perf_counter()
    assert items_needed(0.9, 0.8, 0.95, max_items) == 74
    assert time.perf_counter() - began < 1.0
    assert bounds[0] == 22  # counts 94 down to 73, the first below the bar


@pytest.mark.parametrize("max_items, computed", [(94, 22), (95, 22), (10**4, 22), (93, 21), (80, 8), (74, 2),
                                                 (73, 1)])
def test_below_the_start_the_scan_is_v1_1138s_count_for_count(bounds, max_items, computed):
    assert items_needed(0.9, 0.8, 0.95, max_items) == (None if max_items == 73 else 74)
    assert bounds[0] == computed  # from min(max_items, 94) down to 73, or 73 alone


def test_plan_with_a_large_max_items_prints_the_default_lines_at_once(bounds):
    def run(argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()
    began = time.perf_counter()
    large = run(["plan", "--success", "0.9", "--bar", "0.8", "--max-items", "1000000000000"])
    assert time.perf_counter() - began < 1.0
    assert bounds[0] == 22
    assert large == run(["plan", "--success", "0.9", "--bar", "0.8"])
    code, out, err = large
    assert code == 0 and err == ""
    assert out.split("\n")[3:6] == ["items:       74", "successes:   66", "lower_bound: 0.800912"]


@pytest.mark.parametrize("success, bar, answer", [(0.0, 0.0, 1), (0.5, 0.0, 1), (1.0, 0, 1), (0.5, 0.8, None),
                                                  (0.0, 0.5, None), (0.79, 0.8, None), (0.9999, 1.0, None)])
def test_bar_zero_and_a_success_below_the_bar_compute_no_bound(bounds, success, bar, answer):
    # named test_bar_zero_and_a_success_at_or_below_the_bar_compute_no_bound until review iter-1133 must-fix 1
    assert items_needed(success, bar, 0.95, 10**12) == answer
    assert bounds[0] == 0


@pytest.mark.parametrize("success", [0.8, 1.0, 0.3, 0.5])
def test_a_success_equal_to_the_bar_is_scanned_as_at_v1_1138(bounds, success):
    assert items_needed(success, success, 0.95, 10**12) is None
    assert bounds[0] == 1  # the count 10**12, below the bar, as v1.1138 computed it


@pytest.mark.parametrize("success, confidence, max_items, answer", [
    (1.0, 1e-9, 10, 1), (0.5, 1e-17, 10, 10), (1.0, 1e-12, 1000, 1), (0.5, 1e-15, 1000, 1000),
    (0.3, 1e-17, 1000, 1000), (0.9, 2e-16, 300, 300)])
def test_a_float_bound_that_ties_the_bar_gives_v1_1138s_answer(success, confidence, max_items, answer):
    # review iter-1133 must-fix 1: at success == bar the float bound can equal the bar where the exact one is below it
    expected = v1_1138(success, success, confidence, max_items)
    assert items_needed(success, success, confidence, max_items) == expected == answer


def test_a_max_items_past_a_floats_range_gets_its_answer_where_v1_1138_raised():
    # review iter-1133 should-fix 2: v1.1138's first bound at 10**400 raised OverflowError (row WIL1)
    with pytest.raises(ValueError) as info:
        v1_1138(0.9, 0.8, 0.95, 10**400)  # from v1.1158 (row WIL1): the bound refuses the count v1.1138's raised at
    assert str(info.value) == "trials is too large for the bound's floating-point arithmetic, got " + str(10**400)  # review iter-1155 should-fix 1
    assert items_needed(0.9, 0.8, 0.95, 10**400) == 74
    assert items_needed(0.5, 0.8, 0.95, 10**400) is None
    with pytest.raises(ValueError) as info:
        items_needed(0.5000000009, 0.5, 0.95, 10**400)  # no start; OverflowError until v1.1158 (row WIL1)
    assert str(info.value) == "max_items is too large for the bound's floating-point arithmetic, got " + str(10**400)  # review iter-1155 should-fix 1


def test_a_gap_below_one_billionth_has_no_start_and_scans_from_max_items(bounds):
    assert stats_module._scan_start(0.5000000009, 0.5, 0.95) is None  # a gap of 9 * 10**-10
    assert isinstance(stats_module._scan_start(0.500000001, 0.5, 0.95), int)  # 10**-9 exactly
    assert stats_module._scan_start(0.800000001, 0.8, 0.95) is None  # 10**-9 less the float 0.8's excess
    assert items_needed(0.5000000009, 0.5, 0.95, 1000) is None
    assert bounds[0] == 1  # the count 1000, as v1.1138 computed it


def test_the_argument_checks_come_first():
    for kwargs in [{"success": "0.9"}, {"bar": float("nan")}, {"confidence": 1}, {"max_items": 0},
                   {"max_items": True}, {"bar": -0.01}]:
        args = {"success": 0.9, "bar": 0.0, "confidence": 0.95, "max_items": 10**12}
        args.update(kwargs)
        with pytest.raises(ValueError):
            items_needed(**args)


# --- every answer is v1.1138's --------------------------------------------------------------------------------------

@pytest.mark.parametrize("confidence", CONFIDENCES)
def test_the_answer_is_v1_1138s_over_the_grid_at_ten_thousand(confidence):
    for success, bar in itertools.product(SUCCESSES, BARS):
        assert items_needed(success, bar, confidence, 10**4) == v1_1138(success, bar, confidence, 10**4), \
            (success, bar, confidence)


@pytest.mark.parametrize("success, bar, confidence", [(0.81, 0.8, 0.95), (0.83, 0.8, 0.9), (0.62, 0.6, 0.99),
                                                      (0.9, 0.89, 0.95), (0.505, 0.5, 0.95)])
def test_the_answer_is_v1_1138s_near_the_bar_at_a_hundred_thousand(success, bar, confidence):
    expected = v1_1138(success, bar, confidence, 10**5)
    assert expected is not None and items_needed(success, bar, confidence, 10**5) == expected


# --- the start ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("success, bar, confidence, start", [
    (0.9, 0.8, 0.95, 94), (0.85, 0.8, 0.95, 341), (0.81, 0.8, 0.95, 7781), (1.0, 0.9, 0.95, 59),
    (0.9, 0.8, 0.9, 72), (0.3, 0.0, 0.95, 7)])
def test_the_start_is_the_least_count_with_the_inequalities(success, bar, confidence, start):
    assert stats_module._scan_start(success, bar, confidence) == start == least(success, bar, confidence)


def test_the_start_at_success_0_801():
    start = stats_module._scan_start(0.801, 0.8, 0.95)
    assert start == 760743
    assert holds(0.801, 0.8, 0.95, start) and not holds(0.801, 0.8, 0.95, start - 1)


@pytest.mark.parametrize("success, bar, confidence", [(0.9, 0.8, 0.95), (0.81, 0.8, 0.95), (1.0, 0.9, 0.99),
                                                      (0.3, 0.05, 0.5)])
def test_every_count_from_the_start_clears_by_a_tenth_of_the_gap(success, bar, confidence):
    start = stats_module._scan_start(success, bar, confidence)
    s = Fraction(repr(float(success)))
    floor_bar = bar + float(s - Fraction(bar)) / 10
    for m in range(start, start + 3000):
        assert wilson_lower_bound(math.floor(m * s), m, confidence) >= floor_bar - 1e-12, m


def test_the_blocks_numbers(bounds):
    for success, answer, computed in [(0.81, 6338, 1445), (0.801, 616599, 144146), (1.0, 35, 26)]:
        bounds[0] = 0
        assert items_needed(success, 0.8 if success < 1 else 0.9, 0.95, 10**12) == answer
        assert bounds[0] == computed
    z = NormalDist().inv_cdf(1 - (1 - (1 - 2.0 ** -52)) / 2)
    assert 8.2 < z < 8.21  # the largest z any confidence inv_cdf takes gives
    with pytest.raises(ValueError):
        NormalDist().inv_cdf(1 - (1 - (1 - 2.0 ** -53)) / 2)


# --- code and docs --------------------------------------------------------------------------------------------------

def test_the_code_scans_from_the_smaller_of_max_items_and_the_start():
    tree = ast.parse(inspect.getsource(stats_module.items_needed))
    loops = [n for n in ast.walk(tree) if isinstance(n, ast.For)]
    assert len(loops) == 1
    assert ast.unparse(loops[0].iter) == "range(max_items if start is None else min(max_items, start), 0, -1)"
    assert "start = _scan_start(success, bar, confidence)" in [ast.unparse(s) for s in tree.body[0].body]


def test_the_docstring_names_the_rule():
    doc = " ".join(items_needed.__doc__.split())
    assert ("The scan starts at the smaller of ``max_items`` and ``_scan_start``'s count, past which every count "
            "clears, and bar 0 and a success below the bar are answered at once, so for a gap of at least 10**-9 the "
            "time does not grow with ``max_items`` (DESIGN 4.3 v1.1139)." in doc)


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "items_needed" in model_routing.__all__
    assert "_scan_start" not in model_routing.__all__


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1139 `items_needed` scans from a start count "
                                                         "(row ITEMS1, ")]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1133s_and_v1_1158s_follows_it():
    # named test_the_block_follows_v1_1133s_and_ends_4_3 until v1.1158 (row WIL1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - v1.1133 code and tests: ")
    assert lines[end].startswith("- v1.1158 the bound's arguments past a float's range (row WIL1, ")  # from v1.1158 (row WIL1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Why every answer is v1.1138's", "  - Time", "  - Commands", "  - No major version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_items_needed_start_v1_1139.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_and_the_rule():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for old in ("9,928", "99,928", "999,928", "999,999,999,928"):  # 10**k - 73 + 1, v1.1138's bounds
        assert old in text
    assert [10**k - 73 + 1 for k in (4, 5, 6, 12)] == [9928, 99928, 999928, 999999999928]
    for words in ("`d = 9 * gap / 10`, `f = bar + gap / 10`", "`NormalDist().inv_cdf(1 - (1 - confidence) / 2)`",
                  "`(d * n - 1) ** 2 >= z * z * f * (1 - f) * n`", "a gap of at least `10**-9`",
                  "computes 22 bounds at every N from 94 up", "the start is 7,781 and the answer 6,338, 1,445 bounds",
                  "the start is 760,743 and the answer 616,599", "costs 144,146 bounds", "z` is at most 8.21",
                  "`min(max_items, start)`", "tests/test_items_needed_start_v1_1139.py",
                  f"ends a scan past {CAP:,} bounds", "`items_needed(1.0, 1.0, 1e-9, 10)` is 1",
                  "`items_needed(0.5, 0.5, 1e-17, 10)` is 10", "about 9.9 * 10**11 bounds",
                  "`items_needed(0.9, 0.8, 0.95, 10**400)` is 74", "`items_needed(0.5000000009, 0.5, 0.95, 10**400)`",
                  "the square root of a small argument"):
        assert words in text, words
    assert (1 / 0.9) ** 2 == pytest.approx(1.2346, abs=1e-4)


def test_the_two_v1_140_items_gain_their_restated_words():
    lines = _lines()
    [args] = [x for x in lines if x.startswith("  - arguments: `success` and `bar` are finite real numbers that are "
                                               "not bools, ")]
    assert args.endswith("It computes one bound per count from `max_items` down, so its time is linear in "
                         "`max_items` (from v1.1139 it scans from the smaller of `max_items` and a start count set by "
                         "`success`, `bar` and `confidence`, so its time no longer grows with `max_items` past that "
                         "start, 4.3 v1.1139; " + MARK + ")")
    [third] = [x for x in lines if x.startswith("  - with `bar > 0` the answer is `None` whenever `success <= bar`, ")]
    assert third.endswith(", 35 (`9 * z*z` is 34.573). From v1.1139 `items_needed` returns bar 0's answer, and None "
                          "for a success below the bar, at once, with no bound computed; at `success == bar` it scans "
                          "as before, since a floating-point bound can equal the bar there (4.3 v1.1139; " + MARK + ")")
    assert sum(MARK in x for x in lines) == 3  # the two restated items and v1.1139's own restated item


def test_the_changelog_holds_v1_1139_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1139_and_the_status_line_leads_with_it until v1.1140 (row REPBY1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1139_and_its_clause_comes_second_in_the_status_line until v1.1143 (row OUTC1),
    # whose clause made v1.1139's the line's last, and
    # test_the_changelog_holds_v1_1139_and_its_clause_ends_the_status_line until v1.1144 (row EST1),
    # whose clause pushed v1.1139's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-66] == LINE
    assert line[-67].startswith("- v1.1138 (2026-12-26): ")
    assert line[-65].startswith("- v1.1140 (2026-12-26): ")  # from v1.1140 (row REPBY1)
    assert line[-64].startswith("- v1.1141 (2026-12-26): ")  # from v1.1141 (row CI38f)
    assert line[-63].startswith("- v1.1142 (2026-12-26): ")  # from v1.1142 (row CI38g)
    assert line[-62].startswith("- v1.1143 (2026-12-27): ")  # from v1.1143 (row OUTC1)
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
    assert sum(x.startswith("- v1.1139 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row REPBY1); v1.1139, " not in status and CLAUSE not in status  # from v1.1144 (row EST1), whose clause pushed v1.1139's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row BUD4)" not in status and "; v1.1134, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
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
