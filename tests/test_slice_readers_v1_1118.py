"""DESIGN 4.2 v1.1118 (row SLICE4, review iter-1102 nits 1 and 2; 4.2 v1.1117, 12.3, 12.9, 8.3): the three slice
readers 4.2 v1.1117 left on v1.511's rule or none take 4.2 v1.1115's form, each in its own words: `evaluate` refuses
a hand-built `Outcome` whose `slice` is padded or no plain `str` before any work, naming the outcome; the AutoBench
converter's `_labels` refuses a padded `intended_skill` or `ddc_domain`; and `shadow_pairs` refuses a pair whose
routed final record's `slice` is padded, naming the pair, so `pairs` no longer writes a pair file `pair_results`
refuses. Committed ahead of the code (v1.1118 red commit).
"""

import contextlib
import importlib
import importlib.util
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import evaluate, shadow_pairs
from model_routing.cli import main
from model_routing.evaluate import Outcome

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SCRIPT = ROOT / "evidence" / "autobench-2026" / "convert.py"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
A = " and with no white space at either end"
NONE = "slice must be None or a non-empty string without '@'" + A + ", got "
ROUTED = "its routed record's slice must be null or a non-empty string without '@'" + A + ", got "
LABEL = " is not a non-empty string without '@'" + A
CHEAP, MID = "x/cheap", "x/mid"


class Name(str):
    pass


PADDED = [" hard", "hard ", " hard ", " ", "\t", "hard\n", "\u00a0hard"]
PADDED_IDS = ["leading", "trailing", "both", "space", "tab", "trailing-newline", "leading-nbsp"]
JSON_BAD = PADDED + ["", "a@b", 3, True]
JSON_BAD_IDS = PADDED_IDS + ["empty", "at", "int", "true"]
BAD = JSON_BAD + [Name("hard"), ["deep"]]
BAD_IDS = JSON_BAD_IDS + ["subclass", "list"]
GOOD = ["hard", "Hard", "very hard", "x", "\u00e9t\u00e9", "\u200bhard"]


def shown(value):
    return repr(value) + (" of type Name" if type(value) is Name else "")


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return str(path)


# --- evaluate on hand-built Outcomes --------------------------------------------------------------------------------

def matrix(value, bad_at=None, bad=None):
    """80 items on two models, every item in slice ``value``; item ``bad_at``'s x/mid row has slice ``bad``."""
    rows = []
    for k in range(80):
        for m in (CHEAP, MID):
            name = bad if (k == bad_at and m == MID) else value
            rows.append(Outcome("judge", f"i{k}", m, k % 3 != 0 or m == MID, 0.001 if m == CHEAP else 0.01, name))
    return rows


def _evaluate(outcomes):
    return evaluate(outcomes, [0.6], seeds=range(1), min_samples=5)


@pytest.mark.parametrize("value", BAD, ids=BAD_IDS)
def test_evaluate_refuses_the_slice_naming_the_outcome(value):
    with pytest.raises(ValueError) as exc:
        _evaluate(matrix(value))
    assert str(exc.value) == "outcome for task 'judge', item 'i0', model 'x/cheap': " + NONE + shown(value)


@pytest.mark.parametrize("value", [" hard", "hard ", " "], ids=["leading", "trailing", "space"])
def test_evaluate_names_the_first_bad_outcome_in_the_order_given(value):
    with pytest.raises(ValueError) as exc:
        _evaluate(matrix("hard", bad_at=7, bad=value))
    assert str(exc.value) == "outcome for task 'judge', item 'i7', model 'x/mid': " + NONE + repr(value)
    with pytest.raises(ValueError) as exc:
        _evaluate(list(reversed(matrix("hard", bad_at=7, bad=value))))
    assert str(exc.value) == "outcome for task 'judge', item 'i7', model 'x/mid': " + NONE + repr(value)
    with pytest.raises(ValueError) as exc:   # review iter-1105 should-fix 1: every outcome bad, the given order's first
        _evaluate(list(reversed(matrix(value))))
    assert str(exc.value) == "outcome for task 'judge', item 'i79', model 'x/mid': " + NONE + repr(value)


def test_evaluate_refuses_it_before_the_matrix_checks():
    incomplete = matrix("hard", bad_at=3, bad=" hard")[1:]   # i0 has no x/cheap row
    with pytest.raises(ValueError) as exc:
        _evaluate(incomplete)
    assert str(exc.value) == "outcome for task 'judge', item 'i3', model 'x/mid': " + NONE + "' hard'"
    repeated = matrix("hard", bad_at=3, bad=" hard") + [Outcome("judge", "i0", CHEAP, True, 0.001, "hard")]
    with pytest.raises(ValueError) as exc:
        _evaluate(repeated)
    assert str(exc.value) == "outcome for task 'judge', item 'i3', model 'x/mid': " + NONE + "' hard'"


def test_evaluate_refuses_it_before_the_slice_group_checks():
    mixed = matrix("hard", bad_at=3, bad=" hard")
    mixed[0] = Outcome("judge", "i0", CHEAP, True, 0.001, None)   # i0 has a slice on one model and none on the other
    with pytest.raises(ValueError) as exc:
        _evaluate(mixed)
    assert str(exc.value) == "outcome for task 'judge', item 'i3', model 'x/mid': " + NONE + "' hard'"


def test_evaluate_checks_the_cascade_row_rules_of_an_outcome_first():
    outcomes = matrix("hard")
    outcomes[0] = Outcome("judge", "i0", CHEAP, True, 0.001, " hard", True)
    with pytest.raises(ValueError) as exc:
        _evaluate(outcomes)
    assert str(exc.value) == ("outcome for task 'judge', item 'i0', model 'x/cheap': only a cascade outcome carries "
                              "escalated")


def test_evaluate_checks_each_outcome_in_turn_not_every_cascade_row_first():
    # review iter-1105 should-fix 2: a padded slice on an earlier outcome is named before a later cascade-row fault,
    # and a cascade-row fault on an earlier outcome before a later padded slice
    outcomes = matrix("hard")
    outcomes[0] = Outcome("judge", "i0", CHEAP, True, 0.001, " hard")
    outcomes[5] = Outcome("judge", "i2", MID, True, 0.01, "hard", True)
    with pytest.raises(ValueError) as exc:
        _evaluate(outcomes)
    assert str(exc.value) == "outcome for task 'judge', item 'i0', model 'x/cheap': " + NONE + "' hard'"
    with pytest.raises(ValueError) as exc:
        _evaluate(list(reversed(outcomes)))
    assert str(exc.value) == ("outcome for task 'judge', item 'i2', model 'x/mid': only a cascade outcome carries "
                              "escalated")


def test_evaluate_checks_the_run_options_first():
    with pytest.raises(ValueError) as exc:
        evaluate(matrix(" hard"), [0.6], seeds=range(1), min_samples=0)
    assert "slice" not in str(exc.value)


@pytest.mark.parametrize("value", GOOD)
def test_evaluate_scores_a_slice_the_rule_allows(value):
    result = _evaluate(matrix(value))
    assert [row["slice"] for row in result["per_slice"]][:1] == [value]
    assert result["tasks"]["judge"]["slices"] == {value: 80}


def test_evaluate_without_slices_is_unchanged():
    result = _evaluate(matrix(None))
    assert "per_slice" not in result and "slices" not in result["tasks"]["judge"]


# --- the AutoBench converter's labels ------------------------------------------------------------------------------

POOL = {"members": [
    {"display_id": "Alpha-1", "openrouter_id": "x-ai/alpha-1", "family": "A"},
    {"display_id": "Beta-2", "openrouter_id": "acme/beta-2", "family": "B"},
]}


@pytest.fixture(scope="module")
def cv():
    spec = importlib.util.spec_from_file_location("autobench_convert_slice_readers", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def question(pid, difficulty="a", skill="coding", domain="9 History"):
    return {"prompt_id": pid, "question": "text", "ddc_domain": domain, "difficulty": difficulty,
            "intended_skill": skill}


def cell(pid, model, score):
    return {"prompt_id": pid, "model": model, "score": score, "cost": "0.001", "input_tokens": "10.0",
            "output_tokens": "20.0", "source": "original"}


def small():
    questions = [question("q/1", "a very difficult", "math_reasoning", "5 Science"),
                 question("q/2", "a simple", "coding", "9 History")]
    matrix_rows = [cell("q/1", "Alpha-1", "5"), cell("q/1", "Beta-2", "4"),
                   cell("q/2", "Alpha-1", "3"), cell("q/2", "Beta-2", "4.5")]
    return matrix_rows, questions


LABEL_BAD = PADDED + ["", "co@ding", 3, None, Name("coding")]
LABEL_BAD_IDS = PADDED_IDS + ["empty", "at", "int", "none", "subclass"]


@pytest.mark.parametrize("column", ["intended_skill", "ddc_domain"])
@pytest.mark.parametrize("value", LABEL_BAD, ids=LABEL_BAD_IDS)
def test_labels_refuse_the_label_in_their_words(cv, column, value):
    matrix_rows, questions = small()
    questions[1] = {**questions[1], column: value}
    with pytest.raises(ValueError) as exc:
        cv.convert(matrix_rows, questions, POOL, 0.5, 1, "all", labels=True)
    assert str(exc.value) == f"question 'q/2': {column} {value!r}" + LABEL


@pytest.mark.parametrize("value", [" 9 History", "9 History ", " "], ids=["leading", "trailing", "space"])
def test_labels_refuse_a_padded_domain_under_task_by_domain(cv, value):
    matrix_rows, questions = small()
    questions[1] = {**questions[1], "ddc_domain": value}
    with pytest.raises(ValueError) as exc:
        cv.convert(matrix_rows, questions, POOL, 0.5, 1, "domain", labels=True)
    assert str(exc.value) == f"question 'q/2': ddc_domain {value!r}" + LABEL


@pytest.mark.parametrize("value", GOOD)
def test_labels_keep_a_label_the_rule_allows(cv, value):
    matrix_rows, questions = small()
    questions[1] = {**questions[1], "intended_skill": value, "ddc_domain": value}
    rows, report = cv.convert(matrix_rows, questions, POOL, 0.5, 1, "all", labels=True)
    assert {(r["item"], r["skill"], r["domain"]) for r in rows} == {("q/1", "math_reasoning", "5 Science"),
                                                                    ("q/2", value, value)}
    assert report["labels"]["skill"][value] == 1


def test_without_labels_a_padded_label_is_never_read(cv):
    matrix_rows, questions = small()
    plain, _ = cv.convert(matrix_rows, questions, POOL, 0.5, 1, "all")
    questions[1] = {**questions[1], "intended_skill": " coding"}
    assert cv.convert(matrix_rows, questions, POOL, 0.5, 1, "all")[0] == plain


# --- shadow_pairs and pairs ----------------------------------------------------------------------------------------

def rec(call_id, pair_id, shadow, model=CHEAP, slice=None, **extra):
    return {"call_id": call_id, "task": "judge", "model": model, "attempt": 0, "final": True,
            "outcome": "ok", "cost_usd": 0.001, "slice": slice, "pair_id": pair_id, "shadow": shadow, **extra}


def log(value, first="hard"):
    return [rec("p0", "p0", False, slice=first), rec("s0", "p0", True, model=MID),
            rec("p1", "p1", False, slice=value), rec("s1", "p1", True, model=MID)]


@pytest.mark.parametrize("value", BAD, ids=BAD_IDS)
def test_shadow_pairs_refuses_the_slice_naming_the_pair(value):
    with pytest.raises(ValueError) as exc:
        shadow_pairs(log(value))
    assert str(exc.value) == "pair_id 'p1': " + ROUTED + shown(value)


def test_shadow_pairs_names_the_first_bad_pair_in_shadow_record_order():
    records = log(" hard", first="hard ")
    with pytest.raises(ValueError) as exc:
        shadow_pairs(records)
    assert str(exc.value) == "pair_id 'p0': " + ROUTED + "'hard '"
    with pytest.raises(ValueError) as exc:
        shadow_pairs([records[2], records[3], records[0], records[1]])
    assert str(exc.value) == "pair_id 'p1': " + ROUTED + "' hard'"


def test_shadow_pairs_checks_the_v1_618_rules_first():
    records = log("hard", first=" hard")
    records[2] = rec("p1", "p1", False, slice="hard", checked="yes")
    with pytest.raises(ValueError) as exc:
        shadow_pairs(records)
    assert str(exc.value) == "pair_id 'p1': its routed record's checked must be true or false, got 'yes'"


def test_shadow_pairs_reads_no_slice_of_a_shadow_record():
    records = [rec("p0", "p0", False), rec("s0", "p0", True, model=MID, slice=" hard")]
    assert [p["slice"] for p in shadow_pairs(records)] == [None]


@pytest.mark.parametrize("value", GOOD + [None])
def test_shadow_pairs_copies_a_slice_the_rule_allows(value):
    assert [p["slice"] for p in shadow_pairs(log(value))] == ["hard", value]


def test_a_routed_record_without_a_slice_key_pairs_as_none():
    records = log("hard")
    del records[2]["slice"]
    assert [p["slice"] for p in shadow_pairs(records)] == ["hard", None]


def _audits(path):
    rows = [{"call_id": c, "correct": c.startswith("p")} for c in ("p0", "s0", "p1", "s1")]
    return write_jsonl(path, rows)


@pytest.mark.parametrize("value", JSON_BAD, ids=JSON_BAD_IDS)
def test_pairs_refuses_the_log_and_writes_no_pair_file(tmp_path, value):
    path = write_jsonl(tmp_path / "log.jsonl", log(value))
    out = tmp_path / "pairs.jsonl"
    words = "error: pair_id 'p1': " + ROUTED + shown(value) + "\n"
    assert run(["pairs", "--log", path, "--out", str(out)]) == (2, "", words)
    assert not out.exists()
    results = tmp_path / "results.jsonl"
    assert run(["pairs", "--log", path, "--out", str(out), "--audits", _audits(tmp_path / "audits.jsonl"),
                "--results", str(results)]) == (2, "", words)
    assert not out.exists() and not results.exists()


def test_pairs_leaves_a_file_already_there_as_it_was(tmp_path):
    path = write_jsonl(tmp_path / "log.jsonl", log("hard "))
    out = tmp_path / "pairs.jsonl"
    out.write_text("old\n", encoding="utf-8")
    code, stdout, _ = run(["pairs", "--log", path, "--out", str(out)])
    assert (code, stdout) == (2, "") and out.read_text(encoding="utf-8") == "old\n"


def test_pairs_writes_a_slice_the_rule_allows(tmp_path):
    path = write_jsonl(tmp_path / "log.jsonl", log("very hard"))
    out, results = tmp_path / "pairs.jsonl", tmp_path / "results.jsonl"
    code, stdout, err = run(["pairs", "--log", path, "--out", str(out), "--audits",
                             _audits(tmp_path / "audits.jsonl"), "--results", str(results)])
    assert (code, err) == (0, "")
    assert [json.loads(x)["slice"] for x in out.read_text(encoding="utf-8").splitlines()] == ["hard", "very hard"]
    assert {json.loads(x)["slice"] for x in results.read_text(encoding="utf-8").splitlines()} == {"hard", "very hard"}


# --- code and package -----------------------------------------------------------------------------------------------

def test_the_readers_test_the_form():
    evaluate_module = importlib.import_module("model_routing.evaluate")   # the attribute is the function
    monitor_module = importlib.import_module("model_routing.monitor")
    check = evaluate_module._check_outcome_slice
    assert "is_slice_name(" in inspect.getsource(check) and "4.2 v1.1118" in check.__doc__
    assert "_check_outcome_slice(" in inspect.getsource(evaluate_module.evaluate)
    assert "is_slice_name(" in inspect.getsource(monitor_module.shadow_pairs)
    assert "4.2 v1.1118" in monitor_module.shadow_pairs.__doc__


def test_the_converter_names_the_rule(cv):
    assert "4.2 v1.1118" in cv._labels.__doc__ and ".strip()" in inspect.getsource(cv._labels)


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


# --- the spec -------------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith("- v1.1118 the last slice readers in a slice name's form ")]
    return lines, at


def test_the_block_follows_v1_1117s_tests_item():
    # named test_the_block_ends_4_2_after_v1_1117s_tests_item until v1.1123 (row SHADOW1), whose block follows it
    lines, at = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_slice_records_v1_1117.py): ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Messages", "Commands", "Not in this version", "No major version", "Unchanged",
                    "Restated in place", "Code", "Tests (tests/test_slice_readers_v1_1118.py)"]
    assert lines[k].startswith("- v1.1123 a shadow route in a route's form, ")  # from v1.1123 (row SHADOW1)
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    text = "\n".join(lines[at:at + 10])
    for words in ("outcome for task <task>, item <item>, model <model>: " + NONE + "<value>",
                  "question <prompt_id>: <column> <value>" + LABEL,
                  "pair_id <pair_id>: " + ROUTED + "<value>",
                  "ValueError: outcome for task 'judge', item 'i0', model 'x/cheap': " + NONE + "' hard'",
                  'Outcome("judge", "i0", "x/cheap", True, 0.001, " hard")'):
        assert "`" + words + "`" in text, words
    assert "12.3 being 82 bytes under its 16,000-byte cap (row DOC95)" in text and "93 names" in text


R18 = "4.2 v1.1118; restated at v1.1118, row SLICE4"


@pytest.mark.parametrize("prefix,words", [
    ("  - Not in this version: `evaluate` on a hand-built `Outcome` whose `slice` is padded still ends in ",
     "row SLICE4 (review iter-1102 nits 1 and 2) (from v1.1118 each of the three takes 4.2 v1.1115's form and refuses "
     "such a slice in its own words, " + R18 + ")."),
    ("  - labels (v1.518, row STRAT3a): with `labels` True each row also has `difficulty`, `skill` and `domain`, ",
     "holds `@` (12.1's slice name rule; from v1.1118 or that is not in 4.2 v1.1115's form, " + R18 + ");"),
    ("  - Checks, each a `ValueError` before any pair is returned: `checked` not a real `bool`; ",
     "the message naming it; from v1.1118, after v1.618's checks, a pair whose routed final record's `slice` is neither "
     "None nor in 4.2 v1.1115's form, the message naming the pair (" + R18 + ")."),
], ids=["v1.1117-not-in", "12.9-labels", "8.3-v1.610"])
def test_the_sentences_are_restated_in_place(prefix, words):
    [line] = [x for x in _lines() if x.startswith(prefix)]
    assert line.count(words) == 1


LINE = ("- v1.1118 (2026-12-25): spec, code and tests (4.2, row SLICE4). `evaluate` refuses a hand-built `Outcome` whose "
        "`slice` is padded or no plain `str` before any work, naming the outcome; the AutoBench converter refuses a padded "
        "`intended_skill` or `ddc_domain` label; and `shadow_pairs` refuses a pair whose routed record's slice is padded, "
        "naming the pair, so `pairs` no longer writes a pair file that `pair_results` refuses. No results file changes.")
CLAUSE = ("v1.1118, spec, code and tests: `evaluate` on a hand-built `Outcome`, the AutoBench converter's labels and "
          "`shadow_pairs` refuse a padded slice in their own words, so `pairs` no longer writes a pair file holding one "
          "that `pair_results` refuses (row SLICE4)")


def test_the_changelog_holds_v1_1118_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1118_and_the_status_line_leads_with_it until v1.1119 (row SCOPE2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1118_and_its_clause_comes_second_in_the_status_line until v1.1122 (row POL3),
    # whose clause made v1.1118's the line's last, and
    # test_the_changelog_holds_v1_1118_and_its_clause_ends_the_status_line until v1.1123 (row SHADOW1),
    # whose clause pushed v1.1118's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-87] == LINE
    assert line[-88].startswith("- v1.1117 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1118 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SCOPE2); v1.1118, " not in status and CLAUSE not in status  # from v1.1123 (row SHADOW1), whose clause pushed v1.1118's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row HEALTH3f)" not in status and "; v1.1113, " not in status  # from v1.1204 (row CL1)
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
