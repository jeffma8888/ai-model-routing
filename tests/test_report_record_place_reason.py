"""DESIGN 10 v1.944 (row REC18, review iter-882 should-fix 1, nits 1 to 3): why the prefix holds with any option.

10 v1.942 said one `try` wraps the CLI's one `report` call, while `_cmd_report` makes three on the text path: the
first inside the `try`, and v1.815's `rate_limited=True` and v1.894's `deadline_cut=True` calls outside it. The
prefix holds because `report` checks every attempt record in its first loop, before it builds a row (8.3 v1.934),
so the first call refuses first and the two later ones read records that passed. v1.944 restates the sentence with
that reason, tests the reason, rewords the item's two Tests sentences and gives `_at_line` two more cases: a place
with no digits (a mutant whose pattern lets the place hold no digit passed every test, `int("")` then raising inside
the helper) and a place with a leading zero. No package module changes.
"""

import ast
import inspect
import json

import pytest

import test_report_record_place_helper as helper
from model_routing import cli, report
from test_report_record_place_cli import CASES, CHANGELOG, DESIGN, NO_DASH, TS, attempt, bad_line, message, run

THROTTLE = {"ts": TS, "call_id": "r0", "task": "t", "flavor": "cost_effective", "tags": {},
            "throttle_event": "refused", "attempts": 0, "throttle_moves": []}
DEADLINE = {"ts": TS, "call_id": "d0", "task": "t", "flavor": "cost_effective", "tags": {},
            "deadline_event": "cut", "deadline_s": 3.0, "elapsed_s": 5.0, "deadline_cut": ["a/m"]}
LATER = [{"by": "task", "rate_limited": True}, {"by": "task", "deadline_cut": True}]  # v1.815's, v1.894's


# --- the helper's two cases (nit 1) ---------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "record  (call_id 'c3'): cost_usd must be a finite number >= 0, got '12'",
    "record  (call_id ",
])
def test_a_place_with_no_digits_is_returned_as_it_is(text):
    exc = ValueError(text)
    assert cli._at_line(exc, helper.WHERES) is exc
    assert str(exc) == text


@pytest.mark.parametrize("digits,place", [("01", 1), ("00", 0), ("003", 3), ("0", 0)])
def test_a_place_with_a_leading_zero_is_read_as_its_number(digits, place):
    text = f"record {digits} (call_id 'c3'): cost_usd must be a finite number >= 0, got '12'"
    out = cli._at_line(ValueError(text), helper.WHERES)
    assert type(out) is ValueError and str(out) == f"{helper.WHERES[place]}: {text}"


def test_report_writes_its_place_with_no_leading_zero():
    records = [attempt(f"c{n}") for n in range(10)] + [attempt("c10", cost_usd="12")]
    with pytest.raises(ValueError) as raised:
        report(records)
    assert str(raised.value) == message(10, "c10", "cost_usd", "12")


# --- the reason (should-fix 1) --------------------------------------------------------------------------------------

class Untouchable(dict):
    """Tags whose read raises: grouping by `tag:<key>` reads a record's tags by `.get` as it builds a row."""

    def get(self, *args):
        raise AssertionError("a row was built")


def test_report_checks_every_record_before_it_builds_a_row():
    records = [attempt("c1", tags=Untouchable(team="a")), attempt("c2", cost_usd="12")]
    with pytest.raises(ValueError) as raised:
        report(records, by="tag:team")
    assert str(raised.value) == message(1, "c2", "cost_usd", "12")
    with pytest.raises(AssertionError, match="a row was built"):
        report(records[:1], by="tag:team")


@pytest.mark.parametrize("key,text,value", CASES, ids=lambda v: v if isinstance(v, str) and len(v) < 12 else None)
def test_the_two_later_calls_refuse_what_the_first_refuses(key, text, value):
    records = [THROTTLE, DEADLINE, attempt("c1"), json.loads(bad_line("c2", key, text))]
    for kwargs in [{"by": "model"}] + LATER:
        with pytest.raises(ValueError) as raised:
            report(records, **kwargs)
        assert str(raised.value) == message(3, "c2", key, value), kwargs


def _log(tmp_path, refused):
    """t's throttle record, its deadline record, c1's answer and c2's answer, whose `cost_usd` is the JSON text
    `"12"` with ``refused``: record 3, at line 4."""
    c2 = bad_line("c2", "cost_usd", '"12"') if refused else json.dumps(attempt("c2"))
    path = tmp_path / "log.jsonl"
    path.write_text("\n".join([json.dumps(THROTTLE), json.dumps(DEADLINE), json.dumps(attempt("c1")), c2]) + "\n",
                    encoding="utf-8")
    return path


def _counted(monkeypatch):
    calls, real = [], cli.report

    def counted(records, **kwargs):
        calls.append((records, kwargs))
        return real(records, **kwargs)
    monkeypatch.setattr(cli, "report", counted)
    return calls


def test_on_logs_it_refuses_the_cli_calls_report_once(tmp_path, monkeypatch):
    path = _log(tmp_path, refused=True)
    calls = _counted(monkeypatch)
    assert run(["report", "--log", str(path)]) == (2, "", f"error: {path}:4: {message(3, 'c2', 'cost_usd', '12')}\n")
    assert len(calls) == 1 and calls[0][1]["by"] == "model"


def test_on_other_logs_the_two_later_calls_read_the_list_the_first_was_given(tmp_path, monkeypatch):
    path = _log(tmp_path, refused=False)
    calls = _counted(monkeypatch)
    code, out, err = run(["report", "--log", str(path)])
    assert (code, err) == (0, "")
    assert out.endswith("rate_limited_calls by task: t 1\ndeadline_cut_calls by task: t 1\n")
    assert len(calls) == 3 and [kwargs for _, kwargs in calls[1:]] == LATER
    assert calls[1][0] is calls[0][0] and calls[2][0] is calls[0][0]
    assert [rec["call_id"] for rec in calls[0][0]] == ["r0", "d0", "c1", "c2"]


def test_with_json_the_cli_calls_report_once(tmp_path, monkeypatch):
    path = _log(tmp_path, refused=False)
    calls = _counted(monkeypatch)
    code, out, err = run(["report", "--log", str(path), "--json"])
    assert (code, err, len(calls)) == (0, "", 1) and json.loads(out)


def _calls(function, name):
    """Each call of ``name`` in ``function``'s body, with whether a `try` holds it."""
    tree = ast.parse(inspect.getsource(function).lstrip())
    found = []

    def walk(node, in_try):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name:
            found.append((node, in_try))
        for child in ast.iter_child_nodes(node):
            walk(child, in_try or (isinstance(node, ast.Try) and child in node.body))
    walk(tree, False)
    return found


def test_the_cli_makes_the_calls_the_sentence_names():
    reports = _calls(cli._cmd_report, "report")
    assert [in_try for _, in_try in reports] == [True, False, False]
    assert [sorted(k.arg for k in call.keywords) for call, _ in reports[1:]] == [["by", "rate_limited"],
                                                                                 ["by", "deadline_cut"]]
    [(early, in_try)] = _calls(cli._cmd_report, "opportunities")
    assert not in_try and isinstance(early.args[0], ast.List) and early.args[0].elts == []
    assert [in_try for _, in_try in _calls(cli._report_opportunities, "opportunities")] == [True]


# --- the documents ------------------------------------------------------------------------------------------------

def test_design_10_v1_939_gives_the_reason_and_drops_the_old_words():
    item = helper._item()
    for words in (
            "one `try` wraps the CLI's first `report` call, the one given its options, and `report` checks every "
            "attempt record in its first loop, before it builds a row (8.3 v1.934), so that call refuses first;",
            "the text path's two later calls, v1.815's `rate_limited=True` and v1.894's `deadline_cut=True`, run "
            "outside it on the same records, at the same places, by the same check, so they refuse none;",
            "another `try` wraps the `opportunities` call on the logs' records, the CLI's earlier call on no records "
            "checking `--target-cost-per-call` alone;",
            "(pointer added at v1.942, row REC12; restated at v1.944, row REC18, where it named one `report` call and "
            "one `opportunities` call)."):
        assert item.count(words) == 1, words
    assert "the CLI's one `report` call" not in item and "another its one `opportunities` call" not in item


def test_design_10_v1_939_s_tests_sentences_are_reworded():
    item = helper._item()
    assert item.count(
        "for each of the five keys with a refused value, under each option set named below (reworded at v1.944, row "
        "REC18: it named five of v1.939's six sets and none of v1.942's four);") == 1
    assert "by `report` alone and with `--json`, `--shadow` and `--by task`, and by `--opportunities`" not in item
    assert "one that holds those words later" not in item
    assert item.count(
        "; from v1.944 (row REC18, tests/test_report_record_place_reason.py) a place with no digits, `record  "
        "(call_id `, is returned as it is, one with a leading zero, `record 01 (call_id `, is read as place 1, a form "
        "v1.934 never writes, and on the text path the CLI calls `report` once when it refuses and three times when "
        "it does not, the two later calls on the list the first was given.") == 1
    assert item.index("(row REC18, tests/test_report_record_place_reason.py)") < item.index("Not in this version: ")
    assert item.isascii() and not any(d in item for d in NO_DASH) and len(item.encode("utf-8")) <= 6_000


V1_944_LINE = (
    "- v1.944 (2026-12-13): docs and tests (10, row REC18, review iter-882 should-fix 1 and nits 1 to 3). 10 v1.939 "
    "says why the prefix holds with any option: the CLI's first `report` call, inside the `try`, checks every attempt "
    "record before it builds a row, so it refuses first, and the text path's two later calls refuse none; its Tests "
    "sentences name the option sets once and the helper's cases as two; the helper is tested on a place with no "
    "digits and one with a leading zero. No package module, README transcript or evidence file changes.")


def test_the_changelog_holds_v1_944_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_944_and_its_clause_comes_second_in_the_status_line until v1.948 (row
    # REC22), whose clause pushed v1.943's off
    # named test_the_changelog_ends_with_v1_944_and_the_status_line_leads_with_it until v1.945 (row REC19),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-5] == V1_944_LINE
    assert changelog[-6].startswith("- v1.943 (2026-12-13): ")
    assert sum(line.startswith("- v1.944 ") for line in changelog) == 1
    assert V1_944_LINE.isascii() and not any(d in V1_944_LINE for d in NO_DASH)
    assert len(V1_944_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.948, 2026-12-13 (v1.948, ")  # from v1.945 (row REC19)
    assert status.count(
        "(row REC19); v1.944, docs and tests: 10 v1.939 says the CLI's first `report` call refuses first, since "
        "`report` checks every record before it builds a row, and the helper is tested on a place with no digits or "
        "a leading zero (row REC18); earlier versions are in CHANGELOG.md)") == 1
    assert "; v1.943, " not in status and "(row REC17)" not in status  # from v1.948 (row REC22)
    assert "; v1.940, " not in status and "(row REC7)" not in status  # from v1.945 (row REC19)
    assert "; v1.939, " not in status and "(row REC3)" not in status  # v1.944's clause pushed v1.939's off
    assert status.endswith(" (row REC18); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
