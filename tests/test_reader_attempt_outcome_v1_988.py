"""DESIGN 8.3 v1.988 (row REC14a, v1.987's Not in this version): `drift`, `select --window` and `pairs` on a file
that is no monitor log.

To v1.987 `audited_results` and `shadow_pairs` kept their own reading of a record, so `model-routing drift`, `select
--window` and `pairs` read the demo's outcomes.jsonl, its workflow-runs.jsonl or a line `{}` as a monitor log with
nothing in its window: each output was byte for byte the one the command gives on the demo's own calls.jsonl. From
v1.988 both refuse, by v1.987's rule and message, a record v1.598's filter keeps that holds no `outcome`, and the CLI
names its file and line. Committed ahead of the code (v1.988 red commit).

From v1.989 (row DOC108) v1.989's 8.3 item follows v1.988's and its CHANGELOG line follows v1.988's, its Status clause
leading, so the spec test reads v1.988's item up to the next and the Status test says v1.988's clause comes second.

From v1.991 (row DOC109) the last sentence of v1.988's Rule and the end of its Tests bullet are restated in place
(tests/test_shadow_pairs_no_mapping_docs_v1_991.py pins them); every word the spec test below pins is kept.
"""

import contextlib
import inspect
import io
import json
from datetime import date
from pathlib import Path

import pytest

from model_routing import audited_results, load_records, shadow_pairs
from model_routing import cli, monitor
from model_routing.cli import main
from model_routing.demo import run_demo
from test_report_attempt_outcome_v1_987 import AUDIT_ROW, FOREIGN, IDS, message
from test_report_record_values import BUDGET, attempt

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
TODAY = date(2026, 12, 16)
WIDE = {"since": "2000-01-01T00:00:00+00:00", "until": "2100-01-01T00:00:00+00:00"}
# a pair as the executor logs one: the routed call's final record and its shadow's, both holding outcome
ROUTED = attempt("c0", pair_id="c0")
SHADOW = attempt("s0", pair_id="c0", shadow=True, model="b/m", family="b")


def bare(rec):
    return {k: v for k, v in rec.items() if k != "outcome"}


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=TODAY)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    return out


# --- the library -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rec", FOREIGN, ids=IDS)
@pytest.mark.parametrize("window", [{}, WIDE], ids=["all-time", "window"])
def test_audited_results_refuses_a_record_without_outcome_by_its_place(rec, window):
    with pytest.raises(ValueError) as raised:
        audited_results([BUDGET, rec, attempt("c0")], {"c0": True}, **window)
    assert str(raised.value) == message(1, rec.get("call_id"))


@pytest.mark.parametrize("rec", FOREIGN, ids=IDS)
@pytest.mark.parametrize("labels", [{"checked": True}, {"audits": {"c0": True, "s0": False}}, {}],
                         ids=["checked", "audits", "neither"])
def test_shadow_pairs_refuses_it_too(rec, labels):
    with pytest.raises(ValueError) as raised:
        shadow_pairs([BUDGET, rec, ROUTED, SHADOW], **labels)
    assert str(raised.value) == message(1, rec.get("call_id"))


def test_audited_or_not_the_record_is_refused():
    rec = bare(attempt("c1"))
    for audits in ({"c1": True}, {"c0": True}, {}):
        with pytest.raises(ValueError) as raised:
            audited_results([attempt("c0"), rec], audits)
        assert str(raised.value) == message(1, "c1")


def test_a_routed_or_a_shadow_record_without_outcome_is_refused():
    for records, place, call_id in (([bare(ROUTED), SHADOW], 0, "c0"), ([ROUTED, bare(SHADOW)], 1, "s0")):
        with pytest.raises(ValueError) as raised:
            shadow_pairs(records, checked=True)
        assert str(raised.value) == message(place, call_id)


def test_the_argument_checks_and_the_mapping_check_still_come_first():
    with pytest.raises(ValueError, match="^audits must be a mapping of call ID to true or false"):
        audited_results([{}], "x")
    with pytest.raises(ValueError, match="^since must be None or an ISO 8601 timestamp str"):
        audited_results([{}], {}, since="nope")
    with pytest.raises(ValueError) as raised:   # the bounds' order, the last argument check, before {}'s refusal
        audited_results([{}], {}, since=WIDE["since"], until=WIDE["since"])
    assert str(raised.value) == f"since must be before until, got since={WIDE['since']!r} and until={WIDE['since']!r}"
    with pytest.raises(ValueError) as raised:   # v1.632: a record that is no mapping, 1-based, first
        audited_results([{}, 5], {})
    assert str(raised.value) == "record 2 must be a mapping, got 5"
    with pytest.raises(ValueError, match="^checked must be true or false"):
        shadow_pairs([{}], checked="yes")
    with pytest.raises(ValueError, match="^pass checked=True or audits, not both"):
        shadow_pairs([{}], checked=True, audits={})


@pytest.mark.parametrize("labels", [{"checked": True}, {"audits": {"c0": True}}, {}],
                         ids=["checked", "audits", "neither"])
def test_shadow_pairs_reads_a_record_that_is_no_mapping_alone_as_at_v1_987(labels):
    # the new check passes it by (row REC16), so v1.598's filter meets it as at v1.987: `in` on an int raises
    # (Python 3.14 words it `... is not a container or iterable`), and a str passes the filter but has no `get`
    with pytest.raises(TypeError, match="^argument of type 'int' is not "):
        shadow_pairs([5], **labels)
    with pytest.raises(AttributeError, match="^'str' object has no attribute 'get'$"):
        shadow_pairs(["x"], **labels)


@pytest.mark.parametrize("labels", [{"checked": True}, {"audits": {"c0": True}}, {}],
                         ids=["checked", "audits", "neither"])
def test_shadow_pairs_refuses_a_mapping_without_outcome_beside_a_record_that_is_no_mapping(labels):
    # not as at v1.987, whose filter raised the TypeError on 5 in both lists: the new check runs before the filter,
    # so it reaches {} at place 1 first, and after it {} at place 0 is refused before 5 is read
    for records, place in (([5, {}], 1), ([{}, 5], 0)):
        with pytest.raises(ValueError) as raised:
            shadow_pairs(records, **labels)
        assert str(raised.value) == message(place, None)


def test_the_other_record_kinds_still_pass_by():
    others = [BUDGET, {"advised_mode": "inline", "call_id": "m0", "task": "t"},
              {"anomaly": "cache_miss", "call_id": "a0", "task": "t", "model": "a/m"},
              {"throttle_event": "refused", "call_id": "r0", "task": "t"},
              {"deadline_event": "cut", "call_id": "d0", "task": "t"}]
    assert audited_results(others + [attempt("c0")], {"c0": True}) == audited_results([attempt("c0")], {"c0": True})
    assert shadow_pairs(others + [ROUTED, SHADOW], checked=True) == shadow_pairs([ROUTED, SHADOW], checked=True)


def test_records_that_hold_outcome_read_as_before():
    [row] = audited_results([attempt("c0")], {"c0": True})
    # by hand: the final ok record of an audited call gives one row, labelled by its audit
    assert (row["task"], row["model"], row["item"], row["correct"]) == ("t", "a/m", "c0", True)
    [pair] = shadow_pairs([ROUTED, SHADOW], checked=True)
    # by hand: one shadow record whose pair_id names a final routed record; both ok, so both correct by checked=True
    assert (pair["pair_id"], pair["shadow_route"], pair["shadow_call_id"], pair["routed_correct"],
            pair["shadow_correct"]) == ("c0", "b/m", "s0", True, True)


def test_the_demo_s_log_reads_as_before(demo):
    records = load_records(demo / "calls.jsonl")
    finals = [rec["call_id"] for rec in records if rec.get("final") is True and rec.get("outcome") == "ok"][:3]
    rows = audited_results(records, {call_id: True for call_id in finals})
    assert [row["item"] for row in rows] == finals and all(row["correct"] is True for row in rows)
    assert shadow_pairs(records, checked=True) == []


# --- the CLI ---------------------------------------------------------------------------------------------------------

def _audits(tmp_path):
    path = tmp_path / "audits.jsonl"
    path.write_text(json.dumps(AUDIT_ROW) + "\n" + json.dumps({"call_id": "cost_effective-0002", "correct": False})
                    + "\n", encoding="utf-8")
    return path


COMMANDS = {
    "drift": lambda log, audits, out: ["drift", "--log", log, "--audits", audits],
    "drift-json": lambda log, audits, out: ["drift", "--log", log, "--audits", audits, "--json"],
    "select-window": lambda log, audits, out: ["select", "faithfulness_judge", "--window", "30d", "--log", log,
                                               "--audits", audits],
    "pairs": lambda log, audits, out: ["pairs", "--log", log, "--out", str(out / "pairs.jsonl")],
    "pairs-results": lambda log, audits, out: ["pairs", "--log", log, "--audits", audits, "--out",
                                               str(out / "pairs.jsonl"), "--results", str(out / "results.jsonl")],
}


@pytest.mark.parametrize("which", ["outcomes", "workflow-runs", "audits", "empty"])
@pytest.mark.parametrize("command", list(COMMANDS))
def test_the_cli_names_the_file_and_line_1(demo, tmp_path, which, command):
    audits = _audits(tmp_path)
    if which == "outcomes":
        path, call_id = demo / "outcomes.jsonl", None
    elif which == "workflow-runs":
        path, call_id = demo / "workflow-runs.jsonl", None
    elif which == "audits":
        path, call_id = audits, AUDIT_ROW["call_id"]
    else:
        path, call_id = tmp_path / "empty.jsonl", None
        path.write_text("{}\n", encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    argv = COMMANDS[command](str(path), str(audits), out)
    named = [Path(x) for x in argv if Path(x).parent == out]
    # by hand: pairs names its --out, with --results a second file; drift and select --window name no file to write
    assert len(named) == {"pairs": 1, "pairs-results": 2}.get(command, 0)
    code, stdout, stderr = run(argv)
    assert (code, stdout, stderr) == (2, "", f"error: {path}:1: {message(0, call_id)}\n")
    if named:   # pairs writes neither --out nor --results (10 v1.615)
        assert list(out.iterdir()) == []


def test_drift_refuses_it_with_stats_too(demo, tmp_path):
    audits = _audits(tmp_path)
    path = demo / "outcomes.jsonl"
    code, stdout, stderr = run(["drift", "--log", str(path), "--audits", str(audits), "--stats",
                                str(demo / "stats.json")])
    assert (code, stdout, stderr) == (2, "", f"error: {path}:1: {message(0, None)}\n")


@pytest.mark.parametrize("command", list(COMMANDS))
def test_a_second_log_s_line_is_named(demo, tmp_path, command):
    audits = _audits(tmp_path)
    bad = tmp_path / "bad.jsonl"
    bad.write_text(json.dumps(attempt("x0")) + "\n" + "{}\n", encoding="utf-8")
    calls = demo / "calls.jsonl"
    count = len(load_records(calls))
    out = tmp_path / "out"
    out.mkdir()
    argv = COMMANDS[command](str(calls), str(audits), out)
    at = argv.index("--log") + 2
    argv[at:at] = ["--log", str(bad)]
    assert argv.count("--log") == 2 and argv[at - 1:at + 2] == [str(calls), "--log", str(bad)]
    named = [Path(x) for x in argv if Path(x).parent == out]
    assert len(named) == {"pairs": 1, "pairs-results": 2}.get(command, 0)
    code, stdout, stderr = run(argv)
    # by hand: the demo log's records come first, then bad.jsonl's ok record at place count, its {} at count + 1
    assert (code, stdout, stderr) == (2, "", f"error: {bad}:2: {message(count + 1, None)}\n")
    if named:   # pairs writes neither --out nor --results (10 v1.615)
        assert list(out.iterdir()) == []


# --- the docstrings --------------------------------------------------------------------------------------------------

def test_the_docstrings_name_v1_988():
    for function in (audited_results, shadow_pairs):
        doc = " ".join(function.__doc__.split())
        assert ("From v1.988 (row REC14a) a record v1.598's filter keeps that holds no ``outcome`` is refused at its "
                "place, as ``report`` refuses it from v1.987 (DESIGN 8.3 v1.988).") in doc, function.__name__
    doc = " ".join(monitor._check_attempt.__doc__.split())
    assert "from v1.988 (row REC14a) ``audited_results`` and ``shadow_pairs`` ask it too" in doc
    assert "_check_attempt(place, rec)" in inspect.getsource(monitor._check_summed)   # v1.987's check, moved
    doc = " ".join(cli._at_line.__doc__.split())
    assert ("From v1.988 (row REC14a) ``drift``, ``select --window`` and ``pairs`` put it on a refusal by "
            "``audited_results`` or ``shadow_pairs`` too (DESIGN 8.3 v1.988).") in doc
    for function in (cli._window_stats, cli._cmd_drift, cli._cmd_pairs):
        source = inspect.getsource(function)
        assert source.count("# DESIGN 8.3 v1.988: 10 v1.939's file and line of a refused record") == 1, function
        assert source.count("raise _at_line(exc, wheres) from None") == 1, function


# --- the spec, CHANGELOG and Status lines ----------------------------------------------------------------------------

def section(start, stop):
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index(start):text.index(stop)]


def test_design_8_3_holds_v1_988_after_v1_987():
    # named test_design_8_3_ends_with_v1_988_after_v1_987 until v1.989 (row DOC108), whose item follows it
    lines = section("### 8.3 ", "## 9. ").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.988 a record that is no attempt record, read by `drift`, `select --window` and "
                            "`pairs` (row REC14a, v1.987's Not in this version; 8.3 v1.610, v1.632 and v1.987, 10 "
                            "v1.612, v1.634 and v1.939): ")]
    assert len(head) == 1
    head = head[0]
    stop = next(i for i in range(head + 1, len(lines)) if not lines[i].startswith("  - "))
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:stop]]
    assert subs == ["Rule", "Why refuse", "Where", "CLI", "Unchanged",
                    "Tests (tests/test_reader_attempt_outcome_v1_988.py)", "Not in this version"]
    assert lines[head + 1 + len(subs)].startswith("- v1.989 ")  # from v1.989 (row DOC108), whose item follows it
    assert lines[head - 1].startswith("  - Not in this version: `drift` and `select --window`, which read the same "
                                      "logs through `audited_results` (v1.632)")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    for word in ("At 383fdab, with a two-line audits file (8.2) as `--audits` and today 2026-12-16",
                 "every model at 0/0 `insufficient_samples`, exit 3",
                 "`pairs` wrote 0 pairs, and with `--audits` and `--results` 0 results rows, exit 0",
                 "each output byte for byte the one the command gives on the demo's own calls.jsonl",
                 "`error: call_id 'cost_effective-0001' has no final record, so its audit cannot be joined`",
                 "`record <place> (call_id <call_id>): outcome is missing, so it is no attempt record`",
                 "`error: <path>:<line number>: record <place> (call_id <call_id>): outcome is missing, so it is no "
                 "attempt record`", "`_check_attempt`", "with its 1-based `record <position> must be a mapping`",
                 "(row REC16)", "`pairs` writes neither `--out` nor `--results` (10 v1.615)",
                 "`(records, wheres), audits = _read_logs(args.log), load_audits(args.audits)`",
                 "`model_routing.__all__` is unchanged"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


def test_the_spec_examples_are_what_the_code_gives(demo, tmp_path):
    with pytest.raises(ValueError) as raised:
        audited_results([{}], {})
    assert str(raised.value) == "record 0 (call_id None): outcome is missing, so it is no attempt record"
    calls = [json.loads(x) for x in (demo / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {str(rec.get("ts"))[:10] for rec in calls} == {"2026-01-01"} and not any(rec.get("shadow") for rec in calls)


LINE = (
    "- v1.988 (2026-12-16): spec, code and tests (8.3, row REC14a, v1.987's Not in this version). `audited_results` "
    "and `shadow_pairs` refuse a record kept as an attempt record that holds no `outcome`, by v1.987's message, so "
    "`model-routing drift`, `select --window` and `pairs` on a file that is no monitor log, such as the demo's "
    "outcomes.jsonl, exit 2 naming its file and line where v1.987 read it as a log with nothing in its window. "
    "Every log the executor writes reads as at v1.987, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.988, spec, code and tests: `drift`, `select --window` and `pairs` refuse a record that holds no `outcome`, as "
    "`report` does from v1.987, so a file that is no monitor log, such as the demo's outcomes.jsonl, is refused naming "
    "its file and line, not read as a log with nothing in its window (row REC14a)")


def test_the_changelog_holds_v1_988_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_988_and_the_status_line_leads_with_it until v1.989 (row DOC108),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_988_and_its_clause_comes_second_in_the_status_line until v1.992 (row DOC110),
    # whose clause pushed v1.987's off, so v1.988's was the line's last, and
    # test_the_changelog_holds_v1_988_and_its_clause_ends_the_status_line until v1.993 (row DOC111), whose clause
    # pushed v1.988's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-217] == LINE
    assert changelog[-218].startswith("- v1.987 (2026-12-15): ")
    assert sum(x.startswith("- v1.988 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.988, " not in status and "(row REC14a)" not in status and CLAUSE not in status  # from v1.993
    assert "; v1.983, " not in status and "(row JSON2)" not in status  # v1.988's clause pushed v1.983's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
