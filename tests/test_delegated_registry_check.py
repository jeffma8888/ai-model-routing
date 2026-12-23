"""DESIGN 7 v1.906 (row VAL2): `.call_delegated` given no `harness` checks each route entry against the registry.

At v1.905 a decision built by hand (13.6's fields are public) whose route named an ID no registry holds, a cascade's,
a procedure's or a typo, sent that ID, once a call reached it, to the caller's provider as a model, and the cost
lookup or a monitor's record then raised `KeyError` (rows T143 to T144 and DOC86 to DOC88 pinned it in
tests/test_executor_deadline_later_calls_paths.py). From v1.906
the first such entry of `(route.primary, *route.fallbacks)` raises `ValueError` naming it, after the reserved-tag check
and before the `deadline_s` check, any clock read, ID, reservation, hold, provider call or record. A pair decision keeps
v1.684's and v1.685's checks, and every decision from `decide_delegation` runs as before. Committed ahead of the code
(v1.906 red commit): on v1.905 each refusal test here fails, the provider being called with the ID.
"""

import dataclasses
from pathlib import Path

import pytest

from model_routing import (Budget, BudgetLedger, Completion, Executor, FakeProvider, RateLimiter, Router, Stats)
from model_routing.delegation import DELEGATE, DelegationDecision
from test_call_delegated_pair import decide as decide_pair
from test_call_pair import TS as PAIR_TS, harness
from test_cascade_rate_limits import CID, _router as cascade_router
from test_executor_deadline_later_calls_paths import BRIEF, NAMED_ID
from test_executor_health import Clock
from test_provider_options import HIGH, MESSAGES, load, review_task, row
from test_select_pair import router as pair_router
from test_workflow_rate_limits import TS, Log

ROOT = Path(__file__).resolve().parents[1]
DESIGN, CHANGELOG = ROOT / "DESIGN.md", ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
TYPO = "f/typo"
ENTRIES = pytest.mark.parametrize("entry", [CID, NAMED_ID, TYPO], ids=["cascade", "procedure", "typo"])
DEADLINES = pytest.mark.parametrize("deadline_s", [None, 10.0], ids=["no-deadline", "deadline"])
BUDGETS = pytest.mark.parametrize("budget", [Budget("w", 1.0, "warn"), Budget("s", 1.0, "refuse", strict=True)],
                                  ids=["warn", "strict"])


def _message(entry):
    return f"delegate route entry {entry!r} is no registry model, so a hand-off given no harness cannot run it"


class _Ledger(BudgetLedger):
    """Keeps the model of each hold."""

    def __init__(self, budgets):
        super().__init__(budgets)
        self.held = []

    def reserve(self, task, tags, estimate_usd, model=None, **extra):
        self.held.append(model)
        return super().reserve(task, tags, estimate_usd, model, **extra)


class _Limiter(RateLimiter):
    """Keeps the model of each reservation; every registry model may take 100 a minute."""

    def __init__(self):
        super().__init__({m: {"rpm_limit": 100} for m in ("f/c", "f/s", "f/p")}, clock=lambda: 0.0)
        self.reserved = []

    def reserve(self, model, tokens, *, batch=False):
        self.reserved.append(model)
        return super().reserve(model, tokens, batch=batch)


def _run(primary=None, fallbacks=None, budget=None, decide=None):
    """decide_delegation's hand-off for task t (route f/p then f/s) given ``decide``'s keywords, its primary and
    fallbacks replaced when given, on an executor with a monitor, a ledger and a rate limiter; every model, and every
    ID, answers "ok" at once."""
    router = cascade_router()
    decision = router.decide_delegation("t", "f/s", "cost_effective", context_tokens=5000, brief_tokens=100,
                                        result_tokens=20, **(decide or {}))
    route = decision.route
    route = dataclasses.replace(route, primary=route.primary if primary is None else primary,
                                fallbacks=route.fallbacks if fallbacks is None else fallbacks)
    decision = dataclasses.replace(decision, route=route)
    ok = lambda messages: Completion("ok", 1000, 200)  # noqa: E731
    provider = FakeProvider({m: ok for m in ("f/c", "f/s", "f/p", CID, NAMED_ID, TYPO)})
    clock, ids, log = Clock(), [], Log()
    ledger, limiter = _Ledger([budget or Budget("w", 1.0, "warn")]), _Limiter()
    executor = Executor(router, provider, monitor=log, clock=clock, now=lambda: TS,
                        id_factory=lambda: ids.append("h") or f"h{len(ids)}", ledger=ledger, rate_limiter=limiter)
    seen = dict(provider=provider, clock=clock, ids=ids, log=log, ledger=ledger, limiter=limiter)
    return executor, decision, seen


def _untouched(seen):
    assert seen["provider"].calls == [] and seen["clock"].reads == 0 and seen["ids"] == []
    assert seen["log"].records == [] and seen["ledger"].held == [] and seen["limiter"].reserved == []


def _kwargs(deadline_s):
    return {} if deadline_s is None else {"deadline_s": deadline_s}


def test_the_entries_are_no_registry_models_and_the_route_s_are():
    registry = cascade_router().registry
    assert all(entry not in registry for entry in (CID, NAMED_ID, TYPO))
    assert all(model in registry for model in ("f/c", "f/s", "f/p"))


@ENTRIES
@DEADLINES
@BUDGETS
def test_a_primary_outside_the_registry_is_refused_before_any_call(entry, deadline_s, budget):
    executor, decision, seen = _run(entry, (), budget)
    with pytest.raises(ValueError) as raised:
        executor.call_delegated(decision, BRIEF, **_kwargs(deadline_s))
    assert str(raised.value) == _message(entry)
    _untouched(seen)


@ENTRIES
@DEADLINES
def test_a_fallback_outside_the_registry_is_refused_before_the_registry_primary_runs(entry, deadline_s):
    """The registry primary answers, so at v1.905 no call reached the fallback and the hand-off returned."""
    executor, decision, seen = _run("f/p", (entry,))
    with pytest.raises(ValueError) as raised:
        executor.call_delegated(decision, BRIEF, **_kwargs(deadline_s))
    assert str(raised.value) == _message(entry)
    _untouched(seen)


def test_the_first_of_two_entries_outside_the_registry_is_named():
    executor, decision, seen = _run("f/p", (TYPO, CID))
    with pytest.raises(ValueError, match="^delegate route entry 'f/typo' is no registry model"):
        executor.call_delegated(decision, BRIEF)
    _untouched(seen)


@pytest.mark.parametrize("deadline_s", [0, -1.0, float("nan"), True, "10"], ids=["zero", "negative", "nan", "bool",
                                                                                  "str"])
def test_a_bad_deadline_beside_such_an_entry_raises_this_error_first(deadline_s):
    executor, decision, seen = _run(TYPO)
    with pytest.raises(ValueError) as raised:
        executor.call_delegated(decision, BRIEF, deadline_s=deadline_s)
    assert str(raised.value) == _message(TYPO)
    _untouched(seen)


def test_a_reserved_tag_beside_such_an_entry_raises_its_own_error():
    executor, decision, seen = _run(TYPO)
    with pytest.raises(ValueError) as raised:
        executor.call_delegated(decision, BRIEF, tags={"parent": "x"})
    assert str(raised.value) == "tag names parent are set by call_delegated; pass other names"
    _untouched(seen)


@pytest.mark.parametrize("decide", [{}, {"work_calls": 3}, {"depth": 1}], ids=["one-call", "three-calls", "depth-1"])
def test_a_decision_from_decide_delegation_runs_as_before(decide):
    executor, decision, seen = _run(decide=decide)
    assert decision.mode == DELEGATE
    assert all(entry in executor.router.registry for entry in (decision.route.primary, *decision.route.fallbacks))
    result = executor.call_delegated(decision, BRIEF, deadline_s=10.0)
    assert (result.model, result.text) == (decision.route.primary, "ok")
    assert [model for model, _ in seen["provider"].calls] == [decision.route.primary]
    assert seen["ledger"].held == [decision.route.primary] and seen["limiter"].reserved == [decision.route.primary]
    assert seen["ids"] and seen["log"].records


def test_a_route_holding_a_variant_the_registry_holds_runs_as_before(tmp_path):
    registry = load(tmp_path, [row("v/m", variants={"high": {"provider_options": HIGH}}), row("w/p", family="w")])
    stats = Stats()
    stats.add("review", "v/m@high", 30, 30)
    router = Router(registry, {"review": review_task()}, stats)
    route = router.select("review")
    assert route.primary == "v/m@high" and "v/m@high" in registry
    decision = DelegationDecision("review", "cost_effective", "w/p", DELEGATE, "v/m@high", "delegate_cheaper", False,
                                  True, 0.002, 0.001, 0.0, 0.8, route)
    provider = FakeProvider({"v/m@high": lambda messages: Completion("ok", 10, 2)})
    executor = Executor(router, provider, clock=lambda: 0.0, now=lambda: TS, id_factory=lambda: "v")
    assert executor.call_delegated(decision, MESSAGES).model == "v/m@high"
    assert provider.call_options == [HIGH]


def _pair_executor():
    return Executor(pair_router(solo=False), FakeProvider({}), clock=lambda: 0.0, now=lambda: PAIR_TS,
                    id_factory=lambda: "p")


def test_a_pair_decision_given_no_harness_keeps_v1_684_s_error():
    decision = decide_pair()
    with pytest.raises(ValueError, match="is a pair: a pair from delegate_roots and delegate_leaves runs through a "
                                         "harness"):
        _pair_executor().call_delegated(decision, BRIEF)


def test_a_pair_decision_given_a_harness_keeps_v1_685_s_error_for_an_entry_outside_the_registry():
    decision = decide_pair()
    decision = dataclasses.replace(decision, route=dataclasses.replace(decision.route, fallbacks=(TYPO,)))
    calls = []
    with pytest.raises(ValueError) as raised:
        _pair_executor().call_delegated(decision, BRIEF, harness=harness(calls))
    assert str(raised.value) == ("route entry 'f/typo' does not split one way into a registry root and leaf joined "
                                 "by '+', so its root and leaf cannot be told apart")
    assert calls == []


# --- the docstring and the spec ---------------------------------------------------------------------------------------

def test_the_docstring_says_so():
    doc = " ".join(Executor.call_delegated.__doc__.split())
    assert doc.count("From v1.906, given no ``harness``, a route entry that is not in the registry (a cascade's or a "
                     "procedure's ID, say) raises ``ValueError`` naming it after the checks above and before the "
                     "``deadline_s`` check, any clock read, ID or call (DESIGN 7 v1.906).") == 1


def _seven():
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring")].rstrip("\n").split("\n")


def test_design_7_holds_the_v1_906_bullet_after_v1_905_s_and_before_v1_908_s():
    # named test_design_7_ends_with_the_v1_906_bullet_after_v1_905_s until v1.908 (row DEADLINE10), whose bullet and
    # two sub-bullets follow it
    lines = _seven()
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    assert lines[-16].startswith("- v1.905 a deadline for a cascade's strong leg ")
    bullet, limits, tests = lines[-13:-10]  # from v1.908 (row DEADLINE10)
    assert lines[-10].startswith("- v1.908 a procedure's `fn` reads the time left ")  # from v1.908 (row DEADLINE10)
    assert bullet.startswith("- v1.906 a hand-off's route checked against the registry (row VAL2; v1.11, v1.574, "
                             "v1.684, v1.734 and v1.905): ")
    for words in ("From v1.906, given no `harness`, the first entry of `(route.primary, *route.fallbacks)` that is not "
                  "in the registry (`entry in registry`, 4.1) raises `ValueError` (`delegate route entry 'x' is no "
                  "registry model, so a hand-off given no harness cannot run it`)",
                  "the reserved-tag one last, so before that check and before any clock read, ID, reservation, hold, "
                  "provider call or record",
                  "Given a `harness` the hand-off keeps v1.685's check",
                  "Why refuse the entry (row VAL2's option (a)) and not run it with null price fields (option (b)): ",
                  "`.call_workflow` already refuses a step route that is no registry model, cascade of its task or "
                  "procedure of the run before any ID (v1.734)",
                  "Not a breaking change by the Engineering rule: ",
                  "and returned when no call reached that entry, its registry primary answering, say; a check "
                  "made before any call cannot hang on which entry answers, so each such run now raises "
                  "`ValueError` before any call"):
        assert bullet.count(words) == 1, words
    assert limits.startswith("  - Stated limits: the check reads membership alone, ")
    for words in ("The docstring of `.call_delegated` says so.",
                  "7 v1.905's sentences on a decision built by hand naming a cascade's or a procedure's ID describe "
                  "v1.905 alone"):
        assert limits.count(words) == 1, words
    assert tests.startswith("  - Tests (tests/test_delegated_registry_check.py): ")
    assert tests.endswith("; the docstring; the spec, CHANGELOG and Status lines.")
    for line in (bullet, limits, tests):
        assert line.isascii() and not any(d in line for d in NO_DASH)
    assert sum(x.startswith("- v1.906 ") for x in lines) == 1


def test_design_7_v1_574_v1_684_and_v1_905_point_to_v1_906():
    seven = "\n".join(_seven())
    for words in ("the cost lookup after it raises `KeyError` as before (review iter-421 nit 1; from v1.906 "
                  "`.call_delegated` given no `harness` refuses such an entry before any call, v1.906; pointer added "
                  "at v1.906, row VAL2)",
                  "(its provider called before the cost lookup raises, review iter-421 nit 1; from v1.906 refused "
                  "before any call, v1.906; pointer added at v1.906, row VAL2)",
                  "From v1.906 a hand-off given no `harness` refuses a route entry no registry holds before any call, "
                  "so the sentences above on a decision built by hand naming a cascade's or a procedure's ID describe "
                  "v1.905 alone (v1.906; pointer added at v1.906, row VAL2).",
                  "provider failing or answering (the tests of rows T143 to T144 and DOC86 to DOC88 restated at "
                  "v1.906 as its refusal before any call, v1.906; pointer added at v1.906, row VAL2); the docstring;"):
        assert seven.count(words) == 1, words


def test_the_changelog_holds_v1_906_before_v1_907_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_comes_second until v1.911 (row DOC90), whose clause leads, pushing this one off
    # named test_the_changelog_ends_with_v1_906_and_the_status_line_leads_with_it until v1.907 (row DOC84),
    # whose line follows it and whose clause leads
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert last[-180].startswith("- v1.905 (2026-12-11): ")
    line = last[-179]
    assert last[-178].startswith("- v1.907 (2026-12-11): ")  # from v1.907 (row DOC84)
    assert last[-177].startswith("- v1.908 (2026-12-11): ")  # from v1.908 (row DEADLINE10)
    assert last[-176].startswith("- v1.909 (2026-12-11): ")  # from v1.909 (row DOC89)
    assert last[-175].startswith("- v1.910 (2026-12-11): ")  # from v1.910 (row ENSEMBLE1a)
    assert last[-174].startswith("- v1.911 (2026-12-11): ")  # from v1.911 (row DOC90)
    assert last[-173].startswith("- v1.912 (2026-12-11): ")  # from v1.912 (row ENSEMBLE1b)
    assert line.startswith("- v1.906 (2026-12-11): spec, code and tests (7, row VAL2). `.call_delegated` given no "
                           "`harness` checks each entry of its decision's route against the registry")
    assert line.count("raises `ValueError` before the `deadline_s` check, any clock read, ID, hold, reservation, "
                      "provider call or record, where v1.905 sent that ID, once a call reached it, to the provider "
                      "as a model") == 1
    assert line.isascii() and len(line.encode("utf-8")) <= 600 and not any(d in line for d in NO_DASH)
    assert sum(x.startswith("- v1.906 ") for x in last) == 1
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")  # from v1.913 (row ENSEMBLE2), whose clause leads
    assert "; v1.907, " not in status and "(row DOC84)" not in status  # from v1.912 (row ENSEMBLE1b)
    assert "; v1.906, " not in status and "(row VAL2)" not in status  # from v1.911 (row DOC90)
    assert "; v1.905, " not in status and "(row DEADLINE9)" not in status  # from v1.910 (row ENSEMBLE1a)
    assert status.endswith("with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "(row DEADLINE7)" not in status and status.isascii()
