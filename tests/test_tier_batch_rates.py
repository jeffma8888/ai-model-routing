"""DESIGN 4.1 and 9 v1.779 (row BATCH1h) and 9 v1.780 (row BATCH1j): batch rates beside a price tier.

A ``PriceTier`` may carry ``batch_price_in`` and ``batch_price_out``, both or neither, checked and stored as its
``price_in`` and ``price_out``. A tiered model takes batch rates only when its base and every tier state them, so a
batch call over any threshold, or under the first, has a stated rate. ``Model.cost(..., batch=True)`` pays the batch
rates of the tier v1.212 picks for the call, on every token. The bundled ``anthropic/claude-haiku-5.5`` row gains its
page's batch rates, 0.05 and 0.25 up to 100,000 input tokens and 0.25 and 1.25 over (9 v1.779); no OpenAI or xAI
row gains any. Hand values: at 100,000 input and 200 output tokens Haiku 5.5 is 100000 * 0.05 / 1e6 + 200 * 0.25 / 1e6
= 0.00505 at batch and 0.0101 standard; at 100,001 it is 100001 * 0.25 / 1e6 + 200 * 1.25 / 1e6 = 0.02525025 at
batch and 100001 * 0.5 / 1e6 + 200 * 2.5 / 1e6 = 0.0505005 standard.

From 9 v1.780 (row BATCH1j) the bundled ``xai/grok-4.7`` row gains 80% of its standard rates, the multiplier its page
embeds for its batch pricing control: 1.6 and 4.8 up to 200,000 input tokens and 3.2 and 9.6 over. Hand values: at
200,000 input and 200 output tokens it is 200000 * 1.6 / 1e6 + 200 * 4.8 / 1e6 = 0.32096 at batch and 200000 * 2 / 1e6
+ 200 * 6 / 1e6 = 0.4012 standard; at 200,001 it is 200001 * 3.2 / 1e6 + 200 * 9.6 / 1e6 = 0.6419232 at batch and
200001 * 4 / 1e6 + 200 * 12 / 1e6 = 0.802404 standard. No OpenAI row gains any.
"""
import dataclasses
import json
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Model, PriceTier, Registry, Router, Stats, Task

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
HAIKU = "anthropic/claude-haiku-5.5"
GROK = "xai/grok-4.7"


def tiered(base=(0.5, 2.0), tiers=((1_000, 2.0, 8.0, 1.0, 4.0), (2_000, 4.0, 16.0, 2.0, 8.0))):
    batch = {} if base is None else {"batch_price_in": base[0], "batch_price_out": base[1]}
    return Model("v/t", "v", 1.0, 4.0, 100_000, price_tiers=tuple(PriceTier(*t) for t in tiers), **batch)


def _load(tmp_path, rows):
    path = tmp_path / "models.json"
    path.write_text(json.dumps({"models": rows}), encoding="utf-8")
    return Registry.load(path)


def _row(**tier):
    return {"id": "v/t", "family": "v", "price_in": 1.0, "price_out": 4.0, "context_window": 100_000,
            "batch_price_in": 0.5, "batch_price_out": 2.0,
            "price_tiers": [dict({"above_input_tokens": 1_000, "price_in": 2.0, "price_out": 8.0}, **tier)]}


# --- the tier's fields ---------------------------------------------------------------------------------------------

def test_a_tier_gains_two_last_fields_that_default_to_not_stated():
    assert [f.name for f in dataclasses.fields(PriceTier)] == [
        "above_input_tokens", "price_in", "price_out", "batch_price_in", "batch_price_out"]
    tier = PriceTier(1_000, 2, 8)  # a positional construction of v1.778 keeps its meaning
    assert (tier.price_in, tier.price_out, tier.batch_price_in, tier.batch_price_out) == (2.0, 8.0, None, None)


def test_a_tier_batch_rate_is_stored_as_a_float():
    tier = PriceTier(1_000, 2.0, 8.0, 1, 0)
    assert (tier.batch_price_in, tier.batch_price_out) == (1.0, 0.0)
    assert type(tier.batch_price_in) is float and type(tier.batch_price_out) is float


@pytest.mark.parametrize("given", [(1.0, None), (None, 4.0), ("0.5", None), (None, True)])
def test_one_tier_rate_without_the_other_names_both(given):
    with pytest.raises(ValueError, match="batch_price_in and batch_price_out are set together or not at all"):
        PriceTier(1_000, 2.0, 8.0, *given)


@pytest.mark.parametrize("at", [0, 1])
@pytest.mark.parametrize("value", [-0.5, float("nan"), float("inf"), "0.5", True, 10 ** 400])
def test_an_invalid_tier_batch_rate_names_its_field(at, value):
    rates = [1.0, 4.0]
    rates[at] = value
    name = ("batch_price_in", "batch_price_out")[at]
    with pytest.raises(ValueError, match=name):
        PriceTier(1_000, 2.0, 8.0, *rates)


# --- base and every tier ---------------------------------------------------------------------------------------------

def test_a_tiered_model_with_batch_rates_on_its_base_and_every_tier_is_built():
    model = tiered()
    assert (model.batch_price_in, model.batch_price_out) == (0.5, 2.0)
    assert [(t.batch_price_in, t.batch_price_out) for t in model.price_tiers] == [(1.0, 4.0), (2.0, 8.0)]


def test_base_batch_rates_beside_a_tier_with_none_name_the_tier():
    with pytest.raises(ValueError, match="batch_price_in") as caught:
        tiered(tiers=((1_000, 2.0, 8.0, 1.0, 4.0), (2_000, 4.0, 16.0)))
    assert "2000" in str(caught.value) and "1000" not in str(caught.value)


def test_a_tier_batch_rate_beside_a_base_with_none_names_the_tier():
    with pytest.raises(ValueError, match="batch_price_in") as caught:
        tiered(base=None, tiers=((1_000, 2.0, 8.0, 1.0, 4.0),))
    assert "1000" in str(caught.value)


def test_a_tiered_model_with_no_batch_rate_anywhere_is_v1_778s():
    model = tiered(base=None, tiers=((1_000, 2.0, 8.0),))
    assert model.cost(1_500, 100, batch=True) == model.cost(1_500, 100) == (1_500 * 2.0 + 100 * 8.0) / 1_000_000


def test_a_cache_price_still_refuses_batch_rates_and_a_tier_still_refuses_a_cache_price():
    with pytest.raises(ValueError, match="price_cached_in"):
        Model("v/t", "v", 1.0, 4.0, 100_000, price_tiers=(PriceTier(1_000, 2.0, 8.0, 1.0, 4.0),),
              price_cached_in=0.1, batch_price_in=0.5, batch_price_out=2.0)


# --- Model.cost, by hand at and over each threshold ------------------------------------------------------------------

@pytest.mark.parametrize("tokens_in, batch_rates, standard_rates", [
    (1, (0.5, 2.0), (1.0, 4.0)), (1_000, (0.5, 2.0), (1.0, 4.0)),
    (1_001, (1.0, 4.0), (2.0, 8.0)), (2_000, (1.0, 4.0), (2.0, 8.0)),
    (2_001, (2.0, 8.0), (4.0, 16.0)), (90_000, (2.0, 8.0), (4.0, 16.0)),
])
def test_a_batch_call_pays_its_tiers_batch_rates_on_every_token(tokens_in, batch_rates, standard_rates):
    model = tiered()
    assert model.cost(tokens_in, 300, batch=True) == pytest.approx(
        (tokens_in * batch_rates[0] + 300 * batch_rates[1]) / 1_000_000, rel=1e-12, abs=0)
    assert model.cost(tokens_in, 300) == pytest.approx(
        (tokens_in * standard_rates[0] + 300 * standard_rates[1]) / 1_000_000, rel=1e-12, abs=0)


def test_base_cost_stays_at_the_standard_base_rates():
    assert tiered().base_cost(5_000, 300) == (5_000 * 1.0 + 300 * 4.0) / 1_000_000


# --- Registry.load ---------------------------------------------------------------------------------------------------

def test_a_tier_objects_batch_keys_load(tmp_path):
    [model] = _load(tmp_path, [_row(batch_price_in=1.0, batch_price_out=4.0)]).models
    assert (model.price_tiers[0].batch_price_in, model.price_tiers[0].batch_price_out) == (1.0, 4.0)
    assert model.cost(1_001, 10, batch=True) == pytest.approx((1_001 * 1.0 + 10 * 4.0) / 1_000_000, rel=1e-12)


@pytest.mark.parametrize("tier", [{}, {"batch_price_in": None, "batch_price_out": None},
                                  {"batch_price_in": "1.0", "batch_price_out": 4.0}, {"batch_price_in": 1.0}])
def test_a_tier_with_no_or_bad_batch_keys_beside_base_batch_rates_names_the_file(tmp_path, tier):
    with pytest.raises(ValueError, match="models.json"):
        _load(tmp_path, [_row(**tier)])


def test_asdict_gives_each_tier_the_two_last_and_loads_back_as_itself(tmp_path):
    model = tiered()
    row = dataclasses.asdict(model)
    assert list(row["price_tiers"][0])[-2:] == ["batch_price_in", "batch_price_out"]
    row["price_tiers"] = list(row["price_tiers"])
    [back] = _load(tmp_path, [{k: v for k, v in row.items() if v is not None}]).models
    assert back == model


# --- the bundled Haiku 5.5 row (9 v1.779) ------------------------------------------------------------------------------

def _bundled():
    return Registry.load(DATA_DIR / "models.json")


def test_the_haiku_row_holds_its_pages_batch_rates_on_its_base_and_its_tier():
    [haiku] = [m for m in _bundled().models if m.id == HAIKU]
    assert (haiku.price_in, haiku.price_out, haiku.batch_price_in, haiku.batch_price_out) == (0.1, 0.5, 0.05, 0.25)
    assert haiku.price_tiers == (PriceTier(100_000, 0.5, 2.5, 0.25, 1.25),)
    assert haiku.cost(100_000, 200, batch=True) == pytest.approx(0.00505, rel=1e-12)
    assert haiku.cost(100_000, 200) == pytest.approx(0.0101, rel=1e-12)
    assert haiku.cost(100_001, 200, batch=True) == pytest.approx(0.02525025, rel=1e-12)
    assert haiku.cost(100_001, 200) == pytest.approx(0.0505005, rel=1e-12)


def test_the_grok_row_holds_its_pages_batch_multiplier_on_its_base_and_its_tier():  # 9 v1.780 (row BATCH1j)
    [grok] = [m for m in _bundled().models if m.id == GROK]
    assert (grok.price_in, grok.price_out, grok.batch_price_in, grok.batch_price_out) == (2, 6, 1.6, 4.8)
    assert grok.price_tiers == (PriceTier(200_000, 4, 12, 3.2, 9.6),)
    assert grok.cost(200_000, 200, batch=True) == pytest.approx(0.32096, rel=1e-12)
    assert grok.cost(200_000, 200) == pytest.approx(0.4012, rel=1e-12)
    assert grok.cost(200_001, 200, batch=True) == pytest.approx(0.6419232, rel=1e-12)
    assert grok.cost(200_001, 200) == pytest.approx(0.802404, rel=1e-12)


def test_the_five_anthropic_rows_and_grok_carry_batch_rates_and_no_openai_row_does():  # grok 9 v1.780, fable-5.2 v1.781
    found = {m.id: m.batch_price_in is not None for m in _bundled().models}
    assert sorted(i for i, has in found.items() if has) == [
        "anthropic/claude-fable-5.1", "anthropic/claude-fable-5.2", HAIKU, "anthropic/claude-opus-5.5",
        "anthropic/claude-sonnet-5.5", GROK]
    assert len(found) == 16 and sum(found.values()) == 6  # v1.781 (row P3f): the Fable 5.2 row, batch rates and all;
    # v1.782 (row P3g): the GPT-6.2 Sol row, without; v1.783 (row P3h): the GPT-6.2 Astra and GPT-6.1 Terra rows,
    # without
    assert not [i for i, has in found.items() if has and i.startswith("openai/")]


def test_the_note_names_a_tiers_batch_rates():
    data = json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))
    assert data["note"].count("a tier's batch_price_in and batch_price_out are the batch rates its page lists for "
                              "that tier, read on 2026-12-03; ") == 1  # `.` until v1.807 (row CACHE6b), whose clause follows
    assert (data["version"], data["as_of"]) == ("2026.10.29", "2026-10-29")


def test_select_prices_haiku_at_its_tiers_batch_rates_for_a_batchable_task():
    registry = _bundled()
    stats = Stats()
    for model in registry.models:
        stats.add("t", model.id, 98, 100)
    for tokens_in, expected in [(100_000, 0.00505), (100_001, 0.02525025)]:
        task = Task("t", 0.8, expected_input_tokens=tokens_in, expected_output_tokens=200, batchable=True)
        decision = Router(registry, {"t": task}, stats).select("t", "cost_effective")
        [haiku] = [c for c in decision.candidates if c.model_id == HAIKU]
        assert haiku.price_kind == "batch"
        assert haiku.list_cost == pytest.approx(expected, rel=1e-12)


def test_select_prices_grok_at_its_batch_rates_at_and_over_its_threshold():  # 9 v1.780 (row BATCH1j)
    registry = _bundled()
    stats = Stats()
    for model in registry.models:
        stats.add("t", model.id, 98, 100)
    for tokens_in, batchable, kind, expected in [(200_000, True, "batch", 0.32096), (200_001, True, "batch", 0.6419232),
                                                 (200_000, False, None, 0.4012), (200_001, False, None, 0.802404)]:
        task = Task("t", 0.8, expected_input_tokens=tokens_in, expected_output_tokens=200, batchable=batchable)
        decision = Router(registry, {"t": task}, stats).select("t", "cost_effective")
        [grok] = [c for c in decision.candidates if c.model_id == GROK]
        assert grok.price_kind == kind
        assert grok.list_cost == pytest.approx(expected, rel=1e-12)


# --- the spec ----------------------------------------------------------------------------------------------------------

def test_design_and_changelog_state_v1_779():
    design = DESIGN.read_text(encoding="utf-8")
    lines = design.splitlines()
    assert lines[2].startswith("Status: v1.882, 2026-12-09 (v1.882, ")  # v1.779's was second from v1.780 (row BATCH1j)
    assert "; v1.779, " not in lines[2] and lines[2].isascii()  # it left the line at v1.784 (row DOC64), the sixth
    assert lines[2].endswith("(row DEADLINE1b2); earlier versions are in CHANGELOG.md)")  # the oldest clause kept ends it
    four_one = design[design.index("\n### 4.1 "):design.index("\n### 4.2 ")]
    [bullet] = [x for x in four_one.splitlines() if x.startswith("- v1.779 batch rates beside a price tier ")]
    for words in ("`batch_price_in: float | None = None` and then `batch_price_out: float | None = None`",
                  "only when it states them for its base and for every tier",
                  "A cache price still refuses batch rates", "Tests: tests/test_tier_batch_rates.py."):
        assert bullet.count(words) == 1, words
    nine = design[design.index("\n## 9. "):design.index("\n## 10. ")]
    [data] = [x for x in nine.splitlines() if x.startswith("- v1.779 batch rates on a tiered row ")]
    for words in ("`$0.05 / MTok` input and `$0.25 / MTok` output for prompts up to 100,000 tokens",
                  "`$0.25 / MTok` and `$1.25 / MTok` for prompts over 100,000 tokens",
                  "`Batch and Flex prices are 50% lower than Standard`",
                  "`Batch and Flex are priced at 50% of Standard rates`", "row BATCH1j",
                  "a batchable task's four Anthropic rows are weighed at batch rates against the seven OpenAI rows "
                  "and `xai/grok-4.7` at standard rates"):
        assert data.count(words) == 1, words
    assert bullet.isascii() and data.isascii()
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-104].startswith("- v1.779 (2026-12-03): spec, code, data, docs and tests (4.1, 9, row BATCH1h). ")
    assert changelog[-104].isascii() and len(changelog[-104].encode("utf-8")) <= 600  # from v1.780 one from the end


def test_design_and_changelog_state_v1_780():  # row BATCH1j
    design = DESIGN.read_text(encoding="utf-8")
    status = design.splitlines()[2]
    # the clause was second from v1.781 (row P3f), last from v1.784 (row DOC64) and left the line at v1.785 (row
    # BATCH1f), so it is in CHANGELOG.md alone
    assert "; v1.780, " not in status and "(row BATCH1j)" not in status
    assert status.endswith("(row DEADLINE1b2); earlier versions are in CHANGELOG.md)")
    nine = design[design.index("\n## 9. "):design.index("\n## 10. ")]
    [data] = [x for x in nine.splitlines() if x.startswith("- v1.780 batch rates on the `xai/grok-4.7` row ")]
    for words in ('`"batchPriceConfig":{"priceMultiplier":0.8,"label":"Show batch API pricing"}`',
                  '`"batchDiscountPercent":20`', "`Higher context pricing`",
                  "1.60 and 4.80 USD per 1M input and output tokens at the base and 3.20 and 9.60 over 200K",
                  "`batch_price_in` 1.6 and `batch_price_out` 4.8 and its one tier 3.2 and 9.6",
                  "`Batch and Flex prices are 50% lower than Standard`",
                  "`Batch and Flex are priced at 50% of Standard rates`",
                  "lists in its Batch table base batch rates only",
                  "a batchable task's four Anthropic rows and `xai/grok-4.7` are weighed at batch rates against the "
                  "seven OpenAI rows at standard rates", "Tests: tests/test_tier_batch_rates.py."):
        assert data.count(words) == 1, words
    assert data.isascii()
    assert nine.index("- v1.779 batch rates on a tiered row ") < nine.index("- v1.780 batch rates on the ")
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-103].startswith("- v1.780 (2026-12-03): data, docs and tests (9, row BATCH1j). ")
    assert changelog[-103].isascii() and len(changelog[-103].encode("utf-8")) <= 600
