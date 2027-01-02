"""DESIGN 5.2 v1.746 (row CHAIN4d, the README part of the CHAIN4b split): README's paragraph on checking a
challenger combination on paired whole runs.

No code changes. `## Route each step of a workflow` ends with one paragraph of at most v1.724's 600 bytes,
right after the `Executor.call_workflow` paragraph (v1.737 and v1.738), in the room v1.728 kept for row CHAIN4:
a harness gives each run its input's ID as `run.run_line(correct, item=ID)` (7 v1.744), and
`promote --workflow` (10 v1.745) sets the challenger against the current combination on the items both ran,
reads `cheaper` from each one's mean cost per run in RESULTS, prints `promote`, `hold` or
`insufficient_overlap`, writes no file, and
exits 3 when the workflow does not admit the challenger on the `--stats` file. Each claim is checked here on
the library and the command line beside the words that state it, on the demo's run lines with items as
tests/test_promote_workflow_cli.py adds them. The section's other byte pins are tests/test_readme_trim.py's,
which add `ADDED_V1_746`.
"""

import inspect
import json
from pathlib import Path

import pytest

import test_call_workflow as plain
import test_promote_workflow_cli as cli_tests
from test_promote_workflow_cli import BOTH_MID, BOTH_NANO, NANO_MID, base, demo, run  # noqa: F401 (fixture)
from test_readme_production import PRODUCTION, cap_problems, link_problems, paragraphs, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035  # v1.898 (row DOC82)
from test_readme_trim import (ADDED_V1_762, ADDED_V1_771, ADDED_V1_757, ADDED_V1_758, ADDED_V1_737, ADDED_V1_746, ADDED_V1_748, ADDED_V1_752, ADDED_V1_753, ADDED_V1_804, GROWN_V1_754, CHECKS_LEAD_V1_748, GROWN_V1_738, GROWN_V1_739, GROWN_V1_750, SELECT_GROWN_V1_750, WORKFLOWS, WORKFLOWS_CAP,
                              WORKFLOWS_CAP_V1_727, WORKFLOWS_V1_727, WORKFLOW_CAP_V1_724, without_v1_752, workflow_paragraphs)

from model_routing import WorkflowRun, pair_workflow_outcomes
from model_routing.cli import _build_parser
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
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
    "Before a cheaper combination replaces the pick, give each run its input's ID as "
    "`run.run_line(correct, item=ID)`. Then `promote --workflow WORKFLOW --workflows FILE --results RESULTS "
    "--current STEP=ROUTE,... --challenger STEP=ROUTE,... --margin M` sets the challenger against the current "
    "combination on the items both ran, reads `cheaper` from each one's mean cost per run in RESULTS, and prints "
    "`promote`, `hold` or `insufficient_overlap`, writing no file; it exits 3 when the workflow does not admit "
    "the challenger on the `--stats` file (`DESIGN.md` 10).")
PARAGRAPH_BYTES = 556   # 532 until review iter-616 must-fix 1 named the third decision
COMMAND = ("promote --workflow WORKFLOW --workflows FILE --results RESULTS --current STEP=ROUTE,... "
           "--challenger STEP=ROUTE,... --margin M")
EXECUTOR_LEAD = "`Executor.call_workflow(decision, step_messages)` runs the pick of `Router.select_workflow` "


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def says(words):
    assert PARAGRAPH.count(words) == 1, words


# ---- the paragraph, its place and its bytes ----------------------------------------------------------------

def test_the_paragraph_ends_the_workflow_section_right_after_the_executor_paragraph():
    text = read("README.md")
    found = workflow_paragraphs(text)
    # until v1.748 it ended the section; from v1.748 (row CHAIN6b) the paragraph on `checks` follows it, and from
    # v1.752 (row DOC59b) a sentence and its transcript follow that one, which workflow_paragraphs leaves out
    assert found[-2] == PARAGRAPH and text.count(PARAGRAPH) == 1 and found[-1].startswith(CHECKS_LEAD_V1_748)
    assert found[-3].startswith(EXECUTOR_LEAD) and found[-3].endswith(" (`DESIGN.md` 7).")
    assert without_v1_752(text).count("\n\n" + found[-3] + "\n\n" + PARAGRAPH + "\n\n" + found[-1]
                                      + "\n\n## Evidence: held-out results on public data\n") == 1
    assert len(PARAGRAPH.encode("utf-8")) == PARAGRAPH_BYTES <= WORKFLOW_CAP_V1_724 == 600
    assert PARAGRAPH.isascii() and "```" not in PARAGRAPH and "v1." not in PARAGRAPH and "\n" not in PARAGRAPH
    assert "\u2014" not in PARAGRAPH and "\u2013" not in PARAGRAPH
    assert link_problems(text) == []


def test_the_section_stays_under_its_cap_with_room_for_one_paragraph_but_no_transcript():
    text = read("README.md")
    assert ADDED_V1_746 == PARAGRAPH_BYTES + 2 == 558
    # from v1.748 (row CHAIN6b) the paragraph on `checks` adds ADDED_V1_748
    # from v1.750 (row DEMO1) the moved sentence and select-workflow transcript add GROWN_V1_750
    # from v1.752 (row DOC59b) a sentence and its transcript add ADDED_V1_752, the transcript this test found no room
    # for, so 5.2 v1.752 first raises the cap to WORKFLOWS_CAP; the room below is the one under WORKFLOWS_CAP_V1_727
    # from v1.753 (row DOC60) the paragraph on the rules a run takes adds ADDED_V1_753 (tests/test_call_workflow_rules_docs.py)
    # v1.754 (row DOC61): v1.748's paragraph on `checks` grows in place by GROWN_V1_754 (tests/test_promote_workflow_checks_docs.py)
    assert (size(text, WORKFLOWS) - ADDED_V1_752 - ADDED_V1_753 - GROWN_V1_754 - ADDED_V1_757 - ADDED_V1_758 - ADDED_V1_897 == WORKFLOWS_V1_727 + ADDED_V1_737 + GROWN_V1_738 + GROWN_V1_739 + ADDED_V1_746
            + ADDED_V1_748 + GROWN_V1_750 == 3_761 + 558 + 478 + 139 == 4_936 <= WORKFLOWS_CAP_V1_727 == 5_000)
    assert cap_problems(text, WORKFLOWS_CAP, WORKFLOWS) == [] and WORKFLOWS_CAP == 9_000
    room, one = WORKFLOWS_CAP_V1_727 - size(text, WORKFLOWS) + ADDED_V1_752 + ADDED_V1_753 + GROWN_V1_754 + ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_897, WORKFLOW_CAP_V1_724 + 2
    # one more paragraph fits, but no transcript of the v1.725 `select-workflow` one's size (row DOC59's)
    start = text.index("```text\n$ model-routing select-workflow ")
    transcript = len(text[start:text.index("\n```\n", start) + 5].encode("utf-8")) + 1   # with its blank line
    # until v1.748 one more paragraph fit in the 681; from v1.748 (row CHAIN6b) CHAIN6's took 478 of them
    # from v1.750 (row DEMO1) the moved sentence and transcript took GROWN_V1_750 more, the transcript SELECT_GROWN_V1_750
    assert room + ADDED_V1_748 + GROWN_V1_750 == 681 and room == 64 < one == 602 <= 681 < transcript == 1_136 + SELECT_GROWN_V1_750 == 1_169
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


# ---- each claim on the library and the command line -------------------------------------------------------

def test_a_harness_gives_each_run_its_item_as_run_line_takes_it():
    says("give each run its input's ID as `run.run_line(correct, item=ID)`")
    params = inspect.signature(WorkflowRun.run_line).parameters
    assert list(params) == ["self", "correct", "item"]
    assert params["item"].kind is params["item"].KEYWORD_ONLY and params["item"].default is None
    ex, _, _ = plain.executor()
    line = ex.call_workflow(ex.router.select_workflow(plain.WF, "cost_effective"), plain.MESSAGES).run_line(
        True, item="q07")
    assert list(line) == ["workflow", "routes", "correct", "cost_usd", "item"] and line["item"] == "q07"
    # the line is one `pair_workflow_outcomes` pairs on that item
    other = dict(line, routes=[{"step": s, "route": "f/large"} for s in plain.STEPS], correct=False)
    mine, theirs = pair_workflow_outcomes([line, other], workflow=plain.WF, current=plain.PICK,
                                          challenger=(("extract", "f/large"), ("check", "f/large")))
    assert (mine, theirs) == ({"q07": True}, {"q07": False})


def test_the_command_is_written_with_the_options_the_parser_takes():
    says("Then `" + COMMAND + "` sets the challenger")
    sub = next(a for a in _build_parser()._actions if a.dest == "command").choices["promote"]
    by_flag = {flag: action for action in sub._actions for flag in action.option_strings}
    words = COMMAND.split()
    assert words[0] == "promote"
    pairs = list(zip(words[1::2], words[2::2]))
    assert [flag for flag, _ in pairs] == ["--workflow", "--workflows", "--results", "--current", "--challenger",
                                           "--margin"]
    assert all(flag in by_flag for flag, _ in pairs)
    # the values as DESIGN 10 v1.745's heading writes them, W as WORKFLOW (the section's select-workflow WORKFLOW)
    design = read("DESIGN.md")
    assert design.count("- v1.745 `promote --workflow W --workflows FILE --results RESULTS --current STEP=ROUTE,... "
                        "--challenger STEP=ROUTE,... --margin M [--alpha A] ") == 1
    assert COMMAND.replace("--workflow WORKFLOW ", "--workflow W ") in design
    assert read("README.md").count("`select-workflow WORKFLOW --workflows FILE`") == 1
    for flag in ("--workflows", "--results", "--margin"):
        assert by_flag[flag].metavar == dict(pairs)[flag], flag
    assert by_flag["--current"].metavar == "STEP=ROUTE,..."


def test_it_pairs_the_two_combinations_on_the_items_both_ran(demo, tmp_path, capsys):  # noqa: F811
    says("sets the challenger against the current combination on the items both ran")
    code, out, err = run(capsys, base(demo) + ["--json"])
    data = json.loads(out)
    assert (code, err) == (0, "")
    # 60 items each ran by both, so 60 pairs and none unpaired, by tests/test_promote_workflow_cli.py's hand count
    assert (data["pairs"], data["unpaired"], data["current_only"], data["challenger_only"]) == (60, 0, 2, 0)
    # an item one combination alone ran is not paired: drop the challenger's run of q00
    rows = [json.loads(x) for x in (demo / "runs-items.jsonl").read_text(encoding="utf-8").splitlines()]
    challenger = [{"step": "demo_extract", "route": cli_tests.NANO}, {"step": "demo_verify", "route": cli_tests.MID}]
    kept = [r for r in rows if not (r["routes"] == challenger and r["item"] == "q00")]
    assert len(kept) == len(rows) - 1
    fewer = tmp_path / "fewer.jsonl"
    fewer.write_text("".join(json.dumps(r) + "\n" for r in kept), encoding="utf-8")
    argv = base(demo) + ["--json"]
    argv[argv.index("--results") + 1] = str(fewer)
    code, out, _ = run(capsys, argv)
    data = json.loads(out)
    assert code == 0 and (data["pairs"], data["unpaired"]) == (59, 1)


def test_cheaper_is_read_from_each_combination_s_mean_cost_per_run_in_results(demo, tmp_path, capsys):  # noqa: F811
    says("reads `cheaper` from each one's mean cost per run in RESULTS")
    rows = [json.loads(x) for x in (demo / "runs-items.jsonl").read_text(encoding="utf-8").splitlines()]
    both = [{"step": "demo_extract", "route": cli_tests.MID}, {"step": "demo_verify", "route": cli_tests.MID}]
    nano = [{"step": "demo_extract", "route": cli_tests.NANO}, {"step": "demo_verify", "route": cli_tests.MID}]

    def mean(lines, routes):
        costs = [r["cost_usd"] for r in lines if r["routes"] == routes]
        return sum(costs) / len(costs)

    # a stats file whose two means run the other way, its outcomes the same, so its admission is the same
    # (review iter-616 should-fix 1: calibrated from RESULTS itself, a stats-file reader passed too)
    flipped = [dict(r, cost_usd={0: 0.0001, 1: 0.5}.get([both, nano].index(r["routes"]), r["cost_usd"]))
               if r["routes"] in (both, nano) else r for r in rows]
    assert mean(flipped, nano) > mean(flipped, both) and mean(rows, nano) < mean(rows, both)
    (tmp_path / "flipped.jsonl").write_text("".join(json.dumps(r) + "\n" for r in flipped), encoding="utf-8")
    stats = tmp_path / "flipped-stats.json"
    code, _, _ = run(capsys, ["calibrate", "--results", str(tmp_path / "flipped.jsonl"), "--stats", str(stats),
                              "--workflows", str(demo / "workflows.json")])
    assert code == 0
    argv = base(demo) + ["--json"]
    argv[argv.index("--stats") + 1] = str(stats)
    code, out, _ = run(capsys, argv)
    data = json.loads(out)
    # approx: from 3.12 `sum` adds floats with compensation, the command's running sum does not (gates iter 616)
    assert code == 0 and data["current_mean_cost"] == pytest.approx(mean(rows, both), rel=1e-12)
    assert data["challenger_mean_cost"] == pytest.approx(mean(rows, nano), rel=1e-12)
    assert data["cheaper"] is True
    code, out, _ = run(capsys, base(demo, current=NANO_MID, challenger=BOTH_MID, margin="0.5") + ["--json"])
    assert code == 0 and json.loads(out)["cheaper"] is False


def test_it_prints_promote_hold_or_insufficient_overlap_and_writes_no_file(demo, tmp_path, capsys):  # noqa: F811
    says("and prints `promote`, `hold` or `insufficient_overlap`, writing no file;")
    # 4.7 states the three decisions, the first rule that applies; the paragraph names them all
    design = read("DESIGN.md")
    assert design.count("- The decision, the first rule that applies: `n < min_pairs` gives `insufficient_overlap` ") == 1
    rows = [json.loads(x) for x in (demo / "runs-items.jsonl").read_text(encoding="utf-8").splitlines()]
    few = tmp_path / "few.jsonl"   # items q00 to q09 alone: 10 pairs, under the workflow's min_samples of 30
    few.write_text("".join(json.dumps(r) + "\n" for r in rows if int(r["item"][1:]) < 10), encoding="utf-8")
    before = {p.name: p.read_bytes() for p in demo.iterdir()}
    seen = []
    for margin, results in (("0.10", None), ("0.05", None), ("0.10", few)):
        for extra in ([], ["--json"]):
            argv = base(demo, margin=margin) + extra
            if results is not None:
                argv[argv.index("--results") + 1] = str(results)
            code, out, err = run(capsys, argv)
            assert (code, err) == (0, "")
            if extra:
                data = json.loads(out)
                seen.append((data["decision"], data["pairs"], data["min_pairs"]))
            else:
                [line] = [x for x in out.splitlines() if x.startswith("decision:")]
                seen.append(line.split()[1])
    assert seen == ["promote", ("promote", 60, 30), "hold", ("hold", 60, 30),
                    "insufficient_overlap", ("insufficient_overlap", 10, 30)]
    assert {p.name: p.read_bytes() for p in demo.iterdir()} == before


def test_it_exits_3_when_the_workflow_does_not_admit_the_challenger_on_the_stats_file(demo, tmp_path,  # noqa: F811
                                                                                      capsys):
    says("it exits 3 when the workflow does not admit the challenger on the `--stats` file")
    code, out, err = run(capsys, base(demo, challenger=BOTH_NANO))
    assert (code, out) == (3, "") and err.endswith(": below_bar\n")
    # a stats file with no run of the challenger, here none at all, is insufficient_samples
    argv = base(demo)
    argv[argv.index("--stats") + 1] = str(tmp_path / "missing.json")
    code, out, err = run(capsys, argv)
    assert (code, out) == (3, "") and err.endswith(": insufficient_samples\n")


def test_the_one_pointer_is_to_section_10_where_the_command_is_stated():
    assert PARAGRAPH.count("`DESIGN.md`") == 1 and PARAGRAPH.endswith(" (`DESIGN.md` 10).")
    design = read("DESIGN.md")
    ten = design[design.index("## 10. "):design.index("## 11. ")]
    assert ten.count("\n- v1.745 `promote --workflow W --workflows FILE ") == 1


# ---- the spec ---------------------------------------------------------------------------------------------

def test_design_changelog_and_note_state_v1_746():
    design = read("DESIGN.md")
    five2 = design[design.index("### 5.2 "):design.index("### 5.3 ")]
    lines = five2.splitlines()
    [mine] = [x for x in lines if x.startswith("- v1.746 README paired whole runs (row CHAIN4d, ")]
    assert lines[lines.index(mine) - 1].startswith("- v1.738 README workflow run counts (row DOC57, ")
    for kept in ("`## Route each step of a workflow` ends with one paragraph of at most v1.724's 600 bytes",
                 "right after the `Executor.call_workflow` paragraph (v1.737 and v1.738), in the room v1.728 kept "
                 "for row CHAIN4",
                 "`" + COMMAND + "` (10 v1.745)",
                 "The paragraph is 556 bytes, so with its blank line the section is 4,319 bytes, 681 under its "
                 "5,000-byte cap, which stays",
                 "`promote`, `hold` or `insufficient_overlap`, the three values of `PromotionCheck.decision` (4.7)",
                 "(review iter-616 must-fix 1: v1.746 first named two)",
                 "(1,136 bytes with its blank line), so row DOC59's transcript states a higher cap in this "
                 "subsection first (v1.728)",
                 "`## Running it in production` keeps its 26,724 bytes",
                 "(tests/test_readme_trim.py `ADDED_V1_746`)", "Tests (tests/test_promote_workflow_docs.py): ",
                 "(row CHAIN6; the SCOUT iter 410 rule)",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert mine.isascii() and len(mine.encode("utf-8")) <= 6_000
    assert "\u2014" not in mine and "\u2013" not in mine
    # 4.8 v1.743's, 7 v1.744's and 10 v1.745's Not-in-this-version clauses point to this bullet
    assert design.count("row CHAIN4d, which v1.746 adds in 5.2)") == 3
    assert design.count("(row CHAIN4d, which v1.746 adds in 5.2)") == 2
    assert design.count("; the README sentence and paragraph are row CHAIN4d, which v1.746 adds in 5.2).") == 1
    body = "\n".join(design.splitlines()[3:])   # the Status line names the row as the version's own
    assert "(row CHAIN4d);" not in body and "(row CHAIN4d)." not in body and "are row CHAIN4d)" not in body
    assert "602 bytes held since v1.728 (row CHAIN4d)" not in design
    status = design.splitlines()[2]
    # until v1.747 it led; from v1.747 (row CHAIN6a) it came second, and its line was the one before the last
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    # until v1.751 its clause was the line's last; from v1.751 (row DOC59a) it has left the line, so it is in
    # CHANGELOG.md alone and v1.747's (row CHAIN6a) ended the line, from v1.752 (row DOC59b) v1.748's (row CHAIN6b)
    assert "; v1.746, " not in status and "(row CHAIN4d)" not in status
    assert "; v1.745, " not in status  # from v1.750 (row DEMO1) v1.745's clause has left the line
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")  # the oldest clause kept ends it
    assert status.isascii() and len(status.encode("utf-8")) <= 6_000
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    # from v1.749 (row CHAIN6c) each line below is one further from the end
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
    assert changelog[-459].startswith("- v1.746 (2026-11-30): docs and tests (5.2, row CHAIN4d). ")
    assert changelog[-459].count("The paragraph is 556 bytes and the section 4,319, under its 5,000 cap; ") == 1
    assert changelog[-459].isascii() and len(changelog[-459].encode("utf-8")) <= 600
    assert changelog[-460].startswith("- v1.745 (2026-11-30): ")
    # the Harvey line keeps its v1.745 words and its change (row CHAIN6), until v1.748 (row CHAIN6b) names the checks
    note = read("research/production-lessons.md")
    assert note.count("and from v1.745 `model-routing promote --workflow` runs that check from the command line. "
                      "From v1.747 a workflow names the earlier step each step checks, ") == 1
    assert "v1.746" not in note
