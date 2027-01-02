"""DESIGN 4.3 v1.1168 (row BRFST1, review iter-1162 should-fix 2): `decide_delegation`'s briefed copy of the stats sets
its input totals past `2**53` by `Stats._add_brief`, where model_routing/delegation.py's `_briefed_stats` wrote the copy's
private `_tokens` and `_sides` maps itself, so no module of model_routing/ but stats.py names an attribute `Stats()`
holds; the copy holds what v1.1167's held, so every decision is unchanged. Committed ahead of the code (v1.1168 red
commit).
"""

import ast
import inspect
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats
from model_routing import delegation

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "model_routing"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
C = 2 ** 53  # the ceiling of 4.3 v1.1164 and v1.1165, written apart from the code
TASK, MODEL, PAIR = "faithfulness_judge", "anthropic/claude-haiku-5.5", "r/strong+l/cheap"
CASCADE, PROC = "a/x>a/y@0.5", "proc:rules@2"
MARK = "(4.3 v1.1168; restated at v1.1168)"
PRIVATE = ["_cache", "_consistency", "_cost", "_counts", "_escalated", "_items", "_labels", "_latency", "_results",
           "_sides", "_tokens", "_workflows"]  # the twelve names `Stats()` holds, sorted (at v1.1167)
PUBLIC = ["add", "add_workflow_runs", "cache_tokens", "consistency", "cost", "escalations", "get", "items",
          "label_sources", "latencies", "load", "mean_cache_tokens", "mean_cost", "mean_side_tokens", "mean_tokens",
          "merge", "p95_latency_ms", "record_items", "record_results", "results_items", "results_sha256", "save",
          "self_consistency", "side_tokens", "tokens", "workflow_ids", "workflow_runs"]  # at v1.1167
CLAUSE = ("v1.1168, spec, code and tests: `decide_delegation`'s briefed copy of the stats sets its input totals past the "
          "ceiling by `Stats._add_brief`, so no module but stats.py names an attribute `Stats()` holds, every decision "
          "unchanged (row BRFST1)")
LINE = ("- v1.1168 (2026-12-29): spec, code and tests (4.3, row BRFST1). `Stats._add_brief` adds the brief to a key's input "
        "total and to a pair key's root input total past the `2**53` ceiling, recording no call, and `decide_delegation`'s "
        "briefed copy of the stats is built with it, where `_briefed_stats` wrote the copy's private maps itself; no "
        "module but stats.py names an attribute `Stats()` holds, and every decision is unchanged.")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _held(stats, task, model_id):
    """Every count `stats` holds for the key but its two input totals, by the public readers."""
    i, o, n = stats.tokens(task, model_id)
    ri, ro, li, lo, k = stats.side_tokens(task, model_id)
    return (stats.get(task, model_id), o, n, ro, li, lo, k, stats.cache_tokens(task, model_id),
            stats.escalations(task, model_id), stats.cost(task, model_id), stats.latencies(task, model_id),
            stats.label_sources(task, model_id), stats.consistency(task, model_id))


# --- Stats._add_brief ------------------------------------------------------------------------------------------------

def test_add_brief_adds_the_brief_to_each_token_trial_s_input_past_the_ceiling():
    stats = Stats()
    stats.add(TASK, MODEL, 1, 3, input_tokens=2 * C, output_tokens=7, token_trials=2)
    stats._add_brief(TASK, MODEL, 100)
    assert stats.tokens(TASK, MODEL) == (2 * C + 200, 7, 2) and stats.mean_tokens(TASK, MODEL) == (C + 100, 4)
    assert stats.get(TASK, MODEL) == (1, 3) and stats.side_tokens(TASK, MODEL) == (0, 0, 0, 0, 0)
    assert vars(stats)["_sides"] == {}  # no side total made (review iter-1166 should-fix 1)


def test_add_brief_adds_the_brief_to_each_side_trial_s_root_input_past_the_ceiling():
    stats = Stats()
    stats.add(TASK, PAIR, 1, 2, root_input_tokens=2 * C, root_output_tokens=7, leaf_input_tokens=2 * C,
              leaf_output_tokens=9, side_trials=2)
    stats._add_brief(TASK, PAIR, 100)
    assert stats.side_tokens(TASK, PAIR) == (2 * C + 200, 7, 2 * C, 9, 2)
    assert stats.mean_side_tokens(TASK, PAIR) == ((C + 100, 4), (C, 5))
    assert stats.get(TASK, PAIR) == (1, 2) and stats.tokens(TASK, PAIR) == (0, 0, 0)
    assert vars(stats)["_tokens"] == {}  # no token total made (review iter-1166 should-fix 1)


def test_add_brief_on_a_key_with_both_adds_it_to_each():
    stats = Stats()
    stats.add(TASK, PAIR, 3, 4, input_tokens=40, output_tokens=8, token_trials=4, root_input_tokens=30,
              root_output_tokens=6, leaf_input_tokens=20, leaf_output_tokens=4, side_trials=3)
    stats._add_brief(TASK, PAIR, 5)
    assert stats.tokens(TASK, PAIR) == (60, 8, 4) and stats.side_tokens(TASK, PAIR) == (45, 6, 20, 4, 3)


def test_add_brief_leaves_a_key_with_no_token_or_side_trial_as_it_is():
    stats = Stats()
    stats.add(TASK, MODEL, 2, 5, latencies_ms=[10.0, 30.0], label_sources={"human": 2})
    before = _held(stats, TASK, MODEL)
    stats._add_brief(TASK, MODEL, 100)
    assert _held(stats, TASK, MODEL) == before and stats.tokens(TASK, MODEL) == (0, 0, 0)
    assert stats.mean_tokens(TASK, MODEL) is None and stats.mean_side_tokens(TASK, MODEL) is None
    assert vars(stats)["_tokens"] == {} and vars(stats)["_sides"] == {}  # review iter-1166 should-fix 1


def test_add_brief_on_a_key_not_held_holds_nothing():
    stats = Stats()
    stats._add_brief(TASK, MODEL, 100)
    assert stats.items() == [] and stats.tokens(TASK, MODEL) == (0, 0, 0)
    assert stats.side_tokens(TASK, MODEL) == (0, 0, 0, 0, 0) and stats.mean_tokens(TASK, MODEL) is None
    assert vars(stats)["_tokens"] == {} and vars(stats)["_sides"] == {}  # review iter-1166 should-fix 1


@pytest.mark.parametrize("brief", [0, 7, C])
def test_add_brief_keeps_every_other_count(brief):
    stats = Stats()
    stats.add(TASK, PAIR, 3, 4, input_tokens=400, output_tokens=80, token_trials=4, cached_input_tokens=100,
              cached_trials=2, cache_write_tokens=50, cache_write_trials=1, latencies_ms=[5.0, 9.0, 7.0],
              label_sources={"human": 3}, rerun_items=2, consistent_items=1, root_input_tokens=30,
              root_output_tokens=6, leaf_input_tokens=20, leaf_output_tokens=4, side_trials=3)
    before = _held(stats, TASK, PAIR)
    stats._add_brief(TASK, PAIR, brief)
    assert _held(stats, TASK, PAIR) == before
    assert stats.tokens(TASK, PAIR)[0] == 400 + 4 * brief and stats.side_tokens(TASK, PAIR)[0] == 30 + 3 * brief


def test_add_keeps_v1_1164s_words_on_the_briefed_key():
    # the brief goes past the ceiling through _add_brief alone; .add on the briefed key keeps v1.1164's words and adds
    # nothing (review iter-1166 should-fix 2)
    stats = Stats()
    stats.add(TASK, MODEL, 1, 1, input_tokens=C, output_tokens=1)
    stats._add_brief(TASK, MODEL, 1)
    assert stats.tokens(TASK, MODEL) == (C + 1, 1, 1)
    with pytest.raises(ValueError) as info:
        stats.add(TASK, MODEL, 1, 1, input_tokens=C + 1, output_tokens=1)
    assert str(info.value) == (f"input_tokens must be at most 2**53 per token trial on {MODEL!r} on {TASK!r}, got "
                               f"{C + 1} over token_trials=1")
    assert stats.tokens(TASK, MODEL) == (C + 1, 1, 1) and stats.get(TASK, MODEL) == (1, 1)


# --- _briefed_stats --------------------------------------------------------------------------------------------------

def _mixed():
    stats = Stats()
    stats.add(TASK, MODEL, 1, 2, input_tokens=2 * C, output_tokens=7, token_trials=2, latencies_ms=[9.0, 5.0],
              label_sources={"human": 2}, rerun_items=2, consistent_items=1)
    stats.add(TASK, PAIR, 39, 40, root_input_tokens=2 * C, root_output_tokens=7, leaf_input_tokens=1000,
              leaf_output_tokens=100, side_trials=2)
    stats.add(TASK, CASCADE, 8, 10, escalated=3)
    stats.add(TASK, PROC, 4, 5, cost_usd=0.5)
    stats.add("other_task", MODEL, 9, 10, input_tokens=100, output_tokens=10)
    return stats


def test_the_briefed_copy_holds_what_v1_1167_s_copy_held():
    stats = _mixed()
    copy = delegation._briefed_stats(stats, TASK, 100)
    assert copy is not stats
    assert copy.items() == [((TASK, CASCADE), (8, 10)), ((TASK, MODEL), (1, 2)), ((TASK, PROC), (4, 5)),
                            ((TASK, PAIR), (39, 40))]
    assert copy.tokens(TASK, MODEL) == (2 * C + 200, 7, 2) and copy.mean_tokens(TASK, MODEL) == (C + 100, 4)
    assert copy.latencies(TASK, MODEL) == (5.0, 9.0) and copy.label_sources(TASK, MODEL) == {"human": 2}
    assert copy.consistency(TASK, MODEL) == (2, 1) and copy.side_tokens(TASK, MODEL) == (0, 0, 0, 0, 0)
    assert copy.side_tokens(TASK, PAIR) == (2 * C + 200, 7, 1000, 100, 2)
    assert copy.mean_side_tokens(TASK, PAIR) == ((C + 100, 4), (500, 50)) and copy.tokens(TASK, PAIR) == (0, 0, 0)
    assert copy.escalations(TASK, CASCADE) == 3 and copy.tokens(TASK, CASCADE) == (0, 0, 0)
    assert copy.cost(TASK, PROC) == 0.5 and copy.tokens(TASK, PROC) == (0, 0, 0)
    assert copy.get("other_task", MODEL) == (0, 0) and copy.tokens("other_task", MODEL) == (0, 0, 0)


def test_the_source_keeps_its_totals():
    stats = _mixed()
    delegation._briefed_stats(stats, TASK, 100)
    assert stats.tokens(TASK, MODEL) == (2 * C, 7, 2) and stats.side_tokens(TASK, PAIR) == (2 * C, 7, 1000, 100, 2)
    assert stats.tokens("other_task", MODEL) == (100, 10, 10)


def test_the_stats_itself_is_returned_with_no_brief_or_no_totals():
    stats = _mixed()
    assert delegation._briefed_stats(stats, TASK, 0) is stats
    bare = Stats()
    bare.add(TASK, MODEL, 1, 2)
    bare.add("other_task", MODEL, 9, 10, input_tokens=100, output_tokens=10)
    assert delegation._briefed_stats(bare, TASK, 100) is bare


# --- no module but stats.py names an attribute Stats() holds ----------------------------------------------------------

def test_the_private_names_are_the_twelve_stats_holds():
    assert sorted(vars(Stats())) == PRIVATE and all(name.startswith("_") for name in PRIVATE)


def test_no_module_but_stats_py_names_an_attribute_stats_holds():
    named = []
    for path in sorted(PACKAGE.rglob("*.py")):
        if path == PACKAGE / "stats.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute) and node.attr in PRIVATE:
                named.append((path.name, node.lineno, node.attr))
            elif isinstance(node, ast.Constant) and node.value in PRIVATE:  # getattr or vars (review iter-1166 nit 2)
                named.append((path.name, node.lineno, node.value))
    assert named == []


def test_stats_gains_no_public_name():
    assert sorted(name for name in vars(Stats) if not name.startswith("_")) == PUBLIC
    assert len(model_routing.__all__) == 93 and "_add_brief" not in model_routing.__all__


def test_the_code_calls_the_method():
    src = inspect.getsource(delegation._briefed_stats)
    assert src.count("copy._add_brief(name, model_id, brief_tokens)") == 1 and "DESIGN 4.3 v1.1168" in src
    assert "copy._tokens" not in src and "copy._sides" not in src
    assert "Stats._add_brief" in delegation._briefed_stats.__doc__
    assert "DESIGN 4.3 v1.1168" in Stats._add_brief.__doc__


def test_the_package_stays_under_the_readme_s_rounding():
    lines = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in PACKAGE.glob("*.py"))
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


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1168 the briefed copy's input totals set by a `Stats` "
                                                         "method (row BRFST1, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1166s_and_v1_1169s_follows_it():
    # named test_the_block_ends_4_3_after_v1_1166s until v1.1169 (row PRTDIG1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_audited_tokens_ceiling_v1_1166.py): ")
    assert lines[end].startswith("- v1.1169 rows of one key summed past the interpreter's digit limit refused when "
                                 "loaded (row PRTDIG1, ")  # from v1.1169 (row PRTDIG1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Private", "  - Checks", "  - No major version", "  - Unchanged", "  - Restated in place",
        "  - Code", "  - Tests (tests/test_stats_add_brief_v1_1168.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x and x.isascii()


def test_the_block_states_the_probe_the_rule_and_its_reasons():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("`copy._tokens[name, model_id] = (i + brief_tokens * n, o, n)` from v1.1164",
                 "`copy._sides[name, model_id] = (ri + brief_tokens * sides, ro, li, lo, sides)` from v1.1165",
                 "(delegation.py:356 and :358 at v1.1167)", "each of its twelve names, `_counts` to `_items`",
                 "`Stats._add_brief(task, model_id, brief_tokens)`", "records no call",
                 "a key with no token trial and no side trial is left as it is, no total made for it",
                 "It is the one place a key's input total or root input total may pass the ceiling",
                 "right after that key's `.add`", "so `Stats` gains no public method",
                 "an integer from 0 to `2**53` (13.1 v1.1167)", "the rounded-up means plus `brief_tokens` exactly (13.3)",
                 "the copy holds, key for key, the counts and totals v1.1167's copy held",
                 "`model_routing.__all__` keeps its 93 names", "15,499 lines", "`about 15,000 lines`",
                 "review iter-1162 should-fix 2", "tests/test_stats_add_brief_v1_1168.py", MARK,
                 "`from v1.1168 (row BRFST1)`"):
        assert text.count(item) >= 1, item


def test_the_restated_items_gain_their_clauses():
    lines = _lines()
    clause = (", changed from v1.1168: by `Stats._add_brief`, so delegation.py names no attribute `Stats()` holds "
              + MARK + ".")
    for trials, tail in (("token trials", "and then sets the briefed input total, which v1.1163 passed to `.add`"),
                         ("side trials", "and then sets the briefed root input total, which v1.1164 passed to `.add`")):
        [one] = [x for x in lines if x.startswith("  - Code: model_routing/stats.py's `Stats.add` checks the ceiling "
                                                  "where the Order item says, by `operator.index` of each total and of "
                                                  f"its {trials}, ")]
        assert one.endswith(" " + tail + clause)
    assert "\n".join(lines).count(MARK) == 3  # the two items and this block's Restated in place item


def test_the_changelog_holds_v1_1168_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1168_and_the_status_line_leads_with_it until v1.1169 (row PRTDIG1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1168_and_its_clause_comes_second_in_the_status_line until v1.1172 (row DELOVF2),
    # whose clause made v1.1168's the line's last, and
    # test_the_changelog_holds_v1_1168_and_its_clause_ends_the_status_line until v1.1173 (row DELOVF3),
    # whose clause pushed v1.1168's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-37] == LINE
    assert line[-38].startswith("- v1.1167 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1168 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row PRTDIG1); v1.1168, " not in status and CLAUSE not in status  # from v1.1173 (row DELOVF3), whose clause pushed v1.1168's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row STCNT3)" not in status and "; v1.1163, " not in status  # from v1.1204 (row CL1)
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
