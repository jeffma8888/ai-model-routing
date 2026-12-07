"""DESIGN 10 v1.778 (row BATCH1i): the candidate table of ``select`` and ``select-pair`` names each candidate's
``price_kind`` when some candidate is priced at batch rates, and keeps its bytes otherwise.

The task is the packaged ``faithfulness_judge`` (3,000 input and 150 output tokens) copied as ``probe`` with
``"batchable": true`` and as ``probe_std`` without it, on the bundled models.json, whose three Anthropic rows
``anthropic/claude-opus-5.5``, ``claude-sonnet-5.5`` and ``claude-fable-5.1`` carry batch rates (9 v1.770): at
those 3,000 and 150 tokens Opus 5.5 is 3000 * 2 / 1e6 + 150 * 10 / 1e6 = 0.0075 at its batch 2 and 10 and 0.015 at
its standard 4 and 20, Sonnet 5.5 0.00375 (1 and 5) against 0.0075 (2 and 10), and Fable 5.1 0.01875 (5 and 25)
against 0.0375 (10 and 50); every other row has no batch rate and the same cost on both tasks.
"""
import hashlib
import json
from datetime import date
from pathlib import Path

import pytest

from model_routing import Model
from model_routing.cli import _candidate_table, main
from model_routing.registry import Registry, Variant
from model_routing.router import Candidate
from model_routing.stats import Stats, wilson_lower_bound

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
TODAY = date(2026, 12, 3)
BATCH_ROWS = ("anthropic/claude-opus-5.5", "anthropic/claude-sonnet-5.5", "anthropic/claude-haiku-5.5",
              "anthropic/claude-fable-5.1",  # Haiku 5.5 from 9 v1.779 (row BATCH1h), 3000 * 0.05 / 1e6 + 150 * 0.25 / 1e6
              "xai/grok-4.7",  # from 9 v1.780 (row BATCH1j), 3000 * 1.6 / 1e6 + 150 * 4.8 / 1e6 = 0.00552
              "anthropic/claude-fable-5.2")  # the file's last from 9 v1.781 (row P3f), 3000 * 4 / 1e6 + 150 * 20 / 1e6

BATCH_REFUSED = """\
error: no model clears the bar 0.85 for task 'probe'
model                        family     measured  quality_lb  price_kind  list_cost  routing_cost  reason
---------------------------  ---------  --------  ----------  ----------  ---------  ------------  --------------------
anthropic/claude-opus-5.5    anthropic  0/0       0.000       batch       0.007500   0.007500      insufficient_samples
anthropic/claude-sonnet-5.5  anthropic  0/0       0.000       batch       0.003750   0.003750      insufficient_samples
anthropic/claude-haiku-5.5   anthropic  0/0       0.000       batch       0.000188   0.000188      insufficient_samples
anthropic/claude-fable-5.1   anthropic  0/0       0.000       batch       0.018750   0.018750      insufficient_samples
openai/gpt-6.1-sol           openai     0/0       0.000       standard    0.007500   0.007500      insufficient_samples
openai/gpt-6-sol             openai     0/0       0.000       standard    0.007500   0.007500      insufficient_samples
openai/gpt-6-astra           openai     0/0       0.000       standard    0.037500   0.037500      insufficient_samples
openai/gpt-6-luna            openai     0/0       0.000       standard    0.000375   0.000375      insufficient_samples
openai/gpt-5.6-terra         openai     0/0       0.000       standard    0.007800   0.007800      insufficient_samples
openai/gpt-5.6-sol           openai     0/0       0.000       standard    0.019500   0.019500      insufficient_samples
openai/gpt-5.6-luna          openai     0/0       0.000       standard    0.000780   0.000780      insufficient_samples
xai/grok-4.7                 xai        0/0       0.000       batch       0.005520   0.005520      insufficient_samples
anthropic/claude-fable-5.2   anthropic  0/0       0.000       batch       0.015000   0.015000      insufficient_samples
openai/gpt-6.2-sol           openai     0/0       0.000       standard    0.007500   0.007500      insufficient_samples
openai/gpt-6.2-astra         openai     0/0       0.000       standard    0.030000   0.030000      insufficient_samples
openai/gpt-6.1-terra         openai     0/0       0.000       standard    0.003750   0.003750      insufficient_samples
"""

# the bytes `select probe_std` printed at 9caf8fa (v1.777), before the column existed, with from v1.781 (row P3f) the
# Fable 5.2 row's line, 3000 * 8 / 1e6 + 150 * 40 / 1e6 = 0.03, and from v1.782 (row P3g) the GPT-6.2 Sol row's,
# 3000 * 2 / 1e6 + 150 * 10 / 1e6 = 0.0075, and from v1.783 (row P3h) the GPT-6.2 Astra and GPT-6.1 Terra rows',
# 3000 * 8 / 1e6 + 150 * 40 / 1e6 = 0.03 and 3000 * 1 / 1e6 + 150 * 5 / 1e6 = 0.00375, standard in both tables
STANDARD_REFUSED = """\
error: no model clears the bar 0.85 for task 'probe_std'
model                        family     measured  quality_lb  list_cost  routing_cost  reason
---------------------------  ---------  --------  ----------  ---------  ------------  --------------------
anthropic/claude-opus-5.5    anthropic  0/0       0.000       0.015000   0.015000      insufficient_samples
anthropic/claude-sonnet-5.5  anthropic  0/0       0.000       0.007500   0.007500      insufficient_samples
anthropic/claude-haiku-5.5   anthropic  0/0       0.000       0.000375   0.000375      insufficient_samples
anthropic/claude-fable-5.1   anthropic  0/0       0.000       0.037500   0.037500      insufficient_samples
openai/gpt-6.1-sol           openai     0/0       0.000       0.007500   0.007500      insufficient_samples
openai/gpt-6-sol             openai     0/0       0.000       0.007500   0.007500      insufficient_samples
openai/gpt-6-astra           openai     0/0       0.000       0.037500   0.037500      insufficient_samples
openai/gpt-6-luna            openai     0/0       0.000       0.000375   0.000375      insufficient_samples
openai/gpt-5.6-terra         openai     0/0       0.000       0.007800   0.007800      insufficient_samples
openai/gpt-5.6-sol           openai     0/0       0.000       0.019500   0.019500      insufficient_samples
openai/gpt-5.6-luna          openai     0/0       0.000       0.000780   0.000780      insufficient_samples
xai/grok-4.7                 xai        0/0       0.000       0.006900   0.006900      insufficient_samples
anthropic/claude-fable-5.2   anthropic  0/0       0.000       0.030000   0.030000      insufficient_samples
openai/gpt-6.2-sol           openai     0/0       0.000       0.007500   0.007500      insufficient_samples
openai/gpt-6.2-astra         openai     0/0       0.000       0.030000   0.030000      insufficient_samples
openai/gpt-6.1-terra         openai     0/0       0.000       0.003750   0.003750      insufficient_samples
"""

# sha256 of what each printed at 9caf8fa (v1.777): `select probe_std` chosen (stdout), `select probe --json`
# chosen (stdout) with its two bounds of 100/100 written `<bound>`, so the pin holds with `z` moved (4.3 v1.715),
# `select probe --flavor cost_blind` refused (stderr) and `delegate probe` refused (stderr)
# From v1.781 (row P3f) each output ends its candidates with the Fable 5.2 row, the file's last, and nothing else
# moves: on 0a7510f's models.json each output still gives v1.780's pin (282bf74b..., 8148b7ec..., 582162a2...,
# 28c8bdef...)
# From v1.782 (row P3g) each ends them with the GPT-6.2 Sol row, now the file's last, and nothing else moves: on
# 148123e's models.json each output still gives v1.781's pin (f247546e..., 4005966f..., 88541e6a..., dfc6675e...)
# From v1.783 (row P3h) each ends them with the GPT-6.2 Astra and GPT-6.1 Terra rows, now the file's last two, and
# nothing else moves: on 257d080's models.json each output still gives v1.782's pin (7fcbc575..., 9e5c1a26...,
# 28ce936a..., 0b4bebfb...)
STANDARD_CHOSEN_SHA256 = "c047cedb6a919f3f43ee9ddfe0f8abf4e020b9c781ed7e22bbd43e9ecd10bf06"
BATCH_JSON_SHA256 = "916cbc5242bfa897fdb4b37df2b229e48973446d36e25a7ce26bd5412598878a"  # Haiku 5.5 from v1.779, grok from v1.780
BLIND_REFUSED_SHA256 = "5436c98e5281edf1bdc651a58ef848e97cf16ead5e6033435a7bde24c8e19ed2"
DELEGATE_REFUSED_SHA256 = "7016f80ff48ca044eed80223111765e4f56e9e0508c1e6544d310b529a2dcd07"


@pytest.fixture
def files(tmp_path):
    rows = json.loads((ROOT / "model_routing" / "data" / "example_tasks.json").read_text(encoding="utf-8"))["tasks"]
    row = next(r for r in rows if r["name"] == "faithfulness_judge")
    tasks = [dict(row, name="probe", batchable=True), dict(row, name="probe_std")]
    (tmp_path / "tasks.json").write_text(json.dumps({"tasks": tasks}), encoding="utf-8")
    stats = Stats()
    for task in ("probe", "probe_std"):  # Wilson lower bound of 100/100 is 0.963, over the bar 0.85
        stats.add(task, "anthropic/claude-sonnet-5.5", 100, 100)
        stats.add(task, "openai/gpt-6-luna", 100, 100)
    stats.save(tmp_path / "stats.json")
    none = str(tmp_path / "none.json")
    return {"tasks": ["--tasks", str(tmp_path / "tasks.json")],
            "empty": ["--stats", none, "--priors", none],
            "measured": ["--stats", str(tmp_path / "stats.json"), "--priors", none]}


def _run(capsys, argv):
    code = main(argv, today=TODAY)
    out, err = capsys.readouterr()
    return code, out, err


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _kinds(table):
    """model -> price_kind of a table whose header names the column."""
    lines = table.rstrip("\n").split("\n")
    at = next(i for i, line in enumerate(lines) if line.startswith("model "))
    column = lines[at].split().index("price_kind")
    return {line.split()[0]: line.split()[column] for line in lines[at + 2:]}


# --- select ------------------------------------------------------------------------------------------------------------

def test_a_batchable_refusal_names_batch_on_the_five_rows_and_standard_on_the_other_seven(files, capsys):
    code, out, err = _run(capsys, ["select", "probe", *files["tasks"], *files["empty"]])
    assert (code, out, err) == (3, "", BATCH_REFUSED)
    kinds = _kinds(err)
    assert len(kinds) == 16 and [m for m, k in kinds.items() if k == "batch"] == list(BATCH_ROWS)  # 14 from v1.782,
    # 16 from v1.783 (row P3h)
    assert set(kinds.values()) == {"batch", "standard"}


def test_json_on_a_refusal_prints_the_same_stderr(files, capsys):
    text = _run(capsys, ["select", "probe", *files["tasks"], *files["empty"]])
    assert _run(capsys, ["select", "probe", "--json", *files["tasks"], *files["empty"]]) == text


def test_its_standard_copy_prints_the_bytes_it_printed_before(files, capsys):
    assert _run(capsys, ["select", "probe_std", *files["tasks"], *files["empty"]]) == (3, "", STANDARD_REFUSED)
    code, out, err = _run(capsys, ["select", "probe_std", *files["tasks"], *files["measured"]])
    assert (code, err, _sha(out)) == (0, "", STANDARD_CHOSEN_SHA256)
    assert "price_kind" not in out


def test_a_chosen_batchable_decision_prints_the_column_on_stdout(files, capsys):
    code, out, err = _run(capsys, ["select", "probe", *files["tasks"], *files["measured"]])
    assert (code, err) == (0, "")
    head, table = out.split("\n\n")
    assert head.split("\n")[2:4] == ["primary:   openai/gpt-6-luna", "fallbacks: anthropic/claude-sonnet-5.5"]
    rows = table.rstrip("\n").split("\n")
    assert rows[0] == BATCH_REFUSED.split("\n")[1] and rows[1] == BATCH_REFUSED.split("\n")[2]
    assert rows[3] == ("anthropic/claude-sonnet-5.5  anthropic  100/100   0.963       batch       0.003750   0.003750"
                       "      passes")
    assert rows[9] == ("openai/gpt-6-luna            openai     100/100   0.963       standard    0.000375   0.000375"
                       "      passes")
    assert [m for m, k in _kinds(table).items() if k == "batch"] == list(BATCH_ROWS)


def test_json_keeps_its_bytes_and_names_the_same_kinds(files, capsys):
    code, out, err = _run(capsys, ["select", "probe", "--json", *files["tasks"], *files["measured"]])
    bound = repr(wilson_lower_bound(100, 100))  # Sonnet 5.5's and gpt-6-luna's, 0.963 to three places
    assert out.count(bound) == 2 and (code, err, _sha(out.replace(bound, "<bound>"))) == (0, "", BATCH_JSON_SHA256)
    table = _run(capsys, ["select", "probe", *files["tasks"], *files["measured"]])[1].split("\n\n")[1]
    assert {c["model_id"]: c["price_kind"] for c in json.loads(out)["candidates"]} == _kinds(table)


def test_cost_blind_on_a_batchable_task_prints_no_column(files, capsys):
    code, out, err = _run(capsys, ["select", "probe", "--flavor", "cost_blind", *files["tasks"], *files["empty"]])
    assert (code, out, _sha(err)) == (3, "", BLIND_REFUSED_SHA256)
    assert "price_kind" not in err and "0.015000" in err.split("\n")[3]  # Opus 5.5 at its standard 4 and 20


# --- select-pair (5.1 v1.768) ------------------------------------------------------------------------------------------

def test_a_select_pair_table_names_each_pairs_price_kind(files, capsys):
    code, out, err = _run(capsys, ["select-pair", "probe", "--root", "anthropic/claude-opus-5.5", "openai/gpt-6-sol",
                                   "--leaf", "openai/gpt-6-luna", *files["tasks"], files["empty"][0], files["empty"][1]])
    assert (code, out) == (3, "")
    # Opus 5.5 at batch 0.0075 plus gpt-6-luna 0.000375, and gpt-6-sol at standard 2 and 10 (0.0075) plus the same
    # leaf: one cost, two kinds
    assert err == (
        "error: no model clears the bar 0.85 for task 'probe'\n"
        "model                                        family     measured  quality_lb  price_kind  list_cost  "
        "routing_cost  reason\n"
        "-------------------------------------------  ---------  --------  ----------  ----------  ---------  "
        "------------  --------------------\n"
        "anthropic/claude-opus-5.5+openai/gpt-6-luna  anthropic  0/0       0.000       batch       0.007875   "
        "0.007875      insufficient_samples\n"
        "openai/gpt-6-sol+openai/gpt-6-luna           openai     0/0       0.000       standard    0.007875   "
        "0.007875      insufficient_samples\n")


# --- delegate (5.2 v1.769) ---------------------------------------------------------------------------------------------

def test_delegate_on_a_batchable_task_prints_the_bytes_it_printed_before(files, capsys):
    code, out, err = _run(capsys, ["delegate", "probe", "--parent", "anthropic/claude-opus-5.5", "--context-tokens",
                                   "1000", "--brief-tokens", "200", "--result-tokens", "100", *files["tasks"],
                                   *files["empty"]])
    assert (code, out, _sha(err)) == (3, "", DELEGATE_REFUSED_SHA256)
    assert "price_kind" not in err


# --- the table alone ---------------------------------------------------------------------------------------------------

def _candidate(model_id, kind, basis=None):
    return Candidate(model_id, "f", 0, 0, 0.0, 0.001, 0.001, False, False, "insufficient_samples", pricing_basis=basis,
                     price_kind=kind)


@pytest.mark.parametrize("kinds", [(None, None), ("standard", "standard"), ("standard", None)])
def test_no_batch_candidate_means_no_column(kinds):
    candidates = [_candidate(f"f/{i}", kind) for i, kind in enumerate(kinds)]
    assert "price_kind" not in _candidate_table(candidates)
    assert _candidate_table(candidates) == _candidate_table([_candidate(c.model_id, None) for c in candidates])


def test_one_batch_candidate_shows_the_column_and_a_dash_for_none():
    table = _candidate_table([_candidate("f/a", "batch"), _candidate("f/b", "standard"), _candidate("f/c", None)])
    assert _kinds(table) == {"f/a": "batch", "f/b": "standard", "f/c": "-"}


def test_the_column_stands_after_items_and_pricing_basis_and_right_before_list_cost():
    # review iter-666 should-fix 1: a route of four items a call (v1.573) and a self-hosted candidate (v1.584) show
    # both earlier columns, so the table pins the order 10 v1.778 states
    registry = Registry([Model("f/a@four", "f", 1.0, 2.0, 100_000, variant=Variant("four", items_per_call=4)),
                         Model("f/b", "f", 1.0, 2.0, 100_000)])
    table = _candidate_table([_candidate("f/a@four", "batch", "list"), _candidate("f/b", "standard", "self_hosted"),
                              _candidate("f/c", None)], registry)
    assert table == (
        "model     family  measured  quality_lb  items  pricing_basis  price_kind  list_cost  routing_cost  reason\n"
        "--------  ------  --------  ----------  -----  -------------  ----------  ---------  ------------  "
        "--------------------\n"
        "f/a@four  f       0/0       0.000       4      list           batch       0.001000   0.001000      "
        "insufficient_samples\n"
        "f/b       f       0/0       0.000       1      self_hosted    standard    0.001000   0.001000      "
        "insufficient_samples\n"
        "f/c       f       0/0       0.000       1      -              -           0.001000   0.001000      "
        "insufficient_samples\n"
        "list_cost and routing_cost are per item; items is how many items one call of the route handles")


# --- docs --------------------------------------------------------------------------------------------------------------

def test_design_10_states_the_column_right_after_v1_584():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    at = next(i for i, line in enumerate(lines) if line.startswith("- v1.584 `select` (row SELF1c): "))
    assert lines[at + 1].startswith("- v1.778 `select` and `select-pair` (row BATCH1i; 5.1 v1.767 and v1.768): when "
                                    "some candidate's `price_kind` is `\"batch\"`, the candidate table, ")
    for words in ("gains a `price_kind` column right before `list_cost`, after `items` and `pricing_basis`",
                  "the exit-3 table of `delegate` never gains the column", "prints v1.777's bytes",
                  "Tests: tests/test_batch_price_kind_table.py"):
        assert words in lines[at + 1], words


def test_design_9_restates_v1_770s_no_cli_clause_right_after_v1_777():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    at = next(i for i, line in enumerate(lines) if line.startswith("- v1.777 the bundled rows re-read (row P3, "))
    assert lines[at + 1].startswith("- v1.778 a batch rate in the CLI (row BATCH1i; 10 v1.778): amends v1.770's clause "
                                    "that no CLI prints a batch rate")
    assert sum("no CLI prints one" in line for line in lines) == 1  # v1.770's own words stay, as amends keep them


def test_v1_778s_clause_left_the_status_line_and_its_changelog_line_stays():
    # one further from the end from v1.820 (row DOC67), whose CHANGELOG line ends the file
    # one further from the end from v1.819 (row T99), whose CHANGELOG line ends the file
    # one further from the end from v1.818 (row BUDGET6), whose CHANGELOG line ends the file
    # one further from the end from v1.817 (row T97), whose CHANGELOG line ends the file
    # one further from the end from v1.816 (row BUDGET5), whose CHANGELOG line ends the file
    # named test_the_status_line_and_changelog_lead_with_v1_778 until v1.784 (row DOC64, review iter-674 nit 2): the
    # clause led the line at v1.778, was second from v1.779 (row BATCH1h) and left it at v1.783 (row P3h), the sixth
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.847, 2026-12-07 (v1.847, ")
    assert "; v1.778, " not in status and "(row BATCH1i)" not in status
    assert status.endswith("(row T110); earlier versions are in CHANGELOG.md)")  # the oldest clause kept ends it
    # one further from the end from v1.821 (row T100), whose CHANGELOG line ends the file
    # one further from the end from v1.822 (row E28a), whose CHANGELOG line ends the file
    # one further from the end from v1.823 (row T101), whose CHANGELOG line ends the file
    # one further from the end from v1.824 (row E28b), whose CHANGELOG line ends the file
    # one further from the end from v1.825 (row E28c), whose CHANGELOG line ends the file
    # one further from the end from v1.826 (row DOC68), whose CHANGELOG line ends the file
    # one further from the end from v1.827 (row DOC69a), whose CHANGELOG line ends the file
    # one further from the end from v1.828 (row DOC69b), whose CHANGELOG line ends the file
    # one further from the end from v1.829 (row DOC69c), whose CHANGELOG line ends the file
    # one further from the end from v1.830 (row T102), whose CHANGELOG line ends the file
    # one further from the end from v1.831 (row T103), whose CHANGELOG line ends the file
    # one further from the end from v1.832 (row E28d), whose CHANGELOG line ends the file
    # one further from the end from v1.833 (row CI39), whose CHANGELOG line ends the file
    # one further from the end from v1.834 (row T104), whose CHANGELOG line ends the file
    # one further from the end from v1.835 (row T105), whose CHANGELOG line ends the file
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    assert CHANGELOG.read_text(encoding="utf-8").split("\n")[-71].startswith(  # one further each from v1.781 (row P3f), and v1.844 (row E28e), v1.845 (row T111), v1.846 (row CI25) and v1.847 (row T112),
        # v1.782 (row P3g), v1.783 (row P3h), v1.784 (row DOC64), v1.785 (row BATCH1f), v1.786 (row BUDGET2a),
        # v1.787 (row T80), v1.788 (row T81), v1.789 (row BUDGET2b), v1.790 (row T83), v1.791 (row T84), v1.792
        # (row BUDGET2c1), v1.793 (row T86), v1.794 (row BUDGET2c2a), v1.795 (row BUDGET2c2b), v1.796
        # (row BUDGET2c2c), v1.797 (row BUDGET2c3a), v1.798 (row BUDGET2c3b), v1.799 (row BUDGET2c3c), v1.800
        # (row T89), v1.801 (row DOC65), v1.802 (row BUDGET2d1), v1.803 (row DOC66), v1.804 (row BUDGET2d2),
        # v1.805 (row FIT2), v1.806 (row CACHE6a), v1.807 (row CACHE6b), v1.808 (row T87), v1.809 (row T91),
        # v1.810 (row BUDGET3a), v1.811 (row BUDGET3b), v1.812 (row BUDGET3c), v1.813 (row BUDGET4a), v1.814
        # (row BUDGET4b), v1.815 (row BUDGET4c), v1.816 (row BUDGET5), v1.817 (row T97), v1.818 (row BUDGET6) and
        # v1.819 (row T99)
        "- v1.778 (2026-12-03): spec, code and tests (9, 10, row BATCH1i). On a `batchable` task under `cost_effective`, ")
