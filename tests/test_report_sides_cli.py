"""DESIGN 10 v1.926 (row DEL1ic, part DEL1ic1, 8.3 v1.923 and v1.925): `model-routing report --sides`.

From v1.923 `report(..., sides=True)` sums a pair call's four side token keys per row, and from v1.925, given a
registry, prices each side, but the CLI's `report` passed no `sides`, so a service that reads its log from the shell
saw a pair call's tokens and cost under its pair ID with no root and leaf split. From v1.926 `--sides` passes
`sides=True`: the text table gains five columns after those of `--anomalies` and before those of `--current-prices`,
and with `--current-prices` three more, v1.925's side costs. `--delegation` and `--opportunities` refuse it before any
path is read, and without it every output keeps its v1.925 bytes. Committed ahead of the code (v1.926 red commit):
every test below that passes `--sides`, or reads the help or the docs, fails on v1.925.
"""

import contextlib
import hashlib
import io
import json
from pathlib import Path

import pytest

from model_routing import Registry, main, report
from test_call_pair import FIRST
from test_report_deadline_cut import cli, write
from test_report_rate_limited import EXTRAS, executor_log, resolved
from test_report_sides import BYS, SIDE_KEYS, pair_log
from test_select_pair import LEAVES, PRICES, ROOTS

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
COST_KEYS = ["root_cost_usd", "leaf_cost_usd", "unpriced_pair_attempts"]
PRICE_COLUMNS = ["cost_at_current_prices_usd", "unpriced_attempts", "unpriced_models"]
PLAIN_COLUMNS = ["calls", "attempts", "errors", "invalid", "fallback_calls", "fallback_rate", "cost_usd",
                 "routing_cost_usd", "p50_ms", "p95_ms"]
MID = "r/strong+l/mid"
PLAIN = "l/cheap"  # the model the log's plain `.call` ran on
BULLET_10 = "  - v1.926 `report --log PATH --sides` (row DEL1ic, part DEL1ic1, 8.3 v1.923 and v1.925): "
NO_DASH = ("\u2013", "\u2014")


def pair_file(tmp_path):
    records, second, plain = pair_log()
    assert (second, plain) == (MID, PLAIN)
    return write(tmp_path / "pairs.jsonl", records)


def registry_file(tmp_path, drop=()):
    """The DEL1a fixture's models (tests/test_select_pair.py) as a models.json, less ``drop``."""
    rows = [{"id": m, "family": m.split("/")[1], "price_in": PRICES[m][0], "price_out": PRICES[m][1],
             "context_window": 100000} for m in ROOTS + LEAVES if m not in drop]
    path = tmp_path / "pairs-models.json"
    path.write_text(json.dumps({"version": "t", "as_of": "2026-11-26", "currency": "USD", "models": rows}),
                    encoding="utf-8")
    return str(path)


def table(out):
    """The header's names and each row's fields by its group, the dashes line left out."""
    lines = out.splitlines()
    assert set(lines[1]) <= {"-", " "}
    header = lines[0].split()
    return header, {line.split()[0]: dict(zip(header, line.split())) for line in lines[2:]}


def without(out, names):
    """``out`` with the columns ``names`` taken out of every line, the dashes line too."""
    lines = out.splitlines()
    header = lines[0].split()
    drop = {header.index(name) for name in names}
    return ["  ".join(f for i, f in enumerate(line.split()) if i not in drop) for line in lines]


def fields(row, names):
    return [row[name] for name in names]


# --- the table, by hand ------------------------------------------------------------------------------------------

def test_by_model_the_table_gains_the_five_columns_by_hand(tmp_path):
    code, out, err = cli(["report", "--log", pair_file(tmp_path), "--sides"])
    assert (code, err) == (0, "")
    header, rows = table(out)
    assert header == ["model"] + PLAIN_COLUMNS + SIDE_KEYS
    # FIRST: call-0's error attempt (0 in each count) and call-1's answer (1200, 300, 5000, 800); MID: call-0's answer
    assert fields(rows[FIRST], SIDE_KEYS) == ["2", "1200", "300", "5000", "800"]
    assert fields(rows[MID], SIDE_KEYS) == ["1", "1200", "300", "5000", "800"]
    assert fields(rows[PLAIN], SIDE_KEYS) == ["0", "0", "0", "0", "0"]
    assert list(rows) == [MID, FIRST, PLAIN]  # by descending cost_usd, as without the option


def test_by_task_and_by_tag_the_sums_are_over_the_group(tmp_path):
    log = pair_file(tmp_path)
    code, out, err = cli(["report", "--log", log, "--by", "task", "--sides"])
    assert (code, err) == (0, "")
    header, rows = table(out)
    assert header == ["task"] + PLAIN_COLUMNS + SIDE_KEYS
    assert fields(rows["t"], SIDE_KEYS) == ["3", "2400", "600", "10000", "1600"]
    code, out, err = cli(["report", "--log", log, "--by", "tag:team", "--sides"])
    header, rows = table(out)
    assert (code, err) == (0, "") and header[0] == "tag:team"
    assert fields(rows["a"], SIDE_KEYS) == ["3", "2400", "600", "10000", "1600"]
    assert fields(rows["b"], SIDE_KEYS) == ["0", "0", "0", "0", "0"]


def test_the_other_columns_keep_their_cells(tmp_path):
    log = pair_file(tmp_path)
    for extra in ([], ["--by", "task"], ["--by", "tag:team"], ["--by", "family"]):
        sides = cli(["report", "--log", log, "--sides"] + extra)
        plain = cli(["report", "--log", log] + extra)
        assert sides[0] == plain[0] == 0 and sides[2] == plain[2] == ""
        assert without(sides[1], SIDE_KEYS) == ["  ".join(line.split()) for line in plain[1].splitlines()]


# --- with --current-prices: v1.925's side costs ---------------------------------------------------------------

def test_with_current_prices_three_cost_columns_follow_the_five_by_hand(tmp_path):
    log, reg = pair_file(tmp_path), registry_file(tmp_path)
    code, out, err = cli(["report", "--log", log, "--sides", "--current-prices", reg])
    assert (code, err) == (0, "")
    header, rows = table(out)
    assert header == ["model"] + PLAIN_COLUMNS + SIDE_KEYS + COST_KEYS + PRICE_COLUMNS
    # USD per 1M: r/strong 10.0 and 30.0, so 1200 and 300 cost 0.012 + 0.009; l/mid 1.0 and 3.0, so 5000 and 800 cost
    # 0.005 + 0.0024; l/cheap 0.1 and 0.3, so 0.0005 + 0.00024; FIRST's error attempt adds 0.0 to each
    assert fields(rows[MID], COST_KEYS) == ["0.021000", "0.007400", "0"]
    assert fields(rows[FIRST], COST_KEYS) == ["0.021000", "0.000740", "0"]
    assert fields(rows[PLAIN], COST_KEYS) == ["0.000000", "0.000000", "0"]
    # v1.729's three still read the pair ID, which is no registry model, so they keep their cells
    assert fields(rows[MID], PRICE_COLUMNS) == ["n/a", "1", MID]
    assert fields(rows[FIRST], PRICE_COLUMNS) == ["n/a", "2", FIRST]
    assert fields(rows[PLAIN], PRICE_COLUMNS) == ["0.000160", "0", "-"]
    plain = cli(["report", "--log", log, "--current-prices", reg])
    assert without(out, SIDE_KEYS + COST_KEYS) == ["  ".join(line.split()) for line in plain[1].splitlines()]


def test_a_side_with_no_split_prints_n_a_and_counts_it(tmp_path):
    # l/cheap left out of the registry: FIRST splits no way, so its two costs are None and its 2 side records count
    log, reg = pair_file(tmp_path), registry_file(tmp_path, drop=("l/cheap",))
    code, out, err = cli(["report", "--log", log, "--sides", "--current-prices", reg])
    assert (code, err) == (0, "")
    _, rows = table(out)
    assert fields(rows[FIRST], COST_KEYS) == ["n/a", "n/a", "2"]
    assert fields(rows[MID], COST_KEYS) == ["0.021000", "0.007400", "0"]
    assert fields(rows[PLAIN], COST_KEYS + PRICE_COLUMNS) == ["0.000000", "0.000000", "0", "n/a", "1", PLAIN]


# --- --json -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("by", BYS)
def test_json_prints_report_s_rows_with_sides_for_each_by(tmp_path, by):
    log = pair_file(tmp_path)
    code, out, err = cli(["report", "--log", log, "--by", by, "--sides", "--json"])
    assert (code, err) == (0, "")
    records, _, _ = pair_log()
    assert json.loads(out) == json.loads(json.dumps(report(records, by=by, sides=True)))
    assert all(set(SIDE_KEYS) <= set(row) and not set(COST_KEYS) & set(row) for row in json.loads(out))


def test_json_with_current_prices_prints_the_three_cost_keys_too(tmp_path):
    log, reg = pair_file(tmp_path), registry_file(tmp_path)
    code, out, err = cli(["report", "--log", log, "--sides", "--current-prices", reg, "--json"])
    assert (code, err) == (0, "")
    records, _, _ = pair_log()
    rows = json.loads(out)
    assert rows == json.loads(json.dumps(report(records, sides=True, registry=Registry.load(reg))))
    by = {row["group"]: row for row in rows}
    assert [by[MID][k] for k in COST_KEYS] == [0.021, 0.0074, 0]
    assert [by[FIRST][k] for k in COST_KEYS] == [0.021, 0.00074, 0]
    keys = list(by[MID])
    assert keys[-11:] == SIDE_KEYS + COST_KEYS + PRICE_COLUMNS


# --- the columns' place with every option ---------------------------------------------------------------------

def test_with_every_option_the_five_come_after_anomalies_and_before_the_costs(tmp_path):
    log, reg = pair_file(tmp_path), registry_file(tmp_path)
    audits = tmp_path / "audits.jsonl"
    audits.write_text(json.dumps({"call_id": "call-1", "correct": True}) + "\n", encoding="utf-8")
    code, out, err = cli(["report", "--log", log, "--audits", str(audits), "--cache", "--shadow", "--anomalies",
                          "--current-prices", reg, "--sides"])
    assert (code, err) == (0, "")
    header, _ = table(out)
    assert header == (["model"] + PLAIN_COLUMNS
                      + ["audited_calls", "correct_calls", "cost_per_success_usd", "successes_per_100k_tokens"]
                      + ["cached_input_tokens", "cache_counted_input_tokens", "cache_hit_rate"]
                      + ["shadow_calls", "shadow_failed_calls", "shadow_cost_usd"]
                      + ["cache_miss_anomalies"] + SIDE_KEYS + COST_KEYS + PRICE_COLUMNS)


@pytest.mark.parametrize("extra", EXTRAS)
def test_with_each_option_the_option_s_output_gains_only_the_side_columns(tmp_path, extra):
    log, argv = pair_file(tmp_path), resolved(extra, tmp_path)
    sides = cli(["report", "--log", log, "--sides"] + argv)
    plain = cli(["report", "--log", log] + argv)
    assert sides[0] == plain[0] == 0 and sides[2] == plain[2] == ""
    added = SIDE_KEYS + (COST_KEYS if "--current-prices" in extra else [])
    assert without(sides[1], added) == ["  ".join(line.split()) for line in plain[1].splitlines()]


def test_the_rate_limited_line_still_follows_the_table(tmp_path):
    log = write(tmp_path / "mixed.jsonl", executor_log())
    code, out, err = cli(["report", "--log", log, "--sides"])
    assert (code, err) == (0, "") and out.endswith("\nrate_limited_calls by task: b 1, o 1\n")
    code, out, err = cli(["report", "--log", log, "--sides", "--json"])
    assert (code, err) == (0, "") and "rate_limited_calls by task" not in out and isinstance(json.loads(out), list)


# --- the refusals, before any path is read -----------------------------------------------------------------------

@pytest.mark.parametrize("argv, message", [
    (["--delegation", "--sides"], "error: --delegation reads mode records alone, so it takes no --sides\n"),
    (["--opportunities", "--sides"], "error: --opportunities groups by task alone, so it takes no --sides\n"),
    (["--delegation", "--current-prices", "missing.json", "--sides"],
     "error: --delegation reads mode records alone, so it takes no --current-prices\n"),
    (["--opportunities", "--current-prices", "missing.json", "--sides"],
     "error: --opportunities groups by task alone, so it takes no --current-prices\n"),
])
def test_delegation_and_opportunities_refuse_it_before_any_path_is_read(tmp_path, argv, message):
    code, out, err = cli(["report", "--log", str(tmp_path / "missing.jsonl")] + argv)
    assert (code, out, err) == (2, "", message)


def test_anomalies_still_limits_the_by(tmp_path):
    code, out, err = cli(["report", "--log", str(tmp_path / "missing.jsonl"), "--by", "family", "--anomalies",
                          "--sides"])
    assert (code, out) == (2, "") and err == ("error: --anomalies counts records that hold only a task and a model, "
                                              "so it takes no --by family\n")


# --- without the option: the v1.925 bytes ------------------------------------------------------------------------

# sha256 of f"{code}\n{stdout}\n{stderr}" for each run below, `cli` on 8.3 v1.923's pair log (REGISTRY the DEL1a
# fixture's models.json above), computed with the v1.925 package (f03e23f) before v1.926 changed the CLI
V1_925 = [
    ([], "691e03c1ea5d416752fa165643d30a16cc6752ea99701f718e0b73f255f7d4e1"),
    (["--json"], "4b4124f0c716d8b1374888048956b7ed68b4c4281f8bbbb38d478beda98af662"),
    (["--by", "task"], "573093749044ad9e2b65e6ca009bdad831761d8b0d2eb938a7dc8d3d7807cee4"),
    (["--by", "tag:team"], "71bd9c9de8440b3288696a747cce44442dfe751c875b19396f35f05e824c364e"),
    (["--by", "family"], "696d25dad2d2641f67d7b5b1c5fa81b3492a3f04b80bfaeb4d4b0b7e4994ec44"),
    (["--current-prices", "REGISTRY"], "7940e63ccf00c24a1a00c83bf308ac392674386055b999dc423a38465f0b71e1"),
    (["--current-prices", "REGISTRY", "--json"], "581c4b00d3b4b60d9017e7fad6d64283cec185e9d74382a231bbaeb4c2573400"),
    (["--by", "task", "--cache", "--shadow", "--anomalies"],
     "3388f21e2c8ffb2fb2583fd182f3c8326edb94b211683486c703ad3b629b31b2"),
    (["--opportunities"], "8c9bec770aedb6f9a0cd01ddc9ce0a4165a7e1e995bd3aff74579eb6a4dea2f6"),
    (["--delegation"], "28a497d99511cdf8d64d828fb02bc9c612a9d55cd20cc6e85179303e9c01120e"),
]


@pytest.mark.parametrize("extra, digest", V1_925)
def test_without_the_option_every_output_keeps_its_v1_925_bytes(tmp_path, extra, digest):
    reg = registry_file(tmp_path)
    argv = [reg if arg == "REGISTRY" else arg for arg in extra]
    code, out, err = cli(["report", "--log", pair_file(tmp_path)] + argv)
    assert hashlib.sha256(f"{code}\n{out}\n{err}".encode()).hexdigest() == digest
    assert "pair_attempts" not in out and "root_cost_usd" not in out


# --- the docs ------------------------------------------------------------------------------------------------------

def test_report_help_names_the_option():
    out = io.StringIO()
    with contextlib.redirect_stdout(out), pytest.raises(SystemExit) as stop:
        main(["report", "--help"])
    assert stop.value.code == 0 and "--sides" in out.getvalue()


def test_10_states_v1_926_after_v1_894_s_sub_bullet():
    design = DESIGN.read_text(encoding="utf-8")
    ten = design[design.index("## 10. "):design.index("## 11. ")]
    lines = ten.split("\n")
    [line] = [x for x in lines if x.startswith(BULLET_10)]
    at = lines.index(line)
    assert lines[at - 1].startswith("  - v1.894 the calls a whole-call deadline cut (row DEADLINE4, 8.3 v1.892): ")
    # from v1.939 (row REC3) v1.939's sub-bullet follows this one and ends the report bullet
    assert lines[at + 1].startswith("  - v1.939 the log file and line of a record `report` refuses (row REC3, ")
    assert lines[at + 2].startswith("- v1.612 `pairs --log PATH --out FILE ")
    for clause in ("passes `sides=True` to `report`",
                   "The text table gains five columns after `p95_ms`, after those of `--audits`, `--cache`, "
                   "`--shadow` and `--anomalies` when they are given and before those of `--current-prices`: "
                   "`pair_attempts`, `root_input_tokens`, `root_output_tokens`, `leaf_input_tokens` and "
                   "`leaf_output_tokens`, each an integer.",
                   "three more columns follow the five, before v1.729's three: `root_cost_usd` and `leaf_cost_usd` "
                   "with 6 decimals, `n/a` when None, and `unpriced_pair_attempts`, an integer.",
                   "`--json` prints every row with the five keys, and the three with `--current-prices`.",
                   "Any `--by` is allowed, as 8.3 v1.923 allows it, so `--anomalies` still limits it to `model` or "
                   "`task`.",
                   "`error: --delegation reads mode records alone, so it takes no --sides`",
                   "`error: --opportunities groups by task alone, so it takes no --sides`",
                   "v1.815's and v1.894's lines still follow the table as before",
                   "Without the option every output keeps its bytes, so every README transcript and evidence file is "
                   "unchanged.",
                   "Tests (tests/test_report_sides_cli.py)",
                   "Not in this version: README naming the option (row DEL1ic, part DEL1ic2)"):
        assert line.count(clause) == 1, clause
    assert design.count(BULLET_10) == 1
    assert "\n- `report --log PATH [--by KEY] [--json] [--audits PATH] [--cache] [--shadow] [--anomalies] " \
           "[--current-prices REGISTRY] [--sides]`\n" in design
    assert line.isascii() and not any(d in line for d in NO_DASH) and len(line.encode("utf-8")) <= 6_000


def test_8_3_v1_923_and_v1_925_point_to_10_v1_926():
    design = DESIGN.read_text(encoding="utf-8")
    eight3 = design[design.index("### 8.3 "):design.index("## 9. ")]
    assert eight3.count("a `report --sides` option and line in the CLI (row DEL1ic; from v1.926 `report --sides` "
                        "prints the five keys, 10 v1.926; pointer added at v1.926, row DEL1ic1); `opportunities` "
                        "reading the side keys (no row yet: ") == 1  # its reason from v1.929 (row DOC98)
    assert eight3.count("side cache counts (row DEL1k); a `report --sides` option and line in the CLI (row DEL1ic; "
                        "from v1.926 `report --sides --current-prices REGISTRY` prints the three keys, 10 v1.926; "
                        "pointer added at v1.926, row DEL1ic1); `opportunities` reading the side keys (no row "
                        "yet, for 8.3 v1.923's reason; ") == 1  # from v1.929 (row DOC98)


def test_the_changelog_holds_v1_926_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_holds_v1_926_and_its_clause_ends_the_status_line until v1.931 (row DOC101), whose
    # clause pushed it off
    # named test_the_changelog_holds_v1_926_and_its_clause_comes_second_in_the_status_line until v1.930 (row
    # PRICE1f), whose clause pushed v1.925's off
    # named test_the_changelog_ends_with_v1_926_and_the_status_line_leads_with_it until v1.927 (row DEL1ic2), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-277]
    assert last.startswith("- v1.926 (2026-12-12): spec, code and tests (8.3, 10, row DEL1i, part DEL1ic1). "
                           "`model-routing report --sides` passes `sides=True` to `report`")
    assert last.endswith("Without it every output keeps its bytes, and so does every README transcript.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and not any(d in last for d in NO_DASH)
    assert sum(line.startswith("- v1.926 ") for line in changelog) == 1
    assert changelog[-278].startswith("- v1.925 (2026-12-12): ")
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")
    assert "; v1.926, " not in status and "(row DEL1ic1)" not in status  # from v1.931 (row DOC101)
    # v1.926's clause pushed v1.921's (row ENSEMBLE4b) off, and v1.927's v1.922's (row ENSEMBLE4c); the line's last
    # clause is the one the endswith below names
    assert "; v1.922, " not in status
    assert "; v1.921, " not in status and "(row ENSEMBLE4b)" not in status
    assert status.count("; v1.") == 4 and status.isascii()
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)")
