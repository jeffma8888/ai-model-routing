"""Leaderboard-derived priors used only to order cold-start candidates."""

from __future__ import annotations

import math
from collections.abc import Mapping
from pathlib import Path
from typing import List, Optional, Union

from .tasks import _json_value, _shown

PathLike = Union[str, Path]


def _check_categories(categories: object) -> None:
    """A ``Priors``' argument (DESIGN 4.4 v1.1125): a mapping of non-empty ``str`` names to mappings whose ``scores``,
    when the category holds that key, map a non-empty ``str`` model ID to an ``int`` or a finite ``float`` that is not
    a ``bool``, each mapping's ``items()`` read once and in order; the first fault a ``ValueError`` naming the category
    and the model, each value shown by ``_shown``. An ``int`` is taken at any size: none is infinite, and
    ``math.isfinite`` would overflow on one too large for a ``float``."""
    if not isinstance(categories, Mapping):
        raise ValueError(f"priors categories must be a mapping, got {type(categories).__name__}")
    for name, data in tuple(categories.items()):
        if not isinstance(name, str) or not name:
            raise ValueError(f"priors category name must be a non-empty str, got {_shown(name)}")
        where = f"priors category {_shown(name)}"
        if not isinstance(data, Mapping):
            raise ValueError(f"{where} must be a mapping, got {type(data).__name__}")
        if "scores" not in data:  # scores no model, as at v1.1124
            continue
        scores = data["scores"]
        if not isinstance(scores, Mapping):
            raise ValueError(f"{where}: scores must be a mapping, got {type(scores).__name__}")
        for model_id, score in tuple(scores.items()):
            if not isinstance(model_id, str) or not model_id:
                raise ValueError(f"{where}: model ID must be a non-empty str, got {_shown(model_id)}")
            if (isinstance(score, bool) or not isinstance(score, (int, float))
                    or (isinstance(score, float) and not math.isfinite(score))):
                raise ValueError(f"{where}: score of {_shown(model_id)} must be a finite number that is not a bool, "
                                 f"got {_shown(score)}")


class Priors:
    """Public leaderboard scores per category.

    Priors never clear a bar; they order candidates when nothing has been
    measured and suggest which models to calibrate first. From DESIGN 4.4
    v1.1125 the categories are checked when a ``Priors`` is built: each a
    mapping, its ``scores`` a mapping of non-empty ``str`` model ID to an
    ``int`` or a finite ``float`` that is not a ``bool``, refused naming the
    category and the model.
    """

    def __init__(self, categories: Mapping[str, Mapping]):  # any mapping (DESIGN 4.4 v1.1125)
        _check_categories(categories)  # DESIGN 4.4 v1.1125, before it is stored
        self.categories = categories

    @classmethod
    def load(cls, path: PathLike) -> "Priors":
        """Load ``{"categories": {name: {"metric", "source", "as_of", "scores"}}}``; from DESIGN 4.4 v1.1125 a
        refusal of the categories' check is raised as ``<path>: <words>``."""
        raw = _json_value(path)
        if not isinstance(raw, dict) or not isinstance(raw.get("categories"), dict):
            raise ValueError(f"{path}: expected an object with a 'categories' object")
        try:
            return cls(raw["categories"])
        except ValueError as exc:  # DESIGN 4.4 v1.1125: the file named, 4.8 v1.709's form
            raise ValueError(f"{path}: {exc}") from None

    def score(self, category: str, model_id: str) -> Optional[float]:
        """Return the model's score in the category, or ``None`` if either is unknown."""
        data = self.categories.get(category)
        if not isinstance(data, Mapping):  # DESIGN 4.4 v1.1125: any mapping the check takes
            return None
        return data.get("scores", {}).get(model_id)

    def ranked(self, category: str) -> List[str]:
        """Return model IDs by descending score, ties by ascending ID."""
        data = self.categories.get(category)
        if not isinstance(data, Mapping):  # DESIGN 4.4 v1.1125: any mapping the check takes
            return []
        scores = data.get("scores", {})
        return sorted(scores, key=lambda model_id: (-scores[model_id], model_id))
