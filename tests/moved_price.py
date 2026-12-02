"""A pytest plugin that moves every price of the packaged registry (row P2c1).

Loaded only by tests/test_price_moved_gate.py, as ``-p moved_price`` in a pytest of its own. It
replaces `Registry.load` with one that, given the packaged model_routing/data/models.json, loads a
copy of it with every price moved, and loads any other file as it is: each number under a key that
names a price, on a row or one of its tiers, as a price refresh moves them, only every row at once.
Each row's prices take one factor, 2 on the rows at even positions and 1/2 on the others, so the
row's own checks hold, while rows move apart and an order by price can change, as a refresh that
moves one row's prices does (row T73). A pin that routes the packaged file moves under it, one that
records only a pick or an order as well; one that routes tests/pinned_models.json does not.
"""

import json
import shutil
import tempfile
from pathlib import Path

from model_routing import DATA_DIR, Registry

PACKAGED = (DATA_DIR / "models.json").resolve()
FACTORS = (2, 0.5)  # powers of two, so each moved price is exact; row i takes FACTORS[i % 2]
_LOAD = Registry.__dict__["load"].__func__
_MOVED = {}


def factor(index):
    """The factor every price of the row at position ``index`` of a models.json value is moved by."""
    return FACTORS[index % len(FACTORS)]


def _moved_fields(fields, by):
    return {key: value * by if "price" in key and isinstance(value, (int, float))
            and not isinstance(value, bool) else value for key, value in fields.items()}


def moved(data):
    """``data``, a models.json value, with every price of each row and of each of its tiers times the row's ``factor``."""
    rows = []
    for index, row in enumerate(data["models"]):
        row = _moved_fields(row, factor(index))
        if "price_tiers" in row:
            row["price_tiers"] = [_moved_fields(tier, factor(index)) for tier in row["price_tiers"]]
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
