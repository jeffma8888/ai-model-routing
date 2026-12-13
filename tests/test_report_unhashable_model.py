"""DESIGN 8.3 v1.930 (row PRICE1f, the iter 863 finding): a record whose `model` cannot be a dict key is unpriced.

Through v1.929 `report(..., registry=...)` asked `model in registry` of each record, and `Registry.__contains__`
looks the ID up in a dict, so one log line whose `model` is a JSON array or object raised `TypeError: unhashable
type` whatever `sides` was. From v1.930 such a record is one whose `model` the registry lacks: counted in
`unpriced_attempts`, named in `unpriced_models` by `str`, as `by="model"` names its group, and its group's
`cost_at_current_prices_usd` is None. `Registry.__contains__` is kept.
Committed ahead of the code (v1.930 red commit): every test below that passes a `registry` beside such a record, or
reads the docstring, fails on v1.929.
"""

import copy
import json
from pathlib import Path

import pytest

from model_routing import report
from test_report_current_prices import cli, log, record, registry, write_registry
from test_report_sides import pair_log
from test_select_pair import registry as pair_registry

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PRICE_KEYS = ["cost_at_current_prices_usd", "unpriced_attempts", "unpriced_models"]
COST_KEYS = ["root_cost_usd", "leaf_cost_usd", "unpriced_pair_attempts"]
ARRAY = ["v/a", "v/b"]
OBJECT = {"root": "v/a", "leaf": "v/b"}
# by hand: `str` of each, as `by="model"` names the group and `unpriced_models` the model
ARRAY_NAME = "['v/a', 'v/b']"
OBJECT_NAME = "{'root': 'v/a', 'leaf': 'v/b'}"
NO_DASH = ("\u2013", "\u2014")


def bad(model, call_id="c9", task="t1"):
    """A v1.729 log record (tests/test_report_current_prices.py) whose `model` is `model`."""
    return dict(record(call_id, "v/a", task, 300, 100, 0.0014), model=model)


def by_group(rows):
    return {row["group"]: row for row in rows}


def without(row, keys):
    return {key: value for key, value in row.items() if key not in keys}


def test_the_names_by_hand():
    assert (str(ARRAY), str(OBJECT)) == (ARRAY_NAME, OBJECT_NAME)


# --- v1.729's three keys ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("model, name", [(ARRAY, ARRAY_NAME), (OBJECT, OBJECT_NAME)])
def test_by_model_the_record_is_counted_and_named_and_every_other_row_keeps_its_value(model, name):
    rows = by_group(report(log() + [bad(model)], registry=registry()))
    assert [rows[name][key] for key in PRICE_KEYS] == [None, 1, [name]]
    assert rows[name]["attempts"] == 1
    before = by_group(report(log(), registry=registry()))
    assert {g: r for g, r in rows.items() if g != name} == before


@pytest.mark.parametrize("model, name", [(ARRAY, ARRAY_NAME), (OBJECT, OBJECT_NAME)])
def test_by_task_its_group_is_unpriced_and_the_other_group_keeps_its_value(model, name):
    rows = by_group(report(log() + [bad(model)], by="task", registry=registry()))
    assert [rows["t1"][key] for key in PRICE_KEYS] == [None, 1, [name]]
    before = by_group(report(log(), by="task", registry=registry()))
    assert rows["t2"] == before["t2"]
    assert before["t1"]["cost_at_current_prices_usd"] == 0.0079   # c1 0.006 + c3 0.0019, now None


def test_every_other_key_is_the_report_without_a_registry():
    logged = log() + [bad(ARRAY), bad(OBJECT, "c10", "t2")]
    for by in ("model", "task", "flavor", "family"):
        rows = report(logged, by=by, registry=registry())
        assert [without(row, PRICE_KEYS) for row in rows] == report(logged, by=by)
        assert [list(row)[-3:] for row in rows] == [PRICE_KEYS] * len(rows)


def test_both_in_one_group_beside_a_model_the_registry_lacks_are_named_once_each_and_sorted():
    logged = log() + [bad(ARRAY, "c9", "t2"), bad(OBJECT, "c10", "t2"), bad(ARRAY, "c11", "t2")]
    rows = by_group(report(logged, by="task", registry=registry()))
    # c4 on v/gone, then the three: `[` (0x5B) sorts before `v` (0x76), and `v` before `{` (0x7B)
    assert [rows["t2"][key] for key in PRICE_KEYS] == [None, 4, [ARRAY_NAME, "v/gone", OBJECT_NAME]]
    assert rows["t1"]["cost_at_current_prices_usd"] == 0.0079


def test_report_changes_no_record():
    logged = log() + [bad(ARRAY), bad(OBJECT, "c10")]
    before = copy.deepcopy(logged)
    report(logged, registry=registry(), sides=True)
    assert logged == before


# --- with sides=True: v1.925's keys and v1.729's -----------------------------------------------------------------

def side_record(model):
    """call-1's answered side record (tests/test_report_sides.py `pair_log`) under another `model`."""
    records, _, _ = pair_log()
    return dict(records[2], call_id=f"call-{model!r}", model=model)


@pytest.mark.parametrize("model", [["r/strong", "l/cheap"], {"root": "r/strong", "leaf": "l/cheap"}])
def test_a_side_record_is_counted_by_both_unpriced_keys(model):
    records, _, _ = pair_log()
    base = report(records, by="task", sides=True, registry=pair_registry())
    [task] = report(records + [side_record(model)], by="task", sides=True, registry=pair_registry())
    [before] = base
    assert [task[key] for key in COST_KEYS] == [None, None, 1] and before["unpriced_pair_attempts"] == 0
    assert task["unpriced_attempts"] == before["unpriced_attempts"] + 1 == 4   # the three side records' pair IDs
    assert task["unpriced_models"] == sorted(before["unpriced_models"] + [str(model)])
    assert task["pair_attempts"] == before["pair_attempts"] + 1 == 4
    rows = by_group(report(records + [side_record(model)], sides=True, registry=pair_registry()))
    assert [rows[str(model)][key] for key in COST_KEYS + PRICE_KEYS] == [None, None, 1, None, 1, [str(model)]]


@pytest.mark.parametrize("model", [["r/strong", "l/cheap"], {"root": "r/strong", "leaf": "l/cheap"}])
def test_without_sides_the_pair_log_counts_it_too(model):
    records, _, _ = pair_log()
    [before] = report(records, by="task", registry=pair_registry())
    [task] = report(records + [side_record(model)], by="task", registry=pair_registry())
    assert (task["unpriced_attempts"], task["unpriced_models"]) == (
        before["unpriced_attempts"] + 1, sorted(before["unpriced_models"] + [str(model)]))
    assert not any(key in task for key in COST_KEYS)


# --- Registry.__contains__ is kept --------------------------------------------------------------------------------

@pytest.mark.parametrize("model", [ARRAY, OBJECT])
def test_registry_contains_still_raises_for_an_id_that_cannot_be_a_dict_key(model):
    with pytest.raises(TypeError, match="unhashable type"):
        model in registry()   # noqa: B015, the lookup itself is what is tested
    assert "v/a" in registry() and "v/gone" not in registry() and 7 not in registry() and None not in registry()


# --- the CLI's report --current-prices, which calls report -----------------------------------------------------

def test_the_cli_prints_such_a_log_and_names_the_model(tmp_path):
    path = tmp_path / "calls.jsonl"
    path.write_text("".join(json.dumps(rec) + "\n" for rec in log() + [bad(ARRAY)]), encoding="utf-8")
    code, out, err = cli(["report", "--log", str(path), "--current-prices", write_registry(tmp_path), "--json"])
    assert (code, err) == (0, "")
    rows = by_group(json.loads(out))
    assert [rows[ARRAY_NAME][key] for key in PRICE_KEYS] == [None, 1, [ARRAY_NAME]]


# --- the docstring and the spec ----------------------------------------------------------------------------------

def test_the_docstring_names_v1_930():
    doc = " ".join(report.__doc__.split())
    assert doc.count("From v1.930 a ``model`` that cannot be a dict key, a JSON array or object, is one the registry "
                     "lacks, named by ``str``.") == 1


def _eight3():
    design = DESIGN.read_text(encoding="utf-8")
    return design[design.index("### 8.3 "):design.index("## 9. ")]


def test_design_8_3_states_v1_930():
    # named test_design_8_3_states_v1_930_last until v1.934 (row REC1), whose item follows it
    lines = _eight3().split("\n")
    lead = ("- v1.930 `report(records, by=\"model\", audits=None, cache=False, shadow=False, anomalies=False, "
            "registry=None, rate_limited=False, deadline_cut=False, sides=False)` (row PRICE1f, the iter 863 finding, "
            "8.3 v1.729 and v1.579): a record whose `model` is a JSON array or object is counted unpriced")
    [mine] = [line for line in lines if line.startswith(lead)]
    at = lines.index(mine)
    assert lines[at - 1].startswith("  - Not in this version: v1.729's `cost_at_current_prices_usd` priced from the "
                                    "side costs")   # v1.925's last sub-bullet
    subs = lines[at + 1:at + 6]
    assert [line.split(":", 1)[0].split(" (")[0] for line in subs] == [
        "  - Repricing", "  - Sides", "  - Unchanged", "  - Tests", "  - Not in this version"]
    assert lines[at + 6].startswith("- v1.934 `report(")   # from v1.934 (row REC1) its item follows
    text = "\n".join([mine] + subs)
    for kept in ("With `registry=None`, the default, every row is v1.929's, key for key.",
                 "`unpriced_models` names it by `str`, as v1.729 names every unpriced `model` and `by=\"model\"` "
                 "names its group, so `[\"r/strong\", \"l/cheap\"]` is named `['r/strong', 'l/cheap']`",
                 "raised `TypeError: unhashable type` for such a `model` whatever `sides` was",
                 "as 8.3 v1.579 reads a `call_id` that cannot be a dict key as matching no other record",
                 "is counted there and, from v1.930, in `unpriced_attempts` too",
                 "`Registry.__contains__` (4.1), so `model_id in registry` still raises `TypeError` for a "
                 "`model_id` that cannot be a dict key, as `in` on a `dict` does",
                 "(tests/test_report_unhashable_model.py)",
                 "`model_routing.__all__` is unchanged."):
        assert text.count(kept) == 1, kept
    for line in [mine] + subs:
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000 and not any(d in line for d in NO_DASH)


def test_v1_729_points_to_v1_930():
    assert _eight3().count(
        "and `unpriced_models`, their distinct `model` values, sorted (each named by `str`, and from v1.930 a `model` "
        "that cannot be a dict key, a JSON array or object, is one the registry lacks, 8.3 v1.930; pointer added at "
        "v1.930, row PRICE1f). So an unpriced record is never priced at zero") == 1


def test_the_changelog_holds_v1_930_and_its_clause_ends_the_status_line():
    # named test_the_changelog_holds_v1_930_and_its_clause_comes_second_in_the_status_line until v1.934 (row
    # REC1), whose clause pushed v1.929's off
    # named test_the_changelog_ends_with_v1_930_and_the_status_line_leads_with_it until v1.931 (row DOC101), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-5]
    assert last.startswith("- v1.930 (2026-12-12): spec, code and tests (8.3, row PRICE1f, the iter 863 finding). "
                           "`report(..., registry=...)` counts a record whose `model` is a JSON array or object, which "
                           "cannot be a dict key, in `unpriced_attempts`")
    assert last.endswith("`Registry.__contains__` is kept. A log with no such record reports as before, and so do "
                         "every README transcript and evidence file.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.930 ") for line in changelog) == 1
    assert changelog[-6].startswith("- v1.929 (2026-12-12): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.934, 2026-12-13 (v1.934, ")  # from v1.931 (row DOC101)
    assert status.count("(row DOC101); v1.930, spec, code and tests: `report(..., registry=...)` counts a record "
                        "whose `model` is a JSON array or object unpriced, where it raised `TypeError` (row "
                        "PRICE1f); earlier versions are in CHANGELOG.md)") == 1  # from v1.934 (row REC1)
    assert "; v1.929, " not in status and "(row DOC98)" not in status  # from v1.934 (row REC1)
    # v1.930's clause pushed v1.925's (row DEL1ib) off; the line's last clause is the one the endswith below names
    assert "; v1.925, " not in status and "(row DEL1ib)" not in status
    assert status.endswith("(row PRICE1f); earlier versions are in CHANGELOG.md)")
