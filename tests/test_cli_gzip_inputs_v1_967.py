"""DESIGN 8.2 v1.967 (row LOG6a, review iter-908 should-fix 1 and nit 1): the CLI's files read gzip end to end.

At v1.966 the Readers sub-bullet said the CLI's results, outcomes, grades and audits files read a gzip-compressed
file, as every `--log` does, but no test ran a command on one save `report --log`, the sub-bullet named no option,
and nothing said what `calibrate --outcomes`' `dataset_sha256` hashes when its results file is gzip-compressed.
From v1.967 `calibrate --results` with `--outcomes`, `promote --task --outcomes`, `consensus-labels --grades` and
`report --audits` are each run on a gzip-compressed file and its plain twin (the same output and files, the hash
aside) and on that file cut short (exit 2 naming it, nothing written); the hash is the results file's bytes as
stored; and the two limits, appending outcomes to a gzip file and a gzip outcome matrix for `evaluate`, are held
as they are. No function, record or message changes; tests and docs only, so no red commit.

From v1.968 (row LOG6c, review iter-909 should-fix 1) `calibrate --outcomes` refuses a gzip-compressed FILE before
anything is written, so the first limit's test holds the refusal, and v1.968's CHANGELOG line follows v1.967's,
its Status clause leading, so the test that read v1.967's as last and leading says it comes before those.

From v1.970 (row LOG6b, review iter-908 should-fix 2 and 3) v1.970's item follows v1.967's in 8.2, so the spec
test that read v1.967's as 8.2's last says v1.970's comes next.

From v1.971 (row LOG6d, review iter-909 should-fix 2) `evaluate --outcomes` reads its matrix by 8.2's reader
(12.1 v1.971), so the second limit's test reads a gzip matrix as its plain twin, the reader-call test reads
`_read_rows`' call of that reader, the Readers sub-bullet gains a sentence after v1.967's, and v1.971's Status
clause pushes v1.966's off, so v1.967's is the line's last.

From v1.972 (row LOG6e, review iter-909 should-fix 3 and nit 1) the Hash sub-bullet cites 10 v1.602 for the
results file, the words the spec test reads keeping their bytes, and v1.972's Status clause pushes v1.967's off,
so the test that read v1.967's as the line's last says it has left the line.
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
from test_consensus_labels_cli import A, B, PASS_TABLE, faithfulness
from test_promote_cli import STRONG, TODAY, setup, win_rows

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CLI = ROOT / "model_routing" / "cli.py"
NO_DASH = ("\u2013", "\u2014")
RESTATED = "(restated at v1.967, row LOG6a)"
ADDED_V1_971 = (" From v1.971 `evaluate --outcomes` reads its matrix by this reader too, by 12.1 v1.971, so a "
                "gzip-compressed matrix is read as its rows (restated at v1.971, row LOG6d).")
TS = "2026-12-14T00:00:00Z"
READERS_V1_966 = (
    "  - Readers: `load_records`, `load_logs` and `load_audits` all read it, and with them every `--log` read and the "
    "CLI's results, outcomes, grades and audits files: one reader serves the three, so `load_logs([path])` is still "
    "`load_records(path)` for the files 5.2 v1.958 names, and a rotation that compresses an audits file too leaves it "
    "readable.")
ADDED = (
    " The options read so are `calibrate --results`, `promote --task --outcomes`, `promote --workflow --results`, "
    "`consensus-labels --grades` and the `--audits` of `select`, `report`, `pairs` and `drift`; `evaluate "
    "--outcomes` reads its outcome matrix (12.1) by a reader of its own, which reads plain UTF-8 alone "
    "(restated at v1.967, row LOG6a).")
V1_967_LINE = (
    "- v1.967 (2026-12-14): docs and tests (8.2, row LOG6a, review iter-908 should-fix 1 and nit 1). `calibrate "
    "--results` with `--outcomes`, `promote --task --outcomes`, `consensus-labels --grades` and `report "
    "--audits` are run on a gzip-compressed file, read as its plain twin, and on one cut short, refused naming "
    "the file; 8.2 v1.966's Readers names every option read so, and `calibrate --outcomes`' `dataset_sha256` is "
    "stated to hash the results file's bytes as stored, compressed or not. No package module, README transcript "
    "or evidence file changes.")
CLAUSE_V1_967 = (
    "v1.967, docs and tests: `calibrate --results` with `--outcomes`, `promote --task --outcomes`, "
    "`consensus-labels --grades` and `report --audits` read a gzip-compressed file as its plain twin, "
    "v1.966's Readers names every option read so, and `calibrate --outcomes`' `dataset_sha256` is stated to "
    "hash the results file's bytes as stored (row LOG6a)")


def run(args, **kwargs):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args, **kwargs)
    return code, out.getvalue(), err.getvalue()


def jsonl(rows):
    return "".join(json.dumps(row) + "\n" for row in rows).encode("ascii")


def packed(path, data, mtime=0):
    path.write_bytes(gzip.compress(data, mtime=mtime))
    assert path.read_bytes()[:2] == b"\x1f\x8b"
    return path


def cut(path, gz):
    """`gz` cut 6 bytes short, so its trailer is cut and the stream ends early."""
    path.write_bytes(gz.read_bytes()[:-6])
    return path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def library_message(path):
    with pytest.raises(ValueError) as exc:
        load_records(path)
    message = str(exc.value)
    assert message.startswith(f"{path}: a gzip-compressed file that cannot be read after line ")
    return message


RESULTS = [{"task": "t", "model": "a/m", "item": f"q{i}", "correct": i % 3 != 0} for i in range(9)]


def calibrate(folder, results):
    folder.mkdir(exist_ok=True)
    code = run(["calibrate", "--results", str(results), "--stats", str(folder / "stats.json"),
                "--outcomes", str(folder / "outcomes.jsonl")])
    return code


# --- the four commands on a gzip file and its plain twin ----------------------------------------------------------

def test_calibrate_reads_a_gzip_results_file_as_its_plain_twin_the_hash_aside(tmp_path):
    plain = tmp_path / "results.jsonl"
    plain.write_bytes(jsonl(RESULTS))
    gz = packed(tmp_path / "results.jsonl.gz", jsonl(RESULTS))
    one, two = tmp_path / "one", tmp_path / "two"
    by_plain, by_gz = calibrate(one, plain), calibrate(two, gz)
    assert by_plain[0] == by_gz[0] == 0 and by_plain[2] == by_gz[2] == ""
    # from v1.990 (row CAL1) each stats file records its own results file's sha256 (4.3 v1.990), the hash aside too
    stats_one, stats_two = (one / "stats.json").read_bytes(), (two / "stats.json").read_bytes()
    assert stats_one == stats_two.replace(sha(gz).encode(), sha(plain).encode()) and stats_one != stats_two
    assert json.loads(stats_one)["results_sha256"] == [sha(plain)]
    assert json.loads(stats_two)["results_sha256"] == [sha(gz)]
    plain_out, gz_out = load_records(one / "outcomes.jsonl"), load_records(two / "outcomes.jsonl")
    assert len(plain_out) == len(gz_out) == 9
    assert {rec["dataset_sha256"] for rec in plain_out} == {sha(plain)}
    assert {rec["dataset_sha256"] for rec in gz_out} == {sha(gz)}
    assert [dict(rec, dataset_sha256=None) for rec in plain_out] == [dict(rec, dataset_sha256=None) for rec in gz_out]
    assert by_gz[1] == by_plain[1].replace(str(one), str(two)).replace(sha(plain), sha(gz))
    assert by_gz[1].endswith(f"appended 9 outcomes to {two / 'outcomes.jsonl'}, dataset_sha256 {sha(gz)}\n")


def test_the_hash_is_of_the_bytes_as_stored_so_another_gzip_header_gives_another(tmp_path):
    plain = tmp_path / "results.jsonl"
    plain.write_bytes(jsonl(RESULTS))
    zero = packed(tmp_path / "zero.jsonl.gz", jsonl(RESULTS), mtime=0)
    later = packed(tmp_path / "later.jsonl.gz", jsonl(RESULTS), mtime=1)
    assert gzip.decompress(zero.read_bytes()) == gzip.decompress(later.read_bytes()) == plain.read_bytes()
    hashes = []
    for name, results in (("plain", plain), ("zero", zero), ("later", later)):
        assert calibrate(tmp_path / name, results)[0] == 0
        got = {rec["dataset_sha256"] for rec in load_records(tmp_path / name / "outcomes.jsonl")}
        assert got == {sha(results)}
        hashes += got
    assert len(set(hashes)) == 3
    assert hashlib.sha256(gzip.decompress(zero.read_bytes())).hexdigest() == sha(plain) != sha(zero)


def test_promote_task_reads_a_gzip_outcomes_file_as_its_plain_twin(tmp_path):
    files = setup(tmp_path, win_rows())
    at = files.index("--outcomes") + 1
    plain = Path(files[at])
    assert len(load_records(plain)) == 120
    gz = packed(tmp_path / "outcomes.jsonl.gz", plain.read_bytes())
    argv = ["promote", "--task", "t", "--challenger", STRONG, "--margin", "0.02"]
    by_plain = run(argv + files, today=TODAY)
    by_gz = run(argv + files[:at] + [str(gz)] + files[at + 1:], today=TODAY)
    assert by_plain[0] == 0 and by_plain[1] and by_plain[2] == ""
    assert by_gz == by_plain
    as_json = [run(argv + f + ["--json"], today=TODAY) for f in (files, files[:at] + [str(gz)] + files[at + 1:])]
    assert as_json[0] == as_json[1] and as_json[0][0] == 0
    assert json.loads(as_json[0][1])["dataset_sha256"] == sha(tmp_path / "results0.jsonl")


def test_outcomes_from_a_results_file_and_its_gzip_twin_are_two_datasets_to_promote(tmp_path):
    files = setup(tmp_path, win_rows())
    plain = tmp_path / "results0.jsonl"
    gz = packed(tmp_path / "results0.jsonl.gz", plain.read_bytes())
    outcomes = tmp_path / "outcomes.jsonl"
    # from v1.1006 (row CAL8) into a stats file of its own: the twin's rows are merged into stats.json already,
    # and v1.1006 refuses a results file holding a merged row
    assert run(["calibrate", "--results", str(gz), "--stats", str(tmp_path / "stats-gz.json"),
                "--outcomes", str(outcomes)])[0] == 0
    assert {rec["dataset_sha256"] for rec in load_records(outcomes)} == {sha(plain), sha(gz)}
    argv = ["promote", "--task", "t", "--challenger", STRONG, "--margin", "0.02"]
    code, out, err = run(argv + files, today=TODAY)
    hashes = ", ".join(sorted([sha(plain), sha(gz)]))
    assert (code, out) == (2, "")
    assert err.startswith("error: ") and f"carry 2 dataset hashes ({hashes}); name one with dataset_sha256" in err
    for digest in (sha(plain), sha(gz)):
        picked = run(argv + files + ["--dataset-sha256", digest, "--json"], today=TODAY)
        assert picked[0] == 0 and json.loads(picked[1])["dataset_sha256"] == digest


def test_consensus_labels_reads_a_gzip_grades_file_as_its_plain_twin(tmp_path):
    plain = tmp_path / "grades.jsonl"
    plain.write_bytes(jsonl(faithfulness()))
    gz = packed(tmp_path / "grades.jsonl.gz", plain.read_bytes())
    out = tmp_path / "labels.jsonl"
    argv = ["consensus-labels", "--judges", f"{A},{B}", "--reruns", "2", "--out", str(out), "--grades"]
    by_plain = run(argv + [str(plain)])
    labels = out.read_bytes()
    out.unlink()
    by_gz = run(argv + [str(gz)])
    assert by_plain[0] == 0 and by_plain[1].startswith(PASS_TABLE) and by_plain[2] == ""
    assert by_gz == by_plain and out.read_bytes() == labels and len(labels.splitlines()) == 9


def log_and_audits(tmp_path):
    def attempt(call_id, model):
        return {"ts": TS, "call_id": call_id, "task": "t", "flavor": "cost_effective", "model": model,
                "family": model.split("/")[0], "attempt": 0, "final": True, "outcome": "ok", "error": None,
                "latency_ms": 100.0, "input_tokens": 10, "output_tokens": 5, "cost_usd": 0.01,
                "routing_cost_usd": 0.01}
    log = tmp_path / "calls.jsonl"
    log.write_bytes(jsonl([attempt(f"c{n}", "a/m" if n % 2 else "b/m") for n in range(1, 7)]))
    audits = jsonl([{"call_id": f"c{n}", "correct": n % 3 != 0} for n in range(1, 7)])
    return log, audits


def test_report_reads_a_gzip_audits_file_as_its_plain_twin(tmp_path):
    log, audits = log_and_audits(tmp_path)
    plain = tmp_path / "audits.jsonl"
    plain.write_bytes(audits)
    gz = packed(tmp_path / "audits.jsonl.gz", audits)
    for extra in ([], ["--json"]):
        by_plain = run(["report", "--log", str(log), "--audits", str(plain)] + extra)
        assert by_plain[0] == 0 and by_plain[2] == "" and "correct_calls" in by_plain[1]
        assert run(["report", "--log", str(log), "--audits", str(gz)] + extra) == by_plain
    rows = json.loads(run(["report", "--log", str(log), "--audits", str(gz), "--json"])[1])
    assert sorted((row["group"], row["audited_calls"], row["correct_calls"]) for row in rows) == [
        ("a/m", 3, 2), ("b/m", 3, 2)]


# --- each on that gzip file cut short ---------------------------------------------------------------------------

def cut_case(kind, tmp_path):
    """The argv of one command whose gzip input is cut short, that file, and the files it must not write."""
    if kind == "calibrate":
        bad = cut(tmp_path / "results.jsonl.gz", packed(tmp_path / "whole.gz", jsonl(RESULTS)))
        stats, outcomes = tmp_path / "stats.json", tmp_path / "outcomes.jsonl"
        return (["calibrate", "--results", str(bad), "--stats", str(stats), "--outcomes", str(outcomes)], bad,
                [stats, outcomes], {})
    if kind == "promote":
        files = setup(tmp_path, win_rows())
        at = files.index("--outcomes") + 1
        bad = cut(tmp_path / "outcomes.jsonl.gz", packed(tmp_path / "whole.gz", Path(files[at]).read_bytes()))
        argv = ["promote", "--task", "t", "--challenger", STRONG, "--margin", "0.02"]
        return argv + files[:at] + [str(bad)] + files[at + 1:], bad, [], {"today": TODAY}
    if kind == "consensus-labels":
        bad = cut(tmp_path / "grades.jsonl.gz", packed(tmp_path / "whole.gz", jsonl(faithfulness())))
        out = tmp_path / "labels.jsonl"
        return (["consensus-labels", "--grades", str(bad), "--judges", f"{A},{B}", "--reruns", "2", "--out", str(out)],
                bad, [out], {})
    log, audits = log_and_audits(tmp_path)
    bad = cut(tmp_path / "audits.jsonl.gz", packed(tmp_path / "whole.gz", audits))
    return ["report", "--log", str(log), "--audits", str(bad)], bad, [], {}


@pytest.mark.parametrize("kind", ["calibrate", "promote", "consensus-labels", "report"])
def test_a_gzip_file_cut_short_exits_2_naming_it_and_writes_nothing(tmp_path, kind):
    argv, bad, unwritten, kwargs = cut_case(kind, tmp_path)
    before = sorted((p.name, p.read_bytes()) for p in tmp_path.rglob("*") if p.is_file())
    code, out, err = run(argv, **kwargs)
    assert (code, out) == (2, "")
    assert err == "error: " + library_message(bad) + "\n" and err.count("\n") == 1
    assert all(not path.exists() for path in unwritten)
    assert sorted((p.name, p.read_bytes()) for p in tmp_path.rglob("*") if p.is_file()) == before


# --- the stated limits ------------------------------------------------------------------------------------------

def test_calibrate_refuses_a_gzip_outcomes_file_and_leaves_it_and_the_stats_file_as_they_were(tmp_path):
    # named test_calibrate_appends_plain_lines_to_a_gzip_outcomes_file_which_the_next_read_refuses until v1.968
    # (row LOG6c), which refuses such a FILE before anything is written
    plain = tmp_path / "results.jsonl"
    plain.write_bytes(jsonl(RESULTS))
    assert calibrate(tmp_path / "first", plain)[0] == 0
    first = (tmp_path / "first" / "outcomes.jsonl").read_bytes()
    outcomes = packed(tmp_path / "outcomes.jsonl.gz", first)
    stored = outcomes.read_bytes()
    stats = tmp_path / "stats.json"
    code, out, err = run(["calibrate", "--results", str(plain), "--stats", str(stats), "--outcomes", str(outcomes)])
    assert (code, out) == (2, "")  # from v1.968 (row LOG6c)
    assert err == (f"error: --outcomes {outcomes} is a gzip-compressed file (its first two bytes are 0x1f 0x8b), "
                   "and calibrate appends plain lines, which would leave it unreadable: decompress it or name "
                   "another file\n")
    assert outcomes.read_bytes() == stored and not stats.exists()
    assert load_records(outcomes) == load_records(tmp_path / "first" / "outcomes.jsonl")


def test_evaluate_reads_a_gzip_matrix_as_its_plain_twin(tmp_path):
    # named test_evaluate_reads_a_plain_matrix_alone_so_a_gzip_one_exits_2_naming_no_file until v1.971
    # (row LOG6d), whose `_read_rows` reads the matrix by 8.2's reader
    rows = [{"task": "t", "item": f"q{i:02d}", "model": m, "correct": m == "a/best" or i % 4 != 0, "cost_usd": c}
            for i in range(40) for m, c in (("a/cheap", 0.001), ("a/best", 0.01))]
    plain = tmp_path / "matrix.jsonl"
    plain.write_bytes(jsonl(rows))
    gz = packed(tmp_path / "matrix.jsonl.gz", jsonl(rows))
    want = run(["evaluate", "--outcomes", str(plain)])
    assert want[0] == 0 and want[1].startswith("bar 0.8, cost_effective\n") and want[2] == ""
    assert run(["evaluate", "--outcomes", str(gz)]) == want  # from v1.971 (row LOG6d)


def test_every_reader_call_in_the_cli_reads_an_option_the_restated_sentence_names():
    tree = ast.parse(CLI.read_text(encoding="utf-8"))
    calls = set()
    for function in [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]:
        for node in ast.walk(function):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in ("load_records", "load_audits", "load_logs", "_read_logs", "_read_rows",
                                         "_numbered_objects")):   # from v1.1030 (row OUT5)
                calls.add((function.name, node.func.id, ast.unparse(node.args[0])))
    assert calls == {
        ("_cmd_calibrate", "load_records", "args.results"),
        ("_promote_workflow", "load_records", "args.results"),
        # from v1.1022 (row OUT4) each FILE of args.outcomes, below; from v1.1030 (row OUT5) by load_records' reader,
        # each record with its line, where v1.1022 to v1.1029 called load_records(path)
        ("_cmd_promote", "_numbered_objects", "path"),
        ("_cmd_consensus_labels", "load_records", "args.grades"),
        ("_cmd_demo", "load_records", "Path(args.out) / 'calls.jsonl'"),
        ("_window_stats", "load_audits", "args.audits"), ("_window_stats", "_read_logs", "args.log"),
        ("_cmd_report", "load_audits", "args.audits"), ("_cmd_report", "_read_logs", "args.log"),
        ("_report_opportunities", "load_audits", "args.audits"), ("_report_opportunities", "_read_logs", "args.log"),
        ("_report_delegation", "_read_logs", "args.log"),
        ("_cmd_pairs", "load_audits", "args.audits"), ("_cmd_pairs", "_read_logs", "args.log"),
        ("_cmd_drift", "load_audits", "args.audits"), ("_cmd_drift", "_read_logs", "args.log"),
        ("_cmd_evaluate", "_read_rows", "args.outcomes"),
    }
    # from v1.1022 (row OUT4) promote reads each of its --outcomes files in one comprehension over the option
    [promote] = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_cmd_promote"]
    loops = [(ast.unparse(g.target), ast.unparse(g.iter)) for n in ast.walk(promote) if isinstance(n, ast.ListComp)
             for g in n.generators if "_numbered_objects" in ast.unparse(n.elt)]   # load_records to v1.1029
    assert loops == [("path", "args.outcomes")]
    source = (ROOT / "model_routing" / "evaluate.py").read_text(encoding="utf-8")
    reader = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == "_read_rows"][0]
    body = ast.get_source_segment(source, reader)
    assert "_numbered_objects(path)" in body and "open(" not in body  # from v1.971 (row LOG6d)


# --- the spec lines ---------------------------------------------------------------------------------------------

def section_82():
    design = DESIGN.read_text(encoding="utf-8")
    start = design.index("\n### 8.2 ")
    return design[start:design.index("\n### 8.3 ", start)]


def test_v1_966_s_readers_sub_bullet_is_restated_at_v1_967():
    head = "  - Readers: `load_records`, `load_logs` and `load_audits` all "
    found = [x for x in section_82().split("\n") if x.startswith(head)]
    assert len(found) == 1
    assert found[0] == READERS_V1_966 + ADDED + ADDED_V1_971  # its other words keep their bytes; v1.971's last
    assert DESIGN.read_text(encoding="utf-8").count(RESTATED) == 1


def test_design_8_2_states_v1_967():
    # named test_design_8_2_ends_with_v1_967 until v1.970 (row LOG6b), whose item follows it
    lines = section_82().split("\n")
    head = [i for i, text in enumerate(lines) if text.startswith("- v1.967 docs and tests (row LOG6a, ")]
    assert len(head) == 1
    subs = []
    for text in lines[head[0] + 1:]:
        if not text.startswith("  - "):
            break
        subs.append(text[4:].split(":", 1)[0])
    assert subs == ["Restated in place", "Commands (tests/test_cli_gzip_inputs_v1_967.py)", "Hash",
                    "Stated limits", "Code", "Tests (tests/test_cli_gzip_inputs_v1_967.py)"]
    assert lines[head[0] - 1].startswith("  - Tests (tests/test_monitor_gzip_logs_v1_966.py): ")
    assert lines[head[0] + len(subs) + 1].startswith("- v1.970 tests (row LOG6b, ")  # from v1.970
    body = "\n".join(lines[head[0]:head[0] + 1 + len(subs)])
    for word in ("review iter-908 should-fix 1 and nit 1", "no test ran a command on one save `report --log`",
                 "the sub-bullet named no option", "marked restated at v1.967, row LOG6a",
                 "Its other words keep their bytes", "cut 6 bytes short exits 2 with one `error:` line naming the file",
                 "nothing on stdout and no file written", "the log `demo` has just written",
                 "the sha256 of the results file's bytes as stored", "another `mtime`, say",
                 "refused without `--dataset-sha256` as any two are",
                 "it exits 0 and leaves bytes after the last member",
                 "`'utf-8' codec can't decode byte 0x8b in position 1: invalid start byte`, which names no file",
                 "Code: none.", "keeps its 93 names", "the restated sentence and its mark"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body


def test_the_changelog_holds_v1_967_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_967_and_the_status_line_leads_with_it until v1.968 (row LOG6c),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_967_and_its_clause_comes_second_in_the_status_line until v1.971 (row LOG6d),
    # whose clause pushed v1.966's off, so v1.967's was the line's last, and
    # test_the_changelog_holds_v1_967_and_its_clause_ends_the_status_line until v1.972 (row LOG6e), whose clause
    # pushed v1.967's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-238] == V1_967_LINE
    assert changelog[-239].startswith("- v1.966 (2026-12-14): ")
    assert sum(line.startswith("- v1.967 ") for line in changelog) == 1
    assert V1_967_LINE.isascii() and not any(d in V1_967_LINE for d in NO_DASH)
    assert len(V1_967_LINE.encode("utf-8")) <= 600
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # from v1.968 (row LOG6c)
    assert CLAUSE_V1_967 not in status and "; v1.967, " not in status and "(row LOG6a)" not in status  # from v1.972
    assert "; v1.962, " not in status and "(row LOG5b)" not in status  # v1.967's clause pushed v1.962's off
    assert status.endswith(" (row STATSKEY1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
