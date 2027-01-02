"""DESIGN 10 v1.1062 limits, restated at v1.1064 (row NUM1b, review iter-1037 must-fix 1): `--X=--` hands the
option's parser the word `--` on every Python version CI runs, so a whole-number option gets v1.1062's line,
`got '--'`, as the arguments are parsed and before any file is read, `--window=--` gets `--window`'s line, and every
other option of the CLI that takes a value reads `--` as its word.

To v1.1063, 3.10's argparse stripped the first `--` from the words of every argument but the command, an option's
too, so `--X=--` left the option an empty list that no parser read: `plan ... --max-items=--` gave the library's
`max_items must be an integer >= 1, got []` with no usage line, `evaluate --outcomes F --seeds=--` read F first,
`drift ... --window=--` gave `unsupported operand type(s) for -: 'list' and 'int'`, while 3.11 on strip only a
positional's and gave the line. The cases run in this process, so they hold on every Python version CI runs.
"""

import argparse
from pathlib import Path

import pytest

from model_routing import cli
from model_routing.cli import main

MISSING = "missing.jsonl"
DELEGATE_TOKENS = {"--context-tokens": "1", "--brief-tokens": "1", "--result-tokens": "1"}


def delegate(name):
    words = ["delegate", "t", "--parent", "a/b", "--registry", "missing.json"]
    for option, word in DELEGATE_TOKENS.items():
        if option != name:
            words += [option, word]
    return words


# (command words before the option, each other option the run needs, files named that do not exist; option; K):
# the 16 whole-number options of DESIGN 10 v1.1062
OPTIONS = [
    (["select", "t", "--registry", "missing.json"], "--prompt-tokens", 0),
    (["calibrate", "--results", MISSING, "--stats", "missing.json"], "--stale-lock-after", 1),
    (["evaluate", "--outcomes", MISSING], "--seeds", 1),
    (["evaluate", "--outcomes", MISSING], "--min-samples", 1),
    (["evaluate", "--outcomes", MISSING], "--panel-oracle-k", 2),
    (delegate("--context-tokens"), "--context-tokens", 0),
    (delegate("--brief-tokens"), "--brief-tokens", 0),
    (delegate("--result-tokens"), "--result-tokens", 0),
    (delegate("--carry-turns"), "--carry-turns", 0),
    (delegate("--work-calls"), "--work-calls", 1),
    (delegate("--brief-output-tokens"), "--brief-output-tokens", 0),
    (delegate("--depth"), "--depth", 0),
    (["plan", "--success", "0.9", "--bar", "0.8"], "--max-items", 1),
    (["consensus-labels", "--grades", MISSING, "--judges", "missing.json", "--out", "out.jsonl"], "--reruns", 1),
    (["select-workflow", "w", "--workflows", "missing.json"], "--max-combinations", 1),
    (["prices", "--check", "--registry", "missing.json"], "--max-age-days", 0),
]


def ids(option):
    return f"{option[0][0]} {option[1]}"


def run(capsys, words):
    try:
        code = main(words)
    except SystemExit as stop:  # argparse's usage error
        code = stop.code
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def outcome(capsys, tmp_path, monkeypatch, words, line, usage):
    monkeypatch.chdir(tmp_path)
    code, out, err = run(capsys, words)
    lines = err.splitlines()
    assert (code, out) == (2, ""), (words, err)
    assert lines[0].startswith(f"usage: model-routing {words[0]} ") == usage, (words, err)
    assert lines[-1] == line, (words, err)
    assert sum(x.startswith("error: ") for x in lines) == 1, (words, err)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("option", OPTIONS, ids=ids)
def test_equals_dashdash_reaches_the_whole_number_option_parser_before_any_file_is_read(capsys, tmp_path,
                                                                                         monkeypatch, option):
    head, name, least = option
    outcome(capsys, tmp_path, monkeypatch, head + [f"{name}=--"],
            f"error: argument {name}: must be an integer >= {least}, got '--'", usage=True)
    # the premise: with a word the option reads, the same run goes on to read a file that is not there (`plan`
    # reads none)
    code, out, err = run(capsys, head + [f"{name}={max(least, 3)}"])
    if head[0] == "plan":
        assert code in (0, 3) and out, err
    else:
        assert (code, out) == (2, "") and err.splitlines()[-1].startswith("error: [Errno 2] No such file"), err
    assert list(tmp_path.iterdir()) == []


WINDOW_HEADS = [["drift", "--log", MISSING, "--audits", MISSING], ["select", "t", "--log", MISSING, "--audits", MISSING]]


@pytest.mark.parametrize("head", WINDOW_HEADS, ids=lambda h: h[0])
def test_window_equals_dashdash_gets_its_line_before_any_file_is_read(capsys, tmp_path, monkeypatch, head):
    outcome(capsys, tmp_path, monkeypatch, head + ["--window=--"],
            "error: argument --window: must be a number of days such as 30d, got '--'", usage=True)
    code, out, err = run(capsys, head + ["--window=3d"])
    assert (code, out) == (2, "") and err.splitlines()[-1].startswith("error: [Errno 2] No such file"), err
    assert list(tmp_path.iterdir()) == []


# every fractional option: to v1.1070 argparse's `float` read the word `--`; from v1.1071 (row NUM2) its own parser
FRACTIONAL = [(["report", "--log", MISSING], "--target-cost-per-call"), (["evaluate", "--outcomes", MISSING], "--bar"),
              (["evaluate", "--outcomes", MISSING], "--calibration-fraction"),
              (["evaluate", "--outcomes", MISSING], "--confidence"),
              (delegate(None), "--cached-read-ratio"), (delegate(None), "--output-reread-share"),
              (["plan", "--bar", "0.8"], "--success"), (["plan", "--success", "0.9"], "--bar"),
              (["plan", "--success", "0.9", "--bar", "0.8"], "--confidence"),
              (["promote", "--challenger", "a/b"], "--margin"), (["promote", "--challenger", "a/b"], "--alpha"),
              (["consensus-labels", "--grades", MISSING, "--judges", "missing.json", "--out", "out.jsonl",
                "--reruns", "3"], "--min-agreement")]


@pytest.mark.parametrize("option", FRACTIONAL, ids=lambda o: f"{o[0][0]} {o[1]}")
def test_a_fractional_option_hands_its_parser_the_word_dashdash(capsys, tmp_path, monkeypatch, option):
    # named test_a_fractional_option_hands_float_the_word_dashdash until v1.1071 (row NUM2)
    head, name = option
    shown = "a finite number >= 0" if name == "--target-cost-per-call" else (
        "a number in [0, 1)" if name == "--margin" else
        "a number in (0, 1)" if name in ("--calibration-fraction", "--confidence", "--alpha") else "a number in [0, 1]")
    outcome(capsys, tmp_path, monkeypatch, head + [f"{name}=--"],
            f"error: argument {name}: must be {shown}, got '--'", usage=True)


@pytest.mark.parametrize("words, line, usage", [
    (["select", "t", "--registry=--"], "error: [Errno 2] No such file or directory: '--'", False),
    (["select", "t", "--tasks=--"], "error: [Errno 2] No such file or directory: '--'", False),
    (["report", "--log=--"], "error: [Errno 2] No such file or directory: '--'", False),
    (["select", "t", "--generator=--"], "error: unknown model: '--'", False),
    (["select", "t", "--exclude=--"], "error: unknown model: '--'", False),
    (["select", "t", "--flavor=--"], "error: unknown flavor '--'; expected one of ('cost_effective', 'cost_blind')",
     False),
    (["prices", "--check", "--today=--"], "error: argument --today: must be a YYYY-MM-DD day, got '--'", True),
    (["prices", "--check", "--flavor=--"],
     "error: argument --flavor: invalid choice: '--' (choose from 'cost_effective', 'cost_blind')", True),
    # an option of two words: the `=` form gives it one, on every version, as before
    (["pairs", "--log", MISSING, "--out", "out.jsonl", "--routes=--"], "error: argument --routes: expected 2 arguments",
     True),
], ids=lambda x: " ".join(x) if isinstance(x, list) else None)
def test_a_file_a_model_and_a_choice_option_read_the_word_dashdash(capsys, tmp_path, monkeypatch, words, line, usage):
    outcome(capsys, tmp_path, monkeypatch, words, line, usage=usage)


def test_demo_out_equals_dashdash_writes_into_a_folder_named_dashdash(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code, out, err = run(capsys, ["demo", "--out=--"])
    assert (code, err) == (0, "") and out, err
    assert [p.name for p in tmp_path.iterdir()] == ["--"]
    assert {"calls.jsonl", "stats.json", ".model-routing-demo"} <= {p.name for p in (tmp_path / "--").iterdir()}


@pytest.mark.parametrize("words, line, usage", [
    (["select", "--", "t"], "error: unknown task: 't'", False),
    (["select", "--", "-1e3"], "error: unknown task: '-1e3'", False),
    (["select", "t", "--"], "error: unknown task: 't'", False),
    (["select", "t", "--exclude=--", "a/b"], "error: unrecognized arguments: a/b", True),
    (["plan", "--max-items", "--"], "error: argument --max-items: expected one argument", True),
], ids=lambda x: " ".join(x) if isinstance(x, list) else None)
def test_a_dashdash_of_its_own_reads_as_before(capsys, tmp_path, monkeypatch, words, line, usage):
    outcome(capsys, tmp_path, monkeypatch, words, line, usage=usage)


def parsers():
    top = cli._build_parser()
    [sub] = [a for a in top._actions if isinstance(a, argparse._SubParsersAction)]
    return [("model-routing", top)] + list(sub.choices.items())


def test_every_option_of_every_parser_reads_equals_dashdash_as_the_word():
    found = 0
    for name, parser in parsers():
        assert isinstance(parser, cli._Parser), name
        for action in parser._actions:
            if not action.option_strings or action.nargs == 0:
                continue
            found += 1
            where = (name, action.option_strings)
            try:
                expected = parser._get_value(action, "--")
                parser._check_value(action, expected)  # a choice option refuses the word
            except argparse.ArgumentError as exc:
                with pytest.raises(argparse.ArgumentError) as refused:
                    parser._get_values(action, ["--"])
                assert str(refused.value) == str(exc) and "'--'" in str(exc), where
                continue
            got = parser._get_values(action, ["--"])
            assert got == (expected if action.nargs in (None, "?") else [expected]), where
    assert found >= 123  # 123 options of the 14 commands at v1.1064 (DESIGN 10 v1.1062 limits)


def test_an_option_keeps_its_words_and_a_positional_is_left_alone(monkeypatch):
    assert "_get_values" in vars(cli._Parser)
    words = cli._OptionWords(["--", "a"])
    words.remove("--")
    assert words == ["--", "a"] and isinstance(words, list)
    words.remove("a")  # any other word is removed, or refused, as a list does (review iter-1039 nit 2)
    assert words == ["--"]
    with pytest.raises(ValueError):
        words.remove("b")
    parser = cli._Parser(prog="p")
    option, positional = parser.add_argument("--x"), parser.add_argument("y")
    assert parser._get_values(option, ["--"]) == "--"
    assert parser._get_values(option, ["7"]) == "7"
    # argparse's own step is handed an option's words that hold `--` as _OptionWords, every other list as it is
    seen = []
    monkeypatch.setattr(argparse.ArgumentParser, "_get_values", lambda self, action, given: seen.append(type(given)))
    for action, given in ((positional, ["--", "a"]), (option, ["--"]), (option, ["7"]), (positional, ["a"])):
        parser._get_values(action, given)
    assert seen == [list, cli._OptionWords, list, list]


ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
CLAUSE = "v1.1064, spec, code and tests: `--X=--` reads `--` as the option's word on every Python version, as 3.11 on read it, so a whole-number option or `--window` gets its usage-error line where 3.10's argparse dropped the `--` and the option held an empty list (row NUM1b)"
LINE = "- v1.1064 (2026-12-20): spec, code and tests (10, row NUM1b). Every option of the CLI given `=--` reads `--` as its word on every Python version, as 3.11 on do, so `--max-items=--` gets v1.1062's line, `got '--'`, and `--window=--` its own, where 3.10's argparse dropped the `--`, the option held an empty list and the run gave the library's line, a raw `TypeError` text or read files first, and a file option given `=--` names a file `--`. Every other word reads as at v1.1063."


def test_the_changelog_holds_v1_1064_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1064_and_the_status_line_leads_with_it until v1.1065 (row SAME4),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1064_and_its_clause_comes_second_in_the_status_line until v1.1068 (row SAME4c),
    # whose clause made v1.1064's the line's last, and
    # test_the_changelog_holds_v1_1064_and_its_clause_ends_the_status_line until v1.1069 (row SAME4d),
    # whose clause pushed v1.1064's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-137] == LINE
    assert changelog[-138].startswith("- v1.1063 (2026-12-20): ")
    assert changelog[-136].startswith("- v1.1065 (2026-12-20): ")  # from v1.1065 (row SAME4)
    assert sum(x.startswith("- v1.1064 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1064, " not in status and "(row NUM1b)" not in status  # from v1.1069 (row SAME4d)
    assert "; v1.1063, " not in status and "(row NUM1a)" not in status  # from v1.1068 (row SAME4c)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1059, " not in status and "(row JSON4a)" not in status
    assert "; v1.1060, " not in status and "(row JSON5)" not in status  # from v1.1065 (row SAME4)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000


def test_design_10_v1_1062_limits_is_restated_at_v1_1064():
    design = DESIGN.read_text(encoding="utf-8")
    lines = design.split("\n")
    [limits] = [x for x in lines if x.startswith("  - v1.1062 limits: ")]
    for phrase in ("From v1.1064 (row NUM1b) `--X=--` hands the option's parser the word `--` on every version, so "
                   "it gets the line above, `got '--'`, and `--window=--` gets `--window`'s line",
                   "; restated at v1.1064, row NUM1b, where this item said this word never reaches the option's "
                   "parser on 3.10)",
                   "The same holds for every option of the CLI that takes a value, 123 options of its 14 commands",
                   "`select t --generator=--` with `unhashable type: 'list'`",
                   "a fractional option gets argparse's `invalid float value: '--'` with the usage line",
                   "`demo --out=--` writes into a folder named `--`",
                   "Of the two readings, keeping the `--` is the one taken",
                   "`pairs --routes=--`, whose option takes two words, gets `expected 2 arguments` on every version"):
        assert limits.count(phrase) == 1, phrase
    assert "One word never reaches the option's parser" not in design
    assert ("(v1.1062 limits names the words argparse keeps from the parser, the same on every Python version CI "
            "runs; restated at v1.1063, row NUM1a, where it named two words it keeps from the parser on some Python "
            "versions, and at v1.1064, row NUM1b, where it named a word 3.10's argparse keeps from the parser)") in design
    [code] = [x for x in lines if x.startswith("  - v1.1062 code and tests: ")]
    assert "From v1.1064 (row NUM1b) `_Parser._get_values` hands argparse's `_get_values` an option's words" in code
    assert "whose `remove` keeps each `--` and removes any other word as a list does" in code  # review iter-1039 nit 2
    assert "tests/test_cli_option_dashdash_v1_1064.py" in code
    assert not any(d in limits + code for d in NO_DASH)
