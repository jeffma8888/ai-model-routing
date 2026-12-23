"""DESIGN 5.2 v1.887 (row T130): README's deadline sentence says a monitor gets the deadline record.

v1.886's sentence on `.call`'s whole-call `deadline_s` said "it logs a deadline record" with no condition, while only a
cut call under a monitor writes one (7 v1.878; `Executor`'s `monitor` is None by default), and the paragraph on rate
limits says "under a monitor" of its throttle record (review iter-801 should-fix 1). From v1.887 the clause reads "a
monitor gets a deadline record and a provider taking `time_left_s`, as `OpenAICompatibleProvider` does, the time left",
and "naming the entries not started" reads "naming those not started", their antecedent "route entry" being in the same
clause: 5 bytes fewer, so DESIGN 5.2's one room sentence, restated in place, says 29,993 of the section's 30,000-byte
cap, 7 bytes of room. The README less v1.887's words is v1.886's byte for byte (without_v1_887), and every README
transcript keeps its bytes. A test here pins that the record is a monitor's. A docs slice: no package module changes.
"""

import ast
import hashlib
import inspect
import re
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Executor
from test_executor_health import MESSAGES, Clock, FakeProvider, _called, _down, _executor, _ok, _router
from test_executor_time_left import _slow
from test_readme_outage_replay_v1_885 import PROMOTE_LEAD
from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import (DEADLINE_V1_886, DEADLINE_V1_887, GROWN_V1_887, HEALTH_END_V1_884, HEALTH_LEAD,
                              OUTAGE_V1_886, README_SHA256_V1_885, README_SHA256_V1_886, SWAPS_V1_887, without_v1_886,
                              without_v1_887, without_v1_888)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
EXECUTOR = ROOT / "model_routing" / "executor.py"
SECTION_V1_886, SECTION_V1_887, ROOM_V1_887 = 29_998, 29_993, 7
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
CODE = re.compile(r"`([^`]+)`")
RECORD = "; a monitor gets a deadline record and a provider taking `time_left_s`, as `OpenAICompatibleProvider` does, "


def _readme():
    return README.read_text(encoding="utf-8")


def _health(text):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(HEALTH_LEAD)]
    return found


def _five2():
    design = DESIGN.read_text(encoding="utf-8")
    return design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0].split("\n")


# --- the README words -------------------------------------------------------------------------------------------

def test_the_sentence_says_a_monitor_gets_the_deadline_record():
    text = without_v1_888(_readme())  # from v1.888 (row T131), which rewords the sentence again
    assert DEADLINE_V1_887.count(RECORD + "the time left.") == 1 and DEADLINE_V1_887.endswith(RECORD + "the time left.")
    assert text.count(DEADLINE_V1_887) == 1 and text.count(DEADLINE_V1_886) == 0
    assert "it logs a deadline record" not in text and "naming the entries not started" not in text
    # the sibling clause the paragraph on rate limits words for its throttle record
    assert text.count("under a monitor it writes a throttle record") == 1
    # the same four names, each checked against the code by tests/test_readme_deadline_v1_886.py
    assert CODE.findall(DEADLINE_V1_887) == CODE.findall(DEADLINE_V1_886) == [
        "Executor.call(..., deadline_s=S)", ".deadline_cut", "time_left_s", "OpenAICompatibleProvider"]
    assert text.lower().count("deadline") == DEADLINE_V1_887.lower().count("deadline") == 3


def test_only_the_two_wordings_changed():
    assert SWAPS_V1_887 == ((DEADLINE_V1_886, DEADLINE_V1_887),)
    assert DEADLINE_V1_887.replace("naming those not started", "naming the entries not started").replace(
        "; a monitor gets a deadline record and a provider", "; it logs a deadline record and gives a provider") \
        == DEADLINE_V1_886
    assert DEADLINE_V1_887.isascii() and "\n" not in DEADLINE_V1_887 and "v1." not in DEADLINE_V1_887


def test_the_sentence_still_ends_the_health_paragraph_and_the_promotion_one_follows():
    text = without_v1_888(_readme())  # from v1.888 (row T131)
    assert _health(text).endswith(HEALTH_END_V1_884 + OUTAGE_V1_886 + DEADLINE_V1_887)
    found = paragraphs(text, PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(HEALTH_LEAD)]
    assert found[at + 1].startswith(PROMOTE_LEAD)
    assert len(found) == len(paragraphs(without_v1_887(text), PRODUCTION))


# --- the record is a monitor's ------------------------------------------------------------------------------------

def test_the_record_writer_does_nothing_without_a_monitor():
    assert inspect.signature(Executor).parameters["monitor"].default is None
    tree = ast.parse(EXECUTOR.read_text(encoding="utf-8"))
    [writer] = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "_deadline_record"]
    body = writer.body[1:] if isinstance(writer.body[0], ast.Expr) else writer.body
    [guard] = body
    assert isinstance(guard, ast.If) and not guard.orelse
    assert ast.unparse(guard.test) == "self.monitor is not None"
    assert "self.monitor.record" in ast.unparse(guard)


def test_a_cut_call_under_a_monitor_writes_the_record_and_an_uncut_one_none():
    clock = Clock()
    executor, provider, log, _ = _executor({"f/a": _slow(clock, 5.0, _down), "f/b": _ok, "f/c": _ok}, clock=clock)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert raised.value.deadline_cut == ("f/b", "f/c")
    assert [r["deadline_cut"] for r in log.records if "deadline_event" in r] == [["f/b", "f/c"]]
    # the call's last record, as tests/test_readme_deadline_v1_886.py checks (review iter-802 nit 4)
    assert log.records[-1]["deadline_event"] == "cut" and log.records[-1]["deadline_cut"] == ["f/b", "f/c"]
    clock = Clock()
    executor, provider, log, _ = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok}, clock=clock)
    assert executor.call("o", MESSAGES, deadline_s=3.0).model == "f/a"
    assert log.records and not any("deadline_event" in r for r in log.records)


def test_a_cut_call_without_a_monitor_still_raises_with_deadline_cut():
    clock = Clock()
    provider = FakeProvider({"f/a": _slow(clock, 5.0, _down), "f/b": _ok, "f/c": _ok})
    executor = Executor(_router(), provider, clock=clock, random=lambda: 0.0)
    assert executor.monitor is None
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert raised.value.deadline_cut == ("f/b", "f/c") and _called(provider) == ["f/a"]


# --- bytes and transcripts ----------------------------------------------------------------------------------------

def test_the_section_less_v1_888_holds_v1_887s_room():
    # named test_the_section_holds_the_stated_room until v1.888 (row T131), whose 5 bytes the section less
    # v1.888's words leaves out (tests/test_readme_deadline_runs_on_v1_888.py states the room from v1.888)
    text = without_v1_888(_readme())
    assert GROWN_V1_887 == len(DEADLINE_V1_887.encode("utf-8")) - len(DEADLINE_V1_886.encode("utf-8")) == -5
    assert size(without_v1_887(text), PRODUCTION) == SECTION_V1_886
    assert size(text, PRODUCTION) == SECTION_V1_886 + GROWN_V1_887 == SECTION_V1_887 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_887 == ROOM_V1_887


def test_the_readme_less_v1_887_has_v1_886s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_887(text).encode("utf-8")).hexdigest() == README_SHA256_V1_886
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_887(text)) != []
    # without_v1_886 reads through without_v1_887, so it still gives v1.885's bytes
    assert hashlib.sha256(without_v1_886(text).encode("utf-8")).hexdigest() == README_SHA256_V1_885


def test_without_v1_887_returns_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_887(without_v1_887(text)) == without_v1_887(text) != text
    assert without_v1_887("no such words") == "no such words"


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_5_2_states_v1_887_after_v1_886():
    # named ..._and_restates_the_room until v1.888 (row T131), whose bullet restates the room sentence
    lines = _five2()
    [mine] = [line for line in lines if line.startswith("- v1.887 ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("- v1.886 README whole-call deadline (row DOC78, ")
    assert lines[at + 1].startswith("- v1.888 README deadline runs on (row T131, ")  # from v1.888
    assert lines[at + 2].startswith("- v1.895 README deadline count (row DOC80; ")  # from v1.895
    assert lines[at + 3].startswith("- v1.897 README workflow deadline (row DOC81; ")  # from v1.897
    assert lines[at + 4].startswith("- v1.898 README hand-off deadline (row DOC82; ")  # from v1.898
    assert lines[at + 5].startswith("- v1.902 README pair deadline (row DOC83; ")  # from v1.902
    assert lines[at + 6].startswith("- v1.907 README later-call deadline (row DOC84; ")  # from v1.907
    assert lines[at + 7].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909
    assert lines[at + 8].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 9].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 11].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 12].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 13].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 14].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 15].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 16].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 17].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 18].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 19].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 20].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert mine.startswith("- v1.887 README deadline record under a monitor (row T130, review iter-801 should-fix 1; "
                           "7 v1.878): in the sentence v1.886 ends the paragraph on the health rule with, `it logs a "
                           "deadline record and gives a provider` becomes `a monitor gets a deadline record and a "
                           "provider`, since only a cut call under a monitor writes that record")
    for words in ("`Executor`'s `monitor` is None by default",
                  "as the paragraph on rate limits says `under a monitor` of its throttle record",
                  "`naming the entries not started` becomes `naming those not started`",
                  "so v1.886's bullet (above) reads, from v1.887, `that a monitor gets a deadline record (7 v1.878)` "
                  "for its `that it logs a deadline record (7 v1.878)`.",
                  "The sentence keeps its four backticked names, each checked against the code by a test, and "
                  "README's three mentions of a deadline.",
                  "A test pins that the record is a monitor's",
                  "The paragraph on promotion still comes right after the one on the health rule.",
                  "v1.869's room sentence (above) is restated in place.",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_readme_deadline_record_v1_887.py.") and mine.isascii()
    assert len(mine.encode("utf-8")) <= 6_000
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count("Room, as of v1.") == 1
    # from v1.888 (row T131) the one room sentence is restated as of v1.888 (tests/test_readme_deadline_runs_on_v1_888.py)
    assert design.count("Room, as of v1.887: ") == 0
    [b869] = [line for line in lines if line.startswith("- v1.869 ")]
    assert b869.count("Room, as of v1.1041: ") == 1


def test_the_changelog_holds_v1_887_before_v1_888_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_ends_the_status_line until v1.892 (row DEADLINE2), whose line follows v1.891's and
    # whose clause leads, pushing this one off
    # named ..._and_its_clause_comes_fourth until v1.891 (row T134), whose line follows v1.890's and whose clause
    # leads, pushing v1.886's off
    # named ..._and_its_clause_comes_third until v1.890 (row T133), whose line follows v1.889's and whose clause
    # leads
    # named ..._and_its_clause_comes_second until v1.889 (row DOC79), whose line follows v1.888's and whose clause
    # leads
    # named test_the_changelog_ends_with_v1_887_and_the_status_line_leads_with_it until v1.888 (row T131), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-198]  # from v1.892 (row DEADLINE2)
    assert changelog[-197].startswith("- v1.888 (2026-12-09): ")
    assert changelog[-196].startswith("- v1.889 (2026-12-09): ")  # from v1.889 (row DOC79)
    assert changelog[-195].startswith("- v1.890 (2026-12-10): ")  # from v1.890 (row T133)
    assert changelog[-194].startswith("- v1.891 (2026-12-10): ")  # from v1.891 (row T134)
    assert changelog[-193].startswith("- v1.892 (2026-12-10): ")  # from v1.892 (row DEADLINE2)
    assert last.startswith("- v1.887 (2026-12-09): docs and tests (5.2, row T130, review iter-801 should-fix 1). "
                           "README's sentence on `.call`'s whole-call `deadline_s` says a monitor gets the deadline "
                           "record, which only a cut call under a monitor writes, where v1.886 said the call logs one")
    assert last.count("names those not started in `.deadline_cut`") == 1
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.887 ") for line in changelog) == 1
    assert changelog[-199].startswith("- v1.886 (2026-12-09): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    # v1.892 (row DEADLINE2) pushed this one off; the newest version leads, and the oldest clause kept ends it
    # (v1.891's at v1.895, row T134), which the end pin below names
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")
    assert "; v1.887, " not in status and "(row T130)" not in status
    assert status.count("; v1.") == 4 and status.isascii()
    assert status.endswith("with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
