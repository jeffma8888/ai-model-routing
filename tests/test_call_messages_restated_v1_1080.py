"""DESIGN 7 v1.1080 (row MSG1b, review iter-1057 should-fix 1 and nits 1 to 4): v1.1076's lead, Taken, Changed and
Not in this version sub-bullets, restated in place again, say that a procedure handle's own `call` hands the provider
a `None` only when nothing estimates it, that to v1.1075 `.call_delegated` given no harness raised that estimate's
`TypeError` under a rate limiter or a ledger, and which entry points end with `OpenAICompatibleProvider`'s
`TypeError` on a mapping that is no `dict`; the lead's v1.1079 mark quotes the words it replaced.

No function, message or output changes: each test here passes on v1.1079's model_routing/ but the docs tests, which
pin this version's words. The procedure handle under a rate limiter and a ledger is in
tests/test_call_messages_restated_v1_1079.py's procedure test.
"""

import urllib.error
from pathlib import Path
from types import MappingProxyType

import pytest

import test_workflow_rate_limits as W
from model_routing import (AllModelsFailed, Executor, Monitor, OpenAICompatibleProvider, Procedure, ProcedureResult,
                           WorkflowRun)
from test_call_messages_restated_v1_1079 import LEAD, PID, _block, _no_dash
from test_call_messages_v1_1076 import MSG
from test_call_pair import TS
from test_delegated_rate_limits import _decision, _router as delegated_router
from test_executor_health import _router as health_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
PROXY_WORDS = "Object of type mappingproxy is not JSON serializable"


# --- review iter-1057 nit 2: every entry point that hands a provider its messages -------------------------------

def _executor(router):
    opened, monitor = [], Monitor()

    def opener(*args, **kwargs):
        opened.append(args)
        raise urllib.error.URLError("down")

    ex = Executor(router, OpenAICompatibleProvider("https://example.invalid/v1", opener=opener), monitor=monitor,
                  clock=lambda: 0.0, now=lambda: TS, id_factory=lambda: "id0", random=lambda: 0.0)
    return ex, opened, monitor


def _delegated(message):
    ex, opened, monitor = _executor(delegated_router())
    return (lambda: ex.call_delegated(_decision(ex), [message])), opened, monitor, None


def _workflow(message):
    router = W._router()
    ex, opened, monitor = _executor(router)
    decision = router.select_workflow(W.WF, "cost_effective")
    steps = {"extract": [message], "check": [dict(MSG)]}
    return (lambda: ex.call_workflow(decision, steps)), opened, monitor, None


def _procedure(message):
    ex, opened, monitor = _executor(health_router())
    seen = []

    def fn(messages, call):
        try:
            return ProcedureResult(call([message]), tool_calls=0)
        except Exception as exc:
            seen.append(f"{type(exc).__name__}: {exc}")
            raise

    proc = Procedure("p", "v1", fn, max_model_calls=1, max_tool_calls=0, model="f/a")
    return (lambda: ex.call("o", [dict(MSG)], procedures=[proc], pin_route=PID, pinned_by="test",
                            allow_below_bar=True)), opened, monitor, seen


ENTRIES = {"call_delegated": _delegated, "call_workflow": _workflow, "procedure": _procedure}


@pytest.mark.parametrize("entry", list(ENTRIES))
def test_a_mapping_that_is_no_dict_ends_each_entry_point_that_reaches_the_provider_with_no_request_or_record(entry):
    run, opened, monitor, seen = ENTRIES[entry](MappingProxyType(MSG))
    with pytest.raises(TypeError) as raised:
        run()
    assert type(raised.value) is TypeError and str(raised.value) == PROXY_WORDS
    assert (opened, monitor.records) == ([], [])
    if seen is not None:  # raised into fn first, and out of .call as a bug once fn has ended
        assert seen == ["TypeError: " + PROXY_WORDS]


@pytest.mark.parametrize("entry, requests", [("call_delegated", 2), ("call_workflow", 2), ("procedure", 1)])
def test_the_same_message_as_a_dict_reaches_the_provider_and_falls_back(entry, requests):
    run, opened, monitor, seen = ENTRIES[entry](dict(MSG))
    if entry == "call_workflow":
        result = run()
        assert isinstance(result, WorkflowRun) and result.failed_step == "extract"
        assert isinstance(result.error, AllModelsFailed)
    else:
        with pytest.raises(AllModelsFailed):
            run()
    assert len(opened) == requests
    assert [rec["outcome"] for rec in monitor.records] == ["error"] * 2
    if seen is not None:
        assert len(seen) == 1 and seen[0].startswith("ProviderError: ")


# --- docs -----------------------------------------------------------------------------------------------------

# from v1.1081 (row MSG1c) the lead's and the Changed item's v1.1080 marks quote the words they replaced and
# Taken and Not in this version go on past what v1.1080 restated, as tests/test_call_messages_restated_v1_1081.py
# pins, so these pin v1.1080's part and its mark
NONE_SENTENCE = ("and `None` raised a bare `TypeError: 'NoneType' object is not iterable` from that estimate in "
                 "`.call` when it estimated, with `prompt_tokens` None, reached the provider from `.call` given "
                 "`prompt_tokens`, which skips the estimate, reached the harness from `.call_pair` and from "
                 "`.call_delegated` given a `harness`, and reached the provider from `.call_delegated` given none, "
                 "but there, on an executor with a `rate_limiter` or a `ledger`, raised that `TypeError` from "
                 "v1.507's estimate, made for the call's rate-limit reservation or its ledger hold, with no record "
                 "(restated at v1.1079, row MSG1a, review iter-1054 nit 1, where it said `None` \"raised a bare "
                 "`TypeError: 'NoneType' object is not iterable` from that estimate in `.call` and reached the "
                 "harness or provider from `.call_pair` and `.call_delegated`\"; restated at v1.1080, row MSG1b, "
                 "review iter-1057 nits 1 and 4, where it said ")
TAKEN_TAIL = ("and since that is no `ProviderError`, `.call`, `.call_delegated` given no `harness` and "
              "`.call_workflow` end with it at the first route entry of the call")
TAKEN_REST = (", and a procedure "
              "handle's own `call` "
              "raises it into `fn` and, as a bug, out of `.call` once `fn` has ended (7 step 2), each with no record "
              "of that ")
TAKEN_MARK = ("; restated at v1.1080, row MSG1b, review iter-1057 nit 2, where it named `.call` alone")
CHANGED = ("and in `.call_pair` and `.call_delegated`, where it reached the harness or provider, but for "
           "`.call_delegated` given no `harness` on an executor with a `rate_limiter` or a `ledger` raised that "
           "`TypeError`.")
CHANGED_END = "; restated at v1.1080, row MSG1b, review iter-1057 nit 1, where "
NOT = ("  - Not in this version: v1.507's estimate still counts a message only when it is a `dict`, so a mapping that "
       "is no `dict` adds 0 tokens, as at v1.1075; a message's keys and values, and the parts of a list `content`, "
       "which the provider reads; and a procedure handle's own `call(call_messages)` (v1.578), whose messages `fn` "
       "builds and which hands them to the provider unchecked, as at v1.1075: a `str` reaches it as given, and "
       "`None` does when nothing estimates it, while on an executor with a `rate_limiter` the handle's "
       "reservation estimates it first (v1.795) and raises a bare `TypeError: 'NoneType' object is not "
       "iterable` into `fn`, which, if `fn` lets it through, ends that route entry with an `error` record as any "
       "`fn` that raises does, ")
NOT_MARK = ("(restated at v1.1079, row MSG1a, review iter-1054 should-fix 3, where it named no procedure's call; "
            "restated at v1.1080, row MSG1b, review iter-1057 should-fix 1, where it said a `str` or `None` reaches "
            "it as given; ")
TESTS_TAIL = ("; from v1.1080 (row MSG1b, review iter-1057 should-fix 1 and nits 1 to 4) that file's procedure test on "
              "an executor with a `rate_limiter` and with a `ledger` too, the `str` handed to the provider on each, "
              "the `None` raising v1.507's `TypeError` into `fn`, then an `error` record under the limiter and out "
              "of `.call` with no record under the ledger; and tests/test_call_messages_restated_v1_1080.py: a "
              "`types.MappingProxyType` message on `OpenAICompatibleProvider` through `.call_delegated` given no "
              "`harness`, `.call_workflow` and a procedure handle's own `call`, each with no request and no record, "
              "beside its `dict` twin; the restated sub-bullets, the CHANGELOG line and the Status line.")
CLAUSE = ("v1.1080, docs and tests: DESIGN 7 v1.1076 says a procedure handle's `None` reaches the provider only when "
          "nothing estimates it, that to v1.1075 `.call_delegated` given no harness raised the estimate's `TypeError` "
          "under a rate limiter or a ledger, and which entry points end with `OpenAICompatibleProvider`'s "
          "`TypeError` (row MSG1b)")
LINE = ("- v1.1080 (2026-12-22): docs and tests (7, row MSG1b, review iter-1057 should-fix 1 and nits 1 to 4). "
        "DESIGN 7 v1.1076 says a procedure handle's `None` reaches the provider only when nothing estimates it, "
        "that to v1.1075 `.call_delegated` given no harness raised the estimate's `TypeError` under a rate limiter "
        "or a ledger, and which entry points end with `OpenAICompatibleProvider`'s `TypeError`; the procedure test "
        "runs under a rate limiter and a ledger. No function, message or output changes.")


def test_the_lead_says_when_call_delegated_handed_on_a_none_and_its_v1_1079_mark_quotes_the_old_words():
    lead = _block()[0]
    assert lead.startswith(LEAD) and lead.count("; " + NONE_SENTENCE) == 1 and lead.endswith(").")


def test_the_taken_item_names_every_entry_point_that_hands_a_provider_its_messages():
    taken = _block()[3]
    assert taken.startswith("  - Taken, left to the provider or harness: ") and taken.count(" " + TAKEN_TAIL) == 1
    assert taken.count(TAKEN_REST) == 1 and taken.count(TAKEN_MARK) == 1 and taken.endswith(").")


def test_the_changed_item_says_when_call_delegated_raised_on_a_none():
    changed = _block()[4]
    assert changed.startswith("  - Changed: a tuple of messages, ") and changed.count(CHANGED) == 1
    assert changed.count(CHANGED_END) == 1 and changed.endswith(").")


def test_the_not_in_this_version_item_says_a_procedure_handles_none_reaches_the_provider_only_unestimated():
    item = _block()[5]
    assert item.startswith(NOT) and item.count(NOT_MARK) == 1 and item.endswith(").")


def test_the_tests_item_names_this_file_and_each_restated_item_holds_both_marks():
    block = _block()
    assert block[6].startswith("  - Tests (tests/test_call_messages_v1_1076.py): ")
    assert block[6].count(TESTS_TAIL[:-1] + "; from v1.1081 (row MSG1c, ") == 1  # from v1.1081 (row MSG1c)
    assert block[7].startswith("- v1.1077 a plain call's own hand-off tags (row TAG2, SCOUT iter 1050 probe; ")
    assert all(_no_dash(x) for x in block)
    assert sum(x.count("; restated at v1.1080, row MSG1b, review iter-1057 ") for x in block) == 4
    assert sum(x.count("(restated at v1.1079, row MSG1a, review iter-1054 ") for x in block) == 4


def test_the_changelog_holds_v1_1080_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1080_and_the_status_line_leads_with_it until v1.1081 (row MSG1c),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1080_and_its_clause_comes_second_in_the_status_line until v1.1084 (row ROUTER1b),
    # whose clause made v1.1080's the line's last, and
    # test_the_changelog_holds_v1_1080_and_its_clause_ends_the_status_line until v1.1085 (row EXEC1),
    # whose clause pushed v1.1080's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-121] == LINE
    assert changelog[-122].startswith("- v1.1079 (2026-12-22): ")
    assert changelog[-120].startswith("- v1.1081 (2026-12-22): ")  # from v1.1081 (row MSG1c)
    assert sum(x.startswith("- v1.1080 ") for x in changelog) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1080, " not in status and "(row MSG1b)" not in status  # from v1.1085 (row EXEC1)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1075, " not in status and "(row TAG1b)" not in status  # v1.1080's clause pushed v1.1075's off
    assert "; v1.1076, " not in status and "(row MSG1)" not in status  # from v1.1081 (row MSG1c)
    assert "; v1.1079, " not in status and "(row MSG1a)" not in status  # from v1.1084 (row ROUTER1b)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
