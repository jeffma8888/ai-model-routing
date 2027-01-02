"""DESIGN 8.3 v1.989 (row DOC108, review iter-937 should-fix 2 and nit 3): docs and tests.

At v1.988 the first sentence of DESIGN 10 v1.939 named `report` and `opportunities` as the commands that put a
refused record's log file and line before its message, while from v1.988 `drift`, `select --window` and `pairs` put
it on a refusal by `audited_results` or `shadow_pairs` too (8.3 v1.988's CLI). And `audited_results`' docstring said
its v1.988 refusal is made at its place, beside its v1.632 check, whose `record <position>` counts from 1, with no
word that this place counts from 0. From v1.989 10 v1.939 gains one sentence after its first, and the docstring one
sentence after its v1.988 one; no function, message or output changes.

From v1.990 (row CAL1) v1.990's CHANGELOG line follows v1.989's and its Status clause leads, so the Status test says
v1.989's clause comes second; v1.990's items are in 4.3 and 10, so 8.3 still ends with v1.989's.

From v1.991 (row DOC109) v1.991's 8.3 item follows v1.989's, so the spec test reads v1.989's item up to the next.

From v1.992 (row DOC110) two other sentences of 10 v1.939 and this file's Tests bullet are restated in place, so
the v1.988 pin puts the two sentences back to their v1.991 words before it hashes the item.
"""

import contextlib
import hashlib
import io
from datetime import date
from pathlib import Path

import pytest

from model_routing import audited_results
from model_routing.cli import main
from test_reader_attempt_outcome_v1_988 import COMMANDS, _audits
from test_record_place_docs_v1_992 import NEW_HOW, NEW_MESSAGE, OLD_HOW, OLD_MESSAGE

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
TODAY = date(2026, 12, 16)

SENTENCE = (
    " From v1.988 (8.3 v1.988) `drift`, `select --window` and `pairs` put the same prefix on a record that "
    "`audited_results` or `shadow_pairs` refuses by v1.987's rule, one v1.598's filter keeps that holds no "
    "`outcome`, as `error: <path>:<line number>: record <place> (call_id <call_id>): outcome is missing, so it is no "
    "attempt record`, the message after the prefix v1.987's byte for byte (restated at v1.989, row DOC108, where this "
    "item named `report` and `opportunities` alone).")
FIRST_END = "as `load_records` names a bad line (8.2)."
# sha256 of 10 v1.939's item as v1.988 committed it (5,317 bytes), so every other sentence is pinned as it was
V1_988_ITEM_SHA256 = "f27061ab4d77fb6efed36f98303e178dbd0c8a6a439e83e77a05574178332c41"


def _item():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, line in enumerate(lines) if line.startswith("  - v1.939 the log file and line of a record ")]
    return lines[at]


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=TODAY)
    return code, out.getvalue(), err.getvalue()


# --- DESIGN 10 v1.939 ------------------------------------------------------------------------------------------------

def test_design_10_v1_939_names_the_three_commands_right_after_its_first_sentence():
    item = _item()
    assert item.count(SENTENCE) == 1
    assert item.index(FIRST_END) + len(FIRST_END) == item.index(SENTENCE)
    assert item[item.index(SENTENCE) + len(SENTENCE):].startswith(" So a team that reads several logs goes straight ")
    assert item.isascii() and not any(d in item for d in NO_DASH) and len(item.encode("utf-8")) <= 6_000


def test_every_other_sentence_of_the_item_is_as_at_v1_988():
    item = _item()
    assert item.count(NEW_MESSAGE) == 1 and item.count(NEW_HOW) == 1  # from v1.992 (row DOC110)
    before = item.replace(NEW_MESSAGE, OLD_MESSAGE, 1).replace(NEW_HOW, OLD_HOW, 1).replace(SENTENCE, "", 1)
    assert len(before.encode("utf-8")) == 5_317
    assert hashlib.sha256(before.encode("utf-8")).hexdigest() == V1_988_ITEM_SHA256


@pytest.mark.parametrize("command", ["drift", "select-window", "pairs"])
def test_the_sentence_s_error_line_is_what_each_command_prints(tmp_path, command):
    path = tmp_path / "empty.jsonl"
    path.write_text("{}\n", encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    code, stdout, stderr = run(COMMANDS[command](str(path), str(_audits(tmp_path)), out))
    start = SENTENCE.index("`error: ") + 1
    template = SENTENCE[start:SENTENCE.index("`", start)]
    expected = (template.replace("<path>", str(path)).replace("<line number>", "1").replace("<place>", "0")
                .replace("<call_id>", "None"))
    assert (code, stdout, stderr) == (2, "", expected + "\n")


# --- audited_results' docstring --------------------------------------------------------------------------------------

def test_the_docstring_says_the_place_counts_from_0():
    doc = " ".join(audited_results.__doc__.split())
    v1_988 = ("From v1.988 (row REC14a) a record v1.598's filter keeps that holds no ``outcome`` is refused at its "
              "place, as ``report`` refuses it from v1.987 (DESIGN 8.3 v1.988).")
    v1_989 = ("That place counts the records given from 0, as ``report``'s does, while the check of a record that is "
              "no mapping, made first, counts them from 1 (DESIGN 8.3 v1.989, row DOC108).")
    assert doc.count(v1_988 + " " + v1_989) == 1
    assert doc.endswith(v1_989)


def test_the_two_checks_name_the_second_record_as_2_and_as_1():
    with pytest.raises(ValueError) as raised:
        audited_results([{}, 5], {})
    assert str(raised.value) == "record 2 must be a mapping, got 5"
    with pytest.raises(ValueError) as raised:
        audited_results([{"outcome": "ok"}, {}], {})
    assert str(raised.value) == "record 1 (call_id None): outcome is missing, so it is no attempt record"


# --- the spec, CHANGELOG and Status lines ----------------------------------------------------------------------------

def section(start, stop):
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index(start):text.index(stop)]


def test_design_8_3_holds_v1_989_after_v1_988():
    # named test_design_8_3_ends_with_v1_989_after_v1_988 until v1.991 (row DOC109), whose item follows it
    lines = section("### 8.3 ", "## 9. ").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.989 docs and tests (row DOC108, review iter-937 should-fix 2 and nit 3; 8.3 v1.632 "
                            "and v1.988, 10 v1.939): ")]
    assert len(head) == 1
    head = head[0]
    stop = next(i for i in range(head + 1, len(lines)) if not lines[i].startswith("  - "))
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:stop]]
    assert subs == ["Restated in place", "Docstring", "Unchanged", "Tests (tests/test_record_place_docs_v1_989.py)"]
    assert lines[head + 1 + len(subs)].startswith("- v1.991 ")  # from v1.991 (row DOC109), whose item follows it
    assert lines[head - 1].startswith("  - Not in this version: `pair_results` (v1.613, v1.614 and v1.621)")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    for word in ("at v1.988 10 v1.939's first sentence named `report` and `opportunities`",
                 "whose `record <position>` counts from 1, with no word that this place counts from 0",
                 "10 v1.939 gains one sentence after its first", "marked restated at v1.989",
                 "every other sentence of the item is as at v1.988",
                 "`audited_results([{}, 5], {})` raises `record 2 must be a mapping, got 5`",
                 "`audited_results([{\"outcome\": \"ok\"}, {}], {})` raises `record 1 (call_id None): outcome is "
                 "missing, so it is no attempt record`",
                 "`shadow_pairs`' docstring, whose v1.988 sentence says `at its place` too",
                 "`model_routing.__all__` is unchanged"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


LINE = (
    "- v1.989 (2026-12-16): docs and tests (8.3, 10, row DOC108, review iter-937 should-fix 2 and nit 3). DESIGN 10 "
    "v1.939 says that from v1.988 `drift`, `select --window` and `pairs` put a refused record's file and line before "
    "its message too, where it named `report` and `opportunities` alone, and `audited_results`' docstring says the "
    "place of its v1.988 refusal counts from 0, beside its 1-based check of a record that is no mapping. Only a "
    "docstring of the package changes, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.989, docs and tests: DESIGN 10 v1.939 says `drift`, `select --window` and `pairs` put a refused record's file "
    "and line before its message too, as `report` and `opportunities` do, and `audited_results`' docstring says the "
    "place of its v1.988 refusal counts from 0 (row DOC108)")


def test_the_changelog_holds_v1_989_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_989_and_the_status_line_leads_with_it until v1.990 (row CAL1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_989_and_its_clause_comes_second_in_the_status_line until v1.993 (row DOC111),
    # whose clause pushed v1.988's off, so v1.989's was the line's last, and
    # test_the_changelog_holds_v1_989_and_its_clause_ends_the_status_line until v1.994 (row CAL3), whose clause
    # pushed v1.989's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-216] == LINE
    assert changelog[-217].startswith("- v1.988 (2026-12-16): ")
    assert sum(x.startswith("- v1.989 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.989, " not in status and "(row DOC108)" not in status and CLAUSE not in status  # from v1.994
    assert "; v1.984, " not in status and "(row TASK1)" not in status  # v1.989's clause pushed v1.984's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
