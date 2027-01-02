"""DESIGN 10 v1.1005 (row DOC112, review iter-956 should-fix 2): v1.1003's removal item and the comment on the
second `_drop_lock` call of `_calibrate_locked` say when SIGTERM is ignored there.

To v1.1004 both said SIGTERM is ignored at the second call, which holds only after a stop that cut the `finally`
short, in or after its `_drop_lock`; after a held stop or a stop in the body the `finally` runs whole and sets
`signal.SIG_DFL` back first, so a SIGTERM while the second call runs ends the process by its default action, with
the lock file already removed. The child-process tests show both cases and pass at v1.1004 too, since no code
changes; the spec, comment, CHANGELOG and Status tests fail there.
"""

import ast
import contextlib
import io
import inspect
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.stats import Stats

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
POSIX = pytest.mark.skipif(os.name != "posix", reason="POSIX signals")


def results(path, model):
    """40 rows of task ``t`` for ``model``, 36 correct, as v1.1003's tests write them."""
    path.write_text("".join(json.dumps({"task": "t", "model": model, "item": f"i{n}", "correct": n % 10 != 3}) + "\n"
                            for n in range(40)), encoding="utf-8")
    return path


SECOND = """
import os, signal, sys
import model_routing.cli as cli
where = sys.argv.pop(1)
real_drop, real_lock, real_body = cli._drop_lock, cli._stats_lock, cli._cmd_calibrate
calls = []
def handler():
    now = signal.getsignal(signal.SIGTERM)
    if now is signal.SIG_IGN:
        return b"ignored"
    if now is signal.SIG_DFL:
        return b"default"
    return b"on_sigterm" if now is cli._on_sigterm else b"other"
def dropping(*args):
    calls.append(1)
    os.write(2, b"drop %d %s\\n" % (len(calls), handler()))
    if len(calls) == 1 and where == "in the first removal":
        signal.raise_signal(signal.SIGTERM)   # _on_sigterm sets SIG_IGN and raises _Stopped here
    if len(calls) == 2:
        signal.raise_signal(signal.SIGTERM)   # a second SIGTERM as the second removal starts
        os.write(2, b"after %d\\n" % len(calls))
    return real_drop(*args)
def handed(*args):
    got = real_lock(*args)
    if where == "held":
        signal.raise_signal(signal.SIGTERM)   # inside _TermHeld: held until the lock is stored
    return got
def body(args):
    code = real_body(args)
    if where == "in the body":
        signal.raise_signal(signal.SIGTERM)   # the body has saved the stats file
    return code
cli._drop_lock, cli._stats_lock, cli._cmd_calibrate = dropping, handed, body
sys.exit(cli.main(sys.argv[1:]))
"""


@POSIX
@pytest.mark.parametrize("where, err, ran", [
    ("in the body", b"drop 1 ignored\ndrop 2 default\n", True),
    ("held", b"drop 1 ignored\ndrop 2 default\n", False),
    ("in the first removal", b"drop 1 on_sigterm\ndrop 2 ignored\nafter 2\n", True),
], ids=["in the body", "held", "in the first removal"])
def test_sigterm_is_ignored_at_the_second_removal_only_after_a_stop_in_the_first(tmp_path, where, err, ran):
    stats, lock = tmp_path / "stats.json", tmp_path / "stats.json.lock"
    out, err_ = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err_):
        code = cli.main(["calibrate", "--results", str(results(tmp_path / "b.jsonl", "vendor/beta")), "--stats",
                         str(stats)])
    assert (code, err_.getvalue()) == (0, "")
    saved = stats.read_bytes()
    got = subprocess.run([sys.executable, "-c", SECOND, where, "calibrate", "--results",
                          str(results(tmp_path / "a.jsonl", "vendor/alpha")), "--stats", str(stats)],
                         cwd=str(ROOT), capture_output=True, timeout=60)
    # after a stop in the body or a held one the default action is back at the second removal, so the second
    # SIGTERM ends the process there; after a stop in the first removal it is ignored and that removal runs on
    assert (got.returncode, got.stderr) == (-signal.SIGTERM, err)
    assert not lock.exists()   # removed by the first call, or by the second after a stop in the first
    assert sorted(os.listdir(tmp_path)) == ["a.jsonl", "b.jsonl", "stats.json"]
    merged = Stats.load(stats)
    assert merged.get("t", "vendor/beta") == (36, 40)
    if ran:
        assert merged.get("t", "vendor/alpha") == (36, 40) and len(merged.results_sha256()) == 2
    else:
        assert stats.read_bytes() == saved   # a held stop ends the run before the body


def test_the_comment_on_the_second_removal_says_when_sigterm_is_ignored():
    source = inspect.getsource(cli._calibrate_locked)
    assert "ignored by now" not in source
    words = ("    except _Stopped:\n"
             "        # SIGTERM is ignored here only when the stop cut the finally short, in or after its _drop_lock, so this\n"
             "        # removal runs to its end; after a held stop or a stop in the body the finally has removed the lock and set\n"
             "        # SIG_DFL back, so a SIGTERM now ends the process by its default action (DESIGN 10 v1.1005, row DOC112)\n"
             "        if lock is not None:\n"
             "            _drop_lock(*lock)\n")
    assert source.count(words) == 1
    tree = ast.parse(inspect.getsource(cli))
    [func] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_calibrate_locked"]
    [handler] = func.body[-1].handlers
    assert ast.unparse(handler.body[0]) == "if lock is not None:\n    _drop_lock(*lock)"   # no code changes


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

OLD_SENTENCE = "The second call is safe: `_on_sigterm` has set `signal.SIG_IGN` before any `_Stopped`, so no second one comes, and `_drop_lock` removes only the file the run made, by v1.1001's rule, so a LOCK the first call removed, or one a later run made again between the two, is left as it is."
NEW_SENTENCE = "The second call is safe: after a stop that cut the `finally` short, in or after its `_drop_lock` and before it set `signal.SIG_DFL` back, SIGTERM is still ignored, since `_on_sigterm` set `signal.SIG_IGN` before it raised `_Stopped`, so no second one comes and that call runs to its end; after a held stop or a stop in the body the `finally` has run whole, removing LOCK and setting `signal.SIG_DFL` back, so a SIGTERM while the second call runs ends the process by its default action, the end the run was to reach, with LOCK already removed (v1.1005). Either way `_drop_lock` removes only the file the run made, by v1.1001's rule, so a LOCK the first call removed, or one a later run made again between the two, is left as it is."
FIRST = '  - v1.1003 removal: the run removes LOCK in the `finally` of the `try` that holds `_stats_lock` and the body, before it sets `signal.SIG_DFL` back, and its `except _Stopped` calls `_drop_lock` again, when `lock` is not None, before it ends the process, so a SIGTERM after the body has ended, before or while the first `_drop_lock` runs, ends the run by SIGTERM with LOCK removed, the stats file as the body saved it.'   # v1.1003 removal's first sentence, as at v1.1004
ITEMS = [
    "  - v1.1005 removal words (row DOC112, review iter-956 should-fix 2; 10 v1.1003): to v1.1004 v1.1003's removal item said the second `_drop_lock` call was safe as `_on_sigterm` has set `signal.SIG_IGN` before any `_Stopped`, and the comment on that call in `_calibrate_locked` said `SIGTERM is ignored by now, so this removal runs to its end`. Both hold only after a stop that cut the `finally` short, in or after its `_drop_lock` and before it set `signal.SIG_DFL` back, when the `except _Stopped` is entered with SIGTERM ignored. After a held stop (`_TermHeld`) or a stop in the body the `finally` runs whole: its `_drop_lock` removes LOCK with SIGTERM ignored, and it then sets `signal.SIG_DFL` back, so the second call runs under the default action, and a SIGTERM while it runs ends the process at once, with no Python code run after it, LOCK already removed by the first call and the process ended by SIGTERM, as the run was to end.",
    "  - v1.1005 restated in place: v1.1003 removal's second sentence, now giving both cases, and the comment on the second call, now saying when SIGTERM is ignored there and that after a held stop or a stop in the body the default action is back.",
    "  - v1.1005 unchanged: every function, check, message, exit code and output, so `_calibrate_locked`'s body as `ast.unparse` gives it with its comments dropped (tests/test_calibrate_lock_v1_1001.py), every README transcript and evidence file; v1.1003's other items and every other v1.1004 item; `model_routing.__all__`.",
    "  - v1.1005 tests (tests/test_calibrate_removal_words_v1_1005.py): `calibrate` runs in a child process whose `_drop_lock` wrapper writes SIGTERM's handler on stderr as each call starts and raises SIGTERM as the second call starts, stopped in the body, by a SIGTERM held just after `_stats_lock` returns, and as the first removal starts: the first two ending by SIGTERM at that raise, with `drop 1 ignored` and `drop 2 default` on stderr and nothing after them, and no LOCK; the third ending by SIGTERM with `drop 1 on_sigterm`, `drop 2 ignored` and `after 2`, the second SIGTERM ignored and that call run to its end, and no LOCK; the stats file holding the body's trials when the body ran and as it was when it did not; the comment's words in `_calibrate_locked`'s source and the v1.1004 words gone; the restated item, its first sentence v1.1004's and its line with the v1.1004 words put back v1.1004's line, compared as text, since a file that runs a child process may call no hash function (4.3 v1.715, tests/test_moved_z_gate.py); and the spec, CHANGELOG and Status lines. tests/test_calibrate_handoff_v1_1003.py reads the restated item, and tests/test_stats_save_stop_v1_1004.py reads this version's items after v1.1004's DESIGN 10 item.",
]
LINE = "- v1.1005 (2026-12-17): docs, code and tests (10, row DOC112, review iter-956 should-fix 2). DESIGN 10 v1.1003's removal item and the comment on `_calibrate_locked`'s second `_drop_lock` call say SIGTERM is ignored there only after a stop that cut the first removal short; after a held stop or a stop in the body the default handler is back, so a SIGTERM then ends the process with the lock file already removed. No function or output changes."
CLAUSE = "v1.1005, docs, code and tests: DESIGN 10 v1.1003's removal item and `_calibrate_locked`'s comment say SIGTERM is ignored at the second lock file removal only after a stop that cut the first short, where v1.1004's words said it always was (row DOC112)"


def test_design_10_restates_v1_1003_removal_in_place():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [line] = [x for x in lines if x.startswith("  - v1.1003 removal: the run removes LOCK in the `finally` ")]
    assert line.endswith(" " + NEW_SENTENCE) and line.count(NEW_SENTENCE) == 1 and OLD_SENTENCE not in text
    # only the second sentence changed; compared as text, since this file runs child processes and so may call
    # no hash function (4.3 v1.715, tests/test_moved_z_gate.py)
    assert line == FIRST + " " + NEW_SENTENCE and FIRST.startswith("  - v1.1003 removal: ")
    assert line.replace(NEW_SENTENCE, OLD_SENTENCE) == FIRST + " " + OLD_SENTENCE   # the v1.1004 line
    assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6000


def test_design_10_holds_v1_1005_after_v1_1004_under_calibrate():
    # from v1.1006 (row CAL8) v1.1006's items follow, where v1.603's bullet did
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1004 save (row STATS1b; 4.3 v1.1004): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1038 (row CAL6d) v1.1038's tests item follows, and v1.1006's items after it
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1038 tests (row CAL6d, review iter-958 should-fix 1 and 2, nit 1; 10 v1.1003): ")
    assert lines[at + 2 + len(ITEMS)].startswith("  - v1.1006 changed file (row CAL8, SCOUT iter 960; 4.3 v1.1006): ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_changelog_holds_v1_1005_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1005_and_the_status_line_leads_with_it until v1.1006 (row CAL8),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1005_and_its_clause_comes_second_in_the_status_line until v1.1009 (row CAL7b),
    # whose clause pushed v1.1004's off, so v1.1005's is the line's last, and
    # test_the_changelog_holds_v1_1005_and_its_clause_ends_the_status_line until v1.1010 (row CAL7c), whose clause
    # pushed v1.1005's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-200] == LINE
    assert changelog[-201].startswith("- v1.1004 (2026-12-17): ")
    assert sum(x.startswith("- v1.1005 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1005, " not in status and "(row DOC112)" not in status  # from v1.1010 (row CAL7c)
    assert "; v1.1004, " not in status and "(row STATS1b)" not in status  # from v1.1009 (row CAL7b)
    assert "; v1.1001, " not in status and "(row CAL6)" not in status  # from v1.1006 (row CAL8)
    assert "; v1.1000, " not in status and "(row STATS1)" not in status  # v1.1005's clause pushed v1.1000's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
