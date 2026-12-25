"""DESIGN 5.2 v1.869 (row DOC72): room in README's production section, and one sentence that states it.

For room, five paragraphs of `## Running it in production` drop clauses DESIGN states, 1,505 bytes in all
(GROWN_V1_869): the one on variants its example of `provider_options` and where the request body holds them (6 and 7),
the first on shadows where the draw comes from, when no shadow is sent and what `report` counts of shadows (7, 8.3 and
10), the one on a shadow's records `--dataset-sha256`, `--routes` and a cascade's rows (4.7 and 10), the one on pins its
list of hard checks and its `--by basis` row (5.2 and 10), and the one on drift its latency sentence (8.3). Each
dropped clause is pinned to a phrase of the DESIGN place its paragraph's pointer names (DROPPED_V1_869), two pointers
gaining a subsection for it (review iter-777 must-fix 1 and should-fix 3). The section is then 28,264 of its
30,000-byte cap, 1,736 bytes of room for rows DOC73, HEALTH2 and BUDGET7, and one DESIGN 5.2 sentence states that room
with its version, which a later version that changes the section restates in place (should-fix 2). The README less v1.869's words is v1.868's byte for byte
(without_v1_869), and every README transcript keeps its bytes. A docs slice: no package module changes.
"""

import hashlib
import re
from pathlib import Path

from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, link_problems, paragraphs, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035  # v1.898 (row DOC82)
from test_readme_trim import (DRIFT_LEAD, GROWN_V1_869, PIN_LEAD, README_SHA256_V1_868, RECORDS_LEAD, SHADOW_LEAD,
                              SWAPS_V1_869, VAR_LEAD, without_v1_869)
from test_readme_trim import ADDED_V1_870, without_v1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import ADDED_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_868 = 29_769  # v1.852's section, unchanged through v1.868 (5.2 v1.852)
SECTION_V1_869, ROOM_V1_869, TARGET = 28_264, 1_736, 28_500
# the one room sentence (review iter-777 should-fix 2): its version and its two figures, read from DESIGN
ROOM_SENTENCE = re.compile(r"Room, as of v1\.(\d+): `## Running it in production` is ([\d,]+) of its "
                           r"([\d,]+)-byte cap \(v1\.(?:629|1041)\), ([\d,]+) bytes of room, which the README words of "
                           r"(?:later )?rows? ")  # `later rows` from v1.875 (row BUDGET7b)
# each paragraph v1.869 trims, by its lead, and the DESIGN pointer it keeps or gains
POINTERS = {
    VAR_LEAD: "(`DESIGN.md` 4.1, 5.2, 6 and 7)",
    SHADOW_LEAD: "(`DESIGN.md` 4.2, 7, 8.1, 8.3 and 10)",  # 10 from review iter-777 should-fix 3
    RECORDS_LEAD: "(`DESIGN.md` 4.7, 8.3 and 10)",  # 4.7 from review iter-777 must-fix 1
    PIN_LEAD: "(`DESIGN.md` 5.2, 7, 8.1, 8.3 and 10)",
    DRIFT_LEAD: "(`DESIGN.md` 8.3 and 10)",
}
# each clause v1.869 drops: its paragraph, the clause, the DESIGN place that states it and a phrase there
DROPPED_V1_869 = (
    (VAR_LEAD, "A variant's `provider_options`, for example `{\"reasoning_effort\": \"high\"}`, are sent on each call "
     "of that route", "7", "options=registry.get(model).provider_options)`"),
    (VAR_LEAD, "`OpenAICompatibleProvider` adds them to the request body after `model` and `messages`", "6",
     "it is the JSON object of `model` and `messages` followed by the options' keys in their order"),
    (SHADOW_LEAD, "The draw comes from `Executor(..., random=...)`, so a test can fix it.", "7",
     "gains a last parameter, `random`"),
    (SHADOW_LEAD, "A call the shadow route's model answered sends none;", "7",
     "sends no shadow when the routed `CallResult`'s `model` is the shadow route"),
    (SHADOW_LEAD, "a procedure whose `model` is that route still does.", "7",
     "A procedure entry's answer is never a repeat"),
    (SHADOW_LEAD, "`report` counts a shadow as a call of its own", "8.3",
     "so a shadow call counts as a call of its own"),
    (SHADOW_LEAD, "`report --shadow` keeps shadows out of the routed columns and adds `shadow_calls`, "
     "`shadow_failed_calls` and `shadow_cost_usd`", "10",
     "The routed columns read the routed records alone"),
    (RECORDS_LEAD, "naming the rows file's hash with `--dataset-sha256` once the outcomes file holds the two routes' "
     "outcomes from another file too", "4.7",
     "two or more raise naming each in sorted order, since outcomes from two labeled files are not paired items"),
    (RECORDS_LEAD, "with `--routes ROUTED SHADOW` `evaluate --outcomes` reads them as a complete outcome matrix", "10",
     "one that `evaluate --outcomes` (12.3) reads as a complete outcome matrix"),
    (RECORDS_LEAD, "a cascade's rows carry `escalated` and its whole spend, which `calibrate` reads, while `evaluate` "
     "refuses them", "10", "a cascade's with `escalated` and its whole spend"),
    (PIN_LEAD, "when it is excluded, the generator or of its family, out of scope, ruled out by the policy's allowed "
     "routes or families", "5.2", "since those are the hard checks a pin keeps"),
    (PIN_LEAD, "`report --by basis` puts the pinned calls' spend in a row beside the routed `measured` and `prior` rows",
     "10", "a log with pinned calls shows a `pinned` row beside its `measured` and `prior` rows"),
    (PIN_LEAD, "`report --by pinned_by` gives one row per tag beside `(none)`", "10",
     "or one row per pin tag beside `(none)`"),
    (DRIFT_LEAD, "`select --window` holds each route to the bar on the window's times", "8.3",
     "so 5.2 rules 5e and 5f judge a route on the window's times as on a stats file's"),
    (DRIFT_LEAD, "a `latency_flag`, `went_over` or `came_under`", "8.3",
     "`latency_flag` is `went_over` when the all-time side is on time"),
)
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)


def _readme():
    return README.read_text(encoding="utf-8")


def _place(number):
    """DESIGN's `## N.` section, or its `### N.M` subsection, through the line before the next heading of its kind."""
    design = DESIGN.read_text(encoding="utf-8")
    if "." in number:
        return design.split(f"\n### {number} ", 1)[1].split("\n### ", 1)[0].split("\n## ", 1)[0]
    return design.split(f"\n## {number}. ", 1)[1].split("\n## ", 1)[0]


def _paragraph(text, lead):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(lead)]
    return found


def test_the_section_is_at_most_28500_bytes_with_the_stated_room():
    text = without_v1_870(_readme())  # v1.870 (row DOC73): v1.869's section, before DOC73's sentence
    assert GROWN_V1_869 == -1_505 and len(SWAPS_V1_869) == 8
    assert size(without_v1_869(text), PRODUCTION) == SECTION_V1_868
    assert size(text, PRODUCTION) == SECTION_V1_868 + GROWN_V1_869 == SECTION_V1_869 <= TARGET
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_869 == ROOM_V1_869 and PRODUCTION_CAP_V1_629 == 30_000
    assert SECTION_V1_868 - SECTION_V1_869 >= 1_500


def test_each_dropped_clause_left_its_paragraph_which_keeps_its_pointer():
    text = _readme()
    old = without_v1_869(text)
    for lead, clause, _, _ in DROPPED_V1_869:
        assert _paragraph(old, lead).count(clause) == 1, clause
        assert clause not in _paragraph(text, lead), clause
    for lead, pointer in POINTERS.items():
        assert _paragraph(text, lead).count(pointer) == 1, lead
    assert "rules 1 to 5h of `DESIGN.md` 5.2" in _paragraph(text, PIN_LEAD)
    # the variants paragraph's two pointers become one
    assert "(`DESIGN.md` 4.1 and 5.2)" not in _paragraph(text, VAR_LEAD)
    assert "(`DESIGN.md` 6 and 7)" not in _paragraph(text, VAR_LEAD)
    assert all(new.isascii() for _, new in SWAPS_V1_869)


def test_each_dropped_clause_is_stated_where_its_pointer_sends_a_reader():
    for lead, clause, number, phrase in DROPPED_V1_869:
        assert f" {number} " in POINTERS[lead].replace(",", " ").replace(")", " "), (clause, number)
        assert _place(number).count(phrase) >= 1, (clause, phrase)
    assert sorted({number for _, _, number, _ in DROPPED_V1_869}) == ["10", "4.7", "5.2", "6", "7", "8.3"]


def test_what_the_trimmed_paragraphs_keep():
    text = _readme()
    for lead, words in (
            # review iter-777 should-fix 1: that a variant's options are sent stays, in short
            (VAR_LEAD, "map each route in `OpenAICompatibleProvider(model_map=...)` when your endpoint names the "
                       "model otherwise; it also sends a variant's `provider_options` with its calls "
                       "(`DESIGN.md` 4.1, 5.2, 6 and 7). On public data,"),
            (SHADOW_LEAD, "provider error, invalid output or budget refusal never fails the call. Each shadow is one "
                          "more provider call"),
            (SHADOW_LEAD, "caps the shadows' spend on its own. With no `shadow_runner` the shadow runs before"),
            (SHADOW_LEAD, "so call `pool.shutdown(wait=True)` before you read the log or end the process "
                          "(`DESIGN.md` 4.2, 7, 8.1, 8.3 and 10)."),
            (RECORDS_LEAD, "and then `promote` with the shadow route as `--challenger` compare the two routes on the "
                           "same production calls (`DESIGN.md` 4.7, 8.3 and 10). GitHub tries"),
            (PIN_LEAD, "so it raises `NoModelClearsBar`, whatever `allow_below_bar` says, when one of them rules it "
                       "out. One under the bar"),
            (PIN_LEAD, "which each attempt record carries beside `basis` `pinned`, so `report --by pinned_by` gives "
                       "each tag's spend a row (`DESIGN.md` 5.2, 7, 8.1, 8.3 and 10). A pin is the caller's choice"),  # from v1.1010 (row CAL7c)
            (DRIFT_LEAD, "a flag is a reason to audit more calls, not proof of a change (`DESIGN.md` 8.3 and 10). "
                         "GitHub runs its tests")):
        assert _paragraph(text, lead).count(words) == 1, words


def test_the_readme_less_v1_869_has_v1_868s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_869(text).encode("utf-8")).hexdigest() == README_SHA256_V1_868
    assert without_v1_869(without_v1_869(text)) == without_v1_869(text)
    assert all(text.count(new) == 1 for _, new in SWAPS_V1_869)
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_869(text)) != []
    assert link_problems(text) == []


def test_design_5_2_states_v1_869_after_v1_853_and_its_one_room_sentence():
    five_two = DESIGN.read_text(encoding="utf-8").split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    lines = five_two.split("\n")
    [mine] = [line for line in lines if line.startswith("- v1.869 ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("- v1.853 v1.852's amended clauses and its test tidy-ups (row T117, ")
    # from v1.870 (row DOC73) its bullet comes next, then from v1.872 (row DOC76) v1.872's, from v1.875 (row
    # BUDGET7b) v1.875's, then v1.668's
    assert lines[at + 1].startswith("- v1.870 README rate-limit replays (row DOC73, ")
    assert lines[at + 2].startswith("- v1.872 README 503 close (row DOC76, ")
    assert lines[at + 3].startswith("- v1.875 README a limiter of your own (row BUDGET7b, ")
    assert lines[at + 4].startswith("- v1.885 README outage replay (row DOC77; ")  # from v1.885
    assert lines[at + 5].startswith("- v1.886 README whole-call deadline (row DOC78, ")  # from v1.886
    assert lines[at + 6].startswith("- v1.887 README deadline record under a monitor (row T130, ")  # from v1.887
    assert lines[at + 7].startswith("- v1.888 README deadline runs on (row T131, ")  # from v1.888
    assert lines[at + 8].startswith("- v1.895 README deadline count (row DOC80; ")  # from v1.895
    assert lines[at + 9].startswith("- v1.897 README workflow deadline (row DOC81; ")  # from v1.897
    assert lines[at + 10].startswith("- v1.898 README hand-off deadline (row DOC82; ")  # from v1.898
    assert lines[at + 11].startswith("- v1.902 README pair deadline (row DOC83; ")  # from v1.902
    assert lines[at + 12].startswith("- v1.907 README later-call deadline (row DOC84; ")  # from v1.907
    assert lines[at + 13].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909
    assert lines[at + 14].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 15].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 17].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 18].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 19].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 20].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 21].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 22].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 23].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 24].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 25].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 26].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert mine.startswith("- v1.869 README room (row DOC72, review iter-777 must-fix 1 and should-fix 1 to 3; 4.1, "
                           "4.7, 5.2, 6, 7, 8.3 and 10): for room, five paragraphs ")
    for words in (f"{-GROWN_V1_869:,} bytes in all", "`DROPPED_V1_869` pins each dropped clause",
                  "its pointer gaining 10.", "its pointer gaining 4.7.",
                  "This sentence is the section's one statement of its room, in place of v1.851's and v1.852's, "
                  "whose figures are history: a later version that changes the section's bytes restates it in "
                  "place, its version and its two figures, and adds no bullet for the room alone",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_readme_room_v1_869.py.") and mine.isascii()
    assert len(mine.encode("utf-8")) <= 5_000


def test_the_changelog_holds_v1_869_and_its_clause_left_the_status_line():
    # named test_the_changelog_holds_v1_869_and_its_clause_ends_the_status_line until v1.874 (row T126), whose
    # clause pushed v1.869's off
    # named test_the_changelog_holds_v1_869_and_its_clause_comes_fourth_in_the_status_line until v1.873 (row
    # BUDGET7a), whose clause pushed v1.868's off
    # named test_the_changelog_ends_with_v1_869_and_the_status_line_leads_with_it until v1.872 (review iter-784 nit
    # 1): v1.870 (row DOC73), v1.871 (row HEALTH2) and v1.872 (row DOC76) each put a line after its line and a clause
    # before its clause
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-249]  # from v1.870 (row DOC73) to v1.874 (row T126), whose lines follow it
    assert last.startswith("- v1.869 (2026-12-08): docs and tests (5.2, row DOC72). For room, five paragraphs of "
                           "README's `## Running it in production` drop clauses that DESIGN 4.7, 5.2, 6, 7, 8.3 and 10 "
                           "state")
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.869 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    # at v1.874 (row T126) v1.874's clause led, then v1.873's (row BUDGET7a), v1.872's (row DOC76), v1.871's (row
    # HEALTH2) and v1.870's (row DOC73), which ended the line, so v1.869's was gone; the newest version leads and
    # the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert status.startswith("Status: v1.1117, 2026-12-25 (v1.1117, ")
    assert "; v1.869, " not in status and "(row DOC72)" not in status
    assert status.endswith("`AttributeError` (row HEALTH3f); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()


def test_the_one_room_sentence_holds_the_current_section_and_room():
    # review iter-777 should-fix 2: read by pattern, so a later version that changes the section fails here until it
    # restates the sentence's version and figures in place
    found = ROOM_SENTENCE.findall(DESIGN.read_text(encoding="utf-8"))
    assert len(found) == 1, found
    [(version, section, cap, room)] = found
    text = _readme()
    assert int(section.replace(",", "")) == size(text, PRODUCTION)
    assert int(cap.replace(",", "")) == PRODUCTION_CAP and int(room.replace(",", "")) == PRODUCTION_CAP - size(text, PRODUCTION)
    assert int(version) >= 869
    # from v1.870 (row DOC73) the sentence is v1.870's: v1.869's figures moved by DOC73's sentence; from v1.872 (row
    # DOC76) v1.872's, moved again by its words on a 503's close, with `row BUDGET7` left alone; from v1.875 (row
    # BUDGET7b) v1.875's, moved by its words on a limiter of your own, the room left to later rows; from v1.885
    # (row DOC77) v1.885's, moved by its sentence on the outage replay; from v1.886 (row DOC78) v1.886's, moved by its
    # sentence on the whole-call deadline and the reworded outage one; from v1.887 (row T130) v1.887's, moved by its
    # rewording of the deadline record as a monitor's; from v1.888 (row T131) v1.888's, moved by its sentence's
    # started entries running on; from v1.895 (row DOC80) v1.895's, its words on the count and the two clauses it
    # drops for room netting 0 bytes (GROWN_V1_895 in tests/test_readme_trim.py); from v1.898 (row DOC82) v1.898's,
    # moved by its sentence naming `.call_delegated` and the two clauses it drops for room (GROWN_V1_898); from
    # v1.902 (row DOC83) v1.902's, moved by its sentence naming `.call_pair` and a pair harness (GROWN_V1_902); from
    # v1.907 (row DOC84) v1.907's, moved by its sentence on the shed shadow and the later calls and the two clauses
    # it drops for room (GROWN_V1_907); from v1.909 (row DOC89) v1.909's, moved by its sentence naming a
    # procedure's `fn` reading the time left and the sliced-call clause it drops for room (GROWN_V1_909); from
    # v1.927 (row DEL1ic, part DEL1ic2) v1.927's, moved by its pair-paragraph clause on `report --sides` and the two
    # clauses it drops for room (GROWN_V1_927); from v1.928 (row DOC99) v1.928's, moved by that clause naming
    # `--current-prices REGISTRY` (GROWN_V1_928); from v1.953 (row LOG3b) v1.953's, moved by the write-errors
    # sentence less the three clauses it drops for room (GROWN_V1_953); from v1.956 (row LOG2b) v1.956's, moved by
    # the keep_records sentence naming `load_logs([path])` (GROWN_V1_956); from v1.1010 (row CAL7c) v1.1010's, moved
    # by step 9's lock sentence less the words dropped for room (GROWN_V1_1010); from v1.1023 (row OUT4b) v1.1023's,
    # moved by the promote paragraph's rotated-FILE sentence less the clause dropped for room (GROWN_V1_1023); from
    # v1.1032 (row DOC114) v1.1032's, moved by step 9's lock sentence restated (GROWN_V1_1032); v1.1035 (row DOC116)
    # v1.1035's, moved by the savings clause before build cost and the record-format clause (GROWN_V1_1035); from
    # v1.1041 (row DOC117) v1.1041's, its section unchanged and its room moved by the cap raised to PRODUCTION_CAP
    assert (int(version), int(section.replace(",", "")), int(room.replace(",", ""))) == (
        1041, SECTION_V1_869 + ADDED_V1_870 + ADDED_V1_872 + ADDED_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035,
        ROOM_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + PRODUCTION_CAP - PRODUCTION_CAP_V1_629)


def test_the_room_sentence_check_fails_on_a_stale_figure():
    design = DESIGN.read_text(encoding="utf-8")
    # from v1.870 (row DOC73), v1.872 (row DOC76), v1.875 (row BUDGET7b) and v1.885 (row DOC77)
    now = SECTION_V1_869 + ADDED_V1_870 + ADDED_V1_872 + ADDED_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035
    stale = design.replace(f"is {now:,} of its", f"is {now - 1:,} of its", 1)
    assert stale != design
    [(_, section, _, _)] = ROOM_SENTENCE.findall(stale)
    assert int(section.replace(",", "")) != size(_readme(), PRODUCTION)
    assert ROOM_SENTENCE.findall(design.replace("Room, as of v1.1041: ", "Room: ", 1)) == []  # v1.928 until v1.953, v1.953 until v1.956
