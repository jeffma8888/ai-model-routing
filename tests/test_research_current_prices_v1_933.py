"""DESIGN 10 v1.933 (row DOC100, review iter-866 nit 1): the production lessons note names the option's argument.

research/production-lessons.md's lesson on falling prices named `model-routing report`'s option with the argument
`FILE`, while the parser shows it as `REGISTRY` (DESIGN 10 v1.729), as README (v1.928) and DESIGN 10 write it. From
v1.933 the note names `--current-prices REGISTRY`, and no tracked text file names the option with `FILE`. DESIGN 10
v1.729's CLI item points to the change. A docs slice: no package module, README transcript or evidence file changes.
"""

import re
from pathlib import Path

from model_routing.cli import _build_parser

ROOT = Path(__file__).resolve().parents[1]
NOTE = ROOT / "research" / "production-lessons.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
OPTION, ARGUMENT = "--current-prices", "REGISTRY"
OLD = OPTION + " " + "FILE"  # built, so this file does not name it
LESSON = "\n### The price of a given score falls fast and unevenly"
SENTENCE = ("From v1.729 `model-routing report --current-prices REGISTRY` (and `report(..., registry=...)`) adds, "
            "beside each group's logged `cost_usd`, its `cost_at_current_prices_usd`: ")
POINTER = (" The lesson on falling prices in research/production-lessons.md names the option `--current-prices "
           "REGISTRY` too, the argument as the parser shows it, where until v1.933 it named the argument `FILE`, a "
           "name no part of the code gives it (pointer added at v1.933, row DOC100).")
SUFFIXES = (".md", ".py", ".json", ".toml", ".yml", ".yaml", ".txt", ".cfg")
SKIP = (".git", ".venv", "venv", "build", "dist", "__pycache__", ".pytest_cache")
NO_DASH = ("\u2013", "\u2014")


def _line():
    text = NOTE.read_text(encoding="utf-8")
    lesson = text[text.index(LESSON):]
    return [x for x in lesson.splitlines() if x.startswith("- In this library: ")][0]


def test_the_note_names_the_option_with_the_parser_s_argument():
    line = _line()
    assert line.count(SENTENCE) == 1 and OLD not in line
    assert re.findall(r"`model-routing report (--current-prices [A-Z]+)`", line) == [OPTION + " " + ARGUMENT]
    parser = _build_parser()
    [sub] = [a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction"]
    [action] = [a for a in sub.choices["report"]._actions if OPTION in a.option_strings]
    assert (action.metavar, action.nargs, action.default) == (ARGUMENT, None, None)


def test_the_note_less_v1_933_s_word_is_v1_932_s():
    text = NOTE.read_text(encoding="utf-8")
    assert text.count(OPTION + " " + ARGUMENT) == 1
    before = text.replace(OPTION + " " + ARGUMENT, OLD, 1)
    assert before.count(OLD) == 1 and len(before.encode("utf-8")) == len(text.encode("utf-8")) - 4


def test_no_tracked_text_names_the_option_with_file():
    seen = 0
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT).parts
        if any(part in SKIP or part.endswith(".egg-info") for part in rel) or path.suffix not in SUFFIXES:
            continue
        if not path.is_file():
            continue
        seen += 1
        assert OLD not in path.read_text(encoding="utf-8", errors="replace"), path.relative_to(ROOT).as_posix()
    assert seen > 100


def test_design_10_v1_729_s_item_points_to_the_note():
    ten = DESIGN.read_text(encoding="utf-8")
    ten = ten[ten.index("## 10. "):ten.index("## 11. ")]
    [item] = [x for x in ten.split("\n")
              if x.startswith("  - v1.729 `report --log PATH --current-prices REGISTRY` (row PRICE1b, 8.3 v1.729): ")]
    assert item.endswith("so every README transcript and evidence file is unchanged." + POINTER)
    assert item.count(POINTER) == 1 and OLD not in item and len(item.encode("utf-8")) <= 6_000
    assert item.isascii() and not any(d in item for d in NO_DASH)


def test_the_changelog_holds_v1_933_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_933_and_its_clause_comes_second_in_the_status_line until v1.937 (row
    # REC5), whose clause pushed v1.932's off
    # named test_the_changelog_ends_with_v1_933_and_the_status_line_leads_with_it until v1.934 (row REC1), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]
    assert last == (
        "- v1.933 (2026-12-13): docs and tests (10, row DOC100, review iter-866 nit 1). The lesson on falling prices "
        "in research/production-lessons.md names the option of `model-routing report` as `--current-prices "
        "REGISTRY`, the argument as the parser shows it (10 v1.729), where it named the argument `FILE`, and 10 "
        "v1.729's item points to it. No package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH) and OLD not in last
    assert sum(line.startswith("- v1.933 ") for line in changelog) == 1
    assert changelog[-6].startswith("- v1.932 (2026-12-13): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.937, 2026-12-13 (v1.937, ")  # from v1.934 (row REC1)
    assert status.count(
        "(row REC1); v1.933, docs and tests: the production lessons note's lesson on falling prices names "
        "`--current-prices REGISTRY`, the option with its argument (row DOC100); earlier versions are in "
        "CHANGELOG.md)") == 1  # from v1.937 (row REC5)
    assert "; v1.932, " not in status and "(row DOC102)" not in status  # from v1.937 (row REC5)
    # v1.933's clause pushed v1.928's (row DOC99) off; the line's last clause is the one the endswith below names
    assert "; v1.928, " not in status and "(row DOC99)" not in status
    assert status.endswith(" (row DOC100); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
