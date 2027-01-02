"""DESIGN 4.3 v1.1171 (row PROCOVF1): `Stats.mean_cost` returns a procedure key's mean cost as the exact quotient of
its summed cost by its `trials`, rounded once, where `cost_usd / trials` raised `OverflowError` for a `trials` above
the largest float, so `Router.select`, `Executor.call` and `Executor.call_workflow` with that procedure return where
they raised. Committed ahead of the code (v1.1171 red commit).
"""

import inspect
import math
from fractions import Fraction
from pathlib import Path

import pytest

import model_routing
from model_routing import (Completion, Executor, FakeProvider, Model, Procedure, ProcedureResult, Registry, Router,
                           Stats, Task, Workflow)
from model_routing import cli as cli_module

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "model_routing"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
NINES = 10 ** 4300 - 1  # 4,300 digits, the most the default limit converts, written apart from the code
BIG = 10 ** 400  # above the largest float, about 1.8 * 10**308
MARK = "(4.3 v1.1171; restated at v1.1171)"
CLAUSE = ("v1.1171, spec, code and tests: `Stats.mean_cost` computes a procedure key's mean cost as the exact quotient, "
          "so `Router.select`, `Executor.call` and `Executor.call_workflow` route past a procedure key of `10**400` "
          "trials where they ended in `OverflowError` (row PROCOVF1)")
LINE = ("- v1.1171 (2026-12-30): spec, code and tests (4.3, row PROCOVF1). `Stats.mean_cost` computes a procedure key's "
        "mean cost as the exact quotient rounded once, so a procedure key at 0 successes whose `trials` is above the "
        "largest float no longer ends `Router.select`, `Executor.call` or `Executor.call_workflow` with that procedure "
        "in `OverflowError`; no command routes a procedure, so every command's output is unchanged.")


def _fn(value, call):
    return ProcedureResult("done")


MODELS = [Model("f/small", "small", 0.2, 0.6, 100_000), Model("f/mid", "mid", 1.0, 3.0, 100_000)]
BARE = Procedure("shape", "v1", _fn, max_model_calls=0, max_tool_calls=1)  # names no model
WITH = Procedure("rules", "v1", _fn, max_model_calls=1, max_tool_calls=0, model="f/small")
PROCS = pytest.mark.parametrize("proc", [BARE, WITH], ids=["no-model", "with-model"])
COUNTS = pytest.mark.parametrize("trials", [BIG, NINES], ids=["10**400", "nines"])
MESSAGES = [{"role": "user", "content": "x"}]


def _mean(trials, cost, successes=0, route="proc:p@v1"):
    stats = Stats()
    stats.add("t", route, successes, trials, cost_usd=cost)
    return stats.mean_cost("t", route)


def _router(proc, trials, cost=2.5):
    stats = Stats()
    stats.add("t", proc.id, 0, trials, cost_usd=cost)
    stats.add("t", "f/mid", 40, 40)
    return Router(Registry(MODELS), {"t": Task("t", bar=0.5, min_samples=30)}, stats)


def _provider():
    return FakeProvider({m.id: (lambda messages: Completion("ok", 10, 2)) for m in MODELS})


def _workflow_router(proc, trials, cost=2.5):
    stats = Stats()
    stats.add("extract", proc.id, 0, trials, cost_usd=cost)
    stats.add_workflow_runs("wf", (("extract", proc.id), ("draft", "f/mid")), 40, 40, 0.1)
    tasks = {"extract": Task("extract", bar=0.5, min_samples=30), "draft": Task("draft", bar=0.5, min_samples=30)}
    return Router(Registry(MODELS), tasks, stats)


# --- the mean --------------------------------------------------------------------------------------------------------

@COUNTS
@pytest.mark.parametrize("cost", [0.0, 2.5], ids=["cost-0", "cost-2.5"])
def test_the_mean_above_the_largest_float_is_finite(trials, cost):
    mean = _mean(trials, cost)
    assert type(mean) is float and mean == 0.0  # 2.5 / 10**400 rounds to 0.0


def test_a_mean_above_the_largest_float_that_a_float_holds_is_the_quotient():
    mean = _mean(BIG, 1e300)
    assert math.isclose(mean, 1e-100, rel_tol=1e-15) and mean > 0.0
    assert _mean(NINES, 1e300) == 0.0  # about 10**-4000, below the least float


@pytest.mark.parametrize("trials", [1, 3, 7, 10 ** 6, 2 ** 53 - 1, 2 ** 53])
@pytest.mark.parametrize("cost", [0.0, 0.1, 2.5, 1e300])
def test_the_mean_is_v1_1170_s_quotient_at_counts_up_to_2_53(trials, cost):
    assert _mean(trials, cost) == cost / trials


def test_the_mean_at_1_or_more_successes_is_the_quotient_too():
    assert _mean(40, 0.1, successes=40) == 0.1 / 40 and _mean(7, 2.5, successes=3) == 2.5 / 7


def test_the_mean_above_2_53_is_rounded_once():
    trials = 2 ** 53 + 1  # rounds to 2**53 as a float, so v1.1170's quotient was 2**-53
    mean = _mean(trials, 1.0)
    assert mean == 2.0 ** -53 - 2.0 ** -106  # the float nearest 1 / (2**53 + 1), written apart from the code
    assert mean != 1.0 / trials and mean == float(Fraction(1, trials))


def test_the_mean_is_none_at_0_trials_and_for_a_key_with_no_cost():
    assert _mean(0, 0.0) is None
    stats = Stats()
    stats.add("t", "f/mid", 40, 40)
    assert stats.mean_cost("t", "f/mid") is None and Stats().mean_cost("t", "proc:p@v1") is None


# --- the calls that price a procedure --------------------------------------------------------------------------------

@PROCS
@COUNTS
@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
def test_select_weighs_the_procedure_in_either_flavor(proc, trials, flavor):
    decision = _router(proc, trials).select("t", flavor, procedures=[proc])
    assert decision.primary == "f/mid"
    [weighed] = [c for c in decision.candidates if c.model_id == proc.id]
    assert (weighed.successes, weighed.trials, weighed.quality_lb) == (0, trials, 0.0)
    assert (weighed.list_cost, weighed.routing_cost, weighed.reason) == (0.0, 0.0, "below_bar")


@PROCS
def test_select_at_10_308_trials_is_as_before(proc):
    decision = _router(proc, 10 ** 308).select("t", "cost_effective", procedures=[proc])
    [weighed] = [c for c in decision.candidates if c.model_id == proc.id]
    assert decision.primary == "f/mid" and weighed.reason == "below_bar"
    assert weighed.list_cost == 2.5e-308  # the float nearest 2.5 / 10**308, written apart from the code


@PROCS
@COUNTS
def test_executor_call_answers_by_the_model(proc, trials):
    result = Executor(_router(proc, trials), _provider()).call("t", MESSAGES, procedures=[proc])
    assert (result.model, result.text) == ("f/mid", "ok")


@PROCS
@COUNTS
def test_executor_call_workflow_runs(proc, trials):
    router = _workflow_router(proc, trials)
    decision = router.select_workflow(Workflow("wf", ["extract", "draft"], 0.5), procedures=[proc])
    run = Executor(router, _provider()).call_workflow(decision, {"extract": MESSAGES, "draft": MESSAGES},
                                                      procedures=[proc])
    assert run.failed_step is None and run.error is None
    assert run.routes == (("extract", proc.id), ("draft", "f/mid"))


@PROCS
@COUNTS
def test_select_workflow_reads_the_combination_not_the_step_key(proc, trials):
    decision = _workflow_router(proc, trials).select_workflow(Workflow("wf", ["extract", "draft"], 0.5),
                                                              procedures=[proc])
    assert decision.chosen.routes == (("extract", proc.id), ("draft", "f/mid"))
    assert decision.chosen.mean_cost_usd == 0.1 / 40


# --- the code --------------------------------------------------------------------------------------------------------

def test_the_code():
    source = inspect.getsource(Stats.mean_cost)
    assert "key, trials = (task, model_id), self.get(task, model_id)[1]\n" in source
    assert "return float(Fraction(self._cost[key]) / trials)\n" in source
    assert "return self._cost[key] / trials" not in source
    assert "(DESIGN 4.3 v1.1171)" in Stats.mean_cost.__doc__


def test_no_command_routes_a_procedure():
    assert "procedure" not in inspect.getsource(cli_module).lower()
    texts = {p.name: p.read_text(encoding="utf-8") for p in PACKAGE.glob("*.py")}  # review iter-1169 nit 4
    assert sorted(name for name, text in texts.items() if ".mean_cost(" in text) == ["router.py"]
    assert texts["router.py"].count(".mean_cost(") == 1
    assert sorted(name for name, text in texts.items() if "procedures=" in text) == ["demo.py", "executor.py"]
    assert "run_procedure_demo" not in texts["cli.py"]  # the demo that routes one is no command's


def test_the_one_other_division_by_a_key_s_trials_is_an_int_over_an_int():
    found = sorted((p.name, x.strip()) for p in PACKAGE.glob("*.py")
                   for x in p.read_text(encoding="utf-8").split("\n") if " / trials" in x)
    assert [name for name, _ in found] == ["router.py", "stats.py", "stats.py"]
    assert found[0][1] == "p = self.stats.escalations(task.name, cascade.id) / trials if trials else 0.0"
    assert 5 / BIG == 0.0 and BIG // 10 / BIG == 0.1  # Python divides two ints exactly and rounds once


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
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1171 a procedure key's mean cost computed exactly "
                                                         "(row PROCOVF1, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1170s_in_4_3():
    # named test_the_block_ends_4_3_after_v1_1170s until v1.1179 (row SHOWN3), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_workflow_runs_digits_v1_1170.py): ")
    assert lines[end].startswith("- v1.1179 a stats key's refused values and a split's seed shown by `_shown` ")  # from v1.1179 (row SHOWN3)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Commands", "  - No major version", "  - Not in this version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_procedure_mean_cost_v1_1171.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x and x.isascii()


def test_the_block_states_the_probe_the_rule_and_the_calls():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("At e009f2fe, by the slice's probe on 3.10", "`OverflowError: int too large to convert to float`",
                 "(model_routing/stats.py:771)", "(model_routing/router.py:1369)",
                 "`float(Fraction(cost_usd) / trials)`", "The mean is computed, not refused, for v1.1170's reasons",
                 "every count up to `2**53` among them", "`main` routes no procedure (model_routing/cli.py names none)",
                 "`Router.select_workflow` reads a combination's `workflow_runs`, not a step's procedure key",
                 "`escalations / trials` (model_routing/router.py:1298)", "(model_routing/stats.py:1426)",
                 "`5 / 10**400` is 0.0", "`model_routing.__all__` keeps its 93 names", "`from v1.1171 (row PROCOVF1)`",
                 "15,499 lines", "15,500", "tests/test_procedure_mean_cost_v1_1171.py"):
        assert text.count(item) >= 1, item


def test_the_two_restated_items_gain_their_clauses():
    lines = _lines()
    [item] = [x for x in lines if x.startswith("  - Not in this version: a procedure key's mean cost, `Stats.mean_cost`, "
                                               "is still `cost_usd / trials`, ")]
    assert item.endswith("by the slice's probe of `Stats.mean_cost` on such a key (row PROCOVF1), changed from v1.1171: "
                         "`Stats.mean_cost` computes it as the exact quotient, so that call returns a finite mean "
                         + MARK + ".")
    [v1_577] = [x for x in lines if x.startswith("- v1.577 a procedure key (row PROC1b): ")]
    assert ("`.mean_cost(task, model_id) -> float | None` that sum over the key's trials, None when it has none or is "
            "no procedure key, changed from v1.1171: the exact quotient rounded once to a float, so a `trials` above "
            "the largest float gives a finite mean " + MARK + ". `.merge` sums the costs.") in v1_577
    assert "\n".join(lines).count(MARK) == 3  # the two items and this block's Restated in place item


def test_the_changelog_holds_v1_1171_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1171_and_the_status_line_leads_with_it until v1.1172 (row DELOVF2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1171_and_its_clause_comes_second_in_the_status_line until v1.1175 (row PAIRC1),
    # whose clause made v1.1171's the line's last, and
    # test_the_changelog_holds_v1_1171_and_its_clause_ends_the_status_line until v1.1176 (row EST2),
    # whose clause pushed v1.1171's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-34] == LINE
    assert line[-35].startswith("- v1.1170 (2026-12-30): ")
    assert line[-33].startswith("- v1.1172 (2026-12-30): ")  # from v1.1172 (row DELOVF2)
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
    assert sum(x.startswith("- v1.1171 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row DELOVF2); v1.1171, " not in status and CLAUSE not in status  # from v1.1176 (row EST2), whose clause pushed v1.1171's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row CALTOK1)" not in status and "; v1.1166, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1167, " not in status and "(row DELOVF1)" not in status  # from v1.1172 (row DELOVF2)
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
