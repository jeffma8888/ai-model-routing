"""DESIGN 4.1 and 4.6 v1.791 (row T84, review iter-682 should-fix 1, nits 1 to 7): 4.6 v1.789's model that states
no limit is admitted and counted nowhere only where no model of its `base_id` states one, 4.1 v1.789's route that
its provider limits apart from its base takes an `id` of its own, and `from_registry`'s docstring states a rule."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _design():
    return (ROOT / "DESIGN.md").read_text(encoding="utf-8")


def _section(design, start, end):
    return design[design.index(start):design.index(end)]


def test_design_4_6_holds_v1_791_before_v1_796():
    # named test_design_4_6_ends_with_v1_791 until v1.796 (row BUDGET2c2c), whose sub-bullet follows it and ended
    # 4.6 until v1.802 (row BUDGET2d1), whose sub-bullet follows v1.796's, then v1.803's (row DOC66), v1.804's
    # (row BUDGET2d2), v1.809's (row T91), and v1.811's (row BUDGET3b) ends it
    four6 = _section(_design(), "### 4.6 ", "### 4.7 ")
    head = "  - v1.791 wordings (row T84, review iter-682 nits 3, 5, 6 and 7): "
    [sub] = [x for x in four6.split("\n") if x.startswith(head)]
    rows = four6.rstrip("\n").split("\n")
    at = rows.index(sub)
    # v1.820's sub-bullet (row DOC67) follows v1.804's, so 4.6 holds one more row after this one
    # and v1.873's (row BUDGET7a) ends 4.6, one more again
    # and v1.1195's block (row RL1), ten rows, ends it from v1.1195
    # and v1.1199's block (row RL2), ten rows more, from v1.1199
    assert rows[at + 1].startswith("  - v1.796 share, sums and tests (row BUDGET2c2c, ") and at + 10 + 10 + 10 == len(rows)
    assert rows[at + 2].startswith("  - v1.802 the note (row BUDGET2d1, ")
    assert rows[at + 3].startswith("  - v1.803 each call path (row DOC66, ")
    assert rows[at + 4].startswith("  - v1.804 README (row BUDGET2d2, ")
    assert rows[at + 5].startswith("  - v1.820 README restated (row DOC67): ")  # from v1.820, after v1.804's
    assert rows[at + 6].startswith("  - v1.809 wordings (row T91, ")
    assert rows[at + 7].startswith("  - v1.811 a close (row BUDGET3, part BUDGET3b): ")
    assert rows[at + 8].startswith("  - v1.816 several models at once (row BUDGET5, ")  # it ends 4.6 from v1.816
    for said in ("only where no model of its `base_id` states either, the one case v1.790's comparison leaves",
                 "takes an `id` of its own, its `aliases` giving its provider's ID for the call, a row with no "
                 "`variant` being its own `base_id` and so its own window",
                 "every model of a `base_id` must state the limits of its first, `{}` for none, else it raises "
                 "`ValueError`",
                 "4.1 v1.789's list of what reads the limits stays as it is: `Registry.load` copies them to each "
                 "variant of a row by `dataclasses.replace`, as it copies every field",
                 "No code behaviour, route, decision, record, README transcript or evidence file changes."):
        assert sub.count(said) == 1, said
    assert sub.isascii() and len(sub.encode("utf-8")) <= 2_000


def test_design_4_6_v1_789_qualifies_a_model_that_states_neither():
    four6 = _section(_design(), "### 4.6 ", "### 4.7 ")
    [sub] = [x for x in four6.split("\n") if x.startswith("  - v1.789 limits from a registry (row BUDGET2b; ")]
    assert sub.count("A model that states neither, where no model of its `base_id` states either (else v1.790's "
                     "comparison, below, raises; restated at v1.791, row T84), is admitted and counted nowhere by "
                     "`.reserve`, and `.counts` raises `ValueError` for it, as for a model `limits` lacks.") == 1
    assert "A model that states neither is admitted" not in sub


def test_design_4_1_v1_789_gives_a_row_of_its_own_an_id_of_its_own():
    four1 = _section(_design(), "### 4.1 ", "### 4.2 ")
    [b41] = [x for x in four1.split("\n") if x.startswith("- v1.789 rate limits (row BUDGET2b; 4.6 v1.789): ")]
    assert b41.count("is written as a row of its own, under an `id` of its own whose `aliases` give its provider's ID "
                     "for the call (v1.791, row T84), not as a variant)") == 1
    assert "is written as a row of its own, not as a variant" not in b41
    assert len(b41.encode("utf-8")) <= 6_000


def test_the_code_s_docstrings_state_the_rule_and_keep_their_clause_on_one_line():
    budget = (ROOT / "model_routing" / "budget.py").read_text(encoding="utf-8")
    registry = (ROOT / "model_routing" / "registry.py").read_text(encoding="utf-8")
    assert budget.count("Every model of a ``base_id`` must state the limits of its first, ``{}`` for none, else this\n"
                        "        raises ``ValueError`` (4.6 v1.790 and v1.791).") == 1
    assert "states the limits of its first" not in budget
    lines = registry.split("\n")
    assert lines.count("    and read, beside the checks of ``Model`` and ``Registry``, only by "
                       "``RateLimiter.from_registry`` (4.1 v1.789).") == 1
    assert "    each ``None`` or an int from 1 to 2**53, and read," not in lines


def test_v1_791s_clause_left_the_status_line_and_its_changelog_line_stays():
    # named test_the_status_line_and_changelog_lead_with_v1_791 until v1.792 (row BUDGET2c, part BUDGET2c1), whose
    # clause led the line, and test_the_status_line_holds_v1_791_second_and_the_changelog_its_line until v1.796
    # (row BUDGET2c2c): from v1.795 (row BUDGET2c2b) the clause was the oldest kept, and v1.796 dropped it
    status = _design().splitlines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")
    assert "; v1.791, " not in status and "(row T84)" not in status
    assert status.endswith("(row STATSKEY1); earlier versions are in CHANGELOG.md)") and "; v1.787, " not in status
    assert len(status.encode("utf-8")) <= 6_000
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    [line] = [x for x in changelog if x.startswith("- v1.791 (")]
    assert line.startswith("- v1.791 (2026-12-03): docs and tests (4.1, 4.6, row T84). ")
    assert line.endswith("No code behaviour, route, decision, record, README transcript or evidence file changes.")
    assert len(line.encode("utf-8")) <= 600
    for text in (status, line):
        assert text.isascii() and "\u2014" not in text and "\u2013" not in text
