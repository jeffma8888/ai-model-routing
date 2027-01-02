"""DESIGN 8.2 v1.954 (row LOG4, review iter-893 should-fix 4): a log a crashed monitor cut and a later one appended to.

Through v1.953 a `Monitor` started on the path of a log whose last line a crash cut appended its first record's line
to the cut text, so that line was no JSON and had a line end, and `load_logs` refused the whole log for good. From
v1.954 a monitor that finds its file's last byte is no line end writes the mark, U+0018, and a line end ahead of its
record's line in the same write, and `load_logs` reads a marked line as v1.952 reads a last line with no line end:
left out and named when it is no JSON, a record when it is a JSON object. An unmarked bad line, and every read of
`load_records` and `load_audits`, still raises. Committed ahead of the code (v1.954 red commit).
"""

import contextlib
import inspect
import io
import json
import os
import warnings
from pathlib import Path

import pytest

import model_routing
from model_routing import Monitor, load_audits, load_logs, load_records
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
MARK = "\x18"
TS = "2026-12-14T00:00:00Z"
MARKED = ": left out a cut line a later write ended with the mark, read as a write a crash cut: "
LEFT_OUT = ": left out a last line with no line end that is no JSON, read as a write in progress: "


def attempt(call_id, **extra):
    out = {"ts": TS, "call_id": call_id, "task": "t", "flavor": "cost_effective", "model": "a/m", "family": "a",
           "attempt": 0, "final": True, "outcome": "ok", "error": None, "latency_ms": 100.0, "input_tokens": 10,
           "output_tokens": 5, "cost_usd": 0.01, "routing_cost_usd": 0.01}
    out.update(extra)
    return out


BEFORE = [attempt("c1"), attempt("c2", model="b/m", family="b"), attempt("c3")]
AFTER = [attempt("c4"), attempt("c5", model="b/m", family="b")]


def json_error(text):
    with pytest.raises(ValueError) as exc:
        json.loads(text)
    return str(exc.value)


def line(rec):
    return json.dumps(rec) + "\n"


def write(path, records):
    monitor = Monitor(str(path), keep_records=False)
    for rec in records:
        monitor.record(rec)
    return monitor


def crashed(path, newline="\n"):
    """A log of ``BEFORE`` whose last line a crash cut to its first half; returns the cut text."""
    text = "".join(json.dumps(r) + newline for r in BEFORE[:2])
    part = json.dumps(BEFORE[2])[:40]
    path.write_bytes((text + part).encode("utf-8"))
    return text, part


def read(paths):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        records = load_logs([str(p) for p in paths])
    return records, [(w.category, str(w.message)) for w in caught]


# --- 8.2 v1.954: the write ------------------------------------------------------------------------------------------

def test_a_monitor_started_on_a_cut_log_ends_the_cut_line_with_the_mark_once(tmp_path):
    log = tmp_path / "calls.jsonl"
    text, part = crashed(log)
    write(log, AFTER)
    assert log.read_bytes().decode("utf-8") == text + part + MARK + "\n" + "".join(line(r) for r in AFTER)
    assert log.read_bytes().count(MARK.encode()) == 1


def test_the_records_before_and_after_the_cut_line_are_read_and_the_cut_line_named(tmp_path):
    log = tmp_path / "calls.jsonl"
    _, part = crashed(log)
    write(log, AFTER)
    records, caught = read([log])
    assert records == BEFORE[:2] + AFTER
    assert caught == [(UserWarning, f"{log}:3{MARKED}{json_error(part)}")]


def test_crlf_line_ends_name_the_same_line(tmp_path):
    log = tmp_path / "calls.jsonl"
    _, part = crashed(log, newline="\r\n")
    write(log, AFTER)
    records, caught = read([log])
    assert records == BEFORE[:2] + AFTER
    assert caught == [(UserWarning, f"{log}:3{MARKED}{json_error(part)}")]


def test_the_mark_goes_in_the_same_write_as_the_first_line(tmp_path, monkeypatch):
    log = tmp_path / "calls.jsonl"
    crashed(log)
    writes, real = [], Path.open

    class Seen:
        def __init__(self, handle):
            self.handle = handle

        def __enter__(self):
            return self

        def __exit__(self, *exc_info):
            self.handle.close()
            return False

        def write(self, text):
            writes.append(text)
            return self.handle.write(text)

    def open_(self, *args, **kwargs):
        handle = real(self, *args, **kwargs)
        return Seen(handle) if self == log else handle

    monkeypatch.setattr(Path, "open", open_)
    Monitor(log).record(AFTER[0])
    Monitor(log).record(AFTER[1])
    assert writes == [MARK + "\n" + line(AFTER[0]), line(AFTER[1])]


def test_a_write_that_failed_part_way_is_ended_by_the_next_record(tmp_path, monkeypatch):
    log = tmp_path / "calls.jsonl"
    monitor = Monitor(log)
    monitor.record(BEFORE[0])
    real, left = Path.open, [1]
    error = OSError(28, "No space left on device")

    class Half:
        def __init__(self, handle):
            self.handle = handle

        def __enter__(self):
            return self

        def __exit__(self, *exc_info):
            self.handle.close()
            return False

        def write(self, text):
            self.handle.write(text[:len(text) // 2])
            raise error

    def open_(self, *args, **kwargs):
        handle = real(self, *args, **kwargs)
        if self == log and left[0]:
            left[0] -= 1
            return Half(handle)
        return handle

    monkeypatch.setattr(Path, "open", open_)
    monitor.record(BEFORE[1])
    assert monitor.write_errors == 1 and monitor.last_write_error is error
    monitor.record(BEFORE[2])
    assert monitor.write_errors == 1
    part = json.dumps(BEFORE[1])[:len(line(BEFORE[1])) // 2]
    assert log.read_text(encoding="utf-8") == line(BEFORE[0]) + part + MARK + "\n" + line(BEFORE[2])
    records, caught = read([log])
    assert records == [BEFORE[0], BEFORE[2]] and caught == [(UserWarning, f"{log}:2{MARKED}{json_error(part)}")]


def test_a_whole_last_line_with_no_line_end_is_marked_and_read_as_a_record(tmp_path):
    log = tmp_path / "calls.jsonl"
    log.write_text(line(BEFORE[0]) + json.dumps(BEFORE[1]), encoding="utf-8")
    write(log, [BEFORE[2]])
    assert log.read_text(encoding="utf-8") == line(BEFORE[0]) + json.dumps(BEFORE[1]) + MARK + "\n" + line(BEFORE[2])
    assert read([log]) == (BEFORE, [])


@pytest.mark.parametrize("start", ["", "\n", "\r", "\r\n", None])
def test_a_file_that_ends_with_a_line_end_is_empty_or_missing_gets_no_mark(tmp_path, start):
    log = tmp_path / "calls.jsonl"
    head = "" if start is None else line(BEFORE[0])[:-1] + start if start else ""
    if start is not None:
        log.write_bytes(head.encode("utf-8"))
    write(log, AFTER)
    assert log.read_bytes() == (head + "".join(line(r) for r in AFTER)).encode("utf-8")


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="root reads a file of mode 0o200")
def test_a_file_that_cannot_be_read_gets_no_mark_and_is_appended_to(tmp_path):
    log = tmp_path / "calls.jsonl"
    log.write_text(json.dumps(BEFORE[0])[:30], encoding="utf-8")
    log.chmod(0o200)
    try:
        monitor = write(log, AFTER)
    finally:
        log.chmod(0o600)
    assert monitor.write_errors == 0
    assert log.read_text(encoding="utf-8") == json.dumps(BEFORE[0])[:30] + "".join(line(r) for r in AFTER)


def test_a_folder_missing_or_given_as_the_path_counts_one_error_per_record(tmp_path):
    for path in (tmp_path / "gone" / "calls.jsonl", tmp_path):
        monitor = write(path, AFTER)
        assert monitor.write_errors == 2 and isinstance(monitor.last_write_error, OSError)


def test_no_line_a_monitor_writes_holds_the_mark(tmp_path):
    log = tmp_path / "calls.jsonl"
    write(log, [attempt("c1", tags={"note": MARK + "\x00\x1f"})])
    text = log.read_text(encoding="utf-8")
    assert MARK not in text and "\\u0018" in text and text.endswith("}\n")


# --- 8.2 v1.954: the read -------------------------------------------------------------------------------------------

def test_an_unmarked_cut_middle_line_is_still_refused(tmp_path):
    log = tmp_path / "calls.jsonl"
    part = json.dumps(BEFORE[1])[:40]
    log.write_text(line(BEFORE[0]) + part + "\n" + line(BEFORE[2]), encoding="utf-8")
    with pytest.raises(ValueError, match=f"^{log}:2: invalid JSON: "):
        read([log])


def test_a_mark_inside_a_line_marks_nothing(tmp_path):
    log = tmp_path / "calls.jsonl"
    log.write_text(line(BEFORE[0]) + "{" + MARK + "}\n" + line(BEFORE[2]), encoding="utf-8")
    with pytest.raises(ValueError, match=f"^{log}:2: invalid JSON: "):
        read([log])


def test_a_marked_line_that_is_json_but_no_object_is_refused(tmp_path):
    log = tmp_path / "calls.jsonl"
    log.write_text(line(BEFORE[0]) + "[1, 2]" + MARK + "\n" + line(BEFORE[2]), encoding="utf-8")
    with pytest.raises(ValueError, match=f"^{log}:2: expected a JSON object, got list$"):
        read([log])


def test_a_marked_blank_line_is_skipped(tmp_path):
    log = tmp_path / "calls.jsonl"
    log.write_text(line(BEFORE[0]) + "  " + MARK + "\n" + line(BEFORE[2]), encoding="utf-8")
    assert read([log]) == ([BEFORE[0], BEFORE[2]], [])


def test_a_reader_beside_a_write_in_progress_never_reads_it_as_marked(tmp_path):
    log = tmp_path / "calls.jsonl"
    text, part = crashed(log)
    for written in ("", MARK, MARK + "\n", MARK + "\n" + json.dumps(AFTER[0])[:25]):
        log.write_text(text + part + written, encoding="utf-8")
        records, caught = read([log])
        assert records == BEFORE[:2], written
        message = MARKED if written.startswith(MARK) else LEFT_OUT
        want = [(UserWarning, f"{log}:3{message}{json_error(part)}")]
        if written.endswith(json.dumps(AFTER[0])[:25]):
            want.append((UserWarning, f"{log}:4{LEFT_OUT}{json_error(json.dumps(AFTER[0])[:25])}"))
        assert caught == want, written


def test_two_files_with_a_marked_line_in_the_first(tmp_path):
    first, second = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    _, part = crashed(first)
    write(first, AFTER[:1])
    write(second, AFTER[1:])
    records, caught = read([first, second])
    assert records == BEFORE[:2] + AFTER
    assert caught == [(UserWarning, f"{first}:3{MARKED}{json_error(part)}")]


def test_load_records_and_load_audits_refuse_a_marked_line(tmp_path):
    log = tmp_path / "calls.jsonl"
    crashed(log)
    write(log, AFTER)
    with pytest.raises(ValueError, match=f"^{log}:3: invalid JSON: "):
        load_records(log)
    audits = tmp_path / "audits.jsonl"
    audits.write_text('{"call_id": "c1", "correct": true}\n{"call_id": "c2", "cor' + MARK + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=f"^{audits}:2: "):
        load_audits(audits)


def test_report_on_a_marked_log_prints_the_warning_then_the_table_of_the_records_read(tmp_path):
    log, clean = tmp_path / "calls.jsonl", tmp_path / "clean.jsonl"
    _, part = crashed(log)
    write(log, AFTER)
    write(clean, BEFORE[:2] + AFTER)
    runs = []
    for path in (log, clean):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["report", "--log", str(path)])
        runs.append((code, out.getvalue(), err.getvalue()))
    assert runs[0][:2] == runs[1][:2] and runs[0][0] == 0 and runs[0][1]
    assert runs[0][2] == f"warning: {log}:3{MARKED}{json_error(part)}\n" and runs[1][2] == ""


def test_signatures_and_exports_are_unchanged():
    assert list(inspect.signature(load_logs).parameters) == ["paths"]
    assert list(inspect.signature(Monitor).parameters) == [
        "path", "keep_records", "tasks", "on_anomaly", "raise_write_errors"]
    assert not {"MARK", "CUT_MARK", "load_marked_logs"} & set(model_routing.__all__)


# --- the spec lines -------------------------------------------------------------------------------------------------

def section_82():
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index("\n### 8.2 ")
    return design[start:design.index("\n### 8.3 ", start)]


def test_design_8_2_states_v1_954():
    lines = section_82().split("\n")
    head = [i for i, text in enumerate(lines) if text.startswith("- v1.954 a cut line a later write ended (row LOG4; ")]
    assert len(head) == 1
    subs = []
    for text in lines[head[0] + 1:]:
        if not text.startswith("  - "):
            break
        subs.append(text[4:].split(":", 1)[0])
    assert subs == ["Write", "Read", "Live reader", "Two writers", "Unchanged", "Stated limits",
                    "Tests (tests/test_monitor_cut_line_v1_954.py)", "Not in this version"]
    assert lines[head[0] - 1] == ("  - Not in this version: a log whose cut line a later write followed is still "
                                  "refused by that line's number (v1.951's Stated limits); a monitor that ends a cut "
                                  "line before it appends (row LOG4, which v1.954 adds).")
    assert lines[head[0] + len(subs) + 1].startswith("- v1.955 docs and tests (row LOG2c, ")  # from v1.955 (row LOG2c)
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    assert "`<path>:<line number>" + MARKED + "<the JSON error>`" in body
    for word in ("U+0018 (CANCEL)", "ahead of the line, in the same write",
                 "`load_records` and `load_audits` keep v1.953's rules",
                 "are still not guarded (v1.616)", "never read as a marked one"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH)
    assert sum("from v1.954, row LOG4, the next record's write ends that line with a mark first" in text
               for text in lines) == 1


V1_954_LINE = (
    "- v1.954 (2026-12-14): spec, code and tests (8.2, row LOG4). A `Monitor` whose file's last byte is no line end "
    "writes the mark U+0018 and a line end before its record's line, so a line a crash or a failed write cut is ended "
    "once, and `load_logs` reads a marked line as v1.952 reads a cut last line, left out and named in a "
    "`UserWarning` when no JSON, where a restarted monitor's first line joined the cut text and the whole log was "
    "refused; an unmarked bad line, and `load_records` and `load_audits`, still raise. No README transcript or "
    "evidence file changes.")
CLAUSE_V1_954 = (
    "v1.954, spec, code and tests: a monitor that finds its log's last line cut ends it with a mark before it "
    "appends, and `load_logs` leaves out a marked line that is no JSON and names it, where a restarted monitor's "
    "first line joined the cut text and the whole log was refused (row LOG4)")


def test_the_changelog_holds_v1_954_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_954_and_the_status_line_leads_with_it until v1.955 (row LOG2c),
    # whose line follows it and whose clause leads, then
    # test_the_changelog_holds_v1_954_and_its_clause_comes_second_in_the_status_line until v1.958 (row LOG2e),
    # whose clause pushed v1.953's off, so v1.954's was the line's last, and
    # test_the_changelog_holds_v1_954_and_its_clause_ends_the_status_line until v1.959 (row LOG3c), whose clause
    # pushed v1.954's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-251] == V1_954_LINE
    assert changelog[-252].startswith("- v1.953 (2026-12-14): ")
    assert V1_954_LINE.isascii() and not any(d in V1_954_LINE for d in NO_DASH)
    assert len(V1_954_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.955 (row LOG2c)
    assert "; v1.954, " not in status and "(row LOG4)" not in status and CLAUSE_V1_954 not in status  # from v1.959 (row LOG3c)
    assert "; v1.953, " not in status and "(row LOG3b)" not in status  # from v1.958 (row LOG2e)
    assert "; v1.950, " not in status and "(row DOC103)" not in status  # from v1.955 (row LOG2c)
    assert "; v1.949, " not in status and "(row REC23)" not in status  # v1.954's clause pushed v1.949's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
