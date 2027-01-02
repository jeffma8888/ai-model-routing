"""DESIGN 10 v1.1055 (row SAME2, review iter-949 should-fix 1): `pairs` refuses a RESULTS that names FILE by another
case or Unicode normal form of its name in its folder when neither exists yet.

To v1.1054 such a pair was compared by its resolved paths alone, since v1.998's `_same_file` reads only paths that
exist, so on a volume that folds case `pairs --out pairs.jsonl --results PAIRS.JSONL`, a first run say, wrote the pair
records and then the results rows to one file with exit 0. From v1.1055 the RESULTS comparison also asks v1.995's
`_folded_name`, so such a pair exits 2 with v1.615's line, nothing on stdout and no file created, before any log is
read, on any volume. Committed ahead of the code (v1.1055 red commit).
"""

import ast
from pathlib import Path

import pytest

from test_calibrate_append_v1_996 import POSIX_USER
from test_calibrate_fold_v1_995 import NFC, NFD, folds_case
from test_calibrate_regular_v1_997 import Locked, exists_raises
from test_pairs_cli import run, shadowed_log, write_jsonl
from test_same_file_outputs_v1_998 import files_in

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CLI = ROOT / "model_routing" / "cli.py"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
LABELS = {"checked": lambda audits: ["--checked"], "audits": lambda audits: ["--audits", audits],
          "unlabelled": lambda audits: []}
LONG = "p" * 300 + ".jsonl"  # a name longer than a volume takes (255 bytes), which 3.10 to 3.13's Path.exists raises on


def refused(results):
    return f"error: --results {results} names the log, the audits file or --out\n"


def inputs_in(folder):
    """A shadowed log and an audits file in ``folder / "in"``, so an outputs folder holds the outputs alone."""
    (folder / "in").mkdir()
    log = shadowed_log(folder / "in" / "calls.jsonl")
    return log, write_jsonl(folder / "in" / "audits.jsonl", [{"call_id": "call-0", "correct": True}])


def with_a_bad_line(log):
    with log.open("a", encoding="utf-8") as handle:
        handle.write("not json\n")
    return log


def wrote(out, results):
    return f"wrote 3 pairs to {out}: 2 with both sides labelled\nwrote 4 results rows to {results}\n"


# --- a RESULTS naming a FILE not yet written by a folded name is refused, on any volume ------------------------

@pytest.mark.parametrize("label", sorted(LABELS))
@pytest.mark.parametrize("out_name, results_name", [
    ("pairs.jsonl", "PAIRS.JSONL"),
    ("Pairs.Jsonl", "pairs.jsonl"),
    (NFC, NFD),
    (NFD, NFC),
    (NFC, NFD.upper()),
], ids=["upper", "mixed", "nfd", "nfc", "nfd-upper"])
def test_a_results_naming_a_file_not_yet_written_by_a_folded_name_is_refused(tmp_path, capsys, label, out_name,
                                                                             results_name):
    log, audits = inputs_in(tmp_path)
    (tmp_path / "out").mkdir()
    before = files_in(tmp_path)
    out, results = tmp_path / "out" / out_name, tmp_path / "out" / results_name
    code, stdout, stderr = run(capsys, "--log", log, *LABELS[label](audits), "--out", out, "--results", results)
    assert (code, stdout, stderr) == (2, "", refused(results))
    assert files_in(tmp_path) == before and list((tmp_path / "out").iterdir()) == []


def test_a_folded_results_through_another_spelling_of_its_folder_is_refused(tmp_path, capsys):
    log, _ = inputs_in(tmp_path)
    (tmp_path / "out" / "sub").mkdir(parents=True)
    before = files_in(tmp_path)
    results = tmp_path / "out" / "sub" / ".." / "PAIRS.JSONL"
    code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", tmp_path / "out" / "pairs.jsonl",
                               "--results", results)
    assert (code, stdout, stderr) == (2, "", refused(results))
    assert files_in(tmp_path) == before


def test_the_folded_pair_is_refused_before_a_log_holding_a_bad_line_is_read(tmp_path, capsys):
    log, _ = inputs_in(tmp_path)
    with_a_bad_line(log)
    (tmp_path / "out").mkdir()
    out = tmp_path / "out" / "pairs.jsonl"
    code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", out, "--results", tmp_path / "out" / "results.jsonl")
    assert (code, stdout) == (2, "") and stderr.startswith(f"error: {log}:")  # two names: the log's line
    results = tmp_path / "out" / "PAIRS.JSONL"
    code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", out, "--results", results)
    assert (code, stdout, stderr) == (2, "", refused(results))
    assert list((tmp_path / "out").iterdir()) == []


def test_the_folded_pair_is_refused_before_an_audits_file_holding_a_bad_line_is_read(tmp_path, capsys):
    # review iter-1029 nit 2
    log, audits = inputs_in(tmp_path)
    with_a_bad_line(audits)
    (tmp_path / "out").mkdir()
    out = tmp_path / "out" / "pairs.jsonl"
    code, stdout, stderr = run(capsys, "--log", log, "--audits", audits, "--out", out,
                               "--results", tmp_path / "out" / "results.jsonl")
    assert (code, stdout) == (2, "") and stderr.startswith("error: ") and "--results" not in stderr  # two names
    results = tmp_path / "out" / "PAIRS.JSONL"
    code, stdout, stderr = run(capsys, "--log", log, "--audits", audits, "--out", out, "--results", results)
    assert (code, stdout, stderr) == (2, "", refused(results))
    assert list((tmp_path / "out").iterdir()) == []


# --- a name too long (review iter-1029 must-fix 1) ---------------------------------------------------------------

def test_a_name_too_long_as_both_outputs_is_refused_by_its_resolved_path(tmp_path, capsys):
    log, _ = inputs_in(tmp_path)
    before = files_in(tmp_path)
    out = tmp_path / LONG
    code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", out, "--results", out)
    assert (code, stdout, stderr) == (2, "", refused(out))
    assert files_in(tmp_path) == before


@pytest.mark.parametrize("long_one", ["out", "results"])
def test_a_name_too_long_as_one_output_leaves_the_run_to_read_the_logs(tmp_path, capsys, long_one):
    log, _ = inputs_in(tmp_path)
    before = files_in(tmp_path)
    out = tmp_path / (LONG if long_one == "out" else "pairs.jsonl")
    results = tmp_path / (LONG if long_one == "results" else "results.jsonl")
    code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", out, "--results", results)
    assert (code, stdout) == (2, "") and stderr.startswith("error: [Errno ") and "too long" in stderr  # _write_whole
    assert files_in(tmp_path) == before
    with_a_bad_line(log)
    before = files_in(tmp_path)
    code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", out, "--results", results)
    assert (code, stdout) == (2, "") and stderr.startswith(f"error: {log}:")  # the logs are read first
    assert files_in(tmp_path) == before


# --- what the volume answers once one of them exists -------------------------------------------------------------

def test_on_a_volume_that_folds_case_the_pair_is_one_file_once_file_is_written(tmp_path):
    if not folds_case(tmp_path):
        pytest.skip("the temporary folder's volume does not fold case")
    from model_routing.cli import _folded_name, _same_file
    out, results = tmp_path / "pairs.jsonl", tmp_path / "PAIRS.JSONL"
    assert not _same_file(results, out) and _folded_name(results, out)  # neither exists: v1.998's check cannot see it
    out.write_bytes(b"")
    assert results.exists() and _same_file(results, out) and not _folded_name(results, out)


def test_on_a_volume_that_folds_case_an_existing_file_with_results_in_another_case_is_refused(tmp_path, capsys):
    if not folds_case(tmp_path):
        pytest.skip("the temporary folder's volume does not fold case")
    log, _ = inputs_in(tmp_path)
    (tmp_path / "pairs.jsonl").write_text("old\n", encoding="utf-8")
    before = files_in(tmp_path)
    results = tmp_path / "PAIRS.JSONL"
    code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", tmp_path / "pairs.jsonl", "--results", results)
    assert (code, stdout, stderr) == (2, "", refused(results))  # v1.998's _same_file
    assert files_in(tmp_path) == before


def test_on_a_volume_that_tells_case_apart_results_beside_an_existing_case_variant_file_is_written(tmp_path, capsys):
    if folds_case(tmp_path):
        pytest.skip("the temporary folder's volume folds case")
    log, _ = inputs_in(tmp_path)
    out, results = tmp_path / "pairs.jsonl", tmp_path / "PAIRS.JSONL"
    out.write_text("old\n", encoding="utf-8")
    code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", out, "--results", results)
    assert (code, stdout, stderr) == (0, wrote(out, results), "")
    assert out.read_text(encoding="utf-8").count("\n") == 3 and results.read_text(encoding="utf-8").count("\n") == 4


@pytest.mark.parametrize("where", ["out/results.jsonl", "out/pairs.jsonl.1", "other/PAIRS.JSONL"])
def test_a_results_of_another_name_or_in_another_folder_is_written_beside_file(tmp_path, capsys, where):
    log, _ = inputs_in(tmp_path)
    (tmp_path / "out").mkdir()
    (tmp_path / "other").mkdir()
    out, results = tmp_path / "out" / "pairs.jsonl", tmp_path / where
    code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", out, "--results", results)
    assert (code, stdout, stderr) == (0, wrote(out, results), "")
    assert out.read_text(encoding="utf-8").count("\n") == 3 and results.read_text(encoding="utf-8").count("\n") == 4
    assert out.read_text(encoding="utf-8").startswith('{"pair_id": "call-0", ')
    assert results.read_text(encoding="utf-8").startswith('{"task": "judge", ')


# --- a folder the user may not search ----------------------------------------------------------------------------

@POSIX_USER
def test_a_file_under_a_folder_the_user_may_not_search_leaves_the_run_to_read_the_logs(tmp_path, capsys):
    # on 3.14, whose Path.exists raises no PermissionError, this passes without the catch too, so there only
    # test_v1_615s_results_comparison_gains_folded_outputs_after_same_file holds it (review iter-1029 nit 3)
    log, _ = inputs_in(tmp_path)
    results = tmp_path / "results.jsonl"
    with Locked(tmp_path) as locked:
        out = locked / "pairs.jsonl"
        code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", out, "--results", results)
        assert (code, stdout) == (2, "") and stderr.startswith("error: [Errno 13] ")  # at _write_whole
        with_a_bad_line(log)
        code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", out, "--results", results)
        assert (code, stdout) == (2, "") and stderr.startswith(f"error: {log}:")  # the logs are read first
    assert not results.exists() and list(locked.iterdir()) == []


@POSIX_USER
def test_a_folded_pair_under_a_folder_the_user_may_not_search_creates_no_file(tmp_path, capsys):
    log, _ = inputs_in(tmp_path)
    with Locked(tmp_path) as locked:
        out, results = locked / "pairs.jsonl", locked / "PAIRS.JSONL"
        raises = exists_raises(results)
        code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", out, "--results", results)
        assert (code, stdout) == (2, "")
        if raises:  # 3.10 to 3.13: _folded_name reads RESULTS's PermissionError as false (v1.997)
            assert stderr.startswith("error: [Errno 13] ")  # at _write_whole
        else:  # 3.14 reads both as missing, so the pair is refused
            assert stderr == refused(results)
        with_a_bad_line(log)  # review iter-1029 nit 4
        code, stdout, stderr = run(capsys, "--log", log, "--checked", "--out", out, "--results", results)
        assert (code, stdout) == (2, "")
        assert stderr.startswith(f"error: {log}:") if raises else stderr == refused(results)
    assert list(locked.iterdir()) == []


# --- the code --------------------------------------------------------------------------------------------------

def pairs_function():
    tree = ast.parse(CLI.read_text(encoding="utf-8"))
    [fn] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_pairs"]
    return fn


def test_v1_615s_results_comparison_gains_folded_outputs_after_same_file():
    # review iter-1029 must-fix 1 and nit 1: asked last, through a helper whose catch is OSError
    fn = pairs_function()
    texts = [ast.unparse(n.test) for n in fn.body if isinstance(n, ast.If)]
    [comparison] = [x for x in texts if "_resolved(results)" in x]
    assert comparison == ("results is not None and (_resolved(results) in [_resolved(path) for path in inputs + [out]] "
                          "or _same_file(results, *inputs, out) or _folded_outputs(results, out))")
    assert "_folded_name" not in ast.unparse(fn)
    tree = ast.parse(CLI.read_text(encoding="utf-8"))
    [helper] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_folded_outputs"]
    [guard] = [n for n in helper.body if isinstance(n, ast.Try)]
    assert helper.body[-1] is guard and [ast.unparse(x) for x in guard.body] == ["return _folded_name(results, out)"]
    [handler] = guard.handlers
    assert ast.unparse(handler.type) == "OSError" and [ast.unparse(x) for x in handler.body] == ["return False"]
    assert not guard.orelse and not guard.finalbody


def test_the_helpers_docstrings_name_v1_1055():
    from model_routing.cli import _folded_name, _folded_outputs, _same_file
    assert "v1.1055" in _folded_name.__doc__ and "row SAME2" in _folded_name.__doc__
    assert "v1.1055" in _same_file.__doc__ and "v1.1055" in _folded_outputs.__doc__


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

ITEMS = [
    "  - v1.1055 folded outputs (row SAME2, review iter-949 should-fix 1; 10 v1.615, v1.995 and v1.998): to v1.1054 a RESULTS and a FILE neither of which existed were compared by their resolved paths alone, since v1.998's `_same_file` (`os.path.samefile`) reads only paths that exist, so on a volume that folds case or Unicode normal form, as one common desktop system's default volume folds case, `pairs --out pairs.jsonl --results PAIRS.JSONL` with neither written yet, a first run say, passed both comparisons: `_write_whole` (v1.615) created FILE and opened it again by RESULTS's name, and the run exited 0 with both `wrote` lines, leaving one file, `pairs.jsonl`, that held the pair records and then the results rows.",
    "  - v1.1055 check: v1.615's RESULTS comparison also refuses RESULTS when v1.995's `_folded_name(RESULTS, FILE)` is true, that is when neither RESULTS nor FILE exists, their folders once resolved are one folder by `os.path.samefile` and their names once resolved are equal by Unicode canonical caseless matching, exit 2 with v1.615's line, `error: --results RESULTS names the log, the audits file or --out`, RESULTS as given, at v1.615's place, right after the FILE check, so before any log or audits file is read, with nothing on stdout and no file created. It is asked last, after v1.615's resolved paths and v1.998's `_same_file`, so a RESULTS either of them refuses never reaches it (review iter-1029 nit 1). As for `calibrate` (v1.995) the check does not ask the volume whether it folds, so on a volume that tells such names apart the pair, two files there, is refused all the same, and v1.995's limits hold. A pair of which one exists is left to v1.998's `_same_file`, which the volume answers: where it folds, the other name then exists too and is one file with it.",
    "  - v1.1055 paths `Path.exists` cannot ask (10 v1.997, review iter-1029 must-fix 1): Python 3.10 to 3.13's `Path.exists` raises every `OSError` but a missing path's (ENOENT, ENOTDIR, EBADF and ELOOP), among them `PermissionError` for a path under a folder the user may not search and ENAMETOOLONG for a name too long, and 3.14's reads such a path as missing. `_cmd_pairs` reads an `OSError` out of `_folded_name` as false, so on every version a FILE or a RESULTS that `Path.exists` cannot ask goes on as at v1.1054: a RESULTS that v1.615's resolved paths or v1.998's `_same_file` refuse is refused with v1.615's line, and any other run reads the logs, a bad line refused with its line, and then exits 2 at `_write_whole` with the system's line. The one difference by version: a RESULTS and a FILE of one caseless name both under a folder the user may not search are refused with v1.615's line on 3.14, where `_folded_name` reads both as missing, and on 3.10 to 3.13, where it reads RESULTS's `PermissionError` as false (v1.997), go on as at v1.1054; on every version no file is created.",
    "  - v1.1055 unchanged: every RESULTS v1.998 refused is refused with the same line; a RESULTS and a FILE in two folders or whose names differ by more than caseless matching (`pairs.jsonl` and `results.jsonl`), and every pair of which one exists, are compared as at v1.998, so a run that wrote both files at v1.1054 writes the same bytes; FILE's comparison with the logs and the audits file and `consensus-labels`' comparison are v1.998's, since an input exists when the run reads it and a missing one is refused when read, before any file is written; every message and output, so every README transcript and evidence file; `model_routing.__all__`.",
    "  - v1.1055 code and tests: `_cmd_pairs` (model_routing/cli.py) adds `_folded_outputs(results, out)` to v1.615's RESULTS comparison, after v1.998's `_same_file`, where the new `_folded_outputs` returns `_folded_name(results, out)`, or False when that call raises `OSError`; `_folded_name` and `_same_file` keep their code, their docstrings naming the new caller; no other function changes. Tests (tests/test_pairs_folded_outputs_v1_1055.py): a RESULTS naming a FILE not yet written in another case, in another Unicode normal form, in both, and through another spelling of its folder, refused with v1.615's line, nothing on stdout and no file created, on any volume, labelled by `--checked`, by `--audits` and not at all, and before a log or an audits file holding a bad line is read; a name too long as both outputs refused with v1.615's line, and as FILE or as RESULTS alone the logs read and the run ended at `_write_whole`, on every version; on a volume that folds case (skipped elsewhere), the pair no `_same_file` pair while neither exists, and an existing FILE with RESULTS in another case refused by `_same_file`; on a volume that tells case apart (skipped elsewhere), RESULTS in another case than an existing FILE written with exit 0; two other names, or one name in two folders, both written; a FILE under a folder the user may not search with RESULTS elsewhere, and both there, each with a good log and a bad one, on this Python; the comparison's and `_folded_outputs`' `ast.unparse` texts; and the spec, CHANGELOG and Status lines.",
]
V998_CHECK = "is compared by its resolved paths alone, as at v1.997 (v1.998 not in this version), and from v1.1055 a RESULTS and a FILE neither of which exists by v1.995's `_folded_name` too (v1.612's v1.1055 sub-bullets)."
V998_NOT = "the case v1.995's `_folded_name` closes for `calibrate` alone (row SAME2, which v1.1055 lifts: v1.612's v1.1055 sub-bullets)."
V1615 = "RESULTS naming the log, the audits file or FILE once each path is resolved (from v1.998 also by `os.path.samefile`, v1.612's v1.998 sub-bullets, and from v1.1055, when neither exists, FILE by v1.995's `_folded_name`, its v1.1055 sub-bullets), as `error: --results RESULTS names the log, the audits file or --out`"
LINE = "- v1.1055 (2026-12-20): spec, code and tests (10, row SAME2, review iter-949 should-fix 1). `pairs --results RESULTS` is also refused when neither RESULTS nor FILE exists and their names in one folder are one by caseless matching, v1.995's `_folded_name`, with v1.615's line, exit 2, no file created, where v1.1054 passed the pair and on a volume that folds case wrote the pair records and the results rows to one file with exit 0. Every other message and output is v1.1054's."
CLAUSE = "v1.1055, spec, code and tests: `pairs` refuses a RESULTS that names FILE by another case or Unicode normal form of its name in its folder when neither exists yet, by v1.995's `_folded_name`, where v1.1054 passed the pair and a volume that folds case got both outputs in one file with exit 0 (row SAME2)"


def test_design_10_holds_v1_1055_after_v1_998s_tests_item():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.998 tests (tests/test_same_file_outputs_v1_998.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("- v1.615 `pairs ... [--results RESULTS] [--routes ROUTED SHADOW]` ")
    for x in ITEMS + [V998_CHECK, V998_NOT, V1615]:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_v1_998s_items_and_v1_615s_order_point_to_v1_1055():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [check] = [x for x in lines if x.startswith("  - v1.998 check: ")]
    [not_in] = [x for x in lines if x.startswith("  - v1.998 not in this version: ")]
    [order] = [x for x in lines if x.startswith("  - Order of checks: v1.612's, with four added")]
    assert check.count(V998_CHECK + " One file by `os.path.samefile` is more than a hard link") == 1
    assert not_in.endswith(V998_NOT) and V1615 in order
    assert "(row SAME2)." not in text  # the row's mark now says v1.1055 lifts it


def test_the_changelog_holds_v1_1055_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1055_and_the_status_line_leads_with_it until v1.1056 (row JSON3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1055_and_its_clause_comes_second_in_the_status_line until v1.1059 (row JSON4a),
    # whose clause made v1.1055's the line's last, and
    # test_the_changelog_holds_v1_1055_and_its_clause_ends_the_status_line until v1.1060 (row JSON5),
    # whose clause pushed v1.1055's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-146] == LINE
    assert changelog[-147].startswith("- v1.1054 (2026-12-19): ")
    assert changelog[-145].startswith("- v1.1056 (2026-12-20): ")  # from v1.1056 (row JSON3)
    assert sum(x.startswith("- v1.1055 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1055, " not in status and "(row SAME2)" not in status  # from v1.1060 (row JSON5)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1050, " not in status and "(row ARGS6)" not in status
    assert "; v1.1051, " not in status and "(row ARGS6a)" not in status  # from v1.1056 (row JSON3)
    assert "; v1.1054, " not in status and "(row ARGS6b)" not in status  # from v1.1059 (row JSON4a)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
