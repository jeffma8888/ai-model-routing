"""DESIGN 9 v1.774 and v1.776 (row PRICE2, parts PRICE2a and PRICE2b): the 272K tier on the six bundled OpenAI rows.

The pages of `openai/gpt-6-sol`, `openai/gpt-5.6-terra`, `openai/gpt-5.6-sol` and `openai/gpt-5.6-luna`, read on
2026-12-02, price a prompt of more than 272K input tokens at 2x input and 1.5x output for the full request, so each
row carries one tier over 272,000 input tokens at those rates, as `openai/gpt-6-astra` has since v1.212. The
`openai/gpt-6.1-sol` and `openai/gpt-6-luna` rows, whose pages state the same tier, stayed untiered through v1.775: the
registry-pair delegation results and research note refuse a tiered model and read them from the bundled file through
v1.774, and from v1.775 (12.23, row P2d) from `evidence/registry-pair/registry.json`, so row PRICE2b could tier them.
From v1.776 (row PRICE2b) they carry the same tier by their pages' words, read on 2026-12-02, while the dated registry's
two rows stay untiered, so the pair's checks still pass and no registry-pair number moves.
"""

import importlib.util
import json
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Registry
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import GROWN_V1_820  # v1.820 (row DOC67)
from test_readme_trim import ADDED_V1_824  # v1.824 (row E28b)
from test_readme_trim import GROWN_V1_832  # v1.832 (row E28d)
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
NOTE = "prompts over 272K input tokens are billed at 2x input and 1.5x output"
# id: base price_in, price_out, the tier's price_in, price_out (2x and 1.5x the base)
TIERED = {"openai/gpt-6-sol": (2, 10, 4, 15), "openai/gpt-5.6-terra": (2, 12, 4, 18),
          "openai/gpt-5.6-sol": (5, 30, 10, 45), "openai/gpt-5.6-luna": (0.2, 1.2, 0.4, 1.8)}
# by hand, USD for one call of 1,000 output tokens: at 272,000 input tokens the base prices, at 272,001 the tier's
BY_HAND = {"openai/gpt-6-sol": (0.554, 1.103004),          # (544,000 + 10,000) / 1e6; (1,088,004 + 15,000) / 1e6
           "openai/gpt-5.6-terra": (0.556, 1.106004),      # (544,000 + 12,000) / 1e6; (1,088,004 + 18,000) / 1e6
           "openai/gpt-5.6-sol": (1.39, 2.76501),          # (1,360,000 + 30,000) / 1e6; (2,720,010 + 45,000) / 1e6
           "openai/gpt-5.6-luna": (0.0556, 0.1106004)}     # (54,400 + 1,200) / 1e6; (108,800.4 + 1,800) / 1e6
# v1.776 (row PRICE2b): the registry pair's two rows, the same 2x and 1.5x over 272K
PAIR = {"openai/gpt-6.1-sol": (2, 10, 4, 15), "openai/gpt-6-luna": (0.1, 0.5, 0.2, 0.75)}
PAIR_BY_HAND = {"openai/gpt-6.1-sol": (0.554, 1.103004),     # (544,000 + 10,000) / 1e6; (1,088,004 + 15,000) / 1e6
                "openai/gpt-6-luna": (0.0277, 0.0551502)}    # (27,200 + 500) / 1e6; (54,400.2 + 750) / 1e6


def raw_rows():
    return {row["id"]: row for row in json.loads((DATA_DIR / "models.json").read_text(encoding="utf-8"))["models"]}


def test_the_six_rows_carry_their_pages_tier_and_gpt_6_astras_notes():
    rows = raw_rows()
    for model_id, (pin, pout, tin, tout) in {**TIERED, **PAIR}.items():
        row = rows[model_id]
        assert (row["price_in"], row["price_out"]) == (pin, pout), model_id
        assert row["price_tiers"] == [{"above_input_tokens": 272000, "price_in": tin, "price_out": tout}], model_id
        assert tin == pytest.approx(2 * pin, rel=1e-12) and tout == pytest.approx(1.5 * pout, rel=1e-12)
        assert row["notes"] == NOTE == rows["openai/gpt-6-astra"]["notes"], model_id
        assert row["source"] == "https://platform.openai.com/docs/models/" + model_id.split("/")[1]
        # the keys in gpt-6-astra's order, gpt-5.6-sol's v1.773 `price_as_of` before its notes; from v1.777 (row
        # P3d) every row states `price_as_of`, before its notes
        keys = ["id", "family", "price_in", "price_out", "context_window", "price_tiers", "source", "price_as_of"]
        assert list(row) == keys + ["notes"]
    assert list(rows["openai/gpt-6-astra"]) == keys + ["notes"]


def test_each_tier_by_hand_at_272000_and_272001_input_tokens():
    registry = Registry.load(DATA_DIR / "models.json")
    for model_id, (at, over) in {**BY_HAND, **PAIR_BY_HAND}.items():
        model = registry.get(model_id)
        assert model.cost(272_000, 1_000) == pytest.approx(at, rel=1e-12), model_id
        assert model.cost(272_001, 1_000) == pytest.approx(over, rel=1e-12), model_id
        # the base cost stays linear at the base prices over the threshold (4.1 v1.212)
        pin, pout = {**TIERED, **PAIR}[model_id][:2]
        assert model.base_cost(272_001, 1_000) == pytest.approx((272_001 * pin + 1_000 * pout) / 1e6, rel=1e-12)
        assert model.batch_price_in is None and model.batch_price_out is None  # 4.1 v1.765: none beside a tier


def test_the_pair_scripts_read_the_dated_registry_whose_rows_stay_untiered():
    """Why PRICE2b waited for P2d: both pair scripts refuse a tiered model and read these rows from the bundled file
    through v1.774; from v1.775 (row P2d) they read `evidence/registry-pair/registry.json`, whose rows pass, so from
    v1.776 (row PRICE2b) the bundled rows carry their tier, which both checks would refuse."""
    registry = Registry.load(DATA_DIR / "models.json")
    spec = importlib.util.spec_from_file_location("rpd_results", ROOT / "evidence" / "registry-pair-delegation" / "results.py")
    results = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(results)
    assert results.REGISTRY.resolve() == (ROOT / "evidence" / "registry-pair" / "registry.json").resolve()
    dated = Registry.load(results.REGISTRY)
    spec = importlib.util.spec_from_file_location("rpd_note", ROOT / "research" / "registry_pair_delegation.py")
    note = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(note)
    ids = {"cheap": "openai/gpt-6-luna", "strong": "openai/gpt-6.1-sol"}
    note.check_ratio(dated, ids)
    for model_id in PAIR:
        assert not dated.get(model_id).price_tiers, model_id
        results._check_ratio(dated.get(model_id))
        with pytest.raises(ValueError, match="or the model has price tiers"):
            results._check_ratio(registry.get(model_id))
        with pytest.raises(ValueError, match="or the model has price tiers"):
            note.check_ratio(registry, {"arm": model_id})
    tiered = sorted(m.id for m in registry.models if m.price_tiers)
    assert tiered == sorted(["anthropic/claude-haiku-5.5", "openai/gpt-6-astra", "xai/grok-4.7", *TIERED, *PAIR,
                             "openai/gpt-6.2-sol",  # from v1.782 (row P3g, tests/test_gpt_6_2_sol_row.py)
                             "openai/gpt-6.2-astra", "openai/gpt-6.1-terra"])  # from v1.783 (row P3h)


def test_readme_gives_each_tiered_row_a_pricing_note_in_row_order():
    lines = (ROOT / "README.md").read_text(encoding="utf-8").split("\n")
    start = next(i for i, line in enumerate(lines) if line.startswith("Pricing notes (a row's `price_tiers`"))
    end = lines.index("What this does and does not tell you:", start)
    notes = [line.split(":")[0][2:] for line in lines[start + 1:end] if line.startswith("- ")]
    # from v1.776 (row PRICE2b) gpt-6.1-sol and gpt-6-luna too, in the file's row order
    assert notes == ["claude-haiku-5.5", "gpt-6.1-sol", "gpt-6-sol", "gpt-6-astra", "gpt-6-luna", "gpt-5.6-terra",
                     "gpt-5.6-sol", "gpt-5.6-luna", "grok-4.7", "gpt-6.2-sol",  # gpt-6.2-sol from v1.782 (row P3g)
                     "gpt-6.2-astra", "gpt-6.1-terra"]  # from v1.783 (row P3h)
    order = [m.id.split("/")[1] for m in Registry.load(DATA_DIR / "models.json").models if m.price_tiers]
    assert notes == order
    for model_id, (_, _, tin, tout) in {**TIERED, **PAIR, "openai/gpt-6.2-sol": (2, 10, 4, 15),
                                        "openai/gpt-6.2-astra": (8, 40, 16, 60),
                                        "openai/gpt-6.1-terra": (1, 5, 2, 7.5)}.items():  # from v1.783 (row P3h)
        name = model_id.split("/")[1]
        line = (f"- {name}: {NOTE}, and its `models.json` row prices them as a tier over 272,000 input tokens at "
                f"{tin} in and {tout} out")
        assert lines[start + 1:end].count(line) == 1, name


def test_design_and_changelog_state_v1_774():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    [bullet] = [line for line in design.split("\n") if line.startswith("- v1.774 the 272K tier on four OpenAI rows")]
    for words in ("(row PRICE2, part PRICE2a)", "read on 2026-12-02 from their HTML",
                  "`Prompts with more than 272K input tokens are priced at 2x input and cache rates and 1.5x output "
                  "for the full request` (gpt-6-sol)",
                  "`Prompts with >272K input tokens are priced at 2x input and 1.5x output for the full request` (the "
                  "three GPT-5.6 pages)", "4 and 15, 4 and 18, 10 and 45, and 0.4 and 1.8",
                  f"with gpt-6-astra's `notes`, `{NOTE}`",
                  # `so their tier waits for ... (rows P2d and PRICE2b)` until v1.776 (row PRICE2b)
                  "so their tier waited for the pair's own dated registry (rows P2d and PRICE2b; their tier from "
                  "v1.776, below)",
                  "every README transcript, decision and results file keeps its bytes",
                  "Tests: tests/test_openai_price_tiers.py"):
        assert bullet.count(words) == 1, words
    assert bullet.isascii()
    # from v1.776 (row PRICE2b) 9 v1.770 names the other two rows' tier too
    assert design.count("a tier their rows did not carry to v1.773 (row PRICE2; `openai/gpt-6-sol`'s from v1.774 and "
                        "the other two's from v1.776, below)") == 1
    assert "a tier their rows do not carry (row PRICE2)" not in design
    assert "so their tier waits for" not in design
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    [line] = [x for x in changelog if x.startswith("- v1.774 (")]
    assert line.startswith("- v1.774 (2026-12-02): data, docs and tests (9, row PRICE2, part PRICE2a). ")
    assert line.isascii() and len(line.encode("utf-8")) <= 600


def test_without_v1_774_puts_back_v1_773s_readme():
    import hashlib

    from test_readme_trim import ADDED_V1_774, ADDED_V1_776, ADDED_V1_781, ADDED_V1_782, ADDED_V1_783, ADDED_V1_804, ADDED_V1_807, README_SHA256_V1_773, without_v1_774
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    old = without_v1_774(text)
    assert hashlib.sha256(old.encode("utf-8")).hexdigest() == README_SHA256_V1_773
    # from v1.776 (row PRICE2b) without_v1_774 takes out v1.776's two notes first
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
    assert len(text.encode("utf-8")) - len(old.encode("utf-8")) == ADDED_V1_774 + ADDED_V1_776 + ADDED_V1_781 + ADDED_V1_782 + ADDED_V1_783 + ADDED_V1_804 + GROWN_V1_820 + ADDED_V1_850 + GROWN_V1_851 + GROWN_V1_852 + GROWN_V1_869 + ADDED_V1_870 + ADDED_V1_872 + GROWN_V1_875 + ADDED_V1_885 + GROWN_V1_886 + GROWN_V1_887 + GROWN_V1_888 + GROWN_V1_898 + GROWN_V1_902 + GROWN_V1_907 + GROWN_V1_909 + GROWN_V1_927 + GROWN_V1_928 + GROWN_V1_953 + GROWN_V1_956 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077 + ADDED_V1_980 + ADDED_V1_919 + GROWN_V1_922 + ADDED_V1_889 + ADDED_V1_897 + ADDED_V1_807 + ADDED_V1_824 + GROWN_V1_832 and ADDED_V1_774 > 0


def test_without_v1_776_puts_back_v1_775s_readme():
    import hashlib

    from test_readme_trim import ADDED_V1_776, ADDED_V1_781, ADDED_V1_782, ADDED_V1_783, ADDED_V1_804, ADDED_V1_807, NOTE_V1_774, README_SHA256_V1_775, without_v1_776
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    old = without_v1_776(text)
    assert hashlib.sha256(old.encode("utf-8")).hexdigest() == README_SHA256_V1_775
    # two notes, each a line and a blank line: "- gpt-6.1-sol: " and "- gpt-6-luna: ", the shared words, the rates
    by_hand = (len("- gpt-6.1-sol: ") + len(NOTE_V1_774) + len("4 in and 15 out") + 2
               + len("- gpt-6-luna: ") + len(NOTE_V1_774) + len("0.2 in and 0.75 out") + 2)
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
    assert len(text.encode("utf-8")) - len(old.encode("utf-8")) - ADDED_V1_781 - ADDED_V1_782 - ADDED_V1_783 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - GROWN_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - ADDED_V1_1077 - ADDED_V1_980 - ADDED_V1_919 - GROWN_V1_922 - ADDED_V1_889 - ADDED_V1_897 - ADDED_V1_807 - ADDED_V1_824 - GROWN_V1_832 == ADDED_V1_776 == by_hand  # v1.781 (row P3f)


def test_design_and_changelog_state_v1_776():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    lines = design.split("\n")
    [bullet] = [line for line in lines if line.startswith("- v1.776 the 272K tier on the registry pair's two rows")]
    # it follows the v1.774 bullet in 9
    assert lines[lines.index(bullet) - 1].startswith("- v1.774 the 272K tier on four OpenAI rows")
    for words in ("(row PRICE2, part PRICE2b, the last part of PRICE2)", "read on 2026-12-02 from their HTML",
                  "(`Input $2.00` and `Output $10.00`, and $0.10 and $0.50 per 1M tokens)",
                  "`API prompts with more than 272K input tokens are priced at 2x input and cache rates and 1.5x output "
                  "for the full request` (gpt-6.1-sol)",
                  "`Prompts with more than 272K input tokens are priced at 2x input and cache rates and 1.5x output for "
                  "the full request` (gpt-6-luna)", "4 and 15, and 0.2 and 0.75",
                  f"with gpt-6-astra's `notes`, `{NOTE}`", "(12.23 v1.775), whose rows stay untiered",
                  "every README transcript, decision and results file keeps its bytes",
                  "Tests: tests/test_openai_price_tiers.py"):
        assert bullet.count(words) == 1, words
    assert bullet.isascii() and "\u2014" not in bullet and "\u2013" not in bullet
    status = lines[2]
    # from v1.777 (row P3d) its clause was second, right after v1.777's
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    assert "; v1.776, " not in status  # its clause left the line at v1.781 (row P3f), five later versions before it
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")  # v1.775's left it at v1.780
    assert "; v1.775, " not in status and len(status.encode("utf-8")) <= 6_000
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    assert changelog[-427].startswith("- v1.776 (2026-12-02): data, docs and tests (9, row PRICE2, part PRICE2b, the last "
                                    "part of PRICE2). ")
    assert changelog[-428].startswith("- v1.775 (") and sum(x.startswith("- v1.776 (") for x in changelog) == 1
    for words in ("(4 and 15, 0.2 and 0.75)", "read on 2026-12-02", "so no registry-pair number moves"):
        assert changelog[-427].count(words) == 1, words
    assert changelog[-427].isascii() and len(changelog[-427].encode("utf-8")) <= 600
