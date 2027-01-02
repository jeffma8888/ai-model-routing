"""DESIGN 7 v1.1185 (row COMPTOK1; 7 v1.937, 4.2 v1.1156 and v1.1160, 4.3 v1.1166): the executor refuses a provider
completion whose `input_tokens` or `output_tokens` is above `2**53`, naming the model and the key.

At v1.1184 the executor refused a count that is no `int` >= 0 or is too large for a float (v1.937), so a count a float
holds but above `2**53`, `2**53 + 1` or `2**60` say, was written to the attempt record as given and read by `report`.
From v1.1185 each key, checked whole in order, gets a third check after v1.937's two: above `2**53` (`_MAX_TOKENS`)
raises `provider completion of <model>: <key> must be at most 2**53, got <value>` before the attempt is recorded.
Committed ahead of the code (v1.1185 red commit): every test below that passes a count above `2**53` that a float
holds, or reads a docstring, fails on v1.1184.
"""

from pathlib import Path

import pytest

from model_routing import Cascade, Completion, Procedure, ProcedureResult
from model_routing import executor as executor_module
from test_executor_completion_counts import (HUGE, KEYS, SMALL, VAST, attempts, bad, executor, giving, one_model,
                                             passes, refused, too_large)
from test_record_keys import COUNTS, MESSAGES, MODELS, model, ok, outage, router

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
END = "; earlier versions are in CHANGELOG.md)"
CEILING = 2 ** 53
OVER = [2 ** 53 + 1, 2 ** 60, 2 ** 1023]
CLAUSE = ("v1.1185, spec, code and tests: the executor refuses a provider completion whose `input_tokens` or "
          "`output_tokens` is above `2**53`, naming the model and the key, before its attempt is recorded, as a "
          "task's counts and an outcome row's are (row COMPTOK1)")
LINE = ("- v1.1185 (2026-12-31): spec, code and tests (7, row COMPTOK1). The executor refuses a provider completion "
        "whose `input_tokens` or `output_tokens` is above `2**53` (`provider completion of <model>: <key> must be at "
        "most 2**53, got <value>`) before its attempt is recorded, as a task's counts and an outcome row's are; "
        "v1.937's messages and their order are unchanged.")


def over(model_id, key, value):
    return f"provider completion of {model_id!r}: {key} must be at most 2**53, got {value!r}"


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _no_dash(text):
    return text.isascii() and "\u2013" not in text and "\u2014" not in text


def _block(start):
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(start)]
    assert len(at) == 1, start
    end = at[0] + 1
    while lines[end].startswith("  - "):
        end += 1
    return at[0], lines[at[0]:end]


# --- the ceiling ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("key", KEYS)
def test_a_count_at_2_53_is_taken_and_written(key):
    ex, monitor, _ = executor(one_model(), {"x/small": bad(key, CEILING)})
    ex.call("t", MESSAGES)
    [rec] = monitor.records
    assert rec[key] == CEILING and type(rec[key]) is int and passes(monitor.records)


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("value", OVER, ids=["2**53+1", "2**60", "2**1023"])
def test_a_count_above_2_53_is_refused_with_no_record(key, value):
    ex, monitor, provider = executor(one_model(), {"x/small": bad(key, value)})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == over("x/small", key, value)
    assert type(caught.value) is ValueError and caught.value.__cause__ is None
    assert monitor.records == [] and [m for m, _ in provider.calls] == ["x/small"]


@pytest.mark.parametrize("key", KEYS)
def test_a_count_no_float_holds_keeps_v1_937s_message(key):
    ex, monitor, _ = executor(one_model(), {"x/small": bad(key, HUGE)})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == too_large("x/small", key, HUGE)
    ex, monitor, _ = executor(one_model(), {"x/small": bad(key, VAST)})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == (f"provider completion of 'x/small': {key} is too large for a float to price, "
                                 "got a value of type int whose repr raised")
    assert monitor.records == []


@pytest.mark.parametrize("counts, message", [
    ((CEILING + 1, -1), over("x/small", "input_tokens", CEILING + 1)),
    ((CEILING + 1, HUGE), over("x/small", "input_tokens", CEILING + 1)),
    ((-1, CEILING + 1), refused("x/small", "input_tokens", -1)),
    ((HUGE, CEILING + 1), too_large("x/small", "input_tokens", HUGE)),
    ((5, CEILING + 1), over("x/small", "output_tokens", CEILING + 1)),
    ((CEILING, CEILING + 1), over("x/small", "output_tokens", CEILING + 1)),
], ids=["over-then-bad", "over-then-huge", "bad-then-over", "huge-then-over", "ok-then-over", "at-then-over"])
def test_the_first_key_is_named_each_checked_whole(counts, message):
    ex, monitor, _ = executor(one_model(), {"x/small": giving(*counts)})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == message and monitor.records == []


def test_after_a_fallback_the_error_record_stays_and_no_later_entry_runs():
    ex, monitor, provider = executor(router(), {"x/small": outage, "x/mid": bad("output_tokens", CEILING + 1),
                                                "x/big": ok})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == over("x/mid", "output_tokens", CEILING + 1)
    assert [m for m, _ in provider.calls] == ["x/small", "x/mid"]
    assert [(r["model"], r["outcome"]) for r in monitor.records] == [("x/small", "error")]
    assert passes(monitor.records)


def test_a_cache_count_above_input_tokens_is_still_refused_by_model_cost():
    def cache_over(messages):
        return Completion("ok", CEILING, 200, cached_input_tokens=CEILING + 1)
    ex, monitor, _ = executor(one_model(), {"x/small": cache_over})
    with pytest.raises(ValueError, match=r"^cached_input_tokens 9007199254740993 plus cache_write_tokens 0 is over "
                                         r"input_tokens 9007199254740992"):
        ex.call("t", MESSAGES)
    assert monitor.records == []

    def input_over(messages):
        return Completion("ok", CEILING + 1, 200, cached_input_tokens=5)
    ex, monitor, _ = executor(one_model(), {"x/small": input_over})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    assert str(caught.value) == over("x/small", "input_tokens", CEILING + 1) and monitor.records == []


def test_call_delegated_raises_the_same():
    other = MODELS + [model("y/cheap", 0.1, family="y")]
    route = router(models=other, counts=dict(COUNTS, **{"y/cheap": 60}))
    decision = route.decide_delegation("t", "y/cheap", context_tokens=2000, brief_tokens=1000, result_tokens=1000,
                                       inline_separate_call=False)
    assert decision.mode == "delegate"
    ex, monitor, provider = executor(route, {m.id: bad("input_tokens", CEILING + 1) for m in other})
    with pytest.raises(ValueError) as caught:
        ex.call_delegated(decision, MESSAGES)
    [called] = [m for m, _ in provider.calls]
    assert str(caught.value) == over(called, "input_tokens", CEILING + 1)
    assert attempts(monitor.records) == [] and passes(monitor.records)


def test_a_cascade_s_cheap_leg_raises_the_same():
    cascade = Cascade("x/small", "x/big", "sig")
    route = router(counts={"x/small": 50, "x/big": 100}, cascades=(cascade,),
                   extra_stats=[((cascade.id, 99, 100), {"escalated": 50})])
    ex, monitor, provider = executor(route, {"x/small": bad("output_tokens", 2 ** 60), "x/mid": ok, "x/big": ok})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES, signals={"sig": lambda text: True})
    assert str(caught.value) == over("x/small", "output_tokens", 2 ** 60)
    assert [m for m, _ in provider.calls] == ["x/small"] and monitor.records == []


def test_a_procedure_s_model_call_leaves_call_once_the_run_has_ended():
    seen = []

    def shape(value, call):
        try:
            return ProcedureResult(call(value), tool_calls=0)
        except ValueError as exc:
            seen.append(str(exc))
            raise

    proc = Procedure("shape", "1", shape, max_model_calls=1, max_tool_calls=0, model="x/small")
    route = router(counts={"x/small": 50, "x/big": 100}, extra_stats=[((proc.id, 100, 100), {"cost_usd": 0.0})])
    ex, monitor, _ = executor(route, {"x/small": bad("input_tokens", CEILING + 1), "x/mid": ok, "x/big": ok})
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES, procedures=(proc,))
    assert str(caught.value) == over("x/small", "input_tokens", CEILING + 1) == seen[0]
    assert monitor.records == []


def test_a_shadow_raises_after_the_routed_record_is_written():
    script = {"x/small": ok, "x/mid": bad("output_tokens", CEILING + 1), "x/big": bad("output_tokens", CEILING + 1)}
    ex, monitor, provider = executor(router(shadow_rate=1.0), script, random=lambda: 0.0)
    with pytest.raises(ValueError) as caught:
        ex.call("t", MESSAGES)
    [routed, shadow] = [m for m, _ in provider.calls]
    assert routed == "x/small" and shadow in ("x/mid", "x/big")
    assert str(caught.value) == over(shadow, "output_tokens", CEILING + 1)
    assert [(r["model"], r["outcome"]) for r in monitor.records] == [("x/small", "ok")]
    assert passes(monitor.records)


def test_the_check_reads_the_tasks_ceiling():
    assert executor_module._MAX_TOKENS == CEILING


def test_the_docstrings_say_so():
    check = " ".join(executor_module._check_counts.__doc__.split())
    assert "or, next, above ``2**53`` (``_MAX_TOKENS``) (DESIGN 7 v1.1185, row COMPTOK1)" in check
    call = " ".join(executor_module.Executor._provider_call.__doc__.split())
    assert call.endswith("is written as 0.0 (DESIGN 7 v1.937). From v1.1185 one above ``2**53`` raises too (DESIGN 7 "
                         "v1.1185).")


# --- the spec -------------------------------------------------------------------------------------------------------

def test_design_7_holds_the_v1_1185_block_after_v1_1120s():
    lines = _lines()
    at, block = _block("- v1.1185 ")
    start, v1120 = _block("- v1.1120 a skip kept on a closing `BudgetExceeded` ")
    # v1.691's head until v1.1186 (row PAIRTOK1), whose block follows this one
    assert at == start + len(v1120) and lines[at + len(block)].startswith("- v1.1186 a pair harness's side counts ")
    assert lines.index("## 7. Execution with fallback (`executor.py`)") < at < _block("- v1.937 a provider's counts ")[0]
    assert block[0].endswith(" The block stands here, with the executor's other checks of a value it reads (v1.1085 "
                             "to v1.1120), and not after v1.937's, which ends 7.")
    assert block[0].startswith("- v1.1185 a provider's counts within `2**53` (row COMPTOK1; 7 v1.937, 4.2 v1.1156 "
                               "and v1.1160, 4.3 v1.1166): ")
    assert [x.split(":")[0] for x in block[1:]] == [
        "  - Rule", "  - Cache counts", "  - Not in this version", "  - Restated",
        "  - Tests (tests/test_executor_completion_ceiling_v1_1185.py)"]
    head, rule, cache, not_in, restated, tests = block
    assert head.count("a completion of `2**53 + 1` or `2**60` tokens on either key gave `.call` its answer") == 1
    for words in ("`provider completion of <model>: <key> must be at most 2**53, got <value>`",
                  "so `2**53` is taken, `2**53 + 1` is refused and `10**309` keeps v1.937's float message",
                  "the refusal propagates from the call before its attempt is recorded"):
        assert rule.count(words) == 1, words
    assert "`Model.cost` refuses the two when their sum is above `input_tokens` (4.1 v1.589)" in cache
    for words in ("`report`'s record check (8.3 v1.934) takes no ceiling", "(row PAIRTOK1)", "row REG4's"):
        assert not_in.count(words) == 1, words
    for words in ("4.3 v1.1164's and v1.1166's Not in this version sentences that the executor still records a "
                  "provider completion of `2**53 + 1` tokens hold to v1.1184 alone",
                  "(v1.1164's named from v1.1187, row COMPTOK2, review iter-1185 should-fix 2, where v1.1185 named "
                  "v1.1166's alone)"):
        assert not_in.count(words) == 1, words  # from v1.1187 (row COMPTOK2)
    assert "`test_a_count_a_float_holds_above_2_53_is_refused_by_the_v1_1185_ceiling`" in restated
    assert "No major version" in restated
    assert "`10**309` and `10**5000` keeping v1.937's float message" in tests
    assert _no_dash("\n".join(block)) and all(len(x.encode("utf-8")) <= 6000 for x in block)


def test_the_changelog_holds_v1_1185_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1185_and_the_status_line_leads_with_it until v1.1186 (row PAIRTOK1),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1185_and_its_clause_comes_second_in_the_status_line until v1.1189 (row PROV1),
    # whose clause made v1.1185's the line's last, and
    # test_the_changelog_holds_v1_1185_and_its_clause_ends_the_status_line until v1.1190 (row IDX1),
    # whose clause pushed v1.1185's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-20] == LINE
    assert line[-21].startswith("- v1.1184 (2026-12-31): ")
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
    assert sum(x.startswith("- v1.1185 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row PAIRTOK1); v1.1185, " not in status and CLAUSE not in status  # from v1.1190 (row IDX1), whose clause pushed v1.1185's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row SHOWN4)" not in status and "; v1.1180, " not in status  # from v1.1204 (row CL1)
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
