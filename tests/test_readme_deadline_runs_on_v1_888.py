"""DESIGN 5.2 v1.888 (row T131): README's deadline sentence says the deadline stops no route entry started.

v1.887's sentence on `.call`'s whole-call `deadline_s` said it "starts no route entry once S seconds have passed", which
is accurate, but a production reader looking for a time bound could take `deadline_s` for one, since nothing said that a
started provider call, cascade strong leg or procedure runs on (7 v1.876's stated limits; the executor stops no provider
call itself, 7 v1.884's), while a provider taking `time_left_s` bounds its own call (review iter-801 should-fix 2). From
v1.888 it reads "once S seconds have passed, stops none started, and raises", and the record is tied to the cut, "naming
those not started in `.deadline_cut`, with a deadline record under a monitor; a provider taking `time_left_s`, as
`OpenAICompatibleProvider` does, gets the time left" (review iter-802 nit 2). The bytes come from "on the executor's
clock", which 7 v1.876 states and the paragraph's pointer names: 5 bytes more in all, so DESIGN 5.2's one room sentence,
restated in place, says 29,998 of the section's 30,000-byte cap, 2 bytes of room. The README less v1.888's words is
v1.887's byte for byte (without_v1_888), and every README transcript keeps its bytes. A docs slice: no package module
changes. Row T132 (review iter-803 nit 1) adds the procedure case live, beside the plain entry and the cascade strong
leg, where 7 v1.876's stated limits had pinned it only in words: a procedure's next model call runs after one that
passed the deadline, on a provider that takes no `time_left_s`. From v1.905 (row DEADLINE9) a cascade's strong leg
and a procedure's model call reached with no time left are not made, whatever the provider (7 v1.905), so the two
tests of those cases pin that instead, and a plain entry's call still runs on.
"""

import hashlib
import inspect
import re
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Executor, ProcedureResult
from test_cascade_rate_limits import CID, _router as cascade_router
from test_executor_health import MESSAGES, Clock, _called, _down, _executor, _ok
from test_executor_time_left import _slow
from test_procedure_rate_limits import PID, SMALL, _proc, _router as procedure_router
from test_readme_outage_replay_v1_885 import PROMOTE_LEAD
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035  # v1.898 (row DOC82)
from test_readme_trim import (DEADLINE_V1_887, DEADLINE_V1_888, GROWN_V1_888, HEALTH_END_V1_884, HEALTH_LEAD,
                              OUTAGE_V1_886, README_SHA256_V1_886, README_SHA256_V1_887, SWAPS_V1_888, without_v1_887,
                              without_v1_888, without_v1_895)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_887, SECTION_V1_888, ROOM_V1_888 = 29_993, 29_998, 2
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
CODE = re.compile(r"`([^`]+)`")
RUNS_ON = " once S seconds have passed, stops none started, and raises as a route that ran out does, "
RECORD = (" naming those not started in `.deadline_cut`, with a deadline record under a monitor; a provider taking "
          "`time_left_s`, as `OpenAICompatibleProvider` does, gets the time left.")
POINTER = "[DESIGN 7](DESIGN.md#7-execution-with-fallback-executorpy)"


def _readme():
    return README.read_text(encoding="utf-8")


def _health(text):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(HEALTH_LEAD)]
    return found


def _design():
    return DESIGN.read_text(encoding="utf-8")


def _five2():
    return _design().split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0].split("\n")


def _deadline_records(records):
    return [r for r in records if "deadline_event" in r]


# --- the README words -------------------------------------------------------------------------------------------

def test_the_sentence_says_the_deadline_stops_none_started():
    text = without_v1_895(_readme())  # from v1.895 (row DOC80), which names the count here: v1.894's words
    assert DEADLINE_V1_888.count(RUNS_ON) == 1 and DEADLINE_V1_888.endswith(RECORD)
    assert text.count(DEADLINE_V1_888) == 1 and text.count(DEADLINE_V1_887) == 0
    assert "on the executor's clock" not in text and "a monitor gets a deadline record" not in text
    # the same four names, each checked against the code by tests/test_readme_deadline_v1_886.py
    assert CODE.findall(DEADLINE_V1_888) == CODE.findall(DEADLINE_V1_887) == [
        "Executor.call(..., deadline_s=S)", ".deadline_cut", "time_left_s", "OpenAICompatibleProvider"]
    assert text.lower().count("deadline") == DEADLINE_V1_888.lower().count("deadline") == 3


def test_only_the_stated_wordings_changed():
    assert SWAPS_V1_888 == ((DEADLINE_V1_887, DEADLINE_V1_888),)
    back = (DEADLINE_V1_888
            .replace(" once S seconds have passed, stops none started, and raises ",
                     " once S seconds have passed on the executor's clock and raises ")
            .replace("`.deadline_cut`, with a deadline record under a monitor; a provider taking",
                     "`.deadline_cut`; a monitor gets a deadline record and a provider taking")
            .replace(" does, gets the time left.", " does, the time left."))
    assert back == DEADLINE_V1_887
    assert DEADLINE_V1_888.isascii() and "\n" not in DEADLINE_V1_888 and "v1." not in DEADLINE_V1_888


def test_the_sentence_still_ends_the_health_paragraph_and_the_promotion_one_follows():
    text = without_v1_895(_readme())  # from v1.895 (row DOC80), which names the count here: v1.894's words
    assert _health(text).endswith(HEALTH_END_V1_884 + OUTAGE_V1_886 + DEADLINE_V1_888)
    found = paragraphs(text, PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(HEALTH_LEAD)]
    assert found[at + 1].startswith(PROMOTE_LEAD)
    assert len(found) == len(paragraphs(without_v1_888(text), PRODUCTION))


def test_the_clock_words_left_out_are_in_design_7_which_the_paragraph_names():
    assert _health(_readme()).count(POINTER) == 1
    design = _design()
    [cut] = [line for line in design.split("\n") if line.startswith("  - The cut: with a deadline the call reads ")]
    assert cut.startswith("  - The cut: with a deadline the call reads `clock` once right after its checks")
    assert cut.count("its route loop reads `clock` again before each entry it would start") == 1
    assert inspect.signature(Executor).parameters["clock"].default is not inspect.Parameter.empty


def test_design_7_states_that_the_deadline_stops_none_started():
    lines = _design().split("\n")
    assert sum(line.startswith("  - Stated limits: the deadline stops no entry once started, so a provider call, a "
                               "cascade's strong leg after its cheap one and a procedure's model calls run as before")
               for line in lines) == 1
    assert sum(line.startswith("  - Stated limits: the executor stops no provider call itself: a provider that takes "
                               "the keyword bounds its own call by it") for line in lines) == 1


# --- a started entry runs on ----------------------------------------------------------------------------------------

def test_a_plain_entry_whose_call_passes_the_deadline_still_answers():
    clock = Clock()
    executor, provider, log, _ = _executor({"f/a": _slow(clock, 5.0, _ok), "f/b": _ok, "f/c": _ok}, clock=clock)
    result = executor.call("o", MESSAGES, deadline_s=3.0)
    assert result.model == "f/a" and _called(provider) == ["f/a"] and clock.now == 5.0
    assert log.records and _deadline_records(log.records) == []


def test_a_cascade_s_strong_leg_after_a_cheap_leg_that_passed_the_deadline_is_not_made():
    # named test_a_cascade_s_strong_leg_runs_after_a_cheap_leg_that_passed_the_deadline until v1.905 (row
    # DEADLINE9), from which a strong leg reached with no time left is not made, whatever the provider (7 v1.905)
    # under cost_effective the route is (the cascade, f/p, f/s); a truthy signal hands the call up to f/s
    clock = Clock()
    executor, provider, log, _ = _executor({"f/c": _slow(clock, 15.0, _ok), "f/s": _ok, "f/p": _ok}, clock=clock,
                                           router=cascade_router())
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("t", MESSAGES, "cost_effective", signals={"sig": lambda text: True}, prompt_tokens=1000,
                      deadline_s=10.0)
    assert _called(provider) == ["f/c"] and clock.now == 15.0 and raised.value.deadline_cut == ("f/p", "f/s")
    assert [(r["model"], r["cascade"], r["outcome"]) for r in log.records if "outcome" in r] == [
        ("f/c", CID, "ok"), ("f/s", CID, "error")]
    assert len(_deadline_records(log.records)) == 1


def test_a_procedure_s_next_model_call_after_one_that_passed_the_deadline_is_not_made():
    # named test_a_procedure_s_next_model_call_runs_after_one_that_passed_the_deadline until v1.905 (row DEADLINE9)
    # under cost_effective the route is (the procedure, f/b); each model call of its handle takes 5 s on the clock, so
    # the first ends at 5.0, past the 3.0 deadline, and from v1.905 the second is not made, though FakeProvider takes
    # no time_left_s (7 v1.905): it raises into fn, so the procedure fails and the loop's read for f/b cuts it
    clock = Clock()
    executor, provider, log, _ = _executor({"f/m": _slow(clock, 5.0, _ok), "f/b": _ok}, clock=clock,
                                           router=procedure_router())
    after_first = []

    def run(value, call):
        first = call(SMALL)
        after_first.append(clock.now)
        return ProcedureResult(first + call(SMALL))

    with pytest.raises(AllModelsFailed) as raised:
        executor.call("t", MESSAGES, "cost_effective", procedures=[_proc(run)], deadline_s=3.0)
    assert (raised.value.decision.primary, raised.value.decision.fallbacks) == (PID, ("f/b",))
    assert after_first == [5.0] and _called(provider) == ["f/m"] and clock.now == 5.0
    assert raised.value.deadline_cut == ("f/b",)
    assert [(r["model"], r["outcome"]) for r in log.records if "outcome" in r] == [
        ("f/m", "ok"), ("f/m", "error"), (PID, "error")]
    [closing] = [r for r in log.records if r.get("model") == PID]
    assert closing["model_calls"] == 2 and len(_deadline_records(log.records)) == 1


def test_a_cut_call_s_deadline_record_is_its_last():
    clock = Clock()
    executor, provider, log, _ = _executor({"f/a": _slow(clock, 5.0, _down), "f/b": _ok, "f/c": _ok}, clock=clock)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert raised.value.deadline_cut == ("f/b", "f/c") and _called(provider) == ["f/a"]
    assert _deadline_records(log.records) == [log.records[-1]]
    assert log.records[-1]["deadline_event"] == "cut" and log.records[-1]["deadline_cut"] == ["f/b", "f/c"]


# --- bytes and transcripts ----------------------------------------------------------------------------------------

def test_the_section_holds_the_stated_room():
    text = _readme()
    assert GROWN_V1_888 == len(DEADLINE_V1_888.encode("utf-8")) - len(DEADLINE_V1_887.encode("utf-8")) == 5
    assert size(without_v1_888(text), PRODUCTION) == SECTION_V1_887
    # from v1.898 (row DOC82), whose swaps take GROWN_V1_898 (-33) off the section
    assert size(text, PRODUCTION) - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_887 + GROWN_V1_888 == SECTION_V1_888 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_888 == ROOM_V1_888


def test_the_readme_less_v1_888_has_v1_887s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_888(text).encode("utf-8")).hexdigest() == README_SHA256_V1_887
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_888(text)) != []
    # without_v1_887 reads through without_v1_888, so it still gives v1.886's bytes
    assert hashlib.sha256(without_v1_887(text).encode("utf-8")).hexdigest() == README_SHA256_V1_886


def test_without_v1_888_returns_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_888(without_v1_888(text)) == without_v1_888(text) != text
    assert without_v1_888("no such words") == "no such words"


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_5_2_states_v1_888_after_v1_887_and_restates_the_room():
    lines = _five2()
    [mine] = [line for line in lines if line.startswith("- v1.888 ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("- v1.887 README deadline record under a monitor (row T130, ")
    assert lines[at + 1].startswith("- v1.895 README deadline count (row DOC80; ")  # from v1.895 (row DOC80)
    assert lines[at + 2].startswith("- v1.897 README workflow deadline (row DOC81; ")  # from v1.897
    assert lines[at + 3].startswith("- v1.898 README hand-off deadline (row DOC82; ")  # from v1.898
    assert lines[at + 4].startswith("- v1.902 README pair deadline (row DOC83; ")  # from v1.902
    assert lines[at + 5].startswith("- v1.907 README later-call deadline (row DOC84; ")  # from v1.907
    assert lines[at + 6].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909
    assert lines[at + 7].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 8].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 10].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 11].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 12].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 13].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 14].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 15].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 16].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 17].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 18].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 19].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert mine.startswith("- v1.888 README deadline runs on (row T131, review iter-801 should-fix 2 and iter-802 nits "
                           "1 to 4; 7 v1.876, v1.878 and v1.884): in the sentence v1.887 rewords, `once S seconds have "
                           "passed on the executor's clock and raises` becomes `once S seconds have passed, stops none "
                           "started, and raises`")
    for words in ("the deadline stops no entry once started",
                  "the executor stops no provider call itself (7 v1.884's)",
                  "so a reader does not take `deadline_s` for a bound on a call's time",
                  "7 v1.876 states that the route loop reads the executor's `clock`, and the paragraph's pointer names 7",
                  "so the record is the cut's, as only a call the deadline cut writes one, and only under a monitor "
                  "(7 v1.878; review iter-802 nit 2)",
                  "(review iter-802 nit 3)",
                  "`those` are the route entries that clause speaks of (review iter-802 nit 1)",
                  "The sentence keeps its four backticked names, each checked against the code by a test, and "
                  "README's three mentions of a deadline.",
                  "A test pins that a started entry runs on",
                  "The paragraph on promotion still comes right after the one on the health rule.",
                  "v1.869's room sentence (above) is restated in place.",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_readme_deadline_runs_on_v1_888.py.") and mine.isascii()
    assert len(mine.encode("utf-8")) <= 6_000
    design = _design()
    assert design.count("Room, as of v1.") == 1
    # from v1.895 (row DOC80) the sentence was v1.895's with v1.888's figures, since its swaps net 0 bytes
    # (GROWN_V1_895 in tests/test_readme_trim.py); from v1.898 (row DOC82) it is v1.898's, its figures moved by
    # GROWN_V1_898
    assert design.count(f"Room, as of v1.1041: `## Running it in production` is {SECTION_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035:,} of "
                        f"its {PRODUCTION_CAP:,}-byte cap (v1.1041), {ROOM_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + PRODUCTION_CAP - PRODUCTION_CAP_V1_629:,} bytes of room, which "
                        "the README words of later rows share.") == 1
    [b869] = [line for line in lines if line.startswith("- v1.869 ")]
    assert b869.count("Room, as of v1.1041: ") == 1


def test_the_changelog_holds_v1_888_before_v1_889_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_ends_the_status_line until v1.893 (row DEADLINE3), whose line follows v1.892's and
    # whose clause leads, pushing this one off
    # named ..._and_its_clause_comes_fourth until v1.892 (row DEADLINE2), whose line follows v1.891's and whose
    # clause leads, pushing v1.887's off
    # named ..._and_its_clause_comes_third until v1.891 (row T134), whose line follows v1.890's and whose clause
    # leads
    # named ..._and_its_clause_comes_second until v1.890 (row T133), whose line follows v1.889's and whose clause
    # leads
    # named test_the_changelog_ends_with_v1_888_and_the_status_line_leads_with_it until v1.889 (row DOC79), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-197]  # from v1.893 (row DEADLINE3)
    assert changelog[-196].startswith("- v1.889 (2026-12-09): ")
    assert changelog[-195].startswith("- v1.890 (2026-12-10): ")  # from v1.890 (row T133)
    assert changelog[-194].startswith("- v1.891 (2026-12-10): ")  # from v1.891 (row T134)
    assert changelog[-193].startswith("- v1.892 (2026-12-10): ")  # from v1.892 (row DEADLINE2)
    assert changelog[-192].startswith("- v1.893 (2026-12-10): ")  # from v1.893 (row DEADLINE3)
    assert last.startswith("- v1.888 (2026-12-09): docs and tests (5.2, row T131, review iter-801 should-fix 2 and "
                           "iter-802 nits 1 to 4). README's sentence on `.call`'s whole-call `deadline_s` says the "
                           "deadline stops no route entry started")
    assert last.count("ties the deadline record to the cut, under a monitor, leaving the clock it reads to DESIGN 7") == 1
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.888 ") for line in changelog) == 1
    assert changelog[-198].startswith("- v1.887 (2026-12-09): ")
    status = _design().split("\n")[2]
    # v1.893 (row DEADLINE3) pushed this one off; the newest version leads, and the oldest clause kept ends it
    # (v1.891's at v1.895, row T134), which the end pin below names
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")
    assert "; v1.888, " not in status and "(row T131)" not in status
    assert status.count("; v1.") == 4 and status.isascii()
    assert status.endswith("with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
