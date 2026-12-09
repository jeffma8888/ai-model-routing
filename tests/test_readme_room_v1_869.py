"""DESIGN 5.2 v1.869 (row DOC72): room in README's production section, and one sentence that states it.

For room, five paragraphs of `## Running it in production` drop clauses DESIGN states, 1,575 bytes in all
(GROWN_V1_869): the one on variants what a variant's `provider_options` do (6 and 7), the first on shadows where the
draw comes from, when no shadow is sent and what `report` counts of shadows (7 and 8.3), the one on a shadow's records
`--dataset-sha256`, `--routes` and a cascade's rows (10), the one on pins its list of hard checks and its `--by basis`
row (5.2 and 10), and the one on drift its latency sentence (8.3). Each dropped clause is pinned to a phrase of the
DESIGN place its paragraph's pointer names (DROPPED_V1_869). The section is then 28,194 of its 30,000-byte cap, 1,806
bytes of room for rows DOC73, HEALTH2 and BUDGET7, and one DESIGN 5.2 sentence states that room, which a later version
that changes the section restates in place. The README less v1.869's words is v1.868's byte for byte
(without_v1_869), and every README transcript keeps its bytes. A docs slice: no package module changes.
"""

import hashlib
import re
from pathlib import Path

from test_readme_production import PRODUCTION, PRODUCTION_CAP, link_problems, paragraphs, size
from test_readme_trim import (DRIFT_LEAD, GROWN_V1_869, PIN_LEAD, README_SHA256_V1_868, RECORDS_LEAD, SHADOW_LEAD,
                              SWAPS_V1_869, VAR_LEAD, without_v1_869)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_868 = 29_769  # v1.852's section, unchanged through v1.868 (5.2 v1.852)
SECTION_V1_869, ROOM_V1_869, TARGET = 28_194, 1_806, 28_500
# each paragraph v1.869 trims, by its lead, and the DESIGN pointer it keeps or gains
POINTERS = {
    VAR_LEAD: "(`DESIGN.md` 4.1, 5.2, 6 and 7)",
    SHADOW_LEAD: "(`DESIGN.md` 4.2, 7, 8.1 and 8.3)",
    RECORDS_LEAD: "(`DESIGN.md` 8.3 and 10)",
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
     "`shadow_failed_calls` and `shadow_cost_usd`", "8.3",
     "`shadow_calls`, the shadow records whose `final` is JSON `true`"),
    (RECORDS_LEAD, "naming the rows file's hash with `--dataset-sha256`", "10", "dataset_sha256=HEX)`"),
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
    text = _readme()
    assert GROWN_V1_869 == -1_575 and len(SWAPS_V1_869) == 7
    assert size(without_v1_869(text), PRODUCTION) == SECTION_V1_868
    assert size(text, PRODUCTION) == SECTION_V1_868 + GROWN_V1_869 == SECTION_V1_869 <= TARGET
    assert PRODUCTION_CAP - SECTION_V1_869 == ROOM_V1_869 and PRODUCTION_CAP == 30_000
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
        pointer = POINTERS[lead] + (" 5.2" if lead == PIN_LEAD else "")
        assert f" {number} " in pointer.replace(",", " ").replace(")", " "), (clause, number)
        assert _place(number).count(phrase) >= 1, (clause, phrase)
    assert sorted({number for _, _, number, _ in DROPPED_V1_869}) == ["10", "5.2", "6", "7", "8.3"]


def test_what_the_trimmed_paragraphs_keep():
    text = _readme()
    for lead, words in (
            (VAR_LEAD, "map each route in `OpenAICompatibleProvider(model_map=...)` when your endpoint names the "
                       "model otherwise (`DESIGN.md` 4.1, 5.2, 6 and 7). On public data,"),
            (SHADOW_LEAD, "provider error, invalid output or budget refusal never fails the call. Each shadow is one "
                          "more provider call"),
            (SHADOW_LEAD, "caps the shadows' spend on its own. With no `shadow_runner` the shadow runs before"),
            (SHADOW_LEAD, "so call `pool.shutdown(wait=True)` before you read the log or end the process"),
            (RECORDS_LEAD, "and then `promote` with the shadow route as `--challenger` compare the two routes on the "
                           "same production calls (`DESIGN.md` 8.3 and 10). GitHub tries"),
            (PIN_LEAD, "so it raises `NoModelClearsBar`, whatever `allow_below_bar` says, when one of them rules it "
                       "out. One under the bar"),
            (PIN_LEAD, "which each attempt record carries beside `basis` `pinned`, so `report --by pinned_by` gives "
                       "each tag's spend a row (`DESIGN.md` 5.2, 7, 8.1, 8.3 and 10). Next to the first bullet"),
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
    assert lines[at + 1].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert mine.startswith("- v1.869 README room (row DOC72; 4.1, 5.2, 6, 7, 8.3 and 10): for room, five paragraphs ")
    room = (f"Room: `## Running it in production` is {SECTION_V1_869:,} of its {PRODUCTION_CAP:,}-byte cap (v1.629), "
            f"{ROOM_V1_869:,} bytes of room, which the README words of rows DOC73, HEALTH2 and BUDGET7 share.")
    for words in (f"{-GROWN_V1_869:,} bytes in all", "`DROPPED_V1_869` pins each dropped clause", room,
                  "This sentence is the section's one statement of its room, in place of v1.851's and v1.852's: a "
                  "later version that changes the section's bytes restates it in place and adds no bullet for the "
                  "room alone",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert DESIGN.read_text(encoding="utf-8").count("1,806 bytes of room") == 1
    assert mine.endswith(" Tests: tests/test_readme_room_v1_869.py.") and mine.isascii()
    assert len(mine.encode("utf-8")) <= 5_000


def test_the_changelog_ends_with_v1_869_and_the_status_line_leads_with_it():
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-1]
    assert last.startswith("- v1.869 (2026-12-08): docs and tests (5.2, row DOC72). For room, five paragraphs of "
                           "README's `## Running it in production` drop clauses that DESIGN 5.2, 6, 7, 8.3 and 10 state")
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.869 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.869, 2026-12-08 (v1.869, docs and tests: for room, README's production "
                             "section drops clauses DESIGN states, and one DESIGN sentence states its room from now "
                             "on (row DOC72); v1.868, ")
    assert status.count("; v1.") == 4 and status.isascii()
