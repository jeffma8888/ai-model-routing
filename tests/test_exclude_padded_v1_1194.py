"""DESIGN 5.2 v1.1194 (row EXCL2, SCOUT iter 1120 probe; rule 1, v1.1091, 4.1 v1.1193, v1.1100 and 7 v1.742): an
``exclude_models`` item with white space at either end is refused naming it, in v1.1091's words with 4.1 v1.1100's
added, through ``select``, ``select_pair``, ``select_workflow``, ``decide_delegation``, ``Executor.call``,
``.call_pair`` and ``.call_workflow``, and so ``model-routing select-workflow --exclude``, where to v1.1193 it was
matched as given, excluded no registry model, and the model it meant was routed, called and recorded. An item that names no
registry model is still taken. Committed ahead of the code (v1.1194 red commit).
"""

import contextlib
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Router, Stats
from model_routing import router as router_module
from model_routing.cli import main

import test_router_exclude_v1_1091 as v1091
from test_readme import package_lines

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WORDS = "exclude_models must be an iterable of non-empty strings, not a str or bytes, got "
PADDED = ", with white space at either end"
CHEAP, STRONG = v1091.CHEAP, v1091.STRONG
MESSAGES = v1091.MESSAGES
MARK = "restated at v1.1194, row EXCL2"
LEAD = "- v1.1194 an `exclude_models` item with no white space at either end (row EXCL2, "
ADDED_V1_1194 = 5  # the lines v1.1194's code adds to model_routing/*.py, all in router.py


class Name(str):
    pass


BAD = [" fiction/cheap", "fiction/cheap ", " fiction/cheap ", "fiction/cheap\t", "\tfiction/cheap", "fiction/cheap\n",
       "\u00a0fiction/cheap", "fiction/cheap\u3000", " ", "\t", " fiction/strong", "fiction/nope "]
BAD_IDS = ["leading", "trailing", "both", "trailing-tab", "leading-tab", "trailing-newline", "leading-nbsp",
           "trailing-ideographic", "space", "tab", "strong-leading", "unknown-trailing"]
# items the rule takes, each with the primary select gives on v1.1091's router (cheap leads unless excluded)
GOOD = [(CHEAP, STRONG), ("fiction/nope", CHEAP), ("fiction/ cheap", CHEAP), ("Fiction/Cheap", CHEAP),
        ("\u200bfiction/cheap", CHEAP), ("fiction/cheap\ufeff", CHEAP), (Name(CHEAP), STRONG)]
GOOD_IDS = ["exact", "unknown", "inner-space", "other-case", "zero-width-space", "bom", "str-subclass"]


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _words(value, item):
    return WORDS + repr(value) + ", which holds " + repr(item) + PADDED


def _refused(call):
    with pytest.raises(ValueError) as excinfo:
        call()
    return str(excinfo.value)


def _decide(router, exclude_models):
    return router.decide_delegation("judge", STRONG, exclude_models=exclude_models, context_tokens=100,
                                    brief_tokens=10, result_tokens=10)


# --- each padded item refused, at every entry point -----------------------------------------------------------

@pytest.mark.parametrize("item", BAD, ids=BAD_IDS)
def test_select_refuses_a_padded_item(item):
    assert _refused(lambda: v1091._router().select("judge", exclude_models=[item])) == _words([item], item)


@pytest.mark.parametrize("item", BAD, ids=BAD_IDS)
def test_select_pair_refuses_a_padded_item(item):
    router = v1091._router()
    assert _refused(lambda: router.select_pair("judge", [CHEAP, STRONG], [STRONG], exclude_models=(item,))) == \
        _words((item,), item)


@pytest.mark.parametrize("item", BAD, ids=BAD_IDS)
def test_select_workflow_refuses_a_padded_item(item):
    router = v1091._router()
    assert _refused(lambda: router.select_workflow(v1091.WORKFLOW, exclude_models=[item])) == _words([item], item)


@pytest.mark.parametrize("item", BAD, ids=BAD_IDS)
def test_decide_delegation_refuses_a_padded_item(item):
    assert _refused(lambda: _decide(v1091._router(), [item])) == _words([item], item)


@pytest.mark.parametrize("item", BAD, ids=BAD_IDS)
def test_call_refuses_a_padded_item_with_no_provider_call_id_or_record(item):
    ex, calls, monitor, ids = v1091._executor()
    assert _refused(lambda: ex.call("judge", MESSAGES, exclude_models=[item])) == _words([item], item)
    assert calls == [] and monitor.records == [] and ids == []


@pytest.mark.parametrize("item", BAD, ids=BAD_IDS)
def test_call_pair_refuses_a_padded_item_with_no_harness_call_id_or_record(item):
    ex, calls, monitor, ids = v1091._executor()
    runs = []
    assert _refused(lambda: ex.call_pair("judge", [CHEAP, STRONG], [STRONG], MESSAGES, v1091._harness(runs),
                                         exclude_models=[item])) == _words([item], item)
    assert runs == [] and calls == [] and monitor.records == [] and ids == []


@pytest.mark.parametrize("item", BAD, ids=BAD_IDS)
def test_call_workflow_refuses_a_padded_item_with_no_provider_call_id_or_record(item):
    router = v1091._router()
    decision = router.select_workflow(v1091.WORKFLOW)
    ex, calls, monitor, ids = v1091._executor(router)
    assert _refused(lambda: ex.call_workflow(decision, {"judge": MESSAGES, "draft": MESSAGES},
                                             exclude_models=[item])) == _words([item], item)
    assert calls == [] and monitor.records == [] and ids == []


# --- the probe's unpadded item still excludes, at every entry point -------------------------------------------

def test_the_unpadded_item_excludes_the_model_at_every_entry_point():
    router = v1091._router()
    assert router.select("judge").primary == CHEAP  # the probe's baseline: cheap leads when nothing is excluded
    assert router.select("judge", exclude_models=[CHEAP]).primary == STRONG
    assert router.select_pair("judge", [CHEAP, STRONG], [STRONG], exclude_models=[CHEAP]).primary == f"{STRONG}+{STRONG}"
    assert router.select_workflow(v1091.WORKFLOW, exclude_models=[CHEAP]).chosen.routes == (("judge", STRONG),
                                                                                            ("draft", STRONG))
    assert _decide(router, [CHEAP]).model == STRONG
    ex, calls, _, _ = v1091._executor(router)
    assert ex.call("judge", MESSAGES, exclude_models=[CHEAP]).model == STRONG and calls == [STRONG]
    runs = []
    ex.call_pair("judge", [CHEAP, STRONG], [STRONG], MESSAGES, v1091._harness(runs), exclude_models=[CHEAP])
    assert runs == [(STRONG, STRONG)]
    decision = router.select_workflow(v1091.WORKFLOW, exclude_models=[CHEAP])  # review iter-1197 should-fix 1
    ex, calls, _, _ = v1091._executor(router)
    run = ex.call_workflow(decision, {"judge": MESSAGES, "draft": MESSAGES}, exclude_models=[CHEAP])
    assert run.routes == (("judge", STRONG), ("draft", STRONG)) and calls == [STRONG, STRONG]


# --- what the rule takes --------------------------------------------------------------------------------------

@pytest.mark.parametrize("item,primary", GOOD, ids=GOOD_IDS)
def test_the_items_the_rule_takes_are_matched_as_given(item, primary):
    assert v1091._router().select("judge", exclude_models=[item]).primary == primary


def test_an_id_no_registry_model_holds_is_still_taken_through_the_executor():
    ex, calls, _, _ = v1091._executor()
    assert ex.call("judge", MESSAGES, exclude_models=["fiction/nope", "nope/x"]).model == CHEAP and calls == [CHEAP]


def test_a_str_subclass_is_taken_as_given_and_a_padded_one_refused():
    item = Name(" fiction/cheap")
    assert _refused(lambda: v1091._router().select("judge", exclude_models=[item])) == _words([item], item)


# --- a padded step route stats holds, the one route that may have the form (review iter-1197 must-fix 1) ------

STEP = "ext/tool "


def test_a_padded_step_route_is_refused_by_stats_and_an_item_naming_it_is_refused():
    # named test_a_padded_step_route_stats_holds_is_chosen_and_an_item_naming_it_is_refused until v1.1196 (row
    # WFSTEP1), from which stats refuses the padded step route, so no router holds it (4.8 v1.1196)
    router = v1091._router()
    assert _refused(lambda: router.stats.add_workflow_runs("w", (("judge", STEP), ("draft", CHEAP)), 40, 40, 0.04)) \
        == "route 'ext/tool ' of step 'judge' in the routes of workflow 'w' has white space at either end"  # from v1.1196 (row WFSTEP1)
    assert router.select_workflow(v1091.WORKFLOW).chosen.routes == (("judge", CHEAP), ("draft", CHEAP))
    assert _refused(lambda: router.select_workflow(v1091.WORKFLOW, exclude_models=[STEP])) == _words([STEP], STEP)
    # v1.1193 screened that combination as excluded_model and chose fiction/cheap at both steps


def test_a_value_with_an_unpadded_item_beside_a_padded_one_is_refused():
    router = v1091._router()
    assert _refused(lambda: router.select("judge", exclude_models=[CHEAP, "vendor/old "])) == \
        _words([CHEAP, "vendor/old "], "vendor/old ")  # v1.1193 kept fiction/cheap off the call


# --- which item is named, and where the check runs ------------------------------------------------------------

def test_the_first_bad_item_in_order_is_named_by_the_check_it_fails():
    router = v1091._router()
    assert _refused(lambda: router.select("judge", exclude_models=["fiction/cheap ", 5])) == \
        _words(["fiction/cheap ", 5], "fiction/cheap ")  # v1.1193 named 5
    assert _refused(lambda: router.select("judge", exclude_models=[5, "fiction/cheap "])) == \
        WORDS + "[5, 'fiction/cheap '], which holds 5"  # v1.1091's words, as before
    assert _refused(lambda: router.select("judge", exclude_models=[CHEAP, " a", "b "])) == \
        _words([CHEAP, " a", "b "], " a")
    assert _refused(lambda: router.select("judge", exclude_models=["a ", ""])) == _words(["a ", ""], "a ")


def test_a_generators_padded_item_is_named_though_its_repr_names_none():
    message = _refused(lambda: v1091._router().select("judge", exclude_models=(x for x in [CHEAP, "fiction/x "])))
    assert message.startswith(WORDS + "<generator object ")
    assert message.endswith(">, which holds 'fiction/x '" + PADDED)


def test_the_checks_before_the_read_keep_their_order_and_the_generator_lookup_follows_it():
    router = v1091._router()
    with pytest.raises(ValueError, match="unknown flavor"):
        router.select("judge", flavor="nope", exclude_models=[" x"])
    with pytest.raises(KeyError, match="unknown task"):
        router.select("nope", exclude_models=[" x"])
    with pytest.raises(ValueError, match="roots must be"):
        router.select_pair("judge", [], [STRONG], exclude_models=[" x"])
    assert _refused(lambda: router.select("judge", generator_model="nope/x", exclude_models=[" x"])) == \
        _words([" x"], " x")  # before the generator lookup (v1.1091's Checks item)
    assert _refused(lambda: _decide(router, [" x"])) == _words([" x"], " x")


# --- the command line -----------------------------------------------------------------------------------------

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


def _workflow_argv(d, *exclude):
    return (["select-workflow", "w", "--workflows", str(d / "workflows.json"), "--tasks", str(d / "tasks.json"),
             "--stats", str(d / "stats.json"), "--registry", str(d / "models.json")]
            + (["--exclude", *exclude] if exclude else []))


def test_select_workflow_refuses_a_padded_exclude_on_one_error_line(files):
    code, out, err = _run(_workflow_argv(files, CHEAP + " "))
    assert (code, out) == (2, "") and err == "error: " + _words((CHEAP + " ",), CHEAP + " ") + "\n"


def test_select_workflow_still_excludes_an_unpadded_id(files):
    code, out, err = _run(_workflow_argv(files, CHEAP))
    assert (code, err) == (0, "") and "chosen:    judge=fiction/strong, draft=fiction/strong\n" in out
    code, out, err = _run(_workflow_argv(files))
    assert (code, err) == (0, "") and "chosen:    judge=fiction/cheap, draft=fiction/cheap\n" in out


def test_select_workflow_refuses_a_stats_file_with_a_padded_step_route_and_an_exclude_naming_it(files):
    # named test_select_workflow_chooses_a_padded_step_route_and_refuses_an_exclude_naming_it until v1.1196 (row
    # WFSTEP1), from which `Stats.load` refuses the padded step route (4.8 v1.1196)
    raw = json.loads((files / "stats.json").read_text(encoding="utf-8"))
    row = {"workflow": "w", "routes": [{"step": "judge", "route": STEP}, {"step": "draft", "route": CHEAP}],
           "successes": 40, "trials": 40, "cost_usd": 0.04}
    raw.setdefault("workflow_runs", []).append(row)
    (files / "stats.json").write_text(json.dumps(raw), encoding="utf-8")
    load = (f"error: {files / 'stats.json'}: route 'ext/tool ' of step 'judge' in the routes of workflow 'w' has "
            f"white space at either end: {row!r}\n")  # from v1.1196 (row WFSTEP1)
    code, out, err = _run(_workflow_argv(files))
    assert (code, out, err) == (2, "", load)
    code, out, err = _run(_workflow_argv(files, STEP))
    assert (code, out, err) == (2, "", load)  # the stats file is refused before the exclusion is read (review
    # iter-1199 nit 2)


def test_select_pair_delegate_and_promote_still_end_on_a_padded_id_as_an_unknown_model(files):
    common = ["--registry", str(files / "models.json"), "--tasks", str(files / "tasks.json"), "--stats",
              str(files / "stats.json")]
    nope = str(files / "nope.json")
    pair = ["select-pair", "judge", "--root", CHEAP, STRONG, "--leaf", STRONG]
    delegate = ["delegate", "judge", "--parent", STRONG, "--context-tokens", "100", "--brief-tokens", "10",
                "--result-tokens", "10", "--priors", nope]
    promote = ["promote", "--task", "judge", "--challenger", STRONG, "--margin", "0.05", "--outcomes",
               str(files / "nope.jsonl"), "--priors", nope]  # the ID lookup comes before FILE is read
    for argv in (pair, delegate, promote):  # review iter-1197 should-fix 2
        assert _run(argv + common + ["--exclude", CHEAP + " "]) == (2, "", "error: unknown model: 'fiction/cheap '\n")
    code, out, err = _run(pair + common + ["--exclude", CHEAP])
    assert (code, err) == (0, "") and "primary:   fiction/strong+fiction/strong\n" in out
    code, out, err = _run(delegate + common + ["--exclude", CHEAP])
    assert (code, err) == (0, "") and "model:               fiction/strong\n" in out


def test_select_still_ends_on_a_padded_id_as_an_unknown_model(files):
    argv = ["select", "judge", "--tasks", str(files / "tasks.json"), "--stats", str(files / "stats.json"),
            "--registry", str(files / "models.json"), "--exclude"]
    assert _run(argv + [CHEAP + " "]) == (2, "", "error: unknown model: 'fiction/cheap '\n")
    code, out, err = _run(argv + [CHEAP])
    assert (code, err) == (0, "") and "primary:   fiction/strong\n" in out


# --- the v1.1091 pins this version restates -------------------------------------------------------------------

def test_the_v1_1091_pins_are_restated():
    assert not hasattr(v1091, "test_the_block_sits_after_v1_1082s_and_ends_5_2")
    source = inspect.getsource(v1091.test_the_block_sits_after_v1_1082s_and_v1_1194s_follows_it)
    assert "# named test_the_block_sits_after_v1_1082s_and_ends_5_2 until v1.1194 (row EXCL2)" in source
    taken = inspect.getsource(v1091.test_an_id_no_registry_model_holds_is_taken)
    assert "matched as given" not in taken and "# from v1.1194 (row EXCL2)" in taken
    assert "# from v1.1194 (row EXCL2), whose clause it adds" in inspect.getsource(v1091.test_rule_1_points_to_the_block)
    for test in (v1091.test_the_block_sits_after_v1_1082s_and_v1_1194s_follows_it,
                 v1091.test_an_id_no_registry_model_holds_is_taken, v1091.test_rule_1_points_to_the_block):
        test()


# --- the code -------------------------------------------------------------------------------------------------

def test_the_check_is_in_the_item_loop_after_v1_1091s():
    source = inspect.getsource(router_module._exclusions)
    v1091_check = "if not isinstance(item, str) or not item:"
    check = "if item != item.strip():  # DESIGN 5.2 v1.1194"
    assert source.count(check) == 1 and source.count(v1091_check) == 1
    assert source.index("for item in read:") < source.index(v1091_check) < source.index(check) < source.index("return read")
    assert source.count('raise ValueError(f"{words}{_shown(value)}, which holds {_shown(item)}, with white space at '
                        'either end")') == 1


def test_the_docstrings_name_the_rule():
    doc = " ".join(router_module._exclusions.__doc__.split())
    assert ("From DESIGN 5.2 v1.1194 an item with white space at either end is refused too, since no model, "
            "cascade or procedure ID has any, as ``_check_families`` in tasks.py refuses a padded family "
            "(4.1 v1.1100).") in doc  # review iter-1197 must-fix 1: a step route stats holds may have some
    assert "no route ID" not in doc and "no route ID" not in inspect.getsource(router_module._exclusions)
    select = " ".join(Router.select.__doc__.split())
    assert ("holds an item that is no non-empty ``str`` (5.2 v1.1091) or has white space at either end "
            "(5.2 v1.1194), and") in select


def test_the_package_keeps_its_names_and_readme_s_package_line_stays():
    assert len(model_routing.__all__) == 93 and "_exclusions" not in model_routing.__all__
    from test_rate_limiter_key_v1_1195 import ADDED_V1_1195  # v1.1195 (row RL1): 4 lines, all budget.py
    from test_workflow_step_route_v1_1196 import ADDED_V1_1196  # v1.1196 (row WFSTEP1): 7 lines, all stats.py
    from test_promote_exclude_v1_1197 import ADDED_V1_1197  # v1.1197 (row PROMEX1): 2 lines, all cli.py
    from test_promote_combination_v1_1198 import ADDED_V1_1198  # v1.1198 (row PROMCOMB1): 5 lines, all cli.py
    from test_rate_limiter_model_v1_1199 import ADDED_V1_1199  # v1.1199 (row RL2): 5 lines, all budget.py
    from test_stats_model_keys_v1_1200 import ADDED_V1_1200  # v1.1200 (row STATSKEY1): 12 lines, all stats.py
    from test_session_route_v1_1201 import ADDED_V1_1201  # v1.1201 (row SESS4): 5 lines, all router.py
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1195 - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_571 + ADDED_V1_1194 == 15_576  # from v1.1195 (row RL1), v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    assert (ROOT / "model_routing" / "router.py").read_bytes().count(b"\n") - ADDED_V1_1201 == 1497 + ADDED_V1_1194  # from v1.1201 (row SESS4)
    assert "about 16,000 lines" in README.read_text(encoding="utf-8").split("\n")[4]


# --- the spec -------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1091s_and_v1_1201_s_follows_it():
    # named test_the_block_ends_5_2_after_v1_1091s until v1.1201 (row SESS4), whose block follows it and ends 5.2
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_router_exclude_v1_1091.py): ")
    assert lines[end].startswith("- v1.1201 a `session_route` with no white space at either end (row SESS4, ")
    assert lines[end + 9] == "### 5.3 Choosing"  # from v1.1201 (row SESS4), its nine lines
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head].startswith("### 5.2 ")
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Taken", "  - Messages", "  - CLI", "  - Not in this version", "  - No major version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_exclude_padded_v1_1194.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("`[\"fiction/cheap \"]`, `[\" fiction/cheap\"]` and `[\"fiction/cheap\\t\"]` each gave "
                  "`fiction/cheap`, as `[\"fiction/nope\"]` did",
                  "`select_pair` gave `fiction/cheap+fiction/strong`", "`select_workflow` chose `fiction/cheap` at both",
                  "`decide_delegation`'s `model` was `fiction/cheap`",
                  "`model-routing select-workflow w --exclude \"fiction/cheap \"` exited 0",
                  "`exclude_models must be an iterable of non-empty strings, not a str or bytes, got <value repr>, "
                  "which holds <item repr>, with white space at either end`",
                  "`[\"fiction/cheap \", 5]` names `'fiction/cheap '`, where v1.1193 named `5`",
                  "`[5, \"fiction/cheap \"]` names `5` as before", "keeps its 93 names",
                  "a `str` subclass is taken as given", "one list may serve several registries",
                  "`promote`'s workflow form reads its `--exclude` IDs as given"):
        assert words in text, words
    router = v1091._router()
    assert _refused(lambda: router.select("judge", exclude_models=["fiction/cheap ", 5])) == \
        _words(["fiction/cheap ", 5], "fiction/cheap ")
    assert "primary `fiction/strong`" in text and router.select("judge", exclude_models=[CHEAP]).primary == STRONG
    assert "at 90 of 100 and `fiction/strong` at 95 of 100" in text
    assert router.stats.get("judge", CHEAP) == (90, 100) and router.stats.get("judge", STRONG) == (95, 100)


def test_the_block_names_the_padded_step_route_and_the_trade():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("The one route that may have that form is a workflow combination's step route that stats holds "
                  "as given and that is no registry model, cascade or procedure, which 4.8 v1.739 matches by its "
                  "ID alone", "`select_workflow` and `model-routing select-workflow w` choose `judge=ext/tool , "
                  "draft=fiction/cheap`", "until stats holds a step route to the form, row WFSTEP1",
                  "so a padded one is taken, as every item was to v1.1193, row PROMEX1",
                  "`[\"fiction/cheap\", \"vendor/old \"]`, which kept `fiction/cheap` off the call",
                  "a loud refusal of a value that worked is the trade this version makes"):
        assert words in text, words
    for words in ("no route ID has white space", "no route of any registry has that form",
                  "no value that kept a model off a call is refused", "excluded no route"):
        assert words not in text, words


def test_the_restated_clauses_are_marked():
    lines = _lines()
    assert ("1. ID in `exclude_models`: `excluded_model` (from v1.1091 an iterable of non-empty strings that is not a "
            "`str` or `bytes`, checked where it is read, v1.1091 below; from v1.1194 each item with no white space at "
            "either end, v1.1194 below; " + MARK + ")") in lines
    assert ("  - Not in this version: an ID is matched as given, so one with a space around it excludes no route, as "
            "to v1.1090 (to v1.1193; from v1.1194 such an ID is refused, naming it, v1.1194 below; " + MARK + ").") in lines
    [line] = [x for x in lines if x.startswith("  - Not in this version: a padded `RateLimiter` key, `session_route`, ")]
    assert ("are taken as at v1.1192, each a row of its own, and a padded `exclude_models` item was until 5.2 v1.1194 "
            "(" + MARK + "); `base_model` keeps") in line
    assert "a padded `exclude_models` item, `RateLimiter` key" not in DESIGN.read_text(encoding="utf-8")
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 4  # the three clauses and the block's Restated item


LINE = ("- v1.1194 (2027-01-01): spec, code and tests (5.2, row EXCL2, SCOUT iter 1120 probe). An `exclude_models` item "
        "with white space at either end is refused naming it, in 5.2 v1.1091's words with 4.1 v1.1100's added, through "
        "`select`, `select_pair`, `select_workflow`, `decide_delegation`, the executor's calls and `select-workflow "
        "--exclude`, where it was matched as given and excluded no registry model; an item that names no registry "
        "model is still taken.")
CLAUSE = ("v1.1194, spec, code and tests: an `exclude_models` item with white space at either end is refused naming "
          "it, in v1.1091's words with v1.1100's added, at every entry point that takes one, where it excluded no "
          "registry model and the model it named was routed and called (row EXCL2)")


def test_the_changelog_holds_v1_1194_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1194_and_the_status_line_leads_with_it until v1.1195 (row RL1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1194_and_its_clause_comes_second_in_the_status_line until v1.1198 (row PROMCOMB1),
    # whose clause made v1.1194's the line's last, and
    # test_the_changelog_holds_v1_1194_and_its_clause_ends_the_status_line until v1.1199 (row RL2),
    # whose clause pushed v1.1194's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-11] == LINE
    assert line[-12].startswith("- v1.1193 (2027-01-01): ")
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
    assert sum(x.startswith("- v1.1194 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row RL1); v1.1194, " not in status and CLAUSE not in status  # from v1.1199 (row RL2), whose clause pushed v1.1194's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row PROV1)" not in status and "; v1.1189, " not in status  # from v1.1204 (row CL1)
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
