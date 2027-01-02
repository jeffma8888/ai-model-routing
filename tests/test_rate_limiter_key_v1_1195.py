"""DESIGN 4.6 v1.1195 (row RL1, SCOUT iter 1090 probe; 4.6 v1.786, v1.789, v1.811, v1.816 and v1.873, 4.1 v1.1193): a
``RateLimiter``'s ``limits`` key with white space at either end is refused naming it when the limiter is built, in
v1.786's words with 4.1 v1.1193's added, where to v1.1194 it was kept as given, a window no registry model reserves
in, so its model's ``rpm_limit`` and ``tpm_limit`` held no call and every ``Executor.call`` was admitted. A key that
names no registry model is still taken, and ``.reserve``, ``.reserve_all``, ``.close`` and ``.counts`` keep their
checks. Committed ahead of the code (v1.1195 red commit).
"""

import inspect
import json
from pathlib import Path

import pytest

import model_routing
from model_routing import (Completion, Executor, FakeProvider, Model, RateLimited, RateLimiter, Registry)
from model_routing import budget as budget_module

import test_router_exclude_v1_1091 as v1091
from test_readme import package_lines

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WORDS = "a limits key must be a non-empty model ID with no white space at either end, got "
OLD_WORDS = "a limits key must be a non-empty model ID, got "
CHEAP, STRONG = v1091.CHEAP, v1091.STRONG
MARK = "restated at v1.1195, row RL1"
LEAD = "- v1.1195 a `RateLimiter` key with no white space at either end (row RL1, "
ADDED_V1_1195 = 4  # the lines v1.1195's code adds to model_routing/*.py, all in budget.py


class Name(str):
    pass


BAD = [" fiction/cheap", "fiction/cheap ", " fiction/cheap ", "fiction/cheap\t", "\tfiction/cheap", "fiction/cheap\n",
       "\u00a0fiction/cheap", "fiction/cheap\u3000", " ", "\t", "fiction/chaep ", Name(" fiction/cheap")]
BAD_IDS = ["leading", "trailing", "both", "trailing-tab", "leading-tab", "trailing-newline", "leading-nbsp",
           "trailing-ideographic", "space", "tab", "misspelled-trailing", "str-subclass-leading"]
GOOD = [CHEAP, "fiction/chaep", "fiction/ cheap", "Fiction/Cheap", "\u200bfiction/cheap", "fiction/cheap\ufeff",
        Name(CHEAP)]
GOOD_IDS = ["exact", "misspelled", "inner-space", "other-case", "zero-width-space", "bom", "str-subclass"]
ZERO = {"requests": 0, "tokens": 0, "batch_requests": 0, "batch_tokens": 0}


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _refused(call):
    with pytest.raises(ValueError) as excinfo:
        call()
    return str(excinfo.value)


def _limiter(limits):
    return RateLimiter(limits, clock=lambda: 0.0)


def _calls(key):
    """The probe: three ``Executor.call("judge", ...)`` calls under ``rpm_limit`` 1 on ``key``, the clock held."""
    calls = []
    provider = FakeProvider({m: (lambda m: lambda _: calls.append(m) or Completion("ok", 1, 1))(m)
                             for m in (CHEAP, STRONG)})
    executor = Executor(v1091._router(), provider, rate_limiter=_limiter({key: {"rpm_limit": 1}}))
    for _ in range(3):
        executor.call("judge", v1091.MESSAGES)
    return calls


# --- each padded key refused when the limiter is built ----------------------------------------------------------

@pytest.mark.parametrize("key", BAD, ids=BAD_IDS)
def test_a_padded_key_is_refused_naming_it(key):
    assert _refused(lambda: _limiter({key: {"rpm_limit": 1}})) == WORDS + repr(key)
    assert _refused(lambda: RateLimiter({key: {"rpm_limit": 1, "tpm_limit": 10}})) == WORDS + repr(key)


@pytest.mark.parametrize("key", BAD, ids=BAD_IDS)
def test_a_padded_key_beside_a_key_in_the_form_is_refused(key):
    assert _refused(lambda: _limiter({STRONG: {"rpm_limit": 1}, key: {"rpm_limit": 1}})) == WORDS + repr(key)
    assert _refused(lambda: _limiter({key: {"rpm_limit": 1}, STRONG: {"rpm_limit": 1}})) == WORDS + repr(key)


def test_the_key_is_checked_before_its_limits_are_read_and_in_the_mappings_order():
    for limits in (None, {}, {"rpm": 1}, {"rpm_limit": 0}, 5):
        assert _refused(lambda: _limiter({" fiction/cheap ": limits})) == WORDS + "' fiction/cheap '"
    # a bad row of an earlier key in the form is named first
    assert _refused(lambda: _limiter({STRONG: {"rpm_limit": 0}, " fiction/cheap ": {"rpm_limit": 1}})) == \
        "rpm_limit of 'fiction/strong' must be an int from 1 to 2**53, got 0"
    assert _refused(lambda: _limiter({"fiction/cheap ": {"rpm_limit": 1}, " fiction/strong": {"rpm_limit": 1}})) == \
        WORDS + "'fiction/cheap '"


def test_v1_786_words_for_a_key_that_is_no_str_or_is_empty_are_kept():
    for key, shown in (("", "''"), (5, "5"), (None, "None"), (b"fiction/cheap", "b'fiction/cheap'"), (1.5, "1.5")):
        assert _refused(lambda: _limiter({key: {"rpm_limit": 1}})) == OLD_WORDS + shown


def test_every_argument_check_after_the_keys_keeps_its_order():
    assert _refused(lambda: RateLimiter({" x/y": {"rpm_limit": 1}}, batch_share=2.0)) == WORDS + "' x/y'"
    assert _refused(lambda: RateLimiter({"x/y": {"rpm_limit": 1}}, batch_share=2.0)).startswith("batch_share ")


# --- the probe through the executor ------------------------------------------------------------------------

def test_the_exact_key_sends_the_first_call_to_cheap_and_moves_the_next_two():
    assert _calls(CHEAP) == [CHEAP, STRONG, STRONG]


@pytest.mark.parametrize("key", BAD[:5], ids=BAD_IDS[:5])
def test_a_padded_key_is_refused_before_any_executor_is_built(key):
    assert _refused(lambda: _calls(key)) == WORDS + repr(key)


def test_a_misspelled_key_is_taken_and_holds_no_call():
    assert _calls("fiction/chaep") == [CHEAP, CHEAP, CHEAP]


# --- the keys the rule takes -------------------------------------------------------------------------------

@pytest.mark.parametrize("key", GOOD, ids=GOOD_IDS)
def test_the_keys_the_rule_takes_are_stored_as_given(key):
    rl = _limiter({key: {"rpm_limit": 1}})
    assert rl.counts(key) == ZERO
    rl.reserve(key, 10)
    assert rl.counts(key) == {"requests": 1, "tokens": 10, "batch_requests": 0, "batch_tokens": 0}
    with pytest.raises(RateLimited):
        rl.reserve(key, 10)
    [stored] = list(rl._limits)
    assert stored is key


def test_a_str_subclass_is_taken_as_given_and_a_padded_one_refused():
    key = Name(CHEAP)
    assert _calls(key) == [CHEAP, STRONG, STRONG]
    assert _refused(lambda: _limiter({Name(CHEAP + " "): {"rpm_limit": 1}})) == WORDS + "'fiction/cheap '"


def test_from_registry_builds_as_before():
    registry = Registry([Model(id=CHEAP, family="small", price_in=1.0, price_out=2.0, context_window=8000,
                               rpm_limit=1),
                         Model(id=STRONG, family="big", price_in=5.0, price_out=10.0, context_window=8000)])
    rl = RateLimiter.from_registry(registry, clock=lambda: 0.0)
    assert list(rl._limits) == [CHEAP] and rl.counts(CHEAP) == ZERO
    rl.reserve(CHEAP, 10)
    with pytest.raises(RateLimited):
        rl.reserve(CHEAP, 10)
    assert _refused(lambda: Model(id=" fiction/x ", family="x", price_in=1.0, price_out=2.0, context_window=8000,
                                  rpm_limit=1)) == "id must be a non-empty string with no white space at either end, got ' fiction/x '"


# --- not in this version: the methods keep their checks ------------------------------------------------------

@pytest.mark.parametrize("model", ["fiction/cheap ", " fiction/cheap"])
def test_reserve_reserve_all_close_and_counts_refuse_a_padded_model_from_v1_1199(model):
    # named test_reserve_reserve_all_close_and_counts_take_a_padded_model_as_given until v1.1199 (row RL2),
    # which refuses it in each of the four (4.6 v1.1199)
    words = "model must be a str with no white space at either end, got " + repr(model)
    rl = _limiter({CHEAP: {"rpm_limit": 1}})
    assert _refused(lambda: rl.reserve(model, 10)) == words
    assert _refused(lambda: rl.reserve_all([(model, 10), (model, 10)])) == words
    assert rl.counts(CHEAP) == ZERO
    assert _refused(lambda: rl.counts(model)) == words
    rl = _limiter({CHEAP: {"rpm_limit": 5}})
    assert _refused(lambda: rl.close(model, 30)) == words
    rl.reserve(CHEAP, 10)
    assert rl.counts(CHEAP)["requests"] == 1 and rl._closed == {}


# --- the code ----------------------------------------------------------------------------------------------

def test_the_check_is_in_the_key_loop_after_v1_786s():
    source = inspect.getsource(RateLimiter.__init__)
    v786 = "if not isinstance(model, str) or not model:"
    check = "if model != model.strip():  # DESIGN 4.6 v1.1195"
    assert source.count(check) == 1 and source.count(v786) == 1
    assert source.index("for model, row in limits.items():") < source.index(v786) < source.index(check) \
        < source.index("if not isinstance(row, Mapping) or not row:")
    assert source.count('raise ValueError("a limits key must be a non-empty model ID with no white space at either '
                        'end, "\n                                 f"got {_shown(model)}")') == 1


def test_the_docstring_names_the_rule():
    doc = " ".join(RateLimiter.__doc__.split())
    assert ("From 4.6 v1.1195 a ``limits`` key with white space at either end is refused, the form 4.1 v1.1193 "
            "gives a model's ``id``.") in doc


def test_the_package_keeps_its_names_and_readme_s_package_line_stays():
    assert len(model_routing.__all__) == 93
    from test_workflow_step_route_v1_1196 import ADDED_V1_1196  # v1.1196 (row WFSTEP1): 7 lines, all stats.py
    from test_promote_exclude_v1_1197 import ADDED_V1_1197  # v1.1197 (row PROMEX1): 2 lines, all cli.py
    from test_promote_combination_v1_1198 import ADDED_V1_1198  # v1.1198 (row PROMCOMB1): 5 lines, all cli.py
    from test_rate_limiter_model_v1_1199 import ADDED_V1_1199  # v1.1199 (row RL2): 5 lines, all budget.py
    from test_stats_model_keys_v1_1200 import ADDED_V1_1200  # v1.1200 (row STATSKEY1): 12 lines, all stats.py
    from test_session_route_v1_1201 import ADDED_V1_1201  # v1.1201 (row SESS4): 5 lines, all router.py
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1196 - ADDED_V1_1197 - ADDED_V1_1198 - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_576 + ADDED_V1_1195 == 15_580  # from v1.1196 (row WFSTEP1), v1.1197 (row PROMEX1), v1.1198 (row PROMCOMB1), v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    assert (ROOT / "model_routing" / "budget.py").read_bytes().count(b"\n") - ADDED_V1_1199 == 686 + ADDED_V1_1195  # from v1.1199 (row RL2)
    assert "about 16,000 lines" in README.read_text(encoding="utf-8").split("\n")[4]
    assert budget_module.RateLimiter is RateLimiter


# --- the spec ----------------------------------------------------------------------------------------------

def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_873s_and_v1_1199_s_follows_it():
    # named test_the_block_ends_4_6_after_v1_873s until v1.1199 (row RL2), whose block follows it and ends 4.6
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - v1.873 a limiter of the caller's own (row BUDGET7, part BUDGET7a; 7 v1.873): ")
    assert lines[end].startswith("- v1.1199 a `RateLimiter` method's `model` with no white space at either end (row RL2, ")
    assert lines[end + 10] == "" and lines[end + 11].startswith("### 4.7 ")  # from v1.1199 (row RL2), its ten lines
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head].startswith("### 4.6 ")
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Taken", "  - Messages", "  - Not in this version", "  - No major version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_rate_limiter_key_v1_1195.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("the key `\"fiction/cheap\"` sent the first call to `fiction/cheap` and moved the next two to "
                  "`fiction/strong`", "`\" fiction/cheap \"`, `\"fiction/cheap \"`, `\" fiction/cheap\"` and "
                  "`\"fiction/cheap\\t\"` each sent all three to `fiction/cheap`, as the misspelled `\"fiction/chaep\"` "
                  "did", "two `.reserve(\"fiction/cheap\", 10)` calls both passed",
                  "`'fiction/cheap' would pass the rpm_limit: 1 used of 1.0 in the window`",
                  "`a limits key must be a non-empty model ID with no white space at either end, got <key>`",
                  "`a limits key must be a non-empty model ID with no white space at either end, got ' fiction/cheap '`",
                  "`a limits key must be a non-empty model ID, got <key>`",
                  "`{\" fiction/cheap \": None}` names the key, not its limits", "keeps its 93 names",
                  "a `str` subclass is taken as given", "`fiction/cheap` at 90 of 100 and `fiction/strong` at 95 of 100",
                  "`.counts(\"fiction/cheap \")` raised `no limits for model 'fiction/cheap '`", "a row of its own, RL2",
                  "a loud refusal of a value that worked is the trade this version makes"):
        assert words in text, words
    assert _calls(CHEAP) == [CHEAP, STRONG, STRONG] and _calls("fiction/chaep") == [CHEAP] * 3
    assert _refused(lambda: RateLimiter({" fiction/cheap ": {"rpm_limit": 1}})) == WORDS + "' fiction/cheap '"
    assert _refused(lambda: RateLimiter({" fiction/cheap ": None})) == WORDS + "' fiction/cheap '"
    router = v1091._router()
    assert router.stats.get("judge", CHEAP) == (90, 100) and router.stats.get("judge", STRONG) == (95, 100)
    rl = _limiter({CHEAP: {"rpm_limit": 1}})
    rl.reserve(CHEAP, 10)
    with pytest.raises(RateLimited) as excinfo:
        rl.reserve(CHEAP, 10)
    assert str(excinfo.value) == "'fiction/cheap' would pass the rpm_limit: 1 used of 1.0 in the window"


def test_the_block_says_what_its_examples_show():  # review iter-1198 should-fix 1, nits 1 and 3
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("(12.33; there each task's registry holds the same models)",
                  "a limiter holds no registry, so it cannot tell a mistyped key from one for a model of another "
                  "executor's registry",
                  "v1.786's words (the constructor's since v1.786, in model_routing/budget.py; 4.6 v1.786 says only "
                  "that it raises `ValueError`)",
                  "the README names `RateLimiter(limits, ...)` and `from_registry` and builds no limiter in any "
                  "transcript, and the package and the demo build none"):
        assert words in text, words
    assert "the README's limiters" not in text and "a model of another registry" not in text
    for name in ("routerbench", "llmrouterbench"):
        models = json.loads((ROOT / "evidence" / name / "rate-limits.json").read_text(encoding="utf-8"))["models"]
        assert models and all(type(m) is str and m == m.strip() for m in models), name
    readme = README.read_text(encoding="utf-8")
    assert "RateLimiter({" not in readme and "rate_limiter=RateLimiter" not in readme


def test_the_restated_clauses_are_marked():
    lines = _lines()
    [item] = [x for x in lines if x.startswith("  - `class RateLimiter(limits, batch_share=0.5, window_s=60.0, clock=None)`: ")]
    assert ("`limits` a mapping of model ID, a non-empty `str` (from v1.1195 with no white space at either end, "
            "v1.1195 below; " + MARK + "), to a non-empty mapping") in item
    [line] = [x for x in lines if x.startswith("  - Not in this version: a padded `RateLimiter` key, `session_route`, ")]
    assert line.endswith("nor is a `model_map` key or value (6). From 4.6 v1.1195 a padded `RateLimiter` key is "
                         "refused, naming it (" + MARK + "). From 5.2 v1.1201 a padded `session_route` is "
                         "refused, naming it (restated at v1.1201, row SESS4).")  # from v1.1201 (row SESS4)
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 3  # the two clauses and the block's Restated item


LINE = ("- v1.1195 (2027-01-01): spec, code and tests (4.6, row RL1, SCOUT iter 1090 probe). A `RateLimiter`'s `limits` "
        "key with white space at either end is refused naming it when the limiter is built, in 4.6 v1.786's words "
        "with 4.1 v1.1193's added, where it was kept as given and its model's `rpm_limit` and `tpm_limit` held no "
        "call; a key that names no registry model is still taken, and `.reserve`, `.reserve_all`, `.close` and "
        "`.counts` keep their checks.")
CLAUSE = ("v1.1195, spec, code and tests: a `RateLimiter`'s `limits` key with white space at either end is refused "
          "naming it, in v1.786's words with v1.1193's added, where it was kept as a window no registry model reserves "
          "in, so its model's `rpm_limit` and `tpm_limit` held no call (row RL1)")


def test_the_changelog_holds_v1_1195_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1195_and_the_status_line_leads_with_it until v1.1196 (row WFSTEP1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1195_and_its_clause_comes_second_in_the_status_line until v1.1199 (row RL2),
    # whose clause made v1.1195's the line's last, and
    # test_the_changelog_holds_v1_1195_and_its_clause_ends_the_status_line until v1.1200 (row STATSKEY1),
    # whose clause pushed v1.1195's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-10] == LINE
    assert line[-11].startswith("- v1.1194 (2027-01-01): ")
    assert line[-9].startswith("- v1.1196 (2027-01-01): ")  # from v1.1196 (row WFSTEP1)
    assert line[-8].startswith("- v1.1197 (2027-01-01): ")  # from v1.1197 (row PROMEX1)
    assert line[-7].startswith("- v1.1198 (2027-01-02): ")  # from v1.1198 (row PROMCOMB1)
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")  # from v1.1199 (row RL2)
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1195 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row WFSTEP1); v1.1195, " not in status and CLAUSE not in status  # from v1.1200 (row STATSKEY1), whose clause pushed v1.1195's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row IDX1)" not in status and "; v1.1190, " not in status  # from v1.1204 (row CL1)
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
