"""DESIGN 4.4 v1.1125 (row PRIOR2, SCOUT iter 1110 probe; 4.4, 4.8 v1.709, 5.2): `Priors(categories)` checks its
argument before it stores it, a mapping of non-empty `str` names to mappings whose `scores`, when held, map a
non-empty `str` model ID to an `int` or a finite `float` that is not a `bool`, refused naming the category and the
model, and `Priors.load` names its file on each refusal, so a `"0.6"` score no longer ends a cold-start `select` in a
bare `TypeError` and a NaN, `inf` or `True` score no longer routes its model ahead of one scored 0.9. Committed ahead of
the code (v1.1125 red commit).
"""

import contextlib
import enum
import inspect
import io
import json
import types
from datetime import date
from pathlib import Path

import pytest

import model_routing
from model_routing import DATA_DIR, Model, Priors, Registry, Router, Stats, Task
from model_routing import priors as priors_module
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
SCORE = "must be a finite number that is not a bool, got "
MARK = "restated at v1.1125, row PRIOR2"
REG = Registry([Model(id="fiction/cheap", family="small", price_in=1.0, price_out=2.0, context_window=8000),
                Model(id="fiction/strong", family="large", price_in=10.0, price_out=20.0, context_window=8000)])
TASK = Task("judge", bar=0.7, min_samples=10, on_no_model="best_available", prior_category="code")


class BadRepr(str):
    def __repr__(self):
        raise RuntimeError("no repr")


class Level(enum.IntEnum):
    HIGH = 2


class Ratio(float):
    pass


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def cats(scores, **more):
    data = {"metric": "m", "source": "https://example.org", "as_of": "2026-01-01", "scores": scores}
    data.update(more)
    return {"code": data}


def refused(categories):
    with pytest.raises(ValueError) as caught:
        Priors(categories)
    return str(caught.value)


def write(tmp_path, categories, name="priors.json"):
    path = tmp_path / name
    path.write_text(json.dumps({"categories": categories}), encoding="utf-8")
    return path


def cold(priors):
    return Router(REG, {"judge": TASK}, Stats(), priors).select("judge")


NAN, INF = float("nan"), float("inf")
CASES = [
    ("str score", cats({"fiction/cheap": "0.6", "fiction/strong": 0.9}),
     f"priors category 'code': score of 'fiction/cheap' {SCORE}'0.6'"),
    ("nan score", cats({"fiction/cheap": NAN, "fiction/strong": 0.9}),
     f"priors category 'code': score of 'fiction/cheap' {SCORE}nan"),
    ("nan second", cats({"fiction/strong": 0.9, "fiction/cheap": NAN}),
     f"priors category 'code': score of 'fiction/cheap' {SCORE}nan"),
    ("inf score", cats({"fiction/cheap": INF, "fiction/strong": 0.9}),
     f"priors category 'code': score of 'fiction/cheap' {SCORE}inf"),
    ("minus inf score", cats({"fiction/cheap": -INF, "fiction/strong": 0.9}),
     f"priors category 'code': score of 'fiction/cheap' {SCORE}-inf"),
    ("true score", cats({"fiction/cheap": True, "fiction/strong": 0.9}),
     f"priors category 'code': score of 'fiction/cheap' {SCORE}True"),
    ("false score", cats({"fiction/cheap": False, "fiction/strong": 0.9}),
     f"priors category 'code': score of 'fiction/cheap' {SCORE}False"),
    ("null score", cats({"fiction/cheap": None, "fiction/strong": 0.9}),
     f"priors category 'code': score of 'fiction/cheap' {SCORE}None"),
    ("list score", cats({"fiction/cheap": [0.6], "fiction/strong": 0.9}),
     f"priors category 'code': score of 'fiction/cheap' {SCORE}[0.6]"),
    ("scores a list", cats(["fiction/cheap"]), "priors category 'code': scores must be a mapping, got list"),
    ("scores null", cats(None), "priors category 'code': scores must be a mapping, got NoneType"),
    ("empty model", cats({"": 0.5, "fiction/strong": 0.9}),
     "priors category 'code': model ID must be a non-empty str, got ''"),
    ("category a list", {"code": [1]}, "priors category 'code' must be a mapping, got list"),
    ("category a number", {"code": 5}, "priors category 'code' must be a mapping, got int"),
    ("empty name", {"": {"scores": {}}}, "priors category name must be a non-empty str, got ''"),
]
FILE_CASES = [c for c in CASES if c[0] not in ("empty model",)] + [
    ("empty model", cats({"": 0.5}), "priors category 'code': model ID must be a non-empty str, got ''")]


@pytest.mark.parametrize("label,categories,words", CASES, ids=[c[0] for c in CASES])
def test_priors_refuses_each_probe_case_in_its_words(label, categories, words):
    assert refused(categories) == words


@pytest.mark.parametrize("label,categories,words", FILE_CASES, ids=[c[0] for c in FILE_CASES])
def test_priors_load_names_its_file_on_each_refusal(tmp_path, label, categories, words):
    path = write(tmp_path, categories)
    with pytest.raises(ValueError) as caught:
        Priors.load(path)
    assert str(caught.value) == f"{path}: {words}"
    assert caught.value.__cause__ is None and caught.value.__suppress_context__


@pytest.mark.parametrize("value,words", [
    ([1], "priors categories must be a mapping, got list"),
    ("code", "priors categories must be a mapping, got str"),
    (None, "priors categories must be a mapping, got NoneType"),
])
def test_priors_refuses_categories_that_are_no_mapping(value, words):
    assert refused(value) == words


@pytest.mark.parametrize("name,shown", [(5, "5"), (None, "None"), (("a",), "('a',)")])
def test_a_category_name_that_is_no_str_is_refused(name, shown):
    assert refused({name: {"scores": {}}}) == f"priors category name must be a non-empty str, got {shown}"


@pytest.mark.parametrize("model,shown", [(5, "5"), (None, "None")])
def test_a_model_id_that_is_no_str_is_refused(model, shown):
    assert refused(cats({model: 0.5})) == f"priors category 'code': model ID must be a non-empty str, got {shown}"


def test_a_name_whose_repr_raises_is_shown_by_its_type():
    words = refused({BadRepr("code"): [1]})
    assert words == "priors category a value of type BadRepr whose repr raised must be a mapping, got list"


def test_the_load_check_of_the_file_keeps_its_words(tmp_path):
    path = tmp_path / "priors.json"
    path.write_text(json.dumps({"categories": [1]}), encoding="utf-8")
    with pytest.raises(ValueError, match=r"expected an object with a 'categories' object$"):
        Priors.load(path)


def test_the_first_fault_in_order_is_named():
    two = {"code": {"scores": {"fiction/cheap": 0.6}}, "math": {"scores": {"fiction/cheap": NAN}},
           "writing": [1]}
    assert refused(two) == f"priors category 'math': score of 'fiction/cheap' {SCORE}nan"
    assert refused({"": [1]}) == "priors category name must be a non-empty str, got ''"   # the name before the category
    assert refused(cats({"": NAN})) == "priors category 'code': model ID must be a non-empty str, got ''"
    assert refused(cats({"fiction/cheap": NAN, "": 0.5})).endswith("got nan")   # in items() order


def test_the_items_are_read_once():
    reads = []

    class Once(dict):
        def items(self):
            reads.append(self.tag)
            return super().items()

    scores = Once({"fiction/cheap": 0.6})
    scores.tag = "scores"
    categories = Once({"code": {"scores": scores}})
    categories.tag = "categories"   # review iter-1113 should-fix 4: the outer mapping counted too
    Priors(categories)
    assert reads == ["categories", "scores"]


@pytest.mark.parametrize("scores", [
    {"fiction/cheap": 0.6, "fiction/strong": 0.9},
    {"fiction/cheap": 1500, "fiction/strong": 1866},
    {"fiction/cheap": -3, "fiction/strong": 65.15},
    {"fiction/cheap": 10 ** 400, "fiction/strong": 0},
    {"fiction/cheap": Level.HIGH, "fiction/strong": 0.5},
    {"fiction/cheap": Ratio(0.6), "fiction/strong": 0.9},
    {},
], ids=["unit", "elo", "negative and percent", "int too large for a float", "int subclass", "float subclass", "empty"])
def test_the_values_the_rule_allows_are_taken_and_stored_as_given(scores):
    categories = cats(scores)
    p = Priors(categories)
    assert p.categories is categories
    assert p.ranked("code") == sorted(scores, key=lambda m: (-scores[m], m))


def test_a_float_subclass_holding_nan_is_refused():   # review iter-1113 should-fix 3
    assert refused(cats({"fiction/cheap": Ratio("nan")})) == f"priors category 'code': score of 'fiction/cheap' {SCORE}nan"
    assert refused(cats({"fiction/cheap": Ratio("-inf")})).endswith(f"{SCORE}-inf")


def test_a_category_without_scores_and_mappings_of_any_kind_are_taken():
    assert Priors({"code": {"metric": "m"}}).ranked("code") == []
    proxy = types.MappingProxyType({"code": types.MappingProxyType(
        {"scores": types.MappingProxyType({"fiction/cheap": 0.6, "fiction/strong": 0.9})})})
    p = Priors(proxy)
    assert p.score("code", "fiction/strong") == 0.9 and p.ranked("code") == ["fiction/strong", "fiction/cheap"]
    assert cold(p).primary == "fiction/strong"
    assert Priors({}).ranked("code") == [] and Priors({"code": {"metric": 5, "source": None}}).score("code", "x") is None


def test_a_cold_start_select_routes_on_the_good_scores():
    decision = cold(Priors(cats({"fiction/cheap": 0.6, "fiction/strong": 0.9})))
    assert (decision.primary, decision.basis) == ("fiction/strong", "prior")


def test_the_packaged_priors_load_as_they_are():
    raw = json.loads((DATA_DIR / "priors.json").read_text(encoding="utf-8"))["categories"]
    p = Priors.load(DATA_DIR / "priors.json")
    assert p.categories == raw and sorted(p.categories) == ["abstract_reasoning", "code", "professional_writing"]
    assert p.ranked("code")[0] == "anthropic/claude-opus-5.5"


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(argv, today=date(2026, 12, 25))
    return rc, out.getvalue(), err.getvalue()


def _packaged_with(change):
    raw = json.loads((DATA_DIR / "priors.json").read_text(encoding="utf-8"))
    raw["categories"]["abstract_reasoning"]["scores"]["openai/gpt-6-astra"] = change
    return raw["categories"]


@pytest.mark.parametrize("value,shown", [("62.7", "'62.7'"), (NAN, "nan"), (True, "True"), (None, "None")])
def test_select_exits_2_on_one_error_line_naming_the_file(tmp_path, value, shown):
    path = write(tmp_path, _packaged_with(value))
    rc, out, err = run(["select", "math_final_answer", "--stats", str(tmp_path / "none.json"), "--priors", str(path)])
    assert (rc, out) == (2, "")
    assert err == (f"error: {path}: priors category 'abstract_reasoning': score of 'openai/gpt-6-astra' "
                   f"{SCORE}{shown}\n")


@pytest.mark.parametrize("change,words", [
    ("scores", "priors category 'abstract_reasoning': scores must be a mapping, got list"),
    ("category", "priors category 'abstract_reasoning' must be a mapping, got list"),
])
def test_select_exits_2_on_a_scores_or_a_category_that_is_no_mapping(tmp_path, change, words):
    # review iter-1113 should-fix 2: at v1.1124 the first ended in an AttributeError traceback, the second exited 3
    raw = json.loads((DATA_DIR / "priors.json").read_text(encoding="utf-8"))["categories"]
    if change == "scores":
        raw["abstract_reasoning"]["scores"] = ["openai/gpt-6-astra"]
    else:
        raw["abstract_reasoning"] = [1]
    path = write(tmp_path, raw)
    rc, out, err = run(["select", "math_final_answer", "--stats", str(tmp_path / "none.json"), "--priors", str(path)])
    assert (rc, out, err) == (2, "", f"error: {path}: {words}\n")


def test_select_on_the_good_file_routes_on_its_prior(tmp_path):
    path = write(tmp_path, _packaged_with(62.7))
    rc, out, err = run(["select", "math_final_answer", "--stats", str(tmp_path / "none.json"), "--priors", str(path)])
    assert rc == 0 and "error:" not in err and out


def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def test_the_check_is_in_its_place_and_the_docstrings_name_the_rule():
    init = inspect.getsource(Priors.__init__)
    assert init.index("_check_categories(categories)") < init.index("self.categories = categories")
    load = inspect.getsource(Priors.load)
    assert load.index("expected an object with a 'categories' object") < load.index("from None")
    check = inspect.getsource(priors_module._check_categories)
    assert "math.isfinite" in check and "isinstance(score, bool)" in check and ".items())" in check
    assert "4.4 v1.1125" in " ".join(Priors.__doc__.split()) and "4.4 v1.1125" in " ".join(Priors.load.__doc__.split())
    for method in (Priors.score, Priors.ranked):
        assert "isinstance(data, Mapping)" in inspect.getsource(method)


# --- the spec -------------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith(
        "- v1.1125 a prior's categories and scores checked when built (row PRIOR2, ")]
    return lines, at


def test_the_block_follows_the_ranked_item_and_ends_4_4():
    lines, at = _block()
    assert lines[at - 1] == "- `.ranked(category) -> list[str]` model IDs by descending score, ties by ascending ID"
    assert lines[at - 5] == "### 4.4 Priors (`priors.py`)"
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Order", "Messages", "Commands", "Not checked", "No major version", "Unchanged",
                    "Restated in place", "Code", "Tests (tests/test_priors_form_v1_1125.py)"]
    assert lines[k] == "" and lines[k + 1] == "### 4.5 Procedures (`procedures.py`, v1.576, row PROC1a)"
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    text = "\n".join(lines[at:at + 11])
    for words in ("priors categories must be a mapping, got <type>",
                  "priors category name must be a non-empty str, got <name shown>",
                  "priors category <name shown> must be a mapping, got <type>",
                  "priors category <name shown>: scores must be a mapping, got <type>",
                  "priors category <name shown>: model ID must be a non-empty str, got <id shown>",
                  f"priors category <name shown>: score of <id shown> {SCORE}<score shown>",
                  f"priors category 'code': score of 'fiction/cheap' {SCORE}'0.6'", "... got nan", "... got True",
                  "<path>: <words>", "TypeError: bad operand type for unary -: 'str'",
                  "AttributeError: 'list' object has no attribute 'get'", "error:", "math.isfinite"):
        assert "`" + words + "`" in text, words
    for words in ("65.15", "1866", "exit", "keeps its 93 names", "5.2 v1.1082", "4.2 v1.1106", "rows PRIOR1 and REG2",
                  "raised from None", "a `float` being finite", "exited 3 as if no model were scored",
                  "should-fix 1", "not checked again", "drops the key instead"):
        assert words in text, words
    assert refused(cats({"fiction/cheap": "0.6"})) == f"priors category 'code': score of 'fiction/cheap' {SCORE}'0.6'"


def test_the_sentence_is_restated_in_place():
    [line] = [x for x in _lines() if x.startswith("- `Priors.load(path)` reads ")]
    words = ("`Priors(categories: dict)` takes the same inner dict. From v1.1125 it takes any mapping in place of each "
             "dict, and each category, its `scores` and each score are checked when the `Priors` is built, a score an "
             "`int` or a finite `float` that is no `bool` (4.4 v1.1125; " + MARK + ")")   # review iter-1113 nit 3
    assert line.count(words) == 1 and line.endswith(words)


def test_the_mark_is_in_the_restated_sentence_and_the_blocks_restated_item_alone():
    lines, at = _block()
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 2
    assert "\n".join(lines[at:at + 11]).count(MARK) == 1


LINE = ("- v1.1125 (2026-12-25): spec, code and tests (4.4, row PRIOR2, SCOUT iter 1110 probe). `Priors(...)` and "
        "`Priors.load` refuse a category or `scores` that is no mapping, an empty model ID and a score that is no finite "
        "`int` or `float` or is a bool, naming the category and the model, so a `\"0.6\"`, NaN or `True` score no "
        "longer crashes or misorders a cold-start `select`. No results file changes.")
CLAUSE = ("v1.1125, spec, code and tests: a `Priors` refuses, naming the category and the model, a score that is no "
          "finite `int` or `float` or is a bool, and a category or `scores` that is no mapping, so a `\"0.6\"` score no "
          "longer ends a cold-start `select` in a `TypeError` and a NaN or `True` one no longer routes its model first "
          "(row PRIOR2)")


def test_the_changelog_holds_v1_1125_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1125_and_the_status_line_leads_with_it until v1.1126 (row PRIOR1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1125_and_its_clause_comes_second_in_the_status_line until v1.1129 (row CI38d),
    # whose clause made v1.1125's the line's last, and
    # test_the_changelog_holds_v1_1125_and_its_clause_ends_the_status_line until v1.1130 (row CI38e),
    # whose clause pushed v1.1125's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-80] == LINE
    assert line[-81].startswith("- v1.1124 (2026-12-25): ")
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
    assert sum(x.startswith("- v1.1125 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row PRIOR1); v1.1125, " not in status and CLAUSE not in status  # from v1.1130 (row CI38e), whose clause pushed v1.1125's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row HEALTH4)" not in status and "; v1.1120, " not in status  # from v1.1204 (row CL1)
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
