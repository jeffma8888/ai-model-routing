"""examples/custom_provider.py: a non-chat provider adapter whose cheap route fails the caller's validate and falls back."""
import importlib.util
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "examples" / "custom_provider.py"


def _load():
    spec = importlib.util.spec_from_file_location("custom_provider_example", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_cheap_route_fails_validation_and_the_executor_falls_back_with_both_attempts_logged():
    assert _load().run() == {"model": "geo/precise", "attempts": ["geo/cheap", "geo/precise"],
                             "answer": {"lat": 40.7, "lon": -74.0}}
