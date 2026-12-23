"""DESIGN 5.2 v1.902 (row DOC83): README's production deadline sentence names `.call_pair` and a pair harness.

From v1.899 `.call_pair` takes a whole-call `deadline_s`, from v1.900 a harness whose signature takes `time_left_s`
is passed the time left, and from v1.901 a hand-off given a `harness` takes a deadline too (DESIGN 7 v1.899 to
v1.901). Yet the sentence on a deadline in `## Running it in production` said "`Executor.call(..., deadline_s=S)`,
or `.call_delegated` with no `harness` (refused beside one)" (v1.898), a refusal the code no longer makes, and named
no `.call_pair`. From v1.902 its subject is "`Executor.call(..., deadline_s=S)`, `.call_pair` or `.call_delegated`",
27 bytes fewer, and its last clause names "a pair harness taking it" beside the provider, 28 bytes more
(SWAPS_V1_902, GROWN_V1_902 1 in all). The section is 29,966 bytes, 34 of room, and DESIGN 5.2's one room sentence is
restated in place. The README less v1.902's words is v1.901's byte for byte (without_v1_902), and every README
transcript keeps its bytes. A docs slice: no package module changes.
"""

import hashlib
import inspect
import re
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Executor, OpenAICompatibleProvider, report
from test_call_delegated_pair import BRIEF, decide as pair_decide
from test_executor_deadline import Ticking
from test_executor_deadline_pair import FIRST, LEAVES, MESSAGES, ROOTS, SECOND, THIRD, _executor
from test_call_pair import harness as pair_harness
from test_executor_time_left_pair import keyword_only
from test_readme_outage_replay_v1_885 import PROMOTE_LEAD
from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import (DEADLINE_V1_898, DEADLINE_V1_902, GROWN_V1_902, HEALTH_END_V1_884, HEALTH_LEAD,
                              OUTAGE_V1_886, README_SHA256_V1_897, README_SHA256_V1_901, SWAPS_V1_902, without_v1_898,
                              without_v1_902, without_v1_907)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_901, SECTION_V1_902, ROOM_V1_902 = 29_965, 29_966, 34
SUBJECT_V1_898 = " `Executor.call(..., deadline_s=S)`, or `.call_delegated` with no `harness` (refused beside one), starts"
SUBJECT_V1_902 = " `Executor.call(..., deadline_s=S)`, `.call_pair` or `.call_delegated` starts"
LEFT_V1_898 = "; a provider taking `time_left_s`, as `OpenAICompatibleProvider` does, gets the time left."
LEFT_V1_902 = ("; a provider taking `time_left_s`, as `OpenAICompatibleProvider` does, and a pair harness taking it get "
               "the time left.")
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
CODE = re.compile(r"`([^`]+)`")
NO_DASH = ("\u2013", "\u2014")


def _readme():
    return README.read_text(encoding="utf-8")


def _design():
    return DESIGN.read_text(encoding="utf-8")


def _bytes(words):
    return len(words.encode("utf-8"))


# --- the README words -------------------------------------------------------------------------------------------

def test_the_sentence_names_call_pair_and_a_pair_harness_and_no_refusal():
    text = without_v1_907(_readme())  # from v1.907 (row DOC84), whose sentence names the later calls: v1.906's README
    assert text.count(DEADLINE_V1_902) == 1 and text.count(DEADLINE_V1_898) == 0
    assert "refused beside one" not in text
    assert DEADLINE_V1_902.startswith(SUBJECT_V1_902) and DEADLINE_V1_902.endswith(LEFT_V1_902)
    assert CODE.findall(DEADLINE_V1_902) == [
        "Executor.call(..., deadline_s=S)", ".call_pair", ".call_delegated", ".deadline_cut",
        "report(..., deadline_cut=True)", "deadline_cut_calls", "time_left_s", "OpenAICompatibleProvider"]


def test_only_the_stated_wordings_changed():
    assert SWAPS_V1_902 == ((DEADLINE_V1_898, DEADLINE_V1_902),)
    assert DEADLINE_V1_902 == DEADLINE_V1_898.replace(SUBJECT_V1_898, SUBJECT_V1_902).replace(LEFT_V1_898, LEFT_V1_902)
    assert _bytes(SUBJECT_V1_902) - _bytes(SUBJECT_V1_898) == -27
    assert _bytes(LEFT_V1_902) - _bytes(LEFT_V1_898) == 28
    assert GROWN_V1_902 == _bytes(DEADLINE_V1_902) - _bytes(DEADLINE_V1_898) == 1
    assert DEADLINE_V1_902.isascii() and "\n" not in DEADLINE_V1_902 and "v1." not in DEADLINE_V1_902
    assert not any(d in DEADLINE_V1_902 for d in NO_DASH)


def test_the_names_are_the_code_s():
    for method in (Executor.call, Executor.call_pair, Executor.call_delegated):
        param = inspect.signature(method).parameters["deadline_s"]
        assert param.default is None and param.kind is inspect.Parameter.KEYWORD_ONLY, method.__name__
    assert "harness" in inspect.signature(Executor.call_pair).parameters
    assert "time_left_s" in inspect.signature(OpenAICompatibleProvider.complete).parameters


def test_the_sentence_still_ends_the_health_paragraph_and_the_promotion_one_follows():
    text = without_v1_907(_readme())  # from v1.907 (row DOC84), whose sentence names the later calls: v1.906's README
    found = paragraphs(text, PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(HEALTH_LEAD)]
    assert found[at].endswith(HEALTH_END_V1_884 + OUTAGE_V1_886 + DEADLINE_V1_902)
    assert found[at + 1].startswith(PROMOTE_LEAD)
    assert len(found) == len(paragraphs(without_v1_902(text), PRODUCTION))


def test_the_section_holds_the_stated_room():
    text = without_v1_907(_readme())  # from v1.907 (row DOC84), whose sentence names the later calls: v1.906's README
    assert size(without_v1_902(text), PRODUCTION) == SECTION_V1_901
    assert size(text, PRODUCTION) == SECTION_V1_901 + GROWN_V1_902 == SECTION_V1_902 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_902 == ROOM_V1_902


def test_the_readme_less_v1_902_has_v1_901s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_902(text).encode("utf-8")).hexdigest() == README_SHA256_V1_901
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_902(text)) != []
    # without_v1_898 reads through without_v1_900 and so without_v1_902, so it still gives v1.897's bytes
    assert hashlib.sha256(without_v1_898(text).encode("utf-8")).hexdigest() == README_SHA256_V1_897


def test_without_v1_902_returns_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_902(without_v1_902(text)) == without_v1_902(text) != text
    assert without_v1_902("no such words") == "no such words"


# --- the pair paths, as the sentence says ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["call_pair", "hand_off"])
def test_a_cut_pair_path_raises_with_the_pairs_not_started_and_its_record_is_counted(path):
    ex, monitor = _executor(Ticking())   # reads 0, 1 and 2 to 3 for the first pair: elapsed 4.0 before the second
    calls = []
    with pytest.raises(AllModelsFailed) as raised:
        if path == "call_pair":
            ex.call_pair("t", ROOTS, LEAVES, MESSAGES, pair_harness(calls, {FIRST: "outage"}), deadline_s=4)
        else:
            ex.call_delegated(pair_decide(), BRIEF, harness=pair_harness(calls, {FIRST: "outage"}), deadline_s=4)
    assert raised.value.deadline_cut == (SECOND, THIRD)    # the pairs not started
    assert len(calls) == 1                                 # the first pair ran to its end: none started is stopped
    assert [(r.get("model"), r.get("outcome") or r.get("deadline_event")) for r in monitor.records] == [
        (FIRST, "error"), (None, "cut")]
    [row] = report(monitor.records, by="task", deadline_cut=True)
    assert (row["group"], row["deadline_cut_calls"]) == ("t", 1)


@pytest.mark.parametrize("path", ["call_pair", "hand_off"])
def test_a_pair_harness_taking_time_left_s_gets_the_time_left(path):
    ex, _ = _executor(Ticking())
    got = []
    if path == "call_pair":
        result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, keyword_only(got), deadline_s=10)
    else:
        result = ex.call_delegated(pair_decide(), BRIEF, harness=keyword_only(got), deadline_s=10)
    assert result.text == "answer"
    [(pair, left)] = got
    assert pair == FIRST and isinstance(left, float) and 0.0 < left < 10.0


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_5_2_states_v1_902_after_v1_898_and_restates_the_room():
    design = _design()
    lines = design.split("\n")
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.902 README pair deadline (row DOC83; ")]
    assert lines[at - 1].startswith("- v1.898 README hand-off deadline (row DOC82; ")
    assert lines[at + 1].startswith("- v1.907 README later-call deadline (row DOC84; ")  # from v1.907 (row DOC84)
    assert lines[at + 2].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909
    assert lines[at + 3].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 4].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 6].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 7].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 8].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 9].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 10].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 11].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 12].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 13].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 14].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 15].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    five2 = design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    bullet = lines[at]
    assert five2.count(bullet) == 1
    for words in ("From v1.902 the subject is `Executor.call(..., deadline_s=S)`, `.call_pair` or `.call_delegated`, "
                  "27 bytes fewer",
                  "so the sentence stated a refusal the code no longer makes and named no `.call_pair`",
                  "Its last clause gains `and a pair harness taking it` after the provider's example, its verb `gets` "
                  "becoming `get`, 28 bytes more",
                  "So the section is 29,966 bytes, 27 fewer and 28 more, 34 under its cap",
                  "v1.869's room sentence (above) is restated in place.",
                  "it drops `harness` and gains `.call_pair`",
                  "the paragraph on promotion still comes right after it.",
                  "Stated limits: the sentence does not say from when each path counts its time",
                  "No package module, README transcript or evidence file changes."):
        assert bullet.count(words) == 1, words
    assert bullet.endswith(" Tests: tests/test_readme_pair_deadline_v1_902.py.") and bullet.isascii()
    assert _bytes(bullet) <= 6_000 and not any(d in bullet for d in NO_DASH)
    assert design.count("Room, as of v1.") == 1
    # from v1.907 (row DOC84) the one room sentence is v1.907's (tests/test_readme_later_calls_deadline_v1_907.py)
    assert "Room, as of v1.902: " not in design
    [b869] = [line for line in lines if line.startswith("- v1.869 ")]
    assert b869.count("Room, as of v1.1041: ") == 1  # from v1.907 (row DOC84)


def test_the_statements_v1_902_restates_point_to_it():
    lines = _design().split("\n")
    [b898] = [line for line in lines if line.startswith("- v1.898 README hand-off deadline (row DOC82; ")]
    assert b898.count("reads its record back with `report(..., deadline_cut=True)` and refused a deadline beside a "
                      "harness until v1.901, from which it runs one (restated at v1.902, row DOC83).") == 1
    assert "refuses a deadline beside a harness" not in b898
    [limits] = [line for line in lines if line.startswith("  - Stated limits: the hand-off's time counts from its own "
                                                          "first read, ")]
    assert limits.count("(5.2 v1.898) until row DOC83 restates it (5.2 v1.902; pointer added at v1.902). ") == 1


def test_the_changelog_holds_v1_902_before_v1_903_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_comes_second until v1.907 (row DOC84), whose clause leads, pushing this one off
    # named test_the_changelog_ends_with_v1_902_and_the_status_line_leads_with_it until v1.903 (row DOC49),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-183]
    assert last.startswith("- v1.902 (2026-12-11): docs and tests (5.2, row DOC83). README's sentence on a whole-call "
                           "`deadline_s` in `## Running it in production` names `.call_pair` beside `Executor.call` "
                           "and `.call_delegated`")
    assert last.count("no longer says a hand-off refuses one beside a `harness` (7 v1.899 and v1.901)") == 1
    assert last.count("its time-left clause names a pair harness that takes `time_left_s` beside the provider "
                      "(7 v1.900)") == 1
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and _bytes(last) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.902 ") for line in changelog) == 1
    assert changelog[-184].startswith("- v1.901 (2026-12-10): ")
    assert changelog[-182].startswith("- v1.903 (2026-12-11): ")  # from v1.903 (row DOC49)
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")  # from v1.903 (row DOC49), whose clause leads
    # fifth and last from v1.906 (row VAL2), whose clause led, pushing v1.901's off; gone from v1.907 (row DOC84)
    assert "; v1.902, " not in status and "(row DOC83)" not in status
    assert "names `.call_pair` and a hand-off given a `harness`" not in status
    assert status.count("; v1.") == 4 and status.isascii() and "(row DOC81)" not in status
    assert status.endswith("with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
