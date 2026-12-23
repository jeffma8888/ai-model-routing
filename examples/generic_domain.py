"""Route a non-LLM job with the same machinery: OCR engines for scanned invoices.

Nothing in the router knows about language models. A "model" is a priced route, a "task" is a name, a bar
and the counts you measured, and a provider is any object with ``complete(model_id, messages, timeout_s)``.
Here the routes are three OCR engines. Prices are per 1M "tokens", which we define as one scanned page
(1 input unit per page in, 1 output unit per page out), so price_in is USD per 1M pages.

Run offline:  python examples/generic_domain.py
"""
from model_routing import Completion, Executor, FakeProvider, Model, Registry, Router, Stats, Task


def build_router() -> Router:
    registry = Registry([
        Model(id="ocr/fast", family="fast-co", price_in=1.0, price_out=0.0, context_window=100),
        Model(id="ocr/standard", family="std-co", price_in=3.0, price_out=0.0, context_window=100),
        Model(id="ocr/premium", family="prem-co", price_in=12.0, price_out=0.0, context_window=100),
    ])
    task = Task(name="invoice_ocr", bar=0.9, min_samples=50,
                expected_input_tokens=1, expected_output_tokens=1)
    stats = Stats()
    # Measured field-level accuracy on your own labeled scans: (successes, trials).
    stats.add("invoice_ocr", "ocr/fast", 40, 100)      # below the bar
    stats.add("invoice_ocr", "ocr/standard", 96, 100)  # clears it
    stats.add("invoice_ocr", "ocr/premium", 99, 100)   # clears it, costs most
    return Router(registry, {"invoice_ocr": task}, stats)


def run() -> dict:
    router = build_router()
    provider = FakeProvider({m: (lambda msgs, m=m: Completion(f"text from {m}", 1, 1))
                             for m in ("ocr/fast", "ocr/standard", "ocr/premium")})
    executor = Executor(router, provider)
    chosen = {}
    for flavor in ("cost_effective", "cost_blind"):
        result = executor.call("invoice_ocr", messages=[{"role": "user", "content": "page-001.png"}],
                               flavor=flavor)
        chosen[flavor] = result.model
    return chosen


if __name__ == "__main__":
    for flavor, model in run().items():
        print(f"{flavor}: {model}")
