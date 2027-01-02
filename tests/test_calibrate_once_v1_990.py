"""DESIGN 4.3 and 10 v1.990 (row CAL1, SCOUT iter 940): a stats file records each results file `calibrate` merged.

To v1.989 `calibrate` run twice on one results file into one stats file counted its trials twice with exit 0, so the
demo's first 40 outcome rows of `demo/atlas-max` (36 correct) gave 36 of 40, bound 0.7695, and then 72 of 80,
0.8149, past the demo task's `min_samples` of 50, on no new evidence. From v1.990 `Stats` records the sha256 of each
results file `calibrate` merged into it, `"results_sha256"` the saved file's last key, and `calibrate` refuses a
results file whose digest the stats file records, exit 2, neither file changed. Committed ahead of the code (v1.990
red commit).
"""

import ast
import contextlib
import gzip
import hashlib
import io
import json
from pathlib import Path

import pytest

from model_routing import run_demo
from model_routing.cli import main
from model_routing.stats import Stats, calibrate_from_results

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
TASK = "demo_faithfulness_judge"
A = "a" * 64
B = "0123456789abcdef" * 4
A_NL = A + "\n"   # row CAL1a (review iter-941 nit 4): taken by a `$` match, refused by `fullmatch`


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    run_demo(out)
    return out


def first_rows(demo, tmp_path, n=40, name="r.jsonl"):
    """The demo's first n outcome rows, one task and `demo/atlas-max`, as a results file."""
    lines = (demo / "outcomes.jsonl").read_text(encoding="utf-8").splitlines(keepends=True)[:n]
    path = tmp_path / name
    path.write_text("".join(lines), encoding="utf-8")
    return path


def refusal(results, stats):
    return (f"error: {results} is merged into {stats} already (results sha256 {digest(results)}), so calibrating it "
            "again would count its trials twice\n")


# --- the command ------------------------------------------------------------------------------------------------

def test_a_second_run_exits_2_and_changes_neither_file(demo, tmp_path):
    results, stats, outcomes = first_rows(demo, tmp_path), tmp_path / "s.json", tmp_path / "o.jsonl"
    args = ["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)]
    code, out, err = run(args)
    assert code == 0 and err == ""
    assert f"{TASK}  demo/atlas-max  36         40      0.7695\n" in out
    saved = json.loads(stats.read_text(encoding="utf-8"))
    # from v1.1006 (row CAL8) the demo rows' item keys come before the digest (4.3 v1.1006)
    assert list(saved) == ["stats", "results_items", "results_sha256"] and saved["results_sha256"] == [digest(results)]
    before = stats.read_bytes(), outcomes.read_bytes()
    code, out, err = run(args)
    assert (code, out, err) == (2, "", refusal(results, stats))
    assert (stats.read_bytes(), outcomes.read_bytes()) == before
    assert len(outcomes.read_text(encoding="utf-8").splitlines()) == 40


def test_a_second_run_without_outcomes_is_refused_too(demo, tmp_path):
    results, stats = first_rows(demo, tmp_path), tmp_path / "s.json"
    args = ["calibrate", "--results", str(results), "--stats", str(stats)]
    assert run(args)[0] == 0
    before = stats.read_bytes()
    assert run(args) == (2, "", refusal(results, stats))
    assert stats.read_bytes() == before
    assert Stats.load(stats).get(TASK, "demo/atlas-max") == (36, 40)
    # the digest is the one --outcomes prints, the results file's bytes as stored
    assert digest(results) == "f0899b646fc438acfc70e115b351c911db3f69be2f64a8bfac2059324d19ebee"


def test_a_refused_second_run_creates_no_outcomes_file(demo, tmp_path):
    # row CAL1a (review iter-941 nit 2): v1.990's `created` half, a FILE that the first run, without --outcomes,
    # did not name
    results, stats, outcomes = first_rows(demo, tmp_path), tmp_path / "s.json", tmp_path / "o.jsonl"
    assert run(["calibrate", "--results", str(results), "--stats", str(stats)])[0] == 0
    before = stats.read_bytes()
    args = ["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)]
    assert run(args) == (2, "", refusal(results, stats))
    assert not outcomes.exists() and stats.read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["r.jsonl", "s.json"]


def test_a_different_results_file_still_merges_and_is_recorded_after_the_first(demo, tmp_path):
    first, stats = first_rows(demo, tmp_path), tmp_path / "s.json"
    lines = (demo / "outcomes.jsonl").read_text(encoding="utf-8").splitlines(keepends=True)
    second = tmp_path / "r2.jsonl"
    second.write_text("".join(lines[40:50]), encoding="utf-8")
    assert run(["calibrate", "--results", str(first), "--stats", str(stats)])[0] == 0
    code, out, err = run(["calibrate", "--results", str(second), "--stats", str(stats)])
    assert code == 0 and err == ""
    held = Stats.load(stats)
    assert held.results_sha256() == (digest(first), digest(second))
    counted = calibrate_from_results(json.loads(x) for x in lines[:50])
    assert held.items() == counted.items()


def test_a_stats_file_written_before_the_version_loads_merges_and_gains_the_record(demo, tmp_path):
    results, stats = first_rows(demo, tmp_path), tmp_path / "s.json"
    older = first_rows(demo, tmp_path, n=10, name="old.jsonl")
    calibrate_from_results(json.loads(x) for x in older.read_text(encoding="utf-8").splitlines()).save(stats)
    assert "results_sha256" not in json.loads(stats.read_text(encoding="utf-8"))   # as v1.989 wrote it
    assert Stats.load(stats).results_sha256() == ()
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(stats)])
    assert code == 0 and err == ""
    held = Stats.load(stats)
    s10 = calibrate_from_results(json.loads(x) for x in older.read_text(encoding="utf-8").splitlines())
    s40 = calibrate_from_results(json.loads(x) for x in results.read_text(encoding="utf-8").splitlines())
    assert held.items() == s10.merge(s40).items()
    assert held.results_sha256() == (digest(results),)


def test_select_and_select_workflow_read_a_file_with_the_record_as_its_twin_without(demo, tmp_path):
    results, stats = demo / "outcomes.jsonl", tmp_path / "s.json"
    assert run(["calibrate", "--results", str(results), "--stats", str(stats)])[0] == 0
    twin = tmp_path / "twin.json"
    raw = json.loads(stats.read_text(encoding="utf-8"))
    del raw["results_sha256"]
    twin.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
    common = ["--registry", str(demo / "models.json"), "--tasks", str(demo / "tasks.json")]
    for extra in ([], ["--json"], ["--flavor", "cost_blind"]):
        held = run(["select", TASK, *common, "--stats", str(stats), *extra])
        bare = run(["select", TASK, *common, "--stats", str(twin), *extra])
        assert held == bare and held[0] == 0
    runs, wstats = demo / "workflow-runs.jsonl", tmp_path / "w.json"
    assert run(["calibrate", "--results", str(runs), "--stats", str(wstats),
                "--workflows", str(demo / "workflows.json")])[0] == 0
    raw = json.loads(wstats.read_text(encoding="utf-8"))
    assert list(raw) == ["stats", "workflow_runs", "results_sha256"] and raw["results_sha256"] == [digest(runs)]
    del raw["results_sha256"]
    wtwin = tmp_path / "wtwin.json"
    wtwin.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
    wcommon = ["demo_review", "--workflows", str(demo / "workflows.json"), "--tasks",
               str(demo / "workflow-tasks.json"), "--registry", str(demo / "models.json")]
    held = run(["select-workflow", *wcommon, "--stats", str(wstats)])
    assert held == run(["select-workflow", *wcommon, "--stats", str(wtwin)]) and held[0] == 0


def test_the_record_check_comes_after_the_outcomes_checks(demo, tmp_path):
    results, stats = first_rows(demo, tmp_path), tmp_path / "s.json"
    assert run(["calibrate", "--results", str(results), "--stats", str(stats)])[0] == 0
    before = stats.read_bytes()
    # an --outcomes path naming the results file is refused by v1.602's check first
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(results)])
    assert (code, out) == (2, "") and err == f"error: --outcomes {results} names the results or the stats file\n"
    assert stats.read_bytes() == before


def no_item(demo, tmp_path):
    """The demo's first 40 rows with the third row's `item` dropped, which calibrate takes and item_outcomes refuses."""
    rows = [json.loads(x) for x in (demo / "outcomes.jsonl").read_text(encoding="utf-8").splitlines()[:40]]
    del rows[2]["item"]
    path = tmp_path / "r.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path, rows[2]


@pytest.mark.parametrize("case", ["stats", "item", "gzip"])
def test_the_record_check_comes_after_each_check_of_v1_602_and_v1_968(demo, tmp_path, case):
    # row CAL1a (review iter-941 nit 3): 10 v1.990's `after every check of v1.602, v1.723 and v1.968`, a FILE
    # naming the stats file and a row item_outcomes refuses (v1.602) and a gzip-compressed FILE (v1.968), with the
    # results-file case above and v1.723's in tests/test_calibrate_workflows.py
    results, row = no_item(demo, tmp_path) if case == "item" else (first_rows(demo, tmp_path), None)
    stats, outcomes = tmp_path / "s.json", tmp_path / "o.jsonl"
    assert run(["calibrate", "--results", str(results), "--stats", str(stats)])[0] == 0
    assert Stats.load(stats).results_sha256() == (digest(results),)
    if case == "stats":
        outcomes, words = stats, f"--outcomes {stats} names the results or the stats file"
    elif case == "item":
        words = f"an outcome row needs a non-empty string 'item': {row!r}"
    else:
        outcomes.write_bytes(gzip.compress(b""))
        words = (f"--outcomes {outcomes} is a gzip-compressed file (its first two bytes are 0x1f 0x8b), and calibrate "
                 "appends plain lines, which would leave it unreadable: decompress it or name another file")
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)])
    assert (code, out, err) == (2, "", f"error: {words}\n")
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


# --- Stats ------------------------------------------------------------------------------------------------------

def test_record_results_takes_a_lowercase_hex_digest_once():
    stats = Stats()
    assert stats.results_sha256() == ()
    stats.record_results(A)
    stats.record_results(B)
    assert stats.results_sha256() == (A, B)
    with pytest.raises(ValueError) as caught:
        stats.record_results(A)
    assert str(caught.value) == f"results sha256 {A} is recorded already"
    for bad in ("A" * 64, "a" * 63, "a" * 65, "g" * 64, A_NL, "", None, 5, True, b"a" * 64, ["a" * 64]):
        with pytest.raises(ValueError) as caught:
            stats.record_results(bad)
        assert str(caught.value) == f"a results sha256 is 64 lowercase hex digits, got {bad!r}"
    assert stats.results_sha256() == (A, B)


def test_merge_keeps_both_records_in_order_and_refuses_one_both_hold():
    left, right = Stats(), Stats()
    left.add("t", "m/a", 1, 2)
    right.add("t", "m/a", 3, 4)
    left.record_results(A)
    right.record_results(B)
    merged = left.merge(right)
    assert merged.results_sha256() == (A, B) and merged.get("t", "m/a") == (4, 6)
    assert right.merge(left).results_sha256() == (B, A)
    assert left.results_sha256() == (A,) and right.results_sha256() == (B,)
    assert Stats().merge(Stats()).results_sha256() == ()
    twice = Stats()
    twice.record_results(A)
    with pytest.raises(ValueError) as caught:
        left.merge(twice)
    assert str(caught.value) == (f"results sha256 {A} is recorded in both stats, so merging them would count its "
                                 "file's trials twice")


def test_save_writes_the_record_last_and_only_when_held(tmp_path):
    stats = Stats()
    stats.add("t", "m/a", 1, 2)
    bare = tmp_path / "bare.json"
    stats.save(bare)
    assert bare.read_text(encoding="utf-8") == json.dumps(
        {"stats": [{"task": "t", "model": "m/a", "successes": 1, "trials": 2}]}, indent=2) + "\n"
    stats.record_results(B)
    stats.record_results(A)
    held = tmp_path / "held.json"
    stats.save(held)
    raw = json.loads(held.read_text(encoding="utf-8"))
    assert list(raw) == ["stats", "results_sha256"] and raw["results_sha256"] == [B, A]
    assert Stats.load(held).results_sha256() == (B, A)
    assert Stats.load(held).items() == Stats.load(bare).items()


@pytest.mark.parametrize("value, words", [
    ("x", "'results_sha256' must be a list, got 'x'"),
    (None, "'results_sha256' must be a list, got None"),
    ({"a": 1}, "'results_sha256' must be a list, got {'a': 1}"),
    (["A" * 64], "a results sha256 is 64 lowercase hex digits, got '" + "A" * 64 + "'"),
    ([None], "a results sha256 is 64 lowercase hex digits, got None"),
    ([7], "a results sha256 is 64 lowercase hex digits, got 7"),
    ([A_NL], f"a results sha256 is 64 lowercase hex digits, got {A_NL!r}"),   # row CAL1a (review iter-941 nit 4)
    ([A, A], f"results sha256 {A} is recorded already"),
])
def test_load_refuses_a_bad_record_naming_the_file(tmp_path, value, words):
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"stats": [], "results_sha256": value}), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        Stats.load(path)
    assert str(caught.value) == f"{path}: {words}"


def test_calibrate_from_results_records_nothing(demo):
    rows = [json.loads(x) for x in (demo / "outcomes.jsonl").read_text(encoding="utf-8").splitlines()[:5]]
    assert calibrate_from_results(rows).results_sha256() == ()


def test_the_demo_stats_file_records_nothing(demo):
    assert "results_sha256" not in json.loads((demo / "stats.json").read_text(encoding="utf-8"))


def test_calibrate_and_load_are_the_two_callers_of_record_results():
    calls = []
    for path in sorted((ROOT / "model_routing").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for func in ast.walk(tree):
            if isinstance(func, ast.FunctionDef):
                for node in ast.walk(func):
                    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                            and node.func.attr == "record_results"):
                        calls.append((path.name, func.name))
    assert calls == [("cli.py", "_cmd_calibrate"), ("stats.py", "load")]


# --- the spec, CHANGELOG and Status lines -----------------------------------------------------------------------

def section(start, stop):
    text = DESIGN.read_text(encoding="utf-8")
    return text[text.index(start):text.index(stop)]


def item(lines, prefix):
    [head] = [i for i, x in enumerate(lines) if x.startswith(prefix)]
    stop = next(i for i in range(head + 1, len(lines)) if not lines[i].startswith("  - "))
    return head, stop


def test_design_4_3_holds_v1_990_before_v1_1000():
    # named test_design_4_3_ends_with_v1_990 until v1.1000 (row STATS1), whose block follows it
    lines = section("### 4.3 ", "### 4.4 ").split("\n")
    head, stop = item(lines, "- v1.990 results files merged into a stats file (row CAL1, SCOUT iter 940; 10 v1.990): ")
    assert lines[stop].startswith("- v1.1000 a stats file saved whole (row STATS1, SCOUT iter 950): ")  # from v1.1000
    assert lines[head - 1].startswith("  - unchanged: a row without the four, the `Stats` it builds")
    subs = [x[4:].split(":", 1)[0] for x in lines[head + 1:stop]]
    assert subs == ["`Stats`", "`.merge(other)`", "Files", "Code", "Stated limits", "Unchanged"]
    body = "\n".join(lines[head:stop])
    for word in ("36 of 40, `lower_bound_95` 0.7695, and the same command again 72 of 80, 0.8149",
                 "`.results_sha256() -> tuple[str, ...]`", "`.record_results(sha256) -> None`",
                 "`results sha256 <hex> is recorded already`",
                 "`results sha256 <hex> is recorded in both stats, so merging them would count its file's trials twice`",
                 "as the object's last key", "a Stats that records none writes v1.989's bytes",
                 "so it records nothing and checks nothing", "the one caller of `.record_results` in model_routing/",
                 "`model_routing.__all__`"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH)
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head:stop])


def test_design_10_holds_v1_990_after_v1_972_under_calibrate():
    lines = section("## 10. ", "## 11. ").split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith("  - v1.990 once per results file (row CAL1, SCOUT iter 940; "
                                                           "4.3 v1.990): ")]
    assert lines[at - 1].startswith("  - v1.972 tests (tests/test_design_hash_as_stored_v1_972.py): ")
    assert lines[at + 1].startswith("  - v1.990 earlier words: ")
    assert lines[at + 2].startswith("  - v1.990 tests (tests/test_calibrate_once_v1_990.py): ")
    assert lines[at + 3].startswith("  - v1.993 bytes words (row DOC111, ")  # from v1.993, whose sub-bullets follow
    body = "\n".join(lines[at:at + 3])
    for word in ("`error: RESULTS is merged into STATS already (results sha256 HEX), so calibrating it again would "
                 "count its trials twice`", "with or without `--outcomes`",
                 "so after every check of v1.602, v1.723 and v1.968",
                 "its stdout and stderr keep v1.989's bytes, and so does every README transcript",
                 "v1.723's `a results file calibrated twice counts its runs twice, as its trials`",
                 "5.2 v1.726's second-run counts are v1.989's"):
        assert body.count(word) == 1, word
    # the earlier words it quotes are where it says
    ten = section("## 10. ", "## 11. ")
    for quoted in ("a results file calibrated twice counts its trials twice in the stats and appends its records twice",
                   "a results file calibrated twice counts its runs twice, as its trials",
                   "A results file calibrated twice counts its trials twice in the stats"):
        assert ten.count(quoted) == 2, quoted   # its own line, and the v1.990 sub-bullet's quote
    assert body.isascii() and not any(d in body for d in NO_DASH)
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[at:at + 3])


LINE = ("- v1.990 (2026-12-16): spec, code and tests (4.3, 10, row CAL1, SCOUT iter 940). A stats file records the "
        "sha256 of each results file `calibrate` merged into it, as `\"results_sha256\"`, its last key, and "
        "`calibrate` refuses a results file it records, exit 2, both files unchanged, where v1.989 counted its "
        "trials again with exit 0. A stats file without the key loads and merges as before, and `calibrate` prints "
        "v1.989's bytes, so no README transcript or evidence file changes.")
CLAUSE = ("v1.990, spec, code and tests: a stats file records the sha256 of each results file `calibrate` merged "
          "into it, and `calibrate` refuses one it records, exit 2, so a file calibrated twice no longer doubles its "
          "trials and lifts a route toward its bar with exit 0 (row CAL1)")


def test_the_changelog_holds_v1_990_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_990_and_the_status_line_leads_with_it until v1.991 (row DOC109),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_990_and_its_clause_comes_second_in_the_status_line until v1.994 (row CAL3),
    # whose clause pushed v1.989's off, so v1.990's was the line's last, and
    # test_the_changelog_holds_v1_990_and_its_clause_ends_the_status_line until v1.995 (row CAL3b), whose clause
    # pushed v1.990's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-215] == LINE
    assert changelog[-216].startswith("- v1.989 (2026-12-16): ")
    assert sum(x.startswith("- v1.990 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "; v1.990, " not in status and "(row CAL1)" not in status and CLAUSE not in status  # from v1.995
    assert "; v1.985, " not in status and "(row REG3)" not in status  # v1.990's clause pushed v1.985's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
