"""DESIGN 4.3 v1.1163 (row STCNT3, 4.3 v1.1161's and v1.1162's Not in this version items, review iter-1158 nit 5):
`Stats.save` refuses a `Stats` holding an integer of more digits than the interpreter's limit for integer string
conversion, naming the key or the workflow combination and which count it is, before any file is made, where it
raised the interpreter's own `ValueError` naming neither. Committed ahead of the code (v1.1163 red commit).
"""

import contextlib
import inspect
import io
import json
import os
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats, main
from model_routing import stats as stats_module

# DESIGN 4.3 v1.1163 (review iter-1161 nit 5): the limit is from 3.10.7, and without it every integer converts
pytestmark = pytest.mark.skipif(not hasattr(sys, "get_int_max_str_digits"), reason="no digit limit before 3.10.7")

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
HUGE = 10 ** 5000  # more digits than the interpreter's default limit for integer string conversion
AT = 10 ** 4300  # 4,301 digits, one past the default limit
NINES = 10 ** 4300 - 1  # 4,300 digits, the most the default limit converts
K = -(-AT // 2 ** 53)  # from v1.1164 (row STTOK1): token trials that keep AT within 2**53 per token trial
TASK, MODEL = "faithfulness_judge", "anthropic/claude-haiku-5.5"
ROUTES = [("draft", "a/x"), ("check", "a/y")]
PAIRS = (("draft", "a/x"), ("check", "a/y"))  # the tuple of pairs the combination is held under (4.8 v1.710)
MARK = "(4.3 v1.1163; restated at v1.1163)"
CLAUSE = ("v1.1163, spec, code and tests: `Stats.save` refuses a key or a workflow combination holding a count of more "
          "digits than the interpreter's limit for integer string conversion, naming the key or the combination and "
          "which count, before any file is made, where it raised the interpreter's own `ValueError` naming neither "
          "(row STCNT3)")
LINE = ("- v1.1163 (2026-12-29): spec, code and tests (4.3, row STCNT3). `Stats.save` refuses a key or a workflow "
        "combination holding a count of more digits than the interpreter's limit for integer string conversion, naming "
        "the key or the combination and which count, before any file is made, so `calibrate` over rows summed past the "
        "limit names them where it printed the interpreter's words alone.")


def interpreter_words(value=HUGE):
    """The interpreter's own words for an int its limit does not convert, read from it, since they differ by version."""
    with pytest.raises(ValueError) as info:
        repr(value)
    return str(info.value)


def words(field, model=MODEL, task=TASK, value=HUGE):
    """The block's Messages item for a key, written apart from the code."""
    return f"cannot save {field} on {model!r} on {task!r}: {interpreter_words(value)}"


def run_words(field, workflow="review", routes=PAIRS, value=HUGE):
    """The block's Messages item for a combination."""
    return f"cannot save {field} on workflow {workflow!r} on {routes!r}: {interpreter_words(value)}"


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _refused_save(stats, folder, text):
    """`.save` into an empty folder raises ``text`` as ``ValueError`` and leaves the folder empty."""
    path = folder / "stats.json"
    assert list(folder.iterdir()) == []
    with pytest.raises(ValueError) as info:
        stats.save(path)
    assert type(info.value) is ValueError and str(info.value) == text
    assert info.value.__cause__ is None and info.value.__suppress_context__
    assert list(folder.iterdir()) == []
    return info


@contextlib.contextmanager
def _limit(digits):
    held = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(digits)
    try:
        yield
    finally:
        sys.set_int_max_str_digits(held)


def _run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def test_the_limit_is_the_default_one():
    assert sys.get_int_max_str_digits() == 4300 and len(repr(NINES)) == 4300
    assert "4300" in interpreter_words() and interpreter_words(AT) == interpreter_words()


def test_add_and_add_workflow_runs_take_such_counts_as_at_v1_1162():
    stats = Stats()
    stats.add(TASK, MODEL, 0, HUGE)
    stats.add_workflow_runs("review", ROUTES, 0, HUGE, 0.0)
    assert stats.get(TASK, MODEL) == (0, HUGE) and stats.workflow_runs("review") == {PAIRS: (0, HUGE, 0.0)}


@pytest.mark.parametrize("trials", [HUGE, AT], ids=["10**5000", "10**4300"])
def test_save_names_the_key_and_trials(tmp_path, trials):
    stats = Stats()
    stats.add(TASK, MODEL, 0, trials)
    _refused_save(stats, tmp_path, words("trials", value=trials))


def test_a_count_at_the_limit_is_saved_and_read_back(tmp_path):
    stats = Stats()
    stats.add(TASK, MODEL, 0, NINES)
    stats.save(tmp_path / "stats.json")
    assert Stats.load(tmp_path / "stats.json").get(TASK, MODEL) == (0, NINES)


@pytest.mark.parametrize("field, more", [
    ("input_tokens", {"input_tokens": AT, "output_tokens": 1}),  # AT, not HUGE, from v1.1164 (row STTOK1)
    ("output_tokens", {"input_tokens": 1, "output_tokens": AT}),
    ("input_tokens", {"input_tokens": AT, "output_tokens": AT}),
    ("input_tokens", {"input_tokens": AT, "output_tokens": 1, "cached_input_tokens": AT, "cached_trials": 1}),
    ("input_tokens", {"input_tokens": AT, "output_tokens": 1, "cache_write_tokens": AT, "cache_write_trials": 1}),
    ("root_input_tokens", {"root_input_tokens": AT, "root_output_tokens": 1, "leaf_input_tokens": 1,  # AT over K,
                           "leaf_output_tokens": 1, "side_trials": K}),  # not HUGE over 1, from v1.1165 (row STTOK2)
    ("leaf_output_tokens", {"root_input_tokens": 1, "root_output_tokens": 1, "leaf_input_tokens": 1,
                            "leaf_output_tokens": AT, "side_trials": K}),
], ids=["input", "output", "both", "cached-behind-input", "cache-write-behind-input", "root-input", "leaf-output"])
def test_save_names_a_token_side_or_cache_total(tmp_path, field, more):
    stats = Stats()
    if "input_tokens" in more:  # from v1.1164 (row STTOK1): over K token trials at 0 successes, within its ceiling
        assert AT <= 2 ** 53 * K and len(str(K)) < 4300
        stats.add(TASK, MODEL, 0, K, token_trials=K, **more)  # a cached or cache-write total is at most input_tokens
        _refused_save(stats, tmp_path, words(field, value=AT))  # (4.3 v1.588)
        return
    if "side_trials" in more:  # from v1.1165 (row STTOK2): over K side trials at 0 successes, within its ceiling
        assert AT <= 2 ** 53 * K
        stats.add(TASK, MODEL, 0, K, **more)
        _refused_save(stats, tmp_path, words(field, value=AT))
        return
    stats.add(TASK, MODEL, 1, 1, **more)  # a cached or cache-write total is at most input_tokens (4.3 v1.588)
    _refused_save(stats, tmp_path, words(field))


def test_save_names_the_first_key_in_the_files_order(tmp_path):
    stats = Stats()
    stats.add("b_task", MODEL, 0, HUGE)
    stats.add("a_task", MODEL, 1, 2)
    stats.add("c_task", MODEL, 0, HUGE)
    stats.add("b_task", "a/a", 0, HUGE)
    _refused_save(stats, tmp_path, words("trials", model="a/a", task="b_task"))


def test_save_names_a_combination(tmp_path):
    stats = Stats()
    stats.add(TASK, MODEL, 1, 2)
    stats.add_workflow_runs("review", ROUTES, 0, HUGE, 0.0)
    _refused_save(stats, tmp_path, run_words("trials"))


def test_save_names_a_key_ahead_of_a_combination(tmp_path):
    stats = Stats()
    stats.add_workflow_runs("review", ROUTES, 0, HUGE, 0.0)
    stats.add("z_task", MODEL, 0, HUGE)
    _refused_save(stats, tmp_path, words("trials", task="z_task"))


def test_save_names_the_first_combination_in_the_files_order(tmp_path):
    stats = Stats()
    stats.add_workflow_runs("review", ROUTES, 1, 2, 0.5)
    stats.add_workflow_runs("triage", [("sort", "a/z"), ("reply", "a/w")], 0, HUGE, 0.0)
    stats.add_workflow_runs("audit", [("read", "a/q"), ("sign", "a/r")], 0, HUGE, 0.0)
    _refused_save(stats, tmp_path, run_words("trials", workflow="audit", routes=(("read", "a/q"), ("sign", "a/r"))))


def test_the_file_at_the_path_keeps_its_bytes(tmp_path):
    good = Stats()
    good.add(TASK, MODEL, 3, 4)
    path = tmp_path / "stats.json"
    good.save(path)
    before = path.read_bytes()
    bad = Stats()
    bad.add(TASK, MODEL, 0, HUGE)
    with pytest.raises(ValueError) as info:
        bad.save(path)
    assert str(info.value) == words("trials")
    assert path.read_bytes() == before and [p.name for p in tmp_path.iterdir()] == ["stats.json"]


def test_two_adds_of_one_key_past_the_limit_are_named_when_saved(tmp_path):
    # named test_rows_of_one_key_loaded_past_the_limit_are_named_when_saved until v1.1169 (row PRTDIG1), from which
    # `.load` refuses the two rows (tests/test_stats_load_digits_v1_1169.py), so two `.add` calls build the key
    stats = Stats()
    stats.add(TASK, MODEL, 0, NINES)
    stats.add(TASK, MODEL, 0, NINES)
    assert stats.get(TASK, MODEL) == (0, 2 * NINES)
    _refused_save(stats, tmp_path, words("trials", value=2 * NINES))


def test_a_merge_past_the_limit_is_named_when_saved(tmp_path):
    one, other = Stats(), Stats()
    one.add(TASK, MODEL, 0, NINES)
    other.add(TASK, MODEL, 0, NINES)
    merged = one.merge(other)
    _refused_save(merged, tmp_path, words("trials", value=2 * NINES))


def test_a_lowered_limit_names_a_count_it_passes(tmp_path):
    stats = Stats()
    stats.add(TASK, MODEL, 0, 10 ** 700)
    with _limit(640):
        expected = words("trials", value=10 ** 700)
        assert "640" in expected
        _refused_save(stats, tmp_path, expected)
    stats.save(tmp_path / "stats.json")  # under the default limit it is written
    assert Stats.load(tmp_path / "stats.json").get(TASK, MODEL) == (0, 10 ** 700)


def test_a_lifted_limit_writes_it(tmp_path):
    stats = Stats()
    stats.add(TASK, MODEL, 0, HUGE)
    stats.add_workflow_runs("review", ROUTES, 0, HUGE, 0.0)
    with _limit(0):
        stats.save(tmp_path / "stats.json")
        text = (tmp_path / "stats.json").read_text(encoding="utf-8")
        assert text.count(str(HUGE)) == 2


def test_another_value_error_of_dumps_is_raised_as_it_is(tmp_path, monkeypatch):
    stats = Stats()
    stats.add(TASK, MODEL, 1, 2)
    raised = ValueError("Circular reference detected")

    def dumps(*args, **kwargs):
        raise raised

    monkeypatch.setattr(stats_module.json, "dumps", dumps)
    with pytest.raises(ValueError) as info:
        stats.save(tmp_path / "stats.json")
    assert info.value is raised and list(tmp_path.iterdir()) == []


def test_a_save_within_the_limit_writes_its_object_by_json_dumps_with_indent_2(tmp_path):
    stats = Stats()
    stats.add(TASK, MODEL, 0, NINES, input_tokens=5, output_tokens=6, token_trials=2,
              label_sources={"human": 3})
    stats.add_workflow_runs("review", ROUTES, 0, NINES, 0.0)
    stats.save(tmp_path / "stats.json")
    rows = [{"task": TASK, "model": MODEL, "successes": 0, "trials": NINES, "input_tokens": 5, "output_tokens": 6,
             "token_trials": 2, "label_sources": {"human": 3}}]
    runs = [{"workflow": "review", "routes": [{"step": "draft", "route": "a/x"}, {"step": "check", "route": "a/y"}],
             "successes": 0, "trials": NINES, "cost_usd": 0.0}]
    expected = json.dumps({"stats": rows, "workflow_runs": runs}, indent=2) + "\n"
    assert (tmp_path / "stats.json").read_bytes() == expected.replace("\n", os.linesep).encode("utf-8")


def test_calibrate_names_the_key_and_keeps_the_stats_file(tmp_path):
    # from v1.1169 (row PRTDIG1) one row at the limit and a results row of its key that takes it past, since `.load`
    # refuses two such rows (tests/test_stats_load_digits_v1_1169.py)
    row = {"task": TASK, "model": MODEL, "successes": 0, "trials": NINES}
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({"stats": [row]}), encoding="utf-8")
    before = path.read_bytes()
    results = tmp_path / "results.jsonl"
    results.write_text(json.dumps({"task": TASK, "model": MODEL, "correct": False}) + "\n", encoding="utf-8")
    names = sorted(p.name for p in tmp_path.iterdir())
    code, out, err = _run(["calibrate", "--results", str(results), "--stats", str(path)])
    assert (code, out) == (2, "") and err == "error: " + words("trials", value=AT) + "\n"
    assert path.read_bytes() == before and sorted(p.name for p in tmp_path.iterdir()) == names



@pytest.mark.parametrize("present", [True, False], ids=["present", "absent"])
def test_calibrate_with_outcomes_keeps_the_outcomes_file_or_leaves_it_absent(tmp_path, present):
    # review iter-1161 should-fix 2: the Commands item's --outcomes sentence, for this refusal
    row = {"task": TASK, "model": MODEL, "successes": 0, "trials": NINES}  # from v1.1169 (row PRTDIG1) one row
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({"stats": [row]}), encoding="utf-8")
    before = path.read_bytes()
    results = tmp_path / "results.jsonl"
    results.write_text(json.dumps({"task": TASK, "model": MODEL, "item": "i1", "correct": False}) + "\n",
                       encoding="utf-8")
    outcomes = tmp_path / "outcomes.jsonl"
    if present:
        outcomes.write_text(json.dumps({"task": "old", "model": "a/z", "item": "i0", "correct": False}) + "\n",
                            encoding="utf-8")
    held = outcomes.read_bytes() if present else None
    names = sorted(p.name for p in tmp_path.iterdir())
    code, out, err = _run(["calibrate", "--results", str(results), "--stats", str(path), "--outcomes", str(outcomes)])
    assert (code, out) == (2, "") and err == "error: " + words("trials", value=AT) + "\n"
    assert path.read_bytes() == before and sorted(p.name for p in tmp_path.iterdir()) == names
    assert (outcomes.read_bytes() if present else outcomes.exists()) == (held if present else False)


def test_the_code():
    save = inspect.getsource(stats_module.Stats.save)
    assert save.count("except ValueError:  # DESIGN 4.3 v1.1163") == 1
    assert save.index("json.dumps(out, indent=2)") < save.index("except ValueError:") < save.index("_save_whole(")
    assert "_unsaved(" in save and "From v1.1163" in stats_module.Stats.save.__doc__
    assert "(DESIGN 4.3 v1.1163)" in stats_module.Stats.save.__doc__
    unsaved = inspect.getsource(stats_module._unsaved)
    assert "repr(" in unsaved and "DESIGN 4.3 v1.1163" in unsaved


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "_unsaved" not in model_routing.__all__


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1163 a count past the interpreter's digit limit named "
                                                         "when it is saved (row STCNT3, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1162s_and_v1_1164s_follows_it():
    # named test_the_block_ends_4_3_after_v1_1162s until v1.1164 (row STTOK1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_stats_workflow_ceiling_v1_1162.py): ")
    assert lines[end].startswith("- v1.1164 a stats key's token totals within `2**53` per token trial "
                                 "(row STTOK1, ")  # from v1.1164 (row STTOK1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - Commands", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_stats_save_digits_v1_1163.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_the_rule_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    w310 = "Exceeds the limit (4300) for integer string conversion; use sys.set_int_max_str_digits() to increase the limit"
    for item in ("`" + w310 + "` on 3.10", "naming no key, no combination and no count",
                 "`Stats().add('faithfulness_judge', 'anthropic/claude-haiku-5.5', 0, 10**5000)`",
                 "`Stats().add_workflow_runs('review', [('draft', 'a/x'), ('check', 'a/y')], 0, 10**5000, 0.0)`",
                 "`input_tokens` or `root_input_tokens` of `10**5000`", "each `trials` `10**4300 - 1`",
                 "whose sum has 4,301 digits", "`10**4300 - 1` alone saved", "the stats file keeping its bytes",
                 "The check is in `.save`, not `.add` (the row asks which and why)",
                 "`sys.set_int_max_str_digits` and 0 for none", "the bound being 0.0 at 0 successes (4.3 v1.1158)",
                 "only when that raises `ValueError` does it look for the count",
                 "a `ValueError` for which no such integer is found is raised as it is",
                 "`ValueError: cannot save <field> on '<model>' on '<task>': <the error>`",
                 "`cannot save <field> on workflow '<workflow>' on <routes>: <the error>`",
                 "`(4300)` on 3.10, `(4300 digits)` on the 3.11 to 3.14 interpreters gates.py runs",
                 "is never the one named (review iter-1161 nit 1)", "(review iter-1161 nit 2)", "(row PRTDIG1, review iter-1161 should-fix 1)", "from 3.10.7, the first 3.10 to hold the limit", "which comes before it, so none of them is read",
                 "The count itself is not shown", "`cannot save trials on 'anthropic/claude-haiku-5.5' on "
                 "'faithfulness_judge': " + w310 + "` on 3.10", "(10 v1.1015)",
                 "`error: cannot save trials on '<model>' on '<task>': `", "exit 2 and nothing on stdout",
                 "(row STTOK1, which gives them one)", "`model_routing.__all__` keeps its 93 names", "`_unsaved`",
                 "tests/test_stats_save_digits_v1_1163.py", "`from v1.1163 (row STCNT3)`", "review iter-1158 nit 5"):
        assert text.count(item) >= 1, item
    if sys.version_info[:2] == (3, 10):
        assert interpreter_words() == w310
    elif (3, 11) <= sys.version_info[:2] <= (3, 14):  # review iter-1161 nit 4
        assert interpreter_words() == w310.replace("(4300)", "(4300 digits)")


def test_the_two_restated_items_gain_their_clauses():
    lines = _lines()
    [one] = [x for x in lines if x.startswith("  - Not in this version: `Stats.add_workflow_runs` and a stats file's "
                                              "`workflow_runs` rows (4.8 v1.710) take a ")]
    assert one.endswith("summed past the limit (row STCNT3, review iter-1158 nit 5), changed from v1.1163: `Stats.save` "
                        "refuses such a key naming it and which count, before any file is made " + MARK + ".")
    [two] = [x for x in lines if x.startswith("  - Not in this version: a combination at 0 successes whose `trials` has "
                                              "more digits than the interpreter's limit is taken, ")]
    assert two.endswith("as for such a key (row STCNT3, which takes both, 4.3 v1.1161's Not in this version item), "
                        "changed from v1.1163: `Stats.save` refuses such a combination naming it and which count, "
                        "before any file is made " + MARK + ".")
    assert "\n".join(lines).count(MARK) == 3  # the two items and this block's Restated in place item


def test_the_changelog_holds_v1_1163_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1163_and_the_status_line_leads_with_it until v1.1164 (row STTOK1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1163_and_its_clause_comes_second_in_the_status_line until v1.1167 (row DELOVF1),
    # whose clause made v1.1163's the line's last, and
    # test_the_changelog_holds_v1_1163_and_its_clause_ends_the_status_line until v1.1168 (row BRFST1),
    # whose clause pushed v1.1163's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-42] == LINE
    assert line[-43].startswith("- v1.1162 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1163 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row STTOK1); v1.1163, " not in status and CLAUSE not in status  # from v1.1168 (row BRFST1), whose clause pushed v1.1163's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row WIL1)" not in status and "; v1.1158, " not in status  # from v1.1204 (row CL1)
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
