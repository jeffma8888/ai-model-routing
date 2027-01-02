"""DESIGN 10 v1.1065 (row SAME4, SCOUT iter 1040 probe): a symbolic link loop named as a file of `pairs`,
`consensus-labels` or `calibrate` gets the system's one `error:` line, exit 2, on every Python version CI runs.

To v1.1064 the CLI asked `Path.resolve()` of the files a user names, and on 3.10 to 3.12 that raises
`RuntimeError: Symlink loop from 'PATH'` for a loop, which `main` does not catch, so the run ended in a traceback,
exit 1, where 3.13 and 3.14, whose `Path.resolve()` is `os.path.realpath`, gave the system's ELOOP line from the open
that follows. From v1.1065 every such call is `_resolved`, `Path(os.path.realpath(path))`, so 3.10 to 3.12 give the
line 3.13 and 3.14 give. Committed ahead of the code (v1.1065 red commit).
"""

import ast
import errno
import json
import os
from pathlib import Path

import pytest

from model_routing import cli
from model_routing.demo import run_demo
from test_cli_gzip_outcomes_v1_968 import run

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CLI = ROOT / "model_routing" / "cli.py"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
A, B = "vendor-a/judge-large", "vendor-b/judge-large"
JUDGES = ["--judges", f"{A},{B}", "--reruns", "2"]


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    """The demo's files, the inputs every case reads, and a grades file `consensus-labels` reads whole."""
    folder = tmp_path_factory.mktemp("demo")
    run_demo(folder)
    rows = [{"task": "t", "item": f"i{i}", "judge": j, "rerun": r, "grade": True}
            for i in range(4) for j in (A, B) for r in range(2)]
    (folder / "grades.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
    return folder


def loops(tmp_path):
    """A link that names itself, two links that name each other, in ``tmp_path / "loop"``; and an output folder."""
    folder = tmp_path / "loop"
    folder.mkdir()
    os.symlink(folder / "self.jsonl", folder / "self.jsonl")
    os.symlink(folder / "b.jsonl", folder / "a.jsonl")
    os.symlink(folder / "a.jsonl", folder / "b.jsonl")
    (tmp_path / "run").mkdir()
    return folder / "self.jsonl", folder / "a.jsonl", folder / "b.jsonl", tmp_path / "run"


def state(folder):
    """Every entry under ``folder`` as it is, a link by its target and a file by its bytes, links never followed."""
    seen = []
    for top, dirs, files in os.walk(folder):
        for name in sorted(dirs + files):
            path = os.path.join(top, name)
            if os.path.islink(path):
                seen.append((os.path.relpath(path, folder), "link", os.readlink(path)))
            elif os.path.isfile(path):
                seen.append((os.path.relpath(path, folder), "file", Path(path).read_bytes()))
            else:
                seen.append((os.path.relpath(path, folder), "folder", None))
    return sorted(seen)


def eloop(path):
    return f"error: [Errno {errno.ELOOP}] {os.strerror(errno.ELOOP)}: '{path}'\n"


def case(name, demo, me, ab, ba, out):
    """``(argv, the path the line names)`` of case ``name``."""
    calls, outcomes, grades = str(demo / "calls.jsonl"), str(demo / "outcomes.jsonl"), str(demo / "grades.jsonl")
    through = f"{me}/child.jsonl"
    table = {
        "pairs-log": (["pairs", "--log", str(me), "--out", str(out / "o.jsonl")], me),
        "pairs-second-log": (["pairs", "--log", calls, "--log", str(me), "--out", str(out / "o.jsonl")], me),
        "pairs-audits": (["pairs", "--log", calls, "--audits", str(me), "--out", str(out / "o.jsonl")], me),
        "pairs-results": (["pairs", "--log", calls, "--results", str(me), "--out", str(out / "o.jsonl")], me),
        "pairs-out": (["pairs", "--log", calls, "--out", str(me)], me),
        "pairs-out-two-links": (["pairs", "--log", calls, "--out", str(ab)], ab),
        "pairs-out-through": (["pairs", "--log", calls, "--out", through], through),
        "consensus-labels-grades": (["consensus-labels", "--grades", str(me), *JUDGES, "--out", str(out / "o.jsonl")], me),
        "consensus-labels-out": (["consensus-labels", "--grades", grades, *JUDGES, "--out", str(me)], me),
        "consensus-labels-registry": (["consensus-labels", "--grades", grades, *JUDGES, "--out", str(out / "o.jsonl"),
                                       "--generator", "vendor-c/gen", "--registry", str(me)], me),
        "calibrate-outcomes": (["calibrate", "--results", outcomes, "--stats", str(out / "s.json"), "--outcomes",
                                str(me)], me),
        "calibrate-outcomes-two-links": (["calibrate", "--results", outcomes, "--stats", str(out / "s.json"),
                                          "--outcomes", str(ba)], ba),
        "calibrate-stats": (["calibrate", "--results", outcomes, "--stats", str(me), "--outcomes",
                             str(out / "oc.jsonl")], me),
        "calibrate-stats-through": (["calibrate", "--results", outcomes, "--stats", f"{me}/s.json", "--outcomes",
                                     str(out / "oc.jsonl")], f"{me}/s.json"),
    }
    return table[name]


NAMES = ["pairs-log", "pairs-second-log", "pairs-audits", "pairs-results", "pairs-out", "pairs-out-two-links",
         "pairs-out-through", "consensus-labels-grades", "consensus-labels-out", "consensus-labels-registry",
         "calibrate-outcomes", "calibrate-outcomes-two-links", "calibrate-stats", "calibrate-stats-through"]


# --- a loop: the system's one line on every version ------------------------------------------------------------

@pytest.mark.parametrize("name", NAMES)
def test_a_symbolic_link_loop_gets_the_systems_one_line_on_every_version(tmp_path, demo, name):
    me, ab, ba, out = loops(tmp_path)
    argv, named = case(name, demo, me, ab, ba, out)
    before, inputs = state(tmp_path), state(demo)
    code, stdout, err = run(argv)
    assert (code, stdout, err) == (2, "", eloop(named))
    assert state(tmp_path) == before and state(demo) == inputs


def test_a_file_through_the_loop_gets_v1_996s_line(tmp_path, demo):
    me, ab, ba, out = loops(tmp_path)
    before = state(tmp_path)
    code, stdout, err = run(["calibrate", "--results", str(demo / "outcomes.jsonl"), "--stats", str(out / "s.json"),
                             "--outcomes", f"{me}/c.jsonl"])
    assert (code, stdout) == (2, "")
    assert err == f"error: --outcomes {me}/c.jsonl cannot be appended to: its folder does not exist\n"
    assert state(tmp_path) == before


def test_a_good_run_beside_the_loops_writes_as_at_v1_1064(tmp_path, demo):
    me, ab, ba, out = loops(tmp_path)
    code, stdout, err = run(["consensus-labels", "--grades", str(demo / "grades.jsonl"), *JUDGES,
                             "--out", str(out / "o.jsonl")])
    assert (code, err) == (0, "") and (out / "o.jsonl").is_file()
    code, stdout, err = run(["pairs", "--log", str(demo / "calls.jsonl"), "--out", str(out / "p.jsonl")])
    assert (code, err) == (0, "") and stdout.startswith("wrote ") and (out / "p.jsonl").is_file()


# --- _resolved ---------------------------------------------------------------------------------------------------

def test_resolved_is_os_path_realpath_and_path_resolve_where_there_is_no_loop(tmp_path, monkeypatch):
    me, ab, ba, out = loops(tmp_path)
    (tmp_path / "real.jsonl").write_text("x\n", encoding="utf-8")
    os.symlink(tmp_path / "real.jsonl", tmp_path / "link.jsonl")
    os.symlink(tmp_path / "nowhere.jsonl", tmp_path / "dangling.jsonl")
    os.symlink(me, tmp_path / "to-loop.jsonl")
    monkeypatch.chdir(tmp_path)
    looped = [me, ab, Path(f"{me}/child.jsonl"), tmp_path / "to-loop.jsonl", Path("loop/self.jsonl")]
    plain = [tmp_path / "real.jsonl", tmp_path / "link.jsonl", tmp_path / "dangling.jsonl", tmp_path / "missing.jsonl",
             tmp_path / "gone" / ".." / "real.jsonl", Path("real.jsonl"), Path("run/../link.jsonl")]
    for path in looped + plain:
        assert cli._resolved(path) == Path(os.path.realpath(path)), path
        assert isinstance(cli._resolved(path), Path) and cli._resolved(path).is_absolute()
    for path in plain:
        assert cli._resolved(path) == path.resolve(), path
    assert cli._resolved(me) == Path(os.path.realpath(tmp_path)) / "loop" / "self.jsonl"
    # v1.1067 (row SAME4b, review iter-1041 should-fix 2): each path with no loop as a str, as v1.1001's lock check
    # gives it, and as a Path, by value, text and type
    (tmp_path / "far" / "deep").mkdir(parents=True)
    os.symlink(tmp_path / "far" / "deep", tmp_path / "folder-link")
    long = "n" * 300
    texts = ["", ".", "..", f"{tmp_path}/real.jsonl/", "real.jsonl/", "folder-link/", f"{tmp_path}/folder-link/",
             "folder-link/../real.jsonl", f"{tmp_path}/folder-link/../real.jsonl", "gone/..", "gone/../real.jsonl",
             long, f"{tmp_path}/{long}"] + [str(path) for path in plain]
    for text in texts:
        for given in (text, Path(text)):
            got, want = cli._resolved(given), Path(given).resolve()
            assert (got, str(got), type(got)) == (want, str(want), type(want)), repr(given)
    real = Path(os.path.realpath(tmp_path))
    assert cli._resolved("") == cli._resolved(".") == real and cli._resolved("..") == real.parent
    assert cli._resolved("folder-link/../real.jsonl") == real / "far" / "real.jsonl"  # the link's target's parent
    assert cli._resolved("gone/../real.jsonl") == real / "real.jsonl" and cli._resolved(long) == real / long


def tree():
    return ast.parse(CLI.read_text(encoding="utf-8"))


def test_no_path_resolve_call_is_left_in_the_cli_and_these_functions_call_resolved():
    calls = [n for n in ast.walk(tree()) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and n.func.attr == "resolve"]
    assert calls == []
    callers = {f.name for f in ast.walk(tree()) if isinstance(f, ast.FunctionDef)
               and any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_resolved"
                       for n in ast.walk(f))}
    assert callers == {"_stats_lock", "_cmd_calibrate", "_append_refusal", "_folded_name", "_folded_stats",
                       "_cmd_pairs", "_write_whole", "_cmd_consensus_labels"}
    [fn] = [f for f in ast.walk(tree()) if isinstance(f, ast.FunctionDef) and f.name == "_resolved"]
    assert ast.unparse(fn.body[-1].body[0]) == "return Path(os.path.realpath(path))"  # from v1.1066 (row SAME4a), in its try


# --- the spec --------------------------------------------------------------------------------------------------------

ITEMS = [
    "- v1.1065 a symbolic link loop (row SAME4, SCOUT iter 1040 probe; 10 v1.602, v1.612, v1.615, v1.661, v1.995, v1.996, v1.998, v1.1001, v1.1055 and v1.1061): to v1.1064 the CLI asked `Path.resolve()` of the files a user names: in v1.602's, v1.612's, v1.661's, v1.998's and v1.1055's checks that an output names no input of the run, in v1.995's and v1.1061's comparison of FILE and the stats file, in v1.996's appendable check, in v1.1001's check that FILE is not the stats file's lock file, and in v1.615's whole write, to name a file it creates. On Python 3.10 to 3.12 `Path.resolve()` raises `RuntimeError: Symlink loop from 'PATH'` for a symbolic link loop, a link that names itself, links that name each other or a path through one, which no `except OSError` catches, while on 3.13 and 3.14 it is `os.path.realpath`, which returns such a path with the loop left unresolved, so the open after it raises the system's `OSError` (ELOOP). So at ab809744 a link that names itself, given as `pairs --log` (first or second), `--audits`, `--results` or `--out`, `consensus-labels --grades`, `--out` or `--registry` (with `--generator`), or `calibrate --outcomes`, or `--stats` beside `--outcomes`, with every other file good, ended on 3.10.20, 3.11.15 and 3.12.7 in that traceback, exit 1, while 3.13.0 and 3.14.4 exited 2 with one line, `error: [Errno N] Too many levels of symbolic links: 'PATH'`, N the system's ELOOP and PATH as given; so did two links that name each other as `pairs --out` and `calibrate --outcomes`, and a path through the link as `pairs --out` and `calibrate --stats`, while a FILE through the link got v1.996's `its folder does not exist` on 3.13 and 3.14. No run wrote anything on stdout or created a file. v1.1001's check caught the `RuntimeError` and so skipped its comparison on 3.10 to 3.12.",
    "  - v1.1065 check: every `Path.resolve()` call of `model_routing/cli.py` is the new `_resolved(path)`, `Path(os.path.realpath(path))`, which is what 3.13's and 3.14's `Path.resolve()` is, on every Python version CI runs, for every path but a chain of links too deep for 3.10 to 3.12's `os.path.realpath` (v1.1066, row SAME4a). So 3.10 to 3.12 give each run above the line 3.13 and 3.14 give, one `error:` line naming the path as given, exit 2, nothing on stdout and no file created or changed, and v1.1001's check makes its comparison there as on 3.13 and 3.14. `os.path.realpath` gives one answer on all five versions for each path of the iter 1041 probe: a link that names itself, links that name each other, a path through a loop, a link to a loop, a dangling link, a link to a file, a missing file and a `..` after a missing folder; and 3.10 to 3.12's `Path.resolve()` calls `os.path.realpath`, then asks `stat` of its answer only to raise the `RuntimeError` on ELOOP, so it is that answer for every path with no loop on it.",
    "  - v1.1065 why not `strict=True`: `Path.resolve(strict=True)` raises `FileNotFoundError` for a path that does not exist, the usual case of an output not yet written, a FILE `calibrate` creates or a stats file not yet saved, so each check would need its own catch, and 3.10 to 3.12 raise the `RuntimeError` for a loop there too. Catching `RuntimeError` at each call, as v1.1001's check does, would leave each check to decide what a loop means and lose its comparison, where `_resolved` gives the loop's own path, as 3.13 and 3.14 do, so the comparisons and the open after them meet it as there.",
    "  - v1.1065 unchanged: every run whose files have no symbolic link loop on their path, on every version, and every run on 3.13 and 3.14, so every README transcript and evidence file; every message; `model_routing.__all__`. v1.1001's check keeps its `except (OSError, RuntimeError, ValueError)`, which `_resolved` reaches only by `os.path.realpath`'s own errors, a `ValueError` for a NUL byte say.",
    "  - v1.1065 code and tests: `_resolved(path)` (model_routing/cli.py) returns `Path(os.path.realpath(path))`; `_stats_lock`, `_cmd_calibrate`, `_append_refusal`, `_folded_name`, `_folded_stats`, `_cmd_pairs`, `_write_whole` and `_cmd_consensus_labels` call it where they called `Path.resolve()`, so no `.resolve()` call is left in the file. Tests (tests/test_cli_symlink_loop_v1_1065.py): a link that names itself as each file above, with every other file good, two links that name each other as `pairs --out` and `calibrate --outcomes`, and a path through the link as `pairs --out` and `calibrate --stats`, each one `error:` line naming the path as given, exit 2, nothing on stdout and the folder as it was, on every version; `calibrate --outcomes` through the link with v1.996's line; `_resolved` against `os.path.realpath`, and against `Path.resolve()` for paths with no loop, and from v1.1067 (row SAME4b, review iter-1041 should-fix 2) by value, text and type with each path given as a `str`, as v1.1001's lock check gives it, and as a `Path`: `''`, `.`, `..`, a file with a trailing slash, a link to a folder followed by `/` and by `/../FILE`, which names FILE beside the link's target, a missing folder's `..` and a 300-character name; no `.resolve()` call left in the file and the functions that call `_resolved`, by its syntax tree; and this bullet, the CHANGELOG and Status lines.",
]
CLAUSE = "v1.1065, spec, code and tests: a symbolic link loop named as a file of `pairs`, `consensus-labels` or `calibrate` gets the system's one `error:` line, exit 2, on every Python version, as on 3.13 and 3.14, where 3.10 to 3.12's `Path.resolve()` let a `RuntimeError` traceback out, exit 1 (row SAME4)"
LINE = "- v1.1065 (2026-12-20): spec, code and tests (10, row SAME4). A symbolic link loop named as a file of `pairs`, `consensus-labels` or `calibrate`, a link that names itself say, gets one line, `error: [Errno N] Too many levels of symbolic links: 'PATH'`, exit 2, with no file written on every Python version, as on 3.13 and 3.14, where 3.10 to 3.12 ended in a `RuntimeError` traceback, exit 1. Every other run and output is v1.1064's."


def test_design_10_holds_the_v1_1065_bullet_before_v1_1066s():
    # named test_design_10_ends_with_the_v1_1065_bullet until v1.1066 (row SAME4a), whose items follow it
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("- v1.1065 ")]
    assert lines[at:at + len(ITEMS)] == ITEMS
    assert lines[at - 1].startswith("  - v1.1062 code and tests: ")
    assert lines[at + len(ITEMS)].startswith("- v1.1066 ")  # from v1.1066 (row SAME4a)
    assert sum(x.startswith("- v1.1065 ") for x in lines) == 1
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_changelog_holds_v1_1065_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1065_and_the_status_line_leads_with_it until v1.1066 (row SAME4a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1065_and_its_clause_comes_second_in_the_status_line until v1.1069 (row SAME4d),
    # whose clause made v1.1065's the line's last, and
    # test_the_changelog_holds_v1_1065_and_its_clause_ends_the_status_line until v1.1070 (row SAME4e),
    # whose clause pushed v1.1065's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-136] == LINE
    assert changelog[-137].startswith("- v1.1064 (2026-12-20): ")
    assert changelog[-135].startswith("- v1.1066 (2026-12-20): ")  # from v1.1066 (row SAME4a)
    assert sum(x.startswith("- v1.1065 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1065, " not in status and "(row SAME4)" not in status  # from v1.1070 (row SAME4e)
    assert "; v1.1064, " not in status and "(row NUM1b)" not in status  # from v1.1069 (row SAME4d)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1060, " not in status and "(row JSON5)" not in status
    assert "; v1.1061, " not in status and "(row SAME3)" not in status  # from v1.1066 (row SAME4a)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
