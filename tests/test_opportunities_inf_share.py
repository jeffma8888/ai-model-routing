"""DESIGN 8.3 v1.940 (row REC7, 8.3 v1.936's Not in this version): `spend_share` of a total past the largest float.

Through v1.939 `opportunities` gave each row's `spend_share` as its `cost_usd` over the total over the tasks, None
only when that total was 0, so on a log whose costs sum past the largest float (v1.936: the total is `inf`) a task
whose own `cost_usd` is `inf` got NaN, `inf` over `inf`, and a task with a finite cost got 0.0. From v1.940 every
row's `spend_share` is None when the total is `inf`, as when it is 0. Committed ahead of the code (v1.940 red
commit): every test below that sums past the largest float, or reads the docstring, fails on v1.939.
"""

import contextlib
import io
import json
import math
import sys

import pytest

from model_routing import opportunities
from model_routing.cli import main
from test_report_record_values import CHANGELOG, DESIGN, NO_DASH, attempt

LARGEST = sys.float_info.max


def costs(*values, per_task=True):
    """One record per value: tasks t, u, w, ... in order, or all of task t."""
    return [attempt(f"c{i}", task="tuvwxyz"[i] if per_task else "t", cost_usd=value) for i, value in enumerate(values)]


def shares(rows):
    return [(row["task"], row["spend_share"]) for row in rows]


def cli(path, *extra):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(["report", "--log", str(path), "--opportunities", *extra])
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def _refuse(constant):
    raise ValueError(f"no JSON value: {constant}")


# --- the rule -----------------------------------------------------------------------------------------------------

def test_the_sums_past_the_largest_float_that_the_cases_below_rely_on():
    assert math.fsum([1e308, 7e307]) == 1.7e308
    assert math.fsum([LARGEST, 1e291]) == LARGEST          # under half the last place: rounds down
    for terms in ([1e308, 1e308], [LARGEST, 1e292]):       # over it: the exact sum rounds past the largest float
        with pytest.raises(OverflowError):
            math.fsum(terms)


def test_two_tasks_whose_costs_total_inf_state_no_share():
    rows = opportunities(costs(1e308, 1e308))
    assert rows == [
        {"task": task, "calls": 1, "days": 1, "calls_per_day": 1.0, "cost_usd": 1e308, "spend_share": None,
         "cost_per_call_usd": 1e308, "cost_per_day_usd": 1e308} for task in ("t", "u")]


def test_with_audits_and_a_target_every_other_key_is_v1_939_s():
    rows = opportunities(costs(1e308, 1e308), audits={"c0": True, "c1": False})
    assert [(r["task"], r["spend_share"], r["cost_per_success_usd"]) for r in rows] == [
        ("t", None, 1e308), ("u", None, None)]
    rows = opportunities(costs(1e308, 1e308), target_cost_per_call=0.5)
    assert [(r["task"], r["spend_share"], r["target_cost_per_call_usd"], r["saving_per_day_usd"]) for r in rows] == [
        ("t", None, 0.5, 1e308), ("u", None, 0.5, 1e308)]


def test_a_task_whose_cost_is_inf_and_the_task_beside_it_state_no_share():
    rows = opportunities(costs(1e308, 1e308, per_task=False) + [attempt("c9", task="u", cost_usd=0.5)])
    assert [(r["task"], r["cost_usd"], r["spend_share"]) for r in rows] == [("t", math.inf, None), ("u", 0.5, None)]
    assert not any(isinstance(r["spend_share"], float) and math.isnan(r["spend_share"]) for r in rows)


def test_a_sum_that_rounds_past_the_largest_float_states_no_share():
    assert shares(opportunities(costs(LARGEST, 1e292))) == [("t", None), ("u", None)]


def test_a_total_of_the_largest_float_is_finite_and_keeps_its_shares():
    assert shares(opportunities(costs(LARGEST, 1e291))) == [("t", 1.0), ("u", 0.0)]


def test_a_total_just_below_the_largest_float_keeps_v1_939_s_shares():
    assert shares(opportunities(costs(1e308, 7e307))) == [("t", 0.588235), ("u", 0.411765)]


def test_a_zero_total_still_states_no_share():
    assert shares(opportunities(costs(0.0, 0.0))) == [("t", None), ("u", None)]


def test_a_finite_log_reports_as_at_v1_939_key_for_key():
    records = costs(0.25, 0.25, per_task=False) + [attempt("c8", task="u", cost_usd=0.3),
                                                   attempt("c9", task="w", cost_usd=0.2)]
    assert opportunities(records) == [
        {"task": "t", "calls": 2, "days": 1, "calls_per_day": 2.0, "cost_usd": 0.5, "spend_share": 0.5,
         "cost_per_call_usd": 0.25, "cost_per_day_usd": 0.5},
        {"task": "u", "calls": 1, "days": 1, "calls_per_day": 1.0, "cost_usd": 0.3, "spend_share": 0.3,
         "cost_per_call_usd": 0.3, "cost_per_day_usd": 0.3},
        {"task": "w", "calls": 1, "days": 1, "calls_per_day": 1.0, "cost_usd": 0.2, "spend_share": 0.2,
         "cost_per_call_usd": 0.2, "cost_per_day_usd": 0.2}]


# --- model-routing report --opportunities -------------------------------------------------------------------------

def _write(tmp_path, records):
    path = tmp_path / "calls.jsonl"
    path.write_text("".join(json.dumps(rec) + "\n" for rec in records), encoding="utf-8")
    return path


def test_the_table_prints_n_a_for_each_share(tmp_path):
    for records in (costs(1e308, 1e308), costs(1e308, 1e308, per_task=False) + [attempt("c9", task="u")]):
        code, out, err = cli(_write(tmp_path, records))
        assert (code, err) == (0, "")
        header, rule, *body = out.rstrip("\n").split("\n")
        at = header.split().index("spend_share")
        assert set(rule) == {"-", " "}   # the separator row
        assert [line.split()[at] for line in body] == ["n/a", "n/a"]
        assert "nan" not in out


def test_json_gives_null_for_each_share(tmp_path):
    code, out, err = cli(_write(tmp_path, costs(1e308, 1e308)), "--json")
    assert (code, err) == (0, "")
    rows = json.loads(out, parse_constant=_refuse)   # no NaN or Infinity in the output
    assert [row["spend_share"] for row in rows] == [None, None]
    code, out, err = cli(_write(tmp_path, costs(1e308, 1e308, per_task=False)), "--json")
    assert (code, err) == (0, "") and "NaN" not in out
    assert [row["spend_share"] for row in json.loads(out)] == [None]


# --- the documents ------------------------------------------------------------------------------------------------

def test_the_docstring_names_v1_940():
    doc = " ".join(opportunities.__doc__.split())
    assert doc.count("From v1.940 ``spend_share`` is None in every row when that total is ``inf``, as when it is 0 "
                     "(DESIGN 8.3 v1.940).") == 1


def _eight3():
    text = DESIGN.read_text(encoding="utf-8")
    return text.split("\n### 8.3 ")[1].split("\n## 9. Data files")[0].rstrip("\n").split("\n")


def test_design_8_3_states_v1_940_after_v1_938_and_before_v1_941():
    # named test_design_8_3_ends_with_v1_940_after_v1_938 until v1.941 (row REC10), whose item follows it
    lines = _eight3()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.940 ")]
    end = next(i for i, line in enumerate(lines) if line.startswith("- v1.941 "))  # from v1.941 (row REC10)
    assert end == at + 8
    assert lines[at - 1] == ("  - Not in this version: the CLI naming the log file and line of the record (row REC3). "
                             "`model_routing.__all__` is unchanged. The spend past the largest float that v1.936's "
                             "Not in this version sent to row REC2 was neither taken nor deferred here; 8.3 v1.941 "
                             "(row REC10) takes it.")   # v1.938's last, restated at v1.941 (row REC10)
    assert lines[at].startswith("- v1.940 `opportunities` (row REC7, 8.3 v1.645 and v1.936's Not in this version): "
                                "`spend_share` is None in every row when the total over the tasks is `inf`, as when "
                                "it is 0, where through v1.939 ")
    assert lines[at].endswith("A log whose total over its tasks is finite reports as at v1.939, key for key.")
    assert [line.split(":")[0] for line in lines[at + 1:end]] == [
        "  - Rule", "  - Why None", "  - Not taken", "  - Unchanged", "  - Restated in place",
        "  - Tests (tests/test_opportunities_inf_share.py)", "  - Not in this version"]
    item = "\n".join(lines[at:end])
    for words in ("a task whose `cost_usd` is `inf` got NaN (`inf` over `inf`)",
                  "when the total is finite and above 0, and None in every row when it is 0 (v1.645) or `inf`",
                  "the largest float and `1e292`, whose exact sum rounds past it, while the largest float and "
                  "`1e291` total the largest float, which is finite",
                  "so the total is never NaN or below 0",
                  "shares that sum to no 1 and that read as if a task holding half the spend held none",
                  "prints it as `n/a` in its table and `null` under `--json` (10 v1.645), where NaN printed `nan` "
                  "and `NaN`",
                  "dividing each cost and the total by a power of two",
                  "`cost_usd` included (`inf`, or the finite cost, as at v1.936)",
                  "In tests/test_report_record_sums.py v1.936's two `spend_share` tests read None, each renamed.",
                  "`model_routing.__all__` is unchanged."):
        assert item.count(words) == 1, words
    for line in lines[at:end]:
        assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000


def test_v1_645_s_keys_item_and_v1_936_s_sums_and_tests_items_are_restated():
    eight3 = "\n".join(_eight3())
    assert eight3.count("`spend_share`, the row's `cost_usd` over the `math.fsum` of every row's, None when that sum "
                        "is 0 (or, from v1.940, `inf`: 8.3 v1.940, row REC7); `cost_per_call_usd`") == 1
    assert eight3.count("and its `spend_share`, that cost over `inf`, is 0.0 through v1.939 and None from v1.940 "
                        "(8.3 v1.940, row REC7).\n  - Priced counts: ") == 1
    assert eight3.count("each with `spend_share` 0.0 (None from v1.940, restated at v1.940, row REC7), with and "
                        "without `audits`;") == 1


def test_the_changelog_holds_v1_940_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_940_and_its_clause_comes_second_in_the_status_line until v1.944 (row
    # REC18), whose clause pushed v1.939's off
    # named test_the_changelog_ends_with_v1_940_and_the_status_line_leads_with_it until v1.941 (row REC10),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]
    assert last == (
        "- v1.940 (2026-12-13): spec, code and tests (8.3, row REC7, v1.936's Not in this version). `opportunities` "
        "gives `spend_share` None in every row when its total over the tasks is `inf`, as at a total of 0, where a "
        "task whose `cost_usd` is `inf` got NaN and a finite cost in a total past the largest float got 0.0, so "
        "`model-routing report --opportunities` prints `n/a` and `null`. A log whose total is finite reports as "
        "before, and so do every README transcript and evidence file.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.940 ") for line in changelog) == 1
    assert changelog[-6].startswith("- v1.939 (2026-12-13): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.944, 2026-12-13 (v1.944, ")  # from v1.941 (row REC10)
    assert status.count(
        "(row REC10); v1.940, spec, code and tests: `opportunities` gives `spend_share` None in every row when "
        "its total over the tasks is `inf`, where it gave NaN or 0.0 (row REC7); earlier versions are in "
        "CHANGELOG.md)") == 1
    assert "; v1.939, " not in status and "(row REC3)" not in status  # from v1.944 (row REC18)
    assert "; v1.936, " not in status and "(row REC6)" not in status  # from v1.941 (row REC10)
    # v1.940's clause pushed v1.935's (row REC4) off; the line's last clause is the one the endswith below names
    assert "; v1.935, " not in status and "(row REC4)" not in status
    assert status.endswith(" (row REC7); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
