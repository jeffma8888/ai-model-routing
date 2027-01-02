"""DESIGN 4.8 and 8.2 v1.1057 (row CI43): v1.1056's items are restated in place. They said each test nests 100,000
deep, which every Python version CI runs refuses, but from 3.14 the decoder's check is the room left on the thread's
stack, not a count, and the 3.14.10 of CI's 3.14 job read an array and an object 100,000 deep, so
tests/test_json_nested_v1_1056.py failed there (`ci` run 50626115793 on 2918c00b) while 3.10 to 3.13 passed. Its texts
now nest 1,000,000 deep, and the tests below first check that the running decoder refuses an array and an object that
deep, so a host whose decoder reads that depth fails a test that names the depth. No function, message or output
changes.
"""

import json

import pytest

from test_json_nested_v1_1056 import ARRAY, CHANGELOG, DEPTH, DESIGN, END, NO_DASH, OBJECT, SHAPES, section

# the words of each item DESIGN restates at v1.1057, before and after
WHY_OLD = 'That depth differs by Python version and by the stack in use at the call: a tasks file whose `tasks` list holds one array 5,000 deep is refused as nested too deep on 3.10 and 3.11 and read on 3.12, 3.13 and 3.14, whose next check refuses it (`each task must be an object`), so no test pins that depth, and each test nests 100,000 deep, which every version CI runs refuses.'
WHY_NEW = "That depth differs by Python version, by the build and by the stack in use at the call: a tasks file whose `tasks` list holds one array 5,000 deep is refused as nested too deep on 3.10 and 3.11 and read on 3.12, 3.13 and 3.14, whose next check refuses it (`each task must be an object`), and from 3.14 the decoder's check is the room left on the thread's stack, not a count, so an array 100,000 deep, refused on the 3.14.4 v1.1056 was written on, is read on the 3.14.10 CI's 3.14 job ran at 2918c00b. So no test pins that depth, and each test nests 1,000,000 deep, which a test first checks the running decoder refuses, an array and an object (restated at v1.1057, row CI43, where it said each test nests 100,000 deep, which every version CI runs refuses)."
ORDER_N_OLD = 'with N an array nested 100,000 deep,'
ORDER_N_NEW = 'with N an array nested 1,000,000 deep,'
ORDER_OLD = 'while `[N, {"a": 1, "a": 2}]` and `[N, 1 2]` are refused as nested too deep.'
ORDER_NEW = 'while `[N, {"a": 1, "a": 2}]` and `[N, 1 2]` are refused as nested too deep, on a version whose decoder refuses N, as every version CI runs refuses an array 1,000,000 deep (restated at v1.1057, row CI43, where N was 100,000 deep, which CI\'s 3.14.10 reads).'
MSG48_OLD = "`select faithfulness_judge --tasks FILE` on the file above prints `error: FILE: not JSON: nested too deep`, and `select`'s `--registry` and `--policy` on it print that line too."
MSG48_NEW = "`select faithfulness_judge --tasks FILE` on the file above prints `error: FILE: not JSON: nested too deep` on a version whose decoder refuses that file, as 3.10.20 and 3.14.4 do, and `select`'s `--registry` and `--policy` on it print that line too (restated at v1.1057, row CI43, where it named no version, though CI's 3.14.10 reads the file and refuses it by the reader's next check)."
TESTS48_OLD = '  - Tests (tests/test_json_nested_v1_1056.py): each of the seven on an array and on an object nested 100,000 deep, '
TESTS48_NEW = '  - Tests (tests/test_json_nested_v1_1056.py): each of the seven on an array and on an object nested 1,000,000 deep, a depth tests/test_json_nested_depth_v1_1057.py checks the running decoder refuses (restated at v1.1057, row CI43, where they nested 100,000 deep), '
MSG82_OLD = '  - Messages: `report --log FILE` on the log above prints `error: FILE:457: invalid JSON: nested too deep` on one line, exit 2, nothing on stdout; with no line end after that line, `report` leaves it out, prints `warning: FILE:457: left out a last line with no line end that is no JSON, read as a write in progress: nested too deep` on stderr and on stdout the report it prints for the demo log, exit 0, as for any cut last line.'
MSG82_NEW = "  - Messages: on a version whose decoder refuses that line, as 3.10.20 and 3.14.4 do, `report --log FILE` on the log above prints `error: FILE:457: invalid JSON: nested too deep` on one line, exit 2, nothing on stdout; with no line end after that line, `report` leaves it out, prints `warning: FILE:457: left out a last line with no line end that is no JSON, read as a write in progress: nested too deep` on stderr and on stdout the report it prints for the demo log, exit 0, as for any cut last line (restated at v1.1057, row CI43, review iter-1032 should-fix 1, where it named no version, though CI's 3.14.10 reads the line, which the reader's next check then refuses as `FILE:457: expected a JSON object, got list`, exit 2, with a line end after it or not)."
TESTS82_OLD = '  - Tests (tests/test_json_nested_v1_1056.py): `load_records`, `load_logs`, `load_audits` and `load_outcomes` on an array and an object nested 100,000 deep as line 1 and after whole lines; '
TESTS82_NEW = '  - Tests (tests/test_json_nested_v1_1056.py): `load_records`, `load_logs`, `load_audits` and `load_outcomes` on an array and an object nested 1,000,000 deep as line 1 and after whole lines (restated at v1.1057, row CI43, where they nested 100,000 deep); '
MARK = '(restated at v1.1057, row CI43, '
CLAUSE = "v1.1057, docs and tests: DESIGN 4.8 and 8.2 v1.1056 no longer say every Python version CI runs refuses a text 100,000 deep, which CI's 3.14.10 reads, and the tests nest 1,000,000 deep, a depth a test checks the running decoder refuses (row CI43)"
LINE = "- v1.1057 (2026-12-20): docs and tests (4.8, 8.2, row CI43). DESIGN 4.8 and 8.2 v1.1056's items no longer say every Python version CI runs refuses a text 100,000 deep: from 3.14 the decoder's depth is the room on the thread's stack, and CI's 3.14.10 reads that depth, so the tests nest 1,000,000 deep and a test checks the running decoder refuses it. No function, message or output changes."
RESTATED = [("\n### 4.8 ", "\n## 5. Routing", [WHY_NEW, ORDER_N_NEW, ORDER_NEW, MSG48_NEW, TESTS48_NEW]),
            ("\n### 8.2 ", "\n### 8.3 ", [MSG82_NEW, TESTS82_NEW])]
OLDS = [WHY_OLD, ORDER_N_OLD, ORDER_OLD, MSG48_OLD, TESTS48_OLD, MSG82_OLD, TESTS82_OLD]


# --- the depth ----------------------------------------------------------------------------------------------------

def test_the_v1_1056_texts_nest_one_million_deep():
    assert DEPTH == 1_000_000
    assert ARRAY == "[" * DEPTH + "]" * DEPTH and OBJECT == '{"a": ' * DEPTH + "1" + "}" * DEPTH
    assert SHAPES == {"array": ARRAY, "object": OBJECT}


@pytest.mark.parametrize("shape", sorted(SHAPES))
def test_the_running_decoder_refuses_each_shape_that_deep(shape):
    # the premise of every v1.1056 test: on a host whose decoder reads this depth, this test fails first, by name
    with pytest.raises(RecursionError):
        json.loads(SHAPES[shape])


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

def test_each_restated_item_holds_its_new_words_once_in_its_section():
    design = DESIGN.read_text(encoding="utf-8")
    assert [old for old in OLDS if old in design] == []
    for start, stop, news in RESTATED:
        part = section(start, stop)
        assert [part.count(new) for new in news] == [1] * len(news)
        assert [design.count(new) for new in news] == [1] * len(news)
    assert design.count(MARK) == 6
    for x in OLDS + [new for _, _, news in RESTATED for new in news]:
        assert x.isascii() and not any(d in x for d in NO_DASH) and "``" not in x


def test_the_changelog_holds_v1_1057_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1057_and_the_status_line_leads_with_it until v1.1058 (row JSON4),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1057_and_its_clause_comes_second_in_the_status_line until v1.1061 (row SAME3),
    # whose clause made v1.1057's the line's last, and
    # test_the_changelog_holds_v1_1057_and_its_clause_ends_the_status_line until v1.1062 (row NUM1),
    # whose clause pushed v1.1057's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-144] == LINE
    assert changelog[-145].startswith("- v1.1056 (2026-12-20): ")
    assert changelog[-143].startswith("- v1.1058 (2026-12-20): ")  # from v1.1058 (row JSON4)
    assert sum(x.startswith("- v1.1057 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1057, " not in status and "(row CI43)" not in status  # from v1.1062 (row NUM1)
    assert "; v1.1056, " not in status and "(row JSON3)" not in status  # from v1.1061 (row SAME3)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1052, " not in status and "(row ARGS5a)" not in status
    assert "; v1.1053, " not in status and "(row ARGS5b)" not in status  # from v1.1058 (row JSON4)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
