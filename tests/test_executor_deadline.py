"""DESIGN 7 v1.876 (row DEADLINE1, part DEADLINE1a): a deadline for a whole call.

`.call(..., deadline_s=None)`: with a deadline the call reads the executor's clock once after its checks, and its
route loop reads it again before each entry it would start, after the health skip check; once that read less the
first is at or above `deadline_s`, the loop starts neither that entry nor any later one, and the call ends as a
route whose entries ran out: a pending refusal is raised as before, else an `AllModelsFailed` whose `.deadline_cut`
names the entries not started and whose message says how many. Committed ahead of the code (v1.876 red commit): on
v1.875 `.call` takes no `deadline_s` and `AllModelsFailed` has no `.deadline_cut`, so every test that passes one or
reads it fails, and so do the parameter and docstring tests.
"""

import inspect
import json
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Executor, RateLimited, RateLimiter
from test_executor_health import MESSAGES, Clock, _called, _down, _executor, _ok, _router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")


def _slow(clock, seconds, then):
    """A script entry whose provider call takes ``seconds`` on ``clock`` before it answers as ``then`` does."""
    def run(messages):
        clock.now += seconds
        return then(messages)
    return run


class Ticking:
    """A clock whose n-th read, from 0, returns n, so each read moves the time on by one second."""

    def __init__(self):
        self.reads = 0

    def __call__(self):
        self.reads += 1
        return float(self.reads - 1)


class Reads:
    """A clock that returns its values in turn and fails a read past them."""

    def __init__(self, *values):
        self.values = list(values)
        self.reads = 0

    def __call__(self):
        if self.reads == len(self.values):
            raise AssertionError(f"clock read {self.reads + 1} past the {len(self.values)} expected")
        self.reads += 1
        return self.values[self.reads - 1]


def _json(records):
    return [json.dumps(record, sort_keys=True) for record in records]


# --- the parameter -----------------------------------------------------------------------------------------------

def test_deadline_s_is_the_last_parameter_keyword_only_after_session_id_with_default_none():
    params = list(inspect.signature(Executor.call).parameters.values())
    assert [p.name for p in params[-2:]] == ["session_id", "deadline_s"]
    assert params[-1].kind is inspect.Parameter.KEYWORD_ONLY and params[-1].default is None


BAD = [0, 0.0, -1, -0.5, float("nan"), float("inf"), float("-inf"), 10 ** 400, True, False, "1", [1], 1j]


@pytest.mark.parametrize("value", BAD, ids=[f"bad{i}" for i in range(len(BAD))])
def test_a_bad_deadline_is_refused_before_any_clock_read_id_or_call(value):
    executor, provider, log, clock = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok})
    with pytest.raises(ValueError) as raised:
        executor.call("no such task", MESSAGES, deadline_s=value)  # before select, which would refuse the name
    assert str(raised.value) == f"deadline_s must be None or a finite number above 0, got {value!r}"
    assert clock.reads == 0 and provider.calls == [] and log.records == []
    assert executor.call("o", MESSAGES).call_id == "c0"  # no ID was drawn


def test_the_checks_before_v1_876_come_first():
    executor, provider, log, clock = _executor({"f/a": _ok})
    with pytest.raises(ValueError) as raised:
        executor.call("o", MESSAGES, prompt_tokens=-1, deadline_s=0)
    assert "prompt_tokens" in str(raised.value) and "deadline_s" not in str(raised.value)
    with pytest.raises(ValueError) as raised:
        executor.call("o", MESSAGES, pinned_by="ops", deadline_s=0)
    assert str(raised.value) == "pinned_by needs a pin_route"


@pytest.mark.parametrize("value", [1, 0.25, 2.5, 10 ** 6])
def test_a_good_deadline_is_taken(value):
    executor, provider, log, clock = _executor({"f/a": _ok})
    assert executor.call("o", MESSAGES, deadline_s=value).model == "f/a"


# --- the cut -------------------------------------------------------------------------------------------------------

def test_a_first_entry_past_the_deadline_starts_no_second_entry():
    clock = Clock()
    executor, provider, log, _ = _executor({"f/a": _slow(clock, 5.0, _down), "f/b": _ok, "f/c": _ok}, clock=clock)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert _called(provider) == ["f/a"]
    assert [attempt.model for attempt in raised.value.attempts] == ["f/a"]
    assert raised.value.deadline_cut == ("f/b", "f/c")
    assert str(raised.value) == "all 1 routed models failed for task 'o'; 2 not tried past the deadline"
    assert raised.value.health_moves == ()
    # from v1.878 (row DEADLINE1b2) the call's deadline record follows its attempt (tests/test_deadline_records.py)
    assert [(r["model"], r["final"], r["outcome"]) for r in log.records[:-1]] == [("f/a", False, "error")]
    assert log.records[-1]["deadline_event"] == "cut"
    # the start read, the read before f/a, f/a's two latency reads and the read before f/b, then none
    assert clock.reads == 5


def test_elapsed_exactly_at_the_deadline_cuts():
    clock = Clock()
    executor, provider, log, _ = _executor({"f/a": _slow(clock, 3.0, _down), "f/b": _ok}, clock=clock)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert _called(provider) == ["f/a"] and raised.value.deadline_cut == ("f/b", "f/c")


def test_elapsed_under_the_deadline_starts_the_next_entry():
    clock = Clock()
    executor, provider, log, _ = _executor({"f/a": _slow(clock, 2.5, _down), "f/b": _ok}, clock=clock)
    result = executor.call("o", MESSAGES, deadline_s=3.0)
    assert result.model == "f/b" and _called(provider) == ["f/a", "f/b"]
    assert [(r["model"], r["final"]) for r in log.records] == [("f/a", False), ("f/b", True)]


def test_the_cut_is_read_from_the_calls_first_clock_read_not_the_loops():
    clock = Reads(10.0, 12.0, 12.0, 12.5, 13.0)  # start, before f/a, f/a's two reads, before f/b
    executor, provider, log, _ = _executor({"f/a": _down, "f/b": _ok}, clock=clock)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert _called(provider) == ["f/a"] and raised.value.deadline_cut == ("f/b", "f/c")
    assert clock.reads == 5


def test_a_cut_before_the_first_entry_makes_no_attempt():
    clock = Reads(0.0, 10.0)
    executor, provider, log, _ = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok}, clock=clock)
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=1.0)
    # log.records == [] until v1.878 (row DEADLINE1b2), whose deadline record is the call's one record
    assert provider.calls == [] and [r["deadline_event"] for r in log.records] == ["cut"]
    assert raised.value.attempts == ()
    assert raised.value.deadline_cut == ("f/a", "f/b", "f/c")
    assert str(raised.value) == "all 0 routed models failed for task 'o'; 3 not tried past the deadline"
    assert clock.reads == 2


def test_a_deadline_not_reached_leaves_every_entry_and_record_as_without_one():
    outcomes = []
    for deadline in (None, 100.0):
        clock = Clock()
        executor, provider, log, _ = _executor({"f/a": _slow(clock, 1.0, _down), "f/b": _slow(clock, 1.0, _ok)},
                                               clock=clock)
        kwargs = {} if deadline is None else {"deadline_s": deadline}
        result = executor.call("o", MESSAGES, **kwargs)
        outcomes.append((result, _called(provider), _json(log.records), clock.reads))
    (plain, plain_calls, plain_records, plain_reads), (timed, calls, records, reads) = outcomes
    assert (timed.text, timed.model, timed.attempts, timed.decision) == (plain.text, plain.model, plain.attempts,
                                                                         plain.decision)
    assert calls == plain_calls == ["f/a", "f/b"] and records == plain_records
    assert plain_reads == 4 and reads == plain_reads + 3  # the start read and one before each entry


def test_without_a_cut_all_failing_raises_as_before_with_an_empty_cut():
    messages = []
    for kwargs in ({}, {"deadline_s": None}, {"deadline_s": 100.0}):
        executor, provider, log, clock = _executor({"f/a": _down, "f/b": _down, "f/c": _down})
        with pytest.raises(AllModelsFailed) as raised:
            executor.call("o", MESSAGES, **kwargs)
        assert raised.value.deadline_cut == ()
        messages.append((str(raised.value), _json(log.records)))
        if "deadline_s" not in kwargs or kwargs["deadline_s"] is None:
            assert clock.reads == 6  # two latency reads per provider call, no more
    assert messages[0] == messages[1] == messages[2]
    assert messages[0][0] == "all 3 routed models failed for task 'o'"


def test_an_all_models_failed_built_alone_has_an_empty_cut():
    decision = _router().select("o")
    assert AllModelsFailed("m", (), decision).deadline_cut == ()


def test_a_cut_after_a_refused_entry_raises_its_rate_limited():
    limiter = RateLimiter({"f/b": {"rpm_limit": 1}}, clock=lambda: 0.0)
    limiter.reserve("f/b", 0)  # f/b's one request in the window is used
    clock = Ticking()  # start 0, before f/a 1, f/a's reads 2 and 3, before f/b 4, before f/c 5
    executor, provider, log, _ = _executor({"f/a": _down, "f/b": _ok, "f/c": _ok}, clock=clock, rate_limiter=limiter)
    with pytest.raises(RateLimited) as raised:
        executor.call("o", MESSAGES, deadline_s=4.5)
    assert raised.value.model == "f/b" and _called(provider) == ["f/a"]
    assert [move["model"] for move in raised.value.throttle_moves] == ["f/b"]
    assert [attempt.model for attempt in raised.value.attempts] == ["f/a"]
    assert clock.reads == 6


def test_a_skip_before_the_cut_is_found_keeps_its_move():
    # named test_a_skip_after_the_cut_keeps_its_move until review iter-788 should-fix 2: f/b is skipped before the
    # read at f/c finds the cut, so the skip came first
    clock = Clock()
    script = {"f/a": _slow(clock, 5.0, _down), "f/b": _down, "f/c": _ok}
    executor, provider, log, _ = _executor(script, clock=clock, open_after_errors=1)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/c"])  # opens f/b until 60.0
    del provider.calls[:]
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert _called(provider) == ["f/a"]
    assert [move["model"] for move in raised.value.health_moves] == ["f/b"]
    assert raised.value.deadline_cut == ("f/c",)
    assert str(raised.value) == ("all 1 routed models failed for task 'o'; 1 skipped while open; "
                                 "1 not tried past the deadline")


def test_a_skip_after_the_cut_keeps_its_move_with_no_deadline_read():
    clock = Clock()
    script = {"f/a": _slow(clock, 5.0, _down), "f/b": _ok, "f/c": _down}
    executor, provider, log, _ = _executor(script, clock=clock, open_after_errors=1)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, exclude_models=["f/a", "f/b"])  # opens f/c until 60.0
    del provider.calls[:]
    clock.reads = 0
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert _called(provider) == ["f/a"] and raised.value.deadline_cut == ("f/b",)
    assert [move["model"] for move in raised.value.health_moves] == ["f/c"]
    assert str(raised.value) == ("all 1 routed models failed for task 'o'; 1 skipped while open; "
                                 "1 not tried past the deadline")
    # the start read, the health read, the read before f/a, f/a's two latency reads, the read before f/b: none
    # for the skip of f/c after the cut
    assert clock.reads == 6


def test_a_skip_before_the_cut_entry_is_no_start_so_the_next_entry_is_read():
    # review iter-788 should-fix 3: the read after the skip is exactly at the deadline, so f/b is cut by it
    clock = Reads(0.0, 0.0, 0.0, 1.0, 3.0)  # f/a's two reads (opens it until 60.0); start, health, before f/b
    executor, provider, log, _ = _executor({"f/a": _down, "f/b": _ok, "f/c": _ok}, clock=clock,
                                           open_after_errors=1)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, exclude_models=["f/b", "f/c"])
    del provider.calls[:]
    with pytest.raises(AllModelsFailed) as raised:
        executor.call("o", MESSAGES, deadline_s=3.0)
    assert provider.calls == [] and raised.value.deadline_cut == ("f/b", "f/c")
    assert [move["model"] for move in raised.value.health_moves] == ["f/a"]
    assert str(raised.value) == ("all 0 routed models failed for task 'o'; 1 skipped while open; "
                                 "2 not tried past the deadline")
    assert clock.reads == 5


# --- the documents -------------------------------------------------------------------------------------------------

def test_the_docstrings_name_the_deadline():
    doc = " ".join(Executor.call.__doc__.split())
    assert "``deadline_s``" in doc and "DESIGN 7 v1.876" in doc and "``.deadline_cut``" in doc
    assert "it starts neither that entry nor any later one" in doc  # review iter-788 must-fix 1
    # "a ``BudgetExceeded`` or ``RateLimited`` a cut call raises does not carry it" until v1.877 (row DEADLINE1b1)
    assert ("a ``BudgetExceeded`` or ``RateLimited`` a cut call raises after its route loop carries the cut "
            "entries" in doc)  # review iter-788 should-fix 1
    # "no record names the cut" until v1.878 (row DEADLINE1b2), whose deadline record names it
    assert "a cut call writes one deadline record right before it raises" in doc
    assert "``.deadline_cut``" in " ".join(AllModelsFailed.__doc__.split())


def _seven():
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring")].rstrip("\n").split("\n")


def test_design_7_holds_the_v1_876_bullet_by_its_tag():
    lines = _seven()
    at = [i for i, line in enumerate(lines) if line.startswith("- v1.876 ")]
    assert len(at) == 1
    block = lines[at[0]:at[0] + 5]
    assert block[0].startswith("- v1.876 a deadline for a whole call (row DEADLINE1, part DEADLINE1a; ")
    assert "`deadline_s=None`" in block[0]
    assert "`deadline_s must be None or a finite number above 0, got ...`" in block[0]
    assert block[1].startswith("  - The cut: with a deadline the call reads `clock` once right after its checks, ")
    assert "`; N not tried past the deadline`, after any `; M skipped while open`" in block[1]
    assert "`.deadline_cut`" in block[1]
    assert "the loop starts neither that entry nor any later one: " in block[1]  # review iter-788 must-fix 1
    assert block[2].startswith("  - Why a `.call` keyword and not a `Task` field: ")
    assert block[3].startswith("  - Stated limits: the deadline stops no entry once started, ")
    assert "(row DEADLINE1b)" in block[3] and "row DEADLINE1c)" in block[3] and "v1.875 bytes" in block[3]
    assert block[4].startswith("  - Tests (tests/test_executor_deadline.py): ")
    assert all(len(line.encode("utf-8")) <= 6_000 and line.isascii() for line in block)
    assert not any(d in line for line in block for d in NO_DASH)


def test_changelog_holds_v1_876_and_the_status_line_no_longer_does():
    # named test_changelog_and_status_lead_with_v1_876 until v1.877 (row DEADLINE1b1), whose CHANGELOG line ends the
    # file and whose Status clause leads; named ..._second until v1.878 (row DEADLINE1b2), whose line and clause
    # come after and before it; named ..._third until v1.881 (row REDACT2), whose clause pushed v1.876's off
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-209]
    assert last.startswith("- v1.876 (2026-12-09): spec, code and tests (7, row DEADLINE1a). ")
    assert "`.deadline_cut`" in last and last.isascii()
    assert "a pending `BudgetExceeded` or `RateLimited` (neither carrying the cut in this version)" in last
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")
    # from v1.912 (row ENSEMBLE1b), whose clause pushed v1.907's off; the line's last clause is the one the endswith
    # below names
    assert status.endswith("points end with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
    assert "(row DEADLINE1a)" not in status and "v1.876, " not in status
