"""DESIGN 7 and 8.1 v1.1103 (row HEALTH3, iter 1078 probe, review iter-1078 nit 6): a call that ends on the last
refusal's `RateLimited` after a health rule skipped one of its entries keeps that skip.

To v1.1102 such a skip was noted only on an attempt record written after it, so in a call that wrote none, its route
f/a then f/b with f/a open and f/b refused or f/a refused and f/b open, the skip was on no record and on no exception.
From v1.1103 the `RateLimited` that `.call`'s route loop raises (a `.call`, a `.call_delegated` hand-off given no
`harness`, a `.call_workflow` step) carries `.health_moves`, a copy of each skip in route order, `()` with none, and
its throttle record a `health_moves` key, its last, only after a skip, so a record with no skip keeps its bytes.
Committed ahead of the code (v1.1103 red commit): every test below that reads a raised refusal's `.health_moves`, a
throttle record's `health_moves`, `THROTTLE_RECORD_KEYS` or a docstring fails on v1.1102.

From row HEALTH3a (review iter-1085 should-fix 1), tests only: on the pair path, `.call_pair` and a hand-off given a
`harness`, the throttle record reads the raised refusal's `.health_moves`, which there only `RateLimited.__init__`
sets. DESIGN 4.6 v1.873's contract (restated at v1.874) has a limiter of the caller's own build each refusal with
that constructor, the executor reading the constructor's None and `()` until a call sets them, so such a refusal, a
`RateLimited` or a subclass that runs its `__init__`, keeps `()` and the v1.1102 record on both paths, under a
health rule and under none. A subclass that never runs `RateLimited.__init__` is outside that contract: under a
monitor its pair refusal ends in an `AttributeError` from v1.1103, where to v1.1102 it was raised with its record,
which DESIGN 4.6 v1.873's contract states from v1.1105 (row HEALTH3d, review iter-1086 should-fix 1 to 3) and
tests/test_limiter_contract_fields_v1_1105.py pins.

From row HEALTH3b (review iter-1085 should-fix 2), tests only: each `.health_moves` above is an entry skipped whole,
so a build that set it from those skips alone would pass them. DESIGN 7 v1.1103's lead says each skip of the call so
far, which holds a cascade leg's move (an open cheap leg that hands up, v1.839) and a handle call's on an open model
(v1.839), each with a null `until` when another call holds the model's trial (v1.840). The tests at the end pin such a
move on the refusal and its throttle record through `.call` and a `.call_workflow` step, and in route order beside a
later whole skip. A hand-off given no `harness` refuses a route entry that is no registry model before any call
(DESIGN 7 v1.906), so it holds no cascade or procedure and each move it meets is a whole skip, which the tests above
pin.

From row HEALTH3c (v1.1104, review iter-1085 nits 1, 3 and 5): the workflow test asserts each case's step route,
f/large then f/small for the skip before the refusal and f/small then f/large for the refusal before the skip, so
both orders are pinned through a workflow step, and the 8.1 table row pin takes the restated row.
"""

import itertools
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, Executor, FakeProvider, ProcedureResult, RateLimited, RateLimiter
from model_routing import monitor as monitor_module
from test_call_delegated_pair import BRIEF as PAIR_BRIEF, decide
from test_call_messages_restated_v1_1097 import LIMITED, OPEN, _move, _run, _skipped
from test_call_pair import MESSAGES as PAIR_MESSAGES, harness
from test_cascade_rate_limits import CID, _router as cascade_router
from test_executor_health import MESSAGES as HEALTH_MESSAGES, _called, _cascade_call, _down, _ok, _sig
from test_executor_health import _executor as health_executor
from test_procedure_rate_limits import PID, SMALL, _proc, _router as procedure_router
from test_record_keys import table
from test_select_pair import LEAVES as PAIR_LEAVES, ROOTS as PAIR_ROOTS, router as pair_router
from test_throttle_records import KEYS as V1_814_KEYS
from test_workflow_rate_limits import MESSAGES as STEP_MESSAGES, SCRIPT, WF, _fail, _limiter
from test_workflow_rate_limits import CASCADE, CASCADE_ID, _pinned
from test_workflow_rate_limits import _router as workflow_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
TS = "2026-12-04T00:00:00Z"
ENTRIES = pytest.mark.parametrize("entry", ["call", "call_delegated"])
MIXED = pytest.mark.parametrize("case, refused, skipped", [("health+limiter", "f/b", "f/a"),
                                                           ("limiter+health", "f/a", "f/b")])


def _skip(model, until=60.0):
    return {"entry": model, "model": model, "until": until}


class Log:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


# --- 7 v1.1103: the exception ----------------------------------------------------------------------------------

def test_the_class_sets_an_empty_health_moves_beside_throttle_moves():
    refusal = RateLimited("f/a", "rpm_limit", False, 1, 1.0)
    assert refusal.health_moves == () and refusal.throttle_moves == ()
    closed = RateLimited("f/a", "closed", False, None, None, until=5.0)
    assert closed.health_moves == ()


@MIXED
@ENTRIES
def test_a_refusal_beside_a_health_skip_carries_the_skip_on_the_exception_and_its_throttle_record(entry, case,
                                                                                                   refused, skipped):
    assert LIMITED[case] == (refused,) and OPEN[case] == (skipped,)
    ex, opened, monitor = _skipped(case)
    with pytest.raises(RateLimited) as raised:
        _run(ex, entry, "dict")
    exc = raised.value
    assert type(exc) is RateLimited and exc.model == refused and exc.attempts == () and opened == []
    assert str(exc) == f"'{refused}' would pass the rpm_limit: 1 used of 1.0 in the window"  # the message unchanged
    assert isinstance(exc.health_moves, tuple) and [type(m) for m in exc.health_moves] == [dict]
    assert list(exc.health_moves) == [_skip(skipped)]
    assert [dict(m) for m in exc.throttle_moves] == [_move(refused)]
    [record] = monitor.records  # the throttle record, the call's only one
    assert list(record)[-3:] == ["attempts", "throttle_moves", "health_moves"]
    assert (record["throttle_event"], record["attempts"]) == ("refused", 0)
    assert record["throttle_moves"] == [_move(refused)] and record["health_moves"] == [_skip(skipped)]
    assert record["call_id"] == exc.call_id
    assert all(own is not copy for own, copy in zip(exc.health_moves, record["health_moves"]))
    exc.health_moves[0]["until"] = -1.0  # a change to the raised refusal's move leaves the record's as written
    assert record["health_moves"] == [_skip(skipped)]


@ENTRIES
def test_a_refusal_with_no_health_rule_keeps_an_empty_tuple_and_the_v1_1102_record(entry):
    ex, opened, monitor = _skipped("limiter")
    with pytest.raises(RateLimited) as raised:
        _run(ex, entry, "dict")
    assert raised.value.health_moves == ()
    [record] = monitor.records
    assert list(record) == [key for key in V1_814_KEYS if key != "policy"] and "health_moves" not in record


def _rule_executor(limiter, script):
    log, counter = Log(), itertools.count()
    provider = FakeProvider(dict(script))
    executor = Executor(workflow_router(), provider, monitor=log, clock=lambda: 0.0, now=lambda: TS,
                        id_factory=lambda: f"id{next(counter)}", rate_limiter=limiter, open_after_errors=1)
    return executor, provider, log


def _run_wf(executor):
    return executor.call_workflow(executor.router.select_workflow(WF, "cost_effective"), STEP_MESSAGES)


def test_a_refusal_under_a_rule_with_no_skip_keeps_an_empty_tuple_and_the_v1_1102_record():
    limiter = _limiter({"f/small": {"rpm_limit": 1}, "f/large": {"rpm_limit": 1}})
    limiter.reserve("f/large", 0)
    executor, provider, log = _rule_executor(limiter, SCRIPT)
    with pytest.raises(RateLimited) as raised:
        _run_wf(executor)  # the extract step answers on f/small, the check step's f/large and f/small are refused
    assert raised.value.health_moves == () and raised.value.run.failed_step == "check"
    record = log.records[-1]
    assert list(record) == [key for key in V1_814_KEYS if key != "policy"] and "health_moves" not in record


ROUTE = {"skip, then refusal": ("f/large", "f/small"), "refusal, then skip": ("f/small", "f/large")}  # v1.1104


@pytest.mark.parametrize("limit, step, order", [(3, "check", "skip, then refusal"),
                                                (2, "extract", "refusal, then skip")])
def test_a_workflow_step_that_ends_on_a_refusal_after_a_skip_carries_it(limit, step, order):
    # the check step's route is f/large then f/small; a first run's f/large error opens it, f/small answering both
    # steps, so the second run's f/small has limit - 2 requests left in the window
    limiter = _limiter({"f/small": {"rpm_limit": limit}})
    executor, provider, log = _rule_executor(limiter, {"f/small": SCRIPT["f/small"], "f/large": _fail})
    first = _run_wf(executor)
    assert first.error is None and first.routes == (("extract", "f/small"), ("check", "f/small"))
    del provider.calls[:]
    del log.records[:]
    with pytest.raises(RateLimited) as raised:
        _run_wf(executor)
    exc = raised.value
    assert exc.run.failed_step == step and exc.decision.task == step and exc.model == "f/small"
    assert (exc.decision.primary, *exc.decision.fallbacks) == ROUTE[order]  # from v1.1104 (row HEALTH3c, nit 3)
    assert list(exc.health_moves) == [_skip("f/large")] and [dict(m) for m in exc.throttle_moves] == [
        {"entry": "f/small", "model": "f/small", "limit": "rpm_limit", "batch": False}]
    record = log.records[-1]
    assert (record["throttle_event"], record["task"], record["call_id"]) == ("refused", step, exc.call_id)
    assert list(record)[-2:] == ["throttle_moves", "health_moves"] and record["health_moves"] == [_skip("f/large")]
    assert [model for model, _ in provider.calls] == (["f/small"] if step == "check" else [])


# --- 8.1 v1.1103: the record's key ------------------------------------------------------------------------------

def test_the_code_list_ends_with_health_moves_and_the_table_lists_it_last():
    listed = monitor_module.THROTTLE_RECORD_KEYS
    assert [key for key, _ in listed] == V1_814_KEYS + ["health_moves"]
    assert listed[-1] == ("health_moves", ("array",))
    rows = table("Throttle records:")
    assert [(key, types) for key, types, _, _ in rows] == list(listed)
    assert [since for _, _, since, _ in rows] == ["v1.814"] * 9 + ["v1.1103"]
    assert rows[-1][3] == ("a throttle record of a call whose health rule skipped an open model in the call, before "
                           "it raised the refusal")  # restated at v1.1104 (row HEALTH3c, review iter-1085 nit 1)


# --- docstrings ---------------------------------------------------------------------------------------------------

def test_the_docstrings_name_the_skips_on_the_refusal():
    doc = " ".join(RateLimited.__doc__.split())
    assert doc.count("``health_moves``") == 1 and "7 v1.1103" in doc
    assert "``throttle_moves``" in doc and doc.count("``throttle_moves``") == 1  # v1.793's own pin holds
    call = " ".join(Executor.call.__doc__.split())
    assert "From v1.1103 its ``.health_moves`` holds each entry a health rule skipped in the call" in call
    assert "8.1 v1.1103" in Executor._throttled.__doc__


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

def _seven():
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring")].rstrip("\n").split("\n")


HEAD = ("- v1.1103 a skip kept on a closing `RateLimited` (row HEALTH3, iter 1078 probe, review iter-1078 nit 6; "
        "v1.792, v1.793, v1.814, v1.836 and v1.837): to v1.1102 ")


def test_design_7_holds_the_v1_1103_block_after_v1_1089s():
    lines = _seven()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.1103 ")]
    assert lines[at].startswith(HEAD)
    assert lines[at - 1].startswith("  - Tests (tests/test_executor_clock_v1_1089.py): ")
    assert lines[at + 5].startswith("- v1.1113 `.health_moves` set on a pair refusal (row HEALTH3f, ")  # from v1.1113
    assert lines[at + 9].startswith("- v1.1120 a skip kept on a closing `BudgetExceeded` (row HEALTH4, ")  # from v1.1120
    assert lines[at + 39].startswith("- v1.691 the depth in a hand-off's tags (row DEL3, ")  # lines[at + 5] to v1.1112, lines[at + 9] to v1.1119, lines[at + 17] to v1.1184, lines[at + 23] to v1.1185, lines[at + 29] to v1.1189, lines[at + 34] to v1.1190
    heads = ["  - The record: ", "  - Which readers and README lines change: none. ", "  - Not in this version: ",
             "  - Tests (tests/test_rate_limited_health_v1_1103.py): "]
    assert all(line.startswith(h) for line, h in zip(lines[at + 1:], heads))
    for words in ("From v1.1103 the `RateLimited` that route loop raises carries `.health_moves`, a tuple of a copy "
                  "of each skip of the call so far, in route order, as `{\"entry\", \"model\", \"until\"}`",
                  "set where the loop sets `.throttle_moves` (v1.793) and before its throttle record is written "
                  "(v1.814)", "Every other `RateLimited` keeps `()`, the value the class sets"):
        assert lines[at].count(words) == 1, words
    assert "only when the tuple is not empty (8.1 v1.1103)" in lines[at + 1]
    assert "The exception's message is unchanged" in lines[at + 1]
    assert "`THROTTLE_RECORD_KEYS` (model_routing/monitor.py) gains as its last" in lines[at + 2]
    assert "a downgrade move's `BudgetExceeded`" in lines[at + 3] and "(row HEALTH4)" in lines[at + 3]
    for line in lines[at:at + 5]:
        assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000
    assert sum(line.startswith("- v1.1103 ") for line in lines) == 1


def test_the_block_bounds_v1_837s_sentence_and_v1_1097s_taken_item_is_restated_in_place():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [sub] = [x for x in lines if x.startswith("  - v1.837 the health rule's edges (row T107, ")]  # its words kept
    assert sub.count("A skip is on the attempt records written after it and on an `AllModelsFailed` alone: ") == 1
    [lead] = [x for x in lines if x.startswith(HEAD)]
    assert lead.count("So v1.837's sentence that a skip is on the attempt records written after it and on an "
                      "`AllModelsFailed` alone, and that one after a call's last record before the last refusal's "
                      "`RateLimited` is on no record, throttle record or exception, holds for that `RateLimited` to "
                      "v1.1102 only. ") == 1
    [taken] = [x for x in lines if x.startswith("  - Taken, left to the provider or harness: ")]
    assert taken.count("and a health rule's on a closing `AllModelsFailed` (v1.836) and, from v1.1103, a closing "
                       "`RateLimited` and its throttle record, none of which that call reaches") == 1
    assert taken.count("so in such a call a health rule's skip beside a refusal is on that `RateLimited` and its "
                       "throttle record; ") == 1
    assert "is on no record and on neither exception; " not in taken
    assert taken.endswith("; restated at v1.1103, row HEALTH3, where it said such a skip is on no record and on "
                          "neither exception).")
    for x in (sub, taken):
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6_000


def test_design_8_1_holds_the_v1_1103_bullet_after_v1_878s():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1103 `health_moves` on a throttle record ")]
    assert lines[at - 1].startswith("- v1.878 deadline records (row DEADLINE1b2, 7 v1.878): ")
    assert lines[at + 1] == "" and lines[at + 2] == "Attempt records:"
    assert "with no skip the key is absent, so such a record keeps its v1.1102 bytes" in lines[at]
    assert lines[at].isascii() and len(lines[at].encode("utf-8")) <= 6_000


LINE = ("- v1.1103 (2026-12-24): spec, code and tests (7, 8.1, row HEALTH3, iter 1078 probe, review iter-1078 nit "
        "6). A `RateLimited` that `.call`'s route loop raises after a health rule skipped an entry carries "
        "`.health_moves`, `()` with none, and its throttle record a `health_moves` key after `throttle_moves` only "
        "after a skip, so a `.call`, a hand-off given no harness or a workflow step that ends on a refusal keeps the "
        "skip.")
CLAUSE = ("v1.1103, spec, code and tests: a `RateLimited` that `.call`'s route loop raises after a health rule "
          "skipped an entry carries `.health_moves`, and its throttle record a `health_moves` key after "
          "`throttle_moves`, so a `.call`, a hand-off given no harness or a workflow step that ends on a refusal keeps "
          "the skip (row HEALTH3)")


def test_the_changelog_holds_v1_1103_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1103_and_the_status_line_leads_with_it until v1.1104 (row HEALTH3c),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1103_and_its_clause_comes_second_in_the_status_line until v1.1107 (row CI38a),
    # whose clause made v1.1103's the line's last, and
    # test_the_changelog_holds_v1_1103_and_its_clause_ends_the_status_line until v1.1108 (row BUD1),
    # whose clause pushed v1.1103's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-102] == LINE
    assert line[-103].startswith("- v1.1102 (2026-12-23): ")
    assert line[-101].startswith("- v1.1104 (2026-12-24): ")  # from v1.1104 (row HEALTH3c)
    assert line[-100].startswith("- v1.1105 (2026-12-24): ")  # from v1.1105 (row HEALTH3d)
    assert line[-99].startswith("- v1.1106 (2026-12-24): ")  # from v1.1106 (row TASKN1)
    assert line[-98].startswith("- v1.1107 (2026-12-24): ")  # from v1.1107 (row CI38a)
    assert line[-97].startswith("- v1.1108 (2026-12-25): ")  # from v1.1108 (row BUD1)
    assert line[-96].startswith("- v1.1109 (2026-12-25): ")  # from v1.1109 (row BUD2)
    assert line[-95].startswith("- v1.1110 (2026-12-25): ")  # from v1.1110 (row TASKN2)
    assert line[-94].startswith("- v1.1111 (2026-12-25): ")  # from v1.1111 (row TASKN3)
    assert line[-93].startswith("- v1.1112 (2026-12-25): ")  # from v1.1112 (row TASKN2a)
    assert line[-92].startswith("- v1.1113 (2026-12-25): ")  # from v1.1113 (row HEALTH3f)
    assert line[-91].startswith("- v1.1114 (2026-12-25): ")  # from v1.1114 (row SLICE1)
    assert line[-90].startswith("- v1.1115 (2026-12-25): ")  # from v1.1115 (row SLICE2)
    assert line[-89].startswith("- v1.1116 (2026-12-25): ")  # from v1.1116 (row CI38c)
    assert line[-88].startswith("- v1.1117 (2026-12-25): ")  # from v1.1117 (row SLICE3)
    assert line[-87].startswith("- v1.1118 (2026-12-25): ")  # from v1.1118 (row SLICE4)
    assert line[-86].startswith("- v1.1119 (2026-12-25): ")  # from v1.1119 (row SCOPE2)
    assert line[-85].startswith("- v1.1120 (2026-12-25): ")  # from v1.1120 (row HEALTH4)
    assert line[-84].startswith("- v1.1121 (2026-12-25): ")  # from v1.1121 (row FAM1b)
    assert line[-83].startswith("- v1.1122 (2026-12-25): ")  # from v1.1122 (row POL3)
    assert line[-82].startswith("- v1.1123 (2026-12-25): ")  # from v1.1123 (row SHADOW1)
    assert line[-81].startswith("- v1.1124 (2026-12-25): ")  # from v1.1124 (row WF1)
    assert line[-80].startswith("- v1.1125 (2026-12-25): ")  # from v1.1125 (row PRIOR2)
    assert line[-79].startswith("- v1.1126 (2026-12-26): ")  # from v1.1126 (row PRIOR1)
    assert line[-78].startswith("- v1.1127 (2026-12-26): ")  # from v1.1127 (row CASC1)
    assert line[-77].startswith("- v1.1128 (2026-12-26): ")  # from v1.1128 (row SCOPE3)
    assert line[-76].startswith("- v1.1129 (2026-12-26): ")  # from v1.1129 (row CI38d)
    assert line[-75].startswith("- v1.1130 (2026-12-26): ")  # from v1.1130 (row CI38e)
    assert line[-74].startswith("- v1.1131 (2026-12-26): ")  # from v1.1131 (row BUD3)
    assert line[-73].startswith("- v1.1132 (2026-12-26): ")  # from v1.1132 (row STKEY2)
    assert line[-72].startswith("- v1.1133 (2026-12-26): ")  # from v1.1133 (row STKEY3)
    assert line[-71].startswith("- v1.1134 (2026-12-26): ")  # from v1.1134 (row BUD4)
    assert line[-70].startswith("- v1.1135 (2026-12-26): ")  # from v1.1135 (row TASK3)
    assert line[-69].startswith("- v1.1136 (2026-12-26): ")  # from v1.1136 (row TASK4)
    assert line[-68].startswith("- v1.1137 (2026-12-26): ")  # from v1.1137 (row JSON6)
    assert line[-67].startswith("- v1.1138 (2026-12-26): ")  # from v1.1138 (row BUDF1)
    assert line[-66].startswith("- v1.1139 (2026-12-26): ")  # from v1.1139 (row ITEMS1)
    assert line[-65].startswith("- v1.1140 (2026-12-26): ")  # from v1.1140 (row REPBY1)
    assert line[-64].startswith("- v1.1141 (2026-12-26): ")  # from v1.1141 (row CI38f)
    assert line[-63].startswith("- v1.1142 (2026-12-26): ")  # from v1.1142 (row CI38g)
    assert line[-62].startswith("- v1.1143 (2026-12-27): ")  # from v1.1143 (row OUTC1)
    assert line[-61].startswith("- v1.1144 (2026-12-27): ")  # from v1.1144 (row EST1)
    assert line[-60].startswith("- v1.1145 (2026-12-27): ")  # from v1.1145 (row EST1a)
    assert line[-59].startswith("- v1.1146 (2026-12-27): ")  # from v1.1146 (row SPLIT1)
    assert line[-58].startswith("- v1.1147 (2026-12-27): ")  # from v1.1147 (row CI38h)
    assert line[-57].startswith("- v1.1148 (2026-12-27): ")  # from v1.1148 (row CI38i)
    assert line[-56].startswith("- v1.1149 (2026-12-27): ")  # from v1.1149 (row SPLIT1a)
    assert line[-55].startswith("- v1.1150 (2026-12-27): ")  # from v1.1150 (row TASK5)
    assert line[-54].startswith("- v1.1151 (2026-12-28): ")  # from v1.1151 (row TASK5a)
    assert line[-53].startswith("- v1.1152 (2026-12-29): ")  # from v1.1152 (row RW2)
    assert line[-52].startswith("- v1.1153 (2026-12-29): ")  # from v1.1153 (row RW2a)
    assert line[-51].startswith("- v1.1154 (2026-12-29): ")  # from v1.1154 (row RW2b)
    assert line[-50].startswith("- v1.1155 (2026-12-29): ")  # from v1.1155 (row TIER1)
    assert line[-49].startswith("- v1.1156 (2026-12-29): ")  # from v1.1156 (row TASKTOK1)
    assert line[-48].startswith("- v1.1157 (2026-12-29): ")  # from v1.1157 (row DELEV1)
    assert line[-47].startswith("- v1.1158 (2026-12-29): ")  # from v1.1158 (row WIL1)
    assert line[-46].startswith("- v1.1159 (2026-12-29): ")  # from v1.1159 (row OUTC2)
    assert line[-45].startswith("- v1.1160 (2026-12-29): ")  # from v1.1160 (row EVTOK1)
    assert line[-44].startswith("- v1.1161 (2026-12-29): ")  # from v1.1161 (row STCNT1)
    assert line[-43].startswith("- v1.1162 (2026-12-29): ")  # from v1.1162 (row STCNT2)
    assert line[-42].startswith("- v1.1163 (2026-12-29): ")  # from v1.1163 (row STCNT3)
    assert line[-41].startswith("- v1.1164 (2026-12-29): ")  # from v1.1164 (row STTOK1)
    assert line[-40].startswith("- v1.1165 (2026-12-29): ")  # from v1.1165 (row STTOK2)
    assert line[-39].startswith("- v1.1166 (2026-12-29): ")  # from v1.1166 (row CALTOK1)
    assert line[-38].startswith("- v1.1167 (2026-12-29): ")  # from v1.1167 (row DELOVF1)
    assert line[-37].startswith("- v1.1168 (2026-12-29): ")  # from v1.1168 (row BRFST1)
    assert line[-36].startswith("- v1.1169 (2026-12-29): ")  # from v1.1169 (row PRTDIG1)
    assert line[-35].startswith("- v1.1170 (2026-12-30): ")  # from v1.1170 (row WFOVF1)
    assert line[-34].startswith("- v1.1171 (2026-12-30): ")  # from v1.1171 (row PROCOVF1)
    assert line[-33].startswith("- v1.1172 (2026-12-30): ")  # from v1.1172 (row DELOVF2)
    assert line[-32].startswith("- v1.1173 (2026-12-30): ")  # from v1.1173 (row DELOVF3)
    assert line[-31].startswith("- v1.1174 (2026-12-30): ")  # from v1.1174 (row DELOVF4)
    assert line[-30].startswith("- v1.1175 (2026-12-30): ")  # from v1.1175 (row PAIRC1)
    assert line[-29].startswith("- v1.1176 (2026-12-30): ")  # from v1.1176 (row EST2)
    assert line[-28].startswith("- v1.1177 (2026-12-30): ")  # from v1.1177 (row OVF1)
    assert line[-27].startswith("- v1.1178 (2026-12-30): ")  # from v1.1178 (row SHOWN2)
    assert line[-26].startswith("- v1.1179 (2026-12-31): ")  # from v1.1179 (row SHOWN3)
    assert line[-25].startswith("- v1.1180 (2026-12-31): ")  # from v1.1180 (row SHOWN4)
    assert line[-24].startswith("- v1.1181 (2026-12-31): ")  # from v1.1181 (row SHOWN11)
    assert line[-23].startswith("- v1.1182 (2026-12-31): ")  # from v1.1182 (row SHOWN12)
    assert line[-22].startswith("- v1.1183 (2026-12-31): ")  # from v1.1183 (row SHOWN13)
    assert line[-21].startswith("- v1.1184 (2026-12-31): ")  # from v1.1184 (row RW3)
    assert line[-20].startswith("- v1.1185 (2026-12-31): ")  # from v1.1185 (row COMPTOK1)
    assert line[-19].startswith("- v1.1186 (2026-12-31): ")  # from v1.1186 (row PAIRTOK1)
    assert line[-18].startswith("- v1.1187 (2026-12-31): ")  # from v1.1187 (row COMPTOK2)
    assert line[-17].startswith("- v1.1188 (2027-01-01): ")  # from v1.1188 (row PAIRTOK4)
    assert line[-16].startswith("- v1.1189 (2027-01-01): ")  # from v1.1189 (row PROV1)
    assert line[-15].startswith("- v1.1190 (2027-01-01): ")  # from v1.1190 (row IDX1)
    assert line[-14].startswith("- v1.1191 (2027-01-01): ")  # from v1.1191 (row IDX2)
    assert line[-13].startswith("- v1.1192 (2027-01-01): ")  # from v1.1192 (row IDX3)
    assert line[-12].startswith("- v1.1193 (2027-01-01): ")  # from v1.1193 (row REG2)
    assert line[-11].startswith("- v1.1194 (2027-01-01): ")  # from v1.1194 (row EXCL2)
    assert line[-10].startswith("- v1.1195 (2027-01-01): ")  # from v1.1195 (row RL1)
    assert line[-9].startswith("- v1.1196 (2027-01-01): ")  # from v1.1196 (row WFSTEP1)
    assert line[-8].startswith("- v1.1197 (2027-01-01): ")  # from v1.1197 (row PROMEX1)
    assert line[-7].startswith("- v1.1198 (2027-01-02): ")  # from v1.1198 (row PROMCOMB1)
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")  # from v1.1199 (row RL2)
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1103 ") for x in line) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row HEALTH3c); v1.1103, " not in status and CLAUSE not in status  # from v1.1108 (row BUD1), whose clause pushed v1.1103's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row CAL3c)" not in status and "; v1.1098, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1099, " not in status and "(row FAMEX1)" not in status  # from v1.1104 (row HEALTH3c)
    assert "; v1.1100, " not in status and "(row FAM1)" not in status  # from v1.1105 (row HEALTH3d)
    assert "; v1.1101, " not in status and "(row CAL3d)" not in status  # from v1.1106 (row TASKN1)
    assert "; v1.1102, " not in status and "(row STKEY1a)" not in status  # from v1.1107 (row CI38a)
    assert "; v1.1103, " not in status and "(row HEALTH3)" not in status  # from v1.1108 (row BUD1)
    assert "; v1.1104, " not in status and "(row HEALTH3c)" not in status  # from v1.1109 (row BUD2)
    assert "; v1.1105, " not in status and "(row HEALTH3d)" not in status  # from v1.1110 (row TASKN2)
    assert "; v1.1106, " not in status and "(row TASKN1)" not in status  # from v1.1111 (row TASKN3)
    assert "; v1.1107, " not in status and "(row CI38a)" not in status  # from v1.1112 (row TASKN2a)
    assert "; v1.1108, " not in status and "(row BUD1)" not in status  # from v1.1113 (row HEALTH3f)
    assert "; v1.1109, " not in status and "(row BUD2)" not in status  # from v1.1114 (row SLICE1)
    assert "; v1.1110, " not in status and "(row TASKN2)" not in status  # from v1.1115 (row SLICE2)
    assert "; v1.1111, " not in status and "(row TASKN3)" not in status  # from v1.1116 (row CI38c)
    assert "; v1.1112, " not in status and "(row TASKN2a)" not in status  # from v1.1117 (row SLICE3)
    assert "; v1.1113, " not in status and "(row HEALTH3f)" not in status  # from v1.1118 (row SLICE4)
    assert "; v1.1114, " not in status and "(row SLICE1)" not in status  # from v1.1119 (row SCOPE2)
    assert "; v1.1115, " not in status and "(row SLICE2)" not in status  # from v1.1120 (row HEALTH4)
    assert "; v1.1116, " not in status and "(row CI38c)" not in status  # from v1.1121 (row FAM1b)
    assert "; v1.1117, " not in status and "(row SLICE3)" not in status  # from v1.1122 (row POL3)
    assert "; v1.1118, " not in status and "(row SLICE4)" not in status  # from v1.1123 (row SHADOW1)
    assert "; v1.1119, " not in status and "(row SCOPE2)" not in status  # from v1.1124 (row WF1)
    assert "; v1.1120, " not in status and "(row HEALTH4)" not in status  # from v1.1125 (row PRIOR2)
    assert "; v1.1121, " not in status and "(row FAM1b)" not in status  # from v1.1126 (row PRIOR1)
    assert "; v1.1122, " not in status and "(row POL3)" not in status  # from v1.1127 (row CASC1)
    assert "; v1.1123, " not in status and "(row SHADOW1)" not in status  # from v1.1128 (row SCOPE3)
    assert "; v1.1124, " not in status and "(row WF1)" not in status  # from v1.1129 (row CI38d)
    assert "; v1.1125, " not in status and "(row PRIOR2)" not in status  # from v1.1130 (row CI38e)
    assert "; v1.1126, " not in status and "(row PRIOR1)" not in status  # from v1.1131 (row BUD3)
    assert "; v1.1127, " not in status and "(row CASC1)" not in status  # from v1.1132 (row STKEY2)
    assert "; v1.1128, " not in status and "(row SCOPE3)" not in status  # from v1.1133 (row STKEY3)
    assert "; v1.1129, " not in status and "(row CI38d)" not in status  # from v1.1134 (row BUD4)
    assert "; v1.1130, " not in status and "(row CI38e)" not in status  # from v1.1135 (row TASK3)
    assert "; v1.1131, " not in status and "(row BUD3)" not in status  # from v1.1136 (row TASK4)
    assert "; v1.1132, " not in status and "(row STKEY2)" not in status  # from v1.1137 (row JSON6)
    assert "; v1.1133, " not in status and "(row STKEY3)" not in status  # from v1.1138 (row BUDF1)
    assert "; v1.1134, " not in status and "(row BUD4)" not in status  # from v1.1139 (row ITEMS1)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
    assert "; v1.1140, " not in status and "(row REPBY1)" not in status  # from v1.1145 (row EST1a)
    assert "; v1.1141, " not in status and "(row CI38f)" not in status  # from v1.1146 (row SPLIT1)
    assert "; v1.1142, " not in status and "(row CI38g)" not in status  # from v1.1147 (row CI38h)
    assert "; v1.1143, " not in status and "(row OUTC1)" not in status  # from v1.1148 (row CI38i)
    assert "; v1.1144, " not in status and "(row EST1)" not in status  # from v1.1149 (row SPLIT1a)
    assert "; v1.1145, " not in status and "(row EST1a)" not in status  # from v1.1150 (row TASK5)
    assert "; v1.1146, " not in status and "(row SPLIT1)" not in status  # from v1.1151 (row TASK5a)
    assert "; v1.1147, " not in status and "(row CI38h)" not in status  # from v1.1152 (row RW2)
    assert "; v1.1148, " not in status and "(row CI38i)" not in status  # from v1.1153 (row RW2a)
    assert "; v1.1149, " not in status and "(row SPLIT1a)" not in status  # from v1.1154 (row RW2b)
    assert "; v1.1150, " not in status and "(row TASK5)" not in status  # from v1.1155 (row TIER1)
    assert "; v1.1151, " not in status and "(row TASK5a)" not in status  # from v1.1156 (row TASKTOK1)
    assert "; v1.1152, " not in status and "(row RW2)" not in status  # from v1.1157 (row DELEV1)
    assert "; v1.1153, " not in status and "(row RW2a)" not in status  # from v1.1158 (row WIL1)
    assert "; v1.1154, " not in status and "(row RW2b)" not in status  # from v1.1159 (row OUTC2)
    assert "; v1.1155, " not in status and "(row TIER1)" not in status  # from v1.1160 (row EVTOK1)
    assert "; v1.1156, " not in status and "(row TASKTOK1)" not in status  # from v1.1161 (row STCNT1)
    assert "; v1.1157, " not in status and "(row DELEV1)" not in status  # from v1.1162 (row STCNT2)
    assert "; v1.1158, " not in status and "(row WIL1)" not in status  # from v1.1163 (row STCNT3)
    assert "; v1.1159, " not in status and "(row OUTC2)" not in status  # from v1.1164 (row STTOK1)
    assert "; v1.1160, " not in status and "(row EVTOK1)" not in status  # from v1.1165 (row STTOK2)
    assert "; v1.1161, " not in status and "(row STCNT1)" not in status  # from v1.1166 (row CALTOK1)
    assert "; v1.1162, " not in status and "(row STCNT2)" not in status  # from v1.1167 (row DELOVF1)
    assert "; v1.1163, " not in status and "(row STCNT3)" not in status  # from v1.1168 (row BRFST1)
    assert "; v1.1164, " not in status and "(row STTOK1)" not in status  # from v1.1169 (row PRTDIG1)
    assert "; v1.1165, " not in status and "(row STTOK2)" not in status  # from v1.1170 (row WFOVF1)
    assert "; v1.1166, " not in status and "(row CALTOK1)" not in status  # from v1.1171 (row PROCOVF1)
    assert "; v1.1167, " not in status and "(row DELOVF1)" not in status  # from v1.1172 (row DELOVF2)
    assert "; v1.1168, " not in status and "(row BRFST1)" not in status  # from v1.1173 (row DELOVF3)
    assert "; v1.1169, " not in status and "(row PRTDIG1)" not in status  # from v1.1174 (row DELOVF4)
    assert "; v1.1170, " not in status and "(row WFOVF1)" not in status  # from v1.1175 (row PAIRC1)
    assert "; v1.1171, " not in status and "(row PROCOVF1)" not in status  # from v1.1176 (row EST2)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
    assert "; v1.1182, " not in status and "(row SHOWN12)" not in status  # from v1.1187 (row COMPTOK2)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
    assert "; v1.1185, " not in status and "(row COMPTOK1)" not in status  # from v1.1190 (row IDX1)
    assert "; v1.1186, " not in status and "(row PAIRTOK1)" not in status  # from v1.1191 (row IDX2)
    assert "; v1.1187, " not in status and "(row COMPTOK2)" not in status  # from v1.1192 (row IDX3)
    assert "; v1.1188, " not in status and "(row PAIRTOK4)" not in status  # from v1.1193 (row REG2)
    assert "; v1.1189, " not in status and "(row PROV1)" not in status  # from v1.1194 (row EXCL2)
    assert "; v1.1190, " not in status and "(row IDX1)" not in status  # from v1.1195 (row RL1)
    assert "; v1.1191, " not in status and "(row IDX2)" not in status  # from v1.1196 (row WFSTEP1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and not any(d in status for d in NO_DASH)
    assert len(status.encode("utf-8")) <= 6000


# --- From row HEALTH3a: a refusal a caller's own limiter builds, on the pair path -------------------------------

class _Refusal(RateLimited):
    """A refusal class of a caller's own limiter that builds each one with `RateLimited`'s constructor (4.6 v1.873)."""

    def __init__(self, model):
        super().__init__(model, "rpm_limit", False, 1, 1.0)


class _CallersLimiter:
    """A limiter of the caller's own (4.6 v1.873): the three methods, each pair refused with a new refusal."""

    def __init__(self, build):
        self.build, self.raised = build, []

    def reserve(self, model, tokens, *, batch):
        raise AssertionError("a pair reserves both its sides in one reserve_all (7 v1.816)")

    def reserve_all(self, reservations, *, batch):
        self.raised.append(self.build(reservations[0][0]))
        raise self.raised[-1]

    def close(self, model, seconds):
        raise AssertionError("no provider call is made")


@pytest.mark.parametrize("rule", [None, 1], ids=["no rule", "a rule"])
@pytest.mark.parametrize("build", [lambda model: RateLimited(model, "rpm_limit", False, 1, 1.0), _Refusal],
                         ids=["RateLimited", "subclass"])
@pytest.mark.parametrize("path", ["call_pair", "call_delegated"])
def test_a_pair_refusal_built_with_the_constructor_keeps_an_empty_tuple_and_the_v1_1102_record(path, build, rule):
    limiter, log, counter = _CallersLimiter(build), Log(), itertools.count()
    executor = Executor(pair_router(solo=path == "call_pair"), FakeProvider({}), monitor=log, clock=lambda: 0.0,
                        now=lambda: TS, id_factory=lambda: f"id{next(counter)}", rate_limiter=limiter,
                        open_after_errors=rule)
    with pytest.raises(RateLimited) as raised:
        if path == "call_pair":
            executor.call_pair("t", PAIR_ROOTS, PAIR_LEAVES, PAIR_MESSAGES, harness([]))
        else:
            executor.call_delegated(decide(), PAIR_BRIEF, harness=harness([]))
    exc = raised.value
    assert exc is limiter.raised[-1] and len(limiter.raised) == len(exc.throttle_moves) == 3  # a new one each pair
    assert exc.health_moves == () and exc.attempts == ()
    [record] = log.records  # the throttle record, the call's only one, since no pair was admitted
    assert list(record) == [key for key in V1_814_KEYS if key != "policy"] and "health_moves" not in record
    assert (record["throttle_event"], record["attempts"], record["call_id"]) == ("refused", 0, "id0") == (
        "refused", 0, exc.call_id)
    assert record["throttle_moves"] == [{"entry": move["entry"], "model": refusal.model, "limit": "rpm_limit",
                                         "batch": False} for move, refusal in zip(exc.throttle_moves, limiter.raised)]


def test_the_contract_has_a_callers_limiter_build_each_refusal_with_the_constructor_whose_tuple_pairs_keep():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [contract] = [x for x in lines if x.startswith("  - v1.873 a limiter of the caller's own (row BUDGET7, part "
                                                   "BUDGET7a; 7 v1.873): ")]  # 4.6's, not 7's
    assert contract.count("a refusal raises `RateLimited` (above), a new one for each refusal, which a limiter of "
                          "the caller's own builds with that constructor (restated at v1.874, row T126)") == 1
    assert contract.count("the constructor's None and `()` until a call sets them") == 1
    # from v1.1105 (row HEALTH3d, review iter-1086 should-fix 3) the contract said the pair path relied on it, and
    # from v1.1113 (row HEALTH3f) it says the pair loop sets it
    assert contract.count("`.call`'s route loop sets `.health_moves` to the call's skips (7 v1.1103) and, from "
                          "v1.1113, the pair loop of `.call_pair` and of a hand-off given a `harness` sets it to "
                          "`()`") == 1
    [lead] = [x for x in lines if x.startswith(HEAD)]
    assert lead.count("Every other `RateLimited` keeps `()`, the value the class sets: one `.call_pair` raises, "
                      "which the health rule does not reach (v1.836), one a hand-off given a `harness` raises") == 1


# --- row HEALTH3b (review iter-1085 should-fix 2): a cascade leg's or a handle call's move -------------------------

UNTIL = pytest.mark.parametrize("trial, until", [(False, 10.0), (True, None)])


def _leg_executor(trial, script=None, open_for_s=10.0):
    """A cascade executor whose f/c is open after one error: a first call's f/c error hands up onto f/s, which answers
    and so uses f/s's one request a minute. With ``trial`` the opening has ended and another call holds f/c's trial
    (DESIGN 7 v1.840), so a move on f/c has a null ``until``."""
    limiter = RateLimiter({"f/s": {"rpm_limit": 1}}, clock=lambda: 0.0)
    ex, provider, log, clock = health_executor(script or {"f/c": _down, "f/s": _ok, "f/p": _ok},
                                               router=cascade_router(), open_after_errors=1, open_for_s=open_for_s,
                                               rate_limiter=limiter)
    assert _cascade_call(ex, False).model == "f/s" and _called(provider) == ["f/c", "f/s"]
    if trial:
        clock.now = open_for_s
        ex._trials["f/c"] = object()
    del provider.calls[:]
    del log.records[:]
    return ex, provider, log


@UNTIL
@pytest.mark.parametrize("flavor, order", [("cost_effective", (CID, "f/s")), ("cost_blind", ("f/s", CID))])
def test_an_open_cheap_leg_that_hands_up_onto_a_refused_strong_leg_is_on_the_refusal_and_its_record(flavor, order,
                                                                                                    trial, until):
    # with f/p excluded the route is (the cascade, f/s) under cost_effective, (f/s, the cascade) under cost_blind:
    # the open f/c hands up with no call, and the strong leg and the plain f/s are each refused, so no entry is
    # skipped whole and the leg's move is the call's only one
    ex, provider, log = _leg_executor(trial)
    with pytest.raises(RateLimited) as raised:
        ex.call("t", HEALTH_MESSAGES, flavor, signals=_sig(False), prompt_tokens=1000, exclude_models=["f/p"])
    exc = raised.value
    assert (exc.decision.primary, *exc.decision.fallbacks) == order
    assert (exc.model, exc.attempts, provider.calls) == ("f/s", (), [])
    assert [(m["entry"], m["model"]) for m in exc.throttle_moves] == [(entry, "f/s") for entry in order]
    move = {"entry": CID, "model": "f/c", "until": until}
    assert list(exc.health_moves) == [move]
    [record] = log.records  # the throttle record, the call's only one
    assert list(record)[-3:] == ["attempts", "throttle_moves", "health_moves"]
    assert (record["throttle_event"], record["call_id"], record["health_moves"]) == ("refused", exc.call_id, [move])


def test_a_legs_move_and_a_later_whole_skip_are_on_the_refusal_in_route_order():
    # the route is (the cascade, f/p, f/s): the open f/c hands up onto f/s, refused; the first call's f/p errors,
    # which opens it, so the second call skips it whole; each call ends on the plain f/s entry's refusal
    ex, provider, log = _leg_executor(False, {"f/c": _down, "f/s": _ok, "f/p": _down}, open_for_s=60.0)
    leg, plain = {"entry": CID, "model": "f/c", "until": 60.0}, {"entry": "f/p", "model": "f/p", "until": 60.0}
    for called, moves in ((["f/p"], [leg]), ([], [leg, plain])):
        del provider.calls[:]
        del log.records[:]
        with pytest.raises(RateLimited) as raised:
            _cascade_call(ex, False)
        exc = raised.value
        assert (exc.model, _called(provider)) == ("f/s", called)
        assert list(exc.health_moves) == moves
        assert (log.records[-1]["throttle_event"], log.records[-1]["health_moves"]) == ("refused", moves)


@UNTIL
def test_a_handle_call_on_an_open_model_before_a_refused_entry_is_on_the_refusal_and_its_record(trial, until):
    # the route is (the procedure, f/b); fn lets the handle call's ProviderError out, so the run ends error: a first
    # call's error opens f/m and f/b answers, using its one request a minute, so the second call's f/b is refused
    procedures = [_proc(lambda value, call: ProcedureResult(call(SMALL)), max_model_calls=1)]
    limiter = RateLimiter({"f/b": {"rpm_limit": 1}}, clock=lambda: 0.0)
    ex, provider, log, clock = health_executor({"f/m": _down, "f/b": _ok}, router=procedure_router(),
                                               open_after_errors=1, open_for_s=10.0, rate_limiter=limiter)
    assert ex.call("t", HEALTH_MESSAGES, procedures=procedures, prompt_tokens=1000).model == "f/b"
    assert _called(provider) == ["f/m", "f/b"]
    if trial:
        clock.now = 10.0
        ex._trials["f/m"] = object()
    del provider.calls[:]
    del log.records[:]
    with pytest.raises(RateLimited) as raised:
        ex.call("t", HEALTH_MESSAGES, procedures=procedures, prompt_tokens=1000)
    exc = raised.value
    assert (exc.model, provider.calls, [(a.model, a.outcome) for a in exc.attempts]) == ("f/b", [], [(PID, "error")])
    move = {"entry": PID, "model": "f/m", "until": until}
    assert list(exc.health_moves) == [move] and [dict(m) for m in exc.throttle_moves] == [_move("f/b")]
    closing, record = log.records  # the procedure's closing record, after the move, then the throttle record
    assert (closing["model"], closing["health_moves"]) == (PID, [move])
    assert (record["throttle_event"], record["call_id"], record["health_moves"]) == ("refused", exc.call_id, [move])


def test_a_workflow_steps_open_cheap_leg_that_hands_up_onto_a_refused_strong_leg_is_on_the_refusal():
    # extract pinned to f/large uses its one request a minute; check pinned to the cascade f/small > f/large, whose
    # f/small a pinned first call opened, so the cheap leg hands up with no call onto f/large, refused
    limiter = _limiter({"f/large": {"rpm_limit": 1}})
    log, counter = Log(), itertools.count()
    provider = FakeProvider({"f/small": _fail, "f/large": SCRIPT["f/large"]})
    executor = Executor(workflow_router(cascades=(CASCADE,), max_fallbacks=0), provider, monitor=log,
                        clock=lambda: 0.0, now=lambda: TS, id_factory=lambda: f"id{next(counter)}",
                        rate_limiter=limiter, open_after_errors=1)
    with pytest.raises(AllModelsFailed):
        executor.call("extract", STEP_MESSAGES["extract"], pin_route="f/small", pinned_by="test", allow_below_bar=True)
    del provider.calls[:]
    del log.records[:]
    routes = (("extract", "f/large"), ("check", CASCADE_ID))
    with pytest.raises(RateLimited) as raised:
        executor.call_workflow(_pinned(executor, routes), STEP_MESSAGES, signals={"sig": lambda text: False})
    exc = raised.value
    assert (exc.run.failed_step, exc.model, exc.attempts) == ("check", "f/large", ())
    assert [model for model, _ in provider.calls] == ["f/large"]  # the extract step's call alone
    move = {"entry": CASCADE_ID, "model": "f/small", "until": 60.0}
    assert list(exc.health_moves) == [move]
    answered, record = log.records
    assert (answered["model"], "health_moves" in answered) == ("f/large", False)
    assert (record["throttle_event"], record["call_id"], record["health_moves"]) == ("refused", exc.call_id, [move])
