"""DESIGN 4.6 and 7 v1.816 (row BUDGET5, review iter-693 should-fix 2): a pair reserves both sides or neither.

`RateLimiter.reserve_all(reservations, *, batch=False)` reserves several models under the limiter's one lock, all or
none: each `(model, tokens)` pair is checked as `.reserve` checks one at a single clock read, its close first and
then its window's four checks with the earlier pairs of the same window added, and the first check that fails raises
the `RateLimited` the calls in turn would raise and counts nothing for any pair. `.call_pair`, and `.call_delegated`
given a `harness`, reserve a pair's root and leaf with it, so a refused pair counts nothing in either window, where
v1.799's two `reserve` calls left a refused leaf's root counted. Committed ahead of the code (v1.816 red commit):
every test below that calls `reserve_all` or reads a refused pair's root window fails on v1.815, which has no
`reserve_all` and leaves the root's reservation counted.
"""

import dataclasses
import inspect
import itertools
from pathlib import Path

import pytest

from model_routing import Executor, FakeProvider, Model, Monitor, RateLimited, RateLimiter, Registry, Variant
from test_call_delegated_pair import BRIEF, decide
from test_call_pair import FIRST, MESSAGES, TS, harness
from test_call_pair_budget import SECOND
from test_select_pair import LEAVES, ROOTS, router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SIDE = 1000 + 200  # each side at the task's expected sizes, as tests/test_pair_rate_limits.py reads them
ONE = "r/strong+r/strong"


class Clock:
    def __init__(self, now=0.0):
        self.now, self.reads = now, 0

    def __call__(self):
        self.reads += 1
        return self.now


def limiter(limits, batch_share=0.5, clock=None):
    return RateLimiter(limits, batch_share=batch_share, clock=clock or Clock())


def executor(lim, route=None):
    ticks, ids = itertools.count(), itertools.count()
    monitor = Monitor()
    ex = Executor(route or router(), FakeProvider({}), monitor=monitor, clock=lambda: float(next(ticks)),
                  now=lambda: TS, id_factory=lambda: f"call-{next(ids)}", rate_limiter=lim)
    return ex, monitor


def move(entry, model, batch=False, limit="rpm_limit"):
    return {"entry": entry, "model": model, "limit": limit, "batch": batch}


def fields(exc):
    return exc.model, exc.limit, exc.batch, exc.used, exc.allowed, exc.until, str(exc)


def counts(requests=0, tokens=0, batch_requests=0, batch_tokens=0):
    return {"requests": requests, "tokens": tokens, "batch_requests": batch_requests, "batch_tokens": batch_tokens}


def refused(fn, *args, **kwargs):
    with pytest.raises(RateLimited) as caught:
        fn(*args, **kwargs)
    return caught.value


# --- 4.6 v1.816: reserve_all ------------------------------------------------------------------------------------------

def test_reserve_all_counts_every_pair_it_admits_at_one_clock_read():
    clock = Clock(5.0)
    lim = limiter({"a/x": {"rpm_limit": 3, "tpm_limit": 100}, "b/y": {"rpm_limit": 2}}, clock=clock)
    assert lim.reserve_all((("a/x", 10), ("b/y", 20), ("c/z", 5))) is None
    assert clock.reads == 1
    assert lim.counts("a/x") == counts(1, 10) and lim.counts("b/y") == counts(1, 20)
    with pytest.raises(ValueError, match="no limits for model 'c/z'"):  # admitted and counted nowhere
        lim.counts("c/z")
    assert lim.reserve_all([["a/x", 5], ["b/y", 0]], batch=True) is None  # lists read as tuples
    assert lim.counts("a/x") == counts(2, 15, 1, 5) and lim.counts("b/y") == counts(2, 20, 1, 0)
    reads = clock.reads
    assert lim.reserve_all((("c/z", 5), ("d/w", 1))) is None  # no close held and no window: no clock read
    assert clock.reads == reads
    clock.now = 65.0  # each pair is a reservation of its own, pruned with its window
    assert lim.counts("a/x") == counts() and lim.counts("b/y") == counts()


def test_a_refusal_counts_nothing_for_any_pair_and_is_the_one_the_calls_in_turn_meet():
    limits = {"a/x": {"rpm_limit": 5, "tpm_limit": 50}, "b/y": {"rpm_limit": 1}}
    lim, twin = limiter(limits), limiter(limits)
    for each in (lim, twin):
        each.reserve("b/y", 0)
    whole = refused(lim.reserve_all, (("a/x", 7), ("b/y", 3)))
    assert lim.counts("a/x") == counts() and lim.counts("b/y") == counts(1)
    twin.reserve("a/x", 7)  # the calls in turn: the first is counted before the second is refused
    in_turn = refused(twin.reserve, "b/y", 3)
    assert twin.counts("a/x") == counts(1, 7)
    assert fields(whole) == fields(in_turn) == (
        "b/y", "rpm_limit", False, 1, 1.0, None, "'b/y' would pass the rpm_limit: 1 used of 1.0 in the window")
    # the first pair refused: the later ones are never checked
    first = refused(lim.reserve_all, (("a/x", 51), ("b/y", 0)))
    assert fields(first)[:5] == ("a/x", "tpm_limit", False, 0, 50.0)
    assert lim.counts("a/x") == counts() and lim.counts("b/y") == counts(1)


def test_two_pairs_of_one_window_count_twice_and_are_refused_whole_at_the_limit():
    lim = limiter({"a/x": {"rpm_limit": 3, "tpm_limit": 100}})
    lim.reserve_all((("a/x", 30), ("a/x", 40)))
    assert lim.counts("a/x") == counts(2, 70)
    # the second request would be the window's fourth: its check reads 2 counted plus the first pair's 1
    late = refused(lim.reserve_all, (("a/x", 10), ("a/x", 10)))
    assert fields(late)[:5] == ("a/x", "rpm_limit", False, 3, 3.0)
    assert lim.counts("a/x") == counts(2, 70)
    tokens = limiter({"a/x": {"tpm_limit": 100}})
    over = refused(tokens.reserve_all, (("a/x", 60), ("a/x", 41)))
    assert fields(over)[:5] == ("a/x", "tpm_limit", False, 60, 100.0)
    assert tokens.counts("a/x") == counts()
    tokens.reserve_all((("a/x", 60), ("a/x", 40)))  # exactly at the limit
    assert tokens.counts("a/x") == counts(2, 100)


def test_a_variant_and_its_base_count_in_one_window():
    base = Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=3)
    high = dataclasses.replace(base, id="v/a@high", variant=Variant("high"))
    lim = RateLimiter.from_registry(Registry([base, high]), clock=Clock())
    lim.reserve_all((("v/a", 1), ("v/a@high", 2)))
    assert lim.counts("v/a") == lim.counts("v/a@high") == counts(2, 3)
    late = refused(lim.reserve_all, (("v/a@high", 0), ("v/a", 0)))
    assert fields(late)[:5] == ("v/a", "rpm_limit", False, 3, 3.0)
    assert lim.counts("v/a") == counts(2, 3)


def test_a_closed_model_refuses_its_pair_before_any_window_check_and_counts_nothing():
    clock = Clock()
    lim = limiter({"a/x": {"rpm_limit": 5}, "b/y": {"rpm_limit": 5}}, clock=clock)
    lim.close("b/y", 10)
    shut = refused(lim.reserve_all, (("a/x", 1), ("b/y", 1)))
    assert fields(shut) == ("b/y", "closed", False, None, None, 10.0,
                            "'b/y' is closed until 10.0 on the limiter's clock")
    assert lim.counts("a/x") == counts() and lim.counts("b/y") == counts()
    lim.close("c/z", 10)  # a model with no window closes too, and with a close held the clock is read
    assert refused(lim.reserve_all, (("c/z", 0),)).limit == "closed"
    clock.now = 10.0
    lim.reserve_all((("a/x", 1), ("b/y", 1), ("c/z", 0)))
    assert lim.counts("a/x") == lim.counts("b/y") == counts(1, 1)


def test_batch_pairs_take_the_batch_share_with_the_earlier_batch_pairs_added():
    lim = limiter({"a/x": {"rpm_limit": 4, "tpm_limit": 1000}}, batch_share=0.5)
    share = refused(lim.reserve_all, (("a/x", 0), ("a/x", 0), ("a/x", 0)), batch=True)
    assert fields(share)[:5] == ("a/x", "rpm_limit", True, 2, 2.0)
    assert lim.counts("a/x") == counts()
    lim.reserve_all((("a/x", 100), ("a/x", 200)), batch=True)
    assert lim.counts("a/x") == counts(2, 300, 2, 300)
    lim.reserve_all((("a/x", 0), ("a/x", 0)))  # online pairs take the rest
    assert fields(refused(lim.reserve_all, (("a/x", 0),)))[:5] == ("a/x", "rpm_limit", False, 4, 4.0)
    assert lim.counts("a/x") == counts(4, 300, 2, 300)


SHAPE = "reservations must be a non-empty list or tuple of (model, tokens) pairs, got "
PAIR = "each reservation must be a (model, tokens) pair, got "


@pytest.mark.parametrize("reservations, batch, message", [
    ([], False, SHAPE + "[]"),
    ((), False, SHAPE + "()"),
    ("a/x", False, SHAPE + "'a/x'"),
    (None, False, SHAPE + "None"),
    ({"a/x": 1}, False, SHAPE + "{'a/x': 1}"),
    ([("a/x",)], False, PAIR + "('a/x',)"),
    ([("a/x", 1, 2)], False, PAIR + "('a/x', 1, 2)"),
    (["ab"], False, PAIR + "'ab'"),
    ([("a/x", 1), None], False, PAIR + "None"),
    ([(1, 2)], False, "model must be a str, got 1"),
    ([("a/x", -1)], False, "tokens must be an int >= 0, got -1"),
    ([("a/x", True)], False, "tokens must be an int >= 0, got True"),
    ([("a/x", 1.0)], False, "tokens must be an int >= 0, got 1.0"),
    ([("a/x", 1)], "yes", "batch must be a bool, got 'yes'"),
    ([("a/x", 1)], 1, "batch must be a bool, got 1"),
    ([("a/x", -1)], "yes", "tokens must be an int >= 0, got -1"),  # the pairs before batch
    ([("a/x", -1), (2, 0)], False, "tokens must be an int >= 0, got -1"),  # in the pairs' order
], ids=lambda v: repr(v)[:24])
def test_the_checks_and_their_messages_come_before_any_count_is_read(reservations, batch, message):
    clock = Clock()
    lim = limiter({"a/x": {"rpm_limit": 1}}, clock=clock)
    with pytest.raises(ValueError) as caught:
        lim.reserve_all(reservations, batch=batch)
    assert str(caught.value) == message
    assert clock.reads == 0
    assert lim.counts("a/x") == counts()


def test_reserve_keeps_its_checks_messages_and_counts():
    for args, message in ((("a/x", -1), "tokens must be an int >= 0, got -1"), ((3, 0), "model must be a str, got 3")):
        with pytest.raises(ValueError) as caught:
            limiter({"a/x": {"rpm_limit": 1}}).reserve(*args)
        assert str(caught.value) == message
    with pytest.raises(ValueError, match="batch must be a bool, got None"):
        limiter({"a/x": {"rpm_limit": 1}}).reserve("a/x", 0, batch=None)
    one, many = limiter({"a/x": {"rpm_limit": 2}}), limiter({"a/x": {"rpm_limit": 2}})
    one.reserve("a/x", 5, batch=True)
    many.reserve_all((("a/x", 5),), batch=True)
    assert one.counts("a/x") == many.counts("a/x") == counts(1, 5, 1, 5)
    assert fields(refused(one.reserve, "a/x", 0, batch=True)) == fields(
        refused(many.reserve_all, (("a/x", 0),), batch=True))
    assert list(inspect.signature(RateLimiter.reserve_all).parameters) == ["self", "reservations", "batch"]
    assert inspect.signature(RateLimiter.reserve_all).parameters["batch"].kind is inspect.Parameter.KEYWORD_ONLY


# --- 7 v1.816: a pair reserves both sides or neither ------------------------------------------------------------------

def test_a_refused_leaf_leaves_its_roots_window_as_it_was():
    lim = limiter({"r/strong": {"rpm_limit": 100}, "l/cheap": {"rpm_limit": 1}})
    lim.reserve("l/cheap", 0)
    ex, monitor = executor(lim)
    calls = []
    result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls))
    assert result.model == SECOND and calls == [("r/strong", "l/mid", MESSAGES)]
    # v1.815 counted the refused pair's root too, 2 requests here
    assert lim.counts("r/strong") == counts(1, SIDE) and lim.counts("l/cheap") == counts(1)
    [record] = monitor.records
    assert record["throttled"] is True and record["throttle_moves"] == [move(FIRST, "l/cheap")]


def test_a_hand_off_given_a_harness_leaves_a_refused_leafs_root_as_it_was():
    lim = limiter({"r/strong": {"rpm_limit": 100}, "l/cheap": {"rpm_limit": 1}})
    lim.reserve("l/cheap", 0)
    ex, monitor = executor(lim, router(solo=False))
    calls = []
    result = ex.call_delegated(decide(), BRIEF, harness=harness(calls))
    assert result.model == SECOND and calls == [("r/strong", "l/mid", BRIEF)]
    assert lim.counts("r/strong") == counts(1, SIDE)
    assert monitor.records[-1]["throttle_moves"] == [move(FIRST, "l/cheap")]


def test_consecutive_pairs_that_share_a_root_count_it_once_per_pair_run():
    lim = limiter({"r/strong": {"rpm_limit": 3}, "l/cheap": {"rpm_limit": 1}})
    lim.reserve("l/cheap", 0)  # a saturated leaf
    ex, _ = executor(lim)
    calls = []
    assert [ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls)).model for _ in range(3)] == [SECOND] * 3
    # at v1.815 each refused r/strong+l/cheap counted r/strong too, so the second call met r/strong's limit
    assert lim.counts("r/strong") == counts(3, 3 * SIDE) and len(calls) == 3


def test_a_pair_of_one_model_is_counted_twice_and_refused_whole_at_the_limit():
    route = router(pairs={("r/strong", "r/strong"): 40})
    lim = limiter({"r/strong": {"rpm_limit": 3}})
    ex, monitor = executor(lim, route)
    calls = []
    assert ex.call_pair("t", ["r/strong"], ["r/strong"], MESSAGES, harness(calls)).model == ONE
    assert lim.counts("r/strong") == counts(2, 2 * SIDE)
    late = refused(ex.call_pair, "t", ["r/strong"], ["r/strong"], MESSAGES, harness(calls))
    assert fields(late)[:5] == ("r/strong", "rpm_limit", False, 3, 3.0)
    assert late.throttle_moves == (move(ONE, "r/strong"),) and late.attempts == () and len(calls) == 1
    assert lim.counts("r/strong") == counts(2, 2 * SIDE)  # v1.815 counted its root: 3 requests
    assert [r.get("throttle_event") for r in monitor.records] == [None, "refused"]


class Spy(RateLimiter):
    """Logs each call of either method, then runs it."""

    def __init__(self, limits, events):
        super().__init__(limits)
        self.events = events

    def reserve(self, model, tokens, *, batch=False):
        self.events.append(("reserve", model, tokens, batch))
        return super().reserve(model, tokens, batch=batch)

    def reserve_all(self, reservations, *, batch=False):
        self.events.append(("reserve_all", tuple(tuple(pair) for pair in reservations), batch))
        return super().reserve_all(reservations, batch=batch)


@pytest.mark.parametrize("batchable", [False, True], ids=["online", "batch"])
def test_each_pair_makes_one_reserve_all_call_and_no_reserve_call(batchable):
    events = []
    spy = Spy({model: {"rpm_limit": 100} for model in ROOTS + LEAVES}, events)
    ex, _ = executor(spy, router(batchable=batchable))
    assert ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness([], {FIRST: "outage"})).model == SECOND
    assert events == [("reserve_all", (("r/strong", SIDE), ("l/cheap", SIDE)), batchable),
                      ("reserve_all", (("r/strong", SIDE), ("l/mid", SIDE)), batchable)]


def test_the_records_with_no_limiter_and_with_one_that_refuses_nothing_are_equal():
    logs = []
    for lim in (None, limiter({model: {"rpm_limit": 100} for model in ROOTS + LEAVES})):
        ex, monitor = executor(lim)
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness([], {FIRST: "outage"}))
        ex.call_delegated(decide(), BRIEF, harness=harness([]))
        logs.append(monitor.records)
    assert logs[0] == logs[1] and len(logs[0]) == 3


# --- 7 v1.816: the docstrings -----------------------------------------------------------------------------------------

def _doc(obj):
    return " ".join(inspect.getdoc(obj).split())


def test_the_docstrings_name_reserve_all():
    assert _doc(Executor).count("reserves its root and then its leaf at the side sizes its ledger hold reads, from "
                                "v1.816 both or neither in one :meth:`RateLimiter.reserve_all`;") == 1
    assert _doc(Executor.call_pair).count(
        "From v1.816 both sides reserve in one :meth:`RateLimiter.reserve_all`, so a refused pair counts nothing in "
        "either window (DESIGN 7 v1.816).") == 1
    assert _doc(RateLimiter).count(":meth:`reserve_all` reserves several models at once, all or none, as a pair's "
                                   "root and leaf need (4.6 v1.816).") == 1
    assert _doc(RateLimiter.reserve_all).startswith("Reserve each ``(model, tokens)`` pair of ``reservations``")


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------------

def test_design_4_6_and_7_state_v1_816_and_v1_799_is_restated():
    design = DESIGN.read_text(encoding="utf-8")
    # from v1.1195 (row RL1): 4.6 up to v1.1195's block, which follows v1.873's sub-bullet and ends 4.6
    four6 = design[design.index("### 4.6 Budgets"):design.index("\n- v1.1195 a `RateLimiter` key ")]
    [b46] = [x for x in four6.split("\n") if x.startswith("  - v1.816 ")]
    assert four6.rstrip("\n").split("\n")[-2] == b46  # it ended 4.6 until v1.873 (row BUDGET7a)
    assert b46.startswith("  - v1.816 several models at once (row BUDGET5, review iter-693 should-fix 2; 7 v1.816): ")
    for said in ("`.reserve_all(reservations, *, batch=False) -> None`",
                 "`reservations must be a non-empty list or tuple of (model, tokens) pairs, got <value>`",
                 "`each reservation must be a (model, tokens) pair, got <value>`",
                 "Under the one lock it reads `now = clock()` once, and none when no close is held and no model it "
                 "names has a window",
                 "its close first (v1.811), then its window's four checks",
                 "so a root and a leaf of one model or of one `base_id` (v1.789) are counted twice",
                 "The first check that fails raises the `RateLimited` that `.reserve` called on each pair in turn at "
                 "`now` would raise",
                 "and counts nothing for any pair",
                 "`.reserve` keeps its checks, messages and counts"):
        assert b46.count(said) == 1, said
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    lines = seven.rstrip("\n").split("\n")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # one further from the end of 7 from v1.873 (row BUDGET7a), whose sub-bullet follows v1.821's
    # forty-one further from the end of 7 from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3,
    # DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10),
    # whose bullets and sub-bullets end it
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    b7 = lines[-62]  # it ended 7 until v1.818 (row BUDGET6), whose sub-bullet follows it
    assert b7.startswith("  - v1.816 a pair reserves both sides or neither (row BUDGET5, review iter-693 should-fix "
                         "2; 4.6 v1.816): ")
    for said in ("`rate_limiter.reserve_all(((root, root_tokens), (leaf, leaf_tokens)), batch=task.batchable)`",
                 "so a refused pair counts nothing in either window",
                 # restated at v1.817 (row T97), where it said "and only the windows differ"
                 "so its throttle move, every record, the raised `RateLimited` and every later move are v1.799's; "
                 "what differs is the windows and the limiter's clock",
                 "are counted twice when admitted, as at v1.799, and refused whole when the second would pass a limit",
                 "A `RateLimiter` subclass that overrides `.reserve` alone no longer sees a pair's reservations",
                 "keeps its v1.815 bytes",
                 "Tests (tests/test_pair_reserve_all.py)"):
        assert b7.count(said) == 1, said
    [b799] = [x for x in lines if x.startswith("  - v1.799 pairs under a rate limiter ")]
    assert b799.count("`rate_limiter.reserve(side, tokens, batch=task.batchable)` (from v1.816 both in one "
                      "`rate_limiter.reserve_all`, below; restated at v1.816, row BUDGET5)") == 1
    assert b799.count("the executor errs toward refusing. This holds to v1.815: from v1.816 a refused pair counts "
                      "nothing (below; restated at v1.816, row BUDGET5).") == 1
    for bullet in (b46, b7, b799):
        assert len(bullet.encode("utf-8")) <= 6_000 and bullet.isascii()


def test_the_changelog_holds_v1_816_and_its_clause_left_the_status_line():
    # named test_the_changelog_and_the_status_line_hold_v1_816 until v1.821 (row T100), whose clause pushed
    # v1.816's out of the line
    # one further from the end from v1.820 (row DOC67), whose CHANGELOG line ends the file
    # one further from the end from v1.819 (row T99), whose CHANGELOG line ends the file
    # one further from the end from v1.818 (row BUDGET6), whose CHANGELOG line ends the file
    # named test_the_changelog_ends_with_v1_816_and_the_status_line_leads_with_it until v1.817 (row T97), whose
    # CHANGELOG line follows it and whose Status clause leads
    # one further from the end from v1.817 (row T97), whose CHANGELOG line ends the file
    # one further from the end from v1.821 (row T100), whose CHANGELOG line ends the file
    # one further from the end from v1.822 (row E28a), whose CHANGELOG line ends the file
    # one further from the end from v1.823 (row T101), whose CHANGELOG line ends the file
    # one further from the end from v1.824 (row E28b), whose CHANGELOG line ends the file
    # one further from the end from v1.825 (row E28c), whose CHANGELOG line ends the file
    # one further from the end from v1.826 (row DOC68), whose CHANGELOG line ends the file
    # one further from the end from v1.827 (row DOC69a), whose CHANGELOG line ends the file
    # one further from the end from v1.828 (row DOC69b), whose CHANGELOG line ends the file
    # one further from the end from v1.829 (row DOC69c), whose CHANGELOG line ends the file
    # one further from the end from v1.830 (row T102), whose CHANGELOG line ends the file
    # one further from the end from v1.831 (row T103), whose CHANGELOG line ends the file
    # one further from the end from v1.832 (row E28d), whose CHANGELOG line ends the file
    # one further from the end from v1.833 (row CI39), whose CHANGELOG line ends the file
    # one further from the end from v1.834 (row T104), whose CHANGELOG line ends the file
    # one further from the end from v1.835 (row T105), whose CHANGELOG line ends the file
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-389]
    assert line.startswith("- v1.816 (2026-12-05): spec, code and tests (4.6, 7, row BUDGET5). "
                           "`RateLimiter.reserve_all(reservations, *, batch=False)` reserves several models")
    assert len(line.encode("utf-8")) <= 600 and line.isascii()
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    # its clause was the line's last from v1.820 (row DOC67) and left it at v1.821 (row T100)
    assert "; v1.816, " not in status and "(row BUDGET5)" not in status
    assert status.count("; v1.") == 4 and "; v1.812, " not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
