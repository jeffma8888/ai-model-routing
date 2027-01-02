"""DESIGN 10 v1.1053 (row ARGS5b, review iter-1025 should-fix 1 and 2): DESIGN 10's v1.1043 why item and v1.1049's
three items, v1.1052's code sentence among them, name the 3.14 patch releases where they gave 3.14.4's join as 3.14's:
3.14.0 to 3.14.4 join an invalid-choice line's choices by `str` and 3.14.5 on by `repr` (CPython's Lib/argparse.py
`_check_value` at tags v3.14.4 and v3.14.5), and model_routing/cli.py's comments follow. From 3.14.5 argparse's own line
is the CLI's, so a `main` test that pins the line cannot tell the override from argparse there; with `_invalid_choice`
swapped for a marker, `main` writes the marker on every version only if argparse calls `_Parser._check_value`. No
message or output changes.
"""

import argparse
import sys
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
     "in the form argparse gives a word that is no command name on 3.10, 3.11, 3.12.0 to 3.12.7, 3.13.0, 3.13.14 on "
     "and 3.14.5 on, so the line is the same on 3.12.8 on, 3.13.1 to 3.13.13 and 3.14.0 to 3.14.4, whose argparse "
     "writes the names without quotes (restated at v1.1053, row ARGS5b, review iter-1025 should-fix 1 and 2 and "
     "iter-1026 must-fix 1, where it said the form 3.10 to 3.13 give and on 3.14)."),
    ("(argparse's line, which 3.14 wrote without quotes to v1.1048;",
     "(argparse's line, which 3.12.8 on, 3.13.1 to 3.13.13 and 3.14.0 to 3.14.4 wrote without quotes to v1.1048, "
     "while the other releases quote them;"),
    ("got `_invalid_command`'s quoted line on all five, so on 3.14 two lines of one refusal differed.",
     "got `_invalid_command`'s quoted line on all five, so on 3.14.4 two lines of one refusal differed. The form "
     "turns on the patch release, not the minor version: by CPython's Lib/argparse.py `_check_value` at every "
     "release tag from v3.10.0 to v3.14.11, 3.10, 3.11, 3.12.0 to 3.12.7, 3.13.0, 3.13.14 on and 3.14.5 on join the "
     "choices by `repr` (the quoted releases below) and 3.12.8 on, 3.13.1 to 3.13.13 and 3.14.0 to 3.14.4 by `str` "
     "(the unquoted releases), so the two lines differed on every unquoted release, 3.12.16, which CI's 3.12 job "
     "ran at ef009f7f, among them (restated at v1.1053, row ARGS5b, review iter-1025 should-fix 1 and 2 and "
     "iter-1026 must-fix 1, where it said on 3.14)."),
    ("WORD and each choice as `repr` writes them and the choices in the order the argument lists them, the form "
     "3.10 to 3.13 give, on each Python version CI runs, 3.10 to 3.14.",
     "WORD and each choice as `repr` writes them and the choices in the order the argument lists them, the form the "
     "quoted releases give, on each Python version CI runs, 3.10 to 3.14, so the line differs from argparse's own "
     "on the unquoted releases alone (restated at v1.1053, row ARGS5b, review iter-1025 should-fix 1 and 2 and "
     "iter-1026 must-fix 1, where it said the form 3.10 to 3.13 give)."),
    ("and from v1.1043 it missed one of two lines of the same refusal on 3.14. Of",
     "and from v1.1043 it missed one of two lines of the same refusal on each unquoted release (restated at "
     "v1.1053, row ARGS5b, review iter-1025 should-fix 1 and 2 and iter-1026 must-fix 1, where it said on 3.14). Of"),
    ("Of the two forms the quoted one is the one four of the five versions write and `_invalid_command` writes,",
     "Of the two forms the quoted one is the one the quoted releases write, four of the five versions probed (all "
     "but 3.14.4) and of the five CI ran at ef009f7f (all but 3.12.16; restated at v1.1053, row ARGS5b, where it "
     "said four of the five versions), and `_invalid_command` writes,"),
    ("(5 calls on 3.10.20 to 3.13.0, 3 on 3.14.4), and only the `main` tests on 3.14.4 show that argparse calls the "
     "override, since on 3.10 to 3.13 argparse's own line is the one they pin, so a release that renamed the method "
     "or stopped calling it would fail those tests on that release.",
     "(5 calls on 3.10 to 3.13 and 3 on 3.14 at every release tag from v3.10.0 to v3.14.11, a comment that names "
     "the method not counted), and of the `main` tests that run the CLI as it is only those on an unquoted release "
     "show that argparse calls the override, since on a quoted release argparse's own line is the one they pin; "
     "from v1.1053 a `main` test with `_invalid_choice` swapped for a marker shows it on every release, so a "
     "release that renamed the method or stopped calling it would fail that test on that release (restated at "
     "v1.1053, row ARGS5b, review iter-1025 should-fix 1 and 2 and iter-1026 must-fix 1, where it said only the "
     "`main` tests on 3.14.4 show it, since on 3.10 to 3.13 argparse's own line is the one they pin)."),
    ("makes argparse write `invalid choice: 'calibrat', maybe you meant 'calibrate'? (choose from select, "
     "calibrate)`;",
     "makes argparse write `invalid choice: 'calibrat', maybe you meant 'calibrate'? (choose from select, "
     "calibrate)` on 3.14.0 to 3.14.4 and the same line ending `(choose from 'select', 'calibrate')` on 3.14.5 on;"),
]
CODE_ADD = (" From v1.1053 (row ARGS5b, review iter-1025 should-fix 1 and 2, review iter-1026 must-fix 1 and "
            "should-fix 1 to 3): tests/test_cli_invalid_choice_v1_1053.py runs `cal` and `prices --check --flavor "
            "bogus` through `main` with `_invalid_choice` swapped for a marker that writes the word it is given and "
            "the number of choices, and pins `error: argument command: marker 'cal' of 14` and `error: argument "
            "--flavor: marker 'bogus' of 2` on every version CI runs; checks on the running interpreter that stock "
            "argparse quotes the choices, and so writes the CLI's line, exactly on a quoted release, for each "
            "release up to the last tag read (3.10.22, 3.11.18, 3.12.16, 3.13.18 and 3.14.11), a later one skipped; "
            "and pins the restated sentences, the comments of model_routing/cli.py that name the releases, the CI42 "
            "comment of tests/test_cli_invalid_choice_v1_1052.py, and the CHANGELOG and Status lines. On v1.1052's "
            "code 4 of the file's 7 tests fail on 3.10.20, 3.11.15, 3.12.7, 3.13.0 and 3.14.4 (the sentences, the "
            "comments, the CI42 comment and the Status line) and the two marker runs and the release check pass, "
            "since v1.1049's code already calls the override.")
CLAUSE = ("v1.1053, docs and tests: DESIGN 10's invalid-choice items name the patch releases whose argparse joins "
          "the choices by `str`, 3.12.8 on, 3.13.1 to 3.13.13 and 3.14.0 to 3.14.4, where they gave 3.10 to 3.13 as "
          "quoting them and 3.14 as not, and a `main` test with `_invalid_choice` swapped for a marker shows on "
          "every version that argparse calls the override (row ARGS5b)")
LINE = ("- v1.1053 (2026-12-19): docs and tests (10, row ARGS5b, review iter-1025 should-fix 1 and 2, review "
        "iter-1026 must-fix 1). DESIGN 10's v1.1043 and v1.1049 items and v1.1052's code sentence name the patch "
        "releases whose argparse joins an invalid-choice line's choices by `str`, 3.12.8 on, 3.13.1 to 3.13.13 and "
        "3.14.0 to 3.14.4, where they gave 3.10 to 3.13 as quoting them and 3.14 as not; model_routing/cli.py's "
        "comments follow; tests pin the override through `main` with a marker and the running argparse's join. No "
        "message or output changes.")


def section_10():
    text = DESIGN.read_text(encoding="utf-8")
    return text, [x for x in text[text.index("## 10. "):text.index("## 11. ")].split("\n") if x.strip()]


def test_the_restated_sentences_stand_in_place():
    text, body = section_10()
    [why_1043] = [x for x in body if x.startswith("  - v1.1043 why drop it: ")]
    main, why, code = body[-51], body[-50], body[-49]  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert main.startswith("- v1.1049 an invalid-choice line (row ARGS5")
    assert why.startswith("  - v1.1049 why: ") and code.startswith("  - v1.1049 code and tests: ")
    assert body[-48].startswith("- v1.1050 plain usage and help text (row ARGS6")  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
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
CLI_NEW = ("        # choice as repr writes them, as 3.10, 3.11, 3.12.0 to 3.12.7, 3.13.0, 3.13.14 on and 3.14.5 on "
           "do, where\n        # 3.12.8 on, 3.13.1 to 3.13.13 and 3.14.0 to 3.14.4 write the choices by str "
           "(v1.1053, row ARGS5b)\n",)
QUOTED = "on 3.10, 3.11, 3.12.0 to 3.12.7, 3.13.0, 3.13.14 on and 3.14.5 on"
UNQUOTED = "3.12.8 on, 3.13.1 to 3.13.13 and 3.14.0 to 3.14.4"


def test_the_cli_texts_name_the_releases():
    source = CLI.read_text(encoding="utf-8")
    assert not any(x in source for x in CLI_OLD)
    assert source.count(CLI_NEW[0]) == 1
    for doc in (cli._invalid_command.__doc__, cli._invalid_choice.__doc__):
        flat = " ".join(doc.split())
        assert QUOTED in flat and "(v1.1053, row ARGS5b)" in flat
    assert UNQUOTED in " ".join(cli._invalid_command.__doc__.split())


CI42 = ("    # Stock argparse joins the choices by `str` on 3.14.0 to 3.14.4, as a local 3.14.4 run does, and "
        "by `repr` from\n"
        "    # 3.14.5 (its `_check_value`), as CI's 3.14 job does (it ran 3.14.10 at ef009f7f), so its line is "
        "checked in both\n"
        "    # forms; the CLI's is exact (row CI42; v1.1053, row ARGS5b, says which 3.14 each side is).\n")


def test_the_ci42_comment_says_which_3_14_each_side_is():
    text = V1_1052.read_text(encoding="utf-8")
    assert text.count(CI42) == 1 and "may be either release" not in text and "newest patch" not in text


# --- the running argparse joins the choices as DESIGN 10 v1.1049 says (review iter-1026 should-fix 1) ---------------

# the last tag of each minor version read for v1.1053 (CPython's Lib/argparse.py `_check_value`); a later release of
# one, or a minor version not here, is skipped, since its join was not read
LAST_TAG = {(3, 10): 22, (3, 11): 18, (3, 12): 16, (3, 13): 18, (3, 14): 11}


def quoted_release(minor, patch):
    """DESIGN 10 v1.1049's quoted releases: 3.10, 3.11, 3.12.0 to 3.12.7, 3.13.0, 3.13.14 on and 3.14.5 on."""
    return (minor in ((3, 10), (3, 11)) or (minor == (3, 12) and patch <= 7)
            or (minor == (3, 13) and (patch == 0 or patch >= 14)) or (minor == (3, 14) and patch >= 5))


def test_the_running_argparse_joins_the_choices_as_design_10_says():
    minor, patch = tuple(sys.version_info[:2]), sys.version_info[2]
    if patch > LAST_TAG.get(minor, -1):
        pytest.skip(f"{minor[0]}.{minor[1]}.{patch}'s argparse was not read for v1.1053")
    parser = argparse.ArgumentParser(prog="x")
    action = parser.add_argument("--k", choices=["a b", "c"])
    with pytest.raises(argparse.ArgumentError) as caught:
        parser._check_value(action, "z")
    head = "argument --k: invalid choice: 'z' (choose from "
    assert str(caught.value) == head + ("'a b', 'c')" if quoted_release(minor, patch) else "a b, c)")
    cli_line = "argument --k: " + cli._invalid_choice("z", ["a b", "c"])
    assert (str(caught.value) == cli_line) == quoted_release(minor, patch)
    assert [quoted_release(m, p) for m, p in [((3, 12), 7), ((3, 12), 8), ((3, 13), 0), ((3, 13), 1), ((3, 13), 13),
                                               ((3, 13), 14), ((3, 14), 4), ((3, 14), 5)]] == [
        True, False, True, False, False, True, False, True]


def test_the_changelog_holds_v1_1053_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1053_and_the_status_line_leads_with_it until v1.1054 (row ARGS6b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1053_and_its_clause_comes_second_in_the_status_line until v1.1057 (row CI43),
    # whose clause made v1.1053's the line's last, and
    # test_the_changelog_holds_v1_1053_and_its_clause_ends_the_status_line until v1.1058 (row JSON4),
    # whose clause pushed v1.1053's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-148] == LINE
    assert changelog[-149].startswith("- v1.1052 (2026-12-19): ")
    assert changelog[-147].startswith("- v1.1054 (2026-12-19): ")  # from v1.1054 (row ARGS6b)
    assert sum(x.startswith("- v1.1053 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1053, " not in status and "(row ARGS5b)" not in status  # from v1.1058 (row JSON4)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1048, " not in status and "(row CAL5a)" not in status
    assert "; v1.1049, " not in status and "(row ARGS5)" not in status  # from v1.1054 (row ARGS6b)
    assert "; v1.1052, " not in status and "(row ARGS5a)" not in status  # from v1.1057 (row CI43)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
