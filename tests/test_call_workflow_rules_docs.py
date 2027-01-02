"""DESIGN 5.2 v1.753 (row DOC60, review iter-611 nit 2): README's `## Route each step of a workflow` ends with a
paragraph saying that `Executor.call_workflow` takes the `policy` and `exclude_models` that `.call` takes (7 v1.742),
refuses a chosen step route they bar before any call, falls back only onto routes they allow and tags every record
with a policy's label. v1.737's paragraph on `Executor.call_workflow` is 597 of its 600 bytes, so the clause is a
paragraph of its own, in the room 5.2 v1.752 states for it. Every other README byte keeps v1.752's.
"""

import hashlib
import inspect
import re
from pathlib import Path

import pytest
from test_call_workflow_policy import FAMILY, LATER, MESSAGES, NAMED, PICK, WF, executor, router, rows
from test_readme_production import cap_problems, paragraphs
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import (ADDED_V1_762, ADDED_V1_771, CUT_V1_773, ADDED_V1_774, ADDED_V1_776, ADDED_V1_781, ADDED_V1_782, ADDED_V1_783, ADDED_V1_757, ADDED_V1_758, PROMOTE_RULES_LEAD_V1_757, without_v1_757, ADDED_V1_752, ADDED_V1_753, ADDED_V1_804, ADDED_V1_807, EXCLUDE_COMMAND_V1_752, GROWN_V1_754, PRODUCTION,
                              README_SHA256_V1_751,
                              README_SHA256_V1_752, RULES_BYTES_V1_753, RULES_LEAD_V1_753, WORKFLOWS, WORKFLOWS_CAP,
                              WORKFLOW_CAP_V1_724, size, subsection, without_v1_752, without_v1_753,
                              without_v1_754, workflow_paragraphs)

from model_routing import Executor, Policy, Router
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
from test_readme_trim import ADDED_V1_897, without_v1_897  # v1.897 (row DOC81)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
PARAGRAPH = ("`Executor.call_workflow(decision, step_messages, policy=P, exclude_models=M)` takes the rules "
             "`select-workflow` screens by as `.call` takes them: it refuses with `ValueError`, before any call, a "
             "chosen step route they bar, which a pick made under the same rules never meets, and a step whose route "
             "fails falls back only onto routes they allow. A policy's `label`, when it has one, tags every record of "
             "the run as `policy` (`DESIGN.md` 7).")
# 5.2 v1.752's room for the rows after this one: a clause for row DOC61 and row DEMO2's sentence and transcript
DOC61_V1_752, DEMO2_V1_752 = 200, 2_000


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def says(words):
    assert PARAGRAPH.count(words) == 1, words


# ---- the paragraph, its place and its bytes ------------------------------------------------------------------------

def test_the_paragraph_ends_the_section_right_after_v1_752_s_transcript():
    text = read("README.md")
    # from v1.757 (row DOC62) the paragraph on `promote`'s rules follows it and ends the section, which
    # without_v1_757 leaves out, so this paragraph ends the section as at v1.756
    # and from v1.758 (row DEMO2) a sentence and a transcript follow that one (without_v1_757 reads through without_v1_758)
    assert paragraphs(text, WORKFLOWS)[-4] == PARAGRAPH
    assert paragraphs(text, WORKFLOWS)[-3].startswith(PROMOTE_RULES_LEAD_V1_757)
    found = paragraphs(without_v1_757(text), WORKFLOWS)
    assert found[-1] == PARAGRAPH and found[-2].startswith("```text\n" + EXCLUDE_COMMAND_V1_752 + "\n")
    assert found[-2].endswith("\n$ echo $?\n3\n```") and PARAGRAPH.startswith(RULES_LEAD_V1_753)
    assert text.count(PARAGRAPH) == 1 and without_v1_754(text).count(PARAGRAPH) == 1
    assert without_v1_757(text).count("\n$ echo $?\n3\n```\n\n" + PARAGRAPH
                                      + "\n\n## Evidence: held-out results on public data\n") == 1
    assert text.count("\n$ echo $?\n3\n```\n\n" + PARAGRAPH + "\n\n" + PROMOTE_RULES_LEAD_V1_757) == 1
    assert len(PARAGRAPH.encode("utf-8")) == RULES_BYTES_V1_753 == 438 <= WORKFLOW_CAP_V1_724 == 600
    assert ADDED_V1_753 == 438 + 2 == 440
    assert PARAGRAPH.isascii() and "\u2014" not in PARAGRAPH and "\u2013" not in PARAGRAPH and "\n" not in PARAGRAPH
    assert "v1." not in PARAGRAPH and PARAGRAPH.count("`DESIGN.md`") == 1 and PARAGRAPH.endswith("(`DESIGN.md` 7).")
    # the helpers that read the section's last paragraphs still end with v1.748's paragraph on `checks`
    # from v1.754 (row DOC61) v1.748's paragraph, their last, is read as v1.753 left it (without_v1_754)
    assert workflow_paragraphs(text) == paragraphs(without_v1_754(text), WORKFLOWS)[:-3]
    # from v1.757 (row DOC62) one paragraph more ends the section, and from v1.758 (row DEMO2) a sentence and a
    # transcript after it; from v1.897 (row DOC81) less v1.897's paragraph, which follows v1.737's among them
    assert workflow_paragraphs(text)[:-1] == paragraphs(without_v1_897(text), WORKFLOWS)[:-7]


def test_the_clause_appended_to_v1_737_s_paragraph_would_not_fit_its_cap():
    text = read("README.md")
    [executor_paragraph] = [p for p in workflow_paragraphs(text) if p.startswith("`Executor.call_workflow(decision, "
                                                                                 "step_messages)` runs the pick of ")]
    assert len(executor_paragraph.encode("utf-8")) == 597 and "policy" not in executor_paragraph
    # review iter-624 nit 1: appended, the keywords alone are over the 3 bytes left; a reworded paragraph of
    # 600 bytes was the row's other option, and 5.2 v1.752 had already stated the room for a paragraph of 602
    assert WORKFLOW_CAP_V1_724 - 597 == 3 < len("`policy` and `exclude_models`") == 29


# ---- each claim on the library -------------------------------------------------------------------------------------

def test_it_takes_the_rules_select_workflow_screens_by_as_call_takes_them():
    says("`Executor.call_workflow(decision, step_messages, policy=P, exclude_models=M)` takes the rules "
         "`select-workflow` screens by as `.call` takes them")
    params = inspect.signature(Executor.call_workflow).parameters
    call = inspect.signature(Executor.call).parameters
    pick = inspect.signature(Router.select_workflow).parameters
    for name in ("policy", "exclude_models"):
        assert params[name].kind is inspect.Parameter.KEYWORD_ONLY and params[name].default == call[name].default
        assert name in pick
    assert list(params)[:3] == ["self", "decision", "step_messages"]
    # the section's opening says `select-workflow` screens each step route by them
    assert paragraphs(read("README.md"), WORKFLOWS)[0].count(
        "`--policy FILE` and `--exclude MODEL` screen each step route (") == 1


def test_it_refuses_a_chosen_step_route_they_bar_before_any_call():
    says("it refuses with `ValueError`, before any call, a chosen step route they bar")
    r = router()
    decision = r.select_workflow(WF)
    assert decision.chosen.routes == PICK
    ex, provider, monitor, drawn = executor(r)
    with pytest.raises(ValueError, match="^" + re.escape("step 'extract' route 'f/pick' is excluded_model under this "
                                                         "run's policy or exclusions") + "$"):
        ex.call_workflow(decision, MESSAGES, exclude_models=("f/pick",))
    assert (drawn, provider.calls, monitor.records) == ([], [], [])


def test_a_pick_made_under_the_same_rules_never_meets_the_refusal():
    says("which a pick made under the same rules never meets")
    r = router()
    for kwargs in ({"exclude_models": ("f/pick",)}, {"policy": FAMILY}, {"policy": NAMED}):
        decision = r.select_workflow(WF, **kwargs)
        ex, provider, _, _ = executor(r)
        run = ex.call_workflow(decision, MESSAGES, **kwargs)
        assert provider.calls and run.failed_step is None
    assert r.select_workflow(WF, exclude_models=("f/pick",)).chosen.routes == LATER


def test_a_step_whose_route_fails_falls_back_only_onto_routes_they_allow():
    says("and a step whose route fails falls back only onto routes they allow")
    r = router()
    plain, plain_provider, _, _ = executor(r)
    assert plain.call_workflow(r.select_workflow(WF), MESSAGES).routes == (("extract", "f/pick"), ("check", "f/barred"))
    for kwargs in ({"policy": FAMILY}, {"exclude_models": ("f/barred",)}):
        ex, provider, monitor, _ = executor(r)
        run = ex.call_workflow(r.select_workflow(WF, **kwargs), MESSAGES, **kwargs)
        assert [model for model, _ in provider.calls] == ["f/pick", "f/pick", "f/next"]
        assert rows(monitor)[1:] == [("check", "f/pick", 0, False, "error"), ("check", "f/next", 1, True, "ok")]
        assert "f/barred" not in run.results[1].decision.fallbacks


def test_a_policy_s_label_when_it_has_one_tags_every_record_of_the_run():
    says("A policy's `label`, when it has one, tags every record of the run as `policy`")
    r = router()
    ex, _, monitor, _ = executor(r)
    ex.call_workflow(r.select_workflow(WF, policy=NAMED), MESSAGES, policy=NAMED)
    assert NAMED.label == "tenant-a" and monitor.records
    assert all(record["policy"] == "tenant-a" for record in monitor.records)
    # `Policy()` has no label, and exclusions alone add no key
    assert Policy().label is None
    for kwargs in ({"policy": Policy()}, {"exclude_models": ("f/barred",)}):
        ex, _, monitor, _ = executor(r)
        ex.call_workflow(r.select_workflow(WF), MESSAGES, **kwargs)
        assert monitor.records and all("policy" not in record for record in monitor.records)


# ---- the cap and its room, and every other byte ---------------------------------------------------------------------

def test_the_section_is_under_its_cap_with_the_room_v1_752_states_for_doc61_and_demo2():
    text = read("README.md")
    # v1.754 (row DOC61): v1.748's paragraph on `checks` grows in place by GROWN_V1_754 (tests/test_promote_workflow_checks_docs.py)
    assert size(text, WORKFLOWS) - ADDED_V1_757 - ADDED_V1_758 - ADDED_V1_897 == 6_662 == 6_099 + ADDED_V1_753 + GROWN_V1_754 <= WORKFLOWS_CAP == 9_000
    assert cap_problems(text, WORKFLOWS_CAP, WORKFLOWS) == []
    room = WORKFLOWS_CAP - size(text, WORKFLOWS) + ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_897
    # from v1.754 (row DOC61) its clause takes GROWN_V1_754 of the 2,461, under the 200 v1.752 states for it
    assert room == 2_338 == 2_461 - GROWN_V1_754 >= DEMO2_V1_752 and GROWN_V1_754 <= DOC61_V1_752
    assert ADDED_V1_753 <= WORKFLOW_CAP_V1_724 + 2 == 602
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


def test_every_other_readme_byte_keeps_v1_752_s():
    text = read("README.md")
    v1_752 = without_v1_753(text)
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
    assert len(text.encode("utf-8")) - len(v1_752.encode("utf-8")) == ADDED_V1_753 + GROWN_V1_754 + ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_762 + ADDED_V1_771 - CUT_V1_773 + ADDED_V1_774 + ADDED_V1_776 + ADDED_V1_781 + ADDED_V1_782 + ADDED_V1_783 + ADDED_V1_804 + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + GROWN_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980 + ADDED_V1_919 + GROWN_V1_922 + ADDED_V1_889 + ADDED_V1_897 + ADDED_V1_807 + ADDED_V1_824 + GROWN_V1_832  # from v1.773 (row P2c3) less CUT_V1_773, the bytes it took out of the evidence summary
    assert hashlib.sha256(v1_752.encode("utf-8")).hexdigest() == README_SHA256_V1_752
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
    assert len(text.encode("utf-8")) - len(v1_751.encode("utf-8")) == ADDED_V1_752 + ADDED_V1_753 + GROWN_V1_754 + ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_762 + ADDED_V1_771 - CUT_V1_773 + ADDED_V1_774 + ADDED_V1_776 + ADDED_V1_781 + ADDED_V1_782 + ADDED_V1_783 + ADDED_V1_804 + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + GROWN_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980 + ADDED_V1_919 + GROWN_V1_922 + ADDED_V1_889 + ADDED_V1_897 + ADDED_V1_807 + ADDED_V1_824 + GROWN_V1_832
    assert hashlib.sha256(v1_751.encode("utf-8")).hexdigest() == README_SHA256_V1_751


# ---- the spec, the changelog and the Status line --------------------------------------------------------------------

def test_the_spec_and_changelog_state_v1_753_and_its_clause_has_left_the_status_line():
    # named test_the_spec_changelog_and_status_state_v1_753 until row T131a (at v1.1134, review iter-1124 should-fix 2)
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines() if line.startswith("- v1.753 README workflow run rules (row DOC60, ")]
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.752 README refusal transcript (row DOC59b, ")
    for kept in ("ends with one paragraph of at most v1.724's 600 bytes, right after v1.752's transcript",
                 "takes the rules `select-workflow` screens by (`--policy FILE` and `--exclude MODEL`, 10 v1.740)",
                 "which a pick made under the same rules never meets, since its chosen combination passed that screen",
                 "that a step whose route fails falls back only onto routes they allow",
                 "`Policy()` has none, and exclusions alone add no key",
                 "that paragraph is 597 of its 600 bytes (v1.738), so no clause naming the two keywords fits by "
                 "appending to it (review iter-624 nit 1), while the room v1.752 states for this row holds a "
                 "paragraph of 602",
                 "The paragraph is 438 bytes, so with its blank line it adds 440",
                 "the section is 6,539 of its 9,000-byte cap (v1.752), 2,461 of room, which still holds the 200 bytes "
                 "v1.752 states for row DOC61 and the 2,000 for row DEMO2, 2,200 in all",
                 "the README less the paragraph and its blank line has v1.752's sha256",
                 "Tests (tests/test_call_workflow_rules_docs.py)",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert mine.isascii() and "\u2014" not in mine and "\u2013" not in mine and len(mine.encode("utf-8")) <= 6_000
    seven = design[design.index("\n## 7. "):design.index("\n## 8. ")]
    assert seven.count("README's workflow paragraph does not say a step's fallback obeys them (review iter-611 nit 2: "
                       "the paragraph is 597 of its 600 bytes, 5.2 v1.724 and v1.738), which from v1.753 a paragraph "
                       "of its own after it says (row DOC60, 5.2 v1.753).") == 1
    assert "(row DOC60: the paragraph is 597 " not in design
    status = design.splitlines()[2]
    # from v1.754 (row DOC61) its clause came second, from v1.755 (row CHAIN7) third (review iter-626 nit 3), from
    # v1.756 (row GATE2) fourth and from v1.757 (row DOC62) fifth, ending the line; from v1.758 (row DEMO2) it is
    # out of the line, which v1.754's clause ended, and in CHANGELOG.md alone
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.754, " not in status  # from v1.759 (row CHAIN8) v1.755's clause ended the line
    assert "; v1.753, docs and tests: " not in status and "(row DOC60)" not in status
    assert "; v1.752, docs and tests: " not in status
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.1204", "v1.1203", "v1.1202", "v1.1201", "v1.1200"]
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and "(row CHAIN6b)" not in status  # the oldest clause kept ends it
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
    assert changelog[-452].startswith("- v1.753 (2026-12-01): docs and tests (5.2, row DOC60). ")
    assert changelog[-452].count("The section is 6,539 of its 9,000 bytes; every other README byte keeps v1.752's.") == 1
    assert changelog[-452].isascii() and len(changelog[-452].encode("utf-8")) <= 600
    assert changelog[-453].startswith("- v1.752 (2026-11-30): ")
