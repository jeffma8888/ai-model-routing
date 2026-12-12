"""LLMRouterBench's panel bound as a results file, by RouterBench's script (DESIGN 12.4 v1.920).

Usage:
  python evidence/llmrouterbench/panel.py --matrix llmrouterbench-matrix.jsonl --out panel.json
  python evidence/llmrouterbench/panel.py --table panel.json

``--matrix`` is the outcome matrix that ``evidence/llmrouterbench/convert.py`` writes (DESIGN 12.18). The bound is
RouterBench's (``evidence/routerbench/panel.py``, 12.4 v1.914), loaded by file path under the name
``_routerbench_panel`` and never put in ``sys.modules``, since it starts no worker that would look for it there; this
script runs its ``run`` at ``BARS``, the eight bars of ``evidence/llmrouterbench/results.json``, over its ``SEEDS``
with its ``K``, and puts its own ``SOURCE`` in the result's first key. ``--table`` prints that script's table, each
row's block in the layout ``model-routing evaluate --panel-oracle-k`` prints it, so the file prints the 16 blocks
that ``COMMAND`` prints and RESULTS.md's ``## Panel bound`` quotes. That script is not changed, so RouterBench's file
keeps its bytes. Writes go to ``<out>.part``, renamed onto ``--out`` once written; a ``ValueError``, ``KeyError`` or
``OSError`` exits 2 with one ``error:`` line. Standard library and the ``model_routing`` package only.
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import sys
from pathlib import Path

from model_routing import load_outcomes

_ROUTERBENCH_SCRIPT = Path(__file__).resolve().parents[1] / "routerbench" / "panel.py"


def _routerbench():
    """evidence/routerbench/panel.py, loaded by file path under ``_routerbench_panel``."""
    spec = importlib.util.spec_from_file_location("_routerbench_panel", _ROUTERBENCH_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RB = _routerbench()
BARS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)
SEEDS = RB.SEEDS
K = RB.K
table = RB.table
COMMAND = ("model-routing evaluate --outcomes llmrouterbench-matrix.jsonl --bar 0.1 0.2 0.3 0.4 0.5 0.6 0.7 0.8 "
           "--seeds 50 --panel-oracle-k 3")
SOURCE = {
    "dataset": "https://huggingface.co/datasets/NPULH/LLMRouterBench",
    "file": "bench-release.tar.gz",
    "revision": "b95870f9e60c589e82f7972c91ffa8de9ca89f85",
    "licence": "MIT, as the dataset's LICENSE file states (evidence/llmrouterbench/RESULTS.md)",
    "command": COMMAND,
    "regenerate": [
        "python evidence/llmrouterbench/convert.py --out llmrouterbench-matrix.jsonl",
        "python evidence/llmrouterbench/panel.py --matrix llmrouterbench-matrix.jsonl "
        "--out evidence/llmrouterbench/panel.json",
    ],
}


def run(outcomes) -> dict:
    """RouterBench's ``run`` at ``BARS``, ``SEEDS`` and ``K``, its ``source`` replaced in place by a copy of
    ``SOURCE``, so the keys keep their order."""
    result = RB.run(outcomes, bars=BARS, seeds=SEEDS, k=K)
    result["source"] = copy.deepcopy(SOURCE)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="panel.py", description="LLMRouterBench's panel bound")
    parser.add_argument("--matrix", help="the outcome matrix convert.py writes")
    parser.add_argument("--out", help="results file to write")
    parser.add_argument("--table", help="a results file to print the panel blocks of")
    args = parser.parse_args(argv)
    if args.table is not None and (args.matrix is not None or args.out is not None):
        parser.error("--table takes no --matrix or --out")
    if args.table is None and (args.matrix is None or args.out is None):
        parser.error("--matrix and --out are both needed, or --table alone")
    try:
        if args.table is not None:
            print(table(json.loads(Path(args.table).read_text(encoding="utf-8"))))
            return 0
        text = json.dumps(run(load_outcomes(args.matrix)), indent=2) + "\n"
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
