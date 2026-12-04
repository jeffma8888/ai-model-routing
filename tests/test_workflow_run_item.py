"""DESIGN 7 v1.744 (row CHAIN4c, the second part of row CHAIN4): `WorkflowRun.run_line` writes the run's item.

From v1.743 (4.8, row CHAIN4a) a run line may carry an `item`, which counts as a line without one counts, and
`pair_workflow_outcomes` pairs two combinations on it. `run_line(correct, *, item=None)` writes that key as the
line's last one, so a caller of `Executor.call_workflow` no longer adds it by hand, and a line without it keeps
its v1.743 bytes. Every cost is worked by hand from the two prices below. Committed red ahead of the code: each
test that passes an `item` fails on v1.743, whose `run_line` takes none.
"""

import inspect
import itertools
import json
import re
from pathlib import Path

import pytest

import model_routing
from model_routing import (Completion, Executor, FakeProvider, Model, Monitor, Registry, Router, Task, Workflow,
                           WorkflowRun, calibrate_from_results)

ROOT = Path(__file__).resolve().parents[1]
TS = "2026-11-30T00:00:00Z"
PRICES = {"f/small": (0.2, 0.6), "f/large": (5.0, 15.0)}
STEPS = ("extract", "check")
WF = Workflow("intake", list(STEPS), 0.5)
WORKFLOWS = {"intake": WF}
PICK = (("extract", "f/small"), ("check", "f/large"))   # cheapest admitted: 35 of 40 at 0.01
BEST = (("extract", "f/large"), ("check", "f/large"))   # highest bound: 40 of 40 at 0.05
MESSAGES = {"extract": [{"role": "user", "content": "pull the fields"}],
            "check": [{"role": "user", "content": "check the fields"}]}
# extract on f/small: (1000 * 0.2 + 100 * 0.6) / 1e6 = 0.00026; check on f/large: (2000 * 5 + 300 * 15) / 1e6 =
# 0.0145; so a PICK run costs 0.01476 and a BEST run 0.029
SCRIPT = {"f/small": lambda messages: Completion("E", 1000, 100),
          "f/large": lambda messages: Completion("C", 2000, 300)}
# the line v1.732 to v1.743 build for a passing PICK run, by hand
PICK_LINE = ('{"workflow": "intake", "routes": [{"step": "extract", "route": "f/small"}, '
             '{"step": "check", "route": "f/large"}], "correct": true, "cost_usd": 0.01476}')


def registry():
    return Registry([Model(m, m.split("/")[1], *PRICES[m], 100_000) for m in PRICES])


def run_rows(routes, successes, cost):
    return [{"workflow": "intake", "routes": [{"step": s, "route": r} for s, r in routes],
             "correct": i < successes, "cost_usd": cost} for i in range(40)]


def router():
    rows = run_rows(PICK, 35, 0.01) + run_rows(BEST, 40, 0.05)
    return Router(registry(), {name: Task(name, bar=0.8, min_samples=30) for name in STEPS},
                  calibrate_from_results(rows, workflows=WORKFLOWS))


def executor(script=None):
    counter = itertools.count()
    return Executor(router(), FakeProvider(dict(SCRIPT if script is None else script)), Monitor(),
                    clock=lambda: 0.0, now=lambda: TS, id_factory=lambda: f"id{next(counter)}")


def a_run(flavor="cost_effective", script=None):
    """One run of the pick: PICK under `cost_effective`, BEST under `cost_blind`."""
    ex = executor(script)
    return ex.call_workflow(ex.router.select_workflow(WF, flavor), MESSAGES)


def line(run, correct, **kwargs):
    return run.run_line(correct, **kwargs)


# ---- the done-criteria tests ----------------------------------------------------------------------------------

def test_a_line_with_an_item_ends_with_it_after_the_four_v1_710_keys():
    run = a_run()
    got = line(run, True, item="q01")
    assert list(got) == ["workflow", "routes", "correct", "cost_usd", "item"]
    assert json.dumps(got) == PICK_LINE[:-1] + ', "item": "q01"}'
    assert got["item"] == "q01" and type(got["item"]) is str


def test_calibrate_counts_a_line_with_an_item_as_the_line_without_it(tmp_path):
    run = a_run()
    with_item = calibrate_from_results([line(run, True, item="q01"), line(run, False, item="q02")],
                                       workflows=WORKFLOWS)
    without = calibrate_from_results([run.run_line(True), run.run_line(False)], workflows=WORKFLOWS)
    # two runs of PICK, one passing, 2 * 0.01476 = 0.02952 by hand
    successes, trials, cost = with_item.workflow_runs("intake")[PICK]
    assert (successes, trials) == (1, 2) and abs(cost - 0.02952) < 1e-15
    assert with_item.workflow_runs("intake") == without.workflow_runs("intake")
    with_item.save(tmp_path / "with.json")
    without.save(tmp_path / "without.json")
    assert (tmp_path / "with.json").read_bytes() == (tmp_path / "without.json").read_bytes()


def test_pair_workflow_outcomes_reads_two_combinations_lines_into_the_hand_built_mappings():
    pick, best = a_run(), a_run("cost_blind")
    assert (pick.routes, best.routes) == (PICK, BEST)
    rows = [line(pick, True, item="q1"), line(best, True, item="q1"), line(pick, False, item="q2"),
            line(best, True, item="q2"), line(pick, True, item="q3")]
    mine, theirs = model_routing.pair_workflow_outcomes(rows, workflow=WF, current=BEST, challenger=PICK)
    assert mine == {"q1": True, "q2": True}
    assert theirs == {"q1": True, "q2": False, "q3": True}
    # 2 pairs (q1, q2), q3 unpaired; b 1 (q2 passes only on the current one), c 0, so the exact two-sided
    # McNemar p is min(1, 2 * 0.5 ** 1) = 1.0
    check = model_routing.paired_promotion(mine, theirs, margin=0.1, cheaper=True, min_pairs=1)
    assert (check.pairs, check.unpaired, check.current_only, check.challenger_only) == (2, 1, 1, 0)
    assert check.p_value == 1.0 and check.decision == "hold"


def test_a_failed_run_s_line_with_an_item_counts_as_a_failure():
    run = a_run("cost_blind", script={"f/small": SCRIPT["f/small"]})   # f/large has no script: it errs
    assert run.failed_step == "extract" and run.routes == BEST
    with pytest.raises(ValueError, match="failed at step 'extract'"):
        line(run, True, item="q9")
    got = line(run, False, item="q9")
    assert json.dumps(got) == ('{"workflow": "intake", "routes": [{"step": "extract", "route": "f/large"}, '
                               '{"step": "check", "route": "f/large"}], "correct": false, "cost_usd": 0.0, '
                               '"item": "q9"}')
    assert calibrate_from_results([got], workflows=WORKFLOWS).workflow_runs("intake") == {BEST: (0, 1, 0.0)}
    mine, theirs = model_routing.pair_workflow_outcomes([got, line(a_run(), True, item="q9")], workflow=WF,
                                                        current=BEST, challenger=PICK)
    assert (mine, theirs) == ({"q9": False}, {"q9": True})


@pytest.mark.parametrize("bad", ["", 0, 1, True, False, 1.5, b"q1", ["q1"], ("q1",), {"item": "q1"}])
def test_a_bad_item_is_refused_before_the_line_is_built(bad):
    run = a_run()
    with pytest.raises(ValueError) as caught:
        line(run, True, item=bad)
    assert str(caught.value) == f"item must be None or a non-empty str, got {bad!r}"


def test_the_item_is_checked_after_both_of_correct_s_checks():
    run = a_run()
    with pytest.raises(ValueError, match=r"^correct must be a bool, got 1$"):
        line(run, 1, item="")
    failed = a_run("cost_blind", script={"f/small": SCRIPT["f/small"]})
    with pytest.raises(ValueError, match=r"^run 'id0' failed at step 'extract', so it cannot pass$"):
        line(failed, True, item="")
    with pytest.raises(ValueError, match=r"^item must be None or a non-empty str, got ''$"):
        line(failed, False, item="")


def test_a_str_subclass_item_is_written_as_given_and_item_none_is_no_key():
    class Item(str):
        pass

    run = a_run()
    the_item = Item("q01")
    got = line(run, True, item=the_item)
    # review iter-614 should-fix 1: the same object, so a `str(item)` coercion fails here
    assert got["item"] is the_item and type(got["item"]) is Item and list(got)[-1] == "item"
    # review iter-614 nit 4: a string of spaces is non-empty, so it is written, as calibrate accepts it
    spaces = line(run, False, item=" ")
    assert spaces["item"] == " "
    assert calibrate_from_results([spaces], workflows=WORKFLOWS).workflow_runs("intake")[PICK][:2] == (0, 1)
    assert line(run, True, item=None) == run.run_line(True)
    assert "item" not in line(run, True, item=None)


def test_a_line_without_an_item_keeps_its_v1_743_bytes_and_each_call_gives_a_new_dict():
    run = a_run()
    assert abs(run.cost_usd - 0.01476) < 1e-15
    assert json.dumps(run.run_line(True)) == PICK_LINE
    assert json.dumps(line(run, True, item=None)) == PICK_LINE
    first = line(run, True, item="q01")
    first["routes"].append({"step": "x", "route": "y"})
    first["item"] = "changed"
    assert line(run, True, item="q01") == json.loads(PICK_LINE[:-1] + ', "item": "q01"}')
    assert json.dumps(run.run_line(True)) == PICK_LINE


def test_item_is_keyword_only_after_correct_with_default_none():
    params = inspect.signature(WorkflowRun.run_line).parameters
    assert list(params) == ["self", "correct", "item"]
    assert params["correct"].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    assert params["item"].kind is inspect.Parameter.KEYWORD_ONLY and params["item"].default is None
    with pytest.raises(TypeError):
        a_run().run_line(True, "q01")


def test_the_spec_changelog_and_docstring_state_v1_744():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    status = design.splitlines()[2]
    # from v1.745 (row CHAIN4b) second; from v1.749 (row CHAIN6c) it has left the line, so it is in CHANGELOG.md alone
    assert "; v1.744, " not in status and "(row CHAIN4c)" not in status
    # until v1.750: v1.749 (row CHAIN6c) to v1.745; v1.750 (row DEMO1) to v1.746 until v1.751; from v1.751 (row DOC59a) v1.751 to v1.747; from v1.752 (row DOC59b) v1.752 to v1.748, from v1.753 (row DOC60) v1.753 to v1.749, from v1.754 (row DOC61) v1.754 to v1.750, from v1.755 (row CHAIN7) v1.755 to v1.751 and from v1.756 (row GATE2) v1.756 to v1.752
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.801", "v1.800", "v1.799", "v1.798", "v1.797"]
    # until v1.747: from v1.746 (row CHAIN4d) v1.741's clause had left the line, which v1.742's (row CHAIN5) ended
    assert status.endswith("(row BUDGET2c3a); earlier versions are in CHANGELOG.md)")  # v1.746's from v1.750 (row DEMO1), v1.747's from v1.751, v1.748's from v1.752 (row DOC59b), v1.749's from v1.753 (row DOC60), v1.750's from v1.754 (row DOC61), v1.751's from v1.755 (row CHAIN7), v1.752's from v1.756 (row GATE2), v1.753's from v1.757 (row DOC62), v1.754's from v1.758 (row DEMO2), v1.755's from v1.759 (row CHAIN8), v1.756's from v1.760 (row CHAIN9), v1.757's from v1.761 (row T64), v1.758's from v1.762 (row DEL3a), v1.759's from v1.763 (row DEL4), v1.760's from v1.764 (row T65), v1.761's from v1.765 (row BATCH1a), v1.762's from v1.766 (row DOC63), v1.763's from v1.767 (row BATCH1b), v1.764's from v1.768 (row BATCH1d), v1.765's from v1.769 (row BATCH1e), v1.766's from v1.770 (row BATCH1c), v1.767's from v1.771 (row BATCH1g)
    assert status.isascii() and len(status.encode("utf-8")) <= 6_000
    seven = design[design.index("\n## 7. "):design.index("\n## 8. ")]
    start = seven.index("\n- v1.744 a run line with its item (row CHAIN4c, the second part of row CHAIN4, 7 v1.732, "
                        "4.8 v1.743): `WorkflowRun.run_line(correct, *, item=None) -> dict` takes the `item` ")
    mine = seven[start:seven.index("\n- v1.748 ")]   # from v1.748 (row CHAIN6b) the one before the last
    assert mine.count("\n- v1.") == 1   # the last clause of 7 until v1.748
    for part in ("  - Checks, all before the line is built, so no line is returned: v1.732's, in its order",
                 "`item must be None or a non-empty str, got <repr>`", "so a line without it keeps its v1.743 bytes;",
                 "a `str` subclass not converted and a string of spaces accepted",   # review iter-614 should-fix 2
                 "  - Tests (tests/test_workflow_run_item.py): ",
                 "(row CHAIN4b, whose command v1.745 adds in 10; the README sentence and paragraph are row CHAIN4d, "
                 "which v1.746 adds in 5.2)."):   # from v1.746 (row CHAIN4d)
        assert mine.count(part) == 1, part
    for text in [status] + mine.splitlines():
        assert text.isascii()   # so no en or em dash either (review iter-614 nit 3)
    assert seven.count("never dropped from its count. From v1.744 `.run_line(correct, *, item=None)` also writes "
                       "an `item` the caller gives, as the line's last key (7 v1.744).") == 1
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. Routing")]
    assert four.count("without the caller adding the key (row CHAIN4c, which v1.744 adds in 7).") == 1
    assert four.count("keeps its v1.742 bytes (from v1.744 `WorkflowRun.run_line` writes one the caller gives, "
                      "7 v1.744).") == 1
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    # from v1.746 (row CHAIN4d) each line below is one further from the end; from v1.747 (row CHAIN6a), v1.748
    # (row CHAIN6b) and v1.749 (row CHAIN6c) one more each
    # from v1.750 (row DEMO1) each changelog line below is one further from the end
    # from v1.751 (row DOC59a) each changelog line below is one further from the end
    # from v1.755 (row CHAIN7) each changelog line below is one further from the end
    # from v1.756 (row GATE2) each changelog line below is one further from the end
    # from v1.757 (row DOC62) each changelog line below is one further from the end
    # from v1.758 (row DEMO2) each changelog line below is one further from the end
    # from v1.759 (row CHAIN8) each changelog line below is one further from the end
    # from v1.760 (row CHAIN9) each changelog line below is one further from the end
    # from v1.761 (row T64) each changelog line below is one further from the end
    # from v1.762 (row DEL3a) each changelog line below is one further from the end
    # from v1.763 (row DEL4) each changelog line below is one further from the end
    # from v1.764 (row T65) each changelog line below is one further from the end
    # from v1.765 (row BATCH1a) each changelog line below is one further from the end
    # from v1.766 (row DOC63) each changelog line below is one further from the end
    # from v1.767 (row BATCH1b) each changelog line below is one further from the end
    # from v1.768 (row BATCH1d) each changelog line below is one further from the end
    # from v1.769 (row BATCH1e) each changelog line below is one further from the end
    # from v1.770 (row BATCH1c) each changelog line below is one further from the end
    # from v1.771 (row BATCH1g) each changelog line below is one further from the end
    assert changelog[-58].startswith("- v1.744 (2026-11-30): spec, code and tests (7, row CHAIN4c). "
                                    "`WorkflowRun.run_line` takes keyword-only `item`")
    assert changelog[-58].isascii() and len(changelog[-58].encode("utf-8")) <= 600
    assert changelog[-59].startswith("- v1.743 (2026-11-30): ")
    doc = inspect.getdoc(WorkflowRun.run_line)
    assert "``item``" in doc and "(DESIGN 7 v1.744)" in doc
