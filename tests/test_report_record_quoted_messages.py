"""DESIGN 8.3 v1.945 (row REC19, review iter-883 nits 1 and 2): the quoted Python messages name each type.

Docs and tests, no behaviour change: 8.3 v1.941's and v1.943's Records bullets quoted
`argument of type 'NoneType' is not iterable` for `None` or a number, `'str' object has no attribute 'get'` for a
list, a tuple or a string, and `string indices must be integers` for a list, a tuple or a string that holds
`cost_usd`, while each message names the value's own type and Python 3.11 and 3.14 add words. The tests below run
each value and check the quoted form, `<type>` the value's type name and the running Python's words, against
`str(exception)`.

From v1.948 (row REC22, review iter-885 should-fix 1 and 2, nits 1 to 4) the two bullets give the words Python 3.11
and 3.14 add, `[1, 2]`, `("t",)` and `"abc"` are run through both of v1.940's checks, the old-quotes test asserts
each old quote is its own value's message, and the words each version adds are one constant each.
"""

import sys

import pytest

from model_routing import opportunities, report
from model_routing.monitor import _SPENT, _check_summed, _logged_call
from test_report_record_values import CHANGELOG, DESIGN, NO_DASH

NOT_ITERABLE = "argument of type '<type>' is not iterable"
NO_GET = "'<type>' object has no attribute 'get'"
LIST_INDICES = "list indices must be integers or slices, not str"
STRING_INDICES = "string indices must be integers"
ENDS_3_14 = "is not a container or iterable"   # from Python 3.14 NOT_ITERABLE's form ends with these words
AFTER_3_11 = ", not 'str'"   # from Python 3.11 these words follow STRING_INDICES

NUMBERS = [None, 5, 1.5]
SEQUENCES = [[1, 2], ("t",), "abc"]
HOLDING = [["cost_usd"], ("cost_usd",), "cost_usd"]


def not_iterable(value):
    """The quoted form on the running Python: from 3.14 the words end `is not a container or iterable`."""
    form = NOT_ITERABLE.replace("<type>", type(value).__name__)
    if sys.version_info >= (3, 14):
        form = form.replace(" is not iterable", " " + ENDS_3_14)
    return form


def no_get(value):
    return NO_GET.replace("<type>", type(value).__name__)


def indices(value):
    """`list indices ...`, the same with `tuple` for a tuple, and for a string `string indices must be integers`,
    with `, not 'str'` after it from Python 3.11."""
    if isinstance(value, str):
        return STRING_INDICES + (AFTER_3_11 if sys.version_info >= (3, 11) else "")
    return LIST_INDICES.replace("list", type(value).__name__, 1)


def _raised(fn, *args):
    with pytest.raises(Exception) as raised:
        fn(*args)
    return raised.value


# --- the messages, by the running Python ----------------------------------------------------------------------------

@pytest.mark.parametrize("value", NUMBERS, ids=repr)
@pytest.mark.parametrize("fn", [report, opportunities], ids=["report", "opportunities"])
def test_none_or_a_number_raises_the_not_iterable_form_with_its_type(fn, value):
    error = _raised(fn, [value])
    assert type(error) is TypeError and str(error) == not_iterable(value)


@pytest.mark.parametrize("value", NUMBERS, ids=repr)
def test_v1_940_s_budget_report_check_raised_it_too(value):
    # v1.940's budget_report ran `if _logged_call(rec): _check_summed(place, rec, _SPENT)` on each record
    error = _raised(_logged_call, value)
    assert type(error) is TypeError and str(error) == not_iterable(value)


@pytest.mark.parametrize("value", SEQUENCES, ids=repr)
@pytest.mark.parametrize("fn", [report, opportunities], ids=["report", "opportunities"])
def test_a_list_tuple_or_string_raises_the_no_get_form_with_its_type(fn, value):
    error = _raised(fn, [value])
    assert type(error) is AttributeError and str(error) == no_get(value)


@pytest.mark.parametrize("value", SEQUENCES, ids=repr)
def test_v1_940_s_budget_report_check_passed_a_list_tuple_or_string_holding_no_cost_usd(value):
    # v1.948 (row REC22, review iter-885 should-fix 2): v1.941's "any other passed that check", tested directly
    assert _logged_call(value) is True
    assert _check_summed(0, value, _SPENT) is None


@pytest.mark.parametrize("value", HOLDING, ids=repr)
def test_report_raises_each_type_s_own_indices_message_for_one_holding_cost_usd(value):
    error = _raised(report, [value])
    assert type(error) is TypeError and str(error) == indices(value)


@pytest.mark.parametrize("value", HOLDING, ids=repr)
def test_v1_940_s_budget_report_check_raised_the_same(value):
    assert _logged_call(value) is True
    error = _raised(_check_summed, 0, value, _SPENT)
    assert type(error) is TypeError and str(error) == indices(value)


@pytest.mark.parametrize("value", HOLDING, ids=repr)
def test_opportunities_raises_the_no_get_form_for_one_holding_cost_usd(value):
    error = _raised(opportunities, [value])
    assert type(error) is AttributeError and str(error) == no_get(value)


# the quotes the two bullets gave each value through v1.944, in Python 3.10's words
OLD_QUOTES = [(None, "argument of type 'NoneType' is not iterable"), ("abc", "'str' object has no attribute 'get'"),
              ("cost_usd", "string indices must be integers")]


def on_this_python(quote):
    """A message in Python 3.10's words, with the words the running Python adds (3.11 and 3.14)."""
    if sys.version_info >= (3, 14) and quote.endswith(" is not iterable"):
        quote = quote[:-len("is not iterable")] + ENDS_3_14
    if sys.version_info >= (3, 11) and quote == STRING_INDICES:
        quote += AFTER_3_11
    return quote


def test_each_old_quote_is_report_s_message_for_its_own_value_alone():
    # v1.948 (row REC22, review iter-885 nit 1): named test_the_old_quotes_hold_for_one_type_only until v1.948,
    # when it asserted the other-type half alone and its last line compared the helper with itself
    nine = NUMBERS + SEQUENCES + HOLDING
    messages = [str(_raised(report, [value])) for value in nine]
    assert len(set(messages)) == 9
    for value, quote in OLD_QUOTES:
        [own] = [i for i, other in enumerate(nine) if type(other) is type(value) and other == value]
        assert [i for i, message in enumerate(messages) if message == on_this_python(quote)] == [own], quote


def test_the_forms_by_python_version():
    # from v1.948 (row REC22, review iter-885 nit 2) the words each version adds are ENDS_3_14 and AFTER_3_11,
    # which the forms and the DESIGN pins read too
    tail = ENDS_3_14 if sys.version_info >= (3, 14) else "is not iterable"
    assert not_iterable(None) == f"argument of type 'NoneType' {tail}"
    assert indices("cost_usd") == STRING_INDICES + (AFTER_3_11 if sys.version_info >= (3, 11) else "")
    assert indices(("cost_usd",)) == "tuple indices must be integers or slices, not str"
    assert [on_this_python(quote) for _, quote in OLD_QUOTES] == [not_iterable(None), no_get("abc"),
                                                                  indices("cost_usd")]


# --- the spec, CHANGELOG and Status lines ---------------------------------------------------------------------------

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


def test_the_restated_records_bullets():
    # from v1.948 (row REC22, review iter-885 should-fix 1 and nit 3) each gives the words Python 3.11 and 3.14 add
    [v1_941] = [line for line in _item("v1.941") if line.startswith("  - Records: ")]
    for words in ("Through v1.940 `None` or a number raised a bare `TypeError` (`" + NOT_ITERABLE + "`, `<type>` the "
                  "value's type name, the words ending `" + ENDS_3_14 + "` from Python 3.14) from v1.938's check",
                  "raised a bare `TypeError` there (`" + LIST_INDICES + "`, the same with `tuple` for a tuple, and `"
                  + STRING_INDICES + "` for a string, with `" + AFTER_3_11 + "` after it from Python 3.11), one that "
                  "held",
                  "(restated at v1.943, row REC17, where it said the last for all three; its quotes restated at "
                  "v1.945, row REC19, where they gave the `NoneType` message for a number and a string's for a list "
                  "or a tuple, and at v1.948, row REC22, where they gave Python 3.10's words for every version)."):
        assert v1_941.count(words) == 1, words
    assert "(`argument of type 'NoneType' is not iterable`)" not in v1_941
    assert "there (`string indices must be integers`), one" not in v1_941
    assert "`tuple indices` for a tuple" not in v1_941 and "type name) from v1.938's check" not in v1_941
    [v1_943] = [line for line in _item("v1.943") if line.startswith("  - Records (")]
    assert v1_943.count("`None` or a number raises `TypeError` (`" + NOT_ITERABLE + "`, the words ending `" + ENDS_3_14
                        + "` from Python 3.14), a list, a tuple or a string `AttributeError` (`" + NO_GET + "`), "
                        "`<type>` the value's type name (quotes restated at v1.945, row REC19, where they named "
                        "`NoneType` and `str` for every type, and at v1.948, row REC22, where they gave Python 3.10's "
                        "words for every version), one that holds `\"anomaly\"` is passed by") == 1
    assert "'NoneType' is not iterable" not in v1_943 and "`'str' object has no attribute 'get'`" not in v1_943
    assert "(`argument of type '<type>' is not iterable`), a list" not in v1_943


def test_design_8_3_holds_v1_945_after_v1_943():
    # named test_design_8_3_ends_with_v1_945_after_v1_943 until v1.946 (row REC20), whose item follows it
    lines = _eight3()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.945 ")]
    [v1_943] = [i for i, line in enumerate(lines) if line.startswith("- v1.943 ")]
    assert at == v1_943 + 8
    assert lines[at].startswith("- v1.945 `report`, `opportunities` and `budget_report`, docs and tests (row REC19, "
                                "review iter-883 nits 1 and 2, 8.3 v1.941 and v1.943): ")
    assert lines[at].endswith("No function, row or message changes, so every README transcript and evidence file "
                              "keeps its bytes.")
    assert [line.split(" (")[0].split(":")[0] for line in lines[at + 1:at + 6]] == [
        "  - Messages", "  - Why", "  - Restated in place", "  - Tests", "  - Not in this version"]
    assert lines[at + 6].startswith("- v1.946 ")  # from v1.946 (row REC20)
    item = "\n".join(lines[at:at + 6])
    for words in ("`None`, `5` and `1.5` raise `TypeError: " + NOT_ITERABLE + "` at a key test",
                  "and from Python 3.14 the words end `" + ENDS_3_14 + "`",
                  "`[1, 2]`, `(\"t\",)` and `\"abc\"` raise `AttributeError: " + NO_GET + "` at `rec.get`",
                  "raise `TypeError` at `rec[\"cost_usd\"]`, `" + LIST_INDICES + "`, the same with `tuple` for a "
                  "tuple, and `" + STRING_INDICES + "` for a string, with `" + AFTER_3_11 + "` after it from Python "
                  "3.11, where `opportunities` raises the `AttributeError`",
                  "These are CPython's words on 3.10 to 3.14, the versions CI runs; the library writes none of them",
                  "(tests/test_report_record_quoted_messages.py)",
                  # restated at v1.948 (row REC22, review iter-885 should-fix 2 and nit 4)
                  "  - Messages: by `report` and `opportunities`, `None`, `5` and `1.5` raise",
                  "`<type>` `list`, `tuple` or `str`, in `report` the first `rec.get` past its check loop, "
                  "`rec.get(\"attempt\", 0)` in its row loop or with `shadow=True` `rec.get(\"shadow\")` before it, "
                  "and in `opportunities` `rec.get(\"shadow\")` in its check loop;",
                  "the library writes none of them (restated at v1.948, row REC22, where it named no function for "
                  "its first two groups and one `rec.get` for both).",
                  "through `_logged_call` and, where it passes the value, `_check_summed`, as v1.940's "
                  "`budget_report` ran the two: `None`, `5` and `1.5` raise in the first, `[1, 2]`, `(\"t\",)` and "
                  "`\"abc\"` pass both and the three holding `cost_usd` raise in the second (restated at v1.948, row "
                  "REC22, where it said all nine ran through both), and",
                  "`report` and `opportunities` refusing a record that is no mapping by its place (row REC16). "
                  "`model_routing.__all__` is unchanged."):
        assert item.count(words) == 1, words
    assert "through `_logged_call` and `_check_summed`, the two checks" not in item  # from v1.948 (row REC22)
    for line in lines[at:at + 6]:
        assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000


def test_the_python_versions_named_are_ci_s():
    ci = (DESIGN.parent / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert ci.count('python-version: ["3.10", "3.11", "3.12", "3.13", "3.14"]') == 1


V1_945_LINE = (
    "- v1.945 (2026-12-13): docs and tests (8.3, row REC19, review iter-883 nits 1 and 2). 8.3 v1.941's and v1.943's "
    "Records bullets quote the Python message each value raises with its own type, `argument of type '<type>' is not "
    "iterable` and `'<type>' object has no attribute 'get'`, and a list's, tuple's or string's own indices message, "
    "where they gave the `NoneType` and `str` messages for every type; v1.945 states the words Python 3.11 and 3.14 "
    "add. No package module, README transcript or evidence file changes.")


def test_the_changelog_holds_v1_945_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_945_and_its_clause_ends_the_status_line until v1.950 (row DOC103),
    # whose clause pushed it off
    # named test_the_changelog_holds_v1_945_and_its_clause_comes_second_in_the_status_line until v1.949 (row
    # REC23), whose clause pushed v1.944's off
    # named test_the_changelog_ends_with_v1_945_and_the_status_line_leads_with_it until v1.946 (row REC20),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-8] == V1_945_LINE
    assert changelog[-9].startswith("- v1.944 (2026-12-13): ")
    assert sum(line.startswith("- v1.945 ") for line in changelog) == 1
    assert V1_945_LINE.isascii() and not any(d in V1_945_LINE for d in NO_DASH)
    assert len(V1_945_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.952, 2026-12-13 (v1.952, ")  # from v1.946 (row REC20)
    assert "; v1.945, " not in status and "(row REC19)" not in status  # from v1.950 (row DOC103)
    assert "; v1.944, " not in status and "(row REC18)" not in status  # from v1.949 (row REC23)
    assert "with its own type and the words Python 3.11 and 3.14 add" not in status
    assert "; v1.941, " not in status and "(row REC10)" not in status  # from v1.946 (row REC20)
    assert "; v1.940, " not in status and "(row REC7)" not in status  # v1.945's clause pushed v1.940's off
    assert status.endswith(" (row REC22); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()


# --- v1.948 (row REC22): the spec, CHANGELOG and Status lines ------------------------------------------------------

def test_design_8_3_holds_v1_948_after_v1_947():
    # named test_design_8_3_ends_with_v1_948_after_v1_947 until v1.949 (row REC23), whose item follows it
    lines = _eight3()
    [at] = [i for i, line in enumerate(lines) if line.startswith("- v1.948 ")]
    [v1_947] = [i for i, line in enumerate(lines) if line.startswith("- v1.947 ")]
    assert at == v1_947 + 7
    assert lines[at].startswith("- v1.948 `report`, `opportunities` and `budget_report`, docs and tests (row REC22, "
                                "review iter-885 should-fix 1 and 2 and nits 1 to 4, 8.3 v1.941, v1.943 and "
                                "v1.945): ")
    assert lines[at].endswith("No function, row or message changes, so every README transcript and evidence file "
                              "keeps its bytes.")
    assert [line.split(" (")[0].split(":")[0] for line in lines[at + 1:at + 7]] == [
        "  - Quotes", "  - Checks", "  - Messages", "  - Tests", "  - Restated in place", "  - Not in this version"]
    assert lines[at + 7].startswith("- v1.949 ")  # from v1.949 (row REC23)
    item = "\n".join(lines[at:at + 7])
    for words in ("v1.941's Records bullet ends `None`'s or a number's message `" + ENDS_3_14 + "` from Python "
                  "3.14, puts `" + AFTER_3_11 + "` after a string's indices message from Python 3.11, and gives a "
                  "tuple's as the same with `tuple`",
                  "v1.945's Status clause says v1.945 states those words, as its CHANGELOG line does",
                  "v1.940's `budget_report` ran `_check_summed(place, rec, _SPENT)` on a record `_logged_call` "
                  "passed",
                  "`_logged_call` true and `_check_summed` returning `None`, as none holds `cost_usd`, `_SPENT`'s one "
                  "key",
                  "the direct test of v1.941's `any other passed that check`.",
                  "in `report` the first past its check loop, `rec.get(\"attempt\", 0)` in its row loop or with "
                  "`shadow=True` `rec.get(\"shadow\")` before it, and in `opportunities` `rec.get(\"shadow\")` in "
                  "its check loop.",
                  "(tests/test_report_record_quoted_messages.py, nits 1 and 2)",
                  "the words Python 3.11 and 3.14 add are one constant each",
                  "each marked restated at v1.948, row REC22, and v1.945's Status clause.",
                  "`report` and `opportunities` refusing a record that is no mapping by its place (row REC16). "
                  "`model_routing.__all__` is unchanged."):
        assert item.count(words) == 1, words
    for line in lines[at:at + 7]:
        assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000


def test_the_three_that_pass_both_checks_are_the_sequences():
    # the Checks bullet's middle group, by the helpers v1.940's budget_report ran, and the other six by where they
    # raise
    passed = [v for v in NUMBERS + SEQUENCES + HOLDING
              if not isinstance(_raised_or_none(_logged_call, v), Exception)
              and _raised_or_none(_check_summed, 0, v, _SPENT) is None]
    assert passed == SEQUENCES


def _raised_or_none(fn, *args):
    try:
        fn(*args)
    except Exception as error:   # the one value a test reads is the exception
        return error
    return None


V1_948_LINE = (
    "- v1.948 (2026-12-13): docs and tests (8.3, row REC22, review iter-885 should-fix 1 and 2 and nits 1 to 4). "
    "8.3 v1.941's and v1.943's Records bullets give the words Python 3.11 and 3.14 add to the messages they quote; "
    "v1.945's Status clause says v1.945 states them; v1.945's Tests bullet says which of v1.940's two checks each "
    "value runs through, and a test runs the three that pass both. No package module, README transcript or "
    "evidence file changes.")


def test_the_changelog_holds_v1_948_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_948_and_its_clause_comes_second_in_the_status_line until v1.952 (row
    # LOG2), whose clause pushed v1.947's off
    # named test_the_changelog_ends_with_v1_948_and_the_status_line_leads_with_it until v1.949 (row REC23),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-5] == V1_948_LINE
    assert changelog[-6].startswith("- v1.947 (2026-12-13): ")
    assert sum(line.startswith("- v1.948 ") for line in changelog) == 1
    assert V1_948_LINE.isascii() and not any(d in V1_948_LINE for d in NO_DASH)
    assert len(V1_948_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.952, 2026-12-13 (v1.952, ")  # from v1.949 (row REC23)
    assert status.count(
        "(row REC23); v1.948, docs and tests: 8.3 v1.941's and v1.943's Records bullets give the words Python 3.11 "
        "and 3.14 add to the messages they quote, v1.945's Status clause says v1.945 states those words, and "
        "v1.945's Tests bullet says which of v1.940's two checks each value runs through (row REC22); earlier "
        "versions are in CHANGELOG.md)") == 1
    assert "; v1.947, " not in status and "(row REC21)" not in status  # from v1.952 (row LOG2)
    assert "; v1.943, " not in status and "(row REC17)" not in status  # v1.948's clause pushed v1.943's off
    assert "; v1.944, " not in status and "(row REC18)" not in status  # from v1.949 (row REC23)
    assert status.endswith(" (row REC22); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
