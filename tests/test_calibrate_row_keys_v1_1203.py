"""DESIGN 4.3 v1.1203 (row CAL2): `calibrate_from_results` checks each results row's `task` and then its `model` in
`.add`'s form right after it reads them and refuses a bad one in `.add`'s words under the row's key name, with the
row after them, before every later check of the row; `.add`'s own words are unchanged."""
import hashlib
import inspect
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats
from model_routing import stats as stats_module
from model_routing.cli import main
from model_routing.stats import calibrate_from_results, item_outcomes

from test_readme import package_lines

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
MARK = "restated at v1.1203, row CAL2"
LEAD = "- v1.1203 a results row's `task` and `model` checked where they are read (row CAL2, "
ADDED_V1_1203 = 8  # the lines v1.1203's code adds to model_routing/*.py, all in stats.py
GOOD = {"task": "judge", "model": "demo/a", "correct": True}
EMPTY = "must be a non-empty string, got "
ENDS = "must have no white space at either end, got "
AT = "must have no white space beside '@', got "


class Name(str):
    pass


def _no_dash(text):
    return not any(dash in text for dash in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _refused(call):
    with pytest.raises(ValueError) as info:
        call()
    return str(info.value)


def _words(key, value):
    """v1.1203's words for a row whose ``key`` holds ``value``, without the row."""
    if type(value) is not str or value == "":
        shown = repr(value) + (f" of type {type(value).__name__}" if isinstance(value, str) and type(value) is not str else "")
        return f"'{key}' {EMPTY}{shown}"
    if value != value.strip():
        return f"'{key}' {ENDS}{value!r}"
    return f"'{key}' {AT}{value!r}"


MODELS = ["", 5, None, True, " demo/a ", "demo/a\t", "\ndemo/a", ["x"], {"a": 1}]
TASKS = ["", 7, None, False, " judge ", "judge\t", "judge @hard", "judge@ hard", ["t"], {"a": 1}]
CASES = [("model", v) for v in MODELS] + [("task", v) for v in TASKS]
IDS = [f"{k}-{json.dumps(v)}" for k, v in CASES]


# --- calibrate_from_results ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("key, value", CASES, ids=IDS)
@pytest.mark.parametrize("extra", [{}, {"item": "q1"}, {"slice": "hard"}, {"item": "q1", "rerun": 0}],
                         ids=["plain", "item", "slice", "rerun"])
def test_each_probe_value_is_refused_naming_the_row(key, value, extra):
    row = dict(GOOD, **extra, **{key: value})
    rows = [dict(GOOD, **({"item": "q0"} if "item" in extra else {})), row]
    assert _refused(lambda: calibrate_from_results(rows)) == _words(key, value) + ": " + repr(row)


def test_a_later_rerun_row_is_checked_alike():
    rows = [dict(GOOD, item="q1", rerun=0), dict(GOOD, model="demo/a ", item="q1", rerun=1)]
    assert _refused(lambda: calibrate_from_results(rows)) == f"'model' {ENDS}'demo/a ': {rows[1]!r}"


def test_the_task_is_checked_before_the_model():
    row = dict(GOOD, task=" judge", model="")
    assert _refused(lambda: calibrate_from_results([row])) == f"'task' {ENDS}' judge': {row!r}"


@pytest.mark.parametrize("key", ["task", "model"])
def test_a_str_subclass_is_named_by_its_type(key):
    row = dict(GOOD, **{key: Name(GOOD[key])})
    assert _refused(lambda: calibrate_from_results([row])) == f"'{key}' {EMPTY}{GOOD[key]!r} of type Name: {row!r}"


@pytest.mark.parametrize("value", ["demo/ a", "demo/A", "demo/a\u200b", "fiction/chaep"])
def test_a_model_the_rule_allows_is_counted_as_before(value):
    stats = calibrate_from_results([dict(GOOD, model=value), dict(GOOD, model=value, correct=False)])
    assert stats.get("judge", value) == (1, 2)


# --- the order -------------------------------------------------------------------------------------------------------

def test_the_checks_before_the_keys_keep_their_words():
    row = dict(GOOD, model=" demo/a ", correct=1)
    assert _refused(lambda: calibrate_from_results([row])) == "'correct' must be true or false, got 1"
    row = {"task": " judge ", "correct": True}
    assert _refused(lambda: calibrate_from_results([row])) == f"result row missing 'model': {row!r}"
    row = dict(GOOD, model=" demo/a ", rerun=-1, item="q1")
    assert _refused(lambda: calibrate_from_results([row])).startswith("'rerun' must be an integer >= 0, got -1: ")


@pytest.mark.parametrize("row", [
    dict(GOOD, model="demo/a>demo/b "),  # no `escalated`: v1.1202 named it
    dict(GOOD, model="proc:x "),  # no `cost_usd`: v1.1202 named it
    dict(GOOD, model=" demo/a", input_tokens=-1, output_tokens=1),  # v1.1202 named the counts
    dict(GOOD, task="judge ", root_input_tokens=2 ** 53 + 1, root_output_tokens=0, leaf_input_tokens=0,
         leaf_output_tokens=0),  # v1.1202 named v1.1165's ceiling
    dict(GOOD, task="judge @hard", slice="easy"),  # v1.1202 named v1.511's slice
    dict(GOOD, model="demo/a ", latency_ms=-1),  # v1.1202 named latency_ms
], ids=["cascade", "procedure", "tokens", "side_ceiling", "slice", "latency"])
def test_a_later_check_comes_after_the_keys(row):
    key = "task" if row["task"] != "judge" else "model"
    assert _refused(lambda: calibrate_from_results([row])) == _words(key, row[key]) + ": " + repr(row)


def test_a_task_with_an_at_and_a_slice_keeps_v1_511s_refusal():
    row = dict(GOOD, task="judge@hard", slice="easy")
    assert _refused(lambda: calibrate_from_results([row])).startswith("'slice' must be a non-empty string without '@'")


def test_adds_own_words_are_unchanged():
    assert _refused(lambda: Stats().add("judge", "demo/a ", 1, 1)) == "model_id " + ENDS + "'demo/a '"
    assert _refused(lambda: Stats().add(" judge", "demo/a", 1, 1)) == "task " + ENDS + "' judge'"
    assert _refused(lambda: Stats().add("a @b", "demo/a", 1, 1)) == "task " + AT + "'a @b'"
    assert _refused(lambda: Stats().add(5, "demo/a", 1, 1)) == "task " + EMPTY + "5"
    assert _refused(lambda: Stats().add("judge", "", 1, 1)) == "model_id " + EMPTY + "''"


# --- item_outcomes and calibrate -------------------------------------------------------------------------------------

@pytest.mark.parametrize("key, value", CASES, ids=IDS)
def test_item_outcomes_keeps_v1_602s_words_and_gives_these_for_a_padded_key(key, value):
    row = dict(GOOD, item="q1", **{key: value})
    got = _refused(lambda: item_outcomes([dict(GOOD, item="q0"), row], dataset_sha256="0" * 64))
    if type(value) is not str or value == "":
        assert got == f"an outcome row needs a non-empty string '{key}': {row!r}"
    else:
        assert got == _words(key, value) + ": " + repr(row)


@pytest.mark.parametrize("outcomes", [False, True], ids=["results", "outcomes"])
@pytest.mark.parametrize("key, value", CASES, ids=IDS)
def test_calibrate_refuses_on_one_error_line_naming_the_row_and_writes_no_file(tmp_path, capsys, outcomes, key, value):
    rows = [dict(GOOD, item=f"q{i}", correct=i % 5 != 0) for i in range(6)]
    rows[1][key] = value
    results = tmp_path / "r.jsonl"
    results.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    argv = ["calibrate", "--results", str(results), "--stats", str(tmp_path / "s.json")]
    if outcomes:
        argv += ["--outcomes", str(tmp_path / "o.jsonl")]
    assert main(argv) == 2
    out, err = capsys.readouterr()
    assert out == "" and err == "error: " + _words(key, value) + ": " + repr(rows[1]) + "\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["r.jsonl"]


DEMO_SHA256 = {  # the files calibrate wrote from the demo's at v1.1202, before this version's code
    "outcomes": {"o.jsonl": "677883df93fea47d5254e7cc8530dbb1ff215116bb317b61ecd4edc81be36b48",
                 "stats.json": "421256c7cf2d4df03a6fcc1b8384e5901c0da200f6ea30176550154a61bbeec0"},
    "workflow-runs": {"stats.json": "d72678c955d73fa5f3043a93f0499a91e5c726aaa7e8440d10ca6fc4331cc937"},
}


def test_the_demos_files_calibrate_to_the_bytes_of_v1_1202(tmp_path, capsys):
    demo = tmp_path / "d"
    assert main(["demo", "--out", str(demo)]) == 0
    for name, extra in (("outcomes", None), ("workflow-runs", ["--workflows", str(demo / "workflows.json")])):
        out = tmp_path / name
        out.mkdir()
        argv = ["calibrate", "--results", str(demo / f"{name}.jsonl"), "--stats", str(out / "stats.json")]
        assert main(argv + (extra or ["--outcomes", str(out / "o.jsonl")])) == 0
        got = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir())}
        assert got == DEMO_SHA256[name], name
    capsys.readouterr()


# --- the code --------------------------------------------------------------------------------------------------------

def test_the_code_checks_the_row_by_adds_helpers_under_the_rows_key_names():
    source = inspect.getsource(calibrate_from_results)
    loop = 'for key, check in (("task", _check_task_key), ("model", _check_model_key)):  # DESIGN 4.3 v1.1203'
    assert source.count(loop) == 1 and source.count("check(row[key], repr(key))") == 1
    assert source.count('raise ValueError(f"{exc}: {_shown(row)}") from None') == 1
    assert source.index('raise ValueError(f"result row missing {exc}: {_shown(row)}")') < source.index(loop)
    assert source.index(loop) < source.index('has_in, has_out = "input_tokens" in row, "output_tokens" in row')
    assert "From v1.1203 a row's ``task`` and then its ``model`` are checked" in calibrate_from_results.__doc__
    assert inspect.signature(stats_module._check_task_key).parameters["name"].default == "task"
    assert inspect.signature(stats_module._check_model_key).parameters["name"].default == "model_id"
    add = inspect.getsource(Stats.add)
    assert add.count("_check_task_key(task)") == 1 and add.count("_check_model_key(model_id)") == 1


def test_the_package_keeps_its_names_and_readme_s_package_line_stays():
    assert len(model_routing.__all__) == 93
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1204 == 15_632 + ADDED_V1_1203 == 15_640  # from v1.1204 (row CL1), the count less its lines (row L44)
    lines = (ROOT / "model_routing" / "stats.py").read_text(encoding="utf-8").split("\n")
    assert len(lines) - 1 - ADDED_V1_1204 == 1575 + ADDED_V1_1203  # less v1.1204's (row CL1)
    assert all(len(x) <= 120 for x in lines if "v1.1203" in x)
    assert "about 16,000 lines" in README.read_text(encoding="utf-8").split("\n")[4]


# --- the spec --------------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1200_s_and_v1_1204_s_follows_it():
    # named test_the_block_follows_v1_1200_s_and_ends_4_3 until v1.1204 (row CL1), whose block follows it
    lines, at, end = _block()
    start = max(i for i in range(at) if lines[i].startswith("- v1.1200 a stats key's model part with no white space "))
    assert all(x.startswith("  - ") for x in lines[start + 1:at])
    assert lines[at - 1].startswith("  - Tests (tests/test_stats_model_keys_v1_1200.py): ")
    assert lines[end].startswith("- v1.1204 a reference judge's name with no white space at either end (row CL1, ")  # from v1.1204 (row CL1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head].startswith("### 4.3 ")
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Order", "  - Readers", "  - No major version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_calibrate_row_keys_v1_1203.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and x.isascii()


def test_the_block_states_the_probe_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    row = dict(GOOD, model=" demo/a ", item="q1")
    row = {k: row[k] for k in ("task", "model", "item", "correct")}
    for words in ("`error: model_id must be a non-empty string, got 5`",
                  "`error: task must have no white space at either end, got ' judge '`",
                  "`error: unhashable type: 'list'` (or `'dict'`)",
                  "`'task' must be a non-empty string, got <value>`", "`'task' must have no white space at either "
                  "end, got <repr>`", "`'task' must have no white space beside '@', got <repr>`",
                  "`'model' must be a non-empty string, got <value>`",
                  "`'model' must have no white space at either end, got <repr>`",
                  "raises `" + _words("model", " demo/a ") + ": " + repr(row) + "`", "keeps its 93 names",
                  "no row v1.1202 counted is refused"):
        assert words in text, words


RESTATED = [
    ("  - v1.1011 key: an item row is a result row with no `workflow` key ",
     "(`unhashable type`, exit 2, nothing written) (from v1.1203 in 4.3 v1.1203's words, naming the row; " + MARK
     + ") before any key is taken"),
    ("  - v1.1011 tests (tests/test_calibrate_item_values_v1_1011.py): ",
     "stopping `calibrate` with `unhashable type`, exit 2, and no stats file (from v1.1203 with 4.3 v1.1203's words, "
     "naming the row; " + MARK + ");"),
    ("  - v1.1095 the rule: a key is matched exactly, ",
     "(from v1.1203 `calibrate_from_results` refuses a results row whose `task` or `model` is padded in 4.3 v1.1203's "
     "words, naming the row, 4.3 v1.1203; " + MARK + ")."),
    ("  - v1.1095 other writers: ",
     "(from v1.1203 `calibrate_from_results` checks both keys itself right after it reads them, in `.add`'s form, so "
     "each such row, one whose `task` or `model` is a JSON array or object with a string `item` or without one "
     "included, is refused in 4.3 v1.1203's words, naming the row, 4.3 v1.1203; " + MARK + ")."),
    ("  - v1.1132 readers: every key a `Stats` holds is added by `.add`, ",
     "naming the row is row CAL2's (from v1.1203 `calibrate_from_results` refuses such a row right after it reads the "
     "row's `task`, in 4.3 v1.1203's words, naming the row, and so do `item_outcomes` and `calibrate`; " + MARK + ")."),
    ("  - v1.1133 readers: as 4.3 v1.1132's readers item says of a padded key, ",
     "keeps v1.511's refusal, which comes first (from v1.1203 `calibrate_from_results` checks a row's `task` right "
     "after it reads it, before its `slice`, so a row whose `task` is `judge @hard` is refused in 4.3 v1.1203's words, "
     "naming the row, with a `slice` or without one"),
    ("  - Order: `.add` makes the check after every check v1.1164 made, ",
     "each version refusing the row (from v1.1203 a row whose `task` or `model` `.add` would refuse is refused right "
     "after they are read, before this check, in 4.3 v1.1203's words, naming the row, 4.3 v1.1203; " + MARK + ");"),
    ("  - Readers: every key a `Stats` holds is added by `.add`, which `Stats.load` and `.merge` call, so from v1.1200",
     "which come before `.add` (from v1.1203 `calibrate_from_results` refuses a padded `model` right after it reads "
     "it, in 4.3 v1.1203's words, naming the row, before its `escalated` and `cost_usd` checks"),
    ("  - Keys: `parse_cascade_id` builds a `Cascade` from a key's three parts ",
     "and so does `calibrate_from_results` through `.add` (from v1.1203 in 4.3 v1.1203's words, naming the row, right "
     "after it reads the row's `model`; " + MARK + "),"),
]


@pytest.mark.parametrize("prefix, words", RESTATED, ids=[p.split(":")[0].strip("- ") for p, _ in RESTATED])
def test_each_restated_item_gains_its_parenthesis(prefix, words):
    [line] = [x for x in _lines() if x.startswith(prefix)]
    assert line.count(words) == 1 and line.count(MARK) == 1 and _no_dash(line) and len(line.encode()) <= 6000


def test_the_mark_appears_ten_times():
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 10  # nine restated items and the block's Restated item


LINE = ("- v1.1203 (2027-01-02): spec, code and tests (4.3, row CAL2, SCOUT iter 940 probe). `calibrate_from_results` "
        "checks each results row's `task` and then its `model` in `.add`'s form right after it reads them and refuses a "
        "bad one naming the key and the row, `'model' must have no white space at either end, got ' demo/a ': <row>` "
        "say, before every later check of the row, where `calibrate` stopped on `.add`'s words naming no row, or on "
        "`unhashable type` for an array or object on a row with an `item`; `.add`'s words are unchanged.")
CLAUSE = ("v1.1203, spec, code and tests: `calibrate_from_results` checks a results row's `task` and `model` in "
          "`.add`'s form right after it reads them, naming the row, where a bad one was refused in `.add`'s words "
          "naming no row, or ended in `unhashable type` when it was an array or object on a row with an `item` "
          "(row CAL2)")


def test_the_changelog_holds_v1_1203_and_its_clause_comes_second_in_the_status_line():
    # named test_the_changelog_ends_with_v1_1203_and_the_status_line_leads_with_it until v1.1204 (row CL1),
    # whose line follows it and whose clause leads
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-2] == LINE
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1203 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert status.count("(row CL1); " + CLAUSE + "; v1.1202, spec, code and tests: ") == 1  # from v1.1204 (row CL1)
    assert status.endswith("(row STATSKEY1)" + END) and "(row PROMCOMB1)" not in status and "; v1.1198, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
