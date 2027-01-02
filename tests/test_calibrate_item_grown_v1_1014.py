"""DESIGN 4.3 v1.1014 (row CAL8b, review iter-966 should-fix 1, with nit 1): a results file of rows that share one
item, grown by more rows of it, is refused by 10 v1.1006's check as a later file of them is, and an item of `null` or
`""`, or none, keeps a grown file merging.

10 v1.999 merges only the rows after the lines a recorded digest names, and 10 v1.1006's check takes the keys of those
rows, so five rows of the item `0` appended to 40 merged ones are refused, `5 of them`, where v1.1010, which gave such a
row no key, merged them, 41 of 45. Once such rows are merged, a file of the new rows alone is refused too and a
file rewritten with `null` items merges whole into the same stats file, 77 of 85, so the way out is a new stats
file, 41 of 45 (review iter-969 should-fix 1). The grown case of `true`, `0` and `[]` is a case of
tests/test_calibrate_item_values_v1_1011.py's test of an item set on every row; this file holds the string, mixed,
keyless, after-the-refusal and v1.1010 cases and the spec, CHANGELOG and Status lines. No package module changes.
"""

import contextlib
import io
import json
from pathlib import Path

import pytest

from model_routing.cli import main
import model_routing.stats as stats_module
from model_routing.stats import Stats

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
REFUSAL = ("{results} holds rows merged into {stats} already ({n} of them; the first task {task!r}, model {model!r}, "
           "item {item!r}, rerun {rerun}), so calibrating it would count them twice; to add new rows, calibrate a "
           "file of them alone, and to change a merged row, calibrate every results file into a new stats file")
WRONG = (3, 13, 23, 33)  # the four wrong rows of the first 40, so 36 of 40; rows 41 to 45 are all correct


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def rows(value, count):
    if value == "absent":
        return [{"task": "t", "model": "v/a", "correct": n not in WRONG} for n in range(count)]
    return [{"task": "t", "model": "v/a", "item": value, "correct": n not in WRONG} for n in range(count)]


def key(value):
    return stats_module._item_key({"task": "t", "model": "v/a", "item": value, "correct": True})


def text(some):
    return "".join(json.dumps(row) + "\n" for row in some)


def calibrate(results, stats):
    return run(["calibrate", "--results", str(results), "--stats", str(stats)])


def refusal(results, stats, n, item):
    return "error: " + REFUSAL.format(results=results, stats=stats, n=n, task="t", model="v/a", item=item,
                                      rerun=0) + "\n"


def first_run(tmp_path, value):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(rows(value, 40)), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and Stats.load(stats).get("t", "v/a") == (36, 40)
    return results, stats


def merged_line(results, size, digest):
    # 10 v1.999's line for a grown file whose first 40 lines are merged already
    return (f"merged {results} from line 41: lines 1 to 40, its first {size} bytes, are merged already (results "
            f"sha256 {digest})\n")


# --- the command ------------------------------------------------------------------------------------------------

def test_a_grown_file_of_a_string_set_on_every_row_is_refused_as_v1_1006_refuses_it(tmp_path):
    results, stats = first_run(tmp_path, "i0")
    assert Stats.load(stats).results_items() == (key("i0"),)
    before = stats.read_bytes()
    results.write_text(text(rows("i0", 45)), encoding="utf-8")
    assert calibrate(results, stats) == (2, "", refusal(results, stats, 5, "i0"))
    assert stats.read_bytes() == before


def test_a_grown_file_whose_new_rows_mix_the_item_and_others_is_refused_naming_the_rows_that_hold_it(tmp_path):
    results, stats = first_run(tmp_path, 0)
    before = stats.read_bytes()
    grown = rows(0, 40) + [dict(row, item=item) for row, item in zip(rows(0, 45)[40:], (0, 1, 0, 2, 0))]
    results.write_text(text(grown), encoding="utf-8")
    assert calibrate(results, stats) == (2, "", refusal(results, stats, 3, 0))
    assert stats.read_bytes() == before


def test_once_the_item_is_merged_the_new_rows_alone_are_refused_and_only_a_new_stats_file_counts_them_once(tmp_path):
    # review iter-969 should-fix 1: v1.1006's line's first remedy, a file of the new rows alone, is refused too,
    # and the file rewritten with null items merges whole into the same stats file, counting the 40 again
    results, stats = first_run(tmp_path, 0)
    before = stats.read_bytes()
    alone = tmp_path / "new.jsonl"
    alone.write_text(text(rows(0, 45)[40:]), encoding="utf-8")
    assert calibrate(alone, stats) == (2, "", refusal(alone, stats, 5, 0))
    assert stats.read_bytes() == before
    results.write_text(text(rows(None, 45)), encoding="utf-8")
    fresh = tmp_path / "fresh.json"
    assert calibrate(results, fresh)[::2] == (0, "") and Stats.load(fresh).get("t", "v/a") == (41, 45)
    assert "results_items" not in json.loads(fresh.read_text(encoding="utf-8"))
    assert calibrate(results, stats)[::2] == (0, "") and Stats.load(stats).get("t", "v/a") == (77, 85)


@pytest.mark.parametrize("value", [None, "", "absent"], ids=["null", "empty-string", "absent"])
def test_a_grown_file_of_null_or_empty_or_no_items_merges_its_five_new_rows(tmp_path, value):
    results, stats = first_run(tmp_path, value)
    size = results.stat().st_size
    [digest] = Stats.load(stats).results_sha256()
    assert "results_items" not in json.loads(stats.read_text(encoding="utf-8"))
    results.write_text(text(rows(value, 45)), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and out.endswith(merged_line(results, size, digest))
    assert Stats.load(stats).get("t", "v/a") == (41, 45)
    assert "results_items" not in json.loads(stats.read_text(encoding="utf-8"))


def test_a_stats_file_without_the_list_as_v1_1010_writes_merges_the_grown_file_s_five_rows(tmp_path):
    # the row's fault, shown on a stats file without the list, as v1.1010 writes one for the item 0: the five rows
    # after the merged lines hold no recorded key, so the grown file merges them, 41 of 45, as v1.1010 did
    results, stats = first_run(tmp_path, 0)
    size = results.stat().st_size
    doc = json.loads(stats.read_text(encoding="utf-8"))
    del doc["results_items"]
    stats.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    [digest] = doc["results_sha256"]
    results.write_text(text(rows(0, 45)), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and out.endswith(merged_line(results, size, digest))
    assert Stats.load(stats).get("t", "v/a") == (41, 45)
    assert Stats.load(stats).results_items() == (key(0),)   # the run records the key, so a file grown again is refused
    before = stats.read_bytes()
    results.write_text(text(rows(0, 50)), encoding="utf-8")
    assert calibrate(results, stats) == (2, "", refusal(results, stats, 5, 0))
    assert stats.read_bytes() == before


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    '  - v1.1014 grown file (row CAL8b, review iter-966 should-fix 1; 4.3 v1.1011, 10 v1.999, 10 v1.1006): v1.1011 null and ""\'s `so a later file holding that item is refused with v1.1006\'s line` names a later file alone, but the same results file grown by more rows holding that item is refused too: 10 v1.999 merges only the rows after the lines a recorded digest names, and 10 v1.1006\'s check takes the keys of those rows, and each that holds the item, with the same task and model, has the one key recorded. 40 rows of the item `0`, 36 correct, give 36 of 40, and the same file with five more rows of the item `0` appended, all correct, is refused with v1.1006\'s line, `5 of them`, exit 2, nothing on stdout and the stats file\'s bytes the first run\'s, where v1.1010, which gave such a row no key, merged the five, 41 of 45; grown instead by three rows of `0` and one each of `1` and `2`, it is refused with `3 of them`. v1.1006 does the same with a string set on every row, `"i0"` say. A writer whose rows carry one value in `item` that names no trial, an unset integer column say, writes `null` or `""` there, or leaves the key out, from the first results file on, which keeps the rows keyless (v1.1011 null and ""), so a grown file then merges its five new rows from line 41, 41 of 45. Once such rows are merged, v1.1006\'s line\'s first remedy, a file of the new rows alone, is refused too, `5 of them`, and the file rewritten with `null` items and calibrated into the same stats file merges whole, 77 of 85, since its lines 1 to 40 are no longer the merged bytes and its rows are keyless, so the 40 count again; such a writer takes the line\'s second remedy, every results file, rewritten with `null`, `""` or no `item`, calibrated into a new stats file, 41 of 45 here (review iter-969 should-fix 1). From v1.1014 that sentence of v1.1011 null and "" reads `so a later file holding that item for that task and model, or the same file grown by rows holding it, is refused with v1.1006\'s line`.',
    "  - v1.1014 earlier words (review iter-966 nit 1): 4.3 v1.1011 earlier words re-reads v1.1006 key's words on which rows are item rows and which have no key, and v1.1006 limits', but not v1.1006 key's `json.dumps([task, model, item, rerun])`, which holds from v1.1011 as v1.1011 key's and code's `json.dumps([task, model, item, rerun], sort_keys=True)`: the same bytes for every row v1.1006 gave a key (v1.1011 key), and an object item's members in sorted order.",
    "  - v1.1014 unchanged: every package module, so every count, key, line, exit code and file of every `calibrate` run; v1.1011's rule and its other words; `model_routing.__all__`; README.md, every transcript and every evidence file.",
    '  - v1.1014 tests: tests/test_calibrate_item_values_v1_1011.py\'s test of an item of `true`, `0` or `[]` set on every row pins the first run\'s stats file whole with its one key and gains a grown-file case, the 40 rows with five more of the item appended, refused with v1.1006\'s line, `5 of them`, exit 2, nothing on stdout and the stats file\'s bytes kept; tests/test_calibrate_item_grown_v1_1014.py: the grown file of the string `"i0"` refused likewise, its one key pinned; a grown file of three rows of `0` and one each of `1` and `2` refused with `3 of them`; grown files of `null` or `""` items, and of rows with none, merging their five new rows from line 41, 41 of 45, with v1.999\'s line and no key recorded; once the item `0` is merged, the five new rows in a file alone refused with `5 of them`, and the 45 rows rewritten with `null` items merging into a new stats file, 41 of 45, with no key recorded, and whole into the same one, 77 of 85; a stats file without the list, as v1.1010 writes one for the item `0`, merging the grown file\'s five rows, 41 of 45, recording the item\'s key and refusing the file grown again, `5 of them`; and the spec, CHANGELOG and Status lines. tests/test_calibrate_item_values_v1_1011.py\'s spec test finds v1.1014\'s items after v1.1011\'s.',
]
LINE = '- v1.1014 (2026-12-17): spec and tests (4.3, row CAL8b, review iter-966 should-fix 1, with nit 1). DESIGN 4.3 says a results file of rows sharing one item that is no string, `0` say, grown by five more of them is refused by v1.1006\'s check, `5 of them`, exit 2, as a later file of them is, and that a writer of an item naming no trial writes `null` or `""` from the first file on, or once they are merged calibrates every file into a new stats file. It re-reads v1.1006\'s `json.dumps` text as v1.1011\'s, with `sort_keys=True`; no package module, README byte, transcript or evidence file changes.'
CLAUSE = 'v1.1014, spec and tests: DESIGN 4.3 says a results file of rows sharing one item, grown by more of them, is refused as a later file of them is, and that an item naming no trial is written `null` or `""`; no package module changes (row CAL8b)'


def test_design_4_3_holds_v1_1014_after_v1_1011_and_before_v1_1095s_block():
    # named test_design_4_3_holds_v1_1014_after_v1_1011_and_ends_the_section until v1.1095 (row STKEY1), whose
    # block follows v1.1014's items and ends 4.3
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("### 4.3 "):text.index("### 4.4 ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1011 tests (tests/test_calibrate_item_values_v1_1011.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("- v1.1095 stats keys (row STKEY1, ")  # from v1.1095 (row STKEY1)
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1
    # the words v1.1014 restates and re-reads are v1.1011's and v1.1006's as they stand
    [null] = [x for x in lines if x.startswith('  - v1.1011 null and "": ')]
    assert null.count("so a later file holding that item is refused with v1.1006's line") == 1
    [key] = [x for x in lines if x.startswith("  - v1.1006 key: ")]
    assert key.count("`json.dumps([task, model, item, rerun])`") == 1
    for head in ("  - v1.1011 key: ", "  - v1.1011 code: "):   # v1.1014 earlier words: "v1.1011 key's and code's"
        [words] = [x for x in lines if x.startswith(head)]
        assert words.count("`json.dumps([task, model, item, rerun], sort_keys=True)`") == 1


def test_the_changelog_holds_v1_1014_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1014_and_the_status_line_leads_with_it until v1.1015 (row CAL9),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1014_and_its_clause_comes_second_in_the_status_line until v1.1018 (row CAL9c),
    # whose clause pushed v1.1013's off, so v1.1014's was the line's last, and
    # test_the_changelog_holds_v1_1014_and_its_clause_ends_the_status_line until v1.1019 (row CAL9d), whose
    # clause pushed v1.1014's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-191] == LINE
    assert changelog[-192].startswith("- v1.1013 (2026-12-17): ")
    assert sum(x.startswith("- v1.1014 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1014, " not in status and "(row CAL8b)" not in status  # from v1.1019 (row CAL9d)
    assert "; v1.1013, " not in status and "(row CAL7e)" not in status  # from v1.1018 (row CAL9c)
    assert "; v1.1009, " not in status and "(row CAL7b)" not in status  # v1.1014's clause pushed v1.1009's off
    assert "; v1.1010, " not in status and "(row CAL7c)" not in status  # from v1.1015 (row CAL9)
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
