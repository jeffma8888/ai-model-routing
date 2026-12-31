"""DESIGN 7 v1.1176 (row EST2, v1.1144's Not in this version item): `estimate_prompt_tokens` and the executor's own
count, `_count_prompt_tokens`, read a message, and a part of a list `content`, that is a mapping but no `dict` by
its content, as they read a `dict`, so `.call`, a ledger hold and a rate-limit reservation size a request of
`types.MappingProxyType` messages as its `dict` twin, where to v1.1175 such a message added 0 tokens and a request
of them had each model's window checked against the expected output alone.
"""

import inspect
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType as P

import pytest

from model_routing import (Budget, BudgetLedger, Completion, Executor, FakeProvider, Model, Monitor, RateLimiter,
                           Registry, Router, Stats, Task, estimate_prompt_tokens)
from model_routing import executor as executor_module

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
LEAD = ("- v1.1176 a mapping's content is counted (row EST2, DESIGN 7 v1.1144's Not in this version item, iter 1138; "
        "v1.507, v1.595, v1.792 and v1.1076): ")
CLAUSE = ("v1.1176, spec, code and tests: `estimate_prompt_tokens` and the executor's own count read a message or a "
          "text part that is a mapping but no `dict` by its content, as they read a `dict`, so `.call` sizes a "
          "`types.MappingProxyType` message as its `dict` twin and sends it to no model too small for it, where it "
          "counted such a message at 0 tokens (row EST2)")
LINE = ("- v1.1176 (2026-12-30): spec, code and tests (7, row EST2). `estimate_prompt_tokens` and the executor's own "
        "count read a message, and a text part of a list `content`, that is a mapping but no `dict` by its content, "
        "as they read a `dict`, so a `types.MappingProxyType` message is counted as its `dict` twin, where it added "
        "0 tokens, and `.call`, a ledger hold and a rate-limit reservation size such a request as the twin, so no "
        "model too small for it is sent it.")
TS = "2026-01-02T03:04:05Z"
LONG = "x" * 7600  # 1,900 tokens at the default 4.0: f/cheap's 2,000 window cannot hold it plus 200 expected output


class Plain(Mapping):
    """A mapping of the test's own, no `dict` and no `types.MappingProxyType`."""

    def __init__(self, **items):
        self._items = dict(items)

    def __getitem__(self, key):
        return self._items[key]

    def __iter__(self):
        return iter(self._items)

    def __len__(self):
        return len(self._items)


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


# --- the estimate -----------------------------------------------------------------------------------------------

TEXT = "hello world"  # 11 characters, 3 tokens at the default 4.0
TWIN = [{"role": "user", "content": TEXT}]
PART = {"type": "text", "text": TEXT}
COUNTED = {
    "proxy message": [P({"role": "user", "content": TEXT})],
    "plain message": [Plain(role="user", content=TEXT)],
    "dict message, proxy part": [{"role": "user", "content": [P(PART)]}],
    "proxy message, dict part": [P({"role": "user", "content": [PART]})],
    "proxy message, proxy part": [P({"role": "user", "content": [P(PART)]})],
    "proxy message, plain part": [P({"role": "user", "content": [Plain(**PART)]})],
}


@pytest.mark.parametrize("name", list(COUNTED))
def test_a_mapping_that_is_no_dict_is_counted_as_its_dict_twin(name):
    messages = COUNTED[name]
    assert estimate_prompt_tokens(messages) == 3 == executor_module._count_prompt_tokens(messages)
    assert estimate_prompt_tokens(messages, chars_per_token=1) == 11 == executor_module._count_prompt_tokens(messages, 1)
    assert estimate_prompt_tokens(messages) == estimate_prompt_tokens(TWIN)


def test_characters_are_summed_over_proxy_and_dict_messages_before_the_one_ceiling():
    two = [P({"content": "ab"}), {"content": "cd"}]  # 4 characters, 1 token, where each alone would round up to 1
    assert estimate_prompt_tokens(two) == 1 == executor_module._count_prompt_tokens(two)
    three = [P({"content": "ab"}), {"content": [P({"type": "text", "text": "cde"})]}]
    assert estimate_prompt_tokens(three) == 2 and estimate_prompt_tokens(three, chars_per_token=1) == 5


STILL_0 = {
    "tuple content": [P({"role": "user", "content": (PART,)})],
    "no text part": [P({"role": "user", "content": [P({"type": "image_url", "text": TEXT})]})],
    "str part": [P({"role": "user", "content": [TEXT]})],
    "text that is no str": [P({"role": "user", "content": [P({"type": "text", "text": 11})]})],
    "no content": [P({"role": "user"})],
    "None content": [P({"role": "user", "content": None})],
    "number content": [P({"content": 42})],
}


@pytest.mark.parametrize("name", list(STILL_0))
def test_what_a_dict_adds_0_for_still_adds_0_in_a_proxy(name):
    messages = STILL_0[name]
    assert estimate_prompt_tokens(messages) == 0 == executor_module._count_prompt_tokens(messages)
    twin = [dict(m) for m in messages]
    assert estimate_prompt_tokens(twin) == 0


# --- the executor's sizes ---------------------------------------------------------------------------------------

def _router():
    registry = Registry([Model(id="f/cheap", family="small", price_in=1.0, price_out=2.0, context_window=2000),
                         Model(id="f/mid", family="medium", price_in=3.0, price_out=6.0, context_window=8000),
                         Model(id="f/best", family="large", price_in=10.0, price_out=20.0, context_window=8000)])
    task = Task(name="judge", bar=0.7, min_samples=10, expected_input_tokens=1000, expected_output_tokens=200)
    stats = Stats()
    for model, successes in [("f/cheap", 90), ("f/mid", 95), ("f/best", 100)]:
        stats.add("judge", model, successes, 100)
    return Router(registry, {"judge": task}, stats)


def _ok(messages):
    return Completion("ok", 10, 2)


def _executor(**kwargs):
    monitor = Monitor()
    ex = Executor(_router(), FakeProvider({"f/cheap": _ok, "f/mid": _ok, "f/best": _ok}), monitor=monitor,
                  clock=lambda: 0.0, now=lambda: TS, id_factory=lambda: "id0", **kwargs)
    return ex, monitor


LONG_TWIN = {"role": "user", "content": LONG}
LONG_KINDS = {"proxy message": P(LONG_TWIN), "plain message": Plain(**LONG_TWIN),
              "proxy part": {"role": "user", "content": [P({"type": "text", "text": LONG})]}}
KINDS = pytest.mark.parametrize("kind", list(LONG_KINDS))


@KINDS
def test_call_sends_such_a_message_where_its_dict_twin_goes_not_to_a_model_too_small_for_it(kind):
    ex, monitor = _executor()
    result = ex.call("judge", [LONG_KINDS[kind]])
    twin, twin_monitor = _executor()
    twin_result = twin.call("judge", [LONG_TWIN])
    assert [m for m, _ in ex.provider.calls] == ["f/mid"] == [m for m, _ in twin.provider.calls]  # f/cheap to v1.1175
    assert result.model == twin_result.model == "f/mid"
    [record] = monitor.records
    assert record["prompt_tokens"] == 1900 and record["prompt_tokens_estimated"] is True  # 0 to v1.1175
    assert monitor.records == twin_monitor.records


@KINDS
def test_a_request_no_model_holds_is_refused_as_its_dict_twin_with_no_provider_call_or_record(kind):
    huge = "x" * 40000  # 10,000 tokens: no 8,000 window holds it
    message = {"proxy message": P({"role": "user", "content": huge}),
               "plain message": Plain(role="user", content=huge),
               "proxy part": {"role": "user", "content": [P({"type": "text", "text": huge})]}}[kind]
    ex, monitor = _executor()
    with pytest.raises(Exception) as raised:
        ex.call("judge", [message])
    twin, _ = _executor()
    with pytest.raises(Exception) as twin_raised:
        twin.call("judge", [{"role": "user", "content": huge}])
    assert type(raised.value) is type(twin_raised.value) and str(raised.value) == str(twin_raised.value)
    assert (ex.provider.calls, monitor.records) == ([], [])


@KINDS
def test_a_ledger_holds_such_a_message_as_its_dict_twin(kind):
    def held(message):
        holds = []

        class Ledger(BudgetLedger):
            def reserve(self, task, tags, estimate_usd, *args, **kw):
                holds.append(estimate_usd)
                return super().reserve(task, tags, estimate_usd, *args, **kw)
        ex, _ = _executor(ledger=Ledger([Budget("d", 100.0, "downgrade")]))
        return ex.call("judge", [message]).model, holds
    assert held(LONG_KINDS[kind]) == held(LONG_TWIN)
    model, [hold] = held(LONG_KINDS[kind])
    assert model == "f/mid" and hold == pytest.approx((1900 * 3.0 + 200 * 6.0) / 1e6)  # 0.0004 on f/cheap to v1.1175


@KINDS
def test_a_rate_limiter_reserves_such_a_message_as_its_dict_twin(kind):
    def reserved(message):
        seen = []

        class Limiter(RateLimiter):
            def reserve(self, model, tokens, *, batch=False):
                seen.append((model, tokens))
                return super().reserve(model, tokens, batch=batch)
        limits = {m: {"tpm_limit": 10**6} for m in ("f/cheap", "f/mid", "f/best")}
        ex, _ = _executor(rate_limiter=Limiter(limits, clock=lambda: 0.0))
        ex.call("judge", [message])
        return seen
    assert reserved(LONG_KINDS[kind]) == reserved(LONG_TWIN) == [("f/mid", 2100)]  # ("f/cheap", 200) to v1.1175


def test_a_message_whose_get_raises_raises_out_of_call_with_no_provider_call_or_record():
    class Broken(Plain):
        def __getitem__(self, key):
            raise RuntimeError("no reads")
    ex, monitor = _executor()
    with pytest.raises(RuntimeError, match="^no reads$"):
        ex.call("judge", [Broken(role="user", content=TEXT)])
    assert (ex.provider.calls, monitor.records) == ([], [])


def test_a_message_given_prompt_tokens_is_not_counted():
    class Broken(Plain):
        def __getitem__(self, key):
            raise RuntimeError("no reads")
    ex, monitor = _executor()
    ex.call("judge", [Broken(role="user", content=TEXT)], prompt_tokens=5)
    assert [m for m, _ in ex.provider.calls] == ["f/cheap"]
    assert (monitor.records[0]["prompt_tokens"], monitor.records[0]["prompt_tokens_estimated"]) == (5, False)


# --- the code and the docstrings --------------------------------------------------------------------------------

def test_the_count_tests_a_mapping_where_it_tested_a_dict():
    source = inspect.getsource(executor_module._count_prompt_tokens)
    assert source.count("isinstance(message, Mapping)") == 1 and source.count("isinstance(part, Mapping)") == 1
    assert "dict)" not in source
    assert "(v1.1176)" in executor_module._count_prompt_tokens.__doc__


def test_the_estimate_docstring_says_a_mapping_is_counted_as_a_dict():
    doc = " ".join(estimate_prompt_tokens.__doc__.split())
    assert ("Counts every message's string ``content`` and the ``text`` of each ``{\"type\": \"text\"}`` part of a "
            "list ``content``, a message or a part being any mapping, a ``dict`` or not (DESIGN 7 v1.1176); any "
            "other part or content adds 0 (DESIGN 7 v1.507).") in doc
    assert "or mapping adds 0" not in doc


# --- the spec ---------------------------------------------------------------------------------------------------

def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_follows_v1_1144s_and_comes_before_v1_511():
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Code and tests (tests/test_estimate_messages_v1_1144.py): ")
    assert lines[end].startswith("- v1.511 slices (row STRAT1): ")
    head = max(i for i in range(at) if lines[i].startswith("## "))
    assert lines[head] == "## 7. Execution with fallback (`executor.py`)"
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Where it counts", "  - Changed", "  - Unchanged", "  - No major version",
        "  - Restated in place", "  - Code", "  - Tests (tests/test_estimate_mappings_v1_1176.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_what_the_probe_and_the_tests_show():
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    for named in ("At 1d808caf ", "returned 0 where its `dict` twin returned 10", "7,600 characters, 1,900 tokens",
                  "was sent to `f/cheap`, its record's `prompt_tokens` 0, where its `dict` twin went to `f/mid` "
                  "with `prompt_tokens` 1900", "its hold was 0.0004 where the twin's was 0.0069",
                  "its reservation was 200 tokens on `f/cheap` where the twin's was 2,100 on `f/mid`",
                  "its `content` by the mapping's `get`", "A `content` of another type, a tuple included",
                  "a request that no model holds is refused as its `dict` twin is, with the same error and words",
                  "now raises that error out of the count, so out of `.call` before its `select`",
                  "`isinstance(..., Mapping)` where it tested `dict`"):
        assert text.count(named) == 1, named
    assert estimate_prompt_tokens([P({"role": "user", "content": "x" * 40})]) == 10
    assert estimate_prompt_tokens([{"role": "user", "content": "x" * 40}]) == 10


def test_each_restated_item_holds_its_v1_1176_mark_once():
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count("; restated at v1.1176, row EST2") == 5  # the Restated in place item quotes it once more
    assert text.count("restated at v1.1176, row EST2") == 6
    for words in (
            "each part of a list `content` that is a dict (from v1.1176 any mapping, a `dict` or not, v1.1176; "
            "restated at v1.1176, row EST2) whose `type` is `\"text\"`",
            "and a mapping that is no `dict` still adds 0, v1.1144; restated at v1.1144, row EST1; from v1.1176 such "
            "a mapping is counted as a `dict` is, v1.1176; restated at v1.1176, row EST2)",
            "and an empty iterable gives 0 (from v1.1176 a mapping that is no `dict`, as a message or as a part of a "
            "list `content`, is counted as a `dict` is, and the rest still adds 0, v1.1176; restated at v1.1176, "
            "row EST2).",
            "which would change `.call`'s estimate (row EST2; from v1.1176 it is counted so, v1.1176; restated at "
            "v1.1176, row EST2);",
            "; from v1.1176 v1.507's estimate counts a mapping that is no `dict` by its content, as it counts a "
            "`dict`, v1.1176; restated at v1.1176, row EST2)."):
        assert text.count(words) == 1, words[:60]


def test_the_changelog_ends_with_v1_1176_and_the_status_line_leads_with_it():
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-1] == LINE
    assert line[-2].startswith("- v1.1175 (2026-12-30): ")
    assert sum(x.startswith("- v1.1176 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1176, 2026-12-30 (" + CLAUSE + "; v1.1175, spec, code and tests: ")
    assert status.endswith("(row DELOVF2)" + END) and "(row PROCOVF1)" not in status and "; v1.1171, " not in status
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
