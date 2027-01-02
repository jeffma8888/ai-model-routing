"""DESIGN 5.2 v1.1023 (row OUT4b, row OUT4 split): README's `promote` paragraph names `--outcomes` given once per file.

From v1.1022 `promote --outcomes` is given once per file and reads the files in the order given as one stream, so
the files of a rotated outcomes file (`FILE.1`, `FILE.2.gz`, FILE) pair as the one file they were (DESIGN 10
v1.1022), but README's `promote` paragraph named `--outcomes FILE` once. From v1.1023 the paragraph, after its
sentence on pairing on that one hash, says to give `--outcomes` once per file to read the files of a rotated FILE as
one. For room it drops the clause on when a cheaper challenger arises, which DESIGN 5.2 v1.605 states, and joins the
sentence on a chain of promotions to the one on k challengers (SWAPS_V1_1023, GROWN_V1_1023 = -45), so the section
is 29,932 bytes, 68 under its cap, and v1.869's room sentence is restated in place. The README less v1.1023's words
is v1.1022's byte for byte (without_v1_1023), and every README transcript keeps its bytes. A docs slice: no package
module changes.
"""

import hashlib
import re
from pathlib import Path

from model_routing import cli
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import (CHEAP_CUT_V1_1023, DROPPED_V1_1023, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, HASH_END_V1_1023, LINKS_B7B2D24,
                              README_SHA256_V1_1009, README_SHA256_V1_1022, ROTATED_V1_1023, SWAPS_V1_1023, lost_links,
                              without_v1_1010, without_v1_1023)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_1022, SECTION_V1_1023, ROOM_V1_1023 = 29_977, 29_932, 68
PROMOTE_LEAD = "Judge a challenger route against the current one only on the items both were graded on. "
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"


def _read(path):
    return path.read_text(encoding="utf-8")


def _bytes(words):
    return len(words.encode("utf-8"))


def _paragraph(text, lead):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(lead)]
    return found


# --- the README words -------------------------------------------------------------------------------------------

def test_the_promote_paragraph_names_the_repeat_after_its_sentence_on_one_hash():
    text = _read(README)
    para, before = _paragraph(text, PROMOTE_LEAD), _paragraph(without_v1_1023(text), PROMOTE_LEAD)
    assert para.count(HASH_END_V1_1023 + ROTATED_V1_1023 + " The bar must admit the challenger first, or it exits 3.") == 1
    assert before.count(HASH_END_V1_1023 + " The bar must admit the challenger first, or it exits 3.") == 1
    assert text.count(ROTATED_V1_1023) == 1 and "once per file" not in without_v1_1023(text)
    # the paragraph's command still names one `--outcomes FILE`, and the sentence names the repeat and the rotation
    assert para.count("`model-routing promote --task T --challenger ROUTE --margin M --outcomes FILE`") == 1
    for words in ("Give `--outcomes` once per file", "the files of a rotated FILE", "(`FILE.1`, `FILE.2.gz`, FILE)",
                  "as one."):
        assert ROTATED_V1_1023.count(words) == 1, words


def test_the_sentence_names_the_repeat_as_promote_s_parser_and_help_take_it():
    parser = cli._build_parser()
    args = parser.parse_args(["promote", "--task", "t", "--challenger", "c", "--margin", "0.02",
                              "--outcomes", "FILE.1", "--outcomes", "FILE.2.gz", "--outcomes", "FILE"])
    assert args.outcomes == ["FILE.1", "FILE.2.gz", "FILE"]
    help_text = " ".join(parser._subparsers._group_actions[0].choices["promote"].format_help().split())
    assert "give --outcomes once per file to read the files of a rotated one together" in help_text
    design = _read(DESIGN)
    ten = design.split("\n## 10. ", 1)[1].split("\n## 11. ", 1)[0]
    assert ten.count("pair as the one file they were") == 1
    assert ten.count("is read as its plain twin (8.2 v1.966)") == 1


def test_the_dropped_clause_is_stated_where_design_5_2_states_it():
    text, design = _read(README), _read(DESIGN)
    then = without_v1_1023(text)
    assert CHEAP_CUT_V1_1023 not in text and then.count(CHEAP_CUT_V1_1023) == 1
    para, para_then = _paragraph(text, PROMOTE_LEAD), _paragraph(then, PROMOTE_LEAD)
    assert para.count("pass its two maps to `paired_promotion`; for k challengers on one file pass `--alpha` 0.05/k.") == 1
    assert para_then.count("`paired_promotion`. " + CHEAP_CUT_V1_1023 + "; for k challengers on one file ") == 1
    assert [(cut, head) for cut, head, _ in DROPPED_V1_1023] == [(CHEAP_CUT_V1_1023, "### 5.2 ")]
    for cut, head, phrase in DROPPED_V1_1023:
        part = design.split("\n" + head, 1)[1].split("\n### ", 1)[0]
        [v1_605] = [x for x in part.split("\n") if x.startswith("- v1.605 README and note (row GATE1d): ")]
        assert v1_605.count(phrase) == 1 and ITEM.count(phrase) == 1 and part.count(phrase) == 2, phrase
    # the paragraph keeps its pointer and its lesson link, and no link target of the section is lost
    assert para.count("(`DESIGN.md` 4.7 and 10)") == 1 and para.endswith(
        "([production lessons](research/production-lessons.md#switch-models-only-on-locked-data-and-a-significant-result))")
    assert lost_links(text) == [] and LINKS_B7B2D24


def test_only_the_stated_words_changed():
    assert [len(s) for s in SWAPS_V1_1023] == [2, 2]
    (h_old, h_new), (c_old, c_new) = SWAPS_V1_1023
    assert h_new == h_old.replace(HASH_END_V1_1023, HASH_END_V1_1023 + ROTATED_V1_1023, 1) != h_old
    assert c_old.replace(". " + CHEAP_CUT_V1_1023 + ";", ";", 1) == c_new != c_old
    assert GROWN_V1_1023 == _bytes(ROTATED_V1_1023) - (_bytes(CHEAP_CUT_V1_1023) + 2)  # the cut, its ". " and ";" for ";"
    assert GROWN_V1_1023 == 106 - (149 + 2) == -45
    for words in (ROTATED_V1_1023, CHEAP_CUT_V1_1023):
        assert words.isascii() and not any(d in words for d in NO_DASH)


def test_the_section_holds_the_stated_bytes():
    text = _read(README)
    assert size(without_v1_1023(text), PRODUCTION) == SECTION_V1_1022
    # from v1.1032 (row DOC114) less GROWN_V1_1032, step 9's change (tests/test_readme_stale_lock_words_v1_1032.py)
    assert size(text, PRODUCTION) - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_1022 + GROWN_V1_1023 == SECTION_V1_1023
    assert size(text, PRODUCTION) <= PRODUCTION_CAP
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_1023 == ROOM_V1_1023 and PRODUCTION_CAP_V1_629 == 30_000


def test_the_readme_less_v1_1023_has_v1_1022_s_bytes_and_every_transcript_its_own():
    text = _read(README)
    assert hashlib.sha256(without_v1_1023(text).encode("utf-8")).hexdigest() == README_SHA256_V1_1022
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_1023(text)) != []
    assert _bytes(text) - _bytes(without_v1_1023(text)) == GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077  # with v1.1032's (row DOC114)
    # without_v1_1010 reads through without_v1_1023, so it still gives v1.1009's bytes
    assert hashlib.sha256(without_v1_1010(text).encode("utf-8")).hexdigest() == README_SHA256_V1_1009


def test_without_v1_1023_returns_a_text_without_the_words_as_it_is():
    text = _read(README)
    assert without_v1_1023(without_v1_1023(text)) == without_v1_1023(text) != text
    assert without_v1_1023("no such words") == "no such words"


# --- DESIGN, CHANGELOG and the Status line ------------------------------------------------------------------------

ITEM = '- v1.1023 README rotated outcomes (row OUT4b, row OUT4 split; 5.2 v1.605, v1.869 and v1.1010, 10 v1.603 and v1.1022): from v1.1022 `promote --outcomes` is given once per file and reads the files in the order given as one stream, so the files of a rotated outcomes file pair as the one file they were (10 v1.1022), but README\'s `promote` paragraph named `--outcomes FILE` once, so a team found the repeat only in `promote --help` and 10, and the section had 23 bytes of room (v1.1010). From v1.1023 the paragraph, after its sentence on pairing on that one hash, says: "Give `--outcomes` once per file to read the files of a rotated FILE (`FILE.1`, `FILE.2.gz`, FILE) as one." For room the paragraph drops "Under `cost_effective` the primary is already the cheapest passing route, so a cheaper challenger arises under `cost_blind` or on a `retry_same` task", which v1.605\'s item (above) states ("under `cost_effective` the primary is the cheapest passing route, so a cheaper challenger arises under `cost_blind` or on a `retry_same` task"), and the sentence on a chain of promotions and the one on k challengers become one sentence joined by a semicolon, a change of words with no fact dropped. So the section is 29,932 bytes, 68 under its cap, and v1.869\'s room sentence (above) is restated in place. Stated limits: the sentence names neither the order rule, the bad record\'s file name nor the plain twin a gzip-compressed file is read as, which 10 v1.1022 gives; it shows a compressed file only by the name `FILE.2.gz`. No package module, README transcript or evidence file changes. Tests: tests/test_readme_promote_rotated_v1_1023.py.'
LINE = "- v1.1023 (2026-12-18): docs and tests (5.2, 10, row OUT4b, row OUT4 split). README's `promote` paragraph in `## Running it in production` says to give `--outcomes` once per file to read the files of a rotated FILE (`FILE.1`, `FILE.2.gz`, FILE) as one, as `promote --help` and 10 v1.1022 say; for room it drops a clause on when a cheaper challenger arises, which 5.2 v1.605 states. No package module, README transcript or evidence file changes."
CLAUSE = "v1.1023, docs and tests: README's `promote` paragraph says to give `--outcomes` once per file to read the files of a rotated outcomes file as one, and for room drops a clause DESIGN 5.2 states (row OUT4b)"


def test_design_5_2_states_v1_1023_after_v1_1010_and_restates_the_room():
    design = _read(DESIGN)
    lines = design.split("\n")
    [at] = [i for i, line in enumerate(lines) if line == ITEM]
    assert lines[at - 1].startswith("- v1.1010 README stale lock options (row CAL7c, ")
    assert lines[at + 1].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 2].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 3].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 4].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 5].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 6].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    five2 = design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    assert five2.count(ITEM) == 1 and ITEM.count(ROTATED_V1_1023.strip()) == 1 and ITEM.count(CHEAP_CUT_V1_1023) == 1
    assert ITEM.endswith(" Tests: tests/test_readme_promote_rotated_v1_1023.py.") and ITEM.isascii()
    assert ITEM.count("`") % 2 == 0 and _bytes(ITEM) <= 6_000 and not any(d in ITEM for d in NO_DASH)
    assert ITEM.count(f"So the section is {SECTION_V1_1023:,} bytes, {ROOM_V1_1023} under its cap, and v1.869's "
                      "room sentence (above) is restated in place.") == 1
    assert sum(x.startswith("- v1.1023 ") for x in lines) == 1
    assert design.count("Room, as of v1.") == 1 and "Room, as of v1.1010: " not in design
    # v1.1023's room sentence held until v1.1032 (row DOC114) restated it with its own figures
    # (tests/test_readme_stale_lock_words_v1_1032.py)
    assert "Room, as of v1.1023: " not in design and design.count("Room, as of v1.1041: ") == 1


def test_design_10_v1_1022_names_the_version_that_adds_the_readme_words():
    ten = _read(DESIGN).split("\n## 10. ", 1)[1].split("\n## 11. ", 1)[0]
    assert ten.count("README is unchanged too to v1.1022: `promote --help` names the repeat, and README's `promote` "
                     "paragraph, in `## Running it in production`, names it from v1.1023, by 5.2 v1.1023 (row "
                     "OUT4b).") == 1
    assert "names it when room is made" not in ten and "whose 29,977 bytes leave 23" not in ten


def test_the_changelog_holds_v1_1023_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1023_and_the_status_line_leads_with_it until v1.1024 (row CAL10b),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1023_and_its_clause_comes_second_in_the_status_line until v1.1028 (row ARGS2),
    # whose clause pushed v1.1023's off
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    assert changelog[-178] == LINE
    assert changelog[-179].startswith("- v1.1022 (2026-12-18): ")
    assert changelog[-177].startswith("- v1.1024 (2026-12-18): ")  # from v1.1024 (row CAL10b)
    assert sum(x.startswith("- v1.1023 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = _read(DESIGN).split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1023, " not in status and "(row OUT4b)" not in status  # from v1.1028
    assert "; v1.1018, " not in status and "(row CAL9c)" not in status  # v1.1023's clause pushed v1.1018's off
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029 (row CAL10e)
    assert "; v1.1022, " not in status and "(row OUT4)" not in status  # from v1.1027 (row CAL10a)
    assert "; v1.1021, " not in status and "(row OUT3)" not in status  # from v1.1026 (row CAL10d)
    assert "; v1.1020, " not in status and "(row ARGS1)" not in status  # from v1.1025 (row CAL10c)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
