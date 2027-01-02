"""DESIGN 10 v1.1043 (row ARGS4, review iter-1009 nit 1, SCOUT iter 1010 probe): `main` drops a first word `--`
itself and reads the next word as the command name, whatever it starts with. To v1.1042 argparse read that `--`,
and its reading turned on the Python release: 3.10.20, 3.11.15 and 3.13.0 took it as the command name and exited 2,
3.12.7 and 3.14.4 dropped it, so `model-routing -- calibrate ...` ran on one host and exited 2 on another. A next
word that is no command name gets the top usage line and one invalid-choice line, the 14 names in quotes on every
version (3.14's argparse writes them without), and `--` alone the line `model-routing` alone gives. The expected
lines are written out, never built by the code's own function. Committed ahead of the code (v1.1043 red commit).
"""

import sys

import pytest

from test_cli_unknown_words_v1_1036 import CAL, CHANGELOG, DESIGN, NO_DASH, TOP_USAGE, refused, run, usage

END = "; earlier versions are in CHANGELOG.md)"
NAMES = ("'select', 'calibrate', 'report', 'demo', 'evaluate', 'delegate', 'plan', 'promote', 'pairs', 'drift', "
         "'consensus-labels', 'select-pair', 'select-workflow', 'prices'")


def invalid(word):
    return f"error: argument command: invalid choice: {word} (choose from {NAMES})"


def outcome(args, tmp_path, monkeypatch):
    """(code, stdout, stderr lines) of ``args`` run in an empty folder, which is left empty."""
    monkeypatch.chdir(tmp_path)
    code, out, err = run(args)
    assert list(tmp_path.iterdir()) == [], args
    return code, out, err.splitlines()


# --- a command name after the `--` ----------------------------------------------------------------------------------

@pytest.mark.parametrize("args", [
    CAL + ["--out", "F"],
    ["report", "x.jsonl"],
    ["prices"],
    CAL + ["--outcomes"],
], ids=["calibrate-out", "report-no-log", "prices-no-check", "calibrate-no-value"])
def test_a_command_name_after_the_dash_dash_runs_as_the_line_without_it(args, tmp_path, monkeypatch):
    without = outcome(args, tmp_path, monkeypatch)
    assert without[0] == 2 and without[1] == ""
    assert outcome(["--"] + args, tmp_path, monkeypatch) == without


@pytest.mark.parametrize("args,command,line", [
    (CAL + ["--out", "F"], "calibrate", "error: unrecognized arguments: --out F; --out: did you mean --outcomes?"),
    (["report", "x.jsonl"], "report", "error: the following arguments are required: --log"),
], ids=["calibrate-out", "report-no-log"])
def test_the_probe_s_two_command_lines_name_the_command(args, command, line, tmp_path, monkeypatch):
    first, last = refused(["--"] + args, tmp_path, monkeypatch)
    assert first.startswith(usage(command)) and not first.startswith(TOP_USAGE)
    assert last == line


def test_a_command_after_the_dash_dash_runs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert run(["demo", "--out", "a"])[0] == 0
    code, out, err = run(["--", "demo", "--out", "b"])
    assert code == 0 and err == ""
    assert sorted(p.name for p in (tmp_path / "b").iterdir()) == sorted(p.name for p in (tmp_path / "a").iterdir())


# --- any other word after the `--` ---------------------------------------------------------------------------------

@pytest.mark.parametrize("word", ["--version", "-h", "--help", "--", "cal", "-x", "Calibrate"])
def test_a_word_that_is_no_command_name_gets_one_invalid_choice_line(word, tmp_path, monkeypatch):
    code, out, lines = outcome(["--", word, "calibrate"], tmp_path, monkeypatch)
    assert (code, out) == (2, "")
    assert lines[0].startswith(TOP_USAGE) and lines[-1] == invalid(repr(word))
    assert sum(x.startswith("error: ") for x in lines) == 1


def test_the_invalid_choice_line_is_written_out_for_dash_dash_version(tmp_path, monkeypatch):
    first, last = refused(["--", "--version"], tmp_path, monkeypatch)
    assert first.startswith(TOP_USAGE)
    assert last == ("error: argument command: invalid choice: '--version' (choose from 'select', 'calibrate', "
                    "'report', 'demo', 'evaluate', 'delegate', 'plan', 'promote', 'pairs', 'drift', 'consensus-labels', "
                    "'select-pair', 'select-workflow', 'prices')")


def test_a_word_with_a_quote_is_named_as_repr_writes_it(tmp_path, monkeypatch):
    first, last = refused(["--", "it's"], tmp_path, monkeypatch)
    assert last == invalid('"it\'s"')


def test_the_dash_dash_alone_gets_the_line_of_no_words(tmp_path, monkeypatch):
    alone = outcome([], tmp_path, monkeypatch)
    assert alone[0] == 2 and alone[1] == ""
    assert alone[2][-1] == "error: the following arguments are required: command"
    assert outcome(["--"], tmp_path, monkeypatch) == alone


# --- the `--` elsewhere, and argv None ------------------------------------------------------------------------------

def test_a_dash_dash_after_the_command_name_is_still_an_unknown_word(tmp_path, monkeypatch):
    first, last = refused(CAL + ["--"], tmp_path, monkeypatch)
    assert first.startswith(usage("calibrate"))
    assert last == "error: unrecognized arguments: --"


def test_only_the_first_dash_dash_is_dropped(tmp_path, monkeypatch):
    first, last = refused(["--", "--", "calibrate"], tmp_path, monkeypatch)
    assert first.startswith(TOP_USAGE) and last == invalid("'--'")
    first, last = refused(["--"] + CAL + ["--"], tmp_path, monkeypatch)
    assert first.startswith(usage("calibrate")) and last == "error: unrecognized arguments: --"


@pytest.mark.parametrize("args,command,line", [
    (["--", "--version"], None, invalid("'--version'")),
    (["--"] + CAL + ["--out", "F"], "calibrate",
     "error: unrecognized arguments: --out F; --out: did you mean --outcomes?"),
    (["--"], None, "error: the following arguments are required: command"),
], ids=["version", "calibrate-out", "alone"])
def test_argv_none_reads_sys_argv_the_same_way(args, command, line, tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["model-routing"] + args)
    first, last = refused(None, tmp_path, monkeypatch)
    assert first.startswith(TOP_USAGE if command is None else usage(command))
    assert last == line


def test_argv_is_not_changed(tmp_path, monkeypatch):
    argv = ["--", "--version"]
    refused(argv, tmp_path, monkeypatch)
    assert argv == ["--", "--version"]


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

MAIN = ("- v1.1043 a `--` before the command name (row ARGS4, review iter-1009 nit 1, SCOUT iter 1010 probe; "
        "10 v1.1036): to v1.1042 `main` handed a first word `--` to argparse, whose reading of it turned on "
        "the Python release: 3.10.20, 3.11.15 and 3.13.0 took the `--` as the command name, so `model-routing "
        "-- calibrate --results r.jsonl --stats s.json` exited 2 with `error: argument command: invalid "
        "choice: '--'` and the 14 names, and 3.12.7 and 3.14.4 dropped it and read `calibrate` as the command, "
        "so the same line ran; a job that hands its words on as `model-routing -- \"$@\"` ran on one host and "
        "exited 2 on another. From v1.1043 `main` drops a first word `--` itself, before argparse reads the "
        "line, and reads the next word as the command name, whatever it starts with. A command name gives the "
        "run the line gives without the `--`: `-- calibrate --results r.jsonl --stats s.json --out F` gives "
        "calibrate's usage line and `error: unrecognized arguments: --out F; --out: did you mean --outcomes?`, "
        "and `-- report x.jsonl` report's and `error: the following arguments are required: --log`. Any other "
        "word, one that starts with `-` included, gives the top usage line and `error: argument command: "
        "invalid choice: WORD (choose from 'select', 'calibrate', 'report', 'demo', 'evaluate', 'delegate', "
        "'plan', 'promote', 'pairs', 'drift', 'consensus-labels', 'select-pair', 'select-workflow', "
        "'prices')`, WORD as Python's `repr` writes it and the names in the order the usage line lists them, "
        "so `-- --version`, `-- -h`, `-- --` and `-- cal` each name the word after the `--`, never the `--` "
        "itself, and none prints the help. No word after it gives the top usage line and `error: the following "
        "arguments are required: command`, as `model-routing` alone does. Exit 2 in each refusal, nothing on "
        "stdout and no file read or written, on each Python version CI runs, 3.10 to 3.14. Only a first word "
        "is dropped: a `--` after the command name is a word of that command's parser, as v1.1042's sentence "
        "on the separator says (`calibrate --results r.jsonl --stats s.json --` gives `error: unrecognized "
        "arguments: --` on each version), and a `--` after another word before the command name is left to "
        "argparse, as to v1.1042: that word is `-h` or `--help`, which prints the help and exits 0, or one the "
        "top parser refuses, so the run exits 2 on each version, with a line that names the `--` as the "
        "command on 3.10.20, 3.11.15 and 3.13.0 and the refused word or the command's own error on 3.12.7 and "
        "3.14.4 (`--bogus=1 -- calibrate --results r.jsonl --stats s.json` gives `error: unrecognized "
        "arguments: --bogus=1` there).")
# its Unchanged clause amended at v1.1049 (row ARGS5)
# restated at v1.1053 (row ARGS5b, review iter-1025 should-fix 1 and 2, review iter-1026 must-fix 1)
WHY = ("  - v1.1043 why drop it: a job's command line should get one outcome on every interpreter, and of the two "
       "readings dropping the `--` refuses no line that runs today on 3.12.7 or 3.14.4, where taking it as a "
       "command name would make each such line exit 2 there. A `--` that ends the options before the operands is "
       "how a POSIX tool reads it, so the word after it is read as the command name even when it starts with `-`, "
       "the reading 3.12.7 and 3.14.4 give `-- --version` and `-- -h`. `main` does not rest on argparse's own "
       "handling of `--`, which changed between patch releases (3.13.0 refuses what 3.12.7 takes), and writes the "
       "invalid-choice line itself, in the form argparse gives a word that is no command name on 3.10, 3.11, 3.12.0 "
       "to 3.12.7, 3.13.0, 3.13.14 on and 3.14.5 on, so the line is the same on 3.12.8 on, 3.13.1 to 3.13.13 and "
       "3.14.0 to 3.14.4, whose argparse writes the names without quotes (restated at v1.1053, row ARGS5b, review "
       "iter-1025 should-fix 1 and 2 and iter-1026 must-fix 1, where it said the form 3.10 to 3.13 give and on "
       "3.14). Unchanged: every command line whose first word is not `--`, `model-routing cal` among them "
       "(argparse's line, which 3.12.8 on, 3.13.1 to 3.13.13 and 3.14.0 to 3.14.4 wrote without quotes to v1.1048, "
       "while the other releases quote them; from v1.1049, row ARGS5, the CLI writes it in the 3.10 to 3.13 form); "
       "`-h` and `--help`; the exit codes; every README transcript and evidence file; `model_routing.__all__`.")
CODE = ("  - v1.1043 code and tests: `main` (model_routing/cli.py) takes its words from `argv`, or "
        "`sys.argv[1:]` when `argv` is None, as argparse does, and when the first is `--` drops it and, when a "
        "next word is no command name, calls the top parser's `error` with `_invalid_command`'s line before "
        "`parse_args` reads anything. Tests (tests/test_cli_dashdash_v1_1043.py): `-- calibrate ...`, `-- "
        "report ...` and `-- prices` each give the exit code, stdout and stderr the line gives without the "
        "`--`, the probe's two with the command's usage line, and `-- demo --out b` writes the files `demo "
        "--out a` writes; `-- --version`, `-- -h`, `-- --help`, `-- --`, `-- cal`, `-- -x`, `-- Calibrate` and "
        "a word with a quote give the top usage line and the invalid-choice line written out; `--` alone the "
        "line of no words; `calibrate ... --` and `-- calibrate ... --` still `unrecognized arguments: --`; "
        "three lines through `sys.argv` with `argv` None; `argv` is left as given; each refusal with stdout "
        "empty and the folder left empty. On v1.1042's code 18 of the file's tests fail on 3.10.20, 3.11.15 "
        "and 3.13.0 (every case but `-- --`, `--` alone, `calibrate ... --` and the check that `argv` is left "
        "as given) and 11 on 3.14.4 (each case of a word after the `--` that is no command name, since its "
        "argparse writes the names without quotes), and none on 3.12.7, whose argparse already gives each line "
        "they pin.")
CLAUSE = ("v1.1043, spec, code and tests: `main` drops a first word `--` and reads the next as the command "
          "name, so `model-routing -- calibrate ...` runs as `calibrate ...` does on each Python version CI "
          "runs, where 3.10.20, 3.11.15 and 3.13.0 took the `--` as the command name and exited 2, and any "
          "other next word gets one invalid-choice line (row ARGS4)")
LINE = ("- v1.1043 (2026-12-19): spec, code and tests (10, row ARGS4, review iter-1009 nit 1). `main` drops a "
        "first word `--` itself and reads the next word as the command name, so `model-routing -- calibrate "
        "...` runs as `model-routing calibrate ...` does on every Python version CI runs, where to v1.1042 "
        "argparse took the `--` as the command name on some releases and exited 2; any other next word gets "
        "the top usage line and one `invalid choice` line, and `--` alone the line `model-routing` alone "
        "gives. No README transcript changes.")


def section_10():
    text = DESIGN.read_text(encoding="utf-8")
    return text, text[text.index("## 10. "):text.index("## 11. ")].split("\n")


@pytest.mark.parametrize("name", ["MAIN", "WHY", "CODE"])
def test_the_v1_1043_items_come_in_order_before_v1_1044_s(name):
    # named test_the_v1_1043_items_end_section_10_in_order until v1.1044 (row ARGS4a), whose three items follow
    # them and end section 10
    text, lines = section_10()
    body = [x for x in lines if x.strip()]
    assert body[-57:-54] == [MAIN, WHY, CODE]  # from v1.1050 (row ARGS6), whose three items ended section 10 until v1.1062; v1.1062 (row NUM1); v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    assert body[-54].startswith("- v1.1044 a `--` after another word before the command name (row ARGS4a")  # from v1.1062 (row NUM1), whose seven items end section 10; v1.1065 (row SAME4), whose five items end it; v1.1066 (row SAME4a), whose four items end it; v1.1071 (row NUM2), whose seven items end it; v1.1197 (row PROMEX1), whose eleven items end it; v1.1198 (row PROMCOMB1), whose eleven items end it
    x = {"MAIN": MAIN, "WHY": WHY, "CODE": CODE}[name]
    assert text.count(x) == 1
    assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1043_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1043_and_the_status_line_leads_with_it until v1.1044 (row ARGS4a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1043_and_its_clause_comes_second_in_the_status_line until v1.1047 (row ARGS3b),
    # whose clause made v1.1043's the line's last, and
    # test_the_changelog_holds_v1_1043_and_its_clause_ends_the_status_line until v1.1048 (row CAL5a),
    # whose clause pushed v1.1043's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-158] == LINE
    assert changelog[-159].startswith("- v1.1042 (2026-12-19): ")
    assert changelog[-157].startswith("- v1.1044 (2026-12-19): ")  # from v1.1044 (row ARGS4a)
    assert sum(x.startswith("- v1.1043 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1043, " not in status and "(row ARGS4)" not in status  # from v1.1048 (row CAL5a)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1038, " not in status and "(row CAL6d)" not in status
    assert "; v1.1039, " not in status and "(row T148)" not in status  # from v1.1044 (row ARGS4a)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
