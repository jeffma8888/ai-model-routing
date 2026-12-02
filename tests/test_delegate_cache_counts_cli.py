"""DESIGN 13.7 v1.763 (row DEL4): `model-routing delegate` states the measured cache counts that priced each path.

When the decision's `inline_cache_counts` (13.6 v1.706) or `delegate_cache_counts` (13.6 v1.707) is set, the text
output gains `inline_cache_counts: R W` or `delegate_cache_counts: R W`, the cached reads then the writes per work
call, after `delegate_quality_lb` and v1.762's `depth` line, in `to_dict()`'s key order; a field that is None prints
no line, so an output whose stats hold no measured count keeps v1.762's bytes. `--json`, both costs and the exit codes
are unchanged. Committed ahead of the code: the tests of the new lines fail on v1.762, the guards pass on both.

The fixture: the parent `fiction/parent` and the delegate `fiction/cached` at 4.1 v1.587's worked prices, 3 USD in,
0.3 cached, 3.75 written and 15 out per 1M tokens, and `fiction/cheap` at 2 and 10 with no cache price, each 20 of 20
on the task at 10,000 input and 500 output tokens a call, the parent excluded from the delegate's `select`; C =
50,000, B = 400 and R = 60. The parent's key may hold 8,000 cached reads and 500 writes a call, the delegate's 9,000
reads and no write. By hand (13.2): inline is the parent's call on C and the work, 60,000 in and 500 out, then the next
call's re-read of the work's 10,500 tokens, 0.219000 USD at list price; its 8,000 reads save 2.7 USD per 1M and its
500 writes add 0.75, so 0.219 - 0.0216 + 0.000375 = 0.197775. Delegating pays the brief written (400 out at 15) and
re-read with the result (460 in at 3), 0.00738, and the delegate's call on the brief and the work, 10,400 in and 500
out: `fiction/cheap` 0.0258, so 0.033180, or `fiction/cached` with its 9,000 reads 0.0144, so 0.021780.

From v1.764 (row T65), review iter-635 should-fix 1: those means fit inside the 10,000 mean input whole, so a CLI
that printed a stats file's raw means would pass them all. `OVER` holds 8,000 mean cached reads on half the trials and
4,000 mean writes on all of them, 12,000 together; fitted with the write first (5.2 v1.588) that is 4,000 written and
min(8,000, 10,000 - 4,000) = 6,000 read, so both keys print `6000 4000`, inline 0.219 - 0.0162 + 0.003 = 0.205800,
and the delegate `fiction/cached` ((10,400 - 10,000) * 3 + 6,000 * 0.3 + 4,000 * 3.75 + 500 * 15) / 1M = 0.0255 on
the work, under `fiction/cheap`'s 0.0258, so 0.032880.
"""

import dataclasses
import json
from pathlib import Path

import pytest

from model_routing import Model, NoModelClearsBar, Registry, Router, Stats, Task, main

ROOT = Path(__file__).resolve().parents[1]
PARENT, CHEAP, CACHED = "fiction/parent", "fiction/cheap", "fiction/cached"
CACHE_PRICES = dict(price_cached_in=0.3, price_cache_write=3.75)
MODELS = (Model(PARENT, "fam-a", 3.0, 15.0, 200_000, **CACHE_PRICES),
          Model(CHEAP, "fam-b", 2.0, 10.0, 200_000),
          Model(CACHED, "fam-c", 3.0, 15.0, 200_000, **CACHE_PRICES))
TASK = Task("t", bar=0.7, min_samples=10, independent_of_generator=False,
            expected_input_tokens=10_000, expected_output_tokens=500)
N = 20  # trials per key
PARENT_COUNTS = {"cached_input_tokens": 8_000 * N, "cached_trials": N,
                 "cache_write_tokens": 500 * N, "cache_write_trials": N}
DELEGATE_COUNTS = {"cached_input_tokens": 9_000 * N, "cached_trials": N}
WORK = {"context_tokens": 50_000, "brief_tokens": 400, "result_tokens": 60}
TEXT_KEYS = ["mode", "model", "reason", "below_bar", "inline_cost_usd", "delegate_cost_usd",
             "parent_quality_lb", "delegate_quality_lb"]
# v1.762's bytes with no measured count, the delegate `fiction/cheap`
PLAIN = ("mode:                delegate\n"
         "model:               fiction/cheap\n"
         "reason:              delegate_cheaper\n"
         "below_bar:           false\n"
         "inline_cost_usd:     0.219000\n"
         "delegate_cost_usd:   0.033180\n"
         "parent_quality_lb:   0.839\n"
         "delegate_quality_lb: 0.839\n")
# counts on both keys: both costs move, the delegate is `fiction/cached`, and two lines follow the eight
BOTH = ("mode:                delegate\n"
        "model:               fiction/cached\n"
        "reason:              delegate_cheaper\n"
        "below_bar:           false\n"
        "inline_cost_usd:     0.197775\n"
        "delegate_cost_usd:   0.021780\n"
        "parent_quality_lb:   0.839\n"
        "delegate_quality_lb: 0.839\n"
        "inline_cache_counts: 8000 500\n"
        "delegate_cache_counts: 9000 0\n")


def stats(parent=None, delegate=None, parent_successes=N):
    """Every model 20 of 20 (the parent `parent_successes` of 20) at 10,000 and 500 mean tokens, with counts on the
    parent's key and on `fiction/cached`'s."""
    result = Stats()
    for model_id in (PARENT, CHEAP, CACHED):
        extra = parent if model_id == PARENT else delegate if model_id == CACHED else None
        successes = parent_successes if model_id == PARENT else N
        result.add("t", model_id, successes, N, input_tokens=10_000 * N, output_tokens=500 * N, **(extra or {}))
    return result


@pytest.fixture
def files(tmp_path):
    def write(parent=None, delegate=None, parent_successes=N):
        paths = {"registry": tmp_path / "models.json", "tasks": tmp_path / "tasks.json",
                 "stats": tmp_path / "stats.json", "priors": tmp_path / "no-priors.json"}
        rows = [dict(dataclasses.asdict(m), source="https://example.org/prices") for m in MODELS]
        paths["registry"].write_text(json.dumps({"version": "1", "as_of": "2026-01-01", "currency": "USD",
                                                 "models": rows}), encoding="utf-8")
        paths["tasks"].write_text(json.dumps({"tasks": [dataclasses.asdict(TASK)]}), encoding="utf-8")
        stats(parent, delegate, parent_successes).save(paths["stats"])
        return paths
    return write


def args(paths, *extra, exclude=(PARENT,)):
    result = ["delegate", "t", "--parent", PARENT]
    for key, value in WORK.items():
        result += ["--" + key.replace("_", "-"), str(value)]
    result += ["--exclude", *exclude]
    for flag, path in paths.items():
        result += ["--" + flag, str(path)]
    return result + list(extra)


def decide(parent=None, delegate=None, exclude=(PARENT,), parent_successes=N, **kw):
    """The API's decision on the same files."""
    router = Router(Registry(list(MODELS)), {"t": TASK}, stats(parent, delegate, parent_successes))
    return router.decide_delegation("t", PARENT, exclude_models=exclude, **WORK, **kw)


def run(capsys, argv):
    code = main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def keys(out):
    return [line.split(":", 1)[0] for line in out.splitlines()]


def values(out):
    return {line.split(":", 1)[0]: line.split(":", 1)[1].strip() for line in out.splitlines()}


# --- 13.7 v1.763: the lines (fail on v1.762) ------------------------------------------------------------------------

def test_counts_on_both_keys_print_both_lines_after_delegate_quality_lb_with_the_costs_by_hand(files, capsys):
    paths = files(PARENT_COUNTS, DELEGATE_COUNTS)
    code, out, err = run(capsys, args(paths))
    assert (code, err) == (0, "")
    assert out == BOTH
    assert keys(out) == TEXT_KEYS + ["inline_cache_counts", "delegate_cache_counts"]
    # the costs by hand (module docstring): the counts move both
    inline = (60_000 * 3.0 + 500 * 15.0 + 10_500 * 3.0) / 1e6 - 8_000 * 2.7 / 1e6 + 500 * 0.75 / 1e6
    delegate = (400 * 15.0 + 460 * 3.0) / 1e6 + ((10_400 - 9_000) * 3.0 + 9_000 * 0.3 + 500 * 15.0) / 1e6
    assert values(out)["inline_cost_usd"] == f"{inline:.6f}" == "0.197775"
    assert values(out)["delegate_cost_usd"] == f"{delegate:.6f}" == "0.021780"
    # the values `--json` gives, which is the API's decision
    code, text, _ = run(capsys, args(paths, "--json"))
    got = json.loads(text)
    assert code == 0 and got == decide(PARENT_COUNTS, DELEGATE_COUNTS).to_dict()
    assert (got["inline_cache_counts"], got["delegate_cache_counts"]) == ([8_000, 500], [9_000, 0])
    assert values(out)["inline_cache_counts"] == "8000 500" and values(out)["delegate_cache_counts"] == "9000 0"
    assert values(out)["inline_cost_usd"] == f"{got['inline_cost_usd']:.6f}"
    assert values(out)["delegate_cost_usd"] == f"{got['delegate_cost_usd']:.6f}"


@pytest.mark.parametrize("flavor", ["cost_effective", "cost_blind"])
def test_the_text_states_the_counts_and_costs_json_states_in_either_flavor(files, capsys, flavor):
    paths = files(PARENT_COUNTS, DELEGATE_COUNTS)
    code, out, _ = run(capsys, args(paths, "--flavor", flavor))
    code_json, text, _ = run(capsys, args(paths, "--flavor", flavor, "--json"))
    got = json.loads(text)
    assert (code, code_json) == (0, 0) and got == decide(PARENT_COUNTS, DELEGATE_COUNTS, flavor=flavor).to_dict()
    assert keys(out) == TEXT_KEYS + ["inline_cache_counts", "delegate_cache_counts"]
    for key in ("inline_cache_counts", "delegate_cache_counts"):
        assert values(out)[key] == " ".join(str(n) for n in got[key]), key
    for key in ("inline_cost_usd", "delegate_cost_usd"):
        assert values(out)[key] == f"{got[key]:.6f}", key
    # the key, a colon and one space when the key reaches past the value column the eight keys share
    assert out.splitlines()[-2:] == ["inline_cache_counts: 8000 500", "delegate_cache_counts: 9000 0"]
    assert len("inline_cache_counts: ") == len("delegate_quality_lb: ")


def test_counts_on_the_parents_key_alone_print_only_the_first_line(files, capsys):
    paths = files(PARENT_COUNTS)
    code, out, err = run(capsys, args(paths))
    assert (code, err) == (0, "")
    # the parent's counts price only the inline work, so the delegate and its cost are the plain ones
    assert out == PLAIN.replace("inline_cost_usd:     0.219000\n", "inline_cost_usd:     0.197775\n") + \
        "inline_cache_counts: 8000 500\n"
    got = json.loads(run(capsys, args(paths, "--json"))[1])
    assert got == decide(PARENT_COUNTS).to_dict()
    assert got["inline_cache_counts"] == [8_000, 500] and "delegate_cache_counts" not in got


def test_counts_on_the_parents_key_print_the_first_line_when_no_delegate_is_priced(files, capsys):
    paths = files(PARENT_COUNTS, DELEGATE_COUNTS)
    every = (PARENT, CHEAP, CACHED)
    code, out, err = run(capsys, args(paths, exclude=every))
    assert (code, err) == (0, "")
    assert keys(out) == TEXT_KEYS + ["inline_cache_counts"]
    lines = values(out)
    assert (lines["mode"], lines["reason"], lines["delegate_cost_usd"]) == ("inline", "only_parent_clears", "-")
    assert lines["inline_cost_usd"] == "0.197775" and lines["inline_cache_counts"] == "8000 500"
    got = json.loads(run(capsys, args(paths, "--json", exclude=every))[1])
    assert got == decide(PARENT_COUNTS, DELEGATE_COUNTS, exclude=every).to_dict()
    assert got["delegate_cost_usd"] is None and "delegate_cache_counts" not in got


def test_counts_on_the_delegates_key_alone_print_only_the_second_line(files, capsys):
    paths = files(delegate=DELEGATE_COUNTS)
    code, out, err = run(capsys, args(paths))
    assert (code, err) == (0, "")
    assert out == (PLAIN.replace("model:               fiction/cheap\n", "model:               fiction/cached\n")
                   .replace("delegate_cost_usd:   0.033180\n", "delegate_cost_usd:   0.021780\n")
                   + "delegate_cache_counts: 9000 0\n")
    got = json.loads(run(capsys, args(paths, "--json"))[1])
    assert got == decide(delegate=DELEGATE_COUNTS).to_dict()
    assert got["delegate_cache_counts"] == [9_000, 0] and "inline_cache_counts" not in got


def test_the_depth_line_comes_before_the_counts_as_in_to_dict(files, capsys):
    paths = files(PARENT_COUNTS, DELEGATE_COUNTS)
    code, out, err = run(capsys, args(paths, "--depth", "1"))
    assert (code, err) == (0, "")
    assert keys(out) == TEXT_KEYS + ["depth", "inline_cache_counts", "delegate_cache_counts"]
    assert out == BOTH.replace("delegate_quality_lb: 0.839\n", "delegate_quality_lb: 0.839\ndepth:               1\n")
    got = json.loads(run(capsys, args(paths, "--depth", "1", "--json"))[1])
    assert list(got)[-3:] == ["depth", "inline_cache_counts", "delegate_cache_counts"]
    assert got == decide(PARENT_COUNTS, DELEGATE_COUNTS, depth=1).to_dict()


# --- v1.764 (row T65): the lines state the fitted counts, not the raw means -----------------------------------------

# reads on half the trials, writes on all of them: means 8,000 and 4,000, 12,000 together, past the 10,000 mean input
OVER = {"cached_input_tokens": 8_000 * (N // 2), "cached_trials": N // 2,
        "cache_write_tokens": 4_000 * N, "cache_write_trials": N}


def test_the_lines_state_the_counts_fitted_write_first_not_the_raw_means(files, capsys):
    paths = files(OVER, OVER)
    saved = Stats.load(paths["stats"])
    for model_id in (PARENT, CACHED):  # the raw means the file holds, over the mean input together
        assert saved.mean_cache_tokens("t", model_id) == (8_000, 4_000), model_id
        assert saved.mean_tokens("t", model_id) == (10_000, 500), model_id
    code, out, err = run(capsys, args(paths))
    assert (code, err) == (0, "")
    # fitted with the write first (5.2 v1.588): 4,000 written, then min(8,000, 10,000 - 4,000) = 6,000 read
    write = min(4_000, 10_000)
    read = min(8_000, 10_000 - write)
    assert (read, write) == (6_000, 4_000)
    inline = (((60_000 - read - write) * 3.0 + read * 0.3 + write * 3.75 + 500 * 15.0) + 10_500 * 3.0) / 1e6
    work = ((10_400 - read - write) * 3.0 + read * 0.3 + write * 3.75 + 500 * 15.0) / 1e6
    assert f"{work:.6f}" == "0.025500" and work < (10_400 * 2.0 + 500 * 10.0) / 1e6  # under `fiction/cheap`'s 0.0258
    delegate = (400 * 15.0 + 460 * 3.0) / 1e6 + work
    assert (f"{inline:.6f}", f"{delegate:.6f}") == ("0.205800", "0.032880")
    assert out == ("mode:                delegate\n"
                   "model:               fiction/cached\n"
                   "reason:              delegate_cheaper\n"
                   "below_bar:           false\n"
                   "inline_cost_usd:     0.205800\n"
                   "delegate_cost_usd:   0.032880\n"
                   "parent_quality_lb:   0.839\n"
                   "delegate_quality_lb: 0.839\n"
                   "inline_cache_counts: 6000 4000\n"
                   "delegate_cache_counts: 6000 4000\n")
    # the raw means would state 8000 4000 and price the inline work 0.0054 lower
    raw = 0.219 - 8_000 * 2.7 / 1e6 + 4_000 * 0.75 / 1e6
    assert f"{raw:.6f}" == "0.200400" != values(out)["inline_cost_usd"]
    assert "8000 4000" not in out
    code, text, _ = run(capsys, args(paths, "--json"))
    got = json.loads(text)
    assert code == 0 and (got["inline_cache_counts"], got["delegate_cache_counts"]) == ([6_000, 4_000], [6_000, 4_000])
    assert (got["mode"], got["model"], got["reason"]) == ("delegate", CACHED, "delegate_cheaper")
    assert got["inline_cost_usd"] == pytest.approx(inline, rel=1e-12)
    assert got["delegate_cost_usd"] == pytest.approx(delegate, rel=1e-12)
    assert got == decide(OVER, OVER).to_dict()


# --- what stays (pass on v1.762 and after) --------------------------------------------------------------------------

def test_with_no_count_the_eight_lines_keep_v1_762s_bytes(files, capsys):
    paths = files()
    code, out, err = run(capsys, args(paths))
    assert (code, out, err) == (0, PLAIN, "")
    got = json.loads(run(capsys, args(paths, "--json"))[1])
    assert got == decide().to_dict()
    assert "inline_cache_counts" not in got and "delegate_cache_counts" not in got
    code, out, _ = run(capsys, args(paths, "--depth", "0"))
    assert code == 0 and out == PLAIN + "depth:               0\n"


def test_the_exit_codes_are_unchanged_with_counts_in_the_stats(files, capsys):
    paths = files(PARENT_COUNTS, DELEGATE_COUNTS)
    code, out, err = run(capsys, args(paths, "--work-calls", "0"))
    assert code == 2 and out == "" and err.splitlines()[-1].startswith("error: ")
    # a parent under the bar with every delegate excluded: no way to do the work
    paths = files(PARENT_COUNTS, DELEGATE_COUNTS, parent_successes=10)
    every = (PARENT, CHEAP, CACHED)
    code, out, err = run(capsys, args(paths, exclude=every))
    assert code == 3 and out == ""
    with pytest.raises(NoModelClearsBar) as refused:
        decide(PARENT_COUNTS, DELEGATE_COUNTS, exclude=every, parent_successes=10)
    assert err.splitlines()[0] == f"error: {refused.value}"
    assert run(capsys, args(paths, "--json", exclude=every))[:2] == (3, "")


# --- the spec and the changelog -------------------------------------------------------------------------------------

def test_design_states_v1_763_in_13_7_and_13_6_and_the_changelog_once():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    six = design[design.index("\n### 13.6 "):design.index("\n### 13.7 CLI\n")]
    seven = design[design.index("\n### 13.7 CLI\n"):design.index("\n### 13.8 ")]
    lines = seven.rstrip("\n").splitlines()
    assert lines[-2].startswith("- v1.763 cache counts (row DEL4; 13.2 and 13.6 v1.706 and v1.707): ")
    assert lines[-1].startswith("  - Tests (tests/test_delegate_cache_counts_cli.py, committed ahead of the code "
                                "and failing on v1.762): ")
    assert lines[-3].startswith("- v1.762 `--depth N` (row DEL3a; ")
    for kept in ("the lines gain `inline_cache_counts: R W`, and when its `delegate_cache_counts` is set "
                 "`delegate_cache_counts: R W`",
                 "the cached reads then the writes per work call that priced that path's work",
                 "They come after `delegate_quality_lb` and v1.762's `depth` line, in `to_dict()`'s key order (13.6)",
                 "`delegate_cache_counts:` is two characters longer, so one space follows it",
                 "every output whose stats hold no measured count on the parent's or the delegate's key is "
                 "v1.762's bytes",
                 "`--json`, both costs and the exit codes are unchanged"):
        assert lines[-2].count(kept) == 1, kept
    assert len("delegate_cache_counts:") - len("inline_cache_counts:") == 2
    assert six.count("as do `delegate`'s text output, which printed no such line before 13.7 v1.763, ") == 2
    assert "which prints no such line" not in design
    for line in lines[-2:]:
        assert line.isascii() and len(line.encode("utf-8")) <= 6_000
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    [entry] = [line for line in changelog if line.startswith("- v1.763 (")]
    assert entry.startswith("- v1.763 (2026-12-01): spec, code and tests (13, row DEL4). ")
    assert entry.endswith("every README transcript and evidence file among them, keeps its bytes.")
    assert len(entry.encode("utf-8")) <= 600
    status = design.splitlines()[2]
    # from v1.764 (row T65) its clause is second, right after v1.764's; from v1.767 (row BATCH1b) it ends the line;
    # from v1.768 (row BATCH1d) it has left the line for CHANGELOG.md alone
    assert status.startswith("Status: v1.768, 2026-12-02 (v1.768, ")
    assert "; v1.763, " not in status and "`delegate_cache_counts: R W`" not in status
    assert status.endswith("where every case's means fitted whole (row T65); earlier versions are in CHANGELOG.md)")
    # README's delegate transcripts run on stats with no cache count, so they print no such line
    assert "cache_counts" not in (ROOT / "README.md").read_text(encoding="utf-8")


def test_design_states_v1_764_in_13_7s_tests_sub_bullet_and_the_changelog_once():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    seven = design[design.index("\n### 13.7 CLI\n"):design.index("\n### 13.8 ")]
    tests = seven.rstrip("\n").splitlines()[-1]
    assert tests.startswith("  - Tests (tests/test_delegate_cache_counts_cli.py, committed ahead of the code ")
    assert tests.endswith("; exit 2 and exit 3 unchanged. From v1.764 (row T65) also: on both keys 8,000 mean cached "
                          "reads on half the trials and 4,000 mean writes on all of them, together past the 10,000 "
                          "mean input, print both lines as `6000 4000`, the counts fitted with the write first (5.2 "
                          "v1.588), not the raw means `8000 4000`, with the two costs, 0.205800 and 0.032880, and "
                          "`--json`'s values, each by hand.")
    assert design.count("From v1.764 (row T65) also: ") == 1
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    [entry] = [line for line in changelog if line.startswith("- v1.764 (")]
    assert entry.startswith("- v1.764 (2026-12-01): spec and tests (13, row T65). tests/test_delegate_cache_counts_cli.py")
    assert "both lines print `6000 4000`, the counts fitted with the write first (5.2 v1.588), not the raw means" in entry
    assert entry.endswith("Every package module, README byte and evidence file keeps its bytes.")
    assert len(entry.encode("utf-8")) <= 600
    status = design.splitlines()[2]
    # from v1.765 (row BATCH1a) its clause is second, right after v1.765's; from v1.768 (row BATCH1d) it ends the line
    assert status.startswith("Status: v1.768, 2026-12-02 (v1.768, ")
    assert status.count("(row BATCH1a); v1.764, spec and tests: the tests of `model-routing "
                        "delegate`'s cache-count lines check counts whose rounded-down means pass the mean input "
                        "together, which print as the counts fitted with the write first, `6000 4000`, not the "
                        "raw means, `8000 4000`, where every case's means fitted whole (row T65); earlier versions "
                        "are in CHANGELOG.md)") == 1
    for text in (tests, entry, status):
        assert text.isascii() and "\u2014" not in text and "\u2013" not in text
