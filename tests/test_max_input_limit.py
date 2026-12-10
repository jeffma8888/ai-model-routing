"""DESIGN 9 v1.784 (row DOC64): the max input the fit rule does not hold.

As v1.784 states it (review iter-702 nit 4): the pages of the ten bundled OpenAI rows, read again on 2026-12-03,
each list a 1,050,000-token window and 128,000 max output tokens; the ``openai/gpt-6.2-sol`` and
``openai/gpt-6.2-astra`` pages also list 922,000 max input tokens,
and the other eight give no max-input figure. Every row records the window as ``context_window`` and no row has a
max-input field, while DESIGN 5.2 rule 5 refuses a model only when ``context_window`` is below input plus expected
output. Hand values: 1,000,000 + 10,000 = 1,010,000, not above 1,050,000, so a call of 1,000,000 input tokens fits both
rows although their pages cap input at 922,000 (the stated limit); 1,040,001 + 10,000 = 1,050,001, above the window, so
that call is ``context_too_small`` on all ten rows; 922,001 + 127,999 = 1,050,000, equal to the window, so it fits.

From v1.805 (row FIT2) the limit is held: the two rows state ``max_input_tokens`` 922000, so a call of more than
922,000 input tokens is ``context_too_small`` on them and fits the other eight; the four rule tests below say so,
and the DESIGN 9 v1.784 tests still read that bullet, which states the limit as it was.
"""
import json
from pathlib import Path

import pytest

from model_routing import DATA_DIR, NoModelClearsBar, Registry, Router, Stats, Task

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CAPPED = ["openai/gpt-6.2-sol", "openai/gpt-6.2-astra"]
UNSTATED = ["openai/gpt-6.1-sol", "openai/gpt-6-sol", "openai/gpt-6-astra", "openai/gpt-6-luna",
            "openai/gpt-5.6-terra", "openai/gpt-5.6-sol", "openai/gpt-5.6-luna", "openai/gpt-6.1-terra"]
OPEN = "- v1.784 the max input the fit rule does not hold (row DOC64, "


def _rows():
    return json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))["models"]


def _bullet(start):
    nine = DESIGN.read_text(encoding="utf-8").split("\n## 9. ", 1)[1].split("\n## 10. ", 1)[0]
    [line] = [x for x in nine.split("\n") if x.startswith(start)]
    return nine, line


def _reasons(input_tokens, output_tokens, flavor, **kwargs):
    task = Task("t", 0.8, expected_input_tokens=input_tokens, expected_output_tokens=output_tokens)
    router = Router(Registry.load(DATA_DIR / "models.json"), {"t": task}, Stats())
    try:
        candidates = router.select("t", flavor, **kwargs).candidates
    except NoModelClearsBar as refused:  # no stats, so every fitting row is insufficient_samples
        candidates = refused.candidates
    return {c.model_id: c.reason for c in candidates}


def test_the_ten_openai_rows_record_the_window_and_only_the_two_state_a_max_input():
    # named test_the_ten_openai_rows_record_the_window_and_no_max_input_field until v1.805 (row FIT2)
    rows = [r for r in _rows() if r["id"].startswith("openai/")]
    assert sorted(r["id"] for r in rows) == sorted(CAPPED + UNSTATED)
    for row in rows:
        assert row["context_window"] == 1050000, row["id"]
        keys = [key for key in row if "max" in key or "input_limit" in key]
        assert keys == (["max_input_tokens"] if row["id"] in CAPPED else []), row["id"]
        assert row.get("max_input_tokens") == (922000 if row["id"] in CAPPED else None), row["id"]


@pytest.mark.parametrize("flavor", ["cost_blind", "cost_effective"])
def test_a_call_over_the_pages_max_input_fits_only_the_eight_uncapped_rows(flavor):
    # named test_a_call_over_the_pages_max_input_still_fits_both_capped_rows until v1.805 (row FIT2)
    reasons = _reasons(1_000_000, 10_000, flavor)
    for model_id in UNSTATED:
        assert reasons[model_id] == "insufficient_samples", model_id  # rule 5 passes: 1,010,000 <= 1,050,000
    for model_id in CAPPED:
        assert reasons[model_id] == "context_too_small", model_id  # 922,000 < 1,000,000 (5.2 v1.805)


@pytest.mark.parametrize("flavor", ["cost_blind", "cost_effective"])
def test_the_window_alone_bounds_input_plus_output(flavor):
    over = _reasons(1_040_001, 10_000, flavor)
    assert all(over[m] == "context_too_small" for m in CAPPED + UNSTATED)  # 1,050,001 > 1,050,000
    at = _reasons(922_001, 127_999, flavor)
    assert all(at[m] == "insufficient_samples" for m in UNSTATED)  # 1,050,000 is not below the window
    assert all(at[m] == "context_too_small" for m in CAPPED)  # from v1.805 (row FIT2): 922,001 > 922,000


def test_prompt_tokens_read_the_same_way_and_exclude_models_leaves_the_two_rows_out():
    reasons = _reasons(3000, 150, "cost_effective", prompt_tokens=1_000_000)
    assert [reasons[m] for m in CAPPED] == ["context_too_small"] * 2  # from v1.805 (row FIT2)
    assert all(reasons[m] == "insufficient_samples" for m in UNSTATED)
    reasons = _reasons(3000, 150, "cost_effective", prompt_tokens=1_000_000, exclude_models=CAPPED)
    assert [reasons[m] for m in CAPPED] == ["excluded_model"] * 2
    assert all(reasons[m] == "insufficient_samples" for m in UNSTATED)


def test_design_9_states_the_limit_right_after_v1_783():
    nine, line = _bullet(OPEN)
    assert nine.index("- v1.783 the `openai/gpt-6.2-astra` and `openai/gpt-6.1-terra` rows ") < nine.index(OPEN)
    assert nine.index(OPEN) < nine.index("- `model_routing/data/priors.json`: ")
    lines = nine.split("\n")
    assert lines[lines.index(line) - 1].startswith("- v1.783 the `openai/gpt-6.2-astra` ")
    for words in ("read again on 2026-12-03 at 14:51 PST", "`1,050,000 context window` and `128,000 max output tokens`",
                  "also list `922,000 max input tokens`, those of `openai/gpt-6.2-sol` and `openai/gpt-6.2-astra`",
                  "give no max-input figure", "`context_window` 1050000", "no row carries a max-input field",
                  "such as 1,000,000 in and 10,000 out, fits both rows although their pages cap input at 922,000: a "
                  "stated limit", "leaves the two rows out with `exclude_models` (5.2)",
                  "what v1.783 says for the Astra page alone",
                  "`Cache writes` at $2.50 (`openai/gpt-6.2-sol`), $10.00 (`openai/gpt-6.2-astra`) and $1.25 "
                  "(`openai/gpt-6.1-terra`)",
                  "`Ultrafast costs 3 times the Standard rate through February 28, 2027, and 6 times the Standard rate "
                  "starting March 1, 2027 (Pacific time).`",
                  # `prices a cache write (v1.587), a Fast call` until v1.807 (row CACHE6b, 9 v1.807)
                  "no packaged row priced a cache write until v1.807 (below), and none prices a Fast call or an "
                  "Ultrafast one",
                  "Tests: tests/test_max_input_limit.py."):
        assert line.count(words) == 1, words
    head = line.split(" give no max-input figure", 1)[0].split("the other eight, ", 1)[1]
    assert [x.strip("`") for x in head.rstrip(",").replace(" and ", ", ").split(", ")] == UNSTATED  # in file order
    assert line.isascii() and "\u2014" not in line and "\u2013" not in line


def test_v1_782s_three_wordings_are_fixed():
    _, line = _bullet("- v1.782 the `openai/gpt-6.2-sol` row (row P3g, ")
    assert "The new row has none," not in line and "is chosen only by better counts of its own." not in line
    assert line.count("The new row has no leaderboard score in `priors.json`, so at cold start ") == 1
    assert line.count("and over either of the two that is a candidate the new row is chosen only by better counts of "
                      "its own; with both out (by `exclude_models` or another rule) it is weighed as any other row is.") == 1
    assert line.count("and, in sentences apart, `Batch costs 50% of Standard rates` and `Fast mode costs twice the "
                      "Standard rate for the same context length.` So the file gains ") == 1
    assert line.isascii()


def test_v1_784s_clause_left_the_status_line_and_its_changelog_line_stays():
    # named test_the_status_line_and_changelog_lead_with_v1_784 until v1.785 (row BATCH1f), whose clause led, and
    # test_the_status_line_holds_v1_784_second_and_the_changelog_its_line until v1.789 (row BUDGET2b): the clause was
    # last from v1.788 (row T81) and left the line at v1.789, the sixth version since, so CHANGELOG.md alone keeps it
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert "; v1.784, " not in status and "(row DOC64)" not in status
    assert status.endswith("(row DEADLINE1c2); earlier versions are in CHANGELOG.md)") and "; v1.783, " not in status
    assert "; v1.779, " not in status and status.isascii()
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-105].startswith("- v1.784 (2026-12-03): docs and tests (9, row DOC64). ")
    assert changelog[-105].isascii() and len(changelog[-105].encode("utf-8")) <= 600
