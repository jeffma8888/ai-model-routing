"""Row T138 (SCOUT iter 820, tests only, no version): the deadline counts read a cut hand-off and a cut workflow step.

v1.893 (row DEADLINE3) and v1.896 (row DEADLINE5) made `.call_delegated` and `.call_workflow` write the deadline
record a cut `.call` writes (DESIGN 7 v1.878), and `report(..., deadline_cut=True)` (8.3 v1.892) and the CLI's
`deadline_cut_calls by task:` line (10 v1.894) are the counts an operator reads to tell whether a deadline is too
tight, but tests/test_report_deadline_cut.py and tests/test_report_deadline_cut_line.py read only `.call`'s records.
Here one `Monitor` writing one JSONL file takes the records of two executors: a hand-off of task `o` cut after its
first entry, a hand-off of `o` answered, and a run of the `intake` workflow whose second step, `check`, is cut after
its first step, `extract`, answered. Each count is computed by hand in a comment.
"""

import pytest

from model_routing import AllModelsFailed, Executor, FakeProvider, Monitor, load_records, report
from test_delegated_rate_limits import B_COST, BRIEF, _decision as hand_off_decision, _router as hand_off_router
from test_executor_deadline import _slow
from test_executor_deadline_workflow import _answer, _decision as workflow_decision
from test_executor_health import Clock, _down, _ok
from test_report_deadline_cut import by_group, clean, cli, write, zeros
from test_workflow_rate_limits import MESSAGES, TS, _router as workflow_router

# check sorts before o, though `report` gives o's row first by its cost (0.006 against check's 0.0); extract cut none
LINE = "deadline_cut_calls by task: check 1, o 1\n"


def run_both(hand_monitor, flow_monitor):
    """The hand-off executor's two calls to ``hand_monitor``, then the workflow executor's run to ``flow_monitor``."""
    clock, ids = Clock(), iter(f"h{i}" for i in range(10))
    hand = Executor(hand_off_router(), FakeProvider({"f/a": _slow(clock, 5.0, _down), "f/b": _ok}),
                    monitor=hand_monitor, clock=clock, now=lambda: TS, id_factory=lambda: next(ids),
                    random=lambda: 0.0)
    with pytest.raises(AllModelsFailed) as raised:  # h0: f/a fails at 5 s, past the 3 s deadline, so f/b is cut
        hand.call_delegated(hand_off_decision(hand), BRIEF, deadline_s=3.0)
    assert raised.value.deadline_cut == ("f/b",)
    assert hand.call_delegated(hand_off_decision(hand), BRIEF).model == "f/b"  # h1, no deadline: f/a fails, f/b answers
    clock, ids = Clock(), iter(f"w{i}" for i in range(10))
    flow = Executor(workflow_router(), FakeProvider({"f/small": _slow(clock, 5.0, _answer("E")),
                                                     "f/large": _answer("C")}),
                    monitor=flow_monitor, clock=clock, now=lambda: TS, id_factory=lambda: next(ids))
    run = flow.call_workflow(workflow_decision(flow), MESSAGES, deadline_s=3.0)
    # w0 is the run; w1, extract, answers on f/small at 5 s, past 3, so w2, check, starts neither of its entries
    assert (run.failed_step, run.error.deadline_cut) == ("check", ("f/large", "f/small"))
    assert [result.text for result in run.results] == ["E"]


@pytest.fixture
def logged(tmp_path):
    monitor = Monitor(tmp_path / "service.jsonl")
    run_both(monitor, monitor)
    return monitor.path, monitor.records


def test_the_monitor_and_its_file_hold_each_path_s_attempts_and_its_one_deadline_record(logged):
    path, records = logged
    assert load_records(path) == records
    assert [(r["call_id"], r["task"], r.get("model"), r.get("outcome") or r.get("deadline_event"), r.get("final"))
            for r in records] == [
        ("h0", "o", "f/a", "error", False), ("h0", "o", None, "cut", None),
        ("h1", "o", "f/a", "error", False), ("h1", "o", "f/b", "ok", True),
        ("w1", "extract", "f/small", "ok", True), ("w2", "check", None, "cut", None)]
    cuts = [r for r in records if "deadline_event" in r]
    assert [(r["tags"], r["deadline_cut"], r["elapsed_s"]) for r in cuts] == [
        ({"delegated": "true", "parent": "f/b"}, ["f/b"], 5.0),
        ({"workflow": "intake", "workflow_run": "w0"}, ["f/large", "f/small"], 5.0)]


def test_by_task_each_cut_task_counts_its_one_cut_call_and_the_answered_step_counts_none(logged):
    path, records = logged
    rows = report(records, by="task", deadline_cut=True)
    assert [row["group"] for row in rows] == ["o", "extract", "check"]  # by descending cost: 0.006, 0.00026, 0.0
    o, extract, check = rows
    # o: h0's f/a error before its cut, h1's f/a error and f/b answer, so 3 attempts, 1 ok, 2 errors, 1 call with a
    # final record (h1, answered) and 1 cut call (h0)
    assert (o["attempts"], o["ok"], o["errors"], o["calls"], o["failed_calls"]) == (3, 1, 2, 1, 0)
    assert o["deadline_cut_calls"] == 1
    # h1 ends on its second entry, so 1 fallback call of 1 call; h0 moved past f/a too but wrote no final record, so a
    # cut call is no fallback call (review iter-821 nit 1)
    assert (o["fallback_calls"], o["fallback_rate"]) == (1, 1.0)
    assert o["cost_usd"] == B_COST  # f/b once: 1,000 x 3.0 + 200 x 15.0 per 1M, 0.006; an error costs nothing
    # extract: w1's one f/small answer and no deadline record, so 0 cut calls
    assert (extract["attempts"], extract["ok"], extract["errors"], extract["calls"], extract["failed_calls"]) == (
        1, 1, 0, 1, 0)  # failed_calls named as o's is (review iter-821 nit 2)
    assert extract["deadline_cut_calls"] == 0
    assert extract["cost_usd"] == 0.00026  # 1,000 x 0.2 + 100 x 0.6 per 1M
    # check: w2 cut before its first entry wrote no attempt record, so a row of zeros beside its 1 cut call
    assert check == dict(zeros("check"), deadline_cut_calls=1)
    # calls plus cut calls over the rows are the four calls that wrote a final or a deadline record: h0, h1, w1, w2
    assert sum(row["calls"] + row["deadline_cut_calls"] for row in rows) == 4
    # without the keyword the deadline records are dropped and check, with no attempt record, has no row
    assert report(records, by="task") == report(clean(records), by="task")
    assert [row["group"] for row in report(records, by="task")] == ["o", "extract"]


@pytest.mark.parametrize("by, expected", [
    ("tag:workflow", {"intake": 1, "(none)": 1}),  # w2 under the run's tag; h0's tags hold no workflow
    ("tag:workflow_run", {"w0": 1, "(none)": 1}),
    ("tag:delegated", {"true": 1, "(none)": 1}),  # h0 under the hand-off's tag; w2's tags hold no delegated
    ("tag:parent", {"f/b": 1, "(none)": 1}),
    ("flavor", {"cost_effective": 2}),  # h0 and w2 both
    ("policy", {"(none)": 2}),  # neither was given a policy
])
def test_by_another_key_each_path_s_cut_counts_where_its_record_puts_it(logged, by, expected):
    path, records = logged
    rows = report(records, by=by, deadline_cut=True)
    assert {row["group"]: row["deadline_cut_calls"] for row in rows} == expected
    plain = by_group(report(records, by=by))
    assert set(plain) == set(expected)  # each group also holds an attempt record: h0 and h1's, or w1's
    for row in rows:  # every other key keeps its value
        assert {key: value for key, value in row.items() if key != "deadline_cut_calls"} == plain[row["group"]]


@pytest.mark.parametrize("extra", [[], ["--by", "task"], ["--by", "family"]])
def test_the_cli_line_names_each_cut_task_once_in_sorted_order(logged, tmp_path, extra):
    path, records = logged
    code, out, err = cli(["report", "--log", str(path)] + extra)
    plain = cli(["report", "--log", write(tmp_path / "clean.jsonl", clean(records))] + extra)
    assert (code, err) == (0, "") and plain[0] == 0 and plain[2] == ""
    assert out == plain[1] + LINE and "deadline" not in plain[1]
    assert out.count("deadline_cut_calls") == 1


def test_a_monitor_per_executor_gives_the_line_one_monitor_gives(tmp_path):
    hand, flow = Monitor(tmp_path / "hand.jsonl"), Monitor(tmp_path / "flow.jsonl")
    run_both(hand, flow)
    assert [r["call_id"] for r in hand.records] == ["h0", "h0", "h1", "h1"]
    assert [r["call_id"] for r in flow.records] == ["w1", "w2"]
    one = write(tmp_path / "one.jsonl", hand.records + flow.records)
    both = cli(["report", "--log", str(hand.path), "--log", str(flow.path)])
    assert both == cli(["report", "--log", one])
    assert (both[0], both[2]) == (0, "") and both[1].endswith("\n" + LINE)
