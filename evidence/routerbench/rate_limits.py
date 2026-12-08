"""Replay RouterBench's held-out prompts through the executor under a request limit (DESIGN 12.33 v1.822).

Usage:
  python evidence/routerbench/rate_limits.py --matrix routerbench-matrix.jsonl --out rate-limits.json
  python evidence/routerbench/rate_limits.py --table rate-limits.json

``--matrix`` is the outcome matrix that ``evidence/routerbench/convert.py`` writes (DESIGN 12.6). For each
bar and flavor of ``results.json`` and each seed of ``SEEDS``, each eval is routed on its calibration half as
``evaluate`` routes it (12.3), with ``MAX_FALLBACKS`` fallbacks, and every held-out prompt of every eval is sent
through ``Executor.call`` in one shuffled order, call ``i`` at ``i / RATE_PER_S`` seconds on a fake clock. The
provider answers every call and no check rejects an answer, so only the limiter moves a call down its route; each
answer is scored afterwards by the matrix's recorded correctness and cost of the model that gave it. The
unlimited replay is run first, and then one replay with every model's ``rpm_limit`` at each share of
``SHARES`` of the most requests the unlimited replay sent it in any ``WINDOW_S`` window. A row holds the first
seed's (``SEED``) fields and, under ``spread``, each measure's minimum and maximum over the seeds (v1.844);
``--table`` prints the table RESULTS.md shows (v1.824). ``main`` runs the seeds in ``WORKERS`` worker processes,
one per seed, started by ``fork``, and takes their rows back in seed order, so the file is the serial run's (v1.854).
Standard library and the ``model_routing`` package only.
"""

from __future__ import annotations

import argparse
import json
import math
import multiprocessing
import random
import sys
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from model_routing import (Completion, Executor, Model, RateLimited, RateLimiter, Registry, Router, Stats, Task,
                           load_outcomes, split_items)

BARS = (0.6, 0.7, 0.8, 0.9)
FLAVORS = ("cost_effective", "cost_blind")
SEED = 0
SEEDS = (0, 1, 2, 3, 4)
WORKERS = len(SEEDS)  # one process per seed (v1.854)
SPREAD = ("success", "cost_usd", "moved_share", "refused_share")
CALIBRATION_FRACTION = 0.5
MIN_SAMPLES = 30
CONFIDENCE = 0.95
MAX_FALLBACKS = 2
RATE_PER_S = 10
WINDOW_S = 60.0
SHARES = (1.0, 0.5, 0.25)
TABLE_COLUMNS = ("bar", "flavor", "limit_share", "success", "success_range", "answered_success", "cost_usd",
                 "moved_share", "refused_share", "refused_range")
SOURCE = {
    "dataset": "https://huggingface.co/datasets/withmartian/routerbench",
    "file": "routerbench_0shot.pkl",
    "revision": "784021482c3f320c6619ed4b3bb3b41a21424fcb",
    "licence": "RouterBench code MIT (https://github.com/withmartian/routerbench); the dataset card states no "
               "data licence",
    "regenerate": [
        "python evidence/routerbench/convert.py --out routerbench-matrix.jsonl",
        "python evidence/routerbench/rate_limits.py --matrix routerbench-matrix.jsonl "
        "--out evidence/routerbench/rate-limits.json",
    ],
}


@dataclass(frozen=True)
class _Priced(Model):
    """A model of 12.3's routed registry: any call costs its mean calibration cost, as the evaluator's
    ``_CalibrationPriced`` does, and ``cost`` also takes the cache keywords the executor passes."""

    mean_cost: float = 0.0

    def cost(self, input_tokens, output_tokens, **counts) -> float:
        return self.mean_cost

    def base_cost(self, input_tokens, output_tokens) -> float:
        return self.mean_cost


def _registry(models, mean_cost) -> Registry:
    """12.3's routed registry (``evaluate._routed_registry``), each model at its mean calibration cost."""
    return Registry([_Priced(m, m, mean_cost[m] * 1_000_000, 0.0, 2 ** 62, mean_cost=mean_cost[m])
                     for m in models])


class _Answering:
    """A provider that answers every call, so only the limiter moves a call."""

    def complete(self, model_id, messages, timeout_s, **options):
        return Completion("", 1, 0)


def _table(outcomes):
    table, models = {}, set()
    for o in outcomes:
        table.setdefault(o.task, {}).setdefault(o.item, {})[o.model] = (o.correct, o.cost_usd)
        models.add(o.model)
    return table, sorted(models)


def routers(table, models, bar, seed=SEED):
    """Each task's router over its calibration half at ``bar`` (12.3's, with ``MAX_FALLBACKS``) and its
    held-out items."""
    out = {}
    for task in sorted(table):
        cal, held = split_items(table[task], seed, CALIBRATION_FRACTION)
        stats = Stats()
        mean_cost = {}
        for m in models:
            stats.add(task, m, sum(table[task][i][m][0] for i in cal), len(cal))
            mean_cost[m] = math.fsum(table[task][i][m][1] for i in cal) / len(cal)
        spec = Task(name=task, bar=bar, min_samples=MIN_SAMPLES, confidence=CONFIDENCE,
                    independent_of_generator=False, expected_input_tokens=1, expected_output_tokens=0,
                    on_no_model="best_available", max_fallbacks=MAX_FALLBACKS)
        out[task] = (Router(_registry(models, mean_cost), {task: spec}, stats), held)
    return out


def replay(table, block, flavor, order, limits=None):
    """Send ``order``'s (task, item) calls through one executor per task, sharing one limiter when ``limits``
    is not None; return the summary and each model's call times."""
    now = [0.0]
    limiter = None if limits is None else RateLimiter(limits, batch_share=0.0, window_s=WINDOW_S,
                                                       clock=lambda: now[0])
    ids = iter(range(len(order)))
    executors = {task: Executor(router, _Answering(), clock=lambda: now[0], now=lambda: "2026-12-05T00:00:00Z",
                                id_factory=lambda: f"c{next(ids)}", rate_limiter=limiter)
                 for task, (router, _) in block.items()}
    correct, costs, times = 0, {task: [] for task in block}, {}
    moved = refused = 0
    for i, (task, item) in enumerate(order):
        now[0] = i / RATE_PER_S
        try:
            result = executors[task].call(task, [{"role": "user", "content": item}], flavor=flavor,
                                          prompt_tokens=1)
        except RateLimited:
            refused += 1
            continue
        model = result.model
        moved += model != result.decision.primary
        times.setdefault(model, []).append(now[0])
        ok, cost = table[task][item][model]
        correct += ok
        costs[task].append(cost)
    total = len(order)
    return ({"success": correct / total, "cost_usd": math.fsum(math.fsum(costs[t]) for t in sorted(costs)),
             "calls_moved": moved, "calls_refused": refused, "moved_share": moved / total,
             "refused_share": refused / total}, times)


def peaks(times):
    """Each model's most calls in any ``WINDOW_S`` window, the window the limiter prunes by."""
    out = {}
    for model, ts in sorted(times.items()):
        window, most = deque(), 0
        for t in ts:
            while window and not t - window[0] < WINDOW_S:
                window.popleft()
            window.append(t)
            most = max(most, len(window))
        out[model] = most
    return out


def limits_at(peak, share):
    """``rpm_limit`` at ``share`` of each model's peak, rounded down and at least 1; a model the unlimited replay
    never called has no limit."""
    return {m: {"rpm_limit": max(1, math.floor(share * n))} for m, n in sorted(peak.items()) if n > 0}


def _seed_rows(table, models, bars, flavors, shares, seed):
    """One seed's rows, unlimited first then each share per (bar, flavor), and its held-out call count."""
    rows, held_total = [], None
    for bar in bars:
        block = routers(table, models, bar, seed)
        order = [(task, item) for task, (_, held) in block.items() for item in held]
        random.Random(seed).shuffle(order)
        held_total = len(order)
        for flavor in flavors:
            base, times = replay(table, block, flavor, order)
            peak = peaks(times)
            rows.append({"bar": bar, "flavor": flavor, "limit_share": None, "rpm_limits": None,
                         "peak_requests": peak, **base})
            for share in shares:
                limits = limits_at(peak, share)
                summary, _ = replay(table, block, flavor, order, limits)
                if share == 1.0 and summary != base:
                    raise RuntimeError(f"bar {bar}, {flavor}: the limit at each peak moved a call")
                rows.append({"bar": bar, "flavor": flavor, "limit_share": share,
                             "rpm_limits": {m: row["rpm_limit"] for m, row in limits.items()},
                             "peak_requests": None, **summary})
    return rows, held_total


def _seed_runs(table, models, bars, flavors, shares, seeds, workers):
    """Each seed's ``_seed_rows`` in seed order: here one after another, or with ``workers`` above 1 and two or more
    seeds in a ``fork`` process pool of ``min(workers, len(seeds))`` (v1.854); here too where ``fork`` is no start
    method."""
    if workers == 1 or len(seeds) == 1 or "fork" not in multiprocessing.get_all_start_methods():
        return [_seed_rows(table, models, bars, flavors, shares, seed) for seed in seeds]
    with ProcessPoolExecutor(max_workers=min(workers, len(seeds)),
                             mp_context=multiprocessing.get_context("fork")) as pool:
        futures = [pool.submit(_seed_rows, table, models, bars, flavors, shares, seed) for seed in seeds]
        return [future.result() for future in futures]


def run(outcomes, bars=BARS, flavors=FLAVORS, shares=SHARES, seeds=SEEDS, workers=1) -> dict:
    """Every seed's replays; each row is the first seed's with its ``spread`` over the seeds (v1.844). ``workers``
    above 1 runs the seeds in that many processes at most, with the same result (v1.854)."""
    seeds = list(seeds)
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError(f"seeds must be one or more distinct integers, got {seeds}")
    if not isinstance(workers, int) or isinstance(workers, bool) or workers < 1:
        raise ValueError(f"workers must be a positive integer, got {workers!r}")
    table, models = _table(outcomes)
    runs = _seed_runs(table, models, bars, flavors, shares, seeds, workers)
    rows, held_total = runs[0]
    for i, row in enumerate(rows):
        same = [seed_rows[i] for seed_rows, _ in runs]
        assert all((r["bar"], r["flavor"], r["limit_share"]) == (row["bar"], row["flavor"], row["limit_share"])
                   for r in same)
        row["spread"] = {key: [min(r[key] for r in same), max(r[key] for r in same)] for key in SPREAD}
    config = {"bars": list(bars), "flavors": list(flavors), "seed": seeds[0], "seeds": seeds,
              "calibration_fraction": CALIBRATION_FRACTION, "min_samples": MIN_SAMPLES, "confidence": CONFIDENCE,
              "max_fallbacks": MAX_FALLBACKS, "rate_per_s": RATE_PER_S, "window_s": WINDOW_S,
              "batch_share": 0.0, "shares": list(shares)}
    return {"source": SOURCE, "config": config, "tasks": len(table), "models": models,
            "held_out_calls": held_total, "held_out_calls_by_seed": [calls for _, calls in runs], "rows": rows}


def _layout(headers, rows) -> list:
    """``results.py``'s layout (12.7 v1.7): a header, a dash row, columns two spaces apart, trailing spaces
    stripped."""
    cells = [[str(c) for c in row] for row in [headers] + rows]
    widths = [max(len(row[i]) for row in cells) for i in range(len(headers))]
    lines = ["  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip() for row in cells]
    lines.insert(1, "  ".join("-" * w for w in widths))
    return lines


def _span(row, key) -> str:
    """A row's ``spread`` of ``key`` as ``min..max`` to 3 decimals, ``-`` for a row with no ``spread`` (v1.844)."""
    if "spread" not in row:
        return "-"
    low, high = row["spread"][key]
    return f"{low:.3f}..{high:.3f}"


def table(result) -> str:
    """The replay's table (v1.824): one row per entry of ``result["rows"]`` in file order. ``answered_success`` is
    the row's correct answers, ``round(success * held_out_calls)``, over the calls not refused whole (``-`` when
    every call was refused), beside ``success``, which counts a refused call wrong; rates to 3 decimals, cost to
    4, ``-`` for a ``null`` ``limit_share``. ``success_range`` and ``refused_range`` are the row's ``spread``,
    ``min..max`` to 3 decimals, ``-`` for a row with none (v1.844). ``ValueError`` when ``result`` is no object or
    lacks a key."""
    if not isinstance(result, dict):
        raise ValueError(f"expected a JSON object, got {type(result).__name__}")
    for key in ("held_out_calls", "rows"):
        if key not in result:
            raise ValueError(f"result has no {key!r} key")
    calls, out = result["held_out_calls"], []
    for row in result["rows"]:
        answered = calls - row["calls_refused"]
        share = "-" if row["limit_share"] is None else str(row["limit_share"])
        kept = "-" if answered == 0 else f"{round(row['success'] * calls) / answered:.3f}"
        out.append([str(row["bar"]), row["flavor"], share, f"{row['success']:.3f}", _span(row, "success"), kept,
                    f"{row['cost_usd']:.4f}", f"{row['moved_share']:.3f}", f"{row['refused_share']:.3f}",
                    _span(row, "refused_share")])
    return "\n".join(_layout(list(TABLE_COLUMNS), out))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="rate_limits.py", description="RouterBench under a request limit")
    parser.add_argument("--matrix", help="the outcome matrix convert.py writes")
    parser.add_argument("--out", help="results file to write")
    parser.add_argument("--table", help="a results file to print the table of (v1.824)")
    args = parser.parse_args(argv)
    if args.table is not None and (args.matrix is not None or args.out is not None):
        parser.error("--table takes no --matrix or --out")
    if args.table is None and (args.matrix is None or args.out is None):
        parser.error("--matrix and --out are both needed, or --table alone")
    try:
        if args.table is not None:
            text = table(json.loads(Path(args.table).read_text(encoding="utf-8")))
            print(text)
            return 0
        text = json.dumps(run(load_outcomes(args.matrix), workers=WORKERS), indent=2) + "\n"
        out = Path(args.out)
        part = out.with_name(out.name + ".part")
        try:
            part.write_text(text, encoding="utf-8")
            part.replace(out)
        finally:
            part.unlink(missing_ok=True)
    except (ValueError, KeyError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
