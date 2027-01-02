"""DESIGN 4.8 v1.1196 (row WFSTEP1, review iter-1197 must-fix 1; 4.8 v1.710, v1.739 and v1.1102, 5.2 v1.1194, 4.1
v1.1193): a workflow combination's step route with white space at either end is refused naming the workflow, the
step and the route by ``Stats.add_workflow_runs``, and so by ``Stats.load`` and ``calibrate_from_results``, where to
v1.1195 it was held, saved, loaded and chosen by ``select_workflow`` though from 5.2 v1.1194 no ``exclude_models``
item could name it. A step route that names no registry model is still taken, and a padded step or workflow id stays
as at v1.710. Committed ahead of the code (v1.1196 red commit).
"""
import contextlib
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats
from model_routing import stats as stats_module
from model_routing.cli import main
from model_routing.stats import calibrate_from_results

import test_router_exclude_v1_1091 as v1091
from test_readme import package_lines

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
CHEAP, STRONG = v1091.CHEAP, v1091.STRONG
WORKFLOW = v1091.WORKFLOW
MARK = "restated at v1.1196, row WFSTEP1"
LEAD = "- v1.1196 a workflow combination's step route with no white space at either end (row WFSTEP1, "
ADDED_V1_1196 = 7  # the lines v1.1196's code adds to model_routing/*.py, all in stats.py


class Name(str):
    pass


BAD = ["ext/tool ", " ext/tool", " ext/tool ", "ext/tool\t", "\text/tool", "ext/tool\n", "\u00a0ext/tool",
       "ext/tool\u3000", " ", "fiction/cheap ", " fiction/strong"]
BAD_IDS = ["trailing", "leading", "both", "trailing-tab", "leading-tab", "trailing-newline", "leading-nbsp",
           "trailing-ideographic", "space", "cheap-trailing", "strong-leading"]
GOOD = ["ext/tool", STRONG, "fiction/ cheap", "Fiction/Cheap", "\u200bext/tool", "ext/tool\ufeff"]
GOOD_IDS = ["unknown", "registry", "inner-space", "other-case", "zero-width-space", "bom"]


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _words(route, step="judge", workflow="w"):
    return f"route {route!r} of step {step!r} in the routes of workflow {workflow!r} has white space at either end"


def _refused(call):
    with pytest.raises(ValueError) as excinfo:
        call()
    return str(excinfo.value)


def _pairs(route, at="judge"):
    return (("judge", route if at == "judge" else CHEAP), ("draft", route if at == "draft" else CHEAP))


def _run_line(route):
    return {"workflow": "w", "routes": [{"step": "judge", "route": route}, {"step": "draft", "route": CHEAP}],
            "correct": True, "cost_usd": 0.001}


# --- each padded route refused by add_workflow_runs, with nothing added -----------------------------------------

@pytest.mark.parametrize("route", BAD, ids=BAD_IDS)
@pytest.mark.parametrize("at", ["judge", "draft"])
def test_a_padded_route_is_refused_naming_the_workflow_the_step_and_the_route(route, at):
    stats = v1091._router().stats
    before = stats.workflow_runs("w")
    assert _refused(lambda: stats.add_workflow_runs("w", _pairs(route, at), 40, 40, 0.04)) == _words(route, at)
    assert stats.workflow_runs("w") == before and stats.workflow_ids() == ["w"]


def test_the_probe_combination_is_refused_in_the_words_the_block_gives():
    stats = v1091._router().stats
    assert _refused(lambda: stats.add_workflow_runs("w", (("judge", "ext/tool "), ("draft", CHEAP)), 40, 40, 0.04)) \
        == "route 'ext/tool ' of step 'judge' in the routes of workflow 'w' has white space at either end"


def test_the_first_padded_route_in_the_routes_order_is_named():
    stats = Stats()
    routes = (("draft", " b"), ("judge", "a "), ("review", "c"))
    assert _refused(lambda: stats.add_workflow_runs("w2", routes, 1, 1, 0.0)) == _words(" b", "draft", "w2")
    assert stats.workflow_ids() == []


# --- Stats.load, calibrate_from_results and select-workflow -----------------------------------------------------

@pytest.mark.parametrize("route", ["ext/tool ", " fiction/cheap", "ext/tool\t"], ids=["trailing", "leading", "tab"])
def test_stats_load_refuses_a_file_with_a_padded_route(tmp_path, route):
    row = {"workflow": "w", "routes": [{"step": "judge", "route": route}, {"step": "draft", "route": CHEAP}],
           "successes": 1, "trials": 1, "cost_usd": 0.0}
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({"stats": [], "workflow_runs": [row]}), encoding="utf-8")
    assert _refused(lambda: Stats.load(path)) == f"{path}: {_words(route)}: {row!r}"


def test_a_saved_file_of_routes_in_the_form_still_loads(tmp_path):
    stats = v1091._router().stats
    stats.add_workflow_runs("w", (("judge", "ext/tool"), ("draft", CHEAP)), 40, 40, 0.04)
    stats.save(tmp_path / "stats.json")
    assert Stats.load(tmp_path / "stats.json").workflow_runs("w") == stats.workflow_runs("w")


@pytest.mark.parametrize("route", ["ext/tool ", " ext/tool"], ids=["trailing", "leading"])
def test_calibrate_from_results_refuses_a_run_line_with_a_padded_route(route):
    row = _run_line(route)
    assert _refused(lambda: calibrate_from_results([row], workflows={"w": WORKFLOW})) == f"{_words(route)}: {row!r}"


def test_calibrate_from_results_still_takes_a_route_in_the_form():
    stats = calibrate_from_results([_run_line("ext/tool")], workflows={"w": WORKFLOW})
    assert stats.workflow_runs("w") == {(("judge", "ext/tool"), ("draft", CHEAP)): (1, 1, 0.001)}


@pytest.fixture
def files(tmp_path):
    router = v1091._router()
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [
        {"name": n, "bar": 0.7, "min_samples": 10, "expected_input_tokens": 1000, "expected_output_tokens": 200}
        for n in ("judge", "draft")]}), encoding="utf-8")
    (tmp_path / "workflows.json").write_text(json.dumps({"workflows": [
        {"id": "w", "steps": ["judge", "draft"], "bar": 0.5}]}), encoding="utf-8")
    (tmp_path / "models.json").write_text(json.dumps({"models": [
        {"id": m.id, "family": m.family, "price_in": m.price_in, "price_out": m.price_out,
         "context_window": m.context_window} for m in router.registry.models]}), encoding="utf-8")
    router.stats.save(tmp_path / "stats.json")
    return tmp_path


def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _workflow_argv(d):
    return ["select-workflow", "w", "--workflows", str(d / "workflows.json"), "--tasks", str(d / "tasks.json"),
            "--stats", str(d / "stats.json"), "--registry", str(d / "models.json")]


def _add_row(d, route):
    raw = json.loads((d / "stats.json").read_text(encoding="utf-8"))
    row = {"workflow": "w", "routes": [{"step": "judge", "route": route}, {"step": "draft", "route": CHEAP}],
           "successes": 40, "trials": 40, "cost_usd": 0.04}
    raw.setdefault("workflow_runs", []).append(row)
    (d / "stats.json").write_text(json.dumps(raw), encoding="utf-8")
    return row


def test_select_workflow_refuses_a_stats_file_with_a_padded_route_on_one_error_line(files):
    row = _add_row(files, "ext/tool ")
    code, out, err = _run(_workflow_argv(files))
    assert (code, out) == (2, "") and err == f"error: {files / 'stats.json'}: {_words('ext/tool ')}: {row!r}\n"


def test_select_workflow_still_chooses_a_route_in_the_form_that_names_no_registry_model(files):
    _add_row(files, "ext/tool")
    code, out, err = _run(_workflow_argv(files))
    assert (code, err) == (0, "") and "chosen:    judge=ext/tool, draft=fiction/cheap\n" in out


# --- the routes the rule takes --------------------------------------------------------------------------------

@pytest.mark.parametrize("route", GOOD, ids=GOOD_IDS)
def test_the_routes_the_rule_takes_are_held_and_chosen_as_given(route):
    router = v1091._router()
    router.stats.add_workflow_runs("w", _pairs(route), 40, 40, 0.04)
    assert router.stats.workflow_runs("w")[_pairs(route)] == (40, 40, 0.04)
    assert router.select_workflow(WORKFLOW).chosen.routes == _pairs(route)


def test_a_str_subclass_route_keeps_v1_1102s_words():
    stats = Stats()
    for route in (Name("ext/tool "), Name("ext/tool")):
        assert _refused(lambda: stats.add_workflow_runs("w", _pairs(route), 1, 1, 0.0)) == \
            f"route must be a non-empty string, got {route!r} of type Name"
    assert stats.workflow_ids() == []


# --- the checks before it keep their order, and the count checks follow it -------------------------------------

def test_the_checks_before_it_keep_their_order_and_the_count_checks_follow_it():
    stats = Stats()
    assert _refused(lambda: stats.add_workflow_runs("w@x", _pairs("ext/tool "), 1, 1, 0.0)) == \
        "workflow_id must be a non-empty string without '@', got 'w@x'"
    assert _refused(lambda: stats.add_workflow_runs("w", (("judge", "ext/tool "),), 1, 1, 0.0)) == \
        "routes must be a list or tuple of at least two (step, route) pairs of non-empty strings, got (('judge', 'ext/tool '),)"
    assert _refused(lambda: stats.add_workflow_runs("w", (("judge", "ext/tool "), ("judge", CHEAP)), 1, 1, 0.0)) == \
        "step 'judge' is named twice in the routes of workflow 'w'"
    assert _refused(lambda: stats.add_workflow_runs("w", (("judge", "ext/tool "), ("draft", ""),), 1, 1, 0.0)) == \
        "routes must be a list or tuple of at least two (step, route) pairs of non-empty strings, got " \
        "(('judge', 'ext/tool '), ('draft', ''))"
    assert _refused(lambda: stats.add_workflow_runs("w", (("judge", "ext/tool "), (Name("draft"), CHEAP)), 1, 1,
                                                    0.0)) == "step must be a non-empty string, got 'draft' of type Name"
    for counts in ((2, 1, 0.0), (1, 1, -1.0), (True, 1, 0.0), (0, 0, 0.5)):
        assert _refused(lambda: stats.add_workflow_runs("w", _pairs("ext/tool "), *counts)) == _words("ext/tool ")
    assert stats.workflow_ids() == []


# --- not in this version: a padded step or workflow id is taken and never chosen --------------------------------

def test_a_padded_step_is_taken_and_read_as_steps_changed():
    router = v1091._router()
    router.stats.add_workflow_runs("w", (("judge ", CHEAP), ("draft", CHEAP)), 40, 40, 0.04)
    reasons = {c.routes: c.reason for c in router.select_workflow(WORKFLOW).candidates}
    assert reasons[(("judge ", CHEAP), ("draft", CHEAP))] == "steps_changed"
    assert router.select_workflow(WORKFLOW).chosen.routes == (("judge", CHEAP), ("draft", CHEAP))


def test_a_padded_workflow_id_is_taken_and_read_by_no_workflow():
    router = v1091._router()
    router.stats.add_workflow_runs("w ", (("judge", CHEAP), ("draft", CHEAP)), 40, 40, 0.04)
    assert router.stats.workflow_ids() == ["w", "w "]
    assert router.select_workflow(WORKFLOW).chosen.routes == (("judge", CHEAP), ("draft", CHEAP))


# --- the code, the docstrings and the package line --------------------------------------------------------------

def test_the_check_follows_v1_710s_step_twice_loop():
    source = inspect.getsource(stats_module._check_workflow_routes)
    twice = source.index("is named twice in the routes of workflow")
    check = source.index("        if route != route.strip():\n")
    assert twice < check < source.index("    return pairs\n")
    assert source.count("route.strip()") == 1


def test_the_docstrings_name_the_rule():
    doc = " ".join(stats_module._check_workflow_routes.__doc__.split())
    assert ("From v1.1196 a route with white space at either end is refused once v1.710's step-twice check has "
            "passed, naming the workflow, the step and the route, as no ID has that form (DESIGN 4.8 v1.1196, 4.1 "
            "v1.1193).") in doc
    doc = " ".join(Stats.add_workflow_runs.__doc__.split())
    assert ("From v1.1196 a route with white space at either end is refused, naming the workflow, the step and the "
            "route (DESIGN 4.8 v1.1196).") in doc


def test_the_package_keeps_its_names_and_readme_s_package_line_stays():
    assert len(model_routing.__all__) == 93 and "_check_workflow_routes" not in model_routing.__all__
    from test_promote_exclude_v1_1197 import ADDED_V1_1197  # v1.1197 (row PROMEX1): 2 lines, all cli.py
    from test_promote_combination_v1_1198 import ADDED_V1_1198  # v1.1198 (row PROMCOMB1): 5 lines, all cli.py
    from test_rate_limiter_model_v1_1199 import ADDED_V1_1199  # v1.1199 (row RL2): 5 lines, all budget.py
    from test_stats_model_keys_v1_1200 import ADDED_V1_1200  # v1.1200 (row STATSKEY1): 12 lines, all stats.py
    from test_session_route_v1_1201 import ADDED_V1_1201  # v1.1201 (row SESS4): 5 lines, all router.py
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_580 + ADDED_V1_1196 == 15_587  # from v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    assert (ROOT / "model_routing" / "stats.py").read_bytes().count(b"\n") - ADDED_V1_1200 - ADDED_V1_1203 - ADDED_V1_1204 == 1556 + ADDED_V1_1196  # from v1.1200 (row STATSKEY1), v1.1203 (row CAL2) and v1.1204 (row CL1)
    assert "about 16,000 lines" in README.read_text(encoding="utf-8").split("\n")[4]


# --- the spec ----------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_ends_4_8_after_v1_1137s():
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_json_int_digits_v1_1137.py): ")
    assert lines[end] == "" and lines[end + 1] == "## 5. Routing (`router.py`)"
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.8 Workflows (`tasks.py`, v1.709, row CHAIN1a)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Taken", "  - Messages", "  - Not in this version", "  - No major version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_workflow_step_route_v1_1196.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("`add_workflow_runs(\"w\", ((\"judge\", \"ext/tool \"), (\"draft\", \"fiction/cheap\")), 40, 40, 0.04)` "
                  "was taken", "`\" ext/tool\"`, `\"ext/tool\\t\"` and `\"fiction/cheap \"`",
                  "`judge=ext/tool , draft=fiction/cheap`",
                  "`fiction/cheap` at both steps at 40 of 40 for 0.4 and `fiction/strong` at both at 40 of 40 for 2.0",
                  "`route 'ext/tool ' of step 'judge' in the routes of workflow 'w' has white space at either end`",
                  "`<path>: <message>: <row>`", "`<message>: <row>`", "was listed `steps_changed`",
                  "`\"w \"` was in `workflow_ids()`", "row PROMEX1", "a scan of its 43",
                  "a loud refusal of a value that worked is the trade this version makes",
                  "keeps its 93 names"):
        assert words in text, words
    router = v1091._router()
    held = router.stats.workflow_runs("w")
    assert held == {((("judge", CHEAP), ("draft", CHEAP))): (40, 40, 0.4), (("judge", STRONG), ("draft", STRONG)): (40, 40, 2.0)}
    assert _refused(lambda: router.stats.add_workflow_runs("w", (("judge", "ext/tool "), ("draft", CHEAP)), 40, 40,
                                                           0.04)) == _words("ext/tool ")


def test_no_tracked_json_file_holds_a_step_and_route_entry():
    # The tree is walked, not `git ls-files`, since gates.py runs the suite on an export with no .git, as
    # tests/test_policy_regions_v1_1122.py walks it; the .gitignore's demo output and stats or log files are skipped,
    # so a demo run in a checkout leaves the count at the tracked files' 43
    skip = {"build", "dist", "loop", "node_modules", "demo-run", "model-routing-demo"}
    names = []
    for path in sorted([*ROOT.rglob("*.json"), *ROOT.rglob("*.jsonl")]):
        parts = path.relative_to(ROOT).parts
        if any(p.startswith(".") or p in skip or p.endswith(".egg-info") for p in parts):
            continue
        if path.name in ("stats.json", "calls.jsonl"):
            continue
        names.append(path)
    assert len(names) == 43
    for path in names:
        text = path.read_text(encoding="utf-8", errors="replace")
        assert not ('"step"' in text and '"route"' in text), path


def test_the_restated_clauses_are_marked():
    lines = _lines()
    [rule] = [x for x in lines if x.startswith("  - Rule: from v1.1194 an item is also refused when it does not equal ")]
    assert rule.endswith("and a `str` subclass is taken as given, as v1.1091 takes one. From 4.8 v1.1196 stats refuses "
                         "such a step route when it adds or loads one, so no route stats holds has that form either ("
                         + MARK + ").")
    [item] = [x for x in lines if x.startswith("  - Not in this version: stats takes a workflow combination's step "
                                               "route as given ")]
    assert item.endswith("stay as 4.1 v1.1193's Not in this version item says. From 4.8 v1.1196 stats holds a step "
                         "route to the form, so such a combination is refused, naming it, when `Stats.add_workflow_runs` "
                         "adds it or `Stats.load` reads it, before any router can choose it (" + MARK + ").")
    [taken] = [x for x in lines if x.startswith("  - Taken: an item that names no registry model, as at v1.1091 ")]
    assert taken.endswith("the one step route that may have it is the Rule's gap, named below. From 4.8 v1.1196 "
                          "stats refuses such a step route when it adds or loads one, so that gap is closed (" + MARK
                          + ").")  # review iter-1199 should-fix 1
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 4  # the three clauses and the block's Restated item


LINE = ("- v1.1196 (2027-01-01): spec, code and tests (4.8, row WFSTEP1, review iter-1197 must-fix 1). A workflow "
        "combination's step route with white space at either end is refused naming the workflow, the step and the "
        "route by `Stats.add_workflow_runs`, and so by `Stats.load` and `calibrate_from_results`, where it was held "
        "and chosen though no `exclude_models` item could name it; a step route that names no registry model is "
        "still taken.")
CLAUSE = ("v1.1196, spec, code and tests: a workflow combination's step route with white space at either end is "
          "refused naming the workflow, the step and the route when stats adds or loads it, where it was held and "
          "chosen though from v1.1194 no `exclude_models` item could name it (row WFSTEP1)")


def test_the_changelog_holds_v1_1196_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1196_and_the_status_line_leads_with_it until v1.1197 (row PROMEX1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1196_and_its_clause_comes_second_in_the_status_line until v1.1200 (row STATSKEY1),
    # whose clause made v1.1196's the line's last, and
    # test_the_changelog_holds_v1_1196_and_its_clause_ends_the_status_line until v1.1201 (row SESS4),
    # whose clause pushed v1.1196's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-9] == LINE
    assert line[-10].startswith("- v1.1195 (2027-01-01): ")
    assert line[-8].startswith("- v1.1197 (2027-01-01): ")  # from v1.1197 (row PROMEX1)
    assert line[-7].startswith("- v1.1198 (2027-01-02): ")  # from v1.1198 (row PROMCOMB1)
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")  # from v1.1199 (row RL2)
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1196 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row PROMEX1); v1.1196, " not in status and CLAUSE not in status  # from v1.1201 (row SESS4), whose clause pushed v1.1196's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row IDX2)" not in status and "; v1.1191, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
