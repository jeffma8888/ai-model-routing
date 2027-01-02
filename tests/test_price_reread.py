"""Every bundled row re-read and dated (DESIGN 4.1, 9 and 10 v1.777, row P3, part P3d).

Each row's page (its `source`) was read again on 2026-12-03 and lists the row's prices, tier and context window as
models.json holds them, so each of the twelve rows states `price_as_of` 2026-12-03 and no price, tier, window or batch
rate moves; `version` and `as_of` stay 2026.10.29 and 2026-10-29, the date of a row with none. By hand: 2026-12-03 to
2027-01-28 is 28 + 28 = 56 days, to 2027-03-03 is 28 + 31 + 28 + 3 = 90 days, the default age, so neither day lists a
price, and 2027-03-04 is the 91st day, when all twelve are stale.
"""

import contextlib
import io
import json
from datetime import date
from pathlib import Path

from model_routing import DATA_DIR, Registry
from model_routing.cli import main
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
from test_readme_trim import ADDED_V1_824  # v1.824 (row E28b)
from test_readme_trim import GROWN_V1_832  # v1.832 (row E28d)
from test_readme_trim import ADDED_V1_850  # v1.850 (row DOC70)
from test_readme_trim import GROWN_V1_851  # v1.851 (row T115)
from test_readme_trim import GROWN_V1_852  # v1.852 (row T116)
from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import GROWN_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)
from test_readme_trim import ADDED_V1_889  # v1.889 (row DOC79)
from test_readme_trim import ADDED_V1_897  # v1.897 (row DOC81)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
READ = "2026-12-03"
# (price_in, price_out, context_window, tiers as (above, in, out), batch (in, out) or None): the prices, windows and
# tiers the pages list, and the batch rates a row holds, none on a tiered row (4.1 v1.765, row BATCH1h)
PAGES = {
    "anthropic/claude-opus-5.5": (4, 20, 1_000_000, [], (2, 10)),
    "anthropic/claude-sonnet-5.5": (2, 10, 1_000_000, [], (1, 5)),
    "anthropic/claude-haiku-5.5": (0.1, 0.5, 1_000_000, [(100_000, 0.5, 2.5)], (0.05, 0.25)),  # batch from v1.779
    "anthropic/claude-fable-5.1": (10, 50, 1_000_000, [], (5, 25)),
    "openai/gpt-6.1-sol": (2, 10, 1_050_000, [(272_000, 4, 15)], None),
    "openai/gpt-6-sol": (2, 10, 1_050_000, [(272_000, 4, 15)], None),
    "openai/gpt-6-astra": (10, 50, 1_050_000, [(272_000, 20, 75)], None),
    "openai/gpt-6-luna": (0.1, 0.5, 1_050_000, [(272_000, 0.2, 0.75)], None),
    "openai/gpt-5.6-terra": (2, 12, 1_050_000, [(272_000, 4, 18)], None),
    "openai/gpt-5.6-sol": (5, 30, 1_050_000, [(272_000, 10, 45)], None),
    "openai/gpt-5.6-luna": (0.2, 1.2, 1_050_000, [(272_000, 0.4, 1.8)], None),
    "xai/grok-4.7": (2, 6, 500_000, [(200_000, 4, 12)], (1.6, 4.8)),  # batch from v1.780 (row BATCH1j)
    "anthropic/claude-fable-5.2": (8, 40, 1_000_000, [], (4, 20)),  # the file's last row from v1.781 (row P3f)
    "openai/gpt-6.2-sol": (2, 10, 1_050_000, [(272_000, 4, 15)], None),  # the file's last row from v1.782 (row P3g)
    "openai/gpt-6.2-astra": (8, 40, 1_050_000, [(272_000, 16, 60)], None),  # from v1.783 (row P3h)
    "openai/gpt-6.1-terra": (1, 5, 1_050_000, [(272_000, 2, 7.5)], None),  # the file's last row from v1.783 (row P3h)
}


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def raw():
    return json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))


def test_every_row_states_the_day_its_page_was_read_again():
    data = raw()
    assert (data["version"], data["as_of"]) == ("2026.10.29", "2026-10-29")
    assert [(r["id"], r["price_as_of"]) for r in data["models"]] == [(model_id, READ) for model_id in PAGES]
    assert data["note"].count("read from the vendor pages on a row's price_as_of date, else on the as_of date;") == 1
    assert "on the as_of date;" not in data["note"].replace("else on the as_of date;", "")
    registry = Registry.load(DATA_DIR / "models.json")
    assert {m.price_as_of for m in registry.models} == {READ}


def test_every_row_holds_what_its_page_lists():
    registry = Registry.load(DATA_DIR / "models.json")
    assert [m.id for m in registry.models] == list(PAGES)
    for m in registry.models:
        price_in, price_out, window, tiers, batch = PAGES[m.id]
        assert (m.price_in, m.price_out, m.context_window) == (price_in, price_out, window), m.id
        assert [(t.above_input_tokens, t.price_in, t.price_out) for t in m.price_tiers] == tiers, m.id
        assert (None if m.batch_price_in is None else (m.batch_price_in, m.batch_price_out)) == batch, m.id


def test_no_packaged_price_is_stale_before_the_91st_day():
    registry = Registry.load(DATA_DIR / "models.json")
    for day, age in ((date(2027, 1, 28), 56), (date(2027, 3, 3), 90)):
        assert registry.stale_prices(day, 90) == ()
        assert {m.price_age_days(day) for m in registry.models} == {age}
    assert [m.id for m in registry.stale_prices(date(2027, 3, 4), 90)] == list(PAGES)
    assert registry.expired_prices(date(2027, 3, 4)) == ()


def test_prices_check_lists_none_until_2027_03_04_and_then_all_twelve():
    for day in ("2026-12-03", "2027-01-28", "2027-03-03"):
        assert run(["prices", "--check", "--today", day]) == (
            0, f"registry: the packaged models.json\ntoday:    {day}\nmax_age:  90 days\n\n"
               "no stale, undated or expired price\n", "")
    code, out, err = run(["prices", "--check", "--today", "2027-03-04"])
    assert (code, err) == (3, "")
    rows = out.split("\n\n", 1)[1].splitlines()
    assert rows[0].split() == ["model", "price_as_of", "age_days", "price_valid_until", "flag"]
    assert rows[2] == "anthropic/claude-opus-5.5    2026-12-03   91        -                  stale"
    assert [row.split() for row in rows[2:]] == [[model_id, READ, "91", "-", "stale"] for model_id in PAGES]


def test_readme_dates_every_row_by_its_re_read_day_in_the_same_bytes():
    from test_readme_trim import without_v1_781

    text = without_v1_781((ROOT / "README.md").read_text(encoding="utf-8"))  # v1.781 (row P3f) counts thirteen rows
    swaps = (
        ("the packaged prices, read on 2026-10-29, are stale from 2027-01-28, and the price of `openai/gpt-5.6-sol`, "
         "read on 2026-12-02, which has no end date, from 2027-03-03",
         "the packaged prices, each row read from its own page on 2026-12-03 and none with an end date, are stale from "
         "2027-03-04, their 91st day, and before it none is listed"),
        ("$ model-routing prices --check --today 2026-12-02\n", "$ model-routing prices --check --today 2026-12-03\n"),
        ("(vendor list prices, read on 2026-10-29 and, for `openai/gpt-5.6-sol`, on 2026-12-02):",
         "(vendor list prices, each of the twelve rows read from its vendor page on 2026-12-03):"),
        ("(2026-10-29, and 2026-12-02 for the `openai/gpt-5.6-sol` price)",
         "(all twelve rows, each read from its vendor page on 2026-12-03)"),
    )
    for old, new in swaps:
        assert len(old.encode()) == len(new.encode())
        assert text.count(new) == 1 and old not in text, new
    assert "today:    2026-12-03\nmax_age:  90 days\n\nno stale, undated or expired price\n```" in text
    assert "2026-12-02" not in text.split("## What the public evidence says")[1].split("### Default capability")[0]


def test_design_and_changelog_state_v1_777():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    status = design.splitlines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads
    # v1.777's clause came second from v1.778 (row BATCH1i)
    assert "; v1.777, " not in status and "(row P3d)" not in status  # it left the line at v1.782 (row P3g), the sixth
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")  # v1.776's left it at v1.781 (row P3f)
    four1 = design.split("\n### 4.1 ")[1].split("\n### 4.2 ")[0]
    assert four1.count("\n- v1.777 every packaged row dated (row P3, part P3d; 9 v1.777): amends v1.773's sentence") == 1
    assert "lists none of them before 2027-03-04, their 91st day, and all twelve from then. No code changes." in four1
    nine = design.split("\n## 9. ")[1].split("\n## 10. ")[0]
    lines = [line for line in nine.splitlines() if line.startswith("- v1.777 the bundled rows re-read (row P3, part P3d): ")]
    assert len(lines) == 1
    for phrase in ("read again on 2026-12-03 from its HTML", "a Fable 5.2 row is row P3f, not this version",
                   "so they wait for row BATCH1h", "`maxPromptLength` of 500000",
                   "https://platform.claude.com/docs/en/about-claude/models/overview"):
        assert lines[0].count(phrase) == 1, phrase
    ten = design.split("\n## 10. ")[1].split("\n## 11. ")[0]
    assert ten.count("\n  - v1.777 every packaged row dated (row P3, part P3d; 4.1 and 9 v1.777): ") == 1
    assert "all twelve `stale` at `2026-12-03` and 91 days on 2027-03-04, exit 3" in ten
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    assert changelog[-428].startswith("- v1.777 (2026-12-03): data, docs and tests (4.1, 9, 10, row P3, part P3d). ")


def test_without_v1_777_puts_v1_776_s_readme_back():
    import hashlib

    from test_readme_trim import ADDED_V1_781, ADDED_V1_782, ADDED_V1_783, ADDED_V1_804, ADDED_V1_807, README_SHA256_V1_776, SWAPS_V1_777, without_v1_777
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    old = without_v1_777(text)
    assert hashlib.sha256(old.encode("utf-8")).hexdigest() == README_SHA256_V1_776
    # from v1.781 (row P3f) less the Fable 5.2 rows and the two `thirteen`s, which without_v1_777 takes out first
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.824 (row E28b): ADDED_V1_824, its RouterBench sentence (tests/test_evidence_routerbench_rate_limits.py)
    # v1.832 (row E28d): GROWN_V1_832, its evidence sentence and RouterBench Regenerate line (tests/test_evidence_workflow.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): GROWN_V1_875, its words on a limiter of your own in the rate-limit paragraph and the Limitations line (tests/test_readme_limiter_v1_875.py)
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
    # v1.889 (row DOC79): ADDED_V1_889, its bullet on the adapter's redaction (tests/test_readme_redaction_v1_889.py)
    # v1.897 (row DOC81): ADDED_V1_897, its paragraph on the run's deadline (tests/test_readme_workflow_deadline_v1_897.py)
    # v1.919 (row DOC91): ADDED_V1_919, its `--panel-oracle-k` bullet in the evaluate subsection (tests/test_readme_panel_bound_v1_919.py)
    # v1.922 (row ENSEMBLE4c): GROWN_V1_922, the `--panel-oracle-k` bullet's LLMRouterBench words (tests/test_readme_panel_bound_v1_922.py)
    assert len(old.encode("utf-8")) == len(text.encode("utf-8")) - ADDED_V1_781 - ADDED_V1_782 - ADDED_V1_783 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - GROWN_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - ADDED_V1_1077 - ADDED_V1_980 - ADDED_V1_919 - GROWN_V1_922 - ADDED_V1_889 - ADDED_V1_897 - ADDED_V1_807 - ADDED_V1_824 - GROWN_V1_832 and len(SWAPS_V1_777) == 4
