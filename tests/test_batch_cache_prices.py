"""DESIGN 4.1 and 5.2 v1.806 (row CACHE6, part CACHE6a): a batch call's cache prices.

`Model.batch_price_cached_in` and `Model.batch_price_cache_write` are USD per 1M input tokens that a call sent to the
model's batch endpoint pays for a cached read and a cache write. v1.765 refused batch rates beside a cache price, since
what a batch call pays for those tokens was not stated; from v1.806 a model with batch rates may hold a cache price when
it states the batch price of each one it holds, and a batch cache price never stands alone. `Model.cost(...,
batch=True)` and the router's breakdown pay them; a standard-rate cost, and every model without them, keep their bits.
No bundled row held a cache price in v1.806; from v1.807 (row CACHE6b, tests/test_bundled_cache_prices.py) the four
untiered Anthropic rows hold both kinds, and without cache counts every decision, README transcript and evidence file
keeps its bytes.
"""

import dataclasses
import json
import math
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Model, PriceTier, Registry, Router, Stats, Task

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"

# the Anthropic page's Claude Opus 5.5 prices, read 2026-12-04: input 4, output 20, batch 2 and 10, a cache hit 0.20,
# a 5-minute cache write 5, and the batch cache prices at its stated 50 percent batch discount, 0.10 and 2.50
FULL = dict(batch_price_in=2.0, batch_price_out=10.0, price_cached_in=0.2, price_cache_write=5.0,
            batch_price_cached_in=0.1, batch_price_cache_write=2.5)


def model(**extra):
    return Model("v/m", "v", 4.0, 20.0, 1_000_000, **extra)


# --- the fields ---------------------------------------------------------------------------------------------------

def test_the_two_prices_are_the_last_fields_and_default_to_not_stated():
    names = [f.name for f in dataclasses.fields(Model)]
    assert names[-3:] == ["max_input_tokens", "batch_price_cached_in", "batch_price_cache_write"]
    plain = Model("v/m", "v", 1.0, 2.0, 100_000)
    assert (plain.batch_price_cached_in, plain.batch_price_cache_write) == (None, None)
    assert list(dataclasses.asdict(plain))[-2:] == ["batch_price_cached_in", "batch_price_cache_write"]


def test_a_model_with_batch_rates_holds_cache_prices_beside_their_batch_prices():
    m = model(**{**FULL, "batch_price_cache_write": 3})
    assert (m.price_cached_in, m.price_cache_write, m.batch_price_cached_in, m.batch_price_cache_write) == (
        0.2, 5.0, 0.1, 3.0)
    assert type(m.batch_price_cache_write) is float
    reads = model(batch_price_in=2.0, batch_price_out=10.0, price_cached_in=0.2, batch_price_cached_in=0)
    assert (reads.price_cache_write, reads.batch_price_cache_write, reads.batch_price_cached_in) == (None, None, 0.0)


@pytest.mark.parametrize("name", ["batch_price_cached_in", "batch_price_cache_write"])
@pytest.mark.parametrize("bad", ["0.1", True, False, -0.01, float("nan"), float("inf"), 10 ** 400, [0.1]])
def test_a_bad_value_raises_naming_the_field(name, bad):
    with pytest.raises(ValueError) as caught:
        model(**{**FULL, name: bad})
    assert str(caught.value) == f"{name} must be None or a finite number >= 0, got {bad!r}"


@pytest.mark.parametrize("cache,name,kind", [
    ("price_cached_in", "batch_price_cached_in", "cached reads"),
    ("price_cache_write", "batch_price_cache_write", "cache writes"),
])
def test_a_cache_price_beside_batch_rates_states_its_batch_price(cache, name, kind):
    with pytest.raises(ValueError) as caught:
        model(**{**FULL, name: None})
    assert str(caught.value) == (f"a model with batch rates and {cache} states {name} too: what a batch call pays "
                                 f"for its {kind} is not otherwise stated")
    alone = {"batch_price_in": 2.0, "batch_price_out": 10.0, cache: FULL[cache]}
    with pytest.raises(ValueError) as caught:
        model(**alone)
    assert f"states {name} too" in str(caught.value)


@pytest.mark.parametrize("cache,name", [("price_cached_in", "batch_price_cached_in"),
                                        ("price_cache_write", "batch_price_cache_write")])
def test_a_batch_cache_price_never_stands_alone(cache, name):
    without_cache = {k: v for k, v in FULL.items() if k != cache}
    with pytest.raises(ValueError) as caught:
        model(**without_cache)
    assert str(caught.value) == (f"{name} needs {cache} and batch rates, got {cache}=None and "
                                 "batch_price_in=2.0")
    without_batch = {k: v for k, v in FULL.items() if not k.startswith("batch_price_") or k == name}
    without_batch[cache] = FULL[cache]
    with pytest.raises(ValueError) as caught:
        model(**without_batch)
    assert str(caught.value) == (f"{name} needs {cache} and batch rates, got {cache}={FULL[cache]!r} and "
                                 "batch_price_in=None")


def test_a_tiered_model_takes_no_batch_cache_price():
    tier = PriceTier(100_000, 0.5, 2.5, 0.25, 1.25)
    with pytest.raises(ValueError) as caught:  # its cache price is refused first (4.1 v1.587), so its batch one is alone
        Model("v/t", "v", 0.1, 0.5, 1_000_000, price_tiers=(tier,), batch_price_in=0.05, batch_price_out=0.25,
              batch_price_cached_in=0.005)
    assert str(caught.value) == ("batch_price_cached_in needs price_cached_in and batch rates, got "
                                 "price_cached_in=None and batch_price_in=0.05")
    with pytest.raises(ValueError, match="a model with price_tiers takes no price_cached_in"):
        Model("v/t", "v", 0.1, 0.5, 1_000_000, price_tiers=(tier,), batch_price_in=0.05, batch_price_out=0.25,
              price_cached_in=0.01, batch_price_cached_in=0.005)


# --- Model.cost ---------------------------------------------------------------------------------------------------

def test_a_batch_call_pays_the_batch_cache_prices():
    m = model(**FULL)
    # 10,000 input tokens, 6,000 of them cached reads and 2,000 cache writes, and 1,000 output tokens
    batch = (2000 * 2.0 + 6000 * 0.1 + 2000 * 2.5 + 1000 * 10.0) / 1_000_000
    assert batch == pytest.approx(0.0196, rel=1e-12)
    assert m.cost(10_000, 1000, cached_input_tokens=6000, cache_write_tokens=2000, batch=True) == batch
    standard = (2000 * 4.0 + 6000 * 0.2 + 2000 * 5.0 + 1000 * 20.0) / 1_000_000
    assert standard == pytest.approx(0.0392, rel=1e-12)
    assert m.cost(10_000, 1000, cached_input_tokens=6000, cache_write_tokens=2000) == standard
    assert m.cost(10_000, 1000, batch=True) == (10_000 * 2.0 + 1000 * 10.0) / 1_000_000


def test_a_kind_without_a_cache_price_pays_batch_price_in_on_a_batch_call():
    reads = model(batch_price_in=2.0, batch_price_out=10.0, price_cached_in=0.2, batch_price_cached_in=0.1)
    assert reads.cost(10_000, 1000, cached_input_tokens=6000, cache_write_tokens=2000, batch=True) == (
        (2000 * 2.0 + 6000 * 0.1 + 2000 * 2.0 + 1000 * 10.0) / 1_000_000)
    writes = model(batch_price_in=2.0, batch_price_out=10.0, price_cache_write=5.0, batch_price_cache_write=2.5)
    assert writes.cost(10_000, 1000, cached_input_tokens=6000, cache_write_tokens=2000, batch=True) == (
        (2000 * 2.0 + 6000 * 2.0 + 2000 * 2.5 + 1000 * 10.0) / 1_000_000)


def test_without_batch_rates_a_batch_call_keeps_the_standard_cache_prices():
    m = model(price_cached_in=0.2, price_cache_write=5.0)
    assert m.cost(10_000, 1000, cached_input_tokens=6000, cache_write_tokens=2000, batch=True) == (
        m.cost(10_000, 1000, cached_input_tokens=6000, cache_write_tokens=2000))


# --- Registry.load ------------------------------------------------------------------------------------------------

def _row(**extra):
    return {"id": "v/m", "family": "v", "price_in": 4, "price_out": 20, "context_window": 1_000_000, **extra}


def _load(tmp_path, *rows):
    path = tmp_path / "models.json"
    path.write_text(json.dumps({"models": list(rows)}), encoding="utf-8")
    return Registry.load(path), path


def test_load_reads_both_keys_and_variants_keep_them(tmp_path):
    registry, _ = _load(tmp_path, _row(**FULL, variants={"short": {"items_per_call": 1}}))
    m = registry.get("v/m")
    assert (m.batch_price_cached_in, m.batch_price_cache_write) == (0.1, 2.5)
    v = registry.get("v/m@short")
    assert (v.batch_price_cached_in, v.batch_price_cache_write) == (0.1, 2.5)
    assert v.cost(10_000, 1000, cached_input_tokens=6000, cache_write_tokens=2000, batch=True) == pytest.approx(
        0.0196, rel=1e-12)


def test_an_absent_or_null_key_is_none_and_a_string_raises_naming_the_file(tmp_path):
    registry, _ = _load(tmp_path, _row(batch_price_cached_in=None))
    assert (registry.get("v/m").batch_price_cached_in, registry.get("v/m").batch_price_cache_write) == (None, None)
    with pytest.raises(ValueError) as caught:
        _load(tmp_path, _row(**{**FULL, "batch_price_cached_in": "0.1"}))
    assert str(tmp_path / "models.json") in str(caught.value)
    assert "batch_price_cached_in must be None or a finite number >= 0, got '0.1'" in str(caught.value)
    with pytest.raises(ValueError, match="states batch_price_cache_write too"):
        _load(tmp_path, _row(**{k: v for k, v in FULL.items() if k != "batch_price_cache_write"}))


def test_a_fine_tune_row_takes_neither_from_its_base_row(tmp_path):
    tuned = {"id": "v/tuned", "base_model": "v/m", "price_in": 4, "price_out": 20, "context_window": 1_000_000}
    registry, _ = _load(tmp_path, _row(**FULL), tuned)
    t = registry.get("v/tuned")
    assert (t.price_cached_in, t.batch_price_cached_in, t.batch_price_cache_write) == (None, None, None)


def test_a_model_written_by_asdict_loads_back_as_itself(tmp_path):
    m = model(**FULL)
    row = dataclasses.asdict(m)
    registry, _ = _load(tmp_path, row)
    assert registry.get("v/m") == m


def test_only_the_four_untiered_anthropic_rows_hold_a_batch_cache_price():  # `test_no_bundled_row_...` until v1.807
    rows = json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))["models"]
    # none to v1.806; from 9 v1.807 (row CACHE6b, tests/test_bundled_cache_prices.py) these four rows hold both
    assert [row["id"] for row in rows if any(key in row for key in ("batch_price_cached_in", "batch_price_cache_write"))
            ] == ["anthropic/claude-opus-5.5", "anthropic/claude-sonnet-5.5", "anthropic/claude-fable-5.1",
                  "anthropic/claude-fable-5.2"]


# --- 5.2 v1.806: a batch route's price ------------------------------------------------------------------------------

def test_a_batch_candidate_pays_its_measured_cache_counts_at_the_batch_cache_prices():
    a = Model("f/a", "fa", 4.0, 20.0, 100_000, **FULL)
    b = Model("f/b", "fb", 1.0, 5.0, 100_000)
    stats = Stats()  # mean 2,000 input and 100 output tokens a call, 1,500 cached reads and 300 cache writes
    stats.add("t", "f/a", 95, 100, input_tokens=200_000, output_tokens=10_000, cached_input_tokens=150_000,
              cache_write_tokens=30_000, cached_trials=100, cache_write_trials=100)
    stats.add("t", "f/b", 98, 100)
    router = Router(Registry([a, b]), {"t": Task("t", 0.8, batchable=True)}, stats)
    c = next(c for c in router.select("t", "cost_effective").candidates if c.model_id == "f/a")
    parts = (200 * 2.0 / 1e6, 1500 * 0.1 / 1e6, 300 * 2.5 / 1e6, 100 * 10.0 / 1e6)
    assert c.price_kind == "batch" and c.cache_price_unknown == ()
    assert c.cost_breakdown == pytest.approx(parts, rel=1e-12)
    assert c.list_cost == pytest.approx(math.fsum(parts), rel=1e-12) == pytest.approx(0.002300, rel=1e-12)
    plain = Router(Registry([a, b]), {"t": Task("t", 0.8)}, stats)
    s = next(c for c in plain.select("t", "cost_effective").candidates if c.model_id == "f/a")
    assert s.list_cost == pytest.approx((200 * 4.0 + 1500 * 0.2 + 300 * 5.0 + 100 * 20.0) / 1e6, rel=1e-12)


# --- the spec -----------------------------------------------------------------------------------------------------

def _bullet(prefix):
    [line] = [line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith(prefix)]
    return line


def test_design_4_1_and_5_2_state_v1_806():
    b41 = _bullet("- v1.806 batch cache prices (row CACHE6, part CACHE6a; 5.2 v1.806): ")
    for words in ("amends v1.765's refusal of batch rates on a model with `price_cached_in` or `price_cache_write`",
                  "`batch_price_cached_in: float | None = None` and then `batch_price_cache_write: float | None = None`",
                  "`stack with other pricing modifiers, including the Batch API discount`",
                  "raises `ValueError` naming both fields", "so a batch cache price never stands alone",
                  "`dataclasses.asdict(model)` gains them as its last two keys",
                  "a fine-tune row takes neither from its base row",
                  # `gain both kinds in row CACHE6b` until v1.807 (row CACHE6b, 9 v1.807)
                  "the four untiered Anthropic rows hold both kinds from v1.807 (9 v1.807, row CACHE6b)"):
        assert b41.count(words) == 1, words
    b52 = _bullet("- v1.806 batch cache prices (row CACHE6, part CACHE6a; 4.1 v1.806): ")
    assert b52.startswith(b52[:60]) and "amends v1.767's sentence" in b52
    assert "whose `math.fsum` is still its `list_cost` within a relative 1e-12" in b52
    for line in (b41, b52):
        assert line.isascii() and "\u2013" not in line and "\u2014" not in line


def test_the_changelog_line_holds_v1_806_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_line_and_the_status_clause until row T131b (at v1.1134, review iter-1125
    # should-fix 1)
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-399].startswith("- v1.806 (2026-12-04): spec, code and tests (4.1, 5.2, row CACHE6, part CACHE6a). ")
    assert changelog[-399].isascii() and len(changelog[-399].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.806 ") for line in changelog) == 1
    status = DESIGN.read_text(encoding="utf-8").splitlines()[2]
    # it led the line at v1.806, was second from v1.807 (row CACHE6b), third from v1.808 (row T87), fourth from
    # v1.809 (row T91) and fifth, the last, from v1.810 (row BUDGET3a), where v1.805's clause left the line; its own
    # clause left the line at v1.811 (row BUDGET3b), its CHANGELOG line staying
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.806, " not in status and "(row CACHE6a)" not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
