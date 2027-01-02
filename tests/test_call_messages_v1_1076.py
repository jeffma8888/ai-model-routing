"""DESIGN 7 v1.1076 (row MSG1, SCOUT iter 1050 probe): `.call`, `.call_pair` and `.call_delegated` refuse a
`messages` that is no list, or holds an item that is no mapping, and `.call_workflow` a step's messages holding such
an item, each with a `ValueError` naming the type and the item's index, before any routing, clock read, random draw,
ID, provider or harness call or record (a callable `step_messages`'s return at its step, before that step's select).

To v1.1075 a `str`, a tuple or a list of strings reached the provider or harness as given, `.call` estimated a `str`
at 0 prompt tokens, and `None` raised a bare `TypeError` from that estimate; an empty list and a message's keys stay
the provider's or harness's to judge.
"""

import itertools
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType

import pytest

import test_workflow_rate_limits as W
from model_routing import Executor, FakeProvider, Monitor, estimate_prompt_tokens
from model_routing import executor as executor_module
from test_call_pair import MESSAGES as PAIR_MESSAGES, TS, harness
from test_delegated_rate_limits import BRIEF, _decision, _router as delegated_router
from test_executor_health import MESSAGES, _ok, _router as health_router
from test_select_pair import LEAVES, ROOTS, router as pair_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
ENTRIES = ("call", "call_pair", "call_delegated", "call_workflow")
PLAIN = ("call", "call_pair", "call_delegated")
MSG = {"role": "user", "content": "hi"}
# each is no list
NO_LIST = ["hello", ("x",), (MSG,), None, MSG, 7, b"hi", {"role", "user"}]
# each a list whose first item that is no mapping is at the index given
BAD_ITEM = [(["hello"], 0), ([MSG, "x"], 1), ([MSG, None], 1), ([MSG, ("role", "user")], 1), ([[("role", "user")]], 0),
            ([MSG, MSG, 7, "x"], 2), ([b"hi"], 0)]
# each taken and passed on as given
GOOD = [[], [{"role": "user"}], [{}], [MappingProxyType({"role": "user", "content": "hi"})],
        [MSG, {"role": "assistant", "content": "ok", "name": "a"}]]
_KEEP = object()


class Run:
    """One entry point on a fresh executor whose clock, now, ID factory, random draw and select are counted."""

    def __init__(self, entry):
        self.entry, self.reads, self.selects, self.harness_calls = entry, [], [], []
        router = {"call": health_router, "call_pair": pair_router, "call_delegated": delegated_router,
                  "call_workflow": W._router}[entry]()
        script = dict(W.SCRIPT) if entry == "call_workflow" else {"f/a": _ok, "f/b": _ok, "f/c": _ok}
        self.provider, self.monitor, ids = FakeProvider(script), Monitor(), itertools.count()
        self.executor = Executor(router, self.provider, monitor=self.monitor,
                                 clock=lambda: self._read("clock", 0.0), now=lambda: self._read("now", TS),
                                 id_factory=lambda: self._read("id", f"id{next(ids)}"),
                                 random=lambda: self._read("random", 0.0))
        self.decision = None
        if entry == "call_delegated":
            self.decision = _decision(self.executor)
        elif entry == "call_workflow":
            self.decision = router.select_workflow(W.WF, "cost_effective")
        for name in ("select", "select_pair"):
            original = getattr(router, name)
            setattr(router, name, self._spy(name, original))

    def _read(self, what, value):
        self.reads.append(what)
        return value

    def _spy(self, name, original):
        def spy(*args, **kwargs):
            self.selects.append(name)
            return original(*args, **kwargs)
        return spy

    def __call__(self, messages=_KEEP, **kwargs):
        ex = self.executor
        if self.entry == "call":  # task s shadows every call, so a draw would show
            return ex.call("s", MESSAGES if messages is _KEEP else messages, **kwargs)
        if self.entry == "call_pair":
            return ex.call_pair("t", ROOTS, LEAVES, PAIR_MESSAGES if messages is _KEEP else messages,
                                kwargs.pop("harness", harness(self.harness_calls)), **kwargs)
        if self.entry == "call_delegated":
            return ex.call_delegated(self.decision, BRIEF if messages is _KEEP else messages, **kwargs)
        step_messages = kwargs.pop("step_messages", None)
        if step_messages is None:
            step_messages = dict(W.MESSAGES)
            if messages is not _KEEP:
                step_messages["check"] = messages
        return ex.call_workflow(self.decision, step_messages, **kwargs)

    def untouched(self):
        return (self.reads, self.selects, self.provider.calls, self.harness_calls, self.monitor.records) == \
            ([], [], [], [], [])

    def handed(self):
        """Each messages the provider or harness was handed, in order."""
        return [call[-1] for call in (self.harness_calls if self.entry == "call_pair" else self.provider.calls)]


# --- the refusal -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("messages", NO_LIST, ids=[f"nolist{i}" for i in range(len(NO_LIST))])
@pytest.mark.parametrize("entry", PLAIN)
def test_a_messages_that_is_no_list_is_refused_before_any_routing_read_id_call_or_record(entry, messages):
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run(messages)
    assert type(raised.value) is ValueError
    assert str(raised.value) == f"messages must be a list of mappings, got {type(messages).__name__}"
    assert run.untouched()


@pytest.mark.parametrize("messages, index", BAD_ITEM, ids=[f"item{i}" for i in range(len(BAD_ITEM))])
@pytest.mark.parametrize("entry", PLAIN)
def test_an_item_that_is_no_mapping_is_refused_by_its_index_before_any_routing_read_id_call_or_record(
        entry, messages, index):
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run(messages)
    assert type(raised.value) is ValueError
    assert str(raised.value) == f"messages item {index} must be a mapping, got {type(messages[index]).__name__}"
    assert run.untouched()


@pytest.mark.parametrize("messages", NO_LIST, ids=[f"nolist{i}" for i in range(len(NO_LIST))])
def test_call_workflow_keeps_v1_732s_words_for_a_steps_messages_that_are_no_list(messages):
    run = Run("call_workflow")
    with pytest.raises(ValueError) as raised:
        run(messages)
    assert str(raised.value) == f"step_messages for step 'check' must be a list, got {type(messages).__name__}"
    assert run.untouched()


@pytest.mark.parametrize("messages, index", BAD_ITEM, ids=[f"item{i}" for i in range(len(BAD_ITEM))])
@pytest.mark.parametrize("step", ["extract", "check"])
def test_call_workflow_refuses_a_mapping_steps_item_that_is_no_mapping_before_any_id_select_call_or_record(
        step, messages, index):
    run = Run("call_workflow")
    step_messages = {**W.MESSAGES, step: messages}
    with pytest.raises(ValueError) as raised:
        run(step_messages=step_messages)
    assert type(raised.value) is ValueError
    assert str(raised.value) == (f"step_messages for step {step!r} item {index} must be a mapping, "
                                 f"got {type(messages[index]).__name__}")
    assert run.untouched()


def test_call_workflow_checks_a_mapping_step_by_step_so_the_first_steps_item_comes_before_a_later_steps_list():
    run = Run("call_workflow")
    with pytest.raises(ValueError) as raised:
        run(step_messages={"extract": ["x"], "check": "y"})
    assert str(raised.value) == "step_messages for step 'extract' item 0 must be a mapping, got str"
    with pytest.raises(ValueError) as raised:
        Run("call_workflow")(step_messages={"extract": "x", "check": ["y"]})
    assert str(raised.value) == "step_messages for step 'extract' must be a list, got str"


@pytest.mark.parametrize("messages, index", BAD_ITEM, ids=[f"item{i}" for i in range(len(BAD_ITEM))])
def test_a_callables_step_item_that_is_no_mapping_is_refused_at_its_step_before_its_select(messages, index):
    run = Run("call_workflow")
    asked = []

    def step_messages(step, results):
        asked.append((step, len(results), len(run.selects), len(run.provider.calls)))
        return messages if step == "check" else W.MESSAGES[step]
    with pytest.raises(ValueError) as raised:
        run(step_messages=step_messages)
    assert str(raised.value) == (f"step_messages for step 'check' item {index} must be a mapping, "
                                 f"got {type(messages[index]).__name__}")
    assert [(step, done) for step, done, _, _ in asked] == [("extract", 0), ("check", 1)]
    # the first step ran and was recorded, as at a refusal by v1.732's list check there; the second step made no
    # select and no provider call after its messages were asked for
    assert [rec["task"] for rec in run.monitor.records] == ["extract"]
    assert asked[1][2:] == (len(run.selects), len(run.provider.calls)) and run.selects and run.provider.calls


def test_a_callables_first_step_item_is_refused_before_any_select_call_or_record():
    run = Run("call_workflow")
    with pytest.raises(ValueError, match=r"^step_messages for step 'extract' item 0 must be a mapping, got str$"):
        run(step_messages=lambda step, results: ["x"])
    assert (run.selects, run.provider.calls, run.monitor.records) == ([], [], [])


# --- what is taken ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("messages", GOOD, ids=[f"good{i}" for i in range(len(GOOD))])
@pytest.mark.parametrize("entry", ENTRIES)
def test_an_empty_list_and_any_mapping_items_are_taken_and_passed_on_as_given(entry, messages):
    run = Run(entry)
    before = [dict(m) for m in messages]
    run(messages)
    handed = run.handed()
    if entry == "call_workflow":  # the check step's own call; the extract step is handed W's messages
        handed = [m for (model, m) in run.provider.calls[1:]]
    assert handed and all(m is messages for m in handed)
    assert [dict(m) for m in messages] == before and run.monitor.records


@pytest.mark.parametrize("entry", ENTRIES)
def test_a_list_subclass_is_a_list(entry):
    class Messages(list):
        pass
    messages = Messages([MSG])
    run = Run(entry)
    run(messages)
    assert run.monitor.records


# --- where the check stands among each entry point's checks -----------------------------------------------------

@pytest.mark.parametrize("kwargs, words", [
    (dict(prompt_tokens=-1), "prompt_tokens must be"),
    (dict(session_id=""), "session_id must be None or a non-empty string"),
    (dict(pinned_by="ops"), "pinned_by needs a pin_route"),
    (dict(signals=[1]), "signals must be None or a mapping"),
    (dict(pin_route="f/a"), "a pinned call needs a pinned_by tag"),
], ids=["prompt_tokens", "session_id", "pinned_by", "signals", "pin_route"])
def test_call_checks_messages_after_its_earlier_checks(kwargs, words):
    run = Run("call")
    with pytest.raises(ValueError) as raised:
        run("hello", **kwargs)
    assert str(raised.value).startswith(words)
    assert run.untouched()


@pytest.mark.parametrize("entry, kwargs, words", [
    ("call_pair", dict(harness=5), "harness must be a callable, got int"),
    ("call_pair", dict(harness_reserves="x"), "harness_reserves must be"),
    ("call_delegated", dict(harness=5), "harness must be None or a callable, got int"),
    ("call_delegated", dict(harness_reserves=True), "harness_reserves needs a harness"),
], ids=["pair-harness", "pair-reserves", "delegated-harness", "delegated-reserves"])
def test_the_pair_and_delegated_entry_points_check_messages_after_their_earlier_checks(entry, kwargs, words):
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run("hello", **kwargs)
    assert str(raised.value).startswith(words)
    assert run.untouched()


@pytest.mark.parametrize("entry", PLAIN)
def test_messages_are_checked_right_before_tags_and_the_deadline(entry):
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run(["x"], tags={"team": 7}, deadline_s=0)
    assert str(raised.value) == "messages item 0 must be a mapping, got str"
    assert run.untouched()
    with pytest.raises(ValueError, match=r"^tags must be None or a mapping of str to str, got \{'team': 7\}$"):
        Run(entry)([MSG], tags={"team": 7}, deadline_s=0)


def test_call_delegated_checks_messages_after_the_decisions_depth():
    run = Run("call_delegated")
    run.decision = replace(run.decision, depth=-1)
    with pytest.raises(ValueError, match="^decision depth must be None or an int >= 0"):
        run("hello")
    assert run.untouched()


@pytest.mark.parametrize("kwargs, words", [
    (dict(signals=[1]), "signals must be None or a mapping"),
    (dict(policy=5), "policy must be None or a Policy, got int"),
], ids=["signals", "policy"])
def test_call_workflow_checks_a_mapping_steps_items_after_its_earlier_checks(kwargs, words):
    run = Run("call_workflow")
    with pytest.raises(ValueError) as raised:
        run(["x"], **kwargs)
    assert str(raised.value).startswith(words)
    assert run.untouched()


def test_call_workflow_checks_a_mapping_steps_items_before_tags_and_validate():
    run = Run("call_workflow")
    with pytest.raises(ValueError) as raised:
        run(["x"], tags={"team": 7}, validate=5)
    assert str(raised.value) == "step_messages for step 'check' item 0 must be a mapping, got str"
    assert run.untouched()


# --- what it is for ---------------------------------------------------------------------------------------------

def test_v1_507s_count_reads_a_str_at_0_prompt_tokens_and_a_dict_message_by_its_content():
    # named test_a_str_is_estimated_at_0_prompt_tokens_so_its_window_check_read_no_prompt until v1.1079
    # (row MSG1a, review iter-1054 nit 2), though it calls only the estimate and no window check, and
    # test_v1_507s_estimate_counts_a_str_at_0_prompt_tokens_and_a_dict_message_by_its_content until v1.1144
    # (row EST1), from which estimate_prompt_tokens refuses a str and the executor's own count, the one
    # .call read a str by to v1.1075, still reads it at 0
    count = executor_module._count_prompt_tokens
    assert count("x" * 40_000) == 0 and count([{"content": "x" * 40}]) == 10
    assert estimate_prompt_tokens([{"content": "x" * 40}]) == 10
    with pytest.raises(ValueError, match="^messages must be an iterable of mappings, got str$"):
        estimate_prompt_tokens("x" * 40_000)


def test_the_scouts_str_no_longer_reaches_the_provider():
    run = Run("call")
    with pytest.raises(ValueError, match="^messages must be a list of mappings, got str$"):
        run("hello")
    assert run.provider.calls == [] and run.monitor.records == []


# --- docs -------------------------------------------------------------------------------------------------------

LEAD = "- v1.1076 a call's messages are checked (row MSG1, SCOUT iter 1050 probe; v1.507, v1.732 and v1.1074): "
CLAUSE = ("v1.1076, spec, code and tests: `.call`, `.call_pair`, `.call_delegated` and `.call_workflow` refuse a "
          "`messages` that is no list, or holds an item that is no mapping, with a `ValueError` naming its type and "
          "the item's index, before any routing, provider call or record, where a `str` reached the provider as given "
          "on every route entry (row MSG1)")
LINE = ("- v1.1076 (2026-12-22): spec, code and tests (7, row MSG1, SCOUT iter 1050 probe). `Executor.call`, "
        "`call_pair`, `call_delegated` and `call_workflow` refuse a `messages` that is no `list`, or holds an item "
        "that is no mapping, with a `ValueError` naming its type and the item's index, before any routing, provider "
        "call or record, where to v1.1075 a `str`, a tuple or a list of strings reached the provider as given on "
        "every route entry. An empty list and a message's keys stay the provider's or harness's to judge.")


def test_design_7_states_v1_1076_after_v1_1074s_block_and_before_v1_1077s_bullet():
    # named test_design_7_states_v1_1076_after_v1_1074s_block_and_before_v1_691s_bullet until v1.1077 (row TAG2),
    # whose bullet follows v1.1076's block, v1.691's next after it
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert lines[at - 1].startswith("  - Tests (tests/test_call_tags_v1_1074.py): ")
    assert lines[at + 7].startswith("- v1.1077 a plain call's own hand-off tags (row TAG2, SCOUT iter 1050 probe; ")  # from v1.1077
    block = lines[at:at + 7]
    assert [x.split(":")[0] for x in block[1:]] == [
        "  - Checks", "  - The rule", "  - Taken, left to the provider or harness", "  - Changed",
        "  - Not in this version", "  - Tests (tests/test_call_messages_v1_1076.py)"]
    text = "\n".join(block)
    for words in ("`ValueError: messages must be a list of mappings, got <type>`",
                  "`ValueError: messages item <index> must be a mapping, got <type>`",
                  "`ValueError: step_messages for step <step repr> item <index> must be a mapping, got <type>`",
                  "right before their v1.1074 `tags` check", "right after v1.732's `list` check and before that step's",
                  "an empty list, and a mapping with no `role` or `content`"):
        assert words in text, words
    assert text.isascii() and "\u2013" not in text and "\u2014" not in text
    seven = "\n".join(lines).split("\n## 7. ", 1)[1].split("\n## 8. ", 1)[0]
    assert LEAD in seven


def test_the_changelog_holds_v1_1076_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1076_and_the_status_line_leads_with_it until v1.1077 (row TAG2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1076_and_its_clause_comes_second_in_the_status_line until v1.1080 (row MSG1b),
    # whose clause made v1.1076's the line's last, and
    # test_the_changelog_holds_v1_1076_and_its_clause_ends_the_status_line until v1.1081 (row MSG1c),
    # whose clause pushed v1.1076's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-125] == LINE
    assert changelog[-126].startswith("- v1.1075 (2026-12-22): ")
    assert changelog[-124].startswith("- v1.1077 (2026-12-22): ")  # from v1.1077 (row TAG2)
    assert sum(x.startswith("- v1.1076 ") for x in changelog) == 1
    assert LINE.isascii() and "\u2013" not in LINE and "\u2014" not in LINE and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1076, " not in status and "(row MSG1)" not in status  # from v1.1081 (row MSG1c)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1071, " not in status and "(row NUM2)" not in status  # v1.1076's clause pushed v1.1071's off
    assert "; v1.1072, " not in status and "(row CAL3a)" not in status  # from v1.1077 (row TAG2)
    assert "; v1.1075, " not in status and "(row TAG1b)" not in status  # from v1.1080 (row MSG1b)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
