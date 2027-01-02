"""DESIGN 4.6 v1.1138 (row BUDF1, 4.2 v1.1135's not in this version; 4.6 v1.595, v1.1108, v1.1131 and v1.1134):
`load_budgets` names its file on every refused budget row and on a repeated name, raising a `Budget(...)` or
`BudgetLedger(...)` refusal again as `<path>: <words>`, the refusal its cause, as `load_tasks` names its file from
4.2 v1.1135, where to v1.1137 it passed those refusals on naming no file. Committed ahead of the code (v1.1138 red
commit).
"""

import ast
import contextlib
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Budget, BudgetLedger, budget_report
from model_routing import budget as budget_module
from model_routing.budget import load_budgets
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
MARK = "restated at v1.1138, row BUDF1"
BASE = {"name": "b", "limit_usd": 1.0, "mode": "refuse"}
LIMIT = "budget 'b' limit_usd must be above 0, got -1"
MODE = "budget 'b' mode must be one of ('warn', 'refuse', 'downgrade'), got 'explode'"
NAME = "budget name must be a non-empty string with no white space at either end, got ' b'"
AT = "budget 'b' task must have no white space beside '@', got 'judge @hard'"
TWICE = "budget name 'b' is repeated"
CLAUSE = ("v1.1138, spec, code and tests: `load_budgets` names its file on every refused budget row and on a repeated "
          "name, `<path>: budget 'b' limit_usd must be above 0, got -1` say, as `load_tasks` names its file from "
          "v1.1135, so a service that loads several budgets files reads which file holds the budget (row BUDF1)")
LINE = ("- v1.1138 (2026-12-26): spec, code and tests (4.6, row BUDF1, 4.2 v1.1135's not in this version). "
        "`load_budgets` names its file on every refused budget row and on a repeated name, `<path>: <words>`, the "
        "refusal its cause, as `load_tasks` names its file from v1.1135, where it passed a `Budget` or `BudgetLedger` "
        "refusal on naming no file; `demo --budgets FILE` prints the path first, and a file every check takes loads "
        "as before.")
# a refused value of each Budget field, and a strict warn budget, each with the words Budget(...) gives (4.6)
FIELDS = [
    ({"name": " b"}, NAME),
    ({"limit_usd": -1}, LIMIT),
    ({"limit_usd": 0}, "budget 'b' limit_usd must be above 0, got 0"),
    ({"limit_usd": "1"}, "budget 'b' limit_usd must be a finite number >= 0, got '1'"),
    ({"mode": "explode"}, MODE),
    ({"window": "week"}, "budget 'b' window must be one of ('total', 'day', 'month'), got 'week'"),
    ({"task": " judge"}, "budget 'b' task must be None or a non-empty string with no white space at either end, "
                         "got ' judge'"),
    ({"task": "judge @hard"}, AT),
    ({"tags": {"a": 1}}, "budget 'b' tags must map str to str, got {'a': 1}"),
    ({"tags": {"a": " x"}}, "budget 'b' tags keys and values must be non-empty strings with no white space at either "
                            "end, got {'a': ' x'}"),
    ({"strict": "yes"}, "budget 'b' strict must be a bool, got 'yes'"),
    ({"mode": "warn", "strict": True}, "budget 'b' is strict, so its mode must be refuse or downgrade: a warn budget "
                                       "refuses nothing"),
]
IDS = ["name", "limit negative", "limit zero", "limit str", "mode", "window", "task padded", "task at", "tags type",
       "tags padded", "strict type", "strict warn"]


def _file(tmp_path, *rows, name="budgets.json"):
    path = tmp_path / name
    path.write_text(json.dumps({"budgets": list(rows)}), encoding="utf-8")
    return path


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _refused(path):
    with pytest.raises(ValueError) as raised:
        load_budgets(path)
    return raised.value


# --- load_budgets --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("row,words", FIELDS, ids=IDS)
def test_a_refused_row_names_the_file_first(tmp_path, row, words):
    path = _file(tmp_path, dict(BASE, **row))
    exc = _refused(path)
    assert str(exc) == f"{path}: {words}"
    assert type(exc) is ValueError and type(exc.__cause__) is ValueError and str(exc.__cause__) == words


@pytest.mark.parametrize("row,words", FIELDS, ids=IDS)
def test_the_words_after_the_path_are_the_budgets_own(tmp_path, row, words):
    with pytest.raises(ValueError) as built:
        Budget(**dict(BASE, **row))
    assert str(built.value) == words  # Budget(...) itself names no file
    assert str(_refused(_file(tmp_path, dict(BASE, **row)))) == f"{tmp_path / 'budgets.json'}: {built.value}"


def test_the_probe_case(tmp_path):
    path = _file(tmp_path, dict(BASE, limit_usd=-1))
    assert str(_refused(path)) == f"{path}: budget 'b' limit_usd must be above 0, got -1"


def test_a_repeated_name_names_the_file_first(tmp_path):
    path = _file(tmp_path, BASE, dict(BASE, limit_usd=2.0))
    exc = _refused(path)
    assert str(exc) == f"{path}: {TWICE}"
    assert type(exc.__cause__) is ValueError and str(exc.__cause__) == TWICE


def test_the_messages_item_words(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for row, words in [({"limit_usd": -1}, LIMIT), ({"mode": "explode"}, MODE), ({"name": " b"}, NAME),
                       ({"task": "judge @hard"}, AT)]:
        _file(tmp_path, dict(BASE, **row))
        assert str(_refused("budgets.json")) == "budgets.json: " + words
    _file(tmp_path, BASE, BASE)
    assert str(_refused("budgets.json")) == "budgets.json: " + TWICE


def test_the_path_is_the_argument_as_str_formats_it(tmp_path):
    path = _file(tmp_path, dict(BASE, mode="explode"))
    assert str(_refused(str(path))) == f"{path}: {MODE}"
    assert str(_refused(path)) == str(_refused(str(path)))


def test_the_first_refused_row_in_file_order_is_named(tmp_path):
    path = _file(tmp_path, BASE, dict(BASE, name="c", mode="explode"), dict(BASE, name="d", limit_usd=-1))
    assert str(_refused(path)) == f"{path}: budget 'c' mode must be one of ('warn', 'refuse', 'downgrade'), got 'explode'"


def test_a_refused_row_comes_before_a_repeated_name(tmp_path):
    path = _file(tmp_path, BASE, BASE, dict(BASE, name="c", limit_usd=-1))
    assert str(_refused(path)) == f"{path}: budget 'c' limit_usd must be above 0, got -1"


@pytest.mark.parametrize("data,words", [
    ({"x": 1}, "expected an object with a 'budgets' list"),
    ({"budgets": [1]}, "each budget must be an object, got 1"),
    ({"budgets": [dict(BASE, x=1)]}, "budget 'b' has unknown keys ['x'] or lacks []"),
    ({"budgets": [{"name": "b", "mode": "refuse"}]}, "budget 'b' has unknown keys [] or lacks ['limit_usd']"),
], ids=["shape", "row", "unknown key", "missing key"])
def test_the_files_other_refusals_name_it_once(tmp_path, data, words):
    path = tmp_path / "budgets.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    exc = _refused(path)
    assert str(exc) == f"{path}: {words}" and str(exc).count(str(path)) == 1


def test_a_file_every_check_takes_loads_as_before(tmp_path):
    rows = [BASE, {"name": "day", "limit_usd": 2, "mode": "warn", "window": "day", "task": "judge",
                   "tags": {"team": "x"}}, {"name": "s", "limit_usd": 0.5, "mode": "downgrade", "task": None,
                                            "strict": True}]
    budgets = load_budgets(_file(tmp_path, *rows))
    assert budgets == (Budget("b", 1.0, "refuse"), Budget("day", 2.0, "warn", "day", "judge", {"team": "x"}),
                       Budget("s", 0.5, "downgrade", strict=True))


def test_the_ledger_and_the_report_name_no_file():
    with pytest.raises(ValueError) as ledger:
        BudgetLedger([Budget(**BASE), Budget(**BASE)])
    assert str(ledger.value) == TWICE
    with pytest.raises(ValueError) as report:
        budget_report([], [Budget(**BASE), Budget(**BASE)])
    assert str(report.value) == "budget names must be unique, got ['b', 'b']"  # its own words, no file


# --- demo --budgets ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rows,words", [([dict(BASE, **row)], words) for row, words in FIELDS] + [([BASE, BASE], TWICE)],
                         ids=IDS + ["repeated"])  # each field, review iter-1132 nit 1
def test_demo_budgets_exits_2_with_one_error_line_naming_the_file(tmp_path, rows, words):
    path = _file(tmp_path, *rows)
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(["demo", "--out", str(tmp_path / "demo"), "--budgets", str(path)])
    assert code == 2 and out.getvalue() == ""
    assert err.getvalue() == f"error: {path}: {words}\n"
    assert not (tmp_path / "demo").exists()


# --- code and docs -------------------------------------------------------------------------------------------------

def test_the_code_raises_the_refusal_again_with_the_path():
    tree = ast.parse(inspect.getsource(budget_module.load_budgets))
    handlers = [n for n in ast.walk(tree) if isinstance(n, ast.ExceptHandler)]
    assert len(handlers) == 2
    for h in handlers:
        assert ast.unparse(h.type) == "ValueError" and h.name == "exc"
        [stmt] = h.body
        assert ast.unparse(stmt) == "raise ValueError(f'{path}: {exc}') from exc"
    tries = [n for n in ast.walk(tree) if isinstance(n, ast.Try)]
    assert sorted(ast.unparse(t.body[0]) for t in tries) == ["BudgetLedger(budgets)", "budgets.append(Budget(**row))"]


def test_the_docstring_names_the_rule():
    doc = " ".join(load_budgets.__doc__.split())
    assert ("Each refused budget row, and a repeated name, names the file (DESIGN 4.6 v1.1138): a ``ValueError`` from "
            "``Budget(...)`` or ``BudgetLedger(...)`` is raised again as ``<path>: <words>``, the refusal its cause."
            in doc)


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "load_budgets" in model_routing.__all__


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1138 a budgets file named on each refused budget row "
                                                         "(row BUDF1, ")]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1134s_and_precedes_v1_786():
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_budget_task_at_v1_1134.py): ")
    assert lines[end].startswith("- v1.786 rate limits (row BUDGET2a)")
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.6 Budgets (`budget.py`, v1.595, row B1a)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Commands", "  - Earlier sentences", "  - No major version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_load_budgets_named_v1_1138.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives(tmp_path, monkeypatch):
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    monkeypatch.chdir(tmp_path)
    for row in [dict(BASE, limit_usd=-1), dict(BASE, mode="explode"), dict(BASE, name=" b"),
                dict(BASE, task="judge @hard")]:
        _file(tmp_path, row)
        assert "`" + str(_refused("budgets.json")) + "`" in text
    _file(tmp_path, BASE, BASE)
    assert "`" + str(_refused("budgets.json")) + "`" in text
    for old in (LIMIT, MODE, TWICE):  # the old words, quoted as history
        assert "`" + old + "`" in text
    assert "`error: budget 'b' limit_usd must be above 0, got -1`" in text and "`error: <path>: `" in text
    assert "`ValueError(f\"{path}: {exc}\") from exc`" in text and "tests/test_load_budgets_named_v1_1138.py" in text


def test_the_five_items_gain_their_restated_words():
    lines = _lines()
    sent = " From v1.1138 it names the file first, `<path>: <words>` (4.6 v1.1138; " + MARK + ")."
    commands = [x for x in lines if x.startswith("  - Commands: `load_budgets` passes ")
                and (x.endswith("; the line names no file, as v1.595's refusals name none." + sent)
                     or x.endswith("; the line names no file, as v1.1108's refusals name none." + sent))]  # nit 2
    assert len(commands) == 3
    [item] = [x for x in lines if x.startswith("- `load_budgets(path) -> tuple[Budget, ...]` reads ")]
    assert item.endswith(" a missing or unknown key or a repeated name raises `ValueError`. From v1.1138 each names "
                         "the file first, a `Budget` or `BudgetLedger` refusal raised again as `<path>: <words>` "
                         "(4.6 v1.1138; " + MARK + ").")
    [later] = [x for x in lines if x.startswith("  - Not in this version: `load_budgets` still passes a `Budget` "
                                                "refusal on naming no file ")]
    assert later.endswith("got -1`, row BUDF1 (taken at v1.1138: it raises `<path>: budget 'b' limit_usd must be "
                          "above 0, got -1`, 4.6 v1.1138; " + MARK + ").")
    assert sum(MARK in x for x in lines) == 6  # five restated items and v1.1138's own restated item


def test_the_changelog_holds_v1_1138_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1138_and_the_status_line_leads_with_it until v1.1139 (row ITEMS1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1138_and_its_clause_comes_second_in_the_status_line until v1.1142 (row CI38g),
    # whose clause made v1.1138's the line's last, and
    # test_the_changelog_holds_v1_1138_and_its_clause_ends_the_status_line until v1.1143 (row OUTC1),
    # whose clause pushed v1.1138's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-67] == LINE
    assert line[-68].startswith("- v1.1137 (2026-12-26): ")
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
    assert sum(x.startswith("- v1.1138 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row ITEMS1); v1.1138, " not in status and CLAUSE not in status  # from v1.1143 (row OUTC1), whose clause pushed v1.1138's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row STKEY3)" not in status and "; v1.1133, " not in status  # from v1.1204 (row CL1)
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
