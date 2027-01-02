"""DESIGN 10 v1.996 (row CAL4, review iter-946 nit 3): `calibrate --outcomes FILE` refuses a FILE it cannot append
to before any write.

To v1.995 a FILE in a missing folder, under a file, that is a folder, or that the user may not write passed every
check, so the run saved the stats file, printed its `wrote` line and then exited 2 at the append with the system's
line, the stats file holding trials whose outcome lines were never written. From v1.996 such a FILE exits 2 with
`error: --outcomes FILE cannot be appended to: REASON` after v1.968's gzip check, nothing on stdout and no file
created or changed. Committed ahead of the code (v1.996 red commit).

From v1.997 (row CAL4a) v1.997's CHANGELOG line follows v1.996's, its Status clause leads and its sub-bullets
follow v1.996's in 10's calibrate bullet, so the Status test says v1.996's clause comes second and the spec test
reads v1.997's first sub-bullet after v1.996's tests.
"""

import ast
import gzip
import os
import sys
from pathlib import Path

import pytest

from model_routing import Stats, load_records
from test_cli_gzip_outcomes_v1_968 import RESULTS, jsonl, refusal, run, snapshot
from test_cli_gzip_outcomes_v1_969 import outcomes_block

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
POSIX_USER = pytest.mark.skipif(sys.platform == "win32" or not hasattr(os, "geteuid") or os.geteuid() == 0,
                                reason="a mode that refuses a write needs a POSIX user who is not root")


def calibrate(results, stats, outcomes):
    return run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)])


def cannot(path, reason):
    return f"error: --outcomes {path} cannot be appended to: {reason}\n"


def results_in(folder, rows=RESULTS):
    results = folder / "results.jsonl"
    results.write_bytes(jsonl(rows))
    return results


def names(folder):
    """Every path under ``folder``, links and folders included, without following a link."""
    found = []
    for top, dirs, files in os.walk(folder):
        found += [os.path.relpath(os.path.join(top, n), folder) for n in dirs + files]
    return sorted(found)


def missing_folder(d):
    return d / "missing" / "out.jsonl"


def dangling_link(d):
    (d / "link").symlink_to(d / "missing" / "out.jsonl")
    return d / "link"


def under_a_file(d):
    (d / "afile").write_bytes(b"x\n")
    return d / "afile" / "out.jsonl"


def a_folder(d):
    (d / "folder").mkdir()
    return d / "folder"


def link_to_folder(d):
    (d / "folder").mkdir()
    (d / "link").symlink_to(d / "folder")
    return d / "link"


CASES = [(missing_folder, "its folder does not exist"), (dangling_link, "its folder does not exist"),
         (under_a_file, "its folder is not a folder"), (a_folder, "it is a folder"), (link_to_folder, "it is a folder")]
IDS = ["missing-folder", "dangling-link", "under-a-file", "folder", "link-to-folder"]


def first_stats(d):
    """A stats file written by calibrating another results file, so v1.990's check lets RESULTS merge."""
    other = d / "first.jsonl"
    other.write_bytes(jsonl(RESULTS[:4]))
    stats = d / "stats.json"
    assert run(["calibrate", "--results", str(other), "--stats", str(stats)])[0] == 0
    return stats


# --- a FILE it cannot append to is refused before any write ---------------------------------------------------

@pytest.mark.parametrize("stats_present", [False, True], ids=["no-stats", "stats"])
@pytest.mark.parametrize("make, reason", CASES, ids=IDS)
def test_a_file_it_cannot_append_to_is_refused_before_any_write(tmp_path, make, reason, stats_present):
    stats = first_stats(tmp_path) if stats_present else tmp_path / "stats.json"
    results = results_in(tmp_path)
    outcomes = make(tmp_path)
    before, listed = snapshot(tmp_path), names(tmp_path)
    assert calibrate(results, stats, outcomes) == (2, "", cannot(outcomes, reason))
    assert snapshot(tmp_path) == before and names(tmp_path) == listed
    assert stats.exists() is stats_present


@POSIX_USER
def test_a_read_only_file_is_refused_before_any_write(tmp_path):
    results = results_in(tmp_path)
    outcomes = tmp_path / "outcomes.jsonl"
    outcomes.write_bytes(b'{"x": 1}\n')
    outcomes.chmod(0o444)
    try:
        before, listed = snapshot(tmp_path), names(tmp_path)
        assert calibrate(results, tmp_path / "stats.json", outcomes) == (2, "", cannot(outcomes, "it is not writable"))
        assert snapshot(tmp_path) == before and names(tmp_path) == listed
    finally:
        outcomes.chmod(0o644)


@POSIX_USER
def test_a_missing_file_in_a_read_only_folder_is_refused_before_any_write(tmp_path):
    results = results_in(tmp_path)
    (tmp_path / "ro").mkdir()
    outcomes = tmp_path / "ro" / "outcomes.jsonl"
    (tmp_path / "ro").chmod(0o555)
    try:
        before, listed = snapshot(tmp_path), names(tmp_path)
        code, out, err = calibrate(results, tmp_path / "stats.json", outcomes)
        assert (code, out, err) == (2, "", cannot(outcomes, "its folder is not writable"))
        assert snapshot(tmp_path) == before and names(tmp_path) == listed
    finally:
        (tmp_path / "ro").chmod(0o755)


# --- the order -------------------------------------------------------------------------------------------------

def test_a_file_naming_the_stats_file_in_a_missing_folder_gets_v1_602s_line(tmp_path):
    results = results_in(tmp_path)
    stats = tmp_path / "missing" / "stats.json"
    code, out, err = calibrate(results, stats, stats)
    assert (code, out, err) == (2, "", f"error: --outcomes {stats} names the results or the stats file\n")
    assert names(tmp_path) == ["results.jsonl"]


@POSIX_USER
def test_a_read_only_gzip_file_gets_the_gzip_line(tmp_path):
    results = results_in(tmp_path)
    outcomes = tmp_path / "outcomes.jsonl.gz"
    outcomes.write_bytes(gzip.compress(b'{"x": 1}\n'))
    outcomes.chmod(0o444)
    try:
        assert calibrate(results, tmp_path / "stats.json", outcomes) == (2, "", refusal(outcomes))
    finally:
        outcomes.chmod(0o644)
    assert not (tmp_path / "stats.json").exists()


def test_the_check_comes_before_a_row_with_no_item(tmp_path):
    results = results_in(tmp_path, [{k: v for k, v in row.items() if k != "item"} for row in RESULTS])
    code, out, err = calibrate(results, tmp_path / "stats.json", tmp_path / "plain.jsonl")
    assert code == 2 and out == "" and err.startswith("error: ") and "cannot be appended" not in err
    outcomes = missing_folder(tmp_path)
    assert calibrate(results, tmp_path / "stats.json", outcomes) == (2, "", cannot(outcomes, "its folder does not exist"))
    assert names(tmp_path) == ["results.jsonl"]


def test_the_check_comes_before_v1_990s_digest_check(tmp_path):
    results = results_in(tmp_path)
    stats = tmp_path / "stats.json"
    assert run(["calibrate", "--results", str(results), "--stats", str(stats)])[0] == 0
    before = snapshot(tmp_path)
    code, out, err = calibrate(results, stats, tmp_path / "plain.jsonl")
    assert (code, out) == (2, "") and err.startswith(f"error: {results} is merged into {stats} already ")
    outcomes = missing_folder(tmp_path)
    assert calibrate(results, stats, outcomes) == (2, "", cannot(outcomes, "its folder does not exist"))
    assert snapshot(tmp_path) == before


# --- what v1.995 appended to and still does --------------------------------------------------------------------

def plain_missing(d):
    return d / "outcomes.jsonl"


def dangling_into_a_folder(d):
    (d / "link").symlink_to(d / "target.jsonl")
    return d / "link"


def empty_file(d):
    (d / "outcomes.jsonl").write_bytes(b"")
    return d / "outcomes.jsonl"


@pytest.mark.parametrize("make", [plain_missing, dangling_into_a_folder, empty_file],
                         ids=["missing", "dangling-into-a-folder", "empty"])
def test_a_file_it_can_append_to_is_appended_to(tmp_path, make):
    results = results_in(tmp_path)
    outcomes = make(tmp_path)
    code, out, err = calibrate(results, tmp_path / "stats.json", outcomes)
    assert (code, err) == (0, "")
    assert out.split("\n")[-2].startswith(f"appended {len(RESULTS)} outcomes to {outcomes}, dataset_sha256 ")
    assert len(load_records(str(outcomes))) == len(RESULTS)
    Stats.load(tmp_path / "stats.json")
    if make is dangling_into_a_folder:
        assert outcomes.is_symlink() and (tmp_path / "target.jsonl").is_file()


# --- the helper and its place ----------------------------------------------------------------------------------

@pytest.mark.parametrize("make, reason", CASES, ids=IDS)
def test_append_refusal_names_each_reason(tmp_path, make, reason):
    from model_routing.cli import _append_refusal
    assert _append_refusal(make(tmp_path)) == reason


@pytest.mark.parametrize("make", [plain_missing, dangling_into_a_folder, empty_file],
                         ids=["missing", "dangling-into-a-folder", "empty"])
def test_append_refusal_is_none_for_a_file_it_can_append_to(tmp_path, make):
    from model_routing.cli import _append_refusal
    assert _append_refusal(make(tmp_path)) is None


@POSIX_USER
def test_append_refusal_reads_write_permission(tmp_path):
    from model_routing.cli import _append_refusal
    ro = tmp_path / "ro.jsonl"
    ro.write_bytes(b"")
    ro.chmod(0o444)
    (tmp_path / "rodir").mkdir()
    (tmp_path / "rodir").chmod(0o555)
    try:
        assert _append_refusal(ro) == "it is not writable"
        assert _append_refusal(tmp_path / "rodir" / "x.jsonl") == "its folder is not writable"
    finally:
        ro.chmod(0o644)
        (tmp_path / "rodir").chmod(0o755)


def test_the_check_follows_the_gzip_check_and_precedes_the_hash():
    body = outcomes_block()
    texts = [ast.unparse(n) for n in body]
    [gz] = [i for i, n in enumerate(body) if isinstance(n, ast.If) and ast.unparse(n.test) == "_gzip_compressed(outcomes_path)"]
    assert texts[gz + 1] == "refusal = _append_refusal(outcomes_path)"
    check = body[gz + 2]
    assert isinstance(check, ast.If) and ast.unparse(check.test) == "refusal is not None" and not check.orelse
    assert ast.unparse(check.body) == ("raise _BadInput(f'--outcomes {args.outcomes} cannot be appended to: "
                                       "{refusal}')")
    # from v1.1017 (row CAL10) its cut-line check, two statements, follows, so the hash is the fifth after gz
    assert ast.unparse(body[gz + 3]) == "cut = _cut_last_line(outcomes_path)"
    after = body[gz + 5]  # the hash v1.602 computes, matched by its target so this file names no hash call
    assert isinstance(after, ast.Assign) and [ast.unparse(t) for t in after.targets] == ["digest"]


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.996 appendable (row CAL4, review iter-946 nit 3; 10 v1.602 and v1.968): to v1.995 `calibrate --outcomes FILE` checked FILE's path and first bytes before any write but not that FILE could be appended to, so a FILE in a folder that does not exist, named as a plain path or through a symbolic link, one under a path that is a file, one that is a folder or a symbolic link to one, one the user may not write, and a missing one in a folder the user may not write passed every check: the run saved the stats file, printed its tables and its `wrote` line, and then the append raised, exit 2 with the system's line (`error: [Errno 2] No such file or directory: 'FILE'`, or `[Errno 20] Not a directory`, `[Errno 21] Is a directory` or `[Errno 13] Permission denied`), so the stats file held the results file's trials and digest while none of their outcome lines was written, and a rerun was refused by v1.990's check, against v1.602's every check before any write.",
    "  - v1.996 check: v1.602's `--outcomes` checks gain one after v1.968's gzip check and before the hash and `item_outcomes`: FILE once resolved (`Path.resolve()`, which follows a symbolic link, a dangling one included) exits 2 with one line on stderr, `error: --outcomes FILE cannot be appended to: REASON`, FILE as given, nothing on stdout and no file created or changed, REASON the first of these that holds: `its folder does not exist`; `its folder is not a folder`, a file say; `it is a folder`; `it is not writable`, when it exists and `os.access(FILE, os.W_OK)` is false; `its folder is not writable`, when it does not exist and `os.access(FOLDER, os.W_OK | os.X_OK)` is false. So each check of v1.602, v1.723, v1.968, v1.994 and v1.995 that refuses a FILE still names it first, with its own line, and a row `item_outcomes` refuses, or a results file v1.990's check finds recorded, is refused only once FILE has passed this check too.",
    '  - v1.996 limits: the check reads the file system as it is when the command runs and asks `os.access`, which answers for the real user and group, so a FILE or folder that changes between the check and the append, a volume that fills, or a rule the open reads otherwise than `os.access` does still ends the run at the append after the stats file is saved, as at v1.995; and a user `os.access` lets write every file, root say, is refused by the first three reasons alone.',
    "  - v1.996 unchanged: a FILE that passes, a plain file the user may write, a missing one in a folder the user may write and search, or a symbolic link to either, a dangling one whose target's folder exists included, is appended to as at v1.995, with v1.995's stdout and stderr, so every README transcript and evidence file keeps its bytes; an existing FILE the user may not read still exits 2 at v1.968's gzip check, which opens it, with the system's line and nothing written, as at v1.995; every other message and output; `model_routing.__all__`.",
    "  - v1.996 code: `_cmd_calibrate` (model_routing/cli.py) calls `_append_refusal(FILE)` right after the `_gzip_compressed` check and raises v1.996's line when it returns a reason; `_append_refusal(path)` resolves the path and returns the first reason of v1.996's check that holds, by `Path.exists`, `Path.is_dir` and `os.access`, or None; `_append_outcomes` keeps its body; no other function changes.",
    "  - v1.996 tests (tests/test_calibrate_append_v1_996.py): a plain FILE in a missing folder, a dangling symbolic link into one, a FILE under a file, a FILE that is a folder and a symbolic link to a folder, each refused with its line, nothing on stdout and the folder's files and bytes unchanged, the stats file not created when missing and unchanged when present; a read-only FILE and a missing FILE in a read-only folder likewise, skipped for root and where `os.geteuid` is missing; the order against a FILE naming the stats file, a read-only gzip FILE, a row with no `item` and a results file the stats file records; a plain missing FILE, a dangling link whose target's folder exists and an empty file appended to with exit 0; `_append_refusal` on each case; the check's place in `_cmd_calibrate`; and the spec, CHANGELOG and Status lines.",
]
LINE = "- v1.996 (2026-12-16): spec, code and tests (10, row CAL4, review iter-946 nit 3). `calibrate --outcomes FILE` refuses a FILE it cannot append to, one whose folder is missing or no folder, one that is a folder, or one the user may not write, after v1.968's gzip check and before any write, exit 2 with `error: --outcomes FILE cannot be appended to: REASON`, where v1.995 saved the stats file and then exited 2 at the append. Every other message and output is v1.995's."
CLAUSE = 'v1.996, spec, code and tests: `calibrate --outcomes FILE` refuses a FILE it cannot append to, its folder missing or no folder, a folder, or one the user may not write, before any write, where v1.995 saved the stats file and then exited 2 at the append (row CAL4)'


def test_design_10_holds_v1_996_after_v1_995_under_calibrate():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.995 tests (tests/test_calibrate_fold_v1_995.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.997 regular (row CAL4a, ")  # from v1.997, whose sub-bullets follow
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_changelog_holds_v1_996_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_996_and_the_status_line_leads_with_it until v1.997 (row CAL4a),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_996_and_its_clause_comes_second_in_the_status_line until v1.1000 (row STATS1),
    # whose clause pushed v1.995's off, so v1.996's was the line's last, and
    # test_the_changelog_holds_v1_996_and_its_clause_ends_the_status_line until v1.1001 (row CAL6), whose
    # clause pushed v1.996's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-207] == LINE
    assert changelog[-208].startswith("- v1.995 (2026-12-16): ")
    assert sum(x.startswith("- v1.996 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert "; v1.996, " not in status and "(row CAL4)" not in status and CLAUSE not in status  # from v1.1001
    assert "; v1.995, " not in status and "(row CAL3b)" not in status  # from v1.1000 (row STATS1)
    assert "; v1.992, " not in status and "(row DOC110)" not in status  # from v1.997 (row CAL4a)
    assert "; v1.991, " not in status and "(row DOC109)" not in status  # v1.996's clause pushed v1.991's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
