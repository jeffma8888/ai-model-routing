"""DESIGN 7 v1.1079 (row MSG1a, review iter-1054 should-fix 1 to 3 and nits 1 to 3): v1.1076's lead, Taken, Changed
and Not in this version sub-bullets, restated in place, say that a message that is a mapping and no `dict` is the
provider's to serialize, which `OpenAICompatibleProvider` cannot, that a procedure handle's own `call(call_messages)`
is not checked, and that to v1.1075 `None` raised a `TypeError` in `.call` only when it estimated; `.call_delegated`
refuses each refused `messages` on its harness path before any harness call, clock read or ID.

No function, message or output changes: each test here passes on v1.1078's model_routing/ but the docstring and
docs tests, which pin this version's words.
"""

import itertools
import urllib.error
from pathlib import Path
from types import MappingProxyType

import pytest

from model_routing import (AllModelsFailed, Budget, BudgetLedger, Completion, Executor, FakeProvider, Monitor,
                           OpenAICompatibleProvider, Procedure, ProcedureResult, RateLimiter, estimate_prompt_tokens)
from model_routing.executor import _check_messages
from test_call_delegated_pair import BRIEF, decide
from test_call_messages_v1_1076 import BAD_ITEM, MSG, NO_LIST, Run
from test_call_pair import TS, harness
from test_executor_health import _ok, _router as health_router
from test_select_pair import router as pair_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
REFUSED = ([(m, f"messages must be a list of mappings, got {type(m).__name__}") for m in NO_LIST]
           + [(m, f"messages item {i} must be a mapping, got {type(m[i]).__name__}") for m, i in BAD_ITEM])
PID = "proc:p@v1+f/a"


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


class PairRun:
    """A pair `delegate` decision (7 v1.685) on an executor whose clock, now, ID factory and random draw are
    counted, and a harness that lists its calls."""

    def __init__(self):
        self.reads, self.harness_calls, self.monitor = [], [], Monitor()
        ids = itertools.count()
        rt = pair_router(solo=False)
        self.decision = decide(rt)
        self.executor = Executor(rt, FakeProvider({}), monitor=self.monitor,
                                 clock=lambda: self._read("clock", 0.0), now=lambda: self._read("now", TS),
                                 id_factory=lambda: self._read("id", f"call-{next(ids)}"),
                                 random=lambda: self._read("random", 0.0))

    def _read(self, what, value):
        self.reads.append(what)
        return value

    def __call__(self, messages):
        return self.executor.call_delegated(self.decision, messages, harness=harness(self.harness_calls))


# --- review iter-1054 should-fix 2: `.call_delegated`'s harness path ------------------------------------------

@pytest.mark.parametrize("messages, words", REFUSED, ids=[f"refused{i}" for i in range(len(REFUSED))])
def test_call_delegated_with_a_harness_refuses_each_refused_messages_before_any_harness_call_read_or_id(
        messages, words):
    run = PairRun()
    assert run.decision.mode == "delegate" and "+" in run.decision.route.primary  # a pair route, so the harness path
    with pytest.raises(ValueError) as raised:
        run(messages)
    assert type(raised.value) is ValueError and str(raised.value) == words
    assert (run.reads, run.harness_calls, run.monitor.records) == ([], [], [])


def test_the_same_run_with_a_list_of_mappings_calls_the_harness_on_the_pair_path():
    run = PairRun()
    result = run(BRIEF)
    assert run.harness_calls == [("r/strong", "l/cheap", BRIEF)] and run.harness_calls[0][2] is BRIEF
    assert result.call_id == "call-0" and run.reads.count("id") == 1 and len(run.monitor.records) == 1


# --- review iter-1054 nit 1: `None` when `.call` did not estimate ---------------------------------------------

def test_none_with_prompt_tokens_given_is_refused_by_call_where_v1_1075_handed_it_to_the_provider():
    run = Run("call")
    with pytest.raises(ValueError) as raised:
        run(None, prompt_tokens=5)
    assert str(raised.value) == "messages must be a list of mappings, got NoneType"
    assert run.untouched()


# --- review iter-1054 should-fix 1: a mapping that is no `dict` on the bundled provider -----------------------

def _openai_executor(error):
    opened, monitor = [], Monitor()

    def opener(*args, **kwargs):
        opened.append(args)
        raise error

    provider = OpenAICompatibleProvider("https://example.invalid/v1", opener=opener)
    ex = Executor(health_router(), provider, monitor=monitor, clock=lambda: 0.0, now=lambda: TS,
                  id_factory=lambda: "id0")
    return ex, opened, monitor


def test_a_mapping_that_is_no_dict_ends_call_on_openai_compatible_provider_with_no_request_record_or_fallback():
    ex, opened, monitor = _openai_executor(AssertionError("no request is sent"))
    with pytest.raises(TypeError) as raised:
        ex.call("o", [MappingProxyType(MSG)])
    assert type(raised.value) is TypeError
    assert str(raised.value) == "Object of type mappingproxy is not JSON serializable"
    assert (opened, monitor.records) == ([], [])


def test_the_same_message_as_a_dict_reaches_the_provider_on_every_route_entry():
    ex, opened, monitor = _openai_executor(urllib.error.URLError("down"))
    with pytest.raises(AllModelsFailed):
        ex.call("o", [dict(MappingProxyType(MSG))])
    assert len(opened) == 3 and [rec["outcome"] for rec in monitor.records] == ["error"] * 3


def test_v1_507s_estimate_counts_a_mapping_that_is_no_dict_as_its_dict_twin():
    # named test_v1_507s_estimate_counts_a_mapping_that_is_no_dict_at_0_tokens until v1.1176 (row EST2), which
    # counts such a mapping by its content, where it added 0
    assert estimate_prompt_tokens([MappingProxyType({"content": "x" * 40})]) == 10
    assert estimate_prompt_tokens([{"content": "x" * 40}]) == 10


# --- review iter-1054 should-fix 3: a procedure handle's own call ---------------------------------------------

SETUPS = {"plain": dict,  # from v1.1080 (row MSG1b, review iter-1057 should-fix 1): what estimates the messages
          "limiter": lambda: {"rate_limiter": RateLimiter({"f/a": {"rpm_limit": 100}})},
          "ledger": lambda: {"ledger": BudgetLedger([Budget("d", 100.0, "downgrade")])}}
NOT_ITERABLE = "'NoneType' object is not iterable"


@pytest.mark.parametrize("setup", list(SETUPS))
@pytest.mark.parametrize("value", ["hello", None], ids=["str", "none"])
def test_a_procedure_handles_own_call_is_unchecked_so_only_an_estimate_stops_a_none(value, setup):
    # named test_a_procedure_handles_own_call_hands_on_a_str_and_a_none_that_nothing_estimates_unchecked until v1.1081 (row MSG1c,
    # review iter-1058 nit 4), a name that fit four of its six cases, and
    # named test_a_procedure_handles_own_call_hands_the_provider_what_fn_passes_unchecked until v1.1080 (row MSG1b,
    # review iter-1057 should-fix 1), when it ran on a plain executor alone, where nothing estimates the messages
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
                  clock=lambda: 0.0, now=lambda: TS, id_factory=lambda: "id0", **SETUPS[setup]())

    def run():
        return ex.call("o", [MSG], procedures=[proc], pin_route=PID, pinned_by="test", allow_below_bar=True)

    if value is not None or setup == "plain":  # handed on as given
        result = run()
        assert handed == [value] and type(handed[0]) is type(value) and seen == []
        assert result.model == PID and [rec["outcome"] for rec in monitor.records] == ["ok", "ok"]
        return
    with pytest.raises(AllModelsFailed if setup == "limiter" else TypeError) as raised:
        run()
    assert handed == [] and seen == [NOT_ITERABLE]  # v1.507's estimate raised into fn, no provider call
    if setup == "limiter":  # the reservation's estimate: fn lets it through, so the entry's error record
        assert [(rec["model"], rec["outcome"], rec["error"]) for rec in monitor.records] == \
            [(PID, "error", "TypeError: " + NOT_ITERABLE)]
    else:  # the hold's estimate, a bug: it leaves .call once fn has ended, with no record
        assert type(raised.value) is TypeError and str(raised.value) == NOT_ITERABLE
        assert monitor.records == []


# --- review iter-1054 nit 3: the docstrings -------------------------------------------------------------------

@pytest.mark.parametrize("name, words", [
    ("call", "From v1.1076 ``messages`` must be a ``list`` of mappings, checked right before ``tags`` "
             "(DESIGN 7 v1.1076)."),
    ("call_pair", "From v1.1076 its ``messages`` as :meth:`call`'s, checked right before ``tags`` (DESIGN 7 v1.1076)."),
    ("call_delegated", "From v1.1076 ``messages`` is checked as in :meth:`call`, right before ``tags``, on the harness "
                       "path too (DESIGN 7 v1.1076)."),
    ("call_workflow", "From v1.1076 each step's messages, after v1.732's ``list`` check, must hold only mappings: a "
                      "mapping's steps are checked before ``tags``, a callable's return at its step before that "
                      "step's select (DESIGN 7 v1.1076)."),
], ids=["call", "call_pair", "call_delegated", "call_workflow"])
def test_each_entry_points_docstring_gains_a_v1_1076_sentence_as_it_gained_a_v1_1074_one(name, words):
    doc = " ".join(getattr(Executor, name).__doc__.split())
    after = V1_1086_SENTENCE.get(name)  # from v1.1086 (row EXEC1a), whose sentence follows v1.1076's in three
    after = V1_1113_SENTENCE.get(name, after)  # from v1.1113 (row HEALTH3f), whose sentence follows it in call_pair's
    assert doc.endswith(words if after is None else words + " " + after) and "v1.1074" in doc


# DESIGN 7 v1.1086 (row EXEC1a): the sentence each of the three entry points that need a provider gained last
V1_1086_SENTENCE = {
    "call": "From v1.1086 an executor whose ``provider`` is None raises ``ValueError`` first (DESIGN 7 v1.1086).",
    "call_delegated": "From v1.1086, given no ``harness``, an executor whose ``provider`` is None raises ``ValueError`` "
                      "first, before the mode check (DESIGN 7 v1.1086).",
    "call_workflow": "From v1.1086 an executor whose ``provider`` is None raises ``ValueError`` first (DESIGN 7 "
                     "v1.1086).",
}

# DESIGN 7 v1.1113 (row HEALTH3f): the sentence `.call_pair`'s docstring gained last
V1_1113_SENTENCE = {
    "call_pair": "From v1.1113 the :class:`RateLimited` it raises holds ``.health_moves`` ``()``, set before its "
                 "throttle record, as does the one a hand-off given a ``harness`` raises (DESIGN 7 v1.1113).",
}


def test_check_messages_docstring_says_call_workflow_keeps_its_own_list_words():
    doc = " ".join(_check_messages.__doc__.split())
    assert doc.endswith("``call_workflow`` keeps v1.732's own ``list`` check and its words before each call here, so "
                        "there only the item branch is reached.")


# --- docs -----------------------------------------------------------------------------------------------------

LEAD = "- v1.1076 a call's messages are checked (row MSG1, SCOUT iter 1050 probe; v1.507, v1.732 and v1.1074): "
# from v1.1080 (row MSG1b) each restated item goes on past what v1.1079 restated, as
# tests/test_call_messages_restated_v1_1080.py pins, so these pin v1.1079's part and its mark
NONE_HEAD = ("and `None` raised a bare `TypeError: 'NoneType' object is not iterable` from that estimate in "
             "`.call` when it estimated, with `prompt_tokens` None, reached the provider from `.call` given "
             "`prompt_tokens`, which skips the estimate, ")
NONE_MARK = "(restated at v1.1079, row MSG1a, review iter-1054 nit 1, where it said "
TAKEN_HEAD = ("  - Taken, left to the provider or harness: an empty list, and a mapping with no `role` or `content` or "
              "with other keys, and a mapping that is no `dict`. Which keys a message holds, whether a request may "
              "hold no message, and how a mapping that is no `dict` is serialized are each provider's rule, and a "
              "harness or procedure may build its own request from what it is handed, so refusing them would refuse "
              "calls that run on a provider or harness that takes them. `OpenAICompatibleProvider` (6) takes no "
              "mapping that is no `dict`: its `json.dumps` of the request raises a bare `TypeError`, for a "
              "`types.MappingProxyType` message `Object of type mappingproxy is not JSON serializable`, before any "
              "request is sent, and since that is no `ProviderError`, ")
TAKEN_MARK = ("(restated at v1.1079, row MSG1a, review iter-1054 should-fix 1, where it named no mapping that is no "
              "`dict` and not this provider's `TypeError`; ")
CHANGED = ("`None` raises this `ValueError` in `.call`, where v1.507's estimate raised a `TypeError` with "
           "`prompt_tokens` None and the provider was handed it with `prompt_tokens` given, and in `.call_pair` and "
           "`.call_delegated`, where it reached the harness or provider")
CHANGED_MARK = (", each of which passes a list of mappings (restated at v1.1079, row MSG1a, review iter-1054 nit 1, "
                "where it said only that v1.507's estimate raised a `TypeError` on `None` in `.call`; ")
NOT_HEAD = ("  - Not in this version: v1.507's estimate still counts a message only when it is a `dict`, so a mapping "
            "that is no `dict` adds 0 tokens, as at v1.1075; a message's keys and values, and the parts of a list "
            "`content`, which the provider reads; and a procedure handle's own `call(call_messages)` (v1.578), whose "
            "messages `fn` builds and which hands them to the provider unchecked, ")
NOT_MARK = "(restated at v1.1079, row MSG1a, review iter-1054 should-fix 3, where it named no procedure's call; "
TESTS_TAIL = ("; and the CHANGELOG line and the Status line; from v1.1079 (row MSG1a, review iter-1054 should-fix 1 to "
              "3 and nits 1 to 3) tests/test_call_messages_restated_v1_1079.py: each refused `messages` through "
              "`.call_delegated` with a `harness`, the harness uncalled and no ID drawn; `None` with `prompt_tokens` "
              "given refused by `.call`; a `types.MappingProxyType` message through `.call` on "
              "`OpenAICompatibleProvider`, its `TypeError` with no request, record or fallback, and v1.507's estimate "
              "of it at 0 tokens; a procedure handle's `str` and `None` handed to the provider as given; the entry "
              "points' and `_check_messages`'s docstrings; the restated sub-bullets, the CHANGELOG line and the "
              "Status line.")
CLAUSE = ("v1.1079, docs and tests: DESIGN 7 v1.1076 says a message that is a mapping and no `dict` is the provider's "
          "to serialize, which `OpenAICompatibleProvider` cannot, that a procedure handle's own `call` is not checked, "
          "and that `None` raised a `TypeError` in `.call` only when it estimated; `.call_delegated` with a harness "
          "is tested (row MSG1a)")  # its words the CHANGELOG line's from v1.1080 (row MSG1b, review iter-1057 nit 3)
LINE = ("- v1.1079 (2026-12-22): docs and tests (7, row MSG1a, review iter-1054 should-fix 1 to 3 and nits 1 to 3). "
        "DESIGN 7 v1.1076 says a message that is a mapping and no `dict` is the provider's to serialize, which "
        "`OpenAICompatibleProvider` cannot, that a procedure handle's own `call` is not checked, and that `None` "
        "raised a `TypeError` in `.call` only when it estimated; `.call_delegated` with a harness is tested on each "
        "refused `messages`. No function, message or output changes.")


def _block():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    return lines[at:at + 8]


def test_the_lead_says_none_raised_the_type_error_in_call_only_when_it_estimated():
    lead = _block()[0]
    assert lead.count("; " + NONE_HEAD) == 1 and lead.count(NONE_MARK) == 1
    # from v1.1080 (row MSG1b, review iter-1057 nit 4) the mark quotes the words it replaced, so they are looked
    # for before it
    assert "from that estimate in `.call` and reached the harness" not in lead[:lead.index(NONE_MARK)]


def test_the_taken_item_names_a_mapping_that_is_no_dict_and_the_bundled_providers_type_error():
    block = _block()
    assert block[3].startswith(TAKEN_HEAD) and block[3].count(TAKEN_MARK) == 1
    assert block[2].startswith("  - The rule: ") and block[4].startswith("  - Changed: ")


def test_the_changed_item_says_when_call_estimated_a_none():
    changed = _block()[4]
    assert changed.count(CHANGED) == 1 and changed.count(CHANGED_MARK) == 1 and changed.endswith(").")
    assert "raised a `TypeError`, and in `.call_pair`" not in changed


def test_the_not_in_this_version_item_names_a_procedure_handles_own_call():
    item = _block()[5]
    assert item.startswith(NOT_HEAD) and item.count(NOT_MARK) == 1 and item.endswith(").")


def test_the_tests_item_names_this_file_and_v1_1077s_bullet_still_follows_the_block():
    block = _block()
    assert block[6].startswith("  - Tests (tests/test_call_messages_v1_1076.py): ")
    assert block[6].count(TESTS_TAIL[:-1] + "; from v1.1080 (row MSG1b, ") == 1  # from v1.1080 (row MSG1b)
    assert block[7].startswith("- v1.1077 a plain call's own hand-off tags (row TAG2, SCOUT iter 1050 probe; ")
    assert all(_no_dash(x) for x in block)
    assert sum(x.count("(restated at v1.1079, row MSG1a, review iter-1054 ") for x in block) == 4


def test_the_changelog_holds_v1_1079_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1079_and_the_status_line_leads_with_it until v1.1080 (row MSG1b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1079_and_its_clause_comes_second_in_the_status_line until v1.1083 (row ROUTER1a),
    # whose clause made v1.1079's the line's last, and
    # test_the_changelog_holds_v1_1079_and_its_clause_ends_the_status_line until v1.1084 (row ROUTER1b),
    # whose clause pushed v1.1079's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-122] == LINE
    assert changelog[-123].startswith("- v1.1078 (2026-12-22): ")
    assert changelog[-121].startswith("- v1.1080 (2026-12-22): ")  # from v1.1080 (row MSG1b)
    assert sum(x.startswith("- v1.1079 ") for x in changelog) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1079, " not in status and "(row MSG1a)" not in status  # from v1.1084 (row ROUTER1b)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1074, " not in status and "(row TAG1a)" not in status  # v1.1079's clause pushed v1.1074's off
    assert "; v1.1075, " not in status and "(row TAG1b)" not in status  # from v1.1080 (row MSG1b)
    assert "; v1.1078, " not in status and "(row TAG1c)" not in status  # from v1.1083 (row ROUTER1a)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
