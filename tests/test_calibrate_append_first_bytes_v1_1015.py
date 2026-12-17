"""DESIGN 10 v1.1015 (row CAL9): a `calibrate --outcomes FILE` run not ended writes the bytes v1.1014 wrote.

v1.1015 moves FILE's append before the stats file's save, so the README's `calibrate` of the demo's outcomes file
writes the same stats file and FILE as at v1.1014, pinned here by sha256. Neither file holds a bound, so the pins
hold with `z` moved (4.3 v1.715), and this file runs no process of its own, so the moved-z gate reruns it.
tests/test_calibrate_append_first_v1_1015.py holds the runs ended at the append and at the save.
"""

import contextlib
import hashlib
import io
import json

from model_routing.cli import main

CALIBRATE = ["calibrate", "--results", "demo-run/outcomes.jsonl", "--stats", "demo-run/paired-stats.json",
             "--outcomes", "demo-run/paired.jsonl"]
# the bytes v1.1014 wrote for the README's calibrate run, read before the change
STATS_SHA = "421256c7cf2d4df03a6fcc1b8384e5901c0da200f6ea30176550154a61bbeec0"  # each "\n" as os.linesep (4.3 v1.1000), so POSIX bytes, as CI's Linux runs give
FILE_SHA = "677883df93fea47d5254e7cc8530dbb1ff215116bb317b61ecd4edc81be36b48"
DIGEST = "5490bfdc336c30558f21dfd2e047fc5af923399ed9239f33ac10b9105c6918ec"   # the README's dataset_sha256


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def test_a_run_not_ended_writes_the_stats_file_and_file_v1_1014_wrote(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert run(["demo", "--out", "demo-run"])[0] == 0
    code, out, err = run(CALIBRATE)
    assert (code, err) == (0, "")
    run_dir = tmp_path / "demo-run"
    assert hashlib.sha256((run_dir / "outcomes.jsonl").read_bytes()).hexdigest() == DIGEST
    assert hashlib.sha256((run_dir / "paired-stats.json").read_bytes()).hexdigest() == STATS_SHA
    assert hashlib.sha256((run_dir / "paired.jsonl").read_bytes()).hexdigest() == FILE_SHA
    records = [json.loads(x) for x in (run_dir / "paired.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(records) == 1200 and {r["dataset_sha256"] for r in records} == {DIGEST}
    assert not (run_dir / "paired-stats.json.lock").exists()
