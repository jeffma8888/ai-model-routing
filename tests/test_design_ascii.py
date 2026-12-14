"""DESIGN 8.3 v1.946 (row REC20, review iter-884 nits 1 and 2): DESIGN.md is ASCII, and the Status tests' names.

Docs and tests, no behaviour change: 8.3 v1.688's Correlation bullet wrote its formula with a capital sigma for each
sum and a superscript 2 for each square, the only bytes of DESIGN.md outside ASCII. v1.946 writes it in ASCII,
`sum(xy)` and `^2`, names its x and y, and states when a test of a version's Status clause is renamed. The tests
below hold the whole file to ASCII and compute the ASCII formula by hand against `_point_biserial`.
"""

import math
from pathlib import Path

import pytest

from model_routing import delegation_follow
from model_routing.monitor import _point_biserial

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
SIGMA, SQUARED = "\u03a3", "\u00b2"

FORMULA = ("`n sum(xy) - sum(x) sum(y)` over the square root of "
           "`(n sum(x^2) - sum(x)^2)(n sum(y^2) - sum(y)^2)`")
MARK = ("(restated in ASCII at v1.946, row REC20, where each sum was a capital sigma and each square a superscript 2)")


def test_every_line_of_design_md_is_ascii():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    assert [k + 1 for k, line in enumerate(lines) if not line.isascii()] == []
    assert DESIGN.read_bytes().isascii()


def _eight3():
    text = DESIGN.read_text(encoding="utf-8")
    return text.split("\n### 8.3 ")[1].split("\n## 9. Data files")[0].rstrip("\n").split("\n")


def _item(version):
    lines = _eight3()
    [at] = [i for i, line in enumerate(lines) if line.startswith(f"- {version} ")]
    end = at + 1
    while end < len(lines) and lines[end].startswith("  - "):
        end += 1
    return lines[at:end]


def test_the_correlation_bullet_holds_the_ascii_formula_and_its_mark():
    [line] = [line for line in _item("v1.688") if line.startswith("  - Correlation: ")]
    assert line == (
        "  - Correlation: from the integer sums over the group's n records, x a record's 1 or 0 and y its "
        "`work_input_tokens`, " + FORMULA + " " + MARK + ", as the square of that quotient divided in integers and its "
        "sign the numerator's, so a size too large for a float raises nothing. A positive value says the agent hands "
        "off its larger inputs and does the smaller ones itself.")
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count(FORMULA) == 1 and text.count(MARK) == 1
    assert SIGMA not in text and SQUARED not in text


def mode(n, actual, size):
    """A mode record as `Executor.record_mode` writes one (8.1 v1.687), as tests/test_delegation_follow.py's."""
    return {"ts": "2026-11-27T09:00:00Z", "call_id": f"mode-{n}", "task": "t", "flavor": "cost_effective",
            "parent": "x/big", "advised_mode": "delegate", "actual_mode": actual, "reason": "parent_below_bar",
            "work_input_tokens": size, "tags": {}}


def by_formula(n, sx, sy, sxy, sxx, syy):
    """The spec's ASCII formula from its sums: the square of the quotient divided in integers, the numerator's sign."""
    num = n * sxy - sx * sy
    size = math.sqrt(num * num / ((n * sxx - sx * sx) * (n * syy - sy * sy)))
    return round(size if num >= 0 else -size, 6)


# (x, y) points with their sums worked by hand: n, sum(x), sum(y), sum(xy), sum(x^2), sum(y^2)
GROUPS = [
    # tests/test_delegation_follow.py's group: 3 hand-offs of 900, 1200 and 600, inline 100 and 300
    ([(1, 900), (1, 1200), (1, 600), (0, 100), (0, 300)], (5, 3, 3100, 2700, 3, 2710000), 0.863825),
    # the same sizes, each mode flipped: sum(xy) is 400, the numerator 5 * 400 - 2 * 3100 = -4200
    ([(0, 900), (0, 1200), (0, 600), (1, 100), (1, 300)], (5, 2, 3100, 400, 2, 2710000), -0.863825),
    # a size too large for a float: numerator 3 * 10^400 - 1 * (10^400 + 1) = 2 * 10^400 - 1
    ([(1, 10 ** 400), (0, 1), (0, 0)], (3, 1, 10 ** 400 + 1, 10 ** 400, 1, 10 ** 800 + 1), 1.0),
]


@pytest.mark.parametrize("points, sums, value", GROUPS)
def test_the_ascii_formula_by_hand_is_point_biserial_s_value(points, sums, value):
    n, sx, sy, sxy, sxx, syy = sums
    assert n == len(points) and sx == sum(x for x, _ in points) and sy == sum(y for _, y in points)
    assert sxy == sum(x * y for x, y in points) and sxx == sum(x * x for x, _ in points)
    assert syy == sum(y * y for _, y in points)
    assert by_formula(*sums) == value
    assert _point_biserial([(x == 1, y) for x, y in points]) == value
    recs = [mode(k, "delegate" if x else "inline", y) for k, (x, y) in enumerate(points)]
    [row] = delegation_follow(recs)
    assert row["delegate_size_correlation"] == value


V1_946_TEST_NAMES = (
    "  - Test names (review iter-884 nit 1): a version's test of its CHANGELOG line and Status clause is named "
    "`..._ends_with_v1_N_and_the_status_line_leads_with_it` while its clause leads, "
    "`..._holds_v1_N_and_its_clause_comes_second_in_the_status_line` from the next version, "
    "`..._ends_the_status_line` once its clause is the line's last and `..._has_left_the_status_line` once it is "
    "pushed off, each rename marked by a `# named ... until v1.N (row R)` comment, so a `comes_second` name holds "
    "at the third and fourth places too: the name changes at the points where its assertions change form. v1.942's "
    "test, its clause the last from v1.946, is renamed `..._ends_the_status_line`.")


def test_design_8_3_holds_v1_946_after_v1_945():
    # named test_design_8_3_ends_with_v1_946_after_v1_945 until v1.947 (row REC21), whose item follows it
    lines = _eight3()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.946 ")]
    [v1_945] = [i for i, line in enumerate(lines) if line.startswith("- v1.945 ")]
    assert at == v1_945 + 6
    assert lines[at] == (
        "- v1.946 `delegation_follow`, docs and tests (row REC20, review iter-884 nits 1 and 2, 8.3 v1.688): v1.688's "
        "Correlation bullet writes its formula in ASCII, where its capital sigmas and superscript 2s were the only "
        "bytes of DESIGN.md outside ASCII, and the rule a test of a version's Status clause is named by is stated. No "
        "function, row or message changes, so every README transcript and evidence file keeps its bytes.")
    assert [line.split(" (")[0].split(":")[0] for line in lines[at + 1:at + 7]] == [
        "  - Formula", "  - Why", "  - Test names", "  - Restated in place", "  - Tests", "  - Not in this version"]
    assert lines[at + 7].startswith("- v1.947 ")  # from v1.947 (row REC21)
    assert lines[at + 3] == V1_946_TEST_NAMES
    item = "\n".join(lines[at:at + 7])
    for words in ("`sum(xy)` is the sum over the group's records of x times y, `sum(x^2)` the sum of x squared and "
                  "`sum(x)^2` the square of the sum, so the quotient is the one `_point_biserial` "
                  "(model_routing/monitor.py) computes from its integer sums; x is 1 or 0, so `sum(x^2)` is `sum(x)`.",
                  "a test now holds the whole file to ASCII, so the next such byte fails a test, not a review.",
                  "  - Restated in place: v1.688's Correlation bullet, marked restated in ASCII at v1.946, row REC20.",
                  "(tests/test_design_ascii.py)",
                  "README.md's three curly quotation marks, inside two quotes of third-party write-ups",
                  "`model_routing.__all__` is unchanged."):
        assert item.count(words) == 1, words
    for line in lines[at:at + 7]:
        assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000


def test_the_readme_s_bytes_outside_ascii_are_the_three_quoted_marks():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert sorted(ch for ch in readme if not ch.isascii()) == ["\u2019", "\u201c", "\u201d"]
    assert readme.count("\u201cpublished,\u201d") == 1 and readme.count("aren\u2019t") == 1


def test_v1_942_s_status_test_is_named_for_its_clause_s_place():
    text = (ROOT / "tests" / "test_report_record_place_helper.py").read_text(encoding="utf-8")
    # from v1.947 (row REC21), whose clause pushed v1.942's off, the name is the has_left one, the v1.946 name
    # kept in a comment
    assert text.count("\ndef test_the_changelog_holds_v1_942_and_its_clause_has_left_the_status_line():\n") == 1
    assert text.count("def test_the_changelog_holds_v1_942_and_its_clause_ends_the_status_line") == 0
    assert text.count("    # named test_the_changelog_holds_v1_942_and_its_clause_ends_the_status_line until "
                      "v1.947 (row REC21),\n") == 1
    assert text.count("def test_the_changelog_holds_v1_942_and_its_clause_comes_second_in_the_status_line") == 0
    assert text.count("    # named test_the_changelog_holds_v1_942_and_its_clause_comes_second_in_the_status_line "
                      "until v1.946 (row\n") == 1


V1_946_LINE = (
    "- v1.946 (2026-12-13): docs and tests (8.3, row REC20, review iter-884 nits 1 and 2). 8.3 v1.688's Correlation "
    "bullet writes its formula in ASCII, `sum(xy)` for a capital sigma and `^2` for a superscript 2, and names its x "
    "and y, so every line of DESIGN.md is ASCII, by a new test; v1.946 states when a test of a version's Status clause "
    "is renamed, so a `comes_second` name holds at the third and fourth places too, and renames v1.942's test for its "
    "clause, now the line's last. No package module, README transcript or evidence file changes.")


def test_the_changelog_holds_v1_946_and_its_clause_comes_second_in_the_status_line():
    # named test_the_changelog_ends_with_v1_946_and_the_status_line_leads_with_it until v1.947 (row REC21),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-2] == V1_946_LINE
    assert changelog[-3].startswith("- v1.945 (2026-12-13): ")
    assert sum(line.startswith("- v1.946 ") for line in changelog) == 1
    assert V1_946_LINE.isascii() and not any(d in V1_946_LINE for d in NO_DASH)
    assert len(V1_946_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.947, 2026-12-13 (v1.947, ")  # from v1.947 (row REC21)
    assert status.count(
        "(row REC21); v1.946, docs and tests: 8.3 v1.688's Correlation bullet writes its formula in ASCII, so every "
        "line of DESIGN.md is ASCII, by a test, and the rule a Status test's name follows is stated (row REC20); "
        "v1.945, docs and tests: ") == 1
    assert "; v1.941, " not in status and "(row REC10)" not in status  # v1.946's clause pushed v1.941's off
    assert "; v1.942, " not in status and "(row REC12)" not in status  # from v1.947 (row REC21)
    assert status.endswith(" (row REC17); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
