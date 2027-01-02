"""DESIGN 4.3 v1.1170 (row WFOVF1): `workflow_candidates` and `calibrate`'s combination table compute a combination's
mean cost as the exact quotient of its summed cost by its `trials`, rounded once, where `cost_usd / trials` raised
`OverflowError` for a `trials` above the largest float, and `Stats.load` refuses a `workflow_runs` row after which its
combination holds a count past the interpreter's digit limit, naming the file, `trials`, the combination and the row.
Committed ahead of the code (v1.1170 red commit).
"""

import contextlib
import inspect
import io
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats, Workflow, main, workflow_candidates
from model_routing import cli as cli_module
from model_routing import stats as stats_module
from model_routing.demo import run_demo

pytestmark = pytest.mark.skipif(not hasattr(sys, "get_int_max_str_digits"), reason="no digit limit before 3.10.7")

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "model_routing"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
NINES = 10 ** 4300 - 1  # 4,300 digits, the most the default limit converts, written apart from the code
BIG = 10 ** 400  # above the largest float, about 1.8 * 10**308
WF, STEPS = "review", ("extract", "verify")
PAIRS = (("extract", "a/x"), ("verify", "a/y"))
ROUTES = [{"step": step, "route": route} for step, route in PAIRS]
DEMO_PAIRS = (("demo_extract", "demo/atlas-max"), ("demo_verify", "demo/atlas-max"))
MARK = "(4.3 v1.1170; restated at v1.1170)"
W310 = "Exceeds the limit (4300) for integer string conversion; use sys.set_int_max_str_digits() to increase the limit"
CLAUSE = ("v1.1170, spec, code and tests: `workflow_candidates` and `calibrate`'s combination table compute a "
          "combination's mean cost as the exact quotient, and `Stats.load` refuses a `workflow_runs` row that leaves "
          "its combination holding a count past the interpreter's digit limit, naming the file and the row, so "
          "`select-workflow` over a combination of `10**400` runs prints its decision where it ended in "
          "`OverflowError` (row WFOVF1)")
LINE = ("- v1.1170 (2026-12-30): spec, code and tests (4.3, row WFOVF1). `workflow_candidates` and `calibrate`'s "
        "combination table compute a combination's mean cost as the exact quotient rounded once, so a combination at "
        "0 successes whose `trials` is above the largest float no longer ends `select-workflow`, `promote --workflow` "
        "or `calibrate` in `OverflowError`, and `Stats.load` refuses a `workflow_runs` row that leaves its combination "
        "holding a count past the interpreter's digit limit, naming the file and the row.")


def interpreter_words(value):
    """The interpreter's own words for an int its limit does not convert, read from it, since they differ by version."""
    with pytest.raises(ValueError) as info:
        repr(value)
    return str(info.value)


def words(value, workflow=WF, pairs=PAIRS):
    """The block's Messages item, less the path and the row, written apart from the code."""
    return f"cannot load trials on workflow {workflow!r} on {pairs!r}: {interpreter_words(value)}"


def _row(trials=NINES, workflow=WF, routes=ROUTES, successes=0, cost_usd=0.0):
    return {"workflow": workflow, "routes": routes, "successes": successes, "trials": trials, "cost_usd": cost_usd}


def _write(path, rows, stats=(), **more):
    path.write_text(json.dumps({"stats": list(stats), "workflow_runs": rows, **more}), encoding="utf-8")
    return path


def _message(path):
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert type(info.value) is ValueError
    assert info.value.__cause__ is None and info.value.__suppress_context__
    return str(info.value)


@contextlib.contextmanager
def _limit(digits):
    held = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(digits)
    try:
        yield
    finally:
        sys.set_int_max_str_digits(held)


def _run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def _candidate(trials, cost, successes=0):
    stats = Stats()
    stats.add_workflow_runs(WF, PAIRS, successes, trials, cost)
    [candidate] = workflow_candidates(Workflow(WF, STEPS, 0.8), stats)
    return candidate


# --- the mean --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("trials", [BIG, NINES], ids=["10**400", "nines"])
@pytest.mark.parametrize("cost", [0.0, 2.5], ids=["cost-0", "cost-2.5"])
def test_the_mean_above_the_largest_float_is_finite(trials, cost):
    candidate = _candidate(trials, cost)
    assert type(candidate.mean_cost_usd) is float and candidate.mean_cost_usd == 0.0  # 2.5 / 10**400 rounds to 0.0
    assert (candidate.successes, candidate.trials, candidate.cost_usd) == (0, trials, cost)
    assert (candidate.quality_lb, candidate.admitted, candidate.reason) == (0.0, False, "below_bar")


def test_a_mean_above_the_largest_float_that_a_float_holds_is_the_quotient():
    mean = _candidate(BIG, 1e300).mean_cost_usd
    assert math.isclose(mean, 1e-100, rel_tol=1e-15) and mean > 0.0


@pytest.mark.parametrize("trials", [1, 3, 7, 10 ** 6, 2 ** 53 - 1, 2 ** 53])
@pytest.mark.parametrize("cost", [0.0, 0.1, 2.5, 1e300])
def test_the_mean_is_v1_1169_s_quotient_at_counts_up_to_2_53(trials, cost):
    assert _candidate(trials, cost).mean_cost_usd == cost / trials


def test_the_mean_above_2_53_is_rounded_once():
    trials = 2 ** 53 + 1  # rounds to 2**53 as a float, so v1.1169's quotient was 2**-53
    mean = _candidate(trials, 1.0).mean_cost_usd
    assert mean == 2.0 ** -53 - 2.0 ** -106  # the float nearest 1 / (2**53 + 1), written apart from the code
    assert mean != 1.0 / trials and mean == float(Fraction(1, trials))


def test_the_mean_at_0_trials_is_none():
    assert _candidate(0, 0.0).mean_cost_usd is None


# --- Stats.load ------------------------------------------------------------------------------------------------------

def test_two_rows_at_the_limit_are_refused_naming_the_file_trials_the_combination_and_the_row(tmp_path):
    row = _row()
    path = _write(tmp_path / "stats.json", [row, row])
    assert _message(path) == f"{path}: {words(2 * NINES)}: {row!r}"
    if sys.version_info[:2] == (3, 10):
        assert interpreter_words(2 * NINES) == W310


def test_three_rows_are_refused_at_the_third_whose_sum_passes(tmp_path):
    third = _row(4 * 10 ** 4299 + 2)
    path = _write(tmp_path / "stats.json", [_row(4 * 10 ** 4299), _row(4 * 10 ** 4299 + 1), third])
    assert _message(path) == f"{path}: {words(12 * 10 ** 4299 + 3)}: {third!r}"
    two = _write(tmp_path / "two.json", [_row(4 * 10 ** 4299), _row(4 * 10 ** 4299 + 1)])
    assert Stats.load(two).workflow_runs(WF) == {PAIRS: (0, 8 * 10 ** 4299 + 1, 0.0)}  # 4,300 digits, within it


def test_such_a_row_is_refused_after_a_bad_stats_row(tmp_path):
    bad = {"task": "t"}
    alone = _message(_write(tmp_path / "alone.json", [], stats=[bad]))
    path = _write(tmp_path / "stats.json", [_row(), _row()], stats=[bad])
    assert _message(path) == alone.replace(str(tmp_path / "alone.json"), str(path), 1)
    assert "cannot load trials on workflow" not in alone


def test_such_a_row_is_refused_ahead_of_a_later_bad_row_and_the_file_s_other_lists(tmp_path):
    row = _row()
    path = _write(tmp_path / "stats.json", [row, row, {"workflow": WF}], results_sha256="no list",
                  results_items="no list")
    assert _message(path) == f"{path}: {words(2 * NINES)}: {row!r}"


def test_a_row_add_workflow_runs_refuses_keeps_its_words(tmp_path):
    row, bad = _row(), _row(2, successes=3)
    path = _write(tmp_path / "stats.json", [row, bad, row])
    assert _message(path) == f"{path}: invalid counts: successes=3, trials=2: {bad!r}"
    ceiling = _row(10 ** 200, successes=1)
    path = _write(tmp_path / "ceiling.json", [_row(5), ceiling])
    assert _message(path) == (f"{path}: trials would be {10 ** 200 + 5} on workflow {WF!r} on {PAIRS!r} at "
                              f"successes=1, too large for the bound's floating-point arithmetic: {ceiling!r}")


def test_combinations_within_the_limit_load_as_at_v1_1169(tmp_path):
    other = [{"step": "extract", "route": "a/z"}, {"step": "verify", "route": "a/y"}]
    path = _write(tmp_path / "stats.json", [_row(NINES - BIG), _row(routes=other), _row(workflow="other"),
                                            _row(BIG, cost_usd=2.5)])  # the first combination at NINES, 4,300 digits
    stats = Stats.load(path)
    assert stats.workflow_runs(WF) == {PAIRS: (0, NINES, 2.5),
                                       (("extract", "a/z"), ("verify", "a/y")): (0, NINES, 0.0)}
    assert stats.workflow_runs("other") == {PAIRS: (0, NINES, 0.0)}
    stats.save(tmp_path / "out.json")
    again = Stats.load(tmp_path / "out.json")
    assert [again.workflow_runs(w) for w in ("other", WF)] == [stats.workflow_runs(w) for w in ("other", WF)]


def test_a_lowered_limit_refuses_a_sum_it_passes(tmp_path):
    row = _row(10 ** 640 - 1)
    path = _write(tmp_path / "stats.json", [row, row])
    with _limit(640):
        text = f"{path}: {words(2 * (10 ** 640 - 1))}: {row!r}"
        assert "640" in text
        assert _message(path) == text
    assert Stats.load(path).workflow_runs(WF) == {PAIRS: (0, 2 * (10 ** 640 - 1), 0.0)}  # under the default limit


def test_add_workflow_runs_merge_and_save_are_as_at_v1_1169(tmp_path):
    stats = Stats()
    stats.add_workflow_runs(WF, PAIRS, 0, NINES, 0.0)
    stats.add_workflow_runs(WF, PAIRS, 0, NINES, 0.0)
    one, other = Stats(), Stats()
    one.add_workflow_runs(WF, PAIRS, 0, NINES, 0.0)
    other.add_workflow_runs(WF, PAIRS, 0, NINES, 0.0)
    assert stats.workflow_runs(WF) == one.merge(other).workflow_runs(WF) == {PAIRS: (0, 2 * NINES, 0.0)}
    with pytest.raises(ValueError) as info:
        stats.save(tmp_path / "stats.json")
    assert str(info.value) == words(2 * NINES).replace("cannot load ", "cannot save ", 1)
    assert list(tmp_path.iterdir()) == []


# --- the commands ----------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    folder = tmp_path_factory.mktemp("demo") / "demo"
    with contextlib.redirect_stdout(io.StringIO()):
        run_demo(folder)
    return folder


def _demo_row(trials, cost_usd=0.0):
    return _row(trials, workflow="demo_review", routes=[{"step": s, "route": r} for s, r in DEMO_PAIRS],
                cost_usd=cost_usd)


def _demo_stats(demo, path, rows):
    raw = json.loads((demo / "stats.json").read_text(encoding="utf-8"))
    path.write_text(json.dumps({**raw, "workflow_runs": rows}), encoding="utf-8")
    return path


def _select(demo, path, extra=()):
    return ["select-workflow", "demo_review", "--workflows", str(demo / "workflows.json"), "--stats", str(path),
            "--tasks", str(demo / "workflow-tasks.json"), "--registry", str(demo / "models.json")] + list(extra)


def _promote(demo, path, tmp_path):
    results = tmp_path / "workflow-results.jsonl"
    other = [{"step": s, "route": "demo/atlas-mid"} for s, _ in DEMO_PAIRS]
    mine = [{"step": s, "route": r} for s, r in DEMO_PAIRS]
    results.write_text("".join(json.dumps({"workflow": "demo_review", "item": f"i{i}", "routes": routes,
                                           "correct": True, "cost_usd": 0.001}) + "\n"
                               for i in range(3) for routes in (mine, other)), encoding="utf-8")
    return ["promote", "--workflow", "demo_review", "--workflows", str(demo / "workflows.json"), "--results",
            str(results), "--stats", str(path), "--current", "demo_extract=demo/atlas-mid,demo_verify=demo/atlas-mid",
            "--challenger", "demo_extract=demo/atlas-max,demo_verify=demo/atlas-max", "--margin", "0.05",
            "--tasks", str(demo / "workflow-tasks.json"), "--registry", str(demo / "models.json")]


def _calibrate(demo, path, tmp_path):
    results = tmp_path / "results.jsonl"
    results.write_text(json.dumps({"task": "demo_faithfulness_judge", "model": "demo/atlas-max", "correct": True})
                       + "\n", encoding="utf-8")
    return ["calibrate", "--results", str(results), "--stats", str(path)]


@pytest.mark.parametrize("extra", [[], ["--json"]], ids=["text", "json"])
@pytest.mark.parametrize("cost", [0.0, 2.5], ids=["cost-0", "cost-2.5"])
def test_select_workflow_over_one_row_prints_its_decision(demo, tmp_path, extra, cost):
    path = _demo_stats(demo, tmp_path / "stats.json", [_demo_row(BIG, cost)])
    before = path.read_bytes()
    code, out, err = _run(_select(demo, path, extra))
    assert (code, out) == (3, "")
    assert err.startswith("error: no combination of workflow 'demo_review' is admitted (1 weighed: 1 generator)\n")
    [shown] = [x for x in err.split("\n") if x.startswith("demo_extract=demo/atlas-max, demo_verify=demo/atlas-max ")]
    assert f"0/{BIG}" in shown and shown.split()[-2:] == ["0.000000", "generator"]
    assert path.read_bytes() == before


def test_promote_workflow_over_one_row_names_the_challenger_not_admitted(demo, tmp_path):
    path = _demo_stats(demo, tmp_path / "stats.json", [_demo_row(BIG)])
    code, out, err = _run(_promote(demo, path, tmp_path))
    assert (code, out) == (3, "")
    assert err == ("error: challenger demo_extract=demo/atlas-max, demo_verify=demo/atlas-max is not admitted on "
                   "workflow demo_review: generator\n")


@pytest.mark.parametrize("cost", [0.0, 2.5], ids=["cost-0", "cost-2.5"])
def test_calibrate_over_one_row_prints_its_tables(demo, tmp_path, cost):
    path = _demo_stats(demo, tmp_path / "stats.json", [_demo_row(BIG, cost)])
    code, out, err = _run(_calibrate(demo, path, tmp_path))
    assert (code, err) == (0, "")
    [shown] = [x for x in out.split("\n") if x.startswith("demo_review ")]
    assert f" {BIG} " in shown and shown.split()[-1] == "0.000000"
    assert Stats.load(path).workflow_runs("demo_review") == {DEMO_PAIRS: (0, BIG, cost)}


@pytest.mark.parametrize("command", ["select-text", "select-json", "promote", "calibrate"])
def test_each_command_over_two_rows_prints_load_s_line_and_keeps_the_file(demo, tmp_path, command):
    row = _demo_row(NINES)
    path = _demo_stats(demo, tmp_path / "stats.json", [row, row])
    before = path.read_bytes()
    args = {"select-text": lambda: _select(demo, path), "select-json": lambda: _select(demo, path, ["--json"]),
            "promote": lambda: _promote(demo, path, tmp_path), "calibrate": lambda: _calibrate(demo, path, tmp_path)}
    code, out, err = _run(args[command]())
    text = words(2 * NINES, workflow="demo_review", pairs=DEMO_PAIRS)
    assert (code, out) == (2, "") and err == f"error: {path}: {text}: {row!r}\n"
    assert path.read_bytes() == before


# --- the code --------------------------------------------------------------------------------------------------------

def test_the_code():
    load = inspect.getsource(Stats.load)
    check = '_unsaved({"stats": [], "workflow_runs": [{"trials": stats._workflows[key][1]}]}, [key], "load")'
    assert load.count(check) == 1 and load.count("DESIGN 4.3 v1.1170 (row WFOVF1)") == 1
    at = load.index(check)
    assert load.index("stats.add_workflow_runs(*key, row[\"successes\"], row[\"trials\"], row[\"cost_usd\"])") < at
    assert at < load.index("except ValueError as exc:", at) < load.index('"results_sha256" in raw', at)
    assert "(DESIGN 4.3 v1.1170)" in Stats.load.__doc__
    assert "DESIGN 4.3 v1.1169, v1.1170" in stats_module._unsaved.__doc__
    candidates = inspect.getsource(workflow_candidates)
    assert "float(Fraction(cost) / trials) if trials else None" in candidates and "cost / trials" not in candidates
    assert "(DESIGN 4.3 v1.1170)" in workflow_candidates.__doc__
    table = inspect.getsource(cli_module._combination_table)
    assert 'f"{float(Fraction(cost) / t):.6f}"' in table and "cost / t:" not in table
    assert "(4.3 v1.1170)" in cli_module._combination_table.__doc__
    assert cli_module.Fraction is Fraction and stats_module.Fraction is Fraction


def test_the_package_keeps_its_names_and_stays_under_the_readme_s_rounding():
    assert len(model_routing.__all__) == 93 and "_unsaved" not in model_routing.__all__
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
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1170 a combination's mean cost computed exactly, and "
                                                         "its rows summed past the interpreter's digit limit refused "
                                                         "when loaded (row WFOVF1, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1169s_and_v1_1171s_follows_it():
    # named test_the_block_ends_4_3_after_v1_1169s until v1.1171 (row PROCOVF1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_stats_load_digits_v1_1169.py): ")
    assert lines[end].startswith("- v1.1171 a procedure key's mean cost computed ")  # from v1.1171 (row PROCOVF1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - Commands", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_workflow_runs_digits_v1_1170.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x and x.isascii()


def test_the_block_states_the_probe_the_rule_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("At 0ab9f18a, by the slice's probe on 3.10", "`OverflowError: int too large to convert to float`",
                 "(model_routing/stats.py:1426)", "(model_routing/cli.py:955)", "`float(Fraction(cost_usd) / trials)`",
                 "The mean is computed, not refused (the row asks which and why)",
                 "v1.1169's check on a key's row (4.3 v1.1169)", "154 digits, under 640",
                 "`ValueError: <path>: cannot load trials on workflow '<workflow>' on <routes>: <the error>: <row>`",
                 "`<path>: cannot load trials on workflow 'demo_review' on (('demo_extract', 'demo/atlas-max'), "
                 "('demo_verify', 'demo/atlas-max')): " + W310 + ": `",
                 "`error: no combination of workflow 'demo_review' is admitted (1 weighed: 1 generator)`",
                 "`error: challenger demo_extract=demo/atlas-max, demo_verify=demo/atlas-max is not admitted on "
                 "workflow demo_review: generator`",
                 "`error: FILE: cannot load trials on workflow 'demo_review' on `",
                 "where v1.1169's `calibrate` printed `.save`'s line", "(row PROCOVF1)",
                 "`model_routing.__all__` keeps its 93 names", "`from v1.1170 (row WFOVF1)`", "15,499 lines",
                 "15,500", "tests/test_workflow_runs_digits_v1_1170.py"):
        assert text.count(item) >= 1, item


def test_the_two_restated_items_gain_their_clauses():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1169 rows of one key summed past the interpreter's "
                                                         "digit limit refused when loaded (row PRTDIG1, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    items = {x.split(":", 1)[0]: x for x in lines[at + 1:end]}
    assert items["  - Not in this version"].endswith(
        "by the slice's probe (row WFOVF1), changed from v1.1170: `Stats.load` refuses those two rows naming the file, "
        "`trials`, the combination and the row, and `workflow_candidates` computes the one row's mean cost as the "
        "exact quotient, so `select-workflow` prints its decision " + MARK + ".")
    [admission] = [x for x in lines if x.startswith(
        "  - admission: `workflow_candidates(workflow, stats) -> list[WorkflowCandidate]`, ")]
    assert ("`mean_cost_usd` (`cost_usd / trials`, None at 0 trials, changed from v1.1170: the exact quotient rounded "
            "once to a float, so a `trials` above the largest float gives a finite mean " + MARK + "), `admitted` "
            "and `reason`, ") in admission
    assert "\n".join(lines).count(MARK) == 3  # the two items and this block's Restated in place item


def test_the_changelog_holds_v1_1170_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1170_and_the_status_line_leads_with_it until v1.1171 (row PROCOVF1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1170_and_its_clause_comes_second_in_the_status_line until v1.1174 (row DELOVF4),
    # whose clause made v1.1170's the line's last, and
    # test_the_changelog_holds_v1_1170_and_its_clause_ends_the_status_line until v1.1175 (row PAIRC1),
    # whose clause pushed v1.1170's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-35] == LINE
    assert line[-36].startswith("- v1.1169 (2026-12-29): ")
    assert line[-34].startswith("- v1.1171 (2026-12-30): ")  # from v1.1171 (row PROCOVF1)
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
    assert sum(x.startswith("- v1.1170 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row PROCOVF1); v1.1170, " not in status and CLAUSE not in status  # from v1.1175 (row PAIRC1), whose clause pushed v1.1170's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row STTOK2)" not in status and "; v1.1165, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1166, " not in status and "(row CALTOK1)" not in status  # from v1.1171 (row PROCOVF1)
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
