"""Replay LLMRouterBench's held-out items through the executor under a request limit, by RouterBench's script
(DESIGN 12.7 v1.857).

Usage:
  python evidence/llmrouterbench/rate_limits.py --matrix llmrouterbench-matrix.jsonl --out rate-limits.json
  python evidence/llmrouterbench/rate_limits.py --table rate-limits.json

``--matrix`` is the outcome matrix that ``evidence/llmrouterbench/convert.py`` writes (DESIGN 12.18). The replay is
RouterBench's (``evidence/routerbench/rate_limits.py``, DESIGN 12.33), loaded by file path and registered in
``sys.modules`` as ``_routerbench_rate_limits`` so that its ``fork`` workers find ``_seed_rows`` (a module already
there is reused only if its file is that script, v1.859); this script runs its ``run`` at ``BARS``, the eight bars
of ``evidence/llmrouterbench/results.json``, and puts its own ``SOURCE`` in the result's first key. Every other
constant (the seeds, the shares, the rate, the window, the fallbacks and ``WORKERS``) is that script's, and that
script is not changed, so RouterBench's file keeps its bytes. ``--table`` prints that script's table. Standard
library and the ``model_routing`` package only.
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import sys
from pathlib import Path

from model_routing import load_outcomes

_ROUTERBENCH_SCRIPT = Path(__file__).resolve().parents[1] / "routerbench" / "rate_limits.py"
_MODULE = "_routerbench_rate_limits"


def _routerbench():
    """evidence/routerbench/rate_limits.py, loaded once by file path and kept in ``sys.modules`` under ``_MODULE``,
    where a ``fork`` worker's unpickling of ``_seed_rows`` looks for it (v1.857). A module already under that name is
    reused only if its ``__file__`` resolves to that script; any other, or one with no file, raises ``ImportError``
    naming both, so a long-lived interpreter that loaded another checkout's replay under that name never runs it
    silently (v1.859), and one whose ``__file__`` is not a path (an int, bytes, or a path-like that gives bytes)
    raises the same ``ImportError``, not ``TypeError`` (v1.860)."""
    module = sys.modules.get(_MODULE)
    if module is not None:
        found = getattr(module, "__file__", None)
        try:
            path = None if found is None else Path(found).resolve()
        except TypeError:  # `Path` takes a str, or a path-like that gives a str, and nothing else
            path = None
        if path is None or path != _ROUTERBENCH_SCRIPT.resolve():
            if found is None:
                where = "a module with no file"
            elif path is None:
                where = f"a module whose __file__ is {found!r}"
            else:
                where = str(path)
            raise ImportError(f"sys.modules[{_MODULE!r}] is {where}, not {_ROUTERBENCH_SCRIPT}")
        return module
    spec = importlib.util.spec_from_file_location(_MODULE, _ROUTERBENCH_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[_MODULE] = module  # a dataclass reads its module from sys.modules too
    try:
        spec.loader.exec_module(module)
    except BaseException:
        del sys.modules[_MODULE]
        raise
    return module


RB = _routerbench()
BARS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)
SEEDS = RB.SEEDS
WORKERS = RB.WORKERS
table = RB.table
SOURCE = {
    "dataset": "https://huggingface.co/datasets/NPULH/LLMRouterBench",
    "file": "bench-release.tar.gz",
    "revision": "b95870f9e60c589e82f7972c91ffa8de9ca89f85",
    "licence": "MIT, as the dataset's LICENSE file states (evidence/llmrouterbench/RESULTS.md)",
    "regenerate": [
        "python evidence/llmrouterbench/convert.py --out llmrouterbench-matrix.jsonl",
        "python evidence/llmrouterbench/rate_limits.py --matrix llmrouterbench-matrix.jsonl "
        "--out evidence/llmrouterbench/rate-limits.json",
    ],
}


def run(outcomes, workers=1) -> dict:
    """RouterBench's ``run`` at ``BARS`` with ``workers``, its ``source`` replaced in place by a copy of
    ``SOURCE`` (v1.857)."""
    result = RB.run(outcomes, bars=BARS, workers=workers)
    result["source"] = copy.deepcopy(SOURCE)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="rate_limits.py", description="LLMRouterBench under a request limit")
    parser.add_argument("--matrix", help="the outcome matrix convert.py writes")
    parser.add_argument("--out", help="results file to write")
    parser.add_argument("--table", help="a results file to print the table of")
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
