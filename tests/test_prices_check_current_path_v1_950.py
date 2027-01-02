"""DESIGN 5.2 v1.950 (row DOC103, review iter-872 should-fix 1 and nits 1 to 3): `prices --check --current PATH`.

README's price-check sentence (DESIGN 5.2 v1.731) and the lesson on falling prices in research/production-lessons.md
named the `--current` option of `model-routing prices --check` with the argument `FILE`, while the parser shows it as
`PATH` (DESIGN 10 v1.730). From v1.950 both name `--current PATH`, in the same bytes, so `## Running it in production`
keeps its 29,990; the README less v1.950's word is v1.949's byte for byte (without_v1_950), the note less v1.950's and
v1.933's words is v1.932's, and no text file of the worktree names the option with `FILE` but CHANGELOG.md's v1.730
line. DESIGN 10 v1.730's item points to both, and 5.2 v1.731's clause is restated in place. A docs slice: no package
module, README transcript or evidence file changes.
"""

import hashlib
import re
from pathlib import Path

from model_routing.cli import _build_parser
from test_readme_production import PRODUCTION, PRODUCTION_CAP_V1_629, size
from test_readme_trim import (CURRENT_V1_949, CURRENT_V1_950, GROWN_V1_950, README_SHA256_V1_949, SWAPS_V1_950,
                              without_v1_953,
                              without_v1_950)
from test_research_current_prices_v1_933 import worktree_text_files

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
NOTE = ROOT / "research" / "production-lessons.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
OPTION, ARGUMENT = "--current", "PATH"
OLD = OPTION + " " + "FILE"  # built, so this file does not name it
README_LEAD = "A scheduled job can check the prices themselves: "
NOTE_V1_949 = "and with `" + OLD + "` the tasks whose `select` primary differs at that file's prices"
NOTE_V1_950 = "and with `--current PATH` the tasks whose `select` primary differs at that file's prices"
NOTE_V1_933 = ("--current-prices REGISTRY", "--current-prices " + "FILE")  # v1.933's words and v1.932's
NOTE_SHA256_V1_949 = "b667fb2c08a1a09d952f701f698f756ec66192aac2d5d4a87956cf85590a9d7d"  # ce126bd's to e03b67a's (v1.933's)
NOTE_SHA256_V1_932 = "9ff26542e2f27ddf9c3dc709da9babb8940a626a8c7cc9a265feb5aef3521a65"  # 61220eb's to ce126bd's parent's
SECTION_V1_950 = 29_990
V1_730_LINE = "- v1.730 (2026-11-29): spec, code and tests (10, row PRICE1c). "
TRANSCRIPT = re.compile(r"```text\n.*?```", re.S)
NO_DASH = ("\u2013", "\u2014")


def _read(path):
    return path.read_text(encoding="utf-8")


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _prices_action(name):
    parser = _build_parser()
    [sub] = [a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction"]
    [action] = [a for a in sub.choices["prices"]._actions if name in a.option_strings]
    return sub.choices["prices"], action


def _note_line():
    text = _read(NOTE)
    lesson = text[text.index("\n### The price of a given score falls fast and unevenly"):]
    [line] = [x for x in lesson.splitlines() if x.startswith("- In this library: ")][:1]
    return line


# --- the parser, the README and the note ----------------------------------------------------------------------

def test_the_parser_shows_the_option_s_argument_as_path():
    prices, action = _prices_action(OPTION)
    assert (action.metavar, action.nargs, action.default) == (ARGUMENT, None, None)
    assert "[" + OPTION + " " + ARGUMENT + "]" in prices.format_usage() and OLD not in prices.format_usage()
    assert prices.parse_args(["--check", OPTION, "new.json"]).current == "new.json"
    assert _prices_action("--registry")[1].metavar == ARGUMENT  # the sentence names `--registry PATH` beside it


def test_the_readme_s_sentence_names_the_option_with_the_parser_s_argument():
    text = _read(README)
    [line] = [x for x in text.splitlines() if x.startswith(README_LEAD)]
    assert line.count(CURRENT_V1_950) == 1 and OLD not in text
    assert re.findall(r"`(--current [A-Z]+)`", line) == [OPTION + " " + ARGUMENT]
    assert line.count("`model-routing prices --check --registry PATH`") == 1
    assert SWAPS_V1_950 == ((CURRENT_V1_949, CURRENT_V1_950),) and CURRENT_V1_949.count(OLD) == 1


def test_the_note_names_the_option_with_the_parser_s_argument():
    line = _note_line()
    assert line.count(NOTE_V1_950) == 1 and OLD not in _read(NOTE)
    assert re.findall(r"`(--current [A-Z]+)`", line) == [OPTION + " " + ARGUMENT]


def test_the_readme_less_v1_950_has_v1_949_s_bytes_and_the_section_its_size():
    text = _read(README)
    assert _sha(without_v1_950(text)) == README_SHA256_V1_949 and GROWN_V1_950 == 0
    # from v1.953 (row LOG3b) on v1.952's bytes, since without_v1_950 reads through without_v1_953
    assert len(without_v1_953(text).encode("utf-8")) == len(without_v1_950(text).encode("utf-8"))
    assert TRANSCRIPT.findall(text) == TRANSCRIPT.findall(without_v1_950(text)) != []
    # from v1.953 (row LOG3b): the section is measured on the text less v1.953's words
    assert size(without_v1_953(text), PRODUCTION) == size(without_v1_950(text), PRODUCTION) == SECTION_V1_950 <= PRODUCTION_CAP_V1_629
    assert without_v1_950(without_v1_950(text)) == without_v1_950(text)  # a text with none of v1.950's words


def test_the_note_less_v1_950_s_and_v1_933_s_words_is_v1_932_s():
    # review iter-872 nit 3: v1.932's note pinned by its sha256, where v1.933's test checked a byte count alone
    text = _read(NOTE)
    assert text.count(NOTE_V1_950) == 1 and text.count(NOTE_V1_933[0]) == 1
    v1_949 = text.replace(NOTE_V1_950, NOTE_V1_949, 1)
    assert _sha(v1_949) == NOTE_SHA256_V1_949 and len(v1_949) == len(text)
    v1_932 = v1_949.replace(NOTE_V1_933[0], NOTE_V1_933[1], 1)
    assert _sha(v1_932) == NOTE_SHA256_V1_932


def test_no_text_file_of_the_worktree_names_the_option_with_file_but_v1_730_s_changelog_line():
    found = {}
    for path in worktree_text_files():
        n = path.read_text(encoding="utf-8", errors="replace").count(OLD)
        if n:
            found[path.relative_to(ROOT).as_posix()] = n
    assert found == {"CHANGELOG.md": 1}
    [line] = [x for x in _read(CHANGELOG).splitlines() if OLD in x]
    assert line.startswith(V1_730_LINE)


# --- DESIGN, CHANGELOG and Status -----------------------------------------------------------------------------

POINTER_V1_730 = (" README's price-check sentence (5.2 v1.731) and the lesson on falling prices in "
                  "research/production-lessons.md name the option `--current PATH` too, the argument as the parser "
                  "shows it, where until v1.950 they named the argument `FILE`, a name the parser does not give this "
                  "argument (pointer added at v1.950, row DOC103).")
RESTATED_V1_731 = ("that with `--current PATH` (the argument named `FILE` until v1.950, below) it lists each task whose "
                   "`select` primary differs at that file's prices;")
ITEM_HEAD = ("- v1.950 README price check argument (row DOC103, review iter-872 should-fix 1 and nits 1 to 3; 5.2 "
             "v1.731, 10 v1.729 and v1.730): ")


def _section(heading, end):
    design = _read(DESIGN)
    return design[design.index("\n" + heading):design.index("\n" + end)]


def test_design_10_v1_730_s_item_points_to_the_readme_and_the_note():
    ten = _section("## 10. ", "## 11. ").split("\n")
    [item] = [x for x in ten if x.startswith("- v1.730 `prices --check [--registry PATH] [--max-age-days N] "
                                                 "[--today DAY] [--current PATH ")]
    assert item.endswith("it writes no file." + POINTER_V1_730) and item.count(POINTER_V1_730) == 1
    assert item.isascii() and not any(d in item for d in NO_DASH) and len(item.encode("utf-8")) <= 6_000


def test_design_5_2_restates_v1_731_s_clause_and_states_v1_950_after_v1_928():
    lines = _section("### 5.2 ", "### 5.3 ").split("\n")
    [v1_731] = [x for x in lines if x.startswith("- v1.731 README price check (row PRICE1d, ")]
    assert v1_731.count(RESTATED_V1_731) == 1 and OLD not in v1_731
    [at] = [i for i, x in enumerate(lines) if x.startswith(ITEM_HEAD)]
    assert lines[at - 1].startswith("- v1.928 README current prices argument (row DOC99, ")
    assert lines[at + 1].startswith("- v1.953 README log write errors (row LOG3b; ")  # from v1.953 (row LOG3b)
    assert lines[at + 2].startswith("- v1.956 README live log reader (row LOG2b, ")  # from v1.956 (row LOG2b)
    assert lines[at + 3].startswith("- v1.1010 README stale lock options (row CAL7c, ")  # from v1.1010 (row CAL7c)
    assert lines[at + 4].startswith("- v1.1023 README rotated outcomes (row OUT4b, ")  # from v1.1023 (row OUT4b)
    assert lines[at + 5].startswith("- v1.1032 README stale lock words (row DOC114, ")  # from v1.1032 (row DOC114)
    assert lines[at + 6].startswith("- v1.1034 README savings caveat (row DOC115, ")  # from v1.1034 (row DOC115)
    assert lines[at + 7].startswith("- v1.1035 README savings caveat restored (row DOC116, ")  # from v1.1035 (row DOC116)
    assert lines[at + 8].startswith("- v1.1037 the savings note in the output (row OPP3; ")  # from v1.1037 (row OPP3)
    assert lines[at + 9].startswith("- v1.1041 README cap raised (row DOC117, ")  # from v1.1041 (row DOC117)
    assert lines[at + 10].startswith("- v1.668 self-consistency minimum (row JUDGE2b, ")
    item = lines[at]
    for words in ("names the `--current` option of `model-routing prices --check` with the argument `FILE`, while "
                  "the parser shows it as `PATH` (10 v1.730)",
                  "From v1.950 both name `--current PATH`, in the same bytes, so the section keeps its 29,990 bytes",
                  "v1.731's clause (above) is restated in place, and 10 v1.730's item points to both",
                  "10 v1.729's pointer of v1.933 says the argument `FILE` is a name the parser does not give that "
                  "argument",
                  "no text file of the worktree names the option with the argument `FILE` but CHANGELOG.md's v1.730 "
                  "line",
                  "and two tests of v1.933 named for what they check, "
                  "`test_no_text_file_of_the_worktree_names_the_option_with_file`, which walks the worktree pruning "
                  "the dirs it skips, and `test_the_note_names_registry_once_four_bytes_longer_than_with_file` (nits 2 "
                  "and 3; the names restated at v1.950, review iter-891 nit 1)",
                  "Tests: tests/test_prices_check_current_path_v1_950.py and "
                  "tests/test_research_current_prices_v1_933.py."):
        assert item.count(words) == 1, words
    assert OLD not in item and item.isascii() and not any(d in item for d in NO_DASH)
    assert len(item.encode("utf-8")) <= 6_000
    # review iter-891 nit 1: the two renamed tests are named, each a test of v1.933's file, and neither old name is
    v1_933 = (ROOT / "tests" / "test_research_current_prices_v1_933.py").read_text(encoding="utf-8")
    for name in re.findall(r"`(test_[a-z0-9_]+)`", item):
        assert v1_933.count("\ndef " + name + "():\n") == 1, name
    assert len(re.findall(r"`(test_[a-z0-9_]+)`", item)) == 2
    for old in ("test_no_tracked_text_names_the_option_with_file", "test_the_note_less_v1_933_s_word_is_v1_932_s"):
        assert "\ndef " + old + "():" not in v1_933 and old not in item
    assert sum(x.startswith("- v1.950 ") for x in _read(DESIGN).split("\n")) == 1


V1_950_LINE = (
    "- v1.950 (2026-12-13): docs and tests (5.2, 10, row DOC103, review iter-872 should-fix 1 and nits 1 to 3). "
    "README's price-check sentence and the lesson on falling prices in research/production-lessons.md name the option "
    "of `model-routing prices --check` as `--current PATH`, the argument as the parser shows it (10 v1.730), where "
    "they named the argument `FILE`; 10 v1.729's pointer says `FILE` is a name the parser does not give that "
    "argument, and two tests of v1.933 are named for what they check. No package module, README transcript or "
    "evidence file changes.")
CLAUSE_V1_950 = (
    "v1.950, docs and tests: README's price-check sentence and the lesson on falling prices name `prices --check`'s "
    "option `--current PATH`, the argument as the parser shows it, and two tests of v1.933 are named for what they "
    "check (row DOC103)")


def test_the_changelog_holds_v1_950_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_950_and_the_status_line_leads_with_it until v1.951 (row LOG3),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_950_and_its_clause_comes_second_in_the_status_line until v1.955 (row LOG2c),
    # whose clause pushed v1.950's off
    changelog = _read(CHANGELOG).rstrip("\n").split("\n")
    assert changelog[-253] == V1_950_LINE
    assert changelog[-254].startswith("- v1.949 (2026-12-13): ")
    assert sum(line.startswith("- v1.950 ") for line in changelog) == 1
    assert V1_950_LINE.isascii() and not any(d in V1_950_LINE for d in NO_DASH) and OLD not in V1_950_LINE
    assert len(V1_950_LINE.encode("utf-8")) <= 600 and "bytes" not in V1_950_LINE
    status = _read(DESIGN).split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.951 (row LOG3)
    assert "; v1.950, " not in status and "(row DOC103)" not in status and CLAUSE_V1_950 not in status  # from v1.955 (row LOG2c)
    assert "; v1.949, " not in status and "(row REC23)" not in status  # from v1.954 (row LOG4)
    assert "; v1.945, " not in status and "(row REC19)" not in status  # v1.950's clause pushed v1.945's off
    assert "; v1.946, " not in status and "(row REC20)" not in status  # from v1.951 (row LOG3)
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and OLD not in status
