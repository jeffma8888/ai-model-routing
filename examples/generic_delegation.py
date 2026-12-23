"""Decide inline or hand-off for a non-LLM job: a human-or-robot "worker" pool for data cleanup.

A parent worker (``ops/senior``, expensive) holds a large context. Cleaning one batch can be done by the
parent inline, or handed to a cheaper worker (``ops/junior``) that measured well on the task. The decision
uses the same list-price arithmetic in both flavors: ``cost_effective`` takes the cheaper path,
``cost_blind`` takes the path with the higher measured quality and ignores price.
Units are generic: a "token" is one record of context, brief or result.

Run offline:  python examples/generic_delegation.py
"""
from model_routing import Model, Registry, Router, Stats, Task


def build_router() -> Router:
    registry = Registry([
        Model(id="ops/senior", family="senior-co", price_in=40.0, price_out=80.0, context_window=200_000),
        Model(id="ops/junior", family="junior-co", price_in=2.0, price_out=4.0, context_window=200_000),
    ])
    task = Task(name="batch_cleanup", bar=0.8, min_samples=50,
                expected_input_tokens=2_000, expected_output_tokens=500)
    stats = Stats()
    stats.add("batch_cleanup", "ops/senior", 98, 100)
    stats.add("batch_cleanup", "ops/junior", 90, 100)  # clears the bar, lower quality
    return Router(registry, {"batch_cleanup": task}, stats)


def run() -> dict:
    router = build_router()
    out = {}
    for flavor in ("cost_effective", "cost_blind"):
        decision = router.decide_delegation(
            "batch_cleanup", "ops/senior", flavor,
            context_tokens=60_000, brief_tokens=400, result_tokens=60)
        out[flavor] = (decision.mode, decision.route.primary if decision.route else None)
    return out


if __name__ == "__main__":
    for flavor, (mode, model) in run().items():
        print(f"{flavor}: {mode} -> {model}")
