"""Model metadata and the registry of routable models."""

from __future__ import annotations

import difflib
import math
import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path
from typing import Dict, Iterable, Mapping, Optional, Tuple, Union

from .tasks import _json_value, _shown, _shown_slice

PathLike = Union[str, Path]
_ISO_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_VARIANT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_VARIANT_KEYS = ("reasoning_effort", "harness", "context_policy", "items_per_call",
                 "provider_options")
_PRICING_BASES = ("list", "self_hosted")
_DEPLOYMENTS = ("api", "self_hosted")
_HOUR_KEYS = ("usd_per_hour", "tokens_per_hour_in", "tokens_per_hour_out", "utilization",
              "input_cost_share")
_CACHE_PRICES = ("price_cached_in", "price_cache_write")
_BATCH_PRICES = ("batch_price_in", "batch_price_out")  # DESIGN 4.1 v1.765
# DESIGN 4.1 v1.806: each batch cache price, the cache price it goes with and the tokens it prices
_BATCH_CACHE_PRICES = (("batch_price_cached_in", "price_cached_in", "cached reads"),
                       ("batch_price_cache_write", "price_cache_write", "cache writes"))
_RATE_LIMITS = ("rpm_limit", "tpm_limit")  # DESIGN 4.1 v1.789
_MAX_RATE_LIMIT = 2 ** 53  # budget.MAX_RATE_LIMIT, so a limiter built from a model never refuses it (4.6 v1.787)
# DESIGN 4.1 v1.985: the 31 keys Registry.load reads from a row, and the difflib ratio from which another key is
# taken for a slip of one of them
_ROW_KEYS = ("id", "family", "price_in", "price_out", "context_window", "aliases", "price_valid_until",
             "price_tiers", "pricing_basis", "deployment", "base_model", "scope_tasks", "price_cached_in",
             "price_cache_write", "regions", "zero_data_retention", "cache_ttl_s", "price_as_of",
             "batch_price_in", "batch_price_out", "rpm_limit", "tpm_limit", "max_input_tokens",
             "batch_price_cached_in", "batch_price_cache_write", "variants") + _HOUR_KEYS
_NEAR_KEY = 0.8


def _as_day(today) -> date:
    """``today`` as a date: a datetime counts as its own date, any other type raises TypeError."""
    if isinstance(today, datetime):  # before the date check: datetime is a date subclass
        return today.date()
    if not isinstance(today, date):
        raise TypeError(f"today must be a datetime.date, got {type(today).__name__}")
    return today


def _file_day(value) -> Optional[str]:
    """A file's top-level ``as_of`` if it names a real YYYY-MM-DD day, else None (DESIGN 4.1 v1.716)."""
    if not isinstance(value, str) or not _ISO_DAY.fullmatch(value):
        return None
    try:
        date.fromisoformat(value)
    except ValueError:
        return None
    return value


def _is_price(value) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value >= 0)


def _json_copy(value, at: str):
    """A new plain copy of a JSON value: mappings as dicts, lists and tuples as lists (DESIGN 4.1 v1.574).

    Raises ``ValueError`` naming ``at`` for anything else: a non-``str`` mapping key, a float that is
    not finite, or a value of another type.
    """
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{at} must be a finite float, got {_shown(value)}")
        return value
    if isinstance(value, (list, tuple)):
        return [_json_copy(item, f"{at}[{index}]") for index, item in enumerate(value)]
    if isinstance(value, Mapping):
        copied = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(f"a key in {at} must be a string, got {_shown(key)}")
            copied[key] = _json_copy(item, f"{at}[{_shown(key)}]")
        return copied
    raise ValueError(f"{at} must be None, a bool, an int, a finite float, a string, a list or a "
                     f"mapping, got {type(value).__name__}")


def self_hosted_prices(usd_per_hour, tokens_per_hour_in, tokens_per_hour_out, utilization,
                       input_cost_share) -> Tuple[float, float]:
    """``(price_in, price_out)`` in USD per 1M tokens of a model you serve (DESIGN 4.1 v1.581).

    The hour is split between input and output by ``input_cost_share``, and each side's share is
    spread over the tokens it handles in the used part of the hour, so an hour fully used at these
    throughputs is charged once. The throughputs describe one workload, and the split is an
    approximation: a unit that reads and writes in the same hour has no one price of each.
    """
    values = {"usd_per_hour": usd_per_hour, "tokens_per_hour_in": tokens_per_hour_in,
              "tokens_per_hour_out": tokens_per_hour_out, "utilization": utilization,
              "input_cost_share": input_cost_share}
    for name, value in values.items():
        try:
            finite = _is_price(value)
        except OverflowError:  # an int too large for a float (review iter-428 should-fix 2)
            finite = False
        if not finite:
            raise ValueError(f"{name} must be a finite number >= 0, got {_shown(value)}")
    for name in ("tokens_per_hour_in", "tokens_per_hour_out"):
        if values[name] <= 0:
            raise ValueError(f"{name} must be above 0, got {_shown(values[name])}")
    if not 0 < utilization <= 1:
        raise ValueError(f"utilization must be in (0, 1], got {_shown(utilization)}")
    if not input_cost_share <= 1:
        raise ValueError(f"input_cost_share must be in [0, 1], got {_shown(input_cost_share)}")
    derived = {}
    for name, share, tokens in (("price_in", input_cost_share, tokens_per_hour_in),
                                ("price_out", 1 - input_cost_share, tokens_per_hour_out)):
        try:
            price = float(usd_per_hour) * share / (float(tokens) * utilization) * 1_000_000
        except ZeroDivisionError:  # the product underflowed to 0
            price = math.inf
        if not math.isfinite(price):  # review iter-428 must-fix 2: a price that could never rank
            raise ValueError(f"the derived {name} is not a finite number: the hour, throughput and "
                             "utilization leave a float's range")
        derived[name] = price
    return derived["price_in"], derived["price_out"]


def _tier_prices(model, input_tokens) -> Tuple[float, float]:
    """The prices of one call that reads ``input_tokens``: the last tier it is over, else the base.

    ``Model.cost`` and the per-call delegation costs of DESIGN 13.2 v1.219 read them.
    """
    price_in, price_out = model.price_in, model.price_out
    for tier in model.price_tiers:
        if input_tokens > tier.above_input_tokens:
            price_in, price_out = tier.price_in, tier.price_out
    return price_in, price_out


def _batch_prices(model, input_tokens) -> Tuple[float, float]:
    """The batch rates of one call that reads ``input_tokens``, on a model with batch rates: those of the tier
    ``_tier_prices`` picks, else the base's (DESIGN 4.1 v1.779). ``Model.cost`` and the router's breakdown read them."""
    price_in, price_out = model.batch_price_in, model.batch_price_out
    for tier in model.price_tiers:
        if input_tokens > tier.above_input_tokens:
            price_in, price_out = tier.batch_price_in, tier.batch_price_out
    return price_in, price_out


def _cache_prices(model, batch: bool) -> Tuple[Optional[float], Optional[float]]:
    """The cached-read and cache-write prices of one call, each None when the model states none: on a batch call of a
    model with batch rates its batch cache prices, else its cache prices (DESIGN 4.1 v1.806). ``Model.cost`` and the
    router's breakdown read them."""
    if batch and model.batch_price_in is not None:
        return model.batch_price_cached_in, model.batch_price_cache_write
    return model.price_cached_in, model.price_cache_write


@dataclass(frozen=True)
class PriceTier:
    """The prices, in USD per 1M tokens, of a call whose input is over ``above_input_tokens``.

    Such a call pays ``price_in`` on all of its input tokens and ``price_out`` on all of its
    output tokens (DESIGN 4.1, v1.212). ``batch_price_in`` and ``batch_price_out`` are what such a call pays
    sent to its vendor's batch endpoint, both set or neither, ``None`` meaning not stated (4.1 v1.779).
    """

    above_input_tokens: int
    price_in: float
    price_out: float
    batch_price_in: Optional[float] = None  # DESIGN 4.1 v1.779
    batch_price_out: Optional[float] = None

    def __post_init__(self):
        above = self.above_input_tokens
        if not isinstance(above, int) or isinstance(above, bool) or above < 1:
            raise ValueError(f"above_input_tokens must be an int >= 1, got {_shown(above)}")
        for name in ("price_in", "price_out"):
            value = getattr(self, name)
            try:
                finite = _is_price(value)
            except OverflowError:  # an int too large for a float (DESIGN 4.1 v1.1155)
                finite = False
            if not finite:
                raise ValueError(f"{name} must be a finite number >= 0, got {_shown(value)}")
            object.__setattr__(self, name, float(value))
        if (self.batch_price_in is None) != (self.batch_price_out is None):  # DESIGN 4.1 v1.779
            raise ValueError("batch_price_in and batch_price_out are set together or not at all, got "
                             f"{_shown(self.batch_price_in)} and {_shown(self.batch_price_out)}")
        for name in _BATCH_PRICES:
            value = getattr(self, name)
            if value is None:
                continue
            try:
                finite = _is_price(value)
            except OverflowError:  # an int too large for a float
                finite = False
            if not finite:
                raise ValueError(f"{name} must be a finite number >= 0, got {_shown(value)}")
            object.__setattr__(self, name, float(value))


@dataclass(frozen=True)
class Variant:
    """A named setup of a model: labels of how the caller's harness runs it (DESIGN 4.1 v1.572).

    ``reasoning_effort``, ``harness`` and ``context_policy`` are labels: the library sets no effort
    from them and compacts nothing, and a variant's route has its own stats. ``items_per_call`` is how many items one call of the route handles, so a
    measured route is priced per item, its mean call over that number (4.1 and 5.2 v1.573).
    ``provider_options`` is sent: the executor passes a copy to the provider on each call of the
    route (4.1, 6 and 7 v1.574), for example ``{"reasoning_effort": "high"}``.
    """

    name: str
    reasoning_effort: Optional[str] = None
    harness: Optional[str] = None
    context_policy: Mapping[str, object] = field(default_factory=dict)
    items_per_call: int = 1
    provider_options: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.name, str) or not _VARIANT_NAME.fullmatch(self.name):
            raise ValueError(f"a variant name must match [A-Za-z0-9][A-Za-z0-9._-]*, "
                             f"got {_shown(self.name)}")
        for key in ("reasoning_effort", "harness"):
            value = getattr(self, key)
            if value is not None and (not isinstance(value, str) or not value):
                raise ValueError(f"{key} must be None or a non-empty string, got {_shown(value)}")
        policy = self.context_policy
        if not isinstance(policy, Mapping):
            raise ValueError(f"context_policy must be a mapping, got {_shown(policy)}")
        for key, value in policy.items():
            if not isinstance(key, str) or not key:
                raise ValueError(f"a context_policy key must be a non-empty string, got {_shown(key)}")
            if not (value is None or isinstance(value, (str, int))
                    or (isinstance(value, float) and math.isfinite(value))):
                raise ValueError(f"context_policy[{_shown(key)}] must be None, a bool, an int, a "
                                 f"finite float or a string, got {_shown(value)}")
        object.__setattr__(self, "context_policy", dict(policy))
        k = self.items_per_call
        if not isinstance(k, int) or isinstance(k, bool) or k < 1:  # DESIGN 4.1 v1.573
            raise ValueError(f"items_per_call must be an int >= 1, got {_shown(k)}")
        options = self.provider_options
        if not isinstance(options, Mapping):  # DESIGN 4.1 v1.574
            raise ValueError(f"provider_options must be a mapping, got {type(options).__name__}")
        if any(not isinstance(key, str) or not key for key in options):
            raise ValueError("a provider_options key must be a non-empty string")
        object.__setattr__(self, "provider_options", _json_copy(options, "provider_options"))


@dataclass(frozen=True)
class Model:
    """A routable model with list prices in USD per 1M tokens.

    ``id`` is a non-empty string with no white space at either end, case kept, checked first (4.1 v1.1193).
    ``family`` is a non-empty string with no white space at either end, case kept (4.1 v1.1100).
    ``aliases`` maps a provider name to that provider's ID for this model.
    ``price_valid_until`` is the last day, as ``YYYY-MM-DD``, on which the vendor
    states these prices, or ``None`` when no end date is stated. ``price_tiers`` holds the
    higher prices of long prompts, thresholds rising, each below ``context_window``.
    ``variant`` names a setup of the model, whose ``id`` is then ``<base>@<name>`` (4.1 v1.572).
    ``pricing_basis`` is ``"list"`` (a vendor's page) or ``"self_hosted"`` (prices derived from an
    hour of your own serving by ``self_hosted_prices``; 4.1 v1.581).
    ``deployment`` is where it runs, ``"api"`` or ``"self_hosted"``, ``None`` meaning ``"self_hosted"``
    for a self-hosted-priced model and ``"api"`` otherwise; ``base_model`` names a fine-tune's base,
    whose family a ``Registry`` requires it to have (4.1 v1.582). ``scope_tasks`` holds the task names
    or glob patterns the model is a candidate on, ``()`` meaning every task (4.1 v1.586), each a plain
    ``str``, not empty, with no white space at either end, as a task's name (4.1 v1.1119).
    ``price_cached_in`` and ``price_cache_write`` are USD per 1M input tokens read from and written to
    the provider's prompt cache, ``None`` meaning unknown, so the call's input price (4.1 v1.587).
    ``regions`` names the regions in which the caller's calls of it are served, ``()`` none stated, and
    ``zero_data_retention`` whether the provider keeps none of their prompts or outputs, ``None`` not
    stated: what the registry's owner states, never a certification, read only by a ``Policy`` (4.1 v1.622);
    an entry with white space at either end is refused, as a policy's padded region is (DESIGN 5.1 v1.1122).
    ``cache_ttl_s`` is how many seconds the provider keeps a prompt cache of it alive after a call reads it,
    ``None`` meaning unknown, read only by the executor's sessions (4.1 v1.697).
    ``batch_price_in`` and ``batch_price_out`` are USD per 1M tokens its vendor charges a call sent to its batch
    endpoint, both set or neither, ``None`` meaning not stated, read only by ``cost(..., batch=True)`` (4.1 v1.765).
    ``rpm_limit`` and ``tpm_limit`` are the requests and tokens per window the caller's account may send it,
    each ``None`` or an int from 1 to 2**53,
    and read, beside the checks of ``Model`` and ``Registry``, only by ``RateLimiter.from_registry`` (4.1 v1.789).
    ``max_input_tokens`` is the most input tokens one request may send it, an int from 1 to ``context_window``,
    ``None`` meaning no cap beyond the window, read by the router's fit rule and the delegation decision (4.1 v1.805).
    ``batch_price_cached_in`` and ``batch_price_cache_write`` are USD per 1M input tokens a batch call pays for a cached read
    and a cache write, each set exactly when batch rates and its cache price are, ``None`` otherwise (4.1 v1.806).
    """

    id: str
    family: str
    price_in: float
    price_out: float
    context_window: int
    aliases: Dict[str, str] = field(default_factory=dict)
    price_valid_until: Optional[str] = None
    price_tiers: Tuple[PriceTier, ...] = ()
    variant: Optional[Variant] = None
    pricing_basis: str = "list"
    deployment: Optional[str] = None
    base_model: Optional[str] = None
    scope_tasks: Tuple[str, ...] = ()
    price_cached_in: Optional[float] = None
    price_cache_write: Optional[float] = None
    regions: Tuple[str, ...] = ()
    zero_data_retention: Optional[bool] = None
    cache_ttl_s: Optional[float] = None
    price_as_of: Optional[str] = None  # DESIGN 4.1 v1.716
    batch_price_in: Optional[float] = None  # DESIGN 4.1 v1.765
    batch_price_out: Optional[float] = None
    rpm_limit: Optional[int] = None  # DESIGN 4.1 v1.789
    tpm_limit: Optional[int] = None
    max_input_tokens: Optional[int] = None  # DESIGN 4.1 v1.805
    batch_price_cached_in: Optional[float] = None  # DESIGN 4.1 v1.806
    batch_price_cache_write: Optional[float] = None

    def __post_init__(self):
        model_id = self.id  # DESIGN 4.1 v1.1193: first and as given, so 5, None, "" and " a/b " raise; case is kept
        if not (isinstance(model_id, str) and model_id and model_id == model_id.strip()):
            raise ValueError(f"id must be a non-empty string with no white space at either end, got {_shown(model_id)}")
        for name in ("price_in", "price_out"):  # DESIGN 4.1 v1.976: as a price tier's, so nan, -1, inf and True raise
            value = getattr(self, name)
            try:
                finite = _is_price(value)
            except OverflowError:  # an int too large for a float
                finite = False
            if not finite:
                raise ValueError(f"{name} must be a finite number >= 0, got {_shown(value)}")
            object.__setattr__(self, name, float(value))
        window = self.context_window  # DESIGN 4.1 v1.976: as is, so 2.5, "1000" and True raise
        if not isinstance(window, int) or isinstance(window, bool) or window < 1:
            raise ValueError(f"context_window must be an int >= 1, got {_shown(window)}")
        family = self.family  # DESIGN 4.1 v1.1100: as given, so None, 5, "" and " small" raise; case is kept
        if not (isinstance(family, str) and family and family == family.strip()):
            raise ValueError(f"model {_shown(self.id)}: family must be a non-empty string with no white space at either "
                             f"end, got {_shown(family)}")
        if not isinstance(self.pricing_basis, str) or self.pricing_basis not in _PRICING_BASES:
            raise ValueError(f"pricing_basis must be 'list' or 'self_hosted', got {_shown(self.pricing_basis)}")
        if self.pricing_basis == "self_hosted" and self.price_tiers:  # DESIGN 4.1 v1.581
            raise ValueError("a self_hosted model holds no price tiers: an hour costs the same "
                             "whatever a prompt's length")
        deployment = self.deployment
        if deployment is None:  # DESIGN 4.1 v1.582: a self-hosted-priced model is served by its owner
            deployment = "self_hosted" if self.pricing_basis == "self_hosted" else "api"
            object.__setattr__(self, "deployment", deployment)
        if not isinstance(deployment, str) or deployment not in _DEPLOYMENTS:
            raise ValueError(f"deployment must be 'api' or 'self_hosted', got {_shown(deployment)}")
        base = self.base_model
        if base is not None and (not isinstance(base, str) or not base):
            raise ValueError(f"base_model must be None or a non-empty string, got {_shown(base)}")
        _check_scope(self.id, self.scope_tasks)  # DESIGN 4.1 v1.586 and v1.1119
        _check_regions(self.regions)  # DESIGN 4.1 v1.622, a tuple as scope_tasks, and 5.1 v1.1122
        retention = self.zero_data_retention
        if retention is not None and not isinstance(retention, bool):
            raise ValueError(f"zero_data_retention must be None or a bool, got {_shown(retention)}")
        life = self.cache_ttl_s  # DESIGN 4.1 v1.697: None, or a finite number of seconds above 0
        if life is not None:
            try:
                fine = (isinstance(life, (int, float)) and not isinstance(life, bool)
                        and math.isfinite(life) and life > 0)
            except OverflowError:  # an int too large for a float
                fine = False
            if not fine:
                raise ValueError(f"cache_ttl_s must be None or a finite number of seconds above 0, "
                                 f"got {_shown(life)}")
            object.__setattr__(self, "cache_ttl_s", float(life))
        for name in _CACHE_PRICES:  # DESIGN 4.1 v1.587
            value = getattr(self, name)
            if value is None:
                continue
            try:
                finite = _is_price(value)
            except OverflowError:  # an int too large for a float
                finite = False
            if not finite:
                raise ValueError(f"{name} must be None or a finite number >= 0, got {_shown(value)}")
            if self.price_tiers:
                raise ValueError(f"a model with price_tiers takes no {name}: one cache price could "
                                 "under-state a long prompt's reads, so its tier's input price applies")
            if self.pricing_basis == "self_hosted":
                raise ValueError(f"a self_hosted model takes no {name}: its hour's throughputs already "
                                 "hold whatever its serving cached")
            object.__setattr__(self, name, float(value))
        if (self.batch_price_in is None) != (self.batch_price_out is None):  # DESIGN 4.1 v1.765
            raise ValueError("batch_price_in and batch_price_out are set together or not at all, got "
                             f"{_shown(self.batch_price_in)} and {_shown(self.batch_price_out)}")
        for name in _BATCH_PRICES:
            value = getattr(self, name)
            if value is None:
                continue
            try:
                finite = _is_price(value)
            except OverflowError:  # an int too large for a float
                finite = False
            if not finite:
                raise ValueError(f"{name} must be None or a finite number >= 0, got {_shown(value)}")
            if self.pricing_basis == "self_hosted":
                raise ValueError(f"a self_hosted model takes no {name}: its hour costs the same whenever a "
                                 "call is answered")
            object.__setattr__(self, name, float(value))
        for name, cache, kind in _BATCH_CACHE_PRICES:  # DESIGN 4.1 v1.806
            value = getattr(self, name)
            if value is None:
                if self.batch_price_in is not None and getattr(self, cache) is not None:
                    raise ValueError(f"a model with batch rates and {cache} states {name} too: what a batch call "
                                     f"pays for its {kind} is not otherwise stated")
                continue
            try:
                finite = _is_price(value)
            except OverflowError:  # an int too large for a float
                finite = False
            if not finite:
                raise ValueError(f"{name} must be None or a finite number >= 0, got {_shown(value)}")
            if getattr(self, cache) is None or self.batch_price_in is None:
                raise ValueError(f"{name} needs {cache} and batch rates, got {cache}={_shown(getattr(self, cache))} and "
                                 f"batch_price_in={_shown(self.batch_price_in)}")
            object.__setattr__(self, name, float(value))
        variant = self.variant
        if variant is not None:  # DESIGN 4.1 v1.572; an id without a variant is v1.571's
            if not isinstance(variant, Variant):
                raise ValueError(f"variant must be None or a Variant, got {_shown(variant)}")
            text = self.id if isinstance(self.id, str) else ""
            base, _, name = text.rpartition("@")
            if name != variant.name or not base or "@" in base:
                raise ValueError(f"model id {_shown(self.id)} must be <base>@{variant.name}, its "
                                 "base non-empty and holding no '@'")
            if base != base.strip():  # DESIGN 4.1 v1.1193: as an id's, since 5.2 v1.622 admits a variant by its base
                raise ValueError(f"model id {_shown(self.id)} must be <base>@{variant.name}, its base with no white "
                                 "space at either end")
        for name in ("price_valid_until", "price_as_of"):  # DESIGN 4.1 v1.15 and v1.716
            value = getattr(self, name)
            if value is not None:
                if not isinstance(value, str) or not _ISO_DAY.fullmatch(value):
                    raise ValueError(f"{name} must be a YYYY-MM-DD string, got {_shown(value)}")
                try:
                    date.fromisoformat(value)
                except ValueError:
                    raise ValueError(f"{name} is not a real day: {_shown(value)}") from None
        tiers = self.price_tiers
        if not isinstance(tiers, tuple):
            raise ValueError(f"price_tiers must be a tuple of PriceTier, got {_shown(tiers)}")
        previous = 0
        for tier in tiers:
            if not isinstance(tier, PriceTier):
                raise ValueError(f"price_tiers must hold PriceTier values, got {_shown(tier)}")
            if tier.above_input_tokens <= previous:
                raise ValueError("price_tiers thresholds must rise strictly, got "
                                 f"{_shown(tier.above_input_tokens)} after {_shown(previous)}")
            previous = tier.above_input_tokens
        if tiers and previous >= self.context_window:
            raise ValueError(f"price tier threshold {_shown(previous)} is not below the context window "
                             f"{_shown(self.context_window)}")
        cap = self.max_input_tokens  # DESIGN 4.1 v1.805: as is, so 922000.0, "922000" and True raise
        if cap is not None:
            if not isinstance(cap, int) or isinstance(cap, bool) or not 1 <= cap <= self.context_window:
                raise ValueError(f"max_input_tokens must be None or an int from 1 to the context window "
                                 f"{_shown(self.context_window)}, got {_shown(cap)}")
            if tiers and previous >= cap:
                raise ValueError(f"price tier threshold {_shown(previous)} is not below max_input_tokens {_shown(cap)}: no "
                                 "request could reach that tier")
        for tier in tiers:  # DESIGN 4.1 v1.779: batch rates on the base and every tier, or on none
            if (tier.batch_price_in is None) != (self.batch_price_in is None):
                if self.batch_price_in is None:
                    raise ValueError(f"the tier above {_shown(tier.above_input_tokens)} states batch rates and the model's "
                                     "batch_price_in is None: a batch call under the first threshold would have no "
                                     "stated rate")
                raise ValueError(f"the model states batch_price_in and the tier above {_shown(tier.above_input_tokens)} "
                                 "states none: a batch call over that threshold would have no stated rate")
        for name in _RATE_LIMITS:  # DESIGN 4.1 v1.789: as is, so 100.0, "100" and True raise
            value = getattr(self, name)
            if value is not None and (not isinstance(value, int) or isinstance(value, bool)
                                      or not 1 <= value <= _MAX_RATE_LIMIT):
                raise ValueError(f"{name} must be None or an int from 1 to 2**53, got {_shown(value)}")

    @property
    def base_id(self) -> str:
        """The model's ID without ``@<variant name>`` (DESIGN 4.1 v1.572)."""
        return self.id if self.variant is None else self.id.rpartition("@")[0]

    @property
    def items_per_call(self) -> int:
        """How many items one call handles: its variant's, 1 without one (DESIGN 4.1 v1.573)."""
        return 1 if self.variant is None else self.variant.items_per_call

    @property
    def provider_options(self) -> Dict[str, object]:
        """A new copy of its variant's provider options, ``{}`` without one (DESIGN 4.1 v1.574)."""
        if self.variant is None:
            return {}
        return _json_copy(self.variant.provider_options, "provider_options")

    def price_expired(self, today: date) -> bool:
        """Return True when the stated price end date is before ``today``."""
        today = _as_day(today)
        if self.price_valid_until is None:
            return False
        return today > date.fromisoformat(self.price_valid_until)

    def price_age_days(self, today: date) -> Optional[int]:
        """Whole days from ``price_as_of`` to ``today``, None without a date (DESIGN 4.1 v1.716)."""
        today = _as_day(today)
        if self.price_as_of is None:
            return None
        return (today - date.fromisoformat(self.price_as_of)).days

    def cost(self, input_tokens: int, output_tokens: int, *, cached_input_tokens: int = 0,
             cache_write_tokens: int = 0, batch: bool = False) -> float:
        """Return the list-price cost in USD of one call with these token counts.

        The call pays the prices of the last tier whose threshold its input is over, on all
        of its tokens, or ``price_in`` and ``price_out`` when it is over none. ``input_tokens``
        counts every input token, the call's cached reads and cache writes included; those are
        priced at ``price_cached_in`` and ``price_cache_write``, each the input price when
        ``None``, and with both counts 0 the cost is v1.586's bit for bit (DESIGN 4.1 v1.587).
        With ``batch=True`` a model with batch rates pays them on every token, its cached reads and
        writes at ``batch_price_cached_in`` and ``batch_price_cache_write``, each ``batch_price_in`` when ``None``
        (DESIGN 4.1 v1.806), and one without keeps its standard rates (4.1 v1.765); a tiered model pays the batch
        rates of the call's tier (4.1 v1.779).
        """
        if type(batch) is not bool:
            raise ValueError(f"batch must be a bool, got {_shown(batch)}")
        if batch and self.batch_price_in is not None:  # its cache prices are its batch ones (4.1 v1.806)
            price_in, price_out = _batch_prices(self, input_tokens)  # its tier's from v1.779
        else:
            price_in, price_out = _tier_prices(self, input_tokens)
        if (type(cached_input_tokens) is int and type(cache_write_tokens) is int
                and not cached_input_tokens and not cache_write_tokens):  # no bool: False is refused
            return (input_tokens * price_in + output_tokens * price_out) / 1_000_000
        for name, count in (("cached_input_tokens", cached_input_tokens),
                            ("cache_write_tokens", cache_write_tokens)):
            if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                raise ValueError(f"{name} must be an int >= 0, got {_shown(count)}")
        if cached_input_tokens + cache_write_tokens > input_tokens:
            raise ValueError(f"cached_input_tokens {_shown(cached_input_tokens)} plus cache_write_tokens "
                             f"{_shown(cache_write_tokens)} is over input_tokens {_shown(input_tokens)}, which counts "
                             "every input token of the call")
        read, write = _cache_prices(self, batch)  # DESIGN 4.1 v1.806
        read = price_in if read is None else read
        write = price_in if write is None else write
        uncached = input_tokens - cached_input_tokens - cache_write_tokens
        return (uncached * price_in + cached_input_tokens * read + cache_write_tokens * write
                + output_tokens * price_out) / 1_000_000

    def base_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Return the cost at ``price_in`` and ``price_out`` whatever the tiers.

        Linear: every delegation cost term of a model without tiers and the 13.9 held-out
        costs use it (DESIGN 13.2 v1.212 and v1.219).
        """
        return (input_tokens * self.price_in + output_tokens * self.price_out) / 1_000_000


def _load_tiers(value) -> Tuple[PriceTier, ...]:
    """The ``price_tiers`` of a models.json row: absent or null is no tier (DESIGN 4.1)."""
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ValueError(f"price_tiers must be a list of objects, got {_shown(value)}")
    tiers = []
    for item in value:
        if not isinstance(item, dict):
            raise ValueError(f"a price tier must be an object, got {_shown(item)}")
        tiers.append(PriceTier(item["above_input_tokens"], item["price_in"], item["price_out"],
                               item.get("batch_price_in"), item.get("batch_price_out")))  # DESIGN 4.1 v1.779
    return tuple(tiers)


def _check_keys(row) -> None:
    """Refuse the first key of a models.json row, in its order, that is no key the loader reads but that
    ``difflib`` finds close to one, naming both (DESIGN 4.1 v1.985); any other extra key is ignored."""
    for key in row:
        if key in _ROW_KEYS or (key == "variant" and row[key] is None):  # asdict writes a plain model's variant
            continue
        near = difflib.get_close_matches(key, _ROW_KEYS, n=1, cutoff=_NEAR_KEY)
        if near:
            raise ValueError(f"unknown key {_shown(key)}, did you mean {_shown(near[0])}?")


def _check_scope(model_id: str, value: object) -> None:
    """A model's ``scope_tasks`` (DESIGN 4.1 v1.586, 4.1 v1.1119): a tuple, so a frozen model's scope cannot change,
    each entry in 4.2 v1.1106's form for a task's name, a ``str`` whose type is ``str`` itself, not empty and equal
    to its own ``strip()``, a padded entry refused and not stripped, since it can name no task; the first bad entry
    in order is named, shown as 4.2 v1.1115 shows a refused slice."""
    def words() -> str:  # built only on a refusal (review iter-1106 nit 1)
        return (f"model {_shown(model_id)}: scope_tasks must be a tuple of non-empty strings with no white space at "
                f"either end, got {_shown(value)}")
    if not isinstance(value, tuple):
        raise ValueError(words())
    for entry in value:
        if not (type(entry) is str and entry and entry == entry.strip()):
            raise ValueError(f"{words()}, which holds {_shown_slice(entry)}")


def _check_regions(value: object) -> None:
    """A model's ``regions`` (DESIGN 4.1 v1.622, 5.1 v1.1122): v1.622's tuple of non-empty strings, its words kept,
    then each entry in 4.1 v1.1100's form for a family, equal to its own ``.strip()``, since a policy's region has
    no white space at either end either, so a padded entry would match none; the first padded entry in order is
    named, as 5.1 v1.1121 names a padded ``allowed_families`` item."""
    if not isinstance(value, tuple) or not all(isinstance(r, str) and r for r in value):
        raise ValueError(f"regions must be a tuple of non-empty strings, got {_shown(value)}")
    for entry in value:
        if entry != entry.strip():
            raise ValueError(f"regions must be a tuple of non-empty strings, got {_shown(value)}, which holds {_shown(entry)}, "
                             f"with white space at either end")


def _load_scope(value) -> Tuple[str, ...]:
    """The ``scope_tasks`` of a models.json row: absent, null or empty is every task (DESIGN 4.1 v1.586)."""
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ValueError(f"scope_tasks must be a list of task names or patterns, got {_shown(value)}")
    return tuple(value)


def _load_regions(value) -> Tuple[str, ...]:
    """The ``regions`` of a models.json row: absent or null is none stated (DESIGN 4.1 v1.622)."""
    if value is None:
        return ()
    if not isinstance(value, list):  # a string would be read as its characters
        raise ValueError(f"regions must be a list of region names, got {_shown(value)}")
    return tuple(value)


_PRICE_CEILING = 1_000_000  # USD per 1M tokens, a dollar a token: no loaded price is above it (DESIGN 4.1 v1.1202)
_TIER_PRICES = ("price_in", "price_out", "batch_price_in", "batch_price_out")


def _check_price_ceiling(model: "Model") -> None:
    """Refuse a loaded row's model with a price above ``_PRICE_CEILING``, naming the first (DESIGN 4.1 v1.1202)."""
    prices = [(name, getattr(model, name)) for name in ("price_in", "price_out") + _CACHE_PRICES + _BATCH_PRICES
              + tuple(name for name, _, _ in _BATCH_CACHE_PRICES)]
    prices += [(f"price_tiers[{index}].{name}", getattr(tier, name))
               for index, tier in enumerate(model.price_tiers) for name in _TIER_PRICES]
    for name, value in prices:
        if value is not None and value > _PRICE_CEILING:
            raise ValueError(f"{name} must be at most {_PRICE_CEILING} USD per 1M tokens, got {_shown(value)}")


def _load_prices(row) -> Tuple[str, float, float]:
    """A models.json row's basis and prices: list prices as the row holds them, which ``Model`` checks (DESIGN 4.1
    v1.976), or ones derived from its hour (4.1 v1.581)."""
    basis = row.get("pricing_basis")
    basis = "list" if basis is None else basis
    if not isinstance(basis, str) or basis not in _PRICING_BASES:
        raise ValueError(f"pricing_basis must be 'list' or 'self_hosted', got {_shown(basis)}")
    if basis == "list":
        named = [key for key in _HOUR_KEYS if key in row]
        if named:
            raise ValueError(f"{', '.join(named)} needs pricing_basis 'self_hosted'; a list row "
                             "states price_in and price_out")
        return basis, row["price_in"], row["price_out"]  # DESIGN 4.1 v1.976: as is, so "4" and true raise
    if any(key in row for key in ("price_in", "price_out", "price_tiers")):
        raise ValueError("a self_hosted row's prices are derived from its hour, so it takes no "
                         "price_in, price_out or price_tiers")
    cache = [key for key in _CACHE_PRICES if key in row]  # DESIGN 4.1 v1.587, its presence whatever its value
    if cache:
        raise ValueError(f"a self_hosted row takes no {', '.join(cache)}: its hour's throughputs already "
                         "hold whatever its serving cached")
    batch = [key for key in _BATCH_PRICES if key in row]  # DESIGN 4.1 v1.765, its presence whatever its value
    if batch:
        raise ValueError(f"a self_hosted row takes no {', '.join(batch)}: its hour costs the same whenever "
                         "a call is answered")
    missing = [key for key in _HOUR_KEYS if row.get(key) is None]
    if missing:
        raise ValueError(f"a self_hosted row needs {', '.join(missing)}")
    price_in, price_out = self_hosted_prices(*(row[key] for key in _HOUR_KEYS))
    return basis, price_in, price_out


def _load_family(row, rows_by_id) -> object:
    """A row's family: its own, or a fine-tune row's base row's when it leaves it out (DESIGN 4.1 v1.582), as
    stated, for ``Model`` to check (4.1 v1.1100)."""
    name = row.get("base_model")
    if row.get("family") is not None or name is None:
        # DESIGN 4.1 v1.1100: as the row states it, so Model refuses null, a number or a padded family (to v1.1099
        # read as its text, null the family 'None'); absent is still a KeyError
        return row["family"]
    if not isinstance(name, str) or not name:  # Model's message, with or without a family (review iter-429 nit 1)
        raise ValueError(f"base_model must be None or a non-empty string, got {_shown(name)}")
    base = rows_by_id.get(name)
    if base is None:
        raise ValueError(f"base_model {_shown(name)} is not a row of this file, so the row has no family")
    if base.get("family") is None:
        raise ValueError(f"the row of base_model {_shown(name)} states no family, so this row has none")
    return base["family"]  # DESIGN 4.1 v1.1100: as the base row states it, for Model to check


def _check_base(model: "Model", by_id: Mapping[str, "Model"]) -> None:
    """A fine-tune's base is a registry model, no variant, naming no base, of its family (DESIGN 4.1 v1.582)."""
    name = model.base_model
    if name == model.base_id:
        raise ValueError(f"model {_shown(model.id)} names itself as its base_model")
    base = by_id.get(name)
    if base is None:
        raise ValueError(f"base_model {_shown(name)} of {_shown(model.id)} is not a model of this registry")
    if base.variant is not None:
        raise ValueError(f"base_model {_shown(name)} of {_shown(model.id)} is a variant; name its base's row")
    if base.base_model is not None:
        raise ValueError(f"base_model {_shown(name)} of {_shown(model.id)} names a base_model itself; name the "
                         "model it was trained from")
    if model.family != base.family:
        raise ValueError(f"model {_shown(model.id)} has family {_shown(model.family)}, but a fine-tune has its "
                         f"base's family {_shown(base.family)}")


_VARIANT_AGREES = ("family", "pricing_basis", "deployment", "base_model")


def _check_variant(model: "Model", by_id: Mapping[str, "Model"]) -> None:
    """A variant whose base is a registry model has its family, basis, deployment and base (DESIGN 4.1 v1.583)."""
    base = by_id.get(model.base_id)
    if base is None:  # a variant routed alone, as v1.572 allows
        return
    differ = [f"{name} {_shown(getattr(model, name))} (its base's {_shown(getattr(base, name))})"
              for name in _VARIANT_AGREES if getattr(model, name) != getattr(base, name)]
    if differ:  # prices, tiers, window and aliases stay free: a provider option may change them
        raise ValueError(f"variant {_shown(model.id)} differs from its base model {_shown(base.id)} in "
                         f"{', '.join(differ)}; a variant has its base's family, pricing_basis, "
                         "deployment and base_model")
    limits = [f"{name} {_shown(getattr(model, name))} (its base's {_shown(getattr(base, name))})"
              for name in _RATE_LIMITS if getattr(model, name) != getattr(base, name)]
    if limits:  # DESIGN 4.1 v1.789: the library assumes its provider counts a variant's calls as its base model's
        raise ValueError(f"variant {_shown(model.id)} differs from its base model {_shown(base.id)} in "
                         f"{', '.join(limits)}; a variant has its base's rate limits")


def _load_variants(value) -> Tuple[Variant, ...]:
    """The ``variants`` of a models.json row, in its order: absent or null is none (DESIGN 4.1)."""
    if value is None:
        return ()
    if not isinstance(value, dict):
        raise ValueError(f"variants must be an object of variant objects, got {_shown(value)}")
    variants = []
    for name, settings in value.items():
        if not isinstance(settings, dict):
            raise ValueError(f"variant {_shown(name)} must be an object, got {_shown(settings)}")
        unknown = sorted(set(settings) - set(_VARIANT_KEYS))
        if unknown:
            raise ValueError(f"variant {_shown(name)} has keys {unknown}; a variant takes only "
                             f"{', '.join(_VARIANT_KEYS)}")
        variants.append(Variant(name, **{key: setting for key, setting in settings.items()
                                         if setting is not None}))  # null is absent, as on a row
    return tuple(variants)


class Registry:
    """An ordered, ID-unique collection of models."""

    def __init__(self, models: Iterable[Model]):
        ordered = tuple(models)
        by_id: Dict[str, Model] = {}
        for model in ordered:
            if model.id in by_id:
                raise ValueError(f"duplicate model id: {_shown(model.id)}")
            by_id[model.id] = model
        for model in ordered:  # DESIGN 4.1 v1.582, after the duplicate check
            if model.base_model is not None:
                _check_base(model, by_id)
        for model in ordered:  # DESIGN 4.1 v1.583, after the base checks
            if model.variant is not None:
                _check_variant(model, by_id)
        self._models = ordered
        self._by_id = by_id

    @classmethod
    def load(cls, path: PathLike) -> "Registry":
        """Load a registry from a models.json file.

        Extra keys of a row are ignored, but for an hourly key on a list row (DESIGN 4.1 v1.581) and a key close
        to one it reads (4.1 v1.985).
        A fine-tune row may leave out its family, taking its base row's (4.1 v1.582).
        """
        raw = _json_value(path)
        if not isinstance(raw, dict) or not isinstance(raw.get("models"), list):
            raise ValueError(f"{path}: expected an object with a 'models' list")
        file_day = _file_day(raw.get("as_of"))  # DESIGN 4.1 v1.716: never an error
        rows_by_id = {}
        for row in raw["models"]:  # a fine-tune row's base may come after it (DESIGN 4.1 v1.582)
            if isinstance(row, dict) and "id" in row:
                rows_by_id.setdefault(str(row["id"]), row)
        models = []
        for row in raw["models"]:
            try:
                if not isinstance(row, dict):  # review iter-428 must-fix 1: before any row.get
                    raise TypeError(f"a model row must be an object, got {type(row).__name__}")
                _check_keys(row)  # DESIGN 4.1 v1.985: before any other check of the row
                basis, price_in, price_out = _load_prices(row)
                base = Model(
                    id=row["id"],  # DESIGN 4.1 v1.1193: as given, so 5 and null raise, not their str
                    family=_load_family(row, rows_by_id),
                    price_in=price_in,
                    price_out=price_out,
                    context_window=row["context_window"],  # DESIGN 4.1 v1.976: as is, so 2.5 and "1000" raise
                    aliases=dict(row.get("aliases") or {}),
                    price_valid_until=row.get("price_valid_until"),
                    price_tiers=_load_tiers(row.get("price_tiers")),
                    pricing_basis=basis,
                    deployment=row.get("deployment"),
                    base_model=row.get("base_model"),
                    scope_tasks=_load_scope(row.get("scope_tasks")),
                    price_cached_in=row.get("price_cached_in"),  # DESIGN 4.1 v1.587: as is, so "0.3" raises
                    price_cache_write=row.get("price_cache_write"),
                    regions=_load_regions(row.get("regions")),  # DESIGN 4.1 v1.622
                    zero_data_retention=row.get("zero_data_retention"),
                    cache_ttl_s=row.get("cache_ttl_s"),  # DESIGN 4.1 v1.697: as is, so "300" raises
                    # DESIGN 4.1 v1.716: a present key as is (null is no date), an absent one the file's day
                    price_as_of=row["price_as_of"] if "price_as_of" in row else file_day,
                    batch_price_in=row.get("batch_price_in"),  # DESIGN 4.1 v1.765: as is, so "0.5" raises
                    batch_price_out=row.get("batch_price_out"),
                    rpm_limit=row.get("rpm_limit"),  # DESIGN 4.1 v1.789: as is, so "100" raises
                    tpm_limit=row.get("tpm_limit"),
                    max_input_tokens=row.get("max_input_tokens"),  # DESIGN 4.1 v1.805: as is, so "922000" raises
                    batch_price_cached_in=row.get("batch_price_cached_in"),  # DESIGN 4.1 v1.806: as is, so "0.1" raises
                    batch_price_cache_write=row.get("batch_price_cache_write"),
                )
                _check_price_ceiling(base)  # DESIGN 4.1 v1.1202: once built, so each price's form check comes first
                if "@" in base.id:
                    raise ValueError("a row id must not hold '@', which joins a model and "
                                     "its variant (DESIGN 4.1 v1.572)")
                models.append(base)
                models.extend(replace(base, id=f"{base.id}@{variant.name}",
                                      aliases=dict(base.aliases), variant=variant)
                              for variant in _load_variants(row.get("variants")))
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{path}: invalid model row {_shown(row)}: {exc}") from exc
        try:
            return cls(models)
        except ValueError as exc:  # DESIGN 4.1 v1.582: a registry check names the file too
            raise ValueError(f"{path}: {exc}") from exc

    @property
    def models(self) -> Tuple[Model, ...]:
        """All models in insertion (file) order."""
        return self._models

    def expired_prices(self, today: date) -> Tuple[Model, ...]:
        """The models whose stated price end date is before ``today``, in file order."""
        return tuple(model for model in self._models if model.price_expired(today))

    def stale_prices(self, today: date, max_age_days: int) -> Tuple[Model, ...]:
        """The dated models whose price was read more than ``max_age_days`` before ``today``,
        in file order (DESIGN 4.1 v1.716)."""
        if not isinstance(max_age_days, int) or isinstance(max_age_days, bool):
            raise TypeError(f"max_age_days must be an int, got {type(max_age_days).__name__}")
        if max_age_days < 0:
            raise ValueError(f"max_age_days must be at least 0, got {_shown(max_age_days)}")
        today = _as_day(today)
        return tuple(model for model in self._models
                     if model.price_as_of is not None and model.price_age_days(today) > max_age_days)

    def get(self, model_id: str) -> Model:
        """Return the model with this ID; raise ``KeyError`` if unknown, the ID shown by ``_shown`` (DESIGN 4.2 v1.1180)."""
        try:
            return self._by_id[model_id]
        except KeyError:
            raise KeyError(f"unknown model: {_shown(model_id)}") from None

    def __contains__(self, model_id: object) -> bool:
        return model_id in self._by_id

    def __len__(self) -> int:
        return len(self._models)
