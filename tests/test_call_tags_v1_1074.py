"""DESIGN 7 v1.1074 (row TAG1, part TAG1a, SCOUT iter 1050 probe): `.call`, `.call_pair`, `.call_delegated` and
`.call_workflow` refuse a `tags` that is not None and not a mapping of str to str with `.record_mode`'s
`ValueError: tags must be None or a mapping of str to str, got <repr>`, before any routing, clock read, random draw,
ID, provider or harness call or record, so a call writes no tag `report --by tag:<key>` cannot sort beside the others.

To v1.1073 they took any mapping and wrote it into every record: `tags={"team": 7}` wrote `"team": 7`, and a log
holding it and then a call's `"team": "7"` ended `report --by tag:team` with `error: '<' not supported between
instances of 'str' and 'int'`, exit 2; a list of pairs was read by `dict()`, and a list or str `dict()` cannot read
raised `dict`'s own error, in `.call` after `select` and in `.call_pair` after `select_pair`.
"""

import itertools
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

import pytest

import test_workflow_rate_limits as W
from model_routing import Executor, FakeProvider, Monitor, load_records, report
from test_call_pair import MESSAGES as PAIR_MESSAGES, TS, harness
from test_delegated_rate_limits import BRIEF, _decision, _router as delegated_router
from test_executor_health import MESSAGES, _ok, _router as health_router
from test_select_pair import LEAVES, ROOTS, router as pair_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
ENTRIES = ("call", "call_pair", "call_delegated", "call_workflow")
# each is not None and not a mapping of str keys to str values
BAD = [{"team": 7}, {7: "x"}, {"team": None}, {"team": True}, {"team": ["7"]}, {"team": 7.0}, {b"team": "7"},
       {"team": "7", "cost_center": 12}, ["a"], "x", [("team", "7")], 7, ("team", "7"), {"team"}]
# {"": "x"}, an empty key, was taken here until v1.1109 (row BUD2), which refuses it (tests/test_call_tags_form_v1_1109.py)
GOOD = [None, {}, {"team": "7"}, MappingProxyType({"team": "7", "env": "prod"})]


def _message(tags):
    return f"tags must be None or a mapping of str to str, got {tags!r}"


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

    def __call__(self, **kwargs):
        ex = self.executor
        if self.entry == "call":
            return ex.call("s", MESSAGES, **kwargs)  # task s shadows every call, so a draw would show
        if self.entry == "call_pair":
            return ex.call_pair("t", ROOTS, LEAVES, PAIR_MESSAGES, kwargs.pop("harness", harness(self.harness_calls)),
                                **kwargs)
        if self.entry == "call_delegated":
            return ex.call_delegated(self.decision, BRIEF, **kwargs)
        return ex.call_workflow(self.decision, kwargs.pop("step_messages", W.MESSAGES), **kwargs)

    def untouched(self):
        return (self.reads, self.selects, self.provider.calls, self.harness_calls, self.monitor.records) == \
            ([], [], [], [], [])


def _record_mode_message(tags):
    run = Run("call_delegated")
    with pytest.raises(ValueError) as raised:
        run.executor.record_mode(run.decision, "delegate", 100, tags=tags)
    assert run.untouched()
    return str(raised.value)


# --- the refusal -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tags", BAD, ids=[f"bad{i}" for i in range(len(BAD))])
@pytest.mark.parametrize("entry", ENTRIES)
def test_a_bad_tags_is_refused_with_record_modes_message_before_any_routing_read_id_call_or_record(entry, tags):
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run(tags=tags)
    assert type(raised.value) is ValueError
    assert str(raised.value) == _message(tags) == _record_mode_message(tags)
    assert run.untouched()


@pytest.mark.parametrize("entry", ENTRIES)
def test_the_scouts_number_tag_is_refused_where_v1_1073_wrote_it(entry):
    run = Run(entry)
    with pytest.raises(ValueError, match=r"^tags must be None or a mapping of str to str, got \{'team': 7\}$"):
        run(tags={"team": 7})
    assert run.monitor.records == []


@pytest.mark.parametrize("tags", GOOD, ids=[f"good{i}" for i in range(len(GOOD))])
@pytest.mark.parametrize("entry", ENTRIES)
def test_good_tags_and_a_read_only_mapping_are_taken_and_copied(entry, tags):
    # named test_good_tags_an_empty_key_and_a_read_only_mapping_are_taken_and_copied until v1.1109 (row BUD2)
    run = Run(entry)
    before = None if tags is None else dict(tags)
    run(tags=tags)
    added = {"call": {}, "call_pair": {}, "call_delegated": {"delegated": "true", "parent": "f/b"},
             "call_workflow": {"workflow": "intake", "workflow_run": "id0"}}[entry]
    records = run.monitor.records
    expected = [{**dict(tags or {}), **added}] * len(records)
    if entry == "call":  # the routed call's record, then its shadow's (7 v1.607)
        expected = [dict(tags or {}), {**dict(tags or {}), "shadow": "true"}]
    assert records and [rec["tags"] for rec in records] == expected
    assert all(rec["tags"] is not tags for rec in records)
    assert (None if tags is None else dict(tags)) == before


def test_record_mode_still_takes_good_tags():
    # named test_record_mode_still_takes_an_empty_key_and_good_tags until v1.1109 (row BUD2)
    run = Run("call_delegated")
    for tags in GOOD:
        rec = run.executor.record_mode(run.decision, "delegate", 100, tags=tags)
        assert rec["tags"] == dict(tags or {}) and rec["tags"] is not tags


# --- where the check stands among each entry point's checks -----------------------------------------------------

@pytest.mark.parametrize("kwargs, words", [
    (dict(prompt_tokens=-1), "prompt_tokens must be"),
    (dict(session_id=""), "session_id must be None or a non-empty string"),
    (dict(pinned_by="ops"), "pinned_by needs a pin_route"),
    (dict(signals=[1]), "signals must be None or a mapping"),
], ids=["prompt_tokens", "session_id", "pinned_by", "signals"])
def test_call_checks_tags_after_its_earlier_checks(kwargs, words):
    run = Run("call")
    with pytest.raises(ValueError) as raised:
        run(tags={"team": 7}, **kwargs)
    assert str(raised.value).startswith(words)
    assert run.untouched()


@pytest.mark.parametrize("entry", ENTRIES)
def test_tags_are_checked_right_before_deadline_s_or_before_it(entry):
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run(tags={"team": 7}, deadline_s=0)
    assert str(raised.value) == _message({"team": 7})
    assert run.untouched()
    with pytest.raises(ValueError, match="^deadline_s must be None or a finite number above 0, got 0$"):
        Run(entry)(tags={"team": "7"}, deadline_s=0)


@pytest.mark.parametrize("entry, kwargs, words", [
    ("call_pair", dict(harness=5), "harness must be a callable, got int"),
    ("call_pair", dict(harness_reserves="x"), "harness_reserves must be"),
    ("call_delegated", dict(harness=5), "harness must be None or a callable, got int"),
    ("call_delegated", dict(harness_reserves=True), "harness_reserves needs a harness"),
    ("call_workflow", dict(step_messages={"extract": []}), "step_messages must hold exactly the steps"),
    ("call_workflow", dict(signals=[1]), "signals must be None or a mapping"),
], ids=["pair-harness", "pair-reserves", "delegated-harness", "delegated-reserves", "workflow-step-messages",
        "workflow-signals"])
def test_the_other_entry_points_check_tags_after_their_earlier_checks(entry, kwargs, words):
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run(tags={"team": 7}, **kwargs)
    assert str(raised.value).startswith(words)
    assert run.untouched()


def test_call_workflow_checks_tags_before_validate():
    run = Run("call_workflow")
    with pytest.raises(ValueError) as raised:
        run(tags={"team": 7}, validate=5)
    assert str(raised.value) == _message({"team": 7})
    with pytest.raises(ValueError, match="^validate must be None, a callable or a mapping of step to callable"):
        Run("call_workflow")(tags={"team": "7"}, validate=5)


@pytest.mark.parametrize("entry, name", [("call_delegated", "delegated"), ("call_delegated", "parent"),
                                         ("call_workflow", "workflow"), ("call_workflow", "workflow_run")])
def test_a_reserved_name_with_a_value_that_is_no_str_gets_the_tags_error_and_with_a_str_the_reserved_name_one(
        entry, name):
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run(tags={name: 7})
    assert str(raised.value) == _message({name: 7})
    assert run.untouched()
    run = Run(entry)
    with pytest.raises(ValueError) as raised:
        run(tags={name: "x"})
    assert str(raised.value) == f"tag names {name} are set by {entry}; pass other names"
    assert run.untouched()


class Folding(Mapping):
    """Looks a key up whatever its case and iterates its keys as given, so `dict()` of it keeps their case."""

    def __init__(self, data):
        self._data = dict(data)

    def __getitem__(self, key):
        for name, value in self._data.items():
            if name.lower() == str(key).lower():
                return value
        raise KeyError(key)

    def __iter__(self):
        return iter(self._data)

    def __len__(self):
        return len(self._data)


@pytest.mark.parametrize("entry, name, added", [
    ("call_delegated", "Parent", {"delegated": "true", "parent": "f/b"}),
    ("call_workflow", "Workflow", {"workflow": "intake", "workflow_run": "id0"}),
])
def test_the_reserved_names_are_read_on_the_checked_copy_as_to_v1_1073(entry, name, added):
    tags = Folding({name: "x"})
    assert name.lower() in tags and name.lower() not in dict(tags)  # the mapping finds the name, its copy does not
    run = Run(entry)
    run(tags=tags)
    assert run.monitor.records and [rec["tags"] for rec in run.monitor.records] == \
        [{name: "x", **added}] * len(run.monitor.records)


@pytest.mark.parametrize("entry", ENTRIES + ("record_mode",))
def test_each_entry_point_writes_the_tags_it_checked_though_a_callback_changes_them_later(entry):
    tags = {"team": "7"}
    run = Run("call_delegated" if entry == "record_mode" else entry)
    executor = run.executor

    def change(read):
        def changed(*args, **kwargs):
            tags["team"] = 7  # before the moment v1.1073 copied: .call's select, .call_pair's, record_mode's now
            return read(*args, **kwargs)
        return changed

    if entry == "record_mode":
        executor.now = change(executor.now)
        records = [executor.record_mode(run.decision, "delegate", 100, tags=tags)]
    else:
        for name in ("select", "select_pair"):
            setattr(executor.router, name, change(getattr(executor.router, name)))
        executor.id_factory = change(executor.id_factory)
        run(tags=tags)
        records = run.monitor.records
    assert tags == {"team": 7} and records and run.reads
    assert [rec["tags"]["team"] for rec in records] == ["7"] * len(records)


# --- what it is for ---------------------------------------------------------------------------------------------

def test_a_log_of_calls_whose_number_tag_was_refused_reports_by_that_tag(tmp_path):
    log = tmp_path / "calls.jsonl"
    run = Run("call")
    run.executor.monitor = Monitor(log)
    with pytest.raises(ValueError):
        run(tags={"team": 7})
    run(tags={"team": "7"})
    rows = report(load_records(log), by="tag:team")
    assert [row["group"] for row in rows] == ["7"] and rows[0]["calls"] == 2  # the call and its shadow


# --- docs -------------------------------------------------------------------------------------------------------

LEAD = "- v1.1074 a call's tags are checked (row TAG1, part TAG1a, SCOUT iter 1050 probe; v1.687): "
CLAUSE = ("v1.1074, spec, code and tests: `.call`, `.call_pair`, `.call_delegated` and `.call_workflow` refuse a "
          "`tags` that is not None and not a mapping of str to str with `.record_mode`'s `ValueError`, before any "
          "routing, provider call or record, so no call writes a tag `report --by tag:<key>` cannot sort (row TAG1a)")
LINE = ("- v1.1074 (2026-12-22): spec, code and tests (7, row TAG1a, SCOUT iter 1050 probe). `Executor.call`, "
        "`call_pair`, `call_delegated` and `call_workflow` refuse a `tags` that is not None and not a mapping of str to "
        "str with `record_mode`'s `ValueError`, before any routing, provider call or record, where to v1.1073 they "
        "wrote any mapping into every record and a number tag beside a string one ended `report --by tag:K` with a sort "
        "error. A `tags` that passes runs and writes as at v1.1073, copied once, when it is checked.")


def test_design_7_states_v1_1074_after_v1_687s_block_and_before_v1_1076s_bullet():
    # named test_design_7_states_v1_1074_after_v1_687s_block_and_before_v1_691s_bullet until v1.1076 (row MSG1),
    # whose bullet follows v1.1074's block, v1.691's next after it
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert lines[at - 1].startswith("  - Not in this version: each task's and parent's share of advised hand-offs ")
    assert lines[at + 6].startswith("- v1.1076 a call's messages are checked (row MSG1, SCOUT iter 1050 probe; ")  # from v1.1076
    block = lines[at:at + 6]
    assert [x.split(":")[0] for x in block[1:]] == ["  - Checks", "  - An empty key is taken", "  - Changed",
                                                     "  - Not in this version", "  - Tests (tests/test_call_tags_v1_1074.py)"]
    text = "\n".join(block)
    assert "`ValueError: tags must be None or a mapping of str to str, got <repr>`" in text
    assert "right before their `deadline_s` check" in text and "right before their reserved-name checks" in text
    assert "(row TAG1b, 8.3)" in text and text.isascii() and "\u2013" not in text and "\u2014" not in text
    seven = "\n".join(lines).split("\n## 7. ", 1)[1].split("\n## 8. ", 1)[0]
    assert LEAD in seven


def test_the_changelog_holds_v1_1074_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1074_and_the_status_line_leads_with_it until v1.1075 (row TAG1b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1074_and_its_clause_comes_second_in_the_status_line until v1.1078 (row TAG1c),
    # whose clause made v1.1074's the line's last, and
    # test_the_changelog_holds_v1_1074_and_its_clause_ends_the_status_line until v1.1079 (row MSG1a),
    # whose clause pushed v1.1074's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-127] == LINE
    assert changelog[-128].startswith("- v1.1073 (2026-12-22): ")
    assert changelog[-126].startswith("- v1.1075 (2026-12-22): ")  # from v1.1075 (row TAG1b)
    assert sum(x.startswith("- v1.1074 ") for x in changelog) == 1
    assert LINE.isascii() and "\u2013" not in LINE and "\u2014" not in LINE and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1074, " not in status and "(row TAG1a)" not in status  # from v1.1079 (row MSG1a)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1069, " not in status and "(row SAME4d)" not in status  # v1.1074's clause pushed v1.1069's off
    assert "; v1.1070, " not in status and "(row SAME4e)" not in status  # from v1.1075 (row TAG1b)
    assert "; v1.1073, " not in status and "(row COUNT1)" not in status  # from v1.1078 (row TAG1c)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
