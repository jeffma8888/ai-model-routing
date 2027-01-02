"""DESIGN 4.7 and 4.8 v1.743 (row CHAIN4a, the library part of row CHAIN4): paired whole runs.

A run line may carry an `item`, which counts as a run line without one counts, and `pair_workflow_outcomes`
reads two combinations' outcomes from a workflow's run lines on the items both ran, one per item, for
`paired_promotion`, so a challenger combination is set against the current one on paired whole runs. Every
number below is worked by hand from the demo's run lines (DESIGN 11 v1.725) or a fiction fixture. Committed red
ahead of the code: the API is read through ``model_routing`` at call time, so each API test fails on v1.742
instead of the module failing to import.
"""

import copy
import hashlib
import math
import re
import shutil
from pathlib import Path
from statistics import NormalDist

import pytest

import model_routing
from model_routing import Workflow, calibrate_from_results, load_records, load_workflows, paired_promotion, run_demo

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
# row T58 (review iter-612 should-fix 2): every committed evidence/ file at d57b1bc, by `evidence_digest`; a slice
# that changes a byte of evidence/ restates both and the version in the pin test's docstring
# (review iter-613 nit 5); restated at v1.772 (row P2c2, review iter-655-fallback must-fix 1)
LOCAL_ONLY = ("__pycache__", ".DS_Store")   # what importing a script and a file browser write; never committed
EVIDENCE_FILES = 98  # 86 until v1.772 (row P2c2) added evidence/longtail-swe/registry.json, 87 until v1.775 (row P2d)
# 88 until v1.822 (row E28a) added evidence/routerbench/rate_limits.py and rate-limits.json
# 90 until v1.857 (row E29a) added evidence/llmrouterbench/rate_limits.py and rate-limits.json
# 92 until v1.863 (row E30a) added evidence/routerbench/outage.py and outage.json
# 94 until v1.914 (row ENSEMBLE3a) added evidence/routerbench/panel.py and panel.json
# 96 until v1.920 (row ENSEMBLE4a) added evidence/llmrouterbench/panel.py and panel.json
# v1.860 (row T122): d06ae0fec5e6d7a0f0d26fa36a04cf2d6de9e34c15ce3043ae965e5516768aea, its non-path check
EVIDENCE_SHA256 = "759ab4c7a491ed071801b47b0bccdf8fe379fad026642be0ce0d41fc53a6dac0"  # v1.1184: the three evidence scripts' fetch closes each HTTP error it catches
# 30ee4f16976f7dd1c05d5d82d0ec3fc2b6c67e79c7f852435e4612619e40a416 from v1.1148 until v1.1184 (row RW3: evidence/tau2-bench/convert.py, evidence/livecodebench/convert.py and evidence/ledger-handoff/results.py close each HTTP error their `fetch` catches once read)
# 2d8bac93d8bf5d9fd229b5efa379600db4972750e3231af0da883ede4a965ad8 from v1.1147 until v1.1148 (row CI38i: evidence/livecodebench/convert.py takes a download of another size than its pin as a failed attempt)
# 9919e7e240f9b101803b4d1f12eee794ff16dcbce66a548d8e32b1ac5ceee073 from v1.1142 until v1.1147 (row CI38h: evidence/ledger-handoff/results.py waits after a 429 or 503 and gives a refused file twelve attempts)
# 092f6625721627c1378d10f5c4828f6024f51b28a65b742c90a35869e443fc7b from v1.1141 until v1.1142 (row CI38g: evidence/livecodebench/convert.py gives a refused file twelve attempts)
# 4902f4e055c02ae3b94ca32e62823a16759ce4db6bfc55f7dfda0bfefa9b77c8 from v1.1130 until v1.1141 (row CI38f: evidence/tau2-bench/convert.py gives a refused file twelve attempts)
# 01f467b10660547f10a203f6f02a73d8955315a639e4a9d44c73d2dc2bf63604 at v1.1130 before review iter-1118 nit 1 (the ATTEMPTS comment names REFUSED_ATTEMPTS)
# 88607180f80d0fb98360015e76979a97518e4bb47d5cfd9926497318c29b8c5e from v1.1129 until v1.1130 (row CI38e: evidence/tau2-bench/convert.py gives a refused file six attempts)
# fd86d4b72424d8e44f55448ca7a9170d6ddb52141c969943d11191026cb331c4 from v1.1121 until v1.1129 (row CI38d: evidence/tau2-bench/convert.py waits after a 429 or 503)
# 1cf4d67925234fa3eec2b85ce9a44b485ead11fad04b67f92dfaf10593a2501d from v1.1118 until v1.1121 (row FAM1b: evidence/autobench-2026/convert.py refuses a padded pool family)
# 8b64210d749e7573f6c417d44317fe68ac9cd965bd182c423d7ff0592272eb75 from v1.1116 until v1.1118 (row SLICE4: evidence/autobench-2026/convert.py refuses a padded label)
# abe47d5746affe6eeb8faf8ab4db9b11d891e3bb4be2a6daa69e7b2e141ab2b1 from v1.1107 until v1.1116 (row CI38c: evidence/livecodebench/convert.py waits at least WAIT_DEFAULT after a 429 or 503)
# 7cf51e3128b8b4cb8a9addaf18960f2758e084862babdbb57a5610a8d05aabb8 from v1.921 until v1.1107 (row CI38a: evidence/livecodebench/convert.py waits after a 429 or 503)
# d081f8e98b9e3e0186561230ac35a2809802f3fad0d499dc982accf62f4221d0 from v1.920 until v1.921 (row ENSEMBLE4b: evidence/llmrouterbench/RESULTS.md's line after the panel blocks says the `evidence` workflow reruns them)
# 68c4595d09fcedb1d6a4da06119908b96b440271e3a3e3b2ce53f65c3ef21c53 at 57599a80, before review iter-857 should-fix 1 restated bullet 6's last sentence, never pushed
# 6d2e89feaa41a60cd3f38d2645f9162dc7111fa3778e89a7e77f74112416665f from v1.915 until v1.920 (row ENSEMBLE4a: evidence/llmrouterbench/panel.py and panel.json added, and its RESULTS.md gains `## Panel bound`)
# f80c6822b66e748ab2c7e6704b833e55d423a720646125c5b8d55220b20e55a1 from v1.914 until v1.915 (row ENSEMBLE3b: evidence/routerbench/RESULTS.md's line after the panel blocks says the `evidence` workflow reruns them)
# ff6715921f78a507695ac15e0a9ce990bf7e3af90f73e382b11a1a6016309f9e from v1.913 until v1.914 (row ENSEMBLE3a: evidence/routerbench/panel.py and panel.json, and RESULTS.md's line after the panel blocks and its `bash` block name them)
# a77ea043cc8071abaa02fb5b1b9c7b27a3f15786948a86cc098352dcf1a8d6f3 from v1.868 until v1.913 (row ENSEMBLE2: evidence/routerbench/RESULTS.md gains `## Panel bound`)
# 761fa2bd3869e5063d058ab7fd57ee490bfb668cb0074c5bfac5eac6e8706246 from v1.867 until v1.868 (row E30c: evidence/routerbench/RESULTS.md's line before the outage block says the `evidence` workflow reruns it)
# 466f731cf05a786289ba55c3038a24838d3e69018bfa8e0c084e59bdae592894 from v1.865 until v1.867 (row E30b: evidence/routerbench/outage.py gains --table and RESULTS.md gains ## While one model is down)
# fd21b93820a961bc92d6d8911172b5340b8ddfb54843b7831f259113fbedd06d from v1.864 until v1.865 (row DOC75: evidence/routerbench/outage.py's docstring names its spec as 12.36, out of 12.33)
# 234eb6c80c0002195775795c0b7fe3dacf6ece0bc6a287575452a8090f07d6b5 from v1.863 until v1.864 (row T124: evidence/routerbench/outage.py resolves the file it compares and its docstring says so)
# e1924c611dfe21427bd6dcee0bf7baf82b4e31b68a4794de300cc3b2590d0379 from v1.861 until v1.863 (row E30a: evidence/routerbench/outage.py and outage.json added, nothing else under evidence/ changed)
# 66fc63b6199be36c60bb9616537671adfc363c6170f179a89b0bbd2074b8e148 from v1.859 until v1.860 (row T122: evidence/llmrouterbench/rate_limits.py refuses a non-path `__file__` with the same `ImportError` and its docstring reflows)
# d495ca385da90d131b0573496eea33e3cdd5e187d50f9a5d7b73c870a92ee818 from v1.858 until v1.859 (row T121: evidence/llmrouterbench/rate_limits.py checks the module it reuses and its RESULTS.md readings are restated)
# 86d4a3f6f6145f9dd29b5804a3bb210944cf45f9d51cf4672258b3535d133300 from v1.857 until v1.858 (row E29b: evidence/llmrouterbench/RESULTS.md gains `## Under a request limit`)
# 2f3e7e0d8c1ae328b21b2b7defd03003fc3b903b7175aa211d6ded4e2cbd444f from v1.854 until v1.857 (row E29a: the
# LLMRouterBench rate-limit script and its file added, nothing else under evidence/ changed);
# ca9fd7c2ba60e43a11ce5967532ca709303951ab9ac3842d234f1bd18298c474 from v1.845 until v1.854 (row E28f: rate_limits.py
# runs the five seeds in five fork worker processes, rate-limits.json unchanged);
# fde767200a1331d77f3d481c34b8f7985a0d2cf8f53429851981e79999848bdd from v1.844 until v1.845 (row T111: RouterBench's
# RESULTS.md names the seeds, says which readings are seed 0's and counts the rows where seed 0 is its range's mild end);
# 51ee76811558e585d5574eebc126b65adb86c97ed3f24d6b3386459add068c26 from v1.835 until v1.844 (row E28e: the RouterBench
# rate-limit replay runs seeds 0 to 4 and each row of rate-limits.json gains its spread);
# 89e7a78b74c1ee12c4a0a3014ede9aa9e336d9b6cb7749b47ea6b64e983986ed from v1.834 until v1.835 (row T105: the RouterBench
# converter's comment says only _frombuffer of the two listed names warns when read through numpy.core);
# 0b28484c76fdae4a08fb235b342a57c21641508a2833ed9333fb6fd1571d3ec3 from v1.833 until v1.834 (row T104: the RouterBench
# converter's fallback comment names NumPy 1.26's numpy._core stubs);
# f92e8102bd8426724f6d2385c4cf6d64201f21fb4f8368320ac56909db8e31ff from v1.832 until v1.833 (row CI39: the RouterBench
# converter's find_class reads a listed numpy.core global through numpy._core);
# aaecaf836d7b90e8ef10986f589da3219ce33f3fd7d10863d842b67d86feb6f8 from v1.827 until v1.832 (row E28d: RouterBench's
# RESULTS.md gives its evaluate step about 11 seconds, as the `evidence` workflow reruns it);
# 8e17ba76a3c72bf5a0983f7907c09754aa649af9d908e87f15e939de3698ddd2 from v1.825 until v1.827 (row DOC69a: rate_limits.py's
# docstring and RouterBench's RESULTS.md name the replay's spec as 12.33, out of 12.7);
# b8ec9eb1dc0cc2ce3635ac45bdc080e274699359b42f399d48e1b6ec8327896d from v1.824 until v1.825 (row E28c: the RouterBench
# `fetch` retries, RESULTS.md says the workflow reruns the replay);
# 6621ea2e8f93d9b0a77e2c505576f4b1f1a80e3875509d9a131ec63f7cc1cdd2 from v1.822 (the RouterBench replay) until v1.824
# (row E28b: rate_limits.py --table, its import order, RESULTS.md `## Under a request limit`);
# dace551a3c1e68bd1c3eb74ced82777554956584dd2704a1b7216302b6855958 from v1.775 (evidence/registry-pair/registry.json
# and the four docs naming it) until v1.822
RUN_LINE_KEY = re.compile(r'"workflow"\s*:')
NANO, MID = "demo/birch-nano", "demo/atlas-mid"
STEPS = ("demo_extract", "demo_verify")
BOTH_MID = ((STEPS[0], MID), (STEPS[1], MID))     # 59 of 60 runs pass, 0.008 USD a run
NANO_MID = ((STEPS[0], NANO), (STEPS[1], MID))    # 57 of 60 pass, 0.0042 USD a run, so the cheaper one

WF = Workflow("intake", ["extract", "draft"], 0.5)
A = (("extract", "v/a"), ("draft", "v/b"))
B = (("extract", "v/a"), ("draft", "v/c"))
C = (("extract", "v/c"), ("draft", "v/c"))


def pair_workflow_outcomes(*args, **kwargs):
    return model_routing.pair_workflow_outcomes(*args, **kwargs)


def run(routes, correct, item=None, cost=0.25, workflow="intake"):
    row = {"workflow": workflow, "routes": [{"step": s, "route": r} for s, r in routes],
           "correct": correct, "cost_usd": cost}
    if item is not None:
        row["item"] = item
    return row


@pytest.fixture(scope="module")
def demo_out(tmp_path_factory):
    folder = tmp_path_factory.mktemp("demo")
    run_demo(folder)
    return folder


def demo_rows(folder, items=True):
    """The demo's 180 run lines, 60 per combination; run i of a block answers item q<i> when `items`."""
    rows = load_records(folder / "workflow-runs.jsonl")
    assert len(rows) == 180
    # from v1.758 (row DEMO2, 11 v1.758) the demo's own lines carry an item, which `items` False takes out
    return [dict(row, item=f"q{i % 60:02d}") if items else {k: v for k, v in row.items() if k != "item"}
            for i, row in enumerate(rows)]


# ---- the done-criteria tests ----------------------------------------------------------------------------------

def test_items_on_the_demo_run_lines_keep_its_stats_bytes(demo_out, tmp_path):
    workflows = load_workflows(demo_out / "workflows.json")
    plain = calibrate_from_results(demo_rows(demo_out, items=False), workflows=workflows)
    with_items = calibrate_from_results(demo_rows(demo_out), workflows=workflows)
    plain.save(tmp_path / "plain.json")
    with_items.save(tmp_path / "items.json")
    assert (tmp_path / "items.json").read_bytes() == (tmp_path / "plain.json").read_bytes()
    assert with_items.workflow_runs("demo_review")[BOTH_MID][:2] == (59, 60)
    assert with_items.workflow_runs("demo_review")[NANO_MID][:2] == (57, 60)


def test_the_demo_combinations_pair_on_their_60_items_by_hand(demo_out):
    workflow = load_workflows(demo_out / "workflows.json")["demo_review"]
    mine, theirs = pair_workflow_outcomes(demo_rows(demo_out), workflow=workflow, current=BOTH_MID,
                                          challenger=NANO_MID)
    assert list(mine) == list(theirs) == [f"q{i:02d}" for i in range(60)]
    # test_demo_workflow.py: (7 * i) % 60 < passes, so atlas-mid at both steps fails run 17 alone and
    # birch-nano then atlas-mid fails runs 17, 34 and 51
    assert [k for k, v in mine.items() if not v] == ["q17"]
    assert [k for k, v in theirs.items() if not v] == ["q17", "q34", "q51"]
    # b = 2 (q34 and q51), c = 0, n = 60: p = 2 * comb(2, 0) / 2 ** 2 = 0.5, and the adjusted Wald bound with
    # bt = 3 / 62 and ct = 1 / 62 is -2 / 62 - z * sqrt((4 / 62 - (2 / 62) ** 2) / 62) = -0.0949707...
    z = NormalDist().inv_cdf(0.975)
    by_hand = -2 / 62 - z * math.sqrt((4 / 62 - (2 / 62) ** 2) / 62)
    assert by_hand == pytest.approx(-0.0949707603104826, rel=1e-12)
    loose = paired_promotion(mine, theirs, margin=0.10, cheaper=True)
    assert (loose.decision, loose.basis, loose.pairs, loose.unpaired) == ("promote", "non_inferior", 60, 0)
    assert (loose.current_only, loose.challenger_only, loose.p_value) == (2, 0, 0.5)
    assert (loose.current_rate, loose.challenger_rate) == (59 / 60, 57 / 60)
    assert loose.difference == -2 / 60
    assert loose.lower_bound == pytest.approx(by_hand, rel=1e-12)
    tight = paired_promotion(mine, theirs, margin=0.05, cheaper=True)
    assert (tight.decision, tight.basis, tight.pairs) == ("hold", None, 60)


def test_a_run_line_without_an_item_is_counted_as_at_v1_710():
    rows = [run(A, True), run(A, False), run(A, True, "i9"), run(B, True)]
    stats = calibrate_from_results(rows, workflows={"intake": WF})
    assert stats.workflow_runs("intake") == {A: (2, 3, 0.75), B: (1, 1, 0.25)}
    assert stats.items() == []


# ---- the run line's item --------------------------------------------------------------------------------------

@pytest.mark.parametrize("item", ["", 5, None, True, ["i1"]])
def test_calibrate_refuses_an_item_that_is_not_a_non_empty_string(item):
    row = dict(run(A, True), item=item)
    with pytest.raises(ValueError, match="'item' must be a non-empty string") as caught:
        calibrate_from_results([run(A, True), row], workflows={"intake": WF})
    assert repr(row) in str(caught.value)


def test_the_item_check_comes_after_the_cost_check():
    with pytest.raises(ValueError, match="'cost_usd' must be a finite number"):
        calibrate_from_results([dict(run(A, True, cost=-1.0), item="")], workflows={"intake": WF})


def test_an_item_does_not_open_a_run_line_to_other_keys():
    with pytest.raises(ValueError, match=r"also got \['task'\]"):
        calibrate_from_results([dict(run(A, True, "i1"), task="extract")], workflows={"intake": WF})


# ---- the pairing on a fiction fixture --------------------------------------------------------------------------

FIXTURE = [
    run(A, True, "i1"), run(B, False, "i1"),
    run(A, False, "i2"), run(B, True, "i2"),
    run(A, True, "i3"), run(A, True, "i3"),            # one combination ran i3 twice, alike: counted once
    run(B, True, "i4"),                                # only the challenger ran i4: unpaired
    run(C, False),                                     # a third combination, no item: neither read nor refused
    {"task": "extract", "model": "v/a", "correct": True},  # a trial: not read
    {"workflow": "other", "routes": "not checked"},    # another workflow's line: not read, not checked
]


def test_the_fixture_pairs_on_the_items_both_ran_in_first_read_order():
    rows = copy.deepcopy(FIXTURE)
    mine, theirs = pair_workflow_outcomes(iter(rows), workflow=WF, current=A, challenger=B)
    assert mine == {"i1": True, "i2": False, "i3": True} and list(mine) == ["i1", "i2", "i3"]
    assert theirs == {"i1": False, "i2": True, "i4": True} and list(theirs) == ["i1", "i2", "i4"]
    assert rows == FIXTURE   # no row is changed
    check = paired_promotion(mine, theirs, margin=0.0, min_pairs=1)
    assert (check.pairs, check.unpaired, check.current_only, check.challenger_only) == (2, 2, 1, 1)


def test_each_mapping_keeps_its_own_first_read_order_unsorted():
    """Review iter-612 should-fix 1: unsorted first appearances, in a different order for each combination."""
    rows = [run(A, True, "z9"), run(B, False, "m5"), run(A, False, "a1"), run(B, True, "z9"),
            run(A, True, "m5"), run(B, True, "a1")]
    mine, theirs = pair_workflow_outcomes(rows, workflow=WF, current=A, challenger=B)
    assert list(mine.items()) == [("z9", True), ("a1", False), ("m5", True)]
    assert list(theirs.items()) == [("m5", False), ("z9", True), ("a1", True)]


@pytest.mark.parametrize("rows, position", [
    ([run(A, True, "i1", cost=1.7e308), run(A, False, "i2", cost=1.7e308), run(B, True, "i1")], 2),
    ([run(A, True, "i1"), run(C, True, cost=1.7e308), run(C, False, cost=1.7e308), run(B, True, "i1")], 3),
])
def test_a_summed_cost_past_the_largest_float_raises_at_the_row_calibrate_refuses(rows, position):
    """Review iter-612 must-fix 1: the reader sums each combination's costs over the rows, as calibrate does."""
    with pytest.raises(ValueError, match="largest float") as calibrated:
        calibrate_from_results(rows, workflows={"intake": WF})
    assert repr(rows[position - 1]) in str(calibrated.value)
    with pytest.raises(ValueError, match=rf"^row {position}: .*largest float"):
        pair_workflow_outcomes(rows, workflow=WF, current=A, challenger=B)


def test_a_combination_given_as_lists_reads_as_its_tuples():
    as_lists = [list(pair) for pair in A]
    assert pair_workflow_outcomes(FIXTURE, workflow=WF, current=as_lists, challenger=list(B)) == \
        pair_workflow_outcomes(FIXTURE, workflow=WF, current=A, challenger=B)


def test_two_runs_of_one_item_that_disagree_raise_naming_the_combination_and_item():
    rows = [run(A, True, "i1"), run(B, True, "i1"), run(B, False, "i1")]
    with pytest.raises(ValueError, match=re.escape("challenger combination has conflicting outcomes for item 'i1'")):
        pair_workflow_outcomes(rows, workflow=WF, current=A, challenger=B)


def test_a_run_of_either_combination_without_an_item_raises_naming_its_position():
    for routes in (A, B):
        rows = [run(A, True, "i1"), run(B, True, "i1"), run(routes, True)]
        with pytest.raises(ValueError, match=r"^row 3 .*no 'item'.*cannot be paired"):
            pair_workflow_outcomes(rows, workflow=WF, current=A, challenger=B)


@pytest.mark.parametrize("bad, word", [
    (run(A, "yes", "i1"), "must be true or false"),
    (run(A, True, ""), "'item' must be a non-empty string"),
    (run((("draft", "v/b"), ("extract", "v/a")), True, "i1"), "out of the workflow's order"),
    (dict(run(A, True, "i1"), model="v/a"), r"also got \['model'\]"),
])
def test_a_bad_run_line_of_the_workflow_raises_naming_its_position(bad, word):
    with pytest.raises(ValueError, match=r"^row 2: .*" + word):
        pair_workflow_outcomes([run(A, True, "i1"), bad, run(B, True, "i1")], workflow=WF, current=A,
                               challenger=B)


def test_a_row_that_is_not_an_object_raises_naming_its_position():
    with pytest.raises(ValueError, match=r"^row 2 must be an object"):
        pair_workflow_outcomes([run(A, True, "i1"), ["workflow"], run(B, True, "i1")], workflow=WF, current=A,
                               challenger=B)


def test_every_row_is_checked_before_a_combination_with_no_run_line_raises():
    with pytest.raises(ValueError, match=r"^row 2: "):
        pair_workflow_outcomes([run(A, True, "i1"), run(C, "no")], workflow=WF, current=A, challenger=B)
    with pytest.raises(ValueError, match=re.escape("challenger combination")) as caught:
        pair_workflow_outcomes([run(A, True, "i1"), run(C, True, "i1")], workflow=WF, current=A, challenger=B)
    assert "no run line" in str(caught.value)


@pytest.mark.parametrize("kwargs, word", [
    (dict(workflow="intake", current=A, challenger=B), "workflow must be a Workflow"),
    (dict(workflow=WF, current="v/a", challenger=B), "current must be a list or tuple"),
    (dict(workflow=WF, current=A, challenger=(("extract", "v/a"), ("draft", ""))), "challenger must be a list"),
    (dict(workflow=WF, current=(("extract", "v/a"),), challenger=B), "current must name each step"),
    (dict(workflow=WF, current=A, challenger=(("draft", "v/c"), ("extract", "v/a"))), "challenger must name each"),
    (dict(workflow=WF, current=A, challenger=A), "must differ"),
])
def test_bad_arguments_raise_before_any_row_is_read(kwargs, word):
    with pytest.raises(ValueError, match=word):
        pair_workflow_outcomes([["not a row"]], **kwargs)


# ---- the export, the files and the docs ------------------------------------------------------------------------

def test_the_reader_is_exported_after_workflow_run():
    names = model_routing.__all__
    assert names[names.index("WorkflowRun") + 1] == "pair_workflow_outcomes"
    assert model_routing.pair_workflow_outcomes is model_routing.promotion.pair_workflow_outcomes


def evidence_files(root):
    """(POSIX relative path, path) of each file under ``root``, in relative-path order, as `evidence_digest` reads
    them; a path with a ``LOCAL_ONLY`` part is skipped, and any other hidden file is read (review iter-613
    should-fix 1)."""
    return sorted((p.relative_to(root).as_posix(), p) for p in root.rglob("*") if p.is_file() and not any(
        part in LOCAL_ONLY for part in p.relative_to(root).parts))


def evidence_digest(root):
    """(file count, sha256) over the files under ``root`` in relative-path order, each hashed as its POSIX relative
    path, a NUL, its byte length, a NUL and its bytes, so a changed byte, a renamed file or a byte moved across two
    files moves it. A ``__pycache__`` folder, which importing an evidence script writes, and a ``.DS_Store`` are
    skipped: neither is committed. It reads paths and bytes only, so a file mode, an empty folder or a symlink
    swapped for a copy of its target hashes alike (review iter-613 nit 4)."""
    digest = hashlib.sha256()
    files = evidence_files(root)
    for rel, path in files:
        data = path.read_bytes()
        digest.update(f"{rel}\0{len(data)}\0".encode("utf-8"))
        digest.update(data)
    return len(files), digest.hexdigest()


def test_every_committed_evidence_file_keeps_its_bytes():
    """DESIGN 4.8 v1.743's unchanged clause: every evidence file keeps its v1.742 bytes, results, notes and
    scripts alike, pinned by one sha256 over the tree (row T58); from v1.772 (row P2c2) the pin is of v1.772's
    tree, which adds evidence/longtail-swe/registry.json and restates the lines naming the Longtail-SWE price source."""
    assert evidence_digest(EVIDENCE) == (EVIDENCE_FILES, EVIDENCE_SHA256), (
        "a file under evidence/ changed, was added or went: `git status --short evidence` names it; restate the pin "
        "only in a slice that changes evidence/")


def test_the_evidence_pin_moves_with_one_byte_a_name_a_boundary_or_a_file(tmp_path):
    tree = tmp_path / "evidence"
    shutil.copytree(EVIDENCE, tree, ignore=shutil.ignore_patterns(*LOCAL_ONLY))
    assert evidence_digest(tree) == (EVIDENCE_FILES, EVIDENCE_SHA256)
    (tree / "__pycache__").mkdir()
    (tree / "__pycache__" / "convert.cpython-310.pyc").write_bytes(b"skipped")
    (tree / ".DS_Store").write_bytes(b"skipped")
    assert evidence_digest(tree) == (EVIDENCE_FILES, EVIDENCE_SHA256)
    (_, first), (_, second) = evidence_files(tree)[:2]   # the first two the digest reads, one after the other
    one, two = first.read_bytes(), second.read_bytes()
    assert len(one) > 1
    middle = len(one) // 2
    first.write_bytes(one[:middle] + bytes([one[middle] ^ 1]) + one[middle + 1:])
    flipped = evidence_digest(tree)
    assert flipped[0] == EVIDENCE_FILES and flipped[1] != EVIDENCE_SHA256
    first.write_bytes(one)
    assert evidence_digest(tree) == (EVIDENCE_FILES, EVIDENCE_SHA256)
    renamed = first.with_name("renamed-" + first.name)   # the same bytes under a new name
    first.rename(renamed)
    moved = evidence_digest(tree)
    assert moved[0] == EVIDENCE_FILES and moved[1] not in (EVIDENCE_SHA256, flipped[1])
    renamed.rename(first)
    assert evidence_digest(tree) == (EVIDENCE_FILES, EVIDENCE_SHA256)
    first.write_bytes(one[:-1])   # the two files' bytes, read one after the other, are unchanged
    second.write_bytes(one[-1:] + two)
    shifted = evidence_digest(tree)
    assert shifted[0] == EVIDENCE_FILES and shifted[1] not in (EVIDENCE_SHA256, flipped[1], moved[1])
    first.write_bytes(one)
    second.write_bytes(two)
    assert evidence_digest(tree) == (EVIDENCE_FILES, EVIDENCE_SHA256)   # review iter-613 nit 2
    for name in ("new.md", ".hidden.md"):
        (tree / name).write_bytes(b"")
        added = evidence_digest(tree)
        assert added[0] == EVIDENCE_FILES + 1 and added[1] != EVIDENCE_SHA256
        (tree / name).unlink()
        assert evidence_digest(tree) == (EVIDENCE_FILES, EVIDENCE_SHA256)


def test_the_length_in_the_frame_tells_apart_bodies_that_hold_a_nul(tmp_path):
    """Two trees whose path-and-bytes streams are one stream, told apart only by each file's length (review
    iter-613 nit 1)."""
    trees = ({"a": b"P", "b": b"Q", "c": b"Rd\0S"}, {"a": b"Pb\0Q", "c": b"R", "d": b"S"})
    assert b"".join(k.encode() + b"\0" + v for k, v in sorted(trees[0].items())) == b"".join(
        k.encode() + b"\0" + v for k, v in sorted(trees[1].items()))
    digests = []
    for index, files in enumerate(trees):
        root = tmp_path / str(index)
        root.mkdir()
        for name, body in files.items():
            (root / name).write_bytes(body)
        digests.append(evidence_digest(root))
    assert digests[0][0] == digests[1][0] == 3 and digests[0][1] != digests[1][1]


def test_no_committed_evidence_file_holds_a_run_line():
    """A scope check beside the byte pin above: a run line's item changes no count, so it can reach no committed
    results file, and no `.json` or `.jsonl` file holds a run line's key, with or without space before its colon."""
    assert RUN_LINE_KEY.search('{"workflow":"intake"}') and RUN_LINE_KEY.search('{"workflow" :\n "intake"}')
    assert not RUN_LINE_KEY.search('{"workflows": "w.json"}')
    files = [p for p in EVIDENCE.rglob("*") if p.suffix in (".json", ".jsonl") and p.is_file()]
    assert files
    assert [p.relative_to(EVIDENCE).as_posix() for p in files
            if RUN_LINE_KEY.search(p.read_text(encoding="utf-8"))] == []


def test_the_spec_changelog_and_note_state_v1_743():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    status = design.splitlines()[2]
    # from v1.744 (row CHAIN4c) its clause came second; from v1.748 (row CHAIN6b) it has left the line, so it is in
    # CHANGELOG.md alone and v1.744's ended the line, from v1.749 (row CHAIN6c) v1.745's, from v1.750 (row DEMO1) v1.746's
    # from v1.751 (row DOC59a) v1.747's and from v1.752 (row DOC59b) v1.748's
    assert "; v1.743, " not in status and status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")  # the oldest clause kept ends it
    # until v1.750: v1.749 (row CHAIN6c) to v1.745; v1.750 (row DEMO1) to v1.746 until v1.751; from v1.751 (row DOC59a) v1.751 to v1.747; from v1.752 (row DOC59b) v1.752 to v1.748, from v1.753 (row DOC60) v1.753 to v1.749, from v1.754 (row DOC61) v1.754 to v1.750, from v1.755 (row CHAIN7) v1.755 to v1.751 and from v1.756 (row GATE2) v1.756 to v1.752 until v1.757
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.1202", "v1.1201", "v1.1200", "v1.1199", "v1.1198"]
    four_seven = design[design.index("\n### 4.7 "):design.index("\n### 4.8 ")]
    assert four_seven.count("\n- v1.743 (row CHAIN4a, 4.8 v1.743): `pair_workflow_outcomes` reads ") == 1
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. Routing")]
    assert four.count("those four keys and no other (from v1.743 also an `item`, 4.8 v1.743).") == 1
    assert four.count("token counts and `latency_ms` too, and `item` until v1.743: a row is a run or a trial") == 1
    assert four.count("from v1.743 an `item` that is not a non-empty `str` (4.8 v1.743), and a run whose") == 1
    mine = four[four.index("\n- v1.743 paired whole runs (row CHAIN4a, the library part of row CHAIN4): "):]
    for kept in ("`pair_workflow_outcomes(rows, *, workflow, current, challenger) -> tuple[dict, dict]`",
                 "named by its 1-based position", "counts once when every run of it agrees",
                 "  - Tests (tests/test_workflow_promotion.py): ", "(row CHAIN4b, which v1.745 adds in 10)",
                 "(row CHAIN4d, which v1.746 adds in 5.2)",   # from v1.746 (row CHAIN4d)
                 "(row CHAIN4c, which v1.744 adds in 7)",   # from v1.744 (row CHAIN4c)
                 "`lower_bound` -0.0949707603104826", "gains `pair_workflow_outcomes`, after `WorkflowRun`"):
        assert mine.count(kept) == 1, kept
    for line in [status] + mine.splitlines():
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000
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
    assert changelog[-460].startswith("- v1.743 (2026-11-30): spec, code and tests (4.7, 4.8, row CHAIN4a). "
                                    "A run line may carry an `item`")
    assert changelog[-460].isascii() and len(changelog[-460].encode("utf-8")) <= 600
    assert changelog[-461].startswith("- v1.742 (2026-11-30): ")
    note = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    assert note.count("From v1.743 `pair_workflow_outcomes` reads two combinations' outcomes on the items both ran, "
                      "for `paired_promotion`, so a challenger combination is checked against the pick on paired "
                      "whole runs, and from v1.745 `model-routing promote --workflow` runs that check from the command "
                      "line. From v1.747 a workflow names the earlier step each step checks, ") == 1  # v1.745 (row CHAIN4b); v1.748 (row CHAIN6b)
    assert "The change: a challenger combination that replaces the pick only on paired whole runs." not in note
