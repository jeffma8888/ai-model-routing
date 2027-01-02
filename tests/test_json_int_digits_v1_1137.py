"""DESIGN 4.8 v1.1137 (row JSON6, SCOUT iter 1130 probe; 4.8 v1.977, v1.979 and v1.1056, 8.2): a JSON file read
whole that holds an integer with more digits than the interpreter converts, `sys.get_int_max_str_digits()`, is refused
naming its file, `<path>: not JSON: <the error>`, as any other text that is no JSON is, where to v1.1136 the seven
readers let the interpreter's plain `ValueError` out naming no file. The interpreter's words differ by version, so each
test reads them from `int` on the same digits at run time. Committed ahead of the code (v1.1137 red commit).
"""

import ast
import json
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import load_records
from model_routing.tasks import _json_value
from test_json_files_not_json_v1_977 import NAMES, READ
from test_log_bom_v1_981 import run

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
TASKS = ROOT / "model_routing" / "tasks.py"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
LIMIT = getattr(sys, "get_int_max_str_digits", lambda: 0)()  # 0: no limit, or an interpreter without one
past = pytest.mark.skipif(LIMIT == 0, reason="this interpreter converts an integer of any length (limit 0)")
W310 = ("Exceeds the limit (4300) for integer string conversion: value has 4301 digits; use "
        "sys.set_int_max_str_digits() to increase the limit")  # the 3.10.20 words the block quotes
W311 = W310.replace("(4300)", "(4300 digits)")  # the 3.11.15 to 3.14.4 words
TWICE = '{"a": 1, "a": 2}'
CLAUSE = "v1.1137, spec, code and tests: a JSON file read whole whose integer has more digits than the interpreter converts is refused as `<path>: not JSON: <the error>`, naming the file, as any other text that is no JSON is, where the interpreter's words named none (row JSON6)"
LINE = "- v1.1137 (2026-12-26): spec, code and tests (4.8, row JSON6, SCOUT iter 1130 probe). The seven readers of a whole JSON file refuse an integer with more digits than `sys.get_int_max_str_digits()` allows as `<path>: not JSON: <the error>`, naming the file, where they let the interpreter's words out naming none; a file whose integers are within the limit reads as before."


def digits(n):
    return "1" * n


def words(n):
    """The interpreter's own words on an integer of ``n`` digits."""
    try:
        int(digits(n))
    except ValueError as exc:
        return str(exc)
    raise AssertionError(f"{n} digits convert")


N = digits(LIMIT + 1)
BIG = '{"n": ' + N + "}"


def refused(name, path):
    with pytest.raises(ValueError) as caught:
        READ[name](path)
    return caught.value


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


# --- a file read whole ----------------------------------------------------------------------------------------------

@past
@pytest.mark.parametrize("name", NAMES)
def test_each_reader_refuses_a_number_past_the_limit_naming_the_file(tmp_path, name):
    path = tmp_path / "big.json"
    path.write_text(BIG, encoding="utf-8")
    got = refused(name, path)
    assert type(got) is ValueError  # not json.JSONDecodeError: the decoder gives no place (4.8 v1.1137 Type)
    assert str(got) == f"{path}: not JSON: {words(LIMIT + 1)}"
    assert got.__cause__ is None and got.__suppress_context__  # raised from None


@past
def test_the_path_is_named_as_the_caller_gave_it(tmp_path, monkeypatch):
    (tmp_path / "f.json").write_text(BIG, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert str(refused("load_tasks", "f.json")) == f"f.json: not JSON: {words(LIMIT + 1)}"
    assert str(refused("Registry.load", Path("f.json"))) == f"f.json: not JSON: {words(LIMIT + 1)}"


@past
def test_a_number_at_the_limit_and_a_long_fraction_read_as_before(tmp_path):
    path = tmp_path / "f.json"
    path.write_text('{"n": ' + digits(LIMIT) + ', "x": 1.' + digits(5000) + "}", encoding="utf-8")
    value = _json_value(path)
    assert value == {"n": int(digits(LIMIT)), "x": float("1." + digits(5000))}


@pytest.mark.skipif(not hasattr(sys, "set_int_max_str_digits"), reason="no int digits limit to set")
def test_with_the_limit_at_0_the_number_reads_as_before(tmp_path):
    path = tmp_path / "f.json"
    path.write_text('{"n": ' + digits(5000) + "}", encoding="utf-8")
    old = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(0)
    try:
        value = _json_value(path)
        assert value == {"n": int(digits(5000))}
    finally:
        sys.set_int_max_str_digits(old)
    assert sys.get_int_max_str_digits() == old


@past
@pytest.mark.parametrize("data, want", [
    ("[1 2, " + N + "]", "not JSON: Expecting ',' delimiter: line 1 column 4 (char 3)"),
    ("[" + TWICE + ", " + N + "]", "duplicate name 'a' in one object: line 1 column 11 (char 10)"),
    ("[" + N + ", 1 2]", None),
    ("[" + N + ", " + TWICE + "]", None),
], ids=["no-json-first", "twice-first", "number-then-no-json", "number-then-twice"])
def test_the_decoder_meets_the_number_as_it_reads(tmp_path, data, want):
    path = tmp_path / "f.json"
    path.write_text(data, encoding="utf-8")
    got = refused("load_tasks", path)
    assert str(got) == f"{path}: {want or 'not JSON: ' + words(LIMIT + 1)}"


@past
@pytest.mark.parametrize("option", ["--tasks", "--registry", "--policy"])
def test_select_prints_one_error_line_and_exits_2(tmp_path, option):
    path = tmp_path / "big.json"
    path.write_text(BIG, encoding="utf-8")
    assert run(["select", "faithfulness_judge", option, str(path)]) == (
        2, "", f"error: {path}: not JSON: {words(LIMIT + 1)}\n")


@past
def test_a_json_lines_file_keeps_its_refusal(tmp_path):
    path = tmp_path / "big.jsonl"
    path.write_text(BIG + "\n", encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        load_records(path)
    assert str(caught.value) == f"{path}:1: invalid JSON: {words(LIMIT + 1)}"


# --- code and spec ----------------------------------------------------------------------------------------------------

def test_json_value_turns_any_other_value_error_into_its_refusal():
    tree = ast.parse(TASKS.read_text(encoding="utf-8"))
    [fn] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_json_value"]
    [handle] = [n for n in fn.body if isinstance(n, ast.Try)]
    assert [ast.unparse(h.type) for h in handle.handlers] == [
        "json.JSONDecodeError", "_NameTwice", "RecursionError", "ValueError"]
    last = handle.handlers[-1]
    assert last.name == "exc" and [ast.unparse(x) for x in last.body] == [
        "raise ValueError(f'{path}: not JSON: {exc}') from None"]


def test_the_docstring_names_the_rule():
    assert "DESIGN 4.8 v1.1137" in " ".join(_json_value.__doc__.split())


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1137 a number with more digits than the interpreter "
                                                         "converts (row JSON6, ")]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1124s_and_precedes_v1_1196s():
    # named test_the_block_follows_v1_1124s_and_ends_4_8 until v1.1196 (row WFSTEP1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_workflow_form_v1_1124.py): ")
    assert lines[end].startswith("- v1.1196 a workflow combination's step route with no white space at either "
                                 "end (row WFSTEP1, ")  # from v1.1196 (row WFSTEP1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.8 Workflows (`tasks.py`, v1.709, row CHAIN1a)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Read", "  - Type", "  - Words", "  - The limit", "  - Order", "  - Messages", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_json_int_digits_v1_1137.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    assert "`error: " + W310 + "`" in text  # the v1.1136 line, naming no file
    assert "`error: FILE: not JSON: " + W310 + "`" in text and "`" + W311 + "`" in text
    if LIMIT == 4300:
        assert words(4301) in (W310, W311)
    assert "`<path>: not JSON: <the error>`" in text
    assert "`except ValueError as exc: raise ValueError(f\"{path}: not JSON: {exc}\") from None`" in text


def test_the_changelog_holds_v1_1137_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1137_and_the_status_line_leads_with_it until v1.1138 (row BUDF1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1137_and_its_clause_comes_second_in_the_status_line until v1.1141 (row CI38f),
    # whose clause made v1.1137's the line's last, and
    # test_the_changelog_holds_v1_1137_and_its_clause_ends_the_status_line until v1.1142 (row CI38g),
    # whose clause pushed v1.1137's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-68] == LINE
    assert line[-69].startswith("- v1.1136 (2026-12-26): ")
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
    assert sum(x.startswith("- v1.1137 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row BUDF1); v1.1137, " not in status and CLAUSE not in status  # from v1.1142 (row CI38g), whose clause pushed v1.1137's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row STKEY2)" not in status and "; v1.1132, " not in status  # from v1.1204 (row CL1)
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
