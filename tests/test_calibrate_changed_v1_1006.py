"""DESIGN 4.3 and 10 v1.1006 (row CAL8, SCOUT iter 960): a stats file records a key for each item row `calibrate`
merged, and `calibrate` refuses a results file holding a row whose key it records.

To v1.1005 a merged results file in which one `correct` value was changed in place was another file, and `calibrate`
merged every row of it again with exit 0: 36 of 40, then 71 of 80 for a file of 40 rows. Committed ahead of the code
(v1.1006 red commit).

This file hashes rows and files to name them, by `hashlib.sha256`, so the moved-z gate (4.3 v1.715) reruns it with `z`
moved; it pins no output by a hash of that output and no bound, only counts, keys and messages.
"""

import contextlib
import gzip
import hashlib
import io
import json
import os
from pathlib import Path

import pytest

from model_routing.cli import main
import model_routing.stats as stats_module
from model_routing.stats import Stats, calibrate_from_results

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
REFUSAL = ("{results} holds rows merged into {stats} already ({n} of them; the first task {task!r}, model {model!r}, "
           "item {item!r}, rerun {rerun}), so calibrating it would count them twice; to add new rows, calibrate a "
           "file of them alone, and to change a merged row, calibrate every results file into a new stats file")
ONCE = "{results} is merged into {stats} already (results sha256 {digest}), so calibrating it again would count its trials twice"


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def rows(start, stop, wrong=()):
    return [{"task": "t", "model": "v/a", "item": f"i{n}", "correct": n not in wrong} for n in range(start, stop)]


def text(some, end="\n"):
    return "".join(json.dumps(row) + end for row in some)


FIRST = rows(0, 40, wrong=(3, 13, 23, 33))  # the example's 40 rows, 36 correct
MORE = rows(40, 50)
OTHER = rows(100, 140, wrong=(103, 113, 123, 133))


def key(item, rerun=0, task="t", model="v/a"):
    return hashlib.sha256(json.dumps([task, model, item, rerun]).encode("ascii")).hexdigest()[:16]


def hexdigest(data):
    return hashlib.sha256(data).hexdigest()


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


def flipped(some, where):
    out = [dict(row) for row in some]
    out[where]["correct"] = not out[where]["correct"]
    return out


# --- the command ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("where", [0, 20, 39])
def test_the_example_s_relabeled_file_is_refused_with_nothing_written(tmp_path, where):
    results, stats, outcomes = tmp_path / "r.jsonl", tmp_path / "s.json", tmp_path / "o.jsonl"
    results.write_text(text(FIRST), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (36, 40)
    before = stats.read_bytes()
    assert before.decode("utf-8") == stats_text((36, 40), [key(f"i{n}") for n in range(40)],
                                                [hexdigest(results.read_bytes())])
    results.write_text(text(flipped(FIRST, where)), encoding="utf-8")
    for extra in ((), ("--outcomes", str(outcomes))):
        code, out, err = calibrate(results, stats, *extra)
        assert (code, out) == (2, "") and err == refusal(results, stats, 40, "i0")
        assert stats.read_bytes() == before and not outcomes.exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["r.jsonl", "s.json"]


def test_a_grown_file_merges_its_new_rows_and_records_their_keys(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(FIRST), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    first = results.read_bytes()
    results.write_text(text(FIRST + MORE), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (46, 50)
    assert out.endswith(f"\nwrote {stats}\nmerged {results} from line 41: lines 1 to 40, its first {len(first)} "
                        f"bytes, are merged already (results sha256 {hexdigest(first)})\n")
    assert Stats.load(stats).results_items() == tuple(sorted(key(f"i{n}") for n in range(50)))


def test_an_unchanged_file_is_refused_with_v1_990_s_line_first(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(FIRST), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    before = stats.read_bytes()
    code, out, err = calibrate(results, stats)
    assert (code, out, stats.read_bytes()) == (2, "", before)
    assert err == "error: " + ONCE.format(results=results, stats=stats, digest=hexdigest(results.read_bytes())) + "\n"


def test_a_file_of_other_items_merges_whole_and_records_their_keys(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(FIRST), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    d1 = hexdigest(results.read_bytes())
    other = tmp_path / "other.jsonl"
    other.write_text(text(OTHER), encoding="utf-8")
    code, out, err = calibrate(other, stats)
    assert (code, err) == (0, "") and counts(stats) == (72, 80) and "\nmerged " not in out
    keys = [key(f"i{n}") for n in list(range(40)) + list(range(100, 140))]
    assert stats.read_bytes().decode("utf-8") == stats_text((72, 80), keys, [d1, hexdigest(other.read_bytes())])


def test_one_row_of_a_merged_item_is_refused_whatever_its_label(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(FIRST), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    before = stats.read_bytes()
    for label in (True, False):
        later = tmp_path / f"later-{label}.jsonl"
        later.write_text(text(MORE + [dict(FIRST[5], correct=label)]), encoding="utf-8")
        code, out, err = calibrate(later, stats)
        assert (code, out) == (2, "") and err == refusal(later, stats, 1, "i5") and stats.read_bytes() == before


def test_a_plain_row_of_an_item_whose_rerun_0_is_merged_is_refused(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    reruns = [{"task": "t", "model": "v/a", "item": "x", "rerun": n, "correct": True} for n in (0, 1)]
    results.write_text(text(reruns), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0 and counts(stats) == (1, 1)
    assert Stats.load(stats).results_items() == tuple(sorted([key("x", 0), key("x", 1)]))
    later = tmp_path / "later.jsonl"
    later.write_text(text([{"task": "t", "model": "v/a", "item": "x", "correct": False}]), encoding="utf-8")
    before = stats.read_bytes()
    code, out, err = calibrate(later, stats)
    assert (code, out) == (2, "") and err == refusal(later, stats, 1, "x") and stats.read_bytes() == before


def _first_changed(first):
    return text([dict(FIRST[0], correct=False)] + FIRST[1:] + MORE).encode("utf-8")


WHOLE = {  # v1.999's four whole-merge cases (tests/test_calibrate_grown_v1_999.py)
    "first line changed": (text(FIRST).encode("utf-8"), _first_changed),
    "gzip-compressed": (gzip.compress(text(FIRST).encode("utf-8"), mtime=0),
                        lambda b: b + gzip.compress(text(MORE).encode("utf-8"), mtime=0)),
    "no last line end": (text(FIRST).encode("utf-8")[:-1], lambda b: b + b"\n" + text(MORE).encode("utf-8")),
    "other line ends": (text(FIRST, "\r\n").encode("utf-8"), lambda b: text(FIRST + MORE).encode("utf-8")),
}


@pytest.mark.parametrize("case", sorted(WHOLE))
def test_v1_999_s_whole_merge_cases_are_refused_where_the_rows_carry_items(tmp_path, case):
    first, grow = WHOLE[case]
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_bytes(first)
    assert calibrate(results, stats)[0] == 0 and counts(stats) == (36, 40)
    before = stats.read_bytes()
    results.write_bytes(grow(first))
    code, out, err = calibrate(results, stats)
    assert (code, out) == (2, "") and err == refusal(results, stats, 40, "i0") and stats.read_bytes() == before


def test_a_stats_file_without_the_list_merges_a_relabeled_file_whole_as_at_v1_1005(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(FIRST), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    doc = json.loads(stats.read_text(encoding="utf-8"))
    del doc["results_items"]  # as v1.990 to v1.1005 write it
    stats.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    results.write_text(text(flipped(FIRST, 20)), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (71, 80)
    assert Stats.load(stats).results_items() == tuple(sorted(key(f"i{n}") for n in range(40)))


def test_item_less_rows_changed_in_place_merge_whole_as_at_v1_1005(tmp_path):
    bare = [{"task": "t", "model": "v/a", "correct": row["correct"]} for row in FIRST]
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(bare), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    assert "results_items" not in json.loads(stats.read_text(encoding="utf-8"))
    results.write_text(text(flipped(bare, 0)), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (71, 80)
    assert "results_items" not in json.loads(stats.read_text(encoding="utf-8"))


# --- Stats and its file -----------------------------------------------------------------------------------------

A, B, C = "0123456789abcdef", "00000000000000ff", "fedcba9876543210"


def test_record_items_records_valid_keys_and_results_items_sorts_them():
    s = Stats()
    assert s.results_items() == ()
    s.record_items(iter([C, A]))
    s.record_items([B])
    assert s.results_items() == (B, A, C)


@pytest.mark.parametrize("bad", ["0123456789ABCDEF", "0123", A + "0", A + "\n", None, 5, b"0123456789abcdef"])
def test_record_items_refuses_a_value_that_is_no_key_and_records_none(bad):
    s = Stats()
    with pytest.raises(ValueError) as caught:
        s.record_items([B, bad])
    assert str(caught.value) == f"a results item key is 16 lowercase hex digits, got {bad!r}"
    assert s.results_items() == ()


def test_record_items_refuses_a_key_recorded_or_given_twice_and_records_none():
    s = Stats()
    s.record_items([A])
    for given in ([B, A], [B, B]):
        with pytest.raises(ValueError) as caught:
            s.record_items(given)
        assert str(caught.value) == f"results item key {given[1]} is recorded already"
        assert s.results_items() == (A,)


def test_merge_records_both_sides_keys_and_refuses_one_both_record():
    a, b = calibrate_from_results(FIRST[:2]), calibrate_from_results(FIRST[2:4])
    a.record_items([A])
    b.record_items([B])
    assert a.merge(b).results_items() == (B, A) and a.merge(b).get("t", "v/a") == (3, 4)  # i3 is wrong
    b.record_items([A])
    with pytest.raises(ValueError) as caught:
        a.merge(b)
    assert str(caught.value) == f"results item key {A} is recorded in both stats, so merging them would count its row twice"
    digest = "a" * 64
    a.record_results(digest)
    b.record_results(digest)
    with pytest.raises(ValueError) as caught:  # v1.990's digest check comes first
        a.merge(b)
    assert str(caught.value).startswith(f"results sha256 {digest} is recorded in both stats")


def test_save_writes_the_keys_sorted_before_the_digests_and_only_when_one_is_recorded(tmp_path):
    s = calibrate_from_results(FIRST[:4])
    s.record_results("b" * 64)
    s.save(tmp_path / "none.json")
    assert list(json.loads((tmp_path / "none.json").read_text(encoding="utf-8"))) == ["stats", "results_sha256"]
    s.record_items([C, A])
    s.save(tmp_path / "keys.json")
    doc = json.loads((tmp_path / "keys.json").read_text(encoding="utf-8"))
    assert list(doc) == ["stats", "results_items", "results_sha256"] and doc["results_items"] == [A, C]
    assert Stats.load(tmp_path / "keys.json").results_items() == (A, C)
    bare = calibrate_from_results(FIRST[:4])
    bare.record_items([B])
    bare.save(tmp_path / "bare.json")
    assert list(json.loads((tmp_path / "bare.json").read_text(encoding="utf-8"))) == ["stats", "results_items"]


@pytest.mark.parametrize("held, message", [
    ({"k": A}, "'results_items' must be a list, got {'k': '" + A + "'}"),
    ([A, "zz"], "a results item key is 16 lowercase hex digits, got 'zz'"),
    ([A, A], f"results item key {A} is recorded already"),
])
def test_load_refuses_a_list_that_is_no_list_of_distinct_keys_naming_the_file(tmp_path, held, message):
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"stats": [], "results_items": held}), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        Stats.load(path)
    assert str(caught.value) == f"{path}: {message}"


def test_item_key_on_each_row_kind():
    _item_key = stats_module._item_key
    plain = {"task": "t", "model": "v/a", "item": "i0", "correct": True}
    assert _item_key(plain) == key("i0")
    assert _item_key(dict(plain, correct=False, slice="s", input_tokens=3, output_tokens=4, latency_ms=5)) == key("i0")
    assert _item_key({"correct": False, "item": "i0", "model": "v/a", "task": "t"}) == key("i0")
    assert _item_key(dict(plain, rerun=0)) == key("i0") and _item_key(dict(plain, rerun=2)) == key("i0", 2)
    assert _item_key({"task": 7, "model": "v/a", "item": "i0", "correct": True}) == key("i0", task=7)
    seven = _item_key({"task": "t", "model": 7, "item": "i0", "correct": True})  # review iter-961 nit 1
    assert seven == key("i0", model=7) != _item_key({"task": "t", "model": "7", "item": "i0", "correct": True})
    assert _item_key(dict(plain, item="caf\u00e9")) == key("caf\u00e9")
    # from v1.1011 (row CAL8a) an item that is no string has a key (tests/test_calibrate_item_values_v1_1011.py)
    assert _item_key(dict(plain, item=5)) == key(5)
    for no_key in ({"task": "t", "model": "v/a", "correct": True}, dict(plain, item=""),
                   dict(plain, item=None), {"workflow": "w", "routes": [], "item": "i0", "correct": True}):
        assert _item_key(no_key) is None


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS_43 = [
    '- v1.1006 rows merged into a stats file (row CAL8, SCOUT iter 960; 10 v1.1006): to v1.1005 the record named each merged results file by its sha256 alone (v1.990), found again at a line feed of a grown file (10 v1.999), so a merged results file in which a line was changed in place, the usual way a wrong label is put right, was another file, and `calibrate` merged every row of it again with exit 0: 40 rows of one task and model, 36 correct, give 36 of 40, `lower_bound_95` 0.7695, and with the `correct` value of line 1, 21 or 40 flipped and the same command run again 71 of 80, 0.7998, where the file holds 40 rows. From v1.1006 `Stats` also records a key for each item row `calibrate` merged, and `calibrate` refuses a results file holding a row whose key it records (10 v1.1006).',
    '  - v1.1006 key: an item row is a result row with no `workflow` key whose `item` is a non-empty string, and its key is the first 16 of the 64 hex digits of the sha256 of the ASCII bytes of `json.dumps([task, model, item, rerun])`, with `json.dumps`\'s default separators and `ensure_ascii`, `task` and `model` as the row holds them, so a model `7` and a model `"7"`, which the counts keep apart, have two keys, and `rerun` being the row\'s, or 0 when it has none, so a row without `rerun` and its item\'s rerun 0 row, which 4.3 v1.667 counts as one trial, have one key, and each later rerun has its own. No other key of the row is in it, its `slice`, `correct`, `prediction`, tokens, cost and time included, so the key names which trial a row is, not what it says, and a label put right keeps its key. A row with no `item`, or with an `item` that is no non-empty string, and a run line (4.8 v1.710) have none.',
    "  - v1.1006 `Stats`: `.results_items() -> tuple[str, ...]` returns the recorded keys sorted, `()` when none is; `.record_items(keys) -> None` records each key of an iterable: a `str` of 16 lowercase hex digits, not recorded yet and not given twice, else `ValueError`, `a results item key is 16 lowercase hex digits, got <repr>` or `results item key <hex> is recorded already`, and then it records none of them. `.merge(other)`: the merged Stats records both sides' keys; a key both record raises `ValueError`, `results item key <hex> is recorded in both stats, so merging them would count its row twice`, after v1.990's digest check and before anything is summed. No rule reads the keys, so no count, bound, decision or report changes with them.",
    '  - v1.1006 files: `Stats.load` reads an optional top-level `"results_items"`, a JSON array, recording its entries by `.record_items`, so a value that is no array, an entry that is no such key or an entry given twice raises `ValueError` naming the file. `.save` writes the keys sorted as `"results_items"`, after `"stats"` and any `"workflow_runs"` and before any `"results_sha256"`, which stays the object\'s last key (v1.990), and only when a key is recorded, so a Stats that records none writes v1.1005\'s bytes. A stats file written before v1.1006 holds no such key and loads, merges and saves as before; a reader before v1.1006 skips the key and its save drops it, after which the rows it named merge again as at v1.1005, as v1.993\'s Stated limits say of a reader before v1.990.',
    '  - v1.1006 limits: a key is 64 bits of a sha256, so two different item rows share one with a chance of about n squared over 2 to the 65th among n keys, about 3 in 100 million for a million, and a new row whose key a recorded row shares is refused as merged, never counted twice; the record grows by 16 hex digits, 24 bytes as saved, per item row merged, about 24 MB for a million, which every command that loads the stats file reads and checks, not only `calibrate`: in one measurement 1,000,000 keys saved as 24,000,139 bytes, 24,000,025 more than with none, and `Stats.load` read them in 0.34 s; it holds no item, task or model as text, but a key can be checked against a guessed row, so it hides nothing a reader can guess. Rows with no item and run lines have no key, so a results file of them changed in place still merges whole, its trials or runs counted again, as at v1.1005; a row repeated in one results file, which counts twice, is recorded once and refused in any later file; and a row of task `t` with `slice` `s` and a later row of task `t@s` for the same item and model have two keys, though both count a trial under `t@s` (4.3 v1.511), so the later one counts again.',
    "  - v1.1006 code: `_item_key(row)` (model_routing/stats.py) returns a row's key or None; `Stats` holds the keys in a set beside v1.990's list; `_cmd_calibrate` (model_routing/cli.py) calls it on the rows it merges (10 v1.1006); `calibrate_from_results` records nothing, as at v1.990, so a caller who merges rows in code records no key; `model_routing.__all__` is unchanged.",
]
ITEMS_10 = [
    '  - v1.1006 changed file (row CAL8, SCOUT iter 960; 4.3 v1.1006): to v1.1005 a merged results file in which a line was changed in place merged whole again, every row counted a second time with exit 0, since neither the file nor any prefix of it ending on a line feed hashes to a digest the stats file records (v1.990, v1.999): 36 of 40 became 71 of 80 for a file of 40 rows with one `correct` value flipped, at line 1, 21 or 40.',
    '  - v1.1006 check: right after v1.999\'s search, and after its `ValueError` line, `calibrate` takes the 4.3 v1.1006 key of each row it would merge, every row of the file or, after a merged prefix, the rows after line K (v1.999). When the stats file records any of them the run exits 2 with one line on stderr, `error: RESULTS holds rows merged into STATS already (N of them; the first task T, model M, item I, rerun R), so calibrating it would count them twice; to add new rows, calibrate a file of them alone, and to change a merged row, calibrate every results file into a new stats file`, RESULTS and STATS the paths as given, N the number of those rows whose key is recorded, T, M and I the first such row\'s `task`, `model` and `item` as Python\'s `repr` gives them and R its rerun, 0 when it has none, with nothing on stdout and neither the stats file nor the `--outcomes` FILE created or changed. Otherwise the run merges as before and records each key of those rows, once, in the Stats it saves, so the stats file gains `"results_items"` (4.3 v1.1006), and its stdout and stderr are v1.1005\'s.',
    "  - v1.1006 the example: the 40 rows give 36 of 40, 0.7695, and a stats file recording their digest and 40 keys; with one `correct` value flipped in place, at line 1, 21 or 40, the same command exits 2 with v1.1006's line, N being 40 and the first row line 1's, and the stats file's bytes unchanged. With 10 rows of new items appended instead, the file merges its 10 new rows by v1.999 and records 50 keys; a results file of 40 other items merges whole and records 80; a later results file holding one row of a merged item, whatever its label, is refused with N being 1.",
    "  - v1.1006 earlier words: v1.999 limits' four cases in which a grown file `still merges whole, its earlier rows counted again` (it is gzip-compressed, a line of its merged part was edited, removed or moved, the merged file's last line had no line end, its line ends changed), the four `merging whole` cases of v1.999's tests item, v1.999 unchanged's `a file no prefix of which the stats file records ... merges whole` and 4.3 v1.990 Stated limits' `its gzip-compressed twin (8.2 v1.967) or a copy with other line ends is another file and merges` hold from v1.1006 only for rows with no key and for a stats file that records none, one written before v1.1006 say: where the merged rows carry items, such a file is refused by v1.1006's check, since its merged rows' keys are recorded, where v1.999 merged it whole. tests/test_calibrate_grown_v1_999.py runs v1.999's four cases on a stats file without v1.1006's list, as v1.990 to v1.1005 write it, and tests/test_cli_gzip_inputs_v1_967.py calibrates a gzip twin into a stats file of its own.",
    "  - v1.1006 unchanged: v1.990's check comes first, so an unchanged results file is refused with v1.990's line; v1.999's prefix and its `ValueError` line; a file no row of which the stats file records merges whole; a stats file that records no key, one written before v1.1006, the demo's `stats.json` or one saved from Stats built in code, refuses nothing by this check; every other message and output, so every README transcript and evidence file; `model_routing.__all__`.",
    "  - v1.1006 not chosen: a digest per line, which the row allowed, names a line's bytes, so a file whose label was put right would be found by its other lines, but so would two results files of item-less rows that share a line, and the relabeled line itself would match nothing; rebuilding the stats file from every results file, the row's other way, needs files the stats file does not hold. The key of 4.3 v1.1006 names the trial, so the relabeled row itself is found, under any line order, spacing or key order.",
    '  - v1.1006 tests (tests/test_calibrate_changed_v1_1006.py): the example\'s three cases refused with the line, exit 2, nothing on stdout, the stats file\'s bytes the first run\'s, pinned whole with its 40 keys, and no `--outcomes` FILE made; a grown file merging its 10 new rows with v1.999\'s line and recording 50 keys; an unchanged file refused with v1.990\'s line; a file of other items merging whole, 72 of 80, with 80 keys; one repeated row of a merged item refused with N being 1, and a plain row of an item whose rerun 0 is merged refused too; v1.999\'s four whole-merge cases refused; a stats file without the list, and item-less rows, merging whole as at v1.1005; `.record_items`, `.results_items`, `.merge`, `Stats.load` and `.save` on each case; `_item_key` on each row kind, a model `7` and `"7"` apart; the two key hashes listed in tests/test_decision_hash_pins.py\'s `NO_BOUND`; and the spec, CHANGELOG and Status lines.',
]
LINE = "- v1.1006 (2026-12-17): spec, code and tests (4.3, 10, row CAL8). A stats file records a key for each item row `calibrate` merged, and `calibrate` refuses a results file holding a row whose key it records, exit 2, naming the file, where v1.1005 merged a file with one label changed in place whole again, 71 of 80 trials for 40 rows. A stats file written before v1.1006 loads and merges as before, and every other message is v1.1005's."
CLAUSE = 'v1.1006, spec, code and tests: a stats file records a key per item row `calibrate` merged, and `calibrate` refuses a results file holding a recorded row, exit 2, where v1.1005 merged a file with one label changed in place whole again (row CAL8)'


def test_design_4_3_holds_v1_1006_after_v1_1040():
    # named test_design_4_3_holds_v1_1006_after_v1_1004_and_ends_the_section until v1.1011 (row CAL8a),
    # whose items end the section, test_design_4_3_holds_v1_1006_after_v1_1004 until v1.1031 (row STATS2),
    # whose items come between v1.1004's and these, and test_design_4_3_holds_v1_1006_after_v1_1031 until
    # v1.1033 (row DOC113), whose items come between v1.1031's and these, and
    # test_design_4_3_holds_v1_1006_after_v1_1033 until v1.1040 (row STATS1d), whose items come between
    # v1.1033's and these
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("### 4.3 "):text.index("### 4.4 ")].split("\n")
    [at] = [i for i, x in enumerate(lines)
            if x.startswith("  - v1.1040 tests (tests/test_stats_save_where_v1_1040.py): ")]  # v1.1040 (row STATS1d)
    assert lines[at + 1:at + 1 + len(ITEMS_43)] == ITEMS_43
    assert lines[at + 1 + len(ITEMS_43)].startswith("- v1.1011 items that are no string (row CAL8a, ")  # from v1.1011
    for x in ITEMS_43:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_design_10_holds_v1_1006_after_v1_1005_under_calibrate():
    # from v1.1007 (row CAL6e) v1.1007's items follow, where v1.603's bullet did
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    # from v1.1038 (row CAL6d) v1.1038's tests item stands between v1.1005's tests item and these
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1038 tests (row CAL6d, review iter-958 should-fix 1 and 2, nit 1; 10 v1.1003): ")]
    assert lines[at - 1].startswith("  - v1.1005 tests (tests/test_calibrate_removal_words_v1_1005.py): ")
    assert lines[at + 1:at + 1 + len(ITEMS_10)] == ITEMS_10
    assert lines[at + 1 + len(ITEMS_10)].startswith("  - v1.1007 own ID (row CAL6e, SCOUT iter 960; 10 v1.1002): ")
    for x in ITEMS_10:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1
    [check] = [x for x in ITEMS_10 if x.startswith("  - v1.1006 check: ")]
    spec = REFUSAL.replace("{results}", "RESULTS").replace("{stats}", "STATS").replace("{n}", "N")
    spec = spec.replace("{task!r}", "T").replace("{model!r}", "M").replace("{item!r}", "I").replace("{rerun}", "R")
    assert ("`error: " + spec + "`") in check


def test_the_changelog_holds_v1_1006_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1006_and_the_status_line_leads_with_it until v1.1007 (row CAL6e),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1006_and_its_clause_comes_second_in_the_status_line until v1.1010 (row CAL7c),
    # whose clause pushed v1.1005's off, so v1.1006's was the line's last, and
    # test_the_changelog_holds_v1_1006_and_its_clause_ends_the_status_line until v1.1011 (row CAL8a), whose
    # clause pushed v1.1006's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-199] == LINE
    assert changelog[-200].startswith("- v1.1005 (2026-12-17): ")
    assert sum(x.startswith("- v1.1006 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1006, " not in status and "(row CAL8)" not in status  # from v1.1011 (row CAL8a)
    assert "; v1.1005, " not in status and "(row DOC112)" not in status  # from v1.1010 (row CAL7c)
    assert "; v1.1002, " not in status and "(row CAL6a)" not in status  # from v1.1007 (row CAL6e)
    assert "; v1.1001, " not in status and "(row CAL6)" not in status  # v1.1006's clause pushed v1.1001's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
