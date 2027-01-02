"""DESIGN 4.2 v1.986 (row TASK2, SCOUT iter 930; 4.2, v1.628, v1.984): a task's timeout is a number above 0.

To v1.985 `Task` checked no `timeout_s`, so NaN, the infinities, 0, a negative number, a bool, a string and None were
each built into a task, and the executor hands `task.timeout_s` as it is to `provider.complete`, so a bad value was
first met by the caller's provider on the task's first call. On the demo's files `select demo_faithfulness_judge
--flavor cost_effective` with such a timeout still picked `demo/atlas-mid`, exit 0. From v1.986 `timeout_s` is a
finite int or float above 0 that is not a bool, the rule v1.628 states for `max_p95_ms` (less its None), checked by
the same `_is_bar_ms`, each refusal naming the task, the field and the value. Committed ahead of the code (v1.986 red
commit).

From v1.987 (row REC14) v1.987's CHANGELOG line follows v1.986's, its Status clause leading, so the Status test
says v1.986's clause comes second.
"""

import contextlib
import hashlib
import inspect
import io
import json
from pathlib import Path

import pytest

from model_routing.cli import main
from model_routing.demo import run_demo
from model_routing.tasks import Task, _is_bar_ms, load_tasks

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
BUNDLED = ROOT / "model_routing" / "data" / "example_tasks.json"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.986, row TASK2)"
NAN, INF = float("nan"), float("inf")
HUGE = 10 ** 400  # an int too large for a float
BAD = [NAN, INF, -INF, 0, 0.0, -0.0, -1, -1.0, True, False, "30", None, HUGE, [30]]
IDS = [repr(v)[:20] for v in BAD]
DEMO_TASK = "demo_faithfulness_judge"


def message(name, value):
    return f"task {name!r}: timeout_s must be a finite number above 0 that is not a bool, got {value!r}"


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    return out


def select(demo, tasks_path, flavor="cost_effective"):
    return run(["select", DEMO_TASK, "--flavor", flavor, "--registry", str(demo / "models.json"),
                "--tasks", str(tasks_path), "--stats", str(demo / "stats.json"), "--json"])


def demo_tasks_with(demo, tmp_path, value):
    raw = json.loads((demo / "tasks.json").read_text(encoding="utf-8"))
    assert [t["name"] for t in raw["tasks"]] == [DEMO_TASK] and raw["tasks"][0]["timeout_s"] == 30.0
    raw["tasks"][0]["timeout_s"] = value
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps(raw), encoding="utf-8")  # NaN and Infinity as the parser reads them
    return path


@pytest.mark.parametrize("value", BAD, ids=IDS)
def test_task_refuses_a_timeout_that_is_no_finite_number_above_0(value):
    with pytest.raises(ValueError) as caught:
        Task("t", bar=0.5, timeout_s=value)
    assert str(caught.value) == message("t", value)


@pytest.mark.parametrize("value", BAD, ids=IDS)
def test_load_tasks_refuses_it_with_the_same_words(tmp_path, value):
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": [{"name": "t", "bar": 0.5, "timeout_s": value}]}), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    want = tuple(value) if isinstance(value, list) else value  # load_tasks makes a JSON list a tuple
    assert str(caught.value) == f"{path}: " + message("t", want)  # from v1.1135 (row TASK3): the file first


@pytest.mark.parametrize("value", [NAN, INF, -INF, 0, -1.0, True, False, "30", None], ids=repr)
def test_select_exits_2_with_one_error_line_naming_the_task_and_the_field(demo, tmp_path, value):
    path = demo_tasks_with(demo, tmp_path, value)
    code, out, err = select(demo, path)
    assert (code, out) == (2, "")
    assert err == f"error: {path}: " + message(DEMO_TASK, value) + "\n"  # from v1.1135 (row TASK3): the file first


@pytest.mark.parametrize("flavor,primary", [("cost_effective", "demo/atlas-mid"), ("cost_blind", "demo/atlas-max")])
@pytest.mark.parametrize("value", [NAN, -1.0, 0, True, "30"], ids=repr)
def test_the_probe_values_no_longer_pick(demo, tmp_path, flavor, primary, value):
    code, out, err = select(demo, demo / "tasks.json", flavor)
    assert (code, err, json.loads(out)["primary"]) == (0, "", primary)  # the plain file's pick
    path = demo_tasks_with(demo, tmp_path, value)
    code, out, err = select(demo, path, flavor)
    # v1.985: the same pick, exit 0; from v1.1135 (row TASK3) the file first
    assert (code, out, err) == (2, "", f"error: {path}: " + message(DEMO_TASK, value) + "\n")


@pytest.mark.parametrize("value", [60.0, 30, 1, 0.001, 5e-324, 1e308, 10 ** 300, 440.0])
def test_the_values_the_rule_allows_are_still_built_as_given(value):
    task = Task("t", bar=0.5, timeout_s=value)
    assert task.timeout_s == value and type(task.timeout_s) is type(value)


def test_the_default_is_still_60_0():
    assert Task("t", bar=0.5).timeout_s == 60.0 and type(Task("t", bar=0.5).timeout_s) is float


def test_the_check_stands_between_on_no_model_and_fallback_below_bar():
    with pytest.raises(ValueError, match="^task 't': on_no_model must be one of "):
        Task("t", bar=0.5, on_no_model="nope", timeout_s=NAN)
    with pytest.raises(ValueError, match="^task 't': timeout_s must be a finite number above 0 "):
        Task("t", bar=0.5, timeout_s=NAN, fallback_below_bar=1)
    with pytest.raises(ValueError, match="^task 't': max_fallbacks must be an int >= 0 "):
        Task("t", bar=0.5, max_fallbacks=NAN, timeout_s=NAN)  # the v1.984 counts come first
    with pytest.raises(ValueError, match="^task 't': timeout_s must be "):
        Task("t", bar=0.5, timeout_s=0, max_p95_ms=0)


def test_every_packaged_task_loads_with_its_timeout(demo):
    seen = []
    for path in (BUNDLED, demo / "tasks.json"):
        rows = json.loads(path.read_text(encoding="utf-8"))["tasks"]
        tasks = load_tasks(path)
        assert list(tasks) == [r["name"] for r in rows]
        for row in rows:
            assert tasks[row["name"]].timeout_s == row["timeout_s"] and _is_bar_ms(row["timeout_s"])
            seen.append(row["timeout_s"])
    assert seen == [60.0, 90.0, 60.0, 30.0, 60.0, 120.0, 120.0, 440.0, 30.0]


def test_the_code_checks_by_is_bar_ms_after_on_no_model():
    body = inspect.getsource(Task.__post_init__)
    check = "if not _is_bar_ms(self.timeout_s):  # DESIGN 4.2 v1.986"
    assert body.count(check) == 1
    assert body.index("ON_NO_MODEL_CHOICES") < body.index(check) < body.index("fallback_below_bar must be a bool")
    source = inspect.getsource(_is_bar_ms).encode("utf-8")
    assert hashlib.sha256(source).hexdigest() == "c60ac3a6cab08e7675bc23424843b28187921773e83cc8b713dfd10ee928e889"


def section(start, end):
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index(start):text.index(end)]


OLD_INVALID = ("- Invalid values raise `ValueError` at construction: bar outside [0, 1], `min_samples < 1`, confidence "
               "outside (0, 1), unknown `on_no_model`, negative token counts or `max_fallbacks`; from v1.984 each of "
               "`bar`, `min_samples`, the two token counts and `max_fallbacks` must also be a number of its kind, by "
               "v1.984 below (restated at v1.984, row TASK1)")
RESTATED = "; from v1.986 `timeout_s` must be a finite number above 0 that is not a bool, by v1.986 below " + MARK


def test_the_restated_clause_follows_the_v1_985_bytes_of_its_line():
    # named test_the_restated_clause_ends_its_line_and_the_rest_keeps_its_v1_985_bytes until v1.1099 (row FAMEX1),
    # whose restated clause follows it
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    found = [x for x in lines if x.startswith("- Invalid values raise `ValueError` at construction: ")]
    assert len(found) == 1 and found[0].startswith(OLD_INVALID + RESTATED + "; from v1.1099 ")  # from v1.1099
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 1 and section("### 4.2 ", "### 4.3 ").count(MARK) == 1


def test_design_4_2_holds_v1_986_before_v1_1099():
    # named test_design_4_2_ends_with_v1_986 until v1.1099 (row FAMEX1), whose item follows it
    lines = section("### 4.2 ", "### 4.3 ").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.986 a task's timeout is a number above 0 (row TASK2, SCOUT iter 930; 4.2, v1.628, "
                            "v1.984): ")]
    assert len(head) == 1
    head = head[0]
    stop = next(i for i in range(head + 1, len(lines)) if not lines[i].startswith("  - "))  # from v1.1099
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:stop]]
    assert subs == ["Rule", "Messages", "Commands", "No major version", "Unchanged", "Restated in place", "Code",
                    "Tests (tests/test_task_timeout_v1_986.py)"]
    assert lines[head + 1 + len(subs)].startswith("- v1.1099 a task's excluded families are checked ")  # from v1.1099
    assert lines[head - 1].startswith("  - Tests (tests/test_task_numbers_v1_984.py): ")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    for word in ("`select demo_faithfulness_judge --flavor cost_effective` picks `demo/atlas-mid`",
                 "NaN, the infinities, 0, -1.0, `true` or `\"30\"` still picked `demo/atlas-mid`, exit 0 and no warning",
                 "hands `task.timeout_s` as it is to `provider.complete`", "the rule v1.628 states for `max_p95_ms`",
                 "it is checked by the same function, `_is_bar_ms`", "it has no None", "an `int` too large for a `float` is refused",
                 "`task '<name>': timeout_s must be a finite number above 0 that is not a bool, got <value>`",
                 "`task '<name>': timeout_s must be a finite number above 0 that is not a bool, got nan`",
                 "right after `on_no_model` and before `fallback_below_bar`", "a JSON string `\"30\"` or a `null` is "
                 "refused", "not the file, row TASK3 (from v1.1135 it names the file first",  # "row TASK3" until v1.1135
                 "`timeout_s: float = 60.0`", "30.0 to 440.0", "keeps its 93 names",
                 "marked restated at v1.986, row TASK2", "`_is_bar_ms` is not changed"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body and MARK not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


def test_the_spec_examples_are_what_the_code_gives(demo, tmp_path):
    want = "task 'demo_faithfulness_judge': timeout_s must be a finite number above 0 that is not a bool, got nan"
    with pytest.raises(ValueError) as caught:
        Task(DEMO_TASK, bar=0.85, timeout_s=NAN)
    assert str(caught.value) == want
    tasks = demo_tasks_with(demo, tmp_path, NAN)
    assert select(demo, tasks)[2] == f"error: {tasks}: {want}\n"  # from v1.1135 (row TASK3): the file first
    path = tmp_path / "int.json"
    path.write_text('{"tasks": [{"name": "t", "bar": 0.5, "timeout_s": 30}]}', encoding="utf-8")
    task = load_tasks(path)["t"]
    assert task.timeout_s == 30 and type(task.timeout_s) is int


LINE = (
    "- v1.986 (2026-12-15): spec, code and tests (4.2, row TASK2, SCOUT iter 930). `Task` refuses a `timeout_s` that "
    "is no finite number above 0 or is a bool, in the words v1.628 uses for `max_p95_ms`, so a NaN, zero, negative or "
    "string timeout is refused when the task is built, not handed to the provider on its first call. A task whose "
    "timeout the rule allows routes and calls as at v1.985, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.986, spec, code and tests: a task's `timeout_s` is refused unless it is a finite number above 0 that is not a "
    "bool, as `max_p95_ms` is, so a NaN, zero, negative or string timeout is refused when the task is built, not "
    "handed to the caller's provider on the task's first call (row TASK2)")


def test_the_changelog_holds_v1_986_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_986_and_the_status_line_leads_with_it until v1.987 (row REC14),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_986_and_its_clause_comes_second_in_the_status_line until v1.990 (row CAL1),
    # whose clause pushed v1.985's off, so v1.986's was the line's last, and
    # test_the_changelog_holds_v1_986_and_its_clause_ends_the_status_line until v1.991 (row DOC109), whose clause
    # pushed v1.986's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-219] == LINE
    assert changelog[-220].startswith("- v1.985 (2026-12-15): ")
    assert sum(x.startswith("- v1.986 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.986, " not in status and "(row TASK2)" not in status and CLAUSE not in status  # from v1.991
    assert "; v1.981, " not in status and "(row LOG8)" not in status  # v1.986's clause pushed v1.981's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
