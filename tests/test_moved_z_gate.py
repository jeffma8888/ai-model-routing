"""DESIGN 4.3 v1.715 (row CI36): every pin holds with `z` moved.

The guard of tests/test_decision_hash_pins.py reads how a test hashes, not what it hashes, so it
cannot tell which printed output or written file holds a bound (4.3 v1.714). A run with `z` moved
can: each test file that pins a value by a hash, less the evidence and research files, runs again
in a pytest of its own with tests/moved_z.py loaded, and each of its tests must pass there.
"""

import ast
import contextlib
import io
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import moved_z

from model_routing import Stats
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
# pins that read cached third-party data or the committed evidence files, which the `evidence` workflow regenerates
LEFT_OUT = ("test_evidence_", "test_research_")
HASH_CALLS = frozenset({"sha256", "decision_sha256"})
# v1.714's survey (row CI35): the files that hash a command's printed output, then those that hash a file one writes
SURVEY_V1_714 = (
    "test_session_cli.py", "test_select_pair_cli.py", "test_drift_cli.py", "test_policy_cli.py",
    "test_evaluate_pairs.py", "test_evaluate_cascades.py", "test_report_policy.py", "test_report_anomalies.py",
    "test_report_pinned.py", "test_report_delegation.py",
    "test_cache_records.py", "test_below_bar_records.py", "test_cascade_executor.py", "test_demo_delegation.py",
    "test_procedure_executor.py", "test_report_route_entries.py", "test_pricing_basis_records.py",
    "test_procedure_demo.py", "test_self_hosted_demo.py", "test_cascade_types.py", "test_calibrate_outcomes.py",
    "test_pairs_results_cli.py", "test_pair_results.py", "test_workflow_runs.py", "test_policy_records.py")


def hashes(path):
    """Whether the file at ``path`` calls a function named in ``HASH_CALLS``, by its name or as an attribute."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
            if name in HASH_CALLS:
                return True
    return False


def gate_files():
    """The test files the gate reruns with `z` moved, in name order."""
    return [path for path in sorted(TESTS.glob("test_*.py"))
            if not path.name.startswith(LEFT_OUT) and hashes(path)]


def pytest_run(paths, basetemp, moved):
    """A pytest of its own over ``paths``, from the repo root, with tests/moved_z.py loaded when ``moved``."""
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(
        [str(TESTS), str(ROOT)] + ([os.environ["PYTHONPATH"]] if os.environ.get("PYTHONPATH") else [])))
    argv = [sys.executable, "-m", "pytest", "-q", "-rf", "-p", "no:cacheprovider", "-c", str(ROOT / "pyproject.toml"),
            "--rootdir", str(ROOT), "--basetemp", str(basetemp)] + (["-p", "moved_z"] if moved else [])
    return subprocess.run(argv + [str(path) for path in paths], cwd=ROOT, env=env, capture_output=True,
                          text=True, timeout=900)


def select_json(d):
    """`select t --json` on a measured fixture in ``d``: three models at 27 of 30, 37 of 40 and 45 of 50."""
    rows = [("v/a", 0.5, 1.5), ("v/b", 2.0, 6.0), ("v/c", 8.0, 24.0)]
    (d / "models.json").write_text(json.dumps({"models": [
        {"id": m, "family": m[2:], "price_in": i, "price_out": o, "context_window": 100_000} for m, i, o in rows]}),
        encoding="utf-8")
    (d / "tasks.json").write_text(json.dumps({"tasks": [{"name": "t", "bar": 0.7, "min_samples": 30,
                                                          "expected_input_tokens": 1000,
                                                          "expected_output_tokens": 200}]}), encoding="utf-8")
    stats = Stats()
    for (model_id, _, _), (wins, n) in zip(rows, [(27, 30), (37, 40), (45, 50)], strict=True):
        stats.add("t", model_id, wins, n)
    stats.save(d / "stats.json")
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = main(["select", "t", "--registry", str(d / "models.json"), "--tasks", str(d / "tasks.json"),
                     "--stats", str(d / "stats.json"), "--priors", str(d / "none.json"), "--json"],
                    today=date(2026, 11, 28))
    assert code == 0
    return out.getvalue()


def test_the_gate_reruns_every_file_of_v1_714_s_survey_and_leaves_out_only_evidence_and_research():
    names = [path.name for path in gate_files()]
    assert set(SURVEY_V1_714) <= set(names)
    assert "test_moved_z_gate.py" not in names  # it hashes nothing, so it never reruns itself
    left = [path.name for path in sorted(TESTS.glob("test_*.py")) if hashes(path) and path.name not in names]
    assert left and all(name.startswith(LEFT_OUT) for name in left)


def test_every_pin_holds_with_z_moved(tmp_path):
    run = pytest_run(gate_files(), tmp_path / "moved", moved=True)
    tail = "\n".join(run.stdout.splitlines()[-40:]) + run.stderr[-2000:]
    assert run.returncode == 0, tail
    assert " failed" not in run.stdout.splitlines()[-1] and " passed" in tail
    moved, real = moved_z.MovedZ().inv_cdf(0.975), moved_z.NormalDist().inv_cdf(0.975)
    assert moved != real and f"moved z: {moved!r} for {real!r}" in run.stdout  # the plugin was live


def test_the_gate_fails_a_pin_of_select_json_s_exact_bytes_that_passes_unmoved(tmp_path):
    (tmp_path / "pin").mkdir()
    pin = tmp_path / "pin" / "test_exact_select_pin.py"
    pin.write_text("from test_moved_z_gate import select_json\n\n"
                   f"EXPECTED = {select_json(tmp_path)!r}\n\n\n"
                   "def test_select_json_keeps_its_exact_bytes(tmp_path):\n"
                   "    assert select_json(tmp_path) == EXPECTED\n", encoding="utf-8")
    unmoved = pytest_run([pin], tmp_path / "unmoved", moved=False)
    assert unmoved.returncode == 0, unmoved.stdout[-2000:] + unmoved.stderr[-2000:]
    moved = pytest_run([pin], tmp_path / "moved", moved=True)
    assert moved.returncode == 1 and "1 failed" in moved.stdout, moved.stdout[-2000:] + moved.stderr[-2000:]


def test_the_plugin_moves_both_z_sites_by_the_stated_amount():
    assert moved_z.REL == 2e-15
    z = moved_z.NormalDist().inv_cdf(0.975)
    assert moved_z.MovedZ()().inv_cdf(0.975) == z * (1 + 2e-15)
    source = (TESTS / "moved_z.py").read_text(encoding="utf-8")
    assert "stats_module.NormalDist = MovedZ()" in source and "promotion_module.NormalDist = MovedZ()" in source


def test_design_and_the_changelog_state_v1_715():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    four = design[design.index("### 4.3 "):design.index("### 4.4 ")]
    assert four.count("\n  - v1.715 (row CI36): the pins hold with `z` moved, by a gate. ") == 1
    assert "at ca20e73 it is 56 files, the 25 of v1.714's survey among them" in four
    assert len(SURVEY_V1_714) == 25
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert changelog.count("\n- v1.715 (2026-11-28): spec and tests (4.3, row CI36).") == 1
