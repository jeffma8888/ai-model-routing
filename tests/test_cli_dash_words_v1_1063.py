"""DESIGN 10 v1.1062 limits, restated at v1.1063 (row NUM1a, review iter-1037 must-fix 1): every parser of the CLI
tells a value from an option name by the test 3.14's argparse makes, a word that starts with `-`, then `.` or not,
then a digit (`-\\.?\\d`) being a value, so such a word given as its own word after a whole-number option reaches
the option's parser and gets v1.1062's line, after `--window` its own line, and as a positional or the command name
is read as that name, on every Python version CI runs.

To v1.1062, 3.10 to 3.13's argparse took as a value only `-` then digits, or `-`, digits or none, `.` and digits, so
`plan --max-items -1_000` gave `error: argument --max-items: expected one argument` there and v1.1062's line on
3.14. After an option, a word with no space that starts with `-`, is not `-` alone and has neither a digit nor
`.` and a digit after its `-` still gets `expected one argument`; every other option of one value reads such a
word as its `=` form does (review iter-1038 should-fix 2 and 3). The cases run in this process, so they hold on
every Python version CI runs.
"""

import argparse
import re
import sys
from pathlib import Path

import pytest

from model_routing import cli
from model_routing.cli import main

# (command words before the option, option, K): the 16 whole-number options of DESIGN 10 v1.1062
OPTIONS = [
    (["select", "t"], "--prompt-tokens", 0),
    (["calibrate"], "--stale-lock-after", 1),
    (["evaluate"], "--seeds", 1),
    (["evaluate"], "--min-samples", 1),
    (["evaluate"], "--panel-oracle-k", 2),
    (["delegate", "t"], "--context-tokens", 0),
    (["delegate", "t"], "--brief-tokens", 0),
    (["delegate", "t"], "--result-tokens", 0),
    (["delegate", "t"], "--carry-turns", 0),
    (["delegate", "t"], "--work-calls", 1),
    (["delegate", "t"], "--brief-output-tokens", 0),
    (["delegate", "t"], "--depth", 0),
    (["plan"], "--max-items", 1),
    (["consensus-labels"], "--reruns", 1),
    (["select-workflow", "w"], "--max-combinations", 1),
    (["prices", "--check"], "--max-age-days", 0),
]

# words that start with `-` then a digit, or `-.` then a digit: 3.10 to 3.13 read the first seven and the last as
# an option (no `-` then digits alone, no `-`, digits or none, `.` and digits), 3.14 hands every one to the
# option's parser
DASH_WORDS = ["-1_000", "-1e3", "-0x10", "-1_0", "-5d", "-.5e1", "-1x", "-1", "-0", "-.5", "-\u0665x"]

# words that start with `-` then neither a digit nor `.` and a digit: an option name to every version
NAME_WORDS = ["-x", "-.x", "-h", "-e1"]

# words that start with `-` and have no digit after it but are values to every version: `-` alone, a space
# (review iter-1038 should-fix 2)
SPACE_WORDS = ["-", "- 1", "-x 1"]

PATTERN = r"-\.?\d"


def ids(option):
    return f"{option[0][0]} {option[1]}"


def run(capsys, words):
    try:
        code = main(words)
    except SystemExit as stop:  # argparse's usage error
        code = stop.code
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def usage_error(capsys, tmp_path, monkeypatch, words, line, usage=None):
    monkeypatch.chdir(tmp_path)
    code, out, err = run(capsys, words)
    lines = err.splitlines()
    assert (code, out) == (2, ""), (words, err)
    assert lines[0].startswith(usage or f"usage: model-routing {words[0]} "), (words, err)
    assert lines[-1] == line, (words, err)
    assert sum(x.startswith("error: ") for x in lines) == 1, (words, err)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("word", DASH_WORDS, ids=repr)
@pytest.mark.parametrize("option", OPTIONS, ids=ids)
def test_a_dash_word_given_as_its_own_word_reaches_the_option_parser(capsys, tmp_path, monkeypatch, option, word):
    head, name, least = option
    for words in (head + [name, word], head + [f"{name}={word}"]):  # the `=` form from review iter-1038 nit 2
        usage_error(capsys, tmp_path, monkeypatch, words,
                    f"error: argument {name}: must be an integer >= {least}, got {word!r}")


@pytest.mark.parametrize("word", SPACE_WORDS, ids=repr)
@pytest.mark.parametrize("option", OPTIONS, ids=ids)
def test_a_lone_dash_or_a_word_with_a_space_is_a_value(capsys, tmp_path, monkeypatch, option, word):
    head, name, least = option
    usage_error(capsys, tmp_path, monkeypatch, head + [name, word],
                f"error: argument {name}: must be an integer >= {least}, got {word!r}")


@pytest.mark.parametrize("word", NAME_WORDS + ["--", "{name}"], ids=repr)
@pytest.mark.parametrize("option", OPTIONS, ids=ids)
def test_a_word_with_no_digit_after_its_dash_is_still_an_option_name(capsys, tmp_path, monkeypatch, option, word):
    head, name, _ = option
    usage_error(capsys, tmp_path, monkeypatch, head + [name, word.format(name=name)],
                f"error: argument {name}: expected one argument")


WINDOW_LINE = "error: argument --window: must be a number of days such as 30d, got {!r}"


@pytest.mark.parametrize("head", [["drift"], ["select", "t"]], ids=lambda h: h[0])
@pytest.mark.parametrize("word", ["-5d", "-1_0d", "-1e3d", "-0x10d", "-.5d", "-1", "-0d", "-\u0665d"], ids=repr)
def test_window_reads_a_dash_word_given_as_its_own_word_as_its_value(capsys, tmp_path, monkeypatch, head, word):
    usage_error(capsys, tmp_path, monkeypatch, head + ["--window", word], WINDOW_LINE.format(word))


@pytest.mark.parametrize("head", [["drift"], ["select", "t"]], ids=lambda h: h[0])
@pytest.mark.parametrize("word", ["-xd", "-.xd", "-h"], ids=repr)
def test_window_reads_a_word_with_no_digit_after_its_dash_as_an_option_name(capsys, tmp_path, monkeypatch, head, word):
    usage_error(capsys, tmp_path, monkeypatch, head + ["--window", word],
                "error: argument --window: expected one argument")


def commands():
    [sub] = [a for a in cli._build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    return sub.choices


@pytest.mark.parametrize("words, line", [
    (["select", "-1e3"], "error: unknown task: '-1e3'"),
    (["select", "-1_0"], "error: unknown task: '-1_0'"),
    (["delegate", "-1e3"], "error: the following arguments are required: --parent, --context-tokens, "
                           "--brief-tokens, --result-tokens"),
    (["select-workflow", "-1e3"], "error: the following arguments are required: --workflows"),
], ids=lambda x: " ".join(x) if isinstance(x, list) else None)
def test_a_dash_word_is_read_as_a_positional(capsys, tmp_path, monkeypatch, words, line):
    monkeypatch.chdir(tmp_path)
    code, out, err = run(capsys, words)
    assert (code, out) == (2, ""), err
    assert err.splitlines()[-1] == line
    assert sum(x.startswith("error: ") for x in err.splitlines()) == 1
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("words", [["-1e3"], ["-1e3", "select", "t"], ["-1_0", "plan"]], ids=" ".join)
def test_a_dash_word_is_read_as_the_command_name(capsys, tmp_path, monkeypatch, words):
    line = "error: " + cli._invalid_command(words[0], list(commands()))
    # the top parser's usage line wraps after `[-h]`
    usage_error(capsys, tmp_path, monkeypatch, words, line, usage="usage: model-routing [-h]")


# options of one value that are no whole-number option: four fractional ones, a file and a model name
# (review iter-1038 should-fix 3)
OTHER = [(["promote"], "--margin"), (["report"], "--target-cost-per-call"), (["evaluate"], "--confidence"),
         (["plan"], "--success"), (["calibrate"], "--results"), (["select", "t"], "--generator")]


@pytest.mark.parametrize("word", ["-1e3", "-1e-3", "-1_0", "-0x10", "-5d"], ids=repr)
@pytest.mark.parametrize("option", OTHER, ids=lambda o: f"{o[0][0]} {o[1]}")
def test_every_other_option_reads_a_dash_word_as_its_equals_form_does(capsys, tmp_path, monkeypatch, option, word):
    head, name = option
    monkeypatch.chdir(tmp_path)
    spaced, joined = run(capsys, head + [name, word]), run(capsys, head + [f"{name}={word}"])
    assert spaced == joined and spaced[:2] == (2, ""), spaced
    assert spaced[2].splitlines()[-1] != f"error: argument {name}: expected one argument"
    assert list(tmp_path.iterdir()) == []


def parsers():
    top = cli._build_parser()
    [sub] = [a for a in top._actions if isinstance(a, argparse._SubParsersAction)]
    return [("model-routing", top)] + list(sub.choices.items())


def test_every_parser_reads_a_dash_word_by_the_3_14_test_and_names_no_option_so():
    assert cli._NEGATIVE_NUMBER.pattern == PATTERN
    found = parsers()
    assert len(found) == 1 + len(commands())
    for name, parser in found:
        assert parser._negative_number_matcher.pattern == PATTERN, name
        assert not parser._has_negative_number_optionals, name
        names = [s for a in parser._actions for s in a.option_strings]
        assert names and not [s for s in names if re.match(PATTERN, s)], name
        for word in DASH_WORDS:
            assert parser._parse_optional(word) is None, (name, word)  # a value, on every version
        for word in NAME_WORDS:
            assert parser._parse_optional(word) is not None, (name, word)  # an option name


@pytest.mark.skipif(sys.version_info < (3, 14), reason="the stdlib test the CLI reads by is 3.14's")
def test_the_pattern_is_the_one_the_running_argparse_sets():
    assert argparse.ArgumentParser()._negative_number_matcher.pattern == PATTERN


ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
CLAUSE = "v1.1063, spec, code and tests: a word that starts with `-` then a digit, or `-.` then a digit, is read as a value wherever it stands on every Python version, as 3.14's argparse reads it, so `--max-items -1_000` gets v1.1062's line where 3.10 to 3.13 gave `expected one argument` (row NUM1a)"
LINE = "- v1.1063 (2026-12-20): spec, code and tests (10, row NUM1a). Every parser of the CLI reads a word that starts with `-` then a digit, or `-.` then a digit, as a value on every Python version, as 3.14's argparse does, so `--max-items -1_000`, `-1e3` or `-0x10` gets v1.1062's line and `--window -5d` its own, where 3.10 to 3.13 read such a word as an option, `expected one argument`, and a task or command name so spelled is read as that name. Every other word reads as at v1.1062."


def test_the_changelog_holds_v1_1063_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1063_and_the_status_line_leads_with_it until v1.1064 (row NUM1b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1063_and_its_clause_comes_second_in_the_status_line until v1.1067 (row SAME4b),
    # whose clause made v1.1063's the line's last, and
    # test_the_changelog_holds_v1_1063_and_its_clause_ends_the_status_line until v1.1068 (row SAME4c),
    # whose clause pushed v1.1063's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-138] == LINE
    assert changelog[-139].startswith("- v1.1062 (2026-12-20): ")
    assert changelog[-137].startswith("- v1.1064 (2026-12-20): ")  # from v1.1064 (row NUM1b)
    assert sum(x.startswith("- v1.1063 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1063, " not in status and "(row NUM1a)" not in status  # from v1.1068 (row SAME4c)
    assert "; v1.1062, " not in status and "(row NUM1)" not in status  # from v1.1067 (row SAME4b)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1058, " not in status and "(row JSON4)" not in status
    assert "; v1.1059, " not in status and "(row JSON4a)" not in status  # from v1.1064 (row NUM1b)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000


def test_design_10_v1_1062_limits_is_restated_in_place():
    design = DESIGN.read_text(encoding="utf-8")
    lines = design.split("\n")
    [limits] = [x for x in lines if x.startswith("  - v1.1062 limits: ")]
    # the first phrase was "One word never reaches the option's parser on 3.10, so its line is argparse's or the
    # library's" until v1.1064 (row NUM1b), which restated that sentence
    for phrase in ("From v1.1064 (row NUM1b) `--X=--` hands the option's parser the word `--` on every version",
                   "From v1.1063 (row NUM1a) a word that starts with `-` then a digit, or `-.` then a digit, given as "
                   "its own word after the option",
                   "(restated at v1.1063, row NUM1a, where this item said two words never reach the parser on some "
                   "Python versions, this one among them)",
                   "(`-\\.?\\d`) is a value, since no option of the CLI is named so",
                   "`select -1e3` gives `error: unknown task: '-1e3'`",
                   "Of the two outcomes the row allowed, 3.14's reading is the one taken",
                   "(`-x`, `-.x`, `-h`, `--`, an option's name) still gets `expected one argument` on every version, "
                   "while `-` alone and a word with a space (`- 1`, `-x 1`) were values on every version",
                   "Every other option of one value reads such a word as its value too",
                   "`-`, digits or none, `.` and digits, with nothing after",
                   "The fractional options are row NUM2's."):
        assert limits.count(phrase) == 1, phrase
    assert "Two words never reach the option's parser" not in design
    assert ("(v1.1062 limits names the words argparse keeps from the parser, the same on every Python version CI "
            "runs; restated at v1.1063, row NUM1a, where it named two words it keeps from the parser on some Python "
            "versions, and at v1.1064, row NUM1b, ") in design  # restated at v1.1064 (row NUM1b)
    [code] = [x for x in lines if x.startswith("  - v1.1062 code and tests: ")]
    assert "From v1.1063 (row NUM1a) `_Parser` sets its `_negative_number_matcher`" in code
    assert "tests/test_cli_dash_words_v1_1063.py" in code
    assert design.isascii() or not any(d in limits + code for d in NO_DASH)
