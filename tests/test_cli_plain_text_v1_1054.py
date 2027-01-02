"""DESIGN 10 v1.1054 (row ARGS6b, review iter-1023 nit 1): v1.1050's main item names every check 3.14.4's
`_colorize.can_colorize` makes, in its order, where it gave the six reads of the environment and the terminal as the
whole order: the module flag `COLORIZE`, a stdout with no `fileno`, the Windows check and the two ways the terminal is
read join them. On 3.14 the running function's `if` tests and `return` values, read from its syntax tree with its inner
`_safe_getenv` left out, are the ones 3.14.4's has, each beside the item's words for it, which stand in that order. No
function, message or output changes.
"""

import ast
import inspect
import sys
import textwrap

import pytest

from test_cli_unknown_words_v1_1036 import CHANGELOG, DESIGN, NO_DASH

END = "; earlier versions are in CHANGELOG.md)"
MAIN_HEAD = "- v1.1050 plain usage and help text (row ARGS6"
CODE_HEAD = "  - v1.1050 code and tests: "

# every `if` test of 3.14.4's can_colorize, its inner _safe_getenv left out, in line order, by ast.unparse
IFS = ["file is None", "not sys.flags.ignore_environment", "_safe_getenv('PYTHON_COLORS') == '0'",
       "_safe_getenv('PYTHON_COLORS') == '1'", "_safe_getenv('NO_COLOR')", "not COLORIZE",
       "_safe_getenv('FORCE_COLOR')", "_safe_getenv('TERM') == 'dumb'", "not hasattr(file, 'fileno')",
       "sys.platform == 'win32'", "not nt._supports_virtual_terminal()"]
# each `if` of IFS that returns, the value it returns and the main item's words for it; the other three return nothing
# themselves: the file argparse leaves to the function, which is then stdout, the `-E` clause and Windows
CHECKS = [("_safe_getenv('PYTHON_COLORS') == '0'", "False", "`PYTHON_COLORS=0` turns color off"),
          ("_safe_getenv('PYTHON_COLORS') == '1'", "True", "`PYTHON_COLORS=1` on"),
          ("_safe_getenv('NO_COLOR')", "False", "a non-empty `NO_COLOR` turns it off"),
          ("not COLORIZE", "False", "the module flag `_colorize.COLORIZE` turns it off when false"),
          ("_safe_getenv('FORCE_COLOR')", "True", "a non-empty `FORCE_COLOR` on"),
          ("_safe_getenv('TERM') == 'dumb'", "False", "`TERM=dumb` off"),
          ("not hasattr(file, 'fileno')", "False", "a stdout with no `fileno` attribute off"),
          ("not nt._supports_virtual_terminal()", "False", "off unless `nt._supports_virtual_terminal()` is true")]
# the returns outside the `if`s of CHECKS, in line order, and the main item's words for each: the Windows check's
# `except` (no `nt` module or no such function), then the terminal, by os.isatty and, when fileno() raises, by the
# stream's own isatty
REST = [("False", "off unless `nt._supports_virtual_terminal()` is true"),
        ("os.isatty(file.fileno())", "by `os.isatty` on its `fileno()`"),
        ("hasattr(file, 'isatty') and file.isatty()", "by its own `isatty()`")]

# --- the spec ---------------------------------------------------------------------------------------------------------

# the v1.1050 main item's order sentence before and after v1.1054
MAIN_OLD = ("reading in this order: `PYTHON_COLORS=0` turns color off and `PYTHON_COLORS=1` on (that variable is read "
            "unless Python runs with `-E`), then a non-empty `NO_COLOR` turns it off, then a non-empty `FORCE_COLOR` "
            "on, then `TERM=dumb` off, and otherwise it is on when stdout is a terminal; so `PYTHON_COLORS=1` colors "
            "with `NO_COLOR` set, and `TERM=dumb` leaves `FORCE_COLOR`'s color on (restated at v1.1051, row ARGS6a, "
            "review iter-1022 nit 1, where this sentence had `FORCE_COLOR=1` color whatever `NO_COLOR` held, though "
            "`NO_COLOR` turns it off, and did not say that `PYTHON_COLORS=1` colors with `NO_COLOR` set).")
MAIN_NEW = ("reading in this order: `PYTHON_COLORS=0` turns color off and `PYTHON_COLORS=1` on (that variable is read "
            "unless Python runs with `-E`), then a non-empty `NO_COLOR` turns it off, then the module flag "
            "`_colorize.COLORIZE` turns it off when false (3.14.4's _colorize.py sets it true), then a non-empty "
            "`FORCE_COLOR` on, then `TERM=dumb` off, then a stdout with no `fileno` attribute off, then, on Windows, "
            "off unless `nt._supports_virtual_terminal()` is true, and otherwise it is on when stdout is a terminal, "
            "by `os.isatty` on its `fileno()` or, when `fileno()` raises `OSError`, by its own `isatty()`; so "
            "`PYTHON_COLORS=1` colors with `NO_COLOR` set, and `TERM=dumb` leaves `FORCE_COLOR`'s color on (restated "
            "at v1.1051, row ARGS6a, review iter-1022 nit 1, where this sentence had `FORCE_COLOR=1` color whatever "
            "`NO_COLOR` held, though `NO_COLOR` turns it off, and did not say that `PYTHON_COLORS=1` colors with "
            "`NO_COLOR` set; and at v1.1054, row ARGS6b, review iter-1023 nit 1, where it gave the reads of the "
            "environment and the terminal as the whole order and left out the `COLORIZE` flag, the `fileno` check and "
            "the Windows check, each of which turns color off).")
CODE_ADD = (" From v1.1054 (row ARGS6b, review iter-1023 nit 1) the order check of "
            "tests/test_cli_plain_text_v1_1051.py takes the ten reads the main item names, where it took six, and "
            "tests/test_cli_plain_text_v1_1054.py checks, on 3.14, that the `if` tests and the `return` values of the "
            "running `can_colorize`, read from its syntax tree (`ast.unparse`) with its inner `_safe_getenv` left "
            "out, are the ones 3.14.4's has, each beside the main item's words for it, which stand in that order, so "
            "a check a later 3.14 release adds, drops or moves fails a test. `can_colorize` is the same at every "
            "CPython release tag from v3.14.1 to v3.14.11, and v3.14.0's catches `io.UnsupportedOperation` where they "
            "catch `OSError` (Lib/_colorize.py at each tag), so CI's 3.14 job, which ran 3.14.10 at 082e10d4, checks "
            "the function a 3.14.4 host does. On v1.1053's DESIGN.md 3 of the v1.1054 file's 4 tests fail on 3.10.20, "
            "3.11.15, 3.12.7, 3.13.0 and 3.14.4 (the restated items, the main item's words in order, the CHANGELOG "
            "and Status lines), while the source check, skipped below 3.14, passes on 3.14.4, whose function v1.1054 "
            "does not touch; with the running `can_colorize` swapped for one with a check added it fails, and for one "
            "with the `COLORIZE` check dropped it and v1.1051's order check fail.")
CLAUSE = ("v1.1054, docs and tests: DESIGN 10 v1.1050 names every check 3.14.4's `_colorize.can_colorize` makes, in "
          "its order, the `COLORIZE` flag, the `fileno` check and the Windows check among them, where it gave the "
          "reads of the environment and the terminal as the whole order (row ARGS6b)")
LINE = ("- v1.1054 (2026-12-19): docs and tests (10, row ARGS6b, review iter-1023 nit 1). DESIGN 10 v1.1050's main "
        "item names every check 3.14.4's `_colorize.can_colorize` makes, in its order, the `COLORIZE` flag, the "
        "`fileno` check and the Windows check among them, where it gave the reads of the environment and the terminal "
        "as the whole order; tests check, on 3.14, the running function's checks by its syntax tree. No function, "
        "message or output changes.")


def section_10():
    text = DESIGN.read_text(encoding="utf-8")
    return text, [x for x in text[text.index("## 10. "):text.index("## 11. ")].split("\n") if x.strip()]


def test_the_v1_1050_main_item_is_restated_and_the_code_item_ends_with_the_v1_1054_sentence():
    text, body = section_10()
    main, why, code = body[-48:-45]  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert main.startswith(MAIN_HEAD) and main.count(MAIN_NEW) == 1
    assert why.startswith("  - v1.1050 why: ")
    assert code.startswith(CODE_HEAD) and code.endswith(CODE_ADD)
    assert body[-49].startswith("  - v1.1049 code and tests: ")  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert MAIN_OLD not in text and text.count(MAIN_NEW) == 1 and text.count(CODE_ADD) == 1
    for x in (MAIN_NEW, CODE_ADD):
        assert x.isascii() and not any(d in x for d in NO_DASH)
    assert all(len(x.encode("utf-8")) <= 6000 for x in (main, why, code))


def test_the_main_item_names_each_check_once_in_the_function_s_order():
    main = section_10()[1][-48]  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    words = [w for _, _, w in CHECKS] + [w for _, w in REST[1:]]
    assert REST[0][1] == CHECKS[-1][2]  # the Windows check's `except` is the same words
    at = [main.find(w) for w in words]
    assert -1 not in at and at == sorted(at) and all(main.count(w) == 1 for w in words)
    assert all(MAIN_NEW.count(w) == 1 for w in words)


def can_colorize_nodes():
    import _colorize
    try:
        source = inspect.getsource(_colorize.can_colorize)
    except OSError:
        pytest.skip("the standard library's source is not on this host")
    fn = ast.parse(textwrap.dedent(source)).body[0]
    assert isinstance(fn, ast.FunctionDef) and fn.name == "can_colorize"
    inner = [n for n in fn.body if isinstance(n, ast.FunctionDef)]
    assert [n.name for n in inner] == ["_safe_getenv"]
    return [m for n in fn.body if not isinstance(n, ast.FunctionDef) for m in ast.walk(n)]


@pytest.mark.skipif(sys.version_info < (3, 14), reason="argparse colors from 3.14, by _colorize.can_colorize")
def test_on_3_14_the_running_can_colorize_makes_the_checks_the_main_item_names():
    nodes = can_colorize_nodes()
    ifs = sorted((n for n in nodes if isinstance(n, ast.If)), key=lambda n: (n.lineno, n.col_offset))
    assert [ast.unparse(n.test) for n in ifs] == IFS
    returned = {ast.unparse(n.test): [ast.unparse(b.value) for b in n.body if isinstance(b, ast.Return)] for n in ifs}
    assert [(t, returned[t]) for t, _, _ in CHECKS] == [(t, [v]) for t, v, _ in CHECKS]
    assert [returned[t] for t in IFS if t not in {c[0] for c in CHECKS}] == [[], [], []]
    own = {id(b) for n in ifs for b in n.body}
    rest = sorted((n for n in nodes if isinstance(n, ast.Return) and id(n) not in own), key=lambda n: n.lineno)
    assert [ast.unparse(n.value) for n in rest] == [v for v, _ in REST]


def test_the_changelog_holds_v1_1054_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1054_and_the_status_line_leads_with_it until v1.1055 (row SAME2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1054_and_its_clause_comes_second_in_the_status_line until v1.1058 (row JSON4),
    # whose clause made v1.1054's the line's last, and
    # test_the_changelog_holds_v1_1054_and_its_clause_ends_the_status_line until v1.1059 (row JSON4a),
    # whose clause pushed v1.1054's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-147] == LINE
    assert changelog[-148].startswith("- v1.1053 (2026-12-19): ")
    assert changelog[-146].startswith("- v1.1055 (2026-12-20): ")  # from v1.1055 (row SAME2)
    assert sum(x.startswith("- v1.1054 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1054, " not in status and "(row ARGS6b)" not in status  # from v1.1059 (row JSON4a)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1049, " not in status and "(row ARGS5)" not in status
    assert "; v1.1050, " not in status and "(row ARGS6)" not in status  # from v1.1055 (row SAME2)
    assert "; v1.1053, " not in status and "(row ARGS5b)" not in status  # from v1.1058 (row JSON4)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
