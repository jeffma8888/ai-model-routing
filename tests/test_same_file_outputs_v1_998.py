"""DESIGN 10 v1.998 (row SAME1, review iter-945 nit 2): `pairs` and `consensus-labels` refuse an output that is a
hard link to an input, and `pairs --results` one hard-linked to `--out`.

To v1.997 `pairs` compared FILE with each log and the audits file, and RESULTS with those and FILE, and
`consensus-labels` compared its FILE with the grades file and the registry, by their paths once resolved alone, which
follows a symbolic link but not a hard link, so an output hard-linked to an input passed and `_write_whole` wrote over
that input with exit 0. From v1.998 each comparison also asks v1.994's `_same_file`, so such an output exits 2 with
the line a path naming that file gives, nothing on stdout and every file's bytes unchanged, before any input is
read. Committed ahead of the code (v1.998 red commit).

From review iter-949 (should-fix 1 and 2, nits 1 to 3) DESIGN states the two other kinds of output that are one
file by `os.path.samefile`, and the pair of outputs neither of which exists that is left to row SAME2; the order
test covers RESULTS too, and a case-folding volume's case variant of the log is a case.

From v1.999 (row CAL5) v1.999's CHANGELOG line follows v1.998's and its Status clause leads, so the Status test
says v1.998's clause comes second.

From v1.1055 (row SAME2) v1.1055's items follow v1.998's tests item, and v1.998's check and
not-in-this-version items and v1.615's order item point to them.
"""

import os
from pathlib import Path

import pytest

from test_consensus_labels_cli import GEN, argv, faithfulness, registry_file
from test_consensus_labels_cli import run as run_labels
from test_consensus_labels_cli import write_jsonl as labels_jsonl
from test_pairs_cli import run as run_pairs
from test_pairs_cli import shadowed_log, write_jsonl

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
LINK = pytest.mark.skipif(not hasattr(os, "link"), reason="needs os.link")
SYMLINK = pytest.mark.skipif(not hasattr(os, "symlink"), reason="needs os.symlink")


def files_in(folder):
    """Every file under ``folder`` by its path relative to it, with its bytes; a symbolic link as its target."""
    return {str(p.relative_to(folder)): ("link", os.readlink(p)) if p.is_symlink() else p.read_bytes()
            for p in sorted(folder.rglob("*")) if p.is_symlink() or p.is_file()}


def two_logs(tmp_path):
    """The shadowed log of tests/test_pairs_cli.py split at a line into two logs, which `pairs` joins (v1.620)."""
    whole = shadowed_log(tmp_path / "whole.jsonl").read_text(encoding="utf-8").splitlines(keepends=True)
    (tmp_path / "whole.jsonl").unlink()
    half = len(whole) // 2
    first, second = tmp_path / "calls-a.jsonl", tmp_path / "calls-b.jsonl"
    first.write_text("".join(whole[:half]), encoding="utf-8")
    second.write_text("".join(whole[half:]), encoding="utf-8")
    return first, second


def pairs_inputs(tmp_path):
    first, second = two_logs(tmp_path)
    audits = write_jsonl(tmp_path / "audits.jsonl", [{"call_id": "call-0", "correct": True}])
    return {"log": first, "second log": second, "audits": audits}


def pairs_argv(inputs, *more):
    return ["--log", inputs["log"], "--log", inputs["second log"], "--audits", inputs["audits"], *more]


def test_the_two_logs_make_a_run_that_writes_both_files(tmp_path, capsys):
    inputs = pairs_inputs(tmp_path)
    out, results = tmp_path / "pairs.jsonl", tmp_path / "results.jsonl"
    code, stdout, stderr = run_pairs(capsys, *pairs_argv(inputs, "--out", out, "--results", results))
    assert (code, stderr) == (0, "")
    assert stdout.startswith(f"wrote 3 pairs to {out}: ")
    assert out.read_text(encoding="utf-8").count("\n") == 3 and results.exists()


@LINK
@pytest.mark.parametrize("target", ["log", "second log", "audits"])
def test_pairs_out_hard_linked_to_an_input_is_refused(tmp_path, capsys, target):
    inputs = pairs_inputs(tmp_path)
    out = tmp_path / "pairs.jsonl"
    os.link(inputs[target], out)
    before = files_in(tmp_path)
    code, stdout, stderr = run_pairs(capsys, *pairs_argv(inputs, "--out", out))
    assert (code, stdout) == (2, "")
    assert stderr == f"error: --out {out} names the log or the audits file\n"
    assert files_in(tmp_path) == before


@LINK
@pytest.mark.parametrize("target", ["log", "second log", "audits", "out"])
def test_pairs_results_hard_linked_to_an_input_or_to_out_is_refused(tmp_path, capsys, target):
    inputs = pairs_inputs(tmp_path)
    out, results = tmp_path / "pairs.jsonl", tmp_path / "results.jsonl"
    out.write_text("pairs of an earlier run\n", encoding="utf-8")
    os.link(dict(inputs, out=out)[target], results)
    before = files_in(tmp_path)
    code, stdout, stderr = run_pairs(capsys, *pairs_argv(inputs, "--out", out, "--results", results))
    assert (code, stdout) == (2, "")
    assert stderr == f"error: --results {results} names the log, the audits file or --out\n"
    assert files_in(tmp_path) == before


@LINK
def test_pairs_results_hard_linked_to_an_input_leaves_a_missing_out_missing(tmp_path, capsys):
    inputs = pairs_inputs(tmp_path)
    out, results = tmp_path / "pairs.jsonl", tmp_path / "results.jsonl"
    os.link(inputs["audits"], results)
    before = files_in(tmp_path)
    code, stdout, stderr = run_pairs(capsys, *pairs_argv(inputs, "--out", out, "--results", results))
    assert (code, stdout) == (2, "")
    assert stderr == f"error: --results {results} names the log, the audits file or --out\n"
    assert files_in(tmp_path) == before and not out.exists()


@LINK
@pytest.mark.parametrize("option", ["--out", "--results"])
def test_a_pairs_output_hard_linked_to_a_log_is_refused_before_any_log_is_read(tmp_path, capsys, option):
    # review iter-949 nit 3: RESULTS too
    bad = tmp_path / "calls.jsonl"
    bad.write_text("not json\n", encoding="utf-8")
    linked = tmp_path / "linked.jsonl"
    os.link(bad, linked)
    out = linked if option == "--out" else tmp_path / "pairs.jsonl"
    more = [] if option == "--out" else ["--results", linked]
    before = files_in(tmp_path)
    code, stdout, stderr = run_pairs(capsys, "--log", bad, "--out", out, *more)
    assert (code, stdout) == (2, "")
    assert stderr == {"--out": f"error: --out {linked} names the log or the audits file\n",
                      "--results": f"error: --results {linked} names the log, the audits file or --out\n"}[option]
    assert files_in(tmp_path) == before


def test_on_a_folding_volume_an_out_spelled_in_another_case_than_the_log_is_refused(tmp_path, capsys):
    # review iter-949 should-fix 2: one file by os.path.samefile, which v1.997 wrote over
    inputs = pairs_inputs(tmp_path)
    out = tmp_path / inputs["log"].name.upper()
    if not out.exists():
        pytest.skip("the temporary folder's volume does not fold case")
    before = files_in(tmp_path)
    code, stdout, stderr = run_pairs(capsys, *pairs_argv(inputs, "--out", out))
    assert (code, stdout) == (2, "")
    assert stderr == f"error: --out {out} names the log or the audits file\n"
    assert files_in(tmp_path) == before


def labels_inputs(tmp_path):
    return {"grades": labels_jsonl(tmp_path / "grades.jsonl", faithfulness()),
            "registry": registry_file(tmp_path / "models.json")}


@LINK
@pytest.mark.parametrize("target", ["grades", "registry"])
def test_consensus_labels_out_hard_linked_to_an_input_is_refused(tmp_path, target):
    inputs = labels_inputs(tmp_path)
    out = tmp_path / "labels.jsonl"
    os.link(inputs[target], out)
    before = files_in(tmp_path)
    code, stdout, stderr = run_labels(argv(inputs["grades"], out, "--generator", GEN,
                                           "--registry", str(inputs["registry"])))
    assert (code, stdout, stderr) == (2, "", f"error: --out {out} names the grades file or the registry\n")
    assert files_in(tmp_path) == before


@LINK
def test_consensus_labels_out_hard_linked_to_the_grades_is_refused_before_they_are_read(tmp_path):
    grades = tmp_path / "grades.jsonl"
    grades.write_text("not json\n", encoding="utf-8")
    out = tmp_path / "labels.jsonl"
    os.link(grades, out)
    code, stdout, stderr = run_labels(argv(grades, out))
    assert (code, stdout, stderr) == (2, "", f"error: --out {out} names the grades file or the registry\n")
    assert grades.read_bytes() == b"not json\n"


@SYMLINK
def test_pairs_outputs_that_are_symbolic_links_to_other_files_are_written_through_them(tmp_path, capsys):
    inputs = pairs_inputs(tmp_path)
    before = {name: path.read_bytes() for name, path in inputs.items()}
    out_target, results_target = tmp_path / "kept" / "pairs.jsonl", tmp_path / "kept" / "results.jsonl"
    out_target.parent.mkdir()
    out_target.write_text("old\n", encoding="utf-8")
    results_target.write_text("old\n", encoding="utf-8")
    out, results = tmp_path / "pairs-link.jsonl", tmp_path / "results-link.jsonl"
    out.symlink_to(out_target)
    results.symlink_to(results_target)
    code, stdout, stderr = run_pairs(capsys, *pairs_argv(inputs, "--out", out, "--results", results))
    assert (code, stderr) == (0, "")
    assert out.is_symlink() and results.is_symlink()
    assert out_target.read_text(encoding="utf-8").count("\n") == 3
    assert results_target.read_bytes() != b"old\n"
    assert {name: path.read_bytes() for name, path in inputs.items()} == before


@SYMLINK
def test_a_consensus_labels_out_that_is_a_symbolic_link_to_another_file_is_written_through_it(tmp_path):
    inputs = labels_inputs(tmp_path)
    before = {name: path.read_bytes() for name, path in inputs.items()}
    target = tmp_path / "kept.jsonl"
    target.write_text("old\n", encoding="utf-8")
    out = tmp_path / "labels-link.jsonl"
    out.symlink_to(target)
    code, stdout, stderr = run_labels(argv(inputs["grades"], out, "--generator", GEN,
                                           "--registry", str(inputs["registry"])))
    assert (code, stderr) == (0, "")
    assert out.is_symlink() and target.read_text(encoding="utf-8").count("\n") == 9
    assert {name: path.read_bytes() for name, path in inputs.items()} == before


ITEMS = [
    "  - v1.998 same file (row SAME1, review iter-945 nit 2; 10 v1.615, v1.661 and v1.994): to v1.997 `pairs` compared FILE with each log and the audits file, and RESULTS with those and FILE (v1.615), and `consensus-labels` compared its FILE with the grades file and the registry (v1.661), by the paths once each was resolved (`Path.resolve()`) alone, which follows a symbolic link but not a hard link, so an output that was a second hard link to an input passed: a run that passed its other checks exited 0, and `_write_whole` (v1.615), which truncates a regular file and writes through the path, replaced that input with what the run wrote there, so a log or an audits file linked to FILE held the pair records, one linked to RESULTS the results rows, and a grades file or a registry linked to `consensus-labels`' FILE the label rows, and a RESULTS linked to FILE made one file of the two outputs.",
    "  - v1.998 check: each of those comparisons also refuses the output when it and one of the paths it is compared with both exist and are one file by v1.994's `_same_file` (`os.path.samefile`, the same device and inode, symbolic links followed), exit 2 with the line a path naming that file gives, `error: --out FILE names the log or the audits file`, `error: --results RESULTS names the log, the audits file or --out` or `error: --out FILE names the grades file or the registry`, the output as given, at that line's place in v1.612's, v1.615's and v1.661's order, so before any log, audits, grades or registry file is read, with nothing on stdout and no file created or changed. A pair of paths `os.stat` cannot read, a FILE not yet written or a path under a folder the user may not search say, is compared by its resolved paths alone, as at v1.997 (v1.998 not in this version), and from v1.1055 a RESULTS and a FILE neither of which exists by v1.995's `_folded_name` too (v1.612's v1.1055 sub-bullets). One file by `os.path.samefile` is more than a hard link, so two more kinds of output that v1.997 wrote are refused with the same line: on a volume that folds case, an output spelled in another case than an existing input, which v1.997 wrote over (`--out CALLS.JSONL` beside the log `calls.jsonl`); and two device paths open on one terminal or pipe, such as `--out /dev/stdout --results /dev/stderr` with both streams on one pipe, on a system where the two resolve to two names (`/dev/fd/1` and `/dev/fd/2`), so v1.997's comparison passed them and wrote both there.",
    "  - v1.998 unchanged: an output that is not one file with any of the files it is compared with, a plain file, a missing one, the null device or a symbolic link to another file, is written as at v1.997, a symbolic link's rows going to the file it names and the link kept; an output that names one of them once resolved is refused as at v1.997; every message and output, so every README transcript and evidence file; `model_routing.__all__`.",
    "  - v1.998 not in this version: a FILE and a RESULTS neither of which exists are compared by their resolved paths alone, so on a volume that folds case `pairs --out pairs.jsonl --results PAIRS.JSONL` with neither written yet, a first run say, passes both comparisons, and `_write_whole` creates FILE and opens it again as RESULTS, one file for the two outputs, with exit 0, as at v1.997: the case v1.995's `_folded_name` closes for `calibrate` alone (row SAME2, which v1.1055 lifts: v1.612's v1.1055 sub-bullets).",
    "  - v1.998 code: `_cmd_pairs` and `_cmd_consensus_labels` (model_routing/cli.py) keep their resolved comparisons and add to each `_same_file(OUTPUT, ...)` over the paths it is compared with, RESULTS's FILE among them; no other function changes.",
    "  - v1.998 tests (tests/test_same_file_outputs_v1_998.py): `pairs` FILE hard-linked to the log, to a second log and to the audits file, RESULTS hard-linked to the log, the audits file and FILE, and `consensus-labels` FILE hard-linked to the grades file and the registry, each refused with its line, nothing on stdout and every file's bytes unchanged; FILE and RESULTS each hard-linked to a log holding a bad line, and `consensus-labels`' FILE to a grades file holding one, refused with the output's line, not the input's; on a volume that folds case, FILE spelled in another case than the log refused, skipped elsewhere; FILE, RESULTS and `consensus-labels`' FILE each a symbolic link to another file and written with exit 0 through the link, the link still a link and the inputs unchanged; and the spec, CHANGELOG and Status lines.",
]
V1994_NEW = "  - v1.994 not in this version: the other commands that compare an output path with their inputs, `pairs` (`--out` and `--results`) and `consensus-labels` (`--out`), compare resolved paths alone, as at v1.993, and both write their files in place through the path (`_write_whole`, 10 v1.615), so an output path that is a hard link to an input passes their check there (row SAME1, which v1.998 lifts: v1.612's v1.998 sub-bullets)."
V1615_NEW = "RESULTS naming the log, the audits file or FILE once each path is resolved (from v1.998 also by `os.path.samefile`, v1.612's v1.998 sub-bullets, and from v1.1055, when neither exists, FILE by v1.995's `_folded_name`, its v1.1055 sub-bullets), as `error: --results RESULTS names the log, the audits file or --out`"
V1661_NEW = "FILE naming the grades file or the registry, compared resolved (from v1.998 also by `os.path.samefile`, v1.612's v1.998 sub-bullets), as `error: --out FILE names the grades file or the registry`"
LINE = "- v1.998 (2026-12-16): spec, code and tests (10, row SAME1, review iter-945 nit 2). `pairs` (`--out` and `--results`) and `consensus-labels` (`--out`) also compare the output with the files they compare it with by `os.path.samefile`, so an output hard-linked to an input, or RESULTS hard-linked to FILE, is refused with the line a path naming it gives, exit 2, no file changed, where v1.997 wrote over that input with exit 0. Every message and output is v1.997's."
CLAUSE = 'v1.998, spec, code and tests: `pairs` and `consensus-labels` refuse an output that is a hard link to an input, or a `pairs --results` hard-linked to `--out`, as they refuse one that names it once resolved, where v1.997 wrote over that input and exited 0 (row SAME1)'


def test_design_10_holds_v1_998_after_v1_612s_output():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines)
            if x.startswith("- v1.612 `pairs --log PATH --out FILE [--checked] [--audits PATH]` (row CANARY1k): ")]
    assert lines[at + 2].startswith("  - Output: once every check has passed FILE is written whole")
    assert lines[at + 3:at + 3 + len(ITEMS)] == ITEMS
    assert lines[at + 3 + len(ITEMS)].startswith("  - v1.1055 folded outputs (row SAME2, ")  # from v1.1055 (row SAME2)
    for x in ITEMS + [V1994_NEW, V1615_NEW, V1661_NEW]:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1
    assert V1994_NEW in lines  # v1.994's not-in-this-version sub-bullet points to v1.998
    assert sum(V1615_NEW in x for x in lines) == 1 and sum(V1661_NEW in x for x in lines) == 1  # nit 1


def test_the_changelog_holds_v1_998_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_998_and_the_status_line_leads_with_it until v1.999 (row CAL5),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_998_and_its_clause_comes_second_in_the_status_line until v1.1002 (row CAL6a),
    # whose clause pushed v1.997's off, so v1.998's was the line's last, and
    # test_the_changelog_holds_v1_998_and_its_clause_ends_the_status_line until v1.1003 (row CAL6b), whose
    # clause pushed v1.998's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-207] == LINE
    assert changelog[-208].startswith("- v1.997 (2026-12-16): ")
    assert sum(x.startswith("- v1.998 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.998, " not in status and "(row SAME1)" not in status and CLAUSE not in status  # from v1.1003
    assert "; v1.997, " not in status and "(row CAL4a)" not in status  # from v1.1002 (row CAL6a)
    assert "; v1.994, " not in status and "(row CAL3)" not in status  # from v1.999 (row CAL5)
    assert "; v1.993, " not in status and "(row DOC111)" not in status  # v1.998's clause pushed v1.993's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
