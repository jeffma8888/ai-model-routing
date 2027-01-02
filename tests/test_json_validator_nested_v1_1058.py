"""DESIGN 7 v1.1058 (row JSON4; 4.8 v1.1056): the validator `json_validator` returns gives False on a model output
nested deeper than Python's decoder reads, where to v1.1057 it caught `TypeError` and `ValueError` alone around
`json.loads(text)` and let the decoder's `RecursionError` out, so `Executor.call` let it out in place of an `invalid`
attempt and the next model. The depth at which the decoder gives up differs by Python version, by the build and by the
stack in use, so no test pins it: each text nests 1,000,000 deep, and each test first checks that the running decoder
refuses it, as tests/test_json_nested_depth_v1_1057.py does. Committed ahead of the code (v1.1058 red commit).
"""

import ast
import itertools
import json

import pytest

import model_routing
from model_routing import Completion, Executor, FakeProvider, Monitor, json_validator
from test_json_nested_v1_1056 import ARRAY, CHANGELOG, DEPTH, DESIGN, END, NO_DASH, OBJECT, section

EXECUTOR = DESIGN.parent / "model_routing" / "executor.py"
DEEP = {"array": ARRAY, "object": OBJECT, "object-with-k": '{"k": ' + OBJECT + "}"}
NEAR = 100  # a depth every version CI runs reads, its recursion limit 1000 on 3.10 and 3.11 included
HEAD7 = '  - v1.1058 a model output nested deeper than the decoder reads (row JSON4; 4.8 v1.1056): to v1.1057 the validator `json_validator` returns caught `TypeError` and `ValueError` alone around `json.loads(text)`, so on a text nested deeper than Python\'s decoder reads it let the decoder\'s `RecursionError` out, and `.call`, which runs the validator once the provider returns (step 2), let it out in place of an `invalid` attempt and the next model. On a text of 100,000 `[` and then 100,000 `]` the validator raised `RecursionError: maximum recursion depth exceeded while decoding a JSON array from a unicode string` on Python 3.10.20 and `RecursionError: Stack overflow (used 8144 kB) while decoding a JSON array from a unicode string` on 3.14.4, whose kB figure is the stack the probe\'s own thread had in use, so another thread, stack size or platform may give another, while it gave True on `{"k": 1}` and False on `{k` (restated at v1.1059, row JSON4a, review iter-1033 nit 2, where it gave that message as what 3.14.4 says, with no word on its figure).'  # restated at v1.1059 (row JSON4a)
BEFORE7 = '- Helper `json_validator(*required_keys) -> Callable[[str], bool]`: True when the text parses as a JSON object containing every key'
AFTER7 = '- v1.11: `.call_delegated(decision, messages, tags=None, validate=None) -> CallResult` '
R1056_OLD = "  - Stated limits: a model's output that 7's `json_validator` parses is no file and is read as at v1.1055, so one nested too deep still lets a `RecursionError` out of the validator (row JSON4); a provider's response body nested too deep is already a `ProviderError`, `unparseable response`, since 6 reads it under `except Exception`."
R1056_ADD = ' From v1.1058 the validator returns False on such an output, as on any text that is no JSON, by 7 v1.1058 (restated at v1.1058, row JSON4).'
MARK = '(restated at v1.1058, row JSON4)'
DOC = "A text nested deeper than Python's decoder reads gives False, as a text that is no JSON does (DESIGN 7 v1.1058)."
CLAUSE = "v1.1058, spec, code and tests: the validator `json_validator` returns gives False on a model output nested deeper than Python's decoder reads, where v1.1057 let the decoder's `RecursionError` out of `Executor.call` (row JSON4)"
LINE = "- v1.1058 (2026-12-20): spec, code and tests (7, 4.8, row JSON4). The validator `json_validator` returns gives False on a model output nested deeper than Python's decoder reads, an array or an object, as on any text that is no JSON, so `Executor.call` records an `invalid` attempt and tries the next model, where v1.1057 let the decoder's `RecursionError` out of the call. Every other message and output is v1.1057's."
ITEMS7 = [
    '    - Read: from v1.1058 the validator reads a `RecursionError` of its `json.loads` as a text that is no JSON and returns False, a nested array or a nested object alike, with its keys or without, so every executor entry that takes `validate`, `.call`, `.call_pair`, `.call_delegated` and `.call_workflow`, records the attempt as `invalid`, `validation failed`, as for any output that is no JSON, and `.call` tries the next model (restated at v1.1059, row JSON4a, review iter-1033 nit 1, where it named `.call` alone).',  # restated at v1.1059 (row JSON4a)
    "    - Why: a model's output is text no writer of this repo controls, so an output too deep to parse fails the check, as a cut or garbled one does, and is no bug of the caller's; the validator returns a bool, so it has no message in which to name the depth.",
    "    - Stated limits: the depth the decoder reads differs by Python version, by the build and by the stack in use at the call (4.8 v1.1056's why no stated depth), so an output one version refuses may parse and pass on another, and the validator checks no depth of its own; a text the decoder reads validates as at v1.1057, and `model_routing.__all__` keeps its 93 names. A text the decoder would read also gives False when the stack in use at the call leaves the decoder no room, as when the validator runs a few frames under the recursion limit, where v1.1057 let that `RecursionError` out too, and the validator does not tell that False from one for a text too deep, both being the decoder's `RecursionError` (restated at v1.1059, row JSON4a, review iter-1033 should-fix 1, where it said only that a text the decoder reads validates as at v1.1057).",  # restated at v1.1059 (row JSON4a)
    "    - Restated in place: 4.8 v1.1056's Stated limits gains a last sentence saying what v1.1058 changes, marked restated at v1.1058, row JSON4. Its other words keep their bytes.",
    "    - Code: the validator's one handler (model_routing/executor.py) is `except (TypeError, ValueError, RecursionError): return False`, and the factory's docstring gains a v1.1058 sentence; no other function changes.",
    "    - Tests (tests/test_json_validator_nested_v1_1058.py): the validator, with no key and with one, on an array, an object and an object holding the key, each nested 1,000,000 deep, a depth each test first checks the running decoder refuses; `.call` whose primary gives such an output, an `invalid` attempt and then the fallback's text; texts the decoder reads, as at v1.1057; the handler by its syntax tree and the docstring; the restated sentence and its mark; and the spec, CHANGELOG and Status lines.",
]


# --- the validator --------------------------------------------------------------------------------------------------

def test_the_texts_nest_one_million_deep():
    assert DEPTH == 1_000_000
    assert DEEP["object-with-k"] == '{"k": ' + '{"a": ' * DEPTH + "1" + "}" * (DEPTH + 1)


@pytest.mark.parametrize("keys", [(), ("k",)], ids=["no-key", "key-k"])
@pytest.mark.parametrize("shape", sorted(DEEP))
def test_the_validator_gives_false_on_a_text_nested_too_deep(shape, keys):
    text = DEEP[shape]
    with pytest.raises(RecursionError):  # the premise: the running decoder refuses this depth
        json.loads(text)
    assert json_validator(*keys)(text) is False


@pytest.mark.parametrize("text, keys, expected", [
    ('{"k": 1}', ("k",), True), ("{k", ("k",), False), ("[1]", (), False), ('{"a": 1}', ("k",), False),
    ('{"k": ' + '{"a": ' * NEAR + "1" + "}" * (NEAR + 1), ("k",), True),
    ("[" * NEAR + "]" * NEAR, (), False),
    ('{"a": ' * NEAR + "1" + "}" * NEAR, (), True),
    ('{"a": ' * NEAR + "1" + "}" * NEAR, ("k",), False),
], ids=["k", "cut", "array", "no-k", "near-k", "near-array", "near-object", "near-object-no-k"])
def test_a_text_the_decoder_reads_validates_as_at_v1_1057(text, keys, expected):
    if text != "{k":
        json.loads(text)  # the premise: the decoder reads each text but `{k`, which is no JSON
    assert json_validator(*keys)(text) is expected


@pytest.mark.parametrize("shape", sorted(DEEP))
def test_call_records_an_invalid_attempt_and_tries_the_next_model(router, shape):
    with pytest.raises(RecursionError):
        json.loads(DEEP[shape])
    provider = FakeProvider({"fiction/cheap": lambda _: Completion(DEEP[shape], 70, 11),
                             "fiction/mid": lambda _: Completion('{"k": true}', 90, 12)})
    monitor = Monitor()
    ticks = itertools.count()
    executor = Executor(router, provider, monitor=monitor, clock=lambda: next(ticks) * 0.125,
                        now=lambda: "2026-01-02T03:04:05Z", id_factory=lambda: "fixed-call")
    result = executor.call("judge", [], validate=json_validator("k"))
    first, last = result.attempts
    assert (first.model, first.outcome, first.error, first.input_tokens, first.output_tokens) == (
        "fiction/cheap", "invalid", "validation failed", 70, 11)
    assert (last.model, last.outcome, last.error) == ("fiction/mid", "ok", None)
    assert (result.model, result.text) == ("fiction/mid", '{"k": true}')
    assert [(r["model"], r["outcome"], r["final"]) for r in monitor.records] == [
        ("fiction/cheap", "invalid", False), ("fiction/mid", "ok", True)]


def test_the_validator_has_one_handler_for_the_three_types():
    tree = ast.parse(EXECUTOR.read_text(encoding="utf-8"))
    [factory] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "json_validator"]
    [validate] = [n for n in factory.body if isinstance(n, ast.FunctionDef)]
    [handle] = [n for n in validate.body if isinstance(n, ast.Try)]
    assert [ast.unparse(x) for x in handle.body] == ["value = json.loads(text)"]
    assert [ast.unparse(h.type) for h in handle.handlers] == ["(TypeError, ValueError, RecursionError)"]
    assert [ast.unparse(x) for x in handle.handlers[0].body] == ["return False"]
    assert handle.orelse == [] and handle.finalbody == []
    assert " ".join(json_validator.__doc__.split()).count(DOC) == 1


def test_the_package_keeps_its_names():
    assert "json_validator" in model_routing.__all__ and len(model_routing.__all__) == 93


# --- the spec, CHANGELOG and Status lines -------------------------------------------------------------------------

def test_design_7_holds_the_v1_1058_bullet_under_the_helper_line():
    lines = section("## 7. Execution with fallback", "## 8. Monitoring").rstrip("\n").split("\n")
    [at] = [i for i, x in enumerate(lines) if x == HEAD7]
    assert lines[at - 1] == BEFORE7  # the helper line, its words kept
    assert lines[at + 1:at + 1 + len(ITEMS7)] == ITEMS7
    # v1.11's bullet (AFTER7) followed the block until v1.1092 (row JSONV1), whose block now follows it
    assert lines[at + 1 + len(ITEMS7)].startswith("  - v1.1092 ")  # from v1.1092 (row JSONV1)
    assert any(x.startswith(AFTER7) for x in lines[at + 1 + len(ITEMS7):])
    for x in [HEAD7] + ITEMS7:
        assert x.isascii() and not any(d in x for d in NO_DASH) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_v1_1056s_stated_limits_gains_the_restated_sentence():
    design = DESIGN.read_text(encoding="utf-8")
    assert design.count(MARK) == 1 and design.count(R1056_OLD + R1056_ADD + "\n") == 1
    assert section("\n### 4.8 ", "\n## 5. Routing").count(R1056_OLD + R1056_ADD) == 1
    assert R1056_ADD.isascii() and not any(d in R1056_ADD for d in NO_DASH)


def test_the_changelog_holds_v1_1058_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1058_and_the_status_line_leads_with_it until v1.1059 (row JSON4a),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1058_and_its_clause_comes_second_in_the_status_line until v1.1062 (row NUM1),
    # whose clause made v1.1058's the line's last, and
    # test_the_changelog_holds_v1_1058_and_its_clause_ends_the_status_line until v1.1063 (row NUM1a),
    # whose clause pushed v1.1058's off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert changelog[-143] == LINE
    assert changelog[-144].startswith("- v1.1057 (2026-12-20): ")
    assert changelog[-142].startswith("- v1.1059 (2026-12-20): ")  # from v1.1059 (row JSON4a)
    assert sum(x.startswith("- v1.1058 ") for x in changelog) == 1
    assert LINE.isascii() and not any(d in LINE for d in NO_DASH) and len(LINE.encode("utf-8")) <= 600
    assert " bytes" not in LINE  # a CHANGELOG line holds no byte count (15 v1.361)
    status = DESIGN.read_text(encoding="utf-8").split("\n")[2]
    assert status.startswith("Status: v1.1200, 2027-01-02 (v1.1200, ")  # the newest version leads (each version moves this pin)
    assert CLAUSE not in status and "; v1.1058, " not in status and "(row JSON4)" not in status  # from v1.1063 (row NUM1a)
    assert "; v1.1057, " not in status and "(row CI43)" not in status  # from v1.1062 (row NUM1)
    assert status.endswith(" (row WFSTEP1)" + END)  # from v1.1200 (row STATSKEY1)
    assert "; v1.1053, " not in status and "(row ARGS5b)" not in status
    assert "; v1.1054, " not in status and "(row ARGS6b)" not in status  # from v1.1059 (row JSON4a)
    assert status.count("; v1.") == 4 and status.isascii() and len(status.encode("utf-8")) <= 6000
