"""Run a routed call with fallback, timing, validation and per-attempt logging."""

from __future__ import annotations

import copy
import inspect
import json
import math
import operator
import random as _random
import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from .budget import BudgetExceeded, BudgetLedger, RateLimited, RateLimiter, _instant, _plain, _tags_shown, billing_bound
from .delegation import DELEGATE, INLINE, DelegationDecision
from .procedures import Procedure
from .providers import Provider, ProviderError, _seconds
from .router import (NoModelClearsBar, Policy, RouteDecision, Router, WorkflowDecision, _check_pin,
                     _check_prompt_tokens, _exclusions)
from .stats import _SIDE_TOTALS
from .tasks import _MAX_TOKENS, Workflow


@dataclass(frozen=True)
class Attempt:
    """One provider call within a routed call.

    ``cached_input_tokens`` and ``cache_write_tokens`` are its completion's counts, ``None`` when
    the provider gave none and on an error or a procedure's closing attempt (DESIGN 7 v1.589).
    """

    model: str
    outcome: str
    error: Optional[str]
    latency_ms: float
    input_tokens: int
    output_tokens: int
    cost_usd: float
    cached_input_tokens: Optional[int] = None
    cache_write_tokens: Optional[int] = None


@dataclass(frozen=True)
class CallResult:
    """The accepted response of a routed call and every attempt that led to it."""

    call_id: str
    text: str
    model: str
    attempts: Tuple[Attempt, ...]
    decision: RouteDecision


class AllModelsFailed(Exception):
    """Every routed model errored or failed validation; see ``.attempts``. ``.health_moves`` holds each route entry
    a health rule skipped, ``()`` with none (DESIGN 7 v1.836). ``.deadline_cut`` holds the IDs of the route entries
    a whole-call deadline left unstarted, in route order, ``()`` with none (DESIGN 7 v1.876): ``Executor.call``'s
    route loop sets it, and the pair loop of ``Executor.call_pair`` and of ``Executor.call_delegated`` given a
    ``harness`` sets it to the pairs not started (DESIGN 7 v1.899 and v1.901)."""

    def __init__(self, message: str, attempts: Tuple[Attempt, ...], decision: RouteDecision):
        super().__init__(message)
        self.attempts = attempts
        self.decision = decision
        self.health_moves: tuple = ()  # DESIGN 7 v1.836: set by the route loop that skipped them
        self.deadline_cut: tuple = ()  # DESIGN 7 v1.876 and v1.899: set by the route or pair loop that cut them


@dataclass(frozen=True)
class WorkflowRun:
    """One run of a picked combination of step routes (DESIGN 7 v1.732).

    ``routes`` is the chosen combination's ``(step, route)`` pairs, every one, but that from v1.735 a step
    that returned names the route that answered it, its own or a fallback (DESIGN 7 v1.735); ``results`` the
    :class:`CallResult` of each step that returned, in order; ``cost_usd`` the ``math.fsum`` of every
    attempt's cost, a failed step's included; ``failed_step`` and ``error`` the step whose
    :class:`AllModelsFailed` ended the run and that exception, or from v1.798 the step a rate limiter refused and
    its :class:`RateLimited`, on the run that ``.call_workflow`` raises it with as its ``.run`` (DESIGN 7 v1.798),
    else None.
    """

    workflow: str
    run_id: str
    routes: Tuple[Tuple[str, str], ...]
    results: Tuple[CallResult, ...]
    cost_usd: float
    failed_step: Optional[str] = None
    error: Optional[Exception] = None  # DESIGN 7 v1.798: an AllModelsFailed, or a RateLimited on its .run

    def run_line(self, correct: bool, *, item: Optional[str] = None) -> dict:
        """The v1.710 run line for the caller's end-to-end check ``correct``, a new dict each call.

        ``correct`` must be a bool, and True on a run that failed at a step raises ``ValueError``, so
        the run counts against its combination (DESIGN 7 v1.732). ``item``, the ID of the input the run
        answered, is None or a non-empty str, checked after ``correct``; given, it is the line's last key,
        which ``pair_workflow_outcomes`` pairs on, and a line without it keeps its four keys (DESIGN 7 v1.744).
        """
        if not isinstance(correct, bool):
            raise ValueError(f"correct must be a bool, got {_shown(correct)}")
        if correct and self.failed_step is not None:
            raise ValueError(f"run {_shown(self.run_id)} failed at step {_shown(self.failed_step)}, so it cannot pass")
        if item is not None and (not isinstance(item, str) or not item):
            raise ValueError(f"item must be None or a non-empty str, got {_shown(item)}")
        line = {"workflow": self.workflow,
                "routes": [{"step": step, "route": route} for step, route in self.routes],
                "correct": correct, "cost_usd": self.cost_usd}
        if item is not None:
            line["item"] = item
        return line


def estimate_prompt_tokens(messages: Iterable[Mapping], chars_per_token: float = 4.0) -> int:
    """Estimate the tokens of a request's messages as characters / ``chars_per_token``, rounded up.

    Counts every message's string ``content`` and the ``text`` of each ``{"type": "text"}`` part of a list
    ``content``, a message or a part being any mapping, a ``dict`` or not (DESIGN 7 v1.1176); any other part or
    content adds 0 (DESIGN 7 v1.507).
    A rough heuristic for English text that under-counts code and non-Latin scripts: a caller
    with a tokenizer should pass the real count as ``prompt_tokens``. Raises ``ValueError``
    unless ``chars_per_token`` is a finite number above 0 that is not a bool, and then unless
    ``messages`` is an iterable of mappings (a list, tuple or generator), not a ``str``,
    ``bytes``, ``bytearray`` or one mapping, naming its type or its first bad item (DESIGN 7 v1.1144).
    """
    if isinstance(chars_per_token, bool) or not isinstance(chars_per_token, (int, float)) \
            or (isinstance(chars_per_token, float) and not math.isfinite(chars_per_token)) \
            or chars_per_token <= 0:
        raise ValueError(f"chars_per_token must be a finite number above 0, "
                         f"got {_shown(chars_per_token)}")
    return _count_prompt_tokens(_check_estimate_messages(messages), chars_per_token)


def _check_estimate_messages(messages) -> list:
    """Return ``messages`` as a list once every item is a mapping, else raise ``ValueError`` (DESIGN 7 v1.1144):
    a ``str``, ``bytes``, ``bytearray``, mapping or non-iterable is refused whole, naming its type, and the first
    item that is no mapping by its index, in ``.call``'s item words (v1.1076), a generator read up to that item."""
    if isinstance(messages, (str, bytes, bytearray, Mapping)):
        items = None
    else:
        try:
            items = iter(messages)
        except TypeError:
            items = None
    if items is None:
        raise ValueError(f"messages must be an iterable of mappings, got {type(messages).__name__}")
    checked = []
    for index, message in enumerate(items):
        if not isinstance(message, Mapping):
            raise ValueError(f"messages item {index} must be a mapping, got {type(message).__name__}")
        checked.append(message)
    return checked


def _count_prompt_tokens(messages, chars_per_token: float = 4.0) -> int:
    """v1.507's count, unchecked (DESIGN 7 v1.1144), a mapping read as a ``dict`` (v1.1176): the executor's own
    estimates, whose messages its entry points checked (v1.1076) or a procedure handle's ``fn`` built, read it."""
    chars = 0
    for message in messages:
        if not isinstance(message, Mapping):
            continue
        content = message.get("content")
        if isinstance(content, str):
            chars += len(content)
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, Mapping) and part.get("type") == "text" \
                        and isinstance(part.get("text"), str):
                    chars += len(part["text"])
    return math.ceil(chars / chars_per_token)


def _utc_now() -> str:
    stamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    return stamp.replace("+00:00", "Z")


def _new_id() -> str:
    return uuid.uuid4().hex


def _stamp(value) -> str:
    """DESIGN 7 v1.1088: a value ``now`` returned, taken when 4.6 reads it as a budget's ``at``, an ISO 8601
    timestamp ``str``; else a ``ValueError`` naming ``now``, raised where the executor read it."""
    try:
        _instant(value)
    except ValueError:
        raise ValueError(f"now must return an ISO 8601 timestamp str, got {_shown(value)}") from None
    return value


def _call_id(value) -> str:
    """DESIGN 7 v1.1088: a value ``id_factory`` returned, taken when it is a non-empty ``str``, as v1.697 takes a
    ``session_id``; else a ``ValueError`` naming ``id_factory``, raised when the call starts."""
    if not isinstance(value, str) or not value:
        raise ValueError(f"id_factory must return a non-empty str, got {_shown(value)}")
    return value


def _clock_read(value):
    """DESIGN 7 v1.1089: a value ``clock`` returned, taken when it is an ``int`` or ``float`` that is not a ``bool``,
    NaN and the infinities among them, which v1.937 floors as a latency; else a ``ValueError`` naming ``clock`` and
    the value's type, raised where the executor read it."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    raise ValueError(f"clock must return an int or float that is not a bool, got {type(value).__name__}")


def _check_executor(router, provider, monitor, clock, now, id_factory) -> None:
    """DESIGN 7 v1.1085: refuse, in argument order, each of ``Executor``'s first six arguments that the executor
    could not use, so an executor given one of these values fails when it is built, not after a paid provider call. ``router``
    by ``isinstance``, since the executor reads several of its parts; ``provider`` and ``monitor`` by the one method
    the executor calls on each, a class refused as v1.873 refuses one, and a ``provider`` of None taken for an
    executor that only logs modes by ``.record_mode``; ``clock``, ``now`` and ``id_factory`` by
    ``callable`` alone, since calling one here would move a fake clock or an ID sequence the caller steps."""
    if not isinstance(router, Router):
        raise ValueError(f"router must be a Router, got {type(router).__name__}")
    if provider is not None and (isinstance(provider, type) or not callable(getattr(provider, "complete", None))):
        raise ValueError(f"provider must be None or an object with a callable complete, got {type(provider).__name__}")
    if monitor is not None and (isinstance(monitor, type) or not callable(getattr(monitor, "record", None))):
        raise ValueError(f"monitor must be None or an object with a callable record, got {type(monitor).__name__}")
    if not callable(clock):
        raise ValueError(f"clock must be a callable, got {type(clock).__name__}")
    if now is not None and not callable(now):
        raise ValueError(f"now must be None or a callable, got {type(now).__name__}")
    if id_factory is not None and not callable(id_factory):
        raise ValueError(f"id_factory must be None or a callable, got {type(id_factory).__name__}")


def _check_provided(provider, method: str) -> None:
    """DESIGN 7 v1.1086: a call whose route can make provider calls needs a provider, refused as its first step, so
    an executor built with None for ``.record_mode`` makes no ``select``, clock read, ``now()``, ID, ledger hold,
    rate limiter reservation or record for a call no provider can make (v1.1086's lead's list, from v1.1087).
    ``provider`` is the executor's attribute when the call starts."""
    if provider is None:
        raise ValueError(f"{method} needs a provider: this executor has provider None, so only record_mode, "
                         f"call_pair and call_delegated with a harness can run on it")


class Executor:
    """Executes calls against the primary model, falling back on provider errors.

    ``clock`` returns seconds for latency timing, a latency that is not a finite number above 0, as a
    clock that steps back gives, written as 0.0 (DESIGN 7 v1.937), ``now`` returns an ISO 8601
    UTC timestamp and ``id_factory`` returns a call ID; all are injectable. From v1.1085 the constructor refuses,
    with a ``ValueError`` naming the argument and its type, a ``router`` that is no :class:`Router`, a ``provider``
    or ``monitor`` that is neither None nor an object, not a class, with a callable ``complete`` or ``record``, a
    ``clock`` that is not callable and a ``now`` or ``id_factory`` that is neither None nor callable, before any
    attribute is set (DESIGN 7 v1.1085). From v1.1086 ``.call``, ``.call_workflow`` and a ``.call_delegated`` given
    no ``harness`` refuse, as their first step, an executor whose ``provider`` is None, while ``.record_mode``,
    ``.call_pair`` and a ``.call_delegated`` given a ``harness`` run on it (DESIGN 7 v1.1086). From v1.1088 each
    value ``now`` returns must be an ISO 8601 timestamp ``str`` that 4.6 reads as a budget's ``at``, and each value
    ``id_factory`` returns a non-empty ``str``; the executor checks each where it reads it and raises a
    ``ValueError`` naming the callable and the value, so a log never holds a ``ts`` or ``call_id`` 8.1 does not
    give (DESIGN 7 v1.1088). From v1.1089 each value ``clock`` returns must be an ``int`` or ``float`` that is not a
    ``bool``; the executor checks each where it reads it and raises a ``ValueError`` naming ``clock`` and the
    value's type, so a clock that never returns a number makes no provider call (DESIGN 7 v1.1089). ``ledger``, None
    or a :class:`BudgetLedger`, holds each provider call's estimate before it and settles its
    measured cost after (DESIGN 7 v1.595); a ``downgrade`` budget moves a call to the next route
    entry that clears the bar, and a ``day`` or ``month`` budget reads its window from ``now``
    (DESIGN 7 v1.596). ``random``, None for ``random.random``, draws whether a call of a task
    with a ``shadow_rate`` is shadowed (DESIGN 7 v1.607). ``shadow_runner``, None or a callable,
    takes each shadow as one job with no argument: one that runs the job on another thread, such as
    a ``concurrent.futures.ThreadPoolExecutor``'s ``submit``, lets ``.call`` return without waiting
    for the shadow's provider call or its errors, while one that runs it at once, and None, make
    ``.call`` wait for the shadow on the caller's thread (DESIGN 7 v1.617, review iter-468
    should-fix 1). ``max_sessions``, keyword-only, None for no cap or an ``int`` >= 1, bounds the
    sessions whose last attempt the executor keeps: when storing a new session's attempt would pass
    it, the entry stored least recently is dropped, so the dropped session's next call routes as a
    first call does (DESIGN 7 v1.704). ``rate_limiter``, keyword-only, None, a :class:`RateLimiter` or from
    v1.873 any other object, not a class, whose ``reserve``, ``reserve_all`` and ``close`` are callable and keep
    its contract (DESIGN 4.6 v1.873),
    reserves each attempt of a plain route entry of ``.call``, and from v1.794 each leg of a cascade entry, the strong
    leg only on a hand-up, at the call's prompt tokens plus its expected output tokens, batch when the task is
    ``batchable``, and moves a refused entry's call to the next entry; from v1.795 each model call of a
    procedure's handle reserves at that call's own messages plus the expected output, a refused one raised
    into ``fn``; a shadow reserves as batch and is shed when refused (DESIGN 7 v1.792), and a call whose last entry
    tried is refused raises that :class:`RateLimited`, its ``.throttle_moves`` naming every entry the limiter
    refused in the call (v1.793), from v1.797 each route entry of a ``.call_delegated`` hand-off given no
    ``harness`` reserves as a plain entry does, from v1.798 each step of a ``.call_workflow`` run reserves at
    that step's own bound, a step whose last entry tried is refused raising its ``RateLimited`` with the run so
    far as ``.run``, and from v1.799 each pair of a ``.call_pair`` call, or of a ``.call_delegated`` hand-off
    given a ``harness``, reserves its root and then its leaf at the side sizes its ledger hold reads, from
    v1.816 both or neither in one :meth:`RateLimiter.reserve_all`; from v1.818 a harness given
    ``harness_reserves=True`` reserves each side call it makes through its fourth argument in place of the
    pair's own reservation; and
    from v1.812 a provider call that raises a ``ProviderError`` whose ``status`` is 429 closes the model it
    called in the limiter for the error's ``retry_after`` or a :class:`RateLimiter`'s ``close_s``, capped at
    its ``max_close_s``, so later calls meet it as a refusal until the close ends, while a pair's harness error
    closes nothing (DESIGN 7 v1.812). From v1.871 a 503 whose ``retry_after`` names a time closes its model the
    same way for that time, and one naming none closes nothing (DESIGN 7 v1.871).
    ``open_after_errors``, keyword-only, None for no health rule or an int >= 1,
    and ``open_for_s``, a finite number above 0, 60.0 by default: under a rule, that many ``ProviderError``s on a
    model with no completion between open it for ``open_for_s`` seconds on ``clock``, in which a route loop skips
    it as a plain entry with no provider call, each skip in ``health_moves`` on the call's later records, and the
    first call at or after the end tries it, a completion closing it and an error opening it again; an invalid
    output is no provider error (DESIGN 7 v1.836). From v1.1103 the ``RateLimited`` a route loop raises after
    such a skip carries it in ``.health_moves``, and that refusal's throttle record in ``health_moves``, so a call
    with no attempt record after the skip keeps it too (DESIGN 7 v1.1103). From v1.839 an open cheap leg of a
    cascade hands up, an open
    strong leg ends its entry, a procedure handle's call on an open model raises a ``ProviderError`` into ``fn``
    and a shadow on an open model is shed, each with no provider call (DESIGN 7 v1.839). From v1.840 the first read
    to find a model's opening ended takes its one trial, and other reads skip it until a provider call on it answers
    or the loop that took it ends (DESIGN 7 v1.840). A loop takes those trials at its read and holds them until it
    ends, so other reads skip a model it may never reach (DESIGN 7 v1.841).

    One executor, with its router, a :class:`Monitor` and a :class:`BudgetLedger`, may serve many
    threads at once: a call keeps its state in its own locals and sets no attribute of the executor
    or its router, except a session's last attempt, kept under a lock (DESIGN 7 v1.697), and under a health rule
    each model's run of provider errors and its opening, kept under a lock of its own that a route loop holds while
    it reads ``clock`` (DESIGN 7 v1.837), and the trial a call holds of a model whose opening ended, under the same
    lock (DESIGN 7 v1.840). The provider, an injected ``clock``, ``now``, ``id_factory`` or ``random``, a
    ``monitor`` that is no :class:`Monitor`, ``validate``, the ``signals`` callables and a
    procedure's ``fn``, and a change to the router's registry, tasks, stats or priors while calls
    run are the caller's to guard (DESIGN 7 v1.616, review iter-467 nit 1).
    """

    def __init__(self, router: Router, provider: Optional[Provider], monitor=None,
                 clock: Callable[[], float] = time.monotonic,
                 now: Optional[Callable[[], str]] = None,
                 id_factory: Optional[Callable[[], str]] = None,
                 ledger: Optional[BudgetLedger] = None,
                 random: Optional[Callable[[], float]] = None,
                 shadow_runner: Optional[Callable[[Callable[[], None]], object]] = None, *,
                 max_sessions: Optional[int] = None,
                 rate_limiter: Optional[RateLimiter] = None,
                 open_after_errors: Optional[int] = None,
                 open_for_s: float = 60.0):
        _check_executor(router, provider, monitor, clock, now, id_factory)  # DESIGN 7 v1.1085: first, in argument order
        if ledger is not None and not isinstance(ledger, BudgetLedger):
            raise ValueError(f"ledger must be None or a BudgetLedger, got {type(ledger).__name__}")
        if random is not None and not callable(random):
            raise ValueError(f"random must be None or a callable, got {type(random).__name__}")
        if shadow_runner is not None and not callable(shadow_runner):  # DESIGN 7 v1.617
            raise ValueError(f"shadow_runner must be None or a callable, "
                             f"got {type(shadow_runner).__name__}")
        if max_sessions is not None and (isinstance(max_sessions, bool) or not isinstance(max_sessions, int)
                                         or max_sessions < 1):  # DESIGN 7 v1.704
            raise ValueError(f"max_sessions must be None or an int >= 1, got {_shown(max_sessions)}")
        if rate_limiter is not None and (isinstance(rate_limiter, type) or not all(
                callable(getattr(rate_limiter, name, None)) for name in _LIMITER_METHODS)):  # DESIGN 7 v1.873
            raise ValueError("rate_limiter must be None, a RateLimiter or an object with callable reserve, "
                             f"reserve_all and close, got {type(rate_limiter).__name__}")
        if open_after_errors is not None and (isinstance(open_after_errors, bool)
                                              or not isinstance(open_after_errors, int)
                                              or open_after_errors < 1):  # DESIGN 7 v1.836
            raise ValueError(f"open_after_errors must be None or an int >= 1, got {_shown(open_after_errors)}")
        open_seconds = _open_seconds(open_for_s)  # DESIGN 7 v1.836: checked whether or not a rule is set
        self.router = router
        self.provider = provider
        self.monitor = monitor
        self.clock = clock
        self.now = now if now is not None else _utc_now
        self.id_factory = id_factory if id_factory is not None else _new_id
        self.ledger = ledger
        self.random = random if random is not None else _random.random  # DESIGN 7 v1.607
        self.shadow_runner = shadow_runner  # DESIGN 7 v1.617
        # DESIGN 7 v1.697: each session's last attempt, (model, clock read, read or wrote the cache, v1.699)
        self._sessions: OrderedDict[str, Tuple[str, float, bool]] = OrderedDict()  # v1.704: in store order
        self._session_lock = threading.Lock()
        self._max_sessions = max_sessions  # DESIGN 7 v1.704: None, no cap; checked above
        self.rate_limiter = rate_limiter  # DESIGN 7 v1.792 and v1.873: None, no limits; checked above
        self.open_after_errors = open_after_errors  # DESIGN 7 v1.836: None, no health rule; checked above
        self.open_for_s = open_seconds
        # DESIGN 7 v1.836: each model's run of provider errors and the clock time its opening ends, or None
        self._health: Dict[str, List] = {}
        self._health_lock = threading.Lock()
        # DESIGN 7 v1.840: the token of the read holding each model's trial once its opening ended, under that lock
        self._trials: Dict[str, object] = {}
        # DESIGN 7 v1.597: a strict budget reads each call's billing bound
        self._strict = ledger is not None and any(budget.strict for budget in ledger.budgets)

    def call(self, task_name: str, messages: List[dict], flavor: str = "cost_effective",
             generator_model: Optional[str] = None, exclude_models: Iterable[str] = (),
             tags: Optional[Dict[str, str]] = None,
             validate: Optional[Callable[[str], object]] = None, *,
             prompt_tokens: Optional[int] = None,
             slice: Optional[str] = None,
             signals: Optional[Mapping] = None,
             procedures: Sequence[Procedure] = (),
             policy: Optional[Policy] = None,
             pin_route: Optional[str] = None,
             pinned_by: Optional[str] = None,
             allow_below_bar: bool = False,
             session_id: Optional[str] = None,
             deadline_s: Optional[float] = None) -> CallResult:
        """Route and execute one call; raise :class:`AllModelsFailed` if none succeeds.

        ``prompt_tokens`` is the request's size in tokens; when None it is estimated as
        :func:`estimate_prompt_tokens` counts, unchecked, since ``messages`` was checked first
        (DESIGN 7 v1.1144 and v1.1145). Either way the route holds only models whose window
        fits it plus the task's expected output, and every record carries it as
        ``prompt_tokens`` with ``prompt_tokens_estimated`` (DESIGN 7 and 8.1 v1.507). A
        ``prompt_tokens`` that is not an integer >= 0 raises ``ValueError`` before any call.
        ``slice`` names a slice of the task, routed on that slice's own counts, and every
        record carries it (DESIGN 7 and 8.1 v1.511); ``select`` checks it before any call.
        ``signals`` maps signal names to callables and routes the task's cascades too: a
        cascade entry runs its cheap model and hands the call up to a fresh call of its strong
        model when ``signals[signal](text)`` is truthy or the cheap model raises
        ``ProviderError``, and its records carry ``cascade`` and ``escalated`` (DESIGN 7 and
        8.1 v1.537). A ``signals`` that is not a mapping, or a routed cascade whose signal is
        no callable in it, raises ``ValueError`` before any call.
        ``procedures`` (a list or tuple of :class:`Procedure`, ``()`` by default; ``None`` is
        refused) is passed to ``select``, which checks it before any call: a routed procedure
        entry runs by ``Procedure.run`` on a deep copy of ``messages``, each model call of its
        handle an attempt of its named model, then one closing attempt under its ID, ``error``
        when the run raises, else ``validate`` on its output; an ``error`` or ``invalid`` entry
        falls back, and its records carry the procedure keys (DESIGN 7 and 8.1 v1.578).
        A task with a ``shadow_rate`` above 0 may shadow the call: once the routed call has
        returned, one call of the shadow route on the same messages, whose failure never fails
        the routed call, both calls' records paired by ``pair_id`` (DESIGN 7 and 8.1 v1.607),
        each saying by ``checked`` whether ``validate`` was given (7 and 8.1 v1.618);
        none when the routed answer came from the shadow route's model (7 and 8.1 v1.609).
        With a ``shadow_runner`` the shadow is handed to it as one job, on a deep copy of
        ``messages``, and ``.call`` returns once the runner has taken it (7 v1.617).
        ``policy``, None or a :class:`Policy`, is passed to ``select``, which checks it before any
        call: every entry the call can reach, its fallbacks, a cascade's two models, a procedure's
        model and a downgrade move's landing included, is one the policy allows, and a shadow
        route it rules out is not sent, with no draw and no pair keys. Under a policy whose ``label`` is
        not None every record the call writes, its shadow's and budget records included, carries it
        as ``policy`` (DESIGN 7 and 8.1 v1.642).
        ``pin_route`` and ``allow_below_bar`` are passed to ``select`` (5.2 v1.639), and a pin needs
        ``pinned_by``, a non-empty tag, checked before any call: the call runs the pin alone, with no
        fallback and no shadow, and each attempt record carries ``pinned_by`` (DESIGN 7 v1.639).
        ``session_id``, None or a non-empty tag naming a run of calls that share a prompt prefix,
        keeps the session's last attempt and passes ``select`` its model as ``session_route``, with
        ``session_warm`` True only when that attempt read cached tokens or, from v1.699, wrote
        them, and less than its model's ``cache_ttl_s`` has passed since; each attempt record
        carries it, and a session with ``signals`` or ``procedures`` raises ``ValueError``
        before any call (DESIGN 7 v1.697).
        Under a ``rate_limiter``, a call whose last entry tried is refused raises a
        :class:`RateLimited`, with ``.attempts``, ``.decision`` and ``.throttle_moves``, every entry
        the limiter refused in the call, in order (DESIGN 7 v1.792 and v1.793). Its ``.call_id`` is the call's ID
        (DESIGN 7 v1.813). From v1.1103 its ``.health_moves`` holds each entry a health rule skipped in the call,
        ``()`` with none, and its throttle record a ``health_moves`` key after a skip (DESIGN 7 v1.1103). From
        v1.1120 a :class:`BudgetExceeded` it raises holds ``.health_moves`` the same way, each skip of the call so
        far, ``()`` with none (DESIGN 7 v1.1120). A cascade entry reserves its
        cheap leg before the cheap call and its strong leg only on a hand-up, a refused leg moving the call on
        (DESIGN 7 v1.794). Each model call of a procedure's handle reserves its model at that call's own bound, a
        refused one raised into ``fn`` as ``RateLimited`` with no hold, call or record, and a procedure entry is
        never refused whole (DESIGN 7 v1.795). A ``ProviderError`` whose ``status`` is 429 closes the model
        called in the limiter for its ``retry_after`` or a :class:`RateLimiter`'s ``close_s``, capped at its
        ``max_close_s`` (DESIGN 7 v1.812). A 503 closes it only when its ``retry_after`` names a time, for that
        time, a :class:`RateLimiter` capping it at its ``max_close_s`` (DESIGN 7 v1.871). Under a health rule
        (``open_after_errors``) a plain route entry whose model is open is
        skipped with no provider call, each skip in ``health_moves`` on the call's later records and on the
        ``AllModelsFailed`` it may raise (DESIGN 7 v1.836), from v1.1103 also on a closing ``RateLimited``'s
        ``.health_moves`` and its throttle record (DESIGN 7 v1.1103); from v1.839 a cascade's open cheap leg hands
        up and its
        open strong leg ends the entry, a procedure handle's call on an open model raises a ``ProviderError`` into
        ``fn``, each skip a move too, and a shadow on an open model is shed (DESIGN 7 v1.839). From v1.840 one read at
        a time takes the trial of a model whose opening ended, the others skipping it, their moves' ``until`` None
        (DESIGN 7 v1.840). A loop holds each trial its read took until it ends, even of a model it never reaches
        (DESIGN 7 v1.841).
        ``deadline_s``, None or a finite number above 0, is a deadline for the whole call on the executor's
        ``clock``, read once after the checks: before each route entry it would start, after the health skip
        check, the route loop reads the clock, and once the time since that first read is at or above
        ``deadline_s`` it starts neither that entry nor any later one, so the call raises what a route whose
        entries ran out raises: a pending downgrade move's ``BudgetExceeded``, else the last refusal's
        ``RateLimited``, else an :class:`AllModelsFailed` naming the entries not started in ``.deadline_cut``
        (DESIGN 7 v1.876). It stops no entry once started: a provider call runs on, and so does a cascade's strong
        leg or a procedure's model call started with time left (DESIGN 7 v1.905). From v1.877 a ``BudgetExceeded``
        or ``RateLimited`` a cut call raises after its route loop carries
        the cut entries in ``.deadline_cut`` too (DESIGN 7 v1.877). From v1.878, under a monitor, a cut call writes one
        deadline record right before it raises, after every other record of the call (DESIGN 7 and 8.1 v1.878); the
        last attempt before a cut keeps ``final`` false. From v1.884 each provider call of a route entry is passed the
        time left as ``time_left_s`` when the provider's ``complete`` takes it, and one reached with no time left is
        not made (DESIGN 7 v1.884). From v1.904, with no ``shadow_runner``, a shadowed call reads the clock once more
        after the routed call returned: with no time left its shadow is shed, with no provider call or record, and
        with time left its provider call is passed the time left as a route entry's is (DESIGN 7 v1.904). From
        v1.905 a cascade's strong leg and each model call of a procedure's handle reached with no time left are not
        made, whatever the provider's signature, while ``time_left_s`` still goes only to a provider that takes it
        (DESIGN 7 v1.905). From v1.1074 ``tags`` is checked as :meth:`record_mode` checks it (DESIGN 7 v1.1074).
        From v1.1076 ``messages`` must be a ``list`` of mappings, checked right before ``tags`` (DESIGN 7 v1.1076).
        From v1.1086 an executor whose ``provider`` is None raises ``ValueError`` first (DESIGN 7 v1.1086).
        """
        _check_provided(self.provider, "call")  # DESIGN 7 v1.1086: first, before any check, read, ID or hold
        _check_pin(pin_route, allow_below_bar)  # DESIGN 7 v1.639: before select, any ID or call
        if pinned_by is not None and (not isinstance(pinned_by, str) or not pinned_by):
            raise ValueError(f"pinned_by must be None or a non-empty string, got {_shown(pinned_by)}")
        if pin_route is not None and pinned_by is None:
            raise ValueError("a pinned call needs a pinned_by tag")
        if pinned_by is not None and pin_route is None:
            raise ValueError("pinned_by needs a pin_route")
        _check_prompt_tokens(prompt_tokens)
        if signals is not None and not isinstance(signals, Mapping):
            raise ValueError(f"signals must be None or a mapping, "
                             f"got {type(signals).__name__}")
        if session_id is not None:  # DESIGN 7 v1.697: before any select, clock or ID
            _check_session_id(session_id)
            if signals is not None or procedures:
                raise ValueError("a session_id cannot run with signals or procedures in this version")
        _check_messages(messages)  # DESIGN 7 v1.1076: right before v1.1074's tags check
        tags, seconds = _call_tags(tags), _deadline_seconds(deadline_s)  # DESIGN 7 v1.1074, then v1.876's deadline
        deadline = None if seconds is None else (_clock_read(self.clock()), seconds)  # the call's one start read
        estimated = prompt_tokens is None
        size = _count_prompt_tokens(messages) if estimated else prompt_tokens
        decision = self.router.select(task_name, flavor=flavor,
                                      generator_model=generator_model,
                                      exclude_models=exclude_models, prompt_tokens=size,
                                      slice=slice, cascades=signals is not None,
                                      procedures=procedures, policy=policy,
                                      pin_route=pin_route, allow_below_bar=allow_below_bar,
                                      live=True, **self._session(session_id))  # DESIGN 7 v1.785
        cascades = {}
        if signals is not None:
            by_id = {cascade.id: cascade for cascade in self.router.tasks[task_name].cascades}
            for entry in (decision.primary, *decision.fallbacks):
                cascade = by_id.get(entry)
                if cascade is None:
                    continue
                if cascade.signal not in signals or not callable(signals[cascade.signal]):
                    raise ValueError(f"routed cascade {_shown(entry)} needs a callable for its "
                                     f"signal {_shown(cascade.signal)} in signals")
                cascades[entry] = cascade
        routed = {proc.id: proc for proc in procedures}  # select checked them (5.2 v1.577)
        # DESIGN 7 v1.639: a pinned call is never shadowed, so no draw
        shadow = None if pin_route is not None else self._shadow_route(task_name, decision, tags)
        label = None if policy is None else policy.label  # DESIGN 7 v1.642: select checked it
        return self._execute(task_name, decision, messages, dict(tags or {}), validate,
                             (size, estimated), cascades, signals, routed, shadow, pinned_by, label,
                             session_id, deadline=deadline)

    def end_session(self, session_id: str) -> bool:
        """Drop a session's last attempt; True when there was one (DESIGN 7 v1.697)."""
        _check_session_id(session_id)
        with self._session_lock:
            return self._sessions.pop(session_id, None) is not None

    def _session(self, session_id: Optional[str]) -> dict:
        """``select``'s session keywords: none on a call without a last attempt (DESIGN 7 v1.697)."""
        if session_id is None:
            return {}
        with self._session_lock:
            last = self._sessions.get(session_id)
        if last is None:
            return {}
        route, at, touched = last
        gap = _clock_read(self.clock()) - at
        registry = self.router.registry
        life = registry.get(route).cache_ttl_s if route in registry else None
        warm = touched and life is not None and 0 <= gap < life
        return {"session_route": route, "session_warm": bool(warm)}

    def _keep(self, session_id: str, attempt: Attempt) -> None:
        """A session's last attempt is this one, timed by one clock read (DESIGN 7 v1.697).

        It warms its route when it reported cached reads or, from v1.699, cache writes above 0. From
        v1.704 the stored entry is the newest, and with ``max_sessions`` a new session's entry past the
        bound drops the one stored least recently first, under the same lock.
        """
        touched = any(count is not None and count > 0
                      for count in (attempt.cached_input_tokens, attempt.cache_write_tokens))
        at = _clock_read(self.clock())
        with self._session_lock:
            # DESIGN 7 v1.704: a stored entry is the newest; a new one past the bound drops the oldest stored
            if session_id in self._sessions:
                self._sessions.move_to_end(session_id)
            elif self._max_sessions is not None and len(self._sessions) >= self._max_sessions:
                self._sessions.popitem(last=False)
            self._sessions[session_id] = (attempt.model, at, touched)

    def call_pair(self, task_name: str, roots: Sequence[str], leaves: Sequence[str],
                  messages: List[dict], harness: Callable[..., Mapping],
                  flavor: str = "cost_effective", *, generator_model: Optional[str] = None,
                  exclude_models: Iterable[str] = (), policy: Optional[Policy] = None,
                  tags: Optional[Dict[str, str]] = None,
                  validate: Optional[Callable[[str], object]] = None,
                  harness_reserves: bool = False, deadline_s: Optional[float] = None) -> CallResult:
        """Route a root and leaf pair with ``select_pair`` and run ``harness(root, leaf, messages)``
        on each pair of the route in turn, as ``.call`` runs a model, with one record per attempt
        holding the four side token counts the harness returned (DESIGN 7 and 8.1 v1.678).

        With a ``ledger`` each pair holds its list-price estimate before its harness call and settles its side cost
        after, so warn, refuse, downgrade and strict budgets meet it as they meet ``.call``, with budget records and
        ``budget_moves`` (DESIGN 7 v1.681). Raises ``ValueError`` for a ``harness`` that is not callable, before
        ``select_pair``; for two pairs with one ID; and for a return value that is not a mapping of a ``str`` ``text``
        and the four counts, each an int >= 0 that is not a bool and, from v1.1186, at most ``2**53``, as is each
        kind's root plus leaf sum (DESIGN 7 v1.1186). Under a ``rate_limiter`` each pair reserves its root and
        then its leaf, each at that side's input and output tokens in the hold's estimate, batch when the task is
        ``batchable``, before its hold and its harness call, a refused side moving the call to the next pair and the
        last pair tried refused raising :class:`RateLimited` (DESIGN 7 v1.799). From v1.816 both sides reserve in one
        :meth:`RateLimiter.reserve_all`, so a refused pair counts nothing in either window (DESIGN 7 v1.816). From
        v1.818, with ``harness_reserves=True``, the harness is called as ``harness(root, leaf, messages, reserve)`` and
        ``reserve(side, tokens)`` reserves each side call it makes, a refusal raised into it as :class:`RateLimited` and
        one it lets out ending its pair ``error``, and the pair makes no reservation of its own (DESIGN 7 v1.818).
        From v1.899 ``deadline_s``, checked as :meth:`call`'s is, bounds the whole call: one clock read after the
        checks, before ``select_pair``, and one before each pair the call would start; once the time since the first
        is at or above ``deadline_s`` it starts neither that pair nor any later one, so the call raises what a route
        whose pairs ran out raises, the pairs not started as ``.deadline_cut``, with one deadline record right before
        it raises under a monitor (DESIGN 7 v1.876 to v1.878). It stops no harness call once started (DESIGN 7
        v1.899). From v1.900 a harness whose signature takes ``time_left_s`` in a place its positional arguments
        leave free is passed the time left as that keyword at the start read of its latency, and one reached with
        no time left is not called: an ``error`` attempt (DESIGN 7 v1.900). Its ``tags`` as :meth:`call`'s (7 v1.1074).
        From v1.1076 its ``messages`` as :meth:`call`'s, checked right before ``tags`` (DESIGN 7 v1.1076).
        From v1.1113 the :class:`RateLimited` it raises holds ``.health_moves`` ``()``, set before its throttle
        record, as does the one a hand-off given a ``harness`` raises (DESIGN 7 v1.1113).
        """
        if not callable(harness):
            raise ValueError(f"harness must be a callable, got {type(harness).__name__}")
        _check_reserves(harness_reserves)  # DESIGN 7 v1.818: before select_pair
        _check_messages(messages)  # DESIGN 7 v1.1076: right before v1.1074's tags check
        tags, seconds = _call_tags(tags), _deadline_seconds(deadline_s)  # DESIGN 7 v1.1074, then v1.899's deadline
        start = None if seconds is None else _clock_read(self.clock())  # the call's one start read, before select_pair
        decision = self.router.select_pair(task_name, roots, leaves, flavor, generator_model=generator_model,
                                           exclude_models=exclude_models, policy=policy, live=True)  # DESIGN 7 v1.785
        sides = {f"{root}+{leaf}": (root, leaf) for root in roots for leaf in leaves}
        if len(sides) != len(roots) * len(leaves):  # an ID may hold "+", so never split one
            raise ValueError("two pairs have one ID, so a pair's root and leaf cannot be told apart")
        label = None if policy is None else policy.label  # select_pair checked it
        return self._run_pair(task_name, decision, sides, messages, harness, tags, validate, label,
                              harness_reserves, None if seconds is None else (start, seconds))

    def _run_pair(self, task_name: str, decision: RouteDecision, sides: Dict[str, Tuple[str, str]],
                  messages: List[dict], harness: Callable[..., Mapping],
                  tags: Optional[Dict[str, str]], validate: Optional[Callable[[str], object]],
                  label: Optional[str], reserves: bool = False,
                  deadline: Optional[Tuple[float, float]] = None) -> CallResult:
        """The attempt loop of ``.call_pair`` over a pair route, from its call ID on (DESIGN 7 v1.678
        and v1.681); ``.call_delegated`` runs a pair decision on it too (7 v1.685). With ``reserves`` the
        harness reserves its own side calls and the pair none (7 v1.818). From v1.899 ``deadline``, None or the
        call's start read and ``deadline_s``, cuts the pairs not started once it has passed, as ``.call``'s route
        loop cuts entries (DESIGN 7 v1.899); ``.call_pair`` passes one, and from v1.901 a hand-off given a harness
        (7 v1.901). From v1.900 a harness whose signature takes ``time_left_s`` is passed the time left, and none
        left makes no harness call (7 v1.900)."""
        task = self.router.tasks[task_name]
        registry, call_id, call_tags = self.router.registry, _call_id(self.id_factory()), dict(tags or {})
        order, attempts, moves = (decision.primary, *decision.fallbacks), [], []
        throttle = None  # DESIGN 7 v1.799: the batch flag and each side refused so far, as .call's (v1.792)
        if self.rate_limiter is not None:
            throttle = (None, task.batchable, [])

        def note(fields: dict) -> None:  # DESIGN 7 v1.681: a budget record, as 8.1 v1.598
            if self.monitor is not None:
                self.monitor.record({"ts": _stamp(self.now()), "call_id": call_id, "task": decision.task,
                                     **_policy_key(label), "tags": dict(call_tags), **fields})

        moving = None  # DESIGN 7 v1.681: the last downgrade refusal while the call is moving
        limited = None  # DESIGN 7 v1.799: the rate limiter's refusal of the last pair tried, or None
        cut = None  # DESIGN 7 v1.899: once the deadline is reached, each pair not started, in order
        elapsed = None  # DESIGN 7 v1.899: the time since the start read at the last deadline read
        for position, entry in enumerate(order):
            if deadline is not None:  # DESIGN 7 v1.899: before the move check and any start; one read each
                if cut is None:
                    elapsed = _clock_read(self.clock()) - deadline[0]
                    if elapsed >= deadline[1]:
                        cut = []
                if cut is not None:  # no read once cut; the move and the refusal are left as they are
                    cut.append(entry)
                    continue
            if moving is not None:
                if decision.below_bar or entry in decision.below_bar_fallbacks:
                    break  # a move never lands under the bar (7 v1.596)
                moving = None
            limited = None  # DESIGN 7 v1.799: each pair tried clears it, as each entry of .call does (v1.794)
            root, leaf = sides[entry]
            sizes = self._pair_sizes(task, entry)
            if throttle is not None and not reserves:  # DESIGN 7 v1.799: before the hold and the harness; from
                # v1.818 a harness that reserves its own side calls is counted by them alone
                limited = self._reserve_pair(entry, (root, leaf), sizes, throttle)  # both or neither (v1.816)
                if limited is not None:
                    continue
            hold = None
            if self.ledger is not None:
                try:
                    hold = self._pair_hold(task, entry, registry.get(root), registry.get(leaf),
                                           call_tags, sizes)
                except BudgetExceeded as exc:  # only this call's own reservation is caught here
                    note(_refused(exc))
                    if exc.budget.mode != "downgrade":
                        exc.attempts, exc.decision = tuple(attempts), decision
                        raise
                    moving = exc
                    moves.append({"entry": entry, "model": entry, "budget": exc.budget.name})
                    continue
            cost = None if self._strict else 0.0  # 7 v1.597: a raised run's cost is not known
            refusals = ()  # DESIGN 7 v1.818: the refusals this pair's reserve handle raised
            try:
                start = _clock_read(self.clock())
                extra, left = {}, None  # DESIGN 7 v1.900: no signature read without a deadline
                if deadline is not None and _harness_takes_time_left(harness, 4 if reserves else 3):
                    left = deadline[1] - (start - deadline[0])  # at the latency's start read, as v1.884's
                    if math.isfinite(left):
                        extra["time_left_s"] = left
                if left is not None and left <= 0:  # DESIGN 7 v1.900: no harness call, no reserve handle, no
                    # latency read; nan compares false
                    exc = ProviderError(f"deadline of {_shown(deadline[1])} s reached before the harness call")
                    run, error, latency_ms = None, f"{type(exc).__name__}: {exc}", 0.0
                else:
                    try:
                        if reserves:  # DESIGN 7 v1.818: harness(root, leaf, messages, reserve)
                            reserve, refusals, end = self._side_reserve(entry, root, leaf, throttle)
                            try:
                                run, error = harness(root, leaf, messages, reserve, **extra), None
                            finally:
                                end()
                        else:
                            run, error = harness(root, leaf, messages, **extra), None
                    except ProviderError as exc:
                        run, error = None, f"{type(exc).__name__}: {exc}"
                    except RateLimited as exc:  # DESIGN 7 v1.818: only a refusal of its own handle ends the pair
                        if not any(exc is refusal for refusal in refusals):
                            raise
                        run, error = None, f"{type(exc).__name__}: {exc}"
                    latency_ms = _latency_ms(_clock_read(self.clock()) - start)  # DESIGN 7 v1.937
                counts, text = (0, 0, 0, 0), None
                if error is not None:
                    attempt = Attempt(entry, "error", error, latency_ms, 0, 0, 0.0)
                else:
                    (counts, sums), text = _pair_run(run, entry), run["text"]  # DESIGN 7 v1.1186: the pair ID names it
                    side = float(registry.get(root).cost(*counts[:2]) + registry.get(leaf).cost(*counts[2:]))
                    attempt = Attempt(entry, "ok", None, latency_ms, *sums, side)  # DESIGN 7 v1.1191: the true sums
                cost = attempt.cost_usd
            finally:
                if hold is not None:  # DESIGN 7 v1.681: settled before the attempt's record
                    events = self.ledger.settle_unpriced(hold) if cost is None else self.ledger.settle(hold, cost)
                    for event in events:
                        note(_warned(event))
            if text is not None and validate is not None and not validate(text):
                attempt, text = replace(attempt, outcome="invalid", error="validation failed"), None
            attempts.append(attempt)
            # DESIGN 8.1 v1.678: the four after slice; `attempt` counts the attempts made, which a
            # refused pair adds none to (7 v1.681), and `final` is read from the route position
            if self.monitor is not None:
                self.monitor.record(self._record(
                    call_id, decision, registry, len(attempts) - 1,
                    text is not None or position == len(order) - 1, attempt, call_tags, entry=entry,
                    keys=dict(zip(_SIDE_TOTALS, counts)), family=registry.get(root).family,
                    moves=moves, policy_label=label, throttles=None if throttle is None else throttle[2]))
            if text is not None:
                return CallResult(call_id, text, entry, tuple(attempts), decision)
        if moving is not None:
            moving.attempts, moving.decision = tuple(attempts), decision
            moving.deadline_cut = tuple(cut or ())  # DESIGN 7 v1.899: the pairs a deadline cut, as v1.877
            if cut:  # DESIGN 7 v1.899: its deadline record, right before it raises (v1.878)
                self._deadline_record(call_id, decision, label, call_tags, deadline[1], elapsed, cut)
            raise moving
        if limited is not None:  # DESIGN 7 v1.799: the last pair tried was refused
            limited.attempts, limited.decision = tuple(attempts), decision
            limited.throttle_moves = tuple(dict(move) for move in throttle[2])  # each refused side (v1.793)
            limited.call_id = call_id  # DESIGN 7 v1.813: the pair call's ID, as its records carry it
            limited.deadline_cut = tuple(cut or ())  # DESIGN 7 v1.899: as on a move
            limited.health_moves = ()  # DESIGN 7 v1.1113: no health rule reaches a pair (v1.836); before the record
            self._throttled(call_id, decision, label, call_tags, limited)  # DESIGN 7 v1.814
            if cut:  # DESIGN 7 v1.899: after the throttle record
                self._deadline_record(call_id, decision, label, call_tags, deadline[1], elapsed, cut)
            raise limited
        message = f"all {len(attempts)} routed pairs failed for task {_shown(task_name)}"
        if cut:  # DESIGN 7 v1.899: only after a cut
            message += f"; {len(cut)} not tried past the deadline"
        failed = AllModelsFailed(message, tuple(attempts), decision)
        failed.deadline_cut = tuple(cut or ())  # DESIGN 7 v1.899
        if cut:  # DESIGN 7 v1.899
            self._deadline_record(call_id, decision, label, call_tags, deadline[1], elapsed, cut)
        raise failed

    def _pair_sizes(self, task, entry: str) -> Tuple[Tuple[int, int], Tuple[int, int]]:
        """Each side's input and output tokens for a pair's hold and its reservations: its mean tokens inside
        the pair when the pair's key holds them (4.3 v1.671), else the task's expected sizes (DESIGN 7 v1.681
        and v1.799)."""
        side_tokens = self.router.stats.mean_side_tokens(task.name, entry)
        if side_tokens is None:
            side_tokens = ((task.expected_input_tokens, task.expected_output_tokens),) * 2
        return side_tokens

    def _pair_hold(self, task, entry: str, root, leaf, tags: Dict[str, str], side_tokens):
        """Hold a pair's list-price estimate, one whole run (DESIGN 7 v1.681): each side at ``side_tokens``,
        its mean tokens inside the pair when the pair's key holds them (4.3 v1.671), else the task's
        expected sizes, with no cache count; a strict budget meets no billing bound (v1.597)."""
        estimate = float(root.cost(*side_tokens[0]) + leaf.cost(*side_tokens[1]))
        extra = self._at()
        if self._strict:  # a harness may call either side any number of times
            extra["bound_usd"] = None
        return self.ledger.reserve(task.name, tags, estimate, entry, **extra)

    def _side_reserve(self, entry: str, root: str, leaf: str, throttle):
        """A pair run's ``reserve(side, tokens)`` handle, the list of the refusals it raised, and a callable that
        ends it (DESIGN 7 v1.818): each call reserves ``side``, the pair's root or leaf, at ``tokens`` with the
        call's batch flag through :meth:`_reserve`, its move on the call's ``throttle_moves``, and raises a refusal
        as the ``RateLimited`` itself; with no limiter it only checks its arguments, and once ended it raises."""
        state, refusals = {"open": True}, []

        def reserve(side, tokens) -> None:
            if not state["open"]:
                raise ValueError("reserve was called after its pair's harness call ended")
            if not isinstance(side, str) or side not in (root, leaf):
                raise ValueError(f"side must be the pair's root {_shown(root)} or leaf {_shown(leaf)}, got {_shown(side)}")
            RateLimiter._checked(side, tokens)  # RateLimiter.reserve's checks and messages, with no limiter too
            if throttle is None:
                return None
            refused = self._reserve(entry, side, throttle, tokens)
            if refused is not None:
                refusals.append(refused)
                raise refused  # into the harness, as a procedure's handle raises one into fn (v1.795)
            return None

        def end() -> None:
            state["open"] = False

        return reserve, refusals, end

    def _shadow_route(self, task_name: str, decision: RouteDecision,
                      tags: Optional[Dict[str, str]]) -> Optional[str]:
        """The route a call is shadowed on, or None when it is not (DESIGN 7 v1.607)."""
        task = self.router.tasks[task_name]
        if task.shadow_rate <= 0:
            return None
        registry = self.router.registry
        # a guard from 4.2 v1.1123: a Router refuses such a route when it is built, but ``.tasks`` is the caller's
        # mapping, so an entry added or replaced after the build is read here and not checked (5.2 v1.1082)
        if task.shadow_route is not None and task.shadow_route not in registry:
            raise ValueError(f"task {_shown(task_name)}: shadow_route {_shown(task.shadow_route)} is not "
                             f"a registry model")
        if tags and "shadow" in tags:
            raise ValueError("tag name shadow is set on a shadowed call's shadow; "
                             "pass another name")
        models = {c.model_id: c for c in decision.candidates if c.model_id in registry}
        target = task.shadow_route
        if target is None:
            passing = sorted((c for c in models.values() if c.passes),
                             key=lambda c: (-c.quality_lb, c.model_id))
            if not passing:
                return None
            target = passing[0].model_id
        if target == decision.primary or not models[target].eligible:
            return None
        value = self.random()
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not 0.0 <= value < 1.0:  # review iter-456 must-fix 2
            raise ValueError(f"random() must return a real number in [0, 1), got {_shown(value)}")
        return target if value < task.shadow_rate else None

    def call_delegated(self, decision, messages: List[dict],
                       tags: Optional[Dict[str, str]] = None,
                       validate: Optional[Callable[[str], object]] = None, *,
                       harness: Optional[Callable[..., Mapping]] = None,
                       harness_reserves: bool = False,
                       deadline_s: Optional[float] = None) -> CallResult:
        """Run the hand-off of a ``delegate`` :class:`DelegationDecision` on its route.

        ``messages`` is the brief. The route is used as decided, with fallback and validation as in :meth:`call`;
        every record is tagged ``delegated`` and ``parent``. An inline decision, or a caller tag with either name,
        raises ``ValueError`` before any call (DESIGN 7, v1.11). A pair decision from ``decide_delegation`` with
        ``delegate_roots`` and ``delegate_leaves`` runs through ``harness(root, leaf, messages)`` as :meth:`call_pair`
        runs its route (7 v1.685); a pair decision with no ``harness``, a ``harness`` on any other, and a route entry
        that does not split one way into a registry root and leaf raise ``ValueError`` before any ID. A decision whose
        ``depth`` is not None tags each record ``depth``, the sub-agent's depth ``decision.depth + 1``, and a caller
        tag of that name then raises ``ValueError`` (7 v1.691); from v1.1180 a ``depth`` above ``2**53`` is refused,
        each refused ``depth`` shown by ``_shown`` (4.2 v1.1180). Under a ``rate_limiter`` each route entry reserves
        its model at the brief's estimated prompt tokens plus the task's expected output, batch when the task is
        ``batchable``, a refused entry moving the hand-off on and the last refused raising :class:`RateLimited`, and a
        decision given a ``harness`` reserves each pair as :meth:`call_pair` does (7 v1.797 and v1.799). From v1.818
        ``harness_reserves=True`` lets that harness reserve its own side calls as :meth:`call_pair` states (7 v1.818).
        From v1.1103 the ``RateLimited`` a hand-off given no ``harness`` raises carries ``.health_moves`` as
        :meth:`call`'s does, and one a pair raises keeps ``()`` (7 v1.1103). From v1.893 ``deadline_s``, checked as
        :meth:`call`'s is, bounds a hand-off given no ``harness`` as it bounds :meth:`call`: one clock read after the
        checks, the cut before a route entry, ``.deadline_cut`` on what the hand-off raises, its deadline record under
        a monitor, tagged as its other records are, and the time left to a provider whose ``complete`` takes it (7
        v1.876 to v1.878 and v1.884). From v1.901 one beside a ``harness`` runs its pairs under it as
        :meth:`call_pair` runs its own (7 v1.899 and v1.900): the cut before a pair, ``.deadline_cut``, the deadline
        record with the hand-off's tags and no ``policy`` key, and the time left to a harness whose signature takes
        ``time_left_s`` (7 v1.901). From v1.906, given no ``harness``, a route entry that is not in the registry (a
        cascade's or a procedure's ID, say) raises ``ValueError`` naming it after the checks above and before the
        ``deadline_s`` check, any clock read, ID or call (DESIGN 7 v1.906). ``tags`` is checked as in :meth:`call`,
        before its names (7 v1.1074). From v1.1076 ``messages`` is checked as in :meth:`call`, right before ``tags``,
        on the harness path too (DESIGN 7 v1.1076). From v1.1086, given no ``harness``, an executor whose ``provider``
        is None raises ``ValueError`` first, before the mode check (DESIGN 7 v1.1086).
        """
        if harness is None:  # DESIGN 7 v1.1086: first; a harness makes the hand-off's calls itself
            _check_provided(self.provider, "call_delegated")
        if decision.mode != DELEGATE:
            raise ValueError(f"decision mode is {_shown(decision.mode)}: inline work happens in the "
                             f"parent's own call, so there is no hand-off to run")
        if decision.route is None:
            raise ValueError("delegate decision has no route to run")
        if harness is not None and not callable(harness):  # DESIGN 7 v1.685
            raise ValueError(f"harness must be None or a callable, got {type(harness).__name__}")
        _check_reserves(harness_reserves)  # DESIGN 7 v1.818: before any ID
        if harness_reserves and harness is None:
            raise ValueError("harness_reserves needs a harness")
        route, registry = decision.route, self.router.registry
        if harness is None and _pair_splits(registry, route.primary):  # DESIGN 7 v1.684
            raise ValueError(f"delegate route {_shown(route.primary)} is a pair: a pair from delegate_roots and "
                             f"delegate_leaves runs through a harness, so pass it as harness or run it "
                             f"with call_pair")
        sides: Dict[str, Tuple[str, str]] = {}
        if harness is not None:  # DESIGN 7 v1.685: the decision holds the pair IDs alone
            if not _pair_splits(registry, route.primary):
                raise ValueError(f"harness runs a pair decision, and delegate route {_shown(route.primary)} "
                                 f"is no pair of a registry root and leaf")
            for entry in (route.primary, *route.fallbacks):
                splits = _pair_splits(registry, entry)
                if len(splits) != 1:
                    raise ValueError(f"route entry {_shown(entry)} does not split one way into a registry root "
                                     f"and leaf joined by '+', so its root and leaf cannot be told apart")
                sides[entry] = splits[0]
        depth = getattr(decision, "depth", None)  # DESIGN 7 v1.691
        if depth is not None and (isinstance(depth, bool) or not isinstance(depth, int) or depth < 0):
            raise ValueError(f"decision depth must be None or an int >= 0 that is not a bool, got {_shown(depth)}")
        if depth is not None and depth > _MAX_TOKENS:  # DESIGN 4.2 v1.1180: 4.2 v1.1174's ceiling, 2**53 kept
            raise ValueError(f"decision depth must be None or an int from 0 to 2**53 that is not a bool, got {_shown(depth)}")
        names = ("delegated", "parent") if depth is None else ("delegated", "parent", "depth")
        _check_messages(messages)  # DESIGN 7 v1.1076: right before v1.1074's tags check
        call_tags = _call_tags(tags, names, "call_delegated")  # DESIGN 7 v1.1074: the type, then v1.11's names
        if harness is None:  # DESIGN 7 v1.906: each entry a registry model, before any clock read, ID or call
            for entry in (route.primary, *route.fallbacks):
                if entry not in registry:
                    raise ValueError(f"delegate route entry {_shown(entry)} is no registry model, so a hand-off given "
                                     f"no harness cannot run it")
        call_tags["delegated"] = "true"
        call_tags["parent"] = decision.parent
        if depth is not None:
            call_tags["depth"] = str(depth + 1)
        seconds = _deadline_seconds(deadline_s)  # DESIGN 7 v1.893: after the checks before it, before any read
        deadline = None if seconds is None else (_clock_read(self.clock()), seconds)  # the hand-off's one start read
        if harness is not None:  # DESIGN 7 v1.685: no policy, as .call_delegated takes none; from v1.901 its
            # pairs run under the hand-off's deadline as .call_pair runs its own (7 v1.901)
            return self._run_pair(decision.task, route, sides, messages, harness, call_tags, validate,
                                  None, harness_reserves, deadline)
        return self._execute(decision.task, decision.route, messages, call_tags, validate, deadline=deadline)

    def call_workflow(self, decision, step_messages, *, tags: Optional[Dict[str, str]] = None,
                      validate=None, signals: Optional[Mapping] = None,
                      procedures: Sequence[Procedure] = (), policy: Optional[Policy] = None,
                      exclude_models: Iterable[str] = (), workflow: Optional[Workflow] = None,
                      deadline_s: Optional[float] = None) -> WorkflowRun:
        """Run each step of a :class:`WorkflowDecision`'s chosen combination on its route (DESIGN 7 v1.732).

        ``step_messages`` is a mapping of each step to its messages or a callable
        ``step_messages(step, results)``, ``results`` the earlier steps' :class:`CallResult`s.
        ``validate`` is None, one callable for every step or a mapping of step to callable. Each step
        runs its route alone, as a pinned call does, under its task's own bar when the route does not
        clear it; its records carry ``basis`` ``"workflow"`` and the tags ``workflow`` and
        ``workflow_run``. An :class:`AllModelsFailed` ends the run, as its ``error``; any other exception
        propagates. Every check runs before any ID, ``select``, provider call or record.
        From v1.734 ``signals`` and ``procedures`` are taken as ``.call`` takes them, and a step whose route
        is a cascade of its task or the ``id`` of one of ``procedures`` runs as a pinned ``.call`` with them
        runs it, with no fallback, its records carrying the cascade or procedure keys (DESIGN 7 v1.734).
        From v1.735 a step whose route fails falls back along its task's own ranked route, when that route
        clears the task's bar, under its ``max_fallbacks``, and the run's ``routes`` name the route that
        answered each step that returned (DESIGN 7 v1.735). From v1.736, given ``signals``, a cascade of any
        step's task whose ``id`` is a registry model is refused before any ID (DESIGN 7 v1.736).
        From v1.742 ``policy`` and ``exclude_models`` are taken as ``.call`` takes them: a step route they bar is
        refused before any ID, both go to each step's pinned and fallback ``select``, so a step falls back only onto
        routes they allow, and under a policy whose ``label`` is not None every record of the run carries it as
        ``policy`` (DESIGN 7 v1.742).
        From v1.748, given the ``workflow`` the decision was picked for, a chosen combination its ``checks`` bar
        is refused before any ID, and a step that checks an earlier step gives its pinned and fallback ``select``
        the model that answered that step as ``generator_model`` (DESIGN 7 v1.748).
        From v1.798, under a ``rate_limiter``, each step's route entries reserve at the step's own bound, its
        messages' estimated prompt tokens plus its task's expected output, batch when its task is ``batchable``, a
        refused entry moving the step on; a step whose last entry tried is refused raises that
        :class:`RateLimited`, its ``.run`` the :class:`WorkflowRun` so far, with the step as ``failed_step`` and the
        refusal as ``error`` (DESIGN 7 v1.798), while any other ``RateLimited`` propagates unchanged. From v1.1103
        that ``RateLimited``'s ``.health_moves`` holds each health skip of the step's own call, as its
        ``.throttle_moves`` holds that call's refusals (DESIGN 7 v1.1103).
        From v1.896 ``deadline_s``, checked as :meth:`call`'s is, bounds the whole run: one clock read after the checks,
        before the run's ID, and each step runs its route under it as :meth:`call` runs its own, its time counted from
        that read, so a step whose route loop finds it passed starts no entry and ends the run as a failed step, the
        entries it cut as ``.deadline_cut`` on what it raises, with its deadline record under a monitor carrying the
        run's tags, and a provider whose ``complete`` takes ``time_left_s`` gets the run's time left; no later step runs
        (DESIGN 7 v1.896). From v1.1074 ``tags`` is checked as in :meth:`call`, before its names (DESIGN 7 v1.1074).
        From v1.1076 each step's messages, after v1.732's ``list`` check, must hold only mappings: a mapping's steps
        are checked before ``tags``, a callable's return at its step before that step's select (DESIGN 7 v1.1076).
        From v1.1086 an executor whose ``provider`` is None raises ``ValueError`` first (DESIGN 7 v1.1086).
        """
        _check_provided(self.provider, "call_workflow")  # DESIGN 7 v1.1086: first, before the decision check
        if not isinstance(decision, WorkflowDecision):
            raise ValueError(f"decision must be a WorkflowDecision, got {type(decision).__name__}")
        chosen = decision.chosen
        if chosen.admitted is not True:
            raise ValueError(f"the chosen combination of workflow {_shown(decision.workflow)} was not admitted "
                             f"({chosen.reason}), so there is no pick to run")
        routes = tuple((step, route) for step, route in chosen.routes)
        steps = [step for step, _ in routes]
        for step in steps:
            if step not in self.router.tasks:
                raise KeyError(f"unknown task: {_shown(step)}")
        if signals is not None and not isinstance(signals, Mapping):  # DESIGN 7 v1.734: .call's words
            raise ValueError(f"signals must be None or a mapping, got {type(signals).__name__}")
        if not isinstance(procedures, (list, tuple)) \
                or not all(isinstance(proc, Procedure) for proc in procedures):
            raise ValueError("procedures must be a list or tuple of Procedure, "
                             f"got {type(procedures).__name__}")
        registry = self.router.registry
        by_proc: Dict[str, Procedure] = {}
        for proc in procedures:  # DESIGN 7 v1.734: select's checks (5.2 v1.577), before any ID
            if proc.id in by_proc:
                raise ValueError(f"two procedures have the id {_shown(proc.id)}")
            if proc.id in registry:
                raise ValueError(f"registry model {_shown(proc.id)} has the id of a procedure")
            by_proc[proc.id] = proc
        if signals is not None:  # DESIGN 7 v1.736: each step's select checks its cascades (5.2), so before any ID
            for step in steps:
                task = self.router.tasks[step]
                for cascade in task.cascades:
                    if cascade.id in registry:
                        raise ValueError(f"registry model {_shown(cascade.id)} has the id of a cascade "
                                         f"of task {_shown(task.name)}")
        step_cascades: Dict[str, Dict[str, object]] = {}
        for step, route in routes:
            if route in registry or route in by_proc:
                continue
            cascade = {c.id: c for c in self.router.tasks[step].cascades}.get(route)
            if cascade is None:
                raise ValueError(f"step {_shown(step)} route {_shown(route)} is no registry model, cascade of its task "
                                 f"or procedure of this run")
            if signals is None or cascade.signal not in signals or not callable(signals[cascade.signal]):
                raise ValueError(f"step {_shown(step)} route {_shown(route)} is a cascade that needs a callable for its "
                                 f"signal {_shown(cascade.signal)} in signals")
            step_cascades[step] = {route: cascade}
        if policy is not None and not isinstance(policy, Policy):  # DESIGN 7 v1.742: .call's words (select's)
            raise ValueError(f"policy must be None or a Policy, got {type(policy).__name__}")
        excluded = _exclusions(exclude_models)  # DESIGN 7 v1.742: read once, so a one-shot iterable serves every step;
        # from 5.2 v1.1091 checked as select checks it
        if policy is not None or excluded:  # DESIGN 7 v1.742: select_workflow's screen (4.8 v1.739 and v1.741)
            for step, route in routes:
                reason = self.router._step_route_rule(self.router.tasks[step], route, policy, set(excluded),
                                                      by_proc)
                if reason is not None:
                    raise ValueError(f"step {_shown(step)} route {_shown(route)} is {reason} under this run's policy or "
                                     f"exclusions")
        checked_by: Dict[str, str] = {}
        if workflow is not None:  # DESIGN 7 v1.748: after v1.742's checks, before the step_messages check
            if not isinstance(workflow, Workflow):
                raise ValueError(f"workflow must be None or a Workflow, got {type(workflow).__name__}")
            if workflow.id != decision.workflow:
                raise ValueError(f"workflow {_shown(workflow.id)} is not the decision's workflow {_shown(decision.workflow)}")
            if list(workflow.steps) != steps:
                raise ValueError(f"workflow {_shown(workflow.id)} has the steps {list(workflow.steps)}, "
                                 f"not the decision's {steps}")
            refused = self.router._check_rule(workflow, dict(routes), by_proc)
            if refused is not None:
                checking, checked, reason = refused
                chosen_routes = dict(routes)
                raise ValueError(f"step {_shown(checking)} route {_shown(chosen_routes[checking])} is {reason} for step "
                                 f"{_shown(checked)} route {_shown(chosen_routes[checked])} under the workflow's checks")
            checked_by = dict(workflow.checks)
        label = None if policy is None else policy.label  # DESIGN 7 v1.742: on every record, as .call's (8.1 v1.642)
        if isinstance(step_messages, Mapping):
            if sorted(step_messages) != sorted(steps):
                raise ValueError(f"step_messages must hold exactly the steps {steps}, "
                                 f"got {sorted(step_messages)}")
            for step in steps:
                if not isinstance(step_messages[step], list):
                    raise ValueError(f"step_messages for step {_shown(step)} must be a list, "
                                     f"got {type(step_messages[step]).__name__}")
                _check_messages(step_messages[step], f"step_messages for step {_shown(step)}")  # DESIGN 7 v1.1076
        elif not callable(step_messages):
            raise ValueError(f"step_messages must be a mapping of step to messages or a callable, "
                             f"got {type(step_messages).__name__}")
        call_tags = _call_tags(tags, ("workflow", "workflow_run"), "call_workflow")  # DESIGN 7 v1.1074, then v1.732
        if isinstance(validate, Mapping):
            if any(key not in steps for key in validate) or not all(callable(v) for v in validate.values()):
                raise ValueError(f"validate must map steps of {steps} to callables, got {_shown(dict(validate))}")
        elif validate is not None and not callable(validate):
            raise ValueError(f"validate must be None, a callable or a mapping of step to callable, "
                             f"got {type(validate).__name__}")
        seconds = _deadline_seconds(deadline_s)  # DESIGN 7 v1.896: after the checks before it, before any read
        deadline = None if seconds is None else (_clock_read(self.clock()), seconds)  # the run's one start read
        run_id = _call_id(self.id_factory())
        call_tags.update({"workflow": decision.workflow, "workflow_run": run_id})
        results: List[CallResult] = []
        costs: List[float] = []
        ran: List[Tuple[str, str]] = []
        for step, route in routes:
            if isinstance(step_messages, Mapping):
                messages = step_messages[step]
            else:
                messages = step_messages(step, tuple(results))
                if not isinstance(messages, list):
                    raise ValueError(f"step_messages returned {type(messages).__name__} for step {_shown(step)}, "
                                     f"not a list")
                _check_messages(messages, f"step_messages for step {_shown(step)}")  # DESIGN 7 v1.1076: before its select
            check = validate.get(step) if isinstance(validate, Mapping) else validate
            size = _count_prompt_tokens(messages)
            generator = None  # DESIGN 7 v1.748: the model that answered the step this one checks, if any
            if step in checked_by:
                generator = self._answering_model(results[steps.index(checked_by[step])], by_proc)
            # DESIGN 7 v1.732: a pin's rules 1 to 5h; v1.734: with .call's cascades and procedures
            # DESIGN 7 v1.742: and with the run's exclusions and policy, as .call passes them
            routed = self.router.select(step, flavor=decision.flavor, exclude_models=excluded, prompt_tokens=size,
                                        pin_route=route, allow_below_bar=True, cascades=signals is not None,
                                        procedures=procedures, policy=policy, generator_model=generator,
                                        live=True)  # DESIGN 7 v1.785
            routed = replace(routed, basis="workflow",
                             **self._step_fallbacks(step, route, decision.flavor, size, signals, procedures,
                                                    policy, excluded, generator))
            cascades = dict(step_cascades.get(step, {}))
            if signals is not None:  # DESIGN 7 v1.735: .call's check of a routed cascade, before any call
                by_id = {cascade.id: cascade for cascade in self.router.tasks[step].cascades}
                for entry in routed.fallbacks:
                    cascade = by_id.get(entry)
                    if cascade is None:
                        continue
                    if cascade.signal not in signals or not callable(signals[cascade.signal]):
                        raise ValueError(f"routed cascade {_shown(entry)} needs a callable for its "
                                         f"signal {_shown(cascade.signal)} in signals")
                    cascades[entry] = cascade
            answered: List[str] = []
            try:
                result = self._execute(step, routed, messages, dict(call_tags), check, (size, True),
                                       cascades, signals, by_proc, policy_label=label, answered=answered,
                                       deadline=deadline)  # DESIGN 7 v1.896: the run's start read and deadline
            except AllModelsFailed as exc:
                costs.extend(attempt.cost_usd for attempt in exc.attempts)
                return WorkflowRun(decision.workflow, run_id, tuple(ran) + routes[len(ran):], tuple(results),
                                   math.fsum(costs), step, exc)
            except RateLimited as exc:  # DESIGN 7 v1.798: raised, not returned, with the run so far
                if exc.decision is not routed:  # not the step's own refusal: unchanged (review iter-692 must-fix 1)
                    raise
                costs.extend(attempt.cost_usd for attempt in exc.attempts)
                exc.run = WorkflowRun(decision.workflow, run_id, tuple(ran) + routes[len(ran):], tuple(results),
                                      math.fsum(costs), step, exc)
                raise
            costs.extend(attempt.cost_usd for attempt in result.attempts)
            results.append(result)
            ran.append((step, answered[-1]))  # DESIGN 7 v1.735: the route that answered the step
        return WorkflowRun(decision.workflow, run_id, tuple(ran), tuple(results), math.fsum(costs))

    def _answering_model(self, result: CallResult, procedures: Mapping[str, Procedure]) -> Optional[str]:
        """The registry model that answered ``result`` (DESIGN 7 v1.748): its ``model``, a model's ID or a
        cascade's leg, else a procedure's named model, or None for a procedure naming none."""
        if result.model in self.router.registry:
            return result.model
        proc = procedures.get(result.model)
        if proc is not None and proc.model is not None and proc.model in self.router.registry:
            return proc.model
        return None

    def _step_fallbacks(self, step: str, route: str, flavor: str, size: int, signals, procedures,
                        policy: Optional[Policy] = None, excluded: Tuple[str, ...] = (),
                        generator: Optional[str] = None) -> dict:
        """A workflow step's fallbacks from its task's own ranked route (DESIGN 7 v1.735).

        The ``primary`` and then the ``fallbacks`` of an unpinned ``select`` of the step, its route left
        out, at most the task's ``max_fallbacks``, when that ``select`` ranks a route over the task's bar;
        none when ``max_fallbacks`` is 0, or the ``select`` raises ``NoModelClearsBar`` or ranks under the bar.
        From v1.742 that ``select`` gets the run's ``policy`` and exclusions, so it ranks only routes they allow,
        and from v1.748 the ``generator`` of a checking step, so it ranks none on that model or its family.
        """
        limit = self.router.tasks[step].max_fallbacks
        if limit == 0:
            return {}
        try:
            own = self.router.select(step, flavor=flavor, exclude_models=excluded, prompt_tokens=size,
                                     cascades=signals is not None, procedures=procedures, policy=policy,
                                     generator_model=generator, live=True)  # DESIGN 7 v1.785
        except NoModelClearsBar:
            return {}
        if own.below_bar:
            return {}
        fallbacks = tuple(entry for entry in (own.primary, *own.fallbacks) if entry != route)[:limit]
        return {"fallbacks": fallbacks,
                "below_bar_fallbacks": tuple(entry for entry in fallbacks if entry in own.below_bar_fallbacks)}

    def record_mode(self, decision, actual_mode: str, input_tokens: int,
                    tags: Optional[Mapping[str, str]] = None) -> dict:
        """Log the mode the agent took beside the mode ``decision`` advised (DESIGN 7 v1.687).

        ``decision`` is a :class:`DelegationDecision`, ``actual_mode`` ``"inline"`` or
        ``"delegate"`` and ``input_tokens`` the work's input size, an ``int`` >= 0. The mode record
        (8.1 v1.687) holds ``ts``, ``call_id``, the decision's ``task``, ``flavor`` and ``parent``,
        its ``mode`` as ``advised_mode``, ``actual_mode``, its ``reason``, ``input_tokens`` as
        ``work_input_tokens`` and ``tags``; it goes to the monitor when there is one, and a copy is returned. No router,
        provider or ledger call is made. A bad argument raises ``ValueError`` before any ID or record.
        """
        if not isinstance(decision, DelegationDecision):
            raise ValueError(f"decision must be a DelegationDecision, got {type(decision).__name__}")
        if not (isinstance(decision.mode, str) and decision.mode in (INLINE, DELEGATE)):
            raise ValueError(f"decision mode must be 'inline' or 'delegate', got {_shown(decision.mode)}")
        if not (isinstance(actual_mode, str) and actual_mode in (INLINE, DELEGATE)):
            raise ValueError(f"actual_mode must be 'inline' or 'delegate', got {_shown(actual_mode)}")
        if not isinstance(input_tokens, int) or isinstance(input_tokens, bool) or input_tokens < 0:
            raise ValueError(f"input_tokens must be an int >= 0, got {_shown(input_tokens)}")
        tags = _call_tags(tags)  # DESIGN 7 v1.687's check, which the entry points share from v1.1074
        rec = {"ts": _stamp(self.now()), "call_id": _call_id(self.id_factory()), "task": decision.task,
               "flavor": decision.flavor, "parent": decision.parent, "advised_mode": decision.mode,
               "actual_mode": actual_mode, "reason": decision.reason, "work_input_tokens": input_tokens, "tags": tags}
        if self.monitor is not None:
            self.monitor.record(rec)
        return dict(rec, tags=dict(rec["tags"]))

    def _execute(self, task_name: str, decision: RouteDecision, messages: List[dict],
                 call_tags: Dict[str, str],
                 validate: Optional[Callable[[str], object]],
                 size: Optional[Tuple[int, bool]] = None,
                 cascades: Optional[Dict[str, object]] = None,
                 signals: Optional[Mapping] = None,
                 procedures: Optional[Dict[str, Procedure]] = None,
                 shadow: Optional[str] = None,
                 pinned_by: Optional[str] = None,
                 policy_label: Optional[str] = None,
                 session_id: Optional[str] = None,
                 answered: Optional[List[str]] = None,
                 deadline: Optional[Tuple[float, float]] = None) -> CallResult:
        task = self.router.tasks[task_name]
        registry = self.router.registry
        call_id = _call_id(self.id_factory())
        pair = shadow_id = None
        if shadow is not None:  # DESIGN 7 and 8.1 v1.607: both IDs before any provider call
            shadow_id = _call_id(self.id_factory())
            if shadow_id == call_id:  # review iter-456 must-fix 1
                raise ValueError(f"id_factory returned {_shown(call_id)} again for the call's shadow")
            # 8.1 v1.618: and whether the call was given a check, on both calls' records
            pair = {"pair_id": call_id, "shadow": False, "checked": validate is not None}
        order = (decision.primary, *decision.fallbacks)
        attempts: List[Attempt] = []
        moves: List[dict] = []  # DESIGN 7 v1.596: each downgrade move so far, in order
        throttle = None
        if self.rate_limiter is not None:  # DESIGN 7 v1.792: the bound, the batch flag and the moves so far
            throttle = (_bound(task, decision, messages, size), task.batchable, [])
        health = None if self.open_after_errors is None else []  # DESIGN 7 v1.836: each skip so far
        scope = None
        if self.ledger is not None:  # DESIGN 7 v1.595: the hold's task, tags and sizes
            out = _expected_output(task, decision)

            def note(fields: dict) -> None:  # DESIGN 7 and 8.1 v1.598: a budget record
                if self.monitor is not None:
                    self.monitor.record({"ts": _stamp(self.now()), "call_id": call_id,
                                         "task": decision.task, **_policy_key(policy_label),
                                         "tags": dict(call_tags), **(pair or {}), **fields})

            # the fifth item collects this call's own downgrade refusals (7 v1.596)
            scope = (task_name, call_tags, None if size is None else size[0], out, [], note)

        def log(attempt: Attempt, final: bool, entry: str, cascade=None, escalated=None,
                keys: Optional[dict] = None, family: Optional[str] = None):
            attempts.append(attempt)
            if session_id is not None:  # DESIGN 7 v1.697
                self._keep(session_id, attempt)
            if self.monitor is not None:
                self.monitor.record(self._record(call_id, decision, registry, len(attempts) - 1,
                                                 final, attempt, call_tags, size, entry,
                                                 cascade, escalated, keys, family, moves, pair,
                                                 pinned_by, policy_label, session_id,
                                                 None if throttle is None else throttle[2], health))

        def refused(limited: RateLimited) -> None:  # DESIGN 7 v1.814
            self._throttled(call_id, decision, policy_label, call_tags, limited)

        def noted(seconds: float, elapsed: float, cut: List[str]) -> None:  # DESIGN 7 v1.878
            self._deadline_record(call_id, decision, policy_label, call_tags, seconds, elapsed, cut)

        try:
            result = self._entries(task_name, decision, messages, validate, cascades, signals,
                                   procedures, task, registry, call_id, order, attempts, log,
                                   scope, moves, answered, throttle, refused, health, deadline, noted)
        except BudgetExceeded as exc:
            exc.attempts, exc.decision = tuple(attempts), decision
            exc.health_moves = tuple(dict(move) for move in health or ())  # DESIGN 7 v1.1120: each skip so far
            raise
        # DESIGN 7 v1.607: only once the routed call has returned; v1.609: and never on an
        # answer of the shadow route's own model, a fallback or a cascade leg onto it
        if shadow is not None and result.model != shadow:
            if self.shadow_runner is None:
                # DESIGN 7 v1.904: with a deadline one read; none left sheds the shadow before its health read,
                # reservation, hold and provider call, writing nothing; a nan elapsed lets it run, as the loop's does
                if deadline is None or not _clock_read(self.clock()) - deadline[0] >= deadline[1]:
                    self._shadow(shadow, task_name, task, decision, messages, call_tags, validate,
                                 size, call_id, shadow_id, policy_label, deadline)
            else:  # DESIGN 7 v1.617: off the caller's path, on its own copy of the messages
                self.shadow_runner(self._job(shadow, task_name, task, decision,
                                             copy.deepcopy(messages), call_tags, validate, size,
                                             call_id, shadow_id, policy_label))
        return result

    def _job(self, *args) -> Callable[[], None]:
        """The shadow as one job with no argument, which runs it once (DESIGN 7 v1.617).

        A second call raises ``RuntimeError`` and writes nothing, so a runner that retries a job
        cannot give one pair two shadow records.
        """
        once = threading.Lock()

        def job() -> None:
            if not once.acquire(blocking=False):
                raise RuntimeError("this shadow job has already run; a job runs its shadow once")
            self._shadow(*args)

        return job

    def _shadow(self, model_id: str, task_name: str, task, decision: RouteDecision,
                messages: List[dict],
                call_tags: Dict[str, str], validate, size, pair_id: str, call_id: str,
                policy_label: Optional[str] = None, deadline=None) -> None:
        """One provider call of the shadow route, logged under its own call ID (7 v1.607).

        A ``ProviderError``, an invalid output or a refusal of its own reservation never
        reaches the caller; any other exception propagates, as in step 2. From v1.904 ``deadline``, None or the
        call's start read and ``deadline_s``, reaches its provider call as a route entry's does; a job passes none
        (7 v1.904).
        """
        registry = self.router.registry
        tags = dict(call_tags, shadow="true")
        pair = {"pair_id": pair_id, "shadow": True, "checked": validate is not None}  # 8.1 v1.618
        scope, refused = None, []
        if self.ledger is not None:
            out = _expected_output(task, decision)

            def note(fields: dict) -> None:
                if self.monitor is not None:
                    self.monitor.record({"ts": _stamp(self.now()), "call_id": call_id,
                                         "task": decision.task, **_policy_key(policy_label),
                                         "tags": dict(tags), **pair, **fields})
                # marked only once recorded: _attempt raises its own refusal right after this
                # returns, so a monitor's own exception is never taken for it (iter-456 should-fix 1)
                if fields.get("budget_event") == "refused":
                    refused.append(fields)

            scope = (task_name, tags, None if size is None else size[0], out, None, note)
        token, taken = object(), []  # DESIGN 7 v1.840: the shadow's read takes a trial as a route loop's does
        try:  # DESIGN 7 v1.841: the read inside the try, so a trial it takes goes back whatever follows
            if self.open_after_errors is not None and self._open_models((model_id,), token, taken):
                return  # DESIGN 7 v1.839: shed when its model is open, before its reservation, as a refusal sheds it
            if self.rate_limiter is not None:  # DESIGN 7 v1.792: as batch, before its hold; shed when refused
                try:
                    self.rate_limiter.reserve(model_id, _bound(task, decision, messages, size), batch=True)
                except RateLimited:
                    return
            try:
                attempt, completion, _ = self._attempt(model_id, messages, task, registry, scope, deadline)
            except BudgetExceeded:
                if refused:
                    return
                raise
            attempt, _ = self._checked(attempt, completion, validate)
            if self.monitor is not None:
                self.monitor.record(self._record(call_id, decision, registry, 0, True, attempt, tags,
                                                 size, model_id, pair=pair, policy_label=policy_label))
        finally:
            if taken:  # DESIGN 7 v1.840: a trial no provider call answered goes back, v1.841: a shed shadow's too
                self._give_back(taken, token)

    def _entries(self, task_name, decision, messages, validate, cascades, signals, procedures,
                 task, registry, call_id, order, attempts, log, scope, moves,
                 answered: Optional[List[str]] = None, throttle=None, refused=None,
                 health: Optional[List[dict]] = None, deadline=None, noted=None) -> CallResult:
        # DESIGN 7 v1.836 and v1.839: the route's models open at one clock read, each with its opening's end;
        # v1.840: and the trial of each one found ended that no other read holds, taken under this loop's token
        token, taken = object(), []
        try:  # DESIGN 7 v1.841: the read inside the try, so a trial it takes goes back whatever follows
            opened = {} if health is None else self._open_models(_route_models(order, cascades, procedures), token,
                                                                 taken)
            return self._route_loop(task_name, decision, messages, validate, cascades, signals, procedures, task,
                                    registry, call_id, order, attempts, log, scope, moves, answered, throttle,
                                    refused, health, opened, deadline, noted)
        finally:
            if taken:  # DESIGN 7 v1.840: a trial this loop took and no provider call answered goes back
                self._give_back(taken, token)

    def _route_loop(self, task_name, decision, messages, validate, cascades, signals, procedures, task,
                    registry, call_id, order, attempts, log, scope, moves, answered, throttle, refused,
                    health, opened, deadline=None, noted=None) -> CallResult:
        """The route loop of :meth:`_entries` over ``opened``, the route's open models at its read (DESIGN 7
        v1.836, v1.839; from v1.840 an ended opening whose trial another read holds maps to None), and from v1.876
        ``deadline``, None or the call's start read and ``deadline_s`` (DESIGN 7 v1.876). From v1.878 ``noted``, when
        given, writes a cut call's deadline record right before it raises (DESIGN 7 v1.878)."""
        moving = None  # DESIGN 7 v1.596: the last downgrade refusal while the call is moving
        limited = None  # DESIGN 7 v1.792: the rate limiter's refusal of the last entry tried, or None
        skips = _skipped(order, cascades, procedures, opened)
        final = max((i for i, entry in enumerate(order) if entry not in skips), default=-1)
        cut = None  # DESIGN 7 v1.876: once the deadline is reached, each entry not started, in order
        elapsed = None  # DESIGN 7 v1.878: the time since the start read at the last deadline read
        for position, entry in enumerate(order):
            if entry in skips:  # DESIGN 7 v1.836: before the move and refusal checks, which it leaves as they are
                health.extend(dict(move) for move in skips[entry])  # v1.839: a cascade's two open legs, in order
                continue
            if deadline is not None:  # DESIGN 7 v1.876: after the skip check, before any start; one read each
                if cut is None:
                    elapsed = _clock_read(self.clock()) - deadline[0]
                    if elapsed >= deadline[1]:
                        cut = []
                if cut is not None:  # no read once cut; the move and the refusal are left as they are
                    cut.append(entry)
                    continue
            last = position == final
            if moving is not None:
                if decision.below_bar or entry in decision.below_bar_fallbacks:
                    raise moving  # a move never lands under the bar
                moving = None
            limited = None  # DESIGN 7 v1.794: each entry tried clears the limiter's last refusal (iter-685 nit 2)
            proc = (procedures or {}).get(entry)
            if proc is not None and scope is not None and self._strict:
                refusal = self._strict_refusal(scope, proc.id)  # DESIGN 7 v1.597
                if refusal is not None:
                    scope[5](_refused(refusal))  # DESIGN 7 v1.598
                    if refusal.budget.mode != "downgrade":
                        raise refusal
                    moving = refusal
                    moves.append({"entry": entry, "model": proc.id,
                                  "budget": refusal.budget.name})
                    continue
            if proc is not None:  # a downgrade refusal inside the run ends the call (7 v1.596)
                text = self._procedure(proc, messages, task, registry, validate, log, last,
                                       scope, decision, throttle, opened, health, deadline)
                if text is not None:
                    if answered is not None:  # DESIGN 7 v1.735: the entry that answered
                        answered.append(entry)
                    return CallResult(call_id, text, entry, tuple(attempts), decision)
                continue
            try:
                result = self._entry(entry, cascades, signals, messages, task, registry, scope,
                                     validate, log, last, call_id, attempts, decision, throttle,
                                     opened, health, deadline)
            except BudgetExceeded as exc:
                if scope is None or not any(own is exc for own in scope[4]):
                    raise  # not this call's own downgrade refusal (review iter-444 must-fix 1)
                moving = exc  # DESIGN 7 v1.596: no call was made; move on along the route
                moves.append({"entry": entry, "model": exc.model, "budget": exc.budget.name})
                continue
            if isinstance(result, RateLimited):  # DESIGN 7 v1.792 and v1.794: the entry or a leg refused
                limited = result
                continue
            if result is not None:
                if answered is not None:  # DESIGN 7 v1.735: the entry that answered
                    answered.append(entry)
                return result
        if moving is not None:
            moving.deadline_cut = tuple(cut or ())  # DESIGN 7 v1.877: the entries a deadline cut, () with none
            if cut and noted is not None:  # DESIGN 7 v1.878: its deadline record, right before it raises
                noted(deadline[1], elapsed, cut)
            raise moving
        if limited is not None:  # DESIGN 7 v1.792: the last entry tried was refused
            limited.attempts, limited.decision = tuple(attempts), decision
            limited.throttle_moves = tuple(dict(move) for move in throttle[2])  # DESIGN 7 v1.793: each refused entry
            limited.call_id = call_id  # DESIGN 7 v1.813: the call's ID, a workflow step's own, as its records carry it
            limited.deadline_cut = tuple(cut or ())  # DESIGN 7 v1.877: as on a move; its throttle record leaves it out
            limited.health_moves = tuple(dict(move) for move in health or ())  # DESIGN 7 v1.1103: each skip so far
            if refused is not None:  # DESIGN 7 v1.814: its throttle record, right before it raises
                refused(limited)
            if cut and noted is not None:  # DESIGN 7 v1.878: after the throttle record
                noted(deadline[1], elapsed, cut)
            raise limited
        message = f"all {len(attempts)} routed models failed for task {_shown(task_name)}"
        if health:  # DESIGN 7 v1.836: only after a skip
            message += f"; {len(health)} skipped while open"
        if cut:  # DESIGN 7 v1.876: only after a cut
            message += f"; {len(cut)} not tried past the deadline"
        failed = AllModelsFailed(message, tuple(attempts), decision)
        failed.health_moves = tuple(dict(move) for move in health or ())
        failed.deadline_cut = tuple(cut or ())  # DESIGN 7 v1.876
        if cut and noted is not None:  # DESIGN 7 v1.878
            noted(deadline[1], elapsed, cut)
        raise failed

    def _open_models(self, models, token, taken) -> Dict[str, Optional[float]]:
        """Each of ``models`` that is open at one clock read, read only when one of them holds an opening, with the
        clock time that opening ends (DESIGN 7 v1.836; from v1.839 a route's cascade legs and procedure models, and a
        shadow's). From v1.840 an opening found ended is held for one trial, its run kept: a read that finds no other
        read's trial of the model takes it under ``token`` and appends the model to ``taken``, leaving it out, so the
        caller tries it; one that finds another's maps the model to None, so the caller skips it (DESIGN 7 v1.840)."""
        with self._health_lock:
            ends = {model: self._health[model][1] for model in models
                    if model in self._health and self._health[model][1] is not None}
            if not ends:
                return {}
            now = _clock_read(self.clock())
            opened: Dict[str, Optional[float]] = {}
            for model, until in ends.items():
                if now < until:
                    opened[model] = until
                elif self._trials.setdefault(model, token) is token:  # DESIGN 7 v1.840: this read takes the trial
                    taken.append(model)
                else:  # DESIGN 7 v1.840: another read's trial of the model has not answered
                    opened[model] = None
        return opened

    def _give_back(self, taken, token) -> None:
        """Each trial of ``taken`` still held under ``token``, which no provider call answered, given back with its
        ended end held, so the next read takes it (DESIGN 7 v1.840)."""
        with self._health_lock:
            for model in taken:
                if self._trials.get(model) is token:
                    del self._trials[model]

    def _health_error(self, model_id: str, at: float) -> None:
        """One more provider error in ``model_id``'s run, which answers any trial of the model, whichever call made it
        (DESIGN 7 v1.840); at the count it opens the model until ``at`` plus ``open_for_s`` (DESIGN 7 v1.836), never
        shortening an opening it holds (v1.837)."""
        with self._health_lock:
            state = self._health.setdefault(model_id, [0, None])
            state[0] += 1
            self._trials.pop(model_id, None)  # DESIGN 7 v1.840: an error answers any trial, whichever call made it
            if state[0] >= self.open_after_errors:
                end = at + self.open_for_s  # DESIGN 7 v1.837: the later end, as RateLimiter.close keeps it
                state[1] = end if state[1] is None else max(state[1], end)

    def _health_answer(self, model_id: str) -> None:
        """A completion ends ``model_id``'s run and any opening (DESIGN 7 v1.836), and answers any trial of the
        model, whichever call made it (DESIGN 7 v1.840)."""
        with self._health_lock:
            self._health.pop(model_id, None)
            self._trials.pop(model_id, None)  # DESIGN 7 v1.840: and any trial, whichever call made it

    def _entry(self, entry, cascades, signals, messages, task, registry, scope, validate, log,
               last, call_id, attempts, decision, throttle=None, opened=None, health=None, deadline=None):
        """Run one plain or cascade route entry: its result, None to move on, or the rate limiter's
        refusal of the entry or of a cascade leg, its move appended, to move on with (DESIGN 7 v1.792
        and v1.794); under a health rule an open cheap leg hands up and an open strong leg ends the
        entry, each skip appended to ``health`` (DESIGN 7 v1.839). Each provider call takes ``deadline``, None or
        the call's start read and ``deadline_s`` (DESIGN 7 v1.884), and from v1.905 the strong leg's makes no call
        with none left whatever the provider's signature (DESIGN 7 v1.905)."""
        opened = opened or {}
        cascade = (cascades or {}).get(entry)
        if cascade is None:
            if throttle is not None:  # DESIGN 7 v1.792: before the ledger's hold and the call
                refused = self._reserve(entry, entry, throttle)
                if refused is not None:
                    return refused
            attempt, text = self._checked(*self._run(entry, messages, task, registry,
                                                     scope, deadline), validate)
            log(attempt, text is not None or last, entry)
            if text is not None:
                return CallResult(call_id, text, entry, tuple(attempts), decision)
            return None
        # DESIGN 7 v1.537: the cheap model first; a ProviderError or a truthy signal
        # hands the call up to a fresh call of the strong model on the same messages
        if cascade.cheap in opened:  # DESIGN 7 v1.839: an open cheap leg hands up, with no reservation or record
            health.append({"entry": entry, "model": cascade.cheap, "until": opened[cascade.cheap]})
        else:
            if throttle is not None:  # DESIGN 7 v1.794: the cheap leg before the cheap call
                refused = self._reserve(entry, cascade.cheap, throttle)
                if refused is not None:
                    return refused
            attempt, completion = self._run(cascade.cheap, messages, task, registry, scope, deadline)
            if completion is not None and not signals[cascade.signal](completion.text):
                attempt, text = self._checked(attempt, completion, validate)
                log(attempt, text is not None or last, entry, cascade, False)
                if text is not None:
                    return CallResult(call_id, text, cascade.cheap, tuple(attempts), decision)
                return None
            # DESIGN 7 v1.839: the last record of the entry, so `final` on the last one, when the strong leg is open
            log(attempt, cascade.strong in opened and last, entry, cascade, True)
        if cascade.strong in opened:  # DESIGN 7 v1.839: an open strong leg ends the entry, with no reservation or call
            health.append({"entry": entry, "model": cascade.strong, "until": opened[cascade.strong]})
            return None
        if throttle is not None:  # DESIGN 7 v1.794: the strong leg only on a hand-up, after the cheap leg's record
            refused = self._reserve(entry, cascade.strong, throttle)
            if refused is not None:
                return refused
        # DESIGN 7 v1.905: the strong leg takes the no-call check whatever the provider's signature
        attempt, text = self._checked(*self._run(cascade.strong, messages, task, registry,
                                                 scope, deadline, any_provider=True), validate)
        log(attempt, text is not None or last, entry, cascade, True)
        if text is not None:
            return CallResult(call_id, text, cascade.strong, tuple(attempts), decision)
        return None

    def _reserve(self, entry: str, model: str, throttle, tokens: Optional[int] = None) -> Optional[RateLimited]:
        """Reserve ``model`` for route entry ``entry`` at the call's bound, or ``tokens`` when given, and its
        batch flag: None when admitted, else the refusal, with no hold, call or attempt, its move appended to
        the call's ``throttle_moves`` (DESIGN 7 v1.792, v1.794 and v1.795); from v1.799 to v1.815 a pair's root
        or leaf for the pair's ID, at that side's tokens, which :meth:`_reserve_pair` reserves together from v1.816."""
        try:
            self.rate_limiter.reserve(model, throttle[0] if tokens is None else tokens, batch=throttle[1])
        except RateLimited as exc:
            throttle[2].append({"entry": entry, "model": exc.model, "limit": exc.limit,
                                "batch": exc.batch})
            return exc
        return None

    def _reserve_pair(self, entry: str, sides: Tuple[str, str], sizes, throttle) -> Optional[RateLimited]:
        """Reserve a pair's root and leaf, each at its input plus output tokens, in one
        :meth:`RateLimiter.reserve_all` with the call's batch flag: None when both are admitted, else the refusal,
        neither counted, its move appended to the call's ``throttle_moves`` as :meth:`_reserve` appends one
        (DESIGN 7 v1.799 and v1.816)."""
        try:
            self.rate_limiter.reserve_all(tuple((side, tokens_in + tokens_out)
                                                for side, (tokens_in, tokens_out) in zip(sides, sizes)),
                                          batch=throttle[1])
        except RateLimited as exc:
            throttle[2].append({"entry": entry, "model": exc.model, "limit": exc.limit,
                                "batch": exc.batch})
            return exc
        return None

    def _strict_refusal(self, scope, model: str) -> Optional[BudgetExceeded]:
        """The refusal of a procedure entry by a strict budget that applies, whose tool cost has
        no bound: the first strict ``refuse`` budget, else ``downgrade``; no other budget is read
        (DESIGN 7 v1.597, review iter-445 should-fix 1)."""
        applying = [budget for budget in self.ledger.budgets
                    if budget.strict and budget.applies(scope[0], scope[1])]
        for mode in ("refuse", "downgrade"):
            for budget in applying:
                if budget.mode == mode:
                    at = self._at().get("at")
                    [(_, label)] = BudgetLedger._slots([budget], at)  # v1.598: its window
                    return BudgetExceeded(budget, self.ledger.spent_usd(budget.name, at),
                                          self.ledger.held_usd(budget.name, at), 0.0, model,
                                          unbounded=True, window=label)
        return None

    def _at(self) -> dict:
        """``{"at": now()}`` for a ledger with a day or month budget, else ``{}`` (7 v1.596)."""
        if any(budget.window != "total" for budget in self.ledger.budgets):
            return {"at": _stamp(self.now())}
        return {}

    def _procedure(self, proc: Procedure, messages: List[dict], task, registry, validate, log,
                   last: bool, scope=None, decision=None, throttle=None, opened=None,
                   health=None, deadline=None) -> Optional[str]:
        """Run one procedure entry (DESIGN 7 v1.578): its accepted output, or None to move on.

        Each model call of the handle is an attempt of the procedure's model, a ``ProviderError``
        raised into ``fn`` after its record; then one closing attempt under the procedure's ID.
        Under a rate limiter each model call first reserves the model at its own messages' bound, a
        refusal raised into ``fn`` with no hold, call or record (DESIGN 7 v1.795).
        A provider exception other than ``ProviderError`` propagates once the run has ended, and a
        later call of the handle within its bound raises it again without reaching the provider.
        Under a health rule a call on an open model raises a ``ProviderError`` into ``fn`` with no
        reservation, hold, call or record, its skip appended to ``health`` (DESIGN 7 v1.839).
        Each model call takes ``deadline`` as a plain entry's provider call does (DESIGN 7 v1.884), and from v1.905
        makes no call with none left whatever the provider's signature (DESIGN 7 v1.905). From v1.908, with a
        deadline, ``fn`` reads the time left through ``handle.time_left_s()``, one clock read each; a clock that
        raises there is a bug, as in a model call (DESIGN 7 v1.908).
        """
        names = {"procedure": proc.name, "procedure_version": proc.version}
        state = {"calls": 0, "bug": None}

        def call(call_messages: List[dict]) -> str:
            if state["bug"] is not None:
                raise state["bug"]
            if opened and proc.model in opened:  # DESIGN 7 v1.839: before its reservation, as a plain skip is
                until = opened[proc.model]
                health.append({"entry": proc.id, "model": proc.model, "until": until})
                if until is None:  # DESIGN 7 v1.840: another call holds the model's trial
                    raise ProviderError(f"model {_shown(proc.model)} has a trial in another call: no provider call")
                raise ProviderError(f"model {_shown(proc.model)} is open until {_shown(until)}: no provider call")
            if throttle is not None:  # DESIGN 7 v1.795: at this call's own bound, before its hold and call
                refused = self._reserve(proc.id, proc.model, throttle,
                                        _bound(task, decision, call_messages, None))
                if refused is not None:
                    raise refused  # into fn, as the RateLimited itself: no attempt, no record
            try:
                attempt, completion, exc = self._attempt(
                    proc.model, call_messages, task, registry,
                    None if scope is None else (scope[0], scope[1], None, scope[3], None,
                                                scope[5]), deadline, any_provider=True)  # DESIGN 7 v1.905
            except Exception as bug:  # a bug, not an outage: it leaves .call (7 step 2)
                state["bug"] = bug
                raise
            state["calls"] += 1  # a call with a record: made, or not made with no time left (7 v1.884, v1.905)
            try:
                log(attempt, False, proc.id, keys=dict(names))
            except Exception as bug:  # DESIGN 8.2 v1.951: the record's own error is a bug, never the procedure's
                state["bug"] = bug
                raise
            if completion is None:
                raise exc
            return completion.text

        def time_left() -> float:  # DESIGN 7 v1.908: one read per call of handle.time_left_s()
            if state["bug"] is not None:
                raise state["bug"]
            try:
                now = _clock_read(self.clock())
            except Exception as bug:  # a bug, as in call: it leaves .call once the run has ended
                state["bug"] = bug
                raise
            return deadline[1] - (now - deadline[0])

        value = copy.deepcopy(messages)  # an error of the copy is the caller's: it propagates
        start = _clock_read(self.clock())
        run, error = None, None
        try:
            if deadline is None:  # DESIGN 7 v1.908: no time_left, so the handle's reads give None
                run = proc.run(value, call)
            else:
                run = proc.run(value, call, time_left=time_left)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        if state["bug"] is not None:
            raise state["bug"]
        latency_ms = _latency_ms(_clock_read(self.clock()) - start)  # DESIGN 7 v1.937
        text = None
        if run is None:
            attempt = Attempt(proc.id, "error", error, latency_ms, 0, 0, 0.0)
        elif validate is not None and not validate(run.output):
            attempt = Attempt(proc.id, "invalid", "validation failed", latency_ms, 0, 0,
                              run.tool_cost_usd)
        else:
            attempt = Attempt(proc.id, "ok", None, latency_ms, 0, 0, run.tool_cost_usd)
            text = run.output
        keys = dict(names, model_calls=state["calls"],
                    tool_calls=None if run is None else run.tool_calls,
                    tool_cost_usd=None if run is None else run.tool_cost_usd)
        family = "" if proc.model is None else registry.get(proc.model).family
        if scope is not None:  # DESIGN 7 v1.595: the tool cost, spent with no hold
            for event in self.ledger.charge(scope[0], scope[1], attempt.cost_usd, **self._at()):
                scope[5](_warned(event))  # DESIGN 7 v1.598
        log(attempt, text is not None or last, proc.id, keys=keys, family=family)
        return text

    def _run(self, model_id: str, messages: List[dict], task, registry, scope=None, deadline=None,
             any_provider: bool = False):
        """One timed provider call: its attempt, ``ok`` or ``error``, and the completion or None.

        A route with provider options passes a new copy of them as ``options``; any other route
        calls the provider as before v1.574 (DESIGN 7 v1.574). ``deadline`` and ``any_provider`` are
        :meth:`_provider_call`'s.
        """
        attempt, completion, _ = self._attempt(model_id, messages, task, registry, scope, deadline, any_provider)
        return attempt, completion

    def _attempt(self, model_id: str, messages: List[dict], task, registry, scope=None, deadline=None,
                 any_provider: bool = False):
        """``_run``'s attempt and completion, and the ``ProviderError`` caught or None.

        With a ``scope`` (task, tags, prompt tokens or None, output tokens, and the list of the
        call's own downgrade refusals or None) the ledger holds the call's list-price estimate
        before it and settles the attempt's cost after (7 v1.595 and v1.596).
        """
        if scope is None:
            return self._provider_call(model_id, messages, task, registry, deadline, any_provider)
        name, tags, prompt, out, refused, note = scope
        size_in = _count_prompt_tokens(messages) if prompt is None else prompt
        estimate = float(registry.get(model_id).cost(size_in, out)) if model_id in registry else 0.0
        extra = self._at()
        if self._strict:  # DESIGN 7 v1.597: None for a model outside the registry
            extra["bound_usd"] = (billing_bound(registry.get(model_id))
                                  if model_id in registry else None)
        try:
            hold = self.ledger.reserve(name, tags, estimate, model_id, **extra)
        except BudgetExceeded as exc:
            note(_refused(exc))  # DESIGN 7 v1.598: a refusal of this call's own reservation
            if refused is not None and exc.budget.mode == "downgrade":
                refused.append(exc)  # a refusal of this call's own reservation may move it
            raise
        cost = None if self._strict else 0.0  # 7 v1.597: a raised call's cost is not known
        try:
            result = self._provider_call(model_id, messages, task, registry, deadline, any_provider)
            cost = result[0].cost_usd
            return result
        finally:
            if cost is None:  # DESIGN 7 v1.597: a strict budget adds the bound it held
                events = self.ledger.settle_unpriced(hold)
            else:
                events = self.ledger.settle(hold, cost)
            for event in events:  # DESIGN 7 v1.598: each crossing right after its settle; a
                # monitor error here propagates in place of the call's own (review iter-446 nit 4)
                note(_warned(event))

    def _provider_call(self, model_id: str, messages: List[dict], task, registry, deadline=None,
                       any_provider: bool = False):
        """One provider call and its attempt. With ``deadline``, the call's start read and ``deadline_s``, a provider
        whose ``complete`` takes ``time_left_s`` is passed the time left at the latency read, and none left makes no
        call: an ``error`` attempt with no second read; a time left that is not finite passes no keyword (DESIGN 7
        v1.884). From v1.905 ``any_provider``, true for a cascade's strong leg and each model call of a procedure's
        handle, makes no call with none left whatever the provider's signature, and passes ``time_left_s`` still only
        to a provider that takes it (DESIGN 7 v1.905). From v1.937 a completion whose ``input_tokens`` or
        ``output_tokens`` is no ``int`` >= 0, or is one too large for a float, raises ``ValueError`` naming the model
        and the key, after the health count and before ``Model.cost``, and a latency that is not a finite number
        above 0 is written as 0.0 (DESIGN 7 v1.937). From v1.1185 one above ``2**53`` raises too (DESIGN 7 v1.1185)."""
        options = registry.get(model_id).provider_options if model_id in registry else {}
        start = _clock_read(self.clock())
        extra = {}
        takes = deadline is not None and _takes_time_left(self.provider)  # DESIGN 7 v1.884: no read without one
        if takes or (deadline is not None and any_provider):  # DESIGN 7 v1.905: at the same start read
            left = deadline[1] - (start - deadline[0])
            if left <= 0:  # no call: no health count, no close, no second read; nan compares false
                exc = ProviderError(f"deadline of {_shown(deadline[1])} s reached before the provider call")
                return Attempt(model_id, "error", f"{type(exc).__name__}: {exc}", 0.0, 0, 0, 0.0), None, exc
            if takes and math.isfinite(left):  # DESIGN 7 v1.905: the keyword only to a provider that takes it
                extra["time_left_s"] = left
        try:
            if options:
                completion = self.provider.complete(model_id, messages, task.timeout_s,
                                                    options=options, **extra)
            else:
                completion = self.provider.complete(model_id, messages, task.timeout_s, **extra)
        except ProviderError as exc:
            end = _clock_read(self.clock())
            latency_ms = _latency_ms(end - start)  # DESIGN 7 v1.937
            if self.rate_limiter is not None:  # DESIGN 7 v1.812: before the settle and any record
                self._close(model_id, exc)
            if self.open_after_errors is not None:  # DESIGN 7 v1.836: the latency read, so no added clock read
                self._health_error(model_id, end)
            return Attempt(model_id, "error", f"{type(exc).__name__}: {exc}",
                           latency_ms, 0, 0, 0.0), None, exc
        latency_ms = _latency_ms(_clock_read(self.clock()) - start)  # DESIGN 7 v1.937
        if self.open_after_errors is not None:  # DESIGN 7 v1.836: the provider answered
            self._health_answer(model_id)
        _check_counts(model_id, completion)  # DESIGN 7 v1.937: after the health count, before Model.cost
        # DESIGN 7 v1.589: a provider's own completion type may hold only the three v1.588 fields
        cached = getattr(completion, "cached_input_tokens", None)
        write = getattr(completion, "cache_write_tokens", None)
        cost = float(registry.get(model_id).cost(
            completion.input_tokens, completion.output_tokens,
            cached_input_tokens=0 if cached is None else cached,
            cache_write_tokens=0 if write is None else write))  # a refused count is a bug: raise
        return Attempt(model_id, "ok", None, latency_ms, completion.input_tokens,
                       completion.output_tokens, cost, cached, write), completion, None

    def _close(self, model_id: str, exc: ProviderError) -> None:
        """Close ``model_id`` in the rate limiter when ``exc``'s ``status`` is the int 429, for its ``retry_after``,
        read as None when absent or when ``ProviderError``'s own check refuses it, so a :class:`RateLimiter`'s
        ``close_s`` applies, either capped at its ``max_close_s`` (DESIGN 7 v1.812); when it is the int 503, for that
        ``retry_after`` alone, so a 503 whose ``retry_after`` is read as None closes nothing (DESIGN 7 v1.871);
        any other ``status`` closes nothing."""
        status = getattr(exc, "status", None)
        if not isinstance(status, int) or status not in (429, 503):
            return
        retry_after = getattr(exc, "retry_after", None)
        seconds = None if retry_after is None else _seconds(retry_after)
        if seconds is None and status == 503:  # DESIGN 7 v1.871: a 503 that names no time closes nothing
            return
        self.rate_limiter.close(model_id, seconds)

    @staticmethod
    def _checked(attempt: Attempt, completion, validate):
        """The attempt as ``validate`` leaves it, and the accepted text or None."""
        if completion is None:
            return attempt, None
        if validate is not None and not validate(completion.text):
            return replace(attempt, outcome="invalid", error="validation failed"), None
        return attempt, completion.text

    def _throttled(self, call_id: str, decision, label: Optional[str], tags: Dict[str, str],
                   limited: RateLimited) -> None:
        """Write the throttle record of a call about to raise its own ``RateLimited``, when a monitor is set
        (DESIGN 7 and 8.1 v1.814): the call's ID, task, flavor, any policy label and tags, then its attempts'
        number and a copy of each refusal's move, and from v1.1103 a copy of each health rule skip's move after any skip
        (DESIGN 7 and 8.1 v1.1103)."""
        if self.monitor is not None:
            self.monitor.record({"ts": _stamp(self.now()), "call_id": call_id, "task": decision.task,
                                 "flavor": decision.flavor, **_policy_key(label), "tags": dict(tags),
                                 "throttle_event": "refused", "attempts": len(limited.attempts),
                                 "throttle_moves": [dict(move) for move in limited.throttle_moves],
                                 **({"health_moves": [dict(move) for move in limited.health_moves]}
                                    if limited.health_moves else {})})  # DESIGN 8.1 v1.1103: only after a skip

    def _deadline_record(self, call_id: str, decision, label: Optional[str], tags: Dict[str, str], seconds: float,
                         elapsed: float, cut: List[str]) -> None:
        """Write the deadline record of a call whose deadline cut ``cut``, about to raise, when a monitor is set
        (DESIGN 7 and 8.1 v1.878): the call's ID, task, flavor, any policy label and tags, then ``deadline_s``, the
        seconds from the call's start read to the read that cut and the entries not started, in route order."""
        if self.monitor is not None:
            self.monitor.record({"ts": _stamp(self.now()), "call_id": call_id, "task": decision.task,
                                 "flavor": decision.flavor, **_policy_key(label), "tags": dict(tags),
                                 "deadline_event": "cut", "deadline_s": seconds, "elapsed_s": elapsed,
                                 "deadline_cut": list(cut)})

    def _record(self, call_id: str, decision: RouteDecision, registry, index: int,
                final: bool, attempt: Attempt, tags: Dict[str, str],
                size: Optional[Tuple[int, bool]] = None, entry: Optional[str] = None,
                cascade=None, escalated: Optional[bool] = None, keys: Optional[dict] = None,
                family: Optional[str] = None, moves: Optional[List[dict]] = None,
                pair: Optional[dict] = None, pinned_by: Optional[str] = None,
                policy_label: Optional[str] = None, session_id: Optional[str] = None,
                throttles: Optional[List[dict]] = None, health: Optional[List[dict]] = None) -> dict:
        model = registry.get(attempt.model) if family is None else None  # None: a closing record
        record = {
            "ts": _stamp(self.now()),
            "call_id": call_id,
            "task": decision.task,
            "flavor": decision.flavor,
            "model": attempt.model,
            "family": model.family if model is not None else family,
            "attempt": index,
            "final": final,
            "outcome": attempt.outcome,
            "error": attempt.error,
            "latency_ms": attempt.latency_ms,
            "input_tokens": attempt.input_tokens,
            "output_tokens": attempt.output_tokens,
        }
        for name in ("cached_input_tokens", "cache_write_tokens"):  # DESIGN 8.1 v1.589
            if getattr(attempt, name) is not None:
                record[name] = getattr(attempt, name)
        record.update({
            "cost_usd": attempt.cost_usd,
            "routing_cost_usd": attempt.cost_usd if decision.flavor == "cost_effective" else 0.0,
        })
        if model is not None and model.pricing_basis == "self_hosted":  # DESIGN 8.1 v1.584
            record["pricing_basis"] = "self_hosted"
        record["below_bar"] = decision.below_bar
        # v1.537: by the route entry, so both attempts of a cascade entry share it
        if (attempt.model if entry is None else entry) in decision.below_bar_fallbacks:
            record["below_bar_fallback"] = True
        record["basis"] = decision.basis
        if pinned_by is not None:  # DESIGN 8.1 v1.639: a pinned call's tag
            record["pinned_by"] = pinned_by
        record.update(_policy_key(policy_label))  # DESIGN 8.1 v1.642: after any pinned_by
        record["tags"] = dict(tags)
        record["slice"] = decision.slice
        if session_id is not None:  # DESIGN 8.1 v1.697: right after slice
            record["session_id"] = session_id
        if pair is not None:  # DESIGN 8.1 v1.607: a shadowed call's records
            record.update(pair)
        if cascade is not None:
            record["cascade"] = cascade.id
            record["escalated"] = escalated
        if keys is not None:  # DESIGN 8.1 v1.578: a procedure entry's records
            record.update(keys)
        if moves:  # DESIGN 8.1 v1.596: the downgrade moves before this record
            record["budget_moves"] = [dict(move) for move in moves]
        if throttles:  # DESIGN 8.1 v1.792: the rate limiter's refusals before this record
            record["throttled"] = True
            record["throttle_moves"] = [dict(move) for move in throttles]
        if health:  # DESIGN 8.1 v1.836: the health rule's skips before this record
            record["health_moves"] = [dict(move) for move in health]
        if size is not None:
            record["prompt_tokens"], record["prompt_tokens_estimated"] = size
        if decision.failure_policy != "none":  # DESIGN 8.1 v1.567: the last key
            record["expected_cost_per_success_usd"] = decision.expected_cost_per_success_usd
        return record


def _route_models(order, cascades, procedures) -> List[str]:
    """Each model a route loop may call: a plain entry, a cascade's cheap and strong legs, and a procedure's model
    when it names one (DESIGN 7 v1.839)."""
    models = []
    for entry in order:
        if entry in (cascades or {}):
            models += [cascades[entry].cheap, cascades[entry].strong]
        elif entry in (procedures or {}):
            if procedures[entry].model is not None:
                models.append(procedures[entry].model)
        else:
            models.append(entry)
    return models


def _skipped(order, cascades, procedures, opened: Dict[str, Optional[float]]) -> Dict[str, List[dict]]:
    """Each entry skipped whole, with its moves: a plain entry whose model is open (DESIGN 7 v1.836) and a cascade
    whose two legs are open, its cheap leg's move first (v1.839)."""
    skips = {}
    for entry in order:
        if not opened or entry in skips or entry in (procedures or {}):
            continue
        cascade = (cascades or {}).get(entry)
        if cascade is None:
            if entry in opened:
                skips[entry] = [{"entry": entry, "model": entry, "until": opened[entry]}]
        elif cascade.cheap in opened and cascade.strong in opened:
            skips[entry] = [{"entry": entry, "model": leg, "until": opened[leg]}
                            for leg in (cascade.cheap, cascade.strong)]
    return skips


def _pair_splits(registry, entry: str) -> List[Tuple[str, str]]:
    """Each way ``entry``, no registry ID itself, splits into a registry root and a registry leaf
    joined by ``+``, as ``select_pair`` names a pair (DESIGN 7 v1.684 and v1.685)."""
    if entry in registry:
        return []
    return [(entry[:i], entry[i + 1:]) for i, char in enumerate(entry)
            if char == "+" and entry[:i] in registry and entry[i + 1:] in registry]


def _latency_ms(seconds) -> float:
    """An attempt's ``latency_ms`` from the seconds between its two clock reads: that times 1000 as a ``float``
    when it is above 0 and finite, else 0.0, so a clock that steps back or gives NaN or an infinity writes no
    latency ``report`` refuses (DESIGN 7 v1.937, row REC5)."""
    ms = float(seconds * 1000.0)
    return ms if 0.0 < ms < math.inf else 0.0


def _check_counts(model_id: str, completion) -> None:
    """Refuse a completion's ``input_tokens`` or ``output_tokens``, the first in that order, each checked whole,
    that is no ``int`` >= 0 (a ``bool`` is not one) or too large for a float (DESIGN 7 v1.937, row REC5) or, next,
    above ``2**53`` (``_MAX_TOKENS``) (DESIGN 7 v1.1185, row COMPTOK1), before ``Model.cost`` prices it: a provider
    bug, not an outage. Each value is shown by ``repr``, or by its type when that raises, and compared as
    ``operator.index`` reads it, so an ``int`` subclass whose comparisons lie is judged by its true value (DESIGN 7
    v1.1190, row IDX1)."""
    for key in ("input_tokens", "output_tokens"):
        value, at = getattr(completion, key), f"provider completion of {_shown(model_id)}: {key}"
        if not isinstance(value, int) or isinstance(value, bool) or operator.index(value) < 0:
            raise ValueError(f"{at} must be an int >= 0, got {_shown(value)}")
        try:
            float(value)
        except OverflowError:
            raise ValueError(f"{at} is too large for a float to price, got {_shown(value)}") from None
        if operator.index(value) > _MAX_TOKENS:  # DESIGN 7 v1.1185: after v1.937's two checks of this key
            raise ValueError(f"{at} must be at most 2**53, got {_shown(value)}")


def _shown(value) -> str:
    """``value``'s ``repr``, or, when that raises (an int with more digits than ``repr()`` writes, or a
    ``__repr__`` that raises), ``a value of type <type> whose repr raised``, so a refusal still names the model and
    the key (DESIGN 7 v1.937, review iter-876 must-fix 1)."""
    try:
        return repr(value)
    except Exception:
        return f"a value of type {type(value).__name__} whose repr raised"


def _pair_run(run, pair: str) -> Tuple[Tuple[int, int, int, int], Tuple[int, int]]:
    """A harness's four side counts, its return value checked (DESIGN 7 v1.678), then each count and each kind's
    root plus leaf sum held to ``2**53`` (``_MAX_TOKENS``), the four first (DESIGN 7 v1.1186, row PAIRTOK1), each
    count and each sum compared as ``operator.index`` reads it (DESIGN 7 v1.1190, row IDX1). Each sum is the ``+``
    of its two sides' ``operator.index`` values, a plain ``int``, returned beside the four as the attempt's
    ``input_tokens`` and ``output_tokens`` (DESIGN 7 v1.1191, row IDX2)."""
    if not isinstance(run, Mapping) or not isinstance(run.get("text"), str) or not all(
            isinstance(run.get(key), int) and not isinstance(run[key], bool) and operator.index(run[key]) >= 0
            for key in _SIDE_TOTALS):
        raise ValueError(f"harness must return a mapping of a str text and {', '.join(_SIDE_TOTALS)}, "
                         f"each an int >= 0, got {_shown(run)}")
    counts = tuple(run[key] for key in _SIDE_TOTALS)
    sums = [(f"{a} plus {b}", operator.index(run[a]) + operator.index(run[b]))
            for a, b in zip(_SIDE_TOTALS[:2], _SIDE_TOTALS[2:])]
    for key, value in [*zip(_SIDE_TOTALS, counts), *sums]:
        if operator.index(value) > _MAX_TOKENS:  # DESIGN 7 v1.1186: after v1.678's check, the four, then the two sums
            raise ValueError(f"harness of pair {_shown(pair)}: {key} must be at most 2**53, got {_shown(value)}")
    return counts, (sums[0][1], sums[1][1])  # DESIGN 7 v1.1191: the sums the record holds


def _expected_output(task, decision) -> int:
    """The task's expected output tokens, its slice's when the slice states them (DESIGN 7 v1.595)."""
    return dict(task.slices.get(decision.slice) or {}).get("expected_output_tokens", task.expected_output_tokens)


# DESIGN 4.6 v1.873: the methods the executor calls on a rate limiter, and all it reads of one
_LIMITER_METHODS = ("reserve", "reserve_all", "close")


def _bound(task, decision, messages, size) -> int:
    """A reservation's token bound, the call's prompt tokens, given in ``size`` or estimated, plus the expected
    output: one bound for plain entries, cascade legs and shadows (DESIGN 7 v1.792 and v1.794)."""
    return (_count_prompt_tokens(messages) if size is None else size[0]) + _expected_output(task, decision)


def _takes_time_left(provider) -> bool:
    """Whether ``provider.complete`` names a ``time_left_s`` a keyword can pass, by its signature: a
    ``**kwargs`` alone, or a signature ``inspect.signature`` cannot read, does not count (DESIGN 7 v1.884)."""
    try:
        param = inspect.signature(provider.complete).parameters.get("time_left_s")
    except (TypeError, ValueError):
        return False
    return param is not None and param.kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD,
                                                inspect.Parameter.KEYWORD_ONLY)


def _harness_takes_time_left(harness, positional: int) -> bool:
    """Whether ``harness`` names a ``time_left_s`` a keyword can pass that its ``positional`` arguments leave free,
    by its signature: keyword-only, or positional-or-keyword at index ``positional`` or later; a ``**kwargs`` alone,
    or a signature ``inspect.signature`` cannot read, does not count (DESIGN 7 v1.900, as v1.884's)."""
    try:
        params = list(inspect.signature(harness).parameters.values())
    except (TypeError, ValueError):
        return False
    for index, param in enumerate(params):
        if param.name == "time_left_s":
            return (param.kind is inspect.Parameter.KEYWORD_ONLY
                    or (param.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD and index >= positional))
    return False


def _deadline_seconds(value) -> Optional[float]:
    """``deadline_s`` as a float, or None: None, or an int or float, never a bool, above 0 and finite as a float
    (DESIGN 7 v1.876)."""
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            seconds = float(value)
        except OverflowError:  # an int too large for a float
            seconds = math.inf
        if math.isfinite(seconds) and seconds > 0:
            return seconds
    raise ValueError(f"deadline_s must be None or a finite number above 0, got {_shown(value)}")


def _open_seconds(value) -> float:
    """``open_for_s`` as a float: an int or float, never a bool, above 0 and finite as a float (DESIGN 7 v1.836)."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            seconds = float(value)
        except OverflowError:  # an int too large for a float
            seconds = math.inf
        if math.isfinite(seconds) and seconds > 0:
            return seconds
    raise ValueError(f"open_for_s must be a finite number above 0, got {_shown(value)}")


def _check_reserves(harness_reserves) -> None:
    if not isinstance(harness_reserves, bool):  # DESIGN 7 v1.818
        raise ValueError(f"harness_reserves must be a bool, got {_shown(harness_reserves)}")


def _check_session_id(session_id) -> None:
    if not isinstance(session_id, str) or not session_id:  # DESIGN 7 v1.697
        raise ValueError(f"session_id must be None or a non-empty string, got {_shown(session_id)}")


def _call_tags(tags, reserved: Tuple[str, ...] = (), by: str = "") -> Dict[str, str]:
    if tags is not None and not (isinstance(tags, Mapping) and all(  # DESIGN 7 v1.1074: v1.687's rule everywhere
            isinstance(key, str) and isinstance(value, str) for key, value in tags.items())):
        raise ValueError(f"tags must be None or a mapping of str to str, got {_shown(tags)}")
    tags = dict(tags or {})  # DESIGN 7 v1.1074: the one copy the call's records read, taken at the check
    if not all(_plain(key) and _plain(value) for key, value in tags.items()):  # 7 v1.1109: 4.6 v1.1108's form
        raise ValueError("tags keys and values must be non-empty strings with no white space at either end, "
                         f"got {_tags_shown(tags)}")
    if names := sorted(key for key in reserved if key in tags):  # v1.11, v1.691 and v1.732: on the checked copy
        raise ValueError(f"tag names {', '.join(names)} are set by {by}; pass other names")
    return tags


def _check_messages(messages, what: str = "messages") -> None:
    """DESIGN 7 v1.1076: a ``list`` whose every item is a mapping, ``call_workflow``'s v1.732 list rule on every
    entry point; an empty list and a message's keys are left to the provider or harness. ``call_workflow`` keeps
    v1.732's own ``list`` check and its words before each call here, so there only the item branch is reached."""
    if not isinstance(messages, list):
        raise ValueError(f"{what} must be a list of mappings, got {type(messages).__name__}")
    for index, message in enumerate(messages):
        if not isinstance(message, Mapping):
            raise ValueError(f"{what} item {index} must be a mapping, got {type(message).__name__}")


def _policy_key(label: Optional[str]) -> dict:
    """A record's ``policy`` key, or none when the call's policy has no label (DESIGN 8.1 v1.642)."""
    return {} if label is None else {"policy": label}


def _refused(exc: BudgetExceeded) -> dict:
    """A refused budget record's fields after ``tags`` (DESIGN 8.1 v1.598)."""
    return {"budget_event": "refused", "budget": exc.budget.name, "mode": exc.budget.mode,
            "window": exc.window, "model": exc.model, "spent_usd": exc.spent_usd,
            "held_usd": exc.held_usd, "estimate_usd": exc.estimate_usd,
            "limit_usd": exc.budget.limit_usd, "unbounded": exc.unbounded}


def _warned(event: dict) -> dict:
    """A warn budget record's fields after ``tags`` (DESIGN 8.1 v1.598)."""
    return {"budget_event": "warn", "budget": event["budget"], "mode": "warn",
            "window": event.get("window"), "share": event["share"],
            "spent_usd": event["spent_usd"], "limit_usd": event["limit_usd"]}


def json_validator(*required_keys: str) -> Callable[[str], bool]:
    """Return a validator that accepts a JSON object containing every required key.

    A text nested deeper than Python's decoder reads gives False, as a text that is no JSON does (DESIGN 7 v1.1058).
    Each key must be a str, passed one by one, else a ValueError naming the key and its type is raised when this is
    called, before the validator reaches any call (DESIGN 7 v1.1092).
    """
    for key in required_keys:
        if not isinstance(key, str):
            raise ValueError(f'json_validator keys must each be a str, passed one by one as json_validator("a", "b"), '
                             f"got {_shown(key)} ({type(key).__name__})")
    def validate(text: str) -> bool:
        try:
            value = json.loads(text)
        except (TypeError, ValueError, RecursionError):
            return False
        return isinstance(value, dict) and all(key in value for key in required_keys)
    return validate
