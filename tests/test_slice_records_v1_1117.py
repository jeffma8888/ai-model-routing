"""DESIGN 4.2 v1.1117 (row SLICE3, review iter-1102 should-fix 1; 4.2 v1.1115, 8.3, 4.7): the four readers that test a
record's slice by their own check, `pair_results`' pairs, `audited_results`' records, promotion's outcome records and
`pair_outcomes`' `slice`, take 4.2 v1.1115's form, each reader's words gaining `and with no white space at either
end`, so a log whose audited call has a padded slice fails `select --window` and `drift` in `audited_results`' words
under every window, where v1.1116 failed `select --window` and `drift --stats` only when the call fell in the
window. Committed ahead of the code (v1.1117 red commit).
"""

import contextlib
import inspect
import io
import json
from datetime import date
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats, pair_outcomes
from model_routing import promotion as promotion_module
from model_routing.cli import main
from model_routing.monitor import audited_results, pair_results

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
A = " and with no white space at either end"
NULL = "slice must be null or a non-empty string without '@'" + A + ", got "
NONE = "slice must be None or a non-empty string without '@'" + A + ", got "
TODAY = date(2026, 11, 24)
NEW, OLD = "2026-11-20T12:00:00.000+00:00", "2026-10-01T12:00:00.000+00:00"   # in and outside the 30d window
CHEAP, MID = "x/cheap", "x/mid"
H = "a" * 64


class Name(str):
    pass


PADDED = [" hard", "hard ", " hard ", " ", "\t", "hard\n", "\u00a0hard"]
PADDED_IDS = ["leading", "trailing", "both", "space", "tab", "trailing-newline", "leading-nbsp"]
JSON_BAD = PADDED + ["", "a@b", 3, True]
JSON_BAD_IDS = PADDED_IDS + ["empty", "at", "int", "true"]
BAD = JSON_BAD + [Name("hard")]
BAD_IDS = JSON_BAD_IDS + ["subclass"]
GOOD = ["hard", "Hard", "very hard", "x", "\u00e9t\u00e9", "\u200bhard"]


def shown(value):
    return repr(value) + (" of type Name" if type(value) is Name else "")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=TODAY)
    return code, out.getvalue(), err.getvalue()


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return str(path)


# --- pair_results -------------------------------------------------------------------------------------------------

def _pair(value, pair_id="p1"):
    return {"pair_id": pair_id, "task": "judge", "routed_route": CHEAP, "shadow_route": MID,
            "routed_correct": True, "shadow_correct": False, "slice": value}


@pytest.mark.parametrize("value", BAD, ids=BAD_IDS)
def test_pair_results_refuses_the_slice_in_its_words(value):
    with pytest.raises(ValueError) as exc:
        pair_results([_pair("hard", "p0"), _pair(value)])
    assert str(exc.value) == "pair 2: " + NULL + shown(value)


@pytest.mark.parametrize("value", GOOD)
def test_pair_results_keeps_a_slice_the_rule_allows(value):
    rows = pair_results([_pair(value)])
    assert [r["slice"] for r in rows] == [value, value]


def test_pair_results_keeps_a_pair_with_no_slice():
    rows = pair_results([{k: v for k, v in _pair(None).items() if k != "slice"}])
    assert len(rows) == 2 and all("slice" not in r for r in rows)


# --- audited_results ------------------------------------------------------------------------------------------------

def rec(call_id, ts=NEW, slice=None, model=CHEAP):
    return {"ts": ts, "call_id": call_id, "task": "judge", "flavor": "cost_effective", "model": model,
            "family": "x", "attempt": 0, "final": True, "outcome": "ok", "error": None, "latency_ms": 5.0,
            "input_tokens": 1000, "output_tokens": 200, "cost_usd": 0.001, "routing_cost_usd": 0.001,
            "below_bar": False, "basis": "measured", "tags": {}, "slice": slice}


def _log(value, ts):
    log = [rec(f"c{k}") for k in range(40)] + [rec("pad", ts, value)]
    return log, {r["call_id"]: True for r in log}


@pytest.mark.parametrize("value", BAD, ids=BAD_IDS)
def test_audited_results_refuses_the_slice_in_its_words(value):
    log, audits = _log(value, NEW)
    with pytest.raises(ValueError) as exc:
        audited_results(log, audits)
    assert str(exc.value) == "call_id 'pad': " + NULL + shown(value)


@pytest.mark.parametrize("value", [" hard", "hard ", " "], ids=["leading", "trailing", "space"])
def test_audited_results_refuses_it_whatever_the_window(value):
    log, audits = _log(value, OLD)
    with pytest.raises(ValueError) as exc:
        audited_results(log, audits, since=NEW)
    assert str(exc.value) == "call_id 'pad': " + NULL + shown(value)


@pytest.mark.parametrize("value", GOOD)
def test_audited_results_keeps_a_slice_the_rule_allows(value):
    log, audits = _log(value, NEW)
    assert audited_results(log, audits)[-1]["slice"] == value


# --- select --window and drift --------------------------------------------------------------------------------------

@pytest.fixture
def files(tmp_path):
    (tmp_path / "models.json").write_text(json.dumps({"models": [
        {"id": CHEAP, "family": "x", "price_in": 0.1, "price_out": 0.2, "context_window": 100_000},
        {"id": MID, "family": "x", "price_in": 1.0, "price_out": 2.0, "context_window": 100_000}]}),
        encoding="utf-8")
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [
        {"name": "judge", "bar": 0.8, "min_samples": 30, "expected_input_tokens": 1000,
         "expected_output_tokens": 200}]}), encoding="utf-8")
    stats = Stats()
    stats.add("judge", CHEAP, 460, 500)
    stats.add("judge", MID, 470, 500)
    stats.save(tmp_path / "stats.json")
    return tmp_path


def _write_log(files, value, ts):
    log, audits = _log(value, ts)
    return (write_jsonl(files / "log.jsonl", log),
            write_jsonl(files / "audits.jsonl", [{"call_id": k, "correct": v} for k, v in audits.items()]))


def _commands(files, log, audits):
    tasks, stats = str(files / "tasks.json"), str(files / "stats.json")
    return {"select --window": ["select", "judge", "--registry", str(files / "models.json"), "--tasks", tasks,
                                "--window", "30d", "--log", log, "--audits", audits],
            "drift --stats": ["drift", "--log", log, "--audits", audits, "--tasks", tasks, "--stats", stats],
            "drift": ["drift", "--log", log, "--audits", audits, "--tasks", tasks]}


@pytest.mark.parametrize("ts", [NEW, OLD], ids=["in-window", "outside-window"])
@pytest.mark.parametrize("value", [" hard", "hard ", " "], ids=["leading", "trailing", "space"])
def test_select_window_and_drift_refuse_the_log_the_same_way_under_every_window(files, value, ts):
    log, audits = _write_log(files, value, ts)
    for name, argv in _commands(files, log, audits).items():
        assert run(argv) == (2, "", "error: call_id 'pad': " + NULL + shown(value) + "\n"), name


@pytest.mark.parametrize("ts", [NEW, OLD], ids=["in-window", "outside-window"])
def test_select_window_and_drift_read_a_slice_the_rule_allows(files, ts):
    log, audits = _write_log(files, "hard", ts)
    for name, argv in _commands(files, log, audits).items():
        code, out, err = run(argv)
        assert code in (0, 1) and out and err == "", name


# --- pair_outcomes and promote --------------------------------------------------------------------------------------

def _records(value):
    return [{"task": "judge", "slice": value, "route": CHEAP, "item": "i1", "correct": True, "dataset_sha256": H},
            {"task": "judge", "slice": value, "route": MID, "item": "i1", "correct": False, "dataset_sha256": H}]


@pytest.mark.parametrize("value", BAD, ids=BAD_IDS)
def test_pair_outcomes_refuses_a_records_slice_in_its_words(value):
    with pytest.raises(ValueError) as exc:
        pair_outcomes(_records("hard")[:1] + _records(value), task="judge", current=CHEAP, challenger=MID)
    assert str(exc.value) == "outcome record 2: " + NULL + shown(value)


@pytest.mark.parametrize("value", BAD, ids=BAD_IDS)
def test_pair_outcomes_refuses_its_slice_argument_in_its_words(value):
    with pytest.raises(ValueError) as exc:
        pair_outcomes(_records("hard"), task="judge", current=CHEAP, challenger=MID, slice=value)
    assert str(exc.value) == NONE + shown(value)


@pytest.mark.parametrize("value", GOOD)
def test_pair_outcomes_reads_a_slice_the_rule_allows(value):
    assert pair_outcomes(_records(value), task="judge", current=CHEAP, challenger=MID, slice=value) == (
        {"i1": True}, {"i1": False}, H)


def _promote(files, path):
    return run(["promote", "--task", "judge", "--challenger", MID, "--margin", "0.02",
                "--registry", str(files / "models.json"), "--tasks", str(files / "tasks.json"),
                "--stats", str(files / "stats.json"), "--priors", str(files / "none.json"),
                "--outcomes", path, "--json"])


@pytest.mark.parametrize("value", JSON_BAD, ids=JSON_BAD_IDS)
def test_promote_refuses_the_record_in_its_words_before_it_pairs(files, value):
    path = write_jsonl(files / "outcomes.jsonl", _records("hard")[:1] + _records(value))
    assert _promote(files, path) == (2, "", f"error: {path}:2: outcome record: " + NULL + shown(value) + "\n")


def test_promote_reads_a_slice_the_rule_allows(files):
    code, out, err = _promote(files, write_jsonl(files / "outcomes.jsonl", _records("hard")))
    assert (code, err) == (0, "") and json.loads(out)["pairs"] == 1


# --- code and package -------------------------------------------------------------------------------------------

def test_the_record_checks_read_is_slice_name():
    for fn in (promotion_module._slice, model_routing.monitor._audited_row, model_routing.monitor.pair_results):
        assert "is_slice_name(" in inspect.getsource(fn), fn.__name__
    for fn in (promotion_module._slice, promotion_module._check_record):
        assert "4.2 v1.1117" in fn.__doc__, fn.__name__


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


# --- the spec -------------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith("- v1.1117 a record's slice in a slice name's form ")]
    return lines, at


def test_the_block_follows_v1_1115s_tests_item():
    # named test_the_block_ends_4_2_after_v1_1115s_tests_item until v1.1118 (row SLICE4), whose block follows it
    lines, at = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_slice_calls_v1_1115.py): ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Messages", "Commands", "Not in this version", "No major version", "Unchanged",
                    "Restated in place", "Code", "Tests (tests/test_slice_records_v1_1117.py)"]
    assert lines[k].startswith("- v1.1118 the last slice readers in a slice name's form ")  # from v1.1118 (row SLICE4)
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    text = "\n".join(lines[at:at + 10])
    for words in ("pair <n>: " + NULL + "<value>", "call_id <id>: " + NULL + "<value>",
                  "outcome record <n>: " + NULL + "<value>", NONE + "<value>",
                  "ValueError: call_id 'pad': " + NULL + "' hard'"):
        assert "`" + words + "`" in text, words
    assert "`a value of type <type> whose repr raised`" in text and "` of type <type>`" in text
    assert "row SLICE4 (review iter-1102 nits 1 and 2)" in text and "93 names" in text


R17 = "4.2 v1.1117; restated at v1.1117, row SLICE3"


@pytest.mark.parametrize("prefix,words", [
    ("  - Not in this version: the readers that check a record's slice by their own test, not by `is_slice_name`, ",
     "row SLICE3 (review iter-1102 should-fix 1) (from v1.1117 each of these readers takes this block's form and "
     "refuses such a slice in its own words, so such a log fails the same way under every window, " + R17 + ")."),
    ("  - Checks, each a `ValueError` naming the pair by its 1-based position, every pair checked, ",
     "a `slice` that is neither None nor a non-empty `str` without `@` (from v1.1117 nor one in 4.2 v1.1115's form, "
     + R17 + ");"),
    ("  - Checks, each a `ValueError` before any row is returned, in this order: an item of `records`",
     "whose `slice` is not None and not a non-empty `str` without `@` (from v1.1117 not one in 4.2 v1.1115's form, "
     + R17 + "),"),
    ("- v1.603 `pair_outcomes(records, *, task, current, challenger, slice=None, dataset_sha256=None) ",
     "whose `slice` is None or a non-empty `str` without `@` (from v1.1117 one in 4.2 v1.1115's form, for the records "
     "and for `slice`, " + R17 + "),"),
], ids=["v1.1115-not-in", "8.3-v1.613", "8.3-v1.632", "4.7-v1.603"])
def test_the_sentences_are_restated_in_place(prefix, words):
    [line] = [x for x in _lines() if x.startswith(prefix)]
    assert line.count(words) == 1


LINE = ("- v1.1117 (2026-12-25): spec, code and tests (4.2, row SLICE3). `pair_results`' pairs, `audited_results`' "
        "records, promotion's outcome records and `pair_outcomes`' `slice` take v1.1115's form, each reader's words "
        "gaining `and with no white space at either end`, so a log whose audited call has a padded slice fails `select "
        "--window` and `drift` in `audited_results`' words under every window, where v1.1116 failed `select --window` "
        "and `drift --stats` only when the call fell in the window.")  # review iter-1104 nit 1
CLAUSE = ("v1.1117, spec, code and tests: a pair's, an audited call's and an outcome record's slice, and "
          "`pair_outcomes`' `slice`, are refused when padded or no plain `str`, as a call's slice is from v1.1115, so a "
          "log holding one fails `select --window` and `drift` the same way under every window (row SLICE3)")


def test_the_changelog_holds_v1_1117_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1117_and_the_status_line_leads_with_it until v1.1118 (row SLICE4),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1117_and_its_clause_comes_second_in_the_status_line until v1.1121 (row FAM1b),
    # whose clause made v1.1117's the line's last, and
    # test_the_changelog_holds_v1_1117_and_its_clause_ends_the_status_line until v1.1122 (row POL3),
    # whose clause pushed v1.1117's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-88] == LINE
    assert line[-89].startswith("- v1.1116 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1117 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SLICE4); v1.1117, " not in status and CLAUSE not in status  # from v1.1122 (row POL3), whose clause pushed v1.1117's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row TASKN2a)" not in status and "; v1.1112, " not in status  # from v1.1204 (row CL1)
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
