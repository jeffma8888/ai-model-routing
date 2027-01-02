"""DESIGN 4.3 v1.1165 (row STTOK2, SCOUT iter 1160 probe, 4.3 v1.1164's Not in this version item): `Stats.add` refuses
a pair key's `root_input_tokens`, `root_output_tokens`, `leaf_input_tokens` or `leaf_output_tokens` total above `2**53`
times the side trials it is over, naming the key, `Stats.load` the file and the row and `calibrate_from_results` a
results row whose side total is above `2**53`, where such totals were taken and `Router.select_pair` over them ended in
`OverflowError` from `Model.cost`. Committed ahead of the code (v1.1165 red commit).
"""

import contextlib
import inspect
import io
import json
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats, main
from model_routing import stats as stats_module
from model_routing.stats import calibrate_from_results

ROOT_DIR = Path(__file__).resolve().parents[1]
DESIGN = ROOT_DIR / "DESIGN.md"
CHANGELOG = ROOT_DIR / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
C = 2 ** 53  # v1.1164's ceiling, written apart from the code
BIG = 10 ** 400
TASK = "faithfulness_judge"
ROOT, LEAF = "anthropic/claude-opus-5.5", "anthropic/claude-haiku-5.5"
KEY = f"{ROOT}+{LEAF}"
FIELDS = ["root_input_tokens", "root_output_tokens", "leaf_input_tokens", "leaf_output_tokens"]
MARK = "(4.3 v1.1165; restated at v1.1165)"
REPR_RAISED = "a value of type int whose repr raised"
CLAUSE = ("v1.1165, spec, code and tests: `Stats.add` refuses a pair key's side totals above `2**53` per side trial, "
          "naming the key, `Stats.load` the file and the row and `calibrate` the results row, where `select-pair` over "
          "such a stats file ended in `OverflowError` from `Model.cost` (row STTOK2)")
LINE = ("- v1.1165 (2026-12-29): spec, code and tests (4.3, row STTOK2). `Stats.add` refuses a pair key's side total above "
        "`2**53` per side trial, v1.1164's ceiling over `side_trials`, naming the key, and `calibrate` a results row above "
        "it naming the row, so `select-pair` over such a stats file prints one `error:` line naming the file and the row "
        "where it ended in `OverflowError` from `Model.cost`.")
ROW_WORDS = "side token counts must be integers from 0 to 2**53: "
TOKEN_ROW_WORDS = "token counts must be integers from 0 to 2**53: "  # v1.1164's


def _shown(value):
    try:
        return repr(value)
    except ValueError:
        return REPR_RAISED


def words(field, total, k, model=KEY, task=TASK):
    """The block's Messages item for `.add`, written apart from the code."""
    return (f"{field} must be at most 2**53 per side trial on {model!r} on {task!r}, got {_shown(total)} over "
            f"side_trials={_shown(k)}")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _refused(call, text):
    with pytest.raises(ValueError) as info:
        call()
    assert str(info.value) == text


def _run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def _sides(field=None, total=0, k=None):
    sides = dict.fromkeys(FIELDS, 0)
    if field is not None:
        sides[field] = total
    if k is not None:
        sides["side_trials"] = k
    return sides


def test_the_ceiling_is_v1_1164s():
    assert stats_module._MAX_TOKENS == C


@pytest.mark.parametrize("k", [1, 3])
@pytest.mark.parametrize("field", FIELDS)
def test_add_at_the_ceiling_is_taken(field, k):
    stats = Stats()
    stats.add(TASK, KEY, 1, 3, **_sides(field, C * k, k))
    (ri, ro), (li, lo) = stats.mean_side_tokens(TASK, KEY)
    assert dict(zip(FIELDS, (ri, ro, li, lo))) == _sides(field, C)


@pytest.mark.parametrize("k", [1, 3])
@pytest.mark.parametrize("field", FIELDS)
def test_add_one_token_above_it_is_refused_and_adds_nothing(field, k):
    stats = Stats()
    _refused(lambda: stats.add(TASK, KEY, 1, 3, **_sides(field, C * k + 1, k)), words(field, C * k + 1, k))
    assert stats.get(TASK, KEY) == (0, 0) and stats.side_tokens(TASK, KEY) == (0, 0, 0, 0, 0) and stats.items() == []


@pytest.mark.parametrize("field", FIELDS)
def test_add_of_10_to_the_400_is_refused_with_its_digits(field):
    stats = Stats()
    _refused(lambda: stats.add(TASK, KEY, 39, 40, **_sides(field, BIG, 1)), words(field, BIG, 1))
    assert str(BIG) in words(field, BIG, 1) and words(field, BIG, 1).endswith(" over side_trials=1")


def test_the_probes_add_is_refused():
    _refused(lambda: Stats().add("t", "r/strong+l/cheap", 39, 40, root_input_tokens=BIG, root_output_tokens=100,
                                 leaf_input_tokens=1000, leaf_output_tokens=100, side_trials=1),
             words("root_input_tokens", BIG, 1, model="r/strong+l/cheap", task="t"))


def test_side_trials_defaults_to_trials():
    _refused(lambda: Stats().add(TASK, KEY, 2, 3, **_sides("leaf_output_tokens", 3 * C + 1)),
             words("leaf_output_tokens", 3 * C + 1, 3))
    stats = Stats()
    stats.add(TASK, KEY, 2, 3, **dict.fromkeys(FIELDS, 3 * C))
    assert stats.mean_side_tokens(TASK, KEY) == ((C, C), (C, C))


def test_the_four_are_named_in_side_totals_order():
    assert stats_module._SIDE_TOTALS == tuple(FIELDS)
    for i, field in enumerate(FIELDS):
        over = {name: (C + 1 if j >= i else 0) for j, name in enumerate(FIELDS)}
        _refused(lambda: Stats().add(TASK, KEY, 1, 1, **over), words(field, C + 1, 1))


def test_the_token_totals_are_named_ahead_of_the_side_totals():
    _refused(lambda: Stats().add(TASK, KEY, 1, 1, input_tokens=C + 1, output_tokens=0, **_sides("root_input_tokens", BIG)),
             f"input_tokens must be at most 2**53 per token trial on {KEY!r} on {TASK!r}, got {C + 1} over "
             "token_trials=1")


def test_order_add_keeps_the_words_of_every_earlier_check():
    _refused(lambda: Stats().add(TASK, KEY, 1, 1, **_sides("root_input_tokens", BIG, 2)),
             "side_trials must be an integer from 1 to trials=1, got 2")
    _refused(lambda: Stats().add(TASK, "a/x>a/y@sig", 1, 1, escalated=0, **_sides("root_input_tokens", BIG)),
             "a cascade or procedure key holds no side tokens, got 'a/x>a/y@sig'")
    m = stats_module._MAX_TRIALS
    _refused(lambda: Stats().add(TASK, KEY, 1, m + 1, **_sides("root_input_tokens", BIG * (m + 1))),
             f"trials would be {m + 1} on {KEY!r} on {TASK!r} at successes=1, too large for the bound's "
             "floating-point arithmetic")


def test_a_held_key_does_not_bring_a_calls_mean_under_the_ceiling():
    stats = Stats()
    stats.add(TASK, KEY, 0, 10, **_sides(k=10))
    _refused(lambda: stats.add(TASK, KEY, 1, 1, **_sides("root_input_tokens", 2 * C)), words("root_input_tokens", 2 * C, 1))
    assert stats.side_tokens(TASK, KEY) == (0, 0, 0, 0, 10) and stats.get(TASK, KEY) == (0, 10)


@pytest.mark.skipif(not hasattr(sys, "get_int_max_str_digits"), reason="no digit limit before 3.10.7")
def test_a_total_past_the_digit_limit_is_shown_by_shown():
    huge = 10 ** 5000
    _refused(lambda: Stats().add(TASK, KEY, 0, 1, **_sides("leaf_input_tokens", huge)), words("leaf_input_tokens", huge, 1))
    assert REPR_RAISED in words("leaf_input_tokens", huge, 1)


def test_merge_of_two_keys_at_the_ceiling_keeps_it():
    a, b = Stats(), Stats()
    a.add(TASK, KEY, 1, 1, **dict.fromkeys(FIELDS, C))
    b.add(TASK, KEY, 1, 2, **dict.fromkeys(FIELDS, 2 * C))
    merged = a.merge(b)
    assert merged.side_tokens(TASK, KEY) == (3 * C, 3 * C, 3 * C, 3 * C, 3)
    assert merged.mean_side_tokens(TASK, KEY) == ((C, C), (C, C))


def _row(**more):
    row = {"task": TASK, "model": KEY, "successes": 95, "trials": 100}
    row.update(more)
    return row


def test_load_names_the_file_the_key_and_the_row_ahead_of_a_later_bad_row(tmp_path):
    bad = _row(**_sides("root_input_tokens", BIG, 1))
    later = {"task": "t", "model": "a/b", "successes": 1}
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({"stats": [_row(), bad, later]}), encoding="ascii")
    read = json.loads(path.read_text(encoding="ascii"))["stats"][1]
    _refused(lambda: Stats.load(path), f"{path}: {words('root_input_tokens', BIG, 1)}: {read!r}")


def test_load_takes_a_row_at_the_ceiling(tmp_path):
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({"stats": [_row(**dict.fromkeys(FIELDS, 4 * C), side_trials=4)]}), encoding="ascii")
    assert Stats.load(path).mean_side_tokens(TASK, KEY) == ((C, C), (C, C))


def _result(**more):
    row = {"task": TASK, "model": KEY, "correct": True, **dict.fromkeys(FIELDS, 1000)}
    row.update(more)
    return row


@pytest.mark.parametrize("value", [C + 1, BIG], ids=["2**53+1", "10**400"])
@pytest.mark.parametrize("field", FIELDS)
def test_calibrate_from_results_names_the_row(field, value):
    rows = [_result(), _result(**{field: value})]
    _refused(lambda: calibrate_from_results(rows), ROW_WORDS + repr(rows[1]))


def test_calibrate_from_results_takes_the_ceiling():
    stats = calibrate_from_results([_result(**dict.fromkeys(FIELDS, C))])
    assert stats.mean_side_tokens(TASK, KEY) == ((C, C), (C, C))


def test_calibrate_from_results_keeps_its_words_below_0():
    row = _result(leaf_output_tokens=-1)
    _refused(lambda: calibrate_from_results([row]), f"side token counts must be integers >= 0: {row!r}")


def test_order_a_row_above_both_ceilings_keeps_v1_1164s_words():
    row = _result(input_tokens=BIG, output_tokens=1, root_input_tokens=BIG)
    _refused(lambda: calibrate_from_results([row]), TOKEN_ROW_WORDS + repr(row))


def test_order_calibrate_from_results_keeps_the_words_of_every_earlier_check():
    some = {key: value for key, value in _result(root_input_tokens=BIG).items() if key != "leaf_output_tokens"}
    _refused(lambda: calibrate_from_results([some]), "result row needs " + ", ".join(FIELDS) + f" together or none: {some!r}")
    cascade = _result(model="a/x>a/y", root_input_tokens=BIG, escalated=False)
    _refused(lambda: calibrate_from_results([cascade]), f"a cascade or procedure row carries no side tokens: {cascade!r}")


def test_order_calibrate_from_results_refuses_ahead_of_a_later_row():
    rows = [_result(root_output_tokens=BIG), {"task": TASK, "model": KEY}]
    _refused(lambda: calibrate_from_results(rows), ROW_WORDS + repr(rows[0]))


def test_order_a_row_add_refused_by_its_task_gets_v1_1203s_words_before_the_ceiling():
    # named test_order_a_row_add_refused_now_gets_the_ceilings_words until v1.1203 (row CAL2), which checks the
    # row's task and model right after they are read, before the ceiling (4.3 v1.1203); .add's other checks still
    # come after the ceiling (DESIGN 4.3 v1.1165's Order item)
    row = _result(task=" " + TASK, root_input_tokens=C + 1)
    _refused(lambda: calibrate_from_results([row]), "'task' must have no white space at either end, got "
             + repr(" " + TASK) + ": " + repr(row))
    within = _result(task=" " + TASK)
    with pytest.raises(ValueError) as info:
        calibrate_from_results([within])
    assert not str(info.value).startswith(ROW_WORDS) and "white space" in str(info.value)


@pytest.mark.parametrize("field", FIELDS)
def test_the_rerun_branch_names_the_row(field):
    first = _result(item="i", rerun=0, **{field: BIG})
    _refused(lambda: calibrate_from_results([first]), ROW_WORDS + repr(first))
    rows = [_result(item="i", rerun=0), _result(item="i", rerun=1, **{field: C + 1})]
    _refused(lambda: calibrate_from_results(rows), ROW_WORDS + repr(rows[1]))


def test_the_rerun_branch_takes_the_ceiling():
    rows = [_result(item="i", rerun=0, **dict.fromkeys(FIELDS, C)), _result(item="i", rerun=1, root_input_tokens=C)]
    assert calibrate_from_results(rows).mean_side_tokens(TASK, KEY) == ((C, C), (C, C))


def _stats_file(path, **more):
    rows = [_row(**more), {"task": TASK, "model": ROOT, "successes": 100, "trials": 100},
            {"task": TASK, "model": LEAF, "successes": 100, "trials": 100}]
    path.write_text(json.dumps({"stats": rows}), encoding="ascii")
    return json.loads(path.read_text(encoding="ascii"))["stats"][0]


@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
def test_select_pair_names_the_file_and_the_row(tmp_path, flavor):
    path = tmp_path / "stats.json"
    row = _stats_file(path, **_sides("root_input_tokens", BIG, 1))
    code, out, err = _run(["select-pair", TASK, "--root", ROOT, "--leaf", LEAF, "--stats", str(path), "--flavor", flavor])
    assert (code, out) == (2, "") and err == f"error: {path}: {words('root_input_tokens', BIG, 1)}: {row!r}\n"


@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
def test_select_pair_at_the_ceiling_picks(tmp_path, flavor):
    path = tmp_path / "stats.json"
    _stats_file(path, **dict.fromkeys(FIELDS, C), side_trials=1)
    code, out, err = _run(["select-pair", TASK, "--root", ROOT, "--leaf", LEAF, "--stats", str(path), "--flavor", flavor])
    assert code == 0 and err == "" and KEY in out


@pytest.mark.parametrize("held", [True, False], ids=["stats-file-kept", "no-stats-file"])
def test_calibrate_refuses_the_row_and_writes_nothing(tmp_path, held):
    path = tmp_path / "stats.json"
    if held:
        _stats_file(path)
    before = path.read_bytes() if held else None
    rows = [_result(), _result(root_input_tokens=BIG)]
    results = tmp_path / "results.jsonl"
    results.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="ascii")
    files = sorted(p.name for p in tmp_path.iterdir())
    code, out, err = _run(["calibrate", "--results", str(results), "--stats", str(path)])
    assert (code, out) == (2, "") and err == "error: " + ROW_WORDS + repr(rows[1]) + "\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == files
    assert (path.read_bytes() if held else path.exists()) == (before if held else False)


def test_the_code_checks_the_ceiling():
    add = inspect.getsource(Stats.add)
    mark = "DESIGN 4.3 v1.1165: this call's own side totals"  # the check's comment, not the docstring's
    assert "_MAX_TOKENS" in add and mark in add
    assert add.index("DESIGN 4.3 v1.1164: this call's own totals") < add.index(mark)
    assert add.index(mark) < add.index("self._counts[key] = (s, t)")
    cal = inspect.getsource(calibrate_from_results)
    assert "DESIGN 4.3 v1.1165" in cal
    assert "DESIGN 4.3 v1.1165" in Stats.add.__doc__ and "DESIGN 4.3 v1.1165" in Stats.load.__doc__
    assert "DESIGN 4.3 v1.1165" in calibrate_from_results.__doc__


def test_the_briefed_copy_adds_the_brief_past_the_ceiling():
    # DESIGN 4.3 v1.1165's Unchanged item: decide_delegation's copy records no call, so it holds the mean plus the brief
    from model_routing.delegation import _briefed_stats
    stats = Stats()
    stats.add(TASK, KEY, 1, 2, root_input_tokens=2 * C, root_output_tokens=7, leaf_input_tokens=2 * C,
              leaf_output_tokens=9, side_trials=2)
    copy = _briefed_stats(stats, TASK, 100)
    assert copy.side_tokens(TASK, KEY) == (2 * C + 200, 7, 2 * C, 9, 2)
    assert copy.mean_side_tokens(TASK, KEY) == ((C + 100, 4), (C, 5))
    assert copy.get(TASK, KEY) == (1, 2) and stats.side_tokens(TASK, KEY) == (2 * C, 7, 2 * C, 9, 2)


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "_MAX_TOKENS" not in model_routing.__all__


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1165 a pair key's side totals within `2**53` per "
                                                         "side trial (row STTOK2, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1164s_and_v1_1166s_follows_it():
    # named test_the_block_ends_4_3_after_v1_1164s until v1.1166 (row CALTOK1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_stats_token_ceiling_v1_1164.py): ")
    assert lines[end].startswith("- v1.1166 a monitor log's record and an outcome row within `2**53` "
                                 "(row CALTOK1, ")  # from v1.1166 (row CALTOK1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - Commands", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_stats_side_ceiling_v1_1165.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x and x.isascii()


def test_the_block_states_the_probe_the_rule_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("`Stats().add('t', 'r/strong+l/cheap', 39, 40, root_input_tokens=10**400, root_output_tokens=100, "
                 "leaf_input_tokens=1000, leaf_output_tokens=100, side_trials=1)`",
                 "`root_input_tokens=2**53 + 1` over one side trial and `2 * 2**53 + 1` over two",
                 "`OverflowError: int too large to convert to float` in both flavors", "a 1,013-byte stats file",
                 "an 836-byte stats file", "a Python traceback, exit 1", "(`_check_sides`)",
                 "v1.1164's rule over `side_trials` in place of the token trials", "not on the key's sums",
                 "needs no check, each side's keys being within the ceiling already", "`2**53` itself is kept",
                 "`ValueError: <field> must be at most 2**53 per side trial on '<model>' on '<task>', got <total> over "
                 "side_trials=<k>`", "`<path>: <message>: <row>`",
                 "`ValueError: side token counts must be integers from 0 to 2**53: <row>`",
                 "keeps `side token counts must be integers >= 0: <row>`",
                 "`error: FILE: root_input_tokens must be at most 2**53 per side trial on `",
                 "`error: side token counts must be integers from 0 to 2**53: `", "exit 2 and nothing on stdout",
                 "in `_SIDE_TOTALS` order", "a row above both ceilings keeps v1.1164's words", "(row CALTOK1)",
                 "(row DELOVF1)", "`model_routing.__all__` keeps its 93 names", "`from v1.1165 (row STTOK2)`",
                 "`select --window` and `drift` over a monitor log's records, through `audited_results`, which copies a "
                 "pair record's four side totals into its results row (8.3 v1.678), and `item_outcomes`",
                 "v1.1163's tests that save a side total past the digit limit hold it over enough side trials",
                 "`operator.index`", "tests/test_stats_side_ceiling_v1_1165.py", "SCOUT iter 1160 probe", MARK,
                 "`decide_delegation`'s briefed copy of the stats (13.3 v1.684), which records no call",
                 "`_briefed_stats`"):
        assert text.count(item) >= 1, item


def test_the_restated_item_gains_its_clause():
    lines = _lines()
    [one] = [x for x in lines if x.startswith("  - Not in this version: a pair key's side totals (`root_input_tokens` "
                                              "and the rest over `side_trials`, 4.3 v1.671) take no ceiling, ")]
    assert one.count("at a side total of `10**400` (row STTOK2), changed from v1.1165: `Stats.add` refuses a side total "
                     "above `2**53` per side trial, naming the key " + MARK + "; the executor still records") == 1
    assert "\n".join(lines).count(MARK) == 2  # the item and this block's Restated in place item


def test_the_changelog_holds_v1_1165_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1165_and_the_status_line_leads_with_it until v1.1166 (row CALTOK1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1165_and_its_clause_comes_second_in_the_status_line until v1.1169 (row PRTDIG1),
    # whose clause made v1.1165's the line's last, and
    # test_the_changelog_holds_v1_1165_and_its_clause_ends_the_status_line until v1.1170 (row WFOVF1),
    # whose clause pushed v1.1165's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-40] == LINE
    assert line[-41].startswith("- v1.1164 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1165 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row CALTOK1); v1.1165, " not in status and CLAUSE not in status  # from v1.1170 (row WFOVF1), whose clause pushed v1.1165's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row EVTOK1)" not in status and "; v1.1160, " not in status  # from v1.1204 (row CL1)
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
