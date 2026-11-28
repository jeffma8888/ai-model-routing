"""DESIGN 13.2, 13.3 and 13.6 v1.707 (row CACHE4b): the delegate's measured cache counts.

On a delegate without ``price_tiers`` whose own key on the task holds measured cache counts, each
of its K work calls holds its rounded-down mean cached reads and writes (5.2 v1.588), fitted inside
its mean input without the brief, which is new input, so its work term is ``D.cost(Y, K * S_out,
cached_input_tokens=K * M_r, cache_write_tokens=K * M_w)``, Y the v1.38 first argument, in
``delegate_cost_usd`` and in the delegate's ``select`` alike, and
``DelegationDecision.delegate_cache_counts`` states the counts used. A pair's sides read none (row
DEL1k), and with no count on a delegate's own key, or a tiered delegate, every decision is v1.706's.
Committed ahead of the code (v1.707 red commit): the tests of the new costs and field fail on v1.706,
and the guards of what stays pass before and after it. The tests of the counts at the shared rules (sigma
below 1, ``items_per_call`` above 1, the parent's own model as the delegate, the depth cap) and of a pair
with side tokens came after the code (review iter-568 should-fix 1, row T39), each costed by hand.
"""

import dataclasses

import pytest

from model_routing import DelegationDecision, Model, PriceTier, Registry, Router, Stats, Task, Variant
from model_routing.delegation import DELEGATE_CHEAPER, DEPTH_CAP

PARENT, CHEAP, CACHED, TIERED = "fiction/parent", "fiction/cheap", "fiction/cached", "fiction/tiered"
ROOT, LEAF = "fiction/root", "fiction/leaf"
# CACHED has the 4.1 v1.587 worked prices: 3.0 in, 0.3 cached, 3.75 written, 15.0 out; CHEAP is
# cheaper per token and states no cache price
PRICES = {PARENT: (3.0, 15.0), CHEAP: (2.0, 10.0), CACHED: (3.0, 15.0), TIERED: (3.0, 15.0),
          ROOT: (3.0, 15.0), LEAF: (3.0, 15.0)}
CACHE_PRICES = dict(price_cached_in=0.3, price_cache_write=3.75)
REGISTRY = Registry([
    Model(PARENT, "fam-a", 3.0, 15.0, 200_000),
    Model(CHEAP, "fam-b", 2.0, 10.0, 200_000),
    Model(CACHED, "fam-c", 3.0, 15.0, 200_000, **CACHE_PRICES),
    Model(TIERED, "fam-d", 3.0, 15.0, 400_000, price_tiers=(PriceTier(100_000, 6.0, 22.5),)),
    Model(ROOT, "fam-e", 3.0, 15.0, 200_000, **CACHE_PRICES),
    Model(LEAF, "fam-f", 3.0, 15.0, 200_000, **CACHE_PRICES),
])
TASK = Task("t", bar=0.7, min_samples=10, independent_of_generator=False,
            expected_input_tokens=10_000, expected_output_tokens=500)
OTHER = Task("u", bar=0.7, min_samples=10, independent_of_generator=False,
             expected_input_tokens=10_000, expected_output_tokens=500)
C, B, R = 50_000, 400, 60
N = 20  # trials per key
READS_90 = {"cached_input_tokens": 9_000 * N, "cached_trials": N}
WRITES_90 = {"cache_write_tokens": 9_000 * N, "cache_write_trials": N}


def _stats(cache=None, other=None, model=CACHED, parent_cache=None):
    """Every model at N of N on the task with 10,000 and 500 mean tokens; ``cache`` on ``model``'s key."""
    stats = Stats()
    for model_id in (PARENT, CHEAP, CACHED, TIERED):
        extra = cache if model_id == model else parent_cache if model_id == PARENT else None
        stats.add("t", model_id, N, N, input_tokens=10_000 * N, output_tokens=500 * N, **(extra or {}))
    if other is not None:
        stats.add("u", model, N, N, input_tokens=10_000 * N, output_tokens=500 * N, **other)
    return stats


def _decide(stats, exclude=(PARENT, TIERED), parent=PARENT, task=TASK, **kw):
    router = Router(REGISTRY, {"t": task, "u": OTHER}, stats)
    return router.decide_delegation("t", parent, context_tokens=C, brief_tokens=B, result_tokens=R,
                                    exclude_models=exclude, **kw)


def _cost(model_id, inp, out, cached=0.0, write=0.0):
    """A call by hand: CACHED's cache prices, every other model's input price on its counts."""
    price_in, price_out = PRICES[model_id]
    read, written = (0.3, 3.75) if model_id == CACHED else (price_in, price_in)
    return ((inp - cached - write) * price_in + cached * read + write * written + out * price_out) / 1_000_000


PARENT_TERMS = _cost(PARENT, 0, B) + _cost(PARENT, B + R, 0)  # the brief written, then B + R re-read


def _candidate(decision, model_id):
    return next(c for c in decision.route.candidates if c.model_id == model_id)


# --- the new costs (fail on v1.706) ----------------------------------------------------------

def test_a_delegate_that_writes_its_cache_on_one_shot_work_pays_the_premium():
    alone = (PARENT, CHEAP, TIERED)
    plain, written = _decide(_stats(), exclude=alone), _decide(_stats(WRITES_90), exclude=alone)
    assert plain.model == written.model == CACHED
    assert plain.delegate_cost_usd == pytest.approx(PARENT_TERMS + _cost(CACHED, B + 10_000, 500), rel=1e-12)
    assert written.delegate_cost_usd == pytest.approx(
        PARENT_TERMS + _cost(CACHED, B + 10_000, 500, write=9_000), rel=1e-12)
    assert written.delegate_cost_usd - plain.delegate_cost_usd == pytest.approx(9_000 * 0.75 / 1e6, rel=1e-9)
    assert written.delegate_cache_counts == (0, 9_000)
    assert _candidate(written, CACHED).list_cost == pytest.approx(_cost(CACHED, B + 10_000, 500, write=9_000),
                                                                 rel=1e-12)


def test_a_delegate_whose_reads_are_cached_outranks_a_cheaper_uncached_one():
    plain, cached = _decide(_stats()), _decide(_stats(READS_90))
    assert (plain.mode, plain.model, plain.reason) == ("delegate", CHEAP, DELEGATE_CHEAPER)
    assert (cached.mode, cached.model, cached.reason) == ("delegate", CACHED, DELEGATE_CHEAPER)
    assert plain.delegate_cost_usd == pytest.approx(PARENT_TERMS + _cost(CHEAP, B + 10_000, 500), rel=1e-12)
    assert cached.delegate_cost_usd == pytest.approx(
        PARENT_TERMS + _cost(CACHED, B + 10_000, 500, cached=9_000), rel=1e-12)
    assert cached.delegate_cost_usd < plain.delegate_cost_usd
    assert getattr(plain, "delegate_cache_counts", None) is None
    assert cached.delegate_cache_counts == (9_000, 0)
    assert _candidate(cached, CACHED).list_cost < _candidate(cached, CHEAP).list_cost < _candidate(plain, CACHED).list_cost


@pytest.mark.parametrize("separate", [True, False])
def test_k_3_holds_the_counts_in_each_of_the_delegates_three_work_calls(separate):
    plain = _decide(_stats(), work_calls=3, inline_separate_call=separate)
    cached = _decide(_stats(READS_90), work_calls=3, inline_separate_call=separate)
    w_in, w_out = 6, 3
    total_in = 3 * B + w_in * 10_000 + w_out * 500
    assert plain.model == CHEAP and cached.model == CACHED
    assert plain.delegate_cost_usd == pytest.approx(PARENT_TERMS + _cost(CHEAP, total_in, 1_500), rel=1e-12)
    assert cached.delegate_cost_usd == pytest.approx(
        PARENT_TERMS + _cost(CACHED, total_in, 1_500, cached=3 * 9_000), rel=1e-12)
    assert cached.delegate_cache_counts == (9_000, 0)


@pytest.mark.parametrize("work_calls", [1, 3])
def test_each_candidates_list_cost_is_the_delegates_work_term_bit_for_bit(work_calls):
    d = _decide(_stats(READS_90), work_calls=work_calls)
    parent = REGISTRY.get(PARENT)
    term = _candidate(d, CACHED).list_cost
    assert d.delegate_cost_usd == parent.base_cost(0, B) + term + 1 * parent.base_cost(B + R, 0)
    k = work_calls
    total_in = k * B + k * (k + 1) // 2 * 10_000 + k * (k - 1) // 2 * 500
    assert term == pytest.approx(_cost(CACHED, total_in, k * 500, cached=k * 9_000), rel=1e-12)


def test_both_flavors_report_the_counted_delegate_cost():
    # cost_blind ranks by bound, then ID, so CACHED leads with and without counts, and the parent's
    # equal bound keeps the work inline: the delegate's cost is reported all the same
    plain, cached = _decide(_stats(), flavor="cost_blind"), _decide(_stats(READS_90), flavor="cost_blind")
    assert plain.route.primary == cached.route.primary == CACHED
    assert cached.delegate_cost_usd == pytest.approx(
        PARENT_TERMS + _cost(CACHED, B + 10_000, 500, cached=9_000), rel=1e-12)
    assert cached.delegate_cost_usd < plain.delegate_cost_usd
    assert cached.delegate_cache_counts == (9_000, 0)


def test_the_counts_are_fitted_inside_the_mean_input_without_the_brief():
    # reads reported on half the trials: a mean of 10,300 per reporting call, over the 10,000 mean
    # input but under it plus B, so it is fitted to 10,000 and B stays new input
    over = {"cached_input_tokens": 10_300 * (N // 2), "cached_trials": N // 2}
    d = _decide(_stats(over))
    assert d.delegate_cache_counts == (10_000, 0)
    assert _candidate(d, CACHED).list_cost == pytest.approx(_cost(CACHED, B + 10_000, 500, cached=10_000),
                                                           rel=1e-12)


def test_the_field_is_last_defaults_to_none_and_its_key_is_last_only_when_set():
    last = dataclasses.fields(DelegationDecision)[-1]
    assert (last.name, last.default) == ("delegate_cache_counts", None)
    d = _decide(_stats(READS_90, parent_cache=READS_90), depth=1)
    data = d.to_dict()
    assert list(data)[-3:] == ["depth", "inline_cache_counts", "delegate_cache_counts"]
    assert data["delegate_cache_counts"] == [9_000, 0]
    assert d.delegate_cache_counts == (9_000, 0)


# --- the counts at the shared rules (review iter-568 should-fix 1, row T39) ------------------

def test_sigma_below_1_scales_only_the_delegates_output_rereads_at_its_counts():
    # K = 3 at sigma 0.5: each work term reads 3 B + 6 S_in + 3 * 0.5 * S_out, 61,950 tokens, and
    # writes 1,500; CHEAP (61,950 * 2 + 1,500 * 10) / 1e6 = 0.1389 against CACHED with 27,000 of
    # them cached (34,950 * 3 + 27,000 * 0.3 + 1,500 * 15) / 1e6 = 0.13545
    plain = _decide(_stats(), work_calls=3, output_reread_share=0.5)
    cached = _decide(_stats(READS_90), work_calls=3, output_reread_share=0.5)
    total_in = 3 * B + 6 * 10_000 + 3 * 0.5 * 500
    assert _cost(CHEAP, total_in, 1_500) == pytest.approx(0.1389, rel=1e-12)
    assert _cost(CACHED, total_in, 1_500, cached=3 * 9_000) == pytest.approx(0.13545, rel=1e-12)
    assert (plain.model, cached.model) == (CHEAP, CACHED)
    assert plain.delegate_cost_usd == pytest.approx(PARENT_TERMS + 0.1389, rel=1e-12)
    assert cached.delegate_cost_usd == pytest.approx(PARENT_TERMS + 0.13545, rel=1e-12)
    assert _candidate(cached, CHEAP).list_cost == pytest.approx(0.1389, rel=1e-12)
    assert _candidate(cached, CACHED).list_cost == pytest.approx(0.13545, rel=1e-12)
    assert cached.delegate_cache_counts == (9_000, 0)


@pytest.mark.parametrize("work_calls", [1, 3])
def test_a_counted_delegate_with_items_per_call_2_is_priced_per_call_undivided(work_calls):
    # 13.3 v1.573: the delegate's select prices each candidate per call, whatever its items_per_call,
    # so BATCHED, CACHED's prices on a variant of 2 items a call, costs what CACHED does: at K = 1
    # (1,400 * 3 + 9,000 * 0.3 + 500 * 15) / 1e6 = 0.0144, never half of it
    batched = Model(f"{CACHED}@batch", "fam-c", 3.0, 15.0, 200_000, variant=Variant("batch", items_per_call=2),
                    **CACHE_PRICES)
    registry = Registry([REGISTRY.get(PARENT), REGISTRY.get(CHEAP), batched])
    stats = Stats()
    for model_id in (PARENT, CHEAP, batched.id):
        stats.add("t", model_id, N, N, input_tokens=10_000 * N, output_tokens=500 * N,
                  **(READS_90 if model_id == batched.id else {}))
    d = Router(registry, {"t": TASK}, stats).decide_delegation(
        "t", PARENT, context_tokens=C, brief_tokens=B, result_tokens=R, work_calls=work_calls,
        exclude_models=(PARENT,))
    k = work_calls
    total_in = k * B + k * (k + 1) // 2 * 10_000 + k * (k - 1) // 2 * 500
    term = _cost(CACHED, total_in, k * 500, cached=k * 9_000)
    assert (d.mode, d.model, d.reason) == ("delegate", batched.id, DELEGATE_CHEAPER)
    assert _candidate(d, batched.id).list_cost == pytest.approx(term, rel=1e-12)
    assert d.delegate_cost_usd == pytest.approx(PARENT_TERMS + term, rel=1e-12)
    assert d.delegate_cache_counts == (9_000, 0)
    if k == 1:
        assert term == pytest.approx(0.0144, rel=1e-12)


def test_the_parents_own_model_as_the_delegate_states_both_counts_alike():
    # CACHED is the parent and, every other measured model excluded, its own delegate: inline is
    # CACHED.cost(C + S_in, S_out, cached 9,000) plus the re-read of S_in + S_out, 0.1632 + 0.0315;
    # delegating is the brief written and B + R re-read, 0.00738, plus the counted work, 0.0144
    d = _decide(_stats(READS_90), exclude=(PARENT, CHEAP, TIERED), parent=CACHED)
    assert (d.parent, d.mode, d.model, d.reason) == (CACHED, "delegate", CACHED, DELEGATE_CHEAPER)
    assert d.inline_cache_counts == d.delegate_cache_counts == (9_000, 0)
    data = d.to_dict()
    assert list(data)[-2:] == ["inline_cache_counts", "delegate_cache_counts"]
    assert data["inline_cache_counts"] == data["delegate_cache_counts"] == [9_000, 0]
    assert d.inline_cost_usd == pytest.approx(
        _cost(CACHED, C + 10_000, 500, cached=9_000) + _cost(CACHED, 10_500, 0), rel=1e-12)
    assert d.inline_cost_usd == pytest.approx(0.1632 + 0.0315, rel=1e-12)
    own_terms = _cost(CACHED, 0, B) + _cost(CACHED, B + R, 0)
    assert d.delegate_cost_usd == pytest.approx(own_terms + _cost(CACHED, B + 10_000, 500, cached=9_000),
                                                rel=1e-12)
    assert d.delegate_cost_usd == pytest.approx(0.00738 + 0.0144, rel=1e-12)


@pytest.mark.parametrize("model_id", [CACHED, CHEAP])
@pytest.mark.parametrize("work_calls, brief", [(1, B), (1, 0), (3, B)])
def test_a_counted_candidate_gains_no_breakdown_or_unknown_cache_price(work_calls, brief, model_id):
    # 13.3 v1.707 (review iter-569 should-fix 1): at K = 1 with a brief the select reads the briefed
    # copy, which holds no count; with no brief it reads router.stats itself (_briefed_stats returns
    # it), and at K > 1 always, so there only the routers' _cache_counts overrides keep the counts off
    # the candidate: CACHED would gain a breakdown, CHEAP, with no cache price, `price_cached_in`
    router = Router(REGISTRY, {"t": TASK, "u": OTHER}, _stats(READS_90, model=model_id))
    d = router.decide_delegation("t", PARENT, context_tokens=C, brief_tokens=brief, result_tokens=R,
                                 work_calls=work_calls, exclude_models=(PARENT, TIERED))
    candidate = _candidate(d, model_id)
    assert (candidate.cost_breakdown, candidate.cache_price_unknown) == (None, ())
    plain = next(c for c in router.select("t").candidates if c.model_id == model_id)
    assert plain.cost_breakdown is not None  # the router itself states them
    assert plain.cache_price_unknown == (() if model_id == CACHED else ("price_cached_in",))


def test_the_depth_cap_decision_states_the_delegates_counts_too():
    # the 13.5 v1.691 return builds its decision with the same helper, so the delegate's cost and
    # counts are reported though no hand-off is advised
    capped = dataclasses.replace(TASK, max_delegation_depth=1)
    d = _decide(_stats(READS_90), task=capped, depth=1)
    assert (d.mode, d.model, d.reason, d.depth) == ("inline", PARENT, DEPTH_CAP, 1)
    assert d.route.primary == CACHED
    assert d.delegate_cost_usd == pytest.approx(
        PARENT_TERMS + _cost(CACHED, B + 10_000, 500, cached=9_000), rel=1e-12)
    assert d.delegate_cache_counts == (9_000, 0)
    data = d.to_dict()
    assert list(data)[-2:] == ["depth", "delegate_cache_counts"]
    assert data["delegate_cache_counts"] == [9_000, 0]


# --- what stays (pass before and after v1.707) -----------------------------------------------

def _same(a, b):
    assert a.to_dict() == b.to_dict()
    assert getattr(a, "delegate_cache_counts", None) is None and getattr(b, "delegate_cache_counts", None) is None


def test_no_count_keeps_the_decision_and_adds_no_key():
    d = _decide(_stats())
    assert "delegate_cache_counts" not in d.to_dict()
    assert getattr(d, "delegate_cache_counts", None) is None


@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
@pytest.mark.parametrize("work_calls", [1, 3])
def test_a_count_on_another_task_never_leaks(flavor, work_calls):
    _same(_decide(_stats(), flavor=flavor, work_calls=work_calls),
          _decide(_stats(other=READS_90), flavor=flavor, work_calls=work_calls))


@pytest.mark.parametrize("work_calls", [1, 3])
def test_a_tiered_delegate_reads_no_count(work_calls):
    alone = (PARENT, CHEAP, CACHED)
    plain = _decide(_stats(), exclude=alone, work_calls=work_calls)
    counted = _decide(_stats(READS_90, model=TIERED), exclude=alone, work_calls=work_calls)
    assert plain.model == TIERED
    _same(plain, counted)


def _pair_stats(cache=None, sides=None):
    stats = Stats()
    stats.add("t", PARENT, N, N, input_tokens=10_000 * N, output_tokens=500 * N)
    stats.add("t", f"{ROOT}+{LEAF}", N, N, **(sides or {}))
    for model_id in (ROOT, LEAF):
        stats.add("t", model_id, N, N, input_tokens=10_000 * N, output_tokens=500 * N, **(cache or {}))
    return stats


@pytest.mark.parametrize("work_calls", [1, 3])
def test_a_pairs_sides_read_no_count(work_calls):
    def decide(stats):
        router = Router(REGISTRY, {"t": TASK}, stats)
        return router.decide_delegation("t", PARENT, context_tokens=C, brief_tokens=B, result_tokens=R,
                                        work_calls=work_calls, delegate_roots=[ROOT], delegate_leaves=[LEAF])
    plain, counted = decide(_pair_stats()), decide(_pair_stats(READS_90))
    assert plain.model == f"{ROOT}+{LEAF}"
    _same(plain, counted)


# the pair key's side tokens over its N side trials: the root 12,000 in and 300 out, the leaf 11,000 and 200
SIDES = dict(root_input_tokens=12_000 * N, root_output_tokens=300 * N, leaf_input_tokens=11_000 * N,
             leaf_output_tokens=200 * N)


@pytest.mark.parametrize("work_calls", [1, 3])
def test_a_pairs_sides_with_side_tokens_read_no_count_either(work_calls):
    # review iter-568 should-fix 1: each side at its mean side tokens, its K calls a history of its
    # own (13.2 v1.686), the brief on the root alone, and no count from its model's own key, which
    # holds 9,000 cached reads a call; at K = 1 the root (12,400 * 3 + 300 * 15) / 1e6 = 0.0417 and
    # the leaf (11,000 * 3 + 200 * 15) / 1e6 = 0.036
    pair = f"{ROOT}+{LEAF}"

    def decide(stats):
        router = Router(REGISTRY, {"t": TASK}, stats)
        return router.decide_delegation("t", PARENT, context_tokens=C, brief_tokens=B, result_tokens=R,
                                        work_calls=work_calls, delegate_roots=[ROOT], delegate_leaves=[LEAF])
    plain, counted = decide(_pair_stats(sides=SIDES)), decide(_pair_stats(READS_90, sides=SIDES))
    k = work_calls
    w_in, w_out = k * (k + 1) // 2, k * (k - 1) // 2
    sides = (_cost(ROOT, k * B + w_in * 12_000 + w_out * 300, k * 300)
             + _cost(LEAF, w_in * 11_000 + w_out * 200, k * 200))
    assert counted.model == pair
    assert _candidate(counted, pair).list_cost == pytest.approx(sides, rel=1e-12)
    assert counted.delegate_cost_usd == pytest.approx(PARENT_TERMS + sides, rel=1e-12)
    if k == 1:
        assert sides == pytest.approx(0.0417 + 0.036, rel=1e-12)
    _same(plain, counted)


def test_the_router_stats_are_left_as_they_were():
    stats = _stats(READS_90)
    before = (stats.tokens("t", CACHED), stats.cache_tokens("t", CACHED), stats.get("t", CACHED))
    for k in (1, 2):
        _decide(stats, work_calls=k)
    assert (stats.tokens("t", CACHED), stats.cache_tokens("t", CACHED), stats.get("t", CACHED)) == before
