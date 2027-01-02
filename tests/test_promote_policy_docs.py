"""DESIGN 5.2 v1.757 (row DOC62, review iter-626 should-fix 1): README's `## Route each step of a workflow` ends with a
paragraph saying that both forms of `promote` take `--policy FILE` and `--exclude MODEL` (10 v1.755 and v1.756),
`--workflow` reading them as `select-workflow` does and `--task` as `select` does, that each exits 3 on a challenger
they bar with the reason that command shows, and that `--task` pairs the challenger against the primary `select`
picks under them. v1.746's paragraph on `promote --workflow` is 556 of its 600 bytes, so the words are a paragraph
of their own, in the room 5.2 v1.752 left beside row DEMO2's. Every other README byte keeps v1.756's, which are
v1.754's.
"""

import hashlib
import json
import re
from pathlib import Path

from test_promote_cli import CHEAP, STRONG, TODAY, WEAK, setup
from test_promote_task_policy import state_rules, three_rows
from test_promote_workflow_policy import BOTH_MID, MID, NANO, NANO_MID, base, demo  # noqa: F401 (demo is a fixture)
from test_readme_production import cap_problems, paragraphs
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import (ADDED_V1_762, ADDED_V1_771, CUT_V1_773, ADDED_V1_774, ADDED_V1_776, ADDED_V1_781, ADDED_V1_782, ADDED_V1_783, ADDED_V1_753, ADDED_V1_757, ADDED_V1_758, ADDED_V1_804, ADDED_V1_807, GROWN_V1_754, PAIRED_LEAD_V1_746, PRODUCTION,
                              PROMOTE_RULES_BYTES_V1_757, PROMOTE_RULES_LEAD_V1_757, README_SHA256_V1_753,
                              README_SHA256_V1_754, RULES_LEAD_V1_753, WORKFLOWS, WORKFLOWS_CAP, WORKFLOW_CAP_V1_724,
                              size, subsection, without_v1_754, without_v1_757, without_v1_758, workflow_paragraphs)

from model_routing.cli import _build_parser, main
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
PARAGRAPH = ("Both forms of `promote` take `--policy FILE` and `--exclude MODEL`, `--workflow` as `select-workflow` "
             "reads them and `--task` as `select` does: each exits 3 on a challenger they bar, with the reason "
             "`select-workflow` or `select` shows, and `--task` pairs the challenger against the primary `select` "
             "picks under them (`DESIGN.md` 10).")
DEMO2_V1_752 = 2_000  # 5.2 v1.752's room for row DEMO2's sentence and transcript
SHORTEST_CLAUSE = ", or when `--policy FILE` or `--exclude MODEL` bars it"  # for `--workflow` alone


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def says(words):
    assert PARAGRAPH.count(words) == 1, words


def run(capsys, argv):
    capsys.readouterr()
    code = main(argv, today=TODAY)
    out, err = capsys.readouterr()
    return code, out, err


def task_files(tmp_path, capsys):
    """tests/test_promote_cli.py's fiction registry, task and outcomes, three routes over the bar, the weak one the
    cheapest; `select` takes the first eight arguments, `promote --task` all ten."""
    files = setup(tmp_path, three_rows())
    capsys.readouterr()
    return files


def promote_task(files, challenger, *extra):
    return ["promote", "--task", "t", "--challenger", challenger, "--margin", "0.02", *files, *extra]


def select_workflow(folder, *extra):
    return ["select-workflow", "demo_review", "--workflows", str(folder / "checked.json"), "--tasks",
            str(folder / "workflow-tasks.json"), "--stats", str(folder / "ws.json"), "--registry",
            str(folder / "models.json"), *extra]


def shown_reason(table, routes):
    """The `reason` column of the row for `routes` in a `select` or `select-workflow` table."""
    [row] = [line for line in table.splitlines() if line.startswith(routes + " ")]
    return row.split()[-1]


def write_policy(folder, name, data):
    path = folder / f"docs-policy-{name}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return ["--policy", str(path)]


# ---- the paragraph, its place and its bytes ------------------------------------------------------------------------

def test_the_paragraph_ends_the_section_right_after_v1_753_s_paragraph():
    # from v1.758 (row DEMO2) a sentence and a transcript follow it and end the section, so it is read less them
    full = read("README.md")
    text = without_v1_758(full)
    found = paragraphs(text, WORKFLOWS)
    assert found[-1] == PARAGRAPH and found[-2].startswith(RULES_LEAD_V1_753)
    assert PARAGRAPH.startswith(PROMOTE_RULES_LEAD_V1_757) and text.count(PARAGRAPH) == 1
    assert text.count("\n\n" + found[-2] + "\n\n" + PARAGRAPH + "\n\n## Evidence: held-out results on public data\n") == 1
    assert len(PARAGRAPH.encode("utf-8")) == PROMOTE_RULES_BYTES_V1_757 == 333 <= WORKFLOW_CAP_V1_724 == 600
    assert ADDED_V1_757 == 333 + 2 == 335
    assert PARAGRAPH.isascii() and "\u2014" not in PARAGRAPH and "\u2013" not in PARAGRAPH and "\n" not in PARAGRAPH
    assert "v1." not in PARAGRAPH and PARAGRAPH.count("`DESIGN.md`") == 1 and PARAGRAPH.endswith("(`DESIGN.md` 10).")
    # without_v1_757 takes it out, so the helpers that read the section still end as v1.756 left them
    assert PARAGRAPH not in without_v1_757(full) and PARAGRAPH not in without_v1_754(full)
    assert paragraphs(without_v1_757(full), WORKFLOWS) == found[:-1]
    assert paragraphs(without_v1_757(full), WORKFLOWS)[-1].startswith(RULES_LEAD_V1_753)
    assert workflow_paragraphs(full)[-1].startswith("A workflows file may name, as `checks`, ")


def test_a_clause_in_v1_746_s_paragraph_would_not_fit_its_cap():
    text = read("README.md")
    [paired] = [p for p in workflow_paragraphs(text) if p.startswith(PAIRED_LEAD_V1_746)]
    assert len(paired.encode("utf-8")) == 556 and "--policy" not in paired and "--exclude" not in paired
    assert WORKFLOW_CAP_V1_724 - 556 == 44 < len(SHORTEST_CLAUSE.encode("utf-8")) == 54
    # the task form's own paragraph is in the production section, which names neither option for it
    [task_paragraph] = [p for p in paragraphs(text, PRODUCTION) if "`model-routing promote --task T " in p]
    assert "--policy" not in task_paragraph and "--exclude" not in task_paragraph


# ---- each claim on the command line ---------------------------------------------------------------------------------

def test_both_forms_of_promote_take_policy_file_and_exclude_model(demo, tmp_path, capsys):
    says("Both forms of `promote` take `--policy FILE` and `--exclude MODEL`")
    parser = _build_parser()
    [sub] = [a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction"]
    shown = {a.option_strings[0]: (a.metavar, a.nargs) for a in sub.choices["promote"]._actions if a.option_strings}
    assert shown["--policy"] == ("FILE", None) and shown["--exclude"] == ("MODEL", "+")
    # each form runs with both given, neither refusing them as the other form's
    files = task_files(tmp_path, capsys)
    code, out, err = run(capsys, promote_task(files, STRONG, "--exclude", CHEAP,
                                              *write_policy(tmp_path, "empty", {})))
    assert (code, err) == (0, "") and out.startswith("task:                 t\n")
    code, out, err = run(capsys, base(demo) + ["--exclude", "demo/cedar-writer", *write_policy(demo, "empty", {})])
    assert (code, err) == (0, "") and "decision:             promote\n" in out


def test_workflow_reads_them_as_select_workflow_does(demo, capsys):
    says("`--workflow` as `select-workflow` reads them")
    # an ID the registry lacks is no error for either: it names no step route, so it excludes nothing
    for argv in (base(demo), select_workflow(demo)):
        assert run(capsys, argv + ["--exclude", "fiction/nowhere"]) == run(capsys, argv)
        assert run(capsys, argv + ["--exclude", "fiction/nowhere"])[0] == 0
    # a bad policy file exits 2 with the one line `select-workflow` gives
    bad = ["--policy", str(demo / "policy-bad.json")]
    code, out, err = run(capsys, base(demo) + bad)
    assert (code, out) == (2, "") and err.startswith("error: ") and err.count("\n") == 1
    assert run(capsys, select_workflow(demo, *bad)) == (code, out, err)


def test_task_reads_them_as_select_does(tmp_path, capsys):
    says("and `--task` as `select` does")
    files = task_files(tmp_path, capsys)
    # an ID the registry lacks exits 2 with `select`'s line, as `select` checks its own
    unknown = (2, "", "error: unknown model: 'fiction/nowhere'\n")
    assert run(capsys, ["select", "t", *files[:8], "--exclude", "fiction/nowhere"]) == unknown
    assert run(capsys, promote_task(files, STRONG, "--exclude", "fiction/nowhere")) == unknown
    bad = tmp_path / "bad.json"
    bad.write_text("[]", encoding="utf-8")
    line = f"error: {bad}: expected a JSON object of policy keys, got array\n"
    assert run(capsys, ["select", "t", *files[:8], "--policy", str(bad)]) == (2, "", line)
    assert run(capsys, promote_task(files, STRONG, "--policy", str(bad))) == (2, "", line)


def test_the_workflow_form_exits_3_on_a_challenger_they_bar_with_select_workflow_s_reason(demo, capsys):
    says("each exits 3 on a challenger they bar, with the reason `select-workflow` or `select` shows")
    shown_routes = NANO_MID.replace(",", ", ")
    for extra, reason in ((["--exclude", NANO], "excluded_model"),
                          (write_policy(demo, "atlas", {"allowed_families": ["atlas"]}), "policy_excluded"),
                          (write_policy(demo, "region", {"region": "eu-west"}), "region_unavailable"),
                          (write_policy(demo, "zdr", {"require_zdr": True}), "zdr_required")):
        line = f"error: challenger {shown_routes} is not admitted on workflow demo_review: {reason}\n"
        assert run(capsys, base(demo) + extra) == (3, "", line)
        code, out, err = run(capsys, select_workflow(demo, *extra))
        table = out if code == 0 else err
        assert shown_reason(table, shown_routes) == reason
    # without them the same challenger is admitted and paired
    code, out, err = run(capsys, base(demo))
    assert (code, err) == (0, "") and "decision:             promote\n" in out


def test_the_task_form_exits_3_on_a_challenger_they_bar_with_select_s_reason(tmp_path, capsys):
    says("each exits 3 on a challenger they bar, with the reason `select-workflow` or `select` shows")
    files = task_files(tmp_path, capsys)
    for extra, reason in ((["--exclude", STRONG], "excluded_model"),
                          (write_policy(tmp_path, "routes", {"allowed_routes": [WEAK, CHEAP]}), "policy_excluded"),
                          (write_policy(tmp_path, "families", {"allowed_families": ["weak", "cheap"]}),
                           "policy_excluded")):
        line = f"error: challenger {STRONG} is not admitted on task t: {reason}\n"
        assert run(capsys, promote_task(files, STRONG, *extra)) == (3, "", line)
        code, out, err = run(capsys, ["select", "t", *files[:8], *extra])
        assert (code, err) == (0, "") and shown_reason(out, STRONG) == reason
    # over a registry whose other two routes state a region and zero retention, as tests/test_promote_task_policy.py
    state_rules(tmp_path)
    for extra, reason in ((write_policy(tmp_path, "region", {"region": "eu-west"}), "region_unavailable"),
                          (write_policy(tmp_path, "zdr", {"require_zdr": True}), "zdr_required")):
        line = f"error: challenger {STRONG} is not admitted on task t: {reason}\n"
        assert run(capsys, promote_task(files, STRONG, *extra)) == (3, "", line)
        code, out, err = run(capsys, ["select", "t", *files[:8], *extra])
        assert (code, err) == (0, "") and shown_reason(out, STRONG) == reason


def test_the_task_form_pairs_the_challenger_against_the_primary_select_picks_under_them(tmp_path, capsys):
    says("and `--task` pairs the challenger against the primary `select` picks under them")
    files = task_files(tmp_path, capsys)
    for extra in ((), ("--exclude", WEAK), tuple(write_policy(tmp_path, "no-weak", {"allowed_routes": [CHEAP, STRONG]}))):
        code, out, err = run(capsys, ["select", "t", *files[:8], *extra, "--json"])
        assert (code, err) == (0, "")
        primary = json.loads(out)["primary"]
        code, out, err = run(capsys, promote_task(files, STRONG, *extra, "--json"))
        assert (code, err) == (0, "") and json.loads(out)["current"] == primary
        assert primary == (WEAK if not extra else CHEAP)


def test_the_pointer_names_10_where_both_forms_are_stated():
    says("(`DESIGN.md` 10).")
    ten = read("DESIGN.md").split("\n## 10. ", 1)[1].split("\n## 11. ", 1)[0]
    assert ten.count("\n- v1.755 `promote --workflow W ") == 1 and ten.count("\n- v1.756 `promote --task T ") == 1


# ---- the cap and its room, and every other byte ---------------------------------------------------------------------

def test_the_section_is_under_its_cap_with_the_room_v1_752_states_for_demo2():
    text = read("README.md")
    # from v1.758 (row DEMO2) less the sentence and transcript after the paragraph
    assert size(text, WORKFLOWS) - ADDED_V1_758 - ADDED_V1_897 == 6_997 == 6_662 + ADDED_V1_757 <= WORKFLOWS_CAP == 9_000
    assert 6_662 == 6_099 + ADDED_V1_753 + GROWN_V1_754
    assert cap_problems(text, WORKFLOWS_CAP, WORKFLOWS) == []
    room = WORKFLOWS_CAP - size(text, WORKFLOWS) + ADDED_V1_758 + ADDED_V1_897
    assert room == 2_003 == 2_338 - ADDED_V1_757 >= DEMO2_V1_752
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


def test_every_other_readme_byte_keeps_v1_756_s():
    text = read("README.md")
    v1_754 = without_v1_757(text)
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
    assert len(text.encode("utf-8")) - len(v1_754.encode("utf-8")) == ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_762 + ADDED_V1_771 - CUT_V1_773 + ADDED_V1_774 + ADDED_V1_776 + ADDED_V1_781 + ADDED_V1_782 + ADDED_V1_783 + ADDED_V1_804 + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + GROWN_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980 + ADDED_V1_919 + GROWN_V1_922 + ADDED_V1_889 + ADDED_V1_897 + ADDED_V1_807 + ADDED_V1_824 + GROWN_V1_832  # v1.758 (row DEMO2) too; v1.773 (row P2c3) less its cut
    assert hashlib.sha256(v1_754.encode("utf-8")).hexdigest() == README_SHA256_V1_754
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
    assert len(text.encode("utf-8")) - len(v1_753.encode("utf-8")) == ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_762 + ADDED_V1_771 + GROWN_V1_754 - CUT_V1_773 + ADDED_V1_774 + ADDED_V1_776 + ADDED_V1_781 + ADDED_V1_782 + ADDED_V1_783 + ADDED_V1_804 + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + GROWN_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980 + ADDED_V1_919 + GROWN_V1_922 + ADDED_V1_889 + ADDED_V1_897 + ADDED_V1_807 + ADDED_V1_824 + GROWN_V1_832
    assert hashlib.sha256(v1_753.encode("utf-8")).hexdigest() == README_SHA256_V1_753


# ---- the spec, the changelog and the Status line --------------------------------------------------------------------

def test_the_spec_and_changelog_state_v1_757_and_its_clause_has_left_the_status_line():
    # named test_the_spec_changelog_and_status_state_v1_757 until row T131a (at v1.1134, review iter-1124 should-fix 2)
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines() if line.startswith("- v1.757 README promote rules (row DOC62, ")]
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.754 README promote checks (row DOC61, ")
    for kept in ("ends with one paragraph of at most v1.724's 600 bytes, right after v1.753's paragraph",
                 "that both forms of `promote` take `--policy FILE` and `--exclude MODEL`",
                 "`--exclude` IDs kept in the order given and none checked against the registry",
                 "each `--exclude` ID checked with the registry, an unknown one exiting 2 with `select`'s line",
                 "`excluded_model`, `policy_excluded`, `region_unavailable` or `zdr_required`",
                 "that `--task` pairs the challenger against the primary `select` picks under them",
                 "that paragraph is 556 of its 600 bytes, and the shortest clause there, for `--workflow` alone",
                 "is 54 bytes, over the 44 left",
                 "The paragraph is 333 bytes, so with its blank line it adds 335",
                 "the section is 6,997 of its 9,000-byte cap (v1.752), 2,003 of room, which still holds the 2,000 "
                 "v1.752 states for row DEMO2",
                 "the README less the paragraph and its blank line has v1.754's sha256",
                 "Tests (tests/test_promote_policy_docs.py)",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert mine.isascii() and "\u2014" not in mine and "\u2013" not in mine and len(mine.encode("utf-8")) <= 6_000
    ten = design.split("\n## 10. ", 1)[1].split("\n## 11. ", 1)[0]
    assert ten.count("so README was unchanged at this version, until 5.2 v1.757 names the options of both forms "
                     "(row DOC62); every other command") == 1
    assert ten.count("README was unchanged at this version (5.2 v1.757 names the options of both forms, row DOC62), "
                     "and") == 1
    assert ten.count("  - Not in this version: README naming the options (row DOC62, which 5.2 v1.757 adds); a "
                     "`--generator` on `promote --task`.") == 1
    assert "so README is unchanged; every other" not in ten and "README is unchanged (row DOC62" not in ten
    status = design.splitlines()[2]
    # v1.758 (row DEMO2) led, so v1.757's clause was second; from v1.762 (row DEL3a) it is in CHANGELOG.md alone
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    assert status.count("; v1.757, docs and tests: README's workflow section ends with a paragraph saying both "
                        "forms of `promote` take `--policy FILE` and `--exclude MODEL`, ") == 0
    # from v1.761 (row T64) its clause ended the line, v1.756's having left it for CHANGELOG.md alone, then
    # v1.758's at v1.762 (row DEL3a), and from v1.763 (row DEL4) v1.759's ended it
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and "(row DOC62)" not in status
    assert "; v1.756, " not in status
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.1202", "v1.1201", "v1.1200", "v1.1199", "v1.1198"]
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and "(row DOC60); " not in status
    assert status.isascii() and len(status.encode("utf-8")) <= 6_000
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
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
    assert changelog[-446].startswith("- v1.757 (2026-12-01): docs and tests (5.2, 10, row DOC62). ")
    assert changelog[-446].count("The section is 6,997 of its 9,000 bytes; every other README byte keeps v1.756's.") == 1
    assert changelog[-446].isascii() and len(changelog[-446].encode("utf-8")) <= 600
    assert changelog[-447].startswith("- v1.756 (2026-12-01): ")
