"""DESIGN 5.2 v1.1010 (row CAL7c, row CAL7 split): README names calibrate's two lock takeover options.

From v1.1008 `calibrate --take-stale-lock` takes over a lock file naming an ended process of this host, and from
v1.1009 `--stale-lock-after SECONDS` one unmodified for more than SECONDS seconds (DESIGN 10 v1.1008 and v1.1009),
but README named neither. From v1.1010 step 9 of `## Running it in production`'s list, the step on a schedule, ends
with one sentence naming both options, the age's margin, the case where `--take-stale-lock` is unsafe (hosts or
containers of one name on a shared volume) and its remedy. For room the pin paragraph's last sentence keeps its
link to Limitations and drops a clause DESIGN 5.2 and 7 state, the `--opportunities` sentence drops a clause 8.3
states, and the paragraph after the `promote` transcript its lead-in (SWAPS_V1_1010, GROWN_V1_1010 = 69), so the
section is 29,977 bytes, 23 under its cap, and v1.869's room sentence is restated in place. The README less
v1.1010's words is v1.1009's byte for byte (without_v1_1010), and every README transcript keeps its bytes. A docs
slice: no package module changes.

Row T149 (at v1.1039, review iter-965 nits 3 and 4): `test_only_the_stated_words_changed` also reads README.md, so
its name holds: v1.1010's README (v1.1022's bytes, without_v1_1023) and v1.1009's (without_v1_1010), each pinned by
its sha256, differ in four lines, each by one of SWAPS_V1_1010 and each swap once; and this docstring is wrapped.
"""

import hashlib
import re
from pathlib import Path

from model_routing import cli
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import (DROPPED_V1_1010, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035,
                              HOLD_CUT_V1_1010, LINKS_B7B2D24, LOCKS_V1_1010, PIN_CUT_V1_1010, PIN_END_V1_1010,
                              PIN_V1_1009, PIN_V1_1010, README_SHA256_V1_999, README_SHA256_V1_1009,
                              README_SHA256_V1_1022, SAVE_CUT_V1_1010, SAVE_END_V1_1010, STEP9_END_V1_1009,
                              SWAPS_V1_1010, lost_links, without_v1_1000, without_v1_1010, without_v1_1023,
                              without_v1_1032, without_v1_1035)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_1009, SECTION_V1_1010, ROOM_V1_1010 = 29_908, 29_977, 23
STEP9_LEAD = "9. On a schedule, refresh `models.json` prices "
PIN_LEAD = "A call can also pin its route. "
SAVE_LEAD = "A log also shows where a cheaper route, such as a procedure or a model of your own, would save most: "
HOLD_LEAD = "`demo/atlas-max` clears the bar and measures 0.953 against 0.913 on the same 300 items, "
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
NO_DASH = ("\u2013", "\u2014")


def _read(path):
    return path.read_text(encoding="utf-8")


def _bytes(words):
    return len(words.encode("utf-8"))


def _section(text):
    return text.split("\n" + PRODUCTION + "\n", 1)[1].split("\n## ", 1)[0]


def _line(text, lead):
    [found] = [x for x in _section(text).split("\n") if x.startswith(lead)]
    return found


def _paragraph(text, lead):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(lead)]
    return found


# --- the README words -------------------------------------------------------------------------------------------

def test_step_9_ends_with_the_lock_sentence_after_its_lesson_link():
    text = without_v1_1032(_read(README))  # from v1.1032 (row DOC114), which restates the sentence
    step, before = _line(text, STEP9_LEAD), _line(without_v1_1010(text), STEP9_LEAD)
    assert before + "\n" == before[:len(before) - len(STEP9_END_V1_1009) + 1] + STEP9_END_V1_1009
    assert step == before + " " + LOCKS_V1_1010
    assert text.count(LOCKS_V1_1010) == 1 and _section(text).count(LOCKS_V1_1010) == 1
    # the section's only words on the lock, and the list keeps its ten steps
    assert _section(text).count("--take-stale-lock") == 2 and _section(text).count("--stale-lock-after") == 1
    assert "stale-lock" not in without_v1_1010(text)
    assert [x[:3] for x in _section(text).split("\n") if re.match(r"\d+\. ", x)] == [
        f"{k}. "[:3] for k in range(1, 11)]


def test_the_sentence_names_both_options_as_calibrate_s_parser_takes_them():
    parser = cli._build_parser()
    args = parser.parse_args(["calibrate", "--results", "r", "--stats", "s", "--take-stale-lock",
                              "--stale-lock-after", "60"])
    assert args.take_stale_lock is True and args.stale_lock_after == 60
    help_text = parser._subparsers._group_actions[0].choices["calibrate"].format_help()
    assert "--take-stale-lock" in help_text and "--stale-lock-after SECONDS" in help_text
    assert LOCKS_V1_1010.startswith("`calibrate --take-stale-lock` takes over a stats file's lock naming an ended "
                                    "process of this host, ")
    assert LOCKS_V1_1010.count(", and `--stale-lock-after SECONDS` one unmodified for over SECONDS, ") == 1


def test_the_sentence_names_the_age_s_margin_the_unsafe_case_and_its_remedy():
    for words in ("one unmodified for over SECONDS, set above the longest run plus the hosts' clock gap",  # 10 v1.1009
                  "hosts or containers of one name on a shared volume",       # 10 v1.1008 limits' unsafe case
                  "a host name each, or leave `--take-stale-lock` off.",      # its remedy
                  ):
        assert LOCKS_V1_1010.count(words) == 1, words
    design = _read(DESIGN)
    ten = design.split("\n## 10. ", 1)[1].split("\n## 11. ", 1)[0]
    assert ten.count("The remedy is the caller's: a host name for each host or container that shares the volume, "
                     "or the option left off.") == 1
    assert ten.count("which must be above the longest `calibrate` run into that stats file plus the largest gap "
                     "between the clocks of the hosts that share its volume") == 1


def test_each_dropped_clause_is_stated_where_its_paragraph_s_pointer_names():
    # from v1.1035 (row DOC116), which rewords the savings clause, v1.1034's README
    text, design = without_v1_1035(_read(README)), _read(DESIGN)
    then = without_v1_1010(text)
    for cut in (PIN_CUT_V1_1010, SAVE_CUT_V1_1010):
        assert cut not in text and then.count(cut) == 1
    pin, pin_then = _paragraph(text, PIN_LEAD), _paragraph(then, PIN_LEAD)
    assert pin.endswith(PIN_END_V1_1010 + PIN_V1_1010) and pin_then.endswith(PIN_END_V1_1010 + PIN_V1_1009)
    assert pin[:-len(PIN_V1_1010)] == pin_then[:-len(PIN_V1_1009)]
    # the paragraph still says a pinned call has no fallback, and keeps the section's one link to Limitations
    assert pin.count("A pinned call runs its route alone, with no fallback and no shadow, ") == 1
    assert pin.count("](#limitations-and-non-goals-v1)") == 1 == text.count("](#limitations-and-non-goals-v1)")
    assert PIN_END_V1_1010.endswith("(`DESIGN.md` 5.2, 7, 8.1, 8.3 and 10).")
    save, save_then = _paragraph(text, SAVE_LEAD), _paragraph(then, SAVE_LEAD)
    assert save == save_then.replace(SAVE_CUT_V1_1010, "", 1) != save_then
    assert save.endswith(SAVE_END_V1_1010 + " (`DESIGN.md` 8.3 and 10).")
    assert save.count("ranks the tasks by what each would save a day if a route at that cost served all its calls") == 1
    assert [(cut, head) for cut, head, _ in DROPPED_V1_1010] == [(PIN_CUT_V1_1010, "### 5.2 "),
                                                                 (PIN_CUT_V1_1010, "## 7. "),
                                                                 (SAVE_CUT_V1_1010, "### 8.3 ")]
    for cut, head, phrase in DROPPED_V1_1010:
        part = design.split("\n" + head, 1)[1].split("\n## " if head.startswith("## ") else "\n### ", 1)[0]
        assert part.count(phrase) >= 1, phrase
    # every link target the section held at b7b2d24 is still in README (tests/test_readme_trim.py)
    assert lost_links(text) == [] and "#limitations-and-non-goals-v1" in LINKS_B7B2D24
    # the lead-in the promote example drops states no fact: the sentence it led keeps every word after it
    assert HOLD_CUT_V1_1010 not in text and without_v1_1010(text).count(HOLD_CUT_V1_1010) == 1
    assert _paragraph(text, HOLD_LEAD).count("so `promote` holds. A gap of 0.040 on 300 items, at five times the "
                                             "list cost per item, is not yet evidence that `demo/atlas-max` is "
                                             "better, and `promote` changed no route or file.") == 1


def test_only_the_stated_words_changed():
    assert [len(s) for s in SWAPS_V1_1010] == [2, 2, 2, 2]
    (s_old, s_new), (p_old, p_new), (h_old, h_new), (v_old, v_new) = SWAPS_V1_1010
    assert s_new == s_old[:-1] + " " + LOCKS_V1_1010 + "\n" and s_old == STEP9_END_V1_1009
    assert p_old == PIN_END_V1_1010 + PIN_V1_1009 + "\n" and p_new == PIN_END_V1_1010 + PIN_V1_1010 + "\n"
    assert PIN_V1_1009.count(PIN_CUT_V1_1010) == 1 and PIN_V1_1009.count("not one the router makes from the prompt") == 1
    assert PIN_V1_1010.count("not one the router makes from the prompt") == 1
    assert h_old.replace(HOLD_CUT_V1_1010, "A gap", 1) == h_new
    assert v_old.replace(SAVE_CUT_V1_1010, "", 1) == v_new
    assert GROWN_V1_1010 == (_bytes(LOCKS_V1_1010) + 1 - (_bytes(PIN_V1_1009) - _bytes(PIN_V1_1010))
                             - (_bytes(HOLD_CUT_V1_1010) - 5) - _bytes(SAVE_CUT_V1_1010))
    assert GROWN_V1_1010 == 326 - (255 - 132) - 39 - 95 == 69
    for words in (LOCKS_V1_1010, PIN_V1_1010, HOLD_CUT_V1_1010, SAVE_CUT_V1_1010):
        assert words.isascii() and not any(d in words for d in NO_DASH)
    # on README.md (row T149, review iter-965 nit 3): v1.1010's README, v1.1022's bytes, and v1.1009's differ in
    # four lines, each swap biting once on a line of its own; with the two sha256 pins, v1.1010 changed no other
    # word (review iter-1005 nit 1)
    text = _read(README)
    now, then = without_v1_1023(text), without_v1_1010(text)
    assert hashlib.sha256(now.encode("utf-8")).hexdigest() == README_SHA256_V1_1022
    assert hashlib.sha256(then.encode("utf-8")).hexdigest() == README_SHA256_V1_1009
    old_lines, new_lines = then.split("\n"), now.split("\n")
    assert len(old_lines) == len(new_lines)
    changed = [(a, b) for a, b in zip(old_lines, new_lines) if a != b]
    used = []
    for a, b in changed:
        [k] = [k for k, (old, new) in enumerate(SWAPS_V1_1010)
               if a.count(old.rstrip("\n")) == 1 and a.replace(old.rstrip("\n"), new.rstrip("\n"), 1) == b]
        used.append(k)
    assert len(changed) == 4 and sorted(used) == [0, 1, 2, 3]


def test_the_section_holds_the_stated_bytes():
    text = _read(README)
    assert size(without_v1_1010(text), PRODUCTION) == SECTION_V1_1009
    # from v1.1023 (row OUT4b) less GROWN_V1_1023, the promote paragraph's change (tests/test_readme_promote_rotated_v1_1023.py)
    assert size(text, PRODUCTION) - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_1009 + GROWN_V1_1010 == SECTION_V1_1010
    assert size(text, PRODUCTION) <= PRODUCTION_CAP
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_1010 == ROOM_V1_1010 and PRODUCTION_CAP_V1_629 == 30_000


def test_the_readme_less_v1_1010_has_v1_1009_s_bytes_and_every_transcript_its_own():
    text = _read(README)
    assert hashlib.sha256(without_v1_1010(text).encode("utf-8")).hexdigest() == README_SHA256_V1_1009
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_1010(text)) != []
    assert _bytes(text) - _bytes(without_v1_1010(text)) == GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077  # with v1.1023's (row OUT4b)
    # without_v1_1000 reads through without_v1_1010, so it still gives v1.999's bytes
    assert hashlib.sha256(without_v1_1000(text).encode("utf-8")).hexdigest() == README_SHA256_V1_999


def test_without_v1_1010_returns_a_text_without_the_words_as_it_is():
    text = _read(README)
    assert without_v1_1010(without_v1_1010(text)) == without_v1_1010(text) != text
    assert without_v1_1010("no such words") == "no such words"


# --- DESIGN, CHANGELOG and the Status line ------------------------------------------------------------------------

ITEM = '- v1.1010 README stale lock options (row CAL7c, row CAL7 split; 5.2 v1.641, v1.654 and v1.869, 7 v1.639, 8.3 v1.645, 10 v1.1008 and v1.1009): from v1.1008 `calibrate --take-stale-lock` takes over a lock file naming an ended process of this host, and from v1.1009 `--stale-lock-after SECONDS` one unmodified for more than SECONDS seconds, whatever host it names (10 v1.1008 and v1.1009), so a scheduled run need not wait for a person to remove a killed run\'s lock, but README named neither option, so a scheduler found them only in 10 and `calibrate --help`, nor where they are unsafe. From v1.1010 step 9 of `## Running it in production`\'s list, the step on a schedule, ends with one sentence after its lesson link: "`calibrate --take-stale-lock` takes over a stats file\'s lock naming an ended process of this host, and `--stale-lock-after SECONDS` one unmodified for over SECONDS, set above the longest run plus the hosts\' clock gap; give hosts or containers of one name on a shared volume a host name each, or leave `--take-stale-lock` off." It names v1.1008\'s case, v1.1009\'s age with the margin 10 v1.1009 a live run\'s LOCK asks of it, and v1.1008 limits\' unsafe case, hosts or containers of one host name that share the stats file\'s volume, with its remedy, a host name each or the option left off. For room three paragraphs lose words. The pin paragraph\'s last sentence (v1.641) becomes "A pin is the caller\'s choice for one call, not one the router makes from the prompt ([Limitations](#limitations-and-non-goals-v1)).", keeping the section\'s one link to Limitations and dropping `it gives up that bullet\'s fallback, while a cascade pin keeps its hand-up`: the paragraph still says a pinned call runs with no fallback, v1.641\'s item (above) states the rest ("which gives up the fallback that bullet names while a cascade pin keeps its hand-up") and 7 v1.639 keeps it ("A cascade pin runs as a cascade entry"). The sentence on `report --opportunities` (v1.654) drops `each saving is hypothetical, no return on what training, hosting or building that route costs`, which 8.3 v1.645\'s Hypothetical sub-bullet states ("nothing is set against what training, hosting or building that route costs, so it is no return on that cost"), while its words that each saving is what a task would save if a route at the target served all its calls stay. The paragraph after the `promote` transcript drops its lead-in `This hold is the point of the example: `, so its next sentence starts `A gap of 0.040`, a change of words with no fact dropped. So the section is 29,977 bytes, 23 under its cap, and v1.869\'s room sentence (above) is restated in place. Stated limits: the sentence names neither v1.1008\'s rename aside nor the two warning lines, which 10 v1.1008 and v1.1009 give. No package module, README transcript or evidence file changes. Tests: tests/test_readme_stale_lock_v1_1010.py.'
LINE = "- v1.1010 (2026-12-17): docs and tests (5.2, row CAL7c, row CAL7 split). README's `## Running it in production` step 9 says a scheduled `calibrate` takes over a killed run's lock file with `--take-stale-lock` or `--stale-lock-after SECONDS`, the age above the longest run plus the hosts' clock gap, and that hosts or containers of one name on a shared volume need a host name each or `--take-stale-lock` off; for room three paragraphs drop words 5.2, 7 and 8.3 state. No package module, README transcript or evidence file changes."
CLAUSE = "v1.1010, docs and tests: README's production step 9 names `calibrate --take-stale-lock` and `--stale-lock-after SECONDS` for a scheduled run, with the unsafe case and its remedy, and for room three paragraphs drop words DESIGN states (row CAL7c)"


def test_design_5_2_states_v1_1010_after_v1_956_and_restates_the_room():
    design = _read(DESIGN)
    lines = design.split("\n")
    [at] = [i for i, line in enumerate(lines) if line == ITEM]
    assert lines[at - 1].startswith("- v1.956 README live log reader (row LOG2b, ")
    assert lines[at + 1].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 2].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 3].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 4].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 5].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 6].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 7].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    five2 = design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    assert five2.count(ITEM) == 1 and ITEM.count(LOCKS_V1_1010) == 1
    assert ITEM.endswith(" Tests: tests/test_readme_stale_lock_v1_1010.py.") and ITEM.isascii()
    assert ITEM.count("`") % 2 == 0 and _bytes(ITEM) <= 6_000 and not any(d in ITEM for d in NO_DASH)
    assert ITEM.count(f"So the section is {SECTION_V1_1010:,} bytes, {ROOM_V1_1010} under its cap, and v1.869's "
                      "room sentence (above) is restated in place.") == 1
    assert sum(x.startswith("- v1.1010 ") for x in lines) == 1
    assert design.count("Room, as of v1.") == 1 and "Room, as of v1.956: " not in design
    # v1.1010's room sentence held until v1.1023 (row OUT4b) restated it with its own figures
    # (tests/test_readme_promote_rotated_v1_1023.py)
    assert "Room, as of v1.1010: " not in design and design.count("Room, as of v1.1041: ") == 1


def test_the_changelog_holds_v1_1010_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1010_and_the_status_line_leads_with_it until v1.1011 (row CAL8a),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_1010_and_its_clause_comes_second_in_the_status_line until v1.1014 (row CAL8b),
    # whose clause pushed v1.1009's off, so v1.1010's was the line's last, and
    # test_the_changelog_holds_v1_1010_and_its_clause_ends_the_status_line until v1.1015 (row CAL9), whose
    # clause pushed v1.1010's off
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    assert changelog[-195] == LINE
    assert changelog[-196].startswith("- v1.1009 (2026-12-17): ")
    assert sum(x.startswith("- v1.1010 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = _read(DESIGN).split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1010, " not in status and "(row CAL7c)" not in status  # from v1.1015 (row CAL9)
    assert "; v1.1009, " not in status and "(row CAL7b)" not in status  # from v1.1014 (row CAL8b)
    assert "; v1.1005, " not in status and "(row DOC112)" not in status  # v1.1010's clause pushed v1.1005's off
    assert "; v1.1006, " not in status and "(row CAL8)" not in status  # from v1.1011 (row CAL8a)
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
