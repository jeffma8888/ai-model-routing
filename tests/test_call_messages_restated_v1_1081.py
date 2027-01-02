"""DESIGN 7 v1.1081 (row MSG1c, review iter-1058 nits 1 to 5): v1.1076's Taken and Not in this version sub-bullets,
restated in place again, say that `OpenAICompatibleProvider`'s `TypeError` on a mapping that is no `dict` ends a
call at the first route entry that reaches the provider, an entry a rate limiter or a health rule skipped before it
leaving no record, one a downgrade budget refused keeping its own, and a workflow's earlier steps keeping theirs;
and that a procedure handle's `None` on an executor with both a rate limiter and a ledger is the limiter's `error`
record. The lead's and the Changed item's v1.1080 marks quote the words they replaced.

No function, message or output changes: each test here passes on v1.1080's model_routing/ but the docs tests, which
pin this version's words.
"""

import io
import json
import urllib.error
from pathlib import Path
from types import MappingProxyType

import pytest

import test_call_messages_restated_v1_1079 as V1079
import test_workflow_rate_limits as W
from model_routing import (AllModelsFailed, Budget, BudgetLedger, Completion, Executor, FakeProvider, Model,
                           Monitor, OpenAICompatibleProvider, Procedure, ProcedureResult, RateLimiter, Registry,
                           Router, Task, WorkflowRun, estimate_prompt_tokens)
from model_routing import executor as executor_module
from model_routing.stats import Stats
from test_call_messages_restated_v1_1079 import LEAD, PID, _block, _no_dash
from test_call_messages_v1_1076 import MSG
from test_call_pair import TS
from test_delegated_rate_limits import _decision, _router as delegated_router
from test_executor_health import _ok, _router as health_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
PROXY_WORDS = "Object of type mappingproxy is not JSON serializable"
NOT_ITERABLE = "'NoneType' object is not iterable"


def _executor(router, fail=(), **extra):
    """An executor on `OpenAICompatibleProvider` whose opener answers every model but those in ``fail``."""
    opened, monitor = [], Monitor()

    def opener(request, timeout=None):
        model = json.loads(request.data)["model"]
        opened.append(model)
        if model in fail:
            raise urllib.error.URLError("down")
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": "ok"}}],
                                      "usage": {"prompt_tokens": 3, "completion_tokens": 2}}).encode())

    ex = Executor(router, OpenAICompatibleProvider("https://example.invalid/v1", opener=opener), monitor=monitor,
                  clock=lambda: 0.0, now=lambda: TS, id_factory=lambda: "id0", random=lambda: 0.0, **extra)
    return ex, opened, monitor


def _seen(monitor):
    return [(rec["model"], rec.get("outcome"), rec.get("budget_event")) for rec in monitor.records]


# --- nit 1: a later workflow step ------------------------------------------------------------------------------

def test_a_mapping_that_is_no_dict_in_a_later_step_ends_the_workflow_with_the_earlier_steps_records_standing():
    router = W._router()
    ex, opened, monitor = _executor(router)
    decision = router.select_workflow(W.WF, "cost_effective")
    with pytest.raises(TypeError) as raised:
        ex.call_workflow(decision, {"extract": [dict(MSG)], "check": [MappingProxyType(MSG)]})
    assert type(raised.value) is TypeError and str(raised.value) == PROXY_WORDS
    assert opened == ["f/small"]  # the first step's request, none for the second
    assert [(rec["task"], rec["model"], rec["outcome"]) for rec in monitor.records] == [("extract", "f/small", "ok")]


def test_the_same_later_step_as_a_dict_runs_to_the_end():
    router = W._router()
    ex, opened, monitor = _executor(router)
    result = ex.call_workflow(router.select_workflow(W.WF, "cost_effective"),
                              {"extract": [dict(MSG)], "check": [dict(MSG)]})
    assert isinstance(result, WorkflowRun) and result.failed_step is None
    assert opened == ["f/small", "f/large"]
    assert [(rec["task"], rec["outcome"]) for rec in monitor.records] == [("extract", "ok"), ("check", "ok")]


# --- nit 1: the first route entry that reaches the provider ----------------------------------------------------

def _skipping(entry, skip):
    """An executor whose first route entry, `f/a`, a warm-up call leaves to be skipped by ``skip``, and the call."""
    router = health_router() if entry == "call" else delegated_router()
    if skip == "limiter":
        ex, opened, monitor = _executor(router, rate_limiter=RateLimiter({"f/a": {"rpm_limit": 1}},
                                                                         clock=lambda: 0.0))
    else:
        ex, opened, monitor = _executor(router, fail=("f/a",), open_after_errors=1, open_for_s=60.0)

    def run(message):
        if entry == "call":
            return ex.call("o", [message])
        return ex.call_delegated(_decision(ex), [message])
    run(dict(MSG))  # the warm-up: f/a's one request a minute used, or its error opening it
    opened.clear()
    monitor.records.clear()
    return run, opened, monitor


@pytest.mark.parametrize("skip", ["limiter", "health"])
@pytest.mark.parametrize("entry", ["call", "call_delegated"])
def test_an_entry_a_rate_limiter_or_a_health_rule_skipped_leaves_no_record_before_that_type_error(entry, skip):
    run, opened, monitor = _skipping(entry, skip)
    with pytest.raises(TypeError) as raised:
        run(MappingProxyType(MSG))
    assert type(raised.value) is TypeError and str(raised.value) == PROXY_WORDS
    assert (opened, monitor.records) == ([], [])


@pytest.mark.parametrize("skip", ["limiter", "health"])
@pytest.mark.parametrize("entry", ["call", "call_delegated"])
def test_the_same_message_as_a_dict_notes_that_skip_in_the_record_of_the_entry_that_answers(entry, skip):
    run, opened, monitor = _skipping(entry, skip)
    result = run(dict(MSG))
    assert opened == ["f/b"] and result.model == "f/b"
    [record] = monitor.records
    assert (record["model"], record["outcome"]) == ("f/b", "ok")
    assert [move["entry"] for move in record["throttle_moves" if skip == "limiter" else "health_moves"]] == ["f/a"]


def _pricey_first():
    stats = Stats()
    stats.add("o", "f/hi", 40, 40)
    stats.add("o", "f/lo", 38, 40)
    registry = Registry([Model("f/hi", "hi", 5.0, 15.0, 100_000), Model("f/lo", "lo", 0.2, 0.6, 100_000)])
    return Router(registry, {"o": Task("o", bar=0.8, min_samples=30)}, stats)


@pytest.mark.parametrize("proxy", [True, False], ids=["proxy", "dict"])
def test_an_entry_a_downgrade_budget_refused_keeps_its_refused_record_before_that_type_error(proxy):
    router = _pricey_first()
    decision = router.select("o", "cost_blind")
    assert (decision.primary, decision.fallbacks) == ("f/hi", ("f/lo",))
    # f/hi's estimate, about 0.003 USD, is over the budget and f/lo's, about 0.00012, under it
    ex, opened, monitor = _executor(router, ledger=BudgetLedger([Budget("d", 0.001, "downgrade")]))
    if proxy:
        with pytest.raises(TypeError) as raised:
            ex.call("o", [MappingProxyType(MSG)], "cost_blind")
        assert type(raised.value) is TypeError and str(raised.value) == PROXY_WORDS
        assert (opened, _seen(monitor)) == ([], [("f/hi", None, "refused")])
    else:
        assert ex.call("o", [dict(MSG)], "cost_blind").model == "f/lo"
        assert (opened, _seen(monitor)) == (["f/lo"], [("f/hi", None, "refused"), ("f/lo", "ok", None)])


# --- nit 2: a procedure handle's own call on an executor with a rate limiter and a ledger -----------------------

@pytest.mark.parametrize("value", ["hello", None], ids=["str", "none"])
def test_a_procedure_handles_none_under_a_rate_limiter_and_a_ledger_is_the_limiters_error_record(value):
    handed, seen, monitor = [], [], Monitor()

    def script(messages):
        handed.append(messages)
        return Completion("ok", 10, 2)

    def fn(messages, call):
        try:
            return ProcedureResult(call(value), tool_calls=0)
        except TypeError as exc:
            seen.append(str(exc))
            raise

    proc = Procedure("p", "v1", fn, max_model_calls=1, max_tool_calls=0, model="f/a")
    ex = Executor(health_router(), FakeProvider({"f/a": script, "f/b": _ok, "f/c": _ok}), monitor=monitor,
                  clock=lambda: 0.0, now=lambda: TS, id_factory=lambda: "id0",
                  rate_limiter=RateLimiter({"f/a": {"rpm_limit": 100}}),
                  ledger=BudgetLedger([Budget("d", 100.0, "downgrade")]))

    def run():
        return ex.call("o", [MSG], procedures=[proc], pin_route=PID, pinned_by="test", allow_below_bar=True)

    if value is not None:  # handed on as given
        assert run().model == PID and handed == [value] and seen == []
        assert [rec["outcome"] for rec in monitor.records] == ["ok", "ok"]
        return
    with pytest.raises(AllModelsFailed):  # the reservation's estimate comes before the hold's
        run()
    assert handed == [] and seen == [NOT_ITERABLE]
    assert [(rec["model"], rec["outcome"], rec["error"]) for rec in monitor.records] == \
        [(PID, "error", "TypeError: " + NOT_ITERABLE)]


# --- nit 5: the estimate's words the items quote --------------------------------------------------------------

def test_the_executors_own_count_raises_the_type_error_the_items_quote_on_none():
    # named test_v1_507s_estimate_raises_the_type_error_the_items_quote_on_none until v1.1144 (row EST1), from
    # which estimate_prompt_tokens refuses None with a ValueError and the executor's own count, which a
    # procedure handle's reservation and hold read, keeps the TypeError the items quote
    with pytest.raises(ValueError, match="^messages must be an iterable of mappings, got NoneType$"):
        estimate_prompt_tokens(None)
    with pytest.raises(TypeError) as raised:
        executor_module._count_prompt_tokens(None)
    assert type(raised.value) is TypeError and str(raised.value) == NOT_ITERABLE
    block = _block()
    quoted = "`TypeError: " + NOT_ITERABLE + "`"
    assert quoted in block[0] and quoted in block[5]


# --- nit 4: the procedure test's name ----------------------------------------------------------------------------

def test_the_v1_1079_procedure_test_is_named_for_every_case_it_runs():
    new = "test_a_procedure_handles_own_call_is_unchecked_so_only_an_estimate_stops_a_none"
    old = "test_a_procedure_handles_own_call_hands_on_a_str_and_a_none_that_nothing_estimates_unchecked"
    assert callable(getattr(V1079, new)) and not hasattr(V1079, old)
    source = (ROOT / "tests" / "test_call_messages_restated_v1_1079.py").read_text(encoding="utf-8")
    assert source.count(f"# named {old} until v1.1081 (row MSG1c,") == 1


# --- docs -----------------------------------------------------------------------------------------------------

LEAD_MARK = ("; restated at v1.1080, row MSG1b, review iter-1057 nits 1 and 4, where it said `None` \"reached the "
             "harness or provider from `.call_pair` and `.call_delegated`\", and the v1.1079 mark paraphrased the "
             "words it quotes now; that mark restated at v1.1081, row MSG1c, review iter-1058 nit 3, where it "
             "paraphrased the words it quotes now).")
TAKEN = ("`.call_workflow` end with it at the first route entry of the call, or of its step, that reaches the "
         "provider, and a procedure handle's own `call` raises it into `fn` and, as a bug, out of `.call` once `fn` "
         "has ended (7 step 2), each with no record of that entry and no fallback, as at v1.1075: an entry before it "
         "that a rate limiter or a health rule skipped leaves no record either, since ")
# from v1.1097 (row MSG1d) the words after `since ` say where a skip is noted, pinned by the v1.1097 file
TAKEN_REST = ("while one a downgrade budget refused keeps its `refused` record, and a workflow's earlier steps keep "
              "their calls and records, as when a later step's check refuses (Checks)")
TAKEN_MARK = ("; restated at v1.1081, row MSG1c, review iter-1058 nit 1, where it said \"at the first route entry of "
              "the call or of its step\" and \"each with no record of that call\").")
CHANGED_MARK = ("; restated at v1.1080, row MSG1b, review iter-1057 nit 1, where its `None` sentence ended \"in "
                "`.call_pair` and `.call_delegated`, where it reached the harness or provider\"; that mark restated "
                "at v1.1081, row MSG1c, review iter-1058 nit 3, where it paraphrased the words it quotes now).")
NOT = ("ends that route entry with an `error` record as any `fn` that raises does, on an executor with a `ledger` "
       "too, since the reservation comes before the hold, and with a `ledger` and no `rate_limiter` the hold's "
       "estimate (v1.595) raises it into `fn` as a bug, which leaves `.call` once `fn` has ended, with no record (")
NOT_MARK = ("; restated at v1.1081, row MSG1c, review iter-1058 nit 2, where it said \"and with a `ledger` the hold's "
            "estimate\").")
TESTS_TAIL = ("; from v1.1081 (row MSG1c, review iter-1058 nits 1 to 5) tests/test_call_messages_restated_v1_1081.py: "
              "a `types.MappingProxyType` message in a workflow's second step on `OpenAICompatibleProvider`, the "
              "first step's request and record standing; that message through `.call` and `.call_delegated` given "
              "no `harness` after a first route entry a rate limiter or a health rule skipped, with no record, and "
              "through `.call` after one a downgrade budget refused, its `refused` record standing, each beside its "
              "`dict` twin; a procedure handle's `str` and `None` on an executor with both a `rate_limiter` and a "
              "`ledger`, the `None` the limiter's `error` record; v1.507's estimate's `TypeError` on `None`; the "
              "v1.1079 file's procedure test renamed; the restated sub-bullets, the CHANGELOG line and the Status "
              "line.")
DESC = ("DESIGN 7 v1.1076 says a mapping that is no `dict` ends a call on `OpenAICompatibleProvider` at the first "
        "route entry that reaches it, with a workflow's earlier steps and a downgrade budget's refusals keeping their "
        "records, and that a procedure handle's `None` under both a rate limiter and a ledger is the limiter's "
        "`error` record")
CLAUSE = "v1.1081, docs and tests: " + DESC + " (row MSG1c)"
LINE = ("- v1.1081 (2026-12-22): docs and tests (7, row MSG1c, review iter-1058 nits 1 to 5). " + DESC
        + "; the v1.1080 marks quote the words they replaced. No function, message or output changes.")


def test_the_lead_and_the_changed_item_quote_the_words_their_v1_1080_marks_replaced():
    origin = "reached the harness or provider from `.call_pair` and `.call_delegated`"
    block = _block()
    assert block[0].startswith(LEAD) and block[0].endswith(LEAD_MARK)
    assert block[4].startswith("  - Changed: a tuple of messages, ") and block[4].endswith(CHANGED_MARK)
    assert "handed it on whatever estimated it" not in block[0] + block[4]
    # the lead's quoted words are gone from before its marks, and the Changed item's sentence goes on past them
    assert origin not in block[0][:block[0].index("(restated at v1.1079")]
    assert block[4][:block[4].index("(restated at v1.1079")].count(
        "in `.call_pair` and `.call_delegated`, where it reached the harness or provider, but for ") == 1


def test_the_taken_item_says_the_first_entry_that_reaches_the_provider_and_whose_records_stand():
    taken = _block()[3]
    assert taken.startswith("  - Taken, left to the provider or harness: ") and taken.count(TAKEN) == 1
    assert taken.count(TAKEN_REST) == 1 and taken.index(TAKEN) < taken.index(TAKEN_REST)  # from v1.1097 (row MSG1d)
    assert taken.count(TAKEN_MARK[:-2] + "; restated at v1.1097, row MSG1d, ") == 1  # from v1.1097 (row MSG1d)
    assert "of that call and" not in taken


def test_the_not_in_this_version_item_reads_a_rate_limiter_and_a_ledger_together():
    item = _block()[5]
    assert item.startswith("  - Not in this version: ") and item.count(NOT) == 1
    # from v1.1176 (row EST2): its mark is followed by v1.1176's, which ends the item
    assert item.count(NOT_MARK[:-2] + "; from v1.1176 v1.507's estimate counts a mapping ") == 1
    assert item.endswith("; restated at v1.1176, row EST2).")


def test_the_tests_item_names_this_file_and_each_restated_item_holds_its_v1_1081_mark():
    block = _block()
    assert block[6].startswith("  - Tests (tests/test_call_messages_v1_1076.py): ")
    assert block[6].count(TESTS_TAIL[:-1] + "; from v1.1097 (row MSG1d, ") == 1  # from v1.1097 (row MSG1d)
    assert block[7].startswith("- v1.1077 a plain call's own hand-off tags (row TAG2, SCOUT iter 1050 probe; ")
    assert all(_no_dash(x) for x in block)
    assert sum(x.count("restated at v1.1081, row MSG1c, review iter-1058 ") for x in block) == 4
    assert sum(x.count("; restated at v1.1080, row MSG1b, review iter-1057 ") for x in block) == 4


def test_the_changelog_holds_v1_1081_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1081_and_the_status_line_leads_with_it until v1.1082 (row ROUTER1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1081_and_its_clause_comes_second_in_the_status_line until v1.1085 (row EXEC1),
    # whose clause made v1.1081's the line's last, and
    # test_the_changelog_holds_v1_1081_and_its_clause_ends_the_status_line until v1.1086 (row EXEC1a),
    # whose clause pushed v1.1081's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-120] == LINE
    assert changelog[-121].startswith("- v1.1080 (2026-12-22): ")
    assert changelog[-119].startswith("- v1.1082 (2026-12-22): ")  # from v1.1082 (row ROUTER1)
    assert sum(x.startswith("- v1.1081 ") for x in changelog) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1081, " not in status and "(row MSG1c)" not in status  # from v1.1086 (row EXEC1a)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1076, " not in status and "(row MSG1)" not in status  # v1.1081's clause pushed v1.1076's off
    assert "; v1.1077, " not in status and "(row TAG2)" not in status  # from v1.1082 (row ROUTER1)
    assert "; v1.1080, " not in status and "(row MSG1b)" not in status  # from v1.1085 (row EXEC1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
