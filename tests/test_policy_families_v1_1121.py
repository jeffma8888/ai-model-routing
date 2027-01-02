"""DESIGN 5.1 v1.1121 (row FAM1b, review iter-1082 nits 7 and 8; 5.1 v1.622, 4.1 v1.1100, 4.2 v1.1099, 12.9 v1.21):
each `allowed_families` item of a `Policy` is in 4.1 v1.1100's form for a model's family, a non-empty `str` with no
white space at either end, refused naming the item when the policy is built, so a padded item no longer shuts its
family out of every call of the policy in silence; the AutoBench converter's `pool_registry` refuses a pool member's
padded `family` in 4.1 v1.1100's words before it writes a registry `Registry.load` would refuse. `allowed_routes`
keeps v1.622's check (rows REG2 and POL3). Committed ahead of the code (v1.1121 red commit).
"""

import ast
import contextlib
import dataclasses
import hashlib
import importlib.util
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, NoModelClearsBar, Policy, Registry, Router, Stats, Task
from model_routing import router as router_module
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CONVERTER = ROOT / "evidence" / "autobench-2026" / "convert.py"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WORDS = "allowed_families must be None or a list or tuple of non-empty strings, got "
PADDED = ", with white space at either end"
FWORDS = "family must be a non-empty string with no white space at either end, got "
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
MARK = "; restated at v1.1121, row FAM1b"  # the two restated sentences' mark, not the block's words


class Name(str):
    pass


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def refused(**fields):
    with pytest.raises(ValueError) as caught:
        Policy(**fields)
    return str(caught.value)


def router():
    stats = Stats()
    for model_id in (CHEAP, STRONG):
        stats.add("judge", model_id, 95, 100)
    registry = Registry([Model(CHEAP, "small", 1.0, 2.0, 100_000), Model(STRONG, "big", 10.0, 20.0, 100_000)])
    return Router(registry, {"judge": Task(name="judge", bar=0.7)}, stats)


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture
def files(tmp_path):
    rows = [{"id": CHEAP, "family": "small", "price_in": 1.0, "price_out": 2.0, "context_window": 100_000},
            {"id": STRONG, "family": "big", "price_in": 10.0, "price_out": 20.0, "context_window": 100_000}]
    (tmp_path / "models.json").write_text(json.dumps({"models": rows}), encoding="utf-8")
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": [{"name": "judge", "bar": 0.7}]}), encoding="utf-8")
    stats = Stats()
    for model_id in (CHEAP, STRONG):
        stats.add("judge", model_id, 95, 100)
    stats.save(tmp_path / "stats.json")
    return tmp_path


def select(d, policy):
    path = d / "policy.json"
    path.write_text(json.dumps(policy), encoding="utf-8")
    code, out, err = run(["select", "judge", "--registry", str(d / "models.json"), "--tasks", str(d / "tasks.json"),
                          "--stats", str(d / "stats.json"), "--policy", str(path), "--json"])
    return path, code, out, err


# --- the rule -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value, item", [
    (["small "], "small "), ([" small"], " small"), (["\tsmall"], "\tsmall"), (["small\n"], "small\n"),
    ([" "], " "), (("small ",), "small "), (["small", "big "], "big "), (["small ", " big"], "small "),
    ([Name("small ")], "small "), (["small \u3000"], "small \u3000"),
], ids=["trailing", "leading", "tab", "newline", "space-alone", "tuple", "second", "first-of-two", "subclass",
        "ideographic-space"])
def test_a_padded_item_is_refused_naming_it(value, item):
    assert refused(allowed_families=value) == WORDS + repr(value) + ", which holds " + repr(item) + PADDED


def test_a_copy_is_checked_again():
    with pytest.raises(ValueError) as caught:
        dataclasses.replace(Policy(region="eu"), allowed_families=["small "])
    assert str(caught.value) == WORDS + "['small '], which holds 'small '" + PADDED


@pytest.mark.parametrize("value", ["small", "small ", 5, ["small", 5], ["small ", 5], ["small ", ""], [""],
                                   {"small"}, [None], [b"small"]],
                         ids=["str", "padded-str", "int", "int-item", "int-after-padded", "empty-after-padded",
                              "empty", "set", "none-item", "bytes-item"])
def test_v1_622s_refusals_keep_their_words_and_name_no_item(value):
    assert refused(allowed_families=value) == WORDS + repr(value)


@pytest.mark.parametrize("value", [None, [], ["small"], ("small", "big"), ["big model"], ["Small"], ["small\u200b"],
                                   ["small", "small"]],
                         ids=["none", "empty", "one", "tuple", "inner-space", "other-case", "zero-width", "repeat"])
def test_the_items_the_rule_allows_are_stored_as_given(value):
    policy = Policy(allowed_families=value)
    assert policy.allowed_families == (None if value is None else tuple(value))


def test_a_str_subclass_in_form_is_taken_as_given():
    item = Name("small")
    policy = Policy(allowed_families=[item])
    assert policy.allowed_families == ("small",) and type(policy.allowed_families[0]) is Name


def test_allowed_routes_is_checked_first_and_region_after():
    assert refused(allowed_routes=5, allowed_families=["small "]).startswith("allowed_routes must be None or ")
    assert refused(allowed_families=["small "], region="") == WORDS + "['small '], which holds 'small '" + PADDED


def test_allowed_routes_refuses_a_padded_item_from_v1_1193():
    # named test_allowed_routes_still_takes_a_padded_item until v1.1193 (row REG2), which gives a model ID its form
    # (4.1 v1.1193), so a padded route item can name no model and is refused in this file's words for a family
    assert refused(allowed_routes=[" fiction/cheap "]) == (
        "allowed_routes must be None or a list or tuple of non-empty strings, got [' fiction/cheap '], "
        "which holds ' fiction/cheap '" + PADDED)
    assert router().select("judge", policy=Policy(allowed_routes=["fiction/cheap"])).primary == "fiction/cheap"


# --- the probe's routes -------------------------------------------------------------------------------------------

def test_the_item_in_form_still_routes_the_cheap_model():
    decision = router().select("judge", policy=Policy(allowed_families=["small"]))
    assert decision.primary == CHEAP
    reasons = {c.model_id: c.reason for c in decision.candidates}
    assert reasons == {CHEAP: "passes", STRONG: "policy_excluded"}


@pytest.mark.parametrize("value", [["small "], [" small"], ["small ", "big"]],
                         ids=["no-model-clears", "leading", "dearer-model"])
def test_each_padded_probe_value_is_refused_before_any_route(value):
    # to v1.1120 the first two ended select in NoModelClearsBar and the third routed fiction/strong
    assert refused(allowed_families=value).startswith(WORDS + repr(value) + ", which holds ")


def test_select_policy_exits_2_with_one_error_line_naming_the_file(files):
    path, code, out, err = select(files, {"allowed_families": ["small "]})
    assert (code, out) == (2, "")
    assert err == f"error: {path}: " + WORDS + "['small '], which holds 'small '" + PADDED + "\n"


def test_select_policy_with_the_item_in_form_routes_the_cheap_model(files):
    _, code, out, err = select(files, {"allowed_families": ["small"]})
    assert (code, err) == (0, "") and json.loads(out)["primary"] == CHEAP


def _python_items():
    """Every literal item of an `allowed_families` keyword or key in the repo's Python files but this one."""
    found = []
    for path in sorted(ROOT.rglob("*.py")):
        parts = path.relative_to(ROOT).parts
        if any(p.startswith(".") or p in ("build", "dist", "loop") for p in parts) or path == Path(__file__):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            values = []
            if isinstance(node, ast.Call):
                values = [k.value for k in node.keywords if k.arg == "allowed_families"]
            elif isinstance(node, ast.Dict):
                values = [v for k, v in zip(node.keys, node.values)
                          if isinstance(k, ast.Constant) and k.value == "allowed_families"]
            for v in values:
                if isinstance(v, (ast.List, ast.Tuple, ast.Set)):
                    found += [(path.name, e.value) for e in v.elts
                              if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return found


def test_no_other_python_file_holds_a_padded_item():
    items = _python_items()
    assert len(items) >= 64 and not [x for x in items if x[1] != x[1].strip() or not x[1]]


def test_no_committed_json_file_holds_a_policy_list():
    skip = {"build", "dist", "loop", "node_modules"}
    for path in sorted(ROOT.rglob("*.json")):
        parts = path.relative_to(ROOT).parts
        if any(p.startswith(".") or p in skip or p.endswith(".egg-info") for p in parts):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        assert '"allowed_families"' not in text and '"allowed_routes"' not in text, path


# --- the AutoBench converter --------------------------------------------------------------------------------------

def load_cv():
    spec = importlib.util.spec_from_file_location("autobench_convert_v1_1121", CONVERTER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def member(display, ident, family, price_in=1.0):
    out = {"display_id": display, "openrouter_id": ident, "input_cost_per_mtok": price_in,
           "output_cost_per_mtok": 2 * price_in, "context_window": 100_000}
    if family is not None:
        out["family"] = family
    return out


def pool(family):
    return {"members": [member("Beta-2", "acme/beta-2", "B"), member("Alpha-1", "x-ai/alpha-1", family, 3.0)]}


@pytest.mark.parametrize("family", ["A ", " A", "\tA", "A\n", " "], ids=["trailing", "leading", "tab", "newline",
                                                                       "space-alone"])
def test_pool_registry_refuses_a_padded_family_in_its_words(family):
    with pytest.raises(ValueError) as caught:
        load_cv().pool_registry(pool(family))
    assert str(caught.value) == "pool member 'Alpha-1': " + FWORDS + repr(family)


@pytest.mark.parametrize("family", [None, "", 3, True, ["A"]], ids=["missing", "empty", "int", "bool", "list"])
def test_pool_registry_refuses_every_other_bad_family_in_the_new_words(family):
    with pytest.raises(ValueError) as caught:
        load_cv().pool_registry(pool(family))
    assert str(caught.value) == "pool member 'Alpha-1': " + FWORDS + repr(family)


@pytest.mark.parametrize("family", ["A", "big model", "A\u200b"], ids=["plain", "inner-space", "zero-width"])
def test_pool_registry_writes_a_family_in_form_as_written_and_it_loads(family, tmp_path):
    registry = load_cv().pool_registry(pool(family))
    assert [(m["id"], m["family"]) for m in registry["models"]] == [("acme/beta-2", "B"), ("xai/alpha-1", family)]
    path = tmp_path / "models.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    assert Registry.load(path).get("xai/alpha-1").family == family


def test_main_with_registry_exits_2_and_writes_neither_file(tmp_path, monkeypatch, capsys):
    import test_evidence_autobench as ab  # its small matrix, questions and data folder
    cv = load_cv()
    bad = json.loads(json.dumps(ab.POOL))
    bad["members"][0]["family"] = "A "
    data = ab.write_folder(tmp_path / "data", *ab.small(), pool=bad)
    monkeypatch.setattr(cv, "fetch", lambda cache_dir=None: data)
    out, reg = tmp_path / "out.jsonl", tmp_path / "models.json"
    assert cv.main(["--out", str(out), "--registry", str(reg)]) == 2
    captured = capsys.readouterr()
    name = bad["members"][0]["display_id"]
    assert captured.out == "" and captured.err == f"error: pool member {name!r}: " + FWORDS + "'A '\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["data"]
    assert cv.main(["--out", str(out)]) == 0  # without --registry no family is read
    assert out.is_file() and not reg.exists()


def test_the_pinned_pool_holds_no_padded_family():
    cv = load_cv()
    path = cv.default_cache_dir() / "pool.json"
    if not path.is_file():
        pytest.skip("the pinned pool.json is not in the cache")
    data = path.read_bytes()
    assert (len(data), hashlib.sha256(data).hexdigest()) == cv.FILES["pool.json"]
    families = [m["family"] for m in json.loads(data)["members"]]
    assert len(families) == 20 and len(set(families)) == 14
    assert all(isinstance(f, str) and f and f == f.strip() for f in families)
    assert len(cv.pool_registry(json.loads(data))["models"]) == 20


# --- the code -----------------------------------------------------------------------------------------------------

def test_the_check_is_a_function_of_router_py_and_the_docstring_names_the_rule():
    check = router_module._families
    assert "5.1 v1.1121" in check.__doc__ and ".strip()" in inspect.getsource(check)
    assert "_names(value, \"allowed_families\")" in inspect.getsource(check)
    assert "5.1 v1.1121" in Policy.__doc__
    assert "_families(self.allowed_families)" in inspect.getsource(Policy.__post_init__)
    source = inspect.getsource(load_cv().pool_registry)
    assert "family.strip()" in source and "with no white space at either end" in source


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "_families" not in model_routing.__all__


# --- the spec -----------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith("- v1.1121 a policy's allowed families in a family's form ")]
    return lines, at


def test_the_block_follows_v1_768s_item_in_5_1():
    lines, at = _block()
    assert lines[at - 1].startswith("- v1.768 price kind of a cascade, a procedure and a pair (row BATCH1d, ")
    assert lines.index("### 5.1 Types") < at < lines.index(
        "### 5.2 `Router(registry, tasks: Mapping[str, Task], stats: Stats, priors: Priors | None = None)`")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Where", "Messages", "Allowed routes", "AutoBench converter", "No major version",
                    "Unchanged", "Restated in place", "Code", "Tests (tests/test_policy_families_v1_1121.py)"]
    # NoModelClearsBar's item followed the block until v1.1122 (row POL3), whose block follows it
    assert lines[k].startswith("- v1.1122 a region in a region's form on a model and on a policy (row POL3, ")
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    text = "\n".join(lines[at:at + 11])
    stated = WORDS + "['small '], which holds 'small '" + PADDED
    conv = "pool member 'Alpha-1': " + FWORDS + "'A '"
    for words in (WORDS + "<value!r>, which holds <item!r>" + PADDED, stated, conv,
                  "pool member <display!r>: " + FWORDS + "<family!r>",
                  "pool member <display!r>: family must be a non-empty string, got <family!r>",
                  'Policy(allowed_families=["small "])', '["small ", "big"]', '{"allowed_families": ["small "]}',
                  'Policy(allowed_routes=[" fiction/cheap "])', "NoModelClearsBar: no model clears the bar 0.7 for "
                  "task 'judge'", '" demo/x "'):
        assert "`" + words + "`" in text, words
    for words in ("row REG2", "Row POL3", "keeps its 93 names", "U+200B", "exited 3", "at ten times the price",
                  "20 members hold 14 families", "tests/test_workflow_promotion.py's `EVIDENCE_SHA256` is restated"):
        assert words in text, words
    assert refused(allowed_families=["small "]) == stated
    with pytest.raises(ValueError) as caught:
        load_cv().pool_registry({"members": [member("Alpha-1", "x-ai/alpha-1", "A ")]})
    assert str(caught.value) == conv
    assert MARK not in text


R21 = "5.1 v1.1121" + MARK


@pytest.mark.parametrize("prefix,words", [
    ("- v1.622 policy (row POL1a): `@dataclass(frozen=True) class Policy`: ",
     "a `str` is refused, since it would be read as its characters. From v1.1121 an `allowed_families` item with "
     "white space at either end is refused too, naming the item, since no model's family has any (" + R21 + "). "
     "`region` is"),
    ("- `pool_registry(pool) -> dict` (v1.21): ",
     "and for a member whose `family` is not a non-empty string (from v1.1121 one with no white space at either end, "
     "in 4.1 v1.1100's words, " + R21 + "), whose `input_cost_per_mtok`"),
], ids=["v1.622", "12.9"])
def test_the_sentences_are_restated_in_place(prefix, words):
    [line] = [x for x in _lines() if x.startswith(prefix)]
    assert line.count(words) == 1


def test_the_mark_is_in_the_two_restated_sentences_alone():
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 2


LINE = ("- v1.1121 (2026-12-25): spec, code and tests (5.1, 12.9, row FAM1b, review iter-1082 nits 7 and 8). "
        "`Policy` refuses an `allowed_families` item with white space at either end, naming it, so a padded item no "
        "longer shuts its family out of every call in silence, and the AutoBench converter refuses a padded pool "
        "`family` in 4.1 v1.1100's words before it writes a registry `Registry.load` would refuse. No results file "
        "changes.")
CLAUSE = ("v1.1121, spec, code and tests: a `Policy`'s `allowed_families` item and an AutoBench pool member's `family` "
          "are refused, naming the value, when they have white space at either end, so a padded item no longer shuts "
          "its family out of every call of the policy in silence and the converter no longer writes a registry that "
          "`Registry.load` refuses (row FAM1b)")


def test_the_changelog_holds_v1_1121_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1121_and_the_status_line_leads_with_it until v1.1122 (row POL3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1121_and_its_clause_comes_second_in_the_status_line until v1.1125 (row PRIOR2),
    # whose clause made v1.1121's the line's last, and
    # test_the_changelog_holds_v1_1121_and_its_clause_ends_the_status_line until v1.1126 (row PRIOR1),
    # whose clause pushed v1.1121's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-84] == LINE
    assert line[-85].startswith("- v1.1120 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1121 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row POL3); v1.1121, " not in status and CLAUSE not in status  # from v1.1126 (row PRIOR1), whose clause pushed v1.1121's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row CI38c)" not in status and "; v1.1116, " not in status  # from v1.1204 (row CL1)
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
