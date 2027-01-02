"""DESIGN 4.2 v1.1115 (row SLICE2, review iter-1101 should-fix 1; 4.2 v1.1114, 5.2, 10, 4.3, 12.1): `is_slice_name`
takes 4.2 v1.1114's form, a `str` whose type is `str` itself, not empty, with no white space at either end and no
`@`, so `select`'s slice (and so `.call`'s), `select --slice`, a calibration row's `slice` and an outcome row's slice
under `slice_by` are refused when padded or no plain `str`, each reader's words gaining `and with no white space at
either end`, and a call's `slice=" hard"` no longer routes on the task's own bar. Committed ahead of the code (v1.1115
red commit).
"""

import contextlib
import importlib
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Completion, Executor, FakeProvider, Model, Monitor, Registry, Router, Stats, Task
from model_routing import cli as cli_module
from model_routing import router as router_module
from model_routing import stats as stats_module
from model_routing import tasks as tasks_module
from model_routing.cli import main
from model_routing.demo import run_demo
from model_routing.evaluate import load_outcomes, outcomes_from_rows
from model_routing.router import NoModelClearsBar
from model_routing.stats import calibrate_from_results
from model_routing.tasks import is_slice_name

evaluate_module = importlib.import_module("model_routing.evaluate")  # the package's evaluate is the function

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
A = " and with no white space at either end"
SEL = "slice must be a non-empty string without '@'" + A + ", got "
CLI = "error: argument --slice: must be a non-empty name without '@'" + A + ", got "
CAL = "'slice' must be a non-empty string without '@'" + A + " on a task without '@': "
OUT = "a slice must be a non-empty string without '@'" + A + " on a task without '@': "
TASK_WORDS = "task 'judge': slice name must be a non-empty string without '@' and with no white space at either end, got "
DEMO_TASK = "demo_faithfulness_judge"
MSG = [{"role": "user", "content": "hi"}]


class Name(str):
    pass


class LoudName(str):
    def __repr__(self):
        raise RuntimeError("no repr")


class Loud:
    def __repr__(self):
        raise RuntimeError("no repr")


PADDED = [" hard", "hard ", " hard ", " ", "\t", "hard\n", "\u00a0hard", " a@b"]
PADDED_IDS = ["leading", "trailing", "both", "space", "tab", "trailing-newline", "leading-nbsp", "padded-at"]
BAD = PADDED + ["", "a@b", 3, 3.5, True, b"hard", ("hard",)]
BAD_IDS = PADDED_IDS + ["empty", "at", "int", "float", "true", "bytes", "tuple"]
ROW_BAD = [" hard", "hard ", " ", "\t", "", "a@b", 3, True, ["hard"], Name("hard")]
ROW_BAD_IDS = ["leading", "trailing", "space", "tab", "empty", "at", "int", "true", "list", "subclass"]
GOOD = ["hard", "Hard", "very hard", "x", "a.b_c", "\u00e9t\u00e9", "\u200bhard", "hard\ufeff"]


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _registry():
    return Registry([Model(id="fiction/cheap", family="small", price_in=1.0, price_out=2.0, context_window=8000),
                     Model(id="fiction/strong", family="large", price_in=10.0, price_out=20.0, context_window=8000)])


def _router(extra=()):
    stats = Stats()
    for key in ("judge", "judge@hard", *("judge@" + x for x in extra)):  # and "judge@ hard" until v1.1133 (row STKEY3)
        stats.add(key, "fiction/cheap", 80, 100)
        stats.add(key, "fiction/strong", 99, 100)
    task = Task(name="judge", bar=0.7, min_samples=10, slices={"hard": {"bar": 0.95}})
    return Router(_registry(), {"judge": task}, stats)


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(args)
        except SystemExit as exc:  # argparse's usage error
            code = exc.code
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    return out


def _select_argv(demo, text):
    return ["select", DEMO_TASK, "--flavor", "cost_effective", "--registry", str(demo / "models.json"),
            "--tasks", str(demo / "tasks.json"), "--stats", str(demo / "stats.json"), "--slice", text, "--json"]


# --- select ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", BAD, ids=BAD_IDS)
def test_select_refuses_the_slice_in_its_words(value):
    with pytest.raises(ValueError) as raised:
        _router().select("judge", slice=value)
    assert str(raised.value) == SEL + repr(value)


def test_the_probe_call_is_refused_as_the_spec_quotes():
    with pytest.raises(ValueError) as raised:
        _router().select("judge", slice=" hard")
    assert str(raised.value) == SEL + "' hard'"


@pytest.mark.parametrize("value", ["hard ", " ", "\t"], ids=["trailing", "space", "tab"])
def test_a_slice_padded_at_its_end_is_refused_before_its_key_is_built(value):
    with pytest.raises(ValueError) as raised:
        _router().select("judge", slice=value)
    assert str(raised.value) == SEL + repr(value) and "judge@" not in str(raised.value)


def test_the_check_comes_before_the_task_lookup():
    with pytest.raises(ValueError) as raised:
        _router().select("no_such_task", slice=" hard")
    assert str(raised.value) == SEL + "' hard'"


def test_a_str_subclass_is_refused_by_its_type():
    with pytest.raises(ValueError) as raised:
        _router().select("judge", slice=Name("hard"))
    assert str(raised.value) == SEL + "'hard' of type Name"


def test_a_value_whose_repr_raises_is_named_by_its_type():
    with pytest.raises(ValueError) as raised:
        _router().select("judge", slice=LoudName("hard"))
    assert str(raised.value) == SEL + "a value of type LoudName whose repr raised"
    with pytest.raises(ValueError) as raised:
        _router().select("judge", slice=Loud())
    assert str(raised.value) == SEL + "a value of type Loud whose repr raised"


def test_the_control_raises_on_the_slices_bar():
    with pytest.raises(NoModelClearsBar) as raised:
        _router().select("judge", slice="hard")
    assert str(raised.value) == "no model clears the bar 0.95 for task 'judge' slice 'hard'"
    assert _router().select("judge").primary == "fiction/cheap"


@pytest.mark.parametrize("value", GOOD[1:])
def test_the_slices_the_rule_allows_route_as_before(value):
    decision = _router(extra=[value]).select("judge", slice=value)
    assert (decision.primary, decision.slice) == ("fiction/cheap", value)


def test_a_tasks_own_slice_names_keep_v1_1114s_words():
    with pytest.raises(ValueError) as raised:
        Task(name="judge", bar=0.7, slices={" hard": {}})
    assert str(raised.value) == TASK_WORDS + "' hard'"


# --- .call ----------------------------------------------------------------------------------------------------------

def _executor(extra=()):
    ok = lambda messages: Completion(text="ok", input_tokens=10, output_tokens=5)
    provider = FakeProvider({"fiction/cheap": ok, "fiction/strong": ok})
    monitor = Monitor()
    return Executor(_router(extra), provider, monitor=monitor), provider, monitor


@pytest.mark.parametrize("value", [" hard", "hard ", " ", Name("hard")], ids=["leading", "trailing", "space", "subclass"])
def test_call_is_refused_with_no_provider_call_and_no_record(value):
    executor, provider, monitor = _executor()
    with pytest.raises(ValueError) as raised:
        executor.call("judge", MSG, slice=value)
    shown = "'hard' of type Name" if type(value) is Name else repr(value)
    assert str(raised.value) == SEL + shown
    assert provider.calls == [] and monitor.records == []


def test_call_on_a_slice_the_rule_allows_still_runs():
    executor, provider, monitor = _executor(extra=["very hard"])
    result = executor.call("judge", MSG, slice="very hard")
    assert result.model == "fiction/cheap"
    assert len(provider.calls) == 1 and [r["slice"] for r in monitor.records] == ["very hard"]


# --- the CLI's select --slice ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [" hard", "hard ", " ", "\t", "", "a@b"],
                         ids=["leading", "trailing", "space", "tab", "empty", "at"])
def test_select_slice_is_a_usage_error_in_its_words(demo, text):
    code, out, err = run(_select_argv(demo, text))
    assert code == 2 and out == ""
    assert err.splitlines()[0].startswith("usage: model-routing select")
    assert err.splitlines()[-1] == CLI + repr(text)


@pytest.mark.parametrize("text", [" hard", "hard ", " ", ""], ids=["leading", "trailing", "space", "empty"])
def test_promote_slice_is_a_usage_error_in_the_same_words(text):
    # review iter-1102 should-fix 2: promote --slice shares _slice_name, so it is a fifth reader
    code, out, err = run(["promote", "--task", "judge", "--challenger", "fiction/strong", "--margin", "0.05",
                          "--slice", text])
    assert code == 2 and out == ""
    assert err.splitlines()[0].startswith("usage: model-routing promote")
    assert err.splitlines()[-1] == CLI + repr(text)


def test_select_slice_the_rule_allows_still_selects(demo):
    code, out, err = run(_select_argv(demo, "very hard"))
    assert code in (0, 3) and "argument --slice" not in err


# --- a calibration row ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", ROW_BAD, ids=ROW_BAD_IDS)
def test_calibrate_from_results_refuses_the_row_in_its_words(value):
    good = {"task": "judge", "model": "m/a", "correct": True}
    row = {"task": "judge", "model": "m/a", "correct": True, "slice": value}
    with pytest.raises(ValueError) as raised:
        calibrate_from_results([good, row])
    assert str(raised.value) == CAL + repr(row)


def test_a_sliced_row_on_a_task_with_at_takes_the_same_words():
    row = {"task": "a@b", "model": "m/a", "correct": True, "slice": "hard"}
    with pytest.raises(ValueError) as raised:
        calibrate_from_results([row])
    assert str(raised.value) == CAL + repr(row)


@pytest.mark.parametrize("value", GOOD)
def test_calibrate_from_results_counts_a_slice_the_rule_allows(value):
    stats = calibrate_from_results([{"task": "judge", "model": "m/a", "correct": True, "slice": value}])
    assert stats.get("judge@" + value, "m/a") == (1, 1) and stats.get("judge", "m/a") == (1, 1)


def test_calibrate_exits_2_with_one_error_line_and_no_stats_file(tmp_path):
    row = {"task": "judge", "model": "m/a", "correct": True, "slice": " hard"}
    results = tmp_path / "results.jsonl"
    results.write_text(json.dumps(row) + "\n", encoding="utf-8")
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(tmp_path / "stats.json")])
    assert code == 2 and out == "" and err.count("\n") == 1
    assert err.startswith("error: ") and CAL in err and "' hard'" in err
    assert not (tmp_path / "stats.json").exists()


# --- an outcome row -------------------------------------------------------------------------------------------------

def _outcome(value, task="judge"):
    return {"task": task, "item": "i1", "model": "m/a", "correct": True, "cost_usd": 0.1, "slice": value}


@pytest.mark.parametrize("value", ROW_BAD, ids=ROW_BAD_IDS)
def test_outcomes_from_rows_refuses_the_row_in_its_words(value):
    row = _outcome(value)
    with pytest.raises(ValueError) as raised:
        outcomes_from_rows([row], slice_by="slice")
    assert str(raised.value) == OUT + repr(row)


def test_an_outcome_row_on_a_task_with_at_takes_the_same_words():
    row = _outcome("hard", task="a@b")
    with pytest.raises(ValueError) as raised:
        outcomes_from_rows([row], slice_by="slice")
    assert str(raised.value) == OUT + repr(row)


@pytest.mark.parametrize("value", GOOD)
def test_an_outcome_keeps_a_slice_the_rule_allows(value):
    [outcome] = outcomes_from_rows([_outcome(value)], slice_by="slice")
    assert outcome.slice == value


def test_load_outcomes_passes_the_refusal_on(tmp_path):
    path = tmp_path / "outcomes.jsonl"
    path.write_text(json.dumps(_outcome(" hard")) + "\n", encoding="utf-8")
    with pytest.raises(ValueError) as raised:
        load_outcomes(path, slice_by="slice")
    assert OUT in str(raised.value) and "' hard'" in str(raised.value)


def test_evaluate_exits_2_with_one_error_line(tmp_path):
    path = tmp_path / "outcomes.jsonl"
    rows = [dict(_outcome(" hard"), item=f"i{k}", model=m) for k in range(4) for m in ("m/a", "m/b")]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    code, out, err = run(["evaluate", "--outcomes", str(path), "--bar", "0.8", "--slice-by", "slice", "--seeds", "1"])
    assert code == 2 and out == "" and err.count("\n") == 1
    assert err.startswith("error: ") and OUT in err and "' hard'" in err


# --- is_slice_name and the code -------------------------------------------------------------------------------------

def test_is_slice_name_takes_the_form():
    assert all(is_slice_name(x) for x in GOOD)
    assert not any(is_slice_name(x) for x in BAD)
    assert not is_slice_name(Name("hard")) and not is_slice_name(None)


def test_the_check_functions_read_is_slice_name():
    source = inspect.getsource(tasks_module.is_slice_name)
    assert "type(value) is str" in source and "value.strip()" in source
    source = inspect.getsource(tasks_module._check_slice_name)
    assert "is_slice_name(value)" in source and "_shown_slice(value)" in source
    source = inspect.getsource(router_module.Router.select)
    assert "is_slice_name(slice)" in source and "_shown_slice(slice)" in source
    assert "is_slice_name(text)" in inspect.getsource(cli_module._slice_name)
    assert "is_slice_name(name)" in inspect.getsource(evaluate_module._row_to_outcome)
    assert "is_slice_name(slice_name)" in inspect.getsource(stats_module.calibrate_from_results)


def test_the_docstrings_name_the_rule():
    doc = " ".join(tasks_module.is_slice_name.__doc__.split())
    assert "(DESIGN 4.2 v1.1115)" in doc and "no white space at either end" in doc
    assert "(DESIGN 4.2 v1.1115)" in " ".join(tasks_module._check_slice_name.__doc__.split())
    doc = " ".join(Router.select.__doc__.split())
    assert "a ``slice`` that is not a slice name (a non-empty ``str`` without '@' and with no white space at either " \
           "end, DESIGN 4.2 v1.1115)" in doc
    assert "(DESIGN 10, v1.511; 4.2 v1.1115)" in cli_module._slice_name.__doc__


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


# --- the spec -------------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith("- v1.1115 a call's slice in a slice name's form ")]
    return lines, at


def test_the_block_follows_v1_1114s_tests_item():
    # named test_the_block_ends_4_2_after_v1_1114s_tests_item until v1.1117 (row SLICE3), whose block follows it
    lines, at = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_slice_names_v1_1114.py): ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Messages", "Commands", "Not in this version", "No major version", "Unchanged",
                    "Restated in place", "Code", "Tests (tests/test_slice_calls_v1_1115.py)"]
    assert lines[k].startswith("- v1.1117 a record's slice in a slice name's form ")  # from v1.1117 (row SLICE3)
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    text = "\n".join(lines[at:at + 10])
    assert "`ValueError: " + SEL + "<value>`" in text and "`ValueError: " + SEL + "' hard'`" in text
    assert "`" + CLI + "'<text>'`" in text and "`" + CAL + "<row>`" in text and "`" + OUT + "<row>`" in text
    assert "`a value of type <type> whose repr raised`" in text and "` of type <type>`" in text
    assert "`NoModelClearsBar: no model clears the bar 0.95 for task 'judge' slice 'hard'`" in text
    assert "`task name must be a non-empty string with no white space at either end, got 'judge@hard '`" in text
    assert "row SLICE3 (review iter-1102 should-fix 1)" in text and "`select --window` and `drift`" in text
    assert "its five readers take that form" in text and "`select --slice` and `promote --slice` (10)" in text


R15 = "4.2 v1.1115; restated at v1.1115, row SLICE2"


@pytest.mark.parametrize("prefix,words", [
    ("  - Calls: `select`'s own `slice` check (model_routing/router.py `select`), ",
     "as at v1.1113: row SLICE2 (from v1.1115 `is_slice_name` and each of these readers take this block's form, and "
     "`select` refuses both padded slices in its own words, " + R15 + ")."),
    ("  - Code: `_check_slice` (model_routing/tasks.py) checks each name first by `_check_slice_name(",
     "`is_slice_name` is unchanged (from v1.1115 it checks this form and `_check_slice_name` reads it, " + R15
     + "), and the class docstring names the rule."),
    ("- v1.511 a sliced trial (row STRAT1): ",
     "anything else must be a non-empty `str` that holds no `@` (from v1.1115 one in 4.2 v1.1114's form, " + R15
     + "), on a row whose `task` holds no `@`, else"),
    ("- v1.511 slices (row STRAT1): `.select` gains a keyword `slice=None`, ",
     "Given, it is a non-empty `str` that holds no `@` (from v1.1115 one in 4.2 v1.1114's form, refused in 4.2 "
     "v1.1115's words, " + R15 + "), else `ValueError`,"),
    ("- v1.511 `select ... [--slice S]` (row STRAT1): ",
     "An empty S, or one that holds `@` (from v1.1115 one not in 4.2 v1.1114's form too, in 4.2 v1.1115's words, "
     + R15 + "), is a usage error"),
    ("- v1.514 slices (row STRAT2): `Outcome` gains a last field, ",
     "anything else must be a non-empty `str` that holds no `@` (from v1.1115 one in 4.2 v1.1114's form, " + R15
     + "), on a row whose `task` holds no `@` (as a"),
    ("  - Tests (tests/test_slice_names_v1_1114.py): ",  # review iter-1102 should-fix 3
     "`select`'s own words, the trailing and the leading padded call slice and `is_slice_name` as at v1.1113 (from "
     "v1.1115 in v1.1115's words and form, " + R15 + ");"),
], ids=["v1.1114-calls", "v1.1114-code", "4.3-v1.511", "5.2-v1.511", "10-v1.511", "12.1-v1.514", "v1.1114-tests"])
def test_the_sentences_are_restated_in_place(prefix, words):
    [line] = [x for x in _lines() if x.startswith(prefix)]
    assert line.count(words) == 1


LINE = ("- v1.1115 (2026-12-25): spec, code and tests (4.2, row SLICE2). `is_slice_name` takes v1.1114's form, so "
        "`select`'s slice, `select --slice`, a calibration row's `slice` and an outcome row's slice under `slice_by` "
        "are refused when empty, padded, holding `@` or no plain `str`, each reader's words gaining `and with no white "
        "space at either end`, so a call's `slice=\" hard\"` no longer routes on the task's own bar.")
CLAUSE = ("v1.1115, spec, code and tests: a call's slice, a `select --slice`, a calibration row's `slice` and an "
          "outcome row's slice are refused when padded or no plain `str`, as a task's slice name is from v1.1114, so "
          "a call's `slice=\" hard\"` no longer routes on the task's own bar (row SLICE2)")


def test_the_changelog_holds_v1_1115_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1115_and_the_status_line_leads_with_it until v1.1116 (row CI38c),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1115_and_its_clause_comes_second_in_the_status_line until v1.1119 (row SCOPE2),
    # whose clause made v1.1115's the line's last, and
    # test_the_changelog_holds_v1_1115_and_its_clause_ends_the_status_line until v1.1120 (row HEALTH4),
    # whose clause pushed v1.1115's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-90] == LINE
    assert line[-91].startswith("- v1.1114 (2026-12-25): ")
    assert line[-89].startswith("- v1.1116 (2026-12-25): ")  # from v1.1116 (row CI38c)
    assert line[-88].startswith("- v1.1117 (2026-12-25): ")  # from v1.1117 (row SLICE3)
    assert line[-87].startswith("- v1.1118 (2026-12-25): ")  # from v1.1118 (row SLICE4)
    assert line[-86].startswith("- v1.1119 (2026-12-25): ")  # from v1.1119 (row SCOPE2)
    assert line[-85].startswith("- v1.1120 (2026-12-25): ")  # from v1.1120 (row HEALTH4)
    assert line[-84].startswith("- v1.1121 (2026-12-25): ")  # from v1.1121 (row FAM1b)
    assert line[-83].startswith("- v1.1122 (2026-12-25): ")  # from v1.1122 (row POL3)
    assert line[-82].startswith("- v1.1123 (2026-12-25): ")  # from v1.1123 (row SHADOW1)
    assert line[-81].startswith("- v1.1124 (2026-12-25): ")  # from v1.1124 (row WF1)
    assert line[-80].startswith("- v1.1125 (2026-12-25): ")  # from v1.1125 (row PRIOR2)
    assert line[-79].startswith("- v1.1126 (2026-12-26): ")  # from v1.1126 (row PRIOR1)
    assert line[-78].startswith("- v1.1127 (2026-12-26): ")  # from v1.1127 (row CASC1)
    assert line[-77].startswith("- v1.1128 (2026-12-26): ")  # from v1.1128 (row SCOPE3)
    assert line[-76].startswith("- v1.1129 (2026-12-26): ")  # from v1.1129 (row CI38d)
    assert line[-75].startswith("- v1.1130 (2026-12-26): ")  # from v1.1130 (row CI38e)
    assert line[-74].startswith("- v1.1131 (2026-12-26): ")  # from v1.1131 (row BUD3)
    assert line[-73].startswith("- v1.1132 (2026-12-26): ")  # from v1.1132 (row STKEY2)
    assert line[-72].startswith("- v1.1133 (2026-12-26): ")  # from v1.1133 (row STKEY3)
    assert line[-71].startswith("- v1.1134 (2026-12-26): ")  # from v1.1134 (row BUD4)
    assert line[-70].startswith("- v1.1135 (2026-12-26): ")  # from v1.1135 (row TASK3)
    assert line[-69].startswith("- v1.1136 (2026-12-26): ")  # from v1.1136 (row TASK4)
    assert line[-68].startswith("- v1.1137 (2026-12-26): ")  # from v1.1137 (row JSON6)
    assert line[-67].startswith("- v1.1138 (2026-12-26): ")  # from v1.1138 (row BUDF1)
    assert line[-66].startswith("- v1.1139 (2026-12-26): ")  # from v1.1139 (row ITEMS1)
    assert line[-65].startswith("- v1.1140 (2026-12-26): ")  # from v1.1140 (row REPBY1)
    assert line[-64].startswith("- v1.1141 (2026-12-26): ")  # from v1.1141 (row CI38f)
    assert line[-63].startswith("- v1.1142 (2026-12-26): ")  # from v1.1142 (row CI38g)
    assert line[-62].startswith("- v1.1143 (2026-12-27): ")  # from v1.1143 (row OUTC1)
    assert line[-61].startswith("- v1.1144 (2026-12-27): ")  # from v1.1144 (row EST1)
    assert line[-60].startswith("- v1.1145 (2026-12-27): ")  # from v1.1145 (row EST1a)
    assert line[-59].startswith("- v1.1146 (2026-12-27): ")  # from v1.1146 (row SPLIT1)
    assert line[-58].startswith("- v1.1147 (2026-12-27): ")  # from v1.1147 (row CI38h)
    assert line[-57].startswith("- v1.1148 (2026-12-27): ")  # from v1.1148 (row CI38i)
    assert line[-56].startswith("- v1.1149 (2026-12-27): ")  # from v1.1149 (row SPLIT1a)
    assert line[-55].startswith("- v1.1150 (2026-12-27): ")  # from v1.1150 (row TASK5)
    assert line[-54].startswith("- v1.1151 (2026-12-28): ")  # from v1.1151 (row TASK5a)
    assert line[-53].startswith("- v1.1152 (2026-12-29): ")  # from v1.1152 (row RW2)
    assert line[-52].startswith("- v1.1153 (2026-12-29): ")  # from v1.1153 (row RW2a)
    assert line[-51].startswith("- v1.1154 (2026-12-29): ")  # from v1.1154 (row RW2b)
    assert line[-50].startswith("- v1.1155 (2026-12-29): ")  # from v1.1155 (row TIER1)
    assert line[-49].startswith("- v1.1156 (2026-12-29): ")  # from v1.1156 (row TASKTOK1)
    assert line[-48].startswith("- v1.1157 (2026-12-29): ")  # from v1.1157 (row DELEV1)
    assert line[-47].startswith("- v1.1158 (2026-12-29): ")  # from v1.1158 (row WIL1)
    assert line[-46].startswith("- v1.1159 (2026-12-29): ")  # from v1.1159 (row OUTC2)
    assert line[-45].startswith("- v1.1160 (2026-12-29): ")  # from v1.1160 (row EVTOK1)
    assert line[-44].startswith("- v1.1161 (2026-12-29): ")  # from v1.1161 (row STCNT1)
    assert line[-43].startswith("- v1.1162 (2026-12-29): ")  # from v1.1162 (row STCNT2)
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
    assert sum(x.startswith("- v1.1115 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row CI38c); v1.1115, " not in status and CLAUSE not in status  # from v1.1120 (row HEALTH4), whose clause pushed v1.1115's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row TASKN2)" not in status and "; v1.1110, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1111, " not in status and "(row TASKN3)" not in status  # from v1.1116 (row CI38c)
    assert "; v1.1112, " not in status and "(row TASKN2a)" not in status  # from v1.1117 (row SLICE3)
    assert "; v1.1113, " not in status and "(row HEALTH3f)" not in status  # from v1.1118 (row SLICE4)
    assert "; v1.1114, " not in status and "(row SLICE1)" not in status  # from v1.1119 (row SCOPE2)
    assert "; v1.1115, " not in status and "(row SLICE2)" not in status  # from v1.1120 (row HEALTH4)
    assert "; v1.1116, " not in status and "(row CI38c)" not in status  # from v1.1121 (row FAM1b)
    assert "; v1.1117, " not in status and "(row SLICE3)" not in status  # from v1.1122 (row POL3)
    assert "; v1.1118, " not in status and "(row SLICE4)" not in status  # from v1.1123 (row SHADOW1)
    assert "; v1.1119, " not in status and "(row SCOPE2)" not in status  # from v1.1124 (row WF1)
    assert "; v1.1120, " not in status and "(row HEALTH4)" not in status  # from v1.1125 (row PRIOR2)
    assert "; v1.1121, " not in status and "(row FAM1b)" not in status  # from v1.1126 (row PRIOR1)
    assert "; v1.1122, " not in status and "(row POL3)" not in status  # from v1.1127 (row CASC1)
    assert "; v1.1123, " not in status and "(row SHADOW1)" not in status  # from v1.1128 (row SCOPE3)
    assert "; v1.1124, " not in status and "(row WF1)" not in status  # from v1.1129 (row CI38d)
    assert "; v1.1125, " not in status and "(row PRIOR2)" not in status  # from v1.1130 (row CI38e)
    assert "; v1.1126, " not in status and "(row PRIOR1)" not in status  # from v1.1131 (row BUD3)
    assert "; v1.1127, " not in status and "(row CASC1)" not in status  # from v1.1132 (row STKEY2)
    assert "; v1.1128, " not in status and "(row SCOPE3)" not in status  # from v1.1133 (row STKEY3)
    assert "; v1.1129, " not in status and "(row CI38d)" not in status  # from v1.1134 (row BUD4)
    assert "; v1.1130, " not in status and "(row CI38e)" not in status  # from v1.1135 (row TASK3)
    assert "; v1.1131, " not in status and "(row BUD3)" not in status  # from v1.1136 (row TASK4)
    assert "; v1.1132, " not in status and "(row STKEY2)" not in status  # from v1.1137 (row JSON6)
    assert "; v1.1133, " not in status and "(row STKEY3)" not in status  # from v1.1138 (row BUDF1)
    assert "; v1.1134, " not in status and "(row BUD4)" not in status  # from v1.1139 (row ITEMS1)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
    assert "; v1.1140, " not in status and "(row REPBY1)" not in status  # from v1.1145 (row EST1a)
    assert "; v1.1141, " not in status and "(row CI38f)" not in status  # from v1.1146 (row SPLIT1)
    assert "; v1.1142, " not in status and "(row CI38g)" not in status  # from v1.1147 (row CI38h)
    assert "; v1.1143, " not in status and "(row OUTC1)" not in status  # from v1.1148 (row CI38i)
    assert "; v1.1144, " not in status and "(row EST1)" not in status  # from v1.1149 (row SPLIT1a)
    assert "; v1.1145, " not in status and "(row EST1a)" not in status  # from v1.1150 (row TASK5)
    assert "; v1.1146, " not in status and "(row SPLIT1)" not in status  # from v1.1151 (row TASK5a)
    assert "; v1.1147, " not in status and "(row CI38h)" not in status  # from v1.1152 (row RW2)
    assert "; v1.1148, " not in status and "(row CI38i)" not in status  # from v1.1153 (row RW2a)
    assert "; v1.1149, " not in status and "(row SPLIT1a)" not in status  # from v1.1154 (row RW2b)
    assert "; v1.1150, " not in status and "(row TASK5)" not in status  # from v1.1155 (row TIER1)
    assert "; v1.1151, " not in status and "(row TASK5a)" not in status  # from v1.1156 (row TASKTOK1)
    assert "; v1.1152, " not in status and "(row RW2)" not in status  # from v1.1157 (row DELEV1)
    assert "; v1.1153, " not in status and "(row RW2a)" not in status  # from v1.1158 (row WIL1)
    assert "; v1.1154, " not in status and "(row RW2b)" not in status  # from v1.1159 (row OUTC2)
    assert "; v1.1155, " not in status and "(row TIER1)" not in status  # from v1.1160 (row EVTOK1)
    assert "; v1.1156, " not in status and "(row TASKTOK1)" not in status  # from v1.1161 (row STCNT1)
    assert "; v1.1157, " not in status and "(row DELEV1)" not in status  # from v1.1162 (row STCNT2)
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
