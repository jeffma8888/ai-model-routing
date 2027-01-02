"""DESIGN 4.1 v1.1193 (row REG2, SCOUT iter 930 probe; 4.1 v1.1100, v1.985, 5.1 v1.622 and v1.1121): a model's `id`
is a non-empty string with no white space at either end, checked first when a `Model` is built, so a registry row
whose `id` is empty, padded, a number, `null`, a bool, a list or an object is refused naming the file and the row,
where to v1.1192 it loaded as the ID `str()` gave it and routed; and a `Policy`'s `allowed_routes` item with white
space at either end is refused naming it, in 5.1 v1.1121's words, where it left every call `policy_excluded`.
Committed ahead of the code (v1.1193 red commit).
"""

import contextlib
import dataclasses
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, Policy, Registry
from model_routing import registry as registry_module
from model_routing.providers import OpenAICompatibleProvider
from model_routing import router as router_module
from model_routing.cli import main
from model_routing.demo import run_demo

import test_policy_families_v1_1121 as v1121
import test_policy_regions_v1_1122 as v1122
from test_readme import package_lines

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WORDS = "id must be a non-empty string with no white space at either end, got "
ROUTES = "allowed_routes must be None or a list or tuple of non-empty strings, got "
PADDED = ", with white space at either end"
MARK = "restated at v1.1193, row REG2"
LEAD = "- v1.1193 a model's id is a non-empty string with no white space at either end (row REG2, "
DEMO_TASK = "demo_faithfulness_judge"
ADDED_V1_1193 = 20  # the lines v1.1193's code adds to model_routing/*.py: 7 in registry.py, 13 in router.py


class Name(str):
    pass


BAD = ["", " ", "\t", " demo/x ", "demo/x ", " demo/x", "demo/x\t", "demo/x\n", "\u00a0demo/x", "demo/x\u3000",
       5, 5.5, 0, None, True, False, b"demo/x", ["demo/x"], ("demo/x",), {"id": "demo/x"}]
BAD_IDS = ["empty", "space", "tab", "both", "trailing", "leading", "trailing-tab", "trailing-newline", "leading-nbsp",
           "trailing-ideographic", "int", "float", "zero", "None", "true", "false", "bytes", "list", "tuple", "dict"]
PROBE_JSON = ["", 5, " demo/x ", "demo/x ", "demo/x\t", None, True, 5.5, ["demo/x"]]
PROBE_IDS = ["empty", "number", "padded", "trailing", "tab", "null", "true", "float", "array"]
GOOD = ["demo/x", "Demo/X", "demo/x y", "x", "a.b_c-d:e", "\u00e9t\u00e9/model", "\u200bdemo/x", "demo/x\ufeff"]


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def model(model_id, **extra):
    fields = dict(id=model_id, family="atlas", price_in=1.0, price_out=2.0, context_window=8000)
    fields.update(extra)
    return Model(**fields)


def row(model_id, **extra):
    out = {"id": model_id, "family": "atlas", "price_in": 1.0, "price_out": 2.0, "context_window": 8000}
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


def select(demo, registry, *extra):
    return run(["select", DEMO_TASK, "--flavor", "cost_effective", "--registry", str(registry),
                "--tasks", str(demo / "tasks.json"), "--stats", str(demo / "stats.json"), "--json", *extra])


def _refused(call):
    with pytest.raises(ValueError) as caught:
        call()
    return str(caught.value)


# --- refused when a model is built --------------------------------------------------------------------------------

@pytest.mark.parametrize("value", BAD, ids=BAD_IDS)
def test_model_refuses_the_id_naming_the_value(value):
    assert _refused(lambda: model(value)) == WORDS + repr(value)


def test_a_model_built_by_replace_is_checked_too():
    base = model("demo/x")
    assert _refused(lambda: dataclasses.replace(base, id=" demo/x")) == WORDS + "' demo/x'"
    assert _refused(lambda: dataclasses.replace(base, id="")) == WORDS + "''"


def test_the_id_is_checked_first():
    # a bad price, window and family beside a bad id: the id's words, since every later refusal names the model by it
    assert _refused(lambda: Model(" demo/x ", "", -1.0, "2", 0)) == WORDS + "' demo/x '"
    assert _refused(lambda: model(5, price_in=float("nan"))) == WORDS + "5"
    assert _refused(lambda: model("demo/x", price_in=float("nan"))) == "price_in must be a finite number >= 0, got nan"
    assert _refused(lambda: model("demo/x", family=" atlas")).startswith("model 'demo/x': family must be ")


@pytest.mark.parametrize("value", GOOD)
def test_the_ids_the_rule_takes_are_kept_as_given(value):
    built = model(value)
    assert built.id == value and type(built.id) is str


def test_a_str_subclass_is_taken_as_given_and_a_padded_one_refused():
    built = model(Name("demo/x"))
    assert built.id == "demo/x" and type(built.id) is Name
    assert _refused(lambda: model(Name("demo/x "))) == WORDS + "'demo/x '"


VARIANT = ", its base with no white space at either end"


@pytest.mark.parametrize("model_id", ["v/a @high", "v/a\t@high", "v/a\n@high", "v/a\u00a0@high"])
def test_a_variant_model_whose_base_is_padded_is_refused(model_id):
    # review iter-1196 must-fix 2: the id is in the form, its base is not, and 5.2 v1.622 admits a variant by its base
    variant = registry_module.Variant("high")
    assert _refused(lambda: model(model_id, variant=variant)) == f"model id {model_id!r} must be <base>@high" + VARIANT
    assert _refused(lambda: Policy(allowed_routes=[model_id.split("@")[0]])).endswith(PADDED)


def test_v1_572_s_words_are_kept_and_a_base_in_the_form_is_taken():
    variant = registry_module.Variant("high")
    for model_id in ("@high", "a@b@high"):
        assert _refused(lambda: model(model_id, variant=variant)) == (
            f"model id {model_id!r} must be <base>@high, its base non-empty and holding no '@'")
    for model_id, base in (("v/a@high", "v/a"), ("v/a b@high", "v/a b")):
        built = model(model_id, variant=variant)
        assert built.base_id == base and Policy(allowed_routes=[base]).allowed_routes == (base,)


def test_a_padded_id_a_model_map_could_serve_is_refused_as_the_no_major_version_item_says():
    # review iter-1196 must-fix 1: the map still takes any non-empty key, so the registry and the policy refuse it
    provider = OpenAICompatibleProvider("http://localhost:8000/v1", model_map={" vendor/local ": "vendor/served"})
    assert provider.model_map == {" vendor/local ": "vendor/served"}
    assert _refused(lambda: model(" vendor/local ")) == WORDS + "' vendor/local '"
    assert _refused(lambda: Policy(allowed_routes=[" vendor/local "])).endswith("' vendor/local '" + PADDED)


# --- refused when a registry file loads -------------------------------------------------------------------------

@pytest.mark.parametrize("value", PROBE_JSON + [{"a": 1}, "\u00a0demo/x", " "],
                         ids=PROBE_IDS + ["object", "leading-nbsp", "space"])
def test_load_refuses_the_row_naming_the_file_and_the_row(tmp_path, value):
    path = write(tmp_path, [row("v/a"), row(value)])
    bad = row(value)
    assert _refused(lambda: Registry.load(path)) == f"{path}: invalid model row {bad!r}: " + WORDS + repr(value)


def test_a_number_is_no_longer_read_as_its_str(tmp_path):
    # the probe: `5` loaded as the ID '5' and `null` as 'None', each a model no caller names
    for value, text in ((5, "'5'"), (None, "'None'"), (True, "'True'")):
        path = write(tmp_path, [row(value)], name=f"m_{text.strip(chr(39))}.json")
        message = _refused(lambda: Registry.load(path))
        assert message.endswith(WORDS + repr(value)) and text not in message


def test_an_absent_id_is_refused_as_before(tmp_path):
    bare = {"family": "atlas", "price_in": 1.0, "price_out": 2.0, "context_window": 8000}
    path = write(tmp_path, [bare])
    assert _refused(lambda: Registry.load(path)) == f"{path}: invalid model row {bare!r}: 'id'"


def test_a_duplicate_id_is_refused_as_before_and_a_padded_twin_by_its_form(tmp_path):
    path = write(tmp_path, [row("v/a"), row("v/a")])
    assert _refused(lambda: Registry.load(path)) == f"{path}: duplicate model id: 'v/a'"
    twin = write(tmp_path, [row("v/a"), row("v/a ")], name="twin.json")
    assert _refused(lambda: Registry.load(twin)).endswith(WORDS + "'v/a '")


def test_a_variant_row_gives_variant_ids_of_the_form(tmp_path):
    path = write(tmp_path, [row("v/a", variants={"high": {"reasoning_effort": "high"}})])
    ids = [m.id for m in Registry.load(path).models]
    assert ids == ["v/a", "v/a@high"]
    assert all(i == i.strip() and i for i in ids)


@pytest.mark.parametrize("value", PROBE_JSON, ids=PROBE_IDS)
def test_select_exits_2_with_one_error_line_naming_the_file_and_the_row(demo, tmp_path, value):
    raw = json.loads((demo / "models.json").read_text(encoding="utf-8"))
    first = raw["models"][0]
    assert first["id"] == "demo/atlas-max"
    first["id"] = value
    path = tmp_path / "models.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    code, out, err = select(demo, path)
    assert code == 2 and out == ""
    assert err == f"error: {path}: invalid model row {first!r}: " + WORDS + repr(value) + "\n"


def test_the_demo_files_still_select(demo):
    code, out, err = select(demo, demo / "models.json")
    assert code == 0 and err == "" and json.loads(out)["primary"] == "demo/atlas-mid"


def _json_files():
    # as tests/test_model_scope_v1_1119.py reads them: the repo's own files, no hidden, build or loop folder
    skip = {"build", "dist", "loop", "node_modules"}
    for path in sorted(ROOT.rglob("*.json")):
        parts = path.relative_to(ROOT).parts
        if not any(part.startswith(".") or part in skip or part.endswith(".egg-info") for part in parts):
            yield path


def test_the_committed_files_with_a_models_list_hold_ids_of_the_form_and_the_registries_load():
    registries = {ROOT / "model_routing" / "data" / "models.json", ROOT / "tests" / "pinned_models.json",
                  *ROOT.glob("evidence/*/registry.json")}
    files, ids = [], []
    for path in _json_files():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, ValueError):
            continue
        if isinstance(data, dict) and isinstance(data.get("models"), list):
            files.append(path)
            ids += [r["id"] if isinstance(r, dict) else r for r in data["models"]]
    assert len(files) == 11 and len(ids) == 89 and registries <= set(files) and len(registries) == 7
    assert all(isinstance(i, str) and i and i == i.strip() for i in ids)
    for path in sorted(registries):
        assert Registry.load(path).models, path


# --- a policy's allowed_routes ----------------------------------------------------------------------------------

@pytest.mark.parametrize("item", [" demo/atlas-max ", "demo/atlas-max ", " demo/atlas-max", "demo/atlas-max\t",
                                  "\ndemo/atlas-max", " ", "\u00a0demo/atlas-max"])
def test_policy_refuses_a_padded_route_item_in_v1_1121_s_words(item):
    for value in ([item], (item,), ["demo/atlas-mid", item]):
        assert _refused(lambda: Policy(allowed_routes=value)) == (
            ROUTES + repr(value) + ", which holds " + repr(item) + PADDED)


def test_the_first_padded_item_in_order_is_named():
    value = ["demo/a", " demo/b", "demo/c ", " demo/d "]
    assert _refused(lambda: Policy(allowed_routes=value)) == ROUTES + repr(value) + ", which holds ' demo/b'" + PADDED


def test_v1_622_s_check_of_the_whole_value_comes_first():
    for value in ([" demo/a", ""], [" demo/a", 5], "demo/a", 5):
        assert _refused(lambda: Policy(allowed_routes=value)) == ROUTES + repr(value)


def test_allowed_routes_is_checked_before_allowed_families():
    assert _refused(lambda: Policy(allowed_routes=[" a/b"], allowed_families=[5])) == (
        ROUTES + "[' a/b'], which holds ' a/b'" + PADDED)


@pytest.mark.parametrize("value", [None, [], ["demo/atlas-max"], ("demo/a", "demo/b c", "\u200bdemo/a")])
def test_the_items_the_rule_takes_are_kept(value):
    policy = Policy(allowed_routes=value)
    assert policy.allowed_routes == (None if value is None else tuple(value))


def test_a_str_subclass_route_item_is_taken_as_given():
    policy = Policy(allowed_routes=[Name("demo/a")])
    assert policy.allowed_routes == ("demo/a",) and type(policy.allowed_routes[0]) is Name


def test_select_refuses_a_padded_policy_route_with_one_error_line(demo, tmp_path):
    pol = tmp_path / "policy.json"
    pol.write_text(json.dumps({"allowed_routes": [" demo/atlas-max "]}), encoding="utf-8")
    code, out, err = select(demo, demo / "models.json", "--policy", str(pol))
    assert code == 2 and out == ""
    assert err == f"error: {pol}: " + ROUTES + "[' demo/atlas-max '], which holds ' demo/atlas-max '" + PADDED + "\n"
    pol.write_text(json.dumps({"allowed_routes": ["demo/atlas-max"]}), encoding="utf-8")
    code, out, err = select(demo, demo / "models.json", "--policy", str(pol))
    assert code == 0 and err == "" and json.loads(out)["primary"] == "demo/atlas-max"


def test_the_v1_1121_and_v1_1122_pins_that_took_a_padded_item_are_restated():
    for module in (v1121, v1122):
        assert not hasattr(module, "test_allowed_routes_still_takes_a_padded_item")
        test = module.test_allowed_routes_refuses_a_padded_item_from_v1_1193
        source = inspect.getsource(test)
        assert "# named test_allowed_routes_still_takes_a_padded_item until v1.1193 (row REG2)" in source
        test()


# --- the code ---------------------------------------------------------------------------------------------------

def test_the_code_checks_the_id_first_and_load_passes_it_as_given():
    body = inspect.getsource(Model.__post_init__)
    check = "model_id = self.id  # DESIGN 4.1 v1.1193"
    assert body.count(check) == 1
    assert body.index(check) < body.index('for name in ("price_in", "price_out"):') < body.index("family = self.family")
    assert body.count("isinstance(model_id, str) and model_id and model_id == model_id.strip()") == 1
    load = inspect.getsource(Registry.load)
    assert 'id=str(row["id"])' not in load and load.count('id=row["id"],  # DESIGN 4.1 v1.1193') == 1
    assert 'rows_by_id.setdefault(str(row["id"]), row)' in load  # the fine-tune index keeps v1.582's keys
    base = "if base != base.strip():  # DESIGN 4.1 v1.1193"  # review iter-1196 must-fix 2
    assert body.count(base) == 1 and body.index("holding no '@'") < body.index(base) < body.index('"price_valid_until"')


def test_the_route_check_is_a_function_of_router_py():
    check = router_module._routes
    source = inspect.getsource(check)
    assert "4.1 v1.1193" in check.__doc__ and "item != item.strip()" in source
    assert '_names(value, "allowed_routes")' in source
    assert "_routes(self.allowed_routes)" in inspect.getsource(Policy.__post_init__)
    assert '_names(self.allowed_routes, "allowed_routes")' not in inspect.getsource(Policy.__post_init__)


def test_the_docstrings_name_the_rule():
    doc = " ".join(Model.__doc__.split())
    assert "``id`` is a non-empty string with no white space at either end, case kept, checked first (4.1 v1.1193)." in doc
    policy = " ".join(Policy.__doc__.split())
    assert ("An ``allowed_routes`` item with white space at either end is refused too, since no route ID has any "
            "(DESIGN 4.1 v1.1193).") in policy


def test_the_package_keeps_its_names_and_readme_s_package_line_stays():
    assert len(model_routing.__all__) == 93 and "_routes" not in model_routing.__all__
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
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1194 - ADDED_V1_1195 - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_551 + ADDED_V1_1193 == 15_571  # from v1.1194 (row EXCL2), v1.1195 (row RL1), v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    assert (ROOT / "model_routing" / "registry.py").read_bytes().count(b"\n") - ADDED_V1_1202 == 841 + 7  # from v1.1202 (row REG4)
    assert (ROOT / "model_routing" / "router.py").read_bytes().count(b"\n") - ADDED_V1_1194 - ADDED_V1_1201 == 1484 + 13  # from v1.1194 (row EXCL2) and v1.1201 (row SESS4)
    assert "about 16,000 lines" in README.read_text(encoding="utf-8").split("\n")[4]


# --- the spec ---------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1178s_and_v1_1202_s_follows_it():
    # named test_the_block_ends_4_1_after_v1_1178s until v1.1202 (row REG4), whose block follows it and ends 4.1
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_shown_values_v1_1178.py): ")
    assert lines[end].startswith("- v1.1202 a loaded row's prices at most 1000000 (row REG4, ")  # from v1.1202
    assert lines[end + 11] == "" and lines[end + 12] == "### 4.2 Task (`tasks.py`)"  # from v1.1202, its 11 lines
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.1 Model and Registry (`registry.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Where", "  - Messages", "  - Policy routes", "  - Not in this version", "  - No major version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_model_id_v1_1193.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_and_the_words_the_code_gives(tmp_path):
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("`str(row[\"id\"])`", "`' demo/x '`", "`'None'`", "`\"['demo/x']\"`", "exited 0 on each",
                  "`Model(5, ...)`", "`Policy(allowed_routes=[\" demo/atlas-max \"])`", "exiting 3 with every model "
                  "`policy_excluded`", "`duplicate model id`",
                  "`id must be a non-empty string with no white space at either end, got <id>`",
                  "`<path>: invalid model row <row!r>: id must be a non-empty string with no white space at either end, "
                  "got ' demo/x '`", "`<path>: invalid model row <row!r>: 'id'`",
                  "`allowed_routes must be None or a list or tuple of non-empty strings, got <value!r>, which holds "
                  "<item!r>, with white space at either end`", "`[a-z0-9][a-z0-9._-]*`", "keeps its 93 names",
                  "the 7 registries load", "89 in all", "v1.582's `str()` keys", "checks it first, before v1.976's",
                  "`model id 'v/a @high' must be <base>@high, its base with no white space at either end`",
                  "nor has a variant's base ID, by which 5.2 v1.622 also admits it", "a policy whose only item was padded",
                  "a registry row `\" vendor/local \"`, a `model_map` key `\" vendor/local \"` and a policy naming it routed",
                  "the trade this version makes", "nor is a `model_map` key or value (6)"):
        assert words in text, words
    assert _refused(lambda: model(" demo/x ")) == WORDS + "' demo/x '"
    path = write(tmp_path, [row(" demo/x ")])
    assert _refused(lambda: Registry.load(path)).endswith(": id must be a non-empty string with no white space at "
                                                          "either end, got ' demo/x '")
    assert _refused(lambda: Policy(allowed_routes=[" a/b "])) == ROUTES + "[' a/b '], which holds ' a/b '" + PADDED


def test_5_1_v1_622_s_policy_item_gains_the_restated_clause():
    [line] = [x for x in _lines() if x.startswith("- v1.622 policy (row POL1a): `@dataclass(frozen=True) class Policy`: ")]
    clause = ("stored as a tuple, so an empty one allows nothing (from v1.1193 an `allowed_routes` item with white space "
              "at either end is refused, naming the item, since no route ID has any, 4.1 v1.1193; " + MARK + "); a "
              "`str` is refused, since it would be read as its characters. From v1.1121 an `allowed_families` item")
    assert line.count(clause) == 1 and _no_dash(line) and len(line.encode("utf-8")) <= 6000
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 2  # this clause and the 4.1 block's Restated in place item


LINE = ("- v1.1193 (2027-01-01): spec, code and tests (4.1, 5.1, row REG2, SCOUT iter 930 probe). A model's `id` is a "
        "non-empty string with no white space at either end, checked first when a `Model` is built, so a registry row "
        "whose `id` is empty, padded, a number or `null` is refused naming the file and the row, not loaded as an ID "
        "that routes, and a `Policy`'s `allowed_routes` item with white space at either end is refused naming it. "
        "Every committed registry file loads as before.")
CLAUSE = ("v1.1193, spec, code and tests: a model's `id` is a non-empty string with no white space at either end, "
          "checked first when a `Model` is built, so a registry row whose `id` is empty, padded or no string is "
          "refused naming the row, where it loaded and routed, and a `Policy`'s padded `allowed_routes` item is "
          "refused naming it, where it left every call `policy_excluded` (row REG2)")


def test_the_changelog_holds_v1_1193_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1193_and_the_status_line_leads_with_it until v1.1194 (row EXCL2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1193_and_its_clause_comes_second_in_the_status_line until v1.1197 (row PROMEX1),
    # whose clause made v1.1193's the line's last, and
    # test_the_changelog_holds_v1_1193_and_its_clause_ends_the_status_line until v1.1198 (row PROMCOMB1),
    # whose clause pushed v1.1193's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-12] == LINE
    assert line[-13].startswith("- v1.1192 (2027-01-01): ")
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
    assert sum(x.startswith("- v1.1193 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row EXCL2); v1.1193, " not in status and CLAUSE not in status  # from v1.1198 (row PROMCOMB1), whose clause pushed v1.1193's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row PAIRTOK4)" not in status and "; v1.1188, " not in status  # from v1.1204 (row CL1)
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
