# Using the router for a domain that is not language models

The routing rules never read a prompt. They read four things, none of them about language:

| Concept | In any domain it is | You supply |
|---|---|---|
| `Model` | a priced route: an engine, vendor, worker or service | `id`, `family`, `price_in`, `price_out`, `context_window` |
| `Task` | a repeated job with an acceptance check | `name`, `bar`, `min_samples`, expected sizes |
| `Stats` | how often each route passed that check on your labeled items | `stats.add(task, model_id, successes, trials)` |
| `Provider` | the code that actually calls the route | `complete(model_id, messages, timeout_s) -> Completion` |

## Choose your billing unit

Prices are USD per 1M "tokens". A token is whatever unit you bill in: a page, a lookup, a record, a CPU-second.
Set `Completion.input_tokens` and `output_tokens` in that unit and set the model prices to match. Use one unit per registry.
`context_window` is the largest request one route accepts in that unit.

## The two flavors

- `cost_effective`: among routes whose Wilson lower bound clears the task's `bar`, pick the cheapest expected cost.
- `cost_blind`: among the same routes, pick the highest measured quality. Price is shown in logs, never used to rank.

Everything else (bar, sample minimum, fallbacks, validation, monitoring) is shared, so switching flavors is one argument.

## Steps

1. Define the acceptance check as code that returns true or false for one output, and measure it on labeled items per route.
2. Record the counts with `Stats.add`, or run `model-routing calibrate` on a results file.
3. Write a provider class. Raise `ProviderError` for failures a fallback should handle (timeout, 5xx, not found).
   Any other exception is treated as a bug and propagates.
4. Pass the same check at run time as `validate=` so a route that passes on average but fails this call falls back.
5. Call `Executor.call(task, messages=..., flavor=...)`. Read `result.attempts` for the full trail.

## Worked examples (offline, runnable)

- `examples/generic_domain.py`: three OCR engines, both flavors.
- `examples/generic_delegation.py`: inline or hand-off for a worker pool, both flavors.
- `examples/custom_provider.py`: a non-chat provider adapter with `validate` and fallback.

Each has a test that runs it, so the examples cannot drift from the API.
