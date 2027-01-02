"""DESIGN 10 v1.968 (row LOG6c, review iter-909 should-fix 1): `calibrate --outcomes` refuses a gzip-compressed FILE.

At v1.967 `calibrate --outcomes FILE` on a FILE whose first two bytes are 0x1f 0x8b appended plain lines after its
last gzip member and exited 0, so the next read of FILE, `promote --task --outcomes` included, refused it (8.2
v1.967's Stated limits). From v1.968 such a FILE exits 2 with one `error:` line naming it, after v1.723's run line
check and before `item_outcomes`, nothing on stdout, the stats file neither created nor changed and FILE's bytes
unchanged; any other FILE is appended to as at v1.967. Committed ahead of the code (v1.968 red commit).

From v1.969 (row LOG6g, review iter-911 should-fix 1 and 2) v1.969's sub-bullets follow v1.968's six in 10's
calibrate bullet, so the spec test reads the six and then v1.969's first, and v1.969's CHANGELOG line follows
v1.968's, its Status clause leading, so the test that read v1.968's as last and leading says it comes second.

From v1.971 (row LOG6d, review iter-909 should-fix 2) 8.2 v1.967's Stated limits gains a sentence after v1.968's,
so the test of that line reads it last.

From v1.972 (row LOG6e, review iter-909 should-fix 3 and nit 1) v1.972's Status clause pushes v1.967's off, so
the test that read v1.968's clause before v1.967's says it ends the line.

From v1.973 (row LOG6j, review iter-913 nit 6) v1.973's Status clause pushes v1.968's off, so the test that read
v1.968's as the line's last says it has left the line.
"""

import ast
import contextlib
import gzip
import hashlib
import io
import json
from pathlib import Path

import pytest

from model_routing import load_records
from model_routing.cli import main
from test_calibrate_workflows import CHEAP, TRIAL, d, line, write_jsonl  # noqa: F401 (d is a fixture)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CLI = ROOT / "model_routing" / "cli.py"
NO_DASH = ("\u2013", "\u2014")
RESTATED = "(restated at v1.968, row LOG6c)"
RESULTS = [{"task": "t", "model": "a/m", "item": f"q{i}", "correct": i % 3 != 0} for i in range(9)]


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


def jsonl(rows):
    return "".join(json.dumps(row) + "\n" for row in rows).encode("ascii")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def refusal(path):
    return (f"error: --outcomes {path} is a gzip-compressed file (its first two bytes are 0x1f 0x8b), and calibrate "
            "appends plain lines, which would leave it unreadable: decompress it or name another file\n")


def snapshot(folder):
    return sorted((str(p.relative_to(folder)), p.read_bytes()) for p in folder.rglob("*") if p.is_file())


def first_outcomes(tmp_path):
    """The outcomes text one plain calibration writes, from a folder of its own."""
    (tmp_path / "first").mkdir()
    results = tmp_path / "first" / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    assert run(["calibrate", "--results", str(results), "--stats", str(tmp_path / "first" / "stats.json"),
                "--outcomes", str(tmp_path / "first" / "outcomes.jsonl")])[0] == 0
    return (tmp_path / "first" / "outcomes.jsonl").read_bytes()


# --- the refusal ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("stats_present", [False, True])
@pytest.mark.parametrize("results_gz", [False, True])
def test_a_gzip_outcomes_file_exits_2_naming_it_before_anything_is_written(tmp_path, stats_present, results_gz):
    first = first_outcomes(tmp_path)
    results = tmp_path / ("results.jsonl.gz" if results_gz else "results.jsonl")
    results.write_bytes(gzip.compress(jsonl(RESULTS), mtime=0) if results_gz else jsonl(RESULTS))
    stats = tmp_path / "stats.json"
    if stats_present:
        stats.write_bytes((tmp_path / "first" / "stats.json").read_bytes())
    outcomes = tmp_path / "outcomes.jsonl.gz"
    outcomes.write_bytes(gzip.compress(first, mtime=0))
    before = snapshot(tmp_path)
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(stats), "--outcomes", str(outcomes)])
    assert (code, out, err) == (2, "", refusal(outcomes))
    assert snapshot(tmp_path) == before  # FILE and the stats file byte for byte, and no file created
    assert stats.exists() is stats_present
    assert load_records(outcomes) == load_records(tmp_path / "first" / "outcomes.jsonl")  # still read whole


@pytest.mark.parametrize("data", [b"\x1f\x8b", b"\x1f\x8b{}\n", b"\x1f\x8b\x08\x00"], ids=["two", "text", "header"])
def test_any_file_whose_first_two_bytes_are_0x1f_0x8b_is_refused_whatever_follows(tmp_path, data):
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    outcomes = tmp_path / "outcomes.jsonl"
    outcomes.write_bytes(data)
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(tmp_path / "stats.json"),
                          "--outcomes", str(outcomes)])
    assert (code, out, err) == (2, "", refusal(outcomes))
    assert outcomes.read_bytes() == data and not (tmp_path / "stats.json").exists()


def test_the_path_is_named_as_given(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("results.jsonl").write_bytes(jsonl(RESULTS))
    Path("out.gz").write_bytes(gzip.compress(b"", mtime=0))
    code, out, err = run(["calibrate", "--results", "results.jsonl", "--stats", "stats.json", "--outcomes", "out.gz"])
    assert (code, out, err) == (2, "", refusal("out.gz"))


# --- the order of checks ----------------------------------------------------------------------------------------

def test_an_outcomes_path_that_names_the_stats_file_is_named_first(tmp_path):
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    both = tmp_path / "stats.json"
    both.write_bytes(gzip.compress(b"{}", mtime=0))
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(both), "--outcomes", str(both)])
    assert (code, out, err) == (2, "", f"error: --outcomes {both} names the results or the stats file\n")


def test_a_run_line_is_named_before_the_gzip_file(d):
    rows = [dict(TRIAL, item="q1"), line(CHEAP, True, 0.125)]
    write_jsonl(d / "results.jsonl", rows)
    outcomes = d / "outcomes.jsonl.gz"
    outcomes.write_bytes(gzip.compress(b"", mtime=0))
    code, out, err = run(["calibrate", "--results", str(d / "results.jsonl"), "--stats", str(d / "stats.json"),
                          "--workflows", str(d / "workflows.json"), "--outcomes", str(outcomes)])
    assert (code, out) == (2, "")
    assert err == f"error: --outcomes keeps one outcome per item, and a run line is a whole run: {rows[1]!r}\n"


def test_the_gzip_file_is_named_before_a_row_item_outcomes_refuses(tmp_path):
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl([{"task": "t", "model": "a/m", "correct": True}]))  # no item
    plain, packed = tmp_path / "plain.jsonl", tmp_path / "packed.jsonl.gz"
    packed.write_bytes(gzip.compress(b"", mtime=0))
    by_plain = run(["calibrate", "--results", str(results), "--stats", str(tmp_path / "stats.json"),
                    "--outcomes", str(plain)])
    assert by_plain[0] == 2 and by_plain[1] == "" and "item" in by_plain[2] and str(plain) not in by_plain[2]
    by_packed = run(["calibrate", "--results", str(results), "--stats", str(tmp_path / "stats.json"),
                     "--outcomes", str(packed)])
    assert by_packed == (2, "", refusal(packed))
    assert not plain.exists() and not (tmp_path / "stats.json").exists()


# --- any other FILE, as at v1.967 -------------------------------------------------------------------------------

@pytest.mark.parametrize("data", [None, b"", b"\x1f", b"\x1f{}\n", b"\x8b\x1f\n"],
                         ids=["missing", "empty", "only-0x1f", "0x1f-then-another", "0x8b-then-0x1f"])
def test_any_other_outcomes_file_is_appended_to_as_at_v1_967(tmp_path, data):
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    outcomes = tmp_path / "outcomes.jsonl"
    if data is not None:
        outcomes.write_bytes(data)
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(tmp_path / "stats.json"),
                          "--outcomes", str(outcomes)])
    assert code == 0 and err == ""
    assert out.endswith(f"\nwrote {tmp_path / 'stats.json'}\nappended 9 outcomes to {outcomes}, "
                        f"dataset_sha256 {sha(results)}\n")
    lead = data or b""
    if lead and not lead.endswith(b"\n"):
        lead += b"\n"  # v1.602: a newline first after a last line without one
    assert outcomes.read_bytes() == lead + first_outcomes(tmp_path)  # the same results bytes, so the same hash


def test_a_gzip_results_file_with_a_plain_outcomes_file_is_as_at_v1_967(tmp_path):
    results = tmp_path / "results.jsonl.gz"
    results.write_bytes(gzip.compress(jsonl(RESULTS), mtime=0))
    outcomes = tmp_path / "outcomes.jsonl"
    code, out, err = run(["calibrate", "--results", str(results), "--stats", str(tmp_path / "stats.json"),
                          "--outcomes", str(outcomes)])
    assert code == 0 and err == "" and out.endswith(f"appended 9 outcomes to {outcomes}, dataset_sha256 {sha(results)}\n")
    assert len(load_records(outcomes)) == 9


# --- the code -------------------------------------------------------------------------------------------------

def test_the_check_shares_the_readers_constant():
    source = CLI.read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = [n for n in tree.body if isinstance(n, ast.ImportFrom) and n.module == "monitor" and n.level == 1]
    assert len(imported) == 1 and "_GZIP_START" in [a.name for a in imported[0].names]
    found = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_gzip_compressed"]
    assert len(found) == 1
    body = ast.get_source_segment(source, found[0])
    assert "_GZIP_START" in body and "b\"\\x1f" not in body and "b'\\x1f" not in body
    calibrate = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_calibrate"][0]
    calls = [n for n in ast.walk(calibrate) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == "_gzip_compressed"]
    assert len(calls) == 1


# --- the spec lines ---------------------------------------------------------------------------------------------

def calibrate_items():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    at = [i for i, x in enumerate(lines) if x.startswith("  - v1.723 tests (tests/test_calibrate_workflows.py): ")]
    assert len(at) == 1
    items = []
    for x in lines[at[0] + 1:]:
        if not x.startswith("  - v1.968 "):  # from v1.969 (row LOG6g), whose sub-bullets follow v1.968's
            assert x.startswith("  - v1.969 order and name (row LOG6g, ")
            break
        items.append(x)
    return items


def test_design_10_states_v1_968_after_v1_723_in_calibrate_s_bullet():
    items = calibrate_items()
    assert [x[4:].split(":", 1)[0].split(" (", 1)[0] for x in items] == [
        "v1.968 a gzip-compressed outcomes file", "v1.968 check", "v1.968 unchanged", "v1.968 not in this version",
        "v1.968 code", "v1.968 tests"]
    assert items[0].startswith("  - v1.968 a gzip-compressed outcomes file (row LOG6c, review iter-909 should-fix 1; "
                               "8.2 v1.966 and v1.967): ")
    assert items[-1].startswith("  - v1.968 tests (tests/test_cli_gzip_outcomes_v1_968.py): ")
    body = "\n".join(items)
    for word in ("appended plain lines after its last gzip member and exited 0",
                 "a success exit that broke the next command's input",
                 "every one before anything is written", "after v1.723's run line check and before `item_outcomes`",
                 "`error: --outcomes FILE is a gzip-compressed file (its first two bytes are 0x1f 0x8b), and calibrate "
                 "appends plain lines, which would leave it unreadable: decompress it or name another file`",
                 "FILE as given", "the stats file neither created nor changed and FILE's bytes unchanged",
                 "only once FILE has passed", "0x1f then another byte included",
                 "every README transcript and evidence file keeps its bytes", "a file of two members",
                 "`_gzip_compressed`", "`_GZIP_START`", "keeps its 93 names", "restated as the refusal"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(x in body for x in NO_DASH) and "``" not in body
    assert refusal("FILE") == "error: " + body.split("`error: ", 1)[1].split("`", 1)[0] + "\n"


def test_v1_967_s_stated_limits_are_restated_in_place():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    head = "  - Stated limits: `calibrate --outcomes FILE` appends plain lines, so on a gzip-compressed FILE it exits 0"
    found = [x for x in lines if x.startswith(head)]
    assert len(found) == 1
    kept = (" and leaves bytes after the last member, which v1.966's Errors refuse at the next read; and `evaluate "
            "--outcomes` reads plain UTF-8 alone, so a gzip-compressed matrix exits 2 with the decoder's message, "
            "`'utf-8' codec can't decode byte 0x8b in position 1: invalid start byte`, which names no file.")
    added = (" From v1.968 `calibrate --outcomes` refuses such a FILE before anything is written, exit 2 with one "
             "`error:` line naming it, so the first limit no longer holds, by 10 v1.968 " + RESTATED + ".")
    added_v1_971 = (" From v1.971 `evaluate --outcomes` reads the matrix by 8.2's reader, so a gzip-compressed "
                    "matrix is read as its rows and a byte that is no UTF-8 is refused naming `<path>:<line>`, and "
                    "the second limit no longer holds either, by 12.1 v1.971 (restated at v1.971, row LOG6d).")
    assert found[0] == head + kept + added + added_v1_971  # its other words keep their bytes; v1.971's last
    assert DESIGN.read_text(encoding="utf-8").count(RESTATED) == 1


LINE = (
    "- v1.968 (2026-12-14): spec, code and tests (10, row LOG6c, review iter-909 should-fix 1). `calibrate "
    "--outcomes FILE` on a file whose first two bytes are 0x1f 0x8b exits 2 with one `error:` line naming FILE "
    "before anything is written, the stats file and FILE unchanged, where v1.967 appended plain lines after its "
    "last gzip member, exited 0 and left it unreadable; 8.2 v1.967's Stated limits says so. Any other FILE is "
    "appended to as before, so no README transcript or evidence file changes.")
CLAUSE = (
    "v1.968, spec, code and tests: `calibrate --outcomes FILE` refuses a gzip-compressed FILE with exit 2 before "
    "anything is written, where v1.967 appended plain lines that left it unreadable (row LOG6c)")


def test_the_changelog_holds_v1_968_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_968_and_the_status_line_leads_with_it until v1.969 (row LOG6g),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_968_and_its_clause_comes_second_in_the_status_line until v1.972 (row LOG6e),
    # whose clause pushed v1.967's off, so v1.968's was the line's last, and
    # test_the_changelog_holds_v1_968_and_its_clause_ends_the_status_line until v1.973 (row LOG6j), whose clause
    # pushed v1.968's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-235] == LINE
    assert changelog[-236].startswith("- v1.967 (2026-12-14): ")
    assert sum(x.startswith("- v1.968 ") for x in changelog) == 1
    assert LINE.isascii() and not any(x in LINE for x in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.969 (row LOG6g)
    assert CLAUSE not in status and "; v1.968, " not in status and "(row LOG6c)" not in status  # from v1.973
    assert "; v1.963, " not in status and "(row LOG5e)" not in status  # v1.968's clause pushed v1.963's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
