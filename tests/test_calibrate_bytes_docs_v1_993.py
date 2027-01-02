"""DESIGN 10 and 4.3 v1.993 (row DOC111, review iter-941 should-fix 1 and 2, nits 1 and 6): what holds from v1.990.

At v1.992 10 v1.602's last sentence said that without `--outcomes` the stats file, stdout and stderr are v1.601's
bytes, and 10 v1.723 unchanged's first clause that with no run line and no combination they are v1.722's, though from
v1.990 every stats file `calibrate` writes ends with `"results_sha256"` (4.3 v1.990). From v1.993 both say stdout and
stderr keep those bytes and the stats file does but for that list, and 4.3 v1.990's Stated limits says that a copy of
a merged results file is refused under any name, every empty results file too once one is merged, and that a
`calibrate` before v1.990 saves a v1.990 stats file without the record, after which each results file merged into it
before merges again with exit 0. No function, message or output changes.

From v1.994 (row CAL3) v1.994's CHANGELOG line follows v1.993's, its Status clause leads and its sub-bullets follow
v1.993's in 10's calibrate bullet, so the Status test says v1.993's clause comes second and the spec test reads
v1.994's first sub-bullet after v1.993's tests.
"""

import contextlib
import hashlib
import io
import json
from pathlib import Path

from model_routing import Stats, calibrate_from_results
from model_routing.cli import main
from test_calibrate_outcomes import PIN_ROWS, PIN_STATS, PIN_STDOUT

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")

TEN_602 = "  - v1.602 `calibrate ... [--outcomes FILE]` (row GATE1b): "
TEN_723 = "  - v1.723 unchanged: with no run line and no combination in the stats file, "
LIMITS = "  - Stated limits: the record names a file's bytes, not its rows, "
OLD_602 = "Without the option a row needs no `item` and the stats file, stdout and stderr are v1.601's bytes"
NEW_602 = 'Without the option a row needs no `item`, unless it carries `rerun` (4.3 v1.667), and stdout and stderr are v1.601\'s bytes, and so is the stats file but for the `"results_sha256"` list that ends it from v1.990 (4.3 v1.990), each on a run that exits 0 over a results file v1.601 read alike, since a later version reads a key more (`latency_ms`, 4.3 v1.626), refuses a row it merged (one with `rerun` and no `item`, 4.3 v1.667) or reads a file it could not (a gzip-compressed one, 8.2 v1.966), and from v1.990 a second run of a file the stats file records exits 2 (restated at v1.993, row DOC111)'
OLD_723 = ("with no run line and no combination in the stats file, the stats file, stdout and stderr are v1.722's bytes "
           "with or without `--workflows`, so every README transcript is unchanged;")
NEW_723 = 'with no run line and no combination in the stats file, stdout and stderr are v1.722\'s bytes with or without `--workflows`, and so is the stats file but for the `"results_sha256"` list that ends it from v1.990 (4.3 v1.990), each on a run that exits 0 over a results file v1.722 read alike, since a later version reads a key more (`latency_ms`, 4.3 v1.626), refuses a row it merged (one with `rerun` and no `item`, 4.3 v1.667) or reads a file it could not (a gzip-compressed one, 8.2 v1.966), and from v1.990 a second run of a file the stats file records exits 2 (restated at v1.993, row DOC111), so every README transcript is unchanged;'
ADDED = " From v1.993 also stated (row DOC111): the record names no path either, so a byte-identical copy of a merged results file is refused under any name, and once one empty results file is merged so is every other, since every empty file has the one sha256 of zero bytes, refused with v1.990's line though it holds no trial; and a `calibrate` before v1.990 run on a v1.990 stats file saves it without the record, since its `Stats.load` skips the key and its `.save` writes none, after which each results file whose digest the dropped list held merges again with exit 0, on its next run, where the file is unchanged and its rows still pass every check, counting its trials, or its runs (v1.723), a second time where it holds any, and recording its digest afresh, so the run after that is refused again."
# the sha256 of each line as v1.992 (a410b44) left it
V1_992_SHA = {
    TEN_602: "25f90cfbd517f6611a26eb4a4567350d6fa17aeb3306679c2d1931c665bb32a6",
    TEN_723: "5f421685342331f8ba973714affaf40775b610697f3eed1d80fc664af149619c",
    LIMITS: "2a6264c894e630536697aa59e29539ff8b4dc7fd19d68f816288615ccabd8468",
}
ROW_A = {"task": "t", "model": "v/a", "correct": True}
ROW_B = {"task": "t", "model": "v/a", "correct": False}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def section(start, stop):
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index(start):text.index(stop)]


def line_of(text, prefix):
    [line] = [x for x in text.split("\n") if x.startswith(prefix)]
    return line


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def calibrate(results, stats, *more):
    return run("calibrate", "--results", str(results), "--stats", str(stats), *more)


def with_record(text, *digests):
    raw = json.loads(text)
    raw["results_sha256"] = list(digests)
    return json.dumps(raw, indent=2) + "\n"


def saved_without_record(rows, path):
    calibrate_from_results(rows).save(path)
    return path.read_text(encoding="utf-8")


def refusal(results, stats):
    return (f"error: {results} is merged into {stats} already (results sha256 {digest(results.read_bytes())}), so "
            "calibrating it again would count its trials twice\n")


# --- the spec -------------------------------------------------------------------------------------------------------

def test_10_v1_602_s_last_sentence_says_what_holds_from_v1_990():
    line = line_of(section("## 10. ", "## 11. "), TEN_602)
    assert line.count(NEW_602) == 1 and line.endswith(NEW_602) and OLD_602 not in line
    assert digest(line.replace(NEW_602, OLD_602).encode("utf-8")) == V1_992_SHA[TEN_602]


def test_10_v1_723_unchanged_says_what_holds_from_v1_990():
    line = line_of(section("## 10. ", "## 11. "), TEN_723)
    assert line.count(NEW_723) == 1 and line.startswith("  - v1.723 unchanged: " + NEW_723) and OLD_723 not in line
    assert digest(line.replace(NEW_723, OLD_723).encode("utf-8")) == V1_992_SHA[TEN_723]


def test_4_3_v1_990_s_stated_limits_names_the_two_cases():
    four3 = section("### 4.3 ", "### 4.4 ")
    item = four3[four3.index("\n- v1.990 results files merged into a stats file (row CAL1, "):]
    line = line_of(item, LIMITS)
    assert line.count(ADDED) == 1 and line.endswith(ADDED)
    assert digest(line.replace(ADDED, "").encode("utf-8")) == V1_992_SHA[LIMITS]


def test_the_old_words_stand_only_in_v1_993_s_quote_of_them():
    ten = section("## 10. ", "## 11. ")
    for old in ("`the stats file, stdout and stderr are v1.601's bytes`",
                "`the stats file, stdout and stderr are v1.722's bytes`"):
        assert ten.count(old) == 1, old
        assert line_of(ten, "  - v1.993 bytes words (row DOC111, ").count(old) == 1, old
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count("(4.3 v1.990), each on a run that exits 0 over a results file v1.601 read alike") == 1
    assert text.count("(4.3 v1.990), each on a run that exits 0 over a results file v1.722 read alike") == 1
    assert text.count(" (restated at v1.993, row DOC111), so every README transcript is unchanged;") == 1
    assert text.count("From v1.993 also stated (row DOC111): ") == 1


def test_design_10_holds_v1_993_after_v1_990_under_calibrate():
    lines = section("## 10. ", "## 11. ").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.990 tests (tests/test_calibrate_once_v1_990.py): ")]
    heads = ["  - v1.993 bytes words (row DOC111, review iter-941 should-fix 1 and 2, nits 1 and 6; 10 v1.602 and "
             "v1.723, 4.3 v1.990): ", "  - v1.993 restated in place: ", "  - v1.993 unchanged: ",
             "  - v1.993 tests (tests/test_calibrate_bytes_docs_v1_993.py): "]
    for k, head in enumerate(heads):
        assert lines[at + 1 + k].startswith(head), head
    assert lines[at + 5].startswith("  - v1.994 same file (row CAL3, ")  # from v1.994, whose sub-bullets follow
    body = "\n".join(lines[at + 1:at + 5])
    for word in ("though from v1.990 every stats file it writes ends with `\"results_sha256\"` (4.3 v1.990)",
                 "and v1.990's earlier-words sub-bullet named neither",
                 "each marked restated at v1.993, row DOC111", "marked stated at v1.993",
                 "since a later version reads `latency_ms` (4.3 v1.626), refuses a `rerun` row with no "
                 "`item` (4.3 v1.667) or reads a gzip-compressed file (8.2 v1.966)",   # review iter-944
                 "each file whose digest the dropped list held merges again with exit 0",
                 "Every other word of the three lines keeps its v1.992 bytes.",
                 "v1.990's earlier-words sub-bullet keeps its bytes", "`model_routing.__all__`"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH)
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[at + 1:at + 5])


# --- what the sentences say -----------------------------------------------------------------------------------------

def test_without_outcomes_the_output_is_v1_601_s_and_the_stats_file_is_too_but_for_its_record(tmp_path):
    results, stats = write_jsonl(tmp_path / "results.jsonl", PIN_ROWS), tmp_path / "stats.json"
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and out == PIN_STDOUT.replace("<STATS>", str(stats))
    plain = saved_without_record(PIN_ROWS, tmp_path / "plain.json")
    assert plain == PIN_STATS   # v1.601's bytes, as a Stats with no record saves them
    assert stats.read_text(encoding="utf-8") == with_record(plain, digest(results.read_bytes()))
    assert list(json.loads(stats.read_text(encoding="utf-8")))[-1] == "results_sha256"


def test_with_no_run_line_and_no_combination_the_workflows_option_changes_no_byte(tmp_path):
    (tmp_path / "workflows.json").write_text(json.dumps({"workflows": [
        {"id": "review", "steps": ["draft", "check"], "bar": 0.5, "min_samples": 5}]}), encoding="utf-8")
    rows = [{"task": "draft", "model": "v/cheap", "correct": True}, {"task": "check", "model": "v/strong",
                                                                      "correct": False}]
    results = write_jsonl(tmp_path / "results.jsonl", rows)
    plain = calibrate(results, tmp_path / "a.json")
    given = calibrate(results, tmp_path / "b.json", "--workflows", str(tmp_path / "workflows.json"))
    assert plain[0] == given[0] == 0 and plain[2] == given[2] == ""
    assert given[1] == plain[1].replace("a.json", "b.json") and "\nworkflow  " not in given[1]
    a, b = (tmp_path / "a.json").read_text(encoding="utf-8"), (tmp_path / "b.json").read_text(encoding="utf-8")
    assert a == b == with_record(saved_without_record(rows, tmp_path / "plain.json"), digest(results.read_bytes()))
    assert list(json.loads(b)) == ["stats", "results_sha256"]


def test_a_byte_identical_copy_under_another_name_is_refused(tmp_path):
    results, stats = write_jsonl(tmp_path / "results.jsonl", [ROW_A]), tmp_path / "stats.json"
    assert calibrate(results, stats)[0] == 0
    copy = tmp_path / "elsewhere" / "copy.jsonl"
    copy.parent.mkdir()
    copy.write_bytes(results.read_bytes())
    before = stats.read_bytes()
    assert calibrate(copy, stats) == (2, "", refusal(copy, stats))
    assert stats.read_bytes() == before


def test_once_one_empty_results_file_is_merged_every_other_is_refused(tmp_path):
    first, second, stats = tmp_path / "first.jsonl", tmp_path / "second.jsonl", tmp_path / "stats.json"
    first.write_bytes(b"")
    second.write_bytes(b"")
    code, out, err = calibrate(first, stats)
    assert (code, err) == (0, "") and out.endswith(f"\nwrote {stats}\n")
    assert json.loads(stats.read_text(encoding="utf-8")) == {"stats": [], "results_sha256": [digest(b"")]}
    before = stats.read_bytes()
    assert calibrate(second, stats) == (2, "", refusal(second, stats))   # it holds no trial, yet the line says so
    assert stats.read_bytes() == before


def test_a_stats_file_saved_without_its_record_takes_a_file_merged_before_again(tmp_path):
    first = write_jsonl(tmp_path / "first.jsonl", [ROW_A])
    second = write_jsonl(tmp_path / "second.jsonl", [ROW_B])
    stats = tmp_path / "stats.json"
    assert calibrate(first, stats)[0] == 0
    assert Stats.load(stats).results_sha256() == (digest(first.read_bytes()),)
    # a calibrate before v1.990 merges the second file and saves the counts with no record: its load skips the key
    # and its save writes none, so the file holds the bytes v1.990's save writes for the same counts unrecorded
    merged = Stats.load(stats).merge(calibrate_from_results([ROW_B]))
    merged.save(tmp_path / "held.json")
    raw = json.loads((tmp_path / "held.json").read_text(encoding="utf-8"))
    del raw["results_sha256"]
    stats.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
    assert Stats.load(stats).results_sha256() == () and Stats.load(stats).get("t", "v/a") == (1, 2)
    code, out, err = calibrate(first, stats)   # merged before, so its trial now counts twice
    assert (code, err) == (0, "")
    held = Stats.load(stats)
    assert held.get("t", "v/a") == (2, 3) and held.results_sha256() == (digest(first.read_bytes()),)
    assert calibrate(second, stats)[0] == 0 and Stats.load(stats).get("t", "v/a") == (2, 4)


def test_a_latency_row_writes_a_key_v1_601_never_wrote(tmp_path):
    # the scope clause's first case: from 4.3 v1.626 `calibrate_from_results` reads a row's `latency_ms`, so the
    # stats file holds `latencies_ms` and is not v1.601's bytes with the record taken off either
    rows = [dict(ROW_A, latency_ms=12)]
    results, stats = write_jsonl(tmp_path / "results.jsonl", rows), tmp_path / "stats.json"
    assert calibrate(results, stats)[0] == 0
    raw = json.loads(stats.read_text(encoding="utf-8"))
    assert raw["stats"][0]["latencies_ms"] == [12.0] and list(raw)[-1] == "results_sha256"
    del raw["results_sha256"]
    plain = json.loads(saved_without_record(rows, tmp_path / "plain.json"))
    assert raw == plain and "latencies_ms" in plain["stats"][0]
    bare = json.loads(saved_without_record([ROW_A], tmp_path / "bare.json"))
    assert "latencies_ms" not in bare["stats"][0]   # the key a row without the time never gets


def test_a_rerun_row_without_an_item_is_refused_without_the_option(tmp_path):
    # the scope clause's second case, and v1.602's `unless it carries ``rerun``` (4.3 v1.667)
    results, stats = write_jsonl(tmp_path / "results.jsonl", [dict(ROW_A, rerun=0)]), tmp_path / "stats.json"
    code, out, err = calibrate(results, stats)
    assert (code, out) == (2, "")
    assert err == ("error: a row with 'rerun' needs a non-empty string 'item': "
                   + repr(dict(ROW_A, rerun=0)) + "\n")
    assert not stats.exists()


def test_the_run_after_a_dropped_record_s_second_merge_is_refused_again(tmp_path):
    # Stated limits' `the run after that is refused again`: the digest is recorded afresh by that merge
    results, stats = write_jsonl(tmp_path / "results.jsonl", [ROW_A]), tmp_path / "stats.json"
    assert calibrate(results, stats)[0] == 0
    raw = json.loads(stats.read_text(encoding="utf-8"))
    del raw["results_sha256"]
    stats.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")   # as a calibrate before v1.990 saves it
    assert calibrate(results, stats)[0] == 0 and Stats.load(stats).get("t", "v/a") == (2, 2)
    before = stats.read_bytes()
    assert calibrate(results, stats) == (2, "", refusal(results, stats))
    assert stats.read_bytes() == before


# --- the test files the row restates --------------------------------------------------------------------------------

def test_the_v1_601_test_is_renamed_and_both_docstrings_restated():
    outcomes = (ROOT / "tests" / "test_calibrate_outcomes.py").read_text(encoding="utf-8")
    old = "test_without_the_option_the_stats_file_and_output_are_v1_601_bytes"
    assert f"def {old}(" not in outcomes
    assert outcomes.count(f"    # named {old} until v1.993 (row DOC111), whose\n") == 1
    assert outcomes.count("\ndef test_without_the_option_the_output_is_v1_601_bytes_and_the_stats_file_too_but_for_"
                          "its_record(tmp_path, capsys):\n") == 1
    assert "The stats file and the output without the option are v1.601's bytes" not in outcomes
    assert outcomes.count("restated at\nv1.993, row DOC111, where it said the stats file and the output are v1.601's "
                          "bytes).\n") == 1
    workflows = (ROOT / "tests" / "test_calibrate_workflows.py").read_text(encoding="utf-8")
    assert "With no run line and no combination the output and the file keep v1.722's bytes." not in workflows
    assert workflows.count("With no run line and no combination the output keeps v1.722's bytes, and so does the "
                           "file but for\n") == 1


# --- the CHANGELOG and Status lines ---------------------------------------------------------------------------------

LINE = '- v1.993 (2026-12-16): docs and tests (4.3, 10, row DOC111, review iter-941 should-fix 1 and 2, nits 1 and 6, review iter-944 must-fix 1 and 2, should-fix 1). DESIGN 10 v1.602 and v1.723 say stdout and stderr keep v1.601\'s and v1.722\'s bytes and the stats file does but for the `"results_sha256"` list that ends it from v1.990, on a run that exits 0 over a results file that version read alike, and 4.3 v1.990\'s Stated limits names a copy under any name, every empty results file once one is merged, and the digests a `calibrate` before v1.990 drops. No function or output changes.'
CLAUSE = 'v1.993, docs and tests: DESIGN 10 v1.602 and v1.723 say the stats file `calibrate` writes keeps v1.601\'s and v1.722\'s bytes but for the `"results_sha256"` list that ends it from v1.990, on a run that exits 0 over a results file that version read alike, and 4.3 v1.990\'s Stated limits names a copy under another name and the digests a `calibrate` before v1.990 drops (row DOC111)'


def test_the_changelog_holds_v1_993_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_993_and_the_status_line_leads_with_it until v1.994 (row CAL3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_993_and_its_clause_comes_second_in_the_status_line until v1.997 (row CAL4a),
    # whose clause pushed v1.992's off, so v1.993's was the line's last, and
    # test_the_changelog_holds_v1_993_and_its_clause_ends_the_status_line until v1.998 (row SAME1), whose clause
    # pushed v1.993's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-212] == LINE
    assert changelog[-213].startswith("- v1.992 (2026-12-16): ")
    assert sum(x.startswith("- v1.993 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.993, " not in status and "(row DOC111)" not in status and CLAUSE not in status  # from v1.998
    assert "; v1.989, " not in status and "(row DOC108)" not in status  # from v1.994 (row CAL3)
    assert "; v1.988, " not in status and "(row REC14a)" not in status  # v1.993's clause pushed v1.988's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
