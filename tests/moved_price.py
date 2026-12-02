"""A pytest plugin that moves every price of the packaged registry (row P2c1).

Loaded only by tests/test_price_moved_gate.py, as ``-p moved_price`` in a pytest of its own. It
replaces `Registry.load` with one that, given the packaged model_routing/data/models.json, loads a
copy of it with every price doubled, and loads any other file as it is: each number under a key
that names a price, on a row or one of its tiers, as a price refresh moves them, only every row at
once. A pin that routes the packaged file moves under it; one that routes tests/pinned_models.json
does not.
"""

import json
import shutil
import tempfile
from pathlib import Path

from model_routing import DATA_DIR, Registry

PACKAGED = (DATA_DIR / "models.json").resolve()
FACTOR = 2  # a power of two, so each moved price is exact and so is every ratio between two prices
_LOAD = Registry.__dict__["load"].__func__
_MOVED = {}


def _moved_fields(fields):
    return {key: value * FACTOR if "price" in key and isinstance(value, (int, float))
            and not isinstance(value, bool) else value for key, value in fields.items()}


def moved(data):
    """``data``, a models.json value, with every price of every row and of each of its tiers times ``FACTOR``."""
    rows = []
    for row in data["models"]:
        row = _moved_fields(row)
        if "price_tiers" in row:
            row["price_tiers"] = [_moved_fields(tier) for tier in row["price_tiers"]]
        rows.append(row)
    return dict(data, models=rows)


def load(cls, path):
    """`Registry.load`, the packaged file read as its moved copy."""
    return _LOAD(cls, _MOVED["path"] if Path(path).resolve() == PACKAGED else path)


def pytest_configure(config):
    folder = Path(tempfile.mkdtemp(prefix="moved-price-"))
    _MOVED.update(folder=folder, path=folder / "models.json")
    _MOVED["path"].write_text(json.dumps(moved(json.loads(PACKAGED.read_text(encoding="utf-8")))),
                              encoding="utf-8")
    Registry.load = classmethod(load)


def pytest_unconfigure(config):
    Registry.load = classmethod(_LOAD)
    shutil.rmtree(_MOVED.pop("folder"), ignore_errors=True)
    _MOVED.pop("path")


def pytest_terminal_summary(terminalreporter):
    model = Registry.load(PACKAGED).get("openai/gpt-5.6-sol")
    terminalreporter.write_line(f"moved price: openai/gpt-5.6-sol {model.price_in!r} {model.price_out!r}")
