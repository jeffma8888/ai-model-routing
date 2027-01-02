"""DESIGN 4.3 v1.1161 (row STCNT1, 4.3 v1.1158's Not in this version item, review iter-1155 must-fix 1 and nit 2):
`Stats.add`, `Stats.load` and `Stats.merge` refuse counts that would leave a key at 1 or more successes with a
`trials` above `_MAX_TRIALS`, the counts `wilson_lower_bound` refuses, naming the key (and `.load` the file and the
row), and `_check_counts`' `invalid counts` shows its values by `_shown`, so a count past the interpreter's digit
limit is named, where it raised the interpreter's own `ValueError`. Committed ahead of the code (v1.1161 red commit).
"""

import contextlib
import hashlib
import inspect
import io
import json
from math import isqrt
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats, main, wilson_lower_bound
from model_routing import stats as stats_module

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
EDGE = 2 ** 1024 - 2 ** 970  # the least int that float() refuses, written apart from the code
M = isqrt((EDGE - 1) // 4)  # the largest n whose 4 * n * n a float holds: _MAX_TRIALS, by a check apart from it
BIG = 10 ** 400
HUGE = 10 ** 5000  # more digits than the interpreter's limit for integer string conversion
REPR_RAISED = "a value of type int whose repr raised"
TASK, MODEL = "faithfulness_judge", "anthropic/claude-haiku-5.5"
ROUTES = [("draft", "a/x"), ("check", "a/y")]
MARK = "(4.3 v1.1161; restated at v1.1161)"
CLAUSE = ("v1.1161, spec, code and tests: `Stats.add`, `Stats.load` and `Stats.merge` refuse counts that would leave a "
          "key at 1 or more successes with a `trials` above `_MAX_TRIALS`, naming the key, and `.load` the file and "
          "the row, where `select` over such a file named neither, and `invalid counts` shows a count past the digit "
          "limit by `_shown` (row STCNT1)")
LINE = ("- v1.1161 (2026-12-29): spec, code and tests (4.3, row STCNT1). `Stats.add`, `Stats.load` and `Stats.merge` "
        "refuse counts that would leave a key at 1 or more successes with a `trials` above `_MAX_TRIALS`, the counts "
        "`wilson_lower_bound` refuses, naming the key, and `.load` the file and the row, so `select` over such a file "
        "names them, and `invalid counts` shows a count past the digit limit by `_shown`.")


def words(trials, successes, model=MODEL, task=TASK):
    """The block's Messages item, written apart from the code."""
    return (f"trials would be {trials} on {model!r} on {task!r} at successes={successes}, too large for the bound's "
            "floating-point arithmetic")


def invalid(successes, trials):
    return f"invalid counts: successes={successes}, trials={trials}"


class _Odd(int):
    """An `int` subclass whose own `__str__` differs from its `repr`."""
    def __str__(self):
        return "S"

    def __repr__(self):
        return "R"


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _refused(call, text):
    with pytest.raises(ValueError) as info:
        call()
    assert type(info.value) is ValueError and str(info.value) == text
    return info


def _run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def test_the_ceiling_is_v1_1158s():
    assert stats_module._MAX_TRIALS == M and len(str(M)) == 154


@pytest.mark.parametrize("successes", [1, M // 2, M], ids=["1", "half", "all"])
def test_add_at_the_ceiling_is_taken(successes):
    stats = Stats()
    stats.add(TASK, MODEL, successes, M)
    assert stats.get(TASK, MODEL) == (successes, M)
    assert wilson_lower_bound(successes, M) >= 0.0  # a key the bound computes on


@pytest.mark.parametrize("successes, trials", [(1, M + 1), ((M + 1) // 2, M + 1), (M + 1, M + 1), (1, BIG),
                                               (BIG, BIG)],
                         ids=["1-of-M+1", "half-of-M+1", "all-of-M+1", "1-of-10**400", "all-of-10**400"])
def test_add_above_the_ceiling_is_refused_in_the_blocks_words_and_adds_nothing(successes, trials):
    stats = Stats()
    _refused(lambda: stats.add(TASK, MODEL, successes, trials), words(trials, successes))
    assert stats.get(TASK, MODEL) == (0, 0) and stats.items() == []
    with pytest.raises(ValueError, match="^trials is too large for the bound's floating-point arithmetic, got "):
        wilson_lower_bound(successes, trials)  # the counts the bound refuses


@pytest.mark.parametrize("trials", [M + 1, BIG, HUGE], ids=["M+1", "10**400", "10**5000"])
def test_0_successes_are_taken_at_any_trials(trials):
    stats = Stats()
    stats.add(TASK, MODEL, 0, trials)
    assert stats.get(TASK, MODEL) == (0, trials) and wilson_lower_bound(0, trials) == 0.0


def test_the_message_names_the_key():
    _refused(lambda: Stats().add("code_correctness_judge", "openai/gpt-6-luna", 3, BIG),
             words(BIG, 3, "openai/gpt-6-luna", "code_correctness_judge"))
    assert words(BIG, 3, "openai/gpt-6-luna", "code_correctness_judge").startswith(
        "trials would be " + str(BIG) + " on 'openai/gpt-6-luna' on 'code_correctness_judge' at successes=3, ")


@pytest.mark.parametrize("held, added, total", [((1, M), (0, 1), (1, M + 1)), ((0, BIG), (1, 1), (1, BIG + 1)),
                                                ((1, M), (1, M), (2, 2 * M))],
                         ids=["0-of-1-onto-1-of-M", "1-of-1-onto-0-of-10**400", "M-onto-M"])
def test_a_sum_above_the_ceiling_is_refused_naming_the_sum_and_adds_nothing(held, added, total):
    stats = Stats()
    stats.add(TASK, MODEL, *held, input_tokens=10, output_tokens=5, token_trials=1)
    _refused(lambda: stats.add(TASK, MODEL, *added, input_tokens=7, output_tokens=3, token_trials=1),
             words(total[1], total[0]))
    assert stats.get(TASK, MODEL) == held and stats.tokens(TASK, MODEL) == (10, 5, 1)


def test_a_sum_at_the_ceiling_is_taken():
    stats = Stats()
    stats.add(TASK, MODEL, 1, M - 1)
    stats.add(TASK, MODEL, 0, 1)
    assert stats.get(TASK, MODEL) == (1, M)


def _write(path, rows, **more):
    path.write_text(json.dumps(dict({"stats": rows}, **more)), encoding="utf-8")
    return path


def _row(successes, trials, task=TASK, model=MODEL):
    return {"task": task, "model": model, "successes": successes, "trials": trials}


def test_load_refuses_the_row_naming_the_file_the_key_and_the_row(tmp_path):
    row = _row(1, BIG)
    path = _write(tmp_path / "stats.json", [_row(40, 50, "code_correctness_judge"), row])
    _refused(lambda: Stats.load(path), f"{path}: {words(BIG, 1)}: {row!r}")


def test_load_refuses_the_row_whose_sum_with_an_earlier_row_is_above_it(tmp_path):
    first, second = _row(1, M), _row(0, 1)
    path = _write(tmp_path / "stats.json", [first, second])
    _refused(lambda: Stats.load(path), f"{path}: {words(M + 1, 1)}: {second!r}")
    assert Stats.load(_write(tmp_path / "one.json", [first])).get(TASK, MODEL) == (1, M)


def test_load_refuses_it_ahead_of_a_later_bad_row_and_the_lists_after_the_rows(tmp_path):
    row = _row(1, BIG)
    later = {"task": TASK, "model": "a/x", "successes": 1}
    path = _write(tmp_path / "stats.json", [row, later], results_sha256="not a list", results_items=7,
                  workflow_runs="not a list")
    _refused(lambda: Stats.load(path), f"{path}: {words(BIG, 1)}: {row!r}")
    alone = _write(tmp_path / "later.json", [_row(1, 3), later])
    with pytest.raises(ValueError, match="stats row missing 'trials'"):
        Stats.load(alone)  # the later row's refusal, v1.1160's, where the earlier row is within the ceiling


def test_load_takes_0_successes_at_any_trials(tmp_path):
    path = _write(tmp_path / "stats.json", [_row(0, BIG)])
    assert Stats.load(path).get(TASK, MODEL) == (0, BIG)


def test_merge_refuses_a_sum_above_it_naming_the_key_and_leaves_both_sides():
    one, other = Stats(), Stats()
    one.add(TASK, MODEL, 1, M)
    other.add("code_correctness_judge", MODEL, 1, 2)
    other.add(TASK, MODEL, 1, M)
    _refused(lambda: one.merge(other), words(2 * M, 2))
    assert one.get(TASK, MODEL) == (1, M) and other.get(TASK, MODEL) == (1, M)
    assert one.merge(Stats()).get(TASK, MODEL) == (1, M)


def test_merge_checks_its_results_first():
    digest = hashlib.sha256(b"results").hexdigest()
    one, other = Stats(), Stats()
    for stats in (one, other):
        stats.add(TASK, MODEL, 1, M)
        stats.record_results(digest)
    with pytest.raises(ValueError, match=f"^results sha256 {digest} is recorded in both stats"):
        one.merge(other)


def test_select_names_the_file_the_key_and_the_row(tmp_path):
    row = _row(1, BIG)
    path = _write(tmp_path / "stats.json", [row])
    code, out, err = _run(["select", TASK, "--stats", str(path)])
    assert (code, out) == (2, "") and err == f"error: {path}: {words(BIG, 1)}: {row!r}\n"


def test_calibrate_refuses_a_sum_above_it_and_keeps_the_stats_file(tmp_path):
    stats = Stats()
    stats.add("t", "a/m", 1, M)
    path = tmp_path / "stats.json"
    stats.save(path)
    before = path.read_bytes()
    results = tmp_path / "results.jsonl"
    results.write_text(json.dumps({"task": "t", "model": "a/m", "item": "q0", "correct": True}) + "\n",
                       encoding="ascii")
    files = sorted(p.name for p in tmp_path.iterdir())
    code, out, err = _run(["calibrate", "--results", str(results), "--stats", str(path)])
    assert (code, out) == (2, "") and err == "error: " + words(M + 1, 2, "a/m", "t") + "\n"
    assert path.read_bytes() == before and sorted(p.name for p in tmp_path.iterdir()) == files


def test_invalid_counts_past_the_digit_limit_are_shown_by_shown():
    both = invalid(REPR_RAISED, REPR_RAISED)
    _refused(lambda: wilson_lower_bound(HUGE + 1, HUGE), both)
    _refused(lambda: Stats().add(TASK, MODEL, HUGE + 1, HUGE), both)
    _refused(lambda: Stats().add(TASK, MODEL, -HUGE, 1), invalid(REPR_RAISED, 1))
    _refused(lambda: Stats().add_workflow_runs("flow", ROUTES, HUGE + 1, HUGE, 1.0), both)


def test_the_type_messages_past_the_digit_limit_are_shown_by_shown():
    # review iter-1158 should-fix 1
    words_ = "counts must be ints that are not bools, got successes=" + REPR_RAISED + ", trials=1.5"
    _refused(lambda: wilson_lower_bound(HUGE, 1.5), words_)
    _refused(lambda: Stats().add(TASK, MODEL, HUGE, 1.5), words_)
    _refused(lambda: Stats().add(TASK, MODEL, 1.5, -HUGE),
             "counts must be ints that are not bools, got successes=1.5, trials=" + REPR_RAISED)
    _refused(lambda: Stats().add_workflow_runs("flow", ROUTES, HUGE, 1.5, 1.0),
             "workflow run counts must be ints that are not bools, got successes=" + REPR_RAISED + ", trials=1.5")
    _refused(lambda: Stats().add(TASK, MODEL, 1, 2.5), "counts must be ints that are not bools, got successes=1, "
             "trials=2.5")  # a value whose repr works keeps its bytes


def test_the_ceiling_message_past_the_digit_limit_is_shown_by_shown():
    # review iter-1158 nit 2
    _refused(lambda: Stats().add(TASK, MODEL, 1, HUGE), words(REPR_RAISED, 1))
    _refused(lambda: Stats().add(TASK, MODEL, HUGE, HUGE), words(REPR_RAISED, REPR_RAISED))


def test_invalid_counts_keep_their_words():
    _refused(lambda: Stats().add(TASK, MODEL, -1, 2), invalid(-1, 2))
    _refused(lambda: wilson_lower_bound(4, 3), invalid(4, 3))
    _refused(lambda: Stats().add_workflow_runs("flow", ROUTES, 2, 1, 0.1), invalid(2, 1))
    _refused(lambda: wilson_lower_bound(BIG + 1, BIG), invalid(BIG + 1, BIG))


def test_an_int_subclass_is_shown_by_its_repr_not_its_str():
    assert f"{_Odd(4)}" == "S" and repr(_Odd(4)) == "R"
    _refused(lambda: wilson_lower_bound(_Odd(4), 3), invalid("R", 3))


def test_a_call_v1_1160_refused_keeps_its_words():
    for call in (lambda t: Stats().add(TASK, MODEL, 1, t, escalated=0),
                 lambda t: Stats().add(TASK, MODEL, 1, t, input_tokens=5),
                 lambda t: Stats().add(" " + TASK, MODEL, 1, t),
                 lambda t: Stats().add(TASK, MODEL, 1, t, latencies_ms=[1.0, -1.0])):
        with pytest.raises(ValueError) as small:
            call(3)
        with pytest.raises(ValueError) as big:
            call(BIG)
        assert str(big.value) == str(small.value) and "too large" not in str(big.value)
    # review iter-1158 nit 1: the two checks on held counts come first too
    _refused(lambda: Stats().add(TASK, MODEL, 1, BIG, rerun_items=BIG + 1, consistent_items=0),
             f"rerun_items would be {BIG + 1} on {MODEL!r} on {TASK!r}, over its trials={BIG}")
    stats = Stats()
    stats.add(TASK, "proc:check@v1", 1, 3, cost_usd=1e308)
    _refused(lambda: stats.add(TASK, "proc:check@v1", 1, BIG, cost_usd=1e308),
             "cost_usd 1e+308 would take the summed cost of 'proc:check@v1' on 'faithfulness_judge' past the "
             "largest float")
    assert stats.get(TASK, "proc:check@v1") == (1, 3)


def test_the_code():
    add = inspect.getsource(stats_module.Stats.add)
    assert add.count("if s and t > _MAX_TRIALS:  # DESIGN 4.3 v1.1161") == 1
    assert add.index("not isfinite(self._cost.get(key, 0.0) + c)") < add.index("if s and t > _MAX_TRIALS:") < add.index(
        "self._counts[key] = ")
    counts = inspect.getsource(stats_module._check_counts)
    assert "successes={_shown(successes)}, trials={_shown(trials)}" in counts
    assert "successes={successes}, trials={trials}" not in counts
    assert "v1.1161" in stats_module.Stats.add.__doc__
    for doc in (stats_module.Stats.load.__doc__, stats_module.Stats.merge.__doc__):  # review iter-1158 nit 4
        assert "From v1.1161 a" in doc and "(DESIGN 4.3 v1.1161)" in doc
    assert inspect.getsource(stats_module.Stats.add_workflow_runs).count(
        'f"successes={_shown(successes)}, trials={_shown(trials)}")') == 1
    assert "{successes!r}" not in counts and "{trials!r}" not in counts


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1161 a stats key's counts within the bound's ceiling "
                                                         "(row STCNT1, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1158s_and_v1_1162s_follows_it():
    # named test_the_block_ends_4_3_after_v1_1158s until v1.1162 (row STCNT2), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_wilson_overflow_v1_1158.py): ")
    assert lines[end].startswith("- v1.1162 a workflow combination's run counts within the bound's ceiling (row "
                                 "STCNT2, ")  # from v1.1162 (row STCNT2)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - Commands", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_stats_trials_ceiling_v1_1161.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_the_rule_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("`Stats().add('faithfulness_judge', 'anthropic/claude-haiku-5.5', 1, 10**400)`",
                 "`(1, _MAX_TRIALS + 1)` and `(10**400, 10**400)` were held",
                 "`(0, 1)` added to a key at `(1, _MAX_TRIALS)` and `(1, 1)` added to a key at `(0, 10**400)`",
                 "`error: trials is too large for the bound's floating-point arithmetic, got ` and the 401 digits",
                 "naming neither the file, the task, the model nor the row", "`(2, 2 * _MAX_TRIALS)`",
                 "saved the file with that key at `(2, _MAX_TRIALS + 1)` and the results file's sha256 recorded",
                 "where v1.1160 saved the sum and the results file's sha256 and then exited 2",
                 "`Exceeds the limit (4300) for integer string conversion` on 3.10",
                 "`successes and trials > _MAX_TRIALS`", "At 0 successes any `trials` is taken",
                 "and so is a key at the ceiling itself", "alone or summed with earlier rows of its key",
                 "only an `int` subclass's own `__str__` or `__format__` no longer decides it",
                 "`ValueError: trials would be <T> on '<model>' on '<task>' at successes=<S>, too large for the "
                 "bound's floating-point arithmetic`", "`<path>: <message>: <row>`", "at most 4,300 digits (4.8 v1.1137)",
                 "`invalid counts: successes=a value of type int whose repr raised, trials=a value of type int whose "
                 "repr raised`", "`invalid counts: successes=-1, trials=2` keeps its words",
                 "`error: FILE: trials would be `", "exit 2 and nothing on stdout", "the stats file keeping its bytes",
                 "about `6.7 * 10**153` trials", "`model_routing.__all__` keeps its 93 names",
                 "tests/test_stats_trials_ceiling_v1_1161.py", "`from v1.1161 (row STCNT1)`",
                 "review iter-1155 must-fix 1 and nit 2", "review iter-1158 should-fix 1", "(row STCNT3, review "
                 "iter-1158 nit 5)", "(row STCNT2, review iter-1158 must-fix 1)", "review iter-1158 nit 4",
                 "review iter-1158 nit 1", "review iter-1158 nit 2"):
        assert text.count(item) >= 1, item
    assert len(str(BIG)) == 401
    with pytest.raises(ValueError) as info:
        Stats().add(TASK, MODEL, 1, BIG)
    template = str(info.value).replace(str(BIG), "<T>", 1).replace(repr(MODEL), "'<model>'", 1).replace(
        repr(TASK), "'<task>'", 1).replace("successes=1,", "successes=<S>,", 1)
    assert "`ValueError: " + template + "`" in text


def test_the_two_restated_items_gain_their_clauses():
    lines = _lines()
    [commands] = [x for x in lines if x.startswith("  - Commands: `main` prints a `ValueError` on one `error:` line on "
                                                   "stderr and exits 2 (10), so `plan --success 0.5000000009 ")]
    assert commands.count("the line names neither the task nor the model (row STCNT1), and from v1.1161 `Stats.load` "
                          "refuses that file's row, its line naming the file, the key and the row " + MARK +
                          ". The router, ") == 1
    [not_in] = [x for x in lines if x.startswith("  - Not in this version: `Stats.add` and `Stats.load` take a count "
                                                 "above `_MAX_TRIALS` ")]
    assert not_in.endswith("for a count of more digits than its limit (row STCNT1), both changed from v1.1161: `.add` "
                           "and `.load` refuse such a count at 1 or more successes naming the key, and `invalid "
                           "counts` shows its values by `_shown` " + MARK + ".")
    assert "\n".join(lines).count(MARK) == 3  # the two items and this block's Restated in place item


def test_the_changelog_holds_v1_1161_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1161_and_the_status_line_leads_with_it until v1.1162 (row STCNT2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1161_and_its_clause_comes_second_in_the_status_line until v1.1165 (row STTOK2),
    # whose clause made v1.1161's the line's last, and
    # test_the_changelog_holds_v1_1161_and_its_clause_ends_the_status_line until v1.1166 (row CALTOK1),
    # whose clause pushed v1.1161's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-44] == LINE
    assert line[-45].startswith("- v1.1160 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1161 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row STCNT2); v1.1161, " not in status and CLAUSE not in status  # from v1.1166 (row CALTOK1), whose clause pushed v1.1161's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row TASKTOK1)" not in status and "; v1.1156, " not in status  # from v1.1204 (row CL1)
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
