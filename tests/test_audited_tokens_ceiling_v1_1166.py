"""DESIGN 4.3 v1.1166 (row CALTOK1, review iter-1162 should-fix 1, 4.3 v1.1164's and v1.1165's Not in this version
items): `audited_results` refuses a record whose `input_tokens` and `output_tokens`, or whose four side totals, it copies
into the record's row when one is above `2**53`, at the record's place, so `select --window` and `drift` name the log's
file and line, where they printed `calibrate_from_results`' words and the row alone; `item_outcomes`' refusal of a row
above the ceiling, in `calibrate_from_results`' words, is stated and held here. Committed ahead of the code (v1.1166 red
commit).
"""

import contextlib
import inspect
import io
import json
from datetime import date
from pathlib import Path

import pytest

import model_routing
from model_routing import Stats, audited_results, item_outcomes, main
from model_routing import monitor
from test_report_record_values import BUDGET, attempt

ROOT_DIR = Path(__file__).resolve().parents[1]
DESIGN = ROOT_DIR / "DESIGN.md"
CHANGELOG = ROOT_DIR / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
C = 2 ** 53  # v1.1164's ceiling, written apart from the code
BIG = 10 ** 400
TODAY = date(2026, 12, 16)
WIDE = {"since": "2000-01-01T00:00:00+00:00", "until": "2100-01-01T00:00:00+00:00"}
SIDE_FIELDS = ["root_input_tokens", "root_output_tokens", "leaf_input_tokens", "leaf_output_tokens"]
FIELDS = ["input_tokens", "output_tokens"] + SIDE_FIELDS
SIDES = {"root_input_tokens": 10, "root_output_tokens": 5, "leaf_input_tokens": 10, "leaf_output_tokens": 5}
SHA = "0" * 64
TOKEN_WORDS = "token counts must be integers from 0 to 2**53: "  # v1.1164's
SIDE_WORDS = "side token counts must be integers from 0 to 2**53: "  # v1.1165's
MARK = "(4.3 v1.1166; restated at v1.1166)"
CLAUSE = ("v1.1166, spec, code and tests: `audited_results` refuses a record whose token counts or side totals it copies "
          "are above `2**53`, at its place, so `select --window` and `drift` name the log's file and line, and "
          "`item_outcomes`' refusal of a row above the ceiling is stated, where both refused in words no spec stated "
          "(row CALTOK1)")
LINE = ("- v1.1166 (2026-12-29): spec, code and tests (4.3, row CALTOK1). `audited_results` refuses a record whose token "
        "counts or side totals it copies into its row are above `2**53`, v1.1164's and v1.1165's ceiling, at its "
        "place, so `select --window` and "
        "`drift` print one `error:` line naming the log's file and line where they printed the row alone; "
        "`item_outcomes` refuses such a row in `calibrate_from_results`' words, now stated and tested.")


def words(place, call_id, field, count):
    """The block's Messages item for `audited_results`, written apart from the code."""
    return f"record {place} (call_id {call_id!r}): {field} must be at most 2**53, got {count!r}"


def records(**extra):
    """A budget record, c0's answer, then c1's answer, pair side totals and ``extra`` on it, at place 2."""
    return [BUDGET, attempt("c0"), attempt("c1", **dict(SIDES, **extra))]


AUDITS = {"c0": True, "c1": True}


def _refused(call, text):
    with pytest.raises(ValueError) as info:
        call()
    assert str(info.value) == text


def _no_dash(text):
    return not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, today=TODAY)
    return code, out.getvalue(), err.getvalue()


# --- audited_results ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("window", [{}, WIDE], ids=["all-time", "window"])
@pytest.mark.parametrize("field", FIELDS)
def test_a_record_above_the_ceiling_is_refused_at_its_place(field, window):
    for count in (C + 1, BIG):
        _refused(lambda: audited_results(records(**{field: count}), AUDITS, **window), words(2, "c1", field, count))


@pytest.mark.parametrize("field", FIELDS)
def test_a_record_at_the_ceiling_is_read(field):
    rows = audited_results(records(**{field: C}), AUDITS)
    assert [row["item"] for row in rows] == ["c0", "c1"]
    # by hand: the record's two token counts and four side totals are copied as given, the one at the ceiling too
    want = dict({"input_tokens": 10, "output_tokens": 5}, **SIDES)
    want[field] = C
    assert {key: rows[1][key] for key in FIELDS} == want


def test_every_count_at_the_ceiling_is_read():
    rows = audited_results(records(input_tokens=C, output_tokens=C, **dict.fromkeys(SIDE_FIELDS, C)), AUDITS)
    assert {key: rows[1][key] for key in FIELDS} == dict.fromkeys(FIELDS, C)


def test_a_count_past_the_digit_limit_is_shown_by_shown():
    huge = 10 ** 5000
    _refused(lambda: audited_results(records(input_tokens=huge), AUDITS),
             "record 2 (call_id 'c1'): input_tokens must be at most 2**53, got a value of type int whose repr raised")


def test_a_record_out_of_the_window_is_refused_too():
    recs = [BUDGET, attempt("c0", ts="2026-12-15T00:00:00Z"), attempt("c1", input_tokens=C + 1)]
    window = {"since": "2026-12-14T00:00:00+00:00", "until": "2026-12-16T00:00:00+00:00"}
    # by hand: c1's final record is at 2026-12-13, out of the window, so it gives no row, but it is checked
    _refused(lambda: audited_results(recs, AUDITS, **window), words(2, "c1", "input_tokens", C + 1))
    assert [row["item"] for row in audited_results(recs[:2], {"c0": True}, **window)] == ["c0"]


def test_a_record_whose_other_count_is_no_count_gives_a_row_without_them():
    [_, row] = audited_results([attempt("c0"), attempt("c1", input_tokens=C + 1, output_tokens=None)], AUDITS)
    assert "input_tokens" not in row and "output_tokens" not in row
    [_, row] = audited_results([attempt("c0"), attempt("c1", root_input_tokens=C + 1, root_output_tokens=5)], AUDITS)
    assert not any(key in row for key in SIDE_FIELDS) and row["input_tokens"] == 10


def test_an_unaudited_call_s_record_is_read_as_before():
    rows = audited_results(records(input_tokens=C + 1, root_input_tokens=BIG), {"c0": True})
    assert [row["item"] for row in rows] == ["c0"]


def test_an_invalid_record_above_the_ceiling_is_refused():
    recs = [attempt("c1", final=False, outcome="invalid", output_tokens=C + 1), attempt("c1", attempt=1)]
    _refused(lambda: audited_results(recs, {"c1": True}), words(0, "c1", "output_tokens", C + 1))


def test_the_order_of_the_checks():
    # input before output before the side totals, in _SIDE_TOTALS order
    _refused(lambda: audited_results(records(input_tokens=C + 1, output_tokens=C + 1), AUDITS),
             words(2, "c1", "input_tokens", C + 1))
    _refused(lambda: audited_results(records(output_tokens=C + 1, root_input_tokens=C + 1), AUDITS),
             words(2, "c1", "output_tokens", C + 1))
    _refused(lambda: audited_results(records(leaf_input_tokens=C + 1, root_output_tokens=C + 1), AUDITS),
             words(2, "c1", "root_output_tokens", C + 1))
    # the record's task check keeps its words
    _refused(lambda: audited_results(records(task="", input_tokens=C + 1), AUDITS),
             "call_id 'c1': task must be a non-empty string, got ''")
    # an earlier call's record is refused when it is reached, ahead of a later call with no final record
    recs = [BUDGET, attempt("c1", input_tokens=C + 1), attempt("c2", final=False)]
    _refused(lambda: audited_results(recs, {"c1": True, "c2": True}), words(1, "c1", "input_tokens", C + 1))
    # v1.988's check of every record comes first
    bare = {k: v for k, v in attempt("x0").items() if k != "outcome"}
    _refused(lambda: audited_results([attempt("c1", input_tokens=C + 1), bare], {"c1": True}),
             "record 1 (call_id 'x0'): outcome is missing, so it is no attempt record")


# --- the commands ---------------------------------------------------------------------------------------------------

def _files(tmp_path, recs, audits):
    log = tmp_path / "calls.jsonl"
    log.write_text("".join(json.dumps(rec) + "\n" for rec in recs), encoding="utf-8")
    path = tmp_path / "audits.jsonl"
    path.write_text("".join(json.dumps({"call_id": k, "correct": v}) + "\n" for k, v in audits.items()),
                    encoding="utf-8")
    return log, path


def _commands(tmp_path, log, audits):
    stats = tmp_path / "stats.json"
    Stats().save(stats)
    base = ["--log", str(log), "--audits", str(audits)]
    return {"select-window": ["select", "faithfulness_judge", "--window", "30d"] + base,
            "drift": ["drift"] + base, "drift-json": ["drift", "--json"] + base,
            "drift-stats": ["drift", "--stats", str(stats)] + base}


@pytest.mark.parametrize("command", ["select-window", "drift", "drift-json", "drift-stats"])
@pytest.mark.parametrize("field", ["input_tokens", "root_input_tokens"])
def test_the_commands_name_the_file_and_the_line(tmp_path, command, field):
    log, audits = _files(tmp_path, [attempt("c0"), attempt("c1", **dict(SIDES, **{field: C + 1}))], AUDITS)
    argv = _commands(tmp_path, log, audits)[command]
    assert _run(argv) == (2, "", f"error: {log}:2: {words(1, 'c1', field, C + 1)}\n")


@pytest.mark.parametrize("command", ["select-window", "drift-stats"])
def test_the_commands_refuse_a_record_out_of_the_window_too(tmp_path, command):
    # review iter-1164 should-fix 1: v1.1165 calibrated the window's rows alone for both, so took this log
    log, audits = _files(tmp_path, [attempt("c0", ts="2026-12-15T00:00:00Z"),
                                    attempt("c1", ts="2026-10-01T00:00:00Z", input_tokens=C + 1)], AUDITS)
    argv = _commands(tmp_path, log, audits)[command]
    # by hand: both read a 30-day window (select's --window 30d, drift's default), and TODAY is 2026-12-16, so the
    # window starts 2026-11-17 and c1's final record is before it
    assert _run(argv) == (2, "", f"error: {log}:2: {words(1, 'c1', 'input_tokens', C + 1)}\n")


def test_a_second_log_s_line_is_named(tmp_path):
    log, audits = _files(tmp_path, [attempt("c0"), attempt("c1")], dict(AUDITS, x1=False))
    bad = tmp_path / "bad.jsonl"
    bad.write_text(json.dumps(attempt("x0")) + "\n" + json.dumps(attempt("x1", **dict(SIDES, leaf_output_tokens=BIG)))
                   + "\n", encoding="utf-8")
    for argv in (["select", "faithfulness_judge", "--window", "30d"], ["drift"]):
        argv = argv + ["--log", str(log), "--log", str(bad), "--audits", str(audits)]
        # by hand: calls.jsonl's two records come first, then bad.jsonl's x0 at place 2 and x1 at place 3, its line 2
        assert _run(argv) == (2, "", f"error: {bad}:2: {words(3, 'x1', 'leaf_output_tokens', BIG)}\n")


def test_at_the_ceiling_the_commands_read_as_at_10_tokens(tmp_path):
    outs = []
    for n in (10, C):
        recs = [attempt(f"c{i}", task="faithfulness_judge", model="anthropic/claude-haiku-5.5", family="anthropic",
                        input_tokens=n, **dict.fromkeys(SIDE_FIELDS, n)) for i in range(3)]
        folder = tmp_path / str(n)
        folder.mkdir()
        log, audits = _files(folder, recs, {f"c{i}": True for i in range(3)})
        code, out, err = _run(["select", "faithfulness_judge", "--window", "30d", "--log", str(log), "--audits",
                               str(audits)])
        outs.append((code, err.split("\n")[0]))
        code, out, err = _run(["drift", "--log", str(log), "--audits", str(audits)])
        assert (code, err) == (0, "") and "faithfulness_judge" in out
    assert outs[0] == outs[1] == (3, "error: no model clears the bar 0.85 for task 'faithfulness_judge'")


# --- item_outcomes --------------------------------------------------------------------------------------------------

ROW = {"task": "t", "model": "a/m", "item": "i0", "correct": True}


@pytest.mark.parametrize("count", [C + 1, BIG])
def test_item_outcomes_refuses_a_row_above_the_ceiling_in_calibrate_s_words(count):
    for field in ("input_tokens", "output_tokens"):
        row = dict(ROW, input_tokens=1, output_tokens=1)
        row[field] = count
        _refused(lambda: item_outcomes([dict(ROW), row], dataset_sha256=SHA), TOKEN_WORDS + repr(row))
    for field in SIDE_FIELDS:
        row = dict(ROW, **dict(SIDES, **{field: count}))
        _refused(lambda: item_outcomes([dict(ROW), row], dataset_sha256=SHA), SIDE_WORDS + repr(row))


def test_item_outcomes_takes_a_row_at_the_ceiling():
    rows = [dict(ROW, input_tokens=C, output_tokens=C), dict(ROW, item="i1", **dict.fromkeys(SIDE_FIELDS, C))]
    assert item_outcomes(rows, dataset_sha256=SHA) == [
        {"task": "t", "slice": None, "route": "a/m", "item": item, "correct": True, "dataset_sha256": SHA}
        for item in ("i0", "i1")]


def test_item_outcomes_makes_its_v1_1095_check_first():
    row = dict(ROW, model="", input_tokens=C + 1, output_tokens=1)
    _refused(lambda: item_outcomes([row], dataset_sha256=SHA), f"an outcome row needs a non-empty string 'model': {row!r}")


def test_calibrate_with_outcomes_makes_no_outcomes_file(tmp_path):
    rows = [dict(ROW, task="faithfulness_judge"), dict(ROW, task="faithfulness_judge", item="i1", input_tokens=C + 1,
                                                       output_tokens=1)]
    results = tmp_path / "results.jsonl"
    results.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="ascii")
    outcomes, stats = tmp_path / "outcomes.jsonl", tmp_path / "stats.json"
    code, out, err = _run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)])
    assert (code, out, err) == (2, "", "error: " + TOKEN_WORDS + repr(rows[1]) + "\n")
    assert not outcomes.exists() and not stats.exists()


# --- the code -------------------------------------------------------------------------------------------------------

def test_the_code_checks_the_ceiling():
    row = inspect.getsource(monitor._audited_row)
    assert row.count("_check_ceiling(") == 2 and "DESIGN 4.3 v1.1166" in row
    assert row.index("is_slice_name(") < row.index('out["cost_usd"] = _audited_procedure(') < row.index(
        "_check_ceiling(")
    check = inspect.getsource(monitor._check_ceiling)
    assert "_MAX_TOKENS" in check and "operator.index(" in check
    assert "DESIGN 4.3 v1.1166" in monitor._audited_row.__doc__
    doc = " ".join(audited_results.__doc__.split())
    assert ("From v1.1166 (row CALTOK1) a record whose token counts or side totals it copies into its row is refused "
            "at its place when one is above ``2**53`` (DESIGN 4.3 v1.1166).") in doc
    assert "DESIGN 4.3 v1.1166" in item_outcomes.__doc__


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "_MAX_TOKENS" not in model_routing.__all__


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1166 a monitor log's record and an outcome row within "
                                                         "`2**53` (row CALTOK1, ")]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1165s_and_v1_1168s_follows_it():
    # named test_the_block_ends_4_3_after_v1_1165s until v1.1168 (row BRFST1), whose block follows it
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_stats_side_ceiling_v1_1165.py): ")
    assert lines[end].startswith("- v1.1168 the briefed copy's input totals set by a `Stats` method "
                                 "(row BRFST1, ")  # from v1.1168 (row BRFST1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.3 Quality statistics (`stats.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Order", "  - Messages", "  - Commands", "  - No major version", "  - Not in this version",
        "  - Unchanged", "  - Restated in place", "  - Code", "  - Tests (tests/test_audited_tokens_ceiling_v1_1166.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x and x.isascii()


def test_the_block_states_the_probe_the_rule_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for item in ("`model-routing select <task> --window 30d --log FILE --audits AUDITS`",
                 "`model-routing drift --log FILE --audits AUDITS`", "holds `input_tokens` of `2**53 + 1`",
                 "`error: token counts must be integers from 0 to 2**53: `",
                 "`error: side token counts must be integers from 0 to 2**53: `",
                 "names the call ID as its `item` but neither the log's file nor its line", "exited 3, `no model clears "
                 "the bar`, as over three records of 10 tokens", "counted from 0 as v1.988's refusal counts it",
                 "(the row asks which and why)", "only `audited_results` holds the record's place",
                 "in the window or out of it", "`2**53` itself is kept", "`item_outcomes` is unchanged",
                 "`ValueError: record <place> (call_id '<id>'): <field> must be at most 2**53, got <count>`",
                 "`record 1 (call_id 'c1'): input_tokens must be at most 2**53, got 9007199254740993`",
                 "`error: FILE:2: record 1 (call_id 'c1'): input_tokens must be at most 2**53, got 9007199254740993`",
                 "exit 2 and nothing on stdout", "OUTCOMES not made", "in `_SIDE_TOTALS` order",
                 "keeps v1.1095's words", "(row COMPTOK1)", "`select --window` and `drift --stats FILE` over a log",
                 "(review iter-1164 should-fix 1)", "by `select --window` and `drift --stats` through `main` too", "(`_check_summed`, 8.3 v1.934)",
                 "model_routing/evaluate.py's calibration stats add counts and `escalated` alone, no token total",
                 "model_routing/delegation_eval.py's `_calibrate`", "so none of their calls is refused",
                 "`model_routing.__all__` keeps its 93 names", "`from v1.1166 (row CALTOK1)`", "`_check_ceiling`",
                 "`operator.index`", "tests/test_audited_tokens_ceiling_v1_1166.py", MARK):
        assert text.count(item) >= 1, item


def test_the_restated_items_gain_their_clauses():
    lines = _lines()
    [one] = [x for x in lines if x.startswith("  - Not in this version: a pair key's side totals (`root_input_tokens` "
                                              "and the rest over `side_trials`, 4.3 v1.671) take no ceiling, ")]
    assert one.endswith("(row CALTOK1, review iter-1162 should-fix 1), changed from v1.1166: `audited_results` refuses a "
                        "record above the ceiling at its place, so the two commands name the log's file and line, and "
                        "`item_outcomes`' words are stated and tested " + MARK + ".")
    [two] = [x for x in lines if x.startswith("  - Not in this version: `select --window` and `drift` over a monitor "
                                              "log's records, through `audited_results`, ")]
    assert two.count("as they refuse a token total from v1.1164 (row CALTOK1), changed from v1.1166 as 4.3 v1.1164's "
                     "item says " + MARK + "; and `brief_tokens`") == 1
    assert "\n".join(lines).count(MARK) == 3  # the two items and this block's Restated in place item


def test_the_changelog_holds_v1_1166_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1166_and_the_status_line_leads_with_it until v1.1167 (row DELOVF1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1166_and_its_clause_comes_second_in_the_status_line until v1.1170 (row WFOVF1),
    # whose clause made v1.1166's the line's last, and
    # test_the_changelog_holds_v1_1166_and_its_clause_ends_the_status_line until v1.1171 (row PROCOVF1),
    # whose clause pushed v1.1166's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-39] == LINE
    assert line[-40].startswith("- v1.1165 (2026-12-29): ")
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
    assert sum(x.startswith("- v1.1166 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row DELOVF1); v1.1166, " not in status and CLAUSE not in status  # from v1.1171 (row PROCOVF1), whose clause pushed v1.1166's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row STCNT1)" not in status and "; v1.1161, " not in status  # from v1.1204 (row CL1)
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
