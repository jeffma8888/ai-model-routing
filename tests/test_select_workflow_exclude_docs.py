"""DESIGN 5.2 v1.752 (row DOC59b, the README part of row DOC59): README's `## Route each step of a workflow` ends with
a sentence and the first README transcript to end with `$ echo $?` (12.5 v1.751): v1.750's `select-workflow` command
on the demo with `--exclude demo/birch-nano`, which admits no combination, the two with that model `excluded_model`
(4.8 v1.739) and the third `generator` (4.8 v1.747), and exits 3 with its error line and table on stderr. 5.2 v1.752
first raises the section's cap from 5,000 to 9,000 bytes and states what the room holds for rows DOC60, DOC61 and
DEMO2. Every other README byte keeps v1.751's.

From v1.759 (row CHAIN8, 4.8 v1.759) the error line names each reason with its count, the sentence's last clause
restated to match in as many fewer bytes, so SENTENCE and BLOCK are v1.759's and SENTENCE_V1_752 and BLOCK_V1_752
the bytes v1.752 added, which without_v1_759 puts back.
"""

import hashlib
import re
from pathlib import Path

import pytest
from test_readme import ECHO, block_parts, block_problems, runner
from test_readme_production import cap_problems, paragraphs
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import (ADDED_V1_762, ADDED_V1_771, CUT_V1_773, ADDED_V1_774, ADDED_V1_776, ADDED_V1_781, ADDED_V1_782, ADDED_V1_783, DEMO_PROMOTE_COMMAND_V1_758, DEMO_PROMOTE_LEAD_V1_758, ADDED_V1_757, ADDED_V1_758, PROMOTE_RULES_LEAD_V1_757, ADDED_V1_752, ADDED_V1_753, ADDED_V1_804, ADDED_V1_807, CHECKS_LEAD_V1_748, EXCLUDE_BLOCK_V1_752,
                              EXCLUDE_BYTES_V1_752, EXCLUDE_COMMAND_V1_752, EXCLUDE_LEAD_V1_752, GROWN_V1_754, PRODUCTION,
                              README_SHA256_V1_751, README_SHA256_V1_752, README_SHA256_V1_758, RULES_LEAD_V1_753, WORKFLOWS,
                              WORKFLOWS_CAP, WORKFLOWS_CAP_V1_727, WORKFLOW_CAP_V1_724, size, subsection,
                              without_v1_752, without_v1_753, without_v1_754, without_v1_759, EXCLUDE_CLAUSE_V1_752,
                              EXCLUDE_CLAUSE_V1_759, EXCLUDE_ERROR_V1_752, EXCLUDE_ERROR_V1_759, GROWN_V1_759)

from model_routing import NoModelClearsBar, Registry, Router, calibrate_from_results, load_records, load_tasks
from model_routing import load_workflows, run_demo
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
from test_readme_trim import ADDED_V1_824  # v1.824 (row E28b)
from test_readme_trim import GROWN_V1_832  # v1.832 (row E28d)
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
NANO, MID = "demo/birch-nano", "demo/atlas-mid"
STEPS = ("demo_extract", "demo_verify")
SENTENCE = ("With `--exclude demo/birch-nano` the same `select-workflow` command admits no combination: the two with "
            "that model show `excluded_model` and the third `generator`, so it exits 3 with nothing on stdout and its "
            "error line and table on stderr, the line counting the reasons that refused all three:")
ERROR = EXCLUDE_ERROR_V1_759
TABLE = (
    "routes                                                     runs   quality_lb  mean_cost_usd  reason\n"
    "---------------------------------------------------------  -----  ----------  -------------  --------------\n"
    "demo_extract=demo/atlas-mid, demo_verify=demo/atlas-mid    59/60  0.911       0.008000       generator\n"
    "demo_extract=demo/birch-nano, demo_verify=demo/atlas-mid   57/60  0.863       0.004200       excluded_model\n"
    "demo_extract=demo/birch-nano, demo_verify=demo/birch-nano  42/60  0.575       0.000400       excluded_model\n")
BLOCK = "```text\n" + EXCLUDE_COMMAND_V1_752 + "\n" + ERROR + "\n" + TABLE + ECHO + "\n3\n```"
# v1.759 (row CHAIN8): the bytes v1.752 added, before its clause and error line were restated
SENTENCE_V1_752 = SENTENCE[:-len(EXCLUDE_CLAUSE_V1_759)] + EXCLUDE_CLAUSE_V1_752
BLOCK_V1_752 = BLOCK.replace(EXCLUDE_ERROR_V1_759, EXCLUDE_ERROR_V1_752, 1)
CALIBRATE = ("$ model-routing calibrate --results demo-run/workflow-runs.jsonl --stats demo-run/workflow-stats.json "
             "--workflows demo-run/workflows.json")
# 5.2 v1.752: the room the new cap leaves, and what it holds: a paragraph for row DOC60, a clause for row DOC61 and
# row DEMO2's sentence and `promote --workflow` transcript with any rows a fourth demo combination adds
DOC60_V1_752, DOC61_V1_752, DEMO2_V1_752 = WORKFLOW_CAP_V1_724 + 2, 200, 2_000


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def says(words):
    assert SENTENCE.count(words) == 1, words


# ---- the sentence and the transcript, their place and their bytes ---------------------------------------------------

def test_the_sentence_then_the_transcript_end_the_section_right_after_the_paragraph_on_checks():
    text = read("README.md")
    found = paragraphs(text, WORKFLOWS)
    # from v1.753 (row DOC60) a paragraph follows the transcript and ends the section, which without_v1_753
    # leaves out, so the sentence and the transcript end the section as at v1.752; from v1.757 (row DOC62) a second
    # paragraph follows that one, which without_v1_753 leaves out too (through without_v1_754 and without_v1_757)
    # and from v1.758 (row DEMO2) a sentence and a transcript follow those two (without_v1_758)
    assert found[-4].startswith(RULES_LEAD_V1_753) and found[-3].startswith(PROMOTE_RULES_LEAD_V1_757)
    assert found[-7].startswith(CHECKS_LEAD_V1_748) and found[-6] == SENTENCE and found[-5] == BLOCK
    assert found[-2].startswith(DEMO_PROMOTE_LEAD_V1_758) and found[-1].startswith("```text\n" + DEMO_PROMOTE_COMMAND_V1_758)
    assert text.count(SENTENCE) == 1 and text.count(BLOCK) == 1 and SENTENCE.startswith(EXCLUDE_LEAD_V1_752)
    # from v1.754 (row DOC61) v1.748's paragraph grows in place, and without_v1_753 reads it as v1.753 left it
    # from v1.759 (row CHAIN8) without_v1_753 reads through without_v1_759, so it holds v1.752's two
    assert without_v1_753(text).count("\n\n" + paragraphs(without_v1_754(text), WORKFLOWS)[-4] + "\n\n" + SENTENCE_V1_752 + "\n\n"
                                      + BLOCK_V1_752 + "\n\n## Evidence: held-out results on public data\n") == 1
    assert len(SENTENCE_V1_752.encode("utf-8")) == EXCLUDE_BYTES_V1_752 == 318 and SENTENCE_V1_752.endswith(":")
    assert len(BLOCK_V1_752.encode("utf-8")) == EXCLUDE_BLOCK_V1_752 == 841
    # v1.759: the clause 24 bytes shorter and the error line 24 longer, so the two keep v1.752's 1,159 bytes
    assert (len(SENTENCE.encode("utf-8")), len(BLOCK.encode("utf-8"))) == (294, 865) and GROWN_V1_759 == 0
    assert SENTENCE.endswith(", " + EXCLUDE_CLAUSE_V1_759) and SENTENCE.count(EXCLUDE_CLAUSE_V1_759) == 1
    assert ADDED_V1_752 == 318 + 2 + 841 + 2 == 1_163
    for words in (SENTENCE, BLOCK):
        assert words.isascii() and "\u2014" not in words and "\u2013" not in words
    assert "v1." not in SENTENCE and "\n" not in SENTENCE and "`DESIGN.md`" not in SENTENCE


def test_the_command_is_v1_750s_with_the_exclusion_and_the_block_shows_its_code():
    text = read("README.md")
    firsts = re.findall(r"^```text\n(\$ model-routing select-workflow [^\n]*)", text, re.M)
    # v1.750's `select-workflow` command, then this one, the README's sixteenth and last transcript
    assert firsts == [EXCLUDE_COMMAND_V1_752[:-len(" --exclude demo/birch-nano")], EXCLUDE_COMMAND_V1_752]
    every = re.findall(r"^```text\n\$ model-routing [^\n]*", text, re.M)
    # from v1.758 (row DEMO2) the `promote --workflow` one follows it, the seventeenth and last
    assert len(every) == 17 and every[15] == "```text\n" + EXCLUDE_COMMAND_V1_752
    # the first block to end with `$ echo $?` and the code (12.5 v1.751), stdout being empty
    assert text.count("\n" + ECHO + "\n") == 1
    argv, code, lines = block_parts(BLOCK[len("```text\n"):-len("```")])
    assert argv[:2] == ["select-workflow", "demo_review"] and argv[-2:] == ["--exclude", NANO]
    assert code == 3 and lines == [ERROR] + TABLE.rstrip("\n").split("\n") and len(lines) == 6


# ---- each claim on a fresh demo run --------------------------------------------------------------------------------

def test_a_fresh_demo_run_gives_the_transcript_and_the_same_command_without_the_exclusion_picks(
        tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    capsys.readouterr()
    run = runner(capsys)
    assert run(["demo", "--out", "./demo-run"])[0] == 0
    assert run(CALIBRATE.split()[2:])[0] == 0
    assert block_problems(BLOCK[len("```text\n"):-len("```")], run) == []
    code, out, err = run(EXCLUDE_COMMAND_V1_752.split()[2:])
    says("so it exits 3 with nothing on stdout and its error line and table on stderr")
    assert (code, out) == (3, "") and err == ERROR + "\n" + TABLE
    # "the same `select-workflow` command": without the exclusion it picks and exits 0
    code, out, err = run(EXCLUDE_COMMAND_V1_752.split()[2:-2])
    assert (code, err) == (0, "") and "chosen:    demo_extract=demo/birch-nano, demo_verify=demo/atlas-mid\n" in out


def test_the_exclusion_and_the_check_refuse_all_three_and_the_line_counts_their_reasons(tmp_path):
    run_demo(tmp_path)
    workflows = load_workflows(tmp_path / "workflows.json")
    stats = calibrate_from_results(load_records(tmp_path / "workflow-runs.jsonl"), workflows=workflows)
    router = Router(Registry.load(tmp_path / "models.json"), load_tasks(tmp_path / "workflow-tasks.json"), stats)
    with pytest.raises(NoModelClearsBar) as caught:
        router.select_workflow(workflows["demo_review"], "cost_effective", exclude_models=[NANO])
    reasons = {c.routes: c.reason for c in caught.value.candidates}
    says("admits no combination: the two with that model show `excluded_model` and the third `generator`")
    assert [reasons[tuple(zip(STEPS, r))] for r in ((NANO, NANO), (NANO, MID), (MID, MID))] == [
        "excluded_model", "excluded_model", "generator"]
    # `demo/birch-nano` at both steps is one model at the checked and checking step too, but the screen comes first
    # (4.8 v1.739), and its 42 of 60 are under the bar, yet no combination shows `below_bar`
    says("the line counting the reasons that refused all three")
    assert "below_bar" not in reasons.values() and str(caught.value) == ERROR[len("error: "):]
    assert str(caught.value).endswith("(3 weighed: 2 excluded_model, 1 generator)")
    assert [c.successes for c in caught.value.candidates if c.routes == tuple(zip(STEPS, (NANO, NANO)))] == [42]
    # either screen alone leaves the pick or the other's refusals: the check alone admits the mixed combination
    assert router.select_workflow(workflows["demo_review"], "cost_effective").chosen.routes == tuple(zip(STEPS, (NANO, MID)))


# ---- the cap and its room, and every other byte ---------------------------------------------------------------------

def test_the_section_is_under_the_cap_5_2_v1_752_raises_with_the_room_it_states():
    text = read("README.md")
    # from v1.753 (row DOC60) a paragraph of DOC60's 602 bytes of room ends the section, which the bytes and the
    # room below take out (without_v1_753), and the section with it is still under the cap v1.752 raises
    v1_752 = without_v1_753(text)
    assert size(v1_752, WORKFLOWS) == 6_099 == 4_936 + ADDED_V1_752
    # v1.754 (row DOC61): v1.748's paragraph on `checks` grows in place by GROWN_V1_754 (tests/test_promote_workflow_checks_docs.py)
    assert size(text, WORKFLOWS) - ADDED_V1_757 - ADDED_V1_758 - ADDED_V1_897 == 6_662 == 6_099 + ADDED_V1_753 + GROWN_V1_754 <= WORKFLOWS_CAP == 9_000
    assert WORKFLOWS_CAP_V1_727 == 5_000 < size(v1_752, WORKFLOWS) <= WORKFLOWS_CAP == 9_000
    assert cap_problems(text, WORKFLOWS_CAP, WORKFLOWS) == []
    assert cap_problems(v1_752, WORKFLOWS_CAP_V1_727, WORKFLOWS) == [
        f"`{WORKFLOWS}` is 6,099 bytes, over its 5,000-byte cap"]
    room = WORKFLOWS_CAP - size(v1_752, WORKFLOWS)
    assert room == 2_901 >= DOC60_V1_752 + DOC61_V1_752 + DEMO2_V1_752 == 602 + 200 + 2_000 == 2_802
    assert ADDED_V1_753 <= DOC60_V1_752 and WORKFLOWS_CAP - size(text, WORKFLOWS) + ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_897 == 2_338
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


def test_every_other_readme_byte_keeps_v1_751s():
    text = read("README.md")
    # from v1.753 (row DOC60) without_v1_752 reads through without_v1_753, so the paragraph it added is out too
    v1_751 = without_v1_752(text)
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
    assert len(text.encode("utf-8")) - len(v1_751.encode("utf-8")) == ADDED_V1_752 + ADDED_V1_753 + GROWN_V1_754 + ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_762 + ADDED_V1_771 - CUT_V1_773 + ADDED_V1_774 + ADDED_V1_776 + ADDED_V1_781 + ADDED_V1_782 + ADDED_V1_783 + ADDED_V1_804 + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + GROWN_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980 + ADDED_V1_919 + GROWN_V1_922 + ADDED_V1_889 + ADDED_V1_897 + ADDED_V1_807 + ADDED_V1_824 + GROWN_V1_832  # from v1.773 (row P2c3) less CUT_V1_773, the bytes it took out of the evidence summary
    assert hashlib.sha256(v1_751.encode("utf-8")).hexdigest() == README_SHA256_V1_751
    assert hashlib.sha256(without_v1_753(text).encode("utf-8")).hexdigest() == README_SHA256_V1_752
    # v1.759 (row CHAIN8): the README less its restated clause and error line has v1.758's bytes
    assert hashlib.sha256(without_v1_759(text).encode("utf-8")).hexdigest() == README_SHA256_V1_758
    # from v1.762 (row DEL3a) without_v1_759 takes out the paragraph on the depth cap too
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
    assert len(without_v1_759(text).encode("utf-8")) == len(text.encode("utf-8")) - ADDED_V1_762 - ADDED_V1_771 + CUT_V1_773 - ADDED_V1_774 - ADDED_V1_776 - ADDED_V1_781 - ADDED_V1_782 - ADDED_V1_783 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - GROWN_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - ADDED_V1_1077 - ADDED_V1_980 - ADDED_V1_919 - GROWN_V1_922 - ADDED_V1_889 - ADDED_V1_897 - ADDED_V1_807 - ADDED_V1_824 - GROWN_V1_832  # it puts back v1.773's cut


# ---- the spec, the changelog and the Status line --------------------------------------------------------------------

def test_the_spec_and_changelog_state_v1_752_and_its_clause_has_left_the_status_line():
    # named test_the_spec_changelog_and_status_state_v1_752 until row T131a (at v1.1134, review iter-1124 should-fix 2)
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines() if line.startswith("- v1.752 README refusal transcript (row DOC59b, ")]
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.750 README demo check (row DEMO1; ")
    for kept in ("ends with one sentence and one transcript, right after v1.748's paragraph on `checks`",
                 "the two combinations with that model show `excluded_model`",
                 "the screen comes before the check, so `demo/birch-nano` at both steps shows it and not `generator`",
                 "the error line names the bar though the exclusion and the check refused all three",
                 "`no combination of workflow 'demo_review' clears its bar 0.8 (3 weighed)`",
                 "(row CHAIN8 words one that names the refusals)",
                 "The transcript is the first README block to end with `$ echo $?` and `3` (12.5 v1.751), its six "
                 "lines the error line and the table from stderr, stdout being empty",
                 "the README holds sixteen transcripts, the new one last",
                 "The sentence is 318 bytes and the transcript 841, so with their blank lines they add 1,163 bytes",
                 "the section is 6,099 bytes, over v1.727's 5,000-byte cap, so this version states the cap first: "
                 "9,000 bytes, which leaves 2,901 of room after the 6,099",
                 "for row DOC60 (602), a clause of at most 200 bytes for row DOC61, and at most 2,000 bytes for row "
                 "DEMO2's sentence and `promote --workflow` transcript",
                 "2,802 in all, so those rows state no cap of their own",
                 "the README less the sentence, the transcript and their blank lines has v1.751's sha256",
                 "No package module, evidence file or other README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert mine.isascii() and "\u2014" not in mine and "\u2013" not in mine and len(mine.encode("utf-8")) <= 6_000
    status = design.splitlines()[2]
    # until v1.753 its clause led the line; from v1.753 (row DOC60) it came second, and it ended the line until
    # v1.757 (row DOC62) dropped it
    assert "v1.752, docs and tests: README's workflow section ends with the demo's `select-workflow` under " not in status
    # until v1.756 v1.751's clause (row DOC59a) followed it; from v1.756 (row GATE2) its clause ended the line, and
    # from v1.757 (row DOC62) it is in CHANGELOG.md alone, and v1.753's clause ended the line
    assert "so rows DOC60, DOC61 and DEMO2 fit (row DOC59b)" not in status and "; v1.752, " not in status
    assert "; v1.751, spec and tests: " not in status
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.1202", "v1.1201", "v1.1200", "v1.1199", "v1.1198"]
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and "(row CHAIN6b)" not in status  # the oldest clause kept ends it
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
    assert changelog[-451].startswith("- v1.752 (2026-11-30): docs and tests (5.2, row DOC59b). ")
    assert changelog[-451].count("The section's cap goes from 5,000 to 9,000 bytes, its room holding rows DOC60, "
                               "DOC61 and DEMO2; every other README byte keeps v1.751's.") == 1
    assert changelog[-451].isascii() and len(changelog[-451].encode("utf-8")) <= 600
    assert changelog[-452].startswith("- v1.751 (2026-11-30): ")
