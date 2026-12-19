"""DESIGN 10 v1.1042 (row ARGS3a, review iter-1001 should-fix 1 to 4): cases that pin three checks of v1.1036's
unknown-word clause, each of which a mutant passed through every v1.1036 test.

(1) the cut-off from below: every v1.1036 case with no clause scored under 0.6 against its closest option, so a
cut-off lowered to difflib's default passed; `--outcome-file` on `calibrate` scores 0.75 against `--outcomes`.
(2) DESIGN 10's cut-off example gave `--priors` 0.5 against `--policy`, not its closest option; it now gives
`--outcome-file`'s score and `--priors`' against `--root`, its closest. (3) the `--` start check: `extra`, `-x` and
`--=v` passed without it; `outcomes` and `-outcomes` score over 0.8 against `--outcomes`. (4) the no-option check:
only a word after the `--` separator reached it. The expected lines are written out, never built by the code's own
function. Docs and tests: no library change.
"""

import argparse
import difflib

import pytest

import model_routing.cli as cli
from test_cli_unknown_words_v1_1036 import CAL, CHANGELOG, DESIGN, NO_DASH, refused, usage

END = "; earlier versions are in CHANGELOG.md)"


def options(command):
    [sub] = [a for a in cli._build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    return sorted({s for a in sub.choices[command]._actions for s in a.option_strings if s.startswith("--")})


def closest(name, command):
    """(score, option) of the command's long option that scores highest against ``name``."""
    return max((difflib.SequenceMatcher(None, name, o).ratio(), o) for o in options(command))


# --- (1) the cut-off from below -------------------------------------------------------------------------------------

def test_a_name_the_default_cut_off_would_name_gets_no_clause(tmp_path, monkeypatch):
    own = options("calibrate")
    assert not [o for o in own if o.startswith("--outcome-file")]
    assert closest("--outcome-file", "calibrate") == (0.75, "--outcomes") == (2 * 9 / 24, "--outcomes")
    assert difflib.get_close_matches("--outcome-file", own, n=1) == ["--outcomes"]  # difflib's default, 0.6
    assert difflib.get_close_matches("--outcome-file", own, n=1, cutoff=0.8) == []
    first, last = refused(CAL + ["--outcome-file", "x"], tmp_path, monkeypatch)
    assert first.startswith(usage("calibrate"))
    assert last == "error: unrecognized arguments: --outcome-file x"


# --- (2) the restated example ---------------------------------------------------------------------------------------

def test_the_closest_option_to_priors_on_select_pair_is_root_under_either_cut_off(tmp_path, monkeypatch):
    score, option = closest("--priors", "select-pair")
    assert (round(score, 4), option, score) == (0.5714, "--root", 2 * 4 / 14)
    assert difflib.SequenceMatcher(None, "--priors", "--policy").ratio() == 0.5  # v1.1036's words to v1.1041
    assert difflib.get_close_matches("--priors", options("select-pair"), n=1) == []
    first, last = refused(["select-pair", "t", "--root", "a/b", "--leaf", "c/d", "--priors", "p.json"],
                          tmp_path, monkeypatch)
    assert (first.startswith(usage("select-pair")), last) == (True, "error: unrecognized arguments: --priors p.json")


# --- (3) the `--` start check ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("word,score", [("outcomes", 2 * 8 / 18), ("-outcomes", 2 * 9 / 19)],
                         ids=["no-dash", "one-dash"])
def test_a_word_with_one_dash_or_none_gets_no_clause_though_it_scores_over_the_cut_off(word, score, tmp_path,
                                                                                         monkeypatch):
    assert closest(word, "calibrate") == (score, "--outcomes")
    assert (round(2 * 8 / 18, 4), round(2 * 9 / 19, 4)) == (0.8889, 0.9474)
    assert difflib.get_close_matches(word, options("calibrate"), n=1, cutoff=0.8) == ["--outcomes"]
    first, last = refused(CAL + [word], tmp_path, monkeypatch)
    assert first.startswith(usage("calibrate"))
    assert last == "error: unrecognized arguments: " + word


# --- (4) a word after the separator ---------------------------------------------------------------------------------

@pytest.mark.parametrize("given,line", [
    (["--", "--outcomes", "F"], "error: unrecognized arguments: -- --outcomes F"),
    (["--", "--out", "F"], "error: unrecognized arguments: -- --out F; --out: did you mean --outcomes?"),
], ids=["an-option", "a-prefix"])
def test_a_word_after_the_separator_is_left_as_any_other(given, line, tmp_path, monkeypatch):
    assert "--outcomes" in options("calibrate") and "--out" not in options("calibrate")
    first, last = refused(CAL + given, tmp_path, monkeypatch)
    assert first.startswith(usage("calibrate"))
    assert last == line


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

SEP = (" A word after the `--` separator that no positional takes is left as any other word, `--` itself among the "
       "words, and named by the same rule (sentence added at v1.1042, row ARGS3a, review iter-1001 should-fix 4): "
       "`--` alone gets no clause, and nor does a NAME there that is an option of the parser, by the condition "
       "above, so `-- --outcomes F` on `calibrate` gives `error: unrecognized arguments: -- --outcomes F` and "
       "`-- --out F` there `error: unrecognized arguments: -- --out F; --out: did you mean --outcomes?`, on each "
       "Python version CI runs, 3.10 to 3.14.")
WHY = ("so a name further than such a slip from every option gets no clause even where the default would name "
       "one: `--outcome-file` on `calibrate` scores 0.75 against `--outcomes`, its closest option (2 * 9 / 24), "
       "which the default names and 0.8 does not, and `--priors` on `select-pair` 0.5714 against `--root`, its "
       "closest (2 * 4 / 14), which neither names (restated at v1.1042, row ARGS3a, review iter-1001 should-fix "
       "2, where it said a name sharing only `--` and a few letters with an option gets no clause and gave "
       "`--priors` 0.5 against `--policy`, which is not its closest option, so no example showed what 0.8 "
       "refuses that 0.6 names), while on `report`")
TESTS = (" From v1.1042 (row ARGS3a, review iter-1001 should-fix 1, 3 and 4) tests/test_cli_unknown_words_v1_1042.py "
         "adds `--outcome-file` on `calibrate`, which the default cut-off of 0.6 would name `--outcomes`, so it fails "
         "at 0.6; `outcomes` and `-outcomes`, which score 0.8889 and 0.9474 against `--outcomes`, so they fail "
         "without the `--` start check; and `-- --outcomes F` and `-- --out F`, the first failing without the "
         "no-option check.")
LINE = ("- v1.1042 (2026-12-19): docs and tests (10, row ARGS3a, review iter-1001 should-fix 1 to 4). Tests pin "
        "three checks of v1.1036's unknown-word clause that a mutant passed: the 0.8 cut-off from below, the `--` "
        "start check and the option check, which a word after the `--` separator reaches; DESIGN 10's v1.1036 "
        "items say such a word is left as any other word and give the closest option's score in the cut-off "
        "example. No function, message or output changes.")
CLAUSE = ("v1.1042, docs and tests: tests pin v1.1036's cut-off from below, its `--` start check and its option "
          "check, which a word after the `--` separator reaches, and DESIGN 10 says such a word is left as any other "
          "and gives the closest option's score (row ARGS3a)")


def section_10():
    text = DESIGN.read_text(encoding="utf-8")
    return text, text[text.index("## 10. "):text.index("## 11. ")].split("\n")


def item(lines, prefix):
    [x] = [x for x in lines if x.startswith(prefix)]
    assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
    return x


def test_the_v1_1036_first_item_says_a_word_after_the_separator_is_left_as_any_other():
    text, lines = section_10()
    x = item(lines, "- v1.1036 an unknown word names its command and the option it starts (row ARGS3, ")
    assert x.count("`; --target-cost: did you mean --target-cost-per-call?`." + SEP + " Exit 2, nothing on stdout ") == 1
    assert text.count(SEP) == 1


def test_the_cut_off_example_gives_the_closest_option_s_score():
    text, lines = section_10()
    x = item(lines, "  - v1.1036 why these clauses: ")
    assert x.count("and its cut-off is 0.8, above the 0.6 `get_close_matches` takes by default, " + WHY
                   + " `--opportunites` scores 0.9655 against `--opportunities` and `--lgo` 0.8 against `--log`;") == 1
    assert "scores 0.5 against `--policy`" not in text and "shares only `--` and a few letters" not in text
    assert text.count(WHY) == 1


def test_the_v1_1036_tests_item_names_the_new_cases():
    text, lines = section_10()
    x = item(lines, "  - v1.1036 code and tests: ")
    assert x.count("named with each option it starts." + TESTS + " The v1.1028 tests of an unknown word ") == 1
    assert text.count("tests/test_cli_unknown_words_v1_1042.py") == 1


def test_the_changelog_holds_v1_1042_and_its_clause_ends_the_status_line():
    # named test_the_changelog_ends_with_v1_1042_and_the_status_line_leads_with_it until v1.1043 (row ARGS4),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1042_and_its_clause_comes_second_in_the_status_line until v1.1046 (row OPP3a),
    # whose clause made v1.1042's the line's last
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-5] == LINE
    assert changelog[-6].startswith("- v1.1041 (2026-12-19): ")
    assert changelog[-4].startswith("- v1.1043 (2026-12-19): ")  # from v1.1043 (row ARGS4)
    assert sum(x.startswith("- v1.1042 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1046, 2026-12-19 (v1.1046, ")  # the newest version leads (each version moves this pin)
    assert status.count("(row ARGS4); " + CLAUSE + "; earlier versions are in CHANGELOG.md)") == 1  # from v1.1046 (row OPP3a), the line's last
    assert status.endswith(" (row ARGS3a)" + END)  # from v1.1046 (row OPP3a)
    assert "; v1.1037, " not in status and "(row OPP3)" not in status
    assert "; v1.1038, " not in status and "(row CAL6d)" not in status  # from v1.1043 (row ARGS4)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
