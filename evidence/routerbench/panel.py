"""RouterBench's panel bound as a results file (DESIGN 12.4 v1.914).

Usage:
  python evidence/routerbench/panel.py --matrix routerbench-matrix.jsonl --out panel.json
  python evidence/routerbench/panel.py --table panel.json

``--matrix`` is the outcome matrix that ``evidence/routerbench/convert.py`` writes (DESIGN 12.6). ``run`` calls
``evaluate`` (12.3) as ``COMMAND`` does, at ``BARS`` over ``SEEDS`` seeds with ``panel_oracle_k=K`` (v1.910) and
every other argument at the CLI's default, and keeps its ``config`` and its ``panel_oracle`` rows, one per bar and
flavor, after ``source``; ``--table`` prints each row's block in the layout ``model-routing evaluate`` prints it
(12.4 v1.912), joined by a blank line, so the file prints the 8 blocks that ``COMMAND`` prints and RESULTS.md's
``## Panel bound`` quotes. It reads no registry, as no evidence script reads the bundled one for a price. Writes go to ``<out>.part``, renamed onto ``--out`` once written; a ``ValueError``,
``KeyError`` or ``OSError`` exits 2 with one ``error:`` line. Standard library and the ``model_routing``
package only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from model_routing import evaluate, load_outcomes

BARS = (0.6, 0.7, 0.8, 0.9)
SEEDS = 50
K = 3
COMMAND = ("model-routing evaluate --outcomes routerbench-matrix.jsonl --bar 0.6 0.7 0.8 0.9 --seeds 50 "
           "--panel-oracle-k 3")
SOURCE = {
    "dataset": "https://huggingface.co/datasets/withmartian/routerbench",
    "file": "routerbench_0shot.pkl",
    "revision": "784021482c3f320c6619ed4b3bb3b41a21424fcb",
    "licence": "RouterBench code MIT (https://github.com/withmartian/routerbench); the dataset card states no "
               "data licence",
    "command": COMMAND,
    "regenerate": [
        "python evidence/routerbench/convert.py --out routerbench-matrix.jsonl",
        "python evidence/routerbench/panel.py --matrix routerbench-matrix.jsonl --out evidence/routerbench/panel.json",
    ],
}


def run(outcomes, bars=BARS, seeds=SEEDS, k=K) -> dict:
    """``source``, then ``evaluate(outcomes, bars, seeds=range(seeds), panel_oracle_k=k)``'s ``config`` with
    ``panel_oracle_k`` added last, then its ``panel_oracle`` rows in its order."""
    result = evaluate(outcomes, bars=list(bars), seeds=range(seeds), panel_oracle_k=k)
    return {"source": SOURCE, "config": {**result["config"], "panel_oracle_k": k},
            "panel_oracle": result["panel_oracle"]}


STRATEGIES = ("panel_oracle", "routed", "oracle", "best_on_calibration")


def _fmt(value, places):
    return "-" if value is None else f"{value:.{places}f}"


def _grid(headers, rows) -> str:
    """The CLI's table layout: each column as wide as its widest cell, two spaces apart, a dash row under the header,
    trailing spaces dropped."""
    cells = [headers] + rows
    widths = [max(len(row[i]) for row in cells) for i in range(len(headers))]
    lines = ["  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip() for row in cells]
    lines.insert(1, "  ".join("-" * w for w in widths))
    return "\n".join(lines)


def block(row) -> str:
    """A ``panel_oracle`` row's block as ``model-routing evaluate --panel-oracle-k`` prints it: its heading, the four
    strategies' success to 3 decimals and cost per item to 6, then its cells, members, ``real_panel`` and ``race``."""
    rows = [[s, _fmt(row["success"][s], 3), _fmt(row["cost_per_item_usd"][s], 6)] for s in STRATEGIES]
    members = ", ".join(f"{m} {n}" for m, n in row["members"].items()) or "none"
    return "\n".join([f"bar {row['bar']}, {row['flavor']}, panel oracle k={row['k']}",
                      _grid(["strategy", "success", "cost_per_item_usd"], rows),
                      f"cells: {row['cells']}, pooled over their held-out items, not the table above's means over seeds",
                      f"members: {members}",
                      f"real_panel: {row['real_panel']}, race: {row['race']}"])


def table(result) -> str:
    """Each ``panel_oracle`` row's block, a blank line between two."""
    return "\n\n".join(block(row) for row in result["panel_oracle"])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="panel.py", description="RouterBench's panel bound")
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
