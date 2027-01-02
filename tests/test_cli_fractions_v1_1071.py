"""DESIGN 10 v1.1071 (row NUM2, SCOUT iter 1030 probe): every fractional option of the CLI reads one
grammar, ASCII digits with at most one `.` and an optional exponent, checked with its range R as the
arguments are parsed, and refuses any other word, and a word whose number is not finite or lies
outside R, with the command's usage line and `error: argument --X: must be a number in R, got
'<word>'`, exit 2, nothing on stdout.

To v1.1070 the twelve options were read by Python's `float` (`1_0.5` as 10.5, `1e400` as inf, `inf`,
`nan`, signs, spaces, other scripts' digits), and a word out of range got the library's line after
the files were read, naming a field and the parsed number with no usage line. The cases run in this
process, so they hold on every Python version CI runs.
"""

import argparse
import math
from pathlib import Path

import pytest

from model_routing import cli
from model_routing.cli import main

DESIGN = Path(__file__).resolve().parents[1] / "DESIGN.md"
CHANGELOG = Path(__file__).resolve().parents[1] / "CHANGELOG.md"
MISSING = "missing.jsonl"
UNIT, OPEN, MARGIN, COST = "[0, 1]", "(0, 1)", "[0, 1)", ">= 0"
DELEGATE = ["delegate", "t", "--parent", "a/b", "--context-tokens", "1", "--brief-tokens", "1",
            "--result-tokens", "1", "--registry", "missing.json"]
CONSENSUS = ["consensus-labels", "--grades", MISSING, "--judges", "a/b,c/d", "--out", "out.jsonl", "--reruns", "3"]

# (command words, the option, its dest, R): the twelve fractional options; the words name no file that exists
OPTIONS = [
    (["report", "--log", MISSING], "--target-cost-per-call", "target_cost_per_call", COST),
    (["evaluate", "--outcomes", MISSING], "--bar", "bar", UNIT),
    (["evaluate", "--outcomes", MISSING], "--calibration-fraction", "calibration_fraction", OPEN),
    (["evaluate", "--outcomes", MISSING], "--confidence", "confidence", OPEN),
    (DELEGATE, "--cached-read-ratio", "cached_read_ratio", UNIT),
    (DELEGATE, "--output-reread-share", "output_reread_share", UNIT),
    (["plan", "--bar", "0.8"], "--success", "success", UNIT),
    (["plan", "--success", "0.9"], "--bar", "bar", UNIT),
    (["plan", "--success", "0.9", "--bar", "0.8"], "--confidence", "confidence", OPEN),
    (["promote", "--task", "t", "--challenger", "a/b"], "--margin", "margin", MARGIN),
    (["promote", "--task", "t", "--challenger", "a/b", "--margin", "0.1"], "--alpha", "alpha", OPEN),
    (CONSENSUS, "--min-agreement", "min_agreement", UNIT),
]

# words no fractional option reads: Python's float forms beyond the grammar, signs, spaces, other scripts
NOT_DECIMAL = ["1_0.5", "1_0", "inf", "nan", "Infinity", "+0.5", "-0.5", "-0", "-0.0", " 0.5", "0.5 ", "\t0.5",
               "0.5\n", "\u0660.\u0665", "\uff10.\uff15", "\u0665", "0x1", "", ".", "e1", "1e", ".e1", "1e+",
               "0.5.5", "1,5", "0.5f", "half", "1e400", "1e309"]
# words of the grammar that read as 0.5, in range for every R
HALF = ["0.5", ".5", "05e-1", "5E-1", "5e-01", "0.50", "50e-2", ".5e0", "0.5E+0", "0000.5"]
# (R, words read with their numbers, words refused): each range's ends and a word past each
ENDS = {
    UNIT: (["0", "0.0", "1", "1.", "1.0", "1e0", "1e-400"], ["1.0001", "2", "1e1", "10"]),
    OPEN: (["1e-300", "0.999", ".95"], ["0", "0.0", "1", "1.0", "0e5", "1e-400", "2"]),
    MARGIN: (["0", "0.0", "0.999", "1e-400"], ["1", "1.0", "10", "1e1"]),
    COST: (["0", "12.5", "1e300", "1e-400", "100"], ["1e309", "1e400"]),
}


def shown(r):
    return "a finite number >= 0" if r == COST else f"a number in {r}"


def ids(option):
    return f"{option[0][0]} {option[1]}"


def run(capsys, words):
    try:
        code = main(words)
    except SystemExit as stop:  # argparse's usage error
        code = stop.code
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def refused(capsys, tmp_path, monkeypatch, head, option, word, r):
    monkeypatch.chdir(tmp_path)
    for words in (head + [option, word], head + [f"{option}={word}"]):
        code, out, err = run(capsys, words)
        lines = err.splitlines()
        assert (code, out) == (2, ""), (words, err)
        assert lines[0].startswith(f"usage: model-routing {head[0]} "), (words, err)
        assert lines[-1] == f"error: argument {option}: must be {shown(r)}, got {word!r}", (words, err)
        assert sum(line.startswith("error: ") for line in lines) == 1
    assert list(tmp_path.iterdir()) == []


def read(head, option, dest, word):
    values = []
    for words in (head + [option, word], head + [f"{option}={word}"]):
        value = getattr(cli._build_parser().parse_args(words), dest)
        values.append(value[0] if isinstance(value, list) else value)
    assert values[0] == values[1] and type(values[0]) is float
    return values[0]


@pytest.mark.parametrize("word", NOT_DECIMAL, ids=repr)
@pytest.mark.parametrize("option", OPTIONS, ids=ids)
def test_a_word_outside_the_grammar_is_refused_naming_the_option_and_the_word(capsys, tmp_path, monkeypatch,
                                                                             option, word):
    head, name, _, r = option
    refused(capsys, tmp_path, monkeypatch, head, name, word, r)


@pytest.mark.parametrize("word", HALF, ids=repr)
@pytest.mark.parametrize("option", OPTIONS, ids=ids)
def test_a_word_of_the_grammar_reads_as_float_reads_it(option, word):
    head, name, dest, _ = option
    assert read(head, name, dest, word) == float(word) == 0.5


@pytest.mark.parametrize("option", OPTIONS, ids=ids)
def test_each_range_reads_its_ends_and_refuses_a_word_past_them(capsys, tmp_path, monkeypatch, option):
    head, name, dest, r = option
    good, bad = ENDS[r]
    for word in good:
        value = read(head, name, dest, word)
        assert value == float(word) and math.isfinite(value), word
    for word in bad:
        refused(capsys, tmp_path, monkeypatch, head, name, word, r)


def test_the_probe_words_name_the_option_and_the_word_as_typed(capsys, tmp_path, monkeypatch):
    for head, name, word, line in (
            (["plan", "--bar", "0.5"], "--success", "1_0.5", "must be a number in [0, 1], got '1_0.5'"),
            (["plan", "--success", "0.5"], "--bar", "1_0.5", "must be a number in [0, 1], got '1_0.5'"),
            (["plan", "--success", "0.9", "--bar", "0.5"], "--confidence", "1_0.5",
             "must be a number in (0, 1), got '1_0.5'"),
            (["plan", "--bar", "0.5"], "--success", "1e400", "must be a number in [0, 1], got '1e400'"),
            (["promote", "--task", "t", "--challenger", "a/b"], "--margin", "1_0",
             "must be a number in [0, 1), got '1_0'"),
            (["promote", "--task", "t", "--challenger", "a/b"], "--margin", "-1e-3",
             "must be a number in [0, 1), got '-1e-3'"),
            (["promote", "--task", "t", "--challenger", "a/b"], "--margin", "--",
             "must be a number in [0, 1), got '--'"),
            (["plan", "--success", "0.9"], "--bar", "\u0660.\u0665", "must be a number in [0, 1], got '\u0660.\u0665'")):
        monkeypatch.chdir(tmp_path)
        code, out, err = run(capsys, head + [f"{name}={word}"])
        assert (code, out) == (2, "") and err.splitlines()[-1] == f"error: argument {name}: {line}", err
        assert err.startswith(f"usage: model-routing {head[0]} ")
    assert list(tmp_path.iterdir()) == []


def test_evaluate_reads_each_bar_by_the_grammar():
    ns = cli._build_parser().parse_args(["evaluate", "--outcomes", MISSING, "--bar", "0.5", ".8", "--bar", "1"])
    assert ns.bar == [0.5, 0.8, 1.0]


def parsers():
    top = cli._build_parser()
    [sub] = [a for a in top._actions if isinstance(a, argparse._SubParsersAction)]
    return list(sub.choices.items())


def test_every_option_that_reads_a_fraction_is_one_of_the_twelve_with_its_range():
    found = {}
    for command, parser in parsers():
        for action in parser._actions:
            assert action.type is not float, (command, action.option_strings)
            if not callable(action.type) or not action.option_strings:
                continue
            try:
                value = action.type("0.5")
            except (argparse.ArgumentTypeError, ValueError, TypeError):
                continue
            if type(value) is float:
                found[(command, action.option_strings[-1])] = action.type
    assert sorted(found) == sorted((head[0], name) for head, name, _, _ in OPTIONS)
    for head, name, _, r in OPTIONS:
        parse = found[(head[0], name)]
        assert parse("0") == 0.0 if r != OPEN else True
        for word in ENDS[r][1]:
            with pytest.raises(argparse.ArgumentTypeError, match=r"^must be "):
                parse(word)
    assert cli._DECIMAL.pattern == r"(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"


def test_design_10_v1_1071_clause_and_the_changelog_line():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [lead] = [x for x in lines if x.startswith("- v1.1071 fractional numbers (row NUM2, SCOUT iter 1030 probe; ")]
    at = lines.index(lead)
    names = ["why this grammar", "why one line", "limits", "earlier words", "unchanged", "code and tests"]
    assert [x.split(":")[0] for x in lines[at + 1:at + 7]] == [f"  - v1.1071 {n}" for n in names]
    assert lines[at + 7].startswith("- v1.1197 `promote --workflow`'s `--exclude` IDs read by `_exclusions` "
                                    "(row PROMEX1, ")  # from v1.1197 (row PROMEX1), whose block follows v1.1071's
    for phrase in ("`error: argument --X: must be a number in R, got '<word>'`",
                   "R is `[0, 1]` for `evaluate --bar`, `--cached-read-ratio`, `--output-reread-share`, "
                   "`plan --success` and `--bar`, and `--min-agreement`, `(0, 1)` for `--calibration-fraction`, "
                   "both `--confidence` options and `--alpha`, and `[0, 1)` for `--margin`",
                   "`--target-cost-per-call`, which has no upper end, says `must be a finite number >= 0, got "
                   "'<word>'`"):
        assert lead.count(phrase) == 1, phrase
    status = next(x for x in lines if x.startswith("Status: "))
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert "; v1.1071, " not in status and "(row NUM2)" not in status  # from v1.1076 (row MSG1), whose clause pushed v1.1071's off
    assert "; v1.1070, " not in status and "(row SAME4e)" not in status  # from v1.1075 (row TAG1b)
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-132].startswith("- v1.1071 (2026-12-21): spec, code and tests (10, row NUM2). ")
    assert changelog[-131].startswith("- v1.1072 (2026-12-21): ")  # from v1.1072 (row CAL3a)
    assert len(changelog[-132].encode()) < 600
