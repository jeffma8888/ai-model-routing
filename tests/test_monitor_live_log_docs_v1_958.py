"""DESIGN 8.2 v1.958 (row LOG2e, review iter-897 should-fix 1, nits 1 and 2): the reader a live log's docs name.

At v1.957 `Monitor`'s docstring said to read a `keep_records=False` monitor's file "with ``load_records`` for
``report``" and DESIGN 8.2 v1.656 said "`load_records(path)` or `load_logs` reads them back", of the log a service's
live monitor writes, whose last line `load_records` refuses while a write is in progress (8.2 v1.952). And
`load_logs`' docstring and DESIGN 5.2 v1.956 said `load_logs([path])` is `load_records(path)` for a file whose last
line is whole, which is not so from v1.954: a log whose last line is whole and that holds a marked line, as a monitor
restarted on a cut log writes, is read by `load_logs([path])` and refused by `load_records(path)`. From v1.958 both
docstrings and both DESIGN clauses say so. No function, record or message changes.
"""

import json
import warnings
from pathlib import Path

import pytest

import model_routing
from model_routing import Monitor, load_logs, load_records
from test_monitor_cut_line_v1_954 import AFTER, BEFORE, MARK, MARKED, crashed, json_error, write

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")


def _read(path):
    return path.read_text(encoding="utf-8")


def _flat(doc):
    return " ".join(doc.split())


def _logs(path):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        records = load_logs([path])
    return records, [(w.category, str(w.message)) for w in caught]


def _section(number, after):
    design = _read(DESIGN)
    start = design.index(f"\n### {number} ")
    return design[start:design.index(f"\n### {after} ", start)]


# --- what the docs now say --------------------------------------------------------------------------------------

def test_a_restarted_monitor_s_log_whose_last_line_is_whole_is_read_by_load_logs_alone(tmp_path):
    # review iter-897 nit 1: the reviewer's case, two records before the cut line and one warning
    path = tmp_path / "calls.jsonl"
    _, part = crashed(path)
    write(path, AFTER)  # a monitor restarted on the cut log marks the cut line, then appends
    text = _read(path)
    lines = text.split("\n")
    assert text.endswith("}\n") and lines[2] == part + MARK  # the last line is whole, the third one is marked
    records, caught = _logs(path)
    assert records == BEFORE[:2] + AFTER
    assert caught == [(UserWarning, f"{path}:3{MARKED}{json_error(part)}")]
    with pytest.raises(ValueError) as exc:
        load_records(path)
    assert str(exc.value).startswith(f"{path}:3: invalid JSON: ")


def test_a_marked_whole_record_is_read_by_load_logs_alone(tmp_path):
    # a whole last line with no line end is marked too (8.2 v1.954), and load_logs reads it as a record
    path = tmp_path / "calls.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in BEFORE[:2]) + json.dumps(BEFORE[2]), encoding="utf-8")
    write(path, AFTER)
    assert _read(path).split("\n")[2] == json.dumps(BEFORE[2]) + MARK
    assert _logs(path) == (BEFORE + AFTER, [])
    with pytest.raises(ValueError) as exc:
        load_records(path)
    assert str(exc.value).startswith(f"{path}:3: invalid JSON: ")


@pytest.mark.parametrize("ending", ["\n", ""])
def test_a_log_whose_last_line_is_whole_and_that_holds_no_marked_line_reads_alike(tmp_path, ending):
    path = tmp_path / "calls.jsonl"
    write(path, BEFORE + AFTER)
    path.write_text(_read(path)[:-1] + ending, encoding="utf-8")  # with and without the last line end
    assert MARK not in _read(path)
    assert _logs(path) == (load_records(path), []) and load_records(path) == BEFORE + AFTER


def test_a_bad_unmarked_line_is_refused_alike(tmp_path):
    path = tmp_path / "calls.jsonl"
    write(path, BEFORE)
    lines = _read(path).split("\n")
    path.write_text("\n".join(lines[:1] + [lines[1][:30]] + lines[2:]), encoding="utf-8")
    with pytest.raises(ValueError) as by_logs:
        load_logs([path])
    with pytest.raises(ValueError) as by_records:
        load_records(path)
    assert str(by_logs.value) == str(by_records.value) and str(by_logs.value).startswith(f"{path}:2: invalid JSON: ")


def test_the_monitor_docstring_names_load_logs_for_a_live_log():
    # review iter-897 should-fix 1
    doc = _flat(Monitor.__doc__)
    assert ("holds no record in memory; read the file with ``load_logs([path])`` for ``report``, which leaves out a "
            "last line the monitor is still writing, where ``load_records`` refuses it (DESIGN 8.2 v1.952).") in doc
    assert "with ``load_records`` for ``report``" not in doc


def test_the_load_logs_docstring_says_a_marked_line_is_its_own():
    # review iter-897 nit 1
    doc = _flat(load_logs.__doc__)
    assert ("so ``load_logs([path])`` is ``load_records(path)`` for a file whose last line is whole and that holds "
            "no line ending with the mark of v1.954 (below), a line ``load_records`` refuses.") in doc
    assert "for a file whose last line is whole. " not in doc


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_8_2_v1_656_names_load_logs_and_is_marked_restated():
    [v656] = [line for line in _section("8.2", "8.3").split("\n") if line.startswith("- v1.656 `keep_records` (row ")]
    assert v656.count("and `load_logs([path])` reads them back for `report` (8.3), which from v1.952 leaves out a "
                      "last line the monitor is still writing, where `load_records(path)` refuses it (restated at "
                      "v1.958, row LOG2e), while `report(monitor.records)` returns `[]`.") == 1
    assert "`load_records(path)` or `load_logs` reads them back" not in v656


def test_design_5_2_v1_956_s_whole_file_clause_names_the_mark():
    [v956] = [line for line in _section("5.2", "5.3").split("\n") if line.startswith("- v1.956 README live log ")]
    assert v956.count("1 byte fewer; `load_logs([path])` is `load_records(path)` for a file whose last line is whole "
                      "and that holds no line ending with the mark of 8.2 v1.954 (8.2 v1.620; restated at v1.958, row "
                      "LOG2e), and `--log PATH` already reads") == 1
    assert "for a file whose last line is whole (8.2 v1.620)" not in v956


def test_design_8_2_v1_952_and_v1_954_keep_their_unchanged_sentences():
    lines = _section("8.2", "8.3").split("\n")
    v952 = lines.index(next(line for line in lines if line.startswith("- v1.952 a torn last line (row LOG2; ")))
    [unchanged] = [line for line in lines[v952 + 1:v952 + 8] if line.startswith("  - Unchanged: ")]
    assert unchanged.count("so `load_logs([path])` is `load_records(path)` for a file whose last line is whole, and a "
                           "log a live monitor writes is read with `load_logs`") == 1
    v954 = lines.index(next(line for line in lines if line.startswith("- v1.954 a cut line a later write ended ")))
    [unchanged] = [line for line in lines[v954 + 1:v954 + 9] if line.startswith("  - Unchanged: ")]
    assert unchanged.count("so a marked line is refused there by its number") == 1


def test_design_8_2_states_v1_958():
    # named test_design_8_2_ends_with_v1_958 until v1.959 (row LOG3c), whose item follows it
    lines = _section("8.2", "8.3").split("\n")
    head = [i for i, line in enumerate(lines) if line.startswith("- v1.958 docs, code and tests (row LOG2e, ")]
    assert len(head) == 1
    subs = []
    for line in lines[head[0] + 1:]:
        if not line.startswith("  - "):
            break
        subs.append(line[4:].split(":", 1)[0])
    assert subs == ["Restated in place", "Code", "Tests (tests/test_monitor_live_log_docs_v1_958.py)"]
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_monitor_torn_line.py): a cut log then a log with a "
                                         "refused line, ")
    assert lines[head[0] + len(subs) + 1].startswith("- v1.959 docs and tests (row LOG3c, ")  # from v1.959
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("review iter-897 should-fix 1, nits 1 and 2", "\"with `load_records` for `report`\"",
                 "\"`load_records(path)` or `load_logs` reads them back for `report`\"",
                 "v1.956 restated README's sentence alone", "which is not so from v1.954",
                 "as a monitor restarted on a cut log writes", "each marked restated at v1.958, row LOG2e",
                 "was exact at v1.952, before the mark", "so it is not restated",
                 "No function, record or message changes", "keeps its 93 names",
                 "names v1.953 until v1.956 too (nit 2)"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert len(model_routing.__all__) == 93
    assert sum("restated at v1.958, row LOG2e" in line for line in _read(DESIGN).split("\n")) == 3


V1_958_LINE = (
    "- v1.958 (2026-12-14): docs, code and tests (5.2, 8.2, row LOG2e, review iter-897 should-fix 1, nits 1 and 2). "
    "`Monitor`'s docstring and DESIGN 8.2 v1.656 name `load_logs([path])` as the reader of a `keep_records=False` "
    "log, which leaves out a last line a live monitor is still writing, where they named `load_records`, which "
    "refuses it; `load_logs`' docstring and 5.2 v1.956 say `load_logs([path])` is `load_records(path)` for a file "
    "whose last line is whole and that holds no marked line. No function, record, message, README transcript or "
    "evidence file changes.")
CLAUSE_V1_958 = (
    "v1.958, docs, code and tests: `Monitor`'s docstring and 8.2 v1.656 name `load_logs([path])` as the reader of a "
    "`keep_records=False` log, where they named `load_records`, and `load_logs([path])` is `load_records(path)` for a "
    "file whose last line is whole and that holds no marked line (row LOG2e)")


def test_the_changelog_holds_v1_958_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_958_and_the_status_line_leads_with_it until v1.959 (row LOG3c),
    # whose line follows it and whose clause leads, then
    # test_the_changelog_holds_v1_958_and_its_clause_comes_second_in_the_status_line until v1.962 (row LOG5b),
    # whose clause pushed v1.957's off, so v1.958's was the line's last, and
    # test_the_changelog_holds_v1_958_and_its_clause_ends_the_status_line until v1.963 (row LOG5e), whose clause
    # pushed v1.958's off
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    assert changelog[-247] == V1_958_LINE
    assert changelog[-248].startswith("- v1.957 (2026-12-14): ")
    assert sum(line.startswith("- v1.958 ") for line in changelog) == 1
    assert V1_958_LINE.isascii() and not any(d in V1_958_LINE for d in NO_DASH)
    assert len(V1_958_LINE.encode("utf-8")) <= 600 and "No package module" not in V1_958_LINE
    status = _read(DESIGN).split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.959 (row LOG3c)
    assert "; v1.958, " not in status and "(row LOG2e)" not in status and CLAUSE_V1_958 not in status  # from v1.963 (row LOG5e)
    assert "; v1.957, " not in status and "(row LOG2d)" not in status  # from v1.962 (row LOG5b)
    assert "; v1.953, " not in status and "(row LOG3b)" not in status  # v1.958's clause pushed v1.953's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
