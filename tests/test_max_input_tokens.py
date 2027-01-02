"""DESIGN 4.1, 5.2, 9 and 13.4 v1.805 (row FIT2): a registry row's optional ``max_input_tokens``.

A cap is ``None`` or an int from 1 to the window, never a bool; 5.2 rule 5 refuses a capped model whose cap is below the
call's input, with ``context_too_small``, and 13.4 rule 3 a capped parent whose cap is below its last work call's input,
with ``parent_context_full``. Hand values: a model of window 1,000 and cap 600 fits an input of 600 (600 < 600 is
False) and not one of 601, while an uncapped one fits 601 + 100 = 701 <= 1,000; an input of 901 and an output of 100 is
1,001 > 1,000, over both windows. A parent of cap 50,000 with S_in = S_out = 100 and K = 1 reads C + 100 at its last
call, so C = 49,900 fits and 49,901 does not; with K = 2 it reads C + 2 * 100 + 100 = C + 300, so C = 49,700 fits and
49,701 does not. The bundled `openai/gpt-6.2-sol` and `openai/gpt-6.2-astra` rows state 922000 (their pages, read
2026-12-04): 922,000 + 10,000 fits them, 922,001 + 10,000 and 1,000,000 + 10,000 do not, and each fits the eight other
OpenAI rows, whose window is 1,050,000.
"""
import dataclasses
import json
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Model, NoModelClearsBar, PriceTier, Registry, Router, Stats, Task, Variant

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CAPPED = ["openai/gpt-6.2-sol", "openai/gpt-6.2-astra"]
UNSTATED = ["openai/gpt-6.1-sol", "openai/gpt-6-sol", "openai/gpt-6-astra", "openai/gpt-6-luna",
            "openai/gpt-5.6-terra", "openai/gpt-5.6-sol", "openai/gpt-5.6-luna", "openai/gpt-6.1-terra"]
ROW = {"id": "f/a", "family": "f", "price_in": 1, "price_out": 2, "context_window": 1000}
FLAVORS = ["cost_blind", "cost_effective"]


def _capped(cap=600, **kwargs):
    return Model("f/capped", "f", 1.0, 2.0, 1000, max_input_tokens=cap, **kwargs)


OPEN = Model("f/open", "f", 3.0, 6.0, 1000)


def _write(tmp_path, rows, name="models.json"):
    path = tmp_path / name
    path.write_text(json.dumps({"models": rows}), encoding="utf-8")
    return path


def _reasons(router, flavor="cost_effective", **kwargs):
    try:
        candidates = router.select("t", flavor, **kwargs).candidates
    except NoModelClearsBar as refused:  # no stats, so every fitting model is insufficient_samples
        candidates = refused.candidates
    return {c.model_id: c.reason for c in candidates}


def _router(models, input_tokens, output_tokens=100, stats=None):
    task = Task("t", 0.8, expected_input_tokens=input_tokens, expected_output_tokens=output_tokens)
    return Router(Registry(models), {"t": task}, stats or Stats())


def test_the_field_is_last_and_defaults_to_none():
    names = [f.name for f in dataclasses.fields(Model)]
    # each index from the end two further from v1.806 (row CACHE6a), which adds two last fields
    assert names[-5:-2] == ["rpm_limit", "tpm_limit", "max_input_tokens"]
    plain = Model("f/a", "f", 1.0, 2.0, 1000)
    assert plain.max_input_tokens is None
    assert list(dataclasses.asdict(plain))[-3] == "max_input_tokens"


@pytest.mark.parametrize("cap", [1, 600, 1000])
def test_a_cap_from_1_to_the_window_is_kept(cap):
    assert _capped(cap).max_input_tokens == cap
    assert Model("f/s", "f", 1.0, 2.0, 1000, pricing_basis="self_hosted", max_input_tokens=cap).max_input_tokens == cap


def test_a_float_window_is_refused_before_a_cap_reads_it():
    # named test_a_float_window_takes_a_cap_as_an_int_window_does until v1.976 (row PRICE3): review iter-702
    # should-fix 1 read a float window as rule 5 does, since Model checked no type on context_window; from v1.976
    # Model refuses a window that is no int >= 1 (4.1 v1.976) before any cap reads it
    for cap in (1000, 1001):
        with pytest.raises(ValueError, match=r"^context_window must be an int >= 1, got 1000\.0$"):
            Model("f/a", "f", 1.0, 2.0, 1000.0, max_input_tokens=cap)


@pytest.mark.parametrize("cap", [0, -1, 1001, 600.0, "600", True, False])
def test_any_other_cap_raises_naming_the_field(cap):
    with pytest.raises(ValueError, match="max_input_tokens"):
        _capped(cap)


def test_a_tier_at_or_over_the_cap_raises_and_one_below_it_does_not():
    tiers = (PriceTier(300, 2.0, 4.0), PriceTier(500, 3.0, 6.0))
    assert _capped(501, price_tiers=tiers).max_input_tokens == 501
    for cap in (500, 400):
        with pytest.raises(ValueError, match="max_input_tokens"):
            _capped(cap, price_tiers=tiers)


def test_load_reads_the_key_and_absent_or_null_is_none(tmp_path):
    rows = [dict(ROW, max_input_tokens=600), dict(ROW, id="f/b"), dict(ROW, id="f/c", max_input_tokens=None)]
    assert [m.max_input_tokens for m in Registry.load(_write(tmp_path, rows)).models] == [600, None, None]


@pytest.mark.parametrize("cap", ["600", True, 600.0, 0, 1001])
def test_load_passes_the_value_as_is_and_a_refusal_names_the_file(tmp_path, cap):
    path = _write(tmp_path, [dict(ROW, max_input_tokens=cap)])
    # the inner message, not the row repr the refusal also holds (review iter-702 nit 1)
    with pytest.raises(ValueError, match="max_input_tokens must be None or an int from 1 to the context window "
                                         "1000, got ") as refused:
        Registry.load(path)
    assert str(path) in str(refused.value)


def test_variants_keep_the_cap_a_fine_tune_takes_none_and_asdict_round_trips(tmp_path):
    rows = [dict(ROW, max_input_tokens=600, variants={"hi": {"reasoning_effort": "high"}}),
            {"id": "f/tuned", "base_model": "f/a", "price_in": 1, "price_out": 2, "context_window": 1000}]
    registry = Registry.load(_write(tmp_path, rows))
    assert [(m.id, m.max_input_tokens) for m in registry.models] == [("f/a", 600), ("f/a@hi", 600), ("f/tuned", None)]
    model = registry.get("f/a")
    back = Registry.load(_write(tmp_path, [dataclasses.asdict(model)], "back.json")).get("f/a")
    assert back == model and back.max_input_tokens == 600


def test_a_registry_does_not_check_a_variants_cap_against_its_bases():
    # as with context_window (4.1 v1.805; review iter-702 nit 2)
    base = _capped()
    for cap in (500, None):
        variant = dataclasses.replace(base, id="f/capped@hi", variant=Variant("hi"), max_input_tokens=cap)
        assert Registry([base, variant]).get("f/capped@hi").max_input_tokens == cap


@pytest.mark.parametrize("flavor", FLAVORS)
def test_rule_5_refuses_an_input_over_the_cap_and_keeps_one_at_it(flavor):
    assert _reasons(_router([_capped(), OPEN], 600), flavor) == {
        "f/capped": "insufficient_samples", "f/open": "insufficient_samples"}
    assert _reasons(_router([_capped(), OPEN], 601), flavor) == {
        "f/capped": "context_too_small", "f/open": "insufficient_samples"}
    assert _reasons(_router([_capped(), OPEN], 901), flavor) == {  # 1,001 > 1,000: the window, as before
        "f/capped": "context_too_small", "f/open": "context_too_small"}


def test_prompt_tokens_are_read_against_the_cap():
    router = _router([_capped(), OPEN], 100)
    assert _reasons(router, prompt_tokens=600) == {"f/capped": "insufficient_samples", "f/open": "insufficient_samples"}
    assert _reasons(router, prompt_tokens=601) == {"f/capped": "context_too_small", "f/open": "insufficient_samples"}


def test_a_capped_model_that_would_win_is_passed_over_and_an_uncapped_twin_routes_as_before():
    stats = Stats()
    stats.add("t", "f/capped", 100, 100)
    stats.add("t", "f/open", 100, 100)
    assert _router([_capped(), OPEN], 600, stats=stats).select("t", "cost_effective").primary == "f/capped"
    over = _router([_capped(), OPEN], 601, stats=stats).select("t", "cost_effective")
    assert (over.primary, over.fallbacks) == ("f/open", ())
    twin = Model("f/capped", "f", 1.0, 2.0, 1000)  # no cap: the cheaper model wins at 601 as it did in v1.804
    assert _router([twin, OPEN], 601, stats=stats).select("t", "cost_effective").primary == "f/capped"


def test_select_pair_reads_the_cap_on_the_root_and_on_the_leaf():
    router = _router([_capped(), OPEN], 601)
    for roots, leaves in ((["f/capped"], ["f/open"]), (["f/open"], ["f/capped"])):
        with pytest.raises(NoModelClearsBar) as refused:
            router.select_pair("t", roots, leaves)
        assert [c.reason for c in refused.value.candidates] == ["context_too_small"]
    with pytest.raises(NoModelClearsBar) as refused:
        _router([_capped(), OPEN], 600).select_pair("t", ["f/capped"], ["f/open"])
    assert [c.reason for c in refused.value.candidates] == ["insufficient_samples"]


@pytest.mark.parametrize("work_calls, fits", [(1, 49_900), (2, 49_700)])
def test_rule_3_holds_a_capped_parent_to_its_last_work_calls_input(work_calls, fits):
    import model_routing.delegation  # noqa: F401  (adds Router.decide_delegation)
    parent = Model("f/parent", "f", 1.0, 2.0, 100_000, max_input_tokens=50_000)
    twin = Model("f/twin", "g", 1.0, 2.0, 100_000)
    stats = Stats()
    for model_id in ("f/parent", "f/twin"):
        stats.add("t", model_id, 100, 100)
    router = _router([parent, twin], 100, stats=stats)
    work = {"brief_tokens": 50, "result_tokens": 50, "work_calls": work_calls}
    over = router.decide_delegation("t", "f/parent", context_tokens=fits + 1, **work)
    assert (over.mode, over.reason, over.inline_allowed) == ("delegate", "parent_context_full", False)
    at = router.decide_delegation("t", "f/parent", context_tokens=fits, **work)
    assert at.inline_allowed is True and at.reason != "parent_context_full"
    uncapped = router.decide_delegation("t", "f/twin", context_tokens=fits + 1, **work)
    assert uncapped.inline_allowed is True


def test_the_two_bundled_rows_state_922000_after_their_window_and_no_other_row_states_a_cap():
    rows = json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))["models"]
    assert {r["id"]: r["max_input_tokens"] for r in rows if "max_input_tokens" in r} == dict.fromkeys(CAPPED, 922000)
    for row in rows:
        if row["id"] in CAPPED:
            keys = list(row)
            assert keys[keys.index("context_window") + 1] == "max_input_tokens", row["id"]
    registry = Registry.load(DATA_DIR / "models.json")
    assert [registry.get(m).max_input_tokens for m in CAPPED] == [922000, 922000]
    assert [registry.get(m).max_input_tokens for m in UNSTATED] == [None] * 8


@pytest.mark.parametrize("flavor", FLAVORS)
@pytest.mark.parametrize("size, capped", [(1_000_000, "context_too_small"), (922_001, "context_too_small"),
                                          (922_000, "insufficient_samples"), (900_000, "insufficient_samples")])
def test_the_bundled_caps_exclude_the_two_rows_over_922000_input_tokens_alone(flavor, size, capped):
    task = Task("t", 0.8, expected_input_tokens=size, expected_output_tokens=10_000)
    router = Router(Registry.load(DATA_DIR / "models.json"), {"t": task}, Stats())
    reasons = _reasons(router, flavor)
    assert [reasons[m] for m in CAPPED] == [capped, capped]
    assert [reasons[m] for m in UNSTATED] == ["insufficient_samples"] * 8


def _section(text, head, after):
    return text.split(f"\n### {head} ", 1)[1].split(f"\n### {after} ", 1)[0]


def test_design_states_v1_805_in_4_1_5_2_9_and_13_4():
    design = DESIGN.read_text(encoding="utf-8")
    four = _section(design, "4.1", "4.2")
    assert "\n- v1.805 max input (row FIT2; 5.2, 9 and 13.4 v1.805): `Model` gains a last field after `tpm_limit`, " \
           "`max_input_tokens: int | None = None`, " in four
    # the last 4.1 and 5.2 bullets at v1.805, one before the last from v1.806 (row CACHE6a), whose bullets follow them,
    # and in 4.1 two before the last from v1.976 (row PRICE3), whose bullet follows v1.806's
    # and from v1.985 (row REG3) eleven more lines before the end, v1.985's item and its ten sub-bullets;
    # and in 5.2 from v1.1082 (row ROUTER1) seven more, v1.1082's item and its six sub-bullets,
    # and from v1.1091 (row EXCL1) six more, v1.1091's item and its five sub-bullets,
    # and in 4.1 from v1.1100 (row FAM1) ten more, v1.1100's item and its nine sub-bullets,
    # and from v1.1119 (row SCOPE2) eleven more, v1.1119's item and its ten sub-bullets,
    # and from v1.1128 (row SCOPE3) eleven more, v1.1128's item and its ten sub-bullets,
    # and from v1.1155 (row TIER1) nine more, v1.1155's item and its eight sub-bullets,
    # and from v1.1159 (row OUTC2) twelve more, v1.1159's item and its eleven sub-bullets,
    # and from v1.1178 (row SHOWN2) nine more, v1.1178's item and its eight sub-bullets,
    # and from v1.1193 (row REG2) eleven more, v1.1193's item and its ten sub-bullets,
    # and from v1.1202 (row REG4) eleven more, v1.1202's item and its ten sub-bullets;
    # and in 5.2 from v1.1194 (row EXCL2) eleven more, v1.1194's item and its ten sub-bullets,
    # and from v1.1201 (row SESS4) nine more, v1.1201's item and its eight sub-bullets
    assert four.rstrip("\n").split("\n")[-98].startswith("- v1.805 max input (row FIT2; ")  # from v1.1202 (row REG4)
    for words in ("an `int` from 1 to `context_window` that is not a `bool`", "highest threshold is not below the cap",
                  "a fine-tune row takes none from its base row", "may over-state the most one call can cost",
                  "Tests: tests/test_max_input_tokens.py."):
        assert words in four, words
    five = _section(design, "5.2", "5.3")
    assert five.rstrip("\n").split("\n")[-35].startswith(  # from v1.1201 (row SESS4)
        "- v1.805 max input (row FIT2; 4.1 v1.805): rule 5 also applies when the model's `max_input_tokens` is set and ")
    assert "An input equal to the cap fits." in five and "`select_pair`'s root and leaf" in five
    nine = design.split("\n## 9. ", 1)[1].split("\n## 10. ", 1)[0].split("\n")
    at = [n for n, line in enumerate(nine) if line.startswith("- v1.805 the two max inputs (row FIT2; ")]
    assert len(at) == 1 and nine[at[0] - 1].startswith("- v1.784 the max input the fit rule does not hold ")
    assert "read again on 2026-12-04 at 19:52 PST" in nine[at[0]] and "amends v1.784's stated limit" in nine[at[0]]
    thirteen = _section(design, "13.4", "13.5")
    assert thirteen.rstrip("\n").split("\n")[-1] == (
        "- v1.805 max input (row FIT2; 4.1 and 5.2 v1.805): rule 3 also applies when the parent's `max_input_tokens` is "
        "set and below the input of the last of its K work calls, C + K * S_in + (K - 1) * S_out, with the same reason, "
        "`parent_context_full`, so a parent whose vendor would refuse that request does not work inline. A parent "
        "without a cap is ruled on as in v1.804.")


def test_changelog_states_v1_805_and_its_clause_has_left_the_status_line():
    # named test_changelog_and_status_state_v1_805 until row T131a (at v1.1134, review iter-1124 should-fix 2)
    # one further from the end from v1.820 (row DOC67), whose CHANGELOG line ends the file
    # one further from the end from v1.819 (row T99), whose CHANGELOG line ends the file
    # one further from the end from v1.818 (row BUDGET6), whose CHANGELOG line ends the file
    # one further from the end from v1.817 (row T97), whose CHANGELOG line ends the file
    # one further from the end from v1.816 (row BUDGET5), whose CHANGELOG line ends the file
    # v1.806 (row CACHE6a), v1.807 (CACHE6b), v1.808 (T87), v1.809 (T91), v1.810 (BUDGET3a), v1.811 (BUDGET3b),
    # v1.812 (BUDGET3c), v1.813 (BUDGET4a), v1.814 (BUDGET4b), v1.815 (BUDGET4c), v1.816 (BUDGET5), v1.817 (T97),
    # v1.818 (BUDGET6) and v1.819 (T99) follow
    # one further from the end from v1.821 (row T100), whose CHANGELOG line ends the file
    # one further from the end from v1.822 (row E28a), whose CHANGELOG line ends the file
    # one further from the end from v1.823 (row T101), whose CHANGELOG line ends the file
    # one further from the end from v1.824 (row E28b), whose CHANGELOG line ends the file
    # one further from the end from v1.825 (row E28c), whose CHANGELOG line ends the file
    # one further from the end from v1.826 (row DOC68), whose CHANGELOG line ends the file
    # one further from the end from v1.827 (row DOC69a), whose CHANGELOG line ends the file
    # one further from the end from v1.828 (row DOC69b), whose CHANGELOG line ends the file
    # one further from the end from v1.829 (row DOC69c), whose CHANGELOG line ends the file
    # one further from the end from v1.830 (row T102), whose CHANGELOG line ends the file
    # one further from the end from v1.831 (row T103), whose CHANGELOG line ends the file
    # one further from the end from v1.832 (row E28d), whose CHANGELOG line ends the file
    # one further from the end from v1.833 (row CI39), whose CHANGELOG line ends the file
    # one further from the end from v1.834 (row T104), whose CHANGELOG line ends the file
    # one further from the end from v1.835 (row T105), whose CHANGELOG line ends the file
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    # one further from the end from v1.844 (row E28e), whose CHANGELOG line ends the file
    # one further from the end from v1.845 (row T111), whose CHANGELOG line ends the file
    # one further from the end from v1.846 (row CI25), whose CHANGELOG line ends the file
    # one further from the end from v1.847 (row T112), whose CHANGELOG line ends the file
    # one further from the end from v1.848 (row T113), whose CHANGELOG line ends the file
    # one further from the end from v1.849 (row T114), whose CHANGELOG line ends the file
    # one further from the end from v1.850 (row DOC70), whose CHANGELOG line ends the file
    # one further from the end from v1.851 (row T115), whose CHANGELOG line ends the file
    # one further from the end from v1.852 (row T116), whose CHANGELOG line ends the file
    # one further from the end from v1.853 (row T117), whose CHANGELOG line ends the file
    # one further from the end from v1.854 (row E28f), whose CHANGELOG line ends the file
    # one further from the end from v1.855 (row T119), whose CHANGELOG line ends the file
    # one further from the end from v1.856 (row T120), whose CHANGELOG line ends the file
    # one further from the end from v1.857 (row E29a), whose CHANGELOG line ends the file
    # one further from the end from v1.858 (row E29b), whose CHANGELOG line ends the file
    # one further from the end from v1.859 (row T121), whose CHANGELOG line ends the file
    # one further from the end from v1.860 (row T122), whose CHANGELOG line ends the file
    # one further from the end from v1.861 (row E29c), whose CHANGELOG line ends the file
    # one further from the end from v1.862 (row DOC71), whose CHANGELOG line ends the file
    # one further from the end from v1.863 (row E30a), whose CHANGELOG line ends the file
    # one further from the end from v1.864 (row T124), whose CHANGELOG line ends the file
    # one further from the end from v1.865 (row DOC75), whose CHANGELOG line ends the file
    # one further from the end from v1.866 (row T125), whose CHANGELOG line ends the file
    # one further from the end from v1.867 (row E30b), whose CHANGELOG line ends the file
    # one further from the end from v1.868 (row E30c), whose CHANGELOG line ends the file
    # one further from the end from v1.869 (row DOC72), whose CHANGELOG line ends the file
    # one further from the end from v1.870 (row DOC73), whose CHANGELOG line ends the file
    # one further from the end from v1.871 (row HEALTH2), whose CHANGELOG line ends the file
    # one further from the end from v1.872 (row DOC76), whose CHANGELOG line ends the file
    # one further from the end from v1.873 (row BUDGET7a), whose CHANGELOG line ends the file
    # one further from the end from v1.874 (row T126), whose CHANGELOG line ends the file
    # one further from the end from v1.875 (row BUDGET7b), whose CHANGELOG line ends the file
    # two further from the end from v1.876 and v1.877 (rows DEADLINE1a and DEADLINE1b1), whose CHANGELOG lines
    # end the file
    line = CHANGELOG.read_text(encoding="utf-8").splitlines()[-400]
    assert line.startswith("- v1.805 (2026-12-04): spec, code, data and tests (4.1, 5.2, 9, 13.4, row FIT2). ")
    assert line.isascii() and len(line.encode("utf-8")) <= 600
    [status] = [x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: ")]
    # it led the line at v1.805, was second from v1.806 (row CACHE6a), third from v1.807 (row CACHE6b), fourth
    # from v1.808 (row T87) and fifth, the last, from v1.809 (row T91), where v1.804's clause left the line;
    # its own clause left the line at v1.810 (row BUDGET3a), its CHANGELOG line staying
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.805, " not in status and "(row FIT2)" not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and "; v1.804, " not in status
