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
from model_routing import AllModelsFailed, Procedure, ProcedureResult
import test_workflow_rate_limits as W
from test_call_messages_v1_1076 import Run
from test_delegated_rate_limits import _decision, _router as delegated_router
from test_estimate_restated_v1_1145 import MSG as PROC_MSG, PID, _router as procedure_router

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


# --- review iter-1175 must-fix 1: where a message whose `get` raises lands, per entry point -----------------------

class Raising(Plain):
    def __getitem__(self, key):
        raise RuntimeError("no reads")


RAISING = [Raising(role="user", content=TEXT)]


def _rows(monitor):
    return [(r["task"], r["model"], r["outcome"]) for r in monitor.records]


@pytest.mark.parametrize("step, ids, provider, rows", [
    ("extract", ["id"], [], []),
    ("check", ["id", "id"], ["f/small"], [("extract", "f/small", "ok")])])
def test_it_ends_a_workflow_at_the_step_whose_messages_hold_it(step, ids, provider, rows):
    run = Run("call_workflow")
    step_messages = dict(W.MESSAGES)
    step_messages[step] = RAISING
    with pytest.raises(RuntimeError, match="^no reads$"):
        run(step_messages=step_messages)
    assert [r for r in run.reads if r == "id"] == ids and [m for m, _ in run.provider.calls] == provider
    assert _rows(run.monitor) == rows


def test_call_given_no_prompt_tokens_raises_it_before_any_read_or_select():
    run = Run("call")
    with pytest.raises(RuntimeError, match="^no reads$"):
        run(RAISING)
    assert run.untouched()


@pytest.mark.parametrize("entry, kwargs, handed", [("call", {"prompt_tokens": 5}, "provider"),
                                                   ("call_pair", {}, "harness"), ("call_delegated", {}, "provider")])
def test_where_nothing_counts_the_messages_it_is_handed_on_as_at_v1_1175(entry, kwargs, handed):
    run = Run(entry)
    run(RAISING, **kwargs)
    calls = run.harness_calls if handed == "harness" else run.provider.calls
    assert calls and all(c[-1] is RAISING for c in calls)
    assert [r["outcome"] for r in run.monitor.records] == ["ok"] * len(run.monitor.records) != []


@pytest.mark.parametrize("kind", ["limiter", "ledger"])
def test_call_delegated_with_a_limiter_or_a_ledger_raises_it_after_its_id(kind):
    ids, monitor = [], Monitor()
    extra = ({"rate_limiter": RateLimiter({"f/a": {"rpm_limit": 100}, "f/b": {"rpm_limit": 100}}, clock=lambda: 0.0)}
             if kind == "limiter" else {"ledger": BudgetLedger([Budget("d", 100.0, "downgrade")])})
    provider = FakeProvider({"f/a": _ok, "f/b": _ok})
    ex = Executor(delegated_router(), provider, monitor=monitor, clock=lambda: 0.0, now=lambda: TS,
                  id_factory=lambda: ids.append("id") or f"id{len(ids)}", **extra)
    with pytest.raises(RuntimeError, match="^no reads$"):
        ex.call_delegated(_decision(ex), RAISING)
    assert (ids, provider.calls, monitor.records) == (["id"], [], [])


@pytest.mark.parametrize("kind", ["none", "limiter", "ledger"])
def test_a_procedure_handles_own_call_takes_it_into_fn_where_its_reservation_or_hold_counts_it(kind):
    into = []

    def fn(messages, call):
        try:
            return ProcedureResult(call(RAISING), tool_calls=0)
        except RuntimeError as error:
            into.append(str(error))
            raise
    proc = Procedure("p", "v1", fn, max_model_calls=1, max_tool_calls=0, model="f/a")
    extra = {"none": {}, "limiter": {"rate_limiter": RateLimiter({"f/a": {"rpm_limit": 100}}, clock=lambda: 0.0)},
             "ledger": {"ledger": BudgetLedger([Budget("d", 100.0, "downgrade")])}}[kind]
    monitor = Monitor()
    provider = FakeProvider({m: _ok for m in ("f/a", "f/b", "f/c")})
    ex = Executor(procedure_router(), provider, monitor=monitor, clock=lambda: 0.0, now=lambda: TS,
                  id_factory=lambda: "id0", **extra)
    run = lambda: ex.call("o", [PROC_MSG], procedures=[proc], pin_route=PID, pinned_by="test", allow_below_bar=True)
    if kind == "none":  # nothing counts the handle's messages: the provider is handed them
        assert run().model == PID and into == [] and provider.calls == [("f/a", RAISING)]
        return
    with pytest.raises(AllModelsFailed if kind == "limiter" else RuntimeError):
        run()
    assert into == ["no reads"] and provider.calls == []
    if kind == "limiter":  # fn let it through: the entry's error record
        assert [(r["model"], r["outcome"], r["error"]) for r in monitor.records] == [(PID, "error", "RuntimeError: no reads")]
    else:  # the hold's count, a bug: it leaves .call once fn has ended, with no record
        assert monitor.records == []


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
                  "now raises that error where the count reads it", "as v1.1081's `None` does",  # review iter-1175
                  "the message is still handed to the provider or harness as at v1.1175",  # must-fix 1
                  "`isinstance(..., Mapping)` where it tested `dict`"):
        assert text.count(named) == 1, named
    assert estimate_prompt_tokens([P({"role": "user", "content": "x" * 40})]) == 10
    assert estimate_prompt_tokens([{"role": "user", "content": "x" * 40}]) == 10


def test_each_restated_item_holds_its_v1_1176_mark_once():
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count("; restated at v1.1176, row EST2") == 5  # the Restated in place item quotes it once more
    # the 7th is the Changed item's own mark, from the review fix (review iter-1175 must-fix 1)
    assert text.count("restated at v1.1176, row EST2") == 7
    assert text.count("(restated at v1.1176, row EST2, review iter-1175 must-fix 1, where it named `.call` alone)") == 1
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


def test_the_changelog_holds_v1_1176_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1176_and_the_status_line_leads_with_it until v1.1177 (row OVF1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1176_and_its_clause_comes_second_in_the_status_line until v1.1180 (row SHOWN4),
    # whose clause made v1.1176's the line's last, and
    # test_the_changelog_holds_v1_1176_and_its_clause_ends_the_status_line until v1.1181 (row SHOWN11),
    # whose clause pushed v1.1176's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-29] == LINE
    assert line[-30].startswith("- v1.1175 (2026-12-30): ")
    assert line[-28].startswith("- v1.1177 (2026-12-30): ")  # from v1.1177 (row OVF1)
    assert line[-27].startswith("- v1.1178 (2026-12-30): ")  # from v1.1178 (row SHOWN2)
    assert line[-26].startswith("- v1.1179 (2026-12-31): ")  # from v1.1179 (row SHOWN3)
    assert line[-25].startswith("- v1.1180 (2026-12-31): ")  # from v1.1180 (row SHOWN4)
    assert line[-24].startswith("- v1.1181 (2026-12-31): ")  # from v1.1181 (row SHOWN11)
    assert line[-23].startswith("- v1.1182 (2026-12-31): ")  # from v1.1182 (row SHOWN12)
    assert line[-22].startswith("- v1.1183 (2026-12-31): ")  # from v1.1183 (row SHOWN13)
    assert line[-21].startswith("- v1.1184 (2026-12-31): ")  # from v1.1184 (row RW3)
    assert line[-20].startswith("- v1.1185 (2026-12-31): ")  # from v1.1185 (row COMPTOK1)
    assert line[-19].startswith("- v1.1186 (2026-12-31): ")  # from v1.1186 (row PAIRTOK1)
    assert line[-18].startswith("- v1.1187 (2026-12-31): ")  # from v1.1187 (row COMPTOK2)
    assert line[-17].startswith("- v1.1188 (2027-01-01): ")  # from v1.1188 (row PAIRTOK4)
    assert line[-16].startswith("- v1.1189 (2027-01-01): ")  # from v1.1189 (row PROV1)
    assert line[-15].startswith("- v1.1190 (2027-01-01): ")  # from v1.1190 (row IDX1)
    assert line[-14].startswith("- v1.1191 (2027-01-01): ")  # from v1.1191 (row IDX2)
    assert line[-13].startswith("- v1.1192 (2027-01-01): ")  # from v1.1192 (row IDX3)
    assert line[-12].startswith("- v1.1193 (2027-01-01): ")  # from v1.1193 (row REG2)
    assert line[-11].startswith("- v1.1194 (2027-01-01): ")  # from v1.1194 (row EXCL2)
    assert line[-10].startswith("- v1.1195 (2027-01-01): ")  # from v1.1195 (row RL1)
    assert line[-9].startswith("- v1.1196 (2027-01-01): ")  # from v1.1196 (row WFSTEP1)
    assert line[-8].startswith("- v1.1197 (2027-01-01): ")  # from v1.1197 (row PROMEX1)
    assert line[-7].startswith("- v1.1198 (2027-01-02): ")  # from v1.1198 (row PROMCOMB1)
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")  # from v1.1199 (row RL2)
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1176 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row OVF1); v1.1176, " not in status and CLAUSE not in status  # from v1.1181 (row SHOWN11), whose clause pushed v1.1176's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row PROCOVF1)" not in status and "; v1.1171, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1172, " not in status and "(row DELOVF2)" not in status  # from v1.1177 (row OVF1)
    assert "; v1.1173, " not in status and "(row DELOVF3)" not in status  # from v1.1178 (row SHOWN2)
    assert "; v1.1174, " not in status and "(row DELOVF4)" not in status  # from v1.1179 (row SHOWN3)
    assert "; v1.1175, " not in status and "(row PAIRC1)" not in status  # from v1.1180 (row SHOWN4)
    assert "; v1.1176, " not in status and "(row EST2)" not in status  # from v1.1181 (row SHOWN11)
    assert "; v1.1177, " not in status and "(row OVF1)" not in status  # from v1.1182 (row SHOWN12)
    assert "; v1.1178, " not in status and "(row SHOWN2)" not in status  # from v1.1183 (row SHOWN13)
    assert "; v1.1179, " not in status and "(row SHOWN3)" not in status  # from v1.1184 (row RW3)
    assert "; v1.1180, " not in status and "(row SHOWN4)" not in status  # from v1.1185 (row COMPTOK1)
    assert "; v1.1181, " not in status and "(row SHOWN11)" not in status  # from v1.1186 (row PAIRTOK1)
    assert "; v1.1182, " not in status and "(row SHOWN12)" not in status  # from v1.1187 (row COMPTOK2)
    assert "; v1.1183, " not in status and "(row SHOWN13)" not in status  # from v1.1188 (row PAIRTOK4)
    assert "; v1.1184, " not in status and "(row RW3)" not in status  # from v1.1189 (row PROV1)
    assert "; v1.1185, " not in status and "(row COMPTOK1)" not in status  # from v1.1190 (row IDX1)
    assert "; v1.1186, " not in status and "(row PAIRTOK1)" not in status  # from v1.1191 (row IDX2)
    assert "; v1.1187, " not in status and "(row COMPTOK2)" not in status  # from v1.1192 (row IDX3)
    assert "; v1.1188, " not in status and "(row PAIRTOK4)" not in status  # from v1.1193 (row REG2)
    assert "; v1.1189, " not in status and "(row PROV1)" not in status  # from v1.1194 (row EXCL2)
    assert "; v1.1190, " not in status and "(row IDX1)" not in status  # from v1.1195 (row RL1)
    assert "; v1.1191, " not in status and "(row IDX2)" not in status  # from v1.1196 (row WFSTEP1)
    assert "; v1.1192, " not in status and "(row IDX3)" not in status  # from v1.1197 (row PROMEX1)
    assert "; v1.1193, " not in status and "(row REG2)" not in status  # from v1.1198 (row PROMCOMB1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
