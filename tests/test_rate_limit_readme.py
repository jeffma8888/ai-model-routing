"""DESIGN 4.6 v1.804 (row BUDGET2d2, the last part of rows BUDGET2d and BUDGET2): README's paragraph on rate limits.

`## Running it in production` gains one paragraph of 1,204 bytes, right after the one on a budget's estimate and
before the one on judging a challenger route: a `RateLimiter` (4.6 v1.786), or one `RateLimiter.from_registry` builds
from the `rpm_limit` and `tpm_limit` a `models.json` row states (v1.789), holds each model to its requests and tokens
per window and batch work and shadow calls to `batch_share` of each; `Executor(..., rate_limiter=...)` reserves each
attempt before its call and never sleeps, a refused entry moving the call on, the routed call's later attempt records
carrying `throttled` and `throttle_moves`, a refused shadow shed, a procedure's refused model call raised into its
function, and a call whose last entry tried is refused raising `RateLimited` (7 and 8.1 v1.792 to v1.795); a pair run
reserves one request of each side whatever its harness sends (7 v1.799's stated limit); and a limit shared by many
processes still needs a gateway or the provider's own. Each claim is checked against the clause that states it, and
the executor's claims on a fake clock. The paragraph and its blank line are the sixteenth `LATER` entry, so the section
less `LATER` keeps its 18,426 bytes, and the README less them is v1.803's byte for byte, which is v1.783's.

Row T92 (review iter-699 should-fix 1 and nit 1) adds a shadow sent after a routed refusal, whose record holds neither
`throttled` nor `throttle_moves` while the routed call's attempt record holds both (8.1 v1.792: "No other record has
either key"), and runs the refusal test's six calls with `time.sleep` patched to raise and to note each call, so a
`time.sleep` call before the refusal fails.

DESIGN 4.6 v1.820 (row DOC67) restates the paragraph in place (tests/test_rate_limit_readme_v1_820.py), so the tests
here that read it from the README read v1.819's, with v1.804's words put back by `without_v1_820`.
"""

import hashlib
import re
import time
from pathlib import Path

import pytest

from model_routing import (Completion, Executor, FakeProvider, Model, RateLimited, RateLimiter, Registry, Router,
                           Stats, Task)
from test_readme_production import PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, cap_problems, link_problems, paragraphs, size
from test_readme_trim import (ADDED_V1_804, ADDED_V1_807, LATER, RATE_LEAD, README_SHA256_V1_782, README_SHA256_V1_803,
                              without_later, without_v1_783, without_v1_804, without_v1_807, without_v1_820)

ROOT = Path(__file__).resolve().parents[1]
PARAGRAPH = ("A `RateLimiter(limits, batch_share=0.5, window_s=60.0)`, or `RateLimiter.from_registry(registry)` from the "
             "`rpm_limit` and `tpm_limit` a `models.json` row states, holds each model to its requests and tokens per "
             "window, and a `batchable` task's work and every shadow call to `batch_share` of each, leaving the rest to "
             "online work. `Executor(..., rate_limiter=...)` reserves each attempt before its call and never sleeps: a "
             "refused entry moves the call on as a provider error does, a fallback under the bar included, and the "
             "routed call's later attempt records carry `throttled` and `throttle_moves`; a refused shadow is shed, a "
             "procedure's refused model call is raised into its function, and a call whose last entry tried is refused "
             "raises `RateLimited`. `.call_pair`, and `.call_delegated` given a `harness`, reserve one request of each "
             "side per pair run whatever the harness sends. A limit shared by many processes still needs a gateway or "
             "the provider's own (`DESIGN.md` 4.6, 7 and 8.1). Grab found that \"batch usage interfered with the uptime "
             "of online services\" ([production lessons](research/production-lessons.md#count-cost-per-request-and-per-"
             "service-and-keep-batch-work-off-online-works-limits)).")
QUOTE = "batch usage interfered with the uptime of online services"
ESTIMATE_LEAD = "The estimate is no bound: "
CHALLENGER_LEAD = "Judge a challenger route against the current one only on the items both were graded on. "
SECTION_V1_803, WITHOUT_LATER = 27_603, 18_426


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def _section(design, head, nxt):
    return design[design.index(head):design.index(nxt)]


def _bullet(design, head, nxt, opening):
    [line] = [x for x in _section(design, head, nxt).splitlines() if x.startswith(opening)]
    return line


# --- the paragraph ----------------------------------------------------------------------------------------------------

def test_the_paragraph_is_once_between_the_estimate_and_challenger_paragraphs():
    text = without_v1_820(read("README.md"))  # v1.820 (row DOC67): v1.819's README, v1.804's words in place
    found = paragraphs(text, PRODUCTION)
    assert text.count(PARAGRAPH) == 1 and found.count(PARAGRAPH) == 1 and PARAGRAPH.startswith(RATE_LEAD)
    at = found.index(PARAGRAPH)
    assert found[at - 1].startswith(ESTIMATE_LEAD) and found[at + 1].startswith(CHALLENGER_LEAD)
    assert len(PARAGRAPH.encode("utf-8")) == 1_204 and ADDED_V1_804 == 1_206
    assert PARAGRAPH.isascii() and "\u2014" not in PARAGRAPH and "\u2013" not in PARAGRAPH and "v1." not in PARAGRAPH
    assert not re.search(r"\brows? [A-Z]+\d", PARAGRAPH) and "/" not in PARAGRAPH.split("](")[0]  # no row, no model ID
    for name in ("`RateLimiter(", "`RateLimiter.from_registry(registry)`", "`rpm_limit`", "`tpm_limit`",
                 "`models.json`", "`batchable`", "`batch_share`", "`Executor(..., rate_limiter=...)`", "`throttled`",
                 "`throttle_moves`", "`RateLimited`", "`.call_pair`", "`.call_delegated`", "`harness`"):
        assert PARAGRAPH.count(name) == 1, name
    # review iter-698 nits 3 and 4 (row T91): no "each later attempt record of the call", which a shadow's record
    # never matches, and no "so nothing waits" after the procedure clause
    assert "each later attempt record of the call" not in PARAGRAPH and "nothing waits" not in PARAGRAPH
    assert PARAGRAPH.count(" (`DESIGN.md` 4.6, 7 and 8.1). ") == 1  # its one pointer
    assert LATER[-1] == (RATE_LEAD, ADDED_V1_804) and len(LATER) == 16


def test_the_link_resolves_and_the_quote_is_grabs_in_the_note():
    assert PARAGRAPH.count("](") == 1 and link_problems(PARAGRAPH) == []
    note = read("research/production-lessons.md")
    head = "### Count cost per request and per service, and keep batch work off online work's limits\n"
    lesson = note[note.index(head):note.index("\n### ", note.index(head) + 1)]
    assert PARAGRAPH.count(f'"{QUOTE}"') == 1 and note.count(QUOTE) == 1 and lesson.count(QUOTE) == 1
    [line] = [x for x in lesson.splitlines() if QUOTE in x]
    assert line.count(f"batch usage interfered with the uptime of online services.\" "
                      f"([Grab](https://engineering.grab.com/grab-ai-gateway))") == 1


def test_the_section_takes_it_under_its_cap_and_the_readme_less_it_is_v1_803s():
    text = without_v1_820(read("README.md"))  # v1.820 (row DOC67): v1.819's README, v1.804's words in place
    v1_803 = without_v1_804(text)
    assert v1_803 == without_v1_807(text).replace(PARAGRAPH + "\n\n", "", 1) != text  # v1.807's paragraph first
    assert hashlib.sha256(v1_803.encode("utf-8")).hexdigest() == README_SHA256_V1_803
    assert hashlib.sha256(without_v1_783(text).encode("utf-8")).hexdigest() == README_SHA256_V1_782  # reads through it
    assert without_v1_804(v1_803) == v1_803  # a text without the paragraph is returned as it is
    assert size(v1_803, PRODUCTION) == SECTION_V1_803
    assert size(text, PRODUCTION) == SECTION_V1_803 + ADDED_V1_804 == 28_809 <= PRODUCTION_CAP_V1_629 == 30_000
    assert PRODUCTION_CAP_V1_629 - size(text, PRODUCTION) == 1_191 and cap_problems(text, PRODUCTION_CAP, PRODUCTION) == []
    assert size(without_later(text), PRODUCTION) == WITHOUT_LATER  # the section less LATER keeps its bytes
    # the transcripts keep their bytes: the paragraph is the README's only change, and it holds no ```text block
    assert "```" not in PARAGRAPH and len(text.encode("utf-8")) - len(v1_803.encode("utf-8")) == (
        ADDED_V1_804 + ADDED_V1_807)  # from v1.807 (row CACHE6b) less its paragraph on the cache prices too


# --- each claim against the clause that states it ---------------------------------------------------------------------

FOUR6 = ("\n### 4.6 ", "\n### 4.7 ")
SEVEN = ("\n## 7. ", "\n## 8. ")
EIGHT = ("\n## 8. ", "\n## 9. ")
CLAIMS = [
    ("A `RateLimiter(limits, batch_share=0.5, window_s=60.0)`", *FOUR6,
     "  - `class RateLimiter(limits, batch_share=0.5, window_s=60.0, clock=None)`: ",
     ["`batch_share` an `int` or `float` that is not a `bool`, from 0 to 1",
      "`window_s` an `int` or `float` that is not a `bool`, finite and above 0, the seconds both limits count over"]),
    ("or `RateLimiter.from_registry(registry)` from the `rpm_limit` and `tpm_limit` a `models.json` row states", *FOUR6,
     "  - v1.789 limits from a registry (row BUDGET2b; 4.1 v1.789): ",
     ["`RateLimiter.from_registry(registry, batch_share=0.5, window_s=60.0, clock=None)`",
      "returns a limiter that holds each model of `registry` stating `rpm_limit`, `tpm_limit` or both at those limits"]),
    ("holds each model to its requests and tokens per window", *FOUR6,
     "  - `.reserve(model, tokens, *, batch=False) -> None`: ",
     ["`n + 1 > rpm_limit`, `k + tokens > tpm_limit`",
      "So batch work never takes more than `batch_share` of a limit in a window, which leaves the rest to online work"]),
    ("and a `batchable` task's work", *SEVEN, "- v1.792 a rate limiter on `.call` (row BUDGET2c1, ",
     ["first calls `rate_limiter.reserve(entry, tokens, batch=task.batchable)`"]),
    ("and every shadow call to `batch_share` of each, leaving the rest to online work", *SEVEN,
     "  - Shadows (SCOUT iter 460): ",
     ["a shadow call reserves its model with `batch=True` at the same bound before its hold, so shadows take at most "
      "the batch share of a limit and online work keeps the rest"]),
    ("reserves each attempt before its call and never sleeps", *SEVEN, "  - A refusal: `RateLimited` from `reserve` ",
     ["makes no hold, no provider call and no attempt", "Nothing sleeps."]),
    ("a refused entry moves the call on as a provider error does, a fallback under the bar included", *SEVEN,
     "  - A refusal: `RateLimited` from `reserve` ",
     ["the call moves to the next route entry as after a provider error, onto a fallback under the bar too"]),
    ("the routed call's later attempt records carry `throttled` and `throttle_moves`", *EIGHT,
     "- v1.792 `throttled` (bool) and `throttle_moves` (array), ",
     ["written after a `rate_limiter` first refused one of its route entries", "No other record has either key"]),
    ("a refused shadow is shed", *SEVEN, "  - Shadows (SCOUT iter 460): ",
     ["a refused shadow is shed, with no hold, no provider call and no record, and the routed call is unaffected"]),
    ("a procedure's refused model call is raised into its function", *SEVEN,
     "  - v1.795 procedures under a rate limiter (row BUDGET2c2b, ",
     ["and is raised into `fn` as the `RateLimited` itself"]),
    ("a call whose last entry tried is refused raises `RateLimited`", *SEVEN,
     "  - A refusal: `RateLimited` from `reserve` ",
     ["When the last entry tried is refused, `.call` raises that `RateLimited`"]),
    ("`.call_pair`, and `.call_delegated` given a `harness`, reserve one request of each side per pair run whatever "
     "the harness sends", *SEVEN, "  - v1.799 pairs under a rate limiter (row BUDGET2c3c, ",
     ["`.call_pair` on an executor with a limiter runs, and so does `.call_delegated` given a `harness`",
      "Stated limit: the limiter counts one request of each side per pair run, at the hold's sizes, while a harness "
      "may call either side any number of times at any size"]),
    ("A limit shared by many processes still needs a gateway or the provider's own", *FOUR6,
     "- Why: an alert does not stop spend, ",
     ["a limit shared by many processes still needs a gateway or the provider's own"]),
    ("A limit shared by many processes", *FOUR6, "  - Not in this version: the registry's `rpm_limit` and `tpm_limit` ",
     ["and the limiter, like the ledger, counts inside one process"]),
    ("(`DESIGN.md` 4.6, 7 and 8.1)", *FOUR6, "  - v1.804 README (row BUDGET2d2, ",
     ["its one pointer to this file (4.6, 7 and 8.1)"]),
]


@pytest.mark.parametrize("words, head, nxt, opening, stated", CLAIMS, ids=[c[0][:40] for c in CLAIMS])
def test_each_claim_is_the_clause_that_states_it(words, head, nxt, opening, stated):
    assert PARAGRAPH.count(words) == 1, words
    line = _bullet(read("DESIGN.md"), head, nxt, opening)
    for phrase in stated:
        assert line.count(phrase) == 1, phrase


# --- the executor's claims on a fake clock ------------------------------------------------------------------------------

A = Model("f/a", "fa", 1.0, 5.0, 100_000, rpm_limit=4)  # fiction prices, USD per 1M tokens; f/a routes first
B = Model("f/b", "fb", 3.0, 15.0, 100_000)
MESSAGES = [{"role": "user", "content": "x"}]


class Log:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


PASSED = {"f/a": 95, "f/b": 98, "f/c": 99}  # of 100 cases, on every task; f/c is the shadow test's


def _setup(registry, script=None, tasks=None, random=None):
    # review iter-701 nit 3 (row T93): the shadow test passes its tasks and `random` here, so all three build alike
    stats = Stats()
    tasks = tasks or {"o": Task("o", 0.8), "b": Task("b", 0.8, batchable=True)}
    for name in tasks:
        for model in registry.models:
            stats.add(name, model.id, PASSED[model.id], 100)
    limiter = RateLimiter.from_registry(registry, clock=lambda: 0.0)
    log, ids = Log(), iter(f"c{i}" for i in range(100))
    ok = lambda messages: Completion("ok", 1000, 200)  # noqa: E731
    provider = FakeProvider(script or {model.id: ok for model in registry.models})
    executor = Executor(Router(registry, tasks, stats), provider, monitor=log, clock=lambda: 0.0,
                        now=lambda: "2026-12-04T00:00:00Z", id_factory=lambda: next(ids), random=random,
                        rate_limiter=limiter)
    return executor, limiter, provider, log


def test_a_registry_rows_limit_holds_batch_work_to_its_share_and_moves_the_call_on():
    executor, limiter, provider, log = _setup(Registry([A, B]))
    with pytest.raises(ValueError):
        limiter.counts("f/b")  # a row that states no limit is counted nowhere
    # batch work takes half of f/a's 4 requests, then moves to f/b as after a provider error
    assert [executor.call("b", MESSAGES, prompt_tokens=1000).model for _ in range(3)] == ["f/a", "f/a", "f/b"]
    # online work takes the rest of the limit, then moves too
    assert [executor.call("o", MESSAGES, prompt_tokens=1000).model for _ in range(3)] == ["f/a", "f/a", "f/b"]
    assert limiter.counts("f/a") == {"requests": 4, "tokens": 4 * 1200, "batch_requests": 2, "batch_tokens": 2 * 1200}
    assert ["throttled" in r for r in log.records] == [False, False, True, False, False, True]
    assert [r["throttle_moves"] for r in log.records if "throttled" in r] == [
        [{"entry": "f/a", "model": "f/a", "limit": "rpm_limit", "batch": True}],
        [{"entry": "f/a", "model": "f/a", "limit": "rpm_limit", "batch": False}]]


def test_a_shadow_sent_after_a_routed_refusal_carries_neither_key():
    # review iter-699 should-fix 1 (row T92): the routed call's attempt record carries both keys, its shadow's none
    one = Model("f/a", "fa", 1.0, 5.0, 100_000, rpm_limit=1)
    c = Model("f/c", "fc", 10.0, 30.0, 100_000, rpm_limit=4)  # the dearest of three that clear, so it routes last
    registry = Registry([one, B, c])
    tasks = {"o": Task("o", 0.8), "s": Task("s", 0.8, shadow_rate=1.0, shadow_route="f/c")}
    executor, limiter, provider, log = _setup(registry, tasks=tasks, random=lambda: 0.0)
    decision = executor.router.select("s")
    assert (decision.primary, decision.fallbacks) == ("f/a", ("f/b", "f/c"))
    assert executor.call("o", MESSAGES, prompt_tokens=1000).model == "f/a"  # takes f/a's one request
    # f/a refused, so the call moves on and f/b answers; then its shadow on f/c, which reserves as batch
    assert executor.call("s", MESSAGES, prompt_tokens=1000).model == "f/b"
    assert [model for model, _ in provider.calls] == ["f/a", "f/b", "f/c"]
    routed, shadow = log.records[1:]
    assert (routed["call_id"], routed["model"], routed["shadow"]) == ("c1", "f/b", False)
    assert (shadow["call_id"], shadow["model"], shadow["shadow"], shadow["pair_id"]) == ("c2", "f/c", True, "c1")
    assert routed["throttled"] is True
    assert routed["throttle_moves"] == [{"entry": "f/a", "model": "f/a", "limit": "rpm_limit", "batch": False}]
    assert "throttled" not in shadow and "throttle_moves" not in shadow
    assert set(routed) - set(shadow) == {"throttled", "throttle_moves"} and set(shadow) < set(routed)
    assert limiter.counts("f/c") == {"requests": 1, "tokens": 1200, "batch_requests": 1, "batch_tokens": 1200}


def test_a_call_whose_last_entry_tried_is_refused_raises_rate_limited_and_sleeps_not(monkeypatch):
    slept = []

    def no_sleep(seconds):  # review iter-699 nit 1 (row T92): a time.sleep call before the refusal fails the test
        slept.append(seconds)  # review iter-701 nit 2: noted too, so an `except Exception` swallowing the raise fails
        raise AssertionError(f"time.sleep({seconds!r}) was called")

    monkeypatch.setattr(time, "sleep", no_sleep)
    one = Model("f/b", "fb", 3.0, 15.0, 100_000, rpm_limit=1)
    executor, limiter, provider, log = _setup(Registry([A, one]))
    # f/a's four, then f/b's one, the clock never moving, so nothing frees a request; no call sleeps for one
    assert [executor.call("o", MESSAGES, prompt_tokens=1000).model for _ in range(5)] == ["f/a"] * 4 + ["f/b"]
    with pytest.raises(RateLimited) as caught:
        executor.call("o", MESSAGES, prompt_tokens=1000)
    assert caught.value.model == "f/b" and caught.value.limit == "rpm_limit" and caught.value.attempts == ()
    assert [(m["entry"], m["batch"]) for m in caught.value.throttle_moves] == [("f/a", False), ("f/b", False)]
    # a call refused whole wrote no record until v1.814 (row BUDGET4b), and writes its throttle record alone from it
    assert len(log.records) == 6 and log.records[-1]["throttle_event"] == "refused"
    assert slept == []


# --- the spec and the changelog ---------------------------------------------------------------------------------------

def test_design_4_6_states_v1_804_and_the_v1_786_clause_names_it():
    # one further from the end from v1.816 (row BUDGET5), whose sub-bullet ends 4.6
    # named test_design_4_6_states_v1_804_last_and_the_v1_786_clause_names_it until row T91 (at v1.809), whose
    # sub-bullet follows it and ended 4.6 until row BUDGET3b's (at v1.811) followed it
    design = read("DESIGN.md")
    # from v1.1195 (row RL1): 4.6 up to v1.1195's block, which follows v1.873's sub-bullet and ends 4.6
    four6 = _section(design, "\n### 4.6 ", "\n- v1.1195 a `RateLimiter` key ")
    rows = [x for x in four6.split("\n") if x]
    # one further from the end from v1.873 (row BUDGET7a), whose sub-bullet ends 4.6
    assert rows[-3].startswith("  - v1.811 a close (row BUDGET3, part BUDGET3b): ")
    assert rows[-4].startswith("  - v1.809 wordings (row T91, ")
    # v1.820's sub-bullet (row DOC67) follows it, so it and v1.803's are one further from the end
    assert rows[-5].startswith("  - v1.820 README restated (row DOC67): ")
    assert rows[-6].startswith("  - v1.804 README (row BUDGET2d2, the last part of rows BUDGET2d and BUDGET2): ")
    assert rows[-7].startswith("  - v1.803 each call path (row DOC66, ")
    mine = rows[-6]
    for kept in ("gains one paragraph of 1,204 bytes",
                 "right after the one on a budget's estimate (`The estimate is no bound`) and before the one on "
                 "judging a challenger route against the current one",
                 "(7 v1.799's stated limit)", "It names no row, version or model ID.",
                 "This amends the v1.786 clause and the v1.802 and v1.803 sub-bullets above, which leave README's "
                 "paragraph to row BUDGET2d2: it is this paragraph.",
                 "The paragraph and its blank line, 1,206 bytes, are the sixteenth entry",
                 "so the section is 28,809 bytes by the 12.8 measure, 1,191 under v1.629's 30,000-byte cap",
                 "the section less `LATER` stays 18,426", "the README less them is v1.803's, byte for byte",
                 "which is v1.783's, since v1.784 to v1.803 changed no README byte",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert mine.isascii() and len(mine.encode("utf-8")) <= 6_000
    assert four6.count("every call method then running under a limiter; README (row BUDGET2d2), which v1.804 adds "
                       "(below); ") == 1


def test_the_changelog_line_holds_v1_804_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_and_status_lines until row T91 (at v1.809): v1.804's clause left the Status line at
    # v1.809, its CHANGELOG line staying
    # named test_the_changelog_line_and_the_status_line_no_longer_holds_its_clause until row T131b (at v1.1134,
    # review iter-1125 should-fix 2)
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    assert changelog[-399].startswith("- v1.804 (2026-12-04): docs and tests (4.6, row BUDGET2d, part BUDGET2d2, the "
                                    "last part of BUDGET2d and BUDGET2). README's production section gains one "
                                    "paragraph, after the two on budgets: ")
    assert changelog[-399].endswith(" Every README transcript and evidence file keeps its bytes.")
    assert len(changelog[-399].encode("utf-8")) <= 600 and changelog[-399].isascii()
    status = read("DESIGN.md").split("\n")[2]
    assert status.startswith("Status: v1.1202, 2027-01-02 (v1.1202, ")  # the newest version leads
    # its clause came second from v1.805 (row FIT2), ended the line from v1.808 (row T87), where v1.803's clause
    # left it, and left it at v1.809 (row T91)
    assert "; v1.804, docs and tests: " not in status and "(row BUDGET2d2)" not in status
    assert status.endswith("(row PROMCOMB1); earlier versions are in CHANGELOG.md)") and status.count("; v1.") == 4
