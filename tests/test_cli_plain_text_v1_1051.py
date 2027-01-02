"""DESIGN 10 v1.1051 (row ARGS6a, review iter-1022 should-fix 1, nits 1 and 2): v1.1050's three items restated in
place. The detection of argparse's `color` keyword is pinned to the versions whose argparse has it; two runs that
3.14.4's `_colorize.can_colorize` colors by its order, `PYTHON_COLORS=1` with `NO_COLOR=1` and `FORCE_COLOR=1` with
`TERM=dumb`, write the bytes of the same run with none of the four variables set; on 3.14 the item's order is that of
the running `can_colorize`; and the restated sentences stand where the review found the old ones false or loose. No
function, message or output changes.
"""

import contextlib
import inspect
import io
import sys

import pytest

from model_routing import cli
from test_cli_unknown_words_v1_1036 import CHANGELOG, DESIGN, NO_DASH, TOP_USAGE

END = "; earlier versions are in CHANGELOG.md)"
VARS = ("FORCE_COLOR", "NO_COLOR", "PYTHON_COLORS", "TERM")
ESC = "\x1b"


def outcome(args, env, tmp_path, monkeypatch):
    """(code, stdout, stderr) of ``args`` run in an empty folder, which is left empty, with only ``env`` of the four
    variables set; a run that prints the help ends by ``SystemExit``, whose code is the exit code."""
    for name in VARS:
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.chdir(tmp_path)
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(args)
        except SystemExit as exc:
            code = exc.code
    assert list(tmp_path.iterdir()) == [], args
    return code, out.getvalue(), err.getvalue()


# --- the detection --------------------------------------------------------------------------------------------------

def test_argparse_s_color_keyword_is_found_on_3_14_and_on_no_earlier_version():
    assert cli._ARGPARSE_COLOR is (sys.version_info >= (3, 14))


# --- two runs 3.14's order colors -----------------------------------------------------------------------------------

@pytest.mark.parametrize("env", [{"PYTHON_COLORS": "1", "NO_COLOR": "1"}, {"FORCE_COLOR": "1", "TERM": "dumb"}],
                         ids=["python-colors-over-no-color", "force-color-over-term-dumb"])
@pytest.mark.parametrize("args,code,where", [(["cal"], 2, "stderr"), (["-h"], 0, "stdout")], ids=["cal", "help"])
def test_a_run_3_14_colors_by_its_order_writes_the_bytes_of_a_run_without(args, code, where, env, tmp_path,
                                                                          monkeypatch):
    plain = outcome(args, {}, tmp_path, monkeypatch)
    text, other = (plain[1], plain[2]) if where == "stdout" else (plain[2], plain[1])
    assert plain[0] == code and text.startswith(TOP_USAGE) and other == ""
    assert ESC not in plain[1] + plain[2]
    assert outcome(args, env, tmp_path, monkeypatch) == plain


# --- the spec --------------------------------------------------------------------------------------------------------

# restated at v1.1054 (row ARGS6b, review iter-1023 nit 1)
MAIN_NEW = ("and 3.14's argparse colors them unless told not to, as 3.14.4's `_colorize.can_colorize` decides, "
            "reading in this order: `PYTHON_COLORS=0` turns color off and `PYTHON_COLORS=1` on (that variable is read "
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
            "the Windows check, each of which turns color off). Under `FORCE_COLOR=1` or `PYTHON_COLORS=1`, 3.14.4 "
            "wrote 8 ANSI escape sequences")
WHY_NEW = ("color off needs nothing of the caller, where `NO_COLOR` would not stop the color "
           "`PYTHON_COLORS=1` asks for, and gives a run the same bytes with or without a color variable set, "
           "on each Python version CI runs (restated at v1.1051, row ARGS6a, review iter-1022 should-fix 1 "
           "and nit 1, where it said all five versions write one set of bytes, though with no variable set "
           "3.10.20, 3.11.15 and 3.12.7 wrap the top usage line of `model-routing cal` and of `-h` onto three "
           "lines and 3.13.0 and 3.14.4 onto two, argparse's own wrapping, which v1.1050 leaves as it is, and "
           "did not say that `NO_COLOR` gives way to `PYTHON_COLORS=1`); a person at a terminal loses only "
           "the colors 3.14 added.")
CODE_ADD = (" From v1.1051 (row ARGS6a, review iter-1022 should-fix 1, nits 1 and 2) "
            "tests/test_cli_plain_text_v1_1051.py pins the detection itself, `_ARGPARSE_COLOR` true on 3.14 "
            "and false on 3.10 to 3.13, so a wrong value fails a test that names it, where before it failed "
            "the parser walk on 3.14 or, true on 3.10 to 3.13, every command run there by argparse's "
            "`TypeError` for an unknown keyword; runs `cal` and `-h` under `PYTHON_COLORS=1` with "
            "`NO_COLOR=1` set and under `FORCE_COLOR=1` with `TERM=dumb` set, two runs the order above colors "
            "on 3.14.4, to the outcome of the same run with none of the four variables set and no escape "
            "character; and checks the two restated sentences and, on 3.14, that the main item's order is the "
            "running `can_colorize`'s. On v1.1049's code 5 of the file's 9 tests fail on 3.14.4 (the "
            "detection, a name v1.1049 lacks, and the four runs, which its argparse colors) and 1 on 3.10.20, "
            "3.11.15, 3.12.7 and 3.13.0 (the detection), where 7 pass and the order check, which runs on 3.14 "
            "alone, is skipped.")
CLAUSE = ("v1.1051, docs and tests: DESIGN 10 v1.1050 says color off gives a run the same bytes with or "
          "without a color variable on each Python version CI runs, where it said on every version, and gives "
          "3.14's color conditions in `_colorize.can_colorize`'s order, and a test pins the `color` keyword's "
          "detection (row ARGS6a)")
LINE = ("- v1.1051 (2026-12-19): docs and tests (10, row ARGS6a, review iter-1022 should-fix 1, nits 1 and "
        "2). DESIGN 10 v1.1050 says color off gives a run the same output with or without a color variable on "
        "each Python version CI runs, where it said on every version, and gives 3.14's color conditions in "
        "the order `_colorize.can_colorize` reads them; tests pin the `color` keyword's detection and two "
        "more forced runs, `PYTHON_COLORS=1` with `NO_COLOR=1` and `FORCE_COLOR=1` with `TERM=dumb`. No "
        "function, message or output changes.")
OLD_MAIN = ("under `FORCE_COLOR=1`, or `PYTHON_COLORS=1`, or on a terminal with neither `NO_COLOR` nor "
            "`PYTHON_COLORS=0` set")
OLD_WHY = "color off needs nothing of the caller and gives the same bytes on every version"
# the order MAIN_NEW gives, each as the running can_colorize's source writes the read (ten from v1.1054, row ARGS6b,
# where it held the first three, the fifth and sixth and the ninth)
ORDER = [('`PYTHON_COLORS=0` turns color off', '_safe_getenv("PYTHON_COLORS") == "0"'),
         ('`PYTHON_COLORS=1` on', '_safe_getenv("PYTHON_COLORS") == "1"'),
         ('a non-empty `NO_COLOR` turns it off', '_safe_getenv("NO_COLOR")'),
         ('the module flag `_colorize.COLORIZE` turns it off when false', 'if not COLORIZE'),
         ('a non-empty `FORCE_COLOR` on', '_safe_getenv("FORCE_COLOR")'),
         ('`TERM=dumb` off', '_safe_getenv("TERM") == "dumb"'),
         ('a stdout with no `fileno` attribute off', 'if not hasattr(file, "fileno")'),
         ('off unless `nt._supports_virtual_terminal()` is true', 'if not nt._supports_virtual_terminal()'),
         ('by `os.isatty` on its `fileno()`', 'os.isatty(file.fileno())'),
         ('by its own `isatty()`', 'file.isatty()')]


def section_10():
    text = DESIGN.read_text(encoding="utf-8")
    return text, [x for x in text[text.index("## 10. "):text.index("## 11. ")].split("\n") if x.strip()]


def test_the_v1_1050_items_hold_the_restated_sentences_and_come_before_v1_1062_s():
    # named test_the_v1_1050_items_hold_the_restated_sentences_and_still_end_section_10 until v1.1062 (row NUM1),
    # whose seven items follow them and end section 10
    text, body = section_10()
    main, why, code = body[-48:-45]  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert main.startswith("- v1.1050 plain usage and help text (row ARGS6") and main.count(MAIN_NEW) == 1
    assert why.startswith("  - v1.1050 why: ") and why.count(WHY_NEW) == 1
    assert code.startswith("  - v1.1050 code and tests: ") and code.count(CODE_ADD) == 1  # from v1.1054 (row ARGS6b),
    # whose sentence follows it
    assert body[-49].startswith("  - v1.1049 code and tests: ")  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert body[-45].startswith("- v1.1062 whole numbers (row NUM1")  # from v1.1062 (row NUM1); v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert OLD_MAIN not in text and OLD_WHY not in text and "same bytes on every version" not in text
    for x in (MAIN_NEW, WHY_NEW, CODE_ADD):
        assert text.count(x) == 1 and x.isascii() and not any(d in x for d in NO_DASH)
    assert all(len(x.encode("utf-8")) <= 6000 for x in (main, why, code))


def test_the_main_item_gives_the_reads_in_one_order():
    at = [MAIN_NEW.index(words) for words, _ in ORDER]
    assert at == sorted(at) and all(MAIN_NEW.count(words) == 1 for words, _ in ORDER)


@pytest.mark.skipif(sys.version_info < (3, 14), reason="argparse colors from 3.14, by _colorize.can_colorize")
def test_on_3_14_the_order_is_the_running_can_colorize_s():
    import _colorize
    try:
        source = inspect.getsource(_colorize.can_colorize)
    except OSError:
        pytest.skip("the standard library's source is not on this host")
    at = [source.index(read) for _, read in ORDER]
    assert at == sorted(at)


def test_the_changelog_holds_v1_1051_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1051_and_the_status_line_leads_with_it until v1.1052 (row ARGS5a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1051_and_its_clause_comes_second_in_the_status_line until v1.1055 (row SAME2),
    # whose clause made v1.1051's the line's last, and
    # test_the_changelog_holds_v1_1051_and_its_clause_ends_the_status_line until v1.1056 (row JSON3),
    # whose clause pushed v1.1051's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-150] == LINE
    assert changelog[-151].startswith("- v1.1050 (2026-12-19): ")
    assert changelog[-149].startswith("- v1.1052 (2026-12-19): ")  # from v1.1052 (row ARGS5a)
    assert sum(x.startswith("- v1.1051 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1051, " not in status and "(row ARGS6a)" not in status  # from v1.1056 (row JSON3)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1046, " not in status and "(row OPP3a)" not in status
    assert "; v1.1047, " not in status and "(row ARGS3b)" not in status  # from v1.1052 (row ARGS5a)
    assert "; v1.1050, " not in status and "(row ARGS6)" not in status  # from v1.1055 (row SAME2)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
