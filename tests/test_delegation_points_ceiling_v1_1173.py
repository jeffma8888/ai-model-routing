"""DESIGN 4.2 v1.1173 (row DELOVF3, review iter-1165 should-fix 1): `evaluate_delegation`'s point check refuses a
point whose `context_tokens`, `brief_tokens`, `result_tokens`, `carry_turns` or `work_calls` is above `2**53`, before
any cell, naming the point, where such a point passed it and the first cell that decided on it refused it in 13.1
v1.1167's words, naming neither the point nor its index. Committed ahead of the code (v1.1173 red commit).
"""

import inspect
from pathlib import Path

import pytest

import model_routing
from decision_hash import decision_sha256
from model_routing import delegation_eval

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
C = 2 ** 53  # the ceiling, written apart from the code
BIG = 10 ** 400
HUGE = 10 ** 5000  # its repr raises at the interpreter's default limit
COUNTS = ["context_tokens", "brief_tokens", "result_tokens", "carry_turns"]
CLAUSE = ("v1.1173, spec, code and tests: `evaluate_delegation` refuses a point whose `context_tokens`, "
          "`brief_tokens`, `result_tokens`, `carry_turns` or `work_calls` is above `2**53` before any cell, naming "
          "the point, where the first cell that decided on it refused it naming neither the point nor its index "
          "(row DELOVF3)")
LINE = ("- v1.1173 (2026-12-30): spec, code and tests (4.2, row DELOVF3). `evaluate_delegation` refuses a point whose "
        "`context_tokens`, `brief_tokens`, `result_tokens`, `carry_turns` or `work_calls` is above `2**53` before any "
        "cell, naming the point, where the first cell that decided on it refused it naming neither the point nor its "
        "index; no command reads a point, so every command's output is unchanged.")
# decision_sha256(run()) of tests/test_delegation_eval.py's grid at d9b82a7b (v1.1172), 36 cells (DESIGN 4.3 v1.593)
GRID_SHA256 = "f3e40163ca964e77b8751c386d89481c2ef4dc07f99b83b1367d25f3c4bbdd15"


def words(key, p):
    """The block's Messages item, written apart from the code."""
    least = 1 if key == "work_calls" else 0
    return f"{key!r} must be an integer from {least} to 2**53: {p!r}"


def base(**kw):
    p = {"context_tokens": 0, "brief_tokens": 500, "result_tokens": 300, "carry_turns": 0,
         "inline_separate_call": True}
    p.update(kw)
    return p


def _refused(call, text):
    with pytest.raises(ValueError) as info:
        call()
    assert str(info.value) == text
    return info.value


def _run(points, **kw):
    from test_delegation_eval import run  # its hand-checked matrix and registry
    return run(points=points, **kw)


# --- the ceiling --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("key", COUNTS + ["work_calls"])
@pytest.mark.parametrize("value", [C + 1, BIG])
def test_points_refuses_a_count_above_the_ceiling_naming_the_point(key, value):
    p = base(**{key: value})
    _refused(lambda: delegation_eval._points([base(inline_separate_call=False), p]), words(key, p))


@pytest.mark.parametrize("key", COUNTS + ["work_calls"])
@pytest.mark.parametrize("value", [C + 1, BIG])  # BIG from review iter-1172 should-fix 1
def test_evaluate_delegation_refuses_it_naming_the_point(key, value):
    p = base(**{key: value})
    _refused(lambda: _run([base(inline_separate_call=False), p]), words(key, p))
    assert words("context_tokens", base(context_tokens=C + 1)) == (
        "'context_tokens' must be an integer from 0 to 2**53: {'context_tokens': 9007199254740993, "
        "'brief_tokens': 500, 'result_tokens': 300, 'carry_turns': 0, 'inline_separate_call': True}")


@pytest.mark.parametrize("key", COUNTS + ["work_calls"])
@pytest.mark.parametrize("value", [C + 1, BIG])  # BIG from review iter-1172 should-fix 1
def test_it_is_refused_before_any_split_calibration_or_cell(key, value, monkeypatch):
    def never(*a, **k):
        raise AssertionError("reached the work")
    monkeypatch.setattr(delegation_eval, "split_items", never)
    monkeypatch.setattr(delegation_eval, "_calibrate", never)
    monkeypatch.setattr(delegation_eval, "_cell", never)
    p = base(**{key: value})
    _refused(lambda: _run([p]), words(key, p))


@pytest.mark.parametrize("key", COUNTS + ["work_calls"])
def test_the_ceiling_itself_is_taken(key):
    p = base(**{key: C})
    assert delegation_eval._points([p]) == [p]


def test_a_point_at_the_ceiling_reaches_the_cells_as_at_v1_1172():
    out = _run([base(context_tokens=C)])
    assert len(out["cells"]) == 12
    _refused(lambda: _run([base(work_calls=C)]),
             "no model fits the delegated work: task 'work', parent 'fiction/big', point 0")


def test_work_calls_at_the_ceiling_evaluates_on_rows_of_0_tokens():
    # review iter-1172 should-fix 2: the refusal above is that matrix's, not the ceiling's
    from test_delegation_eval import matrix
    assert len(_run([base(work_calls=C)], rows=matrix(tokens=lambda *a: (0, 0)))["cells"]) == 12


class Hidden(dict):
    """A point whose `in` hides its five keys, which v1.1172's copy read by `p[k]` (review iter-1172 must-fix 1)."""

    def __contains__(self, key):
        return key not in delegation_eval.POINT_KEYS and dict.__contains__(self, key)


def test_a_dict_subclass_whose_in_hides_the_keys_is_copied_as_at_v1_1172():
    for p in (base(), base(work_calls=3, cached_read_ratio=0.5)):
        assert delegation_eval._points([Hidden(p)]) == [p]
        assert list(delegation_eval._points([Hidden(p)])[0]) == list(p)
    assert _run([Hidden(base())]) == _run([base()])


# --- the order and the other words --------------------------------------------------------------------------------

def test_two_counts_above_it_name_the_first():
    p = base(brief_tokens=C + 1, carry_turns=C + 1, work_calls=C + 1)
    _refused(lambda: delegation_eval._points([p]), words("brief_tokens", p))


def test_a_count_is_checked_before_inline_separate_call_and_work_calls_after_it():
    p = base(carry_turns=C + 1, inline_separate_call="yes")
    _refused(lambda: delegation_eval._points([p]), words("carry_turns", p))
    p = base(inline_separate_call="yes", work_calls=C + 1)
    _refused(lambda: delegation_eval._points([p]), f"'inline_separate_call' must be true or false: {p!r}")


def test_work_calls_is_checked_before_cached_read_ratio_and_the_repeat():
    p = base(work_calls=C + 1, cached_read_ratio=2)
    _refused(lambda: delegation_eval._points([p]), words("work_calls", p))
    p = base(work_calls=C + 1)
    _refused(lambda: delegation_eval._points([p, dict(p)]), words("work_calls", p))


@pytest.mark.parametrize("key", COUNTS)
@pytest.mark.parametrize("value", [-1, True, 1.0, -BIG])
def test_v1_1172s_words_for_a_count_its_check_refuses(key, value):
    p = base(**{key: value})
    _refused(lambda: delegation_eval._points([p]), f"{key!r} must be an integer >= 0: {p!r}")


@pytest.mark.parametrize("value", [0, -1, True, 2.0])
def test_v1_1172s_words_for_a_work_calls_its_check_refuses(value):
    p = base(work_calls=value)
    _refused(lambda: delegation_eval._points([p]), f"'work_calls' must be an integer >= 1: {p!r}")


def test_a_per_call_matrix_refuses_it_in_these_words():
    import test_delegation_eval_call_sizes as M
    calls = {m: ([100, 50], [20, 10]) for m in M.MODELS}
    p = base(work_calls=C + 1)
    _refused(lambda: M.run(M.call_matrix(calls), [p]), words("work_calls", p))
    p = base(work_calls=2)
    _refused(lambda: M.run(M.call_matrix(calls), [p]),
             "point 0 sets 'work_calls' above 1 and task 'work' has per-call sizes")


@pytest.mark.parametrize("key", COUNTS + ["work_calls"])
def test_a_count_past_the_repr_limit_is_named_by_its_key(key):
    p = base(**{key: HUGE})
    _refused(lambda: delegation_eval._points([p]),
             f"{key!r} must be an integer from {1 if key == 'work_calls' else 0} to 2**53: "
             "a value of type dict whose repr raised")


def test_a_small_grid_evaluates_as_it_did():
    from test_delegation_eval import run  # its hand-checked grid, three points
    out = run()
    assert decision_sha256(out) == GRID_SHA256
    assert len(out["cells"]) == 36


# --- the code -------------------------------------------------------------------------------------------------------

def test_the_code_reads_the_ceiling_where_the_block_says():
    source = inspect.getsource(delegation_eval._points)
    assert "DESIGN 4.2 v1.1173" in source and "_MAX_TOKENS" in source and source.count("_shown(p)") == 7  # from v1.1183 (row SHOWN13)
    order = ["must be an integer >= 0", "must be an integer from 0 to 2**53", "'inline_separate_call' must be",
             "'work_calls' must be an integer >= 1", "'work_calls' must be an integer from 1 to 2**53",
             "'cached_read_ratio' must be"]
    at = [source.index(x) for x in order]
    assert at == sorted(at)
    assert delegation_eval._MAX_TOKENS == C and delegation_eval._shown is model_routing.tasks._shown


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
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1173 a point's counts at most `2**53` (row DELOVF3, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1160s_tests_item_in_4_2():
    # named test_the_block_ends_4_2_after_v1_1160s_tests_item until v1.1174 (row DELOVF4), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_evaluate_tokens_ceiling_v1_1160.py): ")
    assert lines[end].startswith("- v1.1174 `decide_delegation`'s refused values shown by `_shown`, ")  # from v1.1174 (row DELOVF4)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.2 Task (`tasks.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - No major version", "  - Not in this version", "  - Unchanged",
        "  - Code", "  - Tests (tests/test_delegation_points_ceiling_v1_1173.py)"]
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in lines[at:end])


def test_the_block_states_the_rule_the_tests_check():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for phrase in ("`context_tokens` at `2**53` evaluates", "`work_calls` at `2**53` ends in 13.9's `no model fits "
                   "the delegated work` refusal", "A point with two counts above it is refused naming the first",
                   "`point <index> sets 'work_calls' above 1 and task <task> has per-call sizes`",
                   "`ValueError: '<key>' must be an integer from 0 to 2**53: <point>`",
                   "`'work_calls' must be an integer from 1 to 2**53: <point>`",
                   "`a value of type dict whose repr raised`", "the package stays at 15,499 lines",
                   "13.9 being at its PENDING cap (row DOC21f)", "13.1 having 32 bytes left (row DOC120)",
                   "while on rows of 0 tokens each it evaluates (review iter-1172 should-fix 2)",
                   "so a `dict` subclass whose `in` hides them is copied as v1.1172 copied it (review iter-1172 "
                   "must-fix 1)",
                   "the row's `evaluate-delegation --points FILE` test has no command to run"):
        assert text.count(phrase) == 1, phrase
    assert ("`'context_tokens' must be an integer from 0 to 2**53: {'context_tokens': 9007199254740993, "
            "'brief_tokens': 500, 'result_tokens': 300, 'carry_turns': 0, 'inline_separate_call': True}`") in text


def test_the_changelog_holds_v1_1173_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1173_and_the_status_line_leads_with_it until v1.1174 (row DELOVF4),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1173_and_its_clause_comes_second_in_the_status_line until v1.1177 (row OVF1),
    # whose clause made v1.1173's the line's last, and
    # test_the_changelog_holds_v1_1173_and_its_clause_ends_the_status_line until v1.1178 (row SHOWN2),
    # whose clause pushed v1.1173's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-32] == LINE
    assert line[-33].startswith("- v1.1172 (2026-12-30): ")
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
    assert sum(x.startswith("- v1.1173 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row DELOVF4); v1.1173, " not in status and CLAUSE not in status  # from v1.1178 (row SHOWN2), whose clause pushed v1.1173's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row BRFST1)" not in status and "; v1.1168, " not in status  # from v1.1204 (row CL1)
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
