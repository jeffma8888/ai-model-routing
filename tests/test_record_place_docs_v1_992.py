"""DESIGN 8.3 v1.992 (row DOC110, review iter-939 should-fix 1 and nit 1): docs and tests.

At v1.991 two sentences of DESIGN 10 v1.939 spoke of `report` and `opportunities` alone, though from v1.988 `drift`,
`select --window` and `pairs` put the same file-and-line prefix on a refused record: `The message after the prefix is
v1.934's, byte for byte` named no command, while for a record that holds no `outcome` the message is v1.987's,
whichever command refuses it, and `How:` said a `ValueError` of `report` or `opportunities` gets the file and line,
while `_window_stats`, `_cmd_drift` and `_cmd_pairs` call `_at_line` too. And 8.3 v1.989's Tests bullet said its test
checks the `error:` line as `drift` prints it, while the test runs three commands. From v1.992 the three are restated
in place; no function, message or output changes.

From v1.993 (row DOC111) v1.993's CHANGELOG line follows v1.992's and its Status clause leads, so the Status test
says v1.992's clause comes second.
"""

import contextlib
import hashlib
import io
import json
from datetime import date
from pathlib import Path

import pytest

from model_routing.cli import main
from test_reader_attempt_outcome_v1_988 import COMMANDS, _audits

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
TODAY = date(2026, 12, 16)

OLD_MESSAGE = "The message after the prefix is v1.934's, byte for byte, so the place stays in it;"
NEW_MESSAGE = (
    "The message after the prefix is v1.934's, byte for byte, or v1.987's for v1.987's rule, by any command above "
    "(restated at v1.992, row DOC110), so the place stays in it;")
OLD_HOW = (
    "and a `ValueError` of `report` or `opportunities` whose message begins `record <place> (call_id ` gets the file "
    "and line of the record at that place, since v1.934 counts the place in the records the function is given, here "
    "the logs' records in order;")
NEW_HOW = (
    "and a `ValueError` of `report` or `opportunities`, or from v1.988 of `audited_results` or `shadow_pairs`, whose "
    "message begins `record <place> (call_id ` gets the file and line of the record at that place, since v1.934 and "
    "v1.988 count the place in the records the function is given, here the logs' records in order (restated at "
    "v1.992, row DOC110);")
OLD_TESTS = "the sentence's `error:` line as `drift` prints it on a line `{}`;"
NEW_TESTS = (
    "the sentence's `error:` line as `drift`, `select --window` and `pairs` each print it on a line `{}` (restated at "
    "v1.992, row DOC110, where it named `drift` alone);")
# 10 v1.939's item as v1.991 committed it (5,793 bytes), hashed from DESIGN.md at v1.991 before the restatement, so
# every sentence the restatement leaves is pinned as it was
V1_991_ITEM_BYTES = 5_793
V1_991_ITEM_SHA256 = "77baef6aa4120f9bab5827cee613c3486d71968597588cd2fcac1cc603a10a8e"
FIVE = ["report", "opportunities", "drift", "select-window", "pairs"]


def _item():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, line in enumerate(lines) if line.startswith("  - v1.939 the log file and line of a record ")]
    return lines[at]


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=TODAY)
    return code, out.getvalue(), err.getvalue()


def _argv(command, log, tmp_path):
    out = tmp_path / "out"
    out.mkdir(exist_ok=True)
    if command == "report":
        return ["report", "--log", log]
    if command == "opportunities":
        return ["report", "--log", log, "--opportunities"]
    return COMMANDS[command](log, str(_audits(tmp_path)), out)


# --- the restated words ----------------------------------------------------------------------------------------------

def test_the_message_sentence_is_restated_where_v1_991_s_stood():
    item = _item()
    assert item.count(NEW_MESSAGE) == 1 and OLD_MESSAGE not in item
    at = item.index(NEW_MESSAGE)
    assert item[:at].endswith("a bytes-like object or a real number, not 'NoneType'`). ")
    assert item[at + len(NEW_MESSAGE):].startswith(" the exit code is still 2, with nothing on stdout, ")


def test_the_how_sentence_is_restated_where_v1_991_s_stood():
    item = _item()
    assert item.count(NEW_HOW) == 1 and OLD_HOW not in item
    at = item.index(NEW_HOW)
    assert item[:at].endswith("by `load_logs`' own rules and checks (`load_logs` returns that list's records, so it is "
                              "unchanged), ")
    assert item[at + len(NEW_HOW):].startswith(" any other `ValueError` prints as before. Unchanged: ")
    assert item.isascii() and not any(d in item for d in NO_DASH) and len(item.encode("utf-8")) <= 6_000


def test_every_other_sentence_of_the_item_is_as_at_v1_991():
    before = _item().replace(NEW_MESSAGE, OLD_MESSAGE, 1).replace(NEW_HOW, OLD_HOW, 1)
    assert len(before.encode("utf-8")) == V1_991_ITEM_BYTES
    assert hashlib.sha256(before.encode("utf-8")).hexdigest() == V1_991_ITEM_SHA256


def test_v1_989_s_tests_bullet_names_the_three_commands():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [bullet] = [x for x in lines if x.startswith("  - Tests (tests/test_record_place_docs_v1_989.py): ")]
    assert bullet.count(NEW_TESTS) == 1 and OLD_TESTS not in bullet
    assert bullet.replace(NEW_TESTS, OLD_TESTS, 1) == (
        "  - Tests (tests/test_record_place_docs_v1_989.py): the sentence in 10 v1.939 once, right after its first, the "
        "item at most 6,000 bytes and its other pinned words kept; the sentence's `error:` line as `drift` prints it on "
        "a line `{}`; the docstring sentence; the two calls above; and the spec, CHANGELOG and Status lines.")
    assert bullet.isascii() and not any(d in bullet for d in NO_DASH)


def test_the_v1_989_test_runs_the_three_commands_the_bullet_names():
    text = (ROOT / "tests" / "test_record_place_docs_v1_989.py").read_text(encoding="utf-8")
    assert text.count('@pytest.mark.parametrize("command", ["drift", "select-window", "pairs"])\n'
                      "def test_the_sentence_s_error_line_is_what_each_command_prints(") == 1


# --- what the restated message sentence says -------------------------------------------------------------------------

@pytest.mark.parametrize("command", FIVE)
def test_a_record_with_no_outcome_is_named_with_v1_987_s_message_by_each_command(tmp_path, command):
    path = tmp_path / "empty.jsonl"
    path.write_text("{}\n", encoding="utf-8")
    code, stdout, stderr = run(_argv(command, str(path), tmp_path))
    assert (code, stdout, stderr) == (
        2, "", f"error: {path}:1: record 0 (call_id None): outcome is missing, so it is no attempt record\n")


@pytest.mark.parametrize("command", FIVE)
def test_a_token_count_v1_934_refuses_is_named_with_v1_934_s_message_by_report_alone(tmp_path, command):
    path = tmp_path / "bad.jsonl"
    path.write_text(json.dumps({"call_id": "c1", "outcome": "ok", "task": "x", "model": "a/b",
                                "input_tokens": None}) + "\n", encoding="utf-8")
    code, stdout, stderr = run(_argv(command, str(path), tmp_path))
    if command in ("report", "opportunities"):
        assert (code, stdout, stderr) == (
            2, "", f"error: {path}:1: record 0 (call_id 'c1'): input_tokens must be an int >= 0, got None\n")
    else:   # by hand: v1.988's functions make v1.987's check alone, so drift and pairs exit 0, select --window 3
        assert code == {"drift": 0, "select-window": 3, "pairs": 0}[command]
        assert "record 0" not in stderr and "must be an int" not in stderr


# --- the spec, CHANGELOG and Status lines ----------------------------------------------------------------------------

def section(start, stop):
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index(start):text.index(stop)]


def test_design_8_3_holds_v1_992_after_v1_991():
    # named test_design_8_3_ends_with_v1_992_after_v1_991 until v1.1075 (row TAG1b), whose item follows it
    lines = section("### 8.3 ", "## 9. ").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.992 docs and tests (row DOC110, review iter-939 should-fix 1 and nit 1; 8.3 v1.989, "
                            "10 v1.939): ")]
    assert len(head) == 1
    head = head[0]
    stop = next(i for i in range(head + 1, len(lines)) if not lines[i].startswith("  - "))
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:stop]]
    assert subs == ["Restated in place", "Unchanged", "Tests (tests/test_record_place_docs_v1_992.py)"]
    assert lines[head + 1 + len(subs)].startswith("- v1.1075 ")  # from v1.1075 (row TAG1b), whose item follows it
    assert lines[head - 1].startswith("  - Tests (tests/test_shadow_pairs_no_mapping_docs_v1_991.py): ")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    for word in ("at v1.991 two sentences of 10 v1.939 spoke of `report` and `opportunities` alone",
                 "`The message after the prefix is v1.934's, byte for byte` named no command",
                 "for a record that holds no `outcome` the message is v1.987's, whichever of the five commands "
                 "refuses it",
                 "`_window_stats`, `_cmd_drift` and `_cmd_pairs` call `_at_line` too",
                 "while the test runs `drift`, `select --window` and `pairs`",
                 "each marked restated at v1.992, row DOC110", "Every other sentence of 10 v1.939 is as at v1.991",
                 "`_at_line`'s docstring, which names the three commands and the two functions from v1.988 already",
                 "`model_routing.__all__` is unchanged"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


def test_the_unchanged_docstring_is_the_one_the_item_quotes():
    from model_routing.cli import _at_line
    doc = " ".join(_at_line.__doc__.split())
    assert doc.endswith("From v1.988 (row REC14a) ``drift``, ``select --window`` and ``pairs`` put it on a refusal by "
                        "``audited_results`` or ``shadow_pairs`` too (DESIGN 8.3 v1.988).")


LINE = (
    "- v1.992 (2026-12-16): docs and tests (8.3, 10, row DOC110, review iter-939 should-fix 1 and nit 1). DESIGN 10 "
    "v1.939 says the message after the prefix is v1.987's for v1.987's rule, by any of the five commands, and names "
    "`audited_results` and `shadow_pairs` beside `report` and `opportunities` in its `How:`, and 8.3 v1.989's Tests "
    "bullet names `drift`, `select --window` and `pairs`. No function or output changes, so no README transcript or "
    "evidence file changes.")
CLAUSE = (
    "v1.992, docs and tests: DESIGN 10 v1.939 says the message after the prefix is v1.987's for v1.987's rule and "
    "names `audited_results` and `shadow_pairs` among the functions whose refusal gets the file and line, and 8.3 "
    "v1.989's Tests bullet names the three commands its test runs (row DOC110)")


def test_the_changelog_holds_v1_992_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_992_and_the_status_line_leads_with_it until v1.993 (row DOC111),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_992_and_its_clause_comes_second_in_the_status_line until v1.996 (row CAL4),
    # whose clause pushed v1.991's off, so v1.992's was the line's last, and
    # test_the_changelog_holds_v1_992_and_its_clause_ends_the_status_line until v1.997 (row CAL4a), whose clause
    # pushed v1.992's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-213] == LINE
    assert changelog[-214].startswith("- v1.991 (2026-12-16): ")
    assert sum(x.startswith("- v1.992 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.992, " not in status and "(row DOC110)" not in status and CLAUSE not in status  # from v1.997
    assert "; v1.988, " not in status and "(row REC14a)" not in status  # from v1.993 (row DOC111)
    assert "; v1.987, " not in status and "(row REC14)" not in status  # v1.992's clause pushed v1.987's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
