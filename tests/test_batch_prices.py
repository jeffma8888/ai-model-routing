"""DESIGN 4.1 v1.765 (row BATCH1a, the first part of BATCH1): a model's batch rates in the registry and in `Model.cost`.

`Model.batch_price_in` and `Model.batch_price_out` are USD per 1M input and output tokens that a vendor charges a call
sent to its batch endpoint, answered later rather than at once, both set or neither, `None` meaning no batch rate is
stated. Not in this version: batch rates beside `price_tiers`, a cache price or a `self_hosted` basis. `Model.cost(...,
batch=True)` prices a call at them, and a model without them keeps its standard rates. Nothing in the package passes
`batch=True` yet, so every route, record, report, evidence file and README transcript keeps its bytes; row BATCH1b gives
a task `batchable`.
"""

import dataclasses
import hashlib
import json
import re
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Model, PriceTier, Registry
from test_readme_trim import GROWN_V1_765, README_SHA256_V1_764, without_v1_765

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "model_routing"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"


def batched(**extra):
    return Model("v/b", "v", 2.0, 8.0, 100_000, **dict({"batch_price_in": 1.25, "batch_price_out": 5.0}, **extra))


def _load(tmp_path, rows):
    path = tmp_path / "models.json"
    path.write_text(json.dumps({"models": rows}), encoding="utf-8")
    return Registry.load(path)


def _row(model_id, **extra):
    return dict({"id": model_id, "family": "v", "price_in": 2.0, "price_out": 8.0, "context_window": 100_000}, **extra)


# The reasons each refusal gives, the parenthetical of DESIGN 4.1 v1.765's batch-rates bullet word for word (row T66)
TIERS_REASON = "one pair of rates cannot state a long prompt's batch price"
CACHE_REASON = "how a batch call's cached reads and writes are priced is not stated"
SELF_HOSTED_REASON = "its hour costs the same whenever a call is answered"


# --- the fields -----------------------------------------------------------------------------------------------

def test_the_two_rates_are_the_last_fields_and_default_to_not_stated():
    names = [f.name for f in dataclasses.fields(Model)]
    assert names[-3:] == ["price_as_of", "batch_price_in", "batch_price_out"]
    plain = Model("v/m", "v", 1.0, 2.0, 100_000)
    assert (plain.batch_price_in, plain.batch_price_out) == (None, None)
    assert list(dataclasses.asdict(plain))[-2:] == ["batch_price_in", "batch_price_out"]


def test_a_batch_rate_is_stored_as_a_float():
    model = Model("v/m", "v", 2, 8, 100_000, batch_price_in=1, batch_price_out=0)
    assert (model.batch_price_in, model.batch_price_out) == (1.0, 0.0)
    assert type(model.batch_price_in) is float and type(model.batch_price_out) is float
    assert batched().batch_price_in == 1.25


@pytest.mark.parametrize("given", [{"batch_price_in": 1.0}, {"batch_price_out": 4.0}, {"batch_price_in": "0.5"},
                                   {"batch_price_out": True}, {"batch_price_in": -0.5}])
def test_one_rate_without_the_other_names_both(given):
    # "one without the other raises ValueError naming both", whatever the lone value: so the pair check runs before
    # each value's, and an invalid lone value gets the message naming both, which names its field too (row T66)
    with pytest.raises(ValueError, match="batch_price_in and batch_price_out are set together or not at all"):
        Model("v/m", "v", 2.0, 8.0, 100_000, **given)


@pytest.mark.parametrize("name", ["batch_price_in", "batch_price_out"])
@pytest.mark.parametrize("value", [-0.5, float("nan"), float("inf"), "0.5", True, 10 ** 400])
def test_an_invalid_rate_names_its_field(name, value):
    rates = {"batch_price_in": 1.0, "batch_price_out": 4.0}
    rates[name] = value
    with pytest.raises(ValueError, match=name):
        Model("v/m", "v", 2.0, 8.0, 100_000, **rates)


@pytest.mark.parametrize("extra,head,reason", [
    ({"price_tiers": (PriceTier(50_000, 4.0, 16.0),)}, "a model with price_tiers", TIERS_REASON),
    ({"price_cached_in": 0.2}, "a model with a cache price", CACHE_REASON),
    ({"price_cache_write": 2.5}, "a model with a cache price", CACHE_REASON),
])
def test_batch_rates_beside_tiers_or_a_cache_price_are_not_in_this_version(extra, head, reason):
    with pytest.raises(ValueError) as caught:
        batched(**extra)
    assert str(caught.value) == f"{head} takes no batch_price_in in this version: {reason}"


def test_a_self_hosted_model_takes_no_batch_rate():
    with pytest.raises(ValueError, match="self_hosted model takes no batch_price_in") as caught:
        Model("v/s", "v", 2.0, 8.0, 100_000, pricing_basis="self_hosted", batch_price_in=1.0, batch_price_out=4.0)
    assert str(caught.value).endswith(f": {SELF_HOSTED_REASON}")


def test_each_refusal_reason_is_the_specs():
    text = DESIGN.read_text(encoding="utf-8")
    bullet = next(line for line in text.splitlines() if line.startswith("- v1.765 batch rates "))
    for field, reason in [("`price_tiers`", TIERS_REASON), ("`price_cached_in` or `price_cache_write`", CACHE_REASON),
                          ("`self_hosted` model", SELF_HOSTED_REASON)]:
        assert bullet.count(f"{field} ({reason})") == 1, reason


# --- Model.cost -------------------------------------------------------------------------------------------------

def test_cost_with_batch_true_pays_the_batch_rates():
    model = batched()
    assert model.cost(1000, 200) == (1000 * 2.0 + 200 * 8.0) / 1_000_000 == 3600 / 1_000_000
    assert model.cost(1000, 200, batch=False) == 3600 / 1_000_000
    assert model.cost(1000, 200, batch=True) == (1000 * 1.25 + 200 * 5.0) / 1_000_000 == 2250 / 1_000_000


@pytest.mark.parametrize("rates,want", [
    ({"batch_price_in": 0, "batch_price_out": 5.0}, 1000),  # 1000 * 0 + 200 * 5.0
    ({"batch_price_in": 1.25, "batch_price_out": 0}, 1250),  # 1000 * 1.25 + 200 * 0
    ({"batch_price_in": 0.0, "batch_price_out": 0.0}, 0),
], ids=["in-zero", "out-zero", "both-zero"])
def test_a_batch_rate_of_zero_is_a_rate(rates, want):
    # 4.1 v1.765 allows a rate of 0 (`>= 0`); it is stated, so batch=True pays it, never the standard 2.0 and 8.0
    # (3600 per 1M here), as a truthiness test in place of `is not None` would (row T66)
    model = Model("v/z", "v", 2.0, 8.0, 100_000, **rates)
    assert model.cost(1000, 200, batch=True) == want / 1_000_000
    assert model.cost(1000, 200, cached_input_tokens=400, cache_write_tokens=100, batch=True) == want / 1_000_000
    assert model.cost(1000, 200) == 3600 / 1_000_000


def test_a_batch_calls_cached_reads_and_writes_pay_the_batch_input_rate():
    model = batched()
    # 500 uncached, 400 cached reads and 100 cache writes, each at 1.25 per 1M, and 200 outputs at 5.0
    assert model.cost(1000, 200, cached_input_tokens=400, cache_write_tokens=100, batch=True) == 2250 / 1_000_000
    assert model.cost(1000, 200, cached_input_tokens=400, cache_write_tokens=100) == 3600 / 1_000_000
    with pytest.raises(ValueError, match="cached_input_tokens"):
        model.cost(100, 10, cached_input_tokens=200, batch=True)  # v1.587's count checks hold
    with pytest.raises(ValueError, match="cache_write_tokens"):
        model.cost(100, 10, cache_write_tokens=-1, batch=True)


@pytest.mark.parametrize("model", [
    Model("v/p", "v", 2.0, 8.0, 100_000),
    Model("v/t", "v", 2.0, 8.0, 100_000, price_tiers=(PriceTier(1000, 4.0, 16.0),)),
    Model("v/c", "v", 2.0, 8.0, 100_000, price_cached_in=0.2, price_cache_write=2.5),
], ids=["plain", "tiered", "cached"])
def test_a_model_without_batch_rates_keeps_its_standard_ones(model):
    for args, counts in [((1000, 200), {}), ((2000, 300), {}), ((2000, 300), {"cached_input_tokens": 600,
                                                                               "cache_write_tokens": 100})]:
        assert model.cost(*args, batch=True, **counts) == model.cost(*args, **counts)
    assert model.cost(2000, 300, batch=True) == model.cost(2000, 300, batch=False)


@pytest.mark.parametrize("value", [1, 0, None, "true", 1.0])
def test_batch_is_a_bool(value):
    for model in (batched(), Model("v/p", "v", 2.0, 8.0, 100_000)):
        with pytest.raises(ValueError, match="batch must be a bool"):
            model.cost(1000, 200, batch=value)


def test_base_cost_stays_at_the_standard_rates():
    assert batched().base_cost(1000, 200) == 3600 / 1_000_000


# --- Registry.load ------------------------------------------------------------------------------------------------

def test_load_reads_both_rates(tmp_path):
    registry = _load(tmp_path, [_row("v/b", batch_price_in=1.25, batch_price_out=5),
                                _row("v/a"), _row("v/n", batch_price_in=None, batch_price_out=None)])
    model = registry.get("v/b")
    assert (model.batch_price_in, model.batch_price_out) == (1.25, 5.0)
    assert type(model.batch_price_out) is float
    for name in ("v/a", "v/n"):
        assert (registry.get(name).batch_price_in, registry.get(name).batch_price_out) == (None, None)


@pytest.mark.parametrize("extra,phrase", [
    ({"batch_price_in": "0.5", "batch_price_out": 4.0}, "batch_price_in"),
    ({"batch_price_in": 1.0, "batch_price_out": True}, "batch_price_out"),
    ({"batch_price_in": 1.0}, "batch_price_in and batch_price_out"),
    ({"batch_price_out": 4.0, "batch_price_in": None}, "batch_price_in and batch_price_out"),
    ({"batch_price_in": "0.5"}, "batch_price_in and batch_price_out"),
])
def test_load_passes_each_value_as_it_is_and_names_the_file(tmp_path, extra, phrase):
    with pytest.raises(ValueError, match=phrase) as caught:
        _load(tmp_path, [_row("v/b", **extra)])
    assert str(tmp_path / "models.json") in str(caught.value)


@pytest.mark.parametrize("extra", [{"batch_price_in": None}, {"batch_price_out": 4.0}])
def test_a_self_hosted_row_holding_either_key_raises(tmp_path, extra):
    row = {"id": "v/s", "family": "v", "context_window": 100_000, "pricing_basis": "self_hosted", "usd_per_hour": 10,
           "tokens_per_hour_in": 36_000_000, "tokens_per_hour_out": 2_000_000, "utilization": 0.5,
           "input_cost_share": 0.5, **extra}
    with pytest.raises(ValueError, match="self_hosted row takes no batch_price"):
        _load(tmp_path, [row])


def test_a_rows_variants_keep_both_rates(tmp_path):
    registry = _load(tmp_path, [_row("v/b", batch_price_in=1.25, batch_price_out=5.0,
                                     variants={"lean": {"harness": "agent 2"}})])
    lean = registry.get("v/b@lean")
    assert (lean.batch_price_in, lean.batch_price_out) == (1.25, 5.0)


def test_a_model_written_by_asdict_loads_back_as_itself(tmp_path):
    made = [batched(), Model("v/p", "v", 2.0, 8.0, 100_000)]
    back = _load(tmp_path, [dataclasses.asdict(m) for m in made])
    assert list(back.models) == made


def test_the_bundled_registry_states_no_batch_rate_in_this_version():
    for model in Registry.load(DATA_DIR / "models.json").models:  # row BATCH1c reads the vendor pages
        assert (model.batch_price_in, model.batch_price_out) == (None, None)


def test_no_package_module_but_the_registry_names_a_batch_rate_or_passes_batch():
    named = sorted(p.name for p in PACKAGE.glob("*.py") if "batch_price" in p.read_text(encoding="utf-8"))
    assert named == ["registry.py"]
    for path in PACKAGE.glob("*.py"):  # the registry's docstrings name the keyword; no other module passes it
        if path.name != "registry.py":
            assert not re.search(r"batch\s*=\s*True", path.read_text(encoding="utf-8")), path.name


def test_the_readme_less_the_package_line_has_v1_764s_bytes():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    lines = sum(len(p.read_bytes().split(b"\n")) - 1 for p in PACKAGE.glob("*.py"))
    assert lines > 11_111  # past the band `about 10,000` allows, so the package line says `about 11,000`
    assert GROWN_V1_765 == 0 and text.count("about 11,000 lines") == 1
    assert hashlib.sha256(without_v1_765(text).encode("utf-8")).hexdigest() == README_SHA256_V1_764


# --- the spec -----------------------------------------------------------------------------------------------------

def _section(text, head, nxt):
    return text[text.index(head):text.index(nxt)]


def test_design_4_1_states_v1_765():
    text = DESIGN.read_text(encoding="utf-8")
    four_one = _section(text, "### 4.1 Model and Registry", "### 4.2 Task")
    assert four_one.count("\n- v1.765 ") == 3
    for phrase in ["`Model` gains two last fields after `price_as_of`, `batch_price_in: float | None = None` and then "
                   "`batch_price_out: float | None = None`", "Both are set or neither", "`self_hosted` model (its hour",
                   "`price_tiers` (one pair of rates", "`price_cached_in` or `price_cache_write` (how a batch call's",
                   "cache_write_tokens=0, batch=False)`", "`batch_price_in` on every input token", "`Model.base_cost` stays",
                   "Nothing in this version passes `batch=True`", "row BATCH1b", "`Registry.load` reads the optional "
                   "`batch_price_in` and `batch_price_out` keys", "whatever its value, raises", "row BATCH1c",
                   "Docs: README's package line says `about 11,000 lines`, since model_routing/*.py is 11,133 lines",
                   "Tests: tests/test_batch_prices.py."]:
        assert four_one.count(phrase) == 1, phrase
    assert four_one.rstrip().endswith("Tests: tests/test_batch_prices.py.")


def test_the_changelog_ends_with_v1_765_and_the_status_line_leads_with_it():
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-1].startswith("- v1.765 (2026-12-01): spec, code, docs and tests (4.1, row BATCH1a, the first "
                                    "part of BATCH1). ")
    assert changelog[-1].endswith("README's package line says `about 11,000 lines`.")
    assert len(changelog[-1].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.765 ") for line in changelog) == 1
    status = DESIGN.read_text(encoding="utf-8").splitlines()[2]
    assert status.startswith("Status: v1.765, 2026-12-01 (v1.765, spec, code, docs and tests: `Model` gains "
                             "`batch_price_in` and `batch_price_out`")
    assert status.count("and README's package line says `about 11,000 lines` (row BATCH1a); ") == 1
    assert "about 11,000 lines you can read" in (ROOT / "README.md").read_text(encoding="utf-8")
    assert status.count("(row BATCH1a); v1.764, spec and tests: ") == 1
    assert status.endswith("(row T64); earlier versions are in CHANGELOG.md)") and "(row CHAIN9)" not in status
