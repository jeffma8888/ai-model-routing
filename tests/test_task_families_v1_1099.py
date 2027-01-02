"""DESIGN 4.2 v1.1099 (row FAMEX1, SCOUT iter 1080 probe; 4.2, 5.2 rule 2, 5.2 v1.1091, 13.4): a task's
`exclude_families` is an iterable of non-empty strings that is not a `str` or `bytes`, v1.1091's rule for
`exclude_models`, checked when the task is built and naming the task and the value, so `exclude_families="small"`
fails when the task is built where to v1.1098 it was read letter by letter and the call was routed to, paid and
recorded on the family it names. A family no registry holds, a duplicate and a padded item are taken. Committed ahead
of the code (v1.1099 red commit).
"""

import contextlib
import inspect
import io
import json
from collections import namedtuple
from pathlib import Path

import pytest

import model_routing
from model_routing import Completion, Executor, FakeProvider, Model, Monitor, Registry, Router, Stats, Task
from model_routing.cli import main
from model_routing.demo import run_demo
from model_routing.router import _exclusions
from model_routing.tasks import load_tasks

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WORDS = "exclude_families must be an iterable of non-empty strings, not a str or bytes, got "
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
MESSAGES = [{"role": "user", "content": "hi"}]
DEMO_TASK = "demo_faithfulness_judge"
MARK = "(restated at v1.1099, row FAMEX1)"
Pair = namedtuple("Pair", "first second")
# value, the end of the message after WORDS
BAD = [
    ("small", "'small'"),
    ("", "''"),
    (b"small", "b'small'"),
    (5, "5"),
    (5.0, "5.0"),
    (None, "None"),
    (True, "True"),
    ([5], "[5], which holds 5"),
    ([""], "[''], which holds ''"),
    (("small", None), "('small', None), which holds None"),
    (["small", b"big"], "['small', b'big'], which holds b'big'"),
    ([["small"]], "[['small']], which holds ['small']"),
]
IDS = ["str", "empty-str", "bytes", "int", "float", "None", "bool", "int-item", "empty-item", "None-item",
       "bytes-item", "list-item"]
# JSON value, the end of the message after WORDS once load_tasks has made an array a tuple
BAD_JSON = [
    ("small", "'small'"),
    ("", "''"),
    (5, "5"),
    (True, "True"),
    (None, "None"),
    ([5], "(5,), which holds 5"),
    ([""], "('',), which holds ''"),
    (["small", None], "('small', None), which holds None"),
    ([["small"]], "(['small'],), which holds ['small']"),  # load_tasks makes the outer array a tuple alone
]
JSON_IDS = ["string", "empty-string", "number", "true", "null", "number-item", "empty-item", "null-item", "array-item"]


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def message(name, tail):
    return f"task {name!r}: " + WORDS + tail


def _registry():
    return Registry([Model(id=CHEAP, family="small", price_in=1.0, price_out=2.0, context_window=8000),
                     Model(id=STRONG, family="big", price_in=5.0, price_out=10.0, context_window=8000)])


def _stats():
    stats = Stats()
    stats.add("judge", CHEAP, 90, 100)
    stats.add("judge", STRONG, 95, 100)
    return stats


def _executor(task):
    calls = []
    provider = FakeProvider({m: (lambda m: lambda _: calls.append(m) or Completion("ok", 1, 1))(m)
                             for m in (CHEAP, STRONG)})
    monitor = Monitor()
    ex = Executor(Router(_registry(), {"judge": task}, _stats()), provider, monitor=monitor)
    return ex, calls, monitor


def _tasks_file(tmp_path, value):
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": [{"name": "judge", "bar": 0.7, "min_samples": 10,
                                           "exclude_families": value}]}), encoding="utf-8")
    return path


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    return out


def select(demo, tasks_path):
    return run(["select", DEMO_TASK, "--flavor", "cost_effective", "--registry", str(demo / "models.json"),
                "--tasks", str(tasks_path), "--stats", str(demo / "stats.json"), "--json"])


def demo_tasks_with(demo, tmp_path, value):
    raw = json.loads((demo / "tasks.json").read_text(encoding="utf-8"))
    assert [t["name"] for t in raw["tasks"]] == [DEMO_TASK] and raw["tasks"][0]["exclude_families"] == []
    raw["tasks"][0]["exclude_families"] = value
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


# --- refused --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value, tail", BAD, ids=IDS)
def test_task_refuses_the_value_naming_the_task_and_the_value(value, tail):
    with pytest.raises(ValueError) as caught:
        Task(name="judge", bar=0.7, min_samples=10, exclude_families=value)
    assert str(caught.value) == message("judge", tail)


def test_a_generators_bad_item_is_named_though_its_repr_names_none():
    with pytest.raises(ValueError) as caught:
        Task(name="judge", bar=0.7, exclude_families=(x for x in ["small", 5]))
    text = str(caught.value)
    assert text.startswith(message("judge", "<generator object ")) and text.endswith(", which holds 5")


def test_the_first_bad_item_in_order_is_named():
    with pytest.raises(ValueError) as caught:
        Task(name="judge", bar=0.7, exclude_families=["small", "", 5])
    assert str(caught.value) == message("judge", "['small', '', 5], which holds ''")


@pytest.mark.parametrize("value, tail", BAD_JSON, ids=JSON_IDS)
def test_load_tasks_passes_the_refusal_on_with_the_same_words(tmp_path, value, tail):
    path = _tasks_file(tmp_path, value)
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    assert str(caught.value) == f"{path}: " + message("judge", tail)  # the task, and from v1.1135 the file first (row TASK3)


@pytest.mark.parametrize("value", ["small", (x for x in ["small"]), ["small"]], ids=["str", "generator", "list"])
def test_the_probe_str_is_refused_where_the_list_form_excludes_the_family(value):
    if isinstance(value, str):
        with pytest.raises(ValueError, match="^task 'judge': exclude_families must be an iterable "):
            Task(name="judge", bar=0.7, min_samples=10, exclude_families=value)
        return
    task = Task(name="judge", bar=0.7, min_samples=10, exclude_families=value)
    assert task.exclude_families == ("small",)
    decision = Router(_registry(), {"judge": task}, _stats()).select("judge")
    assert decision.primary == STRONG  # v1.1098: the str gave fiction/cheap, reason passes
    reasons = {c.model_id: c.reason for c in decision.candidates}
    assert reasons == {CHEAP: "excluded_family", STRONG: "passes"}


def test_the_probe_call_is_never_made_and_the_list_form_calls_the_other_family(tmp_path):
    path = _tasks_file(tmp_path, "small")
    with pytest.raises(ValueError) as caught:
        ex, calls, monitor = _executor(load_tasks(path)["judge"])
        ex.call("judge", MESSAGES)  # v1.1098: one provider call on fiction/cheap, returned and recorded
    assert str(caught.value).startswith(f"{path}: task 'judge': exclude_families must be ")  # from v1.1135 (row TASK3): the file first
    # load_tasks raises, so no executor or provider is ever built (review iter-1081 nit 1)
    ex, calls, monitor = _executor(load_tasks(_tasks_file(tmp_path, ["small"]))["judge"])
    result = ex.call("judge", MESSAGES)
    assert result.model == STRONG and calls == [STRONG] and [r["model"] for r in monitor.records] == [STRONG]


@pytest.mark.parametrize("value, tail", [("small", "'small'"), (5, "5"), (None, "None"), ([""], "('',), which holds ''")],
                         ids=["string", "number", "null", "empty-item"])
def test_select_exits_2_with_one_error_line_naming_the_task(demo, tmp_path, value, tail):
    code, out, err = select(demo, demo / "tasks.json")
    assert (code, err) == (0, "")  # the plain file still selects
    path = demo_tasks_with(demo, tmp_path, value)
    code, out, err = select(demo, path)
    assert (code, out, err) == (2, "", f"error: {path}: " + message(DEMO_TASK, tail) + "\n")  # from v1.1135 (row TASK3): the file first


# --- taken ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value, stored", [
    ((), ()),
    (["small"], ("small",)),
    (("small", "big"), ("small", "big")),
    ({"small"}, ("small",)),
    (frozenset({"small"}), ("small",)),
    ({"small": 1}, ("small",)),
    ((x for x in ["small", "big"]), ("small", "big")),
    (iter(["small"]), ("small",)),
    (("nobody",), ("nobody",)),
    (("small", "small"), ("small", "small")),
    (("Small", "small"), ("Small", "small")),  # " small" until v1.1100 (row FAM1)
    (Pair("small", "big"), ("small", "big")),
], ids=["empty", "list", "tuple", "set", "frozenset", "mapping", "generator", "iterator", "unknown", "duplicate",
        "case", "namedtuple"])  # a tuple subclass now stored as a plain tuple
def test_the_values_the_rule_allows_are_stored_as_a_tuple(value, stored):
    task = Task(name="judge", bar=0.7, exclude_families=value)
    assert task.exclude_families == stored and type(task.exclude_families) is tuple


def test_an_item_in_another_case_is_matched_as_given():
    # named test_a_padded_item_is_matched_as_given, its item " small", until v1.1100 (row FAM1), which refuses it
    task = Task(name="judge", bar=0.7, min_samples=10, exclude_families=("Small",))
    decision = Router(_registry(), {"judge": task}, _stats()).select("judge")
    assert decision.primary == CHEAP  # no model's family is "Small", so none is excluded


@pytest.mark.parametrize("value", [v for v, _ in BAD], ids=IDS)
def test_the_words_are_v1_1091s_for_exclude_models_with_the_task_and_the_field_named(value):
    # review iter-1081 nit 4: _check_families keeps _exclusions' rule, so the two refusals stay alike
    with pytest.raises(ValueError) as task_error:
        Task(name="judge", bar=0.7, exclude_families=value)
    with pytest.raises(ValueError) as router_error:
        _exclusions(value)
    words = str(router_error.value)
    assert words.startswith("exclude_models must be ")
    assert str(task_error.value) == "task 'judge': exclude_families" + words[len("exclude_models"):]


def test_the_default_is_still_the_empty_tuple_and_a_task_stays_hashable():
    task = Task(name="judge", bar=0.7)
    assert task.exclude_families == () and hash(task) == hash(Task(name="judge", bar=0.7))
    assert Task(name="judge", bar=0.7, exclude_families=["a"]) == Task(name="judge", bar=0.7, exclude_families=("a",))


@pytest.mark.parametrize("value, stored", [(["small", "big"], ("small", "big")), ({"small": True}, ("small",)),
                                           ([], ())], ids=["array", "object", "empty-array"])
def test_load_tasks_takes_an_array_and_an_object(tmp_path, value, stored):
    assert load_tasks(_tasks_file(tmp_path, value))["judge"].exclude_families == stored


# --- order and code -------------------------------------------------------------------------------------------

def test_the_check_comes_after_confidence_and_before_the_token_counts():
    with pytest.raises(ValueError, match="^task 't': bar must be "):
        Task("t", bar=float("nan"), exclude_families="small")
    with pytest.raises(ValueError, match="^task 't': confidence must be "):
        Task("t", bar=0.5, confidence=2.0, exclude_families="small")
    with pytest.raises(ValueError, match="^task 't': exclude_families must be "):
        Task("t", bar=0.5, exclude_families="small", expected_input_tokens=float("nan"))
    with pytest.raises(ValueError, match="^task 't': exclude_families must be "):
        Task("t", bar=0.5, exclude_families=5, on_no_model="nope")


def test_the_code_checks_by_check_families_after_confidence():
    body = inspect.getsource(Task.__post_init__)
    check = 'object.__setattr__(self, "exclude_families", _check_families(self.name, self.exclude_families))'
    assert body.count(check) == 1 and body.count("exclude_families") == 2
    assert body.index("confidence must be a finite number in (0, 1)") < body.index(check) < body.index(  # from v1.1136 (row TASK4)
        '"expected_input_tokens", ')
    from model_routing import tasks
    source = inspect.getsource(tasks._check_families)
    assert "DESIGN 4.2 v1.1099" in source and "isinstance(value, (str, bytes))" in source


def test_the_docstring_names_the_rule():
    doc = " ".join(Task.__doc__.split())
    assert ("``exclude_families`` is the families rule 2 of 5.2 rules out, an iterable of non-empty strings that is "
            "not a str or bytes, stored as a tuple (DESIGN 4.2 v1.1099)." in doc)


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


# --- spec -----------------------------------------------------------------------------------------------------

def _section(start, end):
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index(start):text.index(end)]


def test_the_invalid_values_line_gains_a_third_last_clause():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    found = [x for x in lines if x.startswith("- Invalid values raise `ValueError` at construction: ")]
    assert len(found) == 1
    assert ("(restated at v1.986, row TASK2); from v1.1099 `exclude_families` must be an iterable "
            "of non-empty strings that is not a `str` or `bytes`, by v1.1099 below " + MARK
            + "; from v1.1106 ") in found[0]  # from v1.1106 (row TASKN1), whose restated clause follows it
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 1 and _section("### 4.2 ", "### 4.3 ").count(MARK) == 1


def test_rule_2_points_to_the_block():
    lines = _section("### 5.2 ", "### 5.3 ").split("\n")
    assert lines.count("2. family in `task.exclude_families`: `excluded_family` (from v1.1099 an iterable of "
                       "non-empty strings that is not a `str` or `bytes`, checked when the task is built, 4.2 "
                       "v1.1099)") == 1


def test_13_4_rule_1_points_to_the_block():
    # review iter-1081 should-fix 1: the parent check reads the same field as 5.2 rule 2
    lines = _section("### 13.4 ", "### 13.5 ").split("\n")
    assert lines.count("1. the parent's family is in `task.exclude_families`: `parent_excluded_family` (from "
                       "v1.1099 an iterable of non-empty strings that is not a `str` or `bytes`, checked when the "
                       "task is built, 4.2 v1.1099)") == 1


def _block():
    lines = _section("### 4.2 ", "### 4.3 ").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1099 a task's excluded families are checked when it "
                                                          "is built (row FAMEX1, SCOUT iter 1080 probe; ")]
    return lines, at


def test_the_block_follows_v1_986s_tests_item_before_v1_1106():
    # named test_the_block_ends_4_2_after_v1_986s_tests_item until v1.1106 (row TASKN1), whose item follows it
    lines, at = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_task_timeout_v1_986.py): ")
    stop = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))  # from v1.1106
    subs = [x[4:].split(":", 1)[0] for x in lines[at + 1:stop]]
    assert subs == ["Rule", "Messages", "Taken", "Commands", "No major version", "Unchanged", "Restated in place",
                    "Code", "Tests (tests/test_task_families_v1_1099.py)"]
    assert lines[at + 1 + len(subs)].startswith("- v1.1106 a task's name is a non-empty string ")  # from v1.1106
    for x in lines[at:at + 1 + len(subs)]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    body = "\n".join(lines[at:at + 11])
    for word in ("`exclude_families=\"small\"` was stored as `('s', 'm', 'a', 'l', 'l')`",
                 "`Executor.call` made its one provider call on `fiction/cheap`",
                 "`task '<name>': exclude_families must be an iterable of non-empty strings, not a str or bytes, got "
                 "<value>`", "followed by `, which holds <item>`",
                 "`task 'judge': exclude_families must be an iterable of non-empty strings, not a str or bytes, got "
                 "'small'`", "got (5,), which holds 5`", "right after `confidence` and before the token counts",
                 "not the file, row TASK3 (from v1.1135 it names the file first",  # "row TASK3" until v1.1135 (row TASK3)
                 "row REG2", "(4.1 checks no form, row FAM1)", "keeps its 93 names",
                 "`_check_families(name, value)`",  # the row FAM1 pin from v1.1100, whose restated sentence names it too
                 "marked restated at v1.1099, row FAMEX1", "rule 1 of 13.4", "review iter-1081 should-fix 1",
                 "a plain `tuple` even for a tuple subclass"):
        assert body.count(word) == 1, word
    for value, tail in BAD:
        with pytest.raises(ValueError) as caught:
            Task(name="judge", bar=0.7, exclude_families=value)
        assert str(caught.value) == message("judge", tail)
    assert MARK not in body


LINE = ("- v1.1099 (2026-12-23): spec, code and tests (4.2, row FAMEX1, SCOUT iter 1080 probe). `Task` refuses an "
        "`exclude_families` that is a `str` or `bytes`, is no iterable or holds an item that is no non-empty `str`, "
        "with a `ValueError` naming the task and the value in v1.1091's words for `exclude_models`, so `\"small\"` is "
        "no longer read letter by letter to route, pay and record on the family it names; `load_tasks` passes it on. A "
        "family no registry holds, a duplicate and a padded item are taken.")
CLAUSE = ("v1.1099, spec, code and tests: `Task` refuses an `exclude_families` that is a `str` or `bytes`, is no "
          "iterable or holds an item that is no non-empty `str`, naming the task and the value, so `\"small\"` is no "
          "longer read letter by letter to route, pay and record on the family it names, in `Task(...)` and through "
          "`load_tasks` (row FAMEX1)")


def test_the_changelog_holds_v1_1099_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1099_and_the_status_line_leads_with_it until v1.1100 (row FAM1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1099_and_its_clause_comes_second_in_the_status_line until v1.1103 (row HEALTH3),
    # whose clause made v1.1099's the line's last, and
    # test_the_changelog_holds_v1_1099_and_its_clause_ends_the_status_line until v1.1104 (row HEALTH3c),
    # whose clause pushed v1.1099's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-106] == LINE
    assert line[-107].startswith("- v1.1098 (2026-12-23): ")
    assert line[-105].startswith("- v1.1100 (2026-12-23): ")  # from v1.1100 (row FAM1)
    assert line[-104].startswith("- v1.1101 (2026-12-23): ")  # from v1.1101 (row CAL3d)
    assert line[-103].startswith("- v1.1102 (2026-12-23): ")  # from v1.1102 (row STKEY1a)
    assert line[-102].startswith("- v1.1103 (2026-12-24): ")  # from v1.1103 (row HEALTH3)
    assert line[-101].startswith("- v1.1104 (2026-12-24): ")  # from v1.1104 (row HEALTH3c)
    assert line[-100].startswith("- v1.1105 (2026-12-24): ")  # from v1.1105 (row HEALTH3d)
    assert line[-99].startswith("- v1.1106 (2026-12-24): ")  # from v1.1106 (row TASKN1)
    assert line[-98].startswith("- v1.1107 (2026-12-24): ")  # from v1.1107 (row CI38a)
    assert line[-97].startswith("- v1.1108 (2026-12-25): ")  # from v1.1108 (row BUD1)
    assert line[-96].startswith("- v1.1109 (2026-12-25): ")  # from v1.1109 (row BUD2)
    assert line[-95].startswith("- v1.1110 (2026-12-25): ")  # from v1.1110 (row TASKN2)
    assert line[-94].startswith("- v1.1111 (2026-12-25): ")  # from v1.1111 (row TASKN3)
    assert line[-93].startswith("- v1.1112 (2026-12-25): ")  # from v1.1112 (row TASKN2a)
    assert line[-92].startswith("- v1.1113 (2026-12-25): ")  # from v1.1113 (row HEALTH3f)
    assert line[-91].startswith("- v1.1114 (2026-12-25): ")  # from v1.1114 (row SLICE1)
    assert line[-90].startswith("- v1.1115 (2026-12-25): ")  # from v1.1115 (row SLICE2)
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
    assert sum(x.startswith("- v1.1099 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row FAM1); v1.1099, " not in status and CLAUSE not in status  # from v1.1104 (row HEALTH3c), whose clause pushed v1.1099's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row JSONV1b)" not in status and "; v1.1094, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1095, " not in status and "(row STKEY1)" not in status  # from v1.1100 (row FAM1)
    assert "; v1.1096, " not in status and "(row EXEC3b)" not in status  # from v1.1101 (row CAL3d)
    assert "; v1.1097, " not in status and "(row MSG1d)" not in status  # from v1.1102 (row STKEY1a)
    assert "; v1.1098, " not in status and "(row CAL3c)" not in status  # from v1.1103 (row HEALTH3)
    assert "; v1.1099, " not in status and "(row FAMEX1)" not in status  # from v1.1104 (row HEALTH3c)
    assert "; v1.1100, " not in status and "(row FAM1)" not in status  # from v1.1105 (row HEALTH3d)
    assert "; v1.1101, " not in status and "(row CAL3d)" not in status  # from v1.1106 (row TASKN1)
    assert "; v1.1102, " not in status and "(row STKEY1a)" not in status  # from v1.1107 (row CI38a)
    assert "; v1.1103, " not in status and "(row HEALTH3)" not in status  # from v1.1108 (row BUD1)
    assert "; v1.1104, " not in status and "(row HEALTH3c)" not in status  # from v1.1109 (row BUD2)
    assert "; v1.1105, " not in status and "(row HEALTH3d)" not in status  # from v1.1110 (row TASKN2)
    assert "; v1.1106, " not in status and "(row TASKN1)" not in status  # from v1.1111 (row TASKN3)
    assert "; v1.1107, " not in status and "(row CI38a)" not in status  # from v1.1112 (row TASKN2a)
    assert "; v1.1108, " not in status and "(row BUD1)" not in status  # from v1.1113 (row HEALTH3f)
    assert "; v1.1109, " not in status and "(row BUD2)" not in status  # from v1.1114 (row SLICE1)
    assert "; v1.1110, " not in status and "(row TASKN2)" not in status  # from v1.1115 (row SLICE2)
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
