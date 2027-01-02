"""DESIGN 11 and 5.2 v1.758 (row DEMO2, SCOUT iter 620): each line of the demo's `workflow-runs.jsonl` ends with an
`item`, run i of every combination answering `doc-<i + 1>`, so `promote --workflow` pairs the demo's combinations on
all 60 items, where on the demo's files it exited 2; README's `## Route each step of a workflow` ends, right after
v1.757's paragraph, with a sentence and a transcript of `promote --workflow` setting the pick against `demo/atlas-mid`
at both steps, `promote` at a margin of 0.1. Every other README byte keeps v1.757's. From v1.760 (row CHAIN9) the
transcript names the current's refusal and the sentence's clause on it is restated, so the tests here read
README.md through without_v1_760 (tests/test_promote_current_refused.py checks the restated two).
"""

import hashlib
import json
import re
import shlex
from pathlib import Path

import pytest

from test_readme_production import cap_problems, paragraphs
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
from test_readme_trim import ADDED_V1_824  # v1.824 (row E28b)
from test_readme_trim import GROWN_V1_832  # v1.832 (row E28d)
from test_readme_trim import (ADDED_V1_762, ADDED_V1_771, CUT_V1_773, ADDED_V1_774, ADDED_V1_776, ADDED_V1_781, ADDED_V1_782, ADDED_V1_783, ADDED_V1_757, ADDED_V1_758, ADDED_V1_804, ADDED_V1_807, DEMO_PROMOTE_BLOCK_V1_758, DEMO_PROMOTE_BYTES_V1_758,
                              DEMO_PROMOTE_COMMAND_V1_758, DEMO_PROMOTE_LEAD_V1_758, PRODUCTION,
                              PROMOTE_RULES_LEAD_V1_757, README_SHA256_V1_754, README_SHA256_V1_757, WORKFLOWS,
                              WORKFLOWS_CAP, size, subsection, without_v1_757, without_v1_758, without_v1_760)

from model_routing.cli import main
from model_routing.demo import run_demo
from model_routing.monitor import load_records
from model_routing.stats import calibrate_from_results
from model_routing.tasks import load_workflows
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
SENTENCE = ("The demo's run lines carry an `item`, run i of each combination answering the same input, so "
            "`promote --workflow` can set the pick against `demo/atlas-mid` at both steps on all 60 items, as "
            "if that combination ran today: `promote` does not check the current, though `select-workflow` "
            "refuses it as `generator`. With a margin of 0.05 it prints `hold`; with 0.1 it promotes the pick "
            "as `non_inferior`, since the paired lower bound, -0.094971, is over -0.1:")
# review iter-629 must-fix 1 and should-fix 1: `hold` named as the decision, and what refuses the current
PICK = "demo_extract=demo/birch-nano, demo_verify=demo/atlas-mid"
MID = "demo_extract=demo/atlas-mid, demo_verify=demo/atlas-mid"
DEMO2_V1_752 = 2_000  # 5.2 v1.752's room for this row's sentence and transcript
CALIBRATE = ("calibrate --results demo-run/workflow-runs.jsonl --stats demo-run/workflow-stats.json "
             "--workflows demo-run/workflows.json")
SELECT = ("select-workflow demo_review --workflows demo-run/workflows.json --tasks demo-run/workflow-tasks.json "
          "--stats demo-run/workflow-stats.json --registry demo-run/models.json")


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def says(words):
    assert SENTENCE.count(words) == 1, words


def block(text):
    """The transcript right after the sentence, from its first fence to its last."""
    start = text.index(SENTENCE + "\n\n") + len(SENTENCE) + 2
    end = text.index("\n```\n", start) + len("\n```")
    return text[start:end]


@pytest.fixture(scope="module")
def demo_dir(tmp_path_factory):
    """A fresh `model-routing demo --out demo-run` and the section's `calibrate`, as README runs them."""
    base = tmp_path_factory.mktemp("demo-promote")
    run_demo(base / "demo-run")
    return base


def run(capsys, monkeypatch, base, line):
    monkeypatch.chdir(base)
    capsys.readouterr()
    code = main(shlex.split(line))
    out, err = capsys.readouterr()
    return code, out, err


def calibrated(capsys, monkeypatch, base):
    if not (base / "demo-run" / "workflow-stats.json").exists():
        assert run(capsys, monkeypatch, base, CALIBRATE)[0] == 0
    return base


# ---- the sentence and the transcript, their place and their bytes --------------------------------------------------

def test_the_sentence_and_its_transcript_end_the_section_right_after_v1_757_s_paragraph():
    raw = read("README.md")
    text = without_v1_760(raw)  # v1.758's sentence and block as v1.759 left them (row CHAIN9)
    found = paragraphs(text, WORKFLOWS)
    [mine] = [p for p in found if p.startswith(DEMO_PROMOTE_LEAD_V1_758)]
    assert mine == SENTENCE and text.count(SENTENCE) == 1
    shown = block(text)
    assert text.count("\n\n" + SENTENCE + "\n\n" + shown + "\n\n## Evidence: held-out results on public data\n") == 1
    before = paragraphs(without_v1_758(raw), WORKFLOWS)
    assert before[-1].startswith(PROMOTE_RULES_LEAD_V1_757) and found.index(mine) == len(before)
    assert len(SENTENCE.encode("utf-8")) == DEMO_PROMOTE_BYTES_V1_758 == 454
    assert len(shown.encode("utf-8")) == DEMO_PROMOTE_BLOCK_V1_758 == 1_063
    assert ADDED_V1_758 == 454 + 2 + 1_063 + 2 == 1_521 <= DEMO2_V1_752
    assert shown.startswith("```text\n" + DEMO_PROMOTE_COMMAND_V1_758 + "\n") and shown.count("```") == 2
    assert len(shown.splitlines()) == 1 + 1 + 20 + 1  # the fences, the command and its 20 output lines
    for words in (SENTENCE, shown):
        assert words.isascii() and "\u2014" not in words and "\u2013" not in words
    assert "v1." not in SENTENCE and "DESIGN.md" not in SENTENCE and SENTENCE.endswith(" is over -0.1:")


def test_the_transcript_matches_a_fresh_run_byte_for_byte(demo_dir, capsys, monkeypatch):
    base = calibrated(capsys, monkeypatch, demo_dir)
    shown = block(without_v1_760(read("README.md")))
    body = shown[len("```text\n" + DEMO_PROMOTE_COMMAND_V1_758 + "\n"):-len("```")]
    code, out, err = run(capsys, monkeypatch, base, DEMO_PROMOTE_COMMAND_V1_758[len("$ model-routing "):])
    # from v1.760 (row CHAIN9) a fresh run names the current's refusal right after `current`; v1.758's block lacks it
    assert out.count("\ncurrent_refused:      generator\n") == 1
    assert (code, out.replace("\ncurrent_refused:      generator\n", "\n", 1), err) == (0, body, "")


# ---- each claim of the sentence, on a fresh demo run ----------------------------------------------------------------

def test_run_i_of_each_combination_answers_the_same_input(demo_dir):
    says("The demo's run lines carry an `item`, run i of each combination answering the same input")
    rows = load_records(demo_dir / "demo-run" / "workflow-runs.jsonl")
    blocks = [rows[60 * k:60 * (k + 1)] for k in range(3)]
    assert [[row["item"] for row in b] for b in blocks] == [[f"doc-{i + 1:02d}" for i in range(60)]] * 3
    assert all(list(row)[-1] == "item" for row in rows)


def test_promote_pairs_the_pick_against_atlas_mid_on_all_60_and_promotes_it_at_0_1(demo_dir, capsys, monkeypatch):
    says("`promote --workflow` can set the pick against `demo/atlas-mid` at both steps on all 60 items")
    says("with 0.1 it promotes the pick as `non_inferior`, since the paired lower bound, -0.094971, is over -0.1:")
    says("though `select-workflow` refuses it as `generator`.")
    base = calibrated(capsys, monkeypatch, demo_dir)
    line = DEMO_PROMOTE_COMMAND_V1_758[len("$ model-routing "):] + " --json"
    code, out, err = run(capsys, monkeypatch, base, line)
    shown = json.loads(out)
    assert (code, err) == (0, "")
    assert (shown["decision"], shown["basis"], shown["pairs"], shown["unpaired"]) == ("promote", "non_inferior", 60, 0)
    assert round(shown["lower_bound"], 6) == -0.094971 and -0.1 < shown["lower_bound"] < -0.05
    assert shown["margin"] == 0.1 and shown["cheaper"] is True
    # the pick is select-workflow's choice, and the current is the combination it refuses as `generator`
    code, out, err = run(capsys, monkeypatch, base, SELECT)
    assert code == 0 and ("chosen:    " + PICK + "\n") in out
    [row] = [r for r in out.splitlines() if r.startswith(MID + " ")]
    assert row.split()[-1] == "generator"


def test_the_current_is_not_checked_and_at_0_05_it_holds(demo_dir, capsys, monkeypatch):
    says("`promote` does not check the current")
    says("With a margin of 0.05 it prints `hold`;")
    base = calibrated(capsys, monkeypatch, demo_dir)
    line = DEMO_PROMOTE_COMMAND_V1_758[len("$ model-routing "):].replace("--margin 0.1", "--margin 0.05") + " --json"
    code, out, err = run(capsys, monkeypatch, base, line)
    shown = json.loads(out)
    assert (code, err, shown["decision"], shown["basis"], shown["pairs"]) == (0, "", "hold", None, 60)  # `n/a` in the text form
    assert shown["current_refused"] == "generator"  # from v1.760 (row CHAIN9) named, still not acted on
    # the same refused combination as challenger exits 3, so the current alone goes unchecked
    swapped = (DEMO_PROMOTE_COMMAND_V1_758[len("$ model-routing "):]
               .replace("--current demo_extract=demo/atlas-mid,demo_verify=demo/atlas-mid", "--current X")
               .replace("--challenger demo_extract=demo/birch-nano,demo_verify=demo/atlas-mid",
                        "--challenger demo_extract=demo/atlas-mid,demo_verify=demo/atlas-mid")
               .replace("--current X", "--current demo_extract=demo/birch-nano,demo_verify=demo/atlas-mid"))
    code, out, err = run(capsys, monkeypatch, base, swapped)
    assert code == 3 and out == "" and err.endswith(" generator\n")  # review iter-629 nit 4


def test_without_items_the_demo_runs_cannot_be_paired_and_calibrate_counts_them_the_same(demo_dir, tmp_path, capsys,
                                                                                       monkeypatch):
    base = calibrated(capsys, monkeypatch, demo_dir)
    rows = load_records(base / "demo-run" / "workflow-runs.jsonl")
    plain = [{k: v for k, v in row.items() if k != "item"} for row in rows]
    # the plain lines go under tmp_path, so the shared demo folder keeps its files (review iter-629 nit 5)
    (tmp_path / "plain-runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in plain), encoding="utf-8")
    line = DEMO_PROMOTE_COMMAND_V1_758[len("$ model-routing "):].replace("demo-run/workflow-runs.jsonl",
                                                                         str(tmp_path / "plain-runs.jsonl"))
    code, out, err = run(capsys, monkeypatch, base, line)
    assert (code, out) == (2, "") and "with no 'item', so it cannot be paired" in err
    workflows = load_workflows(base / "demo-run" / "workflows.json")
    calibrate_from_results(plain, workflows=workflows).save(tmp_path / "plain.json")
    calibrate_from_results(rows, workflows=workflows).save(tmp_path / "items.json")
    assert (tmp_path / "plain.json").read_bytes() == (tmp_path / "items.json").read_bytes()


# ---- the cap and its room, and every other byte ---------------------------------------------------------------------

def test_the_section_is_under_its_cap():
    text = read("README.md")
    assert size(text, WORKFLOWS) - ADDED_V1_897 == 8_518 == 6_997 + ADDED_V1_758 <= WORKFLOWS_CAP == 9_000
    assert cap_problems(text, WORKFLOWS_CAP, WORKFLOWS) == []
    assert WORKFLOWS_CAP - size(text, WORKFLOWS) + ADDED_V1_897 == 482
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


def test_every_other_readme_byte_keeps_v1_757_s():
    text = read("README.md")
    v1_757 = without_v1_758(text)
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
    assert len(text.encode("utf-8")) - len(v1_757.encode("utf-8")) == ADDED_V1_758 + ADDED_V1_762 + ADDED_V1_771 - CUT_V1_773 + ADDED_V1_774 + ADDED_V1_776 + ADDED_V1_781 + ADDED_V1_782 + ADDED_V1_783 + ADDED_V1_804 + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + GROWN_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980 + ADDED_V1_919 + GROWN_V1_922 + ADDED_V1_889 + ADDED_V1_897 + ADDED_V1_807 + ADDED_V1_824 + GROWN_V1_832  # from v1.773 (row P2c3) less CUT_V1_773, the bytes it took out of the evidence summary
    assert hashlib.sha256(v1_757.encode("utf-8")).hexdigest() == README_SHA256_V1_757
    assert hashlib.sha256(without_v1_757(text).encode("utf-8")).hexdigest() == README_SHA256_V1_754
    assert len(v1_757.encode("utf-8")) - len(without_v1_757(text).encode("utf-8")) == ADDED_V1_757


# ---- the spec, the changelog and the Status line --------------------------------------------------------------------

def test_the_spec_and_changelog_state_v1_758_and_its_clause_has_left_the_status_line():
    # named test_the_spec_changelog_and_status_state_v1_758 until row T131a (at v1.1134, review iter-1124 should-fix 2)
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    lines = five2.splitlines()
    [mine] = [line for line in lines if line.startswith("- v1.758 README promote transcript (row DEMO2, ")]
    assert lines[lines.index(mine) - 1].startswith("- v1.757 README promote rules (row DOC62, ")
    for kept in ("ends with one sentence and one transcript that gates.py checks byte for byte, right after v1.757's "
                 "paragraph",
                 "that with a margin of 0.05 it prints `hold`",
                 "and that with 0.1 it promotes the pick as `non_inferior`",
                 "that `promote` does not check the current (10 v1.749), though `select-workflow` refuses it as "
                 "`generator`",
                 "--challenger demo_extract=demo/birch-nano,demo_verify=demo/atlas-mid --margin 0.1` and its 20 "
                 "output lines",
                 "The sentence is 454 bytes and the block, from its first fence to its last, 1,063",
                 "they add 1,521 (tests/test_readme_trim.py `ADDED_V1_758`)",
                 "the section is 8,518 of its 9,000-byte cap (v1.752), 482 of room",
                 "the README less the sentence, the block and their blank lines has v1.757's sha256",
                 "Tests (tests/test_demo_promote_docs.py)"):
        assert mine.count(kept) == 1, kept
    assert mine.isascii() and "\u2014" not in mine and "\u2013" not in mine and len(mine.encode("utf-8")) <= 6_000
    eleven = design.split("\n## 11. ", 1)[1].split("\n## 12. ", 1)[0]
    [demo] = [line for line in eleven.splitlines() if line.startswith("- v1.758 the demo's workflow runs carry an item")]
    for kept in ("`doc-01` to `doc-60` for runs 0 to 59 of every combination, its fifth and last key",
                 "so `workflow-stats.json` and README's `calibrate` and `select-workflow` transcripts keep their bytes",
                 "and only `workflow-runs.jsonl` changes"):
        assert demo.count(kept) == 1, kept
    assert eleven.count("(row DOC61, 5.2 v1.754); 11 and 5.2 v1.758 add both (row DEMO2)\n") == 1
    status = design.splitlines()[2]
    # from v1.759 (row CHAIN8) its clause came second, right after v1.759's, and at v1.762 (row DEL3a) it ended
    # the line; from v1.763 (row DEL4) it is in CHANGELOG.md alone, as v1.757's has been since v1.762
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.758, " not in status and "the demo's workflow run lines carry an `item`, " not in status
    assert "where on the demo's files it exited 2" not in status and "; v1.757, " not in status
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.1204", "v1.1203", "v1.1202", "v1.1201", "v1.1200"]
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and "(row DOC60); " not in status
    assert status.isascii() and len(status.encode("utf-8")) <= 6_000
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    assert changelog[-447].startswith("- v1.758 (2026-12-01): code, docs and tests (11, 5.2, row DEMO2). ")
    assert changelog[-447].count("The section is 8,518 of its 9,000 bytes; every other README byte, the stats file and "
                               "every other demo file keep v1.757's.") == 1
    assert changelog[-447].isascii() and len(changelog[-447].encode("utf-8")) <= 600
    assert changelog[-448].startswith("- v1.757 (2026-12-01): ")
