"""DESIGN 5.2 v1.773 (row P2c3, review iter-653 should-fix 2): README's cost table and capability table checked cell by
cell against the packaged registry, which no test did before v1.773.

`## What the public evidence says (October 2026)` holds the expected list cost per call of the `faithfulness_judge`
example task on each packaged model, and its `### Default capability table` each model's family, prices and context
window beside the three leaderboards; a price refresh of model_routing/data/models.json that left either table behind
now fails here.
"""

from pathlib import Path

from model_routing import DATA_DIR, Registry, load_tasks

ROOT = Path(__file__).resolve().parents[1]
SECTION = "## What the public evidence says (October 2026)"
COST_HEAD = "| Model | USD per call | USD per 10,000 calls |"
CAPABILITY_HEAD = ("| Model | Family | USD per 1M in / out | Context | Terminal-Bench 4.0 (`code`) | GDPval-AA Elo "
                   "(`professional_writing`) | ARC-AGI-3 (`abstract_reasoning`) |")


def section():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    start = text.index("\n" + SECTION + "\n")
    return text[start:text.index("\n## ", start + 1)]


def table(head):
    """The body rows of the table led by ``head``, each a list of its cells."""
    lines = section().split("\n")
    at = lines.index(head)
    assert set(lines[at + 1].replace("|", "")) == {"-"}
    rows = []
    for line in lines[at + 2:]:
        if not line.startswith("| "):
            break
        rows.append([cell.strip() for cell in line.strip("|").split("|")])
    return rows


def packaged():
    return Registry.load(DATA_DIR / "models.json")


def number(value):
    """A price as the tables write it: no trailing zeros, no decimal point for a whole number."""
    return f"{value:.6f}".rstrip("0").rstrip(".")


def window(tokens):
    if tokens % 1_000_000 == 0:
        return f"{tokens // 1_000_000}M"
    if tokens >= 1_000_000:
        return f"{tokens / 1_000_000:g}M"
    return f"{tokens // 1_000}K"


def test_the_cost_table_names_each_packaged_model_once_at_its_cost():
    task = load_tasks(DATA_DIR / "example_tasks.json")["faithfulness_judge"]
    assert (task.expected_input_tokens, task.expected_output_tokens) == (3_000, 150)
    assert section().count("example task (3,000 input and 150 output tokens), from `model_routing/data/models.json`") == 1
    registry = packaged()
    order = [m.id for m in registry.models]
    rows = table(COST_HEAD)
    named = [model for row in rows for model in row[0].split(", ")]
    assert sorted(named) == sorted(order) and len(named) == len(set(named))
    costs = []
    for row in rows:
        models = row[0].split(", ")
        assert models == sorted(models, key=order.index), row  # models of one cost in file order
        each = {registry.get(m).cost(task.expected_input_tokens, task.expected_output_tokens) for m in models}
        assert len(each) == 1, row  # one cost per row
        [cost] = each
        assert row[1:] == [f"{cost:.6f}", f"{cost * 10_000:.2f}"], row
        costs.append(cost)
    # rising; two rows may hold one cost (`anthropic/claude-haiku-5.5` and `openai/gpt-6-luna`, each 0.000375, have a
    # row each, as before v1.773)
    assert costs == sorted(costs)


def test_the_cost_table_gives_gpt_5_6_sol_its_own_row_from_v1_773():
    rows = table(COST_HEAD)
    at = [row[0] for row in rows].index("openai/gpt-5.6-sol")
    assert rows[at] == ["openai/gpt-5.6-sol", "0.019500", "195.00"]  # 3,000 x 5 + 150 x 30 per 1M
    assert rows[at - 1] == ["anthropic/claude-opus-5.5", "0.015000", "150.00"]
    assert rows[at + 1] == ["anthropic/claude-fable-5.2, openai/gpt-6.2-astra", "0.030000", "300.00"]  # from v1.781
    # (row P3f): 3,000 x 8 + 150 x 40; from v1.783 (row P3h) with GPT-6.2 Astra, at the same prices
    assert rows[at + 2][1] == "0.037500"
    assert (3_000 * 5 + 150 * 30) / 1_000_000 == 0.0195


def test_the_capability_table_states_each_models_family_prices_and_context():
    registry = packaged()
    rows = table(CAPABILITY_HEAD)
    assert [row[0] for row in rows] == [m.id for m in registry.models]  # file order
    for row in rows:
        model = registry.get(row[0])
        assert row[1:4] == [model.family, f"{number(model.price_in)} / {number(model.price_out)}",
                            window(model.context_window)], row
    assert rows[[row[0] for row in rows].index("openai/gpt-5.6-sol")][2] == "5 / 30"


def test_the_dating_sentences_name_both_days():
    text = section()
    # v1.773's two days until v1.777 (row P3d, 10 v1.777), which reads every row again on 2026-12-03
    # from v1.781 (row P3f) the two sentences count thirteen rows, the Fable 5.2 row read on 2026-12-03 too, and from
    # v1.782 (row P3g) fourteen, the GPT-6.2 Sol row read that day as well, and from v1.783 (row P3h) sixteen, its
    # two rows read that day too
    assert text.count("(vendor list prices, each of the sixteen rows read from its vendor page on 2026-12-03):") == 1
    assert text.count("context windows from `models.json` (all sixteen rows, each read from its vendor page on "
                      "2026-12-03), and") == 1
    registry = packaged()
    assert {m.price_as_of for m in registry.models} == {"2026-12-03"} and len(registry.models) == 16


def test_the_helpers_read_the_formats_the_tables_use():
    assert [number(v) for v in (4.0, 0.1, 1.2, 30.0, 0.05)] == ["4", "0.1", "1.2", "30", "0.05"]
    assert [window(v) for v in (1_000_000, 1_050_000, 500_000)] == ["1M", "1.05M", "500K"]
