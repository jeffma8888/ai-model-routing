"""DESIGN 4.2 v1.1123 (row SHADOW1, SCOUT iter 1110 probe; 4.2 v1.607, 7 v1.607, 5.2 v1.1082, 5.1 v1.1122): a task's
`shadow_route` is None or a non-empty `str` with no white space at either end, refused naming the task when the task is
built, and a `Router` refuses, when it is built, a task whose `shadow_rate` is above 0 and whose `shadow_route` its
registry lacks, so a padded or unknown shadow route no longer ends every `.call` of its task in a `ValueError`. `.call`
keeps its check as a guard for a task added to the router's mapping after the build. Committed ahead of the code
(v1.1123 red commit).
"""

import contextlib
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import (Cascade, Completion, Executor, FakeProvider, Model, Monitor, Procedure, ProcedureResult,
                           Registry, Router, Stats, Task)
from model_routing import executor as executor_module
from model_routing import router as router_module
from model_routing.cli import main
from model_routing.demo import run_demo
from model_routing.tasks import load_tasks

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
TW = "shadow_route must be None or a non-empty str, got "
PAD = ", with white space at either end"
RW = " is not a registry model"
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
REG = Registry([Model(CHEAP, "small", 1.0, 2.0, 8000), Model(STRONG, "large", 10.0, 20.0, 8000)])
MESSAGES = [{"role": "user", "content": "judge"}]
MARK = "restated at v1.1123, row SHADOW1"
DEMO_TASK = "demo_faithfulness_judge"
CASCADE = Cascade(CHEAP, STRONG, "sig")


class Name(str):
    pass


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def task(rate=1.0, route=None, name="judge", **fields):
    return Task(name=name, bar=0.7, min_samples=10, shadow_rate=rate, shadow_route=route, **fields)


def stats():
    out = Stats()
    out.add("judge", CHEAP, 95, 100)
    out.add("judge", STRONG, 99, 100)
    return out


def provider():
    return FakeProvider({CHEAP: lambda messages: Completion("cheap", 10, 5),
                         STRONG: lambda messages: Completion("strong", 10, 5)})


def never():
    raise AssertionError("random was called")


def refused(route, rate=1.0):
    with pytest.raises(ValueError) as caught:
        task(rate, route)
    return str(caught.value)


def built_refused(route, **fields):
    with pytest.raises(ValueError) as caught:
        Router(REG, {"judge": task(1.0, route, **fields)}, stats())
    return str(caught.value)


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


# --- the task's form ---------------------------------------------------------------------------------------------

PADDED = [" " + STRONG, STRONG + " ", " " + STRONG + " ", "\t" + STRONG, STRONG + "\n", "\u00a0" + STRONG, " ", "\t",
          "fiction/missing "]
PADDED_IDS = ["leading", "trailing", "both", "leading-tab", "trailing-newline", "leading-nbsp", "space", "tab",
              "unknown-trailing"]


@pytest.mark.parametrize("rate", [0.0, 0.5, 1.0], ids=["off", "half", "all"])
@pytest.mark.parametrize("value", PADDED, ids=PADDED_IDS)
def test_a_padded_route_is_refused_naming_the_task_whatever_the_rate(value, rate):
    assert refused(value, rate) == "task 'judge': " + TW + repr(value) + PAD


def test_a_padded_str_subclass_is_refused_by_its_repr():
    value = Name(" " + STRONG)
    assert refused(value) == "task 'judge': " + TW + repr(value) + PAD == "task 'judge': " + TW + "' fiction/strong'" + PAD


class OwnStrip(str):
    def strip(self, chars=None):
        return "elsewhere"


def test_a_str_subclass_is_read_by_its_own_strip():
    # review iter-1111 nit 1: the rule reads the value's own `strip` and `!=` (DESIGN 4.2 v1.1123, Rule)
    value = OwnStrip(STRONG)
    assert refused(value, 0.0) == "task 'judge': " + TW + repr(value) + PAD == "task 'judge': " + TW + repr(STRONG) + PAD


@pytest.mark.parametrize("value", ["", 3, 3.5, True, (STRONG,), [STRONG], b"x"],
                         ids=["empty", "int", "float", "bool", "tuple", "list", "bytes"])
def test_v1_607s_refusals_keep_their_words(value):
    assert refused(value) == "task 'judge': " + TW + repr(value)


@pytest.mark.parametrize("value", [STRONG, "Fiction/Strong", "fiction/my model", "fiction/a+b", "\u200b" + STRONG,
                                   STRONG + "\u200b", Name(STRONG), None],
                         ids=["plain", "case", "inner-space", "plus", "leading-zwsp", "trailing-zwsp", "subclass",
                              "none"])
def test_each_route_the_rule_allows_is_stored_as_given(value):
    built = task(0.0, value)
    assert built.shadow_route is value


@pytest.mark.parametrize("value", [" " + STRONG, STRONG + " ", " "], ids=["leading", "trailing", "space"])
def test_load_tasks_passes_the_refusal_on(tmp_path, value):
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": [{"name": "judge", "bar": 0.7, "shadow_rate": 0.5,
                                           "shadow_route": value}]}), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    assert str(caught.value) == f"{path}: task 'judge': " + TW + repr(value) + PAD  # from v1.1135 (row TASK3): the file first


def test_load_tasks_reads_a_route_in_form(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": [{"name": "judge", "bar": 0.7, "shadow_rate": 0.5,
                                           "shadow_route": STRONG}]}), encoding="utf-8")
    assert load_tasks(path)["judge"].shadow_route == STRONG


# --- the router ----------------------------------------------------------------------------------------------------

def test_the_probe_router_on_a_registry_route_is_built_and_its_call_shadowed():
    router = Router(REG, {"judge": task(1.0, STRONG)}, stats())
    assert router.select("judge").primary == CHEAP
    monitor, prov = Monitor(), provider()
    result = Executor(router, prov, monitor=monitor, random=lambda: 0.0).call("judge", MESSAGES)
    assert result.model == CHEAP
    assert [(rec["model"], rec["shadow"]) for rec in monitor.records] == [(CHEAP, False), (STRONG, True)]


@pytest.mark.parametrize("rate", [0.5, 1.0])
@pytest.mark.parametrize("route", ["fiction/missing", "fiction/a+b", CHEAP + "+" + STRONG, "Fiction/Strong",
                                   STRONG + "\u200b", "fiction/my model"],
                         ids=["unknown", "plus", "pair", "case", "zwsp", "inner-space"])
def test_a_router_refuses_a_route_its_registry_lacks_when_it_is_built(route, rate):
    with pytest.raises(ValueError) as caught:
        Router(REG, {"judge": task(rate, route)}, stats())
    assert str(caught.value) == "task 'judge': shadow_route " + repr(route) + RW


def test_a_router_refuses_a_cascade_id_as_the_shadow_route():
    assert built_refused(CASCADE.id, cascades=(CASCADE,)) == "task 'judge': shadow_route " + repr(CASCADE.id) + RW


def test_a_router_refuses_a_procedure_id_as_the_shadow_route():
    proc = Procedure("poll", "v1", lambda value, call: ProcedureResult("x"), max_model_calls=1, max_tool_calls=0,
                     model=CHEAP)
    assert built_refused(proc.id) == "task 'judge': shadow_route " + repr(proc.id) + RW


def test_the_probe_router_on_an_unknown_route_is_refused_before_any_executor():
    with pytest.raises(ValueError) as caught:
        Router(REG, {"judge": task(1.0, "fiction/missing")}, stats())
    assert str(caught.value) == "task 'judge': shadow_route 'fiction/missing' is not a registry model"


def test_the_check_follows_each_entrys_key_check_and_comes_before_the_stats_and_priors_checks():
    bad = task(1.0, "fiction/missing")
    with pytest.raises(ValueError) as caught:
        Router(REG, {"judge": bad}, "no stats", priors="no priors")
    assert str(caught.value) == "task 'judge': shadow_route 'fiction/missing' is not a registry model"
    with pytest.raises(ValueError, match="^registry must be a Registry, got str$"):
        Router("no registry", {"judge": bad}, stats())
    with pytest.raises(ValueError, match="^tasks key 'other' is not its task's name 'judge'$"):
        Router(REG, {"other": bad}, stats())
    with pytest.raises(ValueError, match="^tasks key 'x' is not its task's name 'draft'$"):
        Router(REG, {"x": Task(name="draft", bar=0.7), "judge": bad}, stats())
    with pytest.raises(ValueError) as caught:
        Router(REG, {"judge": bad, "x": Task(name="draft", bar=0.7)}, stats())
    assert str(caught.value) == "task 'judge': shadow_route 'fiction/missing' is not a registry model"
    with pytest.raises(ValueError) as caught:
        Router(REG, {"judge": bad, "draft": task(0.5, "fiction/gone", name="draft")}, stats())
    assert str(caught.value) == "task 'judge': shadow_route 'fiction/missing' is not a registry model"


@pytest.mark.parametrize("route", ["fiction/missing", CASCADE.id], ids=["unknown", "cascade"])
def test_a_task_whose_shadow_is_off_builds_on_a_route_the_registry_lacks(route):
    router = Router(REG, {"judge": task(0.0, route)}, stats())
    monitor, prov = Monitor(), provider()
    result = Executor(router, prov, monitor=monitor, random=never).call("judge", MESSAGES)
    assert result.model == CHEAP and [rec["model"] for rec in monitor.records] == [CHEAP]


def test_call_keeps_its_check_for_a_task_added_after_the_build():
    tasks = {"judge": task(1.0, STRONG)}
    router = Router(REG, tasks, stats())
    tasks["judge"] = task(1.0, "fiction/missing")
    monitor, prov = Monitor(), provider()
    with pytest.raises(ValueError) as caught:
        Executor(router, prov, monitor=monitor, random=never).call("judge", MESSAGES)
    assert str(caught.value) == "task 'judge': shadow_route 'fiction/missing' is not a registry model"
    assert prov.calls == [] and monitor.records == []


def test_decide_delegation_builds_its_sub_routers_on_a_router_with_a_shadow_route():
    router = Router(REG, {"judge": task(1.0, STRONG)}, stats())
    decision = router.decide_delegation("judge", STRONG, context_tokens=100, brief_tokens=10, result_tokens=10)
    assert decision.route is not None and decision.route.primary == CHEAP


def test_decide_delegation_raises_the_refusal_on_a_task_added_after_the_build():
    tasks = {"judge": task(1.0, STRONG)}
    router = Router(REG, tasks, stats())
    tasks["judge"] = task(1.0, "fiction/missing")
    with pytest.raises(ValueError) as caught:
        router.decide_delegation("judge", STRONG, context_tokens=100, brief_tokens=10, result_tokens=10)
    assert str(caught.value) == "task 'judge': shadow_route 'fiction/missing' is not a registry model"


# --- commands and packaged files -------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    return out


def _demo_tasks(demo, tmp_path, **fields):
    raw = json.loads((demo / "tasks.json").read_text(encoding="utf-8"))
    assert [t["name"] for t in raw["tasks"]] == [DEMO_TASK]
    raw["tasks"][0].update(fields)
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


def _select(demo, tasks):
    return run(["select", DEMO_TASK, "--flavor", "cost_effective", "--registry", str(demo / "models.json"),
                "--tasks", str(tasks), "--stats", str(demo / "stats.json"), "--json"])


def _demo_model(demo):
    return json.loads((demo / "models.json").read_text(encoding="utf-8"))["models"][0]["id"]


def test_select_exits_2_on_a_padded_route(demo, tmp_path):
    route = " " + _demo_model(demo)
    path = _demo_tasks(demo, tmp_path, shadow_rate=0.5, shadow_route=route)
    code, out, err = _select(demo, path)
    assert code == 2 and out == "" and err == f"error: {path}: task {DEMO_TASK!r}: " + TW + repr(route) + PAD + "\n"  # from v1.1135 (row TASK3): the file first


def test_select_exits_2_on_a_route_the_registry_lacks(demo, tmp_path):
    code, out, err = _select(demo, _demo_tasks(demo, tmp_path, shadow_rate=0.5, shadow_route="demo/missing"))
    assert code == 2 and out == "" and err == f"error: task {DEMO_TASK!r}: shadow_route 'demo/missing'" + RW + "\n"


def test_select_routes_a_task_whose_shadow_is_off_or_on_a_registry_route(demo, tmp_path):
    for fields in ({"shadow_rate": 0.0, "shadow_route": "demo/missing"},
                   {"shadow_rate": 0.5, "shadow_route": _demo_model(demo)}):
        code, out, err = _select(demo, _demo_tasks(demo, tmp_path, **fields))
        assert code == 0 and err == "" and json.loads(out)["primary"]


def test_every_packaged_task_and_the_demos_have_no_shadow_route(demo):
    data = Path(model_routing.__file__).with_name("data")
    tasks = load_tasks(data / "example_tasks.json")
    assert len(tasks) == 8
    assert all(t.shadow_route is None and t.shadow_rate == 0.0 for t in tasks.values())
    assert all(t.shadow_route is None for t in load_tasks(demo / "tasks.json").values())


def _json_routes(value):
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "shadow_route" and isinstance(item, str):
                found.append(item)
            found += _json_routes(item)
    elif isinstance(value, list):
        for item in value:
            found += _json_routes(item)
    return found


def test_no_json_file_holds_a_padded_shadow_route():
    # a route in form is welcome in a later example file; a padded one is not. The tree is walked, not
    # `git ls-files`, since gates.py runs the suite on an export with no .git
    skip = {"build", "dist", "loop", "node_modules"}
    for path in sorted(ROOT.rglob("*.json")):
        parts = path.relative_to(ROOT).parts
        if any(p.startswith(".") or p in skip or p.endswith(".egg-info") for p in parts):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if '"shadow_route"' not in text:
            continue
        assert not [v for v in _json_routes(json.loads(text)) if v != v.strip()], path


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


# --- the code ------------------------------------------------------------------------------------------------------

def test_the_checks_are_in_their_places_and_the_docstrings_name_the_rule():
    post = inspect.getsource(Task.__post_init__)
    # review iter-1111 should-fix 1: v1.607's type check, then the strip check, then max_p95_ms's, by their code
    assert "DESIGN 4.2 v1.1123" in post and post.index("or not self.shadow_route):") < post.index(
        "self.shadow_route != self.shadow_route.strip()") < post.index("max_p95_ms must be None")
    check = inspect.getsource(router_module._check_router)
    assert "4.2 v1.1123" in router_module._check_router.__doc__
    assert check.index("is not its task's name") < check.index(  # review iter-1111 nit 2: the raise itself; v1.1183
        'raise ValueError(f"task {_shown(task.name)}: shadow_route {_shown(task.shadow_route)} is not a registry '
        'model")') \
        < check.index("stats must be a Stats")
    assert "From v1.1123 ``shadow_route`` has no white space at either end" in " ".join(Task.__doc__.split())
    assert "4.2 v1.1123" in Router.__doc__ and "shadow_route" in Router.__doc__
    shadow = inspect.getsource(executor_module.Executor._shadow_route)
    assert "a registry model" in shadow and "4.2 v1.1123" in shadow  # 7 v1.607's check, its words kept


# --- the spec -----------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith(
        "- v1.1123 a shadow route in a route's form, checked against the registry when a router is built (row SHADOW1, ")]
    return lines, at


def test_the_block_follows_v1_1118s_block():
    # named test_the_block_follows_v1_1118s_block_and_ends_4_2 until v1.1126 (row PRIOR1), whose block follows it
    lines, at = _block()
    k = at - 1
    while lines[k].startswith("  - "):
        k -= 1
    assert lines[k].startswith("- v1.1118 the last slice readers in a slice name's form (row SLICE4, ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Router", "Calls", "Messages", "Commands", "No major version", "Unchanged",
                    "Restated in place", "Code", "Tests (tests/test_shadow_route_v1_1123.py)"]
    assert lines[k].startswith("- v1.1126 a task's prior category in a task name's form, ")  # from v1.1126 (row PRIOR1)
    assert lines.index("### 4.2 Task (`tasks.py`)") < at
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    text = "\n".join(lines[at:at + 11])
    padded = "task 'judge': " + TW + "' fiction/strong'" + PAD
    unknown = "task 'judge': shadow_route 'fiction/missing'" + RW
    for words in (padded, unknown, "ValueError: task 'judge': shadow_route ' fiction/strong'" + RW,
                  "task <name repr>: " + TW + "<route repr>" + PAD, "task <name repr>: shadow_route <route repr>" + RW,
                  'Task(name="judge", bar=0.7, shadow_route=" fiction/strong")', '"fiction/my model"', '"fiction/a+b"',
                  "shadow_route not in registry", 'select("judge")', "error:"):
        assert "`" + words + "`" in text, words
    for words in ("row REG2", "row TASK3", "keeps its 93 names", "U+200B", "exit 2", "7 v1.678", "8.3 v1.621",
                  "5.2 v1.670", "4.2 v1.1099's Taken item", "A later change", "no committed JSON file holds one"):
        assert words in text, words
    assert refused(" " + STRONG) == padded
    with pytest.raises(ValueError) as caught:
        Router(REG, {"judge": task(1.0, "fiction/missing")}, stats())
    assert str(caught.value) == unknown


R23 = "(4.2 v1.1123; " + MARK + ")"


@pytest.mark.parametrize("prefix,words", [
    ("- v1.607 shadow fields (row CANARY1a): ",
     "since a task holds no registry. From v1.1123 a `shadow_route` with white space at either end is refused too, "
     "and a `Router` refuses, when it is built, a task whose `shadow_rate` is above 0 and whose `shadow_route` its "
     "registry lacks " + R23 + ". `load_tasks` reads them"),
    ("  - Checks, each a `ValueError` raised in `Router.__init__` before any attribute is set, in argument order: ",
     "as `drift_check` gives it. From v1.1123 each entry, right after its key check, is refused too when its task's "
     "`shadow_rate` is above 0 and its `shadow_route` is not None and not a registry model, `task <name repr>: "
     "shadow_route <route repr> is not a registry model`, 7 v1.607's words " + R23 + "."),
    ("  - Checks, in `.call` after `select` returns and before any provider call or record, only when the task's ",
     "and runs as in v1.606. From v1.1123 a `Router` refuses such a route when it is built (4.2 v1.1123), so `.call` "
     "meets one only on a task added to the router's mapping after the build (5.2 v1.1082) (" + MARK + ")."),
], ids=["4.2", "5.2", "7"])
def test_the_sentences_are_restated_in_place(prefix, words):
    [line] = [x for x in _lines() if x.startswith(prefix)]
    assert line.count(words) == 1
    if prefix.startswith("  - "):
        assert line.endswith(words)


def test_the_mark_is_in_the_three_restated_sentences_and_the_blocks_restated_item_alone():
    lines, at = _block()
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 4
    assert "\n".join(lines[at:at + 11]).count(MARK) == 1


LINE = ("- v1.1123 (2026-12-25): spec, code and tests (4.2, 5.2, 7, row SHADOW1, SCOUT iter 1110 probe). A task's "
        "`shadow_route` with white space at either end is refused, and a `Router` refuses, when it is built, a task "
        "whose `shadow_rate` is above 0 and whose `shadow_route` its registry lacks, naming the task and the route, so "
        "a padded or unknown shadow route no longer ends every `.call` of its task. No results file changes.")
CLAUSE = ("v1.1123, spec, code and tests: a task's `shadow_route` is refused when it has white space at either end, "
          "and a `Router` refuses, when it is built, a task whose shadow is on and whose route its registry lacks, "
          "naming the task and the route, so a slip in a shadow route no longer ends every `.call` of its task "
          "(row SHADOW1)")


def test_the_changelog_holds_v1_1123_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1123_and_the_status_line_leads_with_it until v1.1124 (row WF1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1123_and_its_clause_comes_second_in_the_status_line until v1.1127 (row CASC1),
    # whose clause made v1.1123's the line's last, and
    # test_the_changelog_holds_v1_1123_and_its_clause_ends_the_status_line until v1.1128 (row SCOPE3),
    # whose clause pushed v1.1123's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-82] == LINE
    assert line[-83].startswith("- v1.1122 (2026-12-25): ")
    assert line[-81].startswith("- v1.1124 (2026-12-25): ")  # from v1.1124 (row WF1)
    assert line[-80].startswith("- v1.1125 (2026-12-25): ")  # from v1.1125 (row PRIOR2)
    assert line[-79].startswith("- v1.1126 (2026-12-26): ")  # from v1.1126 (row PRIOR1)
    assert line[-78].startswith("- v1.1127 (2026-12-26): ")  # from v1.1127 (row CASC1)
    assert line[-77].startswith("- v1.1128 (2026-12-26): ")  # from v1.1128 (row SCOPE3)
    assert line[-76].startswith("- v1.1129 (2026-12-26): ")  # from v1.1129 (row CI38d)
    assert line[-75].startswith("- v1.1130 (2026-12-26): ")  # from v1.1130 (row CI38e)
    assert line[-74].startswith("- v1.1131 (2026-12-26): ")  # from v1.1131 (row BUD3)
    assert line[-73].startswith("- v1.1132 (2026-12-26): ")  # from v1.1132 (row STKEY2)
    assert line[-72].startswith("- v1.1133 (2026-12-26): ")  # from v1.1133 (row STKEY3)
    assert line[-71].startswith("- v1.1134 (2026-12-26): ")  # from v1.1134 (row BUD4)
    assert line[-70].startswith("- v1.1135 (2026-12-26): ")  # from v1.1135 (row TASK3)
    assert line[-69].startswith("- v1.1136 (2026-12-26): ")  # from v1.1136 (row TASK4)
    assert line[-68].startswith("- v1.1137 (2026-12-26): ")  # from v1.1137 (row JSON6)
    assert line[-67].startswith("- v1.1138 (2026-12-26): ")  # from v1.1138 (row BUDF1)
    assert line[-66].startswith("- v1.1139 (2026-12-26): ")  # from v1.1139 (row ITEMS1)
    assert line[-65].startswith("- v1.1140 (2026-12-26): ")  # from v1.1140 (row REPBY1)
    assert line[-64].startswith("- v1.1141 (2026-12-26): ")  # from v1.1141 (row CI38f)
    assert line[-63].startswith("- v1.1142 (2026-12-26): ")  # from v1.1142 (row CI38g)
    assert line[-62].startswith("- v1.1143 (2026-12-27): ")  # from v1.1143 (row OUTC1)
    assert line[-61].startswith("- v1.1144 (2026-12-27): ")  # from v1.1144 (row EST1)
    assert line[-60].startswith("- v1.1145 (2026-12-27): ")  # from v1.1145 (row EST1a)
    assert line[-59].startswith("- v1.1146 (2026-12-27): ")  # from v1.1146 (row SPLIT1)
    assert line[-58].startswith("- v1.1147 (2026-12-27): ")  # from v1.1147 (row CI38h)
    assert line[-57].startswith("- v1.1148 (2026-12-27): ")  # from v1.1148 (row CI38i)
    assert line[-56].startswith("- v1.1149 (2026-12-27): ")  # from v1.1149 (row SPLIT1a)
    assert line[-55].startswith("- v1.1150 (2026-12-27): ")  # from v1.1150 (row TASK5)
    assert line[-54].startswith("- v1.1151 (2026-12-28): ")  # from v1.1151 (row TASK5a)
    assert line[-53].startswith("- v1.1152 (2026-12-29): ")  # from v1.1152 (row RW2)
    assert line[-52].startswith("- v1.1153 (2026-12-29): ")  # from v1.1153 (row RW2a)
    assert line[-51].startswith("- v1.1154 (2026-12-29): ")  # from v1.1154 (row RW2b)
    assert line[-50].startswith("- v1.1155 (2026-12-29): ")  # from v1.1155 (row TIER1)
    assert line[-49].startswith("- v1.1156 (2026-12-29): ")  # from v1.1156 (row TASKTOK1)
    assert line[-48].startswith("- v1.1157 (2026-12-29): ")  # from v1.1157 (row DELEV1)
    assert line[-47].startswith("- v1.1158 (2026-12-29): ")  # from v1.1158 (row WIL1)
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
    assert sum(x.startswith("- v1.1123 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row WF1); v1.1123, " not in status and CLAUSE not in status  # from v1.1128 (row SCOPE3), whose clause pushed v1.1123's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SLICE4)" not in status and "; v1.1118, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1119, " not in status and "(row SCOPE2)" not in status  # from v1.1124 (row WF1)
    assert "; v1.1120, " not in status and "(row HEALTH4)" not in status  # from v1.1125 (row PRIOR2)
    assert "; v1.1121, " not in status and "(row FAM1b)" not in status  # from v1.1126 (row PRIOR1)
    assert "; v1.1122, " not in status and "(row POL3)" not in status  # from v1.1127 (row CASC1)
    assert "; v1.1123, " not in status and "(row SHADOW1)" not in status  # from v1.1128 (row SCOPE3)
    assert "; v1.1124, " not in status and "(row WF1)" not in status  # from v1.1129 (row CI38d)
    assert "; v1.1125, " not in status and "(row PRIOR2)" not in status  # from v1.1130 (row CI38e)
    assert "; v1.1126, " not in status and "(row PRIOR1)" not in status  # from v1.1131 (row BUD3)
    assert "; v1.1127, " not in status and "(row CASC1)" not in status  # from v1.1132 (row STKEY2)
    assert "; v1.1128, " not in status and "(row SCOPE3)" not in status  # from v1.1133 (row STKEY3)
    assert "; v1.1129, " not in status and "(row CI38d)" not in status  # from v1.1134 (row BUD4)
    assert "; v1.1130, " not in status and "(row CI38e)" not in status  # from v1.1135 (row TASK3)
    assert "; v1.1131, " not in status and "(row BUD3)" not in status  # from v1.1136 (row TASK4)
    assert "; v1.1132, " not in status and "(row STKEY2)" not in status  # from v1.1137 (row JSON6)
    assert "; v1.1133, " not in status and "(row STKEY3)" not in status  # from v1.1138 (row BUDF1)
    assert "; v1.1134, " not in status and "(row BUD4)" not in status  # from v1.1139 (row ITEMS1)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
    assert "; v1.1140, " not in status and "(row REPBY1)" not in status  # from v1.1145 (row EST1a)
    assert "; v1.1141, " not in status and "(row CI38f)" not in status  # from v1.1146 (row SPLIT1)
    assert "; v1.1142, " not in status and "(row CI38g)" not in status  # from v1.1147 (row CI38h)
    assert "; v1.1143, " not in status and "(row OUTC1)" not in status  # from v1.1148 (row CI38i)
    assert "; v1.1144, " not in status and "(row EST1)" not in status  # from v1.1149 (row SPLIT1a)
    assert "; v1.1145, " not in status and "(row EST1a)" not in status  # from v1.1150 (row TASK5)
    assert "; v1.1146, " not in status and "(row SPLIT1)" not in status  # from v1.1151 (row TASK5a)
    assert "; v1.1147, " not in status and "(row CI38h)" not in status  # from v1.1152 (row RW2)
    assert "; v1.1148, " not in status and "(row CI38i)" not in status  # from v1.1153 (row RW2a)
    assert "; v1.1149, " not in status and "(row SPLIT1a)" not in status  # from v1.1154 (row RW2b)
    assert "; v1.1150, " not in status and "(row TASK5)" not in status  # from v1.1155 (row TIER1)
    assert "; v1.1151, " not in status and "(row TASK5a)" not in status  # from v1.1156 (row TASKTOK1)
    assert "; v1.1152, " not in status and "(row RW2)" not in status  # from v1.1157 (row DELEV1)
    assert "; v1.1153, " not in status and "(row RW2a)" not in status  # from v1.1158 (row WIL1)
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
