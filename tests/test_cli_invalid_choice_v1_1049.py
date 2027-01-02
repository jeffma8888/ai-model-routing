"""DESIGN 10 v1.1049 (row ARGS5, SCOUT iter 1020 probe): every parser of the CLI writes its invalid-choice line
itself, `error: argument NAME: invalid choice: WORD (choose from 'A', 'B', ...)`, the word and each choice as `repr`
writes them, the form argparse 3.10 to 3.13 give. To v1.1048 the line was argparse's, and 3.14's argparse writes the
choices without quotes, so `model-routing cal` and `prices --check --flavor bogus` gave one line on 3.10.20 to 3.13.0
and another on 3.14.4, while a word after a dropped `--` got `_invalid_command`'s quoted line on all five. The
expected lines are written out, never built by the code's own function. Committed ahead of the code (v1.1049 red
commit).
"""

import argparse

import pytest

from model_routing import cli
from test_cli_unknown_words_v1_1036 import CHANGELOG, DESIGN, NO_DASH, TOP_USAGE, refused, usage

END = "; earlier versions are in CHANGELOG.md)"
NAMES = ("'select', 'calibrate', 'report', 'demo', 'evaluate', 'delegate', 'plan', 'promote', 'pairs', 'drift', "
         "'consensus-labels', 'select-pair', 'select-workflow', 'prices'")


def invalid(word):
    return f"error: argument command: invalid choice: {word} (choose from {NAMES})"


# --- a word read as the command name ---------------------------------------------------------------------------------

def test_cal_gets_the_line_written_out(tmp_path, monkeypatch):
    first, last = refused(["cal"], tmp_path, monkeypatch)
    assert first.startswith(TOP_USAGE)
    assert last == ("error: argument command: invalid choice: 'cal' (choose from 'select', 'calibrate', 'report', "
                    "'demo', 'evaluate', 'delegate', 'plan', 'promote', 'pairs', 'drift', 'consensus-labels', "
                    "'select-pair', 'select-workflow', 'prices')")


@pytest.mark.parametrize("args,word", [
    (["Calibrate"], "'Calibrate'"),
    (["-"], "'-'"),
    ([""], "''"),
    (["it's"], '"it\'s"'),
    (["-", "--", "prices"], "'-'"),
    (["-1", "calibrate"], "'-1'"),
], ids=["case", "dash", "empty", "quote", "dash-dashdash-prices", "minus-one"])
def test_a_word_read_as_the_command_name_gets_the_quoted_line(args, word, tmp_path, monkeypatch):
    first, last = refused(args, tmp_path, monkeypatch)
    assert first.startswith(TOP_USAGE)
    assert last == invalid(word)


def test_the_word_after_a_dropped_dash_dash_gets_the_same_line_as_without_it(tmp_path, monkeypatch):
    # v1.1043's line and argparse's are one line from v1.1049
    assert refused(["--", "cal"], tmp_path, monkeypatch) == refused(["cal"], tmp_path, monkeypatch)


# --- a `--flavor` value -----------------------------------------------------------------------------------------------

def test_a_flavor_that_is_none_gets_the_line_written_out(tmp_path, monkeypatch):
    first, last = refused(["prices", "--check", "--flavor", "bogus"], tmp_path, monkeypatch)
    assert first.startswith(usage("prices")) and not first.startswith(TOP_USAGE)
    assert last == "error: argument --flavor: invalid choice: 'bogus' (choose from 'cost_effective', 'cost_blind')"


# --- every argument with choices -------------------------------------------------------------------------------------

def parsers():
    """(path, parser) of every parser ``_build_parser()`` makes, the top one first."""
    found = [("model-routing", cli._build_parser())]
    for path, parser in found:
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                found += [(path + " " + name, p) for name, p in action.choices.items()]
    return found


def with_choices():
    return [(path, parser, a) for path, parser in parsers() for a in parser._actions if a.choices is not None]


def test_the_arguments_with_choices_are_the_command_and_prices_flavor():
    assert [(path, a.dest) for path, _, a in with_choices()] == [("model-routing", "command"),
                                                                 ("model-routing prices", "flavor")]
    assert all(isinstance(p, cli._Parser) for _, p in parsers())


# parametrized over with_choices() from v1.1052 (row ARGS5a, review iter-1021 nit 1), where it took range(2) and a map
# of the two dests, so a third argument with choices failed only the list pin above
@pytest.mark.parametrize("path,parser,action", with_choices(),
                         ids=[f"{path}:{a.dest}" for path, _, a in with_choices()])
def test_a_word_that_is_no_choice_gets_the_line_with_each_choice_quoted(path, parser, action):
    with pytest.raises(argparse.ArgumentError) as caught:
        parser._check_value(action, "no such, choice")
    quoted = ", ".join("'" + c + "'" for c in action.choices)
    assert action.option_strings or action.metavar is None  # argparse names a positional by its metavar if it has one
    name = "/".join(action.option_strings) or action.dest
    assert str(caught.value) == f"argument {name}: invalid choice: 'no such, choice' (choose from {quoted})"
    for choice in action.choices:
        assert parser._check_value(action, choice) is None


# --- the spec --------------------------------------------------------------------------------------------------------

# restated at v1.1053 (row ARGS5b, review iter-1025 should-fix 1 and 2, review iter-1026 must-fix 1)
MAIN = ("- v1.1049 an invalid-choice line (row ARGS5, SCOUT iter 1020 probe; 10 v1.1043): to v1.1048 a word that is "
        "no choice of an argument, a word read as the command name or a `--flavor` value of `prices`, got "
        "argparse's own line, whose form turned on the Python release: 3.10.20, 3.11.15, 3.12.7 and 3.13.0 name the "
        "word and each choice as `repr` writes them and 3.14.4 the choices as `str` does, so `model-routing cal` "
        "exited 2 with `error: argument command: invalid choice: 'cal' (choose from 'select', 'calibrate', ...)` on "
        "the first four and `(choose from select, calibrate, ...)` on 3.14.4, and `prices --check --flavor bogus` "
        "with `(choose from 'cost_effective', 'cost_blind')` and `(choose from cost_effective, cost_blind)`, while "
        "from v1.1043 a word after a dropped `--` got `_invalid_command`'s quoted line on all five, so on 3.14.4 "
        "two lines of one refusal differed. The form turns on the patch release, not the minor version: by "
        "CPython's Lib/argparse.py `_check_value` at every release tag from v3.10.0 to v3.14.11, 3.10, 3.11, 3.12.0 "
        "to 3.12.7, 3.13.0, 3.13.14 on and 3.14.5 on join the choices by `repr` (the quoted releases below) and "
        "3.12.8 on, 3.13.1 to 3.13.13 and 3.14.0 to 3.14.4 by `str` (the unquoted releases), so the two lines "
        "differed on every unquoted release, 3.12.16, which CI's 3.12 job ran at ef009f7f, among them (restated at "
        "v1.1053, row ARGS5b, review iter-1025 should-fix 1 and 2 and iter-1026 must-fix 1, where it said on 3.14). "
        "From v1.1049 every parser of the CLI writes the line itself: `error: argument NAME: invalid choice: WORD "
        "(choose from 'A', 'B', ...)`, NAME as argparse names the argument (`command`, `--flavor`), WORD and each "
        "choice as `repr` writes them and the choices in the order the argument lists them, the form the quoted "
        "releases give, on each Python version CI runs, 3.10 to 3.14, so the line differs from argparse's own on "
        "the unquoted releases alone (restated at v1.1053, row ARGS5b, review iter-1025 should-fix 1 and 2 and "
        "iter-1026 must-fix 1, where it said the form 3.10 to 3.13 give). So `cal`, `Calibrate`, `-`, an empty "
        "word, `- -- prices` and `-1 calibrate` give the top usage line and the line of `'cal'`, `'Calibrate'`, "
        "`'-'`, `''`, `'-'` and `'-1'` with the 14 names quoted, `it's` the line of `\"it's\"`, and `prices --check "
        "--flavor bogus` prices' usage line and `error: argument --flavor: invalid choice: 'bogus' (choose from "
        "'cost_effective', 'cost_blind')`. Which words are refused is argparse's, as to v1.1048; only the line's "
        "words change. Exit 2, nothing on stdout and no file read or written, as before. v1.1043's `Unchanged` "
        "clause, which left `model-routing cal` to argparse's line, holds to v1.1048.")
# restated at v1.1052 (row ARGS5a, review iter-1021 should-fix 1)
# restated at v1.1053 (row ARGS5b, review iter-1025 should-fix 1 and 2, review iter-1026 must-fix 1)
WHY = ("  - v1.1049 why: v1.1043's reason, one outcome for a command line on every interpreter, holds for its error "
       "line too: a wrapper or a log search that matches one form misses the line on a host whose Python writes the "
       "other, and from v1.1043 it missed one of two lines of the same refusal on each unquoted release (restated "
       "at v1.1053, row ARGS5b, review iter-1025 should-fix 1 and 2 and iter-1026 must-fix 1, where it said on "
       "3.14). Of the two forms the quoted one is the one the quoted releases write, four of the five versions "
       "probed (all but 3.14.4) and of the five CI ran at ef009f7f (all but 3.12.16; restated at v1.1053, row "
       "ARGS5b, where it said four of the five versions), and `_invalid_command` writes, and its quotes mark where "
       "each choice starts and ends, which 3.14.4's list leaves to the `, ` between two (restated at v1.1052, row "
       "ARGS5a, review iter-1021 should-fix 1, where it said the quoted form shows an empty word and a choice with "
       "a space or a comma as given, though 3.14.4's argparse writes the word by `repr` too, so an empty word is "
       "`''` in both forms, and no choice of the CLI holds a space or a comma). The parser keeps argparse's own "
       "check of whether a word is a choice and replaces only its message, so no line that ran is refused and no "
       "refused line runs. Unchanged: every line whose words are choices; every other error line; `-h` and "
       "`--help`; the exit codes; every README transcript and evidence file; `model_routing.__all__`.")
# restated at v1.1052 (row ARGS5a, review iter-1021 nits 1 to 5)
# restated at v1.1053 (row ARGS5b, review iter-1025 should-fix 1 and 2, review iter-1026 must-fix 1)
CODE = ("  - v1.1049 code and tests: `_Parser._check_value` (model_routing/cli.py) calls argparse's and, when it "
        "raises `ArgumentError`, raises one for the same argument with `_invalid_choice(value, action.choices)`, "
        "the text after `argument NAME: `; argparse calls `_check_value` on the parser that reads the word, a "
        "`_Parser` for the top parser and every command's, on every Python version CI runs, and "
        "`_invalid_command`'s line is `argument command: ` and `_invalid_choice`'s. Tests "
        "(tests/test_cli_invalid_choice_v1_1049.py): `cal`, `Calibrate`, `-`, an empty word, `it's`, `- -- prices` "
        "and `-1 calibrate` give the top usage line and the invalid-choice line written out, and `prices --check "
        "--flavor bogus` prices' usage line and its line, each with stdout empty and the folder left empty; for "
        "every argument with choices of every parser `_build_parser()` makes, a word that is none of them gets the "
        "line of its name with each choice quoted, and each choice passes. On v1.1048's code 11 of the file's 17 "
        "tests fail on 3.14.4 (each line of a word that is no choice, the `--` comparison and both arguments' "
        "lines, since its argparse writes the choices without quotes) and none on 3.10.20, 3.11.15, 3.12.7 and "
        "3.13.0, whose argparse already gives each line they pin. From v1.1052 (row ARGS5a, review iter-1021 nits 1 "
        "to 5): the override rests on `_check_value`, a private method of argparse's, which each version CI runs "
        "defines once and calls only from `_get_values` (5 calls on 3.10 to 3.13 and 3 on 3.14 at every release tag "
        "from v3.10.0 to v3.14.11, a comment that names the method not counted), and of the `main` tests that run "
        "the CLI as it is only those on an unquoted release show that argparse calls the override, since on a "
        "quoted release argparse's own line is the one they pin; from v1.1053 a `main` test with `_invalid_choice` "
        "swapped for a marker shows it on every release, so a release that renamed the method or stopped calling it "
        "would fail that test on that release (restated at v1.1053, row ARGS5b, review iter-1025 should-fix 1 and 2 "
        "and iter-1026 must-fix 1, where it said only the `main` tests on 3.14.4 show it, since on 3.10 to 3.13 "
        "argparse's own line is the one they pin). 3.14's `suggest_on_error`, off unless a parser is built with it "
        "and set by no parser of the CLI, makes argparse write `invalid choice: 'calibrat', maybe you meant "
        "'calibrate'? (choose from select, calibrate)` on 3.14.0 to 3.14.4 and the same line ending `(choose from "
        "'select', 'calibrate')` on 3.14.5 on; the override writes the line above in its place, with no suggestion, "
        "since it keeps none of argparse's message. `_invalid_choice` takes `value: str` and `choices: "
        "Iterable[str]`. The walk of tests/test_cli_invalid_choice_v1_1049.py takes each argument `with_choices()` "
        "finds, NAME its option strings joined by `/` or, for a positional with no metavar, its dest, as argparse "
        "names it, where it took two by index and a map of their dests; tests/test_cli_invalid_choice_v1_1052.py "
        "pins through `main` the lines of `prices --check --flavor=`, `''`, and `prices --check --flavor cost_blind "
        "--flavor bogus`, `'bogus'`, the second value's choice check coming before v1.1020's given-twice check, "
        "which `--flavor cost_blind --flavor cost_effective` meets; on 3.14 the line of a `_Parser` built with "
        "`suggest_on_error=True`, quoted with no suggestion; the hints; the restated sentences; and the CHANGELOG "
        "and Status lines. On v1.1051's code 1 of the file's 7 tests fails on 3.10.20, 3.11.15, 3.12.7, 3.13.0 and "
        "3.14.4 (the hints, which v1.1051 lacks) and the rest pass, the `suggest_on_error` check skipped below "
        "3.14, since v1.1049's code already writes each line they pin. From v1.1053 (row ARGS5b, review iter-1025 "
        "should-fix 1 and 2, review iter-1026 must-fix 1 and should-fix 1 to 3): "
        "tests/test_cli_invalid_choice_v1_1053.py runs `cal` and `prices --check --flavor bogus` through `main` "
        "with `_invalid_choice` swapped for a marker that writes the word it is given and the number of choices, "
        "and pins `error: argument command: marker 'cal' of 14` and `error: argument --flavor: marker 'bogus' of 2` "
        "on every version CI runs; checks on the running interpreter that stock argparse quotes the choices, and so "
        "writes the CLI's line, exactly on a quoted release, for each release up to the last tag read (3.10.22, "
        "3.11.18, 3.12.16, 3.13.18 and 3.14.11), a later one skipped; and pins the restated sentences, the comments "
        "of model_routing/cli.py that name the releases, the CI42 comment of "
        "tests/test_cli_invalid_choice_v1_1052.py, and the CHANGELOG and Status lines. On v1.1052's code 4 of the "
        "file's 7 tests fail on 3.10.20, 3.11.15, 3.12.7, 3.13.0 and 3.14.4 (the sentences, the comments, the CI42 "
        "comment and the Status line) and the two marker runs and the release check pass, since v1.1049's code "
        "already calls the override.")
# restated at v1.1053 (row ARGS5b, review iter-1025 should-fix 1 and 2, review iter-1026 must-fix 1)
AMENDED = ("Unchanged: every command line whose first word is not `--`, `model-routing cal` among them (argparse's "
           "line, which 3.12.8 on, 3.13.1 to 3.13.13 and 3.14.0 to 3.14.4 wrote without quotes to v1.1048, while "
           "the other releases quote them; from v1.1049, row ARGS5, the CLI writes it in the 3.10 to 3.13 form); ")
CLAUSE = ("v1.1049, spec, code and tests: every invalid-choice line of the CLI names its word and each choice "
          "as `repr` writes them, so `model-routing cal` and `prices --check --flavor bogus` give one line on "
          "each Python version CI runs, where 3.14.4 wrote the choices without quotes (row ARGS5)")
LINE = ("- v1.1049 (2026-12-19): spec, code and tests (10, row ARGS5, SCOUT iter 1020 probe). Every parser of "
        "the CLI writes its invalid-choice line itself, the word and each choice as `repr` writes them, so "
        "`model-routing cal` and `prices --check --flavor bogus` give on 3.14 the line 3.10 to 3.13 give, "
        "where to v1.1048 its argparse wrote the choices without quotes; which words are refused is "
        "unchanged. No README transcript changes.")


def section_10():
    text = DESIGN.read_text(encoding="utf-8")
    return text, text[text.index("## 10. "):text.index("## 11. ")].split("\n")


@pytest.mark.parametrize("name", ["MAIN", "WHY", "CODE"])
def test_the_v1_1049_items_come_in_order_before_v1_1050_s(name):
    # named test_the_v1_1049_items_end_section_10_in_order until v1.1050 (row ARGS6), whose three items follow
    # them and end section 10
    text, lines = section_10()
    body = [x for x in lines if x.strip()]
    assert body[-51:-48] == [MAIN, WHY, CODE]  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert body[-52].startswith("  - v1.1044 code and tests: ")  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert body[-48].startswith("- v1.1050 plain usage and help text (row ARGS6")  # from v1.1050 (row ARGS6); v1.1062 (row NUM1); v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    x = {"MAIN": MAIN, "WHY": WHY, "CODE": CODE}[name]
    assert text.count(x) == 1
    assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000


def test_v1_1043_s_unchanged_clause_says_where_its_cal_line_stops():
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count(AMENDED) == 1
    assert "(argparse's line, which 3.14 writes without quotes); " not in text


def test_the_changelog_holds_v1_1049_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1049_and_the_status_line_leads_with_it until v1.1050 (row ARGS6),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1049_and_its_clause_comes_second_in_the_status_line until v1.1053 (row ARGS5b),
    # whose clause made v1.1049's the line's last, and
    # test_the_changelog_holds_v1_1049_and_its_clause_ends_the_status_line until v1.1054 (row ARGS6b),
    # whose clause pushed v1.1049's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-152] == LINE
    assert changelog[-153].startswith("- v1.1048 (2026-12-19): ")
    assert changelog[-151].startswith("- v1.1050 (2026-12-19): ")  # from v1.1050 (row ARGS6)
    assert sum(x.startswith("- v1.1049 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1049, " not in status and "(row ARGS5)" not in status  # from v1.1054 (row ARGS6b)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1044, " not in status and "(row ARGS4a)" not in status
    assert "; v1.1045, " not in status and "(row ARGS4b)" not in status  # from v1.1050 (row ARGS6)
    assert "; v1.1048, " not in status and "(row CAL5a)" not in status  # from v1.1053 (row ARGS5b)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
