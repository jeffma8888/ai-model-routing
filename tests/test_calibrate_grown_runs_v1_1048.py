"""DESIGN 10 v1.1048 (row CAL5a, review iter-951 note g): a grown results file of run lines, named.

v1.999's tests item names no results file of run lines: every case it lists grows a file of trial rows, so a
`calibrate` that merged the run lines of every row and the trial rows after the merged prefix alone passed them.
v1.1048's tests item names the test tests/test_calibrate_workflows.py gains, which grows that file's results by six
run lines and calibrates it again with `--workflows`, each combination then holding the runs of the whole file
counted once. Docs and tests: no library change.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
WORKFLOWS = ROOT / "tests" / "test_calibrate_workflows.py"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"

TEN = ("  - v1.1048 tests (row CAL5a, review iter-951 note g; 10 v1.999, v1.723): v1.999's tests item names no "
       "results file of run lines: each file its cases grow holds trial rows alone, so a `calibrate` that merged "
       "the run lines of every row and the trial rows after line K alone passed them, where v1.999 check says no "
       "row of lines 1 to K counts a trial or a run again; it is left as it is, and this item gives the test that "
       "pins the runs. `test_a_results_file_grown_by_run_lines_merges_the_runs_after_the_merged_prefix_once` "
       "(tests/test_calibrate_workflows.py) calibrates that file's 13 rows, one trial row and 12 run lines of "
       "workflow `review`, with `--workflows FILE`, appends 6 run lines, 4 of `draft=v/cheap, check=v/strong`, 3 "
       "of them correct, and 2 of `draft=v/strong, check=v/strong`, both correct, and runs the same command again. "
       "It exits 0; the stats file's combinations hold 9 of 10 runs at a cost of 1.25 and 7 of 8 at 3.0, the runs "
       "of the file's 19 rows each counted once, as `calibrate_from_results` of the whole file gives them, and the "
       "trial row is still 1 of 1; stdout is that of a run on the same 19 rows into a new stats file, that file's "
       "name replaced by STATS, with v1.999's line after `wrote STATS`, `merged RESULTS from line 14: lines 1 to "
       "13, its first N bytes, are merged already (results sha256 HEX)`, HEX the first run's digest; and the stats "
       "file is that run's but for its `results_sha256` list, which holds the first run's digest before the whole "
       "file's. A `calibrate` that took the run lines of lines 1 to 13 again gives 15 of 16 and 12 of 14 and fails "
       "it. Unchanged: every function, check, message, exit code and output, so every README transcript and "
       "evidence file; v1.999's items; `model_routing.__all__`. tests/test_calibrate_grown_runs_v1_1048.py pins "
       "this item, after v1.999's tests item and before v1.1001's lock item, and the CHANGELOG and Status lines; "
       "tests/test_calibrate_grown_v1_999.py and tests/test_calibrate_lock_v1_1001.py read it between their items.")
LINE = ("- v1.1048 (2026-12-19): docs and tests (10, row CAL5a, review iter-951 note g). A test grows "
        "tests/test_calibrate_workflows.py's results file by run lines and runs `calibrate --workflows` on it "
        "again, so each combination holds the runs of the whole file counted once and stdout ends with v1.999's "
        "merged line, where every v1.999 test grew a file of trial rows and a `calibrate` that merged the run "
        "lines of the merged part again passed them; DESIGN 10 names the test. No function, message or output "
        "changes.")
CLAUSE = ("v1.1048, docs and tests: a test grows a results file by run lines and calibrates it again with "
          "`--workflows`, each combination holding the runs of the whole file counted once, where a `calibrate` "
          "that counted the merged part's runs again passed every v1.999 test (row CAL5a)")


def test_the_10_item_follows_v1_999_s_tests_item_and_comes_before_v1_1001_s():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x == TEN]
    assert lines[at - 1].startswith("  - v1.999 tests (tests/test_calibrate_grown_v1_999.py): ")
    assert lines[at + 1].startswith("  - v1.1001 lock (row CAL6, SCOUT iter 950; 10 v1.999, 4.3 v1.1000): ")
    assert text.count(TEN) == 1
    assert TEN.isascii() and not any(d in TEN for d in NO_DASH) and len(TEN.encode("utf-8")) <= 6000


def test_the_10_item_names_what_the_workflows_file_holds():
    workflows = WORKFLOWS.read_text(encoding="utf-8")
    name = "test_a_results_file_grown_by_run_lines_merges_the_runs_after_the_merged_prefix_once"
    assert f"`{name}`" in TEN and workflows.count(f"\ndef {name}(d):\n") == 1
    grown = ("GROWN = [line(CHEAP, n != 0, 0.125) for n in range(4)] + "
             "[line(STRONG, True, 0.375) for _ in range(2)]\n")
    assert workflows.count("\n" + grown) == 1
    for words in ("9 of 10 runs at a cost of 1.25 and 7 of 8 at 3.0", "the trial row is still 1 of 1",
                  "`merged RESULTS from line 14: lines 1 to 13, its first N bytes, are merged already",
                  "15 of 16 and 12 of 14"):
        assert TEN.count(words) == 1, words
    for pin in ("(9, 10, 1.25)", "(7, 8, 3.0)", "from line 14: lines 1 to 13, its first ",
                "draft=v/cheap, check=v/strong   9          10      0.5958          0.125000",
                "draft=v/strong, check=v/strong  7          8       0.5291          0.375000"):
        assert workflows.count(pin) == 1, pin
    # v1.999's tests item is left as it is
    assert DESIGN.read_text(encoding="utf-8").count(
        "  - v1.999 tests (tests/test_calibrate_grown_v1_999.py): the example's second run giving 46 of 50, ") == 1


def test_the_changelog_holds_v1_1048_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1048_and_the_status_line_leads_with_it until v1.1049 (row ARGS5),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1048_and_its_clause_comes_second_in_the_status_line until v1.1052 (row ARGS5a),
    # whose clause made v1.1048's the line's last, and
    # test_the_changelog_holds_v1_1048_and_its_clause_ends_the_status_line until v1.1053 (row ARGS5b),
    # whose clause pushed v1.1048's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-153] == LINE
    assert changelog[-154].startswith("- v1.1047 (2026-12-19): ")
    assert changelog[-152].startswith("- v1.1049 (2026-12-19): ")  # from v1.1049 (row ARGS5)
    assert sum(x.startswith("- v1.1048 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1048, " not in status and "(row CAL5a)" not in status  # from v1.1053 (row ARGS5b)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1043, " not in status and "(row ARGS4)" not in status
    assert "; v1.1044, " not in status and "(row ARGS4a)" not in status  # from v1.1049 (row ARGS5)
    assert "; v1.1047, " not in status and "(row ARGS3b)" not in status  # from v1.1052 (row ARGS5a)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
