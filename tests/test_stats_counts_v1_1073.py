"""DESIGN 4.3 v1.1073 (row COUNT1, SCOUT iter 1050 probe): `wilson_lower_bound` and `Stats.add` refuse a
count that is no int or is a bool, and `wilson_lower_bound` a confidence that is not a finite number in
(0, 1), each with a `ValueError` naming the values, before any value is computed, so `Stats.save` never
writes a count `Stats.load` refuses.

To v1.1072 only the comparisons ran: `(1, 3, nan)`, `(1, nan)` and `(nan, 3)` gave a bound of 0.0,
`(1, 3, 0.0)` the point estimate (z is 0), `(True, 3)`, `(2, 3.5)` and `(2.5, 3)` a bound, a confidence
`inv_cdf` rejects a `StatisticsError` naming NormalDist's `p`, and `Stats.add` stored `(nan, 3)`,
`(2.5, 3)` and `(1, inf)`, which `Stats.save` wrote as `NaN`, `2.5` and `Infinity` and `Stats.load`
then refused.
"""

import json
from pathlib import Path
from statistics import StatisticsError

import pytest

from model_routing import Stats, wilson_lower_bound

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NAN, INF = float("nan"), float("inf")
A = "fiction/a"

# each (successes, trials) has a value that is no int or is a bool; every other value of the pair is good
BAD_COUNTS = [(NAN, 3), (1, NAN), (2.5, 3), (2, 3.5), (1, INF), (INF, INF), (1.0, 3), (2, 3.0), (True, 3),
              (1, True), (False, 0), ("1", 3), (1, "3"), (None, 3), (-1.5, 3)]
BAD_CONFIDENCES = [NAN, INF, -INF, 0.0, 0, 1.0, 1, 1.5, -1.0, -0.0, True, False, "0.95", None]
CLAUSE = ("v1.1073, spec, code and tests: `wilson_lower_bound` and `Stats.add` refuse a count that is no int or is a "
          "bool, and `wilson_lower_bound` a confidence that is not a finite number in (0, 1), with a `ValueError` "
          "naming the values, so `Stats.save` never writes a count `Stats.load` refuses (row COUNT1)")
LINE = ("- v1.1073 (2026-12-22): spec, code and tests (4.3, row COUNT1, SCOUT iter 1050 probe). `wilson_lower_bound` "
        "and `Stats.add` refuse a count that is no `int` or is a `bool`, and `wilson_lower_bound` a confidence that is "
        "not a finite number in (0, 1), each with a `ValueError` naming the values, before any value is computed, so "
        "`Stats.save` never writes a count `Stats.load` refuses, and every bound of valid arguments keeps its bits. To "
        "v1.1072 a NaN count gave a bound of 0.0, a confidence of 0 the point estimate and one of 1 a `StatisticsError`.")


def counts_line(successes, trials):
    return f"counts must be ints that are not bools, got successes={successes!r}, trials={trials!r}"


def confidence_line(confidence):
    return f"confidence must be a finite number in (0, 1), got {confidence!r}"


@pytest.mark.parametrize("successes,trials", BAD_COUNTS)
def test_wilson_lower_bound_refuses_a_count_that_is_no_int_naming_the_values(successes, trials):
    with pytest.raises(ValueError) as info:
        wilson_lower_bound(successes, trials)
    assert type(info.value) is ValueError and str(info.value) == counts_line(successes, trials)


@pytest.mark.parametrize("confidence", BAD_CONFIDENCES)
@pytest.mark.parametrize("successes,trials", [(1, 3), (0, 10), (0, 0), (10, 10)])
def test_wilson_lower_bound_refuses_a_bad_confidence_at_any_counts_the_0_trials_return_included(
        successes, trials, confidence):
    with pytest.raises(ValueError) as info:
        wilson_lower_bound(successes, trials, confidence)
    assert type(info.value) is ValueError and str(info.value) == confidence_line(confidence)


def test_the_count_types_come_first_then_the_comparisons_then_the_confidence():
    with pytest.raises(ValueError) as info:
        wilson_lower_bound(NAN, 3, NAN)
    assert str(info.value) == counts_line(NAN, 3)
    with pytest.raises(ValueError) as info:
        wilson_lower_bound(4, 3, NAN)
    assert str(info.value) == "invalid counts: successes=4, trials=3"  # the v1.1072 line, unchanged
    with pytest.raises(ValueError) as info:
        wilson_lower_bound(-1, 3, 2.0)
    assert str(info.value) == "invalid counts: successes=-1, trials=3"


@pytest.mark.parametrize("args", [(1, NAN), (1, 3, NAN), (1, 3, 0.0), (True, 3), (2, 3.5), (2.5, 3), (NAN, 3),
                                  (1, 3, False), (0, 0, 5.0)])
def test_each_probe_value_that_gave_a_number_is_refused(args):
    with pytest.raises(ValueError):
        wilson_lower_bound(*args)


@pytest.mark.parametrize("counts,value", [((27, 30), 0.743789), ((45, 50), 0.786398), ((90, 100), 0.825634),
                                          ((170, 200), 0.793944), ((10, 10), 0.722467), ((0, 10), 0.0)])
def test_the_reference_values_hold(counts, value):
    assert round(wilson_lower_bound(*counts), 6) == value


@pytest.mark.parametrize("confidence", [1e-9, 5e-324, 0.5, 0.95, 0.999999999])
def test_a_confidence_inside_0_1_still_gives_a_bound(confidence):
    assert 0.0 <= wilson_lower_bound(3, 7, confidence) <= 3 / 7
    assert wilson_lower_bound(0, 0, confidence) == 0.0 and wilson_lower_bound(0, 7, confidence) == 0.0


def test_a_confidence_whose_z_rounds_to_1_still_raises_statistics_error_at_1_or_more_trials():
    near = 0.9999999999999999
    assert 0.0 < near < 1.0 and 1 - (1 - near) / 2 == 1.0
    for counts in ((1, 3), (0, 3)):
        with pytest.raises(StatisticsError):
            wilson_lower_bound(*counts, near)
    assert wilson_lower_bound(0, 0, near) == 0.0


def test_a_count_above_2_53_is_exact_and_one_a_float_cannot_hold_is_refused():
    # named test_a_count_above_2_53_is_exact_and_one_a_float_cannot_hold_raises_overflow until v1.1158 (row WIL1)
    n = 2**53 + 1
    assert float(n) != n and n / n == 1.0
    assert wilson_lower_bound(n, n) == pytest.approx(0.9999999999999996, rel=1e-12, abs=0)
    stats = Stats()
    stats.add("t", A, n, n)
    assert stats.get("t", A) == (n, n)
    with pytest.raises(ValueError) as info:
        wilson_lower_bound(1, 2**1024)  # OverflowError until v1.1158 (row WIL1)
    assert str(info.value) == "trials is too large for the bound's floating-point arithmetic, got " + str(2**1024)  # review iter-1155 should-fix 1
    assert wilson_lower_bound(0, 2**1024) == 0.0


@pytest.mark.parametrize("successes,trials", BAD_COUNTS)
def test_stats_add_refuses_such_a_count_naming_the_values_and_adds_nothing(successes, trials):
    stats = Stats()
    stats.add("t", A, 2, 5)
    with pytest.raises(ValueError) as info:
        stats.add("t", A, successes, trials)
    assert type(info.value) is ValueError and str(info.value) == counts_line(successes, trials)
    held = stats.get("t", A)
    assert held == (2, 5) and all(type(x) is int for x in held)
    with pytest.raises(ValueError):
        stats.add("u", A, successes, trials)
    assert stats.get("u", A) == (0, 0)


@pytest.mark.parametrize("successes,trials", BAD_COUNTS)
def test_a_stats_file_saved_after_a_refused_add_loads_back_with_the_counts_held(tmp_path, successes, trials):
    stats = Stats()
    stats.add("t", A, 2, 5)
    with pytest.raises(ValueError):
        stats.add("u", A, successes, trials)
    path = tmp_path / "stats.json"
    stats.save(path)
    rows = json.loads(path.read_text(encoding="utf-8"))["stats"]
    assert [(r["task"], r["model"], r["successes"], r["trials"]) for r in rows] == [("t", A, 2, 5)]
    loaded = Stats.load(path)
    assert loaded.get("t", A) == (2, 5) and loaded.get("u", A) == (0, 0)


@pytest.mark.parametrize("successes,trials", [(0, 0), (0, 1), (3, 7), (7, 7), (2**53 + 1, 2**53 + 1)])
def test_every_count_add_takes_round_trips_through_save_and_load(tmp_path, successes, trials):
    stats = Stats()
    stats.add("t", A, successes, trials)
    path = tmp_path / "stats.json"
    stats.save(path)
    assert Stats.load(path).get("t", A) == (successes, trials)


def test_design_4_3_states_v1_1073_after_v1_715_and_before_the_stats_class():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [mine] = [x for x in lines if x.startswith("  - v1.1073 (row COUNT1, SCOUT iter 1050 probe): ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("  - v1.715 (row CI36): the pins hold with `z` moved, by a gate. ")
    assert lines[at + 1] == "- `class Stats`: in-memory map from `(task, model_id)` to `(successes, trials)`"
    for phrase in ("the arguments are checked before any value is computed, the 0-trials return included",
                   "`ValueError: counts must be ints that are not bools, got successes=<repr>, trials=<repr>`",
                   "`ValueError: confidence must be a finite number in (0, 1), got <repr>`, the line `items_needed` gives",
                   "their `invalid counts: successes=S, trials=T` unchanged",
                   "This changes three earlier sentences: ",
                   "v1.568's `for a confidence in [0, 1)` (now (0, 1); ",
                   "the `.add` line's `validates like wilson_lower_bound`, which now covers the count types",
                   "so `Stats.save` never writes a count `Stats.load` refuses",
                   "A count has no upper bound: an int above 2**53 is exact",
                   "still raises `OverflowError` from the formula's `z*z/(2n)`",
                   "(0.9999999999999999 does) passes the check",
                   "Every bound of valid arguments keeps its bits.",
                   "Tests: tests/test_stats_counts_v1_1073.py, and tests/test_wilson_zero_successes.py's "
                   "bad-confidence test"):
        assert mine.count(phrase) == 1, phrase
    assert mine.isascii() and "\u2013" not in mine and "\u2014" not in mine


def test_the_changelog_holds_v1_1073_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1073_and_the_status_line_leads_with_it until v1.1074 (row TAG1a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1073_and_its_clause_comes_second_in_the_status_line until v1.1077 (row TAG2),
    # whose clause made v1.1073's the line's last, and
    # test_the_changelog_holds_v1_1073_and_its_clause_ends_the_status_line until v1.1078 (row TAG1c),
    # whose clause pushed v1.1073's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-128] == LINE
    assert changelog[-129].startswith("- v1.1072 (2026-12-21): ")
    assert changelog[-127].startswith("- v1.1074 (2026-12-22): ")  # from v1.1074 (row TAG1a)
    assert sum(x.startswith("- v1.1073 ") for x in changelog) == 1
    assert LINE.isascii() and "\u2013" not in LINE and "\u2014" not in LINE and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1073, " not in status and "(row COUNT1)" not in status  # from v1.1078 (row TAG1c)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1068, " not in status and "(row SAME4c)" not in status  # v1.1073's clause pushed v1.1068's off
    assert "; v1.1069, " not in status and "(row SAME4d)" not in status  # from v1.1074 (row TAG1a)
    assert "; v1.1072, " not in status and "(row CAL3a)" not in status  # from v1.1077 (row TAG2)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
