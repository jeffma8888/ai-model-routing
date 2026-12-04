"""DESIGN 4.6 v1.790 (row T83, review iter-681 should-fix 1 to 3, nits 1 and 2): `RateLimiter.from_registry`
compares the limits of every model of a `base_id`, one that states neither included, so a sibling with no limit
beside one with a limit raises, and DESIGN 4.1 v1.789 states its variant and fine-tune windows as assumptions."""

import dataclasses
import re
from pathlib import Path

import pytest

from model_routing import Model, RateLimited, RateLimiter, Registry, Variant

ROOT = Path(__file__).resolve().parents[1]


class Clock:
    def __init__(self, now=0.0):
        self.now = now

    def __call__(self):
        return self.now


def _variants(first, second):
    base = Model("v/a", "v", 1.0, 2.0, 100_000)
    one = dataclasses.replace(base, id="v/a@one", variant=Variant("one"), **first)
    two = dataclasses.replace(base, id="v/a@two", variant=Variant("two"), **second)
    return one, two


def test_a_sibling_that_states_no_limit_beside_one_that_does_raises():
    one, two = _variants({"rpm_limit": 2}, {})
    with pytest.raises(ValueError) as info:
        RateLimiter.from_registry(Registry([one, two]))
    assert str(info.value) == ("'v/a@one' and 'v/a@two' count in the one window of 'v/a' but state different "
                               "limits, {'rpm_limit': 2} and {}")


def test_the_registry_s_order_gives_which_model_is_first():
    one, two = _variants({"rpm_limit": 2}, {})
    with pytest.raises(ValueError) as info:
        RateLimiter.from_registry(Registry([two, one]))
    assert str(info.value) == ("'v/a@two' and 'v/a@one' count in the one window of 'v/a' but state different "
                               "limits, {} and {'rpm_limit': 2}")


def test_a_third_sibling_with_no_limit_raises_naming_the_first():
    one, two = _variants({"tpm_limit": 50}, {"tpm_limit": 50})
    three = dataclasses.replace(one, id="v/a@three", variant=Variant("three"), tpm_limit=None)
    with pytest.raises(ValueError, match=r"^'v/a@one' and 'v/a@three' count in the one window of 'v/a' but state "
                                         r"different limits, \{'tpm_limit': 50\} and \{\}$"):
        RateLimiter.from_registry(Registry([one, two, three]))


def test_siblings_that_all_state_neither_have_no_window():
    one, two = _variants({}, {})
    rl = RateLimiter.from_registry(Registry([one, two]), clock=Clock())
    for model in ("v/a@one", "v/a@two", "v/a"):
        for _ in range(3):
            rl.reserve(model, 10 ** 9, batch=True)
        with pytest.raises(ValueError, match=f"^no limits for model '{re.escape(model)}'$"):
            rl.counts(model)


def test_a_base_and_its_variant_that_state_neither_have_no_window():
    base = Model("v/a", "v", 1.0, 2.0, 100_000)
    high = dataclasses.replace(base, id="v/a@high", variant=Variant("high"))
    rl = RateLimiter.from_registry(Registry([base, high]), clock=Clock())
    rl.reserve("v/a@high", 10 ** 9)
    with pytest.raises(ValueError, match="^no limits for model 'v/a@high'$"):
        rl.counts("v/a@high")


def test_a_fine_tune_with_no_limit_has_a_window_of_its_own_apart_from_its_base():
    base = Model("v/a", "v", 1.0, 2.0, 100_000, rpm_limit=1)
    tuned = Model("v/ft", "v", 1.0, 2.0, 100_000, base_model="v/a")
    rl = RateLimiter.from_registry(Registry([base, tuned]), clock=Clock())
    rl.reserve("v/a", 0)
    with pytest.raises(RateLimited):
        rl.reserve("v/a", 0)
    rl.reserve("v/ft", 0)
    rl.reserve("v/ft", 0)  # its own `base_id`, stating neither: admitted and counted nowhere
    assert rl.counts("v/a")["requests"] == 1


def test_siblings_with_the_same_limits_still_share_one_window():
    one, two = _variants({"rpm_limit": 2, "tpm_limit": 100}, {"rpm_limit": 2, "tpm_limit": 100})
    rl = RateLimiter.from_registry(Registry([one, two]), clock=Clock())
    rl.reserve("v/a@one", 40)
    rl.reserve("v/a@two", 40)
    assert rl.counts("v/a@one") == rl.counts("v/a@two") == {
        "requests": 2, "tokens": 80, "batch_requests": 0, "batch_tokens": 0}


# --- docs -------------------------------------------------------------------------------------------

def _design():
    return (ROOT / "DESIGN.md").read_text(encoding="utf-8")


def test_design_4_6_states_v1_790_before_v1_791():
    # named test_design_4_6_states_v1_790_last until v1.791 (row T84), whose sub-bullet follows it and ends 4.6
    design = _design()
    four6 = design[design.index("### 4.6 "):design.index("### 4.7 ")]
    head = ("  - v1.790 a model of a `base_id` that states no limit (row T83, review iter-681 should-fix 1 to 3, "
            "nits 1 and 2; 4.1 v1.789): ")
    lines = four6.split("\n")
    [sub] = [x for x in lines if x.startswith(head)]
    assert lines[lines.index(sub) + 1].startswith("  - v1.791 wordings (row T84, ")
    for said in ("a model that states neither included, its limits then `{}`",
                 "`'v/a@one' and 'v/a@two' count in the one window of 'v/a' but state different limits, "
                 "{'rpm_limit': 2} and {}`",
                 "At v1.789 a model that states neither was skipped before the comparison",
                 "Models of one `base_id` that all state neither still have no window",
                 "a fine-tune, its own `base_id`, never shares a window with its base",
                 "No route, decision, record, README transcript or evidence file changes."):
        assert sub.count(said) == 1, said
    assert four6.count("one that states neither beside one that states either included (v1.790, below)") == 1
    assert four6.count("since the library assumes that its provider counts both as one model's calls (4.1 v1.789)") == 1
    assert "since its provider counts both as one model's calls" not in four6


def test_design_4_1_v1_789_states_what_reads_the_limits_and_its_assumptions():
    design = _design()
    four1 = design[design.index("### 4.1 "):design.index("### 4.2 ")]
    [b41] = [x for x in four1.split("\n") if x.startswith("- v1.789 rate limits (row BUDGET2b; 4.6 v1.789): ")]
    for said in ("Beside that check, the variant check below and the dataclass's `==`, `repr` and `asdict`, only "
                 "`RateLimiter.from_registry` (4.6 v1.789) reads them (restated at v1.790, row T83): routing,",
                 "since the library assumes that its provider counts the variant's calls as its base model's (v1.790: "
                 "a route that its provider limits apart from its base is written as a row of its own, under an `id` "
                 "of its own whose `aliases` give its provider's ID for the call (v1.791, row T84), not as a variant)",
                 "the library assuming that its provider limits a fine-tune as a model of its own (v1.790: a fine-tune "
                 "that its provider counts in its base model's window cannot be stated in this version)"):
        assert b41.count(said) == 1, said
    for gone in ("Only `RateLimiter.from_registry`", "since its provider counts the variant's calls",
                 "a fine-tune being a model of its own at its provider"):
        assert gone not in b41, gone
    assert len(b41.encode("utf-8")) <= 6_000


def test_the_code_s_words_follow_the_spec():
    registry = (ROOT / "model_routing" / "registry.py").read_text(encoding="utf-8")
    budget = (ROOT / "model_routing" / "budget.py").read_text(encoding="utf-8")
    assert "read only by ``RateLimiter.from_registry``" not in registry
    assert registry.count("beside the checks of ``Model`` and ``Registry``, only by ``RateLimiter.from_registry``") == 1
    assert registry.count("DESIGN 4.1 v1.789: the library assumes its provider counts a variant's calls") == 1
    assert "since its provider counts both" not in budget
    assert budget.count("as the library assumes its provider counts both as one model's calls") == 1


def test_the_status_line_holds_v1_790_second_and_the_changelog_its_line():
    # named test_the_status_line_and_changelog_lead_with_v1_790 until v1.791 (row T84), whose clause leads the line
    status = _design().splitlines()[2]
    assert status.count("(row T84); v1.790, spec, code and tests: `RateLimiter.from_registry` "
                        "refuses a model that states no limit beside one of its `base_id` that states one, ") == 1
    # from v1.794 (row BUDGET2c2a) the clause is the oldest kept, so it ends the line and v1.789's has left it
    assert status.endswith("as what the library assumes (row T83); earlier versions are in CHANGELOG.md)")
    assert "; v1.789, " not in status
    assert len(status.encode("utf-8")) <= 6_000
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    [line] = [x for x in changelog if x.startswith("- v1.790 (")]
    assert line.startswith("- v1.790 (2026-12-03): spec, code and tests (4.1, 4.6, row T83). ")
    assert line.endswith("No route, decision, record, README transcript or evidence file changes.")
    assert len(line.encode("utf-8")) <= 600
    for text in (status, line):
        assert text.isascii() and "\u2014" not in text and "\u2013" not in text
