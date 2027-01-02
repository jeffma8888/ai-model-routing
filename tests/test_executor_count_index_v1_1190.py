"""DESIGN 7 v1.1190 (row IDX1, review iter-1185 nit 6, SCOUT iter 1190 probe; 7 v1.678, v1.937, v1.1185 and
v1.1186): the executor compares each count it reads from a provider or a pair harness as `operator.index` reads it.

To v1.1189 `_check_counts` compared a completion's `input_tokens` and `output_tokens` as given (`value < 0`, v1.937;
`value > _MAX_TOKENS`, v1.1185), and `_pair_run` a harness's side counts (`run[key] >= 0`, v1.678; the ceiling,
v1.1186), so an `int` subclass whose comparisons lie passed: a completion count of such a type at `2**60` or `-5` was
written to the attempt record, a side count at `-5` was written and one at `2**60` was refused only by its kind's sum.
From v1.1190 each comparison reads `operator.index(value)`, a plain `int`, so such a count is refused at its true value
in the existing words, with no record. Committed ahead of the code (v1.1190 red commit): every test below that gives
such a subclass, or reads a docstring or the line count, fails on v1.1189.
"""

import enum
import operator
from pathlib import Path

import pytest

from model_routing import executor as executor_module
from model_routing.stats import _SIDE_TOTALS
from test_call_delegated_pair import BRIEF, decide
from test_call_delegated_pair import executor as delegated_executor
from test_call_pair import FIRST, SIDES
from test_call_pair import MESSAGES as PAIR_MESSAGES
from test_call_pair import executor as pair_executor
from test_executor_completion_counts import KEYS, bad, executor, one_model, passes, refused
from test_readme import package_lines
from test_record_keys import MESSAGES
from test_select_pair import LEAVES, ROOTS

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
CLAUSE = ("v1.1190, spec, code and tests: the executor compares a provider completion's counts and a pair harness's "
          "side counts as `operator.index` reads them, so an `int` subclass whose comparisons lie is refused at its "
          "true value, where a completion's count of such a type at `2**60` or `-5`, or a side count at `-5`, was "
          "written to the attempt record (row IDX1)")
LINE = ("- v1.1190 (2027-01-01): spec, code and tests (7, row IDX1, review iter-1185 nit 6). The executor compares a "
        "provider completion's `input_tokens` and `output_tokens` and a pair harness's four side counts, and each "
        "kind's sum, as `operator.index` reads them, so an `int` subclass whose comparisons lie is refused at its "
        "true value in v1.937's, v1.678's, v1.1185's and v1.1186's words, not written to the attempt record.")
SIDE_KEYS = ("root_input_tokens", "root_output_tokens", "leaf_input_tokens", "leaf_output_tokens")
KIND = {"root_input_tokens": "leaf_input_tokens", "root_output_tokens": "leaf_output_tokens",
        "leaf_input_tokens": "root_input_tokens", "leaf_output_tokens": "root_output_tokens"}
ADDED_V1_1190 = 5  # the lines v1.1190's code adds to model_routing/*.py, all in executor.py (2143 to 2148)


class Liar(int):
    """An ``int`` whose comparisons lie: below nothing, above nothing, at least and at most anything."""

    def __lt__(self, other):
        return False

    def __gt__(self, other):
        return False

    def __ge__(self, other):
        return True

    def __le__(self, other):
        return True


class Count(enum.IntEnum):
    SEVEN = 7


HIGH, LOW = Liar(2 ** 60), Liar(-5)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def over(model_id, key, value):
    return f"provider completion of {model_id!r}: {key} must be at most 2**53, got {value!r}"


def side_over(key, value):
    return f"harness of pair {FIRST!r}: {key} must be at most 2**53, got {value!r}"


def shape(run):
    return (f"harness must return a mapping of a str text and {', '.join(_SIDE_TOTALS)}, each an int >= 0, "
            f"got {run!r}")


def giving(calls=None, **counts):
    """A harness whose every run answers with SIDES, ``counts`` in their place."""
    sides = {**SIDES, **counts}

    def run(root, leaf, messages):
        if calls is not None:
            calls.append(f"{root}+{leaf}")
        return {"text": "answer", **sides}
    return run


def _raised(fn):
    with pytest.raises(ValueError) as caught:
        fn()
    assert type(caught.value) is ValueError and caught.value.__cause__ is None
    return str(caught.value)


# --- the subclass ---------------------------------------------------------------------------------------------------

def test_the_subclass_s_comparisons_lie_and_operator_index_reads_its_true_value():
    assert not HIGH > 2 ** 53 and not LOW < 0 and LOW >= 0
    assert type(operator.index(HIGH)) is int and operator.index(HIGH) == 2 ** 60 > 2 ** 53
    assert type(operator.index(LOW)) is int and operator.index(LOW) == -5 < 0
    assert repr(HIGH) == repr(2 ** 60) and repr(LOW) == "-5"
    assert type(HIGH + 0) is int  # int's `+`, so a kind's sum is a plain int


# --- a provider completion's counts (7 v1.937 and v1.1185) ----------------------------------------------------------

@pytest.mark.parametrize("key", KEYS)
def test_a_completion_count_above_2_53_whose_comparisons_lie_is_refused_in_v1_1185_s_words_with_no_record(key):
    ex, monitor, provider = executor(one_model(), {"x/small": bad(key, HIGH)})
    assert _raised(lambda: ex.call("t", MESSAGES)) == over("x/small", key, HIGH)
    assert monitor.records == [] and [m for m, _ in provider.calls] == ["x/small"]


@pytest.mark.parametrize("key", KEYS)
def test_a_negative_completion_count_whose_comparisons_lie_is_refused_in_v1_937_s_words_with_no_record(key):
    ex, monitor, provider = executor(one_model(), {"x/small": bad(key, LOW)})
    assert _raised(lambda: ex.call("t", MESSAGES)) == refused("x/small", key, LOW)
    assert monitor.records == [] and [m for m, _ in provider.calls] == ["x/small"]


@pytest.mark.parametrize("key", KEYS)
def test_an_int_enum_completion_count_in_range_is_taken(key):
    ex, monitor, _ = executor(one_model(), {"x/small": bad(key, Count.SEVEN)})
    assert ex.call("t", MESSAGES).text == "ok"
    [rec] = monitor.records
    assert rec[key] == 7 and rec[key] is Count.SEVEN and passes(monitor.records)


# --- a pair harness's side counts (7 v1.678 and v1.1186) ------------------------------------------------------------

def _pair(run):
    ex, monitor = pair_executor()
    return _raised(lambda: ex.call_pair("t", ROOTS, LEAVES, PAIR_MESSAGES, run)), monitor.records


def _handed_off(run):
    ex, monitor, ids = delegated_executor()
    return _raised(lambda: ex.call_delegated(decide(), BRIEF, harness=run)), monitor.records, ids


@pytest.mark.parametrize("key", SIDE_KEYS)
def test_a_side_above_2_53_whose_comparisons_lie_is_refused_naming_the_side_not_the_sum(key):
    calls = []
    message, records = _pair(giving(calls, **{key: HIGH, KIND[key]: 0}))
    assert message == side_over(key, HIGH) and " plus " not in message
    assert records == [] and calls == [FIRST]


@pytest.mark.parametrize("key", SIDE_KEYS)
def test_a_side_whose_comparisons_lie_is_named_before_the_sum_beside_a_plain_side_of_its_kind(key):
    # at v1.1189 the sum was named: int's `+` gave a plain int above the ceiling
    message, records = _pair(giving(**{key: HIGH}))
    assert message == side_over(key, HIGH) and records == []


@pytest.mark.parametrize("key", SIDE_KEYS)
def test_a_negative_side_whose_comparisons_lie_is_refused_in_v1_678_s_words_with_no_record(key):
    calls = []
    message, records = _pair(giving(calls, **{key: LOW}))
    assert message == shape({"text": "answer", **{**SIDES, key: LOW}})
    assert records == [] and calls == [FIRST]


@pytest.mark.parametrize("key", SIDE_KEYS)
@pytest.mark.parametrize("value", [HIGH, LOW], ids=["2**60", "-5"])
def test_a_hand_off_given_a_harness_refuses_the_same_in_the_same_words(key, value):
    calls = []
    counts = {key: value, KIND[key]: 0} if value is HIGH else {key: value}
    message, records, ids = _handed_off(giving(calls, **counts))
    if value is HIGH:
        assert message == side_over(key, HIGH)
    else:
        assert message == shape({"text": "answer", **{**SIDES, key: LOW}})
    assert records == [] and calls == [FIRST] and ids == [0]


@pytest.mark.parametrize("key", SIDE_KEYS)
def test_an_int_enum_side_in_range_is_taken(key):
    ex, monitor = pair_executor()
    result = ex.call_pair("t", ROOTS, LEAVES, PAIR_MESSAGES, giving(**{key: Count.SEVEN}))
    [rec] = monitor.records
    assert (result.model, rec[key], rec[key] is Count.SEVEN) == (FIRST, 7, True)
    ex, monitor, ids = delegated_executor()
    result = ex.call_delegated(decide(), BRIEF, harness=giving(**{key: Count.SEVEN}))
    [rec] = monitor.records
    # `is Count.SEVEN` on this half from v1.1192 (row IDX3, review iter-1193 nit 4)
    assert (result.model, rec[key], rec[key] is Count.SEVEN, ids) == (FIRST, 7, True, [0])


# --- the package's size (5.2 v1.850, row L44) -----------------------------------------------------------------------

def test_the_code_adds_five_lines_to_executor_py_and_readme_s_package_line_stays():
    from test_pair_sum_index_v1_1191 import ADDED_V1_1191  # v1.1191 (row IDX2): 3 lines, all executor.py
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
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1191 - ADDED_V1_1193 - ADDED_V1_1194 - ADDED_V1_1195 - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_543 + ADDED_V1_1190 == 15_548  # from v1.1191 (row IDX2), v1.1193 (row REG2), v1.1194 (row EXCL2), v1.1195 (row RL1), v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    assert (ROOT / "model_routing" / "executor.py").read_bytes().count(b"\n") - ADDED_V1_1191 == 2143 + ADDED_V1_1190  # from v1.1191 (row IDX2)
    line = "- Python 3.10+, standard library only, about 16,000 lines you can read in an afternoon"
    assert README.read_text(encoding="utf-8").split("\n")[4] == line  # 15,548 rounds to 16,000


# --- docs -----------------------------------------------------------------------------------------------------------

def test_the_docstrings_say_so():
    check = " ".join(executor_module._check_counts.__doc__.split())
    assert check.endswith("Each value is shown by ``repr``, or by its type when that raises, and compared as "
                          "``operator.index`` reads it, so an ``int`` subclass whose comparisons lie is judged by its "
                          "true value (DESIGN 7 v1.1190, row IDX1).")
    run = " ".join(executor_module._pair_run.__doc__.split())
    # ended the docstring until v1.1191 (row IDX2), whose sentence follows it
    assert run.count("(DESIGN 7 v1.1186, row PAIRTOK1), each count and each sum compared as ``operator.index`` "
                     "reads it (DESIGN 7 v1.1190, row IDX1). Each sum is ") == 1


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1190 ")]
    end = at + 1
    while lines[end].startswith("  - "):
        end += 1
    return lines, at, lines[at:end]


def test_the_block_stands_after_v1_1186_s_and_states_the_rule():
    lines, at, block = _block()
    assert block[0].startswith("- v1.1190 the executor's counts read as `operator.index` reads them (row IDX1, review "
                               "iter-1185 nit 6, SCOUT iter 1190 probe; 7 v1.678, v1.937, v1.1185 and v1.1186): to "
                               "v1.1189 ")
    assert lines[at + len(block)].startswith("- v1.1191 a pair's kind sums from ")  # from v1.1191 (row IDX2)
    # v1.691 followed the block until v1.1191 (row IDX2), whose five lines follow it
    assert lines[at + len(block) + 5].startswith("- v1.691 the depth in a hand-off's tags ")
    before = [i for i in range(at) if lines[i].startswith("- ")][-1]
    assert lines[before].startswith("- v1.1186 a pair harness's side counts within `2**53` ")
    assert [x.split(":")[0] for x in block[1:]] == ["  - Rule", "  - Not in this version", "  - No major version",
                                                    "  - Tests (tests/test_executor_count_index_v1_1190.py)"]
    text = "\n".join(block)
    for words in ("each comparison those checks make reads the count as `operator.index(value)` gives it",
                  "v1.937's `< 0` and v1.1185's ceiling", "v1.678's `>= 0` and v1.1186's ceiling",
                  "the sum still the `+` of its two sides",
                  "v1.937's float test still calls `float` on the count as given",
                  "15,543 lines to 15,548", "`about 16,000 lines` (5.2).",
                  "less v1.1190's 5 too (`ADDED_V1_1190`, all in executor.py)"):
        assert text.count(words) == 1, words
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in block)


def test_the_changelog_holds_v1_1190_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1190_and_the_status_line_leads_with_it until v1.1191 (row IDX2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1190_and_its_clause_comes_second_in_the_status_line until v1.1194 (row EXCL2),
    # whose clause made v1.1190's the line's last, and
    # test_the_changelog_holds_v1_1190_and_its_clause_ends_the_status_line until v1.1195 (row RL1),
    # whose clause pushed v1.1190's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-15] == LINE
    assert line[-16].startswith("- v1.1189 (2027-01-01): ")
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
    assert sum(x.startswith("- v1.1190 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row IDX2); v1.1190, " not in status and CLAUSE not in status  # from v1.1195 (row RL1), whose clause pushed v1.1190's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row COMPTOK1)" not in status and "; v1.1185, " not in status  # from v1.1204 (row CL1)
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
