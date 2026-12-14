"""DESIGN 8.3 v1.943 (row REC17, review iter-881 should-fix 1 to 3 and nits 1 to 6): v1.941's wording.

Docs and tests, no behaviour change: v1.941's Spend bullet, v1.936's Sums item and `_sum_costs`'s docstring said
that where `math.fsum` overflows the exact sum rounds to `inf` too, but three costs whose exact sum rounds to the
largest float make `math.fsum` raise in each order; v1.941's Not in this version item named a bare `TypeError`
alone where `report` and `opportunities` also raise `AttributeError` or pass the record by; v1.598's
`budget_report` item gains pointers to v1.941. The tests below pin those facts, the edge of v1.940's order in
`_percent` (nit 5) and the restated words.
"""

import itertools
import math
from fractions import Fraction

import pytest

from model_routing import budget_report, opportunities, report
from model_routing.monitor import _percent, _sum_costs
from test_budget_report_overflow import LARGEST, WINDOWS, costs, limit, row
from test_report_record_values import CHANGELOG, DESIGN, NO_DASH

THREE = [2.0 ** 970 - 2.0 ** 917, 2.0 ** 916, LARGEST]   # review iter-881 should-fix 2
EDGE = LARGEST / 100
UP = math.nextafter(EDGE, math.inf)


def _eight3():
    text = DESIGN.read_text(encoding="utf-8")
    return text.split("\n### 8.3 ")[1].split("\n## 9. Data files")[0].rstrip("\n").split("\n")


def _item(version):
    lines = _eight3()
    [at] = [i for i, line in enumerate(lines) if line.startswith(f"- {version} ")]
    end = at + 1
    while end < len(lines) and lines[end].startswith("  - "):
        end += 1
    return lines[at:end]


# --- a sum where math.fsum raises (should-fix 2) --------------------------------------------------------------------

@pytest.mark.parametrize("order", list(itertools.permutations(THREE)), ids=lambda o: "-".join(x.hex() for x in o))
def test_fsum_raises_on_the_three_costs_in_each_order(order):
    with pytest.raises(OverflowError, match="intermediate overflow in fsum"):
        math.fsum(order)


def test_their_exact_sum_rounds_to_the_largest_float():
    exact = sum(Fraction(x) for x in THREE)
    assert exact == 2 ** 1024 - 2 ** 970 - 2 ** 916
    assert exact < 2 ** 1024 - 2 ** 970 and float(exact) == LARGEST
    assert all(math.isfinite(x) and x >= 0 for x in THREE)


@pytest.mark.parametrize("window", list(WINDOWS))
def test_budget_report_gives_inf_for_them(window):
    budget, label = WINDOWS[window]
    assert budget_report(costs(*THREE), [budget]) == [row(budget, label, math.inf, math.inf)]
    assert _sum_costs(THREE) == math.inf and _sum_costs(reversed(THREE)) == math.inf


# --- the edge of v1.940's order (nit 5) -----------------------------------------------------------------------------

def test_the_edge_float_facts():
    assert 100 * EDGE == LARGEST and 100 * UP == math.inf
    assert UP / 2.0 * 100 == 2.0 ** 1023 and 100 * EDGE / 2.0 == LARGEST / 2


@pytest.mark.parametrize("spend,amount,percent", [(EDGE, 1.0, LARGEST), (UP, 1.0, math.inf),
                                                  (EDGE, 2.0, LARGEST / 2), (UP, 2.0, 2.0 ** 1023)],
                         ids=["edge-1", "up-1", "edge-2", "up-2"])
def test_the_largest_float_over_100_and_the_next_float_up(spend, amount, percent):
    assert _percent(spend, amount) == percent
    [got] = budget_report(costs(spend), [limit(amount)])
    assert got["spent_usd"] == spend and got["budget_used_pct"] == percent


# --- report and opportunities given a record that is no mapping (should-fix 1) --------------------------------------

@pytest.mark.parametrize("value,kind", [(None, TypeError), (5, TypeError), (1.5, TypeError), ([1, 2], AttributeError),
                                        (("t",), AttributeError), ("abc", AttributeError)], ids=repr)
def test_report_and_opportunities_raise_a_bare_type_or_attribute_error(value, kind):
    for fn in (report, opportunities):
        with pytest.raises(kind) as raised:
            fn([value])
        assert type(raised.value) is kind


@pytest.mark.parametrize("value", ["anomaly", ["anomaly"]], ids=repr)
def test_one_that_holds_an_anomaly_key_is_passed_by(value):
    assert report([value]) == [] and opportunities([value]) == []


@pytest.mark.parametrize("value", ["cost_usd", ["cost_usd"], ("cost_usd",)], ids=repr)
def test_report_raises_a_bare_type_error_for_one_that_holds_cost_usd(value):
    with pytest.raises(TypeError) as raised:
        report([value])
    assert type(raised.value) is TypeError
    with pytest.raises(AttributeError):
        opportunities([value])


# --- the docstrings -------------------------------------------------------------------------------------------------

def test_the_docstrings():
    doc = " ".join(_sum_costs.__doc__.split())
    assert doc.count("``math.fsum`` of costs, or ``inf`` where it raises ``OverflowError``, as ``report``'s running "
                     "``cost_usd`` sum overflows to ``inf`` (DESIGN 8.3 v1.936, row REC6): each term is at least 0, "
                     "finite or ``inf``, so the exact sum then rounds to the largest float or past it (DESIGN 8.3 "
                     "v1.943, row REC17).") == 1
    assert "rounds to ``inf`` too" not in doc and "partial sum" not in doc
    doc = " ".join(_percent.__doc__.split())
    assert doc.count("``limit`` is finite and above 0 (4.6) and ``total`` is never NaN, so the percent is never NaN. "
                     "The test of an ``inf`` ``total`` changes no result, since ``total / limit * 100`` is ``inf`` "
                     "there too: it is kept so the code reads as the rule's three cases (DESIGN 8.3 v1.943, row "
                     "REC17).") == 1
    assert "so it is never NaN" not in doc


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

def test_design_8_3_holds_v1_943_after_v1_941():
    # named test_design_8_3_ends_with_v1_943_after_v1_941 until v1.945 (row REC19), whose item follows it
    lines = _eight3()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.943 ")]
    [v1_941] = [i for i, line in enumerate(lines) if line.startswith("- v1.941 ")]
    assert at == v1_941 + 10 and lines[at - 1].startswith("  - Not in this version: `report` and `opportunities` ")
    assert lines[at].startswith("- v1.943 `budget_report`, `report` and `opportunities`, docs and tests (row REC17, "
                                "review iter-881 should-fix 1 to 3 and nits 1 to 6, 8.3 v1.598, v1.936, v1.938 and "
                                "v1.941): ")
    assert lines[at].endswith("No function, row or message changes, so every README transcript and evidence file "
                              "keeps its bytes.")
    assert [line.split(" (")[0].split(":")[0] for line in lines[at + 1:at + 8]] == [
        "  - Spend", "  - Records", "  - v1.598's `budget_report` item", "  - Nits", "  - Restated in place",
        "  - Tests", "  - Not in this version"]
    assert lines[at + 8].startswith("- v1.945 ")   # from v1.945 (row REC19)
    item = "\n".join(lines[at:at + 8])
    for words in ("`2.0**970 - 2.0**917`, `2.0**916` and the largest float, each a cost v1.938's check passes, sum to "
                  "`2**1024 - 2**970 - 2**916`, which rounds to the largest float, and `math.fsum` raises in each of "
                  "their six orders",
                  "the exact sum, every term being at least 0, then rounds to the largest float or past it",
                  "`None` or a number raises `TypeError`",
                  "one that holds `\"anomaly\"` is passed by, and `report` raises `TypeError` for one that holds "
                  "`cost_usd`",
                  "its `spent_usd` and its `budget_used_pct` each gain a pointer to 8.3 v1.941",
                  "since `total / limit * 100` is `inf` there too",
                  "at limits 1.0 and 2.0 (nit 5, tests only)",
                  "(tests/test_budget_report_wording.py)",
                  "`report` and `opportunities` refusing a record that is no mapping by its place (row REC16). "
                  "`model_routing.__all__` is unchanged."):
        assert item.count(words) == 1, words
    for line in lines[at:at + 8]:
        assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000


def test_the_restated_items():
    v1_941 = "\n".join(_item("v1.941"))
    for words in ("or `inf` where `math.fsum` raises `OverflowError`, as v1.936 totals the sums of `report` and "
                  "`opportunities`: every cost is finite and at least 0 (v1.938's check), so the exact sum then rounds "
                  "to the largest float or past it, and the total is never NaN or below 0 (restated at v1.943, row "
                  "REC17, ",
                  # quotes restated at v1.945 (row REC19, review iter-883 nit 1)
                  "a list, a tuple or a string that held `cost_usd` and no record kind's key raised a bare `TypeError` "
                  "there (`list indices must be integers or slices, not str`, `tuple indices` for a tuple, `string "
                  "indices must be integers` for a string), one that held a mode, anomaly, throttle or deadline "
                  "record's key was passed by, and any other passed that check, raised a bare `AttributeError` once a "
                  "budget read it, and with no budget was passed by (restated at v1.943, row REC17, ",
                  "which raise a bare `TypeError` or `AttributeError`, or pass it by, as through v1.940 (row REC16; "
                  "restated at v1.943, row REC17, where it said a bare `TypeError`)."):
        assert v1_941.count(words) == 1, words
    assert "so the exact sum is at least each partial sum and rounds to `inf` too, and" not in v1_941
    assert "; a list, a tuple or a string passed that check" not in v1_941
    assert "which raise a bare `TypeError` as through v1.940" not in v1_941
    v1_936 = "\n".join(_item("v1.936"))
    assert v1_936.count("or a row's `cost_usd`), so where `math.fsum` raises, the exact sum rounds to the largest "
                        "float or past it (restated at v1.943, row REC17, ") == 1
    assert "or a row's `cost_usd`), so the exact sum is at least each partial sum" not in v1_936
    v1_598 = "\n".join(_item("v1.598"))
    assert v1_598.count("rounded to 6 decimals (from v1.941 `inf` where `math.fsum` raises `OverflowError`, 8.3 "
                        "v1.941; pointer added at v1.943, row REC17); `budget_used_pct`") == 1
    assert v1_598.count("rounded to 6 decimals (from v1.941 the sum over `limit_usd` times 100 where 100 times the "
                        "sum passes the largest float, 8.3 v1.941; pointer added at v1.943, row REC17); and "
                        "`warn_records`") == 1


def test_the_changelog_holds_v1_943_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_943_and_its_clause_comes_second_in_the_status_line until v1.947 (row
    # REC21), whose clause pushed v1.942's off
    # named test_the_changelog_ends_with_v1_943_and_the_status_line_leads_with_it until v1.944 (row REC18),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]
    assert last == (
        "- v1.943 (2026-12-13): docs and tests (8.3, row REC17, review iter-881 should-fix 1 to 3 and nits 1 to 6). "
        "DESIGN 8.3 v1.941, v1.936's Sums item and `_sum_costs` say a sum is `inf` where `math.fsum` raises, its "
        "exact sum then rounding to the largest float or past it; v1.941 says `report` and `opportunities` raise a "
        "bare `TypeError` or `AttributeError` for a record that is no mapping, or pass it by; v1.598's "
        "`budget_report` item points to v1.941; v1.938's line is restated. No result, message, README transcript or "
        "evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.943 ") for line in changelog) == 1
    assert changelog[-6].startswith("- v1.942 (2026-12-13): ")
    [v1_938] = [line for line in changelog if line.startswith("- v1.938 ")]
    assert v1_938.count("where it raised a bare `TypeError` or `ValueError` or summed the value") == 1
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.947, 2026-12-13 (v1.947, ")  # from v1.944 (row REC18)
    assert status.count(
        "(row REC18); v1.943, docs and tests: 8.3 v1.941 says a spend is `inf` where `math.fsum` raises, its exact "
        "sum then rounding to the largest float or past it, and that `report` and `opportunities` raise a bare "
        "`TypeError` or `AttributeError` for a record that is no mapping, or pass it by, and v1.598's `budget_report` "
        "item points to it (row REC17); earlier versions are in CHANGELOG.md)") == 1
    assert "; v1.942, " not in status and "(row REC12)" not in status  # from v1.947 (row REC21)
    assert "; v1.939, " not in status and "(row REC3)" not in status  # from v1.944 (row REC18)
    # nit 6 pinned v1.941's clause words here until v1.946 (row REC20), whose clause pushed v1.941's off
    assert "; v1.941, " not in status and "(row REC10)" not in status  # from v1.946 (row REC20)
    assert "states `budget_used_pct` past it" not in status
    assert "; v1.938, " not in status and "(row REC2)" not in status
    assert status.endswith(" (row REC17); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
