"""DESIGN 12.2 v1.1146 (row SPLIT1, SCOUT iter 1060 probe; 12.3, 13.9): `split_items` checks, in this order, its
`calibration_fraction`, an `int` or `float` that is not a bool and lies in (0, 1), its `seed`, an `int` that is not a
bool, as `evaluate` checks each of its seeds, and its `items`, no `str`, `bytes` or `bytearray`, each refusal a
`ValueError` naming the value (the type, for `items`). To v1.1145 a seed of `"1"` gave seed 1's split, a fraction of
`"0.5"` ended in a comparison's bare `TypeError` and `"abcd"` was split letter by letter. `evaluate` and
`evaluate_delegation` share the fraction check. Committed ahead of the code (v1.1146 red commit).
"""

import hashlib
import importlib
import inspect
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from model_routing import Outcome, evaluate, split_items
from test_delegation_eval import run as run_delegation

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
ITEMS = [f"q{i:02d}" for i in range(8)]
SPLIT_1 = (("q00", "q01", "q02", "q03", "q06", "q07"), ("q04", "q05"))  # seed 1 at 0.5, by v1.1145 (the probe)
BIG = 10 ** 5000
RULE = ("- `calibration_fraction` outside the open interval (0, 1) raises `ValueError` (from v1.1146 so does one that "
        "is no `int` or `float` or is a bool, and `split_items` checks its `seed` and its `items` too, v1.1146 below; "
        "restated at v1.1146, row SPLIT1)")
PREFIXES = ["- v1.1146 split arguments (row SPLIT1, SCOUT iter 1060 probe; 12.3, 13.9): to v1.1145 `split_items` ",
            "  - Rule: from v1.1146 `split_items` checks, in this order, its `calibration_fraction`, ",
            "  - Messages: `calibration_fraction must be in (0, 1), got <value>`, v1.3's words, and `seed must be an "
            "integer, got <value>`, ",
            "  - Unchanged: the split of an `int` seed and a `float` fraction in (0, 1), ",
            "  - No major version: no name, signature or default changes, ",
            "  - Not in this version: an item that is no `str` is still split by its text ",
            "  - Restated in place: 12.2's v1.3 sentence on a `calibration_fraction` outside (0, 1) ",
            "  - Code and tests: `_check_fraction` (model_routing/evaluate.py) gains the type and bool check "]
CLAUSE = ("v1.1146, spec, code and tests: `split_items` refuses a `seed` that is no `int`, a `calibration_fraction` "
          "that is no `int` or `float` and a `str` or `bytes` as `items`, naming each, where a seed of `\"1\"` gave "
          "seed 1's split and a fraction of `\"0.5\"` ended in a bare `TypeError` (row SPLIT1)")
LINE = ("- v1.1146 (2026-12-27): spec, code and tests (12.2, row SPLIT1, SCOUT iter 1060 probe). `split_items` refuses "
        "a `seed` that is no `int` or is a bool, as `evaluate` refuses its seeds, a `calibration_fraction` that is no "
        "`int` or `float` or is a bool, naming each value, and a `str`, `bytes` or `bytearray` as `items`, naming its "
        "type, where a seed of `\"1\"` gave seed 1's split, a fraction of `\"0.5\"` ended in a bare `TypeError` and "
        "`\"abcd\"` was split letter by letter; `evaluate` and `evaluate_delegation` share the fraction check.")


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _shown(value):
    """The value as the refusal shows it: its repr, or the words for a repr that raises (an int past 4300 digits)."""
    try:
        return repr(value)
    except ValueError:
        return f"a value of type {type(value).__name__} whose repr raised"


def _by_hand(items, seed, fraction=0.5):
    """12.2's split, computed from its sentence: sha256 of f"{seed}:{item}", first 8 bytes, against fraction * 2**64."""
    cal = [i for i in sorted(set(items))
           if int.from_bytes(hashlib.sha256(f"{seed}:{i}".encode("utf-8")).digest()[:8], "big") < fraction * 2 ** 64]
    return tuple(cal), tuple(i for i in sorted(set(items)) if i not in cal)


def _outcomes():
    return [Outcome("judge", f"q{i:02d}", model, right, 0.1) for i in range(40)
            for model, right in (("fiction/a", True), ("fiction/b", False))]


class Name(str):
    pass


# --- the values taken, each split as at v1.1145 --------------------------------------------------------------------

def test_v1_1145s_split_of_an_int_seed_and_a_float_fraction_is_kept():
    assert split_items(ITEMS, 1) == SPLIT_1 == _by_hand(ITEMS, 1)
    for seed in (0, 1, 7, -3, 2 ** 70):
        for fraction in (0.25, 0.5, 0.75, 1e-9):
            assert split_items(ITEMS, seed, fraction) == _by_hand(ITEMS, seed, fraction)


@pytest.mark.parametrize("form", [tuple, set, frozenset, lambda x: (i for i in x), lambda x: dict.fromkeys(x, 0),
                                  lambda x: list(reversed(x)) + x])
def test_an_iterable_of_ids_that_is_no_str_or_bytes_is_split_as_a_list_is(form):
    assert split_items(form(ITEMS), 1) == SPLIT_1


def test_a_seed_that_is_an_int_subclass_other_than_bool_is_taken():
    class Seed(int):
        pass
    assert split_items(ITEMS, Seed(1)) == SPLIT_1


# --- the seed ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("seed", [None, True, False, 1.5, "1", float("nan"), 1.0, [1], b"1"])
def test_a_seed_that_is_no_int_or_is_a_bool_is_refused_naming_it(seed):
    with pytest.raises(ValueError) as raised:
        split_items(ITEMS, seed)
    assert str(raised.value) == f"seed must be an integer, got {seed!r}"


def test_the_probe_seed_of_text_1_no_longer_gives_seed_1s_split():
    with pytest.raises(ValueError, match=r"^seed must be an integer, got '1'$"):
        split_items(ITEMS, "1")
    assert split_items(ITEMS, 1) == SPLIT_1


# --- the fraction --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("fraction", ["0.5", None, Fraction(1, 2), Decimal("0.5"), [0.5], b"0.5"])
def test_a_fraction_that_is_no_int_or_float_is_refused_naming_it(fraction):
    with pytest.raises(ValueError) as raised:
        split_items(ITEMS, 1, fraction)
    assert str(raised.value) == f"calibration_fraction must be in (0, 1), got {fraction!r}"


@pytest.mark.parametrize("fraction", [float("nan"), float("inf"), float("-inf"), 0, 1, 0.0, 1.0, -0.5, 1.5, True,
                                      False, 2])
def test_a_fraction_v1_1145_refused_keeps_its_words(fraction):
    with pytest.raises(ValueError) as raised:
        split_items(ITEMS, 1, fraction)
    assert str(raised.value) == f"calibration_fraction must be in (0, 1), got {fraction}"


def test_an_int_fraction_too_long_for_repr_is_refused_in_the_words():
    with pytest.raises(ValueError) as raised:
        split_items(ITEMS, 1, BIG)
    assert str(raised.value) == f"calibration_fraction must be in (0, 1), got {_shown(BIG)}"


# --- the items -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("items", ["abcd", "", b"abcd", bytearray(b"ab"), Name("abcd")])
def test_a_str_or_bytes_as_items_is_refused_naming_its_type(items):
    with pytest.raises(ValueError) as raised:
        split_items(items, 1)
    assert str(raised.value) == f"items must be an iterable of item IDs, got {type(items).__name__}"


def test_the_probe_str_is_no_longer_split_letter_by_letter():
    with pytest.raises(ValueError, match=r"^items must be an iterable of item IDs, got str$"):
        split_items("abcd", 1)
    assert split_items(list("abcd"), 1) == _by_hand("abcd", 1)


# --- the order of the checks -----------------------------------------------------------------------------------------

def test_the_fraction_is_checked_first_then_the_seed_then_the_items():
    with pytest.raises(ValueError, match=r"^calibration_fraction must be in \(0, 1\), got '0\.5'$"):
        split_items("abcd", "1", "0.5")
    with pytest.raises(ValueError, match=r"^calibration_fraction must be in \(0, 1\), got 2$"):
        split_items("abcd", "1", 2)
    with pytest.raises(ValueError, match=r"^seed must be an integer, got '1'$"):
        split_items("abcd", "1")
    with pytest.raises(ValueError, match=r"^items must be an iterable of item IDs, got str$"):
        split_items("abcd", 1)


def test_split_items_calls_the_fraction_check_then_checks_the_seed_and_the_items():
    source = inspect.getsource(split_items)
    a = source.index("_check_fraction(calibration_fraction)")
    b = source.index("seed must be an integer, got ")
    c = source.index("items must be an iterable of item IDs, got ")
    d = source.index("hashlib.sha256(")
    assert a < b < c < d


# --- evaluate and evaluate_delegation share the fraction check ----------------------------------------------------------

@pytest.mark.parametrize("fraction", ["0.5", Fraction(1, 2), Decimal("0.5"), None])
def test_evaluate_refuses_a_fraction_that_is_no_int_or_float(fraction):
    with pytest.raises(ValueError) as raised:
        evaluate(_outcomes(), [0.5], seeds=[0], calibration_fraction=fraction, min_samples=1)
    assert str(raised.value) == f"calibration_fraction must be in (0, 1), got {fraction!r}"


def test_evaluate_checks_the_fraction_last_of_its_run_options_and_keeps_its_runs():
    with pytest.raises(ValueError, match=r"^bars must be distinct finite numbers in \[0, 1\]"):
        evaluate(_outcomes(), [2.0], seeds=[0], calibration_fraction="0.5", min_samples=1)
    with pytest.raises(ValueError, match=r"^confidence must be a finite number in \(0, 1\)"):
        evaluate(_outcomes(), [0.5], seeds=[0], calibration_fraction="0.5", min_samples=1, confidence=1.0)
    with pytest.raises(ValueError, match=r"^calibration_fraction must be in \(0, 1\), got True$"):
        evaluate(_outcomes(), [0.5], seeds=[0], calibration_fraction=True, min_samples=1)
    result = evaluate(_outcomes(), [0.5], seeds=[0], calibration_fraction=0.5, min_samples=1)
    assert result["config"]["calibration_fraction"] == 0.5


@pytest.mark.parametrize("fraction", ["0.5", Fraction(1, 2), Decimal("0.5")])
def test_evaluate_delegation_refuses_a_fraction_that_is_no_int_or_float(fraction):
    with pytest.raises(ValueError) as raised:
        run_delegation(calibration_fraction=fraction)
    assert str(raised.value) == f"calibration_fraction must be in (0, 1), got {fraction!r}"


def test_the_fraction_check_is_the_one_both_evaluators_read():
    module = importlib.import_module("model_routing.evaluate")
    run_options = inspect.getsource(module._check_run_options)
    assert run_options.rstrip().endswith("_check_fraction(calibration_fraction)")
    check = inspect.getsource(module._check_fraction)
    assert "isinstance(f, bool) or not isinstance(f, (int, float))" in check and "_shown(f)" in check


# --- Not in this version: what still behaves as at v1.1145 ---------------------------------------------------------------

def test_what_the_block_leaves_out_still_behaves_as_at_v1_1145():
    assert split_items([1, 2, 3], 1) == _by_hand([1, 2, 3], 1)  # an int item is split by its text
    with pytest.raises(TypeError, match="'<' not supported between instances of"):
        split_items(["a", 1], 1)
    with pytest.raises(TypeError, match="'NoneType' object is not iterable"):
        split_items(None, 1)


def test_a_seed_too_long_for_str_is_refused_naming_it_from_v1_1179():
    # held in test_what_the_block_leaves_out_still_behaves_as_at_v1_1145 as the interpreter's conversion error
    # until v1.1179 (row SHOWN3), which refuses it naming the seed (4.3 v1.1179)
    with pytest.raises(ValueError) as raised:
        split_items(ITEMS, BIG)
    assert str(raised.value) == "seed must be an integer whose text can be written, got " + _shown(BIG)


# --- the spec ----------------------------------------------------------------------------------------------------------

def test_the_v1_3_sentence_is_restated_in_place_and_the_block_follows_it():
    lines = _lines()
    i = lines.index("### 12.2 Split")
    assert lines[i + 1].startswith("- `split_items(items: Iterable[str], seed: int, calibration_fraction: float = 0.5)")
    assert lines[i + 2] == RULE
    block = lines[i + 3:i + 3 + len(PREFIXES)]
    for line, prefix in zip(block, PREFIXES):
        assert line.startswith(prefix)
    assert lines[i + 3 + len(PREFIXES)] == "" and lines[i + 4 + len(PREFIXES)].startswith("### 12.3 ")
    text = "\n".join(block)
    assert _no_dash(text + RULE) and max(len(x.encode("utf-8")) for x in block) <= 6000
    marked = [x for x in lines if "restated at v1.1146, row SPLIT1" in x]
    assert marked == [RULE, block[6]]  # the mark, and the Restated in place item that names it


def test_the_block_states_the_rule_messages_and_limits_the_tests_pin():
    lines = _lines()
    i = lines.index("### 12.2 Split") + 3
    lead, rule, messages, unchanged, major, not_in, _, code = lines[i:i + len(PREFIXES)]
    assert "a `seed` of None, `True`, `False`, `1.5`, `\"1\"` or NaN split the items by its text" in lead
    assert "(`split_items(\"abcd\", 1)` gave `(('a', 'b', 'd'), ('c',))`)" in lead
    assert "`'<' not supported between instances of 'float' and 'str'`" in lead
    assert ("its `seed`, an `int` that is not a bool, as 12.3 checks each of `evaluate`'s seeds; and its `items`, no "
            "`str`, `bytes` or `bytearray`. The first that fails raises `ValueError` and nothing is split.") in rule
    assert "`evaluate` and `evaluate_delegation` (13.9) refuse the same values, last of their run options (12.3)" in rule
    assert ("`items must be an iterable of item IDs, got <type>`, naming the type (`str`, `bytes` or `bytearray`)"
            in messages)
    assert "So the probe's `\"1\"` seed raises `ValueError: seed must be an integer, got '1'`." in messages
    assert "`model_routing.__all__` keeps its 93 names" in unchanged
    assert "by a `Fraction` or `Decimal` fraction, each taken by v1.1145 (the lead), relied on no promise" in major
    assert "an `items` that is no iterable, None or `5`, still ends in `set`'s `TypeError`" in not_in
    assert "(tests/test_split_items_v1_1146.py)" in code
    assert "- `calibration_fraction` as in 12.2" not in lines and "`calibration_fraction` as in 12.2;" in "\n".join(lines)


def test_the_exports_are_unchanged():
    import model_routing
    assert len(model_routing.__all__) == 93 and "split_items" in model_routing.__all__


# --- the CHANGELOG line and the Status line -------------------------------------------------------------------------

def test_the_changelog_holds_v1_1146_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1146_and_the_status_line_leads_with_it until v1.1147 (row CI38h),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1146_and_its_clause_comes_second_in_the_status_line until v1.1150 (row TASK5),
    # whose clause made v1.1146's the line's last, and
    # test_the_changelog_holds_v1_1146_and_its_clause_ends_the_status_line until v1.1151 (row TASK5a),
    # whose clause pushed v1.1146's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-59] == LINE
    assert line[-60].startswith("- v1.1145 (2026-12-27): ")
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
    assert sum(x.startswith("- v1.1146 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row CI38h); v1.1146, " not in status and CLAUSE not in status  # from v1.1151 (row TASK5a), whose clause pushed v1.1146's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row CI38f)" not in status and "; v1.1141, " not in status  # from v1.1204 (row CL1)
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
