"""DESIGN 10 v1.1037 (row OPP3, review iter-998 should-fix 3, SCOUT iter 1000): the savings note.

To v1.1036 the text form of `report --opportunities --target-cost-per-call USD` ended with its table, so its
`saving_per_day_usd` column read as a net saving. From v1.1037, when the table has a row, the text form ends with
an empty line and one line saying each saving is before build cost. The table's lines, the JSON form, a table with
no row and every run without the option keep their v1.1036 bytes, pinned here by sha256 of the stdout of
`model_routing.cli.main(argv)` at a6d99766 (v1.1036) for the argv and log the test that checks the digest builds,
called as `run` calls it in tests/test_opportunities.py, or with `today=date(2026, 11, 25)` for a run with
`--stats`, as in tests/test_opportunities_route.py. The three `route_` digests' files are the ones that file's
`files` writes; every other digest's log is built here, by `logs` or by its test, with
tests/test_opportunities.py's `write_log`, of that file's `LOG` or, for `no_row_target_text`, of one shadow
record made by its `rec`, and `logs` also writes the audits file of `audits_target_text`. From v1.1046 (row
OPP3a, review iter-1002 should-fix 1 and nit 3) a run with a target of 0 and a row is tested too, by its lines
and with no digest, and NOTE is checked against `model_routing.cli._SAVING_NOTE`.
"""

import hashlib
import json
from pathlib import Path

import model_routing
import model_routing.cli
import test_opportunities as v1_645
import test_opportunities_route as v1_646

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
NOTE = ('saving_per_day_usd is before build cost: nothing is set against what training, hosting or building '
        'a route at the target costs')
# v1.1036's stdout of each run, by sha256: the table alone where the run has a target
V1_1036 = {
    "plain_text": "e997d61062a691f29463573a8ea6ce76e4b92840b5ba8365524ef12d7694b16d",
    "plain_json": "c21900b505d2cb3c7f946050687d6a85da191b2df3dd312f2af7c455c590ed57",
    "target_text": "4c6b5a11679f812cb79810e284c1ca059a3fcb262385361bf1d1dee99eba847d",
    "target_json": "8559f5fa50f7f9696c0c61119435184d6c954745cf7b8da90c735ac6f81607ee",
    "audits_target_text": "66f1021b781d310b4e7f8c31bd13de0bf9acfc9a986609255576b30b7b9a668e",
    "no_row_target_text": "cb97f61995ae0b2e3f9980c9f4573203fe705ee74d942aa7de537c71818194a5",
    "route_target_text": "96bddf3b39f8719dcdd773300cbffbe40edbbe322bfb2b20e85d289470fd4dd4",
    "route_target_json": "5e479bcb67194326fc7ef44aea0f912cf487578e04ac4761532ca473982c230a",
    "route_plain_text": "03b9622f631a4362482ee533ef85aa756df61c3400660e05ffaeb62fe045352b",
}


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def logs(tmp_path):
    log = v1_645.write_log(tmp_path, v1_645.LOG)
    audits = tmp_path / "audits.jsonl"
    audits.write_text("".join(json.dumps({"call_id": c, "correct": v}) + "\n"
                              for c, v in [("e1", True), ("e2", False), ("e3", True)]), encoding="utf-8")
    base = ["report", "--log", log, "--opportunities"]
    target = ["--target-cost-per-call", "0.001"]
    return {"plain_text": base, "plain_json": base + ["--json"], "target_text": base + target,
            "target_json": base + target + ["--json"],
            "audits_target_text": base + ["--audits", str(audits)] + target}


def split_note(out):
    """The table and what follows it: v1.1037 adds an empty line and the note after the table's last row."""
    tail = "\n\n" + NOTE + "\n"
    assert out.endswith(tail) and out.count(NOTE) == 1
    return out[:-len(tail)] + "\n"


# --- the text form with a target ---------------------------------------------------------------------------------

def test_the_text_form_with_a_target_ends_with_an_empty_line_and_the_note(tmp_path):
    for name in ("target_text", "audits_target_text"):
        code, out, err = v1_645.run(logs(tmp_path)[name])
        assert (code, err) == (0, "")
        table = split_note(out)
        assert sha(table) == V1_1036[name]   # the table's lines keep their v1.1036 bytes
        lines = out.rstrip("\n").split("\n")
        assert lines[-2:] == ["", NOTE] and lines[-3].startswith("classify ")   # after the last row
        assert lines[0].split()[-1] == "saving_per_day_usd"


def test_the_text_form_with_stats_ends_with_the_note_after_items_to_admit(tmp_path):
    p = v1_646.files(tmp_path)
    code, out, err = v1_646.run(v1_646.argv(p, "--audits", p["audits"], "--target-cost-per-call", "0.001"))
    assert (code, err) == (0, "")
    assert sha(split_note(out)) == V1_1036["route_target_text"]
    header = out.split("\n")[0].split()
    assert header[-2:] == ["saving_per_day_usd", "items_to_admit"]


def test_a_target_of_0_with_a_row_ends_with_the_note(tmp_path):
    # from v1.1046 (row OPP3a, review iter-1002 should-fix 1): 0 is a target the option accepts, so a code that
    # tests the target's truth (`if target and rows:`) prints no note here and fails
    log = v1_645.write_log(tmp_path, v1_645.LOG)
    code, out, err = v1_645.run(["report", "--log", log, "--opportunities", "--target-cost-per-call", "0"])
    assert (code, err) == (0, "")
    table = split_note(out).rstrip("\n").split("\n")
    assert table[0].split()[-2:] == ["target_cost_per_call_usd", "saving_per_day_usd"]
    assert [row.split()[0] for row in table[2:]] == ["summarize", "classify", "extract"]
    assert all(row.split()[-2] == "0.000000" for row in table[2:])
    lines = out.rstrip("\n").split("\n")
    assert lines[-2:] == ["", NOTE] and lines[-3].startswith("extract ")


def test_the_note_names_the_column_and_the_three_costs():
    assert NOTE.startswith("saving_per_day_usd is before build cost: ")
    assert "training, hosting or building" in NOTE and NOTE.isascii() and "\n" not in NOTE
    assert not any(d in NOTE for d in NO_DASH)
    # from v1.1046 (row OPP3a, review iter-1002 nit 3): NOTE is the package's note, not this file's literal alone
    assert model_routing.cli._SAVING_NOTE == NOTE


# --- the forms left as they were ---------------------------------------------------------------------------------

def test_the_json_form_with_a_target_keeps_its_v1_1036_bytes(tmp_path):
    code, out, err = v1_645.run(logs(tmp_path)["target_json"])
    assert (code, err) == (0, "") and sha(out) == V1_1036["target_json"] and NOTE not in out
    assert json.loads(out) == model_routing.opportunities(v1_645.LOG, target_cost_per_call=0.001)
    p = v1_646.files(tmp_path)
    code, out, err = v1_646.run(v1_646.argv(p, "--audits", p["audits"], "--target-cost-per-call", "0.001", "--json"))
    assert (code, err) == (0, "") and sha(out) == V1_1036["route_target_json"]


def test_both_forms_without_a_target_keep_their_v1_1036_bytes(tmp_path):
    runs = logs(tmp_path)
    for name in ("plain_text", "plain_json"):
        code, out, err = v1_645.run(runs[name])
        assert (code, err) == (0, "") and sha(out) == V1_1036[name] and NOTE not in out
    (tmp_path / "route").mkdir()
    p = v1_646.files(tmp_path / "route")
    code, out, err = v1_646.run(v1_646.argv(p))
    assert (code, err) == (0, "") and sha(out) == V1_1036["route_plain_text"]


def test_a_table_with_no_row_gets_no_note(tmp_path):
    log = v1_645.write_log(tmp_path, [v1_645.rec("w1", "t", 0, True, "ok", "x/big", 0.3, "2026-11-04T00:00:00Z",
                                                 shadow=True)])
    code, out, err = v1_645.run(["report", "--log", log, "--opportunities", "--target-cost-per-call", "0"])
    assert (code, err) == (0, "") and sha(out) == V1_1036["no_row_target_text"] and NOTE not in out
    assert out.count("\n") == 2   # the header and its rule alone, as v1.645 prints them


def test_the_note_has_one_place_in_the_package():
    package = ROOT / "model_routing"
    hits = [p.name for p in sorted(package.glob("*.py")) if NOTE[:60] in p.read_text(encoding="utf-8")]
    assert hits == ["cli.py"]
    cli = (package / "cli.py").read_text(encoding="utf-8")
    assert cli.count("_SAVING_NOTE") == 2   # the constant and its one print


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

TEN = ('  - v1.1037 the savings note (row OPP3, review iter-998 should-fix 3, SCOUT iter 1000; 10 v1.645 '
       'and v1.646, 8.3 v1.645, 5.2 v1.1034 and v1.1035): to v1.1036 the text form of `report '
       '--opportunities --target-cost-per-call USD` ended with its table, whose `saving_per_day_usd` '
       "column, the last or with `--stats` the one before `items_to_admit`, gave each task's daily saving "
       'with no word that nothing is set against what building the route costs, so a gross saving read as a '
       "net one; the caveat was in 8.3 v1.645's Hypothetical sub-bullet, `report --help`, `opportunities`' "
       "docstring and, from v1.1035, README's sentence, none of them the output a team acts on. From "
       'v1.1037, when the table has a row, the text form prints after its last row an empty line and then '
       '`saving_per_day_usd is before build cost: nothing is set against what training, hosting or building '
       "a route at the target costs`, the last line of stdout. `before build cost` is README's v1.1035 "
       "words and the three costs are 8.3 v1.645's; the line names the column it qualifies, so it holds "
       'with `--stats` too. '
       # from v1.1046 (row OPP3a, review iter-1002 nits 1 and 2): the sentence on the empty line, restated in place
       "The empty line sets it off from the rows, and each of the table's lines keeps its bytes; the table's lines are "
       'those of stdout up to its first empty line, or all of them when it has none, so a reader that takes the rows by'
       ' position, from the third line on, stops at that empty line (restated at v1.1046, row OPP3a, review iter-1002 '
       "nits 1 and 2, where this sentence also likened the empty line to `demo`'s, though `demo` puts one before each "
       'block after its first, and did not say where the table ends). '
       'A table with no row, the header alone of a log with no '
       'routed record (v1.645, review iter-499 nit 1), gets no line, since it gives no saving to read. The '
       "JSON form keeps its bytes: `--json` prints `opportunities`' rows, a list of objects a script reads "
       'by key and equal to the rows the Python API returns, so a key in each row would repeat one constant '
       "in every row and make the command's rows differ from the API's, and an object around the list would "
       'break each caller that reads a list; its reader has the caveat in `report --help` and the '
       'docstring. Unchanged: without `--target-cost-per-call` both forms; the price warnings `--stats` '
       'prints on stderr; the exit codes; `report --help`, `opportunities` and `model_routing.__all__`; '
       'every README transcript and evidence file, none of which runs `report --opportunities`. Code: '
       '`_report_opportunities` (model_routing/cli.py) prints `_SAVING_NOTE` after the table when the '
       'target is given and a row is printed. Tests (tests/test_opportunities_note_v1_1037.py): the text '
       'form with a target, alone, with `--audits` and with `--stats`, its table at its v1.1036 bytes by '
       'sha256, then the empty line and the note, last; the JSON form with a target, and both forms without '
       "one, at their v1.1036 bytes by sha256; a table with no row; the note's one place in model_routing/; "
       "and the spec, CHANGELOG and Status lines. From v1.1037 tests/test_opportunities_route.py's `body` "
       "reads the table's lines alone, and tests/test_report_delegation.py's v1.688 digest of the run with "
       'a target is of its output less the empty line and the note.'
       # from v1.1046 (row OPP3a, review iter-1002 should-fix 1 and 2 and nit 3): the item's last sentences
       ' The note follows any target the option accepts, 0 included, since the code asks whether a target was given and'
       ' not whether it is nonzero. Tests: tests/test_opportunities_note_v1_1037.py runs `--target-cost-per-call 0` on '
       "a log with a row, its last two lines the empty line and the note, so a code that tests the target's truth fails"
       " it, and checks its note against `model_routing.cli._SAVING_NOTE`; tests/test_opportunities_route.py's run of "
       '`--stats` with a target of 0 on a log with no routed record finds two lines, the header and its rule, so a note'
       ' printed there fails it; tests/test_opportunities_note_v1_1046.py pins these words, the CHANGELOG line and the '
       'Status line (sentences added at v1.1046, row OPP3a, review iter-1002 should-fix 1 and 2 and nit 3).')
FIVE = ("- v1.1037 the savings note in the output (row OPP3; 5.2 v1.1034 and v1.1035, 10 v1.1037): v1.1034's "
        "item says `the command's text and JSON output carry no such note`, and v1.1035's that `the "
        "command's output` is unchanged; both hold to v1.1036. From v1.1037 the text form of `report "
        '--opportunities --target-cost-per-call USD` ends, when its table has a row, with a line saying each '
        'saving is before build cost (10 v1.1037), and the JSON form still carries no note. No README '
        'change, so `## Running it in production` keeps its 29,998 bytes.')
LINE = ('- v1.1037 (2026-12-18): spec, code and tests (10, row OPP3, review iter-998 should-fix 3, SCOUT '
        'iter 1000). When `report --opportunities --target-cost-per-call USD` prints a table with a row, its '
        'text form ends with an empty line and `saving_per_day_usd is before build cost: nothing is set '
        'against what training, hosting or building a route at the target costs`, where v1.1036 ended with '
        'the table. The JSON form, a table with no row and every run without the option keep their bytes; no '
        'README transcript changes.')
CLAUSE = ('v1.1037, spec, code and tests: `report --opportunities --target-cost-per-call` ends a table with a '
          'row with a line saying each saving is before build cost, where v1.1036 ended with the table (row '
          'OPP3)')


def test_the_10_sub_bullet_follows_v1_646_s():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x == TEN]
    assert lines[at - 1].startswith("  - v1.646 `report --log PATH --opportunities --stats PATH ")
    assert lines[at + 1].startswith("  - v1.689 `report --log PATH --delegation ")
    ten = "\n".join(lines[lines.index("## 10. CLI (`model-routing`, entry point `model_routing.cli:main(argv=None, "
                                     "*, today=None) -> int`)"):])
    assert ten.index(TEN) < ten.index("## 11. ")
    assert NOTE in TEN and TEN.isascii() and not any(d in TEN for d in NO_DASH) and len(TEN.encode("utf-8")) <= 6000


def test_the_5_2_item_follows_v1_1035_s_and_keeps_v1_1034_s_words_as_history():
    design = DESIGN.read_text(encoding="utf-8")
    lines = design.split("\n")
    [at] = [i for i, x in enumerate(lines) if x == FIVE]
    assert lines[at - 1].startswith("- v1.1035 README savings caveat restored (row DOC116, ")
    assert lines[at + 1].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 2].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    five2 = design[design.index("### 5.2 "):design.index("### 5.3 ")]
    assert FIVE in five2
    # v1.1034's words stay as they were, and v1.1037's item says they hold to v1.1036
    assert five2.count("the command's text and JSON output carry no such note") == 2
    assert "both hold to v1.1036" in FIVE and FIVE.isascii() and not any(d in FIVE for d in NO_DASH)


def test_the_changelog_holds_v1_1037_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1037_and_the_status_line_leads_with_it until v1.1038 (row CAL6d),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1037_and_its_clause_comes_second_in_the_status_line until v1.1042 (row ARGS3a),
    # whose clause pushed v1.1037's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-168] == LINE
    assert changelog[-169].startswith("- v1.1036 (2026-12-18): ")
    assert changelog[-167].startswith("- v1.1038 (2026-12-18): ")  # from v1.1038 (row CAL6d)
    assert sum(x.startswith("- v1.1037 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1037, " not in status and "(row OPP3)" not in status  # from v1.1042 (row ARGS3a)
    assert "; v1.1033, " not in status and "(row DOC113)" not in status  # from v1.1038 (row CAL6d)
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert "; v1.1032, " not in status and "(row DOC114)" not in status
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
