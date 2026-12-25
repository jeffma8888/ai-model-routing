"""DESIGN 4.6 v1.786 (row BUDGET2a): `RateLimiter` holds each route under its request and token limits
per window in one process, batch work held to a share of each, and `RateLimited` names the limit a
refused reservation would pass. Every test runs on a fake clock, and the limiter must never sleep."""

import threading
import time
import types
from collections import deque
from pathlib import Path

import pytest

import model_routing
from model_routing import RateLimited, RateLimiter
from model_routing import budget as budget_module

ROOT = Path(__file__).resolve().parents[1]


class Clock:
    def __init__(self, t=0.0):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise AssertionError("the rate limiter slept")
    monkeypatch.setattr(time, "sleep", refuse)


def limiter(limits, **kwargs):
    clock = kwargs.pop("clock", None) or Clock()
    return RateLimiter(limits, clock=clock, **kwargs), clock


def test_hundred_batch_reservations_admit_thirty_and_ten_online_ones_all_pass():
    rl, _ = limiter({"v/a": {"rpm_limit": 60}})
    admitted, refused = 0, []
    for _ in range(100):
        try:
            rl.reserve("v/a", 100, batch=True)
            admitted += 1
        except RateLimited as exc:
            refused.append(exc)
    assert admitted == 30
    assert len(refused) == 70
    assert all(exc.batch and exc.limit == "rpm_limit" and exc.used == 30 and exc.allowed == 30.0
               for exc in refused)
    for _ in range(10):
        rl.reserve("v/a", 100)
    assert rl.counts("v/a") == {"requests": 40, "tokens": 4000, "batch_requests": 30, "batch_tokens": 3000}


def test_online_work_takes_the_whole_limit_and_the_next_reservation_raises():
    rl, _ = limiter({"v/a": {"rpm_limit": 60}})
    for _ in range(30):
        rl.reserve("v/a", 1, batch=True)
    for _ in range(30):
        rl.reserve("v/a", 1)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1)
    exc = info.value
    assert (exc.model, exc.limit, exc.batch, exc.used, exc.allowed) == ("v/a", "rpm_limit", False, 60, 60.0)
    assert isinstance(exc.allowed, float)


def test_the_batch_share_of_tokens_and_the_token_limit():
    rl, _ = limiter({"v/a": {"tpm_limit": 1000}}, batch_share=0.25)
    rl.reserve("v/a", 250, batch=True)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1, batch=True)
    assert (info.value.limit, info.value.batch, info.value.used, info.value.allowed) == ("tpm_limit", True, 250, 250.0)
    rl.reserve("v/a", 750)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1)
    assert (info.value.limit, info.value.batch, info.value.used, info.value.allowed) == ("tpm_limit", False, 1000, 1000.0)
    rl.reserve("v/a", 0)
    assert rl.counts("v/a") == {"requests": 3, "tokens": 1000, "batch_requests": 1, "batch_tokens": 250}


def test_a_reservation_leaves_the_window_once_window_s_has_passed():
    rl, clock = limiter({"v/a": {"rpm_limit": 2}}, window_s=10)
    rl.reserve("v/a", 5)
    clock.t = 4.0
    rl.reserve("v/a", 5)
    clock.t = 9.5
    with pytest.raises(RateLimited):
        rl.reserve("v/a", 5)
    clock.t = 10.0
    assert rl.counts("v/a") == {"requests": 1, "tokens": 5, "batch_requests": 0, "batch_tokens": 0}
    rl.reserve("v/a", 5)
    clock.t = 14.0
    assert rl.counts("v/a")["requests"] == 1
    clock.t = 24.0
    assert rl.counts("v/a") == {"requests": 0, "tokens": 0, "batch_requests": 0, "batch_tokens": 0}


def test_the_default_window_is_sixty_seconds_and_the_default_share_a_half():
    rl, clock = limiter({"v/a": {"rpm_limit": 4}})
    rl.reserve("v/a", 1, batch=True)
    rl.reserve("v/a", 1, batch=True)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1, batch=True)
    assert info.value.allowed == 2.0
    clock.t = 59.0
    with pytest.raises(RateLimited):
        rl.reserve("v/a", 1, batch=True)
    clock.t = 60.0
    rl.reserve("v/a", 1, batch=True)
    rl.reserve("v/a", 1, batch=True)


def test_the_checks_run_in_their_order():
    rl, _ = limiter({"v/a": {"rpm_limit": 2, "tpm_limit": 10}})
    rl.reserve("v/a", 5, batch=True)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 6, batch=True)
    assert (info.value.limit, info.value.batch) == ("tpm_limit", False)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1, batch=True)
    assert (info.value.limit, info.value.batch, info.value.used, info.value.allowed) == ("rpm_limit", True, 1, 1.0)
    rl.reserve("v/a", 5)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 99, batch=True)
    assert (info.value.limit, info.value.batch, info.value.used) == ("rpm_limit", False, 2)


def test_a_batch_reservation_over_both_shares_names_the_request_share():
    rl, _ = limiter({"v/a": {"rpm_limit": 2, "tpm_limit": 100}})
    rl.reserve("v/a", 50, batch=True)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 10, batch=True)
    assert (info.value.limit, info.value.batch, info.value.used, info.value.allowed) == ("rpm_limit", True, 1, 1.0)


def test_a_refused_reservation_counts_nothing():
    rl, _ = limiter({"v/a": {"rpm_limit": 3, "tpm_limit": 100}})
    rl.reserve("v/a", 40, batch=True)
    before = rl.counts("v/a")
    for tokens, batch in ((20, True), (61, False), (200, True)):
        with pytest.raises(RateLimited):
            rl.reserve("v/a", tokens, batch=batch)
        assert rl.counts("v/a") == before
    rl.reserve("v/a", 60)
    assert rl.counts("v/a") == {"requests": 2, "tokens": 100, "batch_requests": 1, "batch_tokens": 40}


def test_a_model_without_limits_is_admitted_and_counted_nowhere():
    rl, _ = limiter({"v/a": {"rpm_limit": 1}})
    for _ in range(50):
        rl.reserve("v/other", 10 ** 9, batch=True)
    rl.reserve("v/a", 10 ** 9, batch=False)
    with pytest.raises(ValueError):
        rl.counts("v/other")
    assert rl.counts("v/a") == {"requests": 1, "tokens": 10 ** 9, "batch_requests": 0, "batch_tokens": 0}


def test_a_limit_the_model_lacks_never_refuses():
    rl, _ = limiter({"v/r": {"rpm_limit": 1000}, "v/t": {"tpm_limit": 10}})
    rl.reserve("v/r", 10 ** 12, batch=True)
    for _ in range(100):
        rl.reserve("v/t", 0, batch=True)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/t", 6, batch=True)
    assert info.value.limit == "tpm_limit"


def test_a_share_of_zero_refuses_batch_work_and_a_share_of_one_holds_it_to_the_limit():
    rl, _ = limiter({"v/a": {"rpm_limit": 5}}, batch_share=0)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1, batch=True)
    assert (info.value.batch, info.value.used, info.value.allowed) == (True, 0, 0.0)
    rl.reserve("v/a", 1)
    rl2, _ = limiter({"v/a": {"rpm_limit": 2}}, batch_share=1)
    rl2.reserve("v/a", 1, batch=True)
    rl2.reserve("v/a", 1, batch=True)
    with pytest.raises(RateLimited) as info:
        rl2.reserve("v/a", 1, batch=True)
    assert (info.value.batch, info.value.used) == (False, 2)


def test_the_limiter_keeps_its_own_copy_of_limits():
    limits = {"v/a": {"rpm_limit": 1}}
    rl, _ = limiter(limits)
    limits["v/a"]["rpm_limit"] = 100
    limits["v/b"] = {"rpm_limit": 1}
    rl.reserve("v/a", 1)
    with pytest.raises(RateLimited):
        rl.reserve("v/a", 1)
    with pytest.raises(ValueError):
        rl.counts("v/b")


def test_the_default_clock_is_monotonic(monkeypatch):
    now = [100.0]
    # budget.py's own view of `time` (v1.796, review iter-677 nit 6), so the global time.monotonic is untouched
    monkeypatch.setattr(budget_module, "time", types.SimpleNamespace(monotonic=lambda: now[0]))
    assert time.monotonic is not budget_module.time.monotonic
    rl = RateLimiter({"v/a": {"rpm_limit": 1}})
    rl.reserve("v/a", 1)
    with pytest.raises(RateLimited):
        rl.reserve("v/a", 1)
    now[0] = 160.0
    rl.reserve("v/a", 1)


def test_the_clock_is_read_once_per_reservation():
    reads = []

    def clock():
        reads.append(1)
        return 0.0
    rl = RateLimiter({"v/a": {"rpm_limit": 5}}, clock=clock)
    rl.reserve("v/a", 1)
    assert len(reads) == 1
    rl.counts("v/a")
    assert len(reads) == 2


class YieldingWindow(deque):
    """A window whose append lets the other threads run before it counts (v1.796, review iter-677 nit 5), so
    a reservation that read the counts and passed its checks outside the lock would let others read the same
    counts. A clock that yields would not: the clock is read before the counts."""

    def append(self, item):
        threading.Event().wait(0.001)  # the test's stand-in waits, never the limiter
        super().append(item)


class NoLock:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def run_threads(rl):
    admitted = []
    start = threading.Barrier(8)  # the threads start together (review iter-689 nit 3)

    def work():
        start.wait(timeout=30)
        for _ in range(100):
            try:
                rl.reserve("v/a", 1)
                admitted.append(1)
            except RateLimited:
                pass
    threads = [threading.Thread(target=work) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return len(admitted)


def test_threads_never_pass_the_limit(monkeypatch):
    monkeypatch.setattr(budget_module, "deque", YieldingWindow)
    rl, _ = limiter({"v/a": {"rpm_limit": 50}})
    assert run_threads(rl) == 50
    assert rl.counts("v/a") == {"requests": 50, "tokens": 50, "batch_requests": 0, "batch_tokens": 0}


def test_the_thread_test_fails_without_the_lock(monkeypatch):
    monkeypatch.setattr(budget_module, "deque", YieldingWindow)
    rl, _ = limiter({"v/a": {"rpm_limit": 50}})
    rl._lock = NoLock()  # a lock that holds nothing: the test must see the limit passed
    assert run_threads(rl) > 50


@pytest.mark.parametrize("args, kwargs", [
    ([[("v/a", {"rpm_limit": 1})]], {}),
    ([{"": {"rpm_limit": 1}}], {}),
    ([{1: {"rpm_limit": 1}}], {}),
    ([{"v/a": {}}], {}),
    ([{"v/a": None}], {}),
    ([{"v/a": {"rpm": 1}}], {}),
    ([{"v/a": {"rpm_limit": 0}}], {}),
    ([{"v/a": {"rpm_limit": True}}], {}),
    ([{"v/a": {"tpm_limit": 1.0}}], {}),
    ([{"v/a": {"tpm_limit": -5}}], {}),
    ([{"v/a": {"rpm_limit": 1}}], {"batch_share": 1.5}),
    ([{"v/a": {"rpm_limit": 1}}], {"batch_share": -0.1}),
    ([{"v/a": {"rpm_limit": 1}}], {"batch_share": True}),
    ([{"v/a": {"rpm_limit": 1}}], {"batch_share": float("nan")}),
    ([{"v/a": {"rpm_limit": 1}}], {"batch_share": "0.5"}),
    ([{"v/a": {"rpm_limit": 1}}], {"window_s": 0}),
    ([{"v/a": {"rpm_limit": 1}}], {"window_s": -1.0}),
    ([{"v/a": {"rpm_limit": 1}}], {"window_s": float("inf")}),
    ([{"v/a": {"rpm_limit": 1}}], {"window_s": float("nan")}),
    ([{"v/a": {"rpm_limit": 1}}], {"window_s": False}),
    ([{"v/a": {"rpm_limit": 1}}], {"clock": 5}),
])
def test_bad_arguments_raise_value_error_at_construction(args, kwargs):
    with pytest.raises(ValueError):
        RateLimiter(*args, **kwargs)


def test_the_bounds_of_batch_share_and_an_int_window_are_accepted():
    RateLimiter({"v/a": {"rpm_limit": 1, "tpm_limit": 1}}, batch_share=0, window_s=1)
    RateLimiter({}, batch_share=1.0, window_s=0.5)


@pytest.mark.parametrize("model, tokens, batch", [
    (None, 1, False), (5, 1, False), ("v/a", -1, False), ("v/a", 1.0, False), ("v/a", True, False),
    ("v/a", "1", False), ("v/a", 1, 1), ("v/a", 1, None), ("v/other", -1, False),
])
def test_bad_reservations_raise_value_error_and_count_nothing(model, tokens, batch):
    rl, _ = limiter({"v/a": {"rpm_limit": 5}})
    with pytest.raises(ValueError):
        rl.reserve(model, tokens, batch=batch)
    assert rl.counts("v/a") == {"requests": 0, "tokens": 0, "batch_requests": 0, "batch_tokens": 0}


def test_batch_is_keyword_only():
    rl, _ = limiter({"v/a": {"rpm_limit": 5}})
    with pytest.raises(TypeError):
        rl.reserve("v/a", 1, True)


def test_rate_limited_is_an_exception_naming_its_model_and_limit():
    rl, _ = limiter({"v/a": {"rpm_limit": 1}})
    rl.reserve("v/a", 1)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1)
    assert isinstance(info.value, Exception)
    assert "v/a" in str(info.value) and "rpm_limit" in str(info.value)


def test_both_names_are_exported_after_billing_bound():
    names = model_routing.__all__
    k = names.index("billing_bound")
    assert names[k + 1:k + 3] == ["RateLimiter", "RateLimited"]
    assert model_routing.RateLimiter is budget_module.RateLimiter
    assert model_routing.RateLimited is budget_module.RateLimited


def test_design_and_changelog_state_v1_786():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    four6 = design.split("### 4.6 Budgets", 1)[1].split("\n### ", 1)[0]
    assert "- v1.786 rate limits (row BUDGET2a): " in four6
    assert "  - `class RateLimiter(limits, batch_share=0.5, window_s=60.0, clock=None)`: " in four6
    assert "  - `.reserve(model, tokens, *, batch=False) -> None`: " in four6
    assert "`n + 1 > rpm_limit`, `k + tokens > tpm_limit`, then with `batch` True `nb + 1 > batch_share * rpm_limit` and `kb + tokens > batch_share * tpm_limit`" in four6
    assert "  - `class RateLimited(Exception)`: " in four6
    assert "  - `model_routing.__all__` gains `RateLimiter` and `RateLimited`, after `billing_bound`.\n" in four6
    # v1.802 (row BUDGET2d1) names BUDGET2d's two parts where the clause named row BUDGET2d
    assert "(row BUDGET2b)" in four6 and "(row BUDGET2c)" in four6 and "README (row BUDGET2d2)" in four6
    assert "  budget.py       Budget, BudgetLedger, BudgetExceeded, load_budgets (v1.595, 4.6), billing_bound (v1.597), RateLimiter, RateLimited (v1.786)\n" in design
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")
    mine = [line for line in changelog if line.startswith("- v1.786 ")]
    assert len(mine) == 1 and mine[0].startswith("- v1.786 (2026-12-03): spec, code and tests (4.6, row BUDGET2a). ")
    status = next(line for line in design.split("\n") if line.startswith("Status:"))
    assert status.startswith("Status: v1.1111, 2026-12-25 (v1.1111, ")  # the newest version leads (each version moves this pin)
    assert "; v1.786, " not in status  # v1.786's clause left the line at v1.791 (row T84); its CHANGELOG line stays
