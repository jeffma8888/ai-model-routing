"""DESIGN 10 v1.1069 (row SAME4d, review iter-1044 nits 1 and 2): v1.1066's lead sentence names the
`consensus-labels --out` run's grades file, the calls log, as the one file of its probe that was not good, and its
check item gives the `pairs --log c20 --out c1199` example and the rule for any `--out` that is an input once
followed through such a chain in two sentences, their facts unchanged. Docs and tests only: no function, message
or output changes.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"

# from row SAME4f (review iter-1046 nit 2) the lead test reads the words between these two, not v1.1070's whole
# LEAD, which tests/test_cli_link_chain_words_v1_1070.py and tests/test_cli_link_chain_v1_1066.py's ITEMS pin
GOOD = "with every other file good"
ENDED = ", ended on 3.10.20, 3.11.15 and 3.12.7 in that traceback, exit 1;"
WHY = ("`consensus-labels --out` is not in that list because the probe gave it the calls log as its grades file, "
       "which 3.13 and 3.14 refused for its first row")
EXAMPLE = ("`pairs --log c20 --out c1199` gets one line naming that `--out` too, but the system's, from the whole write, "
           "where 3.13 and 3.14 refuse the run first as naming the log: on 3.10 to 3.12 the two names compare as two "
           "files, and since no write can go through the chain no input is overwritten.")
RULE = ("From v1.1068 (row SAME4c, review iter-1042 nit 4): `pairs` given any `--out` that is an input once followed "
        "through such a chain gets, for the same reason, the same answer, one line naming that `--out`, the system's "
        "on 3.10 to 3.12 and the names line on 3.13 and 3.14, unless that `--out` made absolute, each `..` dropped "
        "with the name before it, is already the input's resolved path.")  # from v1.1070 (row SAME4e, nits 1 and 2)
SO = "So `--out D/d1199/../c0` beside `--log D/x/c0`"
CODE = ("From v1.1069 (row SAME4d, review iter-1044 nits 1 and 2) the lead sentence names the `consensus-labels --out` "
        "run's grades file as the one file of the probe that was not good, and this check item gives the "
        "`pairs --log c20 --out c1199` example and the rule for any `--out` that is an input once followed through such "
        "a chain in two sentences, their facts unchanged; tests/test_cli_link_chain_words_v1_1069.py pins both "
        "sentences and the CHANGELOG and Status lines.")
CLAUSE = ("v1.1069, docs and tests: DESIGN 10 v1.1066's lead names the `consensus-labels --out` run's grades file as "
          "the one file of its probe that was not good, and its check item gives the `pairs --log c20 --out c1199` "
          "example and the rule for any `--out` that is an input once followed through such a chain in two sentences "
          "(row SAME4d)")
LINE = ("- v1.1069 (2026-12-21): docs and tests (10, row SAME4d). DESIGN 10 v1.1066's lead sentence names the "
        "`consensus-labels --out` run's grades file, the calls log, as the one file of its probe that was not good, "
        "and its check item gives the `pairs --log c20 --out c1199` example and the rule for any `--out` that is an "
        "input once followed through such a chain in two sentences, their facts unchanged. No function, message or "
        "output changes.")


def _items():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [i] = [k for k, x in enumerate(lines) if x.startswith("- v1.1066 ")]
    assert lines[i + 1].startswith("  - v1.1066 check: ") and lines[i + 3].startswith("  - v1.1066 code and tests: ")
    return lines[i], lines[i + 1], lines[i + 3]


def test_v1_1066s_lead_names_the_one_file_of_its_probe_given_for_another_flag():
    # named test_v1_1066s_lead_names_the_one_file_of_its_probe_that_was_not_good until v1.1070 (row SAME4e),
    # whose lead calls the calls log a file given as the grades file, not a file that was not good
    # and from row SAME4f (review iter-1046 nit 2) it pins only what v1.1069 changed that still holds: between
    # `with every other file good` and `ended` the lead names its one exception, the `consensus-labels --out` run
    # and the calls log as its grades file, before the sentence that says why, as v1.1069's and v1.1070's words do
    lead, _, _ = _items()
    assert lead.count(GOOD) == 1 and lead.count(ENDED) == 1 and lead.count(WHY) == 1
    named = lead[lead.index(GOOD) + len(GOOD):lead.index(ENDED)]
    for part in (" but ", "`consensus-labels --out` run", "the calls log", "grades file"):
        assert named.count(part) == 1, part
    assert lead.index(ENDED) < lead.index(WHY)   # the named exception comes before the sentence that says why


def test_v1_1066s_check_item_gives_the_example_and_the_rule_in_two_sentences():
    _, check, _ = _items()
    assert check.count(". " + EXAMPLE + " " + RULE + " " + SO) == 1   # each a sentence of its own, in this order
    assert "`pairs --log c20 --out c1199`, and from v1.1068" not in check
    assert "so does `pairs` given" not in check
    # the facts the joined sentence held, each still said once
    for fact in ("the system's, from the whole write", "where 3.13 and 3.14 refuse the run first as naming the log",
                 "on 3.10 to 3.12 the two names compare as two files", "no input is overwritten",
                 "unless that `--out` made absolute, each `..` dropped with the name before it, is already the "
                 "input's resolved path"):
        assert check.count(fact) == 1, fact


def test_v1_1066s_code_and_tests_item_says_v1_1069():
    _, _, code = _items()
    assert code.count(" " + CODE + " From v1.1070 (row SAME4e, ") == 1  # from v1.1070 (row SAME4e), whose sentence follows
    for x in _items():
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_changelog_holds_v1_1069_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1069_and_the_status_line_leads_with_it until v1.1070 (row SAME4e),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1069_and_its_clause_comes_second_in_the_status_line until v1.1073 (row COUNT1),
    # whose clause made v1.1069's the line's last, and
    # test_the_changelog_holds_v1_1069_and_its_clause_ends_the_status_line until v1.1074 (row TAG1a),
    # whose clause pushed v1.1069's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-132] == LINE
    assert changelog[-133].startswith("- v1.1068 (2026-12-20): ")
    assert changelog[-131].startswith("- v1.1070 (2026-12-21): ")  # from v1.1070 (row SAME4e)
    assert sum(x.startswith("- v1.1069 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1069, " not in status and "(row SAME4d)" not in status  # from v1.1074 (row TAG1a)
    assert "; v1.1068, " not in status and "(row SAME4c)" not in status  # from v1.1073 (row COUNT1)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1064, " not in status and "(row NUM1b)" not in status
    assert "; v1.1065, " not in status and "(row SAME4)" not in status  # from v1.1070 (row SAME4e)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
