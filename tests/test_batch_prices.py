"""DESIGN 4.1 v1.765 (row BATCH1a, the first part of BATCH1): a model's batch rates in the registry and in `Model.cost`.

`Model.batch_price_in` and `Model.batch_price_out` are USD per 1M input and output tokens that a vendor charges a call
sent to its batch endpoint, answered later rather than at once, both set or neither, `None` meaning no batch rate is
stated. Not in this version: batch rates beside `price_tiers` or a cache price. Batch rates on a `self_hosted` basis
are refused by the basis, not deferred (v1.766). `Model.cost(..., batch=True)` prices a call at them, and a model
without them keeps its standard rates. Nothing in the package passes `batch=True` yet, so every route, record, report,
evidence file and README transcript keeps its bytes; row BATCH1b gives a task `batchable`.

DESIGN 4.1 v1.766 (row DOC63, review iter-637 should-fix 3, nits 1 and 2): a fine-tune row takes neither batch rate
from its base row, as it takes no `price_in` or `price_out` from it; the `self_hosted` refusal stands outside `Not in
this version` and its message holds no `in this version`; the cache refusal's reason is that whether a cache price
applies on top of a batch rate is not stated, in the spec and the message.

From DESIGN 5.2 v1.767 (row BATCH1b) `select` passes `batch=True` for a batchable task under `cost_effective`
(tests/test_batchable_tasks.py), so the router is the one module beside the registry that names a batch rate.
"""

import dataclasses
import hashlib
import json
import re
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Model, PriceTier, Registry
from test_readme_trim import GROWN_V1_765, README_SHA256_V1_764, without_v1_765, without_v1_850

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


# The reasons each refusal gives, the parenthetical of DESIGN 4.1 v1.765's batch-rates bullet word for word (row T66;
# the cache reason reworded at v1.766, row DOC63)
TIERS_REASON = "one pair of rates cannot state a long prompt's batch price"
CACHE_REASON = "whether a cache price applies on top of a batch rate is not stated"
SELF_HOSTED_REASON = "its hour costs the same whenever a call is answered"


# --- the fields -----------------------------------------------------------------------------------------------

def test_the_two_rates_are_the_last_fields_and_default_to_not_stated():
    names = [f.name for f in dataclasses.fields(Model)]
    # each index below one further from v1.805 (row FIT2), which adds max_input_tokens as the last field
    # each index from the end two further from v1.806 (row CACHE6a), which adds two last fields
    assert names[-8:-5] == ["price_as_of", "batch_price_in", "batch_price_out"]  # v1.789 adds the two rate limits after them
    plain = Model("v/m", "v", 1.0, 2.0, 100_000)
    assert (plain.batch_price_in, plain.batch_price_out) == (None, None)
    assert list(dataclasses.asdict(plain))[-7:-5] == ["batch_price_in", "batch_price_out"]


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


@pytest.mark.parametrize("extra,name,kind", [
    ({"price_cached_in": 0.2}, "batch_price_cached_in", "cached reads"),
    ({"price_cache_write": 2.5}, "batch_price_cache_write", "cache writes"),
])
def test_batch_rates_beside_a_cache_price_alone_raise_naming_its_batch_price(extra, name, kind):
    # until v1.806 the message was f"a model with a cache price takes no batch_price_in in this version: {CACHE_REASON}";
    # 4.1 v1.806 (row CACHE6a) lets such a model state its batch cache price (tests/test_batch_cache_prices.py)
    [cache] = extra
    with pytest.raises(ValueError) as caught:
        batched(**extra)
    assert str(caught.value) == (f"a model with batch rates and {cache} states {name} too: what a batch call pays for "
                                 f"its {kind} is not otherwise stated")


def test_from_v1_779_batch_rates_beside_a_tier_with_none_name_the_tier():
    # 4.1 v1.779 (row BATCH1h) lifts v1.765's tiers refusal: a tiered model takes batch rates on its base and every
    # tier (tests/test_tier_batch_rates.py), so base rates beside a tier with none raise naming that tier
    with pytest.raises(ValueError) as caught:
        batched(price_tiers=(PriceTier(50_000, 4.0, 16.0),))
    assert str(caught.value) == ("the model states batch_price_in and the tier above 50000 states none: a batch call "
                                 "over that threshold would have no stated rate")


def test_a_self_hosted_model_takes_no_batch_rate():
    with pytest.raises(ValueError, match="self_hosted model takes no batch_price_in") as caught:
        Model("v/s", "v", 2.0, 8.0, 100_000, pricing_basis="self_hosted", batch_price_in=1.0, batch_price_out=4.0)
    assert str(caught.value).endswith(f": {SELF_HOSTED_REASON}")
    assert "in this version" not in str(caught.value)  # v1.766 (row DOC63): its basis refuses it, no version defers it


def test_each_refusal_reason_is_the_specs():
    text = DESIGN.read_text(encoding="utf-8")
    bullet = next(line for line in text.splitlines() if line.startswith("- v1.765 batch rates "))
    for field, reason in [("`price_tiers`", TIERS_REASON), ("`price_cached_in` or `price_cache_write`", CACHE_REASON),
                          ("`self_hosted` model", SELF_HOSTED_REASON)]:
        assert bullet.count(f"{field} ({reason})") == 1, reason
    # v1.766 (row DOC63): the deferred refusals are the sentence that opens `Not in this version`; the self_hosted one
    # is the next sentence, which says no version defers it
    [deferred] = [part for part in bullet.split(". ") if part.startswith("Not in this version")]
    assert TIERS_REASON in deferred and CACHE_REASON in deferred and "self_hosted" not in deferred
    after = bullet.split(deferred + ". ", 1)[1]
    assert after.startswith(f"Batch rates on a `self_hosted` model ({SELF_HOSTED_REASON}) raise `ValueError` at "
                            "construction naming the field as well, a refusal its basis makes rather than one this "
                            "version defers, so its message holds no `in this version` (v1.766, row DOC63). ")
    assert bullet.count("in this version") == 2 and "how a batch call's cached reads" not in text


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
    with pytest.raises(ValueError, match="self_hosted row takes no batch_price") as caught:
        _load(tmp_path, [row])
    # v1.766 (row DOC63), as the construction message: its basis refuses it, so the row-level message ends with the
    # basis's reason and holds no `in this version` (row T69, review iter-641 nit 1)
    [key] = extra
    assert str(caught.value).endswith(f": a self_hosted row takes no {key}: {SELF_HOSTED_REASON}")
    assert "in this version" not in str(caught.value)


def test_a_fine_tune_row_takes_no_batch_rate_from_its_base_row(tmp_path):
    # 4.1 v1.766 (row DOC63): as it takes no price_in or price_out from it; v/ft's base row comes after it, as v1.582
    # allows, and v/late's before it, so a load that defaulted a fine-tune row's rates to an already-built base model's
    # fails on v/late, and one that took them from the rows_by_id pre-pass fails on both (row T69, review iter-641
    # should-fix 1)
    registry = _load(tmp_path, [
        {"id": "v/ft", "base_model": "v/b", "price_in": 3.0, "price_out": 12.0, "context_window": 100_000,
         "variants": {"lean": {"harness": "agent 2"}}},
        _row("v/b", batch_price_in=1.25, batch_price_out=5.0),
        {"id": "v/late", "base_model": "v/b", "price_in": 3.0, "price_out": 12.0, "context_window": 100_000,
         "variants": {"lean": {"harness": "agent 2"}}},
        _row("v/own", base_model="v/b", price_in=3.0, price_out=12.0, batch_price_in=1.5, batch_price_out=6.0,
             variants={"lean": {"harness": "agent 2"}}),
    ])
    base, ft, late, own = (registry.get(name) for name in ("v/b", "v/ft", "v/late", "v/own"))
    ids = [model.id for model in registry.models]
    assert ids.index("v/ft") < ids.index("v/b") < ids.index("v/late")  # the two row orders, in file order
    assert (ft.family, late.family) == ("v", "v")  # each takes its base row's family, v1.582
    assert (ft.base_model, late.base_model, own.base_model) == ("v/b", "v/b", "v/b")  # fine-tunes of the base
    assert (base.batch_price_in, base.batch_price_out) == (1.25, 5.0)
    for model in (ft, registry.get("v/ft@lean"), late, registry.get("v/late@lean")):  # each states none, so it keeps
        assert (model.batch_price_in, model.batch_price_out) == (None, None)  # its own standard rates
        assert model.cost(1000, 200, batch=True) == model.cost(1000, 200) == 0.0054  # (1000 * 3 + 200 * 12) / 1M
    for model in (own, registry.get("v/own@lean")):  # its own rates, not its base row's 1.25 and 5.0
        assert (model.batch_price_in, model.batch_price_out) == (1.5, 6.0)
        assert model.cost(1000, 200, batch=True) == 0.0027  # (1000 * 1.5 + 200 * 6) / 1M
    assert base.cost(1000, 200, batch=True) == 0.00225  # (1000 * 1.25 + 200 * 5) / 1M


def test_a_rows_variants_keep_both_rates(tmp_path):
    registry = _load(tmp_path, [_row("v/b", batch_price_in=1.25, batch_price_out=5.0,
                                     variants={"lean": {"harness": "agent 2"}})])
    lean = registry.get("v/b@lean")
    assert (lean.batch_price_in, lean.batch_price_out) == (1.25, 5.0)


def test_a_model_written_by_asdict_loads_back_as_itself(tmp_path):
    made = [batched(), Model("v/p", "v", 2.0, 8.0, 100_000)]
    back = _load(tmp_path, [dataclasses.asdict(m) for m in made])
    assert list(back.models) == made


def test_the_bundled_registry_states_batch_rates_only_on_the_rows_9_v1_770_names():
    # to v1.769 no bundled row held a batch rate; from 9 v1.770 (row BATCH1c) three Anthropic rows do, the rates their
    # page lists (tests/test_bundled_batch_rates.py checks the values)
    held = sorted(m.id for m in Registry.load(DATA_DIR / "models.json").models if m.batch_price_in is not None)
    # and from 9 v1.779 (row BATCH1h) Haiku 5.5's, on its base and its tier, from 9 v1.780 (row BATCH1j) grok's, and
    # from 9 v1.781 (row P3f) the new Fable 5.2 row's
    assert held == ["anthropic/claude-fable-5.1", "anthropic/claude-fable-5.2", "anthropic/claude-haiku-5.5",
                    "anthropic/claude-opus-5.5", "anthropic/claude-sonnet-5.5", "xai/grok-4.7"]


def test_no_package_module_but_the_registry_and_the_router_names_a_batch_rate_or_passes_batch():
    named = sorted(p.name for p in PACKAGE.glob("*.py") if "batch_price" in p.read_text(encoding="utf-8"))
    assert named == ["registry.py", "router.py"]  # the router from v1.767 (row BATCH1b), 5.2
    for path in PACKAGE.glob("*.py"):  # the registry's docstrings name the keyword; only the router passes it
        if path.name not in ("registry.py", "router.py"):
            # an attribute set, as RateLimited's `self.batch = batch` (4.6 v1.786, row BUDGET2a), passes no keyword, and
            # from 7 v1.792 (row BUDGET2c1) the executor's `rate_limiter.reserve(..., batch=True)` passes a rate
            # limiter's batch flag, not a price: a line that passes it must be such a reservation
            for line in path.read_text(encoding="utf-8").split("\n"):
                if re.search(r"(?<!\.)\bbatch\s*=\s*(True|batch)\b", line):
                    assert "self.rate_limiter.reserve(" in line, (path.name, line)


def test_the_readme_less_the_package_line_has_v1_764s_bytes():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    lines = sum(len(p.read_bytes().split(b"\n")) - 1 for p in PACKAGE.glob("*.py"))
    assert lines > 11_111  # past the band `about 10,000` allows, so the package line says `about 11,000`
    # from v1.850 (row DOC70) the package line says `about 12,000`, so v1.849's bytes are read
    assert GROWN_V1_765 == 0 and without_v1_850(text).count("about 11,000 lines") == 1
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
                   "`price_tiers` (one pair of rates", "`price_cached_in` or `price_cache_write` (whether a cache",
                   "cache_write_tokens=0, batch=False)`", "`batch_price_in` on every input token", "`Model.base_cost` stays",
                   "Nothing in this version passes `batch=True`", "row BATCH1b", "`Registry.load` reads the optional "
                   "`batch_price_in` and `batch_price_out` keys", "whatever its value, raises", "row BATCH1c",
                   "Docs: README's package line says `about 11,000 lines`, since model_routing/*.py is 11,133 lines",
                   "Tests: tests/test_batch_prices.py."]:
        assert four_one.count(phrase) == 1, phrase
    # from v1.773 (row P2c3) 4.1 v1.773's bullet follows the last v1.765 one and ends the subsection
    last = four_one.rstrip().splitlines()
    # and from v1.777 (row P3d) 4.1 v1.777's follows it and ends the subsection
    # and from v1.779 (row BATCH1h) 4.1 v1.779's follows that, then from v1.789 (row BUDGET2b) 4.1 v1.789's,
    # and from v1.805 (row FIT2) 4.1 v1.805's, and from v1.806 (row CACHE6a) 4.1 v1.806's,
    # and from v1.976 (row PRICE3) 4.1 v1.976's ends it, until v1.985 (row REG3), whose item and its ten
    # sub-bullets follow it, so the lines before them are read, and v1.1100 (row FAM1), whose item and its nine
    # sub-bullets follow those, and v1.1119 (row SCOPE2), whose item and its ten sub-bullets follow v1.1100's,
    # and v1.1128 (row SCOPE3), whose item and its ten sub-bullets follow v1.1119's,
    # and v1.1155 (row TIER1), whose item and its eight sub-bullets follow v1.1128's,
    # and v1.1159 (row OUTC2), whose item and its eleven sub-bullets follow v1.1155's,
    # and v1.1178 (row SHOWN2), whose item and its eight sub-bullets follow v1.1159's,
    # and v1.1193 (row REG2), whose item and its ten sub-bullets follow v1.1178's,
    # and v1.1202 (row REG4), whose item and its ten sub-bullets follow v1.1193's
    assert last[-11].startswith("- v1.1202 a loaded row's prices at most 1000000 ")  # from v1.1202 (row REG4)
    last = last[:-11]
    assert last[-11].startswith("- v1.1193 a model's id is a non-empty string ")  # from v1.1193 (row REG2)
    last = last[:-11]
    assert last[-9].startswith("- v1.1178 a model's prices and limits, ")  # from v1.1178 (row SHOWN2)
    last = last[:-9]
    assert last[-12].startswith("- v1.1159 an outcome row's cost past a float's range ")  # from v1.1159 (row OUTC2)
    last = last[:-12]
    assert last[-9].startswith("- v1.1155 a price tier's prices past a float's range ")  # from v1.1155 (row TIER1)
    last = last[:-9]
    assert last[-11].startswith("- v1.1128 a scope entry that matches no task of a router ")  # from v1.1128 (row SCOPE3)
    last = last[:-11]
    assert last[-11].startswith("- v1.1119 a model's scope entry in a task name's form ")  # from v1.1119 (row SCOPE2)
    last = last[:-11]
    assert last[-10].startswith("- v1.1100 a model's family is a non-empty string ")  # from v1.1100 (row FAM1)
    last = last[:-10]
    assert last[-11].startswith("- v1.985 a row key close to a read key is refused (row REG3, ")  # from v1.985
    last = last[:-11]
    assert last[-8].endswith("Tests: tests/test_batch_prices.py.") and last[-7].startswith("- v1.773 the packaged ")
    assert last[-6].startswith("- v1.777 every packaged row dated ")
    assert last[-5].startswith("- v1.779 batch rates beside a price tier ")
    assert last[-4].startswith("- v1.789 rate limits (row BUDGET2b; 4.6 v1.789): ")
    assert last[-3].startswith("- v1.805 max input (row FIT2; 5.2, 9 and 13.4 v1.805): ")
    assert last[-2].startswith("- v1.806 batch cache prices (row CACHE6, part CACHE6a; 5.2 v1.806): ")
    assert last[-1].startswith("- v1.976 base prices and window checked (row PRICE3; ")  # from v1.976


def test_the_changelog_holds_v1_765_before_v1_766_and_the_status_line_no_clause_of_it():
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    # from v1.766 (row DOC63) each changelog line below is one further from the end
    # from v1.767 (row BATCH1b) each changelog line below is one further from the end
    # from v1.768 (row BATCH1d) each changelog line below is one further from the end
    # from v1.769 (row BATCH1e) each changelog line below is one further from the end
    # from v1.770 (row BATCH1c) each changelog line below is one further from the end
    # from v1.771 (row BATCH1g) each changelog line below is one further from the end
    assert changelog[-440].startswith("- v1.765 (2026-12-01): spec, code, docs and tests (4.1, row BATCH1a, the first "
                                    "part of BATCH1). ")
    assert changelog[-440].endswith("README's package line says `about 11,000 lines`.")
    assert len(changelog[-440].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.765 ") for line in changelog) == 1
    status = DESIGN.read_text(encoding="utf-8").splitlines()[2]
    # from v1.766 (row DOC63) its clause was second, right after v1.766's, from v1.767 (row BATCH1b) third, from
    # v1.768 (row BATCH1d) fourth, and from v1.769 (row BATCH1e) fifth, the last; from v1.770 (row BATCH1c) it has
    # left the line for CHANGELOG.md alone
    assert "; v1.765, " not in status and "`Model` gains `batch_price_in`" not in status
    # from v1.850 (row DOC70) the package line says `about 12,000`, so v1.849's bytes are read
    assert "about 11,000 lines you can read" in without_v1_850((ROOT / "README.md").read_text(encoding="utf-8"))
    assert "; v1.764, " not in status
    # from v1.766 (row DOC63) v1.762's clause ended the line, v1.761's (row T64) having left it for CHANGELOG.md
    # alone; from v1.767 (row BATCH1b) v1.763's ended it, v1.762's (row DEL3a) having left it too; from v1.768
    # (row BATCH1d) v1.764's ended it, v1.763's (row DEL4) having left it too; from v1.769 (row BATCH1e) v1.765's
    # ended it, v1.764's (row T65) having left it too; from v1.770 (row BATCH1c) v1.766's ended it, v1.765's having
    # left it too
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and "; v1.763, " not in status


def test_the_changelog_holds_v1_766_before_v1_767_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_766_before_v1_767_and_the_status_line_its_clause_last until row T131 (at
    # v1.1134, review iter-944 nit 1)
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    # from v1.767 (row BATCH1b) each changelog line below is one further from the end
    # from v1.768 (row BATCH1d) each changelog line below is one further from the end
    # from v1.769 (row BATCH1e) each changelog line below is one further from the end
    # from v1.770 (row BATCH1c) each changelog line below is one further from the end
    # from v1.771 (row BATCH1g) each changelog line below is one further from the end
    assert changelog[-439].startswith("- v1.766 (2026-12-01): spec, code and tests (4.1, row DOC63). A fine-tune row "
                                    "takes no batch rate from its base row, ")
    for words in ("batch rates on a `self_hosted` model leave `Not in this version`",
                  f"the cache-price refusal's reason becomes `{CACHE_REASON}`, in DESIGN and the message"):
        assert changelog[-439].count(words) == 1, words
    assert changelog[-439].endswith("Every decision, README byte and evidence file keeps its bytes.")
    assert changelog[-439].isascii() and len(changelog[-439].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.766 ") for line in changelog) == 1
    status = DESIGN.read_text(encoding="utf-8").splitlines()[2]
    # from v1.767 (row BATCH1b) its clause was second, right after v1.767's, from v1.768 (row BATCH1d) third, from
    # v1.769 (row BATCH1e) fourth and from v1.770 (row BATCH1c) fifth, the last; from v1.771 (row BATCH1g) it has left
    # the line for CHANGELOG.md alone, so v1.767's ended it
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.766, " not in status and "(row DOC63)" not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")


def test_design_4_1_states_v1_766_on_a_fine_tune_row():
    text = DESIGN.read_text(encoding="utf-8")
    four_one = _section(text, "### 4.1 Model and Registry", "### 4.2 Task")
    [load] = [line for line in four_one.splitlines() if line.startswith("- v1.765 `Registry.load` reads ")]
    assert load.count("A row's variants keep both. A fine-tune row (v1.582) takes neither from its base row, as it "
                      "takes no `price_in` or `price_out` from it, so one that leaves both out states none and is "
                      "priced at its own standard rates under `batch=True` whatever its base row states, and its "
                      "variants keep its own (v1.766, row DOC63). ") == 1
    assert four_one.count("v1.766") == 2 and four_one.count("row DOC63") == 2
