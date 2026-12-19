"""DESIGN 5.2 v1.726 (row CHAIN1i, review iter-589 should-fix 1): README's two demo examples calibrate once.

`calibrate` merges a results file into the stats file it names (DESIGN 10) and `--outcomes` appends to its file
(10 v1.602), so the promote example's `calibrate` transcript (5.2 v1.605) and the workflow example's (5.2 v1.725) hold
only on a first run, and a new demo run keeps their files, none being in `demo.OUTPUTS`. Each example's sentence says
so. These tests run each example's commands twice on a fresh demo and pin the second run's counts, each the first
run's doubled (the transcripts' 42, 57 and 59 of 60 runs; 286, 274, 218 and 273 of 300 items), with each bound taken
from `wilson_lower_bound` and its four decimals written out, and what `select-workflow` and `promote` print after it.
gates.py and tests/test_readme.py check each first run against the transcripts byte for byte.

From v1.990 (row CAL1; DESIGN 4.3 and 10 v1.990) the stats file records each results file `calibrate` merged, and
`calibrate` refuses one it records, so each example's second run exits 2 with both files unchanged, and these tests
pin that where they pinned the doubled counts above; `select-workflow` and `promote` then print what they printed
after the first run.
"""

import contextlib
import hashlib
import io
import json
from pathlib import Path

from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035  # v1.898 (row DOC82)
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
from test_readme_trim import (ADDED_V1_762, ADDED_V1_771, ADDED_V1_731, ADDED_V1_804, GROWN_V1_733, GROWN_V1_726, MOVED_V1_727, PROMOTE_GROWN_V1_726, SECTION_V1_725, WORKFLOW_GROWN_V1_726,
                              WORKFLOWS)

from model_routing import demo, run_demo
from model_routing.cli import main
from model_routing.stats import wilson_lower_bound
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

ROOT = Path(__file__).resolve().parents[1]
KEPT = ("paired-stats.json", "paired.jsonl", "workflow-stats.json")
OUTCOMES_SHA256 = "5490bfdc336c30558f21dfd2e047fc5af923399ed9239f33ac10b9105c6918ec"   # README's promote transcript
PROMOTE_OLD = ("calibrating into a stats file of their own so that the demo's `stats.json` does not count the set "
               "twice:")
PROMOTE_NEW = ("calibrating once into a stats file of their own so that the demo's `stats.json` does not count the set "
               "twice (`calibrate` adds to `paired-stats.json` and `paired.jsonl`, and a new demo run keeps both, so "
               "delete them before a rerun):")
WORKFLOW_OLD = "calibrating into a stats file of their own. "
WORKFLOW_NEW = ("calibrating once into a stats file of their own (`calibrate` adds to `workflow-stats.json`, and a new "
                "demo run keeps it, so delete it before a rerun). ")


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def run(args):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = main(args)
    return code, buffer.getvalue()


def refused(args):
    """v1.990: run args, and the code, stdout and stderr."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def refusal(results, stats, sha256):
    return (f"error: {results} is merged into {stats} already (results sha256 {sha256}), so calibrating it again "
            "would count its trials twice\n")


def calibrate_workflow(out):
    """README's workflow `calibrate` command, the demo folder for `demo-run`."""
    return run(["calibrate", "--results", str(out / "workflow-runs.jsonl"), "--stats", str(out / "workflow-stats.json"),
                "--workflows", str(out / "workflows.json")])


def calibrate_promote(out):
    """README's promote example's `calibrate` command, the demo folder for `demo-run`."""
    return run(["calibrate", "--results", str(out / "outcomes.jsonl"), "--stats", str(out / "paired-stats.json"),
                "--outcomes", str(out / "paired.jsonl")])


def promote(out):
    return run(["promote", "--task", "demo_faithfulness_judge", "--challenger", "demo/atlas-max", "--margin", "0.02",
                "--outcomes", str(out / "paired.jsonl"), "--registry", str(out / "models.json"),
                "--tasks", str(out / "tasks.json"), "--stats", str(out / "paired-stats.json")])


def rows(text, first_column):
    """Each table row of `text` whose first cell is `first_column`, split on runs of two or more spaces."""
    found = []
    for line in text.splitlines():
        if line.startswith(first_column + "  "):
            found.append([cell.strip() for cell in line.split("  ") if cell.strip()])
    return found


def test_a_second_workflow_calibrate_is_refused_and_changes_nothing(tmp_path):
    # named test_a_second_workflow_calibrate_counts_each_run_twice until v1.990 (row CAL1), whose calibrate refuses
    # a results file the stats file records, where v1.726's second run doubled each combination's runs
    run_demo(tmp_path)
    code, first = calibrate_workflow(tmp_path)
    assert code == 0 and [r[2:5] for r in rows(first, "demo_review")] == [
        ["59", "60", "0.9114"], ["57", "60", "0.8630"], ["42", "60", "0.5749"]]
    stats = tmp_path / "workflow-stats.json"
    before = stats.read_bytes()
    sha256 = hashlib.sha256((tmp_path / "workflow-runs.jsonl").read_bytes()).hexdigest()
    assert json.loads(before)["results_sha256"] == [sha256]
    args = ["calibrate", "--results", str(tmp_path / "workflow-runs.jsonl"), "--stats", str(stats),
            "--workflows", str(tmp_path / "workflows.json")]
    assert refused(args) == (2, "", refusal(tmp_path / "workflow-runs.jsonl", stats, sha256))
    assert stats.read_bytes() == before
    # v1.750 (row DEMO1): the demo's workflow names `checks`, so the command names the demo's registry, as README's
    code, shown = run(["select-workflow", "demo_review", "--workflows", str(tmp_path / "workflows.json"),
                       "--tasks", str(tmp_path / "workflow-tasks.json"), "--stats",
                       str(tmp_path / "workflow-stats.json"), "--registry", str(tmp_path / "models.json")])
    head = shown.splitlines()[:6]
    assert code == 0 and head[2:5] == ["chosen:    demo_extract=demo/birch-nano, demo_verify=demo/atlas-mid",
                                       "runs:      57/60", "bound:     0.863"]
    assert f"{wilson_lower_bound(57, 60):.3f}" == "0.863"


def test_a_second_promote_calibrate_is_refused_and_promote_prints_the_same(tmp_path):
    # named test_a_second_promote_calibrate_counts_each_item_twice_and_promote_prints_the_same until v1.990 (row
    # CAL1), whose calibrate refuses a results file the stats file records, where v1.726's second run doubled each
    # route's items and appended 1,200 outcomes more
    run_demo(tmp_path)
    code, first = calibrate_promote(tmp_path)
    assert code == 0 and [r[1:4] for r in rows(first, "demo_faithfulness_judge")] == [
        ["demo/atlas-max", "286", "300"], ["demo/atlas-mid", "274", "300"], ["demo/birch-nano", "218", "300"],
        ["demo/birch-pro", "273", "300"]]
    code, after_first = promote(tmp_path)
    assert code == 0
    files = (tmp_path / "paired-stats.json", tmp_path / "paired.jsonl")
    before = [path.read_bytes() for path in files]
    args = ["calibrate", "--results", str(tmp_path / "outcomes.jsonl"), "--stats", str(files[0]),
            "--outcomes", str(files[1])]
    assert refused(args) == (2, "", refusal(tmp_path / "outcomes.jsonl", files[0], OUTCOMES_SHA256))
    assert [path.read_bytes() for path in files] == before
    # 1,200 outcomes under the one hash, the results file's, as the first run left them
    lines = (tmp_path / "paired.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1_200 and {json.loads(line)["dataset_sha256"] for line in lines} == {OUTCOMES_SHA256}
    assert hashlib.sha256((tmp_path / "outcomes.jsonl").read_bytes()).hexdigest() == OUTCOMES_SHA256
    assert json.loads(before[0])["results_sha256"] == [OUTCOMES_SHA256]
    code, after_second = promote(tmp_path)
    assert code == 0 and after_second == after_first
    assert "pairs:                300\n" in after_second and "decision:             hold\n" in after_second


def test_a_new_demo_run_keeps_the_three_files(tmp_path):
    run_demo(tmp_path)
    assert calibrate_promote(tmp_path)[0] == calibrate_workflow(tmp_path)[0] == 0
    before = {name: (tmp_path / name).read_bytes() for name in KEPT}
    assert not set(KEPT) & set(demo.OUTPUTS)
    run_demo(tmp_path)
    assert {name: (tmp_path / name).read_bytes() for name in KEPT} == before
    # so the next run of either command meets the record (v1.990, row CAL1), where it counted the same lines again
    assert calibrate_workflow(tmp_path) == (2, "")
    assert calibrate_promote(tmp_path) == (2, "")
    assert {name: (tmp_path / name).read_bytes() for name in KEPT} == before


def test_each_sentence_says_it_calibrates_once_and_why():
    text = read("README.md")
    found = paragraphs(text, PRODUCTION) + paragraphs(text, WORKFLOWS)   # the workflow one in its own from v1.727
    [promote_lead] = [p for p in found if p.startswith("The demo's `outcomes.jsonl` has one line per judge and item")]
    [workflow_lead] = [p for p in found if p.startswith("After `model-routing demo --out ./demo-run` these two "
                                                         "commands pick a route per step ")]
    assert promote_lead.endswith(PROMOTE_NEW) and promote_lead.count(PROMOTE_NEW) == 1
    assert workflow_lead.count(WORKFLOW_NEW + "`demo/birch-nano` at both steps passes 42 runs") == 1
    assert text.count(PROMOTE_NEW) == text.count(WORKFLOW_NEW) == 1
    assert "calibrating into a stats file of their own" not in text
    # each names the files its command writes to
    assert "--stats demo-run/paired-stats.json --outcomes demo-run/paired.jsonl\n" in text
    assert "--stats demo-run/workflow-stats.json --workflows demo-run/workflows.json\n" in text
    assert PROMOTE_NEW.isascii() and WORKFLOW_NEW.isascii() and "v1." not in PROMOTE_NEW + WORKFLOW_NEW


def test_the_section_at_its_bytes():
    assert len(PROMOTE_NEW.encode("utf-8")) - len(PROMOTE_OLD.encode("utf-8")) == PROMOTE_GROWN_V1_726 == 128
    assert len(WORKFLOW_NEW.encode("utf-8")) - len(WORKFLOW_OLD.encode("utf-8")) == WORKFLOW_GROWN_V1_726 == 107
    # v1.727 (row DOC55) moves the workflow example and the paragraph before it out of the section, so add them back
    # and v1.731 (row PRICE1d) adds the sentence on `prices --check` and its transcript, so take them out
    # and from v1.762 (row DEL3a) the paragraph on the depth cap, so take it out too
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
    section = size(read("README.md"), PRODUCTION) + MOVED_V1_727 - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035
    assert section == SECTION_V1_725 + GROWN_V1_726 == 28_981 < PRODUCTION_CAP_V1_629 == 30_000
    assert PRODUCTION_CAP_V1_629 - section == 1_019


def test_design_and_changelog_state_v1_726():
    design = read("DESIGN.md")
    five2 = design[design.index("\n### 5.2 "):design.index("\n### 5.3 ")]
    [bullet] = [line for line in five2.split("\n") if line.startswith("- v1.726 README examples calibrate once "
                                                                     "(row CHAIN1i, review iter-589 should-fix 1; ")]
    for kept in ("prints 118, 114 and 84 of 120 runs, bounds 0.9413, 0.8952 and 0.6128",
                 "`runs: 114/120` and `bound: 0.895` for the same pick",
                 "prints 572, 548, 436 and 546 of 600, bounds 0.9334, 0.8881, 0.6896 and 0.8844",
                 "leaves 2,400 outcomes in `paired.jsonl` under its one hash",
                 "128 bytes more in the promote sentence and 107 in the workflow one",
                 "the section is 28,981 bytes by the 12.8 measure, 1,019 under v1.629's 30,000-byte cap"):
        assert bullet.count(kept) == 1, kept
    assert five2.index("\n- v1.725 README workflow example (row CHAIN1h, ") < five2.index("\n- v1.726 README examples ")
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.726 (")]
    assert line.startswith("- v1.726 (2026-11-29): docs and tests (5.2, row CHAIN1i, review iter-589 should-fix 1). ")
    assert len(line.encode("utf-8")) <= 600 and line.isascii()
    # the last line until v1.727 (row DOC55) came next
    lines = read("CHANGELOG.md").splitlines()
    assert lines[lines.index(line) + 1].startswith("- v1.727 (")
