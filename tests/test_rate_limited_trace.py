"""DESIGN 4.6 and 7 v1.793 (row T86, review iter-685 should-fix 4 and nit 5): a call a rate limiter refuses whole.

From v1.792 a call whose every route entry the limiter refuses writes no record and raises a `RateLimited` that named
only the last entry. From v1.793 the `RateLimited` that `.call` raises when its last entry tried is refused carries
`.throttle_moves`, a tuple of copies of every entry the limiter refused in the call, in order, and one that `reserve`
raises has `.attempts` `()`, `.decision` None and `.throttle_moves` `()`, as `BudgetExceeded` has the first two. No
record changes. Committed ahead of the code (v1.793 red commit): every test below but the last fails on v1.792 with an
`AttributeError` or an assertion.

From v1.808 (row T87, review iter-686 nits 1 to 3, 5 and 6, docs and tests) DESIGN 7 v1.793 says a call refused after
errors names every refusal of the call, each error's record only those before it, and 7 v1.792's Stated limits that a
call ending in a `BudgetExceeded` after a rate refusal names it only on later attempt records; `.call`'s docstring
raises "a" `RateLimited`, and the copies test is named for what it can pin.
"""

from pathlib import Path

import pytest

from model_routing import (Budget, BudgetExceeded, BudgetLedger, Completion, Executor, FakeProvider, Model,
                           ProviderError, RateLimited, RateLimiter, Registry, Router, Stats, Task)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MESSAGES = [{"role": "user", "content": "x"}]
SIZE = 1000  # every call below passes prompt_tokens=SIZE, so with the default 200 output tokens its bound is 1,200

# fiction prices, USD per 1M tokens: all three clear the bar, so the route is f/a, then f/b, then f/c, cheapest first
A = Model("f/a", "fa", 1.0, 5.0, 100_000)
B = Model("f/b", "fb", 3.0, 15.0, 100_000)
C = Model("f/c", "fc", 5.0, 25.0, 100_000)
D = Model("f/d", "fd", 7.0, 35.0, 100_000)  # v1.808: only the two-error test routes it, on a task of its own


class Log:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


def _router():
    stats = Stats()
    tasks = {"o": Task("o", 0.8), "b": Task("b", 0.8, batchable=True)}
    for name in tasks:
        stats.add(name, "f/a", 95, 100)
        stats.add(name, "f/b", 97, 100)
        stats.add(name, "f/c", 98, 100)
    return Router(Registry([A, B, C]), tasks, stats)


def _ok(messages):
    return Completion("ok", 1000, 200)


def _fail(messages):
    raise ProviderError("down")


def _executor(limiter, script=None, router=None, ledger=None):
    log, ids = Log(), iter(f"c{i}" for i in range(100))
    provider = FakeProvider(script or {"f/a": _ok, "f/b": _ok, "f/c": _ok})
    executor = Executor(router or _router(), provider, monitor=log, clock=lambda: 0.0,
                        now=lambda: "2026-12-04T00:00:00Z", id_factory=lambda: next(ids), random=lambda: 0.0,
                        rate_limiter=limiter, ledger=ledger)
    return executor, provider, log


def _limiter(limits, batch_share=0.5):
    return RateLimiter(limits, batch_share=batch_share, clock=lambda: 0.0)


def _move(model, limit="rpm_limit", batch=False):
    return {"entry": model, "model": model, "limit": limit, "batch": batch}


# --- 4.6 v1.793: the defaults on a RateLimited that reserve raises --------------------------------------------------

def test_a_rate_limited_that_reserve_raises_has_no_attempts_no_decision_and_no_throttle_moves():
    limiter = _limiter({"f/a": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    with pytest.raises(RateLimited) as caught:
        limiter.reserve("f/a", 0)
    refused = caught.value
    assert (refused.attempts, refused.decision, refused.throttle_moves) == ((), None, ())
    assert isinstance(refused.attempts, tuple) and isinstance(refused.throttle_moves, tuple)
    built = RateLimited("f/a", "tpm_limit", True, 7, 2.5)
    assert (built.attempts, built.decision, built.throttle_moves) == ((), None, ())
    # the message and the v1.786 attributes keep their bytes
    assert str(built) == "'f/a' would pass the batch share of its tpm_limit: 7 used of 2.5 in the window"
    assert (built.model, built.limit, built.batch, built.used, built.allowed) == ("f/a", "tpm_limit", True, 7, 2.5)


def test_the_rate_limited_docstring_names_the_three_attributes():
    doc = RateLimited.__doc__
    for name in ("``attempts``", "``decision``", "``throttle_moves``"):
        assert doc.count(name) == 1, name
    assert "7 v1.793" in doc


# --- 7 v1.793: the raised RateLimited names every refused entry -----------------------------------------------------

def test_a_call_whose_every_entry_is_refused_names_each_refused_entry_in_order():
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/b": {"rpm_limit": 1}, "f/c": {"tpm_limit": 10 ** 6}},
                       batch_share=0)
    executor, provider, log = _executor(limiter)
    with pytest.raises(RateLimited) as caught:
        executor.call("b", MESSAGES, prompt_tokens=SIZE)
    refused = caught.value
    assert (refused.model, refused.limit, refused.batch) == ("f/c", "tpm_limit", True)  # the raised one is the last
    assert refused.throttle_moves == (_move("f/a", batch=True), _move("f/b", batch=True),
                                      _move("f/c", "tpm_limit", batch=True))
    assert refused.attempts == () and (refused.decision.primary, refused.decision.fallbacks) == ("f/a", ("f/b", "f/c"))
    # no record until v1.814 (row BUDGET4b), the exception being the trace; from it the call's throttle record alone
    assert provider.calls == [] and [r["throttle_event"] for r in log.records] == ["refused"]


def test_a_refusal_after_an_error_names_the_refusals_before_the_error_and_its_own():
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/c": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    limiter.reserve("f/c", 0)
    executor, provider, log = _executor(limiter, {"f/a": _ok, "f/b": _fail, "f/c": _ok})
    with pytest.raises(RateLimited) as caught:
        executor.call("o", MESSAGES, prompt_tokens=SIZE)
    refused = caught.value
    assert refused.model == "f/c" and [(a.model, a.outcome) for a in refused.attempts] == [("f/b", "error")]
    assert refused.throttle_moves == (_move("f/a"), _move("f/c"))
    # f/b's error record names the refusal before it, as v1.792 wrote it; v1.814's throttle record follows
    record, throttle = log.records
    assert throttle["throttle_moves"] == [_move("f/a"), _move("f/c")]
    assert (record["model"], record["outcome"], record["final"]) == ("f/b", "error", False)
    assert record["throttled"] is True and record["throttle_moves"] == [_move("f/a")]
    assert [model for model, _ in provider.calls] == ["f/b"]


def test_the_moves_on_the_exception_are_dicts_and_a_write_to_one_changes_no_record():
    # v1.808 (review iter-686 nit 1): what this pins is the type, a tuple of dicts, and that a write to a raised move
    # reaches no record; the copy itself is not observable, since each record copies its moves when written (8.1
    # v1.792) and the call's own list is dead once the exception is raised, so a tuple of that list's own dicts passes
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/c": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    limiter.reserve("f/c", 0)
    executor, _, log = _executor(limiter, {"f/a": _ok, "f/b": _fail, "f/c": _ok})
    with pytest.raises(RateLimited) as caught:
        executor.call("o", MESSAGES, prompt_tokens=SIZE)
    moves = caught.value.throttle_moves
    assert type(moves) is tuple and all(type(move) is dict for move in moves)
    assert moves[0] is not log.records[0]["throttle_moves"][0]
    moves[0]["entry"] = "changed"
    assert log.records[0]["throttle_moves"] == [_move("f/a")]


def test_the_executor_and_call_docstrings_name_the_rate_limited_a_call_raises():
    for doc in (Executor.__doc__, Executor.call.__doc__):
        assert doc.count(":class:`RateLimited`") == 1
        assert doc.count("``.throttle_moves``") == 1
        assert "v1.793" in doc
    # v1.808 (review iter-686 nit 5): `.call`'s "that" had no antecedent in its own docstring
    words = " ".join(Executor.call.__doc__.split())
    assert words.count("a call whose last entry tried is refused raises a :class:`RateLimited`, with "
                       "``.attempts``") == 1
    assert "raises that" not in words


# --- 7 v1.808 (row T87, review iter-686 nits 2 and 3): the shapes the restated sentences name ------------------------

def test_a_refusal_between_two_errors_is_on_the_raised_moves_and_each_error_record_names_only_those_before_it():
    # route f/a, f/b, f/c, f/d: f/a fails, f/b is refused, f/c fails, f/d is refused, so the call raises at f/d
    stats = Stats()
    for model, wins in (("f/a", 95), ("f/b", 96), ("f/c", 97), ("f/d", 98)):
        stats.add("w", model, wins, 100)
    router = Router(Registry([A, B, C, D]), {"w": Task("w", 0.8, max_fallbacks=3)}, stats)
    limiter = _limiter({"f/b": {"rpm_limit": 1}, "f/d": {"rpm_limit": 1}})
    limiter.reserve("f/b", 0)
    limiter.reserve("f/d", 0)
    executor, provider, log = _executor(limiter, {"f/a": _fail, "f/b": _ok, "f/c": _fail, "f/d": _ok}, router)
    with pytest.raises(RateLimited) as caught:
        executor.call("w", MESSAGES, prompt_tokens=SIZE)
    refused = caught.value
    assert (refused.decision.primary, refused.decision.fallbacks) == ("f/a", ("f/b", "f/c", "f/d"))
    assert refused.model == "f/d" and refused.throttle_moves == (_move("f/b"), _move("f/d"))
    assert [(a.model, a.outcome) for a in refused.attempts] == [("f/a", "error"), ("f/c", "error")]
    first, second, throttle = log.records  # v1.814 (row BUDGET4b): the call's throttle record last
    assert throttle["throttle_moves"] == [_move("f/b"), _move("f/d")] and throttle["attempts"] == 2
    assert first["model"] == "f/a" and "throttled" not in first and "throttle_moves" not in first
    assert second["model"] == "f/c" and second["throttle_moves"] == [_move("f/b")]  # not f/d, refused after it
    assert [model for model, _ in provider.calls] == ["f/a", "f/c"]


@pytest.mark.parametrize("mode", ["refuse", "downgrade"])
def test_a_budget_exceeded_after_a_rate_refusal_names_the_refusal_nowhere(mode):
    # f/a's window holds its one request; f/b's bound, 1,000 x 3 + 200 x 15 = 6,000 per 1M, so 0.006 USD, and f/c's
    # 0.01 each pass 0.001, so a refuse budget raises at f/b and a downgrade move raises once the route ends at f/c
    limiter = _limiter({"f/a": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    executor, provider, log = _executor(limiter, ledger=BudgetLedger([Budget("cap", 0.001, mode)]))
    with pytest.raises(BudgetExceeded) as caught:
        executor.call("o", MESSAGES, prompt_tokens=SIZE)
    exc = caught.value
    assert exc.model == ("f/b" if mode == "refuse" else "f/c") and exc.attempts == ()
    assert not hasattr(exc, "throttle_moves")
    budgets = [r for r in log.records if "budget_event" in r]
    assert [r["model"] for r in budgets] == (["f/b"] if mode == "refuse" else ["f/b", "f/c"])
    assert len(budgets) == len(log.records)  # no attempt record, so f/a's refusal is named on no record
    assert all("throttled" not in r and "throttle_moves" not in r for r in budgets)
    assert provider.calls == []


def test_a_budget_exceeded_after_an_error_names_the_rate_refusal_on_the_error_record_alone():
    # review iter-706 nit 3: f/a is refused, f/b's 0.006 USD hold clears a 0.008 refuse budget and its call fails, and
    # f/c's 0.01 does not clear it, so the BudgetExceeded at f/c names f/a's refusal on f/b's error record alone
    limiter = _limiter({"f/a": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    executor, provider, log = _executor(limiter, {"f/a": _ok, "f/b": _fail, "f/c": _ok},
                                        ledger=BudgetLedger([Budget("cap", 0.008, "refuse")]))
    with pytest.raises(BudgetExceeded) as caught:
        executor.call("o", MESSAGES, prompt_tokens=SIZE)
    exc = caught.value
    assert exc.model == "f/c" and [(a.model, a.outcome) for a in exc.attempts] == [("f/b", "error")]
    assert not hasattr(exc, "throttle_moves")
    [attempt] = [r for r in log.records if "budget_event" not in r]
    assert (attempt["model"], attempt["outcome"], attempt["throttled"]) == ("f/b", "error", True)
    assert attempt["throttle_moves"] == [_move("f/a")]
    [budget] = [r for r in log.records if "budget_event" in r]
    assert (budget["budget_event"], budget["model"]) == ("refused", "f/c")
    assert "throttled" not in budget and "throttle_moves" not in budget
    assert [model for model, _ in provider.calls] == ["f/b"]


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

def test_design_and_changelog_state_v1_793_and_the_status_line_no_longer_holds_it():
    # one further from the end from v1.818 (row BUDGET6), whose sub-bullet ends 7
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet ends 7
    # named test_design_changelog_and_status_state_v1_793 until row T90 (at v1.808, review iter-697 nit 9's siblings):
    # v1.793's clause left the Status line at v1.798 (row BUDGET2c3b), its CHANGELOG line staying
    # from v1.794 (row BUDGET2c2a) its sub-bullet is second to last in 7, before v1.794's, its Status clause second;
    # from v1.795 (row BUDGET2c2b) third from last, before v1.794's and v1.795's, its Status clause third; from v1.797
    # (row BUDGET2c3a) fourth from last, before v1.797's too, its Status clause last on the line; from v1.798 (row
    # BUDGET2c3b) fifth from last, before v1.798's too, its Status clause off the line, its CHANGELOG line staying;
    # from v1.799 (row BUDGET2c3c) sixth from last, before v1.799's too; from v1.800 (row T89) seventh, before
    # v1.800's too; from v1.812 (row BUDGET3c) eighth, before v1.812's too; from v1.813 (row BUDGET4a) ninth,
    # before v1.813's too; from v1.814 (row BUDGET4b) tenth, before v1.814's too
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    lines = seven.rstrip("\n").split("\n")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # forty-one further from the end of 7 from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), whose
    # bullets
    # and sub-bullets end it
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    last = lines[-73]  # one further from the end of 7 from v1.873 (row BUDGET7a), whose sub-bullet follows v1.821's
    assert last.startswith("  - v1.793 a call refused whole (row T86, review iter-685 should-fix 4 and nit 5): ")
    # v1.792's sub-bullets end before it
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-74].startswith("  - Tests (tests/test_executor_rate_limits.py): ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-72].startswith("  - v1.794 a cascade under a rate limiter (row BUDGET2c2a, ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-71].startswith("  - v1.795 procedures under a rate limiter (row BUDGET2c2b, ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-70].startswith("  - v1.797 a hand-off under a rate limiter (row BUDGET2c3a, ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-69].startswith("  - v1.798 workflow steps under a rate limiter (row BUDGET2c3b, ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-68].startswith("  - v1.799 pairs under a rate limiter (row BUDGET2c3c, ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-67].startswith("  - v1.800 a pair route under a limiter and a budget (row T89, ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-66].startswith("  - v1.812 a 429 closes its model (row BUDGET3, part BUDGET3c, ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-64].startswith("  - v1.813 a refused call's ID (row BUDGET4, part BUDGET4a): ")
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    assert lines[-63].startswith("  - v1.814 a call refused whole leaves a record (row BUDGET4, part BUDGET4b): ")
    for said in ("also carries `.throttle_moves`, a tuple of `{\"entry\", \"model\", \"limit\", \"batch\"}` dicts, one "
                 "per entry the limiter refused in the call, in order, the raised refusal's own last",
                 "Each dict is a copy, so changing one changes no record's `throttle_moves` (8.1 v1.792).",
                 "A `RateLimited` that `reserve` raises has `.attempts`, `()`, `.decision`, None, and "
                 "`.throttle_moves`, `()`, as `BudgetExceeded` has `.attempts` and `.decision` (v1.596)",
                 # restated at v1.815 (row BUDGET4c): v1.814 adds the record and v1.815 `report`'s count
                 "No throttle record was added at v1.793, so 8.1 was unchanged then",
                 "from v1.815 `report` counts them on request (8.3 v1.815) (restated at v1.815, row BUDGET4c",
                 "Without a limiter every decision, record, budget record and exception keeps its v1.792 bytes",
                 "Tests (tests/test_rate_limited_trace.py)"):
        assert last.count(said) == 1, said
    [limits] = [x for x in lines if x.startswith("  - Stated limits: a reservation the ledger then refuses ")]
    # restated at v1.815 (row BUDGET4c): the call's throttle record names them too, from v1.814
    assert limits.count("named only on the later records, from v1.793 (below) on the raised `RateLimited` and from "
                        "v1.814 on its call's throttle record") == 1
    # from v1.808 (row T87) the v1.793 clause no longer ends the line: the BudgetExceeded clause follows it
    assert limits.count("(restated at v1.793, row T86, review iter-685 should-fix 4; restated at v1.815, row "
                        "BUDGET4c: to v1.813 such a call wrote no record, and the records alone could not count "
                        "it); ") == 1
    assert "names only the last" not in design
    assert design.count("From 7 v1.793 it also has `.attempts`, `()`, `.decision`, None, and `.throttle_moves`, `()`, "
                        "which `.call` sets on the one it raises (row T86).") == 1  # 4.6's class RateLimited bullet
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    assert status.count("(row BUDGET2c2a); v1.793, spec, code and tests: the `RateLimited` that `.call` raises when "
                        "the limiter refuses its last entry tried carries `.throttle_moves`, ") == 0  # left at v1.798
    # v1.792's clause left the line at v1.797 (row BUDGET2c3a), v1.793's at v1.798 (row BUDGET2c3b), v1.794's at
    # v1.799 (row BUDGET2c3c), v1.795's at v1.800 (row T89) and v1.796's at v1.801 (row DOC65), so v1.797's ended it
    # (review iter-692 nit 1)
    assert "v1.792, spec, code and tests: " not in status and status.isascii()
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-410].startswith("- v1.793 (2026-12-04): spec, code and tests (4.6, 7, row T86). The `RateLimited` "
                                    "that `.call` raises when the limiter refuses its last entry tried carries "
                                    "`.throttle_moves`, ")
    assert changelog[-410].endswith(" No route, decision, record, README transcript or evidence file changes.")
    assert len(changelog[-410].encode("utf-8")) <= 600 and changelog[-410].isascii()
    assert changelog[-411].startswith("- v1.792 (2026-12-04): ")


def test_design_and_changelog_state_v1_808_and_its_clause_has_left_the_status_line():
    # named test_design_changelog_and_status_state_v1_808 until row T131a (at v1.1134, review iter-1124 should-fix 2)
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    [bullet] = [x for x in seven.split("\n") if x.startswith("  - v1.793 a call refused whole (row T86, ")]
    for said in ("so a call whose every entry is refused names each of them, and one refused after an error names "
                 "every refusal of the call, those before an error included, while each error's record names only "
                 "the refusals before it (restated at v1.808, row T87, review iter-686 nit 2: it described a call "
                 "with one error). Each dict is a copy",
                 "the moves as dicts a write to which changes no record (restated at v1.808, review iter-686 nit 1: a "
                 "copy itself is not observable, since each record copies its moves when written); the two "
                 "docstrings; from v1.808 (row T87) a refusal between two errors and a `BudgetExceeded` after a "
                 "refusal; the spec, CHANGELOG and Status lines."):
        assert bullet.count(said) == 1, said
    assert "which the error's record names too, and its own" not in design and "the moves as copies" not in design
    [limits] = [x for x in seven.split("\n") if x.startswith("  - Stated limits: a reservation the ledger then ")]
    assert limits.endswith("; and a call that ends in a `BudgetExceeded` after a rate refusal, a `refuse` budget's or "
                           "a `downgrade` move's (v1.596), names that refusal only on the attempt records written "
                           "after it, since its budget records (8.1 v1.598) carry no `throttle_moves` and the "
                           "exception no `.throttle_moves`, so one that wrote no attempt record after it names it "
                           "nowhere (v1.808, row T87, review iter-686 nit 3).")
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads
    # its clause came second from v1.809 (row T91), was the last from v1.812 (row BUDGET3c) and left the line at
    # v1.813 (row BUDGET4a), its CHANGELOG line staying
    assert "; v1.808, " not in status and "(row T87)" not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and status.isascii()
    assert "v1.803, docs and tests: " not in status  # v1.803's clause left the line at v1.808
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-395].startswith("- v1.808 (2026-12-05): docs and tests (7, row T87, review iter-686 nits 1 to 3, 5 "
                                    "and 6). ")
    assert changelog[-395].endswith(" No code behaviour, route, decision, record, README transcript or evidence file "
                                  "changes.")
    assert len(changelog[-395].encode("utf-8")) <= 600 and changelog[-395].isascii()
    assert changelog[-396].startswith("- v1.807 (2026-12-04): ")
