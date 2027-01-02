"""DESIGN 10 v1.1197 (row PROMEX1, review iter-1197 step (b); 10 v1.755 and v1.760, 5.2 v1.1091 and v1.1194, 4.8
v1.1196): ``promote --workflow`` reads its ``--exclude`` IDs by ``_exclusions``, so an empty one or one with white
space at either end is refused on one ``error:`` line, exit 2, in the words ``select-workflow`` gives it, where to
v1.1196 it was taken as given and excluded no step route that stats holds. No ID is looked up in the registry, as at v1.755.
The demo's run lines, items, stats file and a workflows file whose ``demo_verify`` checks ``demo_extract`` are built as
tests/test_promote_workflow_policy.py builds them. Committed ahead of the code (v1.1197 red commit).
"""
import inspect
import json
from pathlib import Path

import pytest

from test_demo_workflow import without_checks
from test_readme import package_lines

import model_routing
from model_routing import cli, load_records, run_demo
from model_routing import router as router_module
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
MID, NANO, CEDAR = "demo/atlas-mid", "demo/birch-nano", "demo/cedar-writer"
BOTH_MID = f"demo_extract={MID},demo_verify={MID}"
NANO_MID = f"demo_extract={NANO},demo_verify={MID}"
PAD_CHALLENGER = f"demo_extract={NANO} ,demo_verify={MID}"  # a padded step route, read as given (v1.745)
PAD_CURRENT = f"demo_extract={MID} ,demo_verify={MID}"
MARK = "restated at v1.1197, row PROMEX1"
LEAD = "- v1.1197 `promote --workflow`'s `--exclude` IDs read by `_exclusions` (row PROMEX1, "
WORDS = "exclude_models must be an iterable of non-empty strings, not a str or bytes, got "
ADDED_V1_1197 = 2  # the lines v1.1197's code adds to model_routing/*.py, all in cli.py

BAD = [NANO + " ", " " + NANO, " " + NANO + " ", NANO + "\t", "\t" + NANO, NANO + "\n", "\u00a0" + NANO,
       MID + "\u3000", " ", "vendor/none "]
BAD_IDS = ["trailing", "leading", "both", "trailing-tab", "leading-tab", "trailing-newline", "leading-nbsp",
           "mid-trailing-ideographic", "space", "unknown-trailing"]


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    """The demo's folder, its 180 run lines with run i of a block as item q<i>, their stats file, a workflows
    file whose `demo_verify` checks `demo_extract`, and a policy file that bars no route and one that is bad."""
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
    flow["checks"] = {"demo_verify": "demo_extract"}
    (folder / "checked.json").write_text(json.dumps(flows), encoding="utf-8")
    (folder / "policy-empty.json").write_text("{}", encoding="utf-8")
    (folder / "policy-bad.json").write_text("[]", encoding="utf-8")
    return folder


def base(folder, current=BOTH_MID, registry="models.json", challenger=NANO_MID):
    return ["promote", "--workflow", "demo_review", "--workflows", str(folder / "checked.json"),
            "--results", str(folder / "runs-items.jsonl"), "--tasks", str(folder / "workflow-tasks.json"),
            "--stats", str(folder / "ws.json"), "--current", current, "--challenger", challenger,
            "--margin", "0.10", "--registry", str(folder / registry)]


def chooser(folder):
    return ["select-workflow", "demo_review", "--workflows", str(folder / "checked.json"), "--tasks",
            str(folder / "workflow-tasks.json"), "--stats", str(folder / "ws.json"), "--registry",
            str(folder / "models.json")]


def run(capsys, argv):
    code = main(argv)
    out, err = capsys.readouterr()
    return code, out, err


def refused(ids, item, padded=True):
    return 2, "", f"error: {WORDS}{tuple(ids)!r}, which holds {item!r}" + (
        ", with white space at either end" if padded else "") + "\n"


EXCLUDED = (3, "", "error: challenger demo_extract=demo/birch-nano, demo_verify=demo/atlas-mid is not admitted on "
                   "workflow demo_review: excluded_model\n")


# --- each padded or empty ID refused, in select-workflow's words -------------------------------------------------

@pytest.mark.parametrize("item", BAD, ids=BAD_IDS)
def test_a_padded_id_is_refused_on_one_line_in_select_workflow_s_words(demo, capsys, item):
    assert run(capsys, base(demo) + ["--exclude", item]) == refused([item], item)
    assert run(capsys, chooser(demo) + ["--exclude", item]) == refused([item], item)


def test_an_empty_id_is_refused_in_select_workflow_s_words(demo, capsys):
    assert run(capsys, base(demo) + ["--exclude", ""]) == refused([""], "", padded=False)
    assert run(capsys, chooser(demo) + ["--exclude", ""]) == refused([""], "", padded=False)


def test_the_first_bad_id_in_order_is_named_beside_an_id_of_the_form(demo, capsys):
    assert run(capsys, base(demo) + ["--exclude", NANO, NANO + " "]) == refused([NANO, NANO + " "], NANO + " ")
    assert run(capsys, base(demo) + ["--exclude", NANO, "vendor/old "]) == refused([NANO, "vendor/old "], "vendor/old ")
    assert run(capsys, base(demo) + ["--exclude", "vendor/old ", NANO]) == refused(["vendor/old ", NANO], "vendor/old ")
    assert run(capsys, base(demo) + ["--exclude", NANO, "--exclude", "", "x "]) == \
        refused([NANO, "", "x "], "", padded=False)  # each --exclude adds its IDs, the first bad one named
    assert run(capsys, base(demo) + ["--exclude", "a ", "--exclude", ""]) == refused(["a ", ""], "a ")
    assert run(capsys, base(demo) + ["--exclude", "x ", "x "]) == refused(["x ", "x "], "x ")  # review iter-1201
    assert run(capsys, chooser(demo) + ["--exclude", "x ", "x "]) == refused(["x ", "x "], "x ")  # nit 3


def test_a_tasks_file_the_router_refuses_keeps_its_line_as_on_select_workflow(demo, capsys, tmp_path):
    # review iter-1201 must-fix 1: the check comes after the router's build (5.2 v1.1082, 4.2 v1.1123)
    raw = json.loads((demo / "workflow-tasks.json").read_text(encoding="utf-8"))
    first = raw["tasks"][0]
    first.update(shadow_rate=0.1, shadow_route="vendor/none")
    (tmp_path / "shadow-tasks.json").write_text(json.dumps(raw), encoding="utf-8")
    line = f"error: task {first['name']!r}: shadow_route 'vendor/none' is not a registry model\n"
    for argv in (base(demo), chooser(demo)):
        at = argv.index("--tasks") + 1
        argv = argv[:at] + [str(tmp_path / "shadow-tasks.json")] + argv[at + 1:]
        assert run(capsys, argv) == (2, "", line)
        assert run(capsys, argv + ["--exclude", NANO + " "]) == (2, "", line)


def test_a_bad_option_or_file_before_the_check_keeps_its_line(demo, capsys):
    padded = ["--exclude", NANO + " "]
    code, out, err = run(capsys, base(demo, registry="missing.json") + padded)
    assert (code, out) == (2, "") and err.startswith("error: [Errno 2] ") and "missing.json" in err
    code, out, err = run(capsys, base(demo) + ["--policy", str(demo / "missing.json")] + padded)
    assert (code, out) == (2, "") and err.startswith("error: [Errno 2] ") and "missing.json" in err
    code, out, err = run(capsys, base(demo) + ["--policy", str(demo / "policy-bad.json")] + padded)
    assert (code, out) == (2, "") and WORDS not in err and err.count("\n") == 1
    code, out, err = run(capsys, base(demo, current="demo_extract") + padded)
    assert (code, out) == (2, "") and err.startswith("error: --current must be STEP=ROUTE pairs joined by commas")
    code, out, err = run(capsys, base(demo) + ["--policy", str(demo / "policy-empty.json")] + padded)
    assert (code, out, err) == refused([NANO + " "], NANO + " ")  # a good policy file, then the check


# --- the IDs the rule takes --------------------------------------------------------------------------------------

def test_an_id_of_the_form_excludes_as_at_v1_755(demo, capsys):
    assert run(capsys, base(demo) + ["--exclude", NANO]) == EXCLUDED
    assert run(capsys, base(demo) + ["--exclude", CEDAR, "--exclude", MID]) == EXCLUDED


@pytest.mark.parametrize("item", ["vendor/none", "demo/Birch-nano", "demo/ birch-nano", "\u200b" + NANO],
                         ids=["unknown", "other-case", "inner-space", "zero-width-space"])
def test_an_id_of_the_form_naming_no_step_route_is_taken_with_the_bytes_of_the_run_without_it(demo, capsys, item):
    plain = run(capsys, base(demo))
    assert plain[0] == 0 and plain[2] == "" and "decision:             promote\n" in plain[1]
    assert run(capsys, base(demo) + ["--exclude", item]) == plain
    for extra in (["--json"], ["--policy", str(demo / "policy-empty.json")]):
        assert run(capsys, base(demo) + extra + ["--exclude", item]) == run(capsys, base(demo) + extra)


def test_a_padded_challenger_route_is_refused_before_a_padded_id_from_v1_1198(demo, capsys):
    # named test_a_padded_challenger_route_named_by_a_padded_id_is_refused_by_the_id_first until v1.1198
    # (row PROMCOMB1), whose check on the route runs before any file is read, so before this one
    argv = base(demo, challenger=PAD_CHALLENGER)
    route = (2, "", "error: --challenger route 'demo/birch-nano ' of step 'demo_extract' has white space at either end\n")  # from v1.1198 (row PROMCOMB1)
    assert run(capsys, argv) == route  # at v1.1197 generator_unknown, exit 3
    assert run(capsys, argv + ["--exclude", NANO + " "]) == route  # at v1.1197 the ID's line, exit 2
    assert run(capsys, argv + ["--exclude", NANO]) == route  # at v1.1197 generator_unknown, exit 3


def test_a_padded_current_route_is_refused_naming_it_from_v1_1198(demo, capsys):
    # named test_not_in_this_version_a_padded_current_route_still_ends_on_its_missing_run_line until v1.1198
    # (row PROMCOMB1), which refuses the route; at v1.1197 it exited 2 on `the current combination
    # [('demo_extract', 'demo/atlas-mid '), ('demo_verify', 'demo/atlas-mid')] has no run line of workflow 'demo_review'`
    assert run(capsys, base(demo, current=PAD_CURRENT)) == (
        2, "", "error: --current route 'demo/atlas-mid ' of step 'demo_extract' has white space at either end\n")


def test_the_task_form_still_ends_on_a_padded_id_as_an_unknown_model(demo, capsys):
    argv = ["promote", "--task", "demo_extract", "--challenger", NANO, "--margin", "0.10", "--outcomes",
            str(demo / "nope.jsonl"), "--priors", str(demo / "nope.json"), "--registry", str(demo / "models.json"),
            "--tasks", str(demo / "workflow-tasks.json"), "--stats", str(demo / "ws.json")]
    assert run(capsys, argv + ["--exclude", NANO + " "]) == (2, "", "error: unknown model: 'demo/birch-nano '\n")


def test_a_refused_run_writes_no_file(demo, capsys):
    before = sorted((p.name, p.stat().st_size) for p in demo.iterdir())
    assert run(capsys, base(demo) + ["--exclude", NANO + " "]) == refused([NANO + " "], NANO + " ")
    assert sorted((p.name, p.stat().st_size) for p in demo.iterdir()) == before


# --- the code, the docstring and the package line ----------------------------------------------------------------

def test_the_workflow_form_reads_its_ids_by_exclusions_after_the_policy_and_before_the_screen():
    assert cli._exclusions is router_module._exclusions
    source = inspect.getsource(cli._promote_workflow)
    read = source.index("    excluded = set(_exclusions(tuple(args.exclude or ())))")
    assert source.index("    policy = _load_policy(args.policy)") < source.index("    router = Router(") < read \
        < source.index("    screened = ")  # review iter-1201 must-fix 1: after the router, as select-workflow
    assert source.count("args.exclude") == 1 and "set(args.exclude" not in source


def test_the_docstring_names_the_rule():
    doc = " ".join(cli._promote_workflow.__doc__.split())
    assert ("From v1.1197 the ``--exclude`` IDs are read by ``_exclusions``, so an empty one or one with white space "
            "at either end is refused, naming it, as ``select-workflow`` refuses it.") in doc


def test_the_package_keeps_its_names_and_readme_s_package_line_stays():
    assert len(model_routing.__all__) == 93 and "_exclusions" not in model_routing.__all__
    from test_promote_combination_v1_1198 import ADDED_V1_1198  # v1.1198 (row PROMCOMB1): 5 lines, all cli.py
    from test_rate_limiter_model_v1_1199 import ADDED_V1_1199  # v1.1199 (row RL2): 5 lines, all budget.py
    from test_stats_model_keys_v1_1200 import ADDED_V1_1200  # v1.1200 (row STATSKEY1): 12 lines, all stats.py
    from test_session_route_v1_1201 import ADDED_V1_1201  # v1.1201 (row SESS4): 5 lines, all router.py
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_587 + ADDED_V1_1197 == 15_589  # from v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    assert (ROOT / "model_routing" / "cli.py").read_bytes().count(b"\n") - ADDED_V1_1198 == 2633 + ADDED_V1_1197  # from v1.1198 (row PROMCOMB1)
    assert "about 16,000 lines" in README.read_text(encoding="utf-8").split("\n")[4]


# --- the spec ----------------------------------------------------------------------------------------------------

def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_ends_10_after_v1_1071s():
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - v1.1071 code and tests: ")
    assert lines[end].startswith("- v1.1198 `promote --workflow`'s `--current` and `--challenger` step routes ")  # from v1.1198 (row PROMCOMB1), whose block follows v1.1197's
    head = max(i for i in range(at) if lines[i].startswith("## "))
    assert lines[head].startswith("## 10. CLI (`model-routing`, ")
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Taken", "  - Messages", "  - Order of checks", "  - Not in this version",
        "  - No major version", "  - Unchanged", "  - Restated in place", "  - Code",
        "  - Tests (tests/test_promote_exclude_v1_1197.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_and_the_words_the_code_gives(demo, capsys):
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    shown = ("`error: exclude_models must be an iterable of non-empty strings, not a str or bytes, got "
             "('demo/birch-nano ',), which holds 'demo/birch-nano ', with white space at either end`")
    empty = ("`error: exclude_models must be an iterable of non-empty strings, not a str or bytes, got ('',), which "
             "holds ''`")
    for words in ("to v1.1196 the workflow form read its `--exclude` IDs as `set(args.exclude or ())`",
                  "excluded no step route that stats holds, where", "a tasks file whose task has a `shadow_rate` "
                  "above 0 and a `shadow_route` the registry lacks still gets the router's `shadow_route` line",
                  "since RESULTS holds no run line with that route",
                  "(repo venv, 3.10.20)", "`--exclude demo/birch-nano` refused the challenger with `excluded_model`, "
                  "exit 3", "`--exclude \"demo/birch-nano \"`, `\" demo/birch-nano\"`, `\"demo/birch-nano\\t\"` and "
                  "`\"\"` each gave the bytes of the run without `--exclude`, exit 0",
                  "`select-workflow demo_review --exclude \"demo/birch-nano \"` on the same files exited 2",
                  shown, empty, "`--exclude demo/birch-nano \"vendor/old \"` names `'vendor/old '`",
                  "`--exclude demo/birch-nano \"demo/birch-nano \"`, which refused the challenger with "
                  "`excluded_model`, exit 3", "a loud refusal of a value that worked is the trade 5.2 v1.1194 makes",
                  "keeps its 93 names", "No ID is looked up in the registry, as at v1.755",
                  "`excluded = set(_exclusions(tuple(args.exclude or ())))`",
                  "`--exclude \"demo/birch-nano \"` refused it with `excluded_model`, exit 3, where without the ID it "
                  "got `generator_unknown`, exit 3", "the one form of the CLI's five `--exclude` options that still "
                  "took such an ID", "has no run line of workflow 'demo_review'`", "row PROMCOMB1"):
        assert words in text, words
    assert run(capsys, base(demo) + ["--exclude", NANO + " "]) == (2, "", shown[1:-1] + "\n")
    assert run(capsys, base(demo) + ["--exclude", ""]) == (2, "", empty[1:-1] + "\n")
    assert run(capsys, base(demo) + ["--exclude", NANO, "vendor/old "]) == refused([NANO, "vendor/old "], "vendor/old ")


def test_the_restated_clauses_are_marked():
    lines = _lines()
    [n52] = [x for x in lines if x.startswith("  - Not in this version: stats takes a workflow combination's step "
                                              "route as given ")]
    assert ("so a padded one is taken, as every item was to v1.1193, row PROMEX1 (to v1.1196; from 10 v1.1197 it "
            "reads them by `_exclusions`, so an empty or padded one is refused in v1.1091's words or the words "
            "above, exit 2; "  # review iter-1201 nit 2
            + MARK + ");") in n52
    [n48] = [x for x in lines if x.startswith("  - Not in this version: a step or a `workflow_id` with white space "
                                              "at either end is still taken by ")]
    assert n48.endswith("`promote --workflow`'s `--exclude` IDs stay row PROMEX1 (to v1.1196; from 10 v1.1197 an "
                        "empty or padded one is refused, naming it; " + MARK + ").")
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 3  # the two clauses and the block's Restated item


LINE = ("- v1.1197 (2027-01-01): spec, code and tests (10, row PROMEX1, review iter-1197). `promote "
        "--workflow` reads its `--exclude` IDs by `_exclusions`, so an empty one or one with white space at either "
        "end is refused on one `error:` line, exit 2, in the words `select-workflow` gives it, where it was taken as "
        "given and excluded no step route that stats holds; no ID is looked up in the registry, as at v1.755.")
CLAUSE = ("v1.1197, spec, code and tests: `promote --workflow` refuses an empty `--exclude` ID or one with white "
          "space at either end, naming it, in the words `select-workflow` gives it, where it took the ID as given and "
          "excluded no step route that stats holds (row PROMEX1)")  # review iter-1201 should-fix 1


def test_the_changelog_holds_v1_1197_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1197_and_the_status_line_leads_with_it until v1.1198 (row PROMCOMB1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1197_and_its_clause_comes_second_in_the_status_line until v1.1201 (row SESS4),
    # whose clause made v1.1197's the line's last, and
    # test_the_changelog_holds_v1_1197_and_its_clause_ends_the_status_line until v1.1202 (row REG4),
    # whose clause pushed v1.1197's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-8] == LINE
    assert line[-9].startswith("- v1.1196 (2027-01-01): ")
    assert line[-7].startswith("- v1.1198 (2027-01-02): ")  # from v1.1198 (row PROMCOMB1)
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")  # from v1.1199 (row RL2)
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1197 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row PROMCOMB1); v1.1197, " not in status and CLAUSE not in status  # from v1.1202 (row REG4), whose clause pushed v1.1197's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row IDX3)" not in status and "; v1.1192, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
