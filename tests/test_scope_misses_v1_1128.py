"""DESIGN 4.1 v1.1128 (row SCOPE3, 4.1 v1.1119's Not in this version; 4.1 v1.586, 5.2 rule 5a): `Router.scope_misses()`
lists each registry model's `scope_tasks` entry that matches no task of the router and, for an entry with `@`, no
sliced key of a slice its tasks declare, and `select` prints one `warning:` line on stderr for each, so a misspelled
entry such as `jduge` no longer scopes its model out of the task it meant in silence. Committed ahead of the code
(v1.1128 red commit).
"""

import contextlib
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, Registry, Router, Stats, Task
from model_routing import cli

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
MARK = "restated at v1.1128, row SCOPE3"
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
WORDS = "matches no task or declared slice in "
JUDGE = Task(name="judge", bar=0.7)
HARD = Task(name="judge", bar=0.7, slices={"hard": {}})
EXTRACT = Task(name="extract", bar=0.7)


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _registry(scope, strong_scope=()):
    return Registry([Model(CHEAP, "cheap", 1.0, 2.0, 100_000, scope_tasks=scope),
                     Model(STRONG, "strong", 10.0, 20.0, 100_000, scope_tasks=strong_scope)])


def _router(scope, tasks=(JUDGE,), strong_scope=()):
    stats = Stats()
    for task in tasks:
        for model in (CHEAP, STRONG):
            stats.add(task.name, model, 95, 100)
            if "@" not in task.name:
                stats.add(task.name + "@hard", model, 95, 100)
    return Router(_registry(scope, strong_scope), {task.name: task for task in tasks}, stats)


# --- the rule -------------------------------------------------------------------------------------------------------

def test_the_misspelled_entry_is_listed():
    assert _router(("jduge",)).scope_misses() == ((CHEAP, "jduge"),)


@pytest.mark.parametrize("scope,misses", [
    (("judge",), ()), (("ju*",), ()), (("extract",), ()), (("[ej]x*",), ()), (("*",), ()), (("judge", "extract"), ()),
    (("jduge",), ("jduge",)), (("rev*",), ("rev*",)), (("judge", "jduge"), ("jduge",)), (("Judge",), ("Judge",)),
    (("judge@*",), ("judge@*",)), (("extract", "rev*", "jduge"), ("rev*", "jduge")),
], ids=lambda v: repr(v))
def test_an_entry_is_listed_when_it_matches_no_task_of_two(scope, misses):
    router = _router(scope, tasks=(JUDGE, EXTRACT))
    assert router.scope_misses() == tuple((CHEAP, entry) for entry in misses)


@pytest.mark.parametrize("scope,misses", [
    (("judge@hard",), ()), (("judge@*",), ()), (("judge@h?rd",), ()), (("*@hard",), ()), (("judge",), ()),
    (("judge@easy",), ("judge@easy",)), (("hard",), ("hard",)), (("*hard",), ("*hard",)),
    (("extract@hard",), ("extract@hard",)), (("judge@hard", "judge@easy"), ("judge@easy",)),
], ids=lambda v: repr(v))
def test_an_entry_with_at_matches_a_sliced_key_of_a_declared_slice(scope, misses):
    router = _router(scope, tasks=(HARD,))
    assert router.scope_misses() == tuple((CHEAP, entry) for entry in misses)


def test_declaring_the_slice_with_no_override_keeps_the_entry_off_the_list():
    assert _router(("judge@easy",)).scope_misses() == ((CHEAP, "judge@easy"),)
    easy = Task(name="judge", bar=0.7, slices={"easy": {}})
    assert _router(("judge@easy",), tasks=(easy,)).scope_misses() == ()


def test_a_repeated_entry_is_listed_once():
    assert _router(("jduge", "jduge")).scope_misses() == ((CHEAP, "jduge"),)
    assert _router(("jduge", "rev*", "jduge")).scope_misses() == ((CHEAP, "jduge"), (CHEAP, "rev*"))


def test_an_unscoped_model_and_an_empty_registry_give_none():
    assert _router(()).scope_misses() == ()
    assert Router(Registry([]), {"judge": JUDGE}, Stats()).scope_misses() == ()
    assert Router(_registry(("jduge",)), {}, Stats()).scope_misses() == ((CHEAP, "jduge"),)


def test_the_pairs_come_in_registry_order_then_entry_order():
    router = _router(("zz", "judge", "aa"), strong_scope=("qq", "judge"))
    assert router.scope_misses() == ((CHEAP, "zz"), (CHEAP, "aa"), (STRONG, "qq"))
    assert isinstance(router.scope_misses(), tuple)
    assert all(type(pair) is tuple and len(pair) == 2 for pair in router.scope_misses())


def test_the_method_reads_the_tasks_as_they_are_at_the_call():
    tasks = {"judge": JUDGE}
    router = Router(_registry(("jduge",)), tasks, Stats())
    assert router.scope_misses() == ((CHEAP, "jduge"),)
    tasks["jduge"] = Task(name="jduge", bar=0.7)
    assert router.scope_misses() == ()


def test_a_task_whose_name_holds_at_is_matched_by_its_name():
    task = Task(name="a@b", bar=0.7)
    for scope, misses in ((("a@b",), ()), (("a@*",), ()), (("a@c",), ("a@c",))):
        router = Router(_registry(scope), {"a@b": task}, Stats())
        assert router.scope_misses() == tuple((CHEAP, entry) for entry in misses)


def test_the_probe_routes_are_unchanged_and_the_method_changes_nothing():
    router = _router(("jduge",))
    before = router.select("judge")
    assert router.scope_misses() == ((CHEAP, "jduge"),)
    after = router.select("judge")
    assert before == after and after.primary == STRONG
    assert [(c.model_id, c.reason) for c in after.candidates][0] == (CHEAP, "out_of_scope")
    assert _router(("rev*",)).select("judge").primary == STRONG
    assert _router(("judge",)).select("judge").primary == CHEAP
    assert _router(("judge@hard",), tasks=(HARD,)).select("judge", slice="hard").primary == CHEAP
    assert _router(("judge@easy",), tasks=(HARD,)).select("judge", slice="hard").primary == STRONG
    assert router.registry.get(CHEAP).scope_tasks == ("jduge",)


# --- the command ----------------------------------------------------------------------------------------------------

def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _files(tmp_path, scope, names=("judge",)):
    registry = tmp_path / "models.json"
    registry.write_text(json.dumps({"models": [
        {"id": CHEAP, "family": "cheap", "price_in": 1.0, "price_out": 2.0, "context_window": 100000,
         "scope_tasks": list(scope)},
        {"id": STRONG, "family": "strong", "price_in": 10.0, "price_out": 20.0, "context_window": 100000}]}),
        encoding="utf-8")
    tasks = tmp_path / "tasks.json"
    tasks.write_text(json.dumps({"tasks": [{"name": name, "bar": 0.7} for name in names]}), encoding="utf-8")
    stats = tmp_path / "stats.json"
    stats.write_text(json.dumps({"stats": [{"task": name, "model": model, "successes": 95, "trials": 100}
                                           for name in names for model in (CHEAP, STRONG)]}), encoding="utf-8")
    return registry, tasks, stats


def _select(registry, tasks, stats, *extra):
    return _run(["select", "judge", "--registry", str(registry), "--tasks", str(tasks), "--stats", str(stats), *extra])


def test_select_prints_one_warning_line_and_routes_as_without_it(tmp_path):
    registry, tasks, stats = _files(tmp_path, ["jduge"])
    rc, out, err = _select(registry, tasks, stats, "--json")
    assert err == f"warning: model 'fiction/cheap': scope_tasks entry 'jduge' {WORDS}{tasks}\n"
    quiet = tmp_path / "quiet"
    quiet.mkdir()
    registry2, tasks2, stats2 = _files(quiet, ["extract"], names=("judge", "extract"))
    rc2, out2, err2 = _select(registry2, tasks2, stats2, "--json")
    assert (rc, out) == (rc2, out2) and rc == 0 and err2 == ""
    assert json.loads(out)["primary"] == STRONG


def test_select_prints_a_line_for_each_pair_in_order_before_its_text_output(tmp_path):
    registry, tasks, stats = _files(tmp_path, ["rev*", "judge", "jduge"])
    rc, out, err = _select(registry, tasks, stats)
    assert rc == 0 and err == (f"warning: model 'fiction/cheap': scope_tasks entry 'rev*' {WORDS}{tasks}\n"
                               f"warning: model 'fiction/cheap': scope_tasks entry 'jduge' {WORDS}{tasks}\n")
    assert "fiction/cheap" in out


def test_select_prints_no_line_when_every_entry_matches(tmp_path):
    registry, tasks, stats = _files(tmp_path, ["judge", "ju*"])
    rc, out, err = _select(registry, tasks, stats, "--json")
    assert (rc, err) == (0, "") and json.loads(out)["primary"] == CHEAP


def test_select_prints_the_lines_before_a_refusal(tmp_path):
    registry, tasks, _ = _files(tmp_path, ["jduge"])
    rc, out, err = _select(registry, tasks, tmp_path / "none.json")
    assert rc == 3 and out == ""
    lines = err.split("\n")
    assert lines[0] == f"warning: model 'fiction/cheap': scope_tasks entry 'jduge' {WORDS}{tasks}"
    assert lines[1].startswith("error: no model clears the bar 0.7 for task 'judge'")
    rc, out, err = _run(["select", "nosuch", "--registry", str(registry), "--tasks", str(tasks)])
    assert rc == 2 and out == "" and err.split("\n")[0].startswith("warning: model 'fiction/cheap': ")


# --- the code -------------------------------------------------------------------------------------------------------

def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def test_the_code_is_in_its_place_and_the_docstrings_name_the_rule():
    source = inspect.getsource(cli._cmd_select)
    built = source.index("router = Router(registry, tasks, stats, priors)")
    assert built < source.index("router.scope_misses()") < source.index("decision = router.select(")
    assert "4.1 v1.1128" in " ".join(Router.__doc__.split())
    assert "4.1 v1.1128" in " ".join(Router.scope_misses.__doc__.split())
    assert "fnmatchcase" in inspect.getsource(Router.scope_misses)


# --- the spec ------------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith(
        "- v1.1128 a scope entry that matches no task of a router (row SCOPE3, ")]
    return lines, at


def test_the_block_follows_v1_1119s_block_and_v1_1155s_follows_it():
    # named test_the_block_follows_v1_1119s_block_and_ends_4_1 until v1.1155 (row TIER1), whose block follows it
    lines, at = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_model_scope_v1_1119.py): ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Declared slices", "Why a list and not a warning", "Commands", "Not in this version",
                    "No major version", "Unchanged", "Restated in place", "Code",
                    "Tests (tests/test_scope_misses_v1_1128.py)"]
    assert lines[k].startswith("- v1.1155 a price tier's prices past a float's range (row TIER1, ")  # from v1.1155 (row TIER1)
    assert lines.index("### 4.1 Model and Registry (`registry.py`)") < at
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives(tmp_path):
    lines, at = _block()
    text = "\n".join(lines[at:at + 11])
    template = "warning: model <model_id!r>: scope_tasks entry <entry!r> " + WORDS + "<tasks path>"
    example = "warning: model 'fiction/cheap': scope_tasks entry 'jduge' " + WORDS + "tasks.json"
    for words in (template, example, "Router.scope_misses()", "(model_id, entry)", "\"jduge\"", "(\"jduge\",)",
                  "(\"rev*\",)", "(\"ju*\",)", "(\"extract\",)", "(\"judge\", \"jduge\")", "(\"fiction/cheap\", \"jduge\")",
                  "(\"judge@hard\",)", "(\"judge@*\",)", "(\"judge@easy\",)", "\"slices\": {\"easy\": {}}",
                  "fnmatchcase(name, entry)", "<name>@<slice>", "out_of_scope", "Registry.models", "()",
                  "select(\"judge\")", "select(\"judge\", slice=\"hard\")", "Router(...)", "select-pair",
                  "select-workflow", "delegate", "_cmd_select", "_in_scope"):
        assert "`" + words + "`" in text, words
    for words in ("4.1 v1.1119's Not in this version", "5.2 v1.586", "5.2 v1.511", "5.2 v1.1082", "4.2 v1.1123",
                  "keeps its 93 names", "exit 0", "exit 3", "exit 2", "no stdout byte", "a repeated entry listed once",
                  "on stderr", "as given on the command line"):
        assert words in text, words
    old = Path.cwd()
    registry, tasks, stats = _files(tmp_path, ["jduge"])
    import os
    os.chdir(tmp_path)
    try:
        _, _, err = _select("models.json", "tasks.json", "stats.json")
    finally:
        os.chdir(old)
    assert err == example + "\n"


def test_the_item_is_restated_in_place():
    lines = _lines()
    [item] = [x for x in lines if x.startswith(
        "  - Not in this version: an entry in this form that matches none of a router's tasks, such as the misspelled ")]
    assert item.endswith("so a warning for one, when a router is built or from a command, is row SCOPE3. From v1.1128 "
                         "`Router.scope_misses()` lists such an entry and `select` names it on one `warning:` line on "
                         "stderr, the entry still taken (4.1 v1.1128; " + MARK + ").")
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 2
    lines, at = _block()
    assert "\n".join(lines[at:at + 11]).count(MARK) == 1


LINE = ("- v1.1128 (2026-12-26): spec, code and tests (4.1, row SCOPE3, 4.1 v1.1119's Not in this version). "
        "`Router.scope_misses()` returns each registry model's `scope_tasks` entry that matches no task of the router "
        "and, for an entry with `@`, no sliced key of a slice its tasks declare, and `select` prints one `warning:` line "
        "on stderr for each, so a misspelled entry such as `jduge` no longer scopes its model out of the task it meant "
        "in silence. No results file changes.")
CLAUSE = ("v1.1128, spec, code and tests: `Router.scope_misses()` lists each model's `scope_tasks` entry that matches "
          "no task or declared slice of the router, and `select` names each on stderr, so a misspelled entry no longer "
          "scopes its model out of the task it meant in silence (row SCOPE3)")


def test_the_changelog_holds_v1_1128_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1128_and_the_status_line_leads_with_it until v1.1129 (row CI38d),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1128_and_its_clause_comes_second_in_the_status_line until v1.1132 (row STKEY2),
    # whose clause made v1.1128's the line's last, and
    # test_the_changelog_holds_v1_1128_and_its_clause_ends_the_status_line until v1.1133 (row STKEY3),
    # whose clause pushed v1.1128's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-77] == LINE
    assert line[-78].startswith("- v1.1127 (2026-12-26): ")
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
    assert sum(x.startswith("- v1.1128 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row CI38d); v1.1128, " not in status and CLAUSE not in status  # from v1.1133 (row STKEY3), whose clause pushed v1.1128's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SHADOW1)" not in status and "; v1.1123, " not in status  # from v1.1204 (row CL1)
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
