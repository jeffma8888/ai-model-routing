"""DESIGN 12.7 v1.822 (row E28a): RouterBench's held-out prompts replayed through the executor under a request limit.

`evidence/routerbench/rate_limits.py` routes each eval on its calibration half as 12.3 does, with two fallbacks,
sends every held-out prompt of one seed through `Executor.call` on a fake clock under one shared `RateLimiter`, and
reports, per bar and flavor, the unlimited replay and one replay at each share of each model's peak requests. The
tests run it on a small hand-made matrix (the share-1.0 replay is the unlimited one, the unlimited one is
`evaluate`'s routed success and cost at that seed, a low share moves calls) and check the committed file's shape.
"""

import importlib.util
import json
import math
import sys
from pathlib import Path

import pytest

from model_routing import Outcome, evaluate

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "evidence" / "routerbench" / "rate_limits.py"
COMMITTED = ROOT / "evidence" / "routerbench" / "rate-limits.json"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # a dataclass reads its module from sys.modules
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def rl():
    return _load("rate_limits_v1_822", SCRIPT)


@pytest.fixture(scope="module")
def convert():
    return _load("routerbench_convert_v1_822", ROOT / "evidence" / "routerbench" / "convert.py")


def _matrix():
    """Three evals of 80 prompts and three models: v/a cheap and right on 3 of 4, v/b dear and right on 19 of 20,
    v/c in between and right on 9 of 10 (fiction prices)."""
    rows = []
    for task in ("t1", "t2", "t3"):
        for n in range(80):
            item = f"{task}-{n:02d}"
            rows += [Outcome(task, item, "v/a", n % 4 != 0, 0.001),
                     Outcome(task, item, "v/b", n % 20 != 0, 0.03),
                     Outcome(task, item, "v/c", n % 10 != 0, 0.01)]
    return rows


@pytest.fixture(scope="module")
def small(rl):
    return rl.run(_matrix(), bars=(0.6, 0.8), shares=(1.0, 0.5, 0.25))


def _block(result, bar, flavor):
    return [row for row in result["rows"] if (row["bar"], row["flavor"]) == (bar, flavor)]


SUMMARY = ("success", "cost_usd", "calls_moved", "calls_refused", "moved_share", "refused_share")


def test_each_block_runs_unlimited_first_then_each_share(small):
    assert [(r["bar"], r["flavor"], r["limit_share"]) for r in small["rows"]] == [
        (bar, flavor, share) for bar in (0.6, 0.8) for flavor in ("cost_effective", "cost_blind")
        for share in (None, 1.0, 0.5, 0.25)]


def test_the_full_limit_moves_no_call_and_gives_the_unlimited_success_and_cost_exactly(small):
    for bar in (0.6, 0.8):
        for flavor in ("cost_effective", "cost_blind"):
            free, full = _block(small, bar, flavor)[:2]
            assert {k: full[k] for k in SUMMARY} == {k: free[k] for k in SUMMARY}
            assert full["calls_moved"] == full["calls_refused"] == 0
            assert full["rpm_limits"] == free["peak_requests"]


def test_the_unlimited_replay_is_evaluates_routed_success_and_cost_at_the_seed(small):
    summary = evaluate(_matrix(), [0.6, 0.8], seeds=[0])["summary"]
    for row in summary:
        if row["strategy"] != "routed":
            continue
        free = _block(small, row["bar"], row["flavor"])[0]
        assert (free["success"], free["cost_usd"]) == (row["success"], row["cost_usd"])


def test_a_quarter_of_the_peak_moves_or_refuses_calls(small):
    for row in small["rows"]:
        if row["limit_share"] == 0.25:
            assert row["calls_moved"] + row["calls_refused"] > 0
            assert row["moved_share"] == row["calls_moved"] / small["held_out_calls"]
            assert row["refused_share"] == row["calls_refused"] / small["held_out_calls"]


def test_a_limit_is_its_share_of_the_peak_rounded_down_and_at_least_one(rl):
    assert rl.limits_at({"v/a": 9, "v/b": 1, "v/c": 0}, 0.25) == {"v/a": {"rpm_limit": 2}, "v/b": {"rpm_limit": 1}}
    assert rl.limits_at({"v/a": 9}, 1.0) == {"v/a": {"rpm_limit": 9}}


def test_the_peak_window_prunes_as_the_limiter_does(rl):
    # the limiter keeps a reservation at t while now - t < window_s, so one at 0.0 is gone at 60.0
    assert rl.peaks({"v/a": [0.0, 59.9, 60.0], "v/b": [0.0, 59.9]}) == {"v/a": 2, "v/b": 2}


def test_the_replay_is_the_same_on_a_second_run(rl, small):
    assert rl.run(_matrix(), bars=(0.6, 0.8), shares=(1.0, 0.5, 0.25)) == small


def test_the_cli_writes_the_file_and_leaves_no_part_file(rl, tmp_path):
    matrix, out = tmp_path / "m.jsonl", tmp_path / "out.json"
    matrix.write_text("".join(json.dumps({"task": o.task, "item": o.item, "model": o.model, "correct": o.correct,
                                          "cost_usd": o.cost_usd}) + "\n" for o in _matrix()), encoding="utf-8")
    assert rl.main(["--matrix", str(matrix), "--out", str(out)]) == 0
    written = json.loads(out.read_text(encoding="utf-8"))
    assert written == json.loads(json.dumps(rl.run(_matrix())))
    assert not list(tmp_path.glob("*.part"))


# --- the committed file ---------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def committed():
    return COMMITTED.read_text(encoding="utf-8")


def test_the_committed_file_is_small_and_written_as_the_script_writes(committed):
    assert len(committed.encode("utf-8")) < 300_000
    assert committed == json.dumps(json.loads(committed), indent=2) + "\n"


def test_the_committed_config_and_source_are_the_scripts(rl, convert, committed):
    result = json.loads(committed)
    assert result["config"] == {
        "bars": list(rl.BARS), "flavors": list(rl.FLAVORS), "seed": rl.SEED,
        "calibration_fraction": rl.CALIBRATION_FRACTION, "min_samples": rl.MIN_SAMPLES,
        "confidence": rl.CONFIDENCE, "max_fallbacks": rl.MAX_FALLBACKS, "rate_per_s": rl.RATE_PER_S,
        "window_s": rl.WINDOW_S, "batch_share": 0.0, "shares": list(rl.SHARES)}
    assert result["source"] == rl.SOURCE
    assert result["source"]["revision"] == convert.REVISION
    assert result["source"]["file"] == convert.FILENAME
    routed = json.loads((ROOT / "evidence" / "routerbench" / "results.json").read_text(encoding="utf-8"))
    assert result["config"]["bars"] == routed["config"]["bars"]
    assert result["config"]["flavors"] == routed["config"]["flavors"]
    assert result["tasks"] == len(routed["tasks"]) == 65
    assert len(result["models"]) == 11


def test_the_committed_full_limit_rows_are_the_unlimited_ones(committed):
    result = json.loads(committed)
    rows = result["rows"]
    assert len(rows) == 4 * 2 * 4
    for i in range(0, len(rows), 4):
        free, full = rows[i], rows[i + 1]
        assert (free["limit_share"], full["limit_share"]) == (None, 1.0)
        assert {k: full[k] for k in SUMMARY} == {k: free[k] for k in SUMMARY}
        assert free["calls_moved"] == free["calls_refused"] == full["calls_moved"] == full["calls_refused"] == 0
        assert full["rpm_limits"] == free["peak_requests"]


def test_the_committed_limits_and_shares_follow_from_the_peaks(rl, committed):
    result = json.loads(committed)
    calls = result["held_out_calls"]
    for i in range(0, len(result["rows"]), 4):
        block = result["rows"][i:i + 4]
        peak = block[0]["peak_requests"]
        assert sum(peak.values()) > 0
        for row, share in zip(block[1:], rl.SHARES):
            assert row["limit_share"] == share
            assert row["rpm_limits"] == {m: v["rpm_limit"] for m, v in rl.limits_at(peak, share).items()}
            assert row["moved_share"] == row["calls_moved"] / calls
            assert row["refused_share"] == row["calls_refused"] / calls
            assert 0 <= row["success"] <= 1 and math.isfinite(row["cost_usd"])


# --- the spec ---------------------------------------------------------------------------------------------------------


def _design_12_7():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [i for i, x in enumerate(lines) if x.startswith("### 12.7 ")]
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("### "))
    return lines[start:end]


def test_design_12_7_holds_the_rate_limits_bullet():
    [bullet] = [x for x in _design_12_7() if x.startswith("- Rate limits (v1.822, row E28a): ")]
    for phrase in ("`max_fallbacks` 2, the `Task` default", "`random.Random(SEED).shuffle`",
                   "call `i` at `i / RATE_PER_S` seconds", "one `RateLimiter` shared by every eval's executor",
                   "rounded down and at least 1, a model it never called left with no limit",
                   "counts as a wrong answer that cost nothing",
                   "`evaluate`'s routed success and cost at that seed with no fallback",
                   "A share-1.0 replay whose summary differs from the unlimited one raises `RuntimeError`",
                   "the `evidence` workflow does not run it yet (row E28c)",
                   "`tests/test_evidence_routerbench_rate_limits.py`"):
        assert phrase in bullet, phrase


def test_the_changelog_ends_with_v1_822():
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-1]
    assert last.startswith("- v1.822 (2026-12-05): spec, code, data and tests (12.7, row E28a). ")
