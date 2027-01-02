"""DESIGN 7 v1.1186 (row PAIRTOK1, review iter-1185 should-fix 1; 7 v1.678 and v1.1185, 4.3 v1.1166): a pair
harness's side counts, and each kind's root plus leaf sum, are refused above `2**53`, naming the pair and the key.

At v1.1185 `_pair_run` checked that each of the four side counts is an `int` >= 0 that is not a bool (v1.678), with
no upper bound, so a side count above `2**53`, or two sides of one kind whose sum is, was written to a record that
`audited_results` refuses (4.3 v1.1166), and one too large for a float raised a bare `OverflowError` from
`Model.cost`. From v1.1186, once v1.678's check has passed, the four in `_SIDE_TOTALS` order and then the input and
output sums are held to `2**53`: `harness of pair <pair>: <key> must be at most 2**53, got <value>`, before the
attempt is recorded. Committed ahead of the code (v1.1186 red commit): every test below that passes a count or a sum
above `2**53`, or reads a docstring, fails on v1.1185. The fixture is DEL1a's (tests/test_select_pair.py), whose
cost-effective route starts r/strong+l/cheap.
"""

from pathlib import Path

import pytest

from model_routing import Budget, Executor, ProviderError, audited_results
from model_routing import executor as executor_module
from model_routing import tasks as tasks_module
from test_call_delegated_pair import BRIEF, decide
from test_call_delegated_pair import executor as delegated_executor
from test_call_pair import FIRST, MESSAGES, SIDES, executor
from test_call_pair_budget import EST
from test_call_pair_budget import executor as budget_executor
from test_select_pair import LEAVES, ROOTS

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
CEILING = 2 ** 53
KEYS = ("root_input_tokens", "root_output_tokens", "leaf_input_tokens", "leaf_output_tokens")
KIND = {"root_input_tokens": "leaf_input_tokens", "root_output_tokens": "leaf_output_tokens",
        "leaf_input_tokens": "root_input_tokens", "leaf_output_tokens": "root_output_tokens"}
SUM_IN = "root_input_tokens plus leaf_input_tokens"
SUM_OUT = "root_output_tokens plus leaf_output_tokens"
OVER = [2 ** 53 + 1, 2 ** 60, 10 ** 309]
VAST = 10 ** 5000
CLAUSE = ("v1.1186, spec, code and tests: a pair harness's side count above `2**53`, or a root's plus a leaf's count "
          "of one kind above it, is refused naming the pair and the key before its attempt is recorded, as a provider "
          "completion's counts are (row PAIRTOK1)")
LINE = ("- v1.1186 (2026-12-31): spec, code and tests (7, row PAIRTOK1). A pair harness's side count above `2**53`, "
        "or a root's plus a leaf's count of one kind above it, is refused (`harness of pair <pair>: <key> must be at "
        "most 2**53, got <value>`) before its attempt is recorded, as a provider completion's counts are; v1.678's "
        "message is unchanged.")


def over(pair, key, value):
    return f"harness of pair {pair!r}: {key} must be at most 2**53, got {value!r}"


def giving(calls=None, **counts):
    """A harness whose every run answers with SIDES, ``counts`` in their place."""
    sides = {**SIDES, **counts}

    def run(root, leaf, messages):
        if calls is not None:
            calls.append(f"{root}+{leaf}")
        return {"text": "answer", **sides}
    return run


def refused(run, **kwargs):
    ex, monitor = executor(**kwargs)
    with pytest.raises(ValueError) as caught:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, run)
    assert type(caught.value) is ValueError and caught.value.__cause__ is None
    return str(caught.value), monitor.records


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _block(start):
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(start)]
    assert len(at) == 1, start
    end = at[0] + 1
    while lines[end].startswith("  - "):
        end += 1
    return at[0], lines[at[0]:end]


# --- the four side counts -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("key", KEYS)
def test_a_side_at_2_53_beside_a_zero_of_its_kind_is_taken_and_written(key):
    ex, monitor = executor()
    result = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, giving(**{key: CEILING, KIND[key]: 0}))
    [record] = monitor.records
    assert (result.model, record[key], type(record[key])) == (FIRST, CEILING, int)
    kind = "input_tokens" if "input" in key else "output_tokens"
    assert record[kind] == CEILING
    assert [row["model"] for row in audited_results(monitor.records, {"call-0": True})] == [FIRST]


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("value", OVER, ids=["2**53+1", "2**60", "10**309"])
def test_a_side_above_2_53_is_refused_naming_the_pair_and_the_key_with_no_record(key, value):
    calls = []
    message, records = refused(giving(calls, **{key: value, KIND[key]: 0}))
    assert message == over(FIRST, key, value)
    assert records == [] and calls == [FIRST]


@pytest.mark.parametrize("key", KEYS)
def test_a_side_whose_repr_raises_is_shown_by_its_type(key):
    message, records = refused(giving(**{key: VAST}))
    assert message == (f"harness of pair {FIRST!r}: {key} must be at most 2**53, got a value of type int whose repr "
                       "raised")
    assert records == []


# --- the two sums ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("root, leaf, name, kind", [
    ("root_input_tokens", "leaf_input_tokens", SUM_IN, "input_tokens"),
    ("root_output_tokens", "leaf_output_tokens", SUM_OUT, "output_tokens")])
def test_each_kind_s_sum_is_held_to_the_ceiling(root, leaf, name, kind):
    ex, monitor = executor()
    ex.call_pair("t", ROOTS, LEAVES, MESSAGES, giving(**{root: 2 ** 52, leaf: 2 ** 52}))
    [record] = monitor.records
    assert record[kind] == CEILING and len(audited_results(monitor.records, {"call-0": True})) == 1
    for counts, total in (({root: 2 ** 52, leaf: 2 ** 52 + 1}, CEILING + 1), ({root: CEILING, leaf: 1}, CEILING + 1),
                          ({root: CEILING, leaf: CEILING}, 2 ** 54)):
        message, records = refused(giving(**counts))
        assert message == over(FIRST, name, total) and records == []


# --- the order ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("counts, message", [
    ({"root_input_tokens": CEILING + 1, "leaf_output_tokens": -1}, None),
    ({"root_input_tokens": 10 ** 309, "leaf_input_tokens": True}, None),
    ({"leaf_output_tokens": CEILING + 1, "root_input_tokens": CEILING + 2},
     over(FIRST, "root_input_tokens", CEILING + 2)),
    ({"root_input_tokens": CEILING, "leaf_input_tokens": CEILING, "root_output_tokens": CEILING + 1},
     over(FIRST, "root_output_tokens", CEILING + 1)),
    ({"root_input_tokens": 0, "leaf_input_tokens": CEILING + 1, "leaf_output_tokens": CEILING + 1},
     over(FIRST, "leaf_input_tokens", CEILING + 1)),
    ({"root_input_tokens": CEILING, "leaf_input_tokens": 1, "root_output_tokens": CEILING, "leaf_output_tokens": 1},
     over(FIRST, SUM_IN, CEILING + 1)),
    ({"root_output_tokens": 2 ** 52 + 1, "leaf_output_tokens": 2 ** 52}, over(FIRST, SUM_OUT, CEILING + 1)),
], ids=["v1.678-then-side", "v1.678-bool", "sides-in-order", "a-side-before-the-input-sum", "leaf-input-first",
        "input-sum-before-output-sum", "output-sum"])
def test_v1_678s_check_first_then_the_four_in_order_then_the_two_sums(counts, message):
    words, records = refused(giving(**counts))
    if message is None:  # v1.678's message, unchanged
        assert words.startswith("harness must return a mapping of a str text and root_input_tokens, "
                                "root_output_tokens, leaf_input_tokens, leaf_output_tokens, each an int >= 0, got ")
    else:
        assert words == message
    assert records == []


# --- what the call does ---------------------------------------------------------------------------------------------

def test_after_a_fallback_the_earlier_record_stays_and_no_later_pair_runs():
    calls = []

    def run(root, leaf, messages):
        calls.append(f"{root}+{leaf}")
        if len(calls) == 1:
            raise ProviderError("outage")
        return {"text": "answer", **SIDES, "leaf_input_tokens": CEILING + 1}
    message, records = refused(run)
    assert len(calls) == 2 and calls[0] == FIRST and message == over(calls[1], "leaf_input_tokens", CEILING + 1)
    assert [(r["model"], r["outcome"], r["error"]) for r in records] == [(FIRST, "error", "ProviderError: outage")]


# --- a hand-off given a harness (the Tests line's `from .call_pair and a hand-off`, row PAIRTOK3) ---------------------

def handed_off(run):
    ex, monitor, ids = delegated_executor()
    with pytest.raises(ValueError) as caught:
        ex.call_delegated(decide(), BRIEF, harness=run)
    assert type(caught.value) is ValueError and caught.value.__cause__ is None
    return str(caught.value), monitor.records, ids


@pytest.mark.parametrize("key", KEYS)
def test_a_hand_off_given_a_harness_takes_and_writes_a_side_at_2_53_beside_a_zero_of_its_kind(key):
    ex, monitor, ids = delegated_executor()
    result = ex.call_delegated(decide(), BRIEF, harness=giving(**{key: CEILING, KIND[key]: 0}))
    [record] = monitor.records
    assert (result.model, record[key], type(record[key]), ids) == (FIRST, CEILING, int, [0])
    kind = "input_tokens" if "input" in key else "output_tokens"
    assert record[kind] == CEILING and record["tags"]["delegated"] == "true"
    assert [row["model"] for row in audited_results(monitor.records, {"call-0": True})] == [FIRST]


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("value", [*OVER, VAST], ids=["2**53+1", "2**60", "10**309", "10**5000"])
def test_a_hand_off_given_a_harness_refuses_a_side_above_2_53_in_the_same_words_with_no_record(key, value):
    # named test_a_hand_off_given_a_harness_raises_the_same until row PAIRTOK3 (review iter-1186 should-fix 2), which
    # checked root_output_tokens at 2**53 + 1 alone
    calls = []
    message, records, ids = handed_off(giving(calls, **{key: value, KIND[key]: 0}))
    if value is VAST:  # its repr raises, so it is shown by its type, as from .call_pair
        assert message == (f"harness of pair {FIRST!r}: {key} must be at most 2**53, got a value of type int whose "
                           "repr raised")
    else:
        assert message == over(FIRST, key, value)
    assert records == [] and calls == [FIRST] and ids == [0]


@pytest.mark.parametrize("root, leaf, name, kind", [
    ("root_input_tokens", "leaf_input_tokens", SUM_IN, "input_tokens"),
    ("root_output_tokens", "leaf_output_tokens", SUM_OUT, "output_tokens")])
def test_a_hand_off_given_a_harness_holds_each_kind_s_sum_to_the_ceiling(root, leaf, name, kind):
    ex, monitor, ids = delegated_executor()
    ex.call_delegated(decide(), BRIEF, harness=giving(**{root: 2 ** 52, leaf: 2 ** 52}))
    [record] = monitor.records
    assert record[kind] == CEILING and len(audited_results(monitor.records, {"call-0": True})) == 1
    for counts, total in (({root: 2 ** 52, leaf: 2 ** 52 + 1}, CEILING + 1), ({root: CEILING, leaf: 1}, CEILING + 1),
                          ({root: CEILING, leaf: CEILING}, 2 ** 54)):
        calls = []
        message, records, ids = handed_off(giving(calls, **counts))
        assert message == over(FIRST, name, total) and records == [] and calls == [FIRST] and ids == [0]


def test_under_a_warn_budget_nothing_is_spent_or_held():
    ex, monitor, ledger = budget_executor([Budget("cap", 1.0, "warn")])
    with pytest.raises(ValueError) as caught:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, giving(leaf_output_tokens=CEILING + 1))
    assert str(caught.value) == over(FIRST, "leaf_output_tokens", CEILING + 1)
    assert monitor.records == [] and ledger.spent_usd("cap") == 0.0 and ledger.held_usd("cap") == 0.0


def _settled(run, budgets):
    """``.call_pair`` raising from ``run`` on a ledger of ``budgets``: its error, the ledger's settle calls in
    order, the records, each budget's spend and holds after, and what ``all`` held during the harness call."""
    ex, monitor, ledger = budget_executor(budgets)
    calls, during = [], []
    for name in ("settle", "settle_unpriced"):
        def spy(*args, _real=getattr(ledger, name), _name=name):
            calls.append(_name)
            return _real(*args)
        setattr(ledger, name, spy)

    def watched(root, leaf, messages):
        during.append(ledger.held_usd("all"))
        return run(root, leaf, messages)
    with pytest.raises((ValueError, RuntimeError)) as caught:
        ex.call_pair("t", ROOTS, LEAVES, MESSAGES, watched)
    names = [budget.name for budget in budgets]
    return ((type(caught.value), str(caught.value)), calls, monitor.records,
            [ledger.spent_usd(n) for n in names], [ledger.held_usd(n) for n in names], during)


def test_beside_a_strict_budget_the_refused_pairs_hold_is_released_unpriced_as_a_harness_bugs():
    # row PAIRTOK4 (review iter-1186 nit 2): a strict budget that applies refuses every pair before its harness runs
    # (v1.681), so the strict budget here is another task's; with one in the ledger a raised run's hold is released
    # by .settle_unpriced (v1.597), where with none it is settled at 0.0 (the last assert)
    def bug(root, leaf, messages):
        raise RuntimeError("bug")

    strict = [Budget("strict", 1.0, "refuse", task="other", strict=True), Budget("all", 1.0, "warn")]
    refused = giving(leaf_output_tokens=CEILING + 1)
    error, *rest = _settled(refused, strict)
    assert error == (ValueError, over(FIRST, "leaf_output_tokens", CEILING + 1))
    assert rest == [["settle_unpriced"], [], [0.0, 0.0], [0.0, 0.0], [pytest.approx(EST[FIRST])]]
    assert EST[FIRST] > 0 and _settled(bug, strict)[1:] == tuple(rest)
    assert _settled(refused, [Budget("all", 1.0, "warn")])[1] == ["settle"]  # no strict budget: 0.0 (v1.681)


def test_the_check_reads_the_tasks_ceiling():
    assert executor_module._MAX_TOKENS is tasks_module._MAX_TOKENS and tasks_module._MAX_TOKENS == CEILING


def test_the_docstrings_say_so():
    run = " ".join(executor_module._pair_run.__doc__.split())
    # v1.1190 (row IDX1) adds its sentence after v1.1186's words, which ended the docstring until then, and
    # v1.1191 (row IDX2) its own after v1.1190's
    assert run == ("A harness's four side counts, its return value checked (DESIGN 7 v1.678), then each count and "
                   "each kind's root plus leaf sum held to ``2**53`` (``_MAX_TOKENS``), the four first (DESIGN 7 "
                   "v1.1186, row PAIRTOK1), each count and each sum compared as ``operator.index`` reads it "
                   "(DESIGN 7 v1.1190, row IDX1). Each sum is the ``+`` of its two sides' ``operator.index`` "
                   "values, a plain ``int``, returned beside the four as the attempt's ``input_tokens`` "
                   "and ``output_tokens`` (DESIGN 7 v1.1191, row IDX2).")
    pair = " ".join(Executor.call_pair.__doc__.split())
    # from v1.1188 (row PAIRTOK4, review iter-1186 nit 1), where `each an int >= 0 that is not a bool, or one that is,
    # from v1.1186, above ``2**53``, alone or as a kind's root plus leaf sum` could be read as naming a bool
    assert pair.count("each an int >= 0 that is not a bool and, from v1.1186, at most ``2**53``, as is each kind's "
                      "root plus leaf sum (DESIGN 7 v1.1186). Under a ``rate_limiter`` ") == 1


# --- the spec -------------------------------------------------------------------------------------------------------

def test_design_7_holds_the_v1_1186_block_after_v1_1185s():
    lines = _lines()
    at, block = _block("- v1.1186 ")
    start, v1185 = _block("- v1.1185 a provider's counts within `2**53` ")
    assert at == start + len(v1185) and lines[at + len(block)].startswith("- v1.1190 the executor's counts read as ")
    # v1.691 followed the block until v1.1190 (row IDX1), whose five lines follow it, and v1.1191's (row IDX2)
    # five follow those
    assert lines[at + len(block) + 5].startswith("- v1.1191 a pair's kind sums from ")
    assert lines[at + len(block) + 10].startswith("- v1.691 the depth in a hand-off's tags ")
    seven = lines.index("## 7. Execution with fallback (`executor.py`)")
    assert seven < at < _block("- v1.937 a provider's counts ")[0]
    assert block[0].startswith("- v1.1186 a pair harness's side counts within `2**53` (row PAIRTOK1, review iter-1185 "
                               "should-fix 1; 7 v1.678 and v1.1185, 4.3 v1.1166): ")
    assert block[0].endswith(" so the block stands directly after v1.1185's.")
    assert [x.split(":")[0] for x in block[1:]] == [
        "  - Rule", "  - The sums", "  - Not in this version", "  - No major version",
        "  - Tests (tests/test_pair_side_ceiling_v1_1186.py)"]
    head, rule, sums, not_in, major, tests = block
    assert head.count("a side count of `10**309` raised `OverflowError: int too large to convert to float` with no "
                      "record") == 1
    for words in ("`harness of pair <pair>: <key> must be at most 2**53, got <value>`",
                  "reads the four side counts in `_SIDE_TOTALS` order, then `root_input_tokens` plus "
                  "`leaf_input_tokens`, then `root_output_tokens` plus `leaf_output_tokens`",
                  "which is row REC9's harness half", "the refusal propagates with no record of that attempt"):
        assert rule.count(words) == 1, words
    assert "so refusing a sum above the ceiling is what keeps every record the executor writes one it reads" in sums
    for words in ("`report`'s record check (8.3 v1.934) still takes no ceiling", "stays row REC9's",
                  "hold to v1.1185 alone"):
        assert not_in.count(words) == 1, words
    for words in ("From v1.1187 (row PAIRTOK2, review iter-1186 should-fix 1) this names v1.937's too",
                  "its Not in this version sentence that a harness's side count too large for a float still raises "
                  "`OverflowError` from `Model.cost` holds to v1.1185 alone"):
        assert not_in.count(words) == 1, words  # from v1.1187 (row PAIRTOK2)
    assert "v1.678's message, `_SIDE_TOTALS`, `CallResult` and `model_routing.__all__` are unchanged" in major
    assert "the order: v1.678's check first, the four in `_SIDE_TOTALS` order, then the two sums" in tests
    assert tests.count("refused in this block's words with no record of that attempt, from `.call_pair` and a hand-off "
                       "given a `harness`; ") == 1  # from row PAIRTOK3, whose hand-off tests above check each case
    assert _no_dash("\n".join(block)) and all(len(x.encode("utf-8")) <= 6000 for x in block)


def test_the_changelog_holds_v1_1186_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1186_and_the_status_line_leads_with_it until v1.1187 (row COMPTOK2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1186_and_its_clause_comes_second_in_the_status_line until v1.1190 (row IDX1),
    # whose clause made v1.1186's the line's last, and
    # test_the_changelog_holds_v1_1186_and_its_clause_ends_the_status_line until v1.1191 (row IDX2),
    # whose clause pushed v1.1186's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-19] == LINE
    assert line[-20].startswith("- v1.1185 (2026-12-31): ")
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
    assert sum(x.startswith("- v1.1186 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row COMPTOK2); v1.1186, " not in status and CLAUSE not in status  # from v1.1191 (row IDX2), whose clause pushed v1.1186's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SHOWN11)" not in status and "; v1.1181, " not in status  # from v1.1204 (row CL1)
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
