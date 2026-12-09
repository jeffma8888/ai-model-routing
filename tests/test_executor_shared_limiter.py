"""DESIGN 4.6 and 7 v1.873 (row BUDGET7, part BUDGET7a): the executor takes any limiter that keeps the contract.

A `RateLimiter` counts inside one process. From v1.873 `Executor(..., rate_limiter=...)` takes None or any object,
not a class, whose `reserve`, `reserve_all` and `close` are callable, the three methods the executor calls with the
arguments DESIGN 4.6 v1.873 states, so a limiter of the caller's own over a store several processes share can hold
them to one limit. Committed ahead of the code (v1.873 red commit): on v1.872 the executor refuses every limiter that
is not a `RateLimiter`, so every test below that builds one with another limiter fails.
"""

import inspect
import itertools
import json
import os
import sqlite3
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, BudgetLedger, Executor, FakeProvider, Monitor, RateLimited, RateLimiter
from test_call_pair import FIRST, MESSAGES as PAIR_MESSAGES, TS, harness
from test_executor_rate_limit_close import MESSAGES, Clock, Flaky, _busy, _ok, _router
from test_select_pair import LEAVES, ROOTS, router as pair_router

ROOT = Path(__file__).resolve().parents[1]
TESTS = Path(__file__).resolve().parent
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MESSAGE = ("rate_limiter must be None, a RateLimiter or an object with callable reserve, reserve_all and close, "
           "got {}")


class Handing:
    """A limiter of the caller's own that hands each call to a ``RateLimiter`` and lists it. Its class holds these
    three methods and ``__slots__`` alone, so a read of any other attribute raises ``AttributeError``, and ``batch``
    is keyword-only, as 4.6 v1.873 says the executor passes it."""

    __slots__ = ("inner", "calls")

    def __init__(self, inner, calls):
        self.inner, self.calls = inner, calls

    def reserve(self, model, tokens, *, batch=False):
        self.calls.append(("reserve", model, tokens, batch))
        return self.inner.reserve(model, tokens, batch=batch)

    def reserve_all(self, reservations, *, batch=False):
        self.calls.append(("reserve_all", reservations, batch))
        return self.inner.reserve_all(reservations, batch=batch)

    def close(self, model, seconds):
        self.calls.append(("close", model, seconds))
        return self.inner.close(model, seconds)


def _noop(*args, **kwargs):
    return None


def _executor(limiter, script, router=None):
    ids = iter(f"c{i}" for i in range(100))
    monitor = Monitor()
    executor = Executor(router or _router(), FakeProvider(script), monitor=monitor, clock=lambda: 0.0,
                        now=lambda: "2026-12-09T00:00:00Z", id_factory=lambda: next(ids), random=lambda: 0.0,
                        rate_limiter=limiter)
    return executor, monitor


def _outcome(run):
    """What one call gave: its result's fields, or its exception's type, text and the fields a call sets on it."""
    try:
        result = run()
    except RateLimited as exc:
        return ("RateLimited", str(exc), exc.model, exc.limit, exc.batch, exc.used, exc.allowed, exc.until,
                exc.attempts, exc.throttle_moves, exc.call_id)
    except Exception as exc:  # AllModelsFailed after a 429
        return (type(exc).__name__, str(exc))
    return ("ok", result.call_id, result.text, result.model, result.attempts)


def _calls_run(limiter):
    """Three `.call` calls on f/a (1 request) and f/b (3): f/a answers; f/a refused, f/b answers 429 naming 30 s and
    closes; f/a refused and f/b closed, so the call is refused whole."""
    executor, monitor = _executor(limiter, {"f/a": _ok, "f/b": Flaky(30.0)})
    outcomes = [_outcome(lambda: executor.call("o", MESSAGES, prompt_tokens=10)) for _ in range(3)]
    return outcomes, monitor.records


def _pairs_run(limiter):
    """Three `.call_pair` calls whose first pair has an outage, each model at 3 requests, so the third call's first
    two pairs are refused and it lands on the third."""
    ticks, ids = itertools.count(), itertools.count()
    monitor = Monitor()
    executor = Executor(pair_router(), FakeProvider({}), monitor=monitor, clock=lambda: float(next(ticks)),
                        now=lambda: TS, id_factory=lambda: f"call-{next(ids)}", rate_limiter=limiter)
    outcomes = [_outcome(lambda: executor.call_pair("t", ROOTS, LEAVES, PAIR_MESSAGES,
                                                    harness([], {FIRST: "outage"}))) for _ in range(3)]
    return outcomes, monitor.records


def _counts(limiter, models):
    out = {}
    for model in models:
        try:
            out[model] = limiter.counts(model)
        except ValueError as exc:  # 4.6 v1.786: a model it holds no limit for
            out[model] = str(exc)
    return out


# --- 7 v1.873: what the executor takes ---------------------------------------------------------------------------------

def test_an_object_with_the_three_methods_is_taken_and_kept_as_it_is():
    loose = types.SimpleNamespace(reserve=_noop, reserve_all=_noop, close=_noop)
    for limiter in (Handing(RateLimiter({}), []), loose, RateLimiter({})):
        assert Executor(_router(), FakeProvider({}), rate_limiter=limiter).rate_limiter is limiter


def _without(name):
    return types.SimpleNamespace(**{method: _noop for method in ("reserve", "reserve_all", "close")
                                    if method != name})


@pytest.mark.parametrize("bad, name", [
    (_without("reserve"), "SimpleNamespace"),
    (_without("reserve_all"), "SimpleNamespace"),
    (_without("close"), "SimpleNamespace"),
    (types.SimpleNamespace(reserve=_noop, reserve_all=_noop, close=1), "SimpleNamespace"),
    (types.SimpleNamespace(reserve=None, reserve_all=_noop, close=_noop), "SimpleNamespace"),
    (Handing, "type"),
    (RateLimiter, "type"),
    (BudgetLedger(), "BudgetLedger"),
    ({}, "dict"),
    ("x", "str"),
], ids=["no-reserve", "no-reserve-all", "no-close", "close-not-callable", "reserve-none", "a-class",
        "the-ratelimiter-class", "a-ledger", "dict", "str"])
def test_anything_else_is_refused_at_construction_in_the_v1_792_form(bad, name):
    assert callable(BudgetLedger().reserve)  # a ledger's reserve is callable, its other two are missing
    with pytest.raises(ValueError) as caught:
        Executor(_router(), FakeProvider({}), rate_limiter=bad)
    assert str(caught.value) == MESSAGE.format(name)


# --- 7 v1.873: a limiter that hands each call on gives what the RateLimiter gives -------------------------------------

def test_calls_under_a_handing_limiter_give_the_results_records_and_exceptions_of_its_rate_limiter():
    limits = {"f/a": {"rpm_limit": 1}, "f/b": {"rpm_limit": 3}}
    plain = RateLimiter(limits, clock=Clock())
    inner, calls = RateLimiter(limits, clock=Clock()), []
    want, got = _calls_run(plain), _calls_run(Handing(inner, calls))
    assert json.dumps(got[1]) == json.dumps(want[1])
    # f/a's answer, f/b's 429 and the throttle record of the call refused whole (8.1 v1.814)
    assert [(r.get("model"), r.get("throttle_event")) for r in want[1]] == [("f/a", None), ("f/b", None),
                                                                            (None, "refused")]
    assert got[0] == want[0]
    assert [o[0] for o in want[0]] == ["ok", "AllModelsFailed", "RateLimited"]
    assert want[0][2][3] == "closed" and want[0][2][7] == 30.0  # f/b's close, from its 429
    assert _counts(inner, limits) == _counts(plain, limits)
    # a call's prompt tokens, 10, plus the task's expected output, 200; batch by keyword, False for task o
    assert calls == [("reserve", "f/a", 210, False), ("reserve", "f/a", 210, False), ("reserve", "f/b", 210, False),
                     ("close", "f/b", 30.0), ("reserve", "f/a", 210, False), ("reserve", "f/b", 210, False)]


def test_pair_calls_under_a_handing_limiter_give_what_its_rate_limiter_gives_through_reserve_all():
    limits = {model: {"rpm_limit": 3} for model in ROOTS + LEAVES}
    plain = RateLimiter(limits, clock=Clock())
    inner, calls = RateLimiter(limits, clock=Clock()), []
    want, got = _pairs_run(plain), _pairs_run(Handing(inner, calls))
    assert got == want
    assert [o[3] for o in want[0]] == ["r/strong+l/mid", "r/good+l/dear", "r/good+l/dear"]
    assert _counts(inner, limits) == _counts(plain, limits)
    side = 1000 + 200  # each side at the task's expected sizes, as tests/test_pair_reserve_all.py reads them
    first, second, third = ((("r/strong", side), ("l/cheap", side)), (("r/strong", side), ("l/mid", side)),
                            (("r/good", side), ("l/dear", side)))
    assert calls == [("reserve_all", r, False) for r in (first, second, first, second, third, first, second, third)]
    assert all(type(r) is tuple and all(type(p) is tuple for p in r) for _, r, _ in calls)


# --- 4.6 v1.873: a limit shared across processes through a store -----------------------------------------------------

class SqliteLimiter:
    """A limiter of the test's own over a SQLite file that several processes may open. Each model may take
    ``limit`` requests over the file's life, counted in one table under SQLite's write lock, held from the check to
    the count, so every executor whose limiter opens the file counts against one limit; ``batch`` is accepted and
    not counted apart. A close is a row naming the wall-clock time it ends. It keeps 4.6 v1.873's contract: a
    refusal raises ``RateLimited`` and counts nothing, an admission returns None."""

    def __init__(self, path, limit):
        self.path, self.limit = str(path), limit
        db = sqlite3.connect(self.path, timeout=30)
        try:
            with db:
                db.execute("CREATE TABLE IF NOT EXISTS hits (model TEXT NOT NULL, tokens INTEGER NOT NULL)")
                db.execute("CREATE TABLE IF NOT EXISTS closes (model TEXT PRIMARY KEY, until REAL NOT NULL)")
        finally:
            db.close()

    def _admit(self, pairs):
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")
            try:
                now, added = time.time(), {}
                for model, _ in pairs:
                    row = db.execute("SELECT until FROM closes WHERE model = ?", (model,)).fetchone()
                    if row is not None and now < row[0]:
                        raise RateLimited(model, "closed", False, None, None, until=row[0])
                    used = db.execute("SELECT COUNT(*) FROM hits WHERE model = ?", (model,)).fetchone()[0]
                    used += added.get(model, 0)
                    if used + 1 > self.limit:
                        raise RateLimited(model, "rpm_limit", False, used, float(self.limit))
                    added[model] = added.get(model, 0) + 1
                db.executemany("INSERT INTO hits VALUES (?, ?)", pairs)
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise
        finally:
            db.close()

    def reserve(self, model, tokens, *, batch=False):
        return self._admit([(model, tokens)])

    def reserve_all(self, reservations, *, batch=False):
        return self._admit([tuple(pair) for pair in reservations])

    def close(self, model, seconds):
        until = time.time() + (60.0 if seconds is None else seconds)
        db = sqlite3.connect(self.path, timeout=30)
        try:
            with db:
                db.execute("INSERT INTO closes VALUES (?, ?) ON CONFLICT(model) DO UPDATE SET until = "
                           "max(until, excluded.until)", (model, until))
        finally:
            db.close()
        return until

    def requests(self, model):
        db = sqlite3.connect(self.path, timeout=30)
        try:
            return db.execute("SELECT COUNT(*) FROM hits WHERE model = ?", (model,)).fetchone()[0]
        finally:
            db.close()


def shared_executor(path, script):
    """An executor whose limiter is a ``SqliteLimiter`` on ``path`` at 2 requests a model; f/a routes first."""
    limiter = SqliteLimiter(path, 2)
    executor, monitor = _executor(limiter, script)
    return executor, limiter, monitor


def test_two_executors_sharing_only_a_store_meet_one_limit_and_one_close(tmp_path):
    path = tmp_path / "limits.sqlite"
    first, first_limiter, _ = shared_executor(path, {"f/a": _ok, "f/b": _busy(600.0)})
    second, second_limiter, _ = shared_executor(path, {"f/a": _ok, "f/b": _ok})
    assert first_limiter is not second_limiter
    assert [first.call("o", MESSAGES, prompt_tokens=10).model for _ in range(2)] == ["f/a", "f/a"]
    result = second.call("o", MESSAGES, prompt_tokens=10)  # f/a's two requests are the first executor's
    assert result.model == "f/b"
    assert [(a.model, a.outcome) for a in result.attempts] == [("f/b", "ok")]
    assert [m for m, _ in second.provider.calls] == ["f/b"]
    assert second_limiter.requests("f/a") == 2 and second_limiter.requests("f/b") == 1  # the refusal counted nothing
    with pytest.raises(AllModelsFailed):  # f/a refused, f/b answers 429 naming 600 s: the store holds its close
        first.call("o", MESSAGES, prompt_tokens=10)
    with pytest.raises(RateLimited) as caught:  # the second executor meets the first's close, with no provider call
        second.call("o", MESSAGES, prompt_tokens=10)
    assert (caught.value.model, caught.value.limit) == ("f/b", "closed")
    assert [move["limit"] for move in caught.value.throttle_moves] == ["rpm_limit", "closed"]
    assert [m for m, _ in second.provider.calls] == ["f/b"]


CHILD = """
import json, sys
sys.path[:0] = [sys.argv[2], sys.argv[3]]
from model_routing import RateLimited
from test_executor_rate_limit_close import MESSAGES, _ok
from test_executor_shared_limiter import shared_executor
executor, limiter, monitor = shared_executor(sys.argv[1], {"f/a": _ok, "f/b": _ok})
result = executor.call("o", MESSAGES, prompt_tokens=10)
print(json.dumps({"model": result.model, "moves": monitor.records[-1]["throttle_moves"],
                  "called": [m for m, _ in executor.provider.calls], "fa": limiter.requests("f/a"),
                  "fb": limiter.requests("f/b")}))
"""


def test_a_child_process_on_the_same_store_is_refused_once_the_parent_took_the_limit(tmp_path):
    # two processes, this one and a child it starts with sys.executable, which runs on every platform CI runs
    path = tmp_path / "limits.sqlite"
    parent, limiter, monitor = shared_executor(path, {"f/a": _ok, "f/b": _ok})
    assert [parent.call("o", MESSAGES, prompt_tokens=10).model for _ in range(2)] == ["f/a", "f/a"]
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(TESTS), str(ROOT)]))
    done = subprocess.run([sys.executable, "-c", CHILD, str(path), str(TESTS), str(ROOT)], capture_output=True,
                          text=True, timeout=120, cwd=str(ROOT), env=env)
    assert done.returncode == 0, done.stderr
    child = json.loads(done.stdout)
    refused = {"entry": "f/a", "model": "f/a", "limit": "rpm_limit", "batch": False}
    assert child == {"model": "f/b", "moves": [refused], "called": ["f/b"], "fa": 2, "fb": 1}  # f/a counted nothing
    assert limiter.requests("f/a") == 2 and limiter.requests("f/b") == 1  # the child's call, seen from here
    result = parent.call("o", MESSAGES, prompt_tokens=10)  # and the parent is refused f/a too
    assert result.model == "f/b" and limiter.requests("f/b") == 2


# --- 7 v1.873: the docstring, the spec, CHANGELOG and Status lines ------------------------------------------------------

def test_the_executor_docstring_names_the_contract():
    doc = " ".join(inspect.getdoc(Executor).split())
    assert doc.count("``rate_limiter``, keyword-only, None, a :class:`RateLimiter` or from v1.873 any other object, "
                     "not a class, whose ``reserve``, ``reserve_all`` and ``close`` are callable and keep its "
                     "contract (DESIGN 4.6 v1.873),") == 1


def _lines(start, end):
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index(start):design.index(end)].rstrip("\n").split("\n")


def test_design_4_6_ends_with_the_contract():
    four6 = _lines("### 4.6 Budgets", "### 4.7 Promotion checks")
    b46 = four6[-1]
    assert b46.startswith("  - v1.873 a limiter of the caller's own (row BUDGET7, part BUDGET7a; 7 v1.873): ")
    assert four6[-2].startswith("  - v1.816 several models at once (row BUDGET5, ")
    for said in ("`.reserve(model, tokens, *, batch)`", "`.reserve_all(reservations, *, batch)`",
                 "`.close(model, seconds)`", "a refusal raises `RateLimited` (above)",
                 "A refusal must count nothing, and a refused `.reserve_all` nothing for any pair",
                 "so 14's limit shared across processes stays deferred for the package's own",
                 "the `rate_limiter` annotation stays `Optional[RateLimiter]`",
                 "README's Limitations line is row BUDGET7b's."):
        assert b46.count(said) == 1, said
    assert len(b46.encode("utf-8")) <= 6_000 and b46.isascii()


def test_design_7_states_the_check_after_v1_821s_sub_bullet():
    seven = _lines("## 7. Execution with fallback", "## 8. Monitoring")
    [b7] = [x for x in seven if x.startswith("  - v1.873 a limiter of the caller's own (row BUDGET7, ")]
    at = seven.index(b7)
    assert seven[at - 1].startswith("  - v1.821 the tests of v1.818's reserving harness (row T100, ")
    assert seven[at + 1].startswith("- v1.836 a model whose provider calls keep failing is skipped for a time ")
    assert b7.count("`" + MESSAGE.format("<type>") + "`") == 1
    assert b7.count("Tests (tests/test_executor_shared_limiter.py): ") == 1
    [head] = [x for x in seven if x.startswith("- v1.792 a rate limiter on `.call` (row BUDGET2c1, ")]
    assert head.count("None or a `RateLimiter` (from v1.873 any object that keeps 4.6 v1.873's contract, below; "
                      "restated at v1.873, row BUDGET7a); anything else raises `ValueError` at construction, "
                      "`rate_limiter must be None or a RateLimiter, got <type>` to v1.872 (v1.873's message "
                      "below)") == 1
    assert len(b7.encode("utf-8")) <= 6_000 and b7.isascii()


def test_the_changelog_ends_with_v1_873_and_the_status_line_leads_with_it():
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-1]
    assert line.startswith("- v1.873 (2026-12-09): spec, code and tests (4.6, 7, row BUDGET7a). ")
    assert line.endswith("README's Limitations line is row BUDGET7b's.")
    assert line.isascii() and len(line.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.873, 2026-12-09 (v1.873, spec, code and tests: the executor takes any "
                             "limiter that keeps `RateLimiter`'s contract, so a limit shared across processes can "
                             "plug in (row BUDGET7a); v1.872, ")
    assert "; v1.868, " not in status and "(row E30c)" not in status
    assert status.endswith("(row DOC72); earlier versions are in CHANGELOG.md)")
