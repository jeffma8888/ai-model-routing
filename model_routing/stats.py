"""Measured quality: Wilson lower bounds, the items a bar needs, and per (task, model) counts,
token totals, cache totals, a pair's side tokens, trial times, label sources and rerun consistency."""

from __future__ import annotations

import errno
import hashlib
import json
import operator
import os
import re
import stat as _stat
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from math import ceil, floor, isfinite, isqrt, sqrt
from pathlib import Path
from statistics import NormalDist
from typing import Dict, Iterable, List, Optional, Sequence, Tuple, Union

from .procedures import is_procedure_id
from .registry import Registry
from .tasks import _MAX_TOKENS, Workflow, _json_value, _spaced_at, is_slice_name, parse_cascade_id

PathLike = Union[str, Path]

_TOKEN_KEYS = ("input_tokens", "output_tokens", "token_trials")
_CACHE_PAIRS = (("cached_input_tokens", "cached_trials"),
                ("cache_write_tokens", "cache_write_trials"))
_SIDE_KEYS = ("root_input_tokens", "root_output_tokens", "leaf_input_tokens", "leaf_output_tokens",
              "side_trials")  # DESIGN 4.3 v1.671, in the order .save writes them
_SIDE_TOTALS = _SIDE_KEYS[:4]  # the four totals, without side_trials
_OUTCOME_KEYS = ("task", "model", "item")  # DESIGN 4.3 v1.602, as the outcome matrix (12.1)
_GRADE_NAMES = ("task", "item", "judge")  # DESIGN 4.3 v1.660
_GRADE_TYPES = (str, bool, int)  # exact types: a float, null or a subclass is no grade
_SHA256_HEX = re.compile(r"[0-9a-f]{64}")  # DESIGN 4.3 v1.990: a results file's sha256, as hexdigest() gives it
_ITEM_KEY_HEX = re.compile(r"[0-9a-f]{16}")  # DESIGN 4.3 v1.1006: a merged item row's key
_HEX = frozenset("0123456789abcdef")
_MAX_TRIALS = isqrt(2**1022 - 2**968 - 1)  # DESIGN 4.3 v1.1158: the largest n whose 4 * n * n a float holds
_RUN_LINE_KEYS = ("workflow", "routes", "correct", "cost_usd")  # DESIGN 4.8 v1.710, a run line's keys
_RUN_LINE_ITEM = "item"  # DESIGN 4.8 v1.743: the one key a run line may carry beside them
_RUN_FILE_KEYS = ("workflow", "routes", "successes", "trials", "cost_usd")  # a saved row's, in order


def _shown(value: object) -> str:
    """``value``'s ``repr``, or ``a value of type <type> whose repr raised`` when that raises, as
    model_routing/executor.py's ``_shown`` gives it (DESIGN 7 v1.937), so a refused key is still named."""
    try:
        return repr(value)
    except Exception:
        return f"a value of type {type(value).__name__} whose repr raised"


def _is_key(value: object) -> bool:
    """A stats key's part, a task or a model id: a non-empty ``str`` whose type is ``str`` itself (DESIGN 4.3
    v1.1095), so no subclass's own ``__ne__`` or ``__hash__`` decides it (review iter-1076 must-fix 1 and 2)."""
    return type(value) is str and value != ""


def _check_key(name: str, value: object) -> None:
    if not _is_key(value):  # DESIGN 4.3 v1.1095
        shown = _shown(value)
        if isinstance(value, str) and type(value) is not str:  # a str subclass, named by its type too
            shown += f" of type {type(value).__name__}"
        raise ValueError(f"{name} must be a non-empty string, got {shown}")


def _check_task_key(value: object, name: str = "task") -> None:
    """A stats key's task part: v1.1095's form, and then no white space at either end (DESIGN 4.3 v1.1132), the
    form of every key a ``Task`` reads, its name or ``<name>@<slice>`` (4.2 v1.1106 and v1.1114); from v1.1133 also no
    white space right before or after an ``@`` (DESIGN 4.3 v1.1133), the form no slice makes. ``name`` leads each
    refusal: ``task`` for ``.add``, ``'task'`` for a results row (DESIGN 4.3 v1.1203)."""
    _check_key(name, value)
    if value != value.strip():  # DESIGN 4.3 v1.1132: a plain str here, so its repr cannot raise
        raise ValueError(f"{name} must have no white space at either end, got {_shown(value)}")
    if _spaced_at(value):  # DESIGN 4.3 v1.1133: no slice makes a key with white space beside its @
        raise ValueError(f"{name} must have no white space beside '@', got {_shown(value)}")


def _check_model_key(value: object, name: str = "model_id") -> None:
    """A stats key's model part: v1.1095's form, and then no white space at either end (DESIGN 4.3 v1.1200), the
    form 4.1 v1.1193 gives a model's ``id``, for a model, cascade or procedure key alike. ``name`` leads each
    refusal: ``model_id`` for ``.add``, ``'model'`` for a results row (DESIGN 4.3 v1.1203)."""
    _check_key(name, value)
    if value != value.strip():  # DESIGN 4.3 v1.1200: a plain str here, so its repr cannot raise
        raise ValueError(f"{name} must have no white space at either end, got {_shown(value)}")


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_counts(successes: int, trials: int) -> None:
    if not (_is_int(successes) and _is_int(trials)):  # DESIGN 4.3 v1.1073: the rule Stats.load applies
        # DESIGN 4.3 v1.1161 (review iter-1158 should-fix 1): shown by _shown, so a count past the digit limit is named
        raise ValueError(f"counts must be ints that are not bools, got successes={_shown(successes)}, "
                         f"trials={_shown(trials)}")
    if successes < 0 or trials < 0 or successes > trials:
        # DESIGN 4.3 v1.1161: shown by _shown, so a count past the interpreter's digit limit is still named
        raise ValueError(f"invalid counts: successes={_shown(successes)}, trials={_shown(trials)}")


def _is_procedure_key(model_id: object) -> bool:
    return isinstance(model_id, str) and model_id.startswith("proc:")


def _is_cascade_key(model_id: object) -> bool:
    """A key holding '>' is a cascade's, unless it is a procedure's (DESIGN 4.3 v1.577)."""
    return isinstance(model_id, str) and ">" in model_id and not _is_procedure_key(model_id)


def _is_cost(value: object) -> bool:
    """A finite number >= 0 that a float can hold, never a bool (DESIGN 4.3 v1.577)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        value = float(value)
    except OverflowError:  # an int too large for a float (review iter-424 should-fix 1)
        return False
    return isfinite(value) and value >= 0


def _check_cost(model_id: object, trials: int, cost_usd: object,
                has_tokens: bool) -> Optional[float]:
    """Validate ``cost_usd`` for this key: required for a procedure key, refused for any other."""
    if not _is_procedure_key(model_id):
        if cost_usd is not None:
            raise ValueError(f"cost_usd is only for a procedure key, got model {_shown(model_id)}")
        return None
    if not is_procedure_id(model_id):
        raise ValueError(f"model {_shown(model_id)} starts with 'proc:' but is no valid procedure id")
    if has_tokens:
        raise ValueError(f"a procedure key holds no token totals: {_shown(model_id)}")
    if not _is_cost(cost_usd):
        raise ValueError(f"cost_usd must be a finite number >= 0 on procedure {_shown(model_id)}, got {_shown(cost_usd)}")
    if trials == 0 and cost_usd != 0:
        raise ValueError(f"cost_usd must be 0 with 0 trials on procedure {_shown(model_id)}, got {_shown(cost_usd)}")
    return float(cost_usd)


def _check_escalated(model_id: object, trials: int, escalated: Optional[int],
                     has_tokens: bool) -> Optional[int]:
    """Validate ``escalated`` for this key: a count for a cascade, ``None`` for a model (DESIGN 7)."""
    if not _is_cascade_key(model_id):
        if escalated is not None:
            raise ValueError(f"escalated is only for a cascade key, got model {_shown(model_id)}")
        return None
    if parse_cascade_id(model_id) is None:
        raise ValueError(f"model {_shown(model_id)} holds '>' but is no valid cascade id")
    if has_tokens:
        raise ValueError(f"a cascade key holds no token totals: {_shown(model_id)}")
    if not _is_int(escalated) or not 0 <= escalated <= trials:
        raise ValueError(f"escalated must be an integer from 0 to trials={_shown(trials)} on cascade "
                         f"{_shown(model_id)}, got {_shown(escalated)}")
    return escalated


def _check_tokens(trials: int, input_tokens: Optional[int], output_tokens: Optional[int],
                  token_trials: Optional[int]) -> int:
    """Validate optional token totals over ``token_trials`` of ``trials``; return that count.

    Returns 0 when no totals are given (DESIGN 4.3).
    """
    if (input_tokens is None) != (output_tokens is None):
        raise ValueError("input_tokens and output_tokens must be given together")
    if input_tokens is None:
        if token_trials is not None:
            raise ValueError("token_trials needs input_tokens and output_tokens")
        return 0
    for name, value in (("input_tokens", input_tokens), ("output_tokens", output_tokens)):
        if not _is_int(value) or value < 0:
            raise ValueError(f"{name} must be an integer >= 0, got {_shown(value)}")
    n = trials if token_trials is None else token_trials
    if not _is_int(n) or not 1 <= n <= trials:
        raise ValueError(f"token_trials must be an integer from 1 to trials={_shown(trials)}, got {_shown(n)}")
    return n


def _check_cache(n: int, input_tokens: Optional[int], cached: Optional[int],
                 cached_trials: Optional[int], write: Optional[int],
                 write_trials: Optional[int]) -> Tuple[int, int, int, int]:
    """Validate the optional cache totals of one ``add``; return them with their trial counts.

    Each count is a total over its own trials, from 1 to this call's ``n`` token trials and
    defaulting to it, and the counts given sum to at most ``input_tokens``, since a call's
    cached reads and cache writes are input tokens of it (DESIGN 4.3 v1.588). Zeros when
    neither count is given.
    """
    out = []
    for name, count, trials_name, trials in (
            ("cached_input_tokens", cached, "cached_trials", cached_trials),
            ("cache_write_tokens", write, "cache_write_trials", write_trials)):
        if count is None:
            if trials is not None:
                raise ValueError(f"{trials_name} needs {name}")
            out += [0, 0]
            continue
        if n == 0:
            raise ValueError(f"{name} needs input_tokens and output_tokens")
        if not _is_int(count) or count < 0:
            raise ValueError(f"{name} must be an integer >= 0, got {_shown(count)}")
        k = n if trials is None else trials
        if not _is_int(k) or not 1 <= k <= n:
            raise ValueError(f"{trials_name} must be an integer from 1 to token_trials={_shown(n)}, got {_shown(k)}")
        out += [count, k]
    if out[0] + out[2] > (input_tokens or 0):
        raise ValueError(f"cached_input_tokens {_shown(out[0])} plus cache_write_tokens {_shown(out[2])} is over "
                         f"input_tokens {_shown(input_tokens)}, which counts every input token")
    return out[0], out[1], out[2], out[3]


def _check_sides(model_id: object, trials: int, totals: Tuple[object, ...],
                 side_trials: object) -> Optional[Tuple[int, int, int, int, int]]:
    """Validate a pair's optional side tokens (DESIGN 4.3 v1.671); return the four totals and
    their side trial count, or ``None`` when none is given.

    The four totals go together, each an integer >= 0, over ``side_trials`` of these trials
    (default all of them); a cascade or procedure key is no pair, so it holds none.
    """
    names = _SIDE_TOTALS
    given = [name for name, value in zip(names, totals) if value is not None]
    if not given:
        if side_trials is not None:
            raise ValueError("side_trials needs " + ", ".join(names))
        return None
    if len(given) != len(names):
        raise ValueError(f"{', '.join(names)} must be given together, got only {', '.join(given)}")
    if _is_cascade_key(model_id) or _is_procedure_key(model_id):
        raise ValueError(f"a cascade or procedure key holds no side tokens, got {_shown(model_id)}")
    for name, value in zip(names, totals):
        if not _is_int(value) or value < 0:
            raise ValueError(f"{name} must be an integer >= 0, got {_shown(value)}")
    k = trials if side_trials is None else side_trials
    if not _is_int(k) or not 1 <= k <= trials:
        raise ValueError(f"side_trials must be an integer from 1 to trials={_shown(trials)}, got {_shown(k)}")
    return (*totals, k)


def _check_latencies(trials: int, latencies_ms: object) -> Optional[Tuple[float, ...]]:
    """Validate ``latencies_ms``: ``None``, or 1 to ``trials`` times, each as ``cost_usd`` is
    checked; return them as floats (DESIGN 4.3 v1.626)."""
    if latencies_ms is None:
        return None
    if not isinstance(latencies_ms, (list, tuple)):
        raise ValueError(f"latencies_ms must be a list or tuple of times, got {_shown(latencies_ms)}")
    if not 1 <= len(latencies_ms) <= trials:
        raise ValueError(f"latencies_ms must hold 1 to trials={_shown(trials)} times, got {len(latencies_ms)}")
    for value in latencies_ms:
        if not _is_cost(value):
            raise ValueError(f"latencies_ms values must be finite numbers >= 0, got {_shown(value)}")
    return tuple(float(value) for value in latencies_ms)


def _check_label_sources(trials: int, label_sources: object) -> Optional[Dict[str, int]]:
    """Validate ``label_sources``: ``None``, or a dict of one or more non-empty sources, each to
    an ``int`` from 1 to ``trials``, summing to at most ``trials`` (DESIGN 4.3 v1.662)."""
    if label_sources is None:
        return None
    if not isinstance(label_sources, dict) or not label_sources:
        raise ValueError(f"label_sources must be a dict of one or more sources to trial counts, "
                         f"got {_shown(label_sources)}")
    for source, count in label_sources.items():
        if not isinstance(source, str) or not source:
            raise ValueError(f"label_sources keys must be non-empty strings, got {_shown(source)}")
        if not _is_int(count) or not 1 <= count <= trials:
            raise ValueError(f"label_sources counts must be integers from 1 to trials={_shown(trials)}, "
                             f"got {_shown(count)} for {_shown(source)}")
    total = sum(label_sources.values())
    if total > trials:
        raise ValueError(f"label_sources counts sum to {_shown(total)}, over trials={_shown(trials)}")
    return dict(label_sources)


def _check_consistency(rerun_items: object, consistent_items: object) -> Optional[Tuple[int, int]]:
    """Validate ``rerun_items`` and ``consistent_items`` (DESIGN 4.3 v1.667): both ``None``, or
    ints that are not bools, ``rerun_items >= 1`` and ``0 <= consistent_items <= rerun_items``."""
    if rerun_items is None and consistent_items is None:
        return None
    if rerun_items is None or consistent_items is None:
        raise ValueError(f"rerun_items and consistent_items go together, got {_shown(rerun_items)} "
                         f"and {_shown(consistent_items)}")
    if not (_is_int(rerun_items) and _is_int(consistent_items)):
        raise ValueError(f"rerun_items and consistent_items must be integers, got {_shown(rerun_items)} "
                         f"and {_shown(consistent_items)}")
    if rerun_items < 1 or not 0 <= consistent_items <= rerun_items:
        raise ValueError(f"rerun_items must be at least 1 and consistent_items from 0 to "
                         f"rerun_items, got {_shown(rerun_items)} and {_shown(consistent_items)}")
    return rerun_items, consistent_items


def _routes_entries(value: list) -> Optional[Tuple[Tuple[str, str], ...]]:
    """A JSON routes array as ``(step, route)`` pairs, ``None`` when an entry is not an object of
    exactly a non-empty ``step`` and ``route`` string (DESIGN 4.8 v1.710)."""
    pairs = []
    for entry in value:
        if (not isinstance(entry, dict) or set(entry) != {"step", "route"}
                or not all(isinstance(entry[key], str) and entry[key] for key in ("step", "route"))):
            return None
        pairs.append((entry["step"], entry["route"]))
    return tuple(pairs)


def _subclass(value: object) -> bool:
    """True for a ``str`` subclass, refused as a stats key part (DESIGN 4.3 v1.1095, 4.8 v1.1102)."""
    return isinstance(value, str) and type(value) is not str


def _check_workflow_routes(workflow_id: object, routes: object) -> Tuple[Tuple[str, str], ...]:
    """A combination's workflow id and ``(step, route)`` pairs, checked (DESIGN 4.8 v1.710).

    A ``str`` subclass as the id, a step or a route is refused, its type named, before any check that
    calls one of its methods, so no ``__eq__``, ``__contains__``, ``__hash__`` or truth of its own decides
    it (DESIGN 4.8 v1.1102, review iter-1076 must-fix 1 and 2). ``routes`` and each pair are read once,
    each into a ``tuple``, and every check and the returned pairs use those tuples, so a container whose
    later read differs is keyed by the values checked (review iter-1084 must-fix 1). From v1.1196 a route with white
    space at either end is refused once v1.710's step-twice check has passed, naming the workflow, the step and the
    route, as no ID has that form (DESIGN 4.8 v1.1196, 4.1 v1.1193).
    """
    if _subclass(workflow_id):  # DESIGN 4.8 v1.1102
        raise ValueError(f"workflow_id must be a non-empty string without '@', got {_shown(workflow_id)} "
                         f"of type {type(workflow_id).__name__}")
    if not isinstance(workflow_id, str) or workflow_id == "" or "@" in workflow_id:
        raise ValueError(f"workflow_id must be a non-empty string without '@', got {_shown(workflow_id)}")
    pairs = None
    if isinstance(routes, (list, tuple)):
        items = tuple(routes)  # DESIGN 4.8 v1.1102: one read of routes, then one of each pair
        if len(items) >= 2 and all(isinstance(pair, (list, tuple)) for pair in items):
            pairs = tuple(tuple(pair) for pair in items)
            if not all(len(pair) == 2 for pair in pairs):
                pairs = None
    if pairs is not None:
        for pair in pairs:  # DESIGN 4.8 v1.1102: each pair in order, its step and then its route
            for part, name in zip(("step", "route"), pair):
                if _subclass(name):
                    raise ValueError(f"{part} must be a non-empty string, got {_shown(name)} "
                                     f"of type {type(name).__name__}")
    if pairs is None or not all(isinstance(name, str) and name for pair in pairs for name in pair):
        raise ValueError(f"routes must be a list or tuple of at least two (step, route) pairs of "
                         f"non-empty strings, got {_shown(routes)}")
    seen = set()
    for step, _ in pairs:
        if step in seen:
            raise ValueError(f"step {_shown(step)} is named twice in the routes of workflow {_shown(workflow_id)}")
        seen.add(step)
    for step, route in pairs:  # DESIGN 4.8 v1.1196: each route in 4.1 v1.1193's form, in the routes' order
        if route != route.strip():
            raise ValueError(f"route {_shown(route)} of step {_shown(step)} in the routes of workflow "
                             f"{_shown(workflow_id)} has white space at either end")
    return pairs


def _grade(row: dict) -> tuple:
    """A rerun row's grade (DESIGN 4.3 v1.667): its ``prediction``, else its ``correct``, with
    its type, so two grades agree only with the same type and value."""
    value = row["prediction"] if "prediction" in row else row["correct"]
    return type(value), value


def _row_correct(row: dict) -> bool:
    """A checked results row's outcome: ``correct``, or ``prediction`` against ``gold``; on a row
    that carries ``label_source`` the two agree only with the same type (DESIGN 4.3 v1.662)."""
    if "correct" in row:
        return row["correct"]
    prediction, gold = row["prediction"], row["gold"]
    if "label_source" in row and type(prediction) is not type(gold):
        return False  # review iter-516 should-fix 1: as two grades agree in consensus_labels
    return prediction == gold


def wilson_lower_bound(successes: int, trials: int, confidence: float = 0.95) -> float:
    """Return the lower end of the two-sided Wilson score interval.

    Returns 0.0 when ``trials`` is 0, and exactly 0.0 when ``successes`` is 0, where the formula is 0 but floating
    point can leave a residue that differs by platform (DESIGN 4.3 v1.568). Raises ``ValueError`` first for a count
    that is no int or is a bool, negative or over ``trials``, or a confidence not finite in (0, 1) (DESIGN 4.3 v1.1073),
    then, at 1 or more successes, for a ``trials`` above ``_MAX_TRIALS``, ``isqrt(2**1022 - 2**968 - 1)``, the largest
    n whose ``4 * n * n`` a float holds, where the formula would raise ``OverflowError`` (DESIGN 4.3 v1.1158).
    """
    _check_counts(successes, trials)
    _check_rate("confidence", confidence, open_ends=True)  # DESIGN 4.3 v1.1073: before the 0-trials return
    if successes and trials > _MAX_TRIALS:  # DESIGN 4.3 v1.1158: a count at which the formula raised
        raise ValueError(f"trials is too large for the bound's floating-point arithmetic, got {_shown(trials)}")
    if trials == 0:
        return 0.0
    z = NormalDist().inv_cdf(1 - (1 - confidence) / 2)  # before the 0-successes return, so inv_cdf's own refusal raises
    if successes == 0:  # the formula's value for z >= 0, with no floating-point residue
        return 0.0
    n = trials
    p = successes / n
    lb = (p + z * z / (2 * n) - z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)
    return max(0.0, lb)


def _check_rate(name: str, value: object, open_ends: bool = False) -> None:
    # DESIGN 4.3 v1.1158: isfinite on a float only, so an int past a float's range is compared exactly, not converted
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or (isinstance(value, float) and not isfinite(value)) \
            or not (0.0 < value < 1.0 if open_ends else 0.0 <= value <= 1.0):
        shown = _shown(value)  # DESIGN 4.3 v1.1158: an int past the repr limit is still named
        raise ValueError(f"{name} must be a finite number in {'(0, 1)' if open_ends else '[0, 1]'}, got {shown}")


def _planned_successes(success: float, items: int) -> int:
    """The successes of ``items`` items at rate ``success``: the floor of the exact decimal (4.3)."""
    return floor(Fraction(repr(float(success))) * items)


_GAP_MIN = Fraction(1, 10**9)  # DESIGN 4.3 v1.1139: a smaller gap gives no start, so the scan runs from max_items


def _scan_start(success: float, bar: float, confidence: float) -> Optional[int]:
    """The count from which every count clears ``bar`` (DESIGN 4.3 v1.1139), or None for a gap below ``10**-9``.

    With ``gap`` the exact decimal of ``success`` less ``bar``, ``d = 9 * gap / 10`` and ``f = bar + gap / 10``: the
    least n with ``d * n - 1 > 0`` and ``(d * n - 1) ** 2 >= z * z * f * (1 - f) * n`` in exact arithmetic, ``z`` the
    float ``wilson_lower_bound`` uses. A float estimate of the root is checked and narrowed by exact bisection.
    """
    gap = Fraction(repr(float(success))) - Fraction(bar)
    if gap < _GAP_MIN:
        return None
    d = gap * 9 / 10
    f = Fraction(bar) + gap / 10
    z = Fraction(NormalDist().inv_cdf(1 - (1 - confidence) / 2))
    q2 = z * z * f * (1 - f)

    def holds(n: int) -> bool:
        a = d * n - 1
        return a > 0 and a * a >= q2 * n

    fq, fd = float(q2), float(d)
    estimate = ((sqrt(fq) + sqrt(fq + 4 * fd)) / (2 * fd)) ** 2  # the root of d*u*u - q*u - 1 in u = sqrt(n), squared
    hi = max(1, ceil(estimate * (1 + 1e-9)) + 1)
    while not holds(hi):
        hi *= 2
    lo = min(hi - 1, max(0, floor(estimate * (1 - 1e-9)) - 1))
    while lo > 0 and holds(lo):
        lo //= 2
    while hi - lo > 1:  # holds(hi), and lo is 0 or fails
        mid = (lo + hi) // 2
        if holds(mid):
            hi = mid
        else:
            lo = mid
    return hi


def items_needed(success: float, bar: float, confidence: float = 0.95,
                 max_items: int = 10_000) -> Optional[int]:
    """Return the labelled items a model at rate ``success`` needs to clear ``bar``, or None.

    The smallest n in 1..max_items from which every count up to ``max_items`` gives a
    Wilson lower bound at or above ``bar``, with the successes at a count rounded down
    (DESIGN 4.3). ``None`` when ``max_items`` items do not clear. Raises ``ValueError``
    for an invalid argument. The scan starts at the smaller of ``max_items`` and
    ``_scan_start``'s count, past which every count clears, and bar 0 and a success
    below the bar are answered at once, so for a gap of at least 10**-9 the time does
    not grow with ``max_items`` (DESIGN 4.3 v1.1139). A ``max_items`` the scan would start
    from above ``_MAX_TRIALS`` with 1 or more planned successes there is refused before any
    bound, the bound there being one ``wilson_lower_bound`` refuses (DESIGN 4.3 v1.1158).
    """
    _check_rate("success", success)
    _check_rate("bar", bar)
    _check_rate("confidence", confidence, open_ends=True)
    if not _is_int(max_items) or max_items < 1:
        raise ValueError(f"max_items must be an integer >= 1, got {_shown(max_items)}")
    if bar == 0:  # DESIGN 4.3 v1.1139: v1.140's two answers, with no bound computed
        return 1
    if success < bar:  # at success == bar a float bound can tie the bar, so the scan runs (review iter-1133)
        return None
    start = _scan_start(success, bar, confidence)
    first = max_items if start is None else min(max_items, start)
    if first > _MAX_TRIALS and _planned_successes(success, first) >= 1:  # DESIGN 4.3 v1.1158: before any bound
        raise ValueError(f"max_items is too large for the bound's floating-point arithmetic, got {_shown(max_items)}")
    needed = None
    for n in range(max_items if start is None else min(max_items, start), 0, -1):
        if wilson_lower_bound(_planned_successes(success, n), n, confidence) < bar:
            break
        needed = n
    return needed


class Stats:
    """In-memory map from ``(task, model_id)`` to ``(successes, trials)``.

    A key may also hold measured token totals: the summed input and output tokens of
    ``token_trials`` of its trials. The router prices a model that has them at its own
    mean tokens per call on the task (DESIGN 4.3, 5.2). A cascade key (its ``id`` holds
    ``>``) holds no token totals but an escalation count, the trials on which its cheap
    model handed the call up (DESIGN 7 v1.532). A procedure key (its ``id`` starts with
    ``proc:``) holds no token totals but the summed cost of its trials (DESIGN 4.3 v1.577).
    Any key may hold the time in milliseconds of each timed trial (DESIGN 4.3 v1.626), how
    many of its trials came from rows naming each label source (DESIGN 4.3 v1.662), how many
    items were graded on two or more reruns and how many of them every rerun graded alike
    (DESIGN 4.3 v1.667), and a pair's side tokens, its root's and its leaf's input and output
    totals over its side trials (DESIGN 4.3 v1.671). Apart from every key, it holds each
    combination of a workflow's step routes with its whole runs' successes, trials and summed
    cost (DESIGN 4.8 v1.710), and the sha256 of each results file ``calibrate`` merged into it
    (DESIGN 4.3 v1.990) with the key of each item row it merged (DESIGN 4.3 v1.1006).
    """

    def __init__(self) -> None:
        self._counts: Dict[Tuple[str, str], Tuple[int, int]] = {}
        self._tokens: Dict[Tuple[str, str], Tuple[int, int, int]] = {}
        self._escalated: Dict[Tuple[str, str], int] = {}
        self._cost: Dict[Tuple[str, str], float] = {}
        self._cache: Dict[Tuple[str, str], Tuple[int, int, int, int]] = {}
        self._latency: Dict[Tuple[str, str], List[float]] = {}
        self._labels: Dict[Tuple[str, str], Dict[str, int]] = {}
        self._consistency: Dict[Tuple[str, str], Tuple[int, int]] = {}
        self._sides: Dict[Tuple[str, str], Tuple[int, int, int, int, int]] = {}
        # DESIGN 4.8 v1.710: (workflow id, (step, route) pairs) -> (successes, trials, summed cost)
        self._workflows: Dict[Tuple[str, Tuple[Tuple[str, str], ...]], Tuple[int, int, float]] = {}
        self._results: List[str] = []  # DESIGN 4.3 v1.990: each merged results file's sha256, in order
        self._items: set = set()  # DESIGN 4.3 v1.1006: each merged item row's key

    def results_sha256(self) -> Tuple[str, ...]:
        """The sha256 of each results file recorded as merged into these stats, in the order recorded
        (DESIGN 4.3 v1.990); ``()`` when none is."""
        return tuple(self._results)

    def record_results(self, sha256: str) -> None:
        """Record that the results file whose sha256 is ``sha256`` is merged into these stats (DESIGN 4.3
        v1.990): 64 lowercase hex digits, as ``hashlib.sha256(...).hexdigest()`` gives them, and not held yet,
        else ``ValueError``."""
        if type(sha256) is not str or _SHA256_HEX.fullmatch(sha256) is None:
            raise ValueError(f"a results sha256 is 64 lowercase hex digits, got {_shown(sha256)}")
        if sha256 in self._results:
            raise ValueError(f"results sha256 {sha256} is recorded already")
        self._results.append(sha256)

    def results_items(self) -> Tuple[str, ...]:
        """The key of each item row recorded as merged into these stats, sorted (DESIGN 4.3 v1.1006); ``()``
        when none is."""
        return tuple(sorted(self._items))

    def record_items(self, keys: Iterable[str]) -> None:
        """Record each key of ``keys`` as an item row merged into these stats (DESIGN 4.3 v1.1006): 16
        lowercase hex digits, not recorded yet and not given twice, else ``ValueError`` and none is recorded."""
        given = set()
        for key in keys:
            if type(key) is not str or _ITEM_KEY_HEX.fullmatch(key) is None:
                raise ValueError(f"a results item key is 16 lowercase hex digits, got {_shown(key)}")
            if key in self._items or key in given:
                raise ValueError(f"results item key {key} is recorded already")
            given.add(key)
        self._items.update(given)

    def get(self, task: str, model_id: str) -> Tuple[int, int]:
        """Return ``(successes, trials)``, or ``(0, 0)`` when nothing is recorded."""
        return self._counts.get((task, model_id), (0, 0))

    def add(self, task: str, model_id: str, successes: int, trials: int, *,
            input_tokens: Optional[int] = None, output_tokens: Optional[int] = None,
            token_trials: Optional[int] = None, escalated: Optional[int] = None,
            cost_usd: Optional[float] = None, cached_input_tokens: Optional[int] = None,
            cached_trials: Optional[int] = None, cache_write_tokens: Optional[int] = None,
            cache_write_trials: Optional[int] = None,
            latencies_ms: Optional[Union[List[float], Tuple[float, ...]]] = None,
            label_sources: Optional[Dict[str, int]] = None,
            rerun_items: Optional[int] = None, consistent_items: Optional[int] = None,
            root_input_tokens: Optional[int] = None, root_output_tokens: Optional[int] = None,
            leaf_input_tokens: Optional[int] = None, leaf_output_tokens: Optional[int] = None,
            side_trials: Optional[int] = None) -> None:
        """Add these counts, and any token totals, to the existing ones for the key.

        ``input_tokens`` and ``output_tokens`` go together and are totals over
        ``token_trials`` of these ``trials`` (default: all of them). ``escalated``, how many
        of these trials escalated, is required for a cascade key and refused for any other;
        ``cost_usd``, these trials' summed cost, likewise for a procedure key (DESIGN 4.3
        v1.577). ``cached_input_tokens`` and ``cache_write_tokens``, the cached reads and the
        cache writes of these calls, each need the token totals and are totals over their own
        trials, ``cached_trials`` and ``cache_write_trials`` of these token trials (DESIGN 4.3
        v1.588). ``latencies_ms`` is 1 to ``trials`` times in milliseconds, one per timed trial,
        on any key (DESIGN 4.3 v1.626). ``label_sources`` maps each label source of these
        trials to its trial count, 1 to ``trials`` each, summing to at most ``trials``, on any
        key (DESIGN 4.3 v1.662). ``rerun_items`` and ``consistent_items`` go together: the items
        graded on two or more reruns and how many of them every rerun graded alike, the key's
        ``rerun_items`` at most its trials once these are added (DESIGN 4.3 v1.667).
        ``root_input_tokens``, ``root_output_tokens``, ``leaf_input_tokens`` and
        ``leaf_output_tokens`` go together: a pair's side totals over ``side_trials`` of these
        trials (default: all of them), on any key but a cascade or procedure one (DESIGN 4.3
        v1.671). ``task`` and ``model_id`` must each be a non-empty str, checked first (DESIGN 4.3
        v1.1095), and a str subclass is refused. From v1.1132 ``task`` must also have no white space at either end
        (DESIGN 4.3 v1.1132), checked before ``model_id``. From v1.1133 ``task`` must also hold no white space right
        before or after an ``@`` (DESIGN 4.3 v1.1133), checked next. Raises ``ValueError`` and adds nothing when any argument
        is invalid. From v1.1161 the key's counts with these added must not hold 1 or more successes with a ``trials``
        above ``_MAX_TRIALS``, the counts ``wilson_lower_bound`` refuses, checked after every other check (DESIGN 4.3
        v1.1161), so every key held is one the bound computes on. From v1.1164 each of ``input_tokens`` and
        ``output_tokens`` must be at most ``2**53`` (``_MAX_TOKENS``) times this call's token trials, so its mean per
        token trial is within v1.1156's ceiling, checked after that (DESIGN 4.3 v1.1164). From v1.1165 each of the
        four side totals must be at most ``2**53`` times this call's side trials, so each side mean is within it too,
        checked after that, in ``_SIDE_TOTALS`` order (DESIGN 4.3 v1.1165).
        From v1.1200 ``model_id`` must also have no white space at either end (DESIGN 4.3 v1.1200), checked right
        after ``task``'s checks.
        """
        _check_task_key(task)
        _check_model_key(model_id)
        _check_counts(successes, trials)
        n = _check_tokens(trials, input_tokens, output_tokens, token_trials)
        e = _check_escalated(model_id, trials, escalated, input_tokens is not None)
        c = _check_cost(model_id, trials, cost_usd, input_tokens is not None)
        cache = _check_cache(n, input_tokens, cached_input_tokens, cached_trials,
                             cache_write_tokens, cache_write_trials)
        times = _check_latencies(trials, latencies_ms)
        sources = _check_label_sources(trials, label_sources)
        side = _check_sides(model_id, trials, (root_input_tokens, root_output_tokens,
                                               leaf_input_tokens, leaf_output_tokens), side_trials)
        key = (task, model_id)
        consistency = _check_consistency(rerun_items, consistent_items)
        if consistency is not None:  # DESIGN 4.3 v1.667: a rerun item is a measured one
            total = self.consistency(task, model_id)[0] + consistency[0]
            held_trials = self.get(task, model_id)[1] + trials
            if total > held_trials:
                raise ValueError(f"rerun_items would be {_shown(total)} on {_shown(model_id)} on {_shown(task)}, over "
                                 f"its trials={_shown(held_trials)}")
        if c is not None and not isfinite(self._cost.get(key, 0.0) + c):  # review iter-424 must-fix 1
            raise ValueError(f"cost_usd {_shown(c)} would take the summed cost of {_shown(model_id)} on "
                             f"{_shown(task)} past the largest float")
        s, t = self.get(task, model_id)
        s, t = s + successes, t + trials
        if s and t > _MAX_TRIALS:  # DESIGN 4.3 v1.1161: wilson_lower_bound's test, on the key's counts with these added
            raise ValueError(f"trials would be {_shown(t)} on {_shown(model_id)} on {_shown(task)} at successes={_shown(s)}, too "
                             "large for the bound's floating-point arithmetic")
        for name, total in ((("input_tokens", input_tokens), ("output_tokens", output_tokens)) if n else ()):
            if operator.index(total) > _MAX_TOKENS * operator.index(n):  # DESIGN 4.3 v1.1164: this call's own totals
                raise ValueError(f"{name} must be at most 2**53 per token trial on {_shown(model_id)} on {_shown(task)}, got "
                                 f"{_shown(total)} over token_trials={_shown(n)}")
        for name, total in (zip(_SIDE_TOTALS, side) if side is not None else ()):
            # DESIGN 4.3 v1.1165: this call's own side totals, over its own side trials
            if operator.index(total) > _MAX_TOKENS * operator.index(side[4]):
                raise ValueError(f"{name} must be at most 2**53 per side trial on {_shown(model_id)} on {_shown(task)}, got "
                                 f"{_shown(total)} over side_trials={_shown(side[4])}")
        self._counts[key] = (s, t)
        if e is not None:
            self._escalated[key] = self._escalated.get(key, 0) + e
        if c is not None:
            self._cost[key] = self._cost.get(key, 0.0) + c
        if n:
            i, o, k = self.tokens(task, model_id)
            self._tokens[key] = (i + input_tokens, o + output_tokens, k + n)
        if any(cache):  # a count given has at least one trial, so only no count is all zeros
            held = self.cache_tokens(task, model_id)
            self._cache[key] = (held[0] + cache[0], held[1] + cache[1],
                                held[2] + cache[2], held[3] + cache[3])
        if times is not None:
            self._latency.setdefault(key, []).extend(times)
        if sources is not None:
            held = self._labels.setdefault(key, {})
            for source, count in sources.items():
                held[source] = held.get(source, 0) + count
        if consistency is not None:
            items, alike = self.consistency(task, model_id)
            self._consistency[key] = (items + consistency[0], alike + consistency[1])
        if side is not None:  # DESIGN 4.3 v1.671
            held = self.side_tokens(task, model_id)
            self._sides[key] = tuple(x + y for x, y in zip(held, side))

    def _add_brief(self, task: str, model_id: str, brief_tokens: int) -> None:
        """Add ``brief_tokens`` per token trial to the input, per side trial to the root input (DESIGN 4.3 v1.1168)."""
        key = (task, model_id)
        for totals in (held for held in (self._tokens, self._sides) if key in held):  # input first, trials last
            totals[key] = (totals[key][0] + brief_tokens * totals[key][-1],) + totals[key][1:]

    def add_workflow_runs(self, workflow_id: str, routes, successes: int, trials: int,
                          cost_usd: float) -> None:
        """Add whole runs of one combination of a workflow's step routes (DESIGN 4.8 v1.710).

        ``routes`` holds at least two ``(step, route)`` pairs, no step twice; the counts are ints
        that are not bools with ``0 <= successes <= trials``; ``cost_usd`` is the runs' summed
        cost, a finite number >= 0 that is not a bool, 0 with 0 trials. ``workflow_id``, each step and
        each route must be a ``str`` whose type is ``str`` itself, so a ``str`` subclass is refused, its
        type named (DESIGN 4.8 v1.1102). Raises ``ValueError`` and adds nothing when any argument is
        invalid. From v1.1162 the combination's runs with these added must not hold 1 or more successes with a
        ``trials`` above ``_MAX_TRIALS``, the counts ``wilson_lower_bound`` refuses, checked after every other check
        (DESIGN 4.3 v1.1162), so every combination held is one the bound computes on. From v1.1196 a route with
        white space at either end is refused, naming the workflow, the step and the route (DESIGN 4.8 v1.1196).
        """
        pairs = _check_workflow_routes(workflow_id, routes)
        if not (_is_int(successes) and _is_int(trials)):
            raise ValueError(f"workflow run counts must be ints that are not bools, got "  # DESIGN 4.3 v1.1161
                             f"successes={_shown(successes)}, trials={_shown(trials)}")
        _check_counts(successes, trials)
        if not _is_cost(cost_usd):
            raise ValueError(f"cost_usd must be a finite number >= 0 that is not a bool, got {_shown(cost_usd)}")
        if trials == 0 and cost_usd != 0:
            raise ValueError(f"cost_usd must be 0 with 0 trials, got {_shown(cost_usd)}")
        key = (workflow_id, pairs)
        held_successes, held_trials, held_cost = self._workflows.get(key, (0, 0, 0.0))
        total = held_cost + float(cost_usd)
        if not isfinite(total):
            raise ValueError(f"cost_usd {_shown(cost_usd)} would take the summed cost of workflow "
                             f"{_shown(workflow_id)} on {_shown(pairs)} past the largest float")
        s, t = held_successes + successes, held_trials + trials
        if s and t > _MAX_TRIALS:  # DESIGN 4.3 v1.1162: wilson_lower_bound's test, on the combination's runs
            raise ValueError(f"trials would be {_shown(t)} on workflow {_shown(workflow_id)} on {_shown(pairs)} at "
                             f"successes={_shown(s)}, too large for the bound's floating-point arithmetic")
        self._workflows[key] = (s, t, total)

    def workflow_runs(self, workflow_id: str) -> Dict[Tuple[Tuple[str, str], ...], Tuple[int, int, float]]:
        """Each combination of the workflow with its successes, trials and summed cost, sorted by
        routes; ``{}`` when it has none (DESIGN 4.8 v1.710)."""
        return {routes: held for (name, routes), held in sorted(self._workflows.items()) if name == workflow_id}

    def workflow_ids(self) -> List[str]:
        """The ids of the workflows that hold a combination, sorted; ``[]`` when none (DESIGN 4.8 v1.723)."""
        return sorted({name for name, _ in self._workflows})

    def consistency(self, task: str, model_id: str) -> Tuple[int, int]:
        """Return ``(rerun_items, consistent_items)``, ``(0, 0)`` when none is recorded
        (DESIGN 4.3 v1.667)."""
        return self._consistency.get((task, model_id), (0, 0))

    def self_consistency(self, task: str, model_id: str) -> Optional[float]:
        """Return the share of the key's rerun items that every rerun graded alike, ``None`` when
        no item was graded on two or more reruns (DESIGN 4.3 v1.667)."""
        items, alike = self.consistency(task, model_id)
        return alike / items if items else None

    def label_sources(self, task: str, model_id: str) -> Dict[str, int]:
        """Return a new dict of the key's label sources and their trial counts, sorted by source
        name, ``{}`` when none is recorded (DESIGN 4.3 v1.662)."""
        return dict(sorted(self._labels.get((task, model_id), {}).items()))

    def tokens(self, task: str, model_id: str) -> Tuple[int, int, int]:
        """Return ``(input_tokens, output_tokens, token_trials)``, ``(0, 0, 0)`` when none."""
        return self._tokens.get((task, model_id), (0, 0, 0))

    def cache_tokens(self, task: str, model_id: str) -> Tuple[int, int, int, int]:
        """Return ``(cached_input_tokens, cached_trials, cache_write_tokens,
        cache_write_trials)``, ``(0, 0, 0, 0)`` when none are recorded (DESIGN 4.3 v1.588)."""
        return self._cache.get((task, model_id), (0, 0, 0, 0))

    def mean_cache_tokens(self, task: str, model_id: str) -> Tuple[Optional[int], Optional[int]]:
        """Return the mean cached reads and cache writes per reporting call, each rounded down.

        Integer arithmetic; ``None`` for a count no trial reported, so it is unknown and never
        0. Rounded down a cached-read mean never over-states the cached share; a write mean
        rounded down moves under one token per call to the input price (DESIGN 4.3 v1.588).
        """
        cached, cached_trials, write, write_trials = self.cache_tokens(task, model_id)
        return (cached // cached_trials if cached_trials else None,
                write // write_trials if write_trials else None)

    def side_tokens(self, task: str, model_id: str) -> Tuple[int, int, int, int, int]:
        """Return ``(root_input_tokens, root_output_tokens, leaf_input_tokens, leaf_output_tokens,
        side_trials)``, all 0 when none are recorded (DESIGN 4.3 v1.671)."""
        return self._sides.get((task, model_id), (0, 0, 0, 0, 0))

    def mean_side_tokens(self, task: str,
                         model_id: str) -> Optional[Tuple[Tuple[int, int], Tuple[int, int]]]:
        """Return the root's and the leaf's mean input and output tokens per side trial, each
        rounded up in integer arithmetic as ``mean_tokens``; ``None`` with no side trial
        (DESIGN 4.3 v1.671)."""
        root_in, root_out, leaf_in, leaf_out, k = self.side_tokens(task, model_id)
        if k == 0:
            return None
        return (-(-root_in // k), -(-root_out // k)), (-(-leaf_in // k), -(-leaf_out // k))

    def latencies(self, task: str, model_id: str) -> Tuple[float, ...]:
        """Return the key's times in milliseconds sorted ascending, ``()`` when none
        (DESIGN 4.3 v1.626)."""
        return tuple(sorted(self._latency.get((task, model_id), ())))

    def p95_latency_ms(self, task: str, model_id: str) -> Optional[float]:
        """Return the 95th percentile of the key's times by ``report``'s nearest-rank rule,
        ``None`` when none is recorded (DESIGN 4.3 v1.626, 8.3)."""
        times = self.latencies(task, model_id)
        if not times:
            return None
        return times[max(0, ceil(0.95 * len(times)) - 1)]

    def escalations(self, task: str, cascade_id: str) -> int:
        """Return how many of a cascade's trials escalated, 0 when nothing is recorded."""
        return self._escalated.get((task, cascade_id), 0)

    def cost(self, task: str, model_id: str) -> float:
        """Return a procedure key's summed cost in USD, 0.0 when none is recorded."""
        return self._cost.get((task, model_id), 0.0)

    def mean_cost(self, task: str, model_id: str) -> Optional[float]:
        """Return a procedure key's cost per trial, the exact quotient rounded once, so a ``trials`` above the
        largest float gives a finite mean (DESIGN 4.3 v1.1171), ``None`` with no trials or no such key."""
        key, trials = (task, model_id), self.get(task, model_id)[1]
        if key not in self._cost or trials == 0:
            return None
        return float(Fraction(self._cost[key]) / trials)

    def mean_tokens(self, task: str, model_id: str) -> Optional[Tuple[int, int]]:
        """Return the mean input and output tokens per recorded call, each rounded up.

        Integer arithmetic, never a float; ``None`` when no token counts are recorded.
        """
        i, o, k = self.tokens(task, model_id)
        if k == 0:
            return None
        return -(-i // k), -(-o // k)

    def merge(self, other: "Stats") -> "Stats":
        """Return a new Stats with the summed counts, token totals, cache totals, escalations,
        costs, label sources, rerun counts, side tokens and workflow runs, and both sides' times and
        recorded results files, this one's first (DESIGN 4.3 v1.990). A results file both sides record
        raises ``ValueError``, since its trials would count twice. From v1.1161 a key whose summed counts ``.add``
        refuses for the bound's ceiling raises its ``ValueError``, naming the key (DESIGN 4.3 v1.1161). From v1.1162 a
        combination whose summed runs ``add_workflow_runs`` refuses for the ceiling raises its ``ValueError``, naming
        the combination (DESIGN 4.3 v1.1162)."""
        both = [digest for digest in other._results if digest in self._results]
        if both:
            raise ValueError(f"results sha256 {both[0]} is recorded in both stats, so merging them would "
                             "count its file's trials twice")
        twice = sorted(self._items & other._items)  # DESIGN 4.3 v1.1006
        if twice:
            raise ValueError(f"results item key {twice[0]} is recorded in both stats, so merging them would "
                             "count its row twice")
        merged = Stats()
        for source in (self, other):
            for key, (s, t) in source._counts.items():
                merged.add(*key, s, t, escalated=source._escalated.get(key),
                           cost_usd=source._cost.get(key))
            for key, (i, o, k) in source._tokens.items():
                a, b, n = merged._tokens.get(key, (0, 0, 0))
                merged._tokens[key] = (a + i, b + o, n + k)
            for key, values in source._cache.items():  # DESIGN 4.3 v1.588
                held = merged._cache.get(key, (0, 0, 0, 0))
                merged._cache[key] = tuple(x + y for x, y in zip(held, values))
            for key, values in source._latency.items():  # DESIGN 4.3 v1.626
                merged._latency.setdefault(key, []).extend(values)
            for key, sources in source._labels.items():  # DESIGN 4.3 v1.662
                held = merged._labels.setdefault(key, {})
                for name, count in sources.items():
                    held[name] = held.get(name, 0) + count
            for key, (items, alike) in source._consistency.items():  # DESIGN 4.3 v1.667
                held_items, held_alike = merged._consistency.get(key, (0, 0))
                merged._consistency[key] = (held_items + items, held_alike + alike)
            for key, values in source._sides.items():  # DESIGN 4.3 v1.671
                held = merged._sides.get(key, (0, 0, 0, 0, 0))
                merged._sides[key] = tuple(x + y for x, y in zip(held, values))
            for (workflow_id, routes), (s, t, c) in source._workflows.items():  # DESIGN 4.8 v1.710
                merged.add_workflow_runs(workflow_id, routes, s, t, c)
        merged._results = self._results + other._results  # DESIGN 4.3 v1.990
        merged._items = self._items | other._items  # DESIGN 4.3 v1.1006
        return merged

    def items(self):
        """Yield ``((task, model_id), (successes, trials))`` sorted by key."""
        return sorted(self._counts.items())

    @classmethod
    def load(cls, path: PathLike) -> "Stats":
        """Load stats from ``{"stats": [{"task", "model", "successes", "trials"}]}``.

        A row may also carry ``input_tokens``, ``output_tokens`` and ``token_trials``,
        all three or none, and then ``cached_input_tokens`` with ``cached_trials``, and
        ``cache_write_tokens`` with ``cache_write_trials``, each pair both keys or neither
        (DESIGN 4.3 v1.588). A cascade row (its ``model`` holds ``>``) carries ``escalated``
        and no token keys, and no other row carries ``escalated``. A procedure row (its
        ``model`` starts with ``proc:``) carries ``cost_usd`` and no token keys; any other
        row's ``cost_usd`` is ignored (DESIGN 4.3 v1.577). Any row may carry ``latencies_ms``,
        a JSON array of 1 to ``trials`` times in milliseconds (DESIGN 4.3 v1.626),
        ``label_sources``, a JSON object of sources to trial counts (DESIGN 4.3 v1.662), and
        ``rerun_items`` with ``consistent_items``, both integers or neither (DESIGN 4.3 v1.667),
        and a pair's ``root_input_tokens``, ``root_output_tokens``, ``leaf_input_tokens``,
        ``leaf_output_tokens`` and ``side_trials``, all five integers or none (DESIGN 4.3 v1.671).
        The object may also hold ``"results_sha256"``, a list of distinct sha256 hex digests, each a
        results file recorded as merged (DESIGN 4.3 v1.990), and ``"results_items"``, a list of distinct
        16-hex-digit keys, each an item row recorded as merged (DESIGN 4.3 v1.1006). From v1.1161 a row ``.add``
        refuses for the bound's ceiling, alone or summed with earlier rows of its key, is refused naming the file
        and the row (DESIGN 4.3 v1.1161). From v1.1162 a ``workflow_runs`` row ``add_workflow_runs`` refuses for the
        ceiling, alone or summed with earlier rows of its combination, is refused the same way (DESIGN 4.3 v1.1162).
        From v1.1164 a row whose token totals, and from v1.1165 one whose side totals, ``.add`` refuses for ``2**53``
        per trial is refused the same way (DESIGN 4.3 v1.1164, DESIGN 4.3 v1.1165). From v1.1169 a row after which its
        key holds an integer past the interpreter's digit limit is refused the same way (DESIGN 4.3 v1.1169), and from
        v1.1170 a ``workflow_runs`` row after which its combination holds one (DESIGN 4.3 v1.1170)."""
        raw = _json_value(path)
        if not isinstance(raw, dict) or not isinstance(raw.get("stats"), list):
            raise ValueError(f"{path}: expected an object with a 'stats' list")
        stats = cls()
        for row in raw["stats"]:
            if not isinstance(row, dict):
                raise ValueError(f"{path}: each stats row must be an object, got {_shown(row)}")
            try:
                task, model_id = row["task"], row["model"]
                successes, trials = row["successes"], row["trials"]
            except KeyError as exc:
                raise ValueError(f"{path}: stats row missing {exc}: {_shown(row)}") from None
            if not (_is_key(task) and _is_key(model_id)):  # DESIGN 4.3 v1.1095
                raise ValueError(f"{path}: task and model must be non-empty strings: {_shown(row)}")
            if task != task.strip():  # DESIGN 4.3 v1.1132
                raise ValueError(f"{path}: task must have no white space at either end: {_shown(row)}")
            if _spaced_at(task):  # DESIGN 4.3 v1.1133
                raise ValueError(f"{path}: task must have no white space beside '@': {_shown(row)}")
            if model_id != model_id.strip():  # DESIGN 4.3 v1.1200
                raise ValueError(f"{path}: model must have no white space at either end: {_shown(row)}")
            if not (_is_int(successes) and _is_int(trials)):
                raise ValueError(f"{path}: successes and trials must be integers: {_shown(row)}")
            present = [k for k in _TOKEN_KEYS if k in row]
            if present and len(present) != len(_TOKEN_KEYS):
                raise ValueError(f"{path}: a stats row carries all of {', '.join(_TOKEN_KEYS)} "
                                 f"or none: {_shown(row)}")
            if present and not all(_is_int(row[k]) for k in _TOKEN_KEYS):
                raise ValueError(f"{path}: token keys must be integers: {_shown(row)}")
            tokens = {k: row[k] for k in present}
            for count_key, trials_key in _CACHE_PAIRS:  # DESIGN 4.3 v1.588
                if count_key not in row and trials_key not in row:
                    continue
                if count_key not in row or trials_key not in row:
                    raise ValueError(f"{path}: a stats row carries {count_key} and {trials_key} "
                                     f"together or neither: {_shown(row)}")
                if not present:
                    raise ValueError(f"{path}: {count_key} needs {', '.join(_TOKEN_KEYS)}: {_shown(row)}")
                if not (_is_int(row[count_key]) and _is_int(row[trials_key])):  # review iter-436 must-fix 1
                    raise ValueError(f"{path}: {count_key} and {trials_key} must be integers: {_shown(row)}")
                tokens[count_key] = row[count_key]
                tokens[trials_key] = row[trials_key]
            if "escalated" in row:
                if not _is_cascade_key(model_id):
                    raise ValueError(f"{path}: only a cascade row carries escalated: {_shown(row)}")
                tokens["escalated"] = row["escalated"]
            if _is_procedure_key(model_id):
                if "cost_usd" not in row:
                    raise ValueError(f"{path}: a procedure row needs cost_usd: {_shown(row)}")
                tokens["cost_usd"] = row["cost_usd"]
            if "latencies_ms" in row:  # DESIGN 4.3 v1.626: null is no array, never no time
                if not isinstance(row["latencies_ms"], list):
                    raise ValueError(f"{path}: latencies_ms must be a JSON array of times: {_shown(row)}")
                tokens["latencies_ms"] = row["latencies_ms"]
            if "label_sources" in row:  # DESIGN 4.3 v1.662: null is no object, never no source
                if row["label_sources"] is None:
                    raise ValueError(f"{path}: label_sources must be a JSON object of sources to "
                                     f"trial counts: {_shown(row)}")
                tokens["label_sources"] = row["label_sources"]
            if "rerun_items" in row or "consistent_items" in row:  # DESIGN 4.3 v1.667
                if "rerun_items" not in row or "consistent_items" not in row:
                    raise ValueError(f"{path}: a stats row carries rerun_items and consistent_items "
                                     f"together or neither: {_shown(row)}")
                if not (_is_int(row["rerun_items"]) and _is_int(row["consistent_items"])):
                    raise ValueError(f"{path}: rerun_items and consistent_items must be integers: {_shown(row)}")
                tokens["rerun_items"] = row["rerun_items"]
                tokens["consistent_items"] = row["consistent_items"]
            sides = [k for k in _SIDE_KEYS if k in row]  # DESIGN 4.3 v1.671
            if sides and len(sides) != len(_SIDE_KEYS):
                raise ValueError(f"{path}: a stats row carries all of {', '.join(_SIDE_KEYS)} "
                                 f"or none: {_shown(row)}")
            if sides and not all(_is_int(row[k]) for k in _SIDE_KEYS):
                raise ValueError(f"{path}: side token keys must be integers: {_shown(row)}")
            tokens.update({k: row[k] for k in sides})
            try:
                stats.add(task, model_id, successes, trials, **tokens)
                _unsaved({"stats": [stats._row(task, model_id)]}, (), "load")  # DESIGN 4.3 v1.1169 (row PRTDIG1)
            except ValueError as exc:
                raise ValueError(f"{path}: {exc}: {_shown(row)}") from None
        if "workflow_runs" in raw:  # DESIGN 4.8 v1.710
            runs = raw["workflow_runs"]
            if not isinstance(runs, list):
                raise ValueError(f"{path}: 'workflow_runs' must be a list, got {_shown(runs)}")
            for row in runs:
                if not isinstance(row, dict):
                    raise ValueError(f"{path}: each workflow_runs row must be an object, got {_shown(row)}")
                missing = [key for key in _RUN_FILE_KEYS if key not in row]
                other = sorted(set(row) - set(_RUN_FILE_KEYS))
                if missing or other:
                    raise ValueError(f"{path}: a workflow_runs row holds exactly {', '.join(_RUN_FILE_KEYS)}; "
                                     f"missing {missing}, other {other}: {_shown(row)}")
                pairs = _routes_entries(row["routes"]) if isinstance(row["routes"], list) else None
                if pairs is None:
                    raise ValueError(f"{path}: routes must be a JSON array, each routes entry an object of "
                                     f"exactly a non-empty 'step' and 'route' string: {_shown(row)}")
                key = (row["workflow"], pairs)  # DESIGN 4.3 v1.1170 (row WFOVF1): v1.1169's check on its combination
                try:
                    stats.add_workflow_runs(*key, row["successes"], row["trials"], row["cost_usd"])
                    _unsaved({"stats": [], "workflow_runs": [{"trials": stats._workflows[key][1]}]}, [key], "load")
                except ValueError as exc:
                    raise ValueError(f"{path}: {exc}: {_shown(row)}") from None
        if "results_sha256" in raw:  # DESIGN 4.3 v1.990
            held = raw["results_sha256"]
            if not isinstance(held, list):
                raise ValueError(f"{path}: 'results_sha256' must be a list, got {_shown(held)}")
            for digest in held:
                try:
                    stats.record_results(digest)
                except ValueError as exc:
                    raise ValueError(f"{path}: {exc}") from None
        if "results_items" in raw:  # DESIGN 4.3 v1.1006
            keys = raw["results_items"]
            if not isinstance(keys, list):
                raise ValueError(f"{path}: 'results_items' must be a list, got {_shown(keys)}")
            try:
                stats.record_items(keys)
            except ValueError as exc:
                raise ValueError(f"{path}: {exc}") from None
        return stats

    def _row(self, task: str, model_id: str) -> dict:
        """The row ``.save`` writes for a held key, in its order, which ``.load`` checks too (DESIGN 4.3 v1.1169)."""
        s, t = self._counts[task, model_id]
        row = {"task": task, "model": model_id, "successes": s, "trials": t}
        if (task, model_id) in self._cost:  # a procedure key, even at 0 (DESIGN 4.3 v1.577)
            row["cost_usd"] = self._cost[(task, model_id)]
        if (task, model_id) in self._escalated:  # .add sets it for every cascade key, even at 0
            row["escalated"] = self._escalated[(task, model_id)]
        i, o, k = self.tokens(task, model_id)
        if k:
            row.update(input_tokens=i, output_tokens=o, token_trials=k)
        cached, cached_trials, write, write_trials = self.cache_tokens(task, model_id)
        if cached_trials:  # DESIGN 4.3 v1.588, after the token keys
            row.update(cached_input_tokens=cached, cached_trials=cached_trials)
        if write_trials:
            row.update(cache_write_tokens=write, cache_write_trials=write_trials)
        side = self.side_tokens(task, model_id)
        if side[4]:  # DESIGN 4.3 v1.671, after the cache keys and before the sources
            row.update(zip(_SIDE_KEYS, side))
        sources = self.label_sources(task, model_id)
        if sources:  # DESIGN 4.3 v1.662, before the times
            row["label_sources"] = sources
        items, alike = self.consistency(task, model_id)
        if items:  # DESIGN 4.3 v1.667, after the sources and before the times
            row.update(rerun_items=items, consistent_items=alike)
        times = self.latencies(task, model_id)
        if times:  # DESIGN 4.3 v1.626, the row's last key
            row["latencies_ms"] = list(times)
        return row

    def save(self, path: PathLike) -> None:
        """Write stats as JSON with rows sorted by (task, model).

        A key holding times gets ``latencies_ms``, sorted, as its row's last key (DESIGN 4.3
        v1.626); a key holding label sources gets ``label_sources``, sorted by source name, before
        it (DESIGN 4.3 v1.662), and a key holding rerun items gets ``rerun_items`` and
        ``consistent_items`` between the two (DESIGN 4.3 v1.667); a key holding side tokens gets
        its five side keys after any cache keys and before the sources (DESIGN 4.3 v1.671); a key
        without one gets no such key. A ``"workflow_runs"`` list follows ``"stats"`` only when a
        combination is held (DESIGN 4.8 v1.710), and a ``"results_sha256"`` list, in the order recorded,
        comes last only when a results file is recorded (DESIGN 4.3 v1.990), after a sorted ``"results_items"``
        list written only when an item row is recorded (DESIGN 4.3 v1.1006). The file is written whole or
        not at all, by a new file renamed over it (DESIGN 4.3 v1.1000, ``_save_whole``). From v1.1163 an integer of
        more digits than the interpreter's limit for integer string conversion, whose ``repr`` raises ``ValueError``,
        raises ``ValueError`` naming the key or the combination that holds it and which count it is, by ``_unsaved``,
        before any file is made (DESIGN 4.3 v1.1163).
        """
        out = {"stats": [self._row(task, model_id) for task, model_id in sorted(self._counts)]}
        if self._workflows:  # DESIGN 4.8 v1.710: absent without one, so v1.709's bytes
            out["workflow_runs"] = [
                {"workflow": workflow_id, "routes": [{"step": step, "route": route} for step, route in routes],
                 "successes": s, "trials": t, "cost_usd": c}
                for (workflow_id, routes), (s, t, c) in sorted(self._workflows.items())]
        if self._items:  # DESIGN 4.3 v1.1006: absent without one, so v1.1005's bytes
            out["results_items"] = sorted(self._items)
        if self._results:  # DESIGN 4.3 v1.990: absent without one, so v1.989's bytes
            out["results_sha256"] = list(self._results)
        try:
            text = json.dumps(out, indent=2) + "\n"
        except ValueError:  # DESIGN 4.3 v1.1163 (row STCNT3): an integer past the interpreter's digit limit, named
            _unsaved(out, sorted(self._workflows), "save")
            raise
        _save_whole(path, text)


def _unsaved(out: dict, combinations: list, verb: str) -> None:
    """DESIGN 4.3 v1.1163 (row STCNT3): raise ``ValueError`` when ``out``, an object ``Stats.save`` would write, holds
    an integer whose ``repr`` raises ``ValueError``, as one of more digits than the interpreter's limit does, naming
    the first such integer in the order the file would hold it, ``cannot <verb> <field> on '<model>' on '<task>': <the
    error>`` for a ``stats`` row and ``cannot <verb> <field> on workflow '<workflow>' on <routes>: <the error>`` for a
    ``workflow_runs`` row, ``<the error>`` the interpreter's words; ``verb`` is ``save``, or ``load`` for
    ``Stats.load``'s check of a row (DESIGN 4.3 v1.1169, v1.1170). ``combinations`` holds each ``workflow_runs`` row's
    ``(workflow, routes)`` key, in the rows' order. A row's object and array values are skipped: a ``label_sources``
    count is at most the row's ``trials``, which comes first, and ``latencies_ms`` holds floats."""
    places = [(f"on {_shown(row['model'])} on {_shown(row['task'])}", row) for row in out["stats"]]
    places += [(f"on workflow {_shown(workflow_id)} on {_shown(routes)}", row)
               for (workflow_id, routes), row in zip(combinations, out.get("workflow_runs", ()))]
    for where, row in places:
        for field, value in row.items():
            if isinstance(value, int):
                try:
                    repr(value)
                except ValueError as exc:
                    raise ValueError(f"cannot {verb} {field} {where}: {exc}") from None


def _temp_tie(name: str) -> str:
    """T of a stats file named ``name``, the last part of its path: the first 16 of the 64 hex digits of the sha256
    of ``os.fsencode(name)`` (DESIGN 4.3 v1.1031, row STATS2). ``_save_whole`` puts it in its new file's name, and
    a ``calibrate`` run that holds the stats file's lock removes the files of that name a killed save left."""
    return hashlib.sha256(os.fsencode(name)).hexdigest()[:16]


def _save_whole(path: PathLike, text: str) -> None:
    """Write ``text`` to the stats file at ``path`` whole or not at all (DESIGN 4.3 v1.1000, row STATS1).

    v1.999's bytes (each line feed as ``os.linesep``, in UTF-8) go to a new file, ``.stats-<T>-<16 hex digits>.tmp``
    from v1.1031 (row STATS2), T ``_temp_tie`` of the found path's name, where v1.1000 to v1.1030 named it
    ``.stats-<16 hex digits>.tmp``, in the folder of the path ``_link_end`` finds, which is ``fsync``ed, closed and
    ``os.replace``d over that path. Any exception before the replace ends closes and removes the new file, and an
    ``OSError`` is raised again naming only ``path`` as given; the descriptor and the replace are each recorded inside
    the C call that makes them, a ``list.extend`` over ``map``, so a stop at any instant once the file is made finds it
    and one before finds none (DESIGN 4.3 v1.1004, row STATS1b). A path that exists and is no regular file (a folder, a
    device, a pipe) is written by v1.999's ``write_text``; an existing regular file is first opened for writing, nothing
    written, so one the user may not write is refused as at v1.999 and never replaced.
    """
    given = os.fspath(path)
    try:
        held = os.stat(given)  # follows a link, as v1.999's open did
    except FileNotFoundError:
        held = None  # a missing path, or a dangling link: a new file
    if held is not None and not _stat.S_ISREG(held.st_mode):  # none of them can be replaced whole
        Path(given).write_text(text, encoding="utf-8")
        return
    if held is not None:
        os.close(os.open(given, os.O_WRONLY))  # v1.999's PermissionError for a file the user may not write
    data = text.replace("\n", os.linesep).encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    made, moved, handed = [], [], False  # 4.3 v1.1004: each list.extend below appends what its call returns inside
    # that one C call, where Python runs no signal handler, so no stop falls between a call and its record
    try:
        target = _link_end(given)
        # should-fix 1: 44 bytes whatever the target's name; v1.1031 (row STATS2): T ties the file to its stats file
        new = os.path.join(os.path.dirname(target),
                           f".stats-{_temp_tie(os.path.basename(target))}-{os.urandom(8).hex()}.tmp")
        made.extend(map(os.open, (new,), (flags,), (0o666,)))  # the descriptor, from the instant the file is made
        fd = made[0]
        view = memoryview(data)
        while view:
            view = view[os.write(fd, view):]
        if held is not None:  # after the write, which may clear the set-ID bits (should-fix 2)
            os.chmod(new, _stat.S_IMODE(held.st_mode))
        os.fsync(fd)
        handed = True  # from here the descriptor is os.close's, so a stop never closes it twice
        os.close(fd)
        moved.extend(map(os.replace, (new,), (target,)))  # [None] from the instant the new file is the target
    except BaseException as exc:
        if made and not handed:
            try:
                os.close(made[0])
            except OSError:
                pass
        if made and not moved:
            try:
                os.unlink(new)
            except OSError:  # the new file is left and the first error raised (should-fix 3)
                pass
        if isinstance(exc, OSError) and exc.errno is not None:
            raise OSError(exc.errno, exc.strerror, given) from exc
        raise


def _link_end(path: str) -> str:
    """``path`` with each symbolic link at its end replaced by ``os.readlink``'s target joined to the link's
    folder, never normalized, so the system walks every folder as an open of ``path`` would, a ``..`` after a
    missing folder too (DESIGN 4.3 v1.1000, review iter-952 must-fix 1); a missing path is returned as it is."""
    for _ in range(40):
        try:
            if not _stat.S_ISLNK(os.lstat(path).st_mode):
                return path
        except FileNotFoundError:
            return path
        path = os.path.join(os.path.dirname(path), os.readlink(path))
    raise OSError(errno.ELOOP, os.strerror(errno.ELOOP), path)


def _add_run_line(stats: Stats, row: dict, workflows: Optional[Mapping]) -> None:
    """Check one run line of a workflow and add its run to its combination (DESIGN 4.8 v1.710)."""
    if workflows is None:
        raise ValueError(f"a workflow run line needs workflows=, the workflows its steps are checked "
                         f"against: {_shown(row)}")
    missing = [key for key in _RUN_LINE_KEYS if key not in row]
    if missing:
        raise ValueError(f"a run line needs {', '.join(_RUN_LINE_KEYS)}; missing {missing}: {_shown(row)}")
    other = sorted(set(row) - set(_RUN_LINE_KEYS) - {_RUN_LINE_ITEM})
    if other:
        raise ValueError(f"a run line carries only {', '.join(_RUN_LINE_KEYS)}; also got {other}: {_shown(row)}")
    workflow = workflows.get(row["workflow"]) if isinstance(row["workflow"], str) else None
    if workflow is None:
        raise ValueError(f"run line names workflow {_shown(row['workflow'])}, not one of the workflows: {_shown(row)}")
    if not isinstance(row["routes"], list):
        raise ValueError(f"a run line's routes must be a JSON array, got {_shown(row['routes'])}: {_shown(row)}")
    pairs = _routes_entries(row["routes"])
    if pairs is None:
        raise ValueError(f"each routes entry must be an object of exactly a non-empty 'step' and 'route' "
                         f"string: {_shown(row)}")
    seen = []
    for step, _ in pairs:
        if step not in workflow.steps:
            raise ValueError(f"step {_shown(step)} is outside workflow {_shown(workflow.id)}: {_shown(row)}")
        if step in seen:
            raise ValueError(f"step {_shown(step)} is named twice: {_shown(row)}")
        seen.append(step)
    absent = [step for step in workflow.steps if step not in seen]
    if absent:
        raise ValueError(f"missing steps {absent} of workflow {_shown(workflow.id)}: {_shown(row)}")
    if tuple(seen) != workflow.steps:
        raise ValueError(f"steps out of the workflow's order {list(workflow.steps)}: {_shown(row)}")
    if type(row["correct"]) is not bool:
        raise ValueError(f"a run line's 'correct' must be true or false, got {_shown(row['correct'])}: {_shown(row)}")
    if not _is_cost(row["cost_usd"]):
        raise ValueError(f"a run line's 'cost_usd' must be a finite number >= 0, got "
                         f"{_shown(row['cost_usd'])}: {_shown(row)}")
    if _RUN_LINE_ITEM in row and (not isinstance(row[_RUN_LINE_ITEM], str) or not row[_RUN_LINE_ITEM]):
        raise ValueError(f"a run line's 'item' must be a non-empty string, got {_shown(row[_RUN_LINE_ITEM])}: "
                         f"{_shown(row)}")  # DESIGN 4.8 v1.743: it counts nothing, so a run counts as without it
    try:
        stats.add_workflow_runs(workflow.id, pairs, 1 if row["correct"] else 0, 1, row["cost_usd"])
    except ValueError as exc:  # review iter-573 should-fix 2: a summed cost past the largest float
        raise ValueError(f"{exc}: {_shown(row)}") from None


def _item_key(row) -> Optional[str]:
    """The key ``calibrate`` records for a result row it merged (DESIGN 4.3 v1.1006, v1.1011): for a row with no
    ``workflow`` whose ``item`` is any JSON value but ``None`` and ``""``, the first 16 hex digits of the sha256 of
    ``json.dumps([task, model, item, rerun], sort_keys=True)`` in ASCII, task and model as the row holds them and
    ``rerun`` 0 when the row has none; else None.

    From v1.1011 an ``item`` that is no string has a key too, named by its JSON text, an object's members in
    sorted order (row CAL8a); ``None`` and ``""`` are how a writer says a row has no item, so they have none, as
    a run line has none. Every key v1.1006 gave is unchanged: its item is a string and ``calibrate`` stops at a
    row whose task or model is an array or an object before any key is taken, so ``sort_keys`` moves no bytes
    of it."""
    if not isinstance(row, dict) or "workflow" in row:
        return None
    item = row.get("item")
    if item is None or item == "":   # DESIGN 4.3 v1.1011: the two ways a writer says a row has no item
        return None
    text = json.dumps([row["task"], row["model"], item, row.get("rerun", 0)],   # review iter-961 nit 1: 7 is not "7"
                      sort_keys=True)   # DESIGN 4.3 v1.1011: one key for an object written in either member order
    return hashlib.sha256(text.encode("ascii")).hexdigest()[:16]


def _over_ceiling(row: dict) -> ValueError:
    """The refusal of a results row whose token count is above ``2**53`` (DESIGN 4.3 v1.1164), v1.1160's words for an
    outcome row."""
    return ValueError(f"token counts must be integers from 0 to 2**53: {_shown(row)}")


def _side_over_ceiling(row: dict) -> ValueError:
    """The refusal of a results row whose side token count is above ``2**53`` (DESIGN 4.3 v1.1165), v1.672's words
    for a side count below 0 with the ceiling added."""
    return ValueError(f"side token counts must be integers from 0 to 2**53: {_shown(row)}")


def calibrate_from_results(rows: Iterable[dict], *, workflows: Optional[Mapping[str, Workflow]] = None) -> Stats:
    """Count one trial per row, but none for a row whose ``rerun`` is above 0 (DESIGN 4.3 v1.667);
    a row is correct by ``correct`` or ``prediction`` against ``gold``.

    ``correct`` must be a real boolean. A row may carry ``input_tokens`` and
    ``output_tokens``, both or neither, and then adds one token trial with those counts, and
    beside them ``cached_input_tokens`` and ``cache_write_tokens``, either or both, that call's
    own cache counts (DESIGN 4.3 v1.588). A row may carry ``root_input_tokens``,
    ``root_output_tokens``, ``leaf_input_tokens`` and ``leaf_output_tokens``, all four or none,
    each an int that is not a bool, at least 0, its trial's side tokens inside a pair, and then adds
    one side trial with them; a cascade or procedure row carries none (DESIGN 4.3 v1.672).
    A row with a ``slice`` adds its trial under ``<task>`` and ``<task>@<slice>``
    (DESIGN 4.3 v1.511). A cascade row (its ``model`` holds ``>``) carries a boolean
    ``escalated`` and no token counts, and no other row carries ``escalated`` (DESIGN 7). A
    procedure row carries ``cost_usd``, its trial's cost, and no token counts; any other row's
    ``cost_usd`` is ignored (DESIGN 4.3 v1.577). Any row may carry ``latency_ms``, its trial's
    time in milliseconds (DESIGN 4.3 v1.626). Any row may carry ``label_source``, a non-empty
    string, and adds one trial of that source; on such a row ``prediction`` and ``gold`` agree
    only when they have the same type and are equal (DESIGN 4.3 v1.662). Any row may carry
    ``rerun``, an int that is not a bool, at least 0, with ``item``, a non-empty string: the
    rerun 0 row is the item's trial, a later rerun is checked and adds only its grade, and each
    key counts its items graded on two or more reruns and those graded alike (DESIGN 4.3 v1.667).
    A row that carries ``workflow`` is a run line, one whole run of a workflow in ``workflows`` (a
    mapping of id to ``Workflow``): its ``routes``, ``correct`` and ``cost_usd`` count under its
    combination of step routes, never as a trial (DESIGN 4.8 v1.710); it may carry ``item``, a non-empty
    string that counts nothing, for ``pair_workflow_outcomes`` (DESIGN 4.8 v1.743).
    Every row is validated before the returned Stats exists, so a bad row anywhere
    raises ``ValueError``. From v1.1164 a row's ``input_tokens`` and ``output_tokens`` are each at most ``2**53``,
    one token trial's counts within v1.1156's ceiling, checked right before its trial is added (DESIGN 4.3 v1.1164).
    From v1.1165 a row's four side totals are each at most ``2**53``, one side trial's counts within that ceiling,
    checked right after it (DESIGN 4.3 v1.1165). From v1.1203 a row's ``task`` and then its ``model`` are checked
    in ``.add``'s form once both are read, before any later check, each refusal naming the row (DESIGN 4.3 v1.1203).
    """
    if workflows is not None and (not isinstance(workflows, Mapping) or not all(
            isinstance(workflow, Workflow) and workflow.id == name for name, workflow in workflows.items())):
        raise ValueError(f"workflows must be None or a mapping of workflow id to Workflow, each under its "
                         f"own id, got {_shown(workflows)}")
    stats = Stats()
    reruns: Dict[Tuple[str, str, str], Dict[int, tuple]] = {}  # DESIGN 4.3 v1.667
    with_prediction: Dict[Tuple[str, str, str], bool] = {}
    plain_items = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError(f"result row must be an object, got {_shown(row)}")
        if "workflow" in row:  # DESIGN 4.8 v1.710: a run line, never a trial
            _add_run_line(stats, row, workflows)
            continue
        if "rerun" in row:  # DESIGN 4.3 v1.667
            if not _is_int(row["rerun"]) or row["rerun"] < 0:
                raise ValueError(f"'rerun' must be an integer >= 0, got {_shown(row['rerun'])}: {_shown(row)}")
            if not isinstance(row.get("item"), str) or not row["item"]:
                raise ValueError(f"a row with 'rerun' needs a non-empty string 'item': {_shown(row)}")
        if "label_source" in row:  # DESIGN 4.3 v1.662
            source = row["label_source"]
            if not isinstance(source, str) or not source:
                raise ValueError(f"'label_source' must be a non-empty string, got {_shown(source)}: {_shown(row)}")
        if "correct" in row:
            if type(row["correct"]) is not bool:
                raise ValueError(f"'correct' must be true or false, got {_shown(row['correct'])}")
        elif "prediction" not in row or "gold" not in row:
            raise ValueError(f"result row needs 'correct' or both 'prediction' and 'gold': {_shown(row)}")
        correct = _row_correct(row)
        try:
            task, model_id = row["task"], row["model"]
        except KeyError as exc:
            raise ValueError(f"result row missing {exc}: {_shown(row)}") from None
        for key, check in (("task", _check_task_key), ("model", _check_model_key)):  # DESIGN 4.3 v1.1203
            try:
                check(row[key], repr(key))
            except ValueError as exc:  # .add's words under the row's key name, and then the row
                raise ValueError(f"{exc}: {_shown(row)}") from None
        has_in, has_out = "input_tokens" in row, "output_tokens" in row
        if has_in != has_out:
            raise ValueError(f"result row needs input_tokens and output_tokens or neither: {_shown(row)}")
        tokens = {}
        if has_in:
            tokens = {"input_tokens": row["input_tokens"], "output_tokens": row["output_tokens"]}
            if not all(_is_int(v) and v >= 0 for v in tokens.values()):
                raise ValueError(f"token counts must be integers >= 0: {_shown(row)}")
        # DESIGN 4.3 v1.1164: one token trial's counts within v1.1156's ceiling, refused right before the trial is added
        over = has_in and any(operator.index(tokens[key]) > _MAX_TOKENS for key in ("input_tokens", "output_tokens"))
        for count_key, _ in _CACHE_PAIRS:  # DESIGN 4.3 v1.588: this one trial's own counts
            if count_key in row:
                if not has_in:
                    raise ValueError(f"{count_key} needs input_tokens and output_tokens: {_shown(row)}")
                if not _is_int(row[count_key]) or row[count_key] < 0:  # review iter-436 must-fix 1
                    raise ValueError(f"{count_key} must be an integer >= 0: {_shown(row)}")
                tokens[count_key] = row[count_key]
        given = [key for key in _SIDE_TOTALS if key in row]  # DESIGN 4.3 v1.672
        if given:  # checked in _check_sides's order (review iter-529 nit 1)
            if len(given) != len(_SIDE_TOTALS):
                raise ValueError(f"result row needs {', '.join(_SIDE_TOTALS)} together or none: {_shown(row)}")
            if _is_procedure_key(model_id) or _is_cascade_key(model_id):
                raise ValueError(f"a cascade or procedure row carries no side tokens: {_shown(row)}")
            if not all(_is_int(row[key]) and row[key] >= 0 for key in given):
                raise ValueError(f"side token counts must be integers >= 0: {_shown(row)}")
            tokens.update((key, row[key]) for key in given)
            tokens["side_trials"] = 1  # a row is one trial; its own side_trials is not read
        # DESIGN 4.3 v1.1165: one side trial's counts within the ceiling, refused right after v1.1164's check
        side_over = bool(given) and any(operator.index(row[key]) > _MAX_TOKENS for key in _SIDE_TOTALS)
        if _is_procedure_key(model_id):
            if has_in:
                raise ValueError(f"a procedure row carries no token counts: {_shown(row)}")
            if "escalated" in row:
                raise ValueError(f"only a cascade row carries 'escalated': {_shown(row)}")
            if "cost_usd" not in row or not _is_cost(row["cost_usd"]):
                raise ValueError(f"a procedure row needs 'cost_usd', a finite number >= 0: {_shown(row)}")
            tokens["cost_usd"] = row["cost_usd"]
        elif _is_cascade_key(model_id):
            if has_in:
                raise ValueError(f"a cascade row carries no token counts: {_shown(row)}")
            if type(row.get("escalated")) is not bool:
                raise ValueError(f"a cascade row needs 'escalated' true or false: {_shown(row)}")
            tokens["escalated"] = 1 if row["escalated"] else 0
        elif "escalated" in row:
            raise ValueError(f"only a cascade row carries 'escalated': {_shown(row)}")
        if "latency_ms" in row:  # DESIGN 4.3 v1.626: this one trial's time, on any key
            if not _is_cost(row["latency_ms"]):
                raise ValueError(f"'latency_ms' must be a finite number >= 0: {_shown(row)}")
            tokens["latencies_ms"] = [row["latency_ms"]]
        if "label_source" in row:  # DESIGN 4.3 v1.662: this one trial's source
            tokens["label_sources"] = {row["label_source"]: 1}
        slice_name = row.get("slice")
        keys = [task]
        if slice_name is not None:
            if not is_slice_name(slice_name) or not isinstance(task, str) or "@" in task:  # DESIGN 4.2 v1.1115
                raise ValueError(f"'slice' must be a non-empty string without '@' and with no white space at either "
                                 f"end on a task without '@': {_shown(row)}")
            keys.append(f"{task}@{slice_name}")
        if "rerun" not in row:
            if over:
                raise _over_ceiling(row)
            if side_over:
                raise _side_over_ceiling(row)
            if isinstance(row.get("item"), str):
                plain_items.update((key, model_id, row["item"]) for key in keys)
            for key in keys:
                stats.add(key, model_id, 1 if correct else 0, 1, **tokens)
            continue
        rerun, grade = row["rerun"], _grade(row)
        for key in keys:
            name = (key, model_id, row["item"])
            held = reruns.setdefault(name, {})
            if rerun in held:
                raise ValueError(f"task {_shown(key)}, model {_shown(model_id)}, item {_shown(row['item'])}: rerun "
                                 f"{_shown(rerun)} is given twice")
            if with_prediction.setdefault(name, "prediction" in row) != ("prediction" in row):
                raise ValueError(f"task {_shown(key)}, model {_shown(model_id)}, item {_shown(row['item'])}: some "
                                 f"rerun rows carry 'prediction' and some do not")
            held[rerun] = grade
        if over:
            raise _over_ceiling(row)
        if side_over:
            raise _side_over_ceiling(row)
        # a later rerun adds no trial, only its grade; a scratch Stats runs add's own checks on it
        target = stats if rerun == 0 else Stats()
        for key in keys:
            target.add(key, model_id, 1 if correct else 0, 1, **tokens)
    counts: Dict[Tuple[str, str], List[int]] = {}
    for (key, model_id, item), held in reruns.items():
        if (key, model_id, item) in plain_items:
            raise ValueError(f"task {_shown(key)}, model {_shown(model_id)}, item {_shown(item)}: a row without "
                             f"'rerun' names an item with rerun rows, a second trial of it")
        if 0 not in held:
            raise ValueError(f"task {_shown(key)}, model {_shown(model_id)}, item {_shown(item)}: rerun rows but "
                             f"no rerun 0, the item's trial")
        if len(held) >= 2:
            tally = counts.setdefault((key, model_id), [0, 0])
            tally[0] += 1
            grades = list(held.values())
            tally[1] += all(grade == grades[0] for grade in grades)
    for name, (items, alike) in counts.items():  # each item has its rerun 0 trial on the key, so
        stats._consistency[name] = (items, alike)  # items <= trials (a cascade or procedure key too)
    return stats


@dataclass(frozen=True)
class WorkflowCandidate:
    """One combination of a workflow's step routes, measured on its own whole runs; ``reason`` is
    None when it is admitted (DESIGN 4.8 v1.710)."""

    workflow: str
    routes: Tuple[Tuple[str, str], ...]
    successes: int
    trials: int
    cost_usd: float
    quality_lb: float
    mean_cost_usd: Optional[float]
    admitted: bool
    reason: Optional[str]


def workflow_candidates(workflow: Workflow, stats: Stats) -> List[WorkflowCandidate]:
    """Each combination of ``workflow`` in ``stats``, admitted when its own whole runs number at least
    ``min_samples`` and their Wilson lower bound clears ``bar`` (DESIGN 4.8 v1.710). No step's task
    key and no product of step bounds is read. Its mean cost is the exact quotient from v1.1170 (DESIGN 4.3 v1.1170)."""
    if not isinstance(workflow, Workflow):
        raise ValueError(f"workflow must be a Workflow, got {_shown(workflow)}")
    if not isinstance(stats, Stats):
        raise ValueError(f"stats must be a Stats, got {_shown(stats)}")
    candidates = []
    for routes, (successes, trials, cost) in stats.workflow_runs(workflow.id).items():
        bound = wilson_lower_bound(successes, trials, workflow.confidence)
        if tuple(step for step, _ in routes) != workflow.steps:
            reason = "steps_changed"
        elif trials < workflow.min_samples:
            reason = "insufficient_samples"
        elif bound < workflow.bar:
            reason = "below_bar"
        else:
            reason = None
        candidates.append(WorkflowCandidate(workflow.id, routes, successes, trials, cost, bound,
                                            float(Fraction(cost) / trials) if trials else None, reason is None, reason))
    return candidates


def item_outcomes(rows: Iterable[dict], *, dataset_sha256: str) -> List[dict]:
    """One outcome record per result row, in row order, for a paired check (DESIGN 4.3 v1.602).

    Each row is checked as `calibrate_from_results` checks it and must also carry ``task``,
    ``model`` and ``item``, each a non-empty string; ``dataset_sha256`` is 64 lowercase hex
    digits, the sha256 of the labeled file's bytes. A record holds ``task``, ``slice`` (None when
    the row has none), ``route`` (the row's ``model``), ``item``, ``correct`` and
    ``dataset_sha256``, in that order. Every check runs before a record is returned, and no row
    is changed. From v1.1164 and v1.1165 a row whose token counts or side totals are above ``2**53`` is refused in
    ``calibrate_from_results``' words, as DESIGN 4.3 v1.1166 states.
    """
    if (not isinstance(dataset_sha256, str) or len(dataset_sha256) != 64
            or not set(dataset_sha256) <= _HEX):
        raise ValueError(f"dataset_sha256 must be 64 lowercase hex digits, got {_shown(dataset_sha256)}")
    rows = list(rows)
    for row in rows:  # DESIGN 4.3 v1.1095: v1.602's words, before .add's reach a task or model
        for key in ("task", "model"):
            if isinstance(row, dict) and key in row and not _is_key(row[key]):
                raise ValueError(f"an outcome row needs a non-empty string {_shown(key)}: {_shown(row)}")
    calibrate_from_results(rows)  # the same checks, the same messages, before any record
    for row in rows:
        for key in _OUTCOME_KEYS:
            value = row.get(key)
            if not isinstance(value, str) or not value:
                raise ValueError(f"an outcome row needs a non-empty string {_shown(key)}: {_shown(row)}")
    records = []
    for row in rows:
        correct = _row_correct(row)  # DESIGN 4.3 v1.662: calibrate_from_results's rule
        records.append({"task": row["task"], "slice": row.get("slice"), "route": row["model"],
                        "item": row["item"], "correct": bool(correct),
                        "dataset_sha256": dataset_sha256})
    return records


def _real_in_unit(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, int):  # review iter-516 must-fix 1: isfinite of a huge int overflows
        return 0 <= value <= 1
    return isfinite(value) and 0 <= value <= 1


def _is_judge_name(value: object) -> bool:
    """A reference judge's name (DESIGN 4.3 v1.1204): a ``str``, not empty, with no white space at either end, read
    through ``str`` itself, so a subclass whose own ``strip`` returns itself is read by its characters."""
    return isinstance(value, str) and str.strip(value) != "" and str.__eq__(str.strip(value), value)


def consensus_labels(grades: Iterable[dict], judges: Sequence[str], *, reruns: int,
                     min_agreement: float = 0.9, registry=None,
                     generator_model: Optional[str] = None) -> dict:
    """A judge task's labels from two or more reference judges' recorded grades (DESIGN 4.3 v1.660).

    An item is kept, labelled with the grade they gave, only when every rerun of every reference
    judge gave it the same grade; the library calls no model. Each grade row holds ``task``,
    ``item``, ``judge``, ``rerun`` and ``grade``, and every ``(task, item)`` a reference judge
    names has one row per reference judge and rerun ``0`` to ``reruns - 1``. Rows of other judges
    are checked and ignored. Given ``registry`` and ``generator_model``, a reference judge that is
    the generator or of its family is refused. Returns ``passes``, ``min_agreement``, ``tasks``
    (each task's ``items``, ``kept``, ``agreement`` and ``passes``) and ``labels`` (one row per
    kept item). Consensus is agreement between models, not human correctness. From v1.1204 each reference judge's
    name has no white space at either end, or the argument check refuses the judges in its one message.
    """
    if (not isinstance(judges, (list, tuple)) or len(judges) < 2
            or not all(_is_judge_name(j) for j in judges) or len(set(judges)) != len(judges)):  # DESIGN 4.3 v1.1204
        raise ValueError("judges must be a list or tuple of two or more distinct non-empty names with no white space "
                         f"at either end, got {_shown(judges)}")
    if not _is_int(reruns) or reruns < 1:
        raise ValueError(f"reruns must be an integer of at least 1, got {_shown(reruns)}")
    if not _real_in_unit(min_agreement):
        raise ValueError(f"min_agreement must be a finite number in [0, 1], got {_shown(min_agreement)}")
    if (registry is None) != (generator_model is None):
        raise ValueError("registry and generator_model are given together or not at all")
    if registry is not None:  # review iter-516 must-fix 2: a ValueError, never Attribute or TypeError
        if not isinstance(registry, Registry):
            raise ValueError(f"registry must be a Registry, got {_shown(registry)}")
        if not isinstance(generator_model, str) or not generator_model:
            raise ValueError(f"generator_model must be a non-empty model ID, got {_shown(generator_model)}")
        try:
            generator = registry.get(generator_model)
        except KeyError:
            raise ValueError(f"generator_model {_shown(generator_model)} is not a model of the registry") from None
        for judge in judges:
            try:
                model = registry.get(judge)
            except KeyError:
                raise ValueError(f"reference judge {_shown(judge)} is not a model of the registry") from None
            if model.family == generator.family:
                raise ValueError(f"reference judge {_shown(judge)} is of the generator's family {_shown(generator.family)}, "
                                 f"so it may favour the generator's outputs")
    wanted = set(judges)
    seen: Dict[Tuple[str, str], Dict[Tuple[str, int], tuple]] = {}
    for row in grades:
        if not isinstance(row, dict):
            raise ValueError(f"a grade row must be an object, got {_shown(row)}")
        for key in _GRADE_NAMES:
            value = row.get(key)
            if not isinstance(value, str) or not value:
                raise ValueError(f"a grade row needs a non-empty string {_shown(key)}: {_shown(row)}")
        rerun = row.get("rerun")
        if not _is_int(rerun):
            raise ValueError(f"a grade row needs an integer 'rerun': {_shown(row)}")
        if "grade" not in row or type(row["grade"]) not in _GRADE_TYPES:
            raise ValueError(f"a grade row needs a 'grade' that is a string, a boolean or an integer: {_shown(row)}")
        if row["judge"] not in wanted:
            continue
        task, item, judge = row["task"], row["item"], row["judge"]
        if not 0 <= rerun < reruns:
            raise ValueError(f"task {_shown(task)}, item {_shown(item)}, judge {_shown(judge)}: rerun "
                             f"{_shown(rerun)} is outside 0 to {_shown(reruns - 1)}")
        cell = seen.setdefault((task, item), {})
        if (judge, rerun) in cell:
            raise ValueError(f"task {_shown(task)}, item {_shown(item)}, judge {_shown(judge)}: rerun {_shown(rerun)} is graded twice")
        cell[(judge, rerun)] = (type(row["grade"]), row["grade"])
    if not seen:
        raise ValueError(f"the grades hold no row of the reference judges {_shown(list(judges))}")
    for (task, item), cell in seen.items():
        for judge in judges:
            for rerun in range(reruns):
                if (judge, rerun) not in cell:
                    raise ValueError(f"task {_shown(task)}, item {_shown(item)}, judge {_shown(judge)}: rerun {rerun} is missing")
    counts: Dict[str, List[int]] = {}
    kept_items = []
    for (task, item), cell in seen.items():
        tally = counts.setdefault(task, [0, 0])
        tally[0] += 1
        if len(set(cell.values())) == 1:
            tally[1] += 1
            kept_items.append((task, item, next(iter(cell.values()))[1]))
    minimum = Fraction(repr(float(min_agreement)))
    tasks = [{"task": task, "items": items, "kept": kept, "agreement": kept / items,
              "passes": Fraction(kept, items) >= minimum}
             for task, (items, kept) in counts.items()]
    rate = {entry["task"]: entry["agreement"] for entry in tasks}
    labels = [{"task": task, "item": item, "gold": grade, "label_source": "consensus",
               "consensus_models": list(judges), "reruns": reruns, "agreement": rate[task]}
              for task, item, grade in kept_items]
    return {"passes": all(entry["passes"] for entry in tasks), "min_agreement": float(min_agreement),
            "tasks": tasks, "labels": labels}
