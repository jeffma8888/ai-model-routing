"""DESIGN 10 v1.1036 (row ARGS3, SCOUT iter 1000): the parser that read a word no option or positional took refuses
it with its own usage line, so a word after a command name gets that command's, and the error line adds, for each
distinct `--` NAME (up to its first `=`) that is no option of that parser, `; NAME: did you mean OPTIONS?`, OPTIONS
the parser's long options that start with NAME, in sorted order, or when none does the one
`difflib.get_close_matches(NAME, options, n=1, cutoff=0.8)` returns; no clause when neither gives one.

To v1.1035 such a word was listed by the top parser, with its usage line, so `calibrate ... --out FILE`, which
v1.1027 took as `--outcomes`, named neither the command nor `--outcomes`. The expected lines below are written out,
or built from each parser's option list by `startswith`, never by the code's own function. Committed ahead of the
code (v1.1036 red commit).
"""

import argparse
import contextlib
import difflib
import io
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main
from test_cli_full_names_v1_1028 import fill

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
TOP_USAGE = "usage: model-routing [-h]"
CAL = ["calibrate", "--results", "r.jsonl", "--stats", "s.json"]
REP = ["report", "--log", "calls.jsonl"]


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def usage(command):
    return f"usage: model-routing {command} [-h]"


def commands():
    [sub] = [a for a in cli._build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    return sub.choices


def either(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " or " + names[-1]


def refused(args, tmp_path, monkeypatch):
    """Run ``args`` in an empty folder: exit 2, stdout empty, the folder left empty; returns (first, last) of stderr."""
    monkeypatch.chdir(tmp_path)
    code, out, err = run(args)
    assert (code, out) == (2, ""), args
    assert list(tmp_path.iterdir()) == [], args
    lines = err.splitlines()
    return lines[0], lines[-1]


# --- the probe ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("args,command,line", [
    (CAL + ["--out", "p-o.jsonl"], "calibrate",
     "error: unrecognized arguments: --out p-o.jsonl; --out: did you mean --outcomes?"),
    (REP + ["--opportunites"], "report",
     "error: unrecognized arguments: --opportunites; --opportunites: did you mean --opportunities?"),
    (REP + ["--opportunities", "--target-cost", "0.0001"], "report",
     "error: unrecognized arguments: --target-cost 0.0001; --target-cost: did you mean --target-cost-per-call?"),
], ids=["out-on-calibrate", "slip-on-report", "target-cost-prefix"])
def test_the_probe_s_three_refusals_name_the_command_and_the_option(args, command, line, tmp_path, monkeypatch):
    first, last = refused(args, tmp_path, monkeypatch)
    assert first.startswith(usage(command)) and not first.startswith(TOP_USAGE + " ")
    assert last == line


@pytest.mark.parametrize("args,line", [
    (CAL + ["--st", "x"], "error: unrecognized arguments: --st x; --st: did you mean --stale-lock-after or --stats?"),
    (REP + ["--s"], "error: unrecognized arguments: --s; --s: did you mean --shadow, --sides or --stats?"),
], ids=["two", "three"])
def test_a_prefix_of_two_or_more_options_names_each_and_no_single_one(args, line, tmp_path, monkeypatch):
    first, last = refused(args, tmp_path, monkeypatch)
    assert first.startswith(usage(args[0]))
    assert last == line


@pytest.mark.parametrize("given,line", [
    (["--out=x", "--out", "y"], "error: unrecognized arguments: --out=x --out y; --out: did you mean --outcomes?"),
    (["--out=a=b"], "error: unrecognized arguments: --out=a=b; --out: did you mean --outcomes?"),
    (["--res=r0.jsonl", "--out", "y"],
     "error: unrecognized arguments: --res=r0.jsonl --out y; --res: did you mean --results?; "
     "--out: did you mean --outcomes?"),
], ids=["twice-one-clause", "equals-in-value", "two-names-in-order"])
def test_the_equals_form_names_up_to_its_first_equals_and_a_name_gets_one_clause(given, line, tmp_path, monkeypatch):
    first, last = refused(CAL + given, tmp_path, monkeypatch)
    assert first.startswith(usage("calibrate"))
    assert last == line


def test_a_close_match_at_the_cut_off_and_names_with_none(tmp_path, monkeypatch):
    # DESIGN 10 v1.1036's scores, by hand: 2 * 4 / 10, 2 * 14 / 29 and 2 * 4 / 16, the last its words to v1.1041
    # (from v1.1042, row ARGS3a, it gives --root's, the closest: tests/test_cli_unknown_words_v1_1042.py)
    assert difflib.SequenceMatcher(None, "--lgo", "--log").ratio() == 0.8
    assert round(difflib.SequenceMatcher(None, "--opportunites", "--opportunities").ratio(), 4) == 0.9655
    assert difflib.SequenceMatcher(None, "--priors", "--policy").ratio() == 0.5
    assert refused(REP + ["--lgo"], tmp_path, monkeypatch)[1] == \
        "error: unrecognized arguments: --lgo; --lgo: did you mean --log?"
    assert refused(CAL + ["--lgo"], tmp_path, monkeypatch)[1] == "error: unrecognized arguments: --lgo"
    first, last = refused(["select-pair", "t", "--root", "a/b", "--leaf", "c/d", "--priors", "p.json"],
                          tmp_path, monkeypatch)
    assert (first.startswith(usage("select-pair")), last) == (True, "error: unrecognized arguments: --priors p.json")


@pytest.mark.parametrize("given", [["extra"], ["-x"], ["--=v"], ["-x", "--=v", "extra"]],
                         ids=["positional", "single-dash", "bare-dashes", "all-three"])
def test_a_word_that_is_no_dash_dash_name_gets_no_clause(given, tmp_path, monkeypatch):
    first, last = refused(CAL + given, tmp_path, monkeypatch)
    assert first.startswith(usage("calibrate"))
    assert last == "error: unrecognized arguments: " + " ".join(given)


# --- before the command name, and the order -------------------------------------------------------------------------

@pytest.mark.parametrize("before,line", [
    ("--bogus=1", "error: unrecognized arguments: --bogus=1"),
    ("--hel=1", "error: unrecognized arguments: --hel=1; --hel: did you mean --help?"),
], ids=["no-clause", "help-clause"])
def test_a_word_before_the_command_name_keeps_the_top_usage_line(before, line, tmp_path, monkeypatch):
    first, last = refused([before] + CAL, tmp_path, monkeypatch)
    assert first.startswith(TOP_USAGE) and not first.startswith(usage("calibrate"))
    assert last == line


def test_a_command_s_unknown_word_stops_the_run_before_a_top_one(tmp_path, monkeypatch):
    first, last = refused(["--bogus=1"] + CAL + ["--out", "x"], tmp_path, monkeypatch)
    assert first.startswith(usage("calibrate"))
    assert last == "error: unrecognized arguments: --out x; --out: did you mean --outcomes?"


@pytest.mark.parametrize("args,line", [
    (["calibrate", "--res", "r.jsonl", "--stats", "s.json"], "error: the following arguments are required: --results"),
    (CAL + ["--stats", "t.json", "--out", "x"], "error: argument --stats: given twice: 's.json', then 't.json'"),
    (["calibrate", "--hel"], "error: the following arguments are required: --results, --stats"),
], ids=["required", "given-twice", "help-prefix-alone"])
def test_an_error_met_while_the_command_s_parser_reads_still_comes_first(args, line, tmp_path, monkeypatch):
    first, last = refused(args, tmp_path, monkeypatch)
    assert first.startswith(usage("calibrate"))
    assert last == line


def test_help_by_its_full_name_only(tmp_path, monkeypatch):
    first, last = refused(CAL + ["--hel"], tmp_path, monkeypatch)
    assert last == "error: unrecognized arguments: --hel; --hel: did you mean --help?"
    out = io.StringIO()
    with contextlib.redirect_stdout(out), pytest.raises(SystemExit) as stop:
        main(["calibrate", "--help"])
    assert stop.value.code == 0 and out.getvalue().startswith(usage("calibrate"))


# --- every prefix of every option -----------------------------------------------------------------------------------

def test_every_prefix_of_an_option_that_is_no_option_names_each_option_it_starts(capsys):
    parser = cli._build_parser()
    seen, two = 0, 0
    for command, sub in commands().items():
        own = sorted({s for a in sub._actions for s in a.option_strings if s.startswith("--")})
        required = fill(sub)   # the v1.1028 walk's words: positionals, required options, a required group's first
        for option in own:
            for k in range(3, len(option)):
                prefix = option[:k]
                if prefix in own:
                    continue
                starts = [o for o in own if o.startswith(prefix)]
                two += len(starts) > 1
                for given in ([prefix, "v"], [f"{prefix}=v"]):
                    try:
                        parser.parse_args([command, *required, *given])
                    except cli._BadInput as exc:
                        line = str(exc)
                    else:
                        raise AssertionError((command, given))
                    assert line == ("unrecognized arguments: " + " ".join(given)
                                    + f"; {prefix}: did you mean {either(starts)}?"), (command, given)
                    seen += 1
    assert seen > 1800 and two > 100
    capsys.readouterr()


def test_the_top_parser_and_every_command_s_parser_refuse_their_own_words():
    assert cli._Parser.parse_known_args is not argparse.ArgumentParser.parse_known_args
    for command, sub in commands().items():
        assert type(sub) is cli._Parser, command
        with pytest.raises(cli._BadInput):
            with contextlib.redirect_stderr(io.StringIO()):
                sub.parse_known_args(["--no-such-option-anywhere"])


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

ITEMS = [
    "- v1.1036 an unknown word names its command and the option it starts (row ARGS3, SCOUT iter 1000; 10 v1.1028): to v1.1035 the words no option or positional of a command took were listed by the top parser once the command's parser had ended, so `--out FILE` on `calibrate`, which v1.1027 took as `--outcomes` and v1.1028 refuses, gave the top parser's usage line, which lists the 14 command names, and `error: unrecognized arguments: --out FILE`, naming neither the command whose options to read nor `--outcomes`, and a slip such as `--opportunites` on `report` got the same line. From v1.1036 the parser that read such a word refuses it with its own usage line: a word after the command name gets that command's (`usage: model-routing calibrate [-h]` and its options) and a word before it the top parser's, as before. The error line is `error: unrecognized arguments: WORDS`, WORDS as in v1.1028, then, for each distinct NAME among the words, in their order, NAME a word that starts with `--` and one more character at least, taken up to its first `=`, and no option of that parser, the clause `; NAME: did you mean OPTIONS?`: OPTIONS are the parser's long options that start with NAME, in sorted order, joined as `A`, `A or B` or `A, B or C`, or, when none does, the one long option `difflib.get_close_matches(NAME, options, n=1, cutoff=0.8)` returns, and a NAME that neither rule gives an option gets no clause. So `--out FILE` on `calibrate` gives `error: unrecognized arguments: --out FILE; --out: did you mean --outcomes?`, `--st S` there `; --st: did you mean --stale-lock-after or --stats?`, `--opportunites` on `report` `; --opportunites: did you mean --opportunities?` and `--target-cost 0.0001` there `; --target-cost: did you mean --target-cost-per-call?`. A word after the `--` separator that no positional takes is left as any other word and named by the same rule, and the `--` itself is among the words unless a positional took the word just before it or the one just after it, since argparse then hands the `--` to that positional and drops it (sentence added at v1.1042, row ARGS3a, review iter-1001 should-fix 4, and restated at v1.1047, row ARGS3b, review iter-1009 should-fix 1 and nit 5 and review iter-1016 must-fix 1, where it put the `--` among the words in every case and called the option check the condition above): `--` alone gets no clause, and nor does a NAME there that is an option of the parser, by the option check (NAME no option of that parser), so on `calibrate` `-- --outcomes F` gives `error: unrecognized arguments: -- --outcomes F`, `-- --out F` `error: unrecognized arguments: -- --out F; --out: did you mean --outcomes?` and a last word `--` `error: unrecognized arguments: --`, while on `select-pair`, whose one positional is the task, `--root a/b --leaf c/d -- t extra` gives `error: unrecognized arguments: extra`, `--root a/b --leaf c/d -- t --priors p` and `--root a/b --leaf c/d --json t -- --priors p` each `error: unrecognized arguments: --priors p`, the task's `t` just after the `--` or just before it, and `t --root a/b --leaf c/d -- --priors p`, with options between `t` and the `--`, `error: unrecognized arguments: -- --priors p`, each on every Python version CI runs, 3.10 to 3.14. Exit 2, nothing on stdout and no file read or written, as in v1.1028, since the refusal comes while `main` reads the command line, before any command code runs.",
    "  - v1.1036 why these clauses: the prefix rule names what v1.1027 took, so a job that gave a prefix before v1.1028 reads the full name it wrote for, and when the prefix starts two or more options it names each, as argparse's `ambiguous option` line did to v1.1027, since the line cannot know which the job meant and a short list lets the reader pick. The close match is for a slip of a letter or two in a name written out, and its cut-off is 0.8, above the 0.6 `get_close_matches` takes by default, so a name further than such a slip from every option gets no clause even where the default would name one: `--outcome-file` on `calibrate` scores 0.75 against `--outcomes`, its closest option (2 * 9 / 24), which the default names and 0.8 does not, and `--priors` on `select-pair` 0.5714 against `--root`, its closest (2 * 4 / 14), which neither names (restated at v1.1042, row ARGS3a, review iter-1001 should-fix 2, where it said a name sharing only `--` and a few letters with an option gets no clause and gave `--priors` 0.5 against `--policy`, which is not its closest option, so no example showed what 0.8 refuses that 0.6 names), while on `report` `--opportunites` scores 0.9655 against `--opportunities` and `--lgo` 0.8 against `--log`; a wrong option named would send the reader to one the job did not mean. A clause only names options and never takes one, so the run still exits 2, for v1.1028's reasons. A word that does not start with `--`, a single-dash word and a NAME of `--` alone get no clause, and the usage line still lists the parser's options.",
    "  - v1.1036 order and earlier words: a command's parser names its unknown words once it has read all of its own, so the errors v1.1028 lists as met while that parser reads still come first; and since the top parser hands every word after the command name to the command's parser and names its own unknown words only after that parser has ended, a command's unknown word stops the run before a word before the command name is named (`--bogus=1` before `calibrate` and `--out FILE` after it give calibrate's usage line and `error: unrecognized arguments: --out FILE; --out: did you mean --outcomes?`). v1.1028's words, the top parser's usage line and `error: unrecognized arguments: WORDS` for any unknown word, hold to v1.1035, and from v1.1036 for a word before the command name, with a clause by the rule above (`--hel=1` before the command gives `; --hel: did you mean --help?`). Unchanged: every command line that gives each option by its full name, in either form; positionals, flags, the options that repeat and v1.1020's given-twice line; `-h` and `--help`; command names (`cal` is still an `invalid choice`); the exit codes; every README transcript and evidence file; `model_routing.__all__`.",
    "  - v1.1036 code and tests: `_Parser.parse_known_args` (model_routing/cli.py) calls argparse's and, when words are left, `self.error(_unknown_words(self, words))`, so the top parser and every command's parser refuse their own unknown words with their own usage line; argparse's subparsers action calls a command's parser by `parse_known_args` on every Python version CI runs, 3.10 to 3.14, so `parse_args` meets no word left. Tests (tests/test_cli_unknown_words_v1_1036.py): the probe's three refusals with the command's usage line, stdout empty and the folder left empty; a prefix of two options and of three; a NAME given twice, the `=` form and two NAMEs in order; a close match at the cut-off and names with none; a positional left over, a single-dash word and `--=v`; a word before the command name with the top usage line; a command's unknown word before a top one; the errors met while the command's parser reads; and every prefix, three characters or more, of every long option of every command that is no option of it, named with each option it starts. From v1.1042 (row ARGS3a, review iter-1001 should-fix 1, 3 and 4) tests/test_cli_unknown_words_v1_1042.py adds `--outcome-file` on `calibrate`, for which `get_close_matches` at its default cut-off of 0.6 returns `--outcomes`, so it fails at 0.6; `outcomes` and `-outcomes`, which score 0.8889 and 0.9474 against `--outcomes`, so they fail without the `--` start check; and `-- --outcomes F` and `-- --out F`, the first failing without the option check (restated at v1.1047, row ARGS3b, review iter-1009 nit 5, where it had the default cut-off name `--outcomes` and called the option check the no-option check). From v1.1047 (row ARGS3b, review iter-1009 should-fix 1, nits 2 and 6, and review iter-1016 must-fix 1) tests/test_cli_unknown_words_v1_1047.py adds the four `select-pair` cases and the last word `--` above, the three with `t` next to the `--` failing under a parser that lists the `--` whenever it is given and the other two under one that never lists it, and the v1.1042 file's `closest` scores the option first, as `get_close_matches` does, since the ratio can turn on the order: `--outcome-file` scores 0.4 against `--workflows` that way and 0.32 the other. The v1.1028 tests of an unknown word after a command name, and those of tests/test_cli_once_v1_1020.py, tests/test_select_pair_cli.py, tests/test_select_workflow_cli.py and tests/test_session_cli.py, pin the command's usage line and the clause from v1.1036; v1.1028's walk of full names is unchanged.",
]
LINE = "- v1.1036 (2026-12-18): spec, code and tests (10, row ARGS3, SCOUT iter 1000). A word after a `model-routing` command name that no option or positional took gets that command's usage line, and the error line adds, for each `--` name, `; NAME: did you mean OPTIONS?` with the command's long options it starts or, when it starts none, the closest at a difflib cut-off of 0.8, where v1.1035 gave the top usage line and named neither the command nor an option. Exit 2, nothing read or written; full names, the exit codes and every README transcript are unchanged."
CLAUSE = "v1.1036, spec, code and tests: a word after a command name that no option took gets that command's usage line and an error clause naming the options its name starts, or the closest, where v1.1035 gave the top usage line and named neither (row ARGS3)"


def test_the_spec_items_follow_v1_1028_s_and_come_before_v1_1043_s():
    # named test_the_spec_items_follow_v1_1028_s_and_end_section_10 until v1.1043 (row ARGS4), whose three items
    # follow them and end section 10
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1028 code and tests: `_Parser.__init__` ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("- v1.1043 a `--` before the command name (row ARGS4")  # from v1.1043
    assert lines[at + 4 + len(ITEMS)].startswith("- v1.1044 a `--` after another word")  # from v1.1044 (row ARGS4a)
    assert lines[at + 7 + len(ITEMS)].startswith("- v1.1049 an invalid-choice line (row ARGS5")  # from v1.1049
    assert lines[at + 10 + len(ITEMS)].startswith("- v1.1050 plain usage and help text (row ARGS6")  # from v1.1050
    assert lines[at + 13 + len(ITEMS)].startswith("- v1.1062 whole numbers (row NUM1")  # from v1.1062 (row NUM1)
    assert lines[at + 20 + len(ITEMS)].startswith("- v1.1065 a symbolic link loop (row SAME4")  # from v1.1065 (row SAME4)
    assert lines[at + 25 + len(ITEMS)].startswith("- v1.1066 a chain of symbolic links too deep")  # from v1.1066 (row SAME4a)
    assert lines[at + 29 + len(ITEMS)].startswith("- v1.1071 fractional numbers (row NUM2")  # from v1.1071 (row NUM2)
    assert lines[at + 36 + len(ITEMS)].startswith("- v1.1197 `promote --workflow`'s `--exclude` IDs")  # from v1.1197 (row PROMEX1)
    assert lines[at + 47 + len(ITEMS)].startswith("- v1.1198 `promote --workflow`'s `--current` and ")  # from v1.1198 (row PROMCOMB1)
    assert lines[at + 58 + len(ITEMS):at + 60 + len(ITEMS)] == ["", "## 11. Demo (`demo.py`)"]  # from v1.1062 (row NUM1); v1.1065 (row SAME4); v1.1066 (row SAME4a); v1.1071 (row NUM2); v1.1197 (row PROMEX1); v1.1198 (row PROMCOMB1)
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1036_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1036_and_the_status_line_leads_with_it until v1.1037 (row OPP3),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1036_and_its_clause_comes_second_in_the_status_line until v1.1041 (row DOC117),
    # whose clause pushed v1.1036's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-167] == LINE
    assert changelog[-168].startswith("- v1.1035 (2026-12-18): ")
    assert changelog[-166].startswith("- v1.1037 (2026-12-18): ")  # from v1.1037 (row OPP3)
    assert sum(x.startswith("- v1.1036 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1036, " not in status and "(row ARGS3)" not in status  # from v1.1041 (row DOC117)
    assert "; v1.1032, " not in status and "(row DOC114)" not in status  # from v1.1037 (row OPP3)
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert "; v1.1031, " not in status and "(row STATS2)" not in status
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
