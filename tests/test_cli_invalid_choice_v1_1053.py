"""DESIGN 10 v1.1053 (row ARGS5b, review iter-1025 should-fix 1 and 2): DESIGN 10's v1.1043 why item and v1.1049's
three items, v1.1052's code sentence among them, name the 3.14 patch releases where they gave 3.14.4's join as 3.14's:
3.14.0 to 3.14.4 join an invalid-choice line's choices by `str` and 3.14.5 on by `repr` (CPython's Lib/argparse.py
`_check_value` at tags v3.14.4 and v3.14.5), and model_routing/cli.py's comments follow. From 3.14.5 argparse's own line
is the CLI's, so a `main` test that pins the line cannot tell the override from argparse there; with `_invalid_choice`
swapped for a marker, `main` writes the marker on every version only if argparse calls `_Parser._check_value`. No
message or output changes.
"""

from pathlib import Path

import pytest

from model_routing import cli
from test_cli_unknown_words_v1_1036 import CHANGELOG, DESIGN, NO_DASH, TOP_USAGE, commands, refused, usage

END = "; earlier versions are in CHANGELOG.md)"
V1_1052 = Path(__file__).with_name("test_cli_invalid_choice_v1_1052.py")
CLI = Path(cli.__file__)


# --- argparse calls the override, on every version -------------------------------------------------------------------

def marker(value, choices):
    return f"marker {value!r} of {len(list(choices))}"


@pytest.mark.parametrize("args,first,line", [
    (["cal"], TOP_USAGE, f"error: argument command: marker 'cal' of {len(commands())}"),
    (["prices", "--check", "--flavor", "bogus"], usage("prices"), "error: argument --flavor: marker 'bogus' of 2"),
], ids=["command", "prices-flavor"])
def test_main_writes_the_marker_so_argparse_calls_the_override(args, first, line, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "_invalid_choice", marker)
    top, last = refused(args, tmp_path, monkeypatch)
    assert top.startswith(first)
    assert last == line


# --- the spec --------------------------------------------------------------------------------------------------------

# each (old, new): the old text is gone from DESIGN.md and the new one stands once, in the item it restates
PAIRS = [
    ("in the form 3.10 to 3.13 give a word that is no command name, so the line is the same on 3.14, whose argparse "
     "writes the names without quotes.",
     "in the form 3.10 to 3.13 and 3.14.5 on give a word that is no command name, so the line is the same on 3.14.0 "
     "to 3.14.4, whose argparse writes the names without quotes (restated at v1.1053, row ARGS5b, review iter-1025 "
     "should-fix 1 and 2, where it said the form 3.10 to 3.13 give and on 3.14)."),
    ("(argparse's line, which 3.14 wrote without quotes to v1.1048;",
     "(argparse's line, which 3.14.0 to 3.14.4 wrote without quotes to v1.1048, where 3.14.5 on quote them;"),
    ("got `_invalid_command`'s quoted line on all five, so on 3.14 two lines of one refusal differed.",
     "got `_invalid_command`'s quoted line on all five, so on 3.14.0 to 3.14.4 two lines of one refusal differed, "
     "while 3.14.5 on, whose `_check_value` joins the choices by `repr` (CPython's Lib/argparse.py at tags v3.14.4 "
     "and v3.14.5), write argparse's own line in the quoted form too (restated at v1.1053, row ARGS5b, review "
     "iter-1025 should-fix 1 and 2, where it said on 3.14)."),
    ("WORD and each choice as `repr` writes them and the choices in the order the argument lists them, the form "
     "3.10 to 3.13 give, on each Python version CI runs, 3.10 to 3.14.",
     "WORD and each choice as `repr` writes them and the choices in the order the argument lists them, the form "
     "3.10 to 3.13 and 3.14.5 on give, on each Python version CI runs, 3.10 to 3.14, so only on 3.14.0 to 3.14.4 "
     "does the line differ from argparse's own (restated at v1.1053, row ARGS5b, review iter-1025 should-fix 1 and "
     "2, where it said the form 3.10 to 3.13 give)."),
    ("and from v1.1043 it missed one of two lines of the same refusal on 3.14. Of",
     "and from v1.1043 it missed one of two lines of the same refusal on 3.14.0 to 3.14.4 (restated at v1.1053, row "
     "ARGS5b, review iter-1025 should-fix 1 and 2, where it said on 3.14). Of"),
    ("Of the two forms the quoted one is the one four of the five versions write and `_invalid_command` writes,",
     "Of the two forms the quoted one is the one 3.10 to 3.13 and 3.14.5 on write (four of the five releases "
     "probed, all but 3.14.4; restated at v1.1053, row ARGS5b, where it said four of the five versions) and "
     "`_invalid_command` writes,"),
    ("(5 calls on 3.10.20 to 3.13.0, 3 on 3.14.4), and only the `main` tests on 3.14.4 show that argparse calls the "
     "override, since on 3.10 to 3.13 argparse's own line is the one they pin, so a release that renamed the method "
     "or stopped calling it would fail those tests on that release.",
     "(5 calls on 3.10.20 to 3.13.0, 3 on 3.14.4, 3.14.5 and 3.14.10), and of the `main` tests that run the CLI as "
     "it is only those on 3.14.0 to 3.14.4 show that argparse calls the override, since on 3.10 to 3.13 and on "
     "3.14.5 on argparse's own line is the one they pin; from v1.1053 a `main` test with `_invalid_choice` swapped "
     "for a marker shows it on every version, so a release that renamed the method or stopped calling it would fail "
     "that test on that release (restated at v1.1053, row ARGS5b, review iter-1025 should-fix 1 and 2, where it "
     "said only the `main` tests on 3.14.4 show it, since on 3.10 to 3.13 argparse's own line is the one they pin)."),
    ("makes argparse write `invalid choice: 'calibrat', maybe you meant 'calibrate'? (choose from select, "
     "calibrate)`;",
     "makes argparse write `invalid choice: 'calibrat', maybe you meant 'calibrate'? (choose from select, "
     "calibrate)` on 3.14.0 to 3.14.4 and the same line ending `(choose from 'select', 'calibrate')` on 3.14.5 on;"),
]
CODE_ADD = (" From v1.1053 (row ARGS5b, review iter-1025 should-fix 1 and 2): "
            "tests/test_cli_invalid_choice_v1_1053.py runs `cal` and `prices --check --flavor bogus` through `main` "
            "with `_invalid_choice` swapped for a marker that writes the word it is given and the number of "
            "choices, and pins `error: argument command: marker 'cal' of 14` and `error: argument --flavor: marker "
            "'bogus' of 2` on every version CI runs; and it pins the restated sentences, the comments of "
            "model_routing/cli.py that name the releases, the CI42 comment of "
            "tests/test_cli_invalid_choice_v1_1052.py, and the CHANGELOG and Status lines. On v1.1052's code 4 of "
            "the file's 6 tests fail on 3.10.20, 3.11.15, 3.12.7, 3.13.0 and 3.14.4 (the sentences, the comments, "
            "the CI42 comment and the Status line) and the two marker runs pass, since v1.1049's code already calls "
            "the override.")
CLAUSE = ("v1.1053, docs and tests: DESIGN 10's invalid-choice items name the 3.14 patch releases, 3.14.0 to 3.14.4 "
          "joining argparse's choices by `str` and 3.14.5 on by `repr`, where they gave 3.14.4's join as 3.14's, "
          "and a `main` test with `_invalid_choice` swapped for a marker shows on every version that argparse calls "
          "the override (row ARGS5b)")
LINE = ("- v1.1053 (2026-12-19): docs and tests (10, row ARGS5b, review iter-1025 should-fix 1 and 2). DESIGN 10's "
        "v1.1043 and v1.1049 items and v1.1052's code sentence name the 3.14 patch releases, 3.14.0 to 3.14.4 "
        "joining argparse's invalid-choice line's choices by `str` and 3.14.5 on by `repr`, where they gave "
        "3.14.4's join as 3.14's, and model_routing/cli.py's comments follow; a `main` test with `_invalid_choice` "
        "swapped for a marker shows on every version that argparse calls the override. No message or output changes.")


def section_10():
    text = DESIGN.read_text(encoding="utf-8")
    return text, [x for x in text[text.index("## 10. "):text.index("## 11. ")].split("\n") if x.strip()]


def test_the_restated_sentences_stand_in_place():
    text, body = section_10()
    [why_1043] = [x for x in body if x.startswith("  - v1.1043 why drop it: ")]
    main, why, code = body[-6], body[-5], body[-4]
    assert main.startswith("- v1.1049 an invalid-choice line (row ARGS5")
    assert why.startswith("  - v1.1049 why: ") and code.startswith("  - v1.1049 code and tests: ")
    assert body[-3].startswith("- v1.1050 plain usage and help text (row ARGS6")
    homes = [why_1043, why_1043, main, main, why, why, code, code]
    for (old, new), home in zip(PAIRS, homes):
        assert old not in text and text.count(new) == 1 and home.count(new) == 1
        assert new.isascii() and not any(d in new for d in NO_DASH)
    assert code.endswith(CODE_ADD) and text.count(CODE_ADD) == 1 and f"'cal' of {len(commands())}`" in CODE_ADD
    assert CODE_ADD.isascii() and not any(d in CODE_ADD for d in NO_DASH)
    assert all(len(x.encode("utf-8")) <= 6000 for x in (why_1043, main, why, code))


CLI_OLD = ("the form 3.10 to 3.13 give, where 3.14's argparse writes the choices by str",
           "same on 3.14, whose argparse writes the names without quotes.",
           "the message argparse 3.10 to 3.13 give a word")
CLI_NEW = ("        # choice as repr writes them, the form 3.10 to 3.13 and 3.14.5 on give, where 3.14.0 to "
           "3.14.4's argparse\n        # writes the choices by str (v1.1053, row ARGS5b)\n",)


def test_the_cli_texts_name_the_releases():
    source = CLI.read_text(encoding="utf-8")
    assert not any(x in source for x in CLI_OLD)
    assert source.count(CLI_NEW[0]) == 1
    for doc in (cli._invalid_command.__doc__, cli._invalid_choice.__doc__):
        flat = " ".join(doc.split())
        assert "argparse 3.10 to 3.13 and 3.14.5 on give a word" in flat and "3.14.0 to 3.14.4" in flat
        assert "(v1.1053, row ARGS5b)" in flat


CI42 = ("    # Stock argparse joins the choices by `str` on 3.14.0 to 3.14.4, the side a local 3.14.4 run "
        "takes, and by `repr`\n"
        "    # from 3.14.5 (its `_check_value`), the side CI's 3.14 job takes, since it runs 3.14's newest "
        "patch, so its line\n"
        "    # is checked in both forms; the CLI's is exact (row CI42; v1.1053, row ARGS5b, says which 3.14 each side "
        "is).\n")


def test_the_ci42_comment_says_which_3_14_each_side_is():
    text = V1_1052.read_text(encoding="utf-8")
    assert text.count(CI42) == 1 and "may be either release" not in text


def test_the_changelog_ends_with_v1_1053_and_the_status_line_leads_with_it():
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-1] == LINE
    assert changelog[-2].startswith("- v1.1052 (2026-12-19): ")
    assert sum(x.startswith("- v1.1053 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1053, 2026-12-19 (" + CLAUSE + "; v1.1052, docs and tests: ")
    assert status.endswith(" (row ARGS5)" + END)
    assert "; v1.1048, " not in status and "(row CAL5a)" not in status
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
