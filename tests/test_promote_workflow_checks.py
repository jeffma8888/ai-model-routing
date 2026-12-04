"""`model-routing promote --workflow` applies a workflow's `checks` to the challenger (DESIGN 10 v1.749, row
CHAIN6c, review iter-617 should-fix 1).

From v1.747 (4.8) `select-workflow` refuses a combination whose checking step's route shares a model or family
with the route of the step it checks, and from v1.749 `promote --workflow` refuses such a challenger before its
admission, exiting 3 with the reason `select-workflow` shows, so it no longer advises promoting a combination
`select-workflow` refuses. The demo's run lines, items and stats file are built as
tests/test_promote_workflow_cli.py builds them, and a workflows file names `demo_verify` as checking
`demo_extract`. Committed ahead of the code (v1.749 red commit). From v1.750 (row DEMO1) the demo's own workflow
names that check; the fixture writes v1.725's workflows file, with none, over it first, so `workflows.json` is still
the workflow without checks (tests/test_demo_workflow.py `without_checks`).
"""

import json
from pathlib import Path

import pytest

from test_demo_workflow import without_checks

from model_routing import DATA_DIR, Registry, load_records, run_demo
from model_routing.cli import main

ROOT = Path(__file__).resolve().parent.parent
MID, NANO, MAX = "demo/atlas-mid", "demo/birch-nano", "demo/atlas-max"
BOTH_MID = f"demo_extract={MID},demo_verify={MID}"
NANO_MID = f"demo_extract={NANO},demo_verify={MID}"
BOTH_NANO = f"demo_extract={NANO},demo_verify={NANO}"
MAX_MID = f"demo_extract={MAX},demo_verify={MID}"  # one family, atlas; no run in the stats


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    """The demo's folder, its 180 run lines with run i of a block as item q<i>, their stats file, a workflows
    file whose `demo_verify` checks `demo_extract`, and a tasks file whose `demo_verify` is not independent."""
    folder = tmp_path_factory.mktemp("demo")
    run_demo(folder)
    without_checks(folder)  # v1.750 (row DEMO1)
    rows = load_records(folder / "workflow-runs.jsonl")
    assert len(rows) == 180
    rows = [dict(row, item=f"q{i % 60:02d}") for i, row in enumerate(rows)]
    (folder / "runs-items.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert main(["calibrate", "--results", str(folder / "runs-items.jsonl"), "--stats",
                 str(folder / "ws.json"), "--workflows", str(folder / "workflows.json")]) == 0
    flows = json.loads((folder / "workflows.json").read_text(encoding="utf-8"))
    [flow] = flows["workflows"]
    assert "checks" not in flow
    flow["checks"] = {"demo_verify": "demo_extract"}
    (folder / "checked.json").write_text(json.dumps(flows), encoding="utf-8")
    tasks = json.loads((folder / "workflow-tasks.json").read_text(encoding="utf-8"))
    assert [t["name"] for t in tasks["tasks"]] == ["demo_extract", "demo_verify"]
    assert all("independent_of_generator" not in t for t in tasks["tasks"])  # so true, the Task default
    tasks["tasks"][1]["independent_of_generator"] = False
    (folder / "lenient-tasks.json").write_text(json.dumps(tasks), encoding="utf-8")
    return folder


def base(folder, challenger=NANO_MID, workflows="checked.json", registry="models.json",
         tasks="workflow-tasks.json"):
    argv = ["promote", "--workflow", "demo_review", "--workflows", str(folder / workflows),
            "--results", str(folder / "runs-items.jsonl"), "--tasks", str(folder / tasks),
            "--stats", str(folder / "ws.json"), "--current", BOTH_MID, "--challenger", challenger,
            "--margin", "0.10"]
    return argv if registry is None else argv + ["--registry", str(folder / registry)]


def run(capsys, argv):
    code = main(argv)
    out, err = capsys.readouterr()
    return code, out, err


def refused(challenger, reason):
    shown = challenger.replace(",", ", ")
    return 3, "", f"error: challenger {shown} is not admitted on workflow demo_review: {reason}\n"


# ---- the done-criteria ----------------------------------------------------------------------------------------

def test_a_challenger_with_the_checked_step_s_model_is_refused_with_generator(demo, capsys):
    assert run(capsys, base(demo, BOTH_NANO)) == refused(BOTH_NANO, "generator")
    # v1.745's reason, read without the checks: the rule comes before below_bar (4.8 v1.747)
    assert run(capsys, base(demo, BOTH_NANO, workflows="workflows.json")) == refused(BOTH_NANO, "below_bar")


def test_a_challenger_of_the_checked_step_s_family_is_refused_with_generator_family(demo, capsys):
    assert run(capsys, base(demo, MAX_MID)) == refused(MAX_MID, "generator_family")
    # it has no run in the stats, so v1.745 named insufficient_samples: the rule comes first, whatever its runs
    assert run(capsys, base(demo, MAX_MID, workflows="workflows.json")) == \
        refused(MAX_MID, "insufficient_samples")


@pytest.mark.parametrize("extra", [[], ["--json"]])
def test_an_admitted_challenger_is_paired_as_at_v1_745(demo, capsys, extra):
    """birch-nano then atlas-mid: two families, so admitted and paired against atlas-mid at both steps, a current
    the rule refuses, with the bytes of a run on the workflows file without checks; from v1.760 (row CHAIN9) plus the
    `current_refused` line or key that names the rule's reason, every other byte kept."""
    code, out, err = run(capsys, base(demo) + extra)
    assert (code, err) == (0, "")
    code, plain, err = run(capsys, base(demo, workflows="workflows.json", registry=None) + extra)
    assert (code, err) == (0, "") and "current_refused" not in plain
    if extra:
        shown = json.loads(out)
        assert shown.pop("current_refused") == "generator" and shown == json.loads(plain)
    else:
        line = "current_refused:      generator\n"
        assert out.count(line) == 1 and out.replace(line, "", 1) == plain
        assert out.splitlines()[2] == line[:-1] and out.splitlines()[1].startswith("current:              ")
    if not extra:
        assert "decision:             promote\n" in out and "pairs:                60\n" in out


def test_without_registry_the_packaged_one_lacks_the_demo_models_so_generator_unknown(demo, capsys):
    packaged = Registry.load(str(DATA_DIR / "models.json"))
    assert NANO not in packaged and MID not in packaged
    assert run(capsys, base(demo, registry=None)) == refused(NANO_MID, "generator_unknown")


def test_the_admission_comes_after_the_rule_and_the_pairing_after_both(demo, tmp_path, capsys):
    rows = load_records(demo / "runs-items.jsonl")
    rows = [{k: v for k, v in row.items() if k != "item"} for row in rows]  # no run can be paired
    (tmp_path / "r.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    argv = base(demo, BOTH_NANO)
    argv[argv.index("--results") + 1] = str(tmp_path / "r.jsonl")
    assert run(capsys, argv) == refused(BOTH_NANO, "generator")
    argv[argv.index("--challenger") + 1] = NANO_MID
    code, out, err = run(capsys, argv)
    assert (code, out) == (2, "") and err.startswith("error: row ") and "so it cannot be paired" in err


# ---- what the rule skips ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("challenger, reason", [(BOTH_NANO, "below_bar"), (MAX_MID, "insufficient_samples")])
def test_a_checking_task_not_independent_of_its_generator_is_as_at_v1_745(demo, capsys, challenger, reason):
    argv = base(demo, challenger, tasks="lenient-tasks.json")
    assert run(capsys, argv) == refused(challenger, reason)
    code, out, err = run(capsys, base(demo, tasks="lenient-tasks.json"))
    assert (code, err) == (0, "") and out == run(capsys, base(demo, workflows="workflows.json", registry=None))[1]


@pytest.mark.parametrize("registry", [None, "models.json"])
def test_a_workflow_without_checks_is_as_at_v1_745_with_or_without_registry(demo, capsys, registry):
    plain = base(demo, workflows="workflows.json", registry=registry)
    assert run(capsys, plain[:plain.index("--challenger") + 1] + [BOTH_NANO]
               + plain[plain.index("--challenger") + 2:]) == refused(BOTH_NANO, "below_bar")
    code, out, err = run(capsys, plain + ["--json"])
    assert (code, err) == (0, "")
    data = json.loads(out)
    assert (data["decision"], data["pairs"], data["current_only"], data["challenger_only"]) == ("promote", 60, 2, 0)


# ---- the registry option ---------------------------------------------------------------------------------------

def test_registry_is_no_longer_refused_with_the_workflow_form(tmp_path, capsys):
    argv = ["promote", "--workflow", "w", "--workflows", str(tmp_path / "missing.json"), "--results",
            str(tmp_path / "missing.jsonl"), "--current", "a=b", "--challenger", "a=c", "--margin", "0.1",
            "--registry", "m.json"]
    code, out, err = run(capsys, argv)
    assert (code, out) == (2, "") and "takes no" not in err and "missing.json" in err and err.count("\n") == 1


def test_a_bad_registry_file_exits_2_after_results(demo, tmp_path, capsys):
    argv = base(demo, registry=None) + ["--registry", str(tmp_path / "no-models.json")]
    code, out, err = run(capsys, argv)
    assert (code, out) == (2, "") and "no-models.json" in err and err.count("\n") == 1
    argv[argv.index("--results") + 1] = str(tmp_path / "no-results.jsonl")
    code, out, err = run(capsys, argv)
    assert (code, out) == (2, "") and "no-results.jsonl" in err and "no-models.json" not in err
    plain = base(demo, workflows="workflows.json", registry=None) + ["--registry", str(tmp_path / "no-models.json")]
    code, out, err = run(capsys, plain)  # read on every --workflow run, checks or not
    assert (code, out) == (2, "") and "no-models.json" in err and err.count("\n") == 1


def test_promote_with_checks_writes_no_file(demo, capsys):
    before = {p.name: p.read_bytes() for p in demo.iterdir()}
    assert run(capsys, base(demo))[0] == 0
    assert run(capsys, base(demo, BOTH_NANO))[0] == 3
    assert {p.name: p.read_bytes() for p in demo.iterdir()} == before


# ---- the docs ---------------------------------------------------------------------------------------------------

def test_the_spec_and_changelog_state_v1_749():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    status = design.splitlines()[2]
    # until v1.750 it led; from v1.750 (row DEMO1) it comes second
    # from v1.754 (row DOC61) its clause has left the line, so it is in CHANGELOG.md alone and v1.750's ends it
    # (v1.751's from v1.755, row CHAIN7, and v1.752's from v1.756, row GATE2)
    assert status.startswith("Status: v1.801, 2026-12-04 (v1.801, ")
    assert "; v1.749, spec, code and tests: `promote --workflow` takes " not in status and "(row CHAIN6c)" not in status
    # from v1.753 (row DOC60) v1.748's clause has left the line, so v1.749's ended it until v1.754 (row DOC61)
    assert "; v1.748, " not in status and "(row CHAIN6b)" not in status
    assert status.endswith("(row BUDGET2c3a); earlier versions are in CHANGELOG.md)")  # v1.751's from v1.755 (row CHAIN7), v1.752's from v1.756 (row GATE2), v1.753's from v1.757 (row DOC62), v1.754's from v1.758 (row DEMO2), v1.755's from v1.759 (row CHAIN8), v1.756's from v1.760 (row CHAIN9), v1.757's from v1.761 (row T64), v1.758's from v1.762 (row DEL3a), v1.759's from v1.763 (row DEL4), v1.760's from v1.764 (row T65), v1.761's from v1.765 (row BATCH1a), v1.762's from v1.766 (row DOC63), v1.763's from v1.767 (row BATCH1b), v1.764's from v1.768 (row BATCH1d), v1.765's from v1.769 (row BATCH1e), v1.766's from v1.770 (row BATCH1c), v1.767's from v1.771 (row BATCH1g)
    ten = design[design.index("\n## 10. CLI"):design.index("\n## 11. Demo")]
    start = ten.index("\n- v1.749 `promote --workflow W --workflows FILE --results RESULTS --current STEP=ROUTE,... "
                      "--challenger STEP=ROUTE,... --margin M [--alpha A] [--registry PATH] [--tasks PATH] "
                      "[--stats PATH] [--json]` (row CHAIN6c, review iter-617 should-fix 1; ")
    assert ten.index("\n- v1.745 `promote --workflow W ") < start
    mine = ten[start:ten.index("\n- v1.755 `promote --workflow W ")]  # from v1.755 (row CHAIN7) its block follows
    for kept in ("`--outcomes`, `--slice`, `--flavor`, `--dataset-sha256` and `--priors`",
                 "is read with `Registry.load` on every `--workflow` run",
                 "v1.745's up to and including RESULTS, then the registry", "`Router._check_rule` (4.8 v1.747, ",
                 "`error: challenger CHALLENGER is not admitted on workflow W: REASON`", "whatever the challenger's runs",
                 "The current combination is not checked", "README was unchanged at this version",
                 # v1.754 (row DOC61): the Unchanged clause points to 5.2 v1.754, which names the command in v1.748's paragraph
                 "from v1.754 v1.748's paragraph names the command, with its `--registry`, among what the checks "
                 "refuse (row DOC61, 5.2 v1.754)",
                 "  - Tests (tests/test_promote_workflow_checks.py): "):
        assert mine.count(kept) == 1, kept
    v745 = ten[ten.index("\n- v1.745 `promote --workflow W "):start]
    for restated in ("`--registry` (until v1.749, which reads it) or `--priors`",
                     "Then the challenger's admission (from v1.749 after the registry and 4.8 v1.747's rule, v1.749), ",
                     "no registry is read (until v1.749, which reads one for 4.8 v1.747's rule alone)"):
        assert v745.count(restated) == 1, restated
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. Routing")]
    assert four.count("Until v1.749 `promote --workflow` (10 v1.745) read the same workflows file but admitted a "
                      "challenger on `workflow_candidates` alone and did not read `checks`") == 1
    assert four.count("from v1.749 it applies this rule to the challenger first (10 v1.749)") == 1
    assert "does not read `checks`, so it may advise" not in four
    for line in [status] + mine.splitlines():
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000
        assert "\u2014" not in line and "\u2013" not in line
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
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
    assert changelog[-53].startswith("- v1.749 (2026-11-30): spec, code and tests (4.8, 10, row CHAIN6c, review "
                                    "iter-617 should-fix 1). `promote --workflow` applies 4.8 v1.747's rule to the "
                                    "challenger before its admission, ")
    assert changelog[-53].isascii() and len(changelog[-53].encode("utf-8")) <= 600
    assert changelog[-54].startswith("- v1.748 (2026-11-30): ")
