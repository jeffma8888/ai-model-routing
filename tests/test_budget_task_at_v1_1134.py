"""DESIGN 4.6 v1.1134 (row BUD4, 4.3 v1.1133's not in this version; 4.6 v1.1108, 4.3 v1.1133, 4.2 v1.511): a budget's
`task` holds no white space right before or after an `@`, as a task's name does from 4.3 v1.1133, so a budget naming
`judge @hard`, a task no `Task` can now be, is refused where it is built and where `load_budgets` reads it, not kept as
a cap that applies to no call; `@` itself stays allowed, and `tags` and a model's `scope_tasks` are untouched.
Committed ahead of the code (v1.1134 red commit).
"""

import contextlib
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import (Budget, BudgetExceeded, BudgetLedger, Completion, Executor, FakeProvider, Model, Registry,
                           Router, Stats, Task, budget_report)
from model_routing import budget as budget_module
from model_routing import tasks as tasks_module
from model_routing.budget import load_budgets
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
AT_WORDS = "budget 'b' task must have no white space beside '@', got "
TASK_WORDS = "budget 'b' task must be None or a non-empty string with no white space at either end, got "
NAME_WORDS = "budget name must be a non-empty string with no white space at either end, got "
MARK = "restated at v1.1134, row BUD4"
MSG = [{"role": "user", "content": "hi"}]
PROBE = ["judge @hard", "judge@ hard", "judge\t@hard", "a @ b", "judge@\nhard", "a@b @c", "judge\u3000@hard",
         "judge\u00a0@hard"]
TAKEN = ["judge@hard", "a@b", "support@deep", "judge task@hard", "judge task", "@hard", "judge@", "a@@b",
         "judge\u200b@hard", "judge@\u200bhard", "jduge"]
CLAUSE = ("v1.1134, spec, code and tests: a `Budget` refuses a `task` with white space right before or after an `@`, "
          "`judge @hard` say, a name no task can hold from 4.3 v1.1133, so a budget so written is refused where it is "
          "built, not kept as a cap that applies to no call (row BUD4)")
LINE = ("- v1.1134 (2026-12-26): spec, code and tests (4.6, row BUD4, 4.3 v1.1133's not in this version). `Budget` and "
        "`load_budgets` refuse a budget's `task` with white space right before or after an `@`, `judge @hard` say, as "
        "`budget '<name>' task must have no white space beside '@', got <repr>`, since from 4.3 v1.1133 no task can be "
        "so named and such a budget capped no call; `tags` and a model's `scope_tasks` are untouched.")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _refused(name="b", **kwargs):
    with pytest.raises(ValueError) as raised:
        Budget(name, kwargs.pop("limit_usd", 1.0), kwargs.pop("mode", "refuse"), **kwargs)
    return str(raised.value)


# --- Budget(...) -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("task", PROBE)
def test_budget_refuses_a_task_with_white_space_beside_an_at(task):
    assert _refused(task=task) == AT_WORDS + repr(task)


def test_the_probe_task_is_refused_as_the_spec_quotes():
    with pytest.raises(ValueError) as raised:
        Budget(name="b", limit_usd=1.0, mode="refuse", task="judge @hard")
    assert str(raised.value) == "budget 'b' task must have no white space beside '@', got 'judge @hard'"


def test_the_refusal_names_the_budget():
    assert _refused("judge cap", task="judge @hard") == (
        "budget 'judge cap' task must have no white space beside '@', got 'judge @hard'")


@pytest.mark.parametrize("task", TAKEN)
def test_the_tasks_the_rule_allows_are_stored_as_given(task):
    budget = Budget("b", 1.0, "refuse", task=task)
    assert budget.task == task and type(budget.task) is str
    assert budget.applies(task, {}) and not budget.applies(task + "x", {})


def test_none_is_still_taken():
    assert Budget("b", 1.0, "refuse").task is None


@pytest.mark.parametrize("task", PROBE)
def test_a_task_no_task_name_can_hold(task):
    # the rule's reason: from 4.3 v1.1133 no Task is so named, so no router, now or later, holds the budget's task
    with pytest.raises(ValueError) as raised:
        Task(name=task, bar=0.7)
    assert str(raised.value) == "task name must have no white space beside '@', got " + repr(task)


# --- the order of the checks -------------------------------------------------------------------------------------

@pytest.mark.parametrize("task", [" judge @hard", "judge @hard ", "\tjudge @hard"])
def test_a_padded_task_keeps_v1_1108s_words(task):
    assert _refused(task=task) == TASK_WORDS + repr(task)


def test_a_padded_name_keeps_v1_1131s_words():
    assert _refused(" b ", task="judge @hard") == NAME_WORDS + "' b '"


@pytest.mark.parametrize("kwargs,words", [
    ({"limit_usd": -1}, "budget 'b' limit_usd must be above 0, got -1"),
    ({"limit_usd": float("nan")}, "budget 'b' limit_usd must be a finite number >= 0, got nan"),
    ({"mode": "explode"}, "budget 'b' mode must be one of ('warn', 'refuse', 'downgrade'), got 'explode'"),
    ({"window": "week"}, "budget 'b' window must be one of ('total', 'day', 'month'), got 'week'"),
], ids=["negative limit", "nan limit", "mode", "window"])
def test_the_checks_before_task_come_first(kwargs, words):
    assert _refused(task="judge @hard", **kwargs) == words


@pytest.mark.parametrize("kwargs", [{"tags": {" team ": "x"}}, {"tags": {"team": 5}}, {"tags": 5}, {"strict": "yes"},
                                    {"mode": "warn", "strict": True}],
                         ids=["padded tag", "tag no str", "tags no mapping", "strict no bool", "strict warn"])
def test_the_task_is_checked_before_tags_and_strict(kwargs):
    assert _refused(task="judge @hard", **kwargs) == AT_WORDS + "'judge @hard'"


# --- tags and scopes are untouched -------------------------------------------------------------------------------

def test_tags_holding_white_space_beside_an_at_are_taken():
    budget = Budget("b", 1.0, "refuse", tags={"tier": "a @b", "a @b": "x"})
    assert budget.tags == {"tier": "a @b", "a @b": "x"}
    assert budget.applies("judge", {"tier": "a @b", "a @b": "x", "other": "y"}) and not budget.applies("judge", {})


def test_a_scope_entry_with_white_space_beside_an_at_is_still_built_and_listed():
    registry = Registry([Model(id="fiction/cheap", family="small", price_in=1.0, price_out=2.0, context_window=8000,
                               scope_tasks=("judge @hard",))])
    assert registry.get("fiction/cheap").scope_tasks == ("judge @hard",)
    router = Router(registry, {"judge@hard": Task(name="judge@hard", bar=0.7)}, Stats())
    assert router.scope_misses() == (("fiction/cheap", "judge @hard"),)


# --- the executor: the probe's slip ------------------------------------------------------------------------------

def _executor(budget):
    registry = Registry([Model(id="fiction/cheap", family="small", price_in=1.0, price_out=2.0, context_window=8000),
                         Model(id="fiction/strong", family="big", price_in=5.0, price_out=10.0, context_window=8000)])
    stats = Stats()
    stats.add("judge@hard", "fiction/cheap", 90, 100)
    stats.add("judge@hard", "fiction/strong", 95, 100)
    router = Router(registry, {"judge@hard": Task(name="judge@hard", bar=0.7, min_samples=10)}, stats)
    ok = lambda messages: Completion(text="ok", input_tokens=10, output_tokens=5)
    provider = FakeProvider({"fiction/cheap": ok, "fiction/strong": ok})
    return Executor(router, provider, ledger=BudgetLedger([budget])), provider


def _three(executor, **kwargs):
    out = []
    for _ in range(3):
        try:
            out.append(executor.call("judge@hard", MSG, **kwargs).model)
        except BudgetExceeded as exc:
            out.append(("refused", exc.budget.name))
    return out


def test_a_budget_on_the_task_with_an_at_refuses_every_call():
    executor, provider = _executor(Budget("b", 0.00001, "refuse", task="judge@hard"))
    assert _three(executor) == [("refused", "b")] * 3 and provider.calls == []


def test_the_slip_no_longer_builds_a_cap_that_pays_every_call():
    with pytest.raises(ValueError) as raised:
        _executor(Budget("b", 0.00001, "refuse", task="judge @hard"))
    assert str(raised.value) == AT_WORDS + "'judge @hard'"


def test_a_budget_on_tags_with_an_at_refuses_every_tagged_call():
    executor, provider = _executor(Budget("b", 0.00001, "refuse", tags={"tier": "a @b"}))
    assert _three(executor, tags={"tier": "a @b"}) == [("refused", "b")] * 3 and provider.calls == []


# --- load_budgets, the ledger, the report and the demo -----------------------------------------------------------

def _file(tmp_path, *tasks):
    path = tmp_path / "budgets.json"
    path.write_text(json.dumps({"budgets": [{"name": f"b{i}" if i else "b", "limit_usd": 1.0, "mode": "refuse",
                                             "task": task} for i, task in enumerate(tasks)]}), encoding="utf-8")
    return path


@pytest.mark.parametrize("task", PROBE)
def test_load_budgets_passes_the_refusal_on(tmp_path, task):
    path = _file(tmp_path, task)
    with pytest.raises(ValueError) as raised:
        load_budgets(path)
    assert str(raised.value) == f"{path}: " + AT_WORDS + repr(task)  # from v1.1138 (row BUDF1)


def test_load_budgets_refuses_at_the_row_that_holds_it(tmp_path):
    path = _file(tmp_path, "judge@hard", "a@ b")
    with pytest.raises(ValueError) as raised:
        load_budgets(path)
    assert str(raised.value) == f"{path}: budget 'b1' task must have no white space beside '@', got 'a@ b'"  # from v1.1138 (row BUDF1)


def test_load_budgets_takes_the_tasks_the_rule_allows(tmp_path):
    budgets = load_budgets(_file(tmp_path, "judge@hard", None, "@hard", "a@@b"))
    assert [budget.task for budget in budgets] == ["judge@hard", None, "@hard", "a@@b"]


def test_the_ledger_and_the_report_take_the_tasks_the_rule_allows():
    budgets = [Budget("b", 1.0, "warn", task="judge@hard"), Budget("c", 1.0, "warn", task="a@b")]
    assert [budget.task for budget in BudgetLedger(budgets).budgets] == ["judge@hard", "a@b"]
    assert [row["budget"] for row in budget_report([], budgets)] == ["b", "c"]


def test_demo_budgets_exits_2_with_one_error_line(tmp_path):
    path = _file(tmp_path, "judge @hard")
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(["demo", "--out", str(tmp_path / "demo"), "--budgets", str(path)])
    assert code == 2 and out.getvalue() == ""
    assert err.getvalue() == f"error: {path}: " + AT_WORDS + "'judge @hard'\n"  # from v1.1138 (row BUDF1)
    assert not (tmp_path / "demo").exists()


# --- code and docs -----------------------------------------------------------------------------------------------

def test_the_check_is_tasks_spaced_at_not_a_copy():
    assert budget_module._spaced_at is tasks_module._spaced_at


def test_the_docstring_names_the_rule():
    doc = " ".join(Budget.__doc__.split())
    assert "From v1.1134 a ``task`` holds no white space right before or after an ``@`` either, as a task's name " \
           "does (4.3 v1.1133), checked after its form (4.6 v1.1134)." in doc


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "_spaced_at" not in model_routing.__all__


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1134 a budget's task with no white space beside an `@` "
                                                         "(row BUD4, ")]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1131s_and_precedes_v1_1138s():
    # named test_the_block_follows_v1_1131s_and_precedes_v1_786 until v1.1138 (row BUDF1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_budget_name_v1_1131.py): ")
    assert lines[end].startswith("- v1.1138 a budgets file named on each refused budget row (row BUDF1, ")  # from v1.1138 (row BUDF1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.6 Budgets (`budget.py`, v1.595, row B1a)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Commands", "  - Tags and scopes", "  - No major version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_budget_task_at_v1_1134.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    assert "`budget '<name>' task must have no white space beside '@', got <repr>`" in text
    assert "is refused as `" + _refused(task="judge @hard") + "`" in text
    assert "`Budget(name=\"b\", limit_usd=1.0, mode=\"refuse\", task=\"judge @hard\")`" in text
    assert "`Router.scope_misses()`" in text and "`[ @]`" in text and "`{\"tier\": \"a @b\"}`" in text
    assert "`_spaced_at`" in text and "tests/test_budget_task_at_v1_1134.py" in text
    assert "`name`, `limit_usd`, `mode`, `window`, `task`, `tags`, `strict`" in text


def test_three_items_gain_their_restated_parentheses():
    lines = _lines()
    [item] = [x for x in lines if x.startswith("- `@dataclass(frozen=True) class Budget`: ")]
    assert ("`task` None or a non-empty `str`, from v1.1134 with no white space right before or after an `@` "
            "(" + MARK + "); `tags` a mapping of `str` to `str`, stored as a new `dict`.") in item
    [taken] = [x for x in lines if x.startswith("  - Taken: a `task` that names no task of an executor's router, ")]
    assert ("as 5.2 v1.1091 takes an exclusion that no registry model holds (from v1.1134 not a `task` with white "
            "space right before or after an `@`, which no task's name holds from 4.3 v1.1133, so no router, now or "
            "later, holds it, 4.6 v1.1134; " + MARK + "). A budget's `name` is taken as at v1.1107") in taken
    [later] = [x for x in lines if x.startswith("  - v1.1133 not in this version: ")]
    assert ("and a budget's task is row BUD4 (taken at v1.1134: a budget's `task` so written is refused, while a "
            "model's `scope_tasks` entry keeps 4.2 v1.1106's form, 4.6 v1.1134; " + MARK + "). A slice's name") in later
    assert sum(MARK in x for x in lines) == 4  # three restated items and v1.1134's own restated item


def test_the_changelog_holds_v1_1134_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1134_and_the_status_line_leads_with_it until v1.1135 (row TASK3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1134_and_its_clause_comes_second_in_the_status_line until v1.1138 (row BUDF1),
    # whose clause made v1.1134's the line's last, and
    # test_the_changelog_holds_v1_1134_and_its_clause_ends_the_status_line until v1.1139 (row ITEMS1),
    # whose clause pushed v1.1134's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-71] == LINE
    assert line[-72].startswith("- v1.1133 (2026-12-26): ")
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
    assert sum(x.startswith("- v1.1134 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row TASK3); v1.1134, " not in status and CLAUSE not in status  # from v1.1139 (row ITEMS1), whose clause pushed v1.1134's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row CI38d)" not in status and "; v1.1129, " not in status  # from v1.1204 (row CL1)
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
