"""DESIGN 5.2 v1.928 (row DOC99, review iter-865 should-fix 1): README's `--sides` clause names the option's argument.

v1.927's clause in the pair paragraph of `## Running it in production` named `--current-prices` with no argument, the
one place README names the option, while the option takes a registry file (DESIGN 10 v1.729, its argument shown as
`REGISTRY`), so `model-routing report --log PATH --sides --current-prices`, typed from the clause, is refused by the
parser. From v1.928 the clause names `--current-prices REGISTRY` (SWAPS_V1_928, GROWN_V1_928, 9 bytes): the paragraph
is 734 bytes, under v1.927's 750, and the section 29,990, 10 of room, and DESIGN 5.2's one room sentence is restated
in place. The README less v1.928's words is v1.927's byte for byte (without_v1_928), and every README transcript
keeps its bytes. Two of v1.927's DESIGN statements are made exact too (review iter-865 nits 1 and 2). A docs slice: no
package module changes.
"""

import hashlib
import re
from pathlib import Path

from model_routing.cli import _build_parser
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, paragraphs, size
from test_readme_trim import (GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, PAIR_LEAD, PAIR_V1_927, PRICES_V1_927, PRICES_V1_928,
                              README_SHA256_V1_926, README_SHA256_V1_927, SIDES_CLAUSE_V1_927, SWAPS_V1_928,
                              without_v1_927, without_v1_928)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence
from test_report_deadline_cut import cli
from test_report_sides_cli import pair_file, registry_file

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SECTION_V1_927, SECTION_V1_928, ROOM_V1_928 = 29_981, 29_990, 10
PAIR_BYTES_V1_927, PAIR_BYTES_V1_928, PAIR_CAP = 725, 734, 750
COMMAND = "model-routing report --log PATH --sides"
OPTION, ARGUMENT = "--current-prices", "REGISTRY"
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
NO_DASH = ("\u2013", "\u2014")


def _readme():
    return README.read_text(encoding="utf-8")


def _design():
    return DESIGN.read_text(encoding="utf-8")


def _bytes(words):
    return len(words.encode("utf-8"))


def _pair(text):
    [found] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(PAIR_LEAD)]
    return found


def _report_option(name):
    parser = _build_parser()
    [sub] = [a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction"]
    [action] = [a for a in sub.choices["report"]._actions if name in a.option_strings]
    return parser, action


# --- the README words -------------------------------------------------------------------------------------------

def test_the_clause_names_the_option_with_its_argument():
    text = _readme()
    pair, before = _pair(text), _pair(without_v1_928(text))
    assert pair.count(PRICES_V1_928) == 1 and PRICES_V1_927 not in pair and before.count(PRICES_V1_927) == 1
    assert pair == before.replace(PRICES_V1_927, PRICES_V1_928, 1)
    assert pair.count("`" + COMMAND + "` adds columns summing the four and, with `" + OPTION + " " + ARGUMENT +
                      "`, each side's cost (`DESIGN.md` 4.3, 5.2, 7, 8.3 and 10). ") == 1
    # still the one place README names the option, now always with its argument
    assert text.count(OPTION) == 1 and text.count("`" + OPTION + " " + ARGUMENT + "`") == 1


def test_the_argument_is_the_parser_s():
    _, action = _report_option(OPTION)
    assert (action.metavar, action.nargs, action.default) == (ARGUMENT, None, None)
    _, sides = _report_option("--sides")
    assert sides.nargs == 0  # a flag: the clause's command gives it no argument


def test_the_clause_s_command_parses_and_without_its_argument_is_refused(tmp_path):
    words = (COMMAND + " " + OPTION + " " + ARGUMENT).split(" ")
    parser, _ = _report_option(OPTION)
    args = parser.parse_args(words[1:])
    assert (args.log, args.sides, args.current_prices) == (["PATH"], True, ARGUMENT)  # --log may be given again
    # v1.927's words, the option with no argument, on a real log: the CLI refuses them before reading it
    log = pair_file(tmp_path)
    code, out, err = cli(["report", "--log", log, "--sides", OPTION])
    assert (code, out) == (2, "") and f"argument {OPTION}: expected one argument" in err
    code, out, err = cli(["report", "--log", log, "--sides", OPTION, registry_file(tmp_path)])
    assert (code, err) == (0, "") and "root_cost_usd" in out


def test_only_the_stated_wording_changed():
    assert SWAPS_V1_928 == ((PRICES_V1_927, PRICES_V1_928),)
    assert PRICES_V1_928 == PRICES_V1_927.replace(f"`{OPTION}`", f"`{OPTION} {ARGUMENT}`", 1) != PRICES_V1_927
    assert SIDES_CLAUSE_V1_927.endswith(PRICES_V1_927) and PAIR_V1_927.count(PRICES_V1_927) == 1
    assert GROWN_V1_928 == _bytes(" " + ARGUMENT) == 9
    for words in (PRICES_V1_927, PRICES_V1_928):
        assert words.isascii() and "\n" not in words and "v1." not in words
        assert not any(d in words for d in NO_DASH) and words.count("`") == 2


def test_the_section_names_other_value_options_with_theirs():
    # the DESIGN bullet's two examples: options of the section that take a value, named with it
    text = _readme()
    section = text.split("\n## Running it in production\n", 1)[1].split("\n## ", 1)[0]
    for words in ("`--log PATH", "`--stats FILE"):
        assert words in section, words


def test_the_section_and_the_paragraph_hold_the_stated_bytes():
    text = _readme()
    assert size(without_v1_928(text), PRODUCTION) == SECTION_V1_927
    # from v1.953 (row LOG3b) less GROWN_V1_953, its write-errors sentence and the three clauses it drops for room
    assert size(text, PRODUCTION) - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_927 + GROWN_V1_928 == SECTION_V1_928 <= PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_928 == ROOM_V1_928
    assert _bytes(_pair(without_v1_928(text))) == PAIR_BYTES_V1_927
    assert _bytes(_pair(text)) == PAIR_BYTES_V1_927 + GROWN_V1_928 == PAIR_BYTES_V1_928 <= PAIR_CAP


def test_the_readme_less_v1_928_has_v1_927s_bytes_and_every_transcript_its_own():
    text = _readme()
    assert hashlib.sha256(without_v1_928(text).encode("utf-8")).hexdigest() == README_SHA256_V1_927
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_928(text)) != []
    assert len(text.encode("utf-8")) - len(without_v1_928(text).encode("utf-8")) == GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980  # from v1.953
    # without_v1_927 reads through without_v1_928, so it still gives v1.926's bytes
    assert hashlib.sha256(without_v1_927(text).encode("utf-8")).hexdigest() == README_SHA256_V1_926
    assert len(text.encode("utf-8")) - len(without_v1_927(text).encode("utf-8")) == GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980  # from v1.953


def test_without_v1_928_returns_a_text_without_the_words_as_it_is():
    text = _readme()
    assert without_v1_928(without_v1_928(text)) == without_v1_928(text) != text
    assert without_v1_928("no such words") == "no such words"


# --- DESIGN and CHANGELOG ---------------------------------------------------------------------------------------

def test_design_5_2_states_v1_928_after_v1_927_and_restates_the_room():
    design = _design()
    lines = design.split("\n")
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.928 README current prices argument (row "
                                                                  "DOC99, review iter-865 should-fix 1 and nits 1 and "
                                                                  "2; 5.2 v1.927, 10 v1.729 and v1.926): ")]
    assert lines[at - 1].startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")
    assert lines[at + 1].startswith("- v1.950 README price check argument (row DOC103, ")  # from v1.950
    assert lines[at + 2].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 3].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 4].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 5].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 6].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 7].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 8].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 9].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 10].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 11].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    five2 = design.split("\n### 5.2 ", 1)[1].split("\n### 5.3 ", 1)[0]
    bullet = lines[at]
    assert five2.count(bullet) == 1
    for words in ("names `--current-prices` with no argument, the one place README names the option",
                  "(10 v1.729, its argument shown as `REGISTRY`)",
                  "`model-routing report --log PATH --sides --current-prices`, is refused by the parser",
                  "as `--log PATH` and `--stats FILE`",
                  "From v1.928 the clause names the option as `--current-prices REGISTRY`, 9 bytes more",
                  "the paragraph is 734 bytes, under the 750 v1.927 allows it, and the section 29,990, 10 under its cap",
                  "v1.869's room sentence (above) is restated in place.",
                  "Stated limits name `pair_attempts`, the count the five columns open with (review iter-865 nit 1)",
                  "says its 30 bytes of room were v1.926's (nit 2)",
                  "No package module, README transcript or evidence file changes."):
        assert bullet.count(words) == 1, words
    assert bullet.endswith(" Tests: tests/test_readme_current_prices_v1_928.py.") and bullet.isascii()
    assert bullet.count("`") % 2 == 0 and "``" not in bullet
    assert _bytes(bullet) <= 6_000 and not any(d in bullet for d in NO_DASH)
    assert PAIR_BYTES_V1_927 + 9 == PAIR_BYTES_V1_928 and SECTION_V1_927 + 9 == SECTION_V1_928
    assert design.count("Room, as of v1.") == 1 and "Room, as of v1.927: " not in design
    # from v1.953 (row LOG3b): the sentence restated with v1.953's figures
    assert design.count(f"Room, as of v1.1041: `## Running it in production` is {SECTION_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035:,} of its "
                        f"{PRODUCTION_CAP:,}-byte cap (v1.1041), {ROOM_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + PRODUCTION_CAP - PRODUCTION_CAP_V1_629:,} bytes of room, which the README words "
                        "of later rows share.") == 1


def test_design_5_2_v1_927_s_stated_limits_name_pair_attempts():
    [bullet] = [line for line in _design().split("\n")
                if line.startswith("- v1.927 README pair side sums (row DEL1ic, part DEL1ic2; ")]
    limits = bullet.split(" Stated limits: ", 1)[1]
    assert limits.startswith("the clause keeps 10 v1.926's detail unsaid: the five columns open with `pair_attempts`, "
                             "a count and not a sum (named here from v1.928, row DOC99), the side records `report` "
                             "sums include those of `.call_delegated` given a `harness` (8.3 v1.924), ")
    assert bullet.count("`pair_attempts`") == 2  # its opening names it too


def test_design_10_v1_926_gives_its_room_as_v1_926_s():
    [bullet] = [line for line in _design().split("\n")
                if line.startswith("  - v1.926 `report --log PATH --sides` (row DEL1ic, part DEL1ic1, ")]
    assert bullet.endswith(" since `## Running it in production` had 30 bytes left under its 30,000-byte cap at "
                           "v1.926 (from v1.927 the section's pair paragraph names it, 5.2 v1.927; pointer added at "
                           "v1.927, row DEL1ic2; `had` and `at v1.926` from v1.928, row DOC99).")
    assert "has 30 bytes left" not in _design()


def test_the_changelog_holds_v1_928_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_928_and_its_clause_ends_the_status_line until v1.933 (row DOC100), whose
    # clause pushed it off
    # named test_the_changelog_holds_v1_928_and_its_clause_comes_second_in_the_status_line until v1.932 (row
    # DOC102), whose clause pushed v1.927's off
    # named test_the_changelog_ends_with_v1_928_and_the_status_line_leads_with_it until v1.929 (row DOC98), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-277]
    assert last.startswith("- v1.928 (2026-12-12): docs and tests (5.2, 10, row DOC99, review iter-865 should-fix 1). "
                           "README's pair paragraph names the `--current-prices` option of `model-routing report "
                           "--sides` with its argument, `--current-prices REGISTRY`, so the command as written parses "
                           "(10 v1.729); ")
    assert last.count("5.2 v1.927's Stated limits name `pair_attempts` and 10 v1.926's Not in this version gives its "
                      "room as v1.926's.") == 1
    assert last.endswith(" No package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and _bytes(last) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.928 ") for line in changelog) == 1
    assert changelog[-278].startswith("- v1.927 (2026-12-12): ")
    status = _design().split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.928, " not in status and "(row DOC99)" not in status  # from v1.933 (row DOC100)
    # v1.928's clause pushed v1.923's (row DEL1ia) off, and v1.929's (row DOC98) v1.924's; the line's last clause is
    # the one the endswith below names
    assert "; v1.927, " not in status and "(row DEL1ic2)" not in status  # from v1.932 (row DOC102)
    assert "; v1.923, " not in status and "(row DEL1ia)" not in status
    assert "; v1.924, " not in status and "(row DOC97)" not in status
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
