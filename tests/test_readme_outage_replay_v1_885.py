"""DESIGN 5.2 v1.885 (row DOC77): README's paragraph on the health rule names RouterBench's public outage replay.

The paragraph on `open_after_errors` in `## Running it in production` (7 v1.836, README from v1.850) ends with one
sentence that links the `## While one model is down` section of evidence/routerbench/RESULTS.md and gives one reading
of its table (12.36 v1.863 and v1.867): at seed 0 and bar 0.8 `cost_effective`, whose down model is the one that row's
routes use most, `success` with no model down, with the model down and no rule, and with the rule at
`open_after_errors` 3, and the failed provider calls with no rule and with it; that the rule's openings outlast the
outage, so `success` is lower with the rule; and that the replay assumes a failed call costs nothing and takes no
time, so the rule's gain there is the calls it spares.
The sentence is rebuilt from the committed outage.json here, so a figure that drifts from its file fails. It ends
that paragraph, so the paragraph on promotion still follows the one on the health rule. Its 516 bytes come out of the
room the one DESIGN 5.2 room sentence states, restated in place: 29,679 of the section's 30,000-byte cap, 321 bytes of
room, which row DOC78's sentence on `.call`'s `deadline_s` would share. The README less v1.885's words is v1.884's
byte for byte (without_v1_885), which are v1.875's, and every README transcript keeps its bytes. A docs slice: no
package module changes.
"""

import hashlib
import json
import re
from pathlib import Path

from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, link_problems, paragraphs, size
from test_readme_trim import (ADDED_V1_885, HEALTH_END_V1_884, HEALTH_LEAD, OUTAGE_V1_885, README_SHA256_V1_874,
                              README_SHA256_V1_884, SWAPS_V1_885, without_v1_875, without_v1_885, without_v1_886)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
OUTAGE = ROOT / "evidence" / "routerbench" / "outage.json"
RESULTS = ROOT / "evidence" / "routerbench" / "RESULTS.md"
BAR, FLAVOR, RULE = 0.8, "cost_effective", 3
SECTION_V1_884, SECTION_V1_885, ROOM_V1_885 = 29_163, 29_679, 321
LINK = "evidence/routerbench/RESULTS.md#while-one-model-is-down"
HEADING = "\n## While one model is down\n"
PROMOTE_LEAD = "Judge a challenger route against the current one only on the items both were graded on."
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
NUMBER = re.compile(r"(?<![\w.#/-])\d{1,3}(?:,\d{3})+(?![\d.])|(?<![\w.#/,-])\d+(?:\.\d+)?%?")


def _readme():
    return README.read_text(encoding="utf-8")


def _readme_v1_885():
    """README as v1.885 left it: from v1.886 (row DOC78) the sentence names its bar and flavor beside the down model
    and one on `.call`'s `deadline_s` follows it (tests/test_readme_deadline_v1_886.py)"""
    return without_v1_886(_readme())


def _replay():
    return json.loads(OUTAGE.read_text(encoding="utf-8"))


def _row(data, rule):
    [row] = [r for r in data["rows"] if r["bar"] == BAR and r["flavor"] == FLAVOR and r["open_after_errors"] == rule]
    return row


def _reading():
    """seed, success with no model down, with the model down and no rule and with the rule, the rule, and the failed
    provider calls with no rule and with it, as the sentence words them"""
    data = _replay()
    plain, ruled = _row(data, None), _row(data, RULE)
    return (data["config"]["seed"], f"{plain['no_outage_success']:.3f}", f"{plain['success']:.3f}",
            f"{ruled['success']:.3f}", ruled["open_after_errors"], f"{plain['failed_calls']:,}",
            f"{ruled['failed_calls']:,}")


def _sentence():
    """the sentence, rebuilt from the committed file"""
    seed, before, down, ruled, rule, failed, spared = _reading()
    return (f" A public replay fails every call to the model RouterBench's routes use most for the middle half of "
            f"seed {seed}'s held-out calls: at bar {BAR} `{FLAVOR}`, `success` falls from {before} to {down} with no "
            f"rule and to {ruled} at `open_after_errors={rule}`, whose openings outlast the outage, while failed "
            f"provider calls fall from {failed} to {spared}; the replay assumes a failed call costs nothing and takes "
            f"no time, so the rule's gain there is the calls it spares ([RouterBench]({LINK})).")


def _health(text):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(HEALTH_LEAD)]
    return found


def _five2():
    design = DESIGN.read_text(encoding="utf-8")
    return design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0].split("\n")


def test_the_sentence_is_the_committed_files_reading():
    assert OUTAGE_V1_885 == _sentence()
    assert _reading() == (0, "0.814", "0.579", "0.570", 3, "6,149", "658")
    # every number in the sentence, outside its link, in order: the file's figures above, which the equality with
    # _sentence() reads from the committed file
    words = OUTAGE_V1_885.split(" ([RouterBench]", 1)[0]
    assert NUMBER.findall(words) == ["0", "0.8", "0.814", "0.579", "0.570", "3", "6,149", "658"]


def test_the_replay_ran_at_the_stated_seed_bar_rule_and_stretch():
    data = _replay()
    config = data["config"]
    assert config["seed"] == 0 and BAR in config["bars"] and FLAVOR in config["flavors"]
    assert config["open_after_errors"] == RULE and config["open_for_s"] == 60.0  # README's default `open_for_s`
    # the middle half: from a quarter of the shuffled calls to three quarters
    assert config["outage"] == [0.25, 0.75]
    start, end = data["outage_calls_by_seed"][0]
    assert data["held_out_calls"] == data["held_out_calls_by_seed"][0] == 13_992 and end - start == 13_992 // 2
    plain, ruled = _row(data, None), _row(data, RULE)
    # one down model for both rows, the one the unlimited replay's routed calls use most (outage.py's down_model)
    assert plain["down_model"] == ruled["down_model"]
    source = (ROOT / "evidence" / "routerbench" / "outage.py").read_text(encoding="utf-8")
    assert source.count('"""The model the unlimited replay\'s routed calls use most, the first by ID on a tie."""') == 1
    # with no rule every call to the down model fails, and `success` falls each time the sentence says it does
    assert plain["failed_calls"] == plain["down_calls"] == ruled["down_calls"]
    assert plain["no_outage_success"] == ruled["no_outage_success"]
    assert ruled["success"] < plain["success"] < plain["no_outage_success"]
    assert ruled["failed_calls"] < plain["failed_calls"]


def test_the_sentence_ends_the_health_paragraph_and_the_promotion_one_follows():
    text = _readme_v1_885()  # from v1.886 (row DOC78)
    assert SWAPS_V1_885 == ((HEALTH_END_V1_884, HEALTH_END_V1_884 + OUTAGE_V1_885),)
    assert text.count(OUTAGE_V1_885) == 1 and _health(text).endswith(HEALTH_END_V1_884 + OUTAGE_V1_885)
    assert _health(text).count(HEALTH_END_V1_884) == 1
    found = paragraphs(text, PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(HEALTH_LEAD)]
    assert found[at + 1].startswith(PROMOTE_LEAD)
    assert len(found) == len(paragraphs(without_v1_885(text), PRODUCTION))
    assert OUTAGE_V1_885.isascii() and "\n" not in OUTAGE_V1_885 and "v1." not in OUTAGE_V1_885


def test_the_link_reaches_the_outage_section_which_states_the_assumption():
    text = _readme()
    assert OUTAGE_V1_885.count(f"]({LINK})") == 1 and text.count(f"]({LINK})") == 1
    results = RESULTS.read_text(encoding="utf-8")
    assert results.count(HEADING) == 1
    section = results.split(HEADING, 1)[1].split("\n## ", 1)[0]
    assert "[outage.json](outage.json) replays the held-out prompts of seed 0" in section
    assert ("A failed provider call costs nothing here and takes no time, an assumption of the replay, not evidence "
            "that providers never charge for one or answer an error at once") in section
    assert "and a real provider's charge or wait for each would be the rule's gain" in section
    assert "while its openings outlast the stretch" in section
    assert link_problems(text) == []


def test_the_section_holds_the_stated_room():
    text = _readme_v1_885()  # from v1.886 (row DOC78), whose words take 319 of the 321 bytes
    assert ADDED_V1_885 == len(OUTAGE_V1_885.encode("utf-8")) == 516
    assert size(without_v1_885(text), PRODUCTION) == SECTION_V1_884
    assert size(text, PRODUCTION) == SECTION_V1_884 + ADDED_V1_885 == SECTION_V1_885 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_885 == ROOM_V1_885


def test_the_readme_less_v1_885_has_v1_884s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_885(text).encode("utf-8")).hexdigest() == README_SHA256_V1_884
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_885(text)) != []
    # without_v1_875 reads through without_v1_885, so it still gives v1.874's bytes
    assert hashlib.sha256(without_v1_875(text).encode("utf-8")).hexdigest() == README_SHA256_V1_874


def test_without_v1_885_returns_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_885(without_v1_885(text)) == without_v1_885(text) != text
    assert without_v1_885("no such words") == "no such words"


def test_design_5_2_states_v1_885_after_v1_875():
    # named ..._and_restates_the_room until v1.887 (row T130); from v1.886 (row DOC78) the room sentence is a later
    # version's, so this test pins only that it no longer says v1.885 (review iter-801 nit 1)
    lines = _five2()
    [mine] = [line for line in lines if line.startswith("- v1.885 ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("- v1.875 README a limiter of your own (row BUDGET7b, ")
    assert lines[at + 1].startswith("- v1.886 README whole-call deadline (row DOC78, ")  # from v1.886
    assert lines[at + 2].startswith("- v1.887 README deadline record under a monitor (row T130, ")  # from v1.887
    assert lines[at + 3].startswith("- v1.888 README deadline runs on (row T131, ")  # from v1.888
    assert lines[at + 4].startswith("- v1.895 README deadline count (row DOC80; ")  # from v1.895
    assert lines[at + 5].startswith("- v1.897 README workflow deadline (row DOC81; ")  # from v1.897
    assert lines[at + 6].startswith("- v1.898 README hand-off deadline (row DOC82; ")  # from v1.898
    assert lines[at + 7].startswith("- v1.902 README pair deadline (row DOC83; ")  # from v1.902
    assert lines[at + 8].startswith("- v1.907 README later-call deadline (row DOC84; ")  # from v1.907
    assert lines[at + 9].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909
    assert lines[at + 10].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 11].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 13].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 14].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 15].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 16].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 17].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 18].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 19].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 20].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 21].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 22].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert mine.startswith("- v1.885 README outage replay (row DOC77; 7 v1.836, 12.36 v1.863 and v1.867): the paragraph "
                           "on the health rule in `## Running it in production` ends with one sentence that links the "
                           "`## While one model is down` section of evidence/routerbench/RESULTS.md")
    for words in ("at seed 0 and bar 0.8 `cost_effective`, whose down model is the one that row's routes use most",
                  "`success` with no model down, with the model down and no rule, and with the rule at "
                  "`open_after_errors` 3, and the failed provider calls with no rule and with it.",
                  "It says the rule's openings outlast the outage, so `success` is lower with the rule",
                  "the replay assumes a failed call costs nothing and takes no time, so the rule's gain there is the "
                  "calls it spares",
                  "so the paragraph on promotion still comes right after the one on the health rule",
                  "README names no DESIGN version, so the paragraph's pointer, which names 7, stays as it is.",
                  "v1.869's room sentence (above) is restated in place.",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_readme_outage_replay_v1_885.py.") and mine.isascii()
    assert len(mine.encode("utf-8")) <= 6_000
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count("Room, as of v1.") == 1
    # from v1.886 (row DOC78) the one room sentence is restated as of v1.886 (tests/test_readme_deadline_v1_886.py)
    assert design.count("Room, as of v1.885: ") == 0
    [b869] = [line for line in lines if line.startswith("- v1.869 ")]
    assert b869.count("Room, as of v1.1041: ") == 1  # from v1.888 (row T131)


def test_the_changelog_holds_v1_885_before_v1_886_and_its_clause_left_the_status_line():
    # every line here one further from the end from v1.895 (row DOC80), whose line follows v1.894's, as from
    # v1.894 (row DEADLINE4) and v1.893 (row DEADLINE3), each after the one before
    # every line here one further from the end from v1.892 (row DEADLINE2), whose line follows v1.891's
    # every line here one further from the end from v1.891 (row T134), whose line follows v1.890's
    # named ..._and_its_clause_ends_the_status_line until v1.890 (row T133), whose line follows v1.889's and whose
    # clause leads, pushing this one off
    # named ..._and_its_clause_comes_fourth until v1.889 (row DOC79), whose line follows v1.888's and whose clause
    # leads, pushing v1.884's off
    # named ..._and_its_clause_comes_third until v1.888 (row T131), whose line follows v1.887's and whose clause
    # leads
    # named test_the_changelog_ends_with_v1_885_and_the_status_line_leads_with_it until v1.887 (row T130), stale
    # since v1.886 (row DOC78), whose line follows it and whose clause leads (review iter-801 nit 1)
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-200]  # from v1.892 (row DEADLINE2)
    assert changelog[-199].startswith("- v1.886 (2026-12-09): ") and changelog[-198].startswith("- v1.887 ")
    assert changelog[-197].startswith("- v1.888 (2026-12-09): ")  # from v1.888 (row T131)
    assert changelog[-196].startswith("- v1.889 (2026-12-09): ")  # from v1.889 (row DOC79)
    assert changelog[-195].startswith("- v1.890 (2026-12-10): ")  # from v1.890 (row T133)
    assert changelog[-194].startswith("- v1.891 (2026-12-10): ")  # from v1.891 (row T134)
    assert changelog[-193].startswith("- v1.892 (2026-12-10): ")  # from v1.892 (row DEADLINE2)
    assert last.startswith("- v1.885 (2026-12-09): docs and tests (5.2, row DOC77). README's paragraph on the health "
                           "rule ends with one sentence that links the outage section of RouterBench's RESULTS.md")
    assert last.count("at seed 0 and bar 0.8 `cost_effective`") == 1
    assert last.count("each figure read from the committed outage.json by a test") == 1
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.885 ") for line in changelog) == 1
    assert changelog[-201].startswith("- v1.884 (2026-12-09): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    # v1.890 (row T133) pushed this one off; the newest version leads, and the oldest clause kept ends it
    # (v1.891's at v1.895, row T134), which the end pin below names
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")
    assert "; v1.885, " not in status and "(row DOC77)" not in status
    assert status.count("; v1.") == 4 and status.isascii()
    assert status.endswith("with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
