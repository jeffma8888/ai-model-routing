"""DESIGN 8.3 and 10 v1.729 (row PRICE1b): `report` states the logged calls' spend at today's prices.

Each monitor record keeps the cost its call was logged at (`cost_usd`, 8.1), so a newer price file changes no
row of `report`. `report(records, ..., registry=REGISTRY)` and `model-routing report --current-prices REGISTRY` add,
beside `cost_usd`, `cost_at_current_prices_usd`: each record repriced by `Model.cost` at that registry's prices
with its own logged token counts, cached reads and cache writes at the cache prices (4.1 v1.587). A record whose
model the registry lacks is counted and named apart (`unpriced_attempts`, `unpriced_models`) and its group's
column is None, never a sum that prices it at zero. Without the keyword every row and every byte of the CLI
output is v1.728's.

The log: c1 and c2 on v/a, logged at 2.0 and 8.0 USD per 1M input and output tokens and 0.5 per 1M cached reads;
c3 on v/b at 1.0 and 4.0 with 1.25 per 1M cache writes; c4 on v/gone, a model neither registry holds.
"""

import contextlib
import hashlib
import inspect
import io
import json
from pathlib import Path

import pytest

from model_routing import Model, Registry, report
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
V1_728_KEYS = ["group", "attempts", "ok", "errors", "invalid", "input_tokens", "output_tokens", "cost_usd",
               "routing_cost_usd", "calls", "failed_calls", "fallback_calls", "fallback_rate", "p50_latency_ms",
               "p95_latency_ms", "below_bar_calls"]
NEW_KEYS = ["cost_at_current_prices_usd", "unpriced_attempts", "unpriced_models"]


def record(call_id, model, task, input_tokens, output_tokens, cost, **extra):
    rec = {"ts": "2026-11-29T10:00:00Z", "call_id": call_id, "task": task, "flavor": "cost_effective",
           "model": model, "family": model.split("/")[0], "attempt": 0, "final": True, "outcome": "ok",
           "error": None, "latency_ms": 5.0, "input_tokens": input_tokens, "output_tokens": output_tokens}
    rec.update(extra)
    rec.update(cost_usd=cost, routing_cost_usd=cost, below_bar=False, basis="measured", tags={})
    return rec


def log():
    """c1: (1000 * 2.0 + 500 * 8.0) / 1e6 = 0.006; c2: (1000 * 2.0 + 1000 * 0.5 + 1000 * 8.0) / 1e6 = 0.0105;
    c3: (600 * 1.0 + 400 * 1.25 + 200 * 4.0) / 1e6 = 0.0019; c4: 0.001 as logged."""
    return [record("c1", "v/a", "t1", 1000, 500, 0.006),
            record("c2", "v/a", "t2", 2000, 1000, 0.0105, cached_input_tokens=1000),
            record("c3", "v/b", "t1", 1000, 200, 0.0019, cache_write_tokens=400),
            record("c4", "v/gone", "t2", 500, 100, 0.001)]


def registry(a_in=2.0, a_out=8.0, a_cached=0.5):
    return Registry([Model("v/a", "v", a_in, a_out, 100_000, price_cached_in=a_cached),
                     Model("v/b", "v", 1.0, 4.0, 100_000, price_cache_write=1.25)])


LOWERED = dict(a_in=1.0, a_out=4.0, a_cached=0.25)


def by_group(rows):
    return {row["group"]: row for row in rows}


# --- 8.3 v1.729: the library -----------------------------------------------------------------------------

def test_the_keyword_defaults_to_none_after_anomalies():
    params = list(inspect.signature(report).parameters.values())
    # v1.815 (row BUDGET4c) adds `rate_limited` after it, tests/test_report_rate_limited.py, and v1.892 (row
    # DEADLINE2) `deadline_cut`, tests/test_report_deadline_cut.py
    # and from v1.923 (row DEL1ia) `sides`, tests/test_report_sides.py
    assert [p.name for p in params][-5:] == ["anomalies", "registry", "rate_limited", "deadline_cut", "sides"]
    assert params[-4].default is None


def test_without_a_registry_every_row_keeps_its_v1_728_keys():
    rows = report(log())
    assert [list(row) for row in rows] == [V1_728_KEYS] * 3
    assert report(log(), registry=None) == rows


def test_at_the_logged_prices_the_column_equals_cost_usd():
    rows = by_group(report(log(), registry=registry()))
    assert rows["v/a"]["cost_at_current_prices_usd"] == rows["v/a"]["cost_usd"] == 0.0165
    assert rows["v/b"]["cost_at_current_prices_usd"] == rows["v/b"]["cost_usd"] == 0.0019


def test_a_lowered_price_lowers_the_column_by_the_hand_computed_amount_and_cost_usd_keeps_its_value():
    before, after = by_group(report(log(), registry=registry())), by_group(report(log(), registry=registry(**LOWERED)))
    # c1: (1000 * 1.0 + 500 * 4.0) / 1e6 = 0.003; c2: (1000 * 1.0 + 1000 * 0.25 + 1000 * 4.0) / 1e6 = 0.00525
    assert after["v/a"]["cost_at_current_prices_usd"] == 0.00825
    assert round(before["v/a"]["cost_at_current_prices_usd"] - after["v/a"]["cost_at_current_prices_usd"], 6) == 0.00825
    assert after["v/b"]["cost_at_current_prices_usd"] == 0.0019
    for group in ("v/a", "v/b", "v/gone"):
        assert {k: v for k, v in after[group].items() if k not in NEW_KEYS} == report(log())[
            [row["group"] for row in report(log())].index(group)]


def test_cache_reads_and_writes_are_priced_at_the_cache_prices():
    cheap_reads = Registry([Model("v/a", "v", 2.0, 8.0, 100_000, price_cached_in=0.0)])
    [row] = report([log()[1]], registry=cheap_reads)
    assert row["cost_at_current_prices_usd"] == 0.01     # (1000 * 2.0 + 1000 * 0.0 + 1000 * 8.0) / 1e6
    no_write_price = Registry([Model("v/b", "v", 1.0, 4.0, 100_000)])
    [row] = report([log()[2]], registry=no_write_price)
    assert row["cost_at_current_prices_usd"] == 0.0018   # the input price on the 400 written tokens


def test_a_model_the_registry_lacks_is_counted_and_named_never_priced_at_zero():
    rows = by_group(report(log(), registry=registry(**LOWERED)))
    assert [rows[g]["unpriced_attempts"] for g in ("v/a", "v/b", "v/gone")] == [0, 0, 1]
    assert [rows[g]["unpriced_models"] for g in ("v/a", "v/b", "v/gone")] == [[], [], ["v/gone"]]
    assert rows["v/gone"]["cost_at_current_prices_usd"] is None
    tasks = by_group(report(log(), by="task", registry=registry(**LOWERED)))
    assert tasks["t1"]["cost_at_current_prices_usd"] == 0.0049   # 0.003 + 0.0019
    assert (tasks["t2"]["cost_at_current_prices_usd"], tasks["t2"]["unpriced_attempts"],
            tasks["t2"]["unpriced_models"]) == (None, 1, ["v/gone"])
    two = log() + [record("c5", "v/zz", "t2", 10, 10, 0.0), record("c6", "v/gone", "t2", 10, 10, 0.0)]
    tasks = by_group(report(two, by="task", registry=registry()))
    assert (tasks["t2"]["unpriced_attempts"], tasks["t2"]["unpriced_models"]) == (3, ["v/gone", "v/zz"])


def test_the_three_keys_come_last_after_every_other_option():
    shadowed = log() + [record("s1", "v/b", "t1", 1000, 0, 0.001, pair_id="c1", shadow=True)]
    rows = report(shadowed, audits={"c1": True}, cache=True, shadow=True, anomalies=True, registry=registry())
    plain = report(shadowed, audits={"c1": True}, cache=True, shadow=True, anomalies=True)
    assert [list(row) for row in rows] == [list(row) + NEW_KEYS for row in plain]
    assert [{k: v for k, v in row.items() if k not in NEW_KEYS} for row in rows] == plain


def test_with_shadow_the_column_reads_the_routed_records_alone():
    shadowed = log() + [record("s1", "v/b", "t1", 1000, 0, 0.001, pair_id="c1", shadow=True)]
    rows = by_group(report(shadowed, shadow=True, registry=registry()))
    assert rows["v/b"]["cost_at_current_prices_usd"] == 0.0019 and rows["v/b"]["shadow_cost_usd"] == 0.001
    only = by_group(report([record("s2", "v/b", "t1", 1000, 0, 0.001, pair_id="c9", shadow=True)], shadow=True,
                           registry=registry()))
    assert (only["v/b"]["cost_at_current_prices_usd"], only["v/b"]["unpriced_attempts"],
            only["v/b"]["unpriced_models"]) == (0.0, 0, [])
    assert by_group(report(shadowed, registry=registry()))["v/b"]["cost_at_current_prices_usd"] == 0.0029


def unread():
    raise AssertionError("a record was read")
    yield


@pytest.mark.parametrize("value", [{}, "models.json", [Model("v/a", "v", 1.0, 1.0, 1)]])
def test_a_registry_that_is_not_a_registry_is_a_type_error_before_any_record_is_read(value):
    with pytest.raises(TypeError) as caught:
        report(unread(), registry=value)
    assert str(caught.value) == f"registry must be a Registry or None, got {type(value).__name__}"


def test_the_shadow_and_anomalies_checks_come_first_then_registry_then_an_unknown_by():
    with pytest.raises(ValueError, match="^shadow must be"):
        report(unread(), shadow=1, registry={})
    with pytest.raises(ValueError, match="^anomalies must be"):
        report(unread(), anomalies=1, registry={})
    with pytest.raises(TypeError):
        report(unread(), by="nope", registry={})
    with pytest.raises(ValueError):
        report(unread(), by="nope", registry=registry())


def test_a_cache_count_that_model_cost_refuses_names_its_call_id():
    bad = [record("c7", "v/a", "t1", 100, 10, 0.0, cached_input_tokens=80, cache_write_tokens=40)]
    with pytest.raises(ValueError) as caught:
        report(bad, registry=registry())
    assert str(caught.value).startswith("call_id 'c7': cached_input_tokens 80 plus cache_write_tokens 40 is over "
                                        "input_tokens 100")
    assert report([record("c8", "v/gone", "t1", 100, 10, 0.0, cached_input_tokens=True)], registry=registry())


def test_report_changes_no_record():
    records = log()
    before = json.dumps(records)
    report(records, registry=registry(**LOWERED))
    assert json.dumps(records) == before


# --- 10 v1.729: the CLI ----------------------------------------------------------------------------------

def cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def write_log(tmp_path):
    path = tmp_path / "calls.jsonl"
    path.write_text("".join(json.dumps(rec) + "\n" for rec in log()), encoding="utf-8")
    return str(path)


def write_registry(tmp_path):
    rows = [{"id": "v/a", "family": "v", "price_in": 1.0, "price_out": 4.0, "context_window": 100000,
             "price_cached_in": 0.25},
            {"id": "v/b", "family": "v", "price_in": 1.0, "price_out": 4.0, "context_window": 100000,
             "price_cache_write": 1.25}]
    path = tmp_path / "models.json"
    path.write_text(json.dumps({"version": "t", "as_of": "2026-11-29", "currency": "USD", "models": rows}),
                    encoding="utf-8")
    return str(path)


def test_the_table_gains_three_columns_last(tmp_path):
    code, out, err = cli(["report", "--log", write_log(tmp_path), "--current-prices", write_registry(tmp_path)])
    lines = out.splitlines()
    assert (code, err) == (0, "")
    assert lines[0].split() == ["model", "calls", "attempts", "errors", "invalid", "fallback_calls", "fallback_rate",
                                "cost_usd", "routing_cost_usd", "p50_ms", "p95_ms", "cost_at_current_prices_usd",
                                "unpriced_attempts", "unpriced_models"]
    assert lines[2].split() == ["v/a", "2", "2", "0", "0", "0", "0.000", "0.016500", "0.016500", "5.0", "5.0",
                                "0.008250", "0", "-"]
    assert lines[3].split() == ["v/b", "1", "1", "0", "0", "0", "0.000", "0.001900", "0.001900", "5.0", "5.0",
                                "0.001900", "0", "-"]
    assert lines[4].split() == ["v/gone", "1", "1", "0", "0", "0", "0.000", "0.001000", "0.001000", "5.0", "5.0",
                                "n/a", "1", "v/gone"]
    assert len(lines) == 5


def test_the_columns_follow_cache_and_anomalies_and_join_the_names(tmp_path):
    logged = log() + [record("c5", "v/zz", "t2", 10, 10, 0.0)]
    path = tmp_path / "two.jsonl"
    path.write_text("".join(json.dumps(rec) + "\n" for rec in logged), encoding="utf-8")
    code, out, err = cli(["report", "--log", str(path), "--by", "task", "--cache", "--anomalies",
                          "--current-prices", write_registry(tmp_path)])
    lines = out.splitlines()
    assert (code, err) == (0, "")
    assert lines[0].split()[-7:] == ["cached_input_tokens", "cache_counted_input_tokens", "cache_hit_rate",
                                     "cache_miss_anomalies"] + NEW_KEYS
    assert lines[2].split()[0] == "t2" and lines[2].split()[-3:] == ["n/a", "2", "v/gone,v/zz"]


def test_json_prints_report_rows_with_the_keys(tmp_path):
    code, out, err = cli(["report", "--log", write_log(tmp_path), "--current-prices", write_registry(tmp_path),
                          "--json"])
    assert (code, err) == (0, "")
    assert json.loads(out) == report(log(), registry=registry(**LOWERED))


@pytest.mark.parametrize("flag, message", [
    ("--delegation", "error: --delegation reads mode records alone, so it takes no --current-prices\n"),
    ("--opportunities", "error: --opportunities groups by task alone, so it takes no --current-prices\n")])
def test_another_report_with_the_option_exits_2_before_any_path_is_read(tmp_path, flag, message):
    code, out, err = cli(["report", "--log", str(tmp_path / "missing.jsonl"), flag, "--current-prices",
                          str(tmp_path / "missing.json")])
    assert (code, out, err) == (2, "", message)


def test_a_registry_that_cannot_be_read_exits_2_before_the_log(tmp_path):
    code, out, err = cli(["report", "--log", str(tmp_path / "missing.jsonl"), "--current-prices",
                          str(tmp_path / "missing.json")])
    assert (code, out) == (2, "") and "missing.json" in err and "missing.jsonl" not in err and err.count("\n") == 1


# sha256 of f"{code}\n{stdout}\n{stderr}" for each run below, `cli` on `write_log`'s log, computed with the v1.728
# package (39948f7), before v1.729 changed `report` and the CLI
V1_728 = [
    ([], "d224a91c0d843e80a7ba27f5c150dbdcb9c50f00ca197e11f102672e45710a5f"),
    (["--json"], "bdfe649bdc864564cd1e435b3c46f20eebcb7f647c78f368d16bf26c8cb26a78"),
    (["--by", "task"], "444bbce2b889a9952556d73f6df3071e83ee835eefb325421b21e5c402ace02d"),
    (["--cache"], "dfa9004afb6a9748481871610c953165005cc6ec0f98a7246e290654131f99a1"),
    (["--shadow"], "f662a85650c2d426424cc2c37ee403966e3ce6c9b28e29f3c6022caa4d2d80c5"),
    (["--anomalies"], "b276f30fd7aa029b24b30f77c91065c2f54953b50dade28462f48cd1164eced5"),
    (["--by", "task", "--cache", "--shadow", "--anomalies", "--json"],
     "a52c99db343a616d8107efe4ca37725363f1b62d741ead0cc67d56aee4f554ff"),
    (["--by", "family"], "14e2f091d87db0c7c7531ddd214928b76f4eaf6bdddeb179917708d84763c2b9"),
    (["--opportunities"], "d27ca6d44bc20577dcf8103a5b245fb1712d144126d21552e28a5da1539891e3"),
    (["--opportunities", "--json"], "1add367b3cbf6f26efd37c81491a88d41df924c752d6b0b617cf4360cae5913f"),
    (["--delegation"], "28a497d99511cdf8d64d828fb02bc9c612a9d55cd20cc6e85179303e9c01120e"),
]


@pytest.mark.parametrize("extra, digest", V1_728)
def test_without_the_option_each_report_keeps_its_v1_728_bytes(tmp_path, extra, digest):
    code, out, err = cli(["report", "--log", write_log(tmp_path)] + extra)
    assert hashlib.sha256(f"{code}\n{out}\n{err}".encode()).hexdigest() == digest


# --- the docs --------------------------------------------------------------------------------------------

def test_report_help_names_the_option():
    out = io.StringIO()
    with contextlib.redirect_stdout(out), pytest.raises(SystemExit) as stop:
        main(["report", "--help"])
    assert stop.value.code == 0 and "--current-prices" in out.getvalue()


def test_design_states_v1_729_in_8_3_and_10_and_the_changelog_the_version():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    eight3 = design[design.index("### 8.3 "):design.index("## 9. ")]
    ten = design[design.index("## 10. "):design.index("## 11. ")]
    lead = ("- v1.729 `report(records, by=\"model\", audits=None, cache=False, shadow=False, anomalies=False, "
            "registry=None)` (row PRICE1b, 4.1 v1.587 and v1.716): ")
    lines = eight3.splitlines()
    [mine] = [line for line in lines if line.startswith(lead)]
    at = lines.index(mine)
    assert lines[at - 1].startswith("  - Not in this version: the README sentence (row CACHE2c")
    subs = lines[at + 1:at + 6]
    names = [line.split(":", 1)[0].split(",")[0].split(" (")[0] for line in subs]
    assert names == ["  - Repricing", "  - Rows", "  - Checks", "  - Tests", "  - Not in this version"]
    for kept in ("`cost_at_current_prices_usd`", "`unpriced_attempts`", "`unpriced_models`", "never priced at zero",
                 "`model_routing.__all__` is unchanged", "(row PRICE1c)"):
        assert sum(line.count(kept) for line in [mine] + subs) >= 1, kept
    assert ("- `report --log PATH [--by KEY] [--json] [--audits PATH] [--cache] [--shadow] [--anomalies] "
            "[--current-prices REGISTRY] [--sides]`") in ten  # [--sides] from v1.926 (row DEL1ic1)
    ten_lines = ten.splitlines()
    [cli_line] = [line for line in ten_lines if line.startswith(
        "  - v1.729 `report --log PATH --current-prices REGISTRY` (row PRICE1b, 8.3 v1.729): ")]
    assert ten_lines[ten_lines.index(cli_line) - 1].startswith("  - v1.693 `report --log PATH [--by model|task] "
                                                               "--anomalies`")
    for kept in ("error: --delegation reads mode records alone, so it takes no --current-prices",
                 "error: --opportunities groups by task alone, so it takes no --current-prices",
                 "Without the option every output keeps its bytes"):
        assert kept in cli_line, kept
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    # v1.730 (row PRICE1c) added the next line and led the Status line; tests/test_prices_check.py pins both
    assert sum(line.startswith("- v1.729 (2026-11-29): spec, code and tests (8.3, 10, row PRICE1b). ")
               for line in changelog) == 1
    # from v1.734 (row CHAIN2a) the Status line held v1.734 to v1.730, so v1.729's clause is in CHANGELOG.md alone
    assert "; v1.729, " not in design.splitlines()[2]
    for line in [mine, cli_line] + subs:
        assert len(line.encode("utf-8")) <= 6_000 and "\u2014" not in line and "\u2013" not in line


def test_the_price_lesson_says_the_column_ships():
    text = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    lesson = text[text.index("\n### The price of a given score falls fast and unevenly"):]
    line = [x for x in lesson.splitlines() if x.startswith("- In this library: ")][0]
    # the argument is `REGISTRY`, as the parser shows it, from v1.933 (row DOC100)
    assert ("From v1.729 `model-routing report --current-prices REGISTRY` (and `report(..., registry=...)`) adds, "
            "beside each group's logged `cost_usd`, its `cost_at_current_prices_usd`: the same calls at that "
            "file's prices with their own logged token counts, a call whose model the file lacks counted and named "
            "apart, never priced at zero.") in line
    # v1.730 (row PRICE1c) ships the command; tests/test_prices_check.py pins its sentence
    assert "The change left" not in line
    assert "a report column with the logged calls' spend" not in line
