"""DESIGN 9 v1.781 (row P3f): the bundled ``anthropic/claude-fable-5.2`` row.

The Anthropic pricing page, read on 2026-12-03, lists Claude Fable 5.2 first in its Model pricing table at 8 and 40
USD per 1M input and output tokens and in its Batch processing table at 4 and 20; the models overview lists it first
under Latest models with a 1M-token window. So the bundled file gains the row as its last, after
``xai/grok-4.7``, so every other row keeps its place; ``anthropic/claude-fable-5.1``, which both pages still list,
stays. Hand values for the README cost table's
``faithfulness_judge`` call (3,000 input and 150 output tokens): 3000 * 8 / 1e6 + 150 * 40 / 1e6 = 0.024 + 0.006 =
0.03 USD, 300.00 per 10,000 calls; at batch rates 3000 * 4 / 1e6 + 150 * 20 / 1e6 = 0.015. Fable 5.1 at the same
call: 3000 * 10 / 1e6 + 150 * 50 / 1e6 = 0.0375 standard and 0.01875 batch.
"""
import json
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Priors, Registry, Router, Stats, Task

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
NEW = "anthropic/claude-fable-5.2"
OLD = "anthropic/claude-fable-5.1"
PRICING = "https://platform.claude.com/docs/en/about-claude/pricing"


def _rows():
    return json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))


def test_the_row_holds_its_pages_prices_batch_rates_and_window():
    [row] = [r for r in _rows()["models"] if r["id"] == NEW]
    assert row == {"id": NEW, "family": "anthropic", "price_in": 8, "price_out": 40, "batch_price_in": 4,
                   "batch_price_out": 20,
                   # from 9 v1.807 (row CACHE6b, tests/test_bundled_cache_prices.py) its page's cache prices
                   "price_cached_in": 0.2, "price_cache_write": 10, "batch_price_cached_in": 0.1,
                   "batch_price_cache_write": 5,
                   "context_window": 1000000, "source": PRICING, "price_as_of": "2026-12-03"}


def test_the_row_is_the_files_last_and_fable_5_1_stays_unchanged():
    ids = [r["id"] for r in _rows()["models"]]
    assert len(ids) == 16 and len(set(ids)) == 16  # from v1.782 (row P3g) `openai/gpt-6.2-sol` follows it; 16 from
    # v1.783 (row P3h), whose `openai/gpt-6.2-astra` and `openai/gpt-6.1-terra` follow that, last
    assert ids[-5:-2] == ["xai/grok-4.7", NEW, "openai/gpt-6.2-sol"] and ids.index(OLD) == 3  # every other row keeps its place
    [old] = [r for r in _rows()["models"] if r["id"] == OLD]
    assert (old["price_in"], old["price_out"], old["batch_price_in"], old["batch_price_out"]) == (10, 50, 5, 25)


def test_the_file_keeps_its_version_and_dates_the_new_batch_rates():
    data = _rows()
    assert (data["version"], data["as_of"]) == ("2026.10.29", "2026-10-29")
    assert data["note"].count("(anthropic/claude-fable-5.2's on 2026-12-03, and xai/grok-4.7's and its tier's on "
                              "2026-12-03, from the batch multiplier its page embeds)") == 1


def test_the_model_costs_its_hand_values_at_standard_and_batch_rates():
    registry = Registry.load(DATA_DIR / "models.json")
    new, old = registry.get(NEW), registry.get(OLD)
    assert new.context_window == 1_000_000 and new.price_tiers == ()
    assert new.cost(3000, 150) == pytest.approx(0.03, rel=1e-12)
    assert new.cost(3000, 150, batch=True) == pytest.approx(0.015, rel=1e-12)
    assert old.cost(3000, 150) == pytest.approx(0.0375, rel=1e-12)
    assert old.cost(3000, 150, batch=True) == pytest.approx(0.01875, rel=1e-12)


def test_with_equal_counts_cost_effective_prefers_5_2_over_5_1_and_cost_blind_ties_by_id():
    registry = Registry.load(DATA_DIR / "models.json")
    stats = Stats()
    for model_id in (NEW, OLD):
        stats.add("t", model_id, 98, 100)
    task = Task("t", 0.8, expected_input_tokens=3000, expected_output_tokens=150)
    router = Router(registry, {"t": task}, stats)
    effective = router.select("t", "cost_effective")
    assert effective.primary == NEW
    [c] = [c for c in effective.candidates if c.model_id == NEW]
    assert c.list_cost == pytest.approx(0.03, rel=1e-12)
    assert router.select("t", "cost_blind").primary == OLD  # equal cost 0 and equal bound: the lower ID first (5.3)


def test_no_leaderboard_scores_the_new_row_so_a_prior_never_orders_it():
    priors = Priors.load(DATA_DIR / "priors.json")
    for category in ("code", "professional_writing", "abstract_reasoning"):
        assert priors.score(category, NEW) is None
    assert priors.score("code", OLD) == 58.08


def test_the_readme_tables_and_sentences_name_the_row():
    from test_readme_trim import without_v1_782
    readme = without_v1_782(README.read_text(encoding="utf-8"))  # v1.782 (row P3g) restated two counts and a sentence
    assert "| anthropic/claude-fable-5.2, openai/gpt-6.2-astra | 0.030000 | 300.00 |\n" in README.read_text(
        encoding="utf-8")  # from v1.783 (row P3h), which names GPT-6.2 Astra beside it at the same cost
    assert readme.count("| openai/gpt-5.6-sol | 0.019500 | 195.00 |\n| anthropic/claude-fable-5.2 | 0.030000 | 300.00 |\n"
                        "| anthropic/claude-fable-5.1, openai/gpt-6-astra | 0.037500 | 375.00 |\n") == 1
    assert readme.count("| 1.8 (#6 of 10) |\n| anthropic/claude-fable-5.2 | anthropic | 8 / 40 | 1M | not listed | "
                        "not listed | not listed |\n\n") == 1  # the capability table's last row, in file order
    assert readme.count("each of the thirteen rows read from its vendor page on 2026-12-03") == 1
    assert readme.count("(all thirteen rows, each read from its vendor page on 2026-12-03)") == 1
    assert "twelve rows" not in readme
    assert readme.count("the bundled file gives batch rates on five Anthropic rows and grok-4.7, so until OpenAI rows "
                        "carry them a batchable task weighs the six at batch rates, the seven others at standard") == 1


def test_design_and_changelog_state_v1_781():
    design = DESIGN.read_text(encoding="utf-8")
    status = design.splitlines()[2]
    # v1.781's clause was second from v1.782 (row P3g), last from v1.785 (row BATCH1f) and left it at v1.786 (row BUDGET2a)
    assert "; v1.781, " not in status and "(row P3f)" not in status
    assert status.endswith("(row DEADLINE1c1); earlier versions are in CHANGELOG.md)") and status.isascii()  # the oldest clause kept ends it
    nine = design[design.index("\n## 9. "):design.index("\n## 10. ")]
    [data] = [x for x in nine.splitlines() if x.startswith("- v1.781 the `anthropic/claude-fable-5.2` row ")]
    for words in ("`$8 / MTok` base input and `$40 / MTok` output", "`$4 / MTok` and `$20 / MTok`",
                  "API ID `claude-fable-5-2`", "`1M tokens`", "`anthropic/claude-fable-5.1` stays",
                  "a stated limit until row P3e re-reads the three leaderboards",
                  "a batchable task's five Anthropic rows and `xai/grok-4.7` are weighed at batch rates against the "
                  "seven OpenAI rows at standard rates", "Tests: tests/test_fable_5_2_row.py."):
        assert data.count(words) == 1, words
    assert data.isascii()
    assert nine.index("- v1.780 batch rates on the ") < nine.index("- v1.781 the `anthropic/claude-fable-5.2` row ")
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-103].startswith("- v1.781 (2026-12-03): data, docs and tests (9, row P3f). ")  # v1.782 follows
    assert changelog[-103].isascii() and len(changelog[-103].encode("utf-8")) <= 600


def test_the_readme_is_v1_780s_but_for_the_v1_781_swaps():
    import hashlib

    from test_readme_trim import README_SHA256_V1_780, without_v1_781
    text = README.read_text(encoding="utf-8")
    old = without_v1_781(text)
    assert hashlib.sha256(old.encode("utf-8")).hexdigest() == README_SHA256_V1_780
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() != README_SHA256_V1_780
