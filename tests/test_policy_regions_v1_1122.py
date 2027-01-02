"""DESIGN 5.1 v1.1122 (row POL3, SCOUT iter 1100 probe; 4.1 v1.622, 5.1 v1.622, 5.1 v1.1121, 4.1 v1.1100): each
`regions` entry of a `Model` and a `Policy`'s `region` is a non-empty `str` with no white space at either end,
refused naming the value when the model or the policy is built, so a region padded on one side no longer matches
no entry on the other and refuses every call of a region policy, or routes it to a dearer model, in silence.
`allowed_routes` keeps v1.622's check (row REG2). Committed ahead of the code (v1.1122 red commit).
"""

import ast
import contextlib
import dataclasses
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, NoModelClearsBar, Policy, Registry, Router, Stats, Task
from model_routing import registry as registry_module
from model_routing import router as router_module
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
MW = "regions must be a tuple of non-empty strings, got "
PW = "region must be None or a non-empty string, got "
PAD = ", with white space at either end"
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
MARK = "; restated at v1.1122, row POL3"


class Name(str):
    pass


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def cheap(regions=("eu",), **extra):
    return Model(CHEAP, "small", 1.0, 2.0, 8000, regions=regions, **extra)


def strong(regions=("eu",)):
    return Model(STRONG, "big", 10.0, 20.0, 8000, regions=regions)


def model_refused(regions, **extra):
    with pytest.raises(ValueError) as caught:
        cheap(regions, **extra)
    return str(caught.value)


def policy_refused(**fields):
    with pytest.raises(ValueError) as caught:
        Policy(**fields)
    return str(caught.value)


def route(policy, cheap_regions=("eu",)):
    stats = Stats()
    for model_id in (CHEAP, STRONG):
        stats.add("judge", model_id, 95, 100)
    router = Router(Registry([cheap(cheap_regions), strong()]), {"judge": Task(name="judge", bar=0.7)}, stats)
    return router.select("judge", policy=policy)


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def rows(cheap_regions=("eu",)):
    return [{"id": CHEAP, "family": "small", "price_in": 1.0, "price_out": 2.0, "context_window": 100_000,
             "regions": list(cheap_regions)},
            {"id": STRONG, "family": "big", "price_in": 10.0, "price_out": 20.0, "context_window": 100_000,
             "regions": ["eu"]}]


@pytest.fixture
def files(tmp_path):
    (tmp_path / "models.json").write_text(json.dumps({"models": rows()}), encoding="utf-8")
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [{"name": "judge", "bar": 0.7}]}), encoding="utf-8")
    stats = Stats()
    for model_id in (CHEAP, STRONG):
        stats.add("judge", model_id, 95, 100)
    stats.save(tmp_path / "stats.json")
    return tmp_path


def select(d, policy=None, registry=None):
    args = ["select", "judge", "--registry", str(registry or d / "models.json"), "--tasks", str(d / "tasks.json"),
            "--stats", str(d / "stats.json"), "--json"]
    path = None
    if policy is not None:
        path = d / "policy.json"
        path.write_text(json.dumps(policy), encoding="utf-8")
        args += ["--policy", str(path)]
    code, out, err = run(args)
    return path, code, out, err


# --- a model's regions --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value, entry", [
    ((" eu ",), " eu "), (("eu ",), "eu "), ((" eu",), " eu"), (("eu\t",), "eu\t"), (("\neu",), "\neu"),
    ((" ",), " "), (("eu", " us"), " us"), (("eu ", " us"), "eu "), ((Name("eu "),), "eu "),
    (("eu\u3000",), "eu\u3000"),
], ids=["both-ends", "trailing", "leading", "tab", "newline", "space-alone", "second", "first-of-two", "subclass",
        "ideographic-space"])
def test_a_padded_entry_is_refused_naming_it(value, entry):
    assert model_refused(value) == MW + repr(value) + ", which holds " + repr(entry) + PAD


def test_a_copy_of_a_model_is_checked_again():
    with pytest.raises(ValueError) as caught:
        dataclasses.replace(cheap(), regions=("eu ",))
    assert str(caught.value) == MW + "('eu ',), which holds 'eu '" + PAD


@pytest.mark.parametrize("value", [["eu"], "eu", ("",), (1,), None, ("eu ", ""), ("eu ", 5), (b"eu",)],
                         ids=["list", "str", "empty", "int", "none", "empty-after-padded", "int-after-padded",
                              "bytes"])
def test_v1_622s_model_refusals_keep_their_words_and_name_no_entry(value):
    assert model_refused(value) == MW + repr(value)


@pytest.mark.parametrize("value", [(), ("eu",), ("eu west",), ("EU",), ("eu\u200b",), ("b", "a", "b"),
                                   ("us-east", "eu-west")],
                         ids=["none", "one", "inner-space", "other-case", "zero-width", "repeat", "two"])
def test_the_entries_the_rule_allows_are_stored_as_given(value):
    assert cheap(value).regions == value


def test_a_str_subclass_entry_in_form_is_taken_as_given():
    model = cheap((Name("eu"),))
    assert model.regions == ("eu",) and type(model.regions[0]) is Name


def test_the_model_check_runs_after_scope_tasks_and_before_zero_data_retention():
    with pytest.raises(ValueError, match="^model 'fiction/cheap': scope_tasks must be "):
        cheap(("eu ",), scope_tasks=(" judge",))
    assert model_refused(("eu ",), zero_data_retention=1) == MW + "('eu ',), which holds 'eu '" + PAD


def test_registry_load_refuses_a_padded_entry_naming_the_file_and_the_row(tmp_path):
    row = rows((" eu ", "us "))[0]
    path = tmp_path / "models.json"
    path.write_text(json.dumps({"models": [row]}), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value) == (f"{path}: invalid model row {row!r}: " + MW + "(' eu ', 'us '), which holds ' eu '"
                                 + PAD)


def test_registry_load_keeps_v1_622s_words_for_a_value_that_is_no_list(tmp_path):
    row = dict(rows()[0], regions="eu")
    path = tmp_path / "models.json"
    path.write_text(json.dumps({"models": [row]}), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value) == f"{path}: invalid model row {row!r}: regions must be a list of region names, got 'eu'"


# --- a policy's region --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", [" eu ", "eu ", " eu", "eu\t", "\neu", " ", Name("eu "), "eu\u3000"],
                         ids=["both-ends", "trailing", "leading", "tab", "newline", "space-alone", "subclass",
                              "ideographic-space"])
def test_a_padded_region_is_refused_naming_it(value):
    assert policy_refused(region=value) == PW + repr(value) + PAD


def test_a_copy_of_a_policy_is_checked_again():
    with pytest.raises(ValueError) as caught:
        dataclasses.replace(Policy(allowed_families=["small"]), region="eu ")
    assert str(caught.value) == PW + "'eu '" + PAD


@pytest.mark.parametrize("value", ["", 3, b"eu", ["eu"]], ids=["empty", "int", "bytes", "list"])
def test_v1_622s_policy_refusals_keep_their_words(value):
    assert policy_refused(region=value) == PW + repr(value)


@pytest.mark.parametrize("value", [None, "eu", "eu west", "EU", "eu\u200b"],
                         ids=["none", "plain", "inner-space", "other-case", "zero-width"])
def test_the_regions_the_rule_allows_are_stored_as_given(value):
    assert Policy(region=value).region == value


def test_a_str_subclass_region_in_form_is_taken_as_given():
    policy = Policy(region=Name("eu"))
    assert policy.region == "eu" and type(policy.region) is Name


def test_the_policy_check_runs_after_allowed_families_and_before_require_zdr():
    padded = "small" + " "  # built, so test_policy_families_v1_1121.py's scan of literal items finds none here
    assert policy_refused(allowed_families=[padded], region="eu ").startswith("allowed_families must be None ")
    assert policy_refused(region="eu ", require_zdr=1) == PW + "'eu '" + PAD


def test_allowed_routes_refuses_a_padded_item_from_v1_1193():
    # named test_allowed_routes_still_takes_a_padded_item until v1.1193 (row REG2), which gives a model ID its form
    # (4.1 v1.1193), so a padded route item can name no model and is refused as a padded region is
    assert policy_refused(allowed_routes=[" fiction/cheap "]) == (
        "allowed_routes must be None or a list or tuple of non-empty strings, got [' fiction/cheap '], "
        "which holds ' fiction/cheap '" + PAD)


# --- the probe's routes -------------------------------------------------------------------------------------------

def test_the_region_in_form_still_routes_the_cheap_model():
    decision = route(Policy(region="eu"))
    assert decision.primary == CHEAP
    assert {c.model_id: c.reason for c in decision.candidates} == {CHEAP: "passes", STRONG: "passes"}


def test_another_case_still_admits_no_model():
    with pytest.raises(NoModelClearsBar) as caught:
        route(Policy(region="EU"))
    assert {c.model_id: c.reason for c in caught.value.candidates} == {CHEAP: "region_unavailable",
                                                                       STRONG: "region_unavailable"}


@pytest.mark.parametrize("value", [" eu ", "eu ", " eu", "eu\t"])
def test_each_padded_probe_region_is_refused_before_any_route(value):
    # to v1.1121 each ended select in NoModelClearsBar, every candidate region_unavailable
    assert policy_refused(region=value) == PW + repr(value) + PAD


@pytest.mark.parametrize("value", [(" eu ",), ("eu ",)])
def test_each_padded_probe_entry_is_refused_before_any_route(value):
    # to v1.1121 each built and Policy(region="eu") routed fiction/strong, at ten times the price
    assert model_refused(value) == MW + repr(value) + ", which holds " + repr(value[0]) + PAD


def test_select_policy_exits_2_with_one_error_line_naming_the_file(files):
    path, code, out, err = select(files, {"region": "eu "})
    assert (code, out) == (2, "")
    assert err == f"error: {path}: " + PW + "'eu '" + PAD + "\n"


def test_select_registry_exits_2_with_one_error_line_naming_the_file(files):
    bad = files / "bad.json"
    rows_ = rows(("eu ",))
    bad.write_text(json.dumps({"models": rows_}), encoding="utf-8")
    _, code, out, err = select(files, registry=bad)
    assert (code, out) == (2, "")
    assert err == f"error: {bad}: invalid model row {rows_[0]!r}: " + MW + "('eu ',), which holds 'eu '" + PAD + "\n"


def test_select_policy_with_the_region_in_form_routes_the_cheap_model(files):
    _, code, out, err = select(files, {"region": "eu"})
    assert (code, err) == (0, "") and json.loads(out)["primary"] == CHEAP


def _python_values():
    """Every literal `regions` entry and `region` value of a keyword or key in the repo's Python files but this one.
    A later test that needs a padded value builds it (`"eu" + " "`), as this file builds its padded `allowed_families`
    item, since this scan and test_policy_families_v1_1121.py's read literals alone (review iter-1109 nit 5)."""
    found = []
    for path in sorted(ROOT.rglob("*.py")):
        parts = path.relative_to(ROOT).parts
        if any(p.startswith(".") or p in ("build", "dist", "loop") for p in parts) or path == Path(__file__):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            values = []
            if isinstance(node, ast.Call):
                values = [k.value for k in node.keywords if k.arg in ("regions", "region")]
            elif isinstance(node, ast.Dict):
                values = [v for k, v in zip(node.keys, node.values)
                          if isinstance(k, ast.Constant) and k.value in ("regions", "region")]
            for v in values:
                elts = v.elts if isinstance(v, (ast.List, ast.Tuple, ast.Set)) else [v]
                found += [(path.name, e.value) for e in elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return found


def test_no_other_python_file_holds_a_padded_region():
    values = _python_values()
    assert len(values) >= 81 and not [x for x in values if x[1] != x[1].strip()]


def _json_regions(value):
    """Every `str` under a `regions` or `region` key of a parsed JSON value, at any depth."""
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ("regions", "region"):
                found += [x for x in (item if isinstance(item, list) else [item]) if isinstance(x, str)]
            found += _json_regions(item)
    elif isinstance(value, list):
        for item in value:
            found += _json_regions(item)
    return found


def test_no_json_file_holds_a_padded_region():
    # review iter-1109 should-fix 1: a value in form is welcome in a later example file; a padded one is not.
    # The tree is walked, not `git ls-files`, since gates.py runs the suite on an export with no .git
    skip = {"build", "dist", "loop", "node_modules"}
    for path in sorted(ROOT.rglob("*.json")):
        parts = path.relative_to(ROOT).parts
        if any(p.startswith(".") or p in skip or p.endswith(".egg-info") for p in parts):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if '"region' not in text:
            continue
        values = _json_regions(json.loads(text))
        assert not [v for v in values if v != v.strip()], path


# --- the code -----------------------------------------------------------------------------------------------------

def test_the_checks_are_functions_of_their_modules_and_the_docstrings_name_the_rule():
    check = registry_module._check_regions
    assert "5.1 v1.1122" in check.__doc__ and ".strip()" in inspect.getsource(check)
    assert "_check_regions(self.regions)" in inspect.getsource(Model.__post_init__)
    assert "5.1 v1.1122" in Model.__doc__
    region = router_module._check_region  # named _region until review iter-1109 nit 1
    assert "5.1 v1.1122" in region.__doc__ and ".strip()" in inspect.getsource(region)
    assert "_check_region(self.region)" in inspect.getsource(Policy.__post_init__)
    assert region("eu") is None and region(None) is None
    assert "5.1 v1.1122" in Policy.__doc__


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93
    assert "_check_regions" not in model_routing.__all__ and "_check_region" not in model_routing.__all__


# --- the spec -----------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines)
            if x.startswith("- v1.1122 a region in a region's form on a model and on a policy (row POL3, ")]
    return lines, at


def test_the_block_follows_v1_1121s_block_in_5_1():
    lines, at = _block()
    k = at - 1
    while lines[k].startswith("  - "):
        k -= 1
    assert lines[k].startswith("- v1.1121 a policy's allowed families in a family's form (row FAM1b, ")
    assert lines.index("### 5.1 Types") < at < lines.index(
        "### 5.2 `Router(registry, tasks: Mapping[str, Task], stats: Stats, priors: Priors | None = None)`")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Where", "Messages", "Commands", "Allowed routes", "No major version", "Unchanged",
                    "Restated in place", "Code", "Tests (tests/test_policy_regions_v1_1122.py)"]
    assert lines[k].startswith("- `class NoModelClearsBar(Exception)` with attribute `.candidates`")
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    text = "\n".join(lines[at:at + 11])
    model_words = MW + "(' eu ',), which holds ' eu '" + PAD
    policy_words = PW + "' eu '" + PAD
    for words in (MW + "<value!r>, which holds <entry!r>" + PAD, PW + "<value!r>" + PAD, model_words, policy_words,
                  "<path>: invalid model row <row!r>: " + MW + "(' eu ', 'us '), which holds ' eu '" + PAD,
                  'Policy(region=" eu ")', 'Policy(region="EU")', '("eu", " us")', '"eu\\t"',
                  'Policy(allowed_routes=[" fiction/cheap "])',
                  "NoModelClearsBar: no model clears the bar 0.7 for task 'judge'", "(' eu ', 'us ')"):
        assert "`" + words + "`" in text, words
    for words in ("row REG2", "keeps its 93 names", "U+200B", "exit 3", "at ten times the price",
                  "32 literal `regions` entries and 49 literal `region` values", "the 5 empty ones"):
        assert words in text, words
    assert model_refused((" eu ",)) == model_words
    assert policy_refused(region=" eu ") == policy_words
    assert MARK not in text


R22 = "5.1 v1.1122" + MARK


@pytest.mark.parametrize("prefix,words", [
    ("- v1.622 regions and data retention (row POL1a): ",
     "anything else raises `ValueError` at construction. From v1.1122 a `regions` entry with white space at either "
     "end is refused too, naming the entry, as a policy's padded `region` is (" + R22 + "). Both are what"),
    ("- v1.622 policy (row POL1a): `@dataclass(frozen=True) class Policy`: ",
     "so `Policy()` limits nothing. From v1.1122 a `region` with white space at either end is refused too, naming "
     "it, as a model's padded `regions` entry is (" + R22 + "). Three reason codes"),
], ids=["4.1", "5.1"])
def test_the_sentences_are_restated_in_place(prefix, words):
    [line] = [x for x in _lines() if x.startswith(prefix)]
    assert line.count(words) == 1


def test_the_mark_is_in_the_two_restated_sentences_alone():
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 2


LINE = ("- v1.1122 (2026-12-25): spec, code and tests (4.1, 5.1, row POL3, SCOUT iter 1100 probe). A `Model`'s "
        "`regions` entry and a `Policy`'s `region` are refused, naming the value, when they have white space at either "
        "end, so a region padded on one side no longer refuses every call of a region policy, or routes it to a "
        "dearer model, with no word of why. `allowed_routes` keeps v1.622's check until row REG2, and no results file "
        "changes.")
CLAUSE = ("v1.1122, spec, code and tests: a `Model`'s `regions` entry and a `Policy`'s `region` are refused, naming "
          "the value, when they have white space at either end, so a region padded on one side no longer refuses "
          "every call of a region policy, or routes it to a dearer model, with no word of why (row POL3)")


def test_the_changelog_holds_v1_1122_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1122_and_the_status_line_leads_with_it until v1.1123 (row SHADOW1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1122_and_its_clause_comes_second_in_the_status_line until v1.1126 (row PRIOR1),
    # whose clause made v1.1122's the line's last, and
    # test_the_changelog_holds_v1_1122_and_its_clause_ends_the_status_line until v1.1127 (row CASC1),
    # whose clause pushed v1.1122's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-83] == LINE
    assert line[-84].startswith("- v1.1121 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1122 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SHADOW1); v1.1122, " not in status and CLAUSE not in status  # from v1.1127 (row CASC1), whose clause pushed v1.1122's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SLICE3)" not in status and "; v1.1117, " not in status  # from v1.1204 (row CL1)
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
