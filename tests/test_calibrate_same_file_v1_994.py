"""DESIGN 10 v1.994 (row CAL3, review iter-944 should-fix 2): `calibrate --outcomes FILE` finds a hard link.

To v1.993 v1.602's check of a FILE that names the results or the stats file, and v1.723's of one that names the
workflows file, compared the paths once each was resolved, and `Path.resolve()` follows a symbolic link but not a
hard link, so a FILE that was a second hard link to one of those files passed, and the run appended its outcome lines
to that file with exit 0, leaving a stats or workflows file no reader takes. From v1.994 each comparison also refuses
FILE when the two paths exist and are one file by `os.path.samefile`, with the line a FILE naming it gives. Committed
ahead of the code (v1.994 red commit).

From v1.995 (row CAL3b) v1.995's CHANGELOG line follows v1.994's, its Status clause leads, its sub-bullets follow
v1.994's in 10's calibrate bullet and v1.994's check sentence gains its clause, and `_folded_name` follows
`_same_file` in v1.602's comparison, so the Status test says v1.994's clause comes second, the spec test reads
v1.995's first sub-bullet after v1.994's tests and the comparison pin reads v1.994's text as its head.

From v1.998 (row SAME1), which lifts v1.994's not-in-this-version sub-bullet, that sub-bullet points to v1.998's
sub-bullets, and v1.998's Status clause pushed v1.993's off, so the Status test says v1.994's clause ends the line.

From v1.999 (row CAL5) v1.999's Status clause pushed v1.994's off, so the Status test says it has left the line.

From v1.1072 (row CAL3a, review iter-945 should-fix 2 and 3, nit 1) v1.994's check line says a FILE a folding volume
reads as an existing results, stats or workflows file is refused too, and its tests line names the comparison pin, so
the spec test reads both lines as v1.1072 wrote them; tests/test_calibrate_folded_same_file_v1_1072.py pins the case.
"""

import ast
import gzip
import os
from pathlib import Path

import pytest

from model_routing import Stats, load_records, load_workflows
from test_cli_gzip_outcomes_v1_968 import RESULTS, first_outcomes, jsonl, run, snapshot
from test_cli_gzip_outcomes_v1_969 import outcomes_block

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
WORKFLOWS = b'{"workflows": []}'


def calibrate(folder, results, outcomes, workflows=None):
    args = ["calibrate", "--results", str(results), "--stats", str(folder / "stats.json")]
    if workflows is not None:
        args += ["--workflows", str(workflows)]
    return run(args + ["--outcomes", str(outcomes)])


def names_results_or_stats(path):
    return f"error: --outcomes {path} names the results or the stats file\n"


# --- a hard link is refused -------------------------------------------------------------------------------------

def test_a_hard_link_to_the_stats_file_is_refused_and_no_file_changes(tmp_path):
    first = tmp_path / "first.jsonl"
    first.write_bytes(jsonl(RESULTS[:4]))
    assert run(["calibrate", "--results", str(first), "--stats", str(tmp_path / "stats.json")])[0] == 0
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))  # another digest, so v1.990's check does not refuse it
    link = tmp_path / "outcomes.jsonl"
    os.link(tmp_path / "stats.json", link)
    before = snapshot(tmp_path)
    code, out, err = calibrate(tmp_path, results, link)
    assert (code, out, err) == (2, "", names_results_or_stats(link))
    assert snapshot(tmp_path) == before and os.path.samefile(tmp_path / "stats.json", link)
    assert Stats.load(tmp_path / "stats.json").items() == Stats.load(link).items()  # still a stats file


def test_a_hard_link_to_the_results_file_is_refused_and_no_stats_file_is_written(tmp_path):
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    link = tmp_path / "outcomes.jsonl"
    os.link(results, link)
    before = snapshot(tmp_path)
    code, out, err = calibrate(tmp_path, results, link)
    assert (code, out, err) == (2, "", names_results_or_stats(link))
    assert snapshot(tmp_path) == before and not (tmp_path / "stats.json").exists()
    assert load_records(results) == RESULTS


def test_a_hard_link_to_a_gzip_results_file_gets_the_results_line_not_the_gzip_line(tmp_path):
    results = tmp_path / "results.jsonl.gz"
    results.write_bytes(gzip.compress(jsonl(RESULTS), mtime=0))
    link = tmp_path / "outcomes.jsonl.gz"
    os.link(results, link)
    before = snapshot(tmp_path)
    code, out, err = calibrate(tmp_path, results, link)
    assert (code, out, err) == (2, "", names_results_or_stats(link))  # v1.723's order: before v1.968's check
    assert snapshot(tmp_path) == before and not (tmp_path / "stats.json").exists()


def test_a_hard_link_to_the_workflows_file_is_refused_and_no_file_changes(tmp_path):
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    workflows = tmp_path / "workflows.json"
    workflows.write_bytes(WORKFLOWS)
    link = tmp_path / "outcomes.jsonl"
    os.link(workflows, link)
    before = snapshot(tmp_path)
    code, out, err = calibrate(tmp_path, results, link, workflows=workflows)
    assert (code, out, err) == (2, "", f"error: --outcomes {link} names the workflows file\n")
    assert snapshot(tmp_path) == before and not (tmp_path / "stats.json").exists()
    assert load_workflows(workflows) == load_workflows(link)  # still a workflows file


# --- a FILE that is none of them is appended to ----------------------------------------------------------------

@pytest.mark.parametrize("kind", ["plain", "missing", "symlink"])
def test_a_file_that_is_none_of_them_is_appended_to(tmp_path, kind):
    expected = first_outcomes(tmp_path)
    (tmp_path / "run").mkdir()
    folder = tmp_path / "run"
    results = folder / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    outcomes = folder / "outcomes.jsonl"
    target = outcomes
    if kind == "plain":
        outcomes.write_bytes(b"")
    elif kind == "symlink":
        target = folder / "other.jsonl"
        target.write_bytes(b"")
        os.symlink(target, outcomes)
    code, out, err = calibrate(folder, results, outcomes)
    assert (code, err) == (0, "")
    assert out.split("\n")[-2].startswith(f"appended {len(RESULTS)} outcomes to {outcomes}, dataset_sha256 ")
    assert target.read_bytes() == expected
    assert outcomes.is_symlink() is (kind == "symlink")


# --- the helper and its two calls -------------------------------------------------------------------------------

def test_same_file_finds_a_hard_link_and_a_symbolic_link_and_nothing_else(tmp_path):
    from model_routing.cli import _same_file
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"x")
    b.write_bytes(b"x")  # the same bytes, another file
    hard, soft, missing = tmp_path / "hard", tmp_path / "soft", tmp_path / "missing"
    os.link(a, hard)
    os.symlink(a, soft)
    assert _same_file(a, hard) and _same_file(hard, a) and _same_file(soft, a) and _same_file(a, a)
    assert not _same_file(a, b) and not _same_file(a, missing) and not _same_file(missing, a)
    assert not _same_file(missing, missing)  # no file to stat: v1.993's resolved comparison decides
    assert _same_file(a, missing, b, hard) and not _same_file(a, missing, b) and not _same_file(a)


def test_each_resolved_comparison_gains_a_same_file_call():
    body = outcomes_block()
    texts = [ast.unparse(n.test) for n in body if isinstance(n, ast.If)]
    [results] = [x for x in texts if "_resolved(args.results)" in x]
    [workflows] = [x for x in texts if "_resolved(args.workflows)" in x]
    assert results.startswith("_resolved(outcomes_path) in (_resolved(args.results), _resolved(stats_path)) or "
                              "_same_file(outcomes_path, Path(args.results), stats_path)")  # v1.995 adds a third
    assert workflows == ("args.workflows is not None and (_resolved(outcomes_path) == _resolved(args.workflows) "
                         "or _same_file(outcomes_path, Path(args.workflows)))")


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.994 same file (row CAL3, review iter-944 should-fix 2; 10 v1.602 and v1.723): to v1.993 v1.602's check of a FILE that names the results or the stats file, and v1.723's of one that names the workflows file, compared the paths once each was resolved (`Path.resolve()`), which follows a symbolic link but not a hard link, so a FILE that is a second hard link to one of those files passed: the run exited 0 and appended its outcome lines to that file, so a linked stats file, just saved, was no JSON object that `Stats.load` reads, a linked workflows file no JSON that `load_workflows` reads, and a linked results file held each of its rows' outcome records after its rows.",
    "  - v1.994 check: each of those comparisons also refuses FILE when FILE and that file both exist and are one file, by `os.path.samefile` (the same device and inode, symbolic links followed), so a FILE that is a hard link to the results, the stats or the workflows file exits 2 with the line a FILE naming it gives, `error: --outcomes FILE names the results or the stats file` or `error: --outcomes FILE names the workflows file`, at that line's place in v1.723's order, so before v1.968's gzip check, with nothing on stdout and no file created or changed. One file by `os.path.samefile` is more than a hard link, so from v1.994 a FILE that a volume folding case or Unicode normal form reads as an existing results, stats or workflows file, `--outcomes RESULTS.JSONL` beside the results file `results.jsonl` say, is refused with that file's line too, where v1.993's two resolved paths differed and the run appended its outcome lines to that file (stated at v1.1072, row CAL3a, review iter-945 should-fix 2). A pair of paths `os.stat` cannot read, a missing FILE or a stats file not yet written say, is compared by its resolved paths alone, as at v1.993, and from v1.995 a FILE and a stats file neither of which exists by their folders and names too (v1.995 check).",  # from v1.1072 (row CAL3a)
    "  - v1.994 unchanged: a FILE that is none of those files, a plain file, a missing one or a symbolic link to another file, is appended to as at v1.993, a symbolic link's lines going to the file it names; a FILE that names one of them once resolved is refused as at v1.993; every message and output, so every README transcript and evidence file; `model_routing.__all__`.",
    "  - v1.994 not in this version: the other commands that compare an output path with their inputs, `pairs` (`--out` and `--results`) and `consensus-labels` (`--out`), compare resolved paths alone, as at v1.993, and both write their files in place through the path (`_write_whole`, 10 v1.615), so an output path that is a hard link to an input passes their check there (row SAME1, which v1.998 lifts: v1.612's v1.998 sub-bullets).",  # from v1.998 (row SAME1)
    "  - v1.994 code: `_cmd_calibrate` (model_routing/cli.py) keeps v1.993's two resolved comparisons and adds to each `_same_file(FILE, ...)`, true when FILE and one of the paths it is given are one file by `os.path.samefile`, an `OSError` from it read as not; no other function changes. From v1.1101 (row CAL3d, review iter-1049 nit 3) `_same_file`'s docstring and the comment above the two comparisons name, beside a second hard link, a name a volume folding case or Unicode normal form reads as an existing file's, which comparing `Path.resolve()` values does not find either; no code changes.",  # from v1.1101 (row CAL3d)
    "  - v1.994 tests (tests/test_calibrate_same_file_v1_994.py): a FILE hard-linked to the stats file, the results file and the workflows file each refused with its line, nothing on stdout and every file's bytes unchanged, the stats file not created where it was missing; a FILE hard-linked to a gzip-compressed results file refused with v1.602's line, not the gzip line; a plain FILE, a missing FILE and a symbolic link to another file appended to with exit 0, the link still a link; `_same_file` on a hard link, a symbolic link, two files and a missing path; the two comparisons' `ast.unparse` text, each resolved comparison followed by its `_same_file` call; and the spec, CHANGELOG and Status lines. From v1.1072 (row CAL3a, review iter-945 should-fix 2 and 3, nit 1), tests/test_calibrate_folded_same_file_v1_1072.py: on a volume that folds case or Unicode normal form (each case skipped where the volume tells the two names apart), a FILE in another case or Unicode normal form than an existing results, stats or workflows file refused with that file's line, nothing on stdout and every file's bytes unchanged, the normal form case a results file whose name holds U+00E9 in NFC named as FILE in NFD, `e` and U+0301; `_same_file`'s signature, `path: Path, *others: Path`, its loop, `for other in others`, and its one call, `os.path.samefile(path, other)`, each by its `ast.unparse` text, since a comparison of `st_ino` alone would pass every other test of this file and v1.994's, their files all being on one device; and the spec, CHANGELOG and Status lines (restated at v1.1101, row CAL3d, review iter-1049 should-fix 1 and nit 1, where it said in another case alone, though v1.994's check names a Unicode normal form too, and named the call but not the signature and loop pins).",  # from v1.1072 (row CAL3a), restated at v1.1101 (row CAL3d)
]
LINE = "- v1.994 (2026-12-16): spec, code and tests (10, row CAL3, review iter-944 should-fix 2). `calibrate --outcomes FILE` also compares FILE with the results, stats and workflows files by `os.path.samefile`, so a hard link to one of them is refused with the line a FILE naming it gives, exit 2, no file changed, where v1.993 appended outcome lines to it with exit 0. Every message and output is v1.993's, so no README transcript or evidence file changes."
CLAUSE = 'v1.994, spec, code and tests: `calibrate --outcomes FILE` refuses a FILE that is a hard link to the results, stats or workflows file, as it refuses one that names it once resolved, where v1.993 appended to that file and exited 0 (row CAL3)'


def test_design_10_holds_v1_994_after_v1_993_under_calibrate():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.993 tests (tests/test_calibrate_bytes_docs_v1_993.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.995 folded name (row CAL3b, ")  # from v1.995, whose sub-bullets follow
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_changelog_holds_v1_994_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_994_and_the_status_line_leads_with_it until v1.995 (row CAL3b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_994_and_its_clause_comes_second_in_the_status_line until v1.998 (row SAME1),
    # whose clause pushed v1.993's off, so v1.994's was the line's last, and
    # test_the_changelog_holds_v1_994_and_its_clause_ends_the_status_line until v1.999 (row CAL5), whose clause
    # pushed v1.994's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-209] == LINE
    assert changelog[-210].startswith("- v1.993 (2026-12-16): ")
    assert sum(x.startswith("- v1.994 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert "; v1.994, " not in status and "(row CAL3)" not in status and CLAUSE not in status  # from v1.999
    assert "; v1.990, " not in status and "(row CAL1)" not in status  # from v1.995 (row CAL3b)
    assert "; v1.989, " not in status and "(row DOC108)" not in status  # v1.994's clause pushed v1.989's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
