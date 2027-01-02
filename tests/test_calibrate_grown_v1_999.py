"""DESIGN 10 v1.999 (row CAL5, SCOUT iter 950): `calibrate` merges only the lines a results file gained after a
merged one.

To v1.998 v1.990's record named a results file's bytes whole, so a labeled file that grew by lines appended after it
was merged was another file, and `calibrate` on it merged every row again with exit 0: 36 of 40, then 82 of 90 for a
file of 50 rows. From v1.999, when the file's first bytes up to a line feed hash to a digest the stats file records,
only the rows after them are merged, stdout says so in one more line, and `--outcomes` still appends a record per row
of the whole file under its digest. Committed ahead of the code (v1.999 red commit).

This file hashes input files to name them, by `hashlib.sha256`, so the moved-z gate (4.3 v1.715) reruns it with `z`
moved; it pins no output by a hash, and the four-decimal bounds it pins hold there.

From v1.1000 (row STATS1) v1.1000's CHANGELOG line follows v1.999's and its Status clause leads, so the Status test
says v1.999's clause comes second. From v1.1006 (row CAL8) the four whole-merge cases run on a stats file without
v1.1006's `"results_items"`, as v1.990 to v1.1005 write it, since with it v1.1006 refuses each
(tests/test_calibrate_changed_v1_1006.py).
"""

import ast
import contextlib
import gzip
import hashlib
import io
import json
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main
from model_routing.stats import Stats, calibrate_from_results

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def rows(start, stop, wrong=()):
    return [{"task": "t", "model": "v/a", "item": f"i{n}", "correct": n not in wrong} for n in range(start, stop)]


def text(some, end="\n"):
    return "".join(json.dumps(row) + end for row in some)


FIRST = rows(0, 40, wrong=(3, 13, 23, 33))  # 36 correct, the example's 40 rows
MORE = rows(40, 50)  # 10 more, all correct
LAST = rows(50, 60)


def calibrate(results, stats, *extra):
    return run(["calibrate", "--results", str(results), "--stats", str(stats), *extra])


def counts(stats):
    return Stats.load(stats).get("t", "v/a")


def recorded(stats):
    return Stats.load(stats).results_sha256()


def hexdigest(data):
    return hashlib.sha256(data).hexdigest()


def merged_line(results, k, size, held):
    return (f"merged {results} from line {k + 1}: lines 1 to {k}, its first {size} bytes, are merged already "
            f"(results sha256 {held})\n")


def fresh(tmp_path, data, name):
    """The stdout and stats rows of one run on ``data`` into a stats file not yet written, in a folder of its own."""
    folder = tmp_path / name
    folder.mkdir()
    (folder / "r.jsonl").write_bytes(data)
    code, out, err = calibrate(folder / "r.jsonl", folder / "s.json")
    assert code == 0 and err == ""
    return out, json.loads((folder / "s.json").read_text(encoding="utf-8"))["stats"], folder / "s.json"


# --- the command ------------------------------------------------------------------------------------------------

def test_the_example_s_second_run_merges_only_the_ten_rows_after_the_first_forty(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(FIRST), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (36, 40) and "0.7695" in out
    first = results.read_bytes()
    [d1] = recorded(stats)
    results.write_text(text(FIRST + MORE), encoding="utf-8")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "")
    assert counts(stats) == (46, 50)
    assert recorded(stats) == (d1, hexdigest(results.read_bytes()))
    whole_out, whole_rows, whole_stats = fresh(tmp_path, results.read_bytes(), "whole")
    assert out == whole_out.replace(str(whole_stats), str(stats)) + merged_line(results, 40, len(first), d1)
    assert [x for x in out.split("\n") if x.startswith("t ")][0].split()[2:] == ["46", "50", "0.8116"]
    assert json.loads(stats.read_text(encoding="utf-8"))["stats"] == whole_rows
    second = results.read_bytes()
    d2 = recorded(stats)[1]
    results.write_text(text(FIRST + MORE + LAST), encoding="utf-8")  # a third run reads from the second's prefix
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (56, 60)
    assert out.endswith(f"\nwrote {stats}\n" + merged_line(results, 50, len(second), d2))
    assert recorded(stats) == (d1, d2, hexdigest(results.read_bytes()))


def test_with_outcomes_each_digest_keeps_a_record_per_row_of_its_whole_file(tmp_path):
    results, stats, outcomes = tmp_path / "r.jsonl", tmp_path / "s.json", tmp_path / "o.jsonl"
    results.write_text(text(FIRST), encoding="utf-8")
    assert calibrate(results, stats, "--outcomes", str(outcomes))[0] == 0
    first = results.read_bytes()
    results.write_text(text(FIRST + MORE), encoding="utf-8")
    code, out, err = calibrate(results, stats, "--outcomes", str(outcomes))
    assert (code, err) == (0, "") and counts(stats) == (46, 50)
    d1, d2 = recorded(stats)
    assert d1 == hexdigest(first) and d2 == hexdigest(results.read_bytes())
    held = [json.loads(x) for x in outcomes.read_text(encoding="utf-8").splitlines()]
    assert len(held) == 90
    assert [r["dataset_sha256"] for r in held] == [d1] * 40 + [d2] * 50
    assert [r["item"] for r in held[40:]] == [f"i{n}" for n in range(50)]
    assert out.endswith(f"\nwrote {stats}\n" + merged_line(results, 40, len(first), d1)
                        + f"appended 50 outcomes to {outcomes}, dataset_sha256 {d2}\n")


def test_a_grown_file_run_again_is_refused_with_v1_990_s_line(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(FIRST), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    results.write_text(text(FIRST + MORE), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    before = stats.read_bytes()
    code, out, err = calibrate(results, stats)
    assert (code, out) == (2, "") and stats.read_bytes() == before
    assert err == (f"error: {results} is merged into {stats} already (results sha256 "
                   f"{hexdigest(results.read_bytes())}), so calibrating it again would count its trials twice\n")


def _changed_first(first_text):
    edited = dict(FIRST[0], correct=False)
    return text([edited] + FIRST[1:] + MORE).encode("utf-8")


WHOLE = {
    "first line changed": (text(FIRST).encode("utf-8"), _changed_first, (81, 90)),
    "gzip-compressed": (gzip.compress(text(FIRST).encode("utf-8"), mtime=0),
                        lambda b: b + gzip.compress(text(MORE).encode("utf-8"), mtime=0), (82, 90)),
    "no last line end": (text(FIRST).encode("utf-8")[:-1], lambda b: b + b"\n" + text(MORE).encode("utf-8"), (82, 90)),
    "other line ends": (text(FIRST, "\r\n").encode("utf-8"), lambda b: text(FIRST + MORE).encode("utf-8"), (82, 90)),
}


@pytest.mark.parametrize("case", sorted(WHOLE))
def test_a_file_no_recorded_prefix_of_which_ends_on_a_line_feed_merges_whole(tmp_path, case):
    first, grow, after = WHOLE[case]
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_bytes(first)
    assert calibrate(results, stats)[0] == 0 and counts(stats) == (36, 40)
    doc = json.loads(stats.read_text(encoding="utf-8"))
    doc.pop("results_items", None)  # from v1.1006 (row CAL8): as v1.990 to v1.1005 write it
    stats.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    results.write_bytes(grow(first))
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == after
    assert out.endswith(f"\nwrote {stats}\n") and "\nmerged " not in out
    assert recorded(stats) == (hexdigest(first), hexdigest(results.read_bytes()))


def test_a_stats_file_with_no_record_merges_whole_and_one_with_the_prefix_s_digest_alone_merges_the_rest(tmp_path):
    results = tmp_path / "r.jsonl"
    results.write_text(text(FIRST + MORE), encoding="utf-8")
    bare, held = tmp_path / "bare.json", tmp_path / "held.json"
    calibrate_from_results(FIRST).save(bare)  # as before v1.990, or Stats built in code: no record
    old = calibrate_from_results(FIRST)
    prefix = text(FIRST).encode("utf-8")
    old.record_results(hexdigest(prefix))  # as v1.990 to v1.998 write it
    old.save(held)
    code, out, err = calibrate(results, bare)
    assert (code, err) == (0, "") and counts(bare) == (82, 90) and "\nmerged " not in out
    code, out, err = calibrate(results, held)
    assert (code, err) == (0, "") and counts(held) == (46, 50)
    assert out.endswith(merged_line(results, 40, len(prefix), hexdigest(prefix)))


def test_blank_lines_and_crlf_line_ends_count_in_k(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    head = text(FIRST[:10], "\r\n") + "\r\n" + text(FIRST[10:], "\r\n")  # 41 lines, one blank
    results.write_bytes(head.encode("utf-8"))
    assert calibrate(results, stats)[0] == 0 and counts(stats) == (36, 40)
    [d1] = recorded(stats)
    results.write_bytes((head + text(MORE, "\r\n")).encode("utf-8"))
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (46, 50)
    assert out.endswith(merged_line(results, 41, len(head.encode("utf-8")), d1))


def test_a_rerun_after_the_prefix_of_an_item_whose_rerun_0_is_in_it_is_refused(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    zero = {"task": "t", "model": "v/a", "item": "x", "rerun": 0, "correct": True}
    one = {"task": "t", "model": "v/a", "item": "x", "rerun": 1, "correct": True}
    results.write_text(text([zero]), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    [d1] = recorded(stats)
    calibrate_from_results([zero, one])  # the whole file passes
    with pytest.raises(ValueError) as caught:
        calibrate_from_results([one])
    assert "rerun rows but no rerun 0" in str(caught.value)
    results.write_text(text([zero, one]), encoding="utf-8")
    before = stats.read_bytes()
    code, out, err = calibrate(results, stats)
    assert (code, out) == (2, "") and stats.read_bytes() == before
    assert err == f"error: {results} from line 2, after lines 1 to 1 merged already (results sha256 {d1}): {caught.value}\n"


def test_a_file_grown_by_a_blank_line_alone_exits_0_with_its_counts_unchanged(tmp_path):
    results, stats = tmp_path / "r.jsonl", tmp_path / "s.json"
    results.write_text(text(FIRST), encoding="utf-8")
    assert calibrate(results, stats)[0] == 0
    first = results.read_bytes()
    [d1] = recorded(stats)
    results.write_bytes(first + b"\n")
    code, out, err = calibrate(results, stats)
    assert (code, err) == (0, "") and counts(stats) == (36, 40)
    assert out.endswith(merged_line(results, 40, len(first), d1))
    assert recorded(stats) == (d1, hexdigest(first + b"\n"))


# --- _merged_prefix -------------------------------------------------------------------------------------------------

A, B, C = b'{"k": 1}\n', b'{"k": 2}\n', b'{"k": 3}\n'


def prefix_of(tmp_path, data, held):
    path = tmp_path / "r.jsonl"
    path.write_bytes(data)
    return cli._merged_prefix(path, hexdigest(data), tuple(held))


def test_merged_prefix_takes_the_longest_recorded_prefix_that_ends_on_a_line_feed(tmp_path):
    data = A + B + C
    assert prefix_of(tmp_path, data, [hexdigest(A), hexdigest(A + B)]) == (len(A + B), 2, 2, hexdigest(A + B))
    assert prefix_of(tmp_path, data, [hexdigest(A + B), hexdigest(A)]) == (len(A + B), 2, 2, hexdigest(A + B))
    assert prefix_of(tmp_path, data, [hexdigest(A)]) == (len(A), 1, 1, hexdigest(A))
    assert prefix_of(tmp_path, A + b"\n" + B, [hexdigest(A + b"\n")]) == (len(A) + 1, 2, 1, hexdigest(A + b"\n"))


@pytest.mark.parametrize("case", ["no record", "only the whole file", "a prefix not on a line feed", "a lone CR",
                                  "the empty prefix", "gzip start", "changed since hashed"])
def test_merged_prefix_is_none(tmp_path, case):
    data = A + B
    path = tmp_path / "r.jsonl"
    if case == "no record":
        held = ()
    elif case == "only the whole file":
        held = (hexdigest(data),)
    elif case == "a prefix not on a line feed":
        held = (hexdigest(A[:-1]),)
    elif case == "a lone CR":
        data = A[:-1] + b"\r" + B
        held = (hexdigest(A[:-1] + b"\r"),)
    elif case == "the empty prefix":
        held = (hexdigest(b""),)
    elif case == "gzip start":
        data = b"\x1f\x8b" + A + B
        held = (hexdigest(b"\x1f\x8b" + A),)
    else:
        held = (hexdigest(A),)
    path.write_bytes(data)
    digest = hexdigest(data) if case != "changed since hashed" else hexdigest(data + C)
    assert cli._merged_prefix(path, digest, held) is None
    if case == "gzip start":  # the same bytes without the two first ones find their prefix
        path.write_bytes(A + B)
        assert cli._merged_prefix(path, hexdigest(A + B), (hexdigest(A),)) == (len(A), 1, 1, hexdigest(A))


def test_the_search_comes_right_after_v1_990_s_check():
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    [func] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_calibrate"]
    texts = [ast.unparse(n) for n in func.body]
    [at] = [i for i, n in enumerate(func.body)
            if isinstance(n, ast.If) and ast.unparse(n.test) == "digest in existing.results_sha256()"]
    assert texts[at + 1] == "prefix = _merged_prefix(Path(args.results), digest, existing.results_sha256())"
    assert texts[at + 2].startswith("if prefix is not None:")
    assert texts[at + 3] == ("keys = _new_item_keys(rows if prefix is None else rows[prefix[2]:], existing, args)")  # v1.1006
    assert texts[at + 4] == "merged = existing.merge(new)"  # texts[at + 3] until v1.1006 (row CAL8)


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.999 grown file (row CAL5, SCOUT iter 950; 10 v1.990): to v1.998 v1.990's record named a results file's bytes whole, so a labeled file that grew by lines appended after it was merged was another file, and `calibrate` on it merged every row again, the earlier ones a second time, with exit 0: 40 rows of one task and model, 36 correct, give 36 of 40, `lower_bound_95` 0.7695, and with 10 more rows, all correct, appended to the same file the same command gave 82 of 90, 0.8343, where the file holds 50 rows, 46 correct, so a task's `min_samples` of 50 was met on rows counted twice.",
    "  - v1.999 check: right after v1.990's check, when the stats file records at least one digest and the results file is not gzip-compressed (its first two bytes are not 0x1f 0x8b, 8.2 v1.966), `calibrate` reads the results file's bytes again and, when they still hash to v1.990's digest, finds the longest prefix of them that ends on a line feed (the byte 0x0a), is shorter than the file and has a sha256 the stats file records. With one, of N bytes and K lines as the reader counts them (8.2: `\\r\\n`, `\\r` and `\\n` each end one line), the file reads as that merged file and the lines after it: every check of v1.602, v1.723, v1.968, v1.990 and v1.994 to v1.997 still reads the whole file, as `--outcomes` does (v1.999 outcomes), but the Stats merged into the stats file is `calibrate_from_results` of the rows after line K alone, so no row of lines 1 to K counts a trial or a run again. A `ValueError` it raises exits 2 with one line on stderr, `error: RESULTS from line L, after lines 1 to K merged already (results sha256 HEX): MESSAGE`, L being K + 1, HEX the prefix's digest and MESSAGE the error's, with nothing on stdout and no file created or changed: since the rows after line K are calibrated as rows of their own, an item whose `rerun` 0 row is in lines 1 to K and a later rerun after them is refused with its `rerun rows but no rerun 0` message. Otherwise the run records the whole file's digest as at v1.990 and saves the stats file, and stdout is v1.998's with one line more right after `wrote STATS`: `merged RESULTS from line L: lines 1 to K, its first N bytes, are merged already (results sha256 HEX)`.",
    "  - v1.999 outcomes: with `--outcomes FILE` the run still appends one record per row of the whole file under the whole file's digest, as at v1.998, not one per row after line K, since `pair_outcomes` (4.7 v1.603) reads one digest's records, so each digest's records stay a whole labeled file's and `promote --dataset-sha256 HEX` with the grown file's digest pairs every item of it: FILE then holds the earlier run's records under the earlier digest and this run's under the new one, 40 and 50 in the example, and 4.7 v1.602's repeated item stands. Row CAL5 asked for the rows after line K alone, which would leave the grown file's digest naming 10 of its 50 items.",
    "  - v1.999 record: no stats file key and no `Stats` method is added, since the prefix is found by hashing the file's bytes at each of its line feeds and asking whether the stats file records that digest, so a stats file written by v1.990 to v1.998 finds a grown file's merged prefix too, and every stats file `calibrate` writes keeps v1.998's bytes for the same rows. A stats file that records no digest, one written before v1.990 or the demo's `stats.json` say, finds none, and the file merges whole, as at v1.998.",
    "  - v1.999 limits: the prefix must be byte for byte a file the stats file records, ending on a line feed, so a grown file still merges whole, its earlier rows counted again, when it is gzip-compressed, whose bytes end no line on a line feed; when a line of its merged part was edited, removed or moved; when the merged file's last line had no line end; and when its line ends changed, a copy with `\\r\\n` for `\\n` say; a lone `\\r` ends a line for the reader but no prefix. So v1.990's Stated limits' `a results file with one more line ... is another file and merges` holds from v1.999 only for such a file. The rows after line K are calibrated with no regard to those before, so the checks that compare rows (4.3 v1.667's reruns) compare them among themselves. The search hashes the file once more and takes one digest at each line feed, so a file of many lines costs one more pass over its bytes, and none where the stats file records no digest.",
    "  - v1.999 unchanged: a results file the stats file records whole is refused with v1.990's line; a file no prefix of which the stats file records, and every file when it records none, merges whole with v1.998's stdout, stderr and stats file; every other message and output, so every README transcript and evidence file; `Stats` and its file; `model_routing.__all__`.",
    "  - v1.999 code: `_cmd_calibrate` (model_routing/cli.py) calls `_merged_prefix(Path(RESULTS), digest, existing.results_sha256())` right after v1.990's check and, when it returns `(N, K, P, HEX)`, calibrates `rows[P:]`, P being the number of rows in lines 1 to K, raising v1.999's line on a `ValueError`, and prints v1.999's line after `wrote`; `_merged_prefix(path, digest, held)` returns None when `held` is empty, the file is gzip-compressed, its bytes no longer hash to `digest` or no prefix is found, else the longest prefix's bytes N, its lines K, its rows P, counted by monitor.py's `_numbered_lines` over those bytes, and its digest; no other function changes.",
    "  - v1.999 tests (tests/test_calibrate_grown_v1_999.py): the example's second run giving 46 of 50, 0.8116, with its stdout line and both digests recorded, and a third run of 10 rows more 56 of 60 from the second's prefix; with `--outcomes`, 40 records under the first digest and 50 under the second; a grown file run again refused with v1.990's line; a file whose first line changed, a gzip-compressed grown file, a merged file with no last line end and a copy with other line ends each merging whole; a stats file with no record merging whole, and one that records only the prefix's digest, as v1.990 to v1.998 write it, merging the new rows; blank lines and `\\r\\n` line ends counted in K; a rerun across the prefix refused with its line and no file changed; a file grown by a blank line only exiting 0 with the counts unchanged; `_merged_prefix` on each case; tests/test_calibrate_workflows.py's copy test, renamed, makes its copy with a blank line before the lines, since one after them makes v1.999's grown file, whose runs count once; and the spec, CHANGELOG and Status lines.",
]
LINE = "- v1.999 (2026-12-16): spec, code and tests (10, row CAL5, SCOUT iter 950). `calibrate` reads a results file whose first bytes, up to a line feed, hash to a digest the stats file records as that merged file and the lines after it, and merges only the rows after it, with one stdout line saying so, where v1.998 merged every row again with exit 0; `--outcomes` still appends a record per row of the whole file. Every other message and output is v1.998's."
CLAUSE = 'v1.999, spec, code and tests: `calibrate` on a results file that grew by lines after one the stats file records merges only the lines after it, so a labeled file that grew is not counted again from its first line, where v1.998 merged every row again with exit 0 (row CAL5)'


def test_design_10_holds_v1_999_after_v1_997_under_calibrate():
    # from v1.1001 (row CAL6) v1.1001's sub-bullets follow, where v1.603's bullet did, and from v1.1048 (row CAL5a)
    # v1.1048's tests item comes between
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.997 tests (tests/test_calibrate_regular_v1_997.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1048 tests (row CAL5a, review iter-951 note g; 10 v1.999, "
                                                 "v1.723): ")
    assert lines[at + 2 + len(ITEMS)].startswith("  - v1.1001 lock (row CAL6, SCOUT iter 950; 10 v1.999, 4.3 v1.1000): ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_changelog_holds_v1_999_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_999_and_the_status_line_leads_with_it until v1.1000 (row STATS1),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_999_and_its_clause_comes_second_in_the_status_line until v1.1003 (row CAL6b),
    # whose clause pushed v1.998's off, so v1.999's was the line's last, and
    # test_the_changelog_holds_v1_999_and_its_clause_ends_the_status_line until v1.1004 (row STATS1b), whose
    # clause pushed v1.999's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-206] == LINE
    assert changelog[-207].startswith("- v1.998 (2026-12-16): ")
    assert sum(x.startswith("- v1.999 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.999, " not in status and "(row CAL5)" not in status and CLAUSE not in status  # from v1.1004
    assert "; v1.998, " not in status and "(row SAME1)" not in status  # from v1.1003 (row CAL6b)
    assert "; v1.995, " not in status and "(row CAL3b)" not in status  # from v1.1000 (row STATS1)
    assert "; v1.994, " not in status and "(row CAL3)" not in status  # v1.999's clause pushed v1.994's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
