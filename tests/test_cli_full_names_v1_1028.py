"""DESIGN 10 v1.1028 (row ARGS2, SCOUT iter 990): a `model-routing` long option is taken only by its full name, as
`--name VALUE` or `--name=VALUE`; any other word that starts with `--` is an unknown option, refused as one was to
v1.1027, exit 2, with nothing read or written.

To v1.1027 every parser took a long option by any prefix no other option of the command starts (argparse's
`allow_abbrev`), so `calibrate --results R --stats S --out FILE` exited 0 having appended the run's outcome records
to FILE. The walks below read every command's parser, so an option added later is covered. Committed ahead of the
code (v1.1028 red commit).
"""

import argparse
import contextlib
import io
import re
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
POOL = ["2", "3", "7d", "30d", "2027-01-02", "x", "0.2"]  # a share from v1.1071 (row NUM2)
R0 = b'{"task": "t", "model": "m", "correct": true}\n'
TOP_USAGE = "usage: model-routing [-h]"
# SCOUT iter 990's probe4.txt: (name, command, the option a prefix took to v1.1027)
PROBE = [("--cache", "delegate", "--cached-read-ratio"), ("--check", "pairs", "--checked"),
         ("--current", "report", "--current-prices"), ("--out", "calibrate", "--outcomes"),
         ("--out", "evaluate", "--outcomes"), ("--out", "delegate", "--output-reread-share"),
         ("--out", "promote", "--outcomes"), ("--slice", "evaluate", "--slice-by"),
         ("--task", "select", "--tasks"), ("--task", "report", "--tasks"), ("--task", "delegate", "--tasks"),
         ("--task", "drift", "--tasks"), ("--task", "select-pair", "--tasks"), ("--task", "select-workflow", "--tasks"),
         ("--task", "prices", "--tasks"), ("--workflow", "calibrate", "--workflows"),
         ("--workflow", "select-workflow", "--workflows")]


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def commands():
    [sub] = [a for a in cli._build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    return sub.choices


def names(parser):
    return {s for a in parser._actions for s in a.option_strings}


def value(action):
    """One value string ``action``'s type reads (its first choice, if it has choices)."""
    if action.choices:
        return str(next(iter(action.choices)))
    for text in POOL:
        try:
            if callable(action.type):
                action.type(text)
        except (argparse.ArgumentTypeError, TypeError, ValueError):
            continue
        return text
    raise AssertionError(action.option_strings)


def words(action):
    k = action.nargs if isinstance(action.nargs, int) else 1
    return [value(action)] * k


def fill(parser, skip=None):
    """The words a parse needs: the positionals, then the required options and one option of each required group,
    by their full names, ``skip``'s own left out."""
    out = []
    for action in parser._actions:
        if isinstance(action, argparse._HelpAction) or action is skip:
            continue
        if not action.option_strings:
            out += words(action)
        elif action.required:
            out += [action.option_strings[-1], *words(action)]
    for group in parser._mutually_exclusive_groups:
        if group.required and skip not in group._group_actions:
            first = group._group_actions[0]
            out += [first.option_strings[-1], *words(first)]
    return out


def walk_pairs():
    """Each (name, command) where ``name`` is an option's full name on some command and, on ``command``, no option
    but the start of exactly one."""
    opts = {k: sorted(s for s in names(v) if s.startswith("--")) for k, v in commands().items()}
    every = sorted({s for v in opts.values() for s in v})
    found = []
    for name in every:
        for command, own in opts.items():
            starts = [o for o in own if o.startswith(name)]
            if name not in own and len(starts) == 1:
                found.append((name, command, starts[0]))
    return found


PAIRS = walk_pairs()


# --- every parser ---------------------------------------------------------------------------------------------------

def test_the_top_parser_and_every_command_s_parser_take_no_prefix():
    parser = cli._build_parser()
    assert parser.allow_abbrev is False
    assert len(commands()) == 14
    for command, sub in commands().items():
        assert type(sub) is cli._Parser and sub.allow_abbrev is False, command
    assert cli._Parser(prog="p", allow_abbrev=True).allow_abbrev is False   # whatever its caller passes


def test_the_walk_holds_the_probe_s_seventeen_pairs():
    assert [p for p in PROBE if p in PAIRS] == PROBE
    assert len(PROBE) == 17 and len(set(PROBE)) == 17


@pytest.mark.parametrize("form", ["space", "equals"])
@pytest.mark.parametrize("name,command,meant", PAIRS, ids=[f"{c} {n}" for n, c, _ in PAIRS])
def test_a_pair_s_name_is_an_unknown_option_with_nothing_written(name, command, meant, form, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    given = [name, "v.txt"] if form == "space" else [f"{name}=v.txt"]
    code, out, err = run([command, *fill(commands()[command]), *given])
    # from v1.1036 (row ARGS3) the command's usage line and a clause naming the option the name starts; to v1.1035
    # the top usage line and the bare unrecognized line
    assert (code, out, err.splitlines()[-1]) == (2, "", "error: unrecognized arguments: " + " ".join(given)
                                                 + f"; {name}: did you mean {meant}?")
    assert err.startswith(f"usage: model-routing {command} [-h]")
    assert list(tmp_path.iterdir()) == []


def test_every_prefix_of_every_option_that_is_no_option_of_its_command_is_refused(capsys):
    parser = cli._build_parser()
    seen = 0
    for command, sub in commands().items():
        own = names(sub)
        base = fill(sub)
        for option in sorted(s for s in own if s.startswith("--")):
            for k in range(3, len(option)):
                prefix = option[:k]
                if prefix in own:
                    continue
                for given in ([prefix, "v"], [f"{prefix}=v"]):
                    with pytest.raises(cli._BadInput) as caught:
                        parser.parse_args([command, *base, *given])
                    # from v1.1036 (row ARGS3) a clause follows; tests/test_cli_unknown_words_v1_1036.py pins it whole
                    assert str(caught.value).startswith("unrecognized arguments: " + " ".join(given)
                                                        + f"; {prefix}: did you mean "), (command, given)
                    seen += 1
    assert seen > 1800
    capsys.readouterr()


# --- full names unchanged -------------------------------------------------------------------------------------------

def single_value_options():
    found = []
    for command, sub in commands().items():
        for action in sub._actions:
            if action.option_strings and type(action) in (cli._StoreOnce, argparse._AppendAction) \
                    and action.nargs is None:
                found.append((command, action.option_strings[-1]))
    return found


SINGLE = single_value_options()


@pytest.mark.parametrize("command,option", SINGLE, ids=[f"{c} {o}" for c, o in SINGLE])
def test_an_option_by_its_full_name_is_taken_in_either_form(command, option):
    sub = commands()[command]
    [action] = [a for a in sub._actions if option in a.option_strings]
    text = value(action)
    held = action.type(text) if callable(action.type) else text
    held = [held] if isinstance(action, argparse._AppendAction) else held
    for given in ([option, text], [f"{option}={text}"]):
        args = cli._build_parser().parse_args([command, *fill(sub, action), *given])
        assert getattr(args, action.dest) == held, (command, given)


def test_the_walk_of_full_names_finds_the_probe_s_options():
    assert len(SINGLE) > 90
    for pair in [("calibrate", "--outcomes"), ("calibrate", "--results"), ("promote", "--task"),
                 ("promote", "--outcomes"), ("demo", "--out"), ("pairs", "--out"), ("report", "--log")]:
        assert pair in SINGLE, pair


def test_a_flag_by_its_full_name_is_still_set():
    args = cli._build_parser().parse_args(["pairs", *fill(commands()["pairs"]), "--checked"])
    assert args.checked is True


# --- the probe and the order of the errors -------------------------------------------------------------------------

@pytest.mark.parametrize("given", [["--out", "report.txt"], ["--out=report.txt"]], ids=["space", "equals"])
def test_calibrate_given_out_writes_no_outcome_records(given, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "r.jsonl").write_bytes(R0)
    code, out, err = run(["calibrate", "--results", "r.jsonl", "--stats", "s.json", *given])
    assert (code, out, err.splitlines()[-1]) == (2, "", "error: unrecognized arguments: " + " ".join(given)
                                                 + "; --out: did you mean --outcomes?")   # the clause from v1.1036
    assert err.startswith("usage: model-routing calibrate [-h]")   # TOP_USAGE to v1.1035 (row ARGS3)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["r.jsonl"]   # no report.txt, stats or lock file
    assert (tmp_path / "r.jsonl").read_bytes() == R0


@pytest.mark.parametrize("args,usage,line", [
    (["calibrate", "--res", "r.jsonl", "--stats", "s.json"], "usage: model-routing calibrate ",
     "error: the following arguments are required: --results"),
    (["calibrate", "--results", "r.jsonl", "--stats", "a", "--stats", "b", "--out", "x"],
     "usage: model-routing calibrate ", "error: argument --stats: given twice: 'a', then 'b'"),
    (["calibrate", "--hel"], "usage: model-routing calibrate ",
     "error: the following arguments are required: --results, --stats"),
    (["report", "--lo", "calls.jsonl", "--js"], "usage: model-routing report ",
     "error: the following arguments are required: --log"),
    # from v1.1036 (row ARGS3) the command's usage line and the clause; TOP_USAGE and the bare line to v1.1035
    (["calibrate", "--res", "r0.jsonl", "--results", "r1.jsonl", "--stats", "s.json"], "usage: model-routing calibrate ",
     "error: unrecognized arguments: --res r0.jsonl; --res: did you mean --results?"),
], ids=["required-prefix", "given-twice-first", "help-prefix", "report-prefixes", "prefix-and-full-name"])
def test_the_error_a_command_s_parser_meets_comes_first(args, usage, line, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code, out, err = run(args)
    assert (code, out, err.splitlines()[-1]) == (2, "", line)
    assert err.startswith(usage)
    assert list(tmp_path.iterdir()) == []


def test_a_prefix_of_a_command_name_is_still_an_invalid_choice(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code, out, err = run(["cal", "--results", "r.jsonl", "--stats", "s.json"])
    assert (code, out) == (2, "")
    assert err.splitlines()[-1].startswith("error: argument command: invalid choice: 'cal' (choose from ")
    assert list(tmp_path.iterdir()) == []


# --- the documents --------------------------------------------------------------------------------------------------

LINE_RE = re.compile(r"model-routing\s+([a-z-]+)((?:[ \t]+[^\s`|;&)\"']+)*)")


def span_re():
    cmds = "|".join(sorted(map(re.escape, commands()), key=len, reverse=True))
    return re.compile(r"`(?:model-routing )?(" + cmds + r") (--[^`]*)`")


def not_full(command, rest):
    own = names(commands()[command])
    bad = []
    for word in rest.split():
        if word.startswith("--") and len(word) > 2:
            name = re.split(r"[=,.:)\]]", word, maxsplit=1)[0]
            if name not in own:
                bad.append(name)
    return bad


def test_every_command_line_of_readme_design_and_the_workflows_gives_full_names():
    lines_seen, spans_seen, bad = 0, 0, []
    span = span_re()
    sources = [(README, True), (DESIGN, True)] + [(w, False) for w in WORKFLOWS]
    for path, spans in sources:
        for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
            if path == DESIGN and line in ITEMS:
                continue   # these items quote the lines v1.1028 refuses
            for m in LINE_RE.finditer(line):
                if m.group(1) in commands():
                    lines_seen += 1
                    bad += [(path.name, n, m.group(1), w) for w in not_full(m.group(1), m.group(2))]
            if spans:
                for m in span.finditer(line):
                    spans_seen += 1
                    bad += [(path.name, n, m.group(1), w) for w in not_full(m.group(1), m.group(2))]
    assert bad == []
    assert lines_seen > 100 and spans_seen > 400   # the patterns are not vacuous


def test_the_skipped_design_lines_are_these_items_and_quote_refused_lines():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    assert sum(line in ITEMS for line in lines) == len(ITEMS)
    span = span_re()
    quoted = [(m.group(1), w) for item in ITEMS for m in span.finditer(item) for w in not_full(m.group(1), m.group(2))]
    assert ("calibrate", "--out") in quoted and ("calibrate", "--res") in quoted and ("calibrate", "--hel") in quoted


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "- v1.1028 an option by its full name (row ARGS2, SCOUT iter 990; 10 v1.1020): to v1.1027 the top parser and every command's parser took a long option by any prefix of its name that no other option of the command starts, argparse's `allow_abbrev` default, with no word, so `calibrate --results R --stats S --out FILE` exited 0 having appended the run's outcome records to FILE, since `--out`, the full name of an output path on `demo`, `pairs` and `consensus-labels`, is the start of `calibrate`'s `--outcomes` alone, and `--task`, a task ID on `promote`, was taken as `--tasks`, a tasks file, on `select`, `report`, `delegate`, `drift`, `select-pair`, `select-workflow` and `prices`; and an option a later version added could bind a prefix a job gave to the new option, or make it a usage error. From v1.1028 a long option is taken only by its full name, as `--name VALUE` or `--name=VALUE`, and any other word that starts with `--` is an unknown option, refused as an unknown option was to v1.1027: the top parser's usage line (`usage: model-routing [-h]` and its list of commands) and `error: unrecognized arguments: WORDS`, exit 2, nothing on stdout, and no file read or written, since `main` reads the whole command line before any command code runs. WORDS are the words no option or positional took, in order, joined by a space, so the case above gives `--out FILE`, and `--out=FILE` gives `--out=FILE`. `--help` is taken by its full name alone too, so `calibrate --hel` prints no help.",
    "  - v1.1028 which error comes first: argparse lists the unknown words once it has read the whole command line, after the command's parser has ended, so an error that parser meets while it reads comes first, with the command's usage line: v1.1020's given-twice line, a type's line, `expected one argument`, and `the following arguments are required`, which is what a prefix of a required option meets, since the option it meant is then not given (`calibrate --res R --stats S` gives `error: the following arguments are required: --results`). The run stops at the first, exit 2, as before. Command names are unchanged: argparse takes no prefix of one, so `cal` is an `invalid choice`.",
    "  - v1.1028 the walk: by a walk of the 14 commands' parsers at v1.1027, 17 (name, command) pairs had a name that is an option's full name on one command and the start of one option, a different one, on another, so a job that copied an option across commands met them: `--out` on `calibrate`, `evaluate` and `promote` (`--outcomes`) and on `delegate` (`--output-reread-share`), `--task` on the seven commands above (`--tasks`), `--workflow` on `calibrate` and `select-workflow` (`--workflows`), `--current` on `report` (`--current-prices`), `--slice` on `evaluate` (`--slice-by`), `--check` on `pairs` (`--checked`) and `--cache` on `delegate` (`--cached-read-ratio`). Each is refused from v1.1028, as is every other prefix of every option of every command that is no option of that command.",
    "  - v1.1028 no deprecation step and no major version: no minor version comes first in which a prefix is still taken and one `warning:` line names the full option, for three reasons. No prefix is in DESIGN, README, a command's `--help` or a workflow (a scan of their `model-routing` command lines and command code spans, these items aside, which quote the lines this version refuses), so no documented command line changes, as v1.1020 refused a second value no document gave. Such a step would keep for a minor version the harm this version removes, a word bound to an option the job did not mean while the run exits 0, and a scheduled job's log may hold its `warning:` line unread. And the refusal comes before any file is read or written, so a job that gave a prefix loses no data and learns on its first run which word to write in full; `model_routing.__all__` and every Python name are unchanged.",
    '  - v1.1028 earlier words and unchanged: v1.1020\'s "OPTION is the option as the parser names it, so an abbreviation or the `--option=value` form names the whole option" holds to v1.1027; from v1.1028 an abbreviation is an unknown option, as above, and the `=` form still names the whole option, so tests/test_cli_once_v1_1020.py\'s abbreviation case, `calibrate --res r0.jsonl --results r1.jsonl --stats s.json`, gives `error: unrecognized arguments: --res r0.jsonl` from v1.1028. Unchanged: every command line that gives each option by its full name, in either form; positionals, flags, the options that repeat and v1.1020\'s given-twice line; the exit codes; every README transcript and evidence file; `model_routing.__all__`.',
    "  - v1.1028 code and tests: `_Parser.__init__` (model_routing/cli.py) passes `allow_abbrev=False` to argparse whatever its caller passes, so the top parser and every command's parser, made by `add_subparsers(parser_class=_Parser)`, take a long option by its full name alone. Tests (tests/test_cli_full_names_v1_1028.py): the top parser and every command's parser built so, found by walking the parser; the walk's pairs, the 17 above among them, each refused in the space and `=` forms with the line, stdout empty and the folder left empty; every prefix of every option of every command that is no option of that command refused, so an option added later is covered; every option of one value of every command taken by its full name in the space and `=` forms; the probe's `calibrate --results R --stats S --out FILE` with FILE, S and its lock file absent and R unchanged; a prefix of a required option, a given-twice option before an unknown one, `--hel`, and a prefix of a command name; and every `model-routing` command line and command code span of README.md and DESIGN.md, these items aside, and every `model-routing` line of the workflows giving each option by its full name. tests/test_cli_once_v1_1020.py's abbreviation case gives the v1.1028 line, and tests/test_promote_outcomes_rotated_v1_1022.py's items test finds these items after v1.1022's.",
]
LINE = '- v1.1028 (2026-12-18): spec, code and tests (10, row ARGS2, SCOUT iter 990). A `model-routing` long option is taken only by its full name, as `--name VALUE` or `--name=VALUE`, and any other `--` word is an unknown option, exit 2 with `error: unrecognized arguments: WORDS` and nothing read or written, where v1.1027 took any prefix no other option starts, so `calibrate --results R --stats S --out FILE` exited 0 having appended outcome records to FILE. Full names, the exit codes and every README transcript and evidence file are unchanged.'
CLAUSE = 'v1.1028, spec, code and tests: a `model-routing` long option is taken only by its full name and any other `--` word is refused as an unknown option, exit 2, where v1.1027 took a prefix with no word, so `--out FILE` on `calibrate` appended outcome records to FILE (row ARGS2)'


def test_the_spec_items_follow_v1_1030_s_and_precede_v1_1036_s():
    # named test_the_spec_items_follow_v1_1022_s_and_end_section_10 until v1.1030 (row OUT5), whose items precede them,
    # and test_the_spec_items_follow_v1_1030_s_and_end_section_10 until v1.1036 (row ARGS3), whose items follow them
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1030 code and tests: `_cmd_promote` ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("- v1.1036 an unknown word names its command ")
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1028_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1028_and_the_status_line_leads_with_it until v1.1029 (row CAL10e),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1028_and_its_clause_comes_second_in_the_status_line until v1.1033 (row DOC113),
    # whose clause pushed v1.1028's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-173] == LINE
    assert changelog[-174].startswith("- v1.1027 (2026-12-18): ")
    assert changelog[-172].startswith("- v1.1029 (2026-12-18): ")  # from v1.1029 (row CAL10e)
    assert sum(x.startswith("- v1.1028 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1023, " not in status and "(row OUT4b)" not in status  # v1.1028's clause pushed v1.1023's off
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # from v1.1029 (row CAL10e)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
