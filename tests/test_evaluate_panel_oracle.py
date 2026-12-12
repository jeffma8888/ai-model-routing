"""v1.910 (DESIGN 12.3, row ENSEMBLE1a, the first part of row ENSEMBLE1): a panel bound in the evaluator.

With ``panel_oracle_k=k`` ``evaluate`` gains a last key, ``panel_oracle``: per (bar, flavor), over the cells whose
(bar, task, seed) has k models that are no cascade passing 5.2's measured rules on calibration, the k cheapest of
them as a panel, an item correct when any member is and every member charged, beside ``routed``, ``oracle`` and
``best_on_calibration`` on the same cells. The fixture makes the members plain: on ``qa`` (60 items) ``v/even`` is
right on the even items and ``v/odd`` on the odd ones, so the two together are right on every item, ``v/mid`` on
two items in three, ``v/top`` on all but one in ten, and ``v/refuse`` refuses every item (``correct`` false), so it
is the cheapest model and never passes; on ``hard`` (40 items) only ``v/top`` is ever right, so no (bar, seed) of it
has two passing models. The expected rows are built below from ``split_items`` and ``wilson_lower_bound`` by the
rule as 12.3 states it, never read back from ``evaluate``'s own panel.
"""
from __future__ import annotations

import json
import random
from math import fsum
from pathlib import Path

import pytest

from decision_hash import decision_sha256
from model_routing import evaluate, outcomes_from_rows, split_items
from model_routing.stats import wilson_lower_bound

ROOT = Path(__file__).resolve().parents[1]

COST = {"v/refuse": 0.0005, "v/even": 0.001, "v/odd": 0.002, "v/mid": 0.005, "v/top": 0.010}
SINGLES = sorted(COST)
RUN = {"bars": [0.1, 0.99], "seeds": range(4), "min_samples": 5}
STRATEGIES = ["panel_oracle", "routed", "oracle", "best_on_calibration"]
ROW_KEYS = ["bar", "flavor", "k", "cells", "members", "success", "cost_per_item_usd", "real_panel", "race"]


def _right(task, model, i, odd_like_even=False):
    if model == "v/refuse":
        return False
    if task == "hard":
        return model == "v/top" and i % 4 != 3
    if model == "v/even" or (model == "v/odd" and odd_like_even):
        return i % 2 == 0
    if model == "v/odd":
        return i % 2 == 1
    if model == "v/mid":
        return i % 3 != 0
    return i % 10 != 0


def _rows(cascade=False, odd_like_even=False):
    rows = []
    for task, n in (("qa", 60), ("hard", 40)):
        for i in range(n):
            item = f"{task[0]}{i:02d}"
            for m in SINGLES:
                rows.append({"task": task, "item": item, "model": m,
                             "correct": _right(task, m, i, odd_like_even), "cost_usd": COST[m]})
            if cascade:
                cheap = _right(task, "v/even", i)
                rows.append({"task": task, "item": item, "model": "v/even>v/top@check", "escalated": not cheap,
                             "correct": cheap or _right(task, "v/top", i),
                             "cost_usd": COST["v/even"] + (0.0 if cheap else COST["v/top"])})
    return rows


def _outcomes(**kwargs):
    return outcomes_from_rows(_rows(**kwargs))


def _table(outcomes):
    return {(o.task, o.item, o.model): o for o in outcomes}


def _items(outcomes, task):
    return sorted({o.item for o in outcomes if o.task == task})


def _panel(outcomes, task, seed, bar, k, min_samples, confidence=0.95):
    """The 12.3 v1.910 panel of (bar, task, seed) by its rule, None with fewer than k passing."""
    table = _table(outcomes)
    cal, _ = split_items(_items(outcomes, task), seed)
    singles = sorted({o.model for o in outcomes if ">" not in o.model})
    passing = []
    for m in singles:
        ok = sum(table[task, i, m].correct for i in cal)
        if len(cal) >= min_samples and wilson_lower_bound(ok, len(cal), confidence) >= bar:
            passing.append(m)
    passing.sort(key=lambda m: (fsum(table[task, i, m].cost_usd for i in cal) / len(cal), m))
    return passing[:k] if len(passing) >= k else None


def _expected(outcomes, result, k, min_samples=5):
    """Each (bar, flavor) row by 12.3 v1.910, each strategy's counts and costs summed from the outcomes."""
    table = _table(outcomes)
    rows = []
    for bar in result["config"]["bars"]:
        for flavor in result["config"]["flavors"]:
            cells = [c for c in result["cells"] if c["bar"] == bar and c["flavor"] == flavor]
            correct = {s: 0 for s in STRATEGIES}
            cost = {s: [] for s in STRATEGIES}
            members, n, items = {}, 0, 0
            for c in cells:
                panel = _panel(outcomes, c["task"], c["seed"], bar, k, min_samples)
                if panel is None:
                    continue
                n += 1
                _, held = split_items(_items(outcomes, c["task"]), c["seed"])
                items += len(held)
                for m in panel:
                    members[m] = members.get(m, 0) + 1
                singles = sorted({o.model for o in outcomes if ">" not in o.model})
                correct["panel_oracle"] += sum(any(table[c["task"], i, m].correct for m in panel) for i in held)
                cost["panel_oracle"].append(fsum(table[c["task"], i, m].cost_usd for i in held for m in panel))
                correct["oracle"] += sum(any(table[c["task"], i, m].correct for m in singles) for i in held)
                cost["oracle"].append(c["cost_usd"]["oracle"])
                for s in ("routed", "best_on_calibration"):
                    m = c["models"][s]
                    correct[s] += sum(table[c["task"], i, m].correct for i in held)
                    cost[s].append(c["cost_usd"][s])
            rows.append({"bar": bar, "flavor": flavor, "k": k, "cells": n, "members": dict(sorted(members.items())),
                         "success": {s: (correct[s] / items if n else None) for s in STRATEGIES},
                         "cost_per_item_usd": {s: (fsum(cost[s]) / items if n else None) for s in STRATEGIES},
                         "real_panel": "unavailable", "race": "unavailable"})
    return rows


# sha256 of evaluate(_outcomes(), **RUN) and of the cascade fixture's run with cost_per_correct=True, by
# decision_sha256 (tests/decision_hash.py), taken on 6d724a2 (v1.909), before the keyword existed
DIGEST = "d07ad9f79e59a63af8cdcd5293cc601042eed090a0b003d82ffb9c6ee5a51c2e"
DIGEST_CASCADE = "c77d24c3f8334d05305fa196870128de12276f90593bd2d5727be5e174ff2fd7"


def test_without_the_option_the_dict_is_v1_909s():
    result = evaluate(_outcomes(), **RUN)
    assert "panel_oracle" not in result
    assert decision_sha256(result) == DIGEST
    cascade = evaluate(_outcomes(cascade=True), **RUN, cost_per_correct=True)
    assert decision_sha256(cascade) == DIGEST_CASCADE
    assert evaluate(_outcomes(), **RUN, panel_oracle_k=None) == result
    assert all("panel_oracle" not in c for c in result["cells"])


def test_the_rows_are_the_ones_the_rule_gives():
    outcomes = _outcomes()
    result = evaluate(outcomes, **RUN, panel_oracle_k=2)
    assert list(result)[-1] == "panel_oracle"
    rows = result["panel_oracle"]
    assert rows == _expected(outcomes, result, 2)
    assert [(r["bar"], r["flavor"]) for r in rows] == [(0.1, "cost_effective"), (0.1, "cost_blind"),
                                                       (0.99, "cost_effective"), (0.99, "cost_blind")]
    for row in rows:
        assert list(row) == ROW_KEYS
        assert list(row["success"]) == STRATEGIES and list(row["cost_per_item_usd"]) == STRATEGIES
        assert type(row["k"]) is int and type(row["cells"]) is int
    # at 0.1 every qa seed has its panel, v/even with v/odd (v/refuse never passes), and no hard seed has one
    low = rows[0]
    assert low["cells"] == 4 and low["members"] == {"v/even": 4, "v/odd": 4}
    assert low["success"]["panel_oracle"] == 1.0 and low["success"]["oracle"] == 1.0
    held = sum(len(split_items(_items(outcomes, "qa"), s)[1]) for s in range(4))
    assert low["cost_per_item_usd"]["panel_oracle"] == fsum([COST["v/even"] + COST["v/odd"]] * held) / held
    assert low["cost_per_item_usd"]["panel_oracle"] == pytest.approx(0.003, rel=1e-12)
    # routed differs by flavor, the panel does not
    assert rows[0]["members"] == rows[1]["members"] and rows[0]["success"]["panel_oracle"] == \
        rows[1]["success"]["panel_oracle"]
    # at 0.99 no model passes: no cell has a panel, so every value is None
    for row in rows[2:]:
        assert row["cells"] == 0 and row["members"] == {}
        assert set(row["success"].values()) == {None} and set(row["cost_per_item_usd"].values()) == {None}


@pytest.mark.parametrize("k, members", [(3, ["v/even", "v/mid", "v/odd"]),
                                        (4, ["v/even", "v/mid", "v/odd", "v/top"])])
def test_the_members_are_the_k_cheapest_passing_models(k, members):
    outcomes = _outcomes()
    result = evaluate(outcomes, **RUN, panel_oracle_k=k)
    assert result["panel_oracle"] == _expected(outcomes, result, k)
    assert result["panel_oracle"][0]["members"] == {m: 4 for m in members}
    assert result["panel_oracle"][0]["cost_per_item_usd"]["panel_oracle"] == pytest.approx(
        sum(COST[m] for m in members), rel=1e-12)


def test_a_panel_needs_k_passing_models():
    # five models, but v/refuse never passes, so a panel of five never forms
    result = evaluate(_outcomes(), **RUN, panel_oracle_k=5)
    assert [r["cells"] for r in result["panel_oracle"]] == [0, 0, 0, 0]
    # a min_samples above every calibration split leaves no model passing
    result = evaluate(_outcomes(), bars=[0.1], seeds=range(2), min_samples=1000, panel_oracle_k=2)
    assert [r["cells"] for r in result["panel_oracle"]] == [0, 0]
    assert all(set(r["success"].values()) == {None} for r in result["panel_oracle"])


def test_a_refusal_is_a_failure_and_every_member_is_charged():
    # v/odd right on the even items too: the panel of v/even and v/odd misses every odd item, both charged
    outcomes = _outcomes(odd_like_even=True)
    result = evaluate(outcomes, **RUN, panel_oracle_k=2)
    low = result["panel_oracle"][0]
    assert low["members"] == {"v/even": 4, "v/odd": 4}
    held = [split_items(_items(outcomes, "qa"), s)[1] for s in range(4)]
    even = sum(int(i[1:]) % 2 == 0 for h in held for i in h)
    assert low["success"]["panel_oracle"] == even / sum(len(h) for h in held)
    assert low["cost_per_item_usd"]["panel_oracle"] == pytest.approx(0.003, rel=1e-12)
    assert result["panel_oracle"] == _expected(outcomes, result, 2)


def test_a_cascade_is_never_a_member_nor_counted_in_the_bound_on_k():
    outcomes = _outcomes(cascade=True)
    result = evaluate(outcomes, **RUN, panel_oracle_k=2)
    assert result["panel_oracle"] == _expected(outcomes, result, 2)
    assert all(">" not in m for r in result["panel_oracle"] for m in r["members"])
    with pytest.raises(ValueError, match=r"^panel_oracle_k 6 is more than the 5 models that are no cascade"):
        evaluate(outcomes, **RUN, panel_oracle_k=6)
    assert evaluate(outcomes, **RUN, panel_oracle_k=5)["panel_oracle"][0]["cells"] == 0


@pytest.mark.parametrize("bad", [True, False, 1, 0, -2, 2.0, 2.5, "2", [2]])
def test_a_bad_k_raises(bad):
    with pytest.raises(ValueError, match=r"^panel_oracle_k must be None or an integer >= 2, got "):
        evaluate(_outcomes(), **RUN, panel_oracle_k=bad)


def test_more_than_the_models_raises():
    with pytest.raises(ValueError, match=r"^panel_oracle_k 6 is more than the 5 models that are no cascade$"):
        evaluate(_outcomes(), **RUN, panel_oracle_k=6)


def test_the_rows_are_the_same_for_the_outcomes_in_any_order():
    outcomes = list(_outcomes())
    shuffled = outcomes[:]
    random.Random(910).shuffle(shuffled)
    first = evaluate(outcomes, **RUN, panel_oracle_k=2)
    assert json.dumps(evaluate(shuffled, **RUN, panel_oracle_k=2), sort_keys=True) == json.dumps(first, sort_keys=True)


def _subsection(design, heading):
    return design.split(f"\n### {heading} ", 1)[1].split("\n### ", 1)[0]


def test_design_and_changelog_state_v1_910():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    assert ("\n### 12.3 `evaluate(outcomes, bars, seeds=range(10), flavors=(\"cost_effective\", \"cost_blind\"), "
            "calibration_fraction=0.5, min_samples=30, confidence=0.95, cost_per_correct=False, pairs=None, "
            "panel_oracle_k=None) -> dict`\n") in design
    section = _subsection(design, "12.3")
    lead = "- v1.910 panel bound (row ENSEMBLE1a): a last keyword, `panel_oracle_k=None`, "
    assert design.count(lead) == 1 and lead in section
    assert "then `real_panel` and `race`, both `\"unavailable\"`. Without it the dict is v1.909's, bit for bit" in section
    assert "  - Not in this version: the CLI option and the run on the RouterBench matrix (row ENSEMBLE1b)\n" in section
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert changelog.count("\n- v1.910 (2026-12-11): spec, code and tests (12.3, row ENSEMBLE1a, the first part of "
                           "row ENSEMBLE1). `evaluate` takes `panel_oracle_k=None`; ") == 1


def test_the_note_s_panel_line_states_the_bound_as_shipped():
    # research/production-lessons.md's Fusion lesson (the SCOUT iter 410 rule: a shipped change is never called planned)
    text = (ROOT / "research" / "production-lessons.md").read_text(encoding="utf-8")
    lesson = text.split("### A panel of models can beat the best single model: score both on the same items, at their "
                        "cost\n", 1)[1].split("\n### ", 1)[0]
    line = next(l for l in lesson.split("\n") if l.startswith("- In this library:"))
    assert "It scores no panel." not in line and "The change: a panel bound in the evaluator" not in line
    assert ("From v1.910 `evaluate(..., panel_oracle_k=k)` bounds a panel: an item is correct when any of the k "
            "cheapest models that pass the bar on calibration is, with all k charged, ") in line
    assert "a real panel and a race are `unavailable`" in line
    assert "The change: that bound printed in `model-routing evaluate`." in line
