"""DESIGN 10 v1.1070 (row SAME4e, review iter-1045 nits 1 to 3): v1.1066's lead sentence says every other file of
its probe was good for its flag but one, the `consensus-labels --out` run given the calls log as its grades file,
in parentheses before the verb, and its check item's rule sentence ends its `From v1.1068 (...)` tag with a colon,
as its stack sentence does, and says it holds for the same reason as the `pairs --log c20 --out c1199` example.
Docs and tests only: no function, message or output changes.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"

LEAD = ("So at 1652f0a2 `c1199` given as `pairs --log`, `--audits`, `--results` or `--out`, `consensus-labels --grades` "
        "or `--out`, or `calibrate --outcomes`, with every other file good for its flag but one (the "
        "`consensus-labels --out` run was given the calls log as its grades file), ended on 3.10.20, 3.11.15 and "
        "3.12.7 in that traceback, exit 1;")
WHY = ("`consensus-labels --out` is not in that list because the probe gave it the calls log as its grades file, "
       "which 3.13 and 3.14 refused for its first row")
EXAMPLE = ("`pairs --log c20 --out c1199` gets one line naming that `--out` too, but the system's, from the whole write, "
           "where 3.13 and 3.14 refuse the run first as naming the log: on 3.10 to 3.12 the two names compare as two "
           "files, and since no write can go through the chain no input is overwritten.")
RULE = ("From v1.1068 (row SAME4c, review iter-1042 nit 4): `pairs` given any `--out` that is an input once followed "
        "through such a chain gets, for the same reason, the same answer, one line naming that `--out`, the system's "
        "on 3.10 to 3.12 and the names line on 3.13 and 3.14, unless that `--out` made absolute, each `..` dropped "
        "with the name before it, is already the input's resolved path.")
SO = "So `--out D/d1199/../c0` beside `--log D/x/c0`"
CODE_1069 = ("From v1.1069 (row SAME4d, review iter-1044 nits 1 and 2) the lead sentence names the "
             "`consensus-labels --out` run's grades file as the one file of the probe that was not good")
CODE = ("From v1.1070 (row SAME4e, review iter-1045 nits 1 to 3) the lead sentence says every other file of the probe "
        "was good for its flag but one, the `consensus-labels --out` run given the calls log as its grades file, in "
        "parentheses before the verb, where v1.1069 called that file not good, and this check item's rule sentence "
        "ends its `From v1.1068 (...)` tag with a colon, as its stack sentence does, and says it holds for the same "
        "reason; tests/test_cli_link_chain_words_v1_1070.py pins both sentences and the CHANGELOG and Status lines.")
CLAUSE = ("v1.1070, docs and tests: DESIGN 10 v1.1066's lead says every other file of its probe was good for its flag "
          "but the calls log given as the `consensus-labels --out` run's grades file, and its check item's rule "
          "sentence ends its tag with a colon and says it holds for the same reason (row SAME4e)")
LINE = ("- v1.1070 (2026-12-21): docs and tests (10, row SAME4e). DESIGN 10 v1.1066's lead sentence says every other "
        "file of its probe was good for its flag but one, the calls log given as the `consensus-labels --out` run's "
        "grades file, in parentheses before the verb, and its check item's rule sentence ends its `From v1.1068 (...)` "
        "tag with a colon, as the stack sentence does, and says it holds for the same reason as the "
        "`pairs --log c20 --out c1199` example. No function, message or output changes.")


def _items():
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    [i] = [k for k, x in enumerate(lines) if x.startswith("- v1.1066 ")]
    assert lines[i + 1].startswith("  - v1.1066 check: ") and lines[i + 3].startswith("  - v1.1066 code and tests: ")
    return lines[i], lines[i + 1], lines[i + 3]


def test_v1_1066s_lead_says_every_other_file_was_good_for_its_flag_but_one():
    lead, _, _ = _items()
    assert lead.count(LEAD) == 1 and lead.count(WHY) == 1
    assert lead.index(LEAD) < lead.index(WHY)   # the named exception comes before the sentence that says why
    assert lead.count("its grades file), ended on 3.10.20") == 1   # the clause closes before the verb
    assert "the calls log, ended" not in lead and "run's grades file, the calls log," not in lead
    assert "not good" not in lead   # the calls log is a good log, given as the wrong file


def test_v1_1066s_check_item_tags_each_from_v1_1068_sentence_with_a_colon_and_gives_the_rule_its_reason():
    _, check, _ = _items()
    assert re.findall(r"From v1\.1068 \([^)]*\)(.)", check) == [":", ":"]   # the stack sentence, then the rule
    assert "review iter-1042 nit 4), `pairs`" not in check
    assert check.count(". " + EXAMPLE + " " + RULE + " " + SO) == 1   # each a sentence of its own, in this order
    assert check.count("for the same reason") == 1
    assert check.count("on 3.10 to 3.12 the two names compare as two files") == 1   # the reason, said once


def test_v1_1066s_code_and_tests_item_says_v1_1070():
    _, _, code = _items()
    assert code.endswith(" " + CODE)
    assert code.count(CODE_1069) == 1 and code.index(CODE_1069) < code.index(CODE)   # v1.1069's left as history
    for x in _items():
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_changelog_holds_v1_1070_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1070_and_the_status_line_leads_with_it until v1.1071 (row NUM2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1070_and_its_clause_comes_second_in_the_status_line until v1.1074 (row TAG1a),
    # whose clause made v1.1070's the line's last, and
    # test_the_changelog_holds_v1_1070_and_its_clause_ends_the_status_line until v1.1075 (row TAG1b),
    # whose clause pushed v1.1070's off
    """Named by DESIGN 10 v1.946's test-names rule, not for the clause's place now: `leads_with_it` while the
    clause leads, `comes_second` at every place after the first and before the last, `ends_the_status_line` at
    the last and `has_left_the_status_line` once it is pushed off, since the name changes only where the
    assertions change form, and at every place between they pin the clause between the one before it and the
    one after it the same way (row SAME4f, review iter-1046 nit 1)."""
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-131] == LINE
    assert changelog[-132].startswith("- v1.1069 (2026-12-21): ")
    assert changelog[-130].startswith("- v1.1071 (2026-12-21): ")  # from v1.1071 (row NUM2)
    assert sum(x.startswith("- v1.1070 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1070, " not in status and "(row SAME4e)" not in status  # from v1.1075 (row TAG1b)
    assert "; v1.1069, " not in status and "(row SAME4d)" not in status  # from v1.1074 (row TAG1a)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1065, " not in status and "(row SAME4)" not in status
    assert "; v1.1066, " not in status and "(row SAME4a)" not in status  # from v1.1071 (row NUM2)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
