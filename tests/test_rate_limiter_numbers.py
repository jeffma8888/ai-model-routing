"""DESIGN 4.6 v1.787 (row T80, review iter-677 should-fix 1 and 2, nits 1, 2 and 9): `RateLimiter` compares an
`int` share or window as it is, holds each limit to 2**53, reads no clock for a model it has no limits for, and
`.counts` refuses a model that is not a `str` with `ValueError`. Every test runs on a fake clock."""

import time
from pathlib import Path

import pytest

from model_routing import RateLimited, RateLimiter

ROOT = Path(__file__).resolve().parents[1]


class Clock:
    def __init__(self, t=0.0):
        self.t = t
        self.reads = 0

    def __call__(self):
        self.reads += 1
        return self.t


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise AssertionError("the rate limiter slept")
    monkeypatch.setattr(time, "sleep", refuse)


def test_a_huge_int_batch_share_raises_value_error():
    with pytest.raises(ValueError):
        RateLimiter({}, batch_share=10**400)
    with pytest.raises(ValueError):
        RateLimiter({"v/a": {"rpm_limit": 1}}, batch_share=-10**400)


def test_a_huge_int_window_is_accepted_and_never_expires():
    clock = Clock()
    rl = RateLimiter({"v/a": {"rpm_limit": 1}}, window_s=10**400, clock=clock)
    rl.reserve("v/a", 1)
    clock.t = 1e300
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1)
    assert (info.value.limit, info.value.used, info.value.allowed) == ("rpm_limit", 1, 1.0)
    assert rl.counts("v/a") == {"requests": 1, "tokens": 1, "batch_requests": 0, "batch_tokens": 0}


def test_a_float_window_or_share_is_still_checked_for_finite():
    for kwargs in ({"window_s": float("inf")}, {"batch_share": float("inf")}, {"window_s": float("-inf")}):
        with pytest.raises(ValueError):
            RateLimiter({}, **kwargs)


@pytest.mark.parametrize("key", ["rpm_limit", "tpm_limit"])
@pytest.mark.parametrize("value", [2**53 + 1, 10**400], ids=["2**53+1", "10**400"])
def test_a_limit_above_2_53_raises_value_error(key, value):
    with pytest.raises(ValueError):
        RateLimiter({"v/a": {key: value}})


def test_a_limit_of_2_53_refuses_with_an_exact_float_allowed():
    clock = Clock()
    rl = RateLimiter({"v/a": {"tpm_limit": 2**53}}, batch_share=0.5, clock=clock)
    rl.reserve("v/a", 2**52, batch=True)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1, batch=True)
    assert (info.value.limit, info.value.batch, info.value.used) == ("tpm_limit", True, 2**52)
    assert info.value.allowed == 2.0**52 and isinstance(info.value.allowed, float)
    rl.reserve("v/a", 2**52)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1)
    assert (info.value.limit, info.value.batch, info.value.used) == ("tpm_limit", False, 2**53)
    assert info.value.allowed == 2.0**53 and int(info.value.allowed) == 2**53


def test_a_reservation_far_past_a_limit_refuses_without_overflow():
    rl = RateLimiter({"v/a": {"tpm_limit": 10}}, clock=Clock())
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 10**400, batch=True)
    assert (info.value.limit, info.value.batch, info.value.used, info.value.allowed) == ("tpm_limit", False, 0, 10.0)
    assert rl.counts("v/a")["tokens"] == 0


def test_an_unlisted_model_reads_no_clock():
    clock = Clock()
    rl = RateLimiter({"v/a": {"rpm_limit": 1}}, clock=clock)
    for _ in range(5):
        rl.reserve("v/other", 10**12, batch=True)
    assert clock.reads == 0
    with pytest.raises(ValueError):
        rl.reserve("v/other", -1)
    assert clock.reads == 0
    rl.reserve("v/a", 1)
    assert clock.reads == 1


@pytest.mark.parametrize("model", [[], {}, 5, None, ("v/a",), b"v/a"])
def test_counts_of_a_model_that_is_not_a_str_raises_value_error(model):
    rl = RateLimiter({"v/a": {"rpm_limit": 1}}, clock=Clock())
    with pytest.raises(ValueError):
        rl.counts(model)


def test_counts_of_an_unlisted_str_still_raises_value_error():
    rl = RateLimiter({"v/a": {"rpm_limit": 1}}, clock=Clock())
    with pytest.raises(ValueError):
        rl.counts("v/other")


def test_a_clock_that_goes_back_may_count_what_the_window_leaves_out():
    # the stated limit of v1.787: the window is pruned from its oldest end, so the clock must never decrease
    clock = Clock(100.0)
    rl = RateLimiter({"v/a": {"rpm_limit": 10}}, window_s=60, clock=clock)
    rl.reserve("v/a", 1)
    clock.t = 10.0
    rl.reserve("v/a", 1)
    clock.t = 80.0
    assert rl.counts("v/a")["requests"] == 2  # `now - t < window_s` holds only the reservation at 100


def test_design_states_v1_787_and_the_v1_600_line_names_the_limiter():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    four6 = design.split("### 4.6 Budgets", 1)[1].split("\n### ", 1)[0]
    lines = four6.split("\n")
    [mine] = [x for x in lines if x.startswith("  - v1.787 number checks (row T80, review iter-677 should-fix 1, ")]
    for said in ("an `int` `batch_share` or `window_s` is compared as it is, never converted to a `float`",
                 "Each `rpm_limit` and `tpm_limit` is an `int` from 1 to 2**53 that is not a `bool`, else `ValueError`",
                 "`clock` returns seconds that never decrease",
                 "without the lock or a clock read",
                 "`.counts(model)` raises `ValueError` for a `model` that is not a `str`"):
        assert mine.count(said) == 1, said
    at = lines.index(mine)
    assert lines[at - 1].startswith("  - Not in this version: the registry's `rpm_limit` and `tpm_limit` (row BUDGET2b)")
    assert four6.count("- Not in this version: request and token limits per route (row BUDGET2, which v1.786's "
                       "`RateLimiter`, below, begins; ") == 1
    assert "(row BUDGET2) and a limit shared across processes" not in four6
    assert mine.isascii() and "\u2014" not in mine and "\u2013" not in mine


def test_the_changelog_ends_with_v1_787_and_the_status_line_leads_with_it():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-1].startswith("- v1.787 (2026-12-03): spec, code and tests (4.6, row T80). ")
    assert changelog[-2].startswith("- v1.786 (2026-12-03): spec, code and tests (4.6, row BUDGET2a). ")
    assert len(changelog[-1].encode("utf-8")) <= 600 and changelog[-1].isascii()
    status = (ROOT / "DESIGN.md").read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.787, 2026-12-03 (v1.787, spec, code and tests: `RateLimiter` takes an `int` ")
    assert status.count("(row T80); v1.786, spec, code and tests: `RateLimiter` holds each route ") == 1
    assert status.endswith("(row P3h); earlier versions are in CHANGELOG.md)") and "; v1.782, " not in status
