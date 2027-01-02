"""DESIGN 5.2 v1.927 (row DEL1ic, part DEL1ic2): README's pair paragraph names `model-routing report --sides`.

From v1.926 `model-routing report --log PATH --sides` gives each row `pair_attempts` and the sums of the four side
token keys over its side records, and with `--current-prices REGISTRY` each side's cost (DESIGN 10 v1.926), but the
paragraph on routing a delegating harness's root and sub-agent models as a pair in `## Running it in production`
ended at `Executor.call_pair`, and 10 v1.926's Not in this version left the README's words to this row. From v1.927
the paragraph's first sentence gains, after `held and settled on your budgets`, the clause SIDES_CLAUSE_V1_927 (120
bytes), and its pointer names 8.3 too, 125 bytes more; the paragraph is 725 bytes, under the 750 v1.927 allows it.
The section had 30 bytes of room, so for room the paragraphs on `keep_records` and on the record format each drop a
clause DESIGN 8.2 or 8.1 states, as v1.895 did, 37 and 77 bytes fewer (SWAPS_V1_927, GROWN_V1_927 11 in all). The
section is 29,981 bytes, 19 of room, and DESIGN 5.2's one room sentence is restated in place. The README less v1.927's
words is v1.926's byte for byte (without_v1_927), and every README transcript keeps its bytes. A docs slice: no
package module changes.

From v1.928 (row DOC99, review iter-865 should-fix 1) the clause names the option with its argument, `--current-prices
REGISTRY` (tests/test_readme_current_prices_v1_928.py), so these tests read v1.927's README, the README less v1.928's
words (without_v1_928), and the room sentence and the 5.2 neighbours are v1.928's.
"""

import hashlib
import re
from pathlib import Path

from model_routing.cli import _build_parser
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import (CONSISTENCY_LEAD, DEPTH_LEAD, FORMAT_LEAD, FORMAT_V1_926, FORMAT_V1_927, GROWN_V1_927,
                              KEEP_V1_926, KEEP_V1_927, MONITOR_LEAD, PAIR_LEAD, PAIR_V1_926, PAIR_V1_927,
                              README_SHA256_V1_921, README_SHA256_V1_926, SIDES_CLAUSE_V1_927, SWAPS_V1_927,
                              without_v1_922, without_v1_927)
from test_readme_trim import GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, without_v1_928  # v1.928 (row DOC99)
from test_report_deadline_cut import cli
from test_report_sides import SIDE_KEYS
from test_report_sides_cli import COST_KEYS, pair_file, registry_file, table

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_926, SECTION_V1_927, ROOM_V1_927 = 29_970, 29_981, 19
PAIR_BYTES_V1_926, PAIR_BYTES_V1_927, PAIR_CAP_V1_927 = 600, 725, 750
ANCHOR = "research/production-lessons.md#the-orchestrator-gets-the-strong-model-the-readers-can-be-cheap"
COMMAND = "model-routing report --log PATH --sides"
KEEP_DROP = ", and without a path it raises `ValueError`"
FORMAT_DROP = ", with its JSON type, the records that carry it and the version that added it"
# the dropped clause, its paragraph's pointer that names the DESIGN place, that place's heading, the bullet there that
# states it and its phrase
DROPPED_V1_927 = (
    (MONITOR_LEAD, KEEP_DROP, "(`DESIGN.md` 8.2)", "### 8.2 ", "- v1.656 `keep_records` (row PROD1b): ",
     "`keep_records=False` without a path would keep no record anywhere, so the constructor raises `ValueError`"),
    (FORMAT_LEAD, FORMAT_DROP, "(`DESIGN.md` 8.1)", "### 8.1 ", "- v1.658 the record format (row LOG1): ",
     "with its JSON type, the records that carry it and the version that added it"),
)
SIDES = ("root_input_tokens", "root_output_tokens", "leaf_input_tokens", "leaf_output_tokens")
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
CODE = re.compile(r"`([^`]+)`")
NO_DASH = ("\u2013", "\u2014")


def _readme():
    # from v1.928 (row DOC99): v1.927's README, the clause's option without its argument
    return without_v1_928(README.read_text(encoding="utf-8"))


def _design():
    return DESIGN.read_text(encoding="utf-8")


def _bytes(words):
    return len(words.encode("utf-8"))


def _paragraph(text, lead):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(lead)]
    return found


def _subsection(design, heading):
    body = design.split("\n" + heading, 1)[1]
    return body.split("\n### ", 1)[0].split("\n## ", 1)[0]


# --- the README words -------------------------------------------------------------------------------------------

def test_the_pair_paragraph_names_the_command_and_what_it_adds():
    text = _readme()
    pair, before = _paragraph(text, PAIR_LEAD), _paragraph(without_v1_927(text), PAIR_LEAD)
    assert pair.count(PAIR_V1_927) == 1 and PAIR_V1_926 not in pair and before.count(PAIR_V1_926) == 1
    assert pair == before.replace(PAIR_V1_926, PAIR_V1_927, 1)
    assert pair.count(", held and settled on your budgets" + SIDES_CLAUSE_V1_927 + " (`DESIGN.md` 4.3, 5.2, 7, 8.3 "
                      "and 10). ") == 1
    assert pair.count("`" + COMMAND + "` adds columns summing the four and, with `--current-prices`, each side's "
                      "cost") == 1
    old = CODE.findall(before)
    assert CODE.findall(pair) == old[:old.index("Executor.call_pair") + 1] + [COMMAND, "--current-prices"] + \
        old[old.index("Executor.call_pair") + 1:]
    assert pair.count("](") == 1 and pair.endswith(f"]({ANCHOR}).")


def test_the_paragraph_keeps_the_four_side_keys_alone_and_its_new_cap():
    text = _readme()
    pair = _paragraph(text, PAIR_LEAD)
    assert _bytes(pair) == PAIR_BYTES_V1_927 <= PAIR_CAP_V1_927
    assert _bytes(_paragraph(without_v1_927(text), PAIR_LEAD)) == PAIR_BYTES_V1_926
    # the clause's `the four` are the four side keys the sentence names, and no other paragraph names them (v1.680)
    assert all(pair.count(f"`{key}`") == 1 for key in SIDES)
    assert pair.index("`leaf_output_tokens`") < pair.index(SIDES_CLAUSE_V1_927)
    assert not any(key in text.replace(pair, "", 1) for key in SIDES)


def test_only_the_stated_wordings_changed():
    assert SWAPS_V1_927 == ((KEEP_V1_926, KEEP_V1_927), (FORMAT_V1_926, FORMAT_V1_927), (PAIR_V1_926, PAIR_V1_927))
    assert FORMAT_V1_927 == FORMAT_V1_926.replace(FORMAT_DROP, "", 1)
    assert KEEP_V1_927 == (KEEP_V1_926.replace(KEEP_DROP, "", 1)
                           .replace("(`load_records(path)` or `--log PATH`)", "through `load_records(path)` or "
                                    "`--log PATH`", 1))
    deltas = [_bytes(new) - _bytes(old) for old, new in SWAPS_V1_927]
    assert deltas == [-37, -77, 125] and sum(deltas) == GROWN_V1_927 == 11
    assert (_bytes(KEEP_DROP), _bytes(FORMAT_DROP), _bytes(SIDES_CLAUSE_V1_927)) == (43, 77, 120)
    for _, words in SWAPS_V1_927:
        assert words.isascii() and "\n" not in words and "v1." not in words
        assert not any(d in words for d in NO_DASH)
        assert words.count("`") % 2 == 0


def test_the_command_and_the_option_are_the_parser_s():
    parser = _build_parser()
    [sub] = [a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction"]
    options = {o for a in sub.choices["report"]._actions for o in a.option_strings}
    assert {"--log", "--sides", "--current-prices"} <= options
    # from v1.928 (row DOC99, review iter-865 should-fix 1): the option takes one argument, shown as REGISTRY
    [prices] = [a for a in sub.choices["report"]._actions if "--current-prices" in a.option_strings]
    assert (prices.metavar, prices.nargs) == ("REGISTRY", None)


def test_the_command_adds_columns_summing_the_four(tmp_path):
    log = pair_file(tmp_path)
    code, out, err = cli(["report", "--log", log, "--sides"])
    assert (code, err) == (0, "")
    header, rows = table(out)
    plain = table(cli(["report", "--log", log])[1])[0]
    assert header == plain + SIDE_KEYS and SIDE_KEYS[1:] == list(SIDES)
    assert sum(int(row["root_input_tokens"]) for row in rows.values()) == 2400  # 1200 on each of two answers


def test_with_current_prices_it_adds_each_side_s_cost(tmp_path):
    log, reg = pair_file(tmp_path), registry_file(tmp_path)
    code, out, err = cli(["report", "--log", log, "--sides", "--current-prices", reg])
    assert (code, err) == (0, "")
    header, rows = table(out)
    at = header.index("leaf_output_tokens")
    assert header[at + 1:at + 4] == COST_KEYS == ["root_cost_usd", "leaf_cost_usd", "unpriced_pair_attempts"]
    assert all(row["root_cost_usd"] != "n/a" for row in rows.values())


def test_the_dropped_clauses_are_gone_and_stated_where_their_pointers_name():
    text, design = _readme(), _design()
    for lead, clause, pointer, heading, owner, phrase in DROPPED_V1_927:
        now, before = _paragraph(text, lead), _paragraph(without_v1_927(text), lead)
        assert clause not in now and before.count(clause) == 1, clause
        assert now.count(pointer) == 1 and heading.strip("# ").rstrip() in pointer, pointer
        # stated in a behavioural bullet of that place, not only in v1.927's own README history bullet
        [stated] = [line for line in _subsection(design, heading).split("\n")
                    if phrase in line and not line.startswith("- v1.927 ")]
        assert stated.startswith(owner) and stated.count(phrase) == 1, phrase
    assert _paragraph(text, MONITOR_LEAD).endswith(KEEP_V1_927)
    assert _paragraph(text, FORMAT_LEAD).count("two tables list every key an attempt record or " + FORMAT_V1_927 +
                                               " holds no other key (`DESIGN.md` 8.1).") == 1


def test_the_paragraphs_keep_their_places():
    text = _readme()
    found = paragraphs(text, PRODUCTION)
    [at] = [i for i, p in enumerate(found) if p.startswith(PAIR_LEAD)]
    assert found[at - 1].startswith(CONSISTENCY_LEAD) and found[at + 1].startswith(DEPTH_LEAD)
    assert [p[:60] for p in found] == [p[:60] for p in paragraphs(without_v1_927(text), PRODUCTION)]


def test_the_section_holds_the_stated_room():
    text = _readme()
    assert size(without_v1_927(text), PRODUCTION) == SECTION_V1_926
    assert size(text, PRODUCTION) == SECTION_V1_926 + GROWN_V1_927 == SECTION_V1_927 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_927 == ROOM_V1_927


def test_the_readme_less_v1_927_has_v1_926s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_927(text).encode("utf-8")).hexdigest() == README_SHA256_V1_926
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_927(text)) != []
    assert len(text.encode("utf-8")) - len(without_v1_927(text).encode("utf-8")) == GROWN_V1_927
    # without_v1_922 reads through without_v1_927, so it still gives v1.921's bytes
    assert hashlib.sha256(without_v1_922(text).encode("utf-8")).hexdigest() == README_SHA256_V1_921


def test_without_v1_927_returns_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_927(without_v1_927(text)) == without_v1_927(text) != text
    assert without_v1_927("no such words") == "no such words"


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_5_2_states_v1_927_after_v1_909_and_restates_the_room():
    design = _design()
    lines = design.split("\n")
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.927 README pair side sums (row DEL1ic, part "
                                                                  "DEL1ic2; ")]
    assert lines[at - 1].startswith("- v1.909 README procedure time left (row DOC89; ")
    assert lines[at + 1].startswith("- v1.928 README current prices argument (row DOC99, ")  # from v1.928
    assert lines[at + 3].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 4].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 5].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 6].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 7].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 8].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 9].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 10].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 11].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 12].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    five2 = design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    bullet = lines[at]
    assert five2.count(bullet) == 1
    for words in ("from v1.926 `model-routing report --log PATH --sides` gives each row `pair_attempts` and the sums "
                  "of those four keys over its side records",
                  "and 10 v1.926's Not in this version leaves the README's words on it to this row",
                  "gains a clause of 120 bytes, its semicolon included: `model-routing report --log PATH --sides` adds "
                  "columns summing the four and, with `--current-prices`, each side's cost;",
                  "and its pointer names 8.3 too, as `4.3, 5.2, 7, 8.3 and 10`, 125 bytes more in all",
                  "The paragraph is then 725 bytes, over the 600 that v1.680 held it to, so from v1.927 it is at most "
                  "750 bytes",
                  "stays the one paragraph of README that names the four side keys (v1.680)",
                  "each checked against the code's parser by a test",
                  "the first drops that without a path it raises `ValueError`",
                  "37 bytes fewer, which 8.2 v1.656 states",
                  "(77 bytes), which 8.1 v1.658 states of its two tables",
                  "So the section is 29,981 bytes, 125 more and 114 fewer, 19 under its cap",
                  "v1.869's room sentence (above) is restated in place.",
                  "comes before the one on the delegation depth",
                  "Stated limits: the clause keeps 10 v1.926's detail unsaid",
                  "No package module, README transcript or evidence file changes."):
        assert bullet.count(words) == 1, words
    assert bullet.endswith(" Tests: tests/test_readme_report_sides_v1_927.py.") and bullet.isascii()
    assert bullet.count("`") % 2 == 0 and "``" not in bullet
    assert _bytes(bullet) <= 6_000 and not any(d in bullet for d in NO_DASH)
    for _, _, _, _, _, phrase in DROPPED_V1_927:
        assert bullet.count(phrase) == 1, phrase
    assert 600 + 125 == PAIR_BYTES_V1_927 and 29_970 + 125 - 37 - 77 == SECTION_V1_927
    assert design.count("Room, as of v1.") == 1
    # from v1.928 (row DOC99) the one room sentence is v1.928's (tests/test_readme_current_prices_v1_928.py)
    assert "Room, as of v1.927: " not in design
    assert design.count(f"Room, as of v1.1041: `## Running it in production` is {SECTION_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035:,} of "
                        f"its {PRODUCTION_CAP:,}-byte cap (v1.1041), {ROOM_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + PRODUCTION_CAP - PRODUCTION_CAP_V1_629:,} bytes of room, which "
                        "the README words of later rows share.") == 1


def test_design_10_v1_926_points_to_v1_927():
    design = _design()
    [bullet] = [line for line in design.split("\n")
                if line.startswith("  - v1.926 `report --log PATH --sides` (row DEL1ic, part DEL1ic1, ")]
    # `had` and `at v1.926` from v1.928 (row DOC99, review iter-865 nit 2)
    assert bullet.endswith(" Not in this version: README naming the option (row DEL1ic, part DEL1ic2), since "
                           "`## Running it in production` had 30 bytes left under its 30,000-byte cap at v1.926 (from "
                           "v1.927 the section's pair paragraph names it, 5.2 v1.927; pointer added at v1.927, row "
                           "DEL1ic2; `had` and `at v1.926` from v1.928, row DOC99).")


def test_the_changelog_holds_v1_927_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_927_and_its_clause_ends_the_status_line until v1.932 (row DOC102), whose
    # clause pushed it off
    # named test_the_changelog_holds_v1_927_and_its_clause_comes_second_in_the_status_line until v1.931 (row
    # DOC101), whose clause pushed v1.926's off
    # named test_the_changelog_ends_with_v1_927_and_the_status_line_leads_with_it until v1.928 (row DOC99), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-276]
    assert last.startswith("- v1.927 (2026-12-12): docs and tests (5.2, 10, row DEL1i, part DEL1ic2). README's pair "
                           "paragraph in `## Running it in production` names `model-routing report --log PATH "
                           "--sides`, ")
    assert last.count("which adds columns summing the four side token keys and, with `--current-prices`, each side's "
                      "cost (10 v1.926)") == 1
    assert last.count("for room the paragraphs on `keep_records` and on the record format each drop a clause that "
                      "8.2 or 8.1 states") == 1
    assert last.endswith(" No package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and _bytes(last) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.927 ") for line in changelog) == 1
    assert changelog[-277].startswith("- v1.926 (2026-12-12): ")
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.928 (row DOC99)
    assert "; v1.927, " not in status and "(row DEL1ic2)" not in status  # from v1.932 (row DOC102)
    # v1.927's clause pushed v1.922's (row ENSEMBLE4c) off, and v1.928's v1.923's (row DEL1ia); the line's last
    # clause is the one the endswith below names
    assert "; v1.922, " not in status and "(row ENSEMBLE4c)" not in status
    assert "; v1.923, " not in status and "(row DEL1ia)" not in status
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
