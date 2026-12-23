"""DESIGN 8.3 v1.938 (row REC2, the SCOUT iter 870 probe): `budget_report` refuses a cost no executor writes.

Through v1.937 `budget_report` read each attempt record's `cost_usd` by `float()`: null, an array or an object raised
a bare `TypeError` naming no record, `"12"` was summed as 12.0 and `"NaN"` made `spent_usd` and `budget_used_pct`
NaN. From v1.938 each attempt record's `cost_usd` is checked by v1.934's rule for a cost, at the record's place in
`records`, after the `budgets` checks and before any `ts` is read, whatever the budgets; the keys `budget_report`
never reads are not checked by it. `opportunities` has run `report`'s check since v1.934. `audited_results` keeps
its own reading, and from v1.938 reads an `int` too large for a float as no finite number, where it raised a bare
`OverflowError`. Committed ahead of the code (v1.938 red commit): every test below that passes a refused cost to
`budget_report`, passes such an integer to `audited_results` or reads a docstring fails on v1.937, and so do
`test_the_finite_number_test_raises_nothing` with each of v1.935's three integers too large for a float and
`test_report_s_check_catches_no_overflow_of_its_own` (named from v1.941, row REC10, review iter-877 nit 5).

From row REC15 (SCOUT iter 880, tests only, no version) the executor's records test also reads
tests/test_report_record_values.py's two-step `.call_workflow` run and `.call` cut by its whole-call deadline.
From row REC15a (review iter-929 nit 1, tests only, no version) it pins each one's spend under a total budget.
"""

import inspect
import math
from pathlib import Path

import pytest

from model_routing import Budget, audited_results, budget_report, opportunities, report
from model_routing import monitor
from test_audited_cascades import CHEAP, P, call_of, closing
from test_record_keys import scenarios
from test_report_record_values import BUDGET, REFUSED, TS, attempt, deadline_log, message, workflow_log

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
V1_938_LINE = (  # pinned whole from v1.941 (row REC10, review iter-877 nit 4); restated at v1.943 (row REC17, nit 1)
    "- v1.938 (2026-12-13): spec, code and tests (8.3, row REC2, the SCOUT iter 870 probe). `budget_report` refuses an "
    "attempt record whose `cost_usd` holds a value v1.934's check refuses, with its `ValueError` naming the record, "
    "where it raised a bare `TypeError` or `ValueError` or summed the value, and `audited_results` leaves out a "
    "`latency_ms`, or "
    "refuses a procedure's `cost_usd`, that is an `int` too large for a float, where it raised `OverflowError`. A log "
    "with no such value reports as before, and so do every README transcript and evidence file.")
OVER = [2 ** 1024 - 2 ** 970, 10 ** 309, -(10 ** 309)]   # v1.935's integers too large for a float
BAD = REFUSED + OVER
TOTAL = Budget(name="b", limit_usd=1.0, mode="warn")
DAY = Budget(name="d", limit_usd=1.0, mode="warn", window="day")
MONTH = Budget(name="m", limit_usd=1.0, mode="warn", window="month")
ELSEWHERE = Budget(name="o", limit_usd=1.0, mode="warn", task="other")   # applies to no record below
SETS = {"total": [TOTAL], "day": [DAY], "month": [MONTH], "none": [], "not its task": [ELSEWHERE],
        "all": [TOTAL, DAY, MONTH, ELSEWHERE]}
OTHER_KINDS = {"budget_event": "warned", "advised_mode": "inline", "anomaly": "cache_miss",
               "throttle_event": "refused", "deadline_event": "cut"}


def shown(value):
    text = repr(value)
    return text if len(text) <= 24 else f"{type(value).__name__}:{len(text)}"


def log(value, **extra):
    """A budget record, c0's answer, then c1's answer holding ``value`` as its ``cost_usd``, at place 2."""
    return [BUDGET, attempt("c0"), attempt("c1", cost_usd=value, **extra)]


def refused(records, budgets):
    with pytest.raises(ValueError) as raised:
        budget_report(records, budgets)
    return str(raised.value)


# --- budget_report refuses a cost no executor writes ----------------------------------------------------------------

@pytest.mark.parametrize("budgets", list(SETS))
@pytest.mark.parametrize("value", BAD, ids=shown)
def test_a_refused_cost_raises_the_named_message_whatever_the_budgets(value, budgets):
    assert refused(log(value), SETS[budgets]) == message(2, "c1", "cost_usd", value)


def test_the_first_such_record_is_named():
    records = [BUDGET, attempt("c0", cost_usd="x"), attempt("c1", cost_usd=None)]
    assert refused(records, [TOTAL]) == message(1, "c0", "cost_usd", "x")
    assert refused([attempt(None, cost_usd=[1])], [TOTAL]) == message(0, None, "cost_usd", [1])


def test_a_shadow_record_is_checked():
    assert refused(log(None, shadow=True), [TOTAL]) == message(2, "c1", "cost_usd", None)


@pytest.mark.parametrize("key", list(OTHER_KINDS))
@pytest.mark.parametrize("value", [None, "12", math.nan, [1], 10 ** 309], ids=shown)
def test_a_record_of_another_kind_that_holds_such_a_value_passes_by(key, value):
    other = {"ts": TS, "call_id": "x", "task": "t", "budget": "b", key: OTHER_KINDS[key]}
    want = budget_report([other, attempt("c0")], SETS["all"])
    assert budget_report([{**other, "cost_usd": value}, attempt("c0")], SETS["all"]) == want


def test_the_budgets_checks_come_first():
    bad = log(None)
    assert refused(bad, "b") == "budgets must be a list or tuple of Budget, got 'b'"
    assert refused(bad, [TOTAL, TOTAL]) == "budget names must be unique, got ['b', 'b']"


def test_the_check_comes_before_any_ts_is_read():
    unread = attempt("c0", ts="not a time")
    assert refused([unread, attempt("c1", cost_usd=None)], [DAY]) == message(1, "c1", "cost_usd", None)
    assert refused([unread], [DAY]) == ("call_id 'c0': ts 'not a time' is no ISO 8601 timestamp, so budget 'd' "
                                        "cannot read its window")


@pytest.mark.parametrize("key", ["latency_ms", "input_tokens", "output_tokens", "routing_cost_usd"])
@pytest.mark.parametrize("value", [None, "12", -3, 12.5, math.nan, [1], 10 ** 309], ids=shown)
def test_a_refused_value_at_a_key_budget_report_never_reads_leaves_its_rows(key, value):
    records = [BUDGET, attempt("c0"), attempt("c1", **{key: value})]
    assert budget_report(records, SETS["all"]) == budget_report(log(0.01), SETS["all"])
    count = key.endswith("_tokens")
    if not (value == 12.5 and not count or value == 10 ** 309 and count):   # each refused by report (v1.934, v1.935)
        with pytest.raises(ValueError):
            report(records)


def test_the_rows_of_absent_and_valid_costs_by_hand():
    absent = attempt("c1", ts="2026-12-14T05:00:00Z")
    del absent["cost_usd"]
    records = [BUDGET, attempt("c0", cost_usd=0.25), absent, attempt("c2", cost_usd=0),
               attempt("c3", cost_usd=10), attempt("c4", cost_usd=0.5, shadow=True)]
    row = {"mode": "warn", "limit_usd": 1.0, "warn_records": 0, "refused_records": 0}
    assert budget_report(records, [TOTAL, DAY, MONTH, ELSEWHERE]) == [
        {"budget": "b", "window": None, **row, "spent_usd": 10.75, "budget_used_pct": 1075.0},
        {"budget": "d", "window": "2026-12-13", **row, "spent_usd": 10.75, "budget_used_pct": 1075.0},
        {"budget": "d", "window": "2026-12-14", **row, "spent_usd": 0.0, "budget_used_pct": 0.0},
        {"budget": "m", "window": "2026-12", **row, "spent_usd": 10.75, "budget_used_pct": 1075.0},
        {"budget": "o", "window": None, **row, "spent_usd": 0.0, "budget_used_pct": 0.0}]
    assert [list(r) for r in budget_report(records, [TOTAL])] == [
        ["budget", "window", "mode", "limit_usd", "spent_usd", "budget_used_pct", "warn_records",
         "refused_records"]]  # each row's keys, in v1.598's order


@pytest.fixture(scope="module")
def written(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("budget-values")
    out = scenarios(tmp)
    out["workflow run"] = workflow_log(tmp)   # row REC15
    out["deadline cut"] = deadline_log(tmp)   # row REC15
    return out


def test_the_executor_s_records_all_pass(written):
    # "workflow run" and "deadline cut" from row REC15 (SCOUT iter 880)
    assert {"plain", "fallback", "cascade", "procedure", "pair", "delegated", "shadowed", "warn budget",
            "workflow run", "deadline cut"} <= set(written)
    for name, records in written.items():
        rows = budget_report(records, [TOTAL, DAY, MONTH])
        assert rows and all(math.isfinite(r["spent_usd"]) and r["spent_usd"] >= 0 for r in rows), name
    # row REC15a (review iter-929 nit 1), by hand: the run's extract step on f/small (0.2 in, 0.6 out per 1M tokens)
    # read 1,000 tokens and wrote 100, 0.0002 + 0.00006 = 0.00026, and its check step on f/large (5 in, 15 out)
    # read 2,000 and wrote 300, 0.01 + 0.0045 = 0.0145, so 0.01476 spent, 1.476% of 1.0, and `budget_report`
    # rounds the sum and the percent to 6 places, which leaves both as they are; the cut call's one attempt
    # failed with no token read or written, cost 0.0, and its deadline record holds no cost
    [run] = budget_report(written["workflow run"], [TOTAL])
    assert (run["spent_usd"], run["budget_used_pct"]) == (0.01476, 1.476)
    [cut] = budget_report(written["deadline cut"], [TOTAL])
    assert (cut["spent_usd"], cut["budget_used_pct"]) == (0.0, 0.0)


def test_records_given_as_a_generator_read_as_the_list():
    clean = [BUDGET, attempt("c0"), attempt("c1", cost_usd=0.5)]
    assert budget_report((rec for rec in clean), [TOTAL, DAY]) == budget_report(clean, [TOTAL, DAY])
    for value in (None, 10 ** 309):
        assert refused((rec for rec in log(value)), [TOTAL]) == message(2, "c1", "cost_usd", value)


@pytest.mark.parametrize("value", BAD, ids=shown)
def test_opportunities_still_refuses_each_value(value):
    with pytest.raises(ValueError) as raised:
        opportunities(log(value))
    assert str(raised.value) == message(2, "c1", "cost_usd", value)


# --- audited_results keeps its own reading --------------------------------------------------------------------------

@pytest.mark.parametrize("value", OVER, ids=shown)
def test_audited_results_leaves_out_a_latency_too_large_for_a_float(value):
    assert audited_results([attempt("c1", latency_ms=value)], {"c1": True}) == [
        {"task": "t", "model": "a/m", "item": "c1", "correct": True, "input_tokens": 10, "output_tokens": 5}]


@pytest.mark.parametrize("value", OVER, ids=shown)
def test_audited_results_refuses_a_procedure_cost_too_large_for_a_float_by_name(value):
    with pytest.raises(ValueError) as raised:
        audited_results([call_of("a", CHEAP, "ok"), closing("a", "ok", cost_usd=value)], {"a": True})
    assert str(raised.value) == ("call_id 'a': its procedure's closing record's cost_usd must be a finite number "
                                 f">= 0, got {value!r}")
    with pytest.raises(ValueError) as raised:
        audited_results([call_of("a", CHEAP, "ok", cost_usd=value), closing("a", "ok")], {"a": True})
    assert str(raised.value) == (f"call_id 'a': a record of its procedure {P!r} before its closing one has cost_usd "
                                 f"{value!r}, not a finite number >= 0")


def test_audited_results_keeps_leaving_out_what_it_cannot_use():
    rec = attempt("c1", latency_ms="12", input_tokens=12.5, cost_usd=None, routing_cost_usd=[1])
    assert audited_results([rec], {"c1": True}) == [{"task": "t", "model": "a/m", "item": "c1", "correct": True}]


@pytest.mark.parametrize("value,finite", [
    (2 ** 1024 - 2 ** 970, False), (10 ** 309, False), (-(10 ** 309), False), (2 ** 1024 - 2 ** 970 - 1, True),
    (10 ** 308, True), (0, True), (0.0, True), (1e308, True), (True, False), (None, False), (math.nan, False),
    (math.inf, False), (-1, False), ("1", False)], ids=shown)
def test_the_finite_number_test_raises_nothing(value, finite):
    assert monitor._finite_cost(value) is finite


def test_report_s_check_catches_no_overflow_of_its_own():
    assert "OverflowError" not in inspect.getsource(monitor._check_summed).split('"""')[2]
    for value in OVER:
        with pytest.raises(ValueError) as raised:
            report(log(value))
        assert str(raised.value) == message(2, "c1", "cost_usd", value)


# --- the docstrings, spec, CHANGELOG and Status lines ---------------------------------------------------------------

def test_the_docstrings_name_v1_938():
    doc = " ".join(budget_report.__doc__.split())
    assert ("From v1.938 each attempt record's ``cost_usd`` is checked as ``report`` checks a cost (DESIGN 8.3 "
            "v1.934), named by its place in ``records``, before any ``ts`` is read (DESIGN 8.3 v1.938).") in doc
    doc = " ".join(audited_results.__doc__.split())
    assert ("From v1.938 it keeps its own reading of a record's token counts, time and cost, not ``report``'s "
            "check, and reads an ``int`` too large for a float as no finite number (DESIGN 8.3 v1.938).") in doc
    doc = " ".join(monitor._finite_cost.__doc__.split())
    assert "from v1.938 (row REC2) an ``int`` too large for a float is none, as v1.935 reads finite" in doc


def _section_8_3():
    text = DESIGN.read_text(encoding="utf-8")
    return text.split("\n### 8.3 ")[1].split("\n## 9. Data files")[0].rstrip("\n").split("\n")


def test_design_8_3_states_v1_938_after_v1_936_and_before_v1_940():
    # named test_design_8_3_ends_with_v1_938_after_v1_936 until v1.940 (row REC7), whose item follows it
    lines = _section_8_3()
    at = next(i for i, line in enumerate(lines) if line.startswith("- v1.938 "))
    end = next(i for i, line in enumerate(lines) if line.startswith("- v1.940 "))  # from v1.940 (row REC7)
    assert end == at + 8
    assert lines[at - 1].startswith("  - Not in this version: a `spend_share` when one task's `cost_usd` is `inf`")
    assert lines[at].startswith(
        "- v1.938 `budget_report`, `opportunities` and `audited_results` (row REC2, the SCOUT iter 870 probe, 8.3 "
        "v1.598, v1.632, v1.645, v1.934 and v1.935): `budget_report` refuses an attempt record whose `cost_usd` holds "
        "a value v1.934's check refuses, naming the record,")
    assert lines[at].endswith("A log whose attempt records hold no such value reports as at v1.937, key for key.")
    assert [line.split(":")[0] for line in lines[at + 1:end]] == [
        "  - `budget_report` (v1.598)", "  - Why `cost_usd` alone", "  - `opportunities` (v1.645) is unchanged",
        "  - `audited_results` (v1.632, v1.636, v1.637) keeps its own reading, not v1.934's",
        "  - Unchanged", "  - Tests (tests/test_budget_report_record_values.py)", "  - Not in this version"]
    item = "\n".join(lines[at:end])
    for words in ("`record <place> (call_id <call_id>): cost_usd must be a finite number >= 0, got <value>`",
                  "after the `budgets` checks and before any `ts` is read or any row is built, whatever the budgets",
                  "A missing `cost_usd` still reads as 0.0.", "(review iter-874 nit 4)",
                  "`report`'s check now catches no `OverflowError` of its own, since that test raises none.",
                  "the CLI naming the log file and line of the record (row REC3). `model_routing.__all__` is "
                  "unchanged."):
        assert words in item, words
    assert item.isascii() and not any(c in item for c in NO_DASH)


def test_the_changelog_holds_v1_938_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_938_and_its_clause_ends_the_status_line until v1.943 (row REC17), whose
    # clause pushed it off
    # named test_the_changelog_holds_v1_938_and_its_clause_comes_second_in_the_status_line until v1.942 (row
    # REC12), whose clause pushed v1.937's off
    # named test_the_changelog_ends_with_v1_938_and_the_status_line_leads_with_it until v1.939 (row REC3), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-147]  # from v1.941 (row REC10): the whole line, review iter-877 nit 4
    assert last == V1_938_LINE
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(c in last for c in NO_DASH)
    assert sum(line.startswith("- v1.938 ") for line in changelog) == 1
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")  # from v1.939 (row REC3)
    assert "; v1.938, " not in status and "(row REC2)" not in status  # from v1.943 (row REC17)
    assert "; v1.937, " not in status and "(row REC5)" not in status  # from v1.942 (row REC12)
    assert "; v1.934, " not in status and "(row REC1)" not in status  # from v1.939 (row REC3)
    # v1.938's clause pushed v1.933's (row DOC100) off; the line's last clause is the one the endswith below names
    assert "; v1.933, " not in status and "(row DOC100)" not in status
    assert status.endswith("with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
