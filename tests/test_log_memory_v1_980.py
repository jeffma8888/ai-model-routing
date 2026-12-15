"""DESIGN 8.2 v1.980 (row LOG7, SCOUT iter 900): README and DESIGN say what a log read holds in memory.

To v1.979 no README or DESIGN line said what a reader of a monitor log holds, so a service that kept every rotated
file and passed them all to `report` met a memory limit the library stated nowhere. From v1.980 README's
`## Limitations and non-goals (v1)` ends with a bullet saying that `load_logs`, and with it every `--log` read of
`report`, `pairs`, `drift` and `select --window`, returns every record of its files as one list of dicts, about 4.5
to 5.5 times the files' bytes on the demo log, and 8.2 gains a v1.980 item with the measure. No file of
model_routing/ changes, so this file measures `load_logs` on the demo log with `tracemalloc` and checks the
held bytes per file byte lie between 3 and 9, around the spec's 4.53 to 5.45.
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
from test_readme_trim import ADDED_V1_980, MEMORY_BULLET_V1_980, README_SHA256_V1_979, without_v1_980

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
                 "about 4.5 to 5.5 times the files' bytes on the demo log", "(Python 3.10 through 3.14)",
                 "so a service reads a day's or a week's files, not every file it kept", "(`DESIGN.md` 8.2)"):
        assert bullet.count(word) == 1, word
    assert bullet.isascii() and not any(d in bullet for d in NO_DASH) and "v1." not in bullet and "LOG7" not in bullet
    assert ADDED_V1_980 == len(bullet.encode("utf-8")) + 1 == 381


def test_the_section_s_bytes_and_v1_979_s_readme_back():
    text = README.read_text(encoding="utf-8")
    section = "".join(x + "\n" for x in limits_section(text)).encode("utf-8")  # each line with its newline
    assert len(section) == 14_571 + ADDED_V1_980 == 14_952  # 14,571 at v1.979
    back = without_v1_980(text)
    assert hashlib.sha256(back.encode("utf-8")).hexdigest() == README_SHA256_V1_979
    assert len(text.encode("utf-8")) - len(back.encode("utf-8")) == ADDED_V1_980
    assert without_v1_980(back) == back  # a text without the bullet is returned as it is


# --- what a log read holds ----------------------------------------------------------------------------------

def held_by_load_logs(path):
    tracemalloc.start()
    try:
        records = load_logs([path])
        held, _ = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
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
    twice.write_bytes(data + data.replace(b'"call_id": "', b'"call_id": "b-'))
    _, one = held_by_load_logs(demo)
    records, two = held_by_load_logs(twice)
    assert len(records) == 912
    assert 1.5 <= two / one <= 2.5, (one, two)
    assert 3 <= two / twice.stat().st_size <= 9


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


def test_design_8_2_ends_with_v1_980():
    lines = section("8.2", "8.3").split("\n")
    head = [i for i, x in enumerate(lines)
            if x.startswith("- v1.980 what a log read holds in memory (row LOG7, SCOUT iter 900; 8.2 v1.620, 10 "
                            "v1.939): ")]
    assert len(head) == 1
    subs = [x[4:].split(":", 1)[0] for x in lines[head[0] + 1:] if x.startswith("  - ")]
    assert subs == ["Holds", "Measure", "README", "Unchanged", "Not in this version", "Code",
                    "Tests (tests/test_log_memory_v1_980.py)"]
    assert lines[head[0] + 1 + len(subs):] == [""]
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_monitor_gzip_append_v1_973.py): ")
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("a memory limit the library stated nowhere", "each the dict `json.loads` builds for its line",
                 "of `report` in each of its modes, `pairs`, `drift` and `select --window`",
                 "10 v1.939's `_read_logs`", "a gzip-compressed one too (v1.966)",
                 "(456 records, 239,651 bytes, 526 per record)", "1,305,511 on Python 3.10.20, 5.45 times",
                 "1,207,047 on 3.11.15, 5.04 times", "1,086,327 on 3.12.7, 1,086,263 on 3.13.0 and 1,084,791 on "
                 "3.14.4, 4.53 times each", "(36,480 records, 19,276,960 bytes)", "4.59 (3.12.7) to 5.51 (3.10.20)",
                 "about 526 MB, holds about 2.4 to 2.9 GB", "keeps its 93 names", "  - Code: none.",
                 "between 3 and 9 times the file's", "`without_v1_980`"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    assert all(len(x.encode("utf-8")) <= 6000 for x in lines[head[0]:head[0] + 1 + len(subs)])


def test_the_spec_s_figures_add_up():
    assert round(1_305_511 / 239_651, 2) == 5.45 and round(1_207_047 / 239_651, 2) == 5.04
    assert {round(x / 239_651, 2) for x in (1_086_327, 1_086_263, 1_084_791)} == {4.53}
    assert round(239_651 / 456) == 526 and 456 * 80 == 36_480
    # a million records at 526 bytes, at 4.59 and 5.51 times
    assert round(1e6 * 526 * 4.59 / 1e9, 1) == 2.4 and round(1e6 * 526 * 5.51 / 1e9, 1) == 2.9


LINE = (
    "- v1.980 (2026-12-15): docs and tests (8.2, row LOG7, SCOUT iter 900). README's Limitations gains a bullet and "
    "8.2 a v1.980 item: `load_logs`, and with it every `--log` read of `report`, `pairs`, `drift` and "
    "`select --window`, holds every record of its files in memory, 4.53 to 5.45 times the demo log's bytes by "
    "`tracemalloc` on Python 3.10 to 3.14, so a service reads a day's or a week's files. No package file changes, "
    "so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.980, docs and tests: README's Limitations and 8.2 say that `load_logs`, and with it every `--log` read, holds "
    "every record of its files in memory, 4.53 to 5.45 times the demo log's bytes by `tracemalloc` on Python 3.10 to "
    "3.14, so a service reads a window of its logs, where no line said what a log read holds (row LOG7)")


def test_the_changelog_ends_with_v1_980_and_the_status_line_leads_with_it():
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-1] == LINE
    assert changelog[-2].startswith("- v1.979 (2026-12-15): ")
    assert sum(x.startswith("- v1.980 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.980, 2026-12-15 (" + CLAUSE + "; v1.979, spec, code and tests: ")
    assert "; v1.975, " not in status and "(row LOG6o)" not in status  # v1.980's clause pushed v1.975's off
    assert status.endswith(" (row PRICE3); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
