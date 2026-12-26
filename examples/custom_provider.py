"""Write a provider adapter for a non-chat service: geocoding vendors behind one routed call.

A provider is any object with ``complete(model_id, messages, timeout_s) -> Completion``. The adapter maps the
routed call onto a vendor API (here two fake in-process vendors) and bills in whatever unit you choose; below,
one "token" is one lookup. The caller's ``validate`` is the acceptance check at run time: when the cheap vendor
returns an answer that fails it, the executor falls back to the next route and logs both attempts.

Run offline:  python examples/custom_provider.py
"""
import json

from model_routing import Completion, Executor, Model, ProviderError, Registry, Router, Stats, Task, json_validator

_CITIES = {"1 main st": {"lat": 40.7, "lon": -74.0}}


class GeocoderProvider:
    """Adapts per-vendor lookups to the provider protocol. Replace the bodies with real HTTP calls."""

    def complete(self, model_id, messages, timeout_s):
        address = messages[-1]["content"].strip().lower()
        if model_id == "geo/cheap":
            return Completion(json.dumps({"note": "approximate match"}), 1, 1)  # fails the validator below
        if model_id == "geo/precise":
            if address not in _CITIES:
                raise ProviderError("address not found", status=404)
            return Completion(json.dumps(_CITIES[address]), 1, 1)
        raise ProviderError(f"unknown route {model_id!r}")


def build_executor() -> Executor:
    registry = Registry([
        Model(id="geo/cheap", family="cheap-co", price_in=1.0, price_out=0.0, context_window=10),
        Model(id="geo/precise", family="precise-co", price_in=5.0, price_out=0.0, context_window=10),
    ])
    task = Task(name="geocode", bar=0.8, min_samples=50, max_fallbacks=1,
                expected_input_tokens=1, expected_output_tokens=1)
    stats = Stats()
    stats.add("geocode", "geo/cheap", 95, 100)     # its Wilson lower bound clears the bar, so it is tried first
    stats.add("geocode", "geo/precise", 99, 100)
    return Executor(Router(registry, {"geocode": task}, stats), GeocoderProvider())


def run() -> dict:
    executor = build_executor()
    result = executor.call("geocode", messages=[{"role": "user", "content": "1 Main St"}],
                           flavor="cost_effective", validate=json_validator("lat", "lon"))
    return {"model": result.model, "attempts": [a.model for a in result.attempts], "answer": json.loads(result.text)}


if __name__ == "__main__":
    print(run())
