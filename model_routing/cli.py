"""Command line interface: ``model-routing select|calibrate|report|demo|evaluate|delegate|plan|promote|pairs|drift|consensus-labels|select-pair|select-workflow|prices``."""

from __future__ import annotations

import argparse
import difflib
import functools
import hashlib
import inspect
import io
import json
import math
import os
import re
import signal
import socket
import stat
import sys
import unicodedata
import weakref
from collections import Counter
from dataclasses import asdict
from datetime import date, datetime, time, timedelta, timezone
from fractions import Fraction
from pathlib import Path
from typing import Iterable, List, Optional, Set, Tuple

from . import DATA_DIR
from .budget import BudgetExceeded, load_budgets
from .demo import run_demo
from .monitor import (_GZIP_START, _line_value, _numbered_lines, _numbered_objects, _placed_logs, audited_results,
                      budget_report, delegation_follow, drift_check, load_audits, load_records, opportunities,
                      pair_results, report, shadow_pairs)
from .priors import Priors
from .promotion import _check_record, _combination, pair_outcomes, pair_workflow_outcomes, paired_promotion
from .registry import Registry
from .router import BATCH, FLAVORS, NoModelClearsBar, Policy, Router, _exclusions
from .stats import (Stats, _item_key, _link_end, _planned_successes, _temp_tie, calibrate_from_results,
                    consensus_labels, item_outcomes,
                    items_needed, wilson_lower_bound, workflow_candidates)
from .tasks import _json_value, _shown, is_slice_name, load_tasks, load_workflows

EXIT_OK = 0
EXIT_BAD_INPUT = 2
EXIT_NO_MODEL = 3
EXIT_BUDGET = 4  # DESIGN 10 v1.599: a BudgetExceeded ended a call of demo --budgets


class _BadInput(Exception):
    pass


def _given(value) -> str:
    """A value of an option given twice, as v1.1020's line names it: a string as ``repr`` gives it, any other value
    as ``str`` gives it, and the values of an option that takes more than one joined by a space."""
    if isinstance(value, list):
        return " ".join(_given(v) for v in value)
    return repr(value) if isinstance(value, str) else str(value)


class _StoreOnce(argparse._StoreAction):
    """argparse's ``store`` action for an option given at most once in one command (DESIGN 10 v1.1020, row ARGS1).

    argparse keeps the second value of an option given twice and drops the first with no word; from v1.1020 the
    second is a usage error naming both values. The namespace of the first call is held by a weak reference, so
    one parser reads many command lines and only a second value on the same namespace is refused. A positional
    argument is stored as before."""

    def __call__(self, parser, namespace, values, option_string=None):
        if self.option_strings:
            first = getattr(self, "_first", None)
            if first is not None and first[0]() is namespace:
                raise argparse.ArgumentError(self, f"given twice: {_given(first[1])}, then {_given(values)}")
            self._first = (weakref.ref(namespace), values)
        super().__call__(parser, namespace, values, option_string)


# DESIGN 10 v1.1050 (row ARGS6): whether the argparse in use takes a color keyword (3.14 on), read once at import
_ARGPARSE_COLOR = "color" in inspect.signature(argparse.ArgumentParser.__init__).parameters

# DESIGN 10 v1.1062 limits, restated at v1.1063 (row NUM1a): the test 3.14's argparse tells a value from an option
# name by, a word that starts with `-`, then `.` or not, then a digit, where 3.10 to 3.13 took only `-` then digits,
# or digits around one `.`, so `--max-items -1_000` reaches the option's parser on every Python version
_NEGATIVE_NUMBER = re.compile(r"-\.?\d")


class _OptionWords(list):
    """An option's words as argparse's ``_get_values`` reads them, ``remove`` keeping each ``--`` (DESIGN 10 v1.1062
    limits, restated at v1.1064, row NUM1b): 3.10's argparse strips the first ``--`` from the words of every
    argument but the command, so ``--max-items=--`` left the option an empty list, where 3.11 on strip only a
    positional's and hand the option's parser the word ``--``."""

    def remove(self, value):
        # only a `--` is kept: any other word is removed, or refused, as a list does (review iter-1039 nit 2)
        if value != "--":
            super().remove(value)


class _Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        # DESIGN 10 v1.1028 (row ARGS2): a long option is taken only by its full name, whatever the caller passes
        kwargs["allow_abbrev"] = False
        if _ARGPARSE_COLOR:
            # DESIGN 10 v1.1050 (row ARGS6): usage and help text is plain, whatever the caller or add_parser passes,
            # so FORCE_COLOR and PYTHON_COLORS change no byte on 3.14, whose argparse colors it by default
            kwargs["color"] = False
        super().__init__(*args, **kwargs)
        # DESIGN 10 v1.1063 (row NUM1a): a word such as `-1e3` is a value wherever it stands, as on 3.14; argparse
        # reads this matcher only as it parses, and 3.10 to 3.13 check a new option's name by its group's own
        # matcher, so no option of the CLI may be named so (review iter-1038 should-fix 1; a test checks none is)
        self._negative_number_matcher = _NEGATIVE_NUMBER
        # DESIGN 10 v1.1020 (row ARGS1): every option stored by the default action is given at most once
        self.register("action", None, _StoreOnce)
        self.register("action", "store", _StoreOnce)

    def _get_values(self, action, arg_strings):
        # DESIGN 10 v1.1064 (row NUM1b): an option's words keep their `--` on every Python version, as 3.11 on keep
        # them, so `--X=--` hands the option's parser the word `--`; a positional's words are as argparse reads them
        if action.option_strings and "--" in arg_strings:
            arg_strings = _OptionWords(arg_strings)
        return super()._get_values(action, arg_strings)

    def parse_known_args(self, args=None, namespace=None):
        # DESIGN 10 v1.1036 (row ARGS3): the parser that read a word no option or positional took refuses it, with its
        # own usage line, so a word after a command name names that command; argparse calls a command's parser by
        # parse_known_args on every Python version CI runs
        namespace, words = super().parse_known_args(args, namespace)
        if words:
            self.error(_unknown_words(self, words))
        return namespace, words

    def _check_value(self, action, value):
        # DESIGN 10 v1.1049 (row ARGS5): argparse decides whether VALUE is refused and the line names it and each
        # choice as repr writes them, as 3.10, 3.11, 3.12.0 to 3.12.7, 3.13.0, 3.13.14 on and 3.14.5 on do, where
        # 3.12.8 on, 3.13.1 to 3.13.13 and 3.14.0 to 3.14.4 write the choices by str (v1.1053, row ARGS5b)
        try:
            super()._check_value(action, value)
        except argparse.ArgumentError:
            raise argparse.ArgumentError(action, _invalid_choice(value, action.choices)) from None

    def error(self, message: str):
        self.print_usage(sys.stderr)
        raise _BadInput(message)


def _command_words(parser: argparse.ArgumentParser, argv: Optional[List[str]]) -> List[str]:
    """The words ``main`` hands to ``parse_args`` (DESIGN 10 v1.1043, row ARGS4, and v1.1044, row ARGS4a): ``argv``,
    or ``sys.argv[1:]`` when it is None, as argparse reads it, less the first ``--`` before the command name, the
    first word that does not start with ``-`` or is ``--``, so the word after that ``--`` is read as the command name
    whatever it starts with. When that word is no command name, the top parser first reads the words before the
    ``--`` by argparse's own ``parse_known_args``, the command not required for that read, as it reads them on any
    line (``-h`` prints the help, ``--help=x`` and a word read as an operand are refused), and then calls ``error``
    with ``_invalid_command``'s line. ``argv`` itself is not changed. To v1.1042 argparse read a first ``--``, and to
    v1.1043 one after other words, and its reading turned on the Python release."""
    words = list(sys.argv[1:] if argv is None else argv)
    at = 0
    while at < len(words) and words[at] != "--" and words[at].startswith("-"):
        at += 1
    if words[at:at + 1] != ["--"]:
        return words
    before, after = words[:at], words[at + 1:]
    [sub] = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    if after and after[0] not in sub.choices:
        sub.required = False
        try:
            argparse.ArgumentParser.parse_known_args(parser, before)
        finally:
            sub.required = True
        parser.error(_invalid_command(after[0], list(sub.choices)))
    return before + after


def _invalid_command(word: str, names: List[str]) -> str:
    """``argument command: invalid choice: WORD (choose from 'A', 'B', ...)``, ``WORD`` and each name as ``repr``
    writes it, the line argparse gives a word that is no command name on 3.10, 3.11, 3.12.0 to 3.12.7, 3.13.0,
    3.13.14 on and 3.14.5 on (DESIGN 10 v1.1043), so it is the same on 3.12.8 on, 3.13.1 to 3.13.13 and 3.14.0 to
    3.14.4, whose argparse writes the names without quotes (v1.1053, row ARGS5b)."""
    return "argument command: " + _invalid_choice(word, names)


def _invalid_choice(value: str, choices: Iterable[str]) -> str:
    """``invalid choice: VALUE (choose from 'A', 'B', ...)``, ``VALUE`` and each choice as ``repr`` writes it, in the
    order ``choices`` lists them: the message argparse gives a word that is no choice of an argument on 3.10, 3.11,
    3.12.0 to 3.12.7, 3.13.0, 3.13.14 on and 3.14.5 on; every parser of the CLI gives it from v1.1049 (DESIGN 10, row
    ARGS5) on every release from 3.10, those that join the choices by str included (v1.1053, row ARGS5b)."""
    return f"invalid choice: {_shown(value)} (choose from {', '.join(repr(c) for c in choices)})"


def _either(names: List[str]) -> str:
    """``A``, ``A or B``, ``A, B or C``."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " or " + names[-1]


def _unknown_words(parser: argparse.ArgumentParser, words: List[str]) -> str:
    """The error line of ``words`` no option or positional of ``parser`` took (DESIGN 10 v1.1036, row ARGS3).

    ``unrecognized arguments: WORDS`` as argparse words it, then, for each distinct NAME among the words, in order,
    that starts with ``--`` and one more character at least, taken up to its first ``=``, and is no option of
    ``parser``: ``; NAME: did you mean OPTIONS?``, OPTIONS the parser's long options that start with NAME, in sorted
    order, or when none does the one ``difflib.get_close_matches`` finds at cut-off 0.8; no clause when neither
    gives one."""
    options = sorted(s for a in parser._actions for s in a.option_strings if s.startswith("--"))
    clauses, seen = [f"unrecognized arguments: {' '.join(words)}"], set()
    for word in words:
        name = word.split("=", 1)[0]
        if not name.startswith("--") or len(name) < 3 or name in options or name in seen:
            continue
        seen.add(name)
        meant = [o for o in options if o.startswith(name)] or difflib.get_close_matches(name, options, n=1, cutoff=0.8)
        if meant:
            clauses.append(f"{name}: did you mean {_either(meant)}?")
    return "; ".join(clauses)


_DIGITS = re.compile(r"[0-9]+")


def _whole_number(text: str, least: int) -> int:
    """A whole-number option's word (DESIGN 10 v1.1062, row NUM1): ASCII digits alone, read as the ``int``
    they spell, at least ``least``; any other word, one ``int`` does not read (more digits than
    ``sys.get_int_max_str_digits()``) or one below ``least`` is a usage error naming the word as typed."""
    value = None
    if _DIGITS.fullmatch(text):
        try:
            value = int(text)
        except ValueError:
            value = None
    if value is None or value < least:
        raise argparse.ArgumentTypeError(f"must be an integer >= {least}, got {_shown(text)}")
    return value


_DECIMAL = re.compile(r"(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def _fraction(text: str, low: float, high: float, low_in: bool, high_in: bool, shown: str) -> float:
    """A fractional option's word (DESIGN 10 v1.1071, row NUM2): ``_DECIMAL`` read as a finite ``float`` in range."""
    value = float(text) if _DECIMAL.fullmatch(text) else math.nan
    if math.isfinite(value) and (low <= value if low_in else low < value) \
            and (value <= high if high_in else value < high):
        return value
    raise argparse.ArgumentTypeError(f"must be {shown}, got {_shown(text)}")


# the twelve fractional options' types (DESIGN 10 v1.1071), low_in and high_in saying whether each end is in
_share = functools.partial(_fraction, low=0.0, high=1.0, low_in=True, high_in=True, shown="a number in [0, 1]")
_open_share = functools.partial(_fraction, low=0.0, high=1.0, low_in=False, high_in=False, shown="a number in (0, 1)")
_margin = functools.partial(_fraction, low=0.0, high=1.0, low_in=True, high_in=False, shown="a number in [0, 1)")
_cost = functools.partial(_fraction, low=0.0, high=math.inf, low_in=True, high_in=False, shown="a finite number >= 0")


def _count_from_0(text: str) -> int:
    """``delegate``'s token options and ``--carry-turns`` (DESIGN 10 v1.1062, 13.7 v1.409): an integer >= 0."""
    return _whole_number(text, 0)


def _count_from_1(text: str) -> int:
    """``evaluate --min-samples``, ``delegate --work-calls``, ``plan --max-items`` and ``consensus-labels --reruns``
    (DESIGN 10 v1.1062): an integer >= 1."""
    return _whole_number(text, 1)


def _lock_age(text: str) -> int:
    """``calibrate --stale-lock-after SECONDS`` (DESIGN 10 v1.1009, row CAL7b): an integer >= 1, else a usage error."""
    return _whole_number(text, 1)


def _seed_count(text: str) -> int:
    """``evaluate --seeds K`` (DESIGN 12.4, v1.266): an integer >= 1, else a usage error."""
    return _whole_number(text, 1)


def _panel_k(text: str) -> int:
    """``evaluate --panel-oracle-k K`` (DESIGN 12.4, v1.912): an integer >= 2, else a usage error."""
    return _whole_number(text, 2)


def _prompt_token_count(text: str) -> int:
    """``select --prompt-tokens N`` (DESIGN 10, v1.507): an integer >= 0, else a usage error."""
    return _whole_number(text, 0)


def _combination_cap(text: str) -> int:
    """``select-workflow --max-combinations N`` (DESIGN 10 v1.721): an integer >= 1, else a usage error."""
    return _whole_number(text, 1)


def _depth(text: str) -> int:
    """``delegate --depth N`` (DESIGN 13.7 v1.762): an integer >= 0, else a usage error."""
    return _whole_number(text, 0)


def _slice_name(text: str) -> str:
    """``select --slice S`` (DESIGN 10, v1.511; 4.2 v1.1115): a non-empty name without '@' and with no white space at
    either end."""
    if not is_slice_name(text):
        raise argparse.ArgumentTypeError(f"must be a non-empty name without '@' and with no white space at either end, "
                                         f"got {_shown(text)}")
    return text


def _session_route(text: str) -> str:
    """``select --session-route ROUTE`` (DESIGN 10 v1.703): a non-empty route ID, else a usage error."""
    if not text:
        raise argparse.ArgumentTypeError(f"must be a non-empty route ID, got {_shown(text)}")
    return text


def _age_limit(text: str) -> int:
    """``prices --check --max-age-days N`` (DESIGN 10 v1.730): an integer >= 0, else a usage error."""
    return _whole_number(text, 0)


_ISO_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _check_day(text: str) -> date:
    """``prices --check --today DAY`` (DESIGN 10 v1.730): a ``YYYY-MM-DD`` string naming a day that exists."""
    try:
        day = date.fromisoformat(text) if _ISO_DAY.fullmatch(text) else None
    except ValueError:
        day = None
    if day is None:
        raise argparse.ArgumentTypeError(f"must be a YYYY-MM-DD day, got {_shown(text)}")
    return day


def _window_days(text: str) -> int:
    """``--window Nd`` (DESIGN 10 v1.634): N an integer >= 1 in decimal digits, then ``d``; from v1.1062
    (row NUM1) N is read by ``_whole_number``, so an N of more digits than ``int`` reads gets this line too."""
    try:
        value = _whole_number(text[:-1], 1) if text.endswith("d") else None
    except argparse.ArgumentTypeError:
        value = None
    if value is None:
        raise argparse.ArgumentTypeError(f"must be a number of days such as 30d, got {_shown(text)}")
    return value


def _window_bounds(today: date, days: int):
    """``(since, until)`` of the N UTC days that end with ``today``, today included, as the ISO
    strings ``audited_results`` reads (DESIGN 10 v1.634)."""
    try:
        first, after = today - timedelta(days=days - 1), today + timedelta(days=1)
    except OverflowError:
        raise _BadInput(f"--window {days}d reaches past the dates Python can hold") from None
    return tuple(datetime.combine(day, time(0), tzinfo=timezone.utc).isoformat() for day in (first, after))


def _window_stats(args, since: str, until: str) -> Stats:
    """The window's stats: the audited calls of ``--log`` whose final record is in ``[since, until)``."""
    (records, wheres), audits = _read_logs(args.log), load_audits(args.audits)
    try:   # DESIGN 8.3 v1.988: 10 v1.939's file and line of a refused record
        return calibrate_from_results(audited_results(records, audits, since=since, until=until))
    except ValueError as exc:
        raise _at_line(exc, wheres) from None


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="model-routing",
                     description="Route each repeated kind of model call to the cheapest "
                                 "model that clears a measured bar, or the best one.")
    sub = parser.add_subparsers(dest="command", parser_class=_Parser)
    sub.required = True

    select = sub.add_parser("select", help="choose a primary model and fallbacks for a task")
    select.add_argument("task")
    select.add_argument("--flavor", default="cost_effective",
                        help="cost_effective or cost_blind")
    select.add_argument("--generator", default=None)
    select.add_argument("--exclude", nargs="+", action="extend", default=[])
    select.add_argument("--prompt-tokens", type=_prompt_token_count, default=None, metavar="N")
    select.add_argument("--slice", type=_slice_name, default=None, metavar="S")
    select.add_argument("--policy", default=None, metavar="FILE",
                        help="a tenant's Policy as a JSON object of allowed_routes, "
                        "allowed_families, region, require_zdr and name")
    select.add_argument("--session-route", type=_session_route, default=None, metavar="ROUTE",
                        help="the route a session's previous call ran on; a switch from it is "
                             "priced with a cold prompt cache")
    select.add_argument("--session-warm", action="store_true",
                        help="with --session-route: that route's cache was read or written on the "
                             "session's latest call inside the cache's life")
    select.add_argument("--registry", default=str(DATA_DIR / "models.json"))
    select.add_argument("--tasks", default=str(DATA_DIR / "example_tasks.json"))
    select.add_argument("--stats", default="stats.json")
    select.add_argument("--priors", default=str(DATA_DIR / "priors.json"))
    select.add_argument("--window", type=_window_days, default=None, metavar="Nd",
                        help="route on the audited calls of the last N UTC days, today included, "
                             "instead of --stats; needs --log and --audits")
    select.add_argument("--log", action="append", default=None, metavar="PATH",
                        help="with --window: a monitor log; give --log once per log")
    select.add_argument("--audits", default=None, metavar="PATH",
                        help="with --window: a JSONL file of {call_id, correct} audits")
    select.add_argument("--json", action="store_true")

    calibrate = sub.add_parser("calibrate", help="merge labeled results into a stats file")
    calibrate.add_argument("--results", required=True)
    calibrate.add_argument("--stats", required=True)
    calibrate.add_argument("--outcomes", default=None, metavar="FILE",
                           help="append one outcome per row, with the results file's sha256")
    calibrate.add_argument("--workflows", default=None, metavar="FILE",
                           help="a workflows file, {\"workflows\": [...]}, as load_workflows reads it: a "
                                "results row that names a workflow counts as one whole run of its steps' routes")
    calibrate.add_argument("--take-stale-lock", action="store_true",
                           help="take over a lock file left by a process of this host that is no longer "
                                "running, with one warning line, where the run is otherwise refused")
    calibrate.add_argument("--stale-lock-after", type=_lock_age, default=None, metavar="SECONDS",
                           help="take over a lock file not modified for more than SECONDS seconds, whatever host "
                                "it names, with one warning line; state an age above the longest calibrate run")

    rep = sub.add_parser("report", help="aggregate a calls.jsonl log")
    rep.add_argument("--log", required=True, action="append",
                     help="a monitor log; give --log once per log to read them together")
    rep.add_argument("--by", default=None, help="the key to group by (default model)")
    rep.add_argument("--json", action="store_true")
    rep.add_argument("--audits", default=None, metavar="PATH",
                     help="a JSONL file of {call_id, correct} audits: adds cost per success")
    rep.add_argument("--cache", action="store_true",
                     help="adds each group's cache hit rate, from the records that carry a cached count")
    rep.add_argument("--shadow", action="store_true",
                     help="keeps shadow calls out of the routed columns and adds their calls and spend")
    rep.add_argument("--opportunities", action="store_true",
                     help="one row per task: calls and spend per day, share of spend and cost per call")
    rep.add_argument("--target-cost-per-call", type=_cost, default=None, metavar="USD",
                     help="with --opportunities: the daily saving if a route at this cost served "
                          "each task, a hypothetical")
    rep.add_argument("--stats", default=None, metavar="PATH",
                     help="with --opportunities: a stats file; adds each task's route that select "
                          "admits and its list cost")
    rep.add_argument("--registry", default=None, metavar="PATH",
                     help="with --stats: the registry (default the packaged models.json)")
    rep.add_argument("--tasks", default=None, metavar="PATH",
                     help="with --stats: the tasks file (default the packaged example_tasks.json); with "
                          "--delegation: the tasks file whose min_delegation_follow flags a row")
    rep.add_argument("--delegation", action="store_true",
                     help="one row per task and parent of the log's mode records: the share of advised "
                          "hand-offs and of advised inline work the agent took")
    rep.add_argument("--anomalies", action="store_true",
                     help="adds each group's count of cache_miss anomaly records; with --by model or task")
    rep.add_argument("--current-prices", default=None, metavar="REGISTRY",
                     help="a registry file: adds each group's spend at its prices, from the logged token "
                          "counts, beside the logged cost_usd")
    rep.add_argument("--sides", action="store_true",
                     help="adds each group's pair attempts and its root and leaf token sums; with "
                          "--current-prices, each side's cost at those prices too")

    demo = sub.add_parser("demo", help="run the offline demo with fictional models")
    demo.add_argument("--out", default="model-routing-demo")
    demo.add_argument("--budgets", default=None, metavar="FILE",
                      help="a budgets JSON file: one ledger for every demo call; a refused call "
                           "exits 4")

    ev = sub.add_parser("evaluate",
                        help="score routing on a held-out split of an outcome matrix")
    ev.add_argument("--outcomes", required=True)
    # default None, not [0.8]: "extend" would append the given bars to a list default
    ev.add_argument("--bar", type=_share, nargs="+", action="extend", default=None)
    ev.add_argument("--seeds", type=_seed_count, default=10)
    ev.add_argument("--flavor", nargs="+", action="extend", default=None,
                    help="flavors to run, in order (default cost_effective cost_blind)")
    ev.add_argument("--calibration-fraction", type=_open_share, default=0.5)
    ev.add_argument("--min-samples", type=_count_from_1, default=30)
    ev.add_argument("--confidence", type=_open_share, default=0.95)
    ev.add_argument("--registry", default=str(DATA_DIR / "models.json"))
    ev.add_argument("--slice-by", default=None, metavar="FIELD",
                    help="the outcome-row key that names each row's slice (DESIGN 12.4 v1.514)")
    ev.add_argument("--cost-per-correct", action="store_true",
                    help="add each strategy's held-out cost per correct item (DESIGN 12.4 v1.570)")
    ev.add_argument("--root", nargs="+", action="extend", default=None, metavar="MODEL",
                    help="with --leaf: the roots of the pair rows; adds each task's pair table "
                         "(DESIGN 12.4 v1.679)")
    ev.add_argument("--leaf", nargs="+", action="extend", default=None, metavar="MODEL",
                    help="with --root: the sub-agent models of the pair rows (DESIGN 12.4 v1.679)")
    ev.add_argument("--panel-oracle-k", type=_panel_k, default=None, metavar="K",
                    help="add a bound on a panel of the K cheapest models passing each bar on calibration, "
                         "every member charged (DESIGN 12.4 v1.912)")
    ev.add_argument("--json", action="store_true")
    ev.set_defaults(parser=ev)  # v1.679: --root or --leaf alone is a usage error (review iter-537 nit 2)

    dg = sub.add_parser("delegate",
                        help="do work of one or more calls of a task inline in the parent "
                             "or hand it to a sub-agent")
    dg.add_argument("task")
    dg.add_argument("--parent", required=True, help="the model of the agent doing the work")
    dg.add_argument("--context-tokens", required=True, type=_count_from_0,
                    help="tokens already in the parent's context")
    dg.add_argument("--brief-tokens", required=True, type=_count_from_0,
                    help="tokens the parent writes to hand the work off")
    dg.add_argument("--result-tokens", required=True, type=_count_from_0,
                    help="tokens the parent reads back from the sub-agent")
    dg.add_argument("--carry-turns", type=_count_from_0, default=0,
                    help="parent calls after the next one that still re-read this work")
    dg.add_argument("--work-calls", type=_count_from_1, default=1,
                    help="successive calls of the task the work takes (default 1)")
    dg.add_argument("--cached-read-ratio", type=_share, default=1.0,
                    help="price of the parent's cached reads of its context in inline "
                         "work, as a fraction of its list input price (default 1.0)")
    dg.add_argument("--output-reread-share", type=_share, default=1.0,
                    help="share of each work call's output that later calls re-read, "
                         "from 0 to 1 (default 1.0, the whole output)")
    dg.add_argument("--brief-output-tokens", type=_count_from_0, default=None,
                    help="output tokens of the call that writes the brief, its reasoning "
                         "included (default: the --brief-tokens value)")
    dg.add_argument("--fold-inline", action="store_true",
                    help="inline work goes into the parent's next call, not a call of its own")
    dg.add_argument("--flavor", default="cost_effective", help="cost_effective or cost_blind")
    dg.add_argument("--generator", default=None)
    dg.add_argument("--exclude", nargs="+", action="extend", default=[])
    dg.add_argument("--policy", default=None, metavar="FILE",
                    help="a tenant's Policy as a JSON object of allowed_routes, "
                    "allowed_families, region, require_zdr and name")
    dg.add_argument("--depth", type=_depth, default=None, metavar="N",
                    help="where the caller sits in a tree of hand-offs, the root agent at 0, read "
                         "against the task's max_delegation_depth (default: no depth stated)")
    dg.add_argument("--registry", default=str(DATA_DIR / "models.json"))
    dg.add_argument("--tasks", default=str(DATA_DIR / "example_tasks.json"))
    dg.add_argument("--stats", default="stats.json")
    dg.add_argument("--priors", default=str(DATA_DIR / "priors.json"))
    dg.add_argument("--json", action="store_true")

    plan = sub.add_parser("plan", help="labelled items per model before a success rate "
                                       "clears a bar")
    plan.add_argument("--success", required=True, type=_share,
                      help="the success rate you expect the model to have on the task")
    plan.add_argument("--bar", required=True, type=_share)
    plan.add_argument("--confidence", type=_open_share, default=0.95)
    plan.add_argument("--max-items", type=_count_from_1, default=10_000)

    pr = sub.add_parser("promote", help="whether a challenger route should replace a task's "
                                        "current route, on the items both were graded on")
    form = pr.add_mutually_exclusive_group(required=True)  # DESIGN 10 v1.745: a task's routes or a workflow's runs
    form.add_argument("--task")
    form.add_argument("--workflow", metavar="W",
                      help="pair two combinations of this workflow on the items both ran")
    pr.add_argument("--challenger", required=True, metavar="ROUTE",
                    help="the challenger route; with --workflow a combination, STEP=ROUTE,...")
    pr.add_argument("--margin", required=True, type=_margin, metavar="M",
                    help="the loss in success rate a cheaper challenger may have, declared first")
    # DESIGN 10 v1.1022 (row OUT4): once per file, so the files of a rotated outcomes file are read as one
    pr.add_argument("--outcomes", default=None, metavar="FILE", action="append",
                    help="an outcomes file calibrate --outcomes appends to; give --outcomes once per file "
                    "to read the files of a rotated one together")
    pr.add_argument("--workflows", default=None, metavar="FILE",
                    help="with --workflow: a workflows file, as load_workflows reads it")
    pr.add_argument("--results", default=None, metavar="RESULTS",
                    help="with --workflow: the results file whose run lines carry an item")
    pr.add_argument("--current", default=None, metavar="STEP=ROUTE,...",
                    help="with --workflow: the combination now running")
    pr.add_argument("--slice", type=_slice_name, default=None, metavar="S")
    pr.add_argument("--flavor", default=None, help="cost_effective or cost_blind")
    pr.add_argument("--dataset-sha256", default=None, metavar="HEX",
                    help="pair on the outcomes of this labeled file only")
    pr.add_argument("--alpha", type=_open_share, default=0.05, metavar="A")
    # DESIGN 10 v1.755 and v1.756: both forms read them, the task form as select reads its own
    pr.add_argument("--exclude", nargs="+", action="extend", default=None, metavar="MODEL",
                    help="a model to refuse, with --workflow a step route; give one or more")
    pr.add_argument("--policy", default=None, metavar="FILE",
                    help="a tenant's Policy as a JSON object of allowed_routes, "
                    "allowed_families, region, require_zdr and name")
    pr.add_argument("--registry", default=None)  # v1.745: None so --workflow sees it given; --task's default below
    pr.add_argument("--tasks", default=str(DATA_DIR / "example_tasks.json"))
    pr.add_argument("--stats", default="stats.json")
    pr.add_argument("--priors", default=None)
    pr.add_argument("--json", action="store_true")

    pa = sub.add_parser("pairs", help="write the pair file of a monitor log's shadow calls")
    pa.add_argument("--log", required=True, metavar="PATH", action="append",
                    help="a monitor log; give --log once per log to read them together")
    pa.add_argument("--out", required=True, metavar="FILE",
                    help="the pair file, written whole: one JSON object per pair")
    pa.add_argument("--checked", action="store_true",
                    help="every call of the log ran with an acceptance check: label by it")
    pa.add_argument("--audits", default=None, metavar="PATH",
                    help="a JSONL file of {call_id, correct} audits: label by them")
    pa.add_argument("--results", default=None, metavar="RESULTS",
                    help="also write the pairs' labeled results rows, each with its cost_usd")
    pa.add_argument("--routes", nargs=2, default=None, metavar=("ROUTED", "SHADOW"),
                    help="with --results: write the rows of this route pair's pairs alone")

    dr = sub.add_parser("drift", help="flag routes whose audited calls in a recent window fell "
                                      "below their task's bar or rose above it")
    dr.add_argument("--log", required=True, metavar="PATH", action="append",
                    help="a monitor log; give --log once per log to read them together")
    dr.add_argument("--audits", required=True, metavar="PATH",
                    help="a JSONL file of {call_id, correct} audits")
    dr.add_argument("--window", type=_window_days, default=30, metavar="Nd",
                    help="the last N UTC days, today included (default 30d)")
    dr.add_argument("--stats", default=None, metavar="PATH",
                    help="the all-time stats file (default: every audited call of the logs)")
    dr.add_argument("--tasks", default=str(DATA_DIR / "example_tasks.json"))
    dr.add_argument("--json", action="store_true")

    cl = sub.add_parser("consensus-labels", help="label the items every rerun of two or more reference "
                                                 "judges graded alike")
    cl.add_argument("--grades", required=True, metavar="FILE",
                    help="a JSONL file of {task, item, judge, rerun, grade} rows")
    cl.add_argument("--judges", required=True, metavar="A,B",
                    help="the reference judges, two or more model IDs separated by commas")
    cl.add_argument("--reruns", required=True, type=_count_from_1, metavar="N",
                    help="each reference judge graded each item N times, reruns 0 to N - 1")
    cl.add_argument("--out", required=True, metavar="FILE",
                    help="the label rows, written whole, only when every task passes")
    cl.add_argument("--min-agreement", type=_share, default=0.9, metavar="M",
                    help="the share of a task's items that must be kept (default 0.9)")
    cl.add_argument("--generator", default=None, metavar="MODEL",
                    help="refuse a reference judge of this model's family")
    cl.add_argument("--registry", default=None, metavar="PATH",
                    help="with --generator: the registry (default the packaged models.json)")

    sp = sub.add_parser("select-pair", help="choose a delegating harness's root and sub-agent models "
                                            "together, as a pair")
    sp.add_argument("task")
    sp.add_argument("--root", required=True, nargs="+", action="extend", metavar="MODEL",
                    help="a model that may plan and write the answer; give one or more")
    sp.add_argument("--leaf", required=True, nargs="+", action="extend", metavar="MODEL",
                    help="a model the sub-agents may run on; give one or more")
    sp.add_argument("--flavor", default="cost_effective", help="cost_effective or cost_blind")
    sp.add_argument("--generator", default=None)
    sp.add_argument("--exclude", nargs="+", action="extend", default=[])
    sp.add_argument("--policy", default=None, metavar="FILE",
                    help="a tenant's Policy as a JSON object of allowed_routes, "
                    "allowed_families, region, require_zdr and name")
    sp.add_argument("--registry", default=str(DATA_DIR / "models.json"))
    sp.add_argument("--tasks", default=str(DATA_DIR / "example_tasks.json"))
    sp.add_argument("--stats", default="stats.json")
    sp.add_argument("--json", action="store_true")

    sw = sub.add_parser("select-workflow", help="choose one combination of a workflow's step routes on its "
                                                "own whole runs",
                        description="Pick one combination of a workflow's step routes on its own whole runs "
                                    "against the workflow's bar (Router.select_workflow); given --policy or "
                                    "--exclude, a combination with a step route they bar is weighed but not "
                                    "admitted.")
    sw.add_argument("workflow")
    sw.add_argument("--workflows", required=True, metavar="FILE",
                    help="a workflows file, {\"workflows\": [...]}, as load_workflows reads it")
    sw.add_argument("--flavor", default="cost_effective", help="cost_effective or cost_blind")
    sw.add_argument("--max-combinations", type=_combination_cap, default=100, metavar="N",
                    help="refuse a workflow with more combinations in the stats than N (default 100)")
    sw.add_argument("--exclude", nargs="+", action="extend", default=[], metavar="MODEL",
                    help="a step route to refuse; give one or more")  # DESIGN 10 v1.740
    sw.add_argument("--policy", default=None, metavar="FILE",
                    help="a tenant's Policy as a JSON object of allowed_routes, "
                    "allowed_families, region, require_zdr and name")
    sw.add_argument("--registry", default=str(DATA_DIR / "models.json"), metavar="PATH",
                    help="the registry whose models the policy's family, region and retention rules read "
                         "(default the packaged models.json)")
    sw.add_argument("--tasks", default=str(DATA_DIR / "example_tasks.json"))
    sw.add_argument("--stats", default="stats.json")
    sw.add_argument("--json", action="store_true")

    pc = sub.add_parser("prices", help="list stale, undated and expired prices and the routes a newer price file "
                                       "changes")
    pc.add_argument("--check", action="store_true", required=True,
                    help="check the registry's price dates and, with --current, each task's route")
    pc.add_argument("--registry", default=None, metavar="PATH",
                    help="the registry routes are chosen on (default: the packaged models.json)")
    pc.add_argument("--max-age-days", type=_age_limit, default=90, metavar="N",
                    help="a price read more than N days before the day is stale (default 90)")
    pc.add_argument("--today", type=_check_day, default=None, metavar="DAY", dest="check_day",
                    help="the YYYY-MM-DD day ages are counted to (default: the clock)")
    pc.add_argument("--current", default=None, metavar="PATH",
                    help="a newer registry: list the tasks whose primary differs at its prices")
    pc.add_argument("--flavor", choices=FLAVORS, default=None,
                    help="with --current: the flavor each task is routed in (default cost_effective)")
    pc.add_argument("--tasks", default=None, metavar="PATH", help="with --current (default: the packaged tasks)")
    pc.add_argument("--stats", default=None, metavar="PATH", help="with --current (default stats.json)")
    pc.add_argument("--priors", default=None, metavar="PATH", help="with --current (default: the packaged priors)")
    return parser


def _table(headers: List[str], rows: List[List[object]]) -> str:
    cells = [[str(c) for c in row] for row in [headers] + rows]
    widths = [max(len(row[i]) for row in cells) for i in range(len(headers))]
    lines = ["  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip()
             for row in cells]
    lines.insert(1, "  ".join("-" * w for w in widths))
    return "\n".join(lines)


def _warn_expired_prices(registry: Registry, today: date, used) -> None:
    """One stderr line per model of ``used`` whose stated price end date has passed, in registry
    file order (DESIGN 10; from v1.411 only the models whose price the run can use)."""
    used = set(used)
    expired = [model for model in registry.expired_prices(today) if model.id in used]
    if not expired:
        return
    sys.stdout.flush()
    for model in expired:
        print(f"warning: list price of {model.id} was stated valid through "
              f"{model.price_valid_until}; check the vendor page and update the registry",
              file=sys.stderr)


def _eligible(candidates) -> set:
    """The models 5.2 rules 1 to 5 leave eligible: the only ones whose price a choice reads."""
    return {c.model_id for c in candidates if c.eligible}


PER_ITEM_LINE = ("list_cost and routing_cost are per item; items is how many items one call of "
                 "the route handles")


def _candidate_table(candidates, registry=None) -> str:
    """The candidate table; with an ``items`` column and the per-item line when some route of
    ``registry`` handles more than one item a call (DESIGN 10 v1.573), a ``pricing_basis``
    column when some candidate is self-hosted (v1.584), and a ``price_kind`` column when some
    candidate is priced at batch rates (v1.778)."""
    items = {} if registry is None else {
        c.model_id: registry.get(c.model_id).items_per_call
        for c in candidates if c.model_id in registry}
    per_item = any(k > 1 for k in items.values())
    hosted = any(c.pricing_basis == "self_hosted" for c in candidates)
    batch = any(c.price_kind == BATCH for c in candidates)
    rows = [[c.model_id, c.family, f"{c.successes}/{c.trials}", f"{c.quality_lb:.3f}"]
            + ([items.get(c.model_id, 1)] if per_item else [])
            + ([c.pricing_basis or "-"] if hosted else [])
            + ([c.price_kind or "-"] if batch else [])
            + [f"{c.list_cost:.6f}", f"{c.routing_cost:.6f}", c.reason] for c in candidates]
    table = _table(["model", "family", "measured", "quality_lb"]
                   + (["items"] if per_item else []) + (["pricing_basis"] if hosted else [])
                   + (["price_kind"] if batch else [])
                   + ["list_cost", "routing_cost", "reason"], rows)
    return table + "\n" + PER_ITEM_LINE if per_item else table


_POLICY_KEYS = ("allowed_routes", "allowed_families", "region", "require_zdr", "name")
_JSON_TYPES = {list: "array", str: "string", int: "number", float: "number", bool: "boolean",
               type(None): "null"}


def _load_policy(path: Optional[str]) -> Optional[Policy]:
    """``--policy FILE`` (DESIGN 10 and 13.7 v1.625, ``name`` from v1.643): None without the option,
    else the file's JSON object of `Policy` keys as a `Policy`; a ValueError naming the file otherwise."""
    if path is None:
        return None
    data = _json_value(path)
    if not isinstance(data, dict):
        got = _JSON_TYPES.get(type(data), type(data).__name__)  # review iter-477 nit 4
        raise ValueError(f"{path}: expected a JSON object of policy keys, got {got}")
    unknown = sorted(set(data) - set(_POLICY_KEYS))
    if unknown:
        raise ValueError(f"{path}: unknown policy keys {unknown}; a policy holds allowed_routes, "
                         "allowed_families, region, require_zdr and name")
    try:
        return Policy(**data)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from None


def _cmd_select(args) -> int:
    # DESIGN 10 v1.634: the window's options are checked before any file is read
    if args.window is not None and (args.log is None or args.audits is None):
        raise _BadInput("--window needs --log and --audits: the window's stats come from the logs' "
                        "audited calls")
    if args.window is None and (args.log is not None or args.audits is not None):
        raise _BadInput("--log and --audits need --window: select reads them only for a window's stats")
    if args.session_warm and args.session_route is None:  # DESIGN 10 v1.703: before any file is read
        raise _BadInput("--session-warm needs --session-route: only the route a session's last call ran on "
                        "can be warm")
    bounds = None if args.window is None else _window_bounds(args.today, args.window)
    registry = Registry.load(args.registry)
    tasks = load_tasks(args.tasks)
    if bounds is not None:   # v1.634: the window's stats, and --stats is not read
        stats = _window_stats(args, *bounds)
    else:
        stats = Stats.load(args.stats) if Path(args.stats).exists() else Stats()
    priors = Priors.load(args.priors) if Path(args.priors).exists() else None
    for model_id in [args.generator, *args.exclude]:
        if model_id is not None:
            registry.get(model_id)
    policy = _load_policy(args.policy)  # v1.625: after the IDs, before select
    router = Router(registry, tasks, stats, priors)
    for model_id, entry in router.scope_misses():  # DESIGN 4.1 v1.1128: before it routes
        print(f"warning: model {_shown(model_id)}: scope_tasks entry {_shown(entry)} matches no task or declared slice in "
              f"{args.tasks}", file=sys.stderr)
    try:
        decision = router.select(args.task, flavor=args.flavor,
                                 generator_model=args.generator,
                                 exclude_models=tuple(args.exclude),
                                 prompt_tokens=args.prompt_tokens, slice=args.slice, policy=policy,
                                 session_route=args.session_route,
                                 session_warm=args.session_warm)  # DESIGN 10 v1.703
    except NoModelClearsBar as exc:
        return _no_model(exc, registry, args.today, _eligible(exc.candidates))
    return _print_decision(args, decision, stats, registry, _eligible(decision.candidates))


def _no_model(exc: NoModelClearsBar, registry: Registry, today: date, used) -> int:
    """Exit 3 as ``select`` exits: the error line and the candidate table on stderr, then the
    price warnings for ``used`` (DESIGN 10; shared by ``select-pair`` from v1.676)."""
    print(f"error: {exc}", file=sys.stderr)
    print(_candidate_table(exc.candidates, registry), file=sys.stderr)
    _warn_expired_prices(registry, today, used)
    return EXIT_NO_MODEL


def _print_decision(args, decision, stats: Stats, registry: Registry, used) -> int:
    """Print a decision as ``select`` prints one, text or ``--json``, then the price warnings for
    ``used`` (DESIGN 10; shared by ``select-pair`` from v1.676, whose routes are pairs)."""
    key = decision.task if decision.slice is None else f"{decision.task}@{decision.slice}"
    sources = stats.label_sources(key, decision.primary)  # DESIGN 10 v1.663: the primary's key only
    if args.json:
        data = decision.to_dict()
        if sources:
            candidates = data.pop("candidates")
            data["label_sources"] = sources
            data["candidates"] = candidates
        print(json.dumps(data, indent=2))
        _warn_expired_prices(registry, args.today, used)
        return EXIT_OK
    print(f"task:      {decision.task}")
    if decision.slice is not None:
        print(f"slice:     {decision.slice}")
    print(f"flavor:    {decision.flavor}")
    print(f"primary:   {decision.primary}")
    marked = [m + " (below bar)" if m in decision.below_bar_fallbacks else m
              for m in decision.fallbacks]
    print(f"fallbacks: {', '.join(marked) or '(none)'}")
    print(f"basis:     {decision.basis}")
    print(f"below_bar: {str(decision.below_bar).lower()}")
    if decision.session_pricing is not None:  # DESIGN 10 v1.703: only `select --session-route` sets it
        print(f"session:   {args.session_route}, {decision.session_pricing}")
    if decision.failure_policy != "none":  # DESIGN 10 v1.567
        value = decision.expected_cost_per_success_usd
        shown = "n/a" if value is None else f"${value:.6f}"
        print(f"policy:    {decision.failure_policy}, expected cost per success {shown} "
              "(an estimate assuming independent retries)")
        if decision.pick_reason is not None:
            print(f"pick:      {decision.pick_reason}")
    elif decision.pick_reason is not None:  # DESIGN 10 v1.703: `stay_warm` under the policy none
        print(f"pick:      {decision.pick_reason}")
    if sources:  # DESIGN 10 v1.663: where the primary's labels came from
        named = ", ".join(f"{source} {count}" for source, count in sources.items())
        print(f"labels:    {named} of {stats.get(key, decision.primary)[1]} trials")
    print()
    print(_candidate_table(decision.candidates, registry))
    _warn_expired_prices(registry, args.today, used)
    return EXIT_OK


def _cmd_select_pair(args) -> int:
    """DESIGN 10 v1.676: ``Router.select_pair`` printed as ``select`` prints a decision, with no
    priors; the models whose expired price warns are the root and the leaf of each eligible pair."""
    registry = Registry.load(args.registry)
    tasks = load_tasks(args.tasks)
    stats = Stats.load(args.stats) if Path(args.stats).exists() else Stats()
    for model_id in [args.generator, *args.exclude]:
        if model_id is not None:
            registry.get(model_id)
    policy = _load_policy(args.policy)  # as select reads it: after the IDs, before the routing
    router = Router(registry, tasks, stats)
    pairs = [(root, leaf) for root in args.root for leaf in args.leaf]  # select_pair's order

    def used(candidates) -> set:
        return {model_id for (root, leaf), c in zip(pairs, candidates) if c.eligible
                for model_id in (root, leaf)}
    try:
        decision = router.select_pair(args.task, args.root, args.leaf, args.flavor,
                                      generator_model=args.generator,
                                      exclude_models=tuple(args.exclude), policy=policy)
    except NoModelClearsBar as exc:
        return _no_model(exc, registry, args.today, used(exc.candidates))
    return _print_decision(args, decision, stats, registry, used(decision.candidates))


WORKFLOW_DIAGNOSTIC = ("step_bound_product multiplies each step's own bound: a diagnostic of independence "
                       "that no admission or pick reads; n/a where the steps changed or a step has no "
                       "trials of its own")


def _steps_shown(routes) -> str:
    """A combination's routes as ``step=route`` in step order, joined by ``, `` (DESIGN 10 v1.721)."""
    return ", ".join(f"{step}={route}" for step, route in routes)


def _workflow_table(candidates, products=None) -> str:
    """The combinations' table of ``select-workflow``; the ``step_bound_product`` column only with
    ``products``, which the exit-3 table has none of (DESIGN 10 v1.721)."""
    rows = []
    for index, c in enumerate(candidates):
        row = [_steps_shown(c.routes), f"{c.successes}/{c.trials}", f"{c.quality_lb:.3f}",
               "n/a" if c.mean_cost_usd is None else f"{c.mean_cost_usd:.6f}"]
        if products is not None:
            row.append("n/a" if products[index] is None else f"{products[index]:.3f}")
        rows.append(row + [c.reason or "admitted"])
    headers = ["routes", "runs", "quality_lb", "mean_cost_usd"] + (
        ["step_bound_product"] if products is not None else []) + ["reason"]
    return _table(headers, rows)


def _workflow_object(candidate, product) -> dict:
    """A combination as ``--json`` prints it: its fields in order, ``routes`` as ``{step, route}``
    objects, then ``step_bound_product`` (DESIGN 10 v1.721)."""
    data = asdict(candidate)
    data["routes"] = [{"step": step, "route": route} for step, route in candidate.routes]
    data["step_bound_product"] = product
    return data


def _shown_products(decision, stats) -> list:
    """Each candidate's ``step_bound_product`` as the command shows it (DESIGN 10 v1.722): None (``n/a``,
    ``null``) for a ``steps_changed`` one and for one with a step at 0 trials on its own task key, where
    ``select_workflow`` gives 0.0 (4.8 v1.711); each step read with ``Stats.get``, never a combination."""
    return [None if product is None or any(stats.get(step, route)[1] == 0 for step, route in c.routes)
            else product for c, product in zip(decision.candidates, decision.step_bound_products)]


def _cmd_select_workflow(args) -> int:
    """DESIGN 10 v1.721: ``Router.select_workflow`` on the command line, with no priors; from v1.740 the
    registry, then the policy, are read after the stats file, and no ``--exclude`` ID is checked against it."""
    tasks = load_tasks(args.tasks)
    workflows = load_workflows(args.workflows, tasks)
    if args.workflow not in workflows:
        raise KeyError(f"unknown workflow: {_shown(args.workflow)} (not in {args.workflows})")
    stats = Stats.load(args.stats) if Path(args.stats).exists() else Stats()
    registry = Registry.load(args.registry)  # v1.740: the screen's registry, read on every run
    policy = _load_policy(args.policy)  # as select reads it, after the registry
    router = Router(registry, tasks, stats)
    try:
        decision = router.select_workflow(workflows[args.workflow], args.flavor,
                                          max_combinations=args.max_combinations, policy=policy,
                                          exclude_models=tuple(args.exclude))
    except NoModelClearsBar as exc:
        print(f"error: {exc}", file=sys.stderr)
        print(_workflow_table(exc.candidates), file=sys.stderr)
        return EXIT_NO_MODEL
    products = _shown_products(decision, stats)
    if args.json:
        candidates = [_workflow_object(c, p) for c, p in zip(decision.candidates, products)]
        chosen = candidates[decision.candidates.index(decision.chosen)]
        print(json.dumps({"workflow": decision.workflow, "flavor": decision.flavor, "chosen": chosen,
                          "candidates": candidates}, indent=2))
        return EXIT_OK
    chosen = decision.chosen
    print(f"workflow:  {decision.workflow}")
    print(f"flavor:    {decision.flavor}")
    print(f"chosen:    {_steps_shown(chosen.routes)}")
    print(f"runs:      {chosen.successes}/{chosen.trials}")
    print(f"bound:     {chosen.quality_lb:.3f}")
    print(f"cost:      ${chosen.mean_cost_usd:.6f} per run")
    print()
    print(_workflow_table(decision.candidates, products))
    print(WORKFLOW_DIAGNOSTIC)
    return EXIT_OK


def _combination_table(stats: Stats) -> str:
    """``calibrate``'s second table (DESIGN 10 v1.723): each combination of ``stats`` by workflow id and
    then routes, its runs and their lower bound at 0.95, as the task table's, and mean cost per run (4.3 v1.1170)."""
    rows = []
    for workflow_id in stats.workflow_ids():
        for routes, (s, t, cost) in stats.workflow_runs(workflow_id).items():
            rows.append([workflow_id, _steps_shown(routes), s, t, f"{wilson_lower_bound(s, t):.4f}",
                         "n/a" if t == 0 else f"{float(Fraction(cost) / t):.6f}"])
    return _table(["workflow", "routes", "successes", "trials", "lower_bound_95", "mean_cost_usd"], rows)


def _calibrate_locked(args) -> int:
    """``calibrate`` under its lock file (DESIGN 10 v1.1001, row CAL6): ``_stats_lock`` makes it before
    ``_cmd_calibrate``, whose body is v1.1000's, reads any file, and ``_drop_lock`` removes it however the body ends,
    an exception or ``KeyboardInterrupt`` included; a run that finds it exits 2 before the body. From v1.1002 (row
    CAL6a) ``_catch_sigterm`` first turns SIGTERM into ``_Stopped`` for the run, so a stopped run removes the lock
    file too and then ends by SIGTERM, the default handler put back. From v1.1003 (row CAL6b) a SIGTERM while
    ``_stats_lock`` runs and its result is stored is held by ``_TermHeld`` until ``lock`` holds it, and ``except
    _Stopped`` removes the lock file again, so a stop while ``_drop_lock`` runs leaves none either. From v1.1031 (row
    STATS2) a run that holds its lock first removes, by ``_drop_leftovers``, the files killed saves of its stats file
    left, inside the ``try`` whose ``finally`` removes the lock."""
    caught = False
    lock = None
    try:   # review iter-955 must-fix 1: a SIGTERM just after the handler is set, or while it is put back, ends here
        try:
            caught = _catch_sigterm()
            with _TermHeld(caught):   # review iter-955 should-fix 1: a SIGTERM in here waits until lock is stored
                lock = _stats_lock(args.stats, args.outcomes, args.take_stale_lock, args.stale_lock_after)
            if lock is not None:   # DESIGN 10 v1.1031 (row STATS2): once LOCK is held, before the body reads a file
                _drop_leftovers(lock[0])
            return _cmd_calibrate(args)
        finally:
            if lock is not None:
                _drop_lock(*lock)
            if caught:
                signal.signal(signal.SIGTERM, signal.SIG_DFL)
    except _Stopped:
        # SIGTERM is ignored here only when the stop cut the finally short, in or after its _drop_lock, so this
        # removal runs to its end; after a held stop or a stop in the body the finally has removed the lock and set
        # SIG_DFL back, so a SIGTERM now ends the process by its default action (DESIGN 10 v1.1005, row DOC112)
        if lock is not None:
            _drop_lock(*lock)
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        signal.raise_signal(signal.SIGTERM)
        raise


class _Stopped(BaseException):
    """What ``_on_sigterm`` raises in a ``calibrate`` run (DESIGN 10 v1.1002, row CAL6a): a ``BaseException``, so no
    ``except Exception`` catches it and the run unwinds to ``_calibrate_locked`` as for ``KeyboardInterrupt``."""


class _TermHeld:
    """Hold the SIGTERM ``_on_sigterm`` gets while ``calibrate`` makes its lock file and stores it (DESIGN 10
    v1.1003, row CAL6b): with ``on`` True, ``__enter__`` sets ``holding``, ``_on_sigterm`` then sets ``came`` and
    returns, and ``__exit__`` clears ``holding`` and, when ``came`` is set, clears it and raises ``_Stopped``; with
    ``on`` False it does nothing. ``holding`` and ``came`` are False outside it."""

    holding = False
    came = False

    def __init__(self, on: bool) -> None:
        self.on = on

    def __enter__(self) -> None:
        if self.on:
            _TermHeld.came = False
            _TermHeld.holding = True

    def __exit__(self, *exc) -> bool:
        if self.on:
            _TermHeld.holding = False
            if _TermHeld.came:
                _TermHeld.came = False
                raise _Stopped()
        return False


def _on_sigterm(signum, frame) -> None:
    """SIGTERM's handler during a ``calibrate`` run (DESIGN 10 v1.1002): ignore a second SIGTERM, so it does not cut
    the lock file's removal short, and raise ``_Stopped``; from v1.1003 (row CAL6b), inside ``_TermHeld``, note it in
    ``came`` and return instead."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    if _TermHeld.holding:
        _TermHeld.came = True
        return
    raise _Stopped()


def _catch_sigterm() -> bool:
    """Set ``_on_sigterm`` as SIGTERM's handler and return True when SIGTERM's handler is ``signal.SIG_DFL`` and this
    is the main thread; otherwise leave the handler, one the caller set or ``signal.SIG_IGN``, and return False, off
    the main thread too, where ``signal.signal`` raises ``ValueError`` (DESIGN 10 v1.1002)."""
    try:
        if signal.getsignal(signal.SIGTERM) is not signal.SIG_DFL:
            return False
        signal.signal(signal.SIGTERM, _on_sigterm)
    except (OSError, ValueError):
        return False
    return True


_LOCK_TEXT = re.compile(rb"([1-9][0-9]{0,9}) [0-9a-f]{16} ([!-~]{1,255})\n")
# v1.1007 (row CAL6e): the lock texts calibrate runs of this process hold, from just before each is written into its
# lock file until _drop_lock returns, so a lock naming this process is told from one an ended process left
_HELD: Set[bytes] = set()


def _lock_host() -> str:
    """This host's name in the lock file's text: ``socket.gethostname()`` when it is 1 to 255 characters, each from
    ``!`` to ``~``, and not ``-``, else ``-``, an ``OSError`` from the call included (DESIGN 10 v1.1002)."""
    try:
        host = socket.gethostname()
    except OSError:
        return "-"
    if isinstance(host, str) and host != "-" and re.fullmatch(r"[!-~]{1,255}", host):
        return host
    return "-"


def _lock_bytes(lock: str) -> Optional[bytes]:
    """The first 300 bytes of the lock file ``lock`` when ``os.lstat`` gives a regular file, read by ``os.open`` with
    ``O_RDONLY``, ``O_NOFOLLOW`` and ``O_NONBLOCK``; None for any other file, an ``OSError`` or a ``ValueError``
    (DESIGN 10 v1.1002; a function of its own from v1.1007, which reads LOCK twice)."""
    try:
        if not stat.S_ISREG(os.lstat(lock).st_mode):
            return None
        fd = os.open(lock, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        try:
            return os.read(fd, 300)
        finally:
            os.close(fd)
    except (OSError, ValueError):
        return None


def _gone_holder(lock: str) -> Optional[int]:
    """The process ID in the lock file ``lock`` when, on POSIX, it is a regular file whose first 300 bytes are one
    whole v1.1002 lock text naming this host, not ``-``, and ``os.kill(pid, 0)`` raises ``ProcessLookupError``; None
    in every other case, Windows included, where ``os.kill`` stops a process (DESIGN 10 v1.1002, row CAL6a). From
    v1.1007 (row CAL6e) a text naming this process's own ID gives that ID, with no ``os.kill`` call, since the
    caller did not make the file, when no run of this process holds it (not in ``_HELD``) and LOCK, read again,
    still holds it; None when a run holds it, or when LOCK is gone or holds other bytes at the second read."""
    if os.name != "posix":
        return None
    text = _lock_bytes(lock)
    if text is None:
        return None
    found = _LOCK_TEXT.fullmatch(text)
    host = _lock_host()
    if found is None or host == "-" or found.group(2) != host.encode("ascii"):
        return None
    pid = int(found.group(1))
    if pid == os.getpid():   # v1.1007 (row CAL6e): os.kill would find this very run, so ask _HELD instead
        if text in _HELD:
            return None
        # review iter-962 should-fix 2: a run of this process may have removed LOCK and taken its text out of _HELD
        # since the first read; it does so in that order, so LOCK still holding the text means no run holds it
        return pid if _lock_bytes(lock) == text else None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return pid
    except (OSError, OverflowError, ValueError):
        return None
    return None


def _stats_lock(stats: str, outcomes: Optional[str], take: bool = False,
                after: Optional[int] = None) -> Optional[Tuple[str, Tuple[int, int], bytes]]:
    """Make ``calibrate``'s lock file, STATS's name with ``.lock`` after it in STATS's folder, a symbolic link at the
    end of STATS followed by ``_link_end`` as 4.3 v1.1000's save follows it, by ``os.open`` with ``O_CREAT |
    O_EXCL``, and write this process's ID, a space, 16 hex digits, from v1.1002 a space and ``_lock_host()``, and a
    line feed into it; return its path,
    ``(st_dev, st_ino)`` and those bytes (DESIGN 10 v1.1001, row CAL6). An ``--outcomes`` FILE that names it, resolved
    or by another case of its name, raises v1.1001's outcomes line first, and a name that exists, whatever is there,
    raises v1.1001's held line; any other ``OSError`` or ``ValueError``, a missing folder, one the user may not write
    or a NUL say, and a STATS that ends in no name return None, as does a failed write or close, after which the file
    is removed, so the run goes on without a lock as v1.1000's; any other exception there removes it and is raised.
    From v1.1007 (row CAL6e) its text is in ``_HELD`` from before the first write until ``_drop_lock`` returns.
    From v1.1008 (row CAL7), with ``take``, a LOCK that ``_gone_holder`` names is taken over once by ``_take_lock``,
    with one warning line when it removed it, and ``os.open`` is called again. From v1.1009 (row CAL7b), with
    ``after``, a LOCK that v1.1008's takeover does not take and ``_lock_older`` names is taken over once by
    ``_take_lock(lock, after)``, with the age warning line when it removed it, and ``os.open`` is called again."""
    try:
        base = _link_end(stats)
    except (OSError, ValueError):
        return None
    if os.path.basename(base) in ("", ".", ".."):   # review iter-953 nit 2: `dir/`, `.` and `..` name no file
        return None
    lock = base + ".lock"
    if outcomes is not None:   # review iter-953 should-fix 2: the records would be appended to LOCK, then removed
        try:
            given, held = _resolved(outcomes), _resolved(lock)   # DESIGN 10 v1.1065 (row SAME4)
        except (OSError, RuntimeError, ValueError):
            given = held = None
        if given is not None and (given == held or (_same_file(given.parent, held.parent)
                                                    and _caseless(given.name) == _caseless(held.name))):
            raise _BadInput(f"--outcomes {outcomes} names the stats file's lock file {lock}, which calibrate removes "
                            "when it ends")
    took = False
    while True:   # v1.1008 (row CAL7): a second os.open only after a takeover, so at most two
        try:
            fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o666)
            break
        except FileExistsError:
            gone = _gone_holder(lock)   # v1.1002 (row CAL6a): a lock this host's ended process left is named so
            if gone is not None and take and not took:
                took = True
                taken = _take_lock(lock)
                if taken is not None:
                    print(f"warning: took over {lock}, left by process {taken} of this host, which is no longer "
                          "running", file=sys.stderr)
                continue
            if after is not None and not took and _lock_older(lock, after):   # v1.1009 (row CAL7b): by its age
                took = True
                if _take_lock(lock, after) is not None:
                    print(f"warning: took over {lock}, last modified more than {after} seconds ago", file=sys.stderr)
                continue
            _refuse_locked(stats, lock, gone)
        except (OSError, ValueError):
            return None
    text = b""
    try:
        try:
            made = os.fstat(fd)
            text = f"{os.getpid()} {os.urandom(8).hex()} {_lock_host()}\n".encode("ascii")
            _HELD.add(text)   # v1.1007 (row CAL6e): before LOCK holds it, so another thread never reads it stale
            data = text
            while data:
                data = data[os.write(fd, data):]
        finally:
            os.close(fd)
    except OSError:   # review iter-953 should-fix 1: a failed write or close leaves no lock behind
        _drop_lock(lock, None, text)   # v1.1007: the text too, out of _HELD
        return None
    except BaseException:   # should-fix 3: an interrupt while it is written removes it too
        _drop_lock(lock, None, text)
        raise
    return lock, (made.st_dev, made.st_ino), text


def _drop_leftovers(lock: str) -> None:
    """Remove each entry of the folder of ``lock``, the lock file a run holds, or of the working folder when its path
    names none, whose name is ``.stats-<T>-<16 hex digits>.tmp``, T ``_temp_tie`` of the stats file's name (LOCK's
    less ``.lock``), and which ``os.lstat`` gives as a regular file, by ``os.unlink`` (DESIGN 10 v1.1031, row STATS2):
    the files left by saves of that stats file that were killed before their replace. Another stats file's, one of
    v1.1000's form and any entry that is no regular file, a link or a folder say, are left; an ``OSError`` is
    ignored."""
    folder, name = os.path.split(lock[:-len(".lock")])
    form = re.compile(r"\.stats-" + _temp_tie(name) + r"-[0-9a-f]{16}\.tmp")
    try:
        names = os.listdir(folder or os.curdir)
    except OSError:
        return
    for entry in names:
        if form.fullmatch(entry):
            path = os.path.join(folder, entry)
            try:
                if stat.S_ISREG(os.lstat(path).st_mode):
                    os.unlink(path)
            except OSError:
                pass


def _refuse_locked(stats: str, lock: str, gone: Optional[int]) -> None:
    """Raise v1.1002's stale line when ``gone`` is a process ID, else v1.1001's held line (DESIGN 10 v1.1001 and
    v1.1002; a function of its own from v1.1008, row CAL7)."""
    if gone is not None:
        raise _BadInput(f"{stats} is locked by {lock}, left by process {gone} of this host, which is no longer "
                        f"running, so nothing was merged or written; remove {lock} and run again") from None
    raise _BadInput(f"{stats} is in use by another calibrate run: {lock} exists, so nothing was read or written; "
                    f"run again once that run ends, or remove {lock} if no calibrate run is in flight, since a "
                    "killed run leaves it") from None


def _take_lock(lock: str, after: Optional[int] = None) -> Optional[int]:
    """Take over the lock file ``lock`` that ``_gone_holder`` named (DESIGN 10 v1.1008, row CAL7): rename it to
    ASIDE, its name with a dot, 16 hex digits and ``.stale`` after it, and when ``_gone_holder(ASIDE)`` names the
    moved file too, remove it and return that process ID; when it does not, the file is one a run made since
    LOCK was read, so rename it back and return None, as when the first rename fails, LOCK gone say. An
    ``OSError`` from the removal or the rename back is ignored. From v1.1009 (row CAL7b), with ``after``, the check
    on ASIDE is ``_lock_older(ASIDE, after)`` in place of ``_gone_holder``, and ``after`` is returned when it names
    the moved file."""
    aside = f"{lock}.{os.urandom(8).hex()}.stale"
    try:
        os.rename(lock, aside)
    except OSError:
        return None
    if after is None:
        gone = _gone_holder(aside)
    else:
        gone = after if _lock_older(aside, after) else None
    try:
        if gone is None:
            os.rename(aside, lock)
        else:
            os.unlink(aside)
    except OSError:
        pass
    return gone


def _lock_older(path: str, after: int) -> bool:
    """True when ``os.lstat(path)`` gives a regular file whose ``st_mtime`` is more than ``after`` seconds before
    ``datetime.now(timezone.utc).timestamp()``; False for any other file, an ``OSError`` or a ``ValueError`` (DESIGN 10
    v1.1009, row CAL7b). A rename keeps the mtime, so the moved file ASIDE is checked by the same rule."""
    try:
        found = os.lstat(path)
    except (OSError, ValueError):
        return False
    return stat.S_ISREG(found.st_mode) and datetime.now(timezone.utc).timestamp() - found.st_mtime > after


def _drop_lock(lock: str, made: Optional[Tuple[int, int]], text: bytes) -> None:
    """Remove the lock file ``_stats_lock`` made while ``lock`` is still a regular file whose ``(st_dev, st_ino)``
    by ``os.lstat`` is ``made`` and which holds ``text``, so one a user removed by hand and a later run made again is
    left to that run, in the freed inode too, which ext4 gives the next file made (review iter-953 must-fix 1);
    ``made`` None removes it as it is (DESIGN 10 v1.1001). An ``OSError`` is ignored. From v1.1007 (row CAL6e)
    ``text`` is taken out of ``_HELD`` as it returns, whatever it found."""
    try:
        if made is not None:
            now = os.lstat(lock)
            if not stat.S_ISREG(now.st_mode) or (now.st_dev, now.st_ino) != made:
                return
            with open(lock, "rb") as handle:
                if handle.read(len(text) + 1) != text:
                    return
        os.unlink(lock)
    except OSError:
        pass
    finally:
        _HELD.discard(text)


def _cmd_calibrate(args) -> int:
    rows = load_records(args.results)
    run_line = next((row for row in rows if "workflow" in row), None)   # DESIGN 10 v1.723
    if args.workflows is None and run_line is not None:
        raise _BadInput(f"a run line needs --workflows FILE, the workflows its steps are checked against: "
                        f"{_shown(run_line)}")
    workflows = None if args.workflows is None else load_workflows(args.workflows)
    new = calibrate_from_results(rows, workflows=workflows)
    stats_path = Path(args.stats)
    records = None
    trim = None   # DESIGN 10 v1.1027 (row CAL10a): a stopped append's cut line, cut inside the append
    if args.outcomes is not None:  # DESIGN 10 v1.602: every check before any write
        outcomes_path = Path(args.outcomes)
        # v1.994: a hard link names the file too, which Path.resolve() does not find, and so does a name the
        # volume folds to an existing file's, in another case or Unicode normal form (v1.1101, row CAL3d); v1.995:
        # so may another case of a stats file's name not yet written, which os.path.samefile cannot stat; v1.1061:
        # asked as 3.14 asks it, so a path Path.exists cannot ask goes as there, on every Python version (row SAME3)
        if _resolved(outcomes_path) in (_resolved(args.results), _resolved(stats_path)) or _same_file(
                outcomes_path, Path(args.results), stats_path) or _folded_stats(outcomes_path, stats_path):
            raise _BadInput(f"--outcomes {args.outcomes} names the results or the stats file")
        if args.workflows is not None and (_resolved(outcomes_path) == _resolved(args.workflows)
                                           or _same_file(outcomes_path, Path(args.workflows))):
            raise _BadInput(f"--outcomes {args.outcomes} names the workflows file")   # v1.723
        if run_line is not None:   # v1.723: before item_outcomes, which refuses it too
            raise _BadInput(f"--outcomes keeps one outcome per item, and a run line is a whole run: {_shown(run_line)}")
        if _gzip_compressed(outcomes_path):   # v1.968: plain lines appended would leave it unreadable
            raise _BadInput(f"--outcomes {args.outcomes} is a gzip-compressed file (its first two bytes are 0x1f "
                            "0x8b), and calibrate appends plain lines, which would leave it unreadable: decompress "
                            "it or name another file")
        refusal = _append_refusal(outcomes_path)
        if refusal is not None:   # v1.996: asked before any write, the append among them (v1.1015)
            raise _BadInput(f"--outcomes {args.outcomes} cannot be appended to: {refusal}")
        cut = _cut_last_line(outcomes_path)
        if cut is not None:   # v1.1017: records after it would leave it inside FILE, where promote stops
            number, offset, count = cut
            held = _merged_already(Path(args.results), stats_path, rows)   # v1.1024: then v1.990 refuses it again
            line = None if held is not None else _stopped_append(outcomes_path, offset, count, Path(args.results),
                                                                 rows)
            if line is None:   # v1.1027: else the line starts one of this run's records, cut inside the append
                then = ", and run again" if held is None else (   # v1.1025: FILE named, as given
                    f"; the same command is then refused, since {args.results} is merged into {args.stats} already "
                    f"(results sha256 {held}), so no run of it writes the records of {args.results} that --outcomes "
                    f"{args.outcomes} lacks")
                raise _BadInput(f"--outcomes {args.outcomes} ends in a cut line: line {number}, {count} bytes with no "
                                "line end, is no JSON, as an append stopped inside a record leaves it, and records "
                                "appended after it would leave it inside the file, where promote stops: cut the file "
                                f"to its first {offset} bytes, its whole lines{then}")
            trim = (number, offset, line)
        digest = hashlib.sha256(Path(args.results).read_bytes()).hexdigest()
        records = item_outcomes(rows, dataset_sha256=digest)
    # DESIGN 10 v1.1061 (row SAME3): os.path's, so a stats file 3.10 to 3.13's Path.exists cannot ask, a name too long
    # or under a folder the user may not search, is met at its save, as on 3.14
    existing = Stats.load(stats_path) if os.path.exists(stats_path) else Stats()
    if records is None:  # DESIGN 10 v1.990: v1.602's hash, with or without --outcomes
        digest = hashlib.sha256(Path(args.results).read_bytes()).hexdigest()
    if digest in existing.results_sha256():
        raise _BadInput(f"{args.results} is merged into {args.stats} already (results sha256 {digest}), so "
                        "calibrating it again would count its trials twice")
    prefix = _merged_prefix(Path(args.results), digest, existing.results_sha256())
    if prefix is not None:   # DESIGN 10 v1.999: a merged file and the lines after it, which alone are merged
        size, lines, count, held = prefix
        try:
            new = calibrate_from_results(rows[count:], workflows=workflows)
        except ValueError as exc:
            raise _BadInput(f"{args.results} from line {lines + 1}, after lines 1 to {lines} merged already "
                            f"(results sha256 {held}): {exc}") from None
    keys = _new_item_keys(rows if prefix is None else rows[prefix[2]:], existing, args)   # DESIGN 10 v1.1006
    merged = existing.merge(new)
    merged.record_results(digest)
    merged.record_items(keys)
    appended = {"made": [], "opened": [], "at_open": [], "wrote": [], "closed": [],   # DESIGN 10 v1.1016, not held
                "trim": trim, "trimmed": []}   # v1.1027: the cut line and, once cut, the cut's record
    try:
        if records is not None:   # DESIGN 10 v1.1015: FILE first, so a run ended before the save is merged again
            try:
                _append_outcomes(outcomes_path, records, appended)
            except BaseException:   # v1.1016: a stop inside the append too, which comes before the save starts
                _cut_outcomes(outcomes_path, appended)
                raise
        try:
            merged.save(stats_path)
        except Exception:   # v1.1015: .save raises only before its replace (4.3 v1.1000): the stats file as it was
            if records is not None:
                _cut_outcomes(outcomes_path, appended)
            raise
    finally:
        _close_outcomes(appended)
    if trim is not None:   # DESIGN 10 v1.1027 (row CAL10a): once FILE and the stats file are written
        sys.stdout.flush()
        print(f"warning: --outcomes {args.outcomes} ended in a cut line: line {trim[0]}, {len(trim[2])} bytes with no "
              f"line end, the first {len(trim[2])} bytes of a record this run appends, as an append of {args.results} "
              f"stopped inside a record leaves them, so the run cut the file to its first {trim[1]} bytes, its whole "
              "lines, and appended its records after them", file=sys.stderr)
    table = [[task, model_id, s, t, f"{wilson_lower_bound(s, t):.4f}"]
             for (task, model_id), (s, t) in merged.items()]
    print(_table(["task", "model", "successes", "trials", "lower_bound_95"], table))
    if merged.workflow_ids():   # DESIGN 10 v1.723: only with a combination, so v1.722's bytes without one
        print()
        print(_combination_table(merged))
    print(f"\nwrote {stats_path}")
    if prefix is not None:
        print(f"merged {args.results} from line {lines + 1}: lines 1 to {lines}, its first {size} bytes, are merged "
              f"already (results sha256 {held})")
    if records is not None:
        print(f"appended {len(records)} outcomes to {outcomes_path}, dataset_sha256 {digest}")
    return EXIT_OK


def _merged_already(results: Path, stats_path: Path, rows) -> Optional[str]:
    """The sha256 of the results file at ``results`` when the stats file at ``stats_path`` exists and records it as
    merged, else None (DESIGN 10 v1.1024, row CAL10b): v1.990's check, asked early for v1.1017's cut-line refusal
    alone, so its words can say that the same command is then refused. From v1.1025 (row CAL10c) a recorded digest
    is given only when ``rows``, RESULTS's rows, pass v1.602's row check (``item_outcomes``), which the run after
    the cut asks before v1.990's. Any ``Exception`` of reading either file or of that check gives None, which keeps
    v1.1017's words, and the run after the cut meets that error where the run reads the file or asks the check; a
    ``KeyboardInterrupt`` or ``_Stopped`` is raised."""
    try:
        if not stats_path.exists():
            return None
        digest = hashlib.sha256(results.read_bytes()).hexdigest()
        if digest not in Stats.load(stats_path).results_sha256():
            return None
        item_outcomes(rows, dataset_sha256=digest)   # v1.1025: v1.602's row check, before v1.990's on that run
        return digest
    except Exception:   # the refusal stands either way; only its last words change
        return None


def _stopped_append(path: Path, offset: int, count: int, results: Path, rows) -> Optional[bytes]:
    """FILE's cut last line, the ``count`` bytes from ``offset`` that v1.1017's check found, when they are the first
    bytes of ``json.dumps`` of one of the records this run appends, as UTF-8 (``item_outcomes`` of ``rows`` with
    the sha256 of the results file at ``results``), as a run ended inside its append of the same RESULTS leaves
    them, else None (DESIGN 10 v1.1027, row CAL10a). The bytes are read once more and compared byte for byte, a byte
    order mark included; a FILE whose size is no longer ``offset + count`` gives None, and so does any ``Exception``
    of the reads or of ``item_outcomes``, which keeps v1.1017's refusal; a ``KeyboardInterrupt`` or ``_Stopped`` is
    raised."""
    try:
        with path.open("rb") as handle:
            handle.seek(offset)
            line = handle.read(count + 1)
        if len(line) != count:
            return None
        digest = hashlib.sha256(results.read_bytes()).hexdigest()
        lines = [json.dumps(record).encode("utf-8") for record in item_outcomes(rows, dataset_sha256=digest)]
        return line if any(whole.startswith(line) for whole in lines) else None
    except Exception:   # no proof: the refusal stands
        return None


def _new_item_keys(rows, existing: Stats, args) -> List[str]:
    """The 4.3 v1.1006 key of each row of ``rows``, the rows ``calibrate`` merges, that has one, each once in
    the rows' order; when ``existing`` records any of them, raise DESIGN 10 v1.1006's line naming how many of
    the rows it records and the first of them, so nothing is written (row CAL8)."""
    keyed = [(key, row) for row in rows for key in (_item_key(row),) if key is not None]
    recorded = set(existing.results_items())
    again = [row for key, row in keyed if key in recorded]
    if again:
        first = again[0]
        raise _BadInput(f"{args.results} holds rows merged into {args.stats} already ({len(again)} of them; the "
                        f"first task {_shown(first['task'])}, model {_shown(first['model'])}, item {_shown(first['item'])}, rerun "
                        f"{first.get('rerun', 0)}), so calibrating it would count them twice; to add new rows, "
                        "calibrate a file of them alone, and to change a merged row, calibrate every results file "
                        "into a new stats file")
    return list(dict.fromkeys(key for key, _ in keyed))


def _merged_prefix(path: Path, digest: str, held) -> Optional[Tuple[int, int, int, str]]:
    """The longest prefix of the results file at ``path`` that ends on a line feed, is shorter than the file and
    hashes to a digest in ``held``, as ``(bytes, lines, rows, digest)``, or None (DESIGN 10 v1.999, row CAL5).

    None when ``held`` is empty, the file is gzip-compressed (its first two bytes are ``_GZIP_START``), its bytes
    no longer hash to ``digest`` (the file changed since it was hashed) or no such prefix is found. The lines are
    those the reader counts, ``\\r\\n``, ``\\r`` and ``\\n`` each ending one, and the rows those
    ``_numbered_lines`` reads from the prefix's bytes, so ``rows[count:]`` of ``load_records`` are the rows after
    it."""
    held = set(held)
    if not held:
        return None
    data = path.read_bytes()
    if data[:2] == _GZIP_START or hashlib.sha256(data).hexdigest() != digest:
        return None
    running, found, start = hashlib.sha256(), None, 0
    end = data.find(b"\n")
    while 0 <= end < len(data) - 1:   # a line feed that ends a prefix shorter than the file
        running.update(data[start:end + 1])
        start = end + 1
        value = running.hexdigest()   # hexdigest leaves the running hash as it was
        if value in held:
            found = (start, value)
        end = data.find(b"\n", start)
    if found is None:
        return None
    size, value = found
    head = data[:size]
    lines = head.count(b"\n") + head.count(b"\r") - head.count(b"\r\n")
    with io.TextIOWrapper(io.BytesIO(head), encoding="utf-8", errors="surrogateescape") as handle:
        count = sum(1 for _ in _numbered_lines(path, handle, False, None))
    return size, lines, count, value


def _gzip_compressed(path: Path) -> bool:
    """True when ``path`` is a file whose first two bytes, read in binary, are those of a gzip file, the reader's
    ``_GZIP_START`` (DESIGN 10 v1.968, 8.2 v1.966); a path that is no file, or a file of fewer bytes, is False, and so
    from v1.997 is a path ``Path.is_file`` cannot ask, under a folder the user may not search, which
    ``_append_refusal`` names (row CAL4a), and from v1.1061 any path it cannot ask, a name too long say, as 3.14's
    ``Path.is_file`` reads it (row SAME3)."""
    try:
        if not path.is_file():
            return False
    except OSError:
        return False
    with path.open("rb") as handle:
        return handle.read(2) == _GZIP_START


def _resolved(path) -> Path:
    """``path`` made absolute with every symbolic link on it followed, ``Path(os.path.realpath(path))``, which is
    what 3.13's and 3.14's ``Path.resolve()`` is, on every Python version, for every path but a chain of links too
    deep for 3.10 to 3.12's ``os.path.realpath`` (DESIGN 10 v1.1065, row SAME4). 3.10 to 3.12's ``Path.resolve()``
    gives the same path for every path with no loop on it, and raises ``RuntimeError`` for a symbolic link loop,
    which ``main`` does not catch; this returns the loop's own path, so the open after it raises the system's
    ``OSError`` (ELOOP) and the run gets its one line, as on 3.13 and 3.14. From v1.1066 (row SAME4a) a
    ``RecursionError`` of 3.10 to 3.12's ``os.path.realpath``, which calls itself once for each link nested in a
    link's target, is read as the path made absolute with no link followed, ``Path(os.path.abspath(path))``: called
    from a normal stack, such a path is past every system's bound on the links an open follows, so the open after
    it raises ELOOP there too. ``RecursionError`` counts the caller's frames too, so from a stack already near the
    limit a short chain the system opens can come back unresolved; each comparison of these paths that refuses an
    output naming an input stands beside ``_same_file``, which asks the system by device and inode and so still
    finds two names of one existing file (v1.1068, row SAME4c)."""
    try:
        return Path(os.path.realpath(path))
    except RecursionError:
        return Path(os.path.abspath(path))


def _append_refusal(path: Path) -> Optional[str]:
    """Why ``_append_outcomes`` could not append to ``path``, or None: the first of DESIGN 10 v1.996's reasons that
    holds for the path once resolved, so a symbolic link's target, a dangling link's included (row CAL4). Its folder
    missing, its folder no folder, a folder itself, an existing file ``os.access`` says may not be written, or a
    missing file whose folder ``os.access`` says may not be written and searched; asked before the stats file is
    saved, so ``calibrate --outcomes`` refuses such a FILE with nothing written. From v1.997 (row CAL4a) a path
    ``os.stat`` may not read, under a folder the user may not search, comes first, and an existing path that is no
    regular file, a named pipe or a device node say, comes before ``os.access``, so the answer is one on every
    Python from 3.10; the search and folder questions are asked of the path as given too, whose ``..`` the open
    walks through the folder before it while ``Path.resolve()`` drops that folder."""
    target = _resolved(path)
    folder = target.parent
    for probe in (path, target):
        try:
            os.stat(probe)
        except PermissionError:
            return "a folder on its path may not be searched"
        except OSError:
            pass   # missing, or under a file: the reasons below
    for parent in (path.parent, folder):   # v1.997: as given, so missing/../FILE is refused, then v1.996's
        if not os.path.exists(parent):   # v1.1061: os.path's, false for any OSError on every version (row SAME3)
            return "its folder does not exist"
        if not os.path.isdir(parent):
            return "its folder is not a folder"
    if os.path.isdir(target):
        return "it is a folder"
    if os.path.exists(target):
        if not stat.S_ISREG(target.stat().st_mode):
            return "it is not a regular file"
        return None if os.access(target, os.W_OK) else "it is not writable"
    return None if os.access(folder, os.W_OK | os.X_OK) else "its folder is not writable"


def _same_file(path: Path, *others: Path) -> bool:
    """True when ``path`` and one of ``others`` are one file by ``os.path.samefile``, the same device and inode
    with symbolic links followed, so a second hard link to a file is found, and so is a name a volume folding
    case or Unicode normal form reads as an existing file's (from v1.1101, row CAL3d), neither of which comparing
    ``Path.resolve()`` values finds (DESIGN 10 v1.994, row CAL3); an ``OSError`` from it, a missing path say, is
    read as not one file, leaving that pair to the resolved comparison and, for a FILE and a stats file neither
    of which exists, to ``_folded_name`` (v1.995), as from v1.1055 (row SAME2) for a ``pairs`` RESULTS and FILE."""
    for other in others:
        try:
            if os.path.samefile(path, other):
                return True
        except OSError:
            continue
    return False


def _folded_name(path: Path, other: Path) -> bool:
    """True when neither ``path`` nor ``other`` exists, their folders once resolved are one folder by
    ``_same_file`` and their names once resolved are one by ``_caseless``, so a volume that folds case or Unicode
    normal form would make them one file once either is written, which ``_same_file`` cannot ask of paths that do
    not exist (DESIGN 10 v1.995, row CAL3b). A pair of which one exists is left to ``_same_file``, and from v1.997
    (row CAL4a) a ``path`` that ``Path.exists`` cannot ask, under a folder the user may not search, is False, left to
    ``_append_refusal``; ``other``'s ``PermissionError`` is raised as at v1.996. From v1.1055 (row SAME2)
    ``_cmd_pairs`` asks it of RESULTS and FILE through ``_folded_outputs``, which reads any ``OSError`` as False. From
    v1.1061 (row SAME3) ``_cmd_calibrate`` asks ``_folded_stats`` instead, this function as 3.14 runs it."""
    try:
        if path.exists():
            return False
    except PermissionError:
        return False
    if other.exists():
        return False
    a, b = _resolved(path), _resolved(other)
    return _same_file(a.parent, b.parent) and _caseless(a.name) == _caseless(b.name)


def _folded_outputs(results: Path, out: Path) -> bool:
    """``_folded_name(results, out)`` for ``pairs`` (DESIGN 10 v1.1055, row SAME2), an ``OSError`` from it read as
    False: a path 3.10 to 3.13's ``Path.exists`` cannot ask, under a folder the user may not search or with a name
    too long, leaves the run to read the logs and meet that path at ``_write_whole``, as at v1.1054 (review
    iter-1029 must-fix 1)."""
    try:
        return _folded_name(results, out)
    except OSError:
        return False


def _folded_stats(outcomes: Path, stats: Path) -> bool:
    """``_folded_name(outcomes, stats)`` as 3.14 runs it, on every Python version (DESIGN 10 v1.1061, row SAME3):
    neither path exists by ``os.path.exists``, which reads every ``OSError`` as missing, a name too long or a path
    under a folder the user may not search, as 3.14's ``Path.exists`` does, and their resolved folders and names are
    one by ``_same_file`` and ``_caseless``; so two names too long that are one caseless name are one file, as on
    3.14, where 3.10 to 3.13's ``Path.exists`` raised (review iter-1036 must-fix 1)."""
    if os.path.exists(outcomes) or os.path.exists(stats):
        return False
    a, b = _resolved(outcomes), _resolved(stats)
    return _same_file(a.parent, b.parent) and _caseless(a.name) == _caseless(b.name)


def _caseless(name: str) -> str:
    """``name`` by Unicode canonical caseless matching, ``NFD(casefold(NFD(name)))`` (DESIGN 10 v1.995)."""
    return unicodedata.normalize("NFD", unicodedata.normalize("NFD", name).casefold())


def _cut_last_line(path: Path) -> Optional[Tuple[int, int, int]]:
    """FILE's last line when it has no line end and is no JSON, as a run ended inside its append leaves it, as
    ``(its line number, the bytes before it, its bytes)``, else None (DESIGN 10 v1.1017, row CAL10). A FILE that is
    missing, empty or ends in ``\\n`` or ``\\r`` is read no further than that byte; otherwise it is read in 1 MiB reads
    to count its line ends, ``\\n``, ``\\r\\n`` or ``\\r`` as ``load_records`` reads them in text mode, a ``\\r\\n``
    split between two reads counted once, and find the last one (review iter-975 must-fix 1). The line is blank, or
    JSON, by ``load_records``' reading: decoded as UTF-8 with ``surrogateescape``, and a byte order mark at the start
    of line 1 read past; a ``RecursionError`` of ``json.loads``, a line nested past its depth, is no JSON too
    (review iter-975 must-fix 2), and from v1.1060 the line is parsed by ``_line_value``, so a line more than 1,000
    deep is no JSON too (DESIGN 8.2 v1.1060, row JSON5). From v1.1061 (DESIGN 10, row SAME3) a path ``os.path.exists``
    reads as missing, a name too long say, is None on every Python version."""
    if not os.path.exists(path):
        return None
    with path.open("rb") as handle:
        if handle.seek(0, 2) == 0:
            return None
        handle.seek(-1, 2)
        if handle.read(1) in (b"\n", b"\r"):
            return None
        handle.seek(0)
        lines = offset = done = 0
        split = False   # the last read ended in \r, so a \n first in this one ends no line of its own
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            lines += chunk.count(b"\n") + chunk.count(b"\r") - chunk.count(b"\r\n") - (split and chunk[:1] == b"\n")
            at = max(chunk.rfind(b"\n"), chunk.rfind(b"\r"))
            if at >= 0:
                offset = done + at + 1
            split = chunk[-1:] == b"\r"
            done += len(chunk)
        handle.seek(offset)
        line = handle.read()
    text = line.decode("utf-8", "surrogateescape")
    if offset == 0 and text.startswith("\ufeff"):
        text = text[1:]
    if not text.strip():
        return None
    try:
        _line_value(text)
    except ValueError:
        return lines + 1, offset, len(line)
    return None


_APPEND = os.O_WRONLY | os.O_APPEND | getattr(os, "O_BINARY", 0)   # DESIGN 10 v1.1016


def _held_fd(appended) -> Optional[int]:
    """The descriptor ``_append_outcomes`` opened, or None (DESIGN 10 v1.1016)."""
    opened = appended["made"] or appended["opened"]
    return opened[0] if opened and not appended["closed"] else None


def _close_outcomes(appended) -> None:
    """Close the descriptor ``_append_outcomes`` opened, once (DESIGN 10 v1.1016). From v1.1019 (row CAL9d) an
    ``OSError`` of the close is not raised: it comes after v1.1018's sync or in a cut back, whose own error is."""
    fd = _held_fd(appended)
    if fd is not None:
        appended["closed"].append(fd)
        try:
            os.close(fd)
        except OSError:
            pass


def _cut_outcomes(path: Path, appended) -> None:
    """Put FILE back as it was before ``_append_outcomes`` only while no other process has added a byte to the
    descriptor's file since the open: ``os.ftruncate`` to its size at the open, or, when the run made FILE, which
    ``O_EXCL`` made empty, the descriptor closed and ``os.path.realpath(path)`` removed while it is the descriptor's
    file; else FILE is left as it is. An ``OSError`` here is not raised, so the caller's error is (DESIGN 10
    v1.1016, row CAL9b; review iter-974 should-fix 1: a made FILE's size at the open is 0, kept or not)."""
    fd = _held_fd(appended)
    if fd is None or not (appended["made"] or appended["at_open"]):
        return
    size = 0 if appended["made"] else appended["at_open"][0].st_size
    trim = appended.get("trim") if appended.get("trimmed") else None
    if trim is not None:   # DESIGN 10 v1.1027 (row CAL10a): once the cut line is cut, from its first K bytes
        size = trim[1]
    try:
        now = os.fstat(fd)
        if now.st_size != size + sum(appended["wrote"]):
            return   # another process's bytes, before or after the run's: FILE is left as it is
        if not appended["made"]:
            os.ftruncate(fd, size)
            if trim is not None:   # v1.1027: the cut line written back, so FILE is as it was before the run
                view = memoryview(trim[2])
                while view:
                    view = view[os.write(fd, view):]
            return
        target = os.path.realpath(path)
        named = os.stat(target)
        if (named.st_dev, named.st_ino) != (now.st_dev, now.st_ino):
            return   # FILE names another file now
        _close_outcomes(appended)   # before the removal, which Windows refuses for an open file
        os.remove(target)
    except OSError:
        pass


def _append_outcomes(path: Path, records, appended) -> None:
    """Append one ``json.dumps`` per record, a newline first after a last line without one; from v1.1016 (DESIGN 10,
    row CAL9b) as bytes by ``os.write`` on a descriptor of its own, ``O_EXCL`` first so whether the run made FILE
    comes from the open, each line end ``os.linesep`` as v1.1015's text layer wrote it. ``appended`` keeps the
    descriptor, its ``os.fstat`` at the open and each count ``os.write`` returns, each inside the one C call that
    makes it (``list.extend`` over ``map``, as 4.3 v1.1004's save keeps its descriptor), for ``_cut_outcomes``.
    From v1.1018 (row CAL9c) the descriptor is ``os.fsync``ed after the last write, so an error or a stop there
    is the append's and cuts FILE back; FILE's folder is not synced. From v1.1019 (row CAL9d) the two opens are
    tried once more when another process removes FILE between them, and a descriptor the run made gets no line
    end before the records. From v1.1021 (row OUT3) an ``OSError`` of the calls on the descriptor, which names no
    file, is raised again naming ``path``, its ``errno`` and ``strerror`` kept, so ``main``'s line ends ``: 'FILE'``."""
    lead = ""
    trim = appended.get("trim")   # DESIGN 10 v1.1027 (row CAL10a): cut to its first K bytes, which end in a line end
    if trim is None and os.path.exists(path) and path.stat().st_size:   # v1.1061: a name too long is missing
        with path.open("rb") as handle:
            handle.seek(-1, 2)
            if handle.read(1) != b"\n":
                lead = "\n"
    lines = "".join(json.dumps(record) + "\n" for record in records)
    for second in (False, True):   # v1.1019: once more for a FILE removed between the two opens
        try:
            appended["made"].extend(map(os.open, (path,), (_APPEND | os.O_CREAT | os.O_EXCL,), (0o666,)))
        except FileExistsError:
            try:
                appended["opened"].extend(map(os.open, (path,), (_APPEND,)))
            except FileNotFoundError:   # a dangling link, which O_EXCL does not follow: the run makes its target
                if not os.path.islink(path):
                    if second:
                        raise
                    continue   # another process removed FILE after the O_EXCL open found it
                target = os.path.realpath(path)
                appended["made"].extend(map(os.open, (target,), (_APPEND | os.O_CREAT | os.O_EXCL,), (0o666,)))
        break
    fd = _held_fd(appended)
    try:   # v1.1021 (row OUT3): these calls raise with no file name, so their error is raised again naming FILE
        appended["at_open"].extend(map(os.fstat, (fd,)))
        if trim is not None:   # v1.1027: cut on this descriptor only while FILE is the K + B bytes the check read
            number, offset, line = trim
            if appended["made"] or appended["at_open"][0].st_size != offset + len(line):
                raise _BadInput(f"--outcomes {path} changed after the run read its cut line, line {number} of "
                                f"{len(line)} bytes after its first {offset} bytes, so the run cut nothing and wrote "
                                "nothing: run again")
            appended["trimmed"].extend(map(os.ftruncate, (fd,), (offset,)))
        data = (("" if appended["made"] else lead) + lines).replace("\n", os.linesep).encode("utf-8")
        view = memoryview(data)
        while view:
            appended["wrote"].extend(map(os.write, (fd,), (view,)))
            view = view[appended["wrote"][-1]:]
        os.fsync(fd)   # v1.1018: FILE's records on the disk before the save writes the stats file's new file
    except OSError as exc:   # as 4.3 v1.1000's save names the stats file
        if exc.errno is None:
            raise
        raise OSError(exc.errno, exc.strerror, os.fspath(path)) from exc


# DESIGN 10 v1.926: the five keys `report(..., sides=True)` adds (8.3 v1.923), in its order
_SIDE_COLUMNS = ["pair_attempts", "root_input_tokens", "root_output_tokens", "leaf_input_tokens",
                 "leaf_output_tokens"]


# DESIGN 10 v1.939: the start of 8.3 v1.934's refusal of a record, which names the record's place in the records given
_RECORD_PLACE = re.compile(r"record (\d+) \(call_id ")


def _read_logs(paths):
    """The logs' records as ``load_logs`` reads them, and each record's ``<path>:<line number>`` in the same order
    (DESIGN 10 v1.939, row REC3); from v1.952 (DESIGN 8.2, row LOG2) each cut last line it leaves out is named on
    stderr as one ``warning:`` line, once the logs are read and before any output."""
    cut: List[str] = []
    placed = _placed_logs(paths, cut)
    if cut:
        sys.stdout.flush()
        for message in cut:
            print(f"warning: {message}", file=sys.stderr)
    return [rec for _, rec in placed], [where for where, _ in placed]


def _at_line(exc: ValueError, wheres) -> ValueError:
    """A ``ValueError`` of ``report`` or ``opportunities`` that refuses a record by its place (8.3 v1.934), with
    that record's log file and line put before its message; any other is returned as it is (DESIGN 10 v1.939, row
    REC3). From v1.988 (row REC14a) ``drift``, ``select --window`` and ``pairs`` put it on a refusal by
    ``audited_results`` or ``shadow_pairs`` too (DESIGN 8.3 v1.988)."""
    match = _RECORD_PLACE.match(str(exc))
    if match is None or int(match.group(1)) >= len(wheres):
        return exc
    return ValueError(f"{wheres[int(match.group(1))]}: {exc}")


def _cmd_report(args) -> int:
    if args.delegation:   # DESIGN 10 v1.689: the checks before any path is read
        for flag, given in (("--opportunities", args.opportunities), ("--by", args.by is not None),
                            ("--audits", args.audits is not None), ("--cache", args.cache),
                            ("--shadow", args.shadow),
                            ("--target-cost-per-call", args.target_cost_per_call is not None),
                            ("--stats", args.stats is not None), ("--registry", args.registry is not None),
                            ("--anomalies", args.anomalies),   # v1.693
                            ("--current-prices", args.current_prices is not None),   # v1.729
                            ("--sides", args.sides)):   # v1.926: the last
            if given:
                raise _BadInput(f"--delegation reads mode records alone, so it takes no {flag}")
        return _report_delegation(args)
    if args.opportunities:   # DESIGN 10 v1.645: the checks before any path is read
        for flag, given in (("--by", args.by is not None), ("--cache", args.cache), ("--shadow", args.shadow),
                            ("--anomalies", args.anomalies),   # v1.693: after --shadow
                            ("--current-prices", args.current_prices is not None),   # v1.729
                            ("--sides", args.sides)):   # v1.926: the last
            if given:
                raise _BadInput(f"--opportunities groups by task alone, so it takes no {flag}")
        for flag, given in (("--registry", args.registry), ("--tasks", args.tasks)):   # v1.646
            if given is not None and args.stats is None:
                raise _BadInput(f"{flag} needs --stats: the route columns read the registry, tasks and "
                                "stats together")
        opportunities([], target_cost_per_call=args.target_cost_per_call)   # checks the target first
        return _report_opportunities(args)
    for flag, given in (("--target-cost-per-call", args.target_cost_per_call), ("--stats", args.stats),
                        ("--registry", args.registry)):
        if given is not None:
            raise _BadInput(f"{flag} needs --opportunities: only the savings report reads it")
    if args.tasks is not None:   # v1.689: --delegation reads it too
        raise _BadInput("--tasks needs --opportunities or --delegation: only the savings and delegation "
                        "reports read it")
    if args.anomalies and args.by not in (None, "model", "task"):   # DESIGN 10 v1.693: before any path is read
        raise _BadInput("--anomalies counts records that hold only a task and a model, so it takes no "
                        f"--by {args.by}")
    args.by = "model" if args.by is None else args.by
    # DESIGN 10 v1.729: the registry is read before any log
    current = None if args.current_prices is None else Registry.load(args.current_prices)
    audits = None if args.audits is None else load_audits(args.audits)
    records, wheres = _read_logs(args.log)   # DESIGN 10 v1.939: each record's file and line
    try:
        rows = report(records, by=args.by, audits=audits, cache=args.cache,
                      shadow=args.shadow, anomalies=args.anomalies, registry=current,
                      sides=args.sides)   # DESIGN 10 v1.926
    except ValueError as exc:
        raise _at_line(exc, wheres) from None
    if args.json:
        print(json.dumps(rows, indent=2))
        return EXIT_OK

    def fmt(value):
        return "-" if value is None else f"{value:.1f}"

    def na(value, places):
        return "n/a" if value is None else f"{value:.{places}f}"
    # DESIGN 10 v1.569: four columns after p95_ms only with --audits
    audited = audits is not None
    # DESIGN 10 v1.203: the below_bar_calls column only when some row counts one
    under = any(r["below_bar_calls"] > 0 for r in rows)
    table = [[r["group"], r["calls"], r["attempts"], r["errors"], r["invalid"],
              r["fallback_calls"], f"{r['fallback_rate']:.3f}"]
             + ([r["below_bar_calls"]] if under else [])
             + [f"{r['cost_usd']:.6f}", f"{r['routing_cost_usd']:.6f}",
                fmt(r["p50_latency_ms"]), fmt(r["p95_latency_ms"])]
             + ([r["audited_calls"], r["correct_calls"], na(r["cost_per_success_usd"], 6),
                 na(r["successes_per_100k_tokens"], 3)] if audited else [])
             # DESIGN 10 v1.590: three columns after those only with --cache
             + ([r["cached_input_tokens"], r["cache_counted_input_tokens"],
                 na(r["cache_hit_rate"], 3)] if args.cache else [])
             # DESIGN 10 v1.611: three columns after those only with --shadow
             + ([r["shadow_calls"], r["shadow_failed_calls"], f"{r['shadow_cost_usd']:.6f}"]
                if args.shadow else [])
             # DESIGN 10 v1.693: one column after those only with --anomalies
             + ([r["cache_miss_anomalies"]] if args.anomalies else [])
             # DESIGN 10 v1.926: five columns after those only with --sides, and three after them with
             # --current-prices too
             + ([r[k] for k in _SIDE_COLUMNS] if args.sides else [])
             + ([na(r["root_cost_usd"], 6), na(r["leaf_cost_usd"], 6), r["unpriced_pair_attempts"]]
                if args.sides and current is not None else [])
             # DESIGN 10 v1.729: three columns after those only with --current-prices
             + ([na(r["cost_at_current_prices_usd"], 6), r["unpriced_attempts"],
                 ",".join(r["unpriced_models"]) or "-"] if current is not None else []) for r in rows]
    print(_table([args.by, "calls", "attempts", "errors", "invalid", "fallback_calls",
                  "fallback_rate"] + (["below_bar_calls"] if under else [])
                 + ["cost_usd", "routing_cost_usd", "p50_ms", "p95_ms"]
                 + (["audited_calls", "correct_calls", "cost_per_success_usd",
                     "successes_per_100k_tokens"] if audited else [])
                 + (["cached_input_tokens", "cache_counted_input_tokens", "cache_hit_rate"]
                    if args.cache else [])
                 + (["shadow_calls", "shadow_failed_calls", "shadow_cost_usd"]
                    if args.shadow else [])
                 + (["cache_miss_anomalies"] if args.anomalies else [])
                 + (_SIDE_COLUMNS if args.sides else [])
                 + (["root_cost_usd", "leaf_cost_usd", "unpriced_pair_attempts"]
                    if args.sides and current is not None else [])
                 + (["cost_at_current_prices_usd", "unpriced_attempts", "unpriced_models"]
                    if current is not None else []), table))
    # DESIGN 10 v1.815: the calls the rate limiter ended, per task, on a line of their own after the table
    ended = sorted((r["group"], r["rate_limited_calls"]) for r in report(records, by="task", rate_limited=True)
                   if r["rate_limited_calls"] > 0)
    if ended:
        print("rate_limited_calls by task: " + ", ".join(f"{task} {n}" for task, n in ended))
    # DESIGN 10 v1.894: the calls a whole-call deadline cut, per task, on a line of their own after v1.815's
    cut = sorted((r["group"], r["deadline_cut_calls"]) for r in report(records, by="task", deadline_cut=True)
                 if r["deadline_cut_calls"] > 0)
    if cut:
        print("deadline_cut_calls by task: " + ", ".join(f"{task} {n}" for task, n in cut))
    return EXIT_OK



_FOLLOW_KEYS = ["task", "parent", "records", "delegate_advised", "delegate_followed", "delegate_follow_share",
                "inline_advised", "inline_followed", "inline_follow_share", "delegate_size_correlation"]


def _report_delegation(args) -> int:
    """DESIGN 10 v1.689: ``delegation_follow``'s rows (8.3 v1.688), one per task and parent of the logs' mode
    records, as a table or ``--json``; ``--tasks`` is read before any log, and no registry or stats is."""
    tasks = None if args.tasks is None else load_tasks(args.tasks)
    rows = delegation_follow(_read_logs(args.log)[0], tasks=tasks)
    if args.json:
        print(json.dumps(rows, indent=2))
        return EXIT_OK
    flagged = ["min_delegation_follow", "below_follow"] if any("below_follow" in r for r in rows) else []
    keys = _FOLLOW_KEYS + flagged

    def cell(row, key):
        if key not in row:   # a task with no minimum, or not in the tasks file
            return "-"
        value = row[key]
        if value is None:
            return "n/a"
        if key == "below_follow":
            return "true" if value else "false"
        if key == "min_delegation_follow":
            return repr(value)
        if key in ("delegate_follow_share", "inline_follow_share", "delegate_size_correlation"):
            return f"{value:.3f}"
        return value
    print(_table(keys, [[cell(r, key) for key in keys] for r in rows]))
    return EXIT_OK


# DESIGN 10 v1.1037 (row OPP3): the line after a savings table with a row, so the output says what the
# saving leaves out; the JSON form carries no such line
_SAVING_NOTE = ("saving_per_day_usd is before build cost: nothing is set against what training, hosting or "
                "building a route at the target costs")


def _report_opportunities(args) -> int:
    """DESIGN 10 v1.645: ``opportunities``' rows, one per task, as a table or ``--json``; from
    v1.646 with ``--stats`` the route columns, read through a ``Router``, and its price warnings; from
    v1.1037 with a target, after a table with a row, an empty line and the savings note."""
    router = None
    if args.stats is not None:   # v1.646: registry, tasks, stats, in that order, before the logs
        registry = Registry.load(DATA_DIR / "models.json" if args.registry is None else args.registry)
        tasks = load_tasks(DATA_DIR / "example_tasks.json" if args.tasks is None else args.tasks)
        router = Router(registry, tasks, Stats.load(args.stats))   # a missing file raises
    audits = None if args.audits is None else load_audits(args.audits)
    target = args.target_cost_per_call
    records, wheres = _read_logs(args.log)   # DESIGN 10 v1.939: each record's file and line
    try:
        rows = opportunities(records, audits=audits, target_cost_per_call=target, router=router)
    except ValueError as exc:
        raise _at_line(exc, wheres) from None
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        places = {"calls_per_day": 3, "spend_share": 3}
        keys = list(rows[0]) if rows else (
            ["task", "calls", "days", "calls_per_day", "cost_usd", "spend_share", "cost_per_call_usd",
             "cost_per_day_usd"] + (["cost_per_success_usd"] if audits is not None else [])
            + (["route", "route_list_cost_usd"] if router is not None else [])
            + (["target_cost_per_call_usd", "saving_per_day_usd"] if target is not None else [])
            + (["items_to_admit"] if router is not None and target is not None else []))

        def cell(key, value):
            if key in ("task", "calls", "days", "route", "items_to_admit"):
                return "n/a" if value is None else value
            return "n/a" if value is None else f"{value:.{places.get(key, 6)}f}"
        print(_table(keys, [[cell(key, r[key]) for key in keys] for r in rows]))
        if target is not None and rows:   # v1.1037: a table with no row gives no saving to read
            print()
            print(_SAVING_NOTE)
    if router is not None:   # v1.646: as select warns, on the models its rules leave eligible
        # select runs again here on purpose: the rows keep no candidates (review iter-501 nit 3)
        used = set()
        for name in sorted({r["task"] for r in rows}):
            try:
                used |= _eligible(router.select(name, "cost_effective").candidates)
            except NoModelClearsBar as exc:
                used |= _eligible(exc.candidates)
        _warn_expired_prices(router.registry, args.today, used)
    return EXIT_OK


def _cmd_demo(args) -> int:
    # DESIGN 10 v1.599: the file is read before the demo writes anything
    budgets = None if args.budgets is None else load_budgets(args.budgets)
    try:  # without the option, v1.598's call
        summary = run_demo(args.out) if budgets is None else run_demo(args.out, budgets=budgets)
    except BudgetExceeded as exc:  # the message names the budget, on one line
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_BUDGET
    print("model-routing demo (fictional demo/ models, simulated outages)")
    for flavor, s in summary.items():
        print()
        print(f"{flavor}:")
        print(f"  primary:        {s['primary']}")
        print(f"  fallbacks:      {', '.join(s['fallbacks']) or '(none)'}")
        print(f"  calls:          {s['calls']}")
        print(f"  fallback calls: {s['fallback_calls']}")
        print(f"  list-price USD: {s['cost_usd']:.4f}")
    ce, cb = summary["cost_effective"]["cost_usd"], summary["cost_blind"]["cost_usd"]
    if cb > 0:
        print(f"\ncost_effective spent {ce / cb:.0%} of what cost_blind spent")
    hand_offs = [s["delegation"] for s in summary.values()]
    print(f"\ninline or sub-agent, a {hand_offs[0]['parent']} parent at "
          f"{hand_offs[0]['context_tokens']:,} context tokens:")
    for flavor, d in zip(summary, hand_offs):
        where = (f"delegate to {d['model']}" if d["mode"] == "delegate"
                 else f"inline on {d['model']}")
        delegate = "-" if d["delegate_cost_usd"] is None else f"{d['delegate_cost_usd']:.6f}"
        print(f"  {flavor + ':':<15} {where} ({d['reason']}), "
              f"inline {d['inline_cost_usd']:.6f} vs delegate {delegate} USD")
    print(f"  hand-off calls: {sum(d['hand_off_calls'] for d in hand_offs)}, "
          f"list-price USD {sum(d['hand_off_cost_usd'] for d in hand_offs):.4f}")
    if budgets is not None:  # DESIGN 10 v1.599: each budget's spend per window, from the log
        rows = budget_report(load_records(Path(args.out) / "calls.jsonl"), budgets)
        print()
        print("budgets:")
        print(_table(["budget", "window", "mode", "limit_usd", "spent_usd", "budget_used_pct",
                      "warn_records", "refused_records"],
                     [[r["budget"], "total" if r["window"] is None else r["window"], r["mode"],
                       f"{r['limit_usd']:.6f}", f"{r['spent_usd']:.6f}",
                       f"{r['budget_used_pct']:.1f}", r["warn_records"], r["refused_records"]]
                      for r in rows]))
    print(f"log: {Path(args.out) / 'calls.jsonl'}")
    return EXIT_OK


def _cmd_evaluate(args) -> int:
    from .evaluate import _read_rows, evaluate, outcomes_from_rows
    for given, missing in (("root", "leaf"), ("leaf", "root")):  # 12.4 v1.679, before any file
        if getattr(args, given) is not None and getattr(args, missing) is None:
            args.parser.error(f"--{given} needs --{missing}: the pair table reads each root with each leaf")
    registry = Registry.load(args.registry)
    matrix_rows = _read_rows(args.outcomes)
    outcomes = outcomes_from_rows(matrix_rows, registry, slice_by=args.slice_by)
    # DESIGN 10 and 12.4 v1.411: a valid row without cost_usd was priced from the registry
    token_priced = {row["model"] for row in matrix_rows if "cost_usd" not in row}
    result = evaluate(outcomes, bars=args.bar or [0.8],
                      seeds=range(args.seeds), flavors=args.flavor or FLAVORS,
                      calibration_fraction=args.calibration_fraction,
                      min_samples=args.min_samples, confidence=args.confidence,
                      cost_per_correct=args.cost_per_correct,
                      pairs=None if args.root is None else (args.root, args.leaf),
                      panel_oracle_k=args.panel_oracle_k)
    result.pop("cells")
    if args.json:
        print(json.dumps(result, indent=2))
        _warn_expired_prices(registry, args.today, token_priced)
        return EXIT_OK

    def fmt(value):
        return "-" if value is None else f"{value:.3f}"
    # v1.538: an escalation_share column only when the outcomes hold a cascade row
    escalation = ["escalation_share"] if "escalation_share" in result["summary"][0] else []
    # v1.570: a cost_per_correct_usd column last, to 6 decimals, only with --cost-per-correct
    per_correct = ["cost_per_correct_usd"] if args.cost_per_correct else []

    def fmt6(value):
        return "-" if value is None else f"{value:.6f}"
    blocks = []
    for bar in result["config"]["bars"]:
        for flavor in result["config"]["flavors"]:
            rows = [[r["strategy"], fmt(r["success"]), f"{r['cost_usd']:.4f}",
                     fmt(r["below_bar_rate"]), fmt(r["cleared_rate"]),
                     fmt(r["bar_violation_rate"])] + [fmt(r[k]) for k in escalation]
                    + [fmt6(r[k]) for k in per_correct]
                    for r in result["summary"] if r["bar"] == bar and r["flavor"] == flavor]
            blocks.append(f"bar {bar}, {flavor}\n" + _table(
                ["strategy", "success", "cost_usd", "below_bar_rate", "cleared_rate",
                 "bar_violation_rate"] + escalation + per_correct, rows))
            if "slice_summary" in result:
                # v1.514: the (bar, flavor)'s slice_summary rows, slice_miss_rate last
                rows = [[r["strategy"], fmt(r["success"]), f"{r['cost_usd']:.4f}",
                         fmt(r["below_bar_rate"]), fmt(r["cleared_rate"]),
                         fmt(r["bar_violation_rate"]), fmt(r["slice_miss_rate"])]
                        for r in result["slice_summary"]
                        if r["bar"] == bar and r["flavor"] == flavor]
                blocks.append(f"bar {bar}, {flavor}, slices\n" + _table(
                    ["strategy", "success", "cost_usd", "below_bar_rate", "cleared_rate",
                     "bar_violation_rate", "slice_miss_rate"], rows))
            for row in result.get("panel_oracle", ()):
                if row["bar"] == bar and row["flavor"] == flavor:
                    blocks.append(_panel_block(row, fmt, fmt6))
    for row in result.get("pair_sensitivity", ()):
        # v1.679: per task, each side's spreads in the order given, its mean row last
        rows = ([["root", leaf, fmt(row["root_spread"][leaf])] for leaf in row["leaves"]]
                + [["root", "mean", fmt(row["mean_root_spread"])]]
                + [["leaf", root, fmt(row["leaf_spread"][root])] for root in row["roots"]]
                + [["leaf", "mean", fmt(row["mean_leaf_spread"])]])
        blocks.append(f"pairs, {row['task']}\n" + _table(["varies", "held", "spread"], rows))
    print("\n\n".join(blocks))
    _warn_expired_prices(registry, args.today, token_priced)
    return EXIT_OK


def _panel_block(row, fmt, fmt6) -> str:
    """v1.912 (12.4): a ``panel_oracle`` row's block: its heading, a table of the four strategies'
    success and cost per item, then its cells, members, ``real_panel`` and ``race``."""
    rows = [[s, fmt(row["success"][s]), fmt6(row["cost_per_item_usd"][s])]
            for s in ("panel_oracle", "routed", "oracle", "best_on_calibration")]
    members = ", ".join(f"{m} {n}" for m, n in row["members"].items()) or "none"
    return "\n".join([f"bar {row['bar']}, {row['flavor']}, panel oracle k={row['k']}",
                      _table(["strategy", "success", "cost_per_item_usd"], rows),
                      f"cells: {row['cells']}, pooled over their held-out items, not the table above's "
                      "means over seeds",
                      f"members: {members}",
                      f"real_panel: {row['real_panel']}, race: {row['race']}"])


def _cmd_delegate(args) -> int:
    registry = Registry.load(args.registry)
    tasks = load_tasks(args.tasks)
    stats = Stats.load(args.stats) if Path(args.stats).exists() else Stats()
    priors = Priors.load(args.priors) if Path(args.priors).exists() else None
    for model_id in [args.parent, args.generator, *args.exclude]:
        if model_id is not None:
            registry.get(model_id)
    parent = registry.get(args.parent).id
    policy = _load_policy(args.policy)  # v1.625: after the IDs, before decide_delegation
    router = Router(registry, tasks, stats, priors)
    try:
        decision = router.decide_delegation(
            args.task, args.parent, args.flavor, context_tokens=args.context_tokens,
            brief_tokens=args.brief_tokens, result_tokens=args.result_tokens,
            carry_turns=args.carry_turns, work_calls=args.work_calls,
            inline_separate_call=not args.fold_inline,
            cached_read_ratio=args.cached_read_ratio,
            output_reread_share=args.output_reread_share,
            brief_output_tokens=args.brief_output_tokens,
            generator_model=args.generator, exclude_models=tuple(args.exclude), policy=policy,
            depth=args.depth)  # DESIGN 13.7 v1.762
    except NoModelClearsBar as exc:
        print(f"error: {exc}", file=sys.stderr)
        print(_candidate_table(exc.candidates), file=sys.stderr)
        _warn_expired_prices(registry, args.today, {parent} | _eligible(exc.candidates))
        return EXIT_NO_MODEL
    # DESIGN 10 v1.411: the parent prices the inline path; with no route no delegate was priced
    route = decision.route
    used = {parent} | (_eligible(route.candidates) if route is not None else set())
    if args.json:
        print(json.dumps(decision.to_dict(), indent=2))
        _warn_expired_prices(registry, args.today, used)
        return EXIT_OK

    def fmt(value, digits):
        return "-" if value is None else f"{value:.{digits}f}"
    print(f"mode:                {decision.mode}")
    print(f"model:               {decision.model}")
    print(f"reason:              {decision.reason}")
    print(f"below_bar:           {str(decision.below_bar).lower()}")
    print(f"inline_cost_usd:     {fmt(decision.inline_cost_usd, 6)}")
    print(f"delegate_cost_usd:   {fmt(decision.delegate_cost_usd, 6)}")
    print(f"parent_quality_lb:   {fmt(decision.parent_quality_lb, 3)}")
    print(f"delegate_quality_lb: {fmt(decision.delegate_quality_lb, 3)}")
    if decision.depth is not None:  # DESIGN 13.7 v1.762: a ninth line only for a stated depth
        print(f"depth:               {decision.depth}")
    # DESIGN 13.7 v1.763: the measured cache counts that priced each path, each only when the decision holds it
    if decision.inline_cache_counts is not None:
        print("inline_cache_counts: %d %d" % decision.inline_cache_counts)
    if decision.delegate_cache_counts is not None:
        print("delegate_cache_counts: %d %d" % decision.delegate_cache_counts)
    _warn_expired_prices(registry, args.today, used)
    return EXIT_OK


def _cmd_plan(args) -> int:
    n = items_needed(args.success, args.bar, args.confidence, args.max_items)
    print(f"success:     {args.success}")
    print(f"bar:         {args.bar}")
    print(f"confidence:  {args.confidence}")
    if n is None:
        print(f"items:       none up to --max-items {args.max_items}")
        return EXIT_NO_MODEL
    k = _planned_successes(args.success, n)
    print(f"items:       {n}")
    print(f"successes:   {k}")
    print(f"lower_bound: {wilson_lower_bound(k, n, args.confidence):.6f}")
    return EXIT_OK


_PROMOTE_TASK_ONLY = ("outcomes", "slice", "flavor", "dataset_sha256", "priors")  # v1.749: --registry is shared
_PROMOTE_WORKFLOW_ONLY = ("workflows", "results", "current")  # v1.756: --exclude and --policy are both forms'


def _flag(dest: str) -> str:
    return "--" + dest.replace("_", "-")


def _combination_text(option: str, text: str) -> tuple:
    """``promote --workflow``'s ``--current`` or ``--challenger`` (DESIGN 10 v1.745): ``STEP=ROUTE`` pairs
    joined by ``,``, each pair split at its first ``=``."""
    pairs = []
    for part in text.split(","):
        step, equals, route = part.partition("=")
        if not equals or not step or not route:
            raise _BadInput(f"{option} must be STEP=ROUTE pairs joined by commas, got {_shown(text)}")
        pairs.append((step, route))
    return tuple(pairs)


def _promote_workflow(args) -> int:
    """DESIGN 10 v1.745: a challenger combination against the current one on the items both ran; advisory,
    it writes no file; every check in the spec's order. From v1.749 the registry is read after RESULTS and
    4.8 v1.747's rule on the workflow's ``checks`` refuses the challenger before its admission; from v1.755 the
    policy is read after the registry and 4.8 v1.739's screen refuses the challenger before that rule. From v1.760
    the screen and the rule run on the current after the pairing, and their first reason is printed as
    ``current_refused`` right after ``current``, refusing nothing. From v1.1197 the ``--exclude`` IDs are read by
    ``_exclusions``, so an empty one or one with white space at either end is refused, naming it, as
    ``select-workflow`` refuses it. From v1.1198 a ``--current`` or ``--challenger`` route with white space at either
    end is refused, naming the option, the step and the route, once both options are read and before any file is."""
    for dest in _PROMOTE_TASK_ONLY:
        if getattr(args, dest) is not None:
            raise _BadInput(f"--workflow pairs whole runs, so it takes no {_flag(dest)}")
    if args.workflows is None or args.results is None or args.current is None:
        raise _BadInput("--workflow needs --workflows FILE, --results RESULTS and --current STEP=ROUTE,...")
    paired_promotion({}, {}, margin=args.margin, alpha=args.alpha)  # checks M and A first
    current = _combination_text("--current", args.current)
    challenger = _combination_text("--challenger", args.challenger)
    for option, pairs in (("--current", current), ("--challenger", challenger)):  # DESIGN 10 v1.1198
        for step, route in pairs:
            if route != route.strip():  # as 4.8 v1.1196 tests a step route, before any file is read
                raise _BadInput(f"{option} route {_shown(route)} of step {_shown(step)} has white space at either end")
    tasks = load_tasks(args.tasks)
    workflows = load_workflows(args.workflows, tasks)
    if args.workflow not in workflows:
        raise KeyError(f"unknown workflow: {_shown(args.workflow)} (not in {args.workflows})")
    workflow = workflows[args.workflow]
    current = _combination("current", workflow, current)  # pair_workflow_outcomes' checks, in its words
    challenger = _combination("challenger", workflow, challenger)
    if current == challenger:
        raise ValueError(f"current and challenger must differ, both are {_shown(list(current))}")
    stats = Stats.load(args.stats) if Path(args.stats).exists() else Stats()
    rows = load_records(args.results)
    registry = Registry.load(str(DATA_DIR / "models.json") if args.registry is None else args.registry)  # v1.749
    policy = _load_policy(args.policy)  # v1.755: select's reader, after the registry, as select-workflow reads it
    router = Router(registry, tasks, stats)
    excluded = set(_exclusions(tuple(args.exclude or ())))  # DESIGN 10 v1.1197: select-workflow's check, after its router
    # v1.755: the screen, given a policy or an exclusion, then v1.749's rule, both whatever the challenger's runs;
    # {} as select-workflow passes (4.8 v1.739 and v1.747)
    screened = router._screen_rule(challenger, policy, excluded, {}) \
        if policy is not None or excluded else None
    refused = None if screened is not None else router._check_rule(workflow, dict(challenger), {})
    candidate = next((c for c in workflow_candidates(workflow, stats) if c.routes == challenger), None)
    if screened is not None or refused is not None or candidate is None or not candidate.admitted:
        if screened is not None:
            reason = screened
        elif refused is not None:
            reason = refused[2]
        else:
            reason = "insufficient_samples" if candidate is None else candidate.reason  # 0 runs < min_samples
        print(f"error: challenger {_steps_shown(challenger)} is not admitted on workflow {workflow.id}: "
              f"{reason}", file=sys.stderr)
        return EXIT_NO_MODEL
    mine, theirs = pair_workflow_outcomes(rows, workflow=workflow, current=current, challenger=challenger)
    runs = calibrate_from_results([row for row in rows if row.get("workflow") == workflow.id],
                                  workflows={workflow.id: workflow}).workflow_runs(workflow.id)
    current_cost, challenger_cost = (runs[c][2] / runs[c][1] for c in (current, challenger))
    check = paired_promotion(mine, theirs, margin=args.margin, cheaper=challenger_cost < current_cost,
                             alpha=args.alpha, min_pairs=workflow.min_samples)
    # v1.760: the same screen and rule on the current, after the pairing; a line, never a refusal
    current_refused = router._screen_rule(current, policy, excluded, {}) \
        if policy is not None or excluded else None
    if current_refused is None:
        ruled = router._check_rule(workflow, dict(current), {})
        current_refused = None if ruled is None else ruled[2]
    data = {"workflow": workflow.id,
            "current": [{"step": step, "route": route} for step, route in current],
            **({} if current_refused is None else {"current_refused": current_refused}),
            "challenger": [{"step": step, "route": route} for step, route in challenger],
            "current_mean_cost": current_cost, "challenger_mean_cost": challenger_cost, **asdict(check)}
    if args.json:
        print(json.dumps(data, indent=2))
        return EXIT_OK
    six = {"current_mean_cost", "challenger_mean_cost", "current_rate", "challenger_rate", "difference",
           "p_value", "lower_bound"}
    for key, value in data.items():
        if key in ("current", "challenger"):
            shown = _steps_shown((entry["step"], entry["route"]) for entry in value)
        elif value is None:
            shown = "n/a"
        elif key in six:
            shown = f"{value:.6f}"
        elif isinstance(value, bool):
            shown = str(value).lower()
        else:
            shown = str(value)
        print(f"{key + ':':<22}{shown}")
    return EXIT_OK


def _cmd_promote(args) -> int:
    """DESIGN 10 v1.603: advisory, it writes no file; every check in the spec's order. From v1.745 the
    ``--workflow`` form is ``_promote_workflow``'s, and the task form refuses its options first. From v1.756
    ``--exclude`` and ``--policy`` are read as ``select`` reads them and passed to the ``select`` that gives
    the current route, so a challenger they bar is refused with ``select``'s reason. From v1.1022 ``--outcomes`` is
    given once per file, each read by ``load_records`` in the order given, and their records are the one stream
    ``pair_outcomes`` reads; to v1.1029, with more than one, each file's records were checked first, so a bad one
    named its file. From v1.1030 the records of every FILE, one or more, are checked first, each with its line in
    FILE as ``_numbered_objects`` gives it, so a bad one is named ``FILE:N: outcome record ...``."""
    if args.workflow is not None:
        return _promote_workflow(args)
    for dest in _PROMOTE_WORKFLOW_ONLY:
        if getattr(args, dest) is not None:
            raise _BadInput(f"--task pairs a task's routes, so it takes no {_flag(dest)}")
    if args.outcomes is None:
        raise _BadInput("--task needs --outcomes FILE")
    if args.flavor is None:
        args.flavor = "cost_effective"  # v1.603's defaults
    if args.registry is None:
        args.registry = str(DATA_DIR / "models.json")
    if args.priors is None:
        args.priors = str(DATA_DIR / "priors.json")
    paired_promotion({}, {}, margin=args.margin, alpha=args.alpha)  # checks M and A first
    registry = Registry.load(args.registry)
    tasks = load_tasks(args.tasks)
    stats = Stats.load(args.stats) if Path(args.stats).exists() else Stats()
    priors = Priors.load(args.priors) if Path(args.priors).exists() else None
    if args.task not in tasks:
        raise _BadInput(f"unknown task: {_shown(args.task)}")
    registry.get(args.challenger)
    excluded = tuple(args.exclude or ())
    for model_id in excluded:  # v1.756: as select checks its IDs, after ROUTE
        registry.get(model_id)
    policy = _load_policy(args.policy)  # v1.756: select's reader, after the IDs and before FILE
    # v1.1022: each FILE, in the order given; v1.1030: by load_records' reader, each record with its line in FILE
    parts = [(path, list(_numbered_objects(path))) for path in args.outcomes]
    where = f"task {args.task}" + ("" if args.slice is None else f" slice {args.slice}")
    try:
        decision = Router(registry, tasks, stats, priors).select(
            args.task, flavor=args.flavor, exclude_models=excluded, slice=args.slice, policy=policy)
        candidates = decision.candidates
    except NoModelClearsBar as exc:
        decision, candidates = None, exc.candidates
    challenger = next(c for c in candidates if c.model_id == args.challenger)
    if decision is None or not challenger.passes:
        print(f"error: challenger {args.challenger} is not admitted on {where}: "
              f"{challenger.reason}", file=sys.stderr)
        return EXIT_NO_MODEL
    current = next(c for c in candidates if c.model_id == decision.primary)
    for path, part in parts:   # v1.1030: pair_outcomes' record checks, file by file, one FILE or more
        for number, record in part:
            _check_record(number, record, where=f"{path}:{number}: outcome record")
    records = [record for _, part in parts for _, record in part]
    mine, theirs, digest = pair_outcomes(records, task=args.task, current=current.model_id,
                                         challenger=challenger.model_id, slice=args.slice,
                                         dataset_sha256=args.dataset_sha256)
    task = tasks[args.task]
    min_pairs = task.slices.get(args.slice, {}).get("min_samples", task.min_samples) \
        if args.slice is not None else task.min_samples
    check = paired_promotion(mine, theirs, margin=args.margin,
                             cheaper=challenger.list_cost < current.list_cost, alpha=args.alpha,
                             min_pairs=min_pairs)
    data = {"task": args.task, "slice": args.slice, "flavor": args.flavor,
            "current": current.model_id, "challenger": challenger.model_id,
            "dataset_sha256": digest, "current_list_cost": current.list_cost,
            "challenger_list_cost": challenger.list_cost, **asdict(check)}
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        six = {"current_list_cost", "challenger_list_cost", "current_rate", "challenger_rate",
               "difference", "p_value", "lower_bound"}
        for key, value in data.items():
            if key == "slice" and value is None:
                continue
            if value is None:
                shown = "n/a"
            elif key in six:
                shown = f"{value:.6f}"
            elif isinstance(value, bool):
                shown = str(value).lower()
            else:
                shown = str(value)
            print(f"{key + ':':<22}{shown}")
    _warn_expired_prices(registry, args.today, _eligible(candidates))
    return EXIT_OK


def _cmd_pairs(args) -> int:
    """DESIGN 10 v1.612 and v1.615: every check before FILE or RESULTS is written, then each
    written whole."""
    if args.checked and args.audits is not None:
        raise _BadInput("pass --checked or --audits, not both: their labels could disagree")
    routes = None if args.routes is None else tuple(args.routes)
    if routes is not None:
        if args.results is None:
            raise _BadInput("--routes needs --results: it picks the route pair of the rows "
                            "--results writes")
        if not all(routes) or routes[0] == routes[1]:
            raise _BadInput(f"--routes needs two different non-empty routes, got {_shown(routes[0])} "
                            f"{_shown(routes[1])}")
    out = Path(args.out)
    inputs = [Path(log) for log in args.log] + ([] if args.audits is None else [Path(args.audits)])
    # v1.998: a hard link names an input too, which Path.resolve() does not find (row SAME1)
    if _resolved(out) in [_resolved(path) for path in inputs] or _same_file(out, *inputs):
        raise _BadInput(f"--out {args.out} names the log or the audits file")
    results = None if args.results is None else Path(args.results)
    # v1.1055: last, a RESULTS a folding volume would make FILE, neither written yet (row SAME2)
    if results is not None and (_resolved(results) in [_resolved(path) for path in inputs + [out]]
                                or _same_file(results, *inputs, out) or _folded_outputs(results, out)):
        raise _BadInput(f"--results {args.results} names the log, the audits file or --out")
    records, wheres = _read_logs(args.log)  # DESIGN 10 v1.620: --log once per log; 8.2 v1.952 its warning
    audits = None if args.audits is None else load_audits(args.audits)
    try:   # DESIGN 8.3 v1.988: 10 v1.939's file and line of a refused record
        pairs = shadow_pairs(records, checked=args.checked, audits=audits)
    except ValueError as exc:
        raise _at_line(exc, wheres) from None
    files = [(out, "".join(json.dumps(pair) + "\n" for pair in pairs))]
    if results is not None:
        rows = pair_results(pairs, records=records, routes=routes)
        files.append((results, "".join(json.dumps(row) + "\n" for row in rows)))
    _write_whole(files)
    labelled = [pair for pair in pairs
                if pair["routed_correct"] is not None and pair["shadow_correct"] is not None]
    print(f"wrote {len(pairs)} pairs to {out}: {len(labelled)} with both sides labelled")
    if results is None:
        return EXIT_OK
    if routes is None:
        print(f"wrote {len(rows)} results rows to {results}")
        return EXIT_OK
    print(f"wrote {len(rows)} results rows to {results}: routed {routes[0]}, shadow {routes[1]}")
    others = Counter((pair["routed_route"], pair["shadow_route"]) for pair in labelled
                     if (pair["routed_route"], pair["shadow_route"]) != routes)
    print(f"labelled pairs of other route pairs left out: {sum(others.values())}")
    for (routed, shadow), count in sorted(others.items()):
        print(f"  routed {routed}, shadow {shadow}: {count}")
    return EXIT_OK


def _write_whole(files) -> None:
    """Open each ``(path, text)``'s path without changing it, a missing file created empty, then
    replace each whole with its text (DESIGN 10 v1.615): a path that cannot be opened leaves
    every file as it was, removing a file this call created, a dangling symlink's target and
    never the link (review iter-466 should-fix 3). Only a regular file is truncated, so a device
    such as ``/dev/null`` serves as v1.612's ``open("w")`` let it (should-fix 4)."""
    handles, created = [], []
    try:
        for path, _ in files:
            target = None if path.exists() else _resolved(path)
            handles.append(path.open("a", encoding="utf-8", newline=""))
            if target is not None:
                created.append(target)
    except OSError:
        for handle in handles:
            handle.close()
        for target in created:
            target.unlink()
        raise
    try:
        for handle, (_, text) in zip(handles, files):
            if stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                handle.truncate(0)
            handle.write(text)
    finally:  # review iter-466 nit 1: every handle closed, a write error too
        for handle in handles:
            handle.close()


def _cmd_drift(args) -> int:
    """DESIGN 10 v1.634: ``drift_check``'s rows for the window; advisory, it writes no file."""
    since, until = _window_bounds(args.today, args.window)
    tasks = load_tasks(args.tasks)
    all_time = None if args.stats is None else Stats.load(args.stats)
    (records, wheres), audits = _read_logs(args.log), load_audits(args.audits)
    try:   # DESIGN 8.3 v1.988: 10 v1.939's file and line of a refused record
        window = calibrate_from_results(audited_results(records, audits, since=since, until=until))
        if all_time is None:
            all_time = calibrate_from_results(audited_results(records, audits))
    except ValueError as exc:
        raise _at_line(exc, wheres) from None
    rows = drift_check(all_time, window, tasks)
    if args.json:
        print(json.dumps({"since": since, "until": until, "stats": args.stats, "rows": rows}, indent=2))
        return EXIT_OK
    print(f"{'since:':<10}{since}")
    print(f"{'until:':<10}{until}")
    print(f"{'all_time:':<10}{args.stats if args.stats is not None else 'every audited call of the logs'}")
    print()
    timed = any("max_p95_ms" in r for r in rows)   # DESIGN 10 v1.638: the columns only then
    dash = lambda value: "-" if value is None else value  # noqa: E731
    print(_table(["task", "route", "all_time", "all_time_lb", "window", "window_lb", "bar", "min_samples",
                  "flag"] + (["all_time_p95_ms", "window_p95_ms", "max_p95_ms", "latency_flag"] if timed else []),
                 [[r["task"], r["route"], f"{r['all_time_successes']}/{r['all_time_trials']}",
                   f"{r['all_time_lb']:.3f}", f"{r['window_successes']}/{r['window_trials']}",
                   f"{r['window_lb']:.3f}", r["bar"], r["min_samples"], r["flag"] or "-"]
                  + ([dash(r.get(key)) for key in ("all_time_p95_ms", "window_p95_ms", "max_p95_ms", "latency_flag")]
                     if timed else []) for r in rows]))
    return EXIT_OK


def _cmd_consensus_labels(args) -> int:
    """DESIGN 10 v1.661: every check before FILE is written, and FILE written whole only when
    every task's share of items kept reaches ``--min-agreement``; otherwise exit 3."""
    if args.registry is not None and args.generator is None:
        raise _BadInput("--registry needs --generator: the registry is read only to check the "
                        "reference judges' family")
    registry_path = None
    if args.generator is not None:
        registry_path = Path(args.registry) if args.registry is not None else DATA_DIR / "models.json"
    out = Path(args.out)
    inputs = [Path(args.grades)] + ([] if registry_path is None else [registry_path])
    if _resolved(out) in [_resolved(path) for path in inputs] or _same_file(out, *inputs):  # v1.998, v1.1065
        raise _BadInput(f"--out {args.out} names the grades file or the registry")
    grades = load_records(args.grades)
    registry = None if registry_path is None else Registry.load(registry_path)
    result = consensus_labels(grades, args.judges.split(","), reruns=args.reruns,
                              min_agreement=args.min_agreement, registry=registry,
                              generator_model=args.generator)
    table = _table(["task", "items", "kept", "agreement", "passes"],
                   [[entry["task"], entry["items"], entry["kept"], f"{entry['agreement']:.4f}",
                     "yes" if entry["passes"] else "no"] for entry in result["tasks"]])
    minimum = result["min_agreement"]
    if not result["passes"]:
        print(table)
        failing = ", ".join(entry["task"] for entry in result["tasks"] if not entry["passes"])
        sys.stdout.flush()
        print(f"error: under --min-agreement {minimum} on task {failing}: wrote no labels", file=sys.stderr)
        return EXIT_NO_MODEL
    _write_whole([(out, "".join(json.dumps(row) + "\n" for row in result["labels"]))])
    print(table)
    print(f"\nwrote {len(result['labels'])} label rows to {args.out}, every task at or above "
          f"--min-agreement {minimum}")
    return EXIT_OK


def _primary(router: Router, task: str, flavor: str) -> Optional[str]:
    """The primary ``select`` gives the task in the flavor, None on ``NoModelClearsBar`` (DESIGN 10 v1.730)."""
    try:
        return router.select(task, flavor=flavor).primary
    except NoModelClearsBar:
        return None


def _price_flag(model, stale, expired) -> str:
    """DESIGN 10 v1.733: `stale` or `undated`, then `expired`, joined by a comma, for each check the model fails."""
    first = ["undated"] if model.price_as_of is None else ["stale"] if model.id in stale else []
    return ",".join(first + (["expired"] if model.id in expired else []))


def _cmd_prices(args) -> int:
    """DESIGN 10 v1.730: every file read before anything is printed; exit 3 when a model or a task is listed
    (from v1.733 a model whose stated price end date has passed too)."""
    if args.current is None and any(value is not None for value in (args.flavor, args.tasks, args.stats, args.priors)):
        raise _BadInput("--flavor, --tasks, --stats and --priors need --current: prices --check reads them only to "
                        "compare each task's route at the two registries' prices")
    day = args.today if args.check_day is None else args.check_day
    registry = Registry.load(DATA_DIR / "models.json" if args.registry is None else args.registry)
    changed = None
    if args.current is not None:
        current = Registry.load(args.current)
        tasks = load_tasks(DATA_DIR / "example_tasks.json" if args.tasks is None else args.tasks)
        stats_path = Path("stats.json" if args.stats is None else args.stats)
        stats = Stats.load(stats_path) if stats_path.exists() else Stats()
        priors_path = DATA_DIR / "priors.json" if args.priors is None else Path(args.priors)
        priors = Priors.load(priors_path) if priors_path.exists() else None
        flavor = args.flavor or "cost_effective"
        before, after = Router(registry, tasks, stats, priors), Router(current, tasks, stats, priors)
        changed = []
        for name in tasks:
            pair = (_primary(before, name, flavor), _primary(after, name, flavor))
            if pair[0] != pair[1]:
                changed.append([name] + ["none" if p is None else p for p in pair])
    stale = {model.id for model in registry.stale_prices(day, args.max_age_days)}
    expired = {model.id for model in registry.expired_prices(day)}   # v1.733: the list `select` warns from
    flagged = [model for model in registry.models
               if model.id in stale or model.price_as_of is None or model.id in expired]
    print(f"{'registry:':<10}{'the packaged models.json' if args.registry is None else args.registry}")
    print(f"{'today:':<10}{day.isoformat()}")
    print(f"{'max_age:':<10}{args.max_age_days} days")
    print()
    if flagged:
        print(_table(["model", "price_as_of", "age_days", "price_valid_until", "flag"],
                     [[m.id, m.price_as_of or "-", "-" if m.price_as_of is None else m.price_age_days(day),
                       m.price_valid_until or "-", _price_flag(m, stale, expired)] for m in flagged]))
    else:
        print("no stale, undated or expired price")
    if changed is not None:
        print()
        print(f"{'current:':<10}{args.current}")
        print(f"{'flavor:':<10}{flavor}")
        print()
        print(_table(["task", "primary", "current_primary"], changed) if changed else "no task's primary changes")
    return EXIT_NO_MODEL if flagged or changed else EXIT_OK


_COMMANDS = {"select": _cmd_select, "calibrate": _calibrate_locked, "report": _cmd_report,
             "demo": _cmd_demo, "evaluate": _cmd_evaluate, "delegate": _cmd_delegate,
             "plan": _cmd_plan, "promote": _cmd_promote, "pairs": _cmd_pairs, "drift": _cmd_drift,
             "consensus-labels": _cmd_consensus_labels, "select-pair": _cmd_select_pair,
             "select-workflow": _cmd_select_workflow, "prices": _cmd_prices}


def main(argv: Optional[List[str]] = None, *, today: Optional[date] = None) -> int:
    """Run the CLI and return its exit code: 0 ok, 2 bad input, 3 no model clears the bar (from
    v1.676 no pair can be chosen on ``select-pair``; from v1.603 ``promote``'s challenger is not
    admitted, from v1.661 a task of ``consensus-labels`` is under ``--min-agreement``, and from v1.721
    no combination of ``select-workflow``'s workflow is admitted, and from v1.730 ``prices --check``
    listed a stale, undated or, from v1.733, expired price or a task whose primary changes),
    4 a budget refused a call (``demo --budgets``, v1.599).

    ``today`` dates the price expiry check of ``select``, from v1.676 ``select-pair``, ``delegate``
    and, from v1.411, ``evaluate``, from v1.646 of ``report --opportunities --stats``, and from
    v1.634 ends the window of ``drift`` and ``select --window``, and from v1.730 is the day ``prices --check``
    counts ages to when it has no ``--today``; ``None`` means
    ``datetime.date.today()``.
    """
    if today is None:
        today = date.today()
    elif not isinstance(today, date):
        raise TypeError(f"today must be a datetime.date, got {type(today).__name__}")
    parser = _build_parser()
    try:
        args = parser.parse_args(_command_words(parser, argv))  # DESIGN 10 v1.1043 and v1.1044 (rows ARGS4, ARGS4a)
        args.today = today
        return _COMMANDS[args.command](args)
    except _BadInput as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_BAD_INPUT
    except (OSError, ValueError, KeyError, TypeError) as exc:
        message = exc.args[0] if isinstance(exc, KeyError) and exc.args else exc
        print(f"error: {message}", file=sys.stderr)
        return EXIT_BAD_INPUT


if __name__ == "__main__":
    sys.exit(main())
