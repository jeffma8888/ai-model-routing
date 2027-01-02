"""DESIGN 10 v1.1044 (row ARGS4a, iter 1011 probe): `main` drops the first `--` before the command name after other
words too, not only as the first word, and reads the next word as the command name. To v1.1043 argparse read such a
`--`, and its reading turned on the Python release: 3.10.20, 3.11.15 and 3.13.0 took it as the command name, 3.12.7
and 3.14.4 dropped it, so `model-routing --bogus=1 -- calibrate ...` named the `--` on three releases and `--bogus=1`
on two. Each line is checked against the line without the `--`, run on the same interpreter, and the lines that do not
turn on argparse's own wording are written out. Committed ahead of the code (v1.1044 red commit).
"""

import contextlib
import io
import sys

import pytest

from model_routing.cli import main
from test_cli_dashdash_v1_1043 import invalid, outcome
from test_cli_unknown_words_v1_1036 import CAL, CHANGELOG, DESIGN, NO_DASH, TOP_USAGE, refused, usage

END = "; earlier versions are in CHANGELOG.md)"


def helped(args, tmp_path, monkeypatch):
    """(code, stdout, stderr) of ``args`` run in an empty folder, which is left empty, where argparse prints the help
    and exits by ``SystemExit``."""
    monkeypatch.chdir(tmp_path)
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), pytest.raises(SystemExit) as exc:
        main(args)
    assert list(tmp_path.iterdir()) == [], args
    return exc.value.code, out.getvalue(), err.getvalue()


def the_help(tmp_path, monkeypatch):
    alone = helped(["-h"], tmp_path, monkeypatch)
    assert alone[0] == 0 and alone[1].startswith(TOP_USAGE) and alone[2] == ""
    return alone


# --- a command name after the `--` ----------------------------------------------------------------------------------

@pytest.mark.parametrize("before,args,command,line", [
    (["--bogus=1"], CAL, None, "error: unrecognized arguments: --bogus=1"),
    (["--bogus"], ["calibrate"], "calibrate", "error: the following arguments are required: --results, --stats"),
    (["-x", "-y"], CAL + ["--out", "F"], "calibrate",
     "error: unrecognized arguments: --out F; --out: did you mean --outcomes?"),
], ids=["bogus-value", "bogus", "two-words-and-the-command-s-own-word"])
def test_a_command_name_after_the_dash_dash_runs_as_the_line_without_it(before, args, command, line, tmp_path,
                                                                        monkeypatch):
    without = outcome(before + args, tmp_path, monkeypatch)
    assert without[:2] == (2, "")
    first = without[2][0]
    assert first.startswith(usage(command)) if command else first.startswith(TOP_USAGE)
    assert without[2][-1] == line
    assert outcome(before + ["--"] + args, tmp_path, monkeypatch) == without


def test_dash_h_before_the_dash_dash_and_a_command_name_prints_the_help(tmp_path, monkeypatch):
    assert helped(["-h", "--", "calibrate"], tmp_path, monkeypatch) == the_help(tmp_path, monkeypatch)


# --- any other word after the `--` ---------------------------------------------------------------------------------

@pytest.mark.parametrize("before,word", [
    (["--bogus"], "cal"),
    (["--bogus"], "--version"),
    (["--bogus=1"], "-h"),
    (["-x", "-y"], "Calibrate"),
    (["--bogus"], "--"),
], ids=["cal", "version", "dash-h", "two-words", "a-second-dash-dash"])
def test_a_word_that_is_no_command_name_gets_one_invalid_choice_line(before, word, tmp_path, monkeypatch):
    code, out, lines = outcome(before + ["--", word, "calibrate"], tmp_path, monkeypatch)
    assert (code, out) == (2, "")
    assert lines[0].startswith(TOP_USAGE) and lines[-1] == invalid(repr(word))
    assert sum(x.startswith("error: ") for x in lines) == 1


def test_the_invalid_choice_line_is_written_out_for_bogus_dash_dash_cal(tmp_path, monkeypatch):
    first, last = refused(["--bogus", "--", "cal"], tmp_path, monkeypatch)
    assert first.startswith(TOP_USAGE)
    assert last == ("error: argument command: invalid choice: 'cal' (choose from 'select', 'calibrate', 'report', "
                    "'demo', 'evaluate', 'delegate', 'plan', 'promote', 'pairs', 'drift', 'consensus-labels', "
                    "'select-pair', 'select-workflow', 'prices')")


@pytest.mark.parametrize("args", [
    ["-h", "--", "cal"],
    ["--bogus", "-h", "--", "cal"],
    ["--help", "--", "--version"],
], ids=["dash-h", "a-word-then-dash-h", "help"])
def test_the_help_before_the_dash_dash_is_printed_whatever_word_follows(args, tmp_path, monkeypatch):
    assert helped(args, tmp_path, monkeypatch) == the_help(tmp_path, monkeypatch)


@pytest.mark.parametrize("before,line", [
    (["--help=x"], "error: argument -h/--help: ignored explicit argument 'x'"),
    (["-1"], "error: argument command: invalid choice: '-1' (choose from "),
    (["-"], "error: argument command: invalid choice: '-' (choose from "),
], ids=["help-value", "negative-number", "dash-alone"])
def test_a_refusal_of_the_words_before_the_dash_dash_comes_first(before, line, tmp_path, monkeypatch):
    without = outcome(before + ["cal"], tmp_path, monkeypatch)
    assert without[:2] == (2, "") and without[2][0].startswith(TOP_USAGE)
    assert without[2][-1].startswith(line)
    assert outcome(before + ["--", "cal"], tmp_path, monkeypatch) == without


# --- no word after the `--`, and argv None ---------------------------------------------------------------------------

@pytest.mark.parametrize("before", [["--bogus"], ["--bogus=1", "-x"]], ids=["one-word", "two-words"])
def test_no_word_after_the_dash_dash_gives_the_run_of_the_words_before_it(before, tmp_path, monkeypatch):
    alone = outcome(before, tmp_path, monkeypatch)
    assert alone[:2] == (2, "") and alone[2][0].startswith(TOP_USAGE)
    assert alone[2][-1] == "error: the following arguments are required: command"
    assert outcome(before + ["--"], tmp_path, monkeypatch) == alone


def test_dash_h_and_a_last_dash_dash_print_the_help(tmp_path, monkeypatch):
    assert helped(["-h", "--"], tmp_path, monkeypatch) == the_help(tmp_path, monkeypatch)


def test_argv_none_reads_sys_argv_the_same_way(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["model-routing", "--bogus=1", "--"] + CAL)
    first, last = refused(None, tmp_path, monkeypatch)
    assert first.startswith(TOP_USAGE) and last == "error: unrecognized arguments: --bogus=1"


def test_argv_is_not_changed(tmp_path, monkeypatch):
    argv = ["--bogus", "--", "cal"]
    refused(argv, tmp_path, monkeypatch)
    assert argv == ["--bogus", "--", "cal"]


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

# amended at v1.1052 (row ARGS5a, review iter-1021 should-fix 2)
MAIN = ("- v1.1044 a `--` after another word before the command name (row ARGS4a, iter 1011 probe; 10 "
        "v1.1043): to v1.1043 `main` dropped only a first word `--` and left a `--` after another word before "
        "the command name to argparse, whose reading of it turned on the Python release as v1.1043 says of a "
        "first one: 3.10.20, 3.11.15 and 3.13.0 took the `--` as the command name, so `model-routing "
        "--bogus=1 -- calibrate --results r.jsonl --stats s.json` exited 2 with `error: argument command: "
        "invalid choice: '--'`, and 3.12.7 and 3.14.4 dropped it, so the same line gave `error: unrecognized "
        "arguments: --bogus=1` and `--bogus -- calibrate` calibrate's usage line and `error: the following "
        "arguments are required: --results, --stats`. From v1.1044 `main` drops the first `--` before the "
        "command name wherever it stands: the words before it, from the first, each start with `-` and none "
        "is `--`, and v1.1043's first word `--` is the case of none. The word after the dropped `--` is read "
        "as the command name whatever it starts with, as from v1.1043. A command name gives the run the line "
        "gives without the `--`, so the two lines above give the top usage line and `error: unrecognized "
        "arguments: --bogus=1`, and calibrate's usage line and its error, and `-h -- calibrate` prints the "
        "help and exits 0, on each version. No word after it gives the run of the words before it alone "
        "(`--bogus --` gives `error: the following arguments are required: command`, as `--bogus` does). Any "
        "other word gives v1.1043's invalid-choice line, naming that word, once the top parser has read the "
        "words before the `--` as it reads them on any line and found no refusal of its own: `-h` or `--help` "
        "among them prints the help and exits 0, as `-h cal` does, `--help=x` gets `error: argument "
        "-h/--help: ignored explicit argument 'x'`, and a word the top parser reads as an operand, `-1` or "
        "`-` alone, is named as the command, as without the `--`, in argparse's own line to v1.1048 and from "
        "v1.1049 (row ARGS5) in the CLI's, which `_Parser._check_value` writes (amended at v1.1052, row "
        "ARGS5a, review iter-1021 should-fix 2, where it said argparse's own line with no end, as v1.1043's "
        "`Unchanged` clause did until v1.1049 amended it); so `--bogus -- cal` and `--bogus -- --version` "
        "give the top usage line and the invalid-choice line of `'cal'` and of `'--version'`. Exit 2 in each "
        "refusal, nothing on stdout and no file read or written, on each Python version CI runs, 3.10 to "
        "3.14. Only the first `--` before the command name is dropped (`--bogus -- -- calibrate` names "
        "`'--'`), and a `--` after the command name is still a word of that command's parser. v1.1043's last "
        "sentence, which left this `--` to argparse, and its `Unchanged` clause for every line whose first "
        "word is not `--` hold to v1.1043.")
WHY = ("  - v1.1044 why: v1.1043's reason, one outcome for a command line on every interpreter, holds for a "
       "`--` after another word too. Here every such line exited 2 on each version already, since the top "
       "parser's only option is `-h`, which prints the help, so only the error line differed, and on "
       "3.10.20, 3.11.15 and 3.13.0 it named the `--`, a word the job need not change, where 3.12.7 and "
       "3.14.4 named the word to fix. Dropping the `--`, the reading of those two, makes each line refuse "
       "what the line without the `--` refuses. When the word after it is no command name the top parser "
       "reads the words before the `--` first, as argparse reads a line from its start, by argparse's own "
       "`parse_known_args`, so a word no option takes is not refused there before the command word is named, "
       "as `--bogus cal` names `cal`, and the help `-h` prints before any command name is printed here too. "
       "`main` rests on no argparse handling of `--`: no word it hands argparse before the command name is "
       "`--`. Unchanged: every line with no `--` before the command name; a `--` after it; v1.1043's first "
       "word `--`; `-h` and `--help`; the exit codes; every README transcript and evidence file; "
       "`model_routing.__all__`.")
CODE = ("  - v1.1044 code and tests: `_command_words` (model_routing/cli.py) finds the first word that does "
        "not start with `-` or is `--`, and when it is `--` drops it; when a next word is no command name it "
        "reads the words before it with argparse's `parse_known_args`, the command not required for that "
        "read, and then calls the top parser's `error` with `_invalid_command`'s line, before `parse_args` "
        "reads anything. Tests (tests/test_cli_dashdash_v1_1044.py): `--bogus=1 -- calibrate ...`, `--bogus "
        "-- calibrate` and `-x -y -- calibrate ... --out F` each give the exit code, stdout and stderr of the "
        "line without the `--`, with the usage line and the error line written out, and `-h -- calibrate` the "
        "help `-h` prints; `--bogus -- cal`, `--bogus -- --version`, `--bogus=1 -- -h`, `-x -y -- Calibrate` "
        "and `--bogus -- --`, each before `calibrate`, the top usage line and one invalid-choice line written "
        "out; `-h -- cal`, `--bogus -h -- cal` and `--help -- --version` the help; `--help=x -- cal`, `-1 -- "
        "cal` and `- -- cal` the line without the `--`; `--bogus --`, `--bogus=1 -x --` and `-h --` the run "
        "of the words before the `--` alone; a line through `sys.argv` with `argv` None; `argv` left as "
        "given; each refusal with stdout empty and the folder left empty. On v1.1043's code 9 of the file's "
        "tests fail on 3.10.20, 3.11.15 and 3.13.0 (the three lines of a command name, four of the five words "
        "that are no command name, all but `--bogus -- --`, the written-out line and the line through "
        "`sys.argv`), 6 on 3.14.4 (the five words that are no command name and the written-out line, since "
        "its argparse writes the names without quotes), and none on 3.12.7, whose argparse already gives each "
        "line they pin."
        # from v1.1045 (row ARGS4b): the item's last sentences
        " The read leaves the parser as `_build_parser()` makes it, the command required: `required` is set back to "
        "True in a `finally`, not to the value it found, whether the read ends normally and `_invalid_command`'s line "
        "is raised after it (`--bogus -- cal`), by `_BadInput` (`--help=x -- cal`, `-1 -- cal`, `- -- cal`) or by the "
        "help's `SystemExit` (`-h -- cal`, `--bogus --help -- cal`), so the parser still refuses `--bogus` with `the "
        "following arguments are required: command`, where one left with `required` False lists `--bogus` as an "
        "unrecognized word. `main` builds a fresh parser on each call, so no command line reaches a parser left "
        "otherwise, and each test of tests/test_cli_dashdash_v1_1044.py that runs a line, all through `main`, passes "
        "with the `finally` dropped. Tests (tests/test_cli_dashdash_parser_v1_1045.py) call `_command_words` on one "
        "parser from `_build_parser()` with each of those lines, with three it hands on unread (`--bogus -- calibrate`,"
        " `--bogus --`, `calibrate`) and with five lines in turn, and after each find the subparsers action's "
        "`required` True and `parse_args([\"--bogus\"])` refused with that line; of the file's 12 tests of the parser, "
        "a copy with the restore dropped fails 7, with it after the read but out of the `finally` 6, and with it only "
        "in an `except` of any exception 2, of `_BadInput` 4 and of `SystemExit` 5, on 3.10.20 and 3.14.4 (sentences "
        "added at v1.1045, row ARGS4b, review iter-1012 should-fix 1).")
CLAUSE = ("v1.1044, spec, code and tests: `main` drops the first `--` before the command name after other words "
          "too, so `--bogus=1 -- calibrate ...` refuses `--bogus=1` on each Python version CI runs, where "
          "3.10.20, 3.11.15 and 3.13.0 named the `--` as the command (row ARGS4a)")
LINE = ("- v1.1044 (2026-12-19): spec, code and tests (10, row ARGS4a). `main` drops the first `--` before "
        "the command name after other words too, not only as the first word, and reads the next word as the "
        "command name, so `model-routing --bogus=1 -- calibrate ...` refuses `--bogus=1` on every Python "
        "version CI runs, where to v1.1043 argparse named the `--` as the command on some releases; any other "
        "next word gets v1.1043's invalid-choice line once the words before the `--` give no refusal of their "
        "own. No README transcript changes.")


def section_10():
    text = DESIGN.read_text(encoding="utf-8")
    return text, text[text.index("## 10. "):text.index("## 11. ")].split("\n")


@pytest.mark.parametrize("name", ["MAIN", "WHY", "CODE"])
def test_the_v1_1044_items_come_in_order_before_v1_1049_s(name):
    # named test_the_v1_1044_items_end_section_10_in_order until v1.1049 (row ARGS5), whose three items follow
    # them and end section 10
    text, lines = section_10()
    body = [x for x in lines if x.strip()]
    assert body[-54:-51] == [MAIN, WHY, CODE]  # from v1.1050 (row ARGS6), whose three items ended section 10 until v1.1062; v1.1062 (row NUM1); v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert body[-55].startswith("  - v1.1043 code and tests: ")  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert body[-51].startswith("- v1.1049 an invalid-choice line (row ARGS5")  # from v1.1050 (row ARGS6); v1.1062 (row NUM1); v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    x = {"MAIN": MAIN, "WHY": WHY, "CODE": CODE}[name]
    assert text.count(x) == 1
    assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1044_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1044_and_the_status_line_leads_with_it until v1.1045 (row ARGS4b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1044_and_its_clause_comes_second_in_the_status_line until v1.1048 (row CAL5a),
    # whose clause made v1.1044's the line's last, and
    # test_the_changelog_holds_v1_1044_and_its_clause_ends_the_status_line until v1.1049 (row ARGS5),
    # whose clause pushed v1.1044's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-157] == LINE
    assert changelog[-158].startswith("- v1.1043 (2026-12-19): ")
    assert changelog[-156].startswith("- v1.1045 (2026-12-19): ")  # from v1.1045 (row ARGS4b)
    assert sum(x.startswith("- v1.1044 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1044, " not in status and "(row ARGS4a)" not in status  # from v1.1049 (row ARGS5)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1039, " not in status and "(row T148)" not in status
    assert "; v1.1040, " not in status and "(row STATS1d)" not in status  # from v1.1045 (row ARGS4b)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
