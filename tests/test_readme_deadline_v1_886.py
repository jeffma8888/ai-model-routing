"""DESIGN 5.2 v1.886 (row DOC78): README's paragraph on the health rule names `.call`'s whole-call `deadline_s`.

The paragraph on `open_after_errors` in `## Running it in production` ends, after v1.885's reading of RouterBench's
outage replay, with one sentence (7 v1.876 to v1.878 and v1.884, 6 v1.879): `Executor.call(..., deadline_s=S)`
starts no route entry once S seconds have passed on the executor's clock and raises as a route that ran out does,
naming the entries not started in `.deadline_cut`; it logs a deadline record and gives a provider taking
`time_left_s`, as `OpenAICompatibleProvider` does, the time left. Each name in it is checked against the code here,
and a cut call run through the executor gives what it says. v1.885's sentence names bar 0.8 `cost_effective` beside
the model it takes down, since outage.py picks the down model per bar and flavor (review iter-799 nit 1), rebuilt from
the committed outage.json here as v1.885's test rebuilds its own. The two cost 319 bytes of the 321 the one DESIGN
5.2 room sentence stated at v1.885, restated in place: 29,998 of the section's 30,000-byte cap, 2 bytes of room. The
README less v1.886's words is v1.885's byte for byte (without_v1_886), and every README transcript keeps its bytes. A
docs slice: no package module changes.
"""

import ast
import hashlib
import inspect
import json
import re
from pathlib import Path

import pytest

import model_routing
from model_routing import AllModelsFailed, BudgetExceeded, Executor, OpenAICompatibleProvider, RateLimited
from model_routing import monitor as monitor_module
from model_routing.executor import _takes_time_left
from test_executor_health import MESSAGES, Clock, _called, _down, _executor, _ok
from test_executor_time_left import Timed, _executor as timed_executor, _slow
from test_readme_outage_replay_v1_885 import BAR, FLAVOR, LINK, NUMBER, PROMOTE_LEAD, _reading
from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, link_problems, paragraphs, size
from test_readme_trim import (DEADLINE_V1_886, GROWN_V1_886, HEALTH_END_V1_884, HEALTH_LEAD, OUTAGE_V1_885,
                              OUTAGE_V1_886, README_SHA256_V1_874, README_SHA256_V1_884, README_SHA256_V1_885,
                              SWAPS_V1_886, without_v1_875, without_v1_885, without_v1_886, without_v1_887)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PACKAGE = ROOT / "model_routing"
SECTION_V1_885, SECTION_V1_886, ROOM_V1_886 = 29_679, 29_998, 2
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
CODE = re.compile(r"`([^`]+)`")


def _readme():
    return README.read_text(encoding="utf-8")


def _health(text):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(HEALTH_LEAD)]
    return found


def _five2():
    design = DESIGN.read_text(encoding="utf-8")
    return design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0].split("\n")


def _assigns_deadline_cut(class_name):
    """the module of model_routing/ that defines ``class_name`` and whether its ``__init__`` sets ``self.deadline_cut``"""
    found = []
    for path in sorted(PACKAGE.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ClassDef) and node.name == class_name:
                [init] = [f for f in node.body if isinstance(f, ast.FunctionDef) and f.name == "__init__"]
                sets = any(isinstance(target, ast.Attribute) and target.attr == "deadline_cut"
                           and isinstance(target.value, ast.Name) and target.value.id == "self"
                           for sub in ast.walk(init) if isinstance(sub, (ast.Assign, ast.AnnAssign))
                           for target in (sub.targets if isinstance(sub, ast.Assign) else [sub.target]))
                found.append((path.name, sets))
    return found


# --- each name in the sentence is the code's ---------------------------------------------------------------------

def test_the_sentence_names_only_what_the_code_has():
    assert CODE.findall(DEADLINE_V1_886) == ["Executor.call(..., deadline_s=S)", ".deadline_cut", "time_left_s",
                                             "OpenAICompatibleProvider"]
    for name in ("Executor", "AllModelsFailed", "BudgetExceeded", "RateLimited", "OpenAICompatibleProvider"):
        assert name in model_routing.__all__, name
    # `Executor.call(..., deadline_s=S)`: a keyword-only parameter, None by default (7 v1.876)
    deadline = inspect.signature(Executor.call).parameters["deadline_s"]
    assert deadline.kind is inspect.Parameter.KEYWORD_ONLY and deadline.default is None
    # `.deadline_cut`: set by each of the three classes a route that ran out raises (7 v1.876 and v1.877)
    assert _assigns_deadline_cut("AllModelsFailed") == [("executor.py", True)]
    assert _assigns_deadline_cut("BudgetExceeded") == [("budget.py", True)]
    assert _assigns_deadline_cut("RateLimited") == [("budget.py", True)]
    # `time_left_s`: a keyword of the adapter's `complete`, None by default (6 v1.879)
    left = inspect.signature(OpenAICompatibleProvider.complete).parameters["time_left_s"]
    assert left.kind is inspect.Parameter.KEYWORD_ONLY and left.default is None
    # and the executor's own read of an adapter instance says it takes the keyword (review iter-801 nit 3)
    assert _takes_time_left(OpenAICompatibleProvider("https://example.org/v1")) is True
    # a deadline record (8.1 v1.878): its keys, the cut entries among them
    keys = [key for key, _ in monitor_module.DEADLINE_RECORD_KEYS]
    assert "deadline_event" in keys and "deadline_cut" in keys and "deadline_s" in keys


def test_a_cut_call_does_what_the_sentence_says():
    clock = Clock()
    executor, provider, log, _ = _executor({"f/a": _slow(clock, 5.0, _down), "f/b": _ok, "f/c": _ok}, clock=clock)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    # no route entry starts once the deadline has passed on the executor's clock
    assert _called(provider) == ["f/a"]
    # it raises as a route that ran out does, naming the entries not started in `.deadline_cut`
    assert raised.value.deadline_cut == ("f/b", "f/c")
    # a monitor gets a deadline record, the call's last (v1.887's words; v1.886 said it logs one)
    assert log.records[-1]["deadline_event"] == "cut" and log.records[-1]["deadline_cut"] == ["f/b", "f/c"]


def test_a_provider_taking_time_left_s_is_given_the_time_left():
    clock = Clock()
    clock.now = 100.0
    provider = Timed({"f/a": _slow(clock, 4.0, _down), "f/b": _ok})
    executor, _ = timed_executor(provider, clock)
    assert executor.call("o", MESSAGES, deadline_s=10.0).model == "f/b"
    assert provider.lefts == [("f/a", 10.0), ("f/b", 6.0)]


# --- the README words -------------------------------------------------------------------------------------------

def test_the_reworded_outage_sentence_is_the_committed_files_reading():
    seed, before, down, ruled, rule, failed, spared = _reading()
    assert OUTAGE_V1_886 == (
        f" A public replay fails every call to the model RouterBench's routes use most at bar {BAR} `{FLAVOR}` for "
        f"the middle half of seed {seed}'s held-out calls: `success` falls from {before} to {down} with no rule and "
        f"to {ruled} at `open_after_errors={rule}`, whose openings outlast the outage, while failed provider calls "
        f"fall from {failed} to {spared}; the replay assumes a failed call costs nothing and takes no time, so the "
        f"rule's gain there is the calls it spares ([RouterBench]({LINK})).")
    words = OUTAGE_V1_886.split(" ([RouterBench]", 1)[0]
    # the bar now comes before the stretch, the rest in v1.885's order
    assert NUMBER.findall(words) == ["0.8", "0", "0.814", "0.579", "0.570", "3", "6,149", "658"]
    # only the bar and flavor moved, and the comma after them went
    assert OUTAGE_V1_886.replace(" at bar 0.8 `cost_effective` for", " for").replace(
        "calls: `success`", "calls: at bar 0.8 `cost_effective`, `success`") == OUTAGE_V1_885


def test_the_two_sentences_end_the_health_paragraph_and_the_promotion_one_follows():
    text = without_v1_887(_readme())  # from v1.887 (row T130), which rewords the deadline sentence
    assert SWAPS_V1_886 == ((OUTAGE_V1_885, OUTAGE_V1_886 + DEADLINE_V1_886),)
    assert text.count(OUTAGE_V1_886 + DEADLINE_V1_886) == 1 and text.count(OUTAGE_V1_885) == 0
    assert _health(text).endswith(HEALTH_END_V1_884 + OUTAGE_V1_886 + DEADLINE_V1_886)
    found = paragraphs(text, PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(HEALTH_LEAD)]
    assert found[at + 1].startswith(PROMOTE_LEAD)
    assert len(found) == len(paragraphs(without_v1_886(text), PRODUCTION))
    for words in (OUTAGE_V1_886, DEADLINE_V1_886):
        assert words.isascii() and "\n" not in words and "v1." not in words
    # README's one link to the outage section is still the reworded sentence's
    assert text.count(f"]({LINK})") == 1 and link_problems(text) == []
    # the sentence on the deadline is README's only mention of one: `deadline_s`, `.deadline_cut` and its record
    assert text.lower().count("deadline") == DEADLINE_V1_886.lower().count("deadline") == 3


def test_the_section_less_v1_887_holds_v1_886s_room():
    # named test_the_section_holds_the_stated_room until v1.887 (row T130), whose words take 5 bytes off
    text = without_v1_887(_readme())
    assert GROWN_V1_886 == len(DEADLINE_V1_886.encode("utf-8")) - 1 == 319
    assert size(without_v1_886(text), PRODUCTION) == SECTION_V1_885
    assert size(text, PRODUCTION) == SECTION_V1_885 + GROWN_V1_886 == SECTION_V1_886 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_886 == ROOM_V1_886


def test_the_readme_less_v1_886_has_v1_885s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_886(text).encode("utf-8")).hexdigest() == README_SHA256_V1_885
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_886(text)) != []
    # without_v1_885 and without_v1_875 read through without_v1_886, so they still give v1.884's and v1.874's bytes
    assert hashlib.sha256(without_v1_885(text).encode("utf-8")).hexdigest() == README_SHA256_V1_884
    assert hashlib.sha256(without_v1_875(text).encode("utf-8")).hexdigest() == README_SHA256_V1_874


def test_without_v1_886_returns_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_886(without_v1_886(text)) == without_v1_886(text) != text
    assert without_v1_886("no such words") == "no such words"


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_5_2_states_v1_886_after_v1_885():
    # named ..._and_restates_the_room until v1.887 (row T130), whose bullet restates the room sentence
    lines = _five2()
    [mine] = [line for line in lines if line.startswith("- v1.886 ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("- v1.885 README outage replay (row DOC77; ")
    assert lines[at + 1].startswith("- v1.887 README deadline record under a monitor (row T130, ")  # from v1.887
    assert lines[at + 2].startswith("- v1.888 README deadline runs on (row T131, ")  # from v1.888
    assert lines[at + 3].startswith("- v1.895 README deadline count (row DOC80; ")  # from v1.895
    assert lines[at + 4].startswith("- v1.897 README workflow deadline (row DOC81; ")  # from v1.897
    assert lines[at + 5].startswith("- v1.898 README hand-off deadline (row DOC82; ")  # from v1.898
    assert lines[at + 6].startswith("- v1.902 README pair deadline (row DOC83; ")  # from v1.902
    assert lines[at + 7].startswith("- v1.907 README later-call deadline (row DOC84; ")  # from v1.907
    assert lines[at + 8].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909
    assert lines[at + 9].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 10].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 12].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 13].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 14].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 15].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 16].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 17].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 18].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 19].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 20].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 21].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    assert mine.startswith("- v1.886 README whole-call deadline (row DOC78, review iter-799 nit 1; 6 v1.879, 7 v1.876 "
                           "to v1.878 and v1.884): the paragraph on the health rule in `## Running it in production` "
                           "ends, after v1.885's reading, with one sentence that `Executor.call(..., deadline_s=S)` ")
    for words in ("starts no route entry once S seconds have passed on the executor's clock and raises as a route "
                  "that ran out does, naming the entries not started in `.deadline_cut` (7 v1.876 and v1.877)",
                  "that it logs a deadline record (7 v1.878)",
                  "gives a provider whose `complete` takes `time_left_s`, as `OpenAICompatibleProvider`'s does, the "
                  "time left (7 v1.884, 6 v1.879)",
                  "Each name in it is checked against the code by a test",
                  "since outage.py picks the down model per bar and flavor (review iter-799 nit 1)",
                  "The paragraph on promotion still comes right after the one on the health rule.",
                  "README names no DESIGN version, so the paragraph's pointer, which names 7, stays as it is.",
                  "v1.869's room sentence (above) is restated in place.",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_readme_deadline_v1_886.py.") and mine.isascii()
    assert len(mine.encode("utf-8")) <= 6_000
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count("Room, as of v1.") == 1
    # from v1.887 (row T130) the one room sentence is restated as of v1.887 (tests/test_readme_deadline_record_v1_887.py)
    # and from v1.888 (row T131) as of v1.888 (tests/test_readme_deadline_runs_on_v1_888.py)
    assert design.count("Room, as of v1.886: ") == 0
    [b869] = [line for line in lines if line.startswith("- v1.869 ")]
    assert b869.count("Room, as of v1.1041: ") == 1


def test_outage_py_picks_the_down_model_per_bar_and_flavor():
    source = (ROOT / "evidence" / "routerbench" / "outage.py").read_text(encoding="utf-8")
    assert source.count('"""The model the unlimited replay\'s routed calls use most, the first by ID on a tie."""') == 1
    rows = json.loads((ROOT / "evidence" / "routerbench" / "outage.json").read_text(encoding="utf-8"))["rows"]
    down = {(r["bar"], r["flavor"]): r["down_model"] for r in rows}
    # not one model for every bar and flavor, so the sentence names the one it reads
    assert len(set(down.values())) > 1 and (BAR, FLAVOR) in down
    # by bar at one flavor, and by flavor at one bar (review iter-801 nit 2)
    assert down[(0.6, "cost_effective")] != down[(BAR, FLAVOR)]
    assert down[(0.6, "cost_effective")] != down[(0.6, "cost_blind")]


def test_the_changelog_holds_v1_886_before_v1_887_and_its_clause_left_the_status_line():
    # every line here one further from the end from v1.895 (row DOC80), whose line follows v1.894's, as from
    # v1.894 (row DEADLINE4) and v1.893 (row DEADLINE3), each after the one before
    # every line here one further from the end from v1.892 (row DEADLINE2), whose line follows v1.891's
    # named ..._and_its_clause_ends_the_status_line until v1.891 (row T134), whose line follows v1.890's and whose
    # clause leads, pushing this one off
    # named ..._and_its_clause_comes_fourth until v1.890 (row T133), whose line follows v1.889's and whose clause
    # leads, pushing v1.885's off
    # named ..._and_its_clause_comes_third until v1.889 (row DOC79), whose line follows v1.888's and whose clause
    # leads
    # named ..._and_its_clause_comes_second until v1.888 (row T131), whose line follows v1.887's and whose clause
    # leads
    # named test_the_changelog_ends_with_v1_886_and_the_status_line_leads_with_it until v1.887 (row T130), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-199]  # from v1.892 (row DEADLINE2)
    assert changelog[-198].startswith("- v1.887 (2026-12-09): ")
    assert changelog[-197].startswith("- v1.888 (2026-12-09): ")  # from v1.888 (row T131)
    assert changelog[-196].startswith("- v1.889 (2026-12-09): ")  # from v1.889 (row DOC79)
    assert changelog[-195].startswith("- v1.890 (2026-12-10): ")  # from v1.890 (row T133)
    assert changelog[-194].startswith("- v1.891 (2026-12-10): ")  # from v1.891 (row T134)
    assert changelog[-193].startswith("- v1.892 (2026-12-10): ")  # from v1.892 (row DEADLINE2)
    assert last.startswith("- v1.886 (2026-12-09): docs and tests (5.2, row DOC78, review iter-799 nit 1). README's "
                           "paragraph on the health rule ends with one sentence on `.call`'s whole-call `deadline_s`")
    assert last.count("naming the entries not started in `.deadline_cut`, logs a deadline record and gives a provider "
                      "taking `time_left_s` the time left.") == 1
    assert last.count("v1.885's sentence names its bar and flavor beside its down model") == 1
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.886 ") for line in changelog) == 1
    assert changelog[-200].startswith("- v1.885 (2026-12-09): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    # v1.891 (row T134) pushed this one off; the newest version leads, and the oldest clause kept ends it
    # (v1.891's at v1.895, row T134), which the end pin below names
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")
    assert "; v1.886, " not in status and "(row DOC78)" not in status
    assert status.count("; v1.") == 4 and status.isascii()
    assert status.endswith("with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
