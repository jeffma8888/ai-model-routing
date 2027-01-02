"""DESIGN 5.2 v1.953 (row LOG3b): README says a monitor counts a log write that fails, and how a service reads the count.

From v1.951 a `Monitor` counts each `OSError` from its log file in `.write_errors`, the last in `.last_write_error`,
and each executor method returns or raises what it would under a log it can write, while `raise_write_errors=True`
raises the error once counted (DESIGN 8.2 v1.951), but README's `## Running it in production` named none of it. From
v1.953 the paragraph on `Monitor(path, keep_records=False)` gains one sentence after its `keep_records` one, its
pointer moving to that sentence's end (WRITE_ERRORS_V1_953, 227 bytes with the period and space before it), and for
room, as v1.869 did, the paragraphs on drift, on pins and on the self-consistency minimum each drop a clause the place
their pointer names states (DROPPED_V1_953, 308 bytes), so the section is 29,909 bytes, 91 under its cap. The README
less v1.953's words is v1.952's byte for byte (without_v1_953), and every README transcript keeps its bytes. A docs
slice: no package module changes.
"""

import hashlib
import inspect
import itertools
import re
from pathlib import Path

import pytest

from model_routing import Executor, FakeProvider, Monitor
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import without_v1_1010  # v1.1010 (row CAL7c)
from test_readme_trim import (DROPPED_V1_953, GROWN_V1_953, KEEP_END_V1_952, KEEP_END_V1_953, README_SHA256_V1_949,
                              README_SHA256_V1_952, SWAPS_V1_953, WRITE_ERRORS_V1_953, without_v1_950, without_v1_953)
from test_readme_trim import GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, without_v1_956  # v1.956 (row LOG2b)
from test_record_keys import MESSAGES, MODELS, TS, ok, router

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_952, SECTION_V1_953, ROOM_V1_953 = 29_990, 29_909, 91
ADDED_V1_953, DROPPED_BYTES_V1_953 = 227, 308
KEEP_LEAD = "A monitor that runs for a service's life need not hold every record in memory: "
LEADS = ("A route's success can drift while its all-time counts still admit it, ", "A call can also pin its route. ",
         "A judge can also be held to grading alike on reruns. ")
POINTERS = ("(`DESIGN.md` 8.3 and 10)", "(`DESIGN.md` 5.2, 7, 8.1, 8.3 and 10)",
            "(`DESIGN.md` 4.2, 4.3, 5.2, 13.4 and 13.7)")
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
NO_DASH = ("\u2013", "\u2014")


def _read(path):
    return path.read_text(encoding="utf-8")


def _bytes(words):
    return len(words.encode("utf-8"))


def _paragraph(text, lead):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(lead)]
    return found


def _executor(monitor):
    ticks, ids = itertools.count(), itertools.count()
    provider = FakeProvider({m.id: ok for m in MODELS})
    ex = Executor(router(), provider, monitor=monitor, clock=lambda: float(next(ticks)), now=lambda: TS,
                  id_factory=lambda: f"call-{next(ids)}")
    return ex, provider


# --- the README words -------------------------------------------------------------------------------------------

NAMES_V1_953 = ("`.write_errors`", "`.last_write_error`", "raise_write_errors=True")


def check_keep_paragraph(text):
    """Check v1.953's sentence in the `keep_records` paragraph of `text`, a README as v1.953 left that paragraph.

    From v1.959 (row LOG3c, review iter-894 nit 4) the three names are counted in that paragraph and in the one
    v1.952 left, never over the whole README, so a later row whose README words name one leaves this check as it is.
    """
    keep, before = _paragraph(text, KEEP_LEAD), _paragraph(without_v1_953(text), KEEP_LEAD)
    assert before.endswith(KEEP_END_V1_952) and keep.endswith(KEEP_END_V1_953)
    assert keep == before.replace(KEEP_END_V1_952, KEEP_END_V1_953, 1) != before
    assert keep.count(". " + WRITE_ERRORS_V1_953 + " (`DESIGN.md` 8.2).") == 1
    assert keep.count("`--log PATH`. A log write that fails ") == 1
    # the paragraph names the count, its last error and the option once each, and v1.952's named none of them
    for name in NAMES_V1_953:
        assert keep.count(name) == 1, name
    assert "write_errors" not in before and "last_write_error" not in before


def test_the_sentence_follows_the_keep_records_one_and_ends_on_the_paragraph_s_pointer():
    # from v1.956 (row LOG2b): v1.953's README, as v1.954 and v1.955 left it
    check_keep_paragraph(without_v1_956(_read(README)))


def test_the_names_are_the_monitor_s():
    params = inspect.signature(Monitor).parameters
    assert list(params)[0] == "path" and params["raise_write_errors"].default is False
    assert params["raise_write_errors"].kind is inspect.Parameter.KEYWORD_ONLY
    monitor = Monitor()
    assert (monitor.write_errors, monitor.last_write_error, monitor.raise_write_errors) == (0, None, False)


def test_a_log_write_that_fails_is_counted_and_the_call_ends_as_if_it_were_written(tmp_path):
    good = Monitor(tmp_path / "log.jsonl")
    bad = Monitor(tmp_path / "gone" / "log.jsonl")  # its folder does not exist, so each open raises
    (good_ex, good_provider), (bad_ex, bad_provider) = _executor(good), _executor(bad)
    assert bad_ex.call("t", MESSAGES) == good_ex.call("t", MESSAGES)
    assert bad_provider.calls == good_provider.calls != []
    assert bad.records == good.records != [] and good.write_errors == 0
    assert bad.write_errors == len(bad.records) and isinstance(bad.last_write_error, FileNotFoundError)


def test_with_the_option_the_write_that_fails_is_counted_and_raised(tmp_path):
    monitor = Monitor(tmp_path / "gone" / "log.jsonl", raise_write_errors=True)
    ex, provider = _executor(monitor)
    with pytest.raises(FileNotFoundError) as raised:
        ex.call("t", MESSAGES)
    assert monitor.write_errors == 1 and monitor.last_write_error is raised.value and len(provider.calls) == 1


def test_each_dropped_clause_is_stated_where_its_paragraph_s_pointer_names():
    text, design = _read(README), _read(DESIGN)
    assert len(DROPPED_V1_953) == len(LEADS) == len(POINTERS) == 3
    for (cut, heading, phrase), lead, pointer in zip(DROPPED_V1_953, LEADS, POINTERS):
        # from v1.1010 (row CAL7c) `now` is v1.1009's words, since v1.1010 changed the pin paragraph again
        now, then = _paragraph(without_v1_1010(text), lead), _paragraph(without_v1_953(text), lead)
        assert cut not in now and then.count(cut) == 1 and now == then.replace(cut, "", 1)
        assert now.count(pointer) == 1 and then.count(pointer) == 1
        number = heading[len("### "):].strip()
        assert number in pointer[len("(`DESIGN.md` "):-1].replace(" and ", ", ").split(", "), (number, pointer)
        place = design.split("\n" + heading, 1)[1].split("\n### ", 1)[0]
        assert place.count(phrase) == 1, phrase
        assert text.count(cut) == 0
    assert sum(_bytes(cut) for cut, _, _ in DROPPED_V1_953) == DROPPED_BYTES_V1_953


def test_only_the_stated_words_changed():
    assert len(SWAPS_V1_953) == 4 and SWAPS_V1_953[0] == (KEEP_END_V1_952, KEEP_END_V1_953)
    assert _bytes(KEEP_END_V1_953) - _bytes(KEEP_END_V1_952) == _bytes(". " + WRITE_ERRORS_V1_953) == ADDED_V1_953
    for (old, new), (cut, _, _) in zip(SWAPS_V1_953[1:], DROPPED_V1_953):
        assert old.replace(cut, "", 1) == new and old.count(cut) == 1
    assert GROWN_V1_953 == ADDED_V1_953 - DROPPED_BYTES_V1_953 == -81
    words = WRITE_ERRORS_V1_953
    assert words.isascii() and "\n" not in words and "v1." not in words and words.count("`") % 2 == 0
    assert not any(d in words for d in NO_DASH) and ". " not in words and not words.endswith(".")


def test_the_section_holds_the_stated_bytes():
    text = without_v1_956(_read(README))  # from v1.956 (row LOG2b): v1.953's README, as v1.954 and v1.955 left it
    assert size(without_v1_953(text), PRODUCTION) == SECTION_V1_952
    assert size(text, PRODUCTION) == SECTION_V1_952 + GROWN_V1_953 == SECTION_V1_953 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_953 == ROOM_V1_953 and PRODUCTION_CAP_V1_629 == 30_000


def test_the_readme_less_v1_953_has_v1_952_s_bytes_and_every_transcript_its_own():
    text = without_v1_956(_read(README))  # from v1.956 (row LOG2b): v1.953's README, as v1.954 and v1.955 left it
    assert hashlib.sha256(without_v1_953(text).encode("utf-8")).hexdigest() == README_SHA256_V1_952
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_953(text)) != []
    assert _bytes(text) - _bytes(without_v1_953(text)) == GROWN_V1_953
    # without_v1_950 reads through without_v1_953, so it still gives v1.949's bytes
    assert hashlib.sha256(without_v1_950(text).encode("utf-8")).hexdigest() == README_SHA256_V1_949


def test_without_v1_953_returns_a_text_without_the_words_as_it_is():
    text = _read(README)
    assert without_v1_953(without_v1_953(text)) == without_v1_953(text) != text
    assert without_v1_953("no such words") == "no such words"


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_5_2_states_v1_953_after_v1_950_and_restates_the_room():
    design = _read(DESIGN)
    lines = design.split("\n")
    [at] = [i for i, line in enumerate(lines)
            if line.startswith("- v1.953 README log write errors (row LOG3b; 5.2 v1.656, v1.869 and v1.927, 8.2 "
                               "v1.951): ")]
    assert lines[at - 1].startswith("- v1.950 README price check argument (row DOC103, ")
    assert lines[at + 1].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 2].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 3].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 4].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 5].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 6].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 7].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 8].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 9].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    five2 = design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    item = lines[at]
    assert five2.count(item) == 1
    for words in ("8.2 v1.951's Not in this version leaves the README sentence to this row",
                  "gains one sentence after its `keep_records` one, its pointer moving to the new sentence's end: \""
                  + WRITE_ERRORS_V1_953 + "\", 227 bytes more with the period and space before it",
                  "For room, as v1.869 did, three paragraphs each drop a clause the place their pointer names states",
                  "(87 bytes with its space), which 8.3 v1.632 states of the rows `drift` reads",
                  "(99 bytes), which 5.2 v1.639 states", "(122 bytes), which 13.4 rule 6 states",
                  "`DROPPED_V1_953` pins each to a phrase of that place",
                  "So the section is 29,909 bytes, 227 more and 308 fewer, 91 under its cap",
                  "v1.869's room sentence (above) is restated in place.",
                  "Stated limits: the sentence leaves 8.2 v1.951's detail unsaid",
                  "No package module, README transcript or evidence file changes."):
        assert item.count(words) == 1, words
    for cut, _, _ in DROPPED_V1_953:
        assert item.count("\"" + cut.rstrip(" ") + "\"") == 1, cut
    assert item.endswith(" Tests: tests/test_readme_write_errors_v1_953.py.") and item.isascii()
    assert item.count("`") % 2 == 0 and "``" not in item
    assert _bytes(item) <= 6_000 and not any(d in item for d in NO_DASH)
    assert sum(x.startswith("- v1.953 ") for x in lines) == 1
    assert design.count("Room, as of v1.") == 1 and "Room, as of v1.928: " not in design
    # from v1.956 (row LOG2b), whose 5.2 item restates the room sentence in place, 1 byte fewer
    assert "Room, as of v1.953: " not in design
    assert design.count(f"Room, as of v1.1041: `## Running it in production` is {SECTION_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035:,} of "
                        f"its {PRODUCTION_CAP:,}-byte cap (v1.1041), {ROOM_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + PRODUCTION_CAP - PRODUCTION_CAP_V1_629:,} bytes of room, which "
                        "the README words of later rows share.") == 1


def test_design_8_2_v1_951_s_not_in_this_version_points_to_v1_953():
    design = _read(DESIGN)
    eight2 = design.split("\n### 8.2 ", 1)[1].split("\n### 8.3 ", 1)[0]
    assert eight2.count("\n  - Not in this version: a README sentence on the count (row LOG3b, which v1.953 adds, "
                        "5.2).\n") == 1
    assert "(row LOG3b).\n" not in eight2


V1_953_LINE = (
    "- v1.953 (2026-12-14): docs and tests (5.2, 8.2, row LOG3b). README's paragraph on `Monitor(path, "
    "keep_records=False)` says a log write that fails adds 1 to `.write_errors` and sets `.last_write_error`, for a "
    "health check to read, while each executor call ends as if the line were written, and `raise_write_errors=True` "
    "raises (8.2 v1.951); for room the paragraphs on drift, on pins and on the self-consistency minimum each drop a "
    "clause 8.3, 5.2 or 13.4 states. No package module, README transcript or evidence file changes.")
CLAUSE_V1_953 = (
    "v1.953, docs and tests: README's paragraph on `keep_records=False` says a log write that fails adds 1 to "
    "`.write_errors` while each executor call ends as if it were written, and `raise_write_errors=True` raises, and "
    "for room three paragraphs drop a clause DESIGN states (row LOG3b)")


def test_the_changelog_holds_v1_953_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_953_and_the_status_line_leads_with_it until v1.954 (row LOG4), whose
    # line follows it and whose clause leads, then
    # test_the_changelog_holds_v1_953_and_its_clause_comes_second_in_the_status_line until v1.957 (row LOG2d),
    # whose clause pushed v1.952's off, so v1.953's was the line's last, and
    # test_the_changelog_holds_v1_953_and_its_clause_ends_the_status_line until v1.958 (row LOG2e), whose clause
    # pushed v1.953's off
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    assert changelog[-252] == V1_953_LINE
    assert changelog[-253].startswith("- v1.952 (2026-12-13): ")
    assert sum(line.startswith("- v1.953 ") for line in changelog) == 1
    assert V1_953_LINE.isascii() and not any(d in V1_953_LINE for d in NO_DASH)
    assert _bytes(V1_953_LINE) <= 600 and "bytes" not in V1_953_LINE
    status = _read(DESIGN).split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.954 (row LOG4)
    assert "; v1.953, " not in status and "(row LOG3b)" not in status and CLAUSE_V1_953 not in status  # from v1.958 (row LOG2e)
    assert "; v1.952, " not in status and "(row LOG2)" not in status  # from v1.957 (row LOG2d)
    assert "; v1.948, " not in status and "(row REC22)" not in status  # v1.953's clause pushed v1.948's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
