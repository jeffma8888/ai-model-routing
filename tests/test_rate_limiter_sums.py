"""DESIGN 4.6 v1.796 (row BUDGET2c2c, review iter-677 nits 3 and 4): a batch share is the `float` product
`batch_share * limit` as it rounds, so 0.29 of 100 admits 28, and `RateLimiter` reads each window's tokens,
batch requests and batch tokens from running sums, never walking the window, with every outcome and count
what a recount over the window gives. Every test runs on a fake clock, and the limiter must never sleep."""

import random
import time
from collections import deque
from pathlib import Path

import pytest

from model_routing import RateLimited, RateLimiter
from model_routing import budget as budget_module

ROOT = Path(__file__).resolve().parents[1]
LIMITS = {"v/r": {"rpm_limit": 7}, "v/t": {"tpm_limit": 40}, "v/rt": {"rpm_limit": 5, "tpm_limit": 25}}
MODELS = ("v/r", "v/t", "v/rt", "v/none")
STEPS = (0, 0, 0, 0.5, 1, 3, 9.999, 10, 10.001, -2)
WINDOW_S = 10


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


class Recount:
    """The limiter as v1.786 made it, summing the window on every read: the reference each outcome must equal."""

    def __init__(self, limits, batch_share, window_s):
        self.limits, self.share, self.window_s = limits, batch_share, window_s
        self.window = {model: [] for model in limits}

    def _current(self, model, now):
        window = self.window[model]
        while window and not now - window[0][0] < self.window_s:
            window.pop(0)
        return window

    @staticmethod
    def _totals(window):
        return (len(window), sum(tokens for _, tokens, _ in window), sum(1 for _, _, batch in window if batch),
                sum(tokens for _, tokens, batch in window if batch))

    def reserve(self, model, tokens, batch, now):
        if model not in self.limits:
            return None
        rpm, tpm = self.limits[model].get("rpm_limit"), self.limits[model].get("tpm_limit")
        window = self._current(model, now)
        n, k, nb, kb = self._totals(window)
        checks = [("rpm_limit", False, n, 1, rpm), ("tpm_limit", False, k, tokens, tpm)]
        if batch:
            checks += [("rpm_limit", True, nb, 1, None if rpm is None else self.share * rpm),
                       ("tpm_limit", True, kb, tokens, None if tpm is None else self.share * tpm)]
        for limit, by_share, used, adding, allowed in checks:
            if allowed is not None and used + adding > allowed:
                return (model, limit, by_share, used, float(allowed))
        window.append((now, tokens, batch))
        return None

    def counts(self, model, now):
        n, k, nb, kb = self._totals(self._current(model, now))
        return {"requests": n, "tokens": k, "batch_requests": nb, "batch_tokens": kb}


def outcome(rl, model, tokens, batch):
    try:
        rl.reserve(model, tokens, batch=batch)
    except RateLimited as refused:
        return (refused.model, refused.limit, refused.batch, refused.used, refused.allowed)
    return None


def run_sequence(seed, share):
    rng = random.Random(seed)
    clock = Clock(100.0)
    rl = RateLimiter(LIMITS, batch_share=share, window_s=WINDOW_S, clock=clock)
    ref = Recount(LIMITS, share, WINDOW_S)
    seen = set()
    for step in range(400):
        clock.t += rng.choice(STEPS)
        model = rng.choice(MODELS)
        tokens, batch = rng.randint(0, 12), rng.random() < 0.5
        got, want = outcome(rl, model, tokens, batch), ref.reserve(model, tokens, batch, clock.t)
        assert got == want, (seed, share, step)
        seen.add(None if got is None else got[1:3])
        if step % 7 == 0:
            for listed in LIMITS:
                assert rl.counts(listed) == ref.counts(listed, clock.t), (seed, share, step, listed)
    return seen


def test_every_outcome_and_count_over_seeded_sequences_equals_the_recount():
    seen = set()
    for seed in range(12):
        for share in (0, 0.29, 0.5, 1):
            seen |= run_sequence(seed, share)
    # not vacuous: the sequences admit, and refuse by each limit and by each share
    assert seen == {None, ("rpm_limit", False), ("tpm_limit", False), ("rpm_limit", True), ("tpm_limit", True)}


def test_neither_reserve_nor_counts_walks_a_window(monkeypatch):
    class Unwalkable(deque):
        made = 0

        def __init__(self, *args):
            super().__init__(*args)
            Unwalkable.made += 1

        def __iter__(self):
            raise AssertionError("the limiter walked a window")
    monkeypatch.setattr(budget_module, "deque", Unwalkable)
    clock = Clock()
    rl = RateLimiter(LIMITS, clock=clock)
    assert Unwalkable.made == 3  # each window is the stand-in
    for t in range(30):
        clock.t = t / 2
        for model in MODELS:
            try:
                rl.reserve(model, 3, batch=t % 2 == 0)
            except RateLimited:
                pass
    assert rl.counts("v/r") == {"requests": 7, "tokens": 21, "batch_requests": 3, "batch_tokens": 9}
    clock.t = 100.0
    assert rl.counts("v/rt") == {"requests": 0, "tokens": 0, "batch_requests": 0, "batch_tokens": 0}


@pytest.mark.parametrize("share, admitted", [(0.29, 28), (0.57, 56)])
def test_a_share_whose_product_rounds_under_a_whole_number_admits_one_fewer(share, admitted):
    assert admitted < share * 100 < admitted + 1  # the product lands just under the whole number
    assert repr(share * 100) == {0.29: "28.999999999999996", 0.57: "56.99999999999999"}[share]
    rl = RateLimiter({"v/a": {"rpm_limit": 100}}, batch_share=share, clock=Clock())
    for _ in range(admitted):
        rl.reserve("v/a", 1, batch=True)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1, batch=True)
    assert (info.value.limit, info.value.batch, info.value.used) == ("rpm_limit", True, admitted)
    assert info.value.allowed == share * 100 and info.value.allowed < admitted + 1
    for _ in range(100 - admitted):  # online work takes the rest
        rl.reserve("v/a", 1)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1)
    assert (info.value.batch, info.value.used, info.value.allowed) == (False, 100, 100.0)


def test_a_token_share_rounds_the_same_way():
    rl = RateLimiter({"v/a": {"tpm_limit": 100}}, batch_share=0.29, clock=Clock())
    rl.reserve("v/a", 28, batch=True)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1, batch=True)
    assert (info.value.limit, info.value.batch, info.value.used, info.value.allowed) == (
        "tpm_limit", True, 28, 0.29 * 100)
    assert rl.counts("v/a") == {"requests": 1, "tokens": 28, "batch_requests": 1, "batch_tokens": 28}


def test_design_and_changelog_state_v1_796():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    four6 = design.split("### 4.6 Budgets", 1)[1].split("\n### ", 1)[0]
    lines = four6.split("\n")
    mine = [k for k, line in enumerate(lines) if line.startswith("  - v1.796 share, sums and tests (row BUDGET2c2c, ")]
    assert len(mine) == 1 and lines[mine[0] - 1].startswith("  - v1.791 wordings (row T84, ")
    bullet = lines[mine[0]]
    for phrase in ("review iter-677 nits 3 to 6; the last part of row BUDGET2c2",
                   "as the `float` product rounds them, never rounded to an `int`",
                   "`batch_share=0.29` with `rpm_limit=100` gives `0.29 * 100`, 28.999999999999996, so 28 batch "
                   "requests in a window and not 29",
                   "0.57 with 100 gives 56.99999999999999, so 56",
                   "read `k`, `nb` and `kb` from running sums the limiter keeps for each window",
                   "and `n` from the window's length, where v1.786 summed the window on every read",
                   "after a clock that goes back (v1.787) included",
                   "Tests (tests/test_rate_limiter_sums.py)",
                   "a stand-in window whose append yields to the other threads before it counts",
                   "20 of 20 runs of 8 threads making 100 reservations each at `rpm_limit=50` admitted 50 with a "
                   "yielding clock and 57 with the yielding append, the most 8 threads can reach",
                   "its 8 threads starting together at a barrier and the whole `.counts` checked",
                   "which under the GIL another thread almost never interrupts",
                   "patches `budget.py`'s `time` with a stand-in, not the global `time.monotonic`",
                   "No route, decision, record, README transcript or evidence file changes."):
        assert phrase in bullet, phrase
    assert "\u2014" not in bullet and "\u2013" not in bullet
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-8].startswith("- v1.796 (2026-12-04): spec, code and tests (4.6, row BUDGET2c, part BUDGET2c2c). ")
    assert "`batch_share=0.29` of `rpm_limit=100` admitting 28" in changelog[-8]
    status = next(line for line in design.split("\n") if line.startswith("Status:"))
    assert status.startswith("Status: v1.803, 2026-12-04 (v1.803, ")  # the newest version leads (each version moves this pin)
    # v1.796's clause led the line at v1.796, was second from v1.797 (row BUDGET2c3a) and left it at v1.801
    # (row DOC65), its CHANGELOG line staying, v1.797's left it at v1.802 (row BUDGET2d1) and v1.798's at v1.803
    # (row DOC66), so v1.799's ends it
    assert status.count("(row BUDGET2c3a); v1.796, spec, code and tests: `RateLimiter` reads ") == 0
    assert "admitting 28 (row BUDGET2c2c)" not in status
    assert status.endswith("so no call method is refused under a limiter (row BUDGET2c3c); earlier versions are in "
                           "CHANGELOG.md)")
