"""DESIGN 5.2 v1.737 (row CHAIN2b, the README part of the CHAIN2 split): README's paragraph on
`Executor.call_workflow`.

No code changes. `## Route each step of a workflow` ends with one paragraph of at most v1.724's 600 bytes,
right after the `select-workflow` transcript (v1.725), in the room v1.728 kept for it: `Executor.call_workflow`
(7 v1.732) runs the pick of `Router.select_workflow`, each step on its route, a cascade or procedure one given
`signals` and `procedures` (7 v1.734), a step whose route fails falling back (7 v1.735), tags every record, and
the harness writes `run.run_line(correct)`, the line `calibrate --workflows` counts. Each claim is checked here on
the library and the command line beside the words that state it, on the fixtures of the three call_workflow
test modules. The section's other byte pins are tests/test_readme_trim.py's, which add `ADDED_V1_737`.

From 5.2 v1.738 (row DOC57, review iter-605 should-fix 2 and nits 1 and 2) the paragraph says that
`calibrate --workflows` counts a run under the routes that answered, so a run a fallback answered counts under
the combination that ran, not the pick, and that a step falls back along its task's ranked route: 597 bytes,
9 more (tests/test_readme_trim.py `GROWN_V1_738`).
"""

import contextlib
import inspect
import io
import json
import re
from datetime import date
from pathlib import Path

import pytest

import test_call_workflow as plain
import test_call_workflow_fallback as fallback
import test_call_workflow_routes as routes
from test_readme_production import PRODUCTION, cap_problems, link_problems, paragraphs, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035  # v1.898 (row DOC82)
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
from test_readme_trim import (ADDED_V1_762, ADDED_V1_771, ADDED_V1_757, ADDED_V1_758, ADDED_V1_737, ADDED_V1_746, ADDED_V1_748, ADDED_V1_752, ADDED_V1_753, ADDED_V1_804, GROWN_V1_754, CHECKS_LEAD_V1_748, GROWN_V1_738, GROWN_V1_739, GROWN_V1_750, PAIRED_LEAD_V1_746, WORKFLOWS,
                              WORKFLOWS_CAP, WORKFLOWS_CAP_V1_727, WORKFLOWS_V1_727, WORKFLOW_CAP_V1_724, without_v1_752,
                              workflow_paragraphs)

from model_routing import AllModelsFailed, Executor, Router, Stats, calibrate_from_results
from model_routing.cli import main
from test_readme_trim import ADDED_V1_850  # v1.850 (row DOC70)
from test_readme_trim import GROWN_V1_851  # v1.851 (row T115)
from test_readme_trim import GROWN_V1_852  # v1.852 (row T116)
from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import ADDED_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)
from test_readme_trim import ADDED_V1_897  # v1.897 (row DOC81)

ROOT = Path(__file__).resolve().parents[1]
PARAGRAPH = (
    "`Executor.call_workflow(decision, step_messages)` runs the pick of `Router.select_workflow` and tags every "
    "record with `workflow` and `workflow_run`. Each step runs on its route, a cascade or procedure given "
    "`signals` and `procedures` as `.call` takes them, and one whose route fails falls back along its task's "
    "ranked route, as `.call` does. Your harness still checks each run and writes `run.run_line(correct)`, "
    "which `calibrate --workflows` counts under the routes that answered; a run that failed at a step counts "
    "as a failure, since `run_line(True)` raises `ValueError` on it (`DESIGN.md` 7).")  # v1.738 (row DOC57)
PARAGRAPH_BYTES = 597                       # 588 at v1.737, so with its blank line ADDED_V1_737 + GROWN_V1_738
V1_737_WORDS = ("a step whose route fails falls back along its own task's route", "end to end",
                "the results line `calibrate --workflows` counts;")
SELECT_END = "n/a where the steps changed or a step has no trials of its own\n```"


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def says(words):
    assert PARAGRAPH.count(words) == 1, words


# ---- the paragraph, its place and its bytes ----------------------------------------------------------------

def test_the_paragraph_comes_right_after_the_select_workflow_transcript_and_before_the_paired_one():
    text = read("README.md")
    found = workflow_paragraphs(text)
    # from v1.746 (row CHAIN4d) the paragraph on paired whole runs follows it and ends the section
    # from v1.748 (row CHAIN6b) the paragraph on `checks` follows that one and ends the section
    # from v1.752 (row DOC59b) a sentence and its transcript follow that one, which workflow_paragraphs leaves out
    assert found[-3] == PARAGRAPH and text.count(PARAGRAPH) == 1 and found[-2].startswith(PAIRED_LEAD_V1_746)
    assert found[-1].startswith(CHECKS_LEAD_V1_748) and found[-4].endswith(SELECT_END)
    assert without_v1_752(text).count(SELECT_END + "\n\n" + PARAGRAPH + "\n\n" + found[-2] + "\n\n" + found[-1]
                                      + "\n\n## Evidence: held-out results on public data\n") == 1
    assert len(PARAGRAPH.encode("utf-8")) == PARAGRAPH_BYTES <= WORKFLOW_CAP_V1_724 == 600
    assert PARAGRAPH.isascii() and "```" not in PARAGRAPH and "v1." not in PARAGRAPH and "\n" not in PARAGRAPH
    assert "\u2014" not in PARAGRAPH and "\u2013" not in PARAGRAPH
    assert link_problems(text) == []


def test_the_section_stays_under_its_cap_with_room_for_chain3_and_chain4():
    text = read("README.md")
    assert PARAGRAPH_BYTES + 2 == ADDED_V1_737 + GROWN_V1_738
    # from v1.739 (row CHAIN3a) the v1.724 paragraph's clause is restated, GROWN_V1_739 bytes (-2)
    # from v1.746 (row CHAIN4d) CHAIN4's paragraph takes ADDED_V1_746 of the room (tests/test_promote_workflow_docs.py)
    # from v1.748 (row CHAIN6b) CHAIN6's paragraph takes ADDED_V1_748 (tests/test_call_workflow_checks.py)
    # from v1.750 (row DEMO1) the moved sentence and select-workflow transcript take GROWN_V1_750 (tests/test_demo_workflow.py)
    # from v1.752 (row DOC59b) a sentence and its transcript take ADDED_V1_752, under the cap 5.2 v1.752 raises, so
    # from v1.753 (row DOC60) the paragraph on the rules a run takes adds ADDED_V1_753 (tests/test_call_workflow_rules_docs.py)
    # the room below is v1.739's, under WORKFLOWS_CAP_V1_727
    # v1.754 (row DOC61): v1.748's paragraph on `checks` grows in place by GROWN_V1_754 (tests/test_promote_workflow_checks_docs.py)
    assert size(text, WORKFLOWS) - ADDED_V1_746 - ADDED_V1_748 - GROWN_V1_750 - ADDED_V1_752 - ADDED_V1_753 - GROWN_V1_754 - ADDED_V1_757 - ADDED_V1_758 - ADDED_V1_897 == WORKFLOWS_V1_727 + ADDED_V1_737 + GROWN_V1_738 + GROWN_V1_739 == 3_761
    assert size(text, WORKFLOWS) <= WORKFLOWS_CAP == 9_000
    assert cap_problems(text, WORKFLOWS_CAP, WORKFLOWS) == []
    room = WORKFLOWS_CAP_V1_727 - size(text, WORKFLOWS) + ADDED_V1_746 + ADDED_V1_748 + GROWN_V1_750 + ADDED_V1_752 + ADDED_V1_753 + GROWN_V1_754 + ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_897
    one = WORKFLOW_CAP_V1_724 + 2
    assert room == 1_239 == 1_237 - GROWN_V1_739 and 2 * one == 1_204 <= room < 3 * one  # v1.739 (row CHAIN3a)
    # the production section keeps v1.733's bytes
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) == 26_724 + ADDED_V1_762 + ADDED_V1_771 + ADDED_V1_804 + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + ADDED_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035  # v1.762 (row DEL3a): the paragraph on the depth cap


# ---- each claim on the library ----------------------------------------------------------------------------

def test_the_method_takes_a_decision_and_step_messages_and_signals_and_procedures_as_call_does():
    says("`Executor.call_workflow(decision, step_messages)`")
    says("a cascade or procedure given `signals` and `procedures` as `.call` takes them")
    params = inspect.signature(Executor.call_workflow).parameters
    assert list(params)[:3] == ["self", "decision", "step_messages"]
    assert all(p.kind is p.KEYWORD_ONLY and p.default is not p.empty for p in list(params.values())[3:])
    call = inspect.signature(Executor.call).parameters
    for name in ("signals", "procedures"):
        assert params[name].kind is params[name].KEYWORD_ONLY and call[name].kind is call[name].KEYWORD_ONLY
        assert params[name].default == call[name].default
    assert callable(Router.select_workflow)


def test_it_runs_the_pick_of_select_workflow_each_step_on_its_route_and_tags_every_record():
    says("runs the pick of `Router.select_workflow` and tags every record with `workflow` and `workflow_run`")
    says("Each step runs on its route")
    ex, provider, monitor = plain.executor()
    d = ex.router.select_workflow(plain.WF, "cost_effective")
    run = ex.call_workflow(d, plain.MESSAGES)
    assert run.routes == d.chosen.routes == plain.PICK
    assert [model for model, _ in provider.calls] == [route for _, route in d.chosen.routes]
    assert monitor.records and all(r["tags"] == {"workflow": "intake", "workflow_run": run.run_id}
                                   for r in monitor.records)


def test_a_cascade_and_a_procedure_step_run_given_signals_and_procedures():
    ex, provider, monitor = routes.executor()
    run = ex.call_workflow(routes.decision(), routes.MESSAGES, signals=routes.QUIET, procedures=[routes.POLL])
    assert run.routes == routes.ROUTES == (("extract", routes.CASCADE_ID), ("check", routes.PROC_ID))
    assert run.failed_step is None and monitor.records[0]["cascade"] == routes.CASCADE_ID
    assert monitor.records[-1]["procedure"] == "poll"


def test_a_step_whose_route_fails_falls_back_along_its_task_s_ranked_route():
    says("Each step runs on its route")
    says("and one whose route fails falls back along its task's ranked route, as `.call` does")  # v1.738
    run, provider, monitor = fallback.run_of(fallback.router(), fallback.SMALL_ONLY)
    # the check step's route, f/large, has no script, so it errs and the task's next route answers
    assert [model for model, _ in provider.calls] == ["f/small", "f/large", "f/small"]
    assert run.failed_step is None and run.routes == (("extract", "f/small"), ("check", "f/small"))
    # as `.call` falls back: the fallback that answered is on the task's own ranked route, the one an unpinned
    # `select` of the step gives `.call`
    own = fallback.router().select("check", flavor="cost_effective")
    assert "f/small" in (own.primary,) + own.fallbacks and "f/large" in (own.primary,) + own.fallbacks
    # v1.738 (row DOC57): ranked, so the step's fallbacks are that route in its order, the step's own left out
    assert (own.primary, *own.fallbacks) == ("f/small", "f/large")
    assert run.results[1].decision.fallbacks == tuple(e for e in (own.primary, *own.fallbacks) if e != "f/large")
    assert monitor.records[1]["final"] is False and monitor.records[2]["attempt"] == 1


def test_the_harness_writes_the_run_line_calibrate_workflows_counts(tmp_path):
    says("Your harness still checks each run and writes `run.run_line(correct)`, "
         "which `calibrate --workflows` counts")
    ex, _, monitor = plain.executor()
    run = ex.call_workflow(ex.router.select_workflow(plain.WF, "cost_effective"), plain.MESSAGES)
    # the executor writes no run line: every record it wrote is a call record, none a line's keys
    assert not any({"routes", "correct"} & set(r) for r in monitor.records)
    line = run.run_line(True)
    assert list(line) == ["workflow", "routes", "correct", "cost_usd"]
    results, stats, workflows = tmp_path / "runs.jsonl", tmp_path / "stats.json", tmp_path / "workflows.json"
    results.write_text(json.dumps(line) + "\n", encoding="utf-8")
    workflows.write_text(json.dumps({"workflows": [{"id": "intake", "steps": list(plain.STEPS), "bar": 0.5}]}),
                         encoding="utf-8")
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(["calibrate", "--results", str(results), "--stats", str(stats), "--workflows", str(workflows)],
                    today=date(2026, 11, 30))
    assert (code, err.getvalue()) == (0, "")
    assert Stats.load(stats).workflow_runs("intake") == {plain.PICK: (1, 1, run.cost_usd)}


def test_a_run_a_fallback_answered_counts_under_the_routes_that_answered_not_the_pick():
    # v1.738 (row DOC57, review iter-605 should-fix 2): the line names the route that answered each step
    says("which `calibrate --workflows` counts under the routes that answered; ")
    for words in V1_737_WORDS:
        assert words not in PARAGRAPH, words
    run, provider, _ = fallback.run_of(fallback.router(), fallback.SMALL_ONLY)
    answered = (("extract", "f/small"), ("check", "f/small"))
    assert [model for model, _ in provider.calls] == ["f/small", "f/large", "f/small"]
    assert run.routes == answered != fallback.PICK
    counted = fallback.combination(run, True)
    assert counted == {answered: (1, 1, run.cost_usd)} and fallback.PICK not in counted


def test_a_run_that_failed_at_a_step_counts_as_a_failure():
    says("a run that failed at a step counts as a failure, since `run_line(True)` raises `ValueError` on it")
    ex, _, _ = plain.executor({"f/small": plain.SCRIPT["f/small"]}, r=plain.router())
    run = ex.call_workflow(plain.decision("cost_blind"), plain.MESSAGES)   # f/large at both steps, unscripted
    assert run.failed_step == "extract" and isinstance(run.error, AllModelsFailed)
    with pytest.raises(ValueError):
        run.run_line(True)
    stats = calibrate_from_results([run.run_line(False)], workflows=plain.WORKFLOWS)
    assert stats.workflow_runs("intake") == {plain.BEST: (0, 1, 0.0)}


def test_the_one_pointer_is_to_section_7_where_the_method_is_stated():
    assert PARAGRAPH.count("`DESIGN.md`") == 1 and PARAGRAPH.endswith(" (`DESIGN.md` 7).")
    design = read("DESIGN.md")
    seven = design[design.index("## 7. "):design.index("## 8. ")]
    assert seven.count("\n- v1.732 a workflow run (row CHAIN2, 4.8 v1.732): `.call_workflow(decision, "
                       "step_messages, ") == 1
    for version in ("v1.734 a cascade or procedure step route", "v1.735 a step's fallback"):
        assert seven.count("\n- " + version + " (row ") == 1


# ---- the spec ---------------------------------------------------------------------------------------------

def test_design_changelog_and_note_state_v1_737():
    design = read("DESIGN.md")
    five2 = design[design.index("### 5.2 "):design.index("### 5.3 ")]
    lines = five2.splitlines()
    [mine] = [x for x in lines if x.startswith("- v1.737 README workflow run (row CHAIN2b, ")]
    assert lines[lines.index(mine) - 1].startswith("- v1.733 README price end dates (row PRICE1e; ")
    for kept in ("`## Route each step of a workflow` ends with one paragraph of at most v1.724's 600 bytes",
                 "right after the `select-workflow` transcript (v1.725), in the room v1.728 kept for it",
                 "So v1.724's sentence `Your harness writes each run line` keeps its bytes and still holds",
                 "The paragraph is 588 bytes, so with its blank line the section is 3,754 bytes, 1,246 under its "
                 "5,000-byte cap, which stays",
                 "(2 x 602 = 1,204)", "`## Running it in production` keeps its 26,724 bytes",
                 "(tests/test_readme_trim.py `ADDED_V1_737`)", "Tests (tests/test_call_workflow_docs.py): ",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert mine.isascii() and len(mine.encode("utf-8")) <= 6_000
    # 4.8 v1.732's and 7 v1.735's Not-in-this-version clauses point to this bullet
    assert design.count("README's paragraph (from v1.737, 5.2 v1.737).\n") == 2
    assert "README's paragraph (row CHAIN2b)" not in design
    status = design.splitlines()[2]
    # from v1.738 (row DOC57) the v1.737 clause came second, after v1.738's; from v1.739 (row CHAIN3a) third;
    # from v1.740 (row CHAIN3b) fourth; from v1.741 (row CHAIN3c) fifth, the last; from v1.742 (row CHAIN5) it
    # is in CHANGELOG.md alone
    assert "; v1.737, " not in status and "(row CHAIN2b)" not in status
    # until v1.750: v1.749 (row CHAIN6c) to v1.745; v1.750 (row DEMO1) to v1.746 until v1.751; from v1.751 (row DOC59a) v1.751 to v1.747; from v1.752 (row DOC59b) v1.752 to v1.748, from v1.753 (row DOC60) v1.753 to v1.749, from v1.754 (row DOC61) v1.754 to v1.750, from v1.755 (row CHAIN7) v1.755 to v1.751 and from v1.756 (row GATE2) v1.756 to v1.752 until v1.757
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.1202", "v1.1201", "v1.1200", "v1.1199", "v1.1198"]
    assert status.isascii() and len(status.encode("utf-8")) <= 6_000
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    [entry] = [line for line in changelog if line.startswith("- v1.737 ")]  # v1.738 (row DOC57) follows it
    assert entry.startswith("- v1.737 (2026-11-30): docs and tests (5.2, row CHAIN2b). ")
    assert entry.count("The section is 3,754 bytes, under its 5,000 cap; ") == 1
    assert entry.isascii() and len(entry.encode("utf-8")) <= 600
    assert changelog[changelog.index(entry) - 1].startswith("- v1.736 (2026-11-29): ")
    note = read("research/production-lessons.md")
    # from v1.738 (row DOC57, review iter-605 nit 2) the sentence names its subject; from v1.741 (row CHAIN3c)
    # the next one names the screen and the change is CHAIN4's
    assert note.count(" the run line naming the route that answered. From v1.737 the README says how to run a "
                      "pick with `Executor.call_workflow`. From v1.739 `Router.select_workflow` takes the "
                      "policy ") == 1
    assert "The change: a README paragraph on `Executor.call_workflow`." not in note


def test_design_changelog_and_note_state_v1_738():
    design = read("DESIGN.md")
    five2 = design[design.index("### 5.2 "):design.index("### 5.3 ")]
    lines = five2.splitlines()
    [mine] = [x for x in lines if x.startswith("- v1.738 README workflow run counts (row DOC57, review iter-605 "
                                               "should-fix 2 and nits 1 and 2; 5.2 v1.737, 7 v1.735): ")]
    assert lines[lines.index(mine) - 1].startswith("- v1.737 README workflow run (row CHAIN2b, ")
    for kept in ("the row's option (a)",
                 "The paragraph is 597 bytes, 9 more than v1.737's 588, so with its blank line the section is "
                 "3,763 bytes, 1,237 under its 5,000-byte cap, which stays",
                 "(2 x 602 = 1,204)", "`## Running it in production` keeps its 26,724 bytes",
                 "(tests/test_readme_trim.py `GROWN_V1_738`)",
                 "that a step has no fallback when its task's `max_fallbacks` is 0 or its own `select` refuses or "
                 "returns a below-bar decision",
                 "that a failed run's line names the chosen combination's route at the failed step and every "
                 "later one (7 v1.735)",
                 "Tests (tests/test_call_workflow_docs.py): ",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert mine.isascii() and len(mine.encode("utf-8")) <= 6_000
    assert "\u2014" not in mine and "\u2013" not in mine
    # the numbers it states are the README's
    text = read("README.md")
    assert len(PARAGRAPH.encode("utf-8")) == 597 == 588 + GROWN_V1_738
    # from v1.739 (row CHAIN3a) the v1.724 paragraph's restated clause takes GROWN_V1_739 (-2) from the section
    # from v1.746 (row CHAIN4d) the paragraph on paired whole runs adds ADDED_V1_746
    # from v1.748 (row CHAIN6b) the paragraph on `checks` adds ADDED_V1_748
    # from v1.750 (row DEMO1) the moved sentence and select-workflow transcript add GROWN_V1_750
    # from v1.752 (row DOC59b) a sentence and its transcript add ADDED_V1_752, under the cap 5.2 v1.752 raises
    # from v1.753 (row DOC60) the paragraph on the rules a run takes adds ADDED_V1_753
    # v1.754 (row DOC61): v1.748's paragraph on `checks` grows in place by GROWN_V1_754 (tests/test_promote_workflow_checks_docs.py)
    assert size(text, WORKFLOWS) - GROWN_V1_739 - ADDED_V1_746 - ADDED_V1_748 - GROWN_V1_750 - ADDED_V1_752 - ADDED_V1_753 - GROWN_V1_754 - ADDED_V1_757 - ADDED_V1_758 - ADDED_V1_897 == 3_763 and WORKFLOWS_CAP_V1_727 - 3_763 == 1_237
    status = design.splitlines()[2]
    # from v1.739 (row CHAIN3a) the v1.738 clause came second, after v1.739's; from v1.740 (row CHAIN3b) third;
    # from v1.743 (row CHAIN4a) it has left the line, which v1.739's then ended; from v1.744 (row CHAIN4c) v1.740's
    # ended it
    assert "v1.738, docs and tests: README's paragraph on " not in status and "(row DOC57)" not in status
    # until v1.747: from v1.746 (row CHAIN4d) v1.741's clause had left the line, which v1.742's (row CHAIN5) ended
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")  # the oldest clause kept ends it
    assert status.isascii() and len(status.encode("utf-8")) <= 6_000
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    # from v1.739 (row CHAIN3a) v1.738's line is the one before the last; from v1.740 (row CHAIN3b) the third last;
    # from v1.741 (row CHAIN3c) the fourth last; from v1.742 (row CHAIN5) the fifth last; from v1.744 (row CHAIN4c) the
    # seventh last; from v1.745 (row CHAIN4b) the eighth last
    [entry] = [line for line in changelog if line.startswith("- v1.738 (2026-11-30): docs and tests (5.2, row DOC57). ")]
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
    assert changelog[-465] == entry and changelog[-464].startswith("- v1.739 (2026-11-30): ")
    assert changelog[-463].startswith("- v1.740 (2026-11-30): ")
    assert changelog[-462].startswith("- v1.741 (2026-11-30): ")
    assert changelog[-461].startswith("- v1.742 (2026-11-30): ")
    assert entry.count("The paragraph is 597 bytes and the section 3,763, under its 5,000 cap ") == 1
    assert entry.isascii() and len(entry.encode("utf-8")) <= 600
    assert changelog[-466].startswith("- v1.737 (2026-11-30): ")
    note = read("research/production-lessons.md")
    assert "how to run a pick with it." not in note
