"""DESIGN 10 v1.1072 (row CAL3a, review iter-945 should-fix 2 and 3, nit 1): v1.994's same-file check, pinned where
its own tests did not reach.

From v1.994 `calibrate --outcomes FILE` refuses FILE when it and the results, stats or workflows file are one file by
`os.path.samefile`, which is more than a hard link: on a volume that folds case, `RESULTS.JSONL` beside an existing
`results.jsonl` is that file while its resolved path differs, so v1.993 appended its outcome lines there. v1.994's own
tests linked files by hard links alone, all on one device, so a comparison of `st_ino` alone would have passed them; the
call is pinned here by its text. A docs-and-tests version: the code is v1.994's, so there is no red commit.

From v1.1101 (row CAL3d, review iter-1049 should-fix 1 and nit 1) the folded-name test gains a case in another
Unicode normal form, as v1.994's check names one: a results file whose name holds U+00E9 in NFC, named as FILE in
NFD (`e` and U+0301), skipped unless that form then exists; and the spec test pins the restated tests sentence,
which names `_same_file`'s signature and loop pins too.
"""

import ast
import unicodedata
from pathlib import Path

import pytest

from model_routing.cli import _resolved, _same_file
from test_cli_gzip_outcomes_v1_968 import RESULTS, jsonl, run, snapshot

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "model_routing" / "cli.py"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
V1_994_TESTS = ROOT / "tests" / "test_calibrate_same_file_v1_994.py"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
WORKFLOWS = b'{"workflows": []}'
NFC = unicodedata.normalize("NFC", "r\u00e9sultats.jsonl")  # from v1.1101 (row CAL3d): U+00E9, one code point


def folded(lower):
    """``lower``'s name in upper case, the test skipped where the volume tells the two names apart."""
    upper = lower.with_name(lower.name.upper())
    if not upper.exists():
        pytest.skip("this volume tells names apart by case")
    return upper


def other_form(name):
    """``name``'s NFD form, ``e`` and U+0301 for its U+00E9, the test skipped where the volume tells the two names
    apart (v1.1101, row CAL3d)."""
    nfd = name.with_name(unicodedata.normalize("NFD", name.name))
    assert nfd.name != name.name and unicodedata.normalize("NFC", nfd.name) == name.name
    if not nfd.exists():
        pytest.skip("this volume tells names apart by Unicode normal form")
    return nfd


# --- a name the volume folds to an existing input is refused -------------------------------------------------------

@pytest.mark.parametrize("kind", ["results", "stats", "workflows", "normal-form"])  # normal-form from v1.1101
def test_a_file_the_volume_folds_to_an_existing_input_is_refused_and_no_file_changes(tmp_path, kind):
    results = tmp_path / (NFC if kind == "normal-form" else "results.jsonl")
    results.write_bytes(jsonl(RESULTS))
    args = ["calibrate", "--results", str(results), "--stats", str(tmp_path / "stats.json")]
    line = "names the results or the stats file"
    if kind in ("results", "normal-form"):
        lower = results
    elif kind == "stats":
        first = tmp_path / "first.jsonl"
        first.write_bytes(jsonl(RESULTS[:4]))
        assert run(["calibrate", "--results", str(first), "--stats", str(tmp_path / "stats.json")])[0] == 0
        lower = tmp_path / "stats.json"  # results.jsonl has another digest, so v1.990's check does not refuse it
    else:
        lower = tmp_path / "workflows.json"
        lower.write_bytes(WORKFLOWS)
        args += ["--workflows", str(lower)]
        line = "names the workflows file"
    upper = other_form(lower) if kind == "normal-form" else folded(lower)
    assert _resolved(upper) != _resolved(lower) and _same_file(upper, lower)  # v1.993's comparison saw two paths
    before = snapshot(tmp_path)
    code, out, err = run(args + ["--outcomes", str(upper)])
    assert (code, out, err) == (2, "", f"error: --outcomes {upper} {line}\n")
    assert snapshot(tmp_path) == before  # no file created or changed, the stats file not written where missing


# --- _same_file's one call ---------------------------------------------------------------------------------------

def test_same_files_one_call_is_os_path_samefile_of_the_path_and_each_other():
    tree = ast.parse(CLI.read_text(encoding="utf-8"))
    [fn] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_same_file"]
    assert ast.unparse(fn.args) == "path: Path, *others: Path"
    assert [ast.unparse(n) for n in ast.walk(fn) if isinstance(n, ast.Call)] == ["os.path.samefile(path, other)"]
    [loop] = [n for n in ast.walk(fn) if isinstance(n, ast.For)]
    assert (ast.unparse(loop.target), ast.unparse(loop.iter)) == ("other", "others")


# --- the spec, CHANGELOG and Status lines ------------------------------------------------------------------------

FOLD = (" One file by `os.path.samefile` is more than a hard link, so from v1.994 a FILE that a volume folding case "
        "or Unicode normal form reads as an existing results, stats or workflows file, `--outcomes RESULTS.JSONL` "
        "beside the results file `results.jsonl` say, is refused with that file's line too, where v1.993's two "
        "resolved paths differed and the run appended its outcome lines to that file (stated at v1.1072, row "
        "CAL3a, review iter-945 should-fix 2).")
COMPARISONS = ("the two comparisons' `ast.unparse` text, each resolved comparison followed by its `_same_file` "
               "call; ")
TESTS = (" From v1.1072 (row CAL3a, review iter-945 should-fix 2 and 3, nit 1), "
         "tests/test_calibrate_folded_same_file_v1_1072.py: on a volume that folds case or Unicode normal "
         "form (each case skipped where the volume tells the two names apart), a FILE in another case or "
         "Unicode normal form than an existing results, stats or workflows file refused with that file's "
         "line, nothing on stdout and every file's bytes unchanged, the normal form case a results file whose "
         "name holds U+00E9 in NFC named as FILE in NFD, `e` and U+0301; `_same_file`'s signature, `path: "
         "Path, *others: Path`, its loop, `for other in others`, and its one call, `os.path.samefile(path, "
         "other)`, each by its `ast.unparse` text, since a comparison of `st_ino` alone would pass every "
         "other test of this file and v1.994's, their files all being on one device; and the spec, CHANGELOG "
         "and Status lines (restated at v1.1101, row CAL3d, review iter-1049 should-fix 1 and nit 1, where it "
         "said in another case alone, though v1.994's check names a Unicode normal form too, and named the "
         "call but not the signature and loop pins).")
LINE = ("- v1.1072 (2026-12-21): docs and tests (10, row CAL3a, review iter-945 should-fix 2 and 3, nit 1). DESIGN "
        "10 v1.994's check says a FILE that a volume folding case or Unicode normal form reads as an existing "
        "results, stats or workflows file is refused with that file's line, as a hard link is, and its tests "
        "sub-bullet names the comparison pin; new tests pin that refusal on a volume that folds case and "
        "`_same_file`'s `os.path.samefile(path, other)` call by its text. No function, message or output changes, "
        "so no README transcript or evidence file changes.")
CLAUSE = ("v1.1072, docs and tests: DESIGN 10 v1.994's check says a FILE that a volume folding case reads as an "
          "existing results, stats or workflows file is refused with that file's line, as a hard link is, and "
          "tests pin that refusal and `_same_file`'s `os.path.samefile` call (row CAL3a)")


def test_v1_994s_check_says_a_folded_name_is_refused_and_its_tests_line_names_the_comparison_pin():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [check] = [x for x in lines if x.startswith("  - v1.994 check: ")]
    first = check.index(" with nothing on stdout and no file created or changed.") + len(
        " with nothing on stdout and no file created or changed.")
    assert check[first:].startswith(FOLD + " A pair of paths `os.stat` cannot read, ")
    [tests] = [x for x in lines if x.startswith("  - v1.994 tests (tests/test_calibrate_same_file_v1_994.py): ")]
    assert tests.count(COMPARISONS) == 1 and tests.endswith(TESTS)
    assert tests.index("; " + COMPARISONS + "and the spec, CHANGELOG and Status lines.") < tests.index(TESTS)
    assert "def test_each_resolved_comparison_gains_a_same_file_call():" in V1_994_TESTS.read_text(encoding="utf-8")
    for x in (check, tests):
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
    assert text.count(FOLD) == 1 and text.count(TESTS) == 1


def test_the_changelog_holds_v1_1072_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1072_and_the_status_line_leads_with_it until v1.1073 (row COUNT1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1072_and_its_clause_comes_second_in_the_status_line until v1.1076 (row MSG1),
    # whose clause made v1.1072's the line's last, and
    # test_the_changelog_holds_v1_1072_and_its_clause_ends_the_status_line until v1.1077 (row TAG2),
    # whose clause pushed v1.1072's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-129] == LINE
    assert changelog[-130].startswith("- v1.1071 (2026-12-21): ")
    assert changelog[-128].startswith("- v1.1073 (2026-12-22): ")  # from v1.1073 (row COUNT1)
    assert sum(x.startswith("- v1.1072 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1072, " not in status and "(row CAL3a)" not in status  # from v1.1077 (row TAG2)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1067, " not in status and "(row SAME4b)" not in status
    assert "; v1.1068, " not in status and "(row SAME4c)" not in status  # from v1.1073 (row COUNT1)
    assert "; v1.1071, " not in status and "(row NUM2)" not in status  # from v1.1076 (row MSG1)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
