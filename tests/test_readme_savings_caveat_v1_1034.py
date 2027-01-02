"""DESIGN 5.2 v1.1034 (row DOC115, review iter-965 should-fix 2 and nit 1): why README leaves the savings caveat to 8.3.

From v1.1010 README's sentence on `report --opportunities` (5.2 v1.654) no longer says that each saving is
hypothetical, no return on what training, hosting or building that route costs (SAVE_CUT_V1_1010), and no item said
why. From v1.1034 a 5.2 item says README leaves it to 8.3 v1.645: the sentence gives each saving under a condition
and points to 8.3, whose Hypothetical sub-bullet states the caveat; `report --help` and `opportunities`' docstring
call it a hypothetical, while the command's output has no such note; and the section has 5 bytes of room, where a
short form takes 39 and a reworded clause 12 more, so either needs words freed elsewhere. The item also
restates v1.1010's words that three paragraphs drop words DESIGN states: two do (DROPPED_V1_1010) and the third
drops a lead-in no section states (HOLD_CUT_V1_1010). A docs slice: no README byte and no package module changes.
"""

import re
from pathlib import Path

from model_routing import cli, monitor
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, size
from test_readme_trim import (DROPPED_V1_1010, GROWN_V1_1035, HOLD_CUT_V1_1010, PIN_CUT_V1_1010, SAVE_CUT_V1_1010,
                              SAVE_END_V1_1010, without_v1_1035)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_1032, ROOM_V1_1032 = 29_995, 5
CAVEAT = "; no build cost is set against a saving"
CLAUSE_OLD = "by what each would save a day if a route at that cost served all its calls and cleared the bar"
CLAUSE_NEW = "by the daily saving, before build cost, of a route at that cost serving all its calls and clearing the bar"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"

ITEM = (
    "- v1.1034 README savings caveat (row DOC115, review iter-965 should-fix 2 and nit 1; 5.2 v1.654, v1.869, "
    "v1.1010 and v1.1032, 8.3 v1.645): from v1.1010 the sentence on `report --opportunities` (v1.654) no longer "
    "says that each saving is hypothetical, no return on what training, hosting or building that route costs, and "
    "no item said why README leaves that caveat to 8.3. It stays there, a choice this version makes, not one the "
    "section's room forces. The sentence gives each saving as what a task would save a day `if a route at that cost "
    "served all its calls and cleared the bar`, a condition on the route that says nothing of what building it "
    "costs, and ends by pointing to `DESIGN.md` 8.3, whose v1.645 Hypothetical sub-bullet states the caveat "
    "(\"nothing is set against what training, hosting or building that route costs, so it is no return on that "
    "cost\"), so a README reader meets the caveat only there. `report --help` gives `--target-cost-per-call` as "
    "\"the daily saving if a route at this cost served each task, a hypothetical\", and for the Python API "
    "`opportunities`' docstring gives each saving as \"a hypothetical, not a return on what such a route costs to "
    "build\"; the command's text and JSON output carry no such note. The section has 5 bytes of room under its cap "
    "(v1.1032): the short form `" + CAVEAT + "` takes " + str(len(CAVEAT.encode("utf-8"))) + " bytes, and the clause `"
    + CLAUSE_OLD + "` reworded as `" + CLAUSE_NEW + "` takes "
    + str(len(CLAUSE_NEW.encode("utf-8")) - len(CLAUSE_OLD.encode("utf-8"))) + " more, so either needs 34 or 7 bytes "
    "freed from another paragraph, which a later version may do. Earlier words: "
    "v1.1010's CHANGELOG line says `for room three paragraphs drop words 5.2, 7 and 8.3 state`, and its Status "
    "clause and its commit's subject `for room three paragraphs drop words DESIGN states`, but two do, the pin "
    "paragraph (5.2 v1.641, 7 v1.639) and the sentence on `report --opportunities` (8.3 v1.645); the third, the "
    "paragraph after the `promote` transcript, drops its lead-in `This hold is the point of the example: `, which "
    "no section states, a change of words with no fact dropped, as v1.1010's item (above) says. From v1.1034 those "
    "words hold as: for room two paragraphs drop words 5.2, 7 and 8.3 state, and a third a lead-in, with no fact "
    "dropped. No README, package module, README transcript or evidence file changes. Tests: "
    "tests/test_readme_savings_caveat_v1_1034.py."
)
LINE = (
    "- v1.1034 (2026-12-18): docs and tests (5.2, row DOC115, review iter-965 should-fix 2 and nit 1). DESIGN 5.2 "
    "says why README's sentence on `report --opportunities` leaves to 8.3 v1.645 the caveat that a saving sets "
    "nothing against what training, hosting or building the route costs, and that v1.1010's room cut dropped words "
    "DESIGN states from two paragraphs and a lead-in from a third, where v1.1010's line, unchanged to v1.1033, said "
    "three drop words 5.2, 7 and 8.3 state. No README, function or output changes."
)

CLAUSE = (
    "v1.1034, docs and tests: DESIGN 5.2 says why README's `report --opportunities` sentence leaves the savings "
    "caveat to 8.3, and that v1.1010's room cut dropped words DESIGN states from two paragraphs and a lead-in from "
    "a third (row DOC115)"
)


def _read(path):
    return path.read_text(encoding="utf-8")


def _flat(text):
    return " ".join(text.split())


def _subsection(design, head, nxt):
    return design.split("\n" + head, 1)[1].split("\n" + nxt, 1)[0]


def _opportunities_sentence(text):
    [found] = [x for x in text.split("\n") if x.startswith("A log also shows where a cheaper route, ")]
    return found


# --- the 5.2 item -------------------------------------------------------------------------------------------------

def test_design_5_2_states_v1_1034_after_v1_1032():
    design = _read(DESIGN)
    lines = design.split("\n")
    [at] = [i for i, line in enumerate(lines) if line == ITEM]
    assert lines[at - 1].startswith("- v1.1032 README stale lock words (row DOC114, ")
    assert lines[at + 1].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 2].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 3].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 4].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert _subsection(design, "### 5.2 ", "### 5.3 ").count(ITEM) == 1
    assert sum(x.startswith("- v1.1034 ") for x in lines) == 1
    assert ITEM.endswith(" Tests: tests/test_readme_savings_caveat_v1_1034.py.") and ITEM.isascii()
    assert ITEM.count("`") % 2 == 0 and len(ITEM.encode("utf-8")) <= 6_000 and not any(d in ITEM for d in NO_DASH)


# --- the reasons the item gives, each read from the file it names --------------------------------------------------

def test_readme_s_sentence_gives_each_saving_under_a_condition_and_points_to_8_3_without_the_caveat():
    text = without_v1_1035(_read(README))  # from v1.1035 (row DOC116): v1.1034's bytes, before its short form
    sentence = _opportunities_sentence(text)
    words = "if a route at that cost served all its calls and cleared the bar"
    assert sentence.count(words) == 1 and ITEM.count("`" + words + "`") == 1
    assert sentence.endswith(SAVE_END_V1_1010 + " (`DESIGN.md` 8.3 and 10).")
    # the caveat is in no line of v1.1034's README, in either form; v1.1035 (row DOC116) restores the reworded
    # form, 7 bytes freed and 2 more, so the README of today holds its words (review iter-998 nit 3)
    assert "hypothetical" not in text and SAVE_CUT_V1_1010 not in text and CAVEAT not in text
    assert "training, hosting or building" not in text
    now = _opportunities_sentence(_read(README))
    assert now.count(CLAUSE_NEW) == 1 and CLAUSE_OLD not in now and CAVEAT not in now  # from v1.1035 (row DOC116)


def test_8_3_s_hypothetical_sub_bullet_states_the_caveat_the_item_quotes():
    eight3 = _subsection(_read(DESIGN), "### 8.3 ", "### 8.4 ")
    words = "nothing is set against what training, hosting or building that route costs, so it is no return on that cost"
    [bullet] = [x for x in eight3.split("\n") if x.startswith("  - Hypothetical: `saving_per_day_usd` ")]
    assert bullet.count(words) == 1 and ITEM.count('("' + words + '")') == 1


def test_report_help_and_the_docstring_call_each_saving_a_hypothetical():
    parser = cli._build_parser()
    [sub] = [a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction"]
    [target] = [a for a in sub.choices["report"]._actions if "--target-cost-per-call" in a.option_strings]
    assert target.help == "with --opportunities: the daily saving if a route at this cost served each task, a hypothetical"
    assert ITEM.count('"the daily saving if a route at this cost served each task, a hypothetical"') == 1
    words = "a hypothetical, not a return on what such a route costs to build"
    assert _flat(monitor.opportunities.__doc__).count(words) == 1 and ITEM.count('"' + words + '"') == 1
    # the package names a hypothetical only in that help string and that docstring, so no output prints it
    found = {p.name: [x for x in p.read_text(encoding="utf-8").split("\n") if "hypothetical" in x]
             for p in sorted((ROOT / "model_routing").glob("*.py"))}
    assert {k: len(v) for k, v in found.items() if v} == {"cli.py": 1, "monitor.py": 1}
    assert found["cli.py"] == ['                          "each task, a hypothetical")']
    assert ITEM.count("the command's text and JSON output carry no such note") == 1
    assert ITEM.count("for the Python API `opportunities`' docstring") == 1 and "own help names it" not in ITEM


def test_the_section_s_room_is_below_either_short_form_s_bytes():
    text = without_v1_1035(_read(README))  # from v1.1035 (row DOC116): v1.1034's bytes, whose room this pins
    assert size(text, PRODUCTION) == SECTION_V1_1032 and PRODUCTION_CAP_V1_629 - SECTION_V1_1032 == ROOM_V1_1032
    # the sentence ending with the short form, or its clause reworded (review iter-998 should-fix 1)
    sentence = _opportunities_sentence(text)
    assert sentence.count(CLAUSE_OLD) == 1 and CLAUSE_NEW.count("before build cost") == 1
    longer = sentence.replace(" (`DESIGN.md` 8.3 and 10).", CAVEAT + " (`DESIGN.md` 8.3 and 10).")
    reworded = sentence.replace(CLAUSE_OLD, CLAUSE_NEW)
    grown = [len(x.encode("utf-8")) - len(sentence.encode("utf-8")) for x in (longer, reworded)]
    assert grown == [39, 12] and [g - ROOM_V1_1032 for g in grown] == [34, 7]
    assert ITEM.count(f"The section has {ROOM_V1_1032} bytes of room under its cap (v1.1032): the short form "
                      f"`{CAVEAT}` takes 39 bytes, and the clause `{CLAUSE_OLD}` reworded as `{CLAUSE_NEW}` takes 12 "
                      "more, so either needs 34 or 7 bytes freed from another paragraph") == 1
    # a choice, not one the room forces (review iter-998 should-fix 1); the condition carries no caveat (should-fix 2)
    assert ITEM.count("a choice this version makes, not one the section's room forces") == 1
    assert ITEM.count("a condition on the route that says nothing of what building it costs") == 1
    assert ITEM.count("so a README reader meets the caveat only there") == 1
    assert "would cost another paragraph" not in ITEM
    # from v1.1035 (row DOC116) the room sentence is v1.1035's, GROWN_V1_1035 bytes on
    assert "Room, as of v1.1032: " not in _read(DESIGN)
    assert _read(DESIGN).count(f"Room, as of v1.1041: `## Running it in production` is "
                               f"{SECTION_V1_1032 + GROWN_V1_1035:,} of its {PRODUCTION_CAP:,}-byte cap (v1.1041), "
                               f"{ROOM_V1_1032 - GROWN_V1_1035 + PRODUCTION_CAP - PRODUCTION_CAP_V1_629:,} bytes of room") == 1  # from v1.1041 (row DOC117)


# --- v1.1010's room words, restated --------------------------------------------------------------------------------

def test_v1_1010_s_cut_dropped_words_design_states_from_two_paragraphs_and_a_lead_in_from_a_third():
    design = _read(DESIGN)
    # two cuts are clauses a DESIGN section states, and the lead-in is among none of them
    assert sorted({cut for cut, _, _ in DROPPED_V1_1010}) == sorted({PIN_CUT_V1_1010, SAVE_CUT_V1_1010})
    assert HOLD_CUT_V1_1010 not in {cut for cut, _, _ in DROPPED_V1_1010}
    lead = HOLD_CUT_V1_1010[:-len("a gap")]
    assert lead == "This hold is the point of the example: "
    # DESIGN names the lead-in only where v1.1010's item and this one quote it
    holders = [x[:10] for x in design.split("\n") if lead in x]
    assert holders == ["- v1.1010 ", "- v1.1034 "]
    [v1010] = [x for x in design.split("\n") if x.startswith("- v1.1010 README stale lock options (row CAL7c, ")]
    assert v1010.count("For room three paragraphs lose words.") == 1
    assert v1010.count("drops its lead-in `This hold is the point of the example: `, so its next sentence starts "
                       "`A gap of 0.040`, a change of words with no fact dropped.") == 1


def test_v1_1010_s_changelog_line_keeps_its_words_and_v1_1034_s_item_restates_them():
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    [v1010] = [x for x in changelog if x.startswith("- v1.1010 (2026-12-17): ")]
    assert v1010.count("; for room three paragraphs drop words 5.2, 7 and 8.3 state.") == 1
    assert ITEM.count("v1.1010's CHANGELOG line says `for room three paragraphs drop words 5.2, 7 and 8.3 state`") == 1
    assert ITEM.count("its Status clause and its commit's subject `for room three paragraphs drop words DESIGN "
                      "states`") == 1
    assert ITEM.count("From v1.1034 those words hold as: for room two paragraphs drop words 5.2, 7 and 8.3 state, "
                      "and a third a lead-in, with no fact dropped.") == 1


# --- CHANGELOG and the Status line --------------------------------------------------------------------------------

def test_the_changelog_holds_v1_1034_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1034_and_the_status_line_leads_with_it until v1.1035 (row DOC116),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1034_and_its_clause_comes_second_in_the_status_line until v1.1039 (row T148),
    # whose clause pushed v1.1034's off
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    assert changelog[-167] == LINE
    assert changelog[-168].startswith("- v1.1033 (2026-12-18): ")
    assert changelog[-166].startswith("- v1.1035 (2026-12-18): ")  # from v1.1035 (row DOC116)
    assert sum(x.startswith("- v1.1034 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = _read(DESIGN).split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1034, " not in status and "(row DOC115)" not in status  # from v1.1039 (row T148)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
    assert re.fullmatch(r"Status: v1\.1200, 2027-01-02 \(.*\)", status)  # from v1.1200 (row STATSKEY1)
