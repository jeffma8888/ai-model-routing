"""DESIGN 10 v1.939 (row REC3, the SCOUT iter 870 probe): `model-routing report` names the log file and line.

Through v1.938, when `report` or `opportunities` refused an attempt record of the logs (8.3 v1.934), the CLI's one
`error:` line held v1.934's message alone, `record <place> (call_id <call_id>): ...`, whose place counts the records
of every `--log` from 0 in the order given. From v1.939 the line names the record's `<path>:<line number>` first,
as `load_records` names a bad line, and keeps v1.934's message after it byte for byte. Committed ahead of the code
(v1.939 red commit): every test below that expects the prefix, or reads the helper or a docstring, fails on v1.938.
From v1.942 (row REC12) the two place tests run ten option sets, where they ran six, and the helper's branches are
tested directly in tests/test_report_record_place_helper.py.
"""

import contextlib
import io
import json
from pathlib import Path

import pytest

from model_routing import load_logs, report
from model_routing import cli, monitor
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "model_routing" / "data" / "models.json"  # the packaged registry, for --current-prices
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
TS = "2026-12-13T00:00:00Z"
KEYS = ["latency_ms", "input_tokens", "output_tokens", "cost_usd", "routing_cost_usd"]  # 8.1's order
COUNTS = {"input_tokens", "output_tokens"}
BUDGET = {"ts": TS, "call_id": "b0", "task": "t", "budget_event": "warned", "budget": "b", "mode": "warn",
          "spent_usd": 0.5, "limit_usd": 1.0}
BIG = "1" + "0" * 309  # a JSON integer literal of 310 digits, refused for the three that are no count (v1.935)
# (the JSON text of a refused value, the value json.loads reads); NaN and 1e999 are read as nan and inf
REFUSED = [("null", None), ("true", True), ('"12"', "12"), ("-3", -3), ("NaN", float("nan")),
           ("1e999", float("inf")), ("[1]", [1])]


def attempt(call_id, **extra):
    out = {"ts": TS, "call_id": call_id, "task": "t", "flavor": "cost_effective", "model": "a/m", "family": "a",
           "attempt": 0, "final": True, "outcome": "ok", "error": None, "latency_ms": 100.0, "input_tokens": 10,
           "output_tokens": 5, "cost_usd": 0.01, "routing_cost_usd": 0.01}
    out.update(extra)
    return out


def bad_line(call_id, key, text):
    """c<n>'s answer with ``key`` written as the raw JSON ``text``."""
    line = json.dumps(attempt(call_id, **{key: 0}))
    assert line.count(f'"{key}": 0') == 1
    return line.replace(f'"{key}": 0', f'"{key}": {text}')


def two_logs(tmp_path, key=None, text=None, first=False):
    """a.jsonl: a budget record, then c1's answer; b.jsonl: c2's answer, a blank line, then c3's answer. The record
    at ``key`` holding ``text`` is c3, record 3 of the stream at b.jsonl line 3, or with ``first`` c1, record 1 at
    a.jsonl line 2."""
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    c1 = bad_line("c1", key, text) if first and key else json.dumps(attempt("c1"))
    c3 = bad_line("c3", key, text) if key and not first else json.dumps(attempt("c3"))
    a.write_text(json.dumps(BUDGET) + "\n" + c1 + "\n", encoding="utf-8")
    b.write_text(json.dumps(attempt("c2")) + "\n\n" + c3 + "\n", encoding="utf-8")
    return a, b


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def message(place, call_id, key, value):
    kind = "an int >= 0" if key in COUNTS else "a finite number >= 0"
    return f"record {place} (call_id {call_id!r}): {key} must be {kind}, got {value!r}"


CASES = [(key, text, value) for key in KEYS for text, value in REFUSED] + [
    (key, BIG, 10 ** 309) for key in KEYS if key not in COUNTS]
# from v1.942 (row REC12, review iter-878 nit 1) --cache, --anomalies, --sides and --current-prices too
OPTIONS = [[], ["--json"], ["--shadow"], ["--by", "task"], ["--cache"], ["--anomalies"], ["--sides"],
           ["--current-prices", str(REGISTRY)], ["--opportunities"], ["--opportunities", "--json"]]


def option_id(options):
    return " ".join("REGISTRY" if option == str(REGISTRY) else option for option in options)


# --- the record's file and line -----------------------------------------------------------------------------------

@pytest.mark.parametrize("options", OPTIONS, ids=option_id)
@pytest.mark.parametrize("key,text,value", CASES, ids=lambda v: v if isinstance(v, str) and len(v) < 12 else None)
def test_a_record_refused_in_the_second_log_is_named_by_its_file_and_line(tmp_path, key, text, value, options):
    a, b = two_logs(tmp_path, key, text)
    assert json.loads(b.read_text(encoding="utf-8").split("\n")[2])["call_id"] == "c3"  # line 3, after a blank
    code, out, err = run(["report", "--log", str(a), "--log", str(b)] + options)
    assert (code, out) == (2, "")
    assert err == f"error: {b}:3: {message(3, 'c3', key, value)}\n"


@pytest.mark.parametrize("options", OPTIONS, ids=option_id)
@pytest.mark.parametrize("key", KEYS)
def test_a_record_refused_in_the_first_log_is_named_by_its_file_and_line(tmp_path, key, options):
    a, b = two_logs(tmp_path, key, '"12"', first=True)
    code, out, err = run(["report", "--log", str(a), "--log", str(b)] + options)
    assert (code, out, err) == (2, "", f"error: {a}:2: {message(1, 'c1', key, '12')}\n")


def test_one_log_names_its_line_too(tmp_path):
    a, _ = two_logs(tmp_path, "input_tokens", "null", first=True)
    assert run(["report", "--log", str(a)]) == (2, "", f"error: {a}:2: {message(1, 'c1', 'input_tokens', None)}\n")


def test_a_shadow_record_report_refuses_is_named_and_opportunities_passes_it_by(tmp_path):
    a, b = two_logs(tmp_path)
    shadow = bad_line("c9", "cost_usd", '"12"').replace('"final": true', '"final": true, "shadow": true')
    assert json.loads(shadow)["shadow"] is True
    b.write_text(b.read_text(encoding="utf-8") + shadow + "\n", encoding="utf-8")  # line 4, record 4
    for options in ([], ["--shadow"]):
        code, out, err = run(["report", "--log", str(a), "--log", str(b)] + options)
        assert (code, out, err) == (2, "", f"error: {b}:4: {message(4, 'c9', 'cost_usd', '12')}\n")
    assert run(["report", "--log", str(a), "--log", str(b), "--opportunities"])[0] == 0


# --- what keeps its bytes ---------------------------------------------------------------------------------------

def test_logs_report_takes_print_what_report_gives(tmp_path):
    a, b = two_logs(tmp_path)
    code, out, err = run(["report", "--log", str(a), "--log", str(b), "--json"])
    assert (code, err) == (0, "")
    assert out == json.dumps(report(load_logs([str(a), str(b)])), indent=2) + "\n"
    assert run(["report", "--log", str(a), "--log", str(b)])[0] == 0
    assert run(["report", "--log", str(a), "--log", str(b), "--opportunities"])[0] == 0


def test_another_value_error_of_report_keeps_its_bytes(tmp_path):
    a, b = two_logs(tmp_path)
    code, out, err = run(["report", "--log", str(a), "--log", str(b), "--by", "nosuchkey"])
    assert (code, out) == (2, "")
    assert err.startswith("error: unknown report key 'nosuchkey'; use model, ")


def test_a_bad_line_keeps_load_logs_message(tmp_path):
    a, b = two_logs(tmp_path)
    b.write_text(b.read_text(encoding="utf-8") + "not json\n", encoding="utf-8")
    code, out, err = run(["report", "--log", str(a), "--log", str(b)])
    assert (code, out) == (2, "")
    assert err.startswith(f"error: {b}:4: invalid JSON: ")
    assert err.count(f"{b}:4") == 1


def test_a_repeated_record_keeps_load_logs_message(tmp_path):
    a, _ = two_logs(tmp_path)
    code, out, err = run(["report", "--log", str(a), "--log", str(a)])
    assert (code, out) == (2, "")
    assert err == f"error: {a}:1: the same record as {a}:1: a log given twice, or a copy of one, would count it twice\n"


# --- the helper ---------------------------------------------------------------------------------------------------

def test_the_helper_gives_load_logs_records_with_their_file_and_line(tmp_path):
    a, b = two_logs(tmp_path)
    for paths in ([str(a), str(b)], [a, b], (a, b)):
        placed = monitor._placed_logs(paths)
        assert [rec for _, rec in placed] == load_logs(paths)
        assert [where for where, _ in placed] == [f"{a}:1", f"{a}:2", f"{b}:1", f"{b}:3"]
    with pytest.raises(ValueError) as raised:
        monitor._placed_logs([a, a])
    assert str(raised.value).startswith(f"{a}:1: the same record as {a}:1: ")
    with pytest.raises(ValueError):
        monitor._placed_logs([])


def test_the_docstrings_name_v1_939():
    for fn in (monitor._placed_logs, cli._read_logs, cli._at_line):
        doc = " ".join(fn.__doc__.split())
        assert "DESIGN 10 v1.939" in doc and "row REC3" in doc, fn.__name__


# --- the documents ------------------------------------------------------------------------------------------------

def test_design_10_states_v1_939_after_v1_926():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    at = [i for i, line in enumerate(lines) if line.startswith("  - v1.939 the log file and line of a record ")]
    assert len(at) == 1
    at = at[0]
    assert lines[at - 1].startswith("  - v1.926 `report --log PATH --sides` (row DEL1ic, ")
    assert lines[at + 1].startswith("- v1.612 `pairs --log PATH --out FILE")
    ten = lines.index("## 10. CLI (`model-routing`, entry point `model_routing.cli:main(argv=None, *, today=None) "
                      "-> int`)")
    assert ten < at < lines.index("## 11. Demo (`demo.py`)")
    item = lines[at]
    for words in ("(row REC3, the SCOUT iter 870 probe, 8.3 v1.934 and v1.935)",
                  "`error: <path>:<line number>: record <place> (call_id <call_id>): <key> must be an int >= 0, got "
                  "<value>`",
                  "`<path>` the `--log` argument that holds the record, as given",
                  "from 1, blank lines counted, as `load_records` names a bad line (8.2)",
                  "The message after the prefix is v1.934's, byte for byte",
                  "the exit code is still 2, with nothing on stdout",
                  "whose message begins `record <place> (call_id ` gets the file and line of the record at that place",
                  "any other `ValueError` prints as before",
                  "`--delegation` (v1.689), since `delegation_follow` refuses no record by place",
                  "This takes the CLI item of the Not in this version sub-bullets of 8.3 v1.934, v1.935, v1.936 and "
                  "v1.938.",
                  "(tests/test_report_record_place_cli.py)",
                  "Not in this version: 8.3 v1.936's refusal of a token count too large for a float to price under "
                  "`--current-prices`"):
        assert item.count(words) == 1, words
    assert item.isascii() and not any(d in item for d in NO_DASH) and len(item.encode("utf-8")) <= 6_000


def test_the_changelog_holds_v1_939_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_939_and_its_clause_comes_second_in_the_status_line until v1.943 (row
    # REC17), whose clause pushed v1.938's off
    # named test_the_changelog_ends_with_v1_939_and_the_status_line_leads_with_it until v1.940 (row REC7), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]
    assert last.startswith("- v1.939 (2026-12-13): spec, code and tests (10, row REC3, the SCOUT iter 870 probe). ")
    assert "`<path>:<line number>:`, before v1.934's message" in last
    assert last.endswith("The exit code stays 2, a log with no such record prints as before, and so does every "
                         "README transcript.")
    assert last.isascii() and not any(d in last for d in NO_DASH) and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.939 ") for line in changelog) == 1
    assert changelog[-6].startswith("- v1.938 (2026-12-13): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.943, 2026-12-13 (v1.943, ")  # from v1.940 (row REC7)
    assert status.count(
        "(row REC7); v1.939, spec, code and tests: `model-routing report` names the log file and line of an "
        "attempt record `report` or `opportunities` refuses (row REC3); earlier versions are in CHANGELOG.md)") == 1
    assert "; v1.938, " not in status and "(row REC2)" not in status  # from v1.943 (row REC17)
    assert "; v1.935, " not in status and "(row REC4)" not in status  # from v1.940 (row REC7)
    # v1.939's clause pushed v1.934's (row REC1) off; the line's last clause is the one the endswith below names
    assert "; v1.934, " not in status and "(row REC1)" not in status
    assert status.endswith(" (row REC3); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
