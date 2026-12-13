"""DESIGN 8.3 v1.936 (row REC6, review iter-874 should-fix 1 and nits 1 and 2): sums and prices past a float.

Through v1.935 8.3 v1.935's Kept item said a token count of any size is summed exactly and a sum of costs past the
largest float totals `inf`, but with a `registry` a token count that `float()` cannot convert made `Model.cost`
raise a bare `OverflowError: int too large to convert to float`, and with `audits`, and in `opportunities` over two
tasks or more, a sum past the largest float raised `OverflowError: intermediate overflow in fsum`. From v1.936 each
such sum totals `inf` and each such count is refused by name before it is priced. Committed ahead of the code
(v1.936 red commit): every test below that sums past the largest float under `audits`, in `opportunities` or at
current prices, prices such a count, or reads a docstring, fails on v1.935.
"""

import contextlib
import io
import json
import math
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, Registry, opportunities, report
from model_routing.cli import main
from test_report_record_values import CHANGELOG, DESIGN, NO_DASH, attempt, refused
from test_report_side_costs import MID, side_record
from test_select_pair import registry as pair_registry

EDGE = 2 ** 1024 - 2 ** 970                     # the smallest int float() cannot convert (8.3 v1.935)
TOO_LARGE = [EDGE, 10 ** 309]
COUNTS = ["input_tokens", "output_tokens", "cached_input_tokens", "cache_write_tokens"]   # the order v1.936 names
SIDES = ["root_input_tokens", "root_output_tokens", "leaf_input_tokens", "leaf_output_tokens"]   # 8.1's order
PRICED = Registry([Model("a/m", "m", 1.0, 2.0, 100_000)])
MODELS = Path(model_routing.__file__).parent / "data" / "models.json"


def priced(call_id, key, value):
    return f"call_id {call_id!r}: {key} is too large for a float to price, got {value!r}"


def two_tasks(**extra):
    return [attempt("c0", cost_usd=1e308, **extra), attempt("c1", task="u", cost_usd=1e308, **extra)]


# --- sums past the largest float ----------------------------------------------------------------------------------

def test_fsum_overflows_where_plain_addition_gives_inf():
    assert 1e308 + 1e308 == math.inf
    with pytest.raises(OverflowError):
        math.fsum([1e308, 1e308])
    assert math.fsum([1e308, math.inf]) == math.inf   # an inf term never overflows


@pytest.mark.parametrize("by", ["model", "task"])
def test_audits_total_inf_per_success(by):
    records = [attempt("c0", cost_usd=10 ** 308), attempt("c1", cost_usd=10 ** 308)]
    [row] = report(records, by=by, audits={"c0": True, "c1": True})
    assert (row["cost_usd"], row["correct_calls"], row["cost_per_success_usd"]) == (math.inf, 2, math.inf)


def test_opportunities_over_two_tasks_totals_inf_and_states_no_share():
    # named test_opportunities_over_two_tasks_totals_inf until v1.940 (row REC7), whose spend_share is None
    # where it was 0.0
    rows = opportunities(two_tasks())
    assert [(r["task"], r["cost_usd"], r["spend_share"]) for r in rows] == [("t", 1e308, None), ("u", 1e308, None)]
    rows = opportunities(two_tasks(), audits={"c0": True, "c1": True})
    assert [(r["spend_share"], r["cost_per_success_usd"]) for r in rows] == [(None, 1e308), (None, 1e308)]


def test_one_task_whose_cost_is_inf_states_no_share():
    # named test_one_task_whose_cost_is_inf_keeps_v1_935_s_nan_share until v1.940 (row REC7), which took 8.3
    # v1.936's Not in this version item: that share is None, where it was NaN
    [row] = opportunities([attempt("c0", cost_usd=1e308), attempt("c1", cost_usd=1e308)])
    assert row["cost_usd"] == math.inf and row["spend_share"] is None


def test_prices_at_current_prices_total_inf(monkeypatch):
    side = side_record(MID)   # built before the patch, since pair_log runs the executor, which prices its calls
    monkeypatch.setattr(Model, "cost", lambda self, *args, **kwargs: 1e308)
    [row] = report([attempt("c0"), attempt("c1")], registry=PRICED)
    assert row["cost_at_current_prices_usd"] == math.inf
    [row] = report([side, dict(side, call_id="other")], sides=True, registry=pair_registry())
    assert row["pair_attempts"] == 2
    assert (row["root_cost_usd"], row["leaf_cost_usd"]) == (math.inf, math.inf)


def test_sums_below_the_largest_float_are_v1_935_s():
    records = [attempt("c0", cost_usd=0.25), attempt("c1", task="u", cost_usd=0.75)]
    [row] = report(records, audits={"c0": True, "c1": True})
    assert row["cost_per_success_usd"] == 0.5
    assert [r["spend_share"] for r in opportunities(records)] == [0.75, 0.25]


# --- token counts too large for a float to price ------------------------------------------------------------------

@pytest.mark.parametrize("value", TOO_LARGE, ids=["edge", "10**309"])
@pytest.mark.parametrize("key", COUNTS)
def test_a_registry_refuses_a_count_too_large_for_a_float(key, value):
    records = [attempt("c0"), attempt("c1", **{key: value})]
    assert refused(report, records, registry=PRICED) == priced("c1", key, value)
    assert refused(report, records, by="task", registry=PRICED) == priced("c1", key, value)


@pytest.mark.parametrize("value", TOO_LARGE, ids=["edge", "10**309"])
@pytest.mark.parametrize("key", SIDES)
def test_a_side_count_too_large_for_a_float_is_refused(key, value):
    rec = side_record(MID, **{key: value})
    assert refused(report, [rec], sides=True, registry=pair_registry()) == priced(rec["call_id"], key, value)
    [row] = report([rec], sides=True)   # without a registry it is summed exactly
    assert row[key] >= value and type(row[key]) is int


def test_the_first_key_is_named_and_the_side_step_comes_first():
    both = attempt("c1", input_tokens=10 ** 309, output_tokens=10 ** 309)
    assert refused(report, [both], registry=PRICED) == priced("c1", "input_tokens", 10 ** 309)
    cache = attempt("c1", cached_input_tokens=EDGE, cache_write_tokens=EDGE)   # each over input_tokens too
    assert refused(report, [cache], registry=PRICED) == priced("c1", "cached_input_tokens", EDGE)
    rec = side_record(MID, input_tokens=10 ** 309, leaf_output_tokens=10 ** 309)
    assert refused(report, [rec], sides=True, registry=pair_registry()) == priced(
        rec["call_id"], "leaf_output_tokens", 10 ** 309)


def test_the_largest_float_s_count_is_priced_and_no_registry_sums_exactly():
    [row] = report([attempt("c1", input_tokens=EDGE - 1)], registry=PRICED)
    assert row["cost_at_current_prices_usd"] == round((float(EDGE - 1) * 1.0 + 5 * 2.0) / 1_000_000, 6)
    assert math.isfinite(row["cost_at_current_prices_usd"])
    [row] = report([attempt("c1", input_tokens=10 ** 309)])
    assert row["input_tokens"] == 10 ** 309 and type(row["input_tokens"]) is int


def test_a_cache_count_that_is_no_int_keeps_v1_729_s_message():
    bad = attempt("c1", cached_input_tokens="x")
    assert refused(report, [bad], registry=PRICED) == "call_id 'c1': cached_input_tokens must be an int >= 0, got 'x'"


def test_model_routing_report_prints_the_message(tmp_path):
    path = tmp_path / "calls.jsonl"
    rec = attempt("c1", model="anthropic/claude-opus-5.5", input_tokens=7)
    line = json.dumps(rec).replace('"input_tokens": 7', '"input_tokens": 1' + "0" * 309)
    assert json.loads(line)["input_tokens"] == 10 ** 309
    path.write_text(line + "\n", encoding="utf-8")
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(["report", "--log", str(path), "--current-prices", str(MODELS)])
        except SystemExit as exc:
            code = exc.code
    assert (code, out.getvalue(), err.getvalue()) == (
        2, "", "error: " + priced("c1", "input_tokens", 10 ** 309) + "\n")


# --- the documents ------------------------------------------------------------------------------------------------

def test_the_docstrings_name_v1_936():
    doc = " ".join(report.__doc__.split())
    assert doc.count(
        "From v1.936 (DESIGN 8.3, row REC6) each ``math.fsum`` of costs totals ``inf`` past the largest float, as "
        "``cost_usd`` does, and with a ``registry`` a token count too large for a float is refused by name before it "
        "is priced, where each raised ``OverflowError``.") == 1
    doc = " ".join(opportunities.__doc__.split())
    assert doc.count("From v1.936 its total over the tasks totals ``inf`` past the largest float (DESIGN 8.3 "
                     "v1.936).") == 1


def test_overflow_s_file_reads_by_path_read_text():
    text = (Path(__file__).parent / "test_report_record_overflow.py").read_text(encoding="utf-8")
    assert "open(" not in text and text.count('Path(values.__file__).read_text(encoding="utf-8")') == 2


def _eight3():
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index("### 8.3 "):design.index("## 9. ")]


def test_design_8_3_states_v1_936_before_v1_938():
    # named test_design_8_3_states_v1_936_last until v1.938 (row REC2), whose item follows it
    lines = _eight3().split("\n")
    lead = ("- v1.936 `report` and `opportunities` (row REC6, review iter-874 should-fix 1 and nits 1 and 2, 8.3 "
            "v1.935): on a log whose attempt records pass v1.934's check, no sum or price step of either raises a "
            "bare `OverflowError`")
    [mine] = [line for line in lines if line.startswith(lead)]
    at = lines.index(mine)
    assert lines[at - 1].startswith("  - Not in this version: `audited_results`, which still raises")   # v1.935's last
    subs = lines[at + 1:at + 6]
    assert [line.split(":", 1)[0] for line in subs] == [
        "  - Sums", "  - Priced counts", "  - Restated in place", "  - Tests (tests/test_report_record_sums.py)",
        "  - Not in this version"]
    assert lines[at + 6].startswith("- v1.938 `budget_report`, ")   # from v1.938 (row REC2), whose item ends 8.3
    text = "\n".join([mine] + subs)
    for kept in ("reports as at v1.935, key for key.",
                 "`cost_per_success_usd`'s with `audits` (v1.569), `root_cost_usd` and `leaf_cost_usd` (v1.925), "
                 "`cost_at_current_prices_usd` (v1.729) and `opportunities`' total over its tasks (v1.645)",
                 "`OverflowError: intermediate overflow in fsum`",
                 "a partial sum that overflows means the exact sum rounds to `inf` too",
                 "`spend_share`, that cost over `inf`, is 0.0",
                 "`call_id <call_id>: <key> is too large for a float to price, got <value>`",
                 "for the first such key in that order and before `Model.cost` is called",
                 "four side counts in 8.1's order, in v1.925's step, which comes first",
                 "`OverflowError: int too large to convert to float`",
                 "NaN (`inf` over `inf`) as through v1.935 (row REC7)",
                 "`model_routing.__all__` is unchanged."):
        assert text.count(kept) == 1, kept
    for line in [mine] + subs:
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000 and not any(d in line for d in NO_DASH)


def test_v1_935_s_kept_and_tests_items_are_restated():
    eight3 = _eight3()
    assert eight3.count(
        "summed exactly, since `report` sums the two token counts as `int`s (where no `registry` prices it: one that "
        "a `registry` prices raised `OverflowError` through v1.935 and is refused by name from v1.936, 8.3 v1.936); a "
        "sum of convertible values past the largest float still totals `inf`, as through v1.934 (in plain "
        "`report`'s `cost_usd`: with `audits` and in `opportunities` over two tasks or more it raised "
        "`OverflowError` through v1.935 and totals `inf` from v1.936; restated at v1.936, row REC6).\n") == 1
    assert eight3.count(
        "and with `audits`, and at place 3, after a budget record and a shadow record, by `opportunities` (restated "
        "at v1.936, row REC6, review iter-874 nit 1);") == 1


def test_the_changelog_holds_v1_936_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_936_and_its_clause_comes_second_in_the_status_line until v1.940 (row
    # REC7), whose clause pushed v1.935's off
    # named test_the_changelog_ends_with_v1_936_and_the_status_line_leads_with_it until v1.937 (row REC5), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]
    assert last == (
        "- v1.936 (2026-12-13): spec, code and tests (8.3, row REC6, review iter-874 should-fix 1 and nits 1 and 2). "
        "A sum of costs past the largest float totals `inf` in each sum `report` and `opportunities` take, with "
        "`audits` and over tasks too, where it raised `OverflowError`, and a token count too large for a float is "
        "refused by name where a `registry` prices it; v1.935's Kept and Tests items say where they hold. A log "
        "with no such value reports as before, and so do every README transcript and evidence file.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.936 ") for line in changelog) == 1
    assert changelog[-6].startswith("- v1.935 (2026-12-13): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.940, 2026-12-13 (v1.940, ")  # from v1.937 (row REC5)
    assert status.count(
        "(row REC5); v1.936, spec, code and tests: a sum of costs past the largest float totals `inf` with "
        "`audits` and in `opportunities`, and a token count too large for a float is refused by name where a "
        "`registry` prices it (row REC6); earlier versions are in CHANGELOG.md)") == 1  # from v1.940 (row REC7)
    assert "; v1.935, " not in status and "(row REC4)" not in status  # from v1.940 (row REC7)
    assert "; v1.932, " not in status and "(row DOC102)" not in status  # from v1.937 (row REC5)
    # v1.936's clause pushed v1.931's (row DOC101) off; the line's last clause is the one the endswith below names
    assert "; v1.931, " not in status and "(row DOC101)" not in status
    assert status.endswith(" (row REC6); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
