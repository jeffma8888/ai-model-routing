"""DESIGN 13.1 v1.1167 (row DELOVF1, SCOUT iter 1140 and iter 1160 probes, review iter-1162 nit 3): `decide_delegation`
refuses a `context_tokens`, `brief_tokens`, `result_tokens`, `carry_turns`, `work_calls` or `brief_output_tokens` above
`2**53`, naming the argument, where a count of `10**400` passed the argument checks and the cost arithmetic raised
`OverflowError`, naming nothing, so `model-routing delegate` prints one `error:` line, exit 2, where it ended in a
traceback. Committed ahead of the code (v1.1167 red commit).
"""

import contextlib
import inspect
import io
import json
from datetime import date
from pathlib import Path

import pytest

import model_routing
from model_routing import DATA_DIR, NoModelClearsBar, Registry, Router, Stats, load_tasks, main
from model_routing import delegation

ROOT_DIR = Path(__file__).resolve().parents[1]
DESIGN = ROOT_DIR / "DESIGN.md"
CHANGELOG = ROOT_DIR / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
C = 2 ** 53  # the ceiling, written apart from the code
BIG = 10 ** 400
TODAY = date(2026, 12, 16)
TASK = "code_correctness_judge"
PARENT = "anthropic/claude-opus-5.5"
BASE = {"context_tokens": 50000, "brief_tokens": 2000, "result_tokens": 1000}
COUNTS = ["context_tokens", "brief_tokens", "result_tokens", "carry_turns", "work_calls", "brief_output_tokens"]
OPTIONS = {"context_tokens": "--context-tokens", "brief_tokens": "--brief-tokens", "result_tokens": "--result-tokens",
           "carry_turns": "--carry-turns", "work_calls": "--work-calls", "brief_output_tokens": "--brief-output-tokens"}
CLAUSE = ("v1.1167, spec, code and tests: `decide_delegation` refuses a `context_tokens`, `brief_tokens`, "
          "`result_tokens`, `carry_turns`, `work_calls` or `brief_output_tokens` above `2**53`, naming the argument, "
          "so `model-routing delegate` prints one `error:` line where a 401-digit count ended in `OverflowError` "
          "(row DELOVF1)")
LINE = ("- v1.1167 (2026-12-29): spec, code and tests (13.1, row DELOVF1). `decide_delegation` refuses a "
        "`context_tokens`, `brief_tokens`, `result_tokens`, `carry_turns`, `work_calls` or `brief_output_tokens` above "
        "`2**53`, the ceiling of a task's counts, naming the argument, so `model-routing delegate` prints one `error:` "
        "line, exit 2, where a 401-digit count ended in `OverflowError`, a traceback.")


def words(name, value):
    """The block's Messages item, written apart from the code."""
    least = 1 if name == "work_calls" else 0
    return f"{name} must be an integer from {least} to 2**53, got {value!r}"


def _stats():
    """Every bundled model at 95 of 100 on the task, the probe's stats."""
    stats = Stats()
    for model in Registry.load(DATA_DIR / "models.json").models:
        stats.add(TASK, model.id, 95, 100)
    return stats


def _router(registry=None):
    registry = registry or Registry.load(DATA_DIR / "models.json")
    return Router(registry, load_tasks(DATA_DIR / "example_tasks.json"), _stats())


def _decide(router=None, **kw):
    return (router or _router()).decide_delegation(TASK, PARENT, **dict(BASE, **kw))


def _refused(call, text):
    with pytest.raises(ValueError) as info:
        call()
    assert str(info.value) == text


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=TODAY)
    return code, out.getvalue(), err.getvalue()


def _untiered(tmp_path):
    """The bundled registry less every model with `price_tiers`, so K work calls are one closed form (13.2)."""
    data = json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))
    data["models"] = [row for row in data["models"] if "price_tiers" not in row]
    path = tmp_path / "untiered.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return Registry.load(path)


# --- decide_delegation ----------------------------------------------------------------------------------------------

def test_the_probe_call_decides():
    decision = _decide()
    assert (decision.mode, decision.reason, decision.model) == ("delegate", "delegate_cheaper",
                                                                "anthropic/claude-haiku-5.5")


@pytest.mark.parametrize("name", COUNTS)
def test_a_count_above_the_ceiling_is_refused_naming_it(name):
    for value in (C + 1, BIG):
        _refused(lambda: _decide(**{name: value}), words(name, value))


@pytest.mark.parametrize("name", COUNTS)
def test_a_count_whose_repr_raises_is_shown_by_its_type(name):
    _refused(lambda: _decide(**{name: 10 ** 5000}),
             f"{name} must be an integer from {1 if name == 'work_calls' else 0} to 2**53, got a value of type int "
             "whose repr raised")


# each count at the ceiling decides as at v1.1166 (the brief's probe at origin/main and on the feat tree; review
# iter-1165 should-fix 2)
AT_CEILING = {"context_tokens": ("delegate", "parent_context_full", "anthropic/claude-haiku-5.5"),
              "brief_tokens": ("inline", "only_parent_clears", PARENT),
              "result_tokens": ("inline", "inline_cheaper", PARENT),
              "carry_turns": ("delegate", "delegate_cheaper", "anthropic/claude-haiku-5.5"),
              "brief_output_tokens": ("inline", "inline_cheaper", PARENT)}


@pytest.mark.parametrize("name", list(AT_CEILING))
def test_a_count_at_the_ceiling_decides(name):
    decision = _decide(**{name: C})
    assert (decision.mode, decision.reason, decision.model) == AT_CEILING[name]


def test_work_calls_at_the_ceiling_is_taken_on_a_registry_with_no_tiers(tmp_path):
    router = _router(_untiered(tmp_path))
    decision = _decide(router)
    assert (decision.mode, decision.reason, decision.model) == ("delegate", "delegate_cheaper",
                                                                "anthropic/claude-sonnet-5.5")
    with pytest.raises(NoModelClearsBar) as info:  # the count is taken: no window holds 2**53 calls of the task
        _decide(router, work_calls=C)
    assert str(info.value) == f"no way to do task {TASK!r} inline or delegated"
    _refused(lambda: _decide(router, work_calls=C + 1), words("work_calls", C + 1))


@pytest.mark.parametrize("kw, text", [
    ({"context_tokens": C + 1, "brief_tokens": -1}, words("context_tokens", C + 1)),
    ({"brief_tokens": C + 1, "result_tokens": True}, words("brief_tokens", C + 1)),
    ({"result_tokens": BIG, "carry_turns": -1}, words("result_tokens", BIG)),
    ({"carry_turns": C + 1, "work_calls": 0}, words("carry_turns", C + 1)),
    ({"work_calls": 0, "brief_output_tokens": C + 1}, "work_calls must be an integer >= 1, got 0"),
    ({"work_calls": C + 1, "brief_output_tokens": C + 1}, words("work_calls", C + 1)),
    ({"brief_output_tokens": C + 1, "cached_read_ratio": 2}, "cached_read_ratio must be a number from 0 to 1, got 2"),
    ({"work_calls": C + 1, "inline_separate_call": 1}, words("work_calls", C + 1)),
    ({"brief_output_tokens": C + 1, "policy": "p", "depth": -1}, words("brief_output_tokens", C + 1)),
], ids=["context-first", "brief-first", "result-first", "carry-first", "work-calls-words", "work-calls-first",
        "ratio-first", "work-calls-before-fold", "brief-output-before-policy-and-depth"])
def test_the_first_bad_count_in_v1_1166s_order_is_named(kw, text):
    _refused(lambda: _decide(**kw), text)


@pytest.mark.parametrize("kw, text", [
    ({"context_tokens": True}, "context_tokens must be an integer >= 0, got True"),
    ({"brief_tokens": -1}, "brief_tokens must be an integer >= 0, got -1"),
    ({"result_tokens": 1.5}, "result_tokens must be an integer >= 0, got 1.5"),
    ({"carry_turns": -2}, "carry_turns must be an integer >= 0, got -2"),
    ({"work_calls": 0}, "work_calls must be an integer >= 1, got 0"),
    ({"work_calls": False}, "work_calls must be an integer >= 1, got False"),
    ({"brief_output_tokens": -1}, "brief_output_tokens must be an integer >= 0, got -1"),
    ({"depth": -1}, "depth must be an integer >= 0, got -1"),
])
def test_v1_1166s_words_are_kept(kw, text):
    _refused(lambda: _decide(**kw), text)


def test_depth_took_no_ceiling_until_v1_1174():
    # named test_depth_takes_no_ceiling until v1.1174 (row DELOVF4), from which `depth` takes the six counts'
    # ceiling (4.2 v1.1174): at it the decision is the one at 0, above it refused in the counts' words
    at_zero = _decide(depth=0).to_dict()
    got = _decide(depth=C).to_dict()
    assert got.pop("depth") == C
    assert got == {k: v for k, v in at_zero.items() if k != "depth"}
    for depth in (C + 1, BIG):
        _refused(lambda: _decide(depth=depth), f"depth must be an integer from 0 to 2**53, got {depth!r}")


# --- model-routing delegate -----------------------------------------------------------------------------------------

@pytest.fixture
def stats_file(tmp_path):
    path = tmp_path / "stats.json"
    _stats().save(path)
    return path


def _delegate(stats_file, **options):
    opts = {"--context-tokens": "50000", "--brief-tokens": "2000", "--result-tokens": "1000"}
    opts.update(options)
    argv = ["delegate", TASK, "--parent", PARENT, "--stats", str(stats_file)]
    for key, value in opts.items():
        argv += [key, value]
    return _run(argv)


def test_the_command_decides_as_the_probe(stats_file):
    code, out, err = _delegate(stats_file)
    assert code == 0 and err == "" and "delegate" in out


@pytest.mark.parametrize("name", COUNTS)
def test_the_command_refuses_each_option_above_the_ceiling(stats_file, name):
    for value in (C + 1, BIG):
        code, out, err = _delegate(stats_file, **{OPTIONS[name]: str(value)})
        assert (code, out) == (2, "")
        assert err == f"error: {words(name, value)}\n"


@pytest.mark.parametrize("name", list(AT_CEILING))
def test_the_command_takes_each_option_at_the_ceiling(stats_file, name):
    code, out, err = _delegate(stats_file, **{OPTIONS[name]: str(C)})
    assert code == 0 and err == ""
    shown = dict(line.split(None, 1) for line in out.strip().split("\n")[:3])
    assert (shown["mode:"], shown["reason:"], shown["model:"]) == AT_CEILING[name]


# --- evaluate_delegation (review iter-1165 should-fix 1) ------------------------------------------------------------

def test_evaluate_delegation_refuses_a_point_above_the_ceiling_naming_the_point():
    # named test_evaluate_delegation_refuses_a_point_above_the_ceiling_in_these_words until v1.1173 (row DELOVF3),
    # whose point check refuses it before any cell in 4.2 v1.1173's words, naming the point
    from test_delegation_eval import point, run  # its hand-checked matrix and registry
    run(points=[point(C, 500, 300, 0, True)])  # at the ceiling the point is taken
    for value in (C + 1, BIG):
        p = point(value, 500, 300, 0, True)
        _refused(lambda: run(points=[p]), f"'context_tokens' must be an integer from 0 to 2**53: {p!r}")


# --- the code -------------------------------------------------------------------------------------------------------

def test_the_code_reads_the_ceiling_where_the_block_says():
    count = inspect.getsource(delegation._count)
    assert "_MAX_TOKENS" in count and "_shown(" in count
    source = inspect.getsource(delegation.decide_delegation)
    assert '_count("work_calls", work_calls, 1)' in source
    assert "DESIGN 13.1 v1.1167" in " ".join(delegation.decide_delegation.__doc__.split())
    assert delegation._MAX_TOKENS == C


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "_MAX_TOKENS" not in model_routing.__all__


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1167 the delegation counts within `2**53` (row DELOVF1, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_ends_13_1_after_its_last_bullet():
    lines, at, end = _block()
    assert lines[at - 1] == "- The router is not modified: `router.tasks` is the same after the call"
    assert lines[end] == "" and lines[end + 1] == "### 13.2 Cost of each path (list price, reported in both flavors)"
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 13.1 Inputs"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - Commands", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Code", "  - Tests (tests/test_delegation_counts_ceiling_v1_1167.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x and x.isascii()


def test_the_block_states_the_probe_the_rule_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("`decide_delegation('code_correctness_judge', 'anthropic/claude-opus-5.5', context_tokens=50000, "
                 "brief_tokens=2000, result_tokens=1000)`", "delegated to `anthropic/claude-haiku-5.5` (`delegate_cheaper`)",
                 "`OverflowError: int too large to convert to float`", "naming nothing",
                 "`model-routing delegate code_correctness_judge --parent anthropic/claude-opus-5.5 --context-tokens "
                 "50000 --brief-tokens 2000 --result-tokens 1000 --stats FILE`", "`--work-calls` of `2**53 + 1` in "
                 "`MemoryError`, exit 1", "`depth` of `10**400` decided as at 0", "`_MAX_TOKENS`", "(4.2 v1.1156)",
                 "(4.6 v1.787)", "under `2**160`", "The row asks whether the ceiling is `2**53` or the "
                 "largest count whose cost stays finite: `2**53`", "`depth` does not", "`2**53` itself is kept",
                 "at most `2**54`", "(review iter-1162 nit 3)", "right after its v1.1166 check",
                 "`ValueError: <name> must be an integer from 0 to 2**53, got <value>`",
                 "`work_calls must be an integer from 1 to 2**53, got <value>`", "`a value of type int whose repr raised`",
                 "`context_tokens must be an integer from 0 to 2**53, got 9007199254740993`",
                 "Every other message is v1.1166's", "exit 2 and nothing on stdout", "(row DELOVF2)", "(row DELOVF3)",
                 "where v1.1166 decided it or, past a float's range, raised `OverflowError` (review iter-1165 should-fix 1)",
                 "the totals that reach it stay inside a float's range",
                 "(each of five at `2**53 + 1`; 4.2 v1.1156's `brief_tokens` of `2**60`, restated in place)",
                 "`except ValueError`", "`model_routing.__all__` keeps its 93 names", "`_count`",
                 "tests/test_delegation_counts_ceiling_v1_1167.py"):
        assert text.count(item) >= 1, item


def test_the_changelog_holds_v1_1167_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1167_and_the_status_line_leads_with_it until v1.1168 (row BRFST1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1167_and_its_clause_comes_second_in_the_status_line until v1.1171 (row PROCOVF1),
    # whose clause made v1.1167's the line's last, and
    # test_the_changelog_holds_v1_1167_and_its_clause_ends_the_status_line until v1.1172 (row DELOVF2),
    # whose clause pushed v1.1167's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-38] == LINE
    assert line[-39].startswith("- v1.1166 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1167 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row BRFST1); v1.1167, " not in status and CLAUSE not in status  # from v1.1172 (row DELOVF2), whose clause pushed v1.1167's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row STCNT2)" not in status and "; v1.1162, " not in status  # from v1.1204 (row CL1)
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
