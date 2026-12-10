"""DESIGN 9 v1.782 (row P3g): the bundled ``openai/gpt-6.2-sol`` row.

The model's OpenAI page, read on 2026-12-03, marks GPT-6.2 Sol latest and lists 2.00 and 10.00 USD per 1M input and
output tokens, a 1,050,000-token window, and input at double and output at 1.5 times those rates for a request over
272K input tokens; its batch sentence stands apart from that one. So the bundled file gains the row as its last,
after ``anthropic/claude-fable-5.2``, so every other row keeps its place, with the tier every other 6.x row carries
and no batch rate; ``openai/gpt-6.1-sol``, which its page still prices, stays. Hand values for the README cost table's
``faithfulness_judge`` call (3,000 input and 150 output tokens): 3000 * 2 / 1e6 + 150 * 10 / 1e6 = 0.006 + 0.0015 =
0.0075 USD, 75.00 per 10,000 calls, the cost of gpt-6.1-sol and gpt-6-sol. Over the tier, 300,000 input and 1,000
output tokens: 300000 * 4 / 1e6 + 1000 * 15 / 1e6 = 1.2 + 0.015 = 1.215; at 272,000 input tokens, the tier's bound,
the base rates: 272000 * 2 / 1e6 + 1000 * 10 / 1e6 = 0.554.
"""
import contextlib
import hashlib
import io
import json
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Priors, Registry, Router, Stats, Task
from model_routing.cli import main

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
NEW = "openai/gpt-6.2-sol"
OLD = "openai/gpt-6.1-sol"
PAGE = "https://platform.openai.com/docs/models/gpt-6.2-sol"
TIER = {"above_input_tokens": 272000, "price_in": 4, "price_out": 15}


def _rows():
    return json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))


def test_the_row_holds_its_pages_prices_tier_and_window_and_no_batch_rate():
    [row] = [r for r in _rows()["models"] if r["id"] == NEW]
    # from v1.805 (row FIT2) the row states its page's max input after its window
    assert row == {"id": NEW, "family": "openai", "price_in": 2, "price_out": 10, "context_window": 1050000,
                   "max_input_tokens": 922000,
                   "price_tiers": [TIER], "source": PAGE, "price_as_of": "2026-12-03",
                   "notes": "prompts over 272K input tokens are billed at 2x input and 1.5x output"}


def test_the_row_is_the_files_last_and_gpt_6_1_sol_stays_unchanged():
    ids = [r["id"] for r in _rows()["models"]]
    assert len(ids) == 16 and len(set(ids)) == 16  # from v1.783 (row P3h) GPT-6.2 Astra and GPT-6.1 Terra follow it
    assert ids[-4:-2] == ["anthropic/claude-fable-5.2", NEW] and ids.index(OLD) == 4  # every other row keeps its place
    assert ids[-2:] == ["openai/gpt-6.2-astra", "openai/gpt-6.1-terra"]  # v1.783 (row P3h)
    [old] = [r for r in _rows()["models"] if r["id"] == OLD]
    assert (old["price_in"], old["price_out"], old["price_tiers"], old["context_window"]) == (2, 10, [TIER], 1050000)
    assert "batch_price_in" not in old and old["price_as_of"] == "2026-12-03"


def test_the_file_keeps_its_version_dates_and_note():
    data = _rows()
    assert (data["version"], data["as_of"]) == ("2026.10.29", "2026-10-29")
    assert "gpt-6.2" not in data["note"]  # the row has no batch rate to date


def test_the_model_costs_its_hand_values_below_at_and_above_the_tier():
    registry = Registry.load(DATA_DIR / "models.json")
    new, old = registry.get(NEW), registry.get(OLD)
    assert new.context_window == 1_050_000 and new.batch_price_in is None and new.batch_price_out is None
    assert new.cost(3000, 150) == pytest.approx(0.0075, rel=1e-12) == old.cost(3000, 150)
    assert new.cost(3000, 150, batch=True) == pytest.approx(0.0075, rel=1e-12)  # no batch rate: standard
    assert new.cost(272000, 1000) == pytest.approx(0.554, rel=1e-12)
    assert new.cost(300000, 1000) == pytest.approx(1.215, rel=1e-12) == old.cost(300000, 1000)


def _router(counts):
    stats = Stats()
    for model_id, successes in counts.items():
        stats.add("t", model_id, successes, 100)
    task = Task("t", 0.8, expected_input_tokens=3000, expected_output_tokens=150)
    return Router(Registry.load(DATA_DIR / "models.json"), {"t": task}, stats)


def test_on_equal_counts_both_flavors_take_the_lower_id_and_better_counts_take_the_new_row():
    router = _router({NEW: 98, OLD: 98, "openai/gpt-6-sol": 98})
    for flavor in ("cost_effective", "cost_blind"):
        decision = router.select("t", flavor)
        assert (decision.primary, *decision.fallbacks) == ("openai/gpt-6-sol", OLD, NEW), flavor  # 5.3: then model ID
    [c] = [c for c in router.select("t", "cost_effective").candidates if c.model_id == NEW]
    assert c.list_cost == pytest.approx(0.0075, rel=1e-12)
    router = _router({NEW: 99, OLD: 98, "openai/gpt-6-sol": 98})
    for flavor in ("cost_effective", "cost_blind"):
        assert router.select("t", flavor).primary == NEW, flavor


def test_no_leaderboard_scores_the_new_row_so_a_prior_never_orders_it():
    priors = Priors.load(DATA_DIR / "priors.json")
    for category in ("code", "professional_writing", "abstract_reasoning"):
        assert priors.score(category, NEW) is None
    assert priors.score("code", OLD) == 55.05


def _prices_check(today):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = main(["prices", "--check", "--today", today])
    return code, out.getvalue()


def test_prices_check_lists_no_row_on_the_read_day_and_all_fourteen_after_ninety_days():
    for today in ("2026-12-03", "2027-03-03"):
        code, out = _prices_check(today)
        assert code == 0 and out.endswith("\nno stale, undated or expired price\n"), today
    code, out = _prices_check("2027-03-04")
    stale = [line.split()[0] for line in out.splitlines() if line.endswith(" stale")]
    assert code == 3 and stale == [r["id"] for r in _rows()["models"]] and stale[-3] == NEW
    assert len(stale) == 16  # 16 from v1.783 (row P3h), whose two rows follow it


def test_the_readme_tables_and_sentences_name_the_row():
    from test_readme_trim import without_v1_783
    readme = without_v1_783(README.read_text(encoding="utf-8"))  # v1.783 (row P3h) restated three sentences, two rows
    assert "| openai/gpt-6.2-sol | openai | 2 / 10 | 1.05M | not listed | not listed | not listed |\n" in README.read_text(
        encoding="utf-8")
    assert readme.count("| xai/grok-4.7 | 0.006900 | 69.00 |\n| anthropic/claude-sonnet-5.5, openai/gpt-6.1-sol, "
                        "openai/gpt-6-sol, openai/gpt-6.2-sol | 0.007500 | 75.00 |\n| openai/gpt-5.6-terra |") == 1
    assert readme.count("| not listed |\n| openai/gpt-6.2-sol | openai | 2 / 10 | 1.05M | not listed | not listed | "
                        "not listed |\n\n") == 1  # the capability table's last row, in file order
    assert readme.count("each of the fourteen rows read from its vendor page on 2026-12-03") == 1
    assert readme.count("(all fourteen rows, each read from its vendor page on 2026-12-03)") == 1
    assert "thirteen rows" not in readme and "twelve rows" not in readme
    assert readme.count("input tokens\n\n- gpt-6.2-sol: prompts over 272K input tokens are billed at 2x input and 1.5x "
                        "output, and its `models.json` row prices them as a tier over 272,000 input tokens at 4 in and "
                        "15 out\n\nWhat this does and does not tell you:\n") == 1  # the last pricing note, in row order
    assert readme.count("the bundled file gives batch rates on five Anthropic rows and grok-4.7, so until OpenAI rows "
                        "carry them a batchable task weighs the six at batch rates, the eight others at standard") == 1


def test_design_and_changelog_state_v1_782():
    design = DESIGN.read_text(encoding="utf-8")
    status = design.splitlines()[2]
    # v1.782's clause was second from v1.783 (row P3h) and left the line at v1.787 (row T80)
    assert "; v1.782, data, docs and tests: the bundled registry gains `openai/gpt-6.2-sol`, " not in status
    assert status.startswith("Status: v1.883, 2026-12-09 (v1.883, ")
    assert "; v1.781, " not in status and status.isascii()  # v1.781's clause left it at v1.786 (row BUDGET2a)
    assert status.endswith("(row DEADLINE1c1); earlier versions are in CHANGELOG.md)") and "; v1.777, " not in status
    # from v1.783 (row P3h) v1.778's clause (row BATCH1i) left it too
    nine = design[design.index("\n## 9. "):design.index("\n## 10. ")]
    [data] = [x for x in nine.splitlines() if x.startswith("- v1.782 the `openai/gpt-6.2-sol` row ")]
    for words in ("marks GPT-6.2 Sol `Latest`", "`Input $2.00`, `Cached input $0.10` and `Output $10.00`",
                  "`1,050,000 context window`, `922,000 max input tokens` and `128,000 max output tokens`",
                  "input and cache rates double and output costs 1.5 times the short-context rate for the full request.",
                  "`Batch costs 50% of Standard rates`", "`above_input_tokens` 272000 at 4 and 15",
                  "all fourteen from then, where v1.781 says thirteen", "`openai/gpt-6.1-sol` stays",
                  "a stated limit until row P3e re-reads the three leaderboards",
                  "on equal counts both flavors take the lower ID first (5.3), `openai/gpt-6-sol`",
                  "its capability table and its pricing notes gain it last",
                  "a batchable task's five Anthropic rows and `xai/grok-4.7` are weighed at batch rates against the "
                  "eight OpenAI rows at standard rates", "Tests: tests/test_gpt_6_2_sol_row.py."):
        assert data.count(words) == 1, words
    assert data.isascii()
    assert nine.index("- v1.781 the `anthropic/claude-fable-5.2` row ") < nine.index("- v1.782 the `openai/gpt-6.2-sol` row ")
    assert nine.index("- v1.782 the `openai/gpt-6.2-sol` row ") < nine.index("- `model_routing/data/priors.json`: ")
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-102].startswith("- v1.782 (2026-12-03): data, docs and tests (9, row P3g). ")  # v1.783 follows
    assert changelog[-102].isascii() and len(changelog[-102].encode("utf-8")) <= 600


def test_the_readme_is_v1_781s_but_for_the_v1_782_swaps():
    from test_readme_trim import ADDED_V1_782, README_SHA256_V1_781, SWAPS_V1_782, without_v1_782, without_v1_783
    text = without_v1_783(README.read_text(encoding="utf-8"))  # from v1.783 (row P3h): v1.782's README first
    old = without_v1_782(text)
    assert hashlib.sha256(old.encode("utf-8")).hexdigest() == README_SHA256_V1_781
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() != README_SHA256_V1_781
    assert len(text.encode("utf-8")) - len(old.encode("utf-8")) == ADDED_V1_782 == 288 and len(SWAPS_V1_782) == 6
    for _, new in SWAPS_V1_782:
        assert text.count(new) == 1, new
