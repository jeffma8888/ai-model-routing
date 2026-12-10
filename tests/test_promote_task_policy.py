"""`model-routing promote --task` takes `--policy FILE` and `--exclude MODEL` (DESIGN 10 v1.756, row GATE2).

From v1.603 the task form pairs a challenger with `select`'s primary for the task, a `select` given no exclusion
and no policy, so under a tenant's rules it could pair against a route `select` would never pick, or advise a route
the rules bar. From v1.756 it reads both options as `select` reads them and passes both to that `select`, so the
current route moves as `select`'s primary does and a challenger they bar exits 3 with `select`'s reason. The
fiction registry, task file and outcomes file are tests/test_promote_cli.py's. Committed ahead of the code
(v1.756 red commit).
"""

import json
from pathlib import Path

import pytest

from test_promote_cli import CHEAP, STRONG, TODAY, WEAK, file_hash, rows, setup, win_rows

from model_routing.cli import _build_parser, main

ROOT = Path(__file__).resolve().parent.parent


def three_rows():
    # 40 items, each route over the bar: the weak route right on q0 to q29, the cheap one on q10 to q39, the
    # strong one on all but q0, so under cost_effective the weak route, the cheapest, is the current route
    return (rows(WEAK, set(range(30)), range(40)) + rows(CHEAP, set(range(10, 40)), range(40))
            + rows(STRONG, set(range(1, 40)), range(40)))


def run(capsys, files, challenger, *extra):
    code = main(["promote", "--task", "t", "--challenger", challenger, "--margin", "0.02", *files, *extra],
                today=TODAY)
    out = capsys.readouterr()
    return code, out.out, out.err


def policy(tmp_path, name, data):
    path = tmp_path / f"policy-{name}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return ["--policy", str(path)]


def state_rules(tmp_path):
    """The cheap and weak routes served in eu-west with zero retention; the strong route states neither."""
    path = tmp_path / "models.json"
    registry = json.loads(path.read_text(encoding="utf-8"))
    for model in registry["models"]:
        if model["id"] in (CHEAP, WEAK):
            model["regions"] = ["eu-west"]
            model["zero_data_retention"] = True
    path.write_text(json.dumps(registry), encoding="utf-8")


def refused(challenger, reason):
    return (3, "", f"error: challenger {challenger} is not admitted on task t: {reason}\n")


# THE v1.603 lines of tests/test_promote_cli.py's clear win: the cheap route against the strong one on 40 items
CHEAP_STRONG = [
    "task:                 t",
    "flavor:               cost_effective",
    "current:              fiction/b-cheap",
    "challenger:           fiction/a-strong",
    "DIGEST",
    "current_list_cost:    0.001200",
    "challenger_list_cost: 0.012000",
    "decision:             promote",
    "basis:                superior",
    "pairs:                40",
    "unpaired:             0",
    "current_only:         0",
    "challenger_only:      9",
    "current_rate:         0.750000",
    "challenger_rate:      0.975000",
    "difference:           0.225000",
    "p_value:              0.003906",
    "lower_bound:          0.073734",
    "margin:               0.02",
    "cheaper:              false",
    "alpha:                0.05",
    "min_pairs:            10",
]


def cheap_strong(tmp_path):
    digest = f"dataset_sha256:       {file_hash(tmp_path / 'results0.jsonl')}"
    return "".join((digest if line == "DIGEST" else line) + "\n" for line in CHEAP_STRONG)


# ---- the current route ------------------------------------------------------------------------------------------

def test_without_the_options_the_weak_route_is_the_current_one(tmp_path, capsys):
    files = setup(tmp_path, three_rows())
    capsys.readouterr()
    code, out, err = run(capsys, files, STRONG, "--json")
    data = json.loads(out)
    assert (code, err) == (0, "")
    # the weak route right on q0 alone of the two's disagreements, the strong one on q30 to q39
    assert (data["current"], data["current_only"], data["challenger_only"], data["pairs"]) == (WEAK, 1, 10, 40)
    assert data["current_list_cost"] == pytest.approx((1000 * 0.5 + 100 * 1.0) / 1e6)


def test_excluding_the_current_route_moves_it_to_the_next_primary(tmp_path, capsys):
    files = setup(tmp_path, three_rows())
    capsys.readouterr()
    # the weak route excluded, the cheap one is select's primary, so the pairing is the clear win's, by hand
    assert run(capsys, files, STRONG, "--exclude", WEAK) == (0, cheap_strong(tmp_path), "")
    code, out, err = run(capsys, files, STRONG, "--exclude", WEAK, "--json")
    data = json.loads(out)
    assert (code, err) == (0, "")
    assert (data["current"], data["current_only"], data["challenger_only"]) == (CHEAP, 0, 9)


def test_a_policy_barring_the_current_route_moves_it_too(tmp_path, capsys):
    files = setup(tmp_path, three_rows())
    capsys.readouterr()
    assert run(capsys, files, STRONG, *policy(tmp_path, "no-weak", {"allowed_routes": [CHEAP, STRONG]})) == (
        0, cheap_strong(tmp_path), "")
    assert run(capsys, files, STRONG, *policy(tmp_path, "fam", {"allowed_families": ["cheap", "strong"]})) == (
        0, cheap_strong(tmp_path), "")


def test_a_challenger_that_becomes_the_primary_exits_2(tmp_path, capsys):
    files = setup(tmp_path, three_rows())
    capsys.readouterr()
    assert run(capsys, files, CHEAP, "--exclude", WEAK) == (
        2, "", f"error: current and challenger must differ, both are {CHEAP!r}\n")


# ---- the challenger refused -------------------------------------------------------------------------------------

def test_an_excluded_challenger_exits_3_with_excluded_model(tmp_path, capsys):
    files = setup(tmp_path, three_rows())
    capsys.readouterr()
    assert run(capsys, files, STRONG, "--exclude", STRONG) == refused(STRONG, "excluded_model")
    assert run(capsys, files, STRONG, "--exclude", CHEAP, "--exclude", STRONG) == refused(STRONG, "excluded_model")


@pytest.mark.parametrize("data, reason", [
    ({"allowed_routes": [WEAK, CHEAP]}, "policy_excluded"),
    ({"allowed_families": ["weak", "cheap"]}, "policy_excluded"),
    ({"region": "eu-west"}, "region_unavailable"),
    ({"require_zdr": True}, "zdr_required"),
])
def test_a_challenger_the_policy_bars_exits_3_with_its_reason(tmp_path, capsys, data, reason):
    files = setup(tmp_path, three_rows())
    state_rules(tmp_path)
    capsys.readouterr()
    code, out, err = run(capsys, files, STRONG)  # admitted without the policy, against the weak route
    assert (code, err) == (0, "") and f"current:              {WEAK}" in out.splitlines()
    assert run(capsys, files, STRONG, *policy(tmp_path, "p", data)) == refused(STRONG, reason)


def test_a_policy_barring_every_route_names_the_challenger_s_reason(tmp_path, capsys):
    files = setup(tmp_path, three_rows())  # no route states a region
    capsys.readouterr()
    assert run(capsys, files, STRONG, *policy(tmp_path, "eu", {"region": "eu-west"})) == refused(
        STRONG, "region_unavailable")
    assert run(capsys, files, STRONG, "--exclude", WEAK, CHEAP, STRONG) == refused(STRONG, "excluded_model")


# ---- v1.603's bytes ---------------------------------------------------------------------------------------------

def test_an_empty_policy_keeps_v1_603_s_bytes(tmp_path, capsys):
    files = setup(tmp_path, win_rows())
    capsys.readouterr()
    plain = run(capsys, files, STRONG)
    assert plain == (0, cheap_strong(tmp_path), "")  # tests/test_promote_cli.py's clear win, unchanged
    assert run(capsys, files, STRONG, *policy(tmp_path, "empty", {})) == plain
    assert run(capsys, files, STRONG, "--json", *policy(tmp_path, "empty", {})) == run(capsys, files, STRONG, "--json")
    assert run(capsys, files, WEAK, *policy(tmp_path, "empty", {})) == refused(WEAK, "below_bar")


# ---- the order of checks ----------------------------------------------------------------------------------------

def test_a_bad_exclude_id_or_policy_file_exits_2_after_route_and_before_file(tmp_path, capsys):
    files = setup(tmp_path, three_rows())
    (tmp_path / "policy-bad.json").write_text("[]", encoding="utf-8")
    bad = ["--policy", str(tmp_path / "policy-bad.json")]
    files[files.index("--outcomes") + 1] = str(tmp_path / "missing.jsonl")
    capsys.readouterr()
    assert run(capsys, files, STRONG, "--exclude", "fiction/none") == (2, "", "error: unknown model: 'fiction/none'\n")
    code, out, err = run(capsys, files, STRONG, *bad)
    assert (code, out) == (2, "") and "policy-bad.json" in err and "missing.jsonl" not in err and err.count("\n") == 1
    code, out, err = run(capsys, files, STRONG, *bad, "--exclude", "fiction/none")  # the IDs before the policy
    assert (code, out, err) == (2, "", "error: unknown model: 'fiction/none'\n")
    code, out, err = run(capsys, files, "fiction/nope", *bad, "--exclude", "fiction/none")  # ROUTE first
    assert (code, out, err) == (2, "", "error: unknown model: 'fiction/nope'\n")
    code, out, err = run(capsys, files, STRONG, "--exclude", WEAK)  # good options: FILE is read next
    assert (code, out) == (2, "") and "missing.jsonl" in err


@pytest.mark.parametrize("extra, flag", [(["--exclude", "a/b", "--current", "s=r"], "--current"),
                                         (["--policy", "p.json", "--results", "r.jsonl"], "--results"),
                                         (["--workflows", "w.json", "--exclude", "a/b"], "--workflows")])
def test_the_workflow_options_are_still_refused_before_any_file(tmp_path, capsys, extra, flag):
    argv = ["promote", "--task", "t", "--challenger", "x/y", "--margin", "0.1",
            "--registry", str(tmp_path / "missing.json")] + extra
    assert main(argv, today=TODAY) == 2
    out = capsys.readouterr()
    assert (out.out, out.err) == ("", f"error: --task pairs a task's routes, so it takes no {flag}\n")


def test_the_options_alone_are_read_and_not_refused(tmp_path, capsys):
    argv = ["promote", "--task", "t", "--challenger", "x/y", "--margin", "0.1",
            "--registry", str(tmp_path / "missing.json"), "--exclude", "a/b", "--policy", "p.json",
            "--outcomes", str(tmp_path / "o.jsonl")]
    assert main(argv, today=TODAY) == 2
    out = capsys.readouterr()  # past the form checks, the registry is the first file read
    assert out.out == "" and "missing.json" in out.err and "takes no" not in out.err and out.err.count("\n") == 1


# ---- the help and the files -------------------------------------------------------------------------------------

def test_the_help_names_both_forms():
    parser = _build_parser()
    sub = next(a for a in parser._actions if hasattr(a, "choices") and isinstance(a.choices, dict))
    by_flag = {flag: action for action in sub.choices["promote"]._actions for flag in action.option_strings}
    assert by_flag["--exclude"].help == "a model to refuse, with --workflow a step route; give one or more"
    assert by_flag["--policy"].help == ("a tenant's Policy as a JSON object of allowed_routes, allowed_families, "
                                        "region, require_zdr and name")
    select = {flag: action for action in sub.choices["select"]._actions for flag in action.option_strings}
    assert by_flag["--policy"].help == select["--policy"].help


def test_promote_with_the_options_writes_no_file(tmp_path, capsys):
    files = setup(tmp_path, three_rows())
    state_rules(tmp_path)
    extra = policy(tmp_path, "zdr", {"require_zdr": True})
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert run(capsys, files, STRONG, "--exclude", WEAK)[0] == 0
    assert run(capsys, files, STRONG, *extra)[0] == 3
    assert run(capsys, files, CHEAP, *extra, "--json")[0] == 0
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


# ---- the docs ---------------------------------------------------------------------------------------------------

def test_the_spec_and_changelog_state_v1_756():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    status = design.splitlines()[2]
    # it led until v1.757 (row DOC62), whose clause came first
    assert status.startswith("Status: v1.883, 2026-12-09 (v1.883, ")
    # from v1.761 (row T64) its clause has left the line for CHANGELOG.md alone
    assert "; v1.756, " not in status and "(row GATE2)" not in status
    assert "; v1.755, " not in status and "; v1.751, " not in status  # v1.755's left at v1.760 (row CHAIN9)
    assert status.endswith("(row DEADLINE1c1); earlier versions are in CHANGELOG.md)")
    assert status.isascii() and len(status.encode("utf-8")) <= 6_000
    ten = design[design.index("\n## 10. CLI"):design.index("\n## 11. Demo")]
    start = ten.index("\n- v1.756 `promote --task T --challenger ROUTE --margin M --outcomes FILE [--slice S] "
                      "[--flavor cost_effective|cost_blind] [--dataset-sha256 HEX] [--alpha A] [--exclude MODEL ...] "
                      "[--policy FILE] [--registry PATH] [--tasks PATH] [--stats PATH] [--priors PATH] [--json]` "
                      "(row GATE2, SCOUT iter 620; ")
    assert ten.index("\n- v1.755 `promote --workflow W ") < start
    mine = ten[start:ten.index("\n- v1.760 `promote --workflow`'s `current_refused` line")]  # v1.760 (row CHAIN9) follows
    assert ten.index("\n- v1.760 `promote --workflow`'s") < ten.index("\n- `report --log PATH [--by KEY]")
    for kept in ("read by the task form as `select` reads its own (v1.625)", "`error: unknown model: 'ID'`",
                 "covers `--workflows`, `--results` and `--current` alone",
                 "then each `--exclude` ID in the order given, then the `--policy` file",
                 "then FILE, so every bad option and file of v1.603 keeps its line",
                 "`excluded_model`, `policy_excluded`, `region_unavailable` or `zdr_required`",
                 "`error: challenger ROUTE is not admitted on task T: REASON`", "`NoModelClearsBar`",
                 "moves the current route to the primary `select` then gives",
                 "`a model to refuse, with --workflow a step route; give one or more`",
                 "a route the options bar is not warned about",
                 "README was unchanged at this version (5.2 v1.757 names the options of both forms, row DOC62)",
                 "  - Tests (tests/test_promote_task_policy.py): ",
                 "  - Not in this version: README naming the options (row DOC62, which 5.2 v1.757 adds); a "
                 "`--generator` on `promote --task`."):
        assert mine.count(kept) == 1, kept
    for line in mine.splitlines():
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000
    v603 = ten[ten.index("\n- v1.603 `promote --task T "):ten.index("\n- v1.745 `promote --workflow W ")]
    assert v603.count("with no generator or exclusion (from v1.756 with the `--exclude` IDs and the `--policy` file "
                      "given); when") == 1
    v755 = ten[ten.index("\n- v1.755 `promote --workflow W "):start]
    for restated in ("until row GATE2 gives the task form a policy and exclusions (v1.756).",
                     "until v1.756 gives both forms the options and restates both lines.",
                     "  - Not in this version: `promote --task --policy FILE --exclude MODEL` (row GATE2, which "
                     "v1.756 adds)."):
        assert v755.count(restated) == 1, restated
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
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
    assert changelog[-128].startswith("- v1.756 (2026-12-01): spec, code and tests (10, row GATE2). `promote --task` "
                                    "takes `--policy FILE` and `--exclude MODEL`, read as `select` reads them, ")
    assert changelog[-128].isascii() and len(changelog[-128].encode("utf-8")) <= 600
    assert changelog[-129].startswith("- v1.755 (2026-12-01): ")
