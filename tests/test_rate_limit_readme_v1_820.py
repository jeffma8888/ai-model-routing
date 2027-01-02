"""DESIGN 4.6 v1.820 (row DOC67): README's paragraph on rate limits restated for v1.810 to v1.818.

v1.804's paragraph (tests/test_rate_limit_readme.py) said nothing of a 429's close (6 v1.810, 4.6 v1.811, 7 v1.812),
a refused call's ID, its throttle record and `report`'s count of them (7 v1.813, 8.1 v1.814, 8.3 and 10 v1.815), or a
pair reserving both sides or neither (7 v1.816), and its pair sentence was the stated limit a reserving harness lifts
(7 v1.818). From v1.820 its words from "raises `RateLimited`" through its pointer are SWAP_V1_820's second string
(tests/test_readme_trim.py): each new clause's key phrase is pinned inside the section and each new claim against the
clause that states it, the section keeps at least ROOM bytes under its 30,000-byte cap, and the README with v1.804's
words put back is v1.819's byte for byte. A docs slice: no package module changes, so these tests passed when written.
"""

import hashlib
import re
from pathlib import Path

import pytest

from test_rate_limit_readme import CHALLENGER_LEAD, ESTIMATE_LEAD, PARAGRAPH, WITHOUT_LATER
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, cap_problems, link_problems, paragraphs, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import (ADDED_V1_804, GROWN_V1_820, LATER, RATE_LEAD, README_SHA256_V1_803, README_SHA256_V1_819,
                              SWAP_V1_820, without_later, without_v1_804, without_v1_820)
from test_readme_trim import without_v1_851  # v1.851 (row T115)
from test_readme_trim import ADDED_V1_824  # v1.824 (row E28b)
from test_readme_trim import GROWN_V1_832  # v1.832 (row E28d)
from test_readme_trim import ADDED_V1_850  # v1.850 (row DOC70)
from test_readme_trim import GROWN_V1_851  # v1.851 (row T115)
from test_readme_trim import GROWN_V1_852  # v1.852 (row T116)
from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import ADDED_V1_875, GROWN_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)
from test_readme_trim import ADDED_V1_889  # v1.889 (row DOC79)
from test_readme_trim import ADDED_V1_897  # v1.897 (row DOC81)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
OLD, NEW = SWAP_V1_820
RESTATED = PARAGRAPH.replace(OLD, NEW, 1)
ROOM = 500  # row DOC67: kept under the cap for the README sentences rows HEALTH1, HEALTH2 and BUDGET7 add
# each new clause's key phrase, in the paragraph's order
KEY_PHRASES = [
    "raises `RateLimited` with the call's `.call_id`",
    "under a monitor it writes a throttle record",
    "`report(..., rate_limited=True)` counts as `rate_limited_calls`",
    "per task after `model-routing report`'s table",
    "A `ProviderError` with `status` 429 from a provider call the executor makes closes that model in the limiter",
    "for its `retry_after` seconds, else `close_s`, at most `max_close_s`",
    "so later calls move past it until then",
    "reserve one request of each side per pair run, both or neither, whatever the harness sends",
    "with `harness_reserves=True` the harness instead gets `reserve(side, tokens)` to reserve each side call it makes",
    "a refusal is raised into it, and one it lets out moves the call on as a provider error does, in no "
    "`rate_limited_calls`",
    "(`DESIGN.md` 4.6, 6, 7, 8.1, 8.3 and 10)",
]


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def _bullet(design, head, nxt, opening):
    part = design[design.index(head):design.index(nxt)]
    [line] = [x for x in part.splitlines() if x.startswith(opening)]
    return line


# --- the paragraph ----------------------------------------------------------------------------------------------------

def test_the_restated_paragraph_is_once_between_the_estimate_and_challenger_paragraphs():
    # v1.851 (row T115) trims the paragraph for room, so its v1.850 words are read through without_v1_851
    # (tests/test_health_readme_v1_851.py)
    text = without_v1_851(read("README.md"))
    found = paragraphs(text, PRODUCTION)
    assert PARAGRAPH.count(OLD) == 1 and text.count(RESTATED) == 1 and found.count(RESTATED) == 1
    at = found.index(RESTATED)
    # from v1.850 (row DOC70) the one on the health rule comes between it and the challenger one
    assert found[at - 1].startswith(ESTIMATE_LEAD) and found[at + 2].startswith(CHALLENGER_LEAD)
    assert found[at + 1].startswith("Off by default, `Executor(..., open_after_errors=N, open_for_s=60.0)` opens a model ")
    assert RESTATED.startswith(RATE_LEAD) and RESTATED.endswith(PARAGRAPH[PARAGRAPH.index(" Grab found that "):])
    assert len(RESTATED.encode("utf-8")) == 1_204 + GROWN_V1_820 == 1_882
    assert RESTATED.isascii() and "v1." not in RESTATED and "```" not in RESTATED
    assert not re.search(r"\brows? [A-Z]+\d", RESTATED) and "/" not in RESTATED.split("](")[0]  # no row, no model ID
    assert RESTATED.count("](") == 1 and link_problems(RESTATED) == []
    # v1.804's pair sentence, the stated limit 7 v1.818 lifts, and its pointer are gone
    assert PARAGRAPH not in text and "per pair run whatever the harness sends" not in text
    assert "(`DESIGN.md` 4.6, 7 and 8.1)" not in text


def test_the_key_phrases_are_new_and_in_the_paragraphs_order():
    at = [RESTATED.index(phrase) for phrase in KEY_PHRASES]
    assert at == sorted(at)
    for phrase in KEY_PHRASES:
        assert NEW.count(phrase) == 1 and OLD.count(phrase) == 0 and PARAGRAPH.count(phrase) == 0, phrase


@pytest.mark.parametrize("phrase", KEY_PHRASES, ids=[p[:40] for p in KEY_PHRASES])
def test_each_new_clause_has_its_key_phrase_inside_the_section(phrase):
    # v1.851 (row T115): v1.850's words, read through without_v1_851 (tests/test_health_readme_v1_851.py)
    section = "\n\n".join(paragraphs(without_v1_851(read("README.md")), PRODUCTION))
    assert section.count(phrase) == 1, phrase


# --- each new claim against the clause that states it -----------------------------------------------------------------

FOUR6 = ("\n### 4.6 ", "\n### 4.7 ")
SIX = ("\n## 6. ", "\n## 7. ")
SEVEN = ("\n## 7. ", "\n## 8. ")
EIGHT = ("\n## 8. ", "\n## 9. ")
TEN = ("\n## 10. ", "\n## 11. ")
V1_812 = "  - v1.812 a 429 closes its model (row BUDGET3, part BUDGET3c, which closes it): "
V1_818 = "  - v1.818 a harness reserves its own side calls (row BUDGET6, review iter-693 should-fix 3): "
CLAIMS = [
    ("with the call's `.call_id`", *SEVEN, "  - v1.813 a refused call's ID (row BUDGET4, part BUDGET4a): ",
     ["also carries `.call_id`, the ID `id_factory` gave that call"]),
    ("under a monitor it writes a throttle record", *SEVEN,
     "  - v1.814 a call refused whole leaves a record (row BUDGET4, part BUDGET4b): ",
     ["under a monitor, a call that raises its own `RateLimited`", "writes one throttle record (8.1 v1.814)"]),
    ("`report(..., rate_limited=True)` counts as `rate_limited_calls`", *EIGHT,
     "  - Count: with `rate_limited=True` each row gains one key, `rate_limited_calls`, ",
     ["the number of the group's throttle records whose `throttle_event` is the string `refused`"]),
    ("per task after `model-routing report`'s table", *TEN,
     "  - v1.815 the calls the rate limiter ended (row BUDGET4, part BUDGET4c, 8.3 v1.815): ",
     ["the text table is followed by one line, `rate_limited_calls by task: <task> <n>, <task> <n>`"]),
    ("A `ProviderError` with `status` 429 from a provider call the executor makes closes that model in the limiter",
     *SEVEN, V1_812,
     ["each provider call the executor makes through its provider",
      "that raises a `ProviderError` whose `status` is the int 429 calls `rate_limiter.close(model, seconds)`"]),
    ("for its `retry_after` seconds, else `close_s`, at most `max_close_s`", *SEVEN, V1_812,
     ["`seconds` is the error's `retry_after` (6 v1.810), or None when it names none, so the limiter's `close_s` "
      "(60 by default) applies, and either is capped at the limiter's `max_close_s` (300 by default)"]),
    ("`retry_after` seconds", *SIX, "- v1.810 retry time (row BUDGET3, part BUDGET3a): ",
     ["the seconds the provider asked the caller to wait before its next request"]),
    ("else `close_s`, at most `max_close_s`", *FOUR6, "  - v1.811 a close (row BUDGET3, part BUDGET3b): ",
     ["`close_s`, the seconds a close lasts when it names none, and `max_close_s`, the most seconds any close lasts"]),
    ("so later calls move past it until then", *SEVEN, V1_812,
     ["Until the close ends, a reservation of that model", "a refused leg or entry moving the call on"]),
    ("both or neither", *SEVEN, "  - v1.816 a pair reserves both sides or neither (row BUDGET5, ",
     ["so a refused pair counts nothing in either window"]),
    ("whatever the harness sends", *SEVEN, "  - v1.799 pairs under a rate limiter (row BUDGET2c3c, ",
     ["Stated limit: the limiter counts one request of each side per pair run, at the hold's sizes, while a harness "
      "may call either side any number of times at any size"]),
    ("with `harness_reserves=True` the harness instead gets `reserve(side, tokens)`", *SEVEN, V1_818,
     ["With it True the executor calls `harness(root, leaf, messages, reserve)`",
      "The pair's own reservation is replaced, not kept for each side's first call"]),
    ("a refusal is raised into it", *SEVEN, V1_818, ["is raised into the harness as the `RateLimited` itself"]),
    ("one it lets out moves the call on as a provider error does", *SEVEN, V1_818,
     ["or let it out, which ends its pair `error`", "and moves the call to the next pair as a `ProviderError` does"]),
    ("in no `rate_limited_calls`", *SEVEN, V1_818,
     ["so `report(..., rate_limited=True)` counts it in no `rate_limited_calls`"]),
    ("(`DESIGN.md` 4.6, 6, 7, 8.1, 8.3 and 10)", *FOUR6, "  - v1.820 README restated (row DOC67): ",
     ["Its one pointer to this file becomes (4.6, 6, 7, 8.1, 8.3 and 10)"]),
]


@pytest.mark.parametrize("words, head, nxt, opening, stated", CLAIMS, ids=[c[0][:40] for c in CLAIMS])
def test_each_new_claim_is_the_clause_that_states_it(words, head, nxt, opening, stated):
    assert NEW.count(words) == 1, words
    line = _bullet(read("DESIGN.md"), head, nxt, opening)
    for phrase in stated:
        assert line.count(phrase) == 1, phrase


# --- the section's room and the README less the restatement -----------------------------------------------------------

def test_the_section_keeps_its_room_and_the_readme_less_the_restatement_is_v1_819s():
    text = read("README.md")
    assert GROWN_V1_820 == 678
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # (HEALTH1's paragraph, 510 bytes with its blank line, takes more than ROOM's 500 and all but 3 of the 513 bytes
    # under the cap, so the sentence row HEALTH2 or BUDGET7 adds needs room made first; DESIGN 5.2 v1.850)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses, in the two pins below (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == 28_809 + GROWN_V1_820 == 29_487 <= PRODUCTION_CAP_V1_629 - ROOM
    assert PRODUCTION_CAP_V1_629 - size(text, PRODUCTION) + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + ADDED_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 == 513 and ADDED_V1_850 == 510 > ROOM
    # v1.851 (row T115): GROWN_V1_851, -250, makes the 3 bytes left 253 (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, +22, makes them 231 (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, -1,505, makes them 1,736 (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, +645, makes them 1,091 (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, +127, makes them 964 (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, +127, makes them 837 (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, +516, makes them 321 (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, +319, makes them 2 (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, -5, makes them 7 (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, +5, makes them 2 (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert PRODUCTION_CAP_V1_629 - size(text, PRODUCTION) == 3 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == 2  # 5 until v1.1035 (row DOC116), 68 until v1.1032 (row DOC114), 23 until v1.1023 (row OUT4b), 92 until v1.1010 (row CAL7c), 91 until v1.956 (row LOG2b), 10 until v1.953 (row LOG3b), 2 until v1.898 (row DOC82), 35 until v1.902 (row DOC83), 34 until v1.907 (row DOC84), 3 until v1.909 (row DOC89), 30 until v1.927 (row DEL1ic2), 19 until v1.928 (row DOC99)
    assert cap_problems(text, PRODUCTION_CAP, PRODUCTION) == []
    v1_819 = without_v1_820(text)
    assert hashlib.sha256(v1_819.encode("utf-8")).hexdigest() == README_SHA256_V1_819 and v1_819 != text
    assert without_v1_820(v1_819) == v1_819  # a text without the restated words is returned as it is
    # v1.824 (row E28b): ADDED_V1_824, its RouterBench sentence (tests/test_evidence_routerbench_rate_limits.py)
    # v1.832 (row E28d): GROWN_V1_832, its evidence sentence and RouterBench Regenerate line (tests/test_evidence_workflow.py)
    # from v1.850 (row DOC70) without_v1_820 takes out the health-rule paragraph too (ADDED_V1_850)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): GROWN_V1_875, its words on a limiter of your own in the rate-limit paragraph and the Limitations line (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    # v1.889 (row DOC79): ADDED_V1_889, its bullet on the adapter's redaction (tests/test_readme_redaction_v1_889.py)
    # v1.897 (row DOC81): ADDED_V1_897, its paragraph on the run's deadline (tests/test_readme_workflow_deadline_v1_897.py)
    # v1.919 (row DOC91): ADDED_V1_919, its `--panel-oracle-k` bullet in the evaluate subsection (tests/test_readme_panel_bound_v1_919.py)
    # v1.922 (row ENSEMBLE4c): GROWN_V1_922, the `--panel-oracle-k` bullet's LLMRouterBench words (tests/test_readme_panel_bound_v1_922.py)
    assert len(text.encode("utf-8")) - len(v1_819.encode("utf-8")) == GROWN_V1_820 + ADDED_V1_824 + GROWN_V1_832 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + GROWN_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980 + ADDED_V1_919 + GROWN_V1_922 + ADDED_V1_889 + ADDED_V1_897
    assert hashlib.sha256(without_v1_804(text).encode("utf-8")).hexdigest() == README_SHA256_V1_803  # reads through it
    # LATER keeps v1.804's bytes as the record of what was added, so the section less LATER keeps its bytes
    assert LATER[-1] == (RATE_LEAD, ADDED_V1_804) and size(without_later(text), PRODUCTION) == WITHOUT_LATER == 18_426
    # every README transcript keeps its bytes: the restated words hold no ```text block
    assert "```" not in OLD and "```" not in NEW


# --- the spec, the changelog and the status line ----------------------------------------------------------------------

def test_design_4_6_states_v1_820_right_after_v1_804():
    design = read("DESIGN.md")
    four6 = design[design.index("\n### 4.6 "):design.index("\n### 4.7 ")]
    rows = [x for x in four6.split("\n") if x]
    [at] = [i for i, x in enumerate(rows) if x.startswith("  - v1.820 README restated (row DOC67): ")]
    assert rows[at - 1].startswith("  - v1.804 README (row BUDGET2d2, the last part of rows BUDGET2d and BUDGET2): ")
    assert rows[at + 1].startswith("  - v1.809 wordings (row T91, ")
    assert rows[at - 1].count(" It says (restated at v1.820, below; row DOC67): that a ") == 1
    mine = rows[at]
    for kept in ("said nothing of what v1.810 to v1.818 added", "so it is restated in place",
                 "(7 v1.813)", "(7 and 8.1 v1.814)", "(8.3 and 10 v1.815)", "(7 v1.812)", "(6 v1.810)", "(4.6 v1.811)",
                 "(7 v1.816)", "(7 v1.799's stated limit)", "(7 v1.818, restated at v1.819)",
                 "it still names no row, version or model ID",
                 "The paragraph is 1,882 bytes, 678 more than v1.804's 1,204, so the section is 29,487 bytes by the "
                 "12.8 measure, 513 under v1.629's 30,000-byte cap, which stays",
                 "which gives v1.819's README byte for byte", "the section less `LATER` stays 18,426",
                 "No package module, evidence file or README transcript changes.",
                 "Tests (tests/test_rate_limit_readme_v1_820.py): "):
        assert mine.count(kept) == 1, kept
    assert mine.isascii() and len(mine.encode("utf-8")) <= 6_000


def test_the_changelog_holds_v1_820_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_820_and_the_status_line_leads_with_it until v1.821 (row T100), whose
    # CHANGELOG line follows it and whose Status clause leads; test_the_changelog_and_the_status_line_hold_v1_820
    # until v1.825 (row E28c), whose clause pushed v1.820's out of the line
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    assert changelog[-383].startswith("- v1.820 (2026-12-05): docs and tests (4.6, row DOC67). README's paragraph on "
                                    "rate limits is restated in place for v1.810 to v1.818: ")
    assert changelog[-383].endswith(" The production section is 29,487 of its 30,000 bytes; no package module, README "
                                  "transcript or evidence file changes.")
    assert len(changelog[-383].encode("utf-8")) <= 600 and changelog[-383].isascii()
    status = read("DESIGN.md").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    # its clause was the line's last from v1.824 (row E28b) until v1.825 (row E28c), whose clause pushed it out
    assert "; v1.820, " not in status and "(row DOC67)" not in status
    assert status.count("; v1.") == 4 and "; v1.819, " not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")
