"""DESIGN 8.3 v1.892 (row DEADLINE2): `report` counts the calls a whole-call deadline cut.

From v1.878 a `.call` whose whole-call `deadline_s` cut a route entry writes one deadline record under a monitor (8.1
v1.878), and every reader of a log drops it. `report(records, ..., deadline_cut=True)` reads them back: each row gains
`deadline_cut_calls`, the distinct `call_id`s among the group's deadline records whose `deadline_event` is `cut`, by
`task`, `flavor`, `policy` or `tag:<key>`, the keys a deadline record holds as its call's attempt records do, after
v1.815's `rate_limited_calls` and before v1.729's three. Without the keyword every row is v1.891's, and the CLI's
`report` prints v1.891's bytes on a log with deadline records. Committed ahead of the code (v1.892 red commit): every
test below that passes `deadline_cut`, reads the signature or reads the docstring fails on v1.891.
"""

import contextlib
import copy
import hashlib
import inspect
import io
import json
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, RateLimited, Registry, report
from model_routing.cli import main
from test_deadline_records import marks, mixed
from test_executor_deadline import Reads, Ticking, _slow
from test_executor_deadline_raises import _limited
from test_executor_health import A, B, C, MESSAGES, Clock, _down, _executor, _ok
from test_record_keys import scenarios

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
V1_891_KEYS = ["group", "attempts", "ok", "errors", "invalid", "input_tokens", "output_tokens", "cost_usd",
               "routing_cost_usd", "calls", "failed_calls", "fallback_calls", "fallback_rate", "p50_latency_ms",
               "p95_latency_ms", "below_bar_calls"]
ALLOWED = ["task", "flavor", "policy", "tag:team"]
REFUSED_BY = ["model", "family", "pricing_basis", "basis", "pinned_by"]
BULLET_83 = ("- v1.892 `report(records, by=\"model\", audits=None, cache=False, shadow=False, anomalies=False, "
             "registry=None, rate_limited=False, deadline_cut=False)` (row DEADLINE2, 8.1 and 7 v1.878): ")
NO_DASH = ("\u2013", "\u2014")


def executor_log():
    """c0 (task o) cut: f/a fails after 5 s, past its deadline_s 3.0, so f/b and f/c are not started; c1 answered by
    f/b after f/a fails, with no deadline; c2 the same within a deadline_s of 100.0, which cuts nothing."""
    clock = Clock()
    executor, provider, log, _ = _executor({"f/a": _slow(clock, 5.0, _down), "f/b": _ok, "f/c": _ok}, clock=clock)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, deadline_s=3.0)
    executor.call("o", MESSAGES)
    executor.call("o", MESSAGES, deadline_s=100.0)
    return log.records


def clean(records):
    return [rec for rec in records if "deadline_event" not in rec]


def by_group(rows):
    return {row["group"]: row for row in rows}


def zeros(group):
    return {"group": group, "attempts": 0, "ok": 0, "errors": 0, "invalid": 0, "input_tokens": 0,
            "output_tokens": 0, "cost_usd": 0.0, "routing_cost_usd": 0.0, "calls": 0, "failed_calls": 0,
            "fallback_calls": 0, "fallback_rate": 0.0, "p50_latency_ms": None, "p95_latency_ms": None,
            "below_bar_calls": 0}


# --- 8.3 v1.892: the keyword ---------------------------------------------------------------------------------------

def test_the_keyword_is_the_last_and_off_by_default():
    params = inspect.signature(report).parameters
    # from v1.923 (row DEL1ia) `sides` follows `deadline_cut`, tests/test_report_sides.py
    assert list(params)[-7:-1] == ["cache", "shadow", "anomalies", "registry", "rate_limited", "deadline_cut"]
    assert params["deadline_cut"].default is False


def test_the_executor_log_holds_one_deadline_record_and_the_hand_computed_attempts():
    records = executor_log()
    assert [(r["call_id"], r.get("model"), r.get("outcome"), r.get("final"), r.get("deadline_event"))
            for r in records] == [
        ("c0", "f/a", "error", False, None), ("c0", None, None, None, "cut"), ("c1", "f/a", "error", False, None),
        ("c1", "f/b", "ok", True, None), ("c2", "f/a", "error", False, None), ("c2", "f/b", "ok", True, None)]
    assert records[1]["deadline_cut"] == ["f/b", "f/c"]


def test_by_task_the_task_counts_its_one_cut_call_beside_its_two_answered():
    [o] = report(executor_log(), by="task", deadline_cut=True)
    assert (o["group"], o["calls"], o["attempts"], o["ok"], o["errors"], o["failed_calls"]) == ("o", 2, 5, 2, 3, 0)
    assert o["deadline_cut_calls"] == 1 and list(o) == V1_891_KEYS + ["deadline_cut_calls"]
    assert o["cost_usd"] == 0.008  # f/b twice: 1,000 x 2.0 + 200 x 10.0 per 1M each
    # every call wrote a final record or a deadline record: c1 and c2 the first, c0 the second
    assert o["calls"] + o["deadline_cut_calls"] == 3


def test_without_the_keyword_the_rows_are_v1_891_s():
    records = executor_log()
    rows = report(records, by="task")
    assert rows == report(clean(records), by="task") and [list(row) for row in rows] == [V1_891_KEYS]
    assert report(records, by="task", deadline_cut=False) == rows


def test_a_call_cut_before_its_first_entry_gives_its_task_a_row_of_zeros_with_every_option():
    clock = Reads(10.0, 14.0)  # the start read, the read before f/a
    executor, provider, log, _ = _executor({"f/a": _ok, "f/b": _ok, "f/c": _ok}, clock=clock)
    with pytest.raises(AllModelsFailed):
        executor.call("o", MESSAGES, deadline_s=4)
    [rec] = log.records
    assert rec["deadline_cut"] == ["f/a", "f/b", "f/c"] and provider.calls == []
    assert report(log.records, by="task", deadline_cut=True) == [dict(zeros("o"), deadline_cut_calls=1)]
    [o] = report(log.records, by="task", audits={"c0": True}, cache=True, shadow=True, anomalies=True,
                 registry=Registry([A, B, C]), rate_limited=True, deadline_cut=True)
    assert (o["audited_calls"], o["correct_calls"], o["cost_per_success_usd"], o["successes_per_100k_tokens"]) == (
        0, 0, None, None)
    assert (o["cached_input_tokens"], o["cache_counted_input_tokens"], o["cache_hit_rate"]) == (0, 0, None)
    assert (o["shadow_calls"], o["shadow_failed_calls"], o["shadow_cost_usd"]) == (0, 0, 0.0)
    assert (o["cache_miss_anomalies"], o["rate_limited_calls"], o["deadline_cut_calls"]) == (0, 0, 1)
    assert (o["cost_at_current_prices_usd"], o["unpriced_attempts"], o["unpriced_models"]) == (0.0, 0, [])


def test_a_cut_call_that_raises_rate_limited_is_in_both_counts():
    clock = Ticking()  # start 0, before f/a 1, f/a's reads 2 and 3, before f/b 4, before f/c 5
    executor, provider, log, _ = _limited(clock)
    with pytest.raises(RateLimited):
        executor.call("o", MESSAGES, deadline_s=4.5)
    assert [r.get("throttle_event") or r.get("deadline_event") or r["model"] for r in log.records] == [
        "f/a", "refused", "cut"]
    [both] = report(log.records, by="task", rate_limited=True, deadline_cut=True)
    assert (both["calls"], both["rate_limited_calls"], both["deadline_cut_calls"]) == (0, 1, 1)
    assert list(both)[-2:] == ["rate_limited_calls", "deadline_cut_calls"]
    [cut] = report(log.records, by="task", deadline_cut=True)
    assert "rate_limited_calls" not in cut and cut["deadline_cut_calls"] == 1 and cut["errors"] == 1


@pytest.mark.parametrize("by, expected", [
    ("task", {"t": 2, "other": 1}),
    ("flavor", {"cost_effective": 2, "cost_blind": 1}),
    ("policy", {"p": 1, "(none)": 2}),
    ("tag:team", {"a": 2, "(none)": 1}),
])
def test_synthetic_deadline_records_by_each_allowed_key(by, expected):
    rows = report(marks([]), by=by, deadline_cut=True)
    assert {row["group"]: row["deadline_cut_calls"] for row in rows} == expected
    assert all(row == dict(zeros(row["group"]), deadline_cut_calls=row["deadline_cut_calls"]) for row in rows)
    assert [row["group"] for row in rows] == sorted(expected)  # every cost 0.0, so by group


def test_a_record_that_comes_twice_counts_once_and_a_json_array_call_id_counts_alone():
    records = executor_log()
    [cut] = [rec for rec in records if "deadline_event" in rec]
    assert report(records + [cut], by="task", deadline_cut=True) == report(records, by="task", deadline_cut=True)
    listed = dict(cut, call_id=["c0"])
    assert [row["deadline_cut_calls"] for row in report([listed, listed], by="task", deadline_cut=True)] == [2]
    other = dict(cut, task="x")  # the same call_id in another group counts there too
    assert {row["group"]: row["deadline_cut_calls"] for row in report([cut, other], by="task", deadline_cut=True)} == {
        "o": 1, "x": 1}


def test_a_json_object_call_id_counts_alone_as_an_array_does():
    # row T135 (review iter-808 nit 1): 8.3 v1.892 names a JSON array or object, and the test above probes an array
    [cut] = [rec for rec in executor_log() if "deadline_event" in rec]
    keyed = dict(cut, call_id={"id": "c0"})
    assert [row["deadline_cut_calls"] for row in report([keyed, keyed], by="task", deadline_cut=True)] == [2]
    assert [row["deadline_cut_calls"] for row in report([keyed, cut], by="task", deadline_cut=True)] == [2]


def test_the_key_comes_after_rate_limited_calls_and_before_the_registry_s_three():
    records = executor_log()
    [row] = report(records, by="task", audits={"c1": True}, cache=True, shadow=True, anomalies=True,
                   registry=Registry([A, B, C]), rate_limited=True, deadline_cut=True)
    keys = list(row)
    assert keys[-6:] == ["cache_miss_anomalies", "rate_limited_calls", "deadline_cut_calls",
                         "cost_at_current_prices_usd", "unpriced_attempts", "unpriced_models"]
    assert keys[-9:-6] == ["shadow_calls", "shadow_failed_calls", "shadow_cost_usd"]
    [row] = report(records, by="task", shadow=True, deadline_cut=True)
    assert list(row)[-4:] == ["shadow_calls", "shadow_failed_calls", "shadow_cost_usd", "deadline_cut_calls"]
    [row] = report(records, by="task", registry=Registry([A, B, C]), deadline_cut=True)
    assert list(row)[-4:] == ["deadline_cut_calls", "cost_at_current_prices_usd", "unpriced_attempts",
                              "unpriced_models"]


@pytest.fixture(scope="module")
def logs(tmp_path_factory):
    return scenarios(tmp_path_factory.mktemp("report-deadline-cut"))


@pytest.mark.parametrize("by", ALLOWED)
def test_every_other_key_keeps_its_value_on_the_scenario_logs(logs, by):
    for name, records in logs.items():
        plain = by_group(report(records, by=by))
        rows = report(mixed(records), by=by, deadline_cut=True)
        assert sum(row["deadline_cut_calls"] for row in rows) == 3, name  # three call_ids, one record each
        for row in rows:
            rest = {key: value for key, value in row.items() if key != "deadline_cut_calls"}
            assert rest == plain.get(row["group"], zeros(row["group"])), (name, row["group"])
        assert set(plain) <= {row["group"] for row in rows}, name
        assert report(mixed(records), by=by) == report(records, by=by), name


def test_a_record_with_another_deadline_event_adds_to_no_key_and_makes_no_row():
    other = dict(marks([])[0], deadline_event="lifted")
    assert report([other], by="task", deadline_cut=True) == []
    records = executor_log()
    assert report(records + [other], by="task", deadline_cut=True) == report(records, by="task", deadline_cut=True)


def test_report_changes_no_record_and_reads_a_generator_once():
    records = executor_log()
    before = copy.deepcopy(records)
    rows = report(iter(records), by="task", deadline_cut=True)
    assert records == before and rows == report(records, by="task", deadline_cut=True)


@pytest.mark.parametrize("value", [1, 0, None, "true", 1.0])
def test_a_deadline_cut_that_is_not_a_bool_is_a_value_error(value):
    with pytest.raises(ValueError) as caught:
        report([], by="task", deadline_cut=value)
    assert str(caught.value) == f"deadline_cut must be True or False, got {value!r}"


def unread():
    raise AssertionError("a record was read")
    yield  # pragma: no cover


def test_the_checks_come_in_their_order_before_any_record_is_read():
    with pytest.raises(ValueError, match="^rate_limited must be True or False"):
        report(unread(), rate_limited=1, deadline_cut=1)
    with pytest.raises(ValueError, match="^deadline_cut must be True or False"):
        report(unread(), deadline_cut=1, registry="not a registry")
    with pytest.raises(TypeError, match="^registry must be a Registry or None"):
        report(unread(), by="nope", registry="not a registry", deadline_cut=True)
    with pytest.raises(ValueError, match="^unknown report key 'nope'"):
        report(unread(), by="nope", deadline_cut=True)
    with pytest.raises(ValueError, match="^anomalies=True groups by model or task alone"):
        report(unread(), by="flavor", anomalies=True, deadline_cut=True)
    with pytest.raises(ValueError, match="^rate_limited=True groups by task, flavor, policy or tag:<key> alone"):
        report(unread(), by="model", rate_limited=True, deadline_cut=True)
    with pytest.raises(ValueError, match="^deadline_cut=True groups by task, flavor, policy or tag:<key> alone"):
        report(unread(), by="model", anomalies=True, deadline_cut=True)
    assert report(iter([]), by="task", anomalies=True, rate_limited=True, deadline_cut=True) == []


@pytest.mark.parametrize("by", REFUSED_BY)
def test_a_by_a_deadline_record_does_not_hold_is_a_value_error(by):
    with pytest.raises(ValueError) as caught:
        report(unread(), by=by, deadline_cut=True)
    assert str(caught.value) == ("deadline_cut=True groups by task, flavor, policy or tag:<key> alone, since a "
                                 f"deadline record holds no other key report groups by, got by={by!r}")


def test_the_docstring_states_the_count():
    doc = " ".join(report.__doc__.split())
    for words in ("With ``deadline_cut=True`` (DESIGN 8.3, v1.892) each row gains ``deadline_cut_calls``",
                  "right after ``rate_limited_calls`` when it is asked for and before the three ``registry`` keys",
                  "the distinct ``call_id`` values among the group's deadline records whose ``deadline_event`` is "
                  "``\"cut\"`` (8.1 v1.878)",
                  "Only ``by`` ``task``, ``flavor``, ``policy`` or ``tag:<key>`` is allowed, since a deadline record "
                  "holds no other group key"):
        assert doc.count(words) == 1, words


# --- the CLI's `report`: v1.891's bytes, and from v1.894 (row DEADLINE4) a text table's line after them ------------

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


# sha256 of f"{code}\n{stdout}\n{stderr}" for each run below, `cli` on the executor log with its deadline record,
# computed with the v1.891 package (8d0a5cf, whose model_routing/ is v1.885's) before v1.892 changed `report`
V1_891 = [
    ([], "47b0a9ff3a5b11f76645d563dcc4adbd722ca6d0e00b947ec15821d1fbf0c37c"),
    (["--json"], "947246266a5bfd87552f099006318b4ec519b13a86c9c9b420c713de0f877445"),
    (["--by", "task"], "0d5d13e0bc68c75ff47e88406628cad1d59022d323fbc2b07a9b2c982cefb5bd"),
    (["--by", "task", "--cache", "--shadow", "--anomalies", "--json"], "15b6d31d4c922b3e705078d12a5bb3c7db3cd5bc51889c8c450c924da4fefc9f"),
    (["--by", "family"], "e617033257ffaed0a6d61f068ba533bc3d4fa4acce508d69400c6133c3b254b5"),
    (["--opportunities"], "92bc8837323c30cf1c7ed2e2679f0f29327d0e7a10c24e0c54b00ed2aa3f037d"),
    (["--delegation"], "28a497d99511cdf8d64d828fb02bc9c612a9d55cd20cc6e85179303e9c01120e"),
]


@pytest.mark.parametrize("extra, digest", V1_891)
def test_the_cli_report_prints_v1_891_s_bytes_on_a_log_with_a_deadline_record_then_v1_894_s_line(tmp_path, extra,
                                                                                                    digest):
    # named test_the_cli_report_prints_v1_891_s_bytes_on_a_log_with_a_deadline_record until v1.894 (row DEADLINE4),
    # whose line follows a text table: the output without the deadline record keeps the v1.891 digest
    records = executor_log()
    found = cli(["report", "--log", write(tmp_path / "mixed.jsonl", records)] + extra)
    plain = cli(["report", "--log", write(tmp_path / "clean.jsonl", clean(records))] + extra)
    text = not {"--json", "--opportunities", "--delegation"} & set(extra)
    assert found == (plain[0], plain[1] + ("deadline_cut_calls by task: o 1\n" if text else ""), plain[2])
    assert plain[0] == 0 and plain[2] == "" and "deadline" not in plain[1]
    assert hashlib.sha256(f"{plain[0]}\n{plain[1]}\n{plain[2]}".encode()).hexdigest() == digest


# --- the docs ------------------------------------------------------------------------------------------------------

def test_8_3_holds_the_v1_892_bullet_before_v1_923_s_and_states_the_count_and_checks():
    # named test_8_3_ends_with_the_v1_892_bullet_and_states_the_count_and_checks until v1.923 (row DEL1ia), whose
    # bullet follows this one's sub-bullets
    design = DESIGN.read_text(encoding="utf-8")
    eight3 = design[design.index("### 8.3 "):design.index("## 9. ")]
    lines = eight3.rstrip("\n").split("\n")
    [head] = [line for line in lines if line.startswith(BULLET_83)]
    assert design.count(BULLET_83) == 1
    assert lines[lines.index(head) - 1].startswith("  - Not in this version: a count per model refused, ")
    after = lines.index(head) + 1
    end = next(i for i in range(after, len(lines)) if lines[i].startswith("- v1.923 `report("))  # from v1.923
    body = "\n".join(lines[lines.index(head):end])
    assert all(line.startswith("  - ") for line in lines[after:end])
    for clause in ("With `deadline_cut=False`, the default, every row is v1.891's, key for key",
                   "each row gains one key, `deadline_cut_calls`, after v1.569's four, v1.590's three, v1.611's "
                   "three, v1.693's one and v1.815's one when they are asked for and before v1.729's three, which "
                   "stay last",
                   "the number of distinct `call_id`s among the group's deadline records whose `deadline_event` is "
                   "the string `cut` (8.1 v1.878)",
                   "so one that is a JSON array or object matches no other and counts alone",
                   "a record that comes twice, as in a log read twice, counts once",
                   "with `shadow=False` over the rows `calls` plus `deadline_cut_calls` counts every call that wrote "
                   "a final record or a deadline record",
                   "so with `rate_limited=True` as well it is in both `rate_limited_calls` and `deadline_cut_calls`",
                   "a record with another `deadline_event` adds to no key and makes no row",
                   "v1.693's at 0, v1.815's at 0 and v1.729's at 0.0, 0 and `[]`",
                   "`deadline_cut must be True or False, got <value>`",
                   "`deadline_cut=True groups by task, flavor, policy or tag:<key> alone, since a deadline record "
                   "holds no other key report groups by, got by=<by>`",
                   "So with `anomalies=True` too only `task` is left.",
                   "Tests (tests/test_report_deadline_cut.py)",
                   "Not in this version: a line in the CLI's `report` output, which still drops deadline records",
                   "`model_routing.__all__` is unchanged."):
        assert body.count(clause) == 1, clause
    assert body.isascii() and not any(d in body for d in NO_DASH)
    assert all(len(line.encode("utf-8")) <= 6_000 for line in body.split("\n"))


def test_7_and_8_1_v1_878_point_to_the_count():
    design = DESIGN.read_text(encoding="utf-8")
    seven = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")]
    [limits] = [line for line in seven.split("\n")
                if line.startswith("  - Stated limits: the last attempt before a cut keeps `final` false, ")]
    assert limits.count("so none counts cut calls in this version (from v1.892 `report` with `deadline_cut=True` "
                        "counts them, 8.3 v1.892; pointer added at v1.892, row DEADLINE2). The docstring") == 1
    eight1 = design[design.index("### 8.1 "):design.index("### 8.2 ")]
    [bullet] = [line for line in eight1.split("\n") if line.startswith("- v1.878 deadline records (row DEADLINE1b2, ")]
    assert bullet.endswith("So a log with deadline records gives every row, pair and exception it gives without "
                           "them. From v1.892 `report` with `deadline_cut=True` counts them, by `task`, `flavor`, "
                           "`policy` or `tag:<key>` (8.3 v1.892; pointer added at v1.892, row DEADLINE2).")
    assert limits.isascii() and bullet.isascii()


def test_the_changelog_holds_v1_892_before_v1_893_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_ends_the_status_line until v1.897 (row DOC81), whose line follows v1.896's and
    # whose clause leads, pushing this one off
    # named ..._and_its_clause_comes_fourth until v1.896 (row DEADLINE5), whose line follows v1.895's and whose
    # clause leads, pushing v1.891's off
    # named ..._and_its_clause_comes_third until v1.895 (row DOC80), whose line follows v1.894's and whose
    # clause leads
    # named ..._and_its_clause_comes_second until v1.894 (row DEADLINE4), whose line follows v1.893's and whose
    # clause leads
    # named test_the_changelog_ends_with_v1_892_and_the_status_line_leads_with_it until v1.893 (row DEADLINE3),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-193]  # from v1.897 (row DOC81)
    assert changelog[-192].startswith("- v1.893 (2026-12-10): ")  # from v1.893 (row DEADLINE3)
    assert changelog[-191].startswith("- v1.894 (2026-12-10): ")  # from v1.894 (row DEADLINE4)
    assert changelog[-190].startswith("- v1.895 (2026-12-10): ")  # from v1.895 (row DOC80)
    assert changelog[-189].startswith("- v1.896 (2026-12-10): ")  # from v1.896 (row DEADLINE5)
    assert changelog[-188].startswith("- v1.897 (2026-12-10): ")  # from v1.897 (row DOC81)
    assert last.startswith("- v1.892 (2026-12-10): spec, code and tests (7, 8.1, 8.3, row DEADLINE2). "
                           "`report(..., deadline_cut=True)` gives each row `deadline_cut_calls`, the distinct calls "
                           "among its deadline records (8.1 v1.878)")
    assert last.count("after `rate_limited_calls` and before the three `registry` keys") == 1
    assert last.endswith("Without the flag every row and the CLI's `report` output keep their bytes, and so do every "
                         "decision, record, README transcript and evidence file.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.892 ") for line in changelog) == 1
    assert changelog[-194].startswith("- v1.891 (2026-12-10): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    # from v1.897 (row DOC81), whose clause leads the line and pushed this one off, so v1.893's ends it
    assert status.startswith("Status: v1.1084, 2026-12-22 (v1.1084, ")
    assert "; v1.892, " not in status and "(row DEADLINE2)" not in status
    assert status.count("; v1.") == 4 and status.isascii()
    assert status.endswith("end with `OpenAICompatibleProvider`'s `TypeError` (row MSG1b); earlier versions are in CHANGELOG.md)")  # from v1.912 (row ENSEMBLE1b)
