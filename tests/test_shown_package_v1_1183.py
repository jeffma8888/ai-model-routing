"""DESIGN 4.3 v1.1183 (row SHOWN13, with row SHOWN9): every refusal of model_routing/router.py, executor.py, tasks.py,
delegation_eval.py, delegation.py, cli.py and providers.py shows a value it names by `_shown`, 227 places that wrote
it by `!r`, so a value of `10**5000`, or one whose `__repr__` raises, is refused in its check's words, where the
interpreter's digit-limit error, or the `repr`'s own, named nothing; no module of model_routing/ holds an `!r`
conversion but `__init__.py`'s two. Committed ahead of the code (v1.1183 red commit). The router scenarios are
tests/test_delegation_depth.py's and tests/test_select_pair.py's, the workflow one tests/test_select_workflow_refusal.py's,
the delegation rows tests/test_outcome_tokens_ceiling_v1_1157.py's.
"""

import ast
import importlib
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import (Registry, Router, calibrate_from_results, executor, load_records, load_tasks, load_workflows,
                           run_demo, tasks)
from test_delegation_depth import weak
from test_select_pair import LEAVES, ROOTS, router as pair_router
import test_outcome_tokens_ceiling_v1_1157 as tokens_case

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PACKAGE = ROOT / "model_routing"
END = "; earlier versions are in CHANGELOG.md)"
LIMIT = getattr(sys, "get_int_max_str_digits", lambda: 0)()
HUGE = 10 ** LIMIT if LIMIT else None   # one digit past the running limit, so its repr raises
SEVEN = ("router.py", "executor.py", "tasks.py", "delegation_eval.py", "delegation.py", "cli.py", "providers.py")
# the two places left: `__getattr__` shows the package's name and the attribute name a lookup passes, as the
# interpreter's own message for a missing module attribute does (DESIGN 4.3 v1.1183's Rule item)
LISTED = {"__init__.py": 2}
LEAD = ("- v1.1183 every refusal of router.py, executor.py, tasks.py, delegation_eval.py, delegation.py, cli.py and "
        "providers.py shows a value by `_shown` (row SHOWN13, ")
CLAUSE = ("v1.1183, spec, code and tests: every refusal of router.py, executor.py, tasks.py, delegation_eval.py, "
          "delegation.py, cli.py and providers.py shows a value it names by `_shown`, so one of `10**5000` is refused "
          "in its check's words, where the interpreter's digit-limit error named nothing (row SHOWN13)")
LINE = ("- v1.1183 (2026-12-31): spec, code and tests (4.3, row SHOWN13, with row SHOWN9). Every refusal of "
        "model_routing/router.py, executor.py, tasks.py, delegation_eval.py, delegation.py, cli.py and providers.py "
        "shows a value it names by `_shown`, 227 places that wrote it by `!r`, so a value of `10**5000`, or one whose "
        "`__repr__` raises, is refused in its check's words, where the interpreter's digit-limit error, or the "
        "`repr`'s own, named nothing; no command passes such a value, so every command's output is unchanged.")
MARK = "(4.3 v1.1183; restated at v1.1183, row SHOWN13)"
FLAVOR = "; expected one of ('cost_effective', 'cost_blind')"
SIDE = " must be a non-empty list or tuple of model IDs, got "
SIZES = dict(context_tokens=5000, brief_tokens=300, result_tokens=150)
digits = pytest.mark.skipif(HUGE is None, reason="no int digit limit on this interpreter")


class Loud:
    def __repr__(self):
        raise RuntimeError("no repr")


class LoudStr(str):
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
    assert type(info.value) is error and info.value.args == (text,)
    return info.value


def _source(name):
    return (PACKAGE / name).read_text(encoding="utf-8")


def _module(name):
    return importlib.import_module("model_routing." + name[:-3])


@pytest.fixture(scope="module")
def review(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    workflows = load_workflows(out / "workflows.json")
    stats = calibrate_from_results(load_records(out / "workflow-runs.jsonl"), workflows=workflows)
    return Router(Registry.load(out / "models.json"), load_tasks(out / "workflow-tasks.json"), stats), \
        workflows["demo_review"]


# --- the syntax trees -----------------------------------------------------------------------------------------------

def _r_conversions(source):
    return [node for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.FormattedValue) and node.conversion == ord("r")]


def test_the_test_reads_every_module_of_the_package():
    names = sorted(p.name for p in PACKAGE.glob("*.py"))
    assert len(names) == 18 and set(SEVEN) | set(LISTED) <= set(names)


@pytest.mark.parametrize("name", sorted(p.name for p in PACKAGE.glob("*.py")))
def test_no_module_holds_an_r_conversion_but_the_listed_two(name):
    assert len(_r_conversions(_source(name))) == LISTED.get(name, 0)


def test_the_listed_two_are_getattrs_message_of_the_package_s_name_and_the_attribute():
    tree = ast.parse(_source("__init__.py"))
    [getattr_] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "__getattr__"]
    [raised] = [n for n in ast.walk(getattr_) if isinstance(n, ast.Raise)]
    shown = [n for n in ast.walk(raised) if isinstance(n, ast.FormattedValue)]
    assert [ast.unparse(n.value) for n in shown] == ["__name__", "name"]
    assert all(n.conversion == ord("r") for n in shown)
    assert len(_r_conversions(_source("__init__.py"))) == 2


@pytest.mark.parametrize("name", SEVEN)
def test_each_module_shows_by_a_shown_that_falls_back_to_the_type_s_name(name):
    shown = _module(name)._shown
    assert shown in (tasks._shown, executor._shown)
    assert shown(Loud()) == _raised("Loud") and shown("a") == "'a'" and shown([2, 2]) == "[2, 2]"


# --- row SHOWN9's refusals and the router's own checks -----------------------------------------------------------------

def _cases(review):
    """(name, call of the value, the message's words before it, after it, the error, the values it refuses: + is HUGE,
    - its negation, [ a list holding HUGE, L an object whose repr raises, S a str whose repr raises)."""
    rt, w = pair_router(solo=False), weak()
    wr, flow = review
    return [
        ("select flavor", lambda v: w.select("t", v), "unknown flavor ", FLAVOR, ValueError, "+-[LS"),
        ("select task", lambda v: w.select(v, "cost_blind"), "unknown task: ", "", KeyError, "+-LS"),
        ("select_pair flavor", lambda v: rt.select_pair("t", ROOTS, LEAVES, v), "unknown flavor ", FLAVOR, ValueError,
         "+-[LS"),
        ("select_pair task", lambda v: rt.select_pair(v, ROOTS, LEAVES, "cost_blind"), "unknown task: ", "", KeyError,
         "+-LS"),
        ("select_pair roots", lambda v: rt.select_pair("t", v, LEAVES, "cost_blind"), "roots" + SIDE, "", ValueError,
         "+[L"),
        ("select_pair leaves", lambda v: rt.select_pair("t", ROOTS, v, "cost_blind"), "leaves" + SIDE, "", ValueError,
         "+[L"),
        ("decide_delegation delegate_roots",
         lambda v: rt.decide_delegation("t", "r/weak", delegate_roots=v, delegate_leaves=LEAVES, **SIZES),
         "roots" + SIDE, "", ValueError, "+[L"),
        ("decide_delegation delegate_leaves",
         lambda v: rt.decide_delegation("t", "r/weak", delegate_roots=ROOTS, delegate_leaves=v, **SIZES),
         "leaves" + SIDE, "", ValueError, "+[L"),
        ("select_workflow flavor", lambda v: wr.select_workflow(flow, v), "unknown flavor ", FLAVOR, ValueError,
         "+-LS"),
        ("select_workflow workflow", lambda v: wr.select_workflow(v, "cost_blind"), "workflow must be a Workflow, got ",
         "", ValueError, "+-LS"),
        ("select_workflow max_combinations", lambda v: wr.select_workflow(flow, "cost_blind", max_combinations=v),
         "max_combinations must be an int of at least 1, got ", "", ValueError, "-L"),
        ("select prompt_tokens", lambda v: w.select("t", "cost_blind", prompt_tokens=v),
         "prompt_tokens must be an integer >= 0, got ", "", ValueError, "-L"),
        ("select allow_below_bar", lambda v: w.select("t", "cost_blind", allow_below_bar=v),
         "allow_below_bar must be a bool, got ", "", ValueError, "+-L"),
        ("select pin_route", lambda v: w.select("t", "cost_blind", pin_route=v),
         "pin_route must be None or a non-empty string, got ", "", ValueError, "+-L"),
    ]


NAMES = ["select flavor", "select task", "select_pair flavor", "select_pair task", "select_pair roots",
         "select_pair leaves", "decide_delegation delegate_roots", "decide_delegation delegate_leaves",
         "select_workflow flavor", "select_workflow workflow", "select_workflow max_combinations",
         "select prompt_tokens", "select allow_below_bar", "select pin_route"]
SIGNS = {"select flavor": "+-[LS", "select task": "+-LS", "select_pair flavor": "+-[LS", "select_pair task": "+-LS",
         "select_pair roots": "+[L", "select_pair leaves": "+[L", "decide_delegation delegate_roots": "+[L",
         "decide_delegation delegate_leaves": "+[L", "select_workflow flavor": "+-LS",
         "select_workflow workflow": "+-LS", "select_workflow max_combinations": "-L", "select prompt_tokens": "-L",
         "select allow_below_bar": "+-L", "select pin_route": "+-L"}


def _value(sign):
    return {"+": lambda: HUGE, "-": lambda: -HUGE, "[": lambda: [HUGE], "L": Loud, "S": lambda: LoudStr("x")}[sign]()


def _kind(sign):
    return {"+": "int", "-": "int", "[": "list", "L": "Loud", "S": "LoudStr"}[sign]


def _params():
    return [pytest.param(name, sign, id=f"{name} {sign}", marks=[digits] if sign in "+-[" else [])
            for name in NAMES for sign in SIGNS[name]]


def test_the_cases_and_their_signs_agree(review):
    assert [(c[0], c[5]) for c in _cases(review)] == [(name, SIGNS[name]) for name in NAMES]


@pytest.mark.parametrize("name, sign", _params())
def test_each_refusal_shows_the_value_by_shown_in_its_check_s_words(review, name, sign):
    [(_, call, words, after, error, _)] = [c for c in _cases(review) if c[0] == name]
    _refused(lambda: call(_value(sign)), words + _raised(_kind(sign)) + after, error)


@pytest.mark.parametrize("name", ["select_pair roots", "select_pair leaves", "decide_delegation delegate_roots",
                                  "decide_delegation delegate_leaves"])
def test_a_side_naming_a_model_twice_by_a_str_whose_repr_raises_is_refused_in_its_words(review, name):
    [(_, call, _, _, _, _)] = [c for c in _cases(review) if c[0] == name]
    label = "leaves" if name.endswith("leaves") else "roots"
    _refused(lambda: call([LoudStr("a"), LoudStr("a")]), f"{label} names a model twice: " + _raised("list"))


@digits
@pytest.mark.parametrize("key", ["input_tokens", "output_tokens"])
def test_a_delegation_row_past_the_digit_limit_is_refused_in_its_words(key):
    rows = tokens_case._rows(lambda r: r.update({key: HUGE}))
    _refused(lambda: tokens_case._run(rows), f"'{key}' must be an integer from 0 to 2**53: " + _raised("dict"))


def _shown_cases(review):
    """Values ``repr`` shows, refused in their v1.1182 words."""
    rt, w = pair_router(solo=False), weak()
    wr, flow = review
    return [
        (lambda: w.select("t", "zz"), "unknown flavor 'zz'" + FLAVOR, ValueError),
        (lambda: w.select("zz", "cost_blind"), "unknown task: 'zz'", KeyError),
        (lambda: rt.select_pair("t", [1], LEAVES, "cost_blind"), "roots" + SIDE + "[1]", ValueError),
        (lambda: rt.decide_delegation("t", "r/weak", delegate_roots=ROOTS, delegate_leaves=["l/mid", "l/mid"], **SIZES),
         "leaves names a model twice: ['l/mid', 'l/mid']", ValueError),
        (lambda: wr.select_workflow("zz", "cost_blind"), "workflow must be a Workflow, got 'zz'", ValueError),
        (lambda: wr.select_workflow(flow, "cost_blind", max_combinations=0),
         "max_combinations must be an int of at least 1, got 0", ValueError),
        (lambda: w.select("t", "cost_blind", allow_below_bar=0), "allow_below_bar must be a bool, got 0", ValueError),
        (lambda: w.select("t", "cost_blind", pin_route=0), "pin_route must be None or a non-empty string, got 0",
         ValueError),
    ]


@pytest.mark.parametrize("index", range(8))
def test_a_value_repr_shows_keeps_its_v1_1182_words(review, index):
    call, text, error = _shown_cases(review)[index]
    _refused(call, text, error)


def test_good_values_still_route():
    assert weak().select("t", "cost_blind").primary
    assert "+" in pair_router(solo=False).select_pair("t", ROOTS, LEAVES, "cost_blind").primary


# --- the code -------------------------------------------------------------------------------------------------------

def test_cli_and_providers_import_shown_from_tasks_and_keep_their_lines():
    cli = _source("cli.py")
    assert cli.count("\nfrom .tasks import _json_value, _shown, is_slice_name, load_tasks, load_workflows\n") == 1
    providers = _source("providers.py")
    assert providers.count("\nfrom typing import Callable, Dict, List, Optional, Protocol, Tuple\n"
                           "from .tasks import _shown\n") == 1
    assert providers.count('raise ValueError(f"options must be None or a mapping, got {type(options).__name__}")') == 1
    from test_provider_args_v1_1189 import ADDED_V1_1189  # v1.1189 (row PROV1): 44 lines, all providers.py
    from test_promote_exclude_v1_1197 import ADDED_V1_1197  # v1.1197 (row PROMEX1): 2 lines, all cli.py
    from test_promote_combination_v1_1198 import ADDED_V1_1198  # v1.1198 (row PROMCOMB1): 5 lines, all cli.py
    assert len(cli.splitlines()) - ADDED_V1_1197 - ADDED_V1_1198 == 2633 and len(providers.splitlines()) - ADDED_V1_1189 == 513  # from v1.1189 (row PROV1), v1.1197 (row PROMEX1) and v1.1198 (row PROMCOMB1), the count less their lines (row L44)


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


def test_the_block_follows_v1_1182s_in_4_3():
    # named test_the_block_ends_4_3_after_v1_1182s until v1.1200 (row STATSKEY1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_shown_modules_v1_1182.py): ")
    assert lines[end].startswith("- v1.1200 a stats key's model part with no white space at either end (row "
                                 "STATSKEY1, ")  # from v1.1200 (row STATSKEY1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Why one block", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_shown_package_v1_1183.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_what_the_probe_and_the_tests_show():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    raised = _raised("int")
    for item in ("At c178b374, by the slice's probe on 3.10.20", "`Exceeds the limit (4300) for integer string "
                 "conversion; use sys.set_int_max_str_digits() to increase the limit`",
                 "at 206 places inside a `raise` statement, router.py 45, executor.py 63, tasks.py 47, "
                 "delegation_eval.py 30, delegation.py 1, cli.py 18 and providers.py 2", "and at 21 more",
                 "so 227 places", f"`unknown flavor {raised}; expected one of ('cost_effective', 'cost_blind')`",
                 f"`KeyError('unknown task: {raised}')`",
                 "`roots must be a non-empty list or tuple of model IDs, got a value of type list whose repr raised`",
                 "`leaves names a model twice: a value of type list whose repr raised`",
                 f"`max_combinations must be an int of at least 1, got {raised}`",
                 f"`prompt_tokens must be an integer >= 0, got {raised}`",
                 "`'input_tokens' must be an integer from 0 to 2**53: a value of type dict whose repr raised`",
                 "`workflow must be a Workflow, got a value of type Loud whose repr raised`",
                 "Every message for a value `repr` shows keeps its v1.1182 bytes", "row SHOWN9 (4.2 v1.1180's",
                 "but `__init__.py`, whose `__getattr__` shows the package's name",
                 "keeps its 93 names", "stays at 15,499 lines", "marked `from v1.1183 (row SHOWN13)`",
                 "`test_the_block_follows_v1_1181s_in_4_3`",
                 "`test_a_count_past_the_repr_limit_is_refused_with_its_row_shown_by_shown`",
                 "No other check, order or word changes.", "gains `from .tasks import _shown` after its `typing` import",
                 "only budget.py has a width rule (7 v1.1104)",
                 "4.2 v1.1180's Not in this version item states its version and keeps its bytes"):
        assert text.count(item) >= 1, item


def test_the_restated_item_ends_with_v1_1183s_words_and_its_mark():
    lead = "  - Messages: a count above `2**53` is refused as `ValueError`, `'<key>' must be an integer from 0 to 2**53: "
    [item] = [x for x in _lines() if x.startswith(lead)]
    words = ("From v1.1183 the row is shown by `_shown`, so such a count is refused as `'input_tokens' must be an "
             "integer from 0 to 2**53: a value of type dict whose repr raised` ")
    assert item.endswith(" " + words + MARK + ".") and item.count(MARK) == 1
    assert "repr` raises the interpreter's own" not in item
    assert item.count(" raised to v1.1182 the interpreter's own `ValueError` from the message's `!r`, ") == 1
    assert _no_dash(item) and len(item.encode("utf-8")) <= 6000


def test_the_mark_ends_the_item_and_the_block_names_it_once():
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count(MARK) == 2  # the restated item and this block's Restated in place item
    assert text.count("marked " + MARK) == 1


def test_the_changelog_holds_v1_1183_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1183_and_the_status_line_leads_with_it until v1.1184 (row RW3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1183_and_its_clause_comes_second_in_the_status_line until v1.1187 (row COMPTOK2),
    # whose clause made v1.1183's the line's last, and
    # test_the_changelog_holds_v1_1183_and_its_clause_ends_the_status_line until v1.1188 (row PAIRTOK4),
    # whose clause pushed v1.1183's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-22] == LINE
    assert line[-23].startswith("- v1.1182 (2026-12-31): ")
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
    assert sum(x.startswith("- v1.1183 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row RW3); v1.1183, " not in status and CLAUSE not in status  # from v1.1188 (row PAIRTOK4), whose clause pushed v1.1183's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SHOWN2)" not in status and "; v1.1178, " not in status  # from v1.1204 (row CL1)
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
