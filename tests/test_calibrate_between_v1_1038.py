"""DESIGN 10 v1.1038 (row CAL6d, review iter-958 should-fix 1 and 2, nit 1): the hand-off tests named.

v1.1003's tests item was written before row CAL6c added to tests/test_calibrate_handoff_v1_1003.py the test of a
lock another run makes between a stopped run's two removals and the drop cases' load of the stats file. v1.1038's
tests item names them, and the third case that file gains, a lock made again in a new inode holding the run's own
text, which fails when `_drop_lock` loses its `(st_dev, st_ino)` comparison. Docs and tests: no library change.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
HANDOFF = ROOT / "tests" / "test_calibrate_handoff_v1_1003.py"
NO_DASH = ("\u2013", "\u2014")

TEN = ("  - v1.1038 tests (row CAL6d, review iter-958 should-fix 1 and 2, nit 1; 10 v1.1003): v1.1003's tests "
       'item was written before row CAL6c added to tests/test_calibrate_handoff_v1_1003.py, so it names '
       "neither the test of a LOCK another run makes between the run's two `_drop_lock` calls nor the drop "
       "cases' load of the stats file; it is left as it is, and this item gives what the file holds from "
       'v1.1038. `test_a_lock_another_run_makes_between_the_two_removals_is_left_by_the_second` runs '
       '`calibrate` in a child process whose `_drop_lock` wrapper, on its first call, has the real '
       "`_drop_lock` remove the run's LOCK, makes LOCK again and raises SIGTERM before it returns, so the "
       "run's `except _Stopped` calls `_drop_lock` a second time. In its three cases LOCK is made again in a "
       "new inode holding another run's text, in the run's own inode, kept by a hard link and renamed back, "
       'holding that text, as ext4 may give a freed inode to the next file made (row CAL6c), and, from '
       "v1.1038, in a new inode holding the run's own text, the wrapper's third argument; each run ends by "
       "SIGTERM with LOCK left byte for byte and the stats file holding both runs' trials, 36 of 40 each, "
       'with two results digests. In the first two cases the byte check alone leaves LOCK, so a `_drop_lock` '
       'without its `(st_dev, st_ino)` comparison passed them (review iter-958 should-fix 2); in the third '
       'only that comparison leaves it, so such a `_drop_lock` removes LOCK and the case fails. The drop '
       'cases, a SIGTERM as `_drop_lock` starts and just before its `os.unlink`, load the stats file after '
       'the stop and find both models at 36 of 40 with two results digests before a later run into it exits 0 '
       "(row CAL6c, review iter-956 nit 1). The wrapper takes another run's text from the test file's one "
       'definition (review iter-958 nit 1). Unchanged: every function, check, message, exit code and output, '
       "so every README transcript and evidence file; v1.1003's items; `model_routing.__all__`. "
       "tests/test_calibrate_between_v1_1038.py pins this item, after v1.1005's tests item and before "
       "v1.1006's changed-file item, and the CHANGELOG and Status lines; "
       'tests/test_calibrate_removal_words_v1_1005.py and tests/test_calibrate_changed_v1_1006.py read it '
       'between their items.')
LINE = ('- v1.1038 (2026-12-18): docs and tests (10, row CAL6d, review iter-958 should-fix 1 and 2, nit 1). '
        "DESIGN 10 names the hand-off file's test of a lock another run makes between a stopped `calibrate` "
        "run's two removals and the drop cases' load of the stats file, which v1.1003's tests item did not, "
        "and that test gains a case of a lock made again in a new inode holding the run's own text, which "
        'fails if `_drop_lock` loses its inode comparison. No function, message or output changes.')
CLAUSE = ('v1.1038, docs and tests: DESIGN 10 names the test of a lock made again between a stopped `calibrate` '
          "run's two removals, and a case of a new inode holding the run's own text pins `_drop_lock`'s inode "
          'comparison (row CAL6d)')


def test_the_10_item_follows_v1_1005_s_tests_item_and_comes_before_v1_1006_s():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x == TEN]
    assert lines[at - 1].startswith("  - v1.1005 tests (tests/test_calibrate_removal_words_v1_1005.py): ")
    assert lines[at + 1].startswith("  - v1.1006 changed file (row CAL8, SCOUT iter 960; 4.3 v1.1006): ")
    assert text.count(TEN) == 1
    assert TEN.isascii() and not any(d in TEN for d in NO_DASH) and len(TEN.encode("utf-8")) <= 6000


def test_the_10_item_names_what_the_handoff_file_holds():
    handoff = HANDOFF.read_text(encoding="utf-8")
    name = "test_a_lock_another_run_makes_between_the_two_removals_is_left_by_the_second"
    assert f"`{name}`" in TEN and f"def {name}(tmp_path, how):" in handoff
    assert '@pytest.mark.parametrize("how", ["new inode", "same inode", "new inode, own text"])' in handoff
    assert "In its three cases" in TEN and "the wrapper's third argument" in TEN
    assert "`(st_dev, st_ino)` comparison" in TEN and "the drop cases" in TEN
    # review iter-958 nit 1: the wrapper's other text has one definition, OTHER, built into AGAIN
    assert handoff.count('b"4242 " + b"cd" * 8 + b" -') == 1
    assert '""".replace("OTHER_TEXT", repr(OTHER))' in handoff and "other = OTHER_TEXT" in handoff
    # v1.1003's tests item is left as it is
    assert DESIGN.read_text(encoding="utf-8").count("  - v1.1003 tests (tests/test_calibrate_handoff_v1_1003.py): runs in a "
                                                    "child process given SIGTERM by a wrapper just after ") == 1


def test_the_changelog_holds_v1_1038_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1038_and_the_status_line_leads_with_it until v1.1039 (row T148),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1038_and_its_clause_comes_second_in_the_status_line until v1.1043 (row ARGS4),
    # whose clause pushed v1.1038's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-167] == LINE
    assert changelog[-168].startswith("- v1.1037 (2026-12-18): ")
    assert changelog[-166].startswith("- v1.1039 (2026-12-19): ")  # from v1.1039 (row T148)
    assert sum(x.startswith("- v1.1038 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1038, " not in status and "(row CAL6d)" not in status  # from v1.1043 (row ARGS4)
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert "; v1.1033, " not in status and "(row DOC113)" not in status
    assert "; v1.1034, " not in status and "(row DOC115)" not in status  # from v1.1039 (row T148)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
