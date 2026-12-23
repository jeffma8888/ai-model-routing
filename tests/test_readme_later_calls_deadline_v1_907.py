"""DESIGN 5.2 v1.907 (row DOC84): README's production deadline sentence names the shed shadow and the later calls.

From v1.904 a `.call` given a `deadline_s` and no `shadow_runner` sheds its shadow once no time is left, and from v1.905
a cascade's strong leg and each model call of a procedure's handle reached with no time left make no provider call,
whatever the provider's signature, each an `error` attempt (DESIGN 7 v1.904 and v1.905). Yet the sentence on a deadline
in `## Running it in production` said only that a call starts no route entry once S seconds have passed. From v1.907
it gains, right before its time-left clause, "; once S seconds have passed, `.call` sheds a shadow with no
`shadow_runner`, and a cascade's strong leg or a procedure's model call is an `error` attempt, not a provider call"
(LATER_V1_907, 175 bytes). The section was 29,966 of its 30,000-byte cap, so for room the paragraph on variants drops
", while it keeps its base's family, list prices and context window" (4.1 v1.572 states it) and the one on a task
scope drops " On a task in its scope it is admitted only by its own measured success there." (5.2 v1.586 states it),
144 bytes fewer (SWAPS_V1_907, GROWN_V1_907 31 in all). The section is 29,997 bytes, 3 of room, and DESIGN 5.2's one
room sentence is restated in place. The README less v1.907's words is v1.906's byte for byte (without_v1_907), and
every README transcript keeps its bytes. A docs slice: no package module changes.
"""

import hashlib
import inspect
import re
from pathlib import Path

from model_routing import Executor, FakeProvider, OpenAICompatibleProvider, ProcedureResult, ProviderError
from test_executor_deadline_later_calls import _cut_cascade, _procedure
from test_executor_deadline_shadow import _shadowed
from test_executor_health import MESSAGES, Clock, _called
from test_executor_time_left import NONE_LEFT, _attempts
from test_readme_outage_replay_v1_885 import PROMOTE_LEAD
from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import (DEADLINE_V1_902, DEADLINE_V1_907, GROWN_V1_907, HEALTH_END_V1_884, HEALTH_LEAD,
                              LATER_CLAUSE_V1_907, LATER_V1_907, OUTAGE_V1_886, README_SHA256_V1_901,
                              README_SHA256_V1_906, SCOPE_LEAD, SCOPE_V1_906, SCOPE_V1_907, SWAPS_V1_907, VAR_LEAD,
                              VARIANT_V1_906, VARIANT_V1_907, without_v1_902, without_v1_907, without_v1_909)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_906, SECTION_V1_907, ROOM_V1_907 = 29_966, 29_997, 3
LEFT = "; a provider taking `time_left_s`, as `OpenAICompatibleProvider` does, and a pair harness taking it get the time left."
VARIANT_DROP = ", while it keeps its base's family, list prices and context window"
SCOPE_DROP = " On a task in its scope it is admitted only by its own measured success there."
# each dropped clause, the paragraph's pointer that names the DESIGN place, that place's heading, the bullet there
# that states it and its phrase
DROPPED_V1_907 = (
    (VAR_LEAD, VARIANT_DROP, "(`DESIGN.md` 4.1, 5.2, 6 and 7)", "### 4.1 ", "- v1.572 `Registry.load` reads the optional `variants` key",
     "So a variant is priced at its base's list prices and fits its base's window"),
    (SCOPE_LEAD, SCOPE_DROP, "(`DESIGN.md` 4.1 and 5.2)", "### 5.2 ", "- v1.586 task scope (row SCOPE1): rule 5a, ",
     "so it is admitted only by its own measured counts there"),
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

def test_the_sentence_names_the_shed_shadow_and_the_later_calls_before_its_time_left_clause():
    text = without_v1_909(_readme())  # from v1.909 (row DOC89), whose sentence names a procedure's fn: v1.908's README
    assert text.count(DEADLINE_V1_907) == 1 and text.count(DEADLINE_V1_902) == 0
    assert DEADLINE_V1_907 == DEADLINE_V1_902.replace(LEFT, LATER_CLAUSE_V1_907 + LEFT)
    assert DEADLINE_V1_907.endswith("`deadline_cut_calls`" + LATER_CLAUSE_V1_907 + LEFT)
    assert CODE.findall(DEADLINE_V1_907) == [
        "Executor.call(..., deadline_s=S)", ".call_pair", ".call_delegated", ".deadline_cut",
        "report(..., deadline_cut=True)", "deadline_cut_calls", ".call", "shadow_runner", "error", "time_left_s",
        "OpenAICompatibleProvider"]


def test_only_the_stated_wordings_changed():
    assert SWAPS_V1_907 == ((VARIANT_V1_906, VARIANT_V1_907), (SCOPE_V1_906, SCOPE_V1_907),
                            (DEADLINE_V1_902, DEADLINE_V1_907))
    assert VARIANT_V1_907 == VARIANT_V1_906.replace(VARIANT_DROP, "")
    assert SCOPE_V1_907 == SCOPE_V1_906.replace(SCOPE_DROP, "")
    assert (_bytes(VARIANT_DROP), _bytes(SCOPE_DROP)) == (66, 78)
    assert LATER_V1_907 == _bytes(LATER_CLAUSE_V1_907) == 175
    assert GROWN_V1_907 == 175 - 66 - 78 == 31
    for words in (DEADLINE_V1_907, VARIANT_V1_907, SCOPE_V1_907):
        assert words.isascii() and "\n" not in words and "v1." not in words
        assert not any(d in words for d in NO_DASH)


def test_the_new_names_are_the_code_s():
    assert inspect.signature(Executor.call).parameters["deadline_s"].default is None
    assert inspect.signature(Executor).parameters["shadow_runner"].default is None
    assert "time_left_s" in inspect.signature(OpenAICompatibleProvider.complete).parameters
    assert "time_left_s" not in inspect.signature(FakeProvider.complete).parameters  # the behaviour tests' provider


def test_the_sentence_still_ends_the_health_paragraph_and_the_promotion_one_follows():
    text = without_v1_909(_readme())  # from v1.909 (row DOC89), whose sentence names a procedure's fn: v1.908's README
    found = paragraphs(text, PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(HEALTH_LEAD)]
    assert found[at].endswith(HEALTH_END_V1_884 + OUTAGE_V1_886 + DEADLINE_V1_907)
    assert found[at + 1].startswith(PROMOTE_LEAD)
    assert len(found) == len(paragraphs(without_v1_907(text), PRODUCTION))


def test_each_dropped_clause_is_gone_and_stated_where_its_paragraph_s_pointer_names():
    text, design = without_v1_909(_readme()), _design()  # from v1.909 (row DOC89): v1.908's README
    assert len(DROPPED_V1_907) == 2
    for lead, clause, pointer, heading, owner, phrase in DROPPED_V1_907:
        now, before = _paragraph(text, lead), _paragraph(without_v1_907(text), lead)
        assert clause not in now and before.count(clause) == 1, clause
        assert now == before.replace(clause, "", 1)
        assert now.count(pointer) == 1 and heading.strip("# ").rstrip() in pointer, pointer
        # stated in a behavioural bullet of that place, not only in v1.907's own README history bullet
        [stated] = [line for line in _subsection(design, heading).split("\n")
                    if phrase in line and not line.startswith("- v1.907 ")]
        assert stated.startswith(owner) and stated.count(phrase) == 1, phrase


def test_the_section_holds_the_stated_room():
    text = without_v1_909(_readme())  # from v1.909 (row DOC89), whose sentence names a procedure's fn: v1.908's README
    assert size(without_v1_907(text), PRODUCTION) == SECTION_V1_906
    assert size(text, PRODUCTION) == SECTION_V1_906 + GROWN_V1_907 == SECTION_V1_907 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_907 == ROOM_V1_907


def test_the_readme_less_v1_907_has_v1_906s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_907(text).encode("utf-8")).hexdigest() == README_SHA256_V1_906
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_907(text)) != []
    # without_v1_902 reads through without_v1_907, so it still gives v1.901's bytes
    assert hashlib.sha256(without_v1_902(text).encode("utf-8")).hexdigest() == README_SHA256_V1_901


def test_without_v1_907_returns_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_907(without_v1_907(text)) == without_v1_907(text) != text
    assert without_v1_907("no such words") == "no such words"


# --- each new clause, as the sentence says ----------------------------------------------------------------------

def test_once_s_has_passed_call_sheds_a_shadow_with_no_shadow_runner():
    clock = Clock()
    executor, provider, log = _shadowed(clock, 12.0)   # the routed f/a call ends 12 s in, past S = 10
    result = executor.call("s", MESSAGES, deadline_s=10.0)
    assert result.model == "f/a" and [m for m, _ in provider.calls] == ["f/a"]   # no shadow call
    [record] = log.records                                                       # and no shadow record
    assert (record["model"], record["shadow"], record["final"]) == ("f/a", False, True)


def test_once_s_has_passed_a_strong_leg_is_an_error_attempt_not_a_provider_call():
    provider, log, raised, _ = _cut_cascade(FakeProvider)    # a provider that takes no time_left_s
    assert _called(provider) == ["f/c"]
    assert [(a.model, a.outcome, a.error) for a in raised.attempts] == [("f/c", "ok", None), ("f/s", "error", NONE_LEFT)]


def test_once_s_has_passed_a_procedure_s_model_call_is_an_error_attempt_not_a_provider_call():
    clock = Clock()

    def fn(value, call):
        first = call("q")
        try:
            call("q")
        except ProviderError as exc:
            return ProcedureResult(first + " then " + str(exc))
        raise AssertionError("the second call has no time left")

    result, provider, log = _procedure(clock, fn)          # its first model call ends 12 s in, past S = 10
    assert _called(provider) == ["f/m"]
    assert [(r["outcome"], r.get("error")) for r in _attempts(log.records)][:2] == [("ok", None), ("error", NONE_LEFT)]
    assert result.text == "ok then deadline of 10.0 s reached before the provider call"
    assert NONE_LEFT == "ProviderError: deadline of 10.0 s reached before the provider call"


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_5_2_states_v1_907_after_v1_902_and_restates_the_room():
    design = _design()
    lines = design.split("\n")
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.907 README later-call deadline (row DOC84; ")]
    assert lines[at - 1].startswith("- v1.902 README pair deadline (row DOC83; ")
    assert lines[at + 1].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909 (row DOC89)
    assert lines[at + 2].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 3].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 5].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 6].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 7].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 8].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 9].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 10].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 11].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 12].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 13].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 14].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    five2 = design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    bullet = lines[at]
    assert five2.count(bullet) == 1
    for words in ("so the sentence promised less than the code keeps",
                  "`.call` sheds a shadow with no `shadow_runner`, and a cascade's strong leg or a procedure's model "
                  "call is an `error` attempt, not a provider call, 175 bytes more",
                  "neither row ended in a DESIGN `why not`, so each adds words",
                  "drops `, while it keeps its base's family, list prices and context window` (66 bytes), which 4.1 "
                  "v1.572 states",
                  "drops ` On a task in its scope it is admitted only by its own measured success there.` (78 bytes), "
                  "which 5.2 v1.586 states",
                  "So the section is 29,997 bytes, 175 more and 144 fewer, 3 under its cap",
                  "v1.869's room sentence (above) is restated in place.",
                  "gains three, `.call`, `shadow_runner` and `error`",
                  "which row DEADLINE10 takes",
                  "No package module, README transcript or evidence file changes."):
        assert bullet.count(words) == 1, words
    assert bullet.endswith(" Tests: tests/test_readme_later_calls_deadline_v1_907.py.") and bullet.isascii()
    assert bullet.count("`") % 2 == 0 and "``" not in bullet
    assert _bytes(bullet) <= 6_000 and not any(d in bullet for d in NO_DASH)
    assert design.count("Room, as of v1.") == 1
    # from v1.909 (row DOC89) the one room sentence is v1.909's (tests/test_readme_procedure_time_left_v1_909.py)
    assert "Room, as of v1.907: " not in design
    for _, _, _, _, _, phrase in DROPPED_V1_907:
        assert bullet.count(phrase) == 1, phrase


def test_the_changelog_holds_v1_907_before_v1_908_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_comes_second until v1.912 (row ENSEMBLE1b), whose clause leads, pushing this one off
    # named test_the_changelog_ends_with_v1_907_and_the_status_line_leads_with_it until v1.908 (row DEADLINE10),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-178]
    assert last.startswith("- v1.907 (2026-12-11): docs and tests (5.2, row DOC84). README's sentence on a whole-call "
                           "`deadline_s` in `## Running it in production` says that once the deadline has passed "
                           "`.call` sheds a shadow given no `shadow_runner` (7 v1.904)")
    assert last.count("makes a cascade's strong leg or a procedure's model call an `error` attempt, not a provider "
                      "call (7 v1.905)") == 1
    assert last.count("for room the variants and task-scope paragraphs each drop a clause that 4.1 or 5.2 states") == 1
    assert last.endswith(" No package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and _bytes(last) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.907 ") for line in changelog) == 1
    assert changelog[-179].startswith("- v1.906 (2026-12-11): ")
    assert changelog[-177].startswith("- v1.908 (2026-12-11): ")  # from v1.908 (row DEADLINE10)
    assert changelog[-176].startswith("- v1.909 (2026-12-11): ")  # from v1.909 (row DOC89)
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")  # from v1.913 (row ENSEMBLE2), whose clause leads
    assert "; v1.907, " not in status and "(row DOC84)" not in status  # from v1.912 (row ENSEMBLE1b)
    assert "; v1.906, " not in status and "(row VAL2)" not in status  # from v1.911 (row DOC90)
    assert "; v1.903, " not in status and "(row DOC49)" not in status  # from v1.908 (row DEADLINE10)
    assert status.count("; v1.") == 4 and "(row DOC83)" not in status and status.isascii()
    assert status.endswith("end with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
