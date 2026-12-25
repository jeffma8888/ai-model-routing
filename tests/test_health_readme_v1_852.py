"""DESIGN 5.2 v1.852 (row T116, review iter-757 should-fix 1 and 2, nits 1, 2 and 4): README's pair sentence and a
routed call's trial given back.

v1.851's pair sentence said a harness given `harness_reserves=True` reserves each side call by `reserve(side,
tokens)`; with it the pair's own `reserve_all` is not made (7 v1.818), so a harness that never calls `reserve` makes
side calls the limiter does not count. The sentence now says the harness is given `reserve(side, tokens)` and must
call it before each side call, and the health paragraph puts its give-back clause in parentheses. The section is
then 29,769 of its 30,000-byte cap, 231 bytes of room for rows HEALTH2 and BUDGET7, and the README less v1.852's
words is v1.851's byte for byte (without_v1_852). A routed call whose read takes a model's trial and whose entry on
that model the rate limiter or a refuse budget refuses gives the trial back with no provider call on the model
(`_entries`' `finally`, 7 v1.840 and v1.841, which state it for a shed shadow). A docs slice: no package module
changes.
"""

import hashlib
import re
from pathlib import Path

import pytest

from model_routing import Budget, BudgetExceeded, BudgetLedger, RateLimiter
from test_executor_health import MESSAGES, Clock, _called, _executor, _ok, _watched
from test_health_readme_v1_851 import HEALTH as HEALTH_V1_851, PAIR as PAIR_V1_851, SECTION_V1_851
from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, link_problems, paragraphs, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, without_v1_898  # v1.898 (row DOC82)
from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
from test_readme_trim import without_v1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import ADDED_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import (GROWN_V1_852, HEALTH_LEAD, RATE_LEAD, README_SHA256_V1_851, SWAPS_V1_852,
                              without_v1_851, without_v1_852)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PAIR = ("A pair run reserves one request of each side, both or neither, or with `harness_reserves=True` its harness "
        "is given `reserve(side, tokens)` and must call it before each side call.")
HEALTH = ("Off by default, `Executor(..., open_after_errors=N, open_for_s=60.0)` opens a model after N "
          "`ProviderError`s in a row, for that executor alone: a route starting in the next `open_for_s` seconds "
          "passes it with no provider call, each skip in `health_moves`, and a shadow on it is shed; then one call at a "
          "time takes its trial (given back if no provider call on it follows): an answer closes it, an error reopens "
          "it. Pair harnesses ignore it ([DESIGN 7](DESIGN.md#7-execution-with-fallback-executorpy), "
          "[Harvey](research/production-lessons.md#tenant-policy-and-provider-health-are-routing-inputs)).")
SECTION_V1_852 = 29_769
ROOM_V1_852 = 231


def _found():
    # v1.870 (row DOC73): v1.869's words, read through without_v1_870 (tests/test_readme_rate_limit_replays_v1_870.py)
    found = paragraphs(without_v1_870(README.read_text(encoding="utf-8")), PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(RATE_LEAD)]
    return found[at], found[at + 1]


def test_the_pair_sentence_says_the_harness_is_given_reserve_and_must_call_it():
    rate, _ = _found()
    assert rate.count(PAIR) == 1 and rate.isascii()
    assert "its harness reserves each side call by" not in rate
    assert without_v1_852(rate).count(PAIR_V1_851) == 1 and PAIR_V1_851 not in rate
    assert len(rate.encode("utf-8")) == 1_567 and len(without_v1_852(rate).encode("utf-8")) == 1_546
    # 7 v1.818: what the sentence now says, that the pair's own reservation is not made and reserve is the harness's
    seven = DESIGN.read_text(encoding="utf-8").split("\n## 7. ", 1)[1].split("\n## ", 1)[0]
    for words in ("with `harness_reserves=True` the pair's `reserve_all` (v1.816) is not made, so the harness's calls "
                  "alone are counted",
                  "`reserve(side, tokens)` reserves one provider call the harness is about to make"):
        assert seven.count(words) == 1, words


def test_the_health_paragraph_puts_the_give_back_in_parentheses():
    _, health = _found()
    assert health == HEALTH and HEALTH.startswith(HEALTH_LEAD) and HEALTH.isascii()
    assert HEALTH.count("takes its trial (given back if no provider call on it follows): an answer closes it, ") == 1
    assert without_v1_852(HEALTH) == HEALTH_V1_851 and len(HEALTH.encode("utf-8")) == 595


def test_the_section_has_the_stated_room_and_its_links_resolve():
    text = README.read_text(encoding="utf-8")
    assert GROWN_V1_852 == 1_567 - 1_546 + 595 - 594 == 22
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
    assert size(text, PRODUCTION) - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_851 + GROWN_V1_852 == SECTION_V1_852
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_852 == ROOM_V1_852 and PRODUCTION_CAP_V1_629 == 30_000
    assert link_problems(text) == []


def test_the_readme_less_v1_852_has_v1_851s_bytes():
    text = README.read_text(encoding="utf-8")
    assert hashlib.sha256(without_v1_852(text).encode("utf-8")).hexdigest() == README_SHA256_V1_851
    assert without_v1_852(without_v1_852(text)) == without_v1_852(text)
    assert without_v1_851(text) == without_v1_851(without_v1_852(text))  # the older chain reads through it
    # from v1.898 (row DOC82), whose room drops the trial sentence's "(given back if no provider call on it follows)"
    # (DESIGN 7 states it), the swaps are read from the README less v1.898's words
    assert len(SWAPS_V1_852) == 2 and all(without_v1_898(text).count(new) == 1 for _, new in SWAPS_V1_852)


def test_a_routed_call_whose_trial_entry_the_limiter_refuses_gives_the_trial_back():
    # review iter-757 should-fix 2: f/a's one request a minute went to the first call, so after f/a's opening ends the
    # next call's read takes its trial and the limiter refuses that entry; the call moves on, and the trial goes back
    limiter_clock = Clock()  # the limiter's own clock, apart from the executor's
    limiter = RateLimiter({"f/a": {"rpm_limit": 1}}, clock=limiter_clock)
    executor, provider, log, clock = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok}, open_after_errors=1,
                                               open_for_s=10, rate_limiter=limiter)
    assert executor.call("o", MESSAGES).model == "f/a"  # f/a's one request of this window
    executor._health["f/a"] = [1, 5.0]  # f/a opened and its opening ended at 5.0
    clock.now = 10.0
    reads = _watched(executor)  # review iter-758 nit 4: test_executor_health's wrapper of each read
    result = executor.call("o", MESSAGES)
    assert result.model == "f/b" and [took for _, took in reads] == [["f/a"]]  # it took f/a's trial, then the limiter
    # refused f/a
    assert _called(provider) == ["f/a", "f/b"]  # no provider call on f/a
    assert executor._trials == {} and executor._health["f/a"] == [1, 5.0]  # given back, its run and end kept
    assert log.records[-1]["throttle_moves"] == [{"entry": "f/a", "model": "f/a", "limit": "rpm_limit",
                                                  "batch": False}]
    limiter_clock.now = 61.0  # past f/a's window of 60 s from 0.0 (review iter-758 nit 3: 60.0 was its edge)
    assert executor.call("o", MESSAGES).model == "f/a"  # the next read takes the trial given back
    assert _called(provider) == ["f/a", "f/b", "f/a"] and reads[-1][1] == ["f/a"]
    assert "f/a" not in executor._health and executor._trials == {}  # its answer closes it


def test_a_routed_call_whose_trial_entry_a_refuse_budget_refuses_gives_the_trial_back():
    # review iter-757 should-fix 2: a refuse budget of 0.0005 refuses f/a's hold of 0.001 at 0 prompt tokens, so the
    # call raises on its first entry, after its read took f/a's trial
    ledger = BudgetLedger([Budget("r", 0.0005, "refuse")])
    executor, provider, log, clock = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok}, open_after_errors=1,
                                               open_for_s=10, ledger=ledger)
    executor._health["f/a"] = [1, 5.0]  # f/a opened and its opening ended at 5.0
    clock.now = 10.0
    reads = _watched(executor)
    with pytest.raises(BudgetExceeded) as raised:
        executor.call("o", MESSAGES, prompt_tokens=0)
    assert raised.value.model == "f/a" and [took for _, took in reads] == [["f/a"]]  # it took f/a's trial, then the
    # budget refused it
    assert _called(provider) == []
    assert executor._trials == {} and executor._health["f/a"] == [1, 5.0]  # given back, its run and end kept
    assert [record.get("budget_event") for record in log.records] == ["refused"]


def test_design_5_2_states_v1_852_after_v1_851():
    five_two = DESIGN.read_text(encoding="utf-8").split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    lines = five_two.split("\n")
    [mine] = [line for line in lines if line.startswith("- v1.852 ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("- v1.851 README room and the health rule's scope (row T115, ")
    # v1.668's bullet followed it until v1.853 (row T117), whose bullet does
    assert lines[at + 1].startswith("- v1.853 v1.852's amended clauses and its test tidy-ups (row T117, ")
    assert mine.startswith("- v1.852 README pair sentence and a routed call's trial give-back (row T116, review "
                           "iter-757 should-fix 1 and 2, nits 1, 2 and 4; ")
    for words in ("so the harness's calls alone are counted and a harness that never calls `reserve` makes side calls "
                  "the limiter does not count (7 v1.818).",
                  "The sentence now says its harness is given `reserve(side, tokens)` and must call it before each "
                  "side call,",
                  "puts its give-back clause in parentheses,",
                  "goes from 1,546 to 1,567 bytes and the one on the health rule from 594 to 595,",
                  "the section is 29,769 of its 30,000-byte cap (v1.629), 231 bytes of room, which the README words "
                  "of rows HEALTH2 and BUDGET7 share.",
                  "This amends v1.851's room above, and with it v1.850's closing clause above",
                  "the rate limiter or a refuse budget refuses makes no provider call on it and gives the trial back,",
                  "`_entries`' `finally` gives back every trial its read took that no provider call answered",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_health_readme_v1_852.py.") and mine.isascii() and "``" not in mine
    assert len(mine.encode("utf-8")) <= 5_000


def test_the_changelog_holds_v1_852_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_852_and_the_status_line_leads_with_it until v1.853 (row T117), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.854 (row E28f), then
    # ..._comes_third_in_the_status_line until v1.855 (row T119), then ..._comes_fourth_in_the_status_line until
    # v1.856 (row T120), then ..._comes_fifth_in_the_status_line until v1.857 (row E29a), whose clause pushed it off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-257]
    assert last.startswith("- v1.852 (2026-12-07): docs and tests (5.2, row T116, review iter-757 should-fix 1 and 2, "
                           "nits 1, 2 and 4). README's pair sentence says again that with `harness_reserves=True` ")
    for words in ("the harness is given `reserve(side, tokens)` and must call it before each side call,",
                  "puts its give-back clause in parentheses.",
                  "A test holds a routed call's trial given back when the rate limiter or a refuse budget refuses its "
                  "entry;"):
        assert last.count(words) == 1, words
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.852 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1108, 2026-12-25 (v1.1108, ")
    # from v1.856 (row T120) its clause ended the line; from v1.857 (row E29a) it has left it, and v1.853's ends it
    assert "; v1.852, " not in status and "when the rate limiter or a budget refuses its entry (row T116)" not in status
    # from v1.858 (row E29b) v1.853's clause has left the line too, and v1.854's ends it
    # from v1.859 (row T121) v1.854's clause has left the line too, and v1.855's ends it
    # from v1.860 (row T122) v1.855's clause has left the line too, and v1.856's ends it
    # from v1.861 (row E29c) v1.856's clause has left the line too, and v1.857's ends it
    # from v1.862 (row DOC71) v1.857's clause has left the line too, and v1.858's ends it
    # from v1.863 (row E30a) v1.858's clause has left the line too, and v1.859's ends it
    # from v1.864 (row T124) v1.859's clause has left the line too, and v1.860's ends it
    # from v1.865 (row DOC75) v1.860's clause has left the line too, and v1.861's ends it
    # from v1.866 (row T125) v1.861's clause has left the line too, and v1.862's ends it
    # later versions pushed more off; the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert status.endswith("`Executor` docstrings name a closing `RateLimited`'s `.health_moves` (row HEALTH3c); earlier versions are in "
                           "CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and "; v1.848, " not in status
    assert status.endswith(" (row HEALTH3c); earlier versions are in CHANGELOG.md)")  # (row T117) until v1.858 (row E29b),
    # then (row E28f) until v1.859 (row T121), then (row T119) until v1.860 (row T122), then (row T120) until
    # v1.861 (row E29c), then (row E29a) until v1.862 (row DOC71)
    assert re.search(r"\(row T112\)", status) is None

