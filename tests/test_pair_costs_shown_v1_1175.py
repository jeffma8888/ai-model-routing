"""DESIGN 8.3 v1.1175 (row PAIRC1, SCOUT iter 1140 probe): `pair_results` with `records` reads each log cost it checks,
a kept pair's two final records' and a routed cascade's or procedure's earlier records', by `_finite_cost` and shows a
refused one by `_shown`, so a `cost_usd` that is an `int` too large for a float is refused naming the pair, where
`isfinite` raised `OverflowError`, and `model-routing pairs --results` on such a log prints one `error:` line, exit 2,
and writes no file. Committed ahead of the code (v1.1175 red commit).
"""

import inspect
import json
import math
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import (
    Budget, Cascade, ProcedureResult, Procedure, audited_results, budget_report, load_records, opportunities,
    pair_results, report, shadow_pairs,
)
from model_routing import monitor
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
CHEAP, MID, BEST = "fiction/cheap", "fiction/mid", "fiction/best"
CASCADE = Cascade(CHEAP, MID, "sig").id
POLLING = Procedure("poll", "v1", lambda value, call: ProcedureResult("x"), max_model_calls=2, max_tool_calls=5,
                    model=CHEAP).id
D309 = 2 ** 1024 - 2 ** 970  # the least int the float conversion refuses, written apart from the code
D400 = 10 ** 399
EDGE = D309 - 1  # rounds to the largest float
BIG = [D309, D400]
RAISED = "a value of type int whose repr raised"
CLAUSE = ("v1.1175, spec, code and tests: `pair_results` reads each log cost it checks by `_finite_cost` and shows a "
          "refused one by `_shown`, so a `cost_usd` that is an `int` too large for a float is refused naming the pair, "
          "where `isfinite` raised `OverflowError`, and `model-routing pairs --results` on such a log prints one "
          "`error:` line, exit 2, where it ended in a traceback (row PAIRC1)")
LINE = ("- v1.1175 (2026-12-30): spec, code and tests (8.3, row PAIRC1). `pair_results` with `records` reads each cost "
        "it checks, a kept pair's two final records' and a routed cascade's or procedure's earlier records', by "
        "`_finite_cost` and shows a refused one by `_shown`, so an `int` too large for a float, such as "
        "`2**1024 - 2**970` or `10**399`, is refused naming the pair, where it raised `OverflowError`; "
        "`model-routing pairs --results` on such a log prints one `error:` line, exit 2, and writes no file.")


class NoRepr:
    """A value whose `repr` raises an `Exception`."""

    def __repr__(self):
        raise RuntimeError("no repr")


def rec(model, cost, *, call="c0", attempt=0, final=True, outcome="ok", escalated=None, cascade=True, **extra):
    out = {"call_id": call, "task": "judge", "model": model, "attempt": attempt, "final": final, "outcome": outcome,
           "cost_usd": cost, "slice": None, "pair_id": call, "shadow": False}
    if cascade:
        out.update(cascade=CASCADE, escalated=escalated)
    out.update(extra)
    return out


def shadow_rec(cost=0.02, *, call="c0"):
    return {"call_id": call + "-s", "task": "judge", "model": BEST, "attempt": 0, "final": True, "outcome": "ok",
            "cost_usd": cost, "slice": None, "pair_id": call, "shadow": True}


def pairs_of(route):
    return [{"pair_id": "c0", "task": "judge", "slice": None, "routed_route": route, "shadow_route": BEST,
             "shadow_call_id": "c0-s", "shadow_outcome": "ok", "routed_correct": True, "shadow_correct": True}]


def routed_words(shown, position=1):
    return f"pair {position}: the routed final record's cost_usd must be a finite number >= 0, got {shown}"


def shadow_words(shown):
    return f"pair 1: the shadow final record's cost_usd must be a finite number >= 0, got {shown}"


def earlier_words(route, shown):
    return f"pair 1: a record of its routed entry {route!r} before its final one has cost_usd {shown}, not a finite number >= 0"


def places(value):
    """Each place a cost is checked: (name, route, records, words with the value shown)."""
    return [
        ("routed final", CHEAP, [rec(CHEAP, value, cascade=False), shadow_rec()], routed_words),
        ("shadow final", CHEAP, [rec(CHEAP, 0.001, cascade=False), shadow_rec(value)], shadow_words),
        ("cascade cheap leg", CASCADE, [rec(CHEAP, value, final=False, escalated=True),
                                        rec(MID, 0.004, attempt=1, escalated=True), shadow_rec()],
         lambda shown: earlier_words(CASCADE, shown)),
        ("cascade final", CASCADE, [rec(CHEAP, 0.001, final=False, escalated=True),
                                    rec(MID, value, attempt=1, escalated=True), shadow_rec()], routed_words),
        ("procedure model call", POLLING, [rec(CHEAP, value, final=False, cascade=False, procedure="poll",
                                               procedure_version="v1"),
                                           rec(POLLING, 0.0005, attempt=1, cascade=False, procedure="poll",
                                               procedure_version="v1", model_calls=1), shadow_rec()],
         lambda shown: earlier_words(POLLING, shown)),
    ]


PLACES = [name for name, *_ in places(0)]


def refused(route, records):
    with pytest.raises(ValueError) as caught:
        pair_results(pairs_of(route), records=records)
    return str(caught.value)


# --- the values ---------------------------------------------------------------------------------------------------

def test_the_values_are_the_ones_the_spec_names():
    assert [len(str(v)) for v in BIG] == [309, 400]
    for value in BIG:
        with pytest.raises(OverflowError):
            float(value)
    assert float(EDGE) == sys.float_info.max


@pytest.mark.parametrize("value", BIG, ids=["309 digits", "400 digits"])
@pytest.mark.parametrize("place", PLACES)
def test_a_cost_too_large_for_a_float_is_refused_in_its_check_s_words(place, value):
    [(_, route, records, words)] = [p for p in places(value) if p[0] == place]
    assert refused(route, records) == words(repr(value))


@pytest.mark.parametrize("value, shown", [(10 ** 5000, RAISED), (NoRepr(), "a value of type NoRepr whose repr raised")],
                         ids=["10**5000", "NoRepr"])
@pytest.mark.parametrize("place", PLACES)
def test_a_cost_whose_repr_raises_is_shown_by_shown(place, value, shown):
    [(_, route, records, words)] = [p for p in places(value) if p[0] == place]
    assert refused(route, records) == words(shown)


@pytest.mark.parametrize("value, shown", [(-1, "-1"), (float("nan"), "nan"), (True, "True"), ("0.5", "'0.5'"),
                                          (float("inf"), "inf"), (None, "None")])
@pytest.mark.parametrize("place", PLACES)
def test_every_value_v1_1174_refused_keeps_its_words(place, value, shown):
    [(_, route, records, words)] = [p for p in places(value) if p[0] == place]
    assert refused(route, records) == words(shown)


def test_the_edge_int_is_taken_as_recorded():
    rows = pair_results(pairs_of(CHEAP), records=[rec(CHEAP, EDGE, cascade=False), shadow_rec(EDGE)])
    assert [r["cost_usd"] for r in rows] == [EDGE, EDGE] and type(rows[0]["cost_usd"]) is int
    rows = pair_results(pairs_of(CHEAP), records=[rec(CHEAP, 0, cascade=False), shadow_rec(0.25)])
    assert [r["cost_usd"] for r in rows] == [0, 0.25]


def test_two_cascade_legs_of_the_edge_int_sum_past_the_largest_float():
    records = [rec(CHEAP, EDGE, final=False, escalated=True), rec(MID, EDGE, attempt=1, escalated=True), shadow_rec()]
    assert refused(CASCADE, records) == f"pair 1: the costs of its routed entry {CASCADE!r} sum past the largest float"
    records = [rec(CHEAP, EDGE, final=False, escalated=True), rec(MID, 0, attempt=1, escalated=True), shadow_rec()]
    assert pair_results(pairs_of(CASCADE), records=records)[0]["cost_usd"] == sys.float_info.max


def test_the_routed_side_is_named_before_the_shadow_and_the_finals_before_the_legs():
    assert refused(CHEAP, [rec(CHEAP, D309, cascade=False), shadow_rec(D400)]) == routed_words(repr(D309))
    records = [rec(CHEAP, D309, final=False, escalated=True), rec(MID, 0.004, attempt=1, escalated=True),
               shadow_rec(D400)]
    assert refused(CASCADE, records) == shadow_words(repr(D400))


# --- a log read back, the command and the other readers ------------------------------------------------------------

def log_rec(call, model, cost, *, shadow=False):
    return {"ts": "2026-11-23T00:00:00Z", "call_id": call + ("-s" if shadow else ""), "task": "judge",
            "flavor": "cost_effective", "model": model, "attempt": 0, "final": True, "outcome": "ok", "cost_usd": cost,
            "tags": {"shadow": "true"} if shadow else {}, "slice": None, "pair_id": call, "shadow": shadow}


def write_log(path, routed_costs):
    log = []
    for call, cost in routed_costs:
        log += [log_rec(call, CHEAP, cost), log_rec(call, BEST, 0.01, shadow=True)]
    path.write_text("".join(json.dumps(r) + "\n" for r in log), encoding="utf-8")
    return path


AUDITS = {"p0": True, "p0-s": True, "p1": True, "p1-s": False}


@pytest.mark.parametrize("value", BIG, ids=["309 digits", "400 digits"])
def test_a_log_read_back_is_refused_naming_its_pair(tmp_path, value):
    records = load_records(write_log(tmp_path / "calls.jsonl", [("p0", value), ("p1", 0.002)]))
    assert records[0]["cost_usd"] == value
    pairs = shadow_pairs(records, checked=True)
    assert [p["pair_id"] for p in pairs] == ["p0", "p1"]
    with pytest.raises(ValueError) as caught:
        pair_results(pairs, records=records)
    assert str(caught.value) == routed_words(repr(value))
    records = load_records(write_log(tmp_path / "second.jsonl", [("p0", 0.001), ("p1", value)]))
    with pytest.raises(ValueError) as caught:
        pair_results(shadow_pairs(records, checked=True), records=records)
    assert str(caught.value) == routed_words(repr(value), position=2)


def test_pairs_results_prints_one_error_line_and_writes_no_file(tmp_path, capsys):
    log = write_log(tmp_path / "calls.jsonl", [("p0", D309), ("p1", 0.002)])
    out, results = tmp_path / "pairs.jsonl", tmp_path / "results.jsonl"
    code = main(["pairs", "--log", str(log), "--out", str(out), "--checked", "--results", str(results)])
    captured = capsys.readouterr()
    assert (code, captured.out) == (2, "")
    assert captured.err == "error: " + routed_words(str(D309)) + "\n"
    assert not out.exists() and not results.exists()
    code = main(["pairs", "--log", str(log), "--out", str(out), "--checked"])
    captured = capsys.readouterr()
    assert (code, captured.err) == (0, "")
    assert captured.out == f"wrote 2 pairs to {out}: 2 with both sides labelled\n"
    assert len(load_records(out)) == 2 and not results.exists()


def test_the_other_log_readers_do_as_the_spec_says(tmp_path):
    records = load_records(write_log(tmp_path / "calls.jsonl", [("p0", D309), ("p1", 0.002)]))
    unchanged = load_records(write_log(tmp_path / "ok.jsonl", [("p0", 0.001), ("p1", 0.002)]))
    assert len(shadow_pairs(records, checked=True)) == 2
    words = f"record 0 (call_id 'p0'): cost_usd must be a finite number >= 0, got {D309}"
    for read in (report, opportunities, lambda r: budget_report(r, [Budget(name="b", limit_usd=1.0, mode="warn")])):
        with pytest.raises(ValueError) as caught:
            read(records)
        assert str(caught.value) == words
    assert audited_results(records, AUDITS) == audited_results(unchanged, AUDITS)


def test_audited_results_refuses_such_a_procedure_leg_naming_the_call():
    # review iter-1174 should-fix 1: a procedure's row needs its cost, so v1.938's reading refuses the leg
    records = [rec(CHEAP, 0.0014, final=False, cascade=False, procedure="poll", procedure_version="v1"),
               rec(POLLING, 0.0005, attempt=1, cascade=False, procedure="poll", procedure_version="v1", model_calls=1)]
    assert [r["cost_usd"] for r in audited_results(records, {"c0": True})] == [math.fsum([0.0014, 0.0005])]
    records[0]["cost_usd"] = D309
    with pytest.raises(ValueError) as caught:
        audited_results(records, {"c0": True})
    assert str(caught.value) == (f"call_id 'c0': a record of its procedure {POLLING!r} before its closing one has "
                                 f"cost_usd {D309!r}, not a finite number >= 0")


# --- the code ------------------------------------------------------------------------------------------------------

def test_the_code_reads_each_cost_by_finite_cost_and_shows_it_by_shown():
    source = inspect.getsource(monitor._pair_costs)
    assert "isfinite(cost)" not in source
    assert source.count("if not _finite_cost(cost):") == 2 and source.count("{_shown(cost)}") == 2
    assert "{cost!r}" not in source
    doc = " ".join(monitor._pair_costs.__doc__.split())
    assert "From v1.1175 each cost is read by ``_finite_cost`` and a refused one shown by ``_shown`` (DESIGN 8.3 v1.1175)." in doc
    assert monitor._shown is model_routing.stats._shown


def test_the_package_keeps_its_names_and_lines():
    assert len(model_routing.__all__) == 93
    lines = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in (ROOT / "model_routing").glob("*.py"))
    from test_provider_args_v1_1189 import ADDED_V1_1189  # v1.1189 (row PROV1): 44 lines, all providers.py
    from test_executor_count_index_v1_1190 import ADDED_V1_1190  # v1.1190 (row IDX1): 5 lines, all executor.py
    from test_pair_sum_index_v1_1191 import ADDED_V1_1191  # v1.1191 (row IDX2): 3 lines, all executor.py
    from test_model_id_v1_1193 import ADDED_V1_1193  # v1.1193 (row REG2): 20 lines, registry.py and router.py
    from test_exclude_padded_v1_1194 import ADDED_V1_1194  # v1.1194 (row EXCL2): 5 lines, all router.py
    from test_rate_limiter_key_v1_1195 import ADDED_V1_1195  # v1.1195 (row RL1): 4 lines, all budget.py
    from test_workflow_step_route_v1_1196 import ADDED_V1_1196  # v1.1196 (row WFSTEP1): 7 lines, all stats.py
    from test_promote_exclude_v1_1197 import ADDED_V1_1197  # v1.1197 (row PROMEX1): 2 lines, all cli.py
    from test_promote_combination_v1_1198 import ADDED_V1_1198  # v1.1198 (row PROMCOMB1): 5 lines, all cli.py
    from test_rate_limiter_model_v1_1199 import ADDED_V1_1199  # v1.1199 (row RL2): 5 lines, all budget.py
    from test_stats_model_keys_v1_1200 import ADDED_V1_1200  # v1.1200 (row STATSKEY1): 12 lines, all stats.py
    from test_session_route_v1_1201 import ADDED_V1_1201  # v1.1201 (row SESS4): 5 lines, all router.py
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert lines - ADDED_V1_1189 - ADDED_V1_1190 - ADDED_V1_1191 - ADDED_V1_1193 - ADDED_V1_1194 - ADDED_V1_1195 - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 < 15_500  # from v1.1189 (row PROV1), v1.1190 (row IDX1), v1.1191 (row IDX2), v1.1193 (row REG2), v1.1194 (row EXCL2), v1.1195 (row RL1), v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)


# --- the spec -------------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return "\u2013" not in text and "\u2014" not in text and text.isascii()


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith(
        "- v1.1175 `pair_results`' cost checks read a cost by `_finite_cost` (row PAIRC1, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_ends_8_3_after_v1_1140s_tests_item():
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_report_by_v1_1140.py): ")
    assert lines[end] == "" and lines[end + 1] == "## 9. Data files"
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == '### 8.3 `report(records, by="model") -> list[dict]`'
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Order", "  - Commands", "  - Other log readers (the row asks)",
        "  - No major version", "  - Not in this version", "  - Unchanged", "  - Code",
        "  - Tests (tests/test_pair_costs_shown_v1_1175.py)"]
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x for x in lines[at:end])


def test_the_block_states_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for phrase in ("At 91e89ecf", "`2**1024 - 2**970` (309 digits, the least `int` the float conversion refuses)",
                   "`10**399` (400 digits)", "`OverflowError: int too large to convert to float`",
                   "`pair 1: the routed final record's cost_usd must be a finite number >= 0, got -1`",
                   "`pair <n>: the routed final record's cost_usd must be a finite number >= 0, got <shown>`",
                   "`pair <n>: a record of its routed entry <route> before its final one has cost_usd <shown>, not a "
                   "finite number >= 0`",
                   "`pair 1: the routed final record's cost_usd must be a finite number >= 0, got a value of type int "
                   "whose repr raised`",
                   "`pair 1: the routed final record's cost_usd must be a finite number >= 0, got 17976931348623158...` "
                   "with its 309 digits",
                   "`record 0 (call_id 'p0'): cost_usd must be a finite number >= 0, got ...`",
                   "a pair with a bad routed and a bad shadow cost gets the routed one's words",
                   "exit 2, nothing on stdout, and writes neither the pair file nor FILE",
                   "`2**1024 - 2**970 - 1`, which the conversion rounds to the largest float, was taken",
                   "(row SHOWN5)", "from 15,499 lines to 15,498", "keeps its 93 names",
                   "a plain call's or a cascade's row holds no `cost_usd`",
                   "`call_id 'c0': a record of its procedure 'proc:poll@v1+fiction/cheap' before its closing one has "
                   "cost_usd ..., not a finite number >= 0`"):
        assert text.count(phrase) == 1, phrase
    assert str(D309).startswith("17976931348623158")
    with pytest.raises(ValueError) as caught:
        pair_results(pairs_of(CHEAP), records=[rec(CHEAP, -1, cascade=False), shadow_rec()])
    assert "`" + str(caught.value) + "`" in text
    with pytest.raises(ValueError) as caught:
        pair_results(pairs_of(CHEAP), records=[rec(CHEAP, 10 ** 5000, cascade=False), shadow_rec()])
    assert "`" + str(caught.value) + "`" in text


def test_the_changelog_holds_v1_1175_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1175_and_the_status_line_leads_with_it until v1.1176 (row EST2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1175_and_its_clause_comes_second_in_the_status_line until v1.1179 (row SHOWN3),
    # whose clause made v1.1175's the line's last, and
    # test_the_changelog_holds_v1_1175_and_its_clause_ends_the_status_line until v1.1180 (row SHOWN4),
    # whose clause pushed v1.1175's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-30] == LINE
    assert line[-31].startswith("- v1.1174 (2026-12-30): ")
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
    assert sum(x.startswith("- v1.1175 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row EST2); v1.1175, " not in status and CLAUSE not in status  # from v1.1180 (row SHOWN4), whose clause pushed v1.1175's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row WFOVF1)" not in status and "; v1.1170, " not in status  # from v1.1204 (row CL1)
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
