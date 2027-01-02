"""DESIGN 7 and 8.3 v1.1077 (row TAG2, SCOUT iter 1050 probe): `.call`, `.call_pair` and `.call_workflow` take a
caller tag named `delegated`, `parent` or `depth` and write it into each record as given, as they have since v1.11
and v1.691, so `report` by `tag:delegated` and a budget on that tag count such a call with `.call_delegated`'s
hand-offs. An entry point refuses a caller tag only of a name it writes itself: `.call_delegated` its `delegated`
and `parent` (and `depth` when the decision states one), `.call_workflow` its `workflow` and `workflow_run`, `.call`
its `shadow` when the task shadows. README's `report --by tag:delegated` sentence says so (it did not to v1.1076).
"""

import math
from pathlib import Path

import pytest

from model_routing import Budget, Monitor, budget_report, load_records, report
from test_call_tags_v1_1074 import Run

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
PLAIN = ("call", "call_pair", "call_workflow")
HANDOFF_TAGS = [{"delegated": "true"}, {"parent": "run-1"}, {"depth": "2"}, {"delegated": "false"},
                {"delegated": "true", "parent": "run-1", "depth": "1", "team": "search"}]
# what each entry point adds to a caller's tags (7 v1.11, v1.607 and v1.732), on the Run fixtures of v1.1074
ADDED = {"call": {}, "call_pair": {}, "call_workflow": {"workflow": "intake", "workflow_run": "id0"},
         "call_delegated": {"delegated": "true", "parent": "f/b"}}


def _expected(entry, tags, records):
    if entry == "call":  # the routed call's record, then its shadow's (7 v1.607)
        return [dict(tags), {**tags, "shadow": "true"}]
    return [{**tags, **ADDED[entry]}] * len(records)


# --- the rule ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tags", HANDOFF_TAGS, ids=[f"tags{i}" for i in range(len(HANDOFF_TAGS))])
@pytest.mark.parametrize("entry", PLAIN)
def test_a_plain_entry_point_writes_a_callers_handoff_tags_as_given(entry, tags):
    run = Run(entry)
    run(tags=tags)
    records = run.monitor.records
    assert records and [rec["tags"] for rec in records] == _expected(entry, tags, records)


@pytest.mark.parametrize("entry", ("call", "call_pair", "call_delegated"))
def test_the_workflow_names_are_written_as_given_where_the_entry_point_does_not_set_them(entry):
    tags = {"workflow": "mine", "workflow_run": "r7"}
    run = Run(entry)
    run(tags=tags)
    records = run.monitor.records
    assert records and [rec["tags"] for rec in records] == _expected(entry, tags, records)


def test_call_delegated_writes_a_callers_depth_as_given_on_a_decision_with_no_depth():
    run = Run("call_delegated")
    assert run.decision.depth is None
    run(tags={"depth": "2"})
    assert [rec["tags"] for rec in run.monitor.records] == [{"depth": "2", "delegated": "true", "parent": "f/b"}]


@pytest.mark.parametrize("tags, names", [({"delegated": "true"}, "delegated"), ({"parent": "run-1"}, "parent"),
                                         ({"delegated": "true", "parent": "run-1"}, "delegated, parent")])
def test_call_delegated_still_refuses_the_names_it_writes(tags, names):
    run = Run("call_delegated")
    with pytest.raises(ValueError) as raised:
        run(tags=tags)
    assert str(raised.value) == f"tag names {names} are set by call_delegated; pass other names"
    assert run.untouched()


@pytest.mark.parametrize("name", ("workflow", "workflow_run"))
def test_call_workflow_still_refuses_the_names_it_writes(name):
    run = Run("call_workflow")
    with pytest.raises(ValueError) as raised:
        run(tags={name: "x"})
    assert str(raised.value) == f"tag names {name} are set by call_workflow; pass other names"
    assert run.untouched()


# --- what it is for: the caller's own sub-agent counted with the hand-offs --------------------------------------

def _log(tmp_path):
    log = tmp_path / "calls.jsonl"
    for entry, tags in (("call_delegated", None), ("call_pair", {"delegated": "true", "parent": "run-1"}),
                        ("call_pair", None)):
        run = Run(entry)
        run.executor.monitor = Monitor(log)
        run(tags=tags)
    return load_records(log)


def test_report_by_tag_delegated_groups_a_plain_call_so_tagged_with_the_handoffs(tmp_path):
    records = _log(tmp_path)
    assert [rec["tags"] for rec in records] == [{"delegated": "true", "parent": "f/b"},
                                                 {"delegated": "true", "parent": "run-1"}, {}]
    rows = {row["group"]: row for row in report(records, by="tag:delegated")}
    assert {group: row["calls"] for group, row in rows.items()} == {"(none)": 1, "true": 2}
    assert rows["true"]["cost_usd"] == pytest.approx(math.fsum(rec["cost_usd"] for rec in records[:2]))
    by_parent = {row["group"]: row["calls"] for row in report(records, by="tag:parent")}
    assert by_parent == {"(none)": 1, "f/b": 1, "run-1": 1}


def test_a_budget_on_the_handoff_tag_counts_a_plain_call_so_tagged(tmp_path):
    records = _log(tmp_path)
    [row] = budget_report(records, [Budget("handoffs", 1.0, "warn", tags={"delegated": "true"})])
    assert row["spent_usd"] == pytest.approx(math.fsum(rec["cost_usd"] for rec in records[:2]))
    assert row["spent_usd"] > records[0]["cost_usd"] > 0


# --- docs -------------------------------------------------------------------------------------------------------

LEAD = ("- v1.1077 a plain call's own hand-off tags (row TAG2, SCOUT iter 1050 probe; v1.11, v1.607, v1.691, v1.732 "
        "and v1.1074): ")
LEAD_8_3 = "- v1.1077 a tag's group is the value written (row TAG2, SCOUT iter 1050 probe; 7 v1.1077): "
CLAUSE = ("v1.1077, spec, docs and tests: `.call`, `.call_pair` and `.call_workflow` take a caller tag named "
          "`delegated`, `parent` or `depth` and write it as given, so `report --by tag:delegated` counts such a call "
          "with the hand-offs, as README now says; an entry point refuses only a tag name it writes itself (row TAG2)")
LINE = ("- v1.1077 (2026-12-22): spec, docs and tests (7, 8.3, row TAG2, SCOUT iter 1050 probe). `Executor.call`, "
        "`call_pair` and `call_workflow` keep taking a caller tag named `delegated`, `parent` or `depth` and write it "
        "as given, so `report --by tag:delegated` and a budget on that tag count such a call with the hand-offs, as "
        "README's `--by tag:delegated` sentence now says. An entry point refuses only a tag name it writes itself, "
        "and no check, message or record changes.")
README_LEAD = ("- `model-routing report --log calls.jsonl --by tag:delegated` splits the spend between hand-offs "
               "(group `true`) and other calls (group `(none)`). ")
README_WORDS = ("A call made with `.call`, `.call_pair` or `.call_workflow` keeps a `delegated` tag you give it, so tag "
                "the calls of a sub-agent you run yourself `delegated: \"true\"` to count them with the hand-offs, and "
                "give a tag meant for anything else another name")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def test_without_v1_1077_puts_v1_1076s_readme_back():
    import hashlib
    from test_readme_trim import ADDED_V1_1077, README_SHA256_V1_1076, SENTENCE_V1_1077, without_v1_1077
    text = README.read_text(encoding="utf-8")
    assert SENTENCE_V1_1077 == ". " + README_WORDS and text.count(SENTENCE_V1_1077 + "\n") == 1
    back = without_v1_1077(text)
    assert len(text.encode("utf-8")) - len(back.encode("utf-8")) == ADDED_V1_1077 == 252
    assert hashlib.sha256(back.encode("utf-8")).hexdigest() == README_SHA256_V1_1076
    assert without_v1_1077(back) == back


def test_readme_says_a_plain_calls_delegated_tag_is_counted_as_written():
    lines = README.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith(README_LEAD)]
    assert lines[at].endswith(". " + README_WORDS)
    assert lines[at - 1].startswith("- An inline decision raises `ValueError`, because the parent does that work ")
    assert README.read_text(encoding="utf-8").count(README_WORDS) == 1 and _no_dash(lines[at])


def test_design_7_states_v1_1077_after_v1_1076s_block_and_before_v1_1109s_bullet():
    # named test_design_7_states_v1_1077_after_v1_1076s_block_and_before_v1_691s_bullet until v1.1085 (row EXEC1),
    # whose bullet follows v1.1077's block, v1.691's next after it, and
    # test_design_7_states_v1_1077_after_v1_1076s_block_and_before_v1_1085s_bullet until v1.1109 (row BUD2),
    # whose block follows v1.1077's, v1.1085's next after it
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert lines[at - 1].startswith("  - Tests (tests/test_call_messages_v1_1076.py): ")
    assert lines[at + 6].startswith("- v1.1109 a call's tags in a task name's form (row BUD2, ")  # from v1.1109 (row BUD2)
    assert lines[at + 17].startswith("- v1.1085 an executor's first six arguments checked when it is built (row EXEC1, ")  # from v1.1085, moved by v1.1109
    assert lines[at + 23].startswith("- v1.1086 an executor with no provider refuses the calls that need one (row EXEC1a, ")  # from v1.1086
    assert lines[at + 28].startswith("- v1.1088 a record's `ts` and `call_id` checked where the executor reads them (row EXEC2, ")  # from v1.1088
    assert lines[at + 33].startswith("- v1.1089 each `clock` value checked where the executor reads it (row EXEC3, ")  # from v1.1089
    assert lines[at + 78].startswith("- v1.691 the depth in a hand-off's tags (row DEL3, 13.1 and 13.6 v1.691): ")  # from v1.1191 (row IDX2), whose five lines follow v1.1190's five, which follow v1.1186's six, v1.1185's six, v1.1120's eight, v1.1113's four and v1.1103's five
    block = lines[at:at + 6]
    assert [x.split(":")[0] for x in block[1:]] == [
        "  - The rule, as each entry point already keeps it", "  - Why taken, not refused",
        "  - What the caller owns", "  - Unchanged", "  - Tests (tests/test_plain_call_handoff_tags_v1_1077.py)"]
    text = "\n".join(block)
    for words in ("an entry point refuses a caller tag only of a name it writes into that call's records itself",
                  "`.call` its `shadow` when the task shadows (v1.607)", "a breaking change to three public methods",
                  "README's `report --by tag:delegated` sentence says so", "no check, message or record changes"):
        assert text.count(words) == 1, words
    assert _no_dash(text) and all(len(x.encode("utf-8")) <= 6000 for x in block)
    seven = "\n".join(lines).split("\n## 7. ", 1)[1].split("\n## 8. ", 1)[0]
    assert LEAD in seven


def test_design_8_3_states_v1_1077s_bullet_after_v1_1075s_block_and_before_v1_1140s():
    # named test_design_8_3_ends_with_v1_1077s_bullet_after_v1_1075s_block until v1.1140 (row REPBY1), whose block
    # follows it
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD_8_3)]
    assert lines[at - 1].startswith("  - Tests (tests/test_report_tags_v1_1075.py): ")
    assert lines[at + 1].startswith("- v1.1140 `report`'s `by` refused when it is no `str` (row REPBY1, ")  # from v1.1140 (row REPBY1)
    assert lines[at].endswith(" Tests: tests/test_plain_call_handoff_tags_v1_1077.py.")
    assert "whichever entry point wrote it" in lines[at] and _no_dash(lines[at])
    section = "\n".join(lines).split("\n### 8.3 ", 1)[1].split("\n## 9. ", 1)[0]
    assert LEAD_8_3 in section


def test_the_changelog_holds_v1_1077_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1077_and_the_status_line_leads_with_it until v1.1078 (row TAG1c),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1077_and_its_clause_comes_second_in_the_status_line until v1.1081 (row MSG1c),
    # whose clause made v1.1077's the line's last, and
    # test_the_changelog_holds_v1_1077_and_its_clause_ends_the_status_line until v1.1082 (row ROUTER1),
    # whose clause pushed v1.1077's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-124] == LINE
    assert changelog[-125].startswith("- v1.1076 (2026-12-22): ")
    assert changelog[-123].startswith("- v1.1078 (2026-12-22): ")  # from v1.1078 (row TAG1c)
    assert sum(x.startswith("- v1.1077 ") for x in changelog) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1077, " not in status and "(row TAG2)" not in status  # from v1.1082 (row ROUTER1)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1072, " not in status and "(row CAL3a)" not in status  # v1.1077's clause pushed v1.1072's off
    assert "; v1.1073, " not in status and "(row COUNT1)" not in status  # from v1.1078 (row TAG1c)
    assert "; v1.1076, " not in status and "(row MSG1)" not in status  # from v1.1081 (row MSG1c)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
