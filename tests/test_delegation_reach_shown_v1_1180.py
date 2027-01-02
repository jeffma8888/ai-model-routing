"""DESIGN 4.2 v1.1180 (row SHOWN4, 4.2 v1.1174's Not in this version item): the refusals `decide_delegation` reaches
in other modules, `_exclusions` (5.2 v1.1091) and `Registry.get`, show a refused value by tasks.py's `_shown`, and
`Executor.call_delegated` refuses a decision `depth` above `2**53` (4.2 v1.1174's ceiling), showing a refused one by
`_shown`, so a value of `10**5000`, or one whose `__repr__` raises, is refused naming the argument, where the
interpreter's digit-limit error, or the `repr`'s own, named nothing. Committed ahead of the code (v1.1180 red
commit). The scenario is tests/test_delegation_depth.py's.
"""

import dataclasses
import inspect
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import Executor, Registry
from model_routing import executor, registry, router, tasks
from test_delegation_depth import BELOW, BRIEF, Counted, weak

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PACKAGE = ROOT / "model_routing"
END = "; earlier versions are in CHANGELOG.md)"
LIMIT = getattr(sys, "get_int_max_str_digits", lambda: 0)()
HUGE = 10 ** LIMIT if LIMIT else None   # one digit past the running limit, so its repr raises
C = 2 ** 53
LEAD = ("- v1.1180 the refusals `decide_delegation` reaches in other modules shown by `_shown`, and a hand-off's "
        "`depth` at most `2**53` (row SHOWN4, ")
CLAUSE = ("v1.1180, spec, code and tests: the `exclude_models` and unknown-model refusals `decide_delegation` reaches "
          "show a refused value by `_shown`, and `.call_delegated` refuses a decision `depth` above `2**53`, so one of "
          "`10**5000` is refused naming the argument, where the interpreter's digit-limit error named nothing (row SHOWN4)")
LINE = ("- v1.1180 (2026-12-31): spec, code and tests (4.2, row SHOWN4). The `exclude_models` and unknown-model refusals "
        "`decide_delegation` reaches, in `_exclusions` and `Registry.get`, show a refused value by `_shown`, and "
        "`.call_delegated` refuses a decision `depth` above `2**53`, so a value of `10**5000`, or one whose `__repr__` "
        "raises, is refused naming the argument, where the interpreter's digit-limit error, or the `repr`'s own, named "
        "nothing; no command passes such a value, so every command's output is unchanged.")
WORDS = "exclude_models must be an iterable of non-empty strings, not a str or bytes, got "
FLOOR = "decision depth must be None or an int >= 0 that is not a bool, got "
CEILING = "decision depth must be None or an int from 0 to 2**53 that is not a bool, got "
RAISED = "a value of type int whose repr raised"


class Loud:
    def __repr__(self):
        raise RuntimeError("no repr")


class LoudStr(str):
    def __repr__(self):
        raise RuntimeError("no repr")


class LoudInt(int):
    def __repr__(self):
        raise RuntimeError("no repr")


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _raised(kind):
    return f"a value of type {kind} whose repr raised"


def _refused(call, text, error=ValueError):
    with pytest.raises(error) as info:
        call()
    assert info.value.args == (text,)
    return info.value


def _select(value):
    route = weak()
    return lambda: route.select("t", exclude_models=value)


def _decide(**kw):
    route = weak()
    args = dict(BELOW)
    args.update(kw)
    parent = args.pop("parent_model", "y/cheap")
    return lambda: route.decide_delegation("t", parent, **args)


# --- 5.2 v1.1091's exclude_models, through select and decide_delegation ---------------------------------------------

def _exclusion_cases():
    cases = [(Loud(), WORDS + _raised("Loud")), ([Loud()], WORDS + _raised("list") + ", which holds " + _raised("Loud")),
             (LoudStr("x"), WORDS + _raised("LoudStr")),
             ([LoudStr("")], WORDS + _raised("list") + ", which holds " + _raised("LoudStr"))]
    if LIMIT:
        cases += [(HUGE, WORDS + RAISED), (-HUGE, WORDS + RAISED),
                  ([HUGE], WORDS + _raised("list") + ", which holds " + RAISED),
                  ((HUGE, ""), WORDS + _raised("tuple") + ", which holds " + RAISED),
                  (["x/mid", -HUGE], WORDS + _raised("list") + ", which holds " + RAISED)]
    return cases


@pytest.mark.parametrize("value,text", _exclusion_cases(), ids=lambda v: None if type(v) is str else type(v).__name__)
def test_an_exclusion_repr_cannot_show_is_refused_in_its_words_by_select(value, text):
    _refused(_select(value), text)


@pytest.mark.parametrize("value,text", _exclusion_cases(), ids=lambda v: None if type(v) is str else type(v).__name__)
def test_an_exclusion_repr_cannot_show_is_refused_in_its_words_by_decide_delegation(value, text):
    _refused(_decide(exclude_models=value), text)


@pytest.mark.parametrize("value,text", [
    (5, WORDS + "5"), ([5], WORDS + "[5], which holds 5"), ("x/mid", WORDS + "'x/mid'"), (b"x", WORDS + "b'x'"),
    (["x/mid", ""], WORDS + "['x/mid', ''], which holds ''"), (None, WORDS + "None")])
def test_an_exclusion_repr_shows_keeps_its_v1_1179_words(value, text):
    _refused(_select(value), text)
    _refused(_decide(exclude_models=value), text)


def test_a_good_exclusion_still_excludes():
    assert weak().select("t", exclude_models=["x/small"]).primary != "x/small"
    assert weak().select("t", exclude_models=iter(["x/small"])).primary != "x/small"


# --- 4.1's Registry.get, directly and through decide_delegation -------------------------------------------------------

def _unknown_cases():
    cases = [(Loud(), _raised("Loud")), (LoudStr("q"), _raised("LoudStr"))]
    if LIMIT:
        cases += [(HUGE, RAISED), (-HUGE, RAISED)]
    return cases


@pytest.mark.parametrize("value,shown", _unknown_cases(), ids=lambda v: None if type(v) is str else type(v).__name__)
def test_an_unknown_model_repr_cannot_show_is_refused_as_the_keyerror_in_its_words(value, shown):
    text = "unknown model: " + shown
    _refused(lambda: weak().registry.get(value), text, KeyError)
    _refused(_decide(parent_model=value), text, KeyError)
    _refused(_decide(generator_model=value), text, KeyError)


@pytest.mark.parametrize("value,text", [("no/such", "unknown model: 'no/such'"), (5, "unknown model: 5"),
                                        (("a", 1), "unknown model: ('a', 1)")])  # None is no generator
def test_an_unknown_model_repr_shows_keeps_its_v1_1179_words(value, text):
    _refused(lambda: weak().registry.get(value), text, KeyError)
    _refused(_decide(parent_model=value), text, KeyError)
    _refused(_decide(generator_model=value), text, KeyError)


def test_a_known_model_is_still_returned():
    reg = weak().registry
    assert reg.get("x/mid").id == "x/mid" and reg.get(LoudStr("x/mid")).id == "x/mid"


# --- 7 v1.691's decision depth, with 4.2 v1.1174's ceiling ----------------------------------------------------------

def _hand_off(depth, tags=None):
    route = weak()
    decision = dataclasses.replace(route.decide_delegation("t", "y/cheap", **BELOW), depth=depth)
    run = Counted(route)
    return run, (lambda: run.ex.call_delegated(decision, BRIEF, tags=tags))


def test_a_decision_at_depth_2_53_is_called_and_tagged():
    run, call = _hand_off(C)
    assert call().text == "ok"
    [record] = run.monitor.records
    assert record["tags"] == {"delegated": "true", "parent": "y/cheap", "depth": "9007199254740993"}


def _ceiling_cases():
    cases = [(C + 1, CEILING + "9007199254740993"), (10 ** 400, CEILING + "1" + "0" * 400),
             (LoudInt(C + 1), CEILING + _raised("LoudInt")), (LoudInt(-1), FLOOR + _raised("LoudInt"))]
    if LIMIT:
        cases += [(HUGE, CEILING + RAISED), (-HUGE, FLOOR + RAISED)]
    return cases


@pytest.mark.parametrize("depth,text", _ceiling_cases(), ids=lambda v: None if type(v) is str else type(v).__name__)
def test_a_decision_depth_past_the_ceiling_or_unshown_is_refused_before_any_id(depth, text):
    run, call = _hand_off(depth)
    _refused(call, text)
    assert run.ids == 0 and run.monitor.records == []


@pytest.mark.parametrize("depth", [C + 1] + ([HUGE] if LIMIT else []), ids=["2**53 + 1", "huge"][:1 + bool(LIMIT)])
def test_the_ceiling_comes_before_a_callers_depth_tag(depth):
    run, call = _hand_off(depth, tags={"depth": "mine"})
    _refused(call, CEILING + ("9007199254740993" if depth == C + 1 else RAISED))
    assert run.ids == 0 and run.monitor.records == []


@pytest.mark.parametrize("depth,text", [(-1, FLOOR + "-1"), (True, FLOOR + "True"), (1.0, FLOOR + "1.0"),
                                        ("1", FLOOR + "'1'")])
def test_a_bad_decision_depth_repr_shows_keeps_its_v1_1179_words(depth, text):
    run, call = _hand_off(depth)
    _refused(call, text)
    assert run.ids == 0 and run.monitor.records == []


def test_a_decision_depth_within_the_ceiling_still_tags_its_record():
    for depth, tag in ((None, None), (0, "1"), (LoudInt(1), "2"), (C - 1, "9007199254740992")):
        run, call = _hand_off(depth)
        call()
        [record] = run.monitor.records
        assert record["tags"].get("depth") == tag


# --- the code -------------------------------------------------------------------------------------------------------

def test_the_code_shows_each_value_by_shown_and_takes_the_ceiling():
    # executor.py has its own `_shown` (7 v1.937), the same text as tasks.py's (fixed in the feat commit: the red
    # test asked for tasks.py's, which executor.py's own definition would shadow)
    assert router._shown is tasks._shown and executor._shown(Loud()) == tasks._shown(Loud()) == _raised("Loud")
    assert executor._MAX_TOKENS is tasks._MAX_TOKENS == C
    source = inspect.getsource(router._exclusions)
    assert "!r}" not in source and source.count("{_shown(value)}") == 3 + 1 and "{_shown(item)}" in source  # from v1.1194 (row EXCL2), whose raise is the fourth
    get = inspect.getsource(Registry.get)
    assert 'raise KeyError(f"unknown model: {_shown(model_id)}") from None' in get and "!r}" not in get
    assert "DESIGN 4.2 v1.1180" in " ".join(Registry.get.__doc__.split())
    delegated = inspect.getsource(Executor.call_delegated)
    assert f'raise ValueError(f"{FLOOR}{{_shown(depth)}}")' in delegated
    assert "depth > _MAX_TOKENS" in delegated and "{depth!r}" not in delegated
    assert delegated.index("_check_messages(messages)") > delegated.index("depth > _MAX_TOKENS") \
        > delegated.index("isinstance(depth, bool)")
    doc = " ".join(Executor.call_delegated.__doc__.split())
    assert "(7 v1.691); from v1.1180 a ``depth`` above ``2**53`` is refused, each refused ``depth`` " \
        "shown by ``_shown`` (4.2 v1.1180)." in doc  # review iter-1179 nit 2
    assert registry._shown is tasks._shown


def test_the_package_keeps_its_names_and_stays_under_the_readme_s_rounding():
    texts = [p.read_text(encoding="utf-8") for p in sorted(PACKAGE.glob("*.py"))]
    assert len(model_routing.__all__) == 93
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
    assert sum(len(t.splitlines()) for t in texts) - ADDED_V1_1189 - ADDED_V1_1190 - ADDED_V1_1191 - ADDED_V1_1193 - ADDED_V1_1194 - ADDED_V1_1195 - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_499  # from v1.1189 (row PROV1), v1.1190 (row IDX1), v1.1191 (row IDX2), v1.1193 (row REG2), v1.1194 (row EXCL2), v1.1195 (row RL1), v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)


# --- the spec -------------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_ends_4_2_after_v1_1174s():
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_delegation_values_shown_v1_1174.py): ")
    assert lines[end] == "" and lines[end + 1] == "### 4.3 Quality statistics (`stats.py`)"
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.2 Task (`tasks.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - Commands", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_delegation_reach_shown_v1_1180.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_what_the_probe_and_the_tests_show():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("At df86ae62, by the slice's probe on 3.10.20", "`Exceeds the limit (4300) for integer string "
                 "conversion; use sys.set_int_max_str_digits() to increase the limit`",
                 "a `depth` tag of `9007199254740994`", "at `10**400` with a 401-digit tag",
                 f"`{WORDS}{RAISED}`", f"`{WORDS}a value of type list whose repr raised, which holds {RAISED}`",
                 f"the `KeyError` `unknown model: {RAISED}`", f"`ValueError: {CEILING}9007199254740993`",
                 f"`{FLOOR}{RAISED}`", "(`_MAX_TOKENS`, 4.2 v1.1174's ceiling)", "`2**53` itself kept",
                 "before the messages check (7 v1.1076)", "(row SHOWN9)", "keeps its 93 names",
                 "stays at 15,499 lines", "marked `from v1.1180 (row SHOWN4)`",
                 "`test_the_block_follows_v1_1173s_tests_item_in_4_2`", "Restated in place: none.",
                 "Every message for a value `repr` shows keeps its v1.1179 bytes.",
                 "No other check, order or word changes.", "review iter-1179 should-fix 1). And",
                 "`consensus_labels` (4.3) is the one caller that catches that `KeyError`", "(row SHOWN10;"):
        assert text.count(item) >= 1, item


def test_the_changelog_holds_v1_1180_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1180_and_the_status_line_leads_with_it until v1.1181 (row SHOWN11),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1180_and_its_clause_comes_second_in_the_status_line until v1.1184 (row RW3),
    # whose clause made v1.1180's the line's last, and
    # test_the_changelog_holds_v1_1180_and_its_clause_ends_the_status_line until v1.1185 (row COMPTOK1),
    # whose clause pushed v1.1180's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-25] == LINE
    assert line[-26].startswith("- v1.1179 (2026-12-31): ")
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
    assert sum(x.startswith("- v1.1180 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SHOWN11); v1.1180, " not in status and CLAUSE not in status  # from v1.1185 (row COMPTOK1), whose clause pushed v1.1180's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row PAIRC1)" not in status and "; v1.1175, " not in status  # from v1.1204 (row CL1)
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
