"""DESIGN 10 v1.1050 (row ARGS6, SCOUT iter 1020 probe): the CLI's usage and help text is plain on every Python
version CI runs. To v1.1049 it was argparse's, and 3.14's argparse colors it under `FORCE_COLOR=1` or `PYTHON_COLORS=1`
(and on a terminal), so 3.14.4 wrote ANSI escape codes into the usage lines and the `-h` text, where 3.10.20 to 3.13.0,
whose argparse has no color, never did. Each run is checked against the same run with none of the color variables
set, on the same interpreter, and for the escape character. Committed ahead of the code (v1.1050 red commit).
"""

import argparse
import contextlib
import io
import sys

import pytest

from model_routing import cli
from test_cli_unknown_words_v1_1036 import CHANGELOG, DESIGN, NO_DASH, TOP_USAGE, usage

END = "; earlier versions are in CHANGELOG.md)"
COLOR_VARS = ("FORCE_COLOR", "NO_COLOR", "PYTHON_COLORS")
ESC = "\x1b"


def outcome(args, env, tmp_path, monkeypatch):
    """(code, stdout, stderr) of ``args`` run in an empty folder, which is left empty, with only ``env`` of the three
    color variables set; a run that prints the help ends by ``SystemExit``, whose code is the exit code."""
    for name in COLOR_VARS:
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.chdir(tmp_path)
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(args)
        except SystemExit as exc:
            code = exc.code
    assert list(tmp_path.iterdir()) == [], args
    return code, out.getvalue(), err.getvalue()


# --- a run with color forced ------------------------------------------------------------------------------------------

CAL = ["calibrate", "--results", "r.jsonl", "--stats", "s.json", "extra"]


@pytest.mark.parametrize("env", [{"FORCE_COLOR": "1"}, {"PYTHON_COLORS": "1"}], ids=["force-color", "python-colors"])
@pytest.mark.parametrize("args,code,first,where", [
    (["cal"], 2, TOP_USAGE, "stderr"),
    (["prices", "--check", "--flavor", "bogus"], 2, usage("prices"), "stderr"),
    (CAL, 2, usage("calibrate"), "stderr"),
    (["-h"], 0, TOP_USAGE, "stdout"),
    (["prices", "-h"], 0, usage("prices"), "stdout"),
], ids=["cal", "prices-flavor-bogus", "calibrate-extra", "help", "prices-help"])
def test_a_run_with_color_forced_writes_the_bytes_of_a_run_without(args, code, first, where, env, tmp_path,
                                                                    monkeypatch):
    plain = outcome(args, {}, tmp_path, monkeypatch)
    text, other = (plain[1], plain[2]) if where == "stdout" else (plain[2], plain[1])
    assert plain[0] == code and text.startswith(first) and other == ""
    assert ESC not in plain[1] + plain[2]
    assert outcome(args, env, tmp_path, monkeypatch) == plain


# --- every parser ---------------------------------------------------------------------------------------------------

def parsers():
    """Every parser ``_build_parser()`` makes: the top parser, then each command's."""
    found = [cli._build_parser()]
    for parser in found:
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                found += list(action.choices.values())
    return found


def test_every_parser_is_the_cli_s_with_color_off_where_it_has_the_attribute():
    found = parsers()
    assert len(found) == 15 and all(isinstance(p, cli._Parser) for p in found)
    assert [vars(p).get("color", False) for p in found] == [False] * 15


def test_a_caller_s_color_keyword_is_overridden_where_argparse_takes_it():
    kwargs = {"color": True} if sys.version_info >= (3, 14) else {}
    assert vars(cli._Parser(prog="model-routing", **kwargs)).get("color", False) is False


# --- the spec --------------------------------------------------------------------------------------------------------

MAIN = ("- v1.1050 plain usage and help text (row ARGS6, SCOUT iter 1020 probe; 10 v1.1049): to v1.1049 the "
        "CLI's usage lines and its `-h` text were argparse's, and 3.14's argparse colors them unless told not "
        "to: under `FORCE_COLOR=1`, or `PYTHON_COLORS=1`, or on a terminal with neither `NO_COLOR` nor "
        "`PYTHON_COLORS=0` set, 3.14.4 wrote 8 ANSI escape sequences on stderr for `model-routing cal`, 32 "
        "for `prices --check --flavor bogus` (14 of them in its usage line's first line, around `usage:` and "
        "the command name) and 23 for `calibrate --results r.jsonl --stats s.json extra`, and 46 on stdout "
        "for `-h` and 72 for `prices -h`, while 3.10.20, 3.11.15, 3.12.7 and 3.13.0, whose argparse has no "
        "color, wrote none; the `error:` line, which `main` prints itself, had none on any. From v1.1050 the "
        "CLI's output is never colored: every parser of the CLI is built with argparse's `color` off where "
        "the argparse in use takes that keyword (3.14 on), so a run under `FORCE_COLOR=1` or "
        "`PYTHON_COLORS=1` writes the bytes a run without it writes, on each Python version CI runs, 3.10 to "
        "3.14, and `NO_COLOR` and `PYTHON_COLORS=0` have nothing left to turn off. Every word, line and exit "
        "code is as before; only the escape codes go.")
WHY = ("  - v1.1050 why: the CLI's text is read by programs as well as people: a wrapper or a log search that "
       "matches `usage: model-routing prices`, and the tests and README transcripts that pin its bytes. Under "
       "`FORCE_COLOR`, a variable many tools read to keep color in a log that is no terminal, 3.14's escape "
       "codes split those words, so such a match misses on 3.14 alone, where v1.1043's reason, one outcome "
       "for a command line on every interpreter, asks for one. Of the two outcomes the row allowed, color "
       "kept with `NO_COLOR` named as the way to turn it off, or color off, color off needs nothing of the "
       "caller and gives the same bytes on every version; a person at a terminal loses only the colors 3.14 "
       "added. Unchanged: every word and line the CLI writes; the exit codes; the `error:` line; every README "
       "transcript and evidence file; `model_routing.__all__`.")
CODE = ("  - v1.1050 code and tests: `_Parser.__init__` (model_routing/cli.py) passes `color=False` whatever "
        "the caller passes, as it passes `allow_abbrev=False`, when `_ARGPARSE_COLOR` is true, that is when "
        "`inspect.signature(argparse.ArgumentParser.__init__)` has a `color` parameter, read once at import; "
        "argparse builds every command's parser with the `_Parser` class (`parser_class=_Parser`), so the top "
        "parser and every command's are plain, and on 3.14 `add_parser`'s own `color` keyword is overridden "
        "too. Tests (tests/test_cli_plain_text_v1_1050.py): `cal`, `prices --check --flavor bogus`, "
        "`calibrate --results r.jsonl --stats s.json extra`, `-h` and `prices -h`, each run under "
        "`FORCE_COLOR=1` and under `PYTHON_COLORS=1`, with `NO_COLOR` unset, write the exit code, stdout and "
        "stderr of the same run with none of the three set, and no escape character; and every parser "
        "`_build_parser()` makes is a `_Parser` with `color` off where it has the attribute. On v1.1049's "
        "code 12 of the file's 16 tests fail on 3.14.4 (the ten runs with color forced, the parser walk and "
        "the caller's keyword, since its argparse colors the text) and none on 3.10.20, 3.11.15, 3.12.7 and "
        "3.13.0, whose argparse has no color.")
CLAUSE = ("v1.1050, spec, code and tests: the CLI's usage and help text is plain on each Python version CI "
          "runs, every parser built with argparse's `color` off where it takes the keyword, so a run under "
          "`FORCE_COLOR=1` writes the bytes a run without it writes, where 3.14.4 wrote ANSI color codes into "
          "them (row ARGS6)")
LINE = ("- v1.1050 (2026-12-19): spec, code and tests (10, row ARGS6, SCOUT iter 1020 probe). Every parser of "
        "the CLI is built with argparse's `color` off where the argparse in use takes the keyword, so on 3.14 "
        "the usage and help text is plain under `FORCE_COLOR=1` or `PYTHON_COLORS=1`, as on 3.10 to 3.13, "
        "where to v1.1049 its argparse wrote ANSI color codes into it; no word, line or exit code changes. No "
        "README transcript changes.")


def section_10():
    text = DESIGN.read_text(encoding="utf-8")
    return text, text[text.index("## 10. "):text.index("## 11. ")].split("\n")


@pytest.mark.parametrize("name", ["MAIN", "WHY", "CODE"])
def test_the_v1_1050_items_end_section_10_in_order(name):
    text, lines = section_10()
    body = [x for x in lines if x.strip()]
    assert body[-3:] == [MAIN, WHY, CODE]
    assert body[-4].startswith("  - v1.1049 code and tests: ")
    x = {"MAIN": MAIN, "WHY": WHY, "CODE": CODE}[name]
    assert text.count(x) == 1
    assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000


def test_the_changelog_ends_with_v1_1050_and_the_status_line_leads_with_it():
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-1] == LINE
    assert changelog[-2].startswith("- v1.1049 (2026-12-19): ")
    assert sum(x.startswith("- v1.1050 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1050, 2026-12-19 (" + CLAUSE + "; v1.1049, spec, code and tests: ")
    assert status.endswith(" (row OPP3a)" + END)
    assert "; v1.1045, " not in status and "(row ARGS4b)" not in status
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
