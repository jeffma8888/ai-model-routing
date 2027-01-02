"""DESIGN 5.2 v1.1082 and 7 v1.11 restated at v1.1084 (row ROUTER1b, review iter-1062 should-fix 1 to 3, nits 1 to
5): a key and its task's name differ on an entry the build's check did not see as ``select`` reads it, one added or
replaced after the build or one a mapping's ``items()`` does not list as its ``[]`` answers it; ``_PerCallRouter`` is
built on a briefed copy when a key of the task holds side tokens; a ``priors`` of another type answered as none did
but where 5.2 reads it; the marks quote the words they replaced; the 5.2 heading reads ``Mapping[str, Task]``."""
import dataclasses
import typing
from collections import abc
from pathlib import Path

import pytest

from model_routing import Model, Monitor, NoModelClearsBar, Priors, Registry, Router, Stats, Task
from model_routing import delegation
from model_routing.delegation import decide_delegation

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
WAYS = ("an entry the build's check did not see as `select` reads it: one the caller adds or replaces after the "
        "router is built, or one the mapping's `items()` does not list as its `[]` answers it")
HEADING = "### 5.2 `Router(registry, tasks: Mapping[str, Task], stats: Stats, priors: Priors | None = None)`"
SIDES = dict(root_input_tokens=50_000, root_output_tokens=10_000, leaf_input_tokens=40_000, leaf_output_tokens=8_000)
TOTALS = dict(input_tokens=100_000, output_tokens=20_000)


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _registry():
    return Registry([Model(id="fiction/cheap", family="small", price_in=1.0, price_out=2.0, context_window=8000),
                     Model(id="fiction/mid", family="medium", price_in=3.0, price_out=6.0, context_window=8000)])


def _task(name="judge", **kw):
    return Task(name=name, bar=0.7, min_samples=10, expected_input_tokens=1000, expected_output_tokens=200, **kw)


def _stats():
    """The v1.1082 probe's stats: `judge` clears on fiction/cheap, `other` only on fiction/mid."""
    stats = Stats()
    stats.add("judge", "fiction/cheap", 90, 100)
    stats.add("other", "fiction/cheap", 1, 100)
    stats.add("other", "fiction/mid", 99, 100)
    return stats


JUDGE = _task()
OTHER = _task("other")


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    start = next(i for i, x in enumerate(lines) if x.startswith("- v1.1082 "))
    end = next(i for i in range(start + 1, len(lines)) if not lines[i].startswith("  - "))  # from v1.1091 (row EXCL1)
    return lines[start:end]


def _v1_11():
    (line,) = [x for x in _lines() if x.startswith("  - `.call` is unchanged: it still looks its task up under the ")]
    return line


# --- should-fix 1: every way a key and its task's name still differ ---------------------------------------------------

def test_an_entry_replaced_after_the_build_is_routed_on_its_tasks_trials():
    tasks = {"judge": JUDGE}
    router = Router(_registry(), tasks, _stats())
    tasks["judge"] = OTHER
    decision = router.select("judge")
    assert (decision.primary, decision.task) == ("fiction/mid", "other")
    assert "so the key and the name differ only on " + WAYS + " (5.2 v1.1082, A later change; " in _v1_11()
    assert "still tells the key from the name on " + WAYS + " (A later change);" in _block()[5]


def test_a_mapping_whose_brackets_answer_other_than_its_items_listed_is_read_unchecked():
    class Two(abc.Mapping):
        def __getitem__(self, key):
            if key == "judge":
                return OTHER
            raise KeyError(key)

        def __iter__(self):
            return iter(["judge"])

        def __len__(self):
            return 1

        def items(self):
            return [("judge", JUDGE)]
    router = Router(_registry(), Two(), _stats())
    decision = router.select("judge")
    assert (decision.primary, decision.task) == ("fiction/mid", "other")


def test_the_old_words_stand_only_in_the_marks_that_quote_them():
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count("differ only on an entry added after the router is built") == 1
    assert "where it said \"differ only on an entry added after the router is built\")" in _v1_11()
    assert text.count("on an entry added after the router is built (A later change)") == 1
    assert "where it said \"on an entry added after the router is built (A later change)\")." in _block()[5]


# --- should-fix 2: side tokens give `_PerCallRouter` a briefed copy ---------------------------------------------------

@pytest.mark.parametrize("counts, brief, copied", [
    (SIDES, 50, True), (SIDES, 0, False), ({}, 50, False), ({}, 0, False), (TOTALS, 50, True), (TOTALS, 0, False),
    ({**SIDES, **TOTALS}, 50, True)], ids=["side tokens, a brief", "side tokens, no brief", "no tokens, a brief",
                                           "no tokens, no brief", "token totals, a brief", "token totals, no brief",
                                           "both, a brief"])
def test_one_decide_delegation_builds_the_per_call_router_on_the_stats_the_rule_names(monkeypatch, counts, brief,
                                                                                         copied):
    seen = []
    real = delegation._PerCallRouter

    class Spy(real):
        def __init__(self, router, task, briefed, stats):
            seen.append(stats)
            super().__init__(router, task, briefed, stats)
    monkeypatch.setattr(delegation, "_PerCallRouter", Spy)
    stats = Stats()
    stats.add("judge", "fiction/cheap", 90, 100, **counts)
    stats.add("judge", "fiction/mid", 95, 100, **counts)
    router = Router(_registry(), {"judge": JUDGE}, stats)
    decision = decide_delegation(router, "judge", "fiction/mid", context_tokens=2000, brief_tokens=brief,
                                 result_tokens=100)
    assert decision.mode == "delegate" and len(seen) == 1
    assert (seen[0] is not stats) is copied and isinstance(seen[0], Stats)
    if copied and "root_input_tokens" in counts:  # the root reads the brief over the side trials (v1.684)
        assert seen[0].side_tokens("judge", "fiction/cheap") == (50_000 + brief * 100, 10_000, 40_000, 8_000, 100)
    # from v1.1084 (review iter-1063 nit 1) the condition reads "no brief, or when no key"
    assert "or on the router's own when there is no brief, or when no key of the task holds token totals or " \
           "side tokens, and a `Task` made by `dataclasses.replace`." in _block()[2]


# --- should-fix 3: what a `priors` of another type did ----------------------------------------------------------------

@pytest.mark.parametrize("priors", [None, Priors({"classification": {"scores": {"fiction/cheap": 0.9}}})],
                         ids=["no priors", "a Priors"])
@pytest.mark.parametrize("on_no_model, words", [
    ("refuse", "no model clears the bar 0.7 for task 'judge'"),
    ("best_available", "no eligible measured or prior-scored model for task 'judge'")])
def test_a_task_with_no_prior_category_and_no_trial_is_refused_whatever_the_priors(priors, on_no_model, words):
    router = Router(_registry(), {"judge": _task(on_no_model=on_no_model)}, Stats(), priors)
    with pytest.raises(NoModelClearsBar) as info:
        router.select("judge")
    assert str(info.value) == words
    lead = _block()[0]
    assert "and a `priors` of another type built one whose `select` answered as a router with no `priors` did, a " \
           "decision or 5.2's `NoModelClearsBar`, for every task whose `on_no_model` is `refuse`, every task with a " \
           "trial on an eligible candidate and every task with no `prior_category`, since 5.2 reads `priors` only " \
           "when the task's `on_no_model` is `best_available`, no eligible candidate has a trial and the task has a " \
           "`prior_category`, where one with no `score` raised an `AttributeError` (" in lead
    assert lead.count("routed every task with trials") == 2  # the two marks that quote it


def test_a_priors_is_read_for_a_best_available_task_with_a_prior_category_and_no_trial():
    priors = Priors({"classification": {"scores": {"fiction/mid": 0.9}}})
    task = _task(on_no_model="best_available", prior_category="classification")
    decision = Router(_registry(), {"judge": task}, Stats(), priors).select("judge")
    assert decision.primary == "fiction/mid"


# --- nit 1: the v1.1083 marks quote the words they replaced -----------------------------------------------------------

def test_the_v1_1083_marks_of_the_rule_and_changed_quote_the_words_they_replaced():
    block = _block()
    assert "where it said \"each built on a router's own `registry`, `stats` and `priors` with one task keyed by its " \
           "`name`\" and \"`stats.get`, `.mean_tokens` and `.latencies`; `priors.score`\", its quotes from v1.1084, " \
           "row ROUTER1b, review iter-1062 nit 1; " in block[2]
    assert "where it said \"the key now being its task's `name`\" and \"now builds its router under the task's " \
           "`name` and pins that the `alias` router is refused\", its quotes from v1.1084, row ROUTER1b, review " \
           "iter-1062 nit 1; " in block[5]
    assert "where it said each sub-router was built" not in block[2]
    assert "where it said the key was now its task's `name`" not in block[5]


# --- nit 2: the 5.2 heading -------------------------------------------------------------------------------------------

def test_the_5_2_heading_reads_mapping_as_the_annotation_does():
    lines = _lines()
    i = lines.index(HEADING)
    assert lines[i + 1].endswith(" The heading reads `tasks: Mapping[str, Task]`, as `Router.__init__` annotates it "
                                 "from v1.1083, since a router takes any mapping (v1.1082 below), where it read "
                                 "`tasks: dict[str, Task]` (from v1.1084, row ROUTER1b, review iter-1062 nit 2).")
    assert DESIGN.read_text(encoding="utf-8").count("tasks: dict[str, Task]") == 1  # the mark's quote
    assert typing.get_type_hints(Router.__init__)["tasks"] == typing.Mapping[str, Task]


# --- nit 4: the monitor's cache-miss check reads a record under such a key --------------------------------------------

def test_a_monitor_refuses_a_key_that_is_not_its_tasks_name_and_flags_under_its_name():
    # named test_a_monitor_flags_a_cache_miss_record_under_a_key_that_is_not_its_tasks_name until v1.1110
    # (row TASKN2), from which a Monitor refuses such a key when it is built (DESIGN 8.2 v1.1110)
    floored = dataclasses.replace(JUDGE, min_cache_hit_rate=0.5, cache_miss_calls=1)
    rec = {"ts": "2026-12-22T00:00:00Z", "call_id": "c1", "task": "judge", "model": "fiction/cheap",
           "input_tokens": 100, "cached_input_tokens": 0}
    with pytest.raises(ValueError, match="^tasks key 'other' is not its task's name 'judge'$"):
        Monitor(tasks={"other": floored})  # from v1.1110 (row TASKN2)
    monitor = Monitor(tasks={"judge": floored})
    monitor.record(dict(rec))
    assert [r.get("anomaly") for r in monitor.records] == [None, "cache_miss"]
    assert (monitor.records[1]["task"], monitor.records[1]["model"]) == ("judge", "fiction/cheap")
    unwatched = Monitor(tasks={"judge": floored})
    unwatched.record(dict(rec, task="other"))  # a task no key of this mapping names
    assert [r.get("anomaly") for r in unwatched.records] == [None]
    assert "the monitor's cache-miss check and `delegation_follow`'s minimum then reading a log record's `task` " \
           "under that key, so such a task is not checked" in _block()[4]


# --- nit 5: the Tests item ------------------------------------------------------------------------------------------

def test_the_tests_item_names_the_v1_1083_half_once_and_the_v1_1082_files_edits():
    tests = _block()[6]
    assert "the 5.2 and 7 v1.11 marks; the v1.11 test, the CHANGELOG line and the Status line, as above; and in " \
           "tests/test_router_tasks_v1_1082.py, `re.escape` for its hand escape and its Status test renamed by " \
           "DESIGN 10 v1.946 (restated at v1.1084, row ROUTER1b, review iter-1062 nit 5, " in tests
    assert tests.count("tests/test_executor_delegation.py's v1.11 test as Changed says; and the CHANGELOG line and "
                       "the Status line") == 2  # the v1.1082 half and the mark's quote
    assert "; from v1.1084 (row ROUTER1b, review iter-1062 should-fix 1 to 3 and nits 1 to 5) " \
           "tests/test_router_tasks_restated_v1_1084.py: " in tests
    assert tests.endswith("; the 5.2 heading; and the CHANGELOG line and the Status line.")


# --- the spec -------------------------------------------------------------------------------------------------------

def test_the_v1_1082_block_and_the_7_v1_11_bullet_are_restated_in_place_with_their_marks():
    block = _block()
    assert len(block) == 7 and all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in block)
    marks = [(0, "; restated at v1.1084, row ROUTER1b, review iter-1062 should-fix 3, where it said \"built one that "
                 "routed every task with trials and every task with no `prior_category`\")."),
             (2, "; restated at v1.1084, row ROUTER1b, review iter-1062 should-fix 2, where it said \"or on the "
                 "router's own with no brief or no token totals\")."),
             (5, "; restated at v1.1084, row ROUTER1b, review iter-1062 should-fix 1, where it said \"on an entry "
                 "added after the router is built (A later change)\")."),
             (6, "(restated at v1.1084, row ROUTER1b, review iter-1062 nit 5, where it said ")]
    assert all(block[i].count(mark) == 1 for i, mark in marks)
    assert _v1_11().endswith("; a mark from v1.1083, row ROUTER1a, review iter-1061 nit 8, restated at v1.1084, row "
                             "ROUTER1b, review iter-1062 should-fix 1, where it said \"differ only on an entry added "
                             "after the router is built\")")
    assert _no_dash(_v1_11()) and len(_v1_11().encode("utf-8")) <= 6000


def test_the_changelog_holds_v1_1084_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1084_and_the_status_line_leads_with_it until v1.1085 (row EXEC1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1084_and_its_clause_comes_second_in_the_status_line until v1.1088 (row EXEC2),
    # whose clause made v1.1084's the line's last, and
    # test_the_changelog_holds_v1_1084_and_its_clause_ends_the_status_line until v1.1089 (row EXEC3),
    # whose clause pushed v1.1084's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-121].startswith("- v1.1084 (2026-12-22): docs and tests (5.2, 7, row ROUTER1b, review iter-1062 "
                               "should-fix 1 to 3, nits 1 to 5). ")
    assert line[-121].endswith(" No function, message or output changes.")
    assert line[-122].startswith("- v1.1083 (2026-12-22): ")
    assert line[-120].startswith("- v1.1085 (2026-12-22): ")  # from v1.1085 (row EXEC1)
    assert line[-119].startswith("- v1.1086 (2026-12-22): ")  # from v1.1086 (row EXEC1a)
    assert line[-118].startswith("- v1.1087 (2026-12-23): ")  # from v1.1087 (row EXEC1b)
    assert line[-117].startswith("- v1.1088 (2026-12-23): ")  # from v1.1088 (row EXEC2)
    assert line[-116].startswith("- v1.1089 (2026-12-23): ")  # from v1.1089 (row EXEC3)
    assert line[-115].startswith("- v1.1090 (2026-12-23): ")  # from v1.1090 (row EXEC3a)
    assert line[-114].startswith("- v1.1091 (2026-12-23): ")  # from v1.1091 (row EXCL1)
    assert line[-113].startswith("- v1.1092 (2026-12-23): ")  # from v1.1092 (row JSONV1)
    assert line[-112].startswith("- v1.1093 (2026-12-23): ")  # from v1.1093 (row JSONV1a)
    assert line[-111].startswith("- v1.1094 (2026-12-23): ")  # from v1.1094 (row JSONV1b)
    assert line[-110].startswith("- v1.1095 (2026-12-23): ")  # from v1.1095 (row STKEY1)
    assert line[-109].startswith("- v1.1096 (2026-12-23): ")  # from v1.1096 (row EXEC3b)
    assert line[-108].startswith("- v1.1097 (2026-12-23): ")  # from v1.1097 (row MSG1d)
    assert line[-107].startswith("- v1.1098 (2026-12-23): ")  # from v1.1098 (row CAL3c)
    assert line[-106].startswith("- v1.1099 (2026-12-23): ")  # from v1.1099 (row FAMEX1)
    assert line[-105].startswith("- v1.1100 (2026-12-23): ")  # from v1.1100 (row FAM1)
    assert line[-104].startswith("- v1.1101 (2026-12-23): ")  # from v1.1101 (row CAL3d)
    assert line[-103].startswith("- v1.1102 (2026-12-23): ")  # from v1.1102 (row STKEY1a)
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
    assert sum(x.startswith("- v1.1084 ") for x in line) == 1
    assert _no_dash(line[-121]) and len(line[-121].encode("utf-8")) <= 600
    status = _lines()[2]
    clause = ("v1.1084, docs and tests: DESIGN 5.2 v1.1082 and 7 v1.11 name each way a key and its task's name still "
              "differ, the side tokens that give `_PerCallRouter` a briefed copy of the stats, and what a `priors` of "
              "another type did to v1.1081; the 5.2 heading reads `Mapping[str, Task]` (row ROUTER1b)")
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert clause not in status and "; v1.1084, " not in status and "(row ROUTER1b)" not in status  # from v1.1089 (row EXEC3)
    assert status.endswith(" (row STATSKEY1)" + END)  # from v1.1204 (row CL1)
    assert "; v1.1079, " not in status and "(row MSG1a)" not in status  # v1.1084's clause pushed v1.1079's off
    assert "; v1.1080, " not in status and "(row MSG1b)" not in status  # from v1.1085 (row EXEC1)
    assert "; v1.1083, " not in status and "(row ROUTER1a)" not in status  # from v1.1088 (row EXEC2)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
