"""DESIGN 5.2 v1.851 (row T115, review iter-756 should-fix 1 and 2): room in README's production section, then the
health rule's scope.

For room, the paragraph on rate limits (4.6 v1.820) goes from 1,882 to 1,546 bytes: it drops that a procedure's
refused model call is raised into its function (7 v1.795), the per-task line `model-routing report` prints after its
table (10 v1.815), and from its pair sentence the names `.call_pair` and `.call_delegated`, `whatever the harness
sends` and what a refusal does inside the harness (7 v1.818); each dropped clause is pinned to a phrase of the DESIGN
subsection that states it (DROPPED_V1_851), which the paragraph's pointer still names. The paragraph on the health
rule (v1.850) goes from 508 to 594 bytes: the rule holds for that executor alone, and one call at a time takes a
model's trial, given back if no provider call on the model follows (7 v1.840 and v1.841). The section is then 29,747
of its 30,000-byte cap, 253 bytes of room for rows HEALTH2 and BUDGET7. The README less v1.851's words is v1.850's
byte for byte (without_v1_851). A docs slice: no package module changes.
"""

import hashlib
import re
from pathlib import Path

import test_executor_health
from test_executor_health import MESSAGES, _called, _down, _executor, _health, _ok, _router
from test_health_readme import HEALTH as HEALTH_V1_850, SECTION_V1_849
from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, link_problems, paragraphs, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035  # v1.898 (row DOC82)
from test_readme_trim import (ADDED_V1_850, GROWN_V1_851, HEALTH_LEAD, RATE_LEAD, README_SHA256_V1_850, SWAPS_V1_851,
                              without_v1_851)
from test_readme_trim import GROWN_V1_852, without_v1_852  # v1.852 (row T116)
from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import ADDED_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
HEALTH = ("Off by default, `Executor(..., open_after_errors=N, open_for_s=60.0)` opens a model after N "
          "`ProviderError`s in a row, for that executor alone: a route starting in the next `open_for_s` seconds "
          "passes it with no provider call, each skip in `health_moves`, and a shadow on it is shed; then one call at a "
          "time takes its trial, given back if no provider call on it follows: an answer closes it, an error reopens "
          "it. Pair harnesses ignore it ([DESIGN 7](DESIGN.md#7-execution-with-fallback-executorpy), "
          "[Harvey](research/production-lessons.md#tenant-policy-and-provider-health-are-routing-inputs)).")
PAIR = ("A pair run reserves one request of each side, both or neither, or with `harness_reserves=True` its harness "
        "reserves each side call by `reserve(side, tokens)`.")
# each clause v1.851 drops from the paragraph on rate limits, the DESIGN section that states it and a phrase there
DROPPED_V1_851 = (
    ("a procedure's refused model call is raised into its function", "7",
     "is raised into `fn` as the `RateLimited` itself"),
    ("per task after `model-routing report`'s table too", "10",
     "the text table is followed by one line, `rate_limited_calls by task: <task> <n>, <task> <n>`"),
    ("`.call_pair`, and `.call_delegated` given a `harness`", "7",
     "`.call_pair` gains a last keyword-only parameter `harness_reserves=False`, and `.call_delegated` one after "
     "`harness`"),
    ("whatever the harness sends", "7",
     "one request of each side per pair run at the hold's sizes while a harness may call either side any number of "
     "times at any size"),
    ("a refusal is raised into it", "7", "is raised into the harness as the `RateLimited` itself"),
    ("one it lets out moves the call on as a provider error does, in no `rate_limited_calls`", "7",
     "a call whose last pair tried lets one out raises `AllModelsFailed`, never `RateLimited`"),
    ("one it lets out moves the call on as a provider error does, in no `rate_limited_calls`", "7",
     "counts it in no `rate_limited_calls`"),
)
SECTION_V1_851 = 29_747
ROOM_V1_851 = 253


def _section(number):
    design = DESIGN.read_text(encoding="utf-8")
    return design.split(f"\n## {number}. ", 1)[1].split("\n## ", 1)[0]


def _rate(text):
    [rate] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(RATE_LEAD)]
    return rate


def test_the_rate_paragraph_drops_three_clauses_and_keeps_its_pointer():
    text = README.read_text(encoding="utf-8")
    # v1.852 (row T116) restates the pair sentence, so this reads v1.851's words (tests/test_health_readme_v1_852.py)
    rate, old = _rate(without_v1_852(text)), _rate(without_v1_851(text))
    assert len(old.encode("utf-8")) == 1_882 and len(rate.encode("utf-8")) == 1_546
    assert rate.count(PAIR) == 1 and rate.isascii()
    for clause, _, _ in DROPPED_V1_851:
        assert clause in old and clause not in rate, clause
    # what it keeps: every name of v1.820's lead claims, its 429 sentence, its pointer and Grab's quote
    for words in ("`RateLimiter.from_registry(registry)`", "`batch_share`", "`throttled` and `throttle_moves`",
                  "a refused shadow is shed", "raises `RateLimited` with the call's `.call_id`",
                  "`report(..., rate_limited=True)` counts as `rate_limited_calls`.",
                  "for its `retry_after` seconds, else `close_s`, at most `max_close_s`",
                  "A limit shared by many processes still needs a gateway or the provider's own "
                  "(`DESIGN.md` 4.6, 6, 7, 8.1, 8.3 and 10).",
                  "\"batch usage interfered with the uptime of online services\""):
        assert rate.count(words) == 1, words


def test_each_dropped_clause_is_stated_where_the_pointer_sends_a_reader():
    pointer = "(`DESIGN.md` 4.6, 6, 7, 8.1, 8.3 and 10)"
    assert pointer in _rate(README.read_text(encoding="utf-8"))
    for clause, number, phrase in DROPPED_V1_851:
        assert number in ("7", "10") and f" {number} " in pointer.replace(",", " ").replace(")", " ")
        assert _section(number).count(phrase) >= 1, (clause, phrase)


def test_the_health_paragraph_says_per_executor_and_when_a_trial_goes_back():
    found = paragraphs(README.read_text(encoding="utf-8"), PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(RATE_LEAD)]
    # v1.852 (row T116) puts the give-back clause in parentheses, so this reads v1.851's words
    assert without_v1_852(found[at + 1]) == HEALTH and HEALTH.startswith(HEALTH_LEAD)
    assert found[at + 2].startswith("Judge a challenger route against the current one only on the items ")
    for words in ("after N `ProviderError`s in a row, for that executor alone: ",
                  "then one call at a time takes its trial, given back if no provider call on it follows: "
                  "an answer closes it, an error reopens it."):
        assert HEALTH.count(words) == 1, words
    # v1.850's words stay, the two clauses added in place
    assert "then one trial at a time" not in HEALTH and without_v1_851(HEALTH) == HEALTH_V1_850
    assert len(HEALTH.encode("utf-8")) == 594 and len(HEALTH_V1_850.encode("utf-8")) + 2 == ADDED_V1_850
    assert HEALTH.isascii()


def test_two_executors_keep_their_own_health():
    # review iter-756 should-fix 2: an opening in one executor leaves another on the same router calling the model
    router = _router()
    first, first_provider, first_log, _ = _executor({"f/a": _down, "f/b": _ok}, router=router, open_after_errors=1)
    second, second_provider, second_log, _ = _executor({"f/a": _down, "f/b": _ok}, router=router, open_after_errors=1)
    assert first.call("o", MESSAGES).text == "ok"  # f/a's error opens it in the first executor
    assert first.call("o", MESSAGES).text == "ok"
    assert _called(first_provider) == ["f/a", "f/b", "f/b"]
    assert _health(first_log.records)[-1] == [{"entry": "f/a", "model": "f/a", "until": 60.0}]
    assert second.call("o", MESSAGES).text == "ok"  # the second executor still calls it
    assert _called(second_provider) == ["f/a", "f/b"]
    assert all(moves is None for moves in _health(second_log.records))


def test_the_trial_clause_is_the_one_the_executor_tests_hold():
    # 7 v1.840 and v1.841: a trial goes back when its call answers before it, and a shed shadow's too
    for name in ("test_a_call_that_answers_before_it_reaches_its_trial_gives_the_trial_back",
                 "test_a_loop_gives_back_only_the_trial_it_still_holds",
                 "test_a_shadow_shed_by_the_rate_limiter_gives_back_the_trial_its_read_took",
                 "test_a_shadow_shed_by_its_own_budget_gives_back_the_trial_its_read_took"):
        assert callable(getattr(test_executor_health, name)), name


def test_the_section_has_the_stated_room_and_its_links_resolve():
    text = README.read_text(encoding="utf-8")
    assert GROWN_V1_851 == 594 - 508 + 1_546 - 1_882 == -250
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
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
    assert size(text, PRODUCTION) - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_849 + ADDED_V1_850 + GROWN_V1_851 == SECTION_V1_851
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_851 == ROOM_V1_851 and PRODUCTION_CAP_V1_629 == 30_000
    assert link_problems(text) == []


def test_the_readme_less_v1_851_has_v1_850s_bytes():
    text = README.read_text(encoding="utf-8")
    assert hashlib.sha256(without_v1_851(text).encode("utf-8")).hexdigest() == README_SHA256_V1_850
    assert without_v1_851(without_v1_851(text)) == without_v1_851(text)
    # v1.852 (row T116) restates two of the new strings, so they are counted on v1.851's words
    assert len(SWAPS_V1_851) == 5 and all(without_v1_852(text).count(new) == 1 for _, new in SWAPS_V1_851)


def test_design_5_2_states_v1_851_after_v1_850():
    five_two = DESIGN.read_text(encoding="utf-8").split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    lines = five_two.split("\n")
    [mine] = [line for line in lines if line.startswith("- v1.851 ")]
    at = lines.index(mine)
    assert lines[at - 1].startswith("- v1.850 README health rule (row DOC70, ")
    # v1.852 (row T116): its bullet comes right after this one (tests/test_health_readme_v1_852.py)
    assert lines[at + 1].startswith("- v1.852 README pair sentence and a routed call's trial give-back (row T116, ")
    # v1.853 (row T117): its bullet comes after v1.852's (tests/test_design_5_2_v1_853.py)
    assert lines[at + 2].startswith("- v1.853 v1.852's amended clauses and its test tidy-ups (row T117, ")
    # v1.869 (row DOC72): its bullet comes after v1.853's (tests/test_readme_room_v1_869.py)
    assert lines[at + 3].startswith("- v1.869 README room (row DOC72, ")
    assert lines[at + 5].startswith("- v1.872 README 503 close (row DOC76, ")  # v1.870 (row DOC73): its bullet before
    assert lines[at + 6].startswith("- v1.875 README a limiter of your own (row BUDGET7b, ")  # from v1.875
    assert lines[at + 7].startswith("- v1.885 README outage replay (row DOC77; ")  # from v1.885
    assert lines[at + 8].startswith("- v1.886 README whole-call deadline (row DOC78, ")  # from v1.886
    assert lines[at + 9].startswith("- v1.887 README deadline record under a monitor (row T130, ")  # from v1.887
    assert lines[at + 10].startswith("- v1.888 README deadline runs on (row T131, ")  # from v1.888
    assert lines[at + 11].startswith("- v1.895 README deadline count (row DOC80; ")  # from v1.895
    assert lines[at + 12].startswith("- v1.897 README workflow deadline (row DOC81; ")  # from v1.897
    assert lines[at + 13].startswith("- v1.898 README hand-off deadline (row DOC82; ")  # from v1.898
    assert lines[at + 14].startswith("- v1.902 README pair deadline (row DOC83; ")  # from v1.902
    assert lines[at + 15].startswith("- v1.907 README later-call deadline (row DOC84; ")  # from v1.907
    assert lines[at + 16].startswith("- v1.909 README procedure time left (row DOC89; ")  # from v1.909
    assert lines[at + 17].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")  # from v1.927
    assert lines[at + 18].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 20].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 21].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 22].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 23].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 24].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 25].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 26].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 27].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 28].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 29].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")  # v1.872 (row DOC76), v1.875 (row BUDGET7b) and v1.885 (row DOC77): their bullets before
    assert mine.startswith("- v1.851 README room and the health rule's scope (row T115, review iter-756 should-fix 1 "
                           "and 2; ")
    for words in ("paragraph on rate limits (4.6 v1.820) goes from 1,882 to 1,546 bytes.",
                  "that a procedure's refused model call is raised into its function (7 v1.795)",
                  "after its table (10 v1.815)", "`DROPPED_V1_851` pins each to a phrase there.",
                  "goes from 508 to 594 bytes", "`for that executor alone`",
                  "so other executors and processes share none of it",
                  "given back if no provider call on the model follows",
                  "So the section is 29,747 of its 30,000-byte cap (v1.629), 253 bytes of room, which the README words "
                  "of rows HEALTH2 and BUDGET7 share;",
                  "No package module, README transcript or evidence file changes."):
        assert mine.count(words) == 1, words
    assert mine.endswith(" Tests: tests/test_health_readme_v1_851.py.") and mine.isascii()
    assert len(mine.encode("utf-8")) <= 5_000


def test_the_changelog_holds_v1_851_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_851_and_the_status_line_leads_with_it until v1.852 (row T116), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.853 (row T117), then
    # ..._comes_third_in_the_status_line until v1.854 (row E28f), then ..._comes_fourth_in_the_status_line until
    # v1.855 (row T119), then ..._comes_fifth_in_the_status_line until v1.856 (row T120), whose clause pushed it off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-258]
    assert last.startswith("- v1.851 (2026-12-07): docs and tests (5.2, row T115, review iter-756 should-fix 1 and 2). "
                           "For room, README's paragraph on rate limits drops three clauses that DESIGN 7 and 10 state")
    for words in ("holds for that executor alone", "a call's trial goes back if no provider call on the model follows"):
        assert last.count(words) == 1, words
    assert last.endswith("; no package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.851 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    # from v1.855 (row T119) its clause ended the Status line; from v1.856 (row T120) it has left it, and v1.852's
    # ends it (tests/test_evidence_routerbench_rate_limits.py)
    assert status.startswith("Status: v1.1108, 2026-12-25 (v1.1108, ")
    assert "; v1.851, " not in status and "if no provider call on the model follows (row T115)" not in status
    # from v1.857 (row E29a) v1.852's clause has left the line too, and v1.853's ends it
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
    assert status.count("; v1.") == 4 and status.isascii() and "; v1.847, " not in status
    assert status.endswith(" (row HEALTH3c); earlier versions are in CHANGELOG.md)")  # (row T117) until v1.858 (row E29b),
    # then (row E28f) until v1.859 (row T121), then (row T119) until v1.860 (row T122), then (row T120) until
    # v1.861 (row E29c), then (row E29a) until v1.862 (row DOC71)
    assert re.search(r"\(row CI25\)", status) is None
