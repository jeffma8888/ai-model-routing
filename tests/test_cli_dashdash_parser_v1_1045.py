"""DESIGN 10 v1.1044's code and tests item, its sentences added at v1.1045 (row ARGS4b, review iter-1012 should-fix
1): `_command_words` leaves the parser it reads as `_build_parser()` makes it, the command required. When the word
after a dropped `--` is no command name it reads the words before the `--` with the top parser's subparsers action
not required, then sets `required` back to True in a `finally`, whether that read ends normally (and
`_invalid_command`'s line is raised after it), by `_BadInput` or by the help's `SystemExit`. `main` builds a fresh
parser for each call, so the tests of tests/test_cli_dashdash_v1_1044.py that run a line, each through `main`, pass
with the `finally` dropped; these call `_command_words` on one parser from `_build_parser()` and then have that
parser read `--bogus`, which a parser left with `required` False lists as an unrecognized word instead of refusing
the missing command.
"""

import argparse
import contextlib
import io

import pytest

from model_routing.cli import _BadInput, _build_parser, _command_words
from test_cli_dashdash_v1_1043 import invalid
from test_cli_dashdash_v1_1044 import CODE as V1_1044_CODE
from test_cli_unknown_words_v1_1036 import CHANGELOG, DESIGN, NO_DASH, TOP_USAGE

END = "; earlier versions are in CHANGELOG.md)"
REQUIRED = "the following arguments are required: command"


def subparsers(parser):
    [sub] = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    return sub


def caught(call, *args):
    """(how ``call(*args)`` ended, its value, stdout, stderr): ``words`` and the value it returned, ``refused`` and
    the ``_BadInput`` message, or ``exit`` and the ``SystemExit`` code."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            value = ("words", call(*args))
        except _BadInput as exc:
            value = ("refused", str(exc))
        except SystemExit as exc:
            value = ("exit", exc.code)
    return value + (out.getvalue(), err.getvalue())


def assert_left_as_found(parser):
    assert subparsers(parser).required is True
    how, message, out, err = caught(parser.parse_args, ["--bogus"])
    assert (how, message, out) == ("refused", REQUIRED, "")
    assert err.startswith(TOP_USAGE)


# --- the lines whose words before the `--` the top parser reads -----------------------------------------------------

def test_a_fresh_parser_refuses_bogus_with_the_missing_command():
    assert_left_as_found(_build_parser())


def test_a_parser_left_with_the_command_not_required_lists_bogus_instead():
    # the case each test below rules out: what a parser reads when `required` stays False
    parser = _build_parser()
    subparsers(parser).required = False
    how, message, out, err = caught(parser.parse_args, ["--bogus"])
    assert (how, out) == ("refused", "") and message.startswith("unrecognized arguments: --bogus")
    assert REQUIRED not in message and err.startswith(TOP_USAGE)


def test_the_read_ends_normally_then_the_invalid_choice_line_and_the_parser_is_left_as_found():
    parser = _build_parser()
    how, message, out, err = caught(_command_words, parser, ["--bogus", "--", "cal"])
    assert (how, "error: " + message, out) == ("refused", invalid("'cal'"), "")
    assert err.startswith(TOP_USAGE)
    assert_left_as_found(parser)


@pytest.mark.parametrize("before,line", [
    (["--help=x"], "argument -h/--help: ignored explicit argument 'x'"),
    (["-1"], "argument command: invalid choice: '-1' (choose from "),
    (["-"], "argument command: invalid choice: '-' (choose from "),
], ids=["help-value", "negative-number", "dash-alone"])
def test_the_read_refused_by_bad_input_leaves_the_parser_as_found(before, line):
    parser = _build_parser()
    how, message, out, err = caught(_command_words, parser, before + ["--", "cal"])
    assert (how, out) == ("refused", "") and message.startswith(line)
    assert err.startswith(TOP_USAGE)
    assert_left_as_found(parser)


@pytest.mark.parametrize("before", [["-h"], ["--bogus", "--help"]], ids=["dash-h", "a-word-then-help"])
def test_the_read_ended_by_the_help_s_system_exit_leaves_the_parser_as_found(before):
    parser = _build_parser()
    how, code, out, err = caught(_command_words, parser, before + ["--", "cal"])
    assert (how, code, err) == ("exit", 0, "") and out.startswith(TOP_USAGE)
    assert_left_as_found(parser)


# --- lines it hands on with no read, and one parser through every line --------------------------------------------

@pytest.mark.parametrize("args,words", [
    (["--bogus", "--", "calibrate"], ["--bogus", "calibrate"]),
    (["--bogus", "--"], ["--bogus"]),
    (["calibrate"], ["calibrate"]),
], ids=["a-command-name", "no-word-after", "no-dash-dash"])
def test_a_line_handed_on_unread_leaves_the_parser_as_found(args, words):
    parser = _build_parser()
    assert caught(_command_words, parser, args) == ("words", words, "", "")
    assert_left_as_found(parser)


def test_one_parser_reads_five_lines_in_turn_and_is_left_as_found_after_each():
    parser = _build_parser()
    for args, how in ((["--bogus", "--", "cal"], "refused"), (["--help=x", "--", "cal"], "refused"),
                      (["-h", "--", "cal"], "exit"), (["-1", "--", "cal"], "refused"),
                      (["--bogus", "--", "calibrate"], "words")):
        assert caught(_command_words, parser, args)[0] == how, args
        assert_left_as_found(parser)
    how, value, out, err = caught(parser.parse_args, ["calibrate", "--results", "r.jsonl", "--stats", "s.json"])
    assert how == "words" and (value.command, value.results, value.stats) == ("calibrate", "r.jsonl", "s.json")
    assert (out, err) == ("", "")


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

# the sentences added at v1.1045 to the end of DESIGN 10's v1.1044 code and tests item
ADDED = (" The read leaves the parser as `_build_parser()` makes it, the command required: `required` is set back to "
         "True in a `finally`, not to the value it found, whether the read ends normally and `_invalid_command`'s line "
         "is raised after it (`--bogus -- cal`), by `_BadInput` (`--help=x -- cal`, `-1 -- cal`, `- -- cal`) or by the "
         "help's `SystemExit` (`-h -- cal`, `--bogus --help -- cal`), so the parser still refuses `--bogus` with `the "
         "following arguments are required: command`, where one left with `required` False lists `--bogus` as an "
         "unrecognized word. `main` builds a fresh parser on each call, so no command line reaches a parser left "
         "otherwise, and each test of tests/test_cli_dashdash_v1_1044.py that runs a line, all through `main`, passes "
         "with the `finally` dropped. Tests (tests/test_cli_dashdash_parser_v1_1045.py) call `_command_words` on one "
         "parser from `_build_parser()` with each of those lines, with three it hands on unread (`--bogus -- "
         "calibrate`, `--bogus --`, `calibrate`) and with five lines in turn, and after each find the subparsers "
         "action's `required` True and `parse_args([\"--bogus\"])` refused with that line; of the file's 12 tests of "
         "the parser, a copy with the restore dropped fails 7, with it after the read but out of the `finally` 6, and "
         "with it only in an `except` of any exception 2, of `_BadInput` 4 and of `SystemExit` 5, on 3.10.20 and 3.14.4"
         " (sentences added at v1.1045, row ARGS4b, review iter-1012 should-fix 1).")
CLAUSE = ("v1.1045, docs and tests: DESIGN 10 says `_command_words` leaves the parser it reads as it found it, the "
          "command required again however the read of the words before the `--` ends, and tests that reuse one parser "
          "pin it, where every v1.1044 test passed with the `finally` dropped (row ARGS4b)")
LINE = ("- v1.1045 (2026-12-19): docs and tests (10, row ARGS4b, review iter-1012 should-fix 1). DESIGN 10's v1.1044 "
        "code and tests item says `_command_words` sets the command back to required in a `finally`, so the parser it "
        "reads is left as found whether the read of the words before the `--` ends normally, by a refusal or by the "
        "help, and tests that call it on one parser and then read `--bogus` pin it, which no test through `main` could."
        " No function, message or output changes.")


def section_10():
    text = DESIGN.read_text(encoding="utf-8")
    return text, text[text.index("## 10. "):text.index("## 11. ")].split("\n")


def test_the_v1_1044_code_and_tests_item_ends_with_the_v1_1045_sentences_before_v1_1049_s_items():
    # named test_the_v1_1044_code_and_tests_item_ends_with_the_v1_1045_sentences_and_ends_section_10 until v1.1049
    # (row ARGS5), whose three items follow it and end section 10, as from v1.1050 (row ARGS6) its three do
    text, lines = section_10()
    body = [x for x in lines if x.strip()]
    assert body[-52] == V1_1044_CODE and V1_1044_CODE.endswith(ADDED)  # from v1.1050 (row ARGS6); v1.1062 (row NUM1); v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert body[-52].startswith("  - v1.1044 code and tests: ") and body[-53].startswith("  - v1.1044 why: ")  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert body[-51].startswith("- v1.1049 an invalid-choice line (row ARGS5")  # from v1.1050 (row ARGS6); v1.1062 (row NUM1); v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert body[-48].startswith("- v1.1050 plain usage and help text (row ARGS6")  # from v1.1050 (row ARGS6); v1.1062 (row NUM1); v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert text.count(ADDED) == 1
    assert ADDED.isascii() and not any(d in ADDED for d in NO_DASH)
    assert len(V1_1044_CODE.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1045_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1045_and_the_status_line_leads_with_it until v1.1046 (row OPP3a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1045_and_its_clause_comes_second_in_the_status_line until v1.1049 (row ARGS5),
    # whose clause made v1.1045's the line's last, and
    # test_the_changelog_holds_v1_1045_and_its_clause_ends_the_status_line until v1.1050 (row ARGS6),
    # whose clause pushed v1.1045's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-156] == LINE
    assert changelog[-157].startswith("- v1.1044 (2026-12-19): ")
    assert changelog[-155].startswith("- v1.1046 (2026-12-19): ")  # from v1.1046 (row OPP3a)
    assert sum(x.startswith("- v1.1045 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1045, " not in status and "(row ARGS4b)" not in status  # from v1.1050 (row ARGS6)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1040, " not in status and "(row STATS1d)" not in status
    assert "; v1.1041, " not in status and "(row DOC117)" not in status  # from v1.1046 (row OPP3a)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
