"""DESIGN 13.2 and 13.19 v1.1172 (row DELOVF2): past 10,000 work calls `decide_delegation` sums a tiered model's
calls by tier band in closed form, exactly, rounded once, where it priced them one by one from a list of K sizes, so
a `work_calls` of `2**53` on the bundled registry ended in `MemoryError`; up to 10,000 calls the sum is v1.1171's
`math.fsum` of the calls. Committed ahead of the code (v1.1172 red commit).
"""

import contextlib
import inspect
import io
import math
import random
import time
from datetime import date
from fractions import Fraction
from pathlib import Path

import pytest

import model_routing
from model_routing import DATA_DIR, Model, NoModelClearsBar, Registry, Router, Stats, Task, load_tasks, main
from model_routing import delegation
from model_routing.registry import PriceTier, _tier_prices

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "model_routing"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
CEILING = 2 ** 53  # v1.1167's ceiling, written apart from the code
TODAY = date(2026, 12, 16)
TASK = "code_correctness_judge"
PARENT = "anthropic/claude-opus-5.5"
BASE = {"context_tokens": 50000, "brief_tokens": 2000, "result_tokens": 1000}
CLAUSE = ("v1.1172, spec, code and tests: `decide_delegation` sums a tiered model's work calls past 10,000 by tier band, "
          "exactly, so `model-routing delegate` at a `--work-calls` of `2**53` prints its no-model refusal where it "
          "ended in `MemoryError` (row DELOVF2)")
LINE = ("- v1.1172 (2026-12-30): spec, code and tests (13.2, 13.19, row DELOVF2). `decide_delegation` sums a tiered "
        "model's work calls past 10,000 by tier band in closed form, exactly, rounded once, so `model-routing delegate` "
        "at a `--work-calls` of `2**53` on the bundled registry prints its no-model refusal, exit 3, where it ended in "
        "`MemoryError`, a traceback; every decision at 10,000 calls or fewer is unchanged.")
POINTER = ("  - Past 10,000 calls (v1.1172, row DELOVF2) a tiered model's work term, and the folded one with its next "
           "call, is each tier's run of calls in closed form, summed exactly and rounded once, not the `math.fsum` of "
           "the calls (13.19 v1.1172)")
TWO = Model("v/two", "two", 1.0, 2.0, 10_000, price_tiers=(PriceTier(100, 3.0, 4.0), PriceTier(200, 5.0, 6.0)))


def exact(model, calls, context, charged, s_in, s_out, share=1, extra=()):
    """The exact sum of the unrounded call costs of 13.2 v1.219, call by call, written apart from the code."""
    share, total = Fraction(share), Fraction(0)
    for j in range(1, calls + 1):
        added = j * s_in + (j - 1) * share * s_out
        price_in, price_out = _tier_prices(model, context + added)
        total += (Fraction(charged) + added) * Fraction(price_in) + s_out * Fraction(price_out)
    return total / 1_000_000 + sum(map(Fraction, extra))


def _closed(monkeypatch, *args, **kw):
    """`_calls_total` on its closed form at any number of calls."""
    monkeypatch.setattr(delegation, "_PER_CALL_MAX", -1)
    return delegation._calls_total(*args, **kw)


def _stats(registry, task=TASK):
    stats = Stats()
    for model in registry.models:
        stats.add(task, model.id, 95, 100)
    return stats


def _bundled():
    registry = Registry.load(DATA_DIR / "models.json")
    return Router(registry, load_tasks(DATA_DIR / "example_tasks.json"), _stats(registry))


# --- the closed form ------------------------------------------------------------------------------------------------

def test_the_closed_form_by_hand_at_each_side_of_two_thresholds(monkeypatch):
    # call j reads 50 + 20j + 10(j - 1) = 40 + 30j: j = 1, 2 at the base (100 is not over 100), 3 to 5 over 100,
    # 6 to 8 over 200; charged as read: 90 + 120, then 430 + 520 + 610, then 1160 + 1310 + 1460, in millionths
    assert _closed(monkeypatch, TWO, 8, 50, 50.0, 20, 10, 1) == 0.0057
    assert _closed(monkeypatch, TWO, 2, 50, 50.0, 20, 10, 1) == 210 / 1_000_000
    assert _closed(monkeypatch, TWO, 5, 50, 50.0, 20, 10, 1) == 1770 / 1_000_000
    assert _closed(monkeypatch, TWO, 8, 50, 50.0, 20, 10, 1, [0.25]) == 0.2557
    assert _closed(monkeypatch, TWO, 0, 50, 50.0, 20, 10, 1) == 0.0


def test_the_closed_form_with_no_step_puts_every_call_in_the_context_s_tier(monkeypatch):
    # S_in 0 and no re-read: every call reads the context alone, at the base at 100 and over 200 at 201
    assert _closed(monkeypatch, TWO, 7, 100, 100.0, 0, 3, 0) == 7 * (100 * 1.0 + 3 * 2.0) / 1_000_000
    assert _closed(monkeypatch, TWO, 7, 201, 201.0, 0, 3, 0.0) == float(Fraction(7 * (201 * 5 + 3 * 6), 1_000_000))


def test_the_closed_form_is_the_exact_sum_over_random_sizes_tiers_and_shares(monkeypatch):
    rng = random.Random(1172)
    for _ in range(600):
        tiers = sorted(rng.sample(range(1, 400), rng.randint(0, 3)))
        model = Model("v/m", "m", rng.choice([0.1, 0.3, 1.0]), rng.choice([0.5, 2.5, 15.0]), 10 ** 6,
                      price_tiers=tuple(PriceTier(a, rng.choice([0.2, 0.6, 5.0]), rng.choice([1.0, 7.5])) for a in tiers))
        calls, context = rng.randint(0, 50), rng.randint(0, 300)
        s_in, s_out, share = rng.randint(0, 20), rng.randint(0, 20), rng.choice([1, 1.0, 0.0, 0.3, 0.5])
        charged, extra = context * rng.choice([1.0, 0.5, 0.0]), rng.choice([(), (0.0123,)])
        args = (model, calls, context, charged, s_in, s_out, share, extra)
        assert _closed(monkeypatch, *args) == float(exact(*args)), args


@pytest.mark.parametrize("calls", [1, 2, 100, 9_999, 10_000])
@pytest.mark.parametrize("share", [1, 1.0, 0.3])
def test_up_to_10_000_calls_the_sum_is_v1_1171_s_fsum(calls, share):
    model = Registry.load(DATA_DIR / "models.json").get("anthropic/claude-haiku-5.5")
    listed = delegation._listed_call_costs(model, 2000, 2000.0, [1500] * calls, [400] * calls, share)
    assert delegation._calls_total(model, calls, 2000, 2000.0, 1500, 400, share) == math.fsum(listed)
    assert delegation._calls_total(model, calls, 2000, 1000.0, 1500, 400, share, [0.5]) == math.fsum(
        delegation._listed_call_costs(model, 2000, 1000.0, [1500] * calls, [400] * calls, share) + [0.5])


def test_past_10_000_calls_the_sum_is_exact_and_within_the_last_places_of_the_fsum():
    model = Registry.load(DATA_DIR / "models.json").get("anthropic/claude-haiku-5.5")
    calls = 10_001
    got = delegation._calls_total(model, calls, 2000, 2000.0, 1500, 400, 1.0)
    assert got == float(exact(model, calls, 2000, 2000.0, 1500, 400, 1.0))
    listed = delegation._listed_call_costs(model, 2000, 2000.0, [1500] * calls, [400] * calls, 1.0)
    assert math.isclose(got, math.fsum(listed), rel_tol=1e-14)


def test_the_bound_is_10_000():
    assert delegation._PER_CALL_MAX == 10_000


def test_the_ceiling_is_priced_in_well_under_a_second():
    model = Registry.load(DATA_DIR / "models.json").get("anthropic/claude-haiku-5.5")
    start = time.perf_counter()
    got = delegation._calls_total(model, CEILING, 50000, 50000.0, 1500, 400, 1.0)
    assert time.perf_counter() - start < 1.0
    assert got == float(_haiku_at_the_ceiling(model))


def _haiku_at_the_ceiling(model):
    """The ceiling's sum by hand: call j reads and is charged on 50,000 + 1,500j + 400(j - 1) = 49,600 + 1,900j
    tokens, over 100,000 from j = 27 (j = 26 reads 99,000, j = 27 100,900), so calls 1 to 26 pay the base prices and
    27 to K the tier's; a run of n calls from lo pays n times its prices on its mean charged input."""
    [tier] = model.price_tiers
    assert tier.above_input_tokens == 100_000

    def run(lo, n, price_in, price_out):
        return n * ((49_600 + Fraction(1900 * (2 * lo + n - 1), 2)) * Fraction(price_in) + 400 * Fraction(price_out))
    return (run(1, 26, model.price_in, model.price_out) + run(27, CEILING - 26, tier.price_in, tier.price_out)) / 10 ** 6


# --- decide_delegation and the command ------------------------------------------------------------------------------

def test_decide_delegation_at_the_ceiling_refuses_as_at_10_000_in_seconds():
    router = _bundled()
    for k in (10_000, CEILING):
        start = time.perf_counter()
        with pytest.raises(NoModelClearsBar) as info:
            router.decide_delegation(TASK, PARENT, work_calls=k, **BASE)
        assert time.perf_counter() - start < 5.0
        assert str(info.value) == f"no way to do task {TASK!r} inline or delegated"


def _wide():
    """A tiered parent and delegate whose windows hold 20,000 calls of a small task, the reads crossing a tier."""
    tiers = (PriceTier(200_000, 2.0, 8.0),)
    registry = Registry([Model("v/parent", "p", 1.0, 4.0, 10 ** 9, price_tiers=tiers),
                         Model("w/delegate", "d", 0.2, 0.8, 10 ** 9, price_tiers=(PriceTier(150_000, 0.4, 1.6),))])
    task = Task("small", bar=0.5, expected_input_tokens=10, expected_output_tokens=5)
    return Router(registry, {"small": task}, _stats(registry, "small"))


@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
@pytest.mark.parametrize("separate", [True, False])
def test_a_decision_past_10_000_calls_is_the_per_call_one_within_the_last_places(monkeypatch, flavor, separate):
    kw = dict(context_tokens=50_000, brief_tokens=2_000, result_tokens=1_000, work_calls=20_000,
              inline_separate_call=separate, output_reread_share=0.5)
    closed = _wide().decide_delegation("small", "v/parent", flavor, **kw)
    monkeypatch.setattr(delegation, "_PER_CALL_MAX", 10 ** 6)
    per_call = _wide().decide_delegation("small", "v/parent", flavor, **kw)
    assert (closed.mode, closed.model, closed.reason) == (per_call.mode, per_call.model, per_call.reason)
    assert math.isclose(closed.inline_cost_usd, per_call.inline_cost_usd, rel_tol=1e-13)
    assert math.isclose(closed.delegate_cost_usd, per_call.delegate_cost_usd, rel_tol=1e-13)


def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=TODAY)
    return code, out.getvalue(), err.getvalue()


@pytest.mark.parametrize("calls", ["10000", str(CEILING)])
def test_the_command_at_the_ceiling_prints_the_refusal_it_prints_at_10_000(tmp_path, calls):
    path = tmp_path / "stats.json"
    _stats(Registry.load(DATA_DIR / "models.json")).save(path)
    start = time.perf_counter()
    code, out, err = _run(["delegate", TASK, "--parent", PARENT, "--context-tokens", "50000", "--brief-tokens", "2000",
                           "--result-tokens", "1000", "--work-calls", calls, "--stats", str(path)])
    assert time.perf_counter() - start < 5.0
    assert code == 3 and out == "" and "Traceback" not in err
    assert err.split("\n")[0] == f"error: no way to do task {TASK!r} inline or delegated"


# --- the code -------------------------------------------------------------------------------------------------------

def test_the_code():
    source = inspect.getsource(delegation)
    assert "_call_costs(" not in source.replace("_listed_call_costs(", "")
    total = inspect.getsource(delegation._calls_total)
    assert "if calls <= _PER_CALL_MAX:\n" in total and "(v1.1172)" in delegation._calls_total.__doc__
    assert "return float(total / 1_000_000 + sum(map(Fraction, extra)))\n" in total
    assert "return _calls_total(model, k, context, charged, s_in, s_out, share)\n" in inspect.getsource(delegation._work_cost)
    assert source.count("_calls_total(") == 3  # its def, _work_cost's and the folded tiered term's


def test_the_package_keeps_its_names_and_stays_under_the_readme_s_rounding():
    assert len(model_routing.__all__) == 93
    lines = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in PACKAGE.glob("*.py"))
    from test_provider_args_v1_1189 import ADDED_V1_1189  # v1.1189 (row PROV1): 44 lines, all providers.py
    from test_executor_count_index_v1_1190 import ADDED_V1_1190  # v1.1190 (row IDX1): 5 lines, all executor.py
    from test_pair_sum_index_v1_1191 import ADDED_V1_1191  # v1.1191 (row IDX2): 3 lines, all executor.py
    from test_model_id_v1_1193 import ADDED_V1_1193  # v1.1193 (row REG2): 20 lines, registry.py and router.py
    from test_exclude_padded_v1_1194 import ADDED_V1_1194  # v1.1194 (row EXCL2): 5 lines, all router.py
    from test_rate_limiter_key_v1_1195 import ADDED_V1_1195  # v1.1195 (row RL1): 4 lines, all budget.py
    from test_workflow_step_route_v1_1196 import ADDED_V1_1196  # v1.1196 (row WFSTEP1): 7 lines, all stats.py
    from test_promote_exclude_v1_1197 import ADDED_V1_1197  # v1.1197 (row PROMEX1): 2 lines, all cli.py
    from test_promote_combination_v1_1198 import ADDED_V1_1198  # v1.1198 (row PROMCOMB1): 5 lines, all cli.py
    from test_rate_limiter_model_v1_1199 import ADDED_V1_1199  # v1.1199 (row RL2): 5 lines, all budget.py
    from test_stats_model_keys_v1_1200 import ADDED_V1_1200  # v1.1200 (row STATSKEY1): 12 lines, all stats.py
    from test_session_route_v1_1201 import ADDED_V1_1201  # v1.1201 (row SESS4): 5 lines, all router.py
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert lines - ADDED_V1_1189 - ADDED_V1_1190 - ADDED_V1_1191 - ADDED_V1_1193 - ADDED_V1_1194 - ADDED_V1_1195 - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 < 15_500  # from v1.1189 (row PROV1), v1.1190 (row IDX1), v1.1191 (row IDX2), v1.1193 (row REG2), v1.1194 (row EXCL2), v1.1195 (row RL1), v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1172 a tiered model's K work calls summed by tier band "
                                                         "past 10,000 (row DELOVF2, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_ends_13_19_after_v1_706s():
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - So v1.41's `everything else stays at list price` ")
    assert lines[at - 2] == "- v1.706 the parent's measured cache counts (13.2 v1.706):"
    assert lines[end] == "" and lines[end + 1].startswith("## 14. ")
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 13.19 Notes on the cost of each path (out of 13.2 v1.683)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - A closed form, not a ceiling", "  - Commands", "  - No major version",
        "  - Not in this version", "  - Unchanged", "  - Code", "  - Tests (tests/test_delegation_tier_bands_v1_1172.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x and x.isascii()


def test_the_block_states_the_probe_the_rule_and_the_command():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("At ec16bf3d, by the slice's probe on 3.10", "12 of whose 16 models have tiers",
                 "0.003 s at K of 10,000", "0.27 s at `10**6` (48,446,528 bytes traced)", "2.7 s at `10**7`",
                 "exited 0 in 0.07 s at `--work-calls 100`, 3 in 0.11 s at 10000 and 1, `MemoryError`",
                 "(`_PER_CALL_MAX`)", "X + j * a - sigma * S_out", "a * (2 * j0 + n - 1) / 2",
                 "summed in exact rational arithmetic and rounded once", "may differ in the last places",
                 "refuses nothing the per-call sum prices", "exit 3 (13.7)", "this is the command's own answer at that K",
                 "(row DOC120)", "(model_routing/delegation_eval.py:335)", "(row DELOVF3)", "`OverflowError`",
                 "none at a `work_calls` over 15", "`model_routing.__all__`'s 93 names", "15,499 lines", "15,500",
                 "`from v1.1172 (row DELOVF2)`", "tests/test_delegation_tier_bands_v1_1172.py"):
        assert text.count(item) >= 1, item


def test_the_13_2_item_ends_the_v1_219_bullet():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x == POINTER]
    assert lines[at - 1].startswith("  - Not charged, as before: ")
    assert lines[at + 1].startswith("- v1.33: S_in and S_out in these expressions are the 5.2 sizes ")
    assert lines[max(i for i in range(at) if lines[i].startswith("### "))].startswith("### 13.2 ")
    v1_219 = max(i for i in range(at) if lines[i].startswith("- "))
    assert lines[v1_219].startswith("- v1.219 per-call tiers (row P1b): ")
    assert _no_dash(POINTER) and POINTER.isascii()


def test_the_changelog_holds_v1_1172_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1172_and_the_status_line_leads_with_it until v1.1173 (row DELOVF3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1172_and_its_clause_comes_second_in_the_status_line until v1.1176 (row EST2),
    # whose clause made v1.1172's the line's last, and
    # test_the_changelog_holds_v1_1172_and_its_clause_ends_the_status_line until v1.1177 (row OVF1),
    # whose clause pushed v1.1172's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-33] == LINE
    assert line[-34].startswith("- v1.1171 (2026-12-30): ")
    assert line[-32].startswith("- v1.1173 (2026-12-30): ")  # from v1.1173 (row DELOVF3)
    assert line[-31].startswith("- v1.1174 (2026-12-30): ")  # from v1.1174 (row DELOVF4)
    assert line[-30].startswith("- v1.1175 (2026-12-30): ")  # from v1.1175 (row PAIRC1)
    assert line[-29].startswith("- v1.1176 (2026-12-30): ")  # from v1.1176 (row EST2)
    assert line[-28].startswith("- v1.1177 (2026-12-30): ")  # from v1.1177 (row OVF1)
    assert line[-27].startswith("- v1.1178 (2026-12-30): ")  # from v1.1178 (row SHOWN2)
    assert line[-26].startswith("- v1.1179 (2026-12-31): ")  # from v1.1179 (row SHOWN3)
    assert line[-25].startswith("- v1.1180 (2026-12-31): ")  # from v1.1180 (row SHOWN4)
    assert line[-24].startswith("- v1.1181 (2026-12-31): ")  # from v1.1181 (row SHOWN11)
    assert line[-23].startswith("- v1.1182 (2026-12-31): ")  # from v1.1182 (row SHOWN12)
    assert line[-22].startswith("- v1.1183 (2026-12-31): ")  # from v1.1183 (row SHOWN13)
    assert line[-21].startswith("- v1.1184 (2026-12-31): ")  # from v1.1184 (row RW3)
    assert line[-20].startswith("- v1.1185 (2026-12-31): ")  # from v1.1185 (row COMPTOK1)
    assert line[-19].startswith("- v1.1186 (2026-12-31): ")  # from v1.1186 (row PAIRTOK1)
    assert line[-18].startswith("- v1.1187 (2026-12-31): ")  # from v1.1187 (row COMPTOK2)
    assert line[-17].startswith("- v1.1188 (2027-01-01): ")  # from v1.1188 (row PAIRTOK4)
    assert line[-16].startswith("- v1.1189 (2027-01-01): ")  # from v1.1189 (row PROV1)
    assert line[-15].startswith("- v1.1190 (2027-01-01): ")  # from v1.1190 (row IDX1)
    assert line[-14].startswith("- v1.1191 (2027-01-01): ")  # from v1.1191 (row IDX2)
    assert line[-13].startswith("- v1.1192 (2027-01-01): ")  # from v1.1192 (row IDX3)
    assert line[-12].startswith("- v1.1193 (2027-01-01): ")  # from v1.1193 (row REG2)
    assert line[-11].startswith("- v1.1194 (2027-01-01): ")  # from v1.1194 (row EXCL2)
    assert line[-10].startswith("- v1.1195 (2027-01-01): ")  # from v1.1195 (row RL1)
    assert line[-9].startswith("- v1.1196 (2027-01-01): ")  # from v1.1196 (row WFSTEP1)
    assert line[-8].startswith("- v1.1197 (2027-01-01): ")  # from v1.1197 (row PROMEX1)
    assert line[-7].startswith("- v1.1198 (2027-01-02): ")  # from v1.1198 (row PROMCOMB1)
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")  # from v1.1199 (row RL2)
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1172 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row DELOVF3); v1.1172, " not in status and CLAUSE not in status  # from v1.1177 (row OVF1), whose clause pushed v1.1172's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row DELOVF1)" not in status and "; v1.1167, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1168, " not in status and "(row BRFST1)" not in status  # from v1.1173 (row DELOVF3)
    assert "; v1.1169, " not in status and "(row PRTDIG1)" not in status  # from v1.1174 (row DELOVF4)
    assert "; v1.1170, " not in status and "(row WFOVF1)" not in status  # from v1.1175 (row PAIRC1)
    assert "; v1.1171, " not in status and "(row PROCOVF1)" not in status  # from v1.1176 (row EST2)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
    assert "; v1.1182, " not in status and "(row SHOWN12)" not in status  # from v1.1187 (row COMPTOK2)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
    assert "; v1.1185, " not in status and "(row COMPTOK1)" not in status  # from v1.1190 (row IDX1)
    assert "; v1.1186, " not in status and "(row PAIRTOK1)" not in status  # from v1.1191 (row IDX2)
    assert "; v1.1187, " not in status and "(row COMPTOK2)" not in status  # from v1.1192 (row IDX3)
    assert "; v1.1188, " not in status and "(row PAIRTOK4)" not in status  # from v1.1193 (row REG2)
    assert "; v1.1189, " not in status and "(row PROV1)" not in status  # from v1.1194 (row EXCL2)
    assert "; v1.1190, " not in status and "(row IDX1)" not in status  # from v1.1195 (row RL1)
    assert "; v1.1191, " not in status and "(row IDX2)" not in status  # from v1.1196 (row WFSTEP1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
