"""DESIGN 4.3 v1.1011 (row CAL8a, review iter-961 nit 3): a result row whose `item` is no string has a key, so a
results file of such rows changed in place is refused by 10 v1.1006's check; items of `null` or `""`, and run lines,
stay keyless.

To v1.1010 `_item_key` gave a key only to an `item` that is a non-empty string, so 40 rows of the items 0 to 39,
merged and then calibrated again with one `correct` value flipped in place, gave 71 of 80 with exit 0. Committed
ahead of the code (v1.1011 red commit), but for the third-spelling case of the test of a stats file without the
list, which came in the code's commit (row T150, review iter-966 nit 2).

This file hashes rows to name them, by `hashlib.sha256`, so the moved-z gate (4.3 v1.715) reruns it with `z` moved;
it pins no output by a hash of that output and no bound, only counts, keys and messages.
"""

import contextlib
import hashlib
import io
import json
import os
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
WRONG = (3, 13, 23, 33)
CHEAP = [{"step": "draft", "route": "v/cheap"}, {"step": "check", "route": "v/strong"}]
WORKFLOWS = {"workflows": [{"id": "review", "steps": ["draft", "check"], "bar": 0.5, "min_samples": 5}]}


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def key(item, rerun=0, task="t", model="v/a", sort=True):
    # sort=False is v1.1006's text, json.dumps without sort_keys
    return hashlib.sha256(json.dumps([task, model, item, rerun], sort_keys=sort).encode("ascii")).hexdigest()[:16]


def rows(items):
    return [{"task": "t", "model": "v/a", "item": item, "correct": n not in WRONG} for n, item in enumerate(items)]


def bare(count):
    return [{"task": "t", "model": "v/a", "correct": n not in WRONG} for n in range(count)]


def runs(items, routes=CHEAP):
    return [{"workflow": "review", "routes": routes, "correct": n not in WRONG, "cost_usd": 0.125, "item": item}
            for n, item in enumerate(items)]


def text(some):
    return "".join(json.dumps(row) + "\n" for row in some)


def flipped(some, where):
    out = [dict(row) for row in some]
    out[where]["correct"] = not out[where]["correct"]
    return out


def calibrate(results, stats, *extra):
    return run(["calibrate", "--results", str(results), "--stats", str(stats), *extra])


def refusal(results, stats, n, item, rerun=0):
    return "error: " + REFUSAL.format(results=results, stats=stats, n=n, task="t", model="v/a", item=item,
                                      rerun=rerun) + "\n"


def stats_text(counts, keys, digests):
    doc = {"stats": [{"task": "t", "model": "v/a", "successes": counts[0], "trials": counts[1]}]}
    if keys:
        doc["results_items"] = sorted(keys)
    doc["results_sha256"] = list(digests)
    return (json.dumps(doc, indent=2) + "\n").replace("\n", os.linesep)


def counts(stats):
    return Stats.load(stats).get("t", "v/a")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


INTEGERS = list(range(40))  # the example's items, 36 of them correct


# --- the command ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("where", [0, 20, 39])
def test_integer_items_relabeled_in_place_are_refused_with_nothing_written(tmp_path, where):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(rows(INTEGERS)), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (36, 40)
    before = stats.read_bytes()
    assert before.decode("utf-8") == stats_text((36, 40), [key(n) for n in INTEGERS], [digest(results)])
    results.write_text(text(flipped(rows(INTEGERS), where)), encoding="utf-8")
    assert calibrate(results, stats) == (2, "", refusal(results, stats, 40, 0))
    assert stats.read_bytes() == before


def test_to_v1_1010_the_relabeled_integer_file_merged_whole_where_it_is_now_refused(tmp_path):
    # the row's fault, shown on a stats file without the list, as v1.1010 writes one for integer items: it merges the
    # relabeled file whole once, 71 of 80, records the 40 keys, and refuses the file after
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(rows(INTEGERS)), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    doc = json.loads(stats.read_text(encoding="utf-8"))
    del doc["results_items"]
    stats.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    results.write_text(text(flipped(rows(INTEGERS), 20)), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (71, 80)
    assert Stats.load(stats).results_items() == tuple(sorted(key(n) for n in INTEGERS))
    before = stats.read_bytes()
    results.write_text(text(flipped(rows(INTEGERS), 0)), encoding="utf-8")   # a third spelling: a digest neither run
    assert calibrate(results, stats) == (2, "", refusal(results, stats, 40, 0))   # recorded, keys both did
    assert stats.read_bytes() == before


VALUES = {
    "float": [n + 0.5 for n in range(40)],
    "array": [["set", n] for n in range(40)],
    "object": [{"set": "s", "n": n} for n in range(40)],
}


@pytest.mark.parametrize("kind", sorted(VALUES))
def test_float_array_and_object_items_relabeled_in_place_are_refused(tmp_path, kind):
    items = VALUES[kind]
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(rows(items)), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (36, 40)
    assert Stats.load(stats).results_items() == tuple(sorted(key(item) for item in items))
    before = stats.read_bytes()
    results.write_text(text(flipped(rows(items), 20)), encoding="utf-8")
    assert calibrate(results, stats) == (2, "", refusal(results, stats, 40, items[0]))
    assert stats.read_bytes() == before


def test_an_object_s_members_in_either_order_give_one_key_and_5_5_0_and_string_5_three():
    _item_key = stats_module._item_key
    one = {"task": "t", "model": "v/a", "item": {"a": 1, "b": [2, {"d": 4, "c": 3}]}, "correct": True}
    other = {"task": "t", "model": "v/a", "item": {"b": [2, {"c": 3, "d": 4}], "a": 1}, "correct": False}
    assert _item_key(one) == _item_key(other) == key({"a": 1, "b": [2, {"c": 3, "d": 4}]})
    five = [_item_key({"task": "t", "model": "v/a", "item": item, "correct": True}) for item in (5, 5.0, "5")]
    assert five == [key(5), key(5.0), key("5")] and len(set(five)) == 3


def test_an_object_item_written_again_in_another_member_order_is_refused(tmp_path):
    items = [{"set": "s", "n": n} for n in range(40)]
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(rows(items)), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    before = stats.read_bytes()
    turned = [{"n": item["n"], "set": item["set"]} for item in items]
    results.write_text(text(flipped(rows(turned), 0)), encoding="utf-8")
    assert calibrate(results, stats) == (2, "", refusal(results, stats, 40, turned[0]))
    assert stats.read_bytes() == before


@pytest.mark.parametrize("grown", [False, True], ids=["later-file", "grown-file"])
@pytest.mark.parametrize("value", [True, 0, []], ids=["true", "zero", "empty-array"])
def test_an_item_set_on_every_row_counts_each_row_records_one_key_and_refuses_a_later_or_grown_file(
        tmp_path, value, grown):
    # named test_an_item_set_on_every_row_counts_each_row_records_one_key_and_refuses_a_later_file until v1.1014
    # (row CAL8b), which added the grown-file case: the 40 rows with five more of the item appended, whose keys
    # are the one key recorded, so 10 v1.1006's check refuses the five rows after the merged lines (4.3 v1.1014)
    results, later, stats = tmp_path / "r.jsonl", tmp_path / "later.jsonl", tmp_path / "s.json"
    results.write_text(text(rows([value] * 40)), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (36, 40)
    assert Stats.load(stats).results_items() == (key(value),)
    before = stats.read_bytes()
    assert before.decode("utf-8") == stats_text((36, 40), [key(value)], [digest(results)])
    if grown:
        results.write_text(text(rows([value] * 45)), encoding="utf-8")   # lines 1 to 40 as merged, five rows after
        assert calibrate(results, stats) == (2, "", refusal(results, stats, 5, value))
    else:
        later.write_text(text(rows([value] * 10)), encoding="utf-8")
        assert calibrate(later, stats) == (2, "", refusal(later, stats, 10, value))
    assert stats.read_bytes() == before


@pytest.mark.parametrize("value", [None, "", "absent"], ids=["null", "empty-string", "absent"])
def test_items_of_null_or_empty_or_none_changed_in_place_merge_whole_as_at_v1_1010(tmp_path, value):
    some = bare(40) if value == "absent" else rows([value] * 40)
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(some), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    assert "results_items" not in json.loads(stats.read_text(encoding="utf-8"))
    results.write_text(text(flipped(some, 20)), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (71, 80)
    assert "results_items" not in json.loads(stats.read_text(encoding="utf-8"))


def test_run_lines_with_items_stay_keyless_so_new_runs_of_the_same_items_count(tmp_path):
    workflows = tmp_path / "workflows.json"
    workflows.write_text(json.dumps(WORKFLOWS), encoding="utf-8")
    results, later, stats = tmp_path / "r.jsonl", tmp_path / "later.jsonl", tmp_path / "s.json"
    # from row T150 (review iter-966 nit 3) line 40 runs item i0 again, line 1's bytes, so the first file pins 4.8
    # v1.743's `an item one combination ran twice twice`, which v1.1011 run lines cites: 40 runs, 36 correct, where
    # counting each item once would give 35 of 39
    items = [f"i{n}" for n in range(39)] + ["i0"]
    results.write_text(text(runs(items)), encoding="utf-8")
    lines = results.read_text(encoding="utf-8").split("\n")
    assert len(lines) == 41 and lines[39] == lines[0] and lines[40] == ""
    assert calibrate(results, stats, "--workflows", str(workflows))[::2] == (0, "")
    doc = json.loads(stats.read_text(encoding="utf-8"))
    assert "results_items" not in doc and [(r["successes"], r["trials"]) for r in doc["workflow_runs"]] == [(36, 40)]
    results.write_text(text(flipped(runs(items), 20)), encoding="utf-8")   # changed in place: merges whole
    assert calibrate(results, stats, "--workflows", str(workflows))[::2] == (0, "")
    doc = json.loads(stats.read_text(encoding="utf-8"))
    assert "results_items" not in doc and [(r["successes"], r["trials"]) for r in doc["workflow_runs"]] == [(71, 80)]
    later.write_text(text(runs(items[:10])), encoding="utf-8")   # new runs of ten of the items: 4.8 v1.743 counts them
    assert calibrate(later, stats, "--workflows", str(workflows))[::2] == (0, "")
    doc = json.loads(stats.read_text(encoding="utf-8"))
    assert "results_items" not in doc and [(r["successes"], r["trials"]) for r in doc["workflow_runs"]] == [(80, 90)]


@pytest.mark.parametrize("bad", [{"task": {"a": 1}}, {"task": ["t"]}, {"model": {"v": "a"}}, {"model": ["v/a"]}],
                         ids=["task-object", "task-array", "model-object", "model-array"])
def test_a_task_or_model_that_is_an_array_or_object_stops_calibrate_before_any_key(tmp_path, bad):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    row = dict({"task": "t", "model": "v/a", "item": "i0", "correct": True}, **bad)
    results.write_text(text([row]), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, out) == (2, "") and err.startswith("error: ") and err.count("\n") == 1 and not stats.exists()
    # to v1.1202 Python's `unhashable type`; from v1.1203 (row CAL2) v1.1203's words, naming the row
    [(key, value)] = bad.items()
    assert err == f"error: '{key}' must be a non-empty string, got {value!r}: {row!r}\n"


# --- the key ----------------------------------------------------------------------------------------------------

def test_every_key_v1_1006_gave_is_unchanged_with_and_without_sort_keys():
    _item_key = stats_module._item_key
    plain = {"task": "t", "model": "v/a", "item": "i0", "correct": True}
    # the plain row's key as a literal, from the bytes `["t", "v/a", "i0", 0]` by `shasum -a 256` (row T150, review
    # iter-966 should-fix 2), so this pin does not rest on the json.dumps call `key` shares with the code
    assert _item_key(plain) == "fd3ed989afcacc45"
    for row in (plain, dict(plain, rerun=0), dict(plain, rerun=2), dict(plain, item="caf\u00e9"),
                dict(plain, slice="s", input_tokens=3, output_tokens=4, latency_ms=5),
                dict(plain, task=7), dict(plain, model=7), dict(plain, model="7"), dict(plain, model=None),
                dict(plain, task=1.5), dict(plain, model=True)):
        want = key(row["item"], row.get("rerun", 0), row["task"], row["model"], sort=False)
        assert _item_key(row) == want == key(row["item"], row.get("rerun", 0), row["task"], row["model"])


def test_item_key_on_each_value():
    _item_key = stats_module._item_key
    plain = {"task": "t", "model": "v/a", "correct": True}
    for item in (5, 0, -1, 5.0, 0.5, 1e300, True, False, [], {}, ["set", 5], {"n": 5}, [None], "i0", " "):
        assert _item_key(dict(plain, item=item)) == key(item)
    for no_key in (plain, dict(plain, item=None), dict(plain, item=""),
                   {"workflow": "review", "routes": CHEAP, "correct": True, "cost_usd": 0.125, "item": "i0"},
                   {"workflow": "review", "routes": CHEAP, "correct": True, "cost_usd": 0.125}, ["not", "a", "row"]):
        assert _item_key(no_key) is None


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS_43 = [
    "- v1.1011 items that are no string (row CAL8a, review iter-961 nit 3; 4.3 v1.1006, 10 v1.1006): to v1.1010 a result row whose `item` was no string, a number say, had no key, though `calibrate_from_results` counts its trial as it counts any row's, so a results file of such rows changed in place merged whole again with exit 0: 40 rows of the items `0` to `39`, 36 correct, give 36 of 40, and with the `correct` value of line 1, 21 or 40 flipped and the same command run again 71 of 80. From v1.1011 such a row has a key, so that file is refused by 10 v1.1006's check; a run line keeps none, for the reason below.",
    '  - v1.1011 key: an item row is a result row with no `workflow` key whose `item` is any JSON value but `null` and `""`, and its key is v1.1006\'s, the first 16 hex digits of the sha256 of the ASCII bytes of `json.dumps([task, model, item, rerun], sort_keys=True)`, so a number, `true` or `false`, an array or an object is named by its JSON text, an object\'s members in sorted order whatever order the writer gave them, and `5`, `5.0` and `"5"`, which a row holds as three values, have three keys. A key v1.1006 gave is the same from v1.1011: its item is a string, and its task and model hold no object, since `calibrate` stops at a row whose task or model is an array or an object (`unhashable type`, exit 2, nothing written) (from v1.1203 in 4.3 v1.1203\'s words, naming the row; restated at v1.1203, row CAL2) before any key is taken, so `sort_keys` changes none of its bytes. A rerun row\'s item is a non-empty string (4.3 v1.667), so a row whose item is no string has no `rerun` and its rerun is 0.',  # from v1.1203 (row CAL2)
    '  - v1.1011 null and "": a row whose `item` is `null` or `""`, or that has none, still has no key: those are the two ways a writer can say a row has no item, often on every row, and one key for them would name every such row of a task and model as one trial, so a second results file of new trials would be refused as merged. An item a writer sets on every row of a task and model, `true`, `0` or `[]` say, is v1.1006 limits\' repeated row from v1.1011: the file counts each row and its one key is recorded once, so a later file holding that item is refused with v1.1006\'s line, where v1.1010 merged it.',
    "  - v1.1011 run lines: a run line (4.8 v1.710) keeps no key, with an `item` or without. 4.8 v1.743 counts every run line as an independent draw, an item one combination ran twice counted twice, and says no count, stats file or byte depends on a run line's item; a run line holds nothing that tells a new run of an item from the same run relabeled, no `rerun` and no run ID, so a key of its workflow, routes and item would refuse a later results file of new runs of the same items, which count, as merged. A results file of run lines changed in place therefore still merges whole, its runs counted again, as at v1.1005, and the remedy is v1.1006's line's, every results file calibrated into a new stats file.",
    "  - v1.1011 files: the stats file's form is v1.1006's, and one written by v1.1006 to v1.1010 loads, merges and saves as before, its keys those v1.1011 gives its rows. It records no key for a row whose item is no string, so a results file of such rows merged before v1.1011 and then changed in place merges whole once more, recording their keys, and is refused from then on.",
    '  - v1.1011 earlier words: 4.3 v1.1006 key\'s words that an item row\'s `item` is a non-empty string and that a row with no `item`, or with an `item` that is no non-empty string, and a run line have none, and v1.1006 limits\' `Rows with no item and run lines have no key`, hold from v1.1011 with a non-empty string read as any value but `null` and `""`, so of the rows that carry an item only those of `null` or `""` and run lines have none. 10 v1.1006 check and its line hold as they stand, its `item I` given by `repr`, `item 0` say. The test of 10 v1.1006 tests\' `_item_key` on each row kind, in tests/test_calibrate_changed_v1_1006.py, gives an item `5` its key from v1.1011, where it named it keyless.',
    '  - v1.1011 unchanged: every count, bound, decision and report; 10 v1.1006\'s check, its line and its place; the stats file\'s form; every key v1.1006 gave; rows with no item, an item of `null` or `""`, and run lines, with every byte of a stats file of them; every README transcript and evidence file; `model_routing.__all__`.',
    '  - v1.1011 code: `_item_key(row)` (model_routing/stats.py) returns None for a run line and for an `item` that is absent, `None` or `""`, and else hashes `json.dumps([task, model, item, rerun], sort_keys=True)`; nothing else changes.',
    '  - v1.1011 tests (tests/test_calibrate_item_values_v1_1011.py): 40 rows of integer items calibrated, and then with line 1, 21 or 40 relabeled in place refused with v1.1006\'s line, exit 2, nothing on stdout, the stats file\'s bytes the first run\'s, pinned whole with its 40 keys; a row whose task or model is an array or an object stopping `calibrate` with `unhashable type`, exit 2, and no stats file (from v1.1203 with 4.3 v1.1203\'s words, naming the row; restated at v1.1203, row CAL2); rows of float, array and object items refused likewise; an object\'s members in either order giving one key, and `5`, `5.0` and `"5"` three; an item of `true`, `0` or `[]` on every row counted 40 times, one key recorded, and a later file of it refused; items of `null` or `""`, and none, changed in place merging whole as at v1.1010 with no key recorded; run lines with items changed in place merging whole, and a later file of new runs of the same items merging, with no key recorded; a stats file without the list, as v1.1010 writes one for integer items, merging the relabeled file whole once and refusing it after; every key v1.1006 gave unchanged, with and without `sort_keys`; the key hash listed in tests/test_decision_hash_pins.py\'s `NO_BOUND`; and the spec, CHANGELOG and Status lines.',  # from v1.1203 (row CAL2)
]
LINE = '- v1.1011 (2026-12-17): spec, code and tests (4.3, row CAL8a). A result row whose `item` is a number, a boolean, an array or an object gets a key in the stats file, so `calibrate` refuses a results file of such rows changed in place, exit 2, where v1.1010 merged it whole again, 71 of 80 trials for 40 rows. Items of `null` or `""` and run lines stay keyless, for reasons DESIGN 4.3 states, and every key v1.1006 gave is unchanged.'
CLAUSE = 'v1.1011, spec, code and tests: a result row whose `item` is no string gets a key, so `calibrate` refuses a results file of such rows changed in place, exit 2, where v1.1010 merged it whole again; run lines stay keyless (row CAL8a)'


def test_design_4_3_holds_v1_1011_after_v1_1006_and_v1_1014_after_it():
    # named test_design_4_3_holds_v1_1011_after_v1_1006_and_ends_the_section until v1.1014 (row CAL8b), whose
    # items follow v1.1011's and end the section
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("### 4.3 "):text.index("### 4.4 ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1006 code: `_item_key(row)` (model_routing/stats.py) ")]
    assert lines[at + 1:at + 1 + len(ITEMS_43)] == ITEMS_43
    assert lines[at + 1 + len(ITEMS_43)].startswith("  - v1.1014 grown file (row CAL8b, review iter-966 should-fix 1; ")
    for x in ITEMS_43:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1
    check = text[text.index("  - v1.1006 check: "):].split("\n")[0]
    spec = REFUSAL.replace("{results}", "RESULTS").replace("{stats}", "STATS").replace("{n}", "N")
    spec = spec.replace("{task!r}", "T").replace("{model!r}", "M").replace("{item!r}", "I").replace("{rerun}", "R")
    assert ("`error: " + spec + "`") in check  # the line v1.1011 refuses with is 10 v1.1006's, unchanged


def test_the_changelog_holds_v1_1011_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1011_and_the_status_line_leads_with_it until v1.1012 (row CAL7d),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1011_and_its_clause_comes_second_in_the_status_line until v1.1015 (row CAL9),
    # whose clause pushed v1.1010's off, so v1.1011's was the line's last, and
    # test_the_changelog_holds_v1_1011_and_its_clause_ends_the_status_line until v1.1016 (row CAL9b), whose
    # clause pushed v1.1011's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-194] == LINE
    assert changelog[-195].startswith("- v1.1010 (2026-12-17): ")
    assert sum(x.startswith("- v1.1011 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1011, " not in status and "(row CAL8a)" not in status  # from v1.1016 (row CAL9b)
    assert "; v1.1010, " not in status and "(row CAL7c)" not in status  # from v1.1015 (row CAL9)
    assert "; v1.1006, " not in status and "(row CAL8)" not in status  # v1.1011's clause pushed v1.1006's off
    assert "; v1.1007, " not in status and "(row CAL6e)" not in status  # from v1.1012 (row CAL7d)
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
