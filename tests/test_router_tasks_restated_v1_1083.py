"""DESIGN 5.2 v1.1082 restated at v1.1083 (row ROUTER1a, review iter-1061 should-fix 1 to 4, nits 1 to 8): no
router is built on a mapping that, as given, routes a task on another task's trials, while an entry added after the
build is read unchecked; ``_PerCallRouter`` is built on a briefed copy of the stats; a caller who keyed a task under
another name renames it; ``Monitor`` and ``delegation_follow`` take a key that is not its task's name (a ``Monitor``
refuses one from v1.1110, DESIGN 8.2 v1.1110, row TASKN2)."""
import dataclasses
import re
import typing
from collections import abc
from pathlib import Path

import pytest

from model_routing import (AllModelsFailed, Completion, Executor, FakeProvider, Model, Monitor, ProviderError,
                           Registry, Router, Stats, Task, delegation_follow)
from model_routing.delegation import _PerCallRouter, _briefed_stats
from model_routing.router import _check_router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NEW_WORDS = "so no router is built on a mapping that, as given, routes a task on another task's trials"
OLD_WORDS = "so a task is never routed on another task's trials"
BRIEF = [{"role": "user", "content": "x"}]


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


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    start = next(i for i, x in enumerate(lines) if x.startswith("- v1.1082 "))
    end = next(i for i in range(start + 1, len(lines)) if not lines[i].startswith("  - "))  # from v1.1091 (row EXCL1)
    return lines[start:end]


# --- should-fix 1: what the check holds -------------------------------------------------------------------------------

def test_the_v1_1082_lead_and_the_docstring_say_what_the_check_holds_and_its_clause_has_left_the_status_line():
    # named test_the_lead_the_status_clause_and_the_docstring_say_what_the_check_holds until row T131b (at
    # v1.1134, review iter-1125 should-fix 1)
    block = _block()
    status = _lines()[2]
    assert NEW_WORDS + ", and checks each of its four arguments by its type." in block[0]
    # from v1.1087 (row EXEC1b) v1.1082's clause, which held NEW_WORDS from v1.1083, has left the Status line, where
    # this pinned "`name`, " + NEW_WORDS + ", and a `registry`, `tasks`, `stats` or `priors` of the wrong type" in it
    assert NEW_WORDS not in status and OLD_WORDS not in status and "(row ROUTER1)" not in status
    doc = " ".join(_check_router.__doc__.split())  # 3.13 strips a docstring's indentation, 3.10 to 3.12 keep it
    assert "no router is built on a mapping that, as given, routes a task on another task's trials; an entry " \
           "added after the build is not checked" in doc
    assert "no task is routed" not in doc
    # the old words stand only in the mark that quotes them
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count(OLD_WORDS) == 1 and f'where it said "{OLD_WORDS}"' in block[0]


def test_an_entry_added_after_the_build_is_routed_on_its_tasks_trials_and_named_in_the_error():
    tasks = {"judge": JUDGE}
    router = Router(_registry(), tasks, _stats())
    tasks["other"] = JUDGE
    decision = router.select("other")
    assert (decision.primary, decision.task) == ("fiction/cheap", "judge")

    def fail(messages):
        raise ProviderError("outage")
    monitor = Monitor()
    executor = Executor(router, FakeProvider({"fiction/cheap": fail, "fiction/mid": fail}), monitor=monitor)
    with pytest.raises(AllModelsFailed, match=r"^all 1 routed models failed for task 'other'$"):
        executor.call("other", BRIEF)
    assert [r["task"] for r in monitor.records] == ["judge"]
    assert "one under a key that is not its task's `name` is routed on that task's trials, its decision's " \
           "`task` the name" in _block()[3]


def test_a_mapping_whose_items_list_less_passes_and_the_rest_is_read_unchecked():
    class Lazy(abc.Mapping):
        def __getitem__(self, key):
            if key == "other":
                return JUDGE
            raise KeyError(key)

        def __iter__(self):
            return iter(())

        def __len__(self):
            return 0
    router = Router(_registry(), Lazy(), _stats())
    decision = router.select("other")
    assert (decision.primary, decision.task) == ("fiction/cheap", "judge")
    assert "since the check reads `tasks.items()` once, a mapping whose `items()` lists less than its `[]` and " \
           "`in` answer passes, the rest read unchecked the same way (from v1.1083, row ROUTER1a, review iter-1061 " \
           "should-fix 1 and nit 3)" in _block()[3]


# --- should-fix 2 and 4: the key and the name, and a way forward ------------------------------------------------------

def test_changed_says_the_v1_11_sentence_still_tells_the_key_from_the_name_and_what_a_caller_does():
    changed = _block()[5]
    # restated at v1.1084 (row ROUTER1b, review iter-1062 should-fix 1), where it said "on an entry added after the
    # router is built (A later change)"
    assert "still holds, and still tells the key from the name on an entry the build's check did not see as " \
           "`select` reads it: one the caller adds or replaces after the router is built, or one the mapping's " \
           "`items()` does not list as its `[]` answers it (A later change)" in changed
    # from v1.1084 (row ROUTER1b, review iter-1062 nit 1) the old words stand once, in the mark that quotes them
    assert changed.count("the key now being its task's `name`") == 1
    assert "where it said \"the key now being its task's `name`\"" in changed
    assert "adds `alias` to the mapping after the build and calls under it, the error naming `alias`" in changed
    assert "renames it, `dataclasses.replace(task, name=key)`, whose trials 5.2 then reads under that key, or " \
           "calls it by its `name` (from v1.1083, row ROUTER1a, review iter-1061 should-fix 4)" in changed
    source = (ROOT / "tests" / "test_executor_delegation.py").read_text(encoding="utf-8")
    test = source[source.index("def test_call_keeps_the_callers_task_key_and_its_order_of_steps("):]
    test = re.split(r"\n(?=\S)", test, maxsplit=1)[0]  # to the next top-level line, if any
    assert test.index("Router(registry, {\"alias\": task_factory()}, measured_stats)") \
        < test.index("router = Router(registry, tasks, measured_stats)") \
        < test.index("tasks[\"alias\"] = tasks[\"judge\"]") < test.index("executor.call(\"alias\", BRIEF)")
    assert "match=\"'alias'\"" in test and "match=\"'judge'\"" not in test


def test_a_task_renamed_to_its_key_routes_on_that_keys_trials():
    renamed = dataclasses.replace(JUDGE, name="other")
    decision = Router(_registry(), {"other": renamed}, _stats()).select("other")
    assert (decision.primary, decision.task) == ("fiction/mid", "other")


# --- should-fix 3 and nit 1: the sub-routers and what a router reads --------------------------------------------------

def test_the_per_call_sub_router_is_built_on_a_briefed_copy_of_the_stats():
    stats = Stats()
    stats.add("judge", "fiction/cheap", 90, 100, input_tokens=100_000, output_tokens=20_000, token_trials=100)
    router = Router(_registry(), {"judge": JUDGE}, stats)
    briefed = _briefed_stats(stats, "judge", 50)
    assert isinstance(briefed, Stats) and briefed is not stats
    assert briefed.mean_tokens("judge", "fiction/cheap") != stats.mean_tokens("judge", "fiction/cheap")
    sub = _PerCallRouter(router, JUDGE, dataclasses.replace(JUDGE, expected_input_tokens=1050), briefed)
    assert sub.stats is briefed and list(sub.tasks) == ["judge"]
    assert _briefed_stats(stats, "judge", 0) is stats
    rule = _block()[2]
    # restated at v1.1084 (row ROUTER1b, review iter-1062 should-fix 2), where it said "or on the router's own with
    # no brief or no token totals"
    assert "`_WorkCallsRouter` on the router's `stats` and `_PerCallRouter` on `_briefed_stats`' copy of them with " \
           "the brief added, itself a `Stats`, or on the router's own when there is no brief, or when no key of the " \
           "task holds token totals or side tokens" in rule  # ', or when' from v1.1084 (review iter-1063 nit 1)
    assert "`stats.get`, `.mean_tokens` and `.latencies` among others; of `priors`, `.score` alone" in rule


# --- nit 2: what a `priors` of another type routed --------------------------------------------------------------------

def test_the_lead_says_priors_is_read_only_for_a_task_with_a_prior_category_and_no_trial():
    # restated at v1.1084 (row ROUTER1b, review iter-1062 should-fix 3), where it said "built one that routed every
    # task with trials and every task with no `prior_category`, since 5.2 reads `priors` only when no eligible
    # candidate has a trial and the task has a `prior_category`"
    assert "every task with no `prior_category`, since 5.2 reads `priors` only when the task's `on_no_model` is " \
           "`best_available`, no eligible candidate has a trial and the task has a `prior_category`" in _block()[0]


# --- nit 4: the other entry points take such a key --------------------------------------------------------------------

def test_a_monitor_and_delegation_follow_refuse_a_key_that_is_not_its_tasks_name():
    # named test_monitor_and_delegation_follow_take_a_key_that_is_not_its_tasks_name until v1.1110 (row TASKN2),
    # from which a Monitor refuses such a key when it is built (DESIGN 8.2 v1.1110), and
    # test_delegation_follow_takes_a_key_that_is_not_its_tasks_name_and_a_monitor_refuses_one until v1.1111
    # (row TASKN3), from which delegation_follow refuses one too, before it reads any record (DESIGN 8.3 v1.1111)
    floored = dataclasses.replace(JUDGE, min_delegation_follow=0.5)
    words = "^" + re.escape("tasks key 'other' is not its task's name 'judge'") + "$"
    with pytest.raises(ValueError, match=words):
        Monitor(tasks={"other": floored})  # from v1.1110 (row TASKN2)
    assert Monitor(tasks={"judge": floored}).tasks == {"judge": floored}  # from v1.1110 (row TASKN2)
    records = [{"call_id": "c1", "task": "other", "parent": "p", "advised_mode": "delegate",
                "actual_mode": "delegate", "work_input_tokens": 10}]
    with pytest.raises(ValueError, match=words):
        delegation_follow(records, tasks={"other": floored})  # from v1.1111 (row TASKN3)
    (row,) = delegation_follow([dict(records[0], task="judge")], tasks={"judge": floored})  # from v1.1111 (row TASKN3)
    assert (row["task"], row["min_delegation_follow"], row["below_follow"]) == ("judge", 0.5, False)
    assert "take a key that is not its task's `name`" in _block()[4]


# --- nit 5: each refusal one Checks template, whole -------------------------------------------------------------------

TEMPLATES = ["registry must be a Registry, got <type>", "tasks must be a mapping of task name to Task, got <type>",
             "tasks[<key repr>] must be a Task, got <type>", "tasks key <key repr> is not its task's name <name repr>",
             "stats must be a Stats, got <type>", "priors must be None or a Priors, got <type>"]
REFUSED = [((5, {"judge": JUDGE}, _stats(), None), "registry must be a Registry, got int"),
           ((_registry(), [JUDGE], _stats(), None), "tasks must be a mapping of task name to Task, got list"),
           ((_registry(), {"judge": 5}, _stats(), None), "tasks['judge'] must be a Task, got int"),
           ((_registry(), {"other": JUDGE}, _stats(), None), "tasks key 'other' is not its task's name 'judge'"),
           ((_registry(), {"judge": JUDGE}, {}, None), "stats must be a Stats, got dict"),
           ((_registry(), {"judge": JUDGE}, _stats(), 5), "priors must be None or a Priors, got int")]


def _pattern(template):
    parts = re.split(r"(<type>|<key repr>|<name repr>)", template)
    fill = {"<type>": r"[A-Za-z_]\w*", "<key repr>": r".+", "<name repr>": r"'.*'"}
    return "^" + "".join(fill.get(p, re.escape(p)) for p in parts) + "$"


def test_each_refusal_is_one_checks_template_whole():
    checks = _block()[1]
    assert all(f"`{t}`" in checks for t in TEMPLATES)
    for (args, words), template in zip(REFUSED, TEMPLATES):
        with pytest.raises(ValueError) as info:
            Router(*args)
        assert str(info.value) == words and re.fullmatch(_pattern(template), words)
        assert [t for t in TEMPLATES if re.fullmatch(_pattern(t), words)] == [template]


# --- nit 7 and 8: the annotation and the marks ------------------------------------------------------------------------

def test_the_tasks_annotation_is_a_mapping():
    assert typing.get_type_hints(Router.__init__)["tasks"] == typing.Mapping[str, Task]


def test_the_5_2_lead_and_the_7_v1_11_bullet_point_at_5_2_v1_1082():
    lines = _lines()
    # from v1.1084 (row ROUTER1b, review iter-1062 nit 2) a sentence on the heading follows the mark
    assert sum(x.startswith("The constructor stores its arguments as attributes `.registry`, `.tasks`, `.stats`, "
                            "`.priors`, from v1.1082 once it has checked them (v1.1082 below; a mark from v1.1083, row "
                            "ROUTER1a, review iter-1061 nit 8). ") for x in lines) == 1
    v1_11 = [x for x in lines if x.startswith("  - `.call` is unchanged: it still looks its task up under the caller's ")]
    # restated at v1.1084 (row ROUTER1b, review iter-1062 should-fix 1), where it said "differ only on an entry added
    # after the router is built (5.2 v1.1082; a mark from v1.1083, row ROUTER1a, review iter-1061 nit 8)"
    assert len(v1_11) == 1 and v1_11[0].endswith(
        "; from v1.1082 a router refuses a key that is not its task's `name`, so the key and the name differ only on "
        "an entry the build's check did not see as `select` reads it: one the caller adds or replaces after the "
        "router is built, or one the mapping's `items()` does not list as its `[]` answers it (5.2 v1.1082, A later "
        "change; a mark from v1.1083, row ROUTER1a, review iter-1061 nit 8, restated at v1.1084, row ROUTER1b, review "
        "iter-1062 should-fix 1, where it said \"differ only on an entry added after the router is built\")")


# --- the spec ---------------------------------------------------------------------------------------------------------

def test_the_v1_1082_block_is_restated_in_place_with_its_marks():
    block = _block()
    assert len(block) == 7 and all(_no_dash(x) and len(x.encode("utf-8")) <= 6000 for x in block)
    marks = [(0, "(restated at v1.1083, row ROUTER1a, review iter-1061 should-fix 1 and nit 2, "),
             (2, "(restated at v1.1083, row ROUTER1a, review iter-1061 should-fix 3 and nit 1, "),
             (3, "(from v1.1083, row ROUTER1a, review iter-1061 should-fix 1 and nit 3)"),
             (5, "(restated at v1.1083, row ROUTER1a, review iter-1061 should-fix 2, "),
             (5, "(from v1.1083, row ROUTER1a, review iter-1061 should-fix 4)")]
    assert all(block[i].count(mark) == 1 for i, mark in marks)
    assert "; from v1.1083 (row ROUTER1a, review iter-1061 should-fix 1 to 4 and nits 1 to 8) " \
           "tests/test_router_tasks_restated_v1_1083.py: " in block[6]
    assert block[6].endswith("and the CHANGELOG line and the Status line.")


def test_the_changelog_holds_v1_1083_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1083_and_the_status_line_leads_with_it until v1.1084 (row ROUTER1b),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1083_and_its_clause_comes_second_in_the_status_line until v1.1087 (row EXEC1b),
    # whose clause made v1.1083's the line's last, and
    # test_the_changelog_holds_v1_1083_and_its_clause_ends_the_status_line until v1.1088 (row EXEC2),
    # whose clause pushed v1.1083's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-122].startswith("- v1.1083 (2026-12-22): docs and tests (5.2, row ROUTER1a, review iter-1061 "
                               "should-fix 1 to 4, nits 1 to 8). ")
    assert line[-122].endswith(" No function, message or output changes.")
    assert line[-123].startswith("- v1.1082 (2026-12-22): ")
    assert line[-121].startswith("- v1.1084 (2026-12-22): ")  # from v1.1084 (row ROUTER1b)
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
    assert sum(x.startswith("- v1.1083 ") for x in line) == 1
    assert _no_dash(line[-122]) and len(line[-122].encode("utf-8")) <= 600
    status = _lines()[2]
    clause = ("v1.1083, docs and tests: DESIGN 5.2 v1.1082 says no router is built on a mapping that, as given, routes "
              "a task on another task's trials, where it said a task never is, names `_PerCallRouter`'s briefed copy "
              "of the stats and what a caller who keyed a task under another name does now; the v1.11 test again "
              "tells the key from the name (row ROUTER1a)")
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert clause not in status and "; v1.1083, " not in status and "(row ROUTER1a)" not in status  # from v1.1088 (row EXEC2)
    assert status.endswith(" (row STATSKEY1)" + END)  # from v1.1204 (row CL1)
    assert "; v1.1078, " not in status and "(row TAG1c)" not in status  # v1.1083's clause pushed v1.1078's off
    assert "; v1.1079, " not in status and "(row MSG1a)" not in status  # from v1.1084 (row ROUTER1b)
    assert "; v1.1082, " not in status and "(row ROUTER1)" not in status  # from v1.1087 (row EXEC1b)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
