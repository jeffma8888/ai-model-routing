"""DESIGN 9 v1.773 (row P2c3, the last part of row P2c): the bundled `openai/gpt-5.6-sol` row at its page's price.

The row's page (its `source`), read on 2026-12-02 from its HTML, lists 5 and 30 USD per 1M input and output tokens and
states no end date, where the row held a promotional 4 and 20 stated through at least 2026-11-21. The row now holds
`price_in` 5, `price_out` 30 and `price_as_of` 2026-12-02 and drops `price_valid_until` and its dated `notes`; it gains
no cache price (row PRICE2 tiers it, and 4.1 v1.587 refuses a cache price beside a tier), and the file's `version` and
`as_of` stay. Every other row keeps its bytes against tests/pinned_models.json, the packaged file before v1.773.
"""

import hashlib
import json
from datetime import date
from pathlib import Path

from pinned_registry import PINNED_MODELS
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
from test_readme_trim import ADDED_V1_824  # v1.824 (row E28b)
from test_readme_trim import GROWN_V1_832  # v1.832 (row E28d)
from test_readme_trim import CUT_V1_773, ADDED_V1_774, ADDED_V1_776, ADDED_V1_781, ADDED_V1_782, ADDED_V1_783, ADDED_V1_804, ADDED_V1_807, README_SHA256_V1_772, without_v1_773

from model_routing import DATA_DIR, Registry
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
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MODELS = DATA_DIR / "models.json"
PAGE = "https://platform.openai.com/docs/models/gpt-5.6-sol"
ROW = {"id": "openai/gpt-5.6-sol", "family": "openai", "price_in": 5, "price_out": 30, "context_window": 1050000,
       "source": PAGE, "price_as_of": "2026-12-02"}
# from v1.774 (row PRICE2a, 9 v1.774) the row also carries its page's 272K tier and gpt-6-astra's notes
TIER_NOTES = "prompts over 272K input tokens are billed at 2x input and 1.5x output"
ROW_V1_774 = {"id": "openai/gpt-5.6-sol", "family": "openai", "price_in": 5, "price_out": 30, "context_window": 1050000,
              "price_tiers": [{"above_input_tokens": 272000, "price_in": 10, "price_out": 45}], "source": PAGE,
              "price_as_of": "2026-12-02", "notes": TIER_NOTES}
TIERED_V1_774 = ("openai/gpt-6-sol", "openai/gpt-5.6-terra", "openai/gpt-5.6-luna")  # its three other rows
TIERED_V1_776 = ("openai/gpt-6.1-sol", "openai/gpt-6-luna")  # the registry pair's two rows (row PRICE2b)


def raw(path):
    return json.loads(path.read_text(encoding="utf-8"))


def design():
    return DESIGN.read_text(encoding="utf-8")


def subsection(text, heading, end):
    return text[text.index(heading):text.index(end)]


# --- the data ------------------------------------------------------------------------------------------------------

def test_the_row_holds_its_pages_price_read_again_on_2026_12_03():  # `..._read_on_2026_12_02` until v1.777
    [row] = [r for r in raw(MODELS)["models"] if r["id"] == "openai/gpt-5.6-sol"]
    # from v1.777 (row P3d, 9 v1.777) its page, read again on 2026-12-03, lists the same prices, so only its date moves
    assert row == dict(ROW_V1_774, price_as_of="2026-12-03") and list(row) == list(ROW_V1_774)  # ROW until v1.774
    assert {k: v for k, v in row.items() if k not in ("price_tiers", "notes")} == dict(ROW, price_as_of="2026-12-03")
    model = Registry.load(MODELS).get("openai/gpt-5.6-sol")
    assert (model.price_in, model.price_out, model.price_as_of, model.price_valid_until) == (5.0, 30.0, "2026-12-03", None)
    assert (model.price_cached_in, model.price_cache_write) == (None, None)
    assert [(t.above_input_tokens, t.price_in, t.price_out) for t in model.price_tiers] == [(272_000, 10, 45)]
    assert model.cost(3_000, 150) == (3_000 * 5 + 150 * 30) / 1_000_000 == 0.0195
    assert model.price_age_days(date(2027, 3, 3)) == 90 and model.price_age_days(date(2027, 3, 4)) == 91  # v1.777


CACHE_V1_807 = {model_id: dict(zip(("price_cached_in", "price_cache_write", "batch_price_cached_in",
                                    "batch_price_cache_write"), prices))
                for model_id, prices in {"anthropic/claude-opus-5.5": (0.2, 5, 0.1, 2.5),
                                         "anthropic/claude-sonnet-5.5": (0.1, 2.5, 0.05, 1.25),
                                         "anthropic/claude-fable-5.1": (0.25, 12.5, 0.125, 6.25)}.items()}


def test_the_file_keeps_its_version_and_as_of_and_every_other_row_but_its_date():  # and note, until v1.777
    now, before = raw(MODELS), raw(PINNED_MODELS)
    # from v1.777 (row P3d) the note dates a row by its `price_as_of`, and every row states one
    assert {k: v for k, v in now.items() if k not in ("models", "note")} == {
        k: v for k, v in before.items() if k not in ("models", "note")}
    assert now["note"] == before["note"].replace("on the as_of date;", "on a row's price_as_of date, else on the as_of date;").replace(
        "read on 2026-12-02. ", "read on 2026-12-02 (anthropic/claude-fable-5.2's on 2026-12-03, and xai/grok-4.7's "
        "and its tier's on 2026-12-03, from the batch "
        "multiplier its page embeds); a tier's batch_price_in and batch_price_out are the batch rates its "
        "page lists for that tier, read on 2026-12-03. ").replace(  # from v1.779 (row BATCH1h), grok's from v1.780
        "for that tier, read on 2026-12-03. ", "for that tier, read on 2026-12-03; a row's price_cached_in and "
        "price_cache_write are the cache hit and 5-minute cache write prices its page lists, and its "
        "batch_price_cached_in and batch_price_cache_write half of each, the page's Batch API discount, which it "
        "says its caching multipliers stack with, read on 2026-12-04. ")  # from v1.807 (row CACHE6b)
    # and fable-5.2's from v1.781 (row P3f), which appends that row, so every row before it is the pinned copy's;
    # v1.782 (row P3g) appends `openai/gpt-6.2-sol` after it and leaves the note as it was, and so does v1.783 (row
    # P3h) with `openai/gpt-6.2-astra` and `openai/gpt-6.1-terra`
    assert [r["id"] for r in now["models"][-4:]] == ["anthropic/claude-fable-5.2", "openai/gpt-6.2-sol",
                                                    "openai/gpt-6.2-astra", "openai/gpt-6.1-terra"]
    now["models"] = [{k: v for k, v in r.items() if k != "price_as_of"} for r in now["models"][:-4]]
    assert (now["version"], now["as_of"]) == ("2026.10.29", "2026-10-29")
    assert [r["id"] for r in now["models"]] == [r["id"] for r in before["models"]]
    for new, old in zip(now["models"], before["models"]):
        if new["id"] in TIERED_V1_774 + TIERED_V1_776:  # from v1.774 (row PRICE2a) and v1.776 (PRICE2b) with a tier and notes
            assert {k: v for k, v in new.items() if k not in ("price_tiers", "notes")} == old, new["id"]
        elif new["id"] in ("anthropic/claude-haiku-5.5", "xai/grok-4.7"):  # batch rates on base and tier, Haiku 5.5's
            plain = {k: v for k, v in new.items() if not k.startswith("batch_")}  # from v1.779, grok's from v1.780
            plain["price_tiers"] = [{k: v for k, v in t.items() if not k.startswith("batch_")} for t in new["price_tiers"]]
            assert plain == old != new
            assert old["price_tiers"] == {"anthropic/claude-haiku-5.5": [{"above_input_tokens": 100000, "price_in": 0.5,
                                                                          "price_out": 2.5}],
                                          "xai/grok-4.7": [{"above_input_tokens": 200000, "price_in": 4,
                                                            "price_out": 12}]}[new["id"]]
        elif new["id"] in CACHE_V1_807:  # from v1.807 (row CACHE6b) four cache keys after batch_price_out
            assert {k: v for k, v in new.items() if k not in CACHE_V1_807[new["id"]]} == old != new, new["id"]
            assert {k: new[k] for k in CACHE_V1_807[new["id"]]} == CACHE_V1_807[new["id"]]
        elif new["id"] != "openai/gpt-5.6-sol":
            assert new == old, new["id"]  # the v1.777 `price_as_of` taken out above
    [old] = [r for r in before["models"] if r["id"] == "openai/gpt-5.6-sol"]
    assert (old["price_in"], old["price_out"], old["price_valid_until"]) == (4, 20, "2026-11-21")
    assert old["notes"] == "promotional price, stated through at least 2026-11-21"


def test_no_packaged_row_states_an_end_date_so_none_warns():
    registry = Registry.load(MODELS)
    assert not any("price_valid_until" in r for r in raw(MODELS)["models"])
    # its dated notes are gone; from v1.774 (row PRICE2a) its notes are the tier's, which state no date
    assert [r["notes"] for r in raw(MODELS)["models"] if r["id"] == "openai/gpt-5.6-sol"] == [TIER_NOTES]
    assert all(registry.expired_prices(day) == () for day in (date(2026, 11, 22), date(2026, 12, 2), date(2100, 1, 1)))
    assert [m.id for m in Registry.load(PINNED_MODELS).expired_prices(date(2026, 11, 22))] == ["openai/gpt-5.6-sol"]


# --- the spec ------------------------------------------------------------------------------------------------------

def test_design_9_states_v1_773_after_v1_770():
    nine = subsection(design(), "## 9. Data files", "## 10. ")
    lines = nine.splitlines()
    [mine] = [line for line in lines if line.startswith("- v1.773 the `openai/gpt-5.6-sol` price (row P2c, part P2c3, "
                                                        "review iter-653 should-fix 1): ")]
    assert lines[lines.index(mine) - 1].startswith("- v1.770 batch rates in the bundled registry (row BATCH1c, ")
    # from v1.774 (row PRICE2a) v1.774's bullet follows it; `model_routing/data/priors.json`'s line did until then
    assert lines[lines.index(mine) + 1].startswith("- v1.774 the 272K tier on four OpenAI rows (row PRICE2, part PRICE2a): ")
    for kept in (f"(its `source`, {PAGE})", "read on 2026-12-02 from its HTML, since its text is rendered by script",
                 "lists `Input $5.00`, `Cached input $0.50`, `Cache writes $6.25` and `Output $30.00` per 1M tokens and "
                 "states no end date for them",
                 "a promotional price stated through at least 2026-11-21 (v1.15)",
                 "The row now holds `price_in` 5, `price_out` 30 and `price_as_of` `2026-12-02`",
                 "drops `price_valid_until` and its dated `notes`",
                 "It gains no cache price: its page also prices a prompt of more than 272K input tokens at 2x input and "
                 "1.5x output, a tier row PRICE2 adds, and 4.1 v1.587 refuses a cache price beside a tier",
                 "`version` and `as_of` stay `2026.10.29` and `2026-10-29`, the day the other eleven rows were read",
                 "so no evidence file or pinned decision moves",
                 "the model costs 0.0195 a call, where it cost 0.015",
                 "Tests: tests/test_price_refresh.py"):
        assert mine.count(kept) == 1, kept
    assert mine.isascii() and len(mine.encode("utf-8")) <= 6_000
    # the 9 format line's example and v1.770's aside, restated (review iter-653 should-fix 1)
    assert nine.count("(the packaged `openai/gpt-5.6-sol` row set `2026-11-21` through v1.772, and from v1.773 no "
                      "packaged row sets it, below)") == 1
    assert "which row P2c refreshes" not in nine and "(the packaged `openai/gpt-5.6-sol` row: `2026-11-21`)" not in nine


def test_design_4_1_and_10_state_v1_773():
    text = design()
    four1 = subsection(text, "### 4.1 Model and Registry", "### 4.2 Task")
    lines = four1.splitlines()
    [mine] = [line for line in lines if line.startswith("- v1.773 the packaged `openai/gpt-5.6-sol` price (row P2c, "
                                                        "part P2c3; 9 v1.773): ")]
    assert lines[lines.index(mine) - 1].startswith("- v1.765 `Registry.load` reads the optional `batch_price_in`")
    for kept in ("amends v1.716's sentence that the shipped models.json states no `price_as_of`",
                 "lists those eleven from 2027-01-28 and that row from 2027-03-03, its 91st day",
                 "`Registry.expired_prices` on the packaged file is empty on every day",
                 "whose `openai/gpt-5.6-sol` row still sets `2026-11-21`", "No code changes."):
        assert mine.count(kept) == 1, kept
    # v1.716's sentence stays as written; v1.773 amends it
    assert four1.count("The shipped models.json states no `price_as_of`, so every packaged model takes its `as_of`") == 1
    ten = subsection(text, "\n## 10. ", "\n## 11. ").splitlines()
    [sub] = [line for line in ten if line.startswith("  - v1.773 the refreshed packaged price (row P2c, part P2c3; "
                                                     "4.1 and 9 v1.773): ")]
    assert ten[ten.index(sub) - 1].startswith("  - v1.733 expired prices (row PRICE1e): ")
    for kept in ("lists `openai/gpt-5.6-sol` as `expired` on no day",
                 "on 2027-01-28 the command lists the other eleven `stale` at age 91 and not that row (age 57)",
                 "the packaged registry lists none on 2026-11-21, 2026-11-22, 2026-11-29 and 2026-12-02, each with exit 0",
                 "on 2027-03-02 the same eleven, and on 2027-03-03 all twelve, that row `stale` at `2026-12-02` and 91 days",
                 "while on tests/pinned_models.json, which still sets that row's `2026-11-21`, v1.15's warning keeps "
                 "its bytes."):
        assert sub.count(kept) == 1, kept
    for line in (mine, sub):
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000
    assert (date(2027, 1, 28) - date(2026, 12, 2)).days == 57


def test_the_changelog_line_states_v1_773_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_line_and_the_status_line_state_v1_773 until row T131a (at v1.1134, review iter-1124
    # should-fix 2)
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").splitlines()
    [entry] = [line for line in changelog if line.startswith("- v1.773 ")]
    assert entry.startswith("- v1.773 (2026-12-02): spec, data, docs and tests (4.1, 5.2, 9, 10, row P2c, part P2c3, "
                            "review iter-653 should-fix 1 and 2). ")
    assert entry.count("drops `price_valid_until` and its dated `notes`, since the page states no end date") == 1
    # review iter-656 nit 1 (row T74): the clause and the transcript's day are restated, so their bytes change and
    # their byte counts stay (tests/test_prices_check_docs.py checks both lengths)
    assert entry.count("the `prices --check` clause and transcript keep their byte counts; ") == 1
    assert "keep their bytes" not in entry
    assert entry.isascii() and len(entry.encode("utf-8")) <= 600
    assert changelog.index(entry) == changelog.index(next(x for x in changelog if x.startswith("- v1.772 "))) + 1
    status = design().splitlines()[2]
    # from v1.774 (row PRICE2a) its clause was second, right after v1.774's, and from v1.777 (row P3d) it ended the
    # line; from v1.778 (row BATCH1i) the Status line keeps five versions and drops it, which CHANGELOG.md keeps
    assert "; v1.773, " not in status
    assert status.count("(row STATSKEY1); earlier versions are in CHANGELOG.md)") == 1 and status.isascii()  # (row T122) until v1.865
    # (row DOC75), then (row E29c) until v1.866 (row T125)
    assert len(status.encode("utf-8")) <= 6_000


# --- the README before v1.773 ---------------------------------------------------------------------------------------

def test_the_readme_less_v1_773_is_v1_772s_byte_for_byte():
    # review iter-656 nit 2 (row T74): without_v1_773 puts back the bytes of 044f2d5's to d1fae32's README.md
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    old = without_v1_773(text)
    assert hashlib.sha256(old.encode("utf-8")).hexdigest() == README_SHA256_V1_772
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() != README_SHA256_V1_772
    # from v1.774 (row PRICE2a) the README holds its four pricing notes, which without_v1_773 takes out first
    # ADDED_V1_807 from v1.807 (row CACHE6b)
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
    assert len(old.encode("utf-8")) - len(text.encode("utf-8")) == CUT_V1_773 - ADDED_V1_774 - ADDED_V1_776 - ADDED_V1_781 - ADDED_V1_782 - ADDED_V1_783 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - GROWN_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - ADDED_V1_1077 - ADDED_V1_980 - ADDED_V1_919 - GROWN_V1_922 - ADDED_V1_889 - ADDED_V1_897 - ADDED_V1_807 - ADDED_V1_824 - GROWN_V1_832 and CUT_V1_773 == 163
