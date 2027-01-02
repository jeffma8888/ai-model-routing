"""DESIGN 10 v1.1029 (row CAL10e, review iter-989 should-fix 1 to 4): v1.1027's stopped-append cut with a v1.999
merged prefix, with a later check that refuses after a passing proof, with `--outcomes ./o.jsonl`, with stdout and
stderr in one buffer and with a stop inside the save after the cut. No package module changes at v1.1029, so these
cases pin what v1.1027's code does; each runs in-process and pins no value by a digest (4.3 v1.715).
"""

import ast
import contextlib
import io
import json
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main
from model_routing.monitor import load_records
from model_routing.stats import Stats

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"


def run(args, one=False):
    """``main(args)``'s exit code, stdout and stderr; with ``one`` both go to stdout's buffer and stderr is ''."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out if one else err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def rows(count=8, extra=False):
    return "".join(json.dumps({"task": "t", "model": "a/m", "item": f"q{n}", "correct": n % 4 != 0,
                               **({"note": 1} if extra else {})}) + "\n" for n in range(count))


def calibrate(folder, one=False, outcomes=None):
    return run(["calibrate", "--results", str(folder / "r.jsonl"), "--stats", str(folder / "s.json"),
                "--outcomes", str(folder / "o.jsonl") if outcomes is None else outcomes], one)


def records(tmp_path):
    """The bytes a run of the eight rows appends to a missing FILE, in a folder of its own."""
    folder = tmp_path / "whole"
    folder.mkdir()
    (folder / "r.jsonl").write_text(rows(), encoding="utf-8")
    code, out, err = calibrate(folder)
    assert (code, err) == (0, ""), err
    return (folder / "o.jsonl").read_bytes()


def stopped(rec):
    """The seven whole records and the eighth cut to 100 bytes, as a stopped append of the eight rows leaves them."""
    lines = rec.splitlines(keepends=True)
    assert len(lines) == 8 and all(len(x) > 101 for x in lines)
    return b"".join(lines[:-1]) + lines[-1][:100]


def snapshot(folder):
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir()) if p.is_file()}


def warning(outcomes, results, number, count, offset):
    return (f"warning: --outcomes {outcomes} ended in a cut line: line {number}, {count} bytes with no line end, the "
            f"first {count} bytes of a record this run appends, as an append of {results} stopped inside a record "
            f"leaves them, so the run cut the file to its first {offset} bytes, its whole lines, and appended its "
            "records after them\n")


def proofs(monkeypatch):
    """Each result ``_stopped_append`` gives in the run, in order."""
    real, given = cli._stopped_append, []

    def proof(*args):
        given.append(real(*args))
        return given[-1]
    monkeypatch.setattr(cli, "_stopped_append", proof)
    return given


# --- a v1.999 merged prefix: the warning's N, B and K are v1.1017's -----------------------------------------------

def test_a_merged_prefix_run_cuts_and_warns_with_v1_1017_s_n_b_and_k(tmp_path, monkeypatch):
    rec = records(tmp_path)
    runs = {}
    for name in ("run", "by-hand"):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "r.jsonl").write_text(rows(4), encoding="utf-8")   # the stats file records the first four rows
        code, out, err = calibrate(folder)
        assert (code, err) == (0, ""), err
        first = (folder / "o.jsonl").read_bytes()
        (folder / "r.jsonl").write_text(rows(), encoding="utf-8")   # RESULTS grows to eight rows
        data = first + stopped(rec)
        offset = len(data) - 100
        (folder / "o.jsonl").write_bytes(data if name == "run" else data[:offset])
        runs[name] = folder, data, offset
    folder, data, offset = runs["run"]
    given = proofs(monkeypatch)
    code, out, err = calibrate(folder)
    assert len(given) == 1 and given[0] == data[offset:]   # held is None: the stats file records the prefix alone
    monkeypatch.undo()
    hand, hand_data, hand_offset = runs["by-hand"]
    hand_code, hand_out, hand_err = calibrate(hand)
    # line 12: the first run's four records, the seven whole ones, then the cut line; v1.999's prefix is 4 lines
    assert (code, err) == (0, warning(folder / "o.jsonl", folder / "r.jsonl", 12, 100, offset))
    assert (hand_code, hand_err) == (0, "")
    # K is the bytes of FILE's first eleven lines, neither v1.999's row count (4) nor its size
    assert offset == len(b"".join(data.splitlines(keepends=True)[:11])) and offset not in (4, len(rows(4).encode()))
    prefix = f"merged {folder / 'r.jsonl'} from line 5: lines 1 to 4, its first {len(rows(4).encode())} bytes, "
    assert out.count(prefix) == 1 and "appended 8 outcomes to " in out
    assert out.replace(str(folder), "FOLDER") == hand_out.replace(str(hand), "FOLDER")
    assert (folder / "o.jsonl").read_bytes() == data[:offset] + rec == (hand / "o.jsonl").read_bytes()
    assert (folder / "s.json").read_bytes() == (hand / "s.json").read_bytes()
    assert len(load_records(str(folder / "o.jsonl"))) == 4 + 7 + 8


# --- a later check refuses after a passing proof ------------------------------------------------------------------

@pytest.mark.parametrize("case", ["repeated", "no-json"])
def test_a_later_check_refuses_after_a_passing_proof_with_file_as_it_was(tmp_path, monkeypatch, case):
    rec = records(tmp_path)
    folder = tmp_path / "run"
    folder.mkdir()
    results, stats, outcomes = folder / "r.jsonl", folder / "s.json", folder / "o.jsonl"
    if case == "repeated":   # v1.1006: a stats file that merged the same rows, each with one key more
        (folder / "x.jsonl").write_text(rows(extra=True), encoding="utf-8")
        code, out, err = run(["calibrate", "--results", str(folder / "x.jsonl"), "--stats", str(stats)])
        assert (code, err) == (0, ""), err
    else:   # a stats file that is no JSON, which v1.1024's helper turns into None
        stats.write_text("not json\n", encoding="utf-8")
    results.write_text(rows(), encoding="utf-8")
    outcomes.write_bytes(stopped(rec))
    before = snapshot(folder)
    given = proofs(monkeypatch)
    code, out, err = calibrate(folder)
    assert len(given) == 1 and given[0] == stopped(rec)[-100:]   # the proof held
    assert (code, out) == (2, "") and err.count("\n") == 1 and "warning" not in err
    if case == "repeated":
        assert err == (f"error: {results} holds rows merged into {stats} already (8 of them; the first task 't', "
                       "model 'a/m', item 'q0', rerun 0), so calibrating it would count them twice; to add new rows, "
                       "calibrate a file of them alone, and to change a merged row, calibrate every results file "
                       "into a new stats file\n")
    else:   # the load's line, where v1.1026 gave v1.1017's refusal
        assert err.startswith(f"error: {stats}: not JSON: ") and "cut line" not in err
    assert snapshot(folder) == before and not list(folder.glob("*.lock"))


def test_the_load_s_line_names_stats_read_as_a_path(tmp_path, monkeypatch):
    # review iter-992 must-fix 2: `Stats.load` is given `Path(args.stats)`, so `./s.json` is named `s.json`
    rec = records(tmp_path)
    folder = tmp_path / "run"
    folder.mkdir()
    (folder / "s.json").write_text("not json\n", encoding="utf-8")
    (folder / "r.jsonl").write_text(rows(), encoding="utf-8")
    (folder / "o.jsonl").write_bytes(stopped(rec))
    before = snapshot(folder)
    monkeypatch.chdir(folder)
    given = proofs(monkeypatch)
    code, out, err = run(["calibrate", "--results", "r.jsonl", "--stats", "./s.json", "--outcomes", "./o.jsonl"])
    assert len(given) == 1 and given[0] == stopped(rec)[-100:]   # the proof held
    assert (code, out) == (2, "") and err.startswith("error: s.json: not JSON: ") and err.count("\n") == 1
    assert snapshot(folder) == before and not list(folder.glob("*.lock"))


# --- the two lines' forms of FILE ---------------------------------------------------------------------------------

@pytest.mark.parametrize("line", ["warning", "changed"])
def test_dot_slash_file_is_named_as_given_by_the_warning_and_as_a_path_by_the_changed_line(tmp_path, monkeypatch,
                                                                                           line):
    rec = records(tmp_path)
    folder = tmp_path / "run"
    folder.mkdir()
    (folder / "r.jsonl").write_text(rows(), encoding="utf-8")
    (folder / "o.jsonl").write_bytes(stopped(rec))
    offset = len(stopped(rec)) - 100
    monkeypatch.chdir(folder)
    args = ["calibrate", "--results", "r.jsonl", "--stats", "s.json", "--outcomes", "./o.jsonl"]
    if line == "warning":
        assert run(args)[::2] == (0, warning("./o.jsonl", "r.jsonl", 8, 100, offset))
        assert (folder / "o.jsonl").read_bytes() == stopped(rec)[:offset] + rec
        return
    real = cli._append_outcomes

    def append(path, recs, appended):   # another process adds one byte between the check and the append
        with open(path, "ab") as handle:
            handle.write(b"x")
        return real(path, recs, appended)
    monkeypatch.setattr(cli, "_append_outcomes", append)
    assert run(args) == (2, "", f"error: --outcomes o.jsonl changed after the run read its cut line, line 8 of 100 "
                                f"bytes after its first {offset} bytes, so the run cut nothing and wrote nothing: "
                                "run again\n")
    assert (folder / "o.jsonl").read_bytes() == stopped(rec) + b"x" and not (folder / "s.json").exists()


# --- the warning comes before the tables ----------------------------------------------------------------------------

def test_the_warning_comes_before_the_tables_when_stdout_and_stderr_are_one_buffer(tmp_path):
    rec = records(tmp_path)
    runs = {}
    for name in ("run", "by-hand"):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "r.jsonl").write_text(rows(), encoding="utf-8")
        data = stopped(rec)
        (folder / "o.jsonl").write_bytes(data if name == "run" else data[:-100])
        runs[name] = folder, calibrate(folder, one=True)
    folder, (code, text, err) = runs["run"]
    hand, (hand_code, hand_text, hand_err) = runs["by-hand"]
    assert (code, err, hand_code, hand_err) == (0, "", 0, "")
    first = warning(folder / "o.jsonl", folder / "r.jsonl", 8, 100, len(stopped(rec)) - 100)
    assert text.startswith(first) and text[len(first):].startswith("task  model  successes")
    assert text[len(first):].replace(str(folder), "FOLDER") == hand_text.replace(str(hand), "FOLDER")


# --- a stop inside the save after the cut -------------------------------------------------------------------------

@pytest.mark.parametrize("when", ["before-replace", "after-replace"])
def test_a_stop_inside_the_save_after_the_cut_leaves_the_cut_and_the_records(tmp_path, monkeypatch, when):
    rec = records(tmp_path)
    folder = tmp_path / "run"
    folder.mkdir()
    (folder / "r.jsonl").write_text(rows(), encoding="utf-8")
    data = stopped(rec)
    offset = len(data) - 100
    (folder / "o.jsonl").write_bytes(data)
    real = Stats.save

    def save(self, path):
        if when == "after-replace":
            real(self, path)
        raise KeyboardInterrupt
    monkeypatch.setattr(Stats, "save", save)
    out, err = io.StringIO(), io.StringIO()   # review iter-992 should-fix 1: the stopped run's own streams
    with pytest.raises(KeyboardInterrupt):
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            main(["calibrate", "--results", str(folder / "r.jsonl"), "--stats", str(folder / "s.json"),
                  "--outcomes", str(folder / "o.jsonl")])
    monkeypatch.undo()
    assert (out.getvalue(), err.getvalue()) == ("", "")   # no warning and no table: the run ended in its save
    # no cut back: the save's handler is `except Exception`, so FILE holds its first K bytes and the records
    assert (folder / "o.jsonl").read_bytes() == data[:offset] + rec
    assert (folder / "s.json").exists() == (when == "after-replace") and not list(folder.glob("*.lock"))
    code, out, err = calibrate(folder)   # the next run finds no cut line
    if when == "before-replace":   # the same command appends the records a second time, with no warning
        assert (code, err) == (0, "")
        assert (folder / "o.jsonl").read_bytes() == data[:offset] + rec + rec
        assert len(load_records(str(folder / "o.jsonl"))) == 7 + 8 + 8
    else:   # the stats file records RESULTS, so v1.990 refuses the same command
        assert (code, out) == (2, "") and err.startswith(f"error: {folder / 'r.jsonl'} is merged into ")
        assert err.endswith(", so calibrating it again would count its trials twice\n")
        assert (folder / "o.jsonl").read_bytes() == data[:offset] + rec


def test_the_save_handler_catches_exception_alone_and_the_warning_follows_the_save():
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    [func] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_calibrate"]
    [inner] = [n for n in ast.walk(func) if isinstance(n, ast.Try)
               and [ast.unparse(s) for s in n.body] == ["merged.save(stats_path)"]]
    assert [ast.unparse(h.type) for h in inner.handlers] == ["Exception"]
    [outer] = [i for i, n in enumerate(func.body) if isinstance(n, ast.Try) and inner in ast.walk(n)]
    [warn] = [i for i, n in enumerate(func.body) if isinstance(n, ast.If) and ast.unparse(n.test) == "trim is not None"]
    assert outer < warn


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

QUOTED = [   # v1.1027's and v1.1024's words the items quote, each in the item it cites
    ("  - v1.1027 the cut back: ", "A run that does not end exit 0 writes no warning line"),
    ("  - v1.1027 the cut in the append: ", "The later checks (v1.990's, v1.999's, v1.1006's) still come before the append"),
    ("  - v1.1027 the proof: ", "The run reads the line again right after v1.1017's check"),
    ("  - v1.1027 limits: ", "The run reads RESULTS twice more when FILE ends in a cut line, once for v1.1024's helper and once for the proof"),
    ("  - v1.1027 limits: ", "a FILE rewritten to the same size is cut"),
    ("  - v1.1024 limits: ", "The run does not tell a stopped append of RESULTS from a cut line another writer or a person left"),
]
ITEMS = [
    "  - v1.1029 a stop inside the save (row CAL10e, review iter-989 should-fix 1; 10 v1.1015, v1.1027): v1.1027 the cut back's `A run that does not end exit 0 writes no warning line` is all v1.1027 says of a run stopped after its append. The save's handler catches an `Exception` alone (v1.1015), since a stop may come after the save's replace, so a `KeyboardInterrupt` or `_Stopped` inside the save after the cut is no cut back: FILE stays cut to its first K bytes with the run's records after them, as v1.1015 order says a run ended after its append and before its save leaves any FILE, the run writes no warning, and the next run finds no cut line in FILE. When the stats file is as it was, the same command then merges RESULTS and appends its records a second time, which `promote` reads as v1.1015 a record twice says; when the stop came after the save's replace, the stats file records RESULTS and the same command is refused by v1.990's line. No byte the cut dropped is lost either way, since the B bytes are the start of one of the records after them (v1.1027 the proof). The warning stays after the save, so only a run that saved the stats file writes it: written before the save, it would also be written by a run whose save then raises, which v1.1027 the cut back leaves with its cut line put back.",
    "  - v1.1029 the later checks (review iter-989 should-fix 3; 10 v1.990, v1.999, v1.1006, v1.1024, v1.1027): v1.1027 the cut in the append's `The later checks (v1.990's, v1.999's, v1.1006's) still come before the append` leaves out the stats file's load, which comes before v1.990's. v1.1024's helper gives None for a stats file it cannot read or load, so such a file is asked for a proof, and when the proof holds the run goes on to the load, which refuses it with its own line, `error: STATS: not JSON: ...` for a stats file that is no JSON, STATS read as a `Path` (`--stats ./s.json` gives `s.json`), where v1.1026 gave v1.1017's refusal; with no proof v1.1017's line stands as at v1.1026. From v1.1029 the list is the stats file's load, v1.990's, v1.999's and v1.1006's checks. A run that one of them refuses after a passing proof ends exit 2 with that check's line, nothing on stdout and no warning, FILE as it was, its cut line in it, and the stats file as it was. A stats file that records a prefix of RESULTS (v1.999) is asked for a proof too, since the helper gives None for any digest but RESULTS's own; a run whose proof holds merges the rows after the prefix, appends every record of RESULTS, as v1.999 does, writes the warning with v1.1017's N, B and K, which v1.999's line count, row count and size do not change, and then stdout's tables and v1.999's `merged RESULTS from line ...` line.",
    "  - v1.1029 path forms (review iter-989 nit 3; 10 v1.1017, v1.1021, v1.1027): the two v1.1027 lines name FILE in two forms, and both are kept. The warning names it as given, as v1.1017's refusal and v1.1024's words do, and the changed line, raised inside the append, names it read as a `Path`, as v1.1021 names an error of the append's calls on its descriptor, so `--outcomes ./o.jsonl` gives `warning: --outcomes ./o.jsonl ended in a cut line: ...` and `error: --outcomes o.jsonl changed after the run read its cut line, ...`. Each line keeps the form of the lines around it, a check's before the append and an error's inside it, and neither shipped line's bytes change.",
    "  - v1.1029 words (review iter-989 nits 1, 2 and 7; 10 v1.1027): v1.1027 the proof's `The run reads the line again right after v1.1017's check` holds as `right after v1.1024's helper, which comes after v1.1017's check`. v1.1027 limits' `The run reads RESULTS twice more when FILE ends in a cut line, once for v1.1024's helper and once for the proof` holds when the stats file exists and the helper gives None, so the proof is asked; with no stats file the helper returns before it reads RESULTS, so the run reads it once more, for the proof, and with a stats file that records RESULTS the run reads it once more, for the helper, and is refused with no proof. v1.1027 limits' `a FILE rewritten to the same size is cut` holds, and when that run then ends in an `Exception` or a stop of its append or an `Exception` of its save, the cut back writes back the B bytes the proof read, not the last B bytes the other writer left, so FILE then holds the other writer's first K bytes and the run's cut line after them.",
    "  - v1.1029 earlier words and unchanged (review iter-989 should-fix 4; 10 v1.1024, v1.1027): v1.1024 limits' `The run does not tell a stopped append of RESULTS from a cut line another writer or a person left` holds to v1.1026 in every case and from v1.1027 in the merged case alone, where no proof is asked; in every other case the run tells a cut line whose bytes start one of its records, which it cuts, from any other, which it refuses, though it cannot tell a stopped append from another writer's line that starts one (v1.1027 limits). v1.1027 the cut in the append's list of later checks holds as v1.1029 the later checks gives it, and v1.1027 the cut back's `A run that does not end exit 0 writes no warning line` holds, a run stopped inside its save among them. Unchanged: every byte of model_routing/, so every line, exit code and file of every `calibrate` run and the order of its checks; every README transcript and evidence file, `promote`, `load_records` and `model_routing.__all__`; v1.1027's items as written.",
    "  - v1.1029 tests (tests/test_calibrate_stopped_append_words_v1_1029.py): a stats file that records RESULTS's first four rows, made by a run with `--outcomes FILE`, and FILE then ending in the cut line of an eight-row RESULTS's stopped append, its eighth record cut to 100 bytes, exiting 0 with the warning (N 12, B 100, K the bytes of FILE's first eleven lines), v1.999's line on stdout, and the stdout and stats file of the same command on FILE cut by hand; v1.1006's repeated rows (a stats file that merged the same rows, each with one key more) and a stats file that is no JSON, each refused after a passing proof by its own line, FILE and the stats file as they were and no warning, and the load's line for `--stats ./s.json` from the stats file's folder; `--outcomes ./o.jsonl` from FILE's folder on the warning and on the changed line; the warning before the tables when stdout and stderr are one buffer; a `KeyboardInterrupt` of the save after the cut, before and after the save's replace, each leaving FILE its first K bytes and then the records, nothing on stdout or stderr and no lock file, and before the replace no stats file, the same command then exiting 0 with no warning and FILE holding the records twice, and after it the saved stats file, the same command then refused by v1.990's line with FILE as the stop left it; and these items, the CHANGELOG line and the Status clause. tests/test_calibrate_stopped_append_v1_1027.py's items test finds these items after its own.",
]
LINE = "- v1.1029 (2026-12-18): docs and tests (10, row CAL10e, review iter-989 should-fix 1 to 4). DESIGN 10 says that a stop inside `calibrate --outcomes FILE`'s save after v1.1027's cut leaves FILE cut with the records after it and no warning, so the same command appends them again unless the save was done, names the stats file's load among the checks after the proof, and keeps both lines' forms of FILE; tests pin the warning with a v1.999 merged prefix and two later checks' refusals after a passing proof. No package module, README transcript or evidence file changes."
CLAUSE = "v1.1029, docs and tests: DESIGN 10 says what a stop inside `calibrate --outcomes FILE`'s save after v1.1027's cut leaves and names the stats file's load among the checks after the proof, and tests pin the warning with a merged prefix (row CAL10e)"


def test_the_items_follow_v1_1027_s_and_precede_v1_1031_s():
    # named test_the_items_follow_v1_1027_s_and_precede_promote until v1.1031 (row STATS2), whose items follow
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1027 code and tests: `_stopped_append(")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1031 leftovers (row STATS2, ")  # from v1.1031
    for item in ITEMS:
        assert lines.count(item) == 1 and item.isascii() and not any(d in item for d in NO_DASH)
        assert len(item.encode("utf-8")) <= 6000
    for start, words in QUOTED:
        [cited] = [x for x in lines if x.startswith(start)]
        assert cited.count(words) == 1 and any(words in item for item in ITEMS)


def test_the_changelog_holds_v1_1029_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1029_and_the_status_line_leads_with_it until v1.1030 (row OUT5),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1029_and_its_clause_comes_second_in_the_status_line until v1.1034 (row DOC115),
    # whose clause pushed v1.1029's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-172] == LINE
    assert changelog[-173].startswith("- v1.1028 (2026-12-18): ")
    assert changelog[-171].startswith("- v1.1030 (2026-12-18): ")  # from v1.1030 (row OUT5)
    assert sum(x.startswith("- v1.1029 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1024, " not in status and "(row CAL10b)" not in status  # v1.1029's clause pushed v1.1024's off
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # from v1.1032 (row DOC114)
    assert "; v1.1026, " not in status and "(row CAL10d)" not in status  # from v1.1031 (row STATS2)
    assert "; v1.1025, " not in status and "(row CAL10c)" not in status  # from v1.1030 (row OUT5)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
