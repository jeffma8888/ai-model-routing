"""DESIGN 10 v1.1039 (row T148, review iter-954 nit 3, with nit 1): a test pins `_drop_lock`'s inode comparison.

Both cases of tests/test_calibrate_lock_v1_1001.py's `test_a_lock_file_made_again_by_another_run_is_left_in_place` make
the lock again holding bytes other than the run's, so `_drop_lock`'s byte check alone leaves it, and a `_drop_lock`
without its `(st_dev, st_ino)` comparison passed that whole file (review iter-954 nit 3: 25 passed on APFS). From
v1.1039 the file holds a test of a lock removed and made again in a new inode holding the run's own bytes, which only
that comparison leaves; DESIGN 10's v1.1001 tests item names it, and the made-again comment says which check leaves
which inode (nit 1). Docs and tests: no library change.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
LOCK_TESTS = ROOT / "tests" / "test_calibrate_lock_v1_1001.py"
NO_DASH = ("\u2013", "\u2014")

NAME = "test_a_lock_file_made_again_in_a_new_inode_holding_the_run_s_bytes_is_left_in_place"
ADDED = (", and, from v1.1039 (row T148, review iter-954 nit 3), `" + NAME + "`: one removed and made again in a new "
         "inode holding the bytes the run wrote, its old inode kept by a hard link in another folder so the new file "
         "cannot be given it, left in place by the inode check alone, so a `_drop_lock` without its `(st_dev, "
         "st_ino)` comparison removes it, where both earlier cases, whose bytes differ from the run's, pass under "
         "such a `_drop_lock`")
LINE = ("- v1.1039 (2026-12-19): docs and tests (10, row T148, review iter-954 nit 3, with nit 1). "
        "tests/test_calibrate_lock_v1_1001.py gains a test of a lock file removed and made again in a new inode "
        "holding the bytes the run wrote, its old inode kept by a hard link, which a `calibrate` run that exits 0 "
        "leaves in place, so it fails if `_drop_lock` loses its inode comparison, as neither earlier made-again case "
        "did; DESIGN 10's v1.1001 tests item names it. No function, message or output changes.")
CLAUSE = ("v1.1039, docs and tests: a test of a lock made again in a new inode holding the run's own bytes pins "
          "`_drop_lock`'s inode comparison on a `calibrate` run that exits 0, and DESIGN 10's v1.1001 tests item "
          "names it (row T148)")
COMMENT = ("        # removed and made again: ext4 gives the new file the freed inode, as on the CI runners, and APFS a new\n"
           "        # one, so either may be the case here; _drop_lock leaves a new inode by its inode check and the freed\n"
           "        # one by its byte check (row CI41; from v1.1039, row T148, review iter-954 nit 1)\n")


def test_the_v1_1001_tests_item_names_the_new_test():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [item] = [x for x in lines if x.startswith("  - v1.1001 tests (tests/test_calibrate_lock_v1_1001.py): ")]
    assert item.count("; a lock file removed by hand and made again, and one written over in its inode, left in place"
                      + ADDED + "; a missing folder, ") == 1
    assert f"`{NAME}`" in item and text.count(NAME) == 1
    assert item.isascii() and not any(d in item for d in NO_DASH) and len(item.encode("utf-8")) <= 6000


def test_the_named_test_makes_the_lock_again_in_a_new_inode_holding_the_run_s_bytes():
    tree = ast.parse(LOCK_TESTS.read_text(encoding="utf-8"))
    [func] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == NAME]
    assert [ast.unparse(d) for d in func.decorator_list] == ["POSIX"]
    body = ast.unparse(func)
    for part in ("text = lock.read_bytes()", "os.link(lock, hold / 'held')", "lock.unlink()",
                 "with open(lock, 'xb') as handle:", "handle.write(text)",
                 "assert (new.st_dev, new.st_ino) != (old.st_dev, old.st_ino) and new.st_nlink == 1",
                 "assert lock.read_bytes() == text and (hold / 'held').read_bytes() == text"):
        assert body.count(part) == 1, part


def test_the_made_again_comment_says_which_check_leaves_which_inode():
    source = LOCK_TESTS.read_text(encoding="utf-8")
    assert source.count(COMMENT) == 1
    assert "_drop_lock's byte check leaves both" not in source


def test_the_changelog_holds_v1_1039_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1039_and_the_status_line_leads_with_it until v1.1040 (row STATS1d),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1039_and_its_clause_comes_second_in_the_status_line until v1.1044 (row ARGS4a),
    # whose clause pushed v1.1039's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-164] == LINE
    assert changelog[-165].startswith("- v1.1038 (2026-12-18): ")
    assert changelog[-163].startswith("- v1.1040 (2026-12-19): ")  # from v1.1040 (row STATS1d)
    assert sum(x.startswith("- v1.1039 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1039, " not in status and "(row T148)" not in status  # from v1.1044 (row ARGS4a)
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert "; v1.1034, " not in status and "(row DOC115)" not in status
    assert "; v1.1035, " not in status and "(row DOC116)" not in status  # from v1.1040 (row STATS1d)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
