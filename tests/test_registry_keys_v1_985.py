"""DESIGN 4.1 v1.985 (row REG3, SCOUT iter 930; 4.1 v1.581, 9): a row key close to a read key is refused.

To v1.984 `Registry.load` ignored every key of a row that it does not read, but for an hourly key on a list row
(v1.581), so on the demo's files a `scope_tasks` written `scope_task` or `scopeTasks` left `demo/atlas-mid` routable
and picked by `select --flavor cost_effective`, exit 0, where the key meant drops it for `demo/birch-pro`, and a
`price_tier` list was read as no tiers. From v1.985 a key that is none of the 31 keys the loader reads is refused when
`difflib.get_close_matches(key, keys, n=1, cutoff=0.8)` finds one, naming both; any other extra key, such as
`source` or `notes`, is still ignored, and `variant` held as `null`, as `dataclasses.asdict` writes it, is not
refused. Committed ahead of the code (v1.985 red commit).

From v1.986 (row TASK2) v1.986's CHANGELOG line follows v1.985's, its Status clause leading, so the Status test
says v1.985's clause comes second.
"""

import contextlib
import dataclasses
import difflib
import hashlib
import io
import json
import re
from pathlib import Path

import pytest

from model_routing.cli import main
from model_routing.demo import run_demo
from model_routing.registry import Model, Registry

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
REGISTRY_PY = ROOT / "model_routing" / "registry.py"
NO_DASH = ("\u2013", "\u2014")
MARK = "(restated at v1.985, row REG3)"
DEMO_TASK = "demo_faithfulness_judge"
MID = "demo/atlas-mid"
READ = ("aliases", "base_model", "batch_price_cache_write", "batch_price_cached_in", "batch_price_in",
        "batch_price_out", "cache_ttl_s", "context_window", "deployment", "family", "id", "input_cost_share",
        "max_input_tokens", "price_as_of", "price_cache_write", "price_cached_in", "price_in", "price_out",
        "price_tiers", "price_valid_until", "pricing_basis", "regions", "rpm_limit", "scope_tasks",
        "tokens_per_hour_in", "tokens_per_hour_out", "tpm_limit", "usd_per_hour", "utilization", "variants",
        "zero_data_retention")
SLIPS = {"scope_task": "scope_tasks", "scopeTasks": "scope_tasks", "price_tier": "price_tiers",
         "price_inn": "price_in", "contextwindow": "context_window", "region": "regions", "alias": "aliases",
         "famly": "family"}
VALUES = {"scope_tasks": ["some_other_task"], "price_tiers": [{"above_input_tokens": 100, "price_in": 9.0,
                                                               "price_out": 9.0}],
          "price_in": 3.0, "context_window": 1000, "regions": ["eu"], "aliases": {"p": "x"}, "family": "x"}
FAR = ("source", "notes", "note", "comment", "url", "provider", "license", "description", "name", "price", "tier",
       "scope", "context", "window", "deploy")
BASE = {"id": "x/m", "family": "x", "price_in": 1.0, "price_out": 2.0, "context_window": 200000}
REGISTRIES = {"model_routing/data/models.json": 16, "tests/pinned_models.json": 12,
              "evidence/llmrouterbench-delegation/registry.json": 8, "evidence/longtail-swe/registry.json": 4,
              "evidence/registry-pair/registry.json": 2, "evidence/response-bank-delegation/registry.json": 5,
              "evidence/tau2-bench-delegation/registry.json": 3}
NOT_REGISTRIES = {"evidence/tau2-bench/prices.json": ": 'price_out'",
                  "evidence/routerbench/outage.json": ": a model row must be an object, got str",
                  "evidence/routerbench/rate-limits.json": ": a model row must be an object, got str",
                  "evidence/llmrouterbench/rate-limits.json": ": a model row must be an object, got str"}


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def write(tmp_path, rows, name="models.json"):
    path = tmp_path / name
    path.write_text(json.dumps({"models": rows}), encoding="utf-8")
    return path


def refusal(path, row, key, meant):
    return f"{path}: invalid model row {row!r}: unknown key {key!r}, did you mean {meant!r}?"


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    return out


def demo_registry_with(demo, tmp_path, key, value):
    raw = json.loads((demo / "models.json").read_text(encoding="utf-8"))
    rows = [r for r in raw["models"] if r["id"] == MID]
    assert len(rows) == 1
    rows[0][key] = value
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path, rows[0]


def select(demo, registry):
    return run(["select", DEMO_TASK, "--flavor", "cost_effective", "--registry", str(registry), "--tasks",
                str(demo / "tasks.json"), "--stats", str(demo / "stats.json"), "--json"])


@pytest.mark.parametrize("in_place", [False, True], ids=["beside", "in_place"])
@pytest.mark.parametrize("slip", sorted(SLIPS))
def test_a_slip_of_a_read_key_is_refused_naming_the_key_meant(tmp_path, slip, in_place):
    meant = SLIPS[slip]
    row = dict(BASE)
    if in_place:
        row.pop(meant, None)
    row[slip] = VALUES[meant]
    path = write(tmp_path, [row])
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value) == refusal(path, row, slip, meant)


@pytest.mark.parametrize("slip", sorted(SLIPS))
def test_select_prints_the_refusal_on_one_error_line_and_exits_2(demo, tmp_path, slip):
    meant = SLIPS[slip]
    path, row = demo_registry_with(demo, tmp_path, slip, VALUES[meant])
    code, out, err = select(demo, path)
    assert (code, out, err) == (2, "", f"error: {refusal(path, row, slip, meant)}\n")


def test_the_probe_s_scope_slip_no_longer_picks_the_scoped_model(demo, tmp_path):
    code, out, err = select(demo, demo / "models.json")
    assert (code, err, json.loads(out)["primary"]) == (0, "", MID)
    path, _ = demo_registry_with(demo, tmp_path, "scope_tasks", ["some_other_task"])
    code, out, err = select(demo, path)
    # from v1.1128 (row SCOPE3, DESIGN 4.1 v1.1128) select names the entry, which matches no task of the demo's file
    line = (f"warning: model {MID!r}: scope_tasks entry 'some_other_task' matches no task or declared slice in "
            f"{demo / 'tasks.json'}\n")
    assert (code, err, json.loads(out)["primary"]) == (0, line, "demo/birch-pro")
    for slip in ("scope_task", "scopeTasks"):
        path, row = demo_registry_with(demo, tmp_path, slip, ["some_other_task"])
        code, out, err = select(demo, path)
        assert (code, out) == (2, "") and "did you mean 'scope_tasks'?" in err and MID not in out


@pytest.mark.parametrize("key", FAR)
def test_a_key_far_from_every_read_key_is_still_ignored(tmp_path, key):
    assert difflib.get_close_matches(key, READ, n=1, cutoff=0.8) == []
    plain = Registry.load(write(tmp_path, [BASE], "plain.json"))
    loaded = Registry.load(write(tmp_path, [dict(BASE, **{key: "kept out"})]))
    assert loaded.models == plain.models


def test_the_ratio_at_the_cutoff_is_close_and_below_it_is_not(tmp_path):
    assert difflib.SequenceMatcher(None, "pricing", "price_in").ratio() == 0.8
    row = dict(BASE, pricing="list")
    path = write(tmp_path, [row])
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value) == refusal(path, row, "pricing", "price_in")
    assert difflib.SequenceMatcher(None, "price", "price_in").ratio() < 0.8
    assert len(Registry.load(write(tmp_path, [dict(BASE, price="list")], "below.json"))) == 1
    ratios = {slip: difflib.SequenceMatcher(None, slip, meant).ratio() for slip, meant in SLIPS.items()}
    assert min(ratios, key=ratios.get) == "alias" and round(ratios["alias"], 3) == 0.833


def test_the_first_close_key_in_row_order_is_named_before_any_other_check(tmp_path):
    row = dict(BASE, region=["eu"], alias={"p": "x"})
    path = write(tmp_path, [row])
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value) == refusal(path, row, "region", "regions")
    row = {"id": "x/m", "famly": "x", "price_in": float("nan"), "price_out": 2.0, "context_window": -1}
    path = write(tmp_path, [row], "nan.json")
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value) == refusal(path, row, "famly", "family")
    with pytest.raises(ValueError, match=r": a model row must be an object, got str$"):
        Registry.load(write(tmp_path, ["x/m"], "str.json"))


def test_variant_as_null_round_trips_and_a_variants_object_under_it_is_refused(tmp_path):
    registry = Registry.load(write(tmp_path, [dict(BASE, scope_tasks=["t"], regions=["eu"]), dict(BASE, id="x/n")]))
    rows = [dataclasses.asdict(m) for m in registry.models]
    assert all(r["variant"] is None for r in rows)
    assert Registry.load(write(tmp_path, rows, "back.json")).models == registry.models
    row = dict(BASE, variant={"high": {"reasoning_effort": "high"}})
    path = write(tmp_path, [row], "variant.json")
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value) == refusal(path, row, "variant", "variants")
    with_variants = Registry.load(write(tmp_path, [dict(BASE, variants={"high": {"reasoning_effort": "high"}})],
                                        "variants.json"))
    assert [m.id for m in with_variants.models] == ["x/m", "x/m@high"]
    assert [f.name for f in dataclasses.fields(Model) if f.name not in READ] == ["variant"]


def test_the_row_keys_are_the_keys_the_module_reads():
    from model_routing import registry as module
    source = REGISTRY_PY.read_text(encoding="utf-8")
    found = set(re.findall(r'\brow\.get\("([a-z_]+)"', source)) | set(re.findall(r'\brow\["([a-z_]+)"\]', source))
    found |= set(re.findall(r'"([a-z_]+)" in row\b', source))
    found |= set(module._HOUR_KEYS) | set(module._CACHE_PRICES) | set(module._BATCH_PRICES)
    assert sorted(found) == list(READ) and len(READ) == 31
    assert sorted(module._ROW_KEYS) == list(READ) and len(set(module._ROW_KEYS)) == len(module._ROW_KEYS)
    assert module._NEAR_KEY == 0.8
    assert [difflib.get_close_matches(k, module._ROW_KEYS, n=1, cutoff=module._NEAR_KEY) for k in ("source", "notes")] == [[], []]


def test_every_committed_registry_file_loads_and_the_other_four_keep_their_words():
    for name, count in REGISTRIES.items():
        raw = json.loads((ROOT / name).read_text(encoding="utf-8"))
        assert {k for r in raw["models"] for k in r} - set(READ) <= {"source", "notes"}, name
        assert len(Registry.load(ROOT / name)) == count, name
    for name, tail in NOT_REGISTRIES.items():
        with pytest.raises(ValueError) as caught:
            Registry.load(ROOT / name)
        assert str(caught.value).startswith(f"{ROOT / name}: invalid model row ") and str(caught.value).endswith(tail)
        assert "unknown key" not in str(caught.value), name


def test_the_docstring_names_the_new_refusal():
    doc = " ".join(Registry.load.__doc__.split())  # the docstring's words, its line breaks read as spaces
    assert doc.count("Extra keys of a row are ignored, but for an hourly key on a list row (DESIGN 4.1 v1.581) and "
                     "a key close to one it reads (4.1 v1.985).") == 1


def section(start, end):
    text = DESIGN.read_text(encoding="utf-8")
    i = text.index("\n" + start) + 1
    return text[i:text.index("\n" + end, i) + 1]


R581 = ("; from v1.985 a key close to a key the loader reads is refused too, by v1.985 below, so this is no longer "
        "the one exception " + MARK)
R9 = ("; from v1.985 an extra key close to a key `Registry.load` reads, such as `scope_task`, is refused naming the "
      "key it is close to (4.1 v1.985) " + MARK)


def test_the_restated_clauses_end_their_lines_and_the_rest_keeps_its_v1_984_bytes():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    pins = (("- v1.581 `Registry.load` reads the optional `pricing_basis` key of a row", R581, 1332,
             "8d6367b6379b68416261805186b9183e12a2a3b40e7c854ab5ae9688abfb42eb"),
            ("- `model_routing/data/models.json`: ", R9, 838,
             "2f90d1efa45a67e33d0a25dd622cc8fed15a76a4e26198e762b20edb7bf69198"))
    for head, clause, size, digest in pins:
        found = [x for x in lines if x.startswith(head)]
        assert len(found) == 1 and found[0].endswith(clause)
        kept = found[0][:-len(clause)].encode("utf-8")
        assert len(kept) == size and hashlib.sha256(kept).hexdigest() == digest
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 2
    assert section("### 4.1 ", "### 4.2 ").count(MARK) == 1 and section("## 9. ", "## 10. ").count(MARK) == 1


def test_design_4_1_holds_v1_985_right_before_v1_1100():
    # named test_design_4_1_ends_with_v1_985 until v1.1100 (row FAM1), whose item follows v1.985's
    lines = section("### 4.1 ", "### 4.2 ").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.985 a row key close to a read key is refused (row REG3, SCOUT iter 930; 4.1 v1.581, 9): ")]
    assert len(head) == 1
    head = head[0]
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:head + 11] if x.startswith("  - ")]
    assert subs == ["Rule", "`variant`", "Messages", "Commands", "No major version", "Not in this version",
                    "Unchanged", "Restated in place", "Code", "Tests (tests/test_registry_keys_v1_985.py)"]
    # v1.1100 (row FAM1) ends 4.1 from then, its item right after v1.985's Tests sub-bullet
    assert lines[head + 1 + len(subs)].startswith("- v1.1100 a model's family is a non-empty string ")
    assert lines[head - 1].startswith("- v1.976 base prices and window checked (row PRICE3; ")
    body = "\n".join(lines[head:head + 1 + len(subs)])
    for word in ("`select demo_faithfulness_judge --flavor cost_effective` picks `demo/atlas-mid`",
                 "the pick is `demo/birch-pro`", "left it routable and picked, exit 0 and no warning",
                 "`difflib.get_close_matches(key, keys, n=1, cutoff=0.8)`", "the lowest `alias` at 0.833",
                 "neither `source` nor `notes`", "the package stays standard-library only (3)",
                 "`... unknown key 'scope_task', did you mean 'scope_tasks'?`",
                 "`<path>: invalid model row <row!r>: unknown key '<key>', did you mean '<read key>'?`",
                 "before any other check of the row", "`pricing` for one (0.8 to `price_in`)",
                 "a price tier object's keys (v1.212)", "keeps its 93 names", "marked restated at v1.985, row REG3",
                 "`_check_keys(row)`", "`_ROW_KEYS`, a tuple of that module", "`_NEAR_KEY`", "(v1.586)"):
        assert body.count(word) == 1, word
    for slip, meant in SLIPS.items():
        assert f"`{slip}`" in body and f"`{meant}`" in body
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body and MARK not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:head + 1 + len(subs)])


def test_the_spec_examples_are_what_the_code_gives(tmp_path):
    row = dict(BASE, scope_task=["t"])
    path = write(tmp_path, [row])
    with pytest.raises(ValueError) as caught:
        Registry.load(path)
    assert str(caught.value).endswith(": unknown key 'scope_task', did you mean 'scope_tasks'?")
    assert [difflib.get_close_matches(s, READ, n=1, cutoff=0.8) for s in SLIPS] == [[m] for m in SLIPS.values()]


LINE = (
    "- v1.985 (2026-12-15): spec, code and tests (4.1, row REG3, SCOUT iter 930). `Registry.load` refuses a row key "
    "it does not read when `difflib.get_close_matches` at a cutoff of 0.8 finds a key it reads, naming both, so a "
    "misspelt `scope_tasks` no longer leaves a scoped model routable for every task. Every committed registry file "
    "loads as at v1.984, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.985, spec, code and tests: a registry row key that `Registry.load` does not read but that `difflib` finds "
    "close to one it reads, such as `scope_task` or `price_tier`, is refused naming the key it is close to, so a "
    "misspelt scope or price tier no longer loads as absent with exit 0 (row REG3)")


def test_the_changelog_holds_v1_985_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_985_and_the_status_line_leads_with_it until v1.986 (row TASK2),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_985_and_its_clause_comes_second_in_the_status_line until v1.989 (row DOC108),
    # whose clause pushed v1.984's off, so v1.985's was the line's last, and
    # test_the_changelog_holds_v1_985_and_its_clause_ends_the_status_line until v1.990 (row CAL1), whose clause
    # pushed v1.985's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-220] == LINE
    assert changelog[-221].startswith("- v1.984 (2026-12-15): ")
    assert sum(x.startswith("- v1.985 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.985, " not in status and "(row REG3)" not in status and CLAUSE not in status  # from v1.990
    assert "; v1.980, " not in status and "(row LOG7)" not in status  # v1.985's clause pushed v1.980's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
