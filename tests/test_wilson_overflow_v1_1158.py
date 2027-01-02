"""DESIGN 4.3 v1.1158 (row WIL1, SCOUT iter 1130 probe; 4.3 v1.140, v1.1073 and v1.1139): `wilson_lower_bound` and
`items_needed` refuse a `success`, `bar` or `confidence` that is an `int` too large for a float in v1.1073's words, and
at 1 or more successes a `trials` or `max_items` whose `4 * n * n` no float holds, naming it, each as `ValueError`,
where each ended in `OverflowError: int too large to convert to float`. Committed ahead of the code (v1.1158 red
commit).
"""

import inspect
import json
from math import isqrt, sqrt
from pathlib import Path
from statistics import NormalDist, StatisticsError

import pytest

from model_routing import items_needed, main, wilson_lower_bound
from model_routing import stats as stats_module

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
BIG = 10 ** 400
HUGE = 10 ** 5000  # more digits than the interpreter's limit for integer string conversion
EDGE = 2 ** 1024 - 2 ** 970  # the least int that float() refuses, written apart from the code
M = isqrt((EDGE - 1) // 4)  # the largest n whose 4 * n * n a float holds
NEAR_ONE = 0.9999999999999999  # a confidence in (0, 1) that inv_cdf refuses (4.3 v1.1073)
REPR_RAISED = "a value of type int whose repr raised"
TRIALS = "trials is too large for the bound's floating-point arithmetic, got "
MAX_ITEMS = "max_items is too large for the bound's floating-point arithmetic, got "
CLAUSE = ("v1.1158, spec, code and tests: `wilson_lower_bound` and `items_needed` refuse a rate that is an `int` too "
          "large for a float in v1.1073's words, and a `trials` or `max_items` too large for the bound's "
          "floating-point arithmetic naming it, each as `ValueError`, where each ended in `OverflowError` (row WIL1)")
LINE = ("- v1.1158 (2026-12-29): spec, code and tests (4.3, row WIL1, SCOUT iter 1130 probe). `wilson_lower_bound` and "
        "`items_needed` refuse a `success`, `bar` or `confidence` that is an `int` too large for a float in v1.1073's "
        "words, and at 1 or more successes a `trials` or `max_items` whose `4 * n * n` no float holds, from about "
        "`6.7 * 10**153`, naming it, each as `ValueError`, where each ended in `OverflowError`; every answer is kept.")
# each call with a rate past a float's range: (label, call, name, interval)
RATES = [
    ("wilson confidence", lambda v: wilson_lower_bound(1, 3, v), "confidence", "(0, 1)"),
    ("items_needed success", lambda v: items_needed(v, 0.8), "success", "[0, 1]"),
    ("items_needed bar", lambda v: items_needed(0.9, v), "bar", "[0, 1]"),
    ("items_needed confidence", lambda v: items_needed(0.9, 0.8, v), "confidence", "(0, 1)"),
]


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def v1_1157(successes, trials, confidence=0.95):
    """v1.1157's formula, as model_routing/stats.py wrote it, for 1 or more successes."""
    z = NormalDist().inv_cdf(1 - (1 - confidence) / 2)
    n, p = trials, successes / trials
    lb = (p + z * z / (2 * n) - z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)
    return max(0.0, lb)


def _refused(call, words):
    with pytest.raises(ValueError) as info:
        call()
    assert type(info.value) is ValueError and str(info.value) == words
    return info


@pytest.mark.parametrize("value", [BIG, -BIG], ids=["10**400", "-10**400"])
@pytest.mark.parametrize("label, call, name, interval", RATES, ids=[r[0] for r in RATES])
def test_a_rate_past_a_floats_range_is_refused_in_v1_1073s_words(label, call, name, interval, value):
    _refused(lambda: call(value), f"{name} must be a finite number in {interval}, got {value!r}")


@pytest.mark.parametrize("label, call, name, interval", RATES, ids=[r[0] for r in RATES])
def test_a_rate_past_the_repr_limit_is_shown_by_shown(label, call, name, interval):
    _refused(lambda: call(HUGE), f"{name} must be a finite number in {interval}, got {REPR_RAISED}")


@pytest.mark.parametrize("value", [2, -1, float("nan"), float("inf"), "0.9", True], ids=repr)
@pytest.mark.parametrize("label, call, name, interval", RATES, ids=[r[0] for r in RATES])
def test_the_controls_keep_their_words(label, call, name, interval, value):
    _refused(lambda: call(value), f"{name} must be a finite number in {interval}, got {value!r}")


@pytest.mark.parametrize("value", [0, 1], ids=["0", "1"])
def test_an_int_rate_in_range_is_taken(value):
    assert items_needed(value, value, 0.95, 10) == (1 if value == 0 else items_needed(1.0, 1.0, 0.95, 10))
    assert items_needed(0.9, value) == (1 if value == 0 else None)


def test_the_ceiling_is_the_largest_count_whose_4_n_n_a_float_holds():
    assert float(EDGE - 1) == 1.7976931348623157e308
    with pytest.raises(OverflowError):
        float(EDGE)
    assert 4 * M * M < EDGE <= 4 * (M + 1) * (M + 1)
    assert M == isqrt(2 ** 1022 - 2 ** 968 - 1) and len(str(M)) == 154 and 2 ** 510 < M < 2 ** 511 - 2 ** 456
    assert stats_module._MAX_TRIALS == M
    assert float(M + 1) == pytest.approx(6.7e153, rel=1e-2)


@pytest.mark.parametrize("confidence", [1e-17, 1e-9, 0.5, 0.95, 0.9999999999999998])  # review iter-1155 nit 1
@pytest.mark.parametrize("successes", [lambda n: 1, lambda n: n // 2, lambda n: n], ids=["1", "half", "all"])
def test_the_bound_is_v1_1157s_at_the_ceiling_and_refused_above_it_where_the_formula_raised(successes, confidence):
    assert wilson_lower_bound(successes(M), M, confidence) == v1_1157(successes(M), M, confidence)
    with pytest.raises(OverflowError):
        v1_1157(successes(M + 1), M + 1, confidence)
    _refused(lambda: wilson_lower_bound(successes(M + 1), M + 1, confidence), TRIALS + repr(M + 1))


def test_the_bound_at_the_ceiling_has_its_values():
    assert wilson_lower_bound(M, M) == 1.0 and wilson_lower_bound(M // 2, M) == 0.5
    assert wilson_lower_bound(1, M) == pytest.approx(2.633160556259681e-155, rel=1e-9)
    assert wilson_lower_bound(1, 2 ** 510) == pytest.approx(5.27e-155, rel=1e-3)


@pytest.mark.parametrize("trials", [BIG, HUGE, M + 1], ids=["10**400", "10**5000", "ceiling+1"])
def test_0_successes_return_0_at_any_trials(trials):
    assert wilson_lower_bound(0, trials) == 0.0
    assert wilson_lower_bound(0, trials, 0.5) == 0.0


@pytest.mark.parametrize("successes", [1, BIG], ids=["1", "10**400"])
def test_the_probes_counts_are_refused_naming_trials(successes):
    _refused(lambda: wilson_lower_bound(successes, BIG), TRIALS + repr(BIG))


def test_a_count_past_the_repr_limit_is_shown_by_shown():
    _refused(lambda: wilson_lower_bound(1, HUGE), TRIALS + REPR_RAISED)
    _refused(lambda: items_needed(0.5, 0.5, 0.95, HUGE), MAX_ITEMS + REPR_RAISED)


def test_the_order_of_the_checks():
    _refused(lambda: wilson_lower_bound(1, BIG, float("nan")), "confidence must be a finite number in (0, 1), got nan")
    _refused(lambda: wilson_lower_bound(1, BIG, BIG), f"confidence must be a finite number in (0, 1), got {BIG!r}")
    _refused(lambda: wilson_lower_bound(1, BIG, NEAR_ONE), TRIALS + repr(BIG))  # StatisticsError until v1.1158
    with pytest.raises(StatisticsError):
        wilson_lower_bound(1, M, NEAR_ONE)  # at the ceiling, inv_cdf's own refusal, as at v1.1073
    _refused(lambda: wilson_lower_bound(2, 1), "invalid counts: successes=2, trials=1")
    _refused(lambda: items_needed(BIG, 0.8, 0.95, BIG), f"success must be a finite number in [0, 1], got {BIG!r}")
    _refused(lambda: items_needed(0.9, 0.8, 0.95, 0), "max_items must be an integer >= 1, got 0")
    _refused(lambda: items_needed(0.5000000009, 0.5, NEAR_ONE, BIG), MAX_ITEMS + repr(BIG))  # StatisticsError until v1.1158


def test_items_needed_with_a_start_or_an_answer_at_once_answers_at_10_400():
    assert items_needed(0.9, 0.8, 0.95, BIG) == 74
    assert items_needed(0.5, 0.8, 0.95, BIG) is None
    assert items_needed(0.0, 0.0, 0.95, BIG) == 1
    assert items_needed(0.3, 0.0, 0.95, HUGE) == 1


@pytest.mark.parametrize("success, bar, max_items", [
    (0.5000000009, 0.5, BIG), (0.5, 0.5, BIG), (0.5, 0.5, M + 1), (1.0, 0.9999999995, BIG)],
    ids=["gap 9e-10", "tie", "tie at ceiling+1", "gap 5e-10"])
def test_items_needed_with_no_start_refuses_a_max_items_above_the_ceiling(success, bar, max_items):
    assert stats_module._scan_start(success, bar, 0.95) is None  # a gap below 10**-9, a tie included
    _refused(lambda: items_needed(success, bar, 0.95, max_items), MAX_ITEMS + repr(max_items))


def test_items_needed_with_0_planned_successes_at_max_items_answers():
    assert stats_module._planned_successes(1e-160, M + 1) == 0
    assert items_needed(1e-160, 1e-160, 0.95, M + 1) is None


def test_a_start_for_a_gap_of_10_9_at_the_largest_confidence_is_below_10_20():
    confidence = 0.9999999999999998
    assert 1 - (1 - confidence) / 2 < 1.0
    start = stats_module._scan_start(0.500000001, 0.5, confidence)
    assert isinstance(start, int) and 10 ** 18 < start < 10 ** 20 < M


def test_plan_prints_the_error_line_and_exits_2(capsys):
    assert main(["plan", "--success", "0.5000000009", "--bar", "0.5", "--max-items", str(BIG)]) == 2
    out, err = capsys.readouterr()
    assert out == "" and err == "error: " + MAX_ITEMS + str(BIG) + "\n"
    assert main(["plan", "--success", "0.9", "--bar", "0.8", "--max-items", str(BIG)]) == 0
    out, err = capsys.readouterr()
    assert err == "" and len(out.splitlines()) == 6 and "items:       74\n" in out


def test_select_over_a_stats_key_above_the_ceiling_prints_the_error_line_and_exits_2(tmp_path, capsys):
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({"stats": [{"task": "faithfulness_judge", "model": "anthropic/claude-haiku-5.5",
                                           "successes": 1, "trials": BIG}]}), encoding="utf-8")
    assert main(["select", "faithfulness_judge", "--stats", str(path)]) == 2
    out, err = capsys.readouterr()
    row = {"task": "faithfulness_judge", "model": "anthropic/claude-haiku-5.5", "successes": 1, "trials": BIG}
    assert out == "" and err == (f"error: {path}: trials would be {BIG} on 'anthropic/claude-haiku-5.5' on "
                                 "'faithfulness_judge' at successes=1, too large for the bound's floating-point "
                                 f"arithmetic: {row!r}\n")  # from v1.1161 (row STCNT1): Stats.load refuses the row


def test_the_code():
    rate = inspect.getsource(stats_module._check_rate)
    assert "isinstance(value, float) and not isfinite(value)" in rate and "_shown(value)" in rate
    assert "{value!r}" not in rate
    source = inspect.getsource(stats_module)
    assert source.count("_MAX_TRIALS = isqrt(2**1022 - 2**968 - 1)") == 1
    wilson = inspect.getsource(stats_module.wilson_lower_bound)
    assert wilson.count("if successes and trials > _MAX_TRIALS:") == 1
    assert wilson.index("_check_rate(") < wilson.index("if successes and trials > _MAX_TRIALS:") < wilson.index(
        "if trials == 0:")
    needed = inspect.getsource(stats_module.items_needed)
    assert needed.count("first = max_items if start is None else min(max_items, start)") == 1
    assert needed.count("if first > _MAX_TRIALS and _planned_successes(success, first) >= 1:") == 1
    assert needed.index("start = _scan_start(") < needed.index("if first > _MAX_TRIALS") < needed.index(
        "for n in range(")
    for doc in (stats_module.wilson_lower_bound.__doc__, stats_module.items_needed.__doc__):
        assert "v1.1158" in doc


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1158 the bound's arguments past a float's range "
                                                         "(row WIL1, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1139s_and_v1_1161s_follows_it():
    # named test_the_block_ends_4_3_after_v1_1139s until v1.1161 (row STCNT1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_items_needed_start_v1_1139.py): ")
    assert lines[end].startswith("- v1.1161 a stats key's counts within the bound's ceiling (row STCNT1, ")  # from v1.1161 (row STCNT1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - Commands", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_wilson_overflow_v1_1158.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_the_rule_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("`OverflowError: int too large to convert to float`", "`isqrt(2**1022 - 2**968 - 1) + 1`",
                  "`2**1024 - 2**970`, the least `int` that `float` refuses", "about `6.7 * 10**153`",
                  "`z * z / (4 * n * n)`", "`(1, 2**510)` gave about `5.27e-155`", "`(0, 10**400)` 0.0",
                  "`items_needed(0.5000000009, 0.5, 0.95, 10**400)`", "`items_needed(0.5, 0.5, 0.95, 10**400)`",
                  "`10**400`'s 401 digits", "`_MAX_TRIALS`, `isqrt(2**1022 - 2**968 - 1)`",
                  "`a value of type int whose repr raised`", "`items_needed(0.9, 0.8, 0.95, 10**400)` is 74, its start 94",
                  "`items_needed(1e-160, 1e-160, 0.95, _MAX_TRIALS + 1)` None", "below `10**20`",
                  "`wilson_lower_bound(1, 10**400, float('nan'))`", "(0.9999999999999999, v1.1073)",
                  "`ValueError: " + TRIALS + "<value>`", "`ValueError: " + MAX_ITEMS + "<value>`",
                  "a number of 154 digits", "`error: " + MAX_ITEMS + "` and its digits and exits 2",
                  "`error: " + TRIALS + "` and its digits and exits 2", "(row STCNT1)",
                  "`model_routing.__all__` keeps its 93 names", "tests/test_wilson_overflow_v1_1158.py"):
        assert text.count(words) >= 1, words
    assert len(str(BIG)) == 401 and len(str(M)) == 154 and stats_module._scan_start(0.9, 0.8, 0.95) == 94
    assert wilson_lower_bound(1, 2 ** 510) == pytest.approx(5.27e-155, rel=1e-3)
    assert stats_module._planned_successes(1e-160, M + 1) == 0
    _refused(lambda: wilson_lower_bound(1, 3, 2), "confidence must be a finite number in (0, 1), got 2")
    _refused(lambda: items_needed(2, 0.8), "success must be a finite number in [0, 1], got 2")
    assert "2` or `success must be a finite number in [0, 1], got 2`" in text
    assert len(model_routing_all()) == 93


def model_routing_all():
    import model_routing
    return model_routing.__all__


def test_the_two_restated_items_gain_their_parentheses():
    lines = _lines()
    [v1073] = [x for x in lines if x.startswith("  - v1.1073 (row COUNT1, SCOUT iter 1050 probe): ")]
    assert v1073.count("still raises `OverflowError` from the formula's `z*z/(2n)` (from v1.1158 it is refused as "
                       "`ValueError`, and the formula raised from `isqrt(2**1022 - 2**968 - 1) + 1`, about "
                       "`6.7 * 10**153`, at its `z * z / (4 * n * n)`, not from `2**1024`, 4.3 v1.1158; restated at "
                       "v1.1158, row WIL1). A confidence in (0, 1)") == 1
    [v1139] = [x for x in lines if x.startswith("  - No major version: the signature, the arguments refused and their "
                                                "words (4.3 v1.1073) and every answer are v1.1138's.")]
    assert v1139.endswith("does (review iter-1133 should-fix 2; from v1.1158 it raises `ValueError` naming "
                          "`max_items`, 4.3 v1.1158; restated at v1.1158, row WIL1); an answer where there was an "
                          "error breaks no caller.")


def test_the_changelog_holds_v1_1158_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1158_and_the_status_line_leads_with_it until v1.1159 (row OUTC2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1158_and_its_clause_comes_second_in_the_status_line until v1.1162 (row STCNT2),
    # whose clause made v1.1158's the line's last, and
    # test_the_changelog_holds_v1_1158_and_its_clause_ends_the_status_line until v1.1163 (row STCNT3),
    # whose clause pushed v1.1158's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-47] == LINE
    assert line[-48].startswith("- v1.1157 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1158 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row OUTC2); v1.1158, " not in status and CLAUSE not in status  # from v1.1163 (row STCNT3), whose clause pushed v1.1158's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row RW2a)" not in status and "; v1.1153, " not in status  # from v1.1204 (row CL1)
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
