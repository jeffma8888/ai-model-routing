"""DESIGN 4.1 v1.1202 (row REG4): `Registry.load` refuses a row any of whose prices is above 1000000 USD per 1M
tokens, naming the first, once the row's `Model` is built; `Model(...)` and `PriceTier(...)` built in code still
take any finite price `>= 0`."""
import inspect
import json
import math
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, PriceTier, Registry
from model_routing import registry as registry_module
from model_routing.cli import main

from test_readme import package_lines

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
MARK = "restated at v1.1202, row REG4"
LEAD = "- v1.1202 a loaded row's prices at most 1000000 (row REG4, "
ADDED_V1_1202 = 16  # the lines v1.1202's code adds to model_routing/*.py, all in registry.py
CEILING = 1_000_000


def _words(name, shown):
    return f"{name} must be at most 1000000 USD per 1M tokens, got {shown}"


def _no_dash(text):
    return not any(dash in text for dash in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


# a row with every model price but the tiers, and a tiered row with batch rates at both levels
ROW_A = {"id": "t/a", "family": "t", "price_in": 1.0, "price_out": 2.0, "context_window": 100_000,
         "price_cached_in": 0.1, "price_cache_write": 1.25, "batch_price_in": 0.5, "batch_price_out": 1.0,
         "batch_price_cached_in": 0.05, "batch_price_cache_write": 0.625}
ROW_B = {"id": "t/b", "family": "t", "price_in": 1.0, "price_out": 2.0, "context_window": 100_000,
         "batch_price_in": 0.5, "batch_price_out": 1.0,
         "price_tiers": [{"above_input_tokens": 1000, "price_in": 2.0, "price_out": 4.0,
                          "batch_price_in": 1.0, "batch_price_out": 2.0}]}
MODEL_PRICES = ["price_in", "price_out", "price_cached_in", "price_cache_write", "batch_price_in", "batch_price_out",
                "batch_price_cached_in", "batch_price_cache_write"]
TIER_PRICES = ["price_in", "price_out", "batch_price_in", "batch_price_out"]
# (shown name, the row it is set on, the setter): the rule's twelve prices in its order
TWELVE = ([(name, ROW_A, name) for name in MODEL_PRICES]
          + [(f"price_tiers[0].{name}", ROW_B, name) for name in TIER_PRICES])


def _row(base, name, value):
    row = json.loads(json.dumps(base))
    if name.startswith("price_tiers[0]."):
        row["price_tiers"][0][name.split(".", 1)[1]] = value
    else:
        row[name] = value
    return row


def _write(tmp_path, rows, name="models.json"):
    path = tmp_path / name
    path.write_text(json.dumps({"models": rows}), encoding="utf-8")
    return path


def _refused(path):
    with pytest.raises(ValueError) as info:
        Registry.load(path)
    return str(info.value)


def test_both_rows_load_below_the_ceiling(tmp_path):
    registry = Registry.load(_write(tmp_path, [ROW_A, ROW_B]))
    assert [m.id for m in registry.models] == ["t/a", "t/b"]
    assert registry.get("t/b").price_tiers[0].batch_price_out == 2.0


@pytest.mark.parametrize("shown,base,key", TWELVE, ids=[t[0] for t in TWELVE])
def test_each_price_above_the_ceiling_is_refused_naming_the_file_the_row_and_the_price(tmp_path, shown, base, key):
    row = _row(base, shown, 1e308)
    path = _write(tmp_path, [row])
    message = _refused(path)
    assert message.startswith(f"{path}: invalid model row {{'id': '{row['id']}', ")
    assert message.endswith(": " + _words(shown, "1e+308"))


@pytest.mark.parametrize("value,shown", [(1e300, "1e+300"), (10_000_000, "10000000.0"),
                                         (math.nextafter(CEILING, math.inf), "1000000.0000000001")],
                         ids=["1e300", "ten_million", "just_above"])
def test_the_probes_values_and_the_float_just_above_are_refused(tmp_path, value, shown):
    assert _refused(_write(tmp_path, [_row(ROW_A, "price_in", value)])).endswith(": " + _words("price_in", shown))


@pytest.mark.parametrize("shown,base,key", TWELVE, ids=[t[0] for t in TWELVE])
def test_each_price_at_the_ceiling_is_taken(tmp_path, shown, base, key):
    registry = Registry.load(_write(tmp_path, [_row(base, shown, CEILING)]))
    assert len(registry.models) == 1


def test_the_largest_float_below_the_ceiling_is_taken(tmp_path):
    below = math.nextafter(CEILING, 0)
    assert Registry.load(_write(tmp_path, [_row(ROW_A, "price_out", below)])).get("t/a").price_out == below


def test_a_row_with_two_prices_above_is_named_by_the_first(tmp_path):
    row = _row(_row(ROW_A, "price_out", 1e308), "batch_price_in", 1e307)
    assert _refused(_write(tmp_path, [row])).endswith(": " + _words("price_out", "1e+308"))
    row = _row(_row(ROW_B, "batch_price_out", 2e6), "price_tiers[0].price_in", 1e308)
    assert _refused(_write(tmp_path, [row])).endswith(": " + _words("batch_price_out", "2000000.0"))
    row = _row(_row(ROW_B, "price_tiers[0].price_out", 3e6), "price_tiers[0].batch_price_in", 4e6)
    assert _refused(_write(tmp_path, [row])).endswith(": " + _words("price_tiers[0].price_out", "3000000.0"))


def _get(row, name):
    if name.startswith("price_tiers[0]."):
        return row["price_tiers"][0][name.split(".", 1)[1]]
    return row[name]


ORDER = [(ROW_A, MODEL_PRICES),
         (ROW_B, ["price_in", "price_out", "batch_price_in", "batch_price_out"]
          + [f"price_tiers[0].{name}" for name in TIER_PRICES])]


@pytest.mark.parametrize("base,names", ORDER, ids=["cache_and_batch_row", "tiered_row"])
def test_the_prices_are_read_in_the_rules_order(tmp_path, base, names):
    # review iter-1206 should-fix 2: every price of the row above the ceiling, then each named one put back in turn
    row = base
    for index, name in enumerate(names):
        row = _row(row, name, 2e6 + index)
    for index, name in enumerate(names):
        assert _refused(_write(tmp_path, [row])).endswith(": " + _words(name, repr(2e6 + index)))
        row = _row(row, name, _get(base, name))
    assert len(Registry.load(_write(tmp_path, [row])).models) == 1


def test_a_second_tier_is_named_by_its_index_and_two_tiers_by_the_first(tmp_path):
    # review iter-1206 should-fix 1
    row = json.loads(json.dumps(ROW_B))
    row["price_tiers"].append({"above_input_tokens": 10_000, "price_in": 3.0, "price_out": 6.0,
                               "batch_price_in": 1.5, "batch_price_out": 3.0})
    assert len(Registry.load(_write(tmp_path, [row])).get("t/b").price_tiers) == 2
    row["price_tiers"][1]["price_in"] = 1e308
    assert _refused(_write(tmp_path, [row])).endswith(": " + _words("price_tiers[1].price_in", "1e+308"))
    row["price_tiers"][0]["batch_price_out"] = 5e6
    assert _refused(_write(tmp_path, [row])).endswith(": " + _words("price_tiers[0].batch_price_out", "5000000.0"))


def test_a_nan_and_a_negative_price_keep_their_words(tmp_path):
    assert _refused(_write(tmp_path, [_row(ROW_A, "price_in", -1)])).endswith(
        ": price_in must be a finite number >= 0, got -1")
    path = tmp_path / "nan.json"
    path.write_text(json.dumps({"models": [_row(ROW_A, "price_in", float("nan"))]}), encoding="utf-8")
    assert _refused(path).endswith(": price_in must be a finite number >= 0, got nan")


def test_the_ceiling_is_checked_before_the_ids_at_check(tmp_path):
    row = _row(ROW_A, "price_in", 1e308)
    row["id"] = "t/a@x"
    assert _refused(_write(tmp_path, [row])).endswith(": " + _words("price_in", "1e+308"))
    row["price_in"] = 1.0
    assert _refused(_write(tmp_path, [row])).endswith(": a row id must not hold '@', which joins a model and its "
                                                      "variant (DESIGN 4.1 v1.572)")


SELF_HOSTED = {"id": "t/s", "family": "t", "context_window": 100_000, "pricing_basis": "self_hosted",
               "usd_per_hour": 1000, "tokens_per_hour_in": 100, "tokens_per_hour_out": 100_000_000,
               "utilization": 1, "input_cost_share": 0.5}


def test_a_self_hosted_rows_derived_price_above_the_ceiling_is_refused(tmp_path):
    # 1000 USD an hour, half of it over 100 input tokens an hour: 5,000,000 USD per 1M input tokens
    assert _refused(_write(tmp_path, [SELF_HOSTED])).endswith(": " + _words("price_in", "5000000.0"))
    row = dict(SELF_HOSTED, tokens_per_hour_in=1_000)
    assert Registry.load(_write(tmp_path, [row])).get("t/s").price_in == 500_000.0
    # review iter-1206 nit 2: the derived price_out, half the hour over 100 output tokens an hour
    row = dict(SELF_HOSTED, tokens_per_hour_in=100_000_000, tokens_per_hour_out=100)
    assert _refused(_write(tmp_path, [row])).endswith(": " + _words("price_out", "5000000.0"))


def test_model_and_price_tier_built_in_code_still_take_a_price_above_the_ceiling():
    model = Model("x/y", "x", 1e308, 1.0, 1000)
    assert model.price_in == 1e308 and model.cost(1001, 0) == math.inf
    assert PriceTier(1000, 1e308, 1.0).price_in == 1e308
    assert Registry([model]).get("x/y").price_in == 1e308
    assert registry_module.self_hosted_prices(1000, 100, 100, 1, 0.5) == (5_000_000.0, 5_000_000.0)


# the committed registry files and their model counts at v1.1201
COMMITTED = {"evidence/llmrouterbench-delegation/registry.json": 8, "evidence/longtail-swe/registry.json": 4,
             "evidence/registry-pair/registry.json": 2, "evidence/response-bank-delegation/registry.json": 5,
             "evidence/tau2-bench-delegation/registry.json": 3, "model_routing/data/models.json": 16,
             "tests/pinned_models.json": 12}


@pytest.mark.parametrize("rel", sorted(COMMITTED))
def test_each_committed_registry_file_loads_as_at_v1_1201(rel):
    registry = Registry.load(ROOT / rel)
    assert len(registry.models) == COMMITTED[rel]
    prices = [getattr(m, name) for m in registry.models for name in MODEL_PRICES]
    prices += [getattr(t, name) for m in registry.models for t in m.price_tiers for name in TIER_PRICES]
    assert max(p for p in prices if p is not None) <= 75


# --- the command line ------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo") / "demo"
    assert main(["demo", "--out", str(out)]) == 0
    return out


def _select(demo, tmp_path, value, capsys):
    raw = json.loads((demo / "models.json").read_text(encoding="utf-8"))
    [row] = [r for r in raw["models"] if r["id"] == "demo/birch-nano"]
    assert row["price_in"] == 0.1
    row["price_in"] = value
    path = tmp_path / "reg.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    capsys.readouterr()
    code = main(["select", "demo_faithfulness_judge", "--registry", str(path), "--tasks", str(demo / "tasks.json"),
                 "--stats", str(demo / "stats.json"), "--flavor", "cost_effective"])
    out, err = capsys.readouterr()
    return code, out, err, path


@pytest.mark.parametrize("value,shown", [(1e308, "1e+308"), (1e300, "1e+300"), (10_000_000, "10000000.0")],
                         ids=["1e308", "1e300", "ten_million"])
def test_select_refuses_the_probes_prices_on_one_error_line(demo, tmp_path, capsys, value, shown):
    code, out, err, path = _select(demo, tmp_path, value, capsys)
    assert code == 2 and out == ""
    [line] = err.splitlines()
    assert line.startswith(f"error: {path}: invalid model row {{'id': 'demo/birch-nano', ")
    assert line.endswith(": " + _words("price_in", shown))


@pytest.mark.parametrize("value,cost", [(75, "0.075100"), (CEILING, "1000.000100")], ids=["75", "the_ceiling"])
def test_select_still_prices_a_row_at_or_below_the_ceiling(demo, tmp_path, capsys, value, cost):
    code, out, err, _ = _select(demo, tmp_path, value, capsys)
    assert code == 0 and err == ""
    assert "primary:   demo/atlas-mid" in out
    [line] = [x for x in out.splitlines() if x.startswith("demo/birch-nano ")]
    assert line.split()[4:6] == [cost, cost]


# --- the code --------------------------------------------------------------------------------------------------------

def test_the_code_checks_the_ceiling_once_the_model_is_built_and_before_the_at_check():
    assert registry_module._PRICE_CEILING == CEILING
    assert registry_module._TIER_PRICES == tuple(TIER_PRICES)
    source = inspect.getsource(Registry.load)
    call = "_check_price_ceiling(base)  # DESIGN 4.1 v1.1202: once built, so each price's form check comes first"
    assert source.count(call) == 1
    assert source.index("base = Model(") < source.index(call) < source.index('if "@" in base.id:')
    check = inspect.getsource(registry_module._check_price_ceiling)
    assert check.count('must be at most {_PRICE_CEILING} USD per 1M tokens, got {_shown(value)}') == 1  # nit 3
    doc = " ".join(registry_module._check_price_ceiling.__doc__.split())
    assert doc == ("Refuse a loaded row's model with a price above ``_PRICE_CEILING``, naming the first "
                   "(DESIGN 4.1 v1.1202).")


def test_the_package_keeps_its_names_and_readme_s_package_line_stays():
    assert len(model_routing.__all__) == 93
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1203 - ADDED_V1_1204 == 15_616 + ADDED_V1_1202 == 15_632  # from v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    lines = (ROOT / "model_routing" / "registry.py").read_text(encoding="utf-8").split("\n")
    assert len(lines) - 1 == 848 + ADDED_V1_1202
    assert all(len(x) <= 120 for x in lines if "v1.1202" in x or "_PRICE_CEILING" in x or "_TIER_PRICES" in x)
    assert "about 16,000 lines" in README.read_text(encoding="utf-8").split("\n")[4]


# --- the spec --------------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1193_s_and_ends_4_1():
    lines, at, end = _block()
    start = max(i for i in range(at) if lines[i].startswith("- v1.1193 a model's id is a non-empty string "))
    assert all(x.startswith("  - ") for x in lines[start + 1:at])
    assert lines[at - 1].startswith("  - Tests (tests/test_model_id_v1_1193.py): ")
    assert lines[end] == "" and lines[end + 1] == "### 4.2 Task (`tasks.py`)"
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head].startswith("### 4.1 ")
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Why a ceiling and not another formula", "  - Why `Registry.load` and not `Model`",
        "  - Order and message", "  - No major version", "  - Not in this version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_price_ceiling_v1_1202.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and x.isascii()


def test_the_block_states_the_probe_the_bound_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("with `demo/birch-nano`'s `price_in` at `1e308` exited 0 with `inf` in that row's `list_cost` and "
                  "`routing_cost` columns, at `1e300` with a cost 305 characters long in each, and at `10000000` with "
                  "`10000.000100`",
                  "`anthropic/claude-opus-5.5`'s `price_out` at `1e308` loaded, that model's `cost(11001, 1000)` `inf`",
                  "1000000 itself is taken.", "is at most `2**54` USD, about `1.8e16`",
                  "over 13,000 times the highest price the bundled models.json holds (75, a tier's `price_out`)",
                  "`<name> must be at most 1000000 USD per 1M tokens, got <value>`",
                  "a tier's price named `price_tiers[<index>].<name>`", "keeps its 93 names",
                  "`select`'s `prompt_tokens` (5.2 v1.507) enters no price"):  # review iter-1206 should-fix 3
        assert words in text, words
    assert 75 * 13_000 < CEILING and 2 ** 53 * CEILING * 2 / 1_000_000 == 2 ** 54 and 1.7e16 < 2 ** 54 < 1.9e16


def test_the_v1_1155_item_ends_with_v1_1202s_sentence():
    prefix = "  - Not in this version: a tier price that is a finite float but so large that a call's cost is not, "
    [line] = [x for x in _lines() if x.startswith(prefix)]
    assert line.endswith("is still taken, as a model's own price is (v1.976). From v1.1202 `Registry.load` refuses a "
                         "row holding a price above 1000000, a tier's included, while `PriceTier(...)` and `Model(...)` "
                         "built in code still take one (v1.1202 below; " + MARK + ").")


def test_the_mark_appears_twice():
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 2  # the v1.1155 item and the block's Restated item


LINE = ("- v1.1202 (2027-01-02): spec, code and tests (4.1, row REG4, SCOUT iter 1040 probe). `Registry.load` refuses "
        "a row any of whose prices, a tier's, a cache price and a batch price included, is above 1000000 USD per 1M "
        "tokens, naming the price, once the row's `Model` is built, where a finite price such as `1e308` loaded and "
        "`select` showed `inf` as that model's `list_cost` and `routing_cost`; `Model(...)` and `PriceTier(...)` built "
        "in code still take any finite price `>= 0`.")
CLAUSE = ("v1.1202, spec, code and tests: `Registry.load` refuses a row any of whose prices is above 1000000 USD per "
          "1M tokens, naming the price, where a finite price such as `1e308` loaded and `select` showed `inf` as that "
          "model's list and routing cost (row REG4)")


def test_the_changelog_holds_v1_1202_and_its_clause_comes_second_in_the_status_line():
    # named test_the_changelog_ends_with_v1_1202_and_the_status_line_leads_with_it until v1.1203 (row CAL2),
    # whose line follows it and whose clause leads
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-3] == LINE
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1202 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert status.count("(row CAL2); " + CLAUSE + "; v1.1201, spec, code and tests: ") == 1  # from v1.1203 (row CAL2)
    assert status.endswith("(row STATSKEY1)" + END) and "(row PROMEX1)" not in status and "; v1.1197, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
