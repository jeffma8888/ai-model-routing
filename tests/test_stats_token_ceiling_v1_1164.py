"""DESIGN 4.3 v1.1164 (row STTOK1, SCOUT iter 1160 probe, 4.3 v1.1163's Not in this version item): `Stats.add` refuses an
`input_tokens` or `output_tokens` total above `2**53` times the token trials it is over, naming the key, `Stats.load`
the file and the row and `calibrate_from_results` a results row above `2**53`, where such totals were taken and
`select` over them ended in `OverflowError` from `Model.cost`. Committed ahead of the code (v1.1164 red commit).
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

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
C = 2 ** 53  # v1.1156's ceiling (4.2), written apart from the code
BIG = 10 ** 400
TASK, MODEL = "faithfulness_judge", "anthropic/claude-haiku-5.5"
MARK = "(4.3 v1.1164; restated at v1.1164)"
REPR_RAISED = "a value of type int whose repr raised"
CLAUSE = ("v1.1164, spec, code and tests: `Stats.add` refuses `input_tokens` or `output_tokens` totals above `2**53` per "
          "token trial, naming the key, `Stats.load` the file and the row and `calibrate` the results row, where `select` "
          "over such a stats file ended in `OverflowError` from `Model.cost` (row STTOK1)")
LINE = ("- v1.1164 (2026-12-29): spec, code and tests (4.3, row STTOK1). `Stats.add` refuses `input_tokens` or "
        "`output_tokens` totals above `2**53` per token trial, the ceiling of a task's counts (4.2 v1.1156), naming the "
        "key, and `calibrate` a results row above it naming the row, so `select` over such a stats file prints one "
        "`error:` line naming the file and the row where it ended in `OverflowError` from `Model.cost`.")
ROW_WORDS = "token counts must be integers from 0 to 2**53: "


def _shown(value):
    try:
        return repr(value)
    except ValueError:
        return REPR_RAISED


def words(field, total, k, model=MODEL, task=TASK):
    """The block's Messages item for `.add`, written apart from the code."""
    return (f"{field} must be at most 2**53 per token trial on {model!r} on {task!r}, got {_shown(total)} over "
            f"token_trials={_shown(k)}")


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


def _tokens(field, total, k):
    other = "output_tokens" if field == "input_tokens" else "input_tokens"
    return {field: total, other: 0, "token_trials": k}


def test_the_ceiling_is_v1_1156s():
    assert stats_module._MAX_TOKENS == C


@pytest.mark.parametrize("k", [1, 3])
@pytest.mark.parametrize("field", ["input_tokens", "output_tokens"])
def test_add_at_the_ceiling_is_taken(field, k):
    stats = Stats()
    stats.add(TASK, MODEL, 1, 3, **_tokens(field, C * k, k))
    mean = stats.mean_tokens(TASK, MODEL)
    assert mean == ((C, 0) if field == "input_tokens" else (0, C))


@pytest.mark.parametrize("k", [1, 3])
@pytest.mark.parametrize("field", ["input_tokens", "output_tokens"])
def test_add_one_token_above_it_is_refused_and_adds_nothing(field, k):
    stats = Stats()
    _refused(lambda: stats.add(TASK, MODEL, 1, 3, **_tokens(field, C * k + 1, k)), words(field, C * k + 1, k))
    assert stats.get(TASK, MODEL) == (0, 0) and stats.tokens(TASK, MODEL) == (0, 0, 0) and stats.items() == []


@pytest.mark.parametrize("field", ["input_tokens", "output_tokens"])
def test_add_of_10_to_the_400_is_refused_with_its_digits(field):
    stats = Stats()
    _refused(lambda: stats.add(TASK, MODEL, 95, 100, **_tokens(field, BIG, 1)), words(field, BIG, 1))
    assert str(BIG) in words(field, BIG, 1) and words(field, BIG, 1).endswith(" over token_trials=1")


def test_token_trials_defaults_to_trials():
    _refused(lambda: Stats().add(TASK, MODEL, 2, 3, input_tokens=3 * C + 1, output_tokens=0),
             words("input_tokens", 3 * C + 1, 3))
    stats = Stats()
    stats.add(TASK, MODEL, 2, 3, input_tokens=3 * C, output_tokens=3 * C)
    assert stats.mean_tokens(TASK, MODEL) == (C, C)


def test_input_tokens_is_named_before_output_tokens():
    _refused(lambda: Stats().add(TASK, MODEL, 1, 1, input_tokens=C + 1, output_tokens=BIG),
             words("input_tokens", C + 1, 1))


def test_a_held_key_does_not_bring_a_calls_mean_under_the_ceiling():
    stats = Stats()
    stats.add(TASK, MODEL, 0, 10, input_tokens=0, output_tokens=0, token_trials=10)
    _refused(lambda: stats.add(TASK, MODEL, 1, 1, input_tokens=2 * C, output_tokens=0), words("input_tokens", 2 * C, 1))
    assert stats.tokens(TASK, MODEL) == (0, 0, 10) and stats.get(TASK, MODEL) == (0, 10)


@pytest.mark.skipif(not hasattr(sys, "get_int_max_str_digits"), reason="no digit limit before 3.10.7")
def test_a_total_past_the_digit_limit_is_shown_by_shown():
    huge = 10 ** 5000
    _refused(lambda: Stats().add(TASK, MODEL, 0, 1, input_tokens=huge, output_tokens=0),
             words("input_tokens", huge, 1))
    assert REPR_RAISED in words("input_tokens", huge, 1)


def test_merge_of_two_keys_at_the_ceiling_keeps_it():
    a, b = Stats(), Stats()
    a.add(TASK, MODEL, 1, 1, input_tokens=C, output_tokens=C)
    b.add(TASK, MODEL, 1, 2, input_tokens=2 * C, output_tokens=2 * C)
    merged = a.merge(b)
    assert merged.tokens(TASK, MODEL) == (3 * C, 3 * C, 3) and merged.mean_tokens(TASK, MODEL) == (C, C)


def _row(**more):
    row = {"task": TASK, "model": MODEL, "successes": 95, "trials": 100}
    row.update(more)
    return row


def test_load_names_the_file_the_key_and_the_row_ahead_of_a_later_bad_row(tmp_path):
    bad = _row(input_tokens=BIG, output_tokens=1, token_trials=1)
    later = {"task": "t", "model": "a/b", "successes": 1}
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({"stats": [_row(), bad, later]}), encoding="ascii")
    read = json.loads(path.read_text(encoding="ascii"))["stats"][1]
    _refused(lambda: Stats.load(path), f"{path}: {words('input_tokens', BIG, 1)}: {read!r}")


def test_load_refuses_the_row_ahead_of_the_workflow_runs_checks(tmp_path):
    # DESIGN 4.3 v1.1164's Order item (review iter-1162 should-fix 4)
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({"stats": [_row()], "workflow_runs": "x"}), encoding="ascii")
    _refused(lambda: Stats.load(path), f"{path}: 'workflow_runs' must be a list, got 'x'")
    path.write_text(json.dumps({"stats": [_row(input_tokens=BIG, output_tokens=1, token_trials=1)],
                                "workflow_runs": "x"}), encoding="ascii")
    read = json.loads(path.read_text(encoding="ascii"))["stats"][0]
    _refused(lambda: Stats.load(path), f"{path}: {words('input_tokens', BIG, 1)}: {read!r}")


def test_load_takes_a_row_at_the_ceiling(tmp_path):
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({"stats": [_row(input_tokens=4 * C, output_tokens=4 * C, token_trials=4)]}),
                    encoding="ascii")
    assert Stats.load(path).mean_tokens(TASK, MODEL) == (C, C)


def _result(**more):
    row = {"task": TASK, "model": MODEL, "correct": True, "input_tokens": 1000, "output_tokens": 100}
    row.update(more)
    return row


@pytest.mark.parametrize("value", [C + 1, BIG], ids=["2**53+1", "10**400"])
@pytest.mark.parametrize("field", ["input_tokens", "output_tokens"])
def test_calibrate_from_results_names_the_row(field, value):
    rows = [_result(), _result(**{field: value})]
    _refused(lambda: calibrate_from_results(rows), ROW_WORDS + repr(rows[1]))


def test_calibrate_from_results_takes_the_ceiling():
    stats = calibrate_from_results([_result(input_tokens=C, output_tokens=C)])
    assert stats.mean_tokens(TASK, MODEL) == (C, C)


def test_calibrate_from_results_keeps_its_words_below_0():
    row = _result(input_tokens=-1)
    _refused(lambda: calibrate_from_results([row]), f"token counts must be integers >= 0: {row!r}")


def test_order_add_keeps_the_words_of_every_earlier_check():
    _refused(lambda: Stats().add(TASK, MODEL, 1, 1, input_tokens=BIG, output_tokens=0, token_trials=2),
             "token_trials must be an integer from 1 to trials=1, got 2")
    _refused(lambda: Stats().add(TASK, MODEL, 1, 1, input_tokens=BIG, output_tokens=0, cached_input_tokens=BIG + 1),
             f"cached_input_tokens {BIG + 1} plus cache_write_tokens 0 is over input_tokens {BIG}, which counts every "
             "input token")
    m = stats_module._MAX_TRIALS
    _refused(lambda: Stats().add(TASK, MODEL, 1, m + 1, input_tokens=BIG * (m + 1), output_tokens=0),
             f"trials would be {m + 1} on {MODEL!r} on {TASK!r} at successes=1, too large for the bound's "
             "floating-point arithmetic")


def test_order_calibrate_from_results_keeps_the_words_of_every_earlier_check():
    cascade = _result(model="a/x>a/y", input_tokens=BIG, escalated=False)
    _refused(lambda: calibrate_from_results([cascade]), f"a cascade row carries no token counts: {cascade!r}")
    proc = _result(model="proc:p", input_tokens=BIG, cost_usd=0.5)
    _refused(lambda: calibrate_from_results([proc]), f"a procedure row carries no token counts: {proc!r}")
    cached = _result(input_tokens=BIG, cached_input_tokens=-1)
    _refused(lambda: calibrate_from_results([cached]), f"cached_input_tokens must be an integer >= 0: {cached!r}")


def test_order_calibrate_from_results_refuses_ahead_of_a_later_row():
    rows = [_result(input_tokens=BIG), {"task": TASK, "model": MODEL}]
    _refused(lambda: calibrate_from_results(rows), ROW_WORDS + repr(rows[0]))


@pytest.mark.parametrize("row", [_result(input_tokens=C + 1, cached_input_tokens=C + 5),
                                 _result(input_tokens=BIG, cached_input_tokens=BIG + 1),
                                 _result(item="i", rerun=0, input_tokens=C + 1, cache_write_tokens=C + 2)],
                         ids=["2**53+1", "10**400", "rerun-0"])
def test_order_a_row_add_refused_now_gets_the_ceilings_words(row):
    # DESIGN 4.3 v1.1164's Order item (review iter-1162 must-fix 1): .add's checks come after the ceiling
    _refused(lambda: calibrate_from_results([row]), ROW_WORDS + repr(row))


def test_order_a_row_within_the_ceiling_keeps_adds_words():
    row = _result(cached_input_tokens=1005)
    _refused(lambda: calibrate_from_results([row]), "cached_input_tokens 1005 plus cache_write_tokens 0 is over "
             "input_tokens 1000, which counts every input token")


@pytest.mark.parametrize("field", ["input_tokens", "output_tokens"])
def test_the_rerun_branch_names_the_row(field):
    # DESIGN 4.3 v1.1164's Order item: the check is made in both branches (review iter-1162 should-fix 2)
    first = _result(item="i", rerun=0, **{field: BIG})
    _refused(lambda: calibrate_from_results([first]), ROW_WORDS + repr(first))
    rows = [_result(item="i", rerun=0), _result(item="i", rerun=1, **{field: C + 1})]
    _refused(lambda: calibrate_from_results(rows), ROW_WORDS + repr(rows[1]))


def test_the_rerun_branch_takes_the_ceiling():
    rows = [_result(item="i", rerun=0, input_tokens=C, output_tokens=C), _result(item="i", rerun=1, input_tokens=C)]
    assert calibrate_from_results(rows).mean_tokens(TASK, MODEL) == (C, C)


def _stats_file(path, **more):
    path.write_text(json.dumps({"stats": [_row(**more)]}), encoding="ascii")
    return json.loads(path.read_text(encoding="ascii"))["stats"][0]


def test_select_names_the_file_and_the_row(tmp_path):
    path = tmp_path / "stats.json"
    row = _stats_file(path, input_tokens=BIG, output_tokens=1, token_trials=1)
    code, out, err = _run(["select", TASK, "--stats", str(path)])
    assert (code, out) == (2, "") and err == f"error: {path}: {words('input_tokens', BIG, 1)}: {row!r}\n"


def test_select_at_the_ceiling_picks(tmp_path):
    path = tmp_path / "stats.json"
    _stats_file(path, input_tokens=C, output_tokens=1, token_trials=1)
    code, out, err = _run(["select", TASK, "--stats", str(path)])
    assert code == 0 and err == "" and out


@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
def test_a_cache_mean_past_the_ceiling_is_fit_inside_the_input_mean(tmp_path, flavor):
    # DESIGN 4.3 v1.1164's Cache totals item (review iter-1162 should-fix 3)
    stats = Stats()
    stats.add(TASK, MODEL, 95, 100, input_tokens=100 * C, output_tokens=5, token_trials=100,
              cached_input_tokens=100 * C, cached_trials=1)
    assert stats.mean_tokens(TASK, MODEL) == (C, 1) and stats.mean_cache_tokens(TASK, MODEL)[0] == 100 * C
    path = tmp_path / "stats.json"
    stats.save(path)
    code, out, err = _run(["select", TASK, "--stats", str(path), "--flavor", flavor])
    assert code == 0 and err == "" and out


@pytest.mark.parametrize("held", [True, False], ids=["stats-file-kept", "no-stats-file"])
def test_calibrate_refuses_the_row_and_writes_nothing(tmp_path, held):
    path = tmp_path / "stats.json"
    if held:
        _stats_file(path)
    before = path.read_bytes() if held else None
    rows = [_result(), _result(input_tokens=BIG)]
    results = tmp_path / "results.jsonl"
    results.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="ascii")
    files = sorted(p.name for p in tmp_path.iterdir())
    code, out, err = _run(["calibrate", "--results", str(results), "--stats", str(path)])
    assert (code, out) == (2, "") and err == "error: " + ROW_WORDS + repr(rows[1]) + "\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == files
    assert (path.read_bytes() if held else path.exists()) == (before if held else False)


def test_the_code_checks_the_ceiling():
    add = inspect.getsource(Stats.add)
    assert "_MAX_TOKENS" in add and "DESIGN 4.3 v1.1164" in add and "operator.index" in add
    mark = "DESIGN 4.3 v1.1164: this call's own totals"  # the check's comment, not the docstring's (iter 1162)
    assert add.index("DESIGN 4.3 v1.1161: wilson_lower_bound's test") < add.index(mark)
    assert add.index(mark) < add.index("self._counts[key] = (s, t)")
    cal = inspect.getsource(calibrate_from_results)
    assert "_MAX_TOKENS" in cal and "DESIGN 4.3 v1.1164" in cal
    assert "DESIGN 4.3 v1.1164" in Stats.add.__doc__ and "DESIGN 4.3 v1.1164" in Stats.load.__doc__
    assert "DESIGN 4.3 v1.1164" in calibrate_from_results.__doc__


def test_the_briefed_copy_adds_the_brief_past_the_ceiling():
    # DESIGN 4.3 v1.1164's Unchanged item: decide_delegation's copy records no call, so it holds the mean plus the brief
    from model_routing.delegation import _briefed_stats
    stats = Stats()
    stats.add(TASK, MODEL, 1, 2, input_tokens=2 * C, output_tokens=7, token_trials=2)
    copy = _briefed_stats(stats, TASK, 100)
    assert copy.tokens(TASK, MODEL) == (2 * C + 200, 7, 2) and copy.mean_tokens(TASK, MODEL) == (C + 100, 4)
    assert copy.get(TASK, MODEL) == (1, 2) and stats.tokens(TASK, MODEL) == (2 * C, 7, 2)


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "_MAX_TOKENS" not in model_routing.__all__


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1164 a stats key's token totals within `2**53` per "
                                                         "token trial (row STTOK1, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1163s_and_v1_1165s_follows_it():
    # named test_the_block_ends_4_3_after_v1_1163s until v1.1165 (row STTOK2), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_stats_save_digits_v1_1163.py): ")
    assert lines[end].startswith("- v1.1165 a pair key's side totals within `2**53` per side trial "
                                 "(row STTOK2, ")  # from v1.1165 (row STTOK2)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Cache totals", "  - Order", "  - Messages", "  - Commands", "  - No major version",
        "  - Not in this version", "  - Unchanged", "  - Restated in place", "  - Code",
        "  - Tests (tests/test_stats_token_ceiling_v1_1164.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_the_rule_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("`Stats().add('faithfulness_judge', 'anthropic/claude-haiku-5.5', 95, 100, input_tokens=10**400, "
                 "output_tokens=1, token_trials=1)`", "`input_tokens=2**53 + 1` over one token trial",
                 "`2 * 2**53 + 1` over two", "`OverflowError: int too large to convert to float` in both flavors",
                 "a 737-byte stats file", "a Python traceback, exit 1", "`_MAX_TOKENS` of model_routing/tasks.py",
                 "The two forms are one test (the row asks which and why)", "`-(-total // k)`",
                 "not on the key's sums", "needs no check, each side's keys being within the ceiling already",
                 "`2**53` itself is kept", "(`_cache_counts`, 5.2 v1.588)",
                 "`ValueError: <field> must be at most 2**53 per token trial on '<model>' on '<task>', got <total> over "
                 "token_trials=<k>`", "`<path>: <message>: <row>`",
                 "`ValueError: token counts must be integers from 0 to 2**53: <row>`",
                 "keeps `token counts must be integers >= 0: <row>`",
                 "`error: FILE: input_tokens must be at most 2**53 per token trial on `",
                 "`error: token counts must be integers from 0 to 2**53: `", "exit 2 and nothing on stdout",
                 "more than 8.5 billion times the largest bundled `context_window`", "(row STTOK2)", "(row COMPTOK1)",
                 "`model_routing.__all__` keeps its 93 names", "`from v1.1164 (row STTOK1)`", "`operator.index`",
                 "tests/test_stats_token_ceiling_v1_1164.py", "SCOUT iter 1160 probe", MARK,
                 "`decide_delegation`'s briefed copy of the stats (13.3), which records no call", "`_briefed_stats`"):
        assert text.count(item) >= 1, item
    for x in lines[at:end]:
        assert x.isascii()


def test_the_restated_item_gains_its_clause():
    lines = _lines()
    [one] = [x for x in lines if x.startswith("  - Not in this version: `Stats.add` and `add_workflow_runs` still take "
                                              "such counts, so a `Stats` built in memory ")]
    assert one.count("a key's token totals have no ceiling of their own (row STTOK1, which gives them one), changed "
                     "from v1.1164: `Stats.add` refuses `input_tokens` or `output_tokens` totals above `2**53` per token "
                     "trial, naming the key " + MARK + "; and a command that prints such a count") == 1
    assert "\n".join(lines).count(MARK) == 2  # the item and this block's Restated in place item


def test_the_changelog_holds_v1_1164_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1164_and_the_status_line_leads_with_it until v1.1165 (row STTOK2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1164_and_its_clause_comes_second_in_the_status_line until v1.1168 (row BRFST1),
    # whose clause made v1.1164's the line's last, and
    # test_the_changelog_holds_v1_1164_and_its_clause_ends_the_status_line until v1.1169 (row PRTDIG1),
    # whose clause pushed v1.1164's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-41] == LINE
    assert line[-42].startswith("- v1.1163 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1164 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row STTOK2); v1.1164, " not in status and CLAUSE not in status  # from v1.1169 (row PRTDIG1), whose clause pushed v1.1164's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row OUTC2)" not in status and "; v1.1159, " not in status  # from v1.1204 (row CL1)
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
