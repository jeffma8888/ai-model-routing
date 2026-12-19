"""DESIGN 10 v1.969 (row LOG6g, review iter-911 should-fix 1 and 2): v1.968's gzip check, its order and its bytes.

10 v1.968's check says an `--outcomes` path that names the results, stats or workflows file is named first, and the
check reads FILE's bytes. Its tests held the order against the stats file alone, and every FILE they refused held
gzip bytes while every FILE they appended to did not. These hold the order against the results file; the workflows
file's own read, before any `--outcomes` check, so that the gzip check's place after the workflows comparison is held
by `_cmd_calibrate`'s statements; and the check on FILE's bytes under names with and without `.gz`. They pin behaviour
v1.968 already has, so tests and spec lines only, no red commit.

From v1.970 (row LOG6b, review iter-908 should-fix 2 and 3) v1.970's CHANGELOG line follows v1.969's, its Status
clause leading, so the test that read v1.969's as last and leading says it comes second.

From v1.972 (row LOG6e, review iter-909 should-fix 3 and nit 1) v1.972's sub-bullets follow v1.969's in 10's
calibrate bullet, so the spec test reads the seven and then v1.972's first.

From v1.973 (row LOG6j, review iter-913 nit 6) v1.973's Status clause pushes v1.968's off, so the test that read
v1.969's clause before v1.968's says it ends the line.

From v1.974 (row LOG6l, row LOG6d's iter 912 note) `load_workflows` refuses a byte that is no UTF-8 naming the
file (DESIGN 4.8 v1.974), so the three workflows tests that read the decoder's message read that refusal, and
v1.974's Status clause pushes v1.969's off, so the test that read v1.969's as the line's last says it has left.
"""

import ast
import gzip
import hashlib
from pathlib import Path

import pytest

from model_routing import load_records, load_workflows
from test_cli_gzip_outcomes_v1_968 import RESULTS, first_outcomes, jsonl, refusal, run, snapshot

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CLI = ROOT / "model_routing" / "cli.py"
NO_DASH = ("\u2013", "\u2014")
DECODER = "error: 'utf-8' codec can't decode byte 0x8b in position 1: invalid start byte\n"  # v1.969 to v1.973
WORKFLOWS = b'{"workflows": []}'
NAMES = ["outcomes.jsonl", "outcomes", "outcomes.jsonl.gz", "outcomes.gz"]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def calibrate(tmp_path, results, outcomes=None, workflows=None):
    args = ["calibrate", "--results", str(results), "--stats", str(tmp_path / "stats.json")]
    if workflows is not None:
        args += ["--workflows", str(workflows)]
    if outcomes is not None:
        args += ["--outcomes", str(outcomes)]
    return run(args)


# --- the results file -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("spelling", ["same", "another"])
def test_a_gzip_results_file_that_outcomes_also_names_is_named_as_the_results_file(tmp_path, spelling):
    results = tmp_path / "results.jsonl.gz"
    results.write_bytes(gzip.compress(jsonl(RESULTS), mtime=0))
    (tmp_path / "sub").mkdir()
    outcomes = results if spelling == "same" else tmp_path / "sub" / ".." / "results.jsonl.gz"
    before = snapshot(tmp_path)
    code, out, err = calibrate(tmp_path, results, outcomes=outcomes)
    assert (code, out, err) == (2, "", f"error: --outcomes {outcomes} names the results or the stats file\n")
    assert snapshot(tmp_path) == before and not (tmp_path / "stats.json").exists()


# --- the workflows file -----------------------------------------------------------------------------------------

def test_a_gzip_outcomes_file_that_workflows_also_names_is_refused_by_the_workflows_read(tmp_path):
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    both = tmp_path / "workflows.json.gz"
    both.write_bytes(gzip.compress(WORKFLOWS, mtime=0))
    before = snapshot(tmp_path)
    code, out, err = calibrate(tmp_path, results, outcomes=both, workflows=both)
    # neither v1.723's workflows line nor the gzip line; v1.974's refusal (row LOG6l), where it gave DECODER
    assert (code, out, err) == (2, "", f"error: {both}: not UTF-8: byte 0x8b at offset 1\n")
    assert snapshot(tmp_path) == before and not (tmp_path / "stats.json").exists()


def test_a_plain_workflows_file_that_outcomes_also_names_is_named_by_v1_723_s_line(tmp_path):
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    both = tmp_path / "workflows.json"
    both.write_bytes(WORKFLOWS)
    code, out, err = calibrate(tmp_path, results, outcomes=both, workflows=both)
    assert (code, out, err) == (2, "", f"error: --outcomes {both} names the workflows file\n")
    assert both.read_bytes() == WORKFLOWS and not (tmp_path / "stats.json").exists()


@pytest.mark.parametrize("data", [gzip.compress(WORKFLOWS, mtime=0), b"\x1f\x8b", b"\x1f\x8b" + WORKFLOWS],
                         ids=["gzip", "two", "two-then-json"])
def test_no_file_load_workflows_reads_starts_with_the_gzip_bytes(tmp_path, data):
    path = tmp_path / "workflows.json"
    path.write_bytes(data)
    with pytest.raises(ValueError) as caught:  # from v1.974 (row LOG6l) no UnicodeDecodeError
        load_workflows(path)
    assert type(caught.value) is ValueError and str(caught.value) == f"{path}: not UTF-8: byte 0x8b at offset 1"


def outcomes_block():
    tree = ast.parse(CLI.read_text(encoding="utf-8"))
    found = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_calibrate"]
    assert len(found) == 1
    blocks = [n for n in ast.walk(found[0]) if isinstance(n, ast.If) and ast.unparse(n.test) == "args.outcomes is not None"]
    assert len(blocks) == 1
    return blocks[0].body


def test_the_gzip_check_follows_the_three_comparisons_and_the_run_line_and_precedes_the_hash():
    body = outcomes_block()
    tests = [ast.unparse(n.test) if isinstance(n, ast.If) else None for n in body]
    texts = [ast.unparse(n) for n in body]

    def place(pred):
        at = [i for i, x in enumerate(texts) if pred(i, x)]
        assert len(at) == 1
        return at[0]
    results = place(lambda i, x: tests[i] is not None and "Path(args.results).resolve()" in tests[i]
                    and "stats_path.resolve()" in tests[i])
    workflows = place(lambda i, x: tests[i] is not None and "Path(args.workflows).resolve()" in tests[i])
    run_line = place(lambda i, x: tests[i] == "run_line is not None")
    check = place(lambda i, x: tests[i] == "_gzip_compressed(outcomes_path)")
    digest = place(lambda i, x: x.startswith("digest = hashlib.sha256("))
    records = place(lambda i, x: x.startswith("records = item_outcomes("))
    assert results < workflows < run_line < check < digest < records
    for i in (results, workflows, run_line, check):
        assert len(body[i].body) == 1 and isinstance(body[i].body[0], ast.Raise) and not body[i].orelse


# --- the bytes, not the name ------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", NAMES)
def test_a_gzip_body_is_refused_whatever_the_name(tmp_path, name):
    first = first_outcomes(tmp_path)
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    outcomes = tmp_path / name
    outcomes.write_bytes(gzip.compress(first, mtime=0))
    before = snapshot(tmp_path)
    assert calibrate(tmp_path, results, outcomes=outcomes) == (2, "", refusal(outcomes))
    assert snapshot(tmp_path) == before and not (tmp_path / "stats.json").exists()


@pytest.mark.parametrize("body", ["plain", "empty", "missing"])
@pytest.mark.parametrize("name", NAMES)
def test_a_plain_empty_or_missing_file_is_appended_to_whatever_the_name(tmp_path, name, body):
    first = first_outcomes(tmp_path)
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    outcomes = tmp_path / name
    lead = {"plain": first, "empty": b"", "missing": None}[body]
    if lead is not None:
        outcomes.write_bytes(lead)
    code, out, err = calibrate(tmp_path, results, outcomes=outcomes)
    assert code == 0 and err == ""
    assert out.endswith(f"\nwrote {tmp_path / 'stats.json'}\nappended 9 outcomes to {outcomes}, "
                        f"dataset_sha256 {sha(results)}\n")
    assert outcomes.read_bytes() == (lead or b"") + first  # plain lines, the same results bytes, so the same hash
    assert not outcomes.read_bytes().startswith(b"\x1f\x8b")
    assert len(load_records(outcomes)) == (18 if body == "plain" else 9)


# --- the stated limit -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("data", [gzip.compress(WORKFLOWS, mtime=0), b'{"workflows": [], "note": "\xff"}'],
                         ids=["gzip", "latin-byte"])
def test_calibrate_workflows_on_a_file_that_is_no_utf_8_text_names_its_file(tmp_path, data):
    # named test_calibrate_workflows_on_a_file_that_is_no_utf_8_text_names_no_file until v1.974 (row LOG6l),
    # whose refusal names the file and lifts v1.969's stated limit
    results = tmp_path / "results.jsonl"
    results.write_bytes(jsonl(RESULTS))
    workflows = tmp_path / "workflows.json"
    workflows.write_bytes(data)
    code, out, err = calibrate(tmp_path, results, workflows=workflows)
    assert (code, out) == (2, "")
    bad = 1 if data[:2] == b"\x1f\x8b" else data.index(b"\xff")
    assert err == f"error: {workflows}: not UTF-8: byte 0x{data[bad]:02x} at offset {bad}\n"
    assert not (tmp_path / "stats.json").exists()


# --- the spec lines ---------------------------------------------------------------------------------------------

def v1_969_items():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    at = [i for i, x in enumerate(lines) if x.startswith("  - v1.968 tests (tests/test_cli_gzip_outcomes_v1_968.py): ")]
    assert len(at) == 1
    items = []
    for x in lines[at[0] + 1:]:
        if not x.startswith("  - v1.969 "):  # from v1.972 (row LOG6e), whose sub-bullets follow v1.969's
            assert x.startswith("  - v1.972 hash words (row LOG6e, ")
            break
        items.append(x)
    return items


def test_design_10_states_v1_969_after_v1_968_in_calibrate_s_bullet():
    items = v1_969_items()
    assert [x[4:].split(":", 1)[0].split(" (", 1)[0] for x in items] == [
        "v1.969 order and name", "v1.969 results file", "v1.969 workflows file", "v1.969 name",
        "v1.969 stated limits", "v1.969 code", "v1.969 tests"]
    assert items[0].startswith("  - v1.969 order and name (row LOG6g, review iter-911 should-fix 1 and 2; 10 v1.968): ")
    assert items[-1].startswith("  - v1.969 tests (tests/test_cli_gzip_outcomes_v1_969.py): ")
    body = "\n".join(items)
    for word in ("held the order against the stats file alone",
                 "`error: --outcomes FILE names the results or the stats file`, not the gzip line",
                 "reads the workflows file whole as UTF-8 text before any `--outcomes` check",
                 "in UTF-8 the byte 0x8b cannot follow 0x1f",
                 "`error: 'utf-8' codec can't decode byte 0x8b in position 1: invalid start byte`",
                 "never v1.723's workflows line nor the gzip line",
                 "the place of the gzip check after the workflows comparison changes no output",
                 "and before the hash and `item_outcomes`",
                 "the check reads FILE's bytes, never its name",
                 "`outcomes.jsonl`, `outcomes`, `outcomes.jsonl.gz` or `outcomes.gz`",
                 "which names no file", "keeps its 93 names",
                 "and its Status test is renamed for its clause's second place"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(x in body for x in NO_DASH) and "``" not in body
    start = body.index("`error: 'utf-8'") + 1
    assert body[start:body.index("`", start)] + "\n" == DECODER
    start = body.index("`error: --outcomes FILE names") + 1
    assert body[start:body.index("`", start)] + "\n" == "error: --outcomes FILE names the results or the stats file\n"


LINE = (
    "- v1.969 (2026-12-14): tests (10, row LOG6g, review iter-911 should-fix 1 and 2). A gzip results file that "
    "`calibrate --outcomes` also names is named as the results file, not by the gzip line, a gzip workflows file is "
    "refused by its own read before any `--outcomes` check, naming no file (a stated limit), and FILE is refused by "
    "its bytes, not its name. No function, record or message changes, so every README transcript and evidence file "
    "keeps its bytes.")
CLAUSE = (
    "v1.969, tests: `calibrate --outcomes`' gzip check is held after the results file's comparison and the workflows "
    "file's read, and on FILE's bytes, not its name, and `calibrate --workflows` on a gzip file is stated to name no "
    "file (row LOG6g)")


def test_the_changelog_holds_v1_969_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_969_and_the_status_line_leads_with_it until v1.970 (row LOG6b),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_969_and_its_clause_comes_second_in_the_status_line until v1.973 (row LOG6j),
    # whose clause pushed v1.968's off, so v1.969's was the line's last, and
    # test_the_changelog_holds_v1_969_and_its_clause_ends_the_status_line until v1.974 (row LOG6l), whose clause
    # pushed v1.969's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-76] == LINE
    assert changelog[-77].startswith("- v1.968 (2026-12-14): ")
    assert sum(x.startswith("- v1.969 ") for x in changelog) == 1
    assert LINE.isascii() and not any(x in LINE for x in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1044, 2026-12-19 (v1.1044, ")  # from v1.970 (row LOG6b)
    assert CLAUSE not in status and "; v1.969, " not in status and "(row LOG6g)" not in status  # from v1.974
    assert "; v1.964, " not in status and "(row LOG5g)" not in status  # v1.969's clause pushed v1.964's off
    assert status.endswith(" (row STATS1d); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
