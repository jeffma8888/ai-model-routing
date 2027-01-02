"""DESIGN 4.1 v1.1155 (row TIER1, SCOUT iter 1150 probe; 4.1 v1.212, v1.779, v1.976): a price tier's `price_in` or
`price_out` that is an `int` too large for a float is refused as `ValueError` in v1.212's words, as its batch prices
(v1.779) and a model's own prices (v1.976) are, so `Registry.load` names the file and the row and `model-routing
select --registry` prints one `error:` line, exit 2, where both ended in `OverflowError`. Committed ahead of the code
(v1.1155 red commit).
"""

import contextlib
import inspect
import io
import json
import math
import re
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, Registry
from model_routing.cli import main
from model_routing.registry import PriceTier

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
BUNDLED = ROOT / "model_routing" / "data" / "models.json"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
TIERED = "anthropic/claude-haiku-5.5"
TASK = "faithfulness_judge"
WORDS = " must be a finite number >= 0, got "
HUGE = [10 ** 309, 10 ** 400]
CLAUSE = ("v1.1155, spec, code and tests: a price tier's `price_in` or `price_out` that is an `int` too large for a "
          "float is refused as `ValueError` in v1.212's words, as its batch prices are, so `Registry.load` names the "
          "file and the row and `select --registry` exits 2, where both ended in `OverflowError` (row TIER1)")
LINE = ("- v1.1155 (2026-12-29): spec, code and tests (4.1, row TIER1). A price tier's `price_in` or `price_out` that "
        "is an `int` too large for a float is refused as `ValueError`, `<name> must be a finite number >= 0, got "
        "<value>`, as its batch prices and a row's own prices are, so `Registry.load` names the file and the row and "
        "`model-routing select --registry` prints one `error:` line, exit 2, where both ended in `OverflowError`.")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith("- v1.1155 ")]
    assert len(at) == 1
    end = at[0] + 1
    while lines[end].startswith("  - "):
        end += 1
    return at[0], lines[at[0]:end]


def _bundled():
    return json.loads(BUNDLED.read_text(encoding="utf-8"))


def _tiered_row(doc):
    rows = [r for r in doc["models"] if r["id"] == TIERED]
    assert len(rows) == 1 and len(rows[0]["price_tiers"]) == 1
    return rows[0]


def _write(tmp_path, change):
    doc = _bundled()
    change(_tiered_row(doc))
    path = tmp_path / "models.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _set_tier(key, value):
    def change(row):
        row["price_tiers"][0][key] = value
    return change


def _run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


@pytest.mark.parametrize("name", ["price_in", "price_out"])
@pytest.mark.parametrize("value", HUGE, ids=["10**309", "10**400"])
def test_a_tier_price_past_a_floats_range_is_refused_in_v1_212s_words(name, value):
    prices = {"price_in": 1.0, "price_out": 2.0, name: value}
    with pytest.raises(ValueError) as info:
        PriceTier(1000, prices["price_in"], prices["price_out"])
    assert str(info.value) == f"{name}{WORDS}{value!r}"
    assert info.value.__context__ is None and info.value.__cause__ is None


def test_both_prices_past_a_floats_range_are_refused_naming_price_in():
    with pytest.raises(ValueError) as info:
        PriceTier(1000, 10 ** 400, 10 ** 400)
    assert str(info.value) == f"price_in{WORDS}{10 ** 400!r}"


def test_above_input_tokens_is_still_checked_first():
    with pytest.raises(ValueError) as info:
        PriceTier(0, 10 ** 400, 2.0)
    assert str(info.value) == "above_input_tokens must be an int >= 1, got 0"


@pytest.mark.parametrize("name", ["price_in", "price_out"])
def test_an_int_a_float_holds_is_still_taken_as_its_float(name):
    prices = {"price_in": 1.0, "price_out": 2.0, name: 10 ** 300}
    tier = PriceTier(1000, prices["price_in"], prices["price_out"])
    value = getattr(tier, name)
    assert type(value) is float and value == 1e300


@pytest.mark.parametrize("name", ["price_in", "price_out"])
@pytest.mark.parametrize("value", [-1, math.nan, math.inf, -math.inf, True, "1", None],
                         ids=["minus-one", "nan", "inf", "minus-inf", "true", "str", "none"])
def test_each_control_value_keeps_its_words(name, value):
    prices = {"price_in": 1.0, "price_out": 2.0, name: value}
    with pytest.raises(ValueError) as info:
        PriceTier(1000, prices["price_in"], prices["price_out"])
    assert str(info.value) == f"{name}{WORDS}{value!r}"


@pytest.mark.parametrize("name", ["price_in", "price_out"])
@pytest.mark.parametrize("value", HUGE, ids=["10**309", "10**400"])
def test_registry_load_names_the_file_and_the_row(tmp_path, name, value):
    path = _write(tmp_path, _set_tier(name, value))
    with pytest.raises(ValueError) as info:
        Registry.load(path)
    message = str(info.value)
    assert message.startswith(f"{path}: invalid model row {{'id': '{TIERED}', ")
    assert message.endswith(f": {name}{WORDS}{value!r}")
    assert isinstance(info.value.__cause__, ValueError)
    assert not isinstance(info.value.__cause__, OverflowError)


@pytest.mark.parametrize("name", ["price_in", "price_out"])
@pytest.mark.parametrize("value", HUGE, ids=["10**309", "10**400"])  # review iter-1152 should-fix 1
def test_select_prints_one_error_line_and_exits_2(tmp_path, name, value):
    path = _write(tmp_path, _set_tier(name, value))
    code, out, err = _run(["select", TASK, "--registry", str(path)])
    assert code == 2 and out == ""
    assert err.count("\n") == 1 and err.endswith("\n")
    assert err.startswith(f"error: {path}: invalid model row {{'id': '{TIERED}', ")
    assert err.rstrip("\n").endswith(f": {name}{WORDS}{value!r}")
    assert "Traceback" not in err and "OverflowError" not in err


@pytest.mark.parametrize("change, field, value", [
    (_set_tier("price_in", -1), "price_in", -1),
    (lambda row: row["price_tiers"][0].update(batch_price_in=10 ** 400, batch_price_out=1.0),
     "batch_price_in", 10 ** 400),
    (lambda row: row.update(price_in=10 ** 400), "price_in", 10 ** 400),
], ids=["tier-price-minus-one", "tier-batch-price", "row-price"])
def test_the_probe_controls_are_still_refused_naming_the_row(tmp_path, change, field, value):
    path = _write(tmp_path, change)
    with pytest.raises(ValueError) as info:
        Registry.load(path)
    message = str(info.value)
    assert message.startswith(f"{path}: invalid model row {{'id': '{TIERED}', ")
    assert message.endswith(f": {field}{WORDS}{value!r}")  # review iter-1152 nit 2
    code, out, err = _run(["select", TASK, "--registry", str(path)])
    assert code == 2 and out == "" and err.startswith("error: ") and err.count("\n") == 1
    assert err == f"error: {message}\n"


def _limit():
    limit = sys.get_int_max_str_digits()
    if limit == 0:
        pytest.skip("no limit for int string conversion in this interpreter")
    return limit


def test_an_int_of_the_repr_limits_digits_is_refused_in_v1_212s_words():
    at = 10 ** (_limit() - 1)  # review iter-1152 must-fix 1
    with pytest.raises(ValueError) as info:
        PriceTier(1000, at, 2.0)
    assert str(info.value) == f"price_in{WORDS}{at!r}"


@pytest.mark.parametrize("name", ["price_in", "price_out"])
def test_one_digit_more_is_shown_by_shown_in_a_tier_as_in_a_models_own_price(name):
    # named test_one_digit_more_raises_the_interpreters_words_as_a_models_own_price_does until v1.1178 (row SHOWN2),
    # whose Model refusal shows such a price by _shown, and
    # test_one_digit_more_raises_the_interpreters_words_and_a_models_own_price_is_shown_by_shown until v1.1182
    # (row SHOWN12), whose PriceTier refusal shows it so too, where the interpreter's digit-limit words were pinned
    limit = _limit()
    prices = {"price_in": 1.0, "price_out": 2.0, name: 10 ** limit}
    with pytest.raises(ValueError) as info:
        PriceTier(1000, prices["price_in"], prices["price_out"])
    assert str(info.value) == f"{name}{WORDS}a value of type int whose repr raised"  # from v1.1182 (row SHOWN12)
    with pytest.raises(ValueError) as info:
        Model(id="v/a", family="v", context_window=8000, **prices)
    assert str(info.value) == f"{name}{WORDS}a value of type int whose repr raised"  # from v1.1178 (row SHOWN2)


def test_a_file_that_holds_such_a_number_is_refused_as_not_json(tmp_path):
    limit = _limit()
    path = _write(tmp_path, _set_tier("price_out", 987654.25))  # a placeholder no other value of the file holds
    text = path.read_text(encoding="utf-8")
    assert text.count("987654.25") == 1
    path.write_text(text.replace("987654.25", "1" + "0" * limit), encoding="utf-8")
    with pytest.raises(ValueError) as info:
        Registry.load(path)
    assert re.match(re.escape(f"{path}: not JSON: Exceeds the limit ({limit}") + r"( digits)?\) for integer string ",
                    str(info.value))


def test_the_bundled_file_still_loads_with_its_tier():
    registry = Registry.load(BUNDLED)
    model = registry.get(TIERED)
    assert len(model.price_tiers) == 1
    tier = model.price_tiers[0]
    assert all(type(getattr(tier, k)) is float and math.isfinite(getattr(tier, k)) for k in ("price_in", "price_out"))


def test_the_code_catches_the_overflow_for_the_tiers_own_prices():
    source = inspect.getsource(PriceTier.__post_init__)
    prices = source[source.index('for name in ("price_in", "price_out"):'):source.index("for name in _BATCH_PRICES:")]
    assert "finite = _is_price(value)" in prices
    assert "except OverflowError:" in prices and "DESIGN 4.1 v1.1155" in prices
    assert source.count("except OverflowError:") == 2


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def test_the_block_follows_v1_1128s_tests_item_and_v1_1159s_follows_it():
    # named test_the_block_ends_4_1_after_v1_1128s_tests_item until v1.1159 (row OUTC2), whose block follows it
    at, block = _block()
    lines = _lines()
    assert lines[at - 1].startswith("  - Tests (tests/test_scope_misses_v1_1128.py): ")
    assert lines[at + len(block)].startswith("- v1.1159 an outcome row's cost past a float's range (row OUTC2, ")  # from v1.1159 (row OUTC2)
    assert block[0].startswith("- v1.1155 a price tier's prices past a float's range (row TIER1, SCOUT iter 1150 "
                               "probe; 4.1 v1.212, v1.779, v1.976): to v1.1154 `PriceTier` checked ")
    heads = [x.split(":")[0] for x in block[1:]]
    assert heads == ["  - Rule", "  - Order", "  - Messages", "  - No major version", "  - Not in this version",
                     "  - Unchanged", "  - Code", "  - Tests (tests/test_tier_prices_overflow_v1_1155.py)"]
    text = "\n".join(block)
    assert _no_dash(text) and all(len(x.encode("utf-8")) <= 6000 for x in block)


def test_the_block_states_the_words_the_code_gives():
    _, block = _block()
    text = "\n".join(block)
    for words in ("`OverflowError: int too large to convert to float`", "`PriceTier(1000, 10**400, 2.0)` raised "
                  "`OverflowError`", "ended in a Python traceback, exit 1", "a tier `price_in` of -1, a tier "
                  "`batch_price_in` of `10**400` and a row `price_in` of `10**400` were each refused naming the file "
                  "and the row, exit 2", "`<name> must be a finite number >= 0, got <value!r>`",
                  "`<path>: invalid model row <row!r>: price_in must be a finite number >= 0, got <value>`",
                  "prints that message on one `error:` line on stderr, exit 2, nothing on stdout",
                  "are both past a float's range is refused naming `price_in`",
                  "`10**300`, is still taken and stored as its `float`",
                  "`1e308` on a call of 1,001 input tokens", "keeps its 93 names",
                  "`Exceeds the limit (4300) for integer string conversion` on 3.10 and `Exceeds the limit (4300 "
                  "digits) ...` from 3.11, from that `!r`, naming no field",
                  "refuses a file that holds such a number as `<path>: not JSON: ...` before any check"):
        assert text.count(words) == 1, words


def test_the_not_in_this_version_item_holds():
    tier = PriceTier(1000, 1e308, 2.0)
    assert tier.price_in == 1e308 and 1001 * tier.price_in == math.inf


def test_the_changelog_holds_v1_1155_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1155_and_the_status_line_leads_with_it until v1.1156 (row TASKTOK1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1155_and_its_clause_comes_second_in_the_status_line until v1.1159 (row OUTC2),
    # whose clause made v1.1155's the line's last, and
    # test_the_changelog_holds_v1_1155_and_its_clause_ends_the_status_line until v1.1160 (row EVTOK1),
    # whose clause pushed v1.1155's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-50] == LINE
    assert line[-51].startswith("- v1.1154 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1155 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row TASKTOK1); v1.1155, " not in status and CLAUSE not in status  # from v1.1160 (row EVTOK1), whose clause pushed v1.1155's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row TASK5)" not in status and "; v1.1150, " not in status  # from v1.1204 (row CL1)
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
