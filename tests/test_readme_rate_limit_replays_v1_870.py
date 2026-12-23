"""DESIGN 5.2 v1.870 (row DOC73): README's paragraph on rate limits names the two public request-limit replays.

The paragraph on `RateLimiter` in `## Running it in production` (4.6 v1.804, restated at v1.820) ends with one sentence
that links the `## Under a request limit` section of evidence/routerbench/RESULTS.md and of
evidence/llmrouterbench/RESULTS.md and gives one reading of each, the same row of both: at seed 0, with each model's
`rpm_limit` at 50% of its peak in the unlimited replay, bar 0.8 `cost_effective`'s `success` unlimited and limited and
its share of calls refused whole, with the limited `success`'s range over seeds 0 to 4, and that this `success` is a
floor, since a refused call counts as wrong (12.7 v1.857 and v1.858, 12.33 v1.822 and v1.824; review iter-778
should-fix 1 and 2).
The sentence is rebuilt from the committed rate-limits.json files here, so a figure that drifts from its file fails.
It ends that paragraph, so v1.850's paragraph on the health rule still follows the one on rate limits. Its 645 bytes
come out of the room v1.869's DESIGN 5.2 sentence stated, which is restated in place: 28,909 of the section's
30,000-byte cap, 1,091 bytes of room for rows HEALTH2 and BUDGET7. The README less v1.870's words is v1.869's byte for
byte (without_v1_870), and every README transcript keeps its bytes. A docs slice: no package module changes.
"""

import hashlib
import json
import math
import re
from pathlib import Path

from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, link_problems, paragraphs, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035  # v1.898 (row DOC82)
from test_readme_trim import (ADDED_V1_870, HEALTH_LEAD, RATE_END_V1_869, RATE_LEAD, README_SHA256_V1_869,
                              REPLAYS_V1_870, SWAPS_V1_870, without_v1_870)
from test_readme_trim import ADDED_V1_872, without_v1_872  # v1.872 (row DOC76)
from test_readme_trim import ADDED_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
DATASETS = ("routerbench", "llmrouterbench")
BAR, FLAVOR, SHARE = 0.8, "cost_effective", 0.5
SECTION_V1_869, SECTION_V1_870, ROOM_V1_870 = 28_264, 28_909, 1_091
LINKS = tuple(f"evidence/{name}/RESULTS.md#under-a-request-limit" for name in DATASETS)
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
NUMBER = re.compile(r"(?<![\w.#/-])\d+(?:\.\d+)?%?")


def _readme():
    return README.read_text(encoding="utf-8")


def _replay(name):
    return json.loads((ROOT / "evidence" / name / "rate-limits.json").read_text(encoding="utf-8"))


def _row(data, share):
    [row] = [r for r in data["rows"] if r["bar"] == BAR and r["flavor"] == FLAVOR and r["limit_share"] == share]
    return row


def _reading(name):
    """seed, unlimited success, limited success, its range over the seeds and share refused whole, as the sentence
    words them"""
    data = _replay(name)
    unlimited, limited = _row(data, None), _row(data, SHARE)
    low, high = limited["spread"]["success"]
    return (data["config"]["seed"], f"{unlimited['success']:.3f}", f"{limited['success']:.3f}", f"{low:.3f}",
            f"{high:.3f}", f"{100 * limited['refused_share']:.1f}%")


def _sentence():
    """the sentence, rebuilt from the two committed files"""
    (seed, rb_from, rb_to, rb_low, rb_high, rb_refused), (seed2, lr_from, lr_to, lr_low, lr_high, lr_refused) = map(
        _reading, DATASETS)
    assert seed == seed2
    seeds = _replay(DATASETS[0])["config"]["seeds"]
    assert seeds == _replay(DATASETS[1])["config"]["seeds"] == [0, 1, 2, 3, 4]
    return (f" Two public replays run the executor and `RateLimiter` over every held-out call of seed {seed}, each "
            f"model the unlimited replay called held to an `rpm_limit` of {SHARE:.0%} of its peak there: at bar {BAR} "
            f"`{FLAVOR}`, `success` falls from {rb_from} to {rb_to} on RouterBench ({rb_low} to {rb_high} over seeds "
            f"{seeds[0]} to {seeds[-1]}), with {rb_refused} of calls refused whole, and from {lr_from} to {lr_to} on "
            f"LLMRouterBench ({lr_low} to {lr_high}), with {lr_refused}; a refused call counts as wrong, so `success` is "
            f"a floor, since a caller would queue or retry it ([RouterBench]({LINKS[0]}), "
            f"[LLMRouterBench]({LINKS[1]})).")


def _rate(text):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(RATE_LEAD)]
    return found


def test_the_sentence_is_the_committed_files_reading():
    assert REPLAYS_V1_870 == _sentence()
    assert _reading("routerbench") == (0, "0.814", "0.549", "0.481", "0.555", "27.6%")
    assert _reading("llmrouterbench") == (0, "0.600", "0.442", "0.438", "0.546", "29.1%")
    # every number in the sentence, outside its links, in order: the files' figures above, which the equality with
    # _sentence() reads from the committed files, and the seeds of their config (review iter-778 nit 4)
    words = REPLAYS_V1_870.split(" ([RouterBench]", 1)[0]
    assert NUMBER.findall(words) == ["0", "50%", "0.8", "0.814", "0.549", "0.481", "0.555", "0", "4", "27.6%",
                                     "0.600", "0.442", "0.438", "0.546", "29.1%"]
    # review iter-778 should-fix 1: the floor is `success`, never the share refused
    assert ", a floor" not in REPLAYS_V1_870 and REPLAYS_V1_870.count("so `success` is a floor") == 1


def test_both_replays_ran_at_the_stated_bar_seed_and_limit():
    for name in DATASETS:
        data = _replay(name)
        assert BAR in data["config"]["bars"] and FLAVOR in data["config"]["flavors"]
        assert data["config"]["seed"] == 0 and data["held_out_calls"] == data["held_out_calls_by_seed"][0]
        unlimited, limited = _row(data, None), _row(data, SHARE)
        assert unlimited["rpm_limits"] is None and limited["refused_share"] > 0
        # each limit is half the model's peak in the unlimited replay, rounded down and at least 1
        assert limited["rpm_limits"] == {m: max(1, math.floor(SHARE * peak))
                                         for m, peak in unlimited["peak_requests"].items()}
        assert limited["success"] < unlimited["success"]


def test_the_sentence_ends_the_paragraph_on_rate_limits_and_the_health_one_follows():
    text = _readme()
    assert text.count(REPLAYS_V1_870) == 1 and _rate(text).endswith(RATE_END_V1_869 + REPLAYS_V1_870)
    found = paragraphs(text, PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(RATE_LEAD)]
    assert found[at + 1].startswith(HEALTH_LEAD)
    assert len(found) == len(paragraphs(without_v1_870(text), PRODUCTION))
    assert REPLAYS_V1_870.isascii() and "\n" not in REPLAYS_V1_870


def test_both_links_reach_the_request_limit_sections_which_call_success_a_floor():
    text = _readme()
    for link in LINKS:
        assert REPLAYS_V1_870.count(f"]({link})") == 1
        path = ROOT / link.split("#", 1)[0]
        results = path.read_text(encoding="utf-8")
        assert results.count("\n## Under a request limit\n") == 1
        section = results.split("\n## Under a request limit\n", 1)[1]
        assert "[rate-limits.json](rate-limits.json) replays the held-out " in section
        assert "`success` is a floor, since a caller would queue or retry a refused call" in section
        assert "set to 100%, 50% and 25% of the most calls the unlimited replay sent it in any window" in section
    assert link_problems(text) == []


def test_the_section_holds_the_stated_room():
    text = _readme()
    assert ADDED_V1_870 == len(REPLAYS_V1_870.encode("utf-8")) == 645 and len(SWAPS_V1_870) == 1
    assert size(without_v1_870(text), PRODUCTION) == SECTION_V1_869
    # from v1.872 (row DOC76) the section holds its 127 bytes on a 503's close too (tests/test_readme_503_close_v1_872.py)
    assert size(without_v1_872(text), PRODUCTION) == SECTION_V1_869 + ADDED_V1_870 == SECTION_V1_870 <= PRODUCTION_CAP_V1_629
    # and from v1.875 (row BUDGET7b) its 127 on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    assert size(text, PRODUCTION) - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_870
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_870 == ROOM_V1_870


def test_the_readme_less_v1_870_has_v1_869s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_870(text).encode("utf-8")).hexdigest() == README_SHA256_V1_869
    assert without_v1_870(without_v1_870(text)) == without_v1_870(text)
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_870(text)) != []


def test_design_5_2_states_v1_870_after_v1_869_and_restates_the_room():
    design = DESIGN.read_text(encoding="utf-8")
    lines = design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0].split("\n")
    [mine] = [line for line in lines if line.startswith("- v1.870 ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("- v1.869 README room (row DOC72, ")
    assert lines[at + 1].startswith("- v1.872 README 503 close (row DOC76, ")  # from v1.872 (row DOC76)
    assert lines[at + 2].startswith("- v1.875 README a limiter of your own (row BUDGET7b, ")  # from v1.875 (row BUDGET7b)
    assert lines[at + 3].startswith("- v1.885 README outage replay (row DOC77; ")  # from v1.885
    assert lines[at + 4].startswith("- v1.886 README whole-call deadline (row DOC78, ")  # from v1.886
    assert lines[at + 5].startswith("- v1.887 README deadline record under a monitor (row T130, ")  # from v1.887
    assert lines[at + 6].startswith("- v1.888 README deadline runs on (row T131, ")  # from v1.888
    assert lines[at + 7].startswith("- v1.895 README deadline count (row DOC80; ")  # from v1.895
    assert lines[at + 8].startswith("- v1.897 README workflow deadline (row DOC81; ")  # from v1.897
    assert lines[at + 9].startswith("- v1.898 README hand-off deadline (row DOC82; ")  # from v1.898
    assert lines[at + 10].startswith("- v1.902 README pair deadline (row DOC83; ")  # from v1.902
    assert lines[at + 11].startswith("- v1.907 README later-call deadline (row DOC84; ")  # from v1.907
    assert lines[at + 12].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909
    assert lines[at + 13].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 14].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 16].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 17].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 18].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 19].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 20].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 21].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 22].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 23].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 24].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 25].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert mine.startswith("- v1.870 README rate-limit replays (row DOC73, review iter-778 should-fix 1 and 2; 4.6 "
                           "v1.804 and v1.820, 12.7 v1.857 and v1.858, 12.33 v1.822 and v1.824): the paragraph on "
                           "rate limits ")
    for words in ("`## Under a request limit` section of evidence/routerbench/RESULTS.md and of "
                  "evidence/llmrouterbench/RESULTS.md", "bar 0.8 `cost_effective`'s `success` unlimited and limited",
                  "the limited `success`'s range over seeds 0 to 4",
                  "that this `success` is a floor, since a refused call counts as wrong and a caller would queue or "
                  "retry it",
                  "so v1.850's paragraph on the health rule still comes right after the one on rate limits",
                  "v1.869's room sentence (above) is restated in place.",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_readme_rate_limit_replays_v1_870.py.") and mine.isascii()
    # the one room sentence, restated in place in v1.869's bullet: v1.870's figures until v1.872 (row DOC76) restated
    # it with its own (tests/test_readme_503_close_v1_872.py), then v1.875 (row BUDGET7b) with its own
    # (tests/test_readme_limiter_v1_875.py), then v1.885 (row DOC77) with its own
    assert design.count("Room, as of v1.") == 1 and "Room, as of v1.870: " not in design
    now = SECTION_V1_870 + ADDED_V1_872 + ADDED_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035
    assert design.count(f"Room, as of v1.1041: `## Running it in production` is {now:,} of its {PRODUCTION_CAP:,}-byte "
                        f"cap (v1.1041), {PRODUCTION_CAP - now:,} bytes of room, which the README words of later rows "
                        "share.") == 1
    assert lines[at - 1].count("Room, as of v1.1041: ") == 1


def test_the_changelog_holds_v1_870_and_its_clause_left_the_status_line():
    # named ..._ends_the_status_line until v1.875 (row BUDGET7b), whose clause pushed this one off
    # named test_the_changelog_holds_v1_870_and_its_clause_comes_third_in_the_status_line until v1.874 (row T126),
    # whose clause pushed v1.869's off (it came fourth from v1.873, row BUDGET7a)
    # named test_the_changelog_ends_with_v1_870_and_the_status_line_leads_with_it until v1.871 (row HEALTH2), whose
    # line follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.872 (row DOC76),
    # whose clause led before v1.871's (review iter-784 nit 1)
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-213]
    assert last.startswith("- v1.870 (2026-12-08): docs and tests (5.2, row DOC73). README's paragraph on rate limits "
                           "ends with one sentence that links the request-limit sections of RouterBench's and "
                           "LLMRouterBench's RESULTS.md")
    assert last.count("with the limited `success`'s range over seeds 0 to 4") == 1  # review iter-778 should-fix 2
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.870 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1082, 2026-12-22 (v1.1082, ")
    assert "; v1.870, " not in status and "(row DOC73)" not in status  # from v1.875 (row BUDGET7b)
    assert "; v1.869, " not in status  # from v1.874 (row T126)
    assert status.count("; v1.") == 4 and status.isascii()
