"""DESIGN 8.2 v1.980 (row LOG7, SCOUT iter 900): README and DESIGN say what a log read holds in memory.

To v1.979 no README or DESIGN line said what a reader of a monitor log holds, so a service that kept every rotated
file and passed them all to `report` met a memory limit the library stated nowhere. From v1.980 README's
`## Limitations and non-goals (v1)` ends with a bullet saying that `load_logs`, and with it every `--log` read of
`report`, `pairs`, `drift` and `select --window`, returns every record of its files as one list of dicts, about 4.5
to 6 times the files' bytes on the demo log, and while it reads two or more files up to about 7.5 times, and 8.2
gains a v1.980 item with the measure. No file of model_routing/ changes, so this file measures `load_logs` on the
demo log with `tracemalloc`: the held bytes per file byte lie between 3 and 9, around the spec's 4.67 to 5.63, and
on the log split in two the peak lies between 4 and 11, around its 6.34 to 7.39, above the one-file peak by the
records' texts a read of two or more files keeps to refuse a record given twice (8.2 v1.620). A test that finds
`tracemalloc` already tracing (`PYTHONTRACEMALLOC` or `-X tracemalloc`) is skipped, so it neither reads another
caller's traces nor stops them (review iter-925 should-fix 1).

From v1.981 (row LOG8) v1.981's CHANGELOG line follows v1.980's, its Status clause leading, and its item follows
v1.980's in 8.2, so the Status test says v1.980's clause comes second and the spec test reads v1.980's item
before v1.981's.

From v1.984 (row TASK1) v1.984's Status clause pushes v1.979's off, so the test that read v1.980's clause before
v1.979's says it is the line's last.

From v1.985 (row REG3) v1.985's Status clause pushes v1.980's off, so the Status test checks that it has left
the line.
"""

import ast
import contextlib
import hashlib
import io
import sys
import tracemalloc
from pathlib import Path

import pytest

import model_routing
from model_routing import load_logs
from model_routing.cli import main
from test_readme_trim import GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035  # v1.1010 (row CAL7c)
from test_readme_trim import ADDED_V1_980, MEMORY_BULLET_V1_980, README_SHA256_V1_979, without_v1_980
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CLI = ROOT / "model_routing" / "cli.py"
NO_DASH = ("\u2013", "\u2014")
LIMITS = "## Limitations and non-goals (v1)"


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    assert run(["demo", "--out", str(out)])[0] == 0
    return out / "calls.jsonl"


def limits_section(text):
    lines = text.split("\n")
    start = lines.index(LIMITS)
    stop = lines.index("## Layout")
    return lines[start:stop]


# --- the README bullet ------------------------------------------------------------------------------------------

def test_the_bullet_ends_the_limitations_section():
    section = limits_section(README.read_text(encoding="utf-8"))
    assert section[-1] == "" and section[-2] == MEMORY_BULLET_V1_980
    assert section[-3].startswith("- A long-prompt tier is costed per call where `models.json` gives its rates ")
    assert sum(x == MEMORY_BULLET_V1_980 for x in section) == 1


def test_the_bullet_s_words():
    bullet = MEMORY_BULLET_V1_980
    for word in ("A log read holds every record in memory", "`load_logs`", "`report`, `pairs`, `drift` and "
                 "`select --window`", "on their `--log` files", "as one list of dicts",
                 "about 4.5 to 6 times the files' bytes on the demo log",
                 "while it reads two or more files up to about 7.5 times",
                 "since it keeps each record's text to refuse one given twice", "(Python 3.10 through 3.14)",
                 "so a service reads a day's or a week's files, not every file it kept", "(`DESIGN.md` 8.2)"):
        assert bullet.count(word) == 1, word
    assert bullet.isascii() and not any(d in bullet for d in NO_DASH) and "v1." not in bullet and "LOG7" not in bullet
    assert ADDED_V1_980 == len(bullet.encode("utf-8")) + 1 == 500
    assert "3.10 to 3.14" not in bullet  # README names that range once, in the CI sentence (tests/test_ci_pythons.py)


def test_the_section_s_bytes_and_v1_979_s_readme_back():
    text = README.read_text(encoding="utf-8")
    section = "".join(x + "\n" for x in limits_section(text)).encode("utf-8")  # each line with its newline
    assert len(section) == 14_571 + ADDED_V1_980 == 15_071  # 14,571 at v1.979
    back = without_v1_980(text)
    assert hashlib.sha256(back.encode("utf-8")).hexdigest() == README_SHA256_V1_979
    # from v1.1010 (row CAL7c) without_v1_980 reads through without_v1_1010, so it takes out v1.1010's bytes too
    assert len(text.encode("utf-8")) - len(back.encode("utf-8")) == ADDED_V1_980 + GROWN_V1_1010 + GROWN_V1_1023 + GROWN_V1_1032 + GROWN_V1_1035 + ADDED_V1_1077
    assert without_v1_980(back) == back  # a text without the bullet is returned as it is


# --- what a log read holds ----------------------------------------------------------------------------------

def traced(paths):
    """`load_logs(paths)`, the bytes traced once it has returned and its peak while it ran."""
    if tracemalloc.is_tracing():
        pytest.skip("tracemalloc is already tracing (PYTHONTRACEMALLOC or -X tracemalloc)")
    tracemalloc.start()
    try:
        records = load_logs(paths)
        held, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return records, held, peak


def held_by_load_logs(path):
    records, held, _ = traced([path])
    return records, held


def test_the_demo_log_is_the_one_the_spec_measures(demo):
    data = demo.read_bytes()
    assert len(data) == 239_651 and data.count(b"\n") == 456 and data.endswith(b"\n")
    assert len(load_logs([demo])) == 456


def test_load_logs_holds_three_to_nine_times_the_demo_log_s_bytes(demo):
    records, held = held_by_load_logs(demo)
    assert len(records) == 456 and all(type(r) is dict for r in records) and type(records) is list
    ratio = held / demo.stat().st_size
    assert 3 <= ratio <= 9, (sys.version_info[:2], held, ratio)


def test_the_held_bytes_grow_with_the_log(demo, tmp_path):
    data = demo.read_bytes()
    twice = tmp_path / "twice.jsonl"
    assert data.count(b'"call_id": "') == 456  # so each record of the second copy has its own id (review nit 3)
    twice.write_bytes(data + data.replace(b'"call_id": "', b'"call_id": "b-'))
    _, one = held_by_load_logs(demo)
    records, two = held_by_load_logs(twice)
    assert len(records) == 912
    assert 1.5 <= two / one <= 2.5, (one, two)
    assert 3 <= two / twice.stat().st_size <= 9


def test_a_read_of_two_files_peaks_higher_by_the_texts_it_keeps(demo, tmp_path):
    lines = demo.read_bytes().splitlines(keepends=True)
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    a.write_bytes(b"".join(lines[:228]))
    b.write_bytes(b"".join(lines[228:]))
    size = a.stat().st_size + b.stat().st_size
    assert size == demo.stat().st_size
    _, _, one_peak = traced([demo])
    records, held, two_peak = traced([a, b])
    assert len(records) == 456
    assert 4 <= two_peak / size <= 11, (sys.version_info[:2], two_peak, two_peak / size)
    assert two_peak > 1.1 * one_peak, (one_peak, two_peak)  # each record's text kept to refuse a record given twice
    assert 3 <= held / size <= 9


def test_each_log_command_reads_through_read_logs_and_it_through_placed_logs():
    tree = ast.parse(CLI.read_text(encoding="utf-8"))
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    for name in ("_cmd_report", "_report_delegation", "_report_opportunities", "_cmd_pairs", "_cmd_drift",
                 "_window_stats"):
        calls = [ast.unparse(c) for c in ast.walk(funcs[name]) if isinstance(c, ast.Call)]
        assert "_read_logs(args.log)" in calls, name
    read = [ast.unparse(c) for c in ast.walk(funcs["_read_logs"]) if isinstance(c, ast.Call)]
    assert "_placed_logs(paths, cut)" in read
    source = Path(model_routing.monitor.__file__).read_text(encoding="utf-8")
    loads = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == "load_logs"]
    assert len(loads) == 1
    comps = [n for n in ast.walk(loads[0]) if isinstance(n, ast.ListComp)]
    assert len(comps) == 1 and ast.unparse(comps[0].elt) == "value"
    assert [ast.unparse(g.iter) for g in comps[0].generators] == ["_placed_logs(paths, cut)"]


def test_the_package_is_unchanged():
    assert len(model_routing.__all__) == 93 and "load_logs" in model_routing.__all__


# --- the spec lines ---------------------------------------------------------------------------------------------

def section(number, after):
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index(f"\n### {number} ")
    return design[start:design.index(f"\n### {after} ", start)]


def test_design_8_2_holds_v1_980_before_v1_981():
    # named test_design_8_2_ends_with_v1_980 until v1.981 (row LOG8), whose item follows it
    lines = section("8.2", "8.3").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.980 what a log read holds in memory (row LOG7, SCOUT iter 900; 8.2 v1.620, 10 "
                            "v1.939): ")]
    assert len(head) == 1
    n = next(i for i, x in enumerate(lines[head[0] + 1:]) if not x.startswith("  - "))  # from v1.981
    subs = [x[4:].split(":", 1)[0] for x in lines[head[0] + 1:head[0] + 1 + n]]
    assert subs == ["Holds", "Measure", "README", "Unchanged", "Not in this version", "Code",
                    "Tests (tests/test_log_memory_v1_980.py)"]
    assert lines[head[0] + 1 + len(subs)].startswith("- v1.981 a byte order mark at a log's start (row LOG8, ")  # from v1.981
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_monitor_gzip_append_v1_973.py): ")
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("a memory limit the library stated nowhere", "each the dict `json.loads` builds for its line",
                 "as `load_records(path)` does for one file",
                 "of `report` in each of its modes, `pairs`, `drift` and `select --window`",
                 "10 v1.939's `_read_logs`", "a little more than `load_logs` returns",
                 "a gzip-compressed one too (v1.966)", "so no file's whole text is read at once",
                 "each record's `json.dumps(value, sort_keys=True)` text and its place",
                 "v1.620 refuses a record given twice, about the files' text again",
                 "(456 records, 239,651 bytes)", "each read the first of a fresh process",
                 "5.63 times the file's bytes on Python 3.10.20, 5.18 on 3.11.15, 4.67 on 3.12.7, 4.69 on 3.13.0 "
                 "and 4.71 on 3.14.4", "at 5.96, 5.51, 4.98, 5.00 and 5.55 times",
                 "`_read_logs([log])` holds 5.91, 5.46, 4.93, 4.95 and 4.97 times",
                 "peaks at 7.39, 6.92, 6.34, 6.36 and 6.91 times", "(5.45 times on 3.10.20)",
                 "(36,480 records, 19,276,960 bytes, 528 per record)", "4.59 (3.12.7) to 5.51 (3.10.20)",
                 "about 528 MB, holds about 2.4 to 2.9 GB", "up to about 3.9 GB", "keeps its 93 names",
                 "the CLI's audits, results, outcomes and grades reads too", "  - Code: none.",
                 "between 3 and 9 times the file's", "between 4 and 11 times the files' bytes",
                 "more than 1.1 times its peak on one file", "`tracemalloc` already tracing is skipped",
                 "`without_v1_980`"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head[0]:head[0] + 1 + len(subs)])


def test_the_spec_s_figures_add_up():
    # the lead's fresh-process reads at v1.979 (one file held, one file peak, two files peak), bytes by tracemalloc
    held = {"3.10": 1_349_903, "3.11": 1_241_599, "3.12": 1_118_719, "3.13": 1_123_687, "3.14": 1_128_535}
    peak = {"3.10": 1_427_174, "3.11": 1_319_930, "3.12": 1_193_226, "3.13": 1_198_210, "3.14": 1_329_958}
    peak2 = {"3.10": 1_772_096, "3.11": 1_657_487, "3.12": 1_520_338, "3.13": 1_525_258, "3.14": 1_657_148}
    cli = {"3.10": 1_416_347, "3.11": 1_307_611, "3.12": 1_181_083, "3.13": 1_186_051, "3.14": 1_190_899}
    ratios = lambda d: [round(v / 239_651, 2) for v in d.values()]
    assert ratios(held) == [5.63, 5.18, 4.67, 4.69, 4.71] and ratios(peak) == [5.96, 5.51, 4.98, 5.00, 5.55]
    assert ratios(peak2) == [7.39, 6.92, 6.34, 6.36, 6.91] and ratios(cli) == [5.91, 5.46, 4.93, 4.95, 4.97]
    assert round(1_305_511 / 239_651, 2) == 5.45  # a later read in the same process, on 3.10.20
    assert round(19_276_960 / 36_480) == 528 and 456 * 80 == 36_480
    # a million records at 528 bytes, at 4.59 and 5.51 times, and at the 3.10 two-file peak ratio
    assert round(1e6 * 528 * 4.59 / 1e9, 1) == 2.4 and round(1e6 * 528 * 5.51 / 1e9, 1) == 2.9
    assert round(1e6 * 528 * 7.39 / 1e9, 1) == 3.9


LINE = (
    "- v1.980 (2026-12-15): docs and tests (8.2, row LOG7, SCOUT iter 900). README's Limitations gains a bullet and "
    "8.2 a v1.980 item: `load_logs`, and with it every `--log` read of `report`, `pairs`, `drift` and "
    "`select --window`, holds every record of its files in memory, 4.67 to 5.91 times the demo log's bytes by "
    "`tracemalloc` on Python 3.10 to 3.14 and up to 7.39 times while it reads two files, so a service reads a day's "
    "or a week's files. No package file changes, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.980, docs and tests: README's Limitations and 8.2 say that `load_logs`, and with it every `--log` read, holds "
    "every record of its files in memory, 4.67 to 5.91 times the demo log's bytes by `tracemalloc` on Python 3.10 to "
    "3.14 and up to 7.39 times while it reads two files, so a service reads a window of its logs, where no line said "
    "what a log read holds (row LOG7)")


def test_the_changelog_holds_v1_980_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_980_and_the_status_line_leads_with_it until v1.981 (row LOG8),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_980_and_its_clause_comes_second_in_the_status_line until v1.984 (row TASK1),
    # whose clause pushed v1.979's off, so v1.980's was the line's last, and
    # test_the_changelog_holds_v1_980_and_its_clause_ends_the_status_line until v1.985 (row REG3), whose clause
    # pushed v1.980's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-223] == LINE
    assert changelog[-224].startswith("- v1.979 (2026-12-15): ")
    assert sum(x.startswith("- v1.980 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads (each version moves this pin)
    assert "; v1.980, " not in status and "(row LOG7)" not in status and CLAUSE not in status  # from v1.985
    assert "; v1.975, " not in status and "(row LOG6o)" not in status  # v1.980's clause pushed v1.975's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
