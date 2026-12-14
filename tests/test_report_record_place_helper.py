"""DESIGN 10 v1.942 (row REC12, review iter-878 should-fix 1, nits 1 and 2): `_at_line`'s branches, called directly.

`model-routing report` puts a refused record's `<path>:<line number>: ` before 8.3 v1.934's message with
`model_routing.cli._at_line` (10 v1.939). Through v1.941 no test called it: the mutants `.search` for `.match` and
the range guard removed each passed every test of tests/test_report_record_place_cli.py, and the guard is
unreachable from the CLI, since `report` and `opportunities` number the very list the logs were read into. v1.942
changes no package module; it tests the helper, runs the CLI tests on ten option sets and states two things v1.939
left unsaid.
"""

import pytest

import test_report_record_place_cli as place
from model_routing import cli

from test_report_record_place_cli import CHANGELOG, DESIGN, NO_DASH

WHERES = ["a.jsonl:1", "a.jsonl:2", "b.jsonl:1", "b.jsonl:3"]
REFUSAL = "record {} (call_id 'c3'): cost_usd must be a finite number >= 0, got '12'"


# --- a message the helper leaves as it is ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    " " + REFUSAL.format(0),                                    # the words, one character in
    "error: " + REFUSAL.format(1),                              # the words later in the message
    "unknown report key 'k'; " + REFUSAL.format(2),
])
def test_a_message_that_holds_the_words_later_is_returned_as_it_is(text):
    exc = ValueError(text)
    assert cli._at_line(exc, WHERES) is exc
    assert str(exc) == text


@pytest.mark.parametrize("text", [
    "",
    "record 1 must be a mapping",                               # a place with no `(call_id `
    "record x (call_id 'c3'): cost_usd must be a finite number >= 0, got '12'",
    "record  1 (call_id 'c3'): two spaces",
    "Record 1 (call_id 'c3'): a capital",
    "record 1 (call_id) no space after call_id",
    "unknown report key 'nosuchkey'; use model, task",
    "call_id 'c3': input_tokens is too large for a float to price, got 1",
])
def test_a_message_that_does_not_begin_with_the_words_is_returned_as_it_is(text):
    exc = ValueError(text)
    assert cli._at_line(exc, WHERES) is exc
    assert str(exc) == text


@pytest.mark.parametrize("place_at,wheres", [
    (4, WHERES),                    # one past the last place
    (5, WHERES),
    (99, WHERES),
    (0, []),                        # no place at all
    (1, ["a.jsonl:1"]),
])
def test_a_place_at_or_past_the_places_given_is_returned_as_it_is(place_at, wheres):
    exc = ValueError(REFUSAL.format(place_at))
    assert cli._at_line(exc, wheres) is exc
    assert str(exc) == REFUSAL.format(place_at)


# --- a place in range ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("place_at", range(len(WHERES)))
def test_a_place_in_range_gets_that_places_file_and_line(place_at):
    exc = ValueError(REFUSAL.format(place_at))
    out = cli._at_line(exc, WHERES)
    assert out is not exc and type(out) is ValueError
    assert str(out) == f"{WHERES[place_at]}: {REFUSAL.format(place_at)}"
    assert out.args == (f"{WHERES[place_at]}: {REFUSAL.format(place_at)}",)
    assert str(exc) == REFUSAL.format(place_at)   # the exception given is not changed


def test_a_place_of_two_digits_reads_both():
    wheres = [f"log.jsonl:{n + 1}" for n in range(12)]
    out = cli._at_line(ValueError(REFUSAL.format(10)), wheres)
    assert str(out) == f"log.jsonl:11: {REFUSAL.format(10)}"
    exc = ValueError(REFUSAL.format(12))
    assert cli._at_line(exc, wheres) is exc


def test_the_place_of_a_count_refusal_reads_as_well():
    text = "record 3 (call_id 'c3'): input_tokens must be an int >= 0, got None"
    assert str(cli._at_line(ValueError(text), WHERES)) == f"b.jsonl:3: {text}"


def test_any_sequence_of_places_serves():
    exc = ValueError(REFUSAL.format(1))
    assert str(cli._at_line(exc, tuple(WHERES))) == f"a.jsonl:2: {REFUSAL.format(1)}"


# --- the option sets ------------------------------------------------------------------------------------------------

def test_the_cli_tests_run_the_ten_option_sets_design_names():
    assert [place.option_id(options) for options in place.OPTIONS] == [
        "", "--json", "--shadow", "--by task", "--cache", "--anomalies", "--sides", "--current-prices REGISTRY",
        "--opportunities", "--opportunities --json"]
    assert place.REGISTRY.is_file() and place.REGISTRY.name == "models.json"
    assert place.OPTIONS[7] == ["--current-prices", str(place.REGISTRY)]


# --- the documents ------------------------------------------------------------------------------------------------

def _item():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, line in enumerate(lines) if line.startswith("  - v1.939 the log file and line of a record ")]
    return lines[at]


def test_design_10_v1_939_says_the_prefix_holds_by_construction():
    item = _item()
    for words in (
            # restated at v1.944 (row REC18, review iter-882 should-fix 1), with the reason
            "with every option `report` and `--opportunities` take, `--json` too, by construction: one `try` wraps "
            "the CLI's first `report` call, the one given its options, and `report` checks every attempt record in "
            "its first loop, before it builds a row (8.3 v1.934), so that call refuses first; the text path's two "
            "later calls, v1.815's `rate_limited=True` and v1.894's `deadline_cut=True`, run outside it on the same "
            "records, at the same places, by the same check, so they refuse none; another `try` wraps the "
            "`opportunities` call on the logs' records, the CLI's earlier call on no records checking "
            "`--target-cost-per-call` alone; and the tests run ten option sets (pointer added at v1.942, row REC12; "
            "restated at v1.944, row REC18, where it named one `report` call and one `opportunities` call).",
            "The option sets are none, `--json`, `--shadow`, `--by task`, `--cache`, `--anomalies`, `--sides`, "
            "`--current-prices` with the packaged registry, `--opportunities` and `--opportunities --json`, the four "
            "after `--by task` from v1.942."):
        assert item.count(words) == 1, words


def test_design_10_v1_939_says_opportunities_passes_a_shadow_record_by():
    assert _item().count(
        "A shadow record is checked by `report`, with `--shadow` or without it, and not by `opportunities`, which "
        "never sums one (8.3 v1.934), so `--opportunities` passes by a shadow record `report` refuses and exits 0 "
        "(pointer added at v1.942, row REC12).") == 1


def test_design_10_v1_939_names_the_helpers_tests():
    item = _item()
    assert item.count(
        "and, from v1.942 (row REC12, tests/test_report_record_place_helper.py), `_at_line`, the CLI's helper that "
        "puts the prefix on, called directly: it returns the very exception it is given for a message that does not "
        "begin `record <place> (call_id `, those words later in the message among them, and for a place at or past "
        "the number of places it is given, a branch no CLI run reaches, since both functions number the list the "
        "logs were read into, and for a place in range a new `ValueError` whose message is that place's "
        "`<path>:<line number>: ` and the old message (case list reworded at v1.944, where it named the words later "
        "as a case of its own)") == 1  # from v1.944 (row REC18, review iter-882 nit 3)
    assert item.index("(row REC12, tests/test_report_record_place_helper.py)") < item.index("Not in this version: ")
    assert item.isascii() and not any(d in item for d in NO_DASH) and len(item.encode("utf-8")) <= 6_000


V1_942_LINE = (
    "- v1.942 (2026-12-13): docs and tests (10, row REC12, review iter-878 should-fix 1, nits 1 and 2). The CLI "
    "helper that puts a refused record's `<path>:<line number>:` before v1.934's message is tested on each branch "
    "directly, its range guard among them, which no CLI run reaches; 10 v1.939 says the prefix holds with any option "
    "by construction, its tests run ten option sets, and `--opportunities` passes by a shadow record `report` "
    "refuses. No package module, README transcript or evidence file changes.")


def test_the_changelog_holds_v1_942_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_942_and_its_clause_comes_second_in_the_status_line until v1.946 (row
    # REC20), whose clause pushed v1.941's off (review iter-884 nit 1)
    # named test_the_changelog_ends_with_v1_942_and_the_status_line_leads_with_it until v1.943 (row REC17),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-5] == V1_942_LINE
    assert changelog[-6].startswith("- v1.941 (2026-12-13): ")
    assert sum(line.startswith("- v1.942 ") for line in changelog) == 1
    assert V1_942_LINE.isascii() and not any(d in V1_942_LINE for d in NO_DASH)
    assert len(V1_942_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.946, 2026-12-13 (v1.946, ")  # from v1.943 (row REC17)
    assert status.count(
        "(row REC17); v1.942, docs and tests: 10 v1.939 says its prefix holds with any option by construction and "
        "that `--opportunities` passes by a shadow record `report` refuses, and the CLI helper that puts the prefix "
        "on is tested on each branch (row REC12); earlier versions are in CHANGELOG.md)") == 1
    assert "; v1.941, " not in status and "(row REC10)" not in status  # from v1.946 (row REC20)
    assert "; v1.938, " not in status and "(row REC2)" not in status  # from v1.943 (row REC17)
    assert "; v1.937, " not in status and "(row REC5)" not in status  # v1.942's clause pushed v1.937's off
    # the line's last clause is the one the endswith below names
    assert status.endswith(" (row REC12); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
