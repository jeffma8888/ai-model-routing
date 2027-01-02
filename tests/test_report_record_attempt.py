"""DESIGN 8.3 v1.947 (row REC21, review iter-884's scope caveat): v1.934's check holds `attempt` too.

Through v1.946 only `report`'s row loop read `attempt`, after v1.934's check, by `int()` in v1.579's fallback test of
a final record: `"x"` and NaN raised a bare `ValueError`, null, an array and an object a `TypeError` and an infinity an
`OverflowError`, none naming the record, while `true`, `"1"`, `1.0` and `1.5` were read as attempt 1. With
`shadow=True` the shadow records are set apart before that loop, so `model-routing report --shadow` passed a shadow
record whose `attempt` is `"x"` in its first call and raised in the text path's later calls, after the table was on
stdout. From v1.947 `attempt` is checked first, as a token count is, so the first call refuses the record by its place.
Committed ahead of the code (v1.947 red commit): every test below that passes a refused value fails on v1.946.

From row REC15a (review iter-929 should-fix 1, tests only, no version) the executor's records test also reads
tests/test_report_record_values.py's two-step `.call_workflow` run and `.call` cut by its whole-call deadline, since
it is the one round trip that runs `report` with `rate_limited=True` and `deadline_cut=True`, and pins the count
each of the two options gives on them.
"""

import json
import math
from pathlib import Path

import pytest

from model_routing import opportunities, report
from model_routing import monitor
from test_record_keys import scenarios
from test_report_record_place_cli import OPTIONS, bad_line, option_id, run, two_logs
from test_report_record_values import deadline_log, workflow_log
from test_report_sides import pair_log
from test_report_sides_handoff import handoff_log

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
TS = "2026-12-13T00:00:00Z"
BUDGET = {"ts": TS, "call_id": "b0", "task": "t", "budget_event": "warned", "budget": "b", "mode": "warn",
          "spent_usd": 0.5, "limit_usd": 1.0}
# refused for `attempt`, as v1.934 refuses them for a token count (8.3 v1.947's Refused bullet)
REFUSED = [None, True, False, "1", "x", "NaN", -1, -0.5, 1.0, 0.0, 1.5, math.nan, math.inf, -math.inf, [1], {"a": 1}]


def attempt(call_id, **extra):
    out = {"ts": TS, "call_id": call_id, "task": "t", "flavor": "cost_effective", "model": "a/m", "family": "a",
           "attempt": 0, "final": True, "outcome": "ok", "error": None, "latency_ms": 100.0, "input_tokens": 10,
           "output_tokens": 5, "cost_usd": 0.01, "routing_cost_usd": 0.01}
    out.update(extra)
    return out


def message(place, call_id, value, key="attempt"):
    return f"record {place} (call_id {call_id!r}): {key} must be an int >= 0, got {value!r}"


def refused(fn, records, **kwargs):
    with pytest.raises(ValueError) as raised:
        fn(records, **kwargs)
    return str(raised.value)


# --- the refused values -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("final", [True, False])
@pytest.mark.parametrize("value", REFUSED, ids=repr)
def test_each_refused_attempt_is_named_at_its_place(value, final):
    records = [BUDGET, attempt("c0"), attempt("c1", attempt=value, final=final)]
    for kwargs in ({}, {"shadow": True}, {"by": "task", "rate_limited": True}, {"by": "task", "deadline_cut": True}):
        assert refused(report, records, **kwargs) == message(2, "c1", value), kwargs
    assert refused(opportunities, records) == message(2, "c1", value)


@pytest.mark.parametrize("value", REFUSED, ids=repr)
def test_a_shadow_record_s_attempt_is_checked_by_report_and_passed_by_by_opportunities(value):
    records = [BUDGET, attempt("c0", pair_id="p0"),
               attempt("c0-shadow", pair_id="p0", shadow=True, model="b/m", attempt=value)]
    for shadow in (False, True):
        assert refused(report, records, shadow=shadow) == message(2, "c0-shadow", value)
    [row] = opportunities(records)
    assert (row["task"], row["calls"]) == ("t", 1)


def test_attempt_is_named_before_latency_ms():
    records = [attempt("c0", attempt="x", latency_ms=None, input_tokens=-1)]
    assert refused(report, records) == message(0, "c0", "x")
    assert refused(opportunities, records) == message(0, "c0", "x")
    assert monitor._CHECKED == (("attempt", True),) + monitor._SUMMED
    assert [key for key, _ in monitor._CHECKED] == [
        key for key, _ in monitor.RECORD_KEYS if key in {k for k, _ in monitor._CHECKED}]  # 8.1's order


def test_a_huge_int_attempt_passes_as_an_int():
    [row] = report([attempt("c0", attempt=10 ** 400)])
    assert (row["calls"], row["fallback_calls"]) == (1, 1)


# --- the values that pass ---------------------------------------------------------------------------------------

def test_an_absent_attempt_reads_as_a_first_attempt_and_valid_ones_count_as_before():
    plain = attempt("c2")
    del plain["attempt"]
    records = [attempt("c0", final=False, outcome="error", error="boom"), attempt("c0", attempt=1, model="b/m"),
               plain, attempt("c3", attempt=2, model="b/m")]
    rows = {row["group"]: row for row in report(records)}
    # a/m: c0's first attempt (an error, not final) and c2's answer, which lacks `attempt` and so is no fallback
    assert {k: rows["a/m"][k] for k in ("attempts", "calls", "errors", "fallback_calls", "fallback_rate")} == {
        "attempts": 2, "calls": 1, "errors": 1, "fallback_calls": 0, "fallback_rate": 0.0}
    # b/m: c0's second attempt and c3's third, each final on a plain entry, so each a fallback (v1.577's count)
    assert {k: rows["b/m"][k] for k in ("attempts", "calls", "errors", "fallback_calls", "fallback_rate")} == {
        "attempts": 2, "calls": 2, "errors": 0, "fallback_calls": 2, "fallback_rate": 1.0}


@pytest.fixture(scope="module")
def written(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("record-attempt")
    out = scenarios(tmp)
    out["pair log"] = pair_log()[0]
    out["hand-off with a harness"] = handoff_log()
    out["workflow run"] = workflow_log(tmp)   # row REC15a
    out["deadline cut"] = deadline_log(tmp)   # row REC15a
    return out


def test_the_executor_s_records_all_pass(written):
    # "workflow run" and "deadline cut" from row REC15a (review iter-929 should-fix 1)
    assert {"plain", "fallback", "cascade", "procedure", "pair", "delegated", "shadowed", "warn budget",
            "workflow run", "deadline cut"} <= set(written)
    seen = 0
    for name, records in written.items():
        for rec in records:
            if "attempt" in rec:
                value = rec["attempt"]
                assert isinstance(value, int) and not isinstance(value, bool) and value >= 0, name
                seen += 1
        for shadow in (False, True):
            report(records, shadow=shadow)
        report(records, by="task", rate_limited=True)
        report(records, by="task", deadline_cut=True)
    assert seen > 0
    # row REC15a, by hand: the cut call wrote x/small's attempt record, `final` false, then one deadline record
    # whose `deadline_event` is "cut", both of task `t` and call_id `call-0`, so one row `t`: 1 attempt, no call
    # (no final record) and 1 distinct call_id cut by its deadline
    [cut] = report(written["deadline cut"], by="task", deadline_cut=True)
    assert (cut["group"], cut["attempts"], cut["calls"], cut["deadline_cut_calls"]) == ("t", 1, 0, 1)
    # the run's two steps each answered at attempt 0 and wrote no throttle record, so 1 call each and no call a
    # `RateLimited` ended; `report` sorts its rows by descending `cost_usd`, then `group`, so `check` (0.0145)
    # leads `extract` (0.00026) by cost, though the run wrote extract's record first
    rows = report(written["workflow run"], by="task", rate_limited=True)
    assert [(r["group"], r["calls"], r["rate_limited_calls"]) for r in rows] == [("check", 1, 0), ("extract", 1, 0)]


# --- through the CLI: review iter-884's probe -----------------------------------------------------------------------

def probe_log(tmp_path):
    """A routed record and its shadow record whose `attempt` is "x", the shadow at line 2 (record 1)."""
    path = tmp_path / "calls.jsonl"
    routed = attempt("c1", pair_id="p1")
    shadow = attempt("c1-shadow", pair_id="p1", shadow=True, model="b/m", attempt="x")
    path.write_text(json.dumps(routed) + "\n" + json.dumps(shadow) + "\n", encoding="utf-8")
    return path


@pytest.mark.parametrize("options", OPTIONS, ids=option_id)
def test_the_probe_s_log_through_main(tmp_path, options):
    path = probe_log(tmp_path)
    code, out, err = run(["report", "--log", str(path)] + options)
    if "--opportunities" in options:   # a shadow record, which `opportunities` neither checks nor sums
        assert (code, err) == (0, "") and out != ""
    else:   # the first `report` call refuses it, before anything is printed
        assert (code, out, err) == (2, "", f"error: {path}:2: {message(1, 'c1-shadow', 'x')}\n")


@pytest.mark.parametrize("options", OPTIONS, ids=option_id)
@pytest.mark.parametrize("text,value", [('"x"', "x"), ("null", None), ("true", True), ("1.5", 1.5), ("[1]", [1])],
                         ids=lambda v: v if isinstance(v, str) else None)
def test_a_routed_record_s_attempt_is_named_by_its_file_and_line(tmp_path, text, value, options):
    a, b = two_logs(tmp_path, "attempt", text)
    assert bad_line("c3", "attempt", text).count(f'"attempt": {text}') == 1
    code, out, err = run(["report", "--log", str(a), "--log", str(b)] + options)
    assert (code, out, err) == (2, "", f"error: {b}:3: {message(3, 'c3', value)}\n")


# --- the docstrings and the code ------------------------------------------------------------------------------------

def test_the_docstrings_name_v1_947():
    assert report.__doc__.count("From v1.947 (DESIGN 8.3, row REC21) ``attempt`` is checked too, first, as a token "
                                "count is") == 1
    assert monitor._check_summed.__doc__.count("(``_CHECKED`` unless given: ``attempt``, from v1.947 (row REC21), "
                                               "then ``_SUMMED``)") == 1
    assert monitor._check_summed.__defaults__ == (monitor._CHECKED,)


# --- the spec, CHANGELOG and Status lines ------------------------------------------------------------------------

def _eight3():
    text = DESIGN.read_text(encoding="utf-8")
    return text.split("\n### 8.3 ")[1].split("\n## 9. Data files")[0].rstrip("\n").split("\n")


V1_947_HEAD = (
    "- v1.947 `report` and `opportunities` (row REC21, review iter-884's scope caveat, 8.1, 8.3 v1.579 and v1.934): "
    "v1.934's check holds `attempt` too, as it holds a token count, so an attempt record whose `attempt` is no `int` "
    "that is not a `bool`, at least 0, raises `ValueError` naming the record by its place, where through v1.946 only "
    "`report`'s row loop read `attempt`, after the check, and on a final record raised a bare `ValueError`, "
    "`TypeError` or `OverflowError` that named no record, or read the value as an attempt. A log whose attempt "
    "records hold an `int` `attempt` at least 0, or none, reports as at v1.946, key for key.")


V1_947_TESTS = (
    "  - Tests (tests/test_report_record_attempt.py): each refused value raises the named message at its place "
    "after a budget record, by `report` with and without `shadow=True`, with `rate_limited=True` and with "
    "`deadline_cut=True`, and by `opportunities`, on a final record and on one that is not; a shadow record's "
    "by `report` alone, `opportunities` passing it by; `attempt` named before `latency_ms`, the checked keys "
    "in 8.1's order; an `int` too large for a float passes, as an attempt after the first; a record that "
    "lacks `attempt` and ones with 0, 1 and 2, their rows by hand; the records the executor writes pass; "
    "review iter-884's probe log through `main`, under each of the ten option sets of "
    "tests/test_report_record_place_cli.py, exits 2 with nothing on stdout and one `error:` line naming its "
    "file and line, and with `--opportunities` exits 0, and a routed record's refused `attempt` is named by "
    "its file and line under all ten; the docstrings; 10 v1.939's sentence kept; and the spec, CHANGELOG and "
    "Status lines."
)


def test_design_8_3_holds_v1_947_after_v1_946():
    # named test_design_8_3_ends_with_v1_947_after_v1_946 until v1.948 (row REC22), whose item follows it
    lines = _eight3()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.947 ")]
    [v1_946] = [i for i, line in enumerate(lines) if line.startswith("- v1.946 ")]
    assert at == v1_946 + 7
    assert lines[at] == V1_947_HEAD
    assert [line.split(" (")[0].split(":")[0] for line in lines[at + 1:at + 7]] == [
        "  - Checked", "  - Refused", "  - Why", "  - Unchanged", "  - Tests", "  - Not in this version"]
    assert lines[at + 7].startswith("- v1.948 ")  # from v1.948 (row REC22)
    assert lines[at + 5] == V1_947_TESTS   # every test of this file named
    item = "\n".join(lines[at:at + 7])
    for words in ("first, before `latency_ms`, as 8.1's Attempt records table orders them",
                  "`record <place> (call_id <call_id>): attempt must be an int >= 0, got <value>`",
                  "a shadow record, which it neither checks nor hands on, still passes by it.",
                  "JSON null, `true` and `false`, any string (`\"1\"` too), a float (`1.0` and `0.0` too), a negative "
                  "number, NaN, an infinity, an array and an object",
                  "`\"x\"` and NaN raised `ValueError`, null, an array and an object `TypeError` and an infinity "
                  "`OverflowError`, none naming the record; `true`, `\"1\"`, `1.0` and `1.5` were read as attempt 1",
                  "the CLI printed the table, then `error: invalid literal for int() with base 10: 'x'`, naming no "
                  "file or line, and exited 2.",
                  "10 v1.939's sentence that the text path's two later calls refuse none (restated at v1.944, row "
                  "REC18) holds for a shadow record too.",
                  "the CLI making its later calls before it prints, would leave stdout empty but still name no record",
                  "`budget_report`, which reads no `attempt`, keeps v1.938's check of `cost_usd` alone",
                  "(tests/test_report_record_attempt.py)",
                  "a record that is no mapping (row REC16). `model_routing.__all__` is unchanged."):
        assert item.count(words) == 1, words
    for line in lines[at:at + 7]:
        assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000


def test_10_v1_939_keeps_its_sentence():
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count("by the same check, so they refuse none; another `try` wraps the `opportunities` call") == 1


V1_947_LINE = (
    "- v1.947 (2026-12-13): spec, code and tests (8.3, row REC21, review iter-884's scope caveat). v1.934's check "
    "holds `attempt`, an `int` >= 0 that is no `bool`, first, so `report` and `opportunities` refuse an attempt "
    "record whose `attempt` holds another value by its place, where `report`'s fallback test raised a bare "
    "`ValueError`, `TypeError` or `OverflowError` or read `true` or `\"1\"` as attempt 1, and `model-routing "
    "report --shadow` printed its table before an error naming no line. No README transcript or evidence file "
    "changes.")


def test_the_changelog_holds_v1_947_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_947_and_its_clause_ends_the_status_line until v1.952 (row LOG2), whose
    # clause pushed it off
    # named test_the_changelog_holds_v1_947_and_its_clause_comes_second_in_the_status_line until v1.951 (row
    # LOG3), whose clause pushed v1.946's off
    # named test_the_changelog_ends_with_v1_947_and_the_status_line_leads_with_it until v1.948 (row REC22),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-256] == V1_947_LINE
    assert changelog[-257].startswith("- v1.946 (2026-12-13): ")
    assert sum(line.startswith("- v1.947 ") for line in changelog) == 1
    assert V1_947_LINE.isascii() and not any(d in V1_947_LINE for d in NO_DASH)
    assert len(V1_947_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.948 (row REC22)
    assert "; v1.947, " not in status and "(row REC21)" not in status  # from v1.952 (row LOG2)
    assert "; v1.946, " not in status and "(row REC20)" not in status  # from v1.951 (row LOG3)
    assert "; v1.942, " not in status and "(row REC12)" not in status  # v1.947's clause pushed v1.942's off
    assert "; v1.943, " not in status and "(row REC17)" not in status  # from v1.948 (row REC22)
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
