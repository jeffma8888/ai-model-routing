"""DESIGN 4.2 v1.1127 (row CASC1, SCOUT iter 1110 probe; 7 v1.532, v1.535 and v1.536, 4.2 v1.1123): a cascade's `cheap`
and `strong` are each a non-empty `str` with no `>` or `@` and no white space at either end, refused naming the field
and the value when the `Cascade` is built and when `load_tasks` reads it, checked after every v1.532 check, so a padded
model no longer leaves its cascade `cascade_unknown_model` and routes the task to the strong model alone; a cascade key
with a padded part is no valid cascade id. Committed ahead of the code (v1.1127 red commit).
"""

import contextlib
import inspect
import io
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import (Cascade, Model, Outcome, Registry, Router, Stats, Task, calibrate_from_results, evaluate,
                           load_tasks, outcomes_from_rows)
from model_routing.cli import main
from model_routing.tasks import parse_cascade_id

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WORDS = "model ID must have no white space at either end, got "
KEY = "holds '>' but is no valid cascade id"
MARK = "restated at v1.1127, row CASC1"
CHEAP, STRONG = "fiction/cheap", "fiction/strong"
ID = "fiction/cheap>fiction/strong@json"
REG = Registry([Model(id=CHEAP, family="small", price_in=1.0, price_out=2.0, context_window=8000),
                Model(id=STRONG, family="large", price_in=10.0, price_out=20.0, context_window=8000)])


class Sub(str):
    pass


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


PADS = [(" {}", "' {}'"), ("{} ", "'{} '"), (" {} ", "' {} '"), ("\t{}", "'\\t{}'"), ("{}\n", "'{}\\n'"),
        ("\r\n{}", "'\\r\\n{}'"), ("\xa0{}", "'\\xa0{}'"), ("\u3000{}", "'\\u3000{}'")]
BAD = ([("cheap", p.format(CHEAP), STRONG, s.format(CHEAP)) for p, s in PADS]
       + [("strong", CHEAP, p.format(STRONG), s.format(STRONG)) for p, s in PADS])
IDS = [f"{field}={cheap!r}/{strong!r}" for field, cheap, strong, _ in BAD]


def refused(*args, **kw):
    with pytest.raises(ValueError) as caught:
        Cascade(*args, **kw)
    return str(caught.value)


# --- the rule -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("field,cheap,strong,shown", BAD, ids=IDS)
def test_each_padded_model_is_refused_naming_the_field_and_the_value(field, cheap, strong, shown):
    assert refused(cheap=cheap, strong=strong, signal="json") == f"cascade {field} {WORDS}{shown}"


def test_the_probes_cascade_is_refused_in_the_words_the_spec_gives():
    assert refused(cheap=" fiction/cheap", strong=STRONG, signal="json") == \
        "cascade cheap model ID must have no white space at either end, got ' fiction/cheap'"
    assert refused(cheap=CHEAP, strong="fiction/strong ", signal="json") == \
        "cascade strong model ID must have no white space at either end, got 'fiction/strong '"


def test_cheap_is_checked_before_strong():
    assert refused(" a/b", " c/d", "json") == f"cascade cheap {WORDS}' a/b'"


V532 = [((" fiction/cheap", " fiction/cheap", "json"), "cascade cheap and strong must differ, both are ' fiction/cheap'"),
        ((" a>b", STRONG, "json"), "cascade cheap model ID must not contain '>' or '@', got ' a>b'"),
        ((CHEAP, " b@c ", "json"), "cascade strong model ID must not contain '>' or '@', got ' b@c '"),
        ((" fiction/cheap", STRONG, " json"), "cascade signal must match [a-z0-9][a-z0-9._-]*, got ' json'"),
        ((" fiction/cheap", STRONG, "JSON"), "cascade signal must match [a-z0-9][a-z0-9._-]*, got 'JSON'"),
        (("", " fiction/strong", "json"), "cascade cheap must be a non-empty string, got ''"),
        ((" fiction/cheap", 5, "json"), "cascade strong must be a non-empty string, got 5"),
        ((" fiction/cheap", STRONG, ""), "cascade signal must be a non-empty string, got ''")]


@pytest.mark.parametrize("args,words", V532, ids=[repr(a) for a, _ in V532])
def test_a_value_v1_532_refuses_keeps_its_words_when_it_is_padded_too(args, words):
    assert refused(*args) == words


def test_a_str_subclass_is_read_by_its_own_strip():
    assert refused(Sub(" fiction/cheap"), STRONG, "json") == f"cascade cheap {WORDS}' fiction/cheap'"
    cascade = Cascade(Sub(CHEAP), Sub(STRONG), "json")
    assert type(cascade.cheap) is Sub and type(cascade.strong) is Sub and cascade.id == ID

    class Odd(str):
        def strip(self, chars=None):
            return "other"
    with pytest.raises(ValueError, match="^cascade strong model ID must have no white space at either end, "):
        Cascade(CHEAP, Odd(STRONG), "json")


ALLOWED = ["fiction/my cheap", "\u200bfiction/cheap", "fiction/cheap\u200b", "Fiction/Cheap", "fiction/a+b", "x"]


@pytest.mark.parametrize("value", ALLOWED)
def test_the_values_the_rule_allows_are_built_as_given(value):
    for cheap, strong in ((value, STRONG), (CHEAP, value)):
        cascade = Cascade(cheap, strong, "json")
        assert (cascade.cheap, cascade.strong, cascade.id) == (cheap, strong, f"{cheap}>{strong}@json")
        assert parse_cascade_id(cascade.id) == cascade


# --- load_tasks ----------------------------------------------------------------------------------------------------

def _tasks_file(tmp_path, cheap, strong, name="tasks.json"):
    path = tmp_path / name
    path.write_text(json.dumps({"tasks": [{"name": "judge", "bar": 0.7, "min_samples": 10, "cascades": [
        {"cheap": cheap, "strong": strong, "signal": "json"}]}]}), encoding="utf-8")
    return path


@pytest.mark.parametrize("field,cheap,strong,shown", BAD, ids=IDS)
def test_load_tasks_names_its_file(tmp_path, field, cheap, strong, shown):
    path = _tasks_file(tmp_path, cheap, strong)
    with pytest.raises(ValueError) as caught:
        load_tasks(path)
    assert str(caught.value) == f"{path}: cascade {field} {WORDS}{shown}"


def test_load_tasks_takes_a_cascade_in_form(tmp_path):
    tasks = load_tasks(_tasks_file(tmp_path, "fiction/my cheap", STRONG))
    assert [c.id for c in tasks["judge"].cascades] == ["fiction/my cheap>fiction/strong@json"]


# --- select(cascades=True) -----------------------------------------------------------------------------------------

def _route(cheap, strong):
    """The probe: 60 of 100 on fiction/cheap, 99 of 100 on fiction/strong, 98 of 100 with 20 escalated on the cascade."""
    cascade = Cascade(cheap=cheap, strong=strong, signal="json")
    stats = Stats()
    stats.add("judge", CHEAP, 60, 100)
    stats.add("judge", STRONG, 99, 100)
    stats.add("judge", cascade.id, 98, 100, escalated=20)
    task = Task(name="judge", bar=0.7, min_samples=10, cascades=[cascade])
    return Router(REG, {"judge": task}, stats).select("judge", cascades=True)


def test_the_probes_cascade_in_form_routes_on_its_own_trials():
    decision = _route(CHEAP, STRONG)
    assert decision.primary == ID
    assert [(c.model_id, c.reason, c.trials) for c in decision.candidates] == [
        (CHEAP, "below_bar", 100), (STRONG, "passes", 100), (ID, "passes", 100)]


@pytest.mark.parametrize("field,cheap,strong,shown", BAD, ids=IDS)
def test_a_padded_cascade_never_routes_the_task_to_the_strong_model_alone(field, cheap, strong, shown):
    with pytest.raises(ValueError) as caught:
        _route(cheap, strong)
    assert str(caught.value) == f"cascade {field} {WORDS}{shown}"


# --- keys ----------------------------------------------------------------------------------------------------------

PADDED_KEYS = [" fiction/cheap>fiction/strong@json", "fiction/cheap >fiction/strong@json",
               "fiction/cheap> fiction/strong@json", "fiction/cheap>fiction/strong @json",
               "\tfiction/cheap>fiction/strong@json"]


@pytest.mark.parametrize("key", PADDED_KEYS)
def test_a_key_with_a_padded_part_is_no_valid_cascade_id(key):
    assert parse_cascade_id(key) is None
    assert parse_cascade_id(ID) == Cascade(CHEAP, STRONG, "json")


@pytest.mark.parametrize("key", PADDED_KEYS)
def test_stats_add_refuses_a_padded_key_in_its_words(key):
    stats = Stats()
    with pytest.raises(ValueError) as caught:
        stats.add("judge", key, 98, 100, escalated=20)
    # from v1.1200 (row STATSKEY1): a whole key with white space at either end is refused in 4.3 v1.1200's words,
    # before the cascade check
    assert str(caught.value) == (f"model {key!r} {KEY}" if key == key.strip() else "model_id must have no white space at either end, got " + repr(key))
    assert list(stats.items()) == []


@pytest.mark.parametrize("key", PADDED_KEYS)
def test_stats_load_refuses_a_padded_key_naming_the_file(tmp_path, key):
    row = {"task": "judge", "model": key, "successes": 98, "trials": 100, "escalated": 20}
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({"stats": [row]}), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        Stats.load(path)
    # from v1.1200 (row STATSKEY1): a whole key with white space at either end is refused in 4.3 v1.1200's words
    assert str(caught.value) == (f"{path}: model {key!r} {KEY}: {row!r}" if key == key.strip() else
                                 f"{path}: model must have no white space at either end: {row!r}")


def test_stats_load_takes_the_key_in_form(tmp_path):
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({"stats": [{"task": "judge", "model": ID, "successes": 98, "trials": 100,
                                           "escalated": 20}]}), encoding="utf-8")
    stats = Stats.load(path)
    assert stats.get("judge", ID) == (98, 100) and stats.escalations("judge", ID) == 20


@pytest.mark.parametrize("key", PADDED_KEYS)
def test_calibrate_and_outcomes_from_rows_refuse_a_padded_key(key):
    row = {"task": "judge", "model": key, "item": "i1", "correct": True, "cost_usd": 0.1, "escalated": False}
    with pytest.raises(ValueError) as caught:
        calibrate_from_results([row])
    # from v1.1200 (row STATSKEY1): through .add, so a whole key padded at either end gets 4.3 v1.1200's words
    # from v1.1203 (row CAL2): checked right after it is read, so a whole key padded at either end is named with the row
    assert str(caught.value) == (f"model {key!r} {KEY}" if key == key.strip() else "'model' must have no white space at either end, got " + repr(key) + ": " + repr(row))
    with pytest.raises(ValueError) as caught:
        outcomes_from_rows([row])
    assert str(caught.value) == f"model {key!r} {KEY}: {row!r}"


@pytest.mark.parametrize("key", PADDED_KEYS)
def test_evaluate_refuses_an_outcome_with_a_padded_key(key):
    outcomes = [Outcome("judge", f"i{k}", key, True, 0.1, escalated=False) for k in range(4)]
    with pytest.raises(ValueError) as caught:
        evaluate(outcomes, [0.7], min_samples=1)
    assert str(caught.value) == f"outcome for task 'judge', item 'i0', model {key!r}: the model {KEY}"


def test_a_padded_model_key_is_refused_by_stats_from_v1_1200():
    # named test_a_padded_model_key_is_still_taken_by_stats until v1.1200 (row STATSKEY1), which refuses it
    stats = Stats()
    with pytest.raises(ValueError) as caught:
        stats.add("judge", " fiction/cheap", 1, 2)
    assert str(caught.value) == "model_id must have no white space at either end, got ' fiction/cheap'"
    assert stats.get("judge", " fiction/cheap") == (0, 0)


# --- commands ------------------------------------------------------------------------------------------------------

def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(argv)
    return rc, out.getvalue(), err.getvalue()


def _select_files(tmp_path):
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps({"models": [
        {"id": CHEAP, "family": "small", "price_in": 1.0, "price_out": 2.0, "context_window": 8000},
        {"id": STRONG, "family": "large", "price_in": 10.0, "price_out": 20.0, "context_window": 8000}]}),
        encoding="utf-8")
    stats = tmp_path / "stats.json"
    stats.write_text(json.dumps({"stats": [{"task": "judge", "model": CHEAP, "successes": 60, "trials": 100},
                                           {"task": "judge", "model": STRONG, "successes": 99, "trials": 100}]}),
                     encoding="utf-8")
    return registry, stats


@pytest.mark.parametrize("field,cheap,strong,shown", [BAD[0], BAD[len(PADS) + 1]], ids=[IDS[0], IDS[len(PADS) + 1]])
def test_select_exits_2_on_one_error_line_naming_the_file(tmp_path, field, cheap, strong, shown):
    registry, stats = _select_files(tmp_path)
    tasks = _tasks_file(tmp_path, cheap, strong)
    rc, out, err = _run(["select", "judge", "--registry", str(registry), "--tasks", str(tasks), "--stats", str(stats)])
    assert (rc, out) == (2, "")
    assert err == f"error: {tasks}: cascade {field} {WORDS}{shown}\n"


def test_select_on_a_cascade_in_form_routes_as_without_it(tmp_path):
    registry, stats = _select_files(tmp_path)
    tasks = _tasks_file(tmp_path, CHEAP, STRONG)
    rc, out, err = _run(["select", "judge", "--registry", str(registry), "--tasks", str(tasks), "--stats", str(stats),
                         "--json"])
    assert (rc, err) == (0, "")
    assert json.loads(out)["primary"] == STRONG


def _strings(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _strings(k)
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)
    elif isinstance(value, str):
        yield value


def test_no_cascade_id_in_a_committed_json_file_has_a_padded_part():
    files = sorted([*ROOT.glob("evidence/*/*.json"), *ROOT.glob("model_routing/data/*.json"), *ROOT.glob("tests/*.json")])
    assert len(files) >= 40
    seen = set()
    for path in files:
        for s in _strings(json.loads(path.read_text(encoding="utf-8"))):
            if s.count(">") == 1 and s.split(">")[1].count("@") == 1 and not s.startswith("proc:"):
                cheap, rest = s.split(">")
                strong, _ = rest.split("@")
                assert cheap == cheap.strip() and strong == strong.strip(), (path.name, s)
                assert parse_cascade_id(s) is not None, (path.name, s)
                seen.add(s)
    assert len(seen) >= 100


# --- the code ------------------------------------------------------------------------------------------------------

def test_the_package_keeps_its_names():
    assert len(model_routing.__all__) == 93


def test_the_code_is_in_its_place_and_the_docstrings_name_the_rule():
    post = inspect.getsource(Cascade.__post_init__)
    at = post.index('raise ValueError(f"cascade {name} model ID must have no white space at either end, "')
    assert post.index("cascade signal must match") < at and "value != value.strip()" in post
    assert post.index("cascade cheap and strong must differ") < post.index("cascade signal must match") < at
    assert "4.2 v1.1127" in " ".join(Cascade.__doc__.split())
    assert "4.2 v1.1127" in " ".join(parse_cascade_id.__doc__.split())


# --- the spec ------------------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [k for k, x in enumerate(lines) if x.startswith(
        "- v1.1127 a cascade's models in a route's form (row CASC1, ")]
    return lines, at


def test_the_block_follows_v1_1126s_block_and_precedes_v1_1135s():
    # named test_the_block_follows_v1_1126s_block_and_ends_4_2 until v1.1135 (row TASK3), whose block follows it
    lines, at = _block()
    k = at - 1
    while lines[k].startswith("  - "):
        k -= 1
    assert lines[k].startswith("- v1.1126 a task's prior category in a task name's form, ")
    subs = []
    k = at + 1
    while lines[k].startswith("  - "):
        subs.append(lines[k][4:].split(":", 1)[0])
        k += 1
    assert subs == ["Rule", "Keys", "Messages", "Commands", "Not in this version", "No major version", "Unchanged",
                    "Restated in place", "Code", "Tests (tests/test_cascade_models_v1_1127.py)"]
    assert lines[k].startswith("- v1.1135 a tasks file named on each refused task row (row TASK3, ")  # from v1.1135
    assert lines.index("### 4.2 Task (`tasks.py`)") < at < lines.index("### 4.3 Quality statistics (`stats.py`)")
    for x in lines[at:k]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_words_the_code_gives():
    lines, at = _block()
    text = "\n".join(lines[at:at + 11])
    example = f"cascade cheap {WORDS}' fiction/cheap'"
    key = f"model ' fiction/cheap>fiction/strong@json' {KEY}"
    for words in (f"cascade <field> {WORDS}<value repr>", example, f"<path>: {example}", key,
                  "cascade_unknown_model", "error:", "\" fiction/cheap>fiction/strong@json\"",
                  "\"fiction/cheap>fiction/strong @json\"", "\"fiction/my cheap\"", "\"fiction/chep\"",
                  "cascades=True", "value != value.strip()"):
        assert "`" + words + "`" in text, words
    for words in ("exit 2", "row REG2", "keeps its 93 names", "4.2 v1.1123", "4.2 v1.1099", "7 v1.535", "12.1 v1.538",
                  "5.2 v1.536", "U+200B", "cheap` before `strong", "No signature changes", "(a test)",
                  "evidence/tau2-bench/cascades.py", "evidence/livecodebench/cascades.py"):
        assert words in text, words
    assert refused(" fiction/cheap", STRONG, "json") == example
    with pytest.raises(ValueError) as caught:
        Stats().add("judge", " fiction/cheap>fiction/strong@json", 98, 100, escalated=20)
    # from v1.1200 (row STATSKEY1), which restates the Messages item's example: a key with white space at either end
    # is refused in 4.3 v1.1200's words first, one padded beside its @ keeps these
    assert str(caught.value) == "model_id must have no white space at either end, got ' fiction/cheap>fiction/strong@json'"
    with pytest.raises(ValueError) as caught:
        Stats().add("judge", "fiction/cheap>fiction/strong @json", 98, 100, escalated=20)
    assert str(caught.value) == f"model 'fiction/cheap>fiction/strong @json' {KEY}"


def test_the_items_are_restated_in_place():
    lines = _lines()
    [item] = [x for x in lines if x.startswith("  - `@dataclass(frozen=True) class Cascade`, exported: ")]
    assert item.endswith("or a `signal` that does not match `[a-z0-9][a-z0-9._-]*` (from v1.1127 also a model ID with "
                         "white space at either end, checked last, 4.2 v1.1127; " + MARK + ")")
    [rule] = [x for x in lines if x.startswith("- v1.536 cascades (row ESC2b): `.select` gains a keyword `cascades=False`, ")]
    assert rule.endswith("and `decide_delegation` (13.3) and `Executor.call` (7, until row ESC2c) pass none; from v1.1127 a "
                         "cascade whose model has white space at either end is refused when it is built, so no such "
                         "cascade is a candidate `cascade_unknown_model` (4.2 v1.1127; " + MARK + ")")
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 3
    lines, at = _block()
    assert "\n".join(lines[at:at + 11]).count(MARK) == 1


LINE = ("- v1.1127 (2026-12-26): spec, code and tests (4.2, 5.2, 7, row CASC1, SCOUT iter 1110 probe). A `Cascade`'s "
        "`cheap` and `strong` have no white space at either end, refused naming the field and the value when the cascade "
        "is built and when `load_tasks` reads it, so a padded model no longer leaves its cascade `cascade_unknown_model` "
        "and routes the task to the strong model alone; a cascade key with a padded part is no valid cascade id. No "
        "results file changes.")
CLAUSE = ("v1.1127, spec, code and tests: a `Cascade`'s `cheap` and `strong` are refused, naming the field and the value, "
          "when they have white space at either end, so a padded model no longer leaves its cascade "
          "`cascade_unknown_model` and routes the task to the strong model alone (row CASC1)")


def test_the_changelog_holds_v1_1127_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1127_and_the_status_line_leads_with_it until v1.1128 (row SCOPE3),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1127_and_its_clause_comes_second_in_the_status_line until v1.1131 (row BUD3),
    # whose clause made v1.1127's the line's last, and
    # test_the_changelog_holds_v1_1127_and_its_clause_ends_the_status_line until v1.1132 (row STKEY2),
    # whose clause pushed v1.1127's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-78] == LINE
    assert line[-79].startswith("- v1.1126 (2026-12-26): ")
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
    assert sum(x.startswith("- v1.1127 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row SCOPE3); v1.1127, " not in status and CLAUSE not in status  # from v1.1132 (row STKEY2), whose clause pushed v1.1127's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row POL3)" not in status and "; v1.1122, " not in status  # from v1.1204 (row CL1)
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
