"""DESIGN 9 v1.774 (row PRICE2, part PRICE2a): the 272K tier on four bundled OpenAI rows.

The pages of `openai/gpt-6-sol`, `openai/gpt-5.6-terra`, `openai/gpt-5.6-sol` and `openai/gpt-5.6-luna`, read on
2026-12-02, price a prompt of more than 272K input tokens at 2x input and 1.5x output for the full request, so each
row carries one tier over 272,000 input tokens at those rates, as `openai/gpt-6-astra` has since v1.212. The
`openai/gpt-6.1-sol` and `openai/gpt-6-luna` rows, whose pages state the same tier, stay untiered: the registry-pair
delegation results and research note refuse a tiered model and read them from the bundled file through v1.774, and
from v1.775 (12.23, row P2d) from `evidence/registry-pair/registry.json`, so row PRICE2b may tier the bundled rows.
"""

import importlib.util
import json
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Registry

ROOT = Path(__file__).resolve().parents[1]
NOTE = "prompts over 272K input tokens are billed at 2x input and 1.5x output"
# id: base price_in, price_out, the tier's price_in, price_out (2x and 1.5x the base)
TIERED = {"openai/gpt-6-sol": (2, 10, 4, 15), "openai/gpt-5.6-terra": (2, 12, 4, 18),
          "openai/gpt-5.6-sol": (5, 30, 10, 45), "openai/gpt-5.6-luna": (0.2, 1.2, 0.4, 1.8)}
# by hand, USD for one call of 1,000 output tokens: at 272,000 input tokens the base prices, at 272,001 the tier's
BY_HAND = {"openai/gpt-6-sol": (0.554, 1.103004),          # (544,000 + 10,000) / 1e6; (1,088,004 + 15,000) / 1e6
           "openai/gpt-5.6-terra": (0.556, 1.106004),      # (544,000 + 12,000) / 1e6; (1,088,004 + 18,000) / 1e6
           "openai/gpt-5.6-sol": (1.39, 2.76501),          # (1,360,000 + 30,000) / 1e6; (2,720,010 + 45,000) / 1e6
           "openai/gpt-5.6-luna": (0.0556, 0.1106004)}     # (54,400 + 1,200) / 1e6; (108,800.4 + 1,800) / 1e6
UNTIERED_PAIR = ("openai/gpt-6.1-sol", "openai/gpt-6-luna")


def raw_rows():
    return {row["id"]: row for row in json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))["models"]}


def test_the_four_rows_carry_their_pages_tier_and_gpt_6_astras_notes():
    rows = raw_rows()
    for model_id, (pin, pout, tin, tout) in TIERED.items():
        row = rows[model_id]
        assert (row["price_in"], row["price_out"]) == (pin, pout), model_id
        assert row["price_tiers"] == [{"above_input_tokens": 272000, "price_in": tin, "price_out": tout}], model_id
        assert tin == pytest.approx(2 * pin, rel=1e-12) and tout == pytest.approx(1.5 * pout, rel=1e-12)
        assert row["notes"] == NOTE == rows["openai/gpt-6-astra"]["notes"], model_id
        assert row["source"] == "https://platform.openai.com/docs/models/" + model_id.split("/")[1]
        # the keys in gpt-6-astra's order, gpt-5.6-sol's v1.773 `price_as_of` before its notes
        keys = ["id", "family", "price_in", "price_out", "context_window", "price_tiers", "source"]
        assert list(row) == keys + (["price_as_of"] if model_id == "openai/gpt-5.6-sol" else []) + ["notes"]
    assert list(rows["openai/gpt-6-astra"]) == keys + ["notes"]


def test_each_tier_by_hand_at_272000_and_272001_input_tokens():
    registry = Registry.load(DATA_DIR / "models.json")
    for model_id, (at, over) in BY_HAND.items():
        model = registry.get(model_id)
        assert model.cost(272_000, 1_000) == pytest.approx(at, rel=1e-12), model_id
        assert model.cost(272_001, 1_000) == pytest.approx(over, rel=1e-12), model_id
        # the base cost stays linear at the base prices over the threshold (4.1 v1.212)
        pin, pout = TIERED[model_id][:2]
        assert model.base_cost(272_001, 1_000) == pytest.approx((272_001 * pin + 1_000 * pout) / 1e6, rel=1e-12)
        assert model.batch_price_in is None and model.batch_price_out is None  # 4.1 v1.765: none beside a tier


def test_the_registry_pair_rows_stay_untiered_and_the_pair_scripts_read_the_dated_registry():
    """Why PRICE2b waited for P2d: both pair scripts refuse a tiered model and read these rows from the bundled file
    through v1.774; from v1.775 (row P2d) they read `evidence/registry-pair/registry.json`, whose rows pass."""
    rows = raw_rows()
    registry = Registry.load(DATA_DIR / "models.json")
    spec = importlib.util.spec_from_file_location("rpd_results", ROOT / "evidence" / "registry-pair-delegation" / "results.py")
    results = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(results)
    assert results.REGISTRY.resolve() == (ROOT / "evidence" / "registry-pair" / "registry.json").resolve()
    dated = Registry.load(results.REGISTRY)
    for model_id in UNTIERED_PAIR:  # untiered in the bundled file until row PRICE2b
        assert "price_tiers" not in rows[model_id] and "notes" not in rows[model_id], model_id
        results._check_ratio(dated.get(model_id))
    tiered = sorted(m.id for m in registry.models if m.price_tiers)
    assert tiered == sorted(["anthropic/claude-haiku-5.5", "openai/gpt-6-astra", "xai/grok-4.7", *TIERED])


def test_readme_gives_each_tiered_row_a_pricing_note_in_row_order():
    lines = (ROOT / "README.md").read_text(encoding="utf-8").split("\n")
    start = next(i for i, line in enumerate(lines) if line.startswith("Pricing notes (a row's `price_tiers`"))
    end = lines.index("What this does and does not tell you:", start)
    notes = [line.split(":")[0][2:] for line in lines[start + 1:end] if line.startswith("- ")]
    assert notes == ["claude-haiku-5.5", "gpt-6-sol", "gpt-6-astra", "gpt-5.6-terra", "gpt-5.6-sol", "gpt-5.6-luna",
                     "grok-4.7"]
    order = [m.id.split("/")[1] for m in Registry.load(DATA_DIR / "models.json").models if m.price_tiers]
    assert notes == order
    for model_id, (_, _, tin, tout) in TIERED.items():
        name = model_id.split("/")[1]
        line = (f"- {name}: {NOTE}, and its `models.json` row prices them as a tier over 272,000 input tokens at "
                f"{tin} in and {tout} out")
        assert lines[start + 1:end].count(line) == 1, name


def test_design_and_changelog_state_v1_774():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    [bullet] = [line for line in design.split("\n") if line.startswith("- v1.774 the 272K tier on four OpenAI rows")]
    for words in ("(row PRICE2, part PRICE2a)", "read on 2026-12-02 from their HTML",
                  "`Prompts with more than 272K input tokens are priced at 2x input and cache rates and 1.5x output "
                  "for the full request` (gpt-6-sol)",
                  "`Prompts with >272K input tokens are priced at 2x input and 1.5x output for the full request` (the "
                  "three GPT-5.6 pages)", "4 and 15, 4 and 18, 10 and 45, and 0.4 and 1.8",
                  f"with gpt-6-astra's `notes`, `{NOTE}`", "(rows P2d and PRICE2b)",
                  "every README transcript, decision and results file keeps its bytes",
                  "Tests: tests/test_openai_price_tiers.py"):
        assert bullet.count(words) == 1, words
    assert bullet.isascii()
    assert design.count("a tier their rows did not carry to v1.773 (row PRICE2; `openai/gpt-6-sol`'s from v1.774, "
                        "below)") == 1
    assert "a tier their rows do not carry (row PRICE2)" not in design
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    [line] = [x for x in changelog if x.startswith("- v1.774 (")]
    assert line.startswith("- v1.774 (2026-12-02): data, docs and tests (9, row PRICE2, part PRICE2a). ")
    assert line.isascii() and len(line.encode("utf-8")) <= 600


def test_without_v1_774_puts_back_v1_773s_readme():
    import hashlib

    from test_readme_trim import ADDED_V1_774, README_SHA256_V1_773, without_v1_774
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    old = without_v1_774(text)
    assert hashlib.sha256(old.encode("utf-8")).hexdigest() == README_SHA256_V1_773
    assert len(text.encode("utf-8")) - len(old.encode("utf-8")) == ADDED_V1_774 > 0
