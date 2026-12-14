"""DESIGN 8.2 v1.952 (row LOG2, the SCOUT iter 890 probe): a monitor log whose last line is a torn write.

Through v1.951 `load_logs` raised `ValueError` on any line that is no JSON, so a log read while its monitor appended
to it, or left by a process killed in the middle of a write, was refused whole for its last line, and
`model-routing report --log` printed no table. From v1.952 a file's last line that has no line end and is no JSON is
left out as a write in progress, the records before it are returned and a `UserWarning` names it; the CLI commands
that read `--log` print its message as one `warning:` line. Every other bad line, and every read of `load_records`
and `load_audits`, still raises. Committed ahead of the code (v1.952 red commit).

From v1.955 (row LOG2c, review iter-893 should-fix 2 and 3) `pairs`, `drift`, `select --window`, `report
--delegation` and `report --shadow` each run on a cut log against the same log less its cut line, with the exit
code and an output that is not empty asserted: `pairs` on a log with one shadow pair, `drift` on a fixed day.
"""

import contextlib
import inspect
import io
import json
import warnings
from datetime import date
from pathlib import Path

import pytest

import model_routing
from model_routing import (Completion, Executor, FakeProvider, Model, Monitor, Registry, Router, Stats, Task,
                           load_audits, load_logs, load_records, shadow_pairs)
from model_routing import cli
from model_routing.cli import main
from test_delegation_follow import mode

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
TS = "2026-12-13T00:00:00Z"
LEFT_OUT = ": left out a last line with no line end that is no JSON, read as a write in progress: "


def attempt(call_id, **extra):
    out = {"ts": TS, "call_id": call_id, "task": "t", "flavor": "cost_effective", "model": "a/m", "family": "a",
           "attempt": 0, "final": True, "outcome": "ok", "error": None, "latency_ms": 100.0, "input_tokens": 10,
           "output_tokens": 5, "cost_usd": 0.01, "routing_cost_usd": 0.01}
    out.update(extra)
    return out


RECORDS = [attempt("c1"), attempt("c2", model="b/m", family="b"), attempt("c3")]


def json_error(text):
    with pytest.raises(ValueError) as exc:
        json.loads(text)
    return str(exc.value)


def logged(path, records=RECORDS):
    """``records`` written by a ``Monitor`` to ``path``; returns the file's lines, each with its line end."""
    monitor = Monitor(str(path), keep_records=False)
    for rec in records:
        monitor.record(rec)
    return path.read_text(encoding="utf-8").splitlines(keepends=True)


def cut(path, keep=None):
    """``path``'s last line cut to its first half (or its first ``keep`` characters), with no line end; returns the
    cut text."""
    lines = path.read_bytes().decode("utf-8").splitlines(keepends=True)  # each line end as written
    last = lines[-1].rstrip("\r\n")
    part = last[:len(last) // 2 if keep is None else keep]
    path.write_text("".join(lines[:-1]) + part, encoding="utf-8", newline="")
    return part


def read(paths):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        records = load_logs([str(p) for p in paths])
    return records, [(w.category, str(w.message)) for w in caught]


def test_a_cut_last_line_is_left_out_and_named(tmp_path):
    log = tmp_path / "calls.jsonl"
    logged(log)
    part = cut(log)
    records, caught = read([log])
    assert records == RECORDS[:2]
    assert caught == [(UserWarning, f"{log}:3{LEFT_OUT}{json_error(part)}")]


def test_crlf_line_ends_name_the_same_line(tmp_path):
    log = tmp_path / "calls.jsonl"
    log.write_text("".join(json.dumps(r) + "\r\n" for r in RECORDS), encoding="utf-8", newline="")
    part = cut(log, keep=40)
    assert log.read_bytes().count(b"\r\n") == 2 and not log.read_bytes().endswith(b"\n")
    records, caught = read([log])
    assert records == RECORDS[:2]
    assert caught == [(UserWarning, f"{log}:3{LEFT_OUT}{json_error(part)}")]


def test_a_file_whose_only_line_is_cut_reads_as_no_record(tmp_path):
    log = tmp_path / "calls.jsonl"
    logged(log, RECORDS[:1])
    part = cut(log, keep=1)
    assert part == "{"
    records, caught = read([log])
    assert records == []
    assert caught == [(UserWarning, f"{log}:1{LEFT_OUT}{json_error(part)}")]


@pytest.mark.parametrize("ends", ["\n", "\r\n"])
def test_a_cut_middle_line_is_still_refused_by_its_number(tmp_path, ends):
    log = tmp_path / "calls.jsonl"
    lines = [json.dumps(r) for r in RECORDS]
    lines[1] = lines[1][:30]
    log.write_text(ends.join(lines) + ends, encoding="utf-8", newline="")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match=f"^{log}:2: invalid JSON: "):
            load_logs([str(log)])


def test_a_cut_last_line_with_a_line_end_is_still_refused(tmp_path):
    log = tmp_path / "calls.jsonl"
    log.write_text("".join(json.dumps(r) + "\n" for r in RECORDS[:2]) + json.dumps(RECORDS[2])[:30] + "\n",
                   encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match=f"^{log}:3: invalid JSON: "):
            load_logs([str(log)])


@pytest.mark.parametrize("last", ["[1]", "12", '"x"', "null"])
def test_a_last_line_that_is_json_but_no_object_is_still_refused(tmp_path, last):
    log = tmp_path / "calls.jsonl"
    log.write_text(json.dumps(RECORDS[0]) + "\n" + last, encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match=f"^{log}:2: expected a JSON object, got "):
            load_logs([str(log)])


@pytest.mark.parametrize("tail", ["", "   ", "\n", "\n\n"])
def test_a_whole_last_line_with_or_without_a_line_end_is_read(tmp_path, tail):
    log = tmp_path / "calls.jsonl"
    log.write_text("\n".join(json.dumps(r) for r in RECORDS) + tail, encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert load_logs([str(log)]) == RECORDS == load_records(str(log))


def test_a_cut_line_ending_the_first_of_two_files_is_left_out_and_the_next_file_read(tmp_path):
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    logged(a, RECORDS[:2])
    part = cut(a)
    logged(b, RECORDS[2:])
    records, caught = read([a, b])
    assert records == [RECORDS[0], RECORDS[2]]
    assert caught == [(UserWarning, f"{a}:2{LEFT_OUT}{json_error(part)}")]


def test_two_cut_files_give_two_warnings_in_file_order(tmp_path):
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    logged(a, RECORDS[:2])
    logged(b, RECORDS[2:])
    part_a, part_b = cut(a), cut(b)
    records, caught = read([a, b])
    assert records == [RECORDS[0]]
    assert caught == [(UserWarning, f"{a}:2{LEFT_OUT}{json_error(part_a)}"),
                      (UserWarning, f"{b}:1{LEFT_OUT}{json_error(part_b)}")]


def test_load_records_and_load_audits_still_refuse_a_cut_last_line(tmp_path):
    log = tmp_path / "calls.jsonl"
    logged(log)
    cut(log)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match=f"^{log}:3: invalid JSON: "):
            load_records(str(log))
    audits = tmp_path / "audits.jsonl"
    audits.write_text('{"call_id": "c1", "correct": true}\n{"call_id": "c2", "corr', encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match=f"^{audits}:2: invalid JSON: "):
            load_audits(str(audits))


def run(argv, today=None):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in argv], today=today)
    return code, out.getvalue(), err.getvalue()


def torn_and_trimmed(tmp_path):
    """calls.jsonl: the three records with the last line cut; trimmed.jsonl: the first two, whole. Returns both
    paths and the warning line the CLI prints for the cut one."""
    torn, trimmed = tmp_path / "calls.jsonl", tmp_path / "trimmed.jsonl"
    logged(torn)
    part = cut(torn)
    logged(trimmed, RECORDS[:2])
    return torn, trimmed, f"warning: {torn}:3{LEFT_OUT}{json_error(part)}\n"


@pytest.mark.parametrize("extra", [[], ["--json"], ["--opportunities"], ["--by", "task"]])
def test_report_prints_the_warning_then_the_records_before_the_cut_line(tmp_path, extra):
    torn, trimmed, warning = torn_and_trimmed(tmp_path)
    want = run(["report", "--log", trimmed] + extra)
    got = run(["report", "--log", torn] + extra)
    assert want[0] == 0 and got[0] == want[0]
    assert got[1] == want[1] and want[1] != ""
    assert got[2] == warning + want[2]


def test_report_names_a_cut_line_of_the_first_of_two_logs(tmp_path):
    torn, trimmed, warning = torn_and_trimmed(tmp_path)
    rest = tmp_path / "rest.jsonl"
    logged(rest, [attempt("c9")])
    want = run(["report", "--log", trimmed, "--log", rest, "--json"])
    got = run(["report", "--log", torn, "--log", rest, "--json"])
    assert (got[0], got[1]) == (want[0], want[1]) == (0, want[1])
    assert got[2] == warning + want[2]


# --- v1.955 (row LOG2c): each command on a cut log against the same log less its cut line --------------------

TODAY = date(2026, 12, 14)   # drift and select --window run on this day, so their window never moves
OLD_TS = "2026-10-01T00:00:00Z"   # before the 30-day window that ends on TODAY
JUDGE, CHEAP, BEST = "judge", "fiction/cheap", "fiction/best"


def shadowed(path, tail=()):
    """One ``Executor`` call of task judge whose shadow call ran (7 v1.607), written by a ``Monitor`` to ``path``,
    then ``tail``'s records by the same monitor."""
    task = Task(JUDGE, bar=0.7, min_samples=10, shadow_rate=1.0)
    stats = Stats()
    stats.add(JUDGE, CHEAP, 90, 100)
    stats.add(JUDGE, BEST, 100, 100)
    registry = Registry([Model(CHEAP, "small", 1.0, 2.0, 8000), Model(BEST, "large", 10.0, 20.0, 8000)])
    monitor = Monitor(str(path), keep_records=False)
    ids, ticks = iter(f"call-{i}" for i in range(10)), iter(float(i) for i in range(100))
    script = {CHEAP: lambda messages: Completion("cheap", 1000, 200),
              BEST: lambda messages: Completion("best", 1000, 200)}
    executor = Executor(Router(registry, {JUDGE: task}, stats), FakeProvider(script), monitor=monitor,
                        clock=lambda: next(ticks), now=lambda: TS, id_factory=lambda: next(ids), random=lambda: 0.0)
    executor.call(JUDGE, [{"role": "user", "content": "judge"}])
    for rec in tail:
        monitor.record(rec)


def audited(path, tail=()):
    """One call of route a/m before the window and four in it, then ``tail``'s records."""
    logged(path, [attempt("c0", ts=OLD_TS)] + [attempt(f"c{k}") for k in range(1, 5)] + list(tail))


def modes(path, tail=()):
    """Three mode records (8.1 v1.687) of task t under parent x/big, then ``tail``'s records."""
    logged(path, [mode(1, "delegate", "delegate", 900), mode(2, "delegate", "inline", 500),
                  mode(3, "inline", "inline", 100)] + list(tail))


def cut_log(tmp_path, write):
    """``write`` run on calls.jsonl with one more record, whose line is then cut, and on trimmed.jsonl without it;
    returns both paths and the warning line the CLI prints for the cut one."""
    torn, trimmed = tmp_path / "calls.jsonl", tmp_path / "trimmed.jsonl"
    write(torn, [attempt("c9")])
    part = cut(torn)
    write(trimmed)
    whole = trimmed.read_text(encoding="utf-8")
    assert torn.read_text(encoding="utf-8") == whole + part and whole.endswith("}\n")
    return torn, trimmed, f"warning: {torn}:{whole.count(chr(10)) + 1}{LEFT_OUT}{json_error(part)}\n"


def same_run(argv, torn, trimmed, warning, today=None):
    """``argv`` with ``LOG`` read as ``trimmed`` and as ``torn``: both exit 0 with the same stdout, not empty, and
    the cut log's stderr is the warning line before the other's. Returns the trimmed log's stdout."""
    want = run([trimmed if a == "LOG" else a for a in argv], today)
    got = run([torn if a == "LOG" else a for a in argv], today)
    assert want[0] == 0 and want[1] != ""
    assert got == (0, want[1], warning + want[2])
    return want[1]


def test_pairs_prints_the_warning_then_writes_the_pair_before_the_cut_line(tmp_path):
    # named test_pairs_prints_the_warning_then_runs_on_the_records_before_the_cut_line until v1.955 (row LOG2c)
    torn, trimmed, warning = cut_log(tmp_path, shadowed)
    one, two = tmp_path / "one.jsonl", tmp_path / "two.jsonl"
    want = run(["pairs", "--log", trimmed, "--out", one])
    got = run(["pairs", "--log", torn, "--out", two])
    assert want[0] == 0 and got[0] == 0
    assert want[1] == f"wrote 1 pairs to {one}: 0 with both sides labelled\n"
    assert got[1] == want[1].replace(str(one), str(two))
    assert got[2] == warning + want[2]
    pairs = shadow_pairs(load_records(str(trimmed)))
    assert len(pairs) == 1
    assert one.read_bytes() == two.read_bytes() == (json.dumps(pairs[0]) + "\n").encode("utf-8")


def test_drift_prints_the_warning_then_reads_the_records_before_the_cut_line_on_a_fixed_day(tmp_path):
    # named test_drift_prints_the_warning_then_runs_on_the_records_before_the_cut_line until v1.955 (row LOG2c)
    torn, trimmed, warning = cut_log(tmp_path, audited)
    tasks, audits = tmp_path / "tasks.json", tmp_path / "audits.jsonl"
    tasks.write_text(json.dumps({"tasks": [{"name": "t", "bar": 0.8, "min_samples": 1, "expected_input_tokens": 10,
                                            "expected_output_tokens": 5}]}), encoding="utf-8")
    audits.write_text("".join(json.dumps({"call_id": f"c{k}", "correct": True}) + "\n" for k in range(5)),
                      encoding="utf-8")
    argv = ["drift", "--log", "LOG", "--audits", audits, "--tasks", tasks]
    text = same_run(argv, torn, trimmed, warning, TODAY)
    data = json.loads(same_run(argv + ["--json"], torn, trimmed, warning, TODAY))
    assert (data["since"], data["until"]) == ("2026-11-15T00:00:00+00:00", "2026-12-15T00:00:00+00:00")
    assert [(r["task"], r["route"], r["all_time_successes"], r["all_time_trials"], r["window_successes"],
             r["window_trials"]) for r in data["rows"]] == [("t", "a/m", 5, 5, 4, 4)]
    assert " 5/5 " in text and " 4/4 " in text


def test_select_window_prints_the_warning_then_routes_on_the_records_before_the_cut_line(tmp_path):
    torn, trimmed, warning = cut_log(tmp_path, audited)
    registry, tasks, audits = tmp_path / "models.json", tmp_path / "tasks.json", tmp_path / "audits.jsonl"
    registry.write_text(json.dumps({"models": [{"id": "a/m", "family": "a", "price_in": 1.0, "price_out": 2.0,
                                                "context_window": 100_000}]}), encoding="utf-8")
    tasks.write_text(json.dumps({"tasks": [{"name": "t", "bar": 0.5, "min_samples": 1, "expected_input_tokens": 10,
                                            "expected_output_tokens": 5}]}), encoding="utf-8")
    audits.write_text("".join(json.dumps({"call_id": f"c{k}", "correct": True}) + "\n" for k in range(5)),
                      encoding="utf-8")
    argv = ["select", "t", "--registry", registry, "--tasks", tasks, "--window", "30d", "--log", "LOG",
            "--audits", audits]
    text = same_run(argv, torn, trimmed, warning, TODAY)
    assert "primary:   a/m\n" in text and "below_bar: false\n" in text
    data = json.loads(same_run(argv + ["--json"], torn, trimmed, warning, TODAY))
    assert data["primary"] == "a/m" and data["below_bar"] is False


def test_report_delegation_prints_the_warning_then_the_rows_of_the_mode_records_before_the_cut_line(tmp_path):
    torn, trimmed, warning = cut_log(tmp_path, modes)
    text = same_run(["report", "--log", "LOG", "--delegation"], torn, trimmed, warning)
    assert text.startswith("task ")
    rows = json.loads(same_run(["report", "--log", "LOG", "--delegation", "--json"], torn, trimmed, warning))
    assert [(r["task"], r["parent"], r["records"], r["delegate_advised"], r["delegate_followed"],
             r["inline_advised"], r["inline_followed"]) for r in rows] == [("t", "x/big", 3, 2, 1, 1, 1)]


def test_report_shadow_prints_the_warning_then_counts_the_shadow_call_before_the_cut_line(tmp_path):
    torn, trimmed, warning = cut_log(tmp_path, shadowed)
    text = same_run(["report", "--log", "LOG", "--shadow"], torn, trimmed, warning)
    assert "shadow_calls" in text.split("\n", 1)[0]
    rows = json.loads(same_run(["report", "--log", "LOG", "--shadow", "--json"], torn, trimmed, warning))
    assert sum(r["shadow_calls"] for r in rows) == 1 and sum(r["calls"] for r in rows) == 1


def test_every_cli_read_of_log_goes_through_the_reader_that_warns():
    source = inspect.getsource(cli)
    assert "load_logs(" not in source.replace("from .monitor import", "")
    for name in ("_cmd_report", "_report_opportunities", "_report_delegation", "_cmd_pairs", "_cmd_drift",
                 "_window_stats"):
        assert "_read_logs(args.log)" in inspect.getsource(getattr(cli, name)), name


def test_load_logs_keeps_its_signature_and_the_package_exports_no_new_name():
    assert list(inspect.signature(load_logs).parameters) == ["paths"]
    assert not {"CutLineWarning", "load_live_logs"} & set(model_routing.__all__)


def section_82():
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index("\n### 8.2 ")
    return design[start:design.index("\n### 8.3 ", start)]


def test_design_8_2_states_v1_952():
    eight2 = section_82()
    lines = eight2.split("\n")
    head = [i for i, line in enumerate(lines) if line.startswith("- v1.952 a torn last line (row LOG2; ")]
    assert len(head) == 1
    subs = []
    for line in lines[head[0] + 1:]:
        if not line.startswith("  - "):
            break
        subs.append(line[4:].split(":", 1)[0])
    assert subs == ["Read", "Files", "Unchanged", "CLI", "Stated limits", "Tests (tests/test_monitor_torn_line.py)",
                    "Not in this version"]
    assert lines[head[0] - 1] == ("  - Not in this version: a README sentence on the count (row LOG3b, which v1.953 "
                                  "adds, 5.2).")  # from v1.953 (row LOG3b)
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    assert "`<path>:<line number>" + LEFT_OUT + "<the JSON error>`" in body
    for word in ("`UserWarning`", "`load_records` and `load_audits` keep v1.951's rules", "`warning: <message>`",
                 "`pairs`, `drift` and `select --window`"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH)


V1_952_LINE = (
    "- v1.952 (2026-12-13): spec, code and tests (8.2, row LOG2). `load_logs` reads a file's last line that has no "
    "line end and is no JSON as a write in progress, or one a crash cut: it is left out and named in a "
    "`UserWarning`, in every file given, where it raised `ValueError` and refused the whole log; `model-routing "
    "report`, `pairs`, `drift` and `select --window` print it as one `warning:` line, and every other bad line, and "
    "every read of `load_records` and `load_audits`, still raises. No README transcript or evidence file changes.")
CLAUSE_V1_952 = (
    "v1.952, spec, code and tests: `load_logs` leaves out a file's last line that has no line end and is no JSON, a "
    "write in progress or one a crash cut, and names it in a warning, where it refused the whole log, and the CLI "
    "commands that read `--log` print that warning (row LOG2)")


def test_the_changelog_holds_v1_952_and_its_clause_ends_the_status_line():
    # named test_the_changelog_ends_with_v1_952_and_the_status_line_leads_with_it until v1.953 (row LOG3b),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_952_and_its_clause_comes_second_in_the_status_line until v1.956 (row LOG2b),
    # whose clause pushed v1.951's off, so v1.952's is the line's last
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-5] == V1_952_LINE
    assert changelog[-6].startswith("- v1.951 (2026-12-13): ")
    assert sum(line.startswith("- v1.952 ") for line in changelog) == 1
    assert V1_952_LINE.isascii() and not any(d in V1_952_LINE for d in NO_DASH)
    assert len(V1_952_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.956, 2026-12-14 (v1.956, ")  # from v1.953 (row LOG3b)
    assert status.count("(row LOG3b); " + CLAUSE_V1_952 + "; earlier versions are in CHANGELOG.md)") == 1  # from v1.956 (row LOG2b)
    assert "; v1.951, " not in status and "(row LOG3)" not in status  # from v1.956 (row LOG2b)
    assert "; v1.947, " not in status and "(row REC21)" not in status  # v1.952's clause pushed v1.947's off
    assert status.endswith(" (row LOG2); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()



def test_design_8_2_ends_with_v1_955():
    lines = section_82().split("\n")
    head = [i for i, line in enumerate(lines) if line.startswith("- v1.955 docs and tests (row LOG2c, ")]
    assert len(head) == 1
    subs = []
    for line in lines[head[0] + 1:]:
        if not line.startswith("  - "):
            break
        subs.append(line[4:].split(":", 1)[0])
    assert subs == ["Runs", "Pairs", "Drift", "Three more commands", "Restated in place",
                    "Tests (tests/test_monitor_torn_line.py)", "Not in this version"]
    # restated at v1.956 (row LOG2b), which names `load_logs([path])` in README (5.2 v1.956)
    assert lines[head[0] - 1] == ("  - Not in this version: README names neither the mark nor v1.952's rule; from "
                                  "v1.956 it names `load_logs([path])` as the reader of a log a live monitor "
                                  "writes (row LOG2b, 5.2).")
    assert lines[head[0] + len(subs) + 1] == ""
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("review iter-893 should-fix 2 and 3", "both of its runs wrote no pair", "from 2027-01-12",
                 "both `pairs` runs write one pair", "on a fixed day, 2026-12-14", "all-time columns read 5/5",
                 "its window's 4/4", "`select --window 30d`", "`report --delegation` on mode records",
                 "`report --shadow` on the `Executor`'s log", "marked restated at v1.955, row LOG2c",
                 "`model_routing.__all__` is unchanged"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH)


def test_v1_952_s_tests_bullet_is_restated_at_v1_955():
    lines = section_82().split("\n")
    assert lines.count(V1_952_TESTS) == 1
    head = lines.index(next(line for line in lines if line.startswith("- v1.952 a torn last line (row LOG2; ")))
    assert lines.index(V1_952_TESTS) == head + 6
    assert sum("restated at v1.955, row LOG2c" in line for line in lines) == 2  # the bullet and v1.955's pointer
    for name in ("test_pairs_prints_the_warning_then_writes_the_pair_before_the_cut_line",
                 "test_drift_prints_the_warning_then_reads_the_records_before_the_cut_line_on_a_fixed_day",
                 "test_select_window_prints_the_warning_then_routes_on_the_records_before_the_cut_line",
                 "test_report_delegation_prints_the_warning_then_the_rows_of_the_mode_records_before_the_cut_line",
                 "test_report_shadow_prints_the_warning_then_counts_the_shadow_call_before_the_cut_line"):
        assert callable(globals()[name]), name


V1_952_TESTS = (
    "  - Tests (tests/test_monitor_torn_line.py): a monitor's log with its last line cut (left out, the "
    "records before it returned, one warning naming its line), with CRLF line ends too; a file whose only line "
    "is cut; a cut middle line and a cut line with a line end (refused, the line named); a last line that is "
    "JSON but no object (refused); a whole last line with no line end (read, no warning); two files with a cut "
    "line ending the first; `load_records` and `load_audits` on a cut line (refused); `report` in three modes, "
    "`pairs` on a log with one shadow pair, `drift` on a fixed day, and `select --window`, `report "
    "--delegation` and `report --shadow`, each on a cut log against the log less its cut line (the warning "
    "line, then the same exit code 0 and the same output, not empty); and the spec lines (restated at v1.955, "
    "row LOG2c, where `pairs` and `drift` ran on a log with no shadow pair and on no fixed day, and the other "
    "three commands were not run).")
V1_955_LINE = (
    "- v1.955 (2026-12-14): docs and tests (8.2, row LOG2c, review iter-893 should-fix 2 and 3). The torn-log "
    "tests of 8.2 v1.952 run `pairs` on a log with one shadow pair before its cut line and `drift` on a fixed "
    "day with its window and all-time columns not 0, and run `select --window`, `report --delegation` and "
    "`report --shadow` on a cut log, each against the same log less its cut line, with exit 0 and the same "
    "stdout, not empty; v1.952's Tests bullet names them. No package module, README transcript or evidence "
    "file changes.")
CLAUSE_V1_955 = (
    "v1.955, docs and tests: the torn-log tests run `pairs` on a log with a shadow pair and `drift` on a fixed "
    "day, and `select --window`, `report --delegation` and `report --shadow` on a cut log, each against the "
    "log less its cut line, with its exit code and output (row LOG2c)")


def test_the_changelog_holds_v1_955_and_its_clause_comes_second_in_the_status_line():
    # named test_the_changelog_ends_with_v1_955_and_the_status_line_leads_with_it until v1.956 (row LOG2b),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-2] == V1_955_LINE
    assert changelog[-3].startswith("- v1.954 (2026-12-14): ")
    assert sum(line.startswith("- v1.955 ") for line in changelog) == 1
    assert V1_955_LINE.isascii() and not any(d in V1_955_LINE for d in NO_DASH)
    assert len(V1_955_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.956, 2026-12-14 (v1.956, ")  # from v1.956 (row LOG2b)
    assert status.count("(row LOG2b); " + CLAUSE_V1_955 + "; v1.954, spec, code and tests: ") == 1
    assert "; v1.951, " not in status and "(row LOG3)" not in status  # from v1.956 (row LOG2b)
    assert "; v1.950, " not in status and "(row DOC103)" not in status  # v1.955's clause pushed v1.950's off
    assert status.endswith(" (row LOG2); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
