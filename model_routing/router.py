"""Per-task routing: pick the cheapest (or best) model that clears the bar."""

from __future__ import annotations

import hashlib
import json
import math
from collections import abc
from fnmatch import fnmatchcase
from dataclasses import asdict, dataclass, replace
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from .priors import Priors
from .procedures import Procedure
from .registry import Model, Registry, _batch_prices, _cache_prices, _tier_prices
from .stats import Stats, WorkflowCandidate, wilson_lower_bound, workflow_candidates
from .tasks import Cascade, Task, Workflow, _shown, _shown_slice, is_slice_name

EXCLUDED_MODEL = "excluded_model"
EXCLUDED_FAMILY = "excluded_family"
GENERATOR = "generator"
GENERATOR_FAMILY = "generator_family"
GENERATOR_UNKNOWN = "generator_unknown"  # DESIGN 4.8 v1.747, a workflow check; not in __all__
CONTEXT_TOO_SMALL = "context_too_small"
INSUFFICIENT_SAMPLES = "insufficient_samples"
BELOW_BAR = "below_bar"
PASSES = "passes"
CASCADE_UNKNOWN_MODEL = "cascade_unknown_model"
CHEAPER_PER_SUCCESS = "cheaper_per_success"  # a decision's reason, never a candidate's
PROCEDURE_UNKNOWN_MODEL = "procedure_unknown_model"
OUT_OF_SCOPE = "out_of_scope"
POLICY_EXCLUDED = "policy_excluded"  # DESIGN 5.1 v1.622, rules 5b to 5d
REGION_UNAVAILABLE = "region_unavailable"
ZDR_REQUIRED = "zdr_required"
TOO_SLOW = "too_slow"  # DESIGN 5.1 v1.628, rules 5e and 5f
LATENCY_UNKNOWN = "latency_unknown"
INCONSISTENT = "inconsistent"  # DESIGN 5.1 v1.668, rules 5g and 5h
CONSISTENCY_UNKNOWN = "consistency_unknown"
STAY_WARM = "stay_warm"  # DESIGN 5.2 v1.695: a decision's reason, never a candidate's; not in __all__

FLAVORS = ("cost_effective", "cost_blind")
_BREAKDOWN_KEYS = ("uncached_input_usd", "cached_read_usd", "cache_write_usd", "output_usd")

_ELIGIBLE_REASONS = (INSUFFICIENT_SAMPLES, BELOW_BAR, PASSES)


def _check_prompt_tokens(prompt_tokens) -> None:
    """A call's own size (DESIGN 5.2 v1.507): None, or an int of at least 0 that is not a bool."""
    if prompt_tokens is None:
        return
    if isinstance(prompt_tokens, bool) or not isinstance(prompt_tokens, int) or prompt_tokens < 0:
        raise ValueError(f"prompt_tokens must be an integer >= 0, got {_shown(prompt_tokens)}")


def _check_pin(pin_route, allow_below_bar) -> None:
    """A call's pin keywords (DESIGN 5.2 v1.639), checked right after ``policy``."""
    if pin_route is not None and (not isinstance(pin_route, str) or not pin_route):
        raise ValueError(f"pin_route must be None or a non-empty string, got {_shown(pin_route)}")
    if not isinstance(allow_below_bar, bool):
        raise ValueError(f"allow_below_bar must be a bool, got {_shown(allow_below_bar)}")
    if allow_below_bar and pin_route is None:
        raise ValueError("allow_below_bar needs a pin_route")


def _check_session(session_route, session_warm) -> None:
    """The session keywords' checks, in the order DESIGN 5.2 v1.695 gives them (v1.700 dropped
    the refusal of cascades and procedures). From v1.1201 a route with white space at either end is refused right
    after the route's own check, since no model's ID has any (DESIGN 5.2 v1.1201)."""
    if session_route is not None and (not isinstance(session_route, str) or not session_route):
        raise ValueError(f"session_route must be None or a non-empty str, got {_shown(session_route)}")
    if session_route is not None and session_route != session_route.strip():  # DESIGN 5.2 v1.1201
        raise ValueError("session_route must be None or a non-empty str with no white space at either end, "
                         f"got {_shown(session_route)}")
    if not isinstance(session_warm, bool):
        raise ValueError(f"session_warm must be a bool, got {_shown(session_warm)}")
    if session_warm and session_route is None:
        raise ValueError("session_warm=True needs a session_route")


def _check_live(live) -> None:
    """A call's ``live`` keyword (DESIGN 5.2 v1.785): a bool, True for a call sent to the provider at once."""
    if not isinstance(live, bool):
        raise ValueError(f"live must be a bool, got {_shown(live)}")


def _check_router(registry, tasks, stats, priors) -> None:
    """``Router``'s arguments, in their order (DESIGN 5.2 v1.1082): each entry of ``tasks`` keyed by its task's
    ``name``, in ``drift_check``'s words (8.3), so no router is built on a mapping that, as given, routes a task on
    another task's trials; an entry added after the build is not checked (5.2 v1.1082, restated at v1.1083).
    From v1.1123 each entry, right after its key check, is refused too when its task's ``shadow_rate`` is above 0
    and its ``shadow_route`` is not None and not in the registry, in 7 v1.607's words, so a slip in a shadow's route
    fails where the router is built, not at each ``.call`` of the task (DESIGN 4.2 v1.1123)."""
    if not isinstance(registry, Registry):
        raise ValueError(f"registry must be a Registry, got {type(registry).__name__}")
    if not isinstance(tasks, abc.Mapping):
        raise ValueError(f"tasks must be a mapping of task name to Task, got {type(tasks).__name__}")
    for key, task in tasks.items():
        if not isinstance(task, Task):
            raise ValueError(f"tasks[{_shown(key)}] must be a Task, got {type(task).__name__}")
        if key != task.name:
            raise ValueError(f"tasks key {_shown(key)} is not its task's name {_shown(task.name)}")
        if task.shadow_rate > 0 and task.shadow_route is not None and task.shadow_route not in registry:
            # DESIGN 4.2 v1.1123, in 7 v1.607's words
            raise ValueError(f"task {_shown(task.name)}: shadow_route {_shown(task.shadow_route)} is not a registry model")
    if not isinstance(stats, Stats):
        raise ValueError(f"stats must be a Stats, got {type(stats).__name__}")
    if priors is not None and not isinstance(priors, Priors):
        raise ValueError(f"priors must be None or a Priors, got {type(priors).__name__}")


def _in_scope(patterns: Tuple[str, ...], name: str, key: Optional[str]) -> bool:
    """Rule 5a (DESIGN 5.2 v1.586): on a sliced call a pattern with '@' reads the key, any other the name."""
    return any(fnmatchcase(key if key is not None and "@" in pattern else name, pattern)
               for pattern in patterns)


def _names(value, field_name: str) -> Optional[Tuple[str, ...]]:
    """A policy list (DESIGN 5.1 v1.622): None, or a list or tuple of non-empty strings, as a tuple."""
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or not all(isinstance(v, str) and v for v in value):
        raise ValueError(f"{field_name} must be None or a list or tuple of non-empty strings, got {_shown(value)}")
    return tuple(value)


def _families(value) -> Optional[Tuple[str, ...]]:
    """``allowed_families`` (DESIGN 5.1 v1.622, 5.1 v1.1121): ``_names``' list, then each item in 4.1 v1.1100's form
    for a model's family, with no white space at either end, since no family has any, so a padded item would admit
    no model; the first padded item in order is named, as 4.2 v1.1099's ``_check_families`` names one."""
    names = _names(value, "allowed_families")  # v1.622's check of the whole value first, its words kept
    for item in names or ():
        if item != item.strip():
            raise ValueError(f"allowed_families must be None or a list or tuple of non-empty strings, got {_shown(value)}, "
                             f"which holds {_shown(item)}, with white space at either end")
    return names


def _routes(value) -> Optional[Tuple[str, ...]]:
    """``allowed_routes`` (DESIGN 5.1 v1.622, 4.1 v1.1193): ``_names``' list, then each item in 4.1 v1.1193's form for
    a model's ID, with no white space at either end, since no route ID has any, so a padded item would admit no route;
    the first padded item in order is named, in the words ``_families`` gives one."""
    names = _names(value, "allowed_routes")  # v1.622's check of the whole value first, its words kept
    for item in names or ():
        if item != item.strip():
            raise ValueError(f"allowed_routes must be None or a list or tuple of non-empty strings, got {_shown(value)}, "
                             f"which holds {_shown(item)}, with white space at either end")
    return names


def _check_region(value: object) -> None:
    """A policy's ``region`` (DESIGN 5.1 v1.622, 5.1 v1.1122): None, or v1.622's non-empty ``str``, its words kept,
    that equals its own ``.strip()``, since no model's ``regions`` entry has white space at either end, so a padded
    region would admit no model; stored as given (review iter-1109 nit 1: it returns nothing, as ``_check_regions``)."""
    if value is not None and (not isinstance(value, str) or not value):
        raise ValueError(f"region must be None or a non-empty string, got {_shown(value)}")
    if value is not None and value != value.strip():
        raise ValueError(f"region must be None or a non-empty string, got {_shown(value)}, with white space at either end")


def _exclusions(value) -> Tuple[str, ...]:
    """``exclude_models`` (DESIGN 5.2 v1.1091): an iterable of non-empty strings that is not a ``str`` or ``bytes``,
    read once, as a tuple; anything else a ``ValueError`` naming the value, and a bad item by the item too. From
    DESIGN 5.2 v1.1194 an item with white space at either end is refused too, since no model, cascade or procedure
    ID has any, as ``_check_families`` in tasks.py refuses a padded family (4.1 v1.1100)."""
    words = "exclude_models must be an iterable of non-empty strings, not a str or bytes, got "
    if isinstance(value, (str, bytes)):  # a str's items are its letters, so it would exclude no model it spells
        raise ValueError(f"{words}{_shown(value)}")
    try:
        items = iter(value)
    except TypeError:
        raise ValueError(f"{words}{_shown(value)}") from None
    read = tuple(items)  # once, so a one-shot iterable serves every use (DESIGN 7 v1.742)
    for item in read:
        if not isinstance(item, str) or not item:
            raise ValueError(f"{words}{_shown(value)}, which holds {_shown(item)}")
        if item != item.strip():  # DESIGN 5.2 v1.1194: no model, cascade or procedure ID is padded, so it would exclude none
            raise ValueError(f"{words}{_shown(value)}, which holds {_shown(item)}, with white space at either end")
    return read


@dataclass(frozen=True)
class Policy:
    """The rules a tenant's calls keep whatever they cost (DESIGN 5.1 and 5.2 v1.622).

    ``allowed_routes`` and ``allowed_families`` are None (no limit) or the route IDs and families a
    call may reach; ``region`` is the region its calls must be served in, and ``require_zdr`` asks for
    zero data retention. A value the registry does not state fails closed. ``Policy()`` limits nothing.
    An ``allowed_families`` item with white space at either end is refused, since no model's family has any
    (DESIGN 5.1 v1.1121, 4.1 v1.1100), and so is a ``region`` with any, as a model's padded ``regions`` entry is
    (DESIGN 5.1 v1.1122). An ``allowed_routes`` item with white space at either end is refused too, since no route
    ID has any (DESIGN 4.1 v1.1193).
    ``name`` (v1.642) is the caller's name for the rules, read by no rule; ``label`` is what a call
    under the policy logs as ``policy`` (DESIGN 5.1, 7 and 8.1 v1.642).
    """

    allowed_routes: Optional[Tuple[str, ...]] = None
    allowed_families: Optional[Tuple[str, ...]] = None
    region: Optional[str] = None
    require_zdr: bool = False
    name: Optional[str] = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "allowed_routes", _routes(self.allowed_routes))  # DESIGN 4.1 v1.1193
        object.__setattr__(self, "allowed_families", _families(self.allowed_families))
        _check_region(self.region)  # DESIGN 5.1 v1.622 and v1.1122
        if not isinstance(self.require_zdr, bool):
            raise ValueError(f"require_zdr must be a bool, got {_shown(self.require_zdr)}")
        if self.name is not None and (not isinstance(self.name, str) or not self.name
                                      or self.name.startswith(_DIGEST_PREFIX)):  # DESIGN 5.1 v1.642
            raise ValueError(f"name must be None or a non-empty string that does not start with "
                             f"{_shown(_DIGEST_PREFIX)}, got {_shown(self.name)}")

    @property
    def label(self) -> Optional[str]:
        """None for ``Policy()``, else the name, else ``sha256:`` and the digest of the rules (5.1 v1.642)."""
        if self == Policy():
            return None
        if self.name is not None:
            return self.name
        rules = {"allowed_routes": _canonical(self.allowed_routes),
                 "allowed_families": _canonical(self.allowed_families),
                 "region": self.region, "require_zdr": self.require_zdr}
        text = json.dumps(rules, sort_keys=True, separators=(",", ":"))
        return _DIGEST_PREFIX + hashlib.sha256(text.encode("utf-8")).hexdigest()


_DIGEST_PREFIX = "sha256:"


def _canonical(names: Optional[Tuple[str, ...]]) -> Optional[List[str]]:
    """A policy list in a label's digest (5.1 v1.642): None, or its distinct strings sorted."""
    return None if names is None else sorted(set(names))


def _policy_rule(policy: Optional[Policy], model) -> Optional[str]:
    """Rules 5b to 5d (DESIGN 5.2 v1.622) on a registry model, or None."""
    if policy is None:
        return None
    if policy.allowed_routes is not None and model.id not in policy.allowed_routes \
            and model.base_id not in policy.allowed_routes:
        return POLICY_EXCLUDED
    if policy.allowed_families is not None and model.family not in policy.allowed_families:
        return POLICY_EXCLUDED
    if policy.region is not None and policy.region not in model.regions:
        return REGION_UNAVAILABLE
    if policy.require_zdr and model.zero_data_retention is not True:
        return ZDR_REQUIRED
    return None


def _route_id_rule(policy: Optional[Policy], route_id: str) -> Optional[str]:
    """A cascade's or a procedure's own ID under ``allowed_routes`` (DESIGN 5.2 v1.622), or None."""
    if policy is not None and policy.allowed_routes is not None and route_id not in policy.allowed_routes:
        return POLICY_EXCLUDED
    return None


def _unstated_rule(policy: Optional[Policy]) -> Optional[str]:
    """Rules 5b to 5d on a route whose family, regions and retention the registry does not state,
    failing closed (DESIGN 4.8 v1.739, 5.1): the first of its family, region and retention rules."""
    if policy is None:
        return None
    if policy.allowed_families is not None:
        return POLICY_EXCLUDED
    if policy.region is not None:
        return REGION_UNAVAILABLE
    if policy.require_zdr:
        return ZDR_REQUIRED
    return None


def _per_success(candidate: "Candidate") -> float:
    """Routing cost over the Wilson lower bound, infinite when it is 0 (DESIGN 5.3 v1.567)."""
    if candidate.quality_lb <= 0:
        return math.inf
    return candidate.routing_cost / candidate.quality_lb


def _sizes(stats: Stats, task: Task, model_id: str) -> Tuple[int, int]:
    """The input and output tokens a model is priced at on the task (DESIGN 5.2).

    Its rounded-up mean tokens per call when the stats hold token counts for it,
    else the task's expected tokens.
    """
    mean = stats.mean_tokens(task.name, model_id)
    if mean is None:
        return task.expected_input_tokens, task.expected_output_tokens
    return mean


def _breakdown(model, size_in: int, size_out: int, cached: int, write: int,
               per_item: bool = True, batch: bool = False) -> Tuple[float, float, float, float]:
    """The USD parts of a candidate's list cost, per item (DESIGN 5.1 v1.588).

    Uncached input, cached reads, cache writes and output, each at the call's tier prices with
    an unknown cache price read as the input price, so the parts' ``math.fsum`` is the
    ``list_cost`` that 5.3 orders by within a relative 1e-12. ``per_item`` False gives a whole
    call's parts, as a cascade's legs and a procedure's model call are priced (5.2 v1.591). ``batch`` True gives
    a model with batch rates its parts at them (5.2 v1.767), its cached reads and cache writes at its batch cache
    prices, each ``batch_price_in`` when ``None`` (5.2 v1.806).
    """
    if batch and model.batch_price_in is not None:
        price_in, price_out = _batch_prices(model, size_in)  # its tier's from 4.1 v1.779
    else:
        price_in, price_out = _tier_prices(model, size_in)
    read, written = _cache_prices(model, batch)  # 4.1 v1.806
    read = price_in if read is None else read
    written = price_in if written is None else written
    per = 1_000_000 * (model.items_per_call if per_item else 1)
    return ((size_in - cached - write) * price_in / per, cached * read / per,
            write * written / per, size_out * price_out / per)


BATCH, STANDARD = "batch", "standard"  # a candidate's price_kind (DESIGN 5.1 v1.767)


def _standard_kind(candidates: Tuple["Candidate", ...], batch: bool) -> Tuple["Candidate", ...]:
    """With ``batch``, each candidate that names no ``price_kind`` at standard rates (DESIGN 5.2 v1.767): from
    v1.768 (row BATCH1d) only a cascade or a procedure whose model the registry lacks, priced at 0.0."""
    if not batch:
        return candidates
    return tuple(c if c.price_kind is not None else replace(c, price_kind=STANDARD) for c in candidates)


def _fit(counts: Tuple[int, int], room: int) -> Tuple[int, int]:
    """Cached reads and cache writes fitted inside a read of ``room`` tokens, the write first
    (DESIGN 5.2 v1.588), as a hand-up read or a procedure's expected input takes them (v1.591)."""
    cached, write = counts
    write = min(write, room)
    return min(cached, room - write), write


def _session_counts(counts: Optional[Tuple[int, int]], model_id: str, session: bool,
                    warm: Optional[str]) -> Optional[Tuple[int, int]]:
    """A cascade leg's or a procedure call's fitted counts under a session (DESIGN 5.2 v1.700):
    its cached reads moved to the input price and its writes kept, unless its model is the warm
    session route ``warm``; the counts themselves without a session or without counts."""
    if not session or counts is None or model_id == warm:
        return counts
    return 0, counts[1]


def _call_cost(model, size_in: int, size_out: int, counts: Optional[Tuple[int, int]],
               batch: bool = False) -> float:
    """``model.cost`` given the counts only when there are any (DESIGN 5.2 v1.591), so a leg or a
    model without them is priced as before, the evaluator's calibration-priced models (12.3) too.
    With ``batch`` at the model's batch rates when it has them (5.2 v1.768); without it no ``batch``
    keyword is passed, so a stand-in model whose ``cost`` takes none is priced as before."""
    kind = {"batch": True} if batch else {}
    if counts is None:
        return model.cost(size_in, size_out, **kind)
    return model.cost(size_in, size_out, cached_input_tokens=counts[0],
                      cache_write_tokens=counts[1], **kind)


def _route_kind(batch: bool, *models) -> Optional[str]:
    """A cascade's, a procedure's or a pair's ``price_kind`` (DESIGN 5.1 v1.768): None without ``batch``,
    else ``"batch"`` when one of ``models`` has batch rates and ``"standard"`` when none does."""
    if not batch:
        return None
    return BATCH if any(model.batch_price_in is not None for model in models) else STANDARD


def _unknown_cache_prices(model, cached: int, write: int) -> Tuple[str, ...]:
    """The registry cache prices a route's own counts needed and the model leaves unknown (5.1)."""
    names = []
    if cached and model.price_cached_in is None:
        names.append("price_cached_in")
    if write and model.price_cache_write is None:
        names.append("price_cache_write")
    return tuple(names)


@dataclass(frozen=True)
class Candidate:
    """One registry model, cascade (DESIGN 7 v1.536) or procedure (5.2 v1.577) for a task.

    ``reason`` names the rule that decided it. ``pricing_basis`` is a registry model's own
    (``"list"`` or ``"self_hosted"``) and None for a cascade or a procedure (5.1 v1.584).
    ``cost_breakdown`` holds the four USD parts of ``list_cost`` when the route has measured
    cache counts, and ``cache_price_unknown`` the cache prices those counts needed and the model
    leaves unknown, so they were read at the call's input price (5.1 v1.588); a cascade's or a
    procedure's when a leg's model or the procedure's priced model has them (5.2 v1.591).
    ``p95_latency_ms`` is, under the task's ``max_p95_ms``, the route's time that rule 5e reads, None
    when it is unknown or the task sets no bar (5.1 and 5.2 v1.628). ``price_kind`` is, on a ``select`` decision
    under ``cost_effective`` for a ``batchable`` task, ``"batch"`` for a registry model priced at its batch rates
    and ``"standard"`` for any other route, else None (5.1 and 5.2 v1.767); from v1.768 a cascade's, a procedure's
    and, on a ``select_pair`` decision, a pair's is ``"batch"`` when one of the models it prices at a call has
    batch rates (5.1 v1.768); from v1.785 every candidate's is None on a decision made with ``live`` True, as the
    executor's are (5.2 and 7 v1.785, review iter-676 nit 1).
    """

    model_id: str
    family: str
    successes: int
    trials: int
    quality_lb: float
    routing_cost: float
    list_cost: float
    eligible: bool
    passes: bool
    reason: str
    pricing_basis: Optional[str] = None
    cost_breakdown: Optional[Tuple[float, float, float, float]] = None
    cache_price_unknown: Tuple[str, ...] = ()
    p95_latency_ms: Optional[float] = None
    price_kind: Optional[str] = None


@dataclass(frozen=True)
class RouteDecision:
    """The chosen primary model, ordered fallbacks, and every candidate considered.

    ``candidates`` holds one per registry model, in registry order, then, for a decision made
    with ``cascades=True``, one per cascade of the task, in task order (DESIGN 5.1 v1.536), and
    then one per procedure the call names, in its order (5.1 v1.577).
    """

    task: str
    flavor: str
    primary: str
    fallbacks: Tuple[str, ...]
    below_bar: bool
    basis: str
    candidates: Tuple[Candidate, ...]
    below_bar_fallbacks: Tuple[str, ...] = ()
    slice: Optional[str] = None
    failure_policy: str = "none"
    expected_cost_per_success_usd: Optional[float] = None
    pick_reason: Optional[str] = None
    max_p95_ms: Optional[float] = None
    session_pricing: Optional[str] = None

    def to_dict(self) -> dict:
        """Return the decision as plain JSON-able types.

        ``below_bar_fallbacks`` is a key only when it is not empty (DESIGN 5.1); the cost per
        success keys only when ``failure_policy`` is not ``"none"`` (v1.567); a candidate's
        ``pricing_basis`` only when it is ``"self_hosted"`` (v1.584), its ``cost_breakdown``
        only with measured cache counts and its ``cache_price_unknown`` only when that list is
        not empty (v1.588); ``max_p95_ms`` and each candidate's ``p95_latency_ms`` only when the
        task sets a latency bar (v1.628). Under the policy ``"none"`` any ``pick_reason`` that is
        not None, such as ``"stay_warm"``, follows ``basis``, and ``session_pricing`` comes right
        before ``candidates`` only when it is not None (v1.695).
        """
        data = {"task": self.task}
        if self.slice is not None:
            data["slice"] = self.slice
        data.update({
            "flavor": self.flavor,
            "primary": self.primary,
            "fallbacks": list(self.fallbacks),
        })
        if self.below_bar_fallbacks:
            data["below_bar_fallbacks"] = list(self.below_bar_fallbacks)
        data.update(below_bar=self.below_bar, basis=self.basis)
        if self.failure_policy != "none":
            data["failure_policy"] = self.failure_policy
            data["expected_cost_per_success_usd"] = self.expected_cost_per_success_usd
            if self.pick_reason is not None:
                data["pick_reason"] = self.pick_reason
        elif self.pick_reason is not None:  # DESIGN 5.1 v1.695
            data["pick_reason"] = self.pick_reason
        timed = self.max_p95_ms is not None  # DESIGN 5.1 v1.628
        if timed:
            data["max_p95_ms"] = self.max_p95_ms
        if self.session_pricing is not None:  # DESIGN 5.1 v1.695
            data["session_pricing"] = self.session_pricing
        data["candidates"] = [_candidate_dict(c, timed) for c in self.candidates]
        return data


def _candidate_dict(candidate: Candidate, timed: bool = False) -> dict:
    """A candidate's dict, its ``pricing_basis`` key only for a self-hosted model (5.1 v1.584).

    Its last two fields, the cache ones of v1.588, are keys only when they hold something: the
    breakdown as an object of the four USD parts, then the unknown cache prices as a list. Its time
    is its last key only under a latency bar (``timed``), a number or null (v1.628). Its ``price_kind`` is a key
    only when it is not None, after the cache ones and before the time (v1.767).
    """
    data = asdict(candidate)
    p95 = data.pop("p95_latency_ms")
    kind = data.pop("price_kind")
    if data["pricing_basis"] != "self_hosted":
        del data["pricing_basis"]
    parts = data.pop("cost_breakdown")
    unknown = data.pop("cache_price_unknown")
    if parts is not None:
        data["cost_breakdown"] = dict(zip(_BREAKDOWN_KEYS, parts))
        if unknown:
            data["cache_price_unknown"] = list(unknown)
    if kind is not None:  # DESIGN 5.1 v1.767
        data["price_kind"] = kind
    if timed:
        data["p95_latency_ms"] = p95
    return data


def _workflow_refusal(workflow: Workflow, candidates: Sequence[WorkflowCandidate]) -> str:
    """``select_workflow``'s message when it admits none (DESIGN 4.8 v1.759): v1.711's, naming the bar, when a
    candidate is ``below_bar`` or there is none; else each reason with its count, the most first, then by name."""
    head = f"no combination of workflow {_shown(workflow.id)}"
    if not candidates or any(c.reason == BELOW_BAR for c in candidates):
        return f"{head} clears its bar {workflow.bar} ({len(candidates)} weighed)"
    counts: Dict[str, int] = {}
    for c in candidates:
        counts[c.reason] = counts.get(c.reason, 0) + 1
    named = ", ".join(f"{n} {reason}" for reason, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
    return f"{head} is admitted ({len(candidates)} weighed: {named})"


class NoModelClearsBar(Exception):
    """No model can be routed to; ``.candidates`` explains why for each model, or for each
    combination as ``WorkflowCandidate``s when ``select_workflow`` raises it (DESIGN 5.1 v1.711)."""

    def __init__(self, message: str, candidates: Tuple[Union[Candidate, WorkflowCandidate], ...]):
        super().__init__(message)
        self.candidates = candidates


@dataclass(frozen=True)
class WorkflowDecision:
    """A workflow's pick among its admitted combinations (DESIGN 4.8 v1.711). ``step_bound_products``
    holds, per candidate, the product of its steps' own bounds: an independence diagnostic only."""

    workflow: str
    flavor: str
    chosen: WorkflowCandidate
    candidates: Tuple[WorkflowCandidate, ...]
    step_bound_products: Tuple[Optional[float], ...]


class Router:
    """Selects models for tasks from measured stats, with optional cold-start priors.

    From v1.1082 the constructor refuses, with a ``ValueError``, a ``registry`` that is no ``Registry``, a
    ``tasks`` that is no mapping or holds an entry whose value is no ``Task`` or whose key is not its task's
    ``name``, a ``stats`` that is no ``Stats`` and a ``priors`` that is not None and no ``Priors`` (DESIGN 5.2
    v1.1082); ``.tasks`` is the caller's mapping, so a later change to it is read and not checked. From v1.1123 it
    refuses too a task whose ``shadow_rate`` is above 0 and whose ``shadow_route`` is not None and names no registry
    model, right after that entry's key check (DESIGN 4.2 v1.1123). From v1.1128 ``scope_misses()`` lists each
    model's ``scope_tasks`` entry that matches none of the router's tasks (DESIGN 4.1 v1.1128)."""

    def __init__(self, registry: Registry, tasks: Mapping[str, Task], stats: Stats,
                 priors: Optional[Priors] = None):
        _check_router(registry, tasks, stats, priors)  # DESIGN 5.2 v1.1082
        self.registry = registry
        self.tasks = tasks
        self.stats = stats
        self.priors = priors

    def scope_misses(self) -> Tuple[Tuple[str, str], ...]:
        """Each ``(model_id, entry)`` whose ``scope_tasks`` entry matches no task of the router (DESIGN 4.1 v1.1128).

        An entry matches a task when ``fnmatchcase`` reads it as true against the task's ``name``; an entry that
        holds ``@`` matches too when it reads true against ``<name>@<slice>`` for a slice the task's ``slices``
        declare, the task's name holding no ``@``, since rule 5a reads such an entry against a sliced call's key.
        Pairs come in ``Registry.models`` order, then entry order, a repeated entry once. ``.tasks`` is read as it
        is at the call, and nothing is changed: an entry that names a task of another router is the owner's to
        judge, so the router warns of none and ``select`` on the command line prints them on stderr."""
        names, keys = [], []
        for task in self.tasks.values():
            names.append(task.name)
            if "@" not in task.name:
                keys.extend(f"{task.name}@{slice_name}" for slice_name in task.slices)
        misses = []
        for model in self.registry.models:
            seen = set()
            for entry in model.scope_tasks:
                if entry in seen:
                    continue
                seen.add(entry)
                if any(fnmatchcase(name, entry) for name in names):
                    continue
                if "@" in entry and any(fnmatchcase(key, entry) for key in keys):
                    continue
                misses.append((model.id, entry))
        return tuple(misses)

    def select(self, task_name: str, flavor: str = "cost_effective",
               generator_model: Optional[str] = None,
               exclude_models: Iterable[str] = (), *,
               prompt_tokens: Optional[int] = None,
               slice: Optional[str] = None, cascades: bool = False,
               procedures: Sequence[Procedure] = (),
               policy: Optional[Policy] = None,
               pin_route: Optional[str] = None,
               allow_below_bar: bool = False,
               session_route: Optional[str] = None,
               session_warm: bool = False, live: bool = False) -> RouteDecision:
        """Route ``task_name`` and return a :class:`RouteDecision`.

        ``prompt_tokens`` is the size of the one request being routed: when given, the
        context-window check reads it in place of the task's ``expected_input_tokens``,
        so the primary and every fallback can hold that request, while prices stay at the
        task's sizes (DESIGN 5.2 v1.507). ``slice`` names a slice of the task: the bar is
        then judged on the counts under the stats key ``<task>@<slice>`` alone, with the
        slice's ``bar``, ``min_samples`` and sizes (DESIGN 5.2 v1.511). With ``cascades``
        True each cascade of the task is a candidate too, after the registry models, judged
        on its own trials and priced at its cheap model's call plus its share of hand-ups to
        its strong model, never on a prior (DESIGN 7 v1.532 and v1.536). Each of
        ``procedures`` is a candidate after those, judged by rules 1 to 5 on its named model
        and by its own trials under its ``proc:`` ID, at its measured mean cost per trial,
        never on a prior (DESIGN 5.2 v1.577). A ``policy`` rules out, after rule 5a, each route
        that reaches a model outside its allowed routes or families, its region or its retention
        rule, and a cascade or procedure whose own ID ``allowed_routes`` leaves out (DESIGN 5.2
        v1.622). Under the task's ``max_p95_ms`` a route whose p95 on the call's key is above it is
        ``too_slow``, and with ``latency_unknown`` ``"deny"`` one whose time is unknown is
        ``latency_unknown`` (5.2 v1.628). Under its ``min_self_consistency`` a route whose share of rerun
        items graded alike on the call's key is under it is ``inconsistent``, and one whose key holds fewer
        than ``min_samples`` rerun items ``consistency_unknown`` (5.2 v1.668). A ``pin_route`` skips the
        ranking: every candidate is judged
        as without it and the pin is the only entry, ``basis`` ``"pinned"``; a pin that is not
        ``eligible`` raises :class:`NoModelClearsBar`, as does one that does not pass unless
        ``allow_below_bar`` is True, and a pin that is no candidate ``ValueError`` (5.2 v1.639).
        A ``session_route``, the route a session's previous call ran on, prices every registry
        candidate with measured cache counts cold, its cached reads at the input price, except that
        route when ``session_warm`` says its cache was read or written inside the cache's life; the
        decision's ``session_pricing`` is then ``"warm"`` or ``"conservative"``, and its
        ``pick_reason`` ``"stay_warm"`` when the warm route is first only because a switch would
        cost more (5.2 v1.695). Each cascade leg and unmeasured procedure call is priced so too, by its model,
        and a cascade whose cheap leg is the warm route can stay warm (5.2 v1.700), and from v1.701
        only when the route first without the session is a switch, that is neither the warm route
        nor such a cascade. A cascade's or procedure's ``id`` is no ``session_route``: after a
        cascade, the next call's ``session_route`` is the model of its leg that answered last,
        ``strong`` after a hand-up, else ``cheap`` (5.2 v1.701), and after a procedure its
        ``model`` when it called one, else the route before it, with ``session_warm`` True only
        when that call's own reply showed a cache read or write, so False after a procedure that
        called no model (5.2 v1.702); the executor passes no session with ``procedures`` (7
        v1.697). Under ``cost_effective`` on a ``batchable`` task each registry model is priced with
        ``Model.cost(..., batch=True)``, at its batch rates when it has them, and each candidate names its
        ``price_kind`` (5.2 v1.767), and so is each model a cascade's leg or a procedure's call prices, a
        procedure whose key holds a recorded cost keeping that mean (5.2 v1.768), except with ``live`` True, a
        call sent to the provider at once, which prices every route at standard rates and names no
        ``price_kind``, as for a task that is not batchable (5.2 v1.785). Raises
        ``KeyError`` for an unknown task or generator, ``ValueError`` for an unknown flavor, a
        ``prompt_tokens`` that is not an integer >= 0, a ``slice`` that is not a slice name (a non-empty
        ``str`` without '@' and with no white space at either end, DESIGN 4.2 v1.1115), a sliced task whose name
        holds '@' or whose slice key is
        another task, a ``cascades`` that is not a bool, or, with ``cascades`` True, a
        registry ID equal to a cascade's ``id``, ``procedures`` that is not a list or tuple of
        ``Procedure``, two of them with one ``id`` or a registry ID equal to one's ``id``,
        a ``policy`` that is not None or a ``Policy``, a ``session_route`` that is a routed
        cascade's or a procedure's ``id`` or has white space at either end (5.2 v1.1201), a ``live`` that is not a
        bool, an ``exclude_models`` that is a ``str`` or
        ``bytes``, is no iterable or holds an item that is no non-empty ``str`` (5.2 v1.1091) or has white space at
        either end (5.2 v1.1194), and
        :class:`NoModelClearsBar` when nothing
        can be chosen under the task's ``on_no_model`` policy.
        """
        if flavor not in FLAVORS:
            raise ValueError(f"unknown flavor {_shown(flavor)}; expected one of {FLAVORS}")
        _check_prompt_tokens(prompt_tokens)
        if slice is not None and not is_slice_name(slice):  # DESIGN 4.2 v1.1115
            raise ValueError("slice must be a non-empty string without '@' and with no white space at either end, "
                             f"got {_shown_slice(slice)}")
        if not isinstance(cascades, bool):
            raise ValueError(f"cascades must be a bool, got {_shown(cascades)}")
        if not isinstance(procedures, (list, tuple)) \
                or not all(isinstance(proc, Procedure) for proc in procedures):
            raise ValueError("procedures must be a list or tuple of Procedure, "
                             f"got {type(procedures).__name__}")
        if policy is not None and not isinstance(policy, Policy):  # DESIGN 5.2 v1.622
            raise ValueError(f"policy must be None or a Policy, got {type(policy).__name__}")
        _check_pin(pin_route, allow_below_bar)  # DESIGN 5.2 v1.639
        _check_session(session_route, session_warm)  # DESIGN 5.2 v1.695
        _check_live(live)  # DESIGN 5.2 v1.785
        if task_name not in self.tasks:
            raise KeyError(f"unknown task: {_shown(task_name)}")
        base = self.tasks[task_name]
        task = base
        if slice is not None:
            key = f"{base.name}@{slice}"
            if "@" in base.name:
                raise ValueError(f"task {_shown(base.name)} holds '@', so it cannot be sliced")
            if key in self.tasks:
                raise ValueError(f"slice key {_shown(key)} is also a task of this router")
            task = replace(base, name=key, slices={}, **base.slices.get(slice, {}))
        routed = task.cascades if cascades else ()
        for cascade in routed:
            if cascade.id in self.registry:
                raise ValueError(f"registry model {_shown(cascade.id)} has the id of a cascade "
                                 f"of task {_shown(base.name)}")
        seen = set()
        for proc in procedures:  # DESIGN 5.2 v1.577: one stats key per route
            if proc.id in seen:
                raise ValueError(f"two procedures have the id {_shown(proc.id)}")
            seen.add(proc.id)
            if proc.id in self.registry:
                raise ValueError(f"registry model {_shown(proc.id)} has the id of a procedure")
        no_prior = {cascade.id for cascade in routed} | seen
        if session_route in no_prior:  # DESIGN 5.2 v1.700: a prompt cache is one model's
            raise ValueError(f"session_route {_shown(session_route)} is the id of a cascade or procedure "
                             f"of this call, not a model")
        excluded = set(_exclusions(exclude_models))  # DESIGN 5.2 v1.1091: checked where it is read
        generator_base = generator_family = None
        if generator_model is not None:
            generator = self.registry.get(generator_model)
            generator_base, generator_family = generator.base_id, generator.family

        fit_input = task.expected_input_tokens if prompt_tokens is None else prompt_tokens
        names = (base.name, None if slice is None else task.name)  # DESIGN 5.2 v1.586
        batch = not live and self._at_batch_rates(task, flavor)  # DESIGN 5.2 v1.767 and v1.785
        candidates = tuple(self._candidate(task, model, flavor, excluded,
                                           generator_base, generator_family, fit_input, names,
                                           policy, batch)
                           for model in self.registry.models)
        candidates += tuple(self._cascade_candidate(task, cascade, flavor, excluded,
                                                    generator_base, generator_family, fit_input,
                                                    names, policy, batch=batch)  # 5.2 v1.768
                            for cascade in routed)
        candidates += tuple(self._procedure_candidate(task, proc, flavor, excluded,
                                                      generator_base, generator_family, fit_input,
                                                      names, policy, batch=batch)
                            for proc in procedures)
        candidates = _standard_kind(candidates, batch)

        if session_route is None:
            if pin_route is not None:  # DESIGN 5.2 v1.639: no ranking, the hard checks kept
                return self._pinned(task, flavor, candidates, pin_route, allow_below_bar, base.name,
                                    slice)
            return self._choose(task, flavor, candidates, base.name, slice, no_prior)

        blind = candidates  # DESIGN 5.2 v1.695 and v1.700: the prices without the session
        warm = session_route if session_warm else None
        models = self.registry.models
        candidates = tuple(c if c.model_id == warm else self._cold(task, model, c, flavor, batch)
                           for model, c in zip(models, blind[:len(models)]))
        candidates += tuple(self._cascade_candidate(task, cascade, flavor, excluded,
                                                    generator_base, generator_family, fit_input,
                                                    names, policy, session=True, warm=warm,
                                                    batch=batch)
                            for cascade in routed)
        candidates += tuple(self._procedure_candidate(task, proc, flavor, excluded,
                                                      generator_base, generator_family, fit_input,
                                                      names, policy, session=True, warm=warm,
                                                      batch=batch)
                            for proc in procedures)
        candidates = _standard_kind(candidates, batch)
        if pin_route is not None:
            decision = self._pinned(task, flavor, candidates, pin_route, allow_below_bar, base.name,
                                    slice)
        else:
            decision = self._choose(task, flavor, candidates, base.name, slice, no_prior)
            stays = {session_route} | {cascade.id for cascade in routed  # 5.2 v1.700
                                       if cascade.cheap == session_route}
            if (session_warm and not decision.below_bar and decision.primary in stays
                    and self._choose(task, flavor, blind, base.name, slice, no_prior).primary
                    not in stays):  # 5.2 v1.701: first without the session only on a switch
                decision = replace(decision, pick_reason=STAY_WARM)
        return replace(decision, session_pricing="warm" if session_warm else "conservative")

    def select_pair(self, task_name: str, roots: Sequence[str], leaves: Sequence[str],
                    flavor: str = "cost_effective", *, generator_model: Optional[str] = None,
                    exclude_models: Iterable[str] = (),
                    policy: Optional[Policy] = None, live: bool = False) -> RouteDecision:
        """Route a delegating harness's root and leaf models as a pair (DESIGN 5.2 v1.670).

        One candidate per pair, every leaf of the first root, then of the next, with the ID
        ``<root>+<leaf>``: rules 1 to 5d on the root, then on the leaf, rules 5e to 5h and 6 to 8 on
        the pair's own key, so a pair is admitted only on runs of the two together. Its cost is the
        root's list cost plus the leaf's, each at its own prices and its mean tokens inside the pair
        when the pair's key holds side tokens (v1.671), else at its 5.2 sizes on the task, and the
        decision is chosen by 5.3 with no prior. Under ``cost_effective`` on a ``batchable`` task each side is
        priced at its model's batch rates when it has them and each pair names its ``price_kind`` (5.2
        v1.768), the delegate routers' pairs staying at standard rates (13.3), and with ``live`` True every pair is at
        standard rates with no ``price_kind`` (5.2 v1.785). Raises ``ValueError`` for an unknown flavor, a
        ``policy`` that is not None or a ``Policy``, a ``live`` that is not a bool, ``roots`` or ``leaves`` that is not a non-empty
        list or tuple of ``str`` with no ID twice, or a registry ID equal to a pair's; ``KeyError``
        for an unknown task, root, leaf or generator; :class:`NoModelClearsBar` as ``select`` does.
        """
        if flavor not in FLAVORS:
            raise ValueError(f"unknown flavor {_shown(flavor)}; expected one of {FLAVORS}")
        if policy is not None and not isinstance(policy, Policy):
            raise ValueError(f"policy must be None or a Policy, got {type(policy).__name__}")
        _check_live(live)  # DESIGN 5.2 v1.785
        if task_name not in self.tasks:
            raise KeyError(f"unknown task: {_shown(task_name)}")
        task = self.tasks[task_name]
        sides = []
        for label, ids in (("roots", roots), ("leaves", leaves)):
            if not isinstance(ids, (list, tuple)) or not ids \
                    or not all(isinstance(model_id, str) for model_id in ids):
                raise ValueError(f"{label} must be a non-empty list or tuple of model IDs, got {_shown(ids)}")
            if len(set(ids)) != len(ids):
                raise ValueError(f"{label} names a model twice: {_shown(list(ids))}")
            sides.append([self.registry.get(model_id) for model_id in ids])
        excluded = set(_exclusions(exclude_models))  # DESIGN 5.2 v1.1091: checked where it is read
        generator_base = generator_family = None
        if generator_model is not None:
            generator = self.registry.get(generator_model)
            generator_base, generator_family = generator.base_id, generator.family
        pairs = [(root, leaf) for root in sides[0] for leaf in sides[1]]
        for root, leaf in pairs:
            pair_id = f"{root.id}+{leaf.id}"
            if pair_id in self.registry:
                raise ValueError(f"registry model {_shown(pair_id)} has the id of a pair")
        batch = not live and self._at_batch_rates(task, flavor)  # DESIGN 5.2 v1.768 and v1.785
        candidates = tuple(self._pair_candidate(task, root, leaf, flavor, excluded, generator_base,
                                                generator_family, policy, batch)
                           for root, leaf in pairs)
        return self._choose(task, flavor, candidates, task.name, None,
                            {c.model_id for c in candidates})

    def select_workflow(self, workflow: Workflow, flavor: str = "cost_effective", *,
                        max_combinations: int = 100, policy: Optional[Policy] = None,
                        exclude_models: Iterable[str] = (),
                        procedures: Sequence[Procedure] = ()) -> WorkflowDecision:
        """Pick one admitted combination of ``workflow``'s step routes (DESIGN 4.8 v1.711).

        Admission is ``workflow_candidates``'s, on each combination's own whole runs. Under
        ``cost_effective`` the lowest mean cost per run wins, then the higher bound, then the first
        in order; under ``cost_blind`` the highest bound, then the lower mean cost, then the first.
        The product of each step's own bound is reported only as a diagnostic. Given a ``policy``
        or ``exclude_models`` (v1.739), a combination with a step route they bar is weighed but not
        admitted, the first such step in order giving its reason, after ``steps_changed`` and before
        ``insufficient_samples`` and ``below_bar``. A step route that is the ``id`` of one of
        ``procedures`` is screened as ``select`` screens one, by its own ID and then its named model,
        a model the registry lacks by its ID alone (v1.741). For each pair of ``workflow.checks`` whose
        checking task has ``independent_of_generator`` (v1.747), a combination whose checking route
        shares a model or family with the checked route, or whose routes cannot be read, is weighed but
        not admitted, after that screen. Raises ``ValueError`` for a ``workflow``
        that is not a ``Workflow``, an unknown flavor, a ``max_combinations`` that is not an int of at
        least 1, a ``policy`` that is not None or a ``Policy``, ``procedures`` that is not a list or
        tuple of ``Procedure``, two of them with one ``id`` or a registry ID equal to one's ``id``, or
        more combinations than the cap; ``KeyError`` for a step that is not a task;
        :class:`NoModelClearsBar` when none is admitted, naming the bar only when one is ``below_bar`` or none
        is weighed, else each reason with its count (v1.759).
        """
        if not isinstance(workflow, Workflow):
            raise ValueError(f"workflow must be a Workflow, got {_shown(workflow)}")
        if flavor not in FLAVORS:
            raise ValueError(f"unknown flavor {_shown(flavor)}; expected one of {FLAVORS}")
        if isinstance(max_combinations, bool) or not isinstance(max_combinations, int) \
                or max_combinations < 1:
            raise ValueError(f"max_combinations must be an int of at least 1, got {_shown(max_combinations)}")
        if policy is not None and not isinstance(policy, Policy):  # DESIGN 4.8 v1.739, select's words
            raise ValueError(f"policy must be None or a Policy, got {type(policy).__name__}")
        # DESIGN 4.8 v1.741: the procedures checks in call_workflow's words (7 v1.734)
        if not isinstance(procedures, (list, tuple)) \
                or not all(isinstance(proc, Procedure) for proc in procedures):
            raise ValueError("procedures must be a list or tuple of Procedure, "
                             f"got {type(procedures).__name__}")
        by_proc: Dict[str, Procedure] = {}
        for proc in procedures:
            if proc.id in by_proc:
                raise ValueError(f"two procedures have the id {_shown(proc.id)}")
            if proc.id in self.registry:
                raise ValueError(f"registry model {_shown(proc.id)} has the id of a procedure")
            by_proc[proc.id] = proc
        excluded = set(_exclusions(exclude_models))  # DESIGN 5.2 v1.1091: checked where it is read
        for step in workflow.steps:
            if step not in self.tasks:
                raise KeyError(f"unknown task: {_shown(step)} (a step of workflow {_shown(workflow.id)})")
        count = len(self.stats.workflow_runs(workflow.id))
        if count > max_combinations:
            raise ValueError(f"workflow {_shown(workflow.id)} has {count} combinations in stats, over "
                             f"max_combinations={max_combinations}")
        candidates = tuple(workflow_candidates(workflow, self.stats))
        if policy is not None or excluded:  # DESIGN 4.8 v1.739; without them v1.711's candidates
            candidates = tuple(self._screened(c, policy, excluded, by_proc) for c in candidates)
        if workflow.checks:  # DESIGN 4.8 v1.747, after the screen; without checks v1.741's candidates
            candidates = tuple(self._checked(workflow, c, by_proc) for c in candidates)
        products = tuple(self._step_bound_product(c) for c in candidates)
        admitted = [c for c in candidates if c.admitted]
        if not admitted:
            raise NoModelClearsBar(_workflow_refusal(workflow, candidates), candidates)
        if flavor == "cost_effective":  # min keeps the first of equal keys: the first in order
            chosen = min(admitted, key=lambda c: (c.mean_cost_usd, -c.quality_lb))
        else:
            chosen = min(admitted, key=lambda c: (-c.quality_lb, c.mean_cost_usd))
        return WorkflowDecision(workflow.id, flavor, chosen, candidates, products)

    def _screened(self, candidate: WorkflowCandidate, policy: Optional[Policy],
                  excluded: set, procedures: Mapping[str, Procedure]) -> WorkflowCandidate:
        """``candidate`` refused by the first step route a rule bars, else itself (DESIGN 4.8 v1.739).

        ``steps_changed`` stays first; the screen's reason replaces ``insufficient_samples`` and
        ``below_bar``, and every count, bound and mean cost keeps its value.
        """
        if candidate.reason == "steps_changed":
            return candidate
        reason = self._screen_rule(candidate.routes, policy, excluded, procedures)
        if reason is not None:
            return replace(candidate, admitted=False, reason=reason)
        return candidate

    def _screen_rule(self, routes: Sequence[Tuple[str, str]], policy: Optional[Policy], excluded: set,
                     procedures: Mapping[str, Procedure]) -> Optional[str]:
        """The reason of the first of ``routes``, ``(step, route)`` pairs in step order, that a rule bars, else
        None (DESIGN 4.8 v1.739; ``promote --workflow`` reads it for its challenger from 10 v1.755)."""
        for step, route in routes:
            reason = self._step_route_rule(self.tasks[step], route, policy, excluded, procedures)
            if reason is not None:
                return reason
        return None

    def _checked(self, workflow: Workflow, candidate: WorkflowCandidate,
                 procedures: Mapping[str, Procedure]) -> WorkflowCandidate:
        """``candidate`` refused by the first of ``workflow.checks`` whose checking route shares a model
        or family with the checked route, or whose routes cannot be read, else itself (DESIGN 4.8 v1.747).

        ``steps_changed`` and v1.739's screen stay first; the reason replaces ``insufficient_samples``
        and ``below_bar``, and every count, bound and mean cost keeps its value.
        """
        if candidate.reason not in (None, INSUFFICIENT_SAMPLES, BELOW_BAR):
            return candidate
        refused = self._check_rule(workflow, dict(candidate.routes), procedures)
        if refused is None:
            return candidate
        return replace(candidate, admitted=False, reason=refused[2])

    def _check_rule(self, workflow: Workflow, routes: Mapping[str, str],
                    procedures: Mapping[str, Procedure]) -> Optional[Tuple[str, str, str]]:
        """The first pair of ``workflow.checks`` the v1.747 rule refuses on ``routes``, a mapping of step to
        route, as ``(checking, checked, reason)``, else None (DESIGN 4.8 v1.747; 7 v1.748 reads it too)."""
        for checking, checked in workflow.checks:
            if not self.tasks[checking].independent_of_generator:
                continue
            mine = self._route_models(self.tasks[checking], routes[checking], procedures)
            theirs = self._route_models(self.tasks[checked], routes[checked], procedures)
            if mine is None or theirs is None:
                reason = GENERATOR_UNKNOWN
            elif any(a.base_id == b.base_id for a in mine for b in theirs):
                reason = GENERATOR
            elif any(a.family == b.family for a in mine for b in theirs):
                reason = GENERATOR_FAMILY
            else:
                continue
            return checking, checked, reason
        return None

    def _route_models(self, task: Task, route: str,
                      procedures: Mapping[str, Procedure]) -> Optional[Tuple[Model, ...]]:
        """The registry models a step route may call, or None when they cannot be read (DESIGN 4.8
        v1.747): a model itself, a cascade of ``task`` its cheap and strong models, a procedure its
        named model or none."""
        if route in self.registry:
            return (self.registry.get(route),)
        cascade = next((c for c in task.cascades if c.id == route), None)
        if cascade is not None:
            ids: Tuple[str, ...] = (cascade.cheap, cascade.strong)
        elif route in procedures:
            named = procedures[route].model
            ids = () if named is None else (named,)
        else:
            return None
        if any(model_id not in self.registry for model_id in ids):
            return None
        return tuple(self.registry.get(model_id) for model_id in ids)

    def _step_route_rule(self, task: Task, route: str, policy: Optional[Policy], excluded: set,
                         procedures: Mapping[str, Procedure]) -> Optional[str]:
        """A step route's first refusing rule (DESIGN 4.8 v1.739): a registry model as that model,
        else a cascade of ``task`` or, from v1.741, one of ``procedures`` as ``select`` screens one,
        else the route by its ID alone."""
        if route in self.registry:
            return self._route_model_rule(route, policy, excluded)
        cascade = next((c for c in task.cascades if c.id == route), None)
        if cascade is not None:
            models: Tuple[str, ...] = (cascade.cheap, cascade.strong)
        elif route in procedures:  # 4.8 v1.741: its own ID, then its named model, if any
            named = procedures[route].model
            models = () if named is None else (named,)
        else:
            return self._route_model_rule(route, policy, excluded)
        reason = EXCLUDED_MODEL if route in excluded else _route_id_rule(policy, route)
        for model_id in models:
            if reason is None:
                reason = self._route_model_rule(model_id, policy, excluded)
        return reason

    def _route_model_rule(self, model_id: str, policy: Optional[Policy],
                          excluded: set) -> Optional[str]:
        """Rule 1, then rules 5b to 5d, on a registry model; on an ID the registry lacks, rule 1 and
        ``allowed_routes`` on the ID, then the policy failing closed on what it cannot read (4.8 v1.739)."""
        if model_id in self.registry:
            model = self.registry.get(model_id)
            if model.id in excluded or model.base_id in excluded:
                return EXCLUDED_MODEL
            return _policy_rule(policy, model)
        if model_id in excluded:
            return EXCLUDED_MODEL
        return _route_id_rule(policy, model_id) or _unstated_rule(policy)

    def _step_bound_product(self, candidate: WorkflowCandidate) -> Optional[float]:
        """Each step's own bound for its route multiplied in step order, None when the steps changed
        (DESIGN 4.8 v1.711): a diagnostic that no admission, rule or pick reads."""
        if candidate.reason == "steps_changed":
            return None
        product = 1.0
        for step, route in candidate.routes:
            product *= wilson_lower_bound(*self.stats.get(step, route), self.tasks[step].confidence)
        return product

    def _pair_candidate(self, task: Task, root, leaf, flavor: str, excluded: set,
                        generator_base: Optional[str], generator_family: Optional[str],
                        policy: Optional[Policy], batch: bool = False) -> Candidate:
        """A root and leaf pair as one candidate (DESIGN 5.2 v1.670), each side priced at its mean
        side tokens with no cache count when the pair's key holds them (v1.671), with ``batch`` at its
        model's batch rates when it has them (v1.768)."""
        pair_id = f"{root.id}+{leaf.id}"
        names = (task.name, None)
        successes, trials = self.stats.get(task.name, pair_id)
        slow, p95 = self._latency_rule(task, pair_id)
        reason = (self._model_rule(task, root, excluded, generator_base, generator_family,
                                   task.expected_input_tokens, names, policy)
                  or self._model_rule(task, leaf, excluded, generator_base, generator_family,
                                      task.expected_input_tokens, names, policy)
                  or slow or self._consistency_rule(task, pair_id)
                  or self._measured_rule(task, successes, trials))
        # the delegate routers' ``_pair_cost`` takes no ``batch``, and their ``_at_batch_rates`` is False (v1.768)
        list_cost = self._pair_cost(task, root, leaf, self.stats.mean_side_tokens(task.name, pair_id),
                                    **({"batch": True} if batch else {}))
        return Candidate(
            model_id=pair_id,
            family=root.family,
            successes=successes,
            trials=trials,
            quality_lb=wilson_lower_bound(successes, trials, task.confidence),
            routing_cost=list_cost if flavor == "cost_effective" else 0.0,
            list_cost=list_cost,
            eligible=reason in _ELIGIBLE_REASONS,
            passes=reason == PASSES,
            reason=reason,
            p95_latency_ms=p95,
            price_kind=_route_kind(batch, root, leaf),
        )

    def _pair_cost(self, task: Task, root, leaf, sides, batch: bool = False) -> float:
        """A pair's list cost, the root's plus the leaf's (DESIGN 5.2 v1.670): each at its 5.2 sizes on
        the task, or with ``sides``, the pair key's mean side tokens, one call of each (v1.671). The
        delegate's ``select_pair`` for K > 1 work calls prices each side's K calls (13.2 v1.686). With
        ``batch`` each side is at its model's batch rates when it has them (5.2 v1.768); without it no
        ``batch`` keyword is passed, as the delegate routers' ``_side_cost`` takes none."""
        kind = {"batch": True} if batch else {}
        if sides is None:
            return self._list_cost(task, root, **kind) + self._list_cost(task, leaf, **kind)
        # DESIGN 5.2 v1.671: one call of each side, over its items_per_call (v1.573)
        return self._side_cost(root, sides[0], **kind) + self._side_cost(leaf, sides[1], **kind)

    @staticmethod
    def _side_cost(model, tokens: Tuple[int, int], batch: bool = False) -> float:
        """One side of a pair at its mean side tokens, over its items_per_call (5.2 v1.671), with
        ``batch`` at its batch rates when it has them (v1.768)."""
        return model.cost(*tokens, **({"batch": True} if batch else {})) / model.items_per_call

    def _choose(self, task: Task, flavor: str, candidates: Tuple[Candidate, ...], name: str,
                slice_name: Optional[str], no_prior: set) -> RouteDecision:
        """The decision 5.3 chooses from these candidates, shared by ``select`` and ``select_pair``.

        ``no_prior`` holds the IDs no prior scores: a cascade's and a procedure's (7 v1.532, 5.2
        v1.577), and every pair (5.2 v1.670). From v1.1126 the last refusal names the task's
        ``prior_category`` when the router has priors whose ``.categories``, a mapping, lack it (DESIGN 4.2 v1.1126).
        """
        passing = [c for c in candidates if c.passes]
        if passing:
            passing.sort(key=lambda c: (c.routing_cost, -c.quality_lb, c.model_id))
            pick_reason = None
            if task.failure_policy == "retry_same":  # DESIGN 5.3 v1.567
                per_call_first = passing[0].model_id
                passing.sort(key=lambda c: (_per_success(c), -c.quality_lb, c.model_id))
                if passing[0].model_id != per_call_first:
                    pick_reason = CHEAPER_PER_SUCCESS
            under = []
            if task.fallback_below_bar:
                under = sorted((c for c in candidates
                                if c.eligible and not c.passes and c.trials > 0),
                               key=lambda c: (-c.quality_lb, c.routing_cost, c.model_id))
            return self._decision(task, flavor, passing + under, False, "measured", candidates,
                                  under=frozenset(c.model_id for c in under),
                                  name=name, slice_name=slice_name, pick_reason=pick_reason)

        where = f"task {_shown(name)}" + ("" if slice_name is None else f" slice {_shown(slice_name)}")
        if task.on_no_model == "refuse":
            raise NoModelClearsBar(
                f"no model clears the bar {task.bar} for {where}", candidates)

        eligible = [c for c in candidates if c.eligible]
        measured = sorted((c for c in eligible if c.trials > 0),
                          key=lambda c: (-c.quality_lb, c.routing_cost, c.model_id))
        if measured:
            return self._decision(task, flavor, measured, True, "measured", candidates,
                                  name=name, slice_name=slice_name)

        if self.priors is not None and task.prior_category is not None:
            scored = []
            for c in eligible:
                if c.model_id in no_prior:  # no cascade, procedure or pair has one (5.2 v1.670)
                    continue
                score = self.priors.score(task.prior_category, c.model_id)
                if score is not None:
                    scored.append((score, c))
            scored.sort(key=lambda pair: (-pair[0], pair[1].routing_cost, pair[1].model_id))
            if scored:
                return self._decision(task, flavor, [c for _, c in scored], True, "prior",
                                      candidates, name=name, slice_name=slice_name)

        categories = getattr(self.priors, "categories", None)  # review iter-1114 should-fix 1: a subclass may hold none
        lacked = ""
        if task.prior_category is not None and isinstance(categories, abc.Mapping) \
                and task.prior_category not in categories:  # DESIGN 4.2 v1.1126
            lacked = f": prior_category {_shown(task.prior_category)} is not a priors category"
        raise NoModelClearsBar(
            f"no eligible measured or prior-scored model for {where}{lacked}", candidates)

    def decide_delegation(self, task_name: str, parent_model: str,
                          flavor: str = "cost_effective", *, context_tokens: int,
                          brief_tokens: int, result_tokens: int, carry_turns: int = 0,
                          work_calls: int = 1, inline_separate_call: bool = True,
                          cached_read_ratio: float = 1.0,
                          output_reread_share: float = 1.0,
                          brief_output_tokens: Optional[int] = None,
                          generator_model: Optional[str] = None,
                          exclude_models: Iterable[str] = (),
                          policy: Optional[Policy] = None,
                          delegate_roots: Optional[Sequence[str]] = None,
                          delegate_leaves: Optional[Sequence[str]] = None,
                          depth: Optional[int] = None):
        """Decide whether ``parent_model`` does the work inline or delegates it.

        The work is ``work_calls`` successive calls of the task, one by default.
        Returns a :class:`~model_routing.delegation.DelegationDecision`; the delegate
        is this router's ``select`` with the brief added to the task's input, and for
        ``work_calls`` > 1 its window checked against its last call and its cost taken
        over its K calls (DESIGN 13.3). ``cached_read_ratio`` prices the parent's
        reads of its context in the inline work calls at that fraction of its list
        input price, for a parent whose provider caches the prompt prefix; every other
        read and all output stay at list price (DESIGN 13.2). ``output_reread_share`` is
        the share of each work call's output that later calls re-read, for a model whose
        history drops its reasoning; it scales those re-reads on both paths and never a
        written output or a context check (DESIGN 13.1, 13.2). ``brief_output_tokens`` is
        what the call that writes the brief outputs, by default ``brief_tokens``; it prices
        that output alone, while every read of the brief keeps ``brief_tokens`` (DESIGN
        13.1). A ``policy`` runs the delegate's ``select`` under it and keeps a parent it
        rules out from working inline (DESIGN 13.3 and 13.4 v1.624). With
        ``delegate_roots`` and ``delegate_leaves``, both or neither, the delegate is a
        delegating harness's pair, this router's ``select_pair`` on the briefed task, and
        for ``work_calls`` > 1 each side's window checked against the last call and its K
        calls priced as a history of its own (DESIGN 13.1 to 13.3 v1.684, v1.686). Raises
        ``KeyError`` for an unknown task, parent or generator, ``ValueError`` for an
        unknown flavor, an invalid token count (``brief_output_tokens`` included, unless
        None), ``work_calls`` below 1, one of the pair's keywords
        without the other, or a
        ``cached_read_ratio`` or ``output_reread_share`` that is not a number from 0
        to 1, or a ``policy`` that is not None or a ``Policy``, and
        :class:`NoModelClearsBar` when neither path is allowed (DESIGN section 13). ``depth`` is where the
        caller sits in a tree of hand-offs, the root at 0 (None counts as 0); at or past the task's
        ``max_delegation_depth`` the work stays inline with ``depth_cap`` when the parent may and clears the
        bar, else :class:`NoModelClearsBar` (DESIGN 13.1 and 13.5 v1.691).
        """
        from .delegation import decide_delegation
        return decide_delegation(self, task_name, parent_model, flavor,
                                 context_tokens=context_tokens, brief_tokens=brief_tokens,
                                 result_tokens=result_tokens, carry_turns=carry_turns,
                                 work_calls=work_calls,
                                 inline_separate_call=inline_separate_call,
                                 cached_read_ratio=cached_read_ratio,
                                 output_reread_share=output_reread_share,
                                 brief_output_tokens=brief_output_tokens,
                                 generator_model=generator_model,
                                 exclude_models=exclude_models, policy=policy,
                                 delegate_roots=delegate_roots, delegate_leaves=delegate_leaves,
                                 depth=depth)

    def _pinned(self, task: Task, flavor: str, candidates: Tuple[Candidate, ...], pin_route: str,
                allow_below_bar: bool, name: str, slice_name: Optional[str]) -> RouteDecision:
        """The decision of a pinned call (DESIGN 5.2 v1.639): the pin alone, or a refusal."""
        by_id = {c.model_id: c for c in candidates}
        if pin_route not in by_id:
            raise ValueError(f"pin_route {_shown(pin_route)} is no route of this call: a registry model, "
                             f"a cascade of the task with cascades=True or one of procedures")
        pinned = by_id[pin_route]
        where = f"task {_shown(name)}" + ("" if slice_name is None else f" slice {_shown(slice_name)}")
        if not pinned.eligible:
            raise NoModelClearsBar(f"pinned route {_shown(pin_route)} is {pinned.reason} for {where}; "
                                   f"a pin keeps rules 1 to 5h", candidates)  # 5.2 v1.668
        if not pinned.passes and not allow_below_bar:
            raise NoModelClearsBar(f"pinned route {_shown(pin_route)} is {pinned.reason} for {where}; "
                                   f"pass allow_below_bar=True to run it under the bar", candidates)
        return self._decision(task, flavor, [pinned], not pinned.passes, "pinned", candidates,
                              name=name, slice_name=slice_name)

    @staticmethod
    def _model_rule(task: Task, model, excluded: set, generator_base: Optional[str],
                    generator_family: Optional[str], fit_input: int,
                    names: Tuple[str, Optional[str]],
                    policy: Optional[Policy] = None) -> Optional[str]:
        """The first of rules 1 to 5d (DESIGN 5.2) that applies to ``model``, or None.

        Rules 1 and 3 read ``base_id`` too, so they cover a model's variants (v1.572). Rule 5a
        (v1.586) matches ``scope_tasks`` against ``names``, the task's name and a sliced call's key.
        Rules 5b to 5d are the ``policy``'s (v1.622).
        """
        if model.id in excluded or model.base_id in excluded:  # DESIGN 5.2 v1.572
            return EXCLUDED_MODEL
        if model.family in task.exclude_families:
            return EXCLUDED_FAMILY
        if task.independent_of_generator and generator_base is not None \
                and model.base_id == generator_base:
            return GENERATOR
        if task.independent_of_generator and generator_family is not None \
                and model.family == generator_family:
            return GENERATOR_FAMILY
        if model.context_window < fit_input + task.expected_output_tokens:
            return CONTEXT_TOO_SMALL
        if model.max_input_tokens is not None and model.max_input_tokens < fit_input:  # DESIGN 5.2 v1.805
            return CONTEXT_TOO_SMALL
        if model.scope_tasks and not _in_scope(model.scope_tasks, *names):
            return OUT_OF_SCOPE
        return _policy_rule(policy, model)

    def _latency_rule(self, task: Task, route_id: str) -> Tuple[Optional[str], Optional[float]]:
        """Rules 5e and 5f (DESIGN 5.2 v1.628) on a route's own key: its reason or None, and its time.

        The time is the key's p95 once it holds at least ``min_samples`` times, else unknown (None),
        which ``latency_unknown`` ``"deny"`` rules out. Without a bar, (None, None).
        """
        if task.max_p95_ms is None:
            return None, None
        p95 = None
        if len(self.stats.latencies(task.name, route_id)) >= task.min_samples:
            p95 = self.stats.p95_latency_ms(task.name, route_id)
        if p95 is None:
            return (LATENCY_UNKNOWN if task.latency_unknown == "deny" else None), None
        return (TOO_SLOW if p95 > task.max_p95_ms else None), p95

    def _consistency_rule(self, task: Task, route_id: str) -> Optional[str]:
        """Rules 5g and 5h (DESIGN 5.2 v1.668) on a route's own key: its reason or None.

        The share is the key's ``self_consistency`` once it holds at least ``min_samples`` rerun items,
        compared with no bound; with fewer it is unknown, which the minimum refuses. Without one, None.
        """
        if task.min_self_consistency is None:
            return None
        items, alike = self.stats.consistency(task.name, route_id)
        if items < task.min_samples:
            return CONSISTENCY_UNKNOWN
        return INCONSISTENT if alike / items < task.min_self_consistency else None

    @staticmethod
    def _measured_rule(task: Task, successes: int, trials: int) -> str:
        """Rules 6 to 8 (DESIGN 5.2) on these counts."""
        if trials < task.min_samples:
            return INSUFFICIENT_SAMPLES
        if wilson_lower_bound(successes, trials, task.confidence) < task.bar:
            return BELOW_BAR
        return PASSES

    def _candidate(self, task: Task, model, flavor: str, excluded: set,
                   generator_base: Optional[str],
                   generator_family: Optional[str], fit_input: int,
                   names: Tuple[str, Optional[str]], policy: Optional[Policy] = None,
                   batch: bool = False) -> Candidate:
        successes, trials = self.stats.get(task.name, model.id)
        slow, p95 = self._latency_rule(task, model.id)  # DESIGN 5.2 v1.628: after 5d, before 6
        reason = (self._model_rule(task, model, excluded, generator_base, generator_family,
                                   fit_input, names, policy)
                  or slow or self._consistency_rule(task, model.id)  # 5.2 v1.668: after 5f, before 6
                  or self._measured_rule(task, successes, trials))
        # the delegation routers' ``_list_cost`` takes no ``batch``, and their ``_at_batch_rates`` is False (5.2 v1.767)
        list_cost = self._list_cost(task, model, batch=batch) if batch else self._list_cost(task, model)
        counts = self._cache_counts(task, model)
        mean = self.stats.mean_tokens(task.name, model.id)
        return Candidate(
            model_id=model.id,
            family=model.family,
            successes=successes,
            trials=trials,
            quality_lb=wilson_lower_bound(successes, trials, task.confidence),
            routing_cost=list_cost if flavor == "cost_effective" else 0.0,
            list_cost=list_cost,
            eligible=reason in _ELIGIBLE_REASONS,
            passes=reason == PASSES,
            reason=reason,
            pricing_basis=model.pricing_basis,
            cost_breakdown=None if counts is None else _breakdown(model, *mean, *counts, batch=batch),
            cache_price_unknown=() if counts is None else _unknown_cache_prices(model, *counts),
            p95_latency_ms=p95,
            price_kind=None if not batch else BATCH if model.batch_price_in is not None else STANDARD,
        )

    def _cascade_candidate(self, task: Task, cascade: Cascade, flavor: str, excluded: set,
                           generator_base: Optional[str],
                           generator_family: Optional[str], fit_input: int,
                           names: Tuple[str, Optional[str]],
                           policy: Optional[Policy] = None, session: bool = False,
                           warm: Optional[str] = None, batch: bool = False) -> Candidate:
        """A cascade as one candidate (DESIGN 7 v1.532 and v1.536).

        ``cascade_unknown_model`` when the registry lacks either model; else rule 1 on its
        own ``id``, then rules 1 to 5 on the cheap model and then the strong one, then rules 6
        to 8 on its own counts. Its cost is the cheap model's call at its sizes plus ``p``,
        the share of its trials that escalated, times the strong model reading the input and
        the cheap model's output and writing that output again. Each leg is priced at its own
        model's measured cache counts, the strong model's fitted inside the hand-up read, never
        the cheap model's share, with the breakdown and unknown prices of both (5.2 v1.591).
        With ``session`` each leg's cached reads are at its input price unless its model is
        ``warm``, the warm session route (5.2 v1.700). With ``batch`` each leg is at its model's batch
        rates when it has them (5.2 v1.768).
        """
        successes, trials = self.stats.get(task.name, cascade.id)
        quality_lb = wilson_lower_bound(successes, trials, task.confidence)
        slow, p95 = self._latency_rule(task, cascade.id)  # its own key's times (5.2 v1.628)
        if cascade.cheap not in self.registry or cascade.strong not in self.registry:
            return Candidate(model_id=cascade.id, family="", successes=successes,
                             trials=trials, quality_lb=quality_lb, routing_cost=0.0,
                             list_cost=0.0, eligible=False, passes=False,
                             reason=CASCADE_UNKNOWN_MODEL, p95_latency_ms=p95)
        cheap = self.registry.get(cascade.cheap)
        strong = self.registry.get(cascade.strong)
        reason = EXCLUDED_MODEL if cascade.id in excluded else _route_id_rule(policy, cascade.id)
        for model in (cheap, strong):
            if reason is None:
                reason = self._model_rule(task, model, excluded, generator_base,
                                          generator_family, fit_input, names, policy)
        if reason is None:
            reason = (slow or self._consistency_rule(task, cascade.id)  # 5.2 v1.668
                      or self._measured_rule(task, successes, trials))
        size_in, size_out = _sizes(self.stats, task, cheap.id)
        p = self.stats.escalations(task.name, cascade.id) / trials if trials else 0.0
        read = size_in + size_out
        low = self._cache_counts(task, cheap)  # inside size_in, its own mean, already
        high = self._cache_counts(task, strong)
        high = None if high is None else _fit(high, read)
        low = _session_counts(low, cheap.id, session, warm)  # DESIGN 5.2 v1.700
        high = _session_counts(high, strong.id, session, warm)
        list_cost = (_call_cost(cheap, size_in, size_out, low, batch)
                     + p * _call_cost(strong, read, size_out, high, batch))
        breakdown, unknown = None, ()
        if low is not None or high is not None:  # DESIGN 5.2 v1.591
            low_counts = (0, 0) if low is None else low
            high_counts = (0, 0) if high is None else high
            parts = zip(_breakdown(cheap, size_in, size_out, *low_counts, per_item=False, batch=batch),
                        _breakdown(strong, read, size_out, *high_counts, per_item=False, batch=batch))
            breakdown = tuple(mine + p * theirs for mine, theirs in parts)
            needed = (set(_unknown_cache_prices(cheap, *low_counts))
                      | set(_unknown_cache_prices(strong, *high_counts)))
            unknown = tuple(n for n in ("price_cached_in", "price_cache_write") if n in needed)
        return Candidate(
            model_id=cascade.id,
            family=strong.family,
            price_kind=_route_kind(batch, cheap, strong),  # DESIGN 5.1 v1.768
            successes=successes,
            trials=trials,
            quality_lb=quality_lb,
            routing_cost=list_cost if flavor == "cost_effective" else 0.0,
            list_cost=list_cost,
            eligible=reason in _ELIGIBLE_REASONS,
            passes=reason == PASSES,
            reason=reason,
            cost_breakdown=breakdown,
            cache_price_unknown=unknown,
            p95_latency_ms=p95,
        )

    def _procedure_candidate(self, task: Task, proc: Procedure, flavor: str, excluded: set,
                             generator_base: Optional[str],
                             generator_family: Optional[str], fit_input: int,
                             names: Tuple[str, Optional[str]],
                             policy: Optional[Policy] = None, session: bool = False,
                             warm: Optional[str] = None, batch: bool = False) -> Candidate:
        """A procedure as one candidate (DESIGN 5.2 v1.577).

        ``procedure_unknown_model`` when the registry lacks its named model; else rule 1 on its
        own ``id``, then rules 1 to 5 on its named model, if any, then rules 6 to 8 on its own
        counts. Its cost is its mean cost per trial once measured, before that one call of its
        model at the task's sizes, or 0.0 without a model. That one call is priced at its model's
        measured cache counts fitted inside the task's input, undivided, with their breakdown and
        unknown prices (5.2 v1.591). With ``session`` that call's cached reads are at the input
        price unless its model is ``warm``, the warm session route (5.2 v1.700). With ``batch`` that call
        is at its model's batch rates when it has them; a recorded mean cost is read as it is (5.2 v1.768).
        """
        successes, trials = self.stats.get(task.name, proc.id)
        quality_lb = wilson_lower_bound(successes, trials, task.confidence)
        slow, p95 = self._latency_rule(task, proc.id)  # its own key's times (5.2 v1.628)
        model = None
        if proc.model is not None:
            if proc.model not in self.registry:
                return Candidate(model_id=proc.id, family="", successes=successes,
                                 trials=trials, quality_lb=quality_lb, routing_cost=0.0,
                                 list_cost=0.0, eligible=False, passes=False,
                                 reason=PROCEDURE_UNKNOWN_MODEL, p95_latency_ms=p95)
            model = self.registry.get(proc.model)
        reason = EXCLUDED_MODEL if proc.id in excluded else _route_id_rule(policy, proc.id)
        if reason is None and model is not None:
            reason = self._model_rule(task, model, excluded, generator_base, generator_family,
                                      fit_input, names, policy)
        if reason is None:
            reason = (slow or self._consistency_rule(task, proc.id)  # 5.2 v1.668
                      or self._measured_rule(task, successes, trials))
        list_cost = self.stats.mean_cost(task.name, proc.id)
        breakdown, unknown = None, ()
        kind = _route_kind(batch)  # "standard" unless its one call is priced here (5.1 v1.768)
        if list_cost is None and model is None:
            list_cost = 0.0
        elif list_cost is None:
            size_in, size_out = task.expected_input_tokens, task.expected_output_tokens
            counts = self._cache_counts(task, model)
            counts = None if counts is None else _fit(counts, size_in)  # DESIGN 5.2 v1.591
            counts = _session_counts(counts, model.id, session, warm)  # 5.2 v1.700
            list_cost = _call_cost(model, size_in, size_out, counts, batch)
            kind = _route_kind(batch, model)
            if counts is not None:
                breakdown = _breakdown(model, size_in, size_out, *counts, per_item=False, batch=batch)
                unknown = _unknown_cache_prices(model, *counts)
        return Candidate(
            model_id=proc.id,
            family="" if model is None else model.family,
            price_kind=kind,
            successes=successes,
            trials=trials,
            quality_lb=quality_lb,
            routing_cost=list_cost if flavor == "cost_effective" else 0.0,
            list_cost=list_cost,
            eligible=reason in _ELIGIBLE_REASONS,
            passes=reason == PASSES,
            reason=reason,
            cost_breakdown=breakdown,
            cache_price_unknown=unknown,
            p95_latency_ms=p95,
        )

    def _cold(self, task: Task, model, candidate: Candidate, flavor: str, batch: bool = False) -> Candidate:
        """A registry model's candidate on a cold cache (DESIGN 5.2 v1.695): its measured cached
        reads at the input price and its measured writes kept, or the candidate itself when it has
        no measured cache counts; with ``batch`` at its batch rates when it has them (v1.767)."""
        counts = self._cache_counts(task, model)
        if counts is None:
            return candidate
        mean = self.stats.mean_tokens(task.name, model.id)
        write = counts[1]
        list_cost = model.cost(*mean, cached_input_tokens=0, cache_write_tokens=write,
                               **({"batch": True} if batch else {})) / model.items_per_call
        return replace(candidate, list_cost=list_cost,
                       routing_cost=list_cost if flavor == "cost_effective" else 0.0,
                       cost_breakdown=_breakdown(model, *mean, 0, write, batch=batch),
                       cache_price_unknown=_unknown_cache_prices(model, 0, write))

    def _cache_counts(self, task: Task, model) -> Optional[Tuple[int, int]]:
        """The measured cached reads and cache writes a route is priced at (DESIGN 5.2 v1.588).

        Each the rounded-down mean over the calls that reported it, 0 when none did, fitted
        inside the route's mean input with the write first, since a capped write would move its
        tokens to the input price and under-state a write premium. ``None`` when the stats hold
        no token totals, so no cache count either, or no cache count for the route: its price is
        then v1.587's. The delegation routers of 13.3 return ``None``. A cascade's legs and a
        procedure's model read them too (v1.591).
        """
        mean = self.stats.mean_tokens(task.name, model.id)
        if mean is None:
            return None
        cached, write = self.stats.mean_cache_tokens(task.name, model.id)
        if cached is None and write is None:
            return None
        write = min(0 if write is None else write, mean[0])
        return min(0 if cached is None else cached, mean[0] - write), write

    def _at_batch_rates(self, task: Task, flavor: str) -> bool:
        """Whether ``select`` prices the task's registry models at batch rates (DESIGN 5.2 v1.767)."""
        return flavor == "cost_effective" and task.batchable

    def _list_cost(self, task: Task, model, batch: bool = False) -> float:
        """A candidate's list-price cost at its 5.2 sizes, per item (DESIGN 5.2 v1.573).

        At its measured mean, one call, the cost is over the route's ``items_per_call``; at the
        task's expected sizes, one call of one item, it is that call's cost, undivided. A route
        with measured cache counts is priced at them through ``Model.cost`` (v1.588), with ``batch`` at a model's
        batch rates when it has them (v1.767). Without ``batch`` no ``batch`` keyword is passed, so a stand-in
        model whose ``cost`` takes none, as the evaluator's (12.3), is priced as before.
        """
        kind = {"batch": True} if batch else {}
        mean = self.stats.mean_tokens(task.name, model.id)
        if mean is None:
            return model.cost(task.expected_input_tokens, task.expected_output_tokens, **kind)
        counts = self._cache_counts(task, model)
        if counts is None:
            return model.cost(*mean, **kind) / model.items_per_call
        return model.cost(*mean, cached_input_tokens=counts[0],
                          cache_write_tokens=counts[1], **kind) / model.items_per_call

    @staticmethod
    def _decision(task: Task, flavor: str, ordered: Sequence[Candidate], below_bar: bool,
                  basis: str, candidates: Tuple[Candidate, ...],
                  under: frozenset = frozenset(), name: Optional[str] = None,
                  slice_name: Optional[str] = None,
                  pick_reason: Optional[str] = None) -> RouteDecision:
        chosen: List[Candidate] = list(ordered)
        per_success = None  # DESIGN 5.1 v1.567: at list price, in either flavor
        if task.failure_policy != "none" and chosen[0].quality_lb > 0:
            per_success = chosen[0].list_cost / chosen[0].quality_lb
        fallbacks = tuple(c.model_id for c in chosen[1:1 + task.max_fallbacks])
        return RouteDecision(
            task=task.name if name is None else name,
            flavor=flavor,
            primary=chosen[0].model_id,
            fallbacks=fallbacks,
            below_bar=below_bar,
            basis=basis,
            candidates=candidates,
            below_bar_fallbacks=tuple(m for m in fallbacks if m in under),
            slice=slice_name,
            failure_policy=task.failure_policy,
            expected_cost_per_success_usd=per_success,
            pick_reason=pick_reason,
            max_p95_ms=task.max_p95_ms,
        )
