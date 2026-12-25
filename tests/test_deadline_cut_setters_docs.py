"""Row HEALTH3e (review iter-1089 should-fix 1): the docstrings name every loop that sets `.deadline_cut`.

To v1.1105 the `RateLimited` and `BudgetExceeded` class docstrings said `deadline_cut` "is what `Executor.call`'s
route loop sets" and cited 7 v1.877 alone, their constructor comments said "which the route loop sets", and
`AllModelsFailed`'s comment said "set by the route loop that cut them", while from v1.899 the pair loop of
`.call_pair`, and from v1.901 that of a hand-off given a `harness`, sets it on whichever of the three it raises, as
DESIGN 7 v1.899 and 4.6 v1.873's contract (restated at v1.1105) state. Each docstring and comment now names the pair
loop beside the route loop. Docstrings and comments only: no function, message or output changes, and no DESIGN or
CHANGELOG line. The behaviour is pinned in tests/test_executor_deadline_pair.py and
tests/test_executor_deadline_delegated_pair.py (a cut pair call's `AllModelsFailed`, `RateLimited` and pending
downgrade `BudgetExceeded` each carry the pairs not started).
"""

import inspect
from pathlib import Path

import pytest

from model_routing import AllModelsFailed, BudgetExceeded, RateLimited

DESIGN = Path(__file__).resolve().parents[1] / "DESIGN.md"

ROUTE_LOOP = ("``deadline_cut``, ``()``, is what ``Executor.call``'s route loop sets on the {target} it raises after "
              "a whole-call deadline cut entries: the IDs of the entries not started, in route order (7 v1.877); ")
PAIR_LOOP = ("the pair loop of ``Executor.call_pair`` and of ``Executor.call_delegated`` given a ``harness`` sets it on "
             "the one it raises after a deadline cut pairs: the IDs of the pairs not started, in route order (7 v1.899 "
             "and v1.901).")


def _doc(obj):
    return " ".join(obj.__doc__.split())


@pytest.mark.parametrize("cls, target", [(RateLimited, "last refusal"), (BudgetExceeded, "pending downgrade refusal")])
def test_the_refusal_docstrings_name_the_pair_loop_beside_the_route_loop(cls, target):
    doc = _doc(cls)
    assert doc.count(ROUTE_LOOP.format(target=target) + PAIR_LOOP) == 1
    assert doc.count("``deadline_cut``") == 1  # one sentence states who sets it
    assert "which the route loop sets" not in doc


def test_rate_limiteds_health_sentence_follows_unchanged_and_still_names_the_route_loop():
    doc = _doc(RateLimited)
    after = doc[doc.index(PAIR_LOOP) + len(PAIR_LOOP):]
    assert after.startswith(" ``health_moves``, ``()``, is what that route loop sets on the one it raises after a "
                            "health rule skipped entries of the call")  # only the route loop sets it (4.6 v1.873)


def test_all_models_faileds_docstring_names_both_loops():
    assert _doc(AllModelsFailed).endswith(
        "``.deadline_cut`` holds the IDs of the route entries a whole-call deadline left unstarted, in route order, "
        "``()`` with none (DESIGN 7 v1.876): ``Executor.call``'s route loop sets it, and the pair loop of "
        "``Executor.call_pair`` and of ``Executor.call_delegated`` given a ``harness`` sets it to the pairs not "
        "started (DESIGN 7 v1.899 and v1.901).")


@pytest.mark.parametrize("cls, comment", [
    (RateLimited, "# 7 v1.877, v1.899: the entries or pairs cut, which the route or pair loop sets"),
    (BudgetExceeded, "# 7 v1.877, v1.899: the entries or pairs cut, which the route or pair loop sets"),
    (AllModelsFailed, "# DESIGN 7 v1.876 and v1.899: set by the route or pair loop that cut them"),
])
def test_each_constructor_comment_names_both_loops(cls, comment):
    [line] = [x.strip() for x in inspect.getsource(cls.__init__).split("\n") if "self.deadline_cut" in x]
    assert line == "self.deadline_cut: tuple = ()  " + comment
    assert len("        " + line) <= 120


def test_the_versions_cited_are_design_7s_bullets_and_v1_899_states_every_raise_carries_the_pairs():
    text = DESIGN.read_text(encoding="utf-8")
    seven = text[text.index("## 7. Execution with fallback"):text.index("## 8. Monitoring")].split("\n")
    heads = {line.split(" ")[1] for line in seven if line.startswith("- v1.")}
    assert {"v1.876", "v1.877", "v1.899", "v1.901"} <= heads
    [v1_899] = [line for line in seven if line.startswith("- v1.899 ")]
    assert v1_899.count("whichever it raises carries the IDs of the pairs not started, in route order, as "
                        "`.deadline_cut`, `()` when none was cut (v1.876, v1.877)") == 1
