"""DESIGN 4.6 and 7 v1.813 (row BUDGET4, part BUDGET4a): the `RateLimited` a call raises names the call.

Until v1.812 a call whose last entry or pair tried the rate limiter refused raised a `RateLimited` with its
`.attempts`, `.decision` and `.throttle_moves` (7 v1.793) but no call ID, so a call refused whole, which writes no
record, could not be named in a log, and one refused after errors could not be joined to its error records. From
v1.813 that `RateLimited` carries `.call_id`, the ID `id_factory` gave the call, set where the other three are set,
from `.call`, `.call_pair`, `.call_delegated` with or without a `harness`, and a `.call_workflow` step (the step's own
call ID). One that `reserve` raises, a close's included, or that a caller builds, has `.call_id` None. No record,
decision or message changes. Committed ahead of the code (v1.813 red commit): every test below that reads
`.call_id`, the docstrings or the 4.6 sentence fails on v1.812. The procedure test was added by the v1.813 fix
(review iter-714 should-fix 1).
"""

from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Executor, ProcedureResult, RateLimited, RateLimiter
from test_call_delegated_pair import BRIEF as PAIR_BRIEF, decide
from test_call_pair import LEAVES as PAIR_LEAVES, ROOTS as PAIR_ROOTS, harness
from test_delegated_rate_limits import BRIEF, _decision
from test_delegated_rate_limits import _executor as delegated_executor
from test_pair_rate_limits import FIRST, MESSAGES as PAIR_MESSAGES, SECOND, THIRD
from test_pair_rate_limits import executor as pair_executor, limiter as pair_limiter
from test_procedure_rate_limits import SMALL, _two_calls
from test_procedure_rate_limits import _call as procedure_call, _executor as procedure_executor
from test_procedure_rate_limits import _proc as procedure, _refusing as procedure_refusing
from test_rate_limited_trace import MESSAGES, SIZE, _executor, _fail, _limiter, _ok
from test_select_pair import router as pair_router
from test_workflow_rate_limits import _executor as workflow_executor, _limiter as workflow_limiter, _run

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
BULLET = "  - v1.813 a refused call's ID (row BUDGET4, part BUDGET4a): "


# --- 4.6 v1.813: None until a call method sets it ---------------------------------------------------------------------

def test_a_built_a_reserved_and_a_closed_refusal_have_no_call_id():
    built = RateLimited("f/a", "tpm_limit", True, 7, 2.5)
    assert built.call_id is None
    limiter = _limiter({"f/a": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    with pytest.raises(RateLimited) as reserved:
        limiter.reserve("f/a", 0)
    assert reserved.value.call_id is None
    limiter.close("f/b", 30)
    with pytest.raises(RateLimited) as closed:
        limiter.reserve("f/b", 0)
    assert closed.value.limit == "closed" and closed.value.call_id is None
    # the message and every earlier attribute keep their bytes
    assert str(built) == "'f/a' would pass the batch share of its tpm_limit: 7 used of 2.5 in the window"
    assert (built.attempts, built.decision, built.throttle_moves, built.run, built.until) == ((), None, (), None, None)


def test_the_rate_limited_docstring_names_call_id():
    doc = RateLimited.__doc__
    assert doc.count("``call_id``") == 1 and "7 v1.813" in doc


def test_a_refusal_raised_into_a_procedures_fn_has_no_call_id_and_never_becomes_the_calls_own():
    # review iter-714 should-fix 1: it is the one reserve raised, so None, while the call's own records carry its ID
    seen = []

    def catching(value, call):
        try:
            call(SMALL)
        except RateLimited as exc:
            seen.append(exc)
            return ProcedureResult("handled")
        return ProcedureResult("called")

    executor, provider, log = procedure_executor(procedure_refusing())
    result = procedure_call(executor, "t", [procedure(catching)])
    [refused] = seen
    assert refused.call_id is None and (result.call_id, result.text) == ("c0", "handled")
    assert [r["call_id"] for r in log.records] == ["c0"] and provider.calls == []
    # a run that lets it out falls back, so a procedure tried last ends the call in AllModelsFailed, not RateLimited
    executor, provider, log = procedure_executor(procedure_refusing())
    with pytest.raises(AllModelsFailed) as failed:
        procedure_call(executor, "t", [procedure(_two_calls)], exclude_models=["f/b"])
    assert not isinstance(failed.value, RateLimited) and [r["call_id"] for r in log.records] == ["c0"]


# --- 7 v1.813: .call ------------------------------------------------------------------------------------------------

def test_a_call_refused_whole_names_its_call_id_and_its_throttle_record_carries_it():
    # named test_a_call_refused_whole_names_its_call_id_and_still_writes_no_record until v1.814 (row BUDGET4b)
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/b": {"rpm_limit": 1}, "f/c": {"tpm_limit": 10 ** 6}},
                       batch_share=0)
    executor, provider, log = _executor(limiter)
    with pytest.raises(RateLimited) as first:
        executor.call("b", MESSAGES, prompt_tokens=SIZE)
    with pytest.raises(RateLimited) as second:
        executor.call("b", MESSAGES, prompt_tokens=SIZE)
    assert (first.value.call_id, second.value.call_id) == ("c0", "c1")  # each call its own ID, in id_factory order
    assert len(first.value.throttle_moves) == 3 and first.value.attempts == ()
    assert provider.calls == [] and [(r["call_id"], r["throttle_event"]) for r in log.records] == [
        ("c0", "refused"), ("c1", "refused")]  # v1.814 (row BUDGET4b): one throttle record each


def test_a_call_refused_after_an_error_names_the_call_id_its_error_record_carries():
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/c": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    limiter.reserve("f/c", 0)
    executor, provider, log = _executor(limiter, {"f/a": _ok, "f/b": _fail, "f/c": _ok})
    with pytest.raises(RateLimited) as caught:
        executor.call("o", MESSAGES, prompt_tokens=SIZE)
    record, throttle = log.records  # v1.814 (row BUDGET4b): the call's throttle record follows
    assert (record["model"], record["outcome"]) == ("f/b", "error") and throttle["call_id"] == "c0"
    assert caught.value.call_id == record["call_id"] == "c0"


def test_an_answered_call_after_a_refusal_raises_nothing_and_its_records_keep_their_keys():
    limiter = _limiter({"f/a": {"rpm_limit": 1}})
    limiter.reserve("f/a", 0)
    executor, provider, log = _executor(limiter)
    result = executor.call("o", MESSAGES, prompt_tokens=SIZE)
    assert (result.call_id, result.model) == ("c0", "f/b")
    [record] = log.records
    assert record["call_id"] == "c0" and record["throttle_moves"] == [
        {"entry": "f/a", "model": "f/a", "limit": "rpm_limit", "batch": False}]


# --- 7 v1.813: .call_pair and .call_delegated -----------------------------------------------------------------------

def test_a_pair_call_refused_whole_and_one_refused_after_errors_name_their_call_ids():
    lim = pair_limiter({"r/strong": {"rpm_limit": 1}, "r/good": {"rpm_limit": 1}}, batch_share=0)
    ex, monitor = pair_executor(lim, pair_router(batchable=True))
    with pytest.raises(RateLimited) as whole:
        ex.call_pair("t", PAIR_ROOTS, PAIR_LEAVES, PAIR_MESSAGES, harness([]))
    assert whole.value.call_id == "call-0" and [r["call_id"] for r in monitor.records] == ["call-0"]  # v1.814

    lim = pair_limiter({"r/good": {"rpm_limit": 1}})
    lim.reserve("r/good", 0)
    ex, monitor = pair_executor(lim)
    with pytest.raises(RateLimited) as after:
        ex.call_pair("t", PAIR_ROOTS, PAIR_LEAVES, PAIR_MESSAGES,
                     harness([], {FIRST: "outage", SECOND: "outage"}))
    assert [r["model"] for r in monitor.records[:-1]] == [FIRST, SECOND]  # v1.814: then its throttle record
    assert after.value.throttle_moves[-1]["entry"] == THIRD and monitor.records[-1]["throttle_event"] == "refused"
    assert {r["call_id"] for r in monitor.records} == {after.value.call_id} == {"call-0"}


def test_a_hand_off_refused_whole_names_its_call_id_with_or_without_a_harness():
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/b": {"rpm_limit": 1}}, batch_share=0)
    executor, provider, log = delegated_executor(limiter)
    decision = _decision(executor, "b")
    with pytest.raises(RateLimited) as plain:
        executor.call_delegated(decision, BRIEF)
    assert plain.value.call_id == "c0" and plain.value.decision is decision.route
    assert [r["call_id"] for r in log.records] == ["c0"]  # v1.814 (row BUDGET4b): its throttle record alone

    d = decide()
    lim = pair_limiter({"r/strong": {"rpm_limit": 1}, "r/good": {"rpm_limit": 1}})
    lim.reserve("r/strong", 0)
    lim.reserve("r/good", 0)
    ex, monitor = pair_executor(lim, pair_router(solo=False))
    with pytest.raises(RateLimited) as paired:
        ex.call_delegated(d, PAIR_BRIEF, harness=harness([]))
    assert paired.value.call_id == "call-0" and paired.value.decision is d.route
    assert [r["call_id"] for r in monitor.records] == ["call-0"]  # v1.814 (row BUDGET4b): its throttle record alone


# --- 7 v1.813: a .call_workflow step ---------------------------------------------------------------------------------

def test_a_refused_workflow_step_names_its_own_call_id_and_the_run_keeps_the_run_id():
    limiter = workflow_limiter({"f/small": {"rpm_limit": 1}, "f/large": {"rpm_limit": 1}})
    limiter.reserve("f/large", 0)
    executor, provider, log = workflow_executor(limiter)
    with pytest.raises(RateLimited) as caught:
        _run(executor)
    refused = caught.value
    # the extract step's one record, and from v1.814 (row BUDGET4b) the refused check step's throttle record
    extract, throttle = log.records
    assert (throttle["call_id"], throttle["throttle_event"]) == ("id2", "refused")
    assert (extract["task"], extract["call_id"]) == ("extract", "id1")
    assert refused.run.run_id == "id0" and refused.call_id == "id2"
    assert refused.decision.task == "check" and refused.run.error is refused


# --- docs -----------------------------------------------------------------------------------------------------------

def test_the_call_docstring_names_the_call_id_of_the_rate_limited_it_raises():
    words = " ".join(Executor.call.__doc__.split())
    assert words.count("Its ``.call_id`` is the call's ID (DESIGN 7 v1.813).") == 1
    assert words.count(":class:`RateLimited`") == 1 and words.count("``.throttle_moves``") == 1


def test_the_spec_says_what_v1_813_sets_and_what_it_leaves():
    # one further from the end from v1.818 (row BUDGET6), whose sub-bullet ends 7
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet ends 7
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring and cost attribution")]
    # one further from the end of 7 from v1.821 (row T100), whose sub-bullet of v1.818's tests ends it
    # one further from the end of 7 from v1.836 (row HEALTH1a), whose bullet ends it
    # one further from the end of 7 from v1.837 (row T107), whose sub-bullet ends it
    # one further from the end of 7 from v1.841 (row T109), whose sub-bullet ends it
    # seven further from the end of 7 from v1.862 (row DOC71), which split the health rule's two lines into nine
    # forty-one further from v1.876 to v1.908 (rows DEADLINE1a to DEADLINE1c2, DEADLINE3, DEADLINE5, DEADLINE6, DEADLINE6b, DEADLINE7, DEADLINE8, DEADLINE9, VAL2 and DEADLINE10), one from v1.873 (row BUDGET7a); v1.814's sub-bullet (row BUDGET4b) follows it
    # seven further from the end of 7 from v1.937 (row REC5), whose bullet and six sub-bullets end it
    last = seven.rstrip("\n").split("\n")[-64]
    assert last.startswith(BULLET) and design.count(BULLET) == 1
    for clause in ("also carries `.call_id`, the ID `id_factory` gave that call, set where `.attempts`, `.decision` "
                   "and `.throttle_moves` are set (v1.793)",
                   "for a workflow step the step's own call ID, which that step's records carry, not the run's "
                   "`run_id`, which `.run` holds",
                   "A `RateLimited` that `reserve` raises, a close's (4.6 v1.811) included, has `.call_id` None",
                   "`BudgetExceeded` and `AllModelsFailed` gain no `call_id` in this version",
                   "a call refused whole still writes no record and `report` still cannot count it (rows BUDGET4b "
                   "and BUDGET4c)",
                   "so each keeps its v1.812 bytes, and so do every README transcript and evidence file",
                   "Tests (tests/test_rate_limited_call_id.py)"):
        assert last.count(clause) == 1, clause
    assert design.count("(row BUDGET2c3b). From 7 v1.813 it also has `.call_id`, None, which every call method sets "
                        "to that call's ID on the one it raises when its last entry or pair tried is refused (row "
                        "BUDGET4a).") == 1  # reworded in the v1.813 fix (review iter-714 nit 1)
    assert last.isascii() and "\u2014" not in last and "\u2013" not in last


def test_the_changelog_holds_v1_813_and_its_clause_left_the_status_line():
    # one further from the end from v1.820 (row DOC67), whose CHANGELOG line ends the file
    # one further from the end from v1.819 (row T99), whose CHANGELOG line ends the file
    # named test_the_changelog_and_the_status_line_hold_v1_813 until v1.818 (row BUDGET6), whose clause took the
    # line's fifth place from it
    # one further from the end from v1.818 (row BUDGET6), whose CHANGELOG line ends the file
    # one further from the end from v1.817 (row T97), whose CHANGELOG line ends the file
    # one further from the end from v1.816 (row BUDGET5), whose CHANGELOG line ends the file
    # named test_the_changelog_ends_with_v1_813_and_the_status_line_leads_with_it until v1.814 (row BUDGET4b), whose
    # CHANGELOG line follows it and whose Status clause leads, and v1.815's (row BUDGET4c)
    # one further from the end from v1.821 (row T100), whose CHANGELOG line ends the file
    # one further from the end from v1.822 (row E28a), whose CHANGELOG line ends the file
    # one further from the end from v1.823 (row T101), whose CHANGELOG line ends the file
    # one further from the end from v1.824 (row E28b), whose CHANGELOG line ends the file
    # one further from the end from v1.825 (row E28c), whose CHANGELOG line ends the file
    # one further from the end from v1.826 (row DOC68), whose CHANGELOG line ends the file
    # one further from the end from v1.827 (row DOC69a), whose CHANGELOG line ends the file
    # one further from the end from v1.828 (row DOC69b), whose CHANGELOG line ends the file
    # one further from the end from v1.829 (row DOC69c), whose CHANGELOG line ends the file
    # one further from the end from v1.830 (row T102), whose CHANGELOG line ends the file
    # one further from the end from v1.831 (row T103), whose CHANGELOG line ends the file
    # one further from the end from v1.832 (row E28d), whose CHANGELOG line ends the file
    # one further from the end from v1.833 (row CI39), whose CHANGELOG line ends the file
    # one further from the end from v1.834 (row T104), whose CHANGELOG line ends the file
    # one further from the end from v1.835 (row T105), whose CHANGELOG line ends the file
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-392]
    assert line.startswith("- v1.813 (2026-12-05): spec, code and tests (4.6, 7, row BUDGET4, part BUDGET4a). ")
    assert "carries `.call_id`, that call's ID" in line and line.isascii()
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.813, " not in status and "carries the call's ID as `.call_id`" not in status  # from v1.818
    assert status.count("; v1.") == 4 and "; v1.810, " not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
