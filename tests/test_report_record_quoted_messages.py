"""DESIGN 8.3 v1.945 (row REC19, review iter-883 nits 1 and 2): the quoted Python messages name each type.

Docs and tests, no behaviour change: 8.3 v1.941's and v1.943's Records bullets quoted
`argument of type 'NoneType' is not iterable` for `None` or a number, `'str' object has no attribute 'get'` for a
list, a tuple or a string, and `string indices must be integers` for a list, a tuple or a string that holds
`cost_usd`, while each message names the value's own type and Python 3.11 and 3.14 add words. The tests below run
each value and check the quoted form, `<type>` the value's type name and the running Python's words, against
`str(exception)`.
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

NUMBERS = [None, 5, 1.5]
SEQUENCES = [[1, 2], ("t",), "abc"]
HOLDING = [["cost_usd"], ("cost_usd",), "cost_usd"]


def not_iterable(value):
    """The quoted form on the running Python: from 3.14 the words end `is not a container or iterable`."""
    form = NOT_ITERABLE.replace("<type>", type(value).__name__)
    if sys.version_info >= (3, 14):
        form = form.replace(" is not iterable", " is not a container or iterable")
    return form


def no_get(value):
    return NO_GET.replace("<type>", type(value).__name__)


def indices(value):
    """`list indices ...`, the same with `tuple` for a tuple, and for a string `string indices must be integers`,
    with `, not 'str'` after it from Python 3.11."""
    if isinstance(value, str):
        return STRING_INDICES + (", not 'str'" if sys.version_info >= (3, 11) else "")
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


def test_the_old_quotes_hold_for_one_type_only():
    assert str(_raised(report, [5])) != NOT_ITERABLE.replace("<type>", "NoneType")
    assert str(_raised(report, [[1, 2]])) != NO_GET.replace("<type>", "str")
    assert str(_raised(report, [["cost_usd"]])) != STRING_INDICES
    assert {not_iterable(v) for v in NUMBERS} == {not_iterable(None).replace("NoneType", t)
                                                   for t in ("NoneType", "int", "float")}


def test_the_forms_by_python_version():
    tail = "is not a container or iterable" if sys.version_info >= (3, 14) else "is not iterable"
    assert not_iterable(None) == f"argument of type 'NoneType' {tail}"
    assert indices("cost_usd") == ("string indices must be integers, not 'str'" if sys.version_info >= (3, 11)
                                   else "string indices must be integers")
    assert indices(("cost_usd",)) == "tuple indices must be integers or slices, not str"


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
    [v1_941] = [line for line in _item("v1.941") if line.startswith("  - Records: ")]
    for words in ("Through v1.940 `None` or a number raised a bare `TypeError` (`argument of type '<type>' is not "
                  "iterable`, `<type>` the value's type name) from v1.938's check",
                  "raised a bare `TypeError` there (`list indices must be integers or slices, not str`, `tuple "
                  "indices` for a tuple, `string indices must be integers` for a string), one that held",
                  "(restated at v1.943, row REC17, where it said the last for all three; its quotes restated at "
                  "v1.945, row REC19, where they gave the `NoneType` message for a number and a string's for a list "
                  "or a tuple)."):
        assert v1_941.count(words) == 1, words
    assert "(`argument of type 'NoneType' is not iterable`)" not in v1_941
    assert "there (`string indices must be integers`), one" not in v1_941
    [v1_943] = [line for line in _item("v1.943") if line.startswith("  - Records (")]
    assert v1_943.count("`None` or a number raises `TypeError` (`argument of type '<type>' is not iterable`), a list, "
                        "a tuple or a string `AttributeError` (`'<type>' object has no attribute 'get'`), `<type>` the "
                        "value's type name (quotes restated at v1.945, row REC19, where they named `NoneType` and `str` "
                        "for every type), one that holds `\"anomaly\"` is passed by") == 1
    assert "'NoneType' is not iterable" not in v1_943 and "`'str' object has no attribute 'get'`" not in v1_943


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
                  "and from Python 3.14 the words end `is not a container or iterable`",
                  "`[1, 2]`, `(\"t\",)` and `\"abc\"` raise `AttributeError: " + NO_GET + "` at `rec.get`",
                  "raise `TypeError` at `rec[\"cost_usd\"]`, `" + LIST_INDICES + "`, the same with `tuple` for a "
                  "tuple, and `" + STRING_INDICES + "` for a string, with `, not 'str'` after it from Python 3.11, "
                  "where `opportunities` raises the `AttributeError`",
                  "These are CPython's words on 3.10 to 3.14, the versions CI runs; the library writes none of them.",
                  "(tests/test_report_record_quoted_messages.py)",
                  "through `_logged_call` and `_check_summed`, the two checks v1.940's `budget_report` ran",
                  "`report` and `opportunities` refusing a record that is no mapping by its place (row REC16). "
                  "`model_routing.__all__` is unchanged."):
        assert item.count(words) == 1, words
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


def test_the_changelog_holds_v1_945_and_its_clause_comes_second_in_the_status_line():
    # named test_the_changelog_ends_with_v1_945_and_the_status_line_leads_with_it until v1.946 (row REC20),
    # whose line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-2] == V1_945_LINE
    assert changelog[-3].startswith("- v1.944 (2026-12-13): ")
    assert sum(line.startswith("- v1.945 ") for line in changelog) == 1
    assert V1_945_LINE.isascii() and not any(d in V1_945_LINE for d in NO_DASH)
    assert len(V1_945_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.946, 2026-12-13 (v1.946, ")  # from v1.946 (row REC20)
    assert status.count(
        "(row REC20); v1.945, docs and tests: 8.3 v1.941's and v1.943's Records bullets quote the Python message "
        "each value raises with its own type and the words Python 3.11 and 3.14 add (row REC19); v1.944, docs and "
        "tests: ") == 1
    assert "; v1.941, " not in status and "(row REC10)" not in status  # from v1.946 (row REC20)
    assert "; v1.940, " not in status and "(row REC7)" not in status  # v1.945's clause pushed v1.940's off
    assert status.endswith(" (row REC12); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
