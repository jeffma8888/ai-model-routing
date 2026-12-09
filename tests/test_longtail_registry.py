"""DESIGN 12.25 v1.772 (row P2c2): the Longtail-SWE scripts price their runs at `evidence/longtail-swe/registry.json`.

Through v1.771 the converter and the delegation results script read the bundled `model_routing/data/models.json`,
so a price refresh of that file moved the committed Longtail-SWE files and three research notes. From v1.772 both
read a dated `registry.json` beside the converter, the four models' rows as the bundled file held them at v1.771
(`as_of` 2026-10-29), and the four research scripts read it through the converter's `REGISTRY`. These tests pin
the file, the two paths, that no script names the bundled file, and the lines that name the price source; the
cached-file tests of the six files that rebuild a committed file check that every number keeps its bytes.
"""

import importlib.util
import json
import re
from pathlib import Path

from model_routing import Registry

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "evidence" / "longtail-swe"
REGISTRY = FOLDER / "registry.json"
CONVERT = FOLDER / "convert.py"
RESULTS = ROOT / "evidence" / "longtail-swe-delegation" / "results.py"
RESEARCH = [ROOT / "research" / f"longtail_{n}.py" for n in ("per_call", "pool", "runs", "delegation")]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
OPUS, LUNA, SOL56, SOL61 = "anthropic/claude-opus-5.5", "openai/gpt-5.6-luna", "openai/gpt-5.6-sol", "openai/gpt-6.1-sol"
ROWS = [
    {"id": OPUS, "family": "anthropic", "price_in": 4, "price_out": 20, "context_window": 1000000,
     "source": "https://platform.claude.com/docs/en/about-claude/pricing"},
    {"id": SOL61, "family": "openai", "price_in": 2, "price_out": 10, "context_window": 1050000,
     "source": "https://platform.openai.com/docs/models/gpt-6.1-sol"},
    {"id": SOL56, "family": "openai", "price_in": 4, "price_out": 20, "context_window": 1050000,
     "source": "https://platform.openai.com/docs/models/gpt-5.6-sol", "price_valid_until": "2026-11-21",
     "notes": "promotional price, stated through at least 2026-11-21"},
    {"id": LUNA, "family": "openai", "price_in": 0.2, "price_out": 1.2, "context_window": 1050000,
     "source": "https://platform.openai.com/docs/models/gpt-5.6-luna"},
]


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def raw():
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def test_the_file_holds_the_four_rows_as_the_bundled_file_held_them_at_v1_771():
    data = raw()
    assert list(data) == ["as_of", "note", "models"]
    assert data["as_of"] == "2026-10-29"
    assert data["models"] == ROWS  # the bundled rows' order, keys and values, without opus's v1.770 batch rates
    assert "2026-10-29" in data["note"] and "DESIGN 12.25" in data["note"]
    text = REGISTRY.read_text(encoding="utf-8")
    assert text == json.dumps(data, indent=2) + "\n"
    assert text.isascii() and "/Users/" not in text


def test_it_loads_as_a_registry_at_those_prices_and_windows():
    reg = Registry.load(REGISTRY)
    for row in ROWS:
        model = reg.get(row["id"])
        assert (model.price_in, model.price_out, model.context_window) == (row["price_in"], row["price_out"],
                                                                            row["context_window"])
        assert model.price_as_of == "2026-10-29"
        assert model.batch_price_in is None and model.batch_price_out is None


def test_both_scripts_name_it():
    assert load(CONVERT, "longtail_convert_for_registry_tests").REGISTRY == REGISTRY
    assert load(RESULTS, "longtail_delegation_results_for_registry_tests").REGISTRY == REGISTRY


def test_no_script_names_the_bundled_file():
    for path in [CONVERT, RESULTS] + RESEARCH:
        text = path.read_text(encoding="utf-8")
        assert "models.json" not in text, path.name
        assert not re.search(r'"data"\s*/\s*"models', text), path.name
    for path in RESEARCH:  # each reads the converter's REGISTRY
        assert "CONVERT.REGISTRY" in path.read_text(encoding="utf-8"), path.name


def test_the_pool_labels_the_four_rows_registry_json():
    pool = load(RESEARCH[1], "longtail_pool_for_registry_tests")
    reg = pool.registry()
    for row in ROWS:
        assert pool.price_of(row["id"], reg) == (row["price_in"], row["price_out"], "registry.json")
    note = (ROOT / "research" / "longtail-pool.md").read_text(encoding="utf-8")
    own = [line for line in note.split("\n") if line.endswith("  registry.json")]
    assert [line.split()[0] for line in own] == sorted(r["id"] for r in ROWS)
    # the one mention left is the package's file, where a cache price would have to land first, never a price source
    assert note.count("models.json") == 1
    assert note.count("needs a cache price in `models.json` for the registry models first, a package change") == 1


DOC_LINES = [
    (FOLDER / "README.md", "This folder holds the converter, `convert.py`, and the prices it reads, "
     "[registry.json](registry.json); "),
    (FOLDER / "README.md", "with their prices in USD per million input and output tokens from `registry.json`, "
     "as their vendors' pages stated them on 2026-10-29, and the issues each resolves at run 0"),
    (FOLDER / "RESULTS.md", "USD per million input and output tokens in `registry.json`, as their vendors' pages "
     "stated them on 2026-10-29"),
    (ROOT / "evidence" / "longtail-swe-delegation" / "RESULTS.md", "the models' list prices are the converter's "
     "registry, `evidence/longtail-swe/registry.json`, as their vendors' pages stated them on 2026-10-29;"),
    (ROOT / "evidence" / "longtail-swe-delegation" / "RESULTS.md", "is tried as the parent, at the registry's "
     "2026-10-29 prices, "),
    (ROOT / "evidence" / "longtail-swe-delegation" / "README.md", "It holds no registry: the script prices the four "
     "models at the converter's [registry.json](../longtail-swe/registry.json), as their vendors' pages stated them "
     "on 2026-10-29, whose rows the converter prices the runs with."),
]


def test_each_doc_names_the_file_and_dates_its_prices():
    for path, phrase in DOC_LINES:
        text = path.read_text(encoding="utf-8")
        assert text.count(phrase) == 1, (path.name, phrase)
        assert "models.json" not in text, path.name


def test_the_spec_states_it():
    design = DESIGN.read_text(encoding="utf-8")
    bullets = [line for line in design.split("\n") if line.startswith("- Registry (v1.772, row P2c2): ")]
    assert len(bullets) == 1
    assert design.index("\n### 12.25 ") < design.index(bullets[0]) < design.index("\n### 12.26 ")
    for phrase in ("`REGISTRY` is `evidence/longtail-swe/registry.json`", "`as_of` is `2026-10-29`",
                   "`openai/gpt-5.6-sol` 4 and 20", "since no Longtail-SWE route is batchable",
                   "`tests/test_longtail_registry.py`"):
        assert phrase in bullets[0], phrase
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert sum(line.startswith("- v1.772 ") for line in changelog) == 1
    assert changelog[-111].startswith("- v1.772 (2026-12-02): spec, data, code, docs and tests (12.22, 12.25, 12.26, "
                                    "13.18, row P2c, part P2c2). ")
    # from v1.773 (row P2c3) its clause was second, right after v1.773's
    assert design.splitlines()[2].startswith("Status: v1.882, 2026-12-09 (v1.882, ")
    # from v1.777 (row P3d) the Status line keeps five versions and drops v1.772's clause, which CHANGELOG.md keeps
    assert "; v1.772, " not in design.splitlines()[2]
    assert design.splitlines()[2].endswith("(row DEADLINE1b2); earlier versions are in CHANGELOG.md)")
