"""DESIGN 9 v1.770 (row BATCH1c, the data part of BATCH1): batch rates in the bundled registry.

Three rows of model_routing/data/models.json carry `batch_price_in` and `batch_price_out`, the batch rates their page
(each row's `source`) lists beside its standard prices, read on 2026-12-02, each half the row's standard rates. Every
other row carries none: a row with `price_tiers` may not (4.1 v1.765), the OpenAI pages price a prompt over 272K input
tokens higher, a tier their rows lack (row PRICE2), and the GPT-5.6 pages give no batch rate in their text. `version`
and `as_of` stay, so no price date moves; no packaged task is batchable, so every README transcript and decision keeps
its bytes. README's sentence on a batchable task is row BATCH1g, which from v1.771 makes it a paragraph of
the production section (5.2 v1.771, tests/test_batchable_readme.py).
"""

import json
from pathlib import Path

import pytest

from model_routing import DATA_DIR, Registry, Router, Stats, Task, load_tasks

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
MODELS = DATA_DIR / "models.json"
PAGE = "https://platform.claude.com/docs/en/about-claude/pricing"

# the page's Batch processing table, USD per 1M input and output tokens
BATCH_RATES = {"anthropic/claude-opus-5.5": (2.0, 10.0),
               "anthropic/claude-sonnet-5.5": (1.0, 5.0),
               "anthropic/claude-fable-5.1": (5.0, 25.0)}


def _bundled():
    return Registry.load(MODELS)


# --- the data -------------------------------------------------------------------------------------------------------

def test_exactly_the_three_rows_and_from_v1_779_haiku_5_5_carry_batch_rates_at_their_pages_values():
    found = {m.id: (m.batch_price_in, m.batch_price_out) for m in _bundled().models}
    # 9 v1.779 (row BATCH1h): Haiku 5.5's base batch rates, its tier's in tests/test_tier_batch_rates.py
    assert {k: v for k, v in found.items() if v != (None, None)} == dict(BATCH_RATES, **{
        "anthropic/claude-haiku-5.5": (0.05, 0.25), "xai/grok-4.7": (1.6, 4.8),  # grok from 9 v1.780 (row BATCH1j)
        "anthropic/claude-fable-5.2": (4.0, 20.0)})  # the new row from 9 v1.781 (row P3f, tests/test_fable_5_2_row.py)
    assert all(isinstance(rate, float) for pair in BATCH_RATES for rate in found[pair])
    assert sum(v == (None, None) for v in found.values()) == len(found) - 6 == 10  # 8 from v1.782 (row P3g), gpt-6.2-sol;
    # 10 from v1.783 (row P3h), gpt-6.2-astra and gpt-6.1-terra


def test_each_batch_rate_is_half_the_rows_standard_rate_and_its_source_the_page():
    for model in _bundled().models:
        if model.id in BATCH_RATES:
            assert (model.batch_price_in, model.batch_price_out) == (model.price_in / 2, model.price_out / 2)
            assert model.family == "anthropic" and not model.price_tiers
            # none to v1.806; from 9 v1.807 (row CACHE6b, tests/test_bundled_cache_prices.py) the page's cache prices
            assert (model.price_cached_in, model.price_cache_write) == {
                "anthropic/claude-opus-5.5": (0.2, 5.0), "anthropic/claude-sonnet-5.5": (0.1, 2.5),
                "anthropic/claude-fable-5.1": (0.25, 12.5)}[model.id]
    rows = json.loads(MODELS.read_text(encoding="utf-8"))["models"]  # `source` is a row key Registry.load ignores
    assert {row["id"]: row["source"] for row in rows if row["id"] in BATCH_RATES} == dict.fromkeys(BATCH_RATES, PAGE)


def test_the_standard_rates_the_page_lists_are_the_rows():
    standard = {m.id: (m.price_in, m.price_out) for m in _bundled().models if m.id in BATCH_RATES}
    assert standard == {"anthropic/claude-opus-5.5": (4.0, 20.0), "anthropic/claude-sonnet-5.5": (2.0, 10.0),
                        "anthropic/claude-fable-5.1": (10.0, 50.0)}


def test_no_openai_row_carries_one():
    for model in _bundled().models:  # a tiered row may from 4.1 v1.779 (row BATCH1h), and Haiku 5.5's does
        if not model.id.startswith(("anthropic/", "xai/")):  # grok-4.7's does from 9 v1.780 (row BATCH1j)
            assert (model.batch_price_in, model.batch_price_out) == (None, None), model.id
    assert sum(m.id.startswith("openai/") for m in _bundled().models) == 10  # 8 from v1.782 (row P3g), 10 from v1.783
    tiered = sorted(m.id for m in _bundled().models if m.price_tiers)
    assert tiered == ["anthropic/claude-haiku-5.5", "openai/gpt-5.6-luna", "openai/gpt-5.6-sol", "openai/gpt-5.6-terra",
                      "openai/gpt-6-astra", "openai/gpt-6-luna", "openai/gpt-6-sol", "openai/gpt-6.1-sol",
                      "openai/gpt-6.1-terra", "openai/gpt-6.2-astra",  # the two rows from 9 v1.783 (row P3h)
                      "openai/gpt-6.2-sol",  # the new row from 9 v1.782 (row P3g), with the 272K tier
                      "xai/grok-4.7"]  # four OpenAI rows from v1.774 (row PRICE2a), two more from v1.776 (row PRICE2b)


def test_the_file_keeps_its_version_and_as_of_and_its_note_names_the_batch_rates():
    data = json.loads(MODELS.read_text(encoding="utf-8"))
    assert (data["version"], data["as_of"]) == ("2026.10.29", "2026-10-29")
    assert data["note"].count("a row's batch_price_in and batch_price_out are the batch rates its page lists, read "
                              "on 2026-12-02 (anthropic/claude-fable-5.2's on 2026-12-03, and xai/grok-4.7's and its "
                              "tier's on 2026-12-03, from the batch multiplier its page embeds); ") == 1
    # from v1.779 (row BATCH1h) a tier's follow, grok's from v1.780, fable-5.2's from v1.781 (row P3f)
    # from v1.773 (row P2c3) the `openai/gpt-5.6-sol` row states its own, the day its page was read (9 v1.773), and
    # from v1.777 (row P3d, 9 v1.777) every row states 2026-12-03, the day its page was read again
    assert [(row["id"], row["price_as_of"]) for row in data["models"] if "price_as_of" in row] == [
        (row["id"], "2026-12-03") for row in data["models"]]
    for row in data["models"]:
        if row["id"] in BATCH_RATES:  # the two keys right after price_out
            keys = list(row)
            assert keys[keys.index("price_out") + 1:keys.index("price_out") + 3] == ["batch_price_in",
                                                                                   "batch_price_out"]


def test_a_bundled_rows_cost_at_batch_rates_by_hand():
    opus = _bundled().get("anthropic/claude-opus-5.5")
    assert opus.cost(1000, 200) == pytest.approx((1000 * 4 + 200 * 20) / 1_000_000, rel=1e-12)  # 0.008
    assert opus.cost(1000, 200, batch=True) == pytest.approx((1000 * 2 + 200 * 10) / 1_000_000, rel=1e-12)  # 0.004
    terra = _bundled().get("openai/gpt-5.6-terra")
    assert terra.cost(1000, 200, batch=True) == terra.cost(1000, 200)  # no batch rate, so its standard rates
    assert terra.cost(1000, 200) == pytest.approx((1000 * 2 + 200 * 12) / 1_000_000, rel=1e-12)  # 0.0044


def test_the_stated_limit_a_one_sided_ranking_across_vendors_by_hand():
    # both rows are 2 and 10 standard, and both pages put batch at half that, but only the Anthropic row carries it
    sonnet, sol = _bundled().get("anthropic/claude-sonnet-5.5"), _bundled().get("openai/gpt-6-sol")
    assert (sonnet.price_in, sonnet.price_out) == (sol.price_in, sol.price_out) == (2.0, 10.0)
    assert sonnet.cost(1000, 200, batch=True) == pytest.approx((1000 * 1 + 200 * 5) / 1_000_000, rel=1e-12)  # 0.002
    assert sol.cost(1000, 200, batch=True) == pytest.approx((1000 * 2 + 200 * 10) / 1_000_000, rel=1e-12)  # 0.004


# --- a batchable task on two bundled rows -------------------------------------------------------------------------

def _router(batchable):
    bundled = _bundled()
    registry = Registry([bundled.get("anthropic/claude-opus-5.5"), bundled.get("openai/gpt-5.6-terra")])
    stats = Stats()
    stats.add("t", "anthropic/claude-opus-5.5", 98, 100)  # Wilson lower bound about 0.930, so cost_blind picks it
    stats.add("t", "openai/gpt-5.6-terra", 95, 100)  # about 0.888
    return Router(registry, {"t": Task("t", 0.8, batchable=batchable)}, stats)


def test_the_cost_effective_primary_flips_between_two_bundled_rows_on_batchable():
    # at the task's expected 1,000 input and 200 output tokens: Opus 5.5 0.008 standard and 0.004 at its batch
    # rates, GPT-5.6 Terra 0.0044 either way
    plain = _router(False).select("t", "cost_effective")
    batch = _router(True).select("t", "cost_effective")
    assert plain.primary == "openai/gpt-5.6-terra" and batch.primary == "anthropic/claude-opus-5.5"
    by_id = {c.model_id: c for c in batch.candidates}
    assert by_id["anthropic/claude-opus-5.5"].list_cost == pytest.approx(0.004, rel=1e-12)
    assert by_id["anthropic/claude-opus-5.5"].price_kind == "batch"
    assert by_id["openai/gpt-5.6-terra"].list_cost == pytest.approx(0.0044, rel=1e-12)
    assert by_id["openai/gpt-5.6-terra"].price_kind == "standard"
    assert all(c.price_kind is None for c in plain.candidates)
    blind = [_router(b).select("t", "cost_blind") for b in (False, True)]
    assert [d.primary for d in blind] == ["anthropic/claude-opus-5.5"] * 2
    assert json.dumps(blind[0].to_dict()) == json.dumps(blind[1].to_dict())


def test_no_packaged_task_is_batchable():
    assert not any(t.batchable for t in load_tasks(DATA_DIR / "example_tasks.json").values())


# --- the spec -------------------------------------------------------------------------------------------------------

def _nine(text):
    return text[text.index("## 9. Data files"):text.index("## 10. ")]


def test_design_9_states_v1_770():
    nine = _nine(DESIGN.read_text(encoding="utf-8"))
    assert nine.count("\n- v1.770 batch rates in the bundled registry (row BATCH1c, the data part of BATCH1): amends "
                      "4.1 v1.765's sentence that the bundled models.json gains no batch rate in this version, and "
                      "5.2 v1.767's that the bundled registry states none until row BATCH1c.") == 1
    for phrase in (f"(each row's `source`, {PAGE})", "beside its standard prices, read on 2026-12-02: ",
                   "`anthropic/claude-opus-5.5` 2 and 10, `anthropic/claude-sonnet-5.5` 1 and 5 and "
                   "`anthropic/claude-fable-5.1` 5 and 25, each half the row's standard rates",
                   "(`a 50 percent discount on both input and output tokens`)",
                   "rows' 4 and 20, 2 and 10 and 10 and 50",
                   "`anthropic/claude-haiku-5.5`, `openai/gpt-6-astra` and `xai/grok-4.7` carry `price_tiers`",
                   # `openai/gpt-6-sol`'s from v1.774, below)` until v1.776 (row PRICE2b)
                   "a tier their rows did not carry to v1.773 (row PRICE2; `openai/gpt-6-sol`'s from v1.774 and the "
                   "other two's from v1.776, below)",
                   "v1.765's reason for that refusal",  # `do not carry (row PRICE2)` until v1.774 (row PRICE2a)
                   "give no batch rate in their text and state the same tier",
                   "`as_of` stay `2026.10.29` and `2026-10-29`, as v1.212 and v1.455 kept them on adding a tier",
                   "and the row holds them from v1.773, below",  # `which row P2c refreshes` until v1.773 (row P2c3)
                   "No packaged task is batchable",
                   "that same Anthropic page lists Haiku 5.5's batch rate for each of its two tiers",
                   "Stated limit: until the other rows carry batch rates, `cost_effective` weighs a batchable "
                   "task's three Anthropic rows at batch rates against every other row at standard rates",
                   "`anthropic/claude-sonnet-5.5` is ranked at 0.002 and `openai/gpt-6-sol` at 0.004",
                   "Each candidate's `price_kind` (5.1 v1.767) names the rate it was ranked at",
                   "are row BATCH1h.", "README's sentence on a batchable task, which states this limit too, is "
                   "row BATCH1g.",
                   "Tests: tests/test_bundled_batch_rates.py\n"):
        assert nine.count(phrase) == 1, phrase
    [line] = [x for x in nine.splitlines() if x.startswith("- v1.770 ")]
    assert line.isascii() and len(line.encode("utf-8")) <= 6000
    # right after the v1.428 bullet, the last of the models.json bullets, and before priors.json's line; from v1.773
    # (row P2c3) before 9 v1.773's bullet, the last of them
    lines = nine.splitlines()
    at = lines.index(line)
    assert lines[at - 1].startswith("- v1.428 ") and lines[at + 1].startswith("- v1.773 the `openai/gpt-5.6-sol` price ")
    # from v1.774 (row PRICE2a) v1.774's bullet follows v1.773's, and from v1.776 (row PRICE2b) v1.776's follows it
    assert lines[at + 2].startswith("- v1.774 the 272K tier on four OpenAI rows ")
    assert lines[at + 3].startswith("- v1.776 the 272K tier on the registry pair's two rows ")
    assert lines[at + 4].startswith("- v1.777 the bundled rows re-read ")  # from v1.777 (row P3d)
    assert lines[at + 5].startswith("- v1.778 a batch rate in the CLI ")  # from v1.778 (row BATCH1i)
    assert lines[at + 6].startswith("- v1.779 batch rates on a tiered row ")  # from v1.779 (row BATCH1h)
    assert lines[at + 7].startswith("- v1.780 batch rates on the `xai/grok-4.7` row ")  # from v1.780 (row BATCH1j)
    assert lines[at + 8].startswith("- v1.781 the `anthropic/claude-fable-5.2` row ")  # from v1.781 (row P3f)
    assert lines[at + 9].startswith("- v1.782 the `openai/gpt-6.2-sol` row ")  # from v1.782 (row P3g)
    assert lines[at + 10].startswith("- v1.783 the `openai/gpt-6.2-astra` and `openai/gpt-6.1-terra` rows ")  # v1.783
    assert lines[at + 11].startswith("- v1.784 the max input the fit rule does not hold ")  # from v1.784 (row DOC64)
    assert lines[at + 12].startswith("- v1.805 the two max inputs (row FIT2; ")  # from v1.805 (row FIT2)
    assert lines[at + 13].startswith("- v1.807 cache prices on the four untiered Anthropic rows ")  # from v1.807
    assert lines[at + 14].startswith("- `model_routing/data/priors.json`")


def test_the_4_1_and_5_2_sentences_v1_770_amends_stay_as_written():
    text = DESIGN.read_text(encoding="utf-8")
    four_one = text[text.index("### 4.1 Model and Registry"):text.index("### 4.2 Task")]
    assert four_one.count("The bundled models.json gains no batch rate in this version (row BATCH1c reads the vendor "
                          "pages).") == 1
    five_two = text[text.index("### 5.2 "):text.index("### 5.3 Choosing")]
    assert five_two.count("The bundled registry states no batch rate until row BATCH1c, so every packaged model keeps "
                          "its standard rates under `batch=True`.") == 1


def test_the_changelog_holds_v1_770_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_770_and_the_status_line_leads_with_it until row T131 (at v1.1134, review
    # iter-944 nit 1)
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()[:-1]  # from v1.771 (row BATCH1g) one line before the end
    assert changelog[-432].startswith("- v1.770 (2026-12-02): spec, data and tests (9, row BATCH1c). ")
    for words in ("`anthropic/claude-opus-5.5` (2, 10), `anthropic/claude-sonnet-5.5` (1, 5) and "
                  "`anthropic/claude-fable-5.1` (5, 25)", "(row PRICE2)",
                  "so across vendors a batchable task's ranking is one-sided, a stated limit (row BATCH1h)."):
        assert changelog[-432].count(words) == 1, words
    assert changelog[-432].endswith("`version` and `as_of` stay; every README transcript, decision and evidence file "
                                  "keeps its bytes.")
    assert changelog[-432].isascii() and len(changelog[-432].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.770 ") for line in changelog) == 1
    status = DESIGN.read_text(encoding="utf-8").splitlines()[2]
    # from v1.771 (row BATCH1g) its clause was second, right after v1.771's; from v1.774 (row PRICE2a) it ended the
    # line, and from v1.775 (row P2d) it has left it, so it is in CHANGELOG.md alone and v1.771's ended the line
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    assert "; v1.770, " not in status and "(row BATCH1c)" not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    # v1.765's clause (row BATCH1a) leaves the line for CHANGELOG.md alone, so v1.766's ended it, and from v1.771
    # (row BATCH1g) v1.766's has left it too, so v1.767's ended it
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and "; v1.766, " not in status
    assert status.isascii()


def test_the_readme_names_a_batchable_task_in_one_paragraph_of_the_production_section():
    # until v1.771 the README named no batchable task; row BATCH1g (5.2 v1.771) gives it one paragraph,
    # whose claims tests/test_batchable_readme.py checks
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    # from v1.804 (row BUDGET2d2) the paragraph on rate limits names a `batchable` task's share too
    assert text.count("batchable") == 3 and text.count("`\"batchable\": true`") == 1
    [paragraph] = [p for p in text.split("\n\n") if "`\"batchable\": true`" in p]
    assert paragraph.startswith("A task whose work can wait may set `\"batchable\": true`: ")
    assert text.index(paragraph) > text.index("\n## Running it in production\n")
    assert text.index(paragraph) < text.index("\n## Route each step of a workflow\n")
