"""DESIGN 7 v1.818 (row BUDGET6, review iter-693 should-fix 3): a harness reserves its own side calls.

`.call_pair` and `.call_delegated` take a keyword-only `harness_reserves=False`. With it True the executor calls
`harness(root, leaf, messages, reserve)`, and `reserve(side, tokens)` reserves one provider call the harness is about
to make on the executor's limiter, batch when the task is `batchable`, a refusal raised into the harness as the
`RateLimited` itself and one it lets out ending its pair `error`, so the call falls back as after a `ProviderError`.
The pair's own `reserve_all` (v1.816) is not made, so the harness's calls alone are counted. With it False, its
default, a three-argument harness runs as at v1.817. Committed ahead of the code (v1.818 red commit): every test
below that passes `harness_reserves` or reads the docstrings fails on v1.817, which has no such parameter.
"""

import inspect
import itertools
import re
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Executor, Monitor, ProviderError, RateLimited, FakeProvider
from test_call_delegated_pair import BRIEF, decide
from test_call_pair import FIRST, MESSAGES, SIDES, TS, harness
from test_call_pair_budget import SECOND
from test_pair_reserve_all import SIDE, Spy, counts, fields, limiter, move
from test_select_pair import LEAVES, ROOTS, router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
LIMITS = {model: {"rpm_limit": 100} for model in ROOTS + LEAVES}
ROOT_CALL, LEAF_CALL = 1500, 700  # the tokens a harness below states for a root call and a leaf call


def executor(lim, route=None):
    ticks, ids = itertools.count(), itertools.count()
    monitor = Monitor()
    ex = Executor(route or router(), FakeProvider({}), monitor=monitor, clock=lambda: float(next(ticks)),
                  now=lambda: TS, id_factory=lambda: f"call-{next(ids)}", rate_limiter=lim)
    return ex, monitor


def reserving(calls, steps, catch=False, script=None):
    """A four-argument harness: each pair's run reserves each ``(side, tokens)`` of ``steps`` in turn, ``side``
    ``"root"`` or ``"leaf"``, then answers as tests/test_call_pair.py's ``harness`` does (``outage`` in ``script``
    raising ``ProviderError``); with ``catch`` a refusal is kept in ``calls`` and the run goes on."""
    def run(root, leaf, messages, reserve):
        calls.append((root, leaf, messages))
        for side, tokens in steps:
            try:
                reserve(root if side == "root" else leaf, tokens)
            except RateLimited as exc:
                if not catch:
                    raise
                calls.append(exc)
        step = (script or {}).get(f"{root}+{leaf}")
        if step == "outage":
            raise ProviderError("outage")
        return {"text": step or "answer", **SIDES, "note": "not read"}
    return run


def saturated(*models):
    """A limiter of ``LIMITS`` whose ``models`` each allow one request a window and have used it."""
    lim = limiter({**LIMITS, **{model: {"rpm_limit": 1} for model in models}})
    for model in models:
        lim.reserve(model, 0)
    return lim


# --- 7 v1.818: the parameter ------------------------------------------------------------------------------------------

def test_both_methods_take_a_keyword_only_harness_reserves_defaulting_to_false():
    # named test_both_methods_end_with_a_keyword_only_harness_reserves_defaulting_to_false until v1.893 (row
    # DEADLINE3), whose deadline_s follows it on .call_delegated, and on .call_pair from v1.899 (row DEADLINE6)
    pair = inspect.signature(Executor.call_pair).parameters
    assert list(pair)[-3:] == ["validate", "harness_reserves", "deadline_s"]  # from v1.899 (row DEADLINE6)
    delegated = inspect.signature(Executor.call_delegated).parameters
    assert list(delegated) == ["self", "decision", "messages", "tags", "validate", "harness", "harness_reserves",
                               "deadline_s"]  # from v1.893 (row DEADLINE3)
    for params in (pair, delegated):
        assert params["harness_reserves"].kind is inspect.Parameter.KEYWORD_ONLY
        assert params["harness_reserves"].default is False


@pytest.mark.parametrize("value", [None, 0, 1, "true"], ids=["none", "zero", "one", "str"])
def test_a_harness_reserves_that_is_not_a_bool_raises_before_select_pair_and_any_id(value):
    ex, monitor = executor(limiter(LIMITS), router(solo=False))
    calls = []
    message = f"^{re.escape(f'harness_reserves must be a bool, got {value!r}')}$"
    with pytest.raises(ValueError, match=message):  # an unknown task: select_pair would raise first
        ex.call_pair("no-such-task", ROOTS, LEAVES, MESSAGES, reserving(calls, []), harness_reserves=value)
    with pytest.raises(ValueError, match=message):
        ex.call_delegated(decide(), BRIEF, harness=reserving(calls, []), harness_reserves=value)
    assert calls == [] and monitor.records == []
    assert ex.call_pair("t", ROOTS, LEAVES, MESSAGES, reserving(calls, []), harness_reserves=True).call_id == "call-0"


def test_harness_reserves_true_with_no_harness_raises_on_a_hand_off():
    ex, monitor = executor(limiter(LIMITS), router(solo=False))
    with pytest.raises(ValueError, match="^harness_reserves needs a harness$"):
        ex.call_delegated(decide(), BRIEF, harness_reserves=True)
    assert monitor.records == []
    assert ex.call_delegated(decide(), BRIEF, harness=harness([]), harness_reserves=False).call_id == "call-0"


# --- 7 v1.818: reserve ------------------------------------------------------------------------------------------------

def test_a_harness_calling_its_leaf_three_times_reserves_three_requests_and_its_root_none():
    lim = limiter(LIMITS)
    ex, monitor = executor(lim)
    calls = []
    result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, reserving(calls, [("leaf", LEAF_CALL)] * 3),
                          harness_reserves=True)
    assert result.model == FIRST and calls == [("r/strong", "l/cheap", MESSAGES)]
    assert lim.counts("l/cheap") == counts(3, 3 * LEAF_CALL)
    assert lim.counts("r/strong") == counts()  # never called, so never counted: no pair reservation
    [record] = monitor.records
    assert record["outcome"] == "ok" and "throttled" not in record


def test_each_call_reserves_at_the_tokens_the_harness_states():
    lim = limiter(LIMITS)
    ex, _ = executor(lim)
    steps = [("root", ROOT_CALL), ("leaf", LEAF_CALL), ("root", 300), ("leaf", 0)]
    ex.call_pair("t", ROOTS, LEAVES, MESSAGES, reserving([], steps), harness_reserves=True)
    assert lim.counts("r/strong") == counts(2, ROOT_CALL + 300)
    assert lim.counts("l/cheap") == counts(2, LEAF_CALL)
    assert all(lim.counts(model) == counts() for model in ("r/good", "r/fair", "r/weak", "l/mid", "l/dear"))


@pytest.mark.parametrize("batchable", [False, True], ids=["online", "batch"])
def test_each_call_reserves_batch_for_a_batchable_task_and_the_pair_makes_no_reserve_all(batchable):
    events = []
    ex, _ = executor(Spy(LIMITS, events), router(batchable=batchable))
    ex.call_pair("t", ROOTS, LEAVES, MESSAGES, reserving([], [("root", ROOT_CALL), ("leaf", LEAF_CALL)]),
                 harness_reserves=True)
    assert events == [("reserve", "r/strong", ROOT_CALL, batchable), ("reserve", "l/cheap", LEAF_CALL, batchable)]


def test_a_refused_call_is_raised_into_the_harness_which_may_catch_it_and_answer():
    lim = saturated("l/cheap")
    ex, monitor = executor(lim)
    calls = []
    result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES,
                          reserving(calls, [("root", ROOT_CALL), ("leaf", LEAF_CALL)], catch=True),
                          harness_reserves=True)
    assert result.model == FIRST and len(result.attempts) == 1
    [run, exc] = calls
    assert run == ("r/strong", "l/cheap", MESSAGES) and type(exc) is RateLimited
    assert fields(exc)[:5] == ("l/cheap", "rpm_limit", False, 1, 1.0)
    assert (exc.attempts, exc.decision, exc.throttle_moves, exc.call_id) == ((), None, (), None)
    assert lim.counts("r/strong") == counts(1, ROOT_CALL) and lim.counts("l/cheap") == counts(1)
    [record] = monitor.records
    assert record["outcome"] == "ok" and record["throttled"] is True
    assert record["throttle_moves"] == [move(FIRST, "l/cheap")]


def test_a_refusal_the_harness_lets_out_ends_its_pair_error_and_the_call_falls_back():
    lim = saturated("l/cheap")
    ex, monitor = executor(lim)
    calls = []
    result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, reserving(calls, [("root", ROOT_CALL), ("leaf", LEAF_CALL)]),
                          harness_reserves=True)
    assert result.model == SECOND and [run[:2] for run in calls] == [("r/strong", "l/cheap"), ("r/strong", "l/mid")]
    assert [a.outcome for a in result.attempts] == ["error", "ok"]
    assert result.attempts[0].error == "RateLimited: 'l/cheap' would pass the rpm_limit: 1 used of 1.0 in the window"
    first, second = monitor.records
    assert (first["outcome"], first["error"], first["final"]) == ("error", result.attempts[0].error, False)
    assert first["throttle_moves"] == second["throttle_moves"] == [move(FIRST, "l/cheap")]
    assert first["throttled"] is second["throttled"] is True
    # each pair run's root call is counted, the refused pair's included; a refused call counts nothing
    assert lim.counts("r/strong") == counts(2, 2 * ROOT_CALL) and lim.counts("l/mid") == counts(1, LEAF_CALL)
    assert lim.counts("l/cheap") == counts(1)


def test_a_refusal_let_out_on_the_last_pair_tried_raises_all_models_failed_and_writes_no_throttle_record():
    lim = saturated(*LEAVES)
    ex, monitor = executor(lim)
    calls = []
    with pytest.raises(AllModelsFailed) as caught:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, reserving(calls, [("leaf", LEAF_CALL)]), harness_reserves=True)
    attempts = caught.value.attempts
    assert len(attempts) == len(calls) >= 3
    assert all(a.outcome == "error" and a.error.startswith("RateLimited: ") for a in attempts)
    assert len(monitor.records) == len(attempts) and monitor.records[-1]["final"] is True
    assert all("throttle_event" not in record for record in monitor.records)
    assert [m["entry"] for m in monitor.records[-1]["throttle_moves"]] == [a.model for a in attempts]
    # the same call with a three-argument harness is refused whole before any run (v1.799 and v1.816)
    calls = []  # a plain assignment from v1.819 (row T99, review iter-721 nit 5)
    with pytest.raises(RateLimited):
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls))
    assert calls == []


def test_any_other_rate_limited_the_harness_raises_leaves_the_call():
    own = RateLimited("x/y", "rpm_limit", False, 1, 1.0)

    def run(root, leaf, messages, reserve):
        raise own

    ex, monitor = executor(limiter(LIMITS))
    with pytest.raises(RateLimited) as caught:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True)
    assert caught.value is own and monitor.records == []
    assert (own.attempts, own.decision, own.throttle_moves, own.call_id) == ((), None, (), None)


@pytest.mark.parametrize("limited", [False, True], ids=["no-limiter", "limiter"])
@pytest.mark.parametrize("args, message", [
    (("l/mid", 10), "side must be the pair's root 'r/strong' or leaf 'l/cheap', got 'l/mid'"),
    ((None, 10), "side must be the pair's root 'r/strong' or leaf 'l/cheap', got None"),
    (("l/cheap", -1), "tokens must be an int >= 0, got -1"),
    (("l/cheap", True), "tokens must be an int >= 0, got True"),
    (("l/cheap", 1.0), "tokens must be an int >= 0, got 1.0"),
], ids=["other-model", "not-a-str", "negative", "bool", "float"])
def test_reserve_checks_its_arguments_with_or_without_a_limiter(args, message, limited):
    lim = limiter(LIMITS) if limited else None
    ex, monitor = executor(lim)

    def run(root, leaf, messages, reserve):
        reserve(*args)

    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):  # a bug of the harness: it leaves the call
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True)
    assert monitor.records == []
    if lim is not None:
        assert all(lim.counts(model) == counts() for model in ROOTS + LEAVES)


def test_without_a_limiter_reserve_counts_nothing_and_returns_none():
    seen = []

    def run(root, leaf, messages, reserve):
        seen.append(reserve(leaf, LEAF_CALL))
        return {"text": "answer", **SIDES}

    ex, _ = executor(None)
    assert ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True).model == FIRST
    assert seen == [None]


@pytest.mark.parametrize("limited", [False, True], ids=["no-limiter", "limiter"])
def test_a_reserve_called_after_its_pairs_harness_call_ended_raises(limited):
    lim = limiter(LIMITS) if limited else None
    kept = []

    def run(root, leaf, messages, reserve):
        kept.append(reserve)
        if root + "+" + leaf == FIRST:
            raise ProviderError("outage")
        return {"text": "answer", **SIDES}

    ex, _ = executor(lim)
    assert ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True).model == SECOND
    for reserve, leaf in zip(kept, ("l/cheap", "l/mid")):  # one ended by an error, one by an answer
        with pytest.raises(ValueError, match="^reserve was called after its pair's harness call ended$"):
            reserve(leaf, LEAF_CALL)
    if lim is not None:
        assert lim.counts("l/cheap") == lim.counts("l/mid") == counts()


def test_a_hand_off_given_a_reserving_harness_reserves_its_calls_alone():
    events = []
    ex, monitor = executor(Spy(LIMITS, events), router(solo=False))
    calls = []
    result = ex.call_delegated(decide(), BRIEF, harness=reserving(calls, [("root", ROOT_CALL), ("leaf", LEAF_CALL)]),
                               harness_reserves=True)
    assert result.model == FIRST and calls == [("r/strong", "l/cheap", BRIEF)]
    assert events == [("reserve", "r/strong", ROOT_CALL, False), ("reserve", "l/cheap", LEAF_CALL, False)]
    [record] = monitor.records
    assert record["tags"] == {"delegated": "true", "parent": "r/weak"}


def test_a_three_argument_harness_reserves_its_pair_as_at_v1_817():
    events = []
    ex, _ = executor(Spy(LIMITS, events))
    calls = []
    ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls))
    ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness(calls), harness_reserves=False)
    assert events == [("reserve_all", (("r/strong", SIDE), ("l/cheap", SIDE)), False)] * 2
    assert calls == [("r/strong", "l/cheap", MESSAGES)] * 2


def test_the_records_with_no_limiter_for_false_and_true_and_with_one_that_refuses_nothing_are_equal():
    steps = [("root", ROOT_CALL), ("leaf", LEAF_CALL)]
    logs = []
    for lim, reserves in ((None, False), (None, True), (limiter(LIMITS), True)):
        ex, monitor = executor(lim, router(solo=False))
        if reserves:
            ex.call_pair("t", ROOTS, LEAVES, MESSAGES, reserving([], steps, script={FIRST: "outage"}),
                         harness_reserves=True)
            ex.call_delegated(decide(), BRIEF, harness=reserving([], steps), harness_reserves=True)
        else:
            ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness([], {FIRST: "outage"}))
            ex.call_delegated(decide(), BRIEF, harness=harness([]))
        logs.append(monitor.records)
    assert logs[0] == logs[1] == logs[2] and len(logs[0]) == 3


# --- 7 v1.818: the docstrings -----------------------------------------------------------------------------------------

def _doc(obj):
    return " ".join(inspect.getdoc(obj).split())


def test_the_docstrings_name_harness_reserves():
    assert _doc(Executor).count(
        "v1.816 both or neither in one :meth:`RateLimiter.reserve_all`; from v1.818 a harness given "
        "``harness_reserves=True`` reserves each side call it makes through its fourth argument in place of the "
        "pair's own reservation;") == 1
    assert _doc(Executor.call_pair).count(
        "From v1.818, with ``harness_reserves=True``, the harness is called as ``harness(root, leaf, messages, "
        "reserve)`` and ``reserve(side, tokens)`` reserves each side call it makes, a refusal raised into it as "
        ":class:`RateLimited` and one it lets out ending its pair ``error``, and the pair makes no reservation of "
        "its own (DESIGN 7 v1.818).") == 1
    assert _doc(Executor.call_delegated).count(
        "``harness_reserves=True`` lets that harness reserve its own side calls as :meth:`call_pair` states "
        "(7 v1.818).") == 1


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------------

def test_design_7_holds_v1_818_and_v1_799_points_to_it():
    # named test_design_7_ends_with_v1_818_and_v1_799_points_to_it until v1.821 (row T100), whose sub-bullet of
    # v1.818's tests, its Tests clause moved word for word, follows v1.818's and ends 7
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    lines = seven.rstrip("\n").split("\n")
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # forty-one further from the end of 7 from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3,
    # DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10),
    # whose bullets and sub-bullets end it
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    bullet = lines[-61]  # one further from the end of 7 from v1.873 (row BUDGET7a), whose sub-bullet follows v1.821's
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-60].startswith("  - v1.821 the tests of v1.818's reserving harness (row T100, ")
    assert bullet.startswith("  - v1.818 a harness reserves its own side calls (row BUDGET6, review iter-693 "
                             "should-fix 3): ")
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-62].startswith("  - v1.816 a pair reserves both sides or neither (row BUDGET5, ")
    for said in ("`.call_pair` gains a last keyword-only parameter `harness_reserves=False`, and `.call_delegated` "
                 "one after `harness`",
                 "(`harness_reserves must be a bool, got ...`) before `select_pair` and before any ID",
                 "(`harness_reserves needs a harness`)",
                 "the executor calls `harness(root, leaf, messages, reserve)`",
                 "`rate_limiter.reserve(side, tokens, batch=task.batchable)`",
                 "is raised into the harness as the `RateLimited` itself",
                 "moves the call to the next pair as a `ProviderError` does",
                 "another `RateLimited` included, leaves the call as at v1.799",
                 "(`side must be the pair's root ... or leaf ..., got ...`)",
                 "(`reserve was called after its pair's harness call ended`)",
                 "The pair's own reservation is replaced, not kept for each side's first call",
                 "a side it never calls counts nothing and no call counts twice",
                 "raises `AllModelsFailed`, never `RateLimited`, and writes no throttle record (v1.814)",
                 "so an existing harness runs as at v1.817",
                 "keeps its v1.817 bytes, with `harness_reserves` False or True"):
        assert bullet.count(said) == 1, said
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # one further from the end of 7 from v1.873 (row BUDGET7a), whose sub-bullet follows v1.821's
    # five further from the end of 7 from v1.876 (row DEADLINE1a)
    # forty-one further from the end of 7 from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3,
    # DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10)
    assert lines[-60].count(" Tests (tests/test_harness_reserves.py): ") == 1  # moved there at v1.821 (row T100)
    [b799] = [x for x in lines if x.startswith("  - v1.799 pairs under a rate limiter ")]
    assert b799.count("and its caller states that side's limits lower (from v1.818 a harness given "
                      "`harness_reserves=True` reserves each side call it makes, below; restated at v1.818, row "
                      "BUDGET6).") == 1
    assert len(bullet.encode("utf-8")) <= 6_000 and bullet.isascii() and b799.isascii()


def test_the_changelog_holds_v1_818_and_its_clause_left_the_status_line():
    # named test_the_changelog_and_the_status_line_hold_v1_818 until v1.823 (row T101), whose clause pushed
    # v1.818's out of the line
    # one further from the end from v1.820 (row DOC67), whose CHANGELOG line ends the file
    # named test_the_changelog_ends_with_v1_818_and_the_status_line_leads_with_it until v1.819 (row T99), whose
    # CHANGELOG line follows it and whose Status clause leads
    # one further from the end from v1.819 (row T99), whose CHANGELOG line ends the file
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
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-385]
    assert line.startswith("- v1.818 (2026-12-05): spec, code and tests (7, row BUDGET6, review iter-693 should-fix "
                           "3). With a keyword-only `harness_reserves=True`, ")
    assert "in place of the pair's own `reserve_all`" in line
    assert len(line.encode("utf-8")) <= 600 and line.isascii()
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    # its clause was the line's last from v1.822 (row E28a) and left it at v1.823 (row T101)
    assert "; v1.818, " not in status and "(row BUDGET6)" not in status
    assert status.count("; v1.") == 4 and "; v1.817, " not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")


def test_the_lines_of_this_file_are_at_most_120_columns():
    assert max(len(line) for line in Path(__file__).read_text(encoding="utf-8").split("\n")) <= 120
