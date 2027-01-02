"""DESIGN 4.6 and 7 v1.817 (row T97, review iter-718 should-fix 1 to 4, nits 2 and 3): pins of v1.816's lock and
ended close, a variant pair and a generator, and the words v1.817 restates.

v1.816's `RateLimiter.reserve_all` reads the clock, checks and counts under the limiter's one lock, which no test held
it to: the first test below gives the limiter a clock and windows that fail when read or written without the lock
held, so a count, a prune or the clock read moved outside it fails. A close that has ended by `now` is ended by the
pair that names it even when a later pair is refused, as the calls in turn end it (the 4.6 v1.817 sentence); a limiter
that holds no close reads no clock for a model with no window (4.6 v1.811), which is how the second test sees the close
gone. Nit 2: a variant and its base as a pair's root and leaf through `.call_pair` under `from_registry`, and a
generator refused as `reservations`. Tests and docs only: no package module changes at v1.817.
"""

import ast
import collections
import dataclasses
from pathlib import Path

import pytest

from model_routing import Model, RateLimiter, Registry, Variant
from test_call_pair import MESSAGES, harness
from test_pair_reserve_all import PAIR, SHAPE, SIDE, Clock, counts, executor, fields, limiter, move, refused
from test_select_pair import router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"


# --- should-fix 3: the clock read, the checks and the counts are under the one lock --------------------------------

class LockedClock(Clock):
    """Fails when read without its limiter's lock held."""

    limiter = None

    def __call__(self):
        assert self.limiter._lock.locked(), "the limiter's clock was read without its lock held"
        return super().__call__()


class GuardedWindow(collections.deque):
    """A window whose counts and prunes fail without the lock held."""

    lock = None

    def append(self, item):
        assert self.lock.locked(), "a reservation was counted without the lock held"
        return super().append(item)

    def popleft(self):
        assert self.lock.locked(), "a window was pruned without the lock held"
        return super().popleft()


class GuardedSums(list):
    """A window's running sums, which fail when written without the lock held."""

    lock = None

    def __setitem__(self, index, value):
        assert self.lock.locked(), "a running sum was written without the lock held"
        return super().__setitem__(index, value)


def guarded(limits, batch_share=0.5):
    clock = LockedClock()
    lim = RateLimiter(limits, batch_share=batch_share, clock=clock)
    clock.limiter = lim
    for key in list(lim._window):
        window, sums = GuardedWindow(lim._window[key]), GuardedSums(lim._sums[key])
        window.lock = sums.lock = lim._lock
        lim._window[key], lim._sums[key] = window, sums
    return lim, clock


def test_the_clock_read_the_checks_and_the_counts_are_under_the_one_lock():
    lim, clock = guarded({"a/x": {"rpm_limit": 3, "tpm_limit": 100}, "b/y": {"rpm_limit": 1}})
    lim.reserve_all((("a/x", 10), ("b/y", 20)))  # each pair counted under the lock
    assert clock.reads == 1
    assert len(lim._window["a/x"]) == len(lim._window["b/y"]) == 1
    late = refused(lim.reserve_all, (("a/x", 1), ("b/y", 1)))  # b/y is full: checked under the lock, nothing counted
    assert fields(late)[:5] == ("b/y", "rpm_limit", False, 1, 1.0) and clock.reads == 2
    lim.reserve("a/x", 5, batch=True)  # .reserve runs on the same check, a batch one writing every sum
    assert lim.counts("a/x") == counts(2, 15, 1, 5) and lim.counts("b/y") == counts(1, 20)
    clock.now = 60.0  # every reservation leaves the window: each prune and sum under the lock
    lim.reserve_all((("a/x", 1), ("b/y", 1)))
    assert lim.counts("a/x") == lim.counts("b/y") == counts(1, 1)
    assert all(type(lim._window[k]) is GuardedWindow and type(lim._sums[k]) is GuardedSums for k in ("a/x", "b/y"))
    assert not lim._lock.locked()


def test_the_guards_fail_on_a_count_or_a_clock_read_without_the_lock():
    lim, clock = guarded({"a/x": {"rpm_limit": 3}})
    with pytest.raises(AssertionError, match="counted without the lock held"):
        lim._window["a/x"].append((0.0, 1, False))
    with pytest.raises(AssertionError, match="running sum was written without the lock held"):
        lim._sums["a/x"][0] = 1
    with pytest.raises(AssertionError, match="clock was read without its lock held"):
        clock()
    assert lim.counts("a/x") == counts()


# --- should-fix 4: an ended close is ended by its pair even when a later pair is refused ----------------------------

def ended(clock):
    """A limiter whose b/y window is full and whose close of a/x, a model with no window, ended at 10."""
    lim = limiter({"b/y": {"rpm_limit": 1}}, clock=clock)
    lim.close("a/x", 10)
    lim.reserve("b/y", 0)
    clock.now = 10.0
    return lim


def test_an_ended_close_is_ended_by_its_pair_even_when_a_later_pair_is_refused():
    clock, twin_clock = Clock(), Clock()
    lim, twin = ended(clock), ended(twin_clock)
    whole = refused(lim.reserve_all, (("a/x", 0), ("b/y", 0)))
    twin.reserve("a/x", 0)  # the calls in turn: the first ends the close, the second is refused
    in_turn = refused(twin.reserve, "b/y", 0)
    assert fields(whole) == fields(in_turn)
    assert lim._closed == twin._closed == {}
    # with no close held, a reservation of a model with no window reads no clock (4.6 v1.811)
    for each, each_clock in ((lim, clock), (twin, twin_clock)):
        reads = each_clock.reads
        each.reserve_all((("a/x", 0),))
        assert each_clock.reads == reads
    assert lim.counts("b/y") == twin.counts("b/y") == counts(1)


def test_a_pair_after_the_refused_one_is_never_checked_so_its_ended_close_stays():
    clock = Clock()
    lim = ended(clock)
    refused(lim.reserve_all, (("b/y", 0), ("a/x", 0)))
    assert list(lim._closed) == ["a/x"]  # as the calls in turn: the refusal of b/y ends the call before a/x
    reads = clock.reads
    lim.reserve_all((("a/x", 0),))  # the next reservation of a/x reads the clock and ends it
    assert clock.reads == reads + 1 and lim._closed == {}


# --- nit 2: a variant pair through .call_pair, and a generator -------------------------------------------------------

def test_a_variant_and_its_base_as_a_pairs_root_and_leaf_count_in_one_window_through_call_pair():
    base = Model("r/strong", "strong", 10.0, 30.0, 100_000, rpm_limit=3)
    high = dataclasses.replace(base, id="r/strong@high", variant=Variant("high"))
    reg = Registry([base, high])
    lim = RateLimiter.from_registry(reg, clock=Clock())
    ex, monitor = executor(lim, router(pairs={("r/strong", "r/strong@high"): 40}, reg=reg, solo=False))
    pair, calls = "r/strong+r/strong@high", []
    assert ex.call_pair("t", ["r/strong"], ["r/strong@high"], MESSAGES, harness(calls)).model == pair
    assert lim.counts("r/strong") == lim.counts("r/strong@high") == counts(2, 2 * SIDE)
    # the leaf's check reads the base's 2 requests plus the root's 1: the pair is refused whole
    late = refused(ex.call_pair, "t", ["r/strong"], ["r/strong@high"], MESSAGES, harness(calls))
    assert fields(late)[:5] == ("r/strong@high", "rpm_limit", False, 3, 3.0)
    assert late.throttle_moves == (move(pair, "r/strong@high"),) and late.attempts == () and len(calls) == 1
    assert lim.counts("r/strong") == counts(2, 2 * SIDE)
    assert [r.get("throttle_event") for r in monitor.records] == [None, "refused"]


def test_a_generator_is_refused_as_reservations_or_as_a_pair_before_any_count_is_read():
    clock = Clock()
    lim = limiter({"a/x": {"rpm_limit": 1}}, clock=clock)
    pairs = (pair for pair in [("a/x", 1)])
    with pytest.raises(ValueError) as caught:
        lim.reserve_all(pairs)
    assert str(caught.value) == SHAPE + repr(pairs)
    assert next(pairs) == ("a/x", 1)  # never read
    one = (x for x in ("a/x", 1))
    with pytest.raises(ValueError) as caught:
        lim.reserve_all([one])
    assert str(caught.value) == PAIR + repr(one)
    assert clock.reads == 0 and lim.counts("a/x") == counts()


# --- should-fix 1 and 2, the 4.6 sentence, and the spec, CHANGELOG and Status lines -------------------------------

def _sections():
    design = DESIGN.read_text(encoding="utf-8")
    four6 = design[design.index("### 4.6 Budgets"):design.index("### 4.7 Promotion checks")].split("\n")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")].split("\n")
    return design, four6, seven


def test_design_7_restates_v1_799s_tests_clause_and_v1_816s_clock():
    design, _, seven = _sections()
    [b799] = [x for x in seven if x.startswith("  - v1.799 pairs under a rate limiter ")]
    assert b799.count("a refused leaf making no hold or harness call, its root's reservation left in its window to "
                      "v1.815 and from v1.816 only the next pair run's root counted "
                      "(`test_a_refused_leaf_makes_no_hold_or_harness_call`; restated at v1.817, row T97);") == 1
    assert "a refused leaf leaving its root's reservation, with no hold or harness call" not in design
    [b7] = [x for x in seven if x.startswith("  - v1.816 a pair reserves both sides or neither ")]
    assert b7.count("every later move are v1.799's; what differs is the windows and the limiter's clock, read once "
                    "for the pair where v1.799 read it once for each side, so both sides are checked and counted at "
                    "one `now` (4.6 v1.816 says when it is not read; restated at v1.817, row T97).") == 1
    assert "and only the windows differ" not in design
    for bullet in (b799, b7):
        assert bullet.isascii() and len(bullet.encode("utf-8")) <= 6_000


def test_the_test_v1_799s_clause_names_is_defined_and_asserts_the_root_count_one():
    tree = ast.parse((ROOT / "tests" / "test_pair_rate_limits.py").read_text(encoding="utf-8"))
    [fn] = [n for n in tree.body if isinstance(n, ast.FunctionDef)
            and n.name == "test_a_refused_leaf_makes_no_hold_or_harness_call"]
    assert "lim.counts('r/strong')['requests'] == 1" in ast.unparse(fn)


def test_design_4_6_v1_816_says_an_ended_close_is_ended_by_its_pair():
    _, four6, _ = _sections()
    [b46] = [x for x in four6 if x.startswith("  - v1.816 several models at once ")]
    said = ("and a model `limits` lacks is counted nowhere. A pair whose model's close has ended by `now` ends it as "
            "v1.811's first reservation does, even when a later pair is refused, as the calls in turn would; ending a "
            "close counts nothing (added at v1.817, row T97). `.reserve` keeps its checks")
    assert b46.count(said) == 1
    # it ended 4.6 until v1.873 (row BUDGET7a); from v1.1195 (row RL1) v1.1195's block of ten lines ends 4.6, and
    # from v1.1199 (row RL2) v1.1199's block of ten lines follows it and ends 4.6
    assert [x for x in four6 if x.strip()][-22] == b46
    assert b46.isascii() and len(b46.encode("utf-8")) <= 6_000


def test_the_changelog_holds_v1_817_and_its_clause_left_the_status_line():
    # named test_the_changelog_and_the_status_line_hold_v1_817 until v1.822 (row E28a), whose clause pushed
    # v1.817's out of the line
    # one further from the end from v1.820 (row DOC67), whose CHANGELOG line ends the file
    # one further from the end from v1.819 (row T99), whose CHANGELOG line ends the file
    # named test_the_changelog_ends_with_v1_817_and_the_status_line_leads_with_it until v1.818 (row BUDGET6), whose
    # CHANGELOG line follows it and whose Status clause leads
    # one further from the end from v1.818 (row BUDGET6), whose CHANGELOG line ends the file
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
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-386]
    assert line.startswith("- v1.817 (2026-12-05): docs and tests (4.6, 7, row T97, review iter-718 should-fix 1 to "
                           "4, nits 2 and 3). ")
    assert "No code behaviour, README transcript or evidence file changes." in line
    assert len(line.encode("utf-8")) <= 600 and line.isascii()
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    # its clause was the line's last from v1.821 (row T100) and left it at v1.822 (row E28a)
    assert "; v1.817, " not in status and "(row T97)" not in status
    assert status.count("; v1.") == 4 and "; v1.813, " not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")


def test_the_lines_of_this_file_and_the_v1_816_file_are_at_most_120_columns():
    for name in ("test_reserve_all_pins.py", "test_pair_reserve_all.py"):
        rows = (ROOT / "tests" / name).read_text(encoding="utf-8").split("\n")
        assert max(len(row) for row in rows) <= 120, name
