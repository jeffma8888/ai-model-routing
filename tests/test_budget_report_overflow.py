"""DESIGN 8.3 v1.941 (row REC10, review iter-877 should-fix 1 and nits 1 to 7): `budget_report` past the largest float.

Through v1.940 `budget_report` totalled each window by `math.fsum` with no guard, so two attempt records whose
`cost_usd` is `1e308`, each passing v1.938's check, raised a bare `OverflowError: intermediate overflow in fsum`
that named no record, and `budget_used_pct`, `100 * total / limit_usd`, read `inf` wherever `100 * total` passed the
largest float, `1e307` at a limit of 1000.0 too, whose percent is about `1e306`. A record that was no mapping raised
a bare `TypeError` or `AttributeError`, or with no budget was passed by. From v1.941 a window's spend is v1.936's
sum, `inf` past the largest float, its percent is stated where a float holds it, and a record that is no mapping is
refused by its place. Committed ahead of the code (v1.941 red commit): every test below that sums past the largest
float, states a finite percent of a spend whose hundredfold passes it, puts a record that is no mapping first among
the records a check names or reads the docstring fails on v1.940; the float facts, the one-cost spends, the percent
past the largest float, the finite spends, the order of the checks, the mapping that is no `dict` and the document
tests pass on it.
"""

import math
import sys
from types import MappingProxyType

import pytest

from model_routing import Budget, budget_report
from test_report_record_values import BUDGET, CHANGELOG, DESIGN, NO_DASH, attempt, message

LARGEST = sys.float_info.max
TOTAL = Budget(name="b", limit_usd=1.0, mode="warn")
DAY = Budget(name="d", limit_usd=1.0, mode="warn", window="day")
MONTH = Budget(name="m", limit_usd=1.0, mode="warn", window="month")
WINDOWS = {"total": (TOTAL, None), "day": (DAY, "2026-12-13"), "month": (MONTH, "2026-12")}
KEYS = ["budget", "window", "mode", "limit_usd", "spent_usd", "budget_used_pct", "warn_records", "refused_records"]
NOT_MAPPINGS = [None, 5, 1.5, [1, 2], ("t",), "abc"]
SETS = {"none": [], "total": [TOTAL], "day": [DAY], "month": [MONTH], "all": [TOTAL, DAY, MONTH]}


def costs(*values, ts="2026-12-13T00:00:00Z"):
    return [attempt(f"c{i}", cost_usd=value, ts=ts) for i, value in enumerate(values)]


def row(budget, label, spent, pct):
    return {"budget": budget.name, "window": label, "mode": "warn", "limit_usd": budget.limit_usd,
            "spent_usd": spent, "budget_used_pct": pct, "warn_records": 0, "refused_records": 0}


def limit(amount):
    return Budget(name="k", limit_usd=amount, mode="warn")


# --- the spend ------------------------------------------------------------------------------------------------------

def test_the_float_facts_the_cases_below_rely_on():
    with pytest.raises(OverflowError):
        math.fsum([1e308, 1e308])
    assert 100 * 1e308 == math.inf and 100 * 1e307 == math.inf and 100 * 1e306 == 1e308
    assert 1e308 / 1.0 * 100 == math.inf                          # 1e310 past the largest float either way
    assert math.isfinite(1e307 / 1000.0 * 100) and math.isclose(1e307 / 1000.0 * 100, 1e306, rel_tol=1e-15)
    assert math.isclose(LARGEST / 1e10 * 100, LARGEST / 1e8, rel_tol=1e-15)
    assert 1e307 / 1e-300 * 100 == math.inf
    assert round(math.inf, 6) == math.inf and round(1e308, 6) == 1e308
    assert 100 * 1e306 / 1.1 != 1e306 / 1.1 * 100                  # the two orders round to two floats


@pytest.mark.parametrize("window", list(WINDOWS))
def test_two_costs_of_1e308_total_inf(window):
    budget, label = WINDOWS[window]
    rows = budget_report(costs(1e308, 1e308), [budget])
    assert rows == [row(budget, label, math.inf, math.inf)]
    assert list(rows[0]) == KEYS


@pytest.mark.parametrize("window", list(WINDOWS))
def test_one_cost_of_1e308_states_its_spend_and_an_inf_percent(window):
    budget, label = WINDOWS[window]
    assert budget_report(costs(1e308), [budget]) == [row(budget, label, 1e308, math.inf)]


def test_a_window_past_the_largest_float_leaves_the_other_windows():
    records = costs(1e308, 1e308) + [attempt("c2", cost_usd=0.25, ts="2027-01-02T00:00:00Z")]
    assert budget_report(records, [DAY, MONTH]) == [
        row(DAY, "2026-12-13", math.inf, math.inf), row(DAY, "2027-01-02", 0.25, 25.0),
        row(MONTH, "2026-12", math.inf, math.inf), row(MONTH, "2027-01", 0.25, 25.0)]
    assert budget_report(records + [dict(BUDGET)], [TOTAL]) == [row(TOTAL, None, math.inf, math.inf)]


# --- the percent ----------------------------------------------------------------------------------------------------

def test_a_percent_a_float_holds_is_stated_where_100_times_the_spend_passes_it():
    [got] = budget_report(costs(1e307), [limit(1000.0)])
    assert got == row(limit(1000.0), None, 1e307, round(1e307 / 1000.0 * 100, 6))
    assert math.isclose(got["budget_used_pct"], 1e306, rel_tol=1e-15)
    [got] = budget_report(costs(LARGEST), [limit(1e10)])
    assert got["spent_usd"] == LARGEST and got["budget_used_pct"] == round(LARGEST / 1e10 * 100, 6)
    assert math.isfinite(got["budget_used_pct"])


def test_a_percent_past_the_largest_float_is_inf():
    [got] = budget_report(costs(1e307), [limit(1e-300)])
    assert got["spent_usd"] == 1e307 and got["budget_used_pct"] == math.inf


@pytest.mark.parametrize("spent,amount", [(1e306, 1.1), (1.7e306, 9.0), (10.75, 1.0), (0.3, 0.7)])
def test_a_spend_whose_hundredfold_is_finite_keeps_v1_940_s_order(spent, amount):
    [got] = budget_report(costs(spent), [limit(amount)])
    assert got["budget_used_pct"] == round(100 * spent / amount, 6)


# --- a record that is no mapping ------------------------------------------------------------------------------------

@pytest.mark.parametrize("budgets", list(SETS))
@pytest.mark.parametrize("value", NOT_MAPPINGS, ids=repr)
def test_a_record_that_is_no_mapping_is_refused_by_its_place(value, budgets):
    with pytest.raises(ValueError) as raised:
        budget_report([dict(BUDGET), attempt("c1"), value], SETS[budgets])
    assert str(raised.value) == f"record 2 must be a mapping, got {value!r}"


def test_the_first_record_in_order_is_named():
    with pytest.raises(ValueError) as raised:
        budget_report([attempt("c0", cost_usd="12"), None], [TOTAL])
    assert str(raised.value) == message(0, "c0", "cost_usd", "12")
    with pytest.raises(ValueError) as raised:
        budget_report([None, attempt("c1", cost_usd="12")], [TOTAL])
    assert str(raised.value) == "record 0 must be a mapping, got None"
    with pytest.raises(ValueError) as raised:
        budget_report(iter([attempt("c0"), "abc"]), [])
    assert str(raised.value) == "record 1 must be a mapping, got 'abc'"


def test_the_budgets_checks_come_first():
    with pytest.raises(ValueError) as raised:
        budget_report([None], "b")
    assert str(raised.value) == "budgets must be a list or tuple of Budget, got 'b'"
    with pytest.raises(ValueError) as raised:
        budget_report([None], [TOTAL, TOTAL])
    assert str(raised.value) == "budget names must be unique, got ['b', 'b']"


def test_a_mapping_that_is_no_dict_is_read():
    records = [MappingProxyType(attempt("c0", cost_usd=0.25)), MappingProxyType(attempt("c1", cost_usd=0.5))]
    assert budget_report(records, [TOTAL, DAY]) == [row(TOTAL, None, 0.75, 75.0), row(DAY, "2026-12-13", 0.75, 75.0)]


# --- the docstring, spec, CHANGELOG and Status lines ----------------------------------------------------------------

def test_the_docstring_names_v1_941():
    doc = " ".join(budget_report.__doc__.split())
    assert doc.count("From v1.941 a window's spend is ``inf`` where its costs sum past the largest float, "
                     "``budget_used_pct`` is stated where 100 times the spend passes it, and a record that is no "
                     "mapping is refused by its place (DESIGN 8.3 v1.941).") == 1


def _eight3():
    text = DESIGN.read_text(encoding="utf-8")
    return text.split("\n### 8.3 ")[1].split("\n## 9. Data files")[0].rstrip("\n").split("\n")


def test_design_8_3_holds_v1_941_after_v1_940():
    # named test_design_8_3_ends_with_v1_941_after_v1_940 until v1.943 (row REC17), whose item follows it
    lines = _eight3()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.941 ")]
    assert lines[at - 1] == ("  - Not in this version: a share of a total past the largest float, the rule Not taken "
                             "above. `model_routing.__all__` is unchanged.")   # v1.940's last
    assert lines[at].startswith("- v1.941 `budget_report` (row REC10, review iter-877 should-fix 1 and nits 1 to 7, "
                                "8.3 v1.598, v1.936 and v1.938): a window's spend is v1.936's sum of costs, `inf` "
                                "where they sum past the largest float, where through v1.940 ")
    assert lines[at].endswith("A log whose records are mappings and whose window spends stay finite 100 times over "
                              "reports as at v1.940, key for key.")
    assert [line.split(":")[0] for line in lines[at + 1:at + 10]] == [
        "  - Spend", "  - Percent", "  - Records", "  - Why", "  - Not taken", "  - Unchanged",
        "  - Restated in place", "  - Tests (tests/test_budget_report_overflow.py)", "  - Not in this version"]
    assert lines[at + 10].startswith("- v1.943 ")   # from v1.943 (row REC17)
    item = "\n".join(lines[at:at + 10])
    for words in ("raised a bare `OverflowError: intermediate overflow in fsum` that named no record",
                  "or `inf` where `math.fsum` raises `OverflowError`, as v1.936 totals the sums of `report` and "
                  "`opportunities`",   # from v1.943 (row REC17, review iter-881 should-fix 2)
                  "`spent_usd` is that total rounded to 6 places, `inf` where it is `inf`.",
                  "`budget_used_pct` is `100 * total / limit_usd` rounded to 6 places, as through v1.940, where "
                  "`100 * total` is finite; where that product passes the largest float and the total is finite, it "
                  "is `total / limit_usd * 100`",
                  "A limit is finite and above 0 (4.6 v1.595), so the percent is never NaN.",
                  "one cost of `1e307` at a limit of 1000.0 read `inf`, where its percent is about `1e306`",
                  "`record <place> must be a mapping, got <value>`, `<value>` its `repr`",
                  "and any other passed that check, raised a bare `AttributeError` once a budget read it, and with "
                  "no budget was passed by",   # from v1.943 (row REC17, review iter-881 nit 4)
                  "another order of the same operations can round to another float",
                  "`_check_summed`, whose `keys` parameter is now annotated (nit 6)",
                  "the CHANGELOG test pins v1.938's whole line (nit 4) and the docstring names every red test (nit 5)",
                  "which raise a bare `TypeError` or `AttributeError`, or pass it by, as through v1.940 (row REC16; "
                  "restated at v1.943, row REC17, where it said a bare `TypeError`). `model_routing.__all__` is "
                  "unchanged."):   # from v1.943 (row REC17, review iter-881 should-fix 1)
        assert item.count(words) == 1, words
    for line in lines[at:at + 10]:
        assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000


def test_v1_938_s_items_are_restated():
    eight3 = "\n".join(_eight3())
    for words in ("where through v1.937 it raised a bare `TypeError` or `ValueError` that named no record, or summed "
                  "the value;",
                  "(each record that is no budget, mode, anomaly, throttle or deadline record, 8.1 v1.598, v1.687, "
                  "v1.692, v1.814 and v1.878, routed or shadow)",
                  "`\"abc\"` raised `ValueError` (`could not convert string to float`), `\"12\"` was summed as 12.0",
                  "for a plain call's row it copies `input_tokens` and `output_tokens` when both are counts, for "
                  "every row `latency_ms` (a cascade's the sum of its legs') when it is a finite number at least 0,",
                  "`model_routing.__all__` is unchanged. The spend past the largest float that v1.936's Not in this "
                  "version sent to row REC2 was neither taken nor deferred here; 8.3 v1.941 (row REC10) takes it."):
        assert eight3.count(words) == 1, words
    assert "v1.598's filter keeps" not in eight3.split("\n- v1.938 ")[1].split("\n- v1.940 ")[0]


def test_the_changelog_holds_v1_941_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_941_and_its_clause_comes_second_in_the_status_line until v1.945 (row
    # REC19), whose clause pushed v1.940's off
    # named test_the_changelog_ends_with_v1_941_and_the_status_line_leads_with_it until v1.942 (row REC12),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]
    assert last == (
        "- v1.941 (2026-12-13): spec, code and tests (8.3, row REC10, review iter-877 should-fix 1 and nits 1 to 7). "
        "`budget_report` totals a window whose costs sum past the largest float as `inf`, where it raised a bare "
        "`OverflowError`, states `budget_used_pct` where 100 times the spend passes it, where it read `inf`, and "
        "refuses a record that is no mapping by its place, where it raised a bare `TypeError` or `AttributeError`; "
        "v1.938's items are corrected. A log of mappings whose spends stay below about 1.8e306 USD reports as "
        "before, and so do every README transcript and evidence file.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.941 ") for line in changelog) == 1
    assert changelog[-6].startswith("- v1.940 (2026-12-13): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.945, 2026-12-13 (v1.945, ")  # from v1.942 (row REC12)
    assert status.count(
        "(row REC12); v1.941, spec, code and tests: `budget_report` totals a window's costs past the largest "
        "float as `inf` and states `budget_used_pct` where 100 times the spend passes it, where it raised "
        "`OverflowError` or read `inf`, and "   # from v1.943 (row REC17, review iter-881 nit 6)
        "refuses a record that is no mapping by its place (row REC10); earlier versions are in CHANGELOG.md)") == 1
    assert "; v1.940, " not in status and "(row REC7)" not in status  # from v1.945 (row REC19)
    assert "; v1.937, " not in status and "(row REC5)" not in status  # from v1.942 (row REC12)
    # v1.941's clause pushed v1.936's (row REC6) off; the line's last clause is the one the endswith below names
    assert "; v1.936, " not in status and "(row REC6)" not in status
    assert status.endswith(" (row REC10); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
