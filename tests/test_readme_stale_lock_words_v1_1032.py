"""DESIGN 5.2 v1.1032 (row DOC114, review iter-965 should-fix 1, nits 2 and 6): README step 9's lock sentence.

From v1.1010 step 9 of `## Running it in production`'s list ended with a sentence on `calibrate --take-stale-lock`
and `--stale-lock-after SECONDS`, whose "one unmodified for over SECONDS" read as a lock of this host, whose
"set above" read as an order or a participle, which gave no cost of leaving both options off, and which named two
of the four terms of DESIGN 10 v1.1012 margin. From v1.1032 the sentence says a killed `calibrate` run's lock
refuses later runs (DESIGN 10 v1.1001), that `--stale-lock-after SECONDS` takes over any lock unmodified for over
SECONDS (DESIGN 10 v1.1009, whatever host it names), with SECONDS above the longest run plus the hosts' clock gap,
mtime tick and clock steps, the four terms of DESIGN 10 v1.1012 margin, and holds no digit, since a walk-through
step gives no number but its own and the warn shares (DESIGN 5.2 v1.659) (SWAPS_V1_1032, GROWN_V1_1032 = 63), so
the section is 29,995 bytes, 5 under its cap, and v1.869's room sentence is restated in place. The README less v1.1032's words is v1.1031's byte for byte
(without_v1_1032), and every README transcript keeps its bytes. A docs slice: no package module changes.
"""

import hashlib
import re
from pathlib import Path

from model_routing import cli
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, size
from test_readme_trim import (GROWN_V1_1032, GROWN_V1_1035, LOCKS_V1_1010, LOCKS_V1_1032, README_SHA256_V1_1022,
                              README_SHA256_V1_1031, STEP9_END_V1_1009, SWAPS_V1_1032, without_v1_1023,
                              without_v1_1032, without_v1_1035)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_1031, SECTION_V1_1032, ROOM_V1_1032 = 29_932, 29_995, 5
STEP9_LEAD = "9. On a schedule, refresh `models.json` prices "
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"


def _read(path):
    return path.read_text(encoding="utf-8")


def _bytes(words):
    return len(words.encode("utf-8"))


def _section(text):
    return text.split("\n" + PRODUCTION + "\n", 1)[1].split("\n## ", 1)[0]


def _step9(text):
    [found] = [x for x in _section(text).split("\n") if x.startswith(STEP9_LEAD)]
    return found


def _ten():
    return _read(DESIGN).split("\n## 10. ", 1)[1].split("\n## 11. ", 1)[0]


# --- the README words -------------------------------------------------------------------------------------------

def test_step_9_ends_with_the_restated_lock_sentence_after_its_lesson_link():
    text = _read(README)
    step, before = _step9(text), _step9(without_v1_1032(text))
    assert step == before.replace(LOCKS_V1_1010, LOCKS_V1_1032, 1) != before
    assert step.endswith(STEP9_END_V1_1009[:-1] + " " + LOCKS_V1_1032)
    assert text.count(LOCKS_V1_1032) == 1 and LOCKS_V1_1010 not in text
    # the section's only words on the lock, and the list keeps its ten steps
    assert _section(text).count("--take-stale-lock") == 2 and _section(text).count("--stale-lock-after") == 1
    assert [x[:3] for x in _section(text).split("\n") if re.match(r"\d+\. ", x)] == [
        f"{k}. "[:3] for k in range(1, 11)]


def test_the_sentence_says_any_lock_by_age_whatever_host_it_names():
    # nit: "one unmodified" read as one lock of the kind the clause before names, of this host
    assert LOCKS_V1_1032.count("`--stale-lock-after SECONDS` any unmodified for over SECONDS") == 1
    assert "one unmodified" not in LOCKS_V1_1032 and LOCKS_V1_1010.count("one unmodified") == 1
    assert LOCKS_V1_1032.count("`--take-stale-lock` takes over one naming an ended process of this host") == 1
    ten = _ten()
    assert ten.count("a LOCK that has not been modified for more than SECONDS seconds, whatever its text names") == 1
    # nit 6: SECONDS is the age's bound, not an order
    assert "set above" not in LOCKS_V1_1032 and LOCKS_V1_1010.count("set above") == 1
    assert LOCKS_V1_1032.count("with SECONDS above the longest run plus the hosts' clock gap, mtime tick and clock "
                               "steps;") == 1


def test_the_sentence_names_the_cost_of_a_lock_left_as_10_v1_1001_states_it():
    assert LOCKS_V1_1032.startswith("A killed `calibrate` run's lock refuses later runs: ")
    # 5.2 v1.659: a walk-through step gives no number but its own and the warn shares, so v1.1001's exit 2 is left to 10
    assert re.findall(r"[0-9]", LOCKS_V1_1032) == [] and "exit 2" not in LOCKS_V1_1032
    ten = _ten()
    assert ten.count("  - v1.1001 held: when LOCK exists the run exits 2 with one line on stderr, ") == 1
    assert ten.count("  - v1.1001 a lock left: a run ended by a signal that Python does not turn into an exception, "
                     "SIGKILL, ") == 1


def test_a_lock_left_in_place_refuses_a_later_run_with_exit_2(tmp_path, capsys):
    # in this process, since a file that calls hashlib.sha256 runs no process of its own (DESIGN 4.3 v1.715)
    stats = tmp_path / "stats.json"
    lock = tmp_path / "stats.json.lock"
    results = tmp_path / "results.jsonl"
    results.write_text('{"task": "t", "item": "i1", "model": "acme/m", "correct": true, "cost_usd": 0.001}\n',
                       encoding="utf-8")
    lock.write_text("otherhost 1\n", encoding="utf-8")
    assert cli.main(["calibrate", "--results", str(results), "--stats", str(stats)]) == 2
    out, err = capsys.readouterr()
    assert out == "" and err.startswith("error: ") and err.count("is in use by another calibrate run") == 1
    assert not stats.exists() and lock.read_text(encoding="utf-8") == "otherhost 1\n"


def test_the_sentence_names_the_margin_s_four_terms():
    ten = _ten()
    [margin] = [x for x in ten.split("\n") if x.startswith("  - v1.1012 margin (row CAL7d, ")]
    for words in ("above the longest run", "plus the largest gap by which the clock that set LOCK's mtime runs "
                  "behind the checking host's", "plus the mtime's tick on that volume", "plus the largest forward "
                  "step the checking host's clock may take while a run holds LOCK"):
        assert margin.count(words) == 1, words
    for words in ("the longest run", "the hosts' clock gap", "mtime tick", "clock steps"):
        assert LOCKS_V1_1032.count(words) == 1, words
    assert ten.count(TEN) == 1
    assert "and is unchanged in this version, so it names two of the margin's four terms." not in ten


def test_the_sentence_names_both_options_as_calibrate_s_parser_takes_them():
    parser = cli._build_parser()
    args = parser.parse_args(["calibrate", "--results", "r", "--stats", "s", "--take-stale-lock",
                              "--stale-lock-after", "60"])
    assert args.take_stale_lock is True and args.stale_lock_after == 60


def test_only_the_stated_words_changed():
    assert SWAPS_V1_1032 == ((LOCKS_V1_1010, LOCKS_V1_1032),)
    assert GROWN_V1_1032 == _bytes(LOCKS_V1_1032) - _bytes(LOCKS_V1_1010) == 388 - 325 == 63
    # the unsafe case and its remedy keep v1.1010's words
    tail = "; give hosts or containers of one name on a shared volume a host name each, or leave `--take-stale-lock` off."
    assert LOCKS_V1_1010.endswith(tail[len("; "):]) and LOCKS_V1_1032.endswith(tail)
    assert LOCKS_V1_1032.isascii() and not any(d in LOCKS_V1_1032 for d in NO_DASH)
    assert LOCKS_V1_1032.count("`") % 2 == 0


def test_the_section_holds_the_stated_bytes():
    text = _read(README)
    assert size(without_v1_1032(text), PRODUCTION) == SECTION_V1_1031
    # from v1.1035 (row DOC116) v1.1032's bytes are the README less v1.1035's words, and today's GROWN_V1_1035 more
    assert size(without_v1_1035(text), PRODUCTION) == SECTION_V1_1031 + GROWN_V1_1032 == SECTION_V1_1032 <= PRODUCTION_CAP_V1_629
    assert size(text, PRODUCTION) == SECTION_V1_1032 + GROWN_V1_1035 <= PRODUCTION_CAP  # the current cap from v1.1041 (row DOC117)
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_1032 == ROOM_V1_1032 and PRODUCTION_CAP_V1_629 == 30_000


def test_the_readme_less_v1_1032_has_v1_1031_s_bytes_and_every_transcript_its_own():
    text = _read(README)
    assert hashlib.sha256(without_v1_1032(text).encode("utf-8")).hexdigest() == README_SHA256_V1_1031
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_1032(text)) != []
    # without_v1_1032 undoes v1.1035's words first (row DOC116), so it takes GROWN_V1_1035 bytes more
    assert _bytes(text) - _bytes(without_v1_1032(text)) == GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077
    assert _bytes(without_v1_1035(text)) - _bytes(without_v1_1032(text)) == GROWN_V1_1032
    # without_v1_1023 reads through without_v1_1032, so it still gives v1.1022's bytes
    assert hashlib.sha256(without_v1_1023(text).encode("utf-8")).hexdigest() == README_SHA256_V1_1022


def test_without_v1_1032_returns_a_text_without_the_words_as_it_is():
    text = _read(README)
    assert without_v1_1032(without_v1_1032(text)) == without_v1_1032(text) != text
    assert without_v1_1032("no such words") == "no such words"


# --- DESIGN, CHANGELOG and the Status line ------------------------------------------------------------------------

ITEM = '- v1.1032 README stale lock words (row DOC114, review iter-965 should-fix 1, nits 2 and 6; 5.2 v1.869 and v1.1010, 10 v1.1001, v1.1008, v1.1009 and v1.1012): v1.1010\'s sentence in step 9 of `## Running it in production`\'s list said `--stale-lock-after SECONDS` takes over "one unmodified for over SECONDS", which reads as one lock of the kind the clause before it names, of this host, where 10 v1.1009 takes over a LOCK by its age alone, whatever host it names, so a job whose runs get a new host name each needs that option; it did not say that a killed run\'s lock refuses each later run of its stats file, exit 2 (10 v1.1001 held and v1.1001 a lock left), so a scheduler who read README alone met two options with no stated cost of leaving them off; its `set above` read as an order or as a participle; and its `plus the hosts\' clock gap` named two of the four terms of 10 v1.1012 margin. From v1.1032 the sentence is: "A killed `calibrate` run\'s lock refuses later runs: `--take-stale-lock` takes over one naming an ended process of this host, and `--stale-lock-after SECONDS` any unmodified for over SECONDS, with SECONDS above the longest run plus the hosts\' clock gap, mtime tick and clock steps; give hosts or containers of one name on a shared volume a host name each, or leave `--take-stale-lock` off." It names the cost before the two ways out, each later run refused (10 v1.1001 held), and leaves that refusal\'s exit 2 to 10, since v1.659 lets a step give no number but its own and the warn shares; the age\'s any host by `any`; SECONDS as the age\'s bound by `with`; and all four terms of 10 v1.1012 margin, the longest run, the hosts\' clock gap, the mtime\'s tick on LOCK\'s volume (`mtime tick`) and a forward step of the checking host\'s clock (`clock steps`). So the section is 29,995 bytes, 5 under its cap, and v1.869\'s room sentence (above) is restated in place. Stated limits, v1.1010\'s restated: the sentence names neither v1.1008\'s rename aside nor the two warning lines, nor that on Windows `--take-stale-lock` takes no lock over (10 v1.1008 limits), nor that a job whose runs have no bound, or a caller who cannot bound each term of the margin, leaves `--stale-lock-after` off (10 v1.1009 and v1.1012 margin), which 10 gives. No package module, README transcript or evidence file changes. Tests: tests/test_readme_stale_lock_words_v1_1032.py.'
TEN = 'README\'s `## Running it in production` step 9 (5.2 v1.1010) gave the age as `above the longest run plus the hosts\' clock gap` and was unchanged in this version, so it named two of the margin\'s four terms; from v1.1032 it gives "above the longest run plus the hosts\' clock gap, mtime tick and clock steps", all four (5.2 v1.1032, row DOC114).'
LINE = "- v1.1032 (2026-12-18): docs and tests (5.2, 10, row DOC114, review iter-965 should-fix 1). README's `## Running it in production` step 9 says a killed `calibrate` run's lock refuses later runs, that `--stale-lock-after SECONDS` takes over any lock that old whatever host it names, and names all four terms of the age's bound, where v1.1010's words, unchanged to v1.1031, gave no cost, read as one lock of this host and named two of the four. No package module, README transcript or evidence file changes."
CLAUSE = "v1.1032, docs and tests: README's production step 9 says a killed `calibrate` run's lock refuses later runs of its stats file, that `--stale-lock-after` takes over a lock of any host, and all four terms of the age's bound (row DOC114)"


def test_design_5_2_states_v1_1032_after_v1_1023_and_restates_the_room():
    design = _read(DESIGN)
    lines = design.split("\n")
    [at] = [i for i, line in enumerate(lines) if line == ITEM]
    assert lines[at - 1].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")
    assert lines[at + 1].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 2].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 3].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 4].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 5].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    five2 = design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    assert five2.count(ITEM) == 1 and ITEM.count(LOCKS_V1_1032) == 1
    assert ITEM.endswith(" Tests: tests/test_readme_stale_lock_words_v1_1032.py.") and ITEM.isascii()
    assert ITEM.count("`") % 2 == 0 and _bytes(ITEM) <= 6_000 and not any(d in ITEM for d in NO_DASH)
    assert ITEM.count(f"So the section is {SECTION_V1_1032:,} bytes, {ROOM_V1_1032} under its cap, and v1.869's "
                      "room sentence (above) is restated in place.") == 1
    # nit 2: v1.1010's stated limits restated with the Windows case and the job with no bound
    for words in ("v1.1008's rename aside", "the two warning lines", "on Windows `--take-stale-lock` takes no lock over",
                  "a job whose runs have no bound", "leaves `--stale-lock-after` off"):
        assert ITEM.count(words) == 1, words
    ten = _ten()
    assert ten.count("On Windows `_gone_holder` returns None, so no LOCK is taken over.") == 1
    assert ten.count("a job whose runs have no such bound leaves the option off.") == 1
    assert sum(x.startswith("- v1.1032 ") for x in lines) == 1
    assert design.count("Room, as of v1.") == 1 and "Room, as of v1.1023: " not in design
    # from v1.1035 (row DOC116) the room sentence is v1.1035's, GROWN_V1_1035 bytes on
    assert design.count(f"Room, as of v1.1041: `## Running it in production` is {SECTION_V1_1032 + GROWN_V1_1035:,} of its "
                        f"{PRODUCTION_CAP:,}-byte cap (v1.1041), {ROOM_V1_1032 - GROWN_V1_1035 + PRODUCTION_CAP - PRODUCTION_CAP_V1_629:,} bytes of room, which the README "
                        "words of later rows share.") == 1


def test_the_changelog_holds_v1_1032_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1032_and_the_status_line_leads_with_it until v1.1033 (row DOC113),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1032_and_its_clause_comes_second_in_the_status_line until v1.1037 (row OPP3),
    # whose clause pushed v1.1032's off
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    assert changelog[-169] == LINE
    assert changelog[-170].startswith("- v1.1031 (2026-12-18): ")
    assert changelog[-168].startswith("- v1.1033 (2026-12-18): ")  # from v1.1033 (row DOC113)
    assert sum(x.startswith("- v1.1032 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = _read(DESIGN).split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1032, " not in status and "(row DOC114)" not in status  # from v1.1037 (row OPP3)
    assert "; v1.1027, " not in status and "(row CAL10a)" not in status  # v1.1032's clause pushed v1.1027's off
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1030, " not in status and "(row OUT5)" not in status  # from v1.1035 (row DOC116)
    assert "; v1.1029, " not in status and "(row CAL10e)" not in status  # from v1.1034 (row DOC115)
    assert "; v1.1028, " not in status and "(row ARGS2)" not in status  # from v1.1033 (row DOC113)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
