"""The LLMRouterBench rate-limit replay (DESIGN 12.7 v1.857, row E29a).

evidence/llmrouterbench/rate_limits.py runs evidence/routerbench/rate_limits.py's replay under a request limit
(12.33) on the LLMRouterBench matrix (12.18) at the eight bars of evidence/llmrouterbench/results.json, with its
own source, and evidence/llmrouterbench/rate-limits.json is its output. RouterBench's script and file are not
changed (their own tests pin them).
"""

import hashlib
import importlib.util
import json
import math
import os
import random
import sys
from pathlib import Path

import pytest

from model_routing import evaluate, load_outcomes
from test_evidence_routerbench_rate_limits import _matrix  # the hand matrix of v1.822 and v1.823

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "evidence" / "llmrouterbench" / "rate_limits.py"
ROUTERBENCH_SCRIPT = ROOT / "evidence" / "routerbench" / "rate_limits.py"
COMMITTED = ROOT / "evidence" / "llmrouterbench" / "rate-limits.json"
ROUTED = ROOT / "evidence" / "llmrouterbench" / "results.json"
CONVERTER = ROOT / "evidence" / "llmrouterbench" / "convert.py"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
BARS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)
FLAVORS = ("cost_effective", "cost_blind")
SUMMARY = ("success", "cost_usd", "calls_moved", "calls_refused", "moved_share", "refused_share")
MODULE = "_routerbench_rate_limits"
HELD_OUT_AT_SEED_0 = 5973


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # a dataclass reads its module from sys.modules
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def lrl():
    return _load("llmrouterbench_rate_limits_v1_857", SCRIPT)


@pytest.fixture(scope="module")
def small(lrl):
    return lrl.run(_matrix())


def _write_matrix(path, rows):
    path.write_text("".join(json.dumps({"task": o.task, "item": o.item, "model": o.model, "correct": o.correct,
                                        "cost_usd": o.cost_usd}) + "\n" for o in rows), encoding="utf-8")


# --- the script --------------------------------------------------------------------------------------------------


def test_the_script_loads_routerbench_s_replay_by_file_path_into_sys_modules(lrl):
    assert sys.modules[MODULE] is lrl.RB
    assert Path(lrl.RB.__file__).resolve() == ROUTERBENCH_SCRIPT
    # every constant but the bars and the source is RouterBench's, read from it
    assert (lrl.WORKERS, lrl.SEEDS) == (lrl.RB.WORKERS, lrl.RB.SEEDS) == (5, (0, 1, 2, 3, 4))
    assert lrl.table is lrl.RB.table


def test_a_second_load_reuses_the_registered_routerbench_module(lrl):
    again = _load("llmrouterbench_rate_limits_v1_857_again", SCRIPT)
    assert again.RB is lrl.RB is sys.modules[MODULE]


def test_the_bars_are_the_eight_of_the_results_file(lrl):
    assert lrl.BARS == BARS == tuple(json.loads(ROUTED.read_text(encoding="utf-8"))["config"]["bars"])


def test_the_source_names_the_pinned_dataset_its_licence_and_the_two_commands(lrl):
    convert = _load("llmrouterbench_convert_v1_857", CONVERTER)
    assert lrl.SOURCE == {
        "dataset": "https://huggingface.co/datasets/NPULH/LLMRouterBench",
        "file": convert.FILE,
        "revision": convert.REVISION,
        "licence": "MIT, as the dataset's LICENSE file states (evidence/llmrouterbench/RESULTS.md)",
        "regenerate": [
            "python evidence/llmrouterbench/convert.py --out llmrouterbench-matrix.jsonl",
            "python evidence/llmrouterbench/rate_limits.py --matrix llmrouterbench-matrix.jsonl "
            "--out evidence/llmrouterbench/rate-limits.json",
        ],
    }
    assert (convert.FILE, convert.REVISION, convert.LICENCE) == (
        "bench-release.tar.gz", "b95870f9e60c589e82f7972c91ffa8de9ca89f85", "MIT")


def test_run_is_routerbench_s_run_at_the_bars_with_this_source_in_place(lrl, small):
    expected = lrl.RB.run(_matrix(), bars=BARS)
    assert expected["source"] == lrl.RB.SOURCE != lrl.SOURCE
    expected["source"] = lrl.SOURCE
    assert json.dumps(small, indent=2) == json.dumps(expected, indent=2)  # the key order too
    assert list(small)[0] == "source" and small["config"]["bars"] == list(BARS)
    assert [(r["bar"], r["flavor"], r["limit_share"]) for r in small["rows"]] == [
        (bar, flavor, share) for bar in BARS for flavor in FLAVORS for share in (None, 1.0, 0.5, 0.25)]


def test_run_hands_back_a_copy_of_the_source(lrl):
    result = lrl.run(_matrix()[:3 * 80 * 3])
    result["source"]["regenerate"].append("changed")
    assert len(lrl.SOURCE["regenerate"]) == 2


@pytest.mark.skipif("fork" not in __import__("multiprocessing").get_all_start_methods(),
                    reason="the pool needs the fork start method")
def test_a_fork_pool_of_two_gives_the_one_process_dict(lrl, small):
    # the pool pickles `_seed_rows` by its module's name, which the script registered in sys.modules
    assert json.dumps(lrl.run(_matrix(), workers=2), indent=2) == json.dumps(small, indent=2)


def test_the_cli_writes_the_file_in_workers_and_leaves_no_part_file(lrl, small, tmp_path):
    matrix, out = tmp_path / "m.jsonl", tmp_path / "out.json"
    _write_matrix(matrix, _matrix())
    assert lrl.main(["--matrix", str(matrix), "--out", str(out)]) == 0  # WORKERS processes where fork is there
    assert out.read_text(encoding="utf-8") == json.dumps(small, indent=2) + "\n"
    assert not list(tmp_path.glob("*.part"))


def test_the_cli_table_is_routerbench_s_table(lrl, small, tmp_path, capsys):
    path = tmp_path / "rl.json"
    path.write_text(json.dumps(small, indent=2) + "\n", encoding="utf-8")
    assert lrl.main(["--table", str(path)]) == 0
    assert capsys.readouterr().out == lrl.RB.table(small) + "\n"


def test_the_cli_takes_matrix_with_out_or_table_alone(lrl, tmp_path, capsys):
    for argv in ([], ["--matrix", "m.jsonl"], ["--out", "o.json"], ["--table", "t.json", "--out", "o.json"],
                 ["--table", "t.json", "--matrix", "m.jsonl"]):
        with pytest.raises(SystemExit) as exc:
            lrl.main(argv)
        assert exc.value.code == 2
    capsys.readouterr()


def test_main_returns_2_with_one_error_line_on_a_missing_or_broken_matrix(lrl, tmp_path, capsys):
    broken = tmp_path / "broken.jsonl"
    broken.write_text("{not json\n", encoding="utf-8")
    gap = tmp_path / "gap.jsonl"
    _write_matrix(gap, [o for o in _matrix() if (o.item, o.model) != ("t1-01", "v/b")])
    for matrix in (tmp_path / "missing.jsonl", broken, gap):
        out = tmp_path / "out.json"
        assert lrl.main(["--matrix", str(matrix), "--out", str(out)]) == 2
        err = capsys.readouterr().err.strip().splitlines()
        assert len(err) == 1 and err[0].startswith("error: ")
        assert not out.exists() and not list(tmp_path.glob("*.part"))


# --- the committed file ------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def committed():
    return json.loads(COMMITTED.read_text(encoding="utf-8"))


def _rows(result, bar, flavor):
    return [r for r in result["rows"] if (r["bar"], r["flavor"]) == (bar, flavor)]


def test_the_committed_file_is_small_and_written_as_the_script_writes(committed):
    text = COMMITTED.read_text(encoding="utf-8")
    assert len(text.encode("utf-8")) < 300_000
    assert text == json.dumps(committed, indent=2) + "\n"


def test_the_committed_source_and_config_are_the_scripts(lrl, committed):
    rb = lrl.RB
    assert list(committed)[0] == "source" and committed["source"] == lrl.SOURCE
    assert committed["config"] == {
        "bars": list(BARS), "flavors": list(rb.FLAVORS), "seed": 0, "seeds": [0, 1, 2, 3, 4],
        "calibration_fraction": rb.CALIBRATION_FRACTION, "min_samples": rb.MIN_SAMPLES,
        "confidence": rb.CONFIDENCE, "max_fallbacks": rb.MAX_FALLBACKS, "rate_per_s": rb.RATE_PER_S,
        "window_s": rb.WINDOW_S, "batch_share": 0.0, "shares": list(rb.SHARES)}


def test_the_committed_counts_are_the_datasets(committed):
    routed = json.loads(ROUTED.read_text(encoding="utf-8"))
    models = sorted(s["strategy"][len("model:"):] for s in routed["summary"]
                    if s["strategy"].startswith("model:") and (s["bar"], s["flavor"]) == (0.1, "cost_effective"))
    assert committed["models"] == models and len(models) == 13
    assert committed["tasks"] == 9 == len(routed["tasks"])
    assert committed["held_out_calls"] == HELD_OUT_AT_SEED_0 == committed["held_out_calls_by_seed"][0]
    assert len(committed["held_out_calls_by_seed"]) == 5
    assert len(committed["rows"]) == 64
    assert [(r["bar"], r["flavor"], r["limit_share"]) for r in committed["rows"]] == [
        (bar, flavor, share) for bar in BARS for flavor in FLAVORS for share in (None, 1.0, 0.5, 0.25)]


def test_the_committed_full_limit_rows_are_the_unlimited_ones(committed):
    for bar in BARS:
        for flavor in FLAVORS:
            free, full = _rows(committed, bar, flavor)[:2]
            assert {k: full[k] for k in SUMMARY} == {k: free[k] for k in SUMMARY}
            assert full["calls_moved"] == full["calls_refused"] == 0
            assert full["spread"] == free["spread"]
            assert full["rpm_limits"] == free["peak_requests"] and free["rpm_limits"] is None


def test_the_committed_limits_follow_from_the_peaks(committed):
    limited = 0
    for bar in BARS:
        for flavor in FLAVORS:
            free, *rest = _rows(committed, bar, flavor)
            for row in rest:
                assert row["peak_requests"] is None
                assert row["rpm_limits"] == {m: max(1, math.floor(row["limit_share"] * n))
                                             for m, n in sorted(free["peak_requests"].items()) if n > 0}
                limited += 1
    assert limited == 48


def test_the_routerbench_file_beside_it_is_unchanged():
    # v1.844's sha256, which tests/test_evidence_routerbench_rate_limits.py pins too (row E28f)
    digest = hashlib.sha256((ROOT / "evidence" / "routerbench" / "rate-limits.json").read_bytes()).hexdigest()
    assert digest.startswith("c5f3d9ed")


# --- the pinned file (skips when it is not cached) ---------------------------------------------------------------


def test_each_unlimited_committed_row_is_evaluates_routed_success_and_cost_at_seed_0(lrl, committed,
                                                                                   llmrouterbench_pinned):
    code, _report, path = llmrouterbench_pinned
    assert code == 0
    outcomes = load_outcomes(path)
    rb = lrl.RB
    table, models = rb._table(outcomes)
    free = {}
    for bar in BARS:
        block = rb.routers(table, models, bar, 0)
        order = [(task, item) for task, (_, held) in block.items() for item in held]
        random.Random(0).shuffle(order)
        assert len(order) == HELD_OUT_AT_SEED_0
        for flavor in FLAVORS:
            summary, times = rb.replay(table, block, flavor, order)
            free[(bar, flavor)] = summary, rb.peaks(times)
    met = 0
    for row in evaluate(outcomes, list(BARS), seeds=[0])["summary"]:
        if row["strategy"] != "routed":
            continue
        summary, peak = free[(row["bar"], row["flavor"])]
        assert (summary["success"], summary["cost_usd"]) == (row["success"], row["cost_usd"])
        line = _rows(committed, row["bar"], row["flavor"])[0]
        assert {k: line[k] for k in SUMMARY} == summary and line["peak_requests"] == peak
        met += 1
    assert met == 16  # 8 bars and 2 flavors


@pytest.mark.skipif(not os.environ.get("LLMROUTERBENCH_RATE_LIMITS"),
                    reason="set LLMROUTERBENCH_RATE_LIMITS to regenerate the file from the pinned matrix")
def test_the_pinned_file_regenerates_the_committed_file_byte_for_byte(lrl, llmrouterbench_pinned, tmp_path):
    code, _report, path = llmrouterbench_pinned
    assert code == 0
    out = tmp_path / "rate-limits.json"
    assert lrl.main(["--matrix", str(path), "--out", str(out)]) == 0
    assert out.read_bytes() == COMMITTED.read_bytes()


# --- the spec ----------------------------------------------------------------------------------------------------


def _design_12_7():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [i for i, line in enumerate(lines) if line.startswith("### 12.7 ")]
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith(("### ", "## ")))
    while not lines[end - 1].strip():  # the blank line before the next heading
        end -= 1
    return lines[start:end]


def test_design_12_7_holds_the_llmrouterbench_rate_limits_bullet_before_the_pointer_to_12_33(committed):
    section = _design_12_7()
    opening = "- LLMRouterBench rate limits (v1.857, row E29a): "
    [bullet] = [line for line in section if line.startswith(opening)]
    # the pointer to 12.33 stays 12.7's last bullet (tests/test_design_budget.py, v1.827)
    assert section[-2] == bullet
    assert section[-1].startswith("- Rate limits (v1.822 to v1.826): ")
    for phrase in ("`python evidence/llmrouterbench/rate_limits.py --matrix PATH --out PATH`",
                   "It is a sibling script, not a dataset-neutral one, so RouterBench's script, commands and "
                   "`rate-limits.json` keep their bytes",
                   "registered in `sys.modules` as `_routerbench_rate_limits` so that a `fork` worker finds its "
                   "`_seed_rows`",
                   "`run(outcomes, bars=BARS, workers=workers)` with its `source` key replaced in place, still the "
                   "first key, by this script's `SOURCE`",
                   "`BARS` are the eight bars of `evidence/llmrouterbench/results.json`, 0.1 to 0.8",
                   "`--table PATH` prints that script's `table`",
                   "with `LLMROUTERBENCH_RATE_LIMITS` set, that the pinned file regenerates it byte for byte",
                   "Its table and reading in `RESULTS.md` are row E29b, and its `evidence` workflow line row E29c"):
        assert phrase in bullet, phrase
    counts = (f"{committed['tasks']} tasks, {len(committed['models'])} models, {committed['held_out_calls']:,} "
              f"held-out calls at seed 0 and {len(committed['rows'])} rows")
    assert counts == "9 tasks, 13 models, 5,973 held-out calls at seed 0 and 64 rows" and counts in bullet
    assert bullet.isascii()


def _changelog_line(version):
    found = [line for line in CHANGELOG.read_text(encoding="utf-8").split("\n") if line.startswith(f"- {version} ")]
    assert len(found) == 1, (version, len(found))
    return found[0]


def test_the_changelog_and_the_status_line_hold_v1_857():
    line = _changelog_line("v1.857")
    assert line.startswith("- v1.857 (2026-12-07): spec, code and tests (12.7, row E29a). ")
    for phrase in ("evidence/llmrouterbench/rate_limits.py runs RouterBench's rate-limit replay, loaded by file path",
                   "64 rows over the five seeds, 5,973 held-out calls at seed 0",
                   "RouterBench's script and file are unchanged"):
        assert phrase in line, phrase
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.857, 2026-12-07 (v1.857, spec, code and tests: the RouterBench rate-limit "
                             "replay runs on LLMRouterBench by a sibling script at the eight bars of its results file "
                             "(row E29a); v1.856, ")
