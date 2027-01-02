"""DESIGN 5.2 v1.1201 (row SESS4, SCOUT iter 1120 probe; 5.2 v1.695, v1.700 and v1.702, 4.1 v1.1193, 10 v1.703):
`select` refuses a `session_route` with white space at either end, naming it, in v1.695's words with the rule's added,
right after v1.695's check of the route, where to v1.1200 it took it as given: such a route equalled no candidate's
`model_id`, so with `session_warm` True the route the session warmed was priced cold while the decision said
`session_pricing` `"warm"`. A route that names no candidate, or holds white space inside, is still allowed. The fixture
is tests/test_session_cache.py's two models, each measured at an 11,001-token context a call, all but 1,000 of it
cached, so the warm route stays first. Committed ahead of the code (v1.1201 red commit).
"""

import inspect
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

import pytest

import model_routing
from model_routing import Router
from model_routing import router as router_module
from model_routing.cli import main

from test_readme import package_lines
from test_session_cache import OUT, REGISTRY, TASK, WARM, CHEAP, _stats
from test_session_executor import MESSAGES, Run

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
END = "; earlier versions are in CHANGELOG.md)"
NO_DASH = ("\u2013", "\u2014")
WORDS = "session_route must be None or a non-empty str with no white space at either end, got "
OLD_WORDS = "session_route must be None or a non-empty str, got "
MARK = "restated at v1.1201, row SESS4"
LEAD = "- v1.1201 a `session_route` with no white space at either end (row SESS4, "
ADDED_V1_1201 = 5  # the lines v1.1201's code adds to model_routing/*.py, all in router.py
CONTEXT = 11_001
# the probe's prices a call at v1.1200 (list_cost, USD): the warm route warm and cold, the cheap route cold
WARM_PRICE = (CONTEXT - (CONTEXT - 1_000)) * 3.0 / 1e6 + (CONTEXT - 1_000) * 0.3 / 1e6 + OUT * 15.0 / 1e6
WARM_COLD = CONTEXT * 3.0 / 1e6 + OUT * 15.0 / 1e6
CHEAP_COLD = CONTEXT * 1.0 / 1e6 + OUT * 5.0 / 1e6

PROBE = [" " + WARM, WARM + " ", WARM + "\t", "\n" + WARM, " "]
BAD = PROBE + [" " + WARM + " ", "\t" + WARM, WARM + "\n", "\u00a0" + WARM, WARM + "\u3000", "\t", " fiction/nope",
               " " + CHEAP]
BAD_IDS = ["leading", "trailing", "trailing-tab", "leading-newline", "space-alone", "both", "leading-tab",
           "trailing-newline", "leading-nbsp", "trailing-ideographic", "tab-alone", "unknown-leading", "cheap-leading"]
TAKEN = ["fiction/ warm", "Fiction/Warm", "fiction/nope", "\u200b" + WARM, WARM + "\u200b"]
TAKEN_IDS = ["inner-space", "other-case", "unknown", "zero-width-space-leading", "zero-width-space-trailing"]


def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _refused(call):
    with pytest.raises(ValueError) as info:
        call()
    return str(info.value)


def _router():
    return Router(REGISTRY, {TASK.name: TASK}, _stats(CONTEXT))


def _prices(decision):
    return {c.model_id: c.list_cost for c in decision.candidates}


# --- select ----------------------------------------------------------------------------------------------------------

def test_the_probes_unpadded_route_stays_warm_at_its_warm_price():
    decision = _router().select("t", session_route=WARM, session_warm=True)
    assert (decision.primary, decision.fallbacks) == (WARM, (CHEAP,))
    assert (decision.pick_reason, decision.session_pricing) == ("stay_warm", "warm")
    prices = _prices(decision)
    assert prices[WARM] == pytest.approx(WARM_PRICE, rel=1e-12) and round(prices[WARM], 8) == 0.0135003
    assert prices[CHEAP] == pytest.approx(CHEAP_COLD, rel=1e-12) and round(prices[CHEAP], 8) == 0.013501


def test_an_unknown_route_still_prices_every_route_cold_as_a_padded_one_did():
    decision = _router().select("t", session_route="fiction/nope", session_warm=True)
    assert (decision.primary, decision.pick_reason, decision.session_pricing) == (CHEAP, None, "warm")
    prices = _prices(decision)
    assert prices[WARM] == pytest.approx(WARM_COLD, rel=1e-12) and round(prices[WARM], 8) == 0.040503
    assert prices[CHEAP] == pytest.approx(CHEAP_COLD, rel=1e-12)


@pytest.mark.parametrize("warm", [True, False])
@pytest.mark.parametrize("route", BAD, ids=BAD_IDS)
def test_a_padded_session_route_is_refused_naming_it(route, warm):
    assert _refused(lambda: _router().select("t", session_route=route, session_warm=warm)) == WORDS + repr(route)


@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
@pytest.mark.parametrize("route", PROBE, ids=BAD_IDS[:5])
def test_each_probe_route_is_refused_in_both_flavors(route, flavor):
    assert _refused(lambda: _router().select("t", flavor=flavor, session_route=route, session_warm=True)) == \
        WORDS + repr(route)


@pytest.mark.parametrize("route", TAKEN, ids=TAKEN_IDS)
def test_a_route_the_rule_allows_is_taken_and_is_a_switch(route):
    decision = _router().select("t", session_route=route, session_warm=True)
    assert (decision.primary, decision.pick_reason, decision.session_pricing) == (CHEAP, None, "warm")
    assert _prices(decision)[WARM] == pytest.approx(WARM_COLD, rel=1e-12)


def test_v1_695s_words_are_kept_for_a_route_that_is_no_str_or_is_empty():
    for route in ("", 5, b" fiction/warm", ["fiction/warm"]):
        assert _refused(lambda: _router().select("t", session_route=route)) == OLD_WORDS + repr(route)


def test_a_pinned_call_with_a_padded_session_route_is_refused():
    assert _refused(lambda: _router().select("t", pin_route=WARM, session_route=" " + WARM, session_warm=True)) == \
        WORDS + "' fiction/warm'"
    decision = _router().select("t", pin_route=WARM, session_route=WARM, session_warm=True)
    assert (decision.primary, decision.basis, decision.session_pricing) == (WARM, "pinned", "warm")
    assert _prices(decision)[WARM] == pytest.approx(WARM_PRICE, rel=1e-12)


def test_the_check_runs_right_after_the_routes_own_check():
    route = " " + WARM
    router = _router()
    # before session_warm's check and the warm-needs-a-route check
    assert _refused(lambda: router.select("t", session_route=route, session_warm=5)) == WORDS + repr(route)
    # before live's check and the task lookup
    assert _refused(lambda: router.select("t", session_route=route, live=5)) == WORDS + repr(route)
    assert _refused(lambda: router.select("nope", session_route=route)) == WORDS + repr(route)
    # after the pin's check and every check before it
    assert _refused(lambda: router.select("t", session_route=route, pin_route="")) == \
        "pin_route must be None or a non-empty string, got ''"
    assert _refused(lambda: router.select("t", session_route=route, allow_below_bar=5)) == \
        "allow_below_bar must be a bool, got 5"
    assert _refused(lambda: router.select("t", session_route=route, policy=5)) == "policy must be None or a Policy, got int"
    assert _refused(lambda: router.select("t", flavor="x", session_route=route)).startswith("unknown flavor 'x'")
    assert _refused(lambda: router.select("t", prompt_tokens=-1, session_route=route)) == \
        "prompt_tokens must be an integer >= 0, got -1"


def test_a_str_subclass_is_read_by_its_own_strip():
    class Kept(str):
        def strip(self, chars=None):
            return self

    class Plain(str):
        pass

    decision = _router().select("t", session_route=Kept(" " + WARM), session_warm=True)
    assert (decision.primary, decision.session_pricing) == (CHEAP, "warm")
    assert _refused(lambda: _router().select("t", session_route=Plain(" " + WARM))) == WORDS + "' fiction/warm'"
    decision = _router().select("t", session_route=Plain(WARM), session_warm=True)
    assert (decision.primary, decision.pick_reason) == (WARM, "stay_warm")


def test_the_executors_session_route_is_a_registry_id_in_the_form():
    run = Run()
    first = run.warm_up()
    assert first.model == WARM
    run.clock.t = 10.0
    result = run.ex.call("t", MESSAGES, session_id="s")
    [kw] = run.selects[-1:]
    assert kw == {"session_route": WARM, "session_warm": True} and kw["session_route"] == kw["session_route"].strip()
    assert (result.model, result.decision.session_pricing, result.decision.pick_reason) == (WARM, "warm", "stay_warm")


# --- the command line ------------------------------------------------------------------------------------------------

def _files(tmp_path):
    models = [dict(asdict(model), source="https://example.org/prices") for model in REGISTRY.models]
    registry = tmp_path / "models.json"
    registry.write_text(json.dumps({"version": "1", "as_of": "2026-01-01", "currency": "USD", "models": models}),
                        encoding="utf-8")
    tasks = tmp_path / "tasks.json"
    tasks.write_text(json.dumps({"tasks": [asdict(TASK)]}), encoding="utf-8")
    stats_path = tmp_path / "stats.json"
    _stats(CONTEXT).save(stats_path)
    return ["--registry", str(registry), "--tasks", str(tasks), "--stats", str(stats_path),
            "--priors", str(tmp_path / "no-priors.json")]


@pytest.mark.parametrize("warm", [["--session-warm"], []])
@pytest.mark.parametrize("route", PROBE, ids=BAD_IDS[:5])  # every probe route (review iter-1205 nit 2)
def test_select_refuses_a_padded_session_route_on_one_error_line(tmp_path, capsys, route, warm):
    code = main(["select", "t", "--session-route", route, *warm] + _files(tmp_path), today=date(2026, 1, 1))
    captured = capsys.readouterr()
    assert (code, captured.out) == (2, "")
    assert captured.err == "error: " + WORDS + repr(route) + "\n"


def test_a_padded_route_beside_a_missing_registry_gives_the_files_error(tmp_path, capsys):
    # review iter-1205 should-fix 3: select refuses the route after the files are read (DESIGN 5.2 v1.1201)
    paths = _files(tmp_path)
    assert paths[0] == "--registry"
    paths[1] = str(tmp_path / "nope.json")
    argv = ["select", "t", "--session-route", " " + WARM, "--session-warm"] + paths
    code = main(argv, today=date(2026, 1, 1))
    captured = capsys.readouterr()
    assert (code, captured.out) == (2, "")
    assert captured.err.startswith("error: ") and captured.err.count("\n") == 1
    assert "nope.json" in captured.err and "session_route" not in captured.err


def test_select_keeps_a_route_in_the_form_warm(tmp_path, capsys):
    code = main(["select", "t", "--session-route", WARM, "--session-warm"] + _files(tmp_path), today=date(2026, 1, 1))
    captured = capsys.readouterr()
    assert (code, captured.err) == (0, "")
    lines = captured.out.split("\n")
    assert lines[2] == "primary:   fiction/warm"
    assert "session:   fiction/warm, warm" in lines and "pick:      stay_warm" in lines


# --- the code --------------------------------------------------------------------------------------------------------

def test_the_code_checks_the_route_after_its_own_check():
    source = inspect.getsource(router_module._check_session)
    check = "if session_route is not None and session_route != session_route.strip():  # DESIGN 5.2 v1.1201"
    assert source.count(check) == 1
    assert source.index('raise ValueError(f"session_route must be None or a non-empty str, got ') < source.index(check)
    assert source.index(check) < source.index("if not isinstance(session_warm, bool):")
    assert inspect.getsource(Router.select).count("_check_session(session_route, session_warm)  # DESIGN 5.2 v1.695") == 1


def test_the_docstrings_name_the_rule():
    doc = " ".join(router_module._check_session.__doc__.split())
    assert doc.endswith("From v1.1201 a route with white space at either end is refused right after the route's own "
                        "check, since no model's ID has any (DESIGN 5.2 v1.1201).")
    doc = " ".join(Router.select.__doc__.split())
    assert ("a ``session_route`` that is a routed cascade's or a procedure's ``id`` or has white space at either end "
            "(5.2 v1.1201), a ``live`` that is not a bool") in doc


def test_the_package_keeps_its_names_and_readme_s_package_line_stays():
    assert len(model_routing.__all__) == 93
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_611 + ADDED_V1_1201 == 15_616  # from v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    lines = (ROOT / "model_routing" / "router.py").read_text(encoding="utf-8").split("\n")
    assert len(lines) - 1 == 1502 + ADDED_V1_1201
    assert all(len(x) <= 120 for x in lines if "v1.1201" in x)
    assert "about 16,000 lines" in README.read_text(encoding="utf-8").split("\n")[4]


# --- the spec --------------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    [at] = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1194_s_and_ends_5_2():
    lines, at, end = _block()
    start = max(i for i in range(at) if lines[i].startswith("- v1.1194 an `exclude_models` item with no white space "))
    assert all(x.startswith("  - ") for x in lines[start + 1:at]) and at - start == 11
    assert lines[at - 1].startswith("  - Tests (tests/test_exclude_padded_v1_1194.py): ")
    assert lines[end] == "### 5.3 Choosing"
    head = max(i for i in range(at) if lines[i].startswith("### "))
    assert lines[head].startswith("### 5.2 ")
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Message and order", "  - Entry points", "  - No major version", "  - Unchanged",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_session_route_v1_1201.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x.replace("`None or a non-empty `str``", "")


def test_the_block_states_the_probe_and_the_words_the_code_gives():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for words in ("gave primary `fiction/warm`, `pick_reason` `stay_warm`, `fiction/warm`'s `list_cost` 0.0135003 and "
                  "`fiction/cheap`'s 0.013501",
                  "each gave primary `fiction/cheap`, no `pick_reason`, `session_pricing` `\"warm\"` and `fiction/warm` "
                  "at its cold 0.040503, as `\"fiction/nope\"` did",
                  "`session_route must be None or a non-empty str with no white space at either end, got <route repr>`",
                  "names the route, where v1.1200 named `session_warm`",
                  "a `str` subclass is read by its own `strip`", "keeps its 93 names",
                  "one `error:` line naming `session_route`, exit 2 and nothing on stdout, after the files are read",
                  "so no executor call meets the refusal",
                  "and 10 v1.703's Order of checks item a last sentence saying such a ROUTE is refused by "
                  "`select` after the files are read, each sentence marked (" + MARK + ")."):
        assert words in text, words
    assert _refused(lambda: _router().select("t", session_route=" " + WARM)) == WORDS + "' fiction/warm'"


RESTATED = [
    ("- v1.695 a session's warm cache (row CACHE3a, the first part of row CACHE3): ", "`session_route=None`, the route "
     "a session's previous call ran on, None or a non-empty `str` (from v1.1201 with no white space at either end, "
     "v1.1201 below; " + MARK + "), and "),
    ("  - Not in this version: a padded `RateLimiter` key, `session_route`, ", "From 5.2 v1.1201 a padded "
     "`session_route` is refused, naming it (" + MARK + ")."),
    ("  - Order of checks, each failing one exiting 2 with nothing on stdout: an empty ROUTE", "From 5.2 v1.1201 "
     "a ROUTE with white space at either end is refused by `select`, after the files are read, on one `error:` "
     "line naming `session_route` (" + MARK + ")."),  # review iter-1205 should-fix 1
]


@pytest.mark.parametrize("prefix,words", RESTATED, ids=["v1_695", "v1_1193_not_in_this_version",
                                                         "v1_703_order_of_checks"])
def test_each_restated_item_is_marked(prefix, words):
    [line] = [x for x in _lines() if x.startswith(prefix)]
    assert line.count(words) == 1 and line.count(MARK) == 1


def test_the_v1_1193_item_ends_with_v1_1201s_sentence():
    [line] = [x for x in _lines() if x.startswith(RESTATED[1][0])]
    assert line.endswith("From 4.6 v1.1195 a padded `RateLimiter` key is refused, naming it (restated at v1.1195, row "
                         "RL1). From 5.2 v1.1201 a padded `session_route` is refused, naming it (" + MARK + ").")


def test_the_v1_703_item_ends_with_v1_1201s_sentence():
    [line] = [x for x in _lines() if x.startswith(RESTATED[2][0])]
    assert line.endswith("only the route a session's last call ran on can be warm`. " + RESTATED[2][1])


# named test_the_mark_appears_four_times until row SESS4 (at v1.1201, review iter-1205 should-fix 1)
def test_the_mark_appears_five_times():
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 5  # the three items and twice in the block's Restated item


LINE = ("- v1.1201 (2027-01-02): spec, code and tests (5.2, row SESS4, SCOUT iter 1120 probe). `select` refuses a "
        "`session_route` with white space at either end, naming it, in 5.2 v1.695's words with the rule's added, right "
        "after v1.695's check of the route, where it took it as given and priced the route the session warmed cold "
        "while the decision said `session_pricing` `\"warm\"`; a route that names no candidate is still allowed, and "
        "`select --session-route` refuses such a ROUTE through `select`, exit 2.")
CLAUSE = ("v1.1201, spec, code and tests: `select` refuses a `session_route` with white space at either end, naming it, "
          "in v1.695's words with the rule's added, where it took it as given, so the route the session warmed was "
          "priced cold while the decision said `session_pricing` `\"warm\"` (row SESS4)")


def test_the_changelog_holds_v1_1201_and_its_clause_comes_second_in_the_status_line():
    # named test_the_changelog_ends_with_v1_1201_and_the_status_line_leads_with_it until v1.1202 (row REG4),
    # whose line follows it and whose clause leads
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-4] == LINE
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1201 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert status.count("(row REG4); " + CLAUSE + "; v1.1200, spec, code and tests: ") == 1  # from v1.1202 (row REG4)
    assert status.endswith("(row STATSKEY1)" + END) and "(row WFSTEP1)" not in status and "; v1.1196, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
