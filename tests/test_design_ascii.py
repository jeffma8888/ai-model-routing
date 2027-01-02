"""DESIGN 8.3 v1.946 (row REC20, review iter-884 nits 1 and 2): DESIGN.md is ASCII, and the Status tests' names.

Docs and tests, no behaviour change: 8.3 v1.688's Correlation bullet wrote its formula with a capital sigma for each
sum and a superscript 2 for each square, the only bytes of DESIGN.md outside ASCII. v1.946 writes it in ASCII,
`sum(xy)` and `^2`, names its x and y, and states when a test of a version's Status clause is renamed. The tests
below hold the whole file to ASCII and compute the ASCII formula by hand against `_point_biserial`.

DESIGN 8.3 v1.949 (row REC23, review iter-886 nits 1 to 3): v1.946's Tests bullet names the two tests it left out and
says `delegation_follow` runs on each group's mode records, its Test names bullet gives the rename of a version's 8.3
test, and the test of v1.942's Status test name reads the names in that test's comments joined, not their line wrap.
"""

import math
import re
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


# restated at v1.949 (row REC23, review iter-886 nits 1 and 2)
V1_946_TEST_NAMES = (
    "  - Test names (review iter-884 nit 1): a version's test of its CHANGELOG line and Status clause is named "
    "`..._ends_with_v1_N_and_the_status_line_leads_with_it` while its clause leads, "
    "`..._holds_v1_N_and_its_clause_comes_second_in_the_status_line` from the next version, `..._ends_the_status_line` "
    "once its clause is the line's last and `..._has_left_the_status_line` once it is pushed off, each rename marked "
    "by a `# named ... until v1.N (row R)` comment, so a `comes_second` name holds at the third and fourth places too: "
    "the name changes at the points where its assertions change form. From v1.941 a version's test of its 8.3 item is "
    "named `test_design_8_3_ends_with_v1_N_after_v1_M`, v1.M the 8.3 item before it, while its item ends 8.3, and "
    "`test_design_8_3_holds_v1_N_after_v1_M` once a later 8.3 item follows, when its assertions read the item's own "
    "lines and the next item's first line, not the section's end, marked by the same comment. v1.942's test, its "
    "clause the last from v1.946, is renamed `..._ends_the_status_line` (restated at v1.949, row REC23, where the "
    "bullet gave the rule for the Status tests alone).")

V1_946_TESTS = (
    "  - Tests (tests/test_design_ascii.py): every line of DESIGN.md is ASCII; the Correlation bullet holds the ASCII "
    "formula and its mark, and no capital sigma or superscript 2 is left; the formula, computed by hand from its sums "
    "on three groups, gives `_point_biserial`'s value, and `delegation_follow` on each group's mode records gives the "
    "same; `test_the_readme_s_bytes_outside_ascii_are_the_three_quoted_marks`, that README.md's only bytes outside "
    "ASCII are the three marks the Not in this version bullet names; "
    "`test_v1_942_s_status_test_is_named_for_its_clause_s_place`, that v1.942's Status test holds the name for its "
    "clause's place and keeps its earlier names in its `# named` comments; and the spec, CHANGELOG and Status lines "
    "(restated at v1.949, row REC23, where it named seven of the file's nine tests and said `on a written log` for an "
    "in-memory list of mode records).")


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
    assert lines[at + 5] == V1_946_TESTS  # from v1.949 (row REC23)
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


PLACE_HELPER = ROOT / "tests" / "test_report_record_place_helper.py"
V1_942_NAME = "test_the_changelog_holds_v1_942_and_its_clause_has_left_the_status_line"
V1_942_EARLIER = (
    ("test_the_changelog_holds_v1_942_and_its_clause_ends_the_status_line", "until v1.947 (row REC21)"),
    ("test_the_changelog_holds_v1_942_and_its_clause_comes_second_in_the_status_line", "until v1.946 (row REC20)"),
    ("test_the_changelog_ends_with_v1_942_and_the_status_line_leads_with_it", "until v1.943 (row REC17)"),
)


def comments_under(text, name):
    """The comment lines right under `def <name>():`, each less its `#` and the spaces around it, joined with one
    space, so a comment wrapped at another word reads the same (8.3 v1.949, row REC23, review iter-886 nit 3)."""
    lines = text.split("\n")
    [at] = [k for k, line in enumerate(lines) if line == f"def {name}():"]
    words = []
    for line in lines[at + 1:]:
        if not line.lstrip().startswith("#"):
            break
        words.append(line.strip()[1:].strip())
    return " ".join(words)


def test_v1_942_s_status_test_is_named_for_its_clause_s_place():
    text = PLACE_HELPER.read_text(encoding="utf-8")
    # from v1.947 (row REC21), whose clause pushed v1.942's off, the name is the has_left one; from v1.949 (row
    # REC23) each earlier name is found in the joined comments, not at a line wrap
    assert text.count(f"\ndef {V1_942_NAME}():\n") == 1
    comments = comments_under(text, V1_942_NAME)
    for name, until in V1_942_EARLIER:
        assert text.count(f"def {name}") == 0
        assert comments.count(f"named {name} {until}") == 1


def test_the_comment_join_reads_the_same_comments_wrapped_at_other_words():
    comments = comments_under(PLACE_HELPER.read_text(encoding="utf-8"), V1_942_NAME)
    assert comments == (
        "named test_the_changelog_holds_v1_942_and_its_clause_ends_the_status_line until v1.947 (row REC21), whose "
        "clause pushed it off named test_the_changelog_holds_v1_942_and_its_clause_comes_second_in_the_status_line "
        "until v1.946 (row REC20), whose clause pushed v1.941's off (review iter-884 nit 1) named "
        "test_the_changelog_ends_with_v1_942_and_the_status_line_leads_with_it until v1.943 (row REC17), whose line "
        "follows it and whose clause leads")
    words = comments.split(" ")
    for width, mark in ((3, "    # "), (7, "        #"), (40, "  #  ")):
        lines = [mark + " ".join(words[k:k + width]) for k in range(0, len(words), width)]
        text = "\n".join([f"def {V1_942_NAME}():"] + lines + ["    changelog = None", "    # not a comment of it"])
        assert comments_under(text, V1_942_NAME) == comments


def test_the_tests_bullet_s_two_names_are_this_file_s_functions():
    names = re.findall(r"`(test_[a-z0-9_]+)`", V1_946_TESTS)
    assert names == ["test_the_readme_s_bytes_outside_ascii_are_the_three_quoted_marks",
                     "test_v1_942_s_status_test_is_named_for_its_clause_s_place"]
    assert all(callable(globals()[name]) for name in names)
    item = "\n".join(_item("v1.946"))
    assert item.count("on a written log") == 1 and item.count("said `on a written log` for an in-memory list") == 1
    assert item.count("`delegation_follow` on each group's mode records gives the same;") == 1


V1_946_LINE = (
    "- v1.946 (2026-12-13): docs and tests (8.3, row REC20, review iter-884 nits 1 and 2). 8.3 v1.688's Correlation "
    "bullet writes its formula in ASCII, `sum(xy)` for a capital sigma and `^2` for a superscript 2, and names its x "
    "and y, so every line of DESIGN.md is ASCII, by a new test; v1.946 states when a test of a version's Status clause "
    "is renamed, so a `comes_second` name holds at the third and fourth places too, and renames v1.942's test for its "
    "clause, now the line's last. No package module, README transcript or evidence file changes.")


def test_the_changelog_holds_v1_946_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_946_and_its_clause_ends_the_status_line until v1.951 (row LOG3), whose
    # clause pushed it off
    # named test_the_changelog_holds_v1_946_and_its_clause_comes_second_in_the_status_line until v1.950 (row
    # DOC103), whose clause pushed v1.945's off
    # named test_the_changelog_ends_with_v1_946_and_the_status_line_leads_with_it until v1.947 (row REC21),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-257] == V1_946_LINE
    assert changelog[-258].startswith("- v1.945 (2026-12-13): ")
    assert sum(line.startswith("- v1.946 ") for line in changelog) == 1
    assert V1_946_LINE.isascii() and not any(d in V1_946_LINE for d in NO_DASH)
    assert len(V1_946_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.947 (row REC21)
    assert "; v1.946, " not in status and "(row REC20)" not in status  # from v1.951 (row LOG3)
    assert "; v1.945, " not in status and "(row REC19)" not in status  # from v1.950 (row DOC103)
    assert "; v1.941, " not in status and "(row REC10)" not in status  # v1.946's clause pushed v1.941's off
    assert "; v1.942, " not in status and "(row REC12)" not in status  # from v1.947 (row REC21)
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()


# --- v1.949 (row REC23): the spec, CHANGELOG and Status lines ------------------------------------------------------

V1_949_HEAD = (
    "- v1.949 docs and tests (row REC23, review iter-886 nits 1 to 3, 8.3 v1.946): v1.946's Tests bullet names every "
    "test v1.946 wrote in tests/test_design_ascii.py, where it named seven of the nine and said `delegation_follow` "
    "ran on a written log; v1.946's Test names bullet gives the rule for a version's 8.3 test too, where it gave the "
    "Status tests' alone; and the test of v1.942's Status test name reads the names in that test's comments, not the "
    "line they wrap at. No function, row or message changes, so every README transcript and evidence file keeps its "
    "bytes.")


def test_design_8_3_holds_v1_949_after_v1_948():
    # named test_design_8_3_ends_with_v1_949_after_v1_948 until v1.987 (row REC14), whose item follows it
    lines = _eight3()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.949 ")]
    [v1_948] = [i for i, line in enumerate(lines) if line.startswith("- v1.948 ")]
    assert at == v1_948 + 7 and lines[at + 7].startswith("- v1.987 ")  # from v1.987, whose item follows it
    assert lines[at] == V1_949_HEAD
    assert [line.split(" (")[0].split(":")[0] for line in lines[at + 1:at + 7]] == [
        "  - Tests bullet", "  - Test names", "  - Name pin", "  - Restated in place", "  - Tests",
        "  - Not in this version"]
    item = "\n".join(lines[at:at + 7])
    for words in ("`test_the_readme_s_bytes_outside_ascii_are_the_three_quoted_marks` and "
                  "`test_v1_942_s_status_test_is_named_for_its_clause_s_place`, which it left out",
                  "the list the test builds with its `mode` helper and passes in memory, where it said `on a written "
                  "log`.",
                  "as tests/test_budget_report_overflow.py, tests/test_budget_report_wording.py and "
                  "tests/test_report_record_quoted_messages.py renamed v1.941's, v1.943's and v1.945's;",
                  "the rule the 8.3 tests have followed from v1.941,",
                  "the 8.3 tests of v1.940 and before keep the names they were given.",
                  "up to the first line that is no comment,",
                  "each less its `#` and the spaces around it, into one text with a space between lines",
                  "an earlier name as a `def` line still fails it.",
                  "  - Restated in place: v1.946's Test names and Tests bullets, each marked restated at v1.949, row "
                  "REC23.",
                  "(tests/test_design_ascii.py)",
                  "the comment join, on v1.942's test as committed and on the same comments wrapped at other words",
                  "the three files the Test names bullet above cites hold their 8.3 tests under the `holds` names, "
                  "each with its old name in its comment;",
                  "the two test nits of review iter-888 (row REC24). `model_routing.__all__` is unchanged."):
        assert item.count(words) == 1, words
    for line in lines[at:at + 7]:
        assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000


def test_the_three_8_3_renames_the_bullet_cites_are_in_their_files():
    # the three files v1.949's Test names bullet cites, each with its 8.3 test renamed and its rename comment
    for name, version, before, until in (("test_budget_report_overflow.py", "941", "940", "v1.943 (row REC17)"),
                                         ("test_budget_report_wording.py", "943", "941", "v1.945 (row REC19)"),
                                         ("test_report_record_quoted_messages.py", "945", "943",
                                          "v1.946 (row REC20)")):
        text = (ROOT / "tests" / name).read_text(encoding="utf-8")
        now = f"test_design_8_3_holds_v1_{version}_after_v1_{before}"
        assert text.count(f"\ndef {now}():\n") == 1, name
        assert text.count(f"def test_design_8_3_ends_with_v1_{version}_") == 0, name
        old = f"test_design_8_3_ends_with_v1_{version}_after_v1_{before}"
        assert comments_under(text, now).startswith(f"named {old} until {until}, whose item follows it"), name


V1_949_LINE = (
    "- v1.949 (2026-12-13): docs and tests (8.3, row REC23, review iter-886 nits 1 to 3). 8.3 v1.946's Tests bullet "
    "names the two tests of its file it left out and says `delegation_follow` runs on each group's mode records; its "
    "Test names bullet gives the rename of a version's 8.3 test; the test of v1.942's Status test name reads the names "
    "in its comments, not their line wrap. No package module, README transcript or evidence file changes.")


def test_the_changelog_holds_v1_949_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_949_and_its_clause_ends_the_status_line until v1.954 (row LOG4), whose
    # clause pushed v1.949's off
    # named test_the_changelog_holds_v1_949_and_its_clause_comes_second_in_the_status_line until v1.953 (row
    # LOG3b), whose clause pushed v1.948's off
    # named test_the_changelog_ends_with_v1_949_and_the_status_line_leads_with_it until v1.950 (row DOC103),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-254] == V1_949_LINE
    assert changelog[-255].startswith("- v1.948 (2026-12-13): ")
    assert sum(line.startswith("- v1.949 ") for line in changelog) == 1
    assert V1_949_LINE.isascii() and not any(d in V1_949_LINE for d in NO_DASH)
    assert len(V1_949_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.950 (row DOC103)
    assert "; v1.949, " not in status and "(row REC23)" not in status  # from v1.954 (row LOG4)
    assert "; v1.948, " not in status and "(row REC22)" not in status  # from v1.953 (row LOG3b)
    assert "; v1.944, " not in status and "(row REC18)" not in status  # v1.949's clause pushed v1.944's off
    assert "; v1.945, " not in status and "(row REC19)" not in status  # from v1.950 (row DOC103)
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
