"""DESIGN 4.1 v1.976 (row PRICE3): a model's base prices and context window are checked.

To v1.975 `Model` checked no `price_in`, `price_out` or `context_window`, and `Registry.load` read a row's prices by
`float(...)` and its window by `int(...)`, so NaN, an infinity, a negative number, a bool or a string was taken as a
price and routed on, while a price tier's, the cache and the batch prices refused each of them. On the demo's files
a NaN or negative price changed the `cost_effective` pick with exit 0. From v1.976 `Model` refuses a price that is no
finite int or float `>= 0` and a window that is no int `>= 1`, in a price tier's words, and `Registry.load` passes
the row's values as they are, so the file and the row are named.

From v1.977 (row LOG6q) v1.977's CHANGELOG line follows v1.976's, its Status clause leading, so the test that read
v1.976's as last and leading says it comes second.

From v1.980 (row LOG7) v1.980's Status clause pushes v1.975's off, so the test that read v1.976's clause before
v1.975's says it is the line's last.

From v1.981 (row LOG8) v1.981's Status clause pushes v1.976's off, so the Status test checks that it has left
the line.

From v1.985 (row REG3) v1.985's item follows v1.976's in 4.1 and ends it, so the spec test reads v1.976's item
before v1.985's.
"""

import inspect
import json
import math
from dataclasses import replace
from pathlib import Path

import pytest

import model_routing
from model_routing import DATA_DIR, Model, PriceTier, Registry
from model_routing import registry as registry_module
from test_cli_gzip_outcomes_v1_968 import run

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
BAD_PRICES = [math.nan, math.inf, -math.inf, -1.0, -4, -1e-300, True, False, "3", None, 10 ** 400, [1.0], 1j]
BAD_WINDOWS = [-5, 0, -1, math.nan, math.inf, "abc", "1000", True, False, 2.5, 1000.0, None, [1000]]


def price_message(name, value):
    return f"{name} must be a finite number >= 0, got {value!r}"


def window_message(value):
    return f"context_window must be an int >= 1, got {value!r}"


@pytest.mark.parametrize("name", ["price_in", "price_out"])
@pytest.mark.parametrize("value", BAD_PRICES, ids=repr)
def test_model_refuses_a_price_that_is_no_finite_number_at_least_0(name, value):
    prices = {"price_in": 1.0, "price_out": 2.0, name: value}
    with pytest.raises(ValueError) as exc:
        Model("x/y", "x", prices["price_in"], prices["price_out"], 1000)
    assert str(exc.value) == price_message(name, value)


@pytest.mark.parametrize("value", BAD_WINDOWS, ids=repr)
def test_model_refuses_a_context_window_that_is_no_int_at_least_1(value):
    with pytest.raises(ValueError) as exc:
        Model("x/y", "x", 1.0, 2.0, value)
    assert str(exc.value) == window_message(value)


def test_the_words_are_a_price_tiers():
    with pytest.raises(ValueError) as tier:
        PriceTier(1000, math.nan, 1.0)
    assert str(tier.value) == price_message("price_in", math.nan)
    with pytest.raises(ValueError) as above:
        PriceTier(0, 1.0, 1.0)
    assert str(above.value) == "above_input_tokens must be an int >= 1, got 0"
    assert window_message(0) == str(above.value).replace("above_input_tokens", "context_window")


def test_the_checks_run_first_prices_then_window():
    with pytest.raises(ValueError, match=r"^price_in must be a finite number >= 0, got nan$"):
        Model("x/y", "x", math.nan, -1.0, 0, pricing_basis="bogus")
    with pytest.raises(ValueError, match=r"^price_out must be a finite number >= 0, got -1\.0$"):
        Model("x/y", "x", 1.0, -1.0, 0, pricing_basis="bogus")
    with pytest.raises(ValueError, match=r"^context_window must be an int >= 1, got 0$"):
        Model("x/y", "x", 1.0, 1.0, 0, pricing_basis="bogus")
    with pytest.raises(ValueError, match="pricing_basis must be"):
        Model("x/y", "x", 1.0, 1.0, 1, pricing_basis="bogus")


@pytest.mark.parametrize("price_in, price_out", [(0, 0), (0.0, 0.0), (3, 15), (2.5, 1e300), (1e-12, 7)])
def test_model_takes_a_finite_price_at_least_0_and_stores_it_as_a_float(price_in, price_out):
    model = Model("x/y", "x", price_in, price_out, 1)
    assert type(model.price_in) is float and type(model.price_out) is float
    assert model.price_in == price_in and model.price_out == price_out
    assert model == Model("x/y", "x", float(price_in), float(price_out), 1)


def test_an_int_price_equals_the_float_one_and_a_window_is_kept_as_given():
    model = Model("x/y", "x", 3, 15, 1000)
    assert (model.price_in, model.price_out, model.context_window) == (3.0, 15.0, 1000)
    assert repr(model.price_in) == "3.0" and type(model.context_window) is int
    assert model == Model("x/y", "x", 3.0, 15.0, 1000)
    assert Model("x/y", "x", 1.0, 1.0, 1).context_window == 1
    assert Model("x/y", "x", 1.0, 1.0, 2 ** 40).context_window == 2 ** 40


def test_replace_checks_again():
    model = Model("x/y", "x", 1.0, 2.0, 1000)
    with pytest.raises(ValueError) as exc:
        replace(model, price_out=math.inf)
    assert str(exc.value) == price_message("price_out", math.inf)
    with pytest.raises(ValueError) as exc:
        replace(model, context_window=0)
    assert str(exc.value) == window_message(0)


def bundled():
    return json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))


def write(tmp_path, data, text=None):
    path = tmp_path / "models.json"
    raw = json.dumps(data)
    path.write_text(raw if text is None else raw.replace('"@@"', text), encoding="utf-8")
    return path


ROW_PRICES = [("NaN", math.nan), ("Infinity", math.inf), ("-Infinity", -math.inf), ("-4", -4), ("true", True),
              ("false", False), ('"4"', "4"), ('"abc"', "abc"), ("null", None), ("1e400", math.inf),
              ("1" + "0" * 400, 10 ** 400)]


@pytest.mark.parametrize("name", ["price_in", "price_out"])
@pytest.mark.parametrize("text, value", ROW_PRICES, ids=[t[:10] for t, _ in ROW_PRICES])
def test_registry_load_names_the_file_and_the_row_of_a_bad_price(tmp_path, name, text, value):
    data = bundled()
    data["models"][0][name] = "@@"
    path = write(tmp_path, data, text)
    with pytest.raises(ValueError) as exc:
        Registry.load(path)
    message = str(exc.value)
    assert message.startswith(f"{path}: invalid model row {{'id': {data['models'][0]['id']!r}, ")
    assert message.endswith(": " + price_message(name, value))


ROW_WINDOWS = [("2.5", 2.5), ("200000.0", 200000.0), ('"1000"', "1000"), ("true", True), ("0", 0), ("-1", -1),
               ("null", None), ("NaN", math.nan)]


@pytest.mark.parametrize("text, value", ROW_WINDOWS, ids=[t for t, _ in ROW_WINDOWS])
def test_registry_load_names_the_file_and_the_row_of_a_bad_window(tmp_path, text, value):
    data = bundled()
    data["models"][0]["context_window"] = "@@"
    path = write(tmp_path, data, text)
    with pytest.raises(ValueError) as exc:
        Registry.load(path)
    message = str(exc.value)
    assert message.startswith(f"{path}: invalid model row {{'id': {data['models'][0]['id']!r}, ")
    assert message.endswith(": " + window_message(value))


def test_registry_load_still_refuses_a_missing_price_or_window_naming_the_row(tmp_path):
    for key in ("price_in", "price_out", "context_window"):
        data = bundled()
        del data["models"][0][key]
        path = write(tmp_path, data)
        with pytest.raises(ValueError, match=r"invalid model row .*: '" + key + "'$"):
            Registry.load(path)


def test_registry_load_reads_an_int_price_as_a_float(tmp_path):
    data = bundled()
    data["models"][0]["price_in"], data["models"][0]["price_out"] = 3, 15
    model = Registry.load(write(tmp_path, data)).models[0]
    assert (model.price_in, model.price_out) == (3.0, 15.0) and type(model.price_in) is float


def demo_files(tmp_path):
    code, out, err = run(["demo", "--out", str(tmp_path / "demo")])
    assert code == 0 and err == ""
    return tmp_path / "demo"


def select(demo, registry):
    return run(["select", "demo_faithfulness_judge", "--flavor", "cost_effective", "--registry", str(registry),
                "--tasks", str(demo / "tasks.json"), "--stats", str(demo / "stats.json"), "--prompt-tokens", "1000",
                "--json"])


def test_the_demo_pick_on_its_own_files_is_unchanged(tmp_path):
    demo = demo_files(tmp_path)
    code, out, err = select(demo, demo / "models.json")
    assert (code, json.loads(out)["primary"], err) == (0, "demo/atlas-mid", "")


@pytest.mark.parametrize("model_id, key, value, text", [
    ("demo/atlas-max", "price_in", math.nan, "NaN"),
    ("demo/atlas-max", "price_out", -50, "-50"),
    ("demo/atlas-mid", "price_in", math.nan, "NaN"),
    ("demo/atlas-max", "price_in", True, "true"),
    ("demo/atlas-mid", "context_window", -1, "-1"),
    ("demo/atlas-mid", "context_window", 2.5, "2.5"),
])
def test_select_on_a_demo_registry_with_a_bad_value_exits_2_naming_the_file(tmp_path, model_id, key, value, text):
    demo = demo_files(tmp_path)
    data = json.loads((demo / "models.json").read_text(encoding="utf-8"))
    row = next(r for r in data["models"] if r["id"] == model_id)
    row[key] = "@@"
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(data).replace('"@@"', text), encoding="utf-8")
    code, out, err = select(demo, path)
    expected = window_message(value) if key == "context_window" else price_message(key, value)
    assert code == 2 and out == ""
    assert err.startswith(f"error: {path}: invalid model row {{'id': {model_id!r}, ")
    assert err.endswith(": " + expected + "\n") and err.count("\n") == 1


def committed_registries():
    return [DATA_DIR / "models.json"] + sorted((ROOT / "evidence").glob("*/registry.json"))


def test_every_bundled_and_evidence_registry_still_loads():
    paths = committed_registries()
    assert len(paths) >= 6 and paths[0].is_file()
    for path in paths:
        raw = json.loads(path.read_text(encoding="utf-8"))
        rows = raw["models"]
        models = Registry.load(path).models
        assert len(models) >= len(rows), path
        for row in rows:
            assert type(row["context_window"]) is int and row["context_window"] >= 1, (path, row["id"])
            for key in ("price_in", "price_out"):
                if key in row:
                    value = row[key]
                    assert type(value) in (int, float) and math.isfinite(value) and value >= 0, (path, row["id"])
        for model in models:
            assert type(model.price_in) is float and type(model.context_window) is int


def test_the_code_passes_the_row_values_as_they_are():
    prices = inspect.getsource(registry_module._load_prices)
    load = inspect.getsource(Registry.load)
    assert 'float(row["price_in"])' not in prices and 'float(row["price_out"])' not in prices
    assert 'return basis, row["price_in"], row["price_out"]' in prices
    assert 'int(row["context_window"])' not in load and 'context_window=row["context_window"],' in load
    post = inspect.getsource(Model.__post_init__)
    first = post.index('for name in ("price_in", "price_out"):')
    assert first < post.index("context_window must be an int >= 1") < post.index("pricing_basis must be")


def test_all_keeps_its_93_names():
    assert len(model_routing.__all__) == 93


def bullet():
    design = DESIGN.read_text(encoding="utf-8")
    four = design[design.index("\n### 4.1 Model and Registry"):design.index("\n### 4.2 Task")]
    lines = four.rstrip("\n").split("\n")
    head = [i for i, x in enumerate(lines) if x.startswith("- v1.976 base prices and window checked (row PRICE3; ")]
    assert len(head) == 1
    return lines, head[0]


def test_design_4_1_holds_v1_976_before_v1_985():
    # named test_design_4_1_ends_with_v1_976 until v1.985 (row REG3), whose item follows it and ends 4.1
    lines, head = bullet()
    assert lines[head + 1].startswith("- v1.985 a row key close to a read key is refused (row REG3, ")  # from v1.985
    assert lines[head - 1].startswith("- v1.806 batch cache prices (row CACHE6, part CACHE6a; 5.2 v1.806): ")
    body = lines[head]
    for word in ("(row PRICE3; v1.212, v1.587, v1.765, v1.805)", "checked no `price_in`, `price_out` or `context_window`",
                 "by `float(...)` and its window by `int(...)`", "loaded as nan, inf, -4.0, 1.0 and 4.0",
                 "`select demo_faithfulness_judge --flavor cost_effective --prompt-tokens 1000`",
                 "picked `demo/atlas-max`, the `cost_blind` pick, when that row's two prices were NaN or -50",
                 "`demo/birch-pro` when `demo/atlas-mid`'s were NaN or its window -1",
                 "`<name> must be a finite number >= 0, got <value!r>`, a price tier's words",
                 "an `int` too large for a float included", "stores a price it takes as a `float`",
                 "`Model(\"x/y\", \"x\", 3, 15, 1000)` holds 3.0 and 15.0", "0 is a price",
                 "An infinity is refused, as a price tier refuses it", "`scope_tasks` (v1.586) or a `Policy`",
                 "`context_window must be an int >= 1, got <value!r>`", "`above_input_tokens` words",
                 "The three checks run first, `price_in`, `price_out`, then `context_window`",
                 "as v1.805 passes `max_input_tokens`", "`<path>: invalid model row <row!r>: <the message>`",
                 "where v1.975 loaded `\"4\"` as 4.0, 2.5 as 2 and `200000.0` as 200000",
                 "`float(...)` raised `OverflowError`, a traceback", "`self_hosted_prices` (v1.581)",
                 "one `error:` line on stderr, exit 2, nothing on stdout",
                 "the five `evidence/*/registry.json` files", "keeps its 93 names",
                 "Code: `Model.__post_init__`, `_load_prices` and `Registry.load` (model_routing/registry.py).",
                 "Tests: tests/test_model_base_prices_v1_976.py."):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and len(body.encode("utf-8")) <= 6000


def test_the_five_evidence_registries_the_bullet_counts():
    assert len(sorted((ROOT / "evidence").glob("*/registry.json"))) == 5


LINE = (
    "- v1.976 (2026-12-15): spec, code and tests (4.1, row PRICE3). `Model` refuses a `price_in` or `price_out` that "
    "is no finite int or float `>= 0`, a bool included, and a `context_window` that is no int `>= 1`, and "
    "`Registry.load` passes a row's prices and window as they are, so a row holding NaN, Infinity, -4, `true` or "
    "`\"4\"` is refused naming the file and the row, where v1.975 loaded it and a NaN or negative price could change "
    "a `cost_effective` pick. Every committed registry loads as at v1.975, so no README transcript or evidence file "
    "changes.")
CLAUSE = (
    "v1.976, spec, code and tests: `Model` refuses a `price_in` or `price_out` that is no finite number `>= 0`, a "
    "bool included, and a `context_window` that is no int `>= 1`, and `Registry.load` passes a row's prices and "
    "window as they are, so a NaN, infinite, negative, bool or string price is refused naming the file and the row, "
    "where v1.975 took it and a NaN or negative price could change a `cost_effective` pick, exit 0 (row PRICE3)")


def test_the_changelog_holds_v1_976_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_976_and_the_status_line_leads_with_it until v1.977 (row LOG6q),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_976_and_its_clause_comes_second_in_the_status_line until v1.980 (row LOG7),
    # whose clause pushed v1.975's off, so v1.976's was the line's last, and
    # test_the_changelog_holds_v1_976_and_its_clause_ends_the_status_line until v1.981 (row LOG8), whose clause
    # pushed v1.976's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-229] == LINE
    assert changelog[-230].startswith("- v1.975 (2026-12-15): ")
    assert sum(x.startswith("- v1.976 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.976, " not in status and "(row PRICE3)" not in status and CLAUSE not in status  # from v1.981
    assert "; v1.971, " not in status and "(row LOG6d)" not in status  # v1.976's clause pushed v1.971's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
