"""DESIGN 4.2 v1.1156 (row TASKTOK1, SCOUT iter 1150 probe; 4.2 v1.511, v1.984, v1.1135 and v1.1150, 4.6 v1.787,
13.3): a task's `expected_input_tokens` and `expected_output_tokens`, and a slice's values of them, are `int`s from 0
to `2**53`, so a count above it is refused when the task is built, naming the task and the field, `load_tasks` names
the file and `model-routing select --tasks` prints one `error:` line, exit 2, where `10**400` built and `select` ended
in `OverflowError`; `decide_delegation`'s own copies of the task are built past the ceiling. Committed ahead of the
code (v1.1156 red commit).
"""

import contextlib
import dataclasses
import inspect
import io
import json
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import NoModelClearsBar, Registry, Router, Stats, Task, load_tasks
from model_routing import delegation, tasks as tasks_module
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MODELS = ROOT / "model_routing" / "data" / "models.json"
TASKS = ROOT / "model_routing" / "data" / "example_tasks.json"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
TASK = "faithfulness_judge"
PARENT = "anthropic/claude-haiku-5.5"
FIELDS = ["expected_input_tokens", "expected_output_tokens"]
CEILING = 2 ** 53
ABOVE = [2 ** 53 + 1, 10 ** 400]
ABOVE_IDS = ["2**53+1", "10**400"]
CLAUSE = ("v1.1156, spec, code and tests: a task's `expected_input_tokens` and `expected_output_tokens`, and a "
          "slice's values of them, are `int`s from 0 to `2**53`, so a count above it is refused naming the task and "
          "the field, where `10**400` built and `select` ended in `OverflowError` (row TASKTOK1)")
LINE = ("- v1.1156 (2026-12-29): spec, code and tests (4.2, row TASKTOK1). A task's `expected_input_tokens` and "
        "`expected_output_tokens`, and a slice's values of them, are `int`s from 0 to `2**53`, so a count above it is "
        "refused when the task is built, naming the task and the field, and `model-routing select --tasks` prints one "
        "`error:` line, exit 2, where `10**400` built and `select` ended in `OverflowError`.")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1156 ")]
    assert len(at) == 1
    end = at[0] + 1
    while lines[end].startswith("  - "):
        end += 1
    return at[0], lines[at[0]:end]


def _ceiling_words(name, field, shown):
    return f"task {name!r}: {field} must be an int from 0 to 2**53, got {shown}"


def _limit():
    get = getattr(sys, "get_int_max_str_digits", None)
    return 0 if get is None else get()


def _write(tmp_path, change):
    doc = json.loads(TASKS.read_text(encoding="utf-8"))
    rows = [r for r in doc["tasks"] if r["name"] == TASK]
    assert len(rows) == 1
    change(rows[0])
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def _bundled_task():
    return load_tasks(TASKS)[TASK]


@pytest.mark.parametrize("field", FIELDS)
def test_a_count_of_2_53_is_kept_on_the_task_and_in_a_slice(field):
    assert getattr(Task("t", 0.5, **{field: CEILING}), field) == CEILING
    assert Task("t", 0.5, slices={"s": {field: CEILING}}).slices["s"][field] == CEILING


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("value", ABOVE, ids=ABOVE_IDS)
def test_a_count_above_2_53_is_refused_naming_the_task_and_the_field(field, value):
    with pytest.raises(ValueError) as caught:
        Task("t", 0.5, **{field: value})
    assert str(caught.value) == _ceiling_words("t", field, repr(value))
    assert type(caught.value) is ValueError and caught.value.__context__ is None


def test_the_message_gives_the_digits():
    with pytest.raises(ValueError) as caught:
        Task("t", 0.5, expected_input_tokens=2 ** 53 + 1)
    assert str(caught.value) == "task 't': expected_input_tokens must be an int from 0 to 2**53, got 9007199254740993"


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("value", ABOVE, ids=ABOVE_IDS)
def test_a_slice_value_above_2_53_is_refused_naming_the_task_the_slice_and_the_field(field, value):
    with pytest.raises(ValueError) as caught:
        Task("t", 0.5, slices={"long": {field: value}})
    assert str(caught.value) == f"task 't': slice 'long' has invalid {field} {value!r}"


@pytest.mark.skipif(_limit() == 0, reason="no repr limit on this interpreter")
@pytest.mark.parametrize("field", FIELDS)
def test_a_count_past_the_repr_limit_is_refused_by_shown(field):
    value = 10 ** _limit()
    with pytest.raises(ValueError) as caught:
        Task("t", 0.5, **{field: value})
    assert str(caught.value) == _ceiling_words("t", field, "a value of type int whose repr raised")
    with pytest.raises(ValueError) as caught:
        Task("t", 0.5, slices={"s": {field: value}})
    assert str(caught.value) == f"task 't': slice 's' has invalid {field} a value of type int whose repr raised"


def test_both_counts_above_the_ceiling_are_refused_naming_the_input_count():
    with pytest.raises(ValueError) as caught:
        Task("t", 0.5, expected_input_tokens=10 ** 400, expected_output_tokens=10 ** 400)
    assert str(caught.value) == _ceiling_words("t", "expected_input_tokens", repr(10 ** 400))


def test_an_input_count_v1_984_refuses_is_named_before_an_output_count_above_the_ceiling():
    with pytest.raises(ValueError) as caught:
        Task("t", 0.5, expected_input_tokens=-1, expected_output_tokens=10 ** 400)
    assert str(caught.value) == "task 't': expected_input_tokens must be an int >= 0 that is not a bool, got -1"


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("value", [-1, True, 1.0, float(2 ** 53)], ids=["-1", "True", "1.0", "2.0**53"])
def test_v1_984s_controls_keep_their_words(field, value):
    with pytest.raises(ValueError) as caught:
        Task("t", 0.5, **{field: value})
    assert str(caught.value) == f"task 't': {field} must be an int >= 0 that is not a bool, got {value!r}"
    with pytest.raises(ValueError) as caught:
        Task("t", 0.5, slices={"s": {field: value}})
    assert str(caught.value) == f"task 't': slice 's' has invalid {field} {value!r}"


def test_max_fallbacks_gets_no_ceiling_and_routes_as_a_count_past_the_candidates():
    registry = Registry.load(MODELS)
    stats = Stats()
    for model in registry.models:
        stats.add("t", model.id, 100, 100)
    task = dataclasses.replace(_bundled_task(), name="t")
    huge = dataclasses.replace(task, max_fallbacks=10 ** 400)
    assert huge.max_fallbacks == 10 ** 400
    many = dataclasses.replace(task, max_fallbacks=len(registry) + 1)
    one = Router(registry, {"t": huge}, stats).select("t")
    two = Router(registry, {"t": many}, stats).select("t")
    assert one.primary == two.primary and one.fallbacks == two.fallbacks and len(one.fallbacks) >= 2


@pytest.mark.parametrize("field", FIELDS)
def test_select_at_the_ceiling_reaches_what_it_reached(field):
    registry = Registry.load(MODELS)
    task = dataclasses.replace(_bundled_task(), **{field: CEILING})
    with pytest.raises(NoModelClearsBar) as caught:
        Router(registry, {TASK: task}, Stats()).select(TASK)
    assert str(caught.value) == "no model clears the bar 0.85 for task 'faithfulness_judge'"


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("value", ABOVE, ids=ABOVE_IDS)
def test_load_tasks_names_the_file(tmp_path, field, value):
    path = _write(tmp_path, lambda row: row.__setitem__(field, value))
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    assert str(caught.value) == f"{path}: " + _ceiling_words(TASK, field, repr(value))


@pytest.mark.parametrize("field", FIELDS)
def test_load_tasks_names_the_file_for_a_slice(tmp_path, field):
    path = _write(tmp_path, lambda row: row.__setitem__("slices", {"long": {field: 2 ** 53 + 1}}))
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    assert str(caught.value) == f"{path}: task {TASK!r}: slice 'long' has invalid {field} 9007199254740993"


@pytest.mark.parametrize("field", FIELDS)
def test_load_tasks_keeps_a_count_of_2_53(tmp_path, field):
    path = _write(tmp_path, lambda row: row.__setitem__(field, CEILING))
    assert getattr(load_tasks(path)[TASK], field) == CEILING


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("value", ABOVE, ids=ABOVE_IDS)
def test_select_prints_one_error_line_and_exits_2(tmp_path, field, value):
    path = _write(tmp_path, lambda row: row.__setitem__(field, value))
    code, out, err = _run(["select", TASK, "--tasks", str(path)])
    assert code == 2 and out == "" and err.count("\n") == 1
    assert err == f"error: {path}: " + _ceiling_words(TASK, field, repr(value)) + "\n"
    assert "Traceback" not in err and "OverflowError" not in err


def test_select_at_the_ceiling_exits_as_the_bundled_file_does(tmp_path):
    path = _write(tmp_path, lambda row: row.__setitem__("expected_input_tokens", CEILING))
    code, _, err = _run(["select", TASK, "--tasks", str(path)])
    bundled_code, _, _ = _run(["select", TASK, "--tasks", str(TASKS)])
    assert code == bundled_code == 3 and "OverflowError" not in err


# a brief of 2**60 was reached here too until v1.1167 (row DELOVF1), which refuses it: the test after these two
@pytest.mark.parametrize("brief", [2 ** 53], ids=["2**53"])
@pytest.mark.parametrize("calls", [1, 2])
def test_delegation_sums_past_the_ceiling_are_reached_as_at_v1_1155(brief, calls):
    router = Router(Registry.load(MODELS), {TASK: _bundled_task()}, Stats())
    with pytest.raises(NoModelClearsBar) as caught:
        router.decide_delegation(TASK, parent_model=PARENT, context_tokens=1000, brief_tokens=brief,
                                 result_tokens=10, work_calls=calls)
    assert str(caught.value) == "no way to do task 'faithfulness_judge' inline or delegated"


@pytest.mark.parametrize("brief", [2 ** 53], ids=["2**53"])
@pytest.mark.parametrize("calls", [1, 2])
def test_delegation_sums_past_the_ceiling_decide_as_at_v1_1155_with_clearing_stats(brief, calls):
    registry = Registry.load(MODELS)
    stats = Stats()
    for model in registry.models:
        stats.add(TASK, model.id, 100, 100)
    router = Router(registry, {TASK: _bundled_task()}, stats)
    decision = router.decide_delegation(TASK, parent_model=PARENT, context_tokens=1000, brief_tokens=brief,
                                        result_tokens=10, work_calls=calls)
    assert (decision.mode, decision.model, decision.reason) == ("inline", PARENT, "only_parent_clears")


@pytest.mark.parametrize("clearing", [False, True], ids=["empty-stats", "clearing-stats"])
@pytest.mark.parametrize("calls", [1, 2])
def test_a_brief_of_2_60_is_refused_from_v1_1167(clearing, calls):
    registry = Registry.load(MODELS)
    stats = Stats()
    for model in registry.models if clearing else ():
        stats.add(TASK, model.id, 100, 100)
    router = Router(registry, {TASK: _bundled_task()}, stats)
    with pytest.raises(ValueError) as caught:
        router.decide_delegation(TASK, parent_model=PARENT, context_tokens=1000, brief_tokens=2 ** 60,
                                 result_tokens=10, work_calls=calls)
    assert str(caught.value) == "brief_tokens must be an integer from 0 to 2**53, got 1152921504606846976"


def test_an_input_count_at_the_ceiling_routes_where_the_call_states_its_prompt_size():
    registry = Registry.load(MODELS)
    stats = Stats()
    for model in registry.models:
        stats.add(TASK, model.id, 100, 100)
    task = dataclasses.replace(_bundled_task(), expected_input_tokens=CEILING)
    router = Router(registry, {TASK: task}, stats)
    decision = router.select(TASK, prompt_tokens=100)
    assert decision.primary == "openai/gpt-6-luna"
    with pytest.raises(NoModelClearsBar):
        router.select(TASK)
    with pytest.raises(ValueError):
        dataclasses.replace(task, expected_input_tokens=CEILING + 1)


def test_the_bundled_tasks_file_loads_as_it_did():
    loaded = load_tasks(TASKS)
    assert len(loaded) == 8
    assert max(max(t.expected_input_tokens, t.expected_output_tokens) for t in loaded.values()) == 89000


def test_the_code_checks_the_ceiling():
    assert tasks_module._MAX_TOKENS == 2 ** 53
    post = inspect.getsource(Task.__post_init__)
    assert "_MAX_TOKENS" in post and "DESIGN 4.2 v1.1156" in post
    assert "_MAX_TOKENS" in inspect.getsource(tasks_module._check_slice)
    source = inspect.getsource(delegation)
    assert "replace(task, expected_input_tokens=" not in source
    assert source.count("_sized(task, ") == 2 and "def _sized(" in source


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def test_the_block_follows_v1_1150s_tests_item_and_v1_1157s_follows_it():
    # named test_the_block_ends_4_2_after_v1_1150s_tests_item until v1.1157 (row DELEV1), whose block follows it
    at, block = _block()
    lines = _lines()
    assert lines[at - 1].startswith("  - Tests (tests/test_task_values_shown_v1_1150.py): ")
    assert lines[at + len(block)].startswith("- v1.1157 the delegation evaluator's token counts at most `2**53` "
                                             "(row DELEV1, ")  # from v1.1157 (row DELEV1)
    assert block[0].startswith("- v1.1156 a task's token counts at most `2**53` (row TASKTOK1, SCOUT iter 1150 probe; "
                               "4.2 v1.511, v1.984, v1.1135 and v1.1150, 4.6 v1.787, 13.3): to v1.1155 `Task` checked ")
    heads = [x.split(":")[0] for x in block[1:]]
    assert heads == ["  - Rule", "  - Order", "  - Messages", "  - Delegation", "  - No major version",
                     "  - Not in this version", "  - Unchanged", "  - Code",
                     "  - Tests (tests/test_task_tokens_ceiling_v1_1156.py)"]
    text = "\n".join(block)
    assert _no_dash(text) and all(len(x.encode("utf-8")) <= 6000 for x in block)


def test_the_block_states_the_words_the_code_gives():
    _, block = _block()
    text = "\n".join(block)
    for words in ("`OverflowError: int too large to convert to float` from `Model.cost`",
                  "ended in a Python traceback, exit 1",
                  "is an `int` from 0 to `2**53` that is not a `bool`, the ceiling 4.6 v1.787 sets",
                  "`2**53` itself is kept.",
                  "`Task(\"t\", 0.5, max_fallbacks=10**400)` builds",
                  "is refused naming `expected_input_tokens`",
                  "`task '<name>': <field> must be an int from 0 to 2**53, got <value>`",
                  "`task 't': expected_input_tokens must be an int from 0 to 2**53, got 9007199254740993`",
                  "`task '<name>': slice '<slice>' has invalid <field> <value>`",
                  "`<path>: task '<name>': ...` (v1.1135)",
                  "print it on one `error:` line on stderr and exit 2, nothing on stdout",
                  "`no way to do task 'faithfulness_judge' inline or delegated`",
                  "the largest bundled `context_window`, 1,050,000",
                  "and an input count above it only there or where the call stated its prompt's size, by "
                  "`select`'s `prompt_tokens`, which `Executor.call` always passes",
                  "decides `inline` on `anthropic/claude-haiku-5.5`, reason `only_parent_clears`",
                  "`_router` in model_routing/delegation_eval.py builds from the median input and output counts",
                  "no such count reaches `Model.cost` past a float's range",
                  "largest count is 89,000",
                  "keeps its 93 names",
                  "`_MAX_TOKENS = 2 ** 53`",
                  "From v1.1167 a `brief_tokens` of `2**60` is refused, `brief_tokens must be an integer from 0 to "
                  "2**53, got 1152921504606846976`, and one of `2**53` reaches both as here (13.1 v1.1167; "
                  "restated at v1.1167)."):
        assert text.count(words) == 1, words


def test_the_block_numbers_hold():
    registry = Registry.load(MODELS)
    assert max(m.context_window for m in registry.models) == 1_050_000
    assert CEILING // 1_050_000 > 8_500_000_000 and f"{CEILING:.1e}" == "9.0e+15"


def test_the_changelog_holds_v1_1156_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1156_and_the_status_line_leads_with_it until v1.1157 (row DELEV1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1156_and_its_clause_comes_second_in_the_status_line until v1.1160 (row EVTOK1),
    # whose clause made v1.1156's the line's last, and
    # test_the_changelog_holds_v1_1156_and_its_clause_ends_the_status_line until v1.1161 (row STCNT1),
    # whose clause pushed v1.1156's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-49] == LINE
    assert line[-50].startswith("- v1.1155 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1156 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row DELEV1); v1.1156, " not in status and CLAUSE not in status  # from v1.1161 (row STCNT1), whose clause pushed v1.1156's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row TASK5a)" not in status and "; v1.1151, " not in status  # from v1.1204 (row CL1)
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
