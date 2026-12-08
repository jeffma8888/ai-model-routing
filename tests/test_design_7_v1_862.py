"""DESIGN 7 v1.862 (row DOC71): the health rule's two longest lines split at sentence boundaries, word for word.

At v1.861 the v1.836 bullet (row HEALTH1a) was 5,988 bytes and its v1.837 sub-bullet (row T107, which also held
v1.838's to v1.840's sentences) 5,995, the two longest lines of DESIGN.md, against tests/test_design_budget.py's
6,000-byte `LINE_CAP`, while rows E30 and HEALTH2 are the next to edit the rule's text. v1.862 turns the space before
each of eight sentences into a new line and `  - `: the bullet keeps its opening, parameters and state, and its
Counting, Skipping, Why, Stated limits and Tests sentences become five sub-bullets; v1.839's and v1.840's sentences
leave v1.837's sub-bullet as two of their own, and v1.838's stay in it, as they say "this sub-bullet's qualifier" of
v1.837's. No sentence changes. A docs and tests slice: no package module, README, workflow or evidence file changes.
"""

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"

# the two lines at v1.861, by their bytes and sha256 (DESIGN.md:855 and :856 at 010b398)
OLD_BULLET = (5_988, "e74a90df5ae17f146a0ff7759198609eba49210dcb2241380b72e642e565748a")
OLD_SUB = (5_995, "ce3b4dada01b1675388777dbf3a4e975f8be36f03d485822564d930b36acd3d8")
BULLET = "- v1.836 a model whose provider calls keep failing is skipped for a time (row HEALTH1, part HEALTH1a; "
OPENINGS = ("  - Counting: each provider call the executor makes through its provider, ",
            "  - Skipping: when the route loop of `.call` starts, ",
            "  - Why its own state and not the limiter's close (4.6 v1.811), as row HEALTH1 asked: ",
            "  - Stated limits: a cascade leg, a procedure handle's model call and a shadow on an open model ",
            "  - Tests (tests/test_executor_health.py): the parameters' place, defaults and checks; ",
            "  - v1.837 the health rule's edges (row T107, review iter-741 should-fix 1 to 3, nits 1 to 7): ",
            "  - v1.839 a cascade leg, a procedure handle's model call and a shadow meet an open model (row HEALTH1, ",
            "  - v1.840 one trial at a time (row HEALTH1, part HEALTH1c): ",
            "  - v1.841 the trial's limits (row T109, review iter-745 should-fix 1 and 2, nits 1 to 5): ")


def _rule():
    """The health rule's lines in 7 as v1.862 left them: the v1.836 bullet and the nine lines after it (review
    iter-769 should-fix 2: a later sub-bullet may follow them, before `## 8.`)."""
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [n for n, line in enumerate(lines) if line.startswith(BULLET)]
    end = next(n for n in range(at, len(lines)) if lines[n].startswith("## 8. "))
    assert end - at >= 10
    return lines[at:at + 10]


def _same(text, old):
    size, digest = old
    return len(text.encode("utf-8")) == size and hashlib.sha256(text.encode("utf-8")).hexdigest() == digest


def test_the_rule_opens_with_the_bullet_and_nine_sub_bullets_in_order():
    rule = _rule()
    assert rule[0].startswith(BULLET)
    for line, opening in zip(rule[1:], OPENINGS):
        assert line.startswith(opening), opening


def test_the_old_lines_equal_the_new_lines_text_joined_in_order():
    rule = _rule()
    # a line's text is the line less its bullet marker: the bullet's `- ` and each sub-bullet's `  - `
    bullet = " ".join([rule[0]] + [line.removeprefix("  - ") for line in rule[1:6]])
    sub = " ".join([rule[6]] + [line.removeprefix("  - ") for line in rule[7:9]])
    assert _same(bullet, OLD_BULLET) and _same(sub, OLD_SUB)
    # each cut is a sentence boundary: every piece ends with a full stop and the next opens with a capital or `v1.`
    for line in rule[:9]:
        assert line.endswith(".")
    for line in rule[1:9]:
        piece = line.removeprefix("  - ")
        assert piece[0].isupper() or piece.startswith("v1."), piece[:40]


def test_no_line_of_the_rule_is_over_5_000_bytes():
    sizes = [len(line.encode("utf-8")) for line in _rule()]
    assert max(sizes) <= 5_000 and all(line.isascii() for line in _rule())
    # the nine lines v1.862 wrote; v1.841's, the tenth, is no line of DOC71's (review iter-769 should-fix 2)
    assert sizes[:9] == [1_266, 987, 1_523, 423, 823, 981, 2_559, 2_523, 919]


def test_the_changelog_holds_v1_862_and_its_clause_ends_the_status_line():
    # named ..._comes_second_in_the_status_line until v1.866 (row T125), whose clause pushed v1.861's off, so this one
    # ends the line
    # named test_the_changelog_ends_with_v1_862_and_the_status_line_leads_with_it until v1.863 (row E30a), whose line
    # follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]
    assert last.startswith("- v1.862 (2026-12-08): docs and tests (7, row DOC71). ")
    for phrase in ("DESIGN 7's v1.836 health-rule bullet and its v1.837 sub-bullet, 5,988 and 5,995 bytes of the "
                   "6,000-byte line cap, split at sentence boundaries word for word",
                   "the bullet's Counting, Skipping, Why, Stated limits and Tests sentences become five sub-bullets",
                   "v1.839's and v1.840's sentences leave v1.837's sub-bullet as sub-bullets of their own",
                   "so no line of the rule is over 2,559 bytes.",
                   "No sentence, package module, results file, workflow or README byte changes."):
        assert phrase in last, phrase
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and sum(x.startswith("- v1.862 ") for x in changelog) == 1
    assert max(len(line.encode("utf-8")) for line in _rule()) == 2_559
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.866, 2026-12-08 (v1.866, ")
    assert status.count("; v1.862, docs and tests: DESIGN 7's two health-rule lines, the longest in DESIGN, split word "
                        "for word at sentence boundaries, none over 5,000 bytes (row DOC71); earlier versions are in "
                        "CHANGELOG.md)") == 1
    assert "; v1.861, " not in status  # from v1.866 (row T125)
    # v1.862's clause pushed v1.857's off, so v1.858's ended the line until v1.863 (row E30a) pushed it off too
    assert status.count("; v1.") == 4 and status.isascii() and "; v1.857, " not in status and "; v1.858, " not in status
    assert status.endswith(" (row DOC71); earlier versions are in CHANGELOG.md)")
