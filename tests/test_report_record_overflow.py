"""DESIGN 8.3 v1.935 (row REC4, review iter-873 should-fix 1 and nits 1 to 4): an `int` too large for a float.

Through v1.934 `report` and `opportunities` tested a cost or latency with `math.isfinite`, which raises a bare
`OverflowError: int too large to convert to float` for an `int` that `float()` cannot convert (one of magnitude
`2 ** 1024 - 2 ** 970` or more; `json.loads` reads a JSON integer literal of 310 digits as such an `int`), so the
error named no record and `model-routing report` ended in a traceback. From v1.935 such an integer at `latency_ms`,
`cost_usd` or `routing_cost_usd` raises v1.934's `ValueError` naming the record. Committed ahead of the code (v1.935
red commit): every test below that passes such an integer to `report` or `opportunities`, or reads a docstring,
fails on v1.934.
"""

import contextlib
import io
import json
import math
from pathlib import Path

import pytest

from model_routing import audited_results, opportunities, report
from model_routing.cli import main
from test_report_record_values import BUDGET, CHANGELOG, DESIGN, NO_DASH, REFUSED, attempt, log, message, refused

THREE = ["latency_ms", "cost_usd", "routing_cost_usd"]   # 8.1's order
EDGE = 2 ** 1024 - 2 ** 970                              # the smallest int float() cannot convert
TOO_LARGE = [EDGE, 2 ** 1024, 10 ** 309, -(10 ** 309)]
CONVERTS = [EDGE - 1, 10 ** 308]


def test_the_edge_is_where_float_stops_converting():
    assert float(EDGE - 1) == 1.7976931348623157e308   # the largest float
    for value in TOO_LARGE:
        with pytest.raises(OverflowError):
            float(value)
    assert [len(str(abs(v))) for v in TOO_LARGE] == [309, 309, 310, 310]
    assert type(json.loads("1" + "0" * 309)) is int


# --- refused ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", TOO_LARGE, ids=["edge", "2**1024", "10**309", "-10**309"])
@pytest.mark.parametrize("key", THREE)
def test_report_refuses_an_int_too_large_for_a_float_naming_the_record(key, value):
    for shadow in (False, True):
        assert refused(report, log(key, value), shadow=shadow) == message(2, "c1", key, value)
    assert refused(report, log(key, value), by="task", audits={"c0": True, "c1": True}) == message(2, "c1", key, value)
    assert refused(report, log(key, value, shadow=True), shadow=True) == message(2, "c1", key, value)


@pytest.mark.parametrize("value", TOO_LARGE, ids=["edge", "2**1024", "10**309", "-10**309"])
@pytest.mark.parametrize("key", THREE)
def test_opportunities_refuses_it_at_its_place_in_the_records_it_is_given(key, value):
    records = [BUDGET, attempt("c0", shadow=True)] + log(key, value)[1:]
    assert refused(opportunities, records) == message(3, "c1", key, value)
    assert refused(opportunities, records, audits={"c1": True}) == message(3, "c1", key, value)


def test_the_message_holds_the_integer_whole():
    text = refused(report, log("cost_usd", 10 ** 309))
    assert text == "record 2 (call_id 'c1'): cost_usd must be a finite number >= 0, got 1" + "0" * 309


def test_the_first_record_and_key_are_named_as_v1_934_names_them():
    both = attempt("c1", latency_ms=10 ** 309, cost_usd=None)
    assert refused(report, [BUDGET, attempt("c0"), both]) == message(2, "c1", "latency_ms", 10 ** 309)
    first = [BUDGET, attempt("c0", routing_cost_usd=EDGE), attempt("c1", cost_usd=None)]
    assert refused(report, first) == message(1, "c0", "routing_cost_usd", EDGE)


# --- kept ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", CONVERTS, ids=["largest float", "10**308"])
@pytest.mark.parametrize("key", THREE)
def test_an_int_that_converts_is_summed_as_a_float(key, value):
    [row] = report(log(key, value))
    if key == "latency_ms":   # nearest rank of [100.0, float(value)]
        assert (row["p50_latency_ms"], row["p95_latency_ms"]) == (100.0, float(value))
    else:   # 0.01 is lost beside a value this large
        assert row[key] == float(value) == round(0.01 + float(value), 6)
    [same] = opportunities(log(key, value)[1:])
    assert same["calls"] == 2


@pytest.mark.parametrize("key", ["input_tokens", "output_tokens"])
def test_a_token_count_too_large_for_a_float_is_summed_exactly(key):
    [row] = report(log(key, 10 ** 309))
    assert row[key] == 10 ** 309 + {"input_tokens": 10, "output_tokens": 5}[key]
    assert type(row[key]) is int


def test_a_sum_past_the_largest_float_still_totals_inf():
    records = [attempt("c0", cost_usd=10 ** 308), attempt("c1", cost_usd=10 ** 308)]
    [row] = report(records)
    assert row["cost_usd"] == math.inf


def test_audited_results_keeps_its_own_reading():
    # 8.3 v1.935's Not in this version item: row REC2 decides whether audited_results takes report's check
    plain = attempt("c1", cost_usd=10 ** 309, routing_cost_usd=10 ** 309)
    [row] = audited_results([plain], {"c1": True})
    assert "cost_usd" not in row and row["latency_ms"] == 100.0
    # from v1.938 (row REC2, 8.3 v1.938) such a latency is left out of the row, where it raised OverflowError
    [row] = audited_results([attempt("c1", latency_ms=10 ** 309)], {"c1": True})
    assert "latency_ms" not in row and row["input_tokens"] == 10


# --- a generator (nit 4) --------------------------------------------------------------------------------------------

def test_records_given_as_a_generator_read_as_the_list():
    clean = [BUDGET, attempt("c0"), attempt("c1", task="u", cost_usd=0.5), attempt("c2", shadow=True)]
    assert report(rec for rec in clean) == report(clean)
    assert report((rec for rec in clean), shadow=True) == report(clean, shadow=True)
    assert opportunities(rec for rec in clean) == opportunities(clean)
    for value in (10 ** 309, None):
        bad = log("cost_usd", value)
        assert refused(report, (rec for rec in bad)) == message(2, "c1", "cost_usd", value)
        assert refused(opportunities, (rec for rec in bad)) == message(2, "c1", "cost_usd", value)


# --- the CLI ------------------------------------------------------------------------------------------------------

def test_model_routing_report_prints_the_message(tmp_path):
    path = tmp_path / "calls.jsonl"
    line = json.dumps(attempt("c1", latency_ms=0.0)).replace('"latency_ms": 0.0', '"latency_ms": 1' + "0" * 309)
    assert json.loads(line)["latency_ms"] == 10 ** 309
    path.write_text(line + "\n", encoding="utf-8")
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(["report", "--log", str(path)])
        except SystemExit as exc:
            code = exc.code
    # from v1.939 (row REC3) the line names the log file and line first (DESIGN 10 v1.939)
    assert (code, out.getvalue(), err.getvalue()) == (
        2, "", f"error: {path}:1: record 0 (call_id 'c1'): latency_ms must be a finite number >= 0, got 1"
        + "0" * 309 + "\n")


# --- tests/test_report_record_values.py (nits 1 and 3) ------------------------------------------------------------

def test_opportunities_gets_all_13_refused_values():
    import test_report_record_values as values
    source = Path(values.__file__).read_text(encoding="utf-8")   # from v1.936 (row REC6, review iter-874 nit 2)
    head = source[:source.index("def test_opportunities_names_the_place_in_the_records_it_is_given(")]
    assert head.rstrip().split("\n")[-2:] == ['@pytest.mark.parametrize("value", REFUSED, ids=repr)',
                                             '@pytest.mark.parametrize("key", KEYS)']
    assert len(REFUSED) == 13


def test_the_executor_s_records_test_asserts_each_cost_s_and_latency_s_type():
    import test_report_record_values as values
    source = Path(values.__file__).read_text(encoding="utf-8")   # from v1.936 (row REC6, review iter-874 nit 2)
    body = source[source.index("def test_the_executor_s_records_all_pass("):]
    body = body[:body.index("\n\n\n")]
    assert body.count("type(value) in (int, float) and math.isfinite(value)") == 1


# --- the documents ------------------------------------------------------------------------------------------------

def test_the_docstrings_name_v1_935():
    doc = " ".join(report.__doc__.split())
    assert doc.count(
        "From v1.935 (DESIGN 8.3, row REC4) an ``int`` too large for a float is no finite number, so such a cost or "
        "latency is refused too, where it raised ``OverflowError``.") == 1
    doc = " ".join(opportunities.__doc__.split())
    assert doc.count("From v1.935 that check refuses an ``int`` too large for a float too (DESIGN 8.3 v1.935).") == 1


def _eight3():
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index("### 8.3 "):design.index("## 9. ")]


def test_design_8_3_states_v1_935():
    # named test_design_8_3_states_v1_935_last until v1.936 (row REC6), whose item follows it
    lines = _eight3().split("\n")
    lead = ("- v1.935 `report` and `opportunities` (row REC4, review iter-873 should-fix 1 and nits 1 to 4, 8.3 "
            "v1.934): an attempt record whose `latency_ms`, `cost_usd` or `routing_cost_usd` is an `int` too large "
            "for a float raises v1.934's `ValueError` naming the record")
    [mine] = [line for line in lines if line.startswith(lead)]
    at = lines.index(mine)
    assert lines[at - 1].startswith("  - Not in this version: `budget_report` reading the rule")   # v1.934's last
    subs = lines[at + 1:at + 6]
    assert [line.split(":", 1)[0].split(" (")[0] for line in subs] == [
        "  - Refused", "  - Kept", "  - `opportunities`", "  - Tests", "  - Not in this version"]
    assert lines[at + 6].startswith("- v1.936 `report` and `opportunities` (row REC6")   # from v1.936 its item follows
    text = "\n".join([mine] + subs)
    for kept in ("A log whose attempt records hold no such value reports as at v1.934, key for key.",
                 "whose magnitude is at least `2 ** 1024 - 2 ** 970`, about 1.8e308",
                 "every JSON integer literal of 310 digits or more, and a 309-digit one from there up",
                 "`record <place> (call_id <call_id>): <key> must be a finite number >= 0, got <value>`",
                 "`2 ** 1024 - 2 ** 970 - 1` (the largest float's value) and `10 ** 308` too, is summed",
                 "`10 ** 309` too, summed exactly",
                 "a sum of convertible values past the largest float still totals `inf`",
                 "a comment says `report`'s own check of them cannot raise",
                 "(tests/test_report_record_overflow.py)",
                 "`opportunities` gets all 13 refused values",
                 "`audited_results`, which still raises `OverflowError` on such an integer",
                 "`model_routing.__all__` is unchanged."):
        assert text.count(kept) == 1, kept
    for line in [mine] + subs:
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000 and not any(d in line for d in NO_DASH)


def test_v1_934_s_checked_item_is_restated():
    assert _eight3().count(
        "finite and at least 0, as v1.614 reads a cost (finite as `float()` reads it, so an `int` too large for a "
        "float is refused too, 8.3 v1.935; restated at v1.935, row REC4). Those are the JSON types") == 1


def test_the_changelog_holds_v1_935_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_935_and_its_clause_comes_second_in_the_status_line until v1.939 (row
    # REC3), whose clause pushed v1.934's off
    # named test_the_changelog_ends_with_v1_935_and_the_status_line_leads_with_it until v1.936 (row REC6), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]
    assert last == (
        "- v1.935 (2026-12-13): spec, code and tests (8.3, row REC4, review iter-873 should-fix 1 and nits 1 to 4). "
        "`report` and `opportunities` refuse a `latency_ms`, `cost_usd` or `routing_cost_usd` that is an `int` too "
        "large for a float with v1.934's `ValueError` naming the record, where it raised a bare `OverflowError`, and "
        "`model-routing report` prints it as its `error:` line. A log with no such value reports as before, and so "
        "do every README transcript and evidence file.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.935 ") for line in changelog) == 1
    assert changelog[-6].startswith("- v1.934 (2026-12-13): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.939, 2026-12-13 (v1.939, ")  # from v1.936 (row REC6)
    assert status.count(
        "(row REC6); v1.935, spec, code and tests: `report` and `opportunities` refuse a cost or latency that is "
        "an `int` too large for a float, naming the record, where it raised `OverflowError` (row REC4); earlier "
        "versions are in CHANGELOG.md)") == 1  # from v1.939 (row REC3)
    assert "; v1.934, " not in status and "(row REC1)" not in status  # from v1.939 (row REC3)
    assert "; v1.930, " not in status and "(row PRICE1f)" not in status  # from v1.935 (row REC4)
    # v1.936's clause pushed v1.931's (row DOC101) off; the line's last clause is the one the endswith below names
    assert "; v1.931, " not in status and "(row DOC101)" not in status
    assert status.endswith(" (row REC4); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
