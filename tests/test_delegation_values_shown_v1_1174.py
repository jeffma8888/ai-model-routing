"""DESIGN 4.2 v1.1174 (row DELOVF4, review iter-1165 nits 3 and 6): `decide_delegation` shows a value its argument
checks refuse by `_shown`, so a value whose `repr` raises, such as a count, ratio or `depth` of `-10**5000`, is refused
naming the argument where the interpreter's digit-limit error named nothing, and refuses a `depth` above `2**53`, as
it refuses the six counts, so every decision's `to_dict()` is one `json.dumps` writes. Committed ahead of the code
(v1.1174 red commit).
"""

import contextlib
import inspect
import io
import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

import model_routing
from model_routing import DATA_DIR, NoModelClearsBar, Registry, Router, Stats, load_tasks, main
from model_routing import delegation

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
C = 2 ** 53  # the ceiling, written apart from the code
BIG = 10 ** 400
NEG = -10 ** 5000  # its repr raises at the interpreter's default limit
RAISED = "a value of type int whose repr raised"
TODAY = date(2026, 12, 16)
TASK = "code_correctness_judge"
PARENT = "anthropic/claude-opus-5.5"
BASE = {"context_tokens": 50000, "brief_tokens": 2000, "result_tokens": 1000}
COUNTS = ["context_tokens", "brief_tokens", "result_tokens", "carry_turns", "work_calls", "brief_output_tokens"]
CLAUSE = ("v1.1174, spec, code and tests: `decide_delegation` shows a value its argument checks refuse by `_shown`, so "
          "a count, ratio or `depth` of `-10**5000` is refused naming the argument where the interpreter's digit-limit "
          "error named nothing, and refuses a `depth` above `2**53`, so a decision's `depth` is one "
          "`json.dumps` writes (row DELOVF4)")
LINE = ("- v1.1174 (2026-12-30): spec, code and tests (4.2, row DELOVF4). `decide_delegation` shows a value its argument "
        "checks refuse by `_shown`, so one whose `repr` raises, such as a count, ratio or `depth` of `-10**5000`, is "
        "refused naming the argument, and refuses a `depth` above `2**53`, as it refuses the six counts, so a "
        "decision's `depth` is one `json.dumps` writes; `model-routing delegate --depth` above `2**53` prints one "
        "`error:` line, exit 2.")
CAP_WORDS = ("no way to do task 'code_correctness_judge' (depth_cap): depth {depth} is at or past the task's "
             "max_delegation_depth 2, and the parent may not do it inline at the bar")


class NoRepr:
    """A value whose `repr` raises an `Exception`."""

    def __repr__(self):
        raise RuntimeError("no repr")


NOREPR = "a value of type NoRepr whose repr raised"
SHOWN = [(NEG, RAISED), (NoRepr(), NOREPR)]


def _stats():
    """Every bundled model at 95 of 100 on the task, the probe's stats (13.1 v1.1167's call)."""
    stats = Stats()
    for model in Registry.load(DATA_DIR / "models.json").models:
        stats.add(TASK, model.id, 95, 100)
    return stats


def _router(cap=None):
    tasks = load_tasks(DATA_DIR / "example_tasks.json")
    if cap is not None:
        tasks = {**tasks, TASK: replace(tasks[TASK], max_delegation_depth=cap)}
    return Router(Registry.load(DATA_DIR / "models.json"), tasks, _stats())


def _decide(router=None, **kw):
    return (router or _router()).decide_delegation(TASK, PARENT, **dict(BASE, **kw))


def _refused(call, text, kind=ValueError):
    with pytest.raises(kind) as info:
        call()
    assert str(info.value) == text if kind is ValueError else info.value.args == (text,)


# --- a refused value whose repr raises ------------------------------------------------------------------------------

@pytest.mark.parametrize("name", COUNTS)
def test_a_count_whose_repr_raises_is_refused_naming_it(name):
    least = 1 if name == "work_calls" else 0
    for value, shown in SHOWN:
        _refused(lambda: _decide(**{name: value}), f"{name} must be an integer >= {least}, got {shown}")


@pytest.mark.parametrize("name", ["cached_read_ratio", "output_reread_share"])
def test_a_ratio_whose_repr_raises_is_refused_naming_it(name):
    for value, shown in SHOWN:
        _refused(lambda: _decide(**{name: value}), f"{name} must be a number from 0 to 1, got {shown}")


def test_an_inline_separate_call_whose_repr_raises_is_refused_naming_it():
    for value, shown in SHOWN:
        _refused(lambda: _decide(inline_separate_call=value), f"inline_separate_call must be a bool, got {shown}")


def test_a_depth_whose_repr_raises_is_refused_naming_it():
    for value, shown in SHOWN:
        _refused(lambda: _decide(depth=value), f"depth must be an integer >= 0, got {shown}")
    _refused(lambda: _decide(depth=-NEG), f"depth must be an integer from 0 to 2**53, got {RAISED}")


def test_an_unknown_task_or_flavor_whose_repr_raises_is_named_by_its_type():
    router = _router()
    for value, shown in SHOWN:
        _refused(lambda: router.decide_delegation(value, PARENT, **BASE), f"unknown task: {shown}", KeyError)
        _refused(lambda: router.decide_delegation(TASK, PARENT, value, **BASE),
                 f"unknown flavor {shown}; expected one of {delegation.FLAVORS}")


# --- depth within 2**53 ---------------------------------------------------------------------------------------------

def test_depth_at_the_ceiling_is_taken_and_above_it_refused():
    at_zero = _decide(depth=0).to_dict()
    got = _decide(depth=C).to_dict()
    assert got.pop("depth") == C
    assert got == {k: v for k, v in at_zero.items() if k != "depth"}
    for depth in (C + 1, BIG):
        _refused(lambda: _decide(depth=depth), f"depth must be an integer from 0 to 2**53, got {depth!r}")


def test_a_decision_at_the_ceiling_is_written_by_json_dumps():
    decision = _decide(depth=C)
    assert json.loads(json.dumps(decision.to_dict()))["depth"] == C
    assert f"depth={C}" in repr(decision)


def test_the_depth_cap_refusal_shows_both_numbers():
    router = _router(cap=2)
    blocked = dict(BASE, context_tokens=10 ** 8)  # past the parent's window, so it may not work inline
    for depth in (3, C):
        with pytest.raises(NoModelClearsBar) as info:
            router.decide_delegation(TASK, PARENT, depth=depth, **blocked)
        assert str(info.value) == CAP_WORDS.format(depth=depth)
    assert _decide(router, depth=C).reason == "depth_cap"  # a parent that clears works inline at the cap


@pytest.mark.parametrize("kw, text", [
    ({"cached_read_ratio": 2}, "cached_read_ratio must be a number from 0 to 1, got 2"),
    ({"output_reread_share": -0.5}, "output_reread_share must be a number from 0 to 1, got -0.5"),
    ({"inline_separate_call": 1}, "inline_separate_call must be a bool, got 1"),
    ({"depth": -1}, "depth must be an integer >= 0, got -1"),
    ({"depth": True}, "depth must be an integer >= 0, got True"),
    ({"depth": 1.5}, "depth must be an integer >= 0, got 1.5"),
    ({"context_tokens": "5"}, "context_tokens must be an integer >= 0, got '5'"),
    ({"work_calls": 0}, "work_calls must be an integer >= 1, got 0"),
    ({"context_tokens": -1, "depth": C + 1}, "context_tokens must be an integer >= 0, got -1"),
    ({"policy": "p", "depth": C + 1}, "policy must be None or a Policy, got str"),
    ({"delegate_roots": [PARENT], "depth": C + 1},
     "delegate_roots and delegate_leaves go together: give both or neither"),  # review iter-1173 should-fix 1
], ids=["ratio", "share", "inline", "depth-below", "depth-bool", "depth-float", "count-str", "work-calls",
        "count-before-depth", "policy-before-depth", "pairing-before-depth"])
def test_v1_1173s_words_for_a_value_repr_shows_are_kept(kw, text):
    _refused(lambda: _decide(**kw), text)


def test_an_unknown_task_or_flavor_repr_shows_keeps_its_words():
    router = _router()
    _refused(lambda: router.decide_delegation("nope", PARENT, **BASE), "unknown task: 'nope'", KeyError)
    _refused(lambda: router.decide_delegation(TASK, PARENT, "cheap", **BASE),
             f"unknown flavor 'cheap'; expected one of {delegation.FLAVORS}")


def test_depth_is_checked_before_the_parent_is_read():
    _refused(lambda: _router().decide_delegation(TASK, "fiction/none", depth=C + 1, **BASE),
             f"depth must be an integer from 0 to 2**53, got {C + 1}")


# --- model-routing delegate --depth ---------------------------------------------------------------------------------

def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=TODAY)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture
def stats_file(tmp_path):
    path = tmp_path / "stats.json"
    _stats().save(path)
    return path


def _delegate(stats_file, depth):
    return _run(["delegate", TASK, "--parent", PARENT, "--stats", str(stats_file), "--context-tokens", "50000",
                 "--brief-tokens", "2000", "--result-tokens", "1000", "--depth", depth])


def test_the_command_refuses_a_depth_above_the_ceiling(stats_file):
    for depth in (C + 1, BIG):
        assert _delegate(stats_file, str(depth)) == (
            2, "", f"error: depth must be an integer from 0 to 2**53, got {depth}\n")


def test_the_command_reads_a_depth_word_past_the_digit_limit_as_a_usage_error(stats_file):
    word = "1" + "0" * 5000  # review iter-1173 nit 5: the Commands item's `_whole_number` sentence
    code, out, err = _delegate(stats_file, word)
    assert (code, out) == (2, "")
    assert err.splitlines()[-1] == f"error: argument --depth: must be an integer >= 0, got {word!r}"


def test_the_command_takes_a_depth_at_the_ceiling(stats_file):
    code, out, err = _delegate(stats_file, str(C))
    assert (code, err) == (0, "")
    assert ["depth:", str(C)] in [line.split() for line in out.splitlines()]


# --- the code -------------------------------------------------------------------------------------------------------

def test_the_code_reads_depth_by_count_and_shows_each_value_by_shown():
    count = inspect.getsource(delegation._count)
    assert "!r}" not in count and count.count("_shown(value)") == 2
    source = inspect.getsource(delegation.decide_delegation)
    assert '_count("depth", depth)' in source
    assert "{depth!r}" not in source  # shown by _count's _shown
    for name in ("flavor", "task_name", "inline_separate_call", "rho", "sigma"):
        assert "{" + name + "!r}" not in source and "_shown(" + name + ")" in source, name
    assert "DESIGN 4.2 v1.1174" in " ".join(delegation.decide_delegation.__doc__.split())
    assert delegation._shown is model_routing.tasks._shown and delegation._MAX_TOKENS == C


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
        "- v1.1174 `decide_delegation`'s refused values shown by `_shown`, and `depth` at most `2**53` (row DELOVF4, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1173s_tests_item_in_4_2():
    # named test_the_block_ends_4_2_after_v1_1173s_tests_item until v1.1180 (row SHOWN4), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_delegation_points_ceiling_v1_1173.py): ")
    assert lines[end].startswith("- v1.1180 the refusals `decide_delegation` reaches in other modules shown by "
                                 "`_shown`, ")  # from v1.1180 (row SHOWN4)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.2 Task (`tasks.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - Commands", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Code", "  - Tests (tests/test_delegation_values_shown_v1_1174.py)"]
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x for x in lines[at:end])


def test_the_block_states_the_rule_the_tests_check():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for phrase in ("At c3f60481", "`depth` takes the six counts' ceiling, `2**53` (`_MAX_TOKENS`), read by `_count`",
                   "`2**53` itself kept", "it does not, since no chain of hand-offs is `2**53` deep",
                   "`ValueError: depth must be an integer from 0 to 2**53, got <value>`",
                   "`depth must be an integer from 0 to 2**53, got 9007199254740993`",
                   "`context_tokens must be an integer >= 0, got a value of type int whose repr raised`",
                   "`depth must be an integer >= 0, got a value of type int whose repr raised`",
                   "`unknown task: a value of type int whose repr raised`",
                   "a call with a bad count and a bad `depth` gets the count's words",
                   "after `policy` and the `delegate_roots` pairing check and before the parent is read",
                   "`depth` 3 got `NoModelClearsBar: no way to do task 'code_correctness_judge' (depth_cap): depth 3 "
                   "is at or past the task's max_delegation_depth 2, and the parent may not do it inline at the bar`",
                   "13.1 having 32 bytes left (row DOC120)", "(row SHOWN4)", "Every other message is v1.1173's."):
        assert text.count(phrase) == 1, phrase


def test_the_changelog_holds_v1_1174_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1174_and_the_status_line_leads_with_it until v1.1175 (row PAIRC1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1174_and_its_clause_comes_second_in_the_status_line until v1.1178 (row SHOWN2),
    # whose clause made v1.1174's the line's last, and
    # test_the_changelog_holds_v1_1174_and_its_clause_ends_the_status_line until v1.1179 (row SHOWN3),
    # whose clause pushed v1.1174's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-31] == LINE
    assert line[-32].startswith("- v1.1173 (2026-12-30): ")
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
    assert sum(x.startswith("- v1.1174 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row PAIRC1); v1.1174, " not in status and CLAUSE not in status  # from v1.1179 (row SHOWN3), whose clause pushed v1.1174's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row PRTDIG1)" not in status and "; v1.1169, " not in status  # from v1.1204 (row CL1)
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
