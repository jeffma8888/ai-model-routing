"""DESIGN 4.2 v1.984 (row TASK1, SCOUT iter 930; 4.2, v1.511): a task's numbers are numbers of their kind.

To v1.983 `Task` checked `bar`, `min_samples`, `expected_input_tokens`, `expected_output_tokens` and `max_fallbacks`
by range alone, so a NaN token count made `select --flavor cost_effective` on the demo's files pick
`demo/atlas-max` instead of `demo/atlas-mid` with exit 0, and a fractional `max_fallbacks` ended `select` with
`slice indices must be integers or None or have an __index__ method`, naming no task or field. From v1.984 `bar` is
a finite int or float in [0, 1], `min_samples` an int of at least 1 and the other three ints of at least 0, none a
bool, as a slice's values are (v1.511), each refusal naming the task, the field and the value. Committed ahead of
the code (v1.984 red commit).

From v1.985 (row REG3) v1.985's CHANGELOG line follows v1.984's, its Status clause leading, so the Status test
says v1.984's clause comes second.

From v1.986 (row TASK2) 4.2 gains v1.986's item after v1.984's, and the line of invalid values a clause after
v1.984's restated one, so the two 4.2 tests read v1.984's item and clause before v1.986's.

From v1.988 (row REC14a) v1.988's Status clause pushes v1.983's off, so the test that read v1.984's clause before
v1.983's says it is the line's last.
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
from model_routing.tasks import Task, _check_slice, load_tasks

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
BUNDLED = ROOT / "model_routing" / "data" / "example_tasks.json"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.984, row TASK1)"
NAN, INF = float("nan"), float("inf")
COUNTS = {"min_samples": 1, "expected_input_tokens": 0, "expected_output_tokens": 0, "max_fallbacks": 0}
FIELDS = ("bar",) + tuple(COUNTS)
BAD_BAR = [NAN, INF, -INF, True, False, "0.5", None, -0.1, 1.5, 2]
BAD_COUNT = [NAN, INF, -INF, 2.5, 2.0, True, False, "3", None, -1]
CASES = [("bar", v) for v in BAD_BAR] + [(f, v) for f in COUNTS for v in BAD_COUNT]
IDS = [f"{f}={v!r}" for f, v in CASES]
DEMO_TASK = "demo_faithfulness_judge"


def message(name, field, value):
    if field == "bar":
        return f"task {name!r}: bar must be a finite number in [0, 1] that is not a bool, got {value!r}"
    least = COUNTS[field]
    return f"task {name!r}: {field} must be an int >= {least} that is not a bool, got {value!r}"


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


def demo_tasks_with(demo, tmp_path, field, value):
    raw = json.loads((demo / "tasks.json").read_text(encoding="utf-8"))
    assert [t["name"] for t in raw["tasks"]] == [DEMO_TASK]
    raw["tasks"][0][field] = value
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps(raw), encoding="utf-8")  # NaN and Infinity as the parser reads them
    return path


@pytest.mark.parametrize("field,value", CASES, ids=IDS)
def test_task_refuses_a_value_that_is_no_number_of_its_kind(field, value):
    with pytest.raises(ValueError) as caught:
        Task("t", **({"bar": 0.5} | {field: value}))
    assert str(caught.value) == message("t", field, value)


@pytest.mark.parametrize("field,value", CASES, ids=IDS)
def test_load_tasks_refuses_it_with_the_same_words(tmp_path, field, value):
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": [{"name": "t", "bar": 0.5} | {field: value}]}), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    assert str(caught.value) == f"{path}: " + message("t", field, value)  # from v1.1135 (row TASK3): the file first


@pytest.mark.parametrize("field,value", CASES, ids=IDS)
def test_select_exits_2_with_one_error_line_naming_the_task_and_the_field(demo, tmp_path, field, value):
    path = demo_tasks_with(demo, tmp_path, field, value)
    code, out, err = select(demo, path)
    assert (code, out) == (2, "")
    assert err == f"error: {path}: " + message(DEMO_TASK, field, value) + "\n"  # from v1.1135 (row TASK3): the file first


@pytest.mark.parametrize("flavor,primary", [("cost_effective", "demo/atlas-mid"), ("cost_blind", "demo/atlas-max")])
@pytest.mark.parametrize("field", ["expected_input_tokens", "expected_output_tokens"])
def test_a_nan_token_count_no_longer_changes_the_pick(demo, tmp_path, flavor, primary, field):
    code, out, err = select(demo, demo / "tasks.json", flavor)
    assert (code, err, json.loads(out)["primary"]) == (0, "", primary)  # the plain file's pick
    path = demo_tasks_with(demo, tmp_path, field, NAN)
    code, out, err = select(demo, path, flavor)
    # v1.983: atlas-max, exit 0; from v1.1135 (row TASK3) the file first
    assert (code, out, err) == (2, "", f"error: {path}: " + message(DEMO_TASK, field, NAN) + "\n")


@pytest.mark.parametrize("values", [
    {"bar": 0}, {"bar": 1}, {"bar": 0.0}, {"bar": 1.0}, {"bar": 0.85},
    {"bar": 0.5, "min_samples": 1}, {"bar": 0.5, "min_samples": 10 ** 30},
    {"bar": 0.5, "expected_input_tokens": 0, "expected_output_tokens": 0, "max_fallbacks": 0},
    {"bar": 0.5, "expected_input_tokens": 10 ** 12, "expected_output_tokens": 10 ** 12, "max_fallbacks": 10 ** 6},
])
def test_the_values_the_rule_allows_are_still_built_as_given(values):
    task = Task("t", **values)
    for key, value in values.items():
        assert getattr(task, key) == value and type(getattr(task, key)) is type(value)


def test_the_fields_are_checked_in_their_order():
    with pytest.raises(ValueError, match="^task 't': bar must be "):
        Task("t", bar=NAN, min_samples=NAN)
    with pytest.raises(ValueError, match="^task 't': min_samples must be "):
        Task("t", bar=0.5, min_samples=True, confidence=2)
    with pytest.raises(ValueError, match=r"^task 't': confidence must be a finite number in \(0, 1\) that is not a "
                                         r"bool, got 2$"):  # from v1.1136 (row TASK4), whose words name the value
        Task("t", bar=0.5, confidence=2, expected_input_tokens=NAN)
    with pytest.raises(ValueError, match="^task 't': expected_input_tokens must be "):
        Task("t", bar=0.5, expected_input_tokens=NAN, expected_output_tokens=NAN)
    with pytest.raises(ValueError, match="^task 't': expected_output_tokens must be "):
        Task("t", bar=0.5, expected_output_tokens=-1, max_fallbacks=NAN)


def test_a_slice_still_refuses_its_values_in_its_own_words():
    with pytest.raises(ValueError) as caught:
        Task("t", bar=0.5, slices={"deep": {"expected_input_tokens": NAN}})
    assert str(caught.value) == "task 't': slice 'deep' has invalid expected_input_tokens nan"
    source = inspect.getsource(_check_slice)
    # from v1.1114 (row SLICE1) its name check is one call, `_check_slice_name`; put back to v1.1113's three lines,
    # the source is the one v1.984 pinned, so its values part is unchanged
    new = "    _check_slice_name(task_name, name)  # DESIGN 4.2 v1.1114\n"
    old = ("    if not is_slice_name(name):\n"
           "        raise ValueError(f\"task {task_name!r}: slice name must be a non-empty string \"\n"
           "                         f\"without '@', got {name!r}\")\n")
    assert source.count(new) == 1
    source = source.replace(new, old)
    # from v1.1150 (row TASK5) its two value refusals show the value by `_shown` (DESIGN 4.2 v1.1150); put back to
    # v1.1149's `!r`, the source is again the one v1.984 pinned
    for shown, plain in (("has unknown key {_shown(key)}", "has unknown key {key!r}"),
                         ("has invalid {key} {_shown(value)}", "has invalid {key} {value!r}")):
        assert source.count(shown) == 1
        source = source.replace(shown, plain)
    # from v1.1156 (row TASKTOK1) a slice's token counts are at most 2**53 (DESIGN 4.2 v1.1156); put back to
    # v1.1155's line, the source is again the one v1.984 pinned
    ceiling = ("        else:  # DESIGN 4.2 v1.1156: a token count is at most 2**53\n"
               "            ok = isinstance(value, int) and 0 <= value <= _MAX_TOKENS\n")
    assert source.count(ceiling) == 1
    source = source.replace(ceiling, "        else:\n            ok = isinstance(value, int) and value >= 0\n")
    source = source.encode("utf-8")
    # from v1.1183 (row SHOWN13) the slice refusals show their values by _shown, so the source v1.984 pinned moved on
    assert hashlib.sha256(source).hexdigest() == "84c0df63975e4c69e2b8f6ea00a1f1b0ec8afe7d2a2d6ec9f853e65f64f8243d"


def test_every_packaged_task_loads_with_its_values(demo):
    for path in (BUNDLED, demo / "tasks.json"):
        rows = json.loads(path.read_text(encoding="utf-8"))["tasks"]
        tasks = load_tasks(path)
        assert list(tasks) == [r["name"] for r in rows] and len(rows) >= 1
        for row in rows:
            task = tasks[row["name"]]
            for key in FIELDS:
                if key in row:
                    assert getattr(task, key) == row[key]
                value = getattr(task, key)
                assert not isinstance(value, bool) and isinstance(value, (int, float) if key == "bar" else int)
    assert len(load_tasks(BUNDLED)) == 8


def test_the_code_checks_by_is_count_and_one_bar_test():
    from model_routing import tasks as module
    count = module._is_count
    assert [count(v, 0) for v in (0, 3, 10 ** 30, -1, True, False, 2.0, NAN, "3", None)] == [
        True, True, True, False, False, False, False, False, False, False]
    assert [count(v, 1) for v in (0, 1)] == [False, True]
    body = inspect.getsource(Task.__post_init__)
    for key, least in COUNTS.items():
        assert f"{key}" in body
    assert body.count("_is_count(") >= 2 and "DESIGN 4.2 v1.984" in body
    assert "token counts must be >= 0" not in body and "min_samples must be >= 1" not in body


def section(start, end):
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index(start):text.index(end)]


OLD_INVALID = ("- Invalid values raise `ValueError` at construction: bar outside [0, 1], `min_samples < 1`, confidence "
               "outside (0, 1), unknown `on_no_model`, negative token counts or `max_fallbacks`")
RESTATED = ("; from v1.984 each of `bar`, `min_samples`, the two token counts and `max_fallbacks` must also be a number "
            "of its kind, by v1.984 below " + MARK)


def test_the_restated_clause_follows_the_v1_983_bytes_of_its_line():
    # named test_the_restated_clause_ends_its_line_and_the_rest_keeps_its_v1_983_bytes until v1.986 (row TASK2),
    # whose restated clause follows it
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    found = [x for x in lines if x.startswith("- Invalid values raise `ValueError` at construction: ")]
    assert len(found) == 1 and found[0].startswith(OLD_INVALID + RESTATED + "; from v1.986 ")  # from v1.986
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 1 and section("### 4.2 ", "### 4.3 ").count(MARK) == 1


def test_design_4_2_holds_v1_984_before_v1_986():
    # named test_design_4_2_ends_with_v1_984 until v1.986 (row TASK2), whose item follows it
    lines = section("### 4.2 ", "### 4.3 ").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.984 a task's numbers are numbers of their kind (row TASK1, SCOUT iter 930; 4.2, v1.511): ")]
    assert len(head) == 1
    head = head[0]
    subs = []
    for x in lines[head + 1:]:  # from v1.986 (row TASK2) its own item's sub-bullets, up to v1.986's head
        if not x.startswith("  - "):
            break
        subs.append(x[4:].split(":", 1)[0])
    assert subs == ["Rule", "Messages", "Changed words", "Commands", "No major version", "Unchanged",
                    "Restated in place", "Code", "Tests (tests/test_task_numbers_v1_984.py)"]
    assert lines[head + 1 + len(subs)].startswith("- v1.986 a task's timeout is a number above 0 (row TASK2")  # from v1.986
    assert lines[head - 1].startswith("- v1.767 batchable work (row BATCH1b, the second part of BATCH1): ")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    for word in ("`select demo_faithfulness_judge --flavor cost_effective` picks `demo/atlas-mid`",
                 "made it pick `demo/atlas-max`, exit 0 and no warning",
                 "`error: slice indices must be integers or None or have an __index__ method`, exit 2",
                 "`'<' not supported between instances of 'str' and 'int'`",
                 "so an `int` 0 or 1 stays a bar", "These are the rules v1.511 states for a slice's values.",
                 "`task '<name>': bar must be a finite number in [0, 1] that is not a bool, got <value>`",
                 "`task '<name>': min_samples must be an int >= 1 that is not a bool, got <value>`",
                 "`task '<name>': <field> must be an int >= 0 that is not a bool, got <value>`",
                 "`task '<name>': expected_input_tokens must be an int >= 0 that is not a bool, got nan`",
                 "`bar must be in [0, 1], got <value>`, `min_samples must be >= 1`, `token counts must be >= 0` or "
                 "`max_fallbacks must be >= 0`", "a JSON `1000.0` is a `float` and is refused",
                 "not the file, row TASK3 (from v1.1135 it names the file first",  # "row TASK3" until v1.1135 (row TASK3)
                 "12.3 v1.261", "keeps its 93 names", "`timeout_s`, row TASK2", "marked restated at v1.984, row TASK1",
                 "`_is_count(value, least)`", "`_check_slice` is not changed"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body and MARK not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


def test_the_v1_983_words_are_quoted_by_no_readme_evidence_or_earlier_test():
    old = ("bar must be in [0, 1], got", "min_samples must be >= 1", "token counts must be >= 0",
           "max_fallbacks must be >= 0")
    files = [ROOT / "README.md"] + sorted((ROOT / "evidence").rglob("*.md")) + sorted((ROOT / "evidence").rglob("*.json"))
    files += [p for p in sorted((ROOT / "tests").glob("test_*.py")) if p.name != Path(__file__).name]
    hits = [(p.name, w) for p in files for w in old if w in p.read_text(encoding="utf-8")]
    # tests/test_evaluate.py's comment names evaluate's own words before v1.262, which no Task raises
    assert hits == [("test_evaluate.py", "min_samples must be >= 1")]


def test_the_spec_examples_are_what_the_code_gives(demo, tmp_path):
    want = "task 'demo_faithfulness_judge': expected_input_tokens must be an int >= 0 that is not a bool, got nan"
    with pytest.raises(ValueError) as caught:
        Task(DEMO_TASK, bar=0.85, expected_input_tokens=NAN)
    assert str(caught.value) == want
    tasks = demo_tasks_with(demo, tmp_path, "expected_input_tokens", NAN)
    assert select(demo, tasks)[2] == f"error: {tasks}: {want}\n"  # from v1.1135 (row TASK3): the file first
    path = tmp_path / "float.json"
    path.write_text('{"tasks": [{"name": "t", "bar": 0.5, "expected_input_tokens": 1000.0}]}', encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    assert str(caught.value) == (f"{path}: task 't': expected_input_tokens must be an int >= 0 that is not a bool, "
                                 "got 1000.0")  # from v1.1135 (row TASK3): the file first


LINE = (
    "- v1.984 (2026-12-15): spec, code and tests (4.2, row TASK1, SCOUT iter 930). `Task` refuses a `bar` that is no "
    "finite number in [0, 1], a `min_samples` that is no int of at least 1, and token counts and a `max_fallbacks` "
    "that are no int of at least 0, a bool refused in each, as a slice's values are, so a NaN token count no longer "
    "changes a pick with exit 0. A task whose values the rule allows routes as at v1.983, so no README transcript or "
    "evidence file changes.")
CLAUSE = (
    "v1.984, spec, code and tests: a task's `bar`, `min_samples`, token counts and `max_fallbacks` are refused unless "
    "each is a number of its kind, as a slice's values are, so a NaN token count no longer changes a `cost_effective` "
    "pick with exit 0 and a fractional `max_fallbacks` no longer ends `select` with a message naming no field (row "
    "TASK1)")


def test_the_changelog_holds_v1_984_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_984_and_the_status_line_leads_with_it until v1.985 (row REG3),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_984_and_its_clause_comes_second_in_the_status_line until v1.988 (row REC14a),
    # whose clause pushed v1.983's off, so v1.984's was the line's last, and
    # test_the_changelog_holds_v1_984_and_its_clause_ends_the_status_line until v1.989 (row DOC108), whose clause
    # pushed v1.984's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-219] == LINE
    assert changelog[-220].startswith("- v1.983 (2026-12-15): ")
    assert sum(x.startswith("- v1.984 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert "; v1.984, " not in status and "(row TASK1)" not in status and CLAUSE not in status  # from v1.989
    assert "; v1.979, " not in status and "(row JSON1)" not in status  # v1.984's clause pushed v1.979's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
