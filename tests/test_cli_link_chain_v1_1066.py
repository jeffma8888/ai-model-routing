"""DESIGN 10 v1.1066 (row SAME4a, review iter-1041 should-fix 1): a chain of symbolic links with no loop, too deep
for 3.10 to 3.12's `os.path.realpath`, named as a file of `pairs`, `consensus-labels` or `calibrate`, gets the
system's one `error:` line, exit 2, on every Python version CI runs.

v1.1065's `_resolved` is `Path(os.path.realpath(path))`, and on 3.10 to 3.12 `os.path.realpath` calls itself once
more for each link it meets in a link's target, so `c1199`, the end of a chain `c1` to `c1199` each a link to the
one before, raises `RecursionError`, which `main` does not catch, where 3.13 and 3.14 follow the chain in a loop.
From v1.1066 `_resolved` reads that error as the path made absolute, `Path(os.path.abspath(path))`, so the open
after the checks meets the system's ELOOP, as on 3.13 and 3.14. Committed ahead of the code (v1.1066 red commit).
"""

import ast
import errno
import json
import os
import sys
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
LINKS = 1199
RECURSES = sys.version_info < (3, 13)   # 3.10 to 3.12's os.path.realpath calls itself once per nested link


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    """The demo's files, the inputs every case reads, and a grades file `consensus-labels` reads whole."""
    folder = tmp_path_factory.mktemp("demo")
    run_demo(folder)
    rows = [{"task": "t", "item": f"i{i}", "judge": j, "rerun": r, "grade": True}
            for i in range(4) for j in (A, B) for r in range(2)]
    (folder / "grades.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
    return folder


def chain(tmp_path, demo, links=LINKS):
    """``c0`` a copy of the demo's calls log and ``c1`` to ``c<links>`` each a link to the one before, in
    ``tmp_path / "chain"``; and an output folder. Returns the chain's folder and the output folder."""
    folder = tmp_path / "chain"
    folder.mkdir()
    (folder / "c0").write_bytes((demo / "calls.jsonl").read_bytes())
    for i in range(1, links + 1):
        os.symlink(f"c{i - 1}", folder / f"c{i}")
    (tmp_path / "run").mkdir()
    return folder, tmp_path / "run"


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


def case(name, demo, end, out):
    """The argv of case ``name``, ``end`` the chain's last link named in it."""
    calls, outcomes, grades = str(demo / "calls.jsonl"), str(demo / "outcomes.jsonl"), str(demo / "grades.jsonl")
    table = {
        "pairs-log": ["pairs", "--log", str(end), "--out", str(out / "o.jsonl")],
        "pairs-audits": ["pairs", "--log", calls, "--audits", str(end), "--out", str(out / "o.jsonl")],
        "pairs-results": ["pairs", "--log", calls, "--results", str(end), "--out", str(out / "o.jsonl")],
        "pairs-out": ["pairs", "--log", calls, "--out", str(end)],
        "consensus-labels-grades": ["consensus-labels", "--grades", str(end), *JUDGES, "--out", str(out / "o.jsonl")],
        "consensus-labels-out": ["consensus-labels", "--grades", grades, *JUDGES, "--out", str(end)],
        "consensus-labels-registry": ["consensus-labels", "--grades", grades, *JUDGES, "--out", str(out / "o.jsonl"),
                                      "--generator", "vendor-c/gen", "--registry", str(end)],
        "calibrate-outcomes": ["calibrate", "--results", outcomes, "--stats", str(out / "s.json"), "--outcomes",
                               str(end)],
        "calibrate-stats": ["calibrate", "--results", outcomes, "--stats", str(end), "--outcomes",
                            str(out / "oc.jsonl")],
    }
    return table[name]


NAMES = ["pairs-log", "pairs-audits", "pairs-results", "pairs-out", "consensus-labels-grades", "consensus-labels-out",
         "consensus-labels-registry", "calibrate-outcomes", "calibrate-stats"]


# --- the facts --------------------------------------------------------------------------------------------------

def test_os_path_realpath_recurses_on_3_10_to_3_12_and_follows_the_chain_on_3_13_and_3_14(tmp_path, demo):
    folder, out = chain(tmp_path, demo)
    if RECURSES:
        with pytest.raises(RecursionError):
            os.path.realpath(folder / f"c{LINKS}")
    else:
        assert os.path.realpath(folder / f"c{LINKS}") == os.path.realpath(folder / "c0")
    assert os.path.realpath(folder / "c30") == os.path.realpath(folder / "c0")   # a short chain, on every version


# --- a deep chain: the system's one line on every version ------------------------------------------------------

@pytest.mark.parametrize("name", NAMES)
def test_a_deep_chain_of_links_gets_the_systems_one_line_on_every_version(tmp_path, demo, name):
    folder, out = chain(tmp_path, demo)
    end = folder / f"c{LINKS}"
    before, inputs = state(tmp_path), state(demo)
    code, stdout, err = run(case(name, demo, end, out))
    assert (code, stdout, err) == (2, "", eloop(end))
    assert state(tmp_path) == before and state(demo) == inputs


def test_an_out_that_is_the_log_through_a_deep_chain_gets_one_line_naming_it(tmp_path, demo):
    folder, out = chain(tmp_path, demo)
    end = folder / f"c{LINKS}"
    before, inputs = state(tmp_path), state(demo)
    code, stdout, err = run(["pairs", "--log", str(folder / "c20"), "--out", str(end)])
    assert (code, stdout) == (2, "")
    if RECURSES:   # the two names compare as two files; the whole write meets the system's ELOOP
        assert err == eloop(end)
    else:
        assert err == f"error: --out {end} names the log or the audits file\n"
    assert state(tmp_path) == before and state(demo) == inputs


# --- _resolved -------------------------------------------------------------------------------------------------

def test_resolved_is_the_path_made_absolute_where_realpath_recurses_and_realpath_elsewhere(tmp_path, demo,
                                                                                          monkeypatch):
    folder, out = chain(tmp_path, demo)
    monkeypatch.chdir(tmp_path)
    for end in (folder / f"c{LINKS}", Path(f"chain/c{LINKS}"), f"chain/c{LINKS}"):
        got = cli._resolved(end)
        assert isinstance(got, Path) and got.is_absolute()
        if RECURSES:
            assert got == Path(os.path.abspath(end)), end
        else:
            assert got == Path(os.path.realpath(end)) == Path(os.path.realpath(folder / "c0")), end
    for short in (folder / "c30", Path("chain/c30"), "chain/c30"):
        assert cli._resolved(short) == Path(os.path.realpath(short)) == Path(short).resolve(), short


def test_resolved_reads_a_recursion_error_alone_as_the_path_made_absolute():
    [fn] = [f for f in ast.walk(ast.parse(CLI.read_text(encoding="utf-8"))) if isinstance(f, ast.FunctionDef)
            and f.name == "_resolved"]
    assert ast.unparse(fn.body[-1]) == ("try:\n    return Path(os.path.realpath(path))\nexcept RecursionError:\n"
                                        "    return Path(os.path.abspath(path))")


# --- the spec --------------------------------------------------------------------------------------------------------

ITEMS = [
    "- v1.1066 a chain of symbolic links too deep for 3.10 to 3.12's `os.path.realpath` (row SAME4a, review iter-1041 should-fix 1; 10 v1.1065): v1.1065's `_resolved` is `Path(os.path.realpath(path))`, and on Python 3.10 to 3.12 `os.path.realpath` calls itself once more for each link it meets in a link's target, so a chain of links with no loop on it, `c0` a file and `c1` to `c1199` each a link to the one before, raises `RecursionError`, a `RuntimeError` that no `except OSError` catches, where 3.13 and 3.14 follow the chain in a loop and return `c0`. So at 1652f0a2 `c1199` given as `pairs --log`, `--audits`, `--results` or `--out`, `consensus-labels --grades` or `--out`, or `calibrate --outcomes`, with every other file good for its flag but one (the `consensus-labels --out` run was given the calls log as its grades file), ended on 3.10.20, 3.11.15 and 3.12.7 in that traceback, exit 1; given as `pairs --log`, `--audits`, `--results` or `--out`, `consensus-labels --grades` or `calibrate --outcomes`, 3.13.0 and 3.14.4 exited 2 with the line v1.1065 gives for a loop, `error: [Errno N] Too many levels of symbolic links: 'PATH'`, since the system follows only a bounded number of links when it opens a path, and `pairs --log c20 --out c1199` got `error: --out PATH names the log or the audits file` there, the two names being one file once followed. `consensus-labels --out` is not in that list because the probe gave it the calls log as its grades file, which 3.13 and 3.14 refused for its first row, `error: a grade row needs a non-empty string 'item': ...`, before they came to the open of `--out`; given a good grades file it gets the system's line on every version, as the tests below show (from v1.1068, row SAME4c, review iter-1042 nit 3). `calibrate --results`, `calibrate --stats` alone and `report --log` given `c1199` gave the system's line on all five, their readers asking the system and v1.1000's `_link_end` following at most 40 links. No run wrote anything on stdout or created or changed a file.",
    "  - v1.1066 check: `_resolved` reads a `RecursionError` of `os.path.realpath` as the path made absolute with no link on it followed, `Path(os.path.abspath(path))`. Called from a normal stack, a path that raises it holds links nested about a thousand deep, past any system's bound on the links one open follows, so the open after the checks meets the system's `OSError` (ELOOP), and 3.10 to 3.12 give each run above the line 3.13 and 3.14 give, exit 2, nothing on stdout and no file created or changed, the checks and reads before that open made in the same order. From v1.1068 (row SAME4c, review iter-1042 nit 1): `RecursionError` counts the caller's frames too, so called from a stack already near the interpreter's limit, `_resolved` can raise it for a short chain the system opens and give that path made absolute, unresolved; each comparison of resolved paths that refuses an `--out` or `--outcomes` naming an input stands beside `_same_file` (v1.994, and v1.998 for `pairs` and `consensus-labels`), which asks the system by device and inode, so for two files that exist it is the backstop that still finds them one file, while the checks that compare a name not yet written, the lock file's and the folded-case ones (v1.995, v1.1055), have no such backstop. On 3.10.20, 3.11.15 and 3.12.7, with 979 frames on the stack, `_resolved` of a 20-link chain came back unresolved where `_same_file` of it and a 30-link chain to the same file was true, and review iter-1042's `pairs --log c20 --out c30` on 3.10.20, called from 930 to 978 extra frames, gave the names line each time, exit 2, the log unchanged. `pairs --log c20 --out c1199` gets one line naming that `--out` too, but the system's, from the whole write, where 3.13 and 3.14 refuse the run first as naming the log: on 3.10 to 3.12 the two names compare as two files, and since no write can go through the chain no input is overwritten. From v1.1068 (row SAME4c, review iter-1042 nit 4): `pairs` given any `--out` that is an input once followed through such a chain gets, for the same reason, the same answer, one line naming that `--out`, the system's on 3.10 to 3.12 and the names line on 3.13 and 3.14, unless that `--out` made absolute, each `..` dropped with the name before it, is already the input's resolved path. So `--out D/d1199/../c0` beside `--log D/x/c0`, `d1` a link to `x/y` and `d2` to `d1199` each a link to the one before, gets the system's line on 3.10 to 3.12 and the names line on 3.13 and 3.14, and `--out D/e1199/../calls.jsonl` beside `--log D/calls.jsonl`, `e1` to `e1199` ending at a folder `e0` in `D`, the names line on every version, unless a folder on the path before the chain is itself a link (a system's temporary folder can be one), where 3.10 to 3.12 give the system's line there too. 3.13 and 3.14 never raise it, so every run there is v1.1065's.",
    "  - v1.1066 why not an iterative walk: a walk of the path's parts in a loop, as 3.13's `os.path.realpath` is, would give `c0` on 3.10 to 3.12 too, and so the names line for that last run, but it is a second resolver beside the system's, kept for paths no open can follow, that would have to give 3.13's answer for loops, dangling links and `..` on every version; reading the `RecursionError` keeps `os.path.realpath`'s answer for every other path, so every run v1.1065 covers is unchanged. Raising ELOOP from `_resolved` instead would give its line before the checks and reads 3.13 and 3.14 make first, a missing first log's say.",
    "  - v1.1066 code and tests: `_resolved` (model_routing/cli.py) returns `Path(os.path.realpath(path))`, or `Path(os.path.abspath(path))` when that raises `RecursionError`, and v1.1065's check sentence now says the paths it covers; every other run, message and output, so every README transcript and evidence file, and `model_routing.__all__` are v1.1065's. Tests (tests/test_cli_link_chain_v1_1066.py): `os.path.realpath` of `c1199` raises `RecursionError` on 3.10 to 3.12 and is `c0` on 3.13 and 3.14; `c1199` as `pairs --log`, `--audits`, `--results` or `--out`, `consensus-labels --grades`, `--out` or `--registry` (with `--generator`), or `calibrate --outcomes`, or `--stats` beside `--outcomes`, each one `error:` line naming the path as given, exit 2, nothing on stdout and the folders as they were, on every version; `pairs --log c20 --out c1199` one line naming `c1199`, the system's on 3.10 to 3.12 and the names line on 3.13 and 3.14; `_resolved` of `c1199` and of a 30-link chain; `_resolved`'s body by its syntax tree; and this bullet, v1.1065's check sentence, the CHANGELOG and Status lines. From v1.1068 (row SAME4c, review iter-1042 nits 1, 3 and 4) the lead sentence says why `consensus-labels --out` is not among 3.13's and 3.14's lines, this check item has the stack clause and the `--out` shapes, and `_resolved`'s docstring the stack clause, no function, message or output changing; tests/test_cli_link_chain_docs_v1_1068.py pins `pairs` with `--out D/d1199/../c0` beside `--log D/x/c0`, the system's line on 3.10 to 3.12 and the names line on 3.13 and 3.14, and with `--out D/e1199/../calls.jsonl` beside `--log D/calls.jsonl`, the names line on every version, each exit 2, nothing on stdout and the folder as it was; `_resolved` of a 20-link chain with the recursion limit 15 frames above the caller's, the path made absolute on 3.10 to 3.12 and the chain's file on 3.13 and 3.14, and `_same_file` of it and a 30-link chain to that file true on every version; the docstring's clause, these clauses, and the CHANGELOG and Status lines. From v1.1069 (row SAME4d, review iter-1044 nits 1 and 2) the lead sentence names the `consensus-labels --out` run's grades file as the one file of the probe that was not good, and this check item gives the `pairs --log c20 --out c1199` example and the rule for any `--out` that is an input once followed through such a chain in two sentences, their facts unchanged; tests/test_cli_link_chain_words_v1_1069.py pins both sentences and the CHANGELOG and Status lines. From v1.1070 (row SAME4e, review iter-1045 nits 1 to 3) the lead sentence says every other file of the probe was good for its flag but one, the `consensus-labels --out` run given the calls log as its grades file, in parentheses before the verb, where v1.1069 called that file not good, and this check item's rule sentence ends its `From v1.1068 (...)` tag with a colon, as its stack sentence does, and says it holds for the same reason; tests/test_cli_link_chain_words_v1_1070.py pins both sentences and the CHANGELOG and Status lines.",
]
CLAUSE = "v1.1066, spec, code and tests: a chain of symbolic links too deep for 3.10 to 3.12's `os.path.realpath`, named as a file of `pairs`, `consensus-labels` or `calibrate`, gets the system's one `error:` line, exit 2, as on 3.13 and 3.14, where 3.10 to 3.12 ended in a `RecursionError` traceback, exit 1 (row SAME4a)"
LINE = "- v1.1066 (2026-12-20): spec, code and tests (10, row SAME4a). A chain of symbolic links with no loop, too deep for 3.10 to 3.12's `os.path.realpath`, which raised `RecursionError`, named as a file of `pairs`, `consensus-labels` or `calibrate`, gets one line, `error: [Errno N] Too many levels of symbolic links: 'PATH'`, exit 2, with no file written on every Python version, as on 3.13 and 3.14, where 3.10 to 3.12 ended in a traceback, exit 1. Every other run and output is v1.1065's."
CHECK = "which is what 3.13's and 3.14's `Path.resolve()` is, on every Python version CI runs, for every path but a chain of links too deep for 3.10 to 3.12's `os.path.realpath` (v1.1066, row SAME4a). So 3.10 to 3.12"


def test_design_10_holds_the_v1_1066_bullet_before_v1_1071s_and_v1_1065s_check_says_the_paths_it_covers():
    # named test_design_10_ends_with_the_v1_1066_bullet_and_v1_1065s_check_says_the_paths_it_covers until
    # v1.1071 (row NUM2), whose bullet follows it at section 10's end
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [nxt] = [i for i, x in enumerate(lines) if x.startswith("- v1.1071 fractional numbers (row NUM2, ")]
    assert lines[nxt - len(ITEMS):nxt] == ITEMS
    assert lines[nxt - 1 - len(ITEMS)].startswith("  - v1.1065 code and tests: ")
    assert sum(x.startswith("- v1.1066 ") for x in lines) == 1
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000 and "``" not in x
    [check] = [x for x in lines if x.startswith("  - v1.1065 check: ")]
    assert check.count(CHECK) == 1


def test_the_changelog_holds_v1_1066_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1066_and_the_status_line_leads_with_it until v1.1067 (row SAME4b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1066_and_its_clause_comes_second_in_the_status_line until v1.1070 (row SAME4e),
    # whose clause made v1.1066's the line's last, and
    # test_the_changelog_holds_v1_1066_and_its_clause_ends_the_status_line until v1.1071 (row NUM2),
    # whose clause pushed v1.1066's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-135] == LINE
    assert changelog[-136].startswith("- v1.1065 (2026-12-20): ")
    assert changelog[-134].startswith("- v1.1067 (2026-12-20): ")  # from v1.1067 (row SAME4b)
    assert sum(x.startswith("- v1.1066 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1066, " not in status and "(row SAME4a)" not in status  # from v1.1071 (row NUM2)
    assert "; v1.1065, " not in status and "(row SAME4)" not in status  # from v1.1070 (row SAME4e)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1061, " not in status and "(row SAME3)" not in status
    assert "; v1.1062, " not in status and "(row NUM1)" not in status  # from v1.1067 (row SAME4b)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
