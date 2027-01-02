"""DESIGN 9 v1.783 (row P3h): the bundled ``openai/gpt-6.2-astra`` and ``openai/gpt-6.1-terra`` rows.

The models' OpenAI pages, read on 2026-12-03, mark GPT-6.2 Astra and GPT-6.1 Terra latest and list 8.00 and 40.00,
and 1.00 and 5.00, USD per 1M input and output tokens, a 1,050,000-token window each, and input at double and output
at 1.5 times those rates for a request over 272K input tokens; each batch sentence stands apart from that one. So the
bundled file gains the two rows as its last, Astra then Terra, after ``openai/gpt-6.2-sol``, so every other row keeps
its place, each with the tier every other 6.x row carries and no batch rate; ``openai/gpt-6-astra`` and
``openai/gpt-5.6-terra``, which their pages still price, stay. Hand values for the README cost table's
``faithfulness_judge`` call (3,000 input and 150 output tokens): Astra 3000 * 8 / 1e6 + 150 * 40 / 1e6 = 0.024 + 0.006
= 0.03 USD, 300.00 per 10,000 calls, the cost of claude-fable-5.2; Terra 3000 * 1 / 1e6 + 150 * 5 / 1e6 = 0.003 +
0.00075 = 0.00375, 37.50 per 10,000 calls. Over the tier, 300,000 input and 1,000 output tokens: Astra 300000 * 16 / 1e6
+ 1000 * 60 / 1e6 = 4.8 + 0.06 = 4.86; Terra 300000 * 2 / 1e6 + 1000 * 7.5 / 1e6 = 0.6 + 0.0075 = 0.6075. At 272,000
input tokens, the tier's bound, the base rates: Astra 272000 * 8 / 1e6 + 1000 * 40 / 1e6 = 2.176 + 0.04 = 2.216; Terra
272000 * 1 / 1e6 + 1000 * 5 / 1e6 = 0.272 + 0.005 = 0.277.
"""
import contextlib
import hashlib
import io
import json
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Priors, Registry, Router, Stats, Task
from model_routing.cli import main
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import ADDED_V1_850  # v1.850 (row DOC70)
from test_readme_trim import GROWN_V1_851  # v1.851 (row T115)
from test_readme_trim import GROWN_V1_852  # v1.852 (row T116)
from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import GROWN_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)
from test_readme_trim import ADDED_V1_889  # v1.889 (row DOC79)
from test_readme_trim import ADDED_V1_897  # v1.897 (row DOC81)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
ASTRA = "openai/gpt-6.2-astra"
TERRA = "openai/gpt-6.1-terra"
OLD_ASTRA = "openai/gpt-6-astra"
OLD_TERRA = "openai/gpt-5.6-terra"
NOTE = "prompts over 272K input tokens are billed at 2x input and 1.5x output"


def _rows():
    return json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))


def test_each_row_holds_its_pages_prices_tier_and_window_and_no_batch_rate():
    rows = {r["id"]: r for r in _rows()["models"]}
    # from v1.805 (row FIT2) the Astra row states its page's max input after its window
    assert rows[ASTRA] == {"id": ASTRA, "family": "openai", "price_in": 8, "price_out": 40, "context_window": 1050000,
                           "max_input_tokens": 922000,
                           "price_tiers": [{"above_input_tokens": 272000, "price_in": 16, "price_out": 60}],
                           "source": "https://platform.openai.com/docs/models/gpt-6.2-astra",
                           "price_as_of": "2026-12-03", "notes": NOTE}
    assert rows[TERRA] == {"id": TERRA, "family": "openai", "price_in": 1, "price_out": 5, "context_window": 1050000,
                           "price_tiers": [{"above_input_tokens": 272000, "price_in": 2, "price_out": 7.5}],
                           "source": "https://platform.openai.com/docs/models/gpt-6.1-terra",
                           "price_as_of": "2026-12-03", "notes": NOTE}


def test_the_rows_are_the_files_last_two_and_the_older_astra_and_terra_stay_unchanged():
    ids = [r["id"] for r in _rows()["models"]]
    assert len(ids) == 16 and len(set(ids)) == 16
    assert ids[-3:] == ["openai/gpt-6.2-sol", ASTRA, TERRA]  # every other row keeps its place
    assert ids.index(OLD_ASTRA) == 6 and ids.index(OLD_TERRA) == 8
    rows = {r["id"]: r for r in _rows()["models"]}
    assert (rows[OLD_ASTRA]["price_in"], rows[OLD_ASTRA]["price_out"], rows[OLD_ASTRA]["price_tiers"]) == (
        10, 50, [{"above_input_tokens": 272000, "price_in": 20, "price_out": 75}])
    assert (rows[OLD_TERRA]["price_in"], rows[OLD_TERRA]["price_out"], rows[OLD_TERRA]["price_tiers"]) == (
        2, 12, [{"above_input_tokens": 272000, "price_in": 4, "price_out": 18}])
    for model_id in (OLD_ASTRA, OLD_TERRA):
        assert "batch_price_in" not in rows[model_id] and rows[model_id]["price_as_of"] == "2026-12-03"
        assert rows[model_id]["context_window"] == 1050000


def test_the_file_keeps_its_version_dates_and_note():
    data = _rows()
    assert (data["version"], data["as_of"]) == ("2026.10.29", "2026-10-29")
    assert "gpt-6.2" not in data["note"] and "gpt-6.1-terra" not in data["note"]  # neither row has a batch rate


def test_each_model_costs_its_hand_values_below_at_and_above_the_tier():
    registry = Registry.load(DATA_DIR / "models.json")
    astra, terra = registry.get(ASTRA), registry.get(TERRA)
    for model in (astra, terra):
        assert model.context_window == 1_050_000 and model.batch_price_in is None and model.batch_price_out is None
    assert astra.cost(3000, 150) == pytest.approx(0.03, rel=1e-12) == registry.get("anthropic/claude-fable-5.2").cost(
        3000, 150)
    assert terra.cost(3000, 150) == pytest.approx(0.00375, rel=1e-12)
    assert astra.cost(3000, 150, batch=True) == pytest.approx(0.03, rel=1e-12)  # no batch rate: standard
    assert terra.cost(3000, 150, batch=True) == pytest.approx(0.00375, rel=1e-12)
    assert astra.cost(272000, 1000) == pytest.approx(2.216, rel=1e-12)
    assert terra.cost(272000, 1000) == pytest.approx(0.277, rel=1e-12)
    assert astra.cost(300000, 1000) == pytest.approx(4.86, rel=1e-12)
    assert terra.cost(300000, 1000) == pytest.approx(0.6075, rel=1e-12)


def _router(counts):
    stats = Stats()
    for model_id, successes in counts.items():
        stats.add("t", model_id, successes, 100)
    task = Task("t", 0.8, expected_input_tokens=3000, expected_output_tokens=150)
    return Router(Registry.load(DATA_DIR / "models.json"), {"t": task}, stats)


def test_astra_ties_fable_5_2_on_price_so_equal_counts_take_the_lower_id_and_better_counts_take_astra():
    router = _router({ASTRA: 98, "anthropic/claude-fable-5.2": 98})
    for flavor in ("cost_effective", "cost_blind"):
        decision = router.select("t", flavor)
        assert (decision.primary, *decision.fallbacks) == ("anthropic/claude-fable-5.2", ASTRA), flavor  # 5.3
    [c] = [c for c in router.select("t", "cost_effective").candidates if c.model_id == ASTRA]
    assert c.list_cost == pytest.approx(0.03, rel=1e-12)
    router = _router({ASTRA: 99, "anthropic/claude-fable-5.2": 98})
    for flavor in ("cost_effective", "cost_blind"):
        assert router.select("t", flavor).primary == ASTRA, flavor


def test_terra_undercuts_the_older_terra_so_only_cost_effective_prefers_it_on_equal_counts():
    router = _router({TERRA: 98, OLD_TERRA: 98})
    assert router.select("t", "cost_effective").primary == TERRA  # 0.00375 against 0.0078
    assert router.select("t", "cost_blind").primary == OLD_TERRA  # cost is zero: the lower ID first (5.3)
    [c] = [c for c in router.select("t", "cost_effective").candidates if c.model_id == TERRA]
    assert c.list_cost == pytest.approx(0.00375, rel=1e-12)


def test_no_leaderboard_scores_either_new_row_so_a_prior_never_orders_it():
    priors = Priors.load(DATA_DIR / "priors.json")
    for category in ("code", "professional_writing", "abstract_reasoning"):
        assert priors.score(category, ASTRA) is None and priors.score(category, TERRA) is None
    assert (priors.score("code", OLD_ASTRA), priors.score("code", OLD_TERRA)) == (59.6, 22.73)


def _prices_check(today):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = main(["prices", "--check", "--today", today])
    return code, out.getvalue()


def test_prices_check_lists_no_row_on_the_read_day_and_all_sixteen_after_ninety_days():
    for today in ("2026-12-03", "2027-03-03"):
        code, out = _prices_check(today)
        assert code == 0 and out.endswith("\nno stale, undated or expired price\n"), today
    code, out = _prices_check("2027-03-04")
    stale = [line.split()[0] for line in out.splitlines() if line.endswith(" stale")]
    assert code == 3 and stale == [r["id"] for r in _rows()["models"]] and stale[-2:] == [ASTRA, TERRA]
    assert len(stale) == 16


def test_the_readme_tables_and_sentences_name_the_rows():
    readme = README.read_text(encoding="utf-8")
    assert readme.count("| openai/gpt-5.6-luna | 0.000780 | 7.80 |\n| openai/gpt-6.1-terra | 0.003750 | 37.50 |\n"
                        "| xai/grok-4.7 | 0.006900 | 69.00 |\n") == 1
    assert readme.count("| openai/gpt-5.6-sol | 0.019500 | 195.00 |\n| anthropic/claude-fable-5.2, openai/gpt-6.2-astra "
                        "| 0.030000 | 300.00 |\n| anthropic/claude-fable-5.1, openai/gpt-6-astra |") == 1
    assert readme.count("| not listed |\n| openai/gpt-6.2-astra | openai | 8 / 40 | 1.05M | not listed | not listed | "
                        "not listed |\n| openai/gpt-6.1-terra | openai | 1 / 5 | 1.05M | not listed | not listed | "
                        "not listed |\n\n") == 1  # the capability table's last two rows, in file order
    assert readme.count("each of the sixteen rows read from its vendor page on 2026-12-03") == 1
    assert readme.count("(all sixteen rows, each read from its vendor page on 2026-12-03)") == 1
    assert "fourteen rows" not in readme and "thirteen rows" not in readme and "fifteen rows" not in readme
    assert readme.count("at 4 in and 15 out\n\n- gpt-6.2-astra: prompts over 272K input tokens are billed at 2x input "
                        "and 1.5x output, and its `models.json` row prices them as a tier over 272,000 input tokens at "
                        "16 in and 60 out\n\n- gpt-6.1-terra: prompts over 272K input tokens are billed at 2x input and "
                        "1.5x output, and its `models.json` row prices them as a tier over 272,000 input tokens at 2 in "
                        "and 7.5 out\n\nWhat this does and does not tell you:\n") == 1  # the last two notes, row order
    assert readme.count("the bundled file gives batch rates on five Anthropic rows and grok-4.7, so until OpenAI rows "
                        "carry them a batchable task weighs those six at batch rates, the ten others at standard") == 1


def test_design_and_changelog_state_v1_783():
    design = DESIGN.read_text(encoding="utf-8")
    status = design.splitlines()[2]
    # second from v1.784 (row DOC64), last from v1.787 (row T80), and gone from v1.788 (row T81)
    assert ("(row DOC64); v1.783, data, docs and tests: the bundled registry gains "
            "`openai/gpt-6.2-astra` at 8 and 40 and `openai/gpt-6.1-terra` at 1 and 5, ") not in status
    assert "so it has sixteen rows (row P3h)" not in status
    assert "; v1.782, " not in status and status.isascii()
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and "; v1.778, " not in status
    nine = design[design.index("\n## 9. "):design.index("\n## 10. ")]
    [data] = [x for x in nine.splitlines() if x.startswith("- v1.783 the `openai/gpt-6.2-astra` and "
                                                           "`openai/gpt-6.1-terra` rows ")]
    for words in ("read on 2026-12-03, marks its model `Latest`",
                  "`Input $8.00`, `Cached input $0.40` and `Output $40.00` per 1M tokens",
                  "`1,050,000 context window`, `922,000 max input tokens` and `128,000 max output tokens`",
                  "input and cache rates double and output costs 1.5 times the short-context rate for the full request.",
                  "`Batch costs 50% of Standard rates`",
                  "`Fast mode costs twice the Standard rate for the same context length.`",
                  "`Input $1.00`, `Cached input $0.05` and `Output $5.00`",
                  "`Prompts with more than 272K input tokens are priced at 2x input and cache rates and 1.5x output "
                  "for the full request.`", "`Batch and Flex prices are 50% lower than Standard`",
                  "`above_input_tokens` 272000 at 16 and 60 and at 2 and 7.5",
                  "the fit rule reads the window alone, so the 922,000 of input the Astra page allows is a stated "
                  "limit, row DOC64", "all sixteen from then, where v1.782 says fourteen",
                  "`openai/gpt-6-astra` and `openai/gpt-5.6-terra` stay",
                  "a stated limit until row P3e re-reads the three leaderboards",
                  "on equal counts both flavors take the lower ID first (5.3), `anthropic/claude-fable-5.2`",
                  "is priced below every other OpenAI row but the two Luna rows",
                  "its capability table and its pricing notes gain both last",
                  "a batchable task's five Anthropic rows and `xai/grok-4.7` are weighed at batch rates against the "
                  "ten OpenAI rows at standard rates", "Tests: tests/test_gpt_6_2_astra_6_1_terra_rows.py."):
        assert data.count(words) == 1, words
    assert data.isascii()
    assert nine.index("- v1.782 the `openai/gpt-6.2-sol` row ") < nine.index("- v1.783 the `openai/gpt-6.2-astra` ")
    assert nine.index("- v1.783 the `openai/gpt-6.2-astra` ") < nine.index("- `model_routing/data/priors.json`: ")
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-420].startswith("- v1.783 (2026-12-03): data, docs and tests (9, row P3h). ")
    assert changelog[-420].isascii() and len(changelog[-420].encode("utf-8")) <= 600


def test_the_readme_is_v1_782s_but_for_the_v1_783_swaps():
    from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
    from test_readme_trim import ADDED_V1_824  # v1.824 (row E28b)
    from test_readme_trim import GROWN_V1_832  # v1.832 (row E28d)
    from test_readme_trim import ADDED_V1_783, ADDED_V1_804, ADDED_V1_807, README_SHA256_V1_782, SWAPS_V1_783, without_v1_783
    text = README.read_text(encoding="utf-8")
    old = without_v1_783(text)
    assert hashlib.sha256(old.encode("utf-8")).hexdigest() == README_SHA256_V1_782
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() != README_SHA256_V1_782
    # from v1.804 (row BUDGET2d2) without_v1_783 takes out v1.804's paragraph on rate limits first
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.824 (row E28b): ADDED_V1_824, its RouterBench sentence (tests/test_evidence_routerbench_rate_limits.py)
    # v1.832 (row E28d): GROWN_V1_832, its evidence sentence and RouterBench Regenerate line (tests/test_evidence_workflow.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): GROWN_V1_875, its words on a limiter of your own in the rate-limit paragraph and the Limitations line (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    # v1.889 (row DOC79): ADDED_V1_889, its bullet on the adapter's redaction (tests/test_readme_redaction_v1_889.py)
    # v1.897 (row DOC81): ADDED_V1_897, its paragraph on the run's deadline (tests/test_readme_workflow_deadline_v1_897.py)
    # v1.919 (row DOC91): ADDED_V1_919, its `--panel-oracle-k` bullet in the evaluate subsection (tests/test_readme_panel_bound_v1_919.py)
    # v1.922 (row ENSEMBLE4c): GROWN_V1_922, the `--panel-oracle-k` bullet's LLMRouterBench words (tests/test_readme_panel_bound_v1_922.py)
    assert len(text.encode("utf-8")) - len(old.encode("utf-8")) - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - GROWN_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - ADDED_V1_1077 - ADDED_V1_980 - ADDED_V1_919 - GROWN_V1_922 - ADDED_V1_889 - ADDED_V1_897 - ADDED_V1_807 - ADDED_V1_824 - GROWN_V1_832 == ADDED_V1_783 == 609
    assert len(SWAPS_V1_783) == 7
    for _, new in SWAPS_V1_783:
        assert text.count(new) == 1, new
