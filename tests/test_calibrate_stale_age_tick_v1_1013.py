"""DESIGN 10 v1.1013 (row CAL7e, review iter-967 should-fix 1): v1.1012 margin's tick example, a lock made at 101.9
with mtime 100 and an age of 1.9 seconds that `calibrate --stale-lock-after 1` names, is FAT's case alone.

A whole-second tick, ext3's or HFS+'s, cuts 101.9 down to 101, an age of 0.9 seconds, and SECONDS is a whole number
of at least 1 that the age must exceed, so no SECONDS names a lock at once by such a tick alone; the tick still adds
to the margin's other terms. These tests pin that the code does so, as v1.1013 states; no package module changes.
Every time is counted from BASE, an even second a FAT volume can hold (its dates run from 1980), as v1.1013 counts
the example's times (review iter-968 should-fix 1).
"""

import argparse
import contextlib
import io
import json
import os
from datetime import datetime
from pathlib import Path

import pytest

import model_routing.cli as cli
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
BASE = 1_800_000_000   # an even second in 2027
HELD = ("{stats} is in use by another calibrate run: {lock} exists, so nothing was read or written; run again once "
        "that run ends, or remove {lock} if no calibrate run is in flight, since a killed run leaves it")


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
    if os.lstat(path).st_mtime != mtime and mtime != int(mtime):
        pytest.skip("this volume does not keep a fractional mtime")   # review iter-968 should-fix 2
    assert os.lstat(path).st_mtime == mtime
    return path


def cut(when, tick):
    """``when`` cut down to a whole number of ``tick`` seconds, as a volume of that mtime tick stores it."""
    return when // tick * tick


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


# --- v1.1013 tick example: FAT's two-second tick names it, a whole-second tick does not -------------------------

@pytest.mark.parametrize("tick, mtime, named", [
    (2, 100.0, True),    # FAT: 101.9 // 2 * 2 == 100, an age of 1.9 at once
    (1, 101.0, False),   # ext3 or HFS+: 101.9 // 1 == 101, an age of 0.9 at once
])
def test_a_lock_made_at_101_9_is_named_by_one_second_on_a_two_second_tick_only(tmp_path, monkeypatch, tick, mtime,
                                                                               named):
    assert cut(BASE + 101.9, tick) == BASE + mtime
    lock = made(tmp_path / "stats.json.lock", BASE + mtime)
    clock_at(monkeypatch, BASE + 101.9)
    assert cli._lock_older(str(lock), 1) is named


@pytest.mark.parametrize("now", [101.0, 101.5, 101.99])
@pytest.mark.parametrize("after", [1, 2, 60])
def test_on_a_whole_second_tick_no_seconds_names_a_lock_at_once(tmp_path, monkeypatch, now, after):
    lock = made(tmp_path / "stats.json.lock", cut(BASE + now, 1))
    assert cut(BASE + now, 1) == BASE + 101
    clock_at(monkeypatch, BASE + now)
    assert cli._lock_older(str(lock), after) is False


def test_seconds_is_a_whole_number_of_at_least_one():
    assert cli._lock_age("1") == 1
    for text in ("0", "0.5"):
        with pytest.raises(argparse.ArgumentTypeError, match=r"must be an integer >= 1"):
            cli._lock_age(text)


@pytest.mark.parametrize("mtime, named", [
    (100.0, True),    # made at 100.5 on a whole-second tick: an age of 60.25 after 59.75 seconds held
    (100.5, False),   # the same run with no tick: an age of 59.75
])
def test_the_tick_adds_to_the_time_a_run_has_held_its_lock(tmp_path, monkeypatch, mtime, named):
    assert cut(BASE + 100.5, 1) == BASE + 100
    lock = made(tmp_path / "stats.json.lock", BASE + mtime)
    clock_at(monkeypatch, BASE + 160.25)
    assert cli._lock_older(str(lock), 60) is named


def test_a_run_given_one_second_is_refused_a_lock_whose_whole_second_mtime_is_0_9_seconds_back(tmp_path,
                                                                                                monkeypatch):
    stats = tmp_path / "stats.json"
    first = results(tmp_path / "b.jsonl", "vendor/beta")
    assert run(["calibrate", "--results", str(first), "--stats", str(stats)])[0] == 0
    source = results(tmp_path / "a.jsonl", "vendor/alpha")
    when = BASE
    lock = made(tmp_path / "stats.json.lock", when)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    clock_at(monkeypatch, when + 0.9)
    assert run(["calibrate", "--results", str(source), "--stats", str(stats), "--stale-lock-after", "1"]) == (
        2, "", "error: " + HELD.format(stats=stats, lock=lock) + "\n")
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before   # nothing renamed, merged or written


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

ITEMS = [
    "  - v1.1013 tick example (row CAL7e, review iter-967 should-fix 1; 10 v1.1012): v1.1012 margin's `so a LOCK made at 101.9 by the clock with mtime 100 has an age of 1.9 seconds at once` follows its `ext3 and HFS+ keep whole seconds and FAT two-second ticks` as if it held on all three, but it is FAT's case alone. Its times and this item's are seconds counted from an even second a FAT volume can hold, whose dates run from 1980, so mtime 100 stands for that second plus 100 (review iter-968 should-fix 1). A two-second tick cuts 101.9 down to 100 (`101.9 // 2 * 2`), an age of 1.9 seconds at once, which `--stale-lock-after 1` names; a whole-second tick, ext3's or HFS+'s, cuts it down to 101, an age of 0.9 seconds, which `--stale-lock-after 1` does not name. A whole-second tick makes LOCK look older by less than one second, and SECONDS is a whole number of at least 1 (v1.1009 code's `_lock_age`) that the age must exceed, so on such a volume no SECONDS names a LOCK at once by its tick alone. The tick still adds to the margin's other terms there: a LOCK its run made at 100.5 and has held for 59.75 seconds has an age of 60.25 seconds with mtime 100, which `--stale-lock-after 60` names, and of 59.75 with mtime 100.5, which it does not, so the margin counts the tick on every volume. From v1.1013 v1.1012 margin's example reads as FAT's case and its rule, up to one tick, is unchanged; v1.1012 tests' tick case, mtime 100 at 101.9, is FAT's case too.",
    "  - v1.1013 unchanged: every package module, so every line, exit code and file of every `calibrate` run, `_lock_older`, its `>` and `_lock_age` among them; v1.1012 margin's rule and its other words; `model_routing.__all__`; README.md, every transcript and every evidence file.",
    "  - v1.1013 tests (tests/test_calibrate_stale_age_tick_v1_1013.py): with times counted from 1800000000, an even second in 2027, and the run's clock patched to 101.9, `_lock_older` on a regular file whose mtime `os.utime` sets to 101.9 cut down to a two-second tick, 100, names it for SECONDS 1, and cut down to a whole second, 101, does not; with mtime 101 and the clock at 101.0, 101.5 and 101.99 it names it for none of SECONDS 1, 2 and 60; with the clock at 160.25 it names a LOCK of mtime 100 for SECONDS 60 and not one of mtime 100.5, a case skipped on a volume that does not keep the fraction; a `calibrate` run given `--stale-lock-after 1`, its clock 0.9 seconds past the whole-second mtime of a LOCK of another host, gets the held line, exit 2, with every file unchanged; and the spec, CHANGELOG and Status lines. tests/test_calibrate_stale_age_margin_v1_1012.py's spec test finds v1.1013's items after v1.1012's.",
]
LINE = "- v1.1013 (2026-12-17): spec and tests (10, row CAL7e, review iter-967 should-fix 1). DESIGN 10 ties v1.1012's tick example, a lock made at 101.9 with mtime 100, an age of 1.9 seconds that `--stale-lock-after 1` names, to FAT's two-second tick alone, and gives the whole-second case of ext3 and HFS+: mtime 101, an age of 0.9 seconds, which no SECONDS names. The margin's rule, every package module, README byte, transcript and evidence file are unchanged."
CLAUSE = "v1.1013, spec and tests: DESIGN 10 ties v1.1012's tick example to FAT's two-second tick and gives the whole-second case, an age of 0.9 seconds that no SECONDS names; no package module changes (row CAL7e)"


def test_design_10_holds_v1_1013_after_v1_1012_under_calibrate():
    # from v1.1015 (row CAL9) its items follow v1.1013's, before v1.603's promote bullet
    text = DESIGN.read_text(encoding="utf-8")
    lines = text[text.index("## 10. "):text.index("## 11. ")].split("\n")
    [at] = [i for i, x in enumerate(lines)
            if x.startswith("  - v1.1012 tests (tests/test_calibrate_stale_age_margin_v1_1012.py): ")]
    assert lines[at + 1:at + 1 + len(ITEMS)] == ITEMS
    assert lines[at + 1 + len(ITEMS)].startswith("  - v1.1015 append first (row CAL9, SCOUT iter 970; ")
    for x in ITEMS:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000
        assert text.count(x) == 1


def test_the_words_v1_1013_reads_again_are_v1_1012_margin_s():
    text = DESIGN.read_text(encoding="utf-8")
    [margin] = [x for x in text.split("\n") if x.startswith("  - v1.1012 margin (row CAL7d, ")]
    for words in ("so a LOCK made at 101.9 by the clock with mtime 100 has an age of 1.9 seconds at once",
                  "ext3 and HFS+ keep whole seconds and FAT two-second ticks"):
        assert margin.count(words) == 1
        assert ITEMS[0].count("`" + words + "`") == 1
    assert margin.index("ext3 and HFS+ keep whole seconds") < margin.index("so a LOCK made at 101.9")


def test_the_changelog_holds_v1_1013_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1013_and_the_status_line_leads_with_it until v1.1014 (row CAL8b),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1013_and_its_clause_comes_second_in_the_status_line until v1.1017 (row CAL10),
    # whose clause pushed v1.1012's off, so v1.1013's was the line's last, and
    # test_the_changelog_holds_v1_1013_and_its_clause_ends_the_status_line until v1.1018 (row CAL9c), whose
    # clause pushed v1.1013's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-192] == LINE
    assert changelog[-193].startswith("- v1.1012 (2026-12-17): ")
    assert sum(x.startswith("- v1.1013 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1013, " not in status and "(row CAL7e)" not in status  # from v1.1018 (row CAL9c)
    assert "; v1.1012, " not in status and "(row CAL7d)" not in status  # from v1.1017 (row CAL10)
    assert "; v1.1008, " not in status and "(row CAL7)" not in status  # v1.1013's clause pushed v1.1008's off
    assert "; v1.1009, " not in status and "(row CAL7b)" not in status  # from v1.1014 (row CAL8b)
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
