"""DESIGN 7 v1.1058, restated at v1.1059 (row JSON4a, review iter-1033 should-fix 1 and nits 1 and 2): the validator
`json_validator` returns reads any `RecursionError` of its `json.loads` as False, so a text the decoder would read also
gives False when the stack in use at the call leaves the decoder no room, and the validator does not tell that False
from one for a text too deep; every executor entry that takes `validate` runs it; and the 3.14.4 message's kB figure is
the stack the probe's own thread had in use. No depth or frame count is pinned, since the room the decoder needs differs
by Python version and build: the first test raises the decoder's `RecursionError` by a stand-in `json.loads`. Docs and
tests: no function, message or output changes.
"""

import inspect
import re
import types
from pathlib import Path

import model_routing
from model_routing import Executor, json_validator
from model_routing import executor as executor_module

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
NO_DASH = ("\u2013", "\u2014")
END = "; earlier versions are in CHANGELOG.md)"
HEAD = "  - v1.1058 a model output nested deeper than the decoder reads (row JSON4; 4.8 v1.1056): "
HEAD_OLD = 'and `RecursionError: Stack overflow (used 8144 kB) while decoding a JSON array from a unicode string` on 3.14.4, while it gave True on `{"k": 1}` and False on `{k`.'
HEAD_NEW = 'and `RecursionError: Stack overflow (used 8144 kB) while decoding a JSON array from a unicode string` on 3.14.4, whose kB figure is the stack the probe\'s own thread had in use, so another thread, stack size or platform may give another, while it gave True on `{"k": 1}` and False on `{k` (restated at v1.1059, row JSON4a, review iter-1033 nit 2, where it gave that message as what 3.14.4 says, with no word on its figure).'
READ_OLD = 'so `.call` records the attempt as `invalid`, `validation failed`, and tries the next model, as for any output that is no JSON.'
READ_NEW = 'so every executor entry that takes `validate`, `.call`, `.call_pair`, `.call_delegated` and `.call_workflow`, records the attempt as `invalid`, `validation failed`, as for any output that is no JSON, and `.call` tries the next model (restated at v1.1059, row JSON4a, review iter-1033 nit 1, where it named `.call` alone).'
LIMITS_OLD = 'a text the decoder reads validates as at v1.1057, and `model_routing.__all__` keeps its 93 names.'
LIMITS_NEW = "a text the decoder reads validates as at v1.1057, and `model_routing.__all__` keeps its 93 names. A text the decoder would read also gives False when the stack in use at the call leaves the decoder no room, as when the validator runs a few frames under the recursion limit, where v1.1057 let that `RecursionError` out too, and the validator does not tell that False from one for a text too deep, both being the decoder's `RecursionError` (restated at v1.1059, row JSON4a, review iter-1033 should-fix 1, where it said only that a text the decoder reads validates as at v1.1057)."
MARK = '(restated at v1.1059, row JSON4a, '
CLAUSE = "v1.1059, docs and tests: DESIGN 7 v1.1058 says a text the decoder would read also gives False when the stack in use at the call leaves the decoder no room, names every executor entry that takes `validate` and gives 3.14.4's kB figure as the probe thread's (row JSON4a)"
LINE = "- v1.1059 (2026-12-20): docs and tests (7, row JSON4a). DESIGN 7 v1.1058's Stated limits says a text the decoder would read also gives False when the stack in use at the call leaves the decoder no room, which the validator does not tell from a text too deep; its Read item names every executor entry that takes `validate`; its 3.14.4 message's kB figure is the probe thread's. No function, message or output changes."


def _bullet():
    """DESIGN 7 v1.1058's head line and its six items."""
    design = DESIGN.read_text(encoding="utf-8")
    lines = design[design.index("## 7. Execution with fallback"):design.index("## 8. Monitoring")].split("\n")
    [at] = [i for i, x in enumerate(lines) if x.startswith(HEAD)]
    return lines[at:at + 7]


# --- what the restated words say, by the code -----------------------------------------------------------------

def test_a_recursion_error_of_the_decoder_gives_false_whatever_its_cause(monkeypatch):
    def loads(text):
        raise RecursionError("maximum recursion depth exceeded while decoding a JSON object from a unicode string")
    monkeypatch.setattr(executor_module, "json", types.SimpleNamespace(loads=loads))
    assert json_validator("k")('{"k": 1}') is False  # a text the decoder would read, as for a text too deep
    assert json_validator()("{}") is False


def test_a_text_the_decoder_reads_validates_as_at_v1_1057():
    assert json_validator("k")('{"k": 1}') is True
    assert json_validator()("{}") is True
    assert json_validator("k")("{k") is False and json_validator("k")("[1]") is False


def test_the_entries_that_take_validate_are_the_four_the_read_item_names():
    entries = sorted(name for name, f in inspect.getmembers(Executor, inspect.isfunction)
                     if not name.startswith("_") and "validate" in inspect.signature(f).parameters)
    assert entries == ["call", "call_delegated", "call_pair", "call_workflow"]
    named = "takes `validate`, `.call`, `.call_pair`, `.call_delegated` and `.call_workflow`, records "
    assert READ_NEW.count(named) == 1 and all("`." + name + "`" in named for name in entries)


def test_the_package_keeps_its_names():
    assert "json_validator" in model_routing.__all__ and len(model_routing.__all__) == 93


# --- the restated lines, the CHANGELOG and Status lines -------------------------------------------------------

def test_design_7_v1_1058s_head_read_and_stated_limits_are_restated_in_place():
    head, read, why, limits, restated, code, tests = _bullet()
    assert head.endswith(HEAD_NEW) and head.count(HEAD_NEW) == 1
    assert read.startswith("    - Read: from v1.1058 ") and read.endswith(READ_NEW)
    assert why.startswith("    - Why: ") and limits.startswith("    - Stated limits: ") and limits.endswith(LIMITS_NEW)
    assert restated.startswith("    - Restated in place: ") and code.startswith("    - Code: ")
    assert tests.startswith("    - Tests (tests/test_json_validator_nested_v1_1058.py): ")
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count(MARK) == 3
    for old in (HEAD_OLD, READ_OLD):
        assert old not in design
    assert design.count(LIMITS_OLD) == 1 and LIMITS_NEW.startswith(LIMITS_OLD + " ")  # its words kept, a sentence added
    for x in (head, read, limits):
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_added_sentences_pin_no_depth_and_no_frame_count():
    added = LIMITS_NEW[len(LIMITS_OLD):LIMITS_NEW.index(" (restated at v1.1059")]
    assert "a few frames" in added and not re.search(r"\d", re.sub(r"v1[.]\d+", "", added))  # no count, a version alone
    assert "8144 kB" in HEAD_NEW and "the probe's own thread" in HEAD_NEW


def test_the_changelog_holds_v1_1059_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1059_and_the_status_line_leads_with_it until v1.1060 (row JSON5),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1059_and_its_clause_comes_second_in_the_status_line until v1.1063 (row NUM1a),
    # whose clause made v1.1059's the line's last, and
    # test_the_changelog_holds_v1_1059_and_its_clause_ends_the_status_line until v1.1064 (row NUM1b),
    # whose clause pushed v1.1059's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-142] == LINE
    assert changelog[-143].startswith("- v1.1058 (2026-12-20): ")
    assert changelog[-141].startswith("- v1.1060 (2026-12-20): ")  # from v1.1060 (row JSON5)
    assert sum(x.startswith("- v1.1059 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1059, " not in status and "(row JSON4a)" not in status  # from v1.1064 (row NUM1b)
    assert "; v1.1058, " not in status and "(row JSON4)" not in status  # from v1.1063 (row NUM1a)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1054, " not in status and "(row ARGS6b)" not in status
    assert "; v1.1055, " not in status and "(row SAME2)" not in status  # from v1.1060 (row JSON5)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
