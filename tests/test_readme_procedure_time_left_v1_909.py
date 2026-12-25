"""DESIGN 5.2 v1.909 (row DOC89): README's production deadline sentence names a procedure's `fn` reading the time left.

From v1.908 a procedure's `fn` reads the time left of the call's deadline through `handle.time_left_s()`, which on a
call with `deadline_s` returns `deadline_s` less the time since the call's first read and on one without returns None
(DESIGN 4.5 and 7 v1.908). Yet the sentence on a deadline in `## Running it in production` named only a provider and a
pair harness as getting the time left. From v1.909 it gains, right before its full stop, ", and a procedure's `fn`
reads it with `handle.time_left_s()`" (LATER_V1_909, 61 bytes). The section was 29,997 of its 30,000-byte cap, so for
room the paragraph on a task scope drops "; on a sliced call a pattern with `@` is matched against the call's
`<task>@<slice>` key" (5.2 v1.586 states it), 88 bytes fewer (SWAPS_V1_909, GROWN_V1_909 -27 in all). The section is
29,970 bytes, 30 of room, and DESIGN 5.2's one room sentence is restated in place. The README less v1.909's words is
v1.908's byte for byte (without_v1_909), and every README transcript keeps its bytes. A docs slice: no package module
changes.
"""

import hashlib
import inspect
import re
from pathlib import Path

from model_routing import Procedure, ProcedureResult
from test_executor_health import Clock, _called
from test_procedure_rate_limits import PID, SMALL
from test_procedure_time_left import _call
from test_readme_outage_replay_v1_885 import PROMOTE_LEAD
from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import (DEADLINE_V1_907, DEADLINE_V1_909, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, HEALTH_END_V1_884, HEALTH_LEAD,
                              LATER_V1_909, OUTAGE_V1_886, PROCEDURE_CLAUSE_V1_909, README_SHA256_V1_906,
                              README_SHA256_V1_908, SCOPE_LEAD, SCOPE_V1_908, SCOPE_V1_909, SWAPS_V1_909,
                              without_v1_907, without_v1_909)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_908, SECTION_V1_909, ROOM_V1_909 = 29_997, 29_970, 30
SLICE_DROP = "; on a sliced call a pattern with `@` is matched against the call's `<task>@<slice>` key"
# the dropped clause, the paragraph's pointer that names the DESIGN place, that place's heading, the bullet there that
# states it and its phrase
DROPPED_V1_909 = (
    (SCOPE_LEAD, SLICE_DROP, "(`DESIGN.md` 4.1 and 5.2)", "### 5.2 ", "- v1.586 task scope (row SCOPE1): rule 5a, ",
     "a pattern with `@` against the `<task>@<slice>` key"),
)
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
CODE = re.compile(r"`([^`]+)`")
NO_DASH = ("\u2013", "\u2014")


def _readme():
    return README.read_text(encoding="utf-8")


def _design():
    return DESIGN.read_text(encoding="utf-8")


def _bytes(words):
    return len(words.encode("utf-8"))


def _paragraph(text, lead):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(lead)]
    return found


def _subsection(design, heading):
    body = design.split("\n" + heading, 1)[1]
    return body.split("\n### ", 1)[0].split("\n## ", 1)[0]


# --- the README words -------------------------------------------------------------------------------------------

def test_the_sentence_names_a_procedure_s_fn_reading_the_time_left_before_its_full_stop():
    text = _readme()
    assert text.count(DEADLINE_V1_909) == 1 and text.count(DEADLINE_V1_907) == 0
    assert DEADLINE_V1_907.endswith(" and a pair harness taking it get the time left.")
    assert DEADLINE_V1_909 == DEADLINE_V1_907[:-1] + PROCEDURE_CLAUSE_V1_909 + "."
    assert CODE.findall(DEADLINE_V1_909) == [
        "Executor.call(..., deadline_s=S)", ".call_pair", ".call_delegated", ".deadline_cut",
        "report(..., deadline_cut=True)", "deadline_cut_calls", ".call", "shadow_runner", "error", "time_left_s",
        "OpenAICompatibleProvider", "fn", "handle.time_left_s()"]
    assert CODE.findall(DEADLINE_V1_909)[:-2] == CODE.findall(DEADLINE_V1_907)


def test_only_the_stated_wordings_changed():
    assert SWAPS_V1_909 == ((SCOPE_V1_908, SCOPE_V1_909), (DEADLINE_V1_907, DEADLINE_V1_909))
    assert SCOPE_V1_909 == SCOPE_V1_908.replace(SLICE_DROP, "")
    assert (_bytes(SLICE_DROP), LATER_V1_909, _bytes(PROCEDURE_CLAUSE_V1_909)) == (88, 61, 61)
    assert GROWN_V1_909 == 61 - 88 == -27
    for words in (DEADLINE_V1_909, SCOPE_V1_909):
        assert words.isascii() and "\n" not in words and "v1." not in words
        assert not any(d in words for d in NO_DASH)


def test_the_new_names_are_the_code_s():
    time_left = inspect.signature(Procedure.run).parameters["time_left"]
    assert time_left.kind is inspect.Parameter.KEYWORD_ONLY and time_left.default is None
    seen = []

    def fn(value, handle):
        seen.append(handle.time_left_s())
        return ProcedureResult("done")

    proc = Procedure("p", "1", fn, max_model_calls=0, max_tool_calls=0)
    assert proc.run("x", lambda messages: "ok", time_left=lambda: 4.0).output == "done"
    assert proc.run("x", lambda messages: "ok").output == "done"
    assert seen == [4.0, None]


def test_the_sentence_still_ends_the_health_paragraph_and_the_promotion_one_follows():
    text = _readme()
    found = paragraphs(text, PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(HEALTH_LEAD)]
    assert found[at].endswith(HEALTH_END_V1_884 + OUTAGE_V1_886 + DEADLINE_V1_909)
    assert found[at + 1].startswith(PROMOTE_LEAD)
    assert len(found) == len(paragraphs(without_v1_909(text), PRODUCTION))


def test_the_dropped_clause_is_gone_and_stated_where_its_paragraph_s_pointer_names():
    text, design = _readme(), _design()
    assert len(DROPPED_V1_909) == 1
    for lead, clause, pointer, heading, owner, phrase in DROPPED_V1_909:
        now, before = _paragraph(text, lead), _paragraph(without_v1_909(text), lead)
        assert clause not in now and before.count(clause) == 1, clause
        assert now == before.replace(clause, "", 1)
        assert now.count(pointer) == 1 and heading.strip("# ").rstrip() in pointer, pointer
        # stated in a behavioural bullet of that place, not only in v1.909's own README history bullet
        [stated] = [line for line in _subsection(design, heading).split("\n")
                    if phrase in line and not line.startswith("- v1.909 ")]
        assert stated.startswith(owner) and stated.count(phrase) == 1, phrase
    # what a scope does is kept, and the sentence after it still follows
    assert _paragraph(text, SCOPE_LEAD).count("makes the model a candidate only on a task one of them matches. On a "
                                              "task none of them matches, its candidate is `out_of_scope`") == 1


def test_the_section_holds_the_stated_room():
    text = _readme()
    assert size(without_v1_909(text), PRODUCTION) == SECTION_V1_908
    # from v1.927 (row DEL1ic, part DEL1ic2) the section is GROWN_V1_927 bytes more (tests/test_readme_report_sides_v1_927.py)
    assert size(text, PRODUCTION) - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_908 + GROWN_V1_909 == SECTION_V1_909 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_909 == ROOM_V1_909


def test_the_readme_less_v1_909_has_v1_908s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_909(text).encode("utf-8")).hexdigest() == README_SHA256_V1_908
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_909(text)) != []
    # without_v1_907 reads through without_v1_909, so it still gives v1.906's bytes
    assert hashlib.sha256(without_v1_907(text).encode("utf-8")).hexdigest() == README_SHA256_V1_906


def test_without_v1_909_returns_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_909(without_v1_909(text)) == without_v1_909(text) != text
    assert without_v1_909("no such words") == "no such words"


# --- the new clause, as the sentence says -------------------------------------------------------------------------

def test_a_procedure_s_fn_reads_the_time_left_with_handle_time_left_s():
    clock = Clock()
    seen = []

    def fn(value, handle):
        seen.append(handle.time_left_s())
        clock.now += 1.5  # a tool step of fn's own
        seen.append(handle.time_left_s())
        text = handle(SMALL)  # a model call of 3 s
        seen.append(handle.time_left_s())
        return ProcedureResult(text)

    result, provider, log = _call(clock, fn, deadline_s=10.0)
    assert seen == [10.0, 8.5, 5.5] and result.model == PID and _called(provider) == ["f/m"]


def test_with_no_deadline_fn_reads_none():
    clock = Clock()
    seen = []

    def fn(value, handle):
        seen.append(handle.time_left_s())
        return ProcedureResult(handle(SMALL))

    result, provider, log = _call(clock, fn)
    assert seen == [None] and result.model == PID and _called(provider) == ["f/m"]


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_5_2_states_v1_909_after_v1_907_and_restates_the_room():
    design = _design()
    lines = design.split("\n")
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.909 README procedure time left (row DOC89; ")]
    assert lines[at - 1].startswith("- v1.907 README later-call deadline (row DOC84; ")
    assert lines[at + 1].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 2].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 4].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 5].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 6].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 7].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 8].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 9].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 10].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 11].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 12].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 13].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    five2 = design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    bullet = lines[at]
    assert five2.count(bullet) == 1
    for words in ("from v1.908 a procedure's `fn` reads it too, through `handle.time_left_s()`",
                  "7 v1.908's Stated limits leave the README's words on it to this row",
                  "so the sentence named less than the code gives",
                  "a clause of 61 bytes saying that a procedure's `fn` reads the time left with `handle.time_left_s()`",
                  "v1.908 ended in no DESIGN `why not`, so it adds words",
                  "gains two, `fn` and `handle.time_left_s()`",
                  "reads 10.0, 8.5 after a tool step of its own of 1.5 s and 5.5 after a model call of 3 s",
                  "`; on a sliced call a pattern with `@` is matched against the call's `<task>@<slice>` key` (88 "
                  "bytes), which 5.2 v1.586 states",
                  "So the section is 29,970 bytes, 61 more and 88 fewer, 30 under its cap",
                  "v1.869's room sentence (above) is restated in place.",
                  "the sentence keeps 7 v1.908's limits unsaid",
                  # review iter-845 should-fix 1 and nit 1: what the method returns with no deadline
                  "nor does it say that `handle.time_left_s()` returns None on a call with no deadline, as it does "
                  "under a `Procedure.run` called by the caller's own code with no `time_left` (4.5 v1.908)",
                  "so an `fn` that may run with no deadline checks for None before it compares the value",
                  "No package module, README transcript or evidence file changes."):
        assert bullet.count(words) == 1, words
    assert bullet.endswith(" Tests: tests/test_readme_procedure_time_left_v1_909.py.") and bullet.isascii()
    assert bullet.count("`") % 2 == 0 and "``" not in bullet
    assert _bytes(bullet) <= 6_000 and not any(d in bullet for d in NO_DASH)
    assert design.count("Room, as of v1.") == 1
    # from v1.927 (row DEL1ic, part DEL1ic2) the one room sentence is v1.927's (tests/test_readme_report_sides_v1_927.py)
    assert "Room, as of v1.909: " not in design
    for _, _, _, _, _, phrase in DROPPED_V1_909:
        assert bullet.count(phrase) == 1, phrase


def test_the_changelog_holds_v1_909_before_v1_910_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_909_and_the_status_line_leads_with_it until v1.910 (row ENSEMBLE1a),
    # whose line follows it and whose clause leads, then ..._and_its_clause_comes_second until v1.914 (row
    # ENSEMBLE3a), whose clause pushed v1.909's off the line
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-200]
    assert last.startswith("- v1.909 (2026-12-11): docs and tests (5.2, row DOC89). README's sentence on a whole-call "
                           "`deadline_s` in `## Running it in production` ends on a procedure's `fn` reading the time "
                           "left with `handle.time_left_s()` (4.5 and 7 v1.908)")
    assert last.count("for room the task-scope paragraph drops its clause on a sliced call, which 5.2 states") == 1
    assert last.endswith(" No package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and _bytes(last) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.909 ") for line in changelog) == 1
    assert changelog[-201].startswith("- v1.908 (2026-12-11): ")
    assert changelog[-199].startswith("- v1.910 (2026-12-11): ")  # from v1.910 (row ENSEMBLE1a)
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.1108, 2026-12-25 (v1.1108, ")  # from v1.914 (row ENSEMBLE3a), whose clause leads
    assert "; v1.909, " not in status and "(row DOC89)" not in status  # from v1.914 (row ENSEMBLE3a) it is in CHANGELOG.md alone
    assert status.endswith("(row HEALTH3c); earlier versions are in CHANGELOG.md)")  # v1.910's clause ends it
    assert "; v1.904, " not in status and "(row DEADLINE8)" not in status
    assert status.count("; v1.") == 4 and status.isascii()
    assert status.endswith("closing `RateLimited`'s `.health_moves` (row HEALTH3c); earlier versions are in CHANGELOG.md)")
