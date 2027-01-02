"""DESIGN 10 v1.995 (row CAL3b, review iter-945 should-fix 1 and nit 3): `calibrate --outcomes FILE` compares a
FILE and a stats file neither of which exists by their folders and names.

To v1.994 such a pair was compared by its resolved paths alone, since `os.path.samefile` reads only paths that exist,
so on a volume that folds case `--stats stats.json --outcomes STATS.JSON` passed both comparisons and the run
appended its outcome lines to the stats file it had just saved, exit 0. From v1.995 v1.602's comparison also refuses
FILE when neither path exists, their folders are one folder and their names match by Unicode canonical caseless
matching, with v1.602's line. Committed ahead of the code (v1.995 red commit).

From v1.996 (row CAL4) v1.996's CHANGELOG line follows v1.995's, its Status clause leads and its sub-bullets
follow v1.995's in 10's calibrate bullet, so the Status test says v1.995's clause comes second and the spec test
reads v1.996's first sub-bullet after v1.995's tests.

From v1.1098 (row CAL3c, review iter-946 should-fix 1 and 2) v1.995's tests sub-bullet names the folder test, the one
here that a comparison of the two folders by their resolved text fails, and the test of the pair once the stats file
is written goes on to calibrate another results file with that FILE, refused with v1.602's line and the folder's bytes
unchanged, so v1.995 check's last sentence has a run here; ITEMS take the sub-bullet's v1.1098 sentence.
"""

import ast
import os
import unicodedata
from pathlib import Path

import pytest

from model_routing import Stats
from test_cli_gzip_outcomes_v1_968 import CLI, RESULTS, jsonl, run, snapshot
from test_cli_gzip_outcomes_v1_969 import outcomes_block

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
NFC = unicodedata.normalize("NFC", "caf\u00e9.json")
NFD = unicodedata.normalize("NFD", NFC)


def calibrate(results, stats, outcomes):
    return run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)])


def names_results_or_stats(path):
    return f"error: --outcomes {path} names the results or the stats file\n"


def folds_case(folder):
    """True when the volume under ``folder`` reads ``X`` and ``x`` as one file, by a probe it removes."""
    probe = folder / "probe"
    probe.mkdir()
    (probe / "X").write_bytes(b"")
    try:
        return (probe / "x").exists() and os.path.samefile(probe / "X", probe / "x")
    finally:
        (probe / "X").unlink()
        probe.rmdir()


def results_in(folder):
    results = folder / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    return results


# --- a folded name of a stats file not yet written is refused, on any volume ------------------------------------

@pytest.mark.parametrize("stats_name, outcomes_name", [
    ("stats.json", "STATS.JSON"),
    ("Stats.Json", "stats.json"),
    (NFC, NFD),
    (NFD, NFC),
    (NFC, NFD.upper()),
], ids=["upper", "mixed", "nfd", "nfc", "nfd-upper"])
def test_a_folded_name_of_a_stats_file_not_yet_written_is_refused(tmp_path, stats_name, outcomes_name):
    results = results_in(tmp_path)
    before = snapshot(tmp_path)
    outcomes = tmp_path / outcomes_name
    code, out, err = calibrate(results, tmp_path / stats_name, outcomes)
    assert (code, out, err) == (2, "", names_results_or_stats(outcomes))
    assert snapshot(tmp_path) == before and [p.name for p in tmp_path.iterdir()] == ["results.jsonl"]


def test_a_folded_name_through_another_spelling_of_its_folder_is_refused(tmp_path):
    (tmp_path / "sub").mkdir()
    results = results_in(tmp_path)
    before = snapshot(tmp_path)
    outcomes = tmp_path / "sub" / ".." / "STATS.JSON"
    code, out, err = calibrate(results, tmp_path / "stats.json", outcomes)
    assert (code, out, err) == (2, "", names_results_or_stats(outcomes))
    assert snapshot(tmp_path) == before and sorted(p.name for p in tmp_path.iterdir()) == ["results.jsonl", "sub"]


# --- on a volume that folds case, the pair is one file once written -------------------------------------------

def test_on_a_volume_that_folds_case_the_pair_is_one_file_once_the_stats_file_is_written(tmp_path):
    if not folds_case(tmp_path):
        pytest.skip("the volume tells case apart")
    from model_routing.cli import _same_file
    results = results_in(tmp_path)
    stats, outcomes = tmp_path / "stats.json", tmp_path / "STATS.JSON"
    assert not _same_file(outcomes, results, stats)  # neither exists, so v1.994's check cannot tell
    assert calibrate(results, stats, outcomes) == (2, "", names_results_or_stats(outcomes))
    assert not stats.exists() and not outcomes.exists()
    assert run(["calibrate", "--results", str(results), "--stats", str(stats)])[0] == 0
    assert os.path.samefile(stats, outcomes)  # one file, the one v1.994 appended outcome lines to
    assert Stats.load(stats).items() == Stats.load(outcomes).items()
    # from v1.1098 (row CAL3c, review iter-946 should-fix 2): the stats file written, the pair is left to v1.994's
    # os.path.samefile (v1.995 check's last sentence), which refuses another results file's run with that FILE
    more = tmp_path / "more.jsonl"
    more.write_bytes(jsonl(RESULTS[:4]))  # another results file, so v1.990's record check is not what refuses it
    before = snapshot(tmp_path)
    assert _same_file(outcomes, more, stats) and not _same_file(outcomes, more)  # one file with the stats file alone
    assert calibrate(more, stats, outcomes) == (2, "", names_results_or_stats(outcomes))
    assert snapshot(tmp_path) == before


def test_on_a_volume_that_folds_case_a_folder_in_another_case_is_one_folder(tmp_path):
    if not folds_case(tmp_path):
        pytest.skip("the volume tells case apart")
    (tmp_path / "Run").mkdir()
    results = results_in(tmp_path)
    before = snapshot(tmp_path)
    outcomes = tmp_path / "run" / "STATS.JSON"
    code, out, err = calibrate(results, tmp_path / "Run" / "stats.json", outcomes)
    assert (code, out, err) == (2, "", names_results_or_stats(outcomes))
    assert snapshot(tmp_path) == before and list((tmp_path / "Run").iterdir()) == []


# --- what v1.994 appended to and still does --------------------------------------------------------------------

def test_on_a_volume_that_tells_case_apart_a_pair_of_which_one_exists_is_appended_to(tmp_path):
    if folds_case(tmp_path):
        pytest.skip("the volume folds case")
    first = tmp_path / "first.jsonl"
    first.write_bytes(jsonl(RESULTS[:4]))
    stats = tmp_path / "stats.json"
    assert run(["calibrate", "--results", str(first), "--stats", str(stats)])[0] == 0
    results = results_in(tmp_path)  # another digest, so v1.990's check does not refuse it
    code, out, err = calibrate(results, stats, tmp_path / "STATS.JSON")  # the stats file exists
    assert (code, err) == (0, "") and (tmp_path / "STATS.JSON").read_bytes()
    Stats.load(stats)
    other = tmp_path / "other"
    other.mkdir()
    (other / "STATS.JSON").write_bytes(b"")  # FILE exists, the stats file does not
    code, out, err = calibrate(results_in(other), other / "stats.json", other / "STATS.JSON")
    assert (code, err) == (0, "") and (other / "STATS.JSON").read_bytes()
    Stats.load(other / "stats.json")


@pytest.mark.parametrize("where", ["out/STATS.JSON", "stats.jsonl"])
def test_a_file_in_another_folder_or_of_another_name_is_appended_to(tmp_path, where):
    (tmp_path / "out").mkdir()
    results = results_in(tmp_path)
    outcomes = tmp_path / where
    code, out, err = calibrate(results, tmp_path / "stats.json", outcomes)
    assert (code, err) == (0, "")
    assert out.split("\n")[-2].startswith(f"appended {len(RESULTS)} outcomes to {outcomes}, dataset_sha256 ")
    Stats.load(tmp_path / "stats.json")


# --- the helpers -----------------------------------------------------------------------------------------------

def test_folded_name_needs_both_missing_one_folder_and_one_caseless_name(tmp_path):
    from model_routing.cli import _folded_name
    (tmp_path / "sub").mkdir()
    stats = tmp_path / "stats.json"
    assert _folded_name(tmp_path / "STATS.JSON", stats) and _folded_name(stats, tmp_path / "STATS.JSON")
    assert _folded_name(tmp_path / NFD, tmp_path / NFC) and _folded_name(stats, stats)
    assert _folded_name(tmp_path / "sub" / ".." / "Stats.json", stats)
    assert not _folded_name(tmp_path / "sub" / "STATS.JSON", stats)  # another folder
    assert not _folded_name(tmp_path / "stats.jsonl", stats)  # another name
    assert not _folded_name(tmp_path / "none" / "STATS.JSON", tmp_path / "none" / "stats.json")  # no folder
    (tmp_path / "other.json").write_bytes(b"")
    assert not _folded_name(tmp_path / "OTHER.JSON", tmp_path / "other.json")  # one exists: left to _same_file


def test_caseless_is_unicode_canonical_caseless_matching():
    from model_routing.cli import _caseless
    assert _caseless("STATS.JSON") == _caseless("stats.json") == "stats.json"
    assert _caseless(NFC) == _caseless(NFD) == _caseless(NFD.upper()) == "cafe\u0301.json"
    assert _caseless("stra\u00dfe") == _caseless("STRASSE")  # the sharp s, v1.995's stated limit
    assert _caseless("stats.json") != _caseless("stats.jsonl")


def test_v1_602s_comparison_gains_folded_name_after_same_file():
    body = outcomes_block()
    texts = [ast.unparse(n.test) for n in body if isinstance(n, ast.If)]
    [results] = [x for x in texts if "_resolved(args.results)" in x]
    assert results == ("_resolved(outcomes_path) in (_resolved(args.results), _resolved(stats_path)) or "
                       "_same_file(outcomes_path, Path(args.results), stats_path) or "
                       "_folded_stats(outcomes_path, stats_path)")  # from v1.1061 (row SAME3), _folded_name
    # as 3.14 runs it, by _folded_stats (review iter-1036 must-fix 1)
    tree = ast.parse(CLI.read_text(encoding="utf-8"))
    [caseless] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_caseless"]
    assert ast.unparse(caseless.body[-1]) == ("return unicodedata.normalize('NFD', "
                                              "unicodedata.normalize('NFD', name).casefold())")


def test_two_files_have_two_st_ino_values_on_the_test_volume(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"x")
    b.write_bytes(b"x")
    assert os.stat(a).st_ino != os.stat(b).st_ino and not os.path.samefile(a, b)


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

V1_1098 = " From v1.1098 (row CAL3c, review iter-946 should-fix 1 and 2) it names, on a volume that folds case, a FILE whose folder is spelled in another case than the stats file's (`run/STATS.JSON` beside `Run/stats.json`, neither written) refused with v1.602's line and that folder left empty, a test there since v1.995 and the one of the file that fails if the comparison reads the two folders by their resolved text instead of `os.path.samefile`; and the test of the pair once the stats file is written goes on to calibrate another results file with that FILE, refused with v1.602's line by v1.994's `os.path.samefile`, nothing on stdout and the folder's bytes unchanged, so v1.995 check's last sentence has a run in this file, as v1.1072's stats case has one (tests/test_calibrate_folded_same_file_v1_1072.py)."
ITEMS = [
    "  - v1.995 folded name (row CAL3b, review iter-945 should-fix 1 and nit 3; 10 v1.602 and v1.994): to v1.994 a FILE and a stats file neither of which existed were compared by their resolved paths alone, since `os.path.samefile` reads only paths that exist, so on a volume that folds case or Unicode normal form, as one common desktop system's default volume folds case, `--stats stats.json --outcomes STATS.JSON` passed both comparisons: the run exited 0, saved the stats file and appended its outcome lines to it under the other name, so the stats file was no JSON object that `Stats.load` reads.",
    "  - v1.995 check: v1.602's comparison also refuses FILE when neither FILE nor the stats file exists, their folders once resolved are one folder by `os.path.samefile`, and their names once resolved are equal by Unicode canonical caseless matching (`NFD(casefold(NFD(name)))`, by `unicodedata.normalize` and `str.casefold`), exit 2 with v1.602's line, `error: --outcomes FILE names the results or the stats file`, at v1.994's place, so before v1.723's workflows check, with nothing on stdout and no file created. The check does not ask the volume whether it folds, which no standard-library call answers, so on a volume that tells such names apart the pair, two files there, is refused all the same. A pair of which one exists is left to v1.994's `os.path.samefile`, which the volume answers: where it folds, the other name then exists too and is one file with it.",
    "  - v1.995 limits: Unicode's caseless matching is close to a volume's folding but not the same (`str.casefold` folds the sharp s to `ss`, which a volume need not), so a pair a volume keeps apart may be refused, and a pair a volume folds by a table of its own that Unicode's does not match still passes, as at v1.994. `os.path.samefile` compares `st_ino` and `st_dev` (`os.path.samestat`), so on a volume that reports one `st_ino` for every file two files would read as one and FILE would be refused with v1.602's or v1.723's line, never appended to the wrong file; on the volumes the tests run on two files have two `st_ino` values (review iter-945 nit 3)."
    " From v1.1061 a FILE or a stats file whose name is too long, which 3.10 to 3.13's `Path.exists` cannot ask, gets one line and one order of checks on every Python version CI runs, by v1.1061 below (restated at v1.1061, row SAME3).",  # from v1.1061 (row SAME3)
    "  - v1.995 unchanged: every FILE v1.994 refused is refused with the same line; a FILE in another folder, one whose name differs from the stats file's by more than caseless matching, and every pair of which one exists are compared as at v1.994; the results and workflows comparisons are v1.994's, since both files exist when compared; every message and output, so every README transcript and evidence file; `model_routing.__all__`.",
    '  - v1.995 code: `_cmd_calibrate` (model_routing/cli.py) adds `_folded_name(FILE, stats)` to v1.602\'s comparison after v1.994\'s `_same_file`; `_folded_name(path, other)` is true when neither path exists, `_same_file` finds their resolved folders one folder, and `_caseless` gives their resolved names one value, where `_caseless(name)` is `unicodedata.normalize("NFD", unicodedata.normalize("NFD", name).casefold())`; v1.994\'s check sentence on a pair `os.stat` cannot read names v1.995\'s check; no other function changes.',
    "  - v1.995 tests (tests/test_calibrate_fold_v1_995.py): a FILE naming a stats file not yet written in another case, in another Unicode normal form, in both, and through another spelling of its folder refused with v1.602's line, nothing on stdout and no file created, on any volume; on a volume that folds case (skipped elsewhere), that pair no `_same_file` pair while neither exists and one file once the stats file is written; on a volume that tells case apart (skipped elsewhere), a case variant of an existing stats file, and a stats file not yet written beside an existing case-variant FILE, appended to with exit 0; a FILE of that name in another folder appended to; `_folded_name` and `_caseless` cases; the comparison's `ast.unparse` text; two files' two `st_ino` values on the test volume; and the spec, CHANGELOG and Status lines."
    + V1_1098,  # from v1.1098 (row CAL3c)
]
CHECK = 'A pair of paths `os.stat` cannot read, a missing FILE or a stats file not yet written say, is compared by its resolved paths alone, as at v1.993, and from v1.995 a FILE and a stats file neither of which exists by their folders and names too (v1.995 check).'
LINE = "- v1.995 (2026-12-16): spec, code and tests (10, row CAL3b, review iter-945 should-fix 1 and nit 3). `calibrate --outcomes FILE` also refuses FILE when neither it nor the stats file exists, their folders are one folder and their names match by Unicode canonical caseless matching, so a spelling a folding volume reads as the stats file is refused with v1.602's line, exit 2, no file created, where v1.994 appended outcome lines to the stats file with exit 0. Every message and output is v1.994's."
CLAUSE = 'v1.995, spec, code and tests: `calibrate --outcomes FILE` refuses a FILE that names a stats file not yet written by another case or Unicode normal form of its name in its folder, which a folding volume reads as one file, where v1.994 appended to the stats file with exit 0 (row CAL3b)'


def test_design_10_holds_v1_995_after_v1_994_under_calibrate():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.994 tests (tests/test_calibrate_same_file_v1_994.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.996 appendable (row CAL4, ")  # from v1.996, whose sub-bullets follow
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_v1_994s_check_sentence_names_v1_995s_check():
    text = DESIGN.read_text(encoding="utf-8")
    [line] = [x for x in text.split("\n") if x.startswith("  - v1.994 check: ")]
    assert line.endswith(" " + CHECK) and line.count("v1.995") == 2 and text.count(CHECK) == 1


def test_the_changelog_holds_v1_995_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_995_and_the_status_line_leads_with_it until v1.996 (row CAL4),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_995_and_its_clause_comes_second_in_the_status_line until v1.999 (row CAL5),
    # whose clause pushed v1.994's off, so v1.995's was the line's last, and
    # test_the_changelog_holds_v1_995_and_its_clause_ends_the_status_line until v1.1000 (row STATS1), whose
    # clause pushed v1.995's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-208] == LINE
    assert changelog[-209].startswith("- v1.994 (2026-12-16): ")
    assert sum(x.startswith("- v1.995 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert "; v1.995, " not in status and "(row CAL3b)" not in status and CLAUSE not in status  # from v1.1000
    assert "; v1.991, " not in status and "(row DOC109)" not in status  # from v1.996 (row CAL4)
    assert "; v1.990, " not in status and "(row CAL1)" not in status  # v1.995's clause pushed v1.990's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
