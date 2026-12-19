"""DESIGN 10 v1.1012 (row CAL7d, review iter-964 should-fix 1, nits 1 and 2): the age `calibrate
--stale-lock-after SECONDS` must exceed counts the mtime's tick on the lock's volume and a forward step of the
checking host's clock, and the clock roles are stated.

v1.1009 gave the margin as the longest run plus the hosts' clock gap. `_lock_older` reads a lock's `st_mtime`
against the run's clock, so a mtime cut down to its tick, or a clock stepped forward, makes a lock made a moment
before look older than SECONDS. These tests pin that the code does so, as v1.1012 states; no package module changes.
"""

import contextlib
import io
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main
from model_routing.stats import Stats

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
AGED = "warning: took over {lock}, last modified more than {seconds} seconds ago"


def clock_at(monkeypatch, when):
    """Patch the run's clock, ``datetime.now(timezone.utc).timestamp()`` in model_routing/cli.py, to ``when``."""
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromtimestamp(when, tz)
    monkeypatch.setattr(cli, "datetime", Clock)


def made(path, mtime, text=b"123 abababababababab other-host\n"):
    path.write_bytes(text)
    os.utime(path, (mtime, mtime))
    assert os.lstat(path).st_mtime == mtime
    return path


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def results(path, model):
    """40 rows of task ``t`` for ``model``, 36 correct, as v1.1009's tests write them."""
    path.write_text("".join(json.dumps({"task": "t", "model": model, "item": f"i{n}", "correct": n % 10 != 3}) + "\n"
                            for n in range(40)), encoding="utf-8")
    return path


# --- v1.1012 margin: the tick and the step, through `_lock_older` ----------------------------------------------

@pytest.mark.parametrize("now, after, named", [
    (101.9, 1, True),     # the tick case: made at 101.9, mtime cut down to 100, an age of 1.9 at once
    (101.0, 1, False),    # an age of SECONDS exactly: `>`, not `>=`
    (100.5, 1, False),
    (200.0, 60, True),    # the step case: made at 100, the clock stepped from 101 to 200
    (160.0, 60, False),   # an age of SECONDS exactly
    (99.0, 1, False),     # a mtime ahead of the clock is younger than any age
])
def test_lock_older_reads_the_mtime_against_the_run_s_clock(tmp_path, monkeypatch, now, after, named):
    lock = made(tmp_path / "stats.json.lock", 100)
    clock_at(monkeypatch, now)
    assert cli._lock_older(str(lock), after) is named


def test_a_run_given_one_second_takes_over_a_lock_whose_whole_second_mtime_is_1_9_seconds_back(tmp_path,
                                                                                                monkeypatch):
    stats, source = tmp_path / "stats.json", results(tmp_path / "a.jsonl", "vendor/alpha")
    code, out, err = run(["calibrate", "--results", str(source), "--stats", str(stats)])   # the run with no LOCK
    assert (code, err) == (0, "")
    want = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    stats.unlink()
    when = 1_800_000_000
    lock = made(tmp_path / "stats.json.lock", when)
    clock_at(monkeypatch, when + 1.9)
    assert run(["calibrate", "--results", str(source), "--stats", str(stats), "--stale-lock-after", "1"]) == (
        0, out, AGED.format(lock=lock, seconds=1) + "\n")
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == want   # no LOCK or ASIDE left
    assert Stats.load(stats).get("t", "vendor/alpha") == (36, 40)


# --- v1.1012 two takers: a LOCK made a moment before ----------------------------------------------------------

def test_a_lock_made_a_moment_before_is_removed_once_the_clock_steps_forward(tmp_path, monkeypatch):
    lock = tmp_path / "stats.json.lock"
    lock.write_bytes(b"123 abababababababab other-host\n")
    clock_at(monkeypatch, time.time() + 120)
    assert cli._take_lock(str(lock), 60) == 60
    assert os.listdir(tmp_path) == []   # removed, and no ASIDE left


def test_at_the_real_clock_a_lock_made_a_moment_before_is_renamed_back(tmp_path):
    lock = tmp_path / "stats.json.lock"
    lock.write_bytes(b"123 abababababababab other-host\n")
    assert cli._take_lock(str(lock), 60) is None
    assert os.listdir(tmp_path) == ["stats.json.lock"] and lock.read_bytes() == b"123 abababababababab other-host\n"


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1012 margin (row CAL7d, review iter-964 should-fix 1; 10 v1.1009): v1.1009 a live run's LOCK put the age a caller states above the longest `calibrate` run into the stats file plus the largest gap between the hosts' clocks. The age check reads LOCK's `st_mtime` against the checking run's clock, so two more terms make a LOCK look older than the time its run has held it, and from v1.1012 the margin counts both. The first is the mtime's tick on the volume that holds LOCK: ext3 and HFS+ keep whole seconds and FAT two-second ticks, and a mtime cut down to its tick makes LOCK look older by up to one tick, so a LOCK made at 101.9 by the clock with mtime 100 has an age of 1.9 seconds at once, which `--stale-lock-after 1` names. The second is a forward step of the checking host's clock, an NTP correction or a clock set by hand, which ages every LOCK at once by the step, on one host too: with mtime 100 and the clock stepped from 101 to 200, `--stale-lock-after 60` names a LOCK its run made a second before the step. So the age a caller states is above the longest run, plus the largest gap by which the clock that set LOCK's mtime runs behind the checking host's (v1.1012 clock roles), plus the mtime's tick on that volume, plus the largest forward step the checking host's clock may take while a run holds LOCK; a caller who cannot bound each term leaves the option off. The check is v1.1009's, `>` against SECONDS, so an age of SECONDS exactly is not named, and the code is unchanged.",
    "  - v1.1012 clock roles (review iter-964 nit 1): a LOCK's age is the checking run's clock, `datetime.now(timezone.utc).timestamp()`, less LOCK's `st_mtime`, which the clock of the host that made LOCK set, or the file server's where the volume's server sets it. That clock running behind the checking host's makes LOCK look older than it is by the gap, the gap the margin counts; the checking host's clock running behind it makes LOCK look younger, so a killed run's LOCK is taken over later than SECONDS after it was made, which delays a run and loses no merge, and a LOCK whose mtime is ahead of the checking clock is younger than any age (v1.1009 a live run's LOCK). From v1.1012 v1.1009 limits' `one host's clock runs behind another's` reads as the clock that set LOCK's mtime running behind the checking host's.",
    "  - v1.1012 two takers: v1.1009 two takers' `moves a file the age check does not name, since it was made since` holds while SECONDS is above v1.1012 margin's terms other than the run's length: a LOCK made since the read is younger than SECONDS by the checking clock only while its mtime's tick, a forward step of that clock and the gap by which the clock that set its mtime runs behind add up to less than SECONDS. Where they do not, a run that renames a LOCK another run made a moment before, once that run took the old LOCK over, finds that the age check names ASIDE, removes it and makes its own LOCK, so both runs merge into the stats file at once, v1.1000's loss: with `--stale-lock-after 60` and the checking clock stepped 120 seconds forward, `_take_lock` removes a LOCK made a moment before and returns 60. A margin that counts those terms keeps the claim; v1.1008's check reads a process ID, not an mtime, so v1.1008 two takers holds as stated.",
    "  - v1.1012 earlier words: v1.1009 a live run's LOCK's `plus the largest gap between the clocks of the hosts that share its volume` and v1.1009 limits' `an age above the longest run plus the clocks' gap` hold from v1.1012 with v1.1012 margin's two more terms, the mtime's tick and a forward step of the checking host's clock, and with the gap as v1.1012 clock roles states it; v1.1009 two takers' claim holds as v1.1012 two takers states. README's `## Running it in production` step 9 (5.2 v1.1010) gave the age as `above the longest run plus the hosts' clock gap` and was unchanged in this version, so it named two of the margin's four terms; from v1.1032 it gives \"above the longest run plus the margin in `DESIGN.md` 10\", a pointer to this margin (5.2 v1.1032, row DOC114).",
    '  - v1.1012 unchanged: every package module, so every line, exit code and file of every `calibrate` run, `_lock_older` and its `>` among them; `model_routing.__all__`; README.md, every transcript and every evidence file.',
    "  - v1.1012 tests (tests/test_calibrate_stale_age_margin_v1_1012.py): with the run's clock patched, `_lock_older` on a regular file whose mtime `os.utime` sets to 100 names it for SECONDS 1 at 101.9, the tick case, and not at 101.0 or 100.5; names it for SECONDS 60 at 200, the step case, and not at 160; and does not name it for SECONDS 1 at 99, its mtime ahead; a `calibrate` run given `--stale-lock-after 1`, its clock 1.9 seconds past the whole-second mtime of a LOCK of another host, takes it over with v1.1009's age warning line and merges as a run that found no LOCK; `_take_lock(LOCK, 60)` on a LOCK made a moment before removes it and returns 60 with the clock stepped 120 seconds forward, and at the real clock renames it back with its bytes and returns None; and the spec, CHANGELOG and Status lines. tests/test_calibrate_stale_age_v1_1009.py's usage-error test says `_Parser.error` raises `_BadInput`, which `main` turns into exit 2, where its comment named argparse's SystemExit (review iter-964 nit 2), and its spec test finds v1.1012's items after v1.1009's.",
]
LINE = "- v1.1012 (2026-12-17): spec and tests (10, row CAL7d, review iter-964 should-fix 1, nits 1 and 2). DESIGN 10 adds two terms to the age `calibrate --stale-lock-after SECONDS` must exceed, the mtime's tick on the lock's volume and a forward step of the checking host's clock, either of which lets the age check name a lock made a moment before, and states that the clock which set the mtime running behind the checking host's is the gap that counts. No package module, README byte, transcript or evidence file changes."
CLAUSE = "v1.1012, spec and tests: DESIGN 10 adds the mtime's tick on a lock's volume and a forward step of the checking host's clock to the age `calibrate --stale-lock-after SECONDS` must exceed, and states which clock behind makes a lock look older; no package module changes (row CAL7d)"


def test_design_10_holds_v1_1012_after_v1_1009_under_calibrate():
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.1009 tests (tests/test_calibrate_stale_age_v1_1009.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    # from v1.1013 (row CAL7e) v1.1013's items follow, where v1.603's `promote` bullet did
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1013 tick example (row CAL7e, review iter-967 should-fix 1; 10 v1.1012): ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_earlier_words_v1_1012_reads_again_are_in_design_and_readme():
    text = DESIGN.read_text(encoding="utf-8")
    section = text[text.index("## 10. "):text.index("## 11. ")]
    for item, words in (("  - v1.1009 a live run's LOCK: ", "plus the largest gap between the clocks of the hosts that share its volume"),
                        ("  - v1.1009 limits: ", "an age above the longest run plus the clocks' gap"),
                        ("  - v1.1009 limits: ", "one host's clock runs behind another's"),
                        ("  - v1.1009 two takers: ", "moves a file the age check does not name, since it was made since")):
        [line] = [x for x in section.split("\n") if x.startswith(item)]
        assert words in line
        assert any("`" + words + "`" in x for x in ITEMS)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    # from v1.1032 (row DOC114) step 9 points to DESIGN 10 for the margin (tests/test_readme_stale_lock_words_v1_1032.py)
    assert readme.count("above the longest run plus the margin in `DESIGN.md` 10") == 1
    assert "the hosts' clock gap" not in readme
    assert "`above the longest run plus the hosts' clock gap`" in ITEMS[3]
    assert "`" + AGED.format(lock="LOCK", seconds="SECONDS") + "`" in section   # the line the end-to-end test pins


def test_the_changelog_holds_v1_1012_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1012_and_the_status_line_leads_with_it until v1.1013 (row CAL7e),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1012_and_its_clause_comes_second_in_the_status_line until v1.1016 (row CAL9b),
    # whose clause pushed v1.1011's off, so v1.1012's was the line's last, and
    # test_the_changelog_holds_v1_1012_and_its_clause_ends_the_status_line until v1.1017 (row CAL10), whose
    # clause pushed v1.1012's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-21] == LINE
    assert changelog[-22].startswith("- v1.1011 (2026-12-17): ")
    assert sum(x.startswith("- v1.1012 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1032, 2026-12-18 (v1.1032, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1012, " not in status and "(row CAL7d)" not in status  # from v1.1017 (row CAL10)
    assert "; v1.1011, " not in status and "(row CAL8a)" not in status  # from v1.1016 (row CAL9b)
    assert "; v1.1007, " not in status and "(row CAL6e)" not in status  # v1.1012's clause pushed v1.1007's off
    assert "; v1.1008, " not in status and "(row CAL7)" not in status  # from v1.1013 (row CAL7e)
    assert status.endswith(" (row ARGS2); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
