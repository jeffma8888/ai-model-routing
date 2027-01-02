"""DESIGN 10 v1.1068 (row SAME4c, review iter-1042 nits 1, 3 and 4): v1.1066's check item and `_resolved`'s
docstring say its `RecursionError` reading holds for a call from a normal stack, with `_same_file` the backstop for
two names of one existing file from a deeper one; the lead sentence says why `consensus-labels --out` is not among
3.13's and 3.14's lines; the check item names the `--out` shapes that are an input once followed through such a
chain. Docs and tests only: no function, message or output changes.
"""

import os
import sys
from pathlib import Path

from model_routing import cli
from test_cli_gzip_outcomes_v1_968 import run
from test_cli_link_chain_v1_1066 import LINKS, RECURSES, demo, eloop, state  # noqa: F401 (demo is a fixture)

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"

LEAD = ("`consensus-labels --out` is not in that list because the probe gave it the calls log as its grades file, "
        "which 3.13 and 3.14 refused for its first row, `error: a grade row needs a non-empty string 'item': ...`, "
        "before they came to the open of `--out`; given a good grades file it gets the system's line on every "
        "version, as the tests below show (from v1.1068, row SAME4c, review iter-1042 nit 3).")
STACK = ("Called from a normal stack, a path that raises it holds links nested about a thousand deep",
         "From v1.1068 (row SAME4c, review iter-1042 nit 1): `RecursionError` counts the caller's frames too, so called "
         "from a stack already near the interpreter's limit, `_resolved` can raise it for a short chain the system opens "
         "and give that path made absolute, unresolved; each comparison of resolved paths that refuses an `--out` or "
         "`--outcomes` naming an input stands beside `_same_file` (v1.994, and v1.998 for `pairs` and "
         "`consensus-labels`), which asks the system by device and inode, so for two files that exist it is the backstop "
         "that still finds them one file")
# SHAPES[0]'s tag ends in a colon and it says it holds for the same reason from v1.1070 (row SAME4e)
SHAPES = ("From v1.1068 (row SAME4c, review iter-1042 nit 4): `pairs` given any `--out` that is an input once followed "
          "through such a chain gets, for the same reason, the same answer, one line naming that `--out`, the system's "
          "on 3.10 to 3.12 and the names line on 3.13 and 3.14, unless that `--out` made absolute, each `..` dropped "
          "with the name before it, is already the input's resolved path.",  # split from the `c20`/`c1199` sentence at v1.1069 (row SAME4d)
          "So `--out D/d1199/../c0` beside `--log D/x/c0`, `d1` a link to `x/y` and `d2` to `d1199` each a link to the "
          "one before, gets the system's line on 3.10 to 3.12 and the names line on 3.13 and 3.14, and "
          "`--out D/e1199/../calls.jsonl` beside `--log D/calls.jsonl`, `e1` to `e1199` ending at a folder `e0` in `D`, "
          "the names line on every version")
CODE = ("From v1.1068 (row SAME4c, review iter-1042 nits 1, 3 and 4) the lead sentence says why `consensus-labels "
        "--out` is not among 3.13's and 3.14's lines, this check item has the stack clause and the `--out` shapes, "
        "and `_resolved`'s docstring the stack clause, no function, message or output changing; "
        "tests/test_cli_link_chain_docs_v1_1068.py pins")
DOC = ("``RecursionError`` counts the caller's frames too, so from a stack already near the limit a short chain the "
       "system opens can come back unresolved; each comparison of these paths that refuses an output naming an input "
       "stands beside ``_same_file``, which asks the system by device and inode and so still finds two names of one "
       "existing file (v1.1068, row SAME4c).")
CLAUSE = ("v1.1068, docs and tests: DESIGN 10 v1.1066 and `_resolved`'s docstring say its `RecursionError` reading holds "
          "for a call from a normal stack, with `_same_file` the backstop for two files that exist, why "
          "`consensus-labels --out` is not among 3.13's and 3.14's lines there, and which `--out` shapes that are an "
          "input once followed through such a chain get the system's line on 3.10 to 3.12 and the names line on 3.13 "
          "and 3.14 (row SAME4c)")
LINE = ("- v1.1068 (2026-12-20): docs and tests (10, row SAME4c). DESIGN 10 v1.1066's check item and `_resolved`'s "
        "docstring say the `RecursionError` reading holds for a call from a normal stack, `_same_file` finding two "
        "names of one existing file from a deeper one; its lead sentence says why `consensus-labels --out` is not "
        "among 3.13's and 3.14's lines; its check item names the `--out` shapes that are an input once followed "
        "through such a chain. No function, message or output changes.")


def folders(tmp_path, demo):
    """In ``tmp_path``: ``x/y`` a folder and ``x/c0`` the demo's calls log, ``d1`` a link to ``x/y`` and ``d2`` to
    ``d<LINKS>`` each a link to the one before; ``e0`` a folder and ``e1`` to ``e<LINKS>`` each a link to the one
    before; and ``calls.jsonl`` the calls log again."""
    data = (demo / "calls.jsonl").read_bytes()
    (tmp_path / "x" / "y").mkdir(parents=True)
    (tmp_path / "e0").mkdir()
    (tmp_path / "x" / "c0").write_bytes(data)
    (tmp_path / "calls.jsonl").write_bytes(data)
    os.symlink("x/y", tmp_path / "d1")
    for i in range(1, LINKS + 1):
        os.symlink(f"e{i - 1}", tmp_path / f"e{i}")
        if i > 1:
            os.symlink(f"d{i - 1}", tmp_path / f"d{i}")


# --- the --out shapes ------------------------------------------------------------------------------------------

def test_an_out_that_is_the_log_through_a_folder_chain_whose_dotdot_names_another_folder(tmp_path, demo):
    folders(tmp_path, demo)
    out = f"{tmp_path}/d{LINKS}/../c0"
    assert os.path.samefile(tmp_path / "x" / "c0", os.path.join(tmp_path, "x", "y", "..", "c0"))
    assert Path(os.path.abspath(out)) != (tmp_path / "x" / "c0").resolve()   # `..` dropped by name: another path
    before, inputs = state(tmp_path), state(demo)
    code, stdout, err = run(["pairs", "--log", str(tmp_path / "x" / "c0"), "--out", out])
    assert (code, stdout) == (2, "")
    if RECURSES:   # the two names compare as two files; the whole write meets the system's ELOOP
        assert err == eloop(out)
    else:
        assert err == f"error: --out {out} names the log or the audits file\n"
    assert state(tmp_path) == before and state(demo) == inputs


def test_an_out_whose_dotdot_by_name_is_the_log_gets_the_names_line_on_every_version(tmp_path, demo):
    folders(tmp_path, demo)
    out = f"{tmp_path}/e{LINKS}/../calls.jsonl"
    assert Path(os.path.abspath(out)) == (tmp_path / "calls.jsonl").resolve()   # tmp_path holds no link
    before, inputs = state(tmp_path), state(demo)
    assert run(["pairs", "--log", str(tmp_path / "calls.jsonl"), "--out", out]) == (
        2, "", f"error: --out {out} names the log or the audits file\n")
    assert state(tmp_path) == before and state(demo) == inputs


# --- a deep stack ----------------------------------------------------------------------------------------------

def test_resolved_from_a_stack_near_the_limit_and_same_file_beside_it(tmp_path):
    (tmp_path / "c0").write_text("x\n", encoding="utf-8")
    for i in range(1, 31):
        os.symlink(f"c{i - 1}", tmp_path / f"c{i}")
    c20, c30 = tmp_path / "c20", tmp_path / "c30"
    os.close(os.open(c20, os.O_RDONLY))   # a chain the system opens
    depth, frame = 0, sys._getframe()
    while frame is not None:
        depth, frame = depth + 1, frame.f_back
    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(depth + 15)
    try:
        got, same = cli._resolved(c20), cli._same_file(c30, c20)
    finally:
        sys.setrecursionlimit(limit)
    if RECURSES:
        assert got == Path(os.path.abspath(c20)) != (tmp_path / "c0").resolve()
    else:
        assert got == (tmp_path / "c0").resolve()
    assert same is True
    assert cli._resolved(c20) == (tmp_path / "c0").resolve()   # from this test's own stack, on every version


# --- the spec --------------------------------------------------------------------------------------------------

def test_design_10_v1_1066s_items_say_the_stack_clause_the_out_shapes_and_the_consensus_labels_case():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [lead] = [x for x in lines if x.startswith("- v1.1066 ")]
    [check] = [x for x in lines if x.startswith("  - v1.1066 check: ")]
    [code] = [x for x in lines if x.startswith("  - v1.1066 code and tests: ")]
    assert lead.count(LEAD) == 1 and lead.count("the two names being one file once followed. " + LEAD + " ") == 1
    for part in STACK + SHAPES:
        assert check.count(part) == 1, part[:60]
    assert "A path that raises it holds links" not in check
    assert check.index(STACK[0]) < check.index(STACK[1]) < check.index(SHAPES[0]) < check.index(SHAPES[1])
    assert check.endswith("3.13 and 3.14 never raise it, so every run there is v1.1065's.")
    assert code.count(CODE) == 1
    for x in (lead, check, code):
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_resolveds_docstring_says_the_stack_clause_and_names_same_file():
    doc = " ".join(cli._resolved.__doc__.split())
    assert doc.count(DOC) == 1 and doc.endswith(DOC)
    assert doc.count("called from a normal stack, such a path is past every system's bound") == 1


def test_the_changelog_holds_v1_1068_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1068_and_the_status_line_leads_with_it until v1.1069 (row SAME4d),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1068_and_its_clause_comes_second_in_the_status_line until v1.1072 (row CAL3a),
    # whose clause made v1.1068's the line's last, and
    # test_the_changelog_holds_v1_1068_and_its_clause_ends_the_status_line until v1.1073 (row COUNT1),
    # whose clause pushed v1.1068's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-133] == LINE
    assert changelog[-134].startswith("- v1.1067 (2026-12-20): ")
    assert changelog[-132].startswith("- v1.1069 (2026-12-21): ")  # from v1.1069 (row SAME4d)
    assert sum(x.startswith("- v1.1068 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1068, " not in status and "(row SAME4c)" not in status  # from v1.1073 (row COUNT1)
    assert "; v1.1067, " not in status and "(row SAME4b)" not in status  # from v1.1072 (row CAL3a)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1063, " not in status and "(row NUM1a)" not in status
    assert "; v1.1064, " not in status and "(row NUM1b)" not in status  # from v1.1069 (row SAME4d)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
