"""DESIGN 4.6 v1.802 (row BUDGET2d1, the first part of row BUDGET2d): the note's Grab line states the shipped limits.

From v1.802 `research/production-lessons.md`'s Grab `In this library` line drops "but no rate limit" and its planned
change, which moved batch work "to the next route that clears the bar", and states what the library does from v1.786 to
v1.799 (4.6 and 7): a `RateLimiter` holding each model to its requests and tokens per window and a task's batch work to a
share of each, its limits read from a registry row's `rpm_limit` and `tpm_limit`, and an executor that reserves each
attempt's model before the call, moves a refused attempt on as after a provider error, a fallback under the bar included,
or raises `RateLimited`, and sheds a refused shadow. DESIGN 4.6's v1.600 and v1.786 Not-in-this-version clauses are
restated in place to match, and README's paragraph is row BUDGET2d2's. A docs slice: no package module or README byte
changes, so these tests check the text, and the defaults and names the line states against the package itself.
"""

import dataclasses
import inspect
from pathlib import Path

from model_routing import Executor, Model, RateLimited, RateLimiter

ROOT = Path(__file__).resolve().parents[1]
NOTE = ROOT / "research" / "production-lessons.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
HEADING = "### Count cost per request and per service, and keep batch work off online work's limits"
# the line's sentences from v1.802, in order
SAID = (
    "It has an in-process budget (v1.595) with the day and month windows of the Uber lesson on spend tiers (v1.596), "
    "and from v1.786 a rate limiter, `RateLimiter`, that holds each model to the requests and tokens it may use per "
    "window, a minute by default, and the work a task marks as batch to a share of each, half by default, which leaves "
    "the rest to online work; from v1.789 it reads those limits from a registry row's `rpm_limit` and `tpm_limit`. ",
    "From v1.792 an executor given the limiter reserves each attempt's model before the call, as batch work when the "
    "task is `batchable` and for every shadow call, which is shed when refused, and an attempt the limiter refuses "
    "moves the call to its next route entry as a provider error does, a fallback under the bar included, or raises "
    "`RateLimited` when the last entry tried is refused, so nothing waits; each later record of the call carries "
    "`throttled`. ",
    "From v1.799 every call method runs under the limiter. ",
)
# the planned words v1.802 drops, as v1.786 to v1.801 kept them
GONE = ("but no rate limit.",
        "The change: request and token limits per route in the registry, with the work a task marks as batch held to a "
        "share of a route's limit, so it moves to the next route that clears the bar instead of taking the online "
        "work's quota.")


def grab_line():
    lines = NOTE.read_text(encoding="utf-8").split("\n")
    at = lines.index(HEADING)
    end = next(i for i in range(at + 1, len(lines)) if lines[i].startswith("#"))
    [line] = [x for x in lines[at + 1:end] if x.startswith("- In this library: ")]
    return line


def test_the_grab_line_states_the_shipped_rate_limits():
    line = grab_line()
    assert [line.count(s) for s in SAID] == [1, 1, 1]
    assert line.index(SAID[0]) < line.index(SAID[1]) < line.index(SAID[2])
    # what it kept: the showback sentence before, the one-process sentence after
    assert line.startswith("- In this library: the monitor records each attempt's cost, and `report --by tag:<key>` "
                           "sums spend, failures and fallbacks by a tag the caller passes with each call, such as a "
                           "team or a service, so showback per service needs no gateway. " + SAID[0])
    assert line.endswith(SAID[2] + "The budget and those limits hold inside one process; a limit shared by many "
                         "services still needs a gateway or the provider's own.")
    note = NOTE.read_text(encoding="utf-8")
    for gone in GONE:
        assert gone not in note, gone
    assert "no rate limit" not in note and "clears the bar instead of taking" not in note
    assert line.isascii() and "\u2014" not in line and "\u2013" not in line


def test_no_other_line_of_the_note_names_a_rate_limit():
    lines = NOTE.read_text(encoding="utf-8").split("\n")
    named = [x for x in lines if "RateLimiter" in x or "rpm_limit" in x or "rate limiter" in x]
    assert named == [grab_line()]


def test_the_line_states_the_package_as_it_is():
    # "a minute by default" and "half by default": the constructor's and from_registry's defaults
    for fn in (RateLimiter, RateLimiter.from_registry):
        params = inspect.signature(fn).parameters
        assert (params["batch_share"].default, params["window_s"].default) == (0.5, 60.0), fn
    assert {"rpm_limit", "tpm_limit"} <= {f.name for f in dataclasses.fields(Model)}
    assert inspect.signature(Executor).parameters["rate_limiter"].default is None
    assert issubclass(RateLimited, Exception)
    source = (ROOT / "model_routing" / "executor.py").read_text(encoding="utf-8")
    assert '"throttled"' in source and "time.sleep" not in source


def test_design_4_6_states_the_limits_as_shipped():
    design = DESIGN.read_text(encoding="utf-8")
    four6 = design.split("### 4.6 Budgets", 1)[1].split("\n### ", 1)[0]
    lines = four6.split("\n")
    [v1_600] = [x for x in lines if x.startswith("- Not in this version: a limit shared across processes (14), ")]
    assert v1_600.startswith("- Not in this version: a limit shared across processes (14), request and token limits "
                             "per route being v1.786's `RateLimiter` and v1.789's registry fields, below, and the "
                             "executor's use of them from 7 v1.792 to v1.799 (row BUDGET2; restated at v1.802, row "
                             "BUDGET2d1); the README paragraph and its code block are v1.600's (row B1d); ")
    [v1_786] = [x for x in lines if x.startswith("  - Not in this version: the registry's `rpm_limit` and `tpm_limit` "
                                                 "(row BUDGET2b), which v1.789 adds (below); ")]
    assert v1_786.count("the executor reserving each attempt and moving a refused one to the next route entry, with "
                        "`throttled` in its record (row BUDGET2c), which 7 v1.792 begins for `.call` and v1.799 ends, "
                        "every call method then running under a limiter; README (row BUDGET2d2); "
                        "`research/production-lessons.md`'s Grab line, which said the library had no rate limit, true "
                        "of `select`, and of the executor until 7 v1.792, restated at v1.802 (below; row BUDGET2d1). "
                        "A reservation counts the tokens it states, ") == 1
    for gone in ("whose Grab line still says", "to the next admitted route", "which v1.786's `RateLimiter`, below, "
                 "begins", "(row BUDGET2d)"):
        assert gone not in four6, gone
    # the v1.802 sub-bullet ends 4.6, right after v1.796's
    at = [i for i, x in enumerate(lines) if x.startswith("  - v1.802 the note (row BUDGET2d1, the first part of row ")]
    assert len(at) == 1 and lines[at[0] - 1].startswith("  - v1.796 share, sums and tests (row BUDGET2c2c")
    mine = lines[at[0]]
    assert lines[at[0] + 1:] == ["", ""] or all(not x.strip() for x in lines[at[0] + 1:])
    for said in ("drops \"but no rate limit\" and its planned change, which moved batch work \"to the next route that "
                 "clears the bar\", and states what the library does: ",
                 "an attempt it refuses moves the call to its next route entry as a provider error does, a fallback "
                 "under the bar included (7 v1.792), or raises `RateLimited` when the last entry tried is refused",
                 "The line keeps its one-process sentence, and no other line of the note names a rate limit as "
                 "planned. ",
                 "No package module, README byte, route, decision, record, README transcript or evidence file "
                 "changes; README's paragraph is row BUDGET2d2's. ",
                 "Tests (tests/test_rate_limit_note.py): "):
        assert mine.count(said) == 1, said
    assert mine.isascii() and "\u2014" not in mine and "\u2013" not in mine


def test_design_changelog_and_status_state_v1_802():
    design = DESIGN.read_text(encoding="utf-8")
    status = design.split("\n")[2]
    assert status.startswith("Status: v1.802, 2026-12-04 (v1.802, docs and tests: `research/production-lessons.md`'s "
                             "Grab line states the shipped rate limits, `RateLimiter`, the registry's `rpm_limit` and "
                             "`tpm_limit` and the executor's throttled moves, where it said the library had no rate "
                             "limit, and DESIGN 4.6's two Not-in-this-version clauses state them as shipped (row "
                             "BUDGET2d1); v1.801, docs and tests: ")
    # v1.797's clause left the line at v1.802, so v1.798's ends it
    assert "v1.797, spec, code and tests: " not in status and status.isascii()
    assert status.endswith("with the run so far as `.run` (row BUDGET2c3b); earlier versions are in CHANGELOG.md)")
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-1].startswith("- v1.802 (2026-12-04): docs and tests (4.6, row BUDGET2d, part BUDGET2d1). "
                                    "`research/production-lessons.md`'s Grab `In this library` line drops "
                                    "\"but no rate limit\" and its planned change ")
    assert changelog[-1].endswith(" No code behaviour, route, decision, record, README byte or evidence file changes.")
    assert len(changelog[-1].encode("utf-8")) <= 600 and changelog[-1].isascii()
