"""DESIGN 10 and 4.8 v1.723 (row CHAIN1f, the second part of row CHAIN1d): `calibrate --workflows FILE`.

`calibrate --workflows FILE` reads FILE with `load_workflows` and passes it to `calibrate_from_results`, so
a results row that carries `workflow` is a run line: one whole run of its combination of step routes,
and the stats file written holds the `workflow_runs` that `select-workflow` reads, with no Python. The
command prints the written file's combinations in a second table, refuses a run line in its own words
without `--workflows` and with `--outcomes`, and keeps a stats file's combinations on a run without
the option. With no run line and no combination the output keeps v1.722's bytes, and so does the file but for
the `"results_sha256"` list that ends it from v1.990 (4.3 v1.990; restated at v1.993, row DOC111, where it
said the output and the file keep v1.722's bytes).
`Stats.workflow_ids` lists the workflows that hold a combination.
"""

import contextlib
import hashlib
import io
import json
from datetime import date
from pathlib import Path

import pytest

from model_routing import Registry, Router, Stats, calibrate_from_results, load_tasks, load_workflows
from model_routing.cli import _build_parser, main

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 11, 29)
CHEAP = [{"step": "draft", "route": "v/cheap"}, {"step": "check", "route": "v/strong"}]
STRONG = [{"step": "draft", "route": "v/strong"}, {"step": "check", "route": "v/strong"}]
TRIAL = {"task": "draft", "model": "v/cheap", "correct": True}


def line(routes, correct, cost, workflow="review"):
    return {"workflow": workflow, "routes": routes, "correct": correct, "cost_usd": cost}


# six runs each: the cheap combination passes all six at 0.125 a run, the strong one five at 0.375
ROWS = [TRIAL] + [line(CHEAP, True, 0.125) for _ in range(6)] + \
       [line(STRONG, n != 0, 0.375) for n in range(6)]
# by hand: wilson_lower_bound(6, 6) = 6 / (6 + 1.96 ** 2) = 0.6097; (5, 6) 0.4365; (1, 1) 0.2065
STDOUT = ("task   model    successes  trials  lower_bound_95\n"
          "-----  -------  ---------  ------  --------------\n"
          "draft  v/cheap  1          1       0.2065\n"
          "\n"
          "workflow  routes                          successes  trials  lower_bound_95  mean_cost_usd\n"
          "--------  ------------------------------  ---------  ------  --------------  -------------\n"
          "review    draft=v/cheap, check=v/strong   6          6       0.6097          0.125000\n"
          "review    draft=v/strong, check=v/strong  5          6       0.4365          0.375000\n"
          "\nwrote <STATS>\n")


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=TODAY)
    return code, out.getvalue(), err.getvalue()


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


@pytest.fixture
def d(tmp_path):
    common = {"bar": 0.5, "min_samples": 5, "expected_input_tokens": 1000, "expected_output_tokens": 200}
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [dict(common, name="draft"),
                                                               dict(common, name="check")]}), encoding="utf-8")
    (tmp_path / "workflows.json").write_text(json.dumps({"workflows": [
        {"id": "review", "steps": ["draft", "check"], "bar": 0.5, "min_samples": 5}]}), encoding="utf-8")
    write_jsonl(tmp_path / "results.jsonl", ROWS)
    return tmp_path


def calibrate(d, *more, results="results.jsonl", stats="stats.json"):
    return run(["calibrate", "--results", str(d / results), "--stats", str(d / stats), *more])


def with_file(d):
    return ("--workflows", str(d / "workflows.json"))


# --- the option -----------------------------------------------------------------------------------

def test_calibrate_takes_the_workflows_option():
    parser = _build_parser()
    sub = next(a for a in parser._actions if hasattr(a, "choices") and isinstance(a.choices, dict))
    command = sub.choices["calibrate"]
    assert {flag for action in command._actions for flag in action.option_strings} == {
        "-h", "--help", "--results", "--stats", "--outcomes", "--workflows",
        "--take-stale-lock",   # from v1.1008 (row CAL7)
        "--stale-lock-after"}   # from v1.1009 (row CAL7b)
    option = next(a for a in command._actions if "--workflows" in a.option_strings)
    assert (option.default, option.metavar, option.required) == (None, "FILE", False)


# --- run lines into the stats file ----------------------------------------------------------------

def test_run_lines_write_the_stats_calibrate_from_results_saves(d):
    code, out, err = calibrate(d, *with_file(d))
    assert (code, err) == (0, "")
    expected = calibrate_from_results(ROWS, workflows=load_workflows(d / "workflows.json"))
    # from v1.990 (row CAL1) the file calibrate writes also records the results file's sha256 (4.3 v1.990)
    expected.record_results(hashlib.sha256((d / "results.jsonl").read_bytes()).hexdigest())
    expected.save(d / "expected.json")
    assert (d / "stats.json").read_bytes() == (d / "expected.json").read_bytes()
    stats = Stats.load(d / "stats.json")
    assert stats.workflow_runs("review") == {
        (("draft", "v/cheap"), ("check", "v/strong")): (6, 6, 0.75),
        (("draft", "v/strong"), ("check", "v/strong")): (5, 6, 2.25)}
    assert stats.items() == [(("draft", "v/cheap"), (1, 1))]   # a run line adds no trial


def test_select_workflow_reads_what_calibrate_wrote(d):
    assert calibrate(d, *with_file(d))[0] == 0
    code, out, err = run(["select-workflow", "review", "--workflows", str(d / "workflows.json"),
                          "--tasks", str(d / "tasks.json"), "--stats", str(d / "stats.json"), "--json"])
    assert (code, err) == (0, "")
    tasks = load_tasks(d / "tasks.json")
    decision = Router(Registry([]), tasks, Stats.load(d / "stats.json")).select_workflow(
        load_workflows(d / "workflows.json", tasks)["review"])
    got = json.loads(out)
    assert got["chosen"]["routes"] == CHEAP and decision.chosen.routes == (("draft", "v/cheap"), ("check", "v/strong"))
    assert [(c["admitted"], c["reason"]) for c in got["candidates"]] == [(True, None), (False, "below_bar")]


def test_the_output_byte_for_byte(d):
    code, out, err = calibrate(d, *with_file(d))
    assert (code, err) == (0, "")
    assert out == STDOUT.replace("<STATS>", str(d / "stats.json"))


def test_an_existing_files_combinations_are_kept_and_shown_without_the_option(d):
    """Review iter-573 nit 3: a calibrate of trial rows keeps the file's `workflow_runs`."""
    assert calibrate(d, *with_file(d))[0] == 0
    before = Stats.load(d / "stats.json").workflow_runs("review")
    write_jsonl(d / "trials.jsonl", [TRIAL])
    code, out, err = calibrate(d, results="trials.jsonl")
    assert (code, err) == (0, "")
    after = Stats.load(d / "stats.json")
    assert after.workflow_runs("review") == before
    assert after.items() == [(("draft", "v/cheap"), (2, 2))]
    assert "review    draft=v/cheap, check=v/strong   6          6       0.6097          0.125000\n" in out


def test_a_results_file_calibrated_twice_is_refused_and_a_copy_with_a_blank_line_first_counts_its_runs_twice(d):
    # named test_a_results_file_calibrated_twice_counts_its_runs_twice until v1.990 (row CAL1), whose calibrate
    # refuses a results file the stats file records; the record names a file's bytes, not its rows (4.3 v1.990),
    # so a copy with other bytes counts again, as v1.723's second run did; and
    # test_a_results_file_calibrated_twice_is_refused_and_a_copy_with_other_bytes_counts_its_runs_twice until
    # v1.999 (row CAL5), whose calibrate reads the same lines with one more newline at the end as the merged file
    # and a blank line, counting no run again (10 v1.999), so the copy's blank line now comes first
    assert calibrate(d, *with_file(d))[0] == 0
    before = (d / "stats.json").read_bytes()
    code, out, err = calibrate(d, *with_file(d))
    sha = hashlib.sha256((d / "results.jsonl").read_bytes()).hexdigest()
    assert (code, out) == (2, "") and (d / "stats.json").read_bytes() == before
    # row CAL1a (review iter-941 nit 5): the whole line, where it pinned " is merged into " alone
    assert err == (f"error: {d / 'results.jsonl'} is merged into {d / 'stats.json'} already (results sha256 {sha}), "
                   "so calibrating it again would count its trials twice\n")
    (d / "copy.jsonl").write_text("\n" + (d / "results.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    code, out, _ = calibrate(d, *with_file(d), results="copy.jsonl")
    assert code == 0
    assert Stats.load(d / "stats.json").workflow_runs("review") == {
        (("draft", "v/cheap"), ("check", "v/strong")): (12, 12, 1.5),
        (("draft", "v/strong"), ("check", "v/strong")): (10, 12, 4.5)}
    assert "review    draft=v/cheap, check=v/strong   12         12      0.7575          0.125000\n" in out


# six run lines appended after the thirteen rows: four of the cheap combination, three of them correct, and two of the
# strong one, both correct (row CAL5a)
GROWN = [line(CHEAP, n != 0, 0.125) for n in range(4)] + [line(STRONG, True, 0.375) for _ in range(2)]


def test_a_results_file_grown_by_run_lines_merges_the_runs_after_the_merged_prefix_once(d):
    """DESIGN 10 v1.1048 (row CAL5a, review iter-951 note g): v1.999's merged prefix holds for run lines.

    The second run calibrates the six run lines after the first run's thirteen rows alone, so each combination holds
    the runs of the whole file counted once, 9 of 10 at 1.25 and 7 of 8 at 3.0, where a calibrate that took the run
    lines of every row gives 15 of 16 and 12 of 14. By hand: wilson_lower_bound(9, 10) 0.5958, (7, 8) 0.5291.
    """
    results, stats = d / "results.jsonl", d / "stats.json"
    assert calibrate(d, *with_file(d))[0] == 0
    first = results.read_bytes()
    [d1] = Stats.load(stats).results_sha256()
    results.write_bytes(first + "".join(json.dumps(row) + "\n" for row in GROWN).encode("utf-8"))
    code, out, err = calibrate(d, *with_file(d))
    assert (code, err) == (0, "")
    after = Stats.load(stats)
    assert after.workflow_runs("review") == {
        (("draft", "v/cheap"), ("check", "v/strong")): (9, 10, 1.25),
        (("draft", "v/strong"), ("check", "v/strong")): (7, 8, 3.0)}
    whole = calibrate_from_results(ROWS + GROWN, workflows=load_workflows(d / "workflows.json"))
    assert after.workflow_runs("review") == whole.workflow_runs("review")
    assert after.items() == [(("draft", "v/cheap"), (1, 1))]   # the trial row is in lines 1 to 13
    assert after.results_sha256() == (d1, hashlib.sha256(results.read_bytes()).hexdigest())
    (d / "fresh").mkdir()
    write_jsonl(d / "fresh" / "results.jsonl", ROWS + GROWN)
    code, fresh, err = calibrate(d / "fresh", *with_file(d))
    assert (code, err) == (0, "")
    assert out == (fresh.replace(str(d / "fresh" / "stats.json"), str(stats))
                   + f"merged {results} from line 14: lines 1 to 13, its first {len(first)} bytes, are merged "
                   f"already (results sha256 {d1})\n")
    assert "review    draft=v/cheap, check=v/strong   9          10      0.5958          0.125000\n" in out
    assert "review    draft=v/strong, check=v/strong  7          8       0.5291          0.375000\n" in out
    kept, made = (json.loads(x.read_text(encoding="utf-8")) for x in (stats, d / "fresh" / "stats.json"))
    assert kept.pop("results_sha256") == [d1, made.pop("results_sha256")[0]] and kept == made


# --- refusals, in order, each writing nothing -----------------------------------------------------

def refused(d, code, out, err, message, *untouched):
    assert (code, out) == (2, "")
    assert err == f"error: {message}\n"
    for name in ("stats.json",) + untouched:
        assert not (d / name).exists()


def test_a_run_line_without_the_option_is_refused_before_any_row_is_checked(d):
    bad = {"task": "draft", "model": "v/cheap"}   # no correct: a bad trial row, before the run line
    write_jsonl(d / "results.jsonl", [bad, line(CHEAP, True, 0.125)])
    code, out, err = calibrate(d)
    refused(d, code, out, err, "a run line needs --workflows FILE, the workflows its steps are checked "
                               f"against: {line(CHEAP, True, 0.125)!r}")


def test_the_results_file_is_read_before_the_run_line_check(d):
    code, out, err = calibrate(d, results="missing.jsonl")
    assert (code, out) == (2, "") and "missing.jsonl" in err and "run line" not in err


@pytest.mark.parametrize("content, word", [(None, "No such file"), ("{", "workflows.json"),
                                           ('{"workflows": [{"id": "review"}]}', "workflows.json")])
def test_a_bad_workflows_file_names_it(d, content, word):
    path = d / "workflows.json"
    if content is None:
        path.unlink()
    else:
        path.write_text(content, encoding="utf-8")
    code, out, err = calibrate(d, *with_file(d))
    assert (code, out) == (2, "") and err.startswith("error: ") and err.count("\n") == 1
    assert word in err and str(path) in err
    assert not (d / "stats.json").exists()


def test_the_workflows_file_is_read_before_the_rows_are_checked(d):
    write_jsonl(d / "results.jsonl", [{"task": "draft", "model": "v/cheap"}])
    (d / "workflows.json").write_text("{", encoding="utf-8")
    code, out, err = calibrate(d, *with_file(d))
    assert (code, out) == (2, "") and err.startswith(f"error: {d / 'workflows.json'}: not JSON: ")


def test_a_run_line_naming_a_workflow_the_file_lacks_is_the_librarys_line(d):
    other = line(CHEAP, True, 0.125, workflow="other")
    write_jsonl(d / "results.jsonl", [TRIAL, other])
    code, out, err = calibrate(d, *with_file(d))
    refused(d, code, out, err, f"run line names workflow 'other', not one of the workflows: {other!r}")


def test_outcomes_naming_the_workflows_file_is_refused(d):
    write_jsonl(d / "results.jsonl", [dict(TRIAL, item="q1")])
    before = (d / "workflows.json").read_bytes()
    code, out, err = calibrate(d, *with_file(d), "--outcomes", str(d / "workflows.json"))
    refused(d, code, out, err, f"--outcomes {d / 'workflows.json'} names the workflows file")
    assert (d / "workflows.json").read_bytes() == before


def test_outcomes_with_a_run_line_is_refused_before_item_outcomes(d):
    rows = [dict(TRIAL, item="q1"), line(CHEAP, True, 0.125)]
    write_jsonl(d / "results.jsonl", rows)
    code, out, err = calibrate(d, *with_file(d), "--outcomes", str(d / "outcomes.jsonl"))
    refused(d, code, out, err, f"--outcomes keeps one outcome per item, and a run line is a whole run: "
                               f"{rows[1]!r}", "outcomes.jsonl")


@pytest.mark.parametrize("case", ["no option", "workflows file", "run line"])
def test_the_record_check_comes_after_each_check_of_v1_723(d, case):
    """Row CAL1a (review iter-941 nit 3): 10 v1.990's record check comes after each of v1.723's, so a recorded
    results file of run lines is refused in v1.723's words, without --workflows, with --outcomes naming the workflows
    file or with --outcomes at all, and no file is created or changed."""
    assert calibrate(d, *with_file(d))[0] == 0
    sha = hashlib.sha256((d / "results.jsonl").read_bytes()).hexdigest()
    assert Stats.load(d / "stats.json").results_sha256() == (sha,) and "workflow" in ROWS[1]
    before = {p.name: p.read_bytes() for p in d.iterdir()}
    if case == "no option":
        code, out, err = calibrate(d)
        words = f"a run line needs --workflows FILE, the workflows its steps are checked against: {ROWS[1]!r}"
    elif case == "workflows file":
        code, out, err = calibrate(d, *with_file(d), "--outcomes", str(d / "workflows.json"))
        words = f"--outcomes {d / 'workflows.json'} names the workflows file"
    else:
        code, out, err = calibrate(d, *with_file(d), "--outcomes", str(d / "outcomes.jsonl"))
        words = f"--outcomes keeps one outcome per item, and a run line is a whole run: {ROWS[1]!r}"
    assert (code, out, err) == (2, "", f"error: {words}\n")
    assert {p.name: p.read_bytes() for p in d.iterdir()} == before


def test_a_bad_row_comes_before_the_outcomes_checks(d):
    write_jsonl(d / "results.jsonl", [{"task": "draft", "model": "v/cheap"}, line(CHEAP, True, 0.125)])
    code, out, err = calibrate(d, *with_file(d), "--outcomes", str(d / "workflows.json"))
    assert code == 2 and "needs 'correct'" in err


# --- unchanged without a run line -----------------------------------------------------------------

def test_with_no_run_line_the_option_changes_no_byte(d):
    write_jsonl(d / "results.jsonl", [dict(TRIAL, item="q1"), {"task": "check", "model": "v/strong",
                                                                "correct": False, "item": "q2"}])
    plain = calibrate(d, "--outcomes", str(d / "a.jsonl"), stats="a.json")
    given = calibrate(d, *with_file(d), "--outcomes", str(d / "b.jsonl"), stats="b.json")
    assert plain[0] == given[0] == 0
    assert given[1] == plain[1].replace("a.json", "b.json") and given[2] == plain[2] == ""
    assert (d / "a.json").read_bytes() == (d / "b.json").read_bytes()
    assert (d / "a.jsonl").read_bytes() == (d / "b.jsonl").read_bytes()
    assert "workflow_runs" not in (d / "b.json").read_text(encoding="utf-8")
    assert "\nworkflow  " not in given[1]


# --- Stats.workflow_ids ---------------------------------------------------------------------------

def test_workflow_ids_are_sorted_and_empty_without_a_combination(tmp_path):
    stats = Stats()
    assert stats.workflow_ids() == []
    stats.add_workflow_runs("b", (("x", "v/a"), ("y", "v/a")), 1, 1, 0.5)
    stats.add_workflow_runs("a", (("x", "v/a"), ("y", "v/a")), 0, 1, 0.5)
    stats.add_workflow_runs("b", (("x", "v/b"), ("y", "v/a")), 1, 1, 0.5)
    assert stats.workflow_ids() == ["a", "b"]
    assert Stats().merge(stats).workflow_ids() == ["a", "b"]
    stats.save(tmp_path / "s.json")
    assert Stats.load(tmp_path / "s.json").workflow_ids() == ["a", "b"]
    plain = Stats()
    plain.add("x", "v/a", 1, 1)
    assert plain.workflow_ids() == []


def test_design_and_changelog_state_v1_723():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    ten = design[design.index("\n## 10. CLI "):design.index("\n## 11. ")]
    for opening in ("\n  - v1.723 `calibrate ... [--workflows FILE]` (row CHAIN1f, the second part of row "
                    "CHAIN1d, 4.8 v1.723): ", "\n  - v1.723 order of checks, ", "\n  - v1.723 output: ",
                    "\n  - v1.723 unchanged: ", "\n  - v1.723 tests (tests/test_calibrate_workflows.py): "):
        assert ten.count(opening) == 1
    four = design[design.index("\n### 4.8 "):design.index("\n## 5. ")]
    assert four.count("\n- v1.723 calibration on whole runs (row CHAIN1f, the second part of row CHAIN1d): ") == 1
    assert "\n  - `Stats.workflow_ids() -> list[str]`: " in four
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    assert sum(line.startswith("- v1.723 (2026-11-29): spec, code and tests (4.8, 10, row CHAIN1f, the second "
                               "part of row CHAIN1d). ") for line in changelog) == 1
