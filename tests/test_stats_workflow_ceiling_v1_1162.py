"""DESIGN 4.3 v1.1162 (row STCNT2, 4.3 v1.1161's Not in this version item, review iter-1158 must-fix 1):
`Stats.add_workflow_runs`, and so `Stats.load` and `Stats.merge`, refuse run counts that would leave a workflow's
combination at 1 or more successes with a `trials` above `_MAX_TRIALS`, the counts `wilson_lower_bound` refuses,
naming the workflow and its routes (and `.load` the file and the row), as `Stats.add` refuses such a key from v1.1161,
where such a file loaded and `select-workflow` over it named none of them. Committed ahead of the code (v1.1162 red
commit).
"""

import contextlib
import inspect
import io
import json
from math import isqrt
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats, load_tasks, load_workflows, main, wilson_lower_bound
from model_routing import stats as stats_module
from model_routing.stats import workflow_candidates

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
EDGE = 2 ** 1024 - 2 ** 970  # the least int that float() refuses, written apart from the code
M = isqrt((EDGE - 1) // 4)  # the largest n whose 4 * n * n a float holds: _MAX_TRIALS, by a check apart from it
BIG = 10 ** 400
HUGE = 10 ** 5000  # more digits than the interpreter's limit for integer string conversion
REPR_RAISED = "a value of type int whose repr raised"
TASK, MODEL = "faithfulness_judge", "anthropic/claude-haiku-5.5"
ROUTES = [("draft", "a/x"), ("check", "a/y")]
PAIRS = (("draft", "a/x"), ("check", "a/y"))  # the tuple of pairs the combination is held under (4.8 v1.710)
FILE_ROUTES = [{"step": "draft", "route": "a/x"}, {"step": "check", "route": "a/y"}]
MARK = "(4.3 v1.1162; restated at v1.1162)"
CLAUSE = ("v1.1162, spec, code and tests: `Stats.add_workflow_runs`, `Stats.load` and `Stats.merge` refuse run counts "
          "that would leave a workflow's combination at 1 or more successes with a `trials` above `_MAX_TRIALS`, "
          "naming the workflow and its routes, and `.load` the file and the row, where `select-workflow` over such a "
          "file named none of them (row STCNT2)")
LINE = ("- v1.1162 (2026-12-29): spec, code and tests (4.3, row STCNT2). `Stats.add_workflow_runs`, `Stats.load` and "
        "`Stats.merge` refuse run counts that would leave a combination at 1 or more successes with a `trials` above "
        "`_MAX_TRIALS`, the counts `wilson_lower_bound` refuses, naming the workflow and its routes, and `.load` the "
        "file and the row, so `select-workflow` over such a file names them and `calibrate` saves nothing.")


def words(trials, successes, workflow="review", routes=PAIRS):
    """The block's Messages item, written apart from the code."""
    return (f"trials would be {trials} on workflow {workflow!r} on {routes!r} at successes={successes}, too large "
            "for the bound's floating-point arithmetic")


def key_words(trials, successes):
    """4.3 v1.1161's message for a key, which `.merge` names ahead of a combination."""
    return (f"trials would be {trials} on {MODEL!r} on {TASK!r} at successes={successes}, too large for the bound's "
            "floating-point arithmetic")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _refused(call, text):
    with pytest.raises(ValueError) as info:
        call()
    assert type(info.value) is ValueError and str(info.value) == text
    return info


def _run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def _runs(stats, workflow="review"):
    return stats.workflow_runs(workflow)


def test_the_ceiling_is_v1_1158s():
    assert stats_module._MAX_TRIALS == M and len(str(M)) == 154


@pytest.mark.parametrize("successes", [1, M // 2, M], ids=["1", "half", "all"])
def test_runs_at_the_ceiling_are_taken(successes):
    stats = Stats()
    stats.add_workflow_runs("review", ROUTES, successes, M, 2.5)
    assert _runs(stats) == {PAIRS: (successes, M, 2.5)}
    assert wilson_lower_bound(successes, M) >= 0.0  # a combination the bound computes on


@pytest.mark.parametrize("successes, trials", [(1, M + 1), ((M + 1) // 2, M + 1), (M + 1, M + 1), (1, BIG),
                                               (BIG, BIG)],
                         ids=["1-of-M+1", "half-of-M+1", "all-of-M+1", "1-of-10**400", "all-of-10**400"])
def test_runs_above_the_ceiling_are_refused_in_the_blocks_words_and_add_nothing(successes, trials):
    stats = Stats()
    _refused(lambda: stats.add_workflow_runs("review", ROUTES, successes, trials, 1.0), words(trials, successes))
    assert _runs(stats) == {} and stats.workflow_ids() == []
    with pytest.raises(ValueError, match="^trials is too large for the bound's floating-point arithmetic, got "):
        wilson_lower_bound(successes, trials)  # the counts the bound refuses


@pytest.mark.parametrize("trials", [M + 1, BIG, HUGE], ids=["M+1", "10**400", "10**5000"])
def test_0_successes_are_taken_at_any_trials(trials):
    stats = Stats()
    stats.add_workflow_runs("review", ROUTES, 0, trials, 1.0)
    assert _runs(stats) == {PAIRS: (0, trials, 1.0)} and wilson_lower_bound(0, trials) == 0.0


def test_the_message_names_the_combination():
    routes = [("plan", "openai/gpt-6-luna"), ("write", "a/y"), ("grade", "a/z")]
    held = (("plan", "openai/gpt-6-luna"), ("write", "a/y"), ("grade", "a/z"))
    _refused(lambda: Stats().add_workflow_runs("triage", routes, 3, BIG, 0.5), words(BIG, 3, "triage", held))
    assert words(BIG, 3, "triage", held).startswith(
        "trials would be " + str(BIG) + " on workflow 'triage' on (('plan', 'openai/gpt-6-luna'), ('write', 'a/y'), "
        "('grade', 'a/z')) at successes=3, ")


@pytest.mark.parametrize("held, added, total", [((1, M), (0, 1), (1, M + 1)), ((0, BIG), (1, 1), (1, BIG + 1)),
                                                ((1, M), (1, M), (2, 2 * M))],
                         ids=["0-of-1-onto-1-of-M", "1-of-1-onto-0-of-10**400", "M-onto-M"])
def test_a_sum_above_the_ceiling_is_refused_naming_the_sum_and_adds_nothing(held, added, total):
    stats = Stats()
    stats.add_workflow_runs("review", ROUTES, *held, 0.75)
    _refused(lambda: stats.add_workflow_runs("review", ROUTES, *added, 0.25), words(total[1], total[0]))
    assert _runs(stats) == {PAIRS: (*held, 0.75)}


def test_a_sum_at_the_ceiling_is_taken():
    stats = Stats()
    stats.add_workflow_runs("review", ROUTES, 1, M - 1, 0.5)
    stats.add_workflow_runs("review", ROUTES, 0, 1, 0.25)
    assert _runs(stats) == {PAIRS: (1, M, 0.75)}


def test_another_combination_is_its_own_sum():
    stats = Stats()
    stats.add_workflow_runs("review", ROUTES, 1, M, 0.5)
    stats.add_workflow_runs("review", [("draft", "a/y"), ("check", "a/y")], 1, M, 0.5)
    stats.add_workflow_runs("other", ROUTES, 1, M, 0.5)
    assert len(_runs(stats)) == 2 and _runs(stats, "other") == {PAIRS: (1, M, 0.5)}


def test_the_ceiling_message_past_the_digit_limit_is_shown_by_shown():
    _refused(lambda: Stats().add_workflow_runs("review", ROUTES, 1, HUGE, 1.0), words(REPR_RAISED, 1))
    _refused(lambda: Stats().add_workflow_runs("review", ROUTES, HUGE, HUGE, 1.0), words(REPR_RAISED, REPR_RAISED))


def test_a_call_v1_1161_refused_keeps_its_words():
    for call in (lambda t: Stats().add_workflow_runs("review", ROUTES[:1], 1, t, 1.0),
                 lambda t: Stats().add_workflow_runs("review", ROUTES, t, 1.5, 1.0),
                 lambda t: Stats().add_workflow_runs("review", ROUTES, t + 1, t, 1.0),
                 lambda t: Stats().add_workflow_runs("review", ROUTES, 1, t, -1.0),
                 lambda t: Stats().add_workflow_runs("review", ROUTES, 1, t, True),
                 lambda t: Stats().add_workflow_runs("", ROUTES, 1, t, 1.0)):
        with pytest.raises(ValueError) as small:
            call(3)
        with pytest.raises(ValueError) as big:
            call(BIG)
        assert "too large" not in str(big.value)
        assert str(big.value) == str(small.value).replace("successes=4", f"successes={BIG + 1}").replace(
            "successes=3", f"successes={BIG}").replace("trials=3", f"trials={BIG}")
    # the summed-cost check comes first too
    stats = Stats()
    stats.add_workflow_runs("review", ROUTES, 1, 3, 1e308)
    _refused(lambda: stats.add_workflow_runs("review", ROUTES, 1, BIG, 1e308),
             f"cost_usd 1e+308 would take the summed cost of workflow 'review' on {PAIRS!r} past the largest float")
    assert _runs(stats) == {PAIRS: (1, 3, 1e308)}


def _write(path, rows=(), runs=None, **more):
    body = {"stats": list(rows)}
    if runs is not None:
        body["workflow_runs"] = runs
    path.write_text(json.dumps(dict(body, **more)), encoding="utf-8")
    return path


def _run_row(successes, trials, cost=1.0, workflow="review", routes=FILE_ROUTES):
    return {"workflow": workflow, "routes": routes, "successes": successes, "trials": trials, "cost_usd": cost}


def _key_row(successes, trials):
    return {"task": TASK, "model": MODEL, "successes": successes, "trials": trials}


def test_load_refuses_the_row_naming_the_file_the_combination_and_the_row(tmp_path):
    row = _run_row(1, BIG)
    path = _write(tmp_path / "stats.json", [_key_row(40, 50)], [_run_row(3, 4, workflow="other"), row])
    _refused(lambda: Stats.load(path), f"{path}: {words(BIG, 1)}: {row!r}")


def test_load_refuses_the_row_whose_sum_with_an_earlier_row_is_above_it(tmp_path):
    first, second = _run_row(1, M), _run_row(0, 1, 0.0)
    path = _write(tmp_path / "stats.json", runs=[first, second])
    _refused(lambda: Stats.load(path), f"{path}: {words(M + 1, 1)}: {second!r}")
    assert _runs(Stats.load(_write(tmp_path / "one.json", runs=[first]))) == {PAIRS: (1, M, 1.0)}


def test_load_refuses_it_ahead_of_a_later_bad_row_and_the_lists_after_the_rows(tmp_path):
    row = _run_row(1, BIG)
    later = {"workflow": "review"}
    path = _write(tmp_path / "stats.json", runs=[row, later], results_sha256="not a list", results_items=7)
    _refused(lambda: Stats.load(path), f"{path}: {words(BIG, 1)}: {row!r}")
    alone = _write(tmp_path / "later.json", runs=[_run_row(1, 3), later])
    with pytest.raises(ValueError, match="a workflow_runs row holds exactly "):
        Stats.load(alone)  # the later row's refusal, v1.1161's, where the earlier row is within the ceiling


def test_load_refuses_a_bad_stats_row_first(tmp_path):
    path = _write(tmp_path / "stats.json", [{"task": TASK, "model": MODEL, "successes": 1}], [_run_row(1, BIG)])
    with pytest.raises(ValueError, match="stats row missing 'trials'"):
        Stats.load(path)


def test_load_takes_0_successes_at_any_trials(tmp_path):
    path = _write(tmp_path / "stats.json", runs=[_run_row(0, BIG)])
    assert _runs(Stats.load(path)) == {PAIRS: (0, BIG, 1.0)}


def test_merge_refuses_a_sum_above_it_naming_the_combination_and_leaves_both_sides():
    one, other = Stats(), Stats()
    one.add_workflow_runs("review", ROUTES, 1, M, 0.5)
    other.add(TASK, MODEL, 1, 2)
    other.add_workflow_runs("other", ROUTES, 1, 2, 0.5)
    other.add_workflow_runs("review", ROUTES, 1, M, 0.5)
    _refused(lambda: one.merge(other), words(2 * M, 2))
    assert _runs(one) == {PAIRS: (1, M, 0.5)} and _runs(other) == {PAIRS: (1, M, 0.5)}
    assert _runs(one.merge(Stats())) == {PAIRS: (1, M, 0.5)}


def test_merge_names_a_key_of_the_other_ahead_of_its_combination():
    one, other = Stats(), Stats()
    for stats in (one, other):
        stats.add(TASK, MODEL, 1, M)
        stats.add_workflow_runs("review", ROUTES, 1, M, 0.5)
    _refused(lambda: one.merge(other), key_words(2 * M, 2))


@pytest.fixture
def files(tmp_path):
    common = {"bar": 0.5, "min_samples": 5, "expected_input_tokens": 1000, "expected_output_tokens": 200}
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [dict(common, name="draft"),
                                                               dict(common, name="check")]}), encoding="utf-8")
    (tmp_path / "workflows.json").write_text(json.dumps({"workflows": [
        {"id": "review", "steps": ["draft", "check"], "bar": 0.5, "min_samples": 5}]}), encoding="utf-8")
    return tmp_path


def test_select_workflow_names_the_file_the_combination_and_the_row(files):
    row = _run_row(1, BIG)
    path = _write(files / "stats.json", runs=[row])
    code, out, err = _run(["select-workflow", "review", "--workflows", str(files / "workflows.json"), "--tasks",
                           str(files / "tasks.json"), "--stats", str(path)])
    assert (code, out) == (2, "") and err == f"error: {path}: {words(BIG, 1)}: {row!r}\n"


def test_workflow_candidates_never_meet_such_a_combination(files):
    workflow = load_workflows(files / "workflows.json", load_tasks(files / "tasks.json"))["review"]
    stats = Stats()
    stats.add_workflow_runs("review", ROUTES, 1, M, 0.5)
    [candidate] = workflow_candidates(workflow, stats)
    assert (candidate.successes, candidate.trials) == (1, M) and candidate.quality_lb == wilson_lower_bound(1, M)


def test_calibrate_refuses_a_sum_above_it_and_keeps_the_stats_file(files):
    stats = Stats()
    stats.add_workflow_runs("review", ROUTES, 1, M, 0.5)
    path = files / "stats.json"
    stats.save(path)
    before = path.read_bytes()
    results = files / "results.jsonl"
    results.write_text(json.dumps({"workflow": "review", "routes": FILE_ROUTES, "correct": True, "cost_usd": 0.25})
                       + "\n", encoding="ascii")
    names = sorted(p.name for p in files.iterdir())
    code, out, err = _run(["calibrate", "--results", str(results), "--stats", str(path), "--workflows",
                           str(files / "workflows.json")])
    assert (code, out) == (2, "") and err == "error: " + words(M + 1, 2) + "\n"
    assert path.read_bytes() == before and sorted(p.name for p in files.iterdir()) == names


def test_the_code():
    runs = inspect.getsource(stats_module.Stats.add_workflow_runs)
    assert runs.count("if s and t > _MAX_TRIALS:  # DESIGN 4.3 v1.1162") == 1
    assert runs.index("if not isfinite(total):") < runs.index("if s and t > _MAX_TRIALS:") < runs.index(
        "self._workflows[key] = ")
    assert "{_shown(t)}" in runs and "{_shown(s)}" in runs
    assert "From v1.1162" in stats_module.Stats.add_workflow_runs.__doc__
    for doc in (stats_module.Stats.load.__doc__, stats_module.Stats.merge.__doc__):
        assert "From v1.1162 a" in doc and "(DESIGN 4.3 v1.1162)" in doc
        assert "From v1.1161 a" in doc and "(DESIGN 4.3 v1.1161)" in doc  # v1.1161's words kept


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1162 a workflow combination's run counts within the "
                                                         "bound's ceiling (row STCNT2, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1161s_and_v1_1163s_follows_it():
    # named test_the_block_ends_4_3_after_v1_1161s until v1.1163 (row STCNT3), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_stats_trials_ceiling_v1_1161.py): ")
    assert lines[end].startswith("- v1.1163 a count past the interpreter's digit limit named when it is saved "
                                 "(row STCNT3, ")  # from v1.1163 (row STCNT3)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - Commands", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_stats_workflow_ceiling_v1_1162.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_the_rule_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("`Stats().add_workflow_runs('review', [('draft', 'a/x'), ('check', 'a/y')], 1, 10**400, 1.0)`",
                 "`(1, _MAX_TRIALS + 1)` were held",
                 "`(0, 1)` added to a combination at `(1, _MAX_TRIALS)` and `(1, 1)` added to one at `(0, 10**400)`",
                 "`error: trials is too large for the bound's floating-point arithmetic, got ` and the 401 digits",
                 "naming neither the file, the workflow, its routes nor the row", "`(2, 2 * _MAX_TRIALS)`",
                 "saved the file with that combination at `(2, _MAX_TRIALS + 1)` and the results file's sha256 recorded",
                 "printed its task table, empty but for its two header lines",
                 "where v1.1161 saved the sum and the results file's sha256, printed its task table and then exited 2",
                 "`successes and trials > _MAX_TRIALS`", "At 0 successes any `trials` is taken",
                 "and so is a combination at the ceiling itself", "alone or summed with earlier rows of it",
                 "A combination is the workflow and its routes", "(review iter-573 should-fix 2)",
                 "`ValueError: trials would be <T> on workflow '<workflow>' on <routes> at successes=<S>, too large "
                 "for the bound's floating-point arithmetic`",
                 "`on workflow 'review' on (('draft', 'a/x'), ('check', 'a/y')) at successes=1, `",
                 "`<path>: <message>: <row>`", "at most 4,300 digits (4.8 v1.1137)",
                 "`error: FILE: trials would be `", "exit 2 and nothing on stdout", "the stats file keeping its bytes",
                 "a key of the other's above the ceiling (4.3 v1.1161) is named ahead of its combinations",
                 "about `6.7 * 10**153` runs", "`model_routing.__all__` keeps its 93 names", "(row STCNT3, which takes "
                 "both", "tests/test_stats_workflow_ceiling_v1_1162.py", "`from v1.1162 (row STCNT2)`",
                 "review iter-1158 must-fix 1"):
        assert text.count(item) >= 1, item
    assert len(str(BIG)) == 401
    with pytest.raises(ValueError) as info:
        Stats().add_workflow_runs("review", ROUTES, 1, BIG, 1.0)
    template = str(info.value).replace(str(BIG), "<T>", 1).replace("'review'", "'<workflow>'", 1).replace(
        repr(PAIRS), "<routes>", 1).replace("successes=1,", "successes=<S>,", 1)
    assert "`ValueError: " + template + "`" in text


def test_the_restated_item_gains_its_clause():
    lines = _lines()
    [not_in] = [x for x in lines if x.startswith("  - Not in this version: `Stats.add_workflow_runs` and a stats "
                                                 "file's `workflow_runs` rows (4.8 v1.710) take a ")]
    assert not_in.count("naming no combination (row STCNT2, review iter-1158 must-fix 1), changed from v1.1162: "
                        "`add_workflow_runs`, and so `.load` and `.merge`, refuse such run counts naming the workflow "
                        "and its routes " + MARK + ". And a key at 0 successes ") == 1
    assert "\n".join(lines).count(MARK) == 2  # the item and this block's Restated in place item


def test_the_changelog_holds_v1_1162_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1162_and_the_status_line_leads_with_it until v1.1163 (row STCNT3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1162_and_its_clause_comes_second_in_the_status_line until v1.1166 (row CALTOK1),
    # whose clause made v1.1162's the line's last, and
    # test_the_changelog_holds_v1_1162_and_its_clause_ends_the_status_line until v1.1167 (row DELOVF1),
    # whose clause pushed v1.1162's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-43] == LINE
    assert line[-44].startswith("- v1.1161 (2026-12-29): ")
    assert line[-42].startswith("- v1.1163 (2026-12-29): ")  # from v1.1163 (row STCNT3)
    assert line[-41].startswith("- v1.1164 (2026-12-29): ")  # from v1.1164 (row STTOK1)
    assert line[-40].startswith("- v1.1165 (2026-12-29): ")  # from v1.1165 (row STTOK2)
    assert line[-39].startswith("- v1.1166 (2026-12-29): ")  # from v1.1166 (row CALTOK1)
    assert line[-38].startswith("- v1.1167 (2026-12-29): ")  # from v1.1167 (row DELOVF1)
    assert line[-37].startswith("- v1.1168 (2026-12-29): ")  # from v1.1168 (row BRFST1)
    assert line[-36].startswith("- v1.1169 (2026-12-29): ")  # from v1.1169 (row PRTDIG1)
    assert line[-35].startswith("- v1.1170 (2026-12-30): ")  # from v1.1170 (row WFOVF1)
    assert line[-34].startswith("- v1.1171 (2026-12-30): ")  # from v1.1171 (row PROCOVF1)
    assert line[-33].startswith("- v1.1172 (2026-12-30): ")  # from v1.1172 (row DELOVF2)
    assert line[-32].startswith("- v1.1173 (2026-12-30): ")  # from v1.1173 (row DELOVF3)
    assert line[-31].startswith("- v1.1174 (2026-12-30): ")  # from v1.1174 (row DELOVF4)
    assert line[-30].startswith("- v1.1175 (2026-12-30): ")  # from v1.1175 (row PAIRC1)
    assert line[-29].startswith("- v1.1176 (2026-12-30): ")  # from v1.1176 (row EST2)
    assert line[-28].startswith("- v1.1177 (2026-12-30): ")  # from v1.1177 (row OVF1)
    assert line[-27].startswith("- v1.1178 (2026-12-30): ")  # from v1.1178 (row SHOWN2)
    assert line[-26].startswith("- v1.1179 (2026-12-31): ")  # from v1.1179 (row SHOWN3)
    assert line[-25].startswith("- v1.1180 (2026-12-31): ")  # from v1.1180 (row SHOWN4)
    assert line[-24].startswith("- v1.1181 (2026-12-31): ")  # from v1.1181 (row SHOWN11)
    assert line[-23].startswith("- v1.1182 (2026-12-31): ")  # from v1.1182 (row SHOWN12)
    assert line[-22].startswith("- v1.1183 (2026-12-31): ")  # from v1.1183 (row SHOWN13)
    assert line[-21].startswith("- v1.1184 (2026-12-31): ")  # from v1.1184 (row RW3)
    assert line[-20].startswith("- v1.1185 (2026-12-31): ")  # from v1.1185 (row COMPTOK1)
    assert line[-19].startswith("- v1.1186 (2026-12-31): ")  # from v1.1186 (row PAIRTOK1)
    assert line[-18].startswith("- v1.1187 (2026-12-31): ")  # from v1.1187 (row COMPTOK2)
    assert line[-17].startswith("- v1.1188 (2027-01-01): ")  # from v1.1188 (row PAIRTOK4)
    assert line[-16].startswith("- v1.1189 (2027-01-01): ")  # from v1.1189 (row PROV1)
    assert line[-15].startswith("- v1.1190 (2027-01-01): ")  # from v1.1190 (row IDX1)
    assert line[-14].startswith("- v1.1191 (2027-01-01): ")  # from v1.1191 (row IDX2)
    assert line[-13].startswith("- v1.1192 (2027-01-01): ")  # from v1.1192 (row IDX3)
    assert line[-12].startswith("- v1.1193 (2027-01-01): ")  # from v1.1193 (row REG2)
    assert line[-11].startswith("- v1.1194 (2027-01-01): ")  # from v1.1194 (row EXCL2)
    assert line[-10].startswith("- v1.1195 (2027-01-01): ")  # from v1.1195 (row RL1)
    assert line[-9].startswith("- v1.1196 (2027-01-01): ")  # from v1.1196 (row WFSTEP1)
    assert line[-8].startswith("- v1.1197 (2027-01-01): ")  # from v1.1197 (row PROMEX1)
    assert line[-7].startswith("- v1.1198 (2027-01-02): ")  # from v1.1198 (row PROMCOMB1)
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")  # from v1.1199 (row RL2)
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1162 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row STCNT3); v1.1162, " not in status and CLAUSE not in status  # from v1.1167 (row DELOVF1), whose clause pushed v1.1162's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row DELEV1)" not in status and "; v1.1157, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1158, " not in status and "(row WIL1)" not in status  # from v1.1163 (row STCNT3)
    assert "; v1.1159, " not in status and "(row OUTC2)" not in status  # from v1.1164 (row STTOK1)
    assert "; v1.1160, " not in status and "(row EVTOK1)" not in status  # from v1.1165 (row STTOK2)
    assert "; v1.1161, " not in status and "(row STCNT1)" not in status  # from v1.1166 (row CALTOK1)
    assert "; v1.1162, " not in status and "(row STCNT2)" not in status  # from v1.1167 (row DELOVF1)
    assert "; v1.1163, " not in status and "(row STCNT3)" not in status  # from v1.1168 (row BRFST1)
    assert "; v1.1164, " not in status and "(row STTOK1)" not in status  # from v1.1169 (row PRTDIG1)
    assert "; v1.1165, " not in status and "(row STTOK2)" not in status  # from v1.1170 (row WFOVF1)
    assert "; v1.1166, " not in status and "(row CALTOK1)" not in status  # from v1.1171 (row PROCOVF1)
    assert "; v1.1167, " not in status and "(row DELOVF1)" not in status  # from v1.1172 (row DELOVF2)
    assert "; v1.1168, " not in status and "(row BRFST1)" not in status  # from v1.1173 (row DELOVF3)
    assert "; v1.1169, " not in status and "(row PRTDIG1)" not in status  # from v1.1174 (row DELOVF4)
    assert "; v1.1170, " not in status and "(row WFOVF1)" not in status  # from v1.1175 (row PAIRC1)
    assert "; v1.1171, " not in status and "(row PROCOVF1)" not in status  # from v1.1176 (row EST2)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
    assert "; v1.1182, " not in status and "(row SHOWN12)" not in status  # from v1.1187 (row COMPTOK2)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
    assert "; v1.1185, " not in status and "(row COMPTOK1)" not in status  # from v1.1190 (row IDX1)
    assert "; v1.1186, " not in status and "(row PAIRTOK1)" not in status  # from v1.1191 (row IDX2)
    assert "; v1.1187, " not in status and "(row COMPTOK2)" not in status  # from v1.1192 (row IDX3)
    assert "; v1.1188, " not in status and "(row PAIRTOK4)" not in status  # from v1.1193 (row REG2)
    assert "; v1.1189, " not in status and "(row PROV1)" not in status  # from v1.1194 (row EXCL2)
    assert "; v1.1190, " not in status and "(row IDX1)" not in status  # from v1.1195 (row RL1)
    assert "; v1.1191, " not in status and "(row IDX2)" not in status  # from v1.1196 (row WFSTEP1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
