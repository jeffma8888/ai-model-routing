"""DESIGN 10 v1.1052 (row ARGS5a, review iter-1021 should-fix 1 and 2, nits 1 to 5): v1.1044's main item amended and
v1.1049's why and code items restated in place. Through `main`, `prices --check --flavor=` and `prices --check
--flavor cost_blind --flavor bogus` get the quoted invalid-choice line, the second value's choice check coming before
v1.1020's given-twice check; on 3.14 a `_Parser` built with `suggest_on_error=True` writes the quoted line with no
suggestion; `_invalid_choice` is typed; and the restated sentences stand where the review found the old ones loose or
stale. No message or output changes.
"""

import argparse
import sys
import typing

import pytest

from model_routing import cli
from test_cli_unknown_words_v1_1036 import CHANGELOG, DESIGN, NO_DASH, refused, usage

END = "; earlier versions are in CHANGELOG.md)"
FLAVOR = "(choose from 'cost_effective', 'cost_blind')"


# --- two more `--flavor` lines through main --------------------------------------------------------------------------

@pytest.mark.parametrize("args,line", [
    (["prices", "--check", "--flavor="], "error: argument --flavor: invalid choice: '' " + FLAVOR),
    (["prices", "--check", "--flavor", "cost_blind", "--flavor", "bogus"],
     "error: argument --flavor: invalid choice: 'bogus' " + FLAVOR),
    (["prices", "--check", "--flavor", "cost_blind", "--flavor", "cost_effective"],
     "error: argument --flavor: given twice: 'cost_blind', then 'cost_effective'"),
], ids=["empty-by-equals", "a-valid-then-a-bogus-value", "two-valid-values"])
def test_a_flavor_line_through_main(args, line, tmp_path, monkeypatch):
    first, last = refused(args, tmp_path, monkeypatch)
    assert first.startswith(usage("prices"))
    assert last == line


# --- 3.14's suggest_on_error ----------------------------------------------------------------------------------------

@pytest.mark.skipif(sys.version_info < (3, 14), reason="argparse takes suggest_on_error from 3.14")
def test_on_3_14_a_parser_built_with_suggest_on_error_writes_the_quoted_line_with_no_suggestion():
    built = {}
    for kind in (argparse.ArgumentParser, cli._Parser):
        parser = kind(prog="x", suggest_on_error=True)
        sub = parser.add_subparsers(dest="command", required=True)
        for name in ("select", "calibrate"):
            sub.add_parser(name)
        [action] = [a for a in parser._actions if a.dest == "command"]
        with pytest.raises(argparse.ArgumentError) as caught:
            parser._check_value(action, "calibrat")
        built[kind.__name__] = str(caught.value)
    # Stock argparse joins the choices by `str` on 3.14.0 to 3.14.4, as a local 3.14.4 run does, and by `repr` from
    # 3.14.5 (its `_check_value`), as CI's 3.14 job does (it ran 3.14.10 at ef009f7f), so its line is checked in both
    # forms; the CLI's is exact (row CI42; v1.1053, row ARGS5b, says which 3.14 each side is).
    head = "argument command: invalid choice: 'calibrat', maybe you meant 'calibrate'? (choose from "
    assert built["ArgumentParser"] in (head + "select, calibrate)", head + "'select', 'calibrate')")
    assert built["_Parser"] == "argument command: invalid choice: 'calibrat' (choose from 'select', 'calibrate')"


# --- the hints -------------------------------------------------------------------------------------------------------

def test_invalid_choice_is_typed():
    assert typing.get_type_hints(cli._invalid_choice) == {"value": str, "choices": typing.Iterable[str],
                                                          "return": str}


# --- the spec --------------------------------------------------------------------------------------------------------

A44_OLD = ("and a word the top parser reads as an operand, `-1` or `-` alone, is named as the command in "
           "argparse's own line, as without the `--`; so")
A44_NEW = ("and a word the top parser reads as an operand, `-1` or `-` alone, is named as the command, as "
           "without the `--`, in argparse's own line to v1.1048 and from v1.1049 (row ARGS5) in the CLI's, "
           "which `_Parser._check_value` writes (amended at v1.1052, row ARGS5a, review iter-1021 should-fix "
           "2, where it said argparse's own line with no end, as v1.1043's `Unchanged` clause did until "
           "v1.1049 amended it); so")
WHY_OLD = ("Of the two forms the quoted one is the one four of the five versions write and `_invalid_command` "
           "writes, and the one that shows an empty word and a choice with a space or a comma as given.")
# restated at v1.1053 (row ARGS5b, review iter-1025 should-fix 1 and 2, review iter-1026 must-fix 1)
WHY_NEW = ("Of the two forms the quoted one is the one the quoted releases write, four of the five versions probed "
           "(all but 3.14.4) and of the five CI ran at ef009f7f (all but 3.12.16; restated at v1.1053, row ARGS5b, "
           "where it said four of the five versions), and `_invalid_command` writes, and its quotes mark where each "
           "choice starts and ends, which 3.14.4's list leaves to the `, ` between two (restated at v1.1052, row "
           "ARGS5a, review iter-1021 should-fix 1, where it said the quoted form shows an empty word and a choice "
           "with a space or a comma as given, though 3.14.4's argparse writes the word by `repr` too, so an empty "
           "word is `''` in both forms, and no choice of the CLI holds a space or a comma).")
# restated at v1.1053 (row ARGS5b, review iter-1025 should-fix 1 and 2, review iter-1026 must-fix 1)
CODE_ADD = (" From v1.1052 (row ARGS5a, review iter-1021 nits 1 to 5): the override rests on `_check_value`, a "
            "private method of argparse's, which each version CI runs defines once and calls only from "
            "`_get_values` (5 calls on 3.10 to 3.13 and 3 on 3.14 at every release tag from v3.10.0 to v3.14.11, a "
            "comment that names the method not counted), and of the `main` tests that run the CLI as it is only "
            "those on an unquoted release show that argparse calls the override, since on a quoted release "
            "argparse's own line is the one they pin; from v1.1053 a `main` test with `_invalid_choice` swapped for "
            "a marker shows it on every release, so a release that renamed the method or stopped calling it would "
            "fail that test on that release (restated at v1.1053, row ARGS5b, review iter-1025 should-fix 1 and 2 "
            "and iter-1026 must-fix 1, where it said only the `main` tests on 3.14.4 show it, since on 3.10 to 3.13 "
            "argparse's own line is the one they pin). 3.14's `suggest_on_error`, off unless a parser is built with "
            "it and set by no parser of the CLI, makes argparse write `invalid choice: 'calibrat', maybe you meant "
            "'calibrate'? (choose from select, calibrate)` on 3.14.0 to 3.14.4 and the same line ending `(choose "
            "from 'select', 'calibrate')` on 3.14.5 on; the override writes the line above in its place, with no "
            "suggestion, since it keeps none of argparse's message. `_invalid_choice` takes `value: str` and "
            "`choices: Iterable[str]`. The walk of tests/test_cli_invalid_choice_v1_1049.py takes each argument "
            "`with_choices()` finds, NAME its option strings joined by `/` or, for a positional with no metavar, "
            "its dest, as argparse names it, where it took two by index and a map of their dests; "
            "tests/test_cli_invalid_choice_v1_1052.py pins through `main` the lines of `prices --check --flavor=`, "
            "`''`, and `prices --check --flavor cost_blind --flavor bogus`, `'bogus'`, the second value's choice "
            "check coming before v1.1020's given-twice check, which `--flavor cost_blind --flavor cost_effective` "
            "meets; on 3.14 the line of a `_Parser` built with `suggest_on_error=True`, quoted with no suggestion; "
            "the hints; the restated sentences; and the CHANGELOG and Status lines. On v1.1051's code 1 of the "
            "file's 7 tests fails on 3.10.20, 3.11.15, 3.12.7, 3.13.0 and 3.14.4 (the hints, which v1.1051 lacks) "
            "and the rest pass, the `suggest_on_error` check skipped below 3.14, since v1.1049's code already "
            "writes each line they pin.")
CLAUSE = ("v1.1052, docs and tests: DESIGN 10 v1.1049 says the quoted form marks where each choice starts and "
          "ends, where it said it shows an empty word as given, v1.1044 names the CLI's line for `-1` and `-` "
          "from v1.1049, and the choice walk takes every argument with choices (row ARGS5a)")
LINE = ("- v1.1052 (2026-12-19): docs and tests (10, row ARGS5a, review iter-1021 should-fix 1 and 2, nits 1 "
        "to 5). DESIGN 10 v1.1049's why item says the quoted form marks where each choice starts and ends, "
        "where it said the form shows an empty word as given, v1.1044's item names the CLI's line for `-1` "
        "and `-` from v1.1049, and the code item names the private method the override rests on and 3.14's "
        "`suggest_on_error`; `_invalid_choice` gains type hints and tests pin two more `--flavor` lines. No "
        "message or output changes.")


def section_10():
    text = DESIGN.read_text(encoding="utf-8")
    return text, [x for x in text[text.index("## 10. "):text.index("## 11. ")].split("\n") if x.strip()]


def test_the_restated_items_hold_their_new_sentences_in_place():
    text, body = section_10()
    a44, main, why, code = body[-54], body[-51], body[-50], body[-49]  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert a44.startswith("- v1.1044 a `--` after another word before the command name (row ARGS4a")
    assert a44.count(A44_NEW) == 1
    assert main.startswith("- v1.1049 an invalid-choice line (row ARGS5")
    assert why.startswith("  - v1.1049 why: ") and why.count(WHY_NEW) == 1
    assert code.startswith("  - v1.1049 code and tests: ") and code.count(CODE_ADD) == 1  # from v1.1053 (row ARGS5b),
    # whose sentence follows CODE_ADD, where it ended the item
    assert body[-48].startswith("- v1.1050 plain usage and help text (row ARGS6")  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert A44_OLD not in text and WHY_OLD not in text
    for x in (A44_NEW, WHY_NEW, CODE_ADD):
        assert text.count(x) == 1 and x.isascii() and not any(d in x for d in NO_DASH)
    assert all(len(x.encode("utf-8")) <= 6000 for x in (a44, why, code))


def test_the_changelog_holds_v1_1052_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1052_and_the_status_line_leads_with_it until v1.1053 (row ARGS5b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1052_and_its_clause_comes_second_in_the_status_line until v1.1056 (row JSON3),
    # whose clause made v1.1052's the line's last, and
    # test_the_changelog_holds_v1_1052_and_its_clause_ends_the_status_line until v1.1057 (row CI43),
    # whose clause pushed v1.1052's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-149] == LINE
    assert changelog[-150].startswith("- v1.1051 (2026-12-19): ")
    assert changelog[-148].startswith("- v1.1053 (2026-12-19): ")  # from v1.1053 (row ARGS5b)
    assert sum(x.startswith("- v1.1052 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1052, " not in status and "(row ARGS5a)" not in status  # from v1.1057 (row CI43)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1047, " not in status and "(row ARGS3b)" not in status
    assert "; v1.1048, " not in status and "(row CAL5a)" not in status  # from v1.1053 (row ARGS5b)
    assert "; v1.1051, " not in status and "(row ARGS6a)" not in status  # from v1.1056 (row JSON3)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
