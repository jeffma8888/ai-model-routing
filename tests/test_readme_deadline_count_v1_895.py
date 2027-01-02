"""DESIGN 5.2 v1.895 (row DOC80): README's deadline sentence names the count `report(..., deadline_cut=True)` reads.

From v1.892 `report(..., deadline_cut=True)` gives each row `deadline_cut_calls`, the distinct calls among its deadline
records whose `deadline_event` is `cut` (8.3 v1.892), yet README's sentence on `.call`'s whole-call `deadline_s` ended
"with a deadline record under a monitor", while the paragraph on rate limits says of its throttle record "which
`report(..., rate_limited=True)` counts as `rate_limited_calls`". From v1.895 the sentence reads "with a deadline record
under a monitor, which `report(..., deadline_cut=True)` counts as `deadline_cut_calls`", 71 bytes more. The section was
29,998 of its 30,000-byte cap, so for room two paragraphs each drop a clause that the DESIGN place their pointer names
states, as v1.869 did: the paragraph on `keep_records=False` drops ", as it would keep no record anywhere" (8.2 v1.656)
and the one on the record format drops "in the order a record holds them, " (8.1 v1.658), 71 bytes fewer. The section
keeps its 29,998 bytes and DESIGN 5.2's one room sentence is restated in place. The README less v1.895's words is
v1.894's byte for byte (without_v1_895), and every README transcript keeps its bytes. A docs slice: no package module
changes.
"""

import hashlib
import inspect
import re
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Executor, FakeProvider, Monitor, load_records, report
from test_executor_health import MESSAGES, Clock, _down, _ok, _router
from test_executor_time_left import _slow
from test_readme_outage_replay_v1_885 import PROMOTE_LEAD
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import (COUNTED_V1_895, DEADLINE_V1_888, DEADLINE_V1_895, FORMAT_LEAD, FORMAT_V1_894,
                              FORMAT_V1_895, GROWN_V1_895, HEALTH_END_V1_884, HEALTH_LEAD, KEEP_V1_894, KEEP_V1_895,
                              MONITOR_LEAD, OUTAGE_V1_886, README_SHA256_V1_888, README_SHA256_V1_894, SWAPS_V1_895,
                              without_v1_889, without_v1_895)
from test_readme_trim import without_v1_897  # v1.897 (row DOC81)
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, without_v1_898  # v1.898 (row DOC82)
from test_readme_trim import without_v1_927  # v1.927 (row DEL1ic2)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_894, SECTION_V1_895, ROOM_V1_895 = 29_998, 29_998, 2
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
CODE = re.compile(r"`([^`]+)`")
COUNT = ", which `report(..., deadline_cut=True)` counts as `deadline_cut_calls`;"
RATE = ", which `report(..., rate_limited=True)` counts as `rate_limited_calls`."
NO_DASH = ("\u2013", "\u2014")


def _readme():
    return README.read_text(encoding="utf-8")


def _paragraph(text, lead):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(lead)]
    return found


def _design():
    return DESIGN.read_text(encoding="utf-8")


def _five2():
    return _design().split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0].split("\n")


def _executor(script, path, clock):
    ids = iter(f"c{i}" for i in range(1000))
    return Executor(_router(), FakeProvider(script), monitor=Monitor(path), clock=clock,
                    now=lambda: "2026-12-10T00:00:00Z", id_factory=lambda: next(ids), random=lambda: 0.0)


# --- the README words -------------------------------------------------------------------------------------------

def test_the_sentence_names_the_flag_and_the_count_as_the_rate_limit_sentence_does():
    text = without_v1_898(_readme())  # from v1.898 (row DOC82), whose subject names `.call_delegated` too
    assert text.count(DEADLINE_V1_895) == 1 and text.count(DEADLINE_V1_888) == 0
    assert DEADLINE_V1_895.count(COUNT) == 1 and text.count(COUNT) == 1
    assert DEADLINE_V1_895.count("with a deadline record under a monitor" + COUNT) == 1
    # the paragraph on rate limits says the same of its throttle record, in the same form
    assert text.count("under a monitor it writes a throttle record" + RATE) == 1
    assert CODE.findall(DEADLINE_V1_895) == [
        "Executor.call(..., deadline_s=S)", ".deadline_cut", "report(..., deadline_cut=True)", "deadline_cut_calls",
        "time_left_s", "OpenAICompatibleProvider"]
    # from v1.897 (row DOC81) less its workflow paragraph, which names the run's deadline three times
    assert without_v1_897(text).lower().count("deadline") == DEADLINE_V1_895.lower().count("deadline") == 5


def test_the_two_new_names_are_the_code_s():
    param = inspect.signature(report).parameters["deadline_cut"]
    assert param.default is False and param.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    assert report([], by="task", deadline_cut=True) == []
    with pytest.raises(ValueError, match="deadline_cut=True groups by task, flavor, policy or tag:<key> alone"):
        report([], deadline_cut=True)   # so `...` stands for a `by` the flag allows, as it does for rate_limited


def test_only_the_stated_wordings_changed():
    assert SWAPS_V1_895 == ((KEEP_V1_894, KEEP_V1_895), (FORMAT_V1_894, FORMAT_V1_895),
                            (DEADLINE_V1_888, DEADLINE_V1_895))
    assert DEADLINE_V1_895 == DEADLINE_V1_888.replace(
        "with a deadline record under a monitor; a provider", "with a deadline record under a monitor" + COUNT
        + " a provider")
    assert KEEP_V1_895 == KEEP_V1_894.replace(", as it would keep no record anywhere", "")
    assert FORMAT_V1_895 == FORMAT_V1_894.replace("in the order a record holds them, ", "")
    for _, new in SWAPS_V1_895:
        assert new.isascii() and "\n" not in new and "v1." not in new and not any(d in new for d in NO_DASH)


def test_the_sentence_still_ends_the_health_paragraph_and_the_promotion_one_follows():
    text = without_v1_898(_readme())  # from v1.898 (row DOC82), whose subject names `.call_delegated` too
    assert _paragraph(text, HEALTH_LEAD).endswith(HEALTH_END_V1_884 + OUTAGE_V1_886 + DEADLINE_V1_895)
    found = paragraphs(text, PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(HEALTH_LEAD)]
    assert found[at + 1].startswith(PROMOTE_LEAD)
    assert len(found) == len(paragraphs(without_v1_895(text), PRODUCTION))


# --- the room: two clauses DESIGN states --------------------------------------------------------------------------

def test_each_dropped_clause_is_stated_where_its_paragraph_s_pointer_names():
    text = without_v1_927(_readme())  # from v1.927 (row DEL1ic2), which trims both paragraphs again
    keep, record_format = _paragraph(text, MONITOR_LEAD), _paragraph(text, FORMAT_LEAD)
    assert keep.endswith(KEEP_V1_895) and "keep no record anywhere" not in text
    assert record_format.count(FORMAT_V1_895) == 1 and "in the order a record holds them" not in text
    assert record_format.endswith(" (`DESIGN.md` 8.1).")
    lines = _design().split("\n")
    [b656] = [line for line in lines if line.startswith("- v1.656 `keep_records` (row PROD1b): ")]
    assert b656.count("`keep_records=False` without a path would keep no record anywhere, so the constructor raises "
                      "`ValueError`") == 1
    [b658] = [line for line in lines if line.startswith("- v1.658 the record format (row LOG1): ")]
    assert b658.count("Each lists, in the order a record holds them, every key") == 1
    eight1 = _design().split("\n### 8.1 ", 1)[1].split("\n### 8.2 ", 1)[0]
    eight2 = _design().split("\n### 8.2 ", 1)[1].split("\n### 8.3 ", 1)[0]
    assert b656 in eight2 and b658 in eight1
    with pytest.raises(ValueError, match="keep no record anywhere"):
        Monitor(keep_records=False)


def test_the_section_holds_the_stated_room():
    text = _readme()
    assert COUNTED_V1_895 == len(COUNT.encode("utf-8")) - 1 == 71
    assert [len(old.encode("utf-8")) - len(new.encode("utf-8")) for old, new in SWAPS_V1_895[:2]] == [37, 34]
    assert GROWN_V1_895 == 0
    assert size(without_v1_895(text), PRODUCTION) == SECTION_V1_894
    # from v1.898 (row DOC82), whose swaps take GROWN_V1_898 (-33) off the section
    assert size(text, PRODUCTION) - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_894 + GROWN_V1_895 == SECTION_V1_895 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_895 == ROOM_V1_895


def test_the_readme_less_v1_895_has_v1_894s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_895(text).encode("utf-8")).hexdigest() == README_SHA256_V1_894
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_895(text)) != []
    # without_v1_889 reads through without_v1_895, so it still gives v1.888's bytes
    assert hashlib.sha256(without_v1_889(text).encode("utf-8")).hexdigest() == README_SHA256_V1_888


def test_without_v1_895_returns_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_895(without_v1_895(text)) == without_v1_895(text) != text
    assert without_v1_895("no such words") == "no such words"


# --- the count, read back from a monitor's log ----------------------------------------------------------------------

def test_a_cut_call_s_record_in_the_log_is_the_count_the_sentence_names(tmp_path):
    path = tmp_path / "log.jsonl"
    clock = Clock()
    executor = _executor({"f/a": _slow(clock, 5.0, _down), "f/b": _ok, "f/c": _ok}, path, clock)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert raised.value.deadline_cut == ("f/b", "f/c")
    records = load_records(path)
    [record] = [r for r in records if "deadline_event" in r]
    assert record is records[-1] and record["deadline_event"] == "cut"
    [row] = report(records, by="task", deadline_cut=True)
    assert row["group"] == "o" and row["deadline_cut_calls"] == 1
    assert "deadline_cut_calls" not in report(records, by="task")[0]


def test_only_cut_calls_count_each_once(tmp_path):
    path = tmp_path / "log.jsonl"
    clock = Clock()
    calls = []

    def first_two_slow_and_down(messages):
        # f/a's first two calls take 5 s and fail, past the 3 s deadline, so f/b and f/c are cut; its later ones answer
        calls.append(clock.now)
        return _slow(clock, 5.0, _down)(messages) if len(calls) <= 2 else _ok(messages)

    executor = _executor({"f/a": first_two_slow_and_down, "f/b": _ok, "f/c": _ok}, path, clock)
    for _ in range(2):
        with pytest.raises(AllModelsFailed):
            executor.call("o", MESSAGES, deadline_s=3.0)
    assert executor.call("o", MESSAGES, deadline_s=3.0).model == "f/a"   # an answer in time: no record
    assert executor.call("s", MESSAGES).model == "f/a"                  # no deadline: no record
    records = load_records(path)
    assert [r["call_id"] for r in records if "deadline_event" in r] == ["c0", "c1"]
    rows = {row["group"]: row["deadline_cut_calls"] for row in report(records, by="task", deadline_cut=True)}
    assert rows == {"o": 2, "s": 0}


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_5_2_states_v1_895_after_v1_888_and_restates_the_room():
    lines = _five2()
    [mine] = [line for line in lines if line.startswith("- v1.895 ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("- v1.888 README deadline runs on (row T131, ")
    # from v1.897 (row DOC81) its README workflow deadline bullet sits between this one and v1.668's
    assert lines[at + 1].startswith("- v1.897 README workflow deadline (row DOC81; ")
    assert lines[at + 2].startswith("- v1.898 README hand-off deadline (row DOC82; ")  # from v1.898
    assert lines[at + 3].startswith("- v1.902 README pair deadline (row DOC83; ")  # from v1.902
    assert lines[at + 4].startswith("- v1.907 README later-call deadline (row DOC84; ")  # from v1.907
    assert lines[at + 5].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909
    assert lines[at + 6].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 7].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 9].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 10].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 11].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 12].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 13].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 14].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 15].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 16].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 17].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 18].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert mine.startswith("- v1.895 README deadline count (row DOC80; 8.1 v1.658 and v1.878, 8.2 v1.656, 8.3 v1.892): "
                           "in the sentence v1.888 rewords, `with a deadline record under a monitor;` becomes `with a "
                           "deadline record under a monitor, which` and the call and key `report(..., "
                           "deadline_cut=True)` counts it as, `deadline_cut_calls`, then the semicolon, 71 bytes more")
    for words in ("as the paragraph on rate limits names `report(..., rate_limited=True)` and `rate_limited_calls` for "
                  "a throttle record",
                  "the distinct calls among its deadline records whose `deadline_event` is `cut` (8.3 v1.892)",
                  "only a call the deadline cut writes one, under a monitor (8.1 v1.878)",
                  "drops `, as it would keep no record anywhere` (37 bytes)",
                  "which 8.2 v1.656 states (`keep_records=False` without a path would keep no record anywhere)",
                  "drops `in the order a record holds them, ` (34 bytes), which 8.1 v1.658 states of its two tables",
                  "So the section keeps its 29,998 bytes, 71 more and 71 fewer",
                  "v1.869's room sentence (above) is restated in place.",
                  "The paragraph on promotion still comes right after the one on the health rule.",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_readme_deadline_count_v1_895.py.") and mine.isascii()
    assert len(mine.encode("utf-8")) <= 6_000 and not any(d in mine for d in NO_DASH)
    design = _design()
    assert design.count("Room, as of v1.") == 1
    # from v1.898 (row DOC82) the sentence is v1.898's, its figures moved by GROWN_V1_898 (tests/test_readme_trim.py)
    assert design.count(f"Room, as of v1.1041: `## Running it in production` is {SECTION_V1_895 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035:,} of "
                        f"its {PRODUCTION_CAP:,}-byte cap (v1.1041), {ROOM_V1_895 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + PRODUCTION_CAP - PRODUCTION_CAP_V1_629:,} bytes of room, which "
                        "the README words of later rows share.") == 1
    [b869] = [line for line in lines if line.startswith("- v1.869 ")]
    assert b869.count("Room, as of v1.1041: ") == 1


def test_the_changelog_holds_v1_895_before_v1_896_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_ends_the_status_line until v1.900 (row DEADLINE6b), whose line follows v1.899's and
    # whose clause leads, pushing this one off
    # named ..._and_its_clause_comes_fourth until v1.899 (row DEADLINE6), whose line follows v1.898's and whose
    # clause leads, pushing v1.894's off
    # named ..._and_its_clause_comes_third until v1.898 (row DOC82), whose line follows v1.897's and whose
    # clause leads
    # named ..._and_its_clause_comes_second until v1.897 (row DOC81), whose line follows v1.896's and whose
    # clause leads
    # named test_the_changelog_ends_with_v1_895_and_the_status_line_leads_with_it until v1.896 (row DEADLINE5),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-310]  # from v1.903 (row DOC49)
    assert last.startswith("- v1.895 (2026-12-10): docs and tests (5.2, row DOC80). README's sentence on `.call`'s "
                           "whole-call `deadline_s` says the deadline record a cut call writes under a monitor is what "
                           "`report(..., deadline_cut=True)` counts as `deadline_cut_calls` (8.3 v1.892)")
    assert last.count("for room the `keep_records` and record-format paragraphs each drop a clause DESIGN 8.2 or 8.1 "
                      "states") == 1
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.895 ") for line in changelog) == 1
    assert changelog[-311].startswith("- v1.894 (2026-12-10): ")
    assert changelog[-309].startswith("- v1.896 (2026-12-10): ")  # from v1.896 (row DEADLINE5)
    assert changelog[-308].startswith("- v1.897 (2026-12-10): ")  # from v1.897 (row DOC81)
    assert changelog[-307].startswith("- v1.898 (2026-12-10): ")  # from v1.898 (row DOC82)
    assert changelog[-306].startswith("- v1.899 (2026-12-10): ")  # from v1.899 (row DEADLINE6)
    assert changelog[-305].startswith("- v1.900 (2026-12-10): ")  # from v1.900 (row DEADLINE6b)
    assert changelog[-304].startswith("- v1.901 (2026-12-10): ")  # from v1.901 (row DEADLINE7)
    assert changelog[-303].startswith("- v1.902 (2026-12-11): ")  # from v1.902 (row DOC83)
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.913 (row ENSEMBLE2), whose clause leads
    assert status.count("(row CL1); v1.1203, spec, code and tests: ") == 1  # v1.1203's second
    assert status.count("(row CAL2); v1.1202, spec, code and tests: ") == 1  # v1.1202's third
    assert status.count("(row REG4); v1.1201, spec, code and tests: ") == 1  # v1.1201's fourth
    assert status.count("(row SESS4); v1.1200, spec, code and tests: ") == 1  # v1.1200's fifth
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1191, " not in status and "(row IDX2)" not in status  # from v1.1196 (row WFSTEP1)
    assert "; v1.1190, " not in status and "(row IDX1)" not in status  # from v1.1195 (row RL1)
    assert "; v1.1189, " not in status and "(row PROV1)" not in status  # from v1.1194 (row EXCL2)
    assert "; v1.1188, " not in status and "(row PAIRTOK4)" not in status  # from v1.1193 (row REG2)
    assert "; v1.1187, " not in status and "(row COMPTOK2)" not in status  # from v1.1192 (row IDX3)
    assert "; v1.1186, " not in status and "(row PAIRTOK1)" not in status  # from v1.1191 (row IDX2)
    assert "; v1.1185, " not in status and "(row COMPTOK1)" not in status  # from v1.1190 (row IDX1)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1182, " not in status and "(row SHOWN12)" not in status  # from v1.1187 (row COMPTOK2)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1171, " not in status and "(row PROCOVF1)" not in status  # from v1.1176 (row EST2)
    assert "; v1.1170, " not in status and "(row WFOVF1)" not in status  # from v1.1175 (row PAIRC1)
    assert "; v1.1169, " not in status and "(row PRTDIG1)" not in status  # from v1.1174 (row DELOVF4)
    assert "; v1.1168, " not in status and "(row BRFST1)" not in status  # from v1.1173 (row DELOVF3)
    assert "; v1.1167, " not in status and "(row DELOVF1)" not in status  # from v1.1172 (row DELOVF2)
    assert "; v1.1166, " not in status and "(row CALTOK1)" not in status  # from v1.1171 (row PROCOVF1)
    assert "; v1.1165, " not in status and "(row STTOK2)" not in status  # from v1.1170 (row WFOVF1)
    assert "; v1.1164, " not in status and "(row STTOK1)" not in status  # from v1.1169 (row PRTDIG1)
    assert "; v1.1163, " not in status and "(row STCNT3)" not in status  # from v1.1168 (row BRFST1)
    assert "; v1.1162, " not in status and "(row STCNT2)" not in status  # from v1.1167 (row DELOVF1)
    assert "; v1.1161, " not in status and "(row STCNT1)" not in status  # from v1.1166 (row CALTOK1)
    assert "; v1.1160, " not in status and "(row EVTOK1)" not in status  # from v1.1165 (row STTOK2)
    assert "; v1.1159, " not in status and "(row OUTC2)" not in status  # from v1.1164 (row STTOK1)
    assert "; v1.1158, " not in status and "(row WIL1)" not in status  # from v1.1163 (row STCNT3)
    assert "; v1.1157, " not in status and "(row DELEV1)" not in status  # from v1.1162 (row STCNT2)
    assert "; v1.1156, " not in status and "(row TASKTOK1)" not in status  # from v1.1161 (row STCNT1)
    assert "; v1.1155, " not in status and "(row TIER1)" not in status  # from v1.1160 (row EVTOK1)
    assert "; v1.1154, " not in status and "(row RW2b)" not in status  # from v1.1159 (row OUTC2)
    assert "; v1.1153, " not in status and "(row RW2a)" not in status  # from v1.1158 (row WIL1)
    assert "; v1.1152, " not in status and "(row RW2)" not in status  # from v1.1157 (row DELEV1)
    assert "; v1.1151, " not in status and "(row TASK5a)" not in status  # from v1.1156 (row TASKTOK1)
    assert "; v1.1150, " not in status and "(row TASK5)" not in status  # from v1.1155 (row TIER1)
    assert "; v1.1149, " not in status and "(row SPLIT1a)" not in status  # from v1.1154 (row RW2b)
    assert "; v1.1148, " not in status and "(row CI38i)" not in status  # from v1.1153 (row RW2a)
    assert "; v1.1147, " not in status and "(row CI38h)" not in status  # from v1.1152 (row RW2)
    assert "; v1.1146, " not in status and "(row SPLIT1)" not in status  # from v1.1151 (row TASK5a)
    assert "; v1.1145, " not in status and "(row EST1a)" not in status  # from v1.1150 (row TASK5)
    assert "; v1.1144, " not in status and "(row EST1)" not in status  # from v1.1149 (row SPLIT1a)
    assert "; v1.1143, " not in status and "(row OUTC1)" not in status  # from v1.1148 (row CI38i)
    assert "; v1.1142, " not in status and "(row CI38g)" not in status  # from v1.1147 (row CI38h)
    assert "; v1.1141, " not in status and "(row CI38f)" not in status  # from v1.1146 (row SPLIT1)
    assert "; v1.1140, " not in status and "(row REPBY1)" not in status  # from v1.1145 (row EST1a)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
    assert "; v1.1134, " not in status and "(row BUD4)" not in status  # from v1.1139 (row ITEMS1)
    assert "; v1.1133, " not in status and "(row STKEY3)" not in status  # from v1.1138 (row BUDF1)
    assert "; v1.1132, " not in status and "(row STKEY2)" not in status  # from v1.1137 (row JSON6)
    assert "; v1.1131, " not in status and "(row BUD3)" not in status  # from v1.1136 (row TASK4)
    assert "; v1.1130, " not in status and "(row CI38e)" not in status  # from v1.1135 (row TASK3)
    assert "; v1.1129, " not in status and "(row CI38d)" not in status  # from v1.1134 (row BUD4)
    assert "; v1.1128, " not in status and "(row SCOPE3)" not in status  # from v1.1133 (row STKEY3)
    assert "; v1.1127, " not in status and "(row CASC1)" not in status  # from v1.1132 (row STKEY2)
    assert "; v1.1126, " not in status and "(row PRIOR1)" not in status  # from v1.1131 (row BUD3)
    assert "; v1.1125, " not in status and "(row PRIOR2)" not in status  # from v1.1130 (row CI38e)
    assert "; v1.1124, " not in status and "(row WF1)" not in status  # from v1.1129 (row CI38d)
    assert "; v1.1123, " not in status and "(row SHADOW1)" not in status  # from v1.1128 (row SCOPE3)
    assert "; v1.1122, " not in status and "(row POL3)" not in status  # from v1.1127 (row CASC1)
    assert "; v1.1121, " not in status and "(row FAM1b)" not in status  # from v1.1126 (row PRIOR1)
    assert "; v1.1120, " not in status and "(row HEALTH4)" not in status  # from v1.1125 (row PRIOR2)
    assert "; v1.1119, " not in status and "(row SCOPE2)" not in status  # from v1.1124 (row WF1)
    assert "; v1.1118, " not in status and "(row SLICE4)" not in status  # from v1.1123 (row SHADOW1)
    assert "; v1.1117, " not in status and "(row SLICE3)" not in status  # from v1.1122 (row POL3)
    assert "; v1.1116, " not in status and "(row CI38c)" not in status  # from v1.1121 (row FAM1b)
    assert "; v1.1115, " not in status and "(row SLICE2)" not in status  # from v1.1120 (row HEALTH4)
    assert "; v1.1114, " not in status and "(row SLICE1)" not in status  # from v1.1119 (row SCOPE2)
    assert "; v1.1113, " not in status and "(row HEALTH3f)" not in status  # from v1.1118 (row SLICE4)
    assert "; v1.1112, " not in status and "(row TASKN2a)" not in status  # from v1.1117 (row SLICE3)
    assert "; v1.1111, " not in status and "(row TASKN3)" not in status  # from v1.1116 (row CI38c)
    assert "; v1.1110, " not in status and "(row TASKN2)" not in status  # from v1.1115 (row SLICE2)
    assert "; v1.1109, " not in status and "(row BUD2)" not in status  # from v1.1114 (row SLICE1)
    assert "; v1.1108, " not in status and "(row BUD1)" not in status  # from v1.1113 (row HEALTH3f)
    assert "; v1.1107, " not in status and "(row CI38a)" not in status  # from v1.1112 (row TASKN2a)
    assert "; v1.1106, " not in status and "(row TASKN1)" not in status  # from v1.1111 (row TASKN3)
    assert "; v1.1105, " not in status and "(row HEALTH3d)" not in status  # from v1.1110 (row TASKN2)
    assert "; v1.1104, " not in status and "(row HEALTH3c)" not in status  # from v1.1109 (row BUD2)
    assert "; v1.1103, " not in status and "(row HEALTH3)" not in status  # from v1.1108 (row BUD1)
    assert "; v1.1102, " not in status and "(row STKEY1a)" not in status  # from v1.1107 (row CI38a)
    assert "; v1.1101, " not in status and "(row CAL3d)" not in status  # from v1.1106 (row TASKN1)
    assert "; v1.1100, " not in status and "(row FAM1)" not in status  # from v1.1105 (row HEALTH3d)
    assert "; v1.1099, " not in status and "(row FAMEX1)" not in status  # from v1.1104 (row HEALTH3c)
    assert "; v1.1098, " not in status and "(row CAL3c)" not in status  # from v1.1103 (row HEALTH3)
    assert "; v1.1097, " not in status and "(row MSG1d)" not in status  # from v1.1102 (row STKEY1a)
    assert "; v1.1096, " not in status and "(row EXEC3b)" not in status  # from v1.1101 (row CAL3d)
    assert "; v1.1095, " not in status and "(row STKEY1)" not in status  # from v1.1100 (row FAM1)
    assert "; v1.1094, " not in status and "(row JSONV1b)" not in status  # from v1.1099 (row FAMEX1)
    assert "; v1.1093, " not in status and "(row JSONV1a)" not in status  # from v1.1098 (row CAL3c)
    assert "; v1.1092, " not in status and "(row JSONV1)" not in status  # from v1.1097 (row MSG1d)
    assert "; v1.1091, " not in status and "(row EXCL1)" not in status  # from v1.1096 (row EXEC3b)
    assert "; v1.1090, " not in status and "(row EXEC3a)" not in status  # from v1.1095 (row STKEY1)
    assert "; v1.1089, " not in status and "(row EXEC3)" not in status  # from v1.1094 (row JSONV1b)
    assert "; v1.1088, " not in status and "(row EXEC2)" not in status  # from v1.1093 (row JSONV1a)
    assert "; v1.1087, " not in status and "(row EXEC1b)" not in status  # from v1.1092 (row JSONV1)
    assert "; v1.1086, " not in status and "(row EXEC1a)" not in status  # from v1.1091 (row EXCL1)
    assert "; v1.1085, " not in status and "(row EXEC1)" not in status  # from v1.1090 (row EXEC3a)
    assert "; v1.1084, " not in status and "(row ROUTER1b)" not in status  # from v1.1089 (row EXEC3)
    assert "; v1.1083, " not in status and "(row ROUTER1a)" not in status  # from v1.1088 (row EXEC2)
    assert "; v1.1082, " not in status and "(row ROUTER1)" not in status  # from v1.1087 (row EXEC1b)
    assert "; v1.1081, " not in status and "(row MSG1c)" not in status  # from v1.1086 (row EXEC1a)
    assert "; v1.1080, " not in status and "(row MSG1b)" not in status  # from v1.1085 (row EXEC1)
    assert "; v1.1079, " not in status and "(row MSG1a)" not in status  # from v1.1084 (row ROUTER1b)
    assert "; v1.1078, " not in status and "(row TAG1c)" not in status  # from v1.1083 (row ROUTER1a)
    assert "; v1.1077, " not in status and "(row TAG2)" not in status  # from v1.1082 (row ROUTER1)
    assert "; v1.1076, " not in status and "(row MSG1)" not in status  # from v1.1081 (row MSG1c)
    assert "; v1.1075, " not in status and "(row TAG1b)" not in status  # from v1.1080 (row MSG1b)
    assert "; v1.1074, " not in status and "(row TAG1a)" not in status  # from v1.1079 (row MSG1a)
    assert "; v1.1073, " not in status and "(row COUNT1)" not in status  # from v1.1078 (row TAG1c)
    assert "; v1.1072, " not in status and "(row CAL3a)" not in status  # from v1.1077 (row TAG2)
    assert "; v1.1071, " not in status and "(row NUM2)" not in status  # from v1.1076 (row MSG1)
    assert "; v1.1070, " not in status and "(row SAME4e)" not in status  # from v1.1075 (row TAG1b)
    assert "; v1.1069, " not in status and "(row SAME4d)" not in status  # from v1.1074 (row TAG1a)
    assert "; v1.1068, " not in status and "(row SAME4c)" not in status  # from v1.1073 (row COUNT1)
    assert "; v1.1067, " not in status and "(row SAME4b)" not in status  # from v1.1072 (row CAL3a)
    assert "; v1.1066, " not in status and "(row SAME4a)" not in status  # from v1.1071 (row NUM2)
    assert "; v1.1065, " not in status and "(row SAME4)" not in status  # from v1.1070 (row SAME4e)
    assert "; v1.1064, " not in status and "(row NUM1b)" not in status  # from v1.1069 (row SAME4d)
    assert "; v1.1063, " not in status and "(row NUM1a)" not in status  # from v1.1068 (row SAME4c)
    assert "; v1.1062, " not in status and "(row NUM1)" not in status  # from v1.1067 (row SAME4b)
    assert "; v1.1061, " not in status and "(row SAME3)" not in status  # from v1.1066 (row SAME4a)
    assert "; v1.1060, " not in status and "(row JSON5)" not in status  # from v1.1065 (row SAME4)
    assert "; v1.1059, " not in status and "(row JSON4a)" not in status  # from v1.1064 (row NUM1b)
    assert "; v1.1058, " not in status and "(row JSON4)" not in status  # from v1.1063 (row NUM1a)
    assert "; v1.1057, " not in status and "(row CI43)" not in status  # from v1.1062 (row NUM1)
    assert "; v1.1056, " not in status and "(row JSON3)" not in status  # from v1.1061 (row SAME3)
    assert "; v1.1055, " not in status and "(row SAME2)" not in status  # from v1.1060 (row JSON5)
    assert "; v1.1054, " not in status and "(row ARGS6b)" not in status  # from v1.1059 (row JSON4a)
    assert "; v1.1053, " not in status and "(row ARGS5b)" not in status  # from v1.1058 (row JSON4)
    assert "; v1.1052, " not in status and "(row ARGS5a)" not in status  # from v1.1057 (row CI43)
    assert "; v1.1051, " not in status and "(row ARGS6a)" not in status  # from v1.1056 (row JSON3)
    assert "; v1.1050, " not in status and "(row ARGS6)" not in status  # from v1.1055 (row SAME2)
    assert "; v1.1049, " not in status and "(row ARGS5)" not in status  # from v1.1054 (row ARGS6b)
    assert "; v1.1048, " not in status and "(row CAL5a)" not in status  # from v1.1053 (row ARGS5b)
    assert "; v1.1047, " not in status and "(row ARGS3b)" not in status  # from v1.1052 (row ARGS5a)
    assert "; v1.1046, " not in status and "(row OPP3a)" not in status  # from v1.1051 (row ARGS6a)
    assert "; v1.1045, " not in status and "(row ARGS4b)" not in status  # from v1.1050 (row ARGS6)
    assert "; v1.1044, " not in status and "(row ARGS4a)" not in status  # from v1.1049 (row ARGS5)
    assert "; v1.1043, " not in status and "(row ARGS4)" not in status  # from v1.1048 (row CAL5a)
    assert "; v1.1042, " not in status and "(row ARGS3a)" not in status  # from v1.1047 (row ARGS3b)
    assert "; v1.1041, " not in status and "(row DOC117)" not in status  # from v1.1046 (row OPP3a)
    assert "; v1.1040, " not in status and "(row STATS1d)" not in status  # from v1.1045 (row ARGS4b)
    assert "; v1.1039, " not in status and "(row T148)" not in status  # from v1.1044 (row ARGS4a)
    assert "; v1.1038, " not in status and "(row CAL6d)" not in status  # from v1.1043 (row ARGS4)
    assert "; v1.1037, " not in status and "(row OPP3)" not in status  # from v1.1042 (row ARGS3a)
    assert "; v1.1036, " not in status and "(row ARGS3)" not in status  # from v1.1041 (row DOC117)
    assert "; v1.1035, " not in status and "(row DOC116)" not in status  # from v1.1040 (row STATS1d)
    assert "; v1.1034, " not in status and "(row DOC115)" not in status  # from v1.1039 (row T148)
    assert "; v1.1033, " not in status and "(row DOC113)" not in status  # from v1.1038 (row CAL6d)
    assert "; v1.1032, " not in status and "(row DOC114)" not in status  # from v1.1037 (row OPP3)
    assert "; v1.1031, " not in status and "(row STATS2)" not in status  # from v1.1036 (row ARGS3)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029 (row CAL10e)
    assert "; v1.1023, " not in status and "(row OUT4b)" not in status  # from v1.1028 (row ARGS2)
    assert "; v1.1022, " not in status and "(row OUT4)" not in status  # from v1.1027 (row CAL10a)
    assert "; v1.1021, " not in status and "(row OUT3)" not in status  # from v1.1026 (row CAL10d)
    assert "; v1.1020, " not in status and "(row ARGS1)" not in status  # from v1.1025 (row CAL10c)
    assert "; v1.1019, " not in status and "(row CAL9d)" not in status  # from v1.1024 (row CAL10b)
    assert "; v1.1018, " not in status and "(row CAL9c)" not in status  # from v1.1023 (row OUT4b)
    assert "; v1.1017, " not in status and "(row CAL10)" not in status  # from v1.1022 (row OUT4)
    assert "; v1.1016, " not in status and "(row CAL9b)" not in status  # from v1.1021 (row OUT3)
    assert "; v1.1015, " not in status and "(row CAL9)" not in status  # from v1.1020 (row ARGS1)
    assert "; v1.1014, " not in status and "(row CAL8b)" not in status  # from v1.1019 (row CAL9d)
    assert "; v1.1013, " not in status and "(row CAL7e)" not in status  # from v1.1018 (row CAL9c)
    assert "; v1.1012, " not in status and "(row CAL7d)" not in status  # from v1.1017 (row CAL10)
    assert "; v1.1011, " not in status and "(row CAL8a)" not in status  # from v1.1016 (row CAL9b)
    assert "; v1.1010, " not in status and "(row CAL7c)" not in status  # from v1.1015 (row CAL9)
    assert "; v1.1009, " not in status and "(row CAL7b)" not in status  # from v1.1014 (row CAL8b)
    assert "; v1.1008, " not in status and "(row CAL7)" not in status  # from v1.1013 (row CAL7e)
    assert "; v1.1007, " not in status and "(row CAL6e)" not in status  # from v1.1012 (row CAL7d)
    assert "; v1.1006, " not in status and "(row CAL8)" not in status  # from v1.1011 (row CAL8a)
    assert "; v1.1005, " not in status and "(row DOC112)" not in status  # from v1.1010 (row CAL7c)
    assert "; v1.1004, " not in status and "(row STATS1b)" not in status  # from v1.1009 (row CAL7b)
    assert "; v1.1003, " not in status and "(row CAL6b)" not in status  # from v1.1008 (row CAL7)
    assert "; v1.1002, " not in status and "(row CAL6a)" not in status  # from v1.1007 (row CAL6e)
    assert "; v1.1001, " not in status and "(row CAL6)" not in status  # from v1.1006 (row CAL8)
    assert "; v1.1000, " not in status and "(row STATS1)" not in status  # from v1.1005 (row DOC112)
    assert "; v1.999, " not in status and "(row CAL5)" not in status  # from v1.1004 (row STATS1b)
    assert "; v1.998, " not in status and "(row SAME1)" not in status  # from v1.1003 (row CAL6b)
    assert "; v1.997, " not in status and "(row CAL4a)" not in status  # from v1.1002 (row CAL6a)
    assert "; v1.996, " not in status and "(row CAL4)" not in status  # from v1.1001 (row CAL6)
    assert "; v1.995, " not in status and "(row CAL3b)" not in status  # from v1.1000 (row STATS1)
    assert "; v1.994, " not in status and "(row CAL3)" not in status  # from v1.999 (row CAL5)
    assert "; v1.993, " not in status and "(row DOC111)" not in status  # from v1.998 (row SAME1)
    assert "; v1.992, " not in status and "(row DOC110)" not in status  # from v1.997 (row CAL4a)
    assert "; v1.991, " not in status and "(row DOC109)" not in status  # from v1.996 (row CAL4)
    assert "; v1.990, " not in status and "(row CAL1)" not in status  # from v1.995 (row CAL3b)
    assert "; v1.989, " not in status and "(row DOC108)" not in status  # from v1.994 (row CAL3)
    assert "; v1.988, " not in status and "(row REC14a)" not in status  # from v1.993 (row DOC111)
    assert "; v1.987, " not in status and "(row REC14)" not in status  # from v1.992 (row DOC110)
    assert "; v1.986, " not in status and "(row TASK2)" not in status  # from v1.991 (row DOC109)
    assert "; v1.985, " not in status and "(row REG3)" not in status  # from v1.990 (row CAL1)
    assert "; v1.984, " not in status and "(row TASK1)" not in status  # from v1.989 (row DOC108)
    assert "; v1.983, " not in status and "(row JSON2)" not in status  # from v1.988 (row REC14a)
    assert "; v1.982, " not in status and "(row LOG8a)" not in status  # from v1.987 (row REC14)
    assert "; v1.981, " not in status and "(row LOG8)" not in status  # from v1.986 (row TASK2)
    assert "; v1.980, " not in status and "(row LOG7)" not in status  # from v1.985 (row REG3)
    assert "; v1.979, " not in status and "(row JSON1)" not in status  # from v1.984 (row TASK1)
    assert "; v1.978, " not in status and "(row LOG6s)" not in status  # from v1.983 (row JSON2)
    assert "; v1.977, " not in status and "(row LOG6q)" not in status  # from v1.982 (row LOG8a)
    assert "; v1.976, " not in status and "(row PRICE3)" not in status  # from v1.981 (row LOG8)
    assert "; v1.975, " not in status and "(row LOG6o)" not in status  # from v1.980 (row LOG7)
    assert "; v1.974, " not in status and "(row LOG6l)" not in status  # from v1.979 (row JSON1)
    assert "; v1.973, " not in status and "(row LOG6j)" not in status  # from v1.978 (row LOG6s)
    assert "; v1.972, " not in status and "(row LOG6e)" not in status  # from v1.977 (row LOG6q)
    assert "; v1.971, " not in status and "(row LOG6d)" not in status  # from v1.976 (row PRICE3)
    assert "; v1.970, " not in status and "(row LOG6b)" not in status  # from v1.975 (row LOG6o)
    assert "; v1.969, " not in status and "(row LOG6g)" not in status  # from v1.974 (row LOG6l)
    assert "; v1.968, " not in status and "(row LOG6c)" not in status  # from v1.973 (row LOG6j)
    assert "; v1.967, " not in status and "(row LOG6a)" not in status  # from v1.972 (row LOG6e)
    assert "; v1.966, " not in status and "(row LOG6)" not in status  # from v1.971 (row LOG6d)
    assert "; v1.965, " not in status and "(row LOG5i)" not in status  # from v1.970 (row LOG6b)
    assert "; v1.964, " not in status and "(row LOG5g)" not in status  # from v1.969 (row LOG6g)
    assert "; v1.963, " not in status and "(row LOG5e)" not in status  # from v1.968 (row LOG6c)
    assert "; v1.962, " not in status and "(row LOG5b)" not in status  # from v1.967 (row LOG6a)
    assert "; v1.961, " not in status and "(row LOG5a)" not in status  # from v1.966 (row LOG6)
    assert "; v1.960, " not in status and "(row LOG5)" not in status  # from v1.965 (row LOG5i)
    assert "; v1.959, " not in status and "(row LOG3c)" not in status  # from v1.964 (row LOG5g)
    assert "; v1.958, " not in status and "(row LOG2e)" not in status  # from v1.963 (row LOG5e)
    assert "; v1.957, " not in status and "(row LOG2d)" not in status  # from v1.962 (row LOG5b)
    assert "; v1.956, " not in status and "(row LOG2b)" not in status  # from v1.961 (row LOG5a)
    assert "; v1.955, " not in status and "(row LOG2c)" not in status  # from v1.960 (row LOG5)
    assert "; v1.954, " not in status and "(row LOG4)" not in status  # from v1.959 (row LOG3c)
    assert "; v1.953, " not in status and "(row LOG3b)" not in status  # from v1.958 (row LOG2e)
    assert "; v1.952, " not in status and "(row LOG2)" not in status  # from v1.957 (row LOG2d)
    assert "; v1.951, " not in status and "(row LOG3)" not in status  # from v1.956 (row LOG2b)
    assert "; v1.950, " not in status and "(row DOC103)" not in status  # from v1.955 (row LOG2c)
    assert "; v1.949, " not in status and "(row REC23)" not in status  # from v1.954 (row LOG4)
    assert "; v1.948, " not in status and "(row REC22)" not in status  # from v1.953 (row LOG3b)
    assert "; v1.947, " not in status and "(row REC21)" not in status  # from v1.952 (row LOG2)
    assert "; v1.946, " not in status and "(row REC20)" not in status  # from v1.951 (row LOG3)
    assert "; v1.945, " not in status and "(row REC19)" not in status  # from v1.950 (row DOC103)
    assert "; v1.944, " not in status and "(row REC18)" not in status  # from v1.949 (row REC23)
    assert "; v1.943, " not in status and "(row REC17)" not in status  # from v1.948 (row REC22)
    assert "; v1.942, " not in status and "(row REC12)" not in status  # from v1.947 (row REC21)
    assert "; v1.941, " not in status and "(row REC10)" not in status  # from v1.946 (row REC20)
    assert "; v1.940, " not in status and "(row REC7)" not in status  # from v1.945 (row REC19)
    assert "; v1.939, " not in status and "(row REC3)" not in status  # from v1.944 (row REC18)
    assert "; v1.938, " not in status and "(row REC2)" not in status  # from v1.943 (row REC17)
    assert "; v1.937, " not in status and "(row REC5)" not in status  # from v1.942 (row REC12)
    assert "; v1.936, " not in status and "(row REC6)" not in status  # from v1.941 (row REC10)
    assert "; v1.935, " not in status and "(row REC4)" not in status  # from v1.940 (row REC7)
    assert "; v1.934, " not in status and "(row REC1)" not in status  # from v1.939 (row REC3)
    assert "; v1.933, " not in status and "(row DOC100)" not in status  # from v1.938 (row REC2)
    assert "; v1.932, " not in status and "(row DOC102)" not in status  # from v1.937 (row REC5)
    assert "; v1.931, " not in status and "(row DOC101)" not in status  # from v1.936 (row REC6)
    assert "; v1.930, " not in status and "(row PRICE1f)" not in status  # from v1.935 (row REC4)
    assert "; v1.929, " not in status and "(row DOC98)" not in status  # from v1.934 (row REC1)
    assert "; v1.928, " not in status and "(row DOC99)" not in status  # from v1.933 (row DOC100)
    assert "; v1.927, " not in status and "(row DEL1ic2)" not in status  # from v1.932 (row DOC102)
    assert "; v1.926, " not in status and "(row DEL1ic1)" not in status  # from v1.931 (row DOC101)
    assert "; v1.925, " not in status and "(row DEL1ib)" not in status  # from v1.930 (row PRICE1f)
    assert "; v1.907, " not in status and "(row DOC84)" not in status  # from v1.912 (row ENSEMBLE1b)
    assert "; v1.906, " not in status and "(row VAL2)" not in status  # from v1.911 (row DOC90)
    assert "; v1.905, " not in status and "(row DEADLINE9)" not in status  # from v1.910 (row ENSEMBLE1a)
    assert "; v1.904, " not in status and "(row DEADLINE8)" not in status  # from v1.909 (row DOC89)
    assert "; v1.903, " not in status and "(row DOC49)" not in status  # from v1.908 (row DEADLINE10)
    assert "; v1.902, " not in status and "(row DOC83)" not in status  # from v1.907 (row DOC84)
    # v1.908's fifth and last, from v1.912 (row ENSEMBLE1b)
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert "; v1.901, " not in status and "(row DEADLINE7)" not in status  # from v1.906 (row VAL2)
    assert "; v1.899, " not in status and "(row DEADLINE6)" not in status  # from v1.904 (row DEADLINE8)
    assert "; v1.900, " not in status and "(row DEADLINE6b)" not in status  # from v1.905 (row DEADLINE9)
    assert "; v1.898, " not in status and "(row DOC82)" not in status  # from v1.903 (row DOC49)
    assert "; v1.897, " not in status and "(row DOC81)" not in status  # from v1.902 (row DOC83)
    assert "; v1.896, " not in status and "(row DEADLINE5)" not in status  # from v1.901 (row DEADLINE7)
    assert "; v1.895, " not in status and "(row DOC80)" not in status  # from v1.900 (row DEADLINE6b)
    assert status.count("; v1.") == 4 and status.isascii() and "(row DEADLINE3)" not in status  # from v1.898
    assert status.endswith("having no trials (row STATSKEY1); earlier versions are in CHANGELOG.md)")  # from v1.912 (row ENSEMBLE1b)
