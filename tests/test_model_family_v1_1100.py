"""DESIGN 4.1 v1.1100 (row FAM1, SCOUT iter 1080 probe; 4.1 v1.582, 4.2 v1.1099, 5.2 rules 2 and 4): a model's
`family` is a non-empty string with no white space at either end, refused naming the model when `Model` is built and
naming the file and the row when a registry file loads, so `"family": null` is no longer the family `'None'` every
such row shares and `"small "` no longer passes the generator and exclusion rules beside `small`. A task's
`exclude_families` item with white space at either end is refused in v1.1099's words. Case is not folded. Committed
ahead of the code (v1.1100 red commit).
"""

import contextlib
import dataclasses
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, Registry, Router, Stats, Task
from model_routing import registry as registry_module
from model_routing import tasks as tasks_module
from model_routing.cli import main
from model_routing.demo import run_demo
from model_routing.tasks import load_tasks

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WORDS = "family must be a non-empty string with no white space at either end, got "
TASK_WORDS = "exclude_families must be an iterable of non-empty strings, not a str or bytes, got "
PADDED = ", with white space at either end"
MARK = "(restated at v1.1100, row FAM1)"
GEN, JUDGE, OTHER = "vendora/gen", "vendorb/judge", "vendora/other"
DEMO_TASK = "demo_faithfulness_judge"


class Name(str):
    pass


BAD = [5, 5.0, None, True, False, "", " ", "\t", "small ", " small", " small ", "\tsmall", "small\n", "\u00a0small",
       b"small", ["small"], ("small",)]
BAD_IDS = ["int", "float", "None", "true", "false", "empty", "space", "tab", "trailing", "leading", "both",
           "leading-tab", "trailing-newline", "leading-nbsp", "bytes", "list", "tuple"]
BAD_JSON = [5, 5.5, None, True, "", "  ", " small ", "small ", "\tsmall", ["small"], {"small": 1}]
BAD_JSON_IDS = ["number", "float", "null", "true", "empty", "spaces", "both", "trailing", "leading-tab", "array",
                "object"]
GOOD = ["small", "Small", "big model", "z-ai", "a.b_c", "\u00e9t\u00e9", "x",
        "\u200bsmall", "small\ufeff"]  # review iter-1082 nit 4: str.strip() keeps these, so they are taken


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def model(family, model_id="v/a", **extra):
    fields = dict(id=model_id, family=family, price_in=1.0, price_out=2.0, context_window=8000)
    fields.update(extra)
    return Model(**fields)


def row(model_id, family=..., **extra):
    out = {"id": model_id, "price_in": 1.0, "price_out": 2.0, "context_window": 8000}
    if family is not ...:
        out["family"] = family
    out.update(extra)
    return out


def write(tmp_path, rows, name="models.json"):
    path = tmp_path / name
    path.write_text(json.dumps({"models": rows}), encoding="utf-8")
    return path


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    return out


def select(demo, registry, tasks=None):
    return run(["select", DEMO_TASK, "--flavor", "cost_effective", "--registry", str(registry),
                "--tasks", str(tasks or demo / "tasks.json"), "--stats", str(demo / "stats.json"), "--json"])


def _stats():
    stats = Stats()
    stats.add("judge", JUDGE, 95, 100)
    stats.add("judge", OTHER, 90, 100)
    return stats


def _task(**extra):
    return Task(name="judge", bar=0.7, min_samples=10, independent_of_generator=True, **extra)


# --- refused when a model is built ------------------------------------------------------------------------------

@pytest.mark.parametrize("value", BAD, ids=BAD_IDS)
def test_model_refuses_the_family_naming_the_model_and_the_value(value):
    with pytest.raises(ValueError) as caught:
        model(value)
    assert str(caught.value) == "model 'v/a': " + WORDS + repr(value)


def test_a_variant_built_by_replace_is_checked_too():
    base = model("small")
    with pytest.raises(ValueError) as caught:
        dataclasses.replace(base, family=" small")
    assert str(caught.value) == "model 'v/a': " + WORDS + "' small'"


# --- refused when a registry file loads ------------------------------------------------------------------------

@pytest.mark.parametrize("value", BAD_JSON, ids=BAD_JSON_IDS)
def test_load_refuses_the_row_naming_the_file_the_row_and_the_model(tmp_path, value):
    path = write(tmp_path, [row("v/a", "small"), row("v/b", value)])
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    bad = row("v/b", value)
    assert str(caught.value) == f"{path}: invalid model row {bad!r}: model 'v/b': " + WORDS + repr(value)


def test_a_null_family_is_no_longer_the_string_none(tmp_path):
    # the probe: two rows of family null loaded as one family 'None'
    path = write(tmp_path, [row(GEN, None), row(JUDGE, None), row(OTHER, "other")])
    with pytest.raises(ValueError, match=r"invalid model row .*'id': 'vendora/gen'.*: model 'vendora/gen': family "
                                         r"must be a non-empty string with no white space at either end, got None$"):
        Registry.load(path)


@pytest.mark.parametrize("value", [None, 5, " small"], ids=["null", "number", "padded"])
def test_select_exits_2_with_one_error_line_naming_the_file_and_the_model(demo, tmp_path, value):
    raw = json.loads((demo / "models.json").read_text(encoding="utf-8"))
    first = raw["models"][0]
    assert isinstance(first["family"], str) and first["family"] == first["family"].strip()
    first["family"] = value
    path = tmp_path / "models.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    code, out, err = select(demo, path)
    assert code == 2 and out == ""
    assert err.startswith("error: ") and err.endswith("\n") and err.count("\n") == 1
    assert str(path) in err
    assert err.rstrip("\n").endswith(f": model {first['id']!r}: " + WORDS + repr(value))


def test_the_demo_files_still_select(demo):
    code, out, err = select(demo, demo / "models.json")
    assert code == 0 and err == "" and json.loads(out)["primary"]


# --- taken ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", GOOD)
def test_the_values_the_rule_allows_are_kept_as_given(value):
    assert model(value).family is value


def test_a_str_subclass_is_taken_as_given():
    value = Name("small")
    assert model(value).family is value


def test_case_is_not_folded():
    small, big = model("small", "v/a"), model("Small", "v/b")
    assert small.family != big.family
    registry = Registry([model("small", GEN), model("Small", JUDGE), model("other", OTHER)])
    decision = Router(registry, {"judge": _task()}, _stats()).select("judge", generator_model=GEN)
    reasons = {c.model_id: c.reason for c in decision.candidates}
    assert reasons[JUDGE] == "passes" and decision.primary == JUDGE


@pytest.mark.parametrize("stated", [..., None], ids=["absent", "null"])
def test_a_fine_tune_row_still_takes_its_base_rows_family(tmp_path, stated):
    path = write(tmp_path, [row("acme/ft", stated, base_model="v/base"), row("v/base", "small")])
    registry = Registry.load(path)
    assert registry.get("acme/ft").family == "small" and registry.get("v/base").family == "small"


def test_a_fine_tune_row_whose_base_row_is_padded_is_refused_naming_the_fine_tune(tmp_path):
    path = write(tmp_path, [row("acme/ft", base_model="v/base"), row("v/base", "small ")])
    with pytest.raises(ValueError, match=r": model 'acme/ft': family must be .* got 'small '$"):
        Registry.load(path)


def test_an_absent_family_is_still_a_key_error_named_by_the_row(tmp_path):
    path = write(tmp_path, [row("v/a")])
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value) == f"{path}: invalid model row {row('v/a')!r}: 'family'"


def test_the_committed_registry_files_still_load():
    for path in [ROOT / "model_routing" / "data" / "models.json", ROOT / "tests" / "pinned_models.json",
                 *sorted(ROOT.glob("evidence/*/registry.json"))]:
        for m in Registry.load(path).models:
            assert isinstance(m.family, str) and m.family and m.family == m.family.strip(), (path, m.id)


# --- order ------------------------------------------------------------------------------------------------------

def test_the_check_comes_after_context_window_and_before_pricing_basis():
    with pytest.raises(ValueError, match="^price_in must be "):
        model(" small", price_in=float("nan"))
    with pytest.raises(ValueError, match="^price_out must be "):
        model(None, price_out=-1)
    with pytest.raises(ValueError, match="^context_window must be "):
        model(5, context_window=0)
    with pytest.raises(ValueError, match="^model 'v/a': family must be "):
        model(" small", pricing_basis="nope")
    with pytest.raises(ValueError, match="^model 'v/a': family must be "):
        model("", base_model="")


# --- the probe's routes -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("judge", ["small ", " small "], ids=["trailing", "both"])
def test_the_probe_padded_judge_no_longer_builds_or_loads(tmp_path, judge):
    with pytest.raises(ValueError, match="^model 'vendorb/judge': family must be "):
        Registry([model("small", GEN), model(judge, JUDGE), model("other", OTHER)])
    path = write(tmp_path, [row(GEN, "small"), row(JUDGE, judge), row(OTHER, "other")])
    with pytest.raises(ValueError, match=": model 'vendorb/judge': family must be "):
        Registry.load(path)


@pytest.mark.parametrize("exclude", [(), ("small",)], ids=["generator", "excluded"])
def test_the_control_still_rules_out_the_judge_of_the_generators_family(exclude):
    registry = Registry([model("small", GEN), model("small", JUDGE), model("other", OTHER)])
    decision = Router(registry, {"judge": _task(exclude_families=exclude)}, _stats()).select("judge",
                                                                                              generator_model=GEN)
    reasons = {c.model_id: c.reason for c in decision.candidates}
    assert decision.primary == OTHER
    assert reasons[JUDGE] == ("excluded_family" if exclude else "generator_family")


# --- a task's excluded families ---------------------------------------------------------------------------------

PADDED_ITEMS = [((" small",), "(' small',), which holds ' small'"),
                (["small "], "['small '], which holds 'small '"),
                (("big", "\tsmall"), "('big', '\\tsmall'), which holds '\\tsmall'"),
                ((" ",), "(' ',), which holds ' '")]


@pytest.mark.parametrize("value, tail", PADDED_ITEMS, ids=["leading", "trailing", "second", "space"])
def test_task_refuses_a_padded_item_in_v1_1099s_words(value, tail):
    with pytest.raises(ValueError) as caught:
        Task(name="judge", bar=0.7, exclude_families=value)
    assert str(caught.value) == "task 'judge': " + TASK_WORDS + tail + PADDED


def test_the_first_bad_item_in_order_is_named():
    with pytest.raises(ValueError) as caught:
        Task(name="judge", bar=0.7, exclude_families=("small ", ""))
    assert str(caught.value).endswith("which holds 'small '" + PADDED)
    with pytest.raises(ValueError) as caught:
        Task(name="judge", bar=0.7, exclude_families=("", "small "))
    assert str(caught.value) == "task 'judge': " + TASK_WORDS + "('', 'small '), which holds ''"


def test_load_tasks_passes_the_padded_item_refusal_on(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": [{"name": "judge", "bar": 0.7, "exclude_families": ["small "]}]}),
                    encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    assert str(caught.value).endswith("task 'judge': " + TASK_WORDS + "('small ',), which holds 'small '" + PADDED)


def test_select_refuses_a_padded_item_with_one_error_line(demo, tmp_path):
    raw = json.loads((demo / "tasks.json").read_text(encoding="utf-8"))
    assert [t["name"] for t in raw["tasks"]] == [DEMO_TASK]
    raw["tasks"][0]["exclude_families"] = [" demo"]
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    code, out, err = select(demo, demo / "models.json", path)
    assert code == 2 and out == "" and err.count("\n") == 1
    assert err.rstrip("\n").endswith(f"task {DEMO_TASK!r}: " + TASK_WORDS + "(' demo',), which holds ' demo'" + PADDED)


def test_a_str_subclass_item_is_taken_and_padded_refused():
    # review iter-1082 should-fix 1: _check_families takes a str subclass by isinstance, its strip() checked too
    task = Task(name="judge", bar=0.7, exclude_families=[Name("small")])
    assert task.exclude_families == ("small",) and type(task.exclude_families[0]) is Name
    with pytest.raises(ValueError) as caught:
        Task(name="judge", bar=0.7, exclude_families=[Name(" small")])
    assert str(caught.value) == "task 'judge': " + TASK_WORDS + "[' small'], which holds ' small'" + PADDED


def test_an_item_in_another_case_is_taken_and_matched_as_given():
    task = _task(exclude_families=("Small",))
    assert task.exclude_families == ("Small",)
    registry = Registry([model("small", GEN), model("small", JUDGE), model("other", OTHER)])
    decision = Router(registry, {"judge": task}, _stats()).select("judge")
    assert {c.model_id: c.reason for c in decision.candidates}[JUDGE] == "passes"


# --- code -------------------------------------------------------------------------------------------------------

def test_the_code_checks_family_after_context_window():
    body = inspect.getsource(Model.__post_init__)
    check = "family = self.family  # DESIGN 4.1 v1.1100"
    assert body.count(check) == 1
    assert body.index("context_window must be an int >= 1") < body.index(check) < body.index("pricing_basis must be")
    assert body.count("isinstance(family, str) and family and family == family.strip()") == 1
    load = inspect.getsource(registry_module._load_family)
    assert "str(" not in load and 'null the string "None"' not in load
    assert "DESIGN 4.1 v1.1100" in load
    families = inspect.getsource(tasks_module._check_families)
    assert "item != item.strip()" in families and "DESIGN 4.1 v1.1100" in families
    # review iter-1082 nit 1: it returns the value as stated; registry.py's annotations are strings (PEP 563)
    assert inspect.signature(registry_module._load_family).return_annotation == "object"


def test_the_docstring_names_the_rule():
    doc = " ".join(Model.__doc__.split())
    assert "``family`` is a non-empty string with no white space at either end, case kept (4.1 v1.1100)." in doc
    # review iter-1082 nit 2: the Task docstring and _check_families' name the padded-item refusal
    task_doc = " ".join(Task.__doc__.split())
    assert ("An item with white space at either end is refused, as a model's family is (DESIGN 4.1 v1.1100)."
            in task_doc)
    assert "From DESIGN 4.1 v1.1100 an item with white space at either end is refused too" in " ".join(
        tasks_module._check_families.__doc__.split())


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


# --- spec -------------------------------------------------------------------------------------------------------

def _section(start, end):
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index(start):text.index(end)]


def _block():
    lines = _section("### 4.1 ", "### 4.2 ").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1100 a model's family is a non-empty string with no "
                                                          "white space at either end (row FAM1, SCOUT iter 1080 ")]
    return lines, at


def test_the_block_follows_v1_985s_tests_item():
    # named test_the_block_ends_4_1_after_v1_985s_tests_item until v1.1119 (row SCOPE2), whose block follows it
    lines, at = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_registry_keys_v1_985.py): ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Where", "Messages", "Excluded families", "No major version", "Unchanged",
                    "Restated in place", "Code", "Tests (tests/test_model_family_v1_1100.py)"]
    assert lines[k].startswith("- v1.1119 a model's scope entry in a task name's form ")  # from v1.1119 (row SCOPE2)
    for x in lines[at:at + 1 + len(subs)]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives(tmp_path):
    lines, at = _block()
    body = "\n".join(lines[at:at + 10])
    for word in ("loaded as `'5'`, `'None'` and `'True'`", "gave `vendorb/judge` the reason `generator_family`",
                 "`model <id!r>: family must be a non-empty string with no white space at either end, got <value!r>`",
                 "`model 'v/a': family must be a non-empty string with no white space at either end, got ' small'`",
                 "followed by `, which holds <item>, with white space at either end`",
                 "`task 'judge': exclude_families must be an iterable of non-empty strings, not a str or bytes, got "
                 "(' small',), which holds ' small', with white space at either end`",
                 "right after the three checks of v1.976 and before `pricing_basis`", "Case is not folded",
                 "A `str` subclass is taken", "`<path>: invalid model row <row!r>: 'family'`", "keeps its 93 names",
                 "a family is a value the library compares, never a key it keeps counts under",
                 "such as U+200B or U+FEFF, is not refused at either end", "review iter-1082 should-fix 1",
                 "review iter-1082 nit 4", "  - No major version: 4.1 states `family: str`, so a family",
                 "the 50 `family` values of the 11 committed files", "marked restated at v1.1100, row FAM1"):
        assert body.count(word) == 1, word
    with pytest.raises(ValueError) as caught:
        model(" small")
    assert str(caught.value) == "model 'v/a': family must be a non-empty string with no white space at either end, got ' small'"
    with pytest.raises(ValueError) as caught:
        Task(name="judge", bar=0.7, exclude_families=(" small",))
    assert str(caught.value) == ("task 'judge': exclude_families must be an iterable of non-empty strings, not a str "
                                 "or bytes, got (' small',), which holds ' small', with white space at either end")
    assert MARK not in body


def test_4_2_v1_1099s_taken_item_gains_the_restated_sentence():
    lines = _section("### 4.2 ", "### 4.3 ").split("\n")
    [taken] = [x for x in lines if x.startswith("  - Taken: a family no registry model holds, since a task holds ")]
    assert taken.endswith("a plain `tuple` even for a tuple subclass, which v1.1098 kept as given (review iter-1081 "
                          "nit 2). From v1.1100 an item with white space at either end is refused, since 4.1 v1.1100 "
                          "refuses such a family " + MARK + ".")
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 1


LINE = ("- v1.1100 (2026-12-23): spec, code and tests (4.1, row FAM1, SCOUT iter 1080 probe). `Model` refuses a "
        "`family` that is no `str`, is empty or has white space at either end, with a `ValueError` naming the model and "
        "the value, and `Registry.load` passes a row's `family` as stated, so `null` is no longer the family `'None'` "
        "and `\"small \"` no longer passes rules 2 and 4 of 5.2 beside `small`; `Task` refuses such an "
        "`exclude_families` item. Case is not folded.")
CLAUSE = ("v1.1100, spec, code and tests: `Model` refuses a `family` that is no `str`, is empty or has white space at "
          "either end, naming the model and the value, and `Registry.load` such a row naming its file, so `null` is no "
          "longer the family `'None'` and `\"small \"` no longer passes the generator and exclusion rules beside "
          "`small`; `Task` refuses such an `exclude_families` item (row FAM1)")


def test_the_changelog_holds_v1_1100_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1100_and_the_status_line_leads_with_it until v1.1101 (row CAL3d),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1100_and_its_clause_comes_second_in_the_status_line until v1.1104 (row HEALTH3c),
    # whose clause made v1.1100's the line's last, and
    # test_the_changelog_holds_v1_1100_and_its_clause_ends_the_status_line until v1.1105 (row HEALTH3d),
    # whose clause pushed v1.1100's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-105] == LINE
    assert line[-106].startswith("- v1.1099 (2026-12-23): ")
    assert line[-104].startswith("- v1.1101 (2026-12-23): ")  # from v1.1101 (row CAL3d)
    assert line[-103].startswith("- v1.1102 (2026-12-23): ")  # from v1.1102 (row STKEY1a)
    assert line[-102].startswith("- v1.1103 (2026-12-24): ")  # from v1.1103 (row HEALTH3)
    assert line[-101].startswith("- v1.1104 (2026-12-24): ")  # from v1.1104 (row HEALTH3c)
    assert line[-100].startswith("- v1.1105 (2026-12-24): ")  # from v1.1105 (row HEALTH3d)
    assert line[-99].startswith("- v1.1106 (2026-12-24): ")  # from v1.1106 (row TASKN1)
    assert line[-98].startswith("- v1.1107 (2026-12-24): ")  # from v1.1107 (row CI38a)
    assert line[-97].startswith("- v1.1108 (2026-12-25): ")  # from v1.1108 (row BUD1)
    assert line[-96].startswith("- v1.1109 (2026-12-25): ")  # from v1.1109 (row BUD2)
    assert line[-95].startswith("- v1.1110 (2026-12-25): ")  # from v1.1110 (row TASKN2)
    assert line[-94].startswith("- v1.1111 (2026-12-25): ")  # from v1.1111 (row TASKN3)
    assert line[-93].startswith("- v1.1112 (2026-12-25): ")  # from v1.1112 (row TASKN2a)
    assert line[-92].startswith("- v1.1113 (2026-12-25): ")  # from v1.1113 (row HEALTH3f)
    assert line[-91].startswith("- v1.1114 (2026-12-25): ")  # from v1.1114 (row SLICE1)
    assert line[-90].startswith("- v1.1115 (2026-12-25): ")  # from v1.1115 (row SLICE2)
    assert line[-89].startswith("- v1.1116 (2026-12-25): ")  # from v1.1116 (row CI38c)
    assert line[-88].startswith("- v1.1117 (2026-12-25): ")  # from v1.1117 (row SLICE3)
    assert line[-87].startswith("- v1.1118 (2026-12-25): ")  # from v1.1118 (row SLICE4)
    assert line[-86].startswith("- v1.1119 (2026-12-25): ")  # from v1.1119 (row SCOPE2)
    assert line[-85].startswith("- v1.1120 (2026-12-25): ")  # from v1.1120 (row HEALTH4)
    assert line[-84].startswith("- v1.1121 (2026-12-25): ")  # from v1.1121 (row FAM1b)
    assert line[-83].startswith("- v1.1122 (2026-12-25): ")  # from v1.1122 (row POL3)
    assert line[-82].startswith("- v1.1123 (2026-12-25): ")  # from v1.1123 (row SHADOW1)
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
    assert sum(x.startswith("- v1.1100 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row CAL3d); v1.1100, " not in status and CLAUSE not in status  # from v1.1105 (row HEALTH3d), whose clause pushed v1.1100's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row STKEY1)" not in status and "; v1.1095, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1096, " not in status and "(row EXEC3b)" not in status  # from v1.1101 (row CAL3d)
    assert "; v1.1097, " not in status and "(row MSG1d)" not in status  # from v1.1102 (row STKEY1a)
    assert "; v1.1098, " not in status and "(row CAL3c)" not in status  # from v1.1103 (row HEALTH3)
    assert "; v1.1099, " not in status and "(row FAMEX1)" not in status  # from v1.1104 (row HEALTH3c)
    assert "; v1.1100, " not in status and "(row FAM1)" not in status  # from v1.1105 (row HEALTH3d)
    assert "; v1.1101, " not in status and "(row CAL3d)" not in status  # from v1.1106 (row TASKN1)
    assert "; v1.1102, " not in status and "(row STKEY1a)" not in status  # from v1.1107 (row CI38a)
    assert "; v1.1103, " not in status and "(row HEALTH3)" not in status  # from v1.1108 (row BUD1)
    assert "; v1.1104, " not in status and "(row HEALTH3c)" not in status  # from v1.1109 (row BUD2)
    assert "; v1.1105, " not in status and "(row HEALTH3d)" not in status  # from v1.1110 (row TASKN2)
    assert "; v1.1106, " not in status and "(row TASKN1)" not in status  # from v1.1111 (row TASKN3)
    assert "; v1.1107, " not in status and "(row CI38a)" not in status  # from v1.1112 (row TASKN2a)
    assert "; v1.1108, " not in status and "(row BUD1)" not in status  # from v1.1113 (row HEALTH3f)
    assert "; v1.1109, " not in status and "(row BUD2)" not in status  # from v1.1114 (row SLICE1)
    assert "; v1.1110, " not in status and "(row TASKN2)" not in status  # from v1.1115 (row SLICE2)
    assert "; v1.1111, " not in status and "(row TASKN3)" not in status  # from v1.1116 (row CI38c)
    assert "; v1.1112, " not in status and "(row TASKN2a)" not in status  # from v1.1117 (row SLICE3)
    assert "; v1.1113, " not in status and "(row HEALTH3f)" not in status  # from v1.1118 (row SLICE4)
    assert "; v1.1114, " not in status and "(row SLICE1)" not in status  # from v1.1119 (row SCOPE2)
    assert "; v1.1115, " not in status and "(row SLICE2)" not in status  # from v1.1120 (row HEALTH4)
    assert "; v1.1116, " not in status and "(row CI38c)" not in status  # from v1.1121 (row FAM1b)
    assert "; v1.1117, " not in status and "(row SLICE3)" not in status  # from v1.1122 (row POL3)
    assert "; v1.1118, " not in status and "(row SLICE4)" not in status  # from v1.1123 (row SHADOW1)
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
