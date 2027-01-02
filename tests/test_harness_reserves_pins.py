"""DESIGN 7 v1.819 (row T99, review iter-721 should-fix 1 to 3, nits 1 to 5): pins of v1.818's reserving harness.

v1.818's identity check (a `RateLimited` the harness raises ends its pair only when its own `reserve` raised it) was
held only for a handle that never refused, so a check that caught every `RateLimited` once the handle had refused
passed every test: the first test below catches a refusal and then raises another `RateLimited`, which must leave the
call. A harness that catches a refusal and raises `ProviderError` ends its pair `error` naming that error, its move kept
on every later record; a reserving pair under a ledger still holds before its run, and a refusal it lets out settles
that hold at 0.0 as a `ProviderError` does. A late `reserve` is refused as late before its arguments are read, and the
`harness` parameter is annotated for three arguments or four. The words v1.819 restates in 7 v1.818 close the file.
"""

import inspect
import itertools
from pathlib import Path

import pytest

from model_routing import Budget, BudgetLedger, Executor, FakeProvider, Monitor, ProviderError, RateLimited
from test_call_pair import FIRST, MESSAGES, SIDES, TS, side_cost
from test_call_pair_budget import EST, SECOND
from test_harness_reserves import LEAF_CALL, LIMITS, ROOT_CALL, executor, saturated
from test_pair_reserve_all import counts, fields, limiter, move
from test_select_pair import LEAVES, ROOTS, router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"


# --- 7 v1.818, should-fix 1: the identity check once the handle has refused -------------------------------------------

def test_another_rate_limited_raised_after_a_caught_refusal_leaves_the_call():
    own = RateLimited("x/y", "rpm_limit", False, 1, 1.0)
    refused = []

    def run(root, leaf, messages, reserve):
        try:
            reserve(leaf, LEAF_CALL)
        except RateLimited as exc:  # its own handle's refusal, caught
            refused.append(exc)
        raise own

    lim = saturated("l/cheap")
    ex, monitor = executor(lim)
    with pytest.raises(RateLimited) as caught:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True)
    assert caught.value is own and monitor.records == []
    [refusal] = refused
    assert refusal is not own and fields(refusal)[:2] == ("l/cheap", "rpm_limit")
    assert (own.attempts, own.decision, own.throttle_moves, own.call_id) == ((), None, (), None)
    assert lim.counts("l/cheap") == counts(1) and lim.counts("l/mid") == counts()  # no second pair ran


# --- 7 v1.818, should-fix 2: a ProviderError after a caught refusal, and a ledger -------------------------------------

def test_a_provider_error_raised_after_a_caught_refusal_ends_its_pair_naming_it_and_keeps_the_move():
    lim = saturated("l/cheap")
    ex, monitor = executor(lim)
    runs = []

    def run(root, leaf, messages, reserve):
        runs.append((root, leaf))
        try:
            reserve(leaf, LEAF_CALL)
        except RateLimited:
            raise ProviderError("the leaf was refused, so the run gave up")
        return {"text": "answer", **SIDES}

    result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True)
    assert result.model == SECOND and runs == [("r/strong", "l/cheap"), ("r/strong", "l/mid")]
    assert [a.outcome for a in result.attempts] == ["error", "ok"]
    assert result.attempts[0].error == "ProviderError: the leaf was refused, so the run gave up"
    first, second = monitor.records
    assert (first["outcome"], first["error"], first["final"]) == ("error", result.attempts[0].error, False)
    assert first["throttle_moves"] == second["throttle_moves"] == [move(FIRST, "l/cheap")]
    assert first["throttled"] is second["throttled"] is True
    assert lim.counts("l/cheap") == counts(1) and lim.counts("l/mid") == counts(1, LEAF_CALL)


def test_a_reserving_pair_under_a_ledger_holds_before_its_run_and_a_let_out_refusal_settles_at_zero():
    ticks, ids = itertools.count(), itertools.count()
    monitor, ledger, lim = Monitor(), BudgetLedger([Budget("cap", 10.0, "warn")]), saturated("l/cheap")
    ex = Executor(router(), FakeProvider({}), monitor=monitor, clock=lambda: float(next(ticks)), now=lambda: TS,
                  id_factory=lambda: f"call-{next(ids)}", ledger=ledger, rate_limiter=lim)
    held = []

    def run(root, leaf, messages, reserve):
        held.append(ledger.held_usd("cap"))  # the pair's hold is made before its harness runs
        reserve(root, ROOT_CALL)
        reserve(leaf, LEAF_CALL)  # refused on l/cheap and let out
        return {"text": "answer", **SIDES}

    result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True)
    assert result.model == SECOND and held == [EST[FIRST], EST[SECOND]]
    refused, answered = result.attempts
    assert (refused.outcome, refused.input_tokens, refused.output_tokens, refused.cost_usd) == ("error", 0, 0, 0.0)
    assert refused.error.startswith("RateLimited: 'l/cheap' would pass the rpm_limit")
    assert answered.cost_usd == side_cost("r/strong", "l/mid")
    assert ledger.spent_usd("cap") == answered.cost_usd and ledger.held_usd("cap") == 0.0  # the refused pair: 0.0
    assert [r["cost_usd"] for r in monitor.records] == [0.0, answered.cost_usd]  # no budget record
    # the refused pair's admitted root call stays counted in its window, as the answered pair's calls are
    assert lim.counts("r/strong") == counts(2, 2 * ROOT_CALL) and lim.counts("l/mid") == counts(1, LEAF_CALL)


# --- 7 v1.818, nits 4 and 2: a late call's check order, and the annotation --------------------------------------------

@pytest.mark.parametrize("args", [("l/mid", 10), ("l/cheap", -1), (None, True)], ids=["side", "tokens", "both"])
def test_a_late_reserve_is_refused_as_late_before_its_arguments_are_checked(args):
    kept = []

    def run(root, leaf, messages, reserve):
        kept.append(reserve)
        return {"text": "answer", **SIDES}

    lim = limiter(LIMITS)
    ex, _ = executor(lim)
    assert ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run, harness_reserves=True).model == FIRST
    [reserve] = kept
    with pytest.raises(ValueError, match="^reserve was called after its pair's harness call ended$"):
        reserve(*args)
    assert all(lim.counts(model) == counts() for model in ROOTS + LEAVES)


def test_the_harness_parameter_is_annotated_for_three_arguments_or_four():
    for method in (Executor.call_pair, Executor._run_pair):
        assert inspect.signature(method).parameters["harness"].annotation == "Callable[..., Mapping]"
    assert (inspect.signature(Executor.call_delegated).parameters["harness"].annotation
            == "Optional[Callable[..., Mapping]]")
    source = (ROOT / "model_routing" / "executor.py").read_text(encoding="utf-8")
    assert "Callable[[str, str, List[dict]], Mapping]" not in source


# --- the words v1.819 restates, and the CHANGELOG and Status lines ----------------------------------------------------

def _bullet():
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    lines = seven.rstrip("\n").split("\n")
    # it ended 7 until v1.821 (row T100), whose sub-bullet of v1.818's tests follows it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    assert lines[-61].startswith("  - v1.818 a harness reserves its own side calls ")
    assert lines[-60].startswith("  - v1.821 the tests of v1.818's reserving harness (row T100, ")
    # forty-one further from the end of 7 from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3,
    # DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10),
    # whose bullets and sub-bullets end it
    return lines[-61]  # one further from the end of 7 from v1.873 (row BUDGET7a), whose sub-bullet follows v1.821's


def test_design_7_v1_818_says_what_v1_819_restates():
    bullet = _bullet()
    for said in ("(`reserve was called after its pair's harness call ended`), checked in the order ended, side, "
                 "tokens (added at v1.819, row T99); with no limiter",
                 "A harness may call `reserve` from threads it starts, as the limiter takes its lock, but a call "
                 "still running when the harness call ends may be counted, and its refusal's move added to the "
                 "call's `throttle_moves`, after its pair's record is written, so a harness ends its threads first "
                 "(added at v1.819, row T99); ",  # v1.821 (row T100) goes on: where such a move shows
                 "So such a pair is never refused by the limiter before its run (a ledger may still refuse its hold; "
                 "restated at v1.819, row T99): it holds its estimate (v1.681)",
                 "writes no throttle record (v1.814), so `report(..., rate_limited=True)` counts it in no "
                 "`rate_limited_calls`, which 8.3 v1.815 reads from throttle records alone, though its attempt "
                 "records carry `throttled` (added at v1.819, row T99). ",
                 "so an existing harness runs as at v1.817; from v1.819 (row T99) the `harness` parameter is "
                 "annotated `Callable[..., Mapping]` (`Optional` on `.call_delegated`), as it takes three arguments "
                 "or four. ",
                 "a strict budget still meets a pair with no billing bound (v1.681); a refusal let out after side "
                 "calls its handle admitted leaves, as a pair's `ProviderError` does (v1.678 and v1.681; v1.681 cited "
                 "from v1.821, row T100), an `error` attempt of "
                 "zero tokens and cost 0.0, its hold settled at 0.0, while those calls stay counted in their windows "
                 "and their provider may have billed them (added at v1.819, row T99). "):
        assert bullet.count(said) == 1, said
    assert "never refused before its run" not in bullet
    # the Tests clause, and with it the words below, moved to v1.821's sub-bullet (row T100)
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # one further from the end of 7 from v1.873 (row BUDGET7a), whose sub-bullet follows v1.821's
    # forty-one further from the end of 7 from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3,
    # DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10),
    # whose bullets and sub-bullets end it
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    moved = DESIGN.read_text(encoding="utf-8").split("\n## 8. Monitoring")[0].rstrip("\n").split("\n")[-60]
    assert moved.count("; the docstrings; the spec, CHANGELOG and Status lines; from v1.819 (row T99, "
                       "tests/test_harness_reserves_pins.py), another `RateLimited` raised after a caught "
                       "refusal") == 1
    assert ", a late call's check order and the annotation; from v1.821 (row T100, " in moved
    assert len(bullet.encode("utf-8")) <= 6_000 and bullet.isascii()


def test_the_changelog_holds_v1_819_and_its_clause_left_the_status_line():
    # named test_the_changelog_and_the_status_line_hold_v1_819 until v1.824 (row E28b), whose clause pushed
    # v1.819's out of the line
    # named test_the_changelog_ends_with_v1_819_and_the_status_line_leads_with_it until v1.820 (row DOC67), whose
    # CHANGELOG line follows it and whose Status clause leads
    # one further from the end from v1.820 (row DOC67), whose CHANGELOG line ends the file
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
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-384]
    assert line.startswith("- v1.819 (2026-12-05): docs, code and tests (7, row T99, review iter-721 should-fix 1 to "
                           "3, nits 1 to 5). DESIGN 7 v1.818 says a call its reserving harness's refusals end is in no "
                           "`rate_limited_calls` count, ")
    assert line.endswith("; no behaviour, README transcript or evidence file changes.")
    assert len(line.encode("utf-8")) <= 600 and line.isascii()
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    # its clause was the line's last from v1.823 (row T101) and left it at v1.824 (row E28b)
    assert "; v1.819, " not in status and "(row T99)" not in status
    assert status.count("; v1.") == 4 and "; v1.818, " not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")


def test_the_lines_of_this_file_and_the_v1_818_file_are_at_most_120_columns():
    for name in ("test_harness_reserves_pins.py", "test_harness_reserves.py"):
        rows = (ROOT / "tests" / name).read_text(encoding="utf-8").split("\n")
        assert max(len(row) for row in rows) <= 120, name
