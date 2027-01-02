"""DESIGN 4.6 v1.1131 (row BUD3, SCOUT iter 1110 probe; 4.6 v1.595, 4.6 v1.1108, 4.2 v1.1106): a budget's `name` is in
4.2 v1.1106's form for a task's name, a non-empty `str` of type `str` with no white space at either end, refused when it
is built and when `load_budgets` reads it, so `load_budgets` no longer keeps `b`, `b ` and ` b` as three budgets where a
repeated `b` is refused; every refused name has one message, and white space inside a name is still taken. Committed
ahead of the code (v1.1131 red commit).
"""

import contextlib
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Budget, BudgetLedger, budget_report
from model_routing.budget import load_budgets
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
NAME_WORDS = "budget name must be a non-empty string with no white space at either end, got "
MARK = "(restated at v1.1131, row BUD3)"
CLAUSE = "v1.1131, spec, code and tests: a `Budget` refuses a `name` that is empty, padded or no plain `str`, in 4.2 v1.1106's form, so `load_budgets` no longer keeps `b`, `b ` and ` b` as three budgets where a repeated `b` is refused (row BUD3)"
LINE = '- v1.1131 (2026-12-26): spec, code and tests (4.6, row BUD3, SCOUT iter 1110 probe). `Budget` refuses a `name` that is no non-empty `str` of type `str` with no white space at either end, as `budget name must be a non-empty string with no white space at either end, got <value>`, an empty or no-`str` name included, so `load_budgets` no longer keeps `b`, `b ` and ` b` as three budgets with three limits where a file naming `b` twice is refused; white space inside a name is still taken.'


class Name(str):
    pass


class LoudName(str):
    def __repr__(self):
        raise RuntimeError("no repr")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _refused(name, **kwargs):
    with pytest.raises(ValueError) as raised:
        Budget(name, kwargs.pop("limit_usd", 1.0), kwargs.pop("mode", "refuse"), **kwargs)
    return str(raised.value)


# --- Budget(...) -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", [" b ", "b ", " b", "\tb", "b\n", "\u00a0b", "", " ", "\t", 5, None, True, b"b",
                                  ["b"], 1.5],
                         ids=["both ends", "trailing", "leading", "tab", "newline", "nbsp", "empty", "space", "tab alone",
                              "int", "none", "bool", "bytes", "list", "float"])
def test_budget_refuses_the_name_in_its_words(name):
    assert _refused(name) == NAME_WORDS + repr(name)


def test_the_probe_name_is_refused_as_the_spec_quotes():
    assert _refused(" b ") == "budget name must be a non-empty string with no white space at either end, got ' b '"


def test_a_str_subclass_name_is_refused_by_its_type():
    assert _refused(Name("b")) == NAME_WORDS + "'b' of type Name"


def test_a_name_whose_repr_raises_is_named_by_its_type():
    assert _refused(LoudName("b")) == NAME_WORDS + "a value of type LoudName whose repr raised"


@pytest.mark.parametrize("kwargs", [{"limit_usd": -1}, {"limit_usd": float("nan")}, {"mode": "explode"},
                                    {"window": "week"}, {"task": " judge "}, {"tags": {" team ": "x"}},
                                    {"strict": "yes"}],
                         ids=["negative limit", "nan limit", "mode", "window", "task", "tags", "strict"])
def test_the_name_is_checked_first(kwargs):
    assert _refused(" b ", **kwargs) == NAME_WORDS + "' b '"


@pytest.mark.parametrize("name", ["b", "team a", "b@x", "\u200bb", "B", "search-quality", "x" * 200],
                         ids=["plain", "inner space", "at", "zero width", "upper", "dash", "long"])
def test_the_names_the_rule_allows_are_stored_as_given(name):
    budget = Budget(name, 1.0, "refuse")
    assert budget.name == name and type(budget.name) is str


# --- BudgetLedger and budget_report ----------------------------------------------------------------------------

def test_the_probe_ledger_is_refused_at_its_padded_copy():
    first = Budget("b", 1.0, "refuse")
    with pytest.raises(ValueError) as raised:
        BudgetLedger([first, Budget("b ", 1.0, "refuse")])
    assert str(raised.value) == NAME_WORDS + "'b '"


def test_a_repeated_name_keeps_v1_595s_words():
    with pytest.raises(ValueError) as raised:
        BudgetLedger([Budget("b", 1.0, "refuse"), Budget("b", 2.0, "warn")])
    assert str(raised.value) == "budget name 'b' is repeated"


def test_case_is_not_folded():
    ledger = BudgetLedger([Budget("b", 1.0, "refuse"), Budget("B", 1.0, "refuse")])
    assert [budget.name for budget in ledger.budgets] == ["b", "B"]


def test_the_ledger_names_a_padded_name_it_lacks_as_before():
    ledger = BudgetLedger([Budget("b", 1.0, "refuse")])
    for method in (ledger.spent_usd, ledger.held_usd):
        with pytest.raises(ValueError) as raised:
            method("b ")
        assert str(raised.value) == "no budget named 'b '"


def test_budget_report_keeps_its_repeated_name_check():
    with pytest.raises(ValueError) as raised:
        budget_report([], [Budget("b", 1.0, "warn"), Budget("b", 1.0, "warn")])
    assert str(raised.value) == "budget names must be unique, got ['b', 'b']"


def test_budget_report_counts_no_record_written_under_a_padded_name():
    records = [{"budget_event": "warn", "budget": "b"}, {"budget_event": "warn", "budget": "b "},
               {"budget_event": "refused", "budget": " b"}]
    [row] = budget_report(records, [Budget("b", 1.0, "warn")])
    assert (row["budget"], row["warn_records"], row["refused_records"]) == ("b", 1, 0)


# --- load_budgets and the demo ---------------------------------------------------------------------------------

def _file(tmp_path, names, **row):
    path = tmp_path / "budgets.json"
    path.write_text(json.dumps({"budgets": [dict({"name": n, "limit_usd": 1.0, "mode": "refuse"}, **row)
                                            for n in names]}), encoding="utf-8")
    return path


@pytest.mark.parametrize("names,shown", [
    (["b", "b ", " b"], "'b '"), ([" b "], "' b '"), (["b", " b"], "' b'"), ([""], "''"), ([" "], "' '"), ([5], "5"),
    ([None], "None"), ([True], "True"),
], ids=["the probe file", "padded", "leading", "empty", "space", "number", "null", "true"])
def test_load_budgets_passes_the_refusal_on(tmp_path, names, shown):
    path = _file(tmp_path, names)
    with pytest.raises(ValueError) as raised:
        load_budgets(path)
    assert str(raised.value) == f"{path}: " + NAME_WORDS + shown  # from v1.1138 (row BUDF1)


def test_load_budgets_refuses_the_name_before_a_bad_limit(tmp_path):
    path = _file(tmp_path, [" b "], limit_usd=-1)
    with pytest.raises(ValueError) as raised:
        load_budgets(path)
    assert str(raised.value) == f"{path}: " + NAME_WORDS + "' b '"  # from v1.1138 (row BUDF1)


def test_load_budgets_still_refuses_a_repeated_name(tmp_path):
    path = _file(tmp_path, ["b", "b"])
    with pytest.raises(ValueError) as raised:
        load_budgets(path)
    assert str(raised.value) == f"{path}: budget name 'b' is repeated"  # from v1.1138 (row BUDF1)


def test_load_budgets_takes_the_names_the_rule_allows(tmp_path):
    budgets = load_budgets(_file(tmp_path, ["b", "team a", "B"]))
    assert [budget.name for budget in budgets] == ["b", "team a", "B"]


def test_demo_budgets_exits_2_with_one_error_line(tmp_path):
    path = _file(tmp_path, [" b "])
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(["demo", "--out", str(tmp_path / "demo"), "--budgets", str(path)])
    assert code == 2 and out.getvalue() == ""
    assert err.getvalue() == f"error: {path}: " + NAME_WORDS + "' b '\n"  # from v1.1138 (row BUDF1)
    assert not (tmp_path / "demo").exists()


# --- code and docs -----------------------------------------------------------------------------------------------

def test_the_docstring_names_the_rule():
    doc = " ".join(Budget.__doc__.split())
    assert "From v1.1131 ``name`` is in that form too, checked first, and every refused name has one message " \
           "(4.6 v1.1131)." in doc


def test_the_typed_shown_function():
    from model_routing import budget as budget_module
    assert budget_module._typed_shown(" b ") == "' b '" and budget_module._typed_shown(5) == "5"
    assert budget_module._typed_shown(Name("b")) == "'b' of type Name"
    assert budget_module._typed_shown(LoudName("b")) == "a value of type LoudName whose repr raised"
    with pytest.raises(ValueError) as raised:  # v1.1108's task refusal calls it, in the words it gave
        Budget("b", 1.0, "refuse", task=Name("judge"))
    assert str(raised.value) == ("budget 'b' task must be None or a non-empty string with no white space at either "
                                 "end, got 'judge' of type Name")


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "Budget" in model_routing.__all__


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1131 a budget's name in a task name's form (row BUD3, ")]
    end = at + 1
    while lines[end].startswith("  - "):
        end += 1
    return lines, at, end


def test_the_block_follows_v1_1108s_block_and_precedes_v1_1134s():
    # named test_the_block_follows_v1_1108s_block_and_precedes_v1_786 until v1.1134 (row BUD4), whose block
    # follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests: tests/test_budget_scope_v1_1108.py, ")
    assert lines[end].startswith("- v1.1134 a budget's task with no white space beside an `@` (row BUD4, ")  # from v1.1134 (row BUD4)
    four6 = "\n".join(lines).split("### 4.6 Budgets", 1)[1].split("\n### ", 1)[0]
    assert "\n".join(lines[at:end]) in four6
    heads = [x.split(":", 1)[0] for x in lines[at + 1:end]]
    assert heads == ["  - Rule", "  - Messages", "  - Commands", "  - Ledger and report", "  - No major version",
                     "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_budget_name_v1_1131.py)"]
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in lines[at:end])


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    block = "\n".join(lines[at:end])
    assert "`budget name must be a non-empty string with no white space at either end, got <value>`" in block
    assert "as `" + _refused(" b ") + "`" in block
    assert "`budget name must be a non-empty str, got <repr>`" in block and "4.2 v1.1114" in block
    assert "`ValueError: budget name 'b' is repeated`" in block and "`no budget named <name>`" in block
    assert "White space inside a name (`\"team a\"`) is taken" in block


def test_4_6s_budget_item_gains_the_restated_clause():
    [item] = [x for x in _lines() if x.startswith("- `@dataclass(frozen=True) class Budget`: ")]
    assert "`name` a non-empty `str`, from v1.1131 in 4.2 v1.1106's form " + MARK + "; `limit_usd` an `int`" in item
    assert item.count(MARK) == 1 and item.endswith("(restated at v1.1108, row BUD1).")


def test_4_6_v1_1108s_taken_item_gains_the_restated_sentence():
    [item] = [x for x in _lines() if x.startswith("  - Taken: a `task` that names no task of an executor's router, ")]
    assert item.endswith("only the ledger's other names (a repeated name raises `ValueError`). From v1.1131 it is "
                         "refused unless it is in 4.2 v1.1106's form too, since that check compares names as written, "
                         "so a padded copy passed it (4.6 v1.1131; restated at v1.1131, row BUD3).")
    assert item.count("restated at v1.1131, row BUD3") == 1


def test_4_6_v1_1108s_code_item_names_the_helper():
    # review iter-1119 nit 2
    [item] = [x for x in _lines() if x.startswith("  - Code: `Budget.__post_init__` (model_routing/budget.py) refuses a "
                                                  "negative `limit_usd` before `_amount` reads it, ")]
    assert item.endswith("the class docstring names the rule. From v1.1131 the refused `task` is shown through "
                         "`_typed_shown`, which gives the same words (4.6 v1.1131; restated at v1.1131, row BUD3).")
    assert item.count("restated at v1.1131, row BUD3") == 1


def test_the_plain_docstring_names_the_budget_name():
    # review iter-1119 nit 1
    from model_routing import budget as budget_module
    assert "and from v1.1131 its ``name`` (4.6 v1.1131)" in " ".join(budget_module._plain.__doc__.split())


def test_the_changelog_holds_v1_1131_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1131_and_the_status_line_leads_with_it until v1.1132 (row STKEY2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1131_and_its_clause_comes_second_in_the_status_line until v1.1135 (row TASK3),
    # whose clause made v1.1131's the line's last, and
    # test_the_changelog_holds_v1_1131_and_its_clause_ends_the_status_line until v1.1136 (row TASK4),
    # whose clause pushed v1.1131's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-74] == LINE
    assert line[-75].startswith("- v1.1130 (2026-12-26): ")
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
    assert sum(x.startswith("- v1.1131 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row STKEY2); v1.1131, " not in status and CLAUSE not in status  # from v1.1136 (row TASK4), whose clause pushed v1.1131's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row PRIOR1)" not in status and "; v1.1126, " not in status  # from v1.1204 (row CL1)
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
