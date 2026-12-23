"""examples/generic_domain.py routes a non-LLM job (OCR engines) with both flavors, offline."""
import importlib.util
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "examples" / "generic_domain.py"


def _load():
    spec = importlib.util.spec_from_file_location("generic_domain_example", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_cost_effective_picks_cheapest_that_clears_bar_and_cost_blind_picks_best():
    assert _load().run() == {"cost_effective": "ocr/standard", "cost_blind": "ocr/premium"}
