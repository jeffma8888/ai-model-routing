"""DESIGN 4.2 v1.1126 (row PRIOR1, SCOUT iter 1110 probe; 4.2 v1.1106, 4.4 v1.1125, 5.3): a task's `prior_category` is
None or in a task name's form, a non-empty `str` whose type is `str` itself with no white space at either end, refused
naming the task when the `Task` is built and when `load_tasks` reads it, and 5.3's last cold-start refusal names a
category the router's priors lack, so a padded or misspelled category no longer gets the words a task with no category
gets. Committed ahead of the code (v1.1126 red commit).
"""

import contextlib
import inspect
import io
import json
from datetime import date
from pathlib import Path

import pytest

import model_routing
from model_routing import DATA_DIR, Model, NoModelClearsBar, Priors, Registry, Router, Stats, Task, load_tasks
from model_routing import tasks as tasks_module
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
FORM = "prior_category must be None or a non-empty string with no white space at either end, got "
LACK = "is not a priors category"
COLD = "no eligible measured or prior-scored model for task 'judge'"
MARK = "restated at v1.1126, row PRIOR1"
REG = Registry([Model(id="fiction/cheap", family="small", price_in=1.0, price_out=2.0, context_window=8000),
                Model(id="fiction/strong", family="large", price_in=10.0, price_out=20.0, context_window=8000)])
PRI = Priors({"code": {"scores": {"fiction/cheap": 0.6, "fiction/strong": 0.9}}})


class Sub(str):
    pass


class BadRepr(str):
    def __repr__(self):
        raise RuntimeError("no repr")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def task(category, **kw):
    kw.setdefault("on_no_model", "best_available")
    return Task("judge", bar=0.7, min_samples=10, prior_category=category, **kw)


def refused(category, **kw):
    with pytest.raises(ValueError) as caught:
        task(category, **kw)
    return str(caught.value)


def cold_refusal(router, *args, **kw):
    with pytest.raises(NoModelClearsBar) as caught:
        router.select("judge", *args, **kw)
    return str(caught.value)


BAD = [(" code", "' code'"), ("code ", "'code '"), (" coding", "' coding'"), ("coding ", "'coding '"), ("", "''"),
       (" ", "' '"), ("\tcode", "'\\tcode'"), ("code\n", "'code\\n'"), (5, "5"), (("code",), "('code',)"),
       (True, "True"), (b"code", "b'code'"), (0.5, "0.5")]


@pytest.mark.parametrize("on_no_model", ["best_available", "refuse"])
@pytest.mark.parametrize("value,shown", BAD, ids=[repr(v) for v, _ in BAD])
def test_each_bad_category_is_refused_naming_the_task_whatever_the_on_no_model(value, shown, on_no_model):
    assert refused(value, on_no_model=on_no_model) == f"task 'judge': {FORM}{shown}"


@pytest.mark.parametrize("value,shown", [(Sub("code"), "'code' of type Sub"), (Sub(" code"), "' code' of type Sub"),
                                         (BadRepr("code"), "a value of type BadRepr whose repr raised")])
def test_a_str_subclass_is_refused_and_named_by_its_type(value, shown):
    assert refused(value) == f"task 'judge': {FORM}{shown}"


def test_the_check_comes_after_on_no_model_and_before_timeout_s():
    with pytest.raises(ValueError, match="on_no_model must be one of"):
        Task("judge", bar=0.7, on_no_model="explode", prior_category=" code")
    with pytest.raises(ValueError, match="max_fallbacks must be an int"):
        Task("judge", bar=0.7, max_fallbacks=-1, prior_category=" code")
    assert refused(" code", timeout_s=0) == f"task 'judge': {FORM}' code'"
    assert refused(" code", failure_policy="bogus") == f"task 'judge': {FORM}' code'"


@pytest.mark.parametrize("value", [None, "code", "Code", "co de", "abstract reasoning", "\u200bcode", "c@de"])
def test_the_values_the_rule_allows_are_stored_as_given(value):
    t = task(value)
    assert t.prior_category is value


def _tasks_file(tmp_path, value):
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": [{"name": "judge", "bar": 0.7, "prior_category": value}]}), encoding="utf-8")
    return path


@pytest.mark.parametrize("value,shown", [(" code", "' code'"), ("code ", "'code '"), ("", "''"), (5, "5"),
                                         (["code"], "('code',)"), (True, "True")])
def test_load_tasks_passes_the_refusal_on(tmp_path, value, shown):
    path = _tasks_file(tmp_path, value)
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    assert str(caught.value) == f"{path}: task 'judge': {FORM}{shown}"  # from v1.1135 (row TASK3): the file first


def test_load_tasks_takes_a_category_in_form(tmp_path):
    assert load_tasks(_tasks_file(tmp_path, "code"))["judge"].prior_category == "code"
    assert load_tasks(_tasks_file(tmp_path, None))["judge"].prior_category is None


def test_the_probes_router_routes_code_on_its_prior():
    decision = Router(REG, {"judge": task("code")}, Stats(), PRI).select("judge")
    assert (decision.primary, decision.basis) == ("fiction/strong", "prior")


@pytest.mark.parametrize("value", ["coding", "Code", "co de", "\u200bcode", "c@de"])
def test_a_category_the_priors_lack_is_built_and_named_at_cold_start(value):
    router = Router(REG, {"judge": task(value)}, Stats(), PRI)   # built: the router takes it
    assert cold_refusal(router) == f"{COLD}: prior_category {value!r} {LACK}"


def test_on_a_slice_the_words_name_the_slice_first():
    router = Router(REG, {"judge": task("coding", slices={"deep": {"bar": 0.8}})}, Stats(), PRI)
    assert cold_refusal(router, slice="deep") == (
        f"no eligible measured or prior-scored model for task 'judge' slice 'deep': prior_category 'coding' {LACK}")


def test_select_pair_names_a_lacking_category_and_keeps_its_words_on_a_known_one():
    for value, words in (("coding", f"{COLD}: prior_category 'coding' {LACK}"), ("code", COLD)):
        router = Router(REG, {"judge": task(value)}, Stats(), PRI)
        with pytest.raises(NoModelClearsBar) as caught:
            router.select_pair("judge", ["fiction/cheap"], ["fiction/strong"])
        assert str(caught.value) == words


def test_the_v1_1125_words_hold_where_no_category_is_lacking():
    assert cold_refusal(Router(REG, {"judge": task("code")}, Stats(),
                               Priors({"code": {"scores": {"other/x": 0.9}}}))) == COLD
    assert cold_refusal(Router(REG, {"judge": task("code")}, Stats(), Priors({"code": {"metric": "m"}}))) == COLD
    assert cold_refusal(Router(REG, {"judge": task(None)}, Stats(), PRI)) == COLD
    assert cold_refusal(Router(REG, {"judge": task("coding")}, Stats(), None)) == COLD
    assert cold_refusal(Router(REG, {"judge": task("coding", on_no_model="refuse")}, Stats(), PRI)) == (
        "no model clears the bar 0.7 for task 'judge'")


def test_the_words_escape_a_category_str_strip_keeps():   # review iter-1114 nit 4: a literal, not the code's own repr
    router = Router(REG, {"judge": task("\u200bcode")}, Stats(), PRI)
    assert cold_refusal(router) == ("no eligible measured or prior-scored model for task 'judge': "
                                    "prior_category '\\u200bcode' is not a priors category")


class NoCategories(Priors):   # review iter-1114 should-fix 1: a subclass that holds no .categories
    def __init__(self):
        pass

    def score(self, category, model_id):
        return None


class ListCategories(NoCategories):
    categories = ["code"]


@pytest.mark.parametrize("priors", [NoCategories(), ListCategories()], ids=["none", "a list"])
def test_a_priors_subclass_whose_categories_are_no_mapping_keeps_the_v1_1125_words(priors):
    assert cold_refusal(Router(REG, {"judge": task("coding")}, Stats(), priors)) == COLD


def test_a_task_with_a_trial_routes_whatever_its_category():
    stats = Stats()
    stats.add("judge", "fiction/cheap", 5, 10)
    decision = Router(REG, {"judge": task("coding")}, stats, PRI).select("judge")
    assert (decision.primary, decision.basis) == ("fiction/cheap", "measured")


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(argv, today=date(2026, 12, 26))
    return rc, out.getvalue(), err.getvalue()


def _packaged_tasks(tmp_path, value):
    raw = json.loads((DATA_DIR / "example_tasks.json").read_text(encoding="utf-8"))
    [row] = [t for t in raw["tasks"] if t["name"] == "math_final_answer"]
    row["prior_category"] = value
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


@pytest.mark.parametrize("value", ["abstract_reasoning ", " abstract_reasoning"])
def test_select_exits_2_on_one_error_line_for_a_padded_category(tmp_path, value):
    path = _packaged_tasks(tmp_path, value)
    rc, out, err = run(["select", "math_final_answer", "--tasks", str(path), "--stats", str(tmp_path / "none.json")])
    assert (rc, out, err) == (2, "", f"error: {path}: task 'math_final_answer': {FORM}{value!r}\n")  # from v1.1135 (row TASK3): the file first


@pytest.mark.parametrize("command", [
    ["delegate", "math_final_answer", "--parent", "anthropic/claude-opus-5.5", "--context-tokens", "1000",
     "--brief-tokens", "100", "--result-tokens", "100"],
    ["select-pair", "math_final_answer", "--root", "anthropic/claude-opus-5.5", "--leaf",
     "anthropic/claude-sonnet-5.5"]], ids=["delegate", "select-pair"])
def test_other_commands_that_read_a_tasks_file_exit_2_on_one_error_line(tmp_path, command):
    # review iter-1114 should-fix 2
    path = _packaged_tasks(tmp_path, "abstract_reasoning ")
    rc, out, err = run(command + ["--tasks", str(path), "--stats", str(tmp_path / "none.json")])
    assert (rc, out, err) == (2, "", f"error: {path}: task 'math_final_answer': {FORM}'abstract_reasoning '\n")  # from v1.1135 (row TASK3): the file first


def test_select_names_a_misspelled_category_and_exits_3(tmp_path):
    path = _packaged_tasks(tmp_path, "abstract reasoning")
    rc, out, err = run(["select", "math_final_answer", "--tasks", str(path), "--stats", str(tmp_path / "none.json")])
    assert (rc, out) == (3, "")
    assert err.split("\n")[0] == ("error: no eligible measured or prior-scored model for task 'math_final_answer': "
                                  f"prior_category 'abstract reasoning' {LACK}")


def test_select_on_the_packaged_category_routes_on_its_prior(tmp_path):
    path = _packaged_tasks(tmp_path, "abstract_reasoning")
    rc, out, err = run(["select", "math_final_answer", "--tasks", str(path), "--stats", str(tmp_path / "none.json")])
    assert rc == 0 and out and "error:" not in err


def test_every_packaged_task_category_is_a_packaged_priors_category():
    tasks = load_tasks(DATA_DIR / "example_tasks.json")
    priors = Priors.load(DATA_DIR / "priors.json")
    named = [t.prior_category for t in tasks.values() if t.prior_category is not None]
    assert len(tasks) == 8 and len(named) == 6
    assert set(named) == {"code", "professional_writing", "abstract_reasoning"} <= set(priors.categories)


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def test_the_code_is_in_its_place_and_the_docstrings_name_the_rule():
    post = inspect.getsource(Task.__post_init__)
    at = post.index("_check_prior_category(self.name, self.prior_category)")
    assert post.index("on_no_model must be one of") < at < post.index("timeout_s must be a finite number")
    check = inspect.getsource(tasks_module._check_prior_category)
    assert "type(value) is str" in check and "value.strip()" in check and "_shown_slice(value)" in check
    assert "4.2 v1.1126" in " ".join(Task.__doc__.split())
    choose = inspect.getsource(Router._choose)
    assert "is not a priors category" in choose and "not in categories" in choose
    assert 'getattr(self.priors, "categories", None)' in choose and "isinstance(categories, abc.Mapping)" in choose
    assert "4.2 v1.1126" in " ".join(Router._choose.__doc__.split())


# --- the spec -------------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith(
        "- v1.1126 a task's prior category in a task name's form, and a category the priors lack named at cold start "
        "(row PRIOR1, ")]
    return lines, at


def test_the_block_follows_v1_1123s_block():
    # named test_the_block_follows_v1_1123s_block_and_ends_4_2 until v1.1127 (row CASC1), whose block follows it
    lines, at = _block()
    k = at - 1
    while lines[k].startswith("  - "):
        k -= 1
    assert lines[k].startswith("- v1.1123 a shadow route in a route's form, ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Cold start", "Messages", "Commands", "Not in this version", "No major version",
                    "Unchanged", "Restated in place", "Code", "Tests (tests/test_prior_category_v1_1126.py)"]
    assert lines[k].startswith("- v1.1127 a cascade's models in a route's form (row CASC1, ")  # from v1.1127 (row CASC1)
    assert lines.index("### 4.2 Task (`tasks.py`)") < at
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    text = "\n".join(lines[at:at + 11])
    example = f"task 'judge': {FORM}' code'"
    lacking = f"{COLD}: prior_category 'coding' {LACK}"
    for words in (f"task <name repr>: {FORM}<value shown>", example, f": prior_category <category repr> {LACK}",
                  lacking, f"NoModelClearsBar: {COLD}", "_shown_slice", "prior_category not in priors.categories",
                  "\"abstract_reasoning \"", "\"abstract reasoning\"", "\"coding\"", "error:"):
        assert "`" + words + "`" in text, words
    for words in ("exit 2", "exit 3", "row TASK3", "keeps its 93 names", "4.2 v1.1106", "4.4 v1.1125", "5.2 v1.670",
                  "U+200B", "six of the eight", "str(value)", "whatever the `on_no_model`", "should-fix 1",
                  "should-fix 2", "nit 2", "nit 3", "`getattr`", "`delegate`", "`select-pair`", "one fault of two"):
        assert words in text, words
    assert refused(" code") == example
    assert cold_refusal(Router(REG, {"judge": task("coding")}, Stats(), PRI)) == lacking


def test_the_items_are_restated_in_place():
    lines = _lines()
    assert lines.count("  - `prior_category: str | None = None` (from v1.1126 None or in a task name's form, a "
                       "category the router's priors lack named at cold start, 4.2 v1.1126; " + MARK + ")") == 1
    [line] = [x for x in lines if x.startswith("- Else (`best_available`): among eligible candidates ")]
    assert line.endswith("; if both lists are empty raise `NoModelClearsBar`, from v1.1126 naming the task's "
                         "`prior_category` when the router has priors that lack it (4.2 v1.1126; " + MARK + ")")
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 3
    lines, at = _block()
    assert "\n".join(lines[at:at + 11]).count(MARK) == 1


LINE = ("- v1.1126 (2026-12-26): spec, code and tests (4.2, 5.3, row PRIOR1, SCOUT iter 1110 probe). A task's "
        "`prior_category` is None or a non-empty `str` with no white space at either end, refused naming the task when "
        "it is built and when `load_tasks` reads it, and the cold-start refusal names a category the router's priors "
        "lack, so a padded or misspelled category no longer gets the words a task with no category gets. No results "
        "file changes.")
CLAUSE = ("v1.1126, spec, code and tests: a task's `prior_category` is refused, naming the task, when it is padded, "
          "empty or no plain `str`, and a cold-start refusal names a category the router's priors lack, so a padded or "
          "misspelled category no longer gets the words a task with no category gets (row PRIOR1)")


def test_the_changelog_holds_v1_1126_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1126_and_the_status_line_leads_with_it until v1.1127 (row CASC1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1126_and_its_clause_comes_second_in_the_status_line until v1.1130 (row CI38e),
    # whose clause made v1.1126's the line's last, and
    # test_the_changelog_holds_v1_1126_and_its_clause_ends_the_status_line until v1.1131 (row BUD3),
    # whose clause pushed v1.1126's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-79] == LINE
    assert line[-80].startswith("- v1.1125 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1126 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row CASC1); v1.1126, " not in status and CLAUSE not in status  # from v1.1131 (row BUD3), whose clause pushed v1.1126's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row FAM1b)" not in status and "; v1.1121, " not in status  # from v1.1204 (row CL1)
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
