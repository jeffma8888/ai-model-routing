"""DESIGN 10 v1.933 (row DOC100, review iter-866 nit 1): the production lessons note names the option's argument.

research/production-lessons.md's lesson on falling prices named `model-routing report`'s option with the argument
`FILE`, while the parser shows it as `REGISTRY` (DESIGN 10 v1.729), as README (v1.928) and DESIGN 10 write it. From
v1.933 the note names `--current-prices REGISTRY`, and no text file of the worktree names the option with `FILE`.
DESIGN 10 v1.729's CLI item points to the change. A docs slice: no package module, README transcript or evidence file
changes. From v1.950 (row DOC103, review iter-872 nits 1 to 3) the pointer says `FILE` is a name the parser does not
give this argument, the worktree walk prunes the dirs it skips (worktree_text_files, which
tests/test_prices_check_current_path_v1_950.py reads too), and the byte-count test is named for what it checks.
"""

import os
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
# v1.950 (row DOC103, review iter-872 nit 1): `a name the parser does not give this argument`, where it said `a name no
# part of the code gives it`, while other options take `metavar="FILE"`
POINTER = (" The lesson on falling prices in research/production-lessons.md names the option `--current-prices "
           "REGISTRY` too, the argument as the parser shows it, where until v1.933 it named the argument `FILE`, a "
           "name the parser does not give this argument (pointer added at v1.933, row DOC100, its last clause restated "
           "at v1.950, row DOC103).")
SUFFIXES = (".md", ".py", ".json", ".toml", ".yml", ".yaml", ".txt", ".cfg")
SKIP = (".git", ".venv", "venv", "build", "dist", "__pycache__", ".pytest_cache")
NO_DASH = ("\u2013", "\u2014")


def worktree_text_files(root=ROOT):
    """Each file under `root` whose suffix is one of SUFFIXES, by its path relative to `root`, in sorted order: the
    worktree's text files, tracked or not, read from disk, so the test reads what a checkout or an export without
    `.git` holds. Dirs named in SKIP or ending `.egg-info` are pruned, never walked (v1.950, row DOC103)."""
    found = []
    for top, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.endswith(".egg-info")]
        found += [Path(top, name) for name in files if Path(name).suffix in SUFFIXES]
    return sorted(found)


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


def test_the_note_names_registry_once_four_bytes_longer_than_with_file():
    # named test_the_note_less_v1_933_s_word_is_v1_932_s until v1.950 (row DOC103, review iter-872 nit 3), which
    # checked only the byte count; tests/test_prices_check_current_path_v1_950.py pins v1.932's note by its sha256
    text = NOTE.read_text(encoding="utf-8")
    assert text.count(OPTION + " " + ARGUMENT) == 1
    before = text.replace(OPTION + " " + ARGUMENT, OLD, 1)
    assert before.count(OLD) == 1 and len(before.encode("utf-8")) == len(text.encode("utf-8")) - 4


def test_no_text_file_of_the_worktree_names_the_option_with_file():
    # named test_no_tracked_text_names_the_option_with_file until v1.950 (row DOC103, review iter-872 nit 2): it reads
    # the worktree's text files by suffix, not git's tracked list, and its rglob walked into the dirs it then skipped
    paths = worktree_text_files()
    for path in paths:
        assert OLD not in path.read_text(encoding="utf-8", errors="replace"), path.relative_to(ROOT).as_posix()
    rel = [path.relative_to(ROOT).parts for path in paths]
    assert len(paths) > 100 and not any(part in SKIP or part.endswith(".egg-info") for parts in rel for part in parts)
    assert ("README.md",) in rel and ("tests", "test_research_current_prices_v1_933.py") in rel


def test_design_10_v1_729_s_item_points_to_the_note():
    ten = DESIGN.read_text(encoding="utf-8")
    ten = ten[ten.index("## 10. "):ten.index("## 11. ")]
    [item] = [x for x in ten.split("\n")
              if x.startswith("  - v1.729 `report --log PATH --current-prices REGISTRY` (row PRICE1b, 8.3 v1.729): ")]
    assert item.endswith("so every README transcript and evidence file is unchanged." + POINTER)
    assert item.count(POINTER) == 1 and OLD not in item and len(item.encode("utf-8")) <= 6_000
    assert item.isascii() and not any(d in item for d in NO_DASH)


def test_the_changelog_holds_v1_933_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_933_and_its_clause_ends_the_status_line until v1.938 (row REC2), whose
    # clause pushed it off
    # named test_the_changelog_holds_v1_933_and_its_clause_comes_second_in_the_status_line until v1.937 (row
    # REC5), whose clause pushed v1.932's off
    # named test_the_changelog_ends_with_v1_933_and_the_status_line_leads_with_it until v1.934 (row REC1), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-272]
    assert last == (
        "- v1.933 (2026-12-13): docs and tests (10, row DOC100, review iter-866 nit 1). The lesson on falling prices "
        "in research/production-lessons.md names the option of `model-routing report` as `--current-prices "
        "REGISTRY`, the argument as the parser shows it (10 v1.729), where it named the argument `FILE`, and 10 "
        "v1.729's item points to it. No package module, README transcript or evidence file changes.")
    assert "bytes" not in last and last.isascii() and len(last.encode("utf-8")) <= 600
    assert not any(d in last for d in NO_DASH) and OLD not in last
    assert sum(line.startswith("- v1.933 ") for line in changelog) == 1
    assert changelog[-273].startswith("- v1.932 (2026-12-13): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.934 (row REC1)
    assert "; v1.933, " not in status and "(row DOC100)" not in status  # from v1.938 (row REC2)
    assert "; v1.932, " not in status and "(row DOC102)" not in status  # from v1.937 (row REC5)
    # v1.933's clause pushed v1.928's (row DOC99) off; the line's last clause is the one the endswith below names
    assert "; v1.928, " not in status and "(row DOC99)" not in status
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
