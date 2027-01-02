"""DESIGN 4.3 v1.1095 (row STKEY1, SCOUT iter 1070 probe): `Stats.add` refuses a `task` or `model_id` that is no
non-empty `str`, with a `ValueError` naming the argument and the value, before any other check and before any count
is added, and `Stats.load` refuses a stats row whose `task` or `model` is no non-empty string, naming its file and
the row, where to v1.1094 a save and a load moved the counts of a key `5` to `"5"` and of a model None to `"None"`,
and an empty key was stored and kept. A padded key is taken. Committed ahead of the code (v1.1095 red commit);
review iter-1076 then refused a `str` subclass and pinned the other callers its should-fix items name.
"""

import inspect
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats
from model_routing.evaluate import Outcome, evaluate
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


def test_a_padded_model_key_is_refused_and_a_save_and_a_load_keep_the_rest(tmp_path):
    # named test_a_padded_key_is_taken_and_kept_by_a_save_and_a_load until v1.1132 (row STKEY2), which refuses a
    # padded task part (4.3 v1.1132), so the padded key is a model's from then on, and
    # test_a_padded_model_key_is_taken_and_kept_by_a_save_and_a_load until v1.1200 (row STATSKEY1), which refuses
    # a padded model part (4.3 v1.1200)
    stats = Stats()
    with pytest.raises(ValueError) as info:
        stats.add("judge", " fiction/cheap ", 9, 10)
    assert str(info.value) == "model_id must have no white space at either end, got ' fiction/cheap '"
    stats.add("judge", CHEAP, 3, 4)
    path = tmp_path / "s.json"
    stats.save(path)
    rows = json.loads(path.read_text(encoding="utf-8"))["stats"]
    assert [(r["task"], r["model"]) for r in rows] == [("judge", CHEAP)]
    loaded = Stats.load(path)
    assert loaded.get("judge", " fiction/cheap ") == (0, 0) and loaded.get("judge", CHEAP) == (3, 4)
    assert loaded.items() == stats.items()


class Name(str):
    pass


class AlwaysNe(str):  # review iter-1076 must-fix 1: "" would pass a `value != ""` that dispatches here
    def __ne__(self, other):
        return True


class NeverNe(str):
    def __ne__(self, other):
        return False


class Hash42(str):  # review iter-1076 must-fix 2: a second key beside "judge" that a save writes alike
    def __hash__(self):
        return 42


class NoHash(str):  # review iter-1076 should-fix 6
    __hash__ = None


SUBCLASSES = [Name("judge"), AlwaysNe(""), NeverNe("judge"), Hash42("judge"), NoHash("judge")]
SUB_IDS = ["plain", "ne_true_empty", "ne_false", "hash_42", "hash_none"]


@pytest.mark.parametrize("value", SUBCLASSES, ids=SUB_IDS)
@pytest.mark.parametrize("position", ["task", "model_id"])
def test_add_refuses_a_str_subclass_in_either_position_naming_its_type(position, value):
    stats = Stats()
    stats.add("judge", CHEAP, 3, 10)
    args = (value, CHEAP) if position == "task" else ("judge", value)
    with pytest.raises(ValueError) as info:
        stats.add(*args, 8, 10)
    words = TASK_WORDS if position == "task" else MODEL_WORDS
    assert str(info.value) == f"{words}{str.__repr__(value)} of type {type(value).__name__}"
    assert stats.items() == [(("judge", CHEAP), (3, 10))]


def test_no_two_keys_a_save_writes_alike_are_held(tmp_path):
    stats = Stats()
    stats.add("judge", CHEAP, 3, 10)
    for value in (Hash42("judge"), NeverNe("judge")):
        with pytest.raises(ValueError):
            stats.add(value, CHEAP, 8, 10)
        with pytest.raises(ValueError):
            stats.add("judge", value.__class__(CHEAP), 8, 10)
    path = tmp_path / "s.json"
    stats.save(path)
    assert Stats.load(path).items() == stats.items() == [(("judge", CHEAP), (3, 10))]


def test_get_reads_nothing_for_a_refused_hashable_key_and_a_list_still_raises_from_the_lookup():
    stats = Stats()
    stats.add("judge", CHEAP, 3, 10)
    assert stats.get(5, CHEAP) == (0, 0) and stats.get("", CHEAP) == (0, 0) and stats.get("judge", None) == (0, 0)
    with pytest.raises(TypeError, match="unhashable type: 'list'"):
        stats.get(["judge"], CHEAP)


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
def test_a_results_row_whose_task_is_no_non_empty_str_is_refused_naming_the_row(task):
    # named test_a_results_row_whose_task_is_no_non_empty_str_is_refused_with_adds_words until v1.1203 (row CAL2), which names the row (4.3 v1.1203)
    rows = [{"task": "t", "model": "m/x", "correct": True}, {"task": task, "model": "m/x", "correct": True}]
    with pytest.raises(ValueError) as info:
        calibrate_from_results(rows)
    assert str(info.value) == "'task' must be a non-empty string, got " + repr(task) + ": " + repr(rows[1])


@pytest.mark.parametrize("model", [5, True, None, ""], ids=["int", "bool", "None", "empty"])
def test_a_results_row_whose_model_is_no_non_empty_str_is_refused_naming_the_row(model):
    # named test_a_results_row_whose_model_is_no_non_empty_str_is_refused_with_adds_words until v1.1203 (row CAL2), which names the row (4.3 v1.1203)
    rows = [{"task": "t", "model": "m/x", "correct": True}, {"task": "t", "model": model, "correct": True}]
    with pytest.raises(ValueError) as info:
        calibrate_from_results(rows)
    assert str(info.value) == "'model' must be a non-empty string, got " + repr(model) + ": " + repr(rows[1])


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


@pytest.mark.parametrize("key, value", [("task", ["t"]), ("model", {"a": 1})], ids=["task_array", "model_object"])
def test_an_array_or_object_key_is_refused_naming_the_row_with_an_item_or_without_one(key, value):
    # named test_an_array_or_object_key_reaches_adds_words_with_no_item_and_unhashable_type_with_one until v1.1203 (row CAL2), which names the row (4.3 v1.1203)
    row = dict({"task": "t", "model": "m/x", "correct": True}, **{key: value})
    for given in (row, dict(row, item="q1")):  # with an item v1.1202 raised TypeError, unhashable type
        with pytest.raises(ValueError) as info:
            calibrate_from_results([given])
        assert str(info.value) == f"'{key}' must be a non-empty string, got {value!r}: {given!r}"


@pytest.mark.parametrize("key, value", [("task", ["t"]), ("model", {"a": 1}), ("task", Name("judge")),
                                        ("model", Name(CHEAP))], ids=["task_array", "model_object", "task_subclass",
                                                                      "model_subclass"])
def test_item_outcomes_gives_its_v1_602_words_for_an_array_object_or_subclass_key_with_an_item(key, value):
    bad = dict({"task": "judge", "model": CHEAP, "item": "q1", "correct": True}, **{key: value})
    with pytest.raises(ValueError) as info:
        item_outcomes([bad], dataset_sha256="0" * 64)
    assert str(info.value) == f"an outcome row needs a non-empty string {key!r}: {bad!r}"


@pytest.mark.parametrize("rows", [[5], [{"task": "t", "item": "q1", "correct": True}],
                                  [{"model": CHEAP, "item": "q1", "correct": True}]],
                         ids=["no_object", "no_model", "no_task"])
def test_item_outcomes_leaves_a_missing_key_or_a_row_that_is_no_object_to_calibrate_from_results(rows):
    with pytest.raises(ValueError) as want:
        calibrate_from_results(rows)
    with pytest.raises(ValueError) as got:
        item_outcomes(rows, dataset_sha256="0" * 64)
    assert str(got.value) == str(want.value)


@pytest.mark.parametrize("task, model, words", [(5, CHEAP, TASK_WORDS + "5"), ("", CHEAP, TASK_WORDS + "''"),
                                                 ("judge", "", MODEL_WORDS + "''")],
                         ids=["task_5", "task_empty", "model_empty"])
def test_evaluate_refuses_a_hand_built_outcome_naming_it(task, model, words):
    # named test_evaluate_refuses_a_hand_built_outcome_with_adds_words until v1.1143 (row OUTC1)
    outcomes = [Outcome(task, str(i), model, True, 0.1) for i in range(30)]
    with pytest.raises(ValueError) as info:
        evaluate(outcomes, bars=[0.5], seeds=[0])
    # restated at v1.1143 (row OUTC1): 12.1 v1.1143 names the outcome, then the field in `.add`'s form, `model`
    # where `.add` says `model_id`
    assert str(info.value) == (f"outcome for task {task!r}, item '0', model {model!r}: "
                               + words.replace("model_id must", "model must"))
    assert isinstance(evaluate([Outcome("judge", str(i), CHEAP, True, 0.1) for i in range(30)], bars=[0.5],
                               seeds=[0]), dict)


def test_a_results_row_with_a_padded_model_is_refused_naming_the_row():
    # named test_a_padded_results_row_is_still_counted_under_its_key until v1.1132 (row STKEY2), which refuses a
    # padded task (4.3 v1.1132), so the padded value is the row's model from then on, and
    # test_a_results_row_with_a_padded_model_is_still_counted_under_its_key until v1.1200 (row STATSKEY1), which
    # refuses it through .add (4.3 v1.1200), and test_a_results_row_with_a_padded_model_is_refused_in_adds_words
    # until v1.1203 (row CAL2), which names the row (4.3 v1.1203)
    row = {"task": "t", "model": " m/x ", "correct": True}
    with pytest.raises(ValueError) as info:
        calibrate_from_results([row])
    assert str(info.value) == "'model' must have no white space at either end, got ' m/x ': " + repr(row)


# --- the code, the docs -----------------------------------------------------------------------------------------

def test_the_docstring_names_the_check():
    assert ("``task`` and ``model_id`` must each be a non-empty str, checked first (DESIGN 4.3 v1.1095), and a "
            "str subclass is refused." in " ".join(Stats.add.__doc__.split()))


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def _block():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1095 stats keys (row STKEY1, ")]
    return lines, at


def test_the_block_follows_v1_1014s_tests_item_and_v1_1132s_block_follows_it():
    # named test_the_block_ends_4_3_after_v1_1014s_tests_item until v1.1132 (row STKEY2), whose block follows it
    lines, at = _block()
    assert lines[at - 1].startswith("  - v1.1014 tests: tests/test_calibrate_item_values_v1_1011.py's ")
    assert [x.split(":")[0] for x in lines[at + 1:at + 6]] == [
        "  - v1.1095 checks", "  - v1.1095 the rule", "  - v1.1095 other writers", "  - v1.1095 unchanged",
        "  - v1.1095 code and tests"]
    assert lines[at + 6].startswith("- v1.1132 stats task keys in a task name's form ")  # from v1.1132 (row STKEY2)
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
    assert "Not a breaking change by the Engineering rule, as 7 v1.906 reads it: " in rule
    assert "A `str` subclass is refused too, its type named after the value (`" + TASK_WORDS + "'judge' of type " \
        "Name`)" in checks
    assert "tests/test_stats_keys_v1_1095.py" in lines[at + 5]


def test_the_changelog_holds_v1_1095_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1095_and_the_status_line_leads_with_it until v1.1096 (row EXEC3b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1095_and_its_clause_comes_second_in_the_status_line until v1.1099 (row FAMEX1),
    # whose clause made v1.1095's the line's last, and
    # test_the_changelog_holds_v1_1095_and_its_clause_ends_the_status_line until v1.1100 (row FAM1),
    # whose clause pushed v1.1095's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-110].startswith("- v1.1095 (2026-12-23): spec, code and tests (4.3, row STKEY1, SCOUT iter 1070 "
                               "probe). ")
    assert line[-110].endswith("; a `str` subclass is refused too. A padded key is still taken.")
    assert line[-111].startswith("- v1.1094 (2026-12-23): ")
    assert line[-109].startswith("- v1.1096 (2026-12-23): ")  # from v1.1096 (row EXEC3b)
    assert line[-108].startswith("- v1.1097 (2026-12-23): ")  # from v1.1097 (row MSG1d)
    assert line[-107].startswith("- v1.1098 (2026-12-23): ")  # from v1.1098 (row CAL3c)
    assert line[-106].startswith("- v1.1099 (2026-12-23): ")  # from v1.1099 (row FAMEX1)
    assert line[-105].startswith("- v1.1100 (2026-12-23): ")  # from v1.1100 (row FAM1)
    assert line[-104].startswith("- v1.1101 (2026-12-23): ")  # from v1.1101 (row CAL3d)
    assert line[-103].startswith("- v1.1102 (2026-12-23): ")  # from v1.1102 (row STKEY1a)
    assert line[-102].startswith("- v1.1103 (2026-12-24): ")  # from v1.1103 (row HEALTH3)
    assert line[-101].startswith("- v1.1104 (2026-12-24): ")  # from v1.1104 (row HEALTH3c)
    assert line[-100].startswith("- v1.1105 (2026-12-24): ")  # from v1.1105 (row HEALTH3d)
    assert line[-99].startswith("- v1.1106 (2026-12-24): ")  # from v1.1106 (row TASKN1)
    assert line[-98].startswith("- v1.1107 (2026-12-24): ")  # from v1.1107 (row CI38a)
    assert line[-97].startswith("- v1.1108 (2026-12-25): ")  # from v1.1108 (row BUD1)
    assert line[-96].startswith("- v1.1109 (2026-12-25): ")  # from v1.1109 (row BUD2)
    assert line[-95].startswith("- v1.1110 (2026-12-25): ")  # from v1.1110 (row TASKN2)
    assert line[-94].startswith("- v1.1111 (2026-12-25): ")  # from v1.1111 (row TASKN3)
    assert line[-93].startswith("- v1.1112 (2026-12-25): ")  # from v1.1112 (row TASKN2a)
    assert line[-92].startswith("- v1.1113 (2026-12-25): ")  # from v1.1113 (row HEALTH3f)
    assert line[-91].startswith("- v1.1114 (2026-12-25): ")  # from v1.1114 (row SLICE1)
    assert line[-90].startswith("- v1.1115 (2026-12-25): ")  # from v1.1115 (row SLICE2)
    assert line[-89].startswith("- v1.1116 (2026-12-25): ")  # from v1.1116 (row CI38c)
    assert line[-88].startswith("- v1.1117 (2026-12-25): ")  # from v1.1117 (row SLICE3)
    assert line[-87].startswith("- v1.1118 (2026-12-25): ")  # from v1.1118 (row SLICE4)
    assert line[-86].startswith("- v1.1119 (2026-12-25): ")  # from v1.1119 (row SCOPE2)
    assert line[-85].startswith("- v1.1120 (2026-12-25): ")  # from v1.1120 (row HEALTH4)
    assert line[-84].startswith("- v1.1121 (2026-12-25): ")  # from v1.1121 (row FAM1b)
    assert line[-83].startswith("- v1.1122 (2026-12-25): ")  # from v1.1122 (row POL3)
    assert line[-82].startswith("- v1.1123 (2026-12-25): ")  # from v1.1123 (row SHADOW1)
    assert line[-81].startswith("- v1.1124 (2026-12-25): ")  # from v1.1124 (row WF1)
    assert line[-80].startswith("- v1.1125 (2026-12-25): ")  # from v1.1125 (row PRIOR2)
    assert line[-79].startswith("- v1.1126 (2026-12-26): ")  # from v1.1126 (row PRIOR1)
    assert line[-78].startswith("- v1.1127 (2026-12-26): ")  # from v1.1127 (row CASC1)
    assert line[-77].startswith("- v1.1128 (2026-12-26): ")  # from v1.1128 (row SCOPE3)
    assert line[-76].startswith("- v1.1129 (2026-12-26): ")  # from v1.1129 (row CI38d)
    assert line[-75].startswith("- v1.1130 (2026-12-26): ")  # from v1.1130 (row CI38e)
    assert line[-74].startswith("- v1.1131 (2026-12-26): ")  # from v1.1131 (row BUD3)
    assert line[-73].startswith("- v1.1132 (2026-12-26): ")  # from v1.1132 (row STKEY2)
    assert line[-72].startswith("- v1.1133 (2026-12-26): ")  # from v1.1133 (row STKEY3)
    assert line[-71].startswith("- v1.1134 (2026-12-26): ")  # from v1.1134 (row BUD4)
    assert line[-70].startswith("- v1.1135 (2026-12-26): ")  # from v1.1135 (row TASK3)
    assert line[-69].startswith("- v1.1136 (2026-12-26): ")  # from v1.1136 (row TASK4)
    assert line[-68].startswith("- v1.1137 (2026-12-26): ")  # from v1.1137 (row JSON6)
    assert line[-67].startswith("- v1.1138 (2026-12-26): ")  # from v1.1138 (row BUDF1)
    assert line[-66].startswith("- v1.1139 (2026-12-26): ")  # from v1.1139 (row ITEMS1)
    assert line[-65].startswith("- v1.1140 (2026-12-26): ")  # from v1.1140 (row REPBY1)
    assert line[-64].startswith("- v1.1141 (2026-12-26): ")  # from v1.1141 (row CI38f)
    assert line[-63].startswith("- v1.1142 (2026-12-26): ")  # from v1.1142 (row CI38g)
    assert line[-62].startswith("- v1.1143 (2026-12-27): ")  # from v1.1143 (row OUTC1)
    assert line[-61].startswith("- v1.1144 (2026-12-27): ")  # from v1.1144 (row EST1)
    assert line[-60].startswith("- v1.1145 (2026-12-27): ")  # from v1.1145 (row EST1a)
    assert line[-59].startswith("- v1.1146 (2026-12-27): ")  # from v1.1146 (row SPLIT1)
    assert line[-58].startswith("- v1.1147 (2026-12-27): ")  # from v1.1147 (row CI38h)
    assert line[-57].startswith("- v1.1148 (2026-12-27): ")  # from v1.1148 (row CI38i)
    assert line[-56].startswith("- v1.1149 (2026-12-27): ")  # from v1.1149 (row SPLIT1a)
    assert line[-55].startswith("- v1.1150 (2026-12-27): ")  # from v1.1150 (row TASK5)
    assert line[-54].startswith("- v1.1151 (2026-12-28): ")  # from v1.1151 (row TASK5a)
    assert line[-53].startswith("- v1.1152 (2026-12-29): ")  # from v1.1152 (row RW2)
    assert line[-52].startswith("- v1.1153 (2026-12-29): ")  # from v1.1153 (row RW2a)
    assert line[-51].startswith("- v1.1154 (2026-12-29): ")  # from v1.1154 (row RW2b)
    assert line[-50].startswith("- v1.1155 (2026-12-29): ")  # from v1.1155 (row TIER1)
    assert line[-49].startswith("- v1.1156 (2026-12-29): ")  # from v1.1156 (row TASKTOK1)
    assert line[-48].startswith("- v1.1157 (2026-12-29): ")  # from v1.1157 (row DELEV1)
    assert line[-47].startswith("- v1.1158 (2026-12-29): ")  # from v1.1158 (row WIL1)
    assert line[-46].startswith("- v1.1159 (2026-12-29): ")  # from v1.1159 (row OUTC2)
    assert line[-45].startswith("- v1.1160 (2026-12-29): ")  # from v1.1160 (row EVTOK1)
    assert line[-44].startswith("- v1.1161 (2026-12-29): ")  # from v1.1161 (row STCNT1)
    assert line[-43].startswith("- v1.1162 (2026-12-29): ")  # from v1.1162 (row STCNT2)
    assert line[-42].startswith("- v1.1163 (2026-12-29): ")  # from v1.1163 (row STCNT3)
    assert line[-41].startswith("- v1.1164 (2026-12-29): ")  # from v1.1164 (row STTOK1)
    assert line[-40].startswith("- v1.1165 (2026-12-29): ")  # from v1.1165 (row STTOK2)
    assert line[-39].startswith("- v1.1166 (2026-12-29): ")  # from v1.1166 (row CALTOK1)
    assert line[-38].startswith("- v1.1167 (2026-12-29): ")  # from v1.1167 (row DELOVF1)
    assert line[-37].startswith("- v1.1168 (2026-12-29): ")  # from v1.1168 (row BRFST1)
    assert line[-36].startswith("- v1.1169 (2026-12-29): ")  # from v1.1169 (row PRTDIG1)
    assert line[-35].startswith("- v1.1170 (2026-12-30): ")  # from v1.1170 (row WFOVF1)
    assert line[-34].startswith("- v1.1171 (2026-12-30): ")  # from v1.1171 (row PROCOVF1)
    assert line[-33].startswith("- v1.1172 (2026-12-30): ")  # from v1.1172 (row DELOVF2)
    assert line[-32].startswith("- v1.1173 (2026-12-30): ")  # from v1.1173 (row DELOVF3)
    assert line[-31].startswith("- v1.1174 (2026-12-30): ")  # from v1.1174 (row DELOVF4)
    assert line[-30].startswith("- v1.1175 (2026-12-30): ")  # from v1.1175 (row PAIRC1)
    assert line[-29].startswith("- v1.1176 (2026-12-30): ")  # from v1.1176 (row EST2)
    assert line[-28].startswith("- v1.1177 (2026-12-30): ")  # from v1.1177 (row OVF1)
    assert line[-27].startswith("- v1.1178 (2026-12-30): ")  # from v1.1178 (row SHOWN2)
    assert line[-26].startswith("- v1.1179 (2026-12-31): ")  # from v1.1179 (row SHOWN3)
    assert line[-25].startswith("- v1.1180 (2026-12-31): ")  # from v1.1180 (row SHOWN4)
    assert line[-24].startswith("- v1.1181 (2026-12-31): ")  # from v1.1181 (row SHOWN11)
    assert line[-23].startswith("- v1.1182 (2026-12-31): ")  # from v1.1182 (row SHOWN12)
    assert line[-22].startswith("- v1.1183 (2026-12-31): ")  # from v1.1183 (row SHOWN13)
    assert line[-21].startswith("- v1.1184 (2026-12-31): ")  # from v1.1184 (row RW3)
    assert line[-20].startswith("- v1.1185 (2026-12-31): ")  # from v1.1185 (row COMPTOK1)
    assert line[-19].startswith("- v1.1186 (2026-12-31): ")  # from v1.1186 (row PAIRTOK1)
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
    assert _no_dash(line[-110]) and len(line[-110].encode("utf-8")) <= 600 and " bytes" not in line[-110]
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row EXEC3b); v1.1095, " not in status  # from v1.1100 (row FAM1), whose clause pushed v1.1095's off
    assert "an empty key is refused (row STKEY1)" not in status  # from v1.1100 (row FAM1)
    assert status.endswith("(row STATSKEY1)" + END) and "(row EXEC3a)" not in status and "; v1.1090, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1091, " not in status and "(row EXCL1)" not in status  # from v1.1096 (row EXEC3b)
    assert "; v1.1092, " not in status and "(row JSONV1)" not in status  # from v1.1097 (row MSG1d)
    assert "; v1.1093, " not in status and "(row JSONV1a)" not in status  # from v1.1098 (row CAL3c)
    assert "; v1.1094, " not in status and "(row JSONV1b)" not in status  # from v1.1099 (row FAMEX1)
    assert "; v1.1095, " not in status and "(row STKEY1)" not in status  # from v1.1100 (row FAM1)
    assert "; v1.1096, " not in status and "(row EXEC3b)" not in status  # from v1.1101 (row CAL3d)
    assert "; v1.1097, " not in status and "(row MSG1d)" not in status  # from v1.1102 (row STKEY1a)
    assert "; v1.1098, " not in status and "(row CAL3c)" not in status  # from v1.1103 (row HEALTH3)
    assert "; v1.1099, " not in status and "(row FAMEX1)" not in status  # from v1.1104 (row HEALTH3c)
    assert "; v1.1100, " not in status and "(row FAM1)" not in status  # from v1.1105 (row HEALTH3d)
    assert "; v1.1101, " not in status and "(row CAL3d)" not in status  # from v1.1106 (row TASKN1)
    assert "; v1.1102, " not in status and "(row STKEY1a)" not in status  # from v1.1107 (row CI38a)
    assert "; v1.1103, " not in status and "(row HEALTH3)" not in status  # from v1.1108 (row BUD1)
    assert "; v1.1104, " not in status and "(row HEALTH3c)" not in status  # from v1.1109 (row BUD2)
    assert "; v1.1105, " not in status and "(row HEALTH3d)" not in status  # from v1.1110 (row TASKN2)
    assert "; v1.1106, " not in status and "(row TASKN1)" not in status  # from v1.1111 (row TASKN3)
    assert "; v1.1107, " not in status and "(row CI38a)" not in status  # from v1.1112 (row TASKN2a)
    assert "; v1.1108, " not in status and "(row BUD1)" not in status  # from v1.1113 (row HEALTH3f)
    assert "; v1.1109, " not in status and "(row BUD2)" not in status  # from v1.1114 (row SLICE1)
    assert "; v1.1110, " not in status and "(row TASKN2)" not in status  # from v1.1115 (row SLICE2)
    assert "; v1.1111, " not in status and "(row TASKN3)" not in status  # from v1.1116 (row CI38c)
    assert "; v1.1112, " not in status and "(row TASKN2a)" not in status  # from v1.1117 (row SLICE3)
    assert "; v1.1113, " not in status and "(row HEALTH3f)" not in status  # from v1.1118 (row SLICE4)
    assert "; v1.1114, " not in status and "(row SLICE1)" not in status  # from v1.1119 (row SCOPE2)
    assert "; v1.1115, " not in status and "(row SLICE2)" not in status  # from v1.1120 (row HEALTH4)
    assert "; v1.1116, " not in status and "(row CI38c)" not in status  # from v1.1121 (row FAM1b)
    assert "; v1.1117, " not in status and "(row SLICE3)" not in status  # from v1.1122 (row POL3)
    assert "; v1.1118, " not in status and "(row SLICE4)" not in status  # from v1.1123 (row SHADOW1)
    assert "; v1.1119, " not in status and "(row SCOPE2)" not in status  # from v1.1124 (row WF1)
    assert "; v1.1120, " not in status and "(row HEALTH4)" not in status  # from v1.1125 (row PRIOR2)
    assert "; v1.1121, " not in status and "(row FAM1b)" not in status  # from v1.1126 (row PRIOR1)
    assert "; v1.1122, " not in status and "(row POL3)" not in status  # from v1.1127 (row CASC1)
    assert "; v1.1123, " not in status and "(row SHADOW1)" not in status  # from v1.1128 (row SCOPE3)
    assert "; v1.1124, " not in status and "(row WF1)" not in status  # from v1.1129 (row CI38d)
    assert "; v1.1125, " not in status and "(row PRIOR2)" not in status  # from v1.1130 (row CI38e)
    assert "; v1.1126, " not in status and "(row PRIOR1)" not in status  # from v1.1131 (row BUD3)
    assert "; v1.1127, " not in status and "(row CASC1)" not in status  # from v1.1132 (row STKEY2)
    assert "; v1.1128, " not in status and "(row SCOPE3)" not in status  # from v1.1133 (row STKEY3)
    assert "; v1.1129, " not in status and "(row CI38d)" not in status  # from v1.1134 (row BUD4)
    assert "; v1.1130, " not in status and "(row CI38e)" not in status  # from v1.1135 (row TASK3)
    assert "; v1.1131, " not in status and "(row BUD3)" not in status  # from v1.1136 (row TASK4)
    assert "; v1.1132, " not in status and "(row STKEY2)" not in status  # from v1.1137 (row JSON6)
    assert "; v1.1133, " not in status and "(row STKEY3)" not in status  # from v1.1138 (row BUDF1)
    assert "; v1.1134, " not in status and "(row BUD4)" not in status  # from v1.1139 (row ITEMS1)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
    assert "; v1.1140, " not in status and "(row REPBY1)" not in status  # from v1.1145 (row EST1a)
    assert "; v1.1141, " not in status and "(row CI38f)" not in status  # from v1.1146 (row SPLIT1)
    assert "; v1.1142, " not in status and "(row CI38g)" not in status  # from v1.1147 (row CI38h)
    assert "; v1.1143, " not in status and "(row OUTC1)" not in status  # from v1.1148 (row CI38i)
    assert "; v1.1144, " not in status and "(row EST1)" not in status  # from v1.1149 (row SPLIT1a)
    assert "; v1.1145, " not in status and "(row EST1a)" not in status  # from v1.1150 (row TASK5)
    assert "; v1.1146, " not in status and "(row SPLIT1)" not in status  # from v1.1151 (row TASK5a)
    assert "; v1.1147, " not in status and "(row CI38h)" not in status  # from v1.1152 (row RW2)
    assert "; v1.1148, " not in status and "(row CI38i)" not in status  # from v1.1153 (row RW2a)
    assert "; v1.1149, " not in status and "(row SPLIT1a)" not in status  # from v1.1154 (row RW2b)
    assert "; v1.1150, " not in status and "(row TASK5)" not in status  # from v1.1155 (row TIER1)
    assert "; v1.1151, " not in status and "(row TASK5a)" not in status  # from v1.1156 (row TASKTOK1)
    assert "; v1.1152, " not in status and "(row RW2)" not in status  # from v1.1157 (row DELEV1)
    assert "; v1.1153, " not in status and "(row RW2a)" not in status  # from v1.1158 (row WIL1)
    assert "; v1.1154, " not in status and "(row RW2b)" not in status  # from v1.1159 (row OUTC2)
    assert "; v1.1155, " not in status and "(row TIER1)" not in status  # from v1.1160 (row EVTOK1)
    assert "; v1.1156, " not in status and "(row TASKTOK1)" not in status  # from v1.1161 (row STCNT1)
    assert "; v1.1157, " not in status and "(row DELEV1)" not in status  # from v1.1162 (row STCNT2)
    assert "; v1.1158, " not in status and "(row WIL1)" not in status  # from v1.1163 (row STCNT3)
    assert "; v1.1159, " not in status and "(row OUTC2)" not in status  # from v1.1164 (row STTOK1)
    assert "; v1.1160, " not in status and "(row EVTOK1)" not in status  # from v1.1165 (row STTOK2)
    assert "; v1.1161, " not in status and "(row STCNT1)" not in status  # from v1.1166 (row CALTOK1)
    assert "; v1.1162, " not in status and "(row STCNT2)" not in status  # from v1.1167 (row DELOVF1)
    assert "; v1.1163, " not in status and "(row STCNT3)" not in status  # from v1.1168 (row BRFST1)
    assert "; v1.1164, " not in status and "(row STTOK1)" not in status  # from v1.1169 (row PRTDIG1)
    assert "; v1.1165, " not in status and "(row STTOK2)" not in status  # from v1.1170 (row WFOVF1)
    assert "; v1.1166, " not in status and "(row CALTOK1)" not in status  # from v1.1171 (row PROCOVF1)
    assert "; v1.1167, " not in status and "(row DELOVF1)" not in status  # from v1.1172 (row DELOVF2)
    assert "; v1.1168, " not in status and "(row BRFST1)" not in status  # from v1.1173 (row DELOVF3)
    assert "; v1.1169, " not in status and "(row PRTDIG1)" not in status  # from v1.1174 (row DELOVF4)
    assert "; v1.1170, " not in status and "(row WFOVF1)" not in status  # from v1.1175 (row PAIRC1)
    assert "; v1.1171, " not in status and "(row PROCOVF1)" not in status  # from v1.1176 (row EST2)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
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
