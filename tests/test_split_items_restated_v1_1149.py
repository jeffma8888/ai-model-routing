"""DESIGN 12.2 v1.1149 (row SPLIT1a, review iter-1141 should-fix 1 and 2, nits 1 to 4 and 6): v1.1146's block said a
fraction refused by v1.1145 keeps its words, which holds for the template and, for a built-in `float`, `int` or bool,
the whole message, but the value moved from its `str` to its `repr`, so `Fraction(3, 2)` reads `got Fraction(3, 2)`
where it read `got 3/2`; and it rested the refusal of a `str` as `items` on the annotation `Iterable[str]`, which a
`str` meets, where the ground is 12.2's item IDs. The Rule, Unchanged and No major version items say so, and which
seeds `int(seed)` keeps.

No function, message or output changes: each test here passes on v1.1146's model_routing/ but those that pin this
version's words.
"""

import hashlib
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path

import pytest

from model_routing import split_items

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
ITEMS = [f"q{i:02d}" for i in range(8)]
WORDS = "calibration_fraction must be in (0, 1), got "
MARK = "restated at v1.1149, row SPLIT1a, review iter-1141 "
RULE = ("so it is finite and every value v1.1145 refused is refused first, in its words (v1.3's words, the value now "
        "shown by its `repr`, as the Messages item says, where v1.1145 showed its `str`: the two agree for a built-in "
        "`float`, `int` or bool and a subclass that keeps their display, each of which keeps its whole message but "
        "for an `int` too long for `repr`, and "
        "differ for a `Fraction`, a `Decimal` and a subclass that gives them apart, numpy 2's `float64` say, so "
        "`Fraction(3, 2)` reads `got Fraction(3, 2)` where it read `got 3/2` and `Decimal(\"2\")` `got Decimal('2')` "
        "where it read `got 2`; and `Decimal(\"NaN\")`, whose comparison ended in `decimal.InvalidOperation` to "
        "v1.1145, is refused in these words, `got Decimal('NaN')`; " + MARK + "should-fix 1, nit 3); its `seed`")
UNCHANGED = ("a fraction refused by v1.1145 keeps its words, but for an `int` too long for `repr` (v1.3's words, and "
             "its whole message wherever its `str` is its `repr`, as for a built-in `float`, `int` or bool or a "
             "subclass that keeps their display, any other now shown by its `repr`, as the Rule item says; " + MARK
             + "should-fix 1);")
GROUND = ("relied on no promise (for a `str` as `items` the ground is 12.2's item IDs, not the annotation, which a "
          "`str` meets as an iterable of one-character `str`s: a `str` is one ID, not a collection of them, as 7 "
          "v1.1144 refuses a `str` as `messages`, whose items are characters, while a `bytes` or `bytearray` yields "
          "`int`s, outside the annotation; and the `float` annotation's ground covers any other number that is no "
          "`int` or `float`, numpy's `float32(0.5)` say, which v1.1145 took; " + MARK + "should-fix 2, nit 4).")
SEEDS = ("Such a caller passes `int(seed)` (which keeps v1.1145's split wherever the seed's text is its `int`'s, as "
         "for `\"1\"`, `\"-3\"`, `Decimal(\"1\")` or `Fraction(1, 1)`; v1.1145 split `True`, `1.5`, `\"01\"` and "
         "None by a text no `int` has, so `int(True)`, `int(1.5)` and `int(\"01\")`, seed 1, give a split that need "
         "not be that one, and `int(None)` raises; " + MARK + "nit 2), a list of IDs")
RESTATED = ("From v1.1149 (row SPLIT1a, review iter-1141 should-fix 1 and 2, nits 1 to 4) the Rule and Unchanged items "
            "each gain a parenthesis on a refused fraction's message and the No major version item two, on the ground "
            "of the `str` refusal and on the seeds `int(seed)` keeps; the v1.3 sentence's parenthesis, v1.1146's "
            "CHANGELOG line and its Status clause stay as written, though a bool fraction was refused before in the "
            "same words, `True` being 1 and `False` 0, so only one that is no `int` or `float` is newly refused (nit "
            "1), and the clause leaves out `bytearray` (nit 7). Review iter-1144 (should-fix 1 and 2, nit 1) made the "
            "message and seed parentheses state their conditions, a `str` that is the `repr` and a text that is the "
            "`int`'s, before v1.1149 was pushed.")
CODE = ("From v1.1149 (row SPLIT1a, review iter-1141 should-fix 1 and 2, nits 2, 3, 4 and 6) "
        "tests/test_split_items_restated_v1_1149.py: each restated item and its mark; a `Fraction(3, 2)`, "
        "`Decimal(\"2\")`, `Decimal(\"Infinity\")` and a `float` subclass whose `str` and `repr` differ each refused "
        "by its `repr`, where v1.1145's check showed its `str`; a built-in `float`, `int` or bool, and a subclass that "
        "keeps their display, in v1.1145's whole message; `Decimal(\"NaN\")` and a number of its own type that v1.1145's comparison took, each refused in the "
        "words; the seeds whose `int` keeps v1.1145's split; the probe's split of `\"abcd\"`, as a list, against its "
        "literal; the CHANGELOG line and the Status line. Nit 5, that a test needs the interpreter's int-to-text "
        "limit, is a note the review gave no fix.")
CLAUSE = ("v1.1149, docs and tests: DESIGN 12.2's v1.1146 block says a refused fraction is now shown by its `repr`, so "
          "`Fraction(3, 2)` reads `got Fraction(3, 2)` where it read `got 3/2`, and rests the refusal of a `str` as "
          "`items` on 12.2's item IDs (row SPLIT1a)")
LINE = ("- v1.1149 (2026-12-27): docs and tests (12.2, row SPLIT1a, review iter-1141 should-fix 1 and 2, nits 1 to 4 "
        "and 6). DESIGN 12.2's v1.1146 block says a refused fraction keeps v1.3's words but is shown by its `repr`, so "
        "one whose `str` is its `repr` keeps its whole message, but for an `int` too long for `repr`, and "
        "`Fraction(3, 2)` reads `got Fraction(3, 2)` where it read `got 3/2`, rests the refusal of a `str` as `items` on 12.2's item IDs, since a `str` is an "
        "`Iterable[str]`, and says which seeds `int(seed)` keeps. No function, message or output changes.")


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _section_12_2():
    lines = _lines()
    a = lines.index("### 12.2 Split")
    b = next(i for i in range(a + 1, len(lines)) if lines[i].startswith("### "))
    return lines[a:b]


def _one(prefix, text):
    """The one line of DESIGN 12.2 that starts with ``prefix`` and holds ``text`` once."""
    found = [x for x in _section_12_2() if x.startswith(prefix) and text in x]
    assert len(found) == 1, prefix
    assert found[0].count(text) == 1
    return found[0]


def _v1_1145_check(f):
    """v1.1145's `_check_fraction`, from its two lines: the range alone, the value shown by its `str`."""
    if not 0.0 < f < 1.0:
        raise ValueError(f"{WORDS}{f}")


def _refused(fraction):
    with pytest.raises(ValueError) as raised:
        split_items(ITEMS, 1, fraction)
    return str(raised.value)


def _by_text(items, seed):
    """v1.1145's split of ``items`` at 0.5 by ``seed``'s text, `f"{seed}:{item}"`, whatever its type."""
    cal = [i for i in sorted(set(items))
           if int.from_bytes(hashlib.sha256(f"{seed}:{i}".encode("utf-8")).digest()[:8], "big") < 0.5 * 2 ** 64]
    return tuple(cal), tuple(i for i in sorted(set(items)) if i not in cal)


class Apart(float):
    """A `float` subclass whose `str` and `repr` differ, as numpy 2's `float64` gives `2.0` and `np.float64(2.0)`."""

    def __repr__(self):
        return f"Apart({float(self)!r})"

    def __str__(self):
        return float.__repr__(self)


class Half:
    """A number of its own type, no `int` or `float`, that compares as 0.5 does (numpy's `float32(0.5)`, say)."""

    def __lt__(self, other):
        return 0.5 < other

    def __gt__(self, other):
        return 0.5 > other

    def __repr__(self):
        return "Half()"


# --- should-fix 1: what a refused fraction's message keeps and what changes ----------------------------------------------

@pytest.mark.parametrize("fraction, was, now", [
    (Fraction(3, 2), "3/2", "Fraction(3, 2)"),
    (Decimal("2"), "2", "Decimal('2')"),
    (Decimal("Infinity"), "Infinity", "Decimal('Infinity')"),
    (Fraction(0), "0", "Fraction(0, 1)"),
    (Decimal("-1"), "-1", "Decimal('-1')"),
    (Apart(2.0), "2.0", "Apart(2.0)"),
])
def test_a_refused_value_whose_str_and_repr_differ_is_now_shown_by_its_repr(fraction, was, now):
    with pytest.raises(ValueError) as old:
        _v1_1145_check(fraction)
    assert str(old.value) == WORDS + was
    assert _refused(fraction) == WORDS + now
    assert str(fraction) == was and repr(fraction) == now


@pytest.mark.parametrize("fraction", [2, 0, 1, -1, 1.5, -0.5, 0.0, 1.0, float("nan"), float("inf"), float("-inf"),
                                      True, False, 10 ** 400])
def test_a_built_in_float_int_or_bool_keeps_v1_1145s_whole_message(fraction):
    with pytest.raises(ValueError) as old:
        _v1_1145_check(fraction)
    assert _refused(fraction) == str(old.value) == WORDS + str(fraction) == WORDS + repr(fraction)


class PlainFloat(float):
    pass


class PlainInt(int):
    pass


@pytest.mark.parametrize("fraction", [PlainFloat(2), PlainFloat(-0.5), PlainInt(2), PlainInt(0)])
def test_a_subclass_that_keeps_the_built_in_display_keeps_v1_1145s_whole_message(fraction):
    # review iter-1144 should-fix 1: a refused value keeps it wherever its `str` is its `repr`, not only a built-in
    with pytest.raises(ValueError) as old:
        _v1_1145_check(fraction)
    assert type(fraction) not in (float, int) and str(fraction) == repr(fraction)
    assert _refused(fraction) == str(old.value) == WORDS + str(fraction)


def test_a_bool_was_refused_in_the_same_words_before_v1_1146():
    for fraction in (True, False):
        with pytest.raises(ValueError, match=f"^calibration_fraction must be in \\(0, 1\\), got {fraction}$"):
            _v1_1145_check(fraction)
        assert _refused(fraction) == WORDS + str(fraction)


def test_decimal_nan_ended_in_invalid_operation_and_is_refused_in_the_words():
    with pytest.raises(InvalidOperation):
        _v1_1145_check(Decimal("NaN"))
    assert _refused(Decimal("NaN")) == WORDS + "Decimal('NaN')"


def test_a_number_of_its_own_type_v1_1145_took_is_refused_in_the_words():
    assert 0.0 < Half() < 1.0
    _v1_1145_check(Half())
    assert _refused(Half()) == WORDS + "Half()"


# --- nit 2: the seeds whose `int` keeps v1.1145's split ----------------------------------------------------------------

@pytest.mark.parametrize("seed", ["1", "-3", "10", "0", Decimal("1"), Fraction(1, 1), Decimal("-3")])
def test_int_of_a_seed_whose_text_is_its_ints_keeps_v1_1145s_split(seed):
    # named test_int_of_an_ints_own_text_keeps_v1_1145s_split, of str seeds alone, until review iter-1144
    # should-fix 2 (in v1.1149): a Decimal or Fraction whose text is its int's keeps the split too
    assert str(int(seed)) == str(seed)
    assert split_items(ITEMS, int(seed)) == _by_text(ITEMS, seed)


@pytest.mark.parametrize("seed", [True, 1.5, "01"])
def test_int_of_another_seed_gives_seed_1s_split_not_the_one_by_its_text(seed):
    assert int(seed) == 1
    assert split_items(ITEMS, int(seed)) == split_items(ITEMS, 1) == _by_text(ITEMS, 1)
    assert _by_text(ITEMS, seed) != _by_text(ITEMS, 1)
    with pytest.raises(ValueError, match="^seed must be an integer, got "):
        split_items(ITEMS, seed)


def test_int_of_none_raises():
    with pytest.raises(TypeError):
        int(None)


# --- nit 6: the probe's split of "abcd", against its literal -------------------------------------------------------------

def test_the_probe_letters_as_a_list_split_as_the_probe_literal_says():
    assert split_items(list("abcd"), 1) == (("a", "b", "d"), ("c",))
    assert "(`split_items(\"abcd\", 1)` gave `(('a', 'b', 'd'), ('c',))`)" in _section_12_2()[3]


# --- should-fix 2 and the spec ------------------------------------------------------------------------------------------

def test_a_str_meets_the_annotation_so_the_ground_is_the_item_ids():
    from collections.abc import Iterable
    assert isinstance("abcd", Iterable) and all(isinstance(c, str) for c in "abcd")
    assert not any(isinstance(b, str) for b in b"ab")
    with pytest.raises(ValueError, match="^items must be an iterable of item IDs, got str$"):
        split_items("abcd", 1)


def test_the_rule_and_unchanged_items_say_what_a_refused_fractions_message_keeps():
    _one("  - Rule: from v1.1146 `split_items` checks, in this order, ", RULE)
    _one("  - Unchanged: the split of an `int` seed and a `float` fraction in (0, 1), ", UNCHANGED)


def test_the_no_major_version_item_rests_the_str_refusal_on_the_item_ids_and_limits_int_seed():
    line = _one("  - No major version: no name, signature or default changes, ", GROUND)
    assert line.count(SEEDS) == 1 and line.index(GROUND) < line.index(SEEDS)
    assert line.endswith("`float(fraction)`, the last giving v1.1145's split for 1/2, whose float is exact.")


def test_the_restated_and_code_items_name_this_version_and_end_with_it():
    assert _one("  - Restated in place: 12.2's v1.3 sentence on a `calibration_fraction` outside (0, 1) ",
                RESTATED).endswith(RESTATED)
    assert _one("  - Code and tests: `_check_fraction` (model_routing/evaluate.py) gains the type and bool check ",
                CODE).endswith(CODE)


def test_each_mark_is_in_12_2_once_per_restated_place():
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count(MARK) == 4
    section = _section_12_2()
    assert sum(x.count(MARK) for x in section) == 4
    assert sum(1 for x in section if MARK in x) == 3
    for line in section:
        assert _no_dash(line) and line.isascii() and len(line.encode("utf-8")) <= 6000
    assert sum(len(x.encode("utf-8")) + 1 for x in section) <= 16_000


def test_the_v1_3_sentence_and_v1_1146s_changelog_line_stay_as_written():
    section = _section_12_2()
    assert section[2] == ("- `calibration_fraction` outside the open interval (0, 1) raises `ValueError` (from v1.1146 "
                          "so does one that is no `int` or `float` or is a bool, and `split_items` checks its `seed` "
                          "and its `items` too, v1.1146 below; restated at v1.1146, row SPLIT1)")
    changelog = CHANGELOG.read_text(encoding="utf-8").split("\n")
    [v1_1146] = [x for x in changelog if x.startswith("- v1.1146 ")]
    assert "a `calibration_fraction` that is no `int` or `float` or is a bool, naming each value" in v1_1146


# --- the CHANGELOG line and the Status line -------------------------------------------------------------------------

def test_the_changelog_holds_v1_1149_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1149_and_the_status_line_leads_with_it until v1.1150 (row TASK5),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1149_and_its_clause_comes_second_in_the_status_line until v1.1153 (row RW2a),
    # whose clause made v1.1149's the line's last, and
    # test_the_changelog_holds_v1_1149_and_its_clause_ends_the_status_line until v1.1154 (row RW2b),
    # whose clause pushed v1.1149's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-56] == LINE
    assert line[-57].startswith("- v1.1148 (2026-12-27): ")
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
    assert sum(x.startswith("- v1.1149 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row TASK5); v1.1149, " not in status and CLAUSE not in status  # from v1.1154 (row RW2b), whose clause pushed v1.1149's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row EST1)" not in status and "; v1.1144, " not in status  # from v1.1204 (row CL1)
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
