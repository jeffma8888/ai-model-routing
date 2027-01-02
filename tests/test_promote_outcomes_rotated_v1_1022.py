"""DESIGN 10 v1.1022 (row OUT4, SCOUT iter 980): `promote --outcomes` is given once per file and reads the files in
the order given, each by `load_records`, as one stream of outcome records, so the files of a rotated outcomes file
pair as the one file they were.

To v1.1021 `promote` took one FILE and, from v1.1020, refused a second `--outcomes`, so once a rotation had moved
FILE's older records to `FILE.1`, `promote --dataset-sha256 HEX --outcomes FILE` exited 2 for every hash the older
file held. Committed ahead of the code (v1.1022 red commit).
"""

import argparse
import contextlib
import gzip
import hashlib
import io
import json
from datetime import date
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing import load_records
from model_routing.cli import main
from test_readme_trim import without_v1_1023  # v1.1023 (row OUT4b)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
TODAY = date(2026, 1, 2)
STRONG, CHEAP, WEAK = "fiction/a-strong", "fiction/b-cheap", "fiction/c-weak"


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args, today=TODAY)
    return code, out.getvalue(), err.getvalue()


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def rows(model, right, items):
    return [{"task": "t", "model": model, "item": f"q{i}", "correct": i in right} for i in items]


def run_rows(k):
    """Run k's 120 labeled rows: 40 items from q(40k), the cheap route right on all but the first 10, the strong one
    on all but the first, the weak one on the first 3 (tests/test_promote_cli.py's win_rows on items moved by 40k)."""
    base = 40 * k
    items = range(base, base + 40)
    return (rows(CHEAP, set(range(base + 10, base + 40)), items) + rows(STRONG, set(range(base + 1, base + 40)), items)
            + rows(WEAK, {base, base + 1, base + 2}, items))


@pytest.fixture
def rotated(tmp_path):
    """The probe's rotation: two calibrate runs append to FILE, FILE is moved to FILE.1, a third run makes FILE anew;
    also one file holding both files' bytes, the older first, and the three results files' hashes."""
    models = [{"id": m, "family": m.split("-")[1], "price_in": pin, "price_out": pout,
               "context_window": 100000, "source": "https://example.org/prices"}
              for m, pin, pout in ((STRONG, 10.0, 20.0), (CHEAP, 1.0, 2.0), (WEAK, 0.5, 1.0))]
    (tmp_path / "models.json").write_text(json.dumps(
        {"version": "1", "as_of": "2026-01-01", "currency": "USD", "models": models}))
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [
        {"name": "t", "bar": 0.5, "min_samples": 10, "expected_input_tokens": 1000, "expected_output_tokens": 100}]}))
    older, newer = tmp_path / "outcomes.jsonl.1", tmp_path / "outcomes.jsonl"
    for k in range(3):
        results = tmp_path / f"results{k}.jsonl"
        write_jsonl(results, run_rows(k))
        code, out, err = run(["calibrate", "--results", str(results), "--stats", str(tmp_path / "stats.json"),
                              "--outcomes", str(newer)])
        assert (code, err) == (0, "")
        if k == 1:
            newer.rename(older)
    assert len(older.read_bytes().splitlines()) == 240 and len(newer.read_bytes().splitlines()) == 120
    whole = tmp_path / "whole.jsonl"
    whole.write_bytes(older.read_bytes() + newer.read_bytes())
    hashes = [hashlib.sha256((tmp_path / f"results{k}.jsonl").read_bytes()).hexdigest() for k in range(3)]
    return tmp_path, older, newer, whole, hashes


def promote(tmp_path, *files, extra=()):
    words = ["promote", "--task", "t", "--challenger", STRONG, "--margin", "0.02",
             "--registry", str(tmp_path / "models.json"), "--tasks", str(tmp_path / "tasks.json"),
             "--stats", str(tmp_path / "stats.json"), "--priors", str(tmp_path / "none.json"), "--json", *extra]
    for path in files:
        words += ["--outcomes", str(path)]
    return run(words)


def action_of(command, option):
    [sub] = [a for a in cli._build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    [action] = [a for a in sub.choices[command]._actions if option in a.option_strings]
    return action


# --- the rotation -------------------------------------------------------------------------------------------------

def test_the_rotation_pairs_a_hash_only_the_older_file_holds_as_one_file_holding_both_does(rotated):
    tmp_path, older, newer, whole, hashes = rotated
    for digest in hashes:   # two only the older file holds, one only the newer
        code, out, err = promote(tmp_path, older, newer, extra=["--dataset-sha256", digest])
        assert (code, err) == (0, "")
        assert (code, out, err) == promote(tmp_path, whole, extra=["--dataset-sha256", digest])
        data = json.loads(out)
        assert (data["dataset_sha256"], data["current"], data["challenger"], data["pairs"]) == (digest, CHEAP, STRONG, 40)
    # FILE alone, as to v1.1021 the one FILE promote could read: v1.603's line for the older file's hashes
    code, out, err = promote(tmp_path, newer, extra=["--dataset-sha256", hashes[0]])
    assert (code, out) == (2, "")
    assert err.splitlines() == [f"error: route '{CHEAP}' has no outcome on task 't' with dataset_sha256 {hashes[0]}"]


def test_with_no_hash_given_the_files_hashes_are_named_as_one_file_names_them(rotated):
    tmp_path, older, newer, whole, hashes = rotated
    got = promote(tmp_path, older, newer)
    assert got == promote(tmp_path, whole)
    assert got[:2] == (2, "")
    assert got[2].splitlines() == [f"error: the outcomes of '{CHEAP}' and '{STRONG}' on task 't' carry 3 dataset "
                                   f"hashes ({', '.join(sorted(hashes))}); name one with dataset_sha256"]


def test_a_gzip_older_file_is_read_as_its_plain_twin(rotated):
    tmp_path, older, newer, whole, hashes = rotated
    packed = tmp_path / "outcomes.jsonl.2.gz"
    packed.write_bytes(gzip.compress(older.read_bytes()))
    assert packed.read_bytes()[:2] == b"\x1f\x8b"
    for digest in hashes:
        got = promote(tmp_path, packed, newer, extra=["--dataset-sha256", digest])
        assert got[0] == 0 and got == promote(tmp_path, whole, extra=["--dataset-sha256", digest])


def test_a_hash_split_over_two_files_pairs_as_one_in_either_order(rotated):
    tmp_path, older, newer, whole, hashes = rotated
    lines = newer.read_bytes().splitlines(keepends=True)
    first, second = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    first.write_bytes(b"".join(lines[:50]))   # the cheap route's 40 records and the strong one's first 10
    second.write_bytes(b"".join(lines[50:]))
    once = promote(tmp_path, newer)
    assert once[0] == 0 and json.loads(once[1])["pairs"] == 40 and json.loads(once[1])["dataset_sha256"] == hashes[2]
    assert promote(tmp_path, first, second) == once
    assert promote(tmp_path, second, first) == once


def test_one_file_given_twice_pairs_as_once_and_two_files_that_disagree_are_refused(rotated):
    tmp_path, older, newer, whole, hashes = rotated
    once = promote(tmp_path, newer)
    assert once[0] == 0 and promote(tmp_path, newer, newer) == once
    record = json.loads(newer.read_text(encoding="utf-8").splitlines()[0])
    other = tmp_path / "other.jsonl"
    other.write_text(json.dumps(dict(record, correct=not record["correct"])) + "\n", encoding="utf-8")
    code, out, err = promote(tmp_path, newer, other)
    assert (code, out) == (2, "")
    assert err.splitlines() == [f"error: route {record['route']!r} has conflicting outcomes for item "
                                f"{record['item']!r} on task 't'"]


# --- each file's rules ----------------------------------------------------------------------------------------------

def test_a_cut_last_line_in_the_older_file_is_refused_naming_its_line(rotated):
    tmp_path, older, newer, whole, hashes = rotated
    cut = tmp_path / "cut.jsonl.1"
    cut.write_bytes(older.read_bytes() + b'{"task": "t", "rou')
    with pytest.raises(ValueError) as caught:
        load_records(cut)
    assert str(caught.value).startswith(f"{cut}:241: ")
    code, out, err = promote(tmp_path, cut, newer, extra=["--dataset-sha256", hashes[2]])
    assert (code, out) == (2, "")
    assert err.splitlines() == [f"error: {caught.value}"]


def test_the_first_bad_file_given_ends_the_run_before_a_later_file_is_read(rotated):
    # review iter-983 nit 1: a cut line in the first file given beside a second that is missing gives the first
    # file's line, so the files are read in the order given and the first error ends the run
    tmp_path, older, newer, whole, hashes = rotated
    cut = tmp_path / "cut.jsonl.1"
    cut.write_bytes(newer.read_bytes() + b'{"task": "t", "rou')
    with pytest.raises(ValueError) as caught:
        load_records(cut)
    assert str(caught.value).startswith(f"{cut}:121: ")
    missing = tmp_path / "missing.jsonl"
    code, out, err = promote(tmp_path, cut, missing)
    assert (code, out, err.splitlines()) == (2, "", [f"error: {caught.value}"])
    code, out, err = promote(tmp_path, missing, cut)   # the other order: the missing file's line
    assert (code, out, err.splitlines()) == (2, "", [f"error: [Errno 2] No such file or directory: '{missing}'"])
    assert not missing.exists()


def test_a_bad_record_is_named_by_its_file_and_line_with_one_file_or_more(rotated):
    # named test_a_bad_record_is_named_by_its_file_when_more_than_one_is_given until v1.1030 (row OUT5), which names
    # the file and the record's line with one FILE too, where v1.1029 gave one FILE v1.603's `error: outcome record 3
    # has no 'correct'` and more than one `error: FILE: outcome record 3 has no 'correct'`
    tmp_path, older, newer, whole, hashes = rotated
    records = [json.loads(line) for line in newer.read_text(encoding="utf-8").splitlines()[:3]]
    del records[2]["correct"]
    bad = tmp_path / "bad.jsonl"
    write_jsonl(bad, records)
    code, out, err = promote(tmp_path, bad)   # one FILE: from v1.1030 its name and the record's line
    assert (code, out, err.splitlines()) == (2, "", [f"error: {bad}:3: outcome record has no 'correct'"])
    code, out, err = promote(tmp_path, older, bad)   # its third record, the stream's 243rd
    assert (code, out, err.splitlines()) == (2, "", [f"error: {bad}:3: outcome record has no 'correct'"])


def test_promote_s_outcomes_repeats_and_the_others_stay_one_value():
    assert isinstance(action_of("promote", "--outcomes"), argparse._AppendAction)
    for command in ("calibrate", "evaluate"):
        assert type(action_of(command, "--outcomes")) is cli._StoreOnce
    code, out, err = run(["promote", "--workflow", "w", "--challenger", "s=r", "--margin", "0.1",
                          "--outcomes", "x.jsonl", "--outcomes", "y.jsonl"])
    assert (code, out, err.splitlines()) == (2, "", ["error: --workflow pairs whole runs, so it takes no --outcomes"])


# --- the spec, CHANGELOG, Status and help lines -------------------------------------------------------------------

STARTS = [
    "- v1.1022 outcomes files (row OUT4, SCOUT iter 980; 10 v1.603, v1.1020): to v1.1021 `promote --outcomes FILE` "
    "took one FILE, ",
    "  - v1.1022 each file's rules: `load_records`' own, file by file. ",
    "  - v1.1022 a bad record named: with more than one FILE, ",
    "  - v1.1022 what stays one value: `promote --workflow` refuses `--outcomes`, ",
    "  - v1.1022 limits: no output line names the files, ",
    "  - v1.1022 earlier words and unchanged: ",
    "  - v1.1022 code and tests: `promote`'s `--outcomes` (model_routing/cli.py) is `action=\"append\"`; ",
]
CLAUSE = ("v1.1022, spec, code and tests: `promote --outcomes FILE` is given once per file and reads the files in the "
          "order given as one stream, so the files of a rotated outcomes file pair as the one file they were (row OUT4)")
LINE = ("- v1.1022 (2026-12-18): spec, code and tests (10, row OUT4, SCOUT iter 980). `promote --outcomes FILE` is given "
        "once per file and reads the files in the order given, each by `load_records`, as one stream of outcome records, "
        "so the files of a rotated outcomes file (`FILE.1`, `FILE.2.gz`, FILE) pair as the one file they were, where "
        "v1.1021 took one FILE and refused a second by v1.1020's line. One FILE given once, `evaluate --outcomes`, "
        "`calibrate --outcomes` and every README transcript and evidence file are unchanged.")


def test_design_10_holds_the_items_after_v1_1020_s():
    # named test_design_10_holds_the_items_after_v1_1020_s_and_before_section_11 until v1.1028 (row ARGS2), whose
    # items follow them
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, line in enumerate(lines) if line.startswith(STARTS[0])]
    for k, start in enumerate(STARTS):
        assert lines[at + k].startswith(start), k
        assert lines[at + k].isascii() and not any(d in lines[at + k] for d in NO_DASH)
    assert lines[at - 1].startswith("  - v1.1020 unchanged: every command line that gives each single-value option ")
    assert lines[at + len(STARTS)].startswith("- v1.1030 a bad record's file and line (row OUT5, ")  # from v1.1030
    text = "\n".join(lines[at:at + len(STARTS)])
    for words in ("each FILE is read in the order given by `load_records` (8.2)", "(8.2 v1.966)", "(8.2 v1.952)",
                  "(v1.1017)", "`error: FILE: outcome record N ...`", "`error: outcome record N ...`",
                  "a FILE given twice reads its records twice, which pairs as once", "(row OUT4b)",
                  "tests/test_promote_outcomes_rotated_v1_1022.py"):
        assert text.count(words) == 1, words


def test_the_changelog_holds_v1_1022_and_its_clause_has_left_the_status_line():
    # test_the_changelog_holds_v1_1022_and_its_clause_ends_the_status_line until v1.1027 (row CAL10a), whose
    # clause pushed v1.1022's off
    # named test_the_changelog_line_ends_the_file_and_the_status_line_leads_with_v1_1022 until v1.1023 (row
    # OUT4b), whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1022_and_its_clause_comes_second_in_the_status_line until v1.1026 (row
    # CAL10d), whose clause pushed v1.1021's off, so v1.1022's is the line's last
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-179] == LINE and len(LINE.encode("utf-8")) <= 600 and LINE.isascii()
    assert changelog[-180].startswith("- v1.1021 (2026-12-18): ")
    assert changelog[-178].startswith("- v1.1023 (2026-12-18): ")  # from v1.1023 (row OUT4b)
    assert not any(d in LINE for d in NO_DASH)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1022, " not in status and "(row OUT4)" not in status  # from v1.1027
    assert status.count("; v1.") == 4 and status.endswith("(row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029 (row CAL10e)
    assert "; v1.1023, " not in status and "(row OUT4b)" not in status  # from v1.1028 (row ARGS2)
    assert "; v1.1021, " not in status and "(row OUT3)" not in status  # from v1.1026 (row CAL10d)
    assert "; v1.1020, " not in status and "(row ARGS1)" not in status  # from v1.1025 (row CAL10c)
    assert "; v1.1019, " not in status and "(row CAL9d)" not in status  # from v1.1024 (row CAL10b)
    assert "; v1.1017, " not in status and "(row CAL10)" not in status


def test_readme_names_the_repeat_from_v1_1023_and_the_help_names_it():
    # named test_readme_is_unchanged_and_the_help_names_the_repeat until v1.1023 (row OUT4b), whose `promote`
    # paragraph names the repeat (tests/test_readme_promote_rotated_v1_1023.py); v1.1022's README did not
    readme = README.read_text(encoding="utf-8")
    assert "Give `--outcomes` once per file" not in without_v1_1023(readme)
    assert readme.count("Give `--outcomes` once per file") == 1
    assert action_of("promote", "--outcomes").help == ("an outcomes file calibrate --outcomes appends to; give "
                                                     "--outcomes once per file to read the files of a rotated "
                                                     "one together")
