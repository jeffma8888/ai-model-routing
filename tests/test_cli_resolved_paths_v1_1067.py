"""DESIGN 10 v1.1067 (row SAME4b, review iter-1041 should-fix 2): v1.1065's code-and-tests item names the paths with
no loop on which tests/test_cli_symlink_loop_v1_1065.py compares `_resolved` with `Path.resolve()` by value, text and
type, each given as a `str` and as a `Path`. Docs and tests only: no function, message or output changes.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
TEST = ROOT / "tests" / "test_cli_symlink_loop_v1_1065.py"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"

NAMES = ("`_resolved` against `os.path.realpath`, and against `Path.resolve()` for paths with no loop, and from v1.1067 "
         "(row SAME4b, review iter-1041 should-fix 2) by value, text and type with each path given as a `str`, as v1.1001's "
         "lock check gives it, and as a `Path`: `''`, `.`, `..`, a file with a trailing slash, a link to a folder followed "
         "by `/` and by `/../FILE`, which names FILE beside the link's target, a missing folder's `..` and a 300-character "
         "name;")
CLAUSE = ("v1.1067, docs and tests: a test compares `_resolved` with `Path.resolve()` by value, text and type, each path "
          "as a `str` and as a `Path`, for `''`, `.`, `..`, a file with a trailing slash, a link to a folder followed by "
          "`/` and by `/../FILE`, a missing folder's `..` and a 300-character name, on every Python version (row SAME4b)")
LINE = ("- v1.1067 (2026-12-20): docs and tests (10, row SAME4b). DESIGN 10 v1.1065's code-and-tests item names the "
        "paths with no loop on which a test compares `_resolved` with `Path.resolve()` by value, text and type, each "
        "given as a `str` and as a `Path`: `''`, `.`, `..`, a file with a trailing slash, a link to a folder followed by "
        "`/` and by `/../FILE`, a missing folder's `..` and a 300-character name. No function, message or output changes.")


def test_design_10_v1_1065s_code_and_tests_item_names_the_str_and_path_cases():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [item] = [x for x in lines if x.startswith("  - v1.1065 code and tests: ")]
    assert item.count(NAMES) == 1
    assert item.isascii() and not any(d in item for d in NO_DASH) and len(item.encode("utf-8")) <= 6000


def test_the_v1_1065_resolved_test_gives_each_named_case_as_a_str_and_as_a_path():
    [fn] = [f for f in ast.walk(ast.parse(TEST.read_text(encoding="utf-8"))) if isinstance(f, ast.FunctionDef)
            and f.name == "test_resolved_is_os_path_realpath_and_path_resolve_where_there_is_no_loop"]
    text = ast.unparse(fn)
    for case in ("''", "'.'", "'..'", "'real.jsonl/'", "'folder-link/'", "'folder-link/../real.jsonl'", "'gone/..'",
                 "'n' * 300", "for given in (text, Path(text)):", "(got, str(got), type(got)) == (want, str(want), type(want))"):
        assert case in text, case


def test_the_changelog_holds_v1_1067_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1067_and_the_status_line_leads_with_it until v1.1068 (row SAME4c),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1067_and_its_clause_comes_second_in_the_status_line until v1.1071 (row NUM2),
    # whose clause made v1.1067's the line's last, and
    # test_the_changelog_holds_v1_1067_and_its_clause_ends_the_status_line until v1.1072 (row CAL3a),
    # whose clause pushed v1.1067's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-134] == LINE
    assert changelog[-135].startswith("- v1.1066 (2026-12-20): ")
    assert changelog[-133].startswith("- v1.1068 (2026-12-20): ")  # from v1.1068 (row SAME4c)
    assert sum(x.startswith("- v1.1067 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1067, " not in status and "(row SAME4b)" not in status  # from v1.1072 (row CAL3a)
    assert "; v1.1066, " not in status and "(row SAME4a)" not in status  # from v1.1071 (row NUM2)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1062, " not in status and "(row NUM1)" not in status
    assert "; v1.1063, " not in status and "(row NUM1a)" not in status  # from v1.1068 (row SAME4c)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
