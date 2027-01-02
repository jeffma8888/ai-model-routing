"""DESIGN 8.3 v1.987 (row REC14, SCOUT iter 880 probe): a record that is no attempt record.

To v1.986 `report`, `opportunities` and `budget_report` read as an attempt record each record that holds none of the
`budget_event`, `advised_mode`, `anomaly`, `throttle_event` and `deadline_event` keys, so `model-routing report --log`
on the demo's outcomes.jsonl, its workflow-runs.jsonl, an audits file or a line `{}` printed spend rows and exited 0.
From v1.987 such a record holds `outcome`, a key every attempt record holds and no other record the library writes
holds, or the three raise `ValueError` naming its place, and the CLI names its file and line. Committed ahead of the
code (v1.987 red commit).

From v1.988 (row REC14a) v1.988's 8.3 item follows v1.987's and its CHANGELOG line follows v1.987's, its Status clause
leading, so the spec test reads v1.987's item up to the next and the Status test says v1.987's clause comes second.
"""

import contextlib
import io
import json
from pathlib import Path

import pytest

from model_routing import Budget, budget_report, load_records, opportunities, report
from model_routing import monitor
from model_routing.cli import main
from model_routing.demo import run_demo
from test_report_record_values import BUDGET, attempt

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
# one record of each file the probe read (the demo's rows as `run_demo` writes them), and two of no kind
OUTCOMES_ROW = {"task": "demo_faithfulness_judge", "item": "item-000", "model": "demo/atlas-max", "correct": True,
                "cost_usd": 0.02}
RUN_ROW = {"workflow": "demo_review", "routes": [{"step": "demo_extract", "route": "demo/birch-nano"},
                                                {"step": "demo_verify", "route": "demo/birch-nano"}],
           "correct": True, "cost_usd": 0.0004, "item": "doc-01"}
AUDIT_ROW = {"call_id": "cost_effective-0001", "correct": True}
FOREIGN = [OUTCOMES_ROW, RUN_ROW, AUDIT_ROW, {}, {"foo": 1}]
IDS = ["outcomes", "workflow-run", "audit", "empty", "foo"]
TOTAL = (Budget("all", 10.0, "warn"),)


def message(place, call_id):
    return f"record {place} (call_id {call_id!r}): outcome is missing, so it is no attempt record"


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    return out


@pytest.mark.parametrize("rec", FOREIGN, ids=IDS)
@pytest.mark.parametrize("options", [{}, {"shadow": True}, {"rate_limited": True, "by": "task"},
                                     {"deadline_cut": True, "by": "task"}], ids=["plain", "shadow", "rate", "cut"])
def test_report_refuses_a_record_without_outcome_by_its_place(rec, options):
    with pytest.raises(ValueError) as raised:
        report([BUDGET, rec, attempt("c0")], **options)
    assert str(raised.value) == message(1, rec.get("call_id"))


@pytest.mark.parametrize("rec", FOREIGN, ids=IDS)
def test_opportunities_and_budget_report_refuse_it_too(rec):
    for call in (lambda records: opportunities(records), lambda records: budget_report(records, TOTAL)):
        with pytest.raises(ValueError) as raised:
            call([BUDGET, rec, attempt("c0")])
        assert str(raised.value) == message(1, rec.get("call_id"))


def test_a_shadow_record_without_outcome_is_refused_by_report_and_passed_by_by_opportunities():
    shadow = {"ts": attempt("s0")["ts"], "call_id": "s0", "pair_id": "c0", "shadow": True, "model": "a/m",
              "final": True, "cost_usd": 0.01}
    records = [BUDGET, attempt("c0"), shadow]
    for options in ({}, {"shadow": True}):
        with pytest.raises(ValueError) as raised:
            report(records, **options)
        assert str(raised.value) == message(2, "s0")
    assert opportunities(records) == opportunities([BUDGET, attempt("c0")])
    with pytest.raises(ValueError) as raised:
        budget_report(records, TOTAL)
    assert str(raised.value) == message(2, "s0")


def test_outcome_is_named_before_a_refused_attempt_and_cost():
    rec = {"call_id": "c1", "attempt": "x", "cost_usd": "NaN"}
    for call in (report, opportunities, lambda records: budget_report(records, TOTAL)):
        with pytest.raises(ValueError) as raised:
            call([attempt("c0"), rec])
        assert str(raised.value) == message(1, "c1")


def test_the_other_record_kinds_still_pass_by():
    others = [BUDGET, {"advised_mode": "inline", "call_id": "m0", "task": "t"},
              {"anomaly": "cache_miss", "call_id": "a0", "task": "t", "model": "a/m"},
              {"throttle_event": "refused", "call_id": "r0", "task": "t"},
              {"deadline_event": "cut", "call_id": "d0", "task": "t"}]
    assert report(others + [attempt("c0")]) == report([attempt("c0")])
    assert budget_report(others + [attempt("c0")], TOTAL)[0]["spent_usd"] == 0.01


def test_a_record_that_holds_outcome_alone_passes_and_its_row_is_by_hand():
    [row] = report([{"outcome": "ok"}])
    # by hand: one ok attempt in the group of no model, printed "None"; no final key so no call; every summed key 0
    assert {k: row[k] for k in ("group", "attempts", "ok", "errors", "invalid", "calls", "input_tokens",
                                "output_tokens", "cost_usd", "routing_cost_usd")} == {
        "group": "None", "attempts": 1, "ok": 1, "errors": 0, "invalid": 0, "calls": 0, "input_tokens": 0,
        "output_tokens": 0, "cost_usd": 0.0, "routing_cost_usd": 0.0}


def test_every_record_of_the_demo_s_log_holds_outcome_and_reports(demo):
    records = load_records(demo / "calls.jsonl")
    attempts = [rec for rec in records if monitor._logged_call(rec)]
    assert len(attempts) == len(records) > 0 and all("outcome" in rec for rec in attempts)
    rows = report(records)
    assert sum(row["attempts"] for row in rows) == len(records)
    assert budget_report(records, TOTAL)[0]["spent_usd"] > 0


def _audits(tmp_path):
    path = tmp_path / "audits.jsonl"
    path.write_text(json.dumps(AUDIT_ROW) + "\n" + json.dumps({"call_id": "cost_effective-0002", "correct": False})
                    + "\n", encoding="utf-8")
    return path, "cost_effective-0001"


def _one_line(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path, None


@pytest.mark.parametrize("which", ["outcomes", "workflow-runs", "audits", "empty"])
@pytest.mark.parametrize("extra", [[], ["--opportunities"], ["--json"]], ids=["table", "opportunities", "json"])
def test_the_cli_names_the_file_and_line_1(demo, tmp_path, which, extra):
    if which == "outcomes":
        path, call_id = demo / "outcomes.jsonl", None
    elif which == "workflow-runs":
        path, call_id = demo / "workflow-runs.jsonl", None
    elif which == "audits":
        path, call_id = _audits(tmp_path)
    else:
        path, call_id = _one_line(tmp_path, "empty.jsonl", "{}\n")
    code, out, err = run(["report", "--log", str(path)] + extra)
    assert (code, out, err) == (2, "", f"error: {path}:1: {message(0, call_id)}\n")


def test_the_demo_s_rows_are_the_files_the_probe_read(demo):
    assert json.loads((demo / "outcomes.jsonl").read_text(encoding="utf-8").split("\n")[0]) == OUTCOMES_ROW
    assert json.loads((demo / "workflow-runs.jsonl").read_text(encoding="utf-8").split("\n")[0]) == RUN_ROW


def test_the_docstring_names_v1_987():
    doc = " ".join(monitor._check_summed.__doc__.split())
    assert ("From v1.987 (row REC14) a mapping that lacks ``outcome`` is refused first, as no attempt record "
            "(DESIGN 8.3 v1.987); a record that is no mapping is read as before (row REC16).") in doc


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

def section(start, stop):
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index(start):text.index(stop)]


def test_design_8_3_holds_v1_987_after_v1_949():
    # named test_design_8_3_ends_with_v1_987_after_v1_949 until v1.988 (row REC14a), whose item follows it
    lines = section("### 8.3 ", "## 9. ").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.987 a record that is no attempt record (row REC14, SCOUT iter 880 probe; 8.1, 8.3 "
                            "v1.598, v1.934, v1.938 and v1.947, 10 v1.939): ")]
    assert len(head) == 1
    head = head[0]
    stop = next(i for i in range(head + 1, len(lines)) if not lines[i].startswith("  - "))
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:stop]]
    assert subs == ["Rule", "Why `outcome`", "Where", "CLI", "Unchanged",
                    "Tests (tests/test_report_attempt_outcome_v1_987.py)", "Not in this version"]
    assert lines[head + 1 + len(subs)].startswith("- v1.988 ")  # from v1.988 (row REC14a), whose item follows it
    assert lines[head - 1].startswith("  - Not in this version: the two test nits of review iter-888 (row REC24).")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    for word in ("printed four rows of 0 calls and 300 attempts, `demo/atlas-max` at 6.000000 USD",
                 "model None, of 180 attempts and 0.756000 USD", "model None with 2 attempts",
                 "a line `{}` model None with 1 attempt",
                 # review iter-935 must-fix 1: the audits file's first record holds a call_id, so its old error named it
                 "the audits file with `error: call_id 'cost_effective-0001': ts None` in place of `error: call_id "
                 "None: ts None`", "(the audits file's",
                 "`record <place> (call_id <call_id>): outcome is missing, so it is no attempt record`",
                 "`error: <path>:<line number>: record <place> (call_id <call_id>): outcome is missing, so it is no "
                 "attempt record`", "before v1.947's check of `attempt`", "a record that is no mapping",
                 "(row REC16)", "`_check_summed`", "row REC14a", "`model_routing.__all__` is unchanged"):
        assert body.count(word) == (0 if word == "(the audits file's" else 1), word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


def test_the_spec_examples_are_what_the_code_gives(demo):
    with pytest.raises(ValueError) as raised:
        report([{}])
    assert str(raised.value) == "record 0 (call_id None): outcome is missing, so it is no attempt record"
    rows = run(["report", "--log", str(demo / "outcomes.jsonl")])
    assert rows[0] == 2 and rows[2].startswith(f"error: {demo / 'outcomes.jsonl'}:1: record 0 (call_id None): ")


LINE = (
    "- v1.987 (2026-12-15): spec, code and tests (8.3, row REC14, SCOUT iter 880). `report`, `opportunities` and "
    "`budget_report` refuse a record kept as an attempt record that holds no `outcome`, naming its place, so "
    "`model-routing report --log` on a file that is no monitor log, such as the demo's outcomes.jsonl, exits 2 naming "
    "its file and line where v1.986 printed spend rows. Every log the executor writes reports as at v1.986, so no "
    "README transcript or evidence file changes.")
CLAUSE = (
    "v1.987, spec, code and tests: `report`, `opportunities` and `budget_report` refuse a record that holds no "
    "`outcome`, a key every attempt record holds and no other record the library writes holds, so a file that is no "
    "monitor log, such as the demo's outcomes.jsonl, is refused naming its file and line, not reported as spend "
    "(row REC14)")


def test_the_changelog_holds_v1_987_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_987_and_the_status_line_leads_with_it until v1.988 (row REC14a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_987_and_its_clause_comes_second_in_the_status_line until v1.991 (row DOC109),
    # whose clause pushed v1.986's off, so v1.987's was the line's last, and
    # test_the_changelog_holds_v1_987_and_its_clause_ends_the_status_line until v1.992 (row DOC110), whose clause
    # pushed v1.987's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-216] == LINE
    assert changelog[-217].startswith("- v1.986 (2026-12-15): ")
    assert sum(x.startswith("- v1.987 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert "; v1.987, " not in status and "(row REC14)" not in status and CLAUSE not in status  # from v1.992
    assert "; v1.982, " not in status and "(row LOG8a)" not in status  # v1.987's clause pushed v1.982's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
