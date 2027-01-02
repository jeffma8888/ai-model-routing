"""DESIGN 8.3 v1.934 (row REC1, the SCOUT iter 870 probe): `report` refuses a summed value no executor writes.

Through v1.933 `report` read an attempt record's `latency_ms`, `input_tokens`, `output_tokens`, `cost_usd` and
`routing_cost_usd` by `int()` and `float()`: null, an array or an object raised a bare `TypeError` and `"abc"` a
`ValueError`, neither naming the record, while `true`, `"12"`, `12.7` and `-3` were summed and `"NaN"` made a cost
NaN. From v1.934 each of the five an attempt record holds is an `int` that is not a `bool`, at least 0 (the two token
counts), or a finite number that is not a `bool`, at least 0 (the other three), or `report` raises `ValueError`
naming the record's place in `records`, its `call_id`, the key and the value; `opportunities` names the place in the
records it is given. Committed ahead of the code (v1.934 red commit): every test below that passes a refused value
or reads a docstring fails on v1.933.

From row REC15 (SCOUT iter 880, tests only, no version) the executor's records test also reads a two-step
`.call_workflow` run and a `.call` whose whole-call deadline cut its fallbacks, each read back from its log file, so
`report`, `opportunities` and (tests/test_budget_report_record_values.py) `budget_report` also read a workflow step's
attempt records, a cut call's last attempt record, whose `final` is false, and its deadline record.
"""

import contextlib
import io
import itertools
import json
import math
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Executor, FakeProvider, Monitor, load_records, opportunities, report
from model_routing.cli import main
from test_executor_deadline import _slow
from test_executor_health import Clock
from test_record_keys import MESSAGES as CALL_MESSAGES, TS as RECORD_TS, Run, ok, outage, problems, router, scenarios
from test_report_sides import pair_log
from test_report_sides_handoff import handoff_log
from test_workflow_rate_limits import MESSAGES as STEP_MESSAGES, PICK, SCRIPT, WF, _router as workflow_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
TS = "2026-12-13T00:00:00Z"
KEYS = ["latency_ms", "input_tokens", "output_tokens", "cost_usd", "routing_cost_usd"]  # 8.1's order
COUNTS = {"input_tokens", "output_tokens"}
# refused for each of the five
REFUSED = [None, True, False, "12", "abc", "NaN", -3, -0.5, math.nan, math.inf, -math.inf, [1], {"a": 1}]
# refused for a token count, summed for the other three
FLOATS = [12.7, 12.0, 0.0]
BUDGET = {"ts": TS, "call_id": "b0", "task": "t", "budget_event": "warned", "budget": "b", "mode": "warn",
          "spent_usd": 0.5, "limit_usd": 1.0}


def attempt(call_id, **extra):
    out = {"ts": TS, "call_id": call_id, "task": "t", "flavor": "cost_effective", "model": "a/m", "family": "a",
           "attempt": 0, "final": True, "outcome": "ok", "error": None, "latency_ms": 100.0, "input_tokens": 10,
           "output_tokens": 5, "cost_usd": 0.01, "routing_cost_usd": 0.01}
    out.update(extra)
    return out


def log(key, value, **extra):
    """A budget record, c0's answer, then c1's answer holding ``value`` at ``key``, at place 2."""
    return [BUDGET, attempt("c0"), attempt("c1", **{key: value}, **extra)]


def message(place, call_id, key, value):
    kind = "an int >= 0" if key in COUNTS else "a finite number >= 0"
    return f"record {place} (call_id {call_id!r}): {key} must be {kind}, got {value!r}"


def refused(fn, records, **kwargs):
    with pytest.raises(ValueError) as raised:
        fn(records, **kwargs)
    return str(raised.value)


# --- the refused values -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", REFUSED, ids=repr)
@pytest.mark.parametrize("key", KEYS)
def test_report_refuses_each_value_naming_the_record(key, value):
    for shadow in (False, True):
        assert refused(report, log(key, value), shadow=shadow) == message(2, "c1", key, value)
    assert refused(report, log(key, value), by="task", audits={"c0": True, "c1": True}) == message(2, "c1", key, value)


@pytest.mark.parametrize("value", FLOATS, ids=repr)
@pytest.mark.parametrize("key", sorted(COUNTS))
def test_a_float_token_count_is_refused(key, value):
    assert refused(report, log(key, value)) == message(2, "c1", key, value)


@pytest.mark.parametrize("value", FLOATS, ids=repr)
@pytest.mark.parametrize("key", ["latency_ms", "cost_usd", "routing_cost_usd"])
def test_a_float_cost_or_latency_is_summed(key, value):
    [row] = report(log(key, value))
    if key == "latency_ms":   # nearest rank of [100.0, value] or [value, 100.0]
        assert (row["p50_latency_ms"], row["p95_latency_ms"]) == (min(100.0, value), max(100.0, value))
    else:
        assert row[key] == round(0.01 + value, 6)


@pytest.mark.parametrize("key", KEYS)
def test_a_shadow_record_is_checked(key):
    records = log(key, None, shadow=True)
    for shadow in (False, True):
        assert refused(report, records, shadow=shadow) == message(2, "c1", key, None)


def test_a_record_with_no_call_id_is_named_by_none():
    records = [BUDGET, {k: v for k, v in attempt("c1", cost_usd="1").items() if k != "call_id"}]
    assert refused(report, records) == message(1, None, "cost_usd", "1")


def test_the_place_counts_every_record_and_the_first_record_is_named():
    marks = [BUDGET, {"advised_mode": "inline", "call_id": "m0", "input_tokens": None},
             {"anomaly": "cache_miss", "call_id": "a0", "task": "t", "model": "a/m"},
             {"throttle_event": "refused", "call_id": "r0", "task": "t", "cost_usd": None},
             {"deadline_event": "cut", "call_id": "d0", "task": "t", "latency_ms": "x"}]
    records = marks + [attempt("c0"), attempt("c1", output_tokens="x"), attempt("c2", latency_ms=None)]
    assert refused(report, records) == message(6, "c1", "output_tokens", "x")


def test_the_first_key_in_8_1_s_order_is_named():
    both = attempt("c1", input_tokens=None, latency_ms=-1.0, routing_cost_usd=None, cost_usd=None)
    assert refused(report, [both]) == message(0, "c1", "latency_ms", -1.0)
    both.pop("latency_ms")
    assert refused(report, [both]) == message(0, "c1", "input_tokens", None)
    both.pop("input_tokens")
    assert refused(report, [both]) == message(0, "c1", "cost_usd", None)


# --- what still reads ---------------------------------------------------------------------------------------------

def test_an_absent_key_reads_as_zero():
    bare = {k: v for k, v in attempt("c1").items() if k not in KEYS}
    [row] = report([attempt("c0"), bare])
    # by hand: two ok attempts, c0's 10 and 5 tokens, 0.01 and 0.01; latencies [0.0, 100.0]
    assert {k: row[k] for k in ("attempts", "ok", "input_tokens", "output_tokens", "cost_usd", "routing_cost_usd",
                                "calls", "p50_latency_ms", "p95_latency_ms")} == {
        "attempts": 2, "ok": 2, "input_tokens": 10, "output_tokens": 5, "cost_usd": 0.01, "routing_cost_usd": 0.01,
        "calls": 2, "p50_latency_ms": 0.0, "p95_latency_ms": 100.0}


def test_valid_values_are_summed_as_before():
    records = [attempt("c0", latency_ms=0, input_tokens=0, output_tokens=0, cost_usd=0, routing_cost_usd=0.0),
               attempt("c1", latency_ms=250, input_tokens=10 ** 12, output_tokens=7, cost_usd=3, routing_cost_usd=0),
               attempt("c2", outcome="error", final=False, latency_ms=5.5, input_tokens=0, output_tokens=0,
                       cost_usd=0.0, routing_cost_usd=0.0)]
    [row] = report(records)
    # by hand: three attempts, two ok (latencies [0, 250]), one error; tokens 10 ** 12 and 7; cost 3, routing 0
    assert {k: row[k] for k in ("attempts", "ok", "errors", "input_tokens", "output_tokens", "cost_usd",
                                "routing_cost_usd", "calls", "failed_calls", "p50_latency_ms", "p95_latency_ms")} == {
        "attempts": 3, "ok": 2, "errors": 1, "input_tokens": 10 ** 12, "output_tokens": 7, "cost_usd": 3.0,
        "routing_cost_usd": 0.0, "calls": 2, "failed_calls": 0, "p50_latency_ms": 0.0, "p95_latency_ms": 250.0}


def test_a_record_of_another_kind_that_holds_such_a_value_passes_by():
    clean = [attempt("c0"), attempt("c1", task="u")]
    odd = {"latency_ms": None, "input_tokens": "x", "output_tokens": [1], "cost_usd": "NaN", "routing_cost_usd": -1}
    plain = [BUDGET, {"advised_mode": "inline", "call_id": "m0", "task": "t"},
             {"anomaly": "cache_miss", "call_id": "a0", "task": "t", "model": "a/m"},
             {"throttle_event": "refused", "call_id": "r0", "task": "t"},
             {"deadline_event": "cut", "call_id": "d0", "task": "t"}]
    marks = [dict(rec, **odd) for rec in plain]
    assert report(marks + clean) == report(plain + clean) == report(clean)
    for flag in ("anomalies", "rate_limited", "deadline_cut"):   # each kind counted where its flag asks for it
        rows = report(marks + clean, by="task", **{flag: True})
        assert rows == report(plain + clean, by="task", **{flag: True}) != report(clean, by="task", **{flag: True})


def test_the_argument_checks_come_first_and_v1_590_s_after():
    bad = log("input_tokens", None)
    assert refused(report, bad, shadow="yes") == "shadow must be True or False, got 'yes'"
    assert refused(report, bad, sides=1) == "sides must be True or False, got 1"
    over = [BUDGET, attempt("c0", cached_input_tokens=99), attempt("c1")]
    assert refused(report, over, cache=True).startswith("call_id 'c0': cached_input_tokens must be an integer from 0 to")
    over[2]["input_tokens"] = None
    assert refused(report, over, cache=True) == message(2, "c1", "input_tokens", None)


# --- opportunities ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", REFUSED, ids=repr)
@pytest.mark.parametrize("key", KEYS)
def test_opportunities_names_the_place_in_the_records_it_is_given(key, value):
    # all 13 refused values from v1.935 (row REC4, review iter-873 nit 1), as 8.3 v1.934's Tests item says; 8
    # until then
    records = [BUDGET, attempt("c0", shadow=True)] + log(key, value)[1:]
    assert refused(opportunities, records) == message(3, "c1", key, value)


def test_opportunities_checks_before_it_reads_a_ts_and_never_checks_a_shadow_record():
    records = [BUDGET, attempt("c0"), attempt("c1", ts="not a time", cost_usd=None)]
    assert refused(opportunities, records) == message(2, "c1", "cost_usd", None)
    clean = [BUDGET, attempt("c0")]
    shadowed = clean + [attempt("c1", shadow=True, cost_usd=None, input_tokens="x")]
    assert opportunities(shadowed) == opportunities(clean)
    assert opportunities(shadowed)[0]["cost_usd"] == 0.01


# --- the records the executor writes ------------------------------------------------------------------------------

def workflow_log(tmp):
    """Row REC15: a two-step `.call_workflow` run (DESIGN 7 v1.732), extract answered on f/small and check on f/large,
    each step's attempt record carrying `basis` "workflow" and the run's tags, read back from its log file."""
    r = Run(tmp / "workflow.jsonl", workflow_router(), dict(SCRIPT))
    run = r.ex.call_workflow(r.ex.router.select_workflow(WF, "cost_effective"), STEP_MESSAGES)
    assert run.routes == PICK and run.error is None
    return r.records


def deadline_log(tmp):
    """Row REC15: a `.call` whose whole-call deadline (DESIGN 7 v1.876) ends before its fallbacks run: x/small fails
    at 5 s, past the 3 s deadline, so neither x/mid nor x/big starts, and the call writes x/small's attempt record,
    `final` false, then its deadline record (8.1 v1.878), read back from its log file."""
    clock, ids, path = Clock(), itertools.count(), tmp / "deadline.jsonl"
    ex = Executor(router(), FakeProvider({"x/small": _slow(clock, 5.0, outage), "x/mid": ok, "x/big": ok}),
                  monitor=Monitor(path), clock=clock, now=lambda: RECORD_TS, id_factory=lambda: f"call-{next(ids)}")
    with pytest.raises(AllModelsFailed) as raised:
        ex.call("t", CALL_MESSAGES, deadline_s=3.0)
    assert raised.value.deadline_cut == ("x/mid", "x/big")
    return load_records(path)


@pytest.fixture(scope="module")
def written(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("record-values")
    out = scenarios(tmp)
    out["pair log"] = pair_log()[0]
    out["hand-off with a harness"] = handoff_log()
    out["workflow run"] = workflow_log(tmp)   # row REC15
    out["deadline cut"] = deadline_log(tmp)   # row REC15
    return out


def test_the_executor_s_records_all_pass(written):
    # "workflow run" and "deadline cut" from row REC15 (SCOUT iter 880)
    assert {"plain", "fallback", "cascade", "procedure", "procedure that raised", "pair", "delegated", "shadowed",
            "warn budget", "pair log", "hand-off with a harness", "workflow run", "deadline cut"} <= set(written)
    checked = 0
    for name, records in written.items():
        attempts = [rec for rec in records if not any(
            k in rec for k in ("budget_event", "advised_mode", "anomaly", "throttle_event", "deadline_event"))]
        for shadow in (False, True):
            assert len(report(records, shadow=shadow)) == len({rec["model"] for rec in attempts}), name
        opportunities(records)
        for rec in attempts:
            for key in KEYS:
                value = rec[key]
                assert not isinstance(value, bool) and value >= 0, (name, key, value)
                # each cost's and latency's type too from v1.935 (row REC4, review iter-873 nit 3)
                assert (type(value) is int if key in COUNTS else
                        type(value) in (int, float) and math.isfinite(value)), (name, key, value)
                checked += 1
    assert checked >= 5 * 40


def test_the_workflow_run_and_the_deadline_cut_hold_the_records_they_are_read_for(written):
    # row REC15: each kind is in the round trip above only while its log holds the records it was added for
    run = written["workflow run"]
    assert [(r["call_id"], r["task"], r["model"], r["basis"], r["final"], r["outcome"]) for r in run] == [
        ("call-1", "extract", "f/small", "workflow", True, "ok"),
        ("call-2", "check", "f/large", "workflow", True, "ok")]
    assert all(r["tags"] == {"workflow": "intake", "workflow_run": "call-0"} for r in run)
    cut = written["deadline cut"]
    assert [(r["call_id"], r.get("model"), r.get("outcome") or r.get("deadline_event"), r.get("final"))
            for r in cut] == [("call-0", "x/small", "error", False), ("call-0", None, "cut", None)]
    assert (cut[1]["deadline_s"], cut[1]["elapsed_s"], cut[1]["deadline_cut"]) == (3.0, 5.0, ["x/mid", "x/big"])
    # each attempt record of both holds 8.1's keys in its order with its types (tests/test_record_keys.py)
    assert [problems(r) for r in run + cut[:1]] == [[], [], []]
    # the cut call wrote no final record, so `report` counts its attempt and no call
    [row] = report(cut)
    assert (row["group"], row["attempts"], row["errors"], row["calls"]) == ("x/small", 1, 1, 0)


# --- the CLI ------------------------------------------------------------------------------------------------------

def test_model_routing_report_prints_the_message(tmp_path):
    path = tmp_path / "calls.jsonl"
    path.write_text(json.dumps(attempt("c1", input_tokens=None)) + "\n", encoding="utf-8")
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(["report", "--log", str(path)])
        except SystemExit as exc:
            code = exc.code
    # from v1.939 (row REC3) the line names the log file and line first (DESIGN 10 v1.939)
    assert (code, out.getvalue(), err.getvalue()) == (
        2, "", f"error: {path}:1: record 0 (call_id 'c1'): input_tokens must be an int >= 0, got None\n")


# --- the documents ------------------------------------------------------------------------------------------------

def test_the_docstrings_name_v1_934():
    doc = " ".join(report.__doc__.split())
    assert doc.count(
        "From v1.934 (DESIGN 8.3, row REC1) each attempt record, routed or shadow, is checked before any row is built: "
        "of ``latency_ms``, ``input_tokens``, ``output_tokens``, ``cost_usd`` and ``routing_cost_usd``, each it holds "
        "is an ``int`` that is not a ``bool``, at least 0 (the two token counts), or a finite number that is not a "
        "``bool``, at least 0 (the other three), or ``ValueError`` names the first record that holds another value "
        "by its place in ``records`` from 0, every record counted, its ``call_id``, the key and the value. A key it "
        "lacks reads as 0.") == 1
    doc = " ".join(opportunities.__doc__.split())
    assert doc.count(
        "From v1.934 each routed record is checked as ``report`` checks it (DESIGN 8.3 v1.934), named by its place in "
        "``records``, before any ``ts`` is read.") == 1


def _eight3():
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index("### 8.3 "):design.index("## 9. ")]


def test_design_8_3_states_v1_934():
    # named test_design_8_3_states_v1_934_last until v1.935 (row REC4), whose item follows it
    lines = _eight3().split("\n")
    lead = ("- v1.934 `report(records, by=\"model\", audits=None, cache=False, shadow=False, anomalies=False, "
            "registry=None, rate_limited=False, deadline_cut=False, sides=False)` (row REC1, the SCOUT iter 870 "
            "probe, 8.1 and 8.3 v1.598): an attempt record whose token, cost or latency key holds a value the "
            "executor never writes raises `ValueError` naming the record")
    [mine] = [line for line in lines if line.startswith(lead)]
    at = lines.index(mine)
    assert lines[at - 1] == ("  - Not in this version: v1.729's and v1.925's items stand. `model_routing.__all__` is "
                             "unchanged.")   # v1.930's last sub-bullet
    subs = lines[at + 1:at + 8]
    assert [line.split(":", 1)[0].split(" (")[0] for line in subs] == [
        "  - Checked", "  - Refused", "  - Why a refusal and not a skip", "  - `opportunities`", "  - Unchanged",
        "  - Tests", "  - Not in this version"]
    assert lines[at + 8].startswith("- v1.935 `report` and `opportunities` (row REC4")   # from v1.935 its item follows
    text = "\n".join([mine] + subs)
    for kept in ("A log whose attempt records hold no such value reports as at v1.933, key for key.",
                 "`latency_ms`, `input_tokens`, `output_tokens`, `cost_usd` and `routing_cost_usd`, in that order",
                 "`input_tokens` and `output_tokens` each an `int` that is not a `bool`, at least 0, and the other "
                 "three each an `int` or `float` that is not a `bool`, finite and at least 0",
                 "A key the record lacks still reads as 0.",
                 "`record <place> (call_id <call_id>): <key> must be an int >= 0, got <value>`",
                 "`record <place> (call_id <call_id>): <key> must be a finite number >= 0, got <value>`",
                 "`<place>` the record's place in `records` from 0, every record counted",
                 "after every argument check and before any row is built",
                 "runs the same check on each of them before it reads any `ts`, at the record's place in the records "
                 "it is given",
                 "(tests/test_report_record_values.py)",
                 "`budget_report` reading the rule, and whether `audited_results` keeps its own (row REC2)",
                 "the CLI naming the log file and line of the record (row REC3)",
                 "`model_routing.__all__` is unchanged."):
        assert text.count(kept) == 1, kept
    for line in [mine] + subs:
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000 and not any(d in line for d in NO_DASH)


def test_v1_569_s_null_count_sentence_is_restated():
    eight3 = _eight3()
    assert eight3.count(
        "(a `null` count raised `TypeError` in the attempt sums, as in v1.568, until v1.934, from which every attempt "
        "record's `null` count raises `ValueError` naming the record, 8.3 v1.934; restated at v1.934, row REC1)") == 1
    assert "(a `null` count raises `TypeError` in the attempt sums, as in v1.568)" not in eight3


def test_the_changelog_holds_v1_934_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_934_and_its_clause_ends_the_status_line until v1.939 (row REC3), whose
    # clause pushed it off
    # named test_the_changelog_holds_v1_934_and_its_clause_comes_second_in_the_status_line until v1.938 (row
    # REC2), whose clause pushed v1.933's off
    # named test_the_changelog_ends_with_v1_934_and_the_status_line_leads_with_it until v1.935 (row REC4), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-269]
    assert last == (
        "- v1.934 (2026-12-13): spec, code and tests (8.3, row REC1, the SCOUT iter 870 probe). `report` refuses an "
        "attempt record whose `latency_ms`, `input_tokens`, `output_tokens`, `cost_usd` or `routing_cost_usd` holds a "
        "value the executor never writes, raising `ValueError` with its place, `call_id`, key and value, where it "
        "raised a bare `TypeError` or `ValueError` or summed the value; `opportunities` names the place in the "
        "records it is given. A log with no such value reports as before, and so do every README transcript and "
        "evidence file.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.934 ") for line in changelog) == 1
    assert changelog[-270].startswith("- v1.933 (2026-12-13): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.935 (row REC4)
    assert "; v1.934, " not in status and "(row REC1)" not in status  # from v1.939 (row REC3)
    assert "; v1.933, " not in status and "(row DOC100)" not in status  # from v1.938 (row REC2)
    assert "; v1.930, " not in status and "(row PRICE1f)" not in status  # from v1.935 (row REC4)
    # v1.934's clause pushed v1.929's (row DOC98) off; the line's last clause is the one the endswith below names
    assert "; v1.929, " not in status and "(row DOC98)" not in status
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
