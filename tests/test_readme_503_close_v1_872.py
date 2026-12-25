"""DESIGN 5.2 v1.872 (row DOC76): README's paragraph on rate limits names a 503's close beside the 429's.

DESIGN 7 v1.871 (row HEALTH2) closes a model under a `rate_limiter` on a `ProviderError` whose `status` is the int 503
when its `retry_after` names a time, for that time capped at `max_close_s`, and a 503 naming no time closes nothing.
The paragraph on `RateLimiter` in `## Running it in production` (4.6 v1.804, restated at v1.820) said only that a 429
closes its model; from v1.872 its sentence on that close goes on to the 503's. README names no DESIGN version, so the
paragraph's pointer, which names 7, stays as it is. 7 v1.871's README clause is restated in place, and so is its
sentence on a 503 naming 0 seconds, which gains what v1.812 states of a 429's (review iter-783 nit 1). The words' 127
bytes come out of the room the one DESIGN 5.2 room sentence states, restated in place: 29,036 of the section's
30,000-byte cap, 964 bytes of room for row BUDGET7. The README less v1.872's words is v1.871's byte for byte
(without_v1_872), which are v1.870's, and every README transcript keeps its bytes. A docs slice: no package module
changes.
"""

import hashlib
import re
from pathlib import Path

from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035  # v1.898 (row DOC82)
from test_readme_trim import (ADDED_V1_870, ADDED_V1_872, CLOSE_V1_871, CLOSE_V1_872, HEALTH_LEAD, RATE_LEAD,
                              README_SHA256_V1_869, README_SHA256_V1_871, REPLAYS_V1_870, SWAPS_V1_872, without_v1_870,
                              without_v1_872)
from test_readme_trim import ADDED_V1_875, without_v1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_871, SECTION_V1_872, ROOM_V1_872 = 28_909, 29_036, 964
WORDS = ("; one with `status` 503 closes it for its `retry_after` seconds, at most `max_close_s`, and a 503 naming no "
         "time closes nothing.")
POINTER = "(`DESIGN.md` 4.6, 6, 7, 8.1, 8.3 and 10)"
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)


def _readme():
    return README.read_text(encoding="utf-8")


def _rate(text):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(RATE_LEAD)]
    return found


def _sentences(paragraph):
    return [s + "." for s in paragraph.split(". ")]


def _seven():
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")].split("\n")


def _bullet_871():
    [bullet] = [line for line in _seven() if line.startswith("  - v1.871 ")]
    return bullet


def test_the_429_sentence_goes_on_to_the_503s_close():
    rate = _rate(_readme())
    assert CLOSE_V1_872 == CLOSE_V1_871[:-1] + WORDS and SWAPS_V1_872 == ((CLOSE_V1_871, CLOSE_V1_872),)
    assert rate.count(CLOSE_V1_872) == 1 and rate.count("503") == 2
    [sentence] = [s for s in _sentences(rate) if "`status` 429" in s]
    assert sentence == ("A `ProviderError` with `status` 429 from a provider call the executor makes closes that model "
                        "in the limiter for its `retry_after` seconds, else `close_s`, at most `max_close_s`, so later "
                        "calls move past it until then" + WORDS)
    # a 503 names no default: `close_s` stays the 429's alone, and the cap is named for both
    assert sentence.count("`close_s`") == 1 and sentence.count("`max_close_s`") == 2
    assert sentence.index("`status` 429") < sentence.index("`status` 503")


def test_the_paragraph_keeps_its_pointer_to_7_and_names_no_version():
    rate = _rate(_readme())
    assert rate.count(POINTER) == 1 and rate.index(CLOSE_V1_872) < rate.index(POINTER)
    assert "v1." not in rate and "HEALTH2" not in rate and "DOC76" not in rate
    assert WORDS.isascii() and "\n" not in WORDS and "\u2013" not in WORDS and "\u2014" not in WORDS


def test_the_paragraph_still_ends_with_the_replays_and_the_health_one_follows():
    text = _readme()
    assert _rate(text).endswith(REPLAYS_V1_870)
    found = paragraphs(text, PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(RATE_LEAD)]
    assert found[at + 1].startswith(HEALTH_LEAD)
    assert len(found) == len(paragraphs(without_v1_872(text), PRODUCTION))


def test_the_section_holds_the_stated_room():
    text = _readme()
    assert ADDED_V1_872 == len(WORDS.encode("utf-8")) - 1 == 127 and len(SWAPS_V1_872) == 1
    assert size(without_v1_872(text), PRODUCTION) == SECTION_V1_871
    # from v1.875 (row BUDGET7b) the section also holds its 127 bytes on a limiter of your own
    assert size(without_v1_875(text), PRODUCTION) == SECTION_V1_871 + ADDED_V1_872 == SECTION_V1_872 <= PRODUCTION_CAP_V1_629
    assert size(text, PRODUCTION) - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_872
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_872 == ROOM_V1_872


def test_the_readme_less_v1_872_has_v1_871s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_872(text).encode("utf-8")).hexdigest() == README_SHA256_V1_871
    assert without_v1_872(without_v1_872(text)) == without_v1_872(text)
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_872(text)) != []
    # without_v1_870 reads through without_v1_872, so it still gives v1.869's bytes
    assert hashlib.sha256(without_v1_870(text).encode("utf-8")).hexdigest() == README_SHA256_V1_869
    assert size(text, PRODUCTION) - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - ADDED_V1_872 - ADDED_V1_870 == size(without_v1_870(text), PRODUCTION)


def test_without_v1_872_names_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_872(without_v1_872(text)) == without_v1_872(text) != text
    assert without_v1_872("no such words") == "no such words"


def test_design_7_v1_871_restates_its_readme_clause_and_its_0_second_sentence():
    bullet = _bullet_871()
    assert "until row DOC76 adds the 503's words" not in bullet
    assert bullet.count("README's paragraph on rate limits names the 503 close beside the 429's from v1.872 (5.2, "
                        "row DOC76).") == 1
    # review iter-783 nit 1: a 503 naming 0 seconds, as v1.812 states of a 429's
    assert bullet.count("A 503 naming 0 seconds closes nothing (4.6 v1.811), as a 429's does, and as for a 429 "
                        "(v1.812) the limiter keeps that close until a reservation in its window ends it (v1.872, row "
                        "DOC76, review iter-783 nit 1). ") == 1
    [b812] = [line for line in _seven() if line.startswith("  - v1.812 ")]
    assert b812.count("A 429 naming 0 seconds closes nothing (4.6 v1.811), though the limiter keeps that close until "
                      "a reservation in its window ends it") == 1
    assert bullet.isascii() and len(bullet.encode("utf-8")) <= 6_000


def test_design_5_2_states_v1_872_after_v1_870_and_restates_the_room():
    design = DESIGN.read_text(encoding="utf-8")
    lines = design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0].split("\n")
    [mine] = [line for line in lines if line.startswith("- v1.872 ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("- v1.870 README rate-limit replays (row DOC73, ")
    assert lines[at + 1].startswith("- v1.875 README a limiter of your own (row BUDGET7b, ")  # from v1.875 (row BUDGET7b)
    assert lines[at + 2].startswith("- v1.885 README outage replay (row DOC77; ")  # from v1.885
    assert lines[at + 3].startswith("- v1.886 README whole-call deadline (row DOC78, ")  # from v1.886
    assert lines[at + 4].startswith("- v1.887 README deadline record under a monitor (row T130, ")  # from v1.887
    assert lines[at + 5].startswith("- v1.888 README deadline runs on (row T131, ")  # from v1.888
    assert lines[at + 6].startswith("- v1.895 README deadline count (row DOC80; ")  # from v1.895
    assert lines[at + 7].startswith("- v1.897 README workflow deadline (row DOC81; ")  # from v1.897
    assert lines[at + 8].startswith("- v1.898 README hand-off deadline (row DOC82; ")  # from v1.898
    assert lines[at + 9].startswith("- v1.902 README pair deadline (row DOC83; ")  # from v1.902
    assert lines[at + 10].startswith("- v1.907 README later-call deadline (row DOC84; ")  # from v1.907
    assert lines[at + 11].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909
    assert lines[at + 12].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 13].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 15].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 16].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 17].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 18].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 19].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 20].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 21].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 22].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 23].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 24].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert mine.startswith("- v1.872 README 503 close (row DOC76, review iter-783 nit 1; 7 v1.812 and v1.871): the "
                           "paragraph on rate limits in `## Running it in production` adds to its sentence on a 429's "
                           "close ")
    for words in ("a `ProviderError` with `status` 503 closes the model for its `retry_after` seconds, at most "
                  "`max_close_s`, and that a 503 naming no time closes nothing, as 7 v1.871 states.",
                  "README names no DESIGN version, so the paragraph's pointer, which names 7, stays as it is.",
                  "7 v1.871's README clause and v1.869's room sentence (above) are restated in place",
                  "the limiter keeps that close until a reservation in its window ends it.",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_readme_503_close_v1_872.py.") and mine.isascii()
    assert design.count("Room, as of v1.") == 1
    # v1.872's figures until v1.875 (row BUDGET7b) restated the sentence with its own, then v1.885 (row DOC77)
    now = SECTION_V1_872 + ADDED_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035
    assert "Room, as of v1.872: " not in design and ROOM_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == PRODUCTION_CAP_V1_629 - now
    assert design.count(f"Room, as of v1.1041: `## Running it in production` is {now:,} of its "
                        f"{PRODUCTION_CAP:,}-byte cap (v1.1041), {PRODUCTION_CAP_V1_629 - now + PRODUCTION_CAP - PRODUCTION_CAP_V1_629:,} bytes of room, which the README "
                        "words of later rows share.") == 1
    [b869] = [line for line in lines if line.startswith("- v1.869 ")]
    assert b869.count("Room, as of v1.1041: ") == 1


def test_the_changelog_holds_v1_872_and_its_clause_left_the_status_line():
    # named ..._ends_the_status_line until v1.877 (row DEADLINE1b1), whose clause pushed it off
    # named ..._comes_third_in_the_status_line until v1.876 (row DEADLINE1a), whose clause pushed v1.871's off
    # named test_the_changelog_ends_with_v1_872_and_the_status_line_leads_with_it until v1.873 (row BUDGET7a), whose
    # line follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.874 (row T126)
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-246]
    assert last.startswith("- v1.872 (2026-12-09): docs and tests (5.2, 7, row DOC76, review iter-783 nit 1). "
                           "README's paragraph on rate limits adds to its sentence on a 429's close that a "
                           "`ProviderError` with `status` 503 closes the model for its `retry_after` seconds")
    assert last.count("and that a 503 naming no time closes nothing, as DESIGN 7 v1.871 states") == 1
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.872 ") for line in changelog) == 1
    assert changelog[-247].startswith("- v1.871 (2026-12-09): ")
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1117, 2026-12-25 (v1.1117, ")
    assert "; v1.872, " not in status and "(row DOC76)" not in status  # from v1.877 (row DEADLINE1b1)
    assert "; v1.871, " not in status  # from v1.876 (row DEADLINE1a)
    assert status.count("; v1.") == 4 and status.isascii() and "; v1.867, " not in status
    assert "; v1.868, " not in status  # from v1.873 (row BUDGET7a)
    assert "; v1.869, " not in status  # from v1.874 (row T126)
    assert status.endswith("`AttributeError` (row HEALTH3f); earlier versions are in CHANGELOG.md)")
