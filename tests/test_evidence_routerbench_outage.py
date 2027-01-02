"""DESIGN 12.36 v1.863 (row E30a): RouterBench's held-out prompts replayed while one model is down.

`evidence/routerbench/outage.py` runs `evidence/routerbench/rate_limits.py`'s replay with no rate limiter: per bar,
flavor and seed the unlimited replay's most-used model fails every call over the middle half of the shuffled order,
once with no health rule and once with `open_after_errors` 3 and `open_for_s` 60.0 (DESIGN 7 v1.836). The tests run
it on a small hand-made matrix with `open_for_s` 1.0, so each eval's stretch holds several openings: with no rule each
stretch call routed first to the down model fails once; with the rule each eval's failures after its first 3 are at
least `open_for_s` apart, so an opening costs at most 3 failed calls. They check the committed file's shape and its
seed-0 fields against rate-limits.json, and with `ROUTERBENCH_OUTAGE` set to the converted matrix regenerate it.
v1.864 (row T124) adds the loader's symlink case and two hand-counted blocks that pin `success` and `cost_usd`.
From v1.865 (row DOC75) the spec bullet is 12.36's, moved word for word out of 12.33. v1.867 (row E30b) adds
`--table`, tested on a hand-built result, and RESULTS.md's `## While one model is down`, whose table and every number
of whose reading they rebuild from the committed file.
"""

import hashlib
import importlib.util
import json
import math
import os
import random
import sys
import types
from pathlib import Path

import pytest

from model_routing import Outcome, Router, Stats, Task

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "evidence" / "routerbench" / "outage.py"
RATE_LIMITS = ROOT / "evidence" / "routerbench" / "rate_limits.py"
COMMITTED = ROOT / "evidence" / "routerbench" / "outage.json"
RATE_LIMITS_FILE = ROOT / "evidence" / "routerbench" / "rate-limits.json"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MODULE = "_routerbench_rate_limits"
BARS = (0.6, 0.7, 0.8, 0.9)
FLAVORS = ("cost_effective", "cost_blind")
RATE_LIMITS_SHA256 = "c5f3d9ede95df3b0c58fbea8c2658207630eb23a658e56dda2f7e05408e116d9"  # v1.854's file
OUTAGE_SHA256 = "f0d1d1af3831594622255f5f93472c4795b5adca8d27bcb71edabb0fa95c9da2"  # v1.863's file
ROW_KEYS = ["bar", "flavor", "open_after_errors", "down_model", "no_outage_success", "no_outage_cost_usd",
            "down_calls", "success", "cost_usd", "failed_calls", "calls_moved", "calls_failed_whole", "moved_share",
            "down_model_by_seed", "spread"]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # a dataclass reads its module from sys.modules
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def ro():
    return _load("routerbench_outage_v1_863", SCRIPT)


def _matrix():
    """RouterBench's rate-limit test matrix: three evals of 80 prompts and three models, v/a cheap and right on 3
    of 4, v/b dear and right on 19 of 20, v/c in between and right on 9 of 10, each cost times 1 to 5 by prompt."""
    rows = []
    for task in ("t1", "t2", "t3"):
        for n in range(80):
            item, k = f"{task}-{n:02d}", 1 + n % 5
            rows += [Outcome(task, item, "v/a", n % 4 != 0, 0.001 * k),
                     Outcome(task, item, "v/b", n % 20 != 0, 0.03 * k),
                     Outcome(task, item, "v/c", n % 10 != 0, 0.01 * k)]
    return rows


@pytest.fixture(scope="module")
def small(ro):
    return ro.run(_matrix(), bars=(0.6, 0.8), open_for_s=1.0)


def _write_matrix(path, rows):
    path.write_text("".join(json.dumps({"task": o.task, "item": o.item, "model": o.model, "correct": o.correct,
                                        "cost_usd": o.cost_usd}) + "\n" for o in rows), encoding="utf-8")


def _block(ro, bar, seed):
    table, models = ro.RB._table(_matrix())
    block = ro.RB.routers(table, models, bar, seed)
    order = [(task, item) for task, (_, held) in block.items() for item in held]
    random.Random(seed).shuffle(order)
    return table, block, order


# --- the script --------------------------------------------------------------------------------------------------


def test_the_script_loads_the_rate_limit_replay_by_file_path_under_its_registered_name(ro):
    module = sys.modules[MODULE]
    assert ro.RB is module and Path(module.__file__).resolve() == RATE_LIMITS.resolve()
    assert (ro.BARS, ro.FLAVORS, ro.SEEDS, ro.WORKERS) == (module.BARS, module.FLAVORS, module.SEEDS, module.WORKERS)
    assert ro._rate_limits() is module  # a second load reuses it


def test_a_registered_module_from_another_file_is_refused_with_an_import_error(ro, monkeypatch, tmp_path):
    other = types.ModuleType(MODULE)
    other.__file__ = str(tmp_path / "rate_limits.py")
    monkeypatch.setitem(sys.modules, MODULE, other)
    with pytest.raises(ImportError, match="not .*rate_limits.py"):
        ro._rate_limits()


def test_a_copy_beside_a_symlink_to_the_rate_limit_script_reuses_the_module_it_loaded(ro, monkeypatch, tmp_path):
    # v1.864 (row T124, review iter-771 should-fix 1): both paths are resolved, so a `rate_limits.py` that is a
    # symlink to the script is that file, and the module just loaded through it is reused, not refused
    here = tmp_path / "evidence" / "routerbench"
    here.mkdir(parents=True)
    (here / "outage.py").write_bytes(SCRIPT.read_bytes())
    link = here / "rate_limits.py"
    try:
        link.symlink_to(RATE_LIMITS)
    except (OSError, NotImplementedError) as exc:  # a platform or account that cannot make one
        pytest.skip(f"no symlink here: {exc}")
    assert link.is_symlink() and link.resolve() == RATE_LIMITS.resolve()
    monkeypatch.delitem(sys.modules, MODULE)  # restored after the test
    name = "routerbench_outage_v1_864_symlink"
    try:
        copy = _load(name, here / "outage.py")
        module = sys.modules[MODULE]
        assert copy.RB is module and Path(module.__file__).is_symlink()  # loaded through the link
        assert copy._rate_limits() is module  # and reused: `ImportError` until v1.864
    finally:
        sys.modules.pop(name, None)


def test_the_constants_and_the_source(ro):
    assert ro.OUTAGE == (0.25, 0.75) and ro.OPEN_AFTER_ERRORS == 3 and ro.OPEN_FOR_S == 60.0
    assert ro.RULES == (None, 3) and ro.SPREAD == ("success", "failed_calls", "calls_moved")
    assert {k: v for k, v in ro.SOURCE.items() if k != "regenerate"} == {
        k: v for k, v in ro.RB.SOURCE.items() if k != "regenerate"}
    assert ro.SOURCE["regenerate"] == [
        "python evidence/routerbench/convert.py --out routerbench-matrix.jsonl",
        "python evidence/routerbench/outage.py --matrix routerbench-matrix.jsonl --out evidence/routerbench/outage.json"]
    assert ro.RB.SOURCE["regenerate"][1].endswith("--out evidence/routerbench/rate-limits.json")  # left as it was
    assert ro.span(13992) == (3498, 10494) and ro.span(10) == (2, 7)


def test_the_down_model_is_the_most_used_and_the_first_by_id_on_a_tie(ro):
    # the tied IDs in descending order, so the first inserted maximum is not the answer (review iter-771 nit 1)
    assert ro.down_model({"v/c": [0.3, 0.4], "v/a": [0.2], "v/b": [0.0, 0.1]}) == "v/b"
    assert ro.down_model({"v/c": [0.0], "v/a": [0.1, 0.2, 0.3]}) == "v/a"


def test_each_block_runs_no_rule_then_the_rule_and_each_row_has_the_keys(small):
    assert [(r["bar"], r["flavor"], r["open_after_errors"]) for r in small["rows"]] == [
        (bar, flavor, rule) for bar in (0.6, 0.8) for flavor in FLAVORS for rule in (None, 3)]
    assert all(list(r) == ROW_KEYS for r in small["rows"])
    assert small["config"]["open_for_s"] == 1.0 and small["config"]["outage"] == [0.25, 0.75]
    assert small["outage_calls_by_seed"] == [[int(0.25 * n), int(0.75 * n)] for n in small["held_out_calls_by_seed"]]


def test_the_down_model_and_the_no_outage_fields_are_the_unlimited_replays(ro, small):
    free = ro.RB.run(_matrix(), bars=(0.6, 0.8), shares=(1.0,), seeds=[0])
    for row in small["rows"]:
        [base] = [r for r in free["rows"] if (r["bar"], r["flavor"], r["limit_share"]) == (row["bar"], row["flavor"],
                                                                                            None)]
        assert (row["no_outage_success"], row["no_outage_cost_usd"]) == (base["success"], base["cost_usd"])
        table, block, order = _block(ro, row["bar"], 0)
        _, times = ro.RB.replay(table, block, row["flavor"], order)
        most = max(len(ts) for ts in times.values())
        assert row["down_model"] == min(m for m, ts in times.items() if len(ts) == most)


def test_without_a_rule_each_stretch_call_routed_first_to_the_down_model_fails_once(small):
    for row in small["rows"]:
        if row["open_after_errors"] is None:
            assert row["failed_calls"] == row["down_calls"] > 0
            assert row["calls_moved"] + row["calls_failed_whole"] == row["down_calls"]


def test_with_the_rule_an_opening_costs_at_most_its_count_of_failed_calls(ro):
    """Each eval's failures after its first 3 are at least `open_for_s` apart: the first opening costs 3 failed
    calls and each later one, a trial that fails, 1."""
    met = 0
    for bar in (0.6, 0.8):
        table, block, order = _block(ro, bar, 0)
        for flavor in FLAVORS:
            _, times = ro.RB.replay(table, block, flavor, order)
            down = ro.down_model(times)
            free, _ = ro.replay(table, block, flavor, order, down, None, 1.0)
            ruled, failed = ro.replay(table, block, flavor, order, down, 3, 1.0)
            assert ruled["failed_calls"] == sum(len(ts) for ts in failed.values()) < free["failed_calls"]
            for task, ts in failed.items():
                assert all(b - a >= 1.0 for a, b in zip(ts[2:], ts[3:])), (bar, flavor, task, ts)
                met += len(ts) > 4
    assert met >= 4  # evals whose stretch holds two or more trials


def _router(ro, task, models, costs):
    """``task``'s router over ``models`` at bar 0.6, each right on 100 of 100 calibration calls at its cost in
    ``costs``, built as ``rate_limits.routers`` builds one, so `cost_effective` leads with the cheapest."""
    stats = Stats()
    for model in models:
        stats.add(task, model, 100, 100)
    spec = Task(name=task, bar=0.6, min_samples=30, confidence=0.95, independent_of_generator=False,
                expected_input_tokens=1, expected_output_tokens=0, on_no_model="best_available", max_fallbacks=2)
    return Router(ro.RB._registry(models, dict(zip(models, costs))), {task: spec}, stats)


def test_success_and_cost_by_hand_with_a_fallback_that_answers_and_an_all_models_failed(ro):
    """v1.864 (row T124, review iter-771 should-fix 2 and 3): t1 routes v/a then v/b, t2 v/a alone, and v/a is down
    over calls 2 to 5 of 8 (`span(8)` is (2, 6)), each eval meeting 2 failures, under the rule's 3:
    call 0 t1 i0, v/a right at 0.001; 1 t2 j0, v/a right at 0.001; 2 t1 i1, v/a fails and v/b answers right at 0.06;
    3 t2 j1, v/a fails and the call raises `AllModelsFailed`, wrong at no cost; 4 t1 i2, v/a fails and v/b answers
    wrong at 0.09; 5 t2 j2, as call 3; 6 t1 i3, v/a right at 0.004; 7 t2 j3, v/a wrong at 0.004.
    So 4 of 8 right at 0.16 USD, the 4 failed provider calls charged nothing."""
    table = {"t1": {"i0": {"v/a": (True, 0.001), "v/b": (True, 0.03)},
                    "i1": {"v/a": (False, 0.002), "v/b": (True, 0.06)},
                    "i2": {"v/a": (True, 0.003), "v/b": (False, 0.09)},
                    "i3": {"v/a": (True, 0.004), "v/b": (True, 0.12)}},
             "t2": {"j0": {"v/a": (True, 0.001)}, "j1": {"v/a": (True, 0.002)},
                    "j2": {"v/a": (True, 0.003)}, "j3": {"v/a": (False, 0.004)}}}
    block = {"t1": (_router(ro, "t1", ["v/a", "v/b"], [0.001, 0.03]), ["i0", "i1", "i2", "i3"]),
             "t2": (_router(ro, "t2", ["v/a"], [0.001]), ["j0", "j1", "j2", "j3"])}
    order = [("t1", "i0"), ("t2", "j0"), ("t1", "i1"), ("t2", "j1"), ("t1", "i2"), ("t2", "j2"), ("t1", "i3"),
             ("t2", "j3")]
    assert ro.span(len(order)) == (2, 6)
    cost = math.fsum([0.001, 0.001, 0.06, 0.09, 0.004, 0.004])
    for rule in (None, 3):
        summary, failed = ro.replay(table, block, "cost_effective", order, "v/a", rule, 1.0)
        assert summary == {"down_calls": 4, "success": 4 / 8, "cost_usd": pytest.approx(cost, abs=1e-12),
                           "failed_calls": 4, "calls_moved": 2, "calls_failed_whole": 2, "moved_share": 2 / 8}, rule
        assert failed == {"t1": [0.2, 0.4], "t2": [0.3, 0.5]}, rule  # call i at i / 10 s
    assert cost == pytest.approx(0.16, abs=1e-12)


def test_an_opening_past_the_stretch_by_hand(ro):
    """v1.864 (row T124, review iter-771 should-fix 2): t1 alone routes v/a then v/b over 10 calls and v/a is down
    over calls 2 to 6 (`span(10)` is (2, 7)); item n is right on v/a when n is even, at 0.001 * (n + 1), and on v/b
    unless n % 3 == 0, at 0.01 * (n + 1).
    No rule: calls 2 to 6 fail on v/a and v/b answers them (right on 2, 4 and 5), v/a the rest (right on 0 and 8):
    5 of 10 right, 5 failed calls and 5 moved.
    The rule, 3 errors opening v/a for 60 s: calls 2 to 4 fail on it and the third opens it, so calls 5 to 9 skip it
    with no provider call, 7 to 9 after the stretch too, where it would answer: v/b answers calls 2 to 9 (right on
    2, 4, 5, 7 and 8), v/a calls 0 and 1 (right on 0): 6 of 10 right, 3 failed calls and 8 moved."""
    table = {"t1": {f"i{n}": {"v/a": (n % 2 == 0, 0.001 * (n + 1)), "v/b": (n % 3 != 0, 0.01 * (n + 1))}
                    for n in range(10)}}
    block = {"t1": (_router(ro, "t1", ["v/a", "v/b"], [0.001, 0.03]), [f"i{n}" for n in range(10)])}
    order = [("t1", f"i{n}") for n in range(10)]
    assert ro.span(len(order)) == (2, 7)
    free, free_failed = ro.replay(table, block, "cost_effective", order, "v/a", None, 60.0)
    free_cost = math.fsum([0.001, 0.002, 0.008, 0.009, 0.010] + [0.03, 0.04, 0.05, 0.06, 0.07])
    assert free == {"down_calls": 5, "success": 5 / 10, "cost_usd": pytest.approx(free_cost, abs=1e-12),
                    "failed_calls": 5, "calls_moved": 5, "calls_failed_whole": 0, "moved_share": 5 / 10}
    assert free_failed == {"t1": [0.2, 0.3, 0.4, 0.5, 0.6]}
    ruled, ruled_failed = ro.replay(table, block, "cost_effective", order, "v/a", 3, 60.0)
    ruled_cost = math.fsum([0.001, 0.002] + [0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10])
    assert ruled == {"down_calls": 5, "success": 6 / 10, "cost_usd": pytest.approx(ruled_cost, abs=1e-12),
                     "failed_calls": 3, "calls_moved": 8, "calls_failed_whole": 0, "moved_share": 8 / 10}
    assert ruled_failed == {"t1": [0.2, 0.3, 0.4]}
    assert (free_cost, ruled_cost) == (pytest.approx(0.28, abs=1e-12), pytest.approx(0.523, abs=1e-12))


def test_an_opening_past_the_stretch_moves_or_fails_calls_the_down_model_would_answer(small):
    """The rule skips the down model until its opening ends, so a call routed to it just after the stretch moves,
    or fails whole where its route has no fallback; with no rule no call after the stretch moves."""
    for free, ruled in zip(small["rows"][0::2], small["rows"][1::2]):
        assert ruled["down_calls"] == free["down_calls"]
        assert ruled["calls_moved"] + ruled["calls_failed_whole"] > free["calls_moved"] + free["calls_failed_whole"]


def test_spread_is_the_minimum_and_maximum_of_one_seed_runs(ro, small):
    singles = [ro.run(_matrix(), bars=(0.6, 0.8), seeds=[seed], open_for_s=1.0) for seed in ro.SEEDS]
    for i, row in enumerate(small["rows"]):
        same = [single["rows"][i] for single in singles]
        assert row["spread"] == {k: [min(r[k] for r in same), max(r[k] for r in same)] for k in ro.SPREAD}
        assert row["down_model_by_seed"] == [r["down_model"] for r in same]
        assert {k: v for k, v in row.items() if k not in ("spread", "down_model_by_seed")} == {
            k: v for k, v in same[0].items() if k not in ("spread", "down_model_by_seed")}


@pytest.mark.skipif("fork" not in __import__("multiprocessing").get_all_start_methods(),
                    reason="no fork start method")
def test_a_fork_pool_of_two_gives_the_one_process_dict(ro, small):
    assert ro.run(_matrix(), bars=(0.6, 0.8), open_for_s=1.0, workers=2) == small


def test_run_refuses_bad_seeds_and_workers(ro):
    for seeds in ([], [0, 0]):
        with pytest.raises(ValueError, match="seeds must be one or more distinct integers"):
            ro.run(_matrix(), seeds=seeds)
    for workers in (0, True, 1.5):
        with pytest.raises(ValueError, match="workers must be a positive integer"):
            ro.run(_matrix(), workers=workers)


def test_the_cli_writes_the_file_and_leaves_no_part_file(ro, tmp_path, monkeypatch):
    matrix, out = tmp_path / "m.jsonl", tmp_path / "outage.json"
    _write_matrix(matrix, _matrix())
    monkeypatch.setattr(ro, "BARS", (0.6, 0.8))
    monkeypatch.setattr(ro, "run", lambda outcomes, workers: {"workers": workers, "n": len(outcomes)})
    assert ro.main(["--matrix", str(matrix), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == json.dumps({"workers": ro.WORKERS, "n": 720}, indent=2) + "\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["m.jsonl", "outage.json"]


def test_main_returns_2_with_one_error_line_on_a_missing_matrix(ro, tmp_path, capsys):
    assert ro.main(["--matrix", str(tmp_path / "none.jsonl"), "--out", str(tmp_path / "o.json")]) == 2
    err = capsys.readouterr().err
    assert err.startswith("error: ") and err.count("\n") == 1 and not (tmp_path / "o.json").exists()


# --- the committed file ------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def committed():
    return json.loads(COMMITTED.read_text(encoding="utf-8"))


def test_the_committed_file_is_small_and_written_as_the_script_writes(committed):
    text = COMMITTED.read_text(encoding="utf-8")
    assert len(text.encode("utf-8")) < 300_000 and text == json.dumps(committed, indent=2) + "\n"


def test_the_committed_source_config_and_counts(ro, committed):
    assert committed["source"] == ro.SOURCE
    assert committed["config"] == {"bars": list(BARS), "flavors": list(FLAVORS), "seed": 0, "seeds": [0, 1, 2, 3, 4],
                                   "calibration_fraction": 0.5, "min_samples": 30, "confidence": 0.95,
                                   "max_fallbacks": 2, "rate_per_s": 10, "outage": [0.25, 0.75],
                                   "open_after_errors": 3, "open_for_s": 60.0}
    limits = json.loads(RATE_LIMITS_FILE.read_text(encoding="utf-8"))
    for key in ("tasks", "models", "held_out_calls", "held_out_calls_by_seed"):
        assert committed[key] == limits[key], key
    assert committed["outage_calls_by_seed"] == [list(ro.span(n)) for n in committed["held_out_calls_by_seed"]]
    assert [(r["bar"], r["flavor"], r["open_after_errors"]) for r in committed["rows"]] == [
        (bar, flavor, rule) for bar in BARS for flavor in FLAVORS for rule in (None, 3)]
    assert all(list(r) == ROW_KEYS for r in committed["rows"])


def test_the_committed_no_outage_fields_are_the_rate_limit_files_unlimited_rows(committed):
    limits = json.loads(RATE_LIMITS_FILE.read_text(encoding="utf-8"))
    for row in committed["rows"]:
        [base] = [r for r in limits["rows"] if (r["bar"], r["flavor"], r["limit_share"]) == (
            row["bar"], row["flavor"], None)]
        assert (row["no_outage_success"], row["no_outage_cost_usd"]) == (base["success"], base["cost_usd"])
        peak = base["peak_requests"]
        assert row["down_model"] in peak and row["down_model_by_seed"][0] == row["down_model"]


def test_the_committed_rows_hold_the_rules_bounds(committed):
    stretch_s = (committed["outage_calls_by_seed"][0][1] - committed["outage_calls_by_seed"][0][0]) / 10
    per_eval = 3 + math.ceil(stretch_s / 60.0)  # the first opening's 3 failed calls, then one per trial
    for free, ruled in zip(committed["rows"][0::2], committed["rows"][1::2]):
        assert free["failed_calls"] == free["down_calls"] == ruled["down_calls"] > 0
        assert free["calls_moved"] + free["calls_failed_whole"] == free["down_calls"]
        assert ruled["failed_calls"] <= committed["tasks"] * per_eval and ruled["failed_calls"] < free["failed_calls"]


def test_the_rate_limit_file_beside_it_is_unchanged():
    assert hashlib.sha256(RATE_LIMITS_FILE.read_bytes()).hexdigest() == RATE_LIMITS_SHA256


def test_the_committed_file_is_v1_863s():
    # v1.864 (row T124) changes the loader's check and the tests alone, so the file keeps every byte
    assert hashlib.sha256(COMMITTED.read_bytes()).hexdigest() == OUTAGE_SHA256


@pytest.mark.skipif(not os.environ.get("ROUTERBENCH_OUTAGE"),
                    reason="set ROUTERBENCH_OUTAGE to the converted matrix to regenerate the file")
def test_the_converted_matrix_regenerates_the_committed_file_byte_for_byte(ro, tmp_path):
    out = tmp_path / "outage.json"
    assert ro.main(["--matrix", os.environ["ROUTERBENCH_OUTAGE"], "--out", str(out)]) == 0
    assert out.read_bytes() == COMMITTED.read_bytes()


# --- the spec ----------------------------------------------------------------------------------------------------


def _changelog_line(version):
    [line] = [x for x in CHANGELOG.read_text(encoding="utf-8").split("\n") if x.startswith(f"- {version} (")]
    return line


def test_design_12_36_opens_with_the_outage_bullet():
    # named for 12.33 until v1.865 (row DOC75) moved the bullet to 12.36, word for word, then
    # test_design_12_36_ends_with_the_outage_bullet until v1.867 (row E30b), whose table bullet follows it
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [i for i, line in enumerate(lines) if line.startswith("### 12.36 ")]
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith(("### ", "## ")))
    section = [line for line in lines[start:end] if line.strip()]
    assert section[0].startswith("### 12.36 ") and section[1].startswith("Purpose: ")
    assert section[3].startswith("- Outage table (v1.867, row E30b): ") and len(section) == 4
    bullet = section[2]
    assert bullet.startswith("- Outage replay (v1.863, row E30a; Harvey, "
                             "https://www.harvey.ai/blog/why-harvey-is-multi-model-by-design): ")
    for phrase in ("`python evidence/routerbench/outage.py --matrix PATH --out PATH`", "`_routerbench_rate_limits`",
                   "`OUTAGE`", "`ProviderError`", "`open_after_errors` 3", "`open_for_s` 60.0",
                   "its own health table", "`down_model_by_seed`", "`evidence/routerbench/outage.json`",
                   "`tests/test_evidence_routerbench_outage.py`", "`ROUTERBENCH_OUTAGE`",
                   "an opening costs at most 3 failed calls"):
        assert phrase in bullet, phrase
    assert sum(line == bullet for line in lines) == 1 and bullet.isascii()


def test_the_changelog_holds_v1_863_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_863_and_the_status_line_leads_with_it until v1.864 (row T124), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.865 (row DOC75), then
    # ..._comes_third_in_the_status_line until v1.866 (row T125), then ..._comes_fourth_in_the_status_line until
    # v1.867 (row E30b), whose clause pushed v1.862's off, then ..._ends_the_status_line until v1.868 (row E30c),
    # whose clause pushed this one off
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-342]
    assert last == _changelog_line("v1.863")
    assert last.startswith("- v1.863 (2026-12-08): spec, code and tests (12.33, row E30a). ")
    for phrase in ("evidence/routerbench/outage.py", "evidence/routerbench/outage.json", "rate-limits.json",
                   "row E30b", "row E30c"):
        assert phrase in last, phrase
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.863, " not in status and "with and without the health rule (row E30a)" not in status
    # v1.863's clause pushed v1.858's off, v1.864's (row T124) v1.859's, v1.865's (row DOC75) v1.860's, v1.866's
    # (row T125) v1.861's, v1.867's (row E30b) v1.862's and v1.868's (row E30c) this one
    assert status.count("; v1.") == 4 and "; v1.858, " not in status and "; v1.859, " not in status
    assert "; v1.860, " not in status and "; v1.861, " not in status and "; v1.862, " not in status
    assert status.isascii() and status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")


def _design_12_36():
    # 12.33 until v1.865 (row DOC75) moved the outage bullet to 12.36, word for word
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [i for i, line in enumerate(lines) if line.startswith("### 12.36 ")]
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith(("### ", "## ")))
    return lines[start:end]


def test_design_12_36_s_outage_bullet_states_v1_864s_loader_check_cost_and_hand_blocks():
    # v1.864 (row T124, review iter-771 should-fix 1 to 3), amended in place in the v1.863 bullet, 12.36's from v1.865
    [bullet] = [x for x in _design_12_36() if x.startswith("- Outage replay (v1.863, row E30a; ")]
    for phrase in ("loaded as `_routerbench_rate_limits` and reused only from that file, both paths resolved so a "
                   "symlink to it is that file (v1.864), with no limiter.",
                   "`success` (`AllModelsFailed` wrong at no cost), `cost_usd` (the answering model's matrix cost "
                   "alone: a failed provider call adds nothing, also before a fallback that answers, v1.864), "
                   "`failed_calls`,",
                   "so an opening costs at most 3 failed calls; two hand-counted blocks pin `success` and `cost_usd` "
                   "with a fallback that answers, an `AllModelsFailed` and an opening past the stretch (v1.864); "
                   "with `ROUTERBENCH_OUTAGE` set they regenerate the file"):
        assert bullet.count(phrase) == 1, phrase
    assert bullet.isascii() and len("\n".join(_design_12_36()).encode("utf-8")) <= 15_000


def test_the_changelog_holds_v1_864_and_its_clause_left_the_status_line():
    # ..._ends_the_status_line until v1.869 (row DOC72), whose clause pushed this one off
    # named test_the_changelog_ends_with_v1_864_and_the_status_line_leads_with_it until v1.865 (row DOC75), whose
    # line follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.866 (row T125), then
    # ..._comes_third_in_the_status_line until v1.867 (row E30b), then ..._comes_fourth_in_the_status_line until
    # v1.868 (row E30c), whose clause pushed v1.863's off
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-341]
    assert last == _changelog_line("v1.864")
    assert last.startswith("- v1.864 (2026-12-08): spec, code and tests (12.33, row T124, review iter-771 should-fix "
                           "1 to 3 and nits 1 and 2). ")
    for phrase in ("evidence/routerbench/outage.py reuses a registered `_routerbench_rate_limits` module when its "
                   "resolved `__file__` is rate_limits.py's resolved path, so a symlink to that script is reused, not "
                   "refused with `ImportError`.",
                   "12.33's v1.863 bullet, amended in place, says a failed provider call adds nothing to `cost_usd`",
                   "outage.json, rate-limits.json, every README transcript and every package module are unchanged."):
        assert last.count(phrase) == 1, phrase
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.864, " not in status and "symlink, and its tests count success and cost by hand (row T124)" not in status
    assert "; v1.863, " not in status  # from v1.868 (row E30c)
    assert status.count("; v1.") == 4 and "; v1.859, " not in status and "; v1.860, " not in status
    assert "; v1.861, " not in status  # from v1.866 (row T125)
    assert status.isascii() and status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")


# --- the table and RESULTS.md (v1.867, row E30b) -----------------------------------------------------------------

RESULTS_MD = ROOT / "evidence" / "routerbench" / "RESULTS.md"
TABLE_COMMAND = "$ python evidence/routerbench/outage.py --table evidence/routerbench/outage.json"
HEADING = "## While one model is down"
# Two hand-built rows, one with no rule and a spread, one with the rule and none; widths and digits counted by hand.
HAND = {"held_out_calls": 16, "rows": [
    {"bar": 0.6, "flavor": "cost_effective", "open_after_errors": None, "no_outage_success": 0.75, "success": 0.5,
     "failed_calls": 12, "calls_moved": 10, "calls_failed_whole": 2,
     "spread": {"success": [0.4, 0.5], "failed_calls": [9, 12], "calls_moved": [8, 10]}},
    {"bar": 0.6, "flavor": "cost_effective", "open_after_errors": 3, "no_outage_success": 0.75, "success": 0.4372,
     "failed_calls": 3, "calls_moved": 11, "calls_failed_whole": 3}]}
HAND_TABLE = [
    "bar  flavor          rule  no_outage_success  success  success_range  failed_calls  failed_range  calls_moved  "
    "moved_range  failed_whole",
    "---  --------------  ----  -----------------  -------  -------------  ------------  ------------  -----------  "
    "-----------  ------------",
    "0.6  cost_effective  -     0.750              0.500    0.400..0.500   12            9..12         10           "
    "8..10        2",
    "0.6  cost_effective  3     0.750              0.437    -              3             -             11           "
    "-            3"]


def test_the_table_of_a_hand_built_result(ro):
    assert ro.table(HAND).split("\n") == HAND_TABLE
    assert ro.TABLE_COLUMNS == ("bar", "flavor", "rule", "no_outage_success", "success", "success_range",
                                "failed_calls", "failed_range", "calls_moved", "moved_range", "failed_whole")


def test_the_table_refuses_a_file_that_is_no_object_or_lacks_rows(ro):
    for bad, words in (([], "expected a JSON object, got list"), ({"held_out_calls": 1}, "result has no 'rows' key")):
        with pytest.raises(ValueError) as info:
            ro.table(bad)
        assert str(info.value) == words


def test_the_cli_prints_the_committed_table(ro, capsys):
    assert ro.main(["--table", str(COMMITTED)]) == 0
    out = capsys.readouterr().out
    assert out == ro.table(json.loads(COMMITTED.read_text(encoding="utf-8"))) + "\n"
    assert len(out.split("\n")) == 2 + 16 + 1


def test_table_with_matrix_or_out_or_either_alone_is_a_usage_error(ro, tmp_path, capsys):
    for argv in (["--table", "a.json", "--matrix", "m.jsonl"], ["--table", "a.json", "--out", "o.json"],
                 ["--matrix", "m.jsonl"], ["--out", "o.json"], []):
        with pytest.raises(SystemExit) as info:
            ro.main(argv)
        assert info.value.code == 2, argv
        assert "usage: outage.py" in capsys.readouterr().err
    assert not (tmp_path / "o.json").exists()


def test_the_cli_returns_2_with_one_error_line_on_a_bad_table_file(ro, tmp_path, capsys):
    for text in ("[]", "{}", "not json"):
        path = tmp_path / "bad.json"
        path.write_text(text, encoding="utf-8")
        assert ro.main(["--table", str(path)]) == 2
        captured = capsys.readouterr()
        assert captured.out == "" and captured.err.startswith("error: ") and captured.err.count("\n") == 1
    assert ro.main(["--table", str(tmp_path / "none.json")]) == 2
    assert capsys.readouterr().err.startswith("error: ")


def _md_section(text, heading):
    start = text.index(f"\n{heading}\n") + 1
    nxt = text.find("\n## ", start + len(heading))
    return text[start:] if nxt == -1 else text[start:nxt + 1]


def outage_md_lines(result):
    """The lines of RESULTS.md's `## While one model is down` that hold numbers or the reading the row asks for,
    each number built from outage.json (v1.867)."""
    config, rows = result["config"], result["rows"]
    seed, seeds, n, k = config["seed"], config["seeds"], result["held_out_calls"], config["open_after_errors"]
    first, after = result["outage_calls_by_seed"][0]
    rate, open_s = config["rate_per_s"], config["open_for_s"]
    assert [first, after] == [int(config["outage"][0] * n), int(config["outage"][1] * n)]
    intro = ("[outage.json](outage.json) replays the held-out prompts of seed "
             f"{seed}, {n:,} calls over the {result['tasks']} evals, through the executor as the request-limit replay "
             "above does, with no rate limiter, while one model is down (`evidence/routerbench/outage.py`, DESIGN "
             "12.36): for each bar and flavor the down model is the one the unlimited replay's routed calls use most, "
             f"and every call to it fails with a provider error from call {first:,} to call {after - 1:,}, the middle "
             f"half of the shuffled order ({(after - first) / rate:g} seconds at one call every {1 / rate:g} "
             "seconds), while every other model answers every call. Each eval keeps the replay's routes, fallbacks "
             "and order, and has its own executor, as it has its own router. Each bar and flavor runs once with no "
             f"health rule and once with the executor's rule at `open_after_errors` {k} and `open_for_s` "
             f"{open_s:g}: after {k} failed calls to the model in a row, an eval's executor skips it for "
             f"{open_s:g} seconds, then tries it again on the next call that reaches it.")
    columns = ("`rule` is the health rule's `open_after_errors` (`-` for no rule); `no_outage_success` is the "
               "unlimited row's `success` in the table above, with no model down; `success` is the share of all "
               "calls answered right, a call no entry of its route answered counted wrong at no cost, and "
               f"`success_range` its lowest and highest over seeds {seeds[0]} to {seeds[-1]}; `failed_calls` counts "
               "the provider calls that failed, `calls_moved` the calls a fallback answered and `failed_whole` the "
               "calls that failed whole, and `failed_range` and `moved_range` are the lowest and highest of the "
               f"first two over the same seeds. Every other column is seed {seed}'s.")
    free, ruled = rows[0::2], rows[1::2]
    assert all(r["open_after_errors"] is None for r in free) and all(r["open_after_errors"] == k for r in ruled)

    def drop(r):
        return r["no_outage_success"] - r["success"]

    most, least = max(free, key=drop), min(free, key=drop)
    tail = ("every call to it moves to a fallback" if least["calls_failed_whole"] == 0 else
            f"{least['calls_failed_whole']:,} calls fail whole")
    drops = (f"- With no rule, the outage lowers `success` in every row: the most at bar {most['bar']} "
             f"`{most['flavor']}`, from {most['no_outage_success']:.3f} to {most['success']:.3f}, with "
             f"{most['calls_failed_whole']:,} calls failed whole, the stretch calls whose route has no fallback; the "
             f"least at bar {least['bar']} `{least['flavor']}`, from {least['no_outage_success']:.3f} to "
             f"{least['success']:.3f}, where `{least['down_model']}` is down and {tail}")
    assert all(drop(r) > 0 for r in free)
    lost = [round(f["success"] * n) - round(r["success"] * n) for f, r in zip(free, ruled)]
    assert all(r["calls_moved"] > f["calls_moved"] for f, r in zip(free, ruled))
    assert all(r["calls_failed_whole"] > f["calls_failed_whole"] for f, r in zip(free, ruled)
               if f["calls_failed_whole"] or r["calls_failed_whole"])
    lower = sum(x > 0 for x in lost)
    where = f"all {len(lost)} blocks" if lower == len(lost) else f"{lower} of the {len(lost)} blocks"
    rule_line = (f"- With the rule, the failed provider calls of a row fall from between "
                 f"{min(r['failed_calls'] for r in free):,} and {max(r['failed_calls'] for r in free):,} to between "
                 f"{min(r['failed_calls'] for r in ruled):,} and {max(r['failed_calls'] for r in ruled):,} at seed "
                 f"{seed}, at most {k} for each opening, yet `success` is lower than with no rule in {where}, by "
                 f"{min(lost):,} to {max(lost):,} right answers, `calls_moved` is higher in every block, and "
                 "`failed_whole` in each block where any call fails whole: here a failed call costs nothing, so the "
                 "rule saves nothing the table shows, while its openings outlast the stretch")
    def saved(p):
        return p[0]["failed_calls"] - p[1]["failed_calls"]

    spared = max(zip(free, ruled), key=saved)
    ties = sum(saved(p) == saved(spared) for p in zip(free, ruled))
    blocks = (f"bar {spared[0]['bar']} `{spared[0]['flavor']}`" if ties == 1 else
              f"in {ties} of the {len(free)} blocks, bar {spared[0]['bar']} `{spared[0]['flavor']}` the first")
    cost = ("- A failed provider call costs nothing here and takes no time, an assumption of the replay, not evidence "
            "that providers never charge for one or answer an error at once: the rule spares up to "
            f"{spared[0]['failed_calls'] - spared[1]['failed_calls']:,} of a row's {spared[0]['failed_calls']:,} "
            f"failed calls ({blocks}), and a real provider's charge or wait "
            "for each would be the rule's gain")
    table = (f"- Each eval's executor keeps its own health table, so the rule models detection per eval, "
             f"{result['tasks']} tables each opening on its own {k} errors, not a breaker shared across a provider, "
             f"which would open on the first {k} errors of any eval and skip the model for all of them")
    past = (f"- An opening can last up to {open_s:g} seconds, {open_s * rate:g} calls at this rate, past the "
            "stretch's end, moving or failing calls the recovered model would answer: the rule's cost in this replay")
    assert all(f["calls_moved"] + f["calls_failed_whole"] == f["failed_calls"] == f["down_calls"] for f in free)
    whole = ("- `calls_moved` and `failed_whole` count the whole replay, not the stretch alone; with no rule every "
             "moved or whole-failed call is a stretch call routed first to the down model, so in each such row they "
             "sum to its `failed_calls`")
    counts = result["held_out_calls_by_seed"]
    assert all(len(set(r["down_model_by_seed"])) == 1 for r in rows)
    widest = max(rows, key=lambda r: r["spread"]["success"][1] - r["spread"]["success"][0])
    which = "no rule" if widest["open_after_errors"] is None else "with the rule"
    spread = (f"- Over seeds {seeds[0]} to {seeds[-1]} ({min(counts):,} to {max(counts):,} held-out calls, each seed "
              "with its own split, order and stretch) each row's down model is the same at every seed, and the "
              "widest `success` range of any row is "
              f"{widest['spread']['success'][1] - widest['spread']['success'][0]:.3f} (bar {widest['bar']} "
              f"`{widest['flavor']}`, {which})")
    return [intro, columns, drops, rule_line, cost, table, past, whole, spread]


def test_results_md_shows_the_outage_table_after_the_request_limit_section_as_its_last(ro, committed):
    text = RESULTS_MD.read_text(encoding="utf-8")
    section = _md_section(text, HEADING)
    assert text.endswith(section) and text.count(f"\n{HEADING}\n") == 1
    assert text.index("\n## Under a request limit\n") < text.index(f"\n{HEADING}\n")
    assert text.split(f"\n{HEADING}\n")[0].rsplit("\n## ", 1)[1].startswith("Under a request limit\n")
    block = "```text\n" + TABLE_COMMAND + "\n" + ro.table(committed) + "\n```\n"
    assert section.count(block) == 1 and text.count(block) == 1


def test_results_md_outage_numbers_are_the_committed_files(committed):
    lines = _md_section(RESULTS_MD.read_text(encoding="utf-8"), HEADING).split("\n")
    for line in outage_md_lines(committed):
        assert lines.count(line) == 1, line[:80]
    # `does not rerun these commands yet` until v1.868 (row E30c)
    assert lines.count("Regenerate (the `evidence` workflow reruns these commands on GitHub and fails if `outage.json` "
                       "changes by a byte, `DESIGN.md` 12.13, v1.868):") == 1
    assert "does not rerun" not in "\n".join(lines)
    commands = list(committed["source"]["regenerate"]) + [TABLE_COMMAND[2:]]
    assert "```bash\npython -m pip install -e \".[evidence]\"\n" + "\n".join(commands) + "\n```\n" in "\n".join(lines)
    assert not any(line.startswith("- ") and line.endswith(".") for line in lines)
    assert all(line.isascii() for line in lines)
    # it cites the outage bullet as 12.36, never by its old place (review iter-774 nit 4)
    assert "12" + ".33" not in "\n".join(lines)


def test_design_12_36_states_v1_867s_table_bullet():
    [bullet] = [x for x in _design_12_36() if x.startswith("- Outage table (v1.867, row E30b): ")]
    for phrase in ("`outage.py --table PATH` prints `table(result)` in `results.py`'s layout (12.7 v1.7)",
                   "columns `bar`, `flavor`, `rule` (`open_after_errors`, `-` for `null`), `no_outage_success`, "
                   "`success`, `success_range`, `failed_calls`, `failed_range`, `calls_moved`, `moved_range` and "
                   "`failed_whole` (`calls_failed_whole`)",
                   "`--table` with `--matrix` or `--out`, or one of those alone, is a usage error",
                   "a file that is no JSON object or lacks `rows` returns 2 with one `error:` line",
                   "RESULTS.md's `## While one model is down`, after `## Under a request limit` and the file's last "
                   "section",
                   "which the `evidence` workflow reruns from v1.868 (12.13)",  # `does not rerun yet (row E30c)` to v1.867
                   "a failed provider call costs nothing here and takes no time, an assumption of the replay, not "
                   "evidence that providers never charge for one",
                   "so the rule models detection per eval, not a breaker shared across a provider",
                   "an opening can last up to `open_for_s` past the stretch's end, moving or failing calls the "
                   "recovered model would answer, the rule's cost here",
                   "`calls_moved` and `calls_failed_whole` count the whole replay"):
        assert bullet.count(phrase) == 1, phrase
    assert bullet.isascii() and "12" + ".33 v1.86" not in bullet
    assert len("\n".join(_design_12_36()).encode("utf-8")) <= 15_000
    # 12.36 holds the Purpose line, the v1.863 bullet, then this one, then the blank line before `## 13.`
    body = _design_12_36()
    assert body[2].startswith("- Outage replay (v1.863, row E30a; ") and body[3] == bullet and body[4] == ""


def test_the_changelog_holds_v1_867_and_its_clause_left_the_status_line():
    # ..._ends_the_status_line until v1.872 (row DOC76), whose clause pushed this one off
    # named test_the_changelog_ends_with_v1_867_and_the_status_line_leads_with_it until v1.868 (row E30c), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.871 (row HEALTH2), whose
    # clause pushed v1.866's off, so this one ended the line
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-338]
    assert last == _changelog_line("v1.867")
    assert last.startswith("- v1.867 (2026-12-08): spec, code and tests (12.33, 12.36, row E30b). ")
    for phrase in ("evidence/routerbench/outage.py gains `--table`, and RESULTS.md's new `## While one model is down` "
                   "shows the table with what the replay holds fixed, a reading and the script's regenerate lines, "
                   "each number rebuilt from outage.json by a test.",
                   "12.33's v1.824 bullet, amended in place, says its request-limit section is no longer the file's "
                   "last;",
                   "outage.json, rate-limits.json, every README transcript and every package module are unchanged."):
        assert last.count(phrase) == 1, phrase
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.867, " not in status and "(row E30b)" not in status  # from v1.872 (row DOC76)
    assert "; v1.866, " not in status  # from v1.871 (row HEALTH2)
    # v1.867's clause pushed v1.862's off, and v1.868's (row E30c) v1.863's, so v1.864's then ended the line; the
    # oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert status.count("; v1.") == 4 and "; v1.862, " not in status and "; v1.863, " not in status
    assert status.isascii() and status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")


def test_the_changelog_holds_v1_868_and_its_clause_left_the_status_line():
    # named test_the_changelog_holds_v1_868_and_its_clause_ends_the_status_line until v1.873 (row BUDGET7a), whose
    # clause pushed v1.868's off
    # ..._comes_second_in_the_status_line until v1.872 (row DOC76), whose clause pushed v1.867's off, so this one
    # ended the line
    # named test_the_changelog_ends_with_v1_868_and_the_status_line_leads_with_it until v1.869 (row DOC72), whose line
    # follows it and whose clause leads
    # v1.868 (row E30c): the `evidence` workflow reruns the outage replay (DESIGN 12.13, 12.34, 12.36)
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-337]
    assert last == _changelog_line("v1.868")
    assert last.startswith("- v1.868 (2026-12-08): CI, docs and tests (12.13, 12.34, 12.36, row E30c). ")
    for phrase in ("The `evidence` workflow runs evidence/routerbench/outage.py's replay and `--table` lines after "
                   "LLMRouterBench's rate-limit ones, the 12.34 rule leaving out their converter line, and `Compare` "
                   "adds evidence/routerbench/outage.json, 28 files;",
                   "RESULTS.md's line before the block and 12.36's v1.867 bullet say so.",
                   "For room, 12.13 drops RouterBench's pre-v1.832 reason, its v1.832 run's versions and seconds "
                   "and four more bullets' seconds (40, 5.5, 3 and the slices'), which `timed` logs and 12.6 give."):
        assert last.count(phrase) == 1, phrase
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and sum(x.startswith("- v1.868 ") for x in changelog) == 1
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.868, " not in status and "(row E30c)" not in status  # from v1.873 (row BUDGET7a)
    assert "; v1.867, " not in status  # from v1.872 (row DOC76)
    # v1.868's clause pushed v1.863's off, and v1.869's (row DOC72) v1.864's, so v1.865's then ended the line; the
    # oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert status.count("; v1.") == 4 and "; v1.863, " not in status and "; v1.864, " not in status
    assert status.isascii() and status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
