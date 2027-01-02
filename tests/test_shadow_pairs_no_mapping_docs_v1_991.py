"""DESIGN 8.3 v1.991 (row DOC109, review iter-938 should-fix 2 and 3): docs and tests.

At v1.990 the last words of 8.3 v1.988's Rule said that in `shadow_pairs` a record that is no mapping is read as at
v1.987, true of a list of such records alone, but not of one that also holds a mapping v1.598's filter keeps without
`outcome`: the check runs over the records before the filter, so `shadow_pairs([5, {}])` and `shadow_pairs([{}, 5])`
refuse the `{}` where v1.987's filter raised a `TypeError` for 5. And v1.988's Tests bullet left out the pins row
REC14b added to tests/test_reader_attempt_outcome_v1_988.py. From v1.991 both are restated in place; no function,
message or output changes.

From v1.992 (row DOC110) v1.992's CHANGELOG line follows v1.991's and its Status clause leads, so the Status test
says v1.991's clause comes second, and v1.992's 8.3 item follows v1.991's, so the spec test reads v1.991's item up
to the next.
"""

import hashlib
from pathlib import Path

import pytest

from model_routing import shadow_pairs
from test_report_attempt_outcome_v1_987 import message
from test_report_record_values import BUDGET

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
V1_988_TESTS = ROOT / "tests" / "test_reader_attempt_outcome_v1_988.py"
NO_DASH = ("\u2013", "\u2014")

OLD_RULE_END = "; in `shadow_pairs` a record that is no mapping is read as at v1.987 (row REC16)."
NEW_RULE_END = (
    "; in `shadow_pairs` the check passes a record that is no mapping by, and v1.598's filter and the pairing meet it "
    "as at v1.987 (row REC16), so a mapping the filter keeps that lacks `outcome` is refused first wherever it stands "
    "in `records`: `shadow_pairs([5])` still raises the filter's `TypeError` and `shadow_pairs([\"x\"])` an "
    "`AttributeError`, while `shadow_pairs([5, {}])` and `shadow_pairs([{}, 5])` refuse `{}`, as record 1 and record "
    "0, where v1.987's filter raised the `TypeError` for 5 in both (restated at v1.991, row DOC109, where this "
    "sentence said such a record is read as at v1.987).")
TESTS_SENTENCE = (
    " The file also pins, from row REC14b: `audited_results`' `since must be before until`, its last argument check, "
    "ahead of the refusal; `shadow_pairs` on a record that is no mapping, alone (`[5]` and `[\"x\"]`, as at v1.987) "
    "and beside a mapping without `outcome` (`[5, {}]` and `[{}, 5]`, refused for the mapping), each with "
    "`checked=True`, audits and neither; the five command lines above on a second log's line, `--log` the demo's "
    "calls.jsonl then a file whose line 2 is `{}`, the `error:` line naming that file at line 2 and the record by its "
    "place among both logs' records, and no `--out` or `--results` file where the command names one; and `_at_line`'s "
    "v1.988 sentence and, in each of `_window_stats`, `_cmd_drift` and `_cmd_pairs`, v1.988's comment and its one "
    "`raise _at_line(exc, wheres) from None`. From v1.988 itself it pins `drift` refusing the record with `--stats` "
    "too (restated at v1.991, row DOC109, where this bullet left these out).")
# 8.3 v1.988's item as v1.990 committed it (5,234 bytes, its eight lines joined by newlines), hashed from DESIGN.md
# at v1.990 before the restatement, so every sentence the restatement leaves is pinned as it was
V1_990_ITEM_BYTES = 5_234
V1_990_ITEM_SHA256 = "1737184c67860e47bce432fce3fd37bbbce2bfbda98dc7b574ef1561e3470a50"
LABELS = [{"checked": True}, {"audits": {"c0": True}}, {}]
LABEL_IDS = ["checked", "audits", "neither"]


def _v1_988_item():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [head] = [i for i, x in enumerate(lines) if x.startswith("- v1.988 a record that is no attempt record, read by ")]
    stop = next(i for i in range(head + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines[head:stop]


def _sub(prefix):
    [line] = [x for x in _v1_988_item() if x.startswith(prefix)]
    return line


# --- the restated words ----------------------------------------------------------------------------------------------

def test_v1_988_s_rule_ends_with_the_restated_sentence():
    rule = _sub("  - Rule: from v1.988 ")
    assert rule.endswith(NEW_RULE_END) and rule.count(NEW_RULE_END) == 1
    assert OLD_RULE_END not in rule
    assert rule.isascii() and not any(d in rule for d in NO_DASH) and len(rule.encode("utf-8")) <= 6_000


def test_v1_988_s_tests_bullet_ends_with_the_new_sentence():
    tests = _sub("  - Tests (tests/test_reader_attempt_outcome_v1_988.py): ")
    assert tests.endswith(TESTS_SENTENCE) and tests.count(TESTS_SENTENCE) == 1
    assert tests[:-len(TESTS_SENTENCE)].endswith(", `--audits` still read after `--log`.")
    assert tests.isascii() and not any(d in tests for d in NO_DASH) and len(tests.encode("utf-8")) <= 6_000


def test_every_other_sentence_of_the_item_is_as_at_v1_990():
    item = "\n".join(_v1_988_item())
    assert item.count(NEW_RULE_END) == 1 and item.count(TESTS_SENTENCE) == 1
    before = item.replace(NEW_RULE_END, OLD_RULE_END, 1).replace(TESTS_SENTENCE, "", 1)
    assert len(before.encode("utf-8")) == V1_990_ITEM_BYTES
    assert hashlib.sha256(before.encode("utf-8")).hexdigest() == V1_990_ITEM_SHA256


# --- the Rule's four calls -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("labels", LABELS, ids=LABEL_IDS)
def test_a_record_that_is_no_mapping_alone_reads_as_the_rule_says(labels):
    assert "`shadow_pairs([5])` still raises the filter's `TypeError`" in NEW_RULE_END
    with pytest.raises(TypeError, match="^argument of type 'int' is not "):   # 3.14: `... not a container or iterable`
        shadow_pairs([5], **labels)
    assert "`shadow_pairs([\"x\"])` an `AttributeError`" in NEW_RULE_END
    with pytest.raises(AttributeError, match="^'str' object has no attribute 'get'$"):
        shadow_pairs(["x"], **labels)


@pytest.mark.parametrize("labels", LABELS, ids=LABEL_IDS)
def test_a_kept_mapping_without_outcome_is_refused_first_wherever_it_stands(labels):
    assert ("`shadow_pairs([5, {}])` and `shadow_pairs([{}, 5])` refuse `{}`, as record 1 and record 0"
            in NEW_RULE_END)
    for records, place in (([5, {}], 1), ([{}, 5], 0)):
        with pytest.raises(ValueError) as raised:
            shadow_pairs(records, **labels)
        assert str(raised.value) == message(place, None) == (
            f"record {place} (call_id None): outcome is missing, so it is no attempt record")


@pytest.mark.parametrize("labels", LABELS, ids=LABEL_IDS)
def test_only_a_mapping_the_filter_keeps_is_refused_first(labels):
    # review iter-942 nit 1: the CHANGELOG line and the Status clause say `a mapping its filter keeps`, as the Rule
    # does; a budget record without outcome is set apart by v1.598's filter, so the check passes it by and the filter
    # meets 5 as at v1.987, while a str before a kept {} leaves {} to be refused at place 1
    assert "a mapping its filter keeps without `outcome` is refused first" in LINE
    assert "a mapping its filter keeps without `outcome` is refused first" in CLAUSE
    assert "outcome" not in BUDGET
    with pytest.raises(TypeError, match="^argument of type 'int' is not "):
        shadow_pairs([5, BUDGET], **labels)
    with pytest.raises(ValueError) as raised:
        shadow_pairs(["x", {}], **labels)
    assert str(raised.value) == message(1, None)


# --- the Tests bullet's sentence names what the v1.988 file pins -----------------------------------------------------

PINS = [
    ("`audited_results`' `since must be before until`, its last argument check, ahead of the refusal",
     ["audited_results([{}], {}, since=WIDE[\"since\"], until=WIDE[\"since\"])",
      "f\"since must be before until, got since="]),
    ("alone (`[5]` and `[\"x\"]`, as at v1.987)",
     ["def test_shadow_pairs_reads_a_record_that_is_no_mapping_alone_as_at_v1_987(labels):",
      "shadow_pairs([5], **labels)", "shadow_pairs([\"x\"], **labels)"]),
    ("beside a mapping without `outcome` (`[5, {}]` and `[{}, 5]`, refused for the mapping)",
     ["def test_shadow_pairs_refuses_a_mapping_without_outcome_beside_a_record_that_is_no_mapping(labels):",
      "for records, place in (([5, {}], 1), ([{}, 5], 0)):"]),
    ("each with `checked=True`, audits and neither",
     ["@pytest.mark.parametrize(\"labels\", [{\"checked\": True}, {\"audits\": {\"c0\": True}}, {}],\n"
      "                         ids=[\"checked\", \"audits\", \"neither\"])\n"
      "def test_shadow_pairs_reads_a_record_that_is_no_mapping_alone_as_at_v1_987(labels):",
      "@pytest.mark.parametrize(\"labels\", [{\"checked\": True}, {\"audits\": {\"c0\": True}}, {}],\n"
      "                         ids=[\"checked\", \"audits\", \"neither\"])\n"
      "def test_shadow_pairs_refuses_a_mapping_without_outcome_beside_a_record_that_is_no_mapping(labels):"]),
    ("the five command lines above on a second log's line",
     ["@pytest.mark.parametrize(\"command\", list(COMMANDS))\ndef test_a_second_log_s_line_is_named(demo, tmp_path, "
      "command):", "argv[at:at] = [\"--log\", str(bad)]"]),
    ("the `error:` line naming that file at line 2 and the record by its place among both logs' records",
     ["f\"error: {bad}:2: {message(count + 1, None)}\\n\""]),
    ("no `--out` or `--results` file where the command names one",
     ["    if named:   # pairs writes neither --out nor --results (10 v1.615)\n"]),
    ("`_at_line`'s v1.988 sentence", ["doc = \" \".join(cli._at_line.__doc__.split())"]),
    ("in each of `_window_stats`, `_cmd_drift` and `_cmd_pairs`, v1.988's comment and its one "
     "`raise _at_line(exc, wheres) from None`",
     ["for function in (cli._window_stats, cli._cmd_drift, cli._cmd_pairs):",
      "source.count(\"# DESIGN 8.3 v1.988: 10 v1.939's file and line of a refused record\") == 1",
      "source.count(\"raise _at_line(exc, wheres) from None\") == 1"]),
    ("`drift` refusing the record with `--stats` too",
     ["def test_drift_refuses_it_with_stats_too(demo, tmp_path):", "\"--stats\","]),
]


@pytest.mark.parametrize("words, snippets", PINS, ids=[str(i) for i in range(len(PINS))])
def test_each_pin_the_sentence_names_is_in_the_v1_988_file(words, snippets):
    assert TESTS_SENTENCE.count(words) == 1, words
    source = V1_988_TESTS.read_text(encoding="utf-8")
    for snippet in snippets:
        assert snippet in source, snippet
    if words.startswith("no `--out`"):   # the scoped assert in both CLI tests, the first log's and the second's
        assert source.count(snippets[0]) == 2


# --- the spec, CHANGELOG and Status lines ----------------------------------------------------------------------------

def section(start, stop):
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index(start):text.index(stop)]


def test_design_8_3_holds_v1_991_after_v1_989():
    # named test_design_8_3_ends_with_v1_991_after_v1_989 until v1.992 (row DOC110), whose item follows it
    lines = section("### 8.3 ", "## 9. ").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.991 docs and tests (row DOC109, review iter-938 should-fix 2 and 3; 8.3 v1.988): ")]
    assert len(head) == 1
    head = head[0]
    stop = next(i for i in range(head + 1, len(lines)) if not lines[i].startswith("  - "))
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:stop]]
    assert subs == ["Restated in place", "Unchanged", "Tests (tests/test_shadow_pairs_no_mapping_docs_v1_991.py)"]
    assert lines[head + 1 + len(subs)].startswith("- v1.992 ")  # from v1.992 (row DOC110), whose item follows it
    assert lines[head - 1].startswith("  - Tests (tests/test_record_place_docs_v1_989.py): ")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    for word in ("at v1.990 the last words of 8.3 v1.988's Rule said that in `shadow_pairs` a record that is no "
                 "mapping is read as at v1.987 (row REC16)",
                 "since the check runs over `records` before the filter",
                 "`shadow_pairs([5, {}])` and `shadow_pairs([{}, 5])` refuse `{}`, as record 1 and record 0, where "
                 "v1.987's filter raised a `TypeError` for 5 in both",
                 "v1.988's Tests bullet left out the pins row REC14b added to its file",
                 "each marked restated at v1.991, row DOC109", "Every other sentence of v1.988's item is as at v1.990",
                 "`_check_attempt`'s docstring, whose `A record that is no mapping is left to the caller`",
                 "`model_routing.__all__` is unchanged"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


def test_the_unchanged_docstring_is_the_one_the_item_quotes():
    from model_routing import monitor
    doc = " ".join(monitor._check_attempt.__doc__.split())
    assert doc.endswith("A record that is no mapping is left to the caller (row REC16).")


LINE = (
    "- v1.991 (2026-12-16): docs and tests (8.3, row DOC109, review iter-938 should-fix 2 and 3). DESIGN 8.3 v1.988's "
    "Rule says `shadow_pairs` passes a record that is no mapping by and reads it as at v1.987, so a mapping its filter "
    "keeps without `outcome` is refused first wherever it stands, `[5, {}]` and `[{}, 5]` refusing the `{}` where "
    "v1.987 raised a `TypeError` for 5, and its Tests bullet names the pins row REC14b added. No function or output "
    "changes, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.991, docs and tests: DESIGN 8.3 v1.988 says `shadow_pairs` passes a record that is no mapping by, so a mapping "
    "its filter keeps without `outcome` is refused first wherever it stands, and names the pins row REC14b added to "
    "its tests (row DOC109)")


def test_the_changelog_holds_v1_991_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_991_and_the_status_line_leads_with_it until v1.992 (row DOC110),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_991_and_its_clause_comes_second_in_the_status_line until v1.995 (row CAL3b),
    # whose clause pushed v1.990's off, so v1.991's was the line's last, and
    # test_the_changelog_holds_v1_991_and_its_clause_ends_the_status_line until v1.996 (row CAL4), whose clause
    # pushed v1.991's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-212] == LINE
    assert changelog[-213].startswith("- v1.990 (2026-12-16): ")
    assert sum(x.startswith("- v1.991 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert "; v1.991, " not in status and "(row DOC109)" not in status and CLAUSE not in status  # from v1.996
    assert "; v1.986, " not in status and "(row TASK2)" not in status  # v1.991's clause pushed v1.986's off
    assert "; v1.987, " not in status and "(row REC14)" not in status  # from v1.992 (row DOC110)
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")  # from v1.992
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
