"""In-process budgets: a USD limit per scope, held before each provider call (DESIGN 4.6), and request and
token limits per route over a sliding window, batch work held to a share of each (4.6 v1.786)."""

from __future__ import annotations

import itertools
import math
import threading
import time
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Deque, Dict, List, Optional, Sequence, Tuple, Union

from .registry import Registry
from .tasks import _json_value, _shown, _spaced_at

BUDGET_MODES = ("warn", "refuse", "downgrade")
BUDGET_WINDOWS = ("total", "day", "month")
WARN_SHARES = (0.5, 0.8, 1.0)
_FIELDS = ("name", "limit_usd", "mode", "window", "task", "tags", "strict")
OUTPUT_MAXIMUM_KEYS = ("max_tokens", "max_completion_tokens", "max_output_tokens")
_REQUIRED = ("name", "limit_usd", "mode")


def _amount(value, what: str) -> float:
    """``value`` as a float when it is an int or float, not a bool, finite and >= 0."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{what} must be a finite number >= 0, got {_shown(value)}")
    try:
        number = float(value)
    except OverflowError:
        raise ValueError(f"{what} must be a finite number >= 0, got {_shown(value)}") from None
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{what} must be a finite number >= 0, got {_shown(value)}")
    return number


def _plain(value) -> bool:
    """True for a ``str`` whose type is ``str`` itself, not empty and equal to its own ``str.strip()``: 4.2 v1.1106's
    form for a task's name, which a budget's ``task`` and each key and value of its ``tags`` follow (4.6 v1.1108), and
    from v1.1131 its ``name`` (4.6 v1.1131)."""
    return type(value) is str and bool(value) and value == value.strip()


def _typed_shown(value) -> str:
    """``value`` shown in a refusal of its form as 4.2 v1.1106 shows a task's name: tasks.py's ``_shown`` and, for a
    ``str`` subclass whose ``repr`` did not raise, `` of type <type>`` (4.6 v1.1108 for ``task``, v1.1131 for
    ``name``)."""
    shown = _shown(value)
    if (isinstance(value, str) and type(value) is not str
            and shown != f"a value of type {type(value).__name__} whose repr raised"):
        shown += f" of type {type(value).__name__}"
    return shown


def _tags_shown(tags) -> str:
    """``tags`` shown in a refusal of its form (DESIGN 7 v1.1109, 4.6 v1.1108): tasks.py's ``_shown`` of the
    mapping and, when its ``repr`` did not raise, `` with a key or value of type <type>`` for each ``str`` subclass
    among its keys and values, sorted and joined by ``, `` (review iter-1094 nit 1)."""
    shown = _shown(tags)
    if shown == f"a value of type {type(tags).__name__} whose repr raised":
        return shown
    types = sorted({type(x).__name__ for pair in tags.items() for x in pair
                    if isinstance(x, str) and type(x) is not str})
    return shown + (" with a key or value of type " + ", ".join(types) if types else "")


def _instant(at) -> datetime:
    """``at``, an ISO 8601 timestamp, as an aware UTC datetime; no offset reads as UTC (4.6)."""
    if not isinstance(at, str):
        raise ValueError(f"at must be None or an ISO 8601 timestamp str, got {_shown(at)}")
    text = at[:-1] + "+00:00" if at.endswith("Z") else at
    try:
        stamp = datetime.fromisoformat(text)
        if stamp.tzinfo is None:
            return stamp.replace(tzinfo=timezone.utc)
        return stamp.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise ValueError(f"at must be None or an ISO 8601 timestamp str, got {_shown(at)}") from None


@dataclass(frozen=True)
class Budget:
    """A spend limit in USD on the calls of one scope (DESIGN 4.6 v1.595).

    A call is in scope when ``task`` is None or its task, and its tags hold every pair of
    ``tags``. ``warn`` notes each first crossing of half, 80 percent and all of the limit;
    ``refuse`` raises :class:`BudgetExceeded` before a provider call whose estimate would take
    the spend and the holds of calls in flight over the limit; ``downgrade`` raises it too, and
    the executor moves the call to the next route entry that clears the bar (7 v1.596).
    ``window`` is ``total``, the ledger's whole life, ``day`` or ``month``, a UTC calendar day
    or month (4.6 v1.596). A ``strict`` budget, ``refuse`` or ``downgrade``, checks and holds each
    call's :func:`billing_bound` and refuses a call with none (4.6 v1.597). From v1.1108 ``task`` and each key and
    value of ``tags`` are a non-empty ``str`` of type ``str`` with no white space at either end (4.2 v1.1106), and a
    negative ``limit_usd`` is refused as 0 is. From v1.1131 ``name`` is in that form too, checked first, and every
    refused name has one message (4.6 v1.1131). From v1.1134 a ``task`` holds no white space right before or after an
    ``@`` either, as a task's name does (4.3 v1.1133), checked after its form (4.6 v1.1134).
    """

    name: str
    limit_usd: float
    mode: str
    window: str = "total"
    task: Optional[str] = None
    tags: Mapping[str, str] = field(default_factory=dict)
    strict: bool = False

    def __post_init__(self):
        if not _plain(self.name):  # 4.6 v1.1131: 4.2 v1.1106's form, every refused name in one message
            raise ValueError("budget name must be a non-empty string with no white space at either end, "
                             f"got {_typed_shown(self.name)}")
        value = self.limit_usd
        if (not isinstance(value, bool) and isinstance(value, (int, float)) and value < 0
                and (isinstance(value, int) or math.isfinite(value))):  # 4.6 v1.1108: in the words 0 is
            raise ValueError(f"budget {_shown(self.name)} limit_usd must be above 0, "
                             f"got {_shown(value)}")  # 7 v1.1109: by _shown, so -10**5000 names the budget
        limit = _amount(self.limit_usd, f"budget {_shown(self.name)} limit_usd")
        if limit <= 0:
            raise ValueError(f"budget {_shown(self.name)} limit_usd must be above 0, got {_shown(self.limit_usd)}")
        object.__setattr__(self, "limit_usd", limit)
        if self.mode not in BUDGET_MODES:
            raise ValueError(f"budget {_shown(self.name)} mode must be one of {BUDGET_MODES}, got {_shown(self.mode)}")
        if self.window not in BUDGET_WINDOWS:
            raise ValueError(f"budget {_shown(self.name)} window must be one of {BUDGET_WINDOWS}, "
                             f"got {_shown(self.window)}")
        if self.task is not None and not _plain(self.task):  # 4.6 v1.1108: 4.2 v1.1106's form
            raise ValueError(f"budget {_shown(self.name)} task must be None or a non-empty string with no white space "
                             f"at either end, got {_typed_shown(self.task)}")
        if self.task is not None and _spaced_at(self.task):  # 4.6 v1.1134: no Task is so named from 4.3 v1.1133
            raise ValueError(f"budget {_shown(self.name)} task must have no white space beside '@', "
                             f"got {_shown(self.task)}")
        if not isinstance(self.tags, Mapping) or not all(
                isinstance(key, str) and isinstance(value, str)
                for key, value in self.tags.items()):
            raise ValueError(f"budget {_shown(self.name)} tags must map str to str, "
                             f"got {_shown(self.tags)}")
        if not all(_plain(key) and _plain(value) for key, value in self.tags.items()):  # 4.6 v1.1108
            raise ValueError(f"budget {_shown(self.name)} tags keys and values must be non-empty strings with no white "
                             f"space at either end, got {_tags_shown(self.tags)}")  # 7 v1.1109
        object.__setattr__(self, "tags", dict(self.tags))
        if not isinstance(self.strict, bool):
            raise ValueError(f"budget {_shown(self.name)} strict must be a bool, got {_shown(self.strict)}")
        if self.strict and self.mode == "warn":
            raise ValueError(f"budget {_shown(self.name)} is strict, so its mode must be refuse or "
                             "downgrade: a warn budget refuses nothing")

    def applies(self, task: str, tags: Mapping[str, str]) -> bool:
        """True when a call of ``task`` with ``tags`` is in this budget's scope."""
        if self.task is not None and task != self.task:
            return False
        return all(key in tags and tags[key] == value for key, value in self.tags.items())


class BudgetExceeded(Exception):
    """A ``refuse`` or ``downgrade`` budget would be passed by the next provider call, not made.

    ``attempts`` and ``decision`` are the call's attempts before the refusal and its route,
    set by the executor (DESIGN 7 v1.595); ``()`` and None as ``reserve`` raises it.
    ``unbounded`` is True when a strict budget refused a call with no billing bound (4.6 v1.597).
    ``window`` is the label of the window its check read, None for a ``total`` budget (v1.598).
    ``deadline_cut``, ``()``, is what ``Executor.call``'s route loop sets on the pending downgrade refusal it
    raises after a whole-call deadline cut entries: the IDs of the entries not started, in route order (7 v1.877);
    the pair loop of ``Executor.call_pair`` and of ``Executor.call_delegated`` given a ``harness`` sets it on the
    one it raises after a deadline cut pairs: the IDs of the pairs not started, in route order (7 v1.899 and
    v1.901). ``health_moves``, ``()``, is what the handler of ``Executor.call``, of a hand-off given no
    ``harness`` and of a workflow step sets on the one leaving the call, right after ``attempts`` and
    ``decision``: a copy of each skip of the call so far, in route order, as ``AllModelsFailed`` holds them
    (7 v1.1120).
    """

    def __init__(self, budget: Budget, spent_usd: float, held_usd: float,
                 estimate_usd: float, model: Optional[str], unbounded: bool = False,
                 window: Optional[str] = None):
        if unbounded:
            message = (f"budget {_shown(budget.name)} ({_shown(budget.limit_usd)} USD) is strict and refuses "
                       f"a call of {_shown(model)}, whose billing has no bound: {_shown(spent_usd)} spent, "
                       f"{_shown(held_usd)} held by calls in flight")
        else:
            message = (f"budget {_shown(budget.name)} ({_shown(budget.limit_usd)} USD) refuses a call of "
                       f"{_shown(model)}: {_shown(spent_usd)} spent, {_shown(held_usd)} held by calls in flight, "
                       f"{_shown(estimate_usd)} estimated for this one")
        super().__init__(message)
        self.unbounded = unbounded
        self.budget = budget
        self.spent_usd = spent_usd
        self.held_usd = held_usd
        self.estimate_usd = estimate_usd
        self.model = model
        self.window = window
        self.attempts: tuple = ()
        self.decision = None
        self.deadline_cut: tuple = ()  # 7 v1.877, v1.899: the entries or pairs cut, which the route or pair loop sets
        self.health_moves: tuple = ()  # 7 v1.1120: the call's health skips, which Executor._execute's handler sets


@dataclass(frozen=True)
class _Hold:
    key: int


_Slot = Tuple[str, Optional[str]]  # a budget's name and its window's label, None for total


class BudgetLedger:
    """Each budget's settled spend per window and the holds of calls in flight, under one lock.

    A ``day`` or ``month`` budget reads its window from the ``at`` its methods take, an ISO 8601
    timestamp (the current UTC time when None); a ``total`` budget has one window (4.6 v1.596).
    """

    def __init__(self, budgets: Sequence[Budget] = ()):
        if not isinstance(budgets, (list, tuple)):
            raise ValueError(f"budgets must be a list or tuple of Budget, "
                             f"got {type(budgets).__name__}")
        names = set()
        for budget in budgets:
            if not isinstance(budget, Budget):
                raise ValueError(f"budgets must hold Budget objects, got {_shown(budget)}")
            if budget.name in names:
                raise ValueError(f"budget name {_shown(budget.name)} is repeated")
            names.add(budget.name)
        self._budgets: Tuple[Budget, ...] = tuple(budgets)
        self._by_name = {budget.name: budget for budget in self._budgets}
        self._lock = threading.Lock()
        self._spent: Dict[_Slot, float] = {}
        self._holds: Dict[int, Tuple[Tuple[_Slot, float], ...]] = {}  # each slot and its amount
        self._keys = itertools.count()
        self._fired: Dict[_Slot, set] = {}
        self._events: List[dict] = []

    @property
    def budgets(self) -> Tuple[Budget, ...]:
        return self._budgets

    @property
    def events(self) -> Tuple[dict, ...]:
        with self._lock:
            return tuple(dict(event) for event in self._events)

    def _known(self, name: str) -> None:
        if name not in self._by_name:
            raise ValueError(f"no budget named {_shown(name)}")

    @staticmethod
    def _slots(budgets: Sequence[Budget], at) -> Tuple[_Slot, ...]:
        """Each budget's name and the label of its window that holds ``at`` (4.6 v1.596)."""
        instant = None if at is None else _instant(at)
        slots = []
        for budget in budgets:
            if budget.window == "total":
                slots.append((budget.name, None))
                continue
            if instant is None:
                instant = datetime.now(timezone.utc)
            label = f"{instant.year:04d}-{instant.month:02d}"
            if budget.window == "day":
                label += f"-{instant.day:02d}"
            slots.append((budget.name, label))
        return tuple(slots)

    def spent_usd(self, name: str, at: Optional[str] = None) -> float:
        """The settled spend of ``name``'s window that holds ``at``."""
        self._known(name)
        [slot] = self._slots([self._by_name[name]], at)
        with self._lock:
            return self._spent.get(slot, 0.0)

    def held_usd(self, name: str, at: Optional[str] = None) -> float:
        """The live holds of ``name``'s window that holds ``at``."""
        self._known(name)
        [slot] = self._slots([self._by_name[name]], at)
        with self._lock:
            return self._held(slot)

    def _held(self, slot: _Slot) -> float:
        return math.fsum(amount for pairs in self._holds.values()
                         for held, amount in pairs if held == slot)

    def reserve(self, task: str, tags: Mapping[str, str], estimate_usd: float,
                model: Optional[str] = None, at: Optional[str] = None,
                bound_usd: Optional[float] = None) -> _Hold:
        """Hold ``estimate_usd`` on every budget that applies, or raise :class:`BudgetExceeded`.

        ``refuse`` budgets are checked first, then ``downgrade`` ones, each in the ledger's order.
        A strict budget checks and holds ``bound_usd`` instead, refusing when it is None (v1.597).
        """
        estimate = _amount(estimate_usd, "estimate_usd")
        bound = None if bound_usd is None else _amount(bound_usd, "bound_usd")
        with self._lock:
            scope = [budget for budget in self._budgets if budget.applies(task, tags)]
            slots = self._slots(scope, at)
            for mode in ("refuse", "downgrade"):
                for budget, slot in zip(scope, slots):
                    if budget.mode != mode:
                        continue
                    spent, held = self._spent.get(slot, 0.0), self._held(slot)
                    if budget.strict and bound is None:
                        raise BudgetExceeded(budget, spent, held, estimate, model, unbounded=True,
                                             window=slot[1])
                    amount = bound if budget.strict else estimate
                    if spent + held + amount > budget.limit_usd:
                        raise BudgetExceeded(budget, spent, held, amount, model, window=slot[1])
            key = next(self._keys)
            self._holds[key] = tuple((slot, bound if budget.strict else estimate)
                                     for budget, slot in zip(scope, slots))
            return _Hold(key)

    def settle(self, hold: _Hold, cost_usd: float) -> Tuple[dict, ...]:
        """Release ``hold`` and add ``cost_usd`` to each budget it was held on, in its window;
        the warn events the add appended, each a new dict (4.6 v1.598)."""
        cost = _amount(cost_usd, "cost_usd")
        with self._lock:
            return self._add(tuple(slot for slot, _ in self._release(hold)), cost)

    def settle_unpriced(self, hold: _Hold) -> Tuple[dict, ...]:
        """Release ``hold`` of a call whose cost is not known: a strict budget adds the bound it
        held and any other 0.0, in the hold's window (4.6 v1.597); its warn events (v1.598)."""
        with self._lock:
            events: Tuple[dict, ...] = ()
            for slot, amount in self._release(hold):
                events += self._add((slot,), amount if self._by_name[slot[0]].strict else 0.0)
            return events

    def _release(self, hold: _Hold) -> Tuple[Tuple[_Slot, float], ...]:
        entry = self._holds.pop(hold.key, None) if isinstance(hold, _Hold) else None
        if entry is None:
            raise ValueError("this hold is settled already or was never reserved here")
        return entry

    def charge(self, task: str, tags: Mapping[str, str], cost_usd: float,
               at: Optional[str] = None) -> Tuple[dict, ...]:
        """Add a cost spent without a hold to each budget that applies, in the window that holds
        ``at``; never refuses. Returns the warn events the add appended (v1.598)."""
        cost = _amount(cost_usd, "cost_usd")
        with self._lock:
            return self._add(self._slots([b for b in self._budgets if b.applies(task, tags)], at),
                             cost)

    def _add(self, slots: Tuple[_Slot, ...], cost: float) -> Tuple[dict, ...]:
        start = len(self._events)
        for slot in slots:
            spent = self._spent.get(slot, 0.0) + cost
            self._spent[slot] = spent
            name, label = slot
            budget = self._by_name[name]
            if budget.mode != "warn":
                continue
            fired = self._fired.setdefault(slot, set())
            for share in WARN_SHARES:
                if share not in fired and spent >= share * budget.limit_usd:
                    fired.add(share)
                    event = {"budget": name, "share": share, "spent_usd": spent,
                             "limit_usd": budget.limit_usd}
                    if label is not None:  # 4.6 v1.596: a day or month budget's window
                        event["window"] = label
                    self._events.append(event)
        return tuple(dict(event) for event in self._events[start:])


def billing_bound(model) -> Optional[float]:
    """The most one call of ``model`` can cost by ``Model.cost``, or None with no output maximum.

    The largest of the ``max_tokens``, ``max_completion_tokens`` and ``max_output_tokens`` its
    ``provider_options`` hold, each an int >= 1, caps the output, and the context window less it
    the input; the bound is the largest cost at that output over the input and each price tier
    threshold under it, the input all uncached, all cached reads or all cache writes (4.6 v1.597).
    """
    options = model.provider_options
    caps = [options[key] for key in OUTPUT_MAXIMUM_KEYS if key in options]
    if not caps or not all(type(cap) is int and cap >= 1 for cap in caps):
        return None
    out = max(caps)
    top = max(model.context_window - out, 0)
    inputs = sorted({top, *(tier.above_input_tokens for tier in model.price_tiers
                            if tier.above_input_tokens < top)})
    return max(cost for size in inputs for cost in (
        model.cost(size, out), model.cost(size, out, cached_input_tokens=size),
        model.cost(size, out, cache_write_tokens=size)))


def load_budgets(path: Union[str, Path]) -> Tuple[Budget, ...]:
    """Read ``{"budgets": [{field: value, ...}, ...]}`` into budgets (DESIGN 4.6 v1.595 and v1.597).

    Each refused budget row, and a repeated name, names the file (DESIGN 4.6 v1.1138): a ``ValueError`` from
    ``Budget(...)`` or ``BudgetLedger(...)`` is raised again as ``<path>: <words>``, the refusal its cause.
    """
    data = _json_value(path)
    if not isinstance(data, dict) or not isinstance(data.get("budgets"), list):
        raise ValueError(f"{path}: expected an object with a 'budgets' list")
    budgets = []
    for row in data["budgets"]:
        if not isinstance(row, dict):
            raise ValueError(f"{path}: each budget must be an object, got {_shown(row)}")
        unknown = sorted(set(row) - set(_FIELDS))
        missing = [name for name in _REQUIRED if name not in row]
        if unknown or missing:
            raise ValueError(f"{path}: budget {_shown(row.get('name'))} has unknown keys {unknown} "
                             f"or lacks {missing}")
        try:
            budgets.append(Budget(**row))
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc  # DESIGN 4.6 v1.1138: the file first, the words kept
    try:
        BudgetLedger(budgets)  # a repeated name raises ValueError
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc  # DESIGN 4.6 v1.1138
    return tuple(budgets)


RATE_LIMIT_KEYS = ("rpm_limit", "tpm_limit")
MAX_RATE_LIMIT = 2 ** 53  # a limit is a float with no lost digit, and batch_share times it cannot overflow (v1.787)


class RateLimited(Exception):
    """A reservation would pass a route's request or token limit, or batch work's share of one (4.6 v1.786).

    ``limit`` is ``"rpm_limit"`` or ``"tpm_limit"``; ``batch`` is True when the batch share refused it;
    ``used`` is the window's count the check read and ``allowed`` the limit, or the share of it, it passes.
    ``attempts``, ``()``, ``decision``, None, and ``throttle_moves``, ``()``, are what ``Executor.call`` sets on
    the one it raises when its last entry tried is refused: the call's attempts, its decision, and a copy of each
    entry the limiter refused in the call, in order (7 v1.793). ``run``, None, is what ``Executor.call_workflow``
    sets on the one it raises when a step's last entry tried is refused: the run so far (7 v1.798).
    ``until`` is None, or, on the one a close raises, with ``limit`` ``"closed"``, ``batch`` False and ``used``
    and ``allowed`` None, the clock time the close ends (4.6 v1.811). ``call_id``, None, is what each call method
    sets on the one it raises when its last entry or pair tried is refused: that call's ID, the one its records
    carry, a workflow step's own (7 v1.813). ``deadline_cut``, ``()``, is what ``Executor.call``'s route loop sets
    on the last refusal it raises after a whole-call deadline cut entries: the IDs of the entries not started, in
    route order (7 v1.877); the pair loop of ``Executor.call_pair`` and of ``Executor.call_delegated`` given a
    ``harness`` sets it on the one it raises after a deadline cut pairs: the IDs of the pairs not started, in
    route order (7 v1.899 and v1.901). ``health_moves``, ``()``, is what that route loop sets on the one it
    raises after a health rule skipped entries of the call: a copy of each skip, in route order, as
    ``AllModelsFailed`` holds them (7 v1.1103).
    """

    def __init__(self, model: str, limit: str, batch: bool, used: Optional[int], allowed: Optional[float], *,
                 until: Optional[float] = None):
        if until is not None:  # 4.6 v1.811: a close, not a window, refused it
            super().__init__(f"{_shown(model)} is closed until {_shown(until)} on the limiter's clock")
        else:
            scope = "batch share of its " if batch else ""
            super().__init__(f"{_shown(model)} would pass the {scope}{limit}: {_shown(used)} used of "
                             f"{_shown(allowed)} in the window")
        self.model = model
        self.limit = limit
        self.batch = batch
        self.used = used
        self.allowed = allowed
        self.attempts: tuple = ()  # 7 v1.793: as BudgetExceeded has them, until .call sets them
        self.decision = None
        self.throttle_moves: tuple = ()
        self.run = None  # 7 v1.798: the run so far, which .call_workflow sets
        self.until = until  # 4.6 v1.811
        self.call_id: Optional[str] = None  # 7 v1.813: the refused call's ID, which a call method sets
        self.deadline_cut: tuple = ()  # 7 v1.877, v1.899: the entries or pairs cut, which the route or pair loop sets
        self.health_moves: tuple = ()  # 7 v1.1103: the health rule's skips, which the route loop sets


def _count(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _real(value) -> bool:
    # an int is compared as it is: float(10**400) would raise OverflowError (v1.787, row T80)
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and (isinstance(value, int) or math.isfinite(value)))


def _close_span(value, name: str) -> float:
    """``close_s`` or ``max_close_s``: an int or float, never a bool, at least 0 and finite as a float (4.6 v1.811)."""
    if _real(value) and value >= 0:
        try:
            return float(value)
        except OverflowError:
            pass
    raise ValueError(f"{name} must be a number of at least 0 that is finite as a float, got {_shown(value)}")


class RateLimiter:
    """Each route's reservations over a sliding window, under one lock; it never sleeps (DESIGN 4.6 v1.786).

    A reservation that would pass a route's ``rpm_limit`` or ``tpm_limit``, or with ``batch`` True
    ``batch_share`` of either, raises ``RateLimited`` and counts nothing, so batch work never takes more
    than its share of a limit in a window and online work keeps the rest. ``from_registry`` builds one from
    the models of a ``Registry`` that state ``rpm_limit`` or ``tpm_limit``, a variant counting in its base's
    window (4.6 v1.789). Each window's tokens, batch requests and batch tokens are running sums, added to as a
    reservation is counted and taken from as the window prunes it, so no read walks a window (4.6 v1.796).
    ``close`` closes a model until a clock time, a reservation of it refused until then, as a caller does when
    its provider answers 429 (4.6 v1.811). :meth:`reserve_all` reserves several models at once, all or none, as a
    pair's root and leaf need (4.6 v1.816). From 4.6 v1.1195 a ``limits`` key with white space at either end is
    refused, the form 4.1 v1.1193 gives a model's ``id``. From 4.6 v1.1199 :meth:`reserve`, :meth:`reserve_all`,
    :meth:`close` and :meth:`counts` refuse a ``model`` with white space at either end too.
    """

    def __init__(self, limits: Mapping[str, Mapping[str, int]], batch_share: float = 0.5,
                 window_s: float = 60.0, clock=None, *, close_s: float = 60.0, max_close_s: float = 300.0):
        if not isinstance(limits, Mapping):
            raise ValueError(f"limits must be a mapping of model ID to its limits, got {type(limits).__name__}")
        copied: Dict[str, Dict[str, int]] = {}
        for model, row in limits.items():
            if not isinstance(model, str) or not model:
                raise ValueError(f"a limits key must be a non-empty model ID, got {_shown(model)}")
            if model != model.strip():  # DESIGN 4.6 v1.1195: 4.1 v1.1193's form for a model's id
                raise ValueError("a limits key must be a non-empty model ID with no white space at either end, "
                                 f"got {_shown(model)}")
            if not isinstance(row, Mapping) or not row:
                raise ValueError(f"the limits of {_shown(model)} must be a non-empty mapping, got {_shown(row)}")
            for key, value in row.items():
                if key not in RATE_LIMIT_KEYS:
                    raise ValueError(f"the limits of {_shown(model)} hold an unknown key {_shown(key)}")
                if not _count(value) or not 1 <= value <= MAX_RATE_LIMIT:
                    raise ValueError(f"{key} of {_shown(model)} must be an int from 1 to 2**53, got {_shown(value)}")
            copied[model] = dict(row)
        if not _real(batch_share) or not 0 <= batch_share <= 1:
            raise ValueError(f"batch_share must be a number from 0 to 1, got {_shown(batch_share)}")
        if not _real(window_s) or window_s <= 0:
            raise ValueError(f"window_s must be a finite number above 0, got {_shown(window_s)}")
        if clock is not None and not callable(clock):
            raise ValueError(f"clock must be None or a callable that returns seconds, got {_shown(clock)}")
        self._close_s = _close_span(close_s, "close_s")  # 4.6 v1.811
        self._max_close_s = _close_span(max_close_s, "max_close_s")
        self._limits = copied
        self._batch_share = batch_share
        self._window_s = window_s
        self._clock = time.monotonic if clock is None else clock
        self._lock = threading.Lock()
        self._window: Dict[str, Deque[Tuple[float, int, bool]]] = {model: deque() for model in copied}
        # each window's tokens, batch requests and batch tokens (v1.796)
        self._sums: Dict[str, List[int]] = {model: [0, 0, 0] for model in copied}
        self._keys: Dict[str, str] = {model: model for model in copied}  # a route ID to its window (v1.789)
        self._bases: Dict[str, str] = {}  # 4.6 v1.811: under from_registry, each model ID to its base_id
        self._closed: Dict[str, float] = {}  # 4.6 v1.811: a close key to the clock time its close ends

    @classmethod
    def from_registry(cls, registry: Registry, batch_share: float = 0.5, window_s: float = 60.0,
                      clock=None, *, close_s: float = 60.0, max_close_s: float = 300.0) -> "RateLimiter":
        """A limiter at the limits of each model of ``registry`` that states either, a variant counting in
        the one window of its ``base_id``, as the library assumes its provider counts both as one model's calls
        (4.6 v1.789). Every model of a ``base_id`` must state the limits of its first, ``{}`` for none, else this
        raises ``ValueError`` (4.6 v1.790 and v1.791). Every model of ``registry``, one that states no limit
        included, closes in the window of its ``base_id`` (4.6 v1.811)."""
        if not isinstance(registry, Registry):
            raise ValueError(f"registry must be a Registry, got {type(registry).__name__}")
        limits: Dict[str, Dict[str, int]] = {}
        first: Dict[str, Tuple[str, Dict[str, int]]] = {}  # a base_id to its first model and that model's limits
        keys: Dict[str, str] = {}
        for model in registry.models:
            row = {name: getattr(model, name) for name in RATE_LIMIT_KEYS if getattr(model, name) is not None}
            key = model.base_id
            first_id, first_row = first.setdefault(key, (model.id, row))
            if first_row != row:  # one that states neither, `{}`, differs from one that states either (v1.790)
                raise ValueError(f"{_shown(first_id)} and {_shown(model.id)} count in the one window of {_shown(key)} "
                                 f"but state different limits, {_shown(first_row)} and {_shown(row)}")
            if row:
                limits[key] = row
                keys[model.id] = key
        limiter = cls(limits, batch_share=batch_share, window_s=window_s, clock=clock, close_s=close_s,
                      max_close_s=max_close_s)
        limiter._keys = keys
        limiter._bases = {model.id: model.base_id for model in registry.models}
        return limiter

    def _totals(self, model: str, now: float) -> Tuple[int, int, int, int]:
        """The window's requests, tokens, batch requests and batch tokens at ``now``, once it has pruned from its
        oldest end each reservation that ``now - t < window_s`` leaves out (4.6 v1.786, sums v1.796)."""
        window, sums = self._window[model], self._sums[model]
        while window and not now - window[0][0] < self._window_s:
            _, tokens, batch = window.popleft()
            sums[0] -= tokens
            if batch:
                sums[1] -= 1
                sums[2] -= tokens
        return len(window), sums[0], sums[1], sums[2]

    def close(self, model: str, seconds=None) -> float:
        """Close ``model`` until ``clock() + min(seconds, max_close_s)``, ``seconds`` None read as ``close_s``,
        and return that end, or a later one a close in force already names, so a close never shortens another.
        A model closes in the window it counts in, under ``from_registry`` its ``base_id``'s whether or not it
        states a limit, and any other ID under itself, which the models whose ``base_id`` it is share;
        ``reserve`` refuses it until the end (DESIGN 4.6 v1.811)."""
        self._checked_model(model)
        if seconds is not None and (not _real(seconds) or seconds < 0):
            raise ValueError(f"seconds must be None or a finite number of at least 0, got {_shown(seconds)}")
        # an int is compared as it is, so one too large for a float is capped, never converted first
        span = float(min(self._close_s if seconds is None else seconds, self._max_close_s))
        key = self._bases.get(model, model)
        with self._lock:
            until = self._clock() + span
            held = self._closed.get(key)
            if held is not None and held > until:
                until = held
            self._closed[key] = until
        return until

    def _refuse_closed(self, model: str, now: float) -> None:
        """Under the lock: raise the ``RateLimited`` of a close while ``now`` is before its end, else end it
        (4.6 v1.811)."""
        key = self._bases.get(model, model)
        until = self._closed.get(key)
        if until is None:
            return None
        if now < until:
            raise RateLimited(model, "closed", False, None, None, until=until)
        del self._closed[key]
        return None

    @staticmethod
    def _checked_model(model) -> None:
        if not isinstance(model, str):
            raise ValueError(f"model must be a str, got {_shown(model)}")
        if model != model.strip():  # DESIGN 4.6 v1.1199: v1.1195's form for a limits key
            raise ValueError(f"model must be a str with no white space at either end, got {_shown(model)}")

    @staticmethod
    def _checked(model, tokens) -> None:
        RateLimiter._checked_model(model)
        if not _count(tokens) or tokens < 0:
            raise ValueError(f"tokens must be an int >= 0, got {_shown(tokens)}")

    def reserve(self, model: str, tokens: int, *, batch: bool = False) -> None:
        self._checked(model, tokens)
        if not isinstance(batch, bool):
            raise ValueError(f"batch must be a bool, got {_shown(batch)}")
        return self._admit(((model, tokens),), batch)

    def reserve_all(self, reservations, *, batch: bool = False) -> None:
        """Reserve each ``(model, tokens)`` pair of ``reservations``, a non-empty list or tuple, all or none: under
        the one lock each is checked as :meth:`reserve` checks one at a single clock read, its close first and then
        its window with the earlier pairs of the same window added, and the first check that fails raises the
        ``RateLimited`` the calls in turn would raise and counts nothing for any pair (DESIGN 4.6 v1.816)."""
        if not isinstance(reservations, (list, tuple)) or not reservations:
            raise ValueError("reservations must be a non-empty list or tuple of (model, tokens) pairs, "
                             f"got {_shown(reservations)}")
        pairs = []
        for pair in reservations:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise ValueError(f"each reservation must be a (model, tokens) pair, got {_shown(pair)}")
            self._checked(*pair)
            pairs.append((pair[0], pair[1]))
        if not isinstance(batch, bool):
            raise ValueError(f"batch must be a bool, got {_shown(batch)}")
        return self._admit(tuple(pairs), batch)

    def _admit(self, pairs, batch: bool) -> None:
        """Check every pair in order at one ``clock()`` read and count all of them, or raise the first refusal and
        count none (4.6 v1.786, close v1.811, several pairs v1.816)."""
        keyed = [(model, tokens, self._keys.get(model)) for model, tokens in pairs]
        if not self._closed and all(key is None for _, _, key in keyed):
            return None  # 4.6 v1.811: with no close held, a model limits lacks reads no clock
        share = self._batch_share
        with self._lock:
            now = self._clock()
            added: Dict[str, List[int]] = {}  # 4.6 v1.816: each window's requests and tokens of the earlier pairs
            for model, tokens, key in keyed:
                self._refuse_closed(model, now)  # 4.6 v1.811: before any window check
                if key is None:
                    continue
                row = self._limits[key]
                rpm, tpm = row.get("rpm_limit"), row.get("tpm_limit")
                n, k, nb, kb = self._totals(key, now)
                more = added.setdefault(key, [0, 0, 0, 0])
                n, k, nb, kb = n + more[0], k + more[1], nb + more[2], kb + more[3]
                checks = [("rpm_limit", False, n, 1, rpm), ("tpm_limit", False, k, tokens, tpm)]
                if batch:
                    checks += [("rpm_limit", True, nb, 1, None if rpm is None else share * rpm),
                               ("tpm_limit", True, kb, tokens, None if tpm is None else share * tpm)]
                for limit, by_share, used, adding, allowed in checks:
                    if allowed is not None and used + adding > allowed:
                        raise RateLimited(model, limit, by_share, used, float(allowed))
                more[0] += 1
                more[1] += tokens
                if batch:
                    more[2] += 1
                    more[3] += tokens
            for _, tokens, key in keyed:
                if key is None:
                    continue
                self._window[key].append((now, tokens, batch))
                sums = self._sums[key]
                sums[0] += tokens
                if batch:
                    sums[1] += 1
                    sums[2] += tokens
        return None

    def counts(self, model: str) -> Dict[str, int]:
        self._checked_model(model)
        key = self._keys.get(model)
        if key is None:
            raise ValueError(f"no limits for model {_shown(model)}")
        with self._lock:
            n, k, nb, kb = self._totals(key, self._clock())
        return {"requests": n, "tokens": k, "batch_requests": nb, "batch_tokens": kb}
