"""DESIGN 5.2 v1.956 (row LOG2b, review iter-893 should-fix 1): README names `load_logs([path])` for a live log.

README's paragraph on `Monitor(path, keep_records=False)` said `report` reads the service's log "through
`load_records(path)` or `--log PATH`", but from v1.952 `load_records` refuses a last line with no line end that is no
JSON, a write the live monitor has in progress, while `load_logs` leaves it out and names it (DESIGN 8.2 v1.952). From
v1.956 the sentence names `load_logs([path])` (SWAPS_V1_956, 1 byte fewer), so the section is 29,908 bytes, 92 under
its cap, and v1.869's room sentence is restated in place. The README less v1.956's words is v1.955's byte for byte
(without_v1_956), and every README transcript keeps its bytes. A docs slice: no package module changes.
"""

import contextlib
import hashlib
import io
import re
import warnings
from pathlib import Path

import pytest

from model_routing import load_logs, load_records, report
from model_routing.cli import main
from test_monitor_torn_line import LEFT_OUT, RECORDS, cut, logged
from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import (GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, README_SHA256_V1_952, README_SHA256_V1_955, READER_V1_955,
                              READER_V1_956, SWAPS_V1_956, without_v1_953, without_v1_956)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_955, SECTION_V1_956, ROOM_V1_956 = 29_909, 29_908, 92
KEEP_LEAD = "A monitor that runs for a service's life need not hold every record in memory: "
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
NO_DASH = ("\u2013", "\u2014")


def _read(path):
    return path.read_text(encoding="utf-8")


def _bytes(words):
    return len(words.encode("utf-8"))


def _paragraph(text):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(KEEP_LEAD)]
    return found


def _quiet(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


# --- the README words -------------------------------------------------------------------------------------------

def test_the_keep_records_sentence_names_load_logs_where_it_named_load_records():
    text = _read(README)
    keep, before = _paragraph(text), _paragraph(without_v1_956(text))
    assert keep == before.replace(READER_V1_955, READER_V1_956, 1) != before
    assert keep.count(", so `report` reads " + READER_V1_956 + ". ") == 1
    assert keep.count("`Monitor(path, keep_records=False)`") == 1
    # the one place README named a library reader of a monitor log
    assert text.count("`load_logs([path])`") == 1 and "load_records" not in text
    assert without_v1_956(text).count("`load_records(path)`") == 1 and "load_logs" not in without_v1_956(text)


def test_only_the_stated_words_changed():
    assert SWAPS_V1_956 == ((READER_V1_955, READER_V1_956),)
    assert READER_V1_955.replace("`load_records(path)`", "`load_logs([path])`", 1) == READER_V1_956
    assert GROWN_V1_956 == _bytes(READER_V1_956) - _bytes(READER_V1_955) == -1
    assert READER_V1_956.isascii() and not any(d in READER_V1_956 for d in NO_DASH)


def test_the_section_holds_the_stated_bytes():
    text = _read(README)
    assert size(without_v1_956(text), PRODUCTION) == SECTION_V1_955
    # from v1.1010 (row CAL7c) the section is v1.956's plus GROWN_V1_1010 (tests/test_readme_stale_lock_v1_1010.py)
    assert size(text, PRODUCTION) - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_955 + GROWN_V1_956 == SECTION_V1_956 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_956 == ROOM_V1_956 and PRODUCTION_CAP_V1_629 == 30_000


def test_the_readme_less_v1_956_has_v1_955_s_bytes_and_every_transcript_its_own():
    text = _read(README)
    assert hashlib.sha256(without_v1_956(text).encode("utf-8")).hexdigest() == README_SHA256_V1_955
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_956(text)) != []
    assert _bytes(text) - _bytes(without_v1_956(text)) == GROWN_V1_956 + ADDED_V1_980 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077  # from v1.1010 (row CAL7c)
    # without_v1_953 reads through without_v1_956, so it still gives v1.952's bytes
    assert hashlib.sha256(without_v1_953(text).encode("utf-8")).hexdigest() == README_SHA256_V1_952


def test_without_v1_956_returns_a_text_without_the_words_as_it_is():
    text = _read(README)
    assert without_v1_956(without_v1_956(text)) == without_v1_956(text) != text
    assert without_v1_956("no such words") == "no such words"


# --- what the sentence says ---------------------------------------------------------------------------------------

def test_a_live_log_reads_through_load_logs_where_load_records_refuses_it(tmp_path):
    path = tmp_path / "log.jsonl"
    logged(path)
    whole = load_logs([path])
    assert whole == load_records(path) == RECORDS  # a whole last line: the two readers agree (8.2 v1.620)
    cut(path)  # the last record's write still in progress
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        records = load_logs([path])
    assert records == RECORDS[:-1]
    assert [(w.category, str(w.message).split(LEFT_OUT)[0]) for w in caught] == [(UserWarning, f"{path}:3")]
    with pytest.raises(ValueError):
        load_records(path)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert report(load_logs([path])) == report(RECORDS[:-1]) != []


def test_log_path_reads_a_live_log_by_the_same_rules(tmp_path):
    path, whole = tmp_path / "log.jsonl", tmp_path / "whole.jsonl"
    logged(path)
    logged(whole, RECORDS[:-1])
    cut(path)
    code, out, err = _quiet(["report", "--log", str(path)])
    want = _quiet(["report", "--log", str(whole)])
    assert (code, out) == want[:2] and code == 0 and out != ""
    assert err.startswith(f"warning: {path}:3{LEFT_OUT}") and err.count("\n") == 1 + want[2].count("\n")


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_5_2_states_v1_956_after_v1_953_and_restates_the_room():
    design = _read(DESIGN)
    lines = design.split("\n")
    [at] = [i for i, line in enumerate(lines)
            if line.startswith("- v1.956 README live log reader (row LOG2b, review iter-893 should-fix 1; 5.2 v1.656 "
                               "and v1.953, 8.2 v1.952 and v1.954): ")]
    assert lines[at - 1].startswith("- v1.953 README log write errors (row LOG3b; ")
    assert lines[at + 1].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 2].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 3].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 4].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 5].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 6].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 7].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 8].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    five2 = design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    item = lines[at]
    assert five2.count(item) == 1
    for words in ("says `report` reads the service's log \"through `load_records(path)` or `--log PATH`\"",
                  "from v1.952 `load_records` refuses a last line with no line end that is no JSON, a write the live "
                  "monitor has in progress, while `load_logs` leaves it out and names it in a warning",
                  "8.2 v1.952's Unchanged sub-bullet says a log a live monitor writes is read with `load_logs`",
                  "From v1.956 the sentence names `load_logs([path])` in place of `load_records(path)`, \"so `report` "
                  "reads " + READER_V1_956 + "\", 1 byte fewer",
                  # restated at v1.958 (row LOG2e, review iter-897 nit 1): a marked line is read by load_logs alone
                  "`load_logs([path])` is `load_records(path)` for a file whose last line is whole and that holds "
                  "no line ending with the mark of 8.2 v1.954 (8.2 v1.620; restated at v1.958, row LOG2e)",
                  "`--log PATH` already reads by `load_logs`' rules (8.2 v1.952's CLI sub-bullet)",
                  "So the section is 29,908 bytes, 92 under its cap, and v1.869's room sentence (above) is restated "
                  "in place.",
                  "Stated limits: the sentence names neither v1.952's rule nor the mark of 8.2 v1.954",
                  "No package module, README transcript or evidence file changes."):
        assert item.count(words) == 1, words
    assert item.endswith(" Tests: tests/test_readme_live_log_v1_956.py.") and item.isascii()
    assert item.count("`") % 2 == 0 and "``" not in item
    assert _bytes(item) <= 6_000 and not any(d in item for d in NO_DASH)
    assert sum(x.startswith("- v1.956 ") for x in lines) == 1
    assert design.count("Room, as of v1.") == 1 and "Room, as of v1.953: " not in design
    # from v1.1010 (row CAL7c) the room sentence names v1.1010 and its figures (tests/test_readme_stale_lock_v1_1010.py)
    assert design.count("Room, as of v1.1041: ") == 1 and "Room, as of v1.956: " not in design


def test_design_8_2_v1_954_s_not_in_this_version_says_what_readme_names():
    design = _read(DESIGN)
    eight2 = design.split("\n### 8.2 ", 1)[1].split("\n### 8.3 ", 1)[0]
    assert eight2.count("\n  - Not in this version: README names neither the mark nor v1.952's rule; from v1.956 it "
                        "names `load_logs([path])` as the reader of a log a live monitor writes (row LOG2b, "
                        "5.2).\n") == 1
    assert "(row LOG2b names `load_logs`)" not in design


V1_956_LINE = (
    "- v1.956 (2026-12-14): docs and tests (5.2, 8.2, row LOG2b, review iter-893 should-fix 1). README's paragraph "
    "on `Monitor(path, keep_records=False)` says `report` reads the log through `load_logs([path])`, which from "
    "v1.952 leaves out a last line a live monitor is still writing, where it named `load_records(path)`, which "
    "refuses that line (8.2 v1.952). No package module, README transcript or evidence file changes.")
CLAUSE_V1_956 = (
    "v1.956, docs and tests: README's paragraph on `keep_records=False` says `report` reads a live monitor's log "
    "through `load_logs([path])`, which leaves out a cut last line, where it named `load_records(path)`, which "
    "refuses one (row LOG2b)")


def test_the_changelog_holds_v1_956_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_956_and_the_status_line_leads_with_it until v1.957 (row LOG2d),
    # whose line follows it and whose clause leads, then
    # test_the_changelog_holds_v1_956_and_its_clause_comes_second_in_the_status_line until v1.960 (row LOG5),
    # whose clause pushed v1.955's off, so v1.956's was the line's last, and
    # test_the_changelog_holds_v1_956_and_its_clause_ends_the_status_line until v1.961 (row LOG5a), whose clause
    # pushed v1.956's off
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    assert changelog[-249] == V1_956_LINE
    assert changelog[-250].startswith("- v1.955 (2026-12-14): ")
    assert sum(line.startswith("- v1.956 ") for line in changelog) == 1
    assert V1_956_LINE.isascii() and not any(d in V1_956_LINE for d in NO_DASH)
    assert _bytes(V1_956_LINE) <= 600 and "bytes" not in V1_956_LINE
    status = _read(DESIGN).split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.957 (row LOG2d)
    assert "; v1.956, " not in status and "(row LOG2b)" not in status and CLAUSE_V1_956 not in status  # from v1.961 (row LOG5a)
    assert "; v1.955, " not in status and "(row LOG2c)" not in status  # from v1.960 (row LOG5)
    assert "; v1.951, " not in status and "(row LOG3)" not in status  # v1.956's clause pushed v1.951's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and not any(d in status for d in NO_DASH)
