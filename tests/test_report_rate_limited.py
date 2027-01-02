"""DESIGN 7, 8.3 and 10 v1.815 (row BUDGET4, part BUDGET4c, which closes it): `report` counts the calls a
`RateLimited` ended.

From v1.814 a call that raises its own `RateLimited` writes one throttle record (8.1 v1.814), and every reader of a
log drops it. `report(records, ..., rate_limited=True)` reads them back: each row gains `rate_limited_calls`, the
group's throttle records whose `throttle_event` is `refused`, by `task`, `flavor`, `policy` or `tag:<key>`, the keys
a throttle record holds as its call's attempt records do. The CLI's `report` table is followed, when its logs hold
such a record, by one `rate_limited_calls by task:` line. Without the keyword every row is v1.814's, and a log with
no throttle record prints v1.814's bytes. Committed ahead of the code (v1.815 red commit): every test below that
passes `rate_limited`, reads the signature or reads the CLI's line fails on v1.814.
"""

import contextlib
import copy
import hashlib
import inspect
import io
import json
from pathlib import Path

import pytest

from model_routing import RateLimited, RateLimiter, Registry, report
from model_routing.cli import main
from test_rate_limited_trace import A, B, C, MESSAGES, SIZE, _executor, _fail, _limiter, _ok
from test_record_keys import MESSAGES as SHADOW_MESSAGES, MODELS, Run, router, scenarios
from test_throttle_records import marks, mixed

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
V1_814_KEYS = ["group", "attempts", "ok", "errors", "invalid", "input_tokens", "output_tokens", "cost_usd",
               "routing_cost_usd", "calls", "failed_calls", "fallback_calls", "fallback_rate", "p50_latency_ms",
               "p95_latency_ms", "below_bar_calls"]
ALLOWED = ["task", "flavor", "policy", "tag:team"]
REFUSED_BY = ["model", "family", "pricing_basis", "basis", "pinned_by"]
BULLET_83 = ("- v1.815 `report(records, by=\"model\", audits=None, cache=False, shadow=False, anomalies=False, "
             "registry=None, rate_limited=False)` (row BUDGET4, part BUDGET4c, 8.1 and 7 v1.814): ")
BULLET_10 = "  - v1.815 the calls the rate limiter ended (row BUDGET4, part BUDGET4c, 8.3 v1.815): "


def executor_log():
    """c0 (task o) answered by f/a; c1 (task b, batchable) refused whole, f/a by its limit and f/b and f/c by the
    batch share 0; c2 (task o) refused after an error: f/a refused, f/b fails, f/c refused (reserved at setup)."""
    limiter = _limiter({"f/a": {"rpm_limit": 1}, "f/b": {"rpm_limit": 2}, "f/c": {"rpm_limit": 1}}, batch_share=0)
    limiter.reserve("f/c", 0)
    executor, provider, log = _executor(limiter, {"f/a": _ok, "f/b": _fail, "f/c": _ok})
    executor.call("o", MESSAGES, prompt_tokens=SIZE)
    for task in ("b", "o"):
        with pytest.raises(RateLimited):
            executor.call(task, MESSAGES, prompt_tokens=SIZE)
    return log.records


def clean(records):
    return [rec for rec in records if "throttle_event" not in rec]


def by_group(rows):
    return {row["group"]: row for row in rows}


def zeros(group):
    return {"group": group, "attempts": 0, "ok": 0, "errors": 0, "invalid": 0, "input_tokens": 0,
            "output_tokens": 0, "cost_usd": 0.0, "routing_cost_usd": 0.0, "calls": 0, "failed_calls": 0,
            "fallback_calls": 0, "fallback_rate": 0.0, "p50_latency_ms": None, "p95_latency_ms": None,
            "below_bar_calls": 0}


# --- 8.3 v1.815: the keyword ---------------------------------------------------------------------------------------

def test_the_keyword_follows_registry_and_is_off_by_default():
    # named test_the_keyword_is_the_last_and_off_by_default until v1.892 (row DEADLINE2), which adds
    # `deadline_cut` after it, tests/test_report_deadline_cut.py
    params = inspect.signature(report).parameters
    # from v1.923 (row DEL1ia) `sides` follows `deadline_cut`, tests/test_report_sides.py
    assert list(params)[-7:-2] == ["cache", "shadow", "anomalies", "registry", "rate_limited"]
    assert params["rate_limited"].default is False


def test_the_executor_log_holds_two_throttle_records_and_the_hand_computed_attempts():
    records = executor_log()
    assert [(r["call_id"], r.get("model"), r.get("outcome"), r.get("final"), r.get("throttle_event"),
             r.get("attempts")) for r in records] == [
        ("c0", "f/a", "ok", True, None, None), ("c1", None, None, None, "refused", 0),
        ("c2", "f/b", "error", False, None, None), ("c2", None, None, None, "refused", 1)]


def test_by_task_each_task_counts_its_calls_the_limiter_ended():
    rows = report(executor_log(), by="task", rate_limited=True)
    assert [row["group"] for row in rows] == ["o", "b"]  # o's 0.002 USD first, then b's row of zeros
    o, b = rows
    assert (o["calls"], o["attempts"], o["ok"], o["errors"], o["rate_limited_calls"]) == (1, 2, 1, 1, 1)
    assert b == dict(zeros("b"), rate_limited_calls=1)
    assert o["cost_usd"] == 0.002  # f/a: 1,000 x 1.0 + 200 x 5.0 per 1M
    # every call wrote a final record or a throttle record: c0 the first, c1 and c2 the second
    assert sum(row["calls"] + row["rate_limited_calls"] for row in rows) == 3


def test_with_shadow_the_calls_add_up_once_shadow_calls_is_added(tmp_path):
    # review iter-716 must-fix 1: call-0 answered, its shadow call-1 answered, then every model closed and call-2
    # refused whole, so three calls wrote a final record or a throttle record
    limiter = RateLimiter({m.id: {"rpm_limit": 10} for m in MODELS}, clock=lambda: 0.0)
    run = Run(tmp_path / "shadowed.jsonl", router(shadow_rate=1.0), random=lambda: 0.0, rate_limiter=limiter)
    run.ex.call("t", SHADOW_MESSAGES)
    for m in MODELS:
        limiter.close(m.id, 30)
    with pytest.raises(RateLimited):
        run.ex.call("t", SHADOW_MESSAGES)
    records = run.records
    ended = {r["call_id"] for r in records if r.get("final") is True or r.get("throttle_event") == "refused"}
    assert sorted(ended) == ["call-0", "call-1", "call-2"]
    assert [r.get("shadow") for r in records if r.get("final") is True] == [False, True]
    [plain] = report(records, by="task", rate_limited=True)
    assert (plain["calls"], plain["rate_limited_calls"]) == (2, 1)
    [split] = report(records, by="task", shadow=True, rate_limited=True)
    assert (split["calls"], split["shadow_calls"], split["rate_limited_calls"]) == (1, 1, 1)


def test_without_the_keyword_the_rows_are_v1_814_s():
    records = executor_log()
    rows = report(records, by="task")
    assert rows == report(clean(records), by="task") and [list(row) for row in rows] == [V1_814_KEYS]
    assert all("rate_limited_calls" not in row for row in report(records, by="task", rate_limited=False))


@pytest.mark.parametrize("by, expected", [
    ("task", {"t": 2, "other": 1}),
    ("flavor", {"cost_effective": 2, "cost_blind": 1}),
    ("policy", {"p": 1, "(none)": 2}),
    ("tag:team", {"a": 2, "(none)": 1}),
])
def test_synthetic_throttle_records_by_each_allowed_key(by, expected):
    rows = report(marks([]), by=by, rate_limited=True)
    assert {row["group"]: row["rate_limited_calls"] for row in rows} == expected
    assert all(row == dict(zeros(row["group"]), rate_limited_calls=row["rate_limited_calls"]) for row in rows)
    assert [row["group"] for row in rows] == sorted(expected)  # every cost 0.0, so by group


def test_the_key_comes_after_anomalies_and_before_the_registry_s_three():
    records = executor_log()
    audits = {"c0": True}
    [row] = report(records, by="task", audits=audits, cache=True, shadow=True, anomalies=True,
                   registry=Registry([A, B, C]), rate_limited=True)[:1]
    keys = list(row)
    assert keys[-5:] == ["cache_miss_anomalies", "rate_limited_calls", "cost_at_current_prices_usd",
                         "unpriced_attempts", "unpriced_models"]
    assert keys[-8:-5] == ["shadow_calls", "shadow_failed_calls", "shadow_cost_usd"]
    rows = report(records, by="task", shadow=True, rate_limited=True)
    assert list(rows[0])[-4:] == ["shadow_calls", "shadow_failed_calls", "shadow_cost_usd", "rate_limited_calls"]


def test_a_group_only_throttle_records_reach_has_v1_729_s_zeros_with_every_option():
    rows = by_group(report(executor_log(), by="task", audits={"c0": True}, cache=True, shadow=True,
                           anomalies=True, registry=Registry([A, B, C]), rate_limited=True))
    b = rows["b"]
    assert (b["audited_calls"], b["correct_calls"], b["cost_per_success_usd"], b["successes_per_100k_tokens"]) == (
        0, 0, None, None)
    assert (b["cached_input_tokens"], b["cache_counted_input_tokens"], b["cache_hit_rate"]) == (0, 0, None)
    assert (b["shadow_calls"], b["shadow_failed_calls"], b["shadow_cost_usd"]) == (0, 0, 0.0)
    assert (b["cache_miss_anomalies"], b["rate_limited_calls"]) == (0, 1)
    assert (b["cost_at_current_prices_usd"], b["unpriced_attempts"], b["unpriced_models"]) == (0.0, 0, [])


@pytest.fixture(scope="module")
def logs(tmp_path_factory):
    return scenarios(tmp_path_factory.mktemp("report-rate-limited"))


@pytest.mark.parametrize("by", ALLOWED)
def test_every_other_key_keeps_its_value_on_the_scenario_logs(logs, by):
    for name, records in logs.items():
        plain = by_group(report(records, by=by))
        rows = report(mixed(records), by=by, rate_limited=True)
        assert sum(row["rate_limited_calls"] for row in rows) == 3, name
        for row in rows:
            rest = {key: value for key, value in row.items() if key != "rate_limited_calls"}
            assert rest == plain.get(row["group"], zeros(row["group"])), (name, row["group"])
        assert set(plain) <= {row["group"] for row in rows}, name


def test_a_record_with_another_throttle_event_adds_to_no_key_and_makes_no_row():
    other = dict(marks([])[0], throttle_event="lifted")
    assert report([other], by="task", rate_limited=True) == []
    records = executor_log()
    assert report(records + [other], by="task", rate_limited=True) == report(records, by="task", rate_limited=True)


def test_report_changes_no_record_and_reads_a_generator_once():
    records = executor_log()
    before = copy.deepcopy(records)
    rows = report(iter(records), by="task", rate_limited=True)
    assert records == before and rows == report(records, by="task", rate_limited=True)


@pytest.mark.parametrize("value", [1, 0, None, "true", 1.0])
def test_a_rate_limited_that_is_not_a_bool_is_a_value_error(value):
    with pytest.raises(ValueError) as caught:
        report([], by="task", rate_limited=value)
    assert str(caught.value) == f"rate_limited must be True or False, got {value!r}"


def unread():
    raise AssertionError("a record was read")
    yield  # pragma: no cover


def test_the_checks_come_in_their_order_before_any_record_is_read():
    with pytest.raises(ValueError, match="^shadow must be True or False"):
        report(unread(), shadow=1, anomalies=1, rate_limited=1)
    with pytest.raises(ValueError, match="^anomalies must be True or False"):
        report(unread(), anomalies=1, rate_limited=1)
    with pytest.raises(ValueError, match="^rate_limited must be True or False"):
        report(unread(), rate_limited=1, registry="not a registry")
    with pytest.raises(ValueError, match="^unknown report key 'nope'"):
        report(unread(), by="nope", rate_limited=True)
    with pytest.raises(ValueError, match="^anomalies=True groups by model or task alone"):
        report(unread(), by="flavor", anomalies=True, rate_limited=True)
    with pytest.raises(ValueError, match="^rate_limited=True groups by task, flavor, policy or tag:<key> alone"):
        report(unread(), by="model", anomalies=True, rate_limited=True)
    assert report(iter([]), by="task", anomalies=True, rate_limited=True) == []


@pytest.mark.parametrize("by", REFUSED_BY)
def test_a_by_a_throttle_record_does_not_hold_is_a_value_error(by):
    with pytest.raises(ValueError) as caught:
        report(unread(), by=by, rate_limited=True)
    assert str(caught.value) == ("rate_limited=True groups by task, flavor, policy or tag:<key> alone, since a "
                                 f"throttle record holds no other key report groups by, got by={by!r}")


# --- 10 v1.815: the CLI's line -------------------------------------------------------------------------------------

def cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def write(path, records):
    path.write_text("".join(json.dumps(rec) + "\n" for rec in records), encoding="utf-8")
    return str(path)


def files(tmp_path):
    audits = tmp_path / "audits.jsonl"
    audits.write_text(json.dumps({"call_id": "c0", "correct": True}) + "\n", encoding="utf-8")
    return {"AUDITS": str(audits), "REGISTRY": str(ROOT / "model_routing" / "data" / "models.json")}


EXTRAS = [[], ["--by", "task"], ["--by", "family"], ["--by", "policy"], ["--audits", "AUDITS"], ["--cache"],
          ["--shadow"], ["--anomalies"], ["--by", "task", "--anomalies", "--cache"],
          ["--current-prices", "REGISTRY"]]


def resolved(extra, tmp_path):
    named = files(tmp_path)
    return [named.get(arg, arg) for arg in extra]


@pytest.mark.parametrize("extra", EXTRAS)
def test_the_line_follows_the_table_with_each_option(tmp_path, extra):
    records = executor_log()
    argv = resolved(extra, tmp_path)
    code, out, err = cli(["report", "--log", write(tmp_path / "mixed.jsonl", records)] + argv)
    plain = cli(["report", "--log", write(tmp_path / "clean.jsonl", clean(records))] + argv)
    assert (code, err) == (0, "") and plain[0] == 0 and plain[2] == ""
    assert out == plain[1] + "rate_limited_calls by task: b 1, o 1\n"


def test_the_line_names_each_task_once_in_sorted_order(tmp_path):
    code, out, err = cli(["report", "--log", write(tmp_path / "marks.jsonl", marks([]))])
    assert (code, err) == (0, "")
    assert out.splitlines()[-1] == "rate_limited_calls by task: other 1, t 2"
    assert out.count("rate_limited_calls") == 1


def test_two_logs_are_counted_together(tmp_path):
    records = executor_log()
    first, second = write(tmp_path / "one.jsonl", records[:2]), write(tmp_path / "two.jsonl", records[2:])
    code, out, err = cli(["report", "--log", first, "--log", second])
    assert (code, err) == (0, "") and out.endswith("\nrate_limited_calls by task: b 1, o 1\n")


@pytest.mark.parametrize("extra", [["--json"], ["--by", "task", "--json"], ["--opportunities"],
                                   ["--opportunities", "--json"], ["--delegation"]])
def test_json_opportunities_and_delegation_print_no_line(tmp_path, extra):
    records = executor_log()
    mixed_out = cli(["report", "--log", write(tmp_path / "mixed.jsonl", records)] + extra)
    plain_out = cli(["report", "--log", write(tmp_path / "clean.jsonl", clean(records))] + extra)
    assert mixed_out == plain_out and mixed_out[0] == 0 and "rate_limited_calls" not in mixed_out[1]


# sha256 of f"{code}\n{stdout}\n{stderr}" for each run below, `cli` on the executor log with its throttle records
# dropped (`clean`), computed with the v1.814 package (e7e2c8d) before v1.815 changed `report` and the CLI
V1_814 = [
    ([], "73c55ec16c50aeea9a01e4b52e84290f2ab532d01966e11f2a1f880c19830001"),
    (["--json"], "bf29cda00ccc6e83fa5f3dab3f870ee09a8cd90ab72965e84759df48ad056870"),
    (["--by", "task"], "36ad6e51b1897061f61a474fe413949e8693a1a01b0a628064625373697a5557"),
    (["--by", "task", "--cache", "--shadow", "--json"], "d9243ab4f5758823caa9fa603efd2ddfdb1214aa3f7d4800e0a7ce095ac15cbf"),
    (["--anomalies"], "c24514d5a9e181b0c254cc5a5c3d1cf2d8e6532bd0bde662a77ed10b88225932"),
    (["--by", "family"], "da694c74bc6ab04ea1fae3fc0ef59afab73c0c99cbed6ca81540e7d663ca951a"),
    (["--opportunities"], "5373c7731c84db4a9c9778694d923c874030c930d5082efa3e14c85d33378a07"),
    (["--delegation"], "28a497d99511cdf8d64d828fb02bc9c612a9d55cd20cc6e85179303e9c01120e"),
]


@pytest.mark.parametrize("extra, digest", V1_814)
def test_a_log_without_throttle_records_keeps_its_v1_814_bytes(tmp_path, extra, digest):
    code, out, err = cli(["report", "--log", write(tmp_path / "clean.jsonl", clean(executor_log()))] + extra)
    assert hashlib.sha256(f"{code}\n{out}\n{err}".encode()).hexdigest() == digest
    assert "rate_limited_calls" not in out


# --- the docs ------------------------------------------------------------------------------------------------------

def test_8_3_holds_the_v1_815_bullet_and_states_the_count_and_checks():
    # named test_8_3_ends_with_the_v1_815_bullet_and_states_the_count_and_checks until v1.892 (row DEADLINE2),
    # whose bullet follows it; the bullet's sub-bullets end at that one
    design = DESIGN.read_text(encoding="utf-8")
    eight3 = design[design.index("### 8.3 "):design.index("## 9. ")]
    lines = eight3.rstrip("\n").split("\n")
    [head] = [line for line in lines if line.startswith(BULLET_83)]
    assert design.count(BULLET_83) == 1
    at = lines.index(head)
    end = next(k for k in range(at + 1, len(lines)) if not lines[k].startswith("  - "))
    assert lines[end].startswith("- v1.892 `report(") and end == at + 6
    body = "\n".join(lines[at:end])
    for clause in ("With `rate_limited=False`, the default, every row is v1.814's, key for key",
                   "each row gains one key, `rate_limited_calls`, after v1.569's four, v1.590's three, v1.611's "
                   "three and v1.693's one when they are asked for and before v1.729's three, which stay last",
                   "whose `throttle_event` is the string `refused` (8.1 v1.814)",
                   "over the rows `calls` plus `rate_limited_calls` counts every call that wrote a final record or a "
                   "throttle record, with `shadow=True` once `shadow_calls` is added, since v1.611 moves a shadow's "
                   "final record from `calls` to `shadow_calls` (review iter-716 must-fix 1)",
                   "a record with another `throttle_event` adds to no key and makes no row",
                   "`rate_limited must be True or False, got <value>`",
                   "`rate_limited=True groups by task, flavor, policy or tag:<key> alone, since a throttle record "
                   "holds no other key report groups by, got by=<by>`",
                   "So with `anomalies=True` too only `task` is left.",
                   "Tests (tests/test_report_rate_limited.py)",
                   "`model_routing.__all__` is unchanged."):
        assert body.count(clause) == 1, clause
    assert body.isascii() and "\u2014" not in body and "\u2013" not in body


def test_10_states_the_line_after_v1_729_s_sub_bullet():
    design = DESIGN.read_text(encoding="utf-8")
    ten = design[design.index("## 10. "):design.index("## 11. ")]
    lines = ten.split("\n")
    [line] = [x for x in lines if x.startswith(BULLET_10)]
    before = lines[lines.index(line) - 1]
    assert before.startswith("  - v1.729 `report --log PATH --current-prices REGISTRY` (row PRICE1b, 8.3 v1.729): ")
    for clause in ("`rate_limited_calls by task: <task> <n>, <task> <n>`, each task with such a record once, in "
                   "sorted order",
                   "Logs holding no such record print v1.814's bytes, so every README transcript is unchanged",
                   "`--json`, `--opportunities` and `--delegation` print no such line",
                   "no option is added"):
        assert line.count(clause) == 1, clause
    assert "- `report --log PATH [--by KEY] [--json] [--audits PATH] [--cache] [--shadow] [--anomalies] " \
           "[--current-prices REGISTRY] [--sides]`\n" in design  # the synopsis keeps its options; [--sides] from v1.926 (row DEL1ic1)
    assert line.isascii()


def test_7_restates_v1_792_s_stated_limit_and_v1_793_s_choice():
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    for gone in ("and a call whose every entry is refused writes no record, so a monitor",
                 "cannot count the calls a limiter refused whole",
                 "No throttle record, a third record kind (8.1), is added"):
        assert gone not in seven, gone
    for said in ("a call whose every entry is refused writes one throttle record (8.1 v1.814) and no other, so a "
                 "monitor that reads the records counts the calls a limiter refused whole, `report` with "
                 "`rate_limited=True` per group and the CLI's `report` per task (8.3 and 10 v1.815)",
                 "restated at v1.815, row BUDGET4c: to v1.813 such a call wrote no record",
                 "No throttle record was added at v1.793, so 8.1 was unchanged then",
                 "restated at v1.815, row BUDGET4c: it said no record kind was added"):
        assert seven.count(said) == 1, said


def test_the_changelog_holds_v1_815_and_its_clause_left_the_status_line():
    # named test_the_changelog_and_the_status_line_hold_v1_815 until v1.820 (row DOC67), whose clause pushed
    # v1.815's out of the line
    # one further from the end from v1.820 (row DOC67), whose CHANGELOG line ends the file
    # one further from the end from v1.819 (row T99), whose CHANGELOG line ends the file
    # one further from the end from v1.818 (row BUDGET6), whose CHANGELOG line ends the file
    # one further from the end from v1.817 (row T97), whose CHANGELOG line ends the file
    # named test_the_changelog_ends_with_v1_815_and_the_status_line_leads_with_it until v1.816 (row BUDGET5), whose
    # CHANGELOG line follows it and whose Status clause leads
    # one further from the end from v1.816 (row BUDGET5), whose CHANGELOG line ends the file
    # one further from the end from v1.821 (row T100), whose CHANGELOG line ends the file
    # one further from the end from v1.822 (row E28a), whose CHANGELOG line ends the file
    # one further from the end from v1.823 (row T101), whose CHANGELOG line ends the file
    # one further from the end from v1.824 (row E28b), whose CHANGELOG line ends the file
    # one further from the end from v1.825 (row E28c), whose CHANGELOG line ends the file
    # one further from the end from v1.826 (row DOC68), whose CHANGELOG line ends the file
    # one further from the end from v1.827 (row DOC69a), whose CHANGELOG line ends the file
    # one further from the end from v1.828 (row DOC69b), whose CHANGELOG line ends the file
    # one further from the end from v1.829 (row DOC69c), whose CHANGELOG line ends the file
    # one further from the end from v1.830 (row T102), whose CHANGELOG line ends the file
    # one further from the end from v1.831 (row T103), whose CHANGELOG line ends the file
    # one further from the end from v1.832 (row E28d), whose CHANGELOG line ends the file
    # one further from the end from v1.833 (row CI39), whose CHANGELOG line ends the file
    # one further from the end from v1.834 (row T104), whose CHANGELOG line ends the file
    # one further from the end from v1.835 (row T105), whose CHANGELOG line ends the file
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-390]
    assert line.startswith("- v1.815 (2026-12-05): spec, code and tests (7, 8.3, 10, row BUDGET4, part BUDGET4c, "
                           "which closes it). ")
    assert "`rate_limited_calls`" in line and line.isascii() and len(line.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.815, " not in status and "(row BUDGET4c)" not in status  # from v1.820 (row DOC67)
    assert status.count("; v1.") == 4 and "; v1.810, " not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)")
