"""DESIGN 8.2 v1.959 (row LOG3c, review iter-894 should-fix 1 and nit 4): 5.2 v1.953's Stated limits, as 8.2 says.

At v1.958 the Stated limits of DESIGN 5.2 v1.953 said "with `keep_records=False` a record whose write failed is kept
nowhere", while 8.2 v1.951's Count sub-bullet says such a record is not kept in memory and its line may or may not be
in the file, a close that fails coming after the whole line was written; and it said the part of a line a write that
fails part way leaves is one "which the next record's line joins", which is not so from v1.954, whose monitor ends
that line with a mark first. And tests/test_readme_write_errors_v1_953.py counted its three names over the whole
README. From v1.959 both clauses are restated in place and the names are counted in their paragraph alone. No
package module changes.
"""

from pathlib import Path

import pytest

import model_routing
from model_routing import Monitor, load_records
from test_cache_miss import stream
from test_monitor_write_errors import faulty, missing
from test_readme_trim import without_v1_956
from test_readme_write_errors_v1_953 import KEEP_LEAD, NAMES_V1_953, _paragraph, check_keep_paragraph

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
NOT_IN_MEMORY = ("with `keep_records=False` a record whose write failed is not kept in memory, and its line may or "
                 "may not be in the file, since a close that fails can come after the whole line was written, so "
                 "`.write_errors` counts failed writes, not records proven lost; ")
PART_LINE = ("and a write that fails part way can leave part of a line, which from v1.954 the next record's write "
             "ends with a mark first, and `load_logs` leaves out a marked line that is no JSON (row LOG4; both "
             "clauses restated at v1.959, row LOG3c). ")
OLD_WORDS = ("a record whose write failed is kept nowhere", "which the next record's line joins")


def _read(path):
    return path.read_text(encoding="utf-8")


def _section(number, after):
    design = _read(DESIGN)
    start = design.index(f"\n### {number} ")
    return design[start:design.index(f"\n### {after} ", start)]


def _sub(head, sub, span):
    lines = _section("8.2", "8.3").split("\n")
    at = lines.index(next(line for line in lines if line.startswith(head)))
    [found] = [line for line in lines[at + 1:at + span] if line.startswith(f"  - {sub}: ")]
    return found


# --- 5.2 v1.953's Stated limits ---------------------------------------------------------------------------------

def test_5_2_v1_953_s_stated_limits_holds_the_restated_clauses_and_not_the_old_words():
    # review iter-894 should-fix 1
    [item] = [line for line in _section("5.2", "5.3").split("\n")
              if line.startswith("- v1.953 README log write errors (row LOG3b; ")]
    stated = item.split(" Stated limits: ", 1)[1]
    assert stated == ("the sentence leaves 8.2 v1.951's detail unsaid: only an `OSError` from opening, writing or "
                      "closing the file is counted, and a record `json.dumps` cannot encode still raises `TypeError`; "
                      + NOT_IN_MEMORY + PART_LINE + "No package module, README transcript or evidence file changes. "
                      "Tests: tests/test_readme_write_errors_v1_953.py.")
    for words in OLD_WORDS:
        assert words not in item, words
    assert item.isascii() and not any(d in item for d in NO_DASH) and len(item.encode("utf-8")) <= 6_000


def test_each_restated_clause_is_what_8_2_states():
    count = _sub("- v1.951 a log write that fails (row LOG3; ", "Count", 8)
    assert count.count("(with `keep_records=False` it is not kept in memory, and its line may or may not be in the "
                       "file: a close that fails can come after the whole line was written, so `.write_errors` counts "
                       "failed writes, not records proven lost)") == 1
    limits = _sub("- v1.951 a log write that fails (row LOG3; ", "Stated limits", 8)
    assert limits.count("from v1.954, row LOG4, the next record's write ends that line with a mark first, and "
                        "`load_logs` leaves it out") == 1
    read = _sub("- v1.954 a cut line a later write ended (row LOG4; ", "Read", 9)
    assert read.count("the text before the mark is left out when it is no JSON, a write a crash or a failed write "
                      "cut") == 1


@pytest.mark.parametrize("fail", ["open", "close"])
def test_a_record_whose_write_failed_is_not_kept_and_its_line_may_or_may_not_be_in_the_file(tmp_path, monkeypatch,
                                                                                            fail):
    path = missing(tmp_path) if fail == "open" else tmp_path / "log.jsonl"
    error = faulty(monkeypatch, path, "close") if fail == "close" else None
    monitor = Monitor(path, keep_records=False)
    [first] = stream([None])
    monitor.record(first)
    assert monitor.records == [] and monitor.write_errors == 1
    if fail == "open":  # the line is in no file
        assert not path.exists() and isinstance(monitor.last_write_error, FileNotFoundError)
    else:  # the close failed after the whole line was written, so the count is no loss count
        assert monitor.last_write_error is error and load_records(path) == [first]


# --- the v1.953 README test counts in its paragraph alone ---------------------------------------------------------

def test_the_v1_953_check_counts_the_names_in_their_paragraph_alone():
    # review iter-894 nit 4
    text = without_v1_956(_read(README))  # v1.953's README, as v1.954 and v1.955 left it
    check_keep_paragraph(text)
    keep = _paragraph(text, KEEP_LEAD)
    later = text.replace(keep, keep + "\n\nA health check reads " + ", ".join(NAMES_V1_953) + ".", 1)
    for name in NAMES_V1_953:
        assert text.count(name) == 1 and later.count(name) == 2, name  # a whole-README count refuses `later`
    check_keep_paragraph(later)
    twice = text.replace(keep, KEEP_LEAD + "`.write_errors` " + keep[len(KEEP_LEAD):], 1)
    with pytest.raises(AssertionError, match="write_errors"):
        check_keep_paragraph(twice)


def test_the_v1_953_test_counts_through_the_paragraph_check():
    source = _read(ROOT / "tests" / "test_readme_write_errors_v1_953.py")
    assert "text.count(name)" not in source and "assert keep.count(name) == 1, name" in source
    assert source.count("check_keep_paragraph(without_v1_956(_read(README)))") == 1


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_8_2_states_v1_959():
    # named test_design_8_2_ends_with_v1_959 until v1.960 (row LOG5), whose item follows it
    lines = _section("8.2", "8.3").split("\n")
    head = [i for i, line in enumerate(lines) if line.startswith("- v1.959 docs and tests (row LOG3c, ")]
    assert len(head) == 1
    subs = []
    for line in lines[head[0] + 1:]:
        if not line.startswith("  - "):
            break
        subs.append(line[4:].split(":", 1)[0])
    assert subs == ["Restated in place", "Tests (tests/test_design_write_errors_limits_v1_959.py)"]
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_monitor_live_log_docs_v1_958.py): ")
    assert lines[head[0] + len(subs) + 1].startswith("- v1.960 a byte that is not UTF-8 (row LOG5; ")  # from v1.960
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("review iter-894 should-fix 1 and nit 4", "\"with `keep_records=False` a record whose write failed "
                 "is kept nowhere\"", "\"which the next record's line joins\"", "which is not so from v1.954",
                 "so a later row whose README words named one of them would have had to edit that test",
                 "marked restated at v1.959, row LOG3c",
                 "\"Stated limits: the sentence leaves 8.2 v1.951's detail unsaid\" and its other clauses keep their "
                 "bytes", "No package module, README transcript or evidence file changes", "keeps its 93 names"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert len(model_routing.__all__) == 93
    design = _read(DESIGN)
    assert sum("restated at v1.959, row LOG3c" in line for line in design.split("\n")) == 2  # 5.2 and this item
    for words in OLD_WORDS:
        assert design.count(words) == 1, words  # quoted in this item alone


V1_959_LINE = (
    "- v1.959 (2026-12-14): docs and tests (5.2, 8.2, row LOG3c, review iter-894 should-fix 1 and nit 4). DESIGN 5.2 "
    "v1.953's Stated limits says, in 8.2 v1.951's terms, that with `keep_records=False` a record whose write failed "
    "is not kept in memory and its line may or may not be in the file, and that from v1.954 the next record's write "
    "ends a part line with a mark, where it said the record was kept nowhere and the next line joined the part one; "
    "its README test counts the three names in their paragraph alone. No package module, README transcript or "
    "evidence file changes.")
CLAUSE_V1_959 = (
    "v1.959, docs and tests: 5.2 v1.953's Stated limits says, as 8.2 v1.951 does, that a `keep_records=False` record "
    "whose write failed is not kept in memory and its line may or may not be in the file, and that from v1.954 a part "
    "line is ended with a mark, and its README test counts the three names in their paragraph alone (row LOG3c)")


def test_the_changelog_holds_v1_959_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_959_and_the_status_line_leads_with_it until v1.960 (row LOG5),
    # whose line follows it and whose clause leads, then
    # test_the_changelog_holds_v1_959_and_its_clause_comes_second_in_the_status_line until v1.963 (row LOG5e),
    # whose clause pushed v1.958's off, so v1.959's was the line's last, and
    # test_the_changelog_holds_v1_959_and_its_clause_ends_the_status_line until v1.964 (row LOG5g), whose clause
    # pushed v1.959's off
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    assert changelog[-246] == V1_959_LINE
    assert changelog[-247].startswith("- v1.958 (2026-12-14): ")
    assert sum(line.startswith("- v1.959 ") for line in changelog) == 1
    assert V1_959_LINE.isascii() and not any(d in V1_959_LINE for d in NO_DASH)
    assert len(V1_959_LINE.encode("utf-8")) <= 600
    status = _read(DESIGN).split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.960 (row LOG5)
    assert "; v1.959, " not in status and "(row LOG3c)" not in status and CLAUSE_V1_959 not in status  # from v1.964 (row LOG5g)
    assert "; v1.958, " not in status and "(row LOG2e)" not in status  # from v1.963 (row LOG5e)
    assert "; v1.954, " not in status and "(row LOG4)" not in status  # v1.959's clause pushed v1.954's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
