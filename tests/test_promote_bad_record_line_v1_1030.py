"""DESIGN 10 v1.1030 (row OUT5, SCOUT iter 990): `promote --outcomes`' line for a bad outcome record names FILE and
the record's line in it, `error: FILE:N: outcome record ...`, with one FILE or more, as `report --log` names a record
it refuses by its log file and line.

To v1.1029 the line named the record by its place among the records read, which `load_records` counts past blank
lines: with one FILE `error: outcome record N ...` (v1.603) named no file, and with more than one `error: FILE:
outcome record N ...` (v1.1022) counted N in that file's records, so a record on line 153 of a FILE with two blank
lines before it was `outcome record 151`. Committed ahead of the code (v1.1030 red commit).
"""

import gzip
import json
from pathlib import Path

import pytest

from model_routing import pair_outcomes
from model_routing.promotion import _check_record
from test_promote_outcomes_rotated_v1_1022 import run, run_rows, write_jsonl

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
STRONG, CHEAP, WEAK = "fiction/a-strong", "fiction/b-cheap", "fiction/c-weak"
BAD_LINE = 53   # the record's line in blank.jsonl: 10 lines, 2 blank ones, then 40 more before it


@pytest.fixture
def made(tmp_path):
    """One calibrate run's 120 outcome records in good.jsonl; blank.jsonl holds them with two blank lines after line
    10 and its 51st record without `slice`, on line 53; plain.jsonl the same record on line 51 with no blank line."""
    models = [{"id": m, "family": m.split("-")[1], "price_in": pin, "price_out": pout,
               "context_window": 100000, "source": "https://example.org/prices"}
              for m, pin, pout in ((STRONG, 10.0, 20.0), (CHEAP, 1.0, 2.0), (WEAK, 0.5, 1.0))]
    (tmp_path / "models.json").write_text(json.dumps(
        {"version": "1", "as_of": "2026-01-01", "currency": "USD", "models": models}))
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [
        {"name": "t", "bar": 0.5, "min_samples": 10, "expected_input_tokens": 1000, "expected_output_tokens": 100}]}))
    results, good = tmp_path / "results.jsonl", tmp_path / "good.jsonl"
    write_jsonl(results, run_rows(0))
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(tmp_path / "stats.json"),
                          "--outcomes", str(good)])
    assert (code, err) == (0, "")
    lines = good.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 120
    record = json.loads(lines[50])
    del record["slice"]
    bad = json.dumps(record)
    blank, plain = tmp_path / "blank.jsonl", tmp_path / "plain.jsonl"
    blank.write_text("\n".join(lines[:10] + ["", "   "] + lines[10:50] + [bad] + lines[51:]) + "\n", encoding="utf-8")
    plain.write_text("\n".join(lines[:50] + [bad] + lines[51:]) + "\n", encoding="utf-8")
    assert blank.read_text(encoding="utf-8").splitlines()[BAD_LINE - 1] == bad
    assert plain.read_text(encoding="utf-8").splitlines()[50] == bad
    return tmp_path, good, blank, plain, lines


def promote(tmp_path, *files, challenger=STRONG, extra=()):
    words = ["promote", "--task", "t", "--challenger", challenger, "--margin", "0.02",
             "--registry", str(tmp_path / "models.json"), "--tasks", str(tmp_path / "tasks.json"),
             "--stats", str(tmp_path / "stats.json"), "--priors", str(tmp_path / "none.json"), "--json", *extra]
    for path in files:
        words += ["--outcomes", str(path)]
    return run(words)


def refused(tmp_path, *files, **kw):
    code, out, err = promote(tmp_path, *files, **kw)
    assert (code, out) == (2, "")
    return err.splitlines()


# --- the line -----------------------------------------------------------------------------------------------------

def test_one_file_names_the_file_and_the_record_s_line_past_blank_lines(made):
    tmp_path, good, blank, plain, _ = made
    assert refused(tmp_path, blank) == [f"error: {blank}:{BAD_LINE}: outcome record has no 'slice'"]
    assert refused(tmp_path, plain) == [f"error: {plain}:51: outcome record has no 'slice'"]


def test_two_files_name_the_bad_file_and_line_in_either_order(made):
    tmp_path, good, blank, plain, _ = made
    want = [f"error: {blank}:{BAD_LINE}: outcome record has no 'slice'"]
    assert refused(tmp_path, good, blank) == want
    assert refused(tmp_path, blank, good) == want
    assert refused(tmp_path, blank, plain) == want   # the first file given with a bad record ends the run
    assert refused(tmp_path, plain, blank) == [f"error: {plain}:51: outcome record has no 'slice'"]


def test_file_is_named_as_given(made, monkeypatch):
    tmp_path, good, blank, plain, _ = made
    monkeypatch.chdir(tmp_path)
    assert refused(tmp_path, "./blank.jsonl") == [f"error: ./blank.jsonl:{BAD_LINE}: outcome record has no 'slice'"]
    assert refused(tmp_path, "good.jsonl", "./blank.jsonl") == [
        f"error: ./blank.jsonl:{BAD_LINE}: outcome record has no 'slice'"]


def test_a_gzip_file_s_line_is_counted_in_its_plain_twin_and_a_byte_order_mark_moves_no_line(made):
    tmp_path, good, blank, plain, _ = made
    packed = tmp_path / "blank.jsonl.1"
    packed.write_bytes(gzip.compress(blank.read_bytes()))
    assert refused(tmp_path, packed) == [f"error: {packed}:{BAD_LINE}: outcome record has no 'slice'"]
    marked = tmp_path / "marked.jsonl"
    marked.write_bytes(b"\xef\xbb\xbf" + blank.read_bytes())
    assert refused(tmp_path, good, marked) == [f"error: {marked}:{BAD_LINE}: outcome record has no 'slice'"]


def test_a_check_s_own_words_follow_outcome_record(made):
    tmp_path, good, blank, plain, lines = made
    record = json.loads(lines[7])
    record["task"] = ""
    empty = tmp_path / "empty.jsonl"
    empty.write_text("\n".join(lines[:7] + ["", json.dumps(record)] + lines[8:]) + "\n", encoding="utf-8")
    assert refused(tmp_path, empty) == [f"error: {empty}:9: outcome record: task must be a non-empty string, got ''"]


# --- the order of checks ------------------------------------------------------------------------------------------

def test_a_bad_record_comes_before_pair_outcomes_argument_lines_with_one_file_or_more(made):
    tmp_path, good, blank, plain, _ = made
    want = [f"error: {blank}:{BAD_LINE}: outcome record has no 'slice'"]
    hex_ = ["--dataset-sha256", "XYZ"]
    for files in ((blank,), (good, blank)):
        assert refused(tmp_path, *files, challenger=CHEAP) == want   # the current route as the challenger
        assert refused(tmp_path, *files, extra=hex_) == want
    # with no bad record the argument lines are v1.1029's
    assert refused(tmp_path, good, challenger=CHEAP) == [f"error: current and challenger must differ, both are {CHEAP!r}"]
    assert refused(tmp_path, good, extra=hex_) == [
        "error: dataset_sha256 must be 64 lowercase hexadecimal digits, got 'XYZ'"]


def test_the_challenger_s_admission_comes_before_a_bad_record_with_one_file_or_more(made):
    # review iter-993 should-fix 1: the record checks run after the challenger's admission, so a challenger that is
    # not admitted (right on 3 of 40 items, below the bar of 0.5) exits 3 with the admission line
    tmp_path, good, blank, plain, _ = made
    for files in ((blank,), (good, blank)):
        code, out, err = promote(tmp_path, *files, challenger=WEAK)
        assert (code, out, err.splitlines()) == (
            3, "", [f"error: challenger {WEAK} is not admitted on task t: below_bar"])


def test_a_run_with_no_bad_record_pairs_as_before(made):
    tmp_path, good, blank, plain, lines = made
    code, out, err = promote(tmp_path, good)
    assert (code, err) == (0, "")
    data = json.loads(out)
    assert (data["current"], data["challenger"], data["pairs"]) == (CHEAP, STRONG, 40)
    spaced = tmp_path / "spaced.jsonl"
    spaced.write_text("\n\n".join(lines) + "\n", encoding="utf-8")   # a blank line between every two
    assert promote(tmp_path, spaced) == (code, out, err)


# --- the library is unchanged -------------------------------------------------------------------------------------

def test_pair_outcomes_still_names_a_record_by_its_position(made):
    tmp_path, good, blank, plain, lines = made
    from model_routing import load_records
    records = load_records(blank)
    with pytest.raises(ValueError) as caught:
        pair_outcomes(records, task="t", current=CHEAP, challenger=STRONG)
    assert str(caught.value) == "outcome record 51 has no 'slice'"
    with pytest.raises(ValueError) as caught:
        _check_record(3, {"task": "t"})
    assert str(caught.value) == "outcome record 3 has no 'slice'"
    with pytest.raises(ValueError) as caught:
        _check_record(3, {"task": "t"}, where="f.jsonl:9: outcome record")
    assert str(caught.value) == "f.jsonl:9: outcome record has no 'slice'"


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

STARTS = [
    "- v1.1030 a bad record's file and line (row OUT5, SCOUT iter 990; 10 v1.603, v1.939, v1.1022): to v1.1029 ",
    "  - v1.1030 the order of checks: the record checks run where v1.1022 runs them for more than one FILE, ",
    "  - v1.1030 earlier words and unchanged: ",
    "  - v1.1030 code and tests: `_cmd_promote` (model_routing/cli.py) reads each FILE with `_numbered_objects` ",
]
QUOTED = [("- v1.603 `pair_outcomes(records, *, task, current, challenger, ", "a bad record named by its 1-based position"),
          ("  - v1.1022 a bad record named: with more than one FILE, ", "`error: FILE: outcome record N ...`"),
          ("  - v1.1022 a bad record named: with more than one FILE, ", "`error: outcome record N ...`")]
CLAUSE = ("v1.1030, spec, code and tests: `promote --outcomes`' bad-record line names FILE and the record's line in it, "
          "`error: FILE:N: outcome record ...`, with one FILE or more, where v1.1029 named no file with one FILE and "
          "counted records, not lines (row OUT5)")
LINE = ("- v1.1030 (2026-12-18): spec, code and tests (10, row OUT5, SCOUT iter 990). `promote --outcomes`' line for a bad "
        "outcome record names FILE and the record's line in it, `error: FILE:N: outcome record ...`, with one FILE or more, "
        "as `report --log` names a record's file and line, where v1.1029 named no file with one FILE and counted N among "
        "the records read, so a blank line moved it. With one FILE a bad record now comes before `pair_outcomes`' argument "
        "lines, as with more, and `pair_outcomes` and every README transcript are unchanged.")


def test_the_items_follow_v1_1022_s_and_precede_v1_1028_s():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith(STARTS[0])]
    for k, start in enumerate(STARTS):
        line = lines[at + k]
        assert line.startswith(start), k
        assert lines.count(line) == 1 and line.isascii() and not any(d in line for d in NO_DASH), k
        assert len(line.encode("utf-8")) <= 6000, k
    assert lines[at - 1].startswith("  - v1.1022 code and tests: `promote`'s `--outcomes` ")
    assert lines[at + len(STARTS)].startswith("- v1.1028 an option by its full name (row ARGS2, ")
    text = "\n".join(lines[at:at + len(STARTS)])
    for words in ("`error: FILE:N: outcome record ...`", "`--outcomes ./o.jsonl` gives `./o.jsonl`",
                  "(8.2 v1.966)", "(8.2 v1.981)", "`error: FILE:153: outcome record has no 'slice'`",
                  "`error: current and challenger must differ, both are 'R'`",
                  "`error: dataset_sha256 must be 64 lowercase hexadecimal digits, got 'HEX'`",
                  "tests/test_promote_bad_record_line_v1_1030.py", "(review iter-993 should-fix 1)",
                  "(review iter-993 should-fix 2)", "since `--slice` takes only a name it accepts (v1.511)"):
        assert text.count(words) == 1, words
    for start, words in QUOTED:
        [cited] = [x for x in lines if x.startswith(start)]
        assert cited.count(words) == 1 and words in text, words


def test_the_changelog_holds_v1_1030_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_1030_and_its_clause_comes_second_in_the_status_line until v1.1035
    # (row DOC116), whose clause pushed v1.1030's off
    # named test_the_changelog_ends_with_v1_1030_and_the_status_line_leads_with_it until v1.1031 (row STATS2),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-171] == LINE
    assert changelog[-172].startswith("- v1.1029 (2026-12-18): ")
    assert changelog[-170].startswith("- v1.1031 (2026-12-18): ")  # from v1.1031 (row STATS2)
    assert sum(x.startswith("- v1.1030 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # v1.1030's clause pushed v1.1025's off
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
