"""DESIGN 4.2 v1.1150 (row TASK5, review iter-1129 nits 1 and 3, SCOUT iter 1130 probe; 4.2 v1.984, v1.986 and
v1.1136, 4.8 v1.709 and v1.1124, 4.6 v1.1109): each refusal of `Task`, `Cascade` and `Workflow` shows the value it
names by tasks.py's `_shown`, so an `int` too long for `repr`, or a value whose `__repr__` raises, is refused naming
the task or workflow and the field, where it raised the interpreter's error, or the object's own, naming neither.
Committed ahead of the code (v1.1150 red commit).
"""

import ast
import inspect
import json
import sys
from pathlib import Path

import pytest

import model_routing.tasks as tasks_module
from model_routing import Cascade, Task, Workflow, load_tasks, load_workflows

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
MARK = "restated at v1.1150, row TASK5"
LIMIT = sys.get_int_max_str_digits() if hasattr(sys, "get_int_max_str_digits") else 0
BIG = 10 ** LIMIT if LIMIT else 0  # one digit past the running limit, so its repr raises
SHOWN = "a value of type int whose repr raised"
needs_limit = pytest.mark.skipif(LIMIT == 0, reason="no int-string limit, so every int's repr returns")
CLAUSE = ("v1.1150, spec, code and tests: a `Task`'s, a `Cascade`'s and a `Workflow`'s refusals show a value by "
          "`_shown`, so an `int` too long for `repr` is refused naming the task or workflow and the field, where "
          "`Task(name=\"x\", bar=10**5000)` raised the interpreter's `Exceeds the limit (4300) for integer string "
          "conversion` (row TASK5)")
LINE = ("- v1.1150 (2026-12-27): spec, code and tests (4.2, 4.8, row TASK5, review iter-1129 nits 1 and 3). Each "
        "refusal of `Task`, `Cascade` and `Workflow` shows a value by `_shown`, its `repr` or `a value of type <type> "
        "whose repr raised`, so an `int` too long for `repr` is refused naming the task or workflow and the field; "
        "other words are kept, and a tasks file's array is still shown as a tuple. Why: `Task(name=\"x\", "
        "bar=10**5000)` raised the interpreter's integer string limit error, naming neither.")
INVALID_CLAUSE = ("; from v1.1150 each refused value is shown by `_shown`, so one whose `repr` raises is named as "
                  "`a value of type <type> whose repr raised`, by v1.1150 below (" + MARK + ")")
WORKFLOW_SENTENCE = (" From v1.1150 each refused value is shown by tasks.py's `_shown`, so an `id`, a step or a number "
                     "whose `repr` raises is named as `a value of type <type> whose repr raised` (4.2 v1.1150; "
                     + MARK + ").")


class Loud:
    """A value whose own `__repr__` raises an error that is no `ValueError`."""

    def __repr__(self):
        raise RuntimeError("no repr")


LOUD = "a value of type Loud whose repr raised"


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1150 a task's, a cascade's and a workflow's refused "
                                                         "value shown by `_shown` (row TASK5, ")]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def _task(**kw):
    kw.setdefault("bar", 0.9)
    return Task(name="x", **kw)


def _workflow(**kw):
    base = {"id": "w", "steps": ["a", "b"], "bar": 0.7}
    base.update(kw)
    return Workflow(**base)


def _refusal(build, **kw):
    with pytest.raises(ValueError) as caught:
        build(**kw)
    return str(caught.value)


TASK_CASES = [
    ("bar", lambda b: {"bar": b}, "bar must be a finite number in [0, 1] that is not a bool, got {}"),
    ("bar-", lambda b: {"bar": -b}, "bar must be a finite number in [0, 1] that is not a bool, got {}"),
    ("min_samples", lambda b: {"min_samples": -b}, "min_samples must be an int >= 1 that is not a bool, got {}"),
    ("confidence", lambda b: {"confidence": b},
     "confidence must be a finite number in (0, 1) that is not a bool, got {}"),
    ("expected_input_tokens", lambda b: {"expected_input_tokens": -b},
     "expected_input_tokens must be an int >= 0 that is not a bool, got {}"),
    ("expected_output_tokens", lambda b: {"expected_output_tokens": -b},
     "expected_output_tokens must be an int >= 0 that is not a bool, got {}"),
    ("max_fallbacks", lambda b: {"max_fallbacks": -b}, "max_fallbacks must be an int >= 0 that is not a bool, got {}"),
    ("timeout_s", lambda b: {"timeout_s": b}, "timeout_s must be a finite number above 0 that is not a bool, got {}"),
    ("fallback_below_bar", lambda b: {"fallback_below_bar": b}, "fallback_below_bar must be a bool, got {}"),
    ("failure_policy", lambda b: {"failure_policy": b},
     "failure_policy must be one of ('none', 'retry_same'), got {}"),
    ("shadow_rate", lambda b: {"shadow_rate": b},
     "shadow_rate must be a finite number in [0, 1] that is not a bool, got {}"),
    ("shadow_route", lambda b: {"shadow_route": b}, "shadow_route must be None or a non-empty str, got {}"),
    ("max_p95_ms", lambda b: {"max_p95_ms": -b},
     "max_p95_ms must be None or a finite number above 0 that is not a bool, got {}"),
    ("latency_unknown", lambda b: {"latency_unknown": b}, "latency_unknown must be one of ('allow', 'deny'), got {}"),
    ("min_self_consistency", lambda b: {"min_self_consistency": b},
     "min_self_consistency must be None or a finite number in [0, 1] that is not a bool, got {}"),
    ("min_delegation_follow", lambda b: {"min_delegation_follow": b},
     "min_delegation_follow must be None or a finite number in [0, 1] that is not a bool, got {}"),
    ("max_delegation_depth", lambda b: {"max_delegation_depth": -b},
     "max_delegation_depth must be None or an int >= 0 that is not a bool, got {}"),
    ("min_cache_hit_rate", lambda b: {"min_cache_hit_rate": b},
     "min_cache_hit_rate must be None or a finite number in [0, 1] that is not a bool, got {}"),
    ("cache_miss_calls", lambda b: {"cache_miss_calls": -b},
     "cache_miss_calls must be an int >= 1 that is not a bool, got {}"),
    ("batchable", lambda b: {"batchable": b}, "batchable must be a bool, got {}"),
    ("cascades", lambda b: {"cascades": b}, "cascades must be an iterable of Cascade, got {}"),
    ("cascade item", lambda b: {"cascades": (b,)}, "each cascade must be a Cascade, got {}"),
    ("exclude_families", lambda b: {"exclude_families": b},
     "exclude_families must be an iterable of non-empty strings, not a str or bytes, got {}"),
    ("slice value", lambda b: {"slices": {"s": {"bar": b}}}, "slice 's' has invalid bar {}"),
    ("slice key", lambda b: {"slices": {"s": {b: 1}}}, "slice 's' has unknown key {}"),
]
WORKFLOW_CASES = [
    ("bar", lambda b: {"bar": b}, "workflow 'w': bar must be a number in [0, 1] that is not a bool, got {}"),
    ("min_samples", lambda b: {"min_samples": -b},
     "workflow 'w': min_samples must be an int >= 1 that is not a bool, got {}"),
    ("confidence", lambda b: {"confidence": b},
     "workflow 'w': confidence must be a number in (0, 1) that is not a bool, got {}"),
    ("id", lambda b: {"id": b}, "workflow {}: id must be a non-empty string without '@'"),
    ("steps", lambda b: {"steps": b}, "workflow 'w': steps must be a list or tuple of task names, got {}"),
    ("step", lambda b: {"steps": ["a", b]}, "workflow 'w': each step must be a non-empty string, got {}"),
    ("checks", lambda b: {"checks": b}, "workflow 'w': checks must be a mapping of a step to the earlier step it "
                                        "checks, or a list or tuple of pairs, got {}"),
    ("check pair", lambda b: {"checks": [b]},
     "workflow 'w': each check must be a pair of a checking step and the step it checks, got {}"),
]


@needs_limit
@pytest.mark.parametrize("field,kw,words", TASK_CASES, ids=[c[0] for c in TASK_CASES])
def test_a_task_refuses_an_int_too_long_for_repr_naming_the_task_and_the_field(field, kw, words):
    assert _refusal(_task, **kw(BIG)) == "task 'x': " + words.format(SHOWN)


@pytest.mark.parametrize("field,kw,words", TASK_CASES, ids=[c[0] for c in TASK_CASES])
def test_a_task_refuses_a_value_whose_repr_raises_as_a_value_error(field, kw, words):
    if field in ("bar-", "min_samples", "expected_input_tokens", "expected_output_tokens", "max_fallbacks",
                 "max_p95_ms", "max_delegation_depth", "cache_miss_calls"):
        pytest.skip("negated, so a number alone")
    assert _refusal(_task, **kw(Loud())) == "task 'x': " + words.format(LOUD)


@needs_limit
@pytest.mark.parametrize("field,kw,words", WORKFLOW_CASES, ids=[c[0] for c in WORKFLOW_CASES])
def test_a_workflow_refuses_an_int_too_long_for_repr_naming_the_workflow_and_the_field(field, kw, words):
    assert _refusal(_workflow, **kw(BIG)) == words.format(SHOWN)


@pytest.mark.parametrize("field,kw,words", WORKFLOW_CASES, ids=[c[0] for c in WORKFLOW_CASES])
def test_a_workflow_refuses_a_value_whose_repr_raises_as_a_value_error(field, kw, words):
    if field == "min_samples":
        pytest.skip("negated, so a number alone")
    assert _refusal(_workflow, **kw(Loud())) == words.format(LOUD)


@needs_limit
def test_containers_holding_such_an_int_are_named_by_their_own_type():
    assert _refusal(_task, exclude_families=[BIG]) == (
        "task 'x': exclude_families must be an iterable of non-empty strings, not a str or bytes, got a value of "
        "type list whose repr raised, which holds " + SHOWN)
    assert _refusal(_workflow, steps=[BIG]) == (
        "workflow 'w': steps must name at least two tasks, got a value of type tuple whose repr raised")
    assert _refusal(_workflow, checks=[("b", BIG)]) == (
        "workflow 'w': check a value of type tuple whose repr raised: " + SHOWN + " is not a step")


def test_an_item_whose_repr_raises_is_named_in_the_families_words():
    assert _refusal(_task, exclude_families=["acme", Loud()]) == (
        "task 'x': exclude_families must be an iterable of non-empty strings, not a str or bytes, got a value of "
        "type list whose repr raised, which holds " + LOUD)


@needs_limit
@pytest.mark.parametrize("name", ["cheap", "strong", "signal"])
def test_a_cascade_refuses_an_int_too_long_for_repr_naming_the_field(name):
    values = {"cheap": "a/cheap", "strong": "b/strong", "signal": "s"}
    values[name] = BIG
    with pytest.raises(ValueError) as caught:
        Cascade(**values)
    assert str(caught.value) == f"cascade {name} must be a non-empty string, got {SHOWN}"


class Odd(str):
    """A `str` subclass whose `repr` raises, so a cascade's later refusals show it by `_shown`."""

    def __repr__(self):
        raise RuntimeError("no repr")


@pytest.mark.parametrize("values,words", [
    ({"cheap": Odd("a>b"), "strong": "c/d", "signal": "s"}, "cascade cheap model ID must not contain '>' or '@', got "),
    ({"cheap": Odd("a/b"), "strong": Odd("a/b"), "signal": "s"}, "cascade cheap and strong must differ, both are "),
    ({"cheap": "a/b", "strong": "c/d", "signal": Odd("S")}, "cascade signal must match [a-z0-9][a-z0-9._-]*, got "),
    ({"cheap": Odd(" a/b"), "strong": "c/d", "signal": "s"},
     "cascade cheap model ID must have no white space at either end, got "),
], ids=["holds >", "same", "signal", "padded"])
def test_a_cascade_shows_a_str_subclass_whose_repr_raises_by_shown(values, words):
    with pytest.raises(ValueError) as caught:
        Cascade(**values)
    assert str(caught.value) == words + "a value of type Odd whose repr raised"


@pytest.mark.parametrize("build,kw,message", [
    (_task, {"bar": 1.5}, "task 'x': bar must be a finite number in [0, 1] that is not a bool, got 1.5"),
    (_task, {"confidence": "0.9"},
     "task 'x': confidence must be a finite number in (0, 1) that is not a bool, got '0.9'"),
    (_task, {"max_fallbacks": -1}, "task 'x': max_fallbacks must be an int >= 0 that is not a bool, got -1"),
    (_task, {"timeout_s": float("nan")}, "task 'x': timeout_s must be a finite number above 0 that is not a bool, "
                                         "got nan"),
    (_task, {"exclude_families": ["acme", ""]}, "task 'x': exclude_families must be an iterable of non-empty "
                                                "strings, not a str or bytes, got ['acme', ''], which holds ''"),
    (_task, {"slices": {"s": {"bar": 2}}}, "task 'x': slice 's' has invalid bar 2"),
    (_task, {"batchable": 1}, "task 'x': batchable must be a bool, got 1"),
    (_workflow, {"bar": 1.5}, "workflow 'w': bar must be a number in [0, 1] that is not a bool, got 1.5"),
    (_workflow, {"id": 5}, "workflow 5: id must be a non-empty string without '@'"),
    (_workflow, {"steps": ["a"]}, "workflow 'w': steps must name at least two tasks, got ('a',)"),
    (_workflow, {"steps": ["a", "a"]}, "workflow 'w': steps name a task twice: ('a', 'a')"),
    (_workflow, {"checks": [("a", "b")]}, "workflow 'w': step 'a' checks 'b', which is not an earlier step"),
    (_workflow, {"checks": [("b", "c")]}, "workflow 'w': check ('b', 'c'): 'c' is not a step"),
], ids=lambda v: v if isinstance(v, str) else None)
def test_a_value_whose_repr_returns_keeps_its_v1_1149_words(build, kw, message):
    assert _refusal(build, **kw) == message


@needs_limit
def test_the_large_counts_the_rules_allow_still_build():
    # from v1.1156 (row TASKTOK1) the two token counts are at most 2**53 (DESIGN 4.2 v1.1156), so they build at it
    task = _task(min_samples=BIG, max_fallbacks=BIG, cache_miss_calls=BIG, expected_input_tokens=2 ** 53,
                 expected_output_tokens=2 ** 53, max_delegation_depth=BIG)
    assert task.min_samples == task.max_fallbacks == task.cache_miss_calls == BIG
    assert task.expected_input_tokens == task.expected_output_tokens == 2 ** 53  # from v1.1156 (row TASKTOK1)
    assert _workflow(min_samples=BIG).min_samples == BIG


def test_a_tasks_files_array_is_shown_as_a_tuple_and_a_workflows_files_as_a_list(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": [{"name": "x", "bar": 0.9, "confidence": [0.9]}]}), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    assert str(caught.value) == (f"{path}: task 'x': confidence must be a finite number in (0, 1) that is not a "
                                 "bool, got (0.9,)")
    path = tmp_path / "workflows.json"
    path.write_text(json.dumps({"workflows": [{"id": "w", "steps": ["a", "b"], "bar": [0.9]}]}), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        load_workflows(path)
    assert str(caught.value) == f"{path}: workflow 'w': bar must be a number in [0, 1] that is not a bool, got [0.9]"


CHECKED = {  # function: the names a refusal may still show by `!r`, each a plain `str` by then
    "_check_task_name": {"value"},
    "_check_families": {"task_name"},
    "_check_slice": {"task_name", "name"},
    "_workflow_checks": set(),
    "Cascade.__post_init__": set(),
    "Task.__post_init__": {"self.name"},
    "Workflow.__post_init__": set(),
}


def _functions():
    tree = ast.parse(inspect.getsource(tasks_module))
    found = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in CHECKED:
            found[node.name] = node
        if isinstance(node, ast.ClassDef) and node.name in ("Task", "Cascade", "Workflow"):
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == "__post_init__":
                    found[f"{node.name}.__post_init__"] = item
    assert sorted(found) == sorted(CHECKED)
    return found


def test_no_refusal_of_the_checks_shows_a_value_by_repr_but_a_checked_name():
    for name, function in _functions().items():
        shown_by_repr = set()
        for node in ast.walk(function):
            if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call):
                for part in ast.walk(node.exc):
                    if isinstance(part, ast.FormattedValue) and part.conversion == ord("r"):
                        shown_by_repr.add(ast.unparse(part.value))
        assert shown_by_repr <= CHECKED[name], (name, shown_by_repr - CHECKED[name])


def test_the_refusals_call_shown():
    calls = {name: sum(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_shown"
                       for n in ast.walk(function)) for name, function in _functions().items()}
    # from v1.1156 (row TASKTOK1) Task.__post_init__ holds 22, the token-count ceiling's refusal added
    # from v1.1183 (row SHOWN13) every refusal of tasks.py shows its value by _shown
    assert calls == {"Task.__post_init__": 47, "Workflow.__post_init__": 9, "Cascade.__post_init__": 5,
                     "_workflow_checks": 7, "_check_families": 7, "_check_slice": 8,
                     "_check_task_name": 2}  # from v1.1151 (row TASK5a): exact, review iter-1145 should-fix 2


@pytest.mark.parametrize("cls", [Task, Cascade, Workflow])
def test_each_class_docstring_names_the_rule(cls):
    doc = cls.__doc__
    assert "From v1.1150" in doc and "``_shown``" in doc and "(DESIGN 4.2 v1.1150)" in doc


def test_the_block_follows_v1_1136s_and_v1_1156s_follows_it():
    # named test_the_block_ends_4_2_after_v1_1136s until v1.1156 (row TASKTOK1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_task_confidence_v1_1136.py): ")
    assert lines[end].startswith("- v1.1156 a task's token counts at most `2**53` (row TASKTOK1, ")  # from v1.1156 (row TASKTOK1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.2 Task (`tasks.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Files", "  - Earlier sentences", "  - No major version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_task_values_shown_v1_1150.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


@needs_limit
def test_the_block_quotes_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    quoted = [_refusal(Task, name="x", bar=BIG), _refusal(_task, max_fallbacks=-BIG),
              _refusal(_task, exclude_families=[BIG]), _refusal(Workflow, id="w", steps=["a", "b"], bar=BIG)]
    with pytest.raises(ValueError) as caught:
        Cascade(BIG, "b", "s")
    quoted.append(str(caught.value))
    for words, start in zip(quoted, ["task 'x': ", "task 'x': ", "task 'x': ", "workflow 'w': ", "cascade cheap "]):
        assert words.startswith(start) and SHOWN in words and "`" + words + "`" in text, words[:80]
    assert "`budget 'b' limit_usd must be above 0, got " + SHOWN + "`" in text
    assert "`got (0.9,)`" in text and "`got [0.9]`" in text and "review iter-1129 nit 3" in text


def test_4_2s_line_of_invalid_values_ends_with_the_restated_clause():
    [line] = [x for x in _lines() if x.startswith("- Invalid values raise `ValueError` at construction: bar outside")]
    assert line.endswith("by v1.1136 below (restated at v1.1136, row TASK4)" + INVALID_CLAUSE)


def test_4_8s_workflow_item_ends_with_the_restated_sentence():
    [line] = [x for x in _lines() if x.startswith("- `@dataclass(frozen=True) class Workflow`: ")]
    assert line.endswith("(4.8 v1.1124; restated at v1.1124, row WF1)." + WORKFLOW_SENTENCE)


def test_the_mark_is_in_the_two_restated_places_and_the_blocks_restated_item():
    lines, at, end = _block()
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 3
    assert "\n".join(lines[at:end]).count("restated at v1.1150, row TASK5") == 1


def test_the_changelog_holds_v1_1150_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1150_and_the_status_line_leads_with_it until v1.1151 (row TASK5a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1150_and_its_clause_comes_second_in_the_status_line until v1.1154 (row RW2b),
    # whose clause made v1.1150's the line's last, and
    # test_the_changelog_holds_v1_1150_and_its_clause_ends_the_status_line until v1.1155 (row TIER1),
    # whose clause pushed v1.1150's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-55] == LINE
    assert line[-56].startswith("- v1.1149 (2026-12-27): ")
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
    assert sum(x.startswith("- v1.1150 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row TASK5a); v1.1150, " not in status and CLAUSE not in status  # from v1.1155 (row TIER1), whose clause pushed v1.1150's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row EST1a)" not in status and "; v1.1145, " not in status  # from v1.1204 (row CL1)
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
