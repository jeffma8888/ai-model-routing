"""DESIGN 10 v1.1020 (row ARGS1, SCOUT iter 980): an option that takes one value, given twice in one command, is a
usage error naming the option and both values, exit 2, with nothing read or written.

To v1.1019 argparse kept the second value and dropped the first with no word, so `calibrate --results A --results B`
exited 0 having merged B alone and `promote --outcomes A --outcomes B` judged on B alone. The walk below reads every
command's parser, so an option added later is covered; the options meant to repeat (`action="append"` and
`action="extend"`) and the flags (`action="store_true"`) are walked too and still repeat. Committed ahead of the
code (v1.1020 red commit).
"""

import argparse
import contextlib
import io
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
# values a typed option's type may read, tried in order; an option whose type reads fewer than two of them fails
# test_every_typed_option_reads_two_values, so a new type is given its values here
POOL = ["2", "3", "7d", "30d", "2027-01-02", "2027-01-03", "x", "y", "0.2", "0.3"]  # the shares from v1.1071 (row NUM2)
R0 = b'{"task": "t", "model": "m", "correct": true}\n'
R1 = b'{"task": "t", "model": "m", "correct": false}\n'


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def commands():
    [sub] = [a for a in cli._build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    return sub.choices


def width(action):
    return action.nargs if isinstance(action.nargs, int) else 1


def convert(action, text):
    return action.type(text) if callable(action.type) else text


def reads(action, text):
    try:
        convert(action, text)
    except (argparse.ArgumentTypeError, TypeError, ValueError):
        return False
    return True


def strings(action):
    """Two occurrences' value strings for ``action``, each a list of ``width(action)`` strings."""
    k = width(action)
    if action.type is None and not action.choices:
        return [f"a{i}.json" for i in range(k)] if k > 1 else ["first.json"], \
            [f"b{i}.json" for i in range(k)] if k > 1 else ["second.json"]
    pool = [str(c) for c in action.choices] if action.choices else POOL
    good = [s for s in pool if reads(action, s)]
    assert len(good) >= 2 * k, (action.option_strings, good)
    return good[:k], good[k:2 * k]


def shown(value):
    """DESIGN 10 v1.1020: a string as ``repr`` gives it, any other value as ``str``, an option's two values joined."""
    if isinstance(value, list):
        return " ".join(shown(v) for v in value)
    return repr(value) if isinstance(value, str) else str(value)


def held(action, texts):
    values = [convert(action, t) for t in texts]
    return values if width(action) > 1 else values[0]


def walk(kind):
    found = []
    for command, parser in commands().items():
        for action in parser._actions:
            if action.option_strings and kind(action):
                found.append((command, action.option_strings[-1]))
    return found


def single(action):
    return isinstance(action, argparse._StoreAction)


def repeating(action):
    return isinstance(action, (argparse._AppendAction, argparse._ExtendAction))


def flag(action):
    return isinstance(action, argparse._StoreTrueAction)


def action_of(command, option):
    [action] = [a for a in commands()[command]._actions if option in a.option_strings]
    return action


SINGLE = walk(single)
REPEATING = walk(repeating)
FLAGS = walk(flag)


def fill(command, skip):
    """The words a parse of ``command`` needs besides ``skip``: its positionals and required options, once each."""
    parser = commands()[command]
    words = []
    for action in parser._actions:
        if isinstance(action, argparse._HelpAction) or action.option_strings == skip.option_strings:
            continue
        if not action.option_strings:
            words += strings(action)[0]
        elif action.required:
            words += [action.option_strings[-1], *strings(action)[0]]
    for group in parser._mutually_exclusive_groups:
        names = [a.option_strings for a in group._group_actions]
        if group.required and skip.option_strings not in names:
            first = group._group_actions[0]
            words += [first.option_strings[-1], *strings(first)[0]]
    return words


# --- the walk -----------------------------------------------------------------------------------------------------

def test_the_walk_finds_the_probe_s_options_and_the_repeating_ones():
    # ("promote", "--outcomes") was in this list until v1.1022 (row OUT4), which gives it once per file
    for pair in [("calibrate", "--results"), ("calibrate", "--stats"), ("calibrate", "--outcomes"),
                 ("evaluate", "--outcomes"), ("promote", "--margin"), ("promote", "--task"), ("pairs", "--routes"),
                 ("prices", "--today"), ("drift", "--window"), ("select", "--stats")]:
        assert pair in SINGLE
    assert len(SINGLE) > 90 and len(set(SINGLE)) == len(SINGLE)
    assert ("report", "--log") in REPEATING and ("select", "--exclude") in REPEATING
    assert ("evaluate", "--bar") in REPEATING and ("select-pair", "--root") in REPEATING
    assert ("promote", "--outcomes") in REPEATING and ("promote", "--outcomes") not in SINGLE  # from v1.1022
    assert ("select", "--json") in FLAGS and ("calibrate", "--take-stale-lock") in FLAGS
    for command, parser in commands().items():
        dests = [a.dest for a in parser._actions if a.option_strings and single(a)]
        assert len(dests) == len(set(dests)), command   # one option per dest, so a dest names its option


def test_every_single_value_option_is_built_with_the_store_once_action():
    store_once = getattr(cli, "_StoreOnce", None)
    assert isinstance(store_once, type) and issubclass(store_once, argparse._StoreAction)
    for command, option in SINGLE:
        assert type(action_of(command, option)) is store_once, (command, option)


def test_every_typed_option_reads_two_values():
    for command, option in SINGLE:
        first, second = strings(action_of(command, option))
        assert len(first) == len(second) == width(action_of(command, option))


def test_every_option_of_every_command_is_one_the_walk_reads():
    # review iter-981 should-fix 1: an option of another action (store_const, count, store_false, a custom class)
    # keeps its last value with no word and would pass the walk unseen, so it fails here until v1.1020's rule names it
    known = (argparse._HelpAction, cli._StoreOnce, argparse._AppendAction, argparse._ExtendAction,
             argparse._StoreTrueAction)
    for command, parser in commands().items():
        for action in parser._actions:
            if action.option_strings:
                assert type(action) in known, (command, action.option_strings, type(action).__name__)
    assert sorted(type(a).__name__ for a in cli._build_parser()._actions) == ["_HelpAction", "_SubParsersAction"]


def test_a_positional_stored_twice_keeps_the_second_value():
    # review iter-981 nit 1: the rule is an option's; a positional is stored as argparse stores it
    parser = cli._Parser(prog="p")
    action = parser.add_argument("x")
    assert type(action) is cli._StoreOnce
    namespace = argparse.Namespace()
    action(parser, namespace, "1")
    action(parser, namespace, "2")
    assert namespace.x == "2"


def test_an_option_of_action_store_is_given_once_too(capsys):
    # review iter-981 nit 2: `"store"` is registered as well as the default action
    parser = cli._Parser(prog="p")
    action = parser.add_argument("--x", action="store")
    assert type(action) is cli._StoreOnce
    with pytest.raises(cli._BadInput) as caught:
        parser.parse_args(["--x", "1", "--x", "2"])
    assert str(caught.value) == "argument --x: given twice: '1', then '2'"
    assert capsys.readouterr().err.startswith("usage: p ")


@pytest.mark.parametrize("command,option", SINGLE, ids=[f"{c} {o}" for c, o in SINGLE])
def test_a_single_value_option_given_twice_is_refused_naming_both_values(command, option, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    action = action_of(command, option)
    first, second = strings(action)
    code, out, err = run([command, option, *first, option, *second])
    line = f"error: argument {'/'.join(action.option_strings)}: given twice: {shown(held(action, first))}, then "
    line += shown(held(action, second))
    assert (code, out, err.splitlines()[-1]) == (2, "", line)
    assert err.startswith(f"usage: model-routing {command} ")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("command,words,line", [
    ("calibrate", ["--results", "r0.jsonl", "--results", "r1.jsonl", "--stats", "s.json"],
     "error: argument --results: given twice: 'r0.jsonl', then 'r1.jsonl'"),
    ("promote", ["--task", "t", "--challenger", "c", "--margin", "0.05", "--margin", ".1"],
     "error: argument --margin: given twice: 0.05, then 0.1"),
    ("prices", ["--check", "--today", "2027-03-04", "--today", "2027-03-05"],
     "error: argument --today: given twice: 2027-03-04, then 2027-03-05"),
    ("drift", ["--log", "a.jsonl", "--audits", "b.jsonl", "--window", "7d", "--window", "30d"],
     "error: argument --window: given twice: 7, then 30"),
    ("pairs", ["--log", "a.jsonl", "--out", "p.jsonl", "--routes", "a/x", "b/y", "--routes", "c/z", "d/w"],
     "error: argument --routes: given twice: 'a/x' 'b/y', then 'c/z' 'd/w'"),
    ("calibrate", ["--results", "r.jsonl", "--stats", "s.json", "--stats", "s.json"],
     "error: argument --stats: given twice: 's.json', then 's.json'"),
    # from v1.1028 (row ARGS2) an abbreviation is an unknown option; to v1.1027 this case named --results'
    # given-twice line
    # and from v1.1036 (row ARGS3) the line adds the clause naming --results
    ("calibrate", ["--res", "r0.jsonl", "--results", "r1.jsonl", "--stats", "s.json"],
     "error: unrecognized arguments: --res r0.jsonl; --res: did you mean --results?"),
    ("calibrate", ["--results=r0.jsonl", "--results", "r1.jsonl", "--stats", "s.json"],
     "error: argument --results: given twice: 'r0.jsonl', then 'r1.jsonl'"),
    ("calibrate", ["--results", "a", "--results", "b", "--results", "c", "--stats", "s.json"],
     "error: argument --results: given twice: 'a', then 'b'"),
    # review iter-981 nit 7: argparse reads a value before it calls the action, so its own line comes first
    ("promote", ["--task", "t", "--challenger", "c", "--margin", "0.1", "--margin", "x"],
     "error: argument --margin: must be a number in [0, 1), got 'x'"),  # from v1.1071 (row NUM2)
    ("calibrate", ["--stats", "s.json", "--results", "a", "--results"],
     "error: argument --results: expected one argument"),
], ids=["string", "float", "day", "window", "two-values", "same-value", "abbreviation", "equals-form", "three-times",
        "second-refused-by-its-type", "second-with-no-value"])
def test_the_line_names_the_option_and_its_values_as_the_type_reads_them(command, words, line, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code, out, err = run([command, *words])
    assert (code, out, err.splitlines()[-1]) == (2, "", line)
    assert list(tmp_path.iterdir()) == []


# --- what still repeats -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("command,option", REPEATING, ids=[f"{c} {o}" for c, o in REPEATING])
def test_an_append_or_extend_option_given_twice_still_holds_both_values(command, option):
    action = action_of(command, option)
    first, second = strings(action)
    args = cli._build_parser().parse_args([command, *fill(command, action), option, *first, option, *second])
    assert getattr(args, action.dest) == [convert(action, t) for t in first + second]


@pytest.mark.parametrize("command,option", FLAGS, ids=[f"{c} {o}" for c, o in FLAGS])
def test_a_flag_given_twice_is_still_set(command, option):
    action = action_of(command, option)
    args = cli._build_parser().parse_args([command, *fill(command, action), option, option])
    assert getattr(args, action.dest) is True


def test_one_parser_reads_two_command_lines_that_each_give_an_option_once():
    parser = cli._build_parser()
    for results in ("r0.jsonl", "r1.jsonl"):
        args = parser.parse_args(["calibrate", "--results", results, "--stats", "s.json"])
        assert (args.results, args.stats) == (results, "s.json")


# --- the probe ------------------------------------------------------------------------------------------------------

def test_calibrate_given_two_results_files_merges_neither_and_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    r0, r1 = tmp_path / "r0.jsonl", tmp_path / "r1.jsonl"
    r0.write_bytes(R0)
    r1.write_bytes(R1)
    code, out, err = run(["calibrate", "--results", "r0.jsonl", "--results", "r1.jsonl", "--stats", "s.json",
                          "--outcomes", "o.jsonl"])
    assert (code, out, err.splitlines()[-1]) == (2, "", "error: argument --results: given twice: 'r0.jsonl', then 'r1.jsonl'")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["r0.jsonl", "r1.jsonl"]   # no stats, lock or outcomes file
    assert (r0.read_bytes(), r1.read_bytes()) == (R0, R1)   # review iter-981 nit 4: whole bytes


def test_promote_given_two_outcomes_files_is_no_usage_error(tmp_path, monkeypatch):
    # named test_promote_given_two_outcomes_files_names_both until v1.1022 (row OUT4), from which promote
    # --outcomes is given once per file (tests/test_promote_outcomes_rotated_v1_1022.py): the parse passes and the
    # packaged tasks file, which holds no demo task, gives the line, before either FILE is read
    monkeypatch.chdir(tmp_path)
    code, out, err = run(["promote", "--task", "demo_faithfulness_judge", "--challenger", "demo/atlas-max",
                          "--margin", "0.05", "--outcomes", "p3-o.jsonl.1", "--outcomes", "p3-o.jsonl"])
    assert (code, out) == (2, "")
    assert err.splitlines() == ["error: unknown task: 'demo_faithfulness_judge'"]
    assert list(tmp_path.iterdir()) == []


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "- v1.1020 an option given twice (row ARGS1, SCOUT iter 980): to v1.1019 an option that takes one value, given twice in one command, kept the second value and dropped the first with no word, argparse's default, so `calibrate --results A --results B --stats S` exited 0 having merged B alone, and `promote ... --outcomes A --outcomes B` judged on B alone with a message about B's data alone. From v1.1020 such a command is a usage error: it prints the command's usage line and `error: argument OPTION: given twice: FIRST, then SECOND`, exit 2, nothing on stdout, and stops before any file is read or written. OPTION is the option as the parser names it, so an abbreviation or the `--option=value` form names the whole option; FIRST and SECOND are the two values as the option's type reads them, a string in quotes as Python's `repr` gives it (`'A'`), any other value as `str` gives it (`--margin 0.05 --margin .1` names `0.05, then 0.1`, `--window 7d --window 30d` names `7, then 30`), and the two values of an option that takes two (`pairs --routes ROUTED SHADOW`) joined by a space. A third is never reached: the run stops at the second.",
    '  - v1.1020 which options: every option of every command that argparse stores with its default action, `store`, those with `required=True`, those of `promote`\'s group of `--task` and `--workflow`, and `pairs --routes` (`nargs=2`) among them. The options meant to repeat keep their actions and are unchanged: every `--log` (`action="append"`, 8.2 v1.620), every `--exclude`, `evaluate`\'s `--bar`, `--flavor`, `--root` and `--leaf`, and `select-pair`\'s `--root` and `--leaf` (`action="extend"`). A flag that takes no value (`action="store_true"`: `--json`, `--take-stale-lock`, `--session-warm`, `--checked` and the rest) given twice is accepted as before, since it holds no value a second could drop. A command\'s positional arguments are unchanged.',
    '  - v1.1020 the same value twice: `--stats s.json --stats s.json` is refused too, by the same line, since the rule is that an option of one value is given once; a job that builds its command line from a default and its own options learns on its first run that it gives one twice, whether the two values agree or not.',
    '  - v1.1020 code and tests: `_Parser` (model_routing/cli.py) registers `_StoreOnce`, a subclass of argparse\'s store action, for the default action and for `"store"`, so every command\'s parser, made by `add_subparsers(parser_class=_Parser)`, builds its single-value options with it; `_StoreOnce.__call__` of an option keeps the namespace it was called on, by a weak reference, with the value, and when it is called again on that namespace raises `argparse.ArgumentError`, which argparse hands to `_Parser.error`, so `main` prints the line and returns 2. Tests (tests/test_cli_once_v1_1020.py): every single-value option of every command, found by walking the parser, given twice, exit 2, the line, stdout empty and the folder the values name left empty, so an option added later is covered; the line pinned for a string, a float, a day, a window and `--routes`; the same value twice; a third value, the line naming the first two; an abbreviation and the `=` form; a second value the type refuses keeping the type\'s line; each append and extend option given twice still holding both values; each flag given twice still set; every option of every command one of help, `_StoreOnce`, append, extend and `store_true`, so an option of another action fails until this rule names it; a positional stored twice keeping the second; an option of `action="store"` built with `_StoreOnce`; one parser reading two command lines that each give an option once; the probe\'s `calibrate --results r0.jsonl --results r1.jsonl --stats S` with S, its lock file and the outcomes file absent and both results files unchanged, and `promote --outcomes` given twice naming both files. Three older tests gave an option a second time to override their base command line\'s value, argparse keeping the last: tests/test_consensus_labels_cli.py (`--judges`, `--reruns`), tests/test_promote_cli.py (`--margin`) and tests/test_promote_workflow_policy.py (`--registry`); from v1.1020 each replaces the value.',
    "  - v1.1020 unchanged: every command line that gives each single-value option at most once; argparse's own lines (`expected one argument`, a type's line, `the following arguments are required`, `not allowed with argument`), so a second value its type refuses, or a second option with no value, gives argparse's line, not the given-twice line, since argparse reads a value before it calls the action (`--margin 0.1 --margin x` gives `invalid float value: 'x'`); the exit codes; every README transcript and evidence file; `model_routing.__all__`.",
]
LINE = "- v1.1020 (2026-12-18): spec, code and tests (10, row ARGS1, SCOUT iter 980). An option that takes one value, given twice in one command, is a usage error, exit 2 with the command's usage line and `error: argument OPTION: given twice: FIRST, then SECOND` and nothing read or written, where v1.1019 kept the second value and dropped the first with no word, so `calibrate --results A --results B` merged B alone. The options that repeat (`--log`, `--exclude` and the other append and extend options) and flags are unchanged, as is every README transcript and evidence file."
CLAUSE = 'v1.1020, spec, code and tests: an option that takes one value, given twice in one command, is a usage error naming the option and both values, exit 2 with nothing read or written, where v1.1019 kept the second and dropped the first (row ARGS1)'


def test_the_spec_items_follow_v1_411_s_evaluate_line_in_section_10():
    # named test_the_spec_items_end_section_10_after_v1_411_s_evaluate_line until v1.1022 (row OUT4), whose items
    # follow them
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.411 `evaluate` (12.4): once it has printed its tables ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("- v1.1022 outcomes files (row OUT4, SCOUT iter 980; ")
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1020_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_line_ends_the_file_and_the_status_line_leads_with_v1_1020 until v1.1021 (row
    # OUT3), whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1020_and_its_clause_comes_second_in_the_status_line until v1.1024 (row
    # CAL10b), whose clause pushed v1.1019's off, so v1.1020's was the line's last, and
    # test_the_changelog_holds_v1_1020_and_its_clause_ends_the_status_line until v1.1025 (row CAL10c), whose
    # clause pushed v1.1020's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-181] == LINE and len(LINE.encode("utf-8")) <= 600 and LINE.isascii()
    assert changelog[-180].startswith("- v1.1021 (2026-12-18): ")
    assert changelog[-182].startswith("- v1.1019 (2026-12-17): ")
    assert not any(d in LINE for d in NO_DASH)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1020, " not in status and "(row ARGS1)" not in status  # from v1.1025
    assert status.count("; v1.") == 4 and status.endswith("(row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029 (row CAL10e)
    assert "; v1.1023, " not in status and "(row OUT4b)" not in status  # from v1.1028 (row ARGS2)
    assert "; v1.1022, " not in status and "(row OUT4)" not in status  # from v1.1027 (row CAL10a)
    assert "; v1.1021, " not in status and "(row OUT3)" not in status  # from v1.1026 (row CAL10d)
    assert "; v1.1019, " not in status and "(row CAL9d)" not in status  # from v1.1024 (row CAL10b)
    assert "; v1.1015, " not in status and "(row CAL9)" not in status
    assert "; v1.1016, " not in status and "(row CAL9b)" not in status  # from v1.1021 (row OUT3)
    assert "; v1.1017, " not in status and "(row CAL10)" not in status  # from v1.1022 (row OUT4)
