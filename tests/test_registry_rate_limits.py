"""DESIGN 4.1 and 4.6 v1.789 (row BUDGET2b): registry rows carry optional `rpm_limit` and `tpm_limit`, a variant
holding its base's, and `RateLimiter.from_registry` holds each model that states either, a variant counting in
its base's window. No packaged row states one, so a row without them loads, prints and routes as before."""

import contextlib
import dataclasses
import io
import json
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Model, RateLimited, RateLimiter, Registry, Variant
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
MODELS = DATA_DIR / "models.json"


class Clock:
    def __init__(self, now=0.0):
        self.now = now

    def __call__(self):
        return self.now


def write(tmp_path, rows, name="models.json"):
    path = tmp_path / name
    path.write_text(json.dumps({"models": rows}), encoding="utf-8")
    return path


def row(model_id="v/a", **extra):
    return {"id": model_id, "family": "v", "price_in": 1.0, "price_out": 2.0, "context_window": 100_000, **extra}


# --- Model ------------------------------------------------------------------------------------------

def test_the_two_limits_are_the_last_fields_and_default_to_none():
    names = [f.name for f in dataclasses.fields(Model)]
    # each index below one further from v1.805 (row FIT2), which adds max_input_tokens as the last field
    # each index from the end two further from v1.806 (row CACHE6a), which adds two last fields
    assert names[-7:-3] == ["batch_price_in", "batch_price_out", "rpm_limit", "tpm_limit"]
    plain = Model("v/a", "v", 1.0, 2.0, 100_000)
    assert (plain.rpm_limit, plain.tpm_limit) == (None, None)
    assert list(dataclasses.asdict(plain))[-5:-3] == ["rpm_limit", "tpm_limit"]


@pytest.mark.parametrize("value", [1, 500, 2 ** 53])
def test_a_limit_is_an_int_from_1_to_2_53_kept_as_it_is(value):
    model = Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=value, tpm_limit=value)
    assert (model.rpm_limit, model.tpm_limit) == (value, value)
    assert type(model.rpm_limit) is int and type(model.tpm_limit) is int


@pytest.mark.parametrize("name", ["rpm_limit", "tpm_limit"])
@pytest.mark.parametrize("value", [0, -1, 2 ** 53 + 1, 10 ** 400, 100.0, 1.5, "100", True, False, [100]])
def test_any_other_limit_raises_naming_the_field(name, value):
    with pytest.raises(ValueError, match=f"^{name} must be None or an int from 1 to 2\\*\\*53, got "):
        Model("v/a", "v", 1.0, 2.0, 100_000, **{name: value})


def test_the_bound_is_the_limiter_s():
    from model_routing import budget, registry
    assert registry._MAX_RATE_LIMIT == budget.MAX_RATE_LIMIT == 2 ** 53
    assert registry._RATE_LIMITS == budget.RATE_LIMIT_KEYS


# --- Registry ---------------------------------------------------------------------------------------

def test_a_variant_beside_its_base_holds_its_base_s_limits(tmp_path):
    base = Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=60, tpm_limit=1000)
    same = dataclasses.replace(base, id="v/a@high", variant=Variant("high"))
    assert len(Registry([base, same])) == 2
    other = dataclasses.replace(base, id="v/a@high", variant=Variant("high"), rpm_limit=120, tpm_limit=None)
    with pytest.raises(ValueError) as info:
        Registry([base, other])
    assert str(info.value) == ("variant 'v/a@high' differs from its base model 'v/a' in rpm_limit 120 (its base's 60), "
                               "tpm_limit None (its base's 1000); a variant has its base's rate limits")
    assert len(Registry([other])) == 1  # a variant routed without its base keeps its own


def test_load_reads_both_keys_and_a_row_s_variants_keep_them(tmp_path):
    path = write(tmp_path, [row(rpm_limit=60, tpm_limit=200_000, variants={"high": {"reasoning_effort": "high"}}),
                            row("v/b", rpm_limit=None), row("v/c", tpm_limit=5)])
    reg = Registry.load(path)
    assert [(m.id, m.rpm_limit, m.tpm_limit) for m in reg.models] == [
        ("v/a", 60, 200_000), ("v/a@high", 60, 200_000), ("v/b", None, None), ("v/c", None, 5)]


@pytest.mark.parametrize("value", ["100", True, 1.5, 100.0, 0])
def test_load_passes_a_value_as_it_is_and_names_the_file(tmp_path, value):
    path = write(tmp_path, [row(rpm_limit=value)])
    with pytest.raises(ValueError, match="models.json: invalid model row .*rpm_limit must be None or an int"):
        Registry.load(path)


def test_a_fine_tune_row_takes_no_limit_from_its_base_row(tmp_path):
    path = write(tmp_path, [row(rpm_limit=60), row("v/ft", base_model="v/a")])
    assert [(m.id, m.rpm_limit) for m in Registry.load(path).models] == [("v/a", 60), ("v/ft", None)]


def test_a_self_hosted_row_may_state_them(tmp_path):
    hosted = {"id": "v/h", "family": "v", "context_window": 100_000, "pricing_basis": "self_hosted",
              "usd_per_hour": 10, "tokens_per_hour_in": 1_000_000, "tokens_per_hour_out": 100_000,
              "utilization": 0.5, "input_cost_share": 0.5, "rpm_limit": 30}
    assert Registry.load(write(tmp_path, [hosted])).get("v/h").rpm_limit == 30


def test_a_model_written_as_a_row_by_asdict_loads_back_as_itself(tmp_path):
    model = Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=60, tpm_limit=1000)
    assert Registry.load(write(tmp_path, [dataclasses.asdict(model)])).get("v/a") == model


def test_no_packaged_row_states_a_limit():
    text = MODELS.read_text(encoding="utf-8")
    assert "rpm_limit" not in text and "tpm_limit" not in text
    assert all((m.rpm_limit, m.tpm_limit) == (None, None) for m in Registry.load(MODELS).models)


def test_only_the_registry_and_the_limiter_name_the_limits():
    named = sorted(p.name for p in (ROOT / "model_routing").glob("*.py")
                   if "rpm_limit" in p.read_text(encoding="utf-8") or "tpm_limit" in p.read_text(encoding="utf-8"))
    assert named == ["budget.py", "registry.py"]


def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def test_limits_on_every_packaged_row_change_no_select_output(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no stats.json here, so select reads the priors
    raw = json.loads(MODELS.read_text(encoding="utf-8"))
    for item in raw["models"]:
        item["rpm_limit"], item["tpm_limit"] = 50, 400_000
    limited = tmp_path / "limited.json"
    limited.write_text(json.dumps(raw), encoding="utf-8")
    assert {(m.rpm_limit, m.tpm_limit) for m in Registry.load(limited).models} == {(50, 400_000)}
    tasks = [t["name"] for t in json.loads((DATA_DIR / "example_tasks.json").read_text(encoding="utf-8"))["tasks"]]
    assert len(tasks) == 8
    runs = []
    for task in tasks:
        for flavor in ("cost_effective", "cost_blind"):
            for extra in ([], ["--json"]):
                argv = ["select", task, "--flavor", flavor, *extra]
                code, out, err = _run(argv + ["--registry", str(limited)])
                # review iter-681 nit 1 (v1.790, row T83): two equal failures would pass the next line, so each run
                # prints and exits 0, or 3 with select's refusal of a task no model clears (review iter-682 nit 1,
                # row T84: a run that exits 0 prints to stdout)
                assert (code == 0 and out) or (code == 3 and err.startswith("error: no model clears the bar "))
                assert (code, out, err) == _run(argv + ["--registry", str(MODELS)])
                runs.append((task, flavor, tuple(extra), code))
    # review iter-682 should-fix 1 (row T84): with no stats.json, the 12 runs of the three tasks whose `on_no_model`
    # is `best_available` route and the 20 others refuse at the bar, so refusing more of them on both registries fails
    routed = {(task, flavor, extra) for task, flavor, extra, code in runs if code == 0}
    assert len(runs) == 32 and routed == {
        (task, flavor, extra) for task in ("math_final_answer", "pairwise_preference_judge", "support_ticket_triage")
        for flavor in ("cost_effective", "cost_blind") for extra in ((), ("--json",))}


# --- RateLimiter.from_registry ---------------------------------------------------------------------

def test_from_registry_holds_each_model_that_states_a_limit():
    reg = Registry([Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=2),
                    Model("v/b", "v", 1.0, 2.0, 100_000, tpm_limit=100),
                    Model("v/c", "v", 1.0, 2.0, 100_000)])
    rl = RateLimiter.from_registry(reg, clock=Clock())
    rl.reserve("v/a", 10**6)
    rl.reserve("v/a", 0)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 0)
    assert (info.value.model, info.value.limit, info.value.batch, info.value.used, info.value.allowed) == (
        "v/a", "rpm_limit", False, 2, 2.0)
    rl.reserve("v/b", 100)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/b", 1)
    assert (info.value.limit, info.value.used, info.value.allowed) == ("tpm_limit", 100, 100.0)
    for _ in range(5):
        rl.reserve("v/c", 10**9)  # states neither: admitted and counted nowhere
    with pytest.raises(ValueError, match="^no limits for model 'v/c'$"):
        rl.counts("v/c")
    assert rl.counts("v/a") == {"requests": 2, "tokens": 10**6, "batch_requests": 0, "batch_tokens": 0}


def test_from_registry_passes_the_share_window_and_clock():
    clock = Clock()
    reg = Registry([Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=4)])
    rl = RateLimiter.from_registry(reg, batch_share=0.25, window_s=10, clock=clock)
    rl.reserve("v/a", 1, batch=True)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1, batch=True)
    assert (info.value.limit, info.value.batch, info.value.used, info.value.allowed) == ("rpm_limit", True, 1, 1.0)
    clock.now = 10.0  # the first reservation leaves the window
    rl.reserve("v/a", 1, batch=True)
    assert rl.counts("v/a")["batch_requests"] == 1


@pytest.mark.parametrize("kwargs", [{"batch_share": 1.5}, {"batch_share": True}, {"window_s": 0},
                                    {"window_s": float("inf")}, {"clock": 3}])
def test_from_registry_checks_its_arguments_as_the_constructor_does(kwargs):
    reg = Registry([Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=4)])
    with pytest.raises(ValueError) as built:
        RateLimiter.from_registry(reg, **kwargs)
    with pytest.raises(ValueError) as made:
        RateLimiter({"v/a": {"rpm_limit": 4}}, **kwargs)
    [name] = kwargs  # review iter-681 nit 2: the constructor's check fired, with its message
    assert str(built.value) == str(made.value) and str(made.value).startswith(f"{name} must be ")


@pytest.mark.parametrize("registry", [None, [], {"v/a": {"rpm_limit": 1}}, (Model("v/a", "v", 1.0, 2.0, 1000),)])
def test_from_registry_takes_a_registry_only(registry):
    with pytest.raises(ValueError, match="^registry must be a Registry, got "):
        RateLimiter.from_registry(registry)


def test_a_variant_counts_in_its_base_s_window():
    base = Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=3, tpm_limit=30)
    high = dataclasses.replace(base, id="v/a@high", variant=Variant("high"))
    rl = RateLimiter.from_registry(Registry([base, high]), clock=Clock())
    rl.reserve("v/a", 10)
    rl.reserve("v/a@high", 10, batch=True)
    expected = {"requests": 2, "tokens": 20, "batch_requests": 1, "batch_tokens": 10}
    assert rl.counts("v/a") == rl.counts("v/a@high") == expected
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a@high", 11)
    assert (info.value.model, info.value.limit, info.value.used) == ("v/a@high", "tpm_limit", 20)
    rl.reserve("v/a", 10)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a@high", 0)
    assert (info.value.limit, info.value.used) == ("rpm_limit", 3)


def test_two_variants_routed_without_their_base_share_its_window():
    base = Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=2)
    one = dataclasses.replace(base, id="v/a@one", variant=Variant("one"))
    two = dataclasses.replace(base, id="v/a@two", variant=Variant("two"))
    rl = RateLimiter.from_registry(Registry([one, two]), clock=Clock())
    rl.reserve("v/a@one", 0)
    rl.reserve("v/a@two", 0)
    with pytest.raises(RateLimited):
        rl.reserve("v/a@one", 0)
    rl.reserve("v/a", 0)  # the base is no model of this registry, so it is admitted and counted nowhere
    assert rl.counts("v/a@two")["requests"] == 2
    with pytest.raises(ValueError, match="^no limits for model 'v/a'$"):
        rl.counts("v/a")


def test_two_models_of_one_base_with_different_limits_raise():
    base = Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=2)
    one = dataclasses.replace(base, id="v/a@one", variant=Variant("one"))
    two = dataclasses.replace(base, id="v/a@two", variant=Variant("two"), rpm_limit=3)
    with pytest.raises(ValueError) as info:
        RateLimiter.from_registry(Registry([one, two]))
    assert str(info.value) == ("'v/a@one' and 'v/a@two' count in the one window of 'v/a' but state different "
                               "limits, {'rpm_limit': 2} and {'rpm_limit': 3}")


def test_a_registry_with_no_limit_gives_a_limiter_that_limits_nothing():
    rl = RateLimiter.from_registry(Registry.load(MODELS))
    for model in Registry.load(MODELS).models:
        rl.reserve(model.id, 10**9, batch=True)
        with pytest.raises(ValueError, match="^no limits for model "):
            rl.counts(model.id)


def test_the_constructor_keeps_a_window_per_key():
    rl = RateLimiter({"v/a": {"rpm_limit": 1}, "v/a@high": {"rpm_limit": 1}}, clock=Clock())
    rl.reserve("v/a", 0)
    rl.reserve("v/a@high", 0)
    assert rl.counts("v/a")["requests"] == rl.counts("v/a@high")["requests"] == 1


# --- docs -------------------------------------------------------------------------------------------

def test_design_and_the_changelog_state_v1_789():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    four1 = design[design.index("### 4.1 "):design.index("### 4.2 ")]
    four6 = design[design.index("### 4.6 "):design.index("### 4.7 ")]
    [b41] = [x for x in four1.split("\n") if x.startswith("- v1.789 rate limits (row BUDGET2b; 4.6 v1.789): ")]
    for said in ("`rpm_limit: int | None = None` and then `tpm_limit: int | None = None`",
                 "Each is `None` or an `int` from 1 to 2**53 that is not a `bool`",
                 "only `RateLimiter.from_registry` (4.6 v1.789) reads them (restated at v1.790, row T83)",
                 "a variant routed without its base keeps its own",
                 "The bundled models.json states neither on any row"):
        assert b41.count(said) == 1, said
    [b46] = [x for x in four6.split("\n") if x.startswith("  - v1.789 limits from a registry (row BUDGET2b; 4.1 v1.789): ")]
    assert four6.count(b46 + "\n  - v1.790 a model of a `base_id` that states no limit (row T83, ") == 1  # last until v1.790
    for said in ("`RateLimiter.from_registry(registry, batch_share=0.5, window_s=60.0, clock=None)`, a class method",
                 "A variant counts in one window with its base model, the window of its `base_id`",
                 "raise `ValueError` naming both",
                 "Not in this version: the executor reserving each attempt (row BUDGET2c), which 7 v1.792 begins "
                 "for `.call`'s plain route entries and its shadow (rows BUDGET2c2 and BUDGET2c3 the rest)."):
        assert b46.count(said) == 1, said
    assert four6.count("  - Not in this version: the registry's `rpm_limit` and `tpm_limit` (row BUDGET2b), "
                       "which v1.789 adds (below); the executor reserving") == 1
    [line] = [x for x in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").split("\n") if x.startswith("- v1.789 (")]
    assert line.startswith("- v1.789 (2026-12-03): spec, code and tests (4.1, 4.6, row BUDGET2b). ")
    assert len(line.encode("utf-8")) <= 600
    for text in (b41, b46, line):
        assert text.isascii() and "\u2014" not in text and "\u2013" not in text
