"""DESIGN 8.3 v1.1075 restated at v1.1078 (row TAG1c, review iter-1053 should-fix 1, nits 1, 2 and 4): `report` by
`tag:<key>` refuses a `tags` of `[]`, `""`, `0` or `false`, while `budget_report` and every other `by` still read
such a record as at v1.1074, `budget_report` as no tag; through v1.1074 any other `tags` that is no mapping (a
non-empty array or string, a number other than zero, or `true`) ended `report` by a tag with an `AttributeError`; the
`or {}` that read the empty values as no tag is `_grouper`'s, there since v1.0. No function, message or output
changes: these tests pin the words and the behaviour they state.
"""

from pathlib import Path

import pytest

from model_routing import Budget, budget_report, report
from model_routing.monitor import NO_TAG, _grouper

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
EMPTY = [[], "", 0, False]   # the four `tags` the restated items name
OTHER = [["team"], "team", 7, 1.5, True, ["x"], "xyz"]   # no mapping and not empty, zero or false
ALL_BY = ["model", "task", "flavor", "family", "pricing_basis", "basis", "pinned_by", "policy"]


def rec(call_id, tags=..., **extra):
    """An attempt record of one call, final and ok, as the executor writes one (8.1), its `tags` given or absent."""
    out = {"ts": "2026-12-22T00:00:00Z", "call_id": call_id, "task": "t", "flavor": "cost_effective",
           "model": "f/a", "attempt": 0, "outcome": "ok", "final": True, "latency_ms": 1.0, "input_tokens": 1,
           "output_tokens": 1, "cost_usd": 0.001}
    if tags is not ...:
        out["tags"] = tags
    out.update(extra)
    return out


def spent(records, budget):
    [row] = budget_report(records, [budget])
    return row["spent_usd"]


NO_TAGS = Budget(name="all", limit_usd=1.0, mode="warn")
TEAM_A = Budget(name="a", limit_usd=1.0, mode="warn", tags={"team": "a"})
OTHER_TASK = Budget(name="o", limit_usd=1.0, mode="warn", task="u", tags={"team": "a"})


# --- what the restated items state ------------------------------------------------------------------------------

@pytest.mark.parametrize("tags", EMPTY, ids=repr)
def test_an_empty_tags_is_refused_by_a_tag_report_and_no_tag_to_budget_report(tags):
    records = [rec("c0", {"team": "a"}), rec("c1", tags)]
    with pytest.raises(ValueError, match=r"^record 1 \(call_id 'c1'\): tags must be None or a mapping, got "):
        report(records, by="tag:team")
    assert spent(records, NO_TAGS) == 0.002    # counted toward a budget with no `tags`
    assert spent(records, TEAM_A) == 0.001     # and not toward one with `tags`, as a record with no tag
    assert spent([rec("c0", {"team": "a"}), rec("c1")], TEAM_A) == 0.001


@pytest.mark.parametrize("tags", [["team"], "team", 7, 1.5, True], ids=repr)
def test_budget_report_raises_a_bare_type_error_where_a_budget_with_tags_reads_such_a_tags(tags):
    records = [rec("c0", {"team": "a"}), rec("c1", tags)]
    with pytest.raises(TypeError) as caught:
        budget_report(records, [TEAM_A])
    assert type(caught.value) is TypeError and "record" not in str(caught.value)
    assert spent(records, NO_TAGS) == 0.002    # a budget with no `tags` reads none
    assert spent(records, OTHER_TASK) == 0.0   # nor one whose `task` is not the record's


@pytest.mark.parametrize("tags", [["x"], "xyz"], ids=repr)
def test_an_array_or_string_without_the_budget_s_key_is_left_out_with_no_error(tags):
    assert spent([rec("c0", {"team": "a"}), rec("c1", tags)], TEAM_A) == 0.001


@pytest.mark.parametrize("tags", EMPTY + OTHER + [{"team": 7}], ids=repr)
@pytest.mark.parametrize("by", ALL_BY)
def test_every_other_by_groups_a_record_whatever_its_tags_hold(by, tags):
    rows = report([rec("c0", {"team": "a"}), rec("c1", tags)], by=by)
    assert sum(row["calls"] for row in rows) == 2


@pytest.mark.parametrize("tags", OTHER, ids=repr)
def test_the_grouper_alone_still_raises_the_attribute_error_v1_1074_s_report_gave(tags):
    # `report` checks each record before `_grouper` reads it (v1.1075), so this is the error a tag report ended
    # with through v1.1074 for each such `tags`; the empty values are its `or {}`'s no tag
    with pytest.raises(AttributeError, match=r"object has no attribute 'get'$"):
        _grouper("tag:team")(rec("c1", tags))


@pytest.mark.parametrize("tags", EMPTY, ids=repr)
def test_the_grouper_s_or_reads_the_empty_values_as_no_tag(tags):
    assert _grouper("tag:team")(rec("c1", tags)) == NO_TAG


# --- docs -------------------------------------------------------------------------------------------------------

LEAD = "- v1.1075 `report` by a tag refuses a tag it cannot group (row TAG1, part TAG1b, SCOUT iter 1050 probe; "
EMPTY_ITEM = (
    "  - Empty values: a `tags` of `[]`, `\"\"`, `0` or `false`, which through v1.1074 `_grouper`'s `or {}`, there "
    "since v1.0, read as no tag, is refused as any `tags` that is no mapping is, since 8.1 types `tags` as an "
    "object, an empty one included, and the executor writes no other type; so `[]` is no longer read as no tag "
    "by `tag:<key>`, while `budget_report` and every other `by` read such a record as at v1.1074 (Not in this "
    "version below) (restated at v1.1078, row TAG1c, review iter-1053 should-fix 1 and nit 2, where it said "
    "v1.1074's `or {}` and named neither of those readers).")
CHANGED_WORDS = (
    "or, for a `tags` that is no mapping and not `[]`, `\"\"`, `0` or `false` (a non-empty array or string, a number "
    "other than zero, or `true`), an `AttributeError` traceback and exit 1 at the CLI, now raises the `ValueError` "
    "above, exit 2;")
CHANGED_END = (", and each is now refused (restated at v1.1078, row TAG1c, review iter-1053 nit 1, where it said a "
               "`tags` array or string gave the `AttributeError`).")
NOT_ITEM = (
    "  - Not in this version: `budget_report`'s read of `tags` (v1.598, its own `or {}`), which still reads a "
    "`tags` of `[]`, `\"\"`, `0` or `false` as no tag, so a record `report` by `tag:<key>` refuses counts toward "
    "a budget with no `tags` and not toward one with `tags`, and which raises a bare `TypeError` when a budget "
    "with `tags`, and with no `task` or the record's, reads a `tags` number other than zero, `true`, or an array "
    "or string that holds the budget's tag key, as through v1.1074; every `by` other than `tag:<key>`, which "
    "reads no `tags`, so it groups a record whatever its `tags` hold, as at v1.1074; a record that is no "
    "mapping (row REC16) (restated at v1.1078, row TAG1c, review iter-1053 should-fix 1, where it named only "
    "`budget_report`'s `TypeError`, and that on an array or string).")
TESTS_END = (
    "; from v1.1078 (row TAG1c, review iter-1053 nit 4) a `tags` that is a `types.MappingProxyType`, a mapping and "
    "no `dict`, grouped by its tag or under `(none)` and refused for a tag that is no `str`, and "
    "tests/test_report_tags_restated_v1_1078.py: the three restated sub-bullets, `budget_report` and the other `by` "
    "values on each `tags` they name, and the CHANGELOG and Status lines.")
CLAUSE = ("v1.1078, docs and tests: DESIGN 8.3 v1.1075 says `budget_report` and every `by` other than `tag:<key>` "
          "still read a `tags` of `[]`, `\"\"`, `0` or `false` as no tag, which `report` by `tag:<key>` refuses, and "
          "names what raised through v1.1074 and whose `or {}` read those values (row TAG1c)")
LINE = ("- v1.1078 (2026-12-22): docs and tests (8.3, row TAG1c, review iter-1053 should-fix 1, nits 1, 2 and 4). "
        "DESIGN 8.3 v1.1075 says `budget_report` and every `by` other than `tag:<key>` still read a `tags` of `[]`, "
        "`\"\"`, `0` or `false` as no tag, which `report` by `tag:<key>` refuses, that through v1.1074 any other `tags` "
        "that was no mapping gave an `AttributeError`, and that the `or {}` reading those values was `_grouper`'s "
        "from v1.0; a `types.MappingProxyType` tags is tested as a mapping. No function, message or output changes.")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _block():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    return lines[at:at + 11]


def test_v1_1075_s_empty_values_item_is_restated_in_place():
    block = _block()
    assert block[4] == EMPTY_ITEM and _no_dash(EMPTY_ITEM)
    assert "which v1.1074's `or {}` read as no tag" not in "\n".join(block)


def test_v1_1075_s_changed_item_is_restated_in_place():
    block = _block()
    changed = block[5]
    assert changed.startswith("  - Changed: a log holding such a record, which through v1.1074 ended `report` ")
    assert changed.count(CHANGED_WORDS) == 1 and changed.endswith(CHANGED_END) and _no_dash(changed)
    assert "or, for a `tags` array or string, an `AttributeError`" not in changed


def test_v1_1075_s_not_in_this_version_item_is_restated_in_place():
    block = _block()
    assert block[6].startswith("  - Unchanged: ") and block[7] == NOT_ITEM and _no_dash(NOT_ITEM)


def test_v1_1075_s_tests_item_names_the_mapping_case_and_this_file():
    block = _block()
    assert block[10].startswith("  - Tests (tests/test_report_tags_v1_1075.py): ")
    assert block[10].endswith("; and this block, the CHANGELOG line and the Status line" + TESTS_END)
    assert all(len(x.encode("utf-8")) <= 6000 for x in block)


def test_the_changelog_holds_v1_1078_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1078_and_the_status_line_leads_with_it until v1.1079 (row MSG1a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1078_and_its_clause_comes_second_in_the_status_line until v1.1082 (row ROUTER1),
    # whose clause made v1.1078's the line's last, and
    # test_the_changelog_holds_v1_1078_and_its_clause_ends_the_status_line until v1.1083 (row ROUTER1a),
    # whose clause pushed v1.1078's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-123] == LINE
    assert changelog[-124].startswith("- v1.1077 (2026-12-22): ")
    assert changelog[-122].startswith("- v1.1079 (2026-12-22): ")  # from v1.1079 (row MSG1a)
    assert sum(x.startswith("- v1.1078 ") for x in changelog) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1078, " not in status and "(row TAG1c)" not in status  # from v1.1083 (row ROUTER1a)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1073, " not in status and "(row COUNT1)" not in status  # v1.1078's clause pushed v1.1073's off
    assert "; v1.1074, " not in status and "(row TAG1a)" not in status  # from v1.1079 (row MSG1a)
    assert "; v1.1077, " not in status and "(row TAG2)" not in status  # from v1.1082 (row ROUTER1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
