"""DESIGN 4.1 v1.1119 (row SCOPE2, SCOUT iter 1100 probe; 4.1 v1.586, 4.2 v1.1106, 5.2 rule 5a): each entry of a
model's `scope_tasks` is in 4.2 v1.1106's form for a task's name, a `str` whose type is `str` itself, not empty and
with no white space at either end, refused naming the model when `Model` is built and naming the file and the row
when a registry file loads, so a padded entry no longer scopes its model out of the task it names and routes that
task to a dearer model. A misspelled entry in this form is still taken (row SCOPE3). Committed ahead of the code
(v1.1119 red commit).
"""

import contextlib
import dataclasses
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import Model, Registry, Router, Stats, Task, Variant
from model_routing import registry as registry_module
from model_routing.cli import main
from model_routing.demo import run_demo

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WORDS = "scope_tasks must be a tuple of non-empty strings with no white space at either end, got "
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
MARK = "; restated at v1.1119, row SCOPE2"  # the two restated sentences' mark, not the block's words
DEMO_TASK = "demo_faithfulness_judge"


class Name(str):
    pass


class BadRepr(str):
    def __repr__(self):
        raise RuntimeError("no repr")


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def cheap(scope, **extra):
    return Model(CHEAP, "cheap", 1.0, 2.0, 100_000, scope_tasks=scope, **extra)


def strong():
    return Model(STRONG, "strong", 10.0, 20.0, 100_000)


def route(scope):
    stats = Stats()
    for model_id in (CHEAP, STRONG):
        stats.add("judge", model_id, 95, 100)
    router = Router(Registry([cheap(scope), strong()]), {"judge": Task(name="judge", bar=0.7)}, stats)
    return router.select("judge")


def row(model_id="fiction/cheap", **extra):
    out = {"id": model_id, "family": "cheap", "price_in": 1.0, "price_out": 2.0, "context_window": 100_000}
    out.update(extra)
    return out


def write(tmp_path, rows):
    path = tmp_path / "models.json"
    path.write_text(json.dumps({"models": rows}), encoding="utf-8")
    return path


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    return out


def select(demo, registry):
    return run(["select", DEMO_TASK, "--flavor", "cost_effective", "--registry", str(registry),
                "--tasks", str(demo / "tasks.json"), "--stats", str(demo / "stats.json"), "--json"])


# --- the probe ---------------------------------------------------------------------------------------------------

def test_the_probe_control_still_routes_to_the_cheap_model():
    assert route(("judge",)).primary == CHEAP


@pytest.mark.parametrize("entry", [" judge ", "judge ", " judge", "\tjudge", "judge\n", "\u00a0judge"],
                         ids=["both", "trailing", "leading", "leading-tab", "trailing-newline", "leading-nbsp"])
def test_a_padded_entry_is_refused_where_it_routed_to_the_dearer_model(entry):
    with pytest.raises(ValueError) as caught:
        route((entry,))
    assert str(caught.value) == f"model {CHEAP!r}: " + WORDS + f"({entry!r},), which holds {entry!r}"


def test_the_misspelled_entry_is_still_taken_and_scopes_the_model_out():
    # DESIGN 4.1 v1.1119 Not in this version: row SCOPE3
    picked = route(("jduge",))
    assert picked.primary == STRONG
    assert {c.model_id: c.reason for c in picked.candidates}[CHEAP] == model_routing.OUT_OF_SCOPE


# --- refused when a model is built ------------------------------------------------------------------------------

BAD_ENTRIES = ["", " ", "\t", "judge ", " judge", None, 1, 1.5, True, b"judge", ["judge"], ("judge",)]
BAD_IDS = ["empty", "space", "tab", "trailing", "leading", "None", "int", "float", "true", "bytes", "list", "tuple"]


@pytest.mark.parametrize("entry", BAD_ENTRIES, ids=BAD_IDS)
def test_model_refuses_the_entry_naming_the_model_the_value_and_the_entry(entry):
    with pytest.raises(ValueError) as caught:
        cheap(("judge", entry))
    assert str(caught.value) == f"model {CHEAP!r}: " + WORDS + repr(("judge", entry)) + ", which holds " + repr(entry)


@pytest.mark.parametrize("value", [["judge"], "judge", None, {"judge"}, frozenset(), 3],
                         ids=["list", "str", "None", "set", "frozenset", "int"])
def test_a_value_that_is_no_tuple_is_refused_naming_the_model(value):
    with pytest.raises(ValueError) as caught:
        cheap(value)
    assert str(caught.value) == f"model {CHEAP!r}: " + WORDS + repr(value)


def test_the_first_bad_entry_in_order_is_named():
    with pytest.raises(ValueError) as caught:
        cheap(("judge", " a", "b ", ""))
    assert str(caught.value) == f"model {CHEAP!r}: " + WORDS + "('judge', ' a', 'b ', ''), which holds ' a'"


def test_a_str_subclass_entry_is_refused_by_its_type():
    with pytest.raises(ValueError) as caught:
        cheap((Name("judge"),))
    assert str(caught.value) == f"model {CHEAP!r}: " + WORDS + "('judge',), which holds 'judge' of type Name"


def test_an_entry_whose_repr_raises_is_shown_by_its_type():
    with pytest.raises(ValueError) as caught:
        cheap((BadRepr("judge"),))
    assert str(caught.value) == (f"model {CHEAP!r}: " + WORDS + "a value of type tuple whose repr raised, which holds "
                                 "a value of type BadRepr whose repr raised")


def test_a_variant_built_by_replace_is_checked_too():
    base = cheap(("judge",))
    with pytest.raises(ValueError) as caught:
        dataclasses.replace(base, scope_tasks=("judge ",))
    assert str(caught.value) == f"model {CHEAP!r}: " + WORDS + "('judge ',), which holds 'judge '"


def test_a_padded_entry_beside_good_ones_refuses_the_file(tmp_path):
    # review iter-1106 should-fix 2: v1.1118 routed such a model on its other entries
    bad = row(scope_tasks=["judge", "review_ "])
    path = write(tmp_path, [row(STRONG, family="strong"), bad])
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value) == (f"{path}: invalid model row {bad!r}: model {CHEAP!r}: " + WORDS
                                 + "('judge', 'review_ '), which holds 'review_ '")


def test_the_check_runs_after_base_model_and_before_regions():
    with pytest.raises(ValueError, match="^base_model must be None or a non-empty string"):
        cheap((" judge",), base_model="")
    with pytest.raises(ValueError) as caught:
        cheap((" judge",), regions=("",))
    assert str(caught.value) == f"model {CHEAP!r}: " + WORDS + "(' judge',), which holds ' judge'"


GOOD = [("judge",), ("review_*",), ("judge@*",), ("judge@hard",), ("review table*",), ("ju?ge", "[jk]udge"),
        ("Judge",), ("\u200bjudge",), ("judge\ufeff",), ("judge", "judge"), ()]


@pytest.mark.parametrize("scope", GOOD)
def test_an_entry_the_rule_allows_is_stored_as_given(scope):
    model = cheap(scope)
    assert model.scope_tasks == scope and all(type(x) is str for x in model.scope_tasks)


@pytest.mark.parametrize("scope,primary", [(("ju*",), CHEAP), (("j?dge",), CHEAP), (("judge@*",), STRONG),
                                           (("Judge",), STRONG), (("\u200bjudge",), STRONG), ((), CHEAP)])
def test_an_entry_the_rule_allows_routes_as_before(scope, primary):
    assert route(scope).primary == primary


# --- refused when a registry file loads ------------------------------------------------------------------------

def test_load_refuses_the_probe_row_naming_the_file_the_row_and_the_model(tmp_path):
    bad = row(scope_tasks=[" judge ", "judge@*  "])
    path = write(tmp_path, [bad])
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value) == (f"{path}: invalid model row {bad!r}: model {CHEAP!r}: " + WORDS
                                 + "(' judge ', 'judge@*  '), which holds ' judge '")


@pytest.mark.parametrize("entry", ["", "  ", "judge ", "\tjudge", 5, None, True, ["judge"], {"judge": 1}],
                         ids=["empty", "spaces", "trailing", "leading-tab", "number", "null", "true", "array", "object"])
def test_load_refuses_each_bad_entry_in_its_words(tmp_path, entry):
    bad = row(scope_tasks=["judge", entry])
    path = write(tmp_path, [row(STRONG, family="strong"), bad])
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value) == (f"{path}: invalid model row {bad!r}: model {CHEAP!r}: " + WORDS
                                 + repr(("judge", entry)) + ", which holds " + repr(entry))


def test_a_value_that_is_no_list_keeps_v1_586s_words(tmp_path):
    bad = row(scope_tasks="judge")
    path = write(tmp_path, [bad])
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value) == f"{path}: invalid model row {bad!r}: scope_tasks must be a list of task names or patterns, got 'judge'"


def test_load_keeps_the_entries_the_rule_allows_and_its_variants_keep_them(tmp_path):
    path = write(tmp_path, [row(scope_tasks=["judge", "review_*", "judge@hard"], variants={"high": {}}),
                            row(STRONG, family="strong", scope_tasks=[])])
    registry = Registry.load(path)
    assert registry.get(CHEAP).scope_tasks == ("judge", "review_*", "judge@hard")
    assert registry.get(CHEAP + "@high").scope_tasks == ("judge", "review_*", "judge@hard")
    assert registry.get(STRONG).scope_tasks == ()


def test_a_directly_built_variant_is_checked():
    with pytest.raises(ValueError) as caught:
        Model(CHEAP + "@hi", "cheap", 1.0, 2.0, 100_000, variant=Variant("hi"), scope_tasks=(" judge",))
    assert str(caught.value) == f"model {CHEAP + '@hi'!r}: " + WORDS + "(' judge',), which holds ' judge'"


@pytest.mark.parametrize("entry", [" " + DEMO_TASK, DEMO_TASK + " ", ""], ids=["leading", "trailing", "empty"])
def test_select_exits_2_with_one_error_line_naming_the_file_and_the_model(demo, tmp_path, entry):
    raw = json.loads((demo / "models.json").read_text(encoding="utf-8"))
    first = raw["models"][0]
    first["scope_tasks"] = [entry]
    path = tmp_path / "models.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    code, out, err = select(demo, path)
    assert code == 2 and out == ""
    assert err.startswith("error: ") and err.endswith("\n") and err.count("\n") == 1
    assert str(path) in err
    assert err.rstrip("\n").endswith(f": model {first['id']!r}: " + WORDS + f"({entry!r},), which holds {entry!r}")


def test_the_demo_files_still_select_with_a_scope_in_form(demo, tmp_path):
    raw = json.loads((demo / "models.json").read_text(encoding="utf-8"))
    raw["models"][0]["scope_tasks"] = [DEMO_TASK, "demo_*"]
    path = tmp_path / "models.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    code, out, err = select(demo, path)
    assert code == 0 and err == "" and json.loads(out)["primary"]


def _json_files():
    # review iter-1106 should-fix 1: the repo's own files, no hidden, build or untracked loop folder, each read once
    skip = {"build", "dist", "loop", "node_modules"}
    for path in sorted(ROOT.rglob("*.json")):
        parts = path.relative_to(ROOT).parts
        if not any(part.startswith(".") or part in skip or part.endswith(".egg-info") for part in parts):
            yield path, path.read_text(encoding="utf-8", errors="replace")


def test_no_committed_models_file_holds_scope_tasks():
    files = [(path, text) for path, text in _json_files() if '"models"' in text]
    assert files and (ROOT / "model_routing" / "data" / "models.json") in [path for path, _ in files]
    assert not [path for path, text in files if '"scope_tasks"' in text]


# --- the code ---------------------------------------------------------------------------------------------------

def test_the_check_is_a_function_of_registry_py_and_the_docstring_names_the_rule():
    check = registry_module._check_scope
    assert "4.1 v1.1119" in check.__doc__ and ".strip()" in inspect.getsource(check)
    assert "4.1 v1.1119" in Model.__doc__
    assert "_check_scope(self.id, self.scope_tasks)" in inspect.getsource(Model.__post_init__)


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93 and "_check_scope" not in model_routing.__all__


# --- the spec -------------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith("- v1.1119 a model's scope entry in a task name's form ")]
    return lines, at


def test_the_block_follows_v1_1100s_tests_item():
    # named test_the_block_ends_4_1_after_v1_1100s_tests_item until v1.1128 (row SCOPE3), whose block follows it
    lines, at = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_model_family_v1_1100.py): ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Where", "Messages", "Commands", "Not in this version", "No major version", "Unchanged",
                    "Restated in place", "Code", "Tests (tests/test_model_scope_v1_1119.py)"]
    assert lines[k].startswith("- v1.1128 a scope entry that matches no task of a router (row SCOPE3, ")  # from v1.1128 (row SCOPE3)
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():  # review iter-1106 nit 2: no tmp_path
    lines, at = _block()
    text = "\n".join(lines[at:at + 11])
    for words in ("model <id!r>: " + WORDS + "<value>", ", which holds <entry>",
                  "model 'fiction/cheap': " + WORDS + "(' judge ',), which holds ' judge '",
                  "model 'fiction/cheap': " + WORDS + "['judge']",
                  "<path>: invalid model row <row!r>: model 'fiction/cheap': " + WORDS
                  + "(' judge ', 'judge@*  '), which holds ' judge '",
                  "scope_tasks must be a tuple of non-empty strings, got <value!r>",
                  'Model("fiction/cheap", "cheap", 1.0, 2.0, 100_000, scope_tasks=(" judge ",))',
                  " of type <type>", "(' judge ', 'judge@*  ')", '("jduge",)', '["review_*"]'):
        assert "`" + words + "`" in text, words
    for words in ("row SCOPE3", "keeps its 93 names", "after `base_model` and before `regions`", "U+200B",
                  "such as `[\"judge\", \"review_ \"]`, routed on those at v1.1118 and is now refused, and with it "
                  "the file that holds it", "review iter-1106 should-fix 2"):
        assert words in text, words
    with pytest.raises(ValueError) as caught:
        Model("fiction/cheap", "cheap", 1.0, 2.0, 100_000, scope_tasks=(" judge ",))
    assert str(caught.value) == "model 'fiction/cheap': " + WORDS + "(' judge ',), which holds ' judge '"
    with pytest.raises(ValueError) as caught:
        cheap(["judge"])
    assert str(caught.value) == "model 'fiction/cheap': " + WORDS + "['judge']"
    assert MARK not in text


R19 = "4.1 v1.1119" + MARK


@pytest.mark.parametrize("prefix,words", [
    ("- v1.586 task scope (row SCOPE1): `Model` gains a last field, `scope_tasks: tuple[str, ...] = ()`, ",
     "a repeated pattern is kept and matches as one. From v1.1119 an entry that is padded or no plain `str` is "
     "refused too, in words naming the model (" + R19 + ")."),
    ("- v1.586 `Registry.load` reads the optional `scope_tasks` key of a row: ",
     "otherwise a list of non-empty strings, kept in file order as a tuple (from v1.1119 each in 4.2 v1.1106's form "
     "for a task's name, refused by `Model` naming the model, " + R19 + ");"),
], ids=["v1.586-model", "v1.586-load"])
def test_the_sentences_are_restated_in_place(prefix, words):
    [line] = [x for x in _lines() if x.startswith(prefix)]
    assert line.count(words) == 1


def test_the_mark_is_in_the_two_restated_sentences_alone():
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 2


LINE = ("- v1.1119 (2026-12-25): spec, code and tests (4.1, row SCOPE2, SCOUT iter 1100 probe). `Model` refuses a "
        "`scope_tasks` entry that is padded, empty or no plain `str`, naming the model and the entry, when it is built "
        "and when `Registry.load` reads a row, so a padded entry such as `\" judge \"` no longer scopes its model out "
        "of `judge` and routes the task to a model at ten times the price; a misspelled entry is still taken (row "
        "SCOPE3). No results file changes.")  # one sentence fewer after the first full suite (scratch suite-1.txt)
CLAUSE = ("v1.1119, spec, code and tests: a model's `scope_tasks` entry is refused, naming the model, when it is padded, "
          "empty or no plain `str`, when a `Model` is built and when `Registry.load` reads it, so a padded entry no "
          "longer scopes the model out of the task it names and routes that task to a dearer model (row SCOPE2)")


def test_the_changelog_holds_v1_1119_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1119_and_the_status_line_leads_with_it until v1.1120 (row HEALTH4),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1119_and_its_clause_comes_second_in_the_status_line until v1.1123 (row SHADOW1),
    # whose clause made v1.1119's the line's last, and
    # test_the_changelog_holds_v1_1119_and_its_clause_ends_the_status_line until v1.1124 (row WF1),
    # whose clause pushed v1.1119's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-86] == LINE
    assert line[-87].startswith("- v1.1118 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1119 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row HEALTH4); v1.1119, " not in status and CLAUSE not in status  # from v1.1124 (row WF1), whose clause pushed v1.1119's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SLICE1)" not in status and "; v1.1114, " not in status  # from v1.1204 (row CL1)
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
