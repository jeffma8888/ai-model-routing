"""DESIGN 10 v1.972 (row LOG6e, review iter-909 should-fix 3 and nit 1): the hash rule where a reader of `calibrate`
looks it up.

At v1.971 the sentence that `calibrate --outcomes`' `dataset_sha256` hashes the results file's bytes as stored, so a
gzip-compressed file's compressed bytes, was in 8.2 v1.967's Hash sub-bullet alone: 10's v1.602 `--outcomes`
sub-bullet said "the results file's bytes" with no pointer to it, and the Hash sub-bullet said "as 10 v1.602 says of
the labeled file", the words of 4.3 v1.602's item, not 10's. From v1.972 10 v1.602 gains the clause and the Hash
sub-bullet cites 10 v1.602 for the results file, each marked restated at v1.972, every other word keeping its bytes.
No function, record or message changes; docs and tests only, so no red commit.

From v1.973 (row LOG6j, review iter-913 nit 6) v1.973's CHANGELOG line follows v1.972's, its Status clause
leading, so the test that read v1.972's as last and leading says it comes second.

From v1.976 (row PRICE3) v1.976's Status clause pushes v1.971's off, so the test that read v1.972's clause before
v1.971's says it ends the line.

From v1.977 (row LOG6q) v1.977's Status clause pushes v1.972's off, so the test that read v1.972's as the line's
last says it has left.

From v1.990 (row CAL1) v1.990's three sub-bullets follow v1.972's under `calibrate`, so `v1_972_items` reads
v1.972's up to the first of them.

From v1.993 (row DOC111) the last sentence of 10 v1.602 is restated in place, so the v1.971 pin puts it
back to its v1.992 words before it hashes the line.

From v1.1025 (row CAL10c) `_merged_already`, which only `_cmd_calibrate` calls, asks `item_outcomes` too, so
cli.py holds two calls of it, both in calibrate's code.
"""
import ast
import hashlib
from pathlib import Path

from model_routing import load_records
from test_calibrate_bytes_docs_v1_993 import NEW_602, OLD_602
from test_cli_gzip_inputs_v1_967 import RESULTS, calibrate, jsonl, packed, sha

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PACKAGE = ROOT / "model_routing"
NO_DASH = ("\u2013", "\u2014")
MARK = "restated at v1.972, row LOG6e"
TEN = "  - v1.602 `calibrate ... [--outcomes FILE]` (row GATE1b): "
HASH = "  - Hash: `calibrate --outcomes`' `dataset_sha256` is the sha256 of the results file's bytes as stored, "
FOUR3 = "- v1.602 per-item outcomes (row GATE1b): "
INSERT_10 = " as stored, so a gzip-compressed file's compressed bytes (8.2 v1.967; restated at v1.972, row LOG6e),"
OLD_CITE = "as 10 v1.602 says of the labeled file"
NEW_CITE = ("as 10 v1.602 says of the results file (restated at v1.972, row LOG6e, where it said "
            "\"of the labeled file\", the words of 4.3 v1.602's item)")
# the sha256 of each line as v1.971 (dfea5fb) left it
V1_971_SHA = {
    TEN: "b47c3ac8c8a760e81e762925d62053c7422f816cff0b196784ca2a3e291396bb",
    HASH: "b2d4bff93c2cee958714d03d787d740b80fbd811a9be0290818e16ea86e96514",
    FOUR3: "7d7427383c9448faac45818b9795b1fe924eba8eb756ba9e0f98323a2703bc35",
}
LINE = (
    "- v1.972 (2026-12-15): docs and tests (10, 8.2, row LOG6e, review iter-909 should-fix 3 and nit 1). 10 "
    "v1.602's `calibrate --outcomes` sub-bullet says `dataset_sha256` hashes the results file's bytes as stored, "
    "so a gzip-compressed file's compressed bytes, as 8.2 v1.967 says, and 8.2 v1.967's Hash cites 10 v1.602 for "
    "the results file, not 4.3 v1.602's words for the labeled file. No function, record or message changes, so "
    "every README transcript and evidence file keeps its bytes.")
CLAUSE = (
    "v1.972, docs and tests: 10 v1.602 says `calibrate --outcomes`' `dataset_sha256` hashes the results file's "
    "bytes as stored, so a gzip-compressed file's compressed bytes, and 8.2 v1.967's Hash cites 10 v1.602 for "
    "the results file, where it quoted 4.3 v1.602's words (row LOG6e)")


def design():
    return DESIGN.read_text(encoding="utf-8")


def section(head, after):
    text = design()
    start = text.index(head)
    return text[start:text.index(after, start)]


def the_line(prefix):
    found = [x for x in design().split("\n") if x.startswith(prefix)]
    assert len(found) == 1, prefix
    return found[0]


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- the two restated sentences ---------------------------------------------------------------------------------

def test_10_v1_602_says_the_bytes_are_hashed_as_stored_and_its_other_words_keep_their_bytes():
    line = the_line(TEN)
    assert line in section("## 10. ", "## 11. ")
    assert line.count(INSERT_10) == 1 and line.count(MARK) == 1 and line.count("as stored") == 1
    assert ("the command computes the sha256 of the results file's bytes" + INSERT_10
            + " and passes it with the rows to `item_outcomes` (4.3) before anything is written") in line
    assert digest(line.replace(NEW_602, OLD_602, 1).replace(INSERT_10, "")) == V1_971_SHA[TEN]  # from v1.993


def test_8_2_v1_967_s_hash_cites_10_v1_602_for_the_results_file():
    line = the_line(HASH)
    eight2 = section("### 8.2 ", "### 8.3 ")
    lines = eight2.split("\n")
    at = lines.index(line)
    head = [i for i, x in enumerate(lines) if x.startswith("- v1.967 docs and tests (row LOG6a, ")]
    assert len(head) == 1 and lines[head[0] + 3] == line  # v1.967's third sub-bullet, after Commands
    assert at == head[0] + 3
    assert line.count(NEW_CITE) == 1 and line.count(MARK) == 1 and OLD_CITE not in line
    assert digest(line.replace(NEW_CITE, OLD_CITE)) == V1_971_SHA[HASH]


def test_each_citation_names_words_its_item_holds():
    ten, four3, hash_line = the_line(TEN), the_line(FOUR3), the_line(HASH)
    # the Hash sub-bullet cites 10 v1.602 for the results file, and 10 v1.602 says so
    assert ten.count("the sha256 of the results file's bytes as stored") == 1
    assert "labeled file" not in ten
    assert hash_line.count("the sha256 of the results file's bytes as stored") == 1
    # its mark names the words it replaced as 4.3 v1.602's, and 4.3 v1.602 holds them
    assert four3 in section("### 4.3 ", "### 4.4 ")
    assert four3.count("the sha256 of the labeled file's bytes") == 1
    # 10 v1.602 cites 8.2 v1.967 for the compressed bytes, and 8.2 v1.967's Hash says them
    assert "for a gzip-compressed file, of its compressed bytes" in hash_line


def test_4_3_v1_602_keeps_its_bytes():
    assert digest(the_line(FOUR3)) == V1_971_SHA[FOUR3]


# --- what the restated words say ----------------------------------------------------------------------------------

def test_calibrate_outcomes_hashes_a_gzip_results_file_s_bytes_as_stored(tmp_path):
    gz = packed(tmp_path / "results.jsonl.gz", jsonl(RESULTS))
    code, out, err = calibrate(tmp_path / "run", gz)
    assert (code, err) == (0, "")
    want = hashlib.sha256(gz.read_bytes()).hexdigest()
    assert want == sha(gz) != hashlib.sha256(jsonl(RESULTS)).hexdigest()
    outcomes = tmp_path / "run" / "outcomes.jsonl"
    assert out.endswith(f"appended 9 outcomes to {outcomes}, dataset_sha256 {want}\n")
    assert {rec["dataset_sha256"] for rec in load_records(outcomes)} == {want}


def test_calibrate_is_item_outcomes_one_caller_in_the_package():
    calls = []
    for path in sorted(PACKAGE.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                func = node.func
                name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
                if name == "item_outcomes":
                    calls.append(path.name)
    # from v1.1025 (row CAL10c) twice in cli.py: _cmd_calibrate's and _merged_already's, which only it calls;
    # from v1.1027 (row CAL10a) three times, with _stopped_append's, which only it calls too
    assert calls == ["cli.py", "cli.py", "cli.py"]
    tree = ast.parse((PACKAGE / "cli.py").read_text(encoding="utf-8"))
    callers = sorted(f.name for f in tree.body if isinstance(f, ast.FunctionDef) for n in ast.walk(f)
                     if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "item_outcomes")
    assert callers == ["_cmd_calibrate", "_merged_already", "_stopped_append"]
    stops = sorted(f.name for f in tree.body if isinstance(f, ast.FunctionDef) for n in ast.walk(f)
                   if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "_stopped_append")
    assert stops == ["_cmd_calibrate"]
    asks = sorted(f.name for f in tree.body if isinstance(f, ast.FunctionDef) for n in ast.walk(f)
                  if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "_merged_already")
    assert asks == ["_cmd_calibrate"]
    source = (PACKAGE / "cli.py").read_text(encoding="utf-8")
    # from v1.990 (row CAL1) twice: in the --outcomes block, as at v1.972, and right after the stats file is read
    # when there is no --outcomes, the one hash (10 v1.990)
    assert source.count("hashlib.sha256(Path(args.results).read_bytes()).hexdigest()") == 2


# --- the spec lines -------------------------------------------------------------------------------------------------

def v1_972_items():
    lines = design().split("\n")
    at = [i for i, x in enumerate(lines) if x.startswith("  - v1.969 tests (tests/test_cli_gzip_outcomes_v1_969.py): ")]
    assert len(at) == 1
    items = []
    for x in lines[at[0] + 1:]:
        if not x.startswith("  - v1.972 "):
            # from v1.990 (row CAL1) v1.990's sub-bullets follow v1.972's, before v1.603's `promote`
            assert x.startswith("  - v1.990 once per results file (row CAL1, ")
            break
        items.append(x)
    return items


def test_design_10_states_v1_972_after_v1_969_in_calibrate_s_bullet():
    items = v1_972_items()
    assert [x[4:].split(":", 1)[0].split(" (", 1)[0] for x in items] == [
        "v1.972 hash words", "v1.972 restated in place", "v1.972 unchanged", "v1.972 code", "v1.972 tests"]
    assert items[0].startswith("  - v1.972 hash words (row LOG6e, review iter-909 should-fix 3 and nit 1; 10 v1.602, "
                               "8.2 v1.967): ")
    assert items[-1].startswith("  - v1.972 tests (tests/test_design_hash_as_stored_v1_972.py): ")
    body = "\n".join(items)
    assert body in section("## 10. ", "## 11. ")
    for word in ("was in 8.2 v1.967's Hash sub-bullet alone", "where a reader of `calibrate` looks the hash up",
                 "with no pointer to it", "\"as 10 v1.602 says of the labeled file\"",
                 "the words of 4.3 v1.602's `item_outcomes` item, not of 10's",
                 "\"as stored, so a gzip-compressed file's compressed bytes (8.2 v1.967)\"",
                 "its mark inside that parenthesis", "\"as 10 v1.602 says of the results file\"",
                 "its mark naming the words it replaced", "The other words of both keep their bytes",
                 "the function hashes no file", "`calibrate --outcomes` is its one caller in model_routing/",
                 "keeps its 93 names", "v1.969's spec test reads its sub-bullets up to v1.972's"):
        assert body.count(word) == 1, word
    assert body.isascii() and not any(d in body for d in NO_DASH) and "``" not in body
    # the quoted clause is the inserted one with its mark taken out
    assert INSERT_10.replace("; " + MARK, "") == " as stored, so a gzip-compressed file's compressed bytes (8.2 v1.967),"


def test_the_changelog_holds_v1_972_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_972_and_the_status_line_leads_with_it until v1.973 (row LOG6j),
    # whose line follows it and whose clause leads, and
    # test_the_changelog_holds_v1_972_and_its_clause_comes_second_in_the_status_line until v1.976 (row PRICE3),
    # whose clause pushed v1.971's off, so v1.972's was the line's last, and
    # test_the_changelog_holds_v1_972_and_its_clause_ends_the_status_line until v1.977 (row LOG6q), whose clause
    # pushed v1.972's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-231] == LINE
    assert changelog[-232].startswith("- v1.971 (2026-12-14): ")
    assert sum(x.startswith("- v1.972 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    status = design().split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # from v1.973 (row LOG6j)
    assert CLAUSE not in status and "; v1.972, " not in status and "(row LOG6e)" not in status  # from v1.977
    assert "; v1.967, " not in status and "(row LOG6a)" not in status  # v1.972's clause pushed v1.967's off
    assert status.endswith(" (row PROMCOMB1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()
