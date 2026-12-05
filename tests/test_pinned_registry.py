"""Row P2c1: the registry the pins on the shipped data route on, and how it differs from the packaged one.

tests/pinned_models.json (tests/pinned_registry.py) is model_routing/data/models.json as 128b204 left
it. It keeps its bytes; how the packaged file has moved from it since is stated here row by row, so
a price refresh restates that statement where it once restated every pin's digest; and
tests/moved_price.py, which tests/test_price_moved_gate.py loads, moves the packaged prices and no
other file's.
"""

import hashlib
import json

from pinned_registry import PINNED_MODELS, PINNED_MODELS_SHA256

import moved_price
from test_price_moved_gate import by_cost, pick
from model_routing import DATA_DIR, NoModelClearsBar, Priors, Registry, Router, Stats, load_tasks

# how the packaged models.json differs from tests/pinned_models.json: the file's own keys under "file", a row's
# keys under its id ("row" for a row only one of them holds), and "order" when they hold their ids in another
# order; none while the packaged file is the copy's bytes (rows P2c3, P3 and PRICE2 restate it when they ship);
# from v1.773 (row P2c3) the `openai/gpt-5.6-sol` row at its page's 5 and 30, read on 2026-12-02 (9 v1.773)
# from v1.774 (row PRICE2a) four OpenAI rows with their pages' 272K tier and gpt-6-astra's notes (9 v1.774)
# from v1.776 (row PRICE2b) the registry pair's two rows with the same (9 v1.776)
# from v1.777 (row P3d) every row states `price_as_of` and the file's `note` dates a row by it
CACHE_KEYS = ["batch_price_cache_write", "batch_price_cached_in", "price_cache_write", "price_cached_in"]
DIFFERS = {"openai/gpt-5.6-luna": ["notes", "price_as_of", "price_tiers"],
           "openai/gpt-5.6-sol": ["notes", "price_as_of", "price_in", "price_out", "price_tiers", "price_valid_until"],
           "openai/gpt-5.6-terra": ["notes", "price_as_of", "price_tiers"],
           "openai/gpt-6-luna": ["notes", "price_as_of", "price_tiers"],
           "openai/gpt-6-sol": ["notes", "price_as_of", "price_tiers"],
           "openai/gpt-6.1-sol": ["notes", "price_as_of", "price_tiers"],
           # from v1.807 (row CACHE6b) the cache prices and batch cache prices of three of them (9 v1.807)
           "anthropic/claude-opus-5.5": sorted([*CACHE_KEYS, "price_as_of"]),
           "anthropic/claude-sonnet-5.5": sorted([*CACHE_KEYS, "price_as_of"]),
           # from v1.779 (row BATCH1h) Haiku 5.5's batch rates on its base and its tier
           "anthropic/claude-haiku-5.5": ["batch_price_in", "batch_price_out", "price_as_of", "price_tiers"],
           "anthropic/claude-fable-5.1": sorted([*CACHE_KEYS, "price_as_of"]),
           "openai/gpt-6-astra": ["price_as_of"], "file": ["note"],
           # from v1.780 (row BATCH1j) grok-4.7's batch rates on its base and its tier
           "xai/grok-4.7": ["batch_price_in", "batch_price_out", "price_as_of", "price_tiers"],
           # from v1.781 (row P3f) the Fable 5.2 row, which the pinned copy lacks
           "anthropic/claude-fable-5.2": ["row"],
           "openai/gpt-6.2-sol": ["row"],  # appended from v1.782 (row P3g)
           "openai/gpt-6.2-astra": ["row"], "openai/gpt-6.1-terra": ["row"]}  # appended from v1.783 (row P3h)


def rows(path):
    return json.loads(path.read_text(encoding="utf-8"))


def differences(pinned, packaged):
    """Each key in which ``packaged`` differs from ``pinned``, as ``DIFFERS`` states them."""
    out = {}
    top = sorted(key for key in set(pinned) | set(packaged) if key != "models" and pinned.get(key) != packaged.get(key))
    if top:
        out["file"] = top
    old, new = ({row["id"]: row for row in data["models"]} for data in (pinned, packaged))
    for model_id in sorted(set(old) | set(new)):
        if model_id not in old or model_id not in new:
            out[model_id] = ["row"]
            continue
        keys = sorted(key for key in set(old[model_id]) | set(new[model_id])
                      if old[model_id].get(key) != new[model_id].get(key))
        if keys:
            out[model_id] = keys
    if set(old) == set(new) and list(old) != list(new):
        out["order"] = list(new)
    return out


def routes(registry):
    """tests/test_cascade_types.py's 16 `select` outputs, every example task in both flavors, a refusal with its list costs."""
    tasks, priors = load_tasks(DATA_DIR / "example_tasks.json"), Priors.load(DATA_DIR / "priors.json")
    out = []
    for name in tasks:
        for flavor in ("cost_effective", "cost_blind"):
            try:
                out.append(Router(registry, tasks, Stats(), priors).select(name, flavor).to_dict())
            except NoModelClearsBar as exc:
                out.append({"error": str(exc), "list_cost": [candidate.list_cost for candidate in exc.candidates]})
    return out


def test_the_pinned_copy_keeps_its_bytes():
    assert hashlib.sha256(PINNED_MODELS.read_bytes()).hexdigest() == PINNED_MODELS_SHA256
    assert PINNED_MODELS.name == "pinned_models.json" and PINNED_MODELS.parent.name == "tests"


def test_the_packaged_file_differs_from_the_pinned_copy_as_stated():
    assert differences(rows(PINNED_MODELS), rows(DATA_DIR / "models.json")) == DIFFERS


def test_differences_names_each_kind_of_change():
    pinned = {"version": 1, "models": [{"id": "a/x", "price_in": 1}, {"id": "a/y", "price_in": 2}]}
    moved = {"version": 2, "models": [{"id": "a/y", "price_in": 3, "notes": "n"}, {"id": "a/x", "price_in": 1}]}
    assert differences(pinned, pinned) == {}
    assert differences(pinned, moved) == {"file": ["version"], "a/y": ["notes", "price_in"], "order": ["a/y", "a/x"]}
    assert differences(pinned, {"models": [{"id": "a/x", "price_in": 1}]}) == {"file": ["version"], "a/y": ["row"]}


def test_the_plugin_moves_each_packaged_row_by_its_factor_and_loads_any_other_file_as_it_is(monkeypatch):
    monkeypatch.setattr(Registry, "load", Registry.__dict__["load"])  # restored after the hooks' change
    unmoved = Registry.load(DATA_DIR / "models.json")
    pinned = Registry.load(PINNED_MODELS)
    moved_price.pytest_configure(None)
    try:
        moved, pinned_moved = Registry.load(DATA_DIR / "models.json"), Registry.load(PINNED_MODELS)
    finally:
        moved_price.pytest_unconfigure(None)
    assert Registry.load(DATA_DIR / "models.json").models == unmoved.models  # unconfigure undoes it
    assert pinned_moved.models == pinned.models  # any other file loads as it is
    assert [m.id for m in moved.models] == [m.id for m in unmoved.models]
    assert set(moved_price.factors(rows(DATA_DIR / "models.json")).values()) == {2, 0.5}  # rows move apart
    tiers = 0
    for a, b in zip(moved.models, unmoved.models):
        by = moved_price.factor_of(b)  # by its row's id among the file's rows
        assert (a.price_in, a.price_out) == (by * b.price_in, by * b.price_out)
        assert (a.batch_price_in, a.batch_price_out) == ((None, None) if b.batch_price_in is None
                                                          else (by * b.batch_price_in, by * b.batch_price_out))
        assert [(t.above_input_tokens, t.price_in, t.price_out) for t in a.price_tiers] == [
            (t.above_input_tokens, by * t.price_in, by * t.price_out) for t in b.price_tiers]
        tiers += len(a.price_tiers)
    assert tiers and any(m.batch_price_in is not None for m in moved.models)  # both kinds were moved
    moved_routes, unmoved_routes = routes(moved), routes(unmoved)
    assert len(moved_routes) == len(unmoved_routes) == 16
    for k, (a, b) in enumerate(zip(moved_routes, unmoved_routes)):
        assert a != b, k  # so each pin that routed the packaged file would move
    assert by_cost(moved) != by_cost(unmoved)  # and one that recorded only an order by price too
    assert pick(moved) != pick(unmoved)  # or only a pick


def test_a_variant_takes_its_rows_factor_and_the_rows_after_it_keep_theirs(tmp_path):
    data = rows(DATA_DIR / "models.json")
    data["models"][0] = dict(data["models"][0], variants={"high": {"reasoning_effort": "high"}})
    (tmp_path / "unmoved.json").write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "moved.json").write_text(json.dumps(moved_price.moved(data)), encoding="utf-8")
    unmoved, moved = (Registry.load(tmp_path / name).models for name in ("unmoved.json", "moved.json"))
    assert [m.id for m in unmoved][:3] == ["anthropic/claude-opus-5.5", "anthropic/claude-opus-5.5@high",
                                           "anthropic/claude-sonnet-5.5"]
    by = [moved_price.factor_of(m, data) for m in unmoved]
    assert by[:3] == [2, 2, 0.5] and by != [moved_price.factor(i) for i in range(len(unmoved))]  # not by .models place
    for a, b, k in zip(moved, unmoved, by):
        assert (a.id, a.price_in, a.price_out) == (b.id, k * b.price_in, k * b.price_out)
