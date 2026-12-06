"""DESIGN 12.7 v1.822 (row E28a): RouterBench's held-out prompts replayed through the executor under a request limit.

`evidence/routerbench/rate_limits.py` routes each eval on its calibration half as 12.3 does, with two fallbacks,
sends every held-out prompt of one seed through `Executor.call` on a fake clock under one shared `RateLimiter`, and
reports, per bar and flavor, the unlimited replay and one replay at each share of each model's peak requests. The
tests run it on a small hand-made matrix (the share-1.0 replay is the unlimited one, the unlimited one is
`evaluate`'s routed success and cost at that seed, a low share moves calls) and check the committed file's shape.

DESIGN 12.7 v1.823 (row T101, review iter-725 should-fix 1 to 4, nits 3, 5 and 6): the hand matrix's costs vary by
prompt, so the `evaluate` cross-check reads recorded held-out costs, not calibration means; one stream is slowed
so it spans more than one window; the moved and refused counts are pinned; `main`'s exit codes and the share-1.0
guard are tested; and with `ROUTERBENCH_PKL` set the committed file is regenerated from the pinned pickle.
"""

import importlib.util
import json
import math
import os
import random
import sys
from pathlib import Path

import pytest

from model_routing import Outcome, RateLimited, RateLimiter, evaluate, load_outcomes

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
            # the empty fields 12.7 names (v1.823, review iter-726 should-fix 3)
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
    # 12.7 v1.823's bar 0.7 clause: routes with no fallback hold 2,841 of the held-out calls (review iter-726 sf 4)
    table, models = rl._table(load_outcomes(str(matrix)))
    block = rl.routers(table, models, 0.7)
    bare = sum(len(held) for t, (router, held) in block.items()
               if not router.select(t, flavor="cost_effective").fallbacks)
    assert bare == 2841


def test_design_12_7_states_v1_823s_clauses():
    [bullet] = [x for x in _design_12_7() if x.startswith("- Rate limits (v1.822, row E28a): ")]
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
                   "a check CI skips until row E28c (added at v1.823, row T101)"):
        assert phrase in bullet, phrase
    assert "so a refused call has entries to move to" not in bullet
    assert len(bullet.encode("utf-8")) <= 6_000


def test_the_committed_bar_0_7_row_refuses_what_12_7_says(committed):
    rows = json.loads(committed)["rows"]
    [row] = [r for r in rows if (r["bar"], r["flavor"], r["limit_share"]) == (0.7, "cost_effective", 0.5)]
    assert row["calls_refused"] == 4714


def test_the_changelog_and_the_status_line_hold_v1_822():
    # named test_the_changelog_ends_with_v1_822 until v1.823 (row T101), whose line follows it
    lines = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    [k] = [i for i, x in enumerate(lines) if x.startswith("- v1.822 ")]
    assert lines[k].startswith("- v1.822 (2026-12-05): spec, code, data and tests (12.7, row E28a). ")
    assert lines[k + 1].startswith("- v1.823 ")
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.count("(row T101); v1.822, spec, code, data and tests: ") == 1


def test_the_changelog_ends_with_v1_823_and_the_status_line_leads_with_it():
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-1]
    assert last.startswith("- v1.823 (2026-12-05): docs and tests (12.7, row T101, review iter-725 should-fix 1 to 5, "
                           "nits 1 to 3, 5 and 6). ")  # nit 4 is not done (review iter-726 should-fix 1)
    assert last.endswith(" No package module, script, README transcript or evidence file changes, so nit 4's import "
                         "order waits for row E28b.")
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.823, 2026-12-05 (v1.823, docs and tests: DESIGN 12.7 says where a refused "
                             "call of the RouterBench replay has no fallback, ")
    assert status.endswith("(row T99); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "; v1.818, " not in status
