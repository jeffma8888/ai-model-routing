"""DESIGN 7 v1.900 (row DEADLINE6, part DEADLINE6b): `.call_pair` passes a harness the time left.

On a `.call_pair` with a `deadline_s` (v1.899), each harness call takes its time left, `deadline_s` less the time
since the call's first read, at the clock read the pair already makes right before its harness call for its latency,
and passes it as `time_left_s` only when the harness's signature names that keyword in a place its three or four
positional arguments leave free. A time left at or below 0 makes no harness call: the attempt is `error`. A time left
that is not finite passes no keyword. Without a deadline no signature is read and every call is as at v1.899. The
fixture is DEL1a's (tests/test_select_pair.py), whose cost-effective route is r/strong+l/cheap, r/strong+l/mid and
r/good+l/dear; with a ticking clock the call's read is 0, and each pair's are its deadline read, its start read and
its latency read. Committed ahead of the code (v1.900 red commit): on v1.899 a pair call passes no time left, so every
test that reads one, or a harness call not made, fails, and so does the docstring test. From row T139 (review
iter-825 should-fix 3, tests only) the file also holds, under a `RateLimiter` with each side's rpm and tpm set, that
a pair reached with no time left keeps its reservation of both sides, as one whose harness raised `ProviderError`
keeps it (7 v1.900's Stated limits), and that a next call meets it; those tests pass from v1.900.
"""

import inspect
import itertools
import json
import math
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetLedger, Executor, FakeProvider, Monitor, ProviderError,
                           RateLimiter)
from model_routing import executor as executor_module
from test_call_delegated_pair import BRIEF, decide as pair_decide, executor as pair_executor
from test_call_pair import FIRST, MESSAGES, SIDES, TS, harness
from test_executor_deadline import Reads, Ticking
from test_select_pair import LEAVES, ROOTS, router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
# from v1.904 (row DEADLINE8)
S904 = "; from v1.904 a shadow run on the caller's thread passes it, v1.904; pointer added at v1.904, row DEADLINE8"
NO_DASH = ("\u2013", "\u2014")
SECOND, THIRD = "r/strong+l/mid", "r/good+l/dear"
ROUTE = (FIRST, SECOND, THIRD)
NONE_LEFT = "ProviderError: deadline of 2.0 s reached before the harness call"
POINTER = "; pointer added at v1.900, row DEADLINE6b"


class _Absent:
    def __repr__(self):
        return "ABSENT"


ABSENT = _Absent()  # the default of each harness's time_left_s: the call passed none


def _answer(root, leaf, script):
    step = (script or {}).get(f"{root}+{leaf}")
    if step == "outage":
        raise ProviderError("outage")
    return {"text": step or "answer", **SIDES}


def keyword_only(got, script=None):
    def run(root, leaf, messages, *, time_left_s=ABSENT):
        got.append((f"{root}+{leaf}", time_left_s))
        return _answer(root, leaf, script)
    return run


def fourth_place(got, script=None):
    def run(root, leaf, messages, time_left_s=ABSENT):
        got.append((f"{root}+{leaf}", time_left_s))
        return _answer(root, leaf, script)
    return run


def positional_only(got, script=None):
    def run(root, leaf, messages, time_left_s=ABSENT, /):
        got.append((f"{root}+{leaf}", time_left_s))
        return _answer(root, leaf, script)
    return run


def star(got, script=None):
    def run(root, leaf, messages, *time_left_s):
        got.append((f"{root}+{leaf}", time_left_s or ABSENT))
        return _answer(root, leaf, script)
    return run


def star_star(got, script=None):
    def run(root, leaf, messages, **time_left_s):
        got.append((f"{root}+{leaf}", time_left_s or ABSENT))
        return _answer(root, leaf, script)
    return run


def kwargs_alone(got, script=None):
    def run(root, leaf, messages, **kwargs):
        got.append((f"{root}+{leaf}", kwargs.get("time_left_s", ABSENT)))
        return _answer(root, leaf, script)
    return run


class Unreadable:
    """A harness whose signature ``inspect.signature`` cannot read: it raises ``error``."""

    def __init__(self, got, error, script=None):
        self.got, self.error, self.script = got, error, script

    @property
    def __signature__(self):
        raise self.error

    def __call__(self, root, leaf, messages, **kwargs):
        self.got.append((f"{root}+{leaf}", kwargs.get("time_left_s", ABSENT)))
        return _answer(root, leaf, self.script)


def _executor(clock, ledger=None, limiter=None):
    ids, monitor = itertools.count(), Monitor()
    ex = Executor(router(), FakeProvider({}), monitor=monitor, clock=clock, now=lambda: TS,
                  id_factory=lambda: f"call-{next(ids)}", ledger=ledger, rate_limiter=limiter)
    return ex, monitor


def _json(records):
    return [json.dumps(record, sort_keys=True) for record in records]


OUTAGE = {FIRST: "outage"}


# --- the time left reaches the harness -----------------------------------------------------------------------------

def test_the_first_pair_and_the_next_one_after_a_failure_get_their_time_left():
    # reads: 0 the call's; 1, 2 and 3 the first pair's (2 its start: 10 - 2); 4, 5 and 6 the second's (10 - 5)
    clock, got = Ticking(), []
    ex, monitor = _executor(clock)
    result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, keyword_only(got, OUTAGE), deadline_s=10.0)
    assert result.model == SECOND and result.text == "answer"
    assert got == [(FIRST, 8.0), (SECOND, 5.0)] and clock.reads == 7


def test_an_int_deadline_passes_a_float():
    got = []
    ex, _ = _executor(Ticking())
    ex.call_pair("t", ROOTS, LEAVES, MESSAGES, keyword_only(got), deadline_s=10)
    assert got == [(FIRST, 8.0)] and type(got[0][1]) is float


def test_under_harness_reserves_the_keyword_follows_reserve():
    got = []

    def run(root, leaf, messages, reserve, time_left_s=ABSENT):
        got.append((f"{root}+{leaf}", callable(reserve), time_left_s))
        reserve(root, 10)
        return _answer(root, leaf, None)
    ex, _ = _executor(Ticking())
    assert ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True, deadline_s=10.0).model == FIRST
    assert got == [(FIRST, True, 8.0)]


# --- the signature kinds -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind, lefts", [(keyword_only, [8.0, 5.0]), (fourth_place, [8.0, 5.0]),
                                         (positional_only, [ABSENT, ABSENT]), (star, [ABSENT, ABSENT]),
                                         (star_star, [ABSENT, ABSENT]), (kwargs_alone, [ABSENT, ABSENT])],
                         ids=["keyword-only", "fourth-place", "positional-only", "star", "star-star", "kwargs-alone"])
def test_only_a_time_left_s_a_keyword_can_pass_is_given_one(kind, lefts):
    clock, got = Ticking(), []
    ex, _ = _executor(clock)
    assert ex.call_pair("t", ROOTS, LEAVES, MESSAGES, kind(got, OUTAGE), deadline_s=10.0).model == SECOND
    assert [left for _, left in got] == lefts and clock.reads == 7


def test_a_time_left_s_the_positional_arguments_fill_is_given_none():
    # under harness_reserves=True the fourth place is reserve's, so a time_left_s there gets the handle, no keyword
    got = []

    def run(root, leaf, messages, time_left_s, *, other=ABSENT):
        got.append((callable(time_left_s), other))
        return _answer(root, leaf, None)
    ex, _ = _executor(Ticking())
    assert ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True, deadline_s=10.0).model == FIRST
    assert got == [(True, ABSENT)]


@pytest.mark.parametrize("error", [ValueError("no signature"), TypeError("not a signature")],
                         ids=["value-error", "type-error"])
def test_a_harness_whose_signature_cannot_be_read_is_called_as_before(error):
    got = []
    ex, _ = _executor(Ticking())
    assert ex.call_pair("t", ROOTS, LEAVES, MESSAGES, Unreadable(got, error, OUTAGE), deadline_s=10.0).model == SECOND
    assert got == [(FIRST, ABSENT), (SECOND, ABSENT)]


# --- no time left ----------------------------------------------------------------------------------------------------

def test_a_pair_reached_with_no_time_left_makes_no_harness_call_and_the_next_is_cut():
    # reads: 0 the call's; 1 the first pair's deadline read (elapsed 1.0, under 2); 2 its start read (2 - 2 = 0 left),
    # no latency read; 3 the second pair's deadline read (elapsed 3.0), cutting it and the third
    clock, got = Ticking(), []
    ex, monitor = _executor(clock)
    with pytest.raises(AllModelsFailed) as raised:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, keyword_only(got), deadline_s=2)
    failed = raised.value
    assert got == [] and clock.reads == 4
    assert str(failed) == "all 1 routed pairs failed for task 't'; 2 not tried past the deadline"
    [attempt] = failed.attempts
    assert (attempt.model, attempt.outcome, attempt.error, attempt.latency_ms) == (FIRST, "error", NONE_LEFT, 0.0)
    assert (attempt.input_tokens, attempt.output_tokens, attempt.cost_usd) == (0, 0, 0.0)
    assert failed.deadline_cut == (SECOND, THIRD)
    record, deadline = monitor.records
    assert (record["model"], record["outcome"], record["error"], record["final"]) == (FIRST, "error", NONE_LEFT, False)
    assert (record["latency_ms"], record["cost_usd"]) == (0.0, 0.0)
    assert [record[key] for key in SIDES] == [0, 0, 0, 0]
    assert (deadline["deadline_event"], deadline["elapsed_s"], deadline["deadline_cut"]) == ("cut", 3.0,
                                                                                          [SECOND, THIRD])


def test_the_attempt_record_is_a_harness_provider_errors_but_for_its_error_and_latency():
    records = []
    for run in (keyword_only([]), harness([], {FIRST: "outage"})):
        ex, monitor = _executor(Ticking())
        with pytest.raises(AllModelsFailed):
            ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, deadline_s=2)
        records.append(dict(monitor.records[0]))
    made, not_made = records[1], records[0]
    assert (made["error"], made["latency_ms"]) == ("ProviderError: outage", 1000.0)
    assert {k: v for k, v in not_made.items() if k not in ("error", "latency_ms")} == \
        {k: v for k, v in made.items() if k not in ("error", "latency_ms")}


@pytest.mark.parametrize("seconds", [1.5, 1.25])
def test_a_time_left_below_0_makes_no_harness_call_either(seconds):
    got = []
    ex, _ = _executor(Ticking())
    with pytest.raises(AllModelsFailed) as raised:  # 1.5 - 2 = -0.5 and 1.25 - 2 = -0.75 left at the start read
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, keyword_only(got), deadline_s=seconds)
    error = raised.value.attempts[0].error
    assert got == [] and error == f"ProviderError: deadline of {seconds!r} s reached before the harness call"


def test_a_harness_without_the_keyword_is_called_with_no_time_left_too():
    clock, calls = Ticking(), []
    ex, _ = _executor(clock)
    with pytest.raises(AllModelsFailed) as raised:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls, {FIRST: "outage"}), deadline_s=2)
    assert [(r, leaf) for r, leaf, _ in calls] == [("r/strong", "l/cheap")]
    assert raised.value.attempts[0].error == "ProviderError: outage" and clock.reads == 5


def test_its_hold_settles_at_0():
    ledger = BudgetLedger([Budget("cap", 1.0, "warn")])
    ex, monitor = _executor(Ticking(), ledger=ledger)
    with pytest.raises(AllModelsFailed):
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, keyword_only([]), deadline_s=2)
    assert ledger.held_usd("cap") == 0.0 and ledger.spent_usd("cap") == 0.0


def test_under_harness_reserves_no_reserve_handle_is_made():
    ex, _ = _executor(Ticking())
    made, real = [], ex._side_reserve
    ex._side_reserve = lambda *args: made.append(args[0]) or real(*args)
    got = []

    def run(root, leaf, messages, reserve, *, time_left_s=ABSENT):
        got.append(time_left_s)
        return _answer(root, leaf, None)
    with pytest.raises(AllModelsFailed):
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True, deadline_s=2)
    assert made == [] and got == []
    ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True, deadline_s=10.0)
    assert made == [FIRST] and got == [8.0]


def test_a_clock_that_reads_plus_inf_at_the_start_read_leaves_minus_inf():
    got = []
    ex, _ = _executor(Reads(0.0, 1.0, math.inf, 5.0))
    with pytest.raises(AllModelsFailed) as raised:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, keyword_only(got), deadline_s=2.0)
    assert got == [] and raised.value.deadline_cut == (SECOND, THIRD)


# --- no time left under a rate limiter (row T139, review iter-825 should-fix 3) ------------------------------------

# each side at the task's expected sizes, 1,000 input and 200 output tokens, the sizes the pair's hold and its
# reservation of both sides read (v1.799, v1.816)
SIDE = 1000 + 200
ONE = {"requests": 1, "tokens": SIDE, "batch_requests": 0, "batch_tokens": 0}
NOTHING = {"requests": 0, "tokens": 0, "batch_requests": 0, "batch_tokens": 0}
# each side's rpm and tpm set, one of them with room for a single side reservation and the other for ten
TIGHT = {"rpm_limit": {"rpm_limit": 1, "tpm_limit": 10 * SIDE}, "tpm_limit": {"rpm_limit": 10, "tpm_limit": SIDE}}
FIRST_RUNS = {"not-called": lambda: keyword_only([]), "raised": lambda: harness([], OUTAGE)}


def _limiter(limit):
    # its own clock stays at 0, so no window prunes and no reservation reads the executor's clock
    return RateLimiter({model: dict(TIGHT[limit]) for model in ROOTS + LEAVES}, clock=lambda: 0.0)


def _move(entry, model, limit):
    return {"entry": entry, "model": model, "limit": limit, "batch": False}


@pytest.mark.parametrize("limit", ["rpm_limit", "tpm_limit"])
def test_a_pair_reached_with_no_time_left_keeps_both_sides_reserved_as_one_whose_harness_raised(limit):
    # each run: read 0 the call's; 1 the first pair's deadline read (elapsed 1.0, under 2), then its reservation of
    # r/strong and l/cheap at SIDE each, then 2 its start read. Not called (2 - 2 = 0 left): no latency read, so 3 is
    # the second pair's deadline read (elapsed 3.0), cutting it and the third. Called, raising ProviderError: 3 its
    # latency read and 4 the second pair's deadline read (elapsed 4.0), cutting the same two
    out = []
    for name, reads, error in (("not-called", 4, NONE_LEFT), ("raised", 5, "ProviderError: outage")):
        limiter, clock = _limiter(limit), Ticking()
        ex, monitor = _executor(clock, limiter=limiter)
        with pytest.raises(AllModelsFailed) as raised:
            ex.call_pair("t", ROOTS, LEAVES, MESSAGES, FIRST_RUNS[name](), deadline_s=2)
        [attempt] = raised.value.attempts
        assert (attempt.model, attempt.outcome, attempt.error) == (FIRST, "error", error)
        assert raised.value.deadline_cut == (SECOND, THIRD) and clock.reads == reads
        assert all("throttled" not in record for record in monitor.records)  # nothing refused
        out.append({model: limiter.counts(model) for model in ROOTS + LEAVES})
    not_called, raised_one = out
    # the cut pairs reserve nothing, so r/strong and l/cheap hold one request and SIDE tokens each, every other
    # side none
    assert raised_one == {**{model: NOTHING for model in ROOTS + LEAVES}, "r/strong": ONE, "l/cheap": ONE}
    assert not_called == raised_one


@pytest.mark.parametrize("first", ["not-called", "raised"])
@pytest.mark.parametrize("limit", ["rpm_limit", "tpm_limit"])
def test_a_next_call_meets_the_kept_reservation(limit, first):
    # by rpm 1 r/strong's second request is refused (1 + 1 > 1); by tpm 1,200 its second SIDE (1,200 + 1,200 >
    # 1,200), its rpm of 10 leaving room. So a next call with no deadline is refused on r/strong, its first side, at
    # the two pairs that need it, and the third, r/good+l/dear, is admitted and answers
    limiter = _limiter(limit)
    ex, _ = _executor(Ticking(), limiter=limiter)
    with pytest.raises(AllModelsFailed):
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, FIRST_RUNS[first](), deadline_s=2)
    ex, monitor = _executor(Ticking(), limiter=limiter)
    got = []
    result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, keyword_only(got))
    assert result.model == THIRD and [a.model for a in result.attempts] == [THIRD] and got == [(THIRD, ABSENT)]
    [record] = monitor.records
    assert record["throttled"] is True
    assert record["throttle_moves"] == [_move(FIRST, "r/strong", limit), _move(SECOND, "r/strong", limit)]
    # a refused pair counts nothing (v1.816): the first call's two sides still hold ONE, the admitted pair ONE
    assert [limiter.counts(m) for m in ("r/strong", "l/cheap", "l/mid", "r/good", "l/dear")] == [ONE, ONE, NOTHING,
                                                                                               ONE, ONE]


def test_under_harness_reserves_a_pair_reached_with_no_time_left_counts_nothing():
    # the pair reserves no side when its harness reserves its own (v1.818), and none left makes no reserve handle
    limiter = _limiter("rpm_limit")
    ex, _ = _executor(Ticking(), limiter=limiter)

    def run(root, leaf, messages, reserve, *, time_left_s=ABSENT):
        raise AssertionError("a harness reached with no time left is not called")
    with pytest.raises(AllModelsFailed) as raised:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True, deadline_s=2)
    assert raised.value.attempts[0].error == NONE_LEFT and raised.value.deadline_cut == (SECOND, THIRD)
    assert {model: limiter.counts(model) for model in ROOTS + LEAVES} == {model: NOTHING for model in ROOTS + LEAVES}


# --- a time left that is not finite ----------------------------------------------------------------------------------

@pytest.mark.parametrize("start", [math.nan, -math.inf], ids=["clock-nan", "clock-minus-inf"])
def test_a_time_left_that_is_not_finite_passes_no_keyword(start):
    clock, got = Reads(0.0, 1.0, start, 3.0), []
    ex, _ = _executor(clock)
    assert ex.call_pair("t", ROOTS, LEAVES, MESSAGES, keyword_only(got), deadline_s=10.0).model == FIRST
    assert got == [(FIRST, ABSENT)] and clock.reads == 4


# --- without a deadline ----------------------------------------------------------------------------------------------

def test_without_a_deadline_no_keyword_is_passed_and_no_signature_read(monkeypatch):
    def forbidden(harness, positional):
        raise AssertionError("no signature read without a deadline")
    monkeypatch.setattr(executor_module, "_harness_takes_time_left", forbidden)
    clock, got = Ticking(), []
    ex, _ = _executor(clock)
    assert ex.call_pair("t", ROOTS, LEAVES, MESSAGES, keyword_only(got, OUTAGE)).model == SECOND
    assert got == [(FIRST, ABSENT), (SECOND, ABSENT)] and clock.reads == 4


def test_with_a_deadline_the_signature_is_read_at_each_harness_call(monkeypatch):
    seen = []
    real = executor_module._harness_takes_time_left

    def counted(harness, positional):
        seen.append((harness, positional))
        return real(harness, positional)
    monkeypatch.setattr(executor_module, "_harness_takes_time_left", counted)
    run = keyword_only([], OUTAGE)
    ex, _ = _executor(Ticking())
    ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, deadline_s=10.0)
    assert seen == [(run, 3), (run, 3)]


def test_the_clock_reads_and_records_are_equal_with_and_without_the_keyword():
    out = []
    for kind in (keyword_only, kwargs_alone):
        clock = Ticking()
        ex, monitor = _executor(clock)
        result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, kind([], OUTAGE), deadline_s=10.0)
        out.append((result.model, result.attempts, _json(monitor.records), clock.reads))
    assert out[0] == out[1] and out[0][3] == 7


def test_a_hand_off_given_a_harness_passes_it_no_keyword():
    ex, monitor, ids = pair_executor()
    got = []
    assert ex.call_delegated(pair_decide(), BRIEF, harness=keyword_only(got)).text == "answer"
    assert got == [(FIRST, ABSENT)]


# --- the docstring, spec and changelog ----------------------------------------------------------------------------

def test_the_docstring_of_call_pair_names_the_time_left():
    doc = " ".join(inspect.getdoc(Executor.call_pair).split())
    for words in ("From v1.900 a harness whose signature takes ``time_left_s``", "is passed the time left",
                  "at the start read of its latency",  # review iter-825 should-fix 1
                  "one reached with no time left is not called", "(DESIGN 7 v1.900)"):
        assert words in doc, words
    assert "passes a harness no time left in this version" not in doc


def _seven():
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring")].rstrip("\n").split("\n")


def test_design_7_holds_v1_900_before_v1_901_s():
    # named test_design_7_states_v1_900_last_in_the_section until v1.901 (row DEADLINE7), whose bullet and two
    # sub-bullets follow it
    lines = _seven()
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    bullet, limits, tests = lines[-25:-22]  # from v1.908 (row DEADLINE10), whose three lines end 7
    assert lines[-10].startswith("- v1.908 a procedure's `fn` reads the time left ")  # from v1.908 (row DEADLINE10)
    assert lines[-13].startswith("- v1.906 a hand-off's route checked against the registry ")  # from v1.906 (row VAL2)
    assert lines[-16].startswith("- v1.905 a deadline for a cascade's strong leg ")  # from v1.905 (row DEADLINE9)
    assert lines[-19].startswith("- v1.904 a deadline for an inline shadow ")  # from v1.904 (row DEADLINE8)
    assert lines[-26].startswith("  - Tests (tests/test_executor_deadline_pair.py): ")
    assert lines[-22].startswith("- v1.901 a deadline for a hand-off given a harness ")  # from v1.901 (row DEADLINE7)
    assert bullet.startswith("- v1.900 the time left reaches a harness (row DEADLINE6, part DEADLINE6b; v1.678, "
                             "v1.818, v1.884 and v1.899): ")
    for words in ("each harness call takes its time left, `deadline_s` less the time since the call's first read "
                  "(v1.899)",
                  "so a harness call made with a deadline reads the clock as often as at v1.899",
                  # review iter-825 should-fix 2: a pair whose harness is not called reads the clock once less
                  "`inspect.signature(harness)` names a parameter `time_left_s` that a keyword can pass and those "
                  "arguments leave free",
                  "positional-or-keyword one at the fourth place or later (the fifth or later with "
                  "`harness_reserves=True`)",
                  "`ProviderError: deadline of <seconds> s reached before the harness call`",
                  "under `harness_reserves=True` no `reserve` handle is made (v1.818)",
                  "A time left of nan or +inf, from a clock that reads nan or -inf, passes no keyword"):
        assert bullet.count(words) == 1, words
    assert limits.startswith("  - Stated limits: the call stops no harness call itself: ")
    for words in ("How it squares with v1.678's and v1.818's positional contract",
                  "none is passed `time_left_s` twice", "A hand-off given a `harness` still refuses a deadline "
                  "(v1.893, row DEADLINE7)", "Without a deadline no signature is read",
                  # from v1.901 (row DEADLINE7) its hand-off statement points to v1.901
                  "so no hand-off passes a harness the keyword (from v1.901 one does, as `.call_pair` does, "
                  "v1.901; pointer added at v1.901, row DEADLINE7).",
                  "keeps its v1.899 bytes and count"):
        assert limits.count(words) == 1, words
    assert tests.startswith("  - Tests (tests/test_executor_time_left_pair.py): ")
    assert tests.endswith(" Docs: README's package line says `about 13,000 lines`, since model_routing/*.py is "
                          "12,514 lines, past the 12,500 that rounds to `about 12,000` (5.2's package-line rule, "
                          "tests/test_health_readme.py).")
    for line in (bullet, limits, tests):
        assert line.isascii() and not any(d in line for d in NO_DASH)


def test_four_statements_of_7_point_to_v1_900():
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count(POINTER) == 4
    for words in ("from v1.899 `.call_pair` takes one but passes none, v1.899; pointer added at v1.899, row "
                  "DEADLINE6; from v1.900 it passes a harness that takes it the time left, v1.900" + POINTER
                  + "; from v1.901 a hand-off given a `harness` passes it as `.call_pair` does, v1.901; pointer "
                  "added at v1.901, row DEADLINE7" + S904 + "). The docstring of `.call` says so.",  # from v1.901 (row DEADLINE7), and from v1.904 (row DEADLINE8)
                  "but passes no time left, v1.899; pointer added at v1.899, row DEADLINE6; from v1.900 it passes a "
                  "harness that takes it the time left, v1.900" + POINTER + "; from v1.901 a hand-off given a "
                  "`harness` takes one as `.call_pair` does, v1.901; pointer added at v1.901, row DEADLINE7), so every",  # from v1.901
                  "passes a harness no time left in this version (row DEADLINE6b; from v1.900 it passes one whose "
                  "signature takes `time_left_s` the time left, v1.900" + POINTER + "), so a harness",
                  "a change to that contract, row DEADLINE6b's (from v1.900 a keyword those arguments leave free, "
                  "v1.900" + POINTER + ")."):
        assert text.count(words) == 1, words


def test_the_changelog_holds_v1_900_before_v1_901_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_ends_the_status_line until v1.905 (row DEADLINE9), whose clause leads, pushing this
    # one off
    # named ..._and_its_clause_comes_fourth until v1.904 (row DEADLINE8), whose clause leads, pushing v1.899's off
    # named ..._and_its_clause_comes_third until v1.903 (row DOC49), whose clause leads
    # named ..._and_its_clause_comes_second until v1.902 (row DOC83), whose line follows v1.901's and whose
    # clause leads
    # named test_the_changelog_ends_with_v1_900_and_the_status_line_leads_with_it until v1.901 (row DEADLINE7),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-305]  # from v1.903 (row DOC49)
    assert last.startswith("- v1.900 (2026-12-10): spec, code, docs and tests (7, 5.2, row DEADLINE6b). On a "
                           "`.call_pair` with a deadline each harness call takes its time left")
    assert last.endswith(" README's package line says `about 13,000 lines` (5.2 v1.850).")
    assert last.count("to such a harness a time left at or below 0 makes no call") == 1
    assert last.count("at the start read the pair already makes for its latency") == 1  # review iter-825 should-fix 1
    assert "latency read" not in last
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.900 ") for line in changelog) == 1
    assert changelog[-306].startswith("- v1.899 (2026-12-10): ")
    assert changelog[-304].startswith("- v1.901 (2026-12-10): ")  # from v1.901 (row DEADLINE7)
    assert changelog[-303].startswith("- v1.902 (2026-12-11): ")  # from v1.902 (row DOC83)
    status = DESIGN.read_text(encoding="utf-8").splitlines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.913 (row ENSEMBLE2), whose clause leads
    assert status.count("(row CL1); v1.1203, spec, code and tests: ") == 1  # v1.1203's second
    assert status.count("(row CAL2); v1.1202, spec, code and tests: ") == 1  # v1.1202's third
    assert status.count("(row REG4); v1.1201, spec, code and tests: ") == 1  # v1.1201's fourth
    assert status.count("(row SESS4); v1.1200, spec, code and tests: ") == 1  # v1.1200's fifth
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1191, " not in status and "(row IDX2)" not in status  # from v1.1196 (row WFSTEP1)
    assert "; v1.1190, " not in status and "(row IDX1)" not in status  # from v1.1195 (row RL1)
    assert "; v1.1189, " not in status and "(row PROV1)" not in status  # from v1.1194 (row EXCL2)
    assert "; v1.1188, " not in status and "(row PAIRTOK4)" not in status  # from v1.1193 (row REG2)
    assert "; v1.1187, " not in status and "(row COMPTOK2)" not in status  # from v1.1192 (row IDX3)
    assert "; v1.1186, " not in status and "(row PAIRTOK1)" not in status  # from v1.1191 (row IDX2)
    assert "; v1.1185, " not in status and "(row COMPTOK1)" not in status  # from v1.1190 (row IDX1)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1182, " not in status and "(row SHOWN12)" not in status  # from v1.1187 (row COMPTOK2)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1171, " not in status and "(row PROCOVF1)" not in status  # from v1.1176 (row EST2)
    assert "; v1.1170, " not in status and "(row WFOVF1)" not in status  # from v1.1175 (row PAIRC1)
    assert "; v1.1169, " not in status and "(row PRTDIG1)" not in status  # from v1.1174 (row DELOVF4)
    assert "; v1.1168, " not in status and "(row BRFST1)" not in status  # from v1.1173 (row DELOVF3)
    assert "; v1.1167, " not in status and "(row DELOVF1)" not in status  # from v1.1172 (row DELOVF2)
    assert "; v1.1166, " not in status and "(row CALTOK1)" not in status  # from v1.1171 (row PROCOVF1)
    assert "; v1.1165, " not in status and "(row STTOK2)" not in status  # from v1.1170 (row WFOVF1)
    assert "; v1.1164, " not in status and "(row STTOK1)" not in status  # from v1.1169 (row PRTDIG1)
    assert "; v1.1163, " not in status and "(row STCNT3)" not in status  # from v1.1168 (row BRFST1)
    assert "; v1.1162, " not in status and "(row STCNT2)" not in status  # from v1.1167 (row DELOVF1)
    assert "; v1.1161, " not in status and "(row STCNT1)" not in status  # from v1.1166 (row CALTOK1)
    assert "; v1.1160, " not in status and "(row EVTOK1)" not in status  # from v1.1165 (row STTOK2)
    assert "; v1.1159, " not in status and "(row OUTC2)" not in status  # from v1.1164 (row STTOK1)
    assert "; v1.1158, " not in status and "(row WIL1)" not in status  # from v1.1163 (row STCNT3)
    assert "; v1.1157, " not in status and "(row DELEV1)" not in status  # from v1.1162 (row STCNT2)
    assert "; v1.1156, " not in status and "(row TASKTOK1)" not in status  # from v1.1161 (row STCNT1)
    assert "; v1.1155, " not in status and "(row TIER1)" not in status  # from v1.1160 (row EVTOK1)
    assert "; v1.1154, " not in status and "(row RW2b)" not in status  # from v1.1159 (row OUTC2)
    assert "; v1.1153, " not in status and "(row RW2a)" not in status  # from v1.1158 (row WIL1)
    assert "; v1.1152, " not in status and "(row RW2)" not in status  # from v1.1157 (row DELEV1)
    assert "; v1.1151, " not in status and "(row TASK5a)" not in status  # from v1.1156 (row TASKTOK1)
    assert "; v1.1150, " not in status and "(row TASK5)" not in status  # from v1.1155 (row TIER1)
    assert "; v1.1149, " not in status and "(row SPLIT1a)" not in status  # from v1.1154 (row RW2b)
    assert "; v1.1148, " not in status and "(row CI38i)" not in status  # from v1.1153 (row RW2a)
    assert "; v1.1147, " not in status and "(row CI38h)" not in status  # from v1.1152 (row RW2)
    assert "; v1.1146, " not in status and "(row SPLIT1)" not in status  # from v1.1151 (row TASK5a)
    assert "; v1.1145, " not in status and "(row EST1a)" not in status  # from v1.1150 (row TASK5)
    assert "; v1.1144, " not in status and "(row EST1)" not in status  # from v1.1149 (row SPLIT1a)
    assert "; v1.1143, " not in status and "(row OUTC1)" not in status  # from v1.1148 (row CI38i)
    assert "; v1.1142, " not in status and "(row CI38g)" not in status  # from v1.1147 (row CI38h)
    assert "; v1.1141, " not in status and "(row CI38f)" not in status  # from v1.1146 (row SPLIT1)
    assert "; v1.1140, " not in status and "(row REPBY1)" not in status  # from v1.1145 (row EST1a)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
    assert "; v1.1134, " not in status and "(row BUD4)" not in status  # from v1.1139 (row ITEMS1)
    assert "; v1.1133, " not in status and "(row STKEY3)" not in status  # from v1.1138 (row BUDF1)
    assert "; v1.1132, " not in status and "(row STKEY2)" not in status  # from v1.1137 (row JSON6)
    assert "; v1.1131, " not in status and "(row BUD3)" not in status  # from v1.1136 (row TASK4)
    assert "; v1.1130, " not in status and "(row CI38e)" not in status  # from v1.1135 (row TASK3)
    assert "; v1.1129, " not in status and "(row CI38d)" not in status  # from v1.1134 (row BUD4)
    assert "; v1.1128, " not in status and "(row SCOPE3)" not in status  # from v1.1133 (row STKEY3)
    assert "; v1.1127, " not in status and "(row CASC1)" not in status  # from v1.1132 (row STKEY2)
    assert "; v1.1126, " not in status and "(row PRIOR1)" not in status  # from v1.1131 (row BUD3)
    assert "; v1.1125, " not in status and "(row PRIOR2)" not in status  # from v1.1130 (row CI38e)
    assert "; v1.1124, " not in status and "(row WF1)" not in status  # from v1.1129 (row CI38d)
    assert "; v1.1123, " not in status and "(row SHADOW1)" not in status  # from v1.1128 (row SCOPE3)
    assert "; v1.1122, " not in status and "(row POL3)" not in status  # from v1.1127 (row CASC1)
    assert "; v1.1121, " not in status and "(row FAM1b)" not in status  # from v1.1126 (row PRIOR1)
    assert "; v1.1120, " not in status and "(row HEALTH4)" not in status  # from v1.1125 (row PRIOR2)
    assert "; v1.1119, " not in status and "(row SCOPE2)" not in status  # from v1.1124 (row WF1)
    assert "; v1.1118, " not in status and "(row SLICE4)" not in status  # from v1.1123 (row SHADOW1)
    assert "; v1.1117, " not in status and "(row SLICE3)" not in status  # from v1.1122 (row POL3)
    assert "; v1.1116, " not in status and "(row CI38c)" not in status  # from v1.1121 (row FAM1b)
    assert "; v1.1115, " not in status and "(row SLICE2)" not in status  # from v1.1120 (row HEALTH4)
    assert "; v1.1114, " not in status and "(row SLICE1)" not in status  # from v1.1119 (row SCOPE2)
    assert "; v1.1113, " not in status and "(row HEALTH3f)" not in status  # from v1.1118 (row SLICE4)
    assert "; v1.1112, " not in status and "(row TASKN2a)" not in status  # from v1.1117 (row SLICE3)
    assert "; v1.1111, " not in status and "(row TASKN3)" not in status  # from v1.1116 (row CI38c)
    assert "; v1.1110, " not in status and "(row TASKN2)" not in status  # from v1.1115 (row SLICE2)
    assert "; v1.1109, " not in status and "(row BUD2)" not in status  # from v1.1114 (row SLICE1)
    assert "; v1.1108, " not in status and "(row BUD1)" not in status  # from v1.1113 (row HEALTH3f)
    assert "; v1.1107, " not in status and "(row CI38a)" not in status  # from v1.1112 (row TASKN2a)
    assert "; v1.1106, " not in status and "(row TASKN1)" not in status  # from v1.1111 (row TASKN3)
    assert "; v1.1105, " not in status and "(row HEALTH3d)" not in status  # from v1.1110 (row TASKN2)
    assert "; v1.1104, " not in status and "(row HEALTH3c)" not in status  # from v1.1109 (row BUD2)
    assert "; v1.1103, " not in status and "(row HEALTH3)" not in status  # from v1.1108 (row BUD1)
    assert "; v1.1102, " not in status and "(row STKEY1a)" not in status  # from v1.1107 (row CI38a)
    assert "; v1.1101, " not in status and "(row CAL3d)" not in status  # from v1.1106 (row TASKN1)
    assert "; v1.1100, " not in status and "(row FAM1)" not in status  # from v1.1105 (row HEALTH3d)
    assert "; v1.1099, " not in status and "(row FAMEX1)" not in status  # from v1.1104 (row HEALTH3c)
    assert "; v1.1098, " not in status and "(row CAL3c)" not in status  # from v1.1103 (row HEALTH3)
    assert "; v1.1097, " not in status and "(row MSG1d)" not in status  # from v1.1102 (row STKEY1a)
    assert "; v1.1096, " not in status and "(row EXEC3b)" not in status  # from v1.1101 (row CAL3d)
    assert "; v1.1095, " not in status and "(row STKEY1)" not in status  # from v1.1100 (row FAM1)
    assert "; v1.1094, " not in status and "(row JSONV1b)" not in status  # from v1.1099 (row FAMEX1)
    assert "; v1.1093, " not in status and "(row JSONV1a)" not in status  # from v1.1098 (row CAL3c)
    assert "; v1.1092, " not in status and "(row JSONV1)" not in status  # from v1.1097 (row MSG1d)
    assert "; v1.1091, " not in status and "(row EXCL1)" not in status  # from v1.1096 (row EXEC3b)
    assert "; v1.1090, " not in status and "(row EXEC3a)" not in status  # from v1.1095 (row STKEY1)
    assert "; v1.1089, " not in status and "(row EXEC3)" not in status  # from v1.1094 (row JSONV1b)
    assert "; v1.1088, " not in status and "(row EXEC2)" not in status  # from v1.1093 (row JSONV1a)
    assert "; v1.1087, " not in status and "(row EXEC1b)" not in status  # from v1.1092 (row JSONV1)
    assert "; v1.1086, " not in status and "(row EXEC1a)" not in status  # from v1.1091 (row EXCL1)
    assert "; v1.1085, " not in status and "(row EXEC1)" not in status  # from v1.1090 (row EXEC3a)
    assert "; v1.1084, " not in status and "(row ROUTER1b)" not in status  # from v1.1089 (row EXEC3)
    assert "; v1.1083, " not in status and "(row ROUTER1a)" not in status  # from v1.1088 (row EXEC2)
    assert "; v1.1082, " not in status and "(row ROUTER1)" not in status  # from v1.1087 (row EXEC1b)
    assert "; v1.1081, " not in status and "(row MSG1c)" not in status  # from v1.1086 (row EXEC1a)
    assert "; v1.1080, " not in status and "(row MSG1b)" not in status  # from v1.1085 (row EXEC1)
    assert "; v1.1079, " not in status and "(row MSG1a)" not in status  # from v1.1084 (row ROUTER1b)
    assert "; v1.1078, " not in status and "(row TAG1c)" not in status  # from v1.1083 (row ROUTER1a)
    assert "; v1.1077, " not in status and "(row TAG2)" not in status  # from v1.1082 (row ROUTER1)
    assert "; v1.1076, " not in status and "(row MSG1)" not in status  # from v1.1081 (row MSG1c)
    assert "; v1.1075, " not in status and "(row TAG1b)" not in status  # from v1.1080 (row MSG1b)
    assert "; v1.1074, " not in status and "(row TAG1a)" not in status  # from v1.1079 (row MSG1a)
    assert "; v1.1073, " not in status and "(row COUNT1)" not in status  # from v1.1078 (row TAG1c)
    assert "; v1.1072, " not in status and "(row CAL3a)" not in status  # from v1.1077 (row TAG2)
    assert "; v1.1071, " not in status and "(row NUM2)" not in status  # from v1.1076 (row MSG1)
    assert "; v1.1070, " not in status and "(row SAME4e)" not in status  # from v1.1075 (row TAG1b)
    assert "; v1.1069, " not in status and "(row SAME4d)" not in status  # from v1.1074 (row TAG1a)
    assert "; v1.1068, " not in status and "(row SAME4c)" not in status  # from v1.1073 (row COUNT1)
    assert "; v1.1067, " not in status and "(row SAME4b)" not in status  # from v1.1072 (row CAL3a)
    assert "; v1.1066, " not in status and "(row SAME4a)" not in status  # from v1.1071 (row NUM2)
    assert "; v1.1065, " not in status and "(row SAME4)" not in status  # from v1.1070 (row SAME4e)
    assert "; v1.1064, " not in status and "(row NUM1b)" not in status  # from v1.1069 (row SAME4d)
    assert "; v1.1063, " not in status and "(row NUM1a)" not in status  # from v1.1068 (row SAME4c)
    assert "; v1.1062, " not in status and "(row NUM1)" not in status  # from v1.1067 (row SAME4b)
    assert "; v1.1061, " not in status and "(row SAME3)" not in status  # from v1.1066 (row SAME4a)
    assert "; v1.1060, " not in status and "(row JSON5)" not in status  # from v1.1065 (row SAME4)
    assert "; v1.1059, " not in status and "(row JSON4a)" not in status  # from v1.1064 (row NUM1b)
    assert "; v1.1058, " not in status and "(row JSON4)" not in status  # from v1.1063 (row NUM1a)
    assert "; v1.1057, " not in status and "(row CI43)" not in status  # from v1.1062 (row NUM1)
    assert "; v1.1056, " not in status and "(row JSON3)" not in status  # from v1.1061 (row SAME3)
    assert "; v1.1055, " not in status and "(row SAME2)" not in status  # from v1.1060 (row JSON5)
    assert "; v1.1054, " not in status and "(row ARGS6b)" not in status  # from v1.1059 (row JSON4a)
    assert "; v1.1053, " not in status and "(row ARGS5b)" not in status  # from v1.1058 (row JSON4)
    assert "; v1.1052, " not in status and "(row ARGS5a)" not in status  # from v1.1057 (row CI43)
    assert "; v1.1051, " not in status and "(row ARGS6a)" not in status  # from v1.1056 (row JSON3)
    assert "; v1.1050, " not in status and "(row ARGS6)" not in status  # from v1.1055 (row SAME2)
    assert "; v1.1049, " not in status and "(row ARGS5)" not in status  # from v1.1054 (row ARGS6b)
    assert "; v1.1048, " not in status and "(row CAL5a)" not in status  # from v1.1053 (row ARGS5b)
    assert "; v1.1047, " not in status and "(row ARGS3b)" not in status  # from v1.1052 (row ARGS5a)
    assert "; v1.1046, " not in status and "(row OPP3a)" not in status  # from v1.1051 (row ARGS6a)
    assert "; v1.1045, " not in status and "(row ARGS4b)" not in status  # from v1.1050 (row ARGS6)
    assert "; v1.1044, " not in status and "(row ARGS4a)" not in status  # from v1.1049 (row ARGS5)
    assert "; v1.1043, " not in status and "(row ARGS4)" not in status  # from v1.1048 (row CAL5a)
    assert "; v1.1042, " not in status and "(row ARGS3a)" not in status  # from v1.1047 (row ARGS3b)
    assert "; v1.1041, " not in status and "(row DOC117)" not in status  # from v1.1046 (row OPP3a)
    assert "; v1.1040, " not in status and "(row STATS1d)" not in status  # from v1.1045 (row ARGS4b)
    assert "; v1.1039, " not in status and "(row T148)" not in status  # from v1.1044 (row ARGS4a)
    assert "; v1.1038, " not in status and "(row CAL6d)" not in status  # from v1.1043 (row ARGS4)
    assert "; v1.1037, " not in status and "(row OPP3)" not in status  # from v1.1042 (row ARGS3a)
    assert "; v1.1036, " not in status and "(row ARGS3)" not in status  # from v1.1041 (row DOC117)
    assert "; v1.1035, " not in status and "(row DOC116)" not in status  # from v1.1040 (row STATS1d)
    assert "; v1.1034, " not in status and "(row DOC115)" not in status  # from v1.1039 (row T148)
    assert "; v1.1033, " not in status and "(row DOC113)" not in status  # from v1.1038 (row CAL6d)
    assert "; v1.1032, " not in status and "(row DOC114)" not in status  # from v1.1037 (row OPP3)
    assert "; v1.1031, " not in status and "(row STATS2)" not in status  # from v1.1036 (row ARGS3)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029 (row CAL10e)
    assert "; v1.1023, " not in status and "(row OUT4b)" not in status  # from v1.1028 (row ARGS2)
    assert "; v1.1022, " not in status and "(row OUT4)" not in status  # from v1.1027 (row CAL10a)
    assert "; v1.1021, " not in status and "(row OUT3)" not in status  # from v1.1026 (row CAL10d)
    assert "; v1.1020, " not in status and "(row ARGS1)" not in status  # from v1.1025 (row CAL10c)
    assert "; v1.1019, " not in status and "(row CAL9d)" not in status  # from v1.1024 (row CAL10b)
    assert "; v1.1018, " not in status and "(row CAL9c)" not in status  # from v1.1023 (row OUT4b)
    assert "; v1.1017, " not in status and "(row CAL10)" not in status  # from v1.1022 (row OUT4)
    assert "; v1.1016, " not in status and "(row CAL9b)" not in status  # from v1.1021 (row OUT3)
    assert "; v1.1015, " not in status and "(row CAL9)" not in status  # from v1.1020 (row ARGS1)
    assert "; v1.1014, " not in status and "(row CAL8b)" not in status  # from v1.1019 (row CAL9d)
    assert "; v1.1013, " not in status and "(row CAL7e)" not in status  # from v1.1018 (row CAL9c)
    assert "; v1.1012, " not in status and "(row CAL7d)" not in status  # from v1.1017 (row CAL10)
    assert "; v1.1011, " not in status and "(row CAL8a)" not in status  # from v1.1016 (row CAL9b)
    assert "; v1.1010, " not in status and "(row CAL7c)" not in status  # from v1.1015 (row CAL9)
    assert "; v1.1009, " not in status and "(row CAL7b)" not in status  # from v1.1014 (row CAL8b)
    assert "; v1.1008, " not in status and "(row CAL7)" not in status  # from v1.1013 (row CAL7e)
    assert "; v1.1007, " not in status and "(row CAL6e)" not in status  # from v1.1012 (row CAL7d)
    assert "; v1.1006, " not in status and "(row CAL8)" not in status  # from v1.1011 (row CAL8a)
    assert "; v1.1005, " not in status and "(row DOC112)" not in status  # from v1.1010 (row CAL7c)
    assert "; v1.1004, " not in status and "(row STATS1b)" not in status  # from v1.1009 (row CAL7b)
    assert "; v1.1003, " not in status and "(row CAL6b)" not in status  # from v1.1008 (row CAL7)
    assert "; v1.1002, " not in status and "(row CAL6a)" not in status  # from v1.1007 (row CAL6e)
    assert "; v1.1001, " not in status and "(row CAL6)" not in status  # from v1.1006 (row CAL8)
    assert "; v1.1000, " not in status and "(row STATS1)" not in status  # from v1.1005 (row DOC112)
    assert "; v1.999, " not in status and "(row CAL5)" not in status  # from v1.1004 (row STATS1b)
    assert "; v1.998, " not in status and "(row SAME1)" not in status  # from v1.1003 (row CAL6b)
    assert "; v1.997, " not in status and "(row CAL4a)" not in status  # from v1.1002 (row CAL6a)
    assert "; v1.996, " not in status and "(row CAL4)" not in status  # from v1.1001 (row CAL6)
    assert "; v1.995, " not in status and "(row CAL3b)" not in status  # from v1.1000 (row STATS1)
    assert "; v1.994, " not in status and "(row CAL3)" not in status  # from v1.999 (row CAL5)
    assert "; v1.993, " not in status and "(row DOC111)" not in status  # from v1.998 (row SAME1)
    assert "; v1.992, " not in status and "(row DOC110)" not in status  # from v1.997 (row CAL4a)
    assert "; v1.991, " not in status and "(row DOC109)" not in status  # from v1.996 (row CAL4)
    assert "; v1.990, " not in status and "(row CAL1)" not in status  # from v1.995 (row CAL3b)
    assert "; v1.989, " not in status and "(row DOC108)" not in status  # from v1.994 (row CAL3)
    assert "; v1.988, " not in status and "(row REC14a)" not in status  # from v1.993 (row DOC111)
    assert "; v1.987, " not in status and "(row REC14)" not in status  # from v1.992 (row DOC110)
    assert "; v1.986, " not in status and "(row TASK2)" not in status  # from v1.991 (row DOC109)
    assert "; v1.985, " not in status and "(row REG3)" not in status  # from v1.990 (row CAL1)
    assert "; v1.984, " not in status and "(row TASK1)" not in status  # from v1.989 (row DOC108)
    assert "; v1.983, " not in status and "(row JSON2)" not in status  # from v1.988 (row REC14a)
    assert "; v1.982, " not in status and "(row LOG8a)" not in status  # from v1.987 (row REC14)
    assert "; v1.981, " not in status and "(row LOG8)" not in status  # from v1.986 (row TASK2)
    assert "; v1.980, " not in status and "(row LOG7)" not in status  # from v1.985 (row REG3)
    assert "; v1.979, " not in status and "(row JSON1)" not in status  # from v1.984 (row TASK1)
    assert "; v1.978, " not in status and "(row LOG6s)" not in status  # from v1.983 (row JSON2)
    assert "; v1.977, " not in status and "(row LOG6q)" not in status  # from v1.982 (row LOG8a)
    assert "; v1.976, " not in status and "(row PRICE3)" not in status  # from v1.981 (row LOG8)
    assert "; v1.975, " not in status and "(row LOG6o)" not in status  # from v1.980 (row LOG7)
    assert "; v1.974, " not in status and "(row LOG6l)" not in status  # from v1.979 (row JSON1)
    assert "; v1.973, " not in status and "(row LOG6j)" not in status  # from v1.978 (row LOG6s)
    assert "; v1.972, " not in status and "(row LOG6e)" not in status  # from v1.977 (row LOG6q)
    assert "; v1.971, " not in status and "(row LOG6d)" not in status  # from v1.976 (row PRICE3)
    assert "; v1.970, " not in status and "(row LOG6b)" not in status  # from v1.975 (row LOG6o)
    assert "; v1.969, " not in status and "(row LOG6g)" not in status  # from v1.974 (row LOG6l)
    assert "; v1.968, " not in status and "(row LOG6c)" not in status  # from v1.973 (row LOG6j)
    assert "; v1.967, " not in status and "(row LOG6a)" not in status  # from v1.972 (row LOG6e)
    assert "; v1.966, " not in status and "(row LOG6)" not in status  # from v1.971 (row LOG6d)
    assert "; v1.965, " not in status and "(row LOG5i)" not in status  # from v1.970 (row LOG6b)
    assert "; v1.964, " not in status and "(row LOG5g)" not in status  # from v1.969 (row LOG6g)
    assert "; v1.963, " not in status and "(row LOG5e)" not in status  # from v1.968 (row LOG6c)
    assert "; v1.962, " not in status and "(row LOG5b)" not in status  # from v1.967 (row LOG6a)
    assert "; v1.961, " not in status and "(row LOG5a)" not in status  # from v1.966 (row LOG6)
    assert "; v1.960, " not in status and "(row LOG5)" not in status  # from v1.965 (row LOG5i)
    assert "; v1.959, " not in status and "(row LOG3c)" not in status  # from v1.964 (row LOG5g)
    assert "; v1.958, " not in status and "(row LOG2e)" not in status  # from v1.963 (row LOG5e)
    assert "; v1.957, " not in status and "(row LOG2d)" not in status  # from v1.962 (row LOG5b)
    assert "; v1.956, " not in status and "(row LOG2b)" not in status  # from v1.961 (row LOG5a)
    assert "; v1.955, " not in status and "(row LOG2c)" not in status  # from v1.960 (row LOG5)
    assert "; v1.954, " not in status and "(row LOG4)" not in status  # from v1.959 (row LOG3c)
    assert "; v1.953, " not in status and "(row LOG3b)" not in status  # from v1.958 (row LOG2e)
    assert "; v1.952, " not in status and "(row LOG2)" not in status  # from v1.957 (row LOG2d)
    assert "; v1.951, " not in status and "(row LOG3)" not in status  # from v1.956 (row LOG2b)
    assert "; v1.950, " not in status and "(row DOC103)" not in status  # from v1.955 (row LOG2c)
    assert "; v1.949, " not in status and "(row REC23)" not in status  # from v1.954 (row LOG4)
    assert "; v1.948, " not in status and "(row REC22)" not in status  # from v1.953 (row LOG3b)
    assert "; v1.947, " not in status and "(row REC21)" not in status  # from v1.952 (row LOG2)
    assert "; v1.946, " not in status and "(row REC20)" not in status  # from v1.951 (row LOG3)
    assert "; v1.945, " not in status and "(row REC19)" not in status  # from v1.950 (row DOC103)
    assert "; v1.944, " not in status and "(row REC18)" not in status  # from v1.949 (row REC23)
    assert "; v1.943, " not in status and "(row REC17)" not in status  # from v1.948 (row REC22)
    assert "; v1.942, " not in status and "(row REC12)" not in status  # from v1.947 (row REC21)
    assert "; v1.941, " not in status and "(row REC10)" not in status  # from v1.946 (row REC20)
    assert "; v1.940, " not in status and "(row REC7)" not in status  # from v1.945 (row REC19)
    assert "; v1.939, " not in status and "(row REC3)" not in status  # from v1.944 (row REC18)
    assert "; v1.938, " not in status and "(row REC2)" not in status  # from v1.943 (row REC17)
    assert "; v1.937, " not in status and "(row REC5)" not in status  # from v1.942 (row REC12)
    assert "; v1.936, " not in status and "(row REC6)" not in status  # from v1.941 (row REC10)
    assert "; v1.935, " not in status and "(row REC4)" not in status  # from v1.940 (row REC7)
    assert "; v1.934, " not in status and "(row REC1)" not in status  # from v1.939 (row REC3)
    assert "; v1.933, " not in status and "(row DOC100)" not in status  # from v1.938 (row REC2)
    assert "; v1.932, " not in status and "(row DOC102)" not in status  # from v1.937 (row REC5)
    assert "; v1.931, " not in status and "(row DOC101)" not in status  # from v1.936 (row REC6)
    assert "; v1.930, " not in status and "(row PRICE1f)" not in status  # from v1.935 (row REC4)
    assert "; v1.929, " not in status and "(row DOC98)" not in status  # from v1.934 (row REC1)
    assert "; v1.928, " not in status and "(row DOC99)" not in status  # from v1.933 (row DOC100)
    assert "; v1.927, " not in status and "(row DEL1ic2)" not in status  # from v1.932 (row DOC102)
    assert "; v1.926, " not in status and "(row DEL1ic1)" not in status  # from v1.931 (row DOC101)
    assert "; v1.925, " not in status and "(row DEL1ib)" not in status  # from v1.930 (row PRICE1f)
    assert "; v1.907, " not in status and "(row DOC84)" not in status  # from v1.912 (row ENSEMBLE1b)
    assert "; v1.906, " not in status and "(row VAL2)" not in status  # from v1.911 (row DOC90)
    assert "; v1.905, " not in status and "(row DEADLINE9)" not in status  # from v1.910 (row ENSEMBLE1a)
    assert "; v1.904, " not in status and "(row DEADLINE8)" not in status  # from v1.909 (row DOC89)
    assert "; v1.903, " not in status and "(row DOC49)" not in status  # from v1.908 (row DEADLINE10)
    assert "; v1.902, " not in status and "(row DOC83)" not in status  # from v1.907 (row DOC84)
    # v1.908's fifth and last, from v1.912 (row ENSEMBLE1b)
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert "; v1.901, " not in status and "(row DEADLINE7)" not in status  # from v1.906 (row VAL2)
    assert "; v1.900, " not in status and "(row DEADLINE6b)" not in status  # from v1.905 (row DEADLINE9)
    assert "; v1.899, " not in status and "(row DEADLINE6)" not in status  # from v1.904 (row DEADLINE8)
    assert "; v1.895, " not in status and "(row DOC80)" not in status
    assert "; v1.896, " not in status and "(row DEADLINE5)" not in status  # from v1.901 (row DEADLINE7)
    assert "; v1.897, " not in status and "(row DOC81)" not in status  # from v1.902 (row DOC83)
    assert status.count("; v1.") == 4 and status.isascii()
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")  # from v1.912 (row ENSEMBLE1b)


# --- README's package line (5.2 v1.850) ----------------------------------------------------------------------------

def test_readme_s_package_line_said_about_13_000_lines_and_v1_899_s_bytes_are_one_step_back():
    # named test_readme_s_package_line_says_about_13_000_lines_and_v1_899_s_bytes_are_one_step_back until v1.1000
    # (row STATS1), whose code took it to 13,551 lines, so `about 14,000`, v1.900's line one step back
    # (without_v1_1000); at v1.900 the code took model_routing/*.py to 12,514 lines, past the 12,500 that rounds
    # to 12,000 (tests/test_health_readme.py); from v1.1075 (row TAG1b) `about 15,000`, v1.1000's line one step
    # back (without_v1_1075), which without_v1_1000 reads through
    import hashlib
    # from v1.1189 (row PROV1) `about 16,000`, v1.1075's line one step back (without_v1_1189), which
    # without_v1_1075 reads through
    from test_readme_trim import PACKAGE_LINE_V1_1189, without_v1_1189
    from test_readme_trim import (PACKAGE_LINE_V1_850, PACKAGE_LINE_V1_900, PACKAGE_LINE_V1_1000, PACKAGE_LINE_V1_1075,
                                  README_SHA256_V1_899, without_v1_900, without_v1_1000, without_v1_1075)
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert text.split("\n")[4] + "\n" == PACKAGE_LINE_V1_1189 and PACKAGE_LINE_V1_900 not in text  # from v1.1189
    assert without_v1_1189(text).split("\n")[4] + "\n" == PACKAGE_LINE_V1_1075  # from v1.1189 (row PROV1)
    assert without_v1_1075(text).split("\n")[4] + "\n" == PACKAGE_LINE_V1_1000  # from v1.1075 (row TAG1b)
    assert without_v1_1000(text).split("\n")[4] + "\n" == PACKAGE_LINE_V1_900
    back = without_v1_900(text)
    assert back.count(PACKAGE_LINE_V1_850) == 1 and PACKAGE_LINE_V1_900 not in back
    assert hashlib.sha256(back.encode("utf-8")).hexdigest() == README_SHA256_V1_899
    assert without_v1_900(back) == back and without_v1_900("no such line") == "no such line"
