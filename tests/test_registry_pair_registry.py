"""DESIGN 12.23 v1.775 (row P2d): the registry-pair scripts price the pair at `evidence/registry-pair/registry.json`.

Through v1.774 the converter, the delegation results script and both registry-pair research scripts read the bundled
`model_routing/data/models.json`, whose two rows the converter's `check_pair` requires to carry `pair.json`'s prices,
so a price refresh of that file failed the `evidence` workflow and would have moved the committed files. From v1.775
all four read a dated `registry.json` beside the converter, the pair's two rows as the bundled file held them at v1.774
(`as_of` 2026-10-29). These tests pin the file, the paths, the lines that name the price source, and that no script
under `evidence/` or `research/` reads the bundled file for a price; the cached-file tests of the five registry-pair
test files check that every number keeps its bytes.
"""

import importlib.util
import json
import re
from pathlib import Path

from model_routing import Registry

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "evidence" / "registry-pair"
REGISTRY = FOLDER / "registry.json"
CONVERT = FOLDER / "convert.py"
RESULTS = ROOT / "evidence" / "registry-pair-delegation" / "results.py"
RESEARCH = [ROOT / "research" / "registry_pair.py", ROOT / "research" / "registry_pair_delegation.py"]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SOL, LUNA = "openai/gpt-6.1-sol", "openai/gpt-6-luna"
ROWS = [  # the bundled file's order
    {"id": SOL, "family": "openai", "price_in": 2, "price_out": 10, "context_window": 1050000,
     "source": "https://platform.openai.com/docs/models/gpt-6.1-sol"},
    {"id": LUNA, "family": "openai", "price_in": 0.1, "price_out": 0.5, "context_window": 1050000,
     "source": "https://platform.openai.com/docs/models/gpt-6-luna"},
]
# a script names the bundled file when it holds one of these, the file's name, a path to it, the package's DATA_DIR,
# the CLI module (whose `--registry` defaults to the bundled file) or a read of the package's resources (review
# iter-662 should-fix 1); each that does is in NAMED with its reason and its number of such lines (nit 2)
BUNDLED = re.compile(r"models\.json|\"data\"\s*/\s*\"models|model_routing/data|DATA_DIR|model_routing\.cli|"
                     r"importlib\.resources")
READS = re.compile(r"\"data\"|model_routing/data|DATA_DIR|model_routing\.cli|importlib\.resources")
NAMED = {
    "evidence/autobench-2026/convert.py": ("its docstring and `--registry` help name the format of the registry it "
                                           "writes", 2),
    "evidence/autobench-2026/judges.py": ("its `--registry` help names the format of the registry convert.py writes", 1),
}


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def raw():
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def test_the_file_holds_the_two_rows_as_the_bundled_file_held_them_at_v1_774():
    data = raw()
    assert list(data) == ["as_of", "note", "models"]
    assert data["as_of"] == "2026-10-29"
    assert data["models"] == ROWS  # the bundled rows' order, keys and values, with no tier and no batch rate
    assert "2026-10-29" in data["note"] and "DESIGN 12.23" in data["note"]
    text = REGISTRY.read_text(encoding="utf-8")
    assert text == json.dumps(data, indent=2) + "\n"
    assert text.isascii() and "/Users/" not in text


def test_it_loads_as_a_registry_at_the_pair_s_prices():
    reg = Registry.load(REGISTRY)
    for row in ROWS:
        model = reg.get(row["id"])
        assert (model.price_in, model.price_out, model.context_window) == (row["price_in"], row["price_out"],
                                                                            row["context_window"])
        assert model.price_as_of == "2026-10-29" and not model.price_tiers
        assert model.batch_price_in is None and model.batch_price_out is None


def test_the_converter_passes_its_own_registry_against_the_pinned_pair_prices():
    cv = load(CONVERT, "registry_pair_convert_for_registry_tests")
    # pair.json's prices at the pinned revision (decimal strings, as the release writes them; 12.23)
    pair = {"format": cv.PAIR_FORMAT, "arms": {"cheap": {"model": "gpt-6-luna"}, "strong": {"model": "gpt-6.1-sol"}},
            "prices_usd_per_million": {"gpt-6-luna": {"input": "0.10", "output": "0.50"},
                                       "gpt-6.1-sol": {"input": "2.00", "output": "10.00"}}}
    assert cv.check_pair(pair, raw()) == {"cheap": LUNA, "strong": SOL}


def test_every_script_names_it():
    assert load(CONVERT, "registry_pair_convert_for_registry_paths").REGISTRY == REGISTRY
    assert load(RESULTS, "registry_pair_delegation_results_for_registry_paths").REGISTRY == REGISTRY
    rp = load(RESEARCH[0], "research_registry_pair_for_registry_paths")
    assert rp.REGISTRY == "evidence/registry-pair/registry.json" and (ROOT / rp.REGISTRY) == REGISTRY
    assert "RP.REGISTRY" in RESEARCH[1].read_text(encoding="utf-8")


def test_no_registry_pair_script_names_the_bundled_file():
    for path in [CONVERT, RESULTS] + RESEARCH:
        assert not BUNDLED.search(path.read_text(encoding="utf-8")), path.name


def test_no_evidence_or_research_script_reads_the_bundled_file_for_a_price():
    named = {}
    for top in ("evidence", "research"):
        for path in sorted((ROOT / top).rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            lines = [line for line in text.split("\n") if BUNDLED.search(line)]
            if lines:
                named[path.relative_to(ROOT).as_posix()] = lines
    assert sorted(named) == sorted(NAMED), sorted(named)
    for name, lines in named.items():  # each mention names a registry the script writes, never one it reads
        assert len(lines) == NAMED[name][1], (name, lines)
        for line in lines:
            assert "write" in line and not READS.search(line), (name, line)


DOC_LINES = [
    (FOLDER / "README.md", "This folder holds the converter, `convert.py`, and the prices it checks the pair "
     "against, [registry.json](registry.json); "),
    (FOLDER / "README.md", "the converter refuses the files unless each arm is in `registry.json` as `openai/<model>` "
     "at those prices (DESIGN 12.23), the two rows as their vendor's pages stated them on 2026-10-29. "),
    (FOLDER / "RESULTS.md", "USD per million input and output tokens in `registry.json`, as their vendor's pages "
     "stated them on 2026-10-29"),
    (ROOT / "evidence" / "registry-pair-delegation" / "RESULTS.md", "the models' list prices are the converter's "
     "registry, `evidence/registry-pair/registry.json`, as their vendor's pages stated them on 2026-10-29;"),
    (ROOT / "evidence" / "registry-pair-delegation" / "README.md", "It holds no registry: the script prices both "
     "models at the converter's [registry.json](../registry-pair/registry.json), as their vendor's pages stated them "
     "on 2026-10-29, whose two rows the converter requires to carry the release's prices."),
    # the notes' date in a code span, since tests/test_research_registry_pair_delegation.py finds a prose number
    # outside the Results block and every span stray
    (ROOT / "research" / "registry-pair.md", "the script checks that each is in `evidence/registry-pair/registry.json`, "
     "the two rows at their `2026-10-29` prices, as `openai/<model>` at the pair's input and output prices"),
    (ROOT / "research" / "registry-pair-delegation.md", "that script's `check_pair` checks that each arm is in "
     "`evidence/registry-pair/registry.json`, the two rows at their `2026-10-29` prices, as `openai/<model>` at the "
     "pair's input and output prices"),
]


def test_each_doc_names_the_file_and_dates_its_prices():
    for path, phrase in DOC_LINES:
        text = path.read_text(encoding="utf-8")
        assert text.count(phrase) == 1, (path.name, phrase)
        assert "models.json" not in text, path.name


def test_the_spec_states_it():
    design = DESIGN.read_text(encoding="utf-8")
    bullets = [line for line in design.split("\n") if line.startswith("- Registry (v1.775, row P2d): ")]
    assert len(bullets) == 1
    assert design.index("\n### 12.23 ") < design.index(bullets[0]) < design.index("\n### 12.24 ")
    for phrase in ("`REGISTRY` is `evidence/registry-pair/registry.json`", "`as_of` is `2026-10-29`",
                   "`openai/gpt-6.1-sol` 2 and 10 and `openai/gpt-6-luna` 0.1 and 0.5",
                   "(13.17 refuses a tiered model)", "`tests/test_registry_pair_registry.py`"):
        assert phrase in bullets[0], phrase
    section = design[design.index("\n### 12.23 "):design.index("\n### 12.24 ")]
    assert "this checkout's `model_routing/data/models.json`, reads" not in section
    assert "and parsed `models.json`:" not in section
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert sum(line.startswith("- v1.775 ") for line in changelog) == 1
    assert changelog[-5].startswith("- v1.775 (2026-12-02): spec, data, code, docs and tests (12.22, 12.23, 12.24, "
                                    "13.17, row P2d). ")
    status = design.splitlines()[2]
    # from v1.776 (row PRICE2b) its clause is second, right after v1.776's
    assert status.startswith("Status: v1.779, 2026-12-03 (v1.779, ")
    assert status.count("(row PRICE2b); v1.775, spec, data, code, docs and tests: the registry-pair "
                        "converter, its delegation results and the two registry-pair notes read "
                        "`evidence/registry-pair/registry.json`, ") == 1
    # from v1.779 (row BATCH1h) the Status line keeps five versions and drops v1.774's, so v1.775's ends it
    assert "; v1.774, " not in status and status.endswith("(row P2d); earlier versions are in CHANGELOG.md)")
