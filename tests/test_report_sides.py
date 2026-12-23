"""DESIGN 8.3 v1.923 (row DEL1ia, the first part of row DEL1i): `report` sums a pair call's side tokens.

From v1.678 each attempt record `Executor.call_pair` writes holds `root_input_tokens`, `root_output_tokens`,
`leaf_input_tokens` and `leaf_output_tokens` (8.1 v1.678), and no reader of a log read them. With `sides=True` each
row of `report` gains `pair_attempts`, the group's side records (all four keys, each an int that is not a bool, at
least 0), and the sums of the four over them, after v1.892's `deadline_cut_calls` and before v1.729's three.
Without the keyword every row is v1.922's. Committed ahead of the code (v1.923 red commit): every test below that
passes `sides`, reads the signature or reads the docstring fails on v1.922.
"""

import inspect
from pathlib import Path

import pytest

from model_routing import Completion, FakeProvider, report
from test_call_pair import FIRST, LEAVES, MESSAGES, ROOTS, SIDES, executor, harness
from test_select_pair import PRICES, router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SIDE_KEYS = ["pair_attempts", "root_input_tokens", "root_output_tokens", "leaf_input_tokens", "leaf_output_tokens"]
V1_922_KEYS = ["group", "attempts", "ok", "errors", "invalid", "input_tokens", "output_tokens", "cost_usd",
               "routing_cost_usd", "calls", "failed_calls", "fallback_calls", "fallback_rate", "p50_latency_ms",
               "p95_latency_ms", "below_bar_calls"]
BYS = ["model", "task", "flavor", "family", "pricing_basis", "basis", "pinned_by", "policy", "tag:team"]
NO_DASH = ("\u2013", "\u2014")


def pair_log():
    """call-0: FIRST fails with a ProviderError (0 sides), the next pair answers; call-1: FIRST answers;
    call-2: a plain `.call` on a registry model, 1,000 input and 200 output tokens, no side key."""
    ex, monitor = executor()
    fell = ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness([], {FIRST: "outage"}), tags={"team": "a"})
    ex.call_pair("t", ROOTS, LEAVES, MESSAGES, harness([]), tags={"team": "a"})
    ex.provider = FakeProvider({m: (lambda messages: Completion("ok", 1000, 200)) for m in PRICES})
    plain = ex.call("t", MESSAGES, tags={"team": "b"})
    return monitor.records, fell.model, plain.model


def sides_of(row):
    return [row[key] for key in SIDE_KEYS]


def by_group(rows):
    return {row["group"]: row for row in rows}


# --- 8.3 v1.923: the keyword -----------------------------------------------------------------------------------

def test_the_keyword_is_the_last_and_off_by_default():
    params = inspect.signature(report).parameters
    assert list(params)[-7:] == ["cache", "shadow", "anomalies", "registry", "rate_limited", "deadline_cut", "sides"]
    assert params["sides"].default is False


def test_the_log_holds_three_pair_attempts_and_one_plain_record():
    records, second, plain = pair_log()
    assert [(r["call_id"], r["model"], r["outcome"]) for r in records] == [
        ("call-0", FIRST, "error"), ("call-0", second, "ok"), ("call-1", FIRST, "ok"), ("call-2", plain, "ok")]
    assert [[r.get(k) for k in SIDE_KEYS[1:]] for r in records] == [[0, 0, 0, 0], list(SIDES.values()),
                                                                     list(SIDES.values()), [None] * 4]
    assert second != FIRST and "+" in second and "+" not in plain


def test_by_model_each_pair_sums_its_sides_and_the_plain_model_has_zeros():
    records, second, plain = pair_log()
    rows = by_group(report(records, sides=True))
    assert set(rows) == {FIRST, second, plain}
    # FIRST: the error attempt (0 sides) and call-1's answer (1200, 300, 5000, 800)
    assert sides_of(rows[FIRST]) == [2, 1200, 300, 5000, 800]
    assert sides_of(rows[second]) == [1, 1200, 300, 5000, 800]
    assert sides_of(rows[plain]) == [0, 0, 0, 0, 0]
    for row in rows.values():
        assert list(row) == V1_922_KEYS + SIDE_KEYS
    # a group of side records alone: the sides sum to the row's tokens
    for group in (FIRST, second):
        row = rows[group]
        assert row["root_input_tokens"] + row["leaf_input_tokens"] == row["input_tokens"]
        assert row["root_output_tokens"] + row["leaf_output_tokens"] == row["output_tokens"]


def test_by_task_the_pair_calls_and_the_plain_call_share_a_row():
    records, _, _ = pair_log()
    [row] = report(records, by="task", sides=True)
    assert row["group"] == "t" and sides_of(row) == [3, 2400, 600, 10000, 1600]
    assert (row["input_tokens"], row["output_tokens"]) == (2400 + 10000 + 1000, 600 + 1600 + 200)
    teams = by_group(report(records, by="tag:team", sides=True))
    assert sides_of(teams["a"]) == [3, 2400, 600, 10000, 1600] and sides_of(teams["b"]) == [0, 0, 0, 0, 0]


def test_without_the_keyword_every_row_is_v1_922_s_and_with_it_only_the_five_keys_are_added():
    records, _, _ = pair_log()
    for by in BYS:
        rows = report(records, by=by)
        assert report(records, by=by, sides=False) == rows
        assert all(list(row) == V1_922_KEYS for row in rows)
        added = report(records, by=by, sides=True)
        assert [{k: v for k, v in row.items() if k not in SIDE_KEYS} for row in added] == rows
        assert all(list(row)[-5:] == SIDE_KEYS for row in added)


def test_a_log_with_no_pair_call_gives_zeros():
    records, _, plain = pair_log()
    rows = report(records[3:], sides=True)
    assert [(row["group"], sides_of(row)) for row in rows] == [(plain, [0, 0, 0, 0, 0])]
    assert report([], sides=True) == []


@pytest.mark.parametrize("change", [{"root_input_tokens": None}, {"leaf_output_tokens": True},
                                    {"leaf_input_tokens": -2}, {"root_output_tokens": 300.0},
                                    {"root_input_tokens": "1200"}])
def test_a_record_with_a_bad_count_is_no_side_record_and_adds_zero(change):
    records, _, _ = pair_log()
    changed = dict(records[2], **change)
    [row] = report([changed], sides=True)
    assert sides_of(row) == [0, 0, 0, 0, 0] and row["attempts"] == 1


@pytest.mark.parametrize("missing", SIDE_KEYS[1:])
def test_a_record_with_only_some_of_the_four_is_no_side_record(missing):
    records, _, _ = pair_log()
    partial = {k: v for k, v in records[2].items() if k != missing}
    [row] = report([partial], sides=True)
    assert sides_of(row) == [0, 0, 0, 0, 0]


def test_the_five_keys_come_after_deadline_cut_calls_and_before_the_three_registry_keys():
    records, _, _ = pair_log()
    options = dict(audits={"call-0": True, "call-1": True, "call-2": True}, cache=True, shadow=True, anomalies=True,
                   registry=router().registry, rate_limited=True, deadline_cut=True)
    [base] = report(records, by="task", **options)
    [row] = report(records, by="task", sides=True, **options)
    keys = list(base)
    assert keys[-4:] == ["deadline_cut_calls", "cost_at_current_prices_usd", "unpriced_attempts", "unpriced_models"]
    # from v1.925 (row DEL1ib) a registry beside sides=True adds v1.925's three keys right after the five
    cost_keys = ["root_cost_usd", "leaf_cost_usd", "unpriced_pair_attempts"]
    assert list(row) == keys[:-3] + SIDE_KEYS + cost_keys + keys[-3:]
    assert {k: v for k, v in row.items() if k not in SIDE_KEYS + cost_keys} == base
    assert sides_of(row) == [3, 2400, 600, 10000, 1600]


def test_shadow_anomaly_throttle_and_deadline_records_add_nothing_and_their_groups_have_zeros():
    records, _, _ = pair_log()
    shadow = dict(records[2], call_id="call-9", task="s", shadow=True, pair_id="call-8")
    extra = [shadow, {"anomaly": "cache_miss", "task": "a", "model": FIRST, **SIDES},
             {"throttle_event": "refused", "task": "r", "call_id": "call-7", **SIDES},
             {"deadline_event": "cut", "task": "d", "call_id": "call-6", **SIDES}]
    rows = by_group(report(records + extra, by="task", shadow=True, anomalies=True, rate_limited=True,
                           deadline_cut=True, sides=True))
    assert set(rows) == {"t", "s", "a", "r", "d"}
    assert sides_of(rows["t"]) == [3, 2400, 600, 10000, 1600]
    for group in "sard":
        assert sides_of(rows[group]) == [0, 0, 0, 0, 0]
    # without shadow=True a shadow record is read as a routed one, so its sides count
    assert sides_of(by_group(report(records + [shadow], by="task", sides=True))["s"]) == [1, 1200, 300, 5000, 800]


@pytest.mark.parametrize("bad", [1, 0, None, "true", 1.0])
def test_a_sides_that_is_not_a_bool_raises_before_any_record_is_read(bad):
    def unread():
        raise AssertionError("a record was read")
        yield  # pragma: no cover

    with pytest.raises(ValueError, match=r"^sides must be True or False, got " + repr(bad).replace(".", r"\.") + "$"):
        report(unread(), sides=bad)


def test_the_check_comes_after_deadline_cut_s_and_before_registry_s():
    with pytest.raises(ValueError, match="^deadline_cut must be True or False"):
        report([], deadline_cut="x", sides="y")
    with pytest.raises(ValueError, match="^sides must be True or False"):
        report([], sides="y", registry=object())
    with pytest.raises(TypeError, match="^registry must be a Registry or None"):
        report([], sides=True, registry=object())


@pytest.mark.parametrize("by", BYS)
def test_every_by_is_allowed(by):
    records, _, _ = pair_log()
    rows = report(records, by=by, sides=True)
    assert sum(row["pair_attempts"] for row in rows) == 3
    assert sum(row["leaf_input_tokens"] for row in rows) == 10000


def test_the_docstring_names_the_keyword():
    doc = inspect.getdoc(report)
    assert doc.count("With ``sides=True`` (DESIGN 8.3, v1.923)") == 1
    for key in SIDE_KEYS:
        assert doc.count(f"``{key}``") >= 1, key


# --- the spec ----------------------------------------------------------------------------------------------------

def test_design_8_3_states_v1_923():
    design = DESIGN.read_text(encoding="utf-8")
    eight3 = design[design.index("### 8.3 "):design.index("## 9. Data files")]
    start = eight3.index("\n- v1.923 `report(records, by=\"model\", audits=None, cache=False, shadow=False, "
                         "anomalies=False, registry=None, rate_limited=False, deadline_cut=False, sides=False)` "
                         "(row DEL1ia, the first part of row DEL1i, 7 and 8.1 v1.678): ")
    body = eight3[start:eight3.index("\n- v1.925 `report(")]  # from v1.925 (row DEL1ib) its bullet follows
    bullet = body.strip("\n").split("\n")
    assert bullet[0].startswith("- v1.923 `report(") and all(line.startswith("  - ") for line in bullet[1:])
    assert len(bullet) == 8  # the head and its seven sub-bullets
    for clause in ("With `sides=False`, the default, every row is v1.922's, key for key.",
                   "each row gains five keys, after v1.569's four, v1.590's three, v1.611's three, v1.693's one, "
                   "v1.815's one and v1.892's one when they are asked for and before v1.729's three, which stay last",
                   "A side record is one that holds all four keys, each an `int` that is not a bool, at least 0",
                   "`sides must be True or False, got <value>`",
                   "Any `by` is allowed",
                   "`shadow_pairs` and `pair_results`: they read no side key and need none, since a pair call is "
                   "never shadowed (8.1 v1.678)",
                   "Tests (tests/test_report_sides.py)",
                   "Not in this version: each side's list-price cost from a `registry` (row DEL1ib;",
                   "a `report --sides` option and line in the CLI (row DEL1ic",  # from v1.926 (row DEL1ic1) a pointer follows
                   "`model_routing.__all__` is unchanged."):
        assert body.count(clause) == 1, clause
    assert body.isascii() and not any(d in body for d in NO_DASH)
    assert all(len(line.encode("utf-8")) <= 6_000 for line in body.split("\n"))


def test_7_v1_678_points_to_the_sums():
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    [limits] = [line for line in seven.split("\n")
                if line.startswith("  - Not in this version: a budget (row DEL1g, which v1.681 adds in 7), a shadow, ")]
    assert limits.endswith("`report`, `opportunities`, `shadow_pairs` and `pair_results` reading the side keys (from "
                           "v1.923 `report(..., sides=True)` sums them per row, and `shadow_pairs` and `pair_results` "
                           "need none, since a pair call is never shadowed, 8.3 v1.923; pointer added at v1.923, row "
                           "DEL1ia).")


def test_the_changelog_holds_v1_923_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_923_and_its_clause_comes_second_in_the_status_line until v1.928 (row
    # DOC99), whose clause pushed v1.923's off
    # named test_the_changelog_ends_with_v1_923_and_the_status_line_leads_with_it until v1.924 (row DOC97), whose
    # line follows it, restates it in place (review iter-861 should-fix 2) and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-162]
    assert last.startswith("- v1.923 (2026-12-12): spec, code and tests (7, 8.3, row DEL1i, part DEL1ia). "
                           "`report(..., sides=True)` gives each row `pair_attempts` and the sums of the four side "
                           "token keys over its side records, those of `.call_pair` and of `.call_delegated` given a "
                           "`harness`, so a service")
    assert last.endswith("Without the flag every row keeps its bytes, and so do the CLI's `report`, every README "
                         "transcript and evidence file.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.923 ") for line in changelog) == 1
    assert changelog[-163].startswith("- v1.922 (2026-12-12): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")  # from v1.924 (row DOC97)
    # v1.928's clause (row DOC99) pushed v1.923's (row DEL1ia) off
    assert "; v1.923, " not in status and "(row DEL1ia)" not in status
    # v1.927's clause (row DEL1ic2) pushed v1.922's (row ENSEMBLE4c) off
    assert "; v1.922, " not in status
    # v1.923's clause pushed v1.918's (row DOC94) off, and v1.924's v1.919's (row DOC91); the line's last clause is
    # the one the endswith below names
    assert "; v1.919, " not in status and "(row DOC91)" not in status
    assert "; v1.918, " not in status and "(row DOC94)" not in status
    assert status.count("; v1.") == 4 and status.isascii()
    assert status.endswith("`OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")
