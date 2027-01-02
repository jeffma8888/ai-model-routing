"""DESIGN 10 v1.1061 (row SAME3, review iter-1029 must-fix 1): `calibrate --outcomes FILE` with FILE or the stats
file a name too long gives one line and one order of checks on every Python version CI runs.

To v1.1060 v1.995's `_folded_name(FILE, stats)` let out the `OSError` that 3.10 to 3.13's `Path.exists` raises for a
name too long (ENAMETOOLONG), which 3.14's reads as missing, and the gzip, appendable and cut-line checks after it
asked `Path` predicates of FILE that raise there too, so 3.10 to 3.13 printed the system's line before checks that
3.14 made first. From v1.1061 the comparison asks `_folded_stats`, `_folded_name` as 3.14 runs it, the stats file is
read when `os.path.exists` finds it, and the FILE checks ask `os.path` predicates, which read every `OSError` as
false on every version. Committed ahead of the code (v1.1061 red commit); the two-names cases and the
`_folded_stats` pins came with the fix of review iter-1036 must-fix 1.
"""

import ast
import errno
import hashlib
import json
import os
from pathlib import Path

import pytest

from test_calibrate_append_v1_996 import POSIX_USER, cannot
from test_calibrate_regular_v1_997 import Locked
from test_cli_gzip_outcomes_v1_968 import RESULTS, jsonl, run, snapshot
from test_cli_gzip_outcomes_v1_969 import outcomes_block

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CLI = ROOT / "model_routing" / "cli.py"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
LONG_FILE = "o" * 300 + ".jsonl"  # longer than a volume's 255-byte name, which 3.10 to 3.13's Path.exists raises on
LONG_STATS = "s" * 300 + ".json"
PAIRS = {"caseless": ("a" * 300 + ".json", "A" * 300 + ".json"),   # one caseless name: one file, as on 3.14
         "distinct": ("a" * 300 + ".jsonl", "b" * 300 + ".json")}
TRIAL = {"task": "draft", "model": "v/cheap", "correct": True, "item": "q1"}
RUN_LINE = {"workflow": "review", "routes": [{"step": "draft", "route": "v/cheap"},
                                             {"step": "check", "route": "v/strong"}], "correct": True, "cost_usd": 0.125}
NO_ITEM = {"task": "t", "model": "a/m", "correct": True}
OLD_LINE = {"task": "t", "model": "a/m", "item": "z", "correct": True, "dataset_sha256": "0" * 64}
WORKFLOWS = {"workflows": [{"id": "review", "steps": ["draft", "check"], "bar": 0.5, "min_samples": 5}]}


def too_long(path):
    return f"error: [Errno {errno.ENAMETOOLONG}] {os.strerror(errno.ENAMETOOLONG)}: '{path}'\n"


def setup(d, kind, long_side, file_exists):
    """The results file of ``kind`` in ``d``, the stats and outcomes paths (one a name too long), and the extra argv."""
    results = d / "results.jsonl"
    extra = []
    if kind in ("good", "merged"):
        results.write_bytes(jsonl(RESULTS))
    elif kind == "runline":
        results.write_bytes(jsonl([TRIAL, RUN_LINE]))
        (d / "workflows.json").write_text(json.dumps(WORKFLOWS), encoding="utf-8")
        extra = ["--workflows", str(d / "workflows.json")]
    elif kind == "noitem":
        results.write_bytes(jsonl([NO_ITEM]))
    else:
        results.write_bytes(jsonl(RESULTS[:2]) + b"{not json\n")
    stats = d / (LONG_STATS if long_side == "stats" else "stats.json")
    outcomes = d / (LONG_FILE if long_side == "file" else "outcomes.jsonl")
    if kind == "merged":
        assert run(["calibrate", "--results", str(results), "--stats", str(stats)])[0] == 0
    if file_exists:
        outcomes.write_bytes(jsonl([OLD_LINE]))
    return results, stats, outcomes, extra


def wanted(kind, results, stats, long_path):
    if kind == "good":
        return too_long(long_path)
    if kind == "merged":
        digest = hashlib.sha256(results.read_bytes()).hexdigest()
        return (f"error: {results} is merged into {stats} already (results sha256 {digest}), so calibrating it again "
                "would count its trials twice\n")
    if kind == "runline":
        return f"error: --outcomes keeps one outcome per item, and a run line is a whole run: {RUN_LINE!r}\n"
    if kind == "noitem":
        return f"error: an outcome row needs a non-empty string 'item': {NO_ITEM!r}\n"
    return None   # badjson: load_records' line, pinned by its start


CASES = [("file", kind, False) for kind in ("good", "merged", "runline", "noitem", "badjson")] + \
        [("stats", kind, exists) for kind in ("good", "runline", "noitem", "badjson") for exists in (False, True)]


# --- a name too long: one line per case on every version ----------------------------------------------------------

@pytest.mark.parametrize("long_side, kind, file_exists", CASES,
                         ids=[f"{a}-{b}{'-file-exists' if c else ''}" for a, b, c in CASES])
def test_a_name_too_long_gets_one_line_on_every_version(tmp_path, long_side, kind, file_exists):
    results, stats, outcomes, extra = setup(tmp_path, kind, long_side, file_exists)
    before = snapshot(tmp_path)
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(stats), *extra,
                          "--outcomes", str(outcomes)])
    want = wanted(kind, results, stats, outcomes if long_side == "file" else stats)
    assert (code, out) == (2, "")
    if want is None:
        assert err.startswith(f"error: {results}:3: invalid JSON: ") and err.count("\n") == 1
    else:
        assert err == want
    assert snapshot(tmp_path) == before


def test_a_file_name_too_long_is_refused_by_a_later_check_before_its_own_line(tmp_path):
    """The order: a results file merged already is named before the FILE whose name is too long, as on 3.14."""
    results, stats, outcomes, extra = setup(tmp_path, "merged", "file", False)
    first = run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)])
    assert first[0] == 2 and " is merged into " in first[2] and "too long" not in first[2]
    (tmp_path / "again").mkdir()
    fresh = tmp_path / "again" / "results.jsonl"
    fresh.write_bytes(jsonl(RESULTS[:3]))
    assert run(["calibrate", "--results", str(fresh), "--stats", str(tmp_path / "again" / "stats.json"),
                "--outcomes", str(tmp_path / "again" / LONG_FILE)]) == (2, "", too_long(tmp_path / "again" / LONG_FILE))
    assert sorted(p.name for p in (tmp_path / "again").iterdir()) == ["results.jsonl"]


# --- both a name too long (review iter-1036 must-fix 1) -----------------------------------------------------------

BOTH = [(pair, kind) for pair in ("caseless", "distinct") for kind in ("good", "noitem", "badjson")]


@pytest.mark.parametrize("pair, kind", BOTH, ids=[f"{a}-{b}" for a, b in BOTH])
def test_both_names_too_long_get_one_line_on_every_version(tmp_path, pair, kind):
    """One caseless name is one file, refused by v1.995's line; two names go on, FILE met first, at its append."""
    results = setup(tmp_path, kind, None, False)[0]
    outcomes, stats = (tmp_path / name for name in PAIRS[pair])
    before = snapshot(tmp_path)
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)])
    assert (code, out) == (2, "")
    if kind == "badjson":
        assert err.startswith(f"error: {results}:3: invalid JSON: ") and err.count("\n") == 1
    elif pair == "caseless":
        assert err == f"error: --outcomes {outcomes} names the results or the stats file\n"
    else:
        assert err == (too_long(outcomes) if kind == "good" else wanted("noitem", results, stats, None))
    assert snapshot(tmp_path) == before


# --- a stats file under a folder the user may not search (v1.997 unchanged, restated) -----------------------------

@POSIX_USER
@pytest.mark.parametrize("where", ["missing-folder", "missing", "exists"])
def test_a_stats_file_under_a_folder_the_user_may_not_search_gets_one_line_on_every_version(tmp_path, where):
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    stats = tmp_path / "locked" / "stats.json"
    outcomes = tmp_path / ("missing" if where == "missing-folder" else ".") / "outcomes.jsonl"
    if where == "exists":
        outcomes.write_bytes(jsonl([OLD_LINE]))
    lock = Locked(tmp_path)
    before = snapshot(tmp_path)
    with lock:
        got = run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)])
    want = (cannot(outcomes, "its folder does not exist") if where == "missing-folder"
            else f"error: [Errno 13] Permission denied: '{stats}'\n")
    assert got == (2, "", want)
    assert snapshot(tmp_path) == before


# --- the code ------------------------------------------------------------------------------------------------------

def function(name):
    [fn] = [n for n in ast.parse(CLI.read_text(encoding="utf-8")).body if isinstance(n, ast.FunctionDef) and n.name == name]
    return fn


def test_v1_602s_comparison_asks_folded_stats():
    texts = [ast.unparse(n.test) for n in outcomes_block() if isinstance(n, ast.If)]
    [results] = [x for x in texts if "_resolved(args.results)" in x]
    assert results == ("_resolved(outcomes_path) in (_resolved(args.results), _resolved(stats_path)) or "
                       "_same_file(outcomes_path, Path(args.results), stats_path) or "
                       "_folded_stats(outcomes_path, stats_path)")


def test_folded_stats_is_folded_name_as_3_14_runs_it():
    body = [ast.unparse(x).replace("(a, b) = ", "a, b = ") for x in function("_folded_stats").body[1:]]  # 3.10: (a, b)
    assert body == ["if os.path.exists(outcomes) or os.path.exists(stats):\n    return False",
                    "a, b = (_resolved(outcomes), _resolved(stats))",
                    "return _same_file(a.parent, b.parent) and _caseless(a.name) == _caseless(b.name)"]


def test_calibrate_reads_the_stats_file_when_os_path_exists_finds_it():
    calibrate = function("_cmd_calibrate")
    loads = [ast.unparse(n) for n in ast.walk(calibrate) if isinstance(n, ast.Assign)
             and ast.unparse(n.targets[0]) == "existing"]
    assert loads == ["existing = Stats.load(stats_path) if os.path.exists(stats_path) else Stats()"]
    called = [n.func.id for n in ast.walk(calibrate) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)]
    assert called.count("_folded_stats") == 1 and "_folded_outputs" not in called and "_folded_name" not in called


def test_the_gzip_check_reads_any_oserror_as_no_gzip_file():
    [guard] = [n for n in function("_gzip_compressed").body if isinstance(n, ast.Try)]
    assert ast.unparse(guard.body[0]) == "if not path.is_file():\n    return False"
    [handler] = guard.handlers
    assert ast.unparse(handler.type) == "OSError" and [ast.unparse(x) for x in handler.body] == ["return False"]


def test_the_file_checks_ask_os_path_predicates():
    refusal = ast.unparse(function("_append_refusal"))
    for call in ("os.path.exists(parent)", "os.path.isdir(parent)", "os.path.isdir(target)", "os.path.exists(target)"):
        assert refusal.count(call) == 1, call
    for fn in ("_append_refusal", "_cut_last_line", "_append_outcomes", "_folded_stats", "_cmd_calibrate"):
        names = [n.func.attr for n in ast.walk(function(fn)) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Attribute) and n.func.attr in ("exists", "is_dir", "is_file")
                 and not ast.unparse(n.func).startswith("os.path.")]
        assert names == [], (fn, names)
    assert ast.unparse(function("_cut_last_line").body[1]) == "if not os.path.exists(path):\n    return None"
    assert "trim is None and os.path.exists(path) and path.stat().st_size" in ast.unparse(function("_append_outcomes"))


# --- the spec --------------------------------------------------------------------------------------------------------

ITEMS = [
    "  - v1.1061 a name too long (row SAME3, review iter-1029 must-fix 1; 10 v1.995, v1.997 and v1.1055): to v1.1060 v1.995's `_folded_name(FILE, stats)` let out the `OSError` that Python 3.10 to 3.13's `Path.exists` raises for a path it cannot ask, other than a missing one, among them ENAMETOOLONG for a name too long, which 3.14's `Path.exists` reads as missing, and v1.968's gzip check, v1.996's appendable check and v1.1017's cut-line check asked `Path.is_file`, `Path.is_dir` and `Path.exists` of FILE, which raise there too. So at 2352e440, with FILE or the stats file a 300-character name in a folder the user may write, 3.10.20 and 3.13.0 exited 2 with the system's line, `error: [Errno N] File name too long: 'FILE'` (or `'STATS'`), N the system's ENAMETOOLONG, before the checks after v1.995's, while 3.14.4 made them first: a results file merged already got v1.990's line, one holding a run line with `--workflows` v1.723's, and one whose row holds no `item` the line of `item_outcomes`, each with a FILE name too long, and the last two with a stats file name too long beside a missing FILE; a good results file got the system's line naming that file, and one `load_records` refuses its line, on all three; no file was created or changed in any run. And v1.997 unchanged's stats file under a folder the user may not search, beside a FILE in a missing folder, got the stats file's line on 3.10 to 3.13 and the FILE's on 3.14. With both names too long (review iter-1036 must-fix 1), 3.10.20 and 3.13.0 gave FILE's system line, while 3.14.4 refused two that are one caseless name, `a` and `A` 300 times say, with v1.995's line, `error: --outcomes FILE names the results or the stats file`, and two distinct names with the line of `item_outcomes` when the row holds no `item`; a results file `load_records` refuses got its line on all three.",
    "  - v1.1061 check: `_cmd_calibrate` asks v1.995's comparison of FILE and the stats file by the new `_folded_stats`, `_folded_name` as 3.14 runs it, on every Python from 3.10: neither exists by `os.path.exists`, which reads every `OSError` as missing, as 3.14's `Path.exists` does, and their resolved folders are one by `_same_file` and their resolved names one by `_caseless`. v1.968's gzip check reads any `OSError` of `Path.is_file` as no gzip file, as it read `PermissionError` from v1.997; v1.996's appendable check, v1.1017's cut-line check and the append (v1.1016) ask `os.path.exists` and `os.path.isdir`, which read every `OSError` as false; and the stats file is read when `os.path.exists` finds it, where `Path.exists` was asked. So on every version CI runs, a FILE or a stats file whose name is too long goes on to the checks after v1.995's, as on 3.14.4 at v1.1060, each refused with its own line where it holds; two such names that are one caseless name are refused with v1.995's line, as there; and a run that passes every check exits 2 with the system's line naming the first such file it opens: FILE at the append's open, before the stats file is saved, else the stats file at its save, after FILE was appended to and cut back (v1.1015); no file created or changed on any version. A stats file under a folder the user may not search goes so too: beside a FILE one of the FILE checks refuses, one in a missing folder say, every version gives the FILE's line, and otherwise the stats file's at its save, `error: [Errno 13] Permission denied: 'STATS'`.",
    "  - v1.1061 unchanged: every run whose FILE and stats file `Path.exists` can ask, on every version, and every run on 3.14, so every README transcript and evidence file; every message, the system's line naming a file the run cannot open included; v1.602's comparison refuses every pair it refused, a name too long naming no file that exists for `_same_file`; `_folded_name` and `_folded_outputs` keep their code, and `pairs` (v1.1055) its calls; `model_routing.__all__`.",
    "  - v1.1061 code and tests: `_cmd_calibrate` (model_routing/cli.py) calls the new `_folded_stats(outcomes_path, stats_path)` in v1.602's comparison where it called `_folded_name`, and reads the stats file when `os.path.exists(stats_path)`, where it asked `stats_path.exists()`; `_gzip_compressed` catches `OSError` where it caught `PermissionError`; `_append_refusal` asks `os.path.exists` and `os.path.isdir` of its two folders and of FILE resolved; `_cut_last_line` and `_append_outcomes` ask `os.path.exists(path)`; `_folded_name`'s docstring names the new function. A first code that asked `_folded_name` through `_folded_outputs` and read the stats file by `Path.exists` left two names too long split (review iter-1036 must-fix 1): with a good results file 3.10 to 3.13 gave the stats file's system line, where 3.14 gave v1.995's line for one caseless name and FILE's for two names. Tests (tests/test_calibrate_long_name_v1_1061.py): FILE and then the stats file a name too long, with a good results file, one merged already, one holding a run line, one whose row holds no `item` and one `load_records` refuses, FILE missing and existing, and both a name too long, one caseless name and two names, each with a good results file, one whose row holds no `item` and one `load_records` refuses; one line per case on every version, nothing on stdout and no file created or changed; the stats file under a folder the user may not search beside a FILE in a missing folder, a missing FILE and an existing one; the calls and `_folded_stats` by their syntax tree; and this bullet, the restated sentences, the CHANGELOG and Status lines.",
]
LIMITS_ADD = " From v1.1061 a FILE or a stats file whose name is too long, which 3.10 to 3.13's `Path.exists` cannot ask, gets one line and one order of checks on every Python version CI runs, by v1.1061 below (restated at v1.1061, row SAME3)."
UNCH997_ADD = " From v1.1061 v1.995's check reads that stats file's `PermissionError` as no match on 3.10 to 3.13 too, so on every version it is first asked after the FILE checks, and beside a FILE one of them refuses every version gives the FILE's line, by v1.1061 below (restated at v1.1061, row SAME3)."
MARK = '(restated at v1.1061, row SAME3)'
CLAUSE = "v1.1061, spec, code and tests: `calibrate --outcomes FILE` with FILE or the stats file a name too long, or the stats file under a folder the user may not search, gives one line and one order of checks on every Python version, where 3.10 to 3.13 gave the system's line before checks 3.14 makes first (row SAME3)"
LINE = "- v1.1061 (2026-12-20): spec, code and tests (10, row SAME3). `calibrate --outcomes FILE` with FILE or the stats file a name too long, or the stats file under a folder the user may not search, goes on to the checks after v1.995's on every Python version, as on 3.14, where 3.10 to 3.13 gave the system's line first, and two such names that are one caseless name get v1.995's line. Every other message and output is v1.1060's, a run that passes every check still exiting 2 with the system's line, nothing created or changed."


def calibrate_bullet():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("- `calibrate --results PATH --stats PATH`: ")]
    stop = [i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - ")][0]
    return lines, at, stop


def test_the_calibrate_bullet_ends_with_v1_1061():
    lines, at, stop = calibrate_bullet()
    assert lines[stop - len(ITEMS):stop] == ITEMS
    assert lines[stop - len(ITEMS) - 1].startswith("  - v1.1031 code and tests: ")
    assert lines[stop].startswith("- v1.603 `promote --task T ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000 and "``" not in x


@pytest.mark.parametrize("lead, add", [("  - v1.995 limits: ", LIMITS_ADD), ("  - v1.997 unchanged: ", UNCH997_ADD)],
                         ids=["v1.995-limits", "v1.997-unchanged"])
def test_the_restated_sentences_end_their_items_once(lead, add):
    lines, at, stop = calibrate_bullet()
    [line] = [x for x in lines[at:stop] if x.startswith(lead)]
    assert line.endswith(add) and DESIGN.read_text(encoding="utf-8").count(add) == 1
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 2


def test_the_changelog_holds_v1_1061_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1061_and_the_status_line_leads_with_it until v1.1062 (row NUM1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1061_and_its_clause_comes_second_in_the_status_line until v1.1065 (row SAME4),
    # whose clause made v1.1061's the line's last, and
    # test_the_changelog_holds_v1_1061_and_its_clause_ends_the_status_line until v1.1066 (row SAME4a),
    # whose clause pushed v1.1061's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-140] == LINE
    assert changelog[-141].startswith("- v1.1060 (2026-12-20): ")
    assert changelog[-139].startswith("- v1.1062 (2026-12-20): ")  # from v1.1062 (row NUM1)
    assert sum(x.startswith("- v1.1061 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1061, " not in status and "(row SAME3)" not in status  # from v1.1066 (row SAME4a)
    assert "; v1.1060, " not in status and "(row JSON5)" not in status  # from v1.1065 (row SAME4)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1056, " not in status and "(row JSON3)" not in status
    assert "; v1.1057, " not in status and "(row CI43)" not in status  # from v1.1062 (row NUM1)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
