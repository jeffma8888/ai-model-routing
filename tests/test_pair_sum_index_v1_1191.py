"""DESIGN 7 v1.1191 (row IDX2, review iter-1193 should-fix 2; 7 v1.678, v1.1186 and v1.1190): a pair harness's root
plus leaf sum of each kind is the `+` of the two sides' `operator.index` values, and it is the sum the attempt record
holds.

At v1.1190 `_pair_run` compared each kind's sum as `operator.index` read it, but the sum was `run[a] + run[b]`, the
sides' own `+`, and the executor wrote `counts[0] + counts[2]` and `counts[1] + counts[3]` to the record: a side
subclass whose `+` returns a float raised a bare `TypeError` from `operator.index`, naming neither the pair nor the
key, and one whose `+` returns 0 was taken with 0 written, even at two sides of `2**52 + 1`. From v1.1191 each sum is
`operator.index(root) + operator.index(leaf)`, checked against `2**53` in v1.1186's words and written as the record's
count. Committed ahead of the code (v1.1191 red commit): every test below that gives such a subclass, or reads the
docstring or the line count, fails on v1.1190.

From v1.1192 (row IDX3, review iter-1193 should-fix 1, review iter-1194 nit 2) the file also gives `LiarSum`, whose
comparisons lie and whose `+` returns its own type of the true sum: a sum taken as the sides' own `+` and compared as
given is a `LiarSum` never above `2**53`, so two sides of `2**52 + 1` would be taken with `2**53 + 2` written, and
their refusal tests the sum half of v1.1190's reading; and each subclass at two sides of `2**52`, the ceiling itself.
"""

import enum
import operator
from pathlib import Path

import pytest

from model_routing import executor as executor_module
from test_call_delegated_pair import BRIEF, decide
from test_call_delegated_pair import executor as delegated_executor
from test_call_pair import FIRST, SIDES
from test_call_pair import MESSAGES as PAIR_MESSAGES
from test_call_pair import executor as pair_executor
from test_readme import package_lines
from test_select_pair import LEAVES, ROOTS

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
CLAUSE = ("v1.1191, spec, code and tests: a pair harness's root plus leaf sum of each kind is the `+` of the two "
          "sides' `operator.index` values, the sum the attempt record holds, so a side subclass whose `+` returns a "
          "float or lies is summed at its true value, where the first raised a bare `TypeError` and the second had "
          "its false sum written (row IDX2)")
LINE = ("- v1.1191 (2027-01-01): spec, code and tests (7, row IDX2, review iter-1193 should-fix 2). A pair harness's "
        "root plus leaf sum of each kind is the `+` of the two sides' `operator.index` values, held to `2**53` in "
        "v1.1186's words and written as the attempt's `input_tokens` or `output_tokens`, so a side subclass whose "
        "`+` returns a float, which raised a bare `TypeError`, or lies, whose false sum was written, is summed at its "
        "true value.")
# each kind: its record key, its root side and its leaf side
KINDS = [("input_tokens", "root_input_tokens", "leaf_input_tokens"),
         ("output_tokens", "root_output_tokens", "leaf_output_tokens")]
ADDED_V1_1191 = 3  # the lines v1.1191's code adds to model_routing/*.py, all in executor.py (2148 to 2151)
ADDS = []  # each call of a subclass's `+`, by the subclass's name


class FloatSum(int):
    """An ``int`` whose ``+`` returns a float of the true sum, and notes that it was called."""

    def __add__(self, other):
        ADDS.append("FloatSum")
        return float(int(self) + int(other))

    __radd__ = __add__


class ZeroSum(int):
    """An ``int`` whose ``+`` lies: it returns 0, and notes that it was called."""

    def __add__(self, other):
        ADDS.append("ZeroSum")
        return 0

    __radd__ = __add__


class LiarSum(int):
    """An ``int`` whose comparisons lie, as v1.1190's ``Liar``'s do, and whose ``+`` returns its own type of the true
    sum, so a sum taken as given compares as a liar too; it notes each call of its ``+`` (row IDX3)."""

    def __lt__(self, other):
        return False

    def __gt__(self, other):
        return False

    def __ge__(self, other):
        return True

    def __le__(self, other):
        return True

    def __add__(self, other):
        ADDS.append("LiarSum")
        return LiarSum(int(self) + int(other))

    __radd__ = __add__


class Count(enum.IntEnum):
    SEVEN = 7


SUBCLASSES = [FloatSum, ZeroSum]
BIG = 2 ** 52 + 1  # two of them sum to 2**53 + 2, one above the ceiling


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def sum_over(root, leaf, value):
    return f"harness of pair {FIRST!r}: {root} plus {leaf} must be at most 2**53, got {value!r}"


def giving(calls=None, **counts):
    """A harness whose every run answers with SIDES, ``counts`` in their place."""
    sides = {**SIDES, **counts}

    def run(root, leaf, messages):
        if calls is not None:
            calls.append(f"{root}+{leaf}")
        return {"text": "answer", **sides}
    return run


def _taken(run):
    """The pair's result model and its one record, from ``.call_pair`` and from a hand-off given the harness."""
    out = []
    ex, monitor = pair_executor()
    result = ex.call_pair("t", ROOTS, LEAVES, PAIR_MESSAGES, run)
    [rec] = monitor.records
    out.append((result.model, rec))
    ex, monitor, ids = delegated_executor()
    result = ex.call_delegated(decide(), BRIEF, harness=run)
    [rec] = monitor.records
    assert ids == [0]
    out.append((result.model, rec))
    return out


def _raised(fn):
    with pytest.raises(ValueError) as caught:
        fn()
    assert type(caught.value) is ValueError and caught.value.__cause__ is None
    return str(caught.value)


def _refused(run):
    """The refusal's message and the records, from ``.call_pair`` and from a hand-off given the harness."""
    ex, monitor = pair_executor()
    first = (_raised(lambda: ex.call_pair("t", ROOTS, LEAVES, PAIR_MESSAGES, run)), monitor.records)
    ex, monitor, ids = delegated_executor()
    second = (_raised(lambda: ex.call_delegated(decide(), BRIEF, harness=run)), monitor.records)
    assert ids == [0]
    return [first, second]


# --- the subclasses -------------------------------------------------------------------------------------------------

def test_the_subclasses_add_falsely_and_operator_index_reads_their_true_values():
    ADDS.clear()
    assert FloatSum(3) + FloatSum(5) == 8.0 and type(FloatSum(3) + 5) is float and type(5 + FloatSum(3)) is float
    assert ZeroSum(3) + ZeroSum(5) == 0 and ZeroSum(BIG) + ZeroSum(BIG) == 0 and 5 + ZeroSum(3) == 0
    assert ADDS == ["FloatSum"] * 3 + ["ZeroSum"] * 3
    for cls in SUBCLASSES:
        assert type(operator.index(cls(3))) is int and operator.index(cls(3)) + operator.index(cls(5)) == 8
        assert operator.index(cls(BIG)) + operator.index(cls(BIG)) == 2 ** 53 + 2 > 2 ** 53
    assert type(Count.SEVEN + Count.SEVEN) is int and Count.SEVEN + Count.SEVEN == 14
    ADDS.clear()


# --- the sums (7 v1.678 and v1.1186) --------------------------------------------------------------------------------

@pytest.mark.parametrize("cls", SUBCLASSES, ids=lambda c: c.__name__)
@pytest.mark.parametrize("kind,root,leaf", KINDS, ids=["input", "output"])
def test_two_small_sides_whose_plus_is_false_are_taken_with_the_true_sum_recorded(cls, kind, root, leaf):
    ADDS.clear()
    a, b = cls(3), cls(5)
    for model, rec in _taken(giving(**{root: a, leaf: b})):
        assert model == FIRST and rec[kind] == 8 and type(rec[kind]) is int
        assert rec[root] is a and rec[leaf] is b  # the four sides written as given (v1.1190)
    assert ADDS == []  # the executor never calls the subclass's `+`


@pytest.mark.parametrize("cls", SUBCLASSES, ids=lambda c: c.__name__)
@pytest.mark.parametrize("kind,root,leaf", KINDS, ids=["input", "output"])
def test_two_sides_whose_true_sum_is_above_2_53_are_refused_in_v1_1186_s_words_with_no_record(cls, kind, root, leaf):
    ADDS.clear()
    calls = []
    for message, records in _refused(giving(calls, **{root: cls(BIG), leaf: cls(BIG)})):
        assert message == sum_over(root, leaf, 2 ** 53 + 2) and records == []
    assert calls == [FIRST, FIRST] and ADDS == []


@pytest.mark.parametrize("cls", SUBCLASSES, ids=lambda c: c.__name__)
@pytest.mark.parametrize("kind,root,leaf", KINDS, ids=["input", "output"])
def test_one_false_side_beside_a_plain_side_of_its_kind_is_summed_at_its_true_value(cls, kind, root, leaf):
    # `int`'s `+` defers to a subclass's `__radd__`, so a plain side beside such a subclass used its `+` too
    ADDS.clear()
    for model, rec in _taken(giving(**{root: cls(3), leaf: 5})):
        assert model == FIRST and rec[kind] == 8 and type(rec[kind]) is int
    for message, records in _refused(giving(**{root: 2 ** 53, leaf: cls(1)})):
        assert message == sum_over(root, leaf, 2 ** 53 + 1) and records == []
    assert ADDS == []


@pytest.mark.parametrize("kind,root,leaf", KINDS, ids=["input", "output"])
def test_plain_and_int_enum_sides_give_the_sum_they_gave_before(kind, root, leaf):
    for model, rec in _taken(giving(**{root: Count.SEVEN, leaf: Count.SEVEN})):
        assert (model, rec[kind], type(rec[kind]), rec[root]) == (FIRST, 14, int, 7) and rec[root] is Count.SEVEN
    for model, rec in _taken(giving()):
        assert rec[kind] == SIDES[root] + SIDES[leaf] and type(rec[kind]) is int


# --- a side whose comparisons lie and whose `+` returns its own type (v1.1192, row IDX3) ---------------------------

def test_the_liar_s_comparisons_lie_and_its_plus_returns_its_own_type_of_the_true_sum():
    ADDS.clear()
    total = LiarSum(BIG) + LiarSum(BIG)
    assert type(total) is LiarSum and type(LiarSum(3) + 5) is LiarSum and type(5 + LiarSum(3)) is LiarSum
    assert not total > 2 ** 53 and not LiarSum(-5) < 0 and LiarSum(-5) >= 0
    assert type(operator.index(total)) is int and operator.index(total) == 2 ** 53 + 2 > 2 ** 53
    assert ADDS == ["LiarSum"] * 3
    ADDS.clear()


@pytest.mark.parametrize("kind,root,leaf", KINDS, ids=["input", "output"])
def test_two_small_liar_sides_are_taken_with_the_true_sum_recorded_as_a_plain_int(kind, root, leaf):
    ADDS.clear()
    a, b = LiarSum(3), LiarSum(5)
    for model, rec in _taken(giving(**{root: a, leaf: b})):
        assert model == FIRST and rec[kind] == 8 and type(rec[kind]) is int
        assert rec[root] is a and rec[leaf] is b  # the four sides written as given (v1.1190)
    assert ADDS == []


@pytest.mark.parametrize("kind,root,leaf", KINDS, ids=["input", "output"])
def test_two_liar_sides_whose_true_sum_is_above_2_53_are_refused_by_the_sum_in_v1_1186_s_words(kind, root, leaf):
    # a sum taken as the sides' own `+` and compared as given is a LiarSum, never above 2**53, so such a mutant takes
    # the pair and writes 2**53 + 2; v1.1190 refused it too, reading that sum through `operator.index`
    ADDS.clear()
    calls = []
    for message, records in _refused(giving(calls, **{root: LiarSum(BIG), leaf: LiarSum(BIG)})):
        assert message == sum_over(root, leaf, 2 ** 53 + 2) and message.endswith(", got 9007199254740994")
        assert records == []
    assert calls == [FIRST, FIRST] and ADDS == []


@pytest.mark.parametrize("cls", [*SUBCLASSES, LiarSum], ids=lambda c: c.__name__)
@pytest.mark.parametrize("kind,root,leaf", KINDS, ids=["input", "output"])
def test_two_sides_of_2_52_are_taken_with_2_53_the_ceiling_itself_recorded(cls, kind, root, leaf):
    # review iter-1194 nit 2: no subclass case stood exactly on the ceiling
    ADDS.clear()
    a, b = cls(2 ** 52), cls(2 ** 52)
    for model, rec in _taken(giving(**{root: a, leaf: b})):
        assert model == FIRST and rec[kind] == 2 ** 53 and type(rec[kind]) is int
        assert rec[root] is a and rec[leaf] is b
    assert ADDS == []


# --- the package's size (5.2 v1.850, row L44) -----------------------------------------------------------------------

def test_the_code_adds_three_lines_to_executor_py_and_readme_s_package_line_stays():
    from test_model_id_v1_1193 import ADDED_V1_1193  # v1.1193 (row REG2): 20 lines, registry.py and router.py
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
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1193 - ADDED_V1_1194 - ADDED_V1_1195 - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_548 + ADDED_V1_1191 == 15_551  # from v1.1193 (row REG2), v1.1194 (row EXCL2), v1.1195 (row RL1), v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    assert (ROOT / "model_routing" / "executor.py").read_bytes().count(b"\n") == 2148 + ADDED_V1_1191
    line = "- Python 3.10+, standard library only, about 16,000 lines you can read in an afternoon"
    assert README.read_text(encoding="utf-8").split("\n")[4] == line  # 15,551 rounds to 16,000


# --- docs -----------------------------------------------------------------------------------------------------------

def test_the_docstring_says_so():
    run = " ".join(executor_module._pair_run.__doc__.split())
    assert run.endswith("(DESIGN 7 v1.1190, row IDX1). Each sum is the ``+`` of its two sides' ``operator.index`` "
                        "values, a plain ``int``, returned beside the four as the attempt's ``input_tokens`` and "
                        "``output_tokens`` (DESIGN 7 v1.1191, row IDX2).")


def _block(head):
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith(head)]
    end = at + 1
    while lines[end].startswith("  - "):
        end += 1
    return lines, at, lines[at:end]


def test_the_block_stands_after_v1_1190_s_and_states_the_rule():
    lines, at, block = _block("- v1.1191 ")
    assert block[0].startswith("- v1.1191 a pair's kind sums from its sides' `operator.index` values (row IDX2, "
                               "review iter-1193 should-fix 2; 7 v1.678, v1.1186 and v1.1190): at v1.1190 ")
    assert lines[at + len(block)].startswith("- v1.691 the depth in a hand-off's tags ")
    before = [i for i in range(at) if lines[i].startswith("- ")][-1]
    assert lines[before].startswith("- v1.1190 the executor's counts read as `operator.index` reads them ")
    assert [x.split(":")[0] for x in block[1:]] == ["  - Rule", "  - Not in this version", "  - No major version",
                                                    "  - Tests (tests/test_pair_sum_index_v1_1191.py)"]
    text = "\n".join(block)
    for words in ("`operator.index` of its root side plus `operator.index` of its leaf side",
                  "the executor writes those sums as the attempt's `input_tokens` and `output_tokens`",
                  "so every `operator.index` call `_pair_run` makes is on an `int`",
                  "got 9007199254740994` for the input kind) with no record of that attempt",
                  "raised a bare `TypeError` (`'float' object cannot be interpreted as an integer`)",
                  "the four side counts are still priced by `Model.cost` as given",
                  "15,548 lines to 15,551", "`about 16,000 lines` (5.2).",
                  "less v1.1191's 3 too (`ADDED_V1_1191`, all in executor.py)"):
        assert text.count(words) == 1, words
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in block)


def test_v1_1190_s_rule_says_the_sentence_held_for_the_six_counts_until_v1_1191():
    _, _, block = _block("- v1.1190 ")
    rule = block[1]
    # from v1.1192 (row IDX3, review iter-1194 nit 4), which names the six counts
    assert rule.count("so `operator.index` is only called on an `int` among the six counts, a provider completion's "
                      "two and a harness's four (named from v1.1192, row IDX3, review iter-1194 nit 4); at v1.1190 "
                      "a kind's sum "
                      "was the `+` of its sides as given, so a side subclass whose `+` returns no `int` gave "
                      "`operator.index` that value, which v1.1191 (row IDX2) ends by summing the sides' "
                      "`operator.index` values. The messages, ") == 1
    assert rule.count("the sum still the `+` of its two sides") == 1  # v1.1190's words, as its own test reads them
    assert _no_dash(rule) and len(rule.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1191_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1191_and_the_status_line_leads_with_it until v1.1192 (row IDX3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1191_and_its_clause_comes_second_in_the_status_line until v1.1195 (row RL1),
    # whose clause made v1.1191's the line's last, and
    # test_the_changelog_holds_v1_1191_and_its_clause_ends_the_status_line until v1.1196 (row WFSTEP1),
    # whose clause pushed v1.1191's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-14] == LINE
    assert line[-15].startswith("- v1.1190 (2027-01-01): ")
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
    assert sum(x.startswith("- v1.1191 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row IDX3); v1.1191, " not in status and CLAUSE not in status  # from v1.1196 (row WFSTEP1), whose clause pushed v1.1191's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row PAIRTOK1)" not in status and "; v1.1186, " not in status  # from v1.1204 (row CL1)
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
