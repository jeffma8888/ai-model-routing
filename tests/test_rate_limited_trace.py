"""DESIGN 4.6 and 7 v1.793 (row T86, review iter-685 should-fix 4 and nit 5): a call a rate limiter refuses whole.

From v1.792 a call whose every route entry the limiter refuses writes no record and raises a `RateLimited` that named
only the last entry. From v1.793 the `RateLimited` that `.call` raises when its last entry tried is refused carries
`.throttle_moves`, a tuple of copies of every entry the limiter refused in the call, in order, and one that `reserve`
raises has `.attempts` `()`, `.decision` None and `.throttle_moves` `()`, as `BudgetExceeded` has the first two. No
record changes. Committed ahead of the code (v1.793 red commit): every test below but the last fails on v1.792 with an
`AttributeError` or an assertion.
"""

from pathlib import Path

import pytest

from model_routing import (Completion, Executor, FakeProvider, Model, ProviderError, RateLimited, RateLimiter, Registry,
                           Router, Stats, Task)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MESSAGES = [{"role": "user", "content": "x"}]
SIZE = 1000  # every call below passes prompt_tokens=SIZE, so with the default 200 output tokens its bound is 1,200

# fiction prices, USD per 1M tokens: all three clear the bar, so the route is f/a, then f/b, then f/c, cheapest first
A = Model("f/a", "fa", 1.0, 5.0, 100_000)
B = Model("f/b", "fb", 3.0, 15.0, 100_000)
C = Model("f/c", "fc", 5.0, 25.0, 100_000)


class Log:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


def _router():
    stats = Stats()
    tasks = {"o": Task("o", 0.8), "b": Task("b", 0.8, batchable=True)}
    for name in tasks:
        stats.add(name, "f/a", 95, 100)
        stats.add(name, "f/b", 97, 100)
        stats.add(name, "f/c", 98, 100)
    return Router(Registry([A, B, C]), tasks, stats)


def _ok(messages):
    return Completion("ok", 1000, 200)


def _fail(messages):
    raise ProviderError("down")


def _executor(limiter, script=None):
    log, ids = Log(), iter(f"c{i}" for i in range(100))
    provider = FakeProvider(script or {"f/a": _ok, "f/b": _ok, "f/c": _ok})
    executor = Executor(_router(), provider, monitor=log, clock=lambda: 0.0, now=lambda: "2026-12-04T00:00:00Z",
                        id_factory=lambda: next(ids), random=lambda: 0.0, rate_limiter=limiter)
    return executor, provider, log


def _limiter(limits, batch_share=0.5):
    return RateLimiter(limits, batch_share=batch_share, clock=lambda: 0.0)


def _move(model, limit="rpm_limit", batch=False):
    return {"entry": model, "model": model, "limit": limit, "batch": batch}


# --- 4.6 v1.793: the defaults on a RateLimited that reserve raises --------------------------------------------------

def test_a_rate_limited_that_reserve_raises_has_no_attempts_no_decision_and_no_throttle_moves():
    limiter = _limiter({"f/a": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    with pytest.raises(RateLimited) as caught:
        limiter.reserve("f/a", 0)
    refused = caught.value
    assert (refused.attempts, refused.decision, refused.throttle_moves) == ((), None, ())
    assert isinstance(refused.attempts, tuple) and isinstance(refused.throttle_moves, tuple)
    built = RateLimited("f/a", "tpm_limit", True, 7, 2.5)
    assert (built.attempts, built.decision, built.throttle_moves) == ((), None, ())
    # the message and the v1.786 attributes keep their bytes
    assert str(built) == "'f/a' would pass the batch share of its tpm_limit: 7 used of 2.5 in the window"
    assert (built.model, built.limit, built.batch, built.used, built.allowed) == ("f/a", "tpm_limit", True, 7, 2.5)


def test_the_rate_limited_docstring_names_the_three_attributes():
    doc = RateLimited.__doc__
    for name in ("``attempts``", "``decision``", "``throttle_moves``"):
        assert doc.count(name) == 1, name
    assert "7 v1.793" in doc


# --- 7 v1.793: the raised RateLimited names every refused entry -----------------------------------------------------

def test_a_call_whose_every_entry_is_refused_names_each_refused_entry_in_order():
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/b": {"rpm_limit": 1}, "f/c": {"tpm_limit": 10 ** 6}},
                       batch_share=0)
    executor, provider, log = _executor(limiter)
    with pytest.raises(RateLimited) as caught:
        executor.call("b", MESSAGES, prompt_tokens=SIZE)
    refused = caught.value
    assert (refused.model, refused.limit, refused.batch) == ("f/c", "tpm_limit", True)  # the raised one is the last
    assert refused.throttle_moves == (_move("f/a", batch=True), _move("f/b", batch=True),
                                      _move("f/c", "tpm_limit", batch=True))
    assert refused.attempts == () and (refused.decision.primary, refused.decision.fallbacks) == ("f/a", ("f/b", "f/c"))
    assert provider.calls == [] and log.records == []  # still no record: the exception is the trace


def test_a_refusal_after_an_error_names_the_refusals_before_the_error_and_its_own():
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/c": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    limiter.reserve("f/c", 0)
    executor, provider, log = _executor(limiter, {"f/a": _ok, "f/b": _fail, "f/c": _ok})
    with pytest.raises(RateLimited) as caught:
        executor.call("o", MESSAGES, prompt_tokens=SIZE)
    refused = caught.value
    assert refused.model == "f/c" and [(a.model, a.outcome) for a in refused.attempts] == [("f/b", "error")]
    assert refused.throttle_moves == (_move("f/a"), _move("f/c"))
    [record] = log.records  # f/b's error record names the refusal before it, as v1.792 wrote it
    assert (record["model"], record["outcome"], record["final"]) == ("f/b", "error", False)
    assert record["throttled"] is True and record["throttle_moves"] == [_move("f/a")]
    assert [model for model, _ in provider.calls] == ["f/b"]


def test_the_moves_on_the_exception_are_copies():
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/c": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    limiter.reserve("f/c", 0)
    executor, _, log = _executor(limiter, {"f/a": _ok, "f/b": _fail, "f/c": _ok})
    with pytest.raises(RateLimited) as caught:
        executor.call("o", MESSAGES, prompt_tokens=SIZE)
    moves = caught.value.throttle_moves
    assert all(type(move) is dict for move in moves)
    assert moves[0] is not log.records[0]["throttle_moves"][0]
    moves[0]["entry"] = "changed"
    assert log.records[0]["throttle_moves"] == [_move("f/a")]


def test_the_executor_and_call_docstrings_name_the_rate_limited_a_call_raises():
    for doc in (Executor.__doc__, Executor.call.__doc__):
        assert doc.count(":class:`RateLimited`") == 1
        assert doc.count("``.throttle_moves``") == 1
        assert "v1.793" in doc


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

def test_design_changelog_and_status_state_v1_793():
    # from v1.794 (row BUDGET2c2a) its sub-bullet is second to last in 7, before v1.794's, its Status clause second;
    # from v1.795 (row BUDGET2c2b) third from last, before v1.794's and v1.795's, its Status clause third; from v1.797
    # (row BUDGET2c3a) fourth from last, before v1.797's too, its Status clause last on the line; from v1.798 (row
    # BUDGET2c3b) fifth from last, before v1.798's too, its Status clause off the line, its CHANGELOG line staying;
    # from v1.799 (row BUDGET2c3c) sixth from last, before v1.799's too; from v1.800 (row T89) seventh, before
    # v1.800's too
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    lines = seven.rstrip("\n").split("\n")
    last = lines[-7]
    assert last.startswith("  - v1.793 a call refused whole (row T86, review iter-685 should-fix 4 and nit 5): ")
    assert lines[-8].startswith("  - Tests (tests/test_executor_rate_limits.py): ")  # v1.792's sub-bullets end before it
    assert lines[-6].startswith("  - v1.794 a cascade under a rate limiter (row BUDGET2c2a, ")
    assert lines[-5].startswith("  - v1.795 procedures under a rate limiter (row BUDGET2c2b, ")
    assert lines[-4].startswith("  - v1.797 a hand-off under a rate limiter (row BUDGET2c3a, ")
    assert lines[-3].startswith("  - v1.798 workflow steps under a rate limiter (row BUDGET2c3b, ")
    assert lines[-2].startswith("  - v1.799 pairs under a rate limiter (row BUDGET2c3c, ")
    assert lines[-1].startswith("  - v1.800 a pair route under a limiter and a budget (row T89, ")
    for said in ("also carries `.throttle_moves`, a tuple of `{\"entry\", \"model\", \"limit\", \"batch\"}` dicts, one "
                 "per entry the limiter refused in the call, in order, the raised refusal's own last",
                 "Each dict is a copy, so changing one changes no record's `throttle_moves` (8.1 v1.792).",
                 "A `RateLimited` that `reserve` raises has `.attempts`, `()`, `.decision`, None, and "
                 "`.throttle_moves`, `()`, as `BudgetExceeded` has `.attempts` and `.decision` (v1.596)",
                 "No throttle record, a third record kind (8.1), is added",
                 "Without a limiter every decision, record, budget record and exception keeps its v1.792 bytes",
                 "Tests (tests/test_rate_limited_trace.py)"):
        assert last.count(said) == 1, said
    [limits] = [x for x in lines if x.startswith("  - Stated limits: a reservation the ledger then refuses ")]
    assert limits.count("named only on the later records and, from v1.793 (below), on the raised `RateLimited`") == 1
    assert limits.endswith("which the caller that catches the `RateLimited` may record (restated at v1.793, row T86, "
                           "review iter-685 should-fix 4).")
    assert "names only the last" not in design
    assert design.count("From 7 v1.793 it also has `.attempts`, `()`, `.decision`, None, and `.throttle_moves`, `()`, "
                        "which `.call` sets on the one it raises (row T86).") == 1  # 4.6's class RateLimited bullet
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.803, 2026-12-04 (v1.803, ")
    assert status.count("(row BUDGET2c2a); v1.793, spec, code and tests: the `RateLimited` that `.call` raises when the "
                        "limiter refuses its last entry tried carries `.throttle_moves`, ") == 0  # left at v1.798
    # v1.792's clause left the line at v1.797 (row BUDGET2c3a), v1.793's at v1.798 (row BUDGET2c3b), v1.794's at
    # v1.799 (row BUDGET2c3c), v1.795's at v1.800 (row T89) and v1.796's at v1.801 (row DOC65), so v1.797's ends it
    # (review iter-692 nit 1)
    assert "v1.792, spec, code and tests: " not in status and status.isascii()
    assert status.endswith("(row BUDGET2c3c); earlier versions are in CHANGELOG.md)")
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-11].startswith("- v1.793 (2026-12-04): spec, code and tests (4.6, 7, row T86). The `RateLimited` "
                                    "that `.call` raises when the limiter refuses its last entry tried carries "
                                    "`.throttle_moves`, ")
    assert changelog[-11].endswith(" No route, decision, record, README transcript or evidence file changes.")
    assert len(changelog[-11].encode("utf-8")) <= 600 and changelog[-11].isascii()
    assert changelog[-12].startswith("- v1.792 (2026-12-04): ")
