"""The LLMRouterBench rate-limit replay (DESIGN 12.7 v1.857, row E29a; its module check v1.859, row T121, and
v1.860, row T122).

evidence/llmrouterbench/rate_limits.py runs evidence/routerbench/rate_limits.py's replay under a request limit
(12.33) on the LLMRouterBench matrix (12.18) at the eight bars of evidence/llmrouterbench/results.json, with its
own source, and evidence/llmrouterbench/rate-limits.json is its output. RouterBench's script and file are not
changed (their own tests pin them).
"""

import hashlib
import importlib.util
import json
import math
import os
import random
import re
import sys
import types
from pathlib import Path

import pytest

from model_routing import evaluate, load_outcomes
from test_evidence_routerbench_rate_limits import _matrix  # the hand matrix of v1.822 and v1.823

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "evidence" / "llmrouterbench" / "rate_limits.py"
ROUTERBENCH_SCRIPT = ROOT / "evidence" / "routerbench" / "rate_limits.py"
COMMITTED = ROOT / "evidence" / "llmrouterbench" / "rate-limits.json"
ROUTED = ROOT / "evidence" / "llmrouterbench" / "results.json"
CONVERTER = ROOT / "evidence" / "llmrouterbench" / "convert.py"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
BARS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)
FLAVORS = ("cost_effective", "cost_blind")
SUMMARY = ("success", "cost_usd", "calls_moved", "calls_refused", "moved_share", "refused_share")
MODULE = "_routerbench_rate_limits"
HELD_OUT_AT_SEED_0 = 5973


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # a dataclass reads its module from sys.modules
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def lrl():
    return _load("llmrouterbench_rate_limits_v1_857", SCRIPT)


@pytest.fixture(scope="module")
def small(lrl):
    return lrl.run(_matrix())


def _write_matrix(path, rows):
    path.write_text("".join(json.dumps({"task": o.task, "item": o.item, "model": o.model, "correct": o.correct,
                                        "cost_usd": o.cost_usd}) + "\n" for o in rows), encoding="utf-8")


# --- the script --------------------------------------------------------------------------------------------------


def test_the_script_loads_routerbench_s_replay_by_file_path_into_sys_modules(lrl):
    assert sys.modules[MODULE] is lrl.RB
    assert Path(lrl.RB.__file__).resolve() == ROUTERBENCH_SCRIPT
    # every constant but the bars and the source is RouterBench's, read from it
    assert (lrl.WORKERS, lrl.SEEDS) == (lrl.RB.WORKERS, lrl.RB.SEEDS) == (5, (0, 1, 2, 3, 4))
    assert lrl.table is lrl.RB.table


def test_a_second_load_reuses_the_registered_routerbench_module(lrl):
    again = _load("llmrouterbench_rate_limits_v1_857_again", SCRIPT)
    assert again.RB is lrl.RB is sys.modules[MODULE]


def _stand_in(file):
    """A module under RouterBench's registered name with the three names the script reads from it (v1.859)."""
    module = types.ModuleType(MODULE)
    if file is not None:
        module.__file__ = str(file)
    module.SEEDS, module.WORKERS, module.table = (7,), 1, repr
    return module


def test_a_registered_module_is_reused_when_its_file_resolves_to_routerbench_s_script(lrl, monkeypatch):
    # v1.859 (row T121): another spelling of the same path is the same file
    stand_in = _stand_in(ROOT / "evidence" / "llmrouterbench" / ".." / "routerbench" / "rate_limits.py")
    monkeypatch.setitem(sys.modules, MODULE, stand_in)
    name = "llmrouterbench_rate_limits_v1_859_same_file"
    try:
        again = _load(name, SCRIPT)
    finally:
        sys.modules.pop(name, None)
    assert again.RB is stand_in and (again.SEEDS, again.WORKERS) == ((7,), 1)


@pytest.mark.parametrize("where", ["another checkout", "no file"])
def test_a_registered_module_from_another_file_is_refused_with_an_import_error(lrl, monkeypatch, tmp_path, where):
    # v1.859 (row T121, review iter-764 nit 1): a long-lived interpreter that loaded another checkout's replay under
    # this name never runs it silently, even when its bytes are RouterBench's
    other = tmp_path / "checkout" / "evidence" / "routerbench" / "rate_limits.py"
    other.parent.mkdir(parents=True)
    other.write_bytes(ROUTERBENCH_SCRIPT.read_bytes())
    stand_in = _stand_in(other if where == "another checkout" else None)
    monkeypatch.setitem(sys.modules, MODULE, stand_in)
    name = "llmrouterbench_rate_limits_v1_859_" + where.replace(" ", "_")
    try:
        with pytest.raises(ImportError) as exc:
            _load(name, SCRIPT)
    finally:
        sys.modules.pop(name, None)
    message = str(exc.value)
    assert message.startswith(f"sys.modules[{MODULE!r}] is ") and message.endswith(f", not {ROUTERBENCH_SCRIPT}")
    assert (str(other.resolve()) in message) == (where == "another checkout")
    assert ("a module with no file" in message) == (where == "no file")
    assert sys.modules[MODULE] is stand_in  # the check leaves the registered module where it is


def test_a_registered_module_whose_file_is_a_symlink_to_routerbench_s_script_is_reused(lrl, monkeypatch, tmp_path):
    # v1.860 (row T122, review iter-766 nit 2): `Path.resolve()` follows the link, so it is the same file
    link = tmp_path / "linked" / "rate_limits.py"
    link.parent.mkdir()
    try:
        link.symlink_to(ROUTERBENCH_SCRIPT)
    except (OSError, NotImplementedError) as exc:  # a platform or account that cannot make one
        pytest.skip(f"no symlink here: {exc}")
    assert link.is_symlink() and link.resolve() == ROUTERBENCH_SCRIPT.resolve()
    stand_in = _stand_in(link)
    monkeypatch.setitem(sys.modules, MODULE, stand_in)
    name = "llmrouterbench_rate_limits_v1_860_symlink"
    try:
        again = _load(name, SCRIPT)
    finally:
        sys.modules.pop(name, None)
    assert again.RB is stand_in and (again.SEEDS, again.WORKERS) == ((7,), 1)


class _BytesPath:
    """An ``os.PathLike`` whose ``__fspath__`` gives bytes, which ``Path`` refuses with ``TypeError`` (v1.860)."""

    def __fspath__(self):
        return os.fsencode(ROUTERBENCH_SCRIPT)


@pytest.mark.parametrize("found", [3, os.fsencode(ROUTERBENCH_SCRIPT), _BytesPath()], ids=["int", "bytes", "pathlike"])
def test_a_registered_module_whose_file_is_not_a_path_is_refused_with_the_same_import_error(lrl, monkeypatch, found):
    # v1.860 (row T122, review iter-766 nit 1): `Path(found)` raised `TypeError` until v1.860, whatever the value
    stand_in = _stand_in(None)
    stand_in.__file__ = found
    monkeypatch.setitem(sys.modules, MODULE, stand_in)
    name = "llmrouterbench_rate_limits_v1_860_" + type(found).__name__.lower()
    try:
        with pytest.raises(ImportError) as exc:
            _load(name, SCRIPT)
    finally:
        sys.modules.pop(name, None)
    assert type(exc.value) is ImportError
    assert str(exc.value) == (f"sys.modules[{MODULE!r}] is a module whose __file__ is {found!r}, not "
                              f"{ROUTERBENCH_SCRIPT}")
    assert sys.modules[MODULE] is stand_in and stand_in.__file__ is found


def test_the_bars_are_the_eight_of_the_results_file(lrl):
    assert lrl.BARS == BARS == tuple(json.loads(ROUTED.read_text(encoding="utf-8"))["config"]["bars"])


def test_the_source_names_the_pinned_dataset_its_licence_and_the_two_commands(lrl):
    convert = _load("llmrouterbench_convert_v1_857", CONVERTER)
    assert lrl.SOURCE == {
        "dataset": "https://huggingface.co/datasets/NPULH/LLMRouterBench",
        "file": convert.FILE,
        "revision": convert.REVISION,
        "licence": "MIT, as the dataset's LICENSE file states (evidence/llmrouterbench/RESULTS.md)",
        "regenerate": [
            "python evidence/llmrouterbench/convert.py --out llmrouterbench-matrix.jsonl",
            "python evidence/llmrouterbench/rate_limits.py --matrix llmrouterbench-matrix.jsonl "
            "--out evidence/llmrouterbench/rate-limits.json",
        ],
    }
    assert (convert.FILE, convert.REVISION, convert.LICENCE) == (
        "bench-release.tar.gz", "b95870f9e60c589e82f7972c91ffa8de9ca89f85", "MIT")


def test_run_is_routerbench_s_run_at_the_bars_with_this_source_in_place(lrl, small):
    expected = lrl.RB.run(_matrix(), bars=BARS)
    assert expected["source"] == lrl.RB.SOURCE != lrl.SOURCE
    expected["source"] = lrl.SOURCE
    assert json.dumps(small, indent=2) == json.dumps(expected, indent=2)  # the key order too
    assert list(small)[0] == "source" and small["config"]["bars"] == list(BARS)
    assert [(r["bar"], r["flavor"], r["limit_share"]) for r in small["rows"]] == [
        (bar, flavor, share) for bar in BARS for flavor in FLAVORS for share in (None, 1.0, 0.5, 0.25)]


def test_run_hands_back_a_copy_of_the_source(lrl):
    result = lrl.run(_matrix()[:3 * 80 * 3])
    result["source"]["regenerate"].append("changed")
    assert len(lrl.SOURCE["regenerate"]) == 2


@pytest.mark.skipif("fork" not in __import__("multiprocessing").get_all_start_methods(),
                    reason="the pool needs the fork start method")
def test_a_fork_pool_of_two_gives_the_one_process_dict(lrl, small):
    # the pool pickles `_seed_rows` by its module's name, which the script registered in sys.modules
    assert json.dumps(lrl.run(_matrix(), workers=2), indent=2) == json.dumps(small, indent=2)


def test_the_cli_writes_the_file_in_workers_and_leaves_no_part_file(lrl, small, tmp_path):
    matrix, out = tmp_path / "m.jsonl", tmp_path / "out.json"
    _write_matrix(matrix, _matrix())
    assert lrl.main(["--matrix", str(matrix), "--out", str(out)]) == 0  # WORKERS processes where fork is there
    assert out.read_text(encoding="utf-8") == json.dumps(small, indent=2) + "\n"
    assert not list(tmp_path.glob("*.part"))


def test_the_cli_table_is_routerbench_s_table(lrl, small, tmp_path, capsys):
    path = tmp_path / "rl.json"
    path.write_text(json.dumps(small, indent=2) + "\n", encoding="utf-8")
    assert lrl.main(["--table", str(path)]) == 0
    assert capsys.readouterr().out == lrl.RB.table(small) + "\n"


def test_the_cli_takes_matrix_with_out_or_table_alone(lrl, tmp_path, capsys):
    for argv in ([], ["--matrix", "m.jsonl"], ["--out", "o.json"], ["--table", "t.json", "--out", "o.json"],
                 ["--table", "t.json", "--matrix", "m.jsonl"]):
        with pytest.raises(SystemExit) as exc:
            lrl.main(argv)
        assert exc.value.code == 2
    capsys.readouterr()


def test_main_returns_2_with_one_error_line_on_a_missing_or_broken_matrix(lrl, tmp_path, capsys):
    broken = tmp_path / "broken.jsonl"
    broken.write_text("{not json\n", encoding="utf-8")
    gap = tmp_path / "gap.jsonl"
    _write_matrix(gap, [o for o in _matrix() if (o.item, o.model) != ("t1-01", "v/b")])
    for matrix in (tmp_path / "missing.jsonl", broken, gap):
        out = tmp_path / "out.json"
        assert lrl.main(["--matrix", str(matrix), "--out", str(out)]) == 2
        err = capsys.readouterr().err.strip().splitlines()
        assert len(err) == 1 and err[0].startswith("error: ")
        assert not out.exists() and not list(tmp_path.glob("*.part"))


# --- the committed file ------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def committed():
    return json.loads(COMMITTED.read_text(encoding="utf-8"))


def _rows(result, bar, flavor):
    return [r for r in result["rows"] if (r["bar"], r["flavor"]) == (bar, flavor)]


def test_the_committed_file_is_small_and_written_as_the_script_writes(committed):
    text = COMMITTED.read_text(encoding="utf-8")
    assert len(text.encode("utf-8")) < 300_000
    assert text == json.dumps(committed, indent=2) + "\n"


def test_the_committed_source_and_config_are_the_scripts(lrl, committed):
    rb = lrl.RB
    assert list(committed)[0] == "source" and committed["source"] == lrl.SOURCE
    assert committed["config"] == {
        "bars": list(BARS), "flavors": list(rb.FLAVORS), "seed": 0, "seeds": [0, 1, 2, 3, 4],
        "calibration_fraction": rb.CALIBRATION_FRACTION, "min_samples": rb.MIN_SAMPLES,
        "confidence": rb.CONFIDENCE, "max_fallbacks": rb.MAX_FALLBACKS, "rate_per_s": rb.RATE_PER_S,
        "window_s": rb.WINDOW_S, "batch_share": 0.0, "shares": list(rb.SHARES)}


def test_the_committed_counts_are_the_datasets(committed):
    routed = json.loads(ROUTED.read_text(encoding="utf-8"))
    models = sorted(s["strategy"][len("model:"):] for s in routed["summary"]
                    if s["strategy"].startswith("model:") and (s["bar"], s["flavor"]) == (0.1, "cost_effective"))
    assert committed["models"] == models and len(models) == 13
    assert committed["tasks"] == 9 == len(routed["tasks"])
    assert committed["held_out_calls"] == HELD_OUT_AT_SEED_0 == committed["held_out_calls_by_seed"][0]
    assert len(committed["held_out_calls_by_seed"]) == 5
    assert len(committed["rows"]) == 64
    assert [(r["bar"], r["flavor"], r["limit_share"]) for r in committed["rows"]] == [
        (bar, flavor, share) for bar in BARS for flavor in FLAVORS for share in (None, 1.0, 0.5, 0.25)]


def test_the_committed_full_limit_rows_are_the_unlimited_ones(committed):
    for bar in BARS:
        for flavor in FLAVORS:
            free, full = _rows(committed, bar, flavor)[:2]
            assert {k: full[k] for k in SUMMARY} == {k: free[k] for k in SUMMARY}
            assert full["calls_moved"] == full["calls_refused"] == 0
            assert full["spread"] == free["spread"]
            assert full["rpm_limits"] == free["peak_requests"] and free["rpm_limits"] is None


def test_the_committed_limits_follow_from_the_peaks(committed):
    limited = 0
    for bar in BARS:
        for flavor in FLAVORS:
            free, *rest = _rows(committed, bar, flavor)
            for row in rest:
                assert row["peak_requests"] is None
                assert row["rpm_limits"] == {m: max(1, math.floor(row["limit_share"] * n))
                                             for m, n in sorted(free["peak_requests"].items()) if n > 0}
                limited += 1
    assert limited == 48


def test_the_routerbench_file_beside_it_is_unchanged():
    # v1.844's sha256, which tests/test_evidence_routerbench_rate_limits.py pins too (row E28f)
    digest = hashlib.sha256((ROOT / "evidence" / "routerbench" / "rate-limits.json").read_bytes()).hexdigest()
    assert digest.startswith("c5f3d9ed")


# --- the pinned file (skips when it is not cached) ---------------------------------------------------------------


def test_each_unlimited_committed_row_is_evaluates_routed_success_and_cost_at_seed_0(lrl, committed,
                                                                                   llmrouterbench_pinned):
    code, _report, path = llmrouterbench_pinned
    assert code == 0
    outcomes = load_outcomes(path)
    rb = lrl.RB
    table, models = rb._table(outcomes)
    free = {}
    for bar in BARS:
        block = rb.routers(table, models, bar, 0)
        order = [(task, item) for task, (_, held) in block.items() for item in held]
        random.Random(0).shuffle(order)
        assert len(order) == HELD_OUT_AT_SEED_0
        for flavor in FLAVORS:
            summary, times = rb.replay(table, block, flavor, order)
            free[(bar, flavor)] = summary, rb.peaks(times)
    met = 0
    for row in evaluate(outcomes, list(BARS), seeds=[0])["summary"]:
        if row["strategy"] != "routed":
            continue
        summary, peak = free[(row["bar"], row["flavor"])]
        assert (summary["success"], summary["cost_usd"]) == (row["success"], row["cost_usd"])
        line = _rows(committed, row["bar"], row["flavor"])[0]
        assert {k: line[k] for k in SUMMARY} == summary and line["peak_requests"] == peak
        met += 1
    assert met == 16  # 8 bars and 2 flavors


@pytest.mark.skipif(not os.environ.get("LLMROUTERBENCH_RATE_LIMITS"),
                    reason="set LLMROUTERBENCH_RATE_LIMITS to regenerate the file from the pinned matrix")
def test_the_pinned_file_regenerates_the_committed_file_byte_for_byte(lrl, llmrouterbench_pinned, tmp_path):
    code, _report, path = llmrouterbench_pinned
    assert code == 0
    out = tmp_path / "rate-limits.json"
    assert lrl.main(["--matrix", str(path), "--out", str(out)]) == 0
    assert out.read_bytes() == COMMITTED.read_bytes()


# --- the spec ----------------------------------------------------------------------------------------------------


def _design_12_7():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [start] = [i for i, line in enumerate(lines) if line.startswith("### 12.7 ")]
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith(("### ", "## ")))
    while not lines[end - 1].strip():  # the blank line before the next heading
        end -= 1
    return lines[start:end]


def test_design_12_7_holds_the_llmrouterbench_rate_limits_bullet_before_the_pointer_to_12_33(committed):
    section = _design_12_7()
    opening = "- LLMRouterBench rate limits (v1.857, row E29a): "
    [bullet] = [line for line in section if line.startswith(opening)]
    # the pointer to 12.33 stays 12.7's last bullet (tests/test_design_budget.py, v1.827); from v1.858 (row E29b)
    # the table bullet sits between them, and from v1.859 (row T121) the module-check bullet after that
    assert section[-4] == bullet and section[-3].startswith("- LLMRouterBench rate-limit table (v1.858, row E29b): ")
    assert section[-2].startswith("- LLMRouterBench module check (v1.859, row T121): ")
    assert section[-1].startswith("- Rate limits (v1.822 to v1.826): ")
    for phrase in ("`python evidence/llmrouterbench/rate_limits.py --matrix PATH --out PATH`",
                   "It is a sibling script, not a dataset-neutral one, so RouterBench's script, commands and "
                   "`rate-limits.json` keep their bytes",
                   "registered in `sys.modules` as `_routerbench_rate_limits` so that a `fork` worker finds its "
                   "`_seed_rows`",
                   "`run(outcomes, bars=BARS, workers=workers)` with its `source` key replaced in place, still the "
                   "first key, by this script's `SOURCE`",
                   "`BARS` are the eight bars of `evidence/llmrouterbench/results.json`, 0.1 to 0.8",
                   "`--table PATH` prints that script's `table`",
                   "with `LLMROUTERBENCH_RATE_LIMITS` set, that the pinned file regenerates it byte for byte",
                   "Its table and reading in `RESULTS.md` are row E29b, and its `evidence` workflow line row E29c"):
        assert phrase in bullet, phrase
    counts = (f"{committed['tasks']} tasks, {len(committed['models'])} models, {committed['held_out_calls']:,} "
              f"held-out calls at seed 0 and {len(committed['rows'])} rows")
    assert counts == "9 tasks, 13 models, 5,973 held-out calls at seed 0 and 64 rows" and counts in bullet
    assert bullet.isascii()


def _changelog_line(version):
    found = [line for line in CHANGELOG.read_text(encoding="utf-8").split("\n") if line.startswith(f"- {version} ")]
    assert len(found) == 1, (version, len(found))
    return found[0]


def test_the_changelog_holds_v1_857_and_its_clause_left_the_status_line():
    # named test_the_changelog_and_the_status_line_hold_v1_857 until v1.862 (row DOC71), whose clause pushed it off
    line = _changelog_line("v1.857")
    assert line.startswith("- v1.857 (2026-12-07): spec, code and tests (12.7, row E29a). ")
    for phrase in ("evidence/llmrouterbench/rate_limits.py runs RouterBench's rate-limit replay, loaded by file path",
                   "64 rows over the five seeds, 5,973 held-out calls at seed 0",
                   "RouterBench's script and file are unchanged"):
        assert phrase in line, phrase
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    # from v1.858 (row E29b), whose clause leads, it comes second, from v1.859 (row T121) third, from v1.860 (row
    # T122) fourth, and from v1.861 (row E29c) fifth, ending the line; from v1.862 (row DOC71) it has left it
    assert status.startswith("Status: v1.864, 2026-12-08 (v1.864, ")
    assert "; v1.857, " not in status and "at the eight bars of its results file (row E29a)" not in status


# --- RESULTS.md `## Under a request limit` (v1.858, row E29b) ----------------------------------------------------

RESULTS_MD = ROOT / "evidence" / "llmrouterbench" / "RESULTS.md"
ROUTERBENCH_COMMITTED = ROOT / "evidence" / "routerbench" / "rate-limits.json"
TABLE_COMMAND = "$ python evidence/llmrouterbench/rate_limits.py --table evidence/llmrouterbench/rate-limits.json"
HEADING = "## Under a request limit"
# `the evidence workflow does not rerun these commands yet;` and `regenerates rate-limits.json` until v1.861 (row E29c)
REGENERATE_LEAD = ("Regenerate (the `evidence` workflow reruns these commands on GitHub and fails if `rate-limits.json` "
                   "changes by a byte, `DESIGN.md` 12.13, v1.861; with the pinned file cached and "
                   "`LLMROUTERBENCH_RATE_LIMITS` set, a test regenerates it byte for byte, 12.7, v1.857):")
# the `aime` line holds the calibration-half sizes of seeds 0 to 4, which only the pinned file gives; the test below
# rebuilds it from that file when it is cached
AIME_LINE = ("- At seed 0 the `aime` calibration half holds 29 of its 60 items, under `min_samples` 30, so no model "
             "clears `aime` at any bar and the router takes the best model available on that half (`on_no_model` "
             "`best_available`, DESIGN 12.3); a seeded sha256 of each item's ID picks its half (DESIGN 12.2), so a "
             "half of 60 need not hold 30, and at seeds 1 to 4 it holds 22, 25, 30 and 28 items: only seed 3's "
             "reaches `min_samples`")


def _section(text, heading):
    start = text.index(f"\n{heading}\n") + 1
    nxt = text.find("\n## ", start + len(heading))
    return text[start:] if nxt == -1 else text[start:nxt + 1]


def _pct(share):
    return f"{100 * share:.1f}%"


def _row(result, bar, flavor, share):
    [row] = [r for r in result["rows"] if (r["bar"], r["flavor"], r["limit_share"]) == (bar, flavor, share)]
    return row


def _answered(result, row):
    return round(row["success"] * result["held_out_calls"]) / (result["held_out_calls"] - row["calls_refused"])


def _limited(result):
    return [r for r in result["rows"] if r["limit_share"] not in (None, 1.0)]


def _span_pct(result, share, key):
    rows = [r for r in result["rows"] if r["limit_share"] == share]
    return _pct(min(r[key] for r in rows)), _pct(max(r[key] for r in rows)), len(rows)


def results_md_lines(result, routed, other):
    """The lines of RESULTS.md's `## Under a request limit` that hold numbers, built from rate-limits.json, the
    50-seed mean of results.json and RouterBench's rate-limits.json (`other`), in the section's order (v1.858)."""
    config = result["config"]
    shares = [f"{round(100 * s)}%" for s in config["shares"]]
    intro = (f"[rate-limits.json](rate-limits.json) replays the held-out items of seed {config['seed']}, "
             f"{result['held_out_calls']:,} calls over the {result['tasks']} tasks, through the library's executor "
             "with RouterBench's replay (`evidence/routerbench/rate_limits.py`, DESIGN 12.33), run here by "
             f"`rate_limits.py` at the {len(config['bars'])} bars of the table above (DESIGN 12.7): each task is "
             f"routed on its calibration half as above, with up to {config['max_fallbacks']} fallbacks, and the calls "
             f"go in one shuffled order, one every {1 / config['rate_per_s']:g} seconds on a fake clock, through one "
             f"rate limiter with a {config['window_s']:g}-second window that every task shares. Every answer is "
             "accepted, so only the limiter moves a call down its route. The unlimited replay runs first; then every "
             f"model's requests-per-minute limit (`rpm_limit`) is set to {', '.join(shares[:-1])} and {shares[-1]} of "
             "the most calls the unlimited replay sent it in any window, rounded down and at least 1. Each call's "
             "outcome and cost are the dataset's records, replayed in a shuffled order: the limiter is the "
             "library's, not throttling seen from a live provider.")
    seeds = config["seeds"]
    columns = ("`limit_share` is that share (`-` for the unlimited replay); `success` is the share of all calls "
               "answered right, a record scored 0.5 counted a miss as above and a call refused whole (every entry of "
               "its route refused) counted wrong at no cost; `success_range` is the lowest and highest `success` of "
               f"the row over seeds {seeds[0]} to {seeds[-1]}; `answered_success` is the share right among the calls "
               "answered; `cost_usd` is the recorded cost of the answered calls; `moved_share` is the share answered "
               "by a fallback, `refused_share` the share refused whole and `refused_range` its lowest and highest "
               f"over the same seeds. Every other column is seed {config['seed']}'s.")
    blind = {round(r["success"], 3) for r in result["rows"] if r["flavor"] == "cost_blind" and r["limit_share"] is None}
    mean = {round(r["success"], 3) for r in routed["summary"]
            if (r["flavor"], r["strategy"]) == ("cost_blind", "routed")}
    assert len(blind) == len(mean) == 1, "cost_blind's success is no longer one number at every bar"
    full = ("- The 100% rows are the unlimited ones: a limit at each model's peak moves no call, and the script raises "
            "an error if one does. The unlimited rows are `evaluate`'s routed success and cost at seed "
            f"{config['seed']}, so they differ from the {len(routed['config']['seeds'])}-seed means above "
            f"(`cost_blind` {blind.pop():.3f} here, "
            f"{mean.pop():.3f} there)")
    half, quarter = config["shares"][1], config["shares"][2]
    lo50, hi50, n50 = _span_pct(result, half, "refused_share")
    olo50, ohi50, on50 = _span_pct(other, half, "refused_share")
    lo25, hi25, _ = _span_pct(result, quarter, "refused_share")
    olo25, ohi25, _ = _span_pct(other, quarter, "refused_share")
    low = min((r for r in result["rows"] if r["limit_share"] == quarter), key=lambda r: r["success"])
    olow = min((r for r in other["rows"] if r["limit_share"] == quarter), key=lambda r: r["success"])
    refuse = (f"- How much a limit refuses: at 50% of each peak, {lo50} to {hi50} of the calls are refused whole at "
              f"seed {config['seed']} over the {n50} rows here, against {olo50} to {ohi50} over RouterBench's {on50}; "
              f"at 25%, {lo25} to {hi25} here, against {olo25} to {ohi25}. The lowest `success` at 25% at seed "
              f"{config['seed']} is {low['success']:.3f} here (bar {low['bar']} `{low['flavor']}`, "
              f"{_pct(low['refused_share'])} refused whole), against {olow['success']:.3f} there (bar {olow['bar']} "
              f"`{olow['flavor']}`)")
    m50, n50m, _ = _span_pct(result, half, "moved_share")
    om50, on50m, _ = _span_pct(other, half, "moved_share")
    m25, n25m, _ = _span_pct(result, quarter, "moved_share")
    om25, on25m, _ = _span_pct(other, quarter, "moved_share")

    def blind_peaks(res):
        peaks = [r["peak_requests"] for r in res["rows"] if r["flavor"] == "cost_blind" and r["limit_share"] is None]
        assert all(p == peaks[0] for p in peaks), "cost_blind's peaks are no longer the same at every bar"
        [named] = {len(r["rpm_limits"]) for r in res["rows"] if r["flavor"] == "cost_blind" and r["rpm_limits"]}
        assert named == sum(1 for n in peaks[0].values() if n > 0)
        return peaks[0], named

    peaks, named = blind_peaks(result)
    opeaks, onamed = blind_peaks(other)
    order = sorted((m for m in peaks if peaks[m] > 0), key=lambda m: (-peaks[m], m))
    window = round(config["rate_per_s"] * config["window_s"])
    listed = [f"`{order[0]}`, peak {peaks[order[0]]} of the {window} calls a {config['window_s']:g}-second window "
              "holds"] + [f"`{m}` {peaks[m]}" for m in order[1:]]
    move = ("- Where the refused calls move: a call whose first entry is refused goes to the next entry of its route, "
            f"and one refused at every entry is refused whole. At 50%, at seed {config['seed']}, a fallback answers "
            f"{m50} to {n50m} of the calls here, against {om50} to {on50m} on RouterBench, and at 25% {m25} to {n25m}, "
            f"against {om25} to "
            f"{on25m}. A model the unlimited replay never called gets no limit and takes every call moved to it: "
            f"seed {config['seed']}'s `cost_blind` limits name {named} of the {len(result['models'])} models here ("
            + ", ".join(listed[:-1]) + f" and {listed[-1]}), against {onamed} of {len(other['models'])} on "
            f"RouterBench, whose largest peak, {max(opeaks.values())}, is nearly all of a window")
    clear = [r for r in _limited(result) if r["calls_refused"] == 0]
    assert {(r["bar"], r["flavor"]) for r in clear} == {(0.6, "cost_effective")} and len(clear) == 2
    free = _row(result, 0.6, "cost_effective", None)
    a, b = _row(result, 0.6, "cost_effective", half), _row(result, 0.6, "cost_effective", quarter)
    # v1.859 (row T121, review iter-765 nit 3): the file holds each model's limit and no route, so it cannot say why
    assert not [key for row in result["rows"] for key in row if "route" in key]
    zero = (f"- Bar 0.6 `cost_effective` refuses no call whole at 50% or 25% at seed {config['seed']} (the file "
            "records each model's limit, not each route, so it does not show why); a fallback answers "
            f"{_pct(a['moved_share'])} and "
            f"{_pct(b['moved_share'])} of the calls, and `success` is {a['success']:.3f} and {b['success']:.3f} "
            f"against {free['success']:.3f} unlimited; over the seeds those rows reach {a['spread']['success'][0]:.3f} "
            f"and {b['spread']['success'][0]:.3f}, with up to {_pct(a['spread']['refused_share'][1])} and "
            f"{_pct(b['spread']['refused_share'][1])} refused whole")
    floor = min(_limited(result), key=lambda r: _answered(result, r))
    ofloor = min(_limited(other), key=lambda r: _answered(other, r))
    floor_free = _row(result, floor["bar"], floor["flavor"], None)
    floor_line = ("- `success` is a floor, since a caller would queue or retry a refused call; over the answered calls "
                  f"alone the lowest at seed {config['seed']} is {_answered(result, floor):.3f} (bar {floor['bar']} "
                  f"`{floor['flavor']}` at {round(100 * floor['limit_share'])}%, {floor_free['success']:.3f} "
                  f"unlimited), against RouterBench's {_answered(other, ofloor):.3f}")
    counts = result["held_out_calls_by_seed"]
    widest = max(result["rows"], key=lambda r: r["spread"]["success"][1] - r["spread"]["success"][0])
    where = "unlimited" if widest["limit_share"] is None else f"at {round(100 * widest['limit_share'])}%"
    limited = _limited(result)
    harsh = [r for r in limited if r["success"] == r["spread"]["success"][0]
             and r["refused_share"] == r["spread"]["refused_share"][1]]
    assert all(r in harsh for r in limited if r["flavor"] == "cost_blind"), "a cost_blind row's seed 0 is not harsh"
    olimited = _limited(other)
    mild = [r for r in olimited if r["success"] == r["spread"]["success"][1]
            and r["refused_share"] == r["spread"]["refused_share"][0]]
    seeds_line = (f"- Over the {len(seeds)} seeds {seeds[0]} to {seeds[-1]}, each with its own split, order and limits "
                  f"({min(counts):,} to {max(counts):,} held-out calls), the widest `success` range of any row is "
                  f"{widest['spread']['success'][1] - widest['spread']['success'][0]:.3f} (bar {widest['bar']} "
                  f"`{widest['flavor']}` {where}); seed {seeds[0]}'s `success` is the lowest of its range, and its "
                  f"`refused_share` the highest, in {len(harsh)} of the {len(limited)} limited rows, every "
                  f"`cost_blind` one among them, while on RouterBench seed {seeds[0]}'s `success` is the highest of its "
                  f"range, and its `refused_share` the lowest, in {len(mild)} of its {len(olimited)}, so read each "
                  f"seed-{seeds[0]} number with its range")
    return [intro, columns, full, refuse, move, zero, floor_line, seeds_line]


def test_results_md_ends_with_the_request_limit_section_and_its_table(lrl, committed):
    text = RESULTS_MD.read_text(encoding="utf-8")
    section = _section(text, HEADING)
    assert text.endswith(section) and text.count(f"\n{HEADING}\n") == 1
    assert text.index("\n## Regenerate\n") < text.index(f"\n{HEADING}\n")
    block = "```text\n" + TABLE_COMMAND + "\n" + lrl.table(committed) + "\n```\n"
    assert section.count(block) == 1
    assert section.isascii() and not re.search(r"(?m)(^|[\s(])/(Users|home)/", section)


def test_results_md_lines_are_built_from_the_two_rate_limit_files_and_the_results_file(committed):
    routed = json.loads(ROUTED.read_text(encoding="utf-8"))
    other = json.loads(ROUTERBENCH_COMMITTED.read_text(encoding="utf-8"))
    lines = _section(RESULTS_MD.read_text(encoding="utf-8"), HEADING).split("\n")
    built = results_md_lines(committed, routed, other)
    for line in built:
        assert lines.count(line) == 1, line[:80]
    # in order: the intro, the columns, the table, then the bullets with the aime line second
    places = [lines.index(line) for line in built]
    assert places == sorted(places)
    assert lines.count(AIME_LINE) == 1 and places[2] < lines.index(AIME_LINE) < places[3]
    assert [x for x in lines if x.startswith("- ")] == [built[2], AIME_LINE] + built[3:]
    assert not any(x.startswith("- ") and x.endswith(".") for x in lines)


def test_results_md_regenerate_block_is_the_files_commands_and_the_table_line(committed):
    lines = _section(RESULTS_MD.read_text(encoding="utf-8"), HEADING).split("\n")
    assert lines.count(REGENERATE_LEAD) == 1
    commands = ["python -m pip install -e ."] + list(committed["source"]["regenerate"]) + [TABLE_COMMAND[2:]]
    text = "\n".join(lines)
    assert text.count("```bash\n") == 1
    assert ("\n" + REGENERATE_LEAD + "\n\n```bash\n" + "\n".join(commands) + "\n```\n") in text
    # the script's two lines, which the `## Regenerate` block above does not hold
    regenerate = _section(RESULTS_MD.read_text(encoding="utf-8"), "## Regenerate")
    assert "rate_limits.py" not in regenerate


def test_the_aime_line_is_the_pinned_split_at_each_seed(lrl, llmrouterbench_pinned):
    code, _report, path = llmrouterbench_pinned
    assert code == 0
    rb = lrl.RB
    table, _models = rb._table(load_outcomes(path))
    items = table["aime"]
    sizes = [len(rb.split_items(items, seed, rb.CALIBRATION_FRACTION)[0]) for seed in lrl.SEEDS]
    reached = [seed for seed, size in zip(lrl.SEEDS, sizes) if size >= rb.MIN_SAMPLES]
    # v1.859 (row T121): one seed's half reaches min_samples, and the halves are not all half of the items
    assert len(reached) == 1 and len(items) % 2 == 0 and any(size != len(items) // 2 for size in sizes)
    line = (f"- At seed 0 the `aime` calibration half holds {sizes[0]} of its {len(items)} items, under `min_samples` "
            f"{rb.MIN_SAMPLES}, so no model clears `aime` at any bar and the router takes the best model available on "
            "that half (`on_no_model` `best_available`, DESIGN 12.3); a seeded sha256 of each item's ID picks its "
            f"half (DESIGN 12.2), so a half of {len(items)} need not hold {len(items) // 2}, and at seeds 1 to 4 it "
            "holds " + ", ".join(str(s) for s in sizes[1:-1]) + f" and {sizes[-1]} items: only seed {reached[0]}'s "
            "reaches `min_samples`")
    assert sizes[0] < rb.MIN_SAMPLES and line == AIME_LINE


def test_design_12_7_holds_the_v1_858_table_bullet_before_the_pointer_to_12_33():
    section = _design_12_7()
    [bullet] = [line for line in section if line.startswith("- LLMRouterBench rate-limit table (v1.858, row E29b): ")]
    # from v1.859 (row T121) the module-check bullet sits between it and the pointer
    assert section[-3] == bullet and section[-1].startswith("- Rate limits (v1.822 to v1.826): ")
    for phrase in ("`evidence/llmrouterbench/RESULTS.md` ends with `## Under a request limit`, after `## Regenerate`, "
                   "in the shape of RouterBench's (12.33)",
                   # `seven readings beside RouterBench's file` until v1.859 (row T121, review iter-765 nit 1)
                   "the `--table` block of `rate-limits.json`, seven readings, four beside RouterBench's file, and",
                   # `which the evidence workflow does not rerun yet: row E29c)` until v1.861 (row E29c)
                   "a regenerate block of its own (install, convert and the script's two lines, which the `evidence` "
                   "workflow reruns from v1.861, 12.13)",
                   "builds each line that holds a number from the two `rate-limits.json` files and `results.json`, "
                   "and the `aime` split sizes from the pinned file when it is cached"):
        assert phrase in bullet, phrase
    assert bullet.isascii() and len(bullet.encode("utf-8")) <= 700
    # the seven readings are the section's bullets, and four of them name RouterBench (v1.859, row T121)
    text = _section(RESULTS_MD.read_text(encoding="utf-8"), HEADING)
    readings = [line for line in text.split("\n") if line.startswith("- ")]
    assert len(readings) == 7 and sum("RouterBench" in line for line in readings) == 4


def test_the_changelog_holds_v1_858_and_its_clause_left_the_status_line(committed):
    # named ..._comes_fifth_in_the_status_line until v1.863 (row E30a), whose clause pushed it off
    # named test_the_changelog_ends_with_v1_858_and_the_status_line_leads_with_it until v1.859 (row T121), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.860 (row T122), then
    # ..._comes_third_in_the_status_line until v1.861 (row E29c), then ..._comes_fourth_in_the_status_line until
    # v1.862 (row DOC71)
    other = json.loads(ROUTERBENCH_COMMITTED.read_text(encoding="utf-8"))
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-7]
    assert last == _changelog_line("v1.858")
    assert last.startswith("- v1.858 (2026-12-07): docs and tests (12.7, row E29b). ")
    lo, hi, _ = _span_pct(committed, 0.5, "refused_share")
    olo, ohi, _ = _span_pct(other, 0.5, "refused_share")
    assert (lo, hi, olo, ohi) == ("0.0%", "34.5%", "6.2%", "33.7%")
    for phrase in ("evidence/llmrouterbench/RESULTS.md ends with `## Under a request limit`",
                   f"at 50% of each peak, {lo} to {hi} of seed 0's calls are refused whole here, against {olo} to "
                   f"{ohi} on RouterBench",
                   "a regenerate block with the script's two lines",
                   "No package module, script, README or results file changes."):
        assert phrase in last, phrase
    assert last.isascii()
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.864, 2026-12-08 (v1.864, ")
    # `(row E29b); v1.857, ` until v1.862 (row DOC71), whose clause pushed v1.857's off, so this one ended the line
    # until v1.863 (row E30a), whose clause pushed it off
    assert "; v1.858, " not in status and "its reading beside RouterBench's (row E29b)" not in status
    assert status.count("; v1.") == 4 and "; v1.854, " not in status and "; v1.855, " not in status
    assert "; v1.856, " not in status and "; v1.857, " not in status  # from v1.861 (row E29c) and v1.862 (row DOC71)


# --- the module check and the readings' words (v1.859, row T121) ------------------------------------------------


def test_the_script_s_docstrings_state_the_module_check(lrl):
    doc = " ".join(lrl._routerbench.__doc__.split())
    for phrase in ("is reused only if its ``__file__`` resolves to that script", "``ImportError``",
                   "another checkout's replay", "(v1.859)",
                   "one whose ``__file__`` is not a path (an int, bytes, or a path-like that gives bytes) raises the "
                   "same ``ImportError``, not ``TypeError`` (v1.860)"):
        assert phrase in doc, phrase


def test_design_12_7_holds_the_v1_859_module_check_bullet_before_the_pointer_to_12_33():
    section = _design_12_7()
    # `reuses a module under its name` until v1.860 (row T122, review iter-766 nit 5)
    bullet = ("- LLMRouterBench module check (v1.859, row T121): `_routerbench()` reuses `_routerbench_rate_limits` "
              "only if its `__file__` resolves to RouterBench's script, else raises `ImportError`")
    assert section[-2] == bullet and section[-1].startswith("- Rate limits (v1.822 to v1.826): ")
    assert sum(line == bullet for line in DESIGN.read_text(encoding="utf-8").split("\n")) == 1


def test_the_changelog_holds_v1_859_and_its_clause_left_the_status_line():
    # named ..._comes_fifth_in_the_status_line until v1.864 (row T124), whose clause pushed it off
    # named ..._comes_fourth_in_the_status_line until v1.863 (row E30a), whose clause leads
    # named test_the_changelog_ends_with_v1_859_and_the_status_line_leads_with_it until v1.860 (row T122), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.861 (row E29c), then
    # ..._comes_third_in_the_status_line until v1.862 (row DOC71)
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-6]
    assert last == _changelog_line("v1.859")
    assert last.startswith("- v1.859 (2026-12-07): spec, code, docs and tests (12.7, row T121, review iter-765 "
                           "should-fix 1 and nits 1 and 3 to 5, review iter-764 nit 1). ")
    for phrase in ("evidence/llmrouterbench/rate_limits.py reuses a module registered as `_routerbench_rate_limits` "
                   "only if its `__file__` resolves to RouterBench's script, else raises `ImportError`.",
                   "RESULTS.md's moved spans say seed 0, the bar 0.6 reading gives no count as a cause",
                   "only seed 3's reaches `min_samples`", "both rate-limits.json files are unchanged."):
        assert phrase in last, phrase
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.864, 2026-12-08 (v1.864, ")
    # its clause ended the line from v1.863 (row E30a) until v1.864 (row T124), whose clause pushed it off
    assert "; v1.859, " not in status and "read no count as a cause (row T121)" not in status
    assert status.count("; v1.") == 4 and "; v1.855, " not in status and "; v1.856, " not in status
    assert "; v1.857, " not in status and "; v1.858, " not in status  # from v1.862 (row DOC71) and v1.863 (row E30a)
    # (row T119) until v1.860 (row T122), whose clause pushed v1.855's off, then (row T120) until v1.861 (row E29c),
    # then (row E29a) until v1.862 (row DOC71), then (row E29b) until v1.863 (row E30a), then (row T121) until
    # v1.864 (row T124)
    assert status.endswith(" (row T122); earlier versions are in CHANGELOG.md)")


# --- the module check's non-path case and the CHANGELOG trace of v1.859's amendment (v1.860, row T122) -----------


def test_the_changelog_holds_v1_860_and_its_clause_comes_fifth_in_the_status_line():
    # named ..._comes_third_in_the_status_line until v1.864 (row T124), whose clause leads; from v1.863 (row E30a),
    # whose clause led, it came fourth under that name
    # named test_the_changelog_ends_with_v1_860_and_the_status_line_leads_with_it until v1.861 (row E29c), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.862 (row DOC71)
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-5]
    assert last == _changelog_line("v1.860")
    assert last.startswith("- v1.860 (2026-12-07): spec, code and tests (12.7, row T122, review iter-766 should-fix 1 "
                           "and nits 1, 2, 4 and 5). ")
    for phrase in ("evidence/llmrouterbench/rate_limits.py raises the same `ImportError` for a registered module "
                   "whose `__file__` is not a path, not a `TypeError`, and reuses a symlink to RouterBench's script.",
                   # review iter-766 should-fix 1: v1.859 amended 12.7's v1.858 bullet in place with no trace here
                   "12.7's v1.858 bullet was amended at v1.859 to count four of its seven readings beside "
                   "RouterBench's",
                   "its v1.859 bullet now names `_routerbench_rate_limits`",
                   "both rate-limits.json files are unchanged."):
        assert phrase in last, phrase
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    # the trace says what 12.7 holds, and v1.859's own line does not say it
    section = _design_12_7()
    [table] = [line for line in section if line.startswith("- LLMRouterBench rate-limit table (v1.858, row E29b): ")]
    assert "seven readings, four beside RouterBench's file" in table
    assert "four" not in _changelog_line("v1.859") and "seven readings beside RouterBench's file" in _changelog_line(
        "v1.858")
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.864, 2026-12-08 (v1.864, ")
    assert status.count("; v1.860, spec, code and tests: LLMRouterBench's rate-limit script refuses a registered module "
                        "whose `__file__` is not a path with the same `ImportError`, and the CHANGELOG traces v1.859's "
                        "amended reading count (row T122); earlier versions are in CHANGELOG.md)") == 1
    # `(row T122); v1.859, ` until v1.864 (row T124), whose clause pushed v1.859's off, so this one ends the line
    assert status.count("; v1.") == 4 and status.isascii() and "; v1.855, " not in status and "; v1.856, " not in status
    assert "; v1.857, " not in status and "; v1.859, " not in status  # from v1.862 (row DOC71) and v1.864 (row T124)
    # (row T120) until v1.861 (row E29c), then (row E29a) until v1.862 (row DOC71), then (row E29b) until v1.863
    # (row E30a), then (row T121) until v1.864 (row T124)
    assert status.endswith(" (row T122); earlier versions are in CHANGELOG.md)")
