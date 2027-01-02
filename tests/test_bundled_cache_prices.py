"""DESIGN 9 v1.807 (row CACHE6, part CACHE6b, the last part of CACHE6): cache prices on the four untiered bundled
Anthropic rows.

The rows' page (each row's `source`), read on 2026-12-04, lists per 1M tokens a `5m cache writes` and a `Cache hits and
refreshes` price for Claude Opus 5.5, Sonnet 5.5, Fable 5.1 and Fable 5.2, and gives the Batch API a 50 percent
discount that it says its caching multipliers stack with. So each of the four rows holds `price_cached_in` and
`price_cache_write` from that table and `batch_price_cached_in` and `batch_price_cache_write` at half of each (4.1
v1.806). Without cache counts every cost keeps its bits, so every decision, README transcript and evidence file keeps
its bytes; the page's 1-hour cache write, 2x base input, is a stated limit.
"""

import hashlib
import json
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Registry, Router, Stats, Task
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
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
README = ROOT / "README.md"
MODELS = DATA_DIR / "models.json"
PAGE = "https://platform.claude.com/docs/en/about-claude/pricing"

# the page's Model pricing table, read 2026-12-04: base input, 5m cache writes, 1h cache writes, cache hits, output
PAGE_TABLE = {"anthropic/claude-opus-5.5": (4, 5, 8, 0.20, 20),
              "anthropic/claude-sonnet-5.5": (2, 2.50, 4, 0.10, 10),
              "anthropic/claude-fable-5.1": (10, 12.50, 20, 0.25, 50),
              "anthropic/claude-fable-5.2": (8, 10, 16, 0.20, 40)}
# (price_cached_in, price_cache_write, batch_price_cached_in, batch_price_cache_write), the sixteen values
CACHE_PRICES = {"anthropic/claude-opus-5.5": (0.2, 5.0, 0.1, 2.5),
                "anthropic/claude-sonnet-5.5": (0.1, 2.5, 0.05, 1.25),
                "anthropic/claude-fable-5.1": (0.25, 12.5, 0.125, 6.25),
                "anthropic/claude-fable-5.2": (0.2, 10.0, 0.1, 5.0)}
KEYS = ("price_cached_in", "price_cache_write", "batch_price_cached_in", "batch_price_cache_write")


def _bundled():
    return Registry.load(MODELS)


def _prices(model):
    return tuple(getattr(model, key) for key in KEYS)


# --- the data -------------------------------------------------------------------------------------------------------

def test_exactly_the_four_rows_hold_the_sixteen_values():
    found = {m.id: _prices(m) for m in _bundled().models}
    assert {k: v for k, v in found.items() if v != (None,) * 4} == CACHE_PRICES
    assert all(type(price) is float for prices in CACHE_PRICES for price in found[prices])
    assert sum(v == (None,) * 4 for v in found.values()) == len(found) - 4 == 12


def test_each_value_is_the_pages_and_each_batch_one_half_its_cache_price():
    for model_id, (base, write_5m, _, hit, out) in PAGE_TABLE.items():
        model = _bundled().get(model_id)
        assert (model.price_in, model.price_out) == (base, out)  # the rows' standard rates are the page's
        assert (model.price_cached_in, model.price_cache_write) == (hit, write_5m)
        assert (model.batch_price_cached_in, model.batch_price_cache_write) == (hit / 2, write_5m / 2)
        assert (model.batch_price_in, model.batch_price_out) == (base / 2, out / 2)  # the discount the rows hold
        assert model.price_cache_write == pytest.approx(1.25 * model.price_in, rel=1e-12)  # the page's 1.25x write
        assert not model.price_tiers and model.pricing_basis == "list" and model.family == "anthropic"
    ratios = {model_id: CACHE_PRICES[model_id][0] / PAGE_TABLE[model_id][0] for model_id in PAGE_TABLE}
    assert ratios == pytest.approx({"anthropic/claude-opus-5.5": 0.05, "anthropic/claude-sonnet-5.5": 0.05,
                                    "anthropic/claude-fable-5.1": 0.025, "anthropic/claude-fable-5.2": 0.025})


def test_no_tiered_row_holds_one_and_haiku_5_5_stays_row_cache5s():
    tiered = [m for m in _bundled().models if m.price_tiers]
    assert len(tiered) == 12 and {m.id for m in tiered}.isdisjoint(CACHE_PRICES)
    assert all(_prices(m) == (None,) * 4 for m in tiered)
    haiku = _bundled().get("anthropic/claude-haiku-5.5")
    assert haiku.price_tiers and _prices(haiku) == (None,) * 4
    assert sorted(m.id for m in _bundled().models if not m.price_tiers) == sorted(CACHE_PRICES)


def test_the_rows_key_order_source_and_dates():
    data = json.loads(MODELS.read_text(encoding="utf-8"))
    rows = {row["id"]: row for row in data["models"]}
    for model_id in CACHE_PRICES:
        keys = list(rows[model_id])
        at = keys.index("batch_price_out")
        assert keys[at + 1:at + 6] == [*KEYS, "context_window"], model_id
        assert rows[model_id]["source"] == PAGE and rows[model_id]["price_as_of"] == "2026-12-03"
    assert (data["version"], data["as_of"]) == ("2026.10.29", "2026-10-29")
    assert data["note"].count(
        "for that tier, read on 2026-12-03; a row's price_cached_in and price_cache_write are the cache hit and "
        "5-minute cache write prices its page lists, and its batch_price_cached_in and batch_price_cache_write half "
        "of each, the page's Batch API discount, which it says its caching multipliers stack with, read on "
        "2026-12-04. Models whose price") == 1
    assert data["note"].isascii()


# --- costs by hand --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("model_id", sorted(CACHE_PRICES))
def test_a_cached_read_and_a_cache_write_cost_the_page_price_at_standard_and_batch_rates(model_id):
    model = _bundled().get(model_id)
    base, write_5m, _, hit, out = PAGE_TABLE[model_id]
    million = 1_000_000
    # a million input tokens all read from the cache, no output: the page's hit price, and half of it in a batch call
    assert model.cost(million, 0, cached_input_tokens=million) == pytest.approx(hit, rel=1e-12)
    assert model.cost(million, 0, cached_input_tokens=million, batch=True) == pytest.approx(hit / 2, rel=1e-12)
    # all written to the cache: the 5-minute write price, and half of it in a batch call
    assert model.cost(million, 0, cache_write_tokens=million) == pytest.approx(write_5m, rel=1e-12)
    assert model.cost(million, 0, cache_write_tokens=million, batch=True) == pytest.approx(write_5m / 2, rel=1e-12)
    # without cache counts the cost is v1.806's: every input token at the input price
    assert model.cost(10_000, 500) == (10_000 * base + 500 * out) / million
    assert model.cost(10_000, 500, batch=True) == pytest.approx((10_000 * base + 500 * out) / 2 / million, rel=1e-12)


def test_the_design_example_by_hand():
    opus = _bundled().get("anthropic/claude-opus-5.5")
    # 10,000 input tokens, 9,000 of them cached reads, and 500 output tokens
    assert opus.cost(10_000, 500, cached_input_tokens=9_000) == pytest.approx(0.0158, rel=1e-12)
    assert opus.cost(10_000, 500, cached_input_tokens=9_000, batch=True) == pytest.approx(0.0079, rel=1e-12)
    assert opus.cost(10_000, 500) == pytest.approx(0.05, rel=1e-12)  # v1.806 priced the reads at 4
    assert opus.cost(10_000, 500, batch=True) == pytest.approx(0.025, rel=1e-12)
    # the stated limit: a 1-hour write pays 2x base input, 8 on Opus 5.5, and the row prices it at the 5-minute 5
    assert PAGE_TABLE["anthropic/claude-opus-5.5"][2] - opus.price_cache_write == 3


def _router(batchable):
    bundled = _bundled()
    registry = Registry([bundled.get("anthropic/claude-opus-5.5"), bundled.get("anthropic/claude-sonnet-5.5")])
    stats = Stats()
    for model_id in ("anthropic/claude-opus-5.5", "anthropic/claude-sonnet-5.5"):
        stats.add("t", model_id, 98, 100, input_tokens=1_000_000, output_tokens=50_000, token_trials=100,
                  cached_input_tokens=900_000, cache_write_tokens=50_000)
    task = Task("t", 0.8, expected_input_tokens=10_000, expected_output_tokens=500, batchable=batchable)
    return Router(registry, {"t": task}, stats)


@pytest.mark.parametrize("batchable", [False, True])
def test_a_routes_price_pays_the_cache_prices_and_names_none_unknown(batchable):
    decision = _router(batchable).select("t", "cost_effective")
    by_id = {c.model_id: c for c in decision.candidates}
    # measured per call: 10,000 input tokens, 9,000 of them cached reads and 500 cache writes, and 500 output tokens
    half = 0.5 if batchable else 1.0
    for model_id, (r, w, br, bw) in CACHE_PRICES.items():
        model = _bundled().get(model_id)
        p_in, p_out = (model.batch_price_in, model.batch_price_out) if batchable else (model.price_in,
                                                                                         model.price_out)
        read, write = (br, bw) if batchable else (r, w)
        if model_id in by_id:
            expected = (500 * p_in + 9_000 * read + 500 * write + 500 * p_out) / 1_000_000
            assert by_id[model_id].list_cost == pytest.approx(expected, rel=1e-12), model_id
            assert by_id[model_id].cache_price_unknown == ()
            _, cached_read_usd, cache_write_usd, _ = by_id[model_id].cost_breakdown  # 5.1 v1.588's four parts
            assert cached_read_usd == pytest.approx(9_000 * r * half / 1_000_000, rel=1e-12)
            assert cache_write_usd == pytest.approx(500 * w * half / 1_000_000, rel=1e-12)
    assert by_id["anthropic/claude-sonnet-5.5"].list_cost == pytest.approx(
        (500 * 2 + 9_000 * 0.1 + 500 * 2.5 + 500 * 10) * half / 1_000_000, rel=1e-12)  # 0.00815, half in a batch
    assert decision.primary == "anthropic/claude-sonnet-5.5"


# --- the spec -------------------------------------------------------------------------------------------------------

def _nine(text):
    return text[text.index("\n## 9. Data files"):text.index("\n## 10. ")]


def test_design_9_states_v1_807_after_v1_805_and_before_priors():
    lines = _nine(DESIGN.read_text(encoding="utf-8")).split("\n")
    [at] = [n for n, line in enumerate(lines) if line.startswith("- v1.807 cache prices on the four untiered "
                                                                  "Anthropic rows (row CACHE6, part CACHE6b, ")]
    assert lines[at - 1].startswith("- v1.805 the two max inputs (row FIT2; ")
    assert lines[at + 1].startswith("- `model_routing/data/priors.json`")
    line = lines[at]
    for words in ("amends v1.587's sentence (above) that no packaged row sets a cache price",
                  f"The rows' page ({PAGE}, each row's `source`), read again on 2026-12-04 at 21:51 PST",
                  "`5m cache writes` and `Cache hits and refreshes` of $5 and $0.20 for Claude Opus 5.5, $2.50 and "
                  "$0.10 for Claude Sonnet 5.5, $12.50 and $0.25 for Claude Fable 5.1 and $10 and $0.20 for Claude "
                  "Fable 5.2",
                  "`These multipliers stack with other pricing modifiers, including the Batch API discount and data "
                  "residency.`", "`a 50 percent discount on both input and output tokens`",
                  "`price_cached_in` 0.2, 0.1, 0.25 and 0.2 and `price_cache_write` 5, 2.5, 12.5 and 10",
                  "`batch_price_cached_in` 0.1, 0.05, 0.125 and 0.1 and `batch_price_cache_write` 2.5, 1.25, 6.25 "
                  "and 5", "the four keys right after `batch_price_out` in that order",
                  "Stated limit: the page's `1h cache writes`, 2x base input (8, 4, 20 and 16), are not priced",
                  "3 per 1M written tokens on Opus 5.5", "Haiku 5.5's is row CACHE5",
                  "= 0.0158 where v1.806 priced 0.05", "= 0.0079 where it priced 0.025",
                  "Tests: tests/test_bundled_cache_prices.py."):
        assert line.count(words) == 1, words
    assert line.isascii() and "\u2013" not in line and "\u2014" not in line


def test_the_sentences_v1_807_restates():
    text = DESIGN.read_text(encoding="utf-8")
    nine = _nine(text)
    assert nine.count("are optional; no packaged row set them through v1.806, so a packaged model priced a cached "
                      "read or a cache write at its input price, and from v1.807 the four untiered Anthropic rows "
                      "set both (below); ") == 1
    [v1_587] = [line for line in nine.split("\n") if line.startswith("- v1.587 `price_cached_in` and ")]
    assert "no packaged row sets them" not in v1_587 and "as no packaged row has one" not in text
    assert nine.count("no cache price, as no packaged row had one until v1.807 (below)") == 3  # 9 v1.781 to v1.783
    assert nine.count("no packaged row priced a cache write until v1.807 (below), and none prices a Fast call") == 1
    four_one = text[text.index("### 4.1 Model and Registry"):text.index("### 4.2 Task")]
    assert four_one.count("No bundled row held a cache price in v1.806, so the bundled file and every decision, "
                          "record, README transcript and evidence file kept their bytes; the four untiered Anthropic "
                          "rows hold both kinds from v1.807 (9 v1.807, row CACHE6b).") == 1


def test_the_changelog_line_holds_v1_807_and_its_clause_has_left_the_status_line():
    # named test_the_v1_807_changelog_line_and_its_status_clause until row T131a (at v1.1134, review iter-1124
    # should-fix 2)
    # the CHANGELOG ended with v1.807's line and the Status line led with its clause until v1.808 (row T87); its
    # clause left the line at v1.812 (row BUDGET3c), its CHANGELOG line staying
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-398].startswith("- v1.807 (2026-12-04): spec, data, docs and tests (9, row CACHE6, part CACHE6b). ")
    for words in ("`price_cached_in` (0.2, 0.1, 0.25, 0.2) and `price_cache_write` (5, 2.5, 12.5, 10)",
                  "read 2026-12-04", "a 1-hour write is a stated limit", "README names the cache prices."):
        assert changelog[-398].count(words) == 1, words
    assert changelog[-398].isascii() and len(changelog[-398].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.807 ") for line in changelog) == 1
    status = DESIGN.read_text(encoding="utf-8").splitlines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.807, " not in status and "(row CACHE6b)" not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and "; v1.802, " not in status
    assert status.isascii()


# --- the README -----------------------------------------------------------------------------------------------------

def test_the_readme_names_each_rows_cache_prices_after_the_capability_tables_sources():
    text = README.read_text(encoding="utf-8")
    [paragraph] = [p for p in text.split("\n\n") if p.startswith("Cache prices (a row's `price_cached_in`")]
    lines = paragraph.split("\n")
    for words in ("in `models.json`, USD per 1M input tokens", "a 5-minute cache write",
                  "`batch_price_cached_in` and `batch_price_cache_write` the same in a batch call",
                  "read from the Anthropic pricing page on 2026-12-04", "at its 50 percent batch discount",
                  "a call pays them only on the cache counts it reports",
                  "a 1-hour cache write, 2x the input price, is not priced", "a row with `price_tiers` holds none"):
        assert lines[0].count(words) == 1, words

    def number(value):
        return f"{value:.6f}".rstrip("0").rstrip(".")

    assert lines[1:] == [f"- {model_id.split('/')[1]}: cached reads {number(r)} and cache writes {number(w)}, and in "
                         f"a batch call {number(br)} and {number(bw)}"
                         for model_id, (r, w, br, bw) in CACHE_PRICES.items()]  # in the file's row order
    order = [m.id for m in _bundled().models if m.id in CACHE_PRICES]
    assert order == list(CACHE_PRICES)
    sources = text.index("Each price row in `models.json` cites its vendor page.\n\n" + paragraph + "\n\n")
    assert sources < text.index("\nPricing notes (a row's `price_tiers`") and paragraph.isascii()


def test_the_readme_less_the_paragraph_is_v1_806s_and_the_hash_chain_reads_through_it():
    from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
    from test_readme_trim import ADDED_V1_824  # v1.824 (row E28b)
    from test_readme_trim import GROWN_V1_832  # v1.832 (row E28d)
    from test_readme_trim import (ADDED_V1_807, README_SHA256_V1_803, README_SHA256_V1_806, without_v1_804,
                                  without_v1_807)
    text = README.read_text(encoding="utf-8")
    v1_806 = without_v1_807(text)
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
    assert len(text.encode("utf-8")) - len(v1_806.encode("utf-8")) - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - GROWN_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - ADDED_V1_1077 - ADDED_V1_980 - ADDED_V1_919 - GROWN_V1_922 - ADDED_V1_889 - ADDED_V1_897 - ADDED_V1_824 - GROWN_V1_832 == ADDED_V1_807 == 881 + 2
    assert hashlib.sha256(v1_806.encode("utf-8")).hexdigest() == README_SHA256_V1_806
    assert hashlib.sha256(without_v1_804(text).encode("utf-8")).hexdigest() == README_SHA256_V1_803
    assert without_v1_807(v1_806) == v1_806  # a text without the paragraph is returned as it is
