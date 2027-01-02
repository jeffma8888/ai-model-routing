"""DESIGN 4.3 v1.1200 (row STATSKEY1, SCOUT iter 1200 probe; 4.3 v1.1095, v1.1132 and v1.1133, 4.1 v1.1193, 5.2
v1.1194): `Stats.add` and `Stats.load` refuse a stats key whose model part has white space at either end, naming it, in
v1.1095's words with v1.1132's added, where to v1.1199 they took it as given: its counts were kept under an ID no
registry model has from 4.1 v1.1193, so `select` read the model meant as having no trials and routed past it. A key that
names no registry model, or holds white space inside, is still taken. Committed ahead of the code (v1.1200 red commit).
"""

import importlib
import inspect
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, Outcome, Registry, Router, Stats, Task, calibrate_from_results, evaluate
from model_routing import stats as stats_module
from model_routing.cli import main
from model_routing.stats import item_outcomes

from test_readme import package_lines

evaluate_module = importlib.import_module("model_routing.evaluate")  # the package's `evaluate` is the function

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
REG = Registry([Model(id=CHEAP, family="small", price_in=1.0, price_out=2.0, context_window=8000),
                Model(id=STRONG, family="large", price_in=5.0, price_out=10.0, context_window=8000)])
TASKS = {"judge": Task(name="judge", bar=0.7, min_samples=10, expected_input_tokens=1000, expected_output_tokens=200)}
WORDS = "model_id must have no white space at either end, got "
OLD_WORDS = "model_id must be a non-empty string, got "
MARK = "restated at v1.1200, row STATSKEY1"
LEAD = "- v1.1200 a stats key's model part with no white space at either end (row STATSKEY1, "
ADDED_V1_1200 = 12  # the lines v1.1200's code adds to model_routing/*.py, all in stats.py

PROBE = ["fiction/cheap ", " fiction/cheap", "fiction/cheap\t", " "]
BAD = PROBE + [" fiction/cheap ", "\tfiction/cheap", "fiction/cheap\n", "\u00a0fiction/cheap", "fiction/cheap\u3000",
               "\t", "fiction/chaep ", "proc:x ", CHEAP + ">" + STRONG + " ", " " + CHEAP + ">" + STRONG]
BAD_IDS = ["trailing", "leading", "trailing-tab", "space-alone", "both", "leading-tab", "trailing-newline",
           "leading-nbsp", "trailing-ideographic", "tab-alone", "misspelled-trailing", "procedure-trailing",
           "cascade-trailing", "cascade-leading"]
TAKEN = ["fiction/ cheap", "Fiction/Cheap", "fiction/chaep", "\u200bfiction/cheap", "fiction/cheap\u200b"]
TAKEN_IDS = ["inner-space", "other-case", "misspelled", "zero-width-space-leading", "zero-width-space-trailing"]


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _refused(call):
    with pytest.raises(ValueError) as info:
        call()
    return str(info.value)


def _router(key):
    stats = Stats()
    stats.add("judge", key, 90, 100)
    stats.add("judge", STRONG, 95, 100)
    return Router(REG, TASKS, stats)


# --- Stats.add ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("model", BAD, ids=BAD_IDS)
def test_add_refuses_a_padded_model_key_and_adds_nothing(model):
    stats = Stats()
    assert _refused(lambda: stats.add("judge", model, 90, 100, input_tokens=10, output_tokens=5)) == \
        WORDS + repr(model)
    assert stats.items() == [] and stats.get("judge", model) == (0, 0) and stats.tokens("judge", model) == (0, 0, 0)


def test_the_probe_words_in_full():
    assert _refused(lambda: Stats().add("judge", "fiction/cheap ", 90, 100)) == \
        "model_id must have no white space at either end, got 'fiction/cheap '"
    assert _refused(lambda: Stats().add("judge", "\u00a0fiction/cheap", 1, 2)) == \
        "model_id must have no white space at either end, got '\\xa0fiction/cheap'"


def test_the_probes_select_control_routes_to_the_cheap_model():
    decision = _router(CHEAP).select("judge")
    assert decision.primary == CHEAP
    assert [(c.model_id, c.reason) for c in decision.candidates if c.model_id == CHEAP] == [(CHEAP, "passes")]


@pytest.mark.parametrize("model", PROBE)
def test_the_probes_padded_key_no_longer_moves_the_route_it_is_refused(model):
    assert _refused(lambda: _router(model)) == WORDS + repr(model)


def test_the_model_is_checked_after_the_task_and_before_the_counts():
    assert _refused(lambda: Stats().add("judge ", "fiction/cheap ", -1, 0)) == \
        "task must have no white space at either end, got 'judge '"
    assert _refused(lambda: Stats().add("judge @hard", " x", 1, 2)) == \
        "task must have no white space beside '@', got 'judge @hard'"
    assert _refused(lambda: Stats().add("judge", "fiction/cheap ", -1, 0)) == WORDS + "'fiction/cheap '"
    assert _refused(lambda: Stats().add("judge", " x", 1, 2, input_tokens=-1, output_tokens=0)) == WORDS + "' x'"
    assert _refused(lambda: Stats().add("judge", "", 1, 2)) == OLD_WORDS + "''"  # v1.1095's words kept
    assert _refused(lambda: Stats().add("judge", None, 1, 2)) == OLD_WORDS + "None"
    assert _refused(lambda: Stats().add("judge", CHEAP, -1, 0)) == "invalid counts: successes=-1, trials=0"


def test_a_padded_cascade_or_procedure_key_names_the_white_space_first():
    assert _refused(lambda: Stats().add("judge", "proc:x ", 1, 2, cost_usd=0.1)) == WORDS + "'proc:x '"
    key = CHEAP + ">" + STRONG + " "
    assert _refused(lambda: Stats().add("judge", key, 1, 2, escalated=1)) == WORDS + repr(key)
    # white space inside a cascade key, beside its > or its @, keeps 4.2 v1.1127's words
    for inner in (CHEAP + " >" + STRONG, CHEAP + ">" + STRONG + " @json"):
        assert _refused(lambda: Stats().add("judge", inner, 1, 2, escalated=1)) == \
            "model " + repr(inner) + " holds '>' but is no valid cascade id"


def test_a_str_subclass_keeps_v1_1095s_words_padded_or_not():
    class Name(str):
        pass
    assert _refused(lambda: Stats().add("judge", Name(" fiction/cheap"), 1, 2)) == \
        "model_id must be a non-empty string, got ' fiction/cheap' of type Name"
    assert _refused(lambda: Stats().add("judge", Name(CHEAP), 1, 2)) == \
        "model_id must be a non-empty string, got 'fiction/cheap' of type Name"


@pytest.mark.parametrize("model", TAKEN, ids=TAKEN_IDS)
def test_a_key_the_rule_allows_is_kept_by_a_save_and_a_load(tmp_path, model):
    stats = Stats()
    stats.add("judge", model, 9, 10)
    path = tmp_path / "s.json"
    stats.save(path)
    loaded = Stats.load(path)
    assert loaded.get("judge", model) == (9, 10) and loaded.items() == stats.items() == [(("judge", model), (9, 10))]


def test_merge_meets_no_padded_model_key():
    left, right = Stats(), Stats()
    left.add("judge", CHEAP, 1, 2)
    assert _refused(lambda: right.add("judge", CHEAP + " ", 3, 4)) == WORDS + "'fiction/cheap '"
    right.add("judge", CHEAP, 3, 4)
    assert left.merge(right).items() == [(("judge", CHEAP), (4, 6))]


def test_get_reads_nothing_for_a_padded_model_key():
    stats = Stats()
    stats.add("judge", CHEAP, 9, 10)
    assert stats.get("judge", " " + CHEAP) == (0, 0) and stats.get("judge", CHEAP + " ") == (0, 0)


# --- Stats.load ---------------------------------------------------------------------------------------------------

def _write(path, rows):
    path.write_text(json.dumps({"stats": rows}), encoding="utf-8")
    return path


@pytest.mark.parametrize("model", PROBE + ["proc:x ", CHEAP + ">" + STRONG + " "])
def test_load_refuses_a_padded_model_naming_the_file_and_the_row(tmp_path, model):
    row = {"task": "judge", "model": model, "successes": 90, "trials": 100}
    path = _write(tmp_path / "s.json", [{"task": "judge", "model": STRONG, "successes": 1, "trials": 2}, row])
    assert _refused(lambda: Stats.load(path)) == f"{path}: model must have no white space at either end: {row!r}"


def test_load_checks_the_model_after_the_tasks_checks_and_before_the_counts(tmp_path):
    path = tmp_path / "s.json"
    bad_counts = {"task": "judge", "model": CHEAP + " ", "successes": "x", "trials": 2.5}
    _write(path, [bad_counts])
    assert _refused(lambda: Stats.load(path)) == \
        f"{path}: model must have no white space at either end: {bad_counts!r}"
    both = {"task": " judge", "model": CHEAP + " ", "successes": 1, "trials": 2}
    _write(path, [both])
    assert _refused(lambda: Stats.load(path)) == f"{path}: task must have no white space at either end: {both!r}"
    at = {"task": "judge @hard", "model": CHEAP + " ", "successes": 1, "trials": 2}
    _write(path, [at])
    assert _refused(lambda: Stats.load(path)) == f"{path}: task must have no white space beside '@': {at!r}"
    empty = {"task": "judge", "model": "", "successes": 1, "trials": 2}
    _write(path, [empty])
    assert _refused(lambda: Stats.load(path)) == f"{path}: task and model must be non-empty strings: {empty!r}"
    no_trials = {"task": "judge", "model": CHEAP + " ", "successes": 1}
    _write(path, [no_trials])
    assert _refused(lambda: Stats.load(path)) == f"{path}: stats row missing 'trials': {no_trials!r}"


@pytest.mark.parametrize("model", TAKEN, ids=TAKEN_IDS)
def test_load_takes_a_key_the_rule_allows(tmp_path, model):
    path = _write(tmp_path / "s.json", [{"task": "judge", "model": model, "successes": 1, "trials": 2}])
    assert Stats.load(path).items() == [(("judge", model), (1, 2))]


# --- other writers ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("row", [{"task": "t", "model": "m/x ", "correct": True},
                                 {"task": "t", "model": " m/x", "correct": True, "slice": "hard"},
                                 {"task": "t", "model": "m/x\t", "prediction": "a", "gold": "a", "item": "i"},
                                 {"task": "t", "model": "m/x ", "correct": True, "item": "i", "rerun": 0},
                                 {"task": "t", "model": "m/x ", "correct": True, "item": "i", "rerun": 1}])
def test_calibrate_from_results_refuses_a_padded_model_naming_the_row(row):
    # named test_calibrate_from_results_refuses_a_padded_model_in_adds_words until v1.1203 (row CAL2), which names the row (4.3 v1.1203)
    assert _refused(lambda: calibrate_from_results([{"task": "t", "model": "m/x", "correct": True}, row])) == \
        "'model' " + WORDS[len("model_id "):] + repr(row["model"]) + ": " + repr(row)


def test_calibrate_from_results_counts_a_model_in_the_form_as_before():
    stats = calibrate_from_results([{"task": "t", "model": "m/x", "correct": True, "slice": "hard"},
                                    {"task": "t", "model": "m/ x", "correct": False}])
    assert stats.items() == [(("t", "m/ x"), (0, 1)), (("t", "m/x"), (1, 1)), (("t@hard", "m/x"), (1, 1))]


def test_a_padded_cascade_or_procedure_row_is_refused_naming_the_row_before_its_own_checks():
    # named test_a_padded_cascade_or_procedure_row_keeps_calibrate_from_results_own_checks until v1.1203 (row CAL2),
    # which checks the model right after it is read, before the escalated and cost_usd checks (4.3 v1.1203)
    row = {"task": "t", "model": "proc:x ", "correct": True}
    assert _refused(lambda: calibrate_from_results([row])) == f"'model' {WORDS[len('model_id '):]}'proc:x ': {row!r}"
    row = {"task": "t", "model": CHEAP + ">" + STRONG + " ", "correct": True}
    assert _refused(lambda: calibrate_from_results([row])) == \
        f"'model' {WORDS[len('model_id '):]}{row['model']!r}: {row!r}"


def test_item_outcomes_refuses_a_padded_model_naming_the_row():
    # named test_item_outcomes_refuses_a_padded_model_in_adds_words until v1.1203 (row CAL2), which names the row (4.3 v1.1203)
    row = {"task": "t", "model": "m/x ", "item": "i", "correct": True}
    assert _refused(lambda: item_outcomes([row], dataset_sha256="0" * 64)) == \
        "'model' " + WORDS[len("model_id "):] + "'m/x ': " + repr(row)


@pytest.mark.parametrize("outcomes", [False, True], ids=["results", "outcomes"])
def test_calibrate_refuses_a_padded_model_on_one_error_line_and_writes_no_file(tmp_path, capsys, outcomes):
    results = tmp_path / "r.jsonl"
    results.write_text(json.dumps({"task": "t", "model": "m/x", "correct": True, "item": "a"}) + "\n"
                       + json.dumps({"task": "t", "model": "m/x ", "correct": True, "item": "b"}) + "\n",
                       encoding="utf-8")
    argv = ["calibrate", "--results", str(results), "--stats", str(tmp_path / "s.json")]
    if outcomes:
        argv += ["--outcomes", str(tmp_path / "o.jsonl")]
    assert main(argv) == 2
    out, err = capsys.readouterr()
    row = {"task": "t", "model": "m/x ", "correct": True, "item": "b"}
    # from v1.1203 (row CAL2): v1.1203's words, naming the row
    assert out == "" and err == "error: 'model' " + WORDS[len("model_id "):] + "'m/x ': " + repr(row) + "\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["r.jsonl"]


def test_calibrate_writes_a_model_in_the_form_as_before(tmp_path, capsys):
    results = tmp_path / "r.jsonl"
    results.write_text(json.dumps({"task": "t", "model": "m/x", "correct": True}) + "\n", encoding="utf-8")
    assert main(["calibrate", "--results", str(results), "--stats", str(tmp_path / "s.json")]) == 0
    assert Stats.load(tmp_path / "s.json").items() == [(("t", "m/x"), (1, 1))]


def test_evaluate_refuses_a_padded_matrix_model_in_adds_words_before_its_registry():
    # a cell's counts go through .add before its Registry is built (_routed_router), so .add refuses first
    for model in (STRONG + " ", " " + STRONG, STRONG + "\t"):
        outcomes = [Outcome("t", str(i), m, True, 0.1) for i in range(30) for m in (CHEAP, model)]
        assert _refused(lambda: evaluate(outcomes, bars=[0.5], seeds=[0])) == WORDS + repr(model)
    source = inspect.getsource(evaluate_module._routed_router)
    assert source.index("stats.add(") < source.index("_routed_registry(")


def test_a_workflows_counts_are_untouched():
    stats = Stats()
    stats.add_workflow_runs("w", [("a", CHEAP), ("b", STRONG)], 3, 4, 0.5)
    assert stats.workflow_ids() == ["w"] and stats.items() == []


# --- the code ------------------------------------------------------------------------------------------------------

def test_the_code_checks_the_model_by_its_own_helper():
    assert stats_module._check_model_key(CHEAP) is None
    assert _refused(lambda: stats_module._check_model_key(CHEAP + " ")) == WORDS + "'fiction/cheap '"
    assert _refused(lambda: stats_module._check_model_key("")) == OLD_WORDS + "''"
    source = inspect.getsource(stats_module._check_model_key)
    assert source.count('_check_key(name, value)') == 1  # from v1.1203 (row CAL2): the name its words lead with
    assert inspect.signature(stats_module._check_model_key).parameters["name"].default == "model_id"
    assert source.count("if value != value.strip():  # DESIGN 4.3 v1.1200") == 1
    add = inspect.getsource(Stats.add)
    assert add.count("_check_model_key(model_id)") == 1 and '_check_key("model_id", model_id)' not in add
    assert add.index("_check_task_key(task)") < add.index("_check_model_key(model_id)") < add.index("_check_counts(")
    load = inspect.getsource(Stats.load)
    check = "if model_id != model_id.strip():  # DESIGN 4.3 v1.1200"
    assert load.count(check) == 1 and load.index("if _spaced_at(task):") < load.index(check)
    assert load.index(check) < load.index("if not (_is_int(successes) and _is_int(trials)):")


def test_the_docstring_names_the_rule():
    doc = " ".join(Stats.add.__doc__.split())
    assert doc.endswith("From v1.1200 ``model_id`` must also have no white space at either end (DESIGN 4.3 "
                        "v1.1200), checked right after ``task``'s checks.")
    assert "From v1.1132 ``task`` must also have no white space at either end (DESIGN 4.3 v1.1132)" in doc


def test_the_package_keeps_its_names_and_readme_s_package_line_stays():
    assert len(model_routing.__all__) == 93 and "_check_model_key" not in model_routing.__all__
    from test_session_route_v1_1201 import ADDED_V1_1201  # v1.1201 (row SESS4): 5 lines, all router.py
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_599 + ADDED_V1_1200 == 15_611  # from v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    lines = (ROOT / "model_routing" / "stats.py").read_text(encoding="utf-8").split("\n")
    assert len(lines) - 1 - ADDED_V1_1203 - ADDED_V1_1204 == 1563 + ADDED_V1_1200  # less v1.1203's (row CAL2) and v1.1204's (row CL1); stats.py already holds lines past 120, so only the new ones:
    assert all(len(x) <= 120 for x in lines if "v1.1200" in x or "_check_model_key" in x)
    assert "about 16,000 lines" in README.read_text(encoding="utf-8").split("\n")[4]


# --- the spec --------------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1183_s_and_v1_1203_s_follows_it():
    # named test_the_block_follows_v1_1183_s_and_ends_4_3 until v1.1203 (row CAL2), whose block follows it
    lines, at, end = _block()
    start = max(i for i in range(at) if lines[i].startswith("- v1.1183 every refusal of router.py, "))
    assert all(x.startswith("  - ") for x in lines[start + 1:at]) and at - start == 10
    assert lines[at - 1].startswith("  - Tests (tests/test_shown_package_v1_1183.py): ")
    assert lines[end].startswith("- v1.1203 a results row's `task` and `model` checked where they are read (row CAL2, ")  # from v1.1203 (row CAL2)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Order", "  - Readers", "  - Taken", "  - No major version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_stats_model_keys_v1_1200.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("`select(\"judge\")` routed to `fiction/cheap`, its reason `passes`",
                  "the `fiction/cheap` candidate was `insufficient_samples` and the primary was `fiction/strong`, at "
                  "five times the price", "`model_id must have no white space at either end, got <repr>`",
                  "`ValueError: model_id must have no white space at either end, got 'fiction/cheap '`",
                  "`<path>: model must have no white space at either end: <row>`",
                  "`model_id must be a non-empty string, got <value>`",
                  "`model 'fiction/cheap>fiction/strong ' holds '>' but is no valid cascade id`",
                  "`model 'proc:x ' starts with 'proc:' but is no valid procedure id`",
                  "exit 2 on one `error:` line, with no stats or outcomes file written",
                  "adds each matrix model's counts to a cell's `Stats` through `.add` before it builds the cell's "
                  "`Registry` of the matrix models (`_routed_router`, model_routing/evaluate.py)",
                  "which v1.1199 refused from that registry in 4.1 v1.1193's words after its counts were added",
                  "`model_id must have no white space at either end, got 'fiction/strong '`",
                  "a model part that names no registry model, such as `fiction/chaep`, is taken as at v1.1199",
                  "keeps its 93 names", "`_check_model_key(value)`", "row CAL2's",
                  "beside its `>` or its `@`, keeps 4.2 v1.1127's words, and `outcomes_from_rows` and `evaluate` "
                  "on an `Outcome` (12.1 v1.538), which check a cascade key before any `.add`, keep theirs for a "
                  "whole padded key too",
                  "v1.1133's not in this version item and 4.2 v1.1127's Keys, Messages, Not in this version and "
                  "Tests items, each where"):  # review iter-1204 should-fix 1
        assert words in text, words
    assert _refused(lambda: Stats().add("judge", "fiction/cheap ", 90, 100)) == WORDS + "'fiction/cheap '"
    assert _refused(lambda: Stats().add("judge", "proc:x ", 1, 2, cost_usd=0.1)) == WORDS + "'proc:x '"


RESTATED = [
    ("  - Not in this version: a cascade whose model its registry lacks, ", "A model key with white space at either "
     "end is still taken by `Stats`, row REG2 (to v1.1199; from v1.1200 it is refused, 4.3 v1.1200; " + MARK + ")."),
    # review iter-1204 should-fix 1
    ("  - Messages: a padded model, in the form of v1.532's words for a model ID: ", "holds '>' but is no valid "
     "cascade id` (to v1.1199; from v1.1200 a key with white space at either end is refused first, as `model_id "
     "must have no white space at either end, got ' fiction/cheap>fiction/strong@json'`, while "
     "`\"fiction/cheap>fiction/strong @json\"` keeps these words, 4.3 v1.1200; " + MARK + ")."),
    ("  - Keys: `parse_cascade_id` builds a `Cascade` ", "is still taken by `Stats`, as `Registry.load` still keeps a "
     "padded `id`, row REG2 (to v1.1199, `Registry.load` refusing a padded `id` from 4.1 v1.1193; from v1.1200 "
     "`Stats.add` and `Stats.load` refuse a key with white space at either end, one that holds `>` included, in 4.3 "
     "v1.1200's words before any cascade check, and so does `calibrate_from_results` through `.add` (from v1.1203 in "
     "4.3 v1.1203's words, naming the row, right after it reads the row's `model`; restated at v1.1203, row CAL2), "  # from v1.1203 (row CAL2)
     "while "
     "`outcomes_from_rows` and `evaluate` keep their words; " + MARK + ")."),
    ("  - Tests (tests/test_cascade_models_v1_1127.py): ", "and a padded model key still taken by `Stats.add` "
     "(to v1.1199; from v1.1200 it is refused, 4.3 v1.1200; " + MARK + ");"),
    ("  - v1.1095 the rule: ", "restated at v1.1132, row STKEY2) (from v1.1200 so is a key whose model part has it, "
     "4.3 v1.1200; " + MARK + ") (from v1.1203 `calibrate_from_results` refuses a results row whose `task` or "
     "`model` is padded in 4.3 v1.1203's words, naming the row, 4.3 v1.1203; restated at v1.1203, row CAL2). Not a "  # from v1.1203 (row CAL2)
     "breaking change by the Engineering rule"),
    ("  - v1.1095 other writers: ", "naming the row and refusing a padded value are row CAL2's (from v1.1200 a padded "
     "`model` is refused in `.add`'s words, naming no row, 4.3 v1.1200; " + MARK + ") (from v1.1203 "
     "`calibrate_from_results` checks both keys itself right after it reads them, in `.add`'s form, so each such row, "
     "one whose `task` or `model` is a JSON array or object with a string `item` or without one included, is refused "
     "in 4.3 v1.1203's words, naming the row, 4.3 v1.1203; restated at v1.1203, row CAL2)."),  # from v1.1203 (row CAL2)
    ("  - v1.1095 code and tests: ", "restated at v1.1132, row STKEY2) (to v1.1199; from v1.1200 a padded model key "
     "is refused too, 4.3 v1.1200; " + MARK + "); a `str` subclass refused as task or model"),
    ("  - v1.1132 the rule: ", "so a padded model key is still taken, row REG2 (to v1.1199; from v1.1200 it is "
     "refused, 4.3 v1.1200; " + MARK + ")."),
    ("  - v1.1132 not in this version: ", "A padded model key is still taken, row REG2 (to v1.1199; from v1.1200 it "
     "is refused, 4.3 v1.1200; " + MARK + ")."),
    ("  - v1.1132 code and tests: ", "the order of the checks; a padded model key still taken (to v1.1199; from "
     "v1.1200 it is refused, 4.3 v1.1200; " + MARK + "); "),
    ("  - v1.1133 not in this version: ", "A padded model key is still taken, row REG2 (to v1.1199; from v1.1200 it "
     "is refused, 4.3 v1.1200; " + MARK + ")."),
]


@pytest.mark.parametrize("prefix,words", RESTATED, ids=[p.split(":")[0].strip(" -") for p, _ in RESTATED])
def test_each_restated_item_is_marked(prefix, words):
    [line] = [x for x in _lines() if x.startswith(prefix)]
    assert line.count(words) == 1 and line.count(MARK) == 1


def test_the_mark_appears_twelve_times():
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 12  # the eleven items and the block's Restated item


LINE = ("- v1.1200 (2027-01-02): spec, code and tests (4.3, row STATSKEY1, SCOUT iter 1200 probe). `Stats.add` and "
        "`Stats.load` refuse a stats key whose model part has white space at either end, `fiction/cheap ` say, `.add` "
        "as `model_id must have no white space at either end, got <repr>` and `Stats.load` naming its file and the "
        "row, as 4.3 v1.1132 refuses such a task part, so "  # review iter-1204 nit 1
        "`calibrate_from_results` and `calibrate` refuse such a results row; a key naming no registry model is still "
        "taken.")
CLAUSE = ("v1.1200, spec, code and tests: `Stats.add` and `Stats.load` refuse a stats key whose model part has white "
          "space at either end, naming it, in v1.1095's words with v1.1132's added, where they took it as given, so "
          "its counts were kept where no `select` reads them while the model meant was routed past as having no trials "
          "(row STATSKEY1)")


def test_the_changelog_holds_v1_1200_and_its_clause_ends_the_status_line():
    # named test_the_changelog_ends_with_v1_1200_and_the_status_line_leads_with_it until v1.1201 (row SESS4),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1200_and_its_clause_comes_second_in_the_status_line until v1.1204 (row CL1),
    # whose clause made v1.1200's the line's last
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-5] == LINE
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1200 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert status.endswith("(row SESS4); " + CLAUSE + END)  # from v1.1204 (row CL1), the line's last
    assert status.endswith("(row STATSKEY1)" + END) and "(row RL1)" not in status and "; v1.1195, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
