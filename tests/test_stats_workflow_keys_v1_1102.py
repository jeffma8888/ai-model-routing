"""DESIGN 4.8 v1.1102 (row STKEY1a, review iter-1076 must-fix 1 and 2 read on v1.710; 4.3 v1.1095):
`Stats.add_workflow_runs` refuses a `workflow_id`, a step or a route that is a `str` subclass, with a `ValueError`
naming the argument, the value and its type, before any count is added, as `.add` refuses one as a task or a model
from v1.1095. To v1.1101 a subclass whose `__hash__` returns 42 was held beside the `str` it equals as a second
combination that `.save` wrote alike and `Stats.load` merged, and one whose `__eq__`, `__contains__` or truth is its
own let in a part that `.save` wrote and `Stats.load` refuses. Committed ahead of the code (v1.1102 red commit);
review iter-1084 then had `routes` and each pair read once, so a container whose later read differs is keyed by
the values checked.
"""

import json
from pathlib import Path

import pytest

from model_routing import Stats
from model_routing.stats import calibrate_from_results
from model_routing.tasks import Workflow

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WID_WORDS = "workflow_id must be a non-empty string without '@', got "
ROUTES_WORDS = "routes must be a list or tuple of at least two (step, route) pairs of non-empty strings, got "
P = [("a", "x/one"), ("b", "x/two")]
PAIRS = (("a", "x/one"), ("b", "x/two"))
HEAD = "- v1.1102 workflow keys (row STKEY1a, review iter-1076 must-fix 1 and 2 read on v1.710; 4.3 v1.1095): "
RESTATED = ("`add_workflow_runs` took one to v1.1101 and refuses one from v1.1102 (4.8 v1.1102; restated at v1.1102, "
            "row STKEY1a, where it said `add_workflow_runs` still takes one). ")
CLAUSE = ("v1.1102, spec, code and tests: `Stats.add_workflow_runs` refuses a `workflow_id`, step or route that is a "
          "`str` subclass, naming it and its type, as `.add` refuses one as a task or model from v1.1095, so no "
          "subclass's own `__hash__` holds a second combination that a save writes alike and a load merges, and "
          "none's `__eq__`, `__contains__` or truth lets in a value a load refuses (row STKEY1a)")
LINE = ("- v1.1102 (2026-12-23): spec, code and tests (4.8, row STKEY1a, review iter-1076 must-fix 1 and 2). "
        "`Stats.add_workflow_runs` refuses a `workflow_id`, step or route that is a `str` subclass, with a "
        "`ValueError` naming it and its type, as `.add` refuses one as a task or model from v1.1095, so a "
        "subclass's own `__hash__` no longer holds a second combination that a save writes alike and a load "
        "merges. `Workflow` is unchanged.")


class Name(str):
    pass


class AlwaysNe(str):
    def __ne__(self, other):
        return True


class NeverEq(str):
    def __eq__(self, other):
        return False

    __hash__ = str.__hash__


class Hash42(str):  # review iter-1076 must-fix 2, read on 4.8 v1.710
    def __hash__(self):
        return 42


class NoHash(str):
    __hash__ = None


class NoAt(str):
    def __contains__(self, item):
        return False


class Truthy(str):
    def __bool__(self):
        return True


# each subclass with its text as the workflow_id, as a step and as a route
CASES = [(Name, "w", "a", "x/one"), (AlwaysNe, "", "", ""), (NeverEq, "", "", ""), (Hash42, "w", "a", "x/one"),
         (NoHash, "w", "a", "x/one"), (NoAt, "w@x", "a", "x/one"), (Truthy, "", "", "")]
CASE_IDS = ["plain", "ne_true_empty", "eq_false_empty", "hash_42", "hash_none", "contains_false_at", "truthy_empty"]


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _held():
    stats = Stats()
    stats.add_workflow_runs("w", P, 3, 10, 0.3)
    return stats


def _sub(value):
    return f"{str.__repr__(value)} of type {type(value).__name__}"


@pytest.mark.parametrize("cls, wid, step, route", CASES, ids=CASE_IDS)
@pytest.mark.parametrize("position", ["workflow_id", "step", "route"])
def test_a_str_subclass_in_each_position_is_refused_naming_its_type_and_nothing_is_added(position, cls, wid, step,
                                                                                         route):
    stats = _held()
    if position == "workflow_id":
        value = cls(wid)
        args = (value, P)
    elif position == "step":
        value = cls(step)
        args = ("w", [(value, "x/one"), ("b", "x/two")])
    else:
        value = cls(route)
        args = ("w", [("a", value), ("b", "x/two")])
    with pytest.raises(ValueError) as info:
        stats.add_workflow_runs(*args, 8, 10, 0.8)
    words = WID_WORDS if position == "workflow_id" else f"{position} must be a non-empty string, got "
    assert str(info.value) == words + _sub(value)
    assert stats.workflow_ids() == ["w"] and stats.workflow_runs("w") == {PAIRS: (3, 10, 0.3)}


def test_the_workflow_id_is_checked_before_the_routes():
    with pytest.raises(ValueError) as info:
        Stats().add_workflow_runs(Hash42("w"), [(Hash42("a"), "x/one"), ("b", "x/two")], 1, 1, 0.1)
    assert str(info.value) == WID_WORDS + "'w' of type Hash42"
    with pytest.raises(ValueError) as info:
        Stats().add_workflow_runs(5, [(Hash42("a"), "x/one"), ("b", "x/two")], 1, 1, 0.1)
    assert str(info.value) == WID_WORDS + "5"


def test_each_pair_is_read_in_order_step_then_route_ahead_of_v1_710s_check():
    with pytest.raises(ValueError) as info:
        Stats().add_workflow_runs("w", [("a", Hash42("x/one")), (Hash42("b"), "x/two")], 1, 1, 0.1)
    assert str(info.value) == "route must be a non-empty string, got 'x/one' of type Hash42"
    with pytest.raises(ValueError) as info:
        Stats().add_workflow_runs("w", [("a", 5), (Hash42("b"), "x/two")], 1, 1, 0.1)
    assert str(info.value) == "step must be a non-empty string, got 'b' of type Hash42"
    with pytest.raises(ValueError) as info:
        Stats().add_workflow_runs("w", [(Hash42("a"), "x/one"), ("a", "x/two")], 1, 1, 0.1)
    assert str(info.value) == "step must be a non-empty string, got 'a' of type Hash42"


@pytest.mark.parametrize("workflow_id", [5, None, "", "w@x", b"w"], ids=["int", "None", "empty", "at", "bytes"])
def test_a_workflow_id_that_is_no_subclass_keeps_v1_710s_words(workflow_id):
    with pytest.raises(ValueError) as info:
        Stats().add_workflow_runs(workflow_id, P, 1, 1, 0.1)
    assert str(info.value) == WID_WORDS + repr(workflow_id)


@pytest.mark.parametrize("routes", [
    [("a", 5), ("b", "x/two")], [("a", ""), ("b", "x/two")], [("a", "x/one")], "ab",
    [("a", "x/one", Hash42("z")), ("b", "x/two")], [(Hash42("a"), "x/one")], [Hash42("ab"), ("b", "x/two")],
], ids=["route_int", "route_empty", "one_pair", "str", "three_long_pair_with_subclass", "one_subclass_pair",
        "subclass_as_pair"])
def test_a_routes_of_the_wrong_shape_or_a_part_that_is_no_str_keeps_v1_710s_words(routes):
    with pytest.raises(ValueError) as info:
        Stats().add_workflow_runs("w", routes, 1, 1, 0.1)
    assert str(info.value) == ROUTES_WORDS + repr(routes)


def test_no_two_combinations_a_save_writes_alike_are_held(tmp_path):
    stats = _held()
    for args in [(Hash42("w"), P), (NeverEq("w"), P), ("w", [(Hash42("a"), "x/one"), ("b", "x/two")]),
                 ("w", [("a", Hash42("x/one")), ("b", "x/two")]), ("w", [(Hash42("a"), "x/one"), ("a", "x/two")])]:
        with pytest.raises(ValueError, match=r" of type (Hash42|NeverEq)$"):
            stats.add_workflow_runs(*args, 8, 10, 0.8)
    path = tmp_path / "s.json"
    stats.save(path)
    assert json.loads(path.read_text(encoding="utf-8"))["workflow_runs"] == [
        {"workflow": "w", "routes": [{"step": "a", "route": "x/one"}, {"step": "b", "route": "x/two"}],
         "successes": 3, "trials": 10, "cost_usd": 0.3}]
    back = Stats.load(path)
    assert back.workflow_ids() == stats.workflow_ids() == ["w"]
    assert back.workflow_runs("w") == stats.workflow_runs("w") == {PAIRS: (3, 10, 0.3)}


class ChangingPair(list):  # review iter-1084 must-fix 1: a Hash42 step from the read `at` on
    def __init__(self, values, at):
        super().__init__(values)
        self.reads, self.at = 0, at

    def __iter__(self):
        self.reads += 1
        return iter((Hash42("a") if self.reads >= self.at else "a", "x/one"))


class ChangingRoutes(list):  # the same for the outer container: a Hash42 step in its first pair from read `at` on
    def __init__(self, at):
        super().__init__([("a", "x/one"), ("b", "x/two")])
        self.reads, self.at = 0, at

    def __iter__(self):
        self.reads += 1
        return iter(((Hash42("a") if self.reads >= self.at else "a", "x/one"), ("b", "x/two")))


class LongPair(list):
    def __len__(self):
        return 2


def _plain_keys(stats):
    return all(type(name) is str for workflow_id, routes in stats._workflows
               for name in (workflow_id,) + tuple(x for pair in routes for x in pair))


@pytest.mark.parametrize("make", [lambda: ChangingPair(["a", "x/one"], 2), lambda: ChangingPair(["a", "x/one"], 3),
                                  lambda: ChangingRoutes(2), lambda: ChangingRoutes(3)],
                         ids=["pair_from_read_2", "pair_from_read_3", "routes_from_read_2", "routes_from_read_3"])
def test_a_container_whose_later_read_differs_is_read_once_and_keyed_by_that_read(tmp_path, make):
    container = make()
    routes = container if isinstance(container, ChangingRoutes) else [container, ("b", "x/two")]
    stats = _held()
    stats.add_workflow_runs("w", routes, 8, 10, 0.8)
    assert container.reads == 1
    assert _plain_keys(stats) and stats.workflow_runs("w") == {PAIRS: (11, 20, pytest.approx(1.1))}
    path = tmp_path / "s.json"
    stats.save(path)
    assert Stats.load(path).workflow_runs("w") == stats.workflow_runs("w")


@pytest.mark.parametrize("make", [lambda: ChangingPair(["a", "x/one"], 1), lambda: ChangingRoutes(1)],
                         ids=["pair", "routes"])
def test_a_container_whose_first_read_holds_a_subclass_is_refused_read_once(make):
    container = make()
    routes = container if isinstance(container, ChangingRoutes) else [container, ("b", "x/two")]
    stats = _held()
    with pytest.raises(ValueError) as info:
        stats.add_workflow_runs("w", routes, 8, 10, 0.8)
    assert str(info.value) == "step must be a non-empty string, got 'a' of type Hash42" and container.reads == 1
    assert stats.workflow_runs("w") == {PAIRS: (3, 10, 0.3)}


def test_a_pair_whose_len_says_two_while_it_yields_three_keeps_v1_710s_words():
    routes = [LongPair(["a", "x/one", "z"]), ("b", "x/two")]
    with pytest.raises(ValueError) as info:
        Stats().add_workflow_runs("w", routes, 1, 1, 0.1)
    assert str(info.value) == ROUTES_WORDS + repr(routes)


def test_a_str_workflow_id_step_and_route_are_kept_by_a_save_and_a_load(tmp_path):
    stats = _held()
    stats.add_workflow_runs("w", P, 8, 10, 0.8)
    stats.add_workflow_runs("v", [("c", "x/one"), ("d", "x/two")], 1, 2, 0.2)
    path = tmp_path / "s.json"
    stats.save(path)
    back = Stats.load(path)
    assert back.workflow_ids() == ["v", "w"]
    assert back.workflow_runs("w") == {PAIRS: (11, 20, pytest.approx(1.1))}
    assert back.workflow_runs("v") == {(("c", "x/one"), ("d", "x/two")): (1, 2, 0.2)}


def test_a_run_line_of_a_workflow_whose_id_is_a_subclass_is_refused_naming_the_row():
    workflow = Workflow(id="w", steps=("a", "b"), bar=0.5)
    object.__setattr__(workflow, "id", Hash42("w"))  # from v1.1124 (row WF1) Workflow refuses a subclass id when built
    row = {"workflow": "w", "routes": [{"step": "a", "route": "x/one"}, {"step": "b", "route": "x/two"}],
           "correct": True, "cost_usd": 0.1}
    with pytest.raises(ValueError) as info:
        calibrate_from_results([row], workflows={"w": workflow})
    assert str(info.value) == f"{WID_WORDS}'w' of type Hash42: {row!r}"
    plain = calibrate_from_results([row], workflows={"w": Workflow(id="w", steps=("a", "b"), bar=0.5)})
    assert plain.workflow_runs("w") == {PAIRS: (1, 1, 0.1)}


def test_merge_keeps_every_combination():
    other = Stats()
    other.add_workflow_runs("w", P, 1, 2, 0.2)
    merged = _held().merge(other)
    assert merged.workflow_runs("w") == {PAIRS: (4, 12, pytest.approx(0.5))}


def test_the_docstring_names_the_check():
    doc = " ".join(Stats.add_workflow_runs.__doc__.split())
    assert "``workflow_id``, each step and each route must be a ``str`` whose type is ``str`` itself, so a " \
           "``str`` subclass is refused, its type named (DESIGN 4.8 v1.1102)." in doc


def _block():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith(HEAD)]
    return lines, at


def test_the_block_follows_v1_1060s_tests_item():
    # named test_the_block_ends_4_8_after_v1_1060s_tests_item until v1.1124 (row WF1), whose block follows it
    lines, at = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_json_depth_v1_1060.py): ")
    assert [x.split(":")[0] for x in lines[at + 1:at + 5]] == [
        "  - v1.1102 checks", "  - v1.1102 the rule", "  - v1.1102 unchanged", "  - v1.1102 code and tests"]
    assert lines[at + 5].startswith("- v1.1124 a workflow's id and steps in a task name's form, ")  # from v1.1124 (row WF1)
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head] == "### 4.8 Workflows (`tasks.py`, v1.709, row CHAIN1a)"
    for x in lines[at:at + 5]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    checks = lines[at + 1]
    assert "`" + WID_WORDS + "'w' of type Hash42`" in checks
    assert "`step must be a non-empty string, got 'a' of type Hash42`" in checks
    assert "`route must be a non-empty string, got 'x/one' of type Hash42`" in checks
    assert "Not a breaking change by v1.1095's reading of the Engineering rule: " in lines[at + 2]
    assert "`routes` is read once into a `tuple`, and each pair that is a `list` or `tuple` once into a `tuple`, " \
        "before any of these checks of them, and every check and the combination's key use those tuples" in checks
    assert "(review iter-1084 must-fix 1: " in checks and "`too many values to unpack (expected 2)`." in checks
    assert "tests/test_stats_workflow_keys_v1_1102.py" in lines[at + 4]


def test_v1_1095s_checks_item_is_restated_in_place():
    text = DESIGN.read_text(encoding="utf-8")
    [line] = [x for x in text.split("\n") if x.startswith("  - v1.1095 checks: ")]
    assert line.count(RESTATED) == 1 and text.count(RESTATED) == 1
    assert "`add_workflow_runs` still takes one (4.8 v1.710)" not in text
    assert _no_dash(line) and len(line.encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1102_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1102_and_the_status_line_leads_with_it until v1.1103 (row HEALTH3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1102_and_its_clause_comes_second_in_the_status_line until v1.1106 (row TASKN1),
    # whose clause made v1.1102's the line's last, and
    # test_the_changelog_holds_v1_1102_and_its_clause_ends_the_status_line until v1.1107 (row CI38a),
    # whose clause pushed v1.1102's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-103] == LINE
    assert line[-104].startswith("- v1.1101 (2026-12-23): ")
    assert line[-102].startswith("- v1.1103 (2026-12-24): ")  # from v1.1103 (row HEALTH3)
    assert line[-101].startswith("- v1.1104 (2026-12-24): ")  # from v1.1104 (row HEALTH3c)
    assert line[-100].startswith("- v1.1105 (2026-12-24): ")  # from v1.1105 (row HEALTH3d)
    assert line[-99].startswith("- v1.1106 (2026-12-24): ")  # from v1.1106 (row TASKN1)
    assert line[-98].startswith("- v1.1107 (2026-12-24): ")  # from v1.1107 (row CI38a)
    assert line[-97].startswith("- v1.1108 (2026-12-25): ")  # from v1.1108 (row BUD1)
    assert line[-96].startswith("- v1.1109 (2026-12-25): ")  # from v1.1109 (row BUD2)
    assert line[-95].startswith("- v1.1110 (2026-12-25): ")  # from v1.1110 (row TASKN2)
    assert line[-94].startswith("- v1.1111 (2026-12-25): ")  # from v1.1111 (row TASKN3)
    assert line[-93].startswith("- v1.1112 (2026-12-25): ")  # from v1.1112 (row TASKN2a)
    assert line[-92].startswith("- v1.1113 (2026-12-25): ")  # from v1.1113 (row HEALTH3f)
    assert line[-91].startswith("- v1.1114 (2026-12-25): ")  # from v1.1114 (row SLICE1)
    assert line[-90].startswith("- v1.1115 (2026-12-25): ")  # from v1.1115 (row SLICE2)
    assert line[-89].startswith("- v1.1116 (2026-12-25): ")  # from v1.1116 (row CI38c)
    assert line[-88].startswith("- v1.1117 (2026-12-25): ")  # from v1.1117 (row SLICE3)
    assert line[-87].startswith("- v1.1118 (2026-12-25): ")  # from v1.1118 (row SLICE4)
    assert line[-86].startswith("- v1.1119 (2026-12-25): ")  # from v1.1119 (row SCOPE2)
    assert line[-85].startswith("- v1.1120 (2026-12-25): ")  # from v1.1120 (row HEALTH4)
    assert line[-84].startswith("- v1.1121 (2026-12-25): ")  # from v1.1121 (row FAM1b)
    assert line[-83].startswith("- v1.1122 (2026-12-25): ")  # from v1.1122 (row POL3)
    assert line[-82].startswith("- v1.1123 (2026-12-25): ")  # from v1.1123 (row SHADOW1)
    assert line[-81].startswith("- v1.1124 (2026-12-25): ")  # from v1.1124 (row WF1)
    assert line[-80].startswith("- v1.1125 (2026-12-25): ")  # from v1.1125 (row PRIOR2)
    assert line[-79].startswith("- v1.1126 (2026-12-26): ")  # from v1.1126 (row PRIOR1)
    assert line[-78].startswith("- v1.1127 (2026-12-26): ")  # from v1.1127 (row CASC1)
    assert line[-77].startswith("- v1.1128 (2026-12-26): ")  # from v1.1128 (row SCOPE3)
    assert line[-76].startswith("- v1.1129 (2026-12-26): ")  # from v1.1129 (row CI38d)
    assert line[-75].startswith("- v1.1130 (2026-12-26): ")  # from v1.1130 (row CI38e)
    assert line[-74].startswith("- v1.1131 (2026-12-26): ")  # from v1.1131 (row BUD3)
    assert line[-73].startswith("- v1.1132 (2026-12-26): ")  # from v1.1132 (row STKEY2)
    assert line[-72].startswith("- v1.1133 (2026-12-26): ")  # from v1.1133 (row STKEY3)
    assert line[-71].startswith("- v1.1134 (2026-12-26): ")  # from v1.1134 (row BUD4)
    assert line[-70].startswith("- v1.1135 (2026-12-26): ")  # from v1.1135 (row TASK3)
    assert line[-69].startswith("- v1.1136 (2026-12-26): ")  # from v1.1136 (row TASK4)
    assert line[-68].startswith("- v1.1137 (2026-12-26): ")  # from v1.1137 (row JSON6)
    assert line[-67].startswith("- v1.1138 (2026-12-26): ")  # from v1.1138 (row BUDF1)
    assert line[-66].startswith("- v1.1139 (2026-12-26): ")  # from v1.1139 (row ITEMS1)
    assert line[-65].startswith("- v1.1140 (2026-12-26): ")  # from v1.1140 (row REPBY1)
    assert line[-64].startswith("- v1.1141 (2026-12-26): ")  # from v1.1141 (row CI38f)
    assert line[-63].startswith("- v1.1142 (2026-12-26): ")  # from v1.1142 (row CI38g)
    assert line[-62].startswith("- v1.1143 (2026-12-27): ")  # from v1.1143 (row OUTC1)
    assert line[-61].startswith("- v1.1144 (2026-12-27): ")  # from v1.1144 (row EST1)
    assert line[-60].startswith("- v1.1145 (2026-12-27): ")  # from v1.1145 (row EST1a)
    assert line[-59].startswith("- v1.1146 (2026-12-27): ")  # from v1.1146 (row SPLIT1)
    assert line[-58].startswith("- v1.1147 (2026-12-27): ")  # from v1.1147 (row CI38h)
    assert line[-57].startswith("- v1.1148 (2026-12-27): ")  # from v1.1148 (row CI38i)
    assert line[-56].startswith("- v1.1149 (2026-12-27): ")  # from v1.1149 (row SPLIT1a)
    assert line[-55].startswith("- v1.1150 (2026-12-27): ")  # from v1.1150 (row TASK5)
    assert line[-54].startswith("- v1.1151 (2026-12-28): ")  # from v1.1151 (row TASK5a)
    assert line[-53].startswith("- v1.1152 (2026-12-29): ")  # from v1.1152 (row RW2)
    assert line[-52].startswith("- v1.1153 (2026-12-29): ")  # from v1.1153 (row RW2a)
    assert line[-51].startswith("- v1.1154 (2026-12-29): ")  # from v1.1154 (row RW2b)
    assert line[-50].startswith("- v1.1155 (2026-12-29): ")  # from v1.1155 (row TIER1)
    assert line[-49].startswith("- v1.1156 (2026-12-29): ")  # from v1.1156 (row TASKTOK1)
    assert line[-48].startswith("- v1.1157 (2026-12-29): ")  # from v1.1157 (row DELEV1)
    assert line[-47].startswith("- v1.1158 (2026-12-29): ")  # from v1.1158 (row WIL1)
    assert line[-46].startswith("- v1.1159 (2026-12-29): ")  # from v1.1159 (row OUTC2)
    assert line[-45].startswith("- v1.1160 (2026-12-29): ")  # from v1.1160 (row EVTOK1)
    assert line[-44].startswith("- v1.1161 (2026-12-29): ")  # from v1.1161 (row STCNT1)
    assert line[-43].startswith("- v1.1162 (2026-12-29): ")  # from v1.1162 (row STCNT2)
    assert line[-42].startswith("- v1.1163 (2026-12-29): ")  # from v1.1163 (row STCNT3)
    assert line[-41].startswith("- v1.1164 (2026-12-29): ")  # from v1.1164 (row STTOK1)
    assert line[-40].startswith("- v1.1165 (2026-12-29): ")  # from v1.1165 (row STTOK2)
    assert line[-39].startswith("- v1.1166 (2026-12-29): ")  # from v1.1166 (row CALTOK1)
    assert line[-38].startswith("- v1.1167 (2026-12-29): ")  # from v1.1167 (row DELOVF1)
    assert line[-37].startswith("- v1.1168 (2026-12-29): ")  # from v1.1168 (row BRFST1)
    assert line[-36].startswith("- v1.1169 (2026-12-29): ")  # from v1.1169 (row PRTDIG1)
    assert line[-35].startswith("- v1.1170 (2026-12-30): ")  # from v1.1170 (row WFOVF1)
    assert line[-34].startswith("- v1.1171 (2026-12-30): ")  # from v1.1171 (row PROCOVF1)
    assert line[-33].startswith("- v1.1172 (2026-12-30): ")  # from v1.1172 (row DELOVF2)
    assert line[-32].startswith("- v1.1173 (2026-12-30): ")  # from v1.1173 (row DELOVF3)
    assert line[-31].startswith("- v1.1174 (2026-12-30): ")  # from v1.1174 (row DELOVF4)
    assert line[-30].startswith("- v1.1175 (2026-12-30): ")  # from v1.1175 (row PAIRC1)
    assert line[-29].startswith("- v1.1176 (2026-12-30): ")  # from v1.1176 (row EST2)
    assert line[-28].startswith("- v1.1177 (2026-12-30): ")  # from v1.1177 (row OVF1)
    assert line[-27].startswith("- v1.1178 (2026-12-30): ")  # from v1.1178 (row SHOWN2)
    assert line[-26].startswith("- v1.1179 (2026-12-31): ")  # from v1.1179 (row SHOWN3)
    assert line[-25].startswith("- v1.1180 (2026-12-31): ")  # from v1.1180 (row SHOWN4)
    assert line[-24].startswith("- v1.1181 (2026-12-31): ")  # from v1.1181 (row SHOWN11)
    assert line[-23].startswith("- v1.1182 (2026-12-31): ")  # from v1.1182 (row SHOWN12)
    assert line[-22].startswith("- v1.1183 (2026-12-31): ")  # from v1.1183 (row SHOWN13)
    assert line[-21].startswith("- v1.1184 (2026-12-31): ")  # from v1.1184 (row RW3)
    assert line[-20].startswith("- v1.1185 (2026-12-31): ")  # from v1.1185 (row COMPTOK1)
    assert line[-19].startswith("- v1.1186 (2026-12-31): ")  # from v1.1186 (row PAIRTOK1)
    assert line[-18].startswith("- v1.1187 (2026-12-31): ")  # from v1.1187 (row COMPTOK2)
    assert line[-17].startswith("- v1.1188 (2027-01-01): ")  # from v1.1188 (row PAIRTOK4)
    assert line[-16].startswith("- v1.1189 (2027-01-01): ")  # from v1.1189 (row PROV1)
    assert line[-15].startswith("- v1.1190 (2027-01-01): ")  # from v1.1190 (row IDX1)
    assert line[-14].startswith("- v1.1191 (2027-01-01): ")  # from v1.1191 (row IDX2)
    assert line[-13].startswith("- v1.1192 (2027-01-01): ")  # from v1.1192 (row IDX3)
    assert line[-12].startswith("- v1.1193 (2027-01-01): ")  # from v1.1193 (row REG2)
    assert line[-11].startswith("- v1.1194 (2027-01-01): ")  # from v1.1194 (row EXCL2)
    assert line[-10].startswith("- v1.1195 (2027-01-01): ")  # from v1.1195 (row RL1)
    assert line[-9].startswith("- v1.1196 (2027-01-01): ")  # from v1.1196 (row WFSTEP1)
    assert line[-8].startswith("- v1.1197 (2027-01-01): ")  # from v1.1197 (row PROMEX1)
    assert line[-7].startswith("- v1.1198 (2027-01-02): ")  # from v1.1198 (row PROMCOMB1)
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")  # from v1.1199 (row RL2)
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1102 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row HEALTH3); v1.1102, " not in status and CLAUSE not in status  # from v1.1107 (row CI38a), whose clause pushed v1.1102's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row MSG1d)" not in status and "; v1.1097, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1098, " not in status and "(row CAL3c)" not in status  # from v1.1103 (row HEALTH3)
    assert "; v1.1099, " not in status and "(row FAMEX1)" not in status  # from v1.1104 (row HEALTH3c)
    assert "; v1.1100, " not in status and "(row FAM1)" not in status  # from v1.1105 (row HEALTH3d)
    assert "; v1.1101, " not in status and "(row CAL3d)" not in status  # from v1.1106 (row TASKN1)
    assert "; v1.1102, " not in status and "(row STKEY1a)" not in status  # from v1.1107 (row CI38a)
    assert "; v1.1103, " not in status and "(row HEALTH3)" not in status  # from v1.1108 (row BUD1)
    assert "; v1.1104, " not in status and "(row HEALTH3c)" not in status  # from v1.1109 (row BUD2)
    assert "; v1.1105, " not in status and "(row HEALTH3d)" not in status  # from v1.1110 (row TASKN2)
    assert "; v1.1106, " not in status and "(row TASKN1)" not in status  # from v1.1111 (row TASKN3)
    assert "; v1.1107, " not in status and "(row CI38a)" not in status  # from v1.1112 (row TASKN2a)
    assert "; v1.1108, " not in status and "(row BUD1)" not in status  # from v1.1113 (row HEALTH3f)
    assert "; v1.1109, " not in status and "(row BUD2)" not in status  # from v1.1114 (row SLICE1)
    assert "; v1.1110, " not in status and "(row TASKN2)" not in status  # from v1.1115 (row SLICE2)
    assert "; v1.1111, " not in status and "(row TASKN3)" not in status  # from v1.1116 (row CI38c)
    assert "; v1.1112, " not in status and "(row TASKN2a)" not in status  # from v1.1117 (row SLICE3)
    assert "; v1.1113, " not in status and "(row HEALTH3f)" not in status  # from v1.1118 (row SLICE4)
    assert "; v1.1114, " not in status and "(row SLICE1)" not in status  # from v1.1119 (row SCOPE2)
    assert "; v1.1115, " not in status and "(row SLICE2)" not in status  # from v1.1120 (row HEALTH4)
    assert "; v1.1116, " not in status and "(row CI38c)" not in status  # from v1.1121 (row FAM1b)
    assert "; v1.1117, " not in status and "(row SLICE3)" not in status  # from v1.1122 (row POL3)
    assert "; v1.1118, " not in status and "(row SLICE4)" not in status  # from v1.1123 (row SHADOW1)
    assert "; v1.1119, " not in status and "(row SCOPE2)" not in status  # from v1.1124 (row WF1)
    assert "; v1.1120, " not in status and "(row HEALTH4)" not in status  # from v1.1125 (row PRIOR2)
    assert "; v1.1121, " not in status and "(row FAM1b)" not in status  # from v1.1126 (row PRIOR1)
    assert "; v1.1122, " not in status and "(row POL3)" not in status  # from v1.1127 (row CASC1)
    assert "; v1.1123, " not in status and "(row SHADOW1)" not in status  # from v1.1128 (row SCOPE3)
    assert "; v1.1124, " not in status and "(row WF1)" not in status  # from v1.1129 (row CI38d)
    assert "; v1.1125, " not in status and "(row PRIOR2)" not in status  # from v1.1130 (row CI38e)
    assert "; v1.1126, " not in status and "(row PRIOR1)" not in status  # from v1.1131 (row BUD3)
    assert "; v1.1127, " not in status and "(row CASC1)" not in status  # from v1.1132 (row STKEY2)
    assert "; v1.1128, " not in status and "(row SCOPE3)" not in status  # from v1.1133 (row STKEY3)
    assert "; v1.1129, " not in status and "(row CI38d)" not in status  # from v1.1134 (row BUD4)
    assert "; v1.1130, " not in status and "(row CI38e)" not in status  # from v1.1135 (row TASK3)
    assert "; v1.1131, " not in status and "(row BUD3)" not in status  # from v1.1136 (row TASK4)
    assert "; v1.1132, " not in status and "(row STKEY2)" not in status  # from v1.1137 (row JSON6)
    assert "; v1.1133, " not in status and "(row STKEY3)" not in status  # from v1.1138 (row BUDF1)
    assert "; v1.1134, " not in status and "(row BUD4)" not in status  # from v1.1139 (row ITEMS1)
    assert "; v1.1135, " not in status and "(row TASK3)" not in status  # from v1.1140 (row REPBY1)
    assert "; v1.1136, " not in status and "(row TASK4)" not in status  # from v1.1141 (row CI38f)
    assert "; v1.1137, " not in status and "(row JSON6)" not in status  # from v1.1142 (row CI38g)
    assert "; v1.1138, " not in status and "(row BUDF1)" not in status  # from v1.1143 (row OUTC1)
    assert "; v1.1139, " not in status and "(row ITEMS1)" not in status  # from v1.1144 (row EST1)
    assert "; v1.1140, " not in status and "(row REPBY1)" not in status  # from v1.1145 (row EST1a)
    assert "; v1.1141, " not in status and "(row CI38f)" not in status  # from v1.1146 (row SPLIT1)
    assert "; v1.1142, " not in status and "(row CI38g)" not in status  # from v1.1147 (row CI38h)
    assert "; v1.1143, " not in status and "(row OUTC1)" not in status  # from v1.1148 (row CI38i)
    assert "; v1.1144, " not in status and "(row EST1)" not in status  # from v1.1149 (row SPLIT1a)
    assert "; v1.1145, " not in status and "(row EST1a)" not in status  # from v1.1150 (row TASK5)
    assert "; v1.1146, " not in status and "(row SPLIT1)" not in status  # from v1.1151 (row TASK5a)
    assert "; v1.1147, " not in status and "(row CI38h)" not in status  # from v1.1152 (row RW2)
    assert "; v1.1148, " not in status and "(row CI38i)" not in status  # from v1.1153 (row RW2a)
    assert "; v1.1149, " not in status and "(row SPLIT1a)" not in status  # from v1.1154 (row RW2b)
    assert "; v1.1150, " not in status and "(row TASK5)" not in status  # from v1.1155 (row TIER1)
    assert "; v1.1151, " not in status and "(row TASK5a)" not in status  # from v1.1156 (row TASKTOK1)
    assert "; v1.1152, " not in status and "(row RW2)" not in status  # from v1.1157 (row DELEV1)
    assert "; v1.1153, " not in status and "(row RW2a)" not in status  # from v1.1158 (row WIL1)
    assert "; v1.1154, " not in status and "(row RW2b)" not in status  # from v1.1159 (row OUTC2)
    assert "; v1.1155, " not in status and "(row TIER1)" not in status  # from v1.1160 (row EVTOK1)
    assert "; v1.1156, " not in status and "(row TASKTOK1)" not in status  # from v1.1161 (row STCNT1)
    assert "; v1.1157, " not in status and "(row DELEV1)" not in status  # from v1.1162 (row STCNT2)
    assert "; v1.1158, " not in status and "(row WIL1)" not in status  # from v1.1163 (row STCNT3)
    assert "; v1.1159, " not in status and "(row OUTC2)" not in status  # from v1.1164 (row STTOK1)
    assert "; v1.1160, " not in status and "(row EVTOK1)" not in status  # from v1.1165 (row STTOK2)
    assert "; v1.1161, " not in status and "(row STCNT1)" not in status  # from v1.1166 (row CALTOK1)
    assert "; v1.1162, " not in status and "(row STCNT2)" not in status  # from v1.1167 (row DELOVF1)
    assert "; v1.1163, " not in status and "(row STCNT3)" not in status  # from v1.1168 (row BRFST1)
    assert "; v1.1164, " not in status and "(row STTOK1)" not in status  # from v1.1169 (row PRTDIG1)
    assert "; v1.1165, " not in status and "(row STTOK2)" not in status  # from v1.1170 (row WFOVF1)
    assert "; v1.1166, " not in status and "(row CALTOK1)" not in status  # from v1.1171 (row PROCOVF1)
    assert "; v1.1167, " not in status and "(row DELOVF1)" not in status  # from v1.1172 (row DELOVF2)
    assert "; v1.1168, " not in status and "(row BRFST1)" not in status  # from v1.1173 (row DELOVF3)
    assert "; v1.1169, " not in status and "(row PRTDIG1)" not in status  # from v1.1174 (row DELOVF4)
    assert "; v1.1170, " not in status and "(row WFOVF1)" not in status  # from v1.1175 (row PAIRC1)
    assert "; v1.1171, " not in status and "(row PROCOVF1)" not in status  # from v1.1176 (row EST2)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
    assert "; v1.1182, " not in status and "(row SHOWN12)" not in status  # from v1.1187 (row COMPTOK2)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
    assert "; v1.1185, " not in status and "(row COMPTOK1)" not in status  # from v1.1190 (row IDX1)
    assert "; v1.1186, " not in status and "(row PAIRTOK1)" not in status  # from v1.1191 (row IDX2)
    assert "; v1.1187, " not in status and "(row COMPTOK2)" not in status  # from v1.1192 (row IDX3)
    assert "; v1.1188, " not in status and "(row PAIRTOK4)" not in status  # from v1.1193 (row REG2)
    assert "; v1.1189, " not in status and "(row PROV1)" not in status  # from v1.1194 (row EXCL2)
    assert "; v1.1190, " not in status and "(row IDX1)" not in status  # from v1.1195 (row RL1)
    assert "; v1.1191, " not in status and "(row IDX2)" not in status  # from v1.1196 (row WFSTEP1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
