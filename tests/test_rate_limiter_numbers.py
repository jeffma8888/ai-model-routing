"""DESIGN 4.6 v1.787 (row T80, review iter-677 should-fix 1 and 2, nits 1, 2 and 9): `RateLimiter` compares an
`int` share or window as it is, holds each limit to 2**53, reads no clock for a model it has no limits for, and
`.counts` refuses a model that is not a `str` with `ValueError`. v1.788 (row T81, review iter-678 should-fix 1 and 2,
nits 1, 2 and 4) restates the sub-bullet: the narrowing, v1.786's overflow, a batch `.allowed` and the clock.
Every test that reserves or counts runs on a fake clock; the construction and document tests read none."""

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


def test_a_batch_refusal_allowed_is_the_rounded_share_of_the_limit():
    # review iter-678 nit 1: only an online refusal's `.allowed` is the limit exactly
    rl = RateLimiter({"v/a": {"tpm_limit": 3}}, batch_share=0.1, clock=Clock())
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1, batch=True)
    assert (info.value.limit, info.value.batch, info.value.used) == ("tpm_limit", True, 0)
    assert info.value.allowed == 0.1 * 3 and info.value.allowed != 0.3 and isinstance(info.value.allowed, float)
    rl.reserve("v/a", 3)
    with pytest.raises(RateLimited) as info:
        rl.reserve("v/a", 1)
    assert (info.value.batch, info.value.used, info.value.allowed) == (False, 3, 3.0)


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


def test_a_clock_that_goes_back_may_omit_what_the_window_holds():
    # review iter-678 nit 2: a reservation pruned at a later read stays gone when the clock returns
    clock = Clock(20.0)
    rl = RateLimiter({"v/a": {"rpm_limit": 10}}, window_s=60, clock=clock)
    rl.reserve("v/a", 1)
    clock.t = 100.0
    assert rl.counts("v/a")["requests"] == 0
    clock.t = 30.0
    assert rl.counts("v/a")["requests"] == 0  # `now - t < window_s` holds the reservation at 20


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
    assert mine.startswith("  - v1.787 number checks (row T80, review iter-677 should-fix 1, nits 1, 2 and 9; restated "
                           "at v1.788, row T81, review iter-678 should-fix 1 and 2, nits 1 and 2): ")
    for said in ("else `ValueError`, so a limit above 2**53, which v1.786 accepted, is refused; ",  # should-fix 1
                 "at v1.786 a limit of 10**400 raised `OverflowError` at any refusal and, with a `float` "
                 "`batch_share`, at every batch reservation, admitted or not.",  # should-fix 2
                 "so an online refusal's `.allowed` is the limit exactly, while a batch one's is "
                 "`batch_share * limit` as a `float` rounds it (`batch_share=0.1` and `tpm_limit=3` give "
                 "`0.1 * 3`, 0.30000000000000004)",  # nit 1
                 "it may count a reservation that `now - t < window_s` leaves out, or omit one it holds that a later "
                 "read pruned"):  # nit 2
        assert mine.count(said) == 1, said
    for gone in ("`.allowed` holds the limit exactly", "raised `OverflowError` at a refusal."):
        assert gone not in four6, gone
    assert repr(0.1 * 3) == "0.30000000000000004"
    [ctor] = [x for x in lines if x.startswith("  - `class RateLimiter(limits, batch_share=0.5, window_s=60.0, ")]
    assert ctor.count("each an `int` >= 1 that is not a `bool` (from v1.787 at most 2**53, below); ") == 1
    at = lines.index(mine)
    assert lines[at - 1].startswith("  - Not in this version: the registry's `rpm_limit` and `tpm_limit` (row BUDGET2b)")
    # v1.802 (row BUDGET2d1) restates the clause as shipped
    assert four6.count("- Not in this version: a limit shared across processes (14), request and token limits per "
                       "route being v1.786's `RateLimiter` and v1.789's registry fields, below, ") == 1
    assert "(row BUDGET2) and a limit shared across processes" not in four6
    assert mine.isascii() and "\u2014" not in mine and "\u2013" not in mine


def test_the_changelog_holds_v1_787_and_its_clause_left_the_status_line():
    # named test_the_changelog_holds_v1_787_and_the_status_line_keeps_its_clause until v1.792 (row BUDGET2c, part
    # BUDGET2c1), when its clause left the line; its CHANGELOG line stays
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-102].startswith("- v1.787 (2026-12-03): spec, code and tests (4.6, row T80). ")  # later ones follow
    assert changelog[-103].startswith("- v1.786 (2026-12-03): spec, code and tests (4.6, row BUDGET2a). ")
    assert len(changelog[-102].encode("utf-8")) <= 600 and changelog[-102].isascii()
    status = (ROOT / "DESIGN.md").read_text(encoding="utf-8").split("\n")[2]
    assert "; v1.787, " not in status and "; v1.786, " not in status  # v1.786's left at v1.791 (row T84)
    assert status.endswith("(row DEADLINE1c2); earlier versions are in CHANGELOG.md)")  # the oldest clause kept ends it


def test_the_changelog_holds_v1_788_and_the_status_line_no_longer_holds_it():
    # named test_the_changelog_ends_with_v1_788_and_the_status_line_leads_with_it until v1.789 (row BUDGET2b),
    # test_the_changelog_holds_v1_788_and_the_status_line_holds_it_second until v1.790 (row T83), and
    # test_the_changelog_holds_v1_788_and_the_status_line_holds_it_third until v1.792 (row BUDGET2c, part BUDGET2c1),
    # and test_the_changelog_holds_v1_788_and_the_status_line_holds_it_last until v1.793 (row T86)
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-101].startswith("- v1.788 (2026-12-03): docs and tests (4.6, row T81). DESIGN 4.6's v1.787 "
                                    "sub-bullet states that a limit above 2**53, which v1.786 accepted, is refused; ")
    assert changelog[-101].endswith(" No code behaviour, route, decision, record, README transcript or evidence file "
                                  "changes.")
    assert len(changelog[-101].encode("utf-8")) <= 600 and changelog[-101].isascii()
    status = (ROOT / "DESIGN.md").read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.888, 2026-12-09 (v1.888, ")  # the newest version leads (each version moves this pin)
    # v1.783's clause left the line at v1.788 (row T81), v1.784's at v1.789 (row BUDGET2b), v1.785's at v1.790
    # (row T83), v1.786's at v1.791 (row T84), v1.787's at v1.792 (row BUDGET2c1) and v1.788's at v1.793 (row T86)
    assert "; v1.788, " not in status and "a clock that goes back may also omit a reservation" not in status
    assert "(row T81)" not in status and "; v1.786, " not in status and "; v1.787, " not in status
    assert status.endswith("(row DEADLINE1c2); earlier versions are in CHANGELOG.md)")  # the oldest clause kept ends it
    assert "; v1.783, " not in status and "(row P3h)" not in status and "; v1.784, " not in status and status.isascii()
