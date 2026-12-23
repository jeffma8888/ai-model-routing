"""DESIGN 4.3 v1.1095 (row STKEY1, SCOUT iter 1070 probe): `Stats.add` refuses a `task` or `model_id` that is no
non-empty `str`, with a `ValueError` naming the argument and the value, before any other check and before any count
is added, and `Stats.load` refuses a stats row whose `task` or `model` is no non-empty string, naming its file and
the row, where to v1.1094 a save and a load moved the counts of a key `5` to `"5"` and of a model None to `"None"`,
and an empty key was stored and kept. A padded key and a `str` subclass are taken. Committed ahead of the code
(v1.1095 red commit).
"""

import inspect
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats
from model_routing.stats import calibrate_from_results, item_outcomes

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
TASK_WORDS = "task must be a non-empty string, got "
MODEL_WORDS = "model_id must be a non-empty string, got "
ROW_WORDS = ": task and model must be non-empty strings: "
CHEAP = "fiction/cheap"
NO_DASH = ("\u2013", "\u2014")
BAD = [5, None, True, 5.0, ("a",), ["a"], b"judge", ""]
IDS = ["int", "None", "bool", "float", "tuple", "list", "bytes", "empty"]
BAD_JSON = [5, True, None, 5.0, ["a"], {"a": 1}, ""]
JSON_IDS = ["number", "true", "null", "float", "array", "object", "empty"]


class Boom:
    def __repr__(self):
        raise RuntimeError("no repr")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


# --- .add -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("task", BAD, ids=IDS)
def test_add_refuses_a_task_that_is_no_non_empty_str_and_adds_nothing(task):
    stats = Stats()
    stats.add("judge", CHEAP, 1, 2)
    with pytest.raises(ValueError) as info:
        stats.add(task, CHEAP, 9, 10)
    assert str(info.value) == TASK_WORDS + repr(task)
    assert stats.items() == [(("judge", CHEAP), (1, 2))]


@pytest.mark.parametrize("model_id", BAD, ids=IDS)
def test_add_refuses_a_model_id_that_is_no_non_empty_str_and_adds_nothing(model_id):
    stats = Stats()
    stats.add("judge", CHEAP, 1, 2)
    with pytest.raises(ValueError) as info:
        stats.add("judge", model_id, 9, 10)
    assert str(info.value) == MODEL_WORDS + repr(model_id)
    assert stats.items() == [(("judge", CHEAP), (1, 2))]


def test_add_checks_task_first_then_model_id_then_the_counts():
    with pytest.raises(ValueError, match="^task must be a non-empty string, got 5$"):
        Stats().add(5, None, -1, 2)
    with pytest.raises(ValueError, match="^model_id must be a non-empty string, got None$"):
        Stats().add("judge", None, -1, 2)
    with pytest.raises(ValueError, match="^invalid counts: successes=-1, trials=2$"):
        Stats().add("judge", CHEAP, -1, 2)
    with pytest.raises(ValueError, match="^task must be a non-empty string, got ''$"):
        Stats().add("", CHEAP, 1, 2, escalated=3)  # a later check's error is never reached


def test_a_value_whose_repr_raises_is_named_by_its_type():
    with pytest.raises(ValueError) as info:
        Stats().add(Boom(), CHEAP, 1, 2)
    assert str(info.value) == TASK_WORDS + "a value of type Boom whose repr raised"
    with pytest.raises(ValueError) as info:
        Stats().add("judge", Boom(), 1, 2)
    assert str(info.value) == MODEL_WORDS + "a value of type Boom whose repr raised"


def test_a_padded_key_and_a_str_subclass_are_taken_and_kept_by_a_save_and_a_load(tmp_path):
    class Name(str):
        pass

    stats = Stats()
    stats.add(" judge ", CHEAP, 9, 10)
    stats.add(Name("judge"), Name(CHEAP), 3, 4)
    path = tmp_path / "s.json"
    stats.save(path)
    rows = json.loads(path.read_text(encoding="utf-8"))["stats"]
    assert [(r["task"], r["model"]) for r in rows] == [(" judge ", CHEAP), ("judge", CHEAP)]
    loaded = Stats.load(path)
    assert loaded.get(" judge ", CHEAP) == (9, 10) and loaded.get("judge", CHEAP) == (3, 4)
    assert loaded.items() == stats.items()


def test_merge_keeps_every_key():
    a, b = Stats(), Stats()
    a.add("judge", CHEAP, 1, 2)
    b.add("judge", CHEAP, 3, 4)
    b.add("x", "fiction/strong", 0, 1)
    assert a.merge(b).items() == [(("judge", CHEAP), (4, 6)), (("x", "fiction/strong"), (0, 1))]


# --- Stats.load -------------------------------------------------------------------------------------------------

def _write(tmp_path, row):
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"stats": [{"task": "judge", "model": CHEAP, "successes": 1, "trials": 2}, row]}),
                    encoding="utf-8")
    return path


@pytest.mark.parametrize("task", BAD_JSON, ids=JSON_IDS)
def test_load_refuses_a_row_whose_task_is_no_non_empty_string_naming_the_file_and_the_row(tmp_path, task):
    row = {"task": task, "model": CHEAP, "successes": 1, "trials": 2}
    path = _write(tmp_path, row)
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert str(info.value) == f"{path}{ROW_WORDS}{row!r}"


@pytest.mark.parametrize("model", BAD_JSON, ids=JSON_IDS)
def test_load_refuses_a_row_whose_model_is_no_non_empty_string_naming_the_file_and_the_row(tmp_path, model):
    row = {"task": "judge", "model": model, "successes": 1, "trials": 2}
    path = _write(tmp_path, row)
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert str(info.value) == f"{path}{ROW_WORDS}{row!r}"


def test_load_checks_the_key_before_the_counts_and_after_the_required_keys(tmp_path):
    row = {"task": 5, "model": CHEAP, "successes": "x", "trials": 2}
    path = _write(tmp_path, row)
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert str(info.value) == f"{path}{ROW_WORDS}{row!r}"
    row = {"task": 5, "model": CHEAP, "successes": 1}
    path = _write(tmp_path, row)
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert str(info.value) == f"{path}: stats row missing 'trials': {row!r}"


def test_load_hands_the_key_to_add_as_read():
    source = inspect.getsource(Stats.load)
    assert "stats.add(task, model_id, successes, trials, **tokens)" in source
    assert "str(task)" not in source and "str(model_id)" not in source


# --- calibrate_from_results -------------------------------------------------------------------------------------

@pytest.mark.parametrize("task", [5, True, None, ""], ids=["int", "bool", "None", "empty"])
def test_a_results_row_whose_task_is_no_non_empty_str_is_refused_with_adds_words(task):
    rows = [{"task": "t", "model": "m/x", "correct": True}, {"task": task, "model": "m/x", "correct": True}]
    with pytest.raises(ValueError) as info:
        calibrate_from_results(rows)
    assert str(info.value) == TASK_WORDS + repr(task)


@pytest.mark.parametrize("model", [5, True, None, ""], ids=["int", "bool", "None", "empty"])
def test_a_results_row_whose_model_is_no_non_empty_str_is_refused_with_adds_words(model):
    rows = [{"task": "t", "model": "m/x", "correct": True}, {"task": "t", "model": model, "correct": True}]
    with pytest.raises(ValueError) as info:
        calibrate_from_results(rows)
    assert str(info.value) == MODEL_WORDS + repr(model)


@pytest.mark.parametrize("key, value", [("task", ""), ("task", 3), ("task", None), ("model", ""), ("model", 3),
                                        ("model", False)])
def test_item_outcomes_keeps_its_v1_602_words_for_a_task_or_model_ahead_of_adds(key, value):
    good = {"task": "judge", "model": CHEAP, "item": "q1", "correct": True}
    bad = dict(good, **{key: value})
    with pytest.raises(ValueError) as info:
        item_outcomes([good, bad], dataset_sha256="0" * 64)
    assert str(info.value) == f"an outcome row needs a non-empty string {key!r}: {bad!r}"
    with pytest.raises(ValueError) as info:  # a row with no task is calibrate_from_results' to name, as at v1.1094
        item_outcomes([{"model": CHEAP, "item": "q1", "correct": True}], dataset_sha256="0" * 64)
    assert str(info.value).startswith("result row missing 'task': ")


def test_a_padded_results_row_is_still_counted_under_its_key():
    stats = calibrate_from_results([{"task": " t ", "model": "m/x", "correct": True}])
    assert stats.items() == [((" t ", "m/x"), (1, 1))]


# --- the code, the docs -----------------------------------------------------------------------------------------

def test_the_docstring_names_the_check():
    assert ("``task`` and ``model_id`` must each be a non-empty str, checked first (DESIGN 4.3 v1.1095)."
            in " ".join(Stats.add.__doc__.split()))


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def _block():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1095 stats keys (row STKEY1, ")]
    return lines, at


def test_the_block_ends_4_3_after_v1_1014s_tests_item():
    lines, at = _block()
    assert lines[at - 1].startswith("  - v1.1014 tests: tests/test_calibrate_item_values_v1_1011.py's ")
    assert [x.split(":")[0] for x in lines[at + 1:at + 6]] == [
        "  - v1.1095 checks", "  - v1.1095 the rule", "  - v1.1095 other writers", "  - v1.1095 unchanged",
        "  - v1.1095 code and tests"]
    assert lines[at + 6] == "" and lines[at + 7] == "### 4.4 Priors (`priors.py`)"
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    for x in lines[at:at + 6]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    assert lines[at].startswith("- v1.1095 stats keys (row STKEY1, SCOUT iter 1070 probe; v1.1073, v1.602, 4.8 "
                                "v1.710): `.add(task, model_id, ...)` refuses a `task` or a `model_id` that is no "
                                "non-empty `str`, with a `ValueError` naming the argument and the value, ")
    checks = lines[at + 1]
    assert "`.add` raises `" + TASK_WORDS + "<value>` and then `" + MODEL_WORDS + "<value>`" in checks
    assert "`Stats.load` raises `<path>" + ROW_WORDS + "<row>` right after " in checks
    rule = lines[at + 2]
    assert "An empty key is refused, " in rule and "A padded key, `\" judge \"` say, is taken " in rule
    assert "tests/test_stats_keys_v1_1095.py" in lines[at + 5]


def test_the_changelog_ends_with_v1_1095_and_the_status_line_leads_with_it():
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-1].startswith("- v1.1095 (2026-12-23): spec, code and tests (4.3, row STKEY1, SCOUT iter 1070 "
                               "probe). ")
    assert line[-1].endswith(" A padded key is still taken.")
    assert line[-2].startswith("- v1.1094 (2026-12-23): ")
    assert _no_dash(line[-1]) and len(line[-1].encode("utf-8")) <= 600 and " bytes" not in line[-1]
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1095, 2026-12-23 (v1.1095, spec, code and tests: `Stats.add` refuses a "
                             "`task` or `model_id` that is no non-empty `str`, ")
    assert status.count("an empty key is refused (row STKEY1); v1.1094, docs and tests: ") == 1
    assert status.endswith("(row EXCL1)" + END) and "(row EXEC3a)" not in status and "; v1.1090, " not in status
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
