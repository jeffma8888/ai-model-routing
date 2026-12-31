"""Task definitions: the quality bar and routing constraints of one kind of call."""

from __future__ import annotations

import collections.abc
import json
import math
import re
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Dict, Mapping, Optional, Tuple, Union

PathLike = Union[str, Path]

ON_NO_MODEL_CHOICES = ("refuse", "best_available")
FAILURE_POLICIES = ("none", "retry_same")
LATENCY_UNKNOWN_CHOICES = ("allow", "deny")  # DESIGN 4.2 v1.628
SLICE_KEYS = ("bar", "min_samples", "expected_input_tokens", "expected_output_tokens")
_MAX_TOKENS = 2 ** 53  # a token count read as a float loses no digit, the ceiling of 4.6 v1.787 (DESIGN 4.2 v1.1156)
CASCADE_KEYS = ("cheap", "strong", "signal")
_SIGNAL = re.compile(r"[a-z0-9][a-z0-9._-]*")


def _is_bar_ms(value) -> bool:
    """A latency bar (DESIGN 4.2 v1.628): a finite int or float above 0 that is not a bool."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        value = float(value)
    except OverflowError:  # an int too large for a float
        return False
    return math.isfinite(value) and value > 0


def _is_count(value, least: int) -> bool:
    """A count (DESIGN 4.2 v1.984): an int that is not a bool and is at least ``least``."""
    return not isinstance(value, bool) and isinstance(value, int) and value >= least


def _shown(value: object) -> str:
    """``value``'s ``repr``, or ``a value of type <type> whose repr raised`` when that raises, a copy of
    model_routing/stats.py's ``_shown`` (DESIGN 4.3 v1.1095), which this module cannot import, since stats.py
    imports it."""
    try:
        return repr(value)
    except Exception:
        return f"a value of type {type(value).__name__} whose repr raised"


def _finite_number(value: object) -> bool:  # DESIGN 4.7 v1.1177: what isfinite says of an int or float
    try:
        return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)
    except OverflowError:  # where math.isfinite raises it, as on an int too large for a float
        return False


def _spaced_at(value: str) -> bool:
    """True when ``value`` holds white space, what ``str.strip()`` strips, right before or after an ``@`` (DESIGN 4.3
    v1.1133): a part of ``value.split("@")`` differs from its own ``str.strip()``. Given a name or key that already has
    no white space at either end, only the parts' ends beside an ``@`` can differ."""
    return any(part != part.strip() for part in value.split("@"))


def _check_task_name(value: object) -> None:
    """A task's ``name`` (DESIGN 4.2 v1.1106): a non-empty ``str`` whose type is ``str`` itself, with no white space at
    either end, the form 4.1 v1.1100 states for a family, a ``str`` subclass refused as 4.3 v1.1095 refuses one as a
    stats key; anything else a ``ValueError`` naming the value, a subclass by its type too. From v1.1133 such a name
    holds no white space right before or after an ``@`` (DESIGN 4.3 v1.1133), since no slice makes that key."""
    if type(value) is str and value and value == value.strip():
        if _spaced_at(value):  # DESIGN 4.3 v1.1133: a plain str here, so its repr cannot raise
            raise ValueError(f"task name must have no white space beside '@', got {_shown(value)}")
        return
    shown = _shown(value)
    raised = f"a value of type {type(value).__name__} whose repr raised"
    if isinstance(value, str) and type(value) is not str and shown != raised:  # a subclass, named by its type too
        shown += f" of type {type(value).__name__}"
    raise ValueError(f"task name must be a non-empty string with no white space at either end, got {shown}")


def _check_families(task_name: str, value) -> Tuple[str, ...]:
    """``exclude_families`` (DESIGN 4.2 v1.1099): the rule ``_exclusions`` in router.py keeps for ``exclude_models``
    (5.2 v1.1091), an iterable of non-empty strings that is not a ``str`` or ``bytes``, read once, as a tuple; anything
    else a ``ValueError`` naming the task and the value, and a bad item by the item too. From DESIGN 4.1 v1.1100 an
    item with white space at either end is refused too, since no model's family has any."""
    words = f"task {_shown(task_name)}: exclude_families must be an iterable of non-empty strings, not a str or bytes, got "
    if isinstance(value, (str, bytes)):  # a str's items are its letters, so it would exclude no family it spells
        raise ValueError(f"{words}{_shown(value)}")
    try:
        items = iter(value)
    except TypeError:
        raise ValueError(f"{words}{_shown(value)}") from None
    read = tuple(items)  # once, so a generator's items are both checked and stored
    for item in read:
        if not isinstance(item, str) or not item:
            raise ValueError(f"{words}{_shown(value)}, which holds {_shown(item)}")
        if item != item.strip():  # DESIGN 4.1 v1.1100: no model's family is padded, so it would exclude none
            raise ValueError(f"{words}{_shown(value)}, which holds {_shown(item)}, with white space at either end")
    return read


def is_slice_name(value) -> bool:
    """A slice name (DESIGN 4.2 v1.511): a non-empty str that holds no '@'; from v1.1115 one in the form a task's
    own ``slices`` keys take from v1.1114, a ``str`` whose type is ``str`` itself, with no white space at either end
    (DESIGN 4.2 v1.1115), so a call's slice, ``select --slice``, a calibration row's and an outcome row's take it."""
    return type(value) is str and value != "" and value == value.strip() and "@" not in value


def _shown_slice(value: object) -> str:
    """A refused slice name shown as DESIGN 4.2 v1.1114 shows one: ``_shown``'s text, and a ``str`` subclass's
    followed by `` of type <type>`` when its ``repr`` gives one (DESIGN 4.2 v1.1115)."""
    shown = _shown(value)
    raised = f"a value of type {type(value).__name__} whose repr raised"
    if isinstance(value, str) and type(value) is not str and shown != raised:  # a subclass, named by its type too
        shown += f" of type {type(value).__name__}"
    return shown


def _check_slice_name(task_name: str, value: object) -> None:
    """A key of a task's ``slices`` (DESIGN 4.2 v1.1114): a task name's form (4.2 v1.1106), a non-empty ``str`` whose
    type is ``str`` itself, with no white space at either end, that holds no '@' (4.2 v1.511); anything else a
    ``ValueError`` naming the task and the value, a subclass by its type too. From v1.1115 ``is_slice_name`` checks
    this form, for the calls, the CLI, evaluate and the stats rows too (DESIGN 4.2 v1.1115)."""
    if is_slice_name(value):
        return
    raise ValueError(f"task {_shown(task_name)}: slice name must be a non-empty string without '@' and with no white space "
                     f"at either end, got {_shown_slice(value)}")


def _check_prior_category(task_name: str, value: object) -> None:
    """A task's ``prior_category`` (DESIGN 4.2 v1.1126): None, or a task name's form (4.2 v1.1106), a non-empty ``str``
    whose type is ``str`` itself, with no white space at either end; anything else a ``ValueError`` naming the task and
    the value, shown by ``_shown_slice``, a subclass by its type too."""
    if value is None or (type(value) is str and value != "" and value == value.strip()):
        return
    raise ValueError(f"task {_shown(task_name)}: prior_category must be None or a non-empty string with no white space at "
                     f"either end, got {_shown_slice(value)}")


def _check_slice(task_name: str, name, values) -> Dict[str, object]:
    _check_slice_name(task_name, name)  # DESIGN 4.2 v1.1114
    if not isinstance(values, Mapping):
        raise ValueError(f"task {_shown(task_name)}: slice {_shown(name)} must be a mapping")
    for key, value in values.items():
        if key not in SLICE_KEYS:
            raise ValueError(f"task {_shown(task_name)}: slice {_shown(name)} has unknown key {_shown(key)}")
        if isinstance(value, bool):
            ok = False
        elif key == "bar":
            ok = isinstance(value, (int, float)) and 0 <= value <= 1
        elif key == "min_samples":
            ok = isinstance(value, int) and value >= 1
        else:  # DESIGN 4.2 v1.1156: a token count is at most 2**53
            ok = isinstance(value, int) and 0 <= value <= _MAX_TOKENS
        if not ok:
            raise ValueError(f"task {_shown(task_name)}: slice {_shown(name)} has invalid {key} {_shown(value)}")
    return dict(values)


@dataclass(frozen=True)
class Cascade:
    """A cheap model, a signal the caller computes on its result, and a strong model.

    The call starts on ``cheap`` and is handed up to ``strong`` when the signal fires. A
    cascade is one routing candidate named by its ``id``, with calibration of its own
    (DESIGN 7 v1.532). Invalid fields raise ``ValueError`` at construction. From v1.1127
    ``cheap`` and ``strong`` have no white space at either end, checked last, after every
    v1.532 check, so a value those refuse keeps its words (DESIGN 4.2 v1.1127). From v1.1150 a refusal shows
    the value by ``_shown``, so one whose ``repr`` raises is named by its type (DESIGN 4.2 v1.1150).
    """

    cheap: str
    strong: str
    signal: str

    def __post_init__(self) -> None:
        for name in CASCADE_KEYS:
            value = getattr(self, name)
            if not isinstance(value, str) or value == "":
                raise ValueError(f"cascade {name} must be a non-empty string, got {_shown(value)}")
        for name in ("cheap", "strong"):
            value = getattr(self, name)
            if ">" in value or "@" in value:
                raise ValueError(f"cascade {name} model ID must not contain '>' or '@', "
                                 f"got {_shown(value)}")
        if self.cheap == self.strong:
            raise ValueError(f"cascade cheap and strong must differ, both are {_shown(self.cheap)}")
        if _SIGNAL.fullmatch(self.signal) is None:
            raise ValueError(f"cascade signal must match [a-z0-9][a-z0-9._-]*, "
                             f"got {_shown(self.signal)}")
        for name in ("cheap", "strong"):  # DESIGN 4.2 v1.1127
            value = getattr(self, name)
            if value != value.strip():
                raise ValueError(f"cascade {name} model ID must have no white space at either end, "
                                 f"got {_shown(value)}")

    @property
    def id(self) -> str:
        """``<cheap>><strong>@<signal>``, the cascade's model ID in stats and decisions."""
        return f"{self.cheap}>{self.strong}@{self.signal}"


def parse_cascade_id(value) -> Optional[Cascade]:
    """The ``Cascade`` whose ``id`` is ``value``, or ``None`` when it names none (DESIGN 7), so from v1.1127
    an ``id`` whose cheap or strong part has white space at either end names none (DESIGN 4.2 v1.1127)."""
    if not isinstance(value, str) or value.count(">") != 1:
        return None
    cheap, rest = value.split(">")
    if rest.count("@") != 1:
        return None
    strong, signal = rest.split("@")
    try:
        return Cascade(cheap, strong, signal)
    except ValueError:
        return None


@dataclass(frozen=True)
class Task:
    """A routing task.

    ``bar`` is the minimum acceptable success rate against the task's
    acceptance check (for a judge, agreement with gold labels), judged on
    the Wilson lower bound at ``confidence``. ``slices`` maps a slice name to
    that slice's own ``bar``, ``min_samples`` and token sizes, each one it does
    not give coming from the task (DESIGN 4.2 v1.511). ``cascades`` holds the task's
    cascades, stored as a tuple with no two of one ``id`` (DESIGN 7 v1.532).
    ``failure_policy`` says what the caller does when a call's result fails the check:
    ``"none"`` or ``"retry_same"``, which ranks the routes by expected cost per success
    (DESIGN 4.2 and 5.3 v1.567). ``shadow_rate`` is the share of the task's calls also sent to
    a shadow route, ``shadow_route`` that route's model ID or None for the default
    (DESIGN 4.2 and 7 v1.607). ``max_p95_ms`` is the highest 95th-percentile time in milliseconds a
    route may take on the task's calls, None for no bar, and ``latency_unknown`` says whether a route
    whose time is unknown is ``"allow"``-ed or ``"deny"``-ed under it (DESIGN 4.2 and 5.2 v1.628).
    ``min_self_consistency`` is the lowest share of a route's rerun items every rerun graded alike that
    the route may have, None for no minimum (DESIGN 4.2 and 5.2 v1.668). ``min_delegation_follow`` is the
    lowest share of the task's advised hand-offs, per parent, its agent should take, under which
    ``delegation_follow`` flags a row; it routes nothing (DESIGN 4.2 and 8.3 v1.688). ``max_delegation_depth``
    is the deepest a sub-agent doing the task's work may sit in a tree of hand-offs, the root at 0, None for no
    cap (DESIGN 4.2 and 13.5 v1.691). ``min_cache_hit_rate`` is the lowest prompt-cache hit rate a route's last
    ``cache_miss_calls`` attempts with a cached-token count may have before a ``Monitor`` given the task writes
    an anomaly record, None for no floor; they route nothing (DESIGN 4.2 and 8.2 v1.692). ``batchable`` is True when
    the task's work need not be answered at once, so ``select`` prices it at batch rates under ``cost_effective``
    (DESIGN 4.2 and 5.2 v1.767). ``timeout_s`` is the timeout in seconds handed to each provider call, a finite
    number above 0 that is not a bool (DESIGN 4.2 v1.986). ``exclude_families`` is the families rule 2 of 5.2 rules
    out, an iterable of non-empty strings that is not a str or bytes, stored as a tuple (DESIGN 4.2 v1.1099).
    An item with white space at either end is refused, as a model's family is (DESIGN 4.1 v1.1100).
    From v1.1106 ``name`` is a non-empty ``str`` whose type is ``str`` itself, with no white space at either end,
    checked first (DESIGN 4.2 v1.1106). From v1.1133 a name holds no white space right before or after an ``@``
    (DESIGN 4.3 v1.1133), checked right after.
    From v1.1114 each key of ``slices`` is a slice name in that form that holds no ``@`` (DESIGN 4.2 v1.1114).
    From v1.1123 ``shadow_route`` has no white space at either end, a padded one refused whatever the ``shadow_rate``,
    and a ``Router`` refuses a task whose shadow is on and whose route its registry lacks (DESIGN 4.2 v1.1123).
    From v1.1126 ``prior_category`` is None or in ``name``'s form, checked right after ``on_no_model``, and a
    router's last cold-start refusal names a category its priors lack (DESIGN 4.2 v1.1126).
    From v1.1136 ``confidence`` is a finite number in (0, 1) that is not a bool, refused naming the value, so a
    ``str``, None, a ``Fraction`` or a ``Decimal`` is refused where the task is built (DESIGN 4.2 v1.1136).
    From v1.1150 each refusal shows the value it names by ``_shown``, so an ``int`` too long for ``repr``, or a
    value whose ``repr`` raises, is refused naming the task and the field (DESIGN 4.2 v1.1150).
    From v1.1156 ``expected_input_tokens`` and ``expected_output_tokens``, and a slice's values of them, are at most
    ``2**53``, a count above it refused naming the task and the field (DESIGN 4.2 v1.1156).
    Invalid values raise ``ValueError`` at construction.
    """

    name: str
    bar: float
    min_samples: int = 30
    confidence: float = 0.95
    independent_of_generator: bool = True
    exclude_families: Tuple[str, ...] = ()
    expected_input_tokens: int = 1000
    expected_output_tokens: int = 200
    on_no_model: str = "refuse"
    max_fallbacks: int = 2
    prior_category: Optional[str] = None
    timeout_s: float = 60.0
    fallback_below_bar: bool = False
    slices: Mapping[str, Mapping[str, object]] = field(default_factory=dict, hash=False)
    cascades: Tuple[Cascade, ...] = ()
    failure_policy: str = "none"
    shadow_rate: float = 0.0
    shadow_route: Optional[str] = None
    max_p95_ms: Optional[float] = None
    latency_unknown: str = "allow"
    min_self_consistency: Optional[float] = None
    min_delegation_follow: Optional[float] = None
    max_delegation_depth: Optional[int] = None
    min_cache_hit_rate: Optional[float] = None
    cache_miss_calls: int = 10
    batchable: bool = False

    def __post_init__(self) -> None:
        _check_task_name(self.name)  # DESIGN 4.2 v1.1106: first, since every other refusal names the task by it
        bar = self.bar  # DESIGN 4.2 v1.984: each number of its kind, as a slice's values are (v1.511)
        if isinstance(bar, bool) or not isinstance(bar, (int, float)) \
                or not 0.0 <= bar <= 1.0:  # NaN and the infinities fail the range
            raise ValueError(f"task {_shown(self.name)}: bar must be a finite number in [0, 1] that is not a bool, "
                             f"got {_shown(bar)}")
        if not _is_count(self.min_samples, 1):
            raise ValueError(f"task {_shown(self.name)}: min_samples must be an int >= 1 that is not a bool, "
                             f"got {_shown(self.min_samples)}")
        confidence = self.confidence  # DESIGN 4.2 v1.1136: 4.3 v1.1073's rule for wilson_lower_bound, naming the value
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) \
                or not 0.0 < confidence < 1.0:  # NaN and the infinities fail the range
            raise ValueError(f"task {_shown(self.name)}: confidence must be a finite number in (0, 1) that is not a bool, "
                             f"got {_shown(confidence)}")
        # DESIGN 4.2 v1.1099: in the fields' order (v1.984), so after confidence and before the token counts
        object.__setattr__(self, "exclude_families", _check_families(self.name, self.exclude_families))
        for key in ("expected_input_tokens", "expected_output_tokens", "max_fallbacks"):
            value = getattr(self, key)
            if not _is_count(value, 0):
                raise ValueError(f"task {_shown(self.name)}: {key} must be an int >= 0 that is not a bool, "
                                 f"got {_shown(value)}")
            if key != "max_fallbacks" and value > _MAX_TOKENS:  # DESIGN 4.2 v1.1156: right after its v1.984 check
                raise ValueError(f"task {_shown(self.name)}: {key} must be an int from 0 to 2**53, got {_shown(value)}")
        if self.on_no_model not in ON_NO_MODEL_CHOICES:
            raise ValueError(f"task {_shown(self.name)}: on_no_model must be one of {ON_NO_MODEL_CHOICES}")
        _check_prior_category(self.name, self.prior_category)  # DESIGN 4.2 v1.1126: the fields' order (v1.984)
        if not _is_bar_ms(self.timeout_s):  # DESIGN 4.2 v1.986: v1.628's rule for max_p95_ms, less its None
            raise ValueError(f"task {_shown(self.name)}: timeout_s must be a finite number above 0 that is not a bool, "
                             f"got {_shown(self.timeout_s)}")
        if type(self.fallback_below_bar) is not bool:
            raise ValueError(f"task {_shown(self.name)}: fallback_below_bar must be a bool, "
                             f"got {_shown(self.fallback_below_bar)}")
        if not isinstance(self.slices, Mapping):
            raise ValueError(f"task {_shown(self.name)}: slices must be a mapping")
        if self.slices and "@" in self.name:
            raise ValueError(f"task {_shown(self.name)}: a task whose name holds '@' has no slices")
        object.__setattr__(self, "slices", {name: _check_slice(self.name, name, values)
                                            for name, values in self.slices.items()})
        try:
            cascades = tuple(self.cascades)
        except TypeError:
            raise ValueError(f"task {_shown(self.name)}: cascades must be an iterable of Cascade, "
                             f"got {_shown(self.cascades)}") from None
        ids = set()
        for cascade in cascades:
            if not isinstance(cascade, Cascade):
                raise ValueError(f"task {_shown(self.name)}: each cascade must be a Cascade, "
                                 f"got {_shown(cascade)}")
            if cascade.id in ids:
                raise ValueError(f"task {_shown(self.name)}: duplicate cascade {_shown(cascade.id)}")
            ids.add(cascade.id)
        object.__setattr__(self, "cascades", cascades)
        if not isinstance(self.failure_policy, str) or self.failure_policy not in FAILURE_POLICIES:
            raise ValueError(f"task {_shown(self.name)}: failure_policy must be one of "
                             f"{FAILURE_POLICIES}, got {_shown(self.failure_policy)}")
        rate = self.shadow_rate  # DESIGN 4.2 v1.607
        if isinstance(rate, bool) or not isinstance(rate, (int, float)) \
                or not 0.0 <= rate <= 1.0:  # NaN and the infinities fail the range (iter-456 nit 1)
            raise ValueError(f"task {_shown(self.name)}: shadow_rate must be a finite number in "
                             f"[0, 1] that is not a bool, got {_shown(rate)}")
        if self.shadow_route is not None \
                and (not isinstance(self.shadow_route, str) or not self.shadow_route):
            raise ValueError(f"task {_shown(self.name)}: shadow_route must be None or a non-empty "
                             f"str, got {_shown(self.shadow_route)}")
        if self.shadow_route is not None and self.shadow_route != self.shadow_route.strip():  # DESIGN 4.2 v1.1123
            raise ValueError(f"task {_shown(self.name)}: shadow_route must be None or a non-empty "
                             f"str, got {_shown(self.shadow_route)}, with white space at either end")
        if self.max_p95_ms is not None and not _is_bar_ms(self.max_p95_ms):  # DESIGN 4.2 v1.628
            raise ValueError(f"task {_shown(self.name)}: max_p95_ms must be None or a finite number above 0 "
                             f"that is not a bool, got {_shown(self.max_p95_ms)}")
        if not isinstance(self.latency_unknown, str) or self.latency_unknown not in LATENCY_UNKNOWN_CHOICES:
            raise ValueError(f"task {_shown(self.name)}: latency_unknown must be one of "
                             f"{LATENCY_UNKNOWN_CHOICES}, got {_shown(self.latency_unknown)}")
        least = self.min_self_consistency  # DESIGN 4.2 v1.668
        if least is not None and (isinstance(least, bool) or not isinstance(least, (int, float))
                                  or not 0.0 <= least <= 1.0):  # NaN and the infinities fail the range
            raise ValueError(f"task {_shown(self.name)}: min_self_consistency must be None or a finite number in "
                             f"[0, 1] that is not a bool, got {_shown(least)}")
        follow = self.min_delegation_follow  # DESIGN 4.2 v1.688
        if follow is not None and (isinstance(follow, bool) or not isinstance(follow, (int, float))
                                   or not 0.0 <= follow <= 1.0):  # NaN and the infinities fail the range
            raise ValueError(f"task {_shown(self.name)}: min_delegation_follow must be None or a finite number in "
                             f"[0, 1] that is not a bool, got {_shown(follow)}")
        cap = self.max_delegation_depth  # DESIGN 4.2 v1.691
        if cap is not None and (isinstance(cap, bool) or not isinstance(cap, int) or cap < 0):
            raise ValueError(f"task {_shown(self.name)}: max_delegation_depth must be None or an int >= 0 "
                             f"that is not a bool, got {_shown(cap)}")
        floor = self.min_cache_hit_rate  # DESIGN 4.2 v1.692
        if floor is not None and (isinstance(floor, bool) or not isinstance(floor, (int, float))
                                  or not 0.0 <= floor <= 1.0):  # NaN and the infinities fail the range
            raise ValueError(f"task {_shown(self.name)}: min_cache_hit_rate must be None or a finite number in "
                             f"[0, 1] that is not a bool, got {_shown(floor)}")
        calls = self.cache_miss_calls
        if isinstance(calls, bool) or not isinstance(calls, int) or calls < 1:
            raise ValueError(f"task {_shown(self.name)}: cache_miss_calls must be an int >= 1 that is not a bool, "
                             f"got {_shown(calls)}")
        if type(self.batchable) is not bool:  # DESIGN 4.2 v1.767
            raise ValueError(f"task {_shown(self.name)}: batchable must be a bool, got {_shown(self.batchable)}")


_TASK_FIELDS = {f.name for f in fields(Task)}


def _load_cascades(path: PathLike, value) -> Tuple[Cascade, ...]:
    """A task row's ``cascades``: a JSON list of objects with exactly the three keys."""
    if not isinstance(value, list):
        raise ValueError(f"{path}: 'cascades' must be a list of objects, got {_shown(value)}")
    cascades = []
    for obj in value:
        if not isinstance(obj, dict) or sorted(obj) != sorted(CASCADE_KEYS):
            raise ValueError(f"{path}: each cascade must be an object with exactly the keys "
                             f"{', '.join(CASCADE_KEYS)}, got {_shown(obj)}")
        try:
            cascade = Cascade(**obj)
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from None
        if any(c.id == cascade.id for c in cascades):
            raise ValueError(f"{path}: duplicate cascade {_shown(cascade.id)}")
        cascades.append(cascade)
    return tuple(cascades)


def load_tasks(path: PathLike) -> Dict[str, Task]:
    """Load ``{"tasks": [...]}`` from JSON into a dict keyed by task name.

    Every refused task row names its file (DESIGN 4.2 v1.1135): a ``ValueError`` from ``Task(...)`` is raised again
    as ``<path>: <words>``, the refusal its cause, and a ``TypeError`` as ``<path>: invalid task {...}: <words>``.
    """
    raw = _json_value(path)
    if not isinstance(raw, dict) or not isinstance(raw.get("tasks"), list):
        raise ValueError(f"{path}: expected an object with a 'tasks' list")
    tasks: Dict[str, Task] = {}
    for row in raw["tasks"]:
        if not isinstance(row, dict):
            raise ValueError(f"{path}: each task must be an object")
        unknown = set(row) - _TASK_FIELDS
        if unknown:
            raise ValueError(f"{path}: unknown task fields {sorted(unknown)}")
        values = {k: tuple(v) if isinstance(v, list) else v for k, v in row.items()}
        if "cascades" in row:
            values["cascades"] = _load_cascades(path, row["cascades"])
        try:
            task = Task(**values)
        except TypeError as exc:
            raise ValueError(f"{path}: invalid task {_shown(row)}: {exc}") from exc
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc  # DESIGN 4.2 v1.1135: the file first, the words kept
        if task.name in tasks:
            raise ValueError(f"{path}: duplicate task name {_shown(task.name)}")
        tasks[task.name] = task
    return tasks


def _is_number(value) -> bool:
    """An int or float that is not a bool (DESIGN 4.8 v1.709); range checks reject NaN."""
    return not isinstance(value, bool) and isinstance(value, (int, float))


@dataclass(frozen=True)
class Workflow:
    """The tasks one run calls, in order, and one bar for the whole run (DESIGN 4.8 v1.709).

    A bar per task does not bound a chain of tasks, so a workflow states its own. From v1.711
    ``Router.select_workflow`` picks among its combinations; no other routing path reads one. From
    v1.747 ``checks`` maps a checking step to the earlier step it checks, so ``select_workflow`` keeps
    the checking route off the checked route's model and family. Invalid fields raise ``ValueError``
    at construction. From v1.1124 (DESIGN 4.8 v1.1124) the ``id`` and each step are in a task name's form too,
    a ``str`` whose type is ``str`` itself with no white space at either end, checked after v1.709's checks.
    From v1.1150 each refusal shows the value it names by ``_shown``, so one whose ``repr`` raises is named by
    its type (DESIGN 4.2 v1.1150).
    """

    id: str
    steps: Tuple[str, ...]
    bar: float
    min_samples: int = 30
    confidence: float = 0.95
    checks: Tuple[Tuple[str, str], ...] = ()  # DESIGN 4.8 v1.747: (checking step, checked step) pairs

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or self.id == "" or "@" in self.id:
            raise ValueError(f"workflow {_shown(self.id)}: id must be a non-empty string without '@'")
        if type(self.id) is not str or self.id != self.id.strip():  # DESIGN 4.8 v1.1124: a task name's form
            raise ValueError(f"workflow {_shown_slice(self.id)}: id must be a non-empty string without '@' and "
                             "with no white space at either end")
        name = f"workflow {_shown(self.id)}"
        if not isinstance(self.steps, (list, tuple)):
            raise ValueError(f"{name}: steps must be a list or tuple of task names, got {_shown(self.steps)}")
        steps = tuple(self.steps)
        if len(steps) < 2:
            raise ValueError(f"{name}: steps must name at least two tasks, got {_shown(steps)}")
        for step in steps:
            if not isinstance(step, str) or step == "":
                raise ValueError(f"{name}: each step must be a non-empty string, got {_shown(step)}")
            if type(step) is not str or step != step.strip():  # DESIGN 4.8 v1.1124: a task's name names it
                raise ValueError(f"{name}: each step must be a non-empty string with no white space at either end, "
                                 f"got {_shown_slice(step)}")
        if len(set(steps)) != len(steps):
            raise ValueError(f"{name}: steps name a task twice: {_shown(steps)}")
        object.__setattr__(self, "steps", steps)
        if not _is_number(self.bar) or not 0 <= self.bar <= 1:
            raise ValueError(f"{name}: bar must be a number in [0, 1] that is not a bool, got {_shown(self.bar)}")
        object.__setattr__(self, "bar", float(self.bar))
        if isinstance(self.min_samples, bool) or not isinstance(self.min_samples, int) or self.min_samples < 1:
            raise ValueError(f"{name}: min_samples must be an int >= 1 that is not a bool, "
                             f"got {_shown(self.min_samples)}")
        if not _is_number(self.confidence) or not 0 < self.confidence < 1:
            raise ValueError(f"{name}: confidence must be a number in (0, 1) that is not a bool, "
                             f"got {_shown(self.confidence)}")
        object.__setattr__(self, "confidence", float(self.confidence))
        object.__setattr__(self, "checks", _workflow_checks(name, steps, self.checks))


def _workflow_checks(name: str, steps: Tuple[str, ...], checks) -> Tuple[Tuple[str, str], ...]:
    """``checks`` as ``(checking, checked)`` tuples in the checking steps' order (DESIGN 4.8 v1.747)."""
    if isinstance(checks, Mapping):
        pairs = list(checks.items())
    elif isinstance(checks, (list, tuple)):
        pairs = list(checks)
    else:
        raise ValueError(f"{name}: checks must be a mapping of a step to the earlier step it checks, "
                         f"or a list or tuple of pairs, got {_shown(checks)}")
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError(f"{name}: each check must be a pair of a checking step and the step it "
                             f"checks, got {_shown(pair)}")
    for pair in pairs:
        for step in pair:
            if not isinstance(step, str) or step not in steps:
                raise ValueError(f"{name}: check {_shown(tuple(pair))}: {_shown(step)} is not a step")
    for checking, checked in pairs:
        if steps.index(checked) >= steps.index(checking):
            raise ValueError(f"{name}: step {_shown(checking)} checks {_shown(checked)}, which is not an earlier step")
    seen = set()
    for checking, _checked in pairs:
        if checking in seen:
            raise ValueError(f"{name}: checks names step {_shown(checking)} twice as a checking step")
        seen.add(checking)
    return tuple(sorted(((checking, checked) for checking, checked in pairs),
                        key=lambda pair: steps.index(pair[0])))


_WORKFLOW_FIELDS = tuple(f.name for f in fields(Workflow))
_WORKFLOW_REQUIRED = ("id", "steps", "bar")


def _json_text(path: PathLike) -> str:
    r"""The text of the JSON file at ``path``: its bytes decoded as UTF-8, ``\r\n`` and ``\r`` read as ``\n``
    as ``read_text`` reads them. A byte that is no UTF-8 raises ``ValueError`` naming the file, the first byte the
    decoder cannot read and its offset in the file, counted from 0 (DESIGN 4.8 v1.974). From v1.975 the package's
    other readers of a whole JSON file parse its text too (DESIGN 4.8 v1.975), and from v1.977 all seven parse it by
    ``_json_value`` (DESIGN 4.8 v1.977). From v1.983 one U+FEFF, the UTF-8 byte order mark, is dropped from the
    start of the decoded text, as RFC 8259 section 8.1 lets a parser do, so a file whose first bytes are the mark
    reads as its plain twin; a byte that is no UTF-8 is still named by its offset in the file (DESIGN 4.8 v1.983)."""
    data = Path(path).read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path}: not UTF-8: byte 0x{data[exc.start]:02x} at offset {exc.start}") from None
    if text.startswith("\ufeff"):  # DESIGN 4.8 v1.983: RFC 8259 section 8.1 lets a parser pass the mark
        text = text[1:]
    return text.replace("\r\n", "\n").replace("\r", "\n")


class _NameTwice(Exception):
    """Raised by ``_one_name_each`` inside the parse, and replaced by ``_json_value`` (DESIGN 4.8 v1.979)."""


def _one_name_each(pairs):
    """The object of ``pairs`` as the decoder builds it, a ``dict`` in file order; an object that holds a name twice
    raises ``_NameTwice`` (DESIGN 4.8 v1.979, row JSON1)."""
    value = dict(pairs)
    if len(value) != len(pairs):
        raise _NameTwice
    return value


_TOKEN = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"|[{}\[\]]', re.S)
_NAME_END = re.compile(r"[ \t\n\r]*:")


def _name_twice(text: str):
    """The first name, in the order of ``text``, that its object already holds, and the offset of the quote that
    opens it. The decoder closed an object that holds a name twice before it met any text that is no JSON, so the
    text is JSON up to that name and each string and bracket before it is whole (DESIGN 4.8 v1.979)."""
    held = []  # a set of names for each open object, None for each open array
    for token in _TOKEN.finditer(text):
        mark = text[token.start()]
        if mark == '"':
            if held and held[-1] is not None and _NAME_END.match(text, token.end()):
                name = json.loads(token.group())
                if name in held[-1]:
                    return name, token.start()
                held[-1].add(name)
        elif mark in "{[":
            held.append(set() if mark == "{" else None)
        else:
            held.pop()
    raise AssertionError("the decoder found a name given twice that the text does not hold")


_DEEPEST = 1_000  # DESIGN 4.8 and 8.2 v1.1060 (row JSON5): the deepest a reader takes lists and objects nested


def _too_deep(text: str, value) -> bool:
    """True when ``value``, the JSON value of ``text``, holds lists and objects more than ``_DEEPEST`` deep, one
    inside another, so a reader refuses it as nested too deep (DESIGN 4.8 and 8.2 v1.1060, row JSON5): from 3.14 the
    decoder reads deeper than a reader's later steps, such as a refusal's ``repr`` of the value, do. A text that holds
    no more than ``_DEEPEST`` ``[`` and ``{`` in all, strings included, cannot be deeper and is not walked; the walk
    keeps a list of its own, so no depth makes it recurse."""
    if text.count("[") + text.count("{") <= _DEEPEST:
        return False
    stack = [(value, 1)] if isinstance(value, (dict, list)) else []
    while stack:
        item, depth = stack.pop()
        if depth > _DEEPEST:
            return True
        for inner in item.values() if isinstance(item, dict) else item:
            if isinstance(inner, (dict, list)):
                stack.append((inner, depth + 1))
    return False


def _json_value(path: PathLike):
    """The JSON value of the file at ``path``: the text ``_json_text`` returns, parsed. A text that is no JSON raises
    ``json.JSONDecodeError`` naming the file, ``<path>: not JSON: <the error>``, its line, column, char and text the
    decoder's, so a caller that catches it or ``ValueError`` catches it as before. The seven readers of a whole JSON
    file parse by it (DESIGN 4.8 v1.977). From v1.979 an object that holds a name twice, at any depth, raises
    ``json.JSONDecodeError`` too, ``<path>: duplicate name <name> in one object`` at the first such name in the
    text's order, where v1.978 kept the name's last value (DESIGN 4.8 v1.979, row JSON1). From v1.1056 a text nested
    deeper than the decoder reads, whose ``RecursionError`` no ``except ValueError`` caught, raises ``ValueError``,
    ``<path>: not JSON: nested too deep``, with no place in the text, since the decoder gives none and the depth it
    gives up at differs by Python version (DESIGN 4.8 v1.1056, row JSON3). From v1.1060 a value it parsed that holds
    lists and objects more than 1,000 deep raises that ``ValueError`` too, by ``_too_deep``, since from 3.14 the
    decoder reads deeper than a reader's later steps do (DESIGN 4.8 v1.1060, row JSON5). From v1.1137 any other
    ``ValueError`` of the parse, on Python 3.10 to 3.14 an integer with more digits than
    ``sys.get_int_max_str_digits()`` allows, raises ``ValueError``, ``<path>: not JSON: <the error>``, the
    interpreter's words, which name no file (DESIGN 4.8 v1.1137, row JSON6)."""
    text = _json_text(path)
    try:
        value = json.loads(text, object_pairs_hook=_one_name_each)
    except json.JSONDecodeError as exc:  # review iter-572 must-fix 1, for every reader: name the file
        raise json.JSONDecodeError(f"{path}: not JSON: {exc.msg}", exc.doc, exc.pos) from None
    except _NameTwice:
        name, pos = _name_twice(text)
        raise json.JSONDecodeError(f"{path}: duplicate name {_shown(name)} in one object", text, pos) from None
    except RecursionError:  # DESIGN 4.8 v1.1056 (row JSON3): a text nested deeper than the decoder reads
        raise ValueError(f"{path}: not JSON: nested too deep") from None
    except ValueError as exc:  # DESIGN 4.8 v1.1137 (row JSON6): an integer past the interpreter's digits limit
        raise ValueError(f"{path}: not JSON: {exc}") from None
    if _too_deep(text, value):  # DESIGN 4.8 v1.1060 (row JSON5): deeper than a reader's later steps may read
        raise ValueError(f"{path}: not JSON: nested too deep")
    return value


def _workflow_tasks(tasks) -> Optional[Dict[str, Task]]:
    """``load_workflows``'s ``tasks`` (DESIGN 4.8 v1.1124): None, or a mapping whose ``items()``, read once, give
    ``str`` keys and ``Task`` values, each key equal to its task's ``name``, as 8.2 v1.1110 asks of a monitor's, in
    its words; returns the checked pairs as a ``dict``, which the step check reads."""
    if tasks is None:
        return None
    pairs = tuple(tasks.items()) if isinstance(tasks, collections.abc.Mapping) else None  # read once
    if pairs is None or not all(isinstance(key, str) and isinstance(task, Task) for key, task in pairs):
        raise ValueError(f"tasks must be None or a mapping of str to Task, got {type(tasks).__name__}")
    for key, task in pairs:
        if key != task.name:
            raise ValueError(f"tasks key {_shown(key)} is not its task's name {_shown(task.name)}")
    return dict(pairs)


def load_workflows(path: PathLike, tasks: Optional[Mapping[str, Task]] = None) -> Dict[str, Workflow]:
    """Load ``{"workflows": [...]}`` from JSON into a dict keyed by workflow id (DESIGN 4.8 v1.709).

    With ``tasks`` each step must name one of its keys; with None no step is checked. From v1.974 a byte that
    is no UTF-8 raises ``ValueError`` naming the file, by ``_json_text`` (DESIGN 4.8 v1.974), and from v1.977 a file
    that is no JSON raises ``json.JSONDecodeError``, that subclass of it, by ``_json_value`` (DESIGN 4.8 v1.977).
    From v1.1124 (DESIGN 4.8 v1.1124) ``tasks`` is None or a mapping of ``str`` to ``Task`` keyed by each task's
    name, read once by ``items()`` and checked before the file is read, else ``ValueError`` naming no file.
    """
    names = _workflow_tasks(tasks)  # DESIGN 4.8 v1.1124: the argument is checked before the file is read
    raw = _json_value(path)
    if not isinstance(raw, dict) or not isinstance(raw.get("workflows"), list):
        raise ValueError(f"{path}: expected an object with a 'workflows' list")
    workflows: Dict[str, Workflow] = {}
    for row in raw["workflows"]:
        if not isinstance(row, dict):
            raise ValueError(f"{path}: each workflow must be an object, got {_shown(row)}")
        unknown = sorted(set(row) - set(_WORKFLOW_FIELDS))
        if unknown:
            raise ValueError(f"{path}: unknown workflow fields {unknown}")
        missing = [key for key in _WORKFLOW_REQUIRED if key not in row]
        if missing:
            raise ValueError(f"{path}: workflow {_shown(row.get('id'))} lacks {missing}")
        try:
            workflow = Workflow(**row)
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from None
        if workflow.id in workflows:
            raise ValueError(f"{path}: duplicate workflow {_shown(workflow.id)}")
        if names is not None:
            for step in workflow.steps:
                if step not in names:  # DESIGN 4.8 v1.1124: the pairs checked, not the caller's mapping
                    raise ValueError(f"{path}: workflow {_shown(workflow.id)} step {_shown(step)} is not a task")
        workflows[workflow.id] = workflow
    return workflows
