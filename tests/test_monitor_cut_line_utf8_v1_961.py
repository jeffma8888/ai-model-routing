"""DESIGN 8.2 v1.961 (row LOG5a, review iter-902 should-fix 1): a cut or marked line whose bytes are not UTF-8.

At v1.960 `load_logs`' docstring and DESIGN 8.2 v1.952's and v1.954's Read sub-bullets said a last line with no line
end, and a marked line, that is no JSON is left out, with no word that from v1.960 such a line whose bytes are not
UTF-8 is refused wherever it is (8.2 v1.960's Cut line). From v1.961 the docstring and both bullets say so. No
function, record or message changes. Committed ahead of the docstring (v1.961 red commit).
"""

import json
import warnings
from pathlib import Path

import pytest

import model_routing
from model_routing import load_logs

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
MARK = "\x18"
TS = "2026-12-14T00:00:00Z"
RESTATED = "(restated at v1.961, row LOG5a)"
SENTENCE_952 = ("From v1.960 a last line whose bytes are not UTF-8 is refused, not left out, by a `ValueError` naming "
                "its line and first bad byte, since a `Monitor` writes ASCII (restated at v1.961, row LOG5a).")
SENTENCE_954 = ("From v1.960 a marked line whose bytes are not UTF-8 is refused, not left out, by a `ValueError` "
                "naming its line and first bad byte (restated at v1.961, row LOG5a).")
DOC = ("From v1.960 (DESIGN 8.2, row LOG5) a line whose bytes are not UTF-8 is refused wherever it is, a cut last "
       "line or a marked one too, by a ``ValueError`` naming ``<path>:<line number>`` and its first bad byte, since a "
       "``Monitor`` writes ASCII.")
READ_952_AT_V1_960 = (
    "  - Read: from v1.952 `load_logs` reads a file's last line that has no line end (no `\\n`, `\\r\\n` or `\\r` "
    "after it) and is no JSON as a write in progress, or one a crash cut: it is left out, the records before it "
    "are returned, and once the files are read `warnings.warn` is called for it with a `UserWarning` whose message "
    "is `<path>:<line number>: left out a last line with no line end that is no JSON, read as a write in progress: "
    "<the JSON error>`. Every other bad line raises v1.951's `ValueError` as before: a line that is no JSON and "
    "has a line end, and a last line with no line end that is JSON but no object. A whole last line with no line "
    "end is read as a record, and a blank one skipped, as before. A read that raises calls `warnings.warn` for no "
    "line it left out, so its error is the read's one report (restated at v1.957, row LOG2d).")
READ_954_AT_V1_960 = (
    "  - Read: `load_logs` reads a line that ends with the mark, before its line end or the file's end, as the "
    "last line the writing monitor found, by v1.952's rules for a last line with no line end: the text before the "
    "mark is left out when it is no JSON, a write a crash or a failed write cut, and once the files are read "
    "`warnings.warn` names it in a `UserWarning` whose message is `<path>:<line number>: left out a cut line a "
    "later write ended with the mark, read as a write a crash cut: <the JSON error>`; it is read as a record when "
    "it is a JSON object, skipped when blank, and refused when it is JSON but no object. A line that is no JSON, "
    "has a line end and holds no mark is refused by its number as at v1.953, whatever cut it, so only a line a "
    "monitor marked is left out from the middle of a log.")


def attempt(call_id):
    return {"ts": TS, "call_id": call_id, "task": "t", "flavor": "cost_effective", "model": "a/m", "family": "a",
            "attempt": 0, "final": True, "outcome": "ok", "error": None, "latency_ms": 100.0, "input_tokens": 10,
            "output_tokens": 5, "cost_usd": 0.01, "routing_cost_usd": 0.01}


RECORDS = [attempt(f"c{n}") for n in range(1, 5)]
WHOLE = [json.dumps(rec).encode("ascii") for rec in RECORDS]
CUT_ASCII = b'{"call_id": "caf'
CUT_TWO_BYTE = '{"call_id": "caf\u00e9'.encode("utf-8")[:-1]  # ends with 0xc3, the first byte of a two-byte character


def read(path):
    """`load_logs([path])` as (records, warnings) or (the ValueError's message, warnings)."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            out = load_logs([path])
        except ValueError as exc:
            assert not isinstance(exc, UnicodeError)
            out = str(exc)
    return out, [str(w.message) for w in caught]


def _flat(doc):
    return " ".join(doc.split())


def section_82():
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index("\n### 8.2 ")
    return design[start:design.index("\n### 8.3 ", start)]


def read_bullet(head):
    lines = section_82().split("\n")
    at = [i for i, line in enumerate(lines) if line.startswith(head)]
    assert len(at) == 1, head
    found = [line for line in lines[at[0] + 1:at[0] + 9] if line.startswith("  - Read: ")]
    return found[0]


# --- the rule the docs now state ------------------------------------------------------------------------------------

def test_load_logs_docstring_names_the_v1_960_rule_after_its_v1_954_paragraph():
    doc = _flat(load_logs.__doc__)
    assert doc.count(DOC) == 1
    assert doc.index("A line that is no JSON and holds no mark is still refused.") < doc.index(DOC)
    # from v1.966 (row LOG6) the gzip paragraph follows it, so the v1.960 rule no longer ends the docstring
    assert doc.count(DOC + " From v1.966 (DESIGN 8.2, row LOG6) ") == 1
    assert len(model_routing.__all__) == 93


@pytest.mark.parametrize("end", [b"\n", b"\r\n"])
def test_a_last_line_cut_inside_a_two_byte_character_is_refused_where_an_ascii_cut_is_left_out(tmp_path, end):
    path = tmp_path / "calls.jsonl"
    path.write_bytes(end.join(WHOLE[:2]) + end + CUT_TWO_BYTE)
    assert read(path) == (f"{path}:3: not UTF-8: byte 0xc3 at offset {len(CUT_TWO_BYTE) - 1} of the line", [])
    path.write_bytes(end.join(WHOLE[:2]) + end + CUT_ASCII)
    records, caught = read(path)
    assert records == RECORDS[:2] and len(caught) == 1
    assert caught[0].startswith(f"{path}:3: left out a last line with no line end that is no JSON, read as a write "
                                "in progress: ")


def test_a_marked_line_that_holds_a_bad_byte_is_refused_where_an_ascii_one_is_left_out(tmp_path):
    path = tmp_path / "calls.jsonl"
    mark = MARK.encode("ascii")
    path.write_bytes(b"\n".join(WHOLE[:2] + [CUT_TWO_BYTE + mark] + WHOLE[2:]) + b"\n")
    assert read(path) == (f"{path}:3: not UTF-8: byte 0xc3 at offset {len(CUT_TWO_BYTE) - 1} of the line", [])
    path.write_bytes(b"\n".join(WHOLE[:2] + [CUT_ASCII + mark] + WHOLE[2:]) + b"\n")
    records, caught = read(path)
    assert records == RECORDS and len(caught) == 1
    assert caught[0].startswith(f"{path}:3: left out a cut line a later write ended with the mark, read as a write "
                                "a crash cut: ")


# --- DESIGN and CHANGELOG -------------------------------------------------------------------------------------------

def test_v1_952_s_read_is_restated_at_v1_961_and_keeps_its_other_sentences():
    bullet = read_bullet("- v1.952 a torn last line (row LOG2; ")
    assert bullet.count(SENTENCE_952) == 1
    assert ("read as a write in progress: <the JSON error>`. " + SENTENCE_952 + " Every other bad line raises "
            "v1.951's `ValueError` as before: ") in bullet
    assert bullet.replace(" " + SENTENCE_952, "", 1) == READ_952_AT_V1_960
    assert bullet.endswith("(restated at v1.957, row LOG2d).")


def test_v1_954_s_read_is_restated_at_v1_961_and_keeps_its_other_sentences():
    bullet = read_bullet("- v1.954 a cut line a later write ended (row LOG4; ")
    assert bullet.count(SENTENCE_954) == 1
    assert ("refused when it is JSON but no object. " + SENTENCE_954 + " A line that is no JSON, has a line end and "
            "holds no mark is refused by its number as at v1.953") in bullet
    assert bullet.replace(" " + SENTENCE_954, "", 1) == READ_954_AT_V1_960
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count(RESTATED) == 2 and section_82().count(RESTATED) == 2


def test_design_8_2_states_v1_961():
    # named test_design_8_2_ends_with_v1_961 until v1.962 (row LOG5b), whose item follows it
    lines = section_82().split("\n")
    head = [i for i, text in enumerate(lines) if text.startswith("- v1.961 docs, code and tests (row LOG5a, ")]
    assert len(head) == 1
    subs = []
    for text in lines[head[0] + 1:]:
        if not text.startswith("  - "):
            break
        subs.append(text[4:].split(":", 1)[0])
    assert subs == ["Restated in place", "Code", "Tests (tests/test_monitor_cut_line_utf8_v1_961.py)"]
    assert lines[head[0] - 1] == ("  - Not in this version: reading a gzip-compressed log (row LOG6), which v1.966 "
                                  "reads (restated at v1.966).")  # from v1.966 (row LOG6)
    assert lines[head[0] + len(subs) + 1].startswith("- v1.962 tests (row LOG5b, ")  # from v1.962
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("review iter-902 should-fix 1", "(v1.960's Cut line)", "for a last line cut inside a two-byte character",
                 "v1.960 restated v1.952's Stated limits alone", SENTENCE_952.split(" (restated")[0],
                 SENTENCE_954.split(" (restated")[0], "each marked restated at v1.961, row LOG5a",
                 "Their other sentences keep their bytes", "in a paragraph after its v1.954 one",
                 "No function, record or message changes", "keeps its 93 names", "each left out with one warning"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body


V1_961_LINE = (
    "- v1.961 (2026-12-14): docs, code and tests (8.2, row LOG5a, review iter-902 should-fix 1). `load_logs`' "
    "docstring and DESIGN 8.2 v1.952's and v1.954's Read sub-bullets say that from v1.960 a cut last line or a "
    "marked line whose bytes are not UTF-8 is refused by a `ValueError` naming its line and first bad byte, not "
    "left out, where they said only that such a line that is no JSON is left out. No function, record, message, "
    "README transcript or evidence file changes.")
CLAUSE_V1_961 = (
    "v1.961, docs, code and tests: `load_logs`' docstring and 8.2 v1.952's and v1.954's Read say a cut last line or "
    "a marked one whose bytes are not UTF-8 is refused, not left out, as from v1.960 (row LOG5a)")


def test_the_changelog_holds_v1_961_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_961_and_the_status_line_leads_with_it until v1.962 (row LOG5b),
    # whose line follows it and whose clause leads, then
    # test_the_changelog_holds_v1_961_and_its_clause_comes_second_in_the_status_line until v1.965 (row LOG5i),
    # whose clause pushed v1.960's off, so v1.961's was the line's last, and
    # test_the_changelog_holds_v1_961_and_its_clause_ends_the_status_line until v1.966 (row LOG6), whose clause
    # pushed v1.961's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-242] == V1_961_LINE
    assert changelog[-243].startswith("- v1.960 (2026-12-14): ")
    assert sum(line.startswith("- v1.961 ") for line in changelog) == 1
    assert V1_961_LINE.isascii() and not any(d in V1_961_LINE for d in NO_DASH)
    assert len(V1_961_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.962 (row LOG5b)
    assert "; v1.961, " not in status and "(row LOG5a)" not in status and CLAUSE_V1_961 not in status  # from v1.966 (row LOG6)
    assert "; v1.960, " not in status and "(row LOG5)" not in status  # from v1.965 (row LOG5i)
    assert "; v1.956, " not in status and "(row LOG2b)" not in status  # v1.961's clause pushed v1.956's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
