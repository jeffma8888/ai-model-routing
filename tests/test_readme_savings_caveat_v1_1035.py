"""DESIGN 5.2 v1.1035 (row DOC116, review iter-998 should-fix 1): README's savings sentence holds a short caveat.

From v1.1010 to v1.1034 README's sentence on `report --opportunities` (5.2 v1.654) said nothing of what building a
route costs, and v1.1034 said why it left that to 8.3. From v1.1035 `--target-cost-per-call USD` ranks the tasks by
the daily saving, before build cost (SWAPS_V1_1035, 12 bytes more), and the record-format paragraph (v1.927) says
`every key an attempt or budget record may hold` for `every key an attempt record or a budget record may hold`
(9 bytes fewer), a change of words with no fact dropped, so the section is 29,998 of its 30,000-byte cap. The README
less v1.1035's words is v1.1034's byte for byte (without_v1_1035), and every README transcript keeps its bytes.
A docs slice: no package module changes. It runs no process, as a file that calls hashlib.sha256 (DESIGN 4.3 v1.715).
"""

import hashlib
import re
from pathlib import Path

from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, size
from test_readme_trim import (FORMAT_V1_1034, FORMAT_V1_1035, GROWN_V1_1035, README_SHA256_V1_1034, SAVE_END_V1_1010,
                              SAVE_V1_1034, SAVE_V1_1035, SWAPS_V1_1035, without_v1_1032, without_v1_1035)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_1034, SECTION_V1_1035, ROOM_V1_1035 = 29_995, 29_998, 2
SAVE_LEAD = "A log also shows where a cheaper route, such as a procedure or a model of your own, would save most: "
FORMAT_LEAD = "A store that loads the log (a warehouse table or a dashboard) builds its schema from the record format: "
TRANSCRIPT = re.compile(r"```text\n\$ model-routing .*?\n```", re.S)
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"

ITEM = (
    "- v1.1035 README savings caveat restored (row DOC116, review iter-998 should-fix 1; 5.2 v1.654, v1.869, v1.927, "
    "v1.1010 and v1.1034, 8.1 v1.658, 8.3 v1.645): from v1.1035 the sentence on `report --opportunities` (v1.654) "
    "says again, in a short form, the caveat v1.1010 cut for room: `--target-cost-per-call USD` ranks the tasks `"
    + SAVE_V1_1035 + "`, where v1.1010 to v1.1034 said `" + SAVE_V1_1034 + "`, so a README reader meets in the "
    "sentence itself that a saving sets nothing against what building the route costs. `before build cost` names "
    "building alone; the sentence still ends by pointing to `DESIGN.md` 8.3, whose v1.645 Hypothetical sub-bullet "
    "gives the whole caveat, training, hosting or building. The clause is 12 bytes longer, the reworded form "
    "v1.1034's item (above) names. For room the paragraph on the record format (v1.927) says `" + FORMAT_V1_1035
    + "` where it said `" + FORMAT_V1_1034 + "`, 9 bytes shorter, a change of words with no fact dropped, as both "
    "records are still named (8.1 v1.658). So `## Running it in production` goes from 29,995 to 29,998 bytes of its "
    "30,000-byte cap (v1.629), 2 bytes of room, as v1.869's room sentence (above) now says. Earlier words: v1.1034's "
    "item says README leaves the caveat to 8.3 and that a README reader meets it only there; from v1.1035 README's "
    "sentence holds the short form, so those words hold for v1.1034 alone. `report --help`, `opportunities`' "
    "docstring and the command's output are unchanged. No package module, README transcript or evidence file "
    "changes. Tests: tests/test_readme_savings_caveat_v1_1035.py."
)
LINE = (
    "- v1.1035 (2026-12-18): docs and tests (5.2, row DOC116, review iter-998 should-fix 1). README's sentence on "
    "`report --opportunities` ranks the tasks by the daily saving, before build cost, restoring in a short form the "
    "caveat v1.1010 cut; for room the record-format paragraph says `an attempt or budget record` for `an attempt "
    "record or a budget record`, so the section is 29,998 of its 30,000 bytes. No function, output or README "
    "transcript changes."
)
# v1.1035's clause as the Status line held it from v1.1035 to v1.1039, its appositive kept: the clause left that
# line at v1.1040 (row STATS1d) before row DOC118 (review iter-1001 should-fix 5) could word it as the CHANGELOG
# line is, so no pin of it moved
CLAUSE = (
    "v1.1035, docs and tests: README's `report --opportunities` sentence ranks the tasks by the daily saving before "
    "build cost, a short form of the caveat v1.1010 cut, with 9 bytes freed from the record-format paragraph "
    "(row DOC116)"
)


def _read(path):
    return path.read_text(encoding="utf-8")


def _line(text, lead):
    [found] = [x for x in text.split("\n") if x.startswith(lead)]
    return found


def _subsection(design, head, nxt):
    return design.split("\n" + head, 1)[1].split("\n" + nxt, 1)[0]


# --- the 5.2 item -------------------------------------------------------------------------------------------------

def test_design_5_2_states_v1_1035_after_v1_1034():
    design = _read(DESIGN)
    lines = design.split("\n")
    [at] = [i for i, line in enumerate(lines) if line == ITEM]
    assert lines[at - 1].startswith("- v1.1034 README savings caveat (row DOC115, ")
    assert lines[at + 1].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 2].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 3].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert _subsection(design, "### 5.2 ", "### 5.3 ").count(ITEM) == 1
    assert sum(x.startswith("- v1.1035 ") for x in lines) == 1
    assert ITEM.isascii() and ITEM.count("`") % 2 == 0 and not any(d in ITEM for d in NO_DASH)
    assert len(ITEM.encode("utf-8")) <= 6_000


# --- the two README swaps -----------------------------------------------------------------------------------------

def test_the_savings_sentence_ranks_by_the_daily_saving_before_build_cost():
    text = _read(README)
    sentence, then = _line(text, SAVE_LEAD), _line(without_v1_1035(text), SAVE_LEAD)
    assert sentence.count("`--target-cost-per-call USD` ranks the tasks " + SAVE_V1_1035 + "; ") == 1
    assert SAVE_V1_1034 not in text and then.count(SAVE_V1_1034) == 1
    assert sentence == then.replace(SAVE_V1_1034, SAVE_V1_1035, 1) != then
    # the caveat names building alone; the sentence still points to 8.3, which gives training and hosting too
    assert text.count("before build cost") == 1 and "training, hosting or building" not in text
    assert sentence.endswith(SAVE_END_V1_1010 + " (`DESIGN.md` 8.3 and 10).")
    eight3 = _subsection(_read(DESIGN), "### 8.3 ", "### 8.4 ")
    [bullet] = [x for x in eight3.split("\n") if x.startswith("  - Hypothetical: `saving_per_day_usd` ")]
    assert bullet.count("nothing is set against what training, hosting or building that route costs") == 1
    assert ITEM.count("so a README reader meets in the sentence itself that a saving sets nothing against what "
                      "building the route costs") == 1


def test_the_record_format_paragraph_frees_nine_bytes_with_both_records_named():
    text = _read(README)
    para, then = _line(text, FORMAT_LEAD), _line(without_v1_1035(text), FORMAT_LEAD)
    assert para.count("two tables list " + FORMAT_V1_1035 + ", and a record holds no other key (`DESIGN.md` 8.1).") == 1
    assert FORMAT_V1_1034 not in text and then.count(FORMAT_V1_1034) == 1
    assert para == then.replace(FORMAT_V1_1034, FORMAT_V1_1035, 1) != then
    # no fact dropped: both kinds of record are still named, and 8.1 names both
    assert para.count("an attempt or budget record") == 1
    eight1 = _subsection(_read(DESIGN), "### 8.1 ", "### 8.2 ")
    assert eight1.count("- v1.598 budget records (row B1e, ") == 1 and eight1.count("- v1.658 the record format (row LOG1): ") == 1


def test_the_swaps_grow_the_section_by_three_bytes_to_two_under_its_cap():
    assert [len(n.encode("utf-8")) - len(o.encode("utf-8")) for o, n in SWAPS_V1_1035] == [12, -9]
    assert GROWN_V1_1035 == 3
    text = _read(README)
    assert size(text, PRODUCTION) == SECTION_V1_1035 == SECTION_V1_1034 + GROWN_V1_1035
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_1035 == ROOM_V1_1035 and PRODUCTION_CAP_V1_629 == 30_000
    assert size(without_v1_1035(text), PRODUCTION) == SECTION_V1_1034
    assert _read(DESIGN).count(f"Room, as of v1.1041: `## Running it in production` is {SECTION_V1_1035:,} of its "
                               f"{PRODUCTION_CAP:,}-byte cap (v1.1041), {ROOM_V1_1035 + PRODUCTION_CAP - PRODUCTION_CAP_V1_629:,} bytes of room") == 1
    assert "Room, as of v1.1032: " not in _read(DESIGN)


def test_the_readme_less_v1_1035_s_words_is_v1_1034_s_byte_for_byte():
    text = _read(README)
    assert hashlib.sha256(without_v1_1035(text).encode("utf-8")).hexdigest() == README_SHA256_V1_1034
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_1035(text)) != []
    # without_v1_1032 reads through without_v1_1035, so it still undoes v1.1032 on v1.1034's bytes
    assert without_v1_1032(text) == without_v1_1032(without_v1_1035(text))


def test_without_v1_1035_returns_a_text_without_the_words_as_it_is():
    text = _read(README)
    assert without_v1_1035(without_v1_1035(text)) == without_v1_1035(text) != text
    assert without_v1_1035("no such words") == "no such words"


# --- v1.1034's words, now history -------------------------------------------------------------------------------

def test_v1_1034_s_item_stays_and_v1_1035_names_its_words_as_earlier():
    design = _read(DESIGN)
    [v1034] = [x for x in design.split("\n") if x.startswith("- v1.1034 README savings caveat (row DOC115, ")]
    assert v1034.count("so a README reader meets the caveat only there") == 1
    assert ITEM.count("Earlier words: v1.1034's item says README leaves the caveat to 8.3 and that a README reader "
                      "meets it only there; from v1.1035 README's sentence holds the short form, so those words hold "
                      "for v1.1034 alone.") == 1


# --- CHANGELOG and the Status line --------------------------------------------------------------------------------

def test_the_changelog_holds_v1_1035_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1035_and_the_status_line_leads_with_it until v1.1036 (row ARGS3),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1035_and_its_clause_comes_second_in_the_status_line until v1.1040 (row STATS1d),
    # whose clause pushed v1.1035's off
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    assert changelog[-166] == LINE
    assert changelog[-167].startswith("- v1.1034 (2026-12-18): ")
    assert changelog[-165].startswith("- v1.1036 (2026-12-18): ")  # from v1.1036 (row ARGS3)
    assert sum(x.startswith("- v1.1035 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    # review iter-999 nit 1: the short form is the caveat the line restores, not `before build cost`'s appositive;
    # counted in CHANGELOG.md, not in LINE, which the file alone can change (row DOC118, review iter-1001
    # should-fix 5)
    text = _read(CHANGELOG)
    assert text.count("before build cost, restoring in a short form the caveat v1.1010 cut;") == 1
    assert "before build cost, a short form" not in text  # review iter-1014 nit 2: any appositive of that form
    status = _read(DESIGN).split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1035, " not in status and "(row DOC116)" not in status  # from v1.1040 (row STATS1d)
    assert "; v1.1031, " not in status and "(row STATS2)" not in status  # from v1.1036 (row ARGS3)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
    assert re.fullmatch(r"Status: v1\.1200, 2027-01-02 \(.*\)", status)  # from v1.1200 (row STATSKEY1)
