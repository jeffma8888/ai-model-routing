"""DESIGN 5.2 v1.731 (row PRICE1d): README `## Running it in production` ends with one sentence on
`model-routing prices --check` (10 v1.730) and its transcript on the packaged prices, right after the paragraph on
following delegation advice (v1.690); from 5.2 v1.733 (row PRICE1e) the sentence names the price end dates 10 v1.733
reads and the transcript runs on 2026-11-21, the last day the packaged prices list none; from 5.2 v1.773 (row P2c3)
the sentence's last clause names the day the `openai/gpt-5.6-sol` price was read, 2026-12-02, and the transcript
runs on that day, both at their bytes. Each claim of the sentence is checked on the command line beside the words that
state it, with tests/test_prices_check.py's fiction files: `old.json` dates v/a by its file's `as_of`, 2026-10-01,
91 days before 2026-12-31; v/b states its own `price_as_of`, 2026-11-25, 36 days before; v/c states no date; and
`current.json` lowers v/b's price, so t1's `cost_effective` primary moves from v/a to v/b.
"""

import re
from datetime import date
from pathlib import Path

from test_prices_check import DAY, files, routes, run  # noqa: F401  (files is a fixture)
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, cap_problems, paragraphs, size
from test_prices_check import current_registry, listed, old_registry, write
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035  # v1.898 (row DOC82)
from test_readme_trim import (GROWN_V1_773, PRICES_CLAUSE_V1_733, PRICES_CLAUSE_V1_773, PRICES_COMMAND_V1_773,
                              PRICES_COMMAND_V1_777, SWAPS_V1_777, without_v1_773, without_v1_950)  # _v1_950: v1.950 (row DOC103)
from test_readme_trim import (ADDED_V1_762, ADDED_V1_771, ADDED_V1_731, ADDED_V1_804, FOLLOW_LEAD, GROWN_V1_733, PRICES_BLOCK_GROWN_V1_733, PRICES_BLOCK_V1_731,
                              PRICES_BYTES_V1_731, PRICES_COMMAND_V1_733, PRICES_GROWN_V1_733, PRICES_LEAD_V1_731,
                              SECTION_V1_727, ends_with_the_prices_check, subsection, without_later)

from model_routing import DATA_DIR, Registry
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
from test_readme_trim import ADDED_V1_850  # v1.850 (row DOC70)
from test_readme_trim import GROWN_V1_851  # v1.851 (row T115)
from test_readme_trim import GROWN_V1_852  # v1.852 (row T116)
from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import ADDED_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)

ROOT = Path(__file__).resolve().parents[1]
BLOCK = re.compile(r"```text\n(\$ model-routing [^\n]*\n.*?)```", re.S)
# review iter-598 should-fix 1 and 2: the sentence names `--registry PATH`, so a job checks its own file, and says
# from which day the packaged prices are listed, so it makes no claim the clock ends; v1.733 (row PRICE1e): it names
# the end dates the command reads and from which day the packaged price that ends is listed; v1.773 (row P2c3): the
# day that model's price was read, which has no end date, and the day it is stale, in the same bytes
SENTENCE = (
    "A scheduled job can check the prices themselves: `model-routing prices --check --registry PATH` lists, at "
    "`--today DAY` or the clock, each row of that `models.json`, the packaged one by default, whose `price_as_of`, "
    "else the file's `as_of`, is more than `--max-age-days` (default 90) days old, that has no date, or whose "
    "`price_valid_until` has passed, and with `--current PATH` each task whose `select` primary differs at that "
    "file's prices, exiting 3 when it lists any and 0 otherwise; at the default age the packaged prices, each row read "
    "from its own page on 2026-12-03 and none with an end date, are stale from 2027-03-04, their 91st day, and before "
    "it none is listed (`DESIGN.md` 4.1 and 10):")  # v1.777 (row P3d, SWAPS_V1_777): v1.773's clause in its bytes
TRANSCRIPT = (PRICES_COMMAND_V1_777 + "\n"  # _V1_733 and 2026-11-21 until v1.773, _V1_773 and 2026-12-02 until v1.777
              "registry: the packaged models.json\n"
              "today:    2026-12-03\n"
              "max_age:  90 days\n"
              "\n"
              "no stale, undated or expired price\n")
SECTION_V1_731, WITHOUT_LATER_V1_731 = 26_579, 18_281
SECTION_V1_733, WITHOUT_LATER_V1_733 = 26_724, 18_426


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


# --- the sentence and its place ------------------------------------------------------------------

def test_the_sentence_is_in_the_section_once_at_its_bytes():
    text = read("README.md")
    found = paragraphs(text, PRODUCTION)
    assert text.count(SENTENCE) == 1 and found.count(SENTENCE) == 1 and SENTENCE.startswith(PRICES_LEAD_V1_731)
    assert len(SENTENCE.encode("utf-8")) == PRICES_BYTES_V1_731 + PRICES_GROWN_V1_733 == 562 + 136 == 698
    assert SENTENCE.isascii() and "\u2014" not in SENTENCE and "\u2013" not in SENTENCE and "v1." not in SENTENCE
    # one sentence: no full stop before its closing colon
    assert SENTENCE.endswith(":") and ". " not in SENTENCE and SENTENCE.count(";") == 1


def test_the_transcript_follows_it_and_ends_the_section():
    text = read("README.md")
    found = paragraphs(text, PRODUCTION)
    assert ends_with_the_prices_check(found)
    at = found.index(SENTENCE)
    assert found[at - 1].startswith(FOLLOW_LEAD)
    block = "```text\n" + TRANSCRIPT + "```"
    assert "\n\n".join(found[at + 1:]) == block
    assert len(block.encode("utf-8")) == PRICES_BLOCK_V1_731 + PRICES_BLOCK_GROWN_V1_733 == 162 + 9 == 171
    assert text.count("\n\n" + SENTENCE + "\n\n" + block + "\n\n## Route each step of a workflow\n") == 1
    # the README's thirteenth of fifteen transcripts, before the two of the workflow section; from v1.752 (row
    # DOC59b) of sixteen, before the three of the workflow section, and from v1.758 (row DEMO2) of seventeen
    every = BLOCK.findall(text)
    assert len(every) == 17 and every[12] == TRANSCRIPT and every.count(TRANSCRIPT) == 1


def test_the_transcript_is_a_fresh_run_that_exits_0_whatever_the_clock_says():
    argv = PRICES_COMMAND_V1_777.split()[2:]  # _V1_733 until v1.773 (row P2c3), _V1_773 until v1.777 (row P3d)
    want = TRANSCRIPT.split("\n", 1)[1]
    # DESIGN 12.5 v1.5: every README transcript exits 0; `--today` holds the day, so no clock moves its bytes
    for clock in (None, date(2026, 11, 29), date(2027, 1, 28), date(2030, 1, 1)):
        assert run(argv, today=clock) == (0, want, "")
    # the same command on a day 91 days after the packaged date would list every model and exit 3, and from v1.733
    # (row PRICE1e) on 2026-11-29, as on any day after 2026-11-21, the price that ended that day; from v1.773 (row
    # P2c3) no packaged price ends, so 2026-11-22 and 2026-11-29 list none, and from 2027-03-03 the eleven rows read on
    # 2026-10-29 and the one read on 2026-12-02 were all stale; from v1.777 (row P3d) every row is read on 2026-12-03,
    # so 2027-01-28 and 2027-03-03 list none and 2027-03-04, the 91st day, all twelve
    for day in ("2027-03-04",):
        code, out, _ = run(["prices", "--check", "--today", day])
        assert code == 3 and "no stale, undated or expired price" not in out, day
    for day in ("2026-11-22", "2026-11-29", "2027-01-27", "2027-01-28", "2027-03-03"):
        assert run(["prices", "--check", "--today", day])[0] == 0, day


def test_the_section_takes_the_two_and_stays_under_its_cap():
    text = read("README.md")
    block = "```text\n" + TRANSCRIPT + "```"
    before = text.replace("\n\n" + SENTENCE + "\n\n" + block, "", 1)
    assert before != text
    assert ADDED_V1_731 == 562 + 2 + 162 + 2 == 728 and GROWN_V1_733 == 136 + 9 == 145
    assert size(text, PRODUCTION) - size(before, PRODUCTION) == ADDED_V1_731 + GROWN_V1_733 == 873
    # from v1.762 (row DEL3a) the section holds the paragraph on the depth cap too, which the pins take out
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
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
    assert size(before, PRODUCTION) - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_727 == 25_851
    assert SECTION_V1_731 == SECTION_V1_727 + ADDED_V1_731
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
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
    assert size(text, PRODUCTION) - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_733 == SECTION_V1_731 + GROWN_V1_733 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_733 == 3_276 and cap_problems(text, PRODUCTION_CAP, PRODUCTION) == []
    # review iter-598 nit 3: the section less LATER, which 5.2 v1.731 and v1.733 state, by `without_later`
    assert WITHOUT_LATER_V1_731 + GROWN_V1_733 == WITHOUT_LATER_V1_733
    assert (size(without_later(text), PRODUCTION) == WITHOUT_LATER_V1_733
            == size(without_later(before), PRODUCTION) + ADDED_V1_731 + GROWN_V1_733)


# --- each claim on the command line --------------------------------------------------------------

def test_it_reads_the_registry_option_else_the_packaged_file(files):
    # "`model-routing prices --check --registry PATH` lists ... each row of that `models.json`, the packaged one by
    # default" (review iter-598 should-fix 1)
    code, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY])
    assert out.startswith(f"registry: {files['old']}\n") and code == 3 and "v/a " in out
    packaged = str(DATA_DIR / "models.json")
    code, out, _ = run(["prices", "--check", "--today", "2026-11-21"])
    named = run(["prices", "--check", "--registry", packaged, "--today", "2026-11-21"])
    assert out.startswith("registry: the packaged models.json\n") and code == 0
    assert named == (0, out.replace("the packaged models.json", packaged, 1), "")


def test_it_reads_the_day_from_today_or_the_clock(files):
    # "lists, at `--today DAY` or the clock"
    code, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY], today=date(2026, 1, 1))
    assert "today:    2026-12-31\n" in out and code == 3
    code, out, _ = run(["prices", "--check", "--registry", files["old"]], today=date(2026, 10, 2))
    assert "today:    2026-10-02\n" in out


def test_a_row_takes_its_own_date_else_the_files_and_more_than_the_age_is_stale(files):
    # "each `models.json` row whose `price_as_of`, else the file's `as_of`, is more than `--max-age-days`
    # (default 90) days old, or that has no date"
    code, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY])
    assert code == 3 and "max_age:  90 days\n" in out
    rows = out.split("\n\n", 1)[1].splitlines()
    assert rows[2:] == ["v/a    2026-10-01   91        -                  stale",
                        "v/c    -            -         -                  undated"]
    # v/b's own date, 36 days old, is listed only once the age is under 36
    _, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY, "--max-age-days", "35"])
    assert "v/b    2026-11-25   36        -                  stale" in out
    _, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY, "--max-age-days", "36"])
    assert "v/b" not in listed(out)
    # more than the age, not as old as it: v/a at 91 days is not stale at an age of 91
    _, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY, "--max-age-days", "91"])
    assert "v/a" not in listed(out) and "v/c" in listed(out)


def test_a_registry_path_holding_the_model_ids_lists_the_same_rows(tmp_path):
    # row T67: the `registry:` line holds `v/a` and `v/b` here, which the table lists by the age alone
    path = tmp_path / "v" / "a" / "v" / "b" / "old.json"
    path.parent.mkdir(parents=True)
    write(path, old_registry())
    for age, ids in (("35", ["v/a", "v/b", "v/c"]), ("36", ["v/a", "v/c"]), ("91", ["v/c"])):
        code, out, _ = run(["prices", "--check", "--registry", str(path), "--today", DAY, "--max-age-days", age])
        assert code == 3 and out.startswith(f"registry: {path}\n") and "v/a" in out and "v/b" in out
        assert listed(out) == ids, age


def test_or_whose_price_valid_until_has_passed(files):
    # "or whose `price_valid_until` has passed" (v1.733, row PRICE1e): the day after its end date, not on it
    path = files["dir"] / "ended.json"
    write(path, {"version": "t", "as_of": "2026-12-30", "currency": "USD",
                 "models": [{"id": "v/a", "family": "v", "price_in": 1.0, "price_out": 4.0, "context_window": 100_000,
                             "price_valid_until": "2026-12-30"}]})
    assert Registry.load(path).expired_prices(date(2026, 12, 31))[0].id == "v/a"
    code, out, _ = run(["prices", "--check", "--registry", str(path), "--today", DAY])
    assert code == 3 and out.endswith("v/a    2026-12-30   1         2026-12-30         expired\n")
    assert run(["prices", "--check", "--registry", str(path), "--today", "2026-12-30"])[0] == 0


def test_with_current_it_lists_each_task_whose_primary_differs(files):
    # "and with `--current PATH` each task whose `select` primary differs at that file's prices" (`FILE` until v1.950)
    code, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY] + routes(files))
    table = out.rsplit("\n\n", 1)[1].splitlines()
    assert code == 3 and table[0].split() == ["task", "primary", "current_primary"]
    assert [line.split() for line in table[2:]] == [["t1", "v/a", "v/b"]]


def test_it_exits_3_when_it_lists_any_and_0_otherwise(files):
    # "exiting 3 when it lists any and 0 otherwise"
    assert run(["prices", "--check", "--registry", files["old"], "--today", DAY])[0] == 3
    assert run(["prices", "--check", "--registry", files["current"], "--today", DAY])[0] == 0
    same = routes(files, current=files["current"])
    assert run(["prices", "--check", "--registry", files["current"], "--today", DAY] + same)[0] == 0
    # review iter-598 nit 2: a listed task alone exits 3, on a fresh, fully dated registry (as row T49's test)
    fresh = write(files["dir"] / "fresh.json", current_registry(b_in=2.0, b_out=8.0))
    code, out, _ = run(["prices", "--check", "--registry", fresh, "--today", DAY] + routes(files))
    assert code == 3 and "no stale, undated or expired price\n" in out and out.endswith("t1    v/a      v/b\n")


def test_the_packaged_prices_were_each_read_on_2026_12_03():
    # "the packaged prices, each row read from its own page on 2026-12-03": until v1.773 every packaged model took the
    # file's `as_of`, 2026-10-29, and until v1.777 every one but `openai/gpt-5.6-sol`, whose row stated 2026-12-02;
    # from v1.777 (row P3d, 9 v1.777) every row states its own `price_as_of`, the day its page was read again
    registry = Registry.load(DATA_DIR / "models.json")
    # from v1.781 (row P3f) thirteen rows, the Fable 5.2 row read on 2026-12-03 too, and from v1.782 (row P3g)
    # fourteen, the GPT-6.2 Sol row read that day as well, and from v1.783 (row P3h) sixteen, its two rows too
    assert {m.price_as_of for m in registry.models} == {"2026-12-03"} and len(registry.models) == 16
    assert '"as_of": "2026-10-29"' in (DATA_DIR / "models.json").read_text(encoding="utf-8")
    assert (DATA_DIR / "models.json").read_text(encoding="utf-8").count('"price_as_of": "2026-12-03"') == 16
    # "and none with an end date": no packaged row states `price_valid_until`, so none is `expired` on any day
    assert not any(m.price_valid_until for m in registry.models) and registry.expired_prices(date(2100, 1, 1)) == ()


def test_the_packaged_prices_are_stale_from_2027_03_04_and_none_before():
    # "are stale from 2027-03-04, their 91st day, and before it none is listed" (v1.777, row P3d), where v1.773's
    # clause said the prices read on 2026-10-29 are stale from 2027-01-28 and that model's from 2027-03-03
    assert (date(2027, 3, 4) - date(2026, 12, 3)).days == 91
    for day in ("2026-12-03", "2027-01-28", "2027-03-03"):
        code, out, err = run(["prices", "--check", "--today", day])
        assert (code, err) == (0, "") and out.endswith("\n\nno stale, undated or expired price\n"), day
    code, out, _ = run(["prices", "--check", "--today", "2027-03-04"])
    rows = out.split("\n\n", 1)[1].splitlines()[2:]
    registry = Registry.load(DATA_DIR / "models.json")
    assert code == 3 and [row.split()[0] for row in rows] == [m.id for m in registry.models]
    assert all(row.split()[1:] == ["2026-12-03", "91", "-", "stale"] for row in rows)
    # the clause keeps v1.773's 165 bytes (SWAPS_V1_777), so the sentence keeps its 698
    old, new = SWAPS_V1_777[0]
    assert len(old.encode("utf-8")) == len(new.encode("utf-8")) and new in SENTENCE


def test_the_pointer_names_the_subsections_that_state_it():
    # "(`DESIGN.md` 4.1 and 10)"
    design = read("DESIGN.md")
    four1 = subsection(design, "### 4.1 ")
    ten = design[design.index("\n## 10. "):design.index("\n## 11. ")]
    assert four1.count("\n- v1.716 price dates (row PRICE1a): ") == 1
    assert ten.count("\n- v1.730 `prices --check [--registry PATH] [--max-age-days N] [--today DAY] [--current PATH ") == 1


# --- the spec ------------------------------------------------------------------------------------

def test_design_states_v1_731_in_5_2_and_10_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    lines = five2.splitlines()
    [mine] = [line for line in lines if line.startswith("- v1.731 README price check (row PRICE1d, ")]
    assert lines[lines.index(mine) - 1].startswith("- v1.728 README workflow section's room (row DOC55a, ")
    for kept in ("`## Running it in production` ends with one sentence on `model-routing prices --check` and its "
                 "transcript, right after the paragraph on following delegation advice (v1.690)",
                 "`model-routing prices --check --today 2026-11-29` on the packaged registry, which lists no model, 31 "
                 "days being under 90, and exits 0, as 12.5 v1.5 requires of every README transcript",
                 "the packaged one without `--registry`, so a job names its own file (review iter-598 should-fix 1)",
                 "are listed from 2027-01-28, their 91st day, so no clause says they pass for good (review iter-598 "
                 "should-fix 2)",
                 "so the README holds fifteen, the new one thirteenth",
                 "The sentence is 562 bytes and the transcript 162, so with their blank lines they add 728 bytes "
                 "(tests/test_readme_trim.py `ADDED_V1_731`) and the section is 26,579 bytes by the 12.8 measure, "
                 "3,421 under v1.629's 30,000-byte cap, which stays",
                 "the section less `LATER` is 18,281 by `without_later`",
                 "so the two are no `LATER` entry, as v1.725's were not",
                 "(review iter-597 nit 1)",
                 "No package module, evidence file or other README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert len(mine.encode("utf-8")) <= 6_000 and mine.isascii()
    ten = design[design.index("\n## 10. "):design.index("\n## 11. ")].splitlines()
    [tests] = [line for line in ten if line.startswith("  - Tests (tests/test_prices_check.py): ")]
    assert tests.count("; and, stated at v1.731 (row T49, review iter-597 nit 1), a route change alone exiting 3 at a "
                       "fresh, fully dated registry with `no stale or undated price` and the task's row, a task no model "
                       "clears at the registry listed as `none` and then the model the current file adds, and a "
                       "`--stats` or `--priors` file of bad JSON exiting 2 with nothing on stdout.") == 1
    [later] = [line for line in ten if line.startswith("  - Not in this version: `--json`; ")]
    assert later.count("README's sentence and transcript, which v1.731 adds (5.2, row PRICE1d); ") == 1
    for line in (tests, later):
        assert len(line.encode("utf-8")) <= 6_000 and line.isascii()
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    # v1.732 (row CHAIN2) added the next line and led the Status line; tests/test_call_workflow.py pins both
    [entry] = [line for line in changelog
               if line.startswith("- v1.731 (2026-11-29): docs and tests (5.2, 10, row PRICE1d, review iter-597 nit 1). ")]
    assert entry.count("728 bytes with their blank lines, so the section is 26,579 bytes, 3,421 under its "
                               "30,000-byte cap") == 1
    assert len(entry.encode("utf-8")) <= 600 and entry.isascii()
    status = design.splitlines()[2]
    # from v1.736 (row CHAIN2d) the Status line held v1.736 to v1.732, so v1.731's clause is in CHANGELOG.md alone
    assert "; v1.731, " not in status and "(row PRICE1d)" not in status
    assert "(row CHAIN1i)" not in status and status.endswith("; earlier versions are in CHANGELOG.md)")
    # review iter-598 nit 4: five clauses, v1.731 to v1.727, so v1.726's left; from v1.732 (row CHAIN2) v1.732
    # to v1.728, so v1.727's left too; from v1.733 (row PRICE1e) v1.733 to v1.729, so v1.728's left too; from
    # v1.734 (row CHAIN2a) v1.734 to v1.730, so v1.729's left too; from v1.735 (row CHAIN2c) v1.735 to v1.731, so
    # v1.730's left too; from v1.736 (row CHAIN2d) v1.736 to v1.732, so v1.731's left too; from v1.737 (row
    # CHAIN2b) v1.737 to v1.733, so v1.732's left too; from v1.738 (row DOC57) v1.738 to v1.734, so v1.733's left
    # too; from v1.739 (row CHAIN3a) v1.739 to v1.735, so v1.734's left too; from v1.740 (row CHAIN3b) v1.740
    # to v1.736, so v1.735's left too; from v1.741 (row CHAIN3c) v1.741 to v1.737, so v1.736's left too; from v1.742 (row CHAIN5)
    # v1.742 to v1.738, so v1.737's left too
    clauses = re.findall(r"(?:\(|; )(v1\.\d+), ", status)
    # until v1.750: v1.749 (row CHAIN6c) to v1.745; v1.750 (row DEMO1) to v1.746 until v1.751; from v1.751 (row DOC59a) v1.751 to v1.747; from v1.752 (row DOC59b) v1.752 to v1.748, from v1.753 (row DOC60) v1.753 to v1.749, from v1.754 (row DOC61) v1.754 to v1.750, from v1.755 (row CHAIN7) v1.755 to v1.751 and from v1.756 (row GATE2) v1.756 to v1.752 until v1.757
    assert clauses == ["v1.1059", "v1.1058", "v1.1057", "v1.1056", "v1.1055"]


def test_design_states_v1_733_in_5_2_and_the_section_bytes():
    design = read("DESIGN.md")
    lines = subsection(design, "### 5.2 ").splitlines()
    [mine] = [line for line in lines if line.startswith("- v1.733 README price end dates (row PRICE1e; 10 v1.733): ")]
    assert lines[lines.index(mine) - 1].startswith("- v1.731 README price check (row PRICE1d, ")
    for kept in ("names the check v1.733 adds, a row whose `price_valid_until` has passed, after `that has no date`, "
                 "where it said `or that has no date`",
                 "says they are stale from 2027-01-28 and that the price of that model is listed from 2026-11-22, so "
                 "no clause ends with the clock",
                 "Its transcript moves from `--today 2026-11-29`, where the command now lists that model and exits 3, "
                 "to `--today 2026-11-21`, the last day the packaged prices list none",
                 "as 12.5 v1.5 requires of every README transcript",
                 "its last line is v1.733's `no stale, undated or expired price`; it stays the thirteenth of fifteen",
                 "The sentence grows from 562 to 698 bytes and the transcript from 162 to 171, so the section grows by "
                 "145 bytes (tests/test_readme_trim.py `GROWN_V1_733`) to 26,724 by the 12.8 measure, 3,276 under "
                 "v1.629's 30,000-byte cap, which stays, and the section less `LATER` to 18,426 by `without_later`",
                 "No evidence file or other README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert len(mine.encode("utf-8")) <= 6_000 and mine.isascii()
    assert SECTION_V1_733 == 26_724 and PRODUCTION_CAP_V1_629 - SECTION_V1_733 == 3_276 and WITHOUT_LATER_V1_733 == 18_426


def test_design_states_v1_773_in_5_2_and_the_section_keeps_its_bytes():
    # 5.2 v1.773 (row P2c3): the clause and the transcript's day restated in the same bytes, so the sentence keeps its
    # 698, the block its 171 and the section its bytes
    design = read("DESIGN.md")
    lines = subsection(design, "### 5.2 ").splitlines()
    [mine] = [line for line in lines if line.startswith("- v1.773 README refreshed price (row P2c, part P2c3; 9 v1.773, "
                                                        "10 v1.773): ")]
    assert lines[lines.index(mine) - 1].startswith("- v1.771 README batchable task (row BATCH1g, ")
    for kept in ("v1.733's last clause of the sentence on `model-routing prices --check`, which said that model's "
                 "price, stated valid through 2026-11-21, is listed from 2026-11-22, says its price, read on "
                 "2026-12-02, which has no end date, is stale from 2027-03-03, its 91st day",
                 "the clause is restated in the same 123 bytes, so the sentence keeps its 698",
                 "Its transcript moves from `--today 2026-11-21` to `--today 2026-12-02`, the day the row was read, "
                 "the same length, so the block keeps its 171 bytes",
                 "the packaged prices being 34 and 0 days old with no end date",
                 "so the production section keeps its bytes",
                 "So the README shrinks by 163 bytes, and tests/test_readme_trim.py `without_v1_773` puts v1.772's "
                 "bytes back",
                 "No evidence file or other README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert len(mine.encode("utf-8")) <= 6_000 and mine.isascii()
    assert len(PRICES_CLAUSE_V1_773.encode("utf-8")) == len(PRICES_CLAUSE_V1_733.encode("utf-8")) and GROWN_V1_773 == 0
    # from v1.777 (row P3d) the clause is restated in its bytes once more (SWAPS_V1_777), so v1.773's is in v1.776's
    v1_776 = SENTENCE.replace(SWAPS_V1_777[0][1], SWAPS_V1_777[0][0])
    assert v1_776.count(PRICES_CLAUSE_V1_773) == 1 and len(SENTENCE.encode("utf-8")) == len(v1_776.encode("utf-8")) == 698
    text = read("README.md")
    old = without_v1_773(text)
    # from v1.950 (row DOC103) with v1.949's `FILE`, since without_v1_773 reads through without_v1_950
    assert old.count(without_v1_950(v1_776.replace(PRICES_CLAUSE_V1_773, PRICES_CLAUSE_V1_733))) == 1  # SENTENCE until v1.777
    # from v1.804 (row BUDGET2d2) without_v1_773 takes out v1.804's paragraph on rate limits too, LATER's last entry,
    # which without_later asks for, so the section less LATER is held to its pin rather than to v1.772's
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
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
    assert size(text, PRODUCTION) == size(old, PRODUCTION) + ADDED_V1_804 + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + ADDED_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035
    assert size(without_later(text), PRODUCTION) == WITHOUT_LATER_V1_733 == 18_426
    # the clause's two days: 2026-12-02 is 34 days after 2026-10-29, and each day it names is the 91st of its price
    assert (date(2026, 12, 2) - date(2026, 10, 29)).days == 34
    assert (date(2027, 3, 3) - date(2026, 12, 2)).days == (date(2027, 1, 28) - date(2026, 10, 29)).days == 91
