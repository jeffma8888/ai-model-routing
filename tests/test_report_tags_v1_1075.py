"""DESIGN 8.3 v1.1075 (row TAG1, part TAG1b, SCOUT iter 1050 probe): under `by` `tag:<key>`, `report` refuses each
record it groups whose `tags` is not None and no mapping, or holds `<key>` with a value that is no `str`, at its place
among the records given, before any row is built, so `model-routing report --by tag:K` names the log's file and line.

Through v1.1074 a record holding `"team": 7` beside one holding `"team": "7"` ended `report` with `TypeError: '<' not
supported between instances of 'int' and 'str'`, an array or object value with `unhashable type`, and any other
`tags` that is no mapping (a non-empty array or string, a number other than zero, or `true`) with an `AttributeError`
traceback (exit 1 at the CLI), none naming a record; a `tags` of `[]`, `""`, `0` or `false` read as no tag (from
v1.1078, row TAG1c, review iter-1053 nit 1, where this said a `tags` array or string gave the `AttributeError`).
README's package line says `about 15,000 lines` from v1.1075 (5.2 v1.850).
"""

import hashlib
import json
import types
from pathlib import Path

import pytest

from model_routing import report
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
BAD_VALUES = [7, 7.5, True, False, None, ["7"], {"a": "b"}]   # each under "team", where a tag is a str
BAD_TAGS = [["team"], "team", [], "", 0, False, 7, ["team", "7"]]   # each a `tags` that is not None and no mapping


def rec(call_id, tags=..., **extra):
    """An attempt record of one call, final and ok, as the executor writes one (8.1), its `tags` given or absent."""
    out = {"ts": "2026-12-22T00:00:00Z", "call_id": call_id, "task": "t", "flavor": "cost_effective",
           "model": "f/a", "attempt": 0, "outcome": "ok", "final": True, "latency_ms": 1.0, "input_tokens": 1,
           "output_tokens": 1, "cost_usd": 0.001}
    if tags is not ...:
        out["tags"] = tags
    out.update(extra)
    return out


def value_message(place, call_id, value):
    return f"record {place} (call_id {call_id!r}): tag 'team' must be a str, got {value!r}"


def tags_message(place, call_id, tags):
    return f"record {place} (call_id {call_id!r}): tags must be None or a mapping, got {tags!r}"


def refused(records, **kwargs):
    with pytest.raises(ValueError) as caught:
        report(records, by="tag:team", **kwargs)
    return str(caught.value)


# --- the rule ---------------------------------------------------------------------------------------------------

# from v1.1078 (row TAG1c, review iter-1053 nit 4) each value also in a mapping that is no dict, so the check reads
# `tags` as a Mapping, not a dict
@pytest.mark.parametrize("mapping", [dict, types.MappingProxyType])
@pytest.mark.parametrize("value", BAD_VALUES)
def test_a_tag_value_that_is_no_str_is_refused_at_its_place(value, mapping):
    records = [rec("c0", {"team": "7"}), rec("c1", mapping({"team": value})), rec("c2", {"team": "8"})]
    assert refused(records) == value_message(1, "c1", value)


@pytest.mark.parametrize("tags", BAD_TAGS)
def test_a_tags_that_is_no_mapping_is_refused_at_its_place(tags):
    records = [rec("c0", {"team": "7"}), rec("c1", tags), rec("c2", {"team": "8"})]
    assert refused(records) == tags_message(1, "c1", tags)


def test_the_scouts_log_is_refused_naming_the_record_where_v1_1074_raised_a_sort_error():
    assert refused([rec("c0", {"team": "7"}), rec("c1", {"team": 7})]) == value_message(1, "c1", 7)


@pytest.mark.parametrize("value", [7, True, None])
def test_a_bad_value_alone_is_refused_where_v1_1074_gave_it_a_row(value):
    assert refused([rec("c0", {"team": value})]) == value_message(0, "c0", value)


def test_the_first_failing_record_in_order_is_named():
    records = [rec("c0", {"team": "7"}), rec("c1", ["team"]), rec("c2", {"team": 7})]
    assert refused(records) == tags_message(1, "c1", ["team"])
    records = [rec("c0", {"team": "7"}), rec("c1", {"team": 7}), rec("c2", ["team"])]
    assert refused(records) == value_message(1, "c1", 7)


def test_a_bad_count_before_a_bad_tag_is_named_first_and_after_it_second():
    first = [rec("c0", {"team": "7"}, cost_usd=-1.0), rec("c1", {"team": 7})]
    assert refused(first) == "record 0 (call_id 'c0'): cost_usd must be a finite number >= 0, got -1.0"
    second = [rec("c0", {"team": 7}), rec("c1", {"team": "7"}, cost_usd=-1.0)]
    assert refused(second) == value_message(0, "c0", 7)
    both = [rec("c0", {"team": 7}, cost_usd=-1.0)]   # v1.934's check of a record comes before this one's
    assert refused(both) == "record 0 (call_id 'c0'): cost_usd must be a finite number >= 0, got -1.0"


def test_a_shadow_record_is_checked_with_and_without_shadow():
    records = [rec("c0", {"team": "7"}), rec("c0", {"team": 7}, shadow=True, final=False)]
    assert refused(records) == value_message(1, "c0", 7)
    assert refused(records, shadow=True) == value_message(1, "c0", 7)


def test_throttle_and_deadline_records_are_checked_when_their_flag_keeps_them():
    throttle = {"ts": "2026-12-22T00:00:00Z", "call_id": "c1", "task": "t", "throttle_event": "refused",
                "tags": {"team": 7}}
    deadline = {"ts": "2026-12-22T00:00:00Z", "call_id": "c2", "task": "t", "deadline_event": "cut",
                "tags": ["team"]}
    records = [rec("c0", {"team": "7"}), throttle, deadline]
    assert refused(records, rate_limited=True) == value_message(1, "c1", 7)
    assert refused(records, deadline_cut=True) == tags_message(2, "c2", ["team"])
    # with its flag off a throttle or deadline record is dropped, so it is not read
    assert [row["group"] for row in report(records, by="tag:team")] == ["7"]


def test_records_report_drops_are_not_read():
    budget = {"ts": "2026-12-22T00:00:00Z", "budget_event": "warn", "budget": "b", "tags": {"team": 7}}
    mode = {"ts": "2026-12-22T00:00:00Z", "call_id": "m", "task": "t", "advised_mode": "inline", "tags": ["x"]}
    anomaly = {"ts": "2026-12-22T00:00:00Z", "anomaly": "cache_miss", "task": "t", "model": "f/a", "tags": 7}
    rows = report([rec("c0", {"team": "7"}), budget, mode, anomaly], by="tag:team")
    assert [(row["group"], row["calls"]) for row in rows] == [("7", 1)]


# --- what stays -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tags", [..., None, {}, {"env": "prod"}, {"env": 7}, {7: "x"},
                                  types.MappingProxyType({"env": "prod"})])  # the last from v1.1078 (row TAG1c)
def test_a_record_without_the_tag_groups_under_none_as_at_v1_1074(tags):
    rows = report([rec("c0", {"team": "7"}), rec("c1", tags)], by="tag:team")
    assert sorted((row["group"], row["calls"]) for row in rows) == [("(none)", 1), ("7", 1)]


@pytest.mark.parametrize("by", ["model", "task", "flavor", "family", "basis"])
def test_other_by_values_read_no_tags(by):
    records = [rec("c0", {"team": 7}), rec("c1", ["team"]), rec("c2", "team")]
    assert sum(row["calls"] for row in report(records, by=by)) == 3


def test_a_tag_report_reads_its_own_key_alone():
    records = [rec("c0", {"team": 7, "env": "prod"}), rec("c1", {"team": ["7"], "env": "dev"})]
    rows = report(records, by="tag:env")
    assert sorted((row["group"], row["calls"]) for row in rows) == [("dev", 1), ("prod", 1)]


# from v1.1078 (row TAG1c, review iter-1056 nit 2) also with each `tags` a mapping that is no dict, grouped by its tag
@pytest.mark.parametrize("mapping", [dict, types.MappingProxyType])
def test_good_tags_give_v1_1074_rows(mapping):
    records = [rec("c0", mapping({"team": "7"})), rec("c1", mapping({"team": "8", "env": 7})),
               rec("c2", mapping({"team": "7"}))]
    rows = report(records, by="tag:team")
    assert [(row["group"], row["calls"], row["cost_usd"]) for row in rows] == [("7", 2, 0.002), ("8", 1, 0.001)]


# --- the CLI ----------------------------------------------------------------------------------------------------

def write_log(path, records):
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return path


@pytest.mark.parametrize("bad, message", [({"team": v}, value_message(1, "c1", v)) for v in BAD_VALUES]
                         + [(t, tags_message(1, "c1", t)) for t in BAD_TAGS])
def test_the_cli_exits_2_with_one_error_line_naming_the_file_and_line(tmp_path, capsys, bad, message):
    log = write_log(tmp_path / "calls.jsonl", [rec("c0", {"team": "7"}), rec("c1", bad), rec("c2", {"team": "8"})])
    assert main(["report", "--log", str(log), "--by", "tag:team"]) == 2
    out, err = capsys.readouterr()
    assert out == "" and err == f"error: {log}:2: {message}\n"


def test_the_cli_names_the_second_log_s_line(tmp_path, capsys):
    one = write_log(tmp_path / "one.jsonl", [rec("c0", {"team": "7"}), rec("c1", {"team": "8"})])
    two = write_log(tmp_path / "two.jsonl", [rec("c2", {"team": "7"}), rec("c3", {"team": 7})])
    assert main(["report", "--log", str(one), "--log", str(two), "--by", "tag:team"]) == 2
    out, err = capsys.readouterr()
    assert out == "" and err == f"error: {two}:2: {value_message(3, 'c3', 7)}\n"


def test_the_cli_reports_a_good_log_as_at_v1_1074(tmp_path, capsys):
    log = write_log(tmp_path / "calls.jsonl", [rec("c0", {"team": "7"}), rec("c1"), rec("c2", None)])
    assert main(["report", "--log", str(log), "--by", "tag:team", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert sorted((row["group"], row["calls"]) for row in rows) == [("(none)", 2), ("7", 1)]


# --- README's package line (5.2 v1.850) -------------------------------------------------------------------------

def test_readme_s_package_line_said_about_15_000_lines_and_v1_1074_s_bytes_are_one_step_back():
    # named test_readme_s_package_line_says_about_15_000_lines_and_v1_1074_s_bytes_are_one_step_back until v1.1189
    # (row PROV1), whose code took it to 15,543 lines, so `about 16,000`, v1.1075's line one step back
    # (without_v1_1189); the code took model_routing/*.py to 14,518 lines, past the 14,500 that rounds to 14,000
    # (tests/test_health_readme.py)
    from test_readme_trim import (PACKAGE_LINE_V1_1000, PACKAGE_LINE_V1_1075, PACKAGE_LINE_V1_1189,
                                  README_SHA256_V1_1074, without_v1_1075, without_v1_1189)
    text = README.read_text(encoding="utf-8")
    assert text.split("\n")[4] + "\n" == PACKAGE_LINE_V1_1189 and PACKAGE_LINE_V1_1075 not in text  # from v1.1189
    text = without_v1_1189(text)  # from v1.1189 (row PROV1): v1.1188's bytes
    assert PACKAGE_LINE_V1_1075 == "- Python 3.10+, standard library only, about 15,000 lines you can read in an afternoon\n"
    assert text.split("\n")[4] + "\n" == PACKAGE_LINE_V1_1075 and PACKAGE_LINE_V1_1000 not in text
    back = without_v1_1075(text)
    assert back.split("\n")[4] + "\n" == PACKAGE_LINE_V1_1000 and PACKAGE_LINE_V1_1075 not in back
    assert hashlib.sha256(back.encode("utf-8")).hexdigest() == README_SHA256_V1_1074
    assert without_v1_1075(back) == back


# --- docs -------------------------------------------------------------------------------------------------------

LEAD = "- v1.1075 `report` by a tag refuses a tag it cannot group (row TAG1, part TAG1b, SCOUT iter 1050 probe; "
CLAUSE = ("v1.1075, spec, code, docs and tests: `report` by `tag:<key>` refuses a record it groups whose `tags` is not "
          "None and no mapping, or whose tag of that key is no str, naming it by its place, so `model-routing report "
          "--by tag:K` names the log's file and line where a sort error named none (row TAG1b)")
LINE = ("- v1.1075 (2026-12-22): spec, code, docs and tests (8.3, 5.2, row TAG1b, SCOUT iter 1050 probe). Under `by` "
        "`tag:<key>`, `report` refuses a record it groups whose `tags` is not None and no mapping, or holds the key with "
        "a value that is no `str`, with a `ValueError` naming its place, so `model-routing report` names the file and "
        "line, where to v1.1074 a sort or hash error named none and a `tags` array gave a traceback. README's package "
        "line says `about 15,000 lines` (5.2 v1.850).")
SUBS = ["  - Rule", "  - Where", "  - Why refuse, not group by the value's JSON text", "  - Empty values",
        "  - Changed", "  - Unchanged", "  - Not in this version", "  - Docs", "  - Code",
        "  - Tests (tests/test_report_tags_v1_1075.py)"]


def test_design_8_3_states_v1_1075_s_block_before_v1_1077_s_bullet():
    # named test_design_8_3_ends_with_v1_1075_s_block until v1.1077 (row TAG2), whose 8.3 bullet follows
    # v1.1075's block, the section's end after it
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert lines[at - 1].startswith("  - Tests (tests/test_record_place_docs_v1_992.py): ")
    assert lines[at + 1 + len(SUBS)].startswith("- v1.1077 a tag's group is the value written (row TAG2, ")  # from v1.1077
    assert lines[at + 2 + len(SUBS)].startswith("- v1.1140 `report`'s `by` refused when it is no `str` (row REPBY1, ")  # from v1.1140 (row REPBY1)
    block = lines[at:at + 1 + len(SUBS)]
    assert [x.split(":")[0] for x in block[1:]] == SUBS
    text = "\n".join(block)
    for words in ("`ValueError: record <place> (call_id <call_id>): tags must be None or a mapping, got <repr>`",
                  "`ValueError: record <place> (call_id <call_id>): tag '<key>' must be a str, got <repr>`",
                  "so `[]` is no longer read as no tag", "after v1.934's check of the same record",
                  "`anomalies` takes no `tag:<key>` (v1.693)", "model_routing/*.py is 14,518 lines",
                  "`without_v1_1075`"):
        assert text.count(words) == 1, words
    assert text.isascii() and "\u2013" not in text and "\u2014" not in text
    assert all(len(x.encode("utf-8")) <= 6000 for x in block)


def test_the_changelog_holds_v1_1075_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1075_and_the_status_line_leads_with_it until v1.1076 (row MSG1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1075_and_its_clause_comes_second_in_the_status_line until v1.1079 (row MSG1a),
    # whose clause made v1.1075's the line's last, and
    # test_the_changelog_holds_v1_1075_and_its_clause_ends_the_status_line until v1.1080 (row MSG1b),
    # whose clause pushed v1.1075's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-126] == LINE
    assert changelog[-127].startswith("- v1.1074 (2026-12-22): ")
    assert changelog[-125].startswith("- v1.1076 (2026-12-22): ")  # from v1.1076 (row MSG1)
    assert sum(x.startswith("- v1.1075 ") for x in changelog) == 1
    assert LINE.isascii() and "\u2013" not in LINE and "\u2014" not in LINE and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1075, " not in status and "(row TAG1b)" not in status  # from v1.1080 (row MSG1b)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1070, " not in status and "(row SAME4e)" not in status  # v1.1075's clause pushed v1.1070's off
    assert "; v1.1071, " not in status and "(row NUM2)" not in status  # from v1.1076 (row MSG1)
    assert "; v1.1074, " not in status and "(row TAG1a)" not in status  # from v1.1079 (row MSG1a)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
