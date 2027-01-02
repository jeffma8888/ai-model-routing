"""DESIGN 5.2 v1.1041 (row DOC117, SCOUT iter 1000): `## Running it in production` gets a higher cap.

At v1.1035 the section was 29,998 of v1.629's 30,000-byte cap, 2 bytes of room, so a version that changed what a
step tells an operator first had to cut words elsewhere. From v1.1041 the cap is 32,000 bytes (PRODUCTION_CAP), the
section's 29,998 plus 2,002 of room, three paragraphs of at most 600 bytes with their blank lines and 196 bytes of
clauses; v1.629's figure stays as PRODUCTION_CAP_V1_629, which the tests of the versions under it read. No README
text changes, so README.md keeps v1.1040's bytes (README_SHA256_V1_1040) and every transcript its bytes; v1.869's
room sentence is restated in place. A docs slice: no package module changes.
"""

import hashlib
from pathlib import Path

from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, cap_problems, padded, size

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_1041, ROOM_V1_1041, PARAGRAPH, BLANK = 29_998, 2_002, 600, 2
# README.md at v1.1040 (a2113bba), which v1.1041 leaves byte for byte (`shasum -a 256 README.md`)
README_SHA256_V1_1040 = "b0bb3927a49f9c227c9bc927382daf3245c6caf9cfece97140f8bab336374fea"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"

ITEM = ("- v1.1041 README cap raised (row DOC117, SCOUT iter 1000; 5.2 v1.629, v1.680, v1.690, v1.724, v1.752, "
        "v1.869, v1.1034 and v1.1035): `## Running it in production` is at most 32,000 bytes by the 12.8 measure "
        "(v1.335), where v1.629's cap held it to 30,000 from v1.629 to v1.1040. The reason: at v1.1035 the "
        "section was 29,998 bytes, 2 bytes of room, so a later version that changes what a step tells an operator"
        " first has to find words to cut elsewhere with no fact dropped, as v1.1034's item found 5 bytes of room,"
        " too few for either short form of the savings caveat, and v1.1035 freed 9 bytes from the paragraph on "
        "the record format to fit 12. The figure: the section's 29,998 bytes plus 2,002 of room, a round figure "
        "that holds three paragraphs of at most 600 bytes with their blank lines, the size v1.680, v1.690 and "
        "v1.724 each add, 1,806 bytes, and 196 bytes of clauses. v1.629's rule stands under the new figure: a "
        "later version whose text does not fit trims an older paragraph of the section or moves its detail to "
        "this file, and only a version that states its reason raises the cap again, as v1.752 did for `## Route "
        "each step of a workflow`. No README text changes, so the section keeps its 29,998 bytes and v1.869's "
        "room sentence (above) is restated in place, its cap and room moved by this version. Earlier words: "
        "v1.629's item and each item that gives the section's room under a 30,000-byte cap state the cap of their"
        " versions and hold for them. The tests keep v1.629's figure as `PRODUCTION_CAP_V1_629`, and "
        "`PRODUCTION_CAP` is 32,000 from this version (tests/test_readme_production.py). No package module, "
        "README transcript or evidence file changes. Tests: tests/test_readme_cap_v1_1041.py.")
OLD_ROOM = ("Room, as of v1.1035: `## Running it in production` is 29,998 of its 30,000-byte cap (v1.629), 2 bytes of"
            " room, which the README words of later rows share.")
NEW_ROOM = ("Room, as of v1.1041: `## Running it in production` is 29,998 of its 32,000-byte cap (v1.1041), 2,002 "
            "bytes of room, which the README words of later rows share.")
CLAUSE = ("v1.1041, docs and tests: `## Running it in production` may hold 32,000 bytes, where v1.629's cap held it"
          " to 30,000 and left 2 bytes of room, so a change to a production step need not first cut words elsewhere"
          " (row DOC117)")
LINE = ("- v1.1041 (2026-12-19): docs and tests (5.2, row DOC117). `## Running it in production` gets a higher "
        "cap, stated with its reason and figure in DESIGN 5.2, since under v1.629's cap the section had no room "
        "left, so a version that changed what a step tells an operator first had to cut words elsewhere. No "
        "README text, function or output changes.")


def _read(path):
    return path.read_text(encoding="utf-8")


def _five2():
    design = _read(DESIGN)
    return design[design.index("\n### 5.2 "):design.index("\n### 5.3 ")]


def test_the_cap_is_32_000_and_v1_629_s_figure_is_kept():
    text = _read(README)
    assert PRODUCTION_CAP == 32_000 and PRODUCTION_CAP_V1_629 == 30_000
    assert size(text, PRODUCTION) == SECTION_V1_1041 and PRODUCTION_CAP - SECTION_V1_1041 == ROOM_V1_1041
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_1041 == 2
    assert cap_problems(text, PRODUCTION_CAP, PRODUCTION) == []


def test_the_room_holds_three_600_byte_paragraphs_and_196_bytes_of_clauses():
    assert 3 * (PARAGRAPH + BLANK) == 1_806 and ROOM_V1_1041 - 1_806 == 196
    assert 4 * (PARAGRAPH + BLANK) > ROOM_V1_1041


def test_a_section_over_v1_629_s_figure_passes_and_one_byte_over_the_new_cap_fails():
    text = _read(README)
    past_old = padded(text, PRODUCTION, PRODUCTION_CAP_V1_629 + 1 - SECTION_V1_1041)
    assert size(past_old, PRODUCTION) == 30_001 and cap_problems(past_old, PRODUCTION_CAP, PRODUCTION) == []
    at = padded(text, PRODUCTION, ROOM_V1_1041)
    assert size(at, PRODUCTION) == PRODUCTION_CAP and cap_problems(at, PRODUCTION_CAP, PRODUCTION) == []
    over = padded(at, PRODUCTION, 1)
    assert cap_problems(over, PRODUCTION_CAP, PRODUCTION) == [
        f"`{PRODUCTION}` is 32,001 bytes, over its 32,000-byte cap"]


def test_the_readme_less_v1_1075_keeps_v1_1040_s_bytes_so_every_transcript_keeps_its_bytes():
    # named test_the_readme_keeps_v1_1040_s_bytes_so_every_transcript_keeps_its_bytes until v1.1075 (row TAG1b),
    # whose package line is put back by without_v1_1075
    from test_readme_trim import without_v1_1075
    back = without_v1_1075(README.read_text(encoding="utf-8"))
    assert hashlib.sha256(back.encode("utf-8")).hexdigest() == README_SHA256_V1_1040  # from v1.1075 (row TAG1b)


def test_design_5_2_holds_v1_1041_after_v1_1037_and_before_v1_668():
    lines = _five2().split("\n")
    [at] = [i for i, x in enumerate(lines) if x == ITEM]
    assert lines[at - 1].startswith("- v1.1037 the savings note in the output (row OPP3; ")
    assert lines[at + 1].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert _read(DESIGN).count("- v1.1041 ") == 1
    assert ITEM.isascii() and not any(d in ITEM for d in NO_DASH)


def test_the_item_states_the_reason_and_the_figure():
    for words in ("is at most 32,000 bytes by the 12.8 measure (v1.335)",
                  "where v1.629's cap held it to 30,000 from v1.629 to v1.1040",
                  "The reason: at v1.1035 the section was 29,998 bytes, 2 bytes of room",
                  "first has to find words to cut elsewhere with no fact dropped",
                  "the section's 29,998 bytes plus 2,002 of room",
                  "three paragraphs of at most 600 bytes with their blank lines",
                  "1,806 bytes, and 196 bytes of clauses",
                  "only a version that states its reason raises the cap again",
                  "No README text changes",
                  "`PRODUCTION_CAP_V1_629`, and `PRODUCTION_CAP` is 32,000 from this version",
                  "Tests: tests/test_readme_cap_v1_1041.py."):
        assert ITEM.count(words) == 1, words


def test_each_fact_the_reason_cites_is_in_the_item_it_names():
    five2 = _five2().split("\n")

    def item(lead):
        [found] = [x for x in five2 if x.startswith(lead)]
        return found
    v1_1034 = item("- v1.1034 README savings caveat (row DOC115, ")
    assert v1_1034.count("The section has 5 bytes of room under its cap (v1.1032)") == 1
    assert ITEM.count("as v1.1034's item found 5 bytes of room, too few for either short form of the savings "
                      "caveat") == 1
    assert v1_1034.count("so either needs 34 or 7 bytes freed from another paragraph") == 1
    v1_1035 = item("- v1.1035 README savings caveat restored (row DOC116, ")
    assert v1_1035.count("The clause is 12 bytes longer") == 1 and v1_1035.count("9 bytes shorter") == 1
    assert ITEM.count("v1.1035 freed 9 bytes from the paragraph on the record format to fit 12") == 1
    for lead in ("- v1.680 README pair route (row PROD1j; ", "- v1.690 README delegation follow (row DEL2c, ",
                 "- v1.724 README workflows (row CHAIN1g, "):
        assert item(lead).count("one paragraph of at most 600 bytes") == 1, lead
    v1_629 = item("- v1.629 README cap (row PROD1f): ")
    assert v1_629.count("only a version that states its reason raises the cap") == 1
    assert v1_629.count("is at most 30,000 bytes by the 12.8 measure (v1.335)") == 1  # v1.629's item keeps its words


def test_v1_869_s_room_sentence_is_restated_in_place():
    design = _read(DESIGN)
    assert design.count(NEW_ROOM) == 1 and OLD_ROOM not in design
    assert design.count("Room, as of v1.") == 1 and "Room, as of v1.1035: " not in design
    [b869] = [x for x in _five2().split("\n") if x.startswith("- v1.869 README room (row DOC72, ")]
    assert b869.count(NEW_ROOM) == 1
    figures = f"{SECTION_V1_1041:,} of its {PRODUCTION_CAP:,}-byte cap (v1.1041), {ROOM_V1_1041:,} bytes of room"
    assert NEW_ROOM.count(figures) == 1


def test_the_changelog_holds_v1_1041_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1041_and_the_status_line_leads_with_it until v1.1042 (row ARGS3a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1041_and_its_clause_comes_second_in_the_status_line until v1.1045 (row ARGS4b),
    # whose clause made v1.1041's the line's last, and
    # test_the_changelog_holds_v1_1041_and_its_clause_ends_the_status_line until v1.1046 (row OPP3a),
    # whose clause pushed v1.1041's off
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    assert changelog[-160] == LINE
    assert changelog[-161].startswith("- v1.1040 (2026-12-19): ")
    assert changelog[-159].startswith("- v1.1042 (2026-12-19): ")  # from v1.1042 (row ARGS3a)
    assert sum(x.startswith("- v1.1041 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = _read(DESIGN).split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1041, " not in status and "(row DOC117)" not in status  # from v1.1046 (row OPP3a)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1036, " not in status and "(row ARGS3)" not in status
    assert "; v1.1037, " not in status and "(row OPP3)" not in status  # from v1.1042 (row ARGS3a)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
