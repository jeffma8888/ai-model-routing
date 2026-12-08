"""Replay RouterBench's held-out prompts through the executor while one model is down, with and without the
executor's health rule (DESIGN 12.36 v1.863).

Usage:
  python evidence/routerbench/outage.py --matrix routerbench-matrix.jsonl --out outage.json
  python evidence/routerbench/outage.py --table outage.json

``--matrix`` is the outcome matrix that ``evidence/routerbench/convert.py`` writes (DESIGN 12.6). The replay is
``evidence/routerbench/rate_limits.py``'s (DESIGN 12.33 v1.822), loaded by file path and registered in
``sys.modules`` as ``_routerbench_rate_limits``, as LLMRouterBench's script registers it (a module already there is
reused only if its file is that script): its bars, flavors, seeds, routers, shuffled order and fake clock, with no
rate limiter. For each bar, flavor and seed the unlimited replay picks the down model, the model its routed calls
use most; then the calls of ``OUTAGE``'s stretch of the shuffled order (from a quarter of the calls to three
quarters) meet a provider that raises ``ProviderError`` on every call to that model and answers every other call,
once with no health rule and once with ``open_after_errors`` ``OPEN_AFTER_ERRORS`` and ``open_for_s`` ``OPEN_FOR_S``.
Each eval has its own executor, as the replay gives each its own router, so each keeps its own health table. A row
holds the first seed's fields and, under ``spread``, each measure's minimum and maximum over the seeds. ``main``
runs the seeds in ``WORKERS`` ``fork`` worker processes and takes their rows back in seed order, as that script
does. ``--table`` prints the table RESULTS.md shows (v1.867). Standard library and the ``model_routing`` package
only.
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import math
import multiprocessing
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from model_routing import AllModelsFailed, Completion, Executor, ProviderError, load_outcomes

_RATE_LIMITS = Path(__file__).resolve().parent / "rate_limits.py"
_MODULE = "_routerbench_rate_limits"


def _rate_limits():
    """evidence/routerbench/rate_limits.py under ``_MODULE`` in ``sys.modules``, loaded once by file path; a module
    already under that name is reused only if its ``__file__`` resolves to that script's resolved path, so a symlink
    to it is that file (v1.864), else ``ImportError``."""
    module = sys.modules.get(_MODULE)
    if module is not None:
        found = getattr(module, "__file__", None)
        try:
            path = None if found is None else Path(found).resolve()
        except TypeError:
            path = None
        if path != _RATE_LIMITS.resolve():
            raise ImportError(f"sys.modules[{_MODULE!r}] is {found!r}, not {_RATE_LIMITS}")
        return module
    spec = importlib.util.spec_from_file_location(_MODULE, _RATE_LIMITS)
    module = importlib.util.module_from_spec(spec)
    sys.modules[_MODULE] = module  # a dataclass reads its module from sys.modules too
    try:
        spec.loader.exec_module(module)
    except BaseException:
        del sys.modules[_MODULE]
        raise
    return module


RB = _rate_limits()
BARS = RB.BARS
FLAVORS = RB.FLAVORS
SEEDS = RB.SEEDS
WORKERS = RB.WORKERS
OUTAGE = (0.25, 0.75)
OPEN_AFTER_ERRORS = 3
OPEN_FOR_S = 60.0
RULES = (None, OPEN_AFTER_ERRORS)
SPREAD = ("success", "failed_calls", "calls_moved")
TABLE_COLUMNS = ("bar", "flavor", "rule", "no_outage_success", "success", "success_range", "failed_calls",
                 "failed_range", "calls_moved", "moved_range", "failed_whole")
SOURCE = {**copy.deepcopy(RB.SOURCE), "regenerate": [
    "python evidence/routerbench/convert.py --out routerbench-matrix.jsonl",
    "python evidence/routerbench/outage.py --matrix routerbench-matrix.jsonl --out evidence/routerbench/outage.json",
]}


class _Outage:
    """A provider that raises ``ProviderError`` on each call to ``down`` while ``on[0]`` is true and answers every
    other call; ``failed`` holds the clock time of each call it failed."""

    def __init__(self, down, on, clock):
        self.down, self.on, self.clock, self.failed = down, on, clock, []

    def complete(self, model_id, messages, timeout_s, **options):
        if model_id == self.down and self.on[0]:
            self.failed.append(self.clock())
            raise ProviderError(f"model {model_id!r} is down")
        return Completion("", 1, 0)


def down_model(times):
    """The model the unlimited replay's routed calls use most, the first by ID on a tie."""
    return min(times, key=lambda m: (-len(times[m]), m))


def span(calls, outage=OUTAGE):
    """The stretch's first call and the call after its last, ``int(share * calls)`` for each share of ``outage``."""
    return int(outage[0] * calls), int(outage[1] * calls)


def replay(table, block, flavor, order, down, rule, open_for_s=OPEN_FOR_S, outage=OUTAGE):
    """Send ``order``'s calls through one executor per task while ``down`` fails over ``span``; ``rule`` is the
    executors' ``open_after_errors``. Return the summary and each task's failed-call clock times."""
    now, on = [0.0], [False]
    ids = iter(range(len(order)))
    providers = {task: _Outage(down, on, lambda: now[0]) for task in block}
    executors = {task: Executor(router, providers[task], clock=lambda: now[0], now=lambda: "2026-12-08T00:00:00Z",
                                id_factory=lambda: f"c{next(ids)}", open_after_errors=rule, open_for_s=open_for_s)
                 for task, (router, _) in block.items()}
    first, last = span(len(order), outage)
    correct, costs, moved, whole, met = 0, {task: [] for task in block}, 0, 0, 0
    for i, (task, item) in enumerate(order):
        now[0], on[0] = i / RB.RATE_PER_S, first <= i < last
        try:
            result = executors[task].call(task, [{"role": "user", "content": item}], flavor=flavor,
                                          prompt_tokens=1)
        except AllModelsFailed as exc:
            whole += 1
            met += on[0] and exc.decision.primary == down
            continue
        met += on[0] and result.decision.primary == down
        moved += result.model != result.decision.primary
        ok, cost = table[task][item][result.model]
        correct += ok
        costs[task].append(cost)
    total = len(order)
    failed = {task: providers[task].failed for task in block}
    return ({"down_calls": met, "success": correct / total,
             "cost_usd": math.fsum(math.fsum(costs[t]) for t in sorted(costs)),
             "failed_calls": sum(len(f) for f in failed.values()), "calls_moved": moved,
             "calls_failed_whole": whole, "moved_share": moved / total}, failed)


def _seed_rows(table, models, bars, flavors, rules, open_for_s, seed):
    """One seed's rows, each rule in ``rules`` order per (bar, flavor), and its held-out call count."""
    rows, held_total = [], None
    for bar in bars:
        block = RB.routers(table, models, bar, seed)
        order = [(task, item) for task, (_, held) in block.items() for item in held]
        random.Random(seed).shuffle(order)
        held_total = len(order)
        for flavor in flavors:
            base, times = RB.replay(table, block, flavor, order)
            down = down_model(times)
            for rule in rules:
                summary, _ = replay(table, block, flavor, order, down, rule, open_for_s)
                rows.append({"bar": bar, "flavor": flavor, "open_after_errors": rule, "down_model": down,
                             "no_outage_success": base["success"], "no_outage_cost_usd": base["cost_usd"],
                             **summary})
    return rows, held_total


def _seed_runs(table, models, bars, flavors, rules, open_for_s, seeds, workers):
    """Each seed's ``_seed_rows`` in seed order, in a ``fork`` pool of ``min(workers, len(seeds))`` when ``workers``
    is above 1, there are two or more seeds and ``fork`` is a start method, else here."""
    args = (table, models, bars, flavors, rules, open_for_s)
    if workers == 1 or len(seeds) == 1 or "fork" not in multiprocessing.get_all_start_methods():
        return [_seed_rows(*args, seed) for seed in seeds]
    with ProcessPoolExecutor(max_workers=min(workers, len(seeds)),
                             mp_context=multiprocessing.get_context("fork")) as pool:
        futures = [pool.submit(_seed_rows, *args, seed) for seed in seeds]
        return [future.result() for future in futures]


def run(outcomes, bars=BARS, flavors=FLAVORS, seeds=SEEDS, workers=1, rule=OPEN_AFTER_ERRORS,
        open_for_s=OPEN_FOR_S) -> dict:
    """Every seed's replays, no rule and then ``rule`` per (bar, flavor); each row is the first seed's with its
    ``spread`` over the seeds, and ``workers`` above 1 runs the seeds in that many processes at most."""
    seeds = list(seeds)
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError(f"seeds must be one or more distinct integers, got {seeds}")
    if not isinstance(workers, int) or isinstance(workers, bool) or workers < 1:
        raise ValueError(f"workers must be a positive integer, got {workers!r}")
    table, models = RB._table(outcomes)
    runs = _seed_runs(table, models, bars, flavors, (None, rule), open_for_s, seeds, workers)
    rows, held_total = runs[0]
    for i, row in enumerate(rows):
        same = [seed_rows[i] for seed_rows, _ in runs]
        assert all((r["bar"], r["flavor"], r["open_after_errors"]) == (row["bar"], row["flavor"],
                                                                         row["open_after_errors"]) for r in same)
        row["down_model_by_seed"] = [r["down_model"] for r in same]
        row["spread"] = {key: [min(r[key] for r in same), max(r[key] for r in same)] for key in SPREAD}
    config = {"bars": list(bars), "flavors": list(flavors), "seed": seeds[0], "seeds": seeds,
              "calibration_fraction": RB.CALIBRATION_FRACTION, "min_samples": RB.MIN_SAMPLES,
              "confidence": RB.CONFIDENCE, "max_fallbacks": RB.MAX_FALLBACKS, "rate_per_s": RB.RATE_PER_S,
              "outage": list(OUTAGE), "open_after_errors": rule, "open_for_s": float(open_for_s)}
    return {"source": copy.deepcopy(SOURCE), "config": config, "tasks": len(table), "models": models,
            "held_out_calls": held_total, "held_out_calls_by_seed": [calls for _, calls in runs],
            "outage_calls_by_seed": [list(span(calls)) for _, calls in runs], "rows": rows}


def _span(row, key, form) -> str:
    """A row's ``spread`` of ``key`` as ``min..max``, each in ``form``, ``-`` for a row with no ``spread``."""
    if "spread" not in row:
        return "-"
    low, high = row["spread"][key]
    return f"{low:{form}}..{high:{form}}"


def table(result) -> str:
    """The replay's table (v1.867): one row per entry of ``result["rows"]`` in file order, in ``results.py``'s
    layout. ``rule`` is ``open_after_errors``, ``-`` for ``null``; rates to 3 decimals, counts as integers; each
    ``_range`` column is the row's ``spread`` of the column before it, ``-`` for a row with none; ``failed_whole`` is
    ``calls_failed_whole``. ``ValueError`` when ``result`` is no object or lacks ``rows``."""
    if not isinstance(result, dict):
        raise ValueError(f"expected a JSON object, got {type(result).__name__}")
    if "rows" not in result:
        raise ValueError("result has no 'rows' key")
    out = []
    for row in result["rows"]:
        rule = "-" if row["open_after_errors"] is None else str(row["open_after_errors"])
        out.append([str(row["bar"]), row["flavor"], rule, f"{row['no_outage_success']:.3f}",
                    f"{row['success']:.3f}", _span(row, "success", ".3f"), str(row["failed_calls"]),
                    _span(row, "failed_calls", "d"), str(row["calls_moved"]), _span(row, "calls_moved", "d"),
                    str(row["calls_failed_whole"])])
    return "\n".join(RB._layout(list(TABLE_COLUMNS), out))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="outage.py", description="RouterBench while one model is down")
    parser.add_argument("--matrix", help="the outcome matrix convert.py writes")
    parser.add_argument("--out", help="results file to write")
    parser.add_argument("--table", help="a results file to print the table of (v1.867)")
    args = parser.parse_args(argv)
    if args.table is not None and (args.matrix is not None or args.out is not None):
        parser.error("--table takes no --matrix or --out")
    if args.table is None and (args.matrix is None or args.out is None):
        parser.error("--matrix and --out are both needed, or --table alone")
    try:
        if args.table is not None:
            print(table(json.loads(Path(args.table).read_text(encoding="utf-8"))))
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
