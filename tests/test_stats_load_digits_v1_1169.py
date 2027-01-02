"""DESIGN 4.3 v1.1169 (row PRTDIG1, review iter-1161 should-fix 1): `Stats.load` refuses a row after which its key holds
an integer `.save` would write whose `repr` raises `ValueError`, as one of more digits than the interpreter's limit for
integer string conversion does, naming the file, the count, the key and the row, where it took rows of one key summed
past the limit and a command that printed the count ended in the interpreter's words naming no key. Committed ahead
of the code (v1.1169 red commit).
"""

import contextlib
import inspect
import io
import json
import sys
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats, main
from model_routing import stats as stats_module
from model_routing.demo import run_demo

pytestmark = pytest.mark.skipif(not hasattr(sys, "get_int_max_str_digits"), reason="no digit limit before 3.10.7")

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "model_routing"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
NINES = 10 ** 4300 - 1  # 4,300 digits, the most the default limit converts, written apart from the code
T = 10 ** 4290  # trials that keep NINES tokens within 2**53 per token or side trial (4.3 v1.1164 and v1.1165)
TASK, MODEL = "faithfulness_judge", "anthropic/claude-haiku-5.5"
MARK = "(4.3 v1.1169; restated at v1.1169)"
W310 = "Exceeds the limit (4300) for integer string conversion; use sys.set_int_max_str_digits() to increase the limit"
CLAUSE = ("v1.1169, spec, code and tests: `Stats.load` refuses a row that leaves its key holding a count of more digits "
          "than the interpreter's limit, naming the file, the count, the key and the row, so `select` over rows of one "
          "key summed past it prints one `error:` line where it printed the interpreter's words alone (row PRTDIG1)")
LINE = ("- v1.1169 (2026-12-29): spec, code and tests (4.3, row PRTDIG1). `Stats.load` refuses a row that leaves its key "
        "holding a count of more digits than the interpreter's limit for integer string conversion, naming the file, the "
        "count, the key and the row, so `select` over rows of one key summed past the limit prints one `error:` line and "
        "nothing on stdout where it printed the interpreter's words alone.")


def interpreter_words(value):
    """The interpreter's own words for an int its limit does not convert, read from it, since they differ by version."""
    with pytest.raises(ValueError) as info:
        repr(value)
    return str(info.value)


def words(field, value, model=MODEL, task=TASK):
    """The block's Messages item, less the path and the row, written apart from the code."""
    return f"cannot load {field} on {model!r} on {task!r}: {interpreter_words(value)}"


def _row(trials=NINES, task=TASK, model=MODEL, **more):
    return {"task": task, "model": model, "successes": 0, "trials": trials, **more}


def _write(path, rows, **more):
    path.write_text(json.dumps({"stats": rows, **more}), encoding="utf-8")
    return path


def _refused(path, text):
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert type(info.value) is ValueError and str(info.value) == text
    assert info.value.__cause__ is None and info.value.__suppress_context__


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


# --- Stats.load ------------------------------------------------------------------------------------------------------

def test_two_rows_of_one_key_at_the_limit_are_refused_naming_the_file_trials_the_key_and_the_row(tmp_path):
    row = _row()
    path = _write(tmp_path / "stats.json", [row, row])
    _refused(path, f"{path}: {words('trials', 2 * NINES)}: {row!r}")
    if sys.version_info[:2] == (3, 10):
        assert interpreter_words(2 * NINES) == W310


def test_three_rows_are_refused_at_the_third_whose_sum_passes(tmp_path):
    third = _row(4 * 10 ** 4299 + 2)
    path = _write(tmp_path / "stats.json", [_row(4 * 10 ** 4299), _row(4 * 10 ** 4299 + 1), third])
    _refused(path, f"{path}: {words('trials', 12 * 10 ** 4299 + 3)}: {third!r}")
    two = _write(tmp_path / "two.json", [_row(4 * 10 ** 4299), _row(4 * 10 ** 4299 + 1)])
    assert Stats.load(two).get(TASK, MODEL) == (0, 8 * 10 ** 4299 + 1)  # 4,300 digits, within the limit


@pytest.mark.parametrize("field, more", [
    ("input_tokens", {"input_tokens": NINES, "output_tokens": 1, "token_trials": T}),
    ("output_tokens", {"input_tokens": 1, "output_tokens": NINES, "token_trials": T}),
    ("root_input_tokens", {"root_input_tokens": NINES, "root_output_tokens": 1, "leaf_input_tokens": 1,
                           "leaf_output_tokens": 1, "side_trials": T}),
    ("leaf_output_tokens", {"root_input_tokens": 1, "root_output_tokens": 1, "leaf_input_tokens": 1,
                            "leaf_output_tokens": NINES, "side_trials": T}),
], ids=["input", "output", "root-input", "leaf-output"])
def test_a_token_or_side_total_is_named_when_only_it_passes(tmp_path, field, more):
    assert NINES <= 2 ** 53 * T and len(str(2 * T)) < 4300
    row = _row(T, **more)
    path = _write(tmp_path / "stats.json", [row, row])
    _refused(path, f"{path}: {words(field, 2 * NINES)}: {row!r}")


def test_trials_is_named_ahead_of_a_token_total(tmp_path):
    row = _row(NINES, input_tokens=NINES, output_tokens=1, token_trials=NINES)
    path = _write(tmp_path / "stats.json", [row, row])
    _refused(path, f"{path}: {words('trials', 2 * NINES)}: {row!r}")


def test_such_a_row_is_refused_ahead_of_a_later_bad_row_and_the_file_s_other_lists(tmp_path):
    row = _row()
    path = _write(tmp_path / "stats.json", [row, row, {"task": TASK}], workflow_runs="no list",
                  results_sha256="no list", results_items="no list")
    _refused(path, f"{path}: {words('trials', 2 * NINES)}: {row!r}")


def test_a_row_add_refuses_keeps_its_words(tmp_path):
    row, bad = _row(), _row(2, model="a/y", **{"successes": 3})
    path = _write(tmp_path / "stats.json", [row, bad, row])
    with pytest.raises(ValueError) as info:
        Stats.load(path)
    assert str(info.value) == f"{path}: invalid counts: successes=3, trials=2: {bad!r}"


def test_rows_within_the_limit_load_as_at_v1_1168(tmp_path):
    path = _write(tmp_path / "stats.json", [_row(), _row(model="a/y"), _row(task="other")])
    stats = Stats.load(path)
    assert [counts for _, counts in stats.items()] == [(0, NINES)] * 3
    stats.save(tmp_path / "out.json")
    assert Stats.load(tmp_path / "out.json").items() == stats.items()


def test_a_lowered_limit_refuses_a_sum_it_passes(tmp_path):
    row = _row(10 ** 640 - 1)
    path = _write(tmp_path / "stats.json", [row, row])
    with _limit(640):
        text = f"{path}: {words('trials', 2 * (10 ** 640 - 1))}: {row!r}"
        assert "640" in text
        _refused(path, text)
    assert Stats.load(path).get(TASK, MODEL) == (0, 2 * (10 ** 640 - 1))  # under the default limit it loads


def test_add_merge_and_save_are_as_at_v1_1168(tmp_path):
    stats = Stats()
    stats.add(TASK, MODEL, 0, NINES)
    stats.add(TASK, MODEL, 0, NINES)
    one, other = Stats(), Stats()
    one.add(TASK, MODEL, 0, NINES)
    other.add(TASK, MODEL, 0, NINES)
    assert stats.get(TASK, MODEL) == one.merge(other).get(TASK, MODEL) == (0, 2 * NINES)
    with pytest.raises(ValueError) as info:
        stats.save(tmp_path / "stats.json")
    assert str(info.value) == words("trials", 2 * NINES).replace("cannot load ", "cannot save ", 1)
    assert list(tmp_path.iterdir()) == []


# --- the commands ----------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    folder = tmp_path_factory.mktemp("demo") / "demo"
    with contextlib.redirect_stdout(io.StringIO()):
        run_demo(folder)
    return folder


@pytest.mark.parametrize("extra", [[], ["--json"]], ids=["text", "json"])
def test_select_over_the_probe_s_file_prints_one_error_line_and_nothing_on_stdout(demo, tmp_path, extra):
    raw = json.loads((demo / "stats.json").read_text(encoding="utf-8"))
    first = raw["stats"][0]
    row = _row(task=first["task"], model=first["model"])
    path = tmp_path / "big.json"
    path.write_text(json.dumps({**raw, "stats": [row, row] + raw["stats"][1:]}), encoding="utf-8")
    before = path.read_bytes()
    code, out, err = _run(["select", first["task"], "--stats", str(path), "--registry", str(demo / "models.json"),
                           "--tasks", str(demo / "tasks.json")] + extra)
    text = words("trials", 2 * NINES, model=first["model"], task=first["task"])
    assert (code, out) == (2, "") and err == f"error: {path}: {text}: {row!r}\n"
    assert (first["task"], first["model"]) == ("demo_faithfulness_judge", "demo/atlas-max")
    assert path.read_bytes() == before


@pytest.mark.parametrize("present", [True, False], ids=["outcomes-present", "outcomes-absent"])
def test_calibrate_prints_load_s_line_and_keeps_the_files(tmp_path, present):
    row = _row()
    path = _write(tmp_path / "stats.json", [row, row])
    before = path.read_bytes()
    results = tmp_path / "results.jsonl"
    results.write_text(json.dumps({"task": "other", "model": "a/y", "item": "i1", "correct": True}) + "\n",
                       encoding="utf-8")
    outcomes = tmp_path / "outcomes.jsonl"
    if present:
        outcomes.write_text(json.dumps({"task": "old", "model": "a/z", "item": "i0", "correct": False}) + "\n",
                            encoding="utf-8")
    held = outcomes.read_bytes() if present else None
    names = sorted(p.name for p in tmp_path.iterdir())
    code, out, err = _run(["calibrate", "--results", str(results), "--stats", str(path), "--outcomes", str(outcomes)])
    assert (code, out) == (2, "") and err == f"error: {path}: {words('trials', 2 * NINES)}: {row!r}\n"
    assert path.read_bytes() == before and sorted(p.name for p in tmp_path.iterdir()) == names
    assert (outcomes.read_bytes() if present else outcomes.exists()) == (held if present else False)


# --- the code --------------------------------------------------------------------------------------------------------

def test_the_code():
    load = inspect.getsource(Stats.load)
    assert load.count('_unsaved({"stats": [stats._row(task, model_id)]}, (), "load")') == 1
    assert load.index("stats.add(task, model_id, successes, trials, **tokens)") < load.index('"load")')
    assert load.index('"load")') < load.index("except ValueError as exc:")
    assert "From v1.1169" in Stats.load.__doc__ and "(DESIGN 4.3 v1.1169)" in Stats.load.__doc__
    save = inspect.getsource(Stats.save)
    assert "self._row(task, model_id)" in save and '_unsaved(out, sorted(self._workflows), "save")' in save
    assert "DESIGN 4.3 v1.1169" in Stats._row.__doc__
    assert list(inspect.signature(stats_module._unsaved).parameters) == ["out", "combinations", "verb"]
    assert "DESIGN 4.3 v1.1169" in stats_module._unsaved.__doc__


def test_the_package_keeps_its_names_and_stays_under_the_readme_s_rounding():
    assert len(model_routing.__all__) == 93 and "_row" not in model_routing.__all__
    lines = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in PACKAGE.glob("*.py"))
    from test_provider_args_v1_1189 import ADDED_V1_1189  # v1.1189 (row PROV1): 44 lines, all providers.py
    from test_executor_count_index_v1_1190 import ADDED_V1_1190  # v1.1190 (row IDX1): 5 lines, all executor.py
    from test_pair_sum_index_v1_1191 import ADDED_V1_1191  # v1.1191 (row IDX2): 3 lines, all executor.py
    from test_model_id_v1_1193 import ADDED_V1_1193  # v1.1193 (row REG2): 20 lines, registry.py and router.py
    from test_exclude_padded_v1_1194 import ADDED_V1_1194  # v1.1194 (row EXCL2): 5 lines, all router.py
    from test_rate_limiter_key_v1_1195 import ADDED_V1_1195  # v1.1195 (row RL1): 4 lines, all budget.py
    from test_workflow_step_route_v1_1196 import ADDED_V1_1196  # v1.1196 (row WFSTEP1): 7 lines, all stats.py
    from test_promote_exclude_v1_1197 import ADDED_V1_1197  # v1.1197 (row PROMEX1): 2 lines, all cli.py
    from test_promote_combination_v1_1198 import ADDED_V1_1198  # v1.1198 (row PROMCOMB1): 5 lines, all cli.py
    from test_rate_limiter_model_v1_1199 import ADDED_V1_1199  # v1.1199 (row RL2): 5 lines, all budget.py
    from test_stats_model_keys_v1_1200 import ADDED_V1_1200  # v1.1200 (row STATSKEY1): 12 lines, all stats.py
    from test_session_route_v1_1201 import ADDED_V1_1201  # v1.1201 (row SESS4): 5 lines, all router.py
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert lines - ADDED_V1_1189 - ADDED_V1_1190 - ADDED_V1_1191 - ADDED_V1_1193 - ADDED_V1_1194 - ADDED_V1_1195 - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 < 15_500  # from v1.1189 (row PROV1), v1.1190 (row IDX1), v1.1191 (row IDX2), v1.1193 (row REG2), v1.1194 (row EXCL2), v1.1195 (row RL1), v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1169 rows of one key summed past the interpreter's "
                                                         "digit limit refused when loaded (row PRTDIG1, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1168s_and_v1_1170s_follows_it():
    # named test_the_block_ends_4_3_after_v1_1168s until v1.1170 (row WFOVF1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_stats_add_brief_v1_1168.py): ")
    assert lines[end].startswith("- v1.1170 a combination's mean cost computed exactly, ")  # from v1.1170 (row WFOVF1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - Commands", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_stats_load_digits_v1_1169.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x and x.isascii()


def test_the_block_states_the_probe_the_rule_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("At 787a40d2, by the slice's probe on 3.10", "printed 151 bytes on stdout and then `error: " + W310 + "`",
                 "with `--json` that line and nothing on stdout", "`Stats.load` took each file",
                 "The check is in `.load`, not where a count is printed (the row asks which and why)",
                 "so `.load` reads the limit when the file is read, as `.save` reads it when the file is written",
                 "inside the same `try`, so a row `.add` refuses keeps its words",
                 "so `trials` is named ahead of a token total and a token total ahead of a side total",
                 "`ValueError: <path>: cannot load <field> on '<model>' on '<task>': <the error>: <row>`",
                 "`<path>: cannot load trials on 'anthropic/claude-haiku-5.5' on 'faithfulness_judge': " + W310 + ": `",
                 "`error: FILE: cannot load trials on 'demo/atlas-max' on 'demo_faithfulness_judge': `",
                 "exit 2 and nothing on stdout, with `--json` too", "where v1.1168 printed `.save`'s line",
                 "`OverflowError: int too large to convert to float` from `workflow_candidates`", "(row WFOVF1)",
                 "`model_routing.__all__` keeps its 93 names", "`Stats._row`", "`from v1.1169 (row PRTDIG1)`",
                 "15,500 lines", "tests/test_stats_load_digits_v1_1169.py", "review iter-1161 should-fix 1"):
        assert text.count(item) >= 1, item


def test_the_four_restated_items_gain_their_clauses():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1163 a count past the interpreter's digit limit named ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    items = {x.split(":", 1)[0]: x for x in lines[at + 1:end]}
    assert ("`.load` and `.merge` take such counts as at v1.1162, changed from v1.1169: `.load` refuses a row that leaves "
            "its key holding one, naming the file and the row " + MARK + ". ") in items["  - Rule"]
    assert items["  - Commands"].endswith(
        "where v1.1162 printed the interpreter's words alone, changed from v1.1169: `.load` refuses that stats file "
        "naming the file and the row, so `calibrate` prints `.load`'s line, and `.save` names a key `calibrate` takes "
        "past the limit by the results it merges " + MARK + ".")
    assert items["  - Not in this version"].endswith(
        "(row PRTDIG1, review iter-1161 should-fix 1), changed from v1.1169: `Stats.load` refuses that file naming the "
        "file, the count, the key and the row, so the command prints one `error:` line and nothing on stdout " + MARK + ".")
    assert ("two `.load` rows of one key and a `.merge` summed past the limit, changed from v1.1169: two `.add` calls of "
            "one key for the two rows, which `.load` refuses " + MARK + "; ") in items["  - Tests (tests/test_stats_save_digits_v1_1163.py)"]
    assert "\n".join(lines).count(MARK) == 5  # the four items and this block's Restated in place item


def test_the_changelog_holds_v1_1169_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1169_and_the_status_line_leads_with_it until v1.1170 (row WFOVF1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1169_and_its_clause_comes_second_in_the_status_line until v1.1173 (row DELOVF3),
    # whose clause made v1.1169's the line's last, and
    # test_the_changelog_holds_v1_1169_and_its_clause_ends_the_status_line until v1.1174 (row DELOVF4),
    # whose clause pushed v1.1169's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-36] == LINE
    assert line[-37].startswith("- v1.1168 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1169 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row WFOVF1); v1.1169, " not in status and CLAUSE not in status  # from v1.1174 (row DELOVF4), whose clause pushed v1.1169's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row STTOK1)" not in status and "; v1.1164, " not in status  # from v1.1204 (row CL1)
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
