"""DESIGN 10 v1.1015 (row CAL9, SCOUT iter 970): `calibrate --outcomes FILE` appends FILE's records before it saves
the stats file, so a run killed between the two leaves nothing that refuses the same command run again.

To v1.1014 the run saved the stats file and then appended FILE, so a run killed at the append left a stats file that
records the results file's digest and a FILE without its records, and every rerun was refused by v1.990's line. From
v1.1015 a run killed before its append is done leaves the stats file as it was, and the rerun merges and appends; one
killed after its append and before its save leaves the records in FILE, which the rerun appends again, and `promote`
reads each repeated record once. The kills run in processes of their own, so this file pins no value by a hash (4.3
v1.715): it compares with a run not ended in a folder of its own, and tests/test_calibrate_append_first_bytes_v1_1015.py
pins that run's bytes. Committed ahead of the code (v1.1015 red commit).
"""

import ast
import contextlib
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main
from model_routing.stats import Stats

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
NO_DASH = ("\u2013", "\u2014")
POSIX = pytest.mark.skipif(os.name != "posix", reason="POSIX os.kill(pid, 0), which --take-stale-lock's check asks")
CALIBRATE = ["calibrate", "--results", "demo-run/outcomes.jsonl", "--stats", "demo-run/paired-stats.json",
             "--outcomes", "demo-run/paired.jsonl"]
PROMOTE = ["promote", "--task", "demo_faithfulness_judge", "--challenger", "demo/atlas-max", "--margin", "0.02",
           "--outcomes", "demo-run/paired.jsonl", "--registry", "demo-run/models.json", "--tasks", "demo-run/tasks.json",
           "--stats", "demo-run/paired-stats.json"]
DIGEST = "5490bfdc336c30558f21dfd2e047fc5af923399ed9239f33ac10b9105c6918ec"   # the README's dataset_sha256
# a child run of `main` with one function replaced by an exit that runs no handler, as SIGKILL ends a process
CHILD = """import os, sys
import model_routing.cli as cli
import model_routing.stats as stats
def die(*args, **kwargs):
    os._exit(137)
if sys.argv[1] == "append":
    cli._append_outcomes = die
else:
    stats.Stats.save = die
sys.exit(cli.main(sys.argv[2:]))
"""
WARNING = re.compile(r"warning: took over demo-run/paired-stats\.json\.lock, left by process \d+ of this host, which "
                     r"is no longer running\n")


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def transcript(command):
    """The stdout README.md gives for ``$ model-routing <command>``, from its text block."""
    text = README.read_text(encoding="utf-8")
    start = text.index("```text\n$ model-routing " + " ".join(command) + "\n")
    block = text[start:text.index("\n```", start)]
    return "\n".join(block.split("\n")[2:]) + "\n"


def demo(folder, monkeypatch):
    folder.mkdir(exist_ok=True)
    monkeypatch.chdir(folder)
    assert run(["demo", "--out", "demo-run"])[0] == 0
    return folder / "demo-run"


def split(run_dir):
    """The demo's outcomes file in two results files, its first 600 lines and the rest."""
    lines = (run_dir / "outcomes.jsonl").read_bytes().splitlines(keepends=True)
    (run_dir / "first.jsonl").write_bytes(b"".join(lines[:600]))
    (run_dir / "second.jsonl").write_bytes(b"".join(lines[600:]))


FIRST = ["calibrate", "--results", "demo-run/first.jsonl", "--stats", "demo-run/paired-stats.json"]
SECOND = ["calibrate", "--results", "demo-run/second.jsonl", "--stats", "demo-run/paired-stats.json",
          "--outcomes", "demo-run/paired.jsonl"]


def not_ended(folder, monkeypatch, *commands, halves=False):
    """The stats file's and FILE's bytes after ``commands``, each run in-process and none ended, in a demo folder of
    their own; with ``halves`` the outcomes file split first."""
    run_dir = demo(folder, monkeypatch)
    if halves:
        split(run_dir)
    for command in commands:
        code, out, err = run(command)
        assert (code, err) == (0, ""), err
    return (run_dir / "paired-stats.json").read_bytes(), (run_dir / "paired.jsonl").read_bytes()


def _child_env():
    """The child runs in a temp folder, so it finds the package through PYTHONPATH, installed or not."""
    return {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, [str(ROOT), os.environ.get("PYTHONPATH")]))}


def killed(folder, where, args):
    return subprocess.run([sys.executable, "-c", CHILD, where, *args], cwd=folder, capture_output=True, text=True, env=_child_env())


def rerun(folder, args):
    return subprocess.run([sys.executable, "-c", "import sys; import model_routing.cli as c; sys.exit(c.main(sys.argv[1:]))",
                           *args], cwd=folder, capture_output=True, text=True, env=_child_env())


def test_a_run_not_ended_prints_the_readme_s_lines_and_promote_reads_its_file(tmp_path, monkeypatch):
    run_dir = demo(tmp_path, monkeypatch)
    code, out, err = run(CALIBRATE)
    assert (code, err) == (0, "") and out == transcript(CALIBRATE)
    assert out.rstrip("\n").split("\n")[-2:] == [   # v1.1014's order: `wrote`, then `appended`
        "wrote demo-run/paired-stats.json",
        "appended 1200 outcomes to demo-run/paired.jsonl, dataset_sha256 " + DIGEST]
    assert not (run_dir / "paired-stats.json.lock").exists()
    assert Stats.load(run_dir / "paired-stats.json").results_sha256() == (DIGEST,)
    code, out, err = run(PROMOTE)
    assert (code, err) == (0, "") and out == transcript(PROMOTE)


@POSIX
def test_a_run_killed_at_the_append_leaves_the_stats_file_unwritten_and_the_rerun_merges_and_appends(tmp_path,
                                                                                                   monkeypatch):
    stats, outcomes = not_ended(tmp_path / "whole", monkeypatch, CALIBRATE)
    folder = tmp_path / "killed"
    run_dir = demo(folder, monkeypatch)
    child = killed(folder, "append", CALIBRATE)
    assert (child.returncode, child.stdout, child.stderr) == (137, "", "")
    assert not (run_dir / "paired-stats.json").exists()   # v1.1014 saved it here, 1,200 trials and the digest
    assert not (run_dir / "paired.jsonl").exists()
    assert (run_dir / "paired-stats.json.lock").is_file()   # SIGKILL leaves LOCK (v1.1001)
    again = rerun(folder, CALIBRATE + ["--take-stale-lock"])
    assert again.returncode == 0, again.stderr   # v1.1014: exit 2 with v1.990's merged-already line
    assert WARNING.fullmatch(again.stderr) and again.stdout == transcript(CALIBRATE)
    assert (run_dir / "paired-stats.json").read_bytes() == stats and (run_dir / "paired.jsonl").read_bytes() == outcomes
    assert not (run_dir / "paired-stats.json.lock").exists()


@POSIX
def test_a_run_killed_at_the_append_into_a_stats_file_keeps_its_bytes(tmp_path, monkeypatch):
    stats, outcomes = not_ended(tmp_path / "whole", monkeypatch, FIRST, SECOND, halves=True)
    folder = tmp_path / "killed"
    run_dir = demo(folder, monkeypatch)
    split(run_dir)
    assert run(FIRST)[0] == 0
    before = (run_dir / "paired-stats.json").read_bytes()
    child = killed(folder, "append", SECOND)
    assert child.returncode == 137 and (run_dir / "paired-stats.json").read_bytes() == before
    assert not (run_dir / "paired.jsonl").exists()
    again = rerun(folder, SECOND + ["--take-stale-lock"])
    assert again.returncode == 0 and WARNING.fullmatch(again.stderr), again.stderr
    assert (run_dir / "paired-stats.json").read_bytes() == stats and (run_dir / "paired.jsonl").read_bytes() == outcomes
    assert len(Stats.load(run_dir / "paired-stats.json").results_sha256()) == 2
    records = [json.loads(x) for x in outcomes.decode("utf-8").splitlines()]
    assert len(records) == 600 and len({r["dataset_sha256"] for r in records}) == 1


@POSIX
def test_a_run_killed_at_the_save_after_the_append_leaves_the_records_and_the_rerun_appends_them_again(tmp_path,
                                                                                                    monkeypatch):
    stats, outcomes = not_ended(tmp_path / "whole", monkeypatch, CALIBRATE)
    folder = tmp_path / "killed"
    run_dir = demo(folder, monkeypatch)
    child = killed(folder, "save", CALIBRATE)
    assert (child.returncode, child.stdout, child.stderr) == (137, "", "")
    assert not (run_dir / "paired-stats.json").exists()
    assert (run_dir / "paired.jsonl").read_bytes() == outcomes   # v1.1014: no FILE, its append came after the save
    again = rerun(folder, CALIBRATE + ["--take-stale-lock"])
    assert again.returncode == 0 and WARNING.fullmatch(again.stderr), again.stderr
    assert again.stdout == transcript(CALIBRATE)
    assert (run_dir / "paired-stats.json").read_bytes() == stats
    assert (run_dir / "paired.jsonl").read_bytes() == outcomes + outcomes   # 2,400 lines, each record twice
    assert Stats.load(run_dir / "paired-stats.json").results_sha256() == (DIGEST,)
    code, out, err = run(PROMOTE)   # pair_outcomes reads an agreeing repeat once (4.7, 10 v1.603)
    assert (code, err) == (0, "") and out == transcript(PROMOTE)


POSIX_USER = pytest.mark.skipif(sys.platform == "win32" or not hasattr(os, "geteuid") or os.geteuid() == 0,
                                reason="a mode that refuses a write needs a POSIX user who is not root")


def results_rows(path):
    path.write_text("".join(json.dumps({"task": "t", "model": "a/m", "item": f"q{n}", "correct": n % 4 != 0}) + "\n"
                            for n in range(8)), encoding="utf-8")
    return path


def full_volume(self, path):
    raise OSError(28, "No space left on device", str(path))


@pytest.mark.parametrize("held", [None, b"", b'{"task": "x"}\n', b'{"task": "x"}'],
                         ids=["no-file", "empty", "line-end", "no-line-end"])
def test_a_save_that_raises_cuts_file_back_to_its_bytes_before_the_append(tmp_path, monkeypatch, held):
    results, stats, outcomes = results_rows(tmp_path / "r.jsonl"), tmp_path / "s.json", tmp_path / "o.jsonl"
    if held is not None:
        outcomes.write_bytes(held)
    monkeypatch.setattr(Stats, "save", full_volume)
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)])
    assert (code, out, err) == (2, "", f"error: [Errno 28] No space left on device: '{stats}'\n")
    assert (outcomes.read_bytes() if held is not None else outcomes.exists()) == (held if held is not None else False)
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(["r.jsonl"] + (["o.jsonl"] if held is not None else []))


@pytest.mark.skipif(not hasattr(os, "symlink") or sys.platform == "win32", reason="a symbolic link")
def test_a_save_that_raises_removes_the_target_a_link_s_append_made_and_keeps_the_link(tmp_path, monkeypatch):
    results, stats = results_rows(tmp_path / "r.jsonl"), tmp_path / "s.json"
    link = tmp_path / "o.jsonl"
    link.symlink_to("target.jsonl")   # dangling, as v1.996 lets through: the append makes target.jsonl
    monkeypatch.setattr(Stats, "save", full_volume)
    assert run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(link)])[0] == 2
    assert link.is_symlink() and not (tmp_path / "target.jsonl").exists()


@POSIX_USER
def test_a_stats_file_the_user_may_not_write_leaves_file_as_it_was(tmp_path):
    results, stats, outcomes = results_rows(tmp_path / "r.jsonl"), tmp_path / "s.json", tmp_path / "o.jsonl"
    assert run(["calibrate", "--results", str(results), "--stats", str(stats)])[0] == 0
    more = results_rows(tmp_path / "more.jsonl")
    more.write_text(more.read_text(encoding="utf-8").replace('"q', '"z'), encoding="utf-8")
    outcomes.write_bytes(b'{"task": "x"}')
    before = stats.read_bytes()
    stats.chmod(0o444)
    try:
        code, out, err = run(["calibrate", "--results", str(more), "--stats", str(stats), "--outcomes", str(outcomes)])
    finally:
        stats.chmod(0o644)
    assert (code, out, err) == (2, "", f"error: [Errno 13] Permission denied: '{stats}'\n")
    assert outcomes.read_bytes() == b'{"task": "x"}' and stats.read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["more.jsonl", "o.jsonl", "r.jsonl", "s.json"]


def test_a_run_not_ended_keeps_file_s_records_and_cuts_nothing(tmp_path):
    results, stats, outcomes = results_rows(tmp_path / "r.jsonl"), tmp_path / "s.json", tmp_path / "o.jsonl"
    outcomes.write_bytes(b'{"task": "x"}')
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)])
    assert (code, err) == (0, "") and stats.is_file()
    lines = outcomes.read_bytes().split(b"\n")
    assert lines[0] == b'{"task": "x"}' and len(lines) == 10 and lines[-1] == b""   # the lead, 8 records, the end


def test_the_append_comes_right_before_the_save():
    # to v1.1015 the append and the save's try were two statements after merged.record_items(keys), the append
    # after `file_size = _outcomes_size(outcomes_path)`; from v1.1016 (row CAL9b) both sit in one try, whose
    # statements tests/test_calibrate_own_bytes_v1_1016.py pins, and _outcomes_size is gone
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    [func] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_calibrate"]
    texts = [ast.unparse(n) for n in func.body]
    [at] = [i for i, x in enumerate(texts) if x.startswith("try:\n    if records is not None:\n        try:\n"
                                                             "            _append_outcomes(")]
    assert texts[at - 2] == "merged.record_items(keys)" and texts[at - 1].startswith("appended = {")
    assert "    try:\n        merged.save(stats_path)\n    except Exception:\n" in texts[at]   # never _Stopped
    assert not hasattr(cli, "_outcomes_size")
    assert issubclass(cli._Stopped, BaseException) and not issubclass(cli._Stopped, Exception)
    calls = [n for n in ast.walk(func) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == "_append_outcomes"]
    assert len(calls) == 1
    assert texts[-2] == ("if records is not None:\n    print(f'appended {len(records)} outcomes to {outcomes_path}, "
                         "dataset_sha256 {digest}')")
    source = Path(cli.__file__).read_text(encoding="utf-8")
    assert "the append comes after the stats file is saved" not in source
    assert source.count("# v1.996: asked before any write, the append among them (v1.1015)") == 1


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1015 append first (row CAL9, SCOUT iter 970; 10 v1.602, v1.990, v1.1008): to v1.1014 `calibrate --outcomes FILE` saved the stats file and then appended FILE's records, so a run ended between the two, by SIGKILL or a power loss say, left a stats file that records RESULTS's digest and a FILE without its records, and every later run of the same command was refused by v1.990's line, so FILE never got them and `promote --outcomes FILE` paired fewer items with exit 0: the README's `calibrate` of the demo's `outcomes.jsonl` into a new stats file, ended at the append, left a stats file of 1,200 trials and one digest, no FILE and LOCK, and the same command with `--take-stale-lock`, as a scheduled job reruns it, took over LOCK and exited 2 with v1.990's line, as every run after it did.",
    "  - v1.1015 order: the run appends FILE's records after every check and every step that can refuse, right before it saves the stats file, so a run ended before its append is done leaves the stats file as it was, and the same command run again merges RESULTS and appends its records; a run ended after its append and before its save is done leaves FILE holding the records and the stats file as it was, and the run again merges and appends them a second time. A save that raises, which 4.3 v1.1000's `.save` does only before its replace, so with the stats file as it was, cuts FILE back to its bytes before the append, or removes it, a link's target, when the run made it, and the run ends with the save's error, so it writes nothing, as at v1.1014: a stats file the user may not write, a folder of it the user may not write, a full volume, and on Python 3.14, whose `Path.exists` is False for a path under a folder the user may not search, a stats file there. stdout keeps v1.1014's lines in their order, the `appended` line still last, after `wrote`; stderr and the exit code are unchanged.",
    "  - v1.1015 a record twice: `pair_outcomes`, which `promote --outcomes FILE` calls, reads an agreeing repeat of an item once and refuses a conflicting one (4.7; 10 v1.603's `pair_outcomes` counts each repeated item once), and a run again of the same RESULTS writes the same records, so a FILE holding them twice gives `promote` the output of one holding them once: the README's `promote` of `demo/atlas-max` prints the same lines on the README's FILE and on that FILE with its 1,200 records appended again.",
    "  - v1.1015 limits: a run ended inside its append, by SIGKILL, a power loss or a full volume, leaves the records it has written, the last perhaps cut short with no line end, and the stats file as it was; the run again writes v1.602's line end first and then every record, so FILE holds the cut line between whole records, at which `promote --outcomes FILE` stops with exit 2, as it did at v1.1014 after a run ended there once its save was done. An `OSError` of the cut back is not raised, the save's is, and FILE then holds the records, which the run again appends a second time. A RESULTS changed before the run again is another file with another digest (v1.990), so FILE then holds the first run's records under their digest beside the new run's under theirs, and `promote` names one with `--dataset-sha256` (10 v1.603).",
    "  - v1.1015 earlier words: v1.996 limits' `still ends the run at the append after the stats file is saved, as at v1.995`, v1.997 limits' `each after the stats file is saved` and the comment on v1.996's check, `the append comes after the stats file is saved, so ask first`, hold to v1.1014; from v1.1015 such a run ends at the append before the save, the stats file as it was, and the comment says the check comes before any write. v1.1002 SIGTERM's words that a stop after the save leaves what the run has appended to an `--outcomes` FILE hold to v1.1014, when the append came after the save; from v1.1015 the append is done before the save, so a stop after the append leaves FILE holding the records, with the stats file as it was when the stop comes before its save is done and the new one whole when it comes after.",
    "  - v1.1015 not chosen: a record of the pending append in the stats file, finished by the run again, adds a key that every reader of a stats file loads and leaves the append to a later run, whose FILE may be another file; v1.990's line naming a remedy leaves a person to write FILE's records from RESULTS by hand.",
    "  - v1.1015 unchanged: every check, refusal, line, exit code and byte of a run not ended before it is done, with `--outcomes` the stats file's and FILE's bytes among them, so every README transcript and evidence file; every run without `--outcomes`; v1.990's line, which a run whose stats file records RESULTS's digest still gets, whatever FILE holds; `_append_outcomes` and `model_routing.__all__`.",
    "  - v1.1015 code: `_cmd_calibrate` (model_routing/cli.py) calls `_append_outcomes(FILE, records)`, when `--outcomes` is given, right before `merged.save(stats_path)` and prints its `appended` line where v1.1014 did; it takes FILE's size first by `_outcomes_size`, None for no file, and on an `Exception` from the save, never `_Stopped` or `KeyboardInterrupt`, which may come after the replace, calls `_cut_outcomes(FILE, size)`, `os.truncate` to the size or `os.remove` of `os.path.realpath(FILE)` for None, and raises the save's error again; the comment on v1.996's check says the check comes before any write.",
    "  - v1.1015 tests (tests/test_calibrate_append_first_v1_1015.py): the README's `calibrate` in a child process ended by `os._exit(137)` at `_append_outcomes` leaving no stats file, no FILE and LOCK, and the same command with `--take-stale-lock` then exiting 0 with the takeover warning and the README's stdout, the stats file's and FILE's bytes those of a run not ended in a folder of its own; into a stats file holding another results file, ended at the append, its bytes unchanged and the run again giving the bytes of the two files calibrated in turn; ended at `Stats.save` after the append, FILE holding the records once and no stats file, and the run again exiting 0 with the stats file's bytes the same and FILE the records twice, on which the README's `promote` prints its README lines; a save that raises, patched to an `OSError` of a full volume, a stats file the user may not write and, on 3.14, one under a folder the user may not search, each leaving FILE's bytes as they were, a FILE that ends in no line end among them, and no FILE when the run made it, through a link too; `_append_outcomes` called right before `merged.save` among `_cmd_calibrate`'s statements; and the spec, CHANGELOG and Status lines. tests/test_calibrate_append_first_bytes_v1_1015.py pins by sha256 the stats file's and FILE's bytes of a run not ended, the bytes v1.1014 wrote, which hold no bound, so the pins hold with `z` moved (4.3 v1.715).",
]
LINE = "- v1.1015 (2026-12-17): spec, code and tests (10, row CAL9). `calibrate --outcomes FILE` appends FILE's records before it saves the stats file, not after, so a run killed between the two no longer leaves a stats file recording the results file and a FILE without its records, every rerun refused as merged. The same command run again merges and appends, twice over if the kill came after the append, which `promote` reads once, and every README transcript and evidence file is unchanged."
CLAUSE = "v1.1015, spec, code and tests: `calibrate --outcomes FILE` appends FILE's records before it saves the stats file, so a run killed between the two is merged and appended by the same command run again, where v1.1014 refused every rerun as merged (row CAL9)"


def test_the_spec_items_follow_v1_1013_s_and_precede_promote():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1013 tests (tests/test_calibrate_stale_age_tick_v1_1013.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1016 (row CAL9b) its items follow v1.1015's, before v1.603's promote bullet
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1016 own bytes (row CAL9b, review iter-973; ")
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1015_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_line_ends_the_file_and_the_status_line_leads_with_v1_1015 until v1.1016 (row
    # CAL9b), whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1015_and_its_clause_comes_second_in_the_status_line until v1.1019 (row CAL9d),
    # whose clause pushed v1.1014's off, so v1.1015's was the line's last, and
    # test_the_changelog_holds_v1_1015_and_its_clause_ends_the_status_line until v1.1020 (row ARGS1), whose
    # clause pushed v1.1015's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-80] == LINE and len(LINE.encode("utf-8")) <= 600 and LINE.isascii()
    assert changelog[-79].startswith("- v1.1016 (2026-12-17): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1094, 2026-12-23 (v1.1094, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1015, " not in status and "(row CAL9)" not in status  # from v1.1020 (row ARGS1)
    assert "; v1.1014, " not in status and "(row CAL8b)" not in status  # from v1.1019 (row CAL9d)
    assert status.count("; v1.") == 4 and status.endswith("(row EXEC3a); earlier versions are in CHANGELOG.md)")
    assert "; v1.1010, " not in status and "(row CAL7c)" not in status
