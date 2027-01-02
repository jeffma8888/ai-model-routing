"""DESIGN 7 v1.1192 (row IDX3, review iter-1193 should-fix 1 and nits 3 and 4, review iter-1194 nits 1, 2 and 4):
v1.1191's probe sentence names a pair side subclass whose comparisons lie and whose `+` returns its own type, and the
Tests lines of v1.1190's and v1.1191's blocks name every test group of their files.

To v1.1191 every test of tests/test_executor_count_index_v1_1190.py gave `Liar`, whose `+` is `int`'s, so a mutant
that read the four sides through `operator.index` but took each kind's sum as the sides' own `+`, compared as given,
passed that file; from v1.1192 tests/test_pair_sum_index_v1_1191.py gives `LiarSum`, whose comparisons lie and whose
`+` returns its own type, refused by the sum at two sides of `2**52 + 1`, which that mutant takes, and each of its
three subclasses at two sides of `2**52`, taken with `2**53` recorded. v1.1190's Rule names its six counts. No
function, message or output changes.
"""

import inspect
from pathlib import Path

import test_executor_count_index_v1_1190 as v1190
import test_pair_sum_index_v1_1191 as v1191

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
PROBE = ("since the sum checked was the sum recorded. One whose comparisons lie and whose `+` returns its own type of "
         "the true sum, as a kind's two sides of `2**52 + 1`, was refused by the sum in v1.1186's words with no record, "
         "since `operator.index` read that sum's true value (review iter-1193's one-off, and from `.call_pair` and a "
         "hand-off v1.1192's probe, row IDX3), where a sum taken and compared as given is written as "
         "`9007199254740994`; no v1.1190 test gave it, each giving a subclass whose `+` is `int`'s. So v1.1190's Rule "
         "sentence ")
LIAR = ("; from v1.1192 (review iter-1193 should-fix 1), per kind a side subclass whose comparisons lie and whose `+` "
        "returns its own type, taken at sides of 3 and 5 with 8 recorded as a plain `int` and refused by the sum at "
        "two sides of `2**52 + 1`, which a mutant that sums the sides and compares the sum as given takes, and each of "
        "the three subclasses at two sides of `2**52` taken with `2**53` recorded (review iter-1194 nit 2), from both "
        "paths; ")
GROUPS_1191 = ("  - Tests (tests/test_pair_sum_index_v1_1191.py): the subclasses themselves, their `+` false, or from "
               "v1.1192 their comparisons, while `operator.index` reads their true values; per kind, ")
MIXED = ("and one such side beside a plain side of its kind, taken at 3 and 5 and refused beside a side of `2**53` "
         "(named from v1.1192, row IDX3, review iter-1194 nit 1), each from `.call_pair` and a hand-off given a "
         "`harness`; plain and `IntEnum` sides giving the sum they gave before (named from v1.1192, nit 1)")
TAIL_1191 = ("the subclass's `+` never called by the executor; the package line count (named from v1.1192); the "
             "docstring; the block, v1.1190's amended Rule sentence, the CHANGELOG line and the Status line; from "
             "v1.1192 the words this block and v1.1190's gained (tests/test_pair_sum_restated_v1_1192.py). Restated: ")
SIX = ("so `operator.index` is only called on an `int` among the six counts, a provider completion's two and a "
       "harness's four (named from v1.1192, row IDX3, review iter-1194 nit 4); at v1.1190 ")
GROUPS_1190 = ("  - Tests (tests/test_executor_count_index_v1_1190.py): the subclass itself, its comparisons lying while "
               "`operator.index` reads its true value (named from v1.1192, row IDX3, review iter-1193 nit 3); such a "
               "subclass on each completion key ")
SIDES_1190 = ("in v1.1186's words naming the side, by `.call_pair` also beside a plain side of its kind, whose sum "
              "v1.1189's check named, and in v1.678's, with no record, from `.call_pair` and a hand-off given a "
              "`harness`; an `IntEnum` count in range taken on both paths and written as one, on a hand-off given a "
              "`harness` too from v1.1192 (review iter-1193 nit 4); the package line count, five lines added to "
              "executor.py and README's package line unchanged (named from v1.1192, nit 3); the docstrings; the "
              "block, the CHANGELOG line and the Status line. Restated: ")
CLAUSE = ("v1.1192, docs and tests: DESIGN 7 v1.1191's probe and Tests lines name a pair side subclass whose "
          "comparisons lie and whose `+` returns its own type, refused by the sum in v1.1186's words at two sides of "
          "`2**52 + 1`, and v1.1190's Rule names its six counts and its Tests line each test group of its file "
          "(row IDX3)")
LINE = ("- v1.1192 (2027-01-01): docs and tests (7, row IDX3, review iter-1193 should-fix 1 and nits 3 and 4, review "
        "iter-1194 nits 1, 2 and 4). DESIGN 7 v1.1191's probe and Tests lines name a pair side subclass whose "
        "comparisons lie and whose `+` returns its own type, refused by the sum in v1.1186's words at two sides of "
        "`2**52 + 1` where a sum taken and compared as given is written, and v1.1190's Rule names its six counts and "
        "each Tests line every test group of its file; no function, message or output changes.")


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def test_v1_1191_s_probe_sentence_names_the_liar_whose_plus_returns_its_own_type():
    _, _, block = v1191._block("- v1.1191 ")
    head = block[0]
    assert head.count(PROBE) == 1 and head.count("v1.1192") == 1
    assert head.count("got 9007199254740994") == 0  # the Rule's message example stays the block's one
    assert _no_dash(head) and len(head.encode("utf-8")) <= 6000


def test_v1_1191_s_tests_line_names_every_test_group_of_its_file():
    _, _, block = v1191._block("- v1.1191 ")
    tests = block[-1]
    assert tests.startswith(GROUPS_1191)
    assert tests.count(MIXED) == 1 and tests.count(LIAR) == 1 and tests.count(TAIL_1191) == 1
    assert tests.count("v1.1192") == 6 and sum(x.count("v1.1192") for x in block) == 7
    assert _no_dash(tests) and len(tests.encode("utf-8")) <= 6000


def test_v1_1190_s_rule_names_its_six_counts_and_its_tests_line_every_test_group():
    _, _, block = v1190._block()
    rule, tests = block[1], block[-1]
    assert rule.count(SIX) == 1 and rule.count("v1.1192") == 1
    assert tests.startswith(GROUPS_1190) and tests.count(SIDES_1190) == 1 and tests.count("v1.1192") == 3
    assert all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in (rule, tests))


def test_the_groups_the_tests_lines_name_are_in_their_files():
    for name in ("test_the_liar_s_comparisons_lie_and_its_plus_returns_its_own_type_of_the_true_sum",
                 "test_two_small_liar_sides_are_taken_with_the_true_sum_recorded_as_a_plain_int",
                 "test_two_liar_sides_whose_true_sum_is_above_2_53_are_refused_by_the_sum_in_v1_1186_s_words",
                 "test_two_sides_of_2_52_are_taken_with_2_53_the_ceiling_itself_recorded",
                 "test_one_false_side_beside_a_plain_side_of_its_kind_is_summed_at_its_true_value",
                 "test_plain_and_int_enum_sides_give_the_sum_they_gave_before",
                 "test_the_code_adds_three_lines_to_executor_py_and_readme_s_package_line_stays"):
        assert callable(getattr(v1191, name)), name
    for name in ("test_the_subclass_s_comparisons_lie_and_operator_index_reads_its_true_value",
                 "test_a_side_whose_comparisons_lie_is_named_before_the_sum_beside_a_plain_side_of_its_kind",
                 "test_the_code_adds_five_lines_to_executor_py_and_readme_s_package_line_stays"):
        assert callable(getattr(v1190, name)), name
    source = inspect.getsource(v1190.test_an_int_enum_side_in_range_is_taken)
    assert source.count("rec[key] is Count.SEVEN") == 2  # both halves, the hand-off's from v1.1192


def test_the_changelog_holds_v1_1192_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1192_and_the_status_line_leads_with_it until v1.1193 (row REG2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1192_and_its_clause_comes_second_in_the_status_line until v1.1196 (row WFSTEP1),
    # whose clause made v1.1192's the line's last, and
    # test_the_changelog_holds_v1_1192_and_its_clause_ends_the_status_line until v1.1197 (row PROMEX1),
    # whose clause pushed v1.1192's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-13] == LINE
    assert line[-14].startswith("- v1.1191 (2027-01-01): ")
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
    assert sum(x.startswith("- v1.1192 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row REG2); v1.1192, " not in status and CLAUSE not in status  # from v1.1197 (row PROMEX1), whose clause pushed v1.1192's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row COMPTOK2)" not in status and "; v1.1187, " not in status  # from v1.1204 (row CL1)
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
