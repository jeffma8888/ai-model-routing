"""`model-routing promote --workflow` (DESIGN 10 v1.745, row CHAIN4b).

The command sets a challenger combination of a workflow against the current one on the items both ran, by
`pair_workflow_outcomes` and `paired_promotion` (4.7, 4.8 v1.743), the challenger admitted on the stats file
and `cheaper` read from each combination's mean cost per run in the paired file. Every number below is worked
by hand from the demo's run lines (DESIGN 11 v1.725), as tests/test_workflow_promotion.py works them. From v1.750
(row DEMO1) the demo's workflow names `checks`; these tests pin a workflow without them, so the fixture writes
v1.725's workflows file over the demo's (tests/test_demo_workflow.py `without_checks`).
"""

import json
import math
import re
from pathlib import Path
from statistics import NormalDist

import pytest

from test_demo_workflow import without_checks

from model_routing import load_records, run_demo
from model_routing.cli import _build_parser, main

ROOT = Path(__file__).resolve().parent.parent
MID, NANO = "demo/atlas-mid", "demo/birch-nano"
BOTH_MID = f"demo_extract={MID},demo_verify={MID}"
NANO_MID = f"demo_extract={NANO},demo_verify={MID}"
BOTH_NANO = f"demo_extract={NANO},demo_verify={NANO}"
BOUND = -2 / 62 - NormalDist().inv_cdf(0.975) * math.sqrt((4 / 62 - (2 / 62) ** 2) / 62)


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    """The demo's folder, its 180 run lines with run i of a block as item q<i>, and their stats file."""
    folder = tmp_path_factory.mktemp("demo")
    run_demo(folder)
    without_checks(folder)  # v1.750 (row DEMO1)
    rows = load_records(folder / "workflow-runs.jsonl")
    assert len(rows) == 180
    rows = [dict(row, item=f"q{i % 60:02d}") for i, row in enumerate(rows)]
    (folder / "runs-items.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert main(["calibrate", "--results", str(folder / "runs-items.jsonl"), "--stats",
                 str(folder / "ws.json"), "--workflows", str(folder / "workflows.json")]) == 0
    return folder


def base(folder, current=BOTH_MID, challenger=NANO_MID, margin="0.10"):
    return ["promote", "--workflow", "demo_review", "--workflows", str(folder / "workflows.json"),
            "--results", str(folder / "runs-items.jsonl"), "--tasks", str(folder / "workflow-tasks.json"),
            "--stats", str(folder / "ws.json"), "--current", current, "--challenger", challenger,
            "--margin", margin]


def run(capsys, argv):
    code = main(argv)
    out, err = capsys.readouterr()
    return code, out, err


# ---- the parser ------------------------------------------------------------------------------------------------

def test_promote_has_the_workflow_options_and_one_of_task_or_workflow():
    sub = next(a for a in _build_parser()._actions if a.dest == "command").choices["promote"]
    flags = {flag for action in sub._actions for flag in action.option_strings}
    assert {"--workflow", "--workflows", "--results", "--current", "--task", "--challenger",
            "--outcomes"} <= flags
    [group] = [g for g in sub._mutually_exclusive_groups if g.required]
    assert sorted(a.option_strings[0] for a in group._group_actions) == ["--task", "--workflow"]
    defaults = {a.dest: a.default for a in sub._actions}
    assert defaults["flavor"] is None and defaults["registry"] is None and defaults["priors"] is None


# ---- the done-criteria: the demo by hand -----------------------------------------------------------------------

def test_the_demo_challenger_promotes_at_a_margin_of_0_10_every_line_by_hand(demo, capsys):
    code, out, err = run(capsys, base(demo))
    assert (code, err) == (0, "")
    assert out == (
        "workflow:             demo_review\n"
        f"current:              demo_extract={MID}, demo_verify={MID}\n"
        f"challenger:           demo_extract={NANO}, demo_verify={MID}\n"
        "current_mean_cost:    0.008000\n"
        "challenger_mean_cost: 0.004200\n"
        "decision:             promote\n"
        "basis:                non_inferior\n"
        "pairs:                60\n"
        "unpaired:             0\n"
        "current_only:         2\n"
        "challenger_only:      0\n"
        "current_rate:         0.983333\n"   # 59 / 60
        "challenger_rate:      0.950000\n"   # 57 / 60
        "difference:           -0.033333\n"  # (0 - 2) / 60
        "p_value:              0.500000\n"   # 2 * comb(2, 0) / 2 ** 2
        "lower_bound:          -0.094971\n"  # BOUND, the adjusted Wald bound
        "margin:               0.1\n"
        "cheaper:              true\n"       # 0.0042 < 0.0080
        "alpha:                0.05\n"
        "min_pairs:            30\n")        # the demo workflow's min_samples


def test_the_demo_challenger_holds_at_a_margin_of_0_05(demo, capsys):
    code, out, err = run(capsys, base(demo, margin="0.05"))
    assert (code, err) == (0, "")
    assert "decision:             hold\n" in out and "basis:                n/a\n" in out
    assert "lower_bound:          -0.094971\n" in out and "margin:               0.05\n" in out


def test_json_holds_the_keys_in_order_and_the_values_unrounded(demo, capsys):
    code, out, err = run(capsys, base(demo) + ["--json"])
    assert (code, err) == (0, "")
    data = json.loads(out)
    assert out == json.dumps(data, indent=2) + "\n"
    assert list(data) == ["workflow", "current", "challenger", "current_mean_cost", "challenger_mean_cost",
                          "decision", "basis", "pairs", "unpaired", "current_only", "challenger_only",
                          "current_rate", "challenger_rate", "difference", "p_value", "lower_bound",
                          "margin", "cheaper", "alpha", "min_pairs"]
    assert data["workflow"] == "demo_review"
    assert data["current"] == [{"step": "demo_extract", "route": MID}, {"step": "demo_verify", "route": MID}]
    assert data["challenger"] == [{"step": "demo_extract", "route": NANO}, {"step": "demo_verify", "route": MID}]
    assert data["current_mean_cost"] == pytest.approx(0.008, rel=1e-12)
    assert data["challenger_mean_cost"] == pytest.approx(0.0042, rel=1e-12)
    assert (data["decision"], data["basis"], data["pairs"], data["unpaired"]) == ("promote", "non_inferior", 60, 0)
    assert (data["current_only"], data["challenger_only"], data["p_value"]) == (2, 0, 0.5)
    assert (data["current_rate"], data["challenger_rate"], data["difference"]) == (59 / 60, 57 / 60, -2 / 60)
    assert data["lower_bound"] == pytest.approx(BOUND, rel=1e-12)
    assert data["lower_bound"] == pytest.approx(-0.0949707603104826, rel=1e-12)
    assert (data["margin"], data["cheaper"], data["alpha"], data["min_pairs"]) == (0.1, True, 0.05, 30)


def test_a_dearer_challenger_is_not_cheaper_so_a_tie_holds(demo, capsys):
    """atlas-mid at both steps as the challenger of birch-nano then atlas-mid: 0.0080 is not below 0.0042."""
    code, out, err = run(capsys, base(demo, current=NANO_MID, challenger=BOTH_MID, margin="0.5") + ["--json"])
    data = json.loads(out)
    assert (code, data["cheaper"], data["current_only"], data["challenger_only"]) == (0, False, 0, 2)
    assert (data["decision"], data["basis"]) == ("hold", None)  # c = 2 > b = 0, but p = 0.5 > 0.05


# ---- exit 3: the challenger's admission ------------------------------------------------------------------------

def test_a_below_bar_challenger_exits_3_naming_its_reason(demo, capsys):
    code, out, err = run(capsys, base(demo, challenger=BOTH_NANO))
    assert (code, out) == (3, "")
    assert err == (f"error: challenger demo_extract={NANO}, demo_verify={NANO} is not admitted on workflow "
                   "demo_review: below_bar\n")


def test_a_challenger_with_no_run_in_the_stats_is_insufficient_samples(demo, tmp_path, capsys):
    argv = base(demo)
    argv[argv.index("--stats") + 1] = str(tmp_path / "missing.json")
    code, out, err = run(capsys, argv)
    assert (code, out) == (3, "")
    assert err == (f"error: challenger demo_extract={NANO}, demo_verify={MID} is not admitted on workflow "
                   "demo_review: insufficient_samples\n")


# ---- exit 2: the two forms, then the combinations, then the files, in order ------------------------------------

@pytest.mark.parametrize("extra, line", [
    (["--workflows", "w.json"], "error: --task pairs a task's routes, so it takes no --workflows\n"),
    (["--results", "r.jsonl", "--current", "a=b"], "error: --task pairs a task's routes, so it takes no --results\n"),
    (["--current", "a=b"], "error: --task pairs a task's routes, so it takes no --current\n"),
    ([], "error: --task needs --outcomes FILE\n"),
])
def test_the_task_form_refuses_the_workflow_options_before_any_file(tmp_path, capsys, extra, line):
    argv = ["promote", "--task", "t", "--challenger", "x", "--margin", "2", "--tasks",
            str(tmp_path / "missing.json")] + extra
    assert run(capsys, argv) == (2, "", line)


@pytest.mark.parametrize("extra, line", [
    (["--outcomes", "o.jsonl", "--slice", "s"], "error: --workflow pairs whole runs, so it takes no --outcomes\n"),
    (["--slice", "s"], "error: --workflow pairs whole runs, so it takes no --slice\n"),
    (["--flavor", "cost_blind"], "error: --workflow pairs whole runs, so it takes no --flavor\n"),
    (["--dataset-sha256", "0" * 64], "error: --workflow pairs whole runs, so it takes no --dataset-sha256\n"),
    (["--priors", "p.json"], "error: --workflow pairs whole runs, so it takes no --priors\n"),
])
def test_the_workflow_form_refuses_the_task_options_before_any_file(tmp_path, capsys, extra, line):
    argv = ["promote", "--workflow", "w", "--workflows", str(tmp_path / "missing.json"), "--results",
            str(tmp_path / "missing.jsonl"), "--current", "a=b", "--challenger", "a=c", "--margin", "2"] + extra
    assert run(capsys, argv) == (2, "", line)


@pytest.mark.parametrize("drop", ["--workflows", "--results", "--current"])
def test_the_workflow_form_needs_its_three_options(tmp_path, capsys, drop):
    argv = ["promote", "--workflow", "w", "--workflows", "w.json", "--results", "r.jsonl", "--current", "a=b",
            "--challenger", "a=c", "--margin", "0.1"]
    at = argv.index(drop)
    del argv[at:at + 2]
    assert run(capsys, argv) == (2, "", "error: --workflow needs --workflows FILE, --results RESULTS and "
                                        "--current STEP=ROUTE,...\n")


@pytest.mark.parametrize("argv_extra", [[], ["--task", "t", "--workflow", "w"]])
def test_neither_or_both_of_task_and_workflow_is_a_usage_error(capsys, argv_extra):
    code, out, err = run(capsys, ["promote", "--challenger", "x", "--margin", "0.1"] + argv_extra)
    assert (code, out) == (2, "")
    assert err.startswith("usage: model-routing promote ")
    wanted = ("one of the arguments --task --workflow is required" if not argv_extra
              else "argument --workflow: not allowed with argument --task")
    assert err.rstrip("\n").splitlines()[-1].endswith(wanted)


def test_a_bad_margin_comes_after_the_form_and_before_the_combinations(tmp_path, capsys):
    argv = ["promote", "--workflow", "w", "--workflows", str(tmp_path / "w.json"), "--results",
            str(tmp_path / "r.jsonl"), "--current", "bad", "--challenger", "bad", "--margin", "2"]
    code, out, err = run(capsys, argv)
    assert (code, out) == (2, "") and err.startswith("error: margin must be a number in [0, 1), got 2.0")
    code, out, err = run(capsys, argv[:-1] + ["0.1", "--alpha", "0"])
    assert (code, out) == (2, "") and err.startswith("error: alpha must be a number strictly between 0 and 1")


@pytest.mark.parametrize("text", ["", "a", "=b", "a=", "a=b,", "a=b,,c=d", ",a=b", "a=b,c"])
@pytest.mark.parametrize("option", ["--current", "--challenger"])
def test_bad_combination_text_exits_2_before_any_file(tmp_path, capsys, option, text):
    argv = ["promote", "--workflow", "w", "--workflows", str(tmp_path / "w.json"), "--results",
            str(tmp_path / "r.jsonl"), "--current", "a=b", "--challenger", "a=c", "--margin", "0.1"]
    argv[argv.index(option) + 1] = text
    assert run(capsys, argv) == (2, "", f"error: {option} must be STEP=ROUTE pairs joined by commas, "
                                        f"got {text!r}\n")


def test_a_route_may_hold_an_equals_sign(demo, capsys):
    code, out, err = run(capsys, base(demo, challenger=f"demo_extract={NANO}=x,demo_verify={MID}"))
    assert (code, out) == (3, "")
    assert err == (f"error: challenger demo_extract={NANO}=x, demo_verify={MID} is not admitted on workflow "
                   "demo_review: insufficient_samples\n")


def test_each_file_is_checked_in_order(demo, tmp_path, capsys):
    argv = base(demo)
    tasks_at, flows_at = argv.index("--tasks") + 1, argv.index("--workflows") + 1
    stats_at, results_at = argv.index("--stats") + 1, argv.index("--results") + 1
    bad = list(argv)
    bad[tasks_at] = str(tmp_path / "no-tasks.json")
    bad[flows_at] = str(tmp_path / "no-flows.json")
    code, out, err = run(capsys, bad)
    assert (code, out) == (2, "") and "no-tasks.json" in err and err.count("\n") == 1
    bad = list(argv)
    bad[flows_at] = str(tmp_path / "no-flows.json")
    code, out, err = run(capsys, bad)
    assert (code, out) == (2, "") and "no-flows.json" in err and err.count("\n") == 1
    bad = list(argv)
    bad[bad.index("demo_review")] = "nope"
    (tmp_path / "stats.json").write_text("{", encoding="utf-8")
    bad[stats_at] = str(tmp_path / "stats.json")
    assert run(capsys, bad) == (2, "", f"error: unknown workflow: 'nope' (not in {argv[flows_at]})\n")
    bad = base(demo, challenger=f"demo_verify={MID},demo_extract={NANO}")
    bad[stats_at] = str(tmp_path / "stats.json")
    code, out, err = run(capsys, bad)
    assert (code, out) == (2, "") and err.startswith("error: challenger must name each step of workflow "
                                                     "'demo_review' once, in its order")
    bad = base(demo, challenger=BOTH_MID)
    bad[stats_at] = str(tmp_path / "stats.json")
    code, out, err = run(capsys, bad)
    assert (code, out) == (2, "") and err.startswith("error: current and challenger must differ")
    bad = list(argv)
    bad[stats_at] = str(tmp_path / "stats.json")
    bad[results_at] = str(tmp_path / "no-results.jsonl")
    code, out, err = run(capsys, bad)
    assert (code, out) == (2, "") and "no-results.jsonl" not in err and err.count("\n") == 1  # the stats first
    bad = list(argv)
    bad[results_at] = str(tmp_path / "no-results.jsonl")
    code, out, err = run(capsys, bad)
    assert (code, out) == (2, "") and "no-results.jsonl" in err and err.count("\n") == 1


def test_a_run_of_either_combination_with_no_item_exits_2_after_the_admission(demo, tmp_path, capsys):
    rows = load_records(demo / "runs-items.jsonl")
    rows[60] = {k: v for k, v in rows[60].items() if k != "item"}  # run 0 of birch-nano then atlas-mid
    assert [r["route"] for r in rows[60]["routes"]] == [NANO, MID]
    (tmp_path / "r.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    argv = base(demo)
    argv[argv.index("--results") + 1] = str(tmp_path / "r.jsonl")
    code, out, err = run(capsys, argv)
    assert (code, out) == (2, "")
    assert err.startswith("error: row 61 is a run of the challenger combination with no 'item', so it cannot "
                          "be paired: ")
    code, out, err = run(capsys, argv[:argv.index("--challenger") + 1] + [BOTH_NANO] + argv[argv.index("--challenger") + 2:])
    assert (code, out) == (3, "") and err.endswith(": below_bar\n")  # the admission comes before the pairing


def test_promote_writes_no_file(demo, capsys):
    before = {p.name: p.read_bytes() for p in demo.iterdir()}
    assert run(capsys, base(demo))[0] == 0
    assert run(capsys, base(demo, challenger=BOTH_NANO))[0] == 3
    assert {p.name: p.read_bytes() for p in demo.iterdir()} == before


# ---- the docs ---------------------------------------------------------------------------------------------------

def test_the_spec_changelog_and_note_state_v1_745():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    status = design.splitlines()[2]
    # from v1.746 (row CHAIN4d) the clause came second, after v1.746's; from v1.747 (row CHAIN6a) third; from v1.750
    # (row DEMO1) it has left the line, so it is in CHANGELOG.md alone
    assert "; v1.745, " not in status and "(row CHAIN4b)" not in status
    # until v1.750: v1.749 (row CHAIN6c) to v1.745; v1.750 (row DEMO1) to v1.746 until v1.751; from v1.751 (row DOC59a) v1.751 to v1.747; from v1.752 (row DOC59b) v1.752 to v1.748, from v1.753 (row DOC60) v1.753 to v1.749, from v1.754 (row DOC61) v1.754 to v1.750, from v1.755 (row CHAIN7) v1.755 to v1.751 and from v1.756 (row GATE2) v1.756 to v1.752
    assert re.findall(r"(?:\(|; )(v1\.\d+), ", status) == ["v1.802", "v1.801", "v1.800", "v1.799", "v1.798"]
    # until v1.747: from v1.746 (row CHAIN4d) v1.741's clause had left the line, which v1.742's (row CHAIN5) ended
    assert status.endswith("(row BUDGET2c3b); earlier versions are in CHANGELOG.md)")  # v1.746's from v1.750 (row DEMO1), v1.747's from v1.751, v1.748's from v1.752 (row DOC59b), v1.749's from v1.753 (row DOC60), v1.750's from v1.754 (row DOC61), v1.751's from v1.755 (row CHAIN7), v1.752's from v1.756 (row GATE2), v1.753's from v1.757 (row DOC62), v1.754's from v1.758 (row DEMO2), v1.755's from v1.759 (row CHAIN8), v1.756's from v1.760 (row CHAIN9), v1.757's from v1.761 (row T64), v1.758's from v1.762 (row DEL3a), v1.759's from v1.763 (row DEL4), v1.760's from v1.764 (row T65), v1.761's from v1.765 (row BATCH1a), v1.762's from v1.766 (row DOC63), v1.763's from v1.767 (row BATCH1b), v1.764's from v1.768 (row BATCH1d), v1.765's from v1.769 (row BATCH1e), v1.766's from v1.770 (row BATCH1c), v1.767's from v1.771 (row BATCH1g)
    ten = design[design.index("\n## 10. CLI"):design.index("\n## 11. Demo")]
    start = ten.index("\n- v1.745 `promote --workflow W --workflows FILE --results RESULTS --current STEP=ROUTE,... "
                      "--challenger STEP=ROUTE,... --margin M [--alpha A] [--tasks PATH] [--stats PATH] [--json]` "
                      "(row CHAIN4b, the command part of row CHAIN4, ")
    mine = ten[start:ten.index("\n- v1.749 `promote --workflow W ")]  # from v1.749 (row CHAIN6c) its block follows
    assert ten.index("\n- v1.603 `promote --task T ") < start
    for kept in ("`error: --task pairs a task's routes, so it takes no FLAG`", "`error: --task needs --outcomes FILE`",
                 "`error: --workflow pairs whole runs, so it takes no FLAG`",
                 "`error: --workflow needs --workflows FILE, --results RESULTS and --current STEP=ROUTE,...`",
                 "`error: --current must be STEP=ROUTE pairs joined by commas, got 'TEXT'`",
                 "`error: challenger CHALLENGER is not admitted on workflow W: REASON`",
                 "so `insufficient_samples`", "The current combination's admission is not checked",
                 "`min_pairs` is W's `min_samples`", "`current_mean_cost` and `challenger_mean_cost` (6 decimals)",
                 "  - Tests (tests/test_promote_workflow_cli.py): ",
                 "(row CHAIN4d, which v1.746 adds in 5.2)",   # from v1.746 (row CHAIN4d)
                 "  - Readers: cli.py reads `workflow_candidates` in this command alone, "):
        assert mine.count(kept) == 1, kept
    for line in [status] + mine.splitlines():
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. Routing")]
    assert four.count("`model-routing promote --workflow` (row CHAIN4b, which v1.745 adds in 10) and README's "
                      "paragraph in `## Route each step of a workflow` (row CHAIN4d, which v1.746 adds in 5.2)") == 1
    assert four.count("from v1.745 it names the command too (10 v1.745) and keeps a step that checks an earlier "
                      "step kept off that step's model as the change (row CHAIN6), until v1.748 names the checks (7 v1.748).") == 1  # review iter-615 should-fix 1
    seven = design[design.index("\n## 7. "):design.index("\n## 8. ")]
    assert seven.count("until v1.745 names the command (10 v1.745).") == 1
    assert seven.count("(row CHAIN4b, whose command v1.745 adds in 10; the README sentence and paragraph are row "
                       "CHAIN4d, which v1.746 adds in 5.2).") == 1   # from v1.746 (row CHAIN4d)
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
    assert changelog[-58].startswith("- v1.745 (2026-11-30): spec, code and tests (10, row CHAIN4b). `promote "
                                    "--workflow W --workflows FILE --results RESULTS --current PAIRS --challenger PAIRS --margin M`, each "
                                    "PAIRS `STEP=ROUTE` pairs joined by commas, prints ")  # no `...`: test_changelog_file.py counts each `. ` as a sentence end
    assert changelog[-58].isascii() and len(changelog[-58].encode("utf-8")) <= 600
    assert changelog[-59].startswith("- v1.744 (2026-11-30): ")
    note = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    assert note.count("so a challenger combination is checked against the pick on paired whole runs, and from "
                      "v1.745 `model-routing promote --workflow` runs that check from the command line. "
                      "From v1.747 a workflow names the earlier step each step checks, ") == 1  # v1.748 (row CHAIN6b)
    assert "The change: `model-routing promote --workflow`" not in note
