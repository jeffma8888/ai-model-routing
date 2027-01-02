"""DESIGN 4.6 v1.1199 (row RL2, 4.6 v1.1195's Not in this version item, review iter-1198 should-fix 2; 4.6 v1.786,
v1.811, v1.816 and v1.873, 4.1 v1.1193): ``RateLimiter.reserve``, ``.reserve_all``, ``.close`` and ``.counts`` refuse a
``model`` with white space at either end, naming it, in v1.786's words with v1.1195's added, where to v1.1198 they took
it as given: from v1.1195 no ``limits`` key has that form, so a padded ``model`` was admitted and counted nowhere,
closed under itself where no reservation of the model it meant reads the close, and ``.counts`` raised ``no limits for
model``. An empty or misspelled ``model`` is still taken. Committed ahead of the code (v1.1199 red commit).
"""

import inspect

import pytest

import model_routing
from model_routing import RateLimited, RateLimiter
from model_routing import budget as budget_module

import test_rate_limiter_key_v1_1195 as v1195
from test_readme import package_lines

ROOT = v1195.ROOT
DESIGN, CHANGELOG, README, END = v1195.DESIGN, v1195.CHANGELOG, v1195.README, v1195.END
CHEAP, STRONG, ZERO, Name = v1195.CHEAP, v1195.STRONG, v1195.ZERO, v1195.Name
WORDS = "model must be a str with no white space at either end, got "
OLD_WORDS = "model must be a str, got "
MARK = "restated at v1.1199, row RL2"
LEAD = "- v1.1199 a `RateLimiter` method's `model` with no white space at either end (row RL2, "
ADDED_V1_1199 = 5  # the lines v1.1199's code adds to model_routing/*.py, all in budget.py

BAD = [" fiction/cheap", "fiction/cheap ", " fiction/cheap ", "fiction/cheap\t", "\tfiction/cheap", "fiction/cheap\n",
       "\u00a0fiction/cheap", "fiction/cheap\u3000", " ", "\t", "fiction/chaep ", Name(" fiction/cheap")]
BAD_IDS = ["leading", "trailing", "both", "trailing-tab", "leading-tab", "trailing-newline", "leading-nbsp",
           "trailing-ideographic", "space-alone", "tab-alone", "misspelled-trailing", "str-subclass-leading"]
TAKEN = ["", "fiction/chaep", "fiction/ cheap", "Fiction/Cheap", "\u200bfiction/cheap", "fiction/cheap\ufeff"]
TAKEN_IDS = ["empty", "misspelled", "inner-space", "other-case", "zero-width-space", "bom"]
NOT_STR = [(5, "5"), (None, "None"), (b"fiction/cheap", "b'fiction/cheap'"), (1.5, "1.5")]


def _refused(call):
    with pytest.raises(ValueError) as excinfo:
        call()
    return str(excinfo.value)


def _limiter(rpm=1):
    return RateLimiter({CHEAP: {"rpm_limit": rpm}, STRONG: {"rpm_limit": rpm}}, clock=lambda: 0.0)


# --- each padded model refused by each method, naming it -------------------------------------------------------

@pytest.mark.parametrize("model", BAD, ids=BAD_IDS)
def test_reserve_refuses_a_padded_model_and_counts_nothing(model):
    rl = _limiter()
    for batch in (False, True):
        assert _refused(lambda: rl.reserve(model, 10, batch=batch)) == WORDS + repr(model)
    assert rl.counts(CHEAP) == ZERO and rl.counts(STRONG) == ZERO


@pytest.mark.parametrize("model", BAD, ids=BAD_IDS)
def test_reserve_all_refuses_a_padded_model_in_either_pair_and_counts_no_pair(model):
    rl = _limiter(rpm=5)
    assert _refused(lambda: rl.reserve_all([(model, 10), (CHEAP, 10)])) == WORDS + repr(model)
    assert _refused(lambda: rl.reserve_all([(CHEAP, 10), (model, 10)])) == WORDS + repr(model)
    assert _refused(lambda: rl.reserve_all(((STRONG, 1), (model, 1)), batch=True)) == WORDS + repr(model)
    assert rl.counts(CHEAP) == ZERO and rl.counts(STRONG) == ZERO


@pytest.mark.parametrize("model", BAD, ids=BAD_IDS)
def test_close_refuses_a_padded_model_and_closes_nothing(model):
    rl = _limiter(rpm=5)
    for seconds in (30, None, 0.5):
        assert _refused(lambda: rl.close(model, seconds)) == WORDS + repr(model)
    assert rl._closed == {}
    rl.reserve(CHEAP, 10)
    assert rl.counts(CHEAP)["requests"] == 1


@pytest.mark.parametrize("model", BAD, ids=BAD_IDS)
def test_counts_refuses_a_padded_model_naming_the_white_space(model):
    assert _refused(lambda: _limiter().counts(model)) == WORDS + repr(model)
    assert _refused(lambda: RateLimiter({}).counts(model)) == WORDS + repr(model)


def test_the_message_shows_the_model_as_v1_786_shows_one():
    rl = _limiter()
    assert _refused(lambda: rl.reserve("fiction/cheap ", 10)) == \
        "model must be a str with no white space at either end, got 'fiction/cheap '"
    assert _refused(lambda: rl.close("\u00a0fiction/cheap", 30)) == \
        "model must be a str with no white space at either end, got '\\xa0fiction/cheap'"
    assert _refused(lambda: rl.counts("fiction/cheap\t")) == \
        "model must be a str with no white space at either end, got 'fiction/cheap\\t'"


# --- the order of checks -------------------------------------------------------------------------------------

def test_model_is_checked_before_tokens_batch_seconds_and_the_window_lookup():
    rl = _limiter()
    pad = "fiction/cheap "
    assert _refused(lambda: rl.reserve(pad, -1)) == WORDS + repr(pad)
    assert _refused(lambda: rl.reserve(pad, True)) == WORDS + repr(pad)
    assert _refused(lambda: rl.reserve(pad, 10, batch=1)) == WORDS + repr(pad)
    assert _refused(lambda: rl.close(pad, -1)) == WORDS + repr(pad)
    assert _refused(lambda: rl.close(pad, float("nan"))) == WORDS + repr(pad)
    assert _refused(lambda: RateLimiter({CHEAP: {"rpm_limit": 1}}).counts(" fiction/strong")) == \
        WORDS + "' fiction/strong'"
    # a model in the form keeps v1.786's later checks
    assert _refused(lambda: rl.reserve(CHEAP, -1)) == "tokens must be an int >= 0, got -1"
    assert _refused(lambda: rl.reserve(CHEAP, 10, batch=1)) == "batch must be a bool, got 1"
    assert _refused(lambda: rl.close(CHEAP, -1)) == "seconds must be None or a finite number of at least 0, got -1"
    assert _refused(lambda: rl.counts("fiction/chaep")) == "no limits for model 'fiction/chaep'"
    assert rl.counts(CHEAP) == ZERO and rl._closed == {}


def test_reserve_all_checks_its_pairs_in_order_before_batch_and_any_count():
    rl = _limiter(rpm=5)
    pad = " fiction/strong"
    assert _refused(lambda: rl.reserve_all([(CHEAP, -1), (pad, 10)])) == "tokens must be an int >= 0, got -1"
    assert _refused(lambda: rl.reserve_all([(CHEAP, 10), (pad, -1)])) == WORDS + repr(pad)
    assert _refused(lambda: rl.reserve_all([(pad, 10), (5, 10)])) == WORDS + repr(pad)
    assert _refused(lambda: rl.reserve_all([(5, 10), (pad, 10)])) == OLD_WORDS + "5"
    assert _refused(lambda: rl.reserve_all([(CHEAP, 10), (pad, 10)], batch=1)) == WORDS + repr(pad)
    assert _refused(lambda: rl.reserve_all([(CHEAP, 10), (pad,)])) == \
        "each reservation must be a (model, tokens) pair, got (' fiction/strong',)"
    assert _refused(lambda: rl.reserve_all([])).startswith("reservations must be a non-empty list or tuple ")
    assert rl.counts(CHEAP) == ZERO and rl.counts(STRONG) == ZERO


# --- what the rule takes ---------------------------------------------------------------------------------------

def test_a_model_in_the_form_is_reserved_closed_and_counted_as_at_v1_1198():
    rl = _limiter()
    rl.reserve(CHEAP, 10)
    with pytest.raises(RateLimited) as excinfo:
        rl.reserve(CHEAP, 10)
    assert str(excinfo.value) == "'fiction/cheap' would pass the rpm_limit: 1 used of 1.0 in the window"
    assert rl.counts(CHEAP) == {"requests": 1, "tokens": 10, "batch_requests": 0, "batch_tokens": 0}
    rl = _limiter(rpm=5)
    rl.reserve_all([(CHEAP, 10), (STRONG, 20)])
    assert rl.counts(CHEAP)["tokens"] == 10 and rl.counts(STRONG)["tokens"] == 20
    assert rl.close(CHEAP, 30) == 30.0
    with pytest.raises(RateLimited) as excinfo:
        rl.reserve(CHEAP, 10)
    assert str(excinfo.value) == "'fiction/cheap' is closed until 30.0 on the limiter's clock"
    rl.reserve(STRONG, 10)
    assert rl.counts(STRONG)["requests"] == 2


@pytest.mark.parametrize("model", TAKEN, ids=TAKEN_IDS)
def test_an_empty_or_misspelled_model_is_taken_as_at_v1_1198(model):
    rl = _limiter()
    rl.reserve(model, 10)
    rl.reserve(model, 10)
    rl.reserve_all([(model, 10), (model, 10)])
    assert rl.counts(CHEAP) == ZERO and rl.counts(STRONG) == ZERO
    assert _refused(lambda: rl.counts(model)) == "no limits for model " + repr(model)
    assert rl.close(model, 30) == 30.0 and list(rl._closed) == [model]
    rl.reserve(CHEAP, 10)
    with pytest.raises(RateLimited) as excinfo:
        rl.reserve(model, 10)
    assert excinfo.value.limit == "closed"


def test_a_str_subclass_is_taken_as_given_and_a_padded_one_refused():
    rl = _limiter()
    rl.reserve(Name(CHEAP), 10)
    assert rl.counts(Name(CHEAP)) == rl.counts(CHEAP) == {"requests": 1, "tokens": 10, "batch_requests": 0,
                                                          "batch_tokens": 0}
    assert _refused(lambda: rl.reserve(Name(CHEAP + " "), 10)) == WORDS + "'fiction/cheap '"
    assert _refused(lambda: rl.close(Name("\t" + CHEAP), 10)) == WORDS + "'\\tfiction/cheap'"


@pytest.mark.parametrize("value,shown", NOT_STR, ids=["int", "none", "bytes", "float"])
def test_v1_786_words_for_a_model_that_is_no_str_are_kept(value, shown):
    rl = _limiter()
    assert _refused(lambda: rl.reserve(value, 10)) == OLD_WORDS + shown
    assert _refused(lambda: rl.reserve_all([(value, 10)])) == OLD_WORDS + shown
    assert _refused(lambda: rl.close(value, 10)) == OLD_WORDS + shown
    assert _refused(lambda: rl.counts(value)) == OLD_WORDS + shown


def test_an_executor_under_a_rate_limiter_routes_as_before():
    assert v1195._calls(CHEAP) == [CHEAP, STRONG, STRONG]
    assert v1195._calls("fiction/chaep") == [CHEAP, CHEAP, CHEAP]


# --- the code ----------------------------------------------------------------------------------------------------

def test_one_static_check_serves_the_four_methods():
    source = inspect.getsource(RateLimiter._checked_model)
    assert isinstance(inspect.getattr_static(RateLimiter, "_checked_model"), staticmethod)
    v786 = 'raise ValueError(f"model must be a str, got {_shown(model)}")'
    check = "if model != model.strip():  # DESIGN 4.6 v1.1199"
    assert source.count("if not isinstance(model, str):") == 1 and source.count(v786) == 1
    assert source.count(check) == 1 and source.index(v786) < source.index(check)
    assert source.count('raise ValueError(f"model must be a str with no white space at either end, got '
                        '{_shown(model)}")') == 1
    assert "RateLimiter._checked_model(model)" in inspect.getsource(RateLimiter._checked)
    for method in (RateLimiter.close, RateLimiter.counts):
        text = inspect.getsource(method)
        assert text.count("self._checked_model(model)") == 1 and "isinstance(model, str)" not in text
        body = text.split('"""')[-1] if '"""' in text else text.split("\n", 1)[1]
        assert body.lstrip("\n").startswith("        self._checked_model(model)\n")
    assert "isinstance(model, str)" not in inspect.getsource(RateLimiter._checked)
    assert inspect.getsource(budget_module).count("isinstance(model, str)") == 2  # the constructor's and this check's


def test_the_docstring_names_the_rule():
    doc = " ".join(RateLimiter.__doc__.split())
    assert ("From 4.6 v1.1199 :meth:`reserve`, :meth:`reserve_all`, :meth:`close` and :meth:`counts` refuse a "
            "``model`` with white space at either end too.") in doc
    assert doc.endswith("the form 4.1 v1.1193 gives a model's ``id``. From 4.6 v1.1199 :meth:`reserve`, "
                        ":meth:`reserve_all`, :meth:`close` and :meth:`counts` refuse a ``model`` with white space at "
                        "either end too.")


def test_the_package_keeps_its_names_and_readme_s_package_line_stays():
    assert len(model_routing.__all__) == 93
    from test_stats_model_keys_v1_1200 import ADDED_V1_1200  # v1.1200 (row STATSKEY1): 12 lines, all stats.py
    from test_session_route_v1_1201 import ADDED_V1_1201  # v1.1201 (row SESS4): 5 lines, all router.py
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_594 + ADDED_V1_1199 == 15_599  # from v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    lines = (ROOT / "model_routing" / "budget.py").read_text(encoding="utf-8").split("\n")
    assert len(lines) - 1 == 690 + ADDED_V1_1199 and max(len(x) for x in lines) <= 120
    assert "about 16,000 lines" in README.read_text(encoding="utf-8").split("\n")[4]
    assert budget_module.RateLimiter is RateLimiter


# --- the spec ----------------------------------------------------------------------------------------------------

def _no_dash(text):
    return text.isascii() and not any(d in text for d in v1195.NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1195_s_and_ends_4_6():
    lines, at, end = _block()
    start = max(i for i in range(at) if lines[i].startswith("- v1.1195 a `RateLimiter` key "))
    assert all(x.startswith("  - ") for x in lines[start + 1:at]) and at - start == 10
    assert lines[at - 1].startswith("  - Tests (tests/test_rate_limiter_key_v1_1195.py): ")
    assert lines[end] == "" and lines[end + 1].startswith("### 4.7 Promotion checks")
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head].startswith("### 4.6 Budgets")
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Messages", "  - Order of checks", "  - Taken", "  - No major version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_rate_limiter_model_v1_1199.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("two `.reserve(\"fiction/cheap \", 10)` calls both passed and counted nothing",
                  "`.reserve_all([(\"fiction/cheap \", 10), (\"fiction/cheap\", 10)])` passed and counted the second "
                  "pair alone", "`.counts(\"fiction/cheap \")` raised `no limits for model 'fiction/cheap '`",
                  "`.close(\"fiction/cheap \", 30)` returned 30.0 and left `.reserve(\"fiction/cheap\", 10)` admitted",
                  "`'fiction/cheap ' is closed until 30.0 on the limiter's clock`",
                  "`model must be a str with no white space at either end, got <model>`",
                  "`model must be a str with no white space at either end, got 'fiction/cheap '`",
                  "`model must be a str, got <model>`", "keeps its 93 names", "a `str` subclass is taken as given",
                  "`.reserve(\"fiction/cheap \", -1)`, refused on `tokens` at v1.1198, now names the model",
                  "4.6 v1.873's contract for a limiter of the caller's own is unchanged",
                  "an empty `model`, and one that names no key, such as `\"fiction/chaep\"` or `\"fiction/ cheap\"`"):
        assert words in text, words
    rl = _limiter()
    assert _refused(lambda: rl.reserve("fiction/cheap ", 10)) == WORDS + "'fiction/cheap '"
    assert _refused(lambda: rl.reserve("fiction/cheap ", -1)) == WORDS + "'fiction/cheap '"
    assert _refused(lambda: rl.reserve(5, 10)) == OLD_WORDS + "5"


def test_the_restated_clauses_are_marked():
    lines = _lines()
    rule = "(from v1.1199 with no white space at either end, v1.1199 below; " + MARK + ")"
    [res] = [x for x in lines if x.startswith("  - `.reserve(model, tokens, *, batch=False) -> None`: ")]
    assert "`.reserve(model, tokens, *, batch=False) -> None`: `model` a `str` " + rule + ", `tokens` an `int`" in res
    [cnt] = [x for x in lines if x.startswith("  - `.counts(model) -> dict`: ")]
    assert cnt.endswith("a model `limits` lacks raises `ValueError` (from v1.1199 so does a `model` with white space "
                        "at either end, checked before the lookup, v1.1199 below; " + MARK + ").")
    [cls] = [x for x in lines if x.startswith("  - v1.811 a close (row BUDGET3, part BUDGET3b): ")]
    assert "`.close(model, seconds=None) -> float`: `model` a `str` " + rule + ", and `seconds` None" in cls
    [nit] = [x for x in lines if x.startswith("  - Not in this version: `.reserve`, `.reserve_all`, `.close` and "
                                              "`.counts` keep their checks of `model` ")]
    assert nit.endswith("; a row of its own, RL2 (to v1.1198; from 4.6 v1.1199 each of the four refuses such a "
                        "`model`, naming it; " + MARK + ").")
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 5  # the four clauses and the block's Restated item


LINE = ("- v1.1199 (2027-01-02): spec, code and tests (4.6, row RL2, review iter-1198 should-fix 2). "
        "`RateLimiter.reserve`, `.reserve_all`, `.close` and `.counts` refuse a `model` with white space at either "
        "end, naming it, in 4.6 v1.786's words with v1.1195's added, where they took it as given: a reservation passed "
        "and counted nowhere, a close held no model in the form and `.counts` raised `no limits for model`; an empty "
        "or misspelled `model` is still taken.")
CLAUSE = ("v1.1199, spec, code and tests: `RateLimiter.reserve`, `.reserve_all`, `.close` and `.counts` refuse a "
          "`model` with white space at either end, naming it, in v1.786's words with v1.1195's added, where they took "
          "it as given, so a reservation passed and counted nowhere, a close held no model in the form and `.counts` "
          "found no window (row RL2)")


def test_the_changelog_holds_v1_1199_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1199_and_the_status_line_leads_with_it until v1.1200 (row STATSKEY1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1199_and_its_clause_comes_second_in_the_status_line until v1.1203 (row CAL2),
    # whose clause made v1.1199's the line's last, and
    # test_the_changelog_holds_v1_1199_and_its_clause_ends_the_status_line until v1.1204 (row CL1),
    # whose clause pushed v1.1199's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-6] == LINE
    assert line[-7].startswith("- v1.1198 (2027-01-02): ")
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1199 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row STATSKEY1); v1.1199, " not in status and CLAUSE not in status  # from v1.1204 (row CL1), whose clause pushed v1.1199's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row EXCL2)" not in status and "; v1.1194, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
