"""DESIGN 5.2 and 7 v1.785 (row BATCH1f): the executor routes a batchable task at the rates its call pays.

`select` gains a last keyword, after `session_warm`, and `select_pair` one after `policy`, `live: bool = False`:
with it True a batchable task (4.2 v1.767) is routed at standard rates, every candidate's `price_kind` None, so
the decision is, `.to_dict()` and all, the one for the same task without `batchable`. The executor passes
`live=True` on every `select` and `select_pair` it makes (`.call`, `.call_pair` and a workflow run's steps), so
`.call` no longer picks a model cheaper only at batch rates and then pays its standard ones. With `live` False,
under `cost_blind`, or for a task that is not batchable, every decision keeps its bytes. Committed ahead of the
code (v1.785 red commit): each test that passes `live` fails on v1.784 with a `TypeError`.
"""

import inspect
import json
from pathlib import Path

import pytest

from model_routing import (Cascade, Completion, Executor, FakeProvider, Model, Monitor, Procedure, ProcedureResult,
                           Registry, Router, Stats, Task, Workflow)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MESSAGES = [{"role": "user", "content": "x"}]

# fiction prices, USD per 1M tokens, as tests/test_batchable_tasks.py's: f/a is dearer at standard rates and cheaper
# at its batch rates than f/b; f/c, like f/b, has no batch rates
A = Model("f/a", "fa", 3.0, 15.0, 100_000, batch_price_in=0.5, batch_price_out=2.0)
B = Model("f/b", "fb", 1.0, 5.0, 100_000)
C = Model("f/c", "fc", 2.0, 8.0, 100_000)
# at the task's expected 1,000 input and 200 output tokens:
A_STANDARD = (1000 * 3.0 + 200 * 15.0) / 1_000_000  # 0.006
A_BATCH = (1000 * 0.5 + 200 * 2.0) / 1_000_000  # 0.0009
B_STANDARD = (1000 * 1.0 + 200 * 5.0) / 1_000_000  # 0.002
C_STANDARD = (1000 * 2.0 + 200 * 8.0) / 1_000_000  # 0.0036


def _poll(call, item):
    return ProcedureResult(output="ok")


PROC = Procedure("poll", "v1", _poll, max_model_calls=1, max_tool_calls=0, model="f/a")
CASCADE = Cascade("f/a", "f/b", "low")


def _stats():
    stats = Stats()
    stats.add("t", "f/a", 95, 100)  # Wilson lower bound about 0.888
    stats.add("t", "f/b", 98, 100)  # about 0.930
    stats.add("t", "f/c", 98, 100)
    stats.add("t", CASCADE.id, 99, 100, escalated=20)
    stats.add("t", "f/a+f/c", 99, 100)  # no side tokens, so each pair is priced at the task's sizes
    stats.add("t", "f/b+f/c", 99, 100)
    return stats


def _router(batchable, cls=Router):
    return cls(Registry([A, B, C]), {"t": Task("t", 0.8, batchable=batchable, cascades=(CASCADE,))}, _stats())


def _bytes(decision):
    return json.dumps(decision.to_dict(), sort_keys=False)


def _harness(root, leaf, messages):
    return {"text": "answer", "root_input_tokens": 1000, "root_output_tokens": 200, "leaf_input_tokens": 1000,
            "leaf_output_tokens": 200}


def _provider():
    return FakeProvider({m: (lambda messages: Completion("ok", 1000, 200)) for m in ("f/a", "f/b", "f/c")})


# --- 5.2 v1.785: the keyword ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("method, before", [("select", "session_warm"), ("select_pair", "policy")])
def test_live_is_the_last_keyword_and_defaults_to_false(method, before):
    params = list(inspect.signature(getattr(Router, method)).parameters.values())
    assert [p.name for p in params[-2:]] == [before, "live"]
    assert params[-1].kind is inspect.Parameter.KEYWORD_ONLY and params[-1].default is False


@pytest.mark.parametrize("value", [1, 0, "true", None])
def test_live_is_a_bool_checked_before_the_task_lookup(value):
    router = _router(True)
    with pytest.raises(ValueError, match=r"^live must be a bool, got "):
        router.select("nope", live=value)
    with pytest.raises(ValueError, match=r"^live must be a bool, got "):
        router.select_pair("nope", ["f/a"], ["f/c"], live=value)


def test_select_with_live_routes_a_batchable_task_as_one_that_is_not():
    batch = _router(True).select("t")
    live = _router(True).select("t", live=True)
    assert batch.primary == "f/a" and live.primary == "f/b"
    assert all(c.price_kind is None for c in live.candidates)
    assert _bytes(live) == _bytes(_router(False).select("t"))
    assert {c.model_id: c.list_cost for c in live.candidates} == {"f/a": A_STANDARD, "f/b": B_STANDARD,
                                                                   "f/c": C_STANDARD}


def test_cascades_and_procedures_with_live_are_at_standard_rates():
    def run(batchable, **kw):
        return _router(batchable).select("t", cascades=True, procedures=[PROC], **kw)
    live = run(True, live=True)
    assert _bytes(live) == _bytes(run(False))
    assert all(c.price_kind is None for c in live.candidates)
    # the unmeasured procedure is one call of f/a: at batch rates 0.0009, with live f/a's standard 0.006
    by_id = {c.model_id: c for c in live.candidates}
    assert by_id[PROC.id].list_cost == A_STANDARD
    assert {c.model_id: c.list_cost for c in run(True).candidates}[PROC.id] == A_BATCH


def test_select_pair_with_live_routes_at_standard_rates():
    def run(batchable, **kw):
        return _router(batchable).select_pair("t", ["f/a", "f/b"], ["f/c"], **kw)
    # at f/a's batch rates f/a+f/c is 0.0009 + 0.0036 = 0.0045 against f/b+f/c's 0.0056; at standard 0.0096
    assert run(True).primary == "f/a+f/c"
    live = run(True, live=True)
    assert live.primary == "f/b+f/c"
    assert all(c.price_kind is None for c in live.candidates)
    assert _bytes(live) == _bytes(run(False))
    assert {c.model_id: c.list_cost for c in live.candidates} == pytest.approx(
        {"f/a+f/c": A_STANDARD + C_STANDARD, "f/b+f/c": B_STANDARD + C_STANDARD}, rel=1e-12)


@pytest.mark.parametrize("batchable, flavor", [(True, "cost_blind"), (False, "cost_effective"),
                                               (False, "cost_blind")])
def test_live_changes_no_decision_without_batch_rates(batchable, flavor):
    router = _router(batchable)
    assert _bytes(router.select("t", flavor, live=True)) == _bytes(router.select("t", flavor))
    assert _bytes(router.select("t", flavor, cascades=True, procedures=[PROC], live=True)) == \
        _bytes(router.select("t", flavor, cascades=True, procedures=[PROC]))
    pair = ("t", ["f/a", "f/b"], ["f/c"], flavor)
    assert _bytes(router.select_pair(*pair, live=True)) == _bytes(router.select_pair(*pair))


# --- 7 v1.785: the executor ------------------------------------------------------------------------------------------

def test_the_executor_routes_a_batchable_call_at_the_rates_it_pays():
    # v1.767 to v1.784 routed f/a (0.0009 at batch rates) and paid its standard 0.006, three times f/b's 0.002
    monitor = Monitor()
    executor = Executor(_router(True), _provider(), monitor=monitor, now=lambda: "2026-01-02T03:04:05Z",
                        id_factory=lambda: "c1")
    result = executor.call("t", MESSAGES)
    assert result.decision.primary == result.model == "f/b"
    assert all(c.price_kind is None for c in result.decision.candidates)
    assert [a.cost_usd for a in result.attempts] == [B_STANDARD]
    assert [(r["cost_usd"], r["routing_cost_usd"]) for r in monitor.records] == [(B_STANDARD, B_STANDARD)]


def test_the_executor_s_records_for_a_batchable_task_are_those_for_one_that_is_not():
    def records(batchable):
        monitor = Monitor()
        Executor(_router(batchable), _provider(), monitor=monitor, clock=lambda: 0.0, now=lambda: "2026-01-02T03:04:05Z",
                 id_factory=lambda: "c1").call("t", MESSAGES, signals={"low": lambda text: False},
                                               procedures=[PROC])
        return json.dumps(monitor.records)
    assert records(True) == records(False)


def test_the_executor_routes_a_batchable_pair_at_the_rates_it_pays():
    result = Executor(_router(True), _provider()).call_pair("t", ["f/a", "f/b"], ["f/c"], MESSAGES, _harness)
    assert result.model == "f/b+f/c" and result.decision.primary == "f/b+f/c"
    assert all(c.price_kind is None for c in result.decision.candidates)
    assert [a.cost_usd for a in result.attempts] == [pytest.approx(B_STANDARD + C_STANDARD, rel=1e-12)]


class _Spy(Router):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.seen = []

    def select(self, *args, **kwargs):
        self.seen.append(("select", kwargs.get("live")))
        return super().select(*args, **kwargs)

    def select_pair(self, *args, **kwargs):
        self.seen.append(("select_pair", kwargs.get("live")))
        return super().select_pair(*args, **kwargs)


@pytest.mark.parametrize("kwargs", [{}, {"signals": {"low": lambda text: False}}, {"procedures": [PROC]},
                                    {"session_id": "s"}, {"pin_route": "f/a", "pinned_by": "ops"}])
def test_every_select_of_call_passes_live(kwargs):
    router = _router(True, _Spy)
    Executor(router, _provider()).call("t", MESSAGES, **kwargs)
    assert router.seen == [("select", True)]


def test_call_pair_passes_live():
    router = _router(True, _Spy)
    Executor(router, _provider()).call_pair("t", ["f/a", "f/b"], ["f/c"], MESSAGES, _harness)
    assert router.seen == [("select_pair", True)]


def _workflow_router(cls=Router):
    # step s1 is batchable; its route is f/b, and its fallbacks rank f/a, f/c at batch rates and f/c, f/a at standard
    tasks = {"s1": Task("s1", 0.8, batchable=True, max_fallbacks=2), "s2": Task("s2", 0.8)}
    stats = Stats()
    for model_id, successes in (("f/a", 95), ("f/b", 98), ("f/c", 98)):
        stats.add("s1", model_id, successes, 100)
        stats.add("s2", model_id, successes, 100)
    stats.add_workflow_runs("w", (("s1", "f/b"), ("s2", "f/b")), 40, 40, 0.2)
    return cls(Registry([A, B, C]), tasks, stats)


def test_a_workflow_run_s_step_selects_pass_live_and_rank_fallbacks_at_standard_rates():
    router = _workflow_router(_Spy)
    decision = router.select_workflow(Workflow("w", ["s1", "s2"], 0.5))
    assert decision.chosen.routes == (("s1", "f/b"), ("s2", "f/b"))
    router.seen.clear()
    run = Executor(router, _provider()).call_workflow(decision, {"s1": MESSAGES, "s2": MESSAGES})
    # each step's pinned select and its fallback select
    assert router.seen == [("select", True)] * 4
    assert run.results[0].decision.fallbacks == ("f/c", "f/a")
    assert all(c.price_kind is None for c in run.results[0].decision.candidates)
    # select at batch rates would rank f/a first among s1's fallbacks
    batch = router.select("s1")
    assert [entry for entry in (batch.primary, *batch.fallbacks) if entry != "f/b"] == ["f/a", "f/c"]


# --- the spec ---------------------------------------------------------------------------------------------------------

def test_design_states_v1_785_in_5_2_and_7():
    text = DESIGN.read_text(encoding="utf-8")
    five_two = text[text.index("### 5.2 "):text.index("### 5.3 Choosing")]
    seven = text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring and cost attribution")]
    assert five_two.count("\n- v1.785 a live call (row BATCH1f, a follow-on of BATCH1; 7 v1.785): `select` gains a "
                          "last keyword, after `session_warm`, and `select_pair` one after `policy`, `live: bool = "
                          "False`") == 1
    for phrase in ("so the decision is, `.to_dict()` and all, the one for the same task without `batchable`.",
                   "raise `ValueError` naming `live`, checked in `select` right after `session_warm` and in "
                   "`select_pair` right after `policy`, both before the task lookup.",
                   "the executor passes `live=True` (7 v1.785).",
                   "  - Unchanged: with `live` False, the default, every decision keeps its v1.784 bytes",
                   "  - Why an argument, not a `Task` field:"):
        assert five_two.count(phrase) == 1, phrase
    assert seven.count("\n- v1.785 a batchable task routed at the rates its call pays (row BATCH1f; 5.2 v1.785): "
                       "every `select` and `select_pair` the executor makes passes `live=True`") == 1
    for phrase in ("and a workflow run's pinned and fallback `select` of each step (v1.732, v1.735).",
                   "`CallResult.decision` and `AllModelsFailed.decision` name no `price_kind`.",
                   "`.call` routed `f/a` (0.0009 at batch rates against 0.002) and its call cost 0.006, three times "
                   "`f/b`'s 0.002; it now routes `f/b` and the call costs 0.002.",
                   "  - Why the first option:",
                   "  - Tests (tests/test_live_rates.py):"):
        assert seven.count(phrase) == 1, phrase
    # the 5.2 bullet follows v1.769's, and the 7 bullet ended the section until v1.792's (row BUDGET2c, part BUDGET2c1)
    # followed it
    assert five_two.index("\n- v1.769 standard rates on the other paths") < five_two.index("\n- v1.785 a live call")
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # thirteen bullets further from the end of 7 from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), whose
    # bullets end it
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    assert seven.rstrip("\n").split("\n- ")[-17].startswith("v1.785 a batchable task routed")
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # thirteen bullets further from the end of 7 from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), whose
    # bullets end it
    assert seven.rstrip("\n").split("\n- ")[-16].startswith("v1.792 a rate limiter on `.call`")
    assert (A_BATCH, B_STANDARD, A_STANDARD) == (0.0009, 0.002, 0.006) and A_STANDARD == 3 * B_STANDARD


def test_the_changelog_holds_v1_785_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_785_and_the_status_line_leads_with_it until v1.786 (row BUDGET2a), and
    # test_the_changelog_holds_v1_785_and_the_status_line_holds_it_second until v1.790 (row T83)
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-420].startswith("- v1.785 (2026-12-03): spec, code and tests (5.2, 7, row BATCH1f). ")
    assert changelog[-420].isascii() and len(changelog[-420].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.785 ") for line in changelog) == 1
    status = DESIGN.read_text(encoding="utf-8").splitlines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.785, " not in status and "(row BATCH1f)" not in status  # v1.785's clause left the line at v1.790 (row T83)
    assert "; v1.784, " not in status and "(row BATCH1j)" not in status  # v1.784's clause left the line at v1.789 (row BUDGET2b)
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
