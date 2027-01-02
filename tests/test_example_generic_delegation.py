"""examples/generic_delegation.py decides inline or hand-off for a non-LLM worker pool, offline, in both flavors."""
import importlib.util
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "examples" / "generic_delegation.py"


def _load():
    spec = importlib.util.spec_from_file_location("generic_delegation_example", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_cost_effective_delegates_to_the_cheaper_worker_and_cost_blind_stays_inline_on_the_better_one():
    assert _load().run() == {"cost_effective": ("delegate", "ops/junior"), "cost_blind": ("inline", "ops/senior")}
