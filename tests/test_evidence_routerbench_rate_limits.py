"""DESIGN 12.33 v1.822 (row E28a): RouterBench's held-out prompts replayed through the executor under a request limit.

`evidence/routerbench/rate_limits.py` routes each eval on its calibration half as 12.3 does, with two fallbacks,
sends every held-out prompt of one seed through `Executor.call` on a fake clock under one shared `RateLimiter`, and
reports, per bar and flavor, the unlimited replay and one replay at each share of each model's peak requests. The
tests run it on a small hand-made matrix (the share-1.0 replay is the unlimited one, the unlimited one is
`evaluate`'s routed success and cost at that seed, a low share moves calls) and check the committed file's shape.

DESIGN 12.33 v1.823 (row T101, review iter-725 should-fix 1 to 4, nits 3, 5 and 6): the hand matrix's costs vary by
prompt, so the `evaluate` cross-check reads recorded held-out costs, not calibration means; one stream is slowed
so it spans more than one window; the moved and refused counts are pinned; `main`'s exit codes and the share-1.0
guard are tested; and with `ROUTERBENCH_PKL` set the committed file is regenerated from the pinned pickle.

DESIGN 12.33 and 12.8 v1.824 (row E28b, review iter-725 should-fix 5b and 6, nits 4 and 7): `--table` prints the
replay's table, with success over the answered calls beside the floor; RESULTS.md's `## Under a request limit`
shows it, and the test builds its numbers and README's one sentence from the committed file.

DESIGN 12.33 v1.826 (row DOC68, review iter-728 should-fix 1): CI skips both `ROUTERBENCH_PKL` checks, and the
`evidence` workflow makes the committed file's byte-for-byte regeneration and not the gated test's `evaluate`
cross-check, which runs here alone.

DESIGN 12.33 v1.830 (row T102, review iter-729 should-fix 1 and 2, nits 1 and 5): the cross-check is found by call
node, not by one spelling, and no `Regenerate` line but the converter and the replay reads the converted matrix;
the gated test's count of 2,841 calls with no fallback is a third check under `ROUTERBENCH_PKL` alone.

DESIGN 12.33 v1.831 (row T103, review iter-734 should-fix 1 and 2, nits 1 to 3): the call-node test also
counts a function naming `ROUTERBENCH_PKL` as one taking the pinned pickle's path, and a call of `evaluate`
by an import alias or as an attribute, and its first assert names a second such function.

DESIGN 12.33 v1.844 (row E28e, review iter-725 nit 7): the replay runs once per seed of `SEEDS`, 0 to 4, each seed
with its own split, order, peaks and limits; a row keeps seed 0's fields and gains `spread`, each measure's minimum
and maximum over the seeds, and the table prints the `success` and `refused_share` ranges.

DESIGN 12.33 v1.845 (row T111, review iter-749 should-fix 1 to 3, nits 1, 2, 4, 6 and 7): RESULTS.md names the
seeds where its range columns are explained and says which readings are seed 0's, its seeds line counts the limited
rows where seed 0 is its range's mild end, and a sha256 pins the seed-0 part of the committed file.

DESIGN 12.33 v1.854 (row E28f, review iter-751 nit 1): `run(workers=...)` hands each seed's replays to a `fork`
process pool of the lesser of `workers` and the seed count and takes their rows back in seed order, so its dict is
the serial one; one worker, one seed or no `fork` start method runs them here, and `main` passes `WORKERS`, one per
seed, so the committed file is v1.844's byte for byte. The readings bullet's `cost_usd` ceiling reads 1.12%.

DESIGN 12.33 v1.855 (row T119, review iter-761 nits 1, 2 and 6): the workers bullet names seed 0 as the profiled
seed and its 59.42 s under `cProfile`, says why the replay keeps calling `Router.select` for every call, and a
stand-in pool whose futures finish last-submitted first holds the seed-order merge by construction.
"""

import ast
import concurrent.futures
import hashlib
import importlib.util
import json
import math
import multiprocessing
import os
import random
import re
import sys
import threading
import time
from pathlib import Path

import pytest

from model_routing import Outcome, RateLimited, RateLimiter, evaluate, load_outcomes

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "evidence" / "routerbench" / "rate_limits.py"
COMMITTED = ROOT / "evidence" / "routerbench" / "rate-limits.json"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
RESULTS_MD = ROOT / "evidence" / "routerbench" / "RESULTS.md"
README = ROOT / "README.md"
ROUTED = ROOT / "evidence" / "routerbench" / "results.json"
TABLE_COMMAND = "$ python evidence/routerbench/rate_limits.py --table evidence/routerbench/rate-limits.json"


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
    v/c in between and right on 9 of 10 (fiction prices). From v1.823 (row T101) a prompt's cost is its model's
    price times 1 to 5 by prompt, so a held-out half's recorded cost differs from its calibration mean's."""
    rows = []
    for task in ("t1", "t2", "t3"):
        for n in range(80):
            item, k = f"{task}-{n:02d}", 1 + n % 5
            rows += [Outcome(task, item, "v/a", n % 4 != 0, 0.001 * k),
                     Outcome(task, item, "v/b", n % 20 != 0, 0.03 * k),
                     Outcome(task, item, "v/c", n % 10 != 0, 0.01 * k)]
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
            # the empty fields 12.33 names (v1.823, review iter-726 should-fix 3)
            limited = _block(small, bar, flavor)[1:]
            assert free["rpm_limits"] is None and all(r["peak_requests"] is None for r in limited)


def test_the_unlimited_replay_is_evaluates_routed_success_and_cost_at_the_seed(small):
    summary = evaluate(_matrix(), [0.6, 0.8], seeds=[0])["summary"]
    met = 0
    for row in summary:
        if row["strategy"] != "routed":
            continue
        free = _block(small, row["bar"], row["flavor"])[0]
        assert (free["success"], free["cost_usd"]) == (row["success"], row["cost_usd"])
        met += 1
    assert met == 4  # 2 bars and 2 flavors (v1.823, row T101)


def _held_out(rl, bar):
    """The shuffled (eval, prompt) list a replay at ``bar`` sends, rebuilt from the script's routers and seed."""
    table, models = rl._table(_matrix())
    block = rl.routers(table, models, bar)
    order = [(task, item) for task, (_, held) in block.items() for item in held]
    random.Random(rl.SEED).shuffle(order)
    return table, block, order


def test_the_recorded_held_out_cost_is_not_the_calibration_means(rl, small):
    # v1.823 (row T101): bar 0.8 routes every eval to v/b alone, and its recorded held-out cost is the replay's,
    # while the calibration means times the held-out counts give another number, so the cross-check above reads it
    table, block, order = _held_out(rl, 0.8)
    recorded = math.fsum(math.fsum(table[t][i]["v/b"][1] for i in held) for t, (_, held) in sorted(block.items()))
    means = math.fsum(len(held) * math.fsum(table[t][i]["v/b"][1] for i in table[t] if i not in set(held))
                      / (len(table[t]) - len(held)) for t, (_, held) in sorted(block.items()))
    assert _block(small, 0.8, "cost_effective")[0]["cost_usd"] == recorded
    assert abs(recorded - means) > 0.1


def test_a_call_refused_whole_is_scored_wrong_at_no_cost(rl, small):
    # v1.823 (row T101): at bar 0.8 each route is v/b alone, so at half its peak the calls after its 65th in the
    # window are refused whole, none moved; success counts the answered calls' right answers over all 130
    table, block, order = _held_out(rl, 0.8)
    assert [router.select(t).fallbacks for t, (router, _) in sorted(block.items())] == [(), (), ()]
    row = _block(small, 0.8, "cost_effective")[2]
    assert (row["limit_share"], row["rpm_limits"]) == (0.5, {"v/b": 65})
    assert (row["calls_refused"], row["calls_moved"], small["held_out_calls"]) == (65, 0, 130)
    answered = order[:65]
    assert row["cost_usd"] == math.fsum(math.fsum(table[t][i]["v/b"][1] for u, i in answered if u == t)
                                        for t in sorted(block))
    assert row["success"] == sum(table[t][i]["v/b"][0] for t, i in answered) / 130 == 64 / 130


def test_a_refused_call_moves_where_its_route_has_a_fallback(rl, small):
    # v1.823 (row T101): at bar 0.6 `cost_blind` every route leads with v/b and has v/c next, so half its peak
    # moves 65 calls and refuses none
    _, block, _ = _held_out(rl, 0.6)
    routes = [router.select(t, flavor="cost_blind") for t, (router, _) in sorted(block.items())]
    assert [(d.primary, d.fallbacks[:1]) for d in routes] == [("v/b", ("v/c",))] * 3  # review iter-726 nit 2
    row = _block(small, 0.6, "cost_blind")[2]
    assert (row["limit_share"], row["rpm_limits"]) == (0.5, {"v/b": 65})
    assert (row["calls_moved"], row["calls_refused"]) == (65, 0)


def test_a_stream_over_more_than_one_window_peaks_below_each_total_and_its_full_limit_moves_nothing(rl, monkeypatch):
    # v1.823 (row T101, review iter-725 should-fix 1): at 1 call a second the 130 calls take 130 s, so each peak is
    # a window's count, below the model's total, and the limit at each peak still admits every call
    monkeypatch.setattr(rl, "RATE_PER_S", 1)
    slow = rl.run(_matrix(), bars=(0.6,), shares=(1.0,))
    table, block, order = _held_out(rl, 0.6)
    assert len(order) / rl.RATE_PER_S > rl.WINDOW_S  # review iter-726 should-fix 5
    for flavor in ("cost_effective", "cost_blind"):
        free, full = _block(slow, 0.6, flavor)
        _, times = rl.replay(table, block, flavor, order)
        assert free["peak_requests"] == rl.peaks(times)
        assert all(free["peak_requests"][m] < len(times[m]) for m in times)
        assert max(free["peak_requests"].values()) <= 60
        assert {k: full[k] for k in SUMMARY} == {k: free[k] for k in SUMMARY}
        assert full["calls_moved"] == full["calls_refused"] == 0
    assert _block(slow, 0.6, "cost_blind")[0]["peak_requests"] == {"v/b": 60}  # of its 130 calls
    assert _block(slow, 0.6, "cost_effective")[0]["peak_requests"] == {"v/a": 22, "v/c": 44}  # of 43 and 87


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


def _admitted(limit, times):
    now = [0.0]
    limiter = RateLimiter({"v/a": {"rpm_limit": limit}}, batch_share=0.0, window_s=60.0, clock=lambda: now[0])
    admitted = 0
    for t in times:
        now[0] = t
        try:
            limiter.reserve("v/a", 1)
        except RateLimited:
            continue
        admitted += 1
    return admitted


def test_a_real_limiter_admits_every_call_at_the_peak_and_refuses_one_below_it(rl):
    # v1.823 (row T101, review iter-725 nit 6): the peak `peaks` gives is the limit a `RateLimiter` admits a stream
    # at; 0.0 leaves the window at 60.0, so no window holds more than 3 (4 if it stayed, review iter-726 nit 1)
    times = [0.0, 30.0, 59.9, 60.0]
    peak = rl.peaks({"v/a": times})["v/a"]
    assert peak == 3
    assert _admitted(peak, times) == len(times)
    assert _admitted(peak - 1, times) == len(times) - 1


def test_the_replay_is_the_same_on_a_second_run(rl, small):
    assert rl.run(_matrix(), bars=(0.6, 0.8), shares=(1.0, 0.5, 0.25)) == small


def test_the_cli_writes_the_file_and_leaves_no_part_file(rl, tmp_path):
    matrix, out = tmp_path / "m.jsonl", tmp_path / "out.json"
    matrix.write_text("".join(json.dumps({"task": o.task, "item": o.item, "model": o.model, "correct": o.correct,
                                          "cost_usd": o.cost_usd}) + "\n" for o in _matrix()), encoding="utf-8")
    assert rl.main(["--matrix", str(matrix), "--out", str(out)]) == 0
    # the written text, not its parsed JSON (v1.823, row T101, review iter-725 nit 5)
    assert out.read_text(encoding="utf-8") == json.dumps(rl.run(_matrix()), indent=2) + "\n"
    assert not list(tmp_path.glob("*.part"))


def test_main_returns_2_with_one_error_line_on_a_missing_or_broken_matrix(rl, tmp_path, capsys):
    # v1.823 (row T101, review iter-725 nit 3): an `OSError`, a `ValueError` and a `KeyError` (a prompt with no row
    # for one model, review iter-726 should-fix 2) each give 2 and one `error:` line
    broken = tmp_path / "broken.jsonl"
    broken.write_text("{not json\n", encoding="utf-8")
    gap = tmp_path / "gap.jsonl"
    gap.write_text("".join(json.dumps({"task": o.task, "item": o.item, "model": o.model, "correct": o.correct,
                                       "cost_usd": o.cost_usd}) + "\n" for o in _matrix()
                           if (o.item, o.model) != ("t1-01", "v/b")), encoding="utf-8")
    for matrix in (tmp_path / "missing.jsonl", broken, gap):
        out = tmp_path / "out.json"
        assert rl.main(["--matrix", str(matrix), "--out", str(out)]) == 2
        err = capsys.readouterr().err.strip().splitlines()
        assert len(err) == 1 and err[0].startswith("error: ")
        assert not out.exists() and not list(tmp_path.glob("*.part"))


def test_the_share_1_guard_raises_and_main_lets_it_through(rl, tmp_path, monkeypatch):
    # v1.823 (row T101, review iter-725 nit 3): a limit below a peak at share 1.0 moves a call, and that raises
    monkeypatch.setattr(rl, "limits_at", lambda peak, share: {m: {"rpm_limit": 1} for m in peak})
    with pytest.raises(RuntimeError, match="the limit at each peak moved a call"):
        rl.run(_matrix(), bars=(0.8,), shares=(1.0,))
    matrix = tmp_path / "m.jsonl"
    matrix.write_text("".join(json.dumps({"task": o.task, "item": o.item, "model": o.model, "correct": o.correct,
                                          "cost_usd": o.cost_usd}) + "\n" for o in _matrix()), encoding="utf-8")
    with pytest.raises(RuntimeError):
        rl.main(["--matrix", str(matrix), "--out", str(tmp_path / "out.json")])
    assert not (tmp_path / "out.json").exists()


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
        "bars": list(rl.BARS), "flavors": list(rl.FLAVORS), "seed": rl.SEED, "seeds": list(rl.SEEDS),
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
    assert result["held_out_calls"] == 13992  # the count CHANGELOG.md's v1.822 line states (v1.823, row T101)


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
        assert free["rpm_limits"] is None and all(r["peak_requests"] is None for r in rows[i + 1:i + 4])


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


def _design_12_33():
    # v1.827 (row DOC69a): the bullets are 12.33's, so it ends at the next subsection heading, 12.34's from v1.828;
    # it was the last subsection of 12, ending at `## 13.`, at v1.827 alone (restated at v1.866, row T125, review
    # iter-773 nit 3)
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [i for i, x in enumerate(lines) if x.startswith("### 12.33 ")]
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith(("### ", "## ")))
    return lines[start:end]


def test_design_12_33_holds_the_rate_limits_bullet():
    [bullet] = [x for x in _design_12_33() if x.startswith("- Rate limits (v1.822, row E28a): ")]
    for phrase in ("`max_fallbacks` 2, the `Task` default", "`random.Random(SEED).shuffle`",
                   "call `i` at `i / RATE_PER_S` seconds", "one `RateLimiter` shared by every eval's executor",
                   "rounded down and at least 1, a model it never called left with no limit",
                   "counts as a wrong answer that cost nothing",
                   "`evaluate`'s routed success and cost at that seed with no fallback",
                   "A share-1.0 replay whose summary differs from the unlimited one raises `RuntimeError`",
                   "the `evidence` workflow reruns it from v1.825 (12.13)",  # v1.825 (row E28c)
                   "`tests/test_evidence_routerbench_rate_limits.py`"):
        assert phrase in bullet, phrase


# --- the pinned file (never runs in CI; v1.823, row T101, review iter-725 should-fix 4) -------------------------------


@pytest.mark.skipif(not os.environ.get("ROUTERBENCH_PKL"),
                    reason="set ROUTERBENCH_PKL to the pinned file (a convert, a replay and an evaluate)")
def test_the_pinned_file_regenerates_the_committed_file_and_its_unlimited_rows_are_evaluates(rl, convert, tmp_path):
    try:
        import pandas  # noqa: F401
    except ImportError:
        pytest.fail("ROUTERBENCH_PKL is set but pandas is not installed")
    path = Path(os.environ["ROUTERBENCH_PKL"])
    convert.verify(path)
    rows, _ = convert.convert(convert.frame_columns(convert.load_frame(path)))
    matrix, out = tmp_path / "matrix.jsonl", tmp_path / "rate-limits.json"
    convert.write_jsonl(rows, matrix)
    assert rl.main(["--matrix", str(matrix), "--out", str(out)]) == 0
    assert out.read_bytes() == COMMITTED.read_bytes()
    result = json.loads(out.read_text(encoding="utf-8"))
    summary = evaluate(load_outcomes(str(matrix)), list(rl.BARS), seeds=[0])["summary"]
    routed = {(r["bar"], r["flavor"]): (r["success"], r["cost_usd"]) for r in summary if r["strategy"] == "routed"}
    free = {(r["bar"], r["flavor"]): (r["success"], r["cost_usd"]) for r in result["rows"] if r["limit_share"] is None}
    assert len(free) == 8 and free == routed
    # 12.33 v1.823's bar 0.7 clause: routes with no fallback hold 2,841 of the held-out calls (review iter-726 sf 4)
    table, models = rl._table(load_outcomes(str(matrix)))
    block = rl.routers(table, models, 0.7)
    bare = sum(len(held) for t, (router, held) in block.items()
               if not router.select(t, flavor="cost_effective").fallbacks)
    assert bare == 2841


def test_design_12_33_states_v1_823s_clauses():
    [bullet] = [x for x in _design_12_33() if x.startswith("- Rate limits (v1.822, row E28a): ")]
    for phrase in ("so a refused call can move to a fallback where its route has one: up to 2 of the route's other "
                   "models that clear the bar (`fallback_below_bar` False), or, where none clears it, the others by "
                   "lower bound (`best_available`). A route whose primary is the only model to clear the bar has none",
                   "so at bar 0.7, `cost_effective`, share 0.5, where routes with no fallback hold 2,841 of the 13,992 "
                   "calls, 4,714 are refused whole, at least 1,873 of them on a route with a fallback (restated at "
                   "v1.823, row T101)",
                   "with the replay slowed to 1 call a second so its stream spans more than one window",
                   "(evals by name, each eval's held-out IDs in `split_items` order; v1.823)",
                   "`limit_share` (JSON `null` for the unlimited replay), `rpm_limits` (`null` on the unlimited row), "
                   "`peak_requests` (`null` on the others; v1.823)",
                   "`main` lets it through and returns 2 with one `error:` line on stderr for a `ValueError`, "
                   "`KeyError` or `OSError` (v1.823)",
                   "with `ROUTERBENCH_PKL` set they regenerate the committed file from the pinned pickle byte for byte",
                   # v1.826 (row DOC68, review iter-728 should-fix 1): the workflow makes the regeneration alone
                   "against `evaluate(matrix, BARS, seeds=[0])` (added at v1.823, row T101); CI skips both, and the "
                   "`evidence` workflow makes only the regeneration (v1.826, row DOC68)"):
        assert phrase in bullet, phrase
    assert "so a refused call has entries to move to" not in bullet
    assert "a check CI skips and the `evidence` workflow makes" not in bullet  # v1.825's, until v1.826
    assert len(bullet.encode("utf-8")) <= 6_000


def test_the_committed_bar_0_7_row_refuses_what_12_7_says(committed):
    rows = json.loads(committed)["rows"]
    [row] = [r for r in rows if (r["bar"], r["flavor"], r["limit_share"]) == (0.7, "cost_effective", 0.5)]
    assert row["calls_refused"] == 4714


def test_the_changelog_holds_v1_822_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_822 until v1.823 (row T101), whose line follows it;
    # test_the_changelog_and_the_status_line_hold_v1_822 until v1.827 (row DOC69a), whose clause pushed v1.822's off
    # the line
    lines = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    [k] = [i for i, x in enumerate(lines) if x.startswith("- v1.822 ")]
    assert lines[k].startswith("- v1.822 (2026-12-05): spec, code, data and tests (12.7, row E28a). ")
    assert lines[k + 1].startswith("- v1.823 ")
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert "; v1.822, " not in status and "and evidence/routerbench/rate-limits.json holds what that costs (row E28a)" not in status
    assert status.endswith("(row TASKTOK1); earlier versions are in CHANGELOG.md)")


def test_the_changelog_holds_v1_823_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_823_and_the_status_line_leads_with_it until v1.824 (row E28b), whose
    # line follows it
    # named test_the_changelog_and_the_status_line_hold_v1_823 until row T131a (at v1.1134, review iter-1124
    # should-fix 2)
    lines = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    [k] = [i for i, x in enumerate(lines) if x.startswith("- v1.823 ")]
    last = lines[k]
    assert lines[k + 1].startswith("- v1.824 ")
    assert last.startswith("- v1.823 (2026-12-05): docs and tests (12.7, row T101, review iter-725 should-fix 1 to 5, "
                           "nits 1 to 3, 5 and 6). ")  # nit 4 is not done (review iter-726 should-fix 1)
    assert last.endswith(" No package module, script, README transcript or evidence file changes, so nit 4's import "
                         "order waits for row E28b.")
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    # from v1.828 (row DOC69b), whose clause led the line, v1.823's has left it; from v1.829 (row DOC69c) v1.825's
    # ended it; the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert "; v1.823, " not in status and "says where a refused call of the RouterBench replay has no fallback" not in status
    assert status.endswith("(row TASKTOK1); earlier versions are in CHANGELOG.md)")


# --- the table, RESULTS.md and README (v1.824, row E28b) -------------------------------------------------------------


def test_the_table_has_a_row_per_file_row_and_answered_success_beside_the_floor(rl, small):
    lines = rl.table(small).split("\n")
    assert lines[0].split() == list(rl.TABLE_COLUMNS)
    assert set(lines[1].replace(" ", "")) == {"-"} and len(lines) == 2 + len(small["rows"]) == 18
    assert all(line == line.rstrip() for line in lines)
    cells = [line.split() for line in lines[2:]]
    assert [c[:3] for c in cells] == [[str(r["bar"]), r["flavor"], "-" if r["limit_share"] is None
                                       else str(r["limit_share"])] for r in small["rows"]]
    # bar 0.8, share 0.5: 64 right of 130, 65 refused, so 64 of the 65 answered (the refusal test above)
    row = small["rows"][2 * 4 + 2]
    assert (row["bar"], row["flavor"], row["limit_share"]) == (0.8, "cost_effective", 0.5)
    # v1.844 (row E28e): `success_range` after `success`, `refused_range` after `refused_share`
    assert cells[2 * 4 + 2] == ["0.8", "cost_effective", "0.5", "0.492", _range(row, "success"), "0.985",
                                f"{row['cost_usd']:.4f}", "0.000", "0.500", _range(row, "refused_share")]
    for c, r in zip(cells, small["rows"]):
        answered = small["held_out_calls"] - r["calls_refused"]
        assert c[3:] == [f"{r['success']:.3f}", _range(r, "success"),
                         f"{round(r['success'] * small['held_out_calls']) / answered:.3f}",
                         f"{r['cost_usd']:.4f}", f"{r['moved_share']:.3f}", f"{r['refused_share']:.3f}",
                         _range(r, "refused_share")]
        if r["calls_refused"] == 0:
            assert c[5] == c[3]


def test_the_table_prints_a_dash_when_every_call_is_refused_and_names_a_missing_key(rl):
    row = {"bar": 0.8, "flavor": "cost_blind", "limit_share": 0.25, "success": 0.0, "cost_usd": 0.0,
           "calls_moved": 0, "calls_refused": 4, "moved_share": 0.0, "refused_share": 1.0}
    # v1.844 (row E28e): a row with no `spread` prints `-` in both range columns
    assert rl.table({"held_out_calls": 4, "rows": [row]}).split("\n")[2].split() == [
        "0.8", "cost_blind", "0.25", "0.000", "-", "-", "0.0000", "0.000", "1.000", "-"]
    for bad, message in (([], "expected a JSON object, got list"), ({"rows": []}, "no 'held_out_calls' key"),
                         ({"held_out_calls": 4}, "no 'rows' key")):
        with pytest.raises(ValueError, match=re.escape(message)):
            rl.table(bad)


def test_the_cli_table_prints_the_table_and_takes_no_other_mode(rl, tmp_path, capsys):
    path = tmp_path / "rl.json"
    path.write_text(COMMITTED.read_text(encoding="utf-8"), encoding="utf-8")
    assert rl.main(["--table", str(path)]) == 0
    assert capsys.readouterr().out == rl.table(json.loads(COMMITTED.read_text(encoding="utf-8"))) + "\n"
    for argv in (["--table", str(path), "--out", str(tmp_path / "o.json")], ["--table", str(path), "--matrix", "m"],
                 ["--matrix", "m"], ["--out", "o"], []):
        with pytest.raises(SystemExit) as exc:
            rl.main(argv)
        assert exc.value.code == 2
        assert "usage: rate_limits.py" in capsys.readouterr().err
    listed = tmp_path / "list.json"
    listed.write_text("[]\n", encoding="utf-8")
    for bad in (tmp_path / "missing.json", listed):
        assert rl.main(["--table", str(bad)]) == 2
        captured = capsys.readouterr()
        err = captured.err.strip().splitlines()
        assert captured.out == "" and len(err) == 1 and err[0].startswith("error: ")


def test_the_dataclass_import_is_in_the_standard_library_block(rl):
    # review iter-725 nit 4, left by row T101 to this row
    source = SCRIPT.read_text(encoding="utf-8")
    # v1.854 (row E28f): `ProcessPoolExecutor` joins the block in its place
    assert ("from collections import deque\nfrom concurrent.futures import ProcessPoolExecutor\n"
            "from dataclasses import dataclass\nfrom pathlib import Path\n\n") in source
    assert source.count("from dataclasses import dataclass") == 1


def _section(text, heading):
    start = text.index(f"\n{heading}\n") + 1
    nxt = text.find("\n## ", start + len(heading))
    return text[start:] if nxt == -1 else text[start:nxt + 1]


def _pct(share):
    return f"{100 * share:.1f}%"


def _row(result, bar, flavor, share):
    [row] = [r for r in result["rows"] if (r["bar"], r["flavor"], r["limit_share"]) == (bar, flavor, share)]
    return row


def _answered(result, row):
    return round(row["success"] * result["held_out_calls"]) / (result["held_out_calls"] - row["calls_refused"])


def results_md_lines(result, routed):
    """The lines of RESULTS.md's `## Under a request limit` that hold numbers, built from rate-limits.json and,
    for the 50-seed mean, results.json (v1.824)."""
    config = result["config"]
    shares = [f"{round(100 * s)}%" for s in config["shares"]]
    intro = (f"[rate-limits.json](rate-limits.json) replays the held-out prompts of seed {config['seed']}, "
             f"{result['held_out_calls']:,} calls over the {result['tasks']} evals, through the library's executor "
             "(`Executor.call`, DESIGN 12.33): each eval is routed on its calibration half as above, with up to "
             f"{config['max_fallbacks']} fallbacks, and the calls go in one shuffled order, one every "
             f"{1 / config['rate_per_s']:g} seconds on a fake clock, through one rate limiter with a "
             f"{config['window_s']:g}-second window that every eval shares. Every answer is accepted, so only the "
             "limiter moves a call down its route. The unlimited replay runs first; then every model's "
             f"requests-per-minute limit (`rpm_limit`) is set to {', '.join(shares[:-1])} and {shares[-1]} of the "
             "most calls the unlimited replay sent it in any window, rounded down and at least 1.")
    blind = {round(r["success"], 3) for r in result["rows"] if r["flavor"] == "cost_blind" and r["limit_share"] is None}
    mean = {round(r["success"], 3) for r in routed["summary"]
            if (r["flavor"], r["strategy"]) == ("cost_blind", "routed")}
    assert len(blind) == len(mean) == 1, "cost_blind's success is no longer one number at every bar"
    full = ("- The 100% rows are the unlimited ones: a limit at each model's peak moves no call, and the script raises "
            "an error if one does. The unlimited rows are `evaluate`'s routed success and cost at seed "
            f"{config['seed']}, so they differ from the 50-seed means above (`cost_blind` {blind.pop():.3f} here, "
            f"{mean.pop():.3f} there)")
    free, half = _row(result, 0.8, "cost_effective", None), _row(result, 0.8, "cost_effective", 0.5)
    quarter = [r for r in result["rows"] if r["limit_share"] == 0.25]
    low = min(quarter, key=lambda r: r["success"])
    half_line = (f"- At 50%, bar 0.8 `cost_effective` falls from {free['success']:.3f} to {half['success']:.3f}, with "
                 f"{_pct(half['moved_share'])} of calls moved and {_pct(half['refused_share'])} refused whole; the "
                 f"lowest `success` at 25% at seed {config['seed']} is {low['success']:.3f} (bar {low['bar']} "
                 f"`{low['flavor']}`, "
                 f"{_pct(low['refused_share'])} refused whole)")
    limited = [r for r in result["rows"] if r["limit_share"] not in (None, 1.0)]
    floor = min(limited, key=lambda r: _answered(result, r))
    floor_line = ("- `success` is a floor, since a caller would queue or retry a refused call; over the answered calls "
                  f"alone the lowest at seed {config['seed']} is {_answered(result, floor):.3f} (bar {floor['bar']} "
                  f"`{floor['flavor']}` at "
                  f"{round(100 * floor['limit_share'])}%)")
    blind_peaks = [r["peak_requests"] for r in result["rows"]
                   if r["flavor"] == "cost_blind" and r["limit_share"] is None]
    assert all(p == blind_peaks[0] for p in blind_peaks), "cost_blind's peaks are no longer the same at every bar"
    peaks = blind_peaks[0]
    top = max(peaks, key=peaks.get)
    few = min(peaks, key=peaks.get)
    window = round(config["rate_per_s"] * config["window_s"])
    steady = ("- Each limit is sized to the calls the unlimited replay sent the model, the first entries of its "
              "routes, with no room for calls moved to it. The shuffled stream makes each peak nearly steady load: a "
              f"{config['window_s']:g}-second window holds {window} calls and `{top}`'s peak under `cost_blind` is "
              f"{peaks[top]}, so the 50% rows halve steady demand rather than clip a burst")
    limits = [_row(result, 0.8, "cost_blind", s)["rpm_limits"][few] for s in (0.5, 0.25)]
    handful = ("- A model the unlimited replay never called gets no limit, while one that led only a few calls gets "
               f"almost none: under `cost_blind`, `{few}` has a peak of {peaks[few]}, so limits of {limits[0]} and "
               f"{limits[1]}")
    # v1.844 (row E28e): each row's range over the seeds
    seeds, counts = config["seeds"], result["held_out_calls_by_seed"]
    low_quarter = low["spread"]["success"]
    widest = max(result["rows"], key=lambda r: r["spread"]["success"][1] - r["spread"]["success"][0])
    where = ("unlimited" if widest["limit_share"] is None else f"at {round(100 * widest['limit_share'])}%")
    seeds_line = (f"- Over the {len(seeds)} seeds {seeds[0]} to {seeds[-1]}, each with its own split, order and limits "
                  f"({min(counts):,} to {max(counts):,} held-out calls), bar 0.8 `cost_effective` at 50% ranges "
                  f"{half['spread']['success'][0]:.3f} to {half['spread']['success'][1]:.3f} in `success`, with "
                  f"{_pct(half['spread']['refused_share'][0])} to {_pct(half['spread']['refused_share'][1])} refused "
                  f"whole, and bar {low['bar']} `{low['flavor']}` at 25% {low_quarter[0]:.3f} to {low_quarter[1]:.3f}; "
                  "the widest `success` range of any row is "
                  f"{widest['spread']['success'][1] - widest['spread']['success'][0]:.3f} (bar {widest['bar']} "
                  f"`{widest['flavor']}` {where})")
    # v1.845 (row T111, review iter-749 should-fix 1 and 2): the seeds named where the columns are explained, and
    # where seed 0 sits in each limited row's range
    columns = ("`limit_share` is that share (`-` for the unlimited replay); `success` is the share of all calls "
               "answered right, a call refused whole (every entry of its route refused) counted wrong at no cost; "
               f"`success_range` is the lowest and highest `success` of the row over seeds {seeds[0]} to {seeds[-1]}; "
               "`answered_success` is the share right among the calls answered; `cost_usd` is the recorded cost of "
               "the answered calls; `moved_share` is the share answered by a fallback, `refused_share` the share "
               "refused whole and `refused_range` its lowest and highest over the same seeds. Every other column is "
               f"seed {config['seed']}'s.")
    mild = [r for r in limited if r["success"] == r["spread"]["success"][1]
            and r["refused_share"] == r["spread"]["refused_share"][0]]
    assert all(r in mild for r in limited if r["flavor"] == "cost_blind"), "a cost_blind row's seed 0 is not mild"
    [named] = {len(r["rpm_limits"]) for r in result["rows"] if r["flavor"] == "cost_blind" and r["rpm_limits"]}
    seeds_line += (f"; seed {seeds[0]}'s `success` is the highest of its range, and its `refused_share` the lowest, "
                   f"in {len(mild)} of the {len(limited)} limited rows, every `cost_blind` one among them: seed "
                   f"{seeds[0]}'s `cost_blind` limits name only {named} of the {len(result['models'])} models, and a "
                   "model with no limit takes every call moved to it (DESIGN 12.33 v1.845 gives the other seeds' "
                   "counts)")
    return [intro, columns, full, half_line, floor_line, steady, handful, seeds_line]


def test_results_md_shows_the_replays_table_before_the_outage_section(rl, committed):
    # named test_results_md_shows_the_replays_table_as_the_files_last_section until v1.867 (row E30b), whose
    # `## While one model is down` follows it and is the file's last
    text = RESULTS_MD.read_text(encoding="utf-8")
    section = _section(text, "## Under a request limit")
    assert text.count("\n## Under a request limit\n") == 1
    assert text.split("\n## Under a request limit\n", 1)[1].count("\n## ") == 1
    assert text.endswith(section + "## While one model is down\n" + text.split("\n## While one model is down\n")[1])
    block = "```text\n" + TABLE_COMMAND + "\n" + rl.table(json.loads(committed)) + "\n```\n"
    assert section.count(block) == 1


def test_results_md_numbers_are_the_committed_files(committed):
    result, routed = json.loads(committed), json.loads(ROUTED.read_text(encoding="utf-8"))
    lines = _section(RESULTS_MD.read_text(encoding="utf-8"), "## Under a request limit").split("\n")
    for line in results_md_lines(result, routed):
        assert lines.count(line) == 1, line[:80]
    # v1.844 (row E28e): the one-seed line gives way to the seeds line, which results_md_lines builds
    assert "- One seed gives both the split and the order, so no row has a spread across seeds" not in lines
    # v1.825 (row E28c): the workflow reruns the block (12.13)
    assert lines.count("Regenerate (the `evidence` workflow reruns these commands on GitHub and fails if "
                       "`rate-limits.json` changes by a byte, `DESIGN.md` 12.13, v1.825):") == 1
    commands = [c for c in result["source"]["regenerate"]] + [TABLE_COMMAND[2:]]
    assert "```bash\npython -m pip install -e \".[evidence]\"\n" + "\n".join(commands) + "\n```\n" in "\n".join(lines)
    assert not any(line.startswith("- ") and line.endswith(".") for line in lines)


def readme_sentence(result):
    free, half = _row(result, 0.8, "cost_effective", None), _row(result, 0.8, "cost_effective", 0.5)
    return ("Under a request limit, one seed's replay through the executor at half of each model's peak drops bar 0.8 "
            f"`cost_effective` from {free['success']:.3f} to {half['success']:.3f} held-out success, with "
            f"{_pct(half['refused_share'])} of calls refused whole "
            "([RESULTS.md](evidence/routerbench/RESULTS.md#under-a-request-limit)).")


def test_readme_routerbench_holds_one_sentence_between_the_tables_and_reading_it(committed):
    text = README.read_text(encoding="utf-8")
    start = text.index("\n### RouterBench\n") + 1
    subsection = text[start:text.index("\n### ", start) + 1]
    sentence = readme_sentence(json.loads(committed))
    assert subsection.count(sentence) == 1 and text.count(sentence) == 1
    assert ("| Cheapest model on the calibration half, per eval | 0.276 | 0.4662 |\n\n" + sentence
            + "\n\nReading it:\n") in subsection
    assert len(subsection.encode("utf-8")) <= 4_600
    # the anchor is RESULTS.md's heading, as GitHub writes it
    assert "## Under a request limit" in RESULTS_MD.read_text(encoding="utf-8")


def test_design_12_33_and_12_8_state_v1_824s_bullets():
    [bullet] = [x for x in _design_12_33() if x.startswith("- Rate-limit table (v1.824, row E28b): ")]
    for phrase in ("`rate_limits.py --table PATH` prints `table(result)` in `results.py`'s layout (12.7 v1.7)",
                   "`answered_success` (`round(success * held_out_calls)` over the calls not refused, `-` if none)",
                   "`--table` with `--matrix` or `--out`, or one of those alone, is a usage error",
                   "a file that is no JSON object or lacks `held_out_calls` or `rows` returns 2 with one `error:` line",
                   "RESULTS.md's `## Under a request limit`, the file's last section",
                   # v1.867 (row E30b), a suffix, so the words 12.7 held stay
                   "; from v1.867 (row E30b) 12.36's `## While one model is down` follows it and is the file's last "
                   "section"):
        assert phrase in bullet, phrase
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [i for i, x in enumerate(lines) if x.startswith("### 12.8 ")]
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("### "))
    [b128] = [x for x in lines[start:end] if x.startswith("- RouterBench rate limits (v1.824, row E28b): ")]
    for phrase in ("one sentence between the tables and `Reading it:`",
                   "builds it from rate-limits.json and requires it once"):
        assert phrase in b128, phrase


def test_the_changelog_holds_v1_824_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_824_and_the_status_line_leads_with_it until v1.825 (row E28c), whose
    # CHANGELOG line follows it and whose Status clause leads, then test_the_changelog_holds_v1_824_and_the_status_
    # line_keeps_its_clause until v1.829 (row DOC69c), whose clause pushed v1.824's out of the line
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
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-337]
    assert line.startswith("- v1.824 (2026-12-05): spec, code, docs and tests (12.7, 12.8, row E28b, review iter-725 "
                           "should-fix 5b and 6, nits 4 and 7). ")
    assert line.endswith(" No package module, README transcript or results file changes.")
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # from v1.829 (row DOC69c), whose clause led the line, v1.824's has left it and v1.825's ended it; the oldest
    # clause kept ends it (v1.891's at v1.895, row T134)
    assert "; v1.824, " not in status and "prints the replay's table" not in status
    assert status.endswith("(row TASKTOK1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4


# --- what the workflow makes of the ROUTERBENCH_PKL checks (v1.826, row DOC68, review iter-728 should-fix 1) ----------


def _evidence_steps():
    workflow = (ROOT / ".github" / "workflows" / "evidence.yml").read_text(encoding="utf-8")
    regenerate = workflow.split("- name: Regenerate", 1)[1].split("- name: ", 1)[0]
    compare = workflow.split("- name: Compare", 1)[1].split("- name: ", 1)[0]
    return workflow, regenerate, compare


def test_the_workflow_regenerates_rate_limits_json_and_makes_no_evaluate_cross_check():
    # 12.33 v1.826: the `evidence` workflow makes the byte-for-byte regeneration and only that, so the gated test's
    # `evaluate` cross-check of the 8 unlimited rows runs nowhere on GitHub; CI sets no ROUTERBENCH_PKL, so it skips both
    workflow, regenerate, compare = _evidence_steps()
    out = "--out evidence/routerbench/rate-limits.json"
    # v1.842 (row CI40): each `Regenerate` command runs behind `timed `
    # v1.861 (row E29c): ` evidence/routerbench/`, as LLMRouterBench's replay lines, after these, name
    # `llmrouterbench/rate_limits.py`
    run = [line.strip().removeprefix("timed ") for line in regenerate.split("\n")
           if " evidence/routerbench/rate_limits.py" in line]
    assert run == ["python evidence/routerbench/rate_limits.py --matrix routerbench-matrix.jsonl " + out,
                   "python evidence/routerbench/rate_limits.py --table evidence/routerbench/rate-limits.json"]
    assert "evidence/routerbench/rate-limits.json" in compare
    for text in (workflow, (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")):
        assert "ROUTERBENCH_PKL" not in text
    assert "pytest" not in regenerate and "pytest" not in compare
    assert "test_evidence_routerbench_rate_limits" not in workflow
    # the cross-check is this file's gated test alone: the only function that calls `evaluate` on the pinned matrix
    source = Path(__file__).read_text(encoding="utf-8")
    needle = "evaluate(load_outcomes(str(matrix)), " + "list(rl.BARS), seeds=[0])"
    calls = [f.name for f in ast.parse(source).body
             if isinstance(f, ast.FunctionDef) and needle in ast.get_source_segment(source, f)]
    assert calls == ["test_the_pinned_file_regenerates_the_committed_file_and_its_unlimited_rows_are_evaluates"]


def test_the_changelog_holds_v1_826_and_its_clause_left_the_status_line():
    # v1.826 (row DOC68): the CHANGELOG line under DOC24's 600 bytes, and the Status clause, which pushed v1.821's out;
    # named test_the_changelog_ends_with_v1_826_and_the_status_line_leads_with_it until v1.827 (row DOC69a), whose
    # CHANGELOG line follows it and whose Status clause leads, then test_the_changelog_holds_v1_826_and_the_status_
    # line_keeps_its_clause until v1.831 (row T103), whose clause pushed v1.826's out of the line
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
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-335]
    assert last.startswith("- v1.826 (2026-12-05): docs and tests (12.7, row DOC68, review iter-728 should-fix 1). ")
    assert ("says CI skips both `ROUTERBENCH_PKL` checks and the `evidence` workflow makes only the byte-for-byte "
            "regeneration of rate-limits.json, so the `evaluate` cross-check of its 8 unlimited rows runs in the gated "
            "test alone.") in last
    assert last.endswith(" No package module, script, workflow, README byte or results file changes.")
    assert len(last.encode("utf-8")) <= 600
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # from v1.831 (row T103), whose clause led the line, v1.826's has left it and v1.827's ended it; the oldest
    # clause kept ends it (v1.891's at v1.895, row T134)
    assert "; v1.826, " not in status and "byte-for-byte regeneration and not the `ROUTERBENCH_PKL`" not in status
    assert status.endswith("(row TASKTOK1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "; v1.821, " not in status


# --- the cross-check by call node and the matrix's readers (v1.830, row T102, review iter-729 should-fix 1 and 2) ----

GATED = "test_the_pinned_file_regenerates_the_committed_file_and_its_unlimited_rows_are_evaluates"
CONFIG = "test_the_committed_config_and_source_are_the_scripts"  # takes `convert` for its constants alone


def _evaluate_names(tree):
    # v1.831 (row T103, review iter-734 should-fix 1): `evaluate` and each name an import anywhere in the module binds
    # to it, as `ev` in `from model_routing import evaluate as ev`
    return {"evaluate"} | {alias.asname for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                           for alias in node.names if alias.name == "evaluate" and alias.asname}


def _calls_evaluate(function, names=frozenset({"evaluate"})):
    # a call of `evaluate` by one of `names` or, from v1.831 (row T103), as an attribute, as `mr.evaluate(...)`
    return any(isinstance(node, ast.Call)
               and ((isinstance(node.func, ast.Name) and node.func.id in names)
                    or (isinstance(node.func, ast.Attribute) and node.func.attr == "evaluate"))
               for node in ast.walk(function))


def _takes_the_pickle_path(source, function):
    # the `convert` fixture among its arguments or, from v1.831 (row T103, nit 3), `ROUTERBENCH_PKL` in its source or
    # a decorator's
    arguments = function.args.posonlyargs + function.args.args + function.args.kwonlyargs
    text = "\n".join(ast.get_source_segment(source, node) for node in [*function.decorator_list, function])
    return "convert" in [a.arg for a in arguments] or "ROUTERBENCH_PKL" in text


def test_the_only_function_taking_convert_and_calling_evaluate_is_the_gated_test():
    # should-fix 1: by call node, so a second cross-check spelled otherwise, as `evaluate(table, rl.BARS,
    # seeds=[rl.SEED])`, fails; the `convert` fixture and `ROUTERBENCH_PKL` are this module's ways to the pinned
    # pickle. From v1.831 (row T103, review iter-734 should-fix 1 and 2, nit 3) a function naming ROUTERBENCH_PKL, a
    # call by an import alias and an attribute call count too, every function is read, a class's methods with the
    # rest, and the first assert names a second such function, with no count of the takers before it
    source = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    functions = [f for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))]
    names = _evaluate_names(tree)
    takers = [f for f in functions if _takes_the_pickle_path(source, f)]
    gated = [f.name for f in takers if _calls_evaluate(f, names)]
    assert gated == [GATED], f"only the gated test may take the pinned pickle's path and call evaluate: {gated}"
    assert CONFIG in [f.name for f in takers] and not _calls_evaluate(next(f for f in takers if f.name == CONFIG), names)
    [decorator] = next(f for f in takers if f.name == GATED).decorator_list
    text = ast.get_source_segment(source, decorator)
    assert text.startswith("pytest.mark.skipif(not os.environ.get(\"ROUTERBENCH_PKL\"),")
    assert [f.name for f in functions if _calls_evaluate(f, names) and f.name != GATED]  # the hand-matrix calls stay


def test_the_regenerate_lines_reading_routerbench_matrix_are_the_converter_and_the_replay():
    # should-fix 2: no other line, such as `model-routing evaluate --outcomes routerbench-matrix.jsonl`, reads the
    # converted matrix; the lookbehind leaves `llmrouterbench-matrix.jsonl`, which holds the name. It reads the
    # `Regenerate` step alone (v1.831, row T103, nit 2): a reader in another step of the workflow is not checked here
    _, regenerate, _ = _evidence_steps()
    name = re.compile(r"(?<![\w-])routerbench-matrix[.]jsonl")
    readers = [line.strip().removeprefix("timed ") for line in regenerate.split("\n") if name.search(line)]  # v1.842
    # v1.832 (row E28d): the `### RouterBench` evaluate line too, whose 50 seeds feed results.json, not this file
    assert readers == ["python evidence/routerbench/convert.py --out routerbench-matrix.jsonl",
                       "model-routing evaluate --outcomes routerbench-matrix.jsonl --bar 0.6 0.7 0.8 0.9 "
                       "--seeds 50 --json > routerbench-evaluate.json",
                       "python evidence/routerbench/rate_limits.py --matrix routerbench-matrix.jsonl "
                       "--out evidence/routerbench/rate-limits.json",
                       # v1.868 (row E30c): the outage replay (DESIGN 12.36) reads it too
                       "python evidence/routerbench/outage.py --matrix routerbench-matrix.jsonl "
                       "--out evidence/routerbench/outage.json",
                       # v1.915 (row ENSEMBLE3b): the panel bound's evaluate line and panel.py (DESIGN 12.4) read it too
                       "model-routing evaluate --outcomes routerbench-matrix.jsonl --bar 0.6 0.7 0.8 0.9 "
                       "--seeds 50 --panel-oracle-k 3",
                       "python evidence/routerbench/panel.py --matrix routerbench-matrix.jsonl "
                       "--out evidence/routerbench/panel.json"]
    assert [line for line in regenerate.split("\n") if "llmrouterbench-matrix.jsonl" in line]
    assert not [line for line in regenerate.split("\n") if "llmrouterbench-matrix.jsonl" in line and name.search(line)]


def test_design_12_33_states_v1_830s_and_v1_831s_clauses():
    # nit 1: the 2,841 check is the gated test's third, and the Tests sentence names the two checks above; named
    # test_design_12_33_states_v1_830s_clause until v1.831 (row T103), whose nit 1 says the gated test makes the
    # 2,841 check and a test, not the workflow test, finds by call node, and whose clause follows v1.830's
    [bullet] = [x for x in _design_12_33() if x.startswith("- Rate limits (v1.822, row E28a): ")]
    assert bullet.endswith(
        "CI skips both, and the `evidence` workflow makes only the regeneration (v1.826, row DOC68); the gated test "
        "also checks that routes with no fallback hold 2,841 of the bar 0.7 calls, a third check that only a "
        "`ROUTERBENCH_PKL` run makes, a test finds by call node that the gated test is the only function taking the "
        "`convert` fixture and calling `evaluate`, with `ROUTERBENCH_PKL` in its `skipif`, and another that the "
        "`Regenerate` lines naming `routerbench-matrix.jsonl`, not `llmrouterbench-matrix.jsonl`, are the converter "
        "and replay lines alone (v1.830, row T102) and from v1.832 the `### RouterBench` evaluate line, whose 50 "
        "seeds feed `results.json` and no check of this file (row E28d); the call-node test also counts a function whose source names "
        "`ROUTERBENCH_PKL` as one taking that path, and a call of `evaluate` by an import alias or as an attribute, "
        "such as `mr.evaluate(...)`, and its failure names a second such function (v1.831, row T103)")
    assert "the same test also checks" not in bullet and "the workflow test finds by call node" not in bullet
    assert len(bullet.encode("utf-8")) <= 6_000


def test_the_changelog_holds_v1_830_and_its_clause_left_the_status_line():
    # v1.830 (row T102): the CHANGELOG line under DOC24's 600 bytes, and the Status clause, which pushed v1.825's out;
    # named test_the_changelog_ends_with_v1_830_and_the_status_line_leads_with_it until v1.831 (row T103), whose
    # CHANGELOG line follows it and whose Status clause leads; named
    # test_the_changelog_holds_v1_830_and_the_status_line_keeps_its_clause until v1.835 (row T105), whose clause
    # pushed v1.830's out of the line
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
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-331]
    assert last.startswith("- v1.830 (2026-12-06): docs and tests (12.33, row T102, review iter-729 should-fix 1 and "
                           "2, nits 1 and 5). ")
    assert ("the workflow test finds the `evaluate` cross-check by call node in the gated test alone and RouterBench's "
            "matrix read in `Regenerate` by the converter and replay lines alone. ") in last
    assert last.endswith(" No package module, script, workflow, README byte or results file changes.")
    assert len(last.encode("utf-8")) <= 600 and last.isascii()
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # from v1.834 (row T104), whose clause pushed v1.829's off the line, v1.830's clause ended it; from v1.835 (row
    # T105), whose clause pushed v1.830's off, v1.831's ended it; the oldest clause kept ends it (v1.891's at
    # v1.895, row T134)
    assert "; v1.830, " not in status and "matrix's readers in `Regenerate` (row T102)" not in status
    assert status.endswith("(row TASKTOK1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "; v1.826, " not in status and "; v1.829, " not in status


def test_the_changelog_holds_v1_831_and_its_clause_left_the_status_line():
    # named test_the_changelog_holds_v1_831_and_the_status_line_keeps_its_clause until v1.836 (row HEALTH1a), whose
    # clause pushed v1.831's out of the line
    # v1.831 (row T103): the CHANGELOG line under DOC24's 600 bytes, and the Status clause, which pushed v1.826's out;
    # named test_the_changelog_ends_with_v1_831_and_the_status_line_leads_with_it until v1.832 (row E28d), whose
    # CHANGELOG line follows it and whose Status clause leads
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
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-330]
    assert last.startswith("- v1.831 (2026-12-06): docs and tests (12.33, row T103, review iter-734 should-fix 1 and "
                           "2, nits 1 to 3). ")
    assert ("DESIGN 12.33's rate-limit bullet says the gated test makes the 2,841 check and a test, not the workflow "
            "test, finds the `evaluate` cross-check by call node; that test also counts a function naming "
            "`ROUTERBENCH_PKL` as one taking the pinned pickle's path and a call of `evaluate` by an import alias or "
            "as an attribute, and its failure names a second such function. ") in last
    assert last.endswith(" No package module, script, workflow, README byte or results file changes.")
    assert len(last.encode("utf-8")) <= 600 and last.isascii()
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # from v1.835 (row T105), whose clause pushed v1.830's off the line, v1.831's clause ended it; from v1.836 (row
    # HEALTH1a), whose clause pushed v1.831's off, v1.832's ended it; the oldest clause kept ends it (v1.891's at
    # v1.895, row T134)
    assert "; v1.831, " not in status and "names a second such function (row T103)" not in status
    assert status.endswith("(row TASKTOK1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "; v1.827, " not in status and "; v1.830, " not in status


# --- the seeds (v1.844, row E28e, review iter-725 nit 7) -------------------------------------------------------------

SPREAD = ("success", "cost_usd", "moved_share", "refused_share")


def _range(row, key):
    lo, hi = row["spread"][key]
    return f"{lo:.3f}..{hi:.3f}"


@pytest.fixture(scope="module")
def singles(rl):
    """One run per seed of `SEEDS` on the hand matrix, at `small`'s bars and shares."""
    return {s: rl.run(_matrix(), bars=(0.6, 0.8), shares=(1.0, 0.5, 0.25), seeds=(s,)) for s in rl.SEEDS}


def test_the_seeds_are_five_and_start_with_seed(rl):
    assert rl.SEEDS == (0, 1, 2, 3, 4) and rl.SEEDS[0] == rl.SEED == 0


def test_each_rows_spread_is_the_minimum_and_maximum_of_one_seed_runs(rl, small, singles):
    assert len(small["rows"]) == 16
    for i, row in enumerate(small["rows"]):
        assert list(row)[-1] == "spread" and list(row["spread"]) == list(SPREAD), i
        for s in rl.SEEDS:
            assert [(r["bar"], r["flavor"], r["limit_share"]) for r in singles[s]["rows"]] == [
                (r["bar"], r["flavor"], r["limit_share"]) for r in small["rows"]]
        for key in SPREAD:
            values = [singles[s]["rows"][i][key] for s in rl.SEEDS]
            assert row["spread"][key] == [min(values), max(values)], (i, key)
    assert small["held_out_calls_by_seed"] == [singles[s]["held_out_calls"] for s in rl.SEEDS]
    assert small["held_out_calls"] == small["held_out_calls_by_seed"][0]
    assert list(small) == ["source", "config", "tasks", "models", "held_out_calls", "held_out_calls_by_seed", "rows"]
    assert list(small["config"])[2:4] == ["seed", "seeds"] and small["config"]["seeds"] == list(rl.SEEDS)


def test_a_one_seed_runs_rows_are_the_five_seed_runs_less_spread(rl, small, singles):
    def strip(rows):
        return [{k: v for k, v in r.items() if k != "spread"} for r in rows]
    one = singles[rl.SEED]
    assert strip(one["rows"]) == strip(small["rows"])
    assert all(r["spread"] == {k: [r[k], r[k]] for k in SPREAD} for r in one["rows"])
    assert one["held_out_calls_by_seed"] == [one["held_out_calls"]] and one["config"]["seeds"] == [rl.SEED]


def test_the_hand_matrixs_seeds_give_different_rows(small):
    assert len(set(small["held_out_calls_by_seed"])) > 1
    assert any(r["spread"]["success"][0] < r["spread"]["success"][1] for r in small["rows"])
    assert any(r["spread"]["refused_share"][0] < r["spread"]["refused_share"][1] for r in small["rows"])
    assert any(r["spread"]["cost_usd"][0] < r["spread"]["cost_usd"][1] for r in small["rows"])


def test_a_full_limit_rows_spread_is_its_unlimited_rows(small):
    rows = small["rows"]
    for i in range(0, len(rows), 4):
        assert rows[i + 1]["limit_share"] == 1.0 and rows[i + 1]["spread"] == rows[i]["spread"]
        assert rows[i]["spread"]["refused_share"] == rows[i]["spread"]["moved_share"] == [0.0, 0.0]


def test_empty_or_repeated_seeds_raise_and_the_first_seed_gives_the_fields(rl, singles):
    for seeds in ((), (0, 1, 1)):
        with pytest.raises(ValueError, match=re.escape(f"seeds must be one or more distinct integers, got {list(seeds)}")):
            rl.run(_matrix(), bars=(0.6,), shares=(1.0,), seeds=seeds)
    swapped = rl.run(_matrix(), bars=(0.6, 0.8), shares=(1.0, 0.5, 0.25), seeds=(1, 0))
    assert swapped["config"]["seed"] == 1 and swapped["held_out_calls"] == singles[1]["held_out_calls"]
    assert [{k: v for k, v in r.items() if k != "spread"} for r in swapped["rows"]] == [
        {k: v for k, v in r.items() if k != "spread"} for r in singles[1]["rows"]]


def test_the_table_prints_each_range_to_3_decimals(rl):
    row = {"bar": 0.7, "flavor": "cost_effective", "limit_share": 0.5, "success": 0.25, "cost_usd": 1.5,
           "calls_moved": 1, "calls_refused": 2, "moved_share": 0.25, "refused_share": 0.5,
           "spread": {"success": [0.12345, 0.5], "cost_usd": [1.0, 2.0], "moved_share": [0.0, 0.25],
                      "refused_share": [0.0, 1.0]}}
    lines = rl.table({"held_out_calls": 4, "rows": [row]}).split("\n")
    assert lines[0].split() == ["bar", "flavor", "limit_share", "success", "success_range", "answered_success",
                                "cost_usd", "moved_share", "refused_share", "refused_range"]
    assert lines[2].split() == ["0.7", "cost_effective", "0.5", "0.250", "0.123..0.500", "0.500", "1.5000",
                                "0.250", "0.500", "0.000..1.000"]


def test_the_committed_rows_hold_their_spread_over_the_five_seeds(rl, committed):
    result = json.loads(committed)
    assert list(result) == ["source", "config", "tasks", "models", "held_out_calls", "held_out_calls_by_seed", "rows"]
    assert list(result["config"])[2:4] == ["seed", "seeds"] and result["config"]["seeds"] == [0, 1, 2, 3, 4]
    counts = result["held_out_calls_by_seed"]
    assert len(counts) == 5 and counts[0] == result["held_out_calls"] == 13992
    for i, row in enumerate(result["rows"]):
        assert list(row)[-1] == "spread" and list(row["spread"]) == list(SPREAD), i
        for key in SPREAD:
            lo, hi = row["spread"][key]
            assert lo <= row[key] <= hi, (i, key)
        if row["limit_share"] == 1.0:
            assert row["spread"] == result["rows"][i - 1]["spread"], i
    assert all(r["spread"]["success"][0] < r["spread"]["success"][1] for r in result["rows"])


def test_design_12_33_states_v1_844s_seeds_bullet():
    body = _design_12_33()
    [bullet] = [x for x in body if x.startswith("- Rate-limit seeds (v1.844, row E28e, review iter-725 nit 7): ")]
    assert body.index(bullet) == 4  # the heading, Purpose, the two bullets moved from 12.7
    assert body[5].startswith("- Rate-limit readings (v1.845, ")  # 12.33's last bullet until v1.845 (row T111)
    for phrase in ("`run` replays each (bar, flavor) block once per seed of `SEEDS`, 0, 1, 2, 3 and 4",
                   "each seed with its own split, its own `random.Random(seed).shuffle` order, its own unlimited "
                   "peaks and limits and its own share-1.0 check",
                   "A row's fields are those of `SEEDS[0]`, which is `SEED`, so every seed-0 value of the file is "
                   "unchanged, and each row gains `spread`, its last key",
                   "the `[minimum, maximum]` over the seeds",
                   "the file gains `held_out_calls_by_seed`, each seed's count in `SEEDS` order, after "
                   "`held_out_calls`, and `config` gains `seeds` after `seed`",
                   "`run(seeds=...)` takes any non-empty list of distinct seeds, its first giving the fields, and "
                   "raises `ValueError` on an empty or repeated one",
                   "42.996 s by the replay's `seconds:` line in `evidence` run 47768243744",
                   "`--table` gains `success_range` after `success` and `refused_range` after `refused_share`, each "
                   "`min..max` to 3 decimals, `-` for a row with no `spread`"):
        assert phrase in bullet, phrase


def test_the_changelog_holds_v1_844_and_its_clause_leaves_the_status_line():
    # named test_the_changelog_ends_with_v1_844_and_the_status_line_leads_with_it until v1.845 (row T111), whose
    # CHANGELOG line follows it and whose Status clause leads, then test_the_changelog_holds_v1_844_and_the_status_
    # line_keeps_its_clause until v1.849 (row T114), whose clause pushes v1.844's off the line
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-317]
    assert last.startswith("- v1.844 (2026-12-07): spec, code, data, docs and tests (12.33, row E28e, review "
                           "iter-725 nit 7). ")
    assert last.endswith(" Every seed-0 value is unchanged; no package module or README transcript changes.")
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # its clause ended the line from v1.848 (row T113) and leaves it from v1.849 (row T114)
    assert "; v1.844, " not in status and "the RouterBench rate-limit replay runs five seeds" not in status


# rate-limits.json at v1.843 (2bc947c), before the seeds: each row's correct answers, calls moved, calls refused
# and cost to 4 decimals, and each unlimited row's peaks summed, so a seed-0 value that moves fails
V1_843_ROWS = (
    (10260, 0, 0, 7.8755), (10260, 0, 0, 7.8755), (8830, 5130, 1493, 10.3408), (7474, 7361, 3080, 10.1614),
    (11535, 0, 0, 25.4002), (11535, 0, 0, 25.4002), (9917, 5606, 1319, 15.009), (9074, 8387, 2022, 9.7722),
    (10635, 0, 0, 12.0435), (10635, 0, 0, 12.0435), (6922, 3172, 4714, 7.8283), (4428, 3054, 7974, 4.9648),
    (11535, 0, 0, 25.4002), (11535, 0, 0, 25.4002), (9633, 5444, 1472, 15.408), (8643, 8167, 2233, 10.4888),
    (11384, 0, 0, 24.0217), (11384, 0, 0, 24.0217), (7676, 3235, 3855, 15.4531), (5529, 4283, 6222, 11.1349),
    (11535, 0, 0, 25.4002), (11535, 0, 0, 25.4002), (8216, 3690, 3241, 15.2324), (6479, 5431, 4983, 10.1284),
    (11535, 0, 0, 25.3705), (11535, 0, 0, 25.3705), (9852, 6016, 868, 15.1055), (9007, 9091, 1283, 10.0593),
    (11535, 0, 0, 25.4002), (11535, 0, 0, 25.4002), (9812, 6000, 931, 15.464), (8923, 8974, 1440, 10.5597),
)
V1_843_PEAK_SUMS = [738, 616, 706, 616, 660, 616, 616, 616]


def test_every_committed_seed_0_value_is_v1_843s(committed):
    result = json.loads(committed)
    calls = result["held_out_calls"]
    assert calls == 13992 and len(result["rows"]) == len(V1_843_ROWS) == 32
    assert [(round(r["success"] * calls), r["calls_moved"], r["calls_refused"], round(r["cost_usd"], 4))
            for r in result["rows"]] == list(V1_843_ROWS)
    assert [sum(r["peak_requests"].values()) for r in result["rows"] if r["limit_share"] is None] == V1_843_PEAK_SUMS


# --- the readings (v1.845, row T111, review iter-749 should-fix 1 to 3, nits 1, 2, 4, 6 and 7) ---------------------

# rate-limits.json at v1.843 (2bc947c) by sha256 (review iter-749 nit 6): the file less each row's `spread`,
# `held_out_calls_by_seed` and `config.seeds`, written as the script writes, is that file byte for byte, so its
# `rpm_limits`, each model's peak and every cost digit are pinned as well
V1_843_SHA256 = "f84573e09111447e01f9bad43633941ddd0f01ba28129e93a7ba7dc43781ea98"
MILD_ROWS = {(bar, "cost_blind") for bar in (0.6, 0.7, 0.8, 0.9)} | {(0.6, "cost_effective"), (0.9, "cost_effective")}


def test_the_seed_0_part_of_the_committed_file_is_v1_843s_file_byte_for_byte(committed):
    result = json.loads(committed)
    result.pop("held_out_calls_by_seed")
    result["config"].pop("seeds")
    for row in result["rows"]:
        row.pop("spread")
    text = json.dumps(result, indent=2) + "\n"
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == V1_843_SHA256


def test_seed_0_is_the_mild_end_of_12_of_the_16_limited_ranges(committed):
    result = json.loads(committed)
    limited = [r for r in result["rows"] if r["limit_share"] not in (None, 1.0)]
    mild = [(r["bar"], r["flavor"], r["limit_share"]) for r in limited
            if r["success"] == r["spread"]["success"][1] and r["refused_share"] == r["spread"]["refused_share"][0]]
    assert len(limited) == 16 and len(mild) == 12
    assert {(bar, flavor) for bar, flavor, _ in mild} == MILD_ROWS and {s for _, _, s in mild} == {0.5, 0.25}
    assert {len(r["rpm_limits"]) for r in result["rows"] if r["flavor"] == "cost_blind" and r["rpm_limits"]} == {3}
    assert len(result["models"]) == 11


def test_results_md_names_the_seeds_and_says_which_readings_are_seed_0s():
    text = _section(RESULTS_MD.read_text(encoding="utf-8"), "## Under a request limit")
    assert "of the row over the seeds;" not in text and "its lowest and highest over the seeds." not in text
    assert text.count("`success` of the row over seeds 0 to 4; ") == 1
    assert text.count(" over the same seeds. Every other column is seed 0's.\n") == 1
    assert text.count("the lowest `success` at 25% at seed 0 is 0.316 ") == 1
    assert text.count("over the answered calls alone the lowest at seed 0 is 0.685 ") == 1
    assert text.count("in 12 of the 16 limited rows, every `cost_blind` one among them: seed 0's `cost_blind` limits "
                      "name only 3 of the 11 models") == 1


def test_design_12_33_states_v1_845s_readings_bullet():
    body = _design_12_33()
    head = "- Rate-limit readings (v1.845, row T111, review iter-749 should-fix 1 to 3, nits 1, 2, 4, 6 and 7): "
    [bullet] = [x for x in body if x.startswith(head)]
    assert body.index(bullet) == 5 and body[6].startswith("- Rate-limit workers (v1.854, ")  # v1.854's follows
    for phrase in ("RESULTS.md's column paragraph names the seeds of `config.seeds` where it explains "
                   "`success_range` and `refused_range`, and says every other column is seed 0's",
                   "the 50% line's lowest `success` at 25% and the answered-calls floor each say `at seed 0`",
                   "12 of 16, every `cost_blind` row among them, and that seed 0's `cost_blind` limits name 3 of the "
                   "11 models",
                   "under `cost_blind` that replay calls 3 models at seed 0, 6 at seeds 1 to 3 and 5 at seed 4",
                   "in 15 of the 16 limited rows the seed with the highest `success` is the one whose models with no "
                   "limit answer the largest share of the calls",
                   "`cost_usd`'s range is of totals over each seed's own held-out calls, 13,992 to 14,149, so up to "
                   "1.12% of it is the count and not the routing",  # 1.1% until v1.854 (review iter-751 nit 1)
                   "No repo test can rebuild seeds 1 to 4 without the pickle, so the `evidence` workflow's "
                   "byte-for-byte `Compare` of the file is their one check",
                   f"is the v1.843 file, `{V1_843_SHA256}`, a site on 4.3's second list",
                   "README's RouterBench sentence is unchanged, as it says one seed's replay"):
        assert phrase in bullet, phrase
    assert not bullet.endswith(".")
    [seeds] = [x for x in body if x.startswith("- Rate-limit seeds (v1.844, ")]
    assert "Five seeds, the fewest row E28e allows: " in seeds and "the fewest the row allows" not in seeds
    assert ("so the four added seeds cost about 172 s there, about 511 s in all against row CI25's 630 s (v1.845: the "
            "first five-seed run, 47807206366, took 709 s, 352.508 s of it the replay's line, row E28f).") in seeds
    assert 511 == 339 + 172 and round(5 * 42.996 - 42.996) == 172
    assert f"{100 * (14149 - 13992) / 13992:.2f}%" == "1.12%"
    design = DESIGN.read_text(encoding="utf-8")
    four = design[design.index("### 4.3 "):design.index("### 4.4 ")]
    assert four.count("(six, each a fixture file's bytes or a converter's rows; seven from v1.845, row T111, the "
                      "seventh the seed-0 part of RouterBench's `rate-limits.json`).") == 1


def test_the_changelog_holds_v1_845_and_its_clause_leaves_the_status_line():
    # named test_the_changelog_ends_with_v1_845_and_the_status_line_leads_with_it until v1.846 (row CI25), whose
    # CHANGELOG line follows it and whose Status clause leads, then test_the_changelog_holds_v1_845_and_the_status_
    # line_keeps_its_clause until v1.850 (row DOC70), whose clause pushes v1.845's off the line
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-316]
    assert last.startswith("- v1.845 (2026-12-07): docs and tests (4.3, 12.33, row T111, review iter-749 should-fix 1 "
                           "to 3, nits 1, 2, 4, 6 and 7). ")
    assert last.endswith(" v1.844's Status clause lacks its CHANGELOG line's docs; no code, data or README change.")
    assert len(last.encode("utf-8")) <= 600
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # its clause ended the line from v1.849 (row T114) and leaves it from v1.850 (row DOC70)
    assert "; v1.845, " not in status and "say where seed 0 sits in each range and why" not in status
    assert status.endswith("(row TASKTOK1); earlier versions are in CHANGELOG.md)") and status.count("; v1.") == 4


# --- the seeds in worker processes (v1.854, row E28f, review iter-751 nit 1) --------------------------------------

V1_844_FILE_SHA256 = "c5f3d9ede95df3b0c58fbea8c2658207630eb23a658e56dda2f7e05408e116d9"  # rate-limits.json at f950348


class _Pool:
    """A stand-in for `ProcessPoolExecutor` that runs each call here and records how it was made."""

    made = []

    def __init__(self, max_workers=None, mp_context=None):
        _Pool.made.append((max_workers, None if mp_context is None else mp_context.get_start_method()))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def submit(self, fn, *args, **kwargs):
        future = concurrent.futures.Future()
        future.set_result(fn(*args, **kwargs))
        return future

    def map(self, fn, *iterables):
        return [fn(*args) for args in zip(*iterables)]


class _NoPool:
    def __init__(self, *args, **kwargs):
        raise AssertionError("no pool should be made")


class _LastFirstPool(_Pool):
    """A stand-in for `ProcessPoolExecutor` whose futures finish last-submitted first (v1.855, row T119, review
    iter-761 nit 6). `submit` hands back a pending future; once the caller waits on one (its `result` or, from v1.856,
    its `exception`, or the waiter that `concurrent.futures.as_completed` and `wait` put on each pending future), a
    thread runs the calls submitted so far from the last to the first, each future done before the next call starts,
    so a merge in completion order takes seed 4's rows first. A caller that never waits so, one that only polls
    `done()` or sleeps, fails rather than hangs (v1.856, row T120, review iter-762 nit 2): once calls have been pending
    `patience_s` with no caller waiting, the thread ends each with an `AssertionError`, and when the pool closes,
    `__exit__` itself ends so each call no look of the thread took and raises one, unless the block raised already.
    Each look of the thread, each `submit` and the close hold `lock`, so a call submitted just before the close is
    never lost between a look that found none and the close (review iter-763 must-fix 1), and a wait is a flag on its
    own future, which no later batch clears (should-fix 1). `__exit__` waits at most `patience_s` for a call still
    running, then raises `AssertionError`, or lets the block's own error go on (should-fix 2); the thread, a daemon,
    ends once that call returns."""

    finished = []
    patience_s = 10.0  # 12.33's `its patience, 10 s` (v1.856)

    def __init__(self, max_workers=None, mp_context=None):
        super().__init__(max_workers, mp_context)
        self.lock = threading.Lock()
        self.calls, self.closed, self.since, self.left = [], False, None, 0  # calls: those no look has taken yet
        self.thread = threading.Thread(target=self._finish, daemon=True)
        self.thread.start()

    def __exit__(self, kind, error, trace):
        with self.lock:
            self.closed = True
        self.thread.join(self.patience_s)
        with self.lock:  # what no look took, whether or not the thread looked again after the close
            left, self.calls = self.calls, []
        self.left += self._fail(left, "_LastFirstPool: the pool closed with this call pending, no caller having "
                                      "waited on it")
        if kind is not None:
            return False  # the block's own error goes on (review iter-763 should-fix 2)
        if self.thread.is_alive():
            raise AssertionError(f"_LastFirstPool: a call still runs {self.patience_s} s after the pool closed")
        if self.left:
            raise AssertionError(f"_LastFirstPool: {self.left} of its calls were still pending when the pool closed, "
                                 "no caller having waited on them")
        return False

    def submit(self, fn, *args, **kwargs):
        class _Future(concurrent.futures.Future):
            waited = False  # set by a wait on this future alone (review iter-763 should-fix 1)

            def result(self, timeout=None):
                self.waited = True
                return super().result(timeout)

            def exception(self, timeout=None):  # a wait as well, from v1.856 (row T120)
                self.waited = True
                return super().exception(timeout)

        future = _Future()
        with self.lock:
            if self.closed:
                raise RuntimeError("cannot schedule new futures after shutdown")
            self.calls.append((future, fn, args, kwargs))
        return future

    @staticmethod
    def _fail(calls, message):
        """End each call's future with an `AssertionError`, a cancelled one only told so; how many were ended."""
        failed = 0
        for future, *_ in calls:
            if future.set_running_or_notify_cancel():
                future.set_exception(AssertionError(message))
                failed += 1
        return failed

    def _step(self):
        """One look at the calls no look has taken, under `lock`; False once the pool has closed and no call waits."""
        batch = expired = ()
        with self.lock:
            # `_waiters` is a private attribute of `concurrent.futures.Future` (CPython's concurrent/futures/_base.py),
            # the list that `as_completed` and `wait` add their waiter to; read by `getattr`, so on a Python without it
            # those callers meet the patience below and fail rather than hang (v1.856, row T120, review iter-762 nit 3)
            if any(future.waited or getattr(future, "_waiters", None) for future, *_ in self.calls):
                batch, self.calls, self.since = self.calls, [], None
            elif self.closed:
                return False  # `__exit__` ends what is left, under this lock, once it has joined this thread
            elif not self.calls:
                self.since = None
                return True
            else:
                now = time.monotonic()
                self.since = now if self.since is None else self.since
                if now - self.since < self.patience_s:
                    return True
                expired, self.calls, self.since = self.calls, [], None
        self._fail(expired, f"_LastFirstPool: no caller waited on this call within {self.patience_s} s, by result, "
                            "exception, as_completed or wait")
        for future, fn, args, kwargs in reversed(batch):  # outside the lock, so a call may submit or wait
            if not future.set_running_or_notify_cancel():
                continue
            try:
                future.set_result(fn(*args, **kwargs))
            except BaseException as error:  # the caller sees it, as a pool's future would show it
                future.set_exception(error)
            _LastFirstPool.finished.append(args[-1])
        return True

    def _finish(self):
        while self._step():
            time.sleep(0.001)


def test_workers_is_one_per_seed(rl):
    assert rl.WORKERS == len(rl.SEEDS) == 5


def test_the_pool_gives_the_serial_runs_dict_and_text(rl, small):
    serial = json.dumps(small, indent=2)
    for workers in (rl.WORKERS, 2):
        pooled = rl.run(_matrix(), bars=(0.6, 0.8), shares=(1.0, 0.5, 0.25), workers=workers)
        assert pooled == small and json.dumps(pooled, indent=2) == serial, workers


def test_the_pool_is_a_fork_pool_of_the_lesser_of_workers_and_seeds(rl, small, monkeypatch):
    monkeypatch.setattr(rl, "ProcessPoolExecutor", _Pool)
    monkeypatch.setattr(_Pool, "made", [])
    assert rl.run(_matrix(), bars=(0.6, 0.8), shares=(1.0, 0.5, 0.25), workers=8) == small
    assert rl.run(_matrix(), bars=(0.6, 0.8), shares=(1.0, 0.5, 0.25), workers=3) == small
    assert _Pool.made == [(5, "fork"), (3, "fork")]


def test_the_rows_come_back_in_seed_order_when_the_seeds_finish_last_first(rl, small, singles, monkeypatch):
    # v1.855 (row T119, review iter-761 nit 6): a merge in completion order fails here by construction, not by luck
    monkeypatch.setattr(rl, "ProcessPoolExecutor", _LastFirstPool)
    monkeypatch.setattr(_Pool, "made", [])
    monkeypatch.setattr(_LastFirstPool, "finished", [])
    assert rl.run(_matrix(), bars=(0.6, 0.8), shares=(1.0, 0.5, 0.25), workers=5) == small
    assert _LastFirstPool.finished == [4, 3, 2, 1, 0] and _Pool.made == [(5, "fork")]
    # and that order would show: the seeds' first rows and held-out counts differ, so taking seed 4's first would not
    # give `small`
    assert singles[4]["rows"][0] != singles[0]["rows"][0]
    assert small["held_out_calls_by_seed"] != small["held_out_calls_by_seed"][::-1]
    # the stand-in itself: a caller that takes results as they finish sees seed 4 first, then 3 to 0
    monkeypatch.setattr(_LastFirstPool, "finished", [])
    with _LastFirstPool() as pool:
        futures = [pool.submit(lambda seed: seed * 10, seed) for seed in rl.SEEDS]
        assert [future.result() for future in concurrent.futures.as_completed(futures)] == [40, 30, 20, 10, 0]
    assert _LastFirstPool.finished == [4, 3, 2, 1, 0] and not pool.thread.is_alive()


def test_the_last_first_pool_fails_a_caller_that_only_polls_done_within_its_patience(rl, monkeypatch):
    # v1.856 (row T120, review iter-762 nit 2): an AssertionError at the bound, not a hang; the loop below gives up at
    # 10 s, so a stand-in that never ends such calls fails here too
    monkeypatch.setattr(_Pool, "made", [])
    monkeypatch.setattr(_LastFirstPool, "finished", [])
    monkeypatch.setattr(_LastFirstPool, "patience_s", 0.5)
    started = time.monotonic()
    with _LastFirstPool() as pool:
        futures = [pool.submit(lambda seed: seed * 10, seed) for seed in rl.SEEDS]
        while not all(future.done() for future in futures) and time.monotonic() - started < 10:
            time.sleep(0.01)
        took = time.monotonic() - started
        assert all(future.done() for future in futures)
    assert 0.5 <= took < 10 and _LastFirstPool.finished == [] and pool.left == 0 and not pool.thread.is_alive()
    for future in futures:
        with pytest.raises(AssertionError, match=r"^_LastFirstPool: no caller waited on this call within 0[.]5 s, by "
                                                 r"result, exception, as_completed or wait$"):
            future.result(timeout=0)


def test_the_last_first_pool_fails_a_caller_that_leaves_it_before_waiting(rl, monkeypatch):
    # v1.856 (row T120, review iter-762 nit 2): the calls still pending when the pool closes end with an
    # AssertionError and `__exit__` raises one, so a later `result()` fails rather than hangs
    monkeypatch.setattr(_Pool, "made", [])
    monkeypatch.setattr(_LastFirstPool, "finished", [])
    with pytest.raises(AssertionError, match=r"^_LastFirstPool: 5 of its calls were still pending when the pool "
                                             r"closed, no caller having waited on them$"):
        with _LastFirstPool() as pool:
            futures = [pool.submit(lambda seed: seed * 10, seed) for seed in rl.SEEDS]
    assert _LastFirstPool.finished == [] and pool.left == 5 and not pool.thread.is_alive()
    for future in futures:
        with pytest.raises(AssertionError, match=r"^_LastFirstPool: the pool closed with this call pending, no "
                                                 r"caller having waited on it$"):
            future.result(timeout=10)
    # a block that raised keeps its own error
    with pytest.raises(KeyError):
        with _LastFirstPool() as pool:
            pool.submit(lambda seed: seed, 0)
            raise KeyError("the block's own")
    assert pool.left == 1 and not pool.thread.is_alive()


def test_the_last_first_pool_counts_exception_as_a_wait(rl, monkeypatch):
    # v1.856 (row T120, review iter-762 nit 2): `exception` blocks as `result` does, so it starts the calls too
    monkeypatch.setattr(_Pool, "made", [])
    monkeypatch.setattr(_LastFirstPool, "finished", [])
    with _LastFirstPool() as pool:
        futures = [pool.submit(lambda seed: seed * 10, seed) for seed in rl.SEEDS]
        assert [future.exception(timeout=10) for future in futures] == [None] * 5
    assert _LastFirstPool.finished == [4, 3, 2, 1, 0] and [future.result() for future in futures] == [0, 10, 20, 30, 40]
    assert pool.left == 0 and not pool.thread.is_alive()


def test_the_last_first_pool_s_close_ends_the_calls_its_thread_never_took(rl, monkeypatch):
    # review iter-763 must-fix 1: the thread found no call, and the caller submitted five and closed the pool before it
    # looked again; here the thread never looks again, so only the close can end them
    monkeypatch.setattr(_LastFirstPool, "finished", [])
    monkeypatch.setattr(_LastFirstPool, "_finish", lambda self: None)
    with pytest.raises(AssertionError, match=r"^_LastFirstPool: 5 of its calls were still pending when the pool "
                                             r"closed, no caller having waited on them$"):
        with _LastFirstPool() as pool:
            assert pool._step() is True  # an open pool with no call: look again
            futures = [pool.submit(lambda seed: seed * 10, seed) for seed in rl.SEEDS]
    assert pool._step() is False and pool.left == 5 and pool.calls == [] and _LastFirstPool.finished == []
    for future in futures:
        with pytest.raises(AssertionError, match=r"^_LastFirstPool: the pool closed with this call pending, no "
                                                 r"caller having waited on it$"):
            future.result(timeout=0)
    with pytest.raises(RuntimeError, match=r"^cannot schedule new futures after shutdown$"):
        pool.submit(lambda seed: seed, 0)


def test_the_last_first_pool_keeps_a_wait_that_comes_while_a_batch_runs(monkeypatch):
    # review iter-763 should-fix 1: a wait on a call submitted while the first batch runs starts the next look's batch;
    # a patience of 0 would end that call at once had the wait been lost
    monkeypatch.setattr(_LastFirstPool, "finished", [])
    monkeypatch.setattr(_LastFirstPool, "patience_s", 0.0)
    monkeypatch.setattr(_LastFirstPool, "_finish", lambda self: None)
    later = []

    def first(seed):
        later.append(pool.submit(lambda seed: seed * 10, 1))
        with pytest.raises(concurrent.futures.TimeoutError):
            later[0].exception(timeout=0)  # a wait, while this batch runs
        return seed

    with _LastFirstPool() as pool:
        future = pool.submit(first, 0)
        with pytest.raises(concurrent.futures.TimeoutError):
            future.result(timeout=0)
        assert pool._step() is True and future.result(timeout=0) == 0 and not later[0].done()
        assert pool._step() is True and later[0].result(timeout=0) == 10
    assert _LastFirstPool.finished == [0, 1] and pool.left == 0


def test_the_last_first_pool_lets_the_block_s_error_go_on_while_a_call_still_runs(monkeypatch):
    # review iter-763 should-fix 2: `__exit__` waits `patience_s` for a running call, then lets the block's own error go
    # on, or raises its own when the block raised none
    monkeypatch.setattr(_LastFirstPool, "finished", [])
    monkeypatch.setattr(_LastFirstPool, "patience_s", 0.2)
    started, release = threading.Event(), threading.Event()

    def held(seed):
        started.set()
        release.wait(10)
        return seed

    try:
        with pytest.raises(KeyError, match="the block's own"):
            with _LastFirstPool() as pool:
                future = pool.submit(held, 0)
                with pytest.raises(concurrent.futures.TimeoutError):
                    future.result(timeout=0.05)
                assert started.wait(10)
                raise KeyError("the block's own")
        assert pool.thread.is_alive() and not future.done() and pool.left == 0
        started.clear()
        with pytest.raises(AssertionError, match=r"^_LastFirstPool: a call still runs 0[.]2 s after the pool closed$"):
            with _LastFirstPool() as other:
                held_too = other.submit(held, 1)
                with pytest.raises(concurrent.futures.TimeoutError):
                    held_too.result(timeout=0.05)
                assert started.wait(10)
    finally:
        release.set()
    pool.thread.join(10)
    other.thread.join(10)
    assert not pool.thread.is_alive() and not other.thread.is_alive()
    assert future.result(timeout=0) == 0 and held_too.result(timeout=0) == 1
    assert sorted(_LastFirstPool.finished) == [0, 1]  # the two held calls end in either order once `release` is set


def test_one_worker_one_seed_or_no_fork_runs_no_pool(rl, small, singles, monkeypatch):
    monkeypatch.setattr(rl, "ProcessPoolExecutor", _NoPool)
    assert rl.run(_matrix(), bars=(0.6, 0.8), shares=(1.0, 0.5, 0.25), workers=1) == small
    assert rl.run(_matrix(), bars=(0.6, 0.8), shares=(1.0, 0.5, 0.25), seeds=(2,), workers=5) == singles[2]
    monkeypatch.setattr(multiprocessing, "get_all_start_methods", lambda: ["spawn"])
    assert rl.run(_matrix(), bars=(0.6, 0.8), shares=(1.0, 0.5, 0.25), workers=5) == small


def test_workers_must_be_a_positive_integer(rl):
    for workers in (0, -1, 1.0, True, "5", None):
        with pytest.raises(ValueError, match=re.escape(f"workers must be a positive integer, got {workers!r}")):
            rl.run(_matrix(), bars=(0.6,), shares=(1.0,), workers=workers)


def test_main_runs_the_seeds_in_workers(rl, tmp_path, monkeypatch):
    matrix, out = tmp_path / "m.jsonl", tmp_path / "out.json"
    matrix.write_text("".join(json.dumps({"task": o.task, "item": o.item, "model": o.model, "correct": o.correct,
                                          "cost_usd": o.cost_usd}) + "\n" for o in _matrix()), encoding="utf-8")
    seen, real = [], rl.run

    def recording(outcomes, **kwargs):
        seen.append(kwargs)
        return real(outcomes, **kwargs)

    monkeypatch.setattr(rl, "run", recording)
    assert rl.main(["--matrix", str(matrix), "--out", str(out)]) == 0
    assert seen == [{"workers": rl.WORKERS}]
    assert out.read_text(encoding="utf-8") == json.dumps(real(_matrix()), indent=2) + "\n"


def test_the_committed_file_is_v1_844s_byte_for_byte(committed):
    assert hashlib.sha256(committed.encode("utf-8")).hexdigest() == V1_844_FILE_SHA256


def test_the_script_docstring_names_the_workers():
    doc = " ".join(ast.get_docstring(ast.parse(SCRIPT.read_text(encoding="utf-8"))).split())
    assert ("``main`` runs the seeds in ``WORKERS`` worker processes, one per seed, started by ``fork``, and takes "
            "their rows back in seed order, so the file is the serial run's (v1.854).") in doc


def test_design_12_33_states_v1_854s_workers_bullet():
    body = _design_12_33()
    # the head names v1.855 too from v1.855 (row T119), which rewrites the profile sentence (its own test below), and
    # v1.856 from v1.856 (row T120), which spells a verb of it and adds to the Tests sentence (its own test below)
    head = ("- Rate-limit workers (v1.854, row E28f, review iter-751 nit 1; v1.855, row T119, review iter-761 nits 1, 2 "
            "and 6; v1.856, row T120, review iter-762 nits 1 to 3): ")
    [bullet] = [x for x in body if x.startswith(head)]
    # from v1.863 (row E30a) the outage bullet follows it, and from v1.865 (row DOC75) the pointer to 12.36 in its place
    assert body.index(bullet) == 6 and body[7].startswith("- Outage replay (v1.863 and v1.864): ")
    assert body[8] == "" and len(body) == 9
    for phrase in ("`run` takes `workers`, 1 by default, which replays the seeds one after another in this process "
                   "as before.",
                   "each seed's replays (`_seed_rows`) go to a `concurrent.futures.ProcessPoolExecutor` of the lesser "
                   "of `workers` and the seed count, its processes started by `fork`,",
                   "and their rows come back in seed order, so `run` returns the serial run's dict,",
                   "where `fork` is not among `multiprocessing.get_all_start_methods()` (Windows), the seeds run in "
                   "this process.",
                   "A `workers` that is a bool, no `int` or below 1 raises `ValueError`.",
                   "`main` passes `WORKERS`, 5, one process per seed of `SEEDS`, and `config` names no worker count,",
                   f"rate-limits.json is v1.844's byte for byte, sha256 `{V1_844_FILE_SHA256}`.",
                   "this row changes no package module.",
                   "the five seeds took 153.40 s one after another, 41.54 s in a pool of 5 and 64.39 s in a pool of 4,",
                   "which GitHub gives 4 CPUs for a public repository "
                   "(https://docs.github.com/en/actions/reference/runners/github-hosted-runners)",
                   "the replay's `seconds:` line took 352.508, 341.156, 212.734 and 214.902 s in the four `evidence` "
                   "runs since v1.844.",
                   "The readings bullet's `cost_usd` ceiling reads 1.12%, (14,149 - 13,992) / 13,992, where it read "
                   "1.1% (nit 1)"):
        assert bullet.count(phrase) == 1, phrase
    assert 447_744 == 32 * 13_992 and 32 == len((0.6, 0.7, 0.8, 0.9)) * 2 * (1 + 3)
    assert not bullet.endswith(".") and bullet.isascii() and len(bullet.encode("utf-8")) <= 5_000
    design = DESIGN.read_text(encoding="utf-8")
    section = design[design.index("### 12.33 "):design.index("### 12.34 ")]
    # 12.33's cap, with 1,500 bytes of room left until v1.863 (row E30a), whose outage bullet, the one this room
    # was kept for, took most of it until v1.865 (row DOC75) moved it to 12.36
    assert len(section.encode("utf-8")) <= 15_000


def test_design_12_33_s_workers_bullet_states_v1_855s_seed_0_and_why_select_runs_per_call(committed):
    # v1.855 (row T119, review iter-761 nits 1 and 2)
    [bullet] = [x for x in _design_12_33() if x.startswith("- Rate-limit workers (v1.854, ")]
    assert bullet.startswith("- Rate-limit workers (v1.854, row E28f, review iter-751 nit 1; v1.855, row T119, review "
                             "iter-761 nits 1, 2 and 6")  # v1.856 (row T120) follows in the head
    for phrase in ("Why processes and not less work per seed: on the cached pickle's matrix seed 0 took 29.84 s, and "
                   "59.42 s under `cProfile`, where 47.44 of the 57.48 s inside `Executor.call` were `Router.select`, "
                   "which ranks the 11 models afresh for each of seed 0's 447,744 calls (32 replays of its 13,992 "
                   "held-out prompts; the other seeds hold 14,019 to 14,149), though no call changes the stats.",
                   # nit 1: a memo in the script would cut it too; the reason is what the replay is for; what follows,
                   # `a decision cached in the package would`, has its verb spelt from v1.856 (row T120; test below)
                   "A memo of `select` per task and flavor in the script would cut that with no package change, but "
                   "then the replay would no longer run the package's `Router.select` for every call as the executor "
                   "does;",
                   "a stand-in pool records `fork` and the lesser of `workers` and the seed count; another, whose "
                   "futures finish last-submitted first, seed 4 first, once the caller waits, still gives the serial "
                   "dict;"):
        assert bullet.count(phrase) == 1, phrase
    for gone in ("only a package change", "one seed took 29.84 s", "the seed's 447,744 calls", "(32 replays of 13,992)"):
        assert gone not in bullet, gone
    # the counts it names are the committed file's
    calls = json.loads(committed)["held_out_calls_by_seed"]
    assert calls[0] == 13_992 and (min(calls[1:]), max(calls[1:])) == (14_019, 14_149)
    assert 447_744 == 32 * calls[0]
    assert bullet.isascii() and not bullet.endswith(".") and len(bullet.encode("utf-8")) <= 5_000


def test_design_12_33_s_workers_bullet_states_v1_856s_verb_and_the_stand_in_s_patience():
    # v1.856 (row T120, review iter-762 nits 1 and 2)
    [bullet] = [x for x in _design_12_33() if x.startswith("- Rate-limit workers (v1.854, ")]
    assert bullet.startswith("- Rate-limit workers (v1.854, row E28f, review iter-751 nit 1; v1.855, row T119, review "
                             "iter-761 nits 1, 2 and 6; v1.856, row T120, review iter-762 nits 1 to 3): ")
    for phrase in (  # nit 1: the verb after `would`, which read as the clause before it
                   "for every call as the executor does; a decision cached in the package would cut it and keep the "
                   "replay on the package's own path, and this row changes no package module.",
                   # nit 2: after v1.855's last-first sentence
                   "still gives the serial dict; that one counts `result`, `exception`, `as_completed` and `wait` on a "
                   "future as a wait for it, and ends with an `AssertionError` each call no caller waits on within its "
                   "patience, 10 s, or still pending when it closes, the close failing those itself under the pool's "
                   "lock, so a merge that only polls `done()` fails rather than hangs, and a block's own error goes on "
                   "though a call still runs (review iter-763 must-fix 1, should-fix 1 and 2); one worker, one seed or "
                   "no `fork` makes no pool;"):
        assert bullet.count(phrase) == 1, phrase
    assert "package would, and" not in bullet
    assert _LastFirstPool.patience_s == 10.0  # the 10 s it names
    assert bullet.isascii() and not bullet.endswith(".") and len(bullet.encode("utf-8")) <= 5_000


def test_the_changelog_holds_v1_856_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_856_and_the_status_line_leads_with_it until v1.857 (row E29a), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.858 (row E29b), then
    # ..._comes_third_in_the_status_line until v1.859 (row T121), then ..._comes_fourth_in_the_status_line until
    # v1.860 (row T122), then ..._comes_fifth_in_the_status_line until v1.861 (row E29c), whose clause pushed it off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-305]
    assert last.startswith("- v1.856 (2026-12-07): docs and tests (12.33, row T120, review iter-762 nits 1 to 3). ")
    for words in ("12.33's workers bullet says a decision cached in the package would cut that time and keep the "
                  "replay on the package's own path, its verb spelt.",
                  "The test's last-first stand-in pool counts `exception` as a wait and ends with an `AssertionError` "
                  "each call no caller waits on within 10 s or still pending when it closes, so a merge that only "
                  "polls `done()` fails rather than hangs,",
                  "and a comment names its read of `Future._waiters`;"):
        assert last.count(words) == 1, words
    assert last.endswith("; no package module, script, README or evidence file changes.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.856 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # from v1.860 (row T122) its clause ended the line; from v1.861 (row E29c) it has left it, and v1.857's ended it
    assert "; v1.856, " not in status and "so such a merge fails rather than hangs (row T120)" not in status
    assert status.count("; v1.") == 4 and status.isascii() and "; v1.852, " not in status
    # v1.851's clause left the line at v1.856, so v1.852's ends it
    # from v1.857 (row E29a) v1.852's clause has left the line too, and v1.853's ends it
    # from v1.858 (row E29b) v1.853's clause has left the line too, and v1.854's ends it
    # from v1.859 (row T121) v1.854's clause has left the line too, and v1.855's ends it
    # from v1.860 (row T122) v1.855's clause has left the line too, and v1.856's ends it
    # from v1.861 (row E29c) v1.856's clause has left the line too, and v1.857's ends it
    # from v1.862 (row DOC71) v1.857's clause has left the line too, and v1.858's ends it
    # from v1.863 (row E30a) v1.858's clause has left the line too, and v1.859's ends it
    # from v1.864 (row T124) v1.859's clause has left the line too, and v1.860's ends it
    # from v1.865 (row DOC75) v1.860's clause has left the line too, and v1.861's ends it
    # from v1.866 (row T125) v1.861's clause has left the line too, and v1.862's ends it
    # later versions pushed more off; the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert status.endswith("`10**400` built and `select` ended in `OverflowError` (row TASKTOK1); earlier versions are in "
                           "CHANGELOG.md)")


def test_the_changelog_holds_v1_855_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_855_and_the_status_line_leads_with_it until v1.856 (row T120), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.857 (row E29a), then
    # ..._comes_third_in_the_status_line until v1.858 (row E29b), then ..._comes_fourth_in_the_status_line until
    # v1.859 (row T121), then ..._comes_fifth_in_the_status_line until v1.860 (row T122), whose clause pushed it off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-306]
    assert last.startswith("- v1.855 (2026-12-07): docs and tests (12.33, row T119, review iter-761 nits 1, 2 and 6). ")
    for words in ("12.33's workers bullet names seed 0 as the profiled seed, gives its 59.42 s under `cProfile` beside "
                  "the 57.48 s inside `Executor.call`,",
                  "and says a memo of `select` in the script would cut that time but the replay would then no longer "
                  "run the package's `Router.select` for every call.",
                  "A test's stand-in pool finishes the seeds last-submitted first and `run` still returns the serial "
                  "dict;"):
        assert last.count(words) == 1, words
    assert last.endswith("; no package module, script, README or evidence file changes.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.855 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # from v1.859 (row T121) its clause ended the line; from v1.860 (row T122) it has left it, and v1.856's ended it;
    # the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert "; v1.855, " not in status and "last first holds the seed-order merge (row T119)" not in status
    assert status.count("; v1.") == 4 and status.isascii() and "; v1.851, " not in status
    assert status.endswith(" (row TASKTOK1); earlier versions are in CHANGELOG.md)")  # (row T117) until v1.858 (row E29b),
    # then (row E28f) until v1.859 (row T121), then (row T119) until v1.860 (row T122), then (row T120) until
    # v1.861 (row E29c), then (row E29a) until v1.862 (row DOC71), then (row E29b) until v1.863 (row E30a), then
    # (row T121) until v1.864 (row T124), then (row T122) until v1.865 (row DOC75)


def test_the_changelog_holds_v1_854_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_854_and_the_status_line_leads_with_it until v1.855 (row T119), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.856 (row T120), then
    # ..._comes_third_in_the_status_line until v1.857 (row E29a), then ..._comes_fourth_in_the_status_line until
    # v1.858 (row E29b), then ..._comes_fifth_in_the_status_line until v1.859 (row T121), whose clause pushed it off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-307]
    assert last.startswith("- v1.854 (2026-12-07): spec, code and tests (12.33, row E28f, review iter-751 nit 1). ")
    for words in ("`rate_limits.py`'s `run` takes `workers`, and `main` runs the five seeds in five worker processes "
                  "started by `fork`, their rows taken back in seed order, so rate-limits.json is unchanged byte for "
                  "byte;",
                  "one worker, one seed or no `fork` runs them in this process.",
                  "12.33 says why, from a profile of one seed, and its readings bullet's `cost_usd` ceiling reads "
                  "1.12%;"):
        assert last.count(words) == 1, words
    assert last.endswith("; no package module, README or results file changes.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.854 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # from v1.858 (row E29b) its clause ended the line; from v1.859 (row T121) it has left it, and v1.855's ended it;
    # the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert "; v1.854, " not in status and "and 12.33 says why from a profile of one seed (row E28f)" not in status
    assert status.count("; v1.") == 4 and status.isascii() and "; v1.850, " not in status
    assert status.endswith(" (row TASKTOK1); earlier versions are in CHANGELOG.md)")  # (row T117) until v1.858 (row E29b),
    # then (row E28f) until v1.859 (row T121), then (row T119) until v1.860 (row T122), then (row T120) until
    # v1.861 (row E29c), then (row E29a) until v1.862 (row DOC71), then (row E29b) until v1.863 (row E30a), then
    # (row T121) until v1.864 (row T124), then (row T122) until v1.865 (row DOC75)
