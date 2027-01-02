"""DESIGN 7 v1.1188 (row PAIRTOK4, review iter-1186 nits 1 and 2): the `call_pair` docstring's words on a harness's
four counts, and v1.1186's Tests line restated in place.

To v1.1187 the `call_pair` docstring said each of the four counts is `an int >= 0 that is not a bool, or one that
is, from v1.1186, above ``2**53``, alone or as a kind's root plus leaf sum`, which could be read as naming a bool
above the ceiling; from v1.1188 it says each is `an int >= 0 that is not a bool and, from v1.1186, at most
``2**53``, as is each kind's root plus leaf sum`, model_routing/executor.py keeping its line count. DESIGN 7
v1.1186's Rule says a refused pair's hold settles as any raised run's (v1.597 and v1.681), which to v1.1187 only a
warn budget's case backed; from v1.1188 its Tests line names the case beside a strict budget, which
tests/test_pair_side_ceiling_v1_1186.py holds. No function, message or output changes.
"""

import inspect
from pathlib import Path

import test_pair_side_ceiling_v1_1186 as v1186
from model_routing import Executor

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
OLD_WORDS = ("each an int >= 0 that is not a bool, or one that is, from v1.1186, above ``2**53``, alone or as a "
             "kind's root plus leaf sum")
NEW_WORDS = ("each an int >= 0 that is not a bool and, from v1.1186, at most ``2**53``, as is each kind's root plus "
             "leaf sum (DESIGN 7 v1.1186). ")
STRICT = ("; under a warn budget nothing spent or held; from v1.1188 (row PAIRTOK4, review iter-1186 nit 2), beside "
          "a strict budget for another task, since one that applies refuses every pair before its harness runs "
          "(v1.681), the refused pair's hold released by `.settle_unpriced`, as a harness bug's is (v1.597), with "
          "nothing spent or held; the records written passing `audited_results`; ")
DOCS = ("; the docstrings, from v1.1188 `call_pair`'s saying each count is at most `2**53`, as is each kind's sum "
        "(review iter-1186 nit 1); the block, the CHANGELOG line and the Status line.")
CLAUSE = ("v1.1188, docs and tests: the `call_pair` docstring says each of a harness's four counts is an int >= 0 "
          "that is not a bool and at most `2**53`, as is each kind's root plus leaf sum, and DESIGN 7 v1.1186's Tests "
          "line names a pair refused by that ceiling under a ledger holding a strict budget, its hold settled as a "
          "raised run's (row PAIRTOK4)")
LINE = ("- v1.1188 (2027-01-01): docs and tests (7, row PAIRTOK4, review iter-1186 nits 1 and 2). The `call_pair` "
        "docstring says each of a harness's four counts is an int >= 0 that is not a bool and, from v1.1186, at most "
        "`2**53`, as is each kind's root plus leaf sum, where its words could be read as naming a bool; DESIGN 7 "
        "v1.1186's Tests line names a pair refused by that ceiling beside a strict budget, its hold settled by "
        "`.settle_unpriced` as a raised run's is; no function, message or output changes.")


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def test_the_call_pair_docstring_says_each_count_is_at_most_2_53_as_is_each_sum():
    doc = " ".join(Executor.call_pair.__doc__.split())
    assert doc.count(NEW_WORDS + "Under a ``rate_limiter`` ") == 1
    assert OLD_WORDS not in doc and "or one that is" not in doc
    assert doc.count("for a return value that is not a mapping of a ``str`` ``text`` and the four counts, "
                     + NEW_WORDS) == 1
    assert all(len(x) <= 120 for x in inspect.getsource(Executor.call_pair).split("\n"))


def test_v1_1186s_tests_line_names_the_strict_budget_case_and_the_docstring_in_place():
    _, block = v1186._block("- v1.1186 ")
    tests = block[-1]
    assert tests.startswith("  - Tests (tests/test_pair_side_ceiling_v1_1186.py): per side key, `2**53` taken ")
    assert tests.count(STRICT) == 1 and tests.endswith(DOCS)
    assert tests.count("v1.1188") == 2 and sum(x.count("v1.1188") for x in block) == 2
    assert tests.count("after a fallback the earlier pair's record kept and no later pair tried; under a warn "
                       "budget") == 1  # the words before kept
    assert _no_dash(tests) and len(tests.encode("utf-8")) <= 6000


def test_the_case_the_tests_line_names_is_in_the_v1_1186_file():
    case = v1186.test_beside_a_strict_budget_the_refused_pairs_hold_is_released_unpriced_as_a_harness_bugs
    source = inspect.getsource(case)
    assert 'Budget("strict", 1.0, "refuse", task="other", strict=True)' in source
    assert '["settle_unpriced"]' in source and 'RuntimeError("bug")' in source


def test_the_changelog_holds_v1_1188_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1188_and_the_status_line_leads_with_it until v1.1189 (row PROV1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1188_and_its_clause_comes_second_in_the_status_line until v1.1192 (row IDX3),
    # whose clause made v1.1188's the line's last, and
    # test_the_changelog_holds_v1_1188_and_its_clause_ends_the_status_line until v1.1193 (row REG2),
    # whose clause pushed v1.1188's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-17] == LINE
    assert line[-18].startswith("- v1.1187 (2026-12-31): ")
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
    assert sum(x.startswith("- v1.1188 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row PROV1); v1.1188, " not in status and CLAUSE not in status  # from v1.1193 (row REG2), whose clause pushed v1.1188's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SHOWN13)" not in status and "; v1.1183, " not in status  # from v1.1204 (row CL1)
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
