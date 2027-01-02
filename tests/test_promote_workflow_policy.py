"""`model-routing promote --workflow` takes `--policy FILE` and `--exclude MODEL` (DESIGN 10 v1.755, row CHAIN7).

From v1.740 `select-workflow` screens each step route by `--policy` and `--exclude` (4.8 v1.739), and from v1.755
`promote --workflow` passes them to that screen of the challenger, before v1.749's rule on the workflow's `checks`
and v1.745's admission, exiting 3 with the reason `select-workflow` shows, so it no longer advises promoting a
combination `select-workflow` refuses under the same rules. The task form refused both options until row GATE2
(v1.756, tests/test_promote_task_policy.py), which reads them as `select` does.
The demo's run lines, items, stats file and a workflows file whose `demo_verify` checks `demo_extract` are built as
tests/test_promote_workflow_checks.py builds them. Committed ahead of the code (v1.755 red commit).
"""

import json
from pathlib import Path

import pytest

from test_demo_workflow import without_checks

from model_routing import DATA_DIR, Registry, load_records, run_demo
from model_routing.cli import _build_parser, main

ROOT = Path(__file__).resolve().parent.parent
MID, NANO, MAX, CEDAR = "demo/atlas-mid", "demo/birch-nano", "demo/atlas-max", "demo/cedar-writer"
BOTH_MID = f"demo_extract={MID},demo_verify={MID}"
NANO_MID = f"demo_extract={NANO},demo_verify={MID}"
BOTH_NANO = f"demo_extract={NANO},demo_verify={NANO}"
MAX_MID = f"demo_extract={MAX},demo_verify={MID}"  # one family, atlas; no run in the stats
POLICIES = {"birch-out": {"allowed_families": ["atlas"]}, "mid-only": {"allowed_routes": [MID]},
            "region": {"region": "eu-west"}, "zdr": {"require_zdr": True}, "empty": {},
            "both-families": {"allowed_families": ["atlas", "birch"]}, "not-atlas": {"allowed_families": ["birch", "cedar"]}}


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    """The demo's folder, its 180 run lines with run i of a block as item q<i>, their stats file, a workflows
    file whose `demo_verify` checks `demo_extract`, and one policy file per POLICIES key."""
    folder = tmp_path_factory.mktemp("demo")
    run_demo(folder)
    without_checks(folder)  # v1.750 (row DEMO1): workflows.json is the workflow without checks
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
    for name, policy in POLICIES.items():
        (folder / f"policy-{name}.json").write_text(json.dumps(policy), encoding="utf-8")
    (folder / "policy-bad.json").write_text("[]", encoding="utf-8")
    return folder


def base(folder, challenger=NANO_MID, current=BOTH_MID, workflows="checked.json", registry="models.json"):
    argv = ["promote", "--workflow", "demo_review", "--workflows", str(folder / workflows),
            "--results", str(folder / "runs-items.jsonl"), "--tasks", str(folder / "workflow-tasks.json"),
            "--stats", str(folder / "ws.json"), "--current", current, "--challenger", challenger,
            "--margin", "0.10"]
    return argv if registry is None else argv + ["--registry", str(folder / registry)]


def policy(folder, name):
    return ["--policy", str(folder / f"policy-{name}.json")]


def run(capsys, argv):
    code = main(argv)
    out, err = capsys.readouterr()
    return code, out, err


def refused(challenger, reason):
    shown = challenger.replace(",", ", ")
    return 3, "", f"error: challenger {shown} is not admitted on workflow demo_review: {reason}\n"


# ---- the done-criteria ----------------------------------------------------------------------------------------

def test_an_excluded_step_route_refuses_the_challenger_admitted_without_it(demo, capsys):
    code, out, err = run(capsys, base(demo))
    assert (code, err) == (0, "") and "decision:             promote\n" in out  # v1.749: admitted and paired
    assert run(capsys, base(demo) + ["--exclude", NANO]) == refused(NANO_MID, "excluded_model")
    assert run(capsys, base(demo) + ["--exclude", CEDAR, "--exclude", MID]) == refused(NANO_MID, "excluded_model")


@pytest.mark.parametrize("name, reason", [("birch-out", "policy_excluded"), ("mid-only", "policy_excluded"),
                                          ("region", "region_unavailable"), ("zdr", "zdr_required")])
def test_a_policy_file_refuses_the_challenger_with_its_reason(demo, capsys, name, reason):
    """The demo's registry states no regions or retention, so a region or retention rule bars every model."""
    assert run(capsys, base(demo) + policy(demo, name)) == refused(NANO_MID, reason)


def test_the_first_barred_step_gives_the_reason_and_on_one_step_the_exclusion_comes_first(demo, capsys):
    """Review iter-626 should-fix 2: birch-nano then atlas-mid, each step barred by a different rule."""
    assert run(capsys, base(demo) + ["--exclude", MID]) == refused(NANO_MID, "excluded_model")  # the second step
    assert run(capsys, base(demo) + policy(demo, "birch-out")) == refused(NANO_MID, "policy_excluded")  # the first
    assert run(capsys, base(demo) + ["--exclude", MID] + policy(demo, "birch-out")) == \
        refused(NANO_MID, "policy_excluded")  # the first step's reason, though the second is excluded
    assert run(capsys, base(demo) + ["--exclude", NANO] + policy(demo, "region")) == \
        refused(NANO_MID, "excluded_model")  # rule 1 before the policy's rules on one step (4.8 v1.739)


def test_the_screen_comes_before_the_rule_whatever_the_challenger_s_runs(demo, capsys):
    assert run(capsys, base(demo, BOTH_NANO)) == refused(BOTH_NANO, "generator")  # v1.749's rule
    assert run(capsys, base(demo, BOTH_NANO) + ["--exclude", NANO]) == refused(BOTH_NANO, "excluded_model")
    assert run(capsys, base(demo, MAX_MID)) == refused(MAX_MID, "generator_family")
    assert run(capsys, base(demo, MAX_MID) + ["--exclude", MAX]) == refused(MAX_MID, "excluded_model")
    assert run(capsys, base(demo, MAX_MID) + policy(demo, "not-atlas")) == refused(MAX_MID, "policy_excluded")
    # no run of it in the stats: v1.745 named insufficient_samples, the screen comes first
    plain = base(demo, MAX_MID, workflows="workflows.json")
    assert run(capsys, plain) == refused(MAX_MID, "insufficient_samples")
    assert run(capsys, plain + ["--exclude", MAX]) == refused(MAX_MID, "excluded_model")


@pytest.mark.parametrize("extra", [[], ["--json"]])
@pytest.mark.parametrize("options", ["empty", "both-families", "cedar"])
def test_options_that_bar_no_step_route_keep_v1_749_s_bytes(demo, capsys, extra, options):
    shown = ["--exclude", CEDAR] if options == "cedar" else policy(demo, options)
    code, out, err = run(capsys, base(demo) + extra)
    assert (code, err) == (0, "")
    assert run(capsys, base(demo) + shown + extra) == (0, out, "")
    for challenger, reason in ((BOTH_NANO, "generator"), (MAX_MID, "generator_family")):
        assert run(capsys, base(demo, challenger) + shown + extra) == refused(challenger, reason)


def test_the_current_combination_is_not_screened(demo, capsys):
    """atlas-mid at both steps against a current that runs birch-nano: on the workflow without checks it is
    admitted, and excluding the current's model refuses nothing; from v1.760 (row CHAIN9) the output names the
    screen's reason as `current_refused`, every other key kept (tests/test_promote_current_refused.py)."""
    argv = base(demo, BOTH_MID, current=NANO_MID, workflows="workflows.json")
    code, out, err = run(capsys, argv + ["--json"])
    assert (code, err) == (0, "") and json.loads(out)["pairs"] == 60 and "current_refused" not in json.loads(out)
    for rules, reason in ((["--exclude", NANO], "excluded_model"), (policy(demo, "birch-out"), "policy_excluded")):
        code, refused_out, err = run(capsys, argv + ["--json"] + rules)
        shown = json.loads(refused_out)
        assert (code, err) == (0, "") and shown.pop("current_refused") == reason and shown == json.loads(out)


def test_policy_without_registry_fails_closed_on_the_packaged_registry(demo, capsys):
    packaged = Registry.load(str(DATA_DIR / "models.json"))
    assert NANO not in packaged and MID not in packaged
    plain = base(demo, workflows="workflows.json", registry=None)  # no checks, so the rule reads no registry
    assert run(capsys, plain)[0] == 0
    assert run(capsys, plain + policy(demo, "both-families")) == refused(NANO_MID, "policy_excluded")
    assert run(capsys, plain + policy(demo, "both-families") + ["--registry", str(demo / "models.json")])[0] == 0
    assert run(capsys, plain + policy(demo, "empty"))[0] == 0  # Policy() limits nothing
    assert run(capsys, plain + ["--exclude", NANO]) == refused(NANO_MID, "excluded_model")  # by its ID
    # with checks the screen still comes first, so policy_excluded and not the rule's generator_unknown
    assert run(capsys, base(demo, registry=None)) == refused(NANO_MID, "generator_unknown")
    assert run(capsys, base(demo, registry=None) + policy(demo, "both-families")) == \
        refused(NANO_MID, "policy_excluded")


def test_a_bad_policy_file_exits_2_after_the_registry_and_before_the_screen(demo, tmp_path, capsys):
    bad = ["--policy", str(demo / "policy-bad.json")]
    line = f"error: {demo / 'policy-bad.json'}: expected a JSON object of policy keys, got array\n"
    assert run(capsys, base(demo) + bad) == (2, "", line)
    assert run(capsys, base(demo, BOTH_NANO) + bad + ["--exclude", NANO]) == (2, "", line)
    argv = base(demo, registry=None) + bad + ["--registry", str(tmp_path / "no-models.json")]  # given once (v1.1020)
    code, out, err = run(capsys, argv)
    assert (code, out) == (2, "") and "no-models.json" in err and "policy-bad" not in err and err.count("\n") == 1
    argv = base(demo) + bad
    argv[argv.index("--results") + 1] = str(tmp_path / "no-results.jsonl")
    code, out, err = run(capsys, argv)
    assert (code, out) == (2, "") and "no-results.jsonl" in err and "policy-bad" not in err


# until v1.756 the task form refused `--exclude` and `--policy` too; from v1.756 (row GATE2) it reads them, so
# only the workflow options are refused, tests/test_promote_task_policy.py holding the rest
@pytest.mark.parametrize("extra, flag", [(["--exclude", "a/b", "--current", "s=r"], "--current")])
def test_the_task_form_refuses_each_option_before_any_file(tmp_path, capsys, extra, flag):
    argv = ["promote", "--task", "t", "--challenger", "x/y", "--margin", "0.1",
            "--registry", str(tmp_path / "missing.json")] + extra
    assert run(capsys, argv) == (2, "", f"error: --task pairs a task's routes, so it takes no {flag}\n")


def test_the_options_are_in_the_parser_and_the_help():
    parser = _build_parser()
    sub = next(a for a in parser._actions if hasattr(a, "choices") and isinstance(a.choices, dict))
    promote = sub.choices["promote"]
    by_flag = {flag: action for action in promote._actions for flag in action.option_strings}
    assert by_flag["--exclude"].default is None and by_flag["--exclude"].nargs == "+"
    assert by_flag["--policy"].default is None and by_flag["--policy"].metavar == "FILE"
    # v1.755's help until v1.756 (row GATE2), which gives both forms the options
    assert by_flag["--exclude"].help == "a model to refuse, with --workflow a step route; give one or more"
    assert by_flag["--policy"].help == ("a tenant's Policy as a JSON object of allowed_routes, "
                                        "allowed_families, region, require_zdr and name")
    args = promote.parse_args(["--workflow", "w", "--challenger", "a=b", "--margin", "0.1",
                               "--exclude", "x", "y", "--exclude", "z"])
    assert args.exclude == ["x", "y", "z"] and args.policy is None
    text = " ".join(promote.format_help().split())
    assert "[--exclude MODEL [MODEL ...]] [--policy FILE]" in text


def test_promote_with_the_options_writes_no_file(demo, capsys):
    before = {p.name: p.read_bytes() for p in demo.iterdir()}
    assert run(capsys, base(demo) + ["--exclude", CEDAR])[0] == 0
    assert run(capsys, base(demo) + ["--exclude", NANO])[0] == 3
    assert run(capsys, base(demo) + policy(demo, "region"))[0] == 3
    assert {p.name: p.read_bytes() for p in demo.iterdir()} == before


# ---- the docs ---------------------------------------------------------------------------------------------------

def test_the_spec_and_changelog_state_v1_755():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    status = design.splitlines()[2]
    # it led until v1.756 (row GATE2), whose clause came first, and from v1.757 (row DOC62) it was third
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    # from v1.760 (row CHAIN9) its clause has left the line for CHANGELOG.md alone
    assert "; v1.755, " not in status and "(row CHAIN7)" not in status
    assert "; v1.756, " not in status  # v1.756's left at v1.761 (row T64)
    assert "; v1.754, " not in status and "; v1.750, " not in status  # v1.754's left at v1.759 (row CHAIN8)
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    ten = design[design.index("\n## 10. CLI"):design.index("\n## 11. Demo")]
    start = ten.index("\n- v1.755 `promote --workflow W --workflows FILE --results RESULTS --current STEP=ROUTE,... "
                      "--challenger STEP=ROUTE,... --margin M [--alpha A] [--exclude MODEL ...] [--policy FILE] "
                      "[--registry PATH] [--tasks PATH] [--stats PATH] [--json]` (row CHAIN7, SCOUT iter 620; ")
    assert ten.index("\n- v1.749 `promote --workflow W ") < start
    mine = ten[start:ten.index("\n- v1.756 `promote --task T ")]  # v1.756 (row GATE2) follows it
    for kept in ("read as `select-workflow` reads them (v1.740)", "no ID is checked against the registry",
                 "`error: --task pairs a task's routes, so it takes no FLAG`",
                 "until row GATE2 gives the task form a policy and exclusions (v1.756).",
                 "until v1.756 gives both forms the options and restates both lines.",
                 "v1.749's up to and including the registry, then the `--policy` file",
                 "then the screen, then v1.749's rule, then v1.745's admission, then the pairing",
                 "`Router._screen_rule`", "`excluded_model`, `policy_excluded`, `region_unavailable` or `zdr_required`",
                 "`error: challenger CHALLENGER is not admitted on workflow W: REASON`",
                 "whatever the challenger's runs and before the rule", "The current combination is not screened",
                 "`steps_changed`, first in that order, never arises here",  # review iter-626 nit 2
                 "the first step's reason given when both steps are barred",  # review iter-626 should-fix 2
                 "`--policy` without `--registry` reads the packaged registry",
                 "so README was unchanged at this version, until 5.2 v1.757 names the options of both forms "
                 "(row DOC62)",
                 "  - Tests (tests/test_promote_workflow_policy.py): ",
                 "  - Not in this version: `promote --task --policy FILE --exclude MODEL` (row GATE2, which v1.756 "
                 "adds)."):
        assert mine.count(kept) == 1, kept
    for line in [status] + mine.splitlines():
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000
    v745 = ten[ten.index("\n- v1.745 `promote --workflow W "):ten.index("\n- v1.749 `promote --workflow W ")]
    for restated in ("a given `--workflows`, `--results` or `--current` (then `--exclude` and `--policy`, from "
                     "v1.755 until v1.756), the first in that order",  # review iter-626 nit 1; row GATE2
                     "until v1.755 passes `--policy` and `--exclude` to 4.8 v1.739's screen of it; "):
        assert v745.count(restated) == 1, restated
    v749 = ten[ten.index("\n- v1.749 `promote --workflow W "):start]
    assert v749.count("v1.739's screen does not run before the rule (until v1.755, which runs it there given "
                      "`--policy` or `--exclude`)") == 1
    five = design[design.index("\n## 5. Routing"):design.index("\n## 6. ")]
    assert five.count("that no policy or exclusion screens the challenger (10 v1.745's stated limits; from 10 v1.755 "
                      "`--policy` and `--exclude` do)") == 1
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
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
    assert changelog[-448].startswith("- v1.755 (2026-12-01): spec, code and tests (10, row CHAIN7). `promote "
                                    "--workflow` takes `--policy FILE` and `--exclude MODEL`, ")
    assert changelog[-448].isascii() and len(changelog[-448].encode("utf-8")) <= 600
    assert changelog[-449].startswith("- v1.754 (2026-12-01): ")
