"""DESIGN 5.2 v1.754 (row DOC61, review iter-619 nit 2): v1.748's paragraph on `checks` in README's `## Route each
step of a workflow` names `promote --workflow` among what the checks refuse (10 v1.749), right after
`select-workflow`'s refusal, and says each of the two commands reads the families from its `--registry` and refuses
one on a model that registry lacks (4.8 v1.747's `generator_unknown`); its pointer names 10 too. The clause fits under
the paragraph's 600-byte cap, in the room 5.2 v1.752 states for row DOC61. Every other README byte keeps v1.753's.
"""

import hashlib
import re
from pathlib import Path

from test_readme import runner
from test_readme_production import cap_problems, paragraphs
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
from test_readme_trim import ADDED_V1_824  # v1.824 (row E28b)
from test_readme_trim import GROWN_V1_832  # v1.832 (row E28d)
from test_readme_trim import (ADDED_V1_762, ADDED_V1_771, CUT_V1_773, ADDED_V1_774, ADDED_V1_776, ADDED_V1_781, ADDED_V1_782, ADDED_V1_783, without_v1_759, ADDED_V1_757, ADDED_V1_758, ADDED_V1_804, ADDED_V1_807, DEMO_PROMOTE_COMMAND_V1_758, CHECKS_LEAD_V1_748, CLAUSE_AFTER_V1_754, CLAUSE_V1_754, GROWN_V1_754, POINTER_V1_748,
                              POINTER_V1_754, PRODUCTION, README_SHA256_V1_752, README_SHA256_V1_753, WORKFLOWS,
                              WORKFLOWS_CAP, WORKFLOW_CAP_V1_724, size, subsection, without_v1_753, without_v1_754,
                              workflow_paragraphs)
from test_readme_trim import ADDED_V1_850  # v1.850 (row DOC70)
from test_readme_trim import GROWN_V1_851  # v1.851 (row T115)
from test_readme_trim import GROWN_V1_852  # v1.852 (row T116)
from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import ADDED_V1_875, GROWN_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)
from test_readme_trim import ADDED_V1_889  # v1.889 (row DOC79)
from test_readme_trim import ADDED_V1_897  # v1.897 (row DOC81)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
CALIBRATE = ("calibrate --results demo-run/workflow-runs.jsonl --stats demo-run/workflow-stats.json "
             "--workflows demo-run/workflows.json")
PROMOTE = ("promote --workflow demo_review --workflows demo-run/workflows.json --tasks demo-run/workflow-tasks.json "
           "--stats demo-run/workflow-stats.json --results demo-run/workflow-runs.jsonl --margin 0")
REGISTRY = ["--registry", "demo-run/models.json"]
PICK = "demo_extract=demo/birch-nano,demo_verify=demo/atlas-mid"
MID = "demo_extract=demo/atlas-mid,demo_verify=demo/atlas-mid"
FAMILY = "demo_extract=demo/atlas-max,demo_verify=demo/atlas-mid"
# 5.2 v1.752's room for this row's clause and for row DEMO2's sentence and transcript
DOC61_V1_752, DEMO2_V1_752 = 200, 2_000


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def checks_paragraph(text):
    [found] = [p for p in paragraphs(text, WORKFLOWS) if p.startswith(CHECKS_LEAD_V1_748)]
    return found


def says(words):
    assert checks_paragraph(read("README.md")).count(words) == 1, words


def files(root):
    """Every file under ``root`` with its bytes, so a run that writes or changes one is seen (review iter-625 nit 6)."""
    return {str(f.relative_to(root)): f.read_bytes() for f in sorted(root.rglob("*")) if f.is_file()}


def refusal(challenger):
    return f"error: challenger {challenger.replace(',', ', ')} is not admitted on workflow demo_review: "


# ---- the clause, its place and its bytes ---------------------------------------------------------------------------

def test_the_clause_follows_select_workflow_s_refusal_in_v1_748_s_paragraph():
    text = read("README.md")
    paragraph = checks_paragraph(text)
    assert paragraph.count(CLAUSE_AFTER_V1_754 + CLAUSE_V1_754 + " and `Executor.call_workflow(") == 1
    assert text.count(CLAUSE_V1_754) == 1 and paragraph.endswith(" and its fallbacks skip them " + POINTER_V1_754)
    assert text.count(POINTER_V1_754) == 1 and POINTER_V1_748 not in paragraph
    assert len(CLAUSE_V1_754.encode("utf-8")) == 119 <= DOC61_V1_752 and GROWN_V1_754 == 119 + 4 == 123
    assert len(paragraph.encode("utf-8")) == 476 + GROWN_V1_754 == 599 <= WORKFLOW_CAP_V1_724 == 600
    assert paragraph.isascii() and "\u2014" not in paragraph and "\u2013" not in paragraph and "\n" not in paragraph
    assert "v1." not in paragraph and paragraph.count("`DESIGN.md`") == 1
    # it stays where v1.748 put it, after v1.746's on `promote --workflow`: the fourth paragraph from the section's
    # end until v1.757 (row DOC62) adds one after them, the fifth from then
    found = paragraphs(text, WORKFLOWS)
    # and from v1.758 (row DEMO2) a sentence and a transcript after them, the seventh from then
    assert found[-7] == paragraph and found[-8].startswith("Before a cheaper combination replaces the pick, ")
    assert found[-8].count("it exits 3 when the workflow does not admit the challenger") == 1
    # the helpers read it as v1.753 left it, at its 476 bytes
    assert len(workflow_paragraphs(text)[-1].encode("utf-8")) == 476 and CLAUSE_V1_754 not in without_v1_754(text)


# ---- each claim on a fresh demo run --------------------------------------------------------------------------------

def test_promote_workflow_refuses_such_a_challenger_whatever_its_runs(tmp_path, monkeypatch, capsys):
    says("`promote --workflow` such a challenger")
    monkeypatch.chdir(tmp_path)
    run = runner(capsys)
    assert run(["demo", "--out", "./demo-run"])[0] == 0 and run(CALIBRATE.split())[0] == 0
    before = files(tmp_path)
    # `demo/atlas-mid` at both steps passes 59 of 60 runs, over the bar, and is refused as one model at both steps
    assert run(PROMOTE.split() + ["--current", PICK, "--challenger", MID] + REGISTRY) == (
        3, "", refusal(MID) + "generator\n")
    # one family at both steps, a combination with no run in the demo: the reason is the rule's, not insufficient_samples
    assert run(PROMOTE.split() + ["--current", PICK, "--challenger", FAMILY] + REGISTRY) == (
        3, "", refusal(FAMILY) + "generator_family\n")
    # the current combination is not checked: the pick as challenger against `demo/atlas-mid` at both steps passes
    # the rule and the admission and, from v1.758 (row DEMO2, 11 v1.758), whose run lines carry an `item`, pairs
    # on all 60 items, where it stopped at the pairing with exit 2; at margin 0 it holds
    code, out, err = run(PROMOTE.split() + ["--current", MID, "--challenger", PICK] + REGISTRY)
    assert (code, err) == (0, "") and "\ndecision:             hold\n" in out and "\npairs:                60\n" in out
    assert files(tmp_path) == before


def test_each_reads_families_from_its_registry_and_refuses_one_on_a_model_it_lacks(tmp_path, monkeypatch, capsys):
    says("(each reading families from `--registry` and refusing one on a model it lacks)")
    monkeypatch.chdir(tmp_path)
    run = runner(capsys)
    assert run(["demo", "--out", "./demo-run"])[0] == 0 and run(CALIBRATE.split())[0] == 0
    before = files(tmp_path)
    # without `--registry` the packaged registry lacks the demo's models: the pick the rule passes is refused too
    assert run(PROMOTE.split() + ["--current", MID, "--challenger", PICK]) == (
        3, "", refusal(PICK) + "generator_unknown\n")
    assert run(PROMOTE.split() + ["--current", PICK, "--challenger", MID]) == (
        3, "", refusal(MID) + "generator_unknown\n")
    # and `select-workflow` without it marks all three combinations so, where its README transcript passes it
    select = ("select-workflow demo_review --workflows demo-run/workflows.json --tasks demo-run/workflow-tasks.json "
              "--stats demo-run/workflow-stats.json")
    code, out, err = run(select.split())
    assert (code, out) == (3, "") and len(re.findall(r"  generator_unknown\n", err)) == 3
    code, out, err = run(select.split() + REGISTRY)
    assert (code, err) == (0, "") and "chosen:    demo_extract=demo/birch-nano, demo_verify=demo/atlas-mid\n" in out
    assert read("README.md").count("$ model-routing " + select + " --registry demo-run/models.json\n") == 1
    assert files(tmp_path) == before


# ---- the cap and its room, and every other byte ---------------------------------------------------------------------

def test_the_section_is_under_its_cap_with_the_room_v1_752_states_for_demo2():
    text = read("README.md")
    assert size(text, WORKFLOWS) - ADDED_V1_757 - ADDED_V1_758 - ADDED_V1_897 == 6_662 == 6_539 + GROWN_V1_754 <= WORKFLOWS_CAP == 9_000
    assert cap_problems(text, WORKFLOWS_CAP, WORKFLOWS) == []
    assert WORKFLOWS_CAP - size(text, WORKFLOWS) + ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_897 == 2_338 >= DEMO2_V1_752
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


def test_every_other_readme_byte_keeps_v1_753_s():
    text = read("README.md")
    v1_753 = without_v1_754(text)
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.824 (row E28b): ADDED_V1_824, its RouterBench sentence (tests/test_evidence_routerbench_rate_limits.py)
    # v1.832 (row E28d): GROWN_V1_832, its evidence sentence and RouterBench Regenerate line (tests/test_evidence_workflow.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): GROWN_V1_875, its words on a limiter of your own in the rate-limit paragraph and the Limitations line (tests/test_readme_limiter_v1_875.py)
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
    # v1.889 (row DOC79): ADDED_V1_889, its bullet on the adapter's redaction (tests/test_readme_redaction_v1_889.py)
    # v1.897 (row DOC81): ADDED_V1_897, its paragraph on the run's deadline (tests/test_readme_workflow_deadline_v1_897.py)
    # v1.919 (row DOC91): ADDED_V1_919, its `--panel-oracle-k` bullet in the evaluate subsection (tests/test_readme_panel_bound_v1_919.py)
    # v1.922 (row ENSEMBLE4c): GROWN_V1_922, the `--panel-oracle-k` bullet's LLMRouterBench words (tests/test_readme_panel_bound_v1_922.py)
    assert len(text.encode("utf-8")) - len(v1_753.encode("utf-8")) == GROWN_V1_754 + ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_762 + ADDED_V1_771 - CUT_V1_773 + ADDED_V1_774 + ADDED_V1_776 + ADDED_V1_781 + ADDED_V1_782 + ADDED_V1_783 + ADDED_V1_804 + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + GROWN_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980 + ADDED_V1_919 + GROWN_V1_922 + ADDED_V1_889 + ADDED_V1_897 + ADDED_V1_807 + ADDED_V1_824 + GROWN_V1_832  # from v1.773 (row P2c3) less CUT_V1_773, the bytes it took out of the evidence summary
    assert hashlib.sha256(v1_753.encode("utf-8")).hexdigest() == README_SHA256_V1_753
    assert hashlib.sha256(without_v1_753(text).encode("utf-8")).hexdigest() == README_SHA256_V1_752
    # every README transcript keeps its bytes: the clause is in no fenced block
    # but v1.758's `promote --workflow` transcript (row DEMO2), which v1_753 is read without
    # and from v1.759 (row CHAIN8) v1.752's error line, restated in place, which without_v1_759 puts back
    assert [b for b in without_v1_759(text).split("```")[1::2]
            if not b.startswith("text\n" + DEMO_PROMOTE_COMMAND_V1_758 + "\n")] == v1_753.split("```")[1::2]


# ---- the spec, the changelog and the Status line --------------------------------------------------------------------

def test_the_spec_and_changelog_state_v1_754_and_its_clause_has_left_the_status_line():
    # named test_the_spec_changelog_and_status_state_v1_754 until row T131a (at v1.1134, review iter-1124 should-fix 2)
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines() if line.startswith("- v1.754 README promote checks (row DOC61, ")]
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.753 README workflow run rules (row DOC60, ")
    for kept in ("v1.748's paragraph on `checks` in `## Route each step of a workflow` gains one clause, in the room "
                 "v1.752 states for row DOC61",
                 "that `promote --workflow` refuses such a challenger (10 v1.749: before its admission and whatever "
                 "its runs",
                 "refuses one on a model that registry lacks (4.8 v1.747's `generator_unknown`",
                 "It says challenger, since the command checks no current combination (10 v1.749).",
                 "Why in v1.748's paragraph and not a paragraph of its own",
                 "The clause is 119 bytes and the pointer grows by 4, so the paragraph goes from 476 to 599 bytes, "
                 "under v1.724's 600, and the section from 6,539 to 6,662 of its 9,000-byte cap (v1.752), 2,338 of "
                 "room, which still holds the 2,000 v1.752 states for row DEMO2",
                 "the README with v1.748's paragraph back at its 476 bytes has v1.753's sha256",
                 "Tests (tests/test_promote_workflow_checks_docs.py)",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert mine.isascii() and "\u2014" not in mine and "\u2013" not in mine and len(mine.encode("utf-8")) <= 6_000
    ten = design[design.index("\n## 10. CLI"):design.index("\n## 11. Demo")]
    assert ten.count("so README was unchanged at this version; from v1.754 v1.748's paragraph names the command, with "
                     "its `--registry`, among what the checks refuse (row DOC61, 5.2 v1.754).") == 1
    assert "so README is unchanged, and so is `research/production-lessons.md`." not in design
    assert design.count("and which README shows in no transcript (row DEMO2), though from v1.754 it says the command "
                        "reads `--registry` for the rule (row DOC61, 5.2 v1.754)") == 1
    status = design.splitlines()[2]
    # until v1.755 it led; from v1.755 (row CHAIN7) it came second, and from v1.756 (row GATE2) third
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    # from v1.759 (row CHAIN8) its clause is in CHANGELOG.md alone, and v1.755's ended the line
    assert "v1.754, docs and tests: README's paragraph on a workflow's `checks` names " not in status
    assert "; v1.753, docs and tests: " not in status  # from v1.758 (row DEMO2) v1.754's clause ended the line
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.1202", "v1.1201", "v1.1200", "v1.1199", "v1.1198"]
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and "(row CHAIN6c)" not in status  # the oldest clause kept ends it
    assert status.isascii() and len(status.encode("utf-8")) <= 6_000
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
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
    assert changelog[-449].startswith("- v1.754 (2026-12-01): docs and tests (5.2, 10, row DOC61). ")
    assert changelog[-449].count("The paragraph is 599 bytes and the section 6,662 of its 9,000; every other README "
                               "byte keeps v1.753's.") == 1
    assert changelog[-449].isascii() and len(changelog[-449].encode("utf-8")) <= 600
    assert changelog[-450].startswith("- v1.753 (2026-12-01): ")
