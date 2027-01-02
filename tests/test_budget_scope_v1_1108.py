"""DESIGN 4.6 v1.1108 (row BUD1, SCOUT iter 1090 probe; 4.6 v1.595, 4.2 v1.1106, 7 v1.596): a budget's `task` is None or
a task name in 4.2 v1.1106's form, and each key and value of its `tags` is in that form too, refused naming the budget when
it is built and when `load_budgets` reads it, so a padded `task` no longer leaves a spending cap that matches no call; a
negative `limit_usd` is refused in the words 0 is, and a misspelled `task` is still taken. Committed ahead of the code
(v1.1108 red commit).
"""

import contextlib
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import (Budget, BudgetExceeded, BudgetLedger, Completion, Executor, FakeProvider, Model, Registry,
                           Router, Stats, Task)
from model_routing import budget as budget_module
from model_routing import tasks as tasks_module
from model_routing.budget import load_budgets
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
TASK_WORDS = "budget 'b' task must be None or a non-empty string with no white space at either end, got "
TAGS_WORDS = "budget 'b' tags keys and values must be non-empty strings with no white space at either end, got "
LIMIT_WORDS = "budget 'b' limit_usd must be above 0, got "
OLD_LIMIT_WORDS = "budget 'b' limit_usd must be a finite number >= 0, got "
MARK = "(restated at v1.1108, row BUD1)"
CLAUSE = 'v1.1108, spec, code and tests: a `Budget` refuses a `task` or a `tags` key or value that is empty, padded or no plain `str`, in 4.2 v1.1106\'s form, and a negative `limit_usd` in the words 0 is, so a `refuse` budget whose `task` is `" judge "` no longer pays every call of `judge` (row BUD1)'
LINE = '- v1.1108 (2026-12-25): spec, code and tests (4.6, row BUD1, SCOUT iter 1090 probe). `Budget` refuses a `task` that is not None and is no non-empty `str` of type `str` with no white space at either end, and a `tags` key or value not in that form, with a `ValueError` naming the budget and the value, and a negative `limit_usd` as `must be above 0`, so a `refuse` budget whose `task` is `" judge "` no longer pays every call of `judge`; a misspelled `task` is still taken.'
MSG = [{"role": "user", "content": "hi"}]


class Name(str):
    pass


class LoudName(str):
    def __repr__(self):
        raise RuntimeError("no repr")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _refused(words, **kwargs):
    limit = kwargs.pop("limit_usd", 0.00001)
    with pytest.raises(ValueError) as raised:
        Budget("b", limit, kwargs.pop("mode", "refuse"), **kwargs)
    assert str(raised.value).startswith(words), str(raised.value)
    return str(raised.value)


# --- Budget(...): task -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("task", [" judge ", "judge ", " judge", "", "   ", "\tjudge", "judge\n", "\u00a0judge", 5, b"judge",
                                  True, ["judge"]],
                         ids=["both ends", "trailing", "leading", "empty", "spaces", "tab", "newline", "nbsp", "int",
                              "bytes", "bool", "list"])
def test_budget_refuses_the_task_in_its_words(task):
    assert _refused(TASK_WORDS, task=task) == TASK_WORDS + repr(task)


def test_the_probe_task_is_refused_as_the_spec_quotes():
    assert _refused(TASK_WORDS, task=" judge ") == (
        "budget 'b' task must be None or a non-empty string with no white space at either end, got ' judge '")


def test_a_str_subclass_task_is_refused_by_its_type():
    assert _refused(TASK_WORDS, task=Name("judge")) == TASK_WORDS + "'judge' of type Name"


def test_a_task_whose_repr_raises_is_named_by_its_type():
    assert _refused(TASK_WORDS, task=LoudName("judge")) == TASK_WORDS + "a value of type LoudName whose repr raised"


@pytest.mark.parametrize("task", [None, "judge", "Judge", "judge task", "faithfulness_judge", "judge@v2", "jduge"])
def test_the_tasks_the_rule_allows_are_stored_as_given(task):
    assert Budget("b", 0.00001, "refuse", task=task).task == task


# --- Budget(...): tags -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tags", [{" team ": "x"}, {"team": " x "}, {"": "x"}, {"team": ""}, {"team ": "x"},
                                  {"team": "x\n"}, {"team": "x", " tool": "a"}, {Name("team"): "x"}, {"team": Name("x")}],
                         ids=["key padded", "value padded", "key empty", "value empty", "key trailing", "value newline",
                              "second key", "key subclass", "value subclass"])
def test_budget_refuses_tags_in_their_words(tags):
    subclass = " with a key or value of type Name" if any(type(x) is Name for x in [*tags, *tags.values()]) else ""
    assert _refused(TAGS_WORDS, tags=tags) == TAGS_WORDS + repr(tags) + subclass  # the type from v1.1109 (row BUD2)


def test_a_tags_mapping_whose_repr_raises_is_named_by_its_type():
    # review iter-1094 should-fix 1: shown by _shown, as a task is, not raised as the subclass's own error
    assert _refused(TAGS_WORDS, tags={"team": LoudName("x")}) == TAGS_WORDS + "a value of type dict whose repr raised"


@pytest.mark.parametrize("tags", [{5: "x"}, {"team": 5}, ["team"]], ids=["int key", "int value", "list"])
def test_tags_that_are_no_str_mapping_keep_v1_595s_words(tags):
    assert _refused("budget 'b' tags must map str to str, got ", tags=tags) == (
        "budget 'b' tags must map str to str, got " + repr(tags))


@pytest.mark.parametrize("tags", [{}, {"team": "x"}, {"team": "search-quality", "tool": "a b"}, {"Team": "X"}])
def test_the_tags_the_rule_allows_are_stored_as_given(tags):
    budget = Budget("b", 0.00001, "refuse", tags=tags)
    assert budget.tags == tags and type(budget.tags) is dict


# --- Budget(...): limit_usd --------------------------------------------------------------------------------------

@pytest.mark.parametrize("limit", [-1.0, -1, -0.5, -1e-300, -10 ** 400], ids=["-1.0", "-1", "-0.5", "tiny", "huge int"])
def test_a_negative_limit_is_refused_as_0_is(limit):
    assert _refused(LIMIT_WORDS, limit_usd=limit, mode="warn") == LIMIT_WORDS + repr(limit)


@pytest.mark.parametrize("limit", [0, 0.0, -0.0], ids=["0", "0.0", "-0.0"])
def test_zero_keeps_its_words(limit):
    assert _refused(LIMIT_WORDS, limit_usd=limit, mode="warn") == LIMIT_WORDS + repr(limit)


@pytest.mark.parametrize("limit", [float("nan"), float("inf"), float("-inf"), True, "1", None],
                         ids=["nan", "inf", "-inf", "bool", "str", "None"])
def test_a_limit_that_is_no_finite_number_keeps_v1_595s_words(limit):
    assert _refused(OLD_LIMIT_WORDS, limit_usd=limit, mode="warn") == OLD_LIMIT_WORDS + repr(limit)


def test_the_checks_keep_v1_595s_order():
    _refused(LIMIT_WORDS, limit_usd=-1.0, task=" judge ")      # limit_usd before task
    _refused("budget 'b' mode must be one of ", mode="explode", task=" judge ")  # mode before task
    _refused(TASK_WORDS, task=" judge ", tags={" team ": "x"})  # task before tags
    _refused(TAGS_WORDS, tags={" team ": "x"}, strict=5)        # tags before strict


# --- load_budgets and the demo -----------------------------------------------------------------------------------

def _file(tmp_path, row):
    path = tmp_path / "budgets.json"
    path.write_text(json.dumps({"budgets": [row]}), encoding="utf-8")
    return path


@pytest.mark.parametrize("row,words", [
    ({"name": "b", "limit_usd": 0.00001, "mode": "refuse", "task": " judge "}, TASK_WORDS + "' judge '"),
    ({"name": "b", "limit_usd": 0.00001, "mode": "refuse", "task": ""}, TASK_WORDS + "''"),
    ({"name": "b", "limit_usd": 0.00001, "mode": "refuse", "tags": {" team ": "x"}}, TAGS_WORDS + "{' team ': 'x'}"),
    ({"name": "b", "limit_usd": -1.0, "mode": "warn"}, LIMIT_WORDS + "-1.0"),
], ids=["task padded", "task empty", "tags padded", "limit negative"])
def test_load_budgets_passes_the_refusal_on(tmp_path, row, words):
    path = _file(tmp_path, row)
    with pytest.raises(ValueError) as raised:
        load_budgets(path)
    assert str(raised.value) == f"{path}: {words}"  # from v1.1138 (row BUDF1)


def test_load_budgets_keeps_a_null_task_and_refuses_a_padded_name(tmp_path):
    # named test_load_budgets_keeps_a_padded_name_and_a_null_task until v1.1131 (row BUD3), whose rule refuses the
    # padded name it loaded
    [budget] = load_budgets(_file(tmp_path, {"name": "b", "limit_usd": 1, "mode": "warn", "task": None,
                                             "tags": {"team": "x"}}))
    assert (budget.name, budget.task, budget.tags) == ("b", None, {"team": "x"})
    path = _file(tmp_path, {"name": " b ", "limit_usd": 1, "mode": "warn", "task": None, "tags": {"team": "x"}})
    with pytest.raises(ValueError) as raised:  # from v1.1131 (row BUD3)
        load_budgets(path)
    assert str(raised.value) == (f"{path}: budget name must be a non-empty string with no white space at either end, "
                                 "got ' b '")  # from v1.1138 (row BUDF1)


def test_demo_budgets_exits_2_with_one_error_line(tmp_path):
    path = _file(tmp_path, {"name": "b", "limit_usd": 0.00001, "mode": "refuse", "task": " judge "})
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(["demo", "--out", str(tmp_path / "demo"), "--budgets", str(path)])
    assert code == 2 and out.getvalue() == ""
    assert err.getvalue() == f"error: {path}: " + TASK_WORDS + "' judge '\n"  # from v1.1138 (row BUDF1)
    assert not (tmp_path / "demo").exists()


# --- Executor.call -----------------------------------------------------------------------------------------------

def _executor(budget):
    registry = Registry([Model(id="fiction/cheap", family="small", price_in=1.0, price_out=2.0, context_window=8000),
                         Model(id="fiction/strong", family="big", price_in=5.0, price_out=10.0, context_window=8000)])
    stats = Stats()
    stats.add("judge", "fiction/cheap", 90, 100)
    stats.add("judge", "fiction/strong", 95, 100)
    router = Router(registry, {"judge": Task(name="judge", bar=0.7, min_samples=10)}, stats)
    ok = lambda messages: Completion(text="ok", input_tokens=10, output_tokens=5)
    provider = FakeProvider({"fiction/cheap": ok, "fiction/strong": ok})
    return Executor(router, provider, ledger=BudgetLedger([budget])), provider


def _three(executor, **kwargs):
    out = []
    for _ in range(3):
        try:
            out.append(executor.call("judge", MSG, **kwargs).model)
        except BudgetExceeded as exc:
            out.append(("refused", exc.budget.name))
    return out


@pytest.mark.parametrize("task", [None, "judge"])
def test_a_budget_on_the_task_refuses_every_call(task):
    executor, provider = _executor(Budget("b", 0.00001, "refuse", task=task))
    assert _three(executor) == [("refused", "b")] * 3 and provider.calls == []


@pytest.mark.parametrize("task", [" judge ", "judge "])
def test_a_padded_task_no_longer_builds_a_cap_that_pays_every_call(task):
    with pytest.raises(ValueError, match="task must be None or a non-empty string with no white space at either end"):
        _executor(Budget("b", 0.00001, "refuse", task=task))


@pytest.mark.parametrize("tags", [{" team ": "x"}, {"team": " x "}])
def test_padded_tags_no_longer_build_a_cap_that_pays_every_call(tags):
    with pytest.raises(ValueError, match="tags keys and values must be non-empty strings"):
        _executor(Budget("b", 0.00001, "refuse", tags=tags))


def test_a_budget_on_the_tags_refuses_every_tagged_call():
    executor, provider = _executor(Budget("b", 0.00001, "refuse", tags={"team": "x"}))
    assert _three(executor, tags={"team": "x"}) == [("refused", "b")] * 3 and provider.calls == []


def test_a_misspelled_task_is_taken_and_caps_no_call():
    executor, provider = _executor(Budget("b", 0.00001, "refuse", task="jduge"))
    assert _three(executor) == ["fiction/cheap"] * 3 and len(provider.calls) == 3


# --- code and docs -----------------------------------------------------------------------------------------------

def test_the_plain_function_and_the_shown_import():
    assert budget_module._plain("judge") and not budget_module._plain(" judge ") and not budget_module._plain("")
    assert not budget_module._plain(Name("judge")) and not budget_module._plain(5)
    assert budget_module._shown is tasks_module._shown  # review iter-1094 nit 2: the same function, not a copy


def test_the_docstring_names_the_rule():
    doc = " ".join(Budget.__doc__.split())
    assert "From v1.1108 ``task`` and each key and value of ``tags`` are a non-empty ``str`` of type ``str`` with no " \
           "white space at either end (4.2 v1.1106), and a negative ``limit_usd`` is refused as 0 is." in doc


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "Budget" in model_routing.__all__


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1108 a budget's task and tags in a task name's form, ")]
    end = at + 1
    while lines[end].startswith("  - "):
        end += 1
    return lines, at, end


def test_the_block_follows_4_6s_budget_items_and_precedes_v1_1131s_block():
    # named test_the_block_follows_4_6s_budget_items_and_precedes_v1_786 until v1.1131 (row BUD3), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("- Not in this version: a limit shared across processes (14), ")
    assert lines[end].startswith("- v1.1131 a budget's name in a task name's form (row BUD3, ")  # from v1.1131 (row BUD3)
    four6 = "\n".join(lines).split("### 4.6 Budgets", 1)[1].split("\n### ", 1)[0]
    assert "\n".join(lines[at:end]) in four6
    heads = [x.split(":", 1)[0] for x in lines[at + 1:end]]
    assert heads == ["  - Rule", "  - Messages, each a `ValueError` at construction", "  - Commands", "  - Taken",
                     "  - Not in this version", "  - No major version", "  - Unchanged", "  - Restated in place",
                     "  - Code", "  - Tests"]
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in lines[at:end])


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    block = "\n".join(lines[at:end])
    assert "`budget '<name>' task must be None or a non-empty string with no white space at either end, got <value>`" in block
    assert "`budget '<name>' tags keys and values must be non-empty strings with no white space at either end, got <tags>`" in block
    assert "`budget '<name>' limit_usd must be above 0, got <value>`" in block
    assert "as `" + _refused(TASK_WORDS, task=" judge ") + "`" in block
    assert "as `" + _refused(LIMIT_WORDS, limit_usd=-1.0, mode="warn") + "`" in block
    assert "row BUD2" in block and "5.2 v1.1091" in block
    assert "(review iter-1094 should-fix 1)" in block and "(review iter-1094 should-fix 2)" in block


def test_4_6s_budget_item_gains_the_restated_sentence():
    [item] = [x for x in _lines() if x.startswith("- `@dataclass(frozen=True) class Budget`: ")]
    assert item.endswith("`tags` a mapping of `str` to `str`, stored as a new `dict`. Anything else raises `ValueError` at "
                         "construction. From v1.1108 `task` and each key and value of `tags` are in 4.2 v1.1106's form, a "
                         "non-empty `str` of type `str` with no white space at either end, and a negative `limit_usd` is "
                         "refused as 0 is " + MARK + ".")
    assert item.count(MARK) == 1


def test_the_changelog_holds_v1_1108_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1108_and_the_status_line_leads_with_it until v1.1109 (row BUD2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1108_and_its_clause_comes_second_in_the_status_line until v1.1112 (row TASKN2a),
    # whose clause made v1.1108's the line's last, and
    # test_the_changelog_holds_v1_1108_and_its_clause_ends_the_status_line until v1.1113 (row HEALTH3f),
    # whose clause pushed v1.1108's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-97] == LINE
    assert line[-98].startswith("- v1.1107 (2026-12-24): ")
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
    assert sum(x.startswith("- v1.1108 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row BUD2); v1.1108, " not in status and CLAUSE not in status  # from v1.1113 (row HEALTH3f), whose clause pushed v1.1108's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row HEALTH3)" not in status and "; v1.1103, " not in status  # from v1.1204 (row CL1)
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
