"""Row P2c1: every pin on the shipped data holds with every packaged price moved.

A pin of decisions on the shipped data shows that a feature left unset keeps every decision's
bytes; it routes on tests/pinned_models.json (tests/pinned_registry.py), so a price refresh of
model_routing/data/models.json moves none of them. Each file below runs again in a pytest of its own
with tests/moved_price.py loaded, which moves every price of the packaged file, each row by its own
power of two so rows move apart, wherever `Registry.load` reads it, the CLI's default registry with
it, and each of its tests must pass there.
"""

import contextlib
import io
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import moved_price
from pinned_registry import PINNED_MODELS

from model_routing import DATA_DIR, Priors, Registry, Router, Stats, load_tasks
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
# the files in which iter 653's probe (the openai/gpt-5.6-sol row at 5 and 30) failed a pin of decisions on the
# shipped data; tests/test_moved_z_gate.py failed there only by rerunning them, so it is not rerun here
PIN_FILES = ("test_briefed_procedure.py", "test_cascade_candidates.py", "test_cascade_types.py",
             "test_drift_cli.py", "test_latency_bar.py", "test_policy.py", "test_policy_cli.py",
             "test_policy_delegation.py", "test_policy_executor.py", "test_procedure_routing.py",
             "test_self_consistency_gate.py")
SHARDS = 2  # pytests at once, the files dealt in turn
# two packaged rows of different factors (rows 0 and 9) whose order by faithfulness_judge's cost the plugin
# reverses: unmoved 0.015 against 0.0195, moved 0.03 against 0.00975
PICK_PAIR = ("anthropic/claude-opus-5.5", "openai/gpt-5.6-sol")


def pytest_run(paths, basetemp, moved):
    """A pytest of its own over ``paths`` from the repo root, with tests/moved_price.py loaded when ``moved``."""
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(
        [str(TESTS), str(ROOT)] + ([os.environ["PYTHONPATH"]] if os.environ.get("PYTHONPATH") else [])))
    env.pop("PYTEST_ADDOPTS", None)
    argv = [sys.executable, "-m", "pytest", "-q", "-rf", "-p", "no:cacheprovider", "-c", str(ROOT / "pyproject.toml"),
            "--rootdir", str(ROOT), "--basetemp", str(basetemp)] + (["-p", "moved_price"] if moved else [])
    return subprocess.Popen(argv + [str(path) for path in paths], cwd=ROOT, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)


def finished(child, timeout=900):
    """``child``'s exit code, stdout and stderr once it ends; one still running after ``timeout`` seconds is killed."""
    try:
        out, err = child.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        child.kill()
        out, err = child.communicate()
        err += f"\ntimed out after {timeout} s, so it was killed\n"  # so a failing assert's tail names the cause
    return child.returncode, out, err


def by_cost(registry):
    """``registry``'s model ids ordered by the list cost of one call of 1,000 input and 200 output tokens."""
    return [model.id for model in sorted(registry.models, key=lambda model: model.cost(1000, 200))]


def pick(registry):
    """The model `select` picks for faithfulness_judge under cost_effective when the two of ``PICK_PAIR`` alone clear it."""
    stats = Stats()
    for model_id in PICK_PAIR:
        stats.add("faithfulness_judge", model_id, 100, 100)
    tasks, priors = load_tasks(DATA_DIR / "example_tasks.json"), Priors.load(DATA_DIR / "priors.json")
    return Router(registry, tasks, stats, priors).select("faithfulness_judge", "cost_effective").primary


def moved_line():
    """The line the plugin prints: the packaged row, read unmoved, times its row's factor."""
    model = Registry.load(moved_price.PACKAGED).get("openai/gpt-5.6-sol")
    by = moved_price.factor_of(model)
    return f"moved price: openai/gpt-5.6-sol {model.price_in * by!r} {model.price_out * by!r}"


def select_output():
    """`select faithfulness_judge` on the CLI's default files: its exit code, stdout and stderr (the cost table)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(["select", "faithfulness_judge"], today=date(2026, 11, 21))
    return f"{code}\n{out.getvalue()}\n{err.getvalue()}"


def test_each_pin_file_is_there_and_names_the_pinned_copy():
    for name in PIN_FILES:
        text = (TESTS / name).read_text(encoding="utf-8")
        assert "Registry.load(PINNED_MODELS)" in text or '"--registry", str(PINNED_MODELS)' in text, name


def test_every_pin_on_the_shipped_data_holds_with_every_packaged_price_moved(tmp_path):
    children = [pytest_run([TESTS / name for name in PIN_FILES[k::SHARDS]], tmp_path / f"shard{k}", moved=True)
                for k in range(SHARDS)]
    for code, out, err in [finished(child) for child in children]:
        tail = "\n".join(out.splitlines()[-40:]) + err[-2000:]
        assert code == 0, tail
        assert " failed" not in out.splitlines()[-1] and " passed" in out.splitlines()[-1], tail
        assert moved_line() in out, tail  # the plugin was live in each


def test_the_gate_fails_a_pin_that_routes_the_packaged_file_and_passes_unmoved(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no stats.json, as in each pin's own run
    (tmp_path / "pin").mkdir()
    pin = tmp_path / "pin" / "test_packaged_pin.py"
    registry = Registry.load(moved_price.PACKAGED)
    assert len({moved_price.factor_of(registry.get(model_id)) for model_id in PICK_PAIR}) == 2
    assert pick(registry) == "anthropic/claude-opus-5.5"  # the cheaper of the two unmoved
    pin.write_text("from model_routing import DATA_DIR, Registry\n"
                   "from test_price_moved_gate import by_cost, pick, select_output\n\n"
                   f"PRICE = {registry.get('openai/gpt-5.6-sol').price_in!r}\n"
                   f"EXPECTED = {select_output()!r}\n"
                   f"ORDER = {by_cost(registry)!r}\n"
                   f"PICK = {pick(registry)!r}\n\n\n"
                   "def test_the_packaged_row_keeps_its_price():\n"
                   "    assert Registry.load(DATA_DIR / 'models.json').get('openai/gpt-5.6-sol').price_in == PRICE\n\n\n"
                   "def test_the_default_select_keeps_its_bytes(tmp_path, monkeypatch):\n"
                   "    monkeypatch.chdir(tmp_path)\n"
                   "    assert select_output() == EXPECTED\n\n\n"
                   "def test_the_packaged_order_by_cost_holds():\n"
                   "    assert by_cost(Registry.load(DATA_DIR / 'models.json')) == ORDER\n\n\n"
                   "def test_the_packaged_pick_holds():\n"
                   "    assert pick(Registry.load(DATA_DIR / 'models.json')) == PICK\n", encoding="utf-8")
    code, out, err = finished(pytest_run([pin], tmp_path / "unmoved", moved=False))
    assert code == 0 and "4 passed" in out, out[-2000:] + err[-2000:]
    code, out, err = finished(pytest_run([pin], tmp_path / "moved", moved=True))
    assert code == 1 and "4 failed" in out and moved_line() in out, out[-2000:] + err[-2000:]


def test_finished_kills_a_child_that_outlives_its_timeout():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
    code, out, err = finished(child, timeout=0.5)
    assert child.poll() is not None and code != 0 and (out, err) == ("", "\ntimed out after 0.5 s, so it was killed\n")
