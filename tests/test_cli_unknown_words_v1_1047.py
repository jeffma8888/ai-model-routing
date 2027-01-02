"""DESIGN 10 v1.1047 (row ARGS3b, review iter-1009 should-fix 1, nits 2 to 7, review iter-1016 must-fix 1): the
`--` separator is among a command's unknown words unless a positional took the word just before it or the one just
after it, since argparse then hands the `--` to that positional and drops it, where v1.1042's sentence put it among them
in every case.

On `select-pair`, whose one positional is the task, `--root a/b --leaf c/d -- t extra` gives `unrecognized arguments:
extra`, and `... -- t --priors p` and `... --json t -- --priors p` (review iter-1016 must-fix 1) each `unrecognized
arguments: --priors p`, the `--` dropped since the task took `t` just after it or just before it; `t --root a/b --leaf
c/d -- --priors p`, options between `t` and the `--`, keeps it. A last word `--` on `calibrate` is the one word listed
(review iter-1009 nit 6). The three cases with `t` next to the `--` fail under a parser that lists the `--` whenever it
is given, the other two under one that never lists it (loop mutants, both kinds). Every line is the same on each Python
version CI runs, 3.10 to 3.14 (gates.py runs this file on all five). The expected lines are written out, never built by
the code's own function. Docs and tests: no library change.
"""

import argparse
import difflib

import pytest

import model_routing.cli as cli
from test_cli_unknown_words_v1_1036 import CAL, CHANGELOG, DESIGN, NO_DASH, refused, usage

END = "; earlier versions are in CHANGELOG.md)"
SP = ["--root", "a/b", "--leaf", "c/d"]


def select_pair():
    [sub] = [a for a in cli._build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    return sub.choices["select-pair"]


# --- a positional after the separator, or none --------------------------------------------------------------------

def test_select_pair_s_one_positional_is_the_task():
    assert [a.dest for a in select_pair()._actions if not a.option_strings] == ["task"]
    assert "--priors" not in {s for a in select_pair()._actions for s in a.option_strings}
    assert select_pair()._option_string_actions["--json"].nargs == 0  # a flag, so `--json t` leaves `t` to the task


@pytest.mark.parametrize("given,line", [
    (["select-pair"] + SP + ["--", "t", "extra"], "error: unrecognized arguments: extra"),
    (["select-pair"] + SP + ["--", "t", "--priors", "p"], "error: unrecognized arguments: --priors p"),
    (["select-pair"] + SP + ["--json", "t", "--", "--priors", "p"], "error: unrecognized arguments: --priors p"),
    (["select-pair", "t"] + SP + ["--", "--priors", "p"], "error: unrecognized arguments: -- --priors p"),
], ids=["task-after-the-separator", "task-after-then-an-option", "task-just-before-the-separator",
        "options-between-the-task-and-the-separator"])
def test_the_separator_is_listed_unless_the_task_s_word_is_next_to_it(given, line, tmp_path, monkeypatch):
    first, last = refused(given, tmp_path, monkeypatch)
    assert first.startswith(usage("select-pair"))
    assert last == line


def test_a_last_word_separator_is_the_one_word_listed(tmp_path, monkeypatch):
    first, last = refused(CAL + ["--"], tmp_path, monkeypatch)
    assert first.startswith(usage("calibrate"))
    assert last == "error: unrecognized arguments: --"


# --- the score's order (nit 2) ------------------------------------------------------------------------------------

def test_get_close_matches_scores_the_option_first():
    assert difflib.SequenceMatcher(None, "--workflows", "--outcome-file").ratio() == 0.4 == 2 * 5 / 25
    assert difflib.SequenceMatcher(None, "--outcome-file", "--workflows").ratio() == 0.32 == 2 * 4 / 25
    assert difflib.get_close_matches("--outcome-file", ["--workflows"], n=1, cutoff=0.35) == ["--workflows"]


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

SEP = (" A word after the `--` separator that no positional takes is left as any other word and named by the same "
       "rule, and the `--` itself is among the words unless a positional took the word just before it or the one "
       "just after it, since argparse then hands the `--` to that positional and drops it (sentence added at "
       "v1.1042, row ARGS3a, review iter-1001 should-fix 4, and restated at v1.1047, row ARGS3b, review iter-1009 "
       "should-fix 1 and nit 5 and review iter-1016 must-fix 1, where it put the `--` among the words in every "
       "case and called the option check the condition above): `--` alone gets no clause, and nor does a NAME "
       "there that is an option of the parser, by the option check (NAME no option of that parser), so on "
       "`calibrate` `-- --outcomes F` gives `error: unrecognized arguments: -- --outcomes F`, `-- --out F` `error:"
       " unrecognized arguments: -- --out F; --out: did you mean --outcomes?` and a last word `--` `error: "
       "unrecognized arguments: --`, while on `select-pair`, whose one positional is the task, `--root a/b --leaf "
       "c/d -- t extra` gives `error: unrecognized arguments: extra`, `--root a/b --leaf c/d -- t --priors p` and "
       "`--root a/b --leaf c/d --json t -- --priors p` each `error: unrecognized arguments: --priors p`, the "
       "task's `t` just after the `--` or just before it, and `t --root a/b --leaf c/d -- --priors p`, with "
       "options between `t` and the `--`, `error: unrecognized arguments: -- --priors p`, each on every Python "
       "version CI runs, 3.10 to 3.14.")
TESTS = (" From v1.1042 (row ARGS3a, review iter-1001 should-fix 1, 3 and 4) tests/test_cli_unknown_words_v1_1042.py"
         " adds `--outcome-file` on `calibrate`, for which `get_close_matches` at its default cut-off of 0.6 returns"
         " `--outcomes`, so it fails at 0.6; `outcomes` and `-outcomes`, which score 0.8889 and 0.9474 against "
         "`--outcomes`, so they fail without the `--` start check; and `-- --outcomes F` and `-- --out F`, the first"
         " failing without the option check (restated at v1.1047, row ARGS3b, review iter-1009 nit 5, where it had "
         "the default cut-off name `--outcomes` and called the option check the no-option check). From v1.1047 (row "
         "ARGS3b, review iter-1009 should-fix 1, nits 2 and 6, and review iter-1016 must-fix 1) "
         "tests/test_cli_unknown_words_v1_1047.py adds the four `select-pair` cases and the last word `--` above, "
         "the three with `t` next to the `--` failing under a parser that lists the `--` whenever it is given and "
         "the other two under one that never lists it, and the v1.1042 file's `closest` scores the option first, as "
         "`get_close_matches` does, since the ratio can turn on the order: `--outcome-file` scores 0.4 against "
         "`--workflows` that way and 0.32 the other.")
LINE = ("- v1.1047 (2026-12-19): docs and tests (10, row ARGS3b, review iter-1009 should-fix 1, nits 2 to 6). "
        "DESIGN 10's v1.1036 items say the `--` separator is among the unknown words unless a positional took the "
        "word just before or after it, and give the option check one name; tests pin four `select-pair` cases and a"
        " last word `--` on `calibrate`, which fail under a parser that lists the `--` whenever it is given or one "
        "that never lists it, and score the closest option first, as `get_close_matches` does. No function, message"
        " or output changes.")
CLAUSE = ("v1.1047, docs and tests: DESIGN 10 says the `--` separator is among the unknown words unless a positional "
          "took the word just before or after it, where v1.1042 said it always was, and tests pin a `select-pair` "
          "case of each kind and a last word `--` (row ARGS3b)")


def section_10():
    text = DESIGN.read_text(encoding="utf-8")
    return text, text[text.index("## 10. "):text.index("## 11. ")].split("\n")


def item(lines, prefix):
    [x] = [x for x in lines if x.startswith(prefix)]
    assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
    return x


def test_the_v1_1036_first_item_says_when_the_separator_is_listed():
    text, lines = section_10()
    x = item(lines, "- v1.1036 an unknown word names its command and the option it starts (row ARGS3, ")
    assert x.count("`; --target-cost: did you mean --target-cost-per-call?`." + SEP + " Exit 2, nothing on stdout ") == 1
    assert text.count(SEP) == 1
    assert "`--` itself among the words, and named" not in text and "by the condition above" not in text
    assert "unless a positional took a word after it" not in text  # the condition review iter-1016 must-fix 1 refuted


def test_the_v1_1036_tests_item_names_the_option_check_one_way_and_the_new_cases():
    text, lines = section_10()
    x = item(lines, "  - v1.1036 code and tests: ")
    assert x.count("named with each option it starts." + TESTS + " The v1.1028 tests of an unknown word ") == 1
    assert text.count(TESTS) == 1
    assert "no-option check." not in text and "the default cut-off of 0.6 would name" not in text


def test_the_changelog_holds_v1_1047_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1047_and_the_status_line_leads_with_it until v1.1048 (row CAL5a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1047_and_its_clause_comes_second_in_the_status_line until v1.1051 (row ARGS6a),
    # whose clause made v1.1047's the line's last, and
    # test_the_changelog_holds_v1_1047_and_its_clause_ends_the_status_line until v1.1052 (row ARGS5a),
    # whose clause pushed v1.1047's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-154] == LINE
    assert changelog[-155].startswith("- v1.1046 (2026-12-19): ")
    assert changelog[-153].startswith("- v1.1048 (2026-12-19): ")  # from v1.1048 (row CAL5a)
    assert sum(x.startswith("- v1.1047 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1047, " not in status and "(row ARGS3b)" not in status  # from v1.1052 (row ARGS5a)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1042, " not in status and "(row ARGS3a)" not in status
    assert "; v1.1043, " not in status and "(row ARGS4)" not in status  # from v1.1048 (row CAL5a)
    assert "; v1.1046, " not in status and "(row OPP3a)" not in status  # from v1.1051 (row ARGS6a)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
