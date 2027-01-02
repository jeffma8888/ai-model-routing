"""DESIGN 10 v1.1062 (row NUM1, SCOUT iter 1030 probe): every whole-number option of the CLI and
`--window`'s N read one grammar, ASCII digits alone, checked as the arguments are parsed, and
refuse any other word, and a word below the option's least value K, with the command's usage line
and `error: argument --X: must be an integer >= K, got '<word>'`, exit 2, nothing on stdout.

To v1.1061 the nine options argparse read by `int` took every word `int` reads (U+0665, U+FF15,
`1_000`, spaces, a leading `+`) and refused in two forms, argparse's `invalid int value` and,
after the files were read, the library's line naming a field; the seven parsers of the CLI's own
took the same words and refused in the form above; `--window` took ASCII digits alone. The cases
run in this process, so they hold on every Python version CI runs.
"""

import argparse
import sys
from pathlib import Path

import pytest

from model_routing import cli
from model_routing.cli import main

# (command words before the option, option, K): the 16 whole-number options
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

# words no whole-number option reads: other scripts' digits, Python literal forms, signs, spaces
NOT_DIGITS = ["\u0665", "\uff15", "\u0663", "1_000", "1_0", " 5", "5 ", "\t5", "5\n", "+5", "-1", "-0",
              "nan", "inf", "", "5.0", "1e3", "0x10", "five", "\u0665\u0660"]


def ids(option):
    return f"{option[0][0]} {option[1]}"


def run(capsys, words):
    try:
        code = main(words)
    except SystemExit as stop:  # argparse's usage error
        code = stop.code
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def refused(capsys, tmp_path, monkeypatch, head, option, word, least):
    monkeypatch.chdir(tmp_path)
    for words in (head + [option, word], head + [f"{option}={word}"]):
        code, out, err = run(capsys, words)
        lines = err.splitlines()
        assert (code, out) == (2, ""), (words, err)
        assert lines[0].startswith(f"usage: model-routing {head[0]} "), (words, err)
        assert lines[-1] == f"error: argument {option}: must be an integer >= {least}, got {word!r}", (words, err)
        assert sum(line.startswith("error: ") for line in lines) == 1
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("word", NOT_DIGITS, ids=repr)
@pytest.mark.parametrize("option", OPTIONS, ids=ids)
def test_a_word_that_is_not_ascii_digits_is_refused_naming_the_option(capsys, tmp_path, monkeypatch, option, word):
    head, name, least = option
    refused(capsys, tmp_path, monkeypatch, head, name, word, least)


@pytest.mark.parametrize("option", OPTIONS, ids=ids)
def test_a_word_below_the_least_value_is_refused_as_the_arguments_are_parsed(capsys, tmp_path, monkeypatch, option):
    head, name, least = option
    below = str(least - 1)  # "-1" for K = 0, which is no word of the grammar either
    refused(capsys, tmp_path, monkeypatch, head, name, below, least)
    if least:
        refused(capsys, tmp_path, monkeypatch, head, name, "0" * 3 + below, least)


# words that start with `-` and are no negative number by 3.10 to 3.13's argparse, which reads such a word given as its
# own word after the option as an option (`expected one argument`) where 3.14 hands it on, so they are given in the `=`
# form alone, where every version hands them to the option's parser (DESIGN 10 v1.1062 limits; review iter-1037
# must-fix 1 and should-fix 1); from v1.1063 (row NUM1a) every version hands on such a word that has a digit after its
# `-` or `-.` as its own word too, which tests/test_cli_dash_words_v1_1063.py pins, and `-x` stays an option name
DASH_WORDS = ["-1_0", "-1e3", "-0x10", "-x", "-\u0665"]


@pytest.mark.parametrize("word", DASH_WORDS, ids=repr)
@pytest.mark.parametrize("option", OPTIONS, ids=ids)
def test_a_dash_word_in_the_equals_form_is_refused_naming_the_option(capsys, tmp_path, monkeypatch, option, word):
    head, name, least = option
    monkeypatch.chdir(tmp_path)
    code, out, err = run(capsys, head + [f"{name}={word}"])
    assert (code, out) == (2, ""), err
    assert err.startswith(f"usage: model-routing {head[0]} ")
    assert err.splitlines()[-1] == f"error: argument {name}: must be an integer >= {least}, got {word!r}"
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("option", OPTIONS, ids=ids)
def test_more_digits_than_int_reads_are_refused_in_the_same_line(capsys, tmp_path, monkeypatch, option):
    limit = sys.get_int_max_str_digits() if hasattr(sys, "get_int_max_str_digits") else 0
    if not limit:
        pytest.skip("this interpreter reads ints of any length from a string")
    head, name, least = option
    refused(capsys, tmp_path, monkeypatch, head, name, "9" * (limit + 1), least)


def commands():
    [sub] = [a for a in cli._build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    return sub.choices


def action_of(command, option):
    [action] = [a for a in commands()[command]._actions if option in a.option_strings]
    return action


@pytest.mark.parametrize("option", OPTIONS, ids=ids)
def test_ascii_digits_at_or_above_the_least_value_read_as_their_number(option):
    head, name, least = option
    read = action_of(head[0], name).type
    for word, value in [(str(least), least), ("0" + str(least), least), ("05", 5), ("007", 7), ("1000", 1000),
                        ("12345678901234567890", 12345678901234567890)]:
        if value >= least:
            got = read(word)
            assert type(got) is int and got == value, (name, word, got)


def test_every_option_that_reads_a_whole_number_is_one_of_the_16_with_its_least_value():
    # the walk finds an option by its `type`, so an option with none whose value a command reads by `int`
    # would escape it: model_routing/cli.py calls `int(` on no `args.` value (review iter-1037 should-fix 2)
    import re
    source = Path(cli.__file__).read_text(encoding="utf-8")
    assert not re.search(r"\bint\(\s*(args|ns|namespace)\b", source)
    found = {}
    for command, parser in commands().items():
        for action in parser._actions:
            assert action.type is not int, (command, action.option_strings)
            if action.type is None or not action.option_strings:
                continue
            try:
                got = action.type("7")
            except (argparse.ArgumentTypeError, ValueError, TypeError):
                continue
            if type(got) is int:
                found[(command, action.option_strings[0])] = action
    assert sorted(found) == sorted((head[0], name) for head, name, _ in OPTIONS)
    for head, name, least in OPTIONS:
        read = found[(head[0], name)].type
        assert read(str(least)) == least
        with pytest.raises(argparse.ArgumentTypeError, match=rf"^must be an integer >= {least}, got "):
            read(str(least - 1))


WINDOW_LINE = "error: argument --window: must be a number of days such as 30d, got {!r}"


@pytest.mark.parametrize("head", [["drift"], ["select", "t"]], ids=lambda h: h[0])
@pytest.mark.parametrize("word", [w + "d" for w in NOT_DIGITS] + ["0d", "000d", "5", "5D", "5 d", "5d ", "5dd"],
                         ids=repr)
def test_window_reads_its_n_by_the_same_grammar(capsys, tmp_path, monkeypatch, head, word):
    monkeypatch.chdir(tmp_path)
    # a word such as `-1d` after `--window` was read as an option by argparse to v1.1062, its reading turning on
    # the Python version, so it is given in the `=` form alone, as DASH_WORDS are on the 16 options; from v1.1063
    # (row NUM1a) tests/test_cli_dash_words_v1_1063.py gives such words as their own word
    forms = [[f"--window={word}"]] + ([] if word.startswith("-") else [["--window", word]])
    for words in forms:
        code, out, err = run(capsys, head + words)
        assert (code, out) == (2, ""), (words, err)
        assert err.startswith(f"usage: model-routing {head[0]} ")
        assert err.splitlines()[-1] == WINDOW_LINE.format(word)
    assert list(tmp_path.iterdir()) == []


def test_window_refuses_more_digits_than_int_reads_with_its_own_line(capsys, tmp_path, monkeypatch):
    limit = sys.get_int_max_str_digits() if hasattr(sys, "get_int_max_str_digits") else 0
    if not limit:
        pytest.skip("this interpreter reads ints of any length from a string")
    monkeypatch.chdir(tmp_path)
    word = "9" * (limit + 1) + "d"
    code, out, err = run(capsys, ["drift", "--window", word])
    assert (code, out) == (2, "")
    assert err.splitlines()[-1] == WINDOW_LINE.format(word)


def test_window_reads_ascii_digits_with_leading_zeros():
    read = action_of("drift", "--window").type
    assert [read(w) for w in ("05d", "30d", "1d", "0001d")] == [5, 30, 1, 1]


ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
CLAUSE = "v1.1062, spec, code and tests: every whole-number option of the CLI and `--window`'s N read ASCII digits alone and refuse any other word argparse hands them, or one below the option's least value, with the usage line and one line naming the option and the word, where 16 options read every word Python's `int` reads and refused in three forms (row NUM1)"
LINE = "- v1.1062 (2026-12-20): spec, code and tests (10, row NUM1). Every whole-number option of the CLI and `--window`'s N read ASCII digits alone, refusing any other word argparse hands them, and one below the option's least value, with the usage line and `error: argument --X: must be an integer >= K, got '<word>'`, exit 2, as the arguments are parsed, where to v1.1061 16 options read every word Python's `int` reads and refused in three forms. A word of ASCII digits at or above K reads as at v1.1061."


def test_the_changelog_holds_v1_1062_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1062_and_the_status_line_leads_with_it until v1.1063 (row NUM1a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1062_and_its_clause_comes_second_in_the_status_line until v1.1066 (row SAME4a),
    # whose clause made v1.1062's the line's last, and
    # test_the_changelog_holds_v1_1062_and_its_clause_ends_the_status_line until v1.1067 (row SAME4b),
    # whose clause pushed v1.1062's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-139] == LINE
    assert changelog[-140].startswith("- v1.1061 (2026-12-20): ")
    assert changelog[-138].startswith("- v1.1063 (2026-12-20): ")  # from v1.1063 (row NUM1a)
    assert sum(x.startswith("- v1.1062 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1062, " not in status and "(row NUM1)" not in status  # from v1.1067 (row SAME4b)
    assert "; v1.1061, " not in status and "(row SAME3)" not in status  # from v1.1066 (row SAME4a)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1057, " not in status and "(row CI43)" not in status
    assert "; v1.1058, " not in status and "(row JSON4)" not in status  # from v1.1063 (row NUM1a)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000


def test_design_10_and_the_changelog_state_the_grammar():
    root = ROOT
    design = (root / "DESIGN.md").read_text(encoding="utf-8")
    assert "- v1.1062 whole numbers (row NUM1, SCOUT iter 1030 probe;" in design
    for phrase in ("one or more ASCII digits, `0` to `9`, and nothing else, leading zeros allowed",
                   "`error: argument --X: must be an integer >= K, got '<word>'`",
                   "K is 0 for `--prompt-tokens`, `--max-age-days`, `--depth` and `delegate`'s",
                   "2 for `--panel-oracle-k` and 1 for the other seven",
                   "  - v1.1062 why ASCII digits: ", "  - v1.1062 limits: ", "  - v1.1062 earlier words: "):
        assert phrase in design, phrase
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "- v1.1062 (2026-12-20): spec, code and tests (10, row NUM1). " in changelog
