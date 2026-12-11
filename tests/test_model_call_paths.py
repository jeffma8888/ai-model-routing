"""Row DOC85: DESIGN 7's v1.584 and v1.595 sentences and 8.1's v1.584 key name the paths each kind of model call
runs from, as the executor makes them.

A plain entry's attempt runs from `.call`, `.call_delegated` and each `.call_workflow` step; a cascade's cheap and
strong legs and a procedure's model calls run from `.call` and each `.call_workflow` step, since a hand-off runs
neither (7 v1.905, tests/test_executor_deadline_later_calls_paths.py). tests/test_pricing_basis_records.py pins
`.call` and `.call_delegated`; this file pins the four sentences, and a `.call_workflow` step's cascade legs and
procedure calls on a self-hosted model, each writing `pricing_basis` and taking a hold settled at its cost.
"""

import itertools
import re
from pathlib import Path

from model_routing import (Budget, BudgetLedger, Completion, Executor, FakeProvider, Model, Registry, Router,
                           estimate_prompt_tokens)

from test_executor_deadline_later_calls_paths import (CASCADE_ROUTES, PROCEDURE_ROUTES, TWICE, TWICE_ID, UP,
                                                      _pinned)
from test_executor_time_left import _attempts
from test_workflow_rate_limits import CASCADE, MESSAGES, PRICES, TS, Log, _router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"

# each sentence's opening, the heading of the section that holds it, and the clause that names its paths
SENTENCES = [
    ("- v1.584 pricing basis (row SELF1c): an attempt on a self-hosted model", "## 7. ",
     "a plain entry's from `.call`, `.call_delegated` or a `.call_workflow` step, or a cascade's cheap or strong one "
     "or a procedure's model call from `.call` or a `.call_workflow` step (a hand-off runs neither, v1.905), writes"),
    ("  - One step serves every model call:", "## 7. ",
     "a plain entry's attempt, from `.call`, `.call_delegated` and each `.call_workflow` step, and a cascade's cheap "
     "and strong attempts and a procedure's model calls, from `.call` and each `.call_workflow` step (a hand-off runs "
     "neither, v1.905)."),
    ("  - Hold: before each provider call,", "## 7. ",
     "a plain entry's from `.call`, `.call_delegated` or a `.call_workflow` step, or a cascade's cheap or strong leg "
     "or a procedure's model call from `.call` or a `.call_workflow` step (a hand-off runs neither, v1.905), the "
     "executor reserves"),
    ("- v1.584 `pricing_basis` (str,", "### 8.1 ",
     "a plain entry's attempt, from `.call`, `.call_delegated` and each `.call_workflow` step, and a cascade's cheap "
     "or strong attempt and a procedure's model call, from `.call` and each `.call_workflow` step (7 v1.905: a "
     "hand-off runs neither)."),
]
# the v1.584 and v1.595 wording, which read distributively names a hand-off that runs a leg or a procedure
OLD = ("from `.call` or `.call_delegated`", "from `.call` and `.call_delegated`")


def _section(text, heading):
    start = text.index("\n" + heading) + 1
    rest = text[start + len(heading):]
    ends = [rest.index("\n" + mark) for mark in ("## ", "### ") if "\n" + mark in rest]
    return text[start:start + len(heading) + min(ends)]


def test_each_sentence_names_the_paths_its_calls_run_from():
    design = DESIGN.read_text(encoding="utf-8")
    for opening, heading, clause in SENTENCES:
        [line] = [text for text in design.splitlines() if text.startswith(opening)]
        assert line in _section(design, heading), opening
        assert line.count(clause) == 1, opening
        assert not any(old in line for old in OLD), opening


def test_no_clause_of_design_names_a_hand_off_beside_a_leg_or_a_procedure_as_the_old_sentences_did():
    # a clause ends at "; " or at a full stop before a space; v1.584's and v1.595's four were the only ones
    design = DESIGN.read_text(encoding="utf-8")
    clauses = [part for line in design.splitlines() for part in re.split(r"; |(?<=[a-z)`])\. ", line)]
    held = [part for part in clauses if any(old in part for old in OLD)]
    assert held  # the phrases still name plain paths, for example a refused provider key's `ValueError` (7 v1.574)
    assert [part[:80] for part in held if "cascade" in part or "procedure" in part] == []


class _Spy(BudgetLedger):
    """A warn ledger that keeps each hold's task, model and estimate, and each settle's cost."""

    def __init__(self):
        super().__init__([Budget("w", 100.0, "warn")])
        self.held, self.settled = [], []

    def reserve(self, task, tags, estimate_usd, model=None, **extra):
        self.held.append((task, model, estimate_usd))
        return super().reserve(task, tags, estimate_usd, model, **extra)

    def settle(self, hold, cost_usd):
        self.settled.append(cost_usd)
        return super().settle(hold, cost_usd)


def _hosted_router(**check):
    """test_workflow_rate_limits' router with f/small self-hosted at the same prices."""
    base = _router(**check)
    registry = Registry([Model("f/small", "small", *PRICES["f/small"], 100_000, pricing_basis="self_hosted"),
                         Model("f/large", "large", *PRICES["f/large"], 100_000)])
    return Router(registry, base.tasks, base.stats)


def _run(router, routes, **kwargs):
    log, counter, ledger = Log(), itertools.count(), _Spy()
    provider = FakeProvider({"f/small": lambda messages: Completion("E", 1000, 100),
                             "f/large": lambda messages: Completion("C", 2000, 300)})
    executor = Executor(router, provider, monitor=log, clock=lambda: 0.0, now=lambda: TS,
                        id_factory=lambda: f"id{next(counter)}", ledger=ledger)
    run = executor.call_workflow(_pinned(executor, routes), MESSAGES, **kwargs)
    return run, provider, log, ledger


def test_a_workflow_cascade_step_s_legs_write_the_basis_and_each_takes_a_hold():
    router = _hosted_router(cascades=(CASCADE,))
    run, provider, log, ledger = _run(router, CASCADE_ROUTES, signals=UP)
    assert run.error is None and run.results[1].text == "C"
    attempts = _attempts(log.records)
    assert [(r["task"], r["model"], r.get("pricing_basis")) for r in attempts] == [
        ("extract", "f/small", "self_hosted"), ("check", "f/small", "self_hosted"), ("check", "f/large", None)]
    assert [(task, model) for task, model, _ in ledger.held] == [
        ("extract", "f/small"), ("check", "f/small"), ("check", "f/large")]
    # both legs hold at the check step's estimated prompt tokens and its task's 50 output tokens (7 v1.595)
    size = estimate_prompt_tokens(MESSAGES["check"])
    assert [estimate for _, _, estimate in ledger.held[1:]] == [
        router.registry.get("f/small").cost(size, 50), router.registry.get("f/large").cost(size, 50)]
    assert ledger.settled == [r["cost_usd"] for r in attempts]


def test_a_workflow_procedure_step_s_model_calls_write_the_basis_and_each_takes_a_hold():
    run, provider, log, ledger = _run(_hosted_router(max_fallbacks=0), PROCEDURE_ROUTES, procedures=[TWICE])
    assert (run.error, run.results[1].model, run.results[1].text) == (None, TWICE_ID, "E then E")
    attempts = _attempts(log.records)
    assert [(r["task"], r["model"], r.get("pricing_basis")) for r in attempts] == [
        ("extract", "f/small", "self_hosted"), ("check", "f/small", "self_hosted"),
        ("check", "f/small", "self_hosted"), ("check", TWICE_ID, None)]
    # the closing record charges its tool cost with no hold (7 v1.595), so three holds, each settled
    assert [(task, model) for task, model, _ in ledger.held] == [
        ("extract", "f/small"), ("check", "f/small"), ("check", "f/small")]
    assert ledger.settled == [r["cost_usd"] for r in attempts[:3]]
