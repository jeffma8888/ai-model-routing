"""DESIGN 5.2 v1.647 (row PROD1g, first part): room in README `## Running it in production`.

From v1.647 the section's paragraph on `promote` (v1.605) and the one on `drift` (v1.635), its two
longest at 2,847 and 3,046 bytes, are cut, so later versions have room under v1.629's 30,000-byte cap
(tests/test_readme_production.py), which stays. Each keeps its lead claim, every API, command and
option name it gave, its quote and its links. Each clause it dropped is stated in DESIGN 4.7, 8.3 or
10: DROPPED pins it to the subsection and a phrase found there, the two that no subsection stated
(a chain of promotions losing up to k times the margin, and the pairs a margin needs) being added to
4.7 as v1.647. DROPPED was made from a word diff of v1.646's two paragraphs (8c53538) against v1.647's:
every run of words the diff shows as removed is in an entry, as v1.646 wrote it, and what the diff
keeps is the lead sentences, the names in NAMES, the quotes and links in LINKS and the clauses
tests/test_promote_docs.py and tests/test_drift_docs.py pin (review iter-502 must-fix 1, should-fix 2).
The README pins of the docs modules that read the two paragraphs are restated to the new text, and
each fails on v1.646's README. A docs slice: no package module, evidence file or README transcript
changes; these tests failed on v1.646's README and pass on v1.647's.

DESIGN 5.2 v1.648 (row PROD1gb, second part): the paragraph on self-hosted rows, the one on the prompt
cache and the first on shadows are cut the same way, from 2,002, 2,133 and 2,040 bytes to 1,568, 1,798
and 1,728. DROPPED_V1_648 was made from a word diff of v1.647's three paragraphs (aff2625) against
v1.648's: every run of words it shows as removed is in an entry, as v1.647 wrote it, pinned to 4.1,
5.2, 6, 7 or 11, each a behavioural subsection, so no subsection gains a clause. The three keep every
name in backticks they gave (NAMES_V1_648), their quotes and links. These tests failed on v1.647's
README and pass on v1.648's.

DESIGN 5.2 v1.649 (row PROD1gbb, third part): the paragraph on variants, the one on procedures and the
second on shadows, on their records and pairs, are cut the same way, from 1,825, 1,735 and 1,750 bytes
to 1,506, 1,429 and 1,607. DROPPED_V1_649 was made from a word diff of v1.648's three paragraphs
(139c8b6) against v1.649's: every run of words it shows as removed is in an entry, pinned to 4.1, 4.3,
4.5, 5.2, 6, 7, 8.3 or 11, each a behavioural subsection, so no subsection gains a clause. The three
keep every name in backticks they gave (NAMES_V1_649), their quotes and links. The pinned-call
paragraph is left whole, as tests/test_pin_docs.py reads every hard check's words in it (review
iter-495 must-fix 1). These tests failed on v1.648's README and pass on v1.649's.

DESIGN 5.2 v1.650 (row PROD1gbbb, fourth part): the paragraph on the latency bar and the two on budgets
are cut the same way, from 1,709, 1,566 and 1,659 bytes to 1,473, 1,268 and 1,562, each by deleting
clauses, the latency one also writing "a parent whose" for "the delegate keeps the bar, and so does a
parent: one whose". DROPPED_V1_650 holds each deleted clause as v1.649 (4551ee2) wrote it, pinned to
4.3, 4.6, 5.2, 7 or 8.3, each a behavioural subsection, so no subsection gains a clause. The three keep
every name in backticks they gave (NAMES_V1_650), their quotes and links. These tests failed on
v1.649's README and pass on v1.650's.

DESIGN 5.2 v1.651 (row PROD1gbbbb, fifth part): the paragraph on task scopes, the one on a tenant's policy and
the one on pinned calls are cut the same way, from 1,176, 1,316 and 1,779 bytes to 909, 1,212 and 1,751, each
by deleting clauses, the task-scope one also writing "On a task none of them matches," for "On any other task"
(review iter-506 should-fix 3); the policy one keeps the shadow call and the parent it rules out (should-fix 1
and 2). DROPPED_V1_651 holds each deleted clause as v1.650 (a7d6530) wrote it, pinned to 5.2 or 7, each a
behavioural subsection, so no subsection gains a clause. The three keep every name in backticks
they gave (NAMES_V1_651), their quotes and links, and the pinned-call one every hard check's words, which
tests/test_pin_docs.py reads (review iter-495 must-fix 1). These tests failed on v1.650's README and pass on
v1.651's.

DESIGN 5.2 v1.652 (row PROD1gbbbbb, sixth part): nine paragraphs that v1.647 to v1.650 trimmed are cut again, from
15,176 bytes to 14,010, so the section is 23,992 bytes, at most row PROD1g's 24,000. DROPPED_V1_652 holds each
deleted clause as v1.651 (2c8b0c7) wrote it, pinned to 4.1, 4.3, 4.6, 4.7, 5.2, 7, 8.1, 8.3 or 11, each a
behavioural subsection, so no subsection gains a clause. The v1.647 to v1.650 tests hold each paragraph they
trimmed and v1.652 cut again to at most the bytes they left it, and the two v1.652 left alone (procedures, the
first on budgets) to those bytes exactly (review iter-507 should-fix 2); their names and links tests still run on
all nine. These tests failed on v1.651's
README and pass on v1.652's.

DESIGN 5.2 v1.653 (row PROD1h): two caveats v1.652 dropped come back in short form where each claim is made, the
latency one (a trial's time runs from your call to the route's answer, a monitor record's is one attempt's) and
the self-hosted one (the throughputs describe one workload, the hour's split is an approximation), with two
qualifiers review nits asked for (`promote`'s list prices, the variants' token counts). Eight clauses leave the
section to pay for them, each pinned in DROPPED_V1_653 to the line of 4.1, 4.2, 4.3, 4.7, 7, 8.2 or 11 that states
it, so the section is 23,976 bytes, at most 24,000; a rotated log's order and the shadow rate's default stay
(review iter-508 must-fix 1 and should-fix 1). The v1.647 and v1.652 lists lose the entries v1.653 brings back.
These tests failed on v1.652's README and pass on v1.653's.

DESIGN 5.2 v1.654 (row OPP1c): the sentence on `report --opportunities` ends the section, in the room row PROD1g
made under v1.629's cap (tests/test_opportunities_docs.py), so the v1.652 and v1.653 tests hold the section less
that sentence's paragraph and its blank line to the bytes they set, at most 24,000 and 23,976.

DESIGN 5.2 v1.655 (row T30): the v1.652 and v1.653 tests take out one list, LATER, of the paragraphs added
after v1.653, each with its own bytes and its blank line, so a slice that adds a paragraph appends one entry;
one test alone names the section's last paragraph, and the docs modules place a paragraph by the one next to
it, never by a count from the section's end. LATER's entries since: v1.656's sentence on `keep_records`
(row PROD1b), v1.657's on calls from a coroutine (DESIGN 7, row PROD1e) and v1.658's on the record format
(DESIGN 8.1, row LOG1), the section's last; v1.659's two paragraphs of the walk-through (row PROD1), its
sentence and its list of steps, the section's first after its lead.

DESIGN 5.2 v1.664 (row PROD1ia, the first part of row PROD1i): the walk-through's sentence and its ten steps are cut
from 143 and 3,364 bytes to 115 and 3,088, each step keeping the names tests/test_readme_walkthrough.py `TOPICS`
pins, its commands and its lesson's anchor (ANCHORS_V1_659), so LATER's two v1.659 entries are restated and
DROPPED_V1_664 pins each dropped clause to the phrase of DESIGN 5.2 that states it. These tests failed on v1.663's
README and pass on v1.664's.

DESIGN 5.2 v1.665 (row PROD1iba, the first part of row PROD1ib): the paragraph on `drift` and the first on shadows are
cut again, from 1,921 and 1,610 bytes to 1,741 and 1,527, so the section is 29,385 bytes. Each keeps its lead, every
name in backticks (NAMES, NAMES_V1_648), its quote and links and every clause an earlier test keeps on purpose;
DROPPED_V1_665 holds each clause it drops or rewords, as v1.664 (76aa0e3) wrote it, pinned to the line of 7, 8.3 or 10
that states it, a pronoun or a moved phrase aside. The v1.652 and v1.653 tests hold the two at v1.665's bytes. These
tests failed on v1.664's README and pass on v1.665's.

DESIGN 5.2 v1.666 (row PROD1ibba, the first part of row PROD1ibb): the paragraph on `promote` and the one on pinned
calls are cut again, from 1,708 and 1,751 bytes to 1,628 and 1,724, so the section is 29,278 bytes. Each keeps its
lead, every name in backticks (NAMES, NAMES_V1_651), its quote and links and every clause an earlier test keeps;
DROPPED_V1_666 holds each clause it drops or rewords, as v1.665 (48a41e9) wrote it, pinned to the line of 4.7, 5.2,
7 or 10 that states it. These tests failed on v1.665's README and pass on v1.666's.

DESIGN 5.2 v1.673 (row PROD1ibbba, the first part of row PROD1ibbb): the second paragraph on budgets and the one on
the prompt cache become pointer paragraphs by row PROD1ibbb's rule, from 1,455 and 1,586 bytes to 397 and 394, so the
section is 27,028 bytes. Each keeps its lead sentence, its option's names in backticks and its one `DESIGN.md`
pointer (POINTERS_V1_673), at most 400 bytes; DROPPED_V1_673 pins each clause and name it drops, as v1.666 (def0b69)
wrote it, to the line of 3, 4.1, 4.3, 4.6, 5.1, 5.2, 6, 7, 8.3 or 10 that states it, and QUOTES_V1_673 each quote to
the note's lesson that keeps it. The v1.648 and v1.650 names tests leave the two to these tests. These tests failed
on v1.666's README and pass on v1.673's.

DESIGN 5.2 v1.674 (row PROD1ibbbb, the second part of row PROD1ibbb): the paragraph on self-hosted rows becomes a
pointer paragraph by the same rule, from 1,450 bytes to 368, so the section is 25,946 bytes, at most row PROD1i's
26,000. It keeps its lead and the sentence after it, which names the option, a fine-tune's `"base_model"` and
`"deployment"` and its one `DESIGN.md` pointer (POINTERS_V1_674); DROPPED_V1_674 pins each clause and name it drops,
as v1.673 (23b02ba) wrote it, to the line of 4.1, 5.1, 5.2, 8.1, 8.3, 10 or 11 that states it, the lesson's link and
the Harvey sentence's qualifier to the Why that 4.1's v1.581 line gains (review iter-532 must-fix 1 and 2), and
QUOTES_V1_674 Harvey's quote to its lesson. The v1.648 names test leaves it to these tests. These tests failed on v1.673's README and pass on v1.674's.
"""

import hashlib
import re
from pathlib import Path

import pytest
from test_readme_production import (PRODUCTION, PRODUCTION_CAP, PRODUCTION_CAP_V1_629, anchors, cap_problems, link_problems, padded,
                                    paragraphs, section_lines, size, slug)

ROOT = Path(__file__).resolve().parents[1]
PROMOTE_LEAD = "Judge a challenger route against the current one only on the items both were graded on. "
DRIFT_LEAD = ("A route's success can drift while its all-time counts still admit it, since a provider can change "
              "the model behind an ID. ")
# v1.646 (8c53538): each paragraph's UTF-8 bytes and its names in backticks, in their first order
OLD_BYTES = {PROMOTE_LEAD: 2_847, DRIFT_LEAD: 3_046}
NAMES = {
    PROMOTE_LEAD: ["calibrate --outcomes FILE",
                   "model-routing promote --task T --challenger ROUTE --margin M --outcomes FILE", "select",
                   "promote", "--alpha", "-M", "hold", "insufficient_overlap", "min_samples", "DESIGN.md",
                   "pair_outcomes", "current", "paired_promotion", "cost_effective", "cost_blind", "retry_same"],
    DRIFT_LEAD: ["model-routing drift --log PATH --audits PATH [--window 30d]", "report --audits", "--stats FILE",
                 "ok", "min_samples", "fell_below", "rose_above", "--json",
                 "select --window 30d --log PATH --audits PATH", "--stats", "DESIGN.md", "max_p95_ms",
                 "select --window", "drift", "latency_flag", "went_over", "came_under"],
}
LINKS = {
    PROMOTE_LEAD: ["(https://doi.org/10.3102/1076998611411915)",
                   "(research/production-lessons.md#switch-models-only-on-locked-data-and-a-significant-result)",
                   "Harvey compares models on fixed sets: \"once a collection of evaluation samples is \u201cpublished,\u201d"],
    DRIFT_LEAD: ["(research/production-lessons.md#test-a-model-before-the-switch-and-re-run-the-tests-on-the-models-in-"
                 "production-every-day)",
                 "GitHub runs its tests on the models it serves: \"We also run these tests against our production "
                 "models every day."],
}
# Each clause v1.647 dropped, as v1.646's paragraph wrote it, the DESIGN subsection that states it, and
# a phrase of that subsection that says it.
DROPPED = [
    (PROMOTE_LEAD, "and two routes measured on different labeled items cannot be told apart by their bounds", "### 4.7 ",
     "two success rates measured on different labeled items cannot be told apart by their bounds"),
    (PROMOTE_LEAD, "to FILE, apart from the stats, and", "## 10. ",
     "Then it writes the stats file as it does without the option and appends each record to FILE"),
    (PROMOTE_LEAD, "so two routes pair only when one results file graded both", "### 4.7 ",
     "so two routes pair only when that one file graded both"),
    # v1.653 (row PROD1h) brings back "cheaper per item at list prices" (review iter-502 nit 3), so it leaves this list
    (PROMOTE_LEAD, "(the adjusted Wald interval of [Bonett and Price, 2012]", "### 4.7 ",
     "the adjusted Wald interval of Bonett and Price (2012)"),
    (PROMOTE_LEAD, "each promotion against the route before it can lose up to M by the interval's reading", "### 4.7 ",
     "can lose up to `margin` at each step by the interval's reading, so k of them up to k times `margin` against "
     "the first route"),
    (PROMOTE_LEAD, "`promote` always pairs with `select`'s primary", "### 4.7 ",
     "since `promote` (10 v1.603) pairs with `select`'s primary"),
    (PROMOTE_LEAD, "at 30 pairs it is -0.0866 with no discordant pair and -0.1500 with two each way", "### 4.7 ",
     "it is -0.0866 at 30 pairs with no discordant pair and -0.1500 with two each way"),
    (PROMOTE_LEAD, "a cheaper challenger needs 91 pairs to clear a margin of 0.03 with no discordant pair and 442 with "
     "5% of the pairs going each way, and never fewer than the task's `min_samples`", "### 4.7 ",
     "gives `promote` from 91 pairs with no discordant pair and from 442 with 5% of the pairs going each way"),
    (PROMOTE_LEAD, "whose primary is the cheapest per success", "## 10. ",
     "whose primary is the cheapest per success (5.3 v1.567)"),
    (PROMOTE_LEAD, "Calibrate each labeled file once, since a second run doubles the trials the admission reads while "
     "the pairs count each item once", "## 10. ",
     "A results file calibrated twice counts its trials twice in the stats (v1.602 above) while `pair_outcomes` "
     "counts each repeated item once"),
    (PROMOTE_LEAD, "at a false-promotion rate of at most about 0.05", "## 10. ",
     "at a family-wise rate of at most about A passes `--alpha` A / k (Bonferroni)"),
    (DRIFT_LEAD, "the last N UTC days, today included,", "## 10. ", "the N UTC days that end with the command's date"),
    # review iter-502 must-fix 1: the next three are pinned to the `audited_results` bullets `drift` reads
    (DRIFT_LEAD, "so a route whose rejected answers a fallback then made good still pays for them", "### 8.3 ",
     "So a route whose answers the check rejects, and a fallback then answers, counts those trials too"),
    (DRIFT_LEAD, "so a window under `min_samples` trials flags nothing", "### 8.3 ",
     "So a window under `min_samples` trials flags nothing"),
    (DRIFT_LEAD, "so a route measured at 0.92 all-time whose audited calls in the window succeed at 0.70 loses "
     "admission there", "## 10. ",
     "so a route measured at 0.92 all-time whose audited calls in the window succeed at 0.70 loses admission there"),
    (DRIFT_LEAD, "the window's calls are among its calls, so the all-time bound moves toward the window's as the "
     "window grows", "### 8.3 ", "so the all-time bound moves toward the window's as the window grows"),
    (DRIFT_LEAD, "audits picked by a rule other than chance bias every route's rate", "### 8.3 ",
     "an audit file that picks calls by a rule other than chance biases every route's rate"),
    (DRIFT_LEAD, "counts once for the cascade, with whether it handed up", "### 8.3 ",
     "`item`, `correct`, `escalated` the record's"),
    (DRIFT_LEAD, "at its model calls' and tools' cost", "### 8.3 ",
     "for a procedure, the records of its model calls and its closing record, which holds its tool cost"),
    (DRIFT_LEAD, "Each audited call's row also carries its route's time", "### 8.3 ",
     "Each row now carries `latency_ms`, which `calibrate_from_results` reads as its one trial's time"),
    (DRIFT_LEAD, "(a cascade's legs summed,", "### 8.3 ",
     "a cascade's row the `math.fsum`, in log order, of the `latency_ms` of the entry's records that v1.636 checks"),
    (DRIFT_LEAD, " a procedure's whole run)", "### 8.3 ",
     "a procedure's row its closing record's alone, which times the whole run"),
    (DRIFT_LEAD, "`latency_flag`, kept apart from the success flag: `went_over` when the window's p95, over at least "
     "`min_samples` timed calls, is over the bar while the all-time side keeps the route in", "### 8.3 ",
     "`latency_flag` is `went_over` when the all-time side is on time and the window's p95, not None, is over the bar"),
    (DRIFT_LEAD, "`came_under` the other way", "### 8.3 ",
     "`came_under` when the all-time side is not on time (its p95 over the bar, or none under `\"deny\"`)"),
    (DRIFT_LEAD, ", kept apart from the success flag:", "## 10. ",
     "the table gains, after `flag`, the columns `all_time_p95_ms`, `window_p95_ms`"),
    (DRIFT_LEAD, "when the all-time side comes from the same log, as it does without `--stats`,", "### 8.3 ",
     "when both `Stats` come from one log, the window's calls are among the all-time ones"),
    (DRIFT_LEAD, "and each bound is at the task's confidence", "### 8.3 ",
     "each row's bounds are each at the task's confidence, so over many keys some flags come by chance"),
    (PROMOTE_LEAD, "once a challenger is promoted on non-inferiority, check the next one against the first route, not "
     "the promoted one", "### 4.7 ", "a caller checks each later challenger against the first route"),
    (PROMOTE_LEAD, "The bound is wide on few pairs:", "### 4.7 ", "The bound is wide on few pairs: at the default `alpha`"),
]
# v1.648 (row PROD1gb, second part): three more paragraphs, as v1.647 (aff2625) wrote them
SELF_LEAD = "A model you train or serve yourself is a row priced from its hour. "
CACHE_LEAD = "A prompt cache changes what a call costs, so a route is priced at the cache hits it measured. "
SHADOW_LEAD = ("A share of routed calls can also go to a reference route, so a quality loss nobody labelled "
               "shows up in pairs to label. ")
OLD_BYTES_V1_648 = {SELF_LEAD: 2_002, CACHE_LEAD: 2_133, SHADOW_LEAD: 2_040}
NEW_BYTES_V1_648 = {SELF_LEAD: 1_568, CACHE_LEAD: 1_798, SHADOW_LEAD: 1_728}
NAMES_V1_648 = {
    SELF_LEAD: ["models.json", '"pricing_basis": "self_hosted"', "usd_per_hour", "tokens_per_hour_in",
                "tokens_per_hour_out", "utilization", "input_cost_share", '"base_model"', '"deployment"', "api",
                "self_hosted", "select", "pricing_basis", "report --by pricing_basis", "DESIGN.md",
                "model_routing.demo.run_self_hosted_demo()"],
    CACHE_LEAD: ["models.json", "price_cached_in", "price_cache_write", "price_tiers", "cache_price_unknown",
                 "cached_input_tokens", "cache_write_tokens", "input_tokens", "output_tokens", "cost_breakdown",
                 "--cached-read-ratio", "OpenAICompatibleProvider", "usage.prompt_tokens_details.cached_tokens",
                 "report --cache", "cache_hit_rate", "usage.input_tokens", "cache_read_input_tokens",
                 "cache_creation_input_tokens", "DESIGN.md"],
    SHADOW_LEAD: ["shadow_rate", "shadow_route", "Executor(..., random=...)", "model", 'shadow: "true"',
                  'tags={"shadow": "true"}', "report", "report --shadow", "shadow_calls", "shadow_failed_calls",
                  "shadow_cost_usd", "shadow_runner", ".call", "Executor(..., shadow_runner=pool.submit)", "pool",
                  "ThreadPoolExecutor", "pool.shutdown(wait=True)", "DESIGN.md"],
}
LINKS_V1_648 = {
    SELF_LEAD: ["(research/production-lessons.md#your-own-trained-model-is-a-candidate-kept-to-the-tasks-it-was-"
                "measured-on)",
                "\"completes tasks competitively with leading frontier models while reducing cost per query by 90%.\""],
    CACHE_LEAD: ["(research/production-lessons.md#the-cache-hit-rate-is-a-cost-number)",
                 "Manus: \"If I had to choose just one metric, I'd argue that the KV-cache hit rate is the single most "
                 "important metric for a production-stage AI agent.\""],
    SHADOW_LEAD: [],
}
DROPPED_V1_648 = [
    (SELF_LEAD, "what an hour of one serving unit costs you", "### 4.1 ",
     "prices derived from what an hour of the caller's own serving costs"),
    (SELF_LEAD, "what that unit reads and writes in an hour of full use on this work", "### 4.1 ",
     "the tokens one serving unit reads, or writes, in an hour of full use on this work"),
    (SELF_LEAD, "the share of the hour it spends on this work", "### 4.1 ",
     "`utilization` (the share of the hour the unit spends on this work)"),
    (SELF_LEAD, "and `input_cost_share`, the share of the hour charged to input", "### 4.1 ",
     "`input_cost_share` (the share of the hour charged to input)"),
    (SELF_LEAD, "admitted on its own measured success against the task's bar, then ranked at what its hour costs you",
     "### 4.1 ", "so an hour fully used at those throughputs is charged once, its input share on input tokens and "
     "the rest on output tokens, and the routing math of 5.2 is unchanged"),
    (SELF_LEAD, "since a unit that reads and writes in the same hour has no one price per token of each", "### 4.1 ",
     "is an approximation the caller chooses: a unit that reads and writes in the same hour has no one price per "
     "token of each"),
    (SELF_LEAD, "and it is never a judge of its base's output", "## 11. ", "and it never judges its base's output"),
    (CACHE_LEAD, "uncached input, cached reads, cache writes and output each at its own price", "### 4.1 ",
     "cached_input_tokens * r + cache_write_tokens * w + output_tokens * p_out"),
    (CACHE_LEAD, "and a write premium can make caching the dearer choice on a prompt read once", "### 4.1 ",
     "A write premium can make caching lose"),
    (CACHE_LEAD, "A cascade's legs are priced at their own models' counts", "### 5.2 ",
     "A cascade (7 v1.536) prices each leg at its own model's counts"),
    (CACHE_LEAD, "and so is the model of a procedure without a measured mean cost", "### 5.2 ",
     "A procedure (v1.577) without a mean cost prices its model's one call at the task's or slice's expected sizes "
     "at that model's counts"),
    (CACHE_LEAD, "with the last two as the cached and written counts", "## 6. ",
     "`cache_read_input_tokens` as `cached_input_tokens` and `cache_creation_input_tokens` as `cache_write_tokens`"),
    (SHADOW_LEAD, "must pass the task's hard rules but", "## 7. ", "its candidate is `eligible` (5.1: the hard rules"),
    (SHADOW_LEAD, "and a call whose primary is the shadow route is not shadowed", "## 7. ",
     "a shadow route exists, it is not the decision's primary"),
    (SHADOW_LEAD, "by a fallback or a cascade's hand-up onto it", "## 7. ",
     "a fallback onto it included (a below-bar fallback too, 5.3), or a cascade leg of it, a hand-up onto a "
     "cascade's `strong` included"),
    (SHADOW_LEAD, "since its pair would compare that model with itself", "## 7. ",
     "its pair would compare that model with itself"),
    (SHADOW_LEAD, "and spares the call the shadow's wait and its errors", "## 7. ",
     "the caller waits for the hand-off and not for the shadow's provider call"),
    (SHADOW_LEAD, "while a runner that runs the job at once waits as None does", "## 7. ",
     "makes `.call` wait for the shadow as None does"),
]
# v1.649 (row PROD1gbb, third part): three more paragraphs, as v1.648 (139c8b6) wrote them
VAR_LEAD = "One model run two ways can be two routes. "
PROC_LEAD = "Recurring tool work can be a route of its own. "
RECORDS_LEAD = "Every record of a shadowed call carries `pair_id`, the routed call's ID, `shadow`, and `checked`, "
OLD_BYTES_V1_649 = {VAR_LEAD: 1_825, PROC_LEAD: 1_735, RECORDS_LEAD: 1_750}
NEW_BYTES_V1_649 = {VAR_LEAD: 1_506, PROC_LEAD: 1_429, RECORDS_LEAD: 1_607}
NAMES_V1_649 = {
    VAR_LEAD: ["models.json", '"variants": {"lean": {"harness": "lean-agent 2.0", "reasoning_effort": "low"}}',
               "vendor/model@lean", '"items_per_call": 4', "select", "items", "OpenAICompatibleProvider(model_map=...)",
               "DESIGN.md", "provider_options", '{"reasoning_effort": "high"}', "OpenAICompatibleProvider", "model",
               "messages", "anthropic/claude-sonnet-4", "openai/o3-mini-2025-01-31", "@medium", "@high"],
    PROC_LEAD: ["Procedure(name, version, fn, max_model_calls=..., max_tool_calls=..., model=...)",
                "proc:<name>@<version>+<model>", "select(..., procedures=[...])", "Executor.call(..., procedures=[...])",
                "validate", "procedure", "procedure_version", "model_calls", "tool_calls", "tool_cost_usd", "DESIGN.md",
                "model_routing.demo.run_procedure_demo()"],
    RECORDS_LEAD: ["pair_id", "shadow", "checked", ".call", "model-routing pairs --log PATH --out FILE", "--checked",
                   "--audits PATH", "--results RESULTS", "cost_usd", "calibrate --outcomes", "promote", "--challenger",
                   "--dataset-sha256", "--routes ROUTED SHADOW", "evaluate --outcomes", "escalated", "calibrate",
                   "evaluate", "DESIGN.md"],
}
LINKS_V1_649 = {
    VAR_LEAD: ["[LiveCodeBench's runs](evidence/livecodebench-variants/RESULTS.md)"],
    PROC_LEAD: ["(research/production-lessons.md#keep-tool-schemas-and-polling-out-of-the-models-context)",
                '"the loop runs in a subprocess, and only the summary comes back."'],
    RECORDS_LEAD: ["(research/production-lessons.md#test-a-model-before-the-switch-and-re-run-the-tests-on-the-models-"
                   "in-production-every-day)",
                   '"We also conduct live internal evaluations, similar to canary testing, where we switch a number of '
                   'Hubbers to use a new model."'],
}
DROPPED_V1_649 = [
    (VAR_LEAD, "listed right after its base", "### 4.1 ", "placed right after its base in the object's order"),
    (VAR_LEAD, "Excluding a model,", "### 5.2 ", "so excluding a base excludes its variants"),
    (VAR_LEAD, "or naming it as the generator, covers its variants", "### 5.2 ",
     "so a variant of the generator's model, and its base, have reason `generator`"),
    (VAR_LEAD, "each item is one trial carrying its whole call's token counts", "### 4.3 ",
     "carrying the token counts of the whole call that handled it"),
    (VAR_LEAD, "its mean call over 4", "### 5.2 ", "the mean of one call (4.3 v1.573), it is `model.cost` of them over k"),
    (VAR_LEAD, "unmeasured, it is priced as one call at the task's sizes", "### 5.2 ",
     "At the task's expected sizes it is that call's cost, undivided"),
    (VAR_LEAD, "the executor passes them to the provider", "## 7. ",
     "options=registry.get(model).provider_options)` when that model's `provider_options` (4.1) is not empty"),
    (VAR_LEAD, "which an option may not replace", "## 6. ", "An option never replaces a key the adapter sets"),
    # review iter-504 should-fix 1: 4.5 lists batch, not fetch, so the fetch has its own entry
    (PROC_LEAD, "such as submit, poll, fetch", "## 11. ",
     "each submit, poll and fetch one tool call at 0.00001 USD (`PROCEDURE_TOOL_COST_USD`)"),
    (PROC_LEAD, "and shape the result", "### 4.5 ", "a recurring job's fixed steps (submit, poll, batch, shape a result)"),
    (PROC_LEAD, "never on its model's", "### 5.2 ", "then rules 6 to 8 on its own counts under its own `.id`"),
    (PROC_LEAD, "its model calls at list price plus the tool cost it reports", "### 4.3 ",
     "per trial its model calls at list price plus its `tool_cost_usd`"),
    (PROC_LEAD, "and a new version starts with no runs", "### 5.2 ", "so a new version or another model starts at 0 trials"),
    (PROC_LEAD, "an agent route that polls by model turns with the raw rows in its context", "## 11. ",
     "each turn's input the context so far"),
    (PROC_LEAD, "a procedure that polls in code and sends its one model call only what it counted", "## 11. ",
     "Each then counts the rows and sums the amounts in code and makes one model call"),
    (RECORDS_LEAD, "which refuses a log whose shadowed calls ran none", "### 8.3 ",
     "saying its call ran no acceptance check (`validate`)"),
    (RECORDS_LEAD, "so label such a log", "### 8.3 ", "and pointing to `audits` or no label instead"),
    (RECORDS_LEAD, "An error side is never labelled", "### 8.3 ", "An `error` side gave no answer, so it is None under both"),
    # review iter-504 must-fix 1: the pair rows' item (8.3 v1.613), not `calls_results`' own call ID
    (RECORDS_LEAD, "and the routed call's ID as its item", "### 8.3 ",
     "The item is the `pair_id`, the routed call's ID, so the two rows of a pair are one item graded on both routes"),
]
# v1.650 (row PROD1gbbb, fourth part): three more paragraphs, as v1.649 (4551ee2) wrote them
LAT_LEAD = "A task can also hold its routes to a time. "
BUDGET_LEAD = "A budget tracks what the executor spends and can warn, refuse or move a call. "
EST_LEAD = "The estimate is no bound: "
OLD_BYTES_V1_650 = {LAT_LEAD: 1_709, BUDGET_LEAD: 1_566, EST_LEAD: 1_659}
NEW_BYTES_V1_650 = {LAT_LEAD: 1_473, BUDGET_LEAD: 1_268, EST_LEAD: 1_562}
NAMES_V1_650 = {
    LAT_LEAD: ["tasks.json", '"max_p95_ms"', "too_slow", "min_samples", '"latency_unknown": "deny"', "latency_unknown",
               "ceil(0.95 * n) - 1", "n", "latency_ms", "model-routing calibrate", "Stats.add(..., latencies_ms=[...])",
               "report(records, shadow=True)", "model-routing report --shadow", "shadow", "true", "report",
               "select --json", "delegate --json", "max_p95_ms", "p95_latency_ms", "null", "deny", "delegate",
               "parent_too_slow", "parent_latency_unknown"],
    BUDGET_LEAD: ['Budget(name, limit_usd, mode, window="total", task=None, tags={})', "task", "tags", "window",
                  "total", "day", "month", "load_budgets(path)", "Executor(..., ledger=BudgetLedger(budgets))",
                  "prompt_tokens", "expected_output_tokens", "warn", "refuse", "BudgetExceeded", "downgrade"],
    EST_LEAD: ["refuse", "strict=True", "billing_bound", "max_tokens", "max_completion_tokens", "max_output_tokens",
               "provider_options", "report", "budget_report(records, budgets)", "budget_used_pct",
               "model-routing demo --budgets FILE", "DESIGN.md"],
}
LINKS_V1_650 = {
    LAT_LEAD: [],
    BUDGET_LEAD: [],
    EST_LEAD: ["[Monitoring and cost attribution](#monitoring-and-cost-attribution)",
               "(research/production-lessons.md#spend-tiers-and-nudges-not-strict-caps)",
               '"To avoid imposing strict caps, we implemented real-time spend tracking and automated nudges"',
               '"Alerts at 50/80/100% of expected spend so engineers have time to plan."'],
}
DROPPED_V1_650 = [
    (LAT_LEAD, "after the task's and the policy's rules and", "### 5.2 ",
     "Why after 5d: a route the task, the call or the policy already rules out keeps its v1.627 reason"),
    (LAT_LEAD, "not its models'", "### 5.2 ", "are judged on their own key's times, never their models'"),
    (LAT_LEAD, "(on a sliced call, the slice's trials and `min_samples`)", "### 5.2 ",
     "at least `min_samples` times, the task's or on a sliced call the slice's"),
    (LAT_LEAD, "it is a time a trial took", "### 4.3 ", "so it is a time one of the trials took"),
    (LAT_LEAD, "and a call that falls back makes several", "### 4.3 ",
     "is one attempt's, and a call that falls back makes several"),
    (LAT_LEAD, "the delegate keeps the bar", "### 5.2 ", "`decide_delegation`'s delegate keeps the bar (13.3 v1.628)"),
    (BUDGET_LEAD, "so one budget can pool a team's tools on a shared tag while another caps one tool", "### 4.6 ",
     'one on `{"tool": "a"}` only the calls tagged so'),
    (BUDGET_LEAD, "each window's spend kept apart", "### 4.6 ", "a hold of one window never counts against another"),
    (BUDGET_LEAD, "a fallback's, a cascade leg's, a procedure's model call and a hand-off's included", "## 7. ",
     # row DOC85: 7 v1.595's hold sentence names the paths each kind runs from, a hand-off running neither (7 v1.905)
     "a plain entry's from `.call`, `.call_delegated` or a `.call_workflow` step, or a cascade's cheap or strong leg "
     "or a procedure's model call from `.call` or a `.call_workflow` step"),
    (BUDGET_LEAD, "so tokens a provider bills for a failed call are in no budget", "## 7. ",
     "so tokens a provider bills for a failed call are in no budget"),
    (BUDGET_LEAD, "and no later route entry is tried", "## 7. ", "No later route entry is tried"),
    (EST_LEAD, "or pays a cache-write price", "## 7. ", "or pays a cache-write price costs more than its hold"),
    (EST_LEAD, "a procedure's included", "## 7. ",
     "Before a procedure entry's run, a strict budget that applies refuses the entry"),
    (EST_LEAD, "whose cost is then unknown", "### 4.6 ", "releases the hold of a call whose cost is not known"),
    (EST_LEAD, "`budget_used_pct` in each window", "### 8.3 ",
     "gives each budget's spend in each window as a percent of its limit"),
]
# v1.651 (row PROD1gbbbb, fifth part): three more paragraphs, as v1.650 (a7d6530) wrote them
SCOPE_LEAD = 'A model built for some tasks can be kept to them. '
POLICY_LEAD = "A tenant's rules hold whatever a route costs. "
PIN_LEAD = 'A call can also pin its route. '
OLD_BYTES_V1_651 = {SCOPE_LEAD: 1_176, POLICY_LEAD: 1_316, PIN_LEAD: 1_779}
NEW_BYTES_V1_651 = {SCOPE_LEAD: 909, POLICY_LEAD: 1_212, PIN_LEAD: 1_751}
NAMES_V1_651 = {
    SCOPE_LEAD: [
        'models.json', '"scope_tasks"', '["review_*"]', '@', '<task>@<slice>', 'out_of_scope', 'DESIGN.md'],
    POLICY_LEAD: [
        'Policy(allowed_routes=None, allowed_families=None, region=None, require_zdr=False, name=None)', 'policy=',
        'select', 'Executor.call', 'decide_delegation', 'select --policy FILE', 'delegate --policy FILE',
        'models.json', 'region', 'regions', 'require_zdr', '"zero_data_retention": true', 'policy_excluded',
        'region_unavailable', 'zdr_required', 'zero_data_retention', 'Executor', 'policy', 'name',
        'report --by policy', 'call_delegated'],
    PIN_LEAD: [
        'Executor.call(..., pin_route=ROUTE, pinned_by=TAG)', 'signals', 'procedures',
        'select(..., pin_route=ROUTE)', 'basis', 'pinned', 'DESIGN.md', 'NoModelClearsBar', 'allow_below_bar',
        'region', 'require_zdr', 'deny', 'allow_below_bar=True', 'below_bar', 'true', 'AllModelsFailed', 'downgrade',
        '.call', 'pinned_by', 'report --by basis', 'measured', 'prior', 'report --by pinned_by', '(none)'],
}
LINKS_V1_651 = {
    SCOPE_LEAD: ["(research/production-lessons.md#your-own-trained-model-is-a-candidate-kept-to-the-tasks-it-was-"
                 "measured-on)",
                 '"These capabilities are each trained separately and can be deployed as tools and sub-agents that '
                 'our model can route to in order to tackle specific tasks."'],
    POLICY_LEAD: [],
    PIN_LEAD: ["[Limitations](#limitations-and-non-goals-v1)"],
}
DROPPED_V1_651 = [
    (SCOPE_LEAD, "and any other against the task", "### 5.2 ",
     "a pattern without `@` is matched against the task's name and a pattern with `@` against the `<task>@<slice>` key"),
    (SCOPE_LEAD, "so a pattern with `@` keeps the model to one slice", "### 5.2 ",
     "a pattern such as `support@deep` or `*@deep` to that slice alone"),
    (SCOPE_LEAD, "not at cold start, as a fallback or as the best available model, whatever its counts", "### 5.2 ",
     "it is never the primary, a fallback, a below-bar fallback or a `best_available` measured or prior pick, so it "
     "gets no cold-start call on a task outside its scope, whatever its counts or prior"),  # review iter-506 nit 1
    (SCOPE_LEAD, "and on a slice by that slice's counts", "### 5.2 ", "and on a sliced call by that slice's counts alone"),
    (SCOPE_LEAD, "so a model whose gains differ by part of a task is checked on each part", "### 5.2 ",
     "a model scoped to a task clears the bar on each slice it serves"),
    (POLICY_LEAD, "a cascade's legs, a procedure's model", "## 7. ",
     "with a cascade's cheap and strong models and a procedure's named model, each of which met rules 5b to 5d"),
    (POLICY_LEAD, "a budget's downgrade", "## 7. ",
     "a move goes along that route only, so it never lands on a model the policy ruled out"),
    (POLICY_LEAD, "and a value a row leaves out fails closed", "### 5.2 ",
     "So a value the registry does not state fails closed"),
    (PIN_LEAD, "without ranking the routes", "### 5.2 ",
     "the ranking of 5.3 is skipped: the pin is the decision's only entry"),
]
# v1.652 (row PROD1gbbbbb, sixth part): nine paragraphs an earlier part trimmed, as v1.651 (2c8b0c7) wrote them
OLD_BYTES_V1_652 = {PROMOTE_LEAD: 1_902, DRIFT_LEAD: 2_032, SELF_LEAD: 1_568, CACHE_LEAD: 1_798, SHADOW_LEAD: 1_728,
                    RECORDS_LEAD: 1_607, VAR_LEAD: 1_506, LAT_LEAD: 1_473, EST_LEAD: 1_562}
NEW_BYTES_V1_652 = {PROMOTE_LEAD: 1_693, DRIFT_LEAD: 1_921, SELF_LEAD: 1_382, CACHE_LEAD: 1_586, SHADOW_LEAD: 1_641,
                    RECORDS_LEAD: 1_475, VAR_LEAD: 1_468, LAT_LEAD: 1_389, EST_LEAD: 1_455}
TARGET = 24_000  # row PROD1g: the section at most 24,000 bytes, 6,000 under PRODUCTION_CAP_V1_629, which stays
DROPPED_V1_652 = [
    (PROMOTE_LEAD, "The Wilson bar admits each route on its own counts, so a challenger that clears it can still do worse",
     "### 4.7 ", "a route the Wilson bound admits may still do worse than the route it would replace on the same items"),
    (PROMOTE_LEAD, "so the check complements the bar and never replaces it", "### 4.7 ",
     "It complements the bar and never replaces it"),
    (DRIFT_LEAD, "and a cascade's or a procedure's audited call counts once for its route", "### 8.3 ",
     "So an audited call that a cascade or a procedure answered counts once for that route"),
    (DRIFT_LEAD, "and which calls to audit stays yours", "### 8.3 ", "so which calls to audit stays the caller's"),
    # v1.653 (row PROD1h) brings back the one workload and the hour's split (review iter-507 should-fix 3)
    (SELF_LEAD, "and the same hour used 2% of the time makes it the dearer route", "## 11. ",
     "the same hour used a fiftieth of the time makes it the dearer route"),
    (CACHE_LEAD, "so a model that is cheaper per token but never hits the cache can cost more than a pricier one", "### 5.2 ",
     "a model that is cheaper per token but never hits the cache can cost more per call"),
    (CACHE_LEAD, "each attempt is priced at the counts its provider returned", "## 7. ",
     "each attempt is priced at the counts its provider returns"),
    # review iter-507 must-fix 1: that the record carries them is 8.1's record-key rule, not 7's price line
    (CACHE_LEAD, "and its record carries them", "### 8.1 ",
     "the cached reads and cache writes its provider returned for the call, inside the record's `input_tokens`"),
    (SHADOW_LEAD, "so a challenger can be shadowed before it is admitted", "## 7. ",
     "need not clear the bar, so a challenger can be shadowed before it is admitted"),
    (SHADOW_LEAD, "so the caller waits for it too", "## 7. ",
     "a shadowed call sends its shadow on the caller's thread before `.call` returns"),
    (RECORDS_LEAD, "Nothing reads a pair into the stats, so an unlabelled pair never changes a route", "### 8.3 ",
     "so an unlabelled pair never updates quality stats"),
    (RECORDS_LEAD, "as it needs rows of the cascade's two models too", "### 8.3 ",
     "needs a cascade's cheap and strong models in the matrix to route it by their rows"),
    (VAR_LEAD, "and an unmeasured variant starts cold", "### 4.3 ",
     "so a variant with no trials of its own is unmeasured (cold start, 5.3)"),
    # v1.653 (row PROD1h) brings back, in short form, that a trial runs from your call to the answer and a record's time is
    # one attempt's (review iter-507 should-fix 1)
    (EST_LEAD, "The ledger is one process's: a limit shared by many processes still needs a gateway", "### 4.6 ",
     "a limit shared by many processes still needs a gateway or the provider's own"),
]
ENDS = {"### 5.1 ": "\n### 5.2 ", "## 3. ": "\n## 4. ", "### 4.7 ": "\n## 5. ", "### 8.3 ": "\n## 9. ", "## 10. ": "\n## 11. ", "### 4.1 ": "\n### 4.2 ",
        "### 5.2 ": "\n### 5.3 ", "## 6. ": "\n## 7. ", "## 7. ": "\n## 8. ", "## 11. ": "\n## 12. ",
        "### 4.3 ": "\n### 4.4 ", "### 4.5 ": "\n### 4.6 ", "### 4.6 ": "\n### 4.7 ",
        "### 8.1 ": "\n### 8.2 ", "### 4.2 ": "\n### 4.3 ", "### 8.2 ": "\n### 8.3 ",
        "### 13.4 ": "\n### 13.5 ", "### 13.7 ": "\n### 13.8 "}


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def paragraph(lead):
    # v1.869 (row DOC72): v1.868's words, read through without_v1_869 (tests/test_readme_room_v1_869.py)
    [found] = [p for p in paragraphs(without_v1_869(read("README.md")), PRODUCTION) if p.startswith(lead)]
    return found


def moved_paragraph(lead):
    """A paragraph of the section v1.727 (row DOC55) moved the workflow paragraph and example to."""
    [found] = [p for p in paragraphs(read("README.md"), WORKFLOWS) if p.startswith(lead)]
    return found


SAVINGS_LEAD = "A log also shows where a cheaper route, such as a procedure or a model of your own, would save most: "
# DESIGN 5.2 v1.655 (row T30): each paragraph added to the section after v1.653, in the order added, as its lead
# and its own bytes with its blank line; a slice that adds a paragraph appends its entry here
MONITOR_LEAD = "A monitor that runs for a service's life need not hold every record in memory: "
COROUTINE_LEAD = "A service built on an asyncio event loop calls the executor from a coroutine with "
FORMAT_LEAD = "A store that loads the log (a warehouse table or a dashboard) builds its schema from the record format: "
WALK_LEAD = "From a first call to steady state, each step with one lesson from "
STEPS_LEAD = "1. Define each task in `tasks.json` with its `bar` and `min_samples`, "
CONSENSUS_LEAD = "A team with no human labels can make them from its reference judges' recorded grades: "
CONSISTENCY_LEAD = "A judge can also be held to grading alike on reruns. "
PAIR_LEAD = "A delegating harness's root and sub-agent models can be routed as a pair: "
FOLLOW_LEAD = "An agent's hand-offs can be checked against the advice: "
DEPTH_LEAD = "A task's `\"max_delegation_depth\"` caps how deep hand-offs go: "  # v1.762, row DEL3a
CACHE_MISS_LEAD = "A `Monitor(path, tasks=..., on_anomaly=...)` writes a `cache_miss` anomaly record "
SESSION_LEAD = "A switch mid-session starts cold: "
WORKFLOW_LEAD = "A `Workflow(id, steps, bar)` from `load_workflows` holds a chain of steps to one bar per run. "
# v1.724 (row CHAIN1g): the paragraph on workflows, LATER's thirteenth entry less its blank line, at most 600 bytes;
# tests/test_workflow_docs.py checks its claims, its commands and its pointer
WORKFLOW_BYTES_V1_724, WORKFLOW_CAP_V1_724 = 595, 600
ADDED_V1_724 = WORKFLOW_BYTES_V1_724 + 2
# v1.725 (row CHAIN1h, the last part of row CHAIN1d): after the v1.724 paragraph, the sentence on the demo's workflow
# runs and its two transcripts, calibrate --workflows and select-workflow, end the section. A transcript holds blank
# lines, so they are no LATER entry: each byte pin of the section, or of the section less LATER, takes them out
EXAMPLE_LEAD_V1_725 = "After `model-routing demo --out ./demo-run` these two commands pick a route per step "
ADDED_V1_725 = 2_426
# v1.726 (row CHAIN1i, review iter-589 should-fix 1): the promote example's sentence (v1.605) and the v1.725 one each
# say they calibrate once and why, since `calibrate` adds to a stats file and a new demo run keeps theirs; neither is
# a LATER entry, so each byte pin of the section, or of the section less LATER, takes them out with ADDED_V1_725
PROMOTE_GROWN_V1_726, WORKFLOW_GROWN_V1_726 = 128, 107
GROWN_V1_726 = PROMOTE_GROWN_V1_726 + WORKFLOW_GROWN_V1_726
# v1.727 (row DOC55, review iter-589 should-fix 2): the v1.724 paragraph, the v1.725 sentence and its two transcripts
# leave the section byte for byte for a section of their own right after it, so each byte pin of the section adds
# them back (MOVED_V1_727), and each of the section less LATER the part that is no LATER entry (MOVED_EXAMPLE_V1_727);
# LATER keeps its thirteen entries as the record of what was added, and without_later skips the moved one
WORKFLOWS, WORKFLOWS_CAP = "## Route each step of a workflow", 9_000  # WORKFLOWS_CAP_V1_727 until v1.752 (row DOC59b)
WORKFLOWS_CAP_V1_727 = 5_000
MOVED_EXAMPLE_V1_727 = ADDED_V1_725 + WORKFLOW_GROWN_V1_726
MOVED_V1_727 = ADDED_V1_724 + MOVED_EXAMPLE_V1_727
MOVED_LEADS_V1_727 = (WORKFLOW_LEAD,)
# v1.737 (row CHAIN2b): the paragraph on `Executor.call_workflow` ends WORKFLOWS, right after the select-workflow
# transcript, in the room v1.728 kept; it is no LATER entry (LATER records the production section), so each byte
# pin of WORKFLOWS takes it out, and moved_text reads v1.727's moved text as the section's opening
# (tests/test_call_workflow_docs.py checks its claims)
EXECUTOR_LEAD_V1_737 = "`Executor.call_workflow(decision, step_messages)` runs the pick of "
ADDED_V1_737 = 588 + 2
# v1.738 (row DOC57): the paragraph says what a run counts under and grows by 9 bytes, to 597, so each byte pin of
# WORKFLOWS adds GROWN_V1_738 beside ADDED_V1_737, as v1.726's and v1.733's growth is added
GROWN_V1_738 = 597 - 588
# v1.739 (row CHAIN3a): the v1.724 paragraph's clause "no policy, region, exclusion or registry screens a
# combination" is restated, "only `Router.select_workflow` screens by policy or exclusion", 2 bytes shorter, so
# each byte pin of the paragraph, of v1.727's moved text and of WORKFLOWS adds GROWN_V1_739, and the moved text
# has a new sha256; with the old clause put back it is v1.727's text byte for byte
GROWN_V1_739 = 593 - 595
# v1.746 (row CHAIN4d): the paragraph on `run.run_line(correct, item=ID)` and `promote --workflow` follows the one on
# `Executor.call_workflow` and ends WORKFLOWS, in the room v1.728 kept for CHAIN4; no LATER entry either, so each byte
# pin of WORKFLOWS takes it out too, and moved_text reads v1.727's moved text as the section's opening
# (tests/test_promote_workflow_docs.py checks its claims)
PAIRED_LEAD_V1_746 = "Before a cheaper combination replaces the pick, give each run its input's ID as "
ADDED_V1_746 = 556 + 2
# v1.748 (row CHAIN6b): the paragraph on `checks` follows v1.746's and ends WORKFLOWS, so each byte pin of WORKFLOWS
# takes it out too (tests/test_call_workflow_checks.py checks its claims)
CHECKS_LEAD_V1_748 = "A workflows file may name, as `checks`, the earlier step each step checks. "
ADDED_V1_748 = 476 + 2  # 428 + 2 until review iter-618 should-fix 2
CLAUSE_V1_724 = "and no policy, region, exclusion or registry screens a combination ("
CLAUSE_V1_739 = "and only `Router.select_workflow` screens by policy or exclusion ("
# v1.740 (row CHAIN3b): the command takes `--policy` and `--exclude`, and the clause is restated in as many bytes,
# so no byte pin moves; the moved text has a new sha256, and with v1.739's clause put back it is v1.739's text
CLAUSE_V1_740 = "and `--policy FILE` and `--exclude MODEL` screen each step route ("
# v1.750 (row DEMO1): the demo's `demo_verify` checks `demo_extract` (DESIGN 11 v1.750), so v1.725's sentence ends
# with CLAUSE_V1_750 before its colon, and its select-workflow command gains REGISTRY_V1_750 and its transcript
# `generator` where it showed `admitted` and `below_bar`, all in place in v1.727's moved text: each byte pin of the
# moved text and of WORKFLOWS adds GROWN_V1_750, the moved text has a new sha256, and with v1.740's sentence and
# transcript put back (as_at_v1_740) it is v1.740's text
CLAUSE_V1_750 = ("; since `demo_verify` checks `demo_extract`, each combination of one model at both steps shows "
                 "`generator`")
REGISTRY_V1_750 = " --registry demo-run/models.json"
LEAD_GROWN_V1_750, SELECT_GROWN_V1_750 = 106, 33   # the clause; the option and `generator` one byte over `admitted`
GROWN_V1_750 = LEAD_GROWN_V1_750 + SELECT_GROWN_V1_750
ROWS_V1_750 = (  # the transcript's rows less their reason, with v1.740's reason and v1.750's
    ("demo_extract=demo/atlas-mid, demo_verify=demo/atlas-mid    59/60  0.911       0.008000       n/a                 ",
     "admitted", "generator"),
    ("demo_extract=demo/birch-nano, demo_verify=demo/birch-nano  42/60  0.575       0.000400       n/a                 ",
     "below_bar", "generator"))
# v1.752 (row DOC59b): a sentence and the first transcript to end with `$ echo $?` (DESIGN 12.5 v1.751) end WORKFLOWS,
# right after v1.748's paragraph on `checks`, and 5.2 v1.752 first raises the cap from WORKFLOWS_CAP_V1_727 to
# WORKFLOWS_CAP. Neither is a LATER entry, so each byte pin of WORKFLOWS takes them out (ADDED_V1_752), and the helpers
# that read the section's last paragraphs read workflow_paragraphs, the section less them
# (tests/test_select_workflow_exclude_docs.py checks the sentence's claims)
EXCLUDE_LEAD_V1_752 = "With `--exclude demo/birch-nano` the same `select-workflow` command admits no combination: "
EXCLUDE_COMMAND_V1_752 = ("$ model-routing select-workflow demo_review --workflows demo-run/workflows.json --tasks "
                          "demo-run/workflow-tasks.json --stats demo-run/workflow-stats.json --registry "
                          "demo-run/models.json --exclude demo/birch-nano")
EXCLUDE_BYTES_V1_752, EXCLUDE_BLOCK_V1_752 = 318, 841   # the sentence; the block from its first fence to its last
ADDED_V1_752 = EXCLUDE_BYTES_V1_752 + 2 + EXCLUDE_BLOCK_V1_752 + 2
README_SHA256_V1_751 = "64738182991e3ea473ba450cc849fbc98f8a5100f8105c954d8275f662b359f2"  # 7366b2b's README.md
# v1.753 (row DOC60, review iter-611 nit 2): a paragraph on the rules `Executor.call_workflow` takes ends WORKFLOWS,
# right after v1.752's transcript, in the room 5.2 v1.752 states for it. It is no LATER entry, so each byte pin of
# WORKFLOWS takes it out (ADDED_V1_753), and without_v1_752 reads through without_v1_753, so workflow_paragraphs still
# ends with v1.748's paragraph on `checks` (tests/test_call_workflow_rules_docs.py checks the paragraph's claims)
RULES_LEAD_V1_753 = "`Executor.call_workflow(decision, step_messages, policy=P, exclude_models=M)` takes the rules "
RULES_BYTES_V1_753 = 438
ADDED_V1_753 = RULES_BYTES_V1_753 + 2
README_SHA256_V1_752 = "cc1c37e8e23f7256ecae2539a75e8096deeda2c2fc7a30f0aa53616f42542811"  # 2b26b49's README.md
# v1.754 (row DOC61, review iter-619 nit 2): v1.748's paragraph on `checks` gains CLAUSE_V1_754 right after
# `select-workflow`'s refusal and its pointer names 10 too, in place, so the paragraph grows by GROWN_V1_754 and each
# byte pin of WORKFLOWS takes that out; without_v1_753 reads through without_v1_754, which puts v1.748's paragraph
# back at its 476 bytes, so workflow_paragraphs still ends with it as v1.753 left it
# (tests/test_promote_workflow_checks_docs.py checks the clause's claims)
CLAUSE_V1_754 = (" `promote --workflow` such a challenger (each reading families from `--registry` and refusing one on "
                 "a model it lacks),")
CLAUSE_AFTER_V1_754 = "`select-workflow` then refuses a combination whose two routes share a model or family,"
POINTER_V1_748, POINTER_V1_754 = "(`DESIGN.md` 4.8 and 7).", "(`DESIGN.md` 4.8, 7 and 10)."
GROWN_V1_754 = len(CLAUSE_V1_754) + len(POINTER_V1_754) - len(POINTER_V1_748)
README_SHA256_V1_753 = "7d12f90c6ba8d7c45cebbd683f8033370885803d6b43799fcfb6b1d7a94d29ee"  # bd39eb5's README.md
# v1.757 (row DOC62, review iter-626 should-fix 1): a paragraph on the `--policy FILE` and `--exclude MODEL` that
# both forms of `promote` take ends WORKFLOWS, right after v1.753's paragraph, in the room 5.2 v1.752 left beside
# row DEMO2's. It is no LATER entry, so each byte pin of WORKFLOWS takes it out (ADDED_V1_757), and without_v1_754
# reads through without_v1_757, so without_v1_753 still finds v1.753's paragraph last and workflow_paragraphs still
# ends with v1.748's paragraph on `checks` (tests/test_promote_policy_docs.py checks the paragraph's claims)
PROMOTE_RULES_LEAD_V1_757 = "Both forms of `promote` take `--policy FILE` and `--exclude MODEL`, "
PROMOTE_RULES_BYTES_V1_757 = 333
ADDED_V1_757 = PROMOTE_RULES_BYTES_V1_757 + 2
README_SHA256_V1_754 = "352c885c005f3184c6e4104e1183dea9bc009d176729417aad5d18ac3996e71d"  # 6f1e229's README.md
# v1.758 (row DEMO2, SCOUT iter 620): a sentence on the demo's run lines with items and a `promote --workflow`
# transcript on them end WORKFLOWS, right after v1.757's paragraph, in the room 5.2 v1.752 states for row DEMO2.
# Neither is a LATER entry, so each byte pin of WORKFLOWS takes them out (ADDED_V1_758), and without_v1_757 reads
# through without_v1_758, so it still finds v1.757's paragraph last (tests/test_demo_promote_docs.py checks the
# sentence's claims)
DEMO_PROMOTE_LEAD_V1_758 = "The demo's run lines carry an `item`, "
DEMO_PROMOTE_COMMAND_V1_758 = ("$ model-routing promote --workflow demo_review --workflows demo-run/workflows.json "
                               "--tasks demo-run/workflow-tasks.json --stats demo-run/workflow-stats.json --results "
                               "demo-run/workflow-runs.jsonl --registry demo-run/models.json --current "
                               "demo_extract=demo/atlas-mid,demo_verify=demo/atlas-mid --challenger "
                               "demo_extract=demo/birch-nano,demo_verify=demo/atlas-mid --margin 0.1")
DEMO_PROMOTE_BYTES_V1_758, DEMO_PROMOTE_BLOCK_V1_758 = 454, 1_063   # the sentence; the block from its first fence to its last
ADDED_V1_758 = DEMO_PROMOTE_BYTES_V1_758 + 2 + DEMO_PROMOTE_BLOCK_V1_758 + 2
README_SHA256_V1_757 = "eb2792693a85de5c9042d3010da8da06ef64ed7a2f5372b1f1365bfe1a3b961c"  # 674c7da's README.md
# v1.759 (row CHAIN8): with no combination below its bar `Router.select_workflow` names each reason with its count
# (4.8 v1.759), so v1.752's transcript's error line grows by 24 bytes and its sentence's last clause is restated 24
# bytes shorter, both in place; the section keeps its bytes, so no byte pin of WORKFLOWS changes (GROWN_V1_759 is 0),
# and without_v1_758 reads through without_v1_759, which puts v1.752's two back
# (tests/test_select_workflow_exclude_docs.py checks the restated sentence and transcript)
EXCLUDE_CLAUSE_V1_752 = "the line naming the bar though the exclusion and the check refused all three:"
EXCLUDE_CLAUSE_V1_759 = "the line counting the reasons that refused all three:"
EXCLUDE_ERROR_V1_752 = "error: no combination of workflow 'demo_review' clears its bar 0.8 (3 weighed)"
EXCLUDE_ERROR_V1_759 = ("error: no combination of workflow 'demo_review' is admitted (3 weighed: 2 excluded_model, 1 "
                        "generator)")
GROWN_V1_759 = (len(EXCLUDE_CLAUSE_V1_759) - len(EXCLUDE_CLAUSE_V1_752) + len(EXCLUDE_ERROR_V1_759)
                - len(EXCLUDE_ERROR_V1_752))
README_SHA256_V1_758 = "b2a1605c5f38058d3ba4bc8446c667b50346c80ebc43394177b05289a5b8ce1c"  # 59d0f3a's README.md
# v1.760 (row CHAIN9): `promote --workflow` names the rules' first reason for a refused current (10 v1.760), so
# v1.758's transcript gains CURRENT_REFUSED_LINE_V1_760 right after its `current` line, 32 bytes, and its sentence's
# clause on the unchecked current is restated 32 bytes shorter, both in place; the section keeps its bytes, so no
# byte pin of WORKFLOWS changes (GROWN_V1_760 is 0), and without_v1_759 reads through without_v1_760, which puts
# v1.758's two back (tests/test_promote_current_refused.py checks the restated sentence and transcript)
DEMO_PROMOTE_CLAUSE_V1_758 = ": `promote` does not check the current, though `select-workflow` refuses it as `generator`."
DEMO_PROMOTE_CLAUSE_V1_760 = "; `current_refused` names why `select-workflow` refuses it."
CURRENT_REFUSED_LINE_V1_760 = "current_refused:      generator\n"
DEMO_PROMOTE_CURRENT_V1_758 = "current:              demo_extract=demo/atlas-mid, demo_verify=demo/atlas-mid\n"
GROWN_V1_760 = len(DEMO_PROMOTE_CLAUSE_V1_760) - len(DEMO_PROMOTE_CLAUSE_V1_758) + len(CURRENT_REFUSED_LINE_V1_760)
README_SHA256_V1_759 = "7e3b29c8343937b785bd5c16465495f4ac179ac9b671b93b4c3ec6d970aad3d5"  # 86155f2's README.md
# v1.762 (row DEL3a): one paragraph on the depth cap (DEPTH_LEAD, ADDED_V1_762) between the pair and delegation-follow
# ones of the production section, so without_v1_760 reads through without_v1_762, which takes it out; v1.761 changed
# no README byte, so its README is v1.760's
README_SHA256_V1_761 = "7d0ad4f2bd4c4f94a8acb73c9f824c2b855d5b68cb73ade500f25f2e49793ef5"  # 09d38b9's and c516eba's README.md
# v1.765 (row BATCH1a): model_routing/*.py passes the 11,111 lines `about 10,000` allows, so the package line says
# `about 11,000`, in place and the same length (GROWN_V1_765 is 0), and without_v1_762 reads through without_v1_765,
# which puts v1.764's back; v1.763 and v1.764 changed no README byte, so v1.764's README is v1.762's
PACKAGE_LINE_V1_764 = "- Python 3.10+, standard library only, about 10,000 lines you can read in an afternoon\n"
PACKAGE_LINE_V1_765 = "- Python 3.10+, standard library only, about 11,000 lines you can read in an afternoon\n"
GROWN_V1_765 = len(PACKAGE_LINE_V1_765) - len(PACKAGE_LINE_V1_764)
README_SHA256_V1_764 = "2658b76d75c66f93e9d433104d8650702cd950d2e0172027a050264f21298ea9"  # 960b950's to da57d50's README.md
# v1.771 (row BATCH1g): one paragraph on a batchable task (BATCH_LEAD, ADDED_V1_771) between the scope_tasks and
# prompt-cache ones of the production section, a LATER entry, so the section less LATER keeps its bytes and each pin
# of the whole section or the whole README takes it out; without_v1_765 reads through without_v1_771, which takes
# it out; v1.766 to v1.770 changed no README byte, so v1.770's README is v1.765's
BATCH_LEAD = "A task whose work can wait may set `\"batchable\": true`: "
ADDED_V1_771 = 632 + 2
README_SHA256_V1_770 = "69ec3ed247fdc8ae2d40930a98690f3542a014a82f4c8a02412e916e340a4779"  # b4f08d9's to f5cca99's README.md
def without_v1_771(text):
    """`text` less v1.771's paragraph on a batchable task and its blank line (row BATCH1g), between the scope_tasks
    and prompt-cache paragraphs of the production section; on the README, v1.770's bytes (README_SHA256_V1_770); from
    v1.773 with v1.772's bytes first (without_v1_773, row P2c3)."""
    text = without_v1_773(text)  # v1.773 (row P2c3): v1.772's bytes first
    [batch] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(BATCH_LEAD)]
    assert len(batch.encode("utf-8")) + 2 == ADDED_V1_771 and text.count("\n\n" + batch + "\n\n") == 1
    return text.replace("\n\n" + batch + "\n\n", "\n\n", 1)


def without_v1_765(text):
    """`text` with v1.764's package line (row BATCH1a): `about 11,000 lines` back to `about 10,000 lines`; on the
    README, v1.764's bytes (README_SHA256_V1_764); from v1.771 less the paragraph on a batchable task too
    (without_v1_771, row BATCH1g)."""
    text = without_v1_771(text)
    assert text.count(PACKAGE_LINE_V1_765) == 1 and PACKAGE_LINE_V1_764 not in text
    return text.replace(PACKAGE_LINE_V1_765, PACKAGE_LINE_V1_764, 1)


def without_v1_762(text):
    """`text` less v1.762's paragraph on the depth cap and its blank line (row DEL3a), between the pair and
    delegation-follow paragraphs of the production section; on the README, v1.761's bytes (README_SHA256_V1_761);
    from v1.765 with v1.764's package line too (without_v1_765, row BATCH1a)."""
    text = without_v1_765(text)
    [depth] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(DEPTH_LEAD)]
    assert len(depth.encode("utf-8")) + 2 == ADDED_V1_762 and text.count("\n\n" + depth + "\n\n") == 1
    return text.replace("\n\n" + depth + "\n\n", "\n\n", 1)


def without_v1_760(text):
    """`text` with v1.758's sentence and transcript as v1.759 left them (row CHAIN9): the sentence's clause back to
    DEMO_PROMOTE_CLAUSE_V1_758 and the transcript less CURRENT_REFUSED_LINE_V1_760; on the README, v1.759's bytes
    (README_SHA256_V1_759); from v1.762 less the paragraph on the depth cap too (without_v1_762, row DEL3a)."""
    text = without_v1_762(text)
    new = DEMO_PROMOTE_COMMAND_V1_758 + "\nworkflow:             demo_review\n" + DEMO_PROMOTE_CURRENT_V1_758 + \
        CURRENT_REFUSED_LINE_V1_760
    assert text.count(DEMO_PROMOTE_CLAUSE_V1_760) == 1 and text.count(new) == 1
    assert DEMO_PROMOTE_CLAUSE_V1_758 not in text and text.count(CURRENT_REFUSED_LINE_V1_760) == 1
    text = text.replace(DEMO_PROMOTE_CLAUSE_V1_760, DEMO_PROMOTE_CLAUSE_V1_758, 1)
    return text.replace(new, new[:-len(CURRENT_REFUSED_LINE_V1_760)], 1)


def without_v1_759(text):
    """`text` with v1.752's sentence and transcript as v1.758 left them (row CHAIN8): its last clause back to
    EXCLUDE_CLAUSE_V1_752 and its error line back to EXCLUDE_ERROR_V1_752; on the README, v1.758's bytes
    (README_SHA256_V1_758); from v1.760 with v1.758's sentence and transcript as v1.759 left them too
    (without_v1_760, row CHAIN9)."""
    text = without_v1_760(text)
    new = ", " + EXCLUDE_CLAUSE_V1_759 + "\n\n```text\n" + EXCLUDE_COMMAND_V1_752 + "\n" + EXCLUDE_ERROR_V1_759 + "\n"
    old = ", " + EXCLUDE_CLAUSE_V1_752 + "\n\n```text\n" + EXCLUDE_COMMAND_V1_752 + "\n" + EXCLUDE_ERROR_V1_752 + "\n"
    assert text.count(new) == 1 and text.count(EXCLUDE_ERROR_V1_759) == 1 and EXCLUDE_ERROR_V1_752 not in text
    return text.replace(new, old, 1)


def without_v1_758(text):
    """`text` less v1.758's sentence, its `promote --workflow` transcript and their blank lines (row DEMO2), which
    end WORKFLOWS right before EVIDENCE_HEADING, right after v1.757's paragraph; on the README, v1.757's bytes
    (README_SHA256_V1_757); from v1.759 with v1.752's sentence and transcript as v1.758 left them
    (without_v1_759, row CHAIN8)."""
    text = without_v1_759(text)
    [sentence] = [p for p in paragraphs(text, WORKFLOWS) if p.startswith(DEMO_PROMOTE_LEAD_V1_758)]
    start = text.index("\n\n" + sentence + "\n\n```text\n" + DEMO_PROMOTE_COMMAND_V1_758 + "\n")
    end = text.index("\n```\n\n" + EVIDENCE_HEADING, start) + len("\n```")
    assert text.count(sentence) == 1 and "```text" not in text[start + 2 + len(sentence) + 9:end]
    return text[:start] + text[end:]


def without_v1_757(text):
    """`text` less v1.757's paragraph and the blank line before it (row DOC62), which ends WORKFLOWS right before
    EVIDENCE_HEADING, right after v1.753's paragraph; on the README, v1.754's bytes (README_SHA256_V1_754), which
    v1.755 and v1.756 kept; from v1.758 less the sentence and transcript after it too (without_v1_758, row
    DEMO2)."""
    text = without_v1_758(text)
    found = paragraphs(text, WORKFLOWS)
    assert found[-1].startswith(PROMOTE_RULES_LEAD_V1_757) and found[-2].startswith(RULES_LEAD_V1_753)
    cut = "\n\n" + found[-1] + "\n\n" + EVIDENCE_HEADING
    assert text.count(cut) == 1
    return text.replace(cut, "\n\n" + EVIDENCE_HEADING, 1)


def without_v1_754(text):
    """`text` with v1.748's paragraph on `checks` as v1.753 left it (row DOC61): less CLAUSE_V1_754 and with its
    pointer back to POINTER_V1_748, and from v1.757 less the paragraph that ends WORKFLOWS (without_v1_757, row
    DOC62); on the README, v1.753's bytes (README_SHA256_V1_753)."""
    text = without_v1_757(text)
    [checks] = [p for p in paragraphs(text, WORKFLOWS) if p.startswith(CHECKS_LEAD_V1_748)]
    assert checks.count(CLAUSE_AFTER_V1_754 + CLAUSE_V1_754) == 1 and checks.endswith(" " + POINTER_V1_754)
    old = checks.replace(CLAUSE_V1_754, "", 1)[:-len(POINTER_V1_754)] + POINTER_V1_748
    assert text.count("\n\n" + checks + "\n\n") == 1
    return text.replace("\n\n" + checks + "\n\n", "\n\n" + old + "\n\n", 1)


def without_v1_753(text):
    """`text` less v1.753's paragraph and the blank line before it (row DOC60), which ends WORKFLOWS right before
    EVIDENCE_HEADING, right after v1.752's transcript, with v1.748's paragraph as v1.753 left it (without_v1_754, row
    DOC61); on the README, v1.752's bytes (README_SHA256_V1_752)."""
    text = without_v1_754(text)
    found = paragraphs(text, WORKFLOWS)
    assert found[-1].startswith(RULES_LEAD_V1_753) and found[-2].startswith("```text\n" + EXCLUDE_COMMAND_V1_752 + "\n")
    cut = "\n\n" + found[-1] + "\n\n" + EVIDENCE_HEADING
    assert text.count(cut) == 1
    return text.replace(cut, "\n\n" + EVIDENCE_HEADING, 1)


def without_v1_752(text):
    """`text` less v1.752's sentence and transcript and the blank line before each (row DOC59b), which end WORKFLOWS
    right before EVIDENCE_HEADING once v1.753's paragraph after them is out (without_v1_753, row DOC60); on the
    README, v1.751's bytes (README_SHA256_V1_751)."""
    text = without_v1_753(text)
    found = paragraphs(text, WORKFLOWS)
    assert found[-2].startswith(EXCLUDE_LEAD_V1_752) and found[-1].startswith("```text\n" + EXCLUDE_COMMAND_V1_752 + "\n")
    cut = "\n\n" + found[-2] + "\n\n" + found[-1] + "\n\n" + EVIDENCE_HEADING
    assert text.count(cut) == 1
    return text.replace(cut, "\n\n" + EVIDENCE_HEADING, 1)


def workflow_paragraphs(text):
    """WORKFLOWS's paragraphs less v1.752's sentence and transcript (row DOC59b) and, from v1.753, the paragraph after
    them (row DOC60): the paragraphs it held to v1.751, v1.748's on `checks` last."""
    return paragraphs(without_v1_752(text), WORKFLOWS)
# v1.731 (row PRICE1d): the sentence on `prices --check` and its transcript, on the packaged prices, end the section,
# right after the delegation-follow paragraph (v1.690). A transcript holds blank lines, so neither is a LATER entry:
# each byte pin of the section, or of the section less LATER, takes them out (ADDED_V1_731), as v1.725's did, and
# tests/test_prices_check_docs.py checks the sentence's claims
PRICES_LEAD_V1_731 = "A scheduled job can check the prices themselves: "
PRICES_COMMAND_V1_731 = "$ model-routing prices --check --today 2026-11-29"
PRICES_BYTES_V1_731, PRICES_BLOCK_V1_731 = 562, 162   # 468 bytes until review iter-598 should-fix 1 and 2
ADDED_V1_731 = PRICES_BYTES_V1_731 + 2 + PRICES_BLOCK_V1_731 + 2
# v1.733 (row PRICE1e): the sentence names the price end dates the command reads from v1.733, and the transcript
# moves to 2026-11-21, the last day the packaged prices list none, its last line v1.733's, so both grow in place
# and each byte pin that takes out ADDED_V1_731 takes out GROWN_V1_733 too
PRICES_COMMAND_V1_733 = "$ model-routing prices --check --today 2026-11-21"
PRICES_GROWN_V1_733, PRICES_BLOCK_GROWN_V1_733 = 136, 9
GROWN_V1_733 = PRICES_GROWN_V1_733 + PRICES_BLOCK_GROWN_V1_733
# v1.773 (row P2c3, 5.2 v1.773): the `openai/gpt-5.6-sol` row at its page's 5 and 30, read on 2026-12-02 with no end
# date (9 v1.773). The `prices --check` sentence's last clause is restated in the same bytes and its transcript's day
# moves to 2026-12-02, the same length, so the production section keeps its bytes (GROWN_V1_773 is 0); in `## What the
# public evidence says (October 2026)` the cost table gives that model a row of its own, its capability cell is 5 / 30,
# the two sentences that date the tables' prices name its day, and its pricing note is dropped, so the README is
# CUT_V1_773 bytes shorter; without_v1_771 reads through without_v1_773, which puts v1.772's README back, so every
# older pin reads v1.772's bytes; v1.772 changed no README byte, so v1.772's README is v1.771's
PRICES_COMMAND_V1_773 = "$ model-routing prices --check --today 2026-12-02"
PRICES_CLAUSE_V1_733 = "`openai/gpt-5.6-sol`, stated valid through 2026-11-21, is listed from 2026-11-22 ("
PRICES_CLAUSE_V1_773 = "`openai/gpt-5.6-sol`, read on 2026-12-02, which has no end date, from 2027-03-03 ("
GROWN_V1_773 = (len(PRICES_CLAUSE_V1_773) - len(PRICES_CLAUSE_V1_733)
                + len(PRICES_COMMAND_V1_773) - len(PRICES_COMMAND_V1_733))
SWAPS_V1_773 = (  # (v1.772's bytes, v1.773's), in README order
    (PRICES_CLAUSE_V1_733, PRICES_CLAUSE_V1_773),
    ("```text\n" + PRICES_COMMAND_V1_733 + "\nregistry: the packaged models.json\ntoday:    2026-11-21\n",
     "```text\n" + PRICES_COMMAND_V1_773 + "\nregistry: the packaged models.json\ntoday:    2026-12-02\n"),
    ("(vendor list prices, 2026-10-29):\n",
     "(vendor list prices, read on 2026-10-29 and, for `openai/gpt-5.6-sol`, on 2026-12-02):\n"),
    ("| anthropic/claude-opus-5.5, openai/gpt-5.6-sol | 0.015000 | 150.00 |\n",
     "| anthropic/claude-opus-5.5 | 0.015000 | 150.00 |\n| openai/gpt-5.6-sol | 0.019500 | 195.00 |\n"),
    ("from `models.json` (2026-10-29), and the three",
     "from `models.json` (2026-10-29, and 2026-12-02 for the `openai/gpt-5.6-sol` price), and the three"),
    ("| openai/gpt-5.6-sol | openai | 4 / 20 | 1.05M |", "| openai/gpt-5.6-sol | openai | 5 / 30 | 1.05M |"),
    ("at 20 in and 75 out\n\n- gpt-5.6-sol: promotional price, stated through at least 2026-11-21; its `models.json` "
     "row sets `price_valid_until`, so from 2026-11-22, until the row is refreshed, a `select` or `delegate` that can "
     "use its price, or an `evaluate` that prices its token counts, prints a warning on stderr\n\n- grok-4.7: ",
     "at 20 in and 75 out\n\n- grok-4.7: "),
)
CUT_V1_773 = 163
README_SHA256_V1_772 = "ba29da1d77ad473a080615e2f8ed97c28abccdff3ee89d58f51cfafd2382867d"  # 044f2d5's to d1fae32's README.md


# v1.774 (row PRICE2, part PRICE2a, 9 v1.774): `openai/gpt-6-sol`, `openai/gpt-5.6-terra`, `openai/gpt-5.6-sol` and
# `openai/gpt-5.6-luna` carry their pages' 272K tier, and the pricing notes gain one note each, the gpt-6-astra note's
# words at the row's tier, in the file's row order (gpt-6-sol before gpt-6-astra, the three GPT-5.6 rows after it), so
# the README is ADDED_V1_774 bytes longer; without_v1_773 reads through without_v1_774, which puts v1.773's README back
NOTE_V1_774 = ("prompts over 272K input tokens are billed at 2x input and 1.5x output, and its `models.json` row prices "
               "them as a tier over 272,000 input tokens at ")
SWAPS_V1_774 = (  # (v1.773's bytes, v1.774's), in README order
    ("a tier over 100,000 input tokens\n\n- gpt-6-astra: ",
     "a tier over 100,000 input tokens\n\n- gpt-6-sol: " + NOTE_V1_774 + "4 in and 15 out\n\n- gpt-6-astra: "),
    ("at 20 in and 75 out\n\n- grok-4.7: ",
     "at 20 in and 75 out\n\n- gpt-5.6-terra: " + NOTE_V1_774 + "4 in and 18 out\n\n- gpt-5.6-sol: " + NOTE_V1_774
     + "10 in and 45 out\n\n- gpt-5.6-luna: " + NOTE_V1_774 + "0.4 in and 1.8 out\n\n- grok-4.7: "),
)
ADDED_V1_774 = sum(len(new) - len(old) for old, new in SWAPS_V1_774)
README_SHA256_V1_773 = "a4ad7f4a7e3d449cabcb93bf8a9ac7c6d55d76c7aed8f5b79f087822a6ae3631"  # d9111e7's to 1369b13's README.md


# v1.776 (row PRICE2, part PRICE2b, 9 v1.776): `openai/gpt-6.1-sol` and `openai/gpt-6-luna`, the registry pair's two
# rows, carry their pages' 272K tier too, and the pricing notes gain one note each, worded as v1.774's, in the file's
# row order (gpt-6.1-sol before gpt-6-sol, gpt-6-luna between gpt-6-astra and gpt-5.6-terra), so the README is
# ADDED_V1_776 bytes longer; without_v1_774 reads through without_v1_776, which puts v1.775's README back
SWAPS_V1_776 = (  # (v1.775's bytes, v1.776's), in README order
    ("a tier over 100,000 input tokens\n\n- gpt-6-sol: ",
     "a tier over 100,000 input tokens\n\n- gpt-6.1-sol: " + NOTE_V1_774 + "4 in and 15 out\n\n- gpt-6-sol: "),
    ("at 20 in and 75 out\n\n- gpt-5.6-terra: ",
     "at 20 in and 75 out\n\n- gpt-6-luna: " + NOTE_V1_774 + "0.2 in and 0.75 out\n\n- gpt-5.6-terra: "),
)
ADDED_V1_776 = sum(len(new) - len(old) for old, new in SWAPS_V1_776)
README_SHA256_V1_775 = "9f73dc3be9f04e6bc1be48e3ea4a37f08a296e96fb6aa49830d68ebe7e4d00ff"  # f379f18's to eec0427's README.md


# v1.777 (row P3, part P3d, 9 and 10 v1.777): every bundled row states `price_as_of` 2026-12-03, the day its page was
# read again, so the `prices --check` clause, its transcript's day and the two sentences that date the tables' prices
# are restated, each in its bytes, and the README keeps its length; without_v1_776 reads through without_v1_777, which
# puts v1.776's README back
PRICES_COMMAND_V1_777 = "$ model-routing prices --check --today 2026-12-03"
SWAPS_V1_777 = (  # (v1.776's bytes, v1.777's), in README order
    ("the packaged prices, read on 2026-10-29, are stale from 2027-01-28, and the price of " + PRICES_CLAUSE_V1_773,
     "the packaged prices, each row read from its own page on 2026-12-03 and none with an end date, are stale from "
     "2027-03-04, their 91st day, and before it none is listed ("),
    ("```text\n" + PRICES_COMMAND_V1_773 + "\nregistry: the packaged models.json\ntoday:    2026-12-02\n",
     "```text\n" + PRICES_COMMAND_V1_777 + "\nregistry: the packaged models.json\ntoday:    2026-12-03\n"),
    ("(vendor list prices, read on 2026-10-29 and, for `openai/gpt-5.6-sol`, on 2026-12-02):\n",
     "(vendor list prices, each of the twelve rows read from its vendor page on 2026-12-03):\n"),
    ("from `models.json` (2026-10-29, and 2026-12-02 for the `openai/gpt-5.6-sol` price), and the three",
     "from `models.json` (all twelve rows, each read from its vendor page on 2026-12-03), and the three"),
)
README_SHA256_V1_776 = "834c2c191c1d9954fe9f1a654a29b3fc72ec5baab47d6377d25a20719beabdb9"  # 3877609's to 9f9bdd5's README.md


SWAPS_V1_779 = (  # (v1.778's bytes, v1.779's), in README order (row BATCH1h)
    ("the bundled file gives batch rates on three Anthropic rows only, so until other rows carry them a batchable task "
     "weighs those three at batch rates against the rest at standard ones",
     "the bundled file gives batch rates on four Anthropic rows only, so until other rows carry them a batchable task "
     "weighs those four at batch rates against the others at standard ones"),
)
README_SHA256_V1_778 = "aec745c1544acb99f3b052f93e28b3596d2cbed5e8a56340a82032cd6ddb2845"  # baaf937's to fdfff15's README.md


SWAPS_V1_780 = (  # (v1.779's bytes, v1.780's), in README order (row BATCH1j)
    ("the bundled file gives batch rates on four Anthropic rows only, so until other rows carry them a batchable task "
     "weighs those four at batch rates against the others at standard ones",
     "the bundled file gives batch rates on four Anthropic rows and grok-4.7, so until OpenAI rows carry them a "
     "batchable task weighs the five at batch rates, the other seven at standard"),
)
README_SHA256_V1_779 = "a8cdcf9a5631030141fbca213ce03360880f6446662a7c32e6c3f9378d7321bd"  # ff8e176's to a715ba3's README.md


SWAPS_V1_781 = (  # (v1.780's bytes, v1.781's), in README order (row P3f)
    ("the bundled file gives batch rates on four Anthropic rows and grok-4.7, so until OpenAI rows carry them a "
     "batchable task weighs the five at batch rates, the other seven at standard",
     "the bundled file gives batch rates on five Anthropic rows and grok-4.7, so until OpenAI rows carry them a "
     "batchable task weighs the six at batch rates, the seven others at standard"),
    ("(vendor list prices, each of the twelve rows read from its vendor page on 2026-12-03):\n",
     "(vendor list prices, each of the thirteen rows read from its vendor page on 2026-12-03):\n"),
    ("| openai/gpt-5.6-sol | 0.019500 | 195.00 |\n",
     "| openai/gpt-5.6-sol | 0.019500 | 195.00 |\n| anthropic/claude-fable-5.2 | 0.030000 | 300.00 |\n"),
    ("from `models.json` (all twelve rows, each read from its vendor page on 2026-12-03), and the three",
     "from `models.json` (all thirteen rows, each read from its vendor page on 2026-12-03), and the three"),
    ("| xai/grok-4.7 | xai | 2 / 6 | 500K | 28.79 (#9 of 12) | 1722 (#4 of 12) | 1.8 (#6 of 10) |\n",
     "| xai/grok-4.7 | xai | 2 / 6 | 500K | 28.79 (#9 of 12) | 1722 (#4 of 12) | 1.8 (#6 of 10) |\n"
     "| anthropic/claude-fable-5.2 | anthropic | 8 / 40 | 1M | not listed | not listed | not listed |\n"),
)
ADDED_V1_781 = sum(len(new) - len(old) for old, new in SWAPS_V1_781)  # the two table rows and the two `thirteen`s
README_SHA256_V1_780 = "5c200ac44a7117444cc70a4d1d11e75cde1064ccd352be2fcdf64399acdcdb71"  # 0a7510f's README.md


SWAPS_V1_782 = (  # (v1.781's bytes, v1.782's), in README order (row P3g)
    ("the bundled file gives batch rates on five Anthropic rows and grok-4.7, so until OpenAI rows carry them a "
     "batchable task weighs the six at batch rates, the seven others at standard",
     "the bundled file gives batch rates on five Anthropic rows and grok-4.7, so until OpenAI rows carry them a "
     "batchable task weighs the six at batch rates, the eight others at standard"),
    ("(vendor list prices, each of the thirteen rows read from its vendor page on 2026-12-03):\n",
     "(vendor list prices, each of the fourteen rows read from its vendor page on 2026-12-03):\n"),
    ("| anthropic/claude-sonnet-5.5, openai/gpt-6.1-sol, openai/gpt-6-sol | 0.007500 | 75.00 |\n",
     "| anthropic/claude-sonnet-5.5, openai/gpt-6.1-sol, openai/gpt-6-sol, openai/gpt-6.2-sol | 0.007500 | 75.00 |\n"),
    ("from `models.json` (all thirteen rows, each read from its vendor page on 2026-12-03), and the three",
     "from `models.json` (all fourteen rows, each read from its vendor page on 2026-12-03), and the three"),
    ("| anthropic/claude-fable-5.2 | anthropic | 8 / 40 | 1M | not listed | not listed | not listed |\n",
     "| anthropic/claude-fable-5.2 | anthropic | 8 / 40 | 1M | not listed | not listed | not listed |\n"
     "| openai/gpt-6.2-sol | openai | 2 / 10 | 1.05M | not listed | not listed | not listed |\n"),
    ("input tokens\n\nWhat this does and does not tell you:\n",
     "input tokens\n\n- gpt-6.2-sol: prompts over 272K input tokens are billed at 2x input and 1.5x output, and its "
     "`models.json` row prices them as a tier over 272,000 input tokens at 4 in and 15 out\n\n"
     "What this does and does not tell you:\n"),
)
ADDED_V1_782 = sum(len(new) - len(old) for old, new in SWAPS_V1_782)  # the cost-table name, two rows and a note
README_SHA256_V1_781 = "f91ff63ca11e298a0682f33661290183961a86830ee31aaa0c96011ed70af46d"  # 148123e's README.md


SWAPS_V1_783 = (  # (v1.782's bytes, v1.783's), in README order (row P3h)
    ("the bundled file gives batch rates on five Anthropic rows and grok-4.7, so until OpenAI rows carry them a "
     "batchable task weighs the six at batch rates, the eight others at standard",
     "the bundled file gives batch rates on five Anthropic rows and grok-4.7, so until OpenAI rows carry them a "
     "batchable task weighs those six at batch rates, the ten others at standard"),
    ("(vendor list prices, each of the fourteen rows read from its vendor page on 2026-12-03):\n",
     "(vendor list prices, each of the sixteen rows read from its vendor page on 2026-12-03):\n"),
    ("| openai/gpt-5.6-luna | 0.000780 | 7.80 |\n",
     "| openai/gpt-5.6-luna | 0.000780 | 7.80 |\n| openai/gpt-6.1-terra | 0.003750 | 37.50 |\n"),
    ("| anthropic/claude-fable-5.2 | 0.030000 | 300.00 |\n",
     "| anthropic/claude-fable-5.2, openai/gpt-6.2-astra | 0.030000 | 300.00 |\n"),
    ("from `models.json` (all fourteen rows, each read from its vendor page on 2026-12-03), and the three",
     "from `models.json` (all sixteen rows, each read from its vendor page on 2026-12-03), and the three"),
    ("| openai/gpt-6.2-sol | openai | 2 / 10 | 1.05M | not listed | not listed | not listed |\n",
     "| openai/gpt-6.2-sol | openai | 2 / 10 | 1.05M | not listed | not listed | not listed |\n"
     "| openai/gpt-6.2-astra | openai | 8 / 40 | 1.05M | not listed | not listed | not listed |\n"
     "| openai/gpt-6.1-terra | openai | 1 / 5 | 1.05M | not listed | not listed | not listed |\n"),
    ("tier over 272,000 input tokens at 4 in and 15 out\n\nWhat this does and does not tell you:\n",
     "tier over 272,000 input tokens at 4 in and 15 out\n\n"
     "- gpt-6.2-astra: prompts over 272K input tokens are billed at 2x input and 1.5x output, and its `models.json` row "
     "prices them as a tier over 272,000 input tokens at 16 in and 60 out\n\n"
     "- gpt-6.1-terra: prompts over 272K input tokens are billed at 2x input and 1.5x output, and its `models.json` row "
     "prices them as a tier over 272,000 input tokens at 2 in and 7.5 out\n\n"
     "What this does and does not tell you:\n"),
)
ADDED_V1_783 = sum(len(new) - len(old) for old, new in SWAPS_V1_783)  # two cost-table names, two rows and two notes
README_SHA256_V1_782 = "3c0e9ba28df639dbd9ee71f08f26fa486e8dbb6765bd9709c8bfac15a043635c"  # 257d080's README.md
# v1.804 (row BUDGET2d2, the last part of BUDGET2d and BUDGET2): one paragraph on the shipped rate limits (RATE_LEAD,
# ADDED_V1_804) right after the one on a budget's estimate in the production section, a LATER entry, so the section
# less LATER keeps its bytes and each pin of the whole section or the whole README takes it out; without_v1_783
# reads through without_v1_804, which takes it out; v1.784 to v1.803 changed no README byte, so v1.803's README is
# v1.783's
RATE_LEAD = "A `RateLimiter(limits, batch_share=0.5, window_s=60.0)`, "
ADDED_V1_804 = 1_204 + 2
README_SHA256_V1_803 = "02cafa22f2acda2c4b5efdc8cf4157410e56592c2b9e9244421f5cccb0bacdef"  # 0b27fb3's to dee13cf's README.md
# v1.807 (row CACHE6, part CACHE6b): one paragraph on the four untiered Anthropic rows' cache prices (CACHE_PRICES_LEAD,
# ADDED_V1_807) right after the capability table's Sources line, outside the production section; without_v1_804 reads
# through without_v1_807, which takes it out; v1.805 and v1.806 changed no README byte, so v1.806's README is v1.804's
CACHE_PRICES_LEAD = "Cache prices (a row's `price_cached_in` and `price_cache_write` in `models.json`, "
ADDED_V1_807 = 881 + 2
README_SHA256_V1_806 = "a4626681c777c8bf6f7f80140642126685c58b65a6508ce1c8a9659d524b9f7b"  # a818174's to 450d801's README.md
# v1.820 (row DOC67): v1.804's paragraph on the rate limits restated in place for v1.810 to v1.818, its words
# from "raises `RateLimited`" through its pointer (SWAP_V1_820, GROWN_V1_820); without_v1_807 and without_later
# read through without_v1_820, which puts v1.804's words back, so LATER's sixteenth entry keeps v1.804's bytes as
# the record of what was added; v1.808 to v1.819 changed no README byte, so v1.819's README is v1.807's
SWAP_V1_820 = (
    ('raises `RateLimited`. `.call_pair`, and `.call_delegated` given a `harness`, reserve one request of '
     'each side per pair run whatever the harness sends. A limit shared by many processes still needs a '
     "gateway or the provider's own (`DESIGN.md` 4.6, 7 and 8.1)."),
    ("raises `RateLimited` with the call's `.call_id`; under a monitor it writes a throttle record, which "
     '`report(..., rate_limited=True)` counts as `rate_limited_calls`, per task after `model-routing '
     "report`'s table too. A `ProviderError` with `status` 429 from a provider call the executor makes "
     'closes that model in the limiter for its `retry_after` seconds, else `close_s`, at most '
     '`max_close_s`, so later calls move past it until then. `.call_pair`, and `.call_delegated` given a '
     '`harness`, reserve one request of each side per pair run, both or neither, whatever the harness '
     'sends; with `harness_reserves=True` the harness instead gets `reserve(side, tokens)` to reserve '
     'each side call it makes; a refusal is raised into it, and one it lets out moves the call on as a '
     'provider error does, in no `rate_limited_calls`. A limit shared by many processes still needs a '
     "gateway or the provider's own (`DESIGN.md` 4.6, 6, 7, 8.1, 8.3 and 10)."))
GROWN_V1_820 = len(SWAP_V1_820[1].encode("utf-8")) - len(SWAP_V1_820[0].encode("utf-8"))
README_SHA256_V1_819 = "587ea25155a534e269f19a2e3199b97bdc1a153125c388edaaa7741321056468"  # 9140dbc's to b97e528's README.md
# v1.824 (row E28b): one sentence on the RouterBench replay under a request limit (ROUTERBENCH_LIMIT_LEAD,
# ADDED_V1_824) between `### RouterBench`'s baselines table and its `Reading it:`, in the evidence section;
# without_v1_820 reads through without_v1_824, which takes it out; v1.821 to v1.823 changed no README byte, so
# v1.823's README is v1.820's
ROUTERBENCH_LIMIT_LEAD = "Under a request limit, one seed's replay through the executor "
ADDED_V1_824 = 264 + 2
README_SHA256_V1_823 = "abd766c1fe38f4d10ad4d9a43d07ede599da94a3e63c735a49a8dac435b8ed93"  # b5a05c9's to ec1f39f's README.md
# v1.832 (row E28d): the evidence section's sentence on the `evidence` workflow names RouterBench among its reruns,
# counts 15 results files and drops its reason for leaving RouterBench out, and `### RouterBench`'s Regenerate line
# gives about 11 seconds (SWAPS_V1_832, GROWN_V1_832); without_v1_824 reads through without_v1_832, which puts
# v1.831's words back; v1.825 to v1.831 changed no README byte, so v1.831's README is v1.824's
SWAPS_V1_832 = (
    ("reruns the regenerate commands of the AutoBench, ",
     "reruns the regenerate commands of the RouterBench, AutoBench, "),
    ("fails if one of the 14 results files those commands write changes by a byte; RouterBench is left out of it, "
     "since its source is a 99,567,659-byte pickle that needs pandas and its evaluate step takes about 70 seconds.",
     "fails if one of the 15 results files those commands write changes by a byte."),
    ("Regenerate (about 70 seconds for the evaluate step on one laptop core; ",
     "Regenerate (about 11 seconds for the evaluate step on one laptop core; "))
GROWN_V1_832 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_832)
README_SHA256_V1_831 = "f628bda3e84e91564f77b878235f9cb5a1f9239d639ef0dc26cc954e7ae91ae4"  # 65aefbe's to 253dd57's README.md
# v1.850 (row DOC70): one paragraph on the health rule (HEALTH_LEAD, ADDED_V1_850) right after the one on rate limits
# in the production section, and the package line says `about 12,000` (PACKAGE_LINE_V1_850, in place and the same
# length); without_v1_832 reads through without_v1_850, which puts v1.849's bytes back; v1.833 to v1.849 changed no
# README byte, so v1.849's README is v1.832's
HEALTH_LEAD = "Off by default, `Executor(..., open_after_errors=N, open_for_s=60.0)` opens a model "
ADDED_V1_850 = 508 + 2
PACKAGE_LINE_V1_850 = "- Python 3.10+, standard library only, about 12,000 lines you can read in an afternoon\n"
README_SHA256_V1_849 = "4d3307f7658cca72e1a364be45f36ba0df0c0c99cca3ceb8e286b26ec6642d33"  # 351b2ac's to 4ac130e's README.md
# v1.851 (row T115): for room the paragraph on rate limits drops three clauses DESIGN states, and the one on the health
# rule says it holds for that executor alone and when a call's trial goes back (SWAPS_V1_851, GROWN_V1_851, in place);
# without_v1_850 reads through without_v1_851, which puts v1.850's bytes back
SWAPS_V1_851 = (
    ("a refused shadow is shed, a procedure's refused model call is raised into its function, and a call whose last",
     "a refused shadow is shed, and a call whose last"),
    ("counts as `rate_limited_calls`, per task after `model-routing report`'s table too. A `ProviderError`",
     "counts as `rate_limited_calls`. A `ProviderError`"),
    ("`.call_pair`, and `.call_delegated` given a `harness`, reserve one request of each side per pair run, both or "
     "neither, whatever the harness sends; with `harness_reserves=True` the harness instead gets `reserve(side, tokens)` "
     "to reserve each side call it makes; a refusal is raised into it, and one it lets out moves the call on as a "
     "provider error does, in no `rate_limited_calls`. A limit shared",
     "A pair run reserves one request of each side, both or neither, or with `harness_reserves=True` its harness "
     "reserves each side call by `reserve(side, tokens)`. A limit shared"),
    ("opens a model after N `ProviderError`s in a row: a route starting",
     "opens a model after N `ProviderError`s in a row, for that executor alone: a route starting"),
    ("and a shadow on it is shed; then one trial at a time: an answer closes it",
     "and a shadow on it is shed; then one call at a time takes its trial, given back if no provider call on it "
     "follows: an answer closes it"))
GROWN_V1_851 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_851)
README_SHA256_V1_850 = "93f4bb71067f1c3a16a850817abcdd651945377d1f41af6aa2a3fe05a23cb16a"  # 60db96c's to 137f14f's README.md
# v1.852 (row T116): the pair sentence says the harness is given `reserve(side, tokens)` and must call it, and the
# health paragraph's give-back clause goes in parentheses (SWAPS_V1_852, GROWN_V1_852, in place); without_v1_851
# reads through without_v1_852, which puts v1.851's bytes back
SWAPS_V1_852 = (
    ("or with `harness_reserves=True` its harness reserves each side call by `reserve(side, tokens)`. A limit shared",
     "or with `harness_reserves=True` its harness is given `reserve(side, tokens)` and must call it before each side "
     "call. A limit shared"),
    ("then one call at a time takes its trial, given back if no provider call on it follows: an answer closes it",
     "then one call at a time takes its trial (given back if no provider call on it follows): an answer closes it"))
GROWN_V1_852 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_852)
README_SHA256_V1_851 = "053d967e420616b79612f91eb87d16504f61eef33ac2b90a06992e1e7071cf67"  # d019411's README.md

# v1.869 (row DOC72): for room, five paragraphs of the production section drop clauses DESIGN states, on variant
# options, shadows and their records, pins and drift, and two pointers name one more subsection each (SWAPS_V1_869,
# GROWN_V1_869, in place;
# tests/test_readme_room_v1_869.py); without_v1_852 reads through without_v1_869, which puts v1.868's bytes back
SWAPS_V1_869 = (
    ("when your endpoint names the model otherwise (`DESIGN.md` 4.1 and 5.2). A variant's `provider_options`, "
     "for example `{\"reasoning_effort\": \"high\"}`, are sent on each call of that route, and "
     "`OpenAICompatibleProvider` adds them to the request body after `model` and `messages` (`DESIGN.md` 6 and "
     "7). On public data,",
     "when your endpoint names the model otherwise; it also sends a variant's `provider_options` with its calls "
     "(`DESIGN.md` 4.1, 5.2, 6 and 7). On public data,"),
    ("never fails the call. The draw comes from `Executor(..., random=...)`, so a test can fix it. A call the "
     "shadow route's model answered sends none; a procedure whose `model` is that route still does. Each "
     "shadow",
     "never fails the call. Each shadow"),
    ("spend on its own. `report` counts a shadow as a call of its own, while `report --shadow` keeps shadows "
     "out of the routed columns and adds `shadow_calls`, `shadow_failed_calls` and `shadow_cost_usd`. With no",
     "spend on its own. With no"),
    # review iter-777 should-fix 3: `report --shadow` is 10's (v1.611), so the pointer names 10
    ("or end the process (`DESIGN.md` 4.2, 7, 8.1 and 8.3).",
     "or end the process (`DESIGN.md` 4.2, 7, 8.1, 8.3 and 10)."),
    ("compare the two routes on the same production calls, naming the rows file's hash with `--dataset-sha256` "
     "once the outcomes file holds the two routes' outcomes from another file too, and with `--routes ROUTED "
     "SHADOW` `evaluate --outcomes` reads them as a complete outcome matrix; a cascade's rows carry "
     "`escalated` and its whole spend, which `calibrate` reads, while `evaluate` refuses them (`DESIGN.md` 8.3 "
     "and 10).",
     # review iter-777 must-fix 1: when `--dataset-sha256` is needed is 4.7's (v1.603), so the pointer names 4.7
     "compare the two routes on the same production calls (`DESIGN.md` 4.7, 8.3 and 10)."),
    ("whatever `allow_below_bar` says, when it is excluded, the generator or of its family, out of scope, "
     "ruled out by the policy's allowed routes or families, its `region` or its `require_zdr`, too slow or of "
     "unknown time under `deny`, inconsistent or of unknown consistency under `min_self_consistency`, when its "
     "context window is too small for the call, or when it is a cascade or procedure whose model is unknown. "
     "One under",
     "whatever `allow_below_bar` says, when one of them rules it out. One under"),
    ("beside `basis` `pinned`. `report --by basis` puts the pinned calls' spend in a row beside the routed "
     "`measured` and `prior` rows, and `report --by pinned_by` gives one row per tag beside `(none)` "
     "(`DESIGN.md` 5.2, 7, 8.1, 8.3 and 10).",
     "beside `basis` `pinned`, so `report --by pinned_by` gives each tag's spend a row (`DESIGN.md` 5.2, 7, "
     "8.1, 8.3 and 10)."),
    ("proof of a change (`DESIGN.md` 8.3 and 10). On a task with `max_p95_ms`, `select --window` holds each "
     "route to the bar on the window's times, and each `drift` row also gives both sides' p95 and a "
     "`latency_flag`, `went_over` or `came_under`. GitHub",
     "proof of a change (`DESIGN.md` 8.3 and 10). GitHub"))
GROWN_V1_869 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_869)
README_SHA256_V1_868 = "8261b0480c6bdbc2120beb123d7c3576b7d99d6ff0ec1e73c9fe1981e57369a6"  # 05318bd's to b835f40's README.md


# v1.870 (row DOC73): the paragraph on rate limits ends with one sentence on the two public request-limit replays
# (SWAPS_V1_870, ADDED_V1_870; tests/test_readme_rate_limit_replays_v1_870.py); without_v1_869 reads through
# without_v1_870, which puts v1.869's bytes back
# review iter-778 should-fix 1 and 2: `success` is the floor, and each limited figure gives its range over the seeds
REPLAYS_V1_870 = (" Two public replays run the executor and `RateLimiter` over every held-out call of seed 0, each "
                  "model the unlimited replay called held to an `rpm_limit` of 50% of its peak there: at bar 0.8 "
                  "`cost_effective`, `success` falls from 0.814 to 0.549 on RouterBench (0.481 to 0.555 over seeds 0 "
                  "to 4), with 27.6% of calls refused whole, and from 0.600 to 0.442 on LLMRouterBench (0.438 to "
                  "0.546), with 29.1%; a refused call counts as wrong, so `success` is a floor, since a caller would "
                  "queue or retry it "
                  "([RouterBench](evidence/routerbench/RESULTS.md#under-a-request-limit), "
                  "[LLMRouterBench](evidence/llmrouterbench/RESULTS.md#under-a-request-limit)).")
RATE_END_V1_869 = "service-and-keep-batch-work-off-online-works-limits))."
SWAPS_V1_870 = ((RATE_END_V1_869, RATE_END_V1_869 + REPLAYS_V1_870),)
ADDED_V1_870 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_870)
README_SHA256_V1_869 = "343d7b6badd07e67c925e7ceeefe9e4db20a776783cf946cebd8993474afe440"  # 1a04a77's README.md


# v1.872 (row DOC76): the paragraph on rate limits names a 503's close beside the 429's, and that one naming no time
# closes nothing (DESIGN 7 v1.871; SWAPS_V1_872, ADDED_V1_872; tests/test_readme_503_close_v1_872.py); without_v1_870
# reads through without_v1_872, which puts v1.871's bytes back
CLOSE_V1_871 = "at most `max_close_s`, so later calls move past it until then."
CLOSE_V1_872 = ("at most `max_close_s`, so later calls move past it until then; one with `status` 503 closes it for its "
                "`retry_after` seconds, at most `max_close_s`, and a 503 naming no time closes nothing.")
SWAPS_V1_872 = ((CLOSE_V1_871, CLOSE_V1_872),)
ADDED_V1_872 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_872)
README_SHA256_V1_871 = "b13d206cdc197c18dc50155448ecd702453309531aec494d9bc8e0add4546def"  # c15d4f4's to d06d8db's README.md (v1.870's; v1.871 changed no README byte)


# v1.875 (row BUDGET7b, the last part of row BUDGET7): the paragraph on rate limits and the Limitations line name a
# limiter of your own over a store processes share (DESIGN 4.6 v1.873; SWAPS_V1_875, ADDED_V1_875;
# tests/test_readme_limiter_v1_875.py); without_v1_872 reads through without_v1_875, which puts v1.874's bytes back
SHARED_V1_874 = ("A limit shared by many processes still needs a gateway or the provider's own (`DESIGN.md` 4.6, 6, 7, "
                 "8.1, 8.3 and 10).")
SHARED_V1_875 = ("A limit shared by many processes needs a gateway, the provider's own, or a limiter of your own over a "
                 "store they share: any object whose `reserve`, `reserve_all` and `close` keep `RateLimiter`'s contract "
                 "(`DESIGN.md` 4.6, 6, 7, 8.1, 8.3 and 10).")
LIMITS_V1_874 = ("not an alert: a limit shared by many processes needs a gateway or the provider's own ([Running it in "
                 "production](#running-it-in-production)).")
LIMITS_V1_875 = ("not an alert: a limit shared by many processes needs a gateway or the provider's own, or for requests "
                 "and tokens per window a limiter of your own over a store they share ([Running it in "
                 "production](#running-it-in-production)).")
SWAPS_V1_875 = ((SHARED_V1_874, SHARED_V1_875), (LIMITS_V1_874, LIMITS_V1_875))
# the production section's growth: the first swap alone, since the Limitations line is outside the section
ADDED_V1_875 = len(SHARED_V1_875.encode("utf-8")) - len(SHARED_V1_874.encode("utf-8"))
# the whole README's growth: both swaps, the Limitations line's 85 bytes too
GROWN_V1_875 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_875)
README_SHA256_V1_874 = "1307c36d1adbce14e8826d60572e785a32c0b510044714c491fcb4e1e86b1457"  # 0c5e86f's to 0e44f70's README.md (v1.872's; v1.873 and v1.874 changed no README byte)


# v1.885 (row DOC77): the paragraph on the health rule ends with one reading of RouterBench's public outage replay
# (SWAPS_V1_885, ADDED_V1_885; tests/test_readme_outage_replay_v1_885.py); without_v1_875 reads through without_v1_885,
# which puts v1.884's bytes back
OUTAGE_V1_885 = (" A public replay fails every call to the model RouterBench's routes use most for the middle half of "
                 "seed 0's held-out calls: at bar 0.8 `cost_effective`, `success` falls from 0.814 to 0.579 with no "
                 "rule and to 0.570 at `open_after_errors=3`, whose openings outlast the outage, while failed provider "
                 "calls fall from 6,149 to 658; the replay assumes a failed call costs nothing and takes no time, so "
                 "the rule's gain there is the calls it spares "
                 "([RouterBench](evidence/routerbench/RESULTS.md#while-one-model-is-down)).")
HEALTH_END_V1_884 = "provider-health-are-routing-inputs))."
SWAPS_V1_885 = ((HEALTH_END_V1_884, HEALTH_END_V1_884 + OUTAGE_V1_885),)
ADDED_V1_885 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_885)
README_SHA256_V1_884 = "0806bed1027fab90048560e98aee40f657f4f9218886cb3b78230da83b177911"  # 3763023's to 89efd49's README.md (v1.875's; v1.876 to v1.884 changed no README byte)


# v1.886 (row DOC78): v1.885's sentence names bar 0.8 `cost_effective` beside the model it takes down (review iter-799
# nit 1), and one sentence on `.call`'s whole-call `deadline_s` follows it (SWAPS_V1_886, GROWN_V1_886;
# tests/test_readme_deadline_v1_886.py); without_v1_885 reads through without_v1_886, which puts v1.885's bytes back
OUTAGE_V1_886 = (" A public replay fails every call to the model RouterBench's routes use most at bar 0.8 "
                 "`cost_effective` for the middle half of seed 0's held-out calls: `success` falls from 0.814 to 0.579 "
                 "with no rule and to 0.570 at `open_after_errors=3`, whose openings outlast the outage, while failed "
                 "provider calls fall from 6,149 to 658; the replay assumes a failed call costs nothing and takes no "
                 "time, so the rule's gain there is the calls it spares "
                 "([RouterBench](evidence/routerbench/RESULTS.md#while-one-model-is-down)).")
DEADLINE_V1_886 = (" `Executor.call(..., deadline_s=S)` starts no route entry once S seconds have passed on the "
                   "executor's clock and raises as a route that ran out does, naming the entries not started in "
                   "`.deadline_cut`; it logs a deadline record and gives a provider taking `time_left_s`, as "
                   "`OpenAICompatibleProvider` does, the time left.")
SWAPS_V1_886 = ((OUTAGE_V1_885, OUTAGE_V1_886 + DEADLINE_V1_886),)
GROWN_V1_886 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_886)
README_SHA256_V1_885 = "afb506bd0ebad0254ee382a487367fb165ad80e3a1cea4431ebb00b7488877b1"  # 0d3b819's README.md (v1.885's)


# v1.887 (row T130): the deadline sentence's record is a monitor's and it names those not started (review
# iter-801 should-fix 1; SWAPS_V1_887, GROWN_V1_887; tests/test_readme_deadline_record_v1_887.py); without_v1_886
# reads through without_v1_887, which puts v1.886's bytes back
DEADLINE_V1_887 = (" `Executor.call(..., deadline_s=S)` starts no route entry once S seconds have passed on the "
                   "executor's clock and raises as a route that ran out does, naming those not started in "
                   "`.deadline_cut`; a monitor gets a deadline record and a provider taking `time_left_s`, as "
                   "`OpenAICompatibleProvider` does, the time left.")
SWAPS_V1_887 = ((DEADLINE_V1_886, DEADLINE_V1_887),)
GROWN_V1_887 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_887)
README_SHA256_V1_886 = "83679ec329bfef63a1e05628ccb376683ddfa13cddda633d278e46060b3d9ed3"  # 8ad9c57's README.md (v1.886's)


# v1.888 (row T131): the deadline sentence says the deadline stops none started and ties the record to the cut
# (review iter-801 should-fix 2, iter-802 nit 2; SWAPS_V1_888, GROWN_V1_888;
# tests/test_readme_deadline_runs_on_v1_888.py); without_v1_887 reads through without_v1_888, which puts v1.887's
# bytes back
DEADLINE_V1_888 = (" `Executor.call(..., deadline_s=S)` starts no route entry once S seconds have passed, stops "
                   "none started, and raises as a route that ran out does, naming those not started in "
                   "`.deadline_cut`, with a deadline record under a monitor; a provider taking `time_left_s`, as "
                   "`OpenAICompatibleProvider` does, gets the time left.")
SWAPS_V1_888 = ((DEADLINE_V1_887, DEADLINE_V1_888),)
GROWN_V1_888 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_888)
README_SHA256_V1_887 = "41bdf7906e3aa5f93f9f33b293087e68188e802b00460f4c63907bdf1288a4cf"  # f4de323's README.md (v1.887's)


# v1.889 (row DOC79): `## Use it in code`'s list after its first snippet gains one last bullet, on the OpenAI-compatible
# adapter's redaction (DESIGN 6 v1.889; SWAPS_V1_889, ADDED_V1_889; tests/test_readme_redaction_v1_889.py), outside
# `## Running it in production`, so no sum over that section takes it; without_v1_888 reads through without_v1_889,
# which puts v1.888's bytes back
ATTEMPTS_V1_888 = ("- Every attempt, including the failed ones, is logged; if all of them fail it raises `AllModelsFailed` "
                   "with the attempts attached\n")
REDACTION_V1_889 = ("- `OpenAICompatibleProvider` replaces the API key, the base URL password and each base URL query "
                    "value of 8 or more characters with `[redacted]` in every `ProviderError` it raises, in any letter "
                    "case and percent-encoded as the base URL writes it, so no attempt `error` built from one shows "
                    "them\n")
SWAPS_V1_889 = ((ATTEMPTS_V1_888, ATTEMPTS_V1_888 + REDACTION_V1_889),)
ADDED_V1_889 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_889)
README_SHA256_V1_888 = "3b1930e04c57b28da9707fbdfd33b258205e918497d57ff5e2752396d615808d"  # 0552b20's to 0ea87d5's README.md (v1.888's)


# v1.895 (row DOC80): the deadline sentence names the count `report(..., deadline_cut=True)` reads from the
# deadline record (COUNTED_V1_895), and for room the keep_records and record-format paragraphs each drop a clause
# DESIGN 8.2 or 8.1 states (SWAPS_V1_895, GROWN_V1_895, 0 in all; tests/test_readme_deadline_count_v1_895.py);
# without_v1_889 reads through without_v1_895, which puts v1.894's bytes back
KEEP_V1_894 = ", and without a path it raises `ValueError`, as it would keep no record anywhere (`DESIGN.md` 8.2)."
KEEP_V1_895 = ", and without a path it raises `ValueError` (`DESIGN.md` 8.2)."
FORMAT_V1_894 = "a budget record may hold, in the order a record holds them, with its JSON type,"
FORMAT_V1_895 = "a budget record may hold, with its JSON type,"
DEADLINE_V1_895 = (" `Executor.call(..., deadline_s=S)` starts no route entry once S seconds have passed, stops "
                   "none started, and raises as a route that ran out does, naming those not started in "
                   "`.deadline_cut`, with a deadline record under a monitor, which `report(..., deadline_cut=True)` "
                   "counts as `deadline_cut_calls`; a provider taking `time_left_s`, as `OpenAICompatibleProvider` "
                   "does, gets the time left.")
SWAPS_V1_895 = ((KEEP_V1_894, KEEP_V1_895), (FORMAT_V1_894, FORMAT_V1_895), (DEADLINE_V1_888, DEADLINE_V1_895))
GROWN_V1_895 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_895)
COUNTED_V1_895 = len(DEADLINE_V1_895.encode("utf-8")) - len(DEADLINE_V1_888.encode("utf-8"))  # the health paragraph's
README_SHA256_V1_894 = "7731d45c6f8b116aedf469e943b434384936d5fd552c38a27db4768e571e9df2"  # bc4933a's to 93539d9's README.md (v1.889's; v1.890 to v1.894 changed no README byte)

# v1.897 (row DOC81): a paragraph of one sentence on `.call_workflow`'s whole-run deadline follows v1.737's
# paragraph on `Executor.call_workflow` in WORKFLOWS (ADDED_V1_897, with its blank line;
# tests/test_readme_workflow_deadline_v1_897.py). It is no LATER entry, so each byte pin of WORKFLOWS takes it out,
# and without_v1_895 reads through without_v1_897, which puts v1.896's bytes back
WORKFLOW_DEADLINE_V1_897 = ("`Executor.call_workflow(..., deadline_s=S)` holds one deadline for the whole run: "
                            "each step runs its route under it as `.call` runs its own, and a step the deadline "
                            "cuts ends the run as a failed step does (`DESIGN.md` 7).")
ADDED_V1_897 = len(WORKFLOW_DEADLINE_V1_897.encode("utf-8")) + 2
README_SHA256_V1_896 = "97707f74497c432b23a0b1892a5e6201fe0f995ab35fbbcc7e57136a36dbf1c7"  # 1a089e2's to 7ecded0's README.md (v1.895's; v1.896 changed no README byte)

# v1.898 (row DOC82): the deadline sentence's subject names `.call_delegated` with no `harness` beside `.call`
# (WIDENED_V1_898), and for room the health-rule and asyncio paragraphs each drop a clause DESIGN 7 states
# (SWAPS_V1_898, GROWN_V1_898, -33 in all; tests/test_readme_delegated_deadline_v1_898.py); without_v1_897 reads
# through without_v1_898, which puts v1.897's bytes back
TRIAL_V1_897 = ("then one call at a time takes its trial (given back if no provider call on it follows): an answer "
                "closes it")
TRIAL_V1_898 = "then one call at a time takes its trial: an answer closes it"
COROUTINE_END_V1_897 = ", which still runs to its end, writes its records and settles its budget hold (`DESIGN.md` 7)."
COROUTINE_END_V1_898 = ", which still runs to its end (`DESIGN.md` 7)."
DEADLINE_V1_898 = (" `Executor.call(..., deadline_s=S)`, or `.call_delegated` with no `harness` (refused beside one), "
                   "starts no route entry once S seconds have passed, stops none started, and raises as a route that "
                   "ran out does, naming those not started in `.deadline_cut`, with a deadline record under a monitor, "
                   "which `report(..., deadline_cut=True)` counts as `deadline_cut_calls`; a provider taking "
                   "`time_left_s`, as `OpenAICompatibleProvider` does, gets the time left.")
SWAPS_V1_898 = ((TRIAL_V1_897, TRIAL_V1_898), (COROUTINE_END_V1_897, COROUTINE_END_V1_898),
                (DEADLINE_V1_895, DEADLINE_V1_898))
GROWN_V1_898 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_898)
WIDENED_V1_898 = len(DEADLINE_V1_898.encode("utf-8")) - len(DEADLINE_V1_895.encode("utf-8"))  # the health paragraph's
README_SHA256_V1_897 = "03a89855d8f873de72e13b6b31a172b814faede4598bc87a857005d26d83efca"  # 9b12b97's README.md (v1.897's)


# v1.900 (row DEADLINE6b): the package line says about 13,000 lines (PACKAGE_LINE_V1_900), since the code took
# model_routing/*.py to 12,514 lines, past the 12,500 that rounds to 12,000 (tests/test_health_readme.py);
# without_v1_898 reads through without_v1_900, which puts v1.899's bytes back (README_SHA256_V1_899)
PACKAGE_LINE_V1_900 = "- Python 3.10+, standard library only, about 13,000 lines you can read in an afternoon\n"
README_SHA256_V1_899 = "801ee887b14587dd1eae4e7f0d0b2ee2ffd4374c6e49c93a3c25f2bbf581c7ed"  # 6fb5ace's README.md, which is v1.898's


# v1.902 (row DOC83): the deadline sentence's subject names `.call_pair` beside `.call` and `.call_delegated` and
# drops v1.898's words on a hand-off beside a `harness`, and its time-left clause names a pair harness beside the
# provider (SWAPS_V1_902, GROWN_V1_902, 1 in all; tests/test_readme_pair_deadline_v1_902.py); without_v1_900 reads
# through without_v1_902, which puts v1.901's bytes back (README_SHA256_V1_901)
DEADLINE_V1_902 = (" `Executor.call(..., deadline_s=S)`, `.call_pair` or `.call_delegated` starts no route entry once "
                   "S seconds have passed, stops none started, and raises as a route that ran out does, naming those "
                   "not started in `.deadline_cut`, with a deadline record under a monitor, which "
                   "`report(..., deadline_cut=True)` counts as `deadline_cut_calls`; a provider taking `time_left_s`, "
                   "as `OpenAICompatibleProvider` does, and a pair harness taking it get the time left.")
SWAPS_V1_902 = ((DEADLINE_V1_898, DEADLINE_V1_902),)
GROWN_V1_902 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_902)
README_SHA256_V1_901 = "253c324554e53d4dbbbf845618d8430877a37eb3a3a62ad10625c9816da7489b"  # dc249ef's to 3762bfa's README.md (v1.900's; v1.901 changed no README byte)


# v1.907 (row DOC84): the deadline sentence gains, right before its time-left clause, the shadow `.call` sheds with no
# `shadow_runner` (7 v1.904) and the cascade's strong leg and procedure's model call made `error` attempts (7 v1.905),
# LATER_V1_907 bytes, and for room the variants and scope paragraphs each drop a clause 4.1 or 5.2 states
# (SWAPS_V1_907, GROWN_V1_907, 31 in all; tests/test_readme_later_calls_deadline_v1_907.py); without_v1_902 reads
# through without_v1_907, which puts v1.906's bytes back (README_SHA256_V1_906)
VARIANT_V1_906 = ("mean tokens are its own, while it keeps its base's family, list prices and context window. A variant "
                  "whose calls")
VARIANT_V1_907 = "mean tokens are its own. A variant whose calls"
SCOPE_V1_906 = ("so it gets no calls there. On a task in its scope it is admitted only by its own measured success "
                "there. A cascade or a procedure that names it")
SCOPE_V1_907 = "so it gets no calls there. A cascade or a procedure that names it"
LATER_CLAUSE_V1_907 = ("; once S seconds have passed, `.call` sheds a shadow with no `shadow_runner`, and a cascade's "
                       "strong leg or a procedure's model call is an `error` attempt, not a provider call")
DEADLINE_V1_907 = (" `Executor.call(..., deadline_s=S)`, `.call_pair` or `.call_delegated` starts no route entry once "
                   "S seconds have passed, stops none started, and raises as a route that ran out does, naming those "
                   "not started in `.deadline_cut`, with a deadline record under a monitor, which "
                   "`report(..., deadline_cut=True)` counts as `deadline_cut_calls`; once S seconds have passed, "
                   "`.call` sheds a shadow with no `shadow_runner`, and a cascade's strong leg or a procedure's model "
                   "call is an `error` attempt, not a provider call; a provider taking `time_left_s`, as "
                   "`OpenAICompatibleProvider` does, and a pair harness taking it get the time left.")
SWAPS_V1_907 = ((VARIANT_V1_906, VARIANT_V1_907), (SCOPE_V1_906, SCOPE_V1_907), (DEADLINE_V1_902, DEADLINE_V1_907))
GROWN_V1_907 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_907)
LATER_V1_907 = len(DEADLINE_V1_907.encode("utf-8")) - len(DEADLINE_V1_902.encode("utf-8"))  # the health paragraph's
README_SHA256_V1_906 = "5e090f19328dcc29b770248efe8082c77365716662d6ec393cbe73363e9a648e"  # ad74891's to 0371f88's README.md (v1.902's; v1.903 to v1.906 changed no README byte)


# v1.909 (row DOC89): the deadline sentence gains, right before its full stop, a procedure's `fn` reading the time
# left with `handle.time_left_s()` (4.5 and 7 v1.908), LATER_V1_909 bytes, and for room the scope paragraph drops its
# clause on a sliced call, which 5.2 v1.586 states (SWAPS_V1_909, GROWN_V1_909, -27 in all;
# tests/test_readme_procedure_time_left_v1_909.py); without_v1_907 reads through without_v1_909, which puts v1.908's
# bytes back (README_SHA256_V1_908)
SCOPE_V1_908 = ("a candidate only on a task one of them matches; on a sliced call a pattern with `@` is matched against "
                "the call's `<task>@<slice>` key. On a task none of them matches")
SCOPE_V1_909 = "a candidate only on a task one of them matches. On a task none of them matches"
PROCEDURE_CLAUSE_V1_909 = ", and a procedure's `fn` reads it with `handle.time_left_s()`"
DEADLINE_V1_909 = (" `Executor.call(..., deadline_s=S)`, `.call_pair` or `.call_delegated` starts no route entry once "
                   "S seconds have passed, stops none started, and raises as a route that ran out does, naming those "
                   "not started in `.deadline_cut`, with a deadline record under a monitor, which "
                   "`report(..., deadline_cut=True)` counts as `deadline_cut_calls`; once S seconds have passed, "
                   "`.call` sheds a shadow with no `shadow_runner`, and a cascade's strong leg or a procedure's model "
                   "call is an `error` attempt, not a provider call; a provider taking `time_left_s`, as "
                   "`OpenAICompatibleProvider` does, and a pair harness taking it get the time left, and a "
                   "procedure's `fn` reads it with `handle.time_left_s()`.")
SWAPS_V1_909 = ((SCOPE_V1_908, SCOPE_V1_909), (DEADLINE_V1_907, DEADLINE_V1_909))
GROWN_V1_909 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_909)
LATER_V1_909 = len(DEADLINE_V1_909.encode("utf-8")) - len(DEADLINE_V1_907.encode("utf-8"))  # the health paragraph's
README_SHA256_V1_908 = "87d4a797928f8ebf72c02d0ec6ec3fbc7a23274be1122c1e7403a6111e1c5b5c"  # 872a872's to f589f01's README.md (v1.907's; v1.908 changed no README byte)


# v1.919 (row DOC91): the Reading it list of `### Check the choice on items the router never saw` ends with one bullet,
# right after its `--cost-per-correct` one, on `--panel-oracle-k K` and RouterBench's panel bound (PANEL_BULLET_V1_919,
# tests/test_readme_panel_bound_v1_919.py, which builds it from RESULTS.md's blocks); without_v1_909 reads through
# without_v1_919, which puts v1.918's bytes back (README_SHA256_V1_918)
COST_PER_CORRECT_LEAD = "- `--cost-per-correct` adds a last column, "
PANEL_BULLET_V1_919 = (
    "- `--panel-oracle-k K` adds, after each table, a bound on a panel of K models: in each (task, seed) cell where at "
    "least K models clear the bar on the calibration half, the K cheapest of them by mean calibration cost, a held-out "
    "item counted right when any member got it right, every member's cost charged and no judge's, pooled over the "
    "cells' held-out items; it is a ceiling on picking a member's own answer, never a fused panel's score "
    "(`DESIGN.md` 12.3), and on RouterBench `--panel-oracle-k 3` at bars 0.6, 0.7, 0.8 and 0.9 (1,810, 854, 288 and "
    "50 of its 3,250 eval and seed cells) gives 0.922, 0.941, 0.952 and 1.000 at 0.002246, 0.000542, 0.000702 and "
    "0.000337 USD a prompt, against 0.870, 0.940, 0.958 and 0.991 at 0.001616, 0.001128, 0.000872 and 0.000111 for "
    "`best_on_calibration` on the same cells ([RESULTS.md](evidence/routerbench/RESULTS.md#panel-bound))")
ADDED_V1_919 = len((PANEL_BULLET_V1_919 + "\n").encode("utf-8"))  # the bullet and its newline
README_SHA256_V1_918 = "c0424ad2f0f8f7ce742bb804d4a877f9430559120bc8f6f882b854aba20dbadc"  # 57fa0a8's to c01a61f's README.md (v1.909's; v1.910 to v1.918 changed no README byte)

# v1.922 (row ENSEMBLE4c, review iter-857 should-fix 2): the v1.919 bullet goes on to LLMRouterBench's panel bound at
# the bars both matrices hold (LLMROUTERBENCH_PANEL_V1_922, built from its panel.json by
# tests/test_readme_panel_bound_v1_922.py); without_v1_919 reads through without_v1_922, which puts v1.921's bytes
# back (README_SHA256_V1_921)
LLMROUTERBENCH_PANEL_V1_922 = (
    ", and on LLMRouterBench, at the bars both matrices hold, 0.6, 0.7 and 0.8 (220, 156 and 51 of its 450 task and "
    "seed cells), it gives 0.871, 0.905 and 0.906 at 0.005072, 0.028133 and 0.006926 USD an item, against 0.863, 0.870 "
    "and 0.875 at 0.024533, 0.023756 and 0.012093 ([RESULTS.md](evidence/llmrouterbench/RESULTS.md#panel-bound)), so "
    "whether the bound is above `best_on_calibration`, and at what cost, depends on the matrix and the bar")
PANEL_BULLET_V1_922 = PANEL_BULLET_V1_919 + LLMROUTERBENCH_PANEL_V1_922
GROWN_V1_922 = len(LLMROUTERBENCH_PANEL_V1_922.encode("utf-8"))  # the bullet's added words
README_SHA256_V1_921 = "8aa3b8a1e3ca21f816542dccdd5b3855d05382a2884e6975a1e1a55584fa4031"  # 659f904's to afd32e4's README.md (v1.919's; v1.920 and v1.921 changed no README byte)

# v1.927 (row DEL1ic, part DEL1ic2): the pair paragraph names `model-routing report --log PATH --sides` and, with
# `--current-prices`, each side's cost (DESIGN 10 v1.926), its pointer naming 8.3 too, and for room the keep_records
# and record-format paragraphs each drop a clause DESIGN 8.2 or 8.1 states, as v1.895 did (SWAPS_V1_927, GROWN_V1_927,
# 11 in all; tests/test_readme_report_sides_v1_927.py); without_v1_922 reads through without_v1_927, which puts
# v1.926's bytes back (README_SHA256_V1_926)
KEEP_V1_926 = ("so `report` reads the log (`load_records(path)` or `--log PATH`), and without a path it raises "
               "`ValueError` (`DESIGN.md` 8.2).")
KEEP_V1_927 = "so `report` reads the log through `load_records(path)` or `--log PATH` (`DESIGN.md` 8.2)."
FORMAT_V1_926 = ("a budget record may hold, with its JSON type, the records that carry it and the version that added "
                 "it, and a record")
FORMAT_V1_927 = "a budget record may hold, and a record"
SIDES_CLAUSE_V1_927 = ("; `model-routing report --log PATH --sides` adds columns summing the four and, with "
                       "`--current-prices`, each side's cost")
PAIR_V1_926 = ", held and settled on your budgets (`DESIGN.md` 4.3, 5.2, 7 and 10)."
PAIR_V1_927 = ", held and settled on your budgets" + SIDES_CLAUSE_V1_927 + " (`DESIGN.md` 4.3, 5.2, 7, 8.3 and 10)."
SWAPS_V1_927 = ((KEEP_V1_926, KEEP_V1_927), (FORMAT_V1_926, FORMAT_V1_927), (PAIR_V1_926, PAIR_V1_927))
GROWN_V1_927 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_927)
README_SHA256_V1_926 = "a4845cc8ec9b86d9629b823d883cacf14f49837a2b26fe59f1877228cd0511ce"  # 61220eb's to 1d48801's README.md (v1.922's; v1.923 to v1.926 changed no README byte)

# v1.928 (row DOC99, review iter-865 should-fix 1): v1.927's `--sides` clause names `--current-prices REGISTRY`, the
# option with its argument (DESIGN 10 v1.729), 9 bytes more (SWAPS_V1_928, GROWN_V1_928;
# tests/test_readme_current_prices_v1_928.py); without_v1_927 reads through without_v1_928, which puts v1.927's
# bytes back (README_SHA256_V1_927)
PRICES_V1_927 = "with `--current-prices`, each side's cost"
PRICES_V1_928 = "with `--current-prices REGISTRY`, each side's cost"
SWAPS_V1_928 = ((PRICES_V1_927, PRICES_V1_928),)
GROWN_V1_928 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_928)
README_SHA256_V1_927 = "6539c6c90e4aa337d068b066231136d59434b9889374635ca269491c65f88065"  # 5f991c7's README.md (v1.927's)

# v1.950 (row DOC103, review iter-872 should-fix 1): the price-check sentence names `--current PATH`, the option with
# the argument the parser shows (DESIGN 10 v1.730), where it named the argument `FILE`, in the same bytes
# (SWAPS_V1_950; tests/test_prices_check_current_path_v1_950.py); without_v1_928 reads through without_v1_950, which
# puts v1.949's bytes back (README_SHA256_V1_949)
CURRENT_V1_949 = "and with `--current " + "FILE` each task whose `select` primary differs"  # built, so no file names it
CURRENT_V1_950 = "and with `--current PATH` each task whose `select` primary differs"
SWAPS_V1_950 = ((CURRENT_V1_949, CURRENT_V1_950),)
GROWN_V1_950 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_950)
README_SHA256_V1_949 = "8243a163e2df78a925fd0b73d8cca24ee5df95395a6b264b75af1f868a22a6e7"  # 11a4679's to e03b67a's README.md (v1.928's; v1.929 to v1.949 changed no README byte)

# v1.953 (row LOG3b): the keep_records paragraph gains one sentence on a log write that fails (DESIGN 8.2 v1.951), its
# pointer moving to that sentence's end, and for room the drift, pin and self-consistency paragraphs each drop a
# clause DESIGN 8.3, 5.2 or 13.4 states, as v1.869 did (SWAPS_V1_953, GROWN_V1_953, DROPPED_V1_953;
# tests/test_readme_write_errors_v1_953.py); without_v1_950 reads through without_v1_953, which puts v1.952's bytes
# back (README_SHA256_V1_952)
WRITE_ERRORS_V1_953 = ("A log write that fails adds 1 to `.write_errors` and sets `.last_write_error`, for a health "
                       "check to read, and each executor call ends as if the line were written; `Monitor(path, "
                       "raise_write_errors=True)` counts it and raises")
KEEP_END_V1_952 = "or `--log PATH` (`DESIGN.md` 8.2)."
KEEP_END_V1_953 = "or `--log PATH`. " + WRITE_ERRORS_V1_953 + " (`DESIGN.md` 8.2)."
DRIFT_CUT_V1_953 = "A call's final `ok` answer counts by its audit and each `invalid` answer as a failure. "
PIN_CUT_V1_953 = ", and `select(..., pin_route=ROUTE)` returns it as the decision's only entry, with `basis` `pinned`"
JUDGE_CUT_V1_953 = (", and an inline parent is held to the minimum too, `delegate` naming `parent_inconsistent` or "
                    "`parent_consistency_unknown`")
SWAPS_V1_953 = (
    (KEEP_END_V1_952, KEEP_END_V1_953),
    ("(`--stats FILE`). " + DRIFT_CUT_V1_953 + "Each row gives", "(`--stats FILE`). Each row gives"),
    ("one of the call's `procedures`" + PIN_CUT_V1_953 + ". A pin keeps", "one of the call's `procedures`. A pin keeps"),
    ("gives `calibrate` those counts" + JUDGE_CUT_V1_953 + " (`DESIGN.md` 4.2, 4.3, 5.2, 13.4 and 13.7).",
     "gives `calibrate` those counts (`DESIGN.md` 4.2, 4.3, 5.2, 13.4 and 13.7)."),
)
GROWN_V1_953 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_953)
# each dropped clause, the DESIGN section that states it and a phrase of that section that does
DROPPED_V1_953 = (
    (DRIFT_CUT_V1_953, "### 8.3 ", "its final record when its `outcome` is `ok`, `correct` its audit; and each record "
                                   "whose `outcome` is `invalid`, final or not, `correct` `false`"),
    (PIN_CUT_V1_953, "### 5.2 ", "the pin is the decision's only entry, with no fallback"),
    (JUDGE_CUT_V1_953, "### 13.4 ", "is under the minimum: `parent_inconsistent` (5g); or that share is unknown: "
                                    "`parent_consistency_unknown` (5h)"),
)
README_SHA256_V1_952 = "0e299b3e7f77c88bdb0c60ba79873cd167730d8f0748992df3f33e6938a58812"  # 884f189's to 24a3c7c's README.md (v1.950's; v1.951 and v1.952 changed no README byte)


def without_v1_953(text):
    """`text` with v1.952's words where v1.953 changed them (row LOG3b): the keep_records paragraph without its
    write-errors sentence, and the drift, pin and self-consistency paragraphs with the clauses they dropped; on the
    README, v1.952's bytes (README_SHA256_V1_952). A text with none of v1.953's words is returned as it is. From
    v1.956 with v1.955's bytes first (without_v1_956, row LOG2b)."""
    text = without_v1_956(text)  # v1.956 (row LOG2b): v1.955's bytes first
    for old, new in SWAPS_V1_953:
        assert text.count(new) <= 1, new
        text = text.replace(new, old, 1)
    return text


# v1.956 (row LOG2b, review iter-893 should-fix 1): the keep_records paragraph names `load_logs([path])`, the reader
# that leaves out a live monitor's cut last line (DESIGN 8.2 v1.952), where it named `load_records(path)`, 1 byte
# fewer (SWAPS_V1_956, GROWN_V1_956; tests/test_readme_live_log_v1_956.py); without_v1_953 reads through
# without_v1_956, which puts v1.955's bytes back (README_SHA256_V1_955)
READER_V1_955 = "the log through `load_records(path)` or `--log PATH`"
READER_V1_956 = "the log through `load_logs([path])` or `--log PATH`"
SWAPS_V1_956 = ((READER_V1_955, READER_V1_956),)
GROWN_V1_956 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_956)
README_SHA256_V1_955 = "8bb1e469f0ceb5d3ef1d05c37b700bbafefeb5bda6b1bbdebbd61218faac37ad"  # a81e3e1's to 9f6e2c6's README.md (v1.953's; v1.954 and v1.955 changed no README byte)


def without_v1_956(text):
    """`text` with v1.955's words where v1.956 changed them (row LOG2b): the keep_records paragraph naming
    `load_records(path)`; on the README, v1.955's bytes (README_SHA256_V1_955). A text with none of v1.956's words
    is returned as it is. From v1.980 with v1.979's bytes first (without_v1_980, row LOG7)."""
    text = without_v1_980(text)  # v1.980 (row LOG7): v1.979's bytes first
    for old, new in SWAPS_V1_956:
        assert text.count(new) <= 1, new
        text = text.replace(new, old, 1)
    return text


# v1.980 (row LOG7, SCOUT iter 900): `## Limitations and non-goals (v1)` gains a last bullet, after the long-prompt
# tier one, saying a log read holds every record in memory (DESIGN 8.2 v1.980) (MEMORY_BULLET_V1_980, ADDED_V1_980;
# tests/test_log_memory_v1_980.py); without_v1_956 reads through without_v1_980, which puts v1.979's bytes back
# (README_SHA256_V1_979)
MEMORY_BULLET_V1_980 = (
    "- A log read holds every record in memory: `load_logs`, and with it `report`, `pairs`, `drift` and "
    "`select --window` on their `--log` files, returns every record of the files it is given as one list of dicts, "
    "about 4.5 to 6 times the files' bytes on the demo log, and while it reads two or more files up to about 7.5 "
    "times, since it keeps each record's text to refuse one given twice (Python 3.10 through 3.14), so a service "
    "reads a day's or a week's files, not every file it kept (`DESIGN.md` 8.2).")
ADDED_V1_980 = len((MEMORY_BULLET_V1_980 + "\n").encode("utf-8"))  # the bullet and its newline
README_SHA256_V1_979 = "4a093308f000ba7c65dc6ec4bbb743d65fa2f5b3e3d40adf404ce00b4029ceee"  # 4b036b0's to 1d2f92d's README.md (v1.956's; v1.957 to v1.979 changed no README byte)
# v1.1000 (row STATS1): the package line says about 14,000 lines (PACKAGE_LINE_V1_1000), since the code took
# model_routing/*.py to 13,551 lines, past the 13,500 that rounds to 13,000 (tests/test_health_readme.py);
# without_v1_980 reads through without_v1_1000, which puts v1.999's bytes back (README_SHA256_V1_999)
PACKAGE_LINE_V1_1000 = "- Python 3.10+, standard library only, about 14,000 lines you can read in an afternoon\n"
README_SHA256_V1_999 = "7693ebc3ba19a1550dc0db75b29bae0f3e8e0cbdbb8da4178c5a258b2d740a16"  # 5de34ed's to fe70995's README.md (v1.980's; v1.981 to v1.999 changed no README byte)


def without_v1_980(text):
    """`text` less v1.980's memory bullet and its newline (row LOG7), the last line of `## Limitations and non-goals
    (v1)`; on the README, v1.979's bytes (README_SHA256_V1_979). A text without the bullet is returned as it is.
    From v1.1000 with v1.999's package line first (without_v1_1000, row STATS1)."""
    text = without_v1_1000(text)  # v1.1000 (row STATS1): v1.999's package line first
    cut = "\n" + MEMORY_BULLET_V1_980 + "\n"
    assert text.count(cut) <= 1
    return text.replace(cut, "\n", 1)


def without_v1_1000(text):
    """`text` with v1.999's package line where v1.1000 restated it (row STATS1); on the README, v1.999's bytes
    (README_SHA256_V1_999). A text without the new line is returned as it is. From v1.1010 with v1.1009's bytes
    first (without_v1_1010, row CAL7c)."""
    text = without_v1_1010(text)  # v1.1010 (row CAL7c): v1.1009's bytes first
    assert text.count(PACKAGE_LINE_V1_1000) <= 1
    return text.replace(PACKAGE_LINE_V1_1000, PACKAGE_LINE_V1_900, 1)


# v1.1010 (row CAL7c, row CAL7 split): step 9 of the production section's list ends with one sentence naming
# `calibrate --take-stale-lock` and `--stale-lock-after SECONDS` for a scheduled run, with the unsafe case and its
# remedy (DESIGN 10 v1.1008 and v1.1009), and for room the pin paragraph's last sentence keeps its Limitations link
# and drops a clause DESIGN 5.2 and 7 state, the `--opportunities` sentence a clause 8.3 states, and the paragraph
# after the `promote` transcript its lead-in (SWAPS_V1_1010, GROWN_V1_1010, DROPPED_V1_1010;
# tests/test_readme_stale_lock_v1_1010.py); without_v1_1000 reads through without_v1_1010, which puts v1.1009's
# bytes back (README_SHA256_V1_1009)
STEP9_END_V1_1009 = ("[the price of a score falls fast and unevenly](research/production-lessons.md#the-price-of-a-given-score-"
                     "falls-fast-and-unevenly-date-the-prices-and-re-run-the-choice).\n")
LOCKS_V1_1010 = ("`calibrate --take-stale-lock` takes over a stats file's lock naming an ended process of this host, and "
                 "`--stale-lock-after SECONDS` one unmodified for over SECONDS, set above the longest run plus the hosts' "
                 "clock gap; give hosts or containers of one name on a shared volume a host name each, or leave "
                 "`--take-stale-lock` off.")
PIN_END_V1_1010 = "so `report --by pinned_by` gives each tag's spend a row (`DESIGN.md` 5.2, 7, 8.1, 8.3 and 10)."
PIN_V1_1009 = (" Next to the first bullet of [Limitations](#limitations-and-non-goals-v1), a pin is a choice the caller "
               "makes for one call before it runs, not one the router makes from the prompt; it gives up that "
               "bullet's fallback, while a cascade pin keeps its hand-up.")
PIN_V1_1010 = (" A pin is the caller's choice for one call, not one the router makes from the prompt "
               "([Limitations](#limitations-and-non-goals-v1)).")
PIN_CUT_V1_1010 = "it gives up that bullet's fallback, while a cascade pin keeps its hand-up"
HOLD_CUT_V1_1010 = "This hold is the point of the example: a gap"
SAVE_END_V1_1010 = ("the labelled items that a route at the target, at the task's audited success rate, needs to be "
                    "admitted")
SAVE_CUT_V1_1010 = "; each saving is hypothetical, no return on what training, hosting or building that route costs"
SWAPS_V1_1010 = (
    (STEP9_END_V1_1009, STEP9_END_V1_1009[:-1] + " " + LOCKS_V1_1010 + "\n"),
    (PIN_END_V1_1010 + PIN_V1_1009 + "\n", PIN_END_V1_1010 + PIN_V1_1010 + "\n"),
    ("so `promote` holds. " + HOLD_CUT_V1_1010 + " of 0.040 on 300 items", "so `promote` holds. A gap of 0.040 on 300 items"),
    (SAVE_END_V1_1010 + SAVE_CUT_V1_1010 + " (`DESIGN.md` 8.3 and 10).", SAVE_END_V1_1010 + " (`DESIGN.md` 8.3 and 10)."),
)
GROWN_V1_1010 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_1010)
# each dropped clause, the DESIGN section that states it and a phrase of that section that does
DROPPED_V1_1010 = (
    (PIN_CUT_V1_1010, "### 5.2 ", "not one the router makes from the prompt, which gives up the fallback that bullet "
                                  "names while a cascade pin keeps its hand-up"),
    (PIN_CUT_V1_1010, "## 7. ", "A cascade pin runs as a cascade entry"),
    (SAVE_CUT_V1_1010, "### 8.3 ", "nothing is set against what training, hosting or building that route costs, so it "
                                   "is no return on that cost"),
)
README_SHA256_V1_1009 = "86a150ec4991daea9e69619fd98ce137e8521ef71d76c3b254e79ef73fc0d1e1"  # a0fc043's to 49a84ac's README.md (v1.1000's; v1.1001 to v1.1009 changed no README byte)


def without_v1_1010(text):
    """`text` with v1.1009's words where v1.1010 changed them (row CAL7c): step 9 without its lock sentence, the pin
    paragraph's last sentence, the `--opportunities` sentence and the paragraph after the `promote` transcript as
    they were; on the README, v1.1009's bytes (README_SHA256_V1_1009). A text with none of v1.1010's words is
    returned as it is. From v1.1023 with v1.1022's bytes first (without_v1_1023, row OUT4b)."""
    text = without_v1_1023(text)  # v1.1023 (row OUT4b): v1.1022's bytes first
    for old, new in SWAPS_V1_1010:
        assert text.count(new) <= 1, new
        text = text.replace(new, old, 1)
    return text


# v1.1023 (row OUT4b, row OUT4 split): the `promote` paragraph, after its sentence on pairing on one hash, says to
# give `--outcomes` once per file to read the files of a rotated FILE as one (DESIGN 10 v1.1022), and for room drops
# the clause on when a cheaper challenger arises, which DESIGN 5.2 v1.605 states, joining the sentence on a chain of
# promotions to the one on k challengers (SWAPS_V1_1023, GROWN_V1_1023, DROPPED_V1_1023;
# tests/test_readme_promote_rotated_v1_1023.py); without_v1_1010 reads through without_v1_1023, which puts
# v1.1022's bytes back (README_SHA256_V1_1022)
HASH_END_V1_1023 = "pairs the challenger's outcomes with those of `select`'s primary on that one hash."
ROTATED_V1_1023 = (" Give `--outcomes` once per file to read the files of a rotated FILE (`FILE.1`, `FILE.2.gz`, FILE) "
                   "as one.")
CHEAP_CUT_V1_1023 = ("Under `cost_effective` the primary is already the cheapest passing route, so a cheaper challenger "
                     "arises under `cost_blind` or on a `retry_same` task")
SWAPS_V1_1023 = (
    (HASH_END_V1_1023 + " The bar must admit", HASH_END_V1_1023 + ROTATED_V1_1023 + " The bar must admit"),
    ("`paired_promotion`. " + CHEAP_CUT_V1_1023 + "; for k challengers", "`paired_promotion`; for k challengers"),
)
GROWN_V1_1023 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_1023)
# the dropped clause, the DESIGN section that states it and a phrase of that section that does
DROPPED_V1_1023 = (
    (CHEAP_CUT_V1_1023, "### 5.2 ", "under `cost_effective` the primary is the cheapest passing route, so a cheaper "
                                    "challenger arises under `cost_blind` or on a `retry_same` task"),
)
README_SHA256_V1_1022 = "a344d8ec738b555de07983f69a4cbae0d9e885f23049be0d7029380716c9e06d"  # 9fcc2de's to 0242b8e's README.md (v1.1010's; v1.1011 to v1.1022 changed no README byte)


def without_v1_1023(text):
    """`text` with v1.1022's words where v1.1023 changed them (row OUT4b): the `promote` paragraph without its
    sentence on a rotated FILE and with its clause on when a cheaper challenger arises; on the README, v1.1022's
    bytes (README_SHA256_V1_1022). A text with none of v1.1023's words is returned as it is. From v1.1032 with
    v1.1031's bytes first (without_v1_1032, row DOC114)."""
    text = without_v1_1032(text)  # v1.1032 (row DOC114): v1.1031's bytes first
    for old, new in SWAPS_V1_1023:
        assert text.count(new) <= 1, new
        text = text.replace(new, old, 1)
    return text


# v1.1032 (row DOC114, review iter-965 should-fix 1): step 9's lock sentence says a killed run's lock refuses
# later runs, that `--stale-lock-after` takes over any lock that old, whatever host it names, and names the
# four terms of the age's bound, with no digit (5.2 v1.659) (SWAPS_V1_1032, GROWN_V1_1032;
# tests/test_readme_stale_lock_words_v1_1032.py); without_v1_1023 reads through without_v1_1032, which puts
# v1.1031's bytes back (README_SHA256_V1_1031)
LOCKS_V1_1032 = ("A killed `calibrate` run's lock refuses later runs: `--take-stale-lock` takes over one naming an "
                 "ended process of this host, and `--stale-lock-after SECONDS` any unmodified for over SECONDS, with "
                 "SECONDS above the longest run plus the hosts' clock gap, mtime tick and clock steps; give hosts or "
                 "containers of one name on a shared volume a host name each, or leave `--take-stale-lock` off.")
SWAPS_V1_1032 = ((LOCKS_V1_1010, LOCKS_V1_1032),)
GROWN_V1_1032 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_1032)
README_SHA256_V1_1031 = "2beb58f9a23426feaa282e5e121a17531dfc12ac5b1c148fc800e340d66352f4"  # ad67056's to 33dc573's README.md (v1.1023's; v1.1024 to v1.1031 changed no README byte)


def without_v1_1032(text):
    """`text` with v1.1031's words where v1.1032 changed them (row DOC114): step 9's lock sentence as v1.1010 wrote
    it; on the README, v1.1031's bytes (README_SHA256_V1_1031). A text with none of v1.1032's words is returned as
    it is. From v1.1035 with v1.1034's bytes first (without_v1_1035, row DOC116)."""
    text = without_v1_1035(text)  # v1.1035 (row DOC116): v1.1034's bytes first
    for old, new in SWAPS_V1_1032:
        assert text.count(new) <= 1, new
        text = text.replace(new, old, 1)
    return text


# v1.1035 (row DOC116, review iter-998 should-fix 1): the sentence on `report --opportunities` ranks the tasks by the
# daily saving, before build cost, restoring in a short form the caveat v1.1010 cut (as CHANGELOG.md's v1.1035 line
# words it, row DOC118), and the record-format paragraph frees 9 bytes for it (SWAPS_V1_1035, GROWN_V1_1035;
# tests/test_readme_savings_caveat_v1_1035.py); without_v1_1032 reads through without_v1_1035, which puts
# v1.1034's bytes back (README_SHA256_V1_1034)
SAVE_V1_1034 = "by what each would save a day if a route at that cost served all its calls and cleared the bar"
SAVE_V1_1035 = "by the daily saving, before build cost, of a route at that cost serving all its calls and clearing the bar"
FORMAT_V1_1034 = "every key an attempt record or a budget record may hold"
FORMAT_V1_1035 = "every key an attempt or budget record may hold"
SWAPS_V1_1035 = ((SAVE_V1_1034, SAVE_V1_1035), (FORMAT_V1_1034, FORMAT_V1_1035))
GROWN_V1_1035 = sum(len(new.encode("utf-8")) - len(old.encode("utf-8")) for old, new in SWAPS_V1_1035)
README_SHA256_V1_1034 = "c8b2fff6960d178882a5b0498faf547f241e5d44f2b8da1e324ffdf6fb5e4ab4"  # c3cce8d's to dd761e0's README.md (v1.1032's; v1.1033 and v1.1034 changed no README byte)


def without_v1_1035(text):
    """`text` with v1.1034's words where v1.1035 changed them (row DOC116): the savings clause and the record-format
    clause as v1.1034 had them; on the README, v1.1034's bytes (README_SHA256_V1_1034). A text with none of v1.1035's
    words is returned as it is. From v1.1075 with v1.1074's package line first (without_v1_1075, row TAG1b)."""
    text = without_v1_1075(text)  # v1.1075 (row TAG1b): v1.1074's package line first
    for old, new in SWAPS_V1_1035:
        assert text.count(new) <= 1, new
        text = text.replace(new, old, 1)
    return text


# v1.1075 (row TAG1b): the package line says about 15,000 lines (PACKAGE_LINE_V1_1075), since the code took
# model_routing/*.py to 14,518 lines, past the 14,500 that rounds to 14,000 (tests/test_health_readme.py);
# without_v1_1035 reads through without_v1_1075, which puts v1.1074's bytes back (README_SHA256_V1_1074)
PACKAGE_LINE_V1_1075 = "- Python 3.10+, standard library only, about 15,000 lines you can read in an afternoon\n"
README_SHA256_V1_1074 = "b0bb3927a49f9c227c9bc927382daf3245c6caf9cfece97140f8bab336374fea"  # 813f2da's to c829d94's README.md (v1.1035's; v1.1036 to v1.1074 changed no README byte)


def without_v1_1075(text):
    """`text` with v1.1074's package line where v1.1075 restated it (row TAG1b); on the README, v1.1074's bytes
    (README_SHA256_V1_1074). A text without the new line is returned as it is. From v1.1077 with v1.1076's bytes
    first (without_v1_1077, row TAG2)."""
    text = without_v1_1077(text)  # v1.1077 (row TAG2): v1.1076's bytes first
    assert text.count(PACKAGE_LINE_V1_1075) <= 1
    return text.replace(PACKAGE_LINE_V1_1075, PACKAGE_LINE_V1_1000, 1)


# v1.1077 (row TAG2): the `report --by tag:delegated` bullet gains one sentence (SENTENCE_V1_1077, ADDED_V1_1077
# its bytes), saying a plain call keeps a `delegated` tag its caller gives it; without_v1_1075 reads through
# without_v1_1077, which puts v1.1076's bytes back (README_SHA256_V1_1076)
SENTENCE_V1_1077 = (". A call made with `.call`, `.call_pair` or `.call_workflow` keeps a `delegated` tag you give it, "
                    "so tag the calls of a sub-agent you run yourself `delegated: \"true\"` to count them with the "
                    "hand-offs, and give a tag meant for anything else another name")
ADDED_V1_1077 = len(SENTENCE_V1_1077.encode("utf-8"))
README_SHA256_V1_1076 = "d720de1ae51b17c3d398832a073394b7d10455345e61365ae8673513813561c0"  # 8a3cc3f8's to d410faaf's README.md (v1.1075's; v1.1076 changed no README byte)


def without_v1_1077(text):
    """`text` with v1.1076's words where v1.1077 added a sentence (row TAG2): the `report --by tag:delegated` bullet
    as v1.1076 had it; on the README, v1.1076's bytes (README_SHA256_V1_1076). A text without the sentence is
    returned as it is. From v1.1189 with v1.1188's package line first (without_v1_1189, row PROV1)."""
    text = without_v1_1189(text)  # v1.1189 (row PROV1): v1.1188's package line first
    assert text.count(SENTENCE_V1_1077) <= 1
    return text.replace(SENTENCE_V1_1077 + "\n", "\n", 1)


# v1.1189 (row PROV1): the package line says about 16,000 lines (PACKAGE_LINE_V1_1189), since the code took
# model_routing/*.py to 15,543 lines, past the 15,500 that rounds to 15,000 (tests/test_health_readme.py);
# without_v1_1077 reads through without_v1_1189, which puts v1.1188's bytes back (README_SHA256_V1_1188)
PACKAGE_LINE_V1_1189 = "- Python 3.10+, standard library only, about 16,000 lines you can read in an afternoon\n"
README_SHA256_V1_1188 = "9ada78d75544bf031c7bff3b163f13889d832bfdfc85138ebcc36f2ccdaf8075"  # 6fc1bf9e's to cc1d0dbb's README.md (v1.1077's; v1.1078 to v1.1188 changed no README byte)


def without_v1_1189(text):
    """`text` with v1.1188's package line where v1.1189 restated it (row PROV1); on the README, v1.1188's bytes
    (README_SHA256_V1_1188). A text without the new line is returned as it is."""
    assert text.count(PACKAGE_LINE_V1_1189) <= 1
    return text.replace(PACKAGE_LINE_V1_1189, PACKAGE_LINE_V1_1075, 1)


def without_v1_950(text):
    """`text` with v1.949's words where v1.950 changed them (row DOC103): the price-check sentence's `--current`
    option with the argument `FILE`; on the README, v1.949's bytes (README_SHA256_V1_949). A text with none of
    v1.950's words is returned as it is. From v1.953 with v1.952's bytes first (without_v1_953, row LOG3b)."""
    text = without_v1_953(text)  # v1.953 (row LOG3b): v1.952's bytes first
    for old, new in SWAPS_V1_950:
        assert text.count(new) <= 1, new
        text = text.replace(new, old, 1)
    return text


def without_v1_928(text):
    """`text` with v1.927's words where v1.928 changed them (row DOC99): the `--sides` clause's option without its
    argument; on the README, v1.927's bytes (README_SHA256_V1_927). A text with none of v1.928's words is returned as
    it is. From v1.950 with v1.949's bytes first (without_v1_950, row DOC103)."""
    text = without_v1_950(text)  # v1.950 (row DOC103): v1.949's bytes first
    for old, new in SWAPS_V1_928:
        assert text.count(new) <= 1, new
        text = text.replace(new, old, 1)
    return text


def without_v1_927(text):
    """`text` with v1.926's words where v1.927 changed them (row DEL1ic, part DEL1ic2): the keep_records and
    record-format clauses back and the pair paragraph without the `--sides` clause; on the README, v1.926's bytes
    (README_SHA256_V1_926). A text with none of v1.927's words is returned as it is. From v1.928 with v1.927's bytes
    first (without_v1_928, row DOC99)."""
    text = without_v1_928(text)  # v1.928 (row DOC99): v1.927's bytes first
    for old, new in SWAPS_V1_927:
        assert text.count(new) <= 1, new
        text = text.replace(new, old, 1)
    return text


def without_v1_922(text):
    """`text` with v1.919's `--panel-oracle-k` bullet where v1.922 went on to LLMRouterBench's bound (row
    ENSEMBLE4c); on the README, v1.921's bytes (README_SHA256_V1_921). A text without the v1.922 bullet is returned
    as it is."""
    text = without_v1_927(text)  # v1.927 (row DEL1ic, part DEL1ic2): v1.926's bytes first
    cut = "\n" + PANEL_BULLET_V1_922 + "\n"
    assert text.count(cut) <= 1
    return text.replace(cut, "\n" + PANEL_BULLET_V1_919 + "\n", 1)


def without_v1_919(text):
    """`text` less v1.919's `--panel-oracle-k` bullet and its newline (row DOC91), the line after the
    `--cost-per-correct` bullet; on the README, v1.918's bytes (README_SHA256_V1_918). A text without the bullet is
    returned as it is. From v1.922 with v1.921's bytes first (without_v1_922, row ENSEMBLE4c)."""
    text = without_v1_922(text)  # v1.922 (row ENSEMBLE4c): v1.921's bytes first
    cut = "\n" + PANEL_BULLET_V1_919 + "\n"
    assert text.count(cut) <= 1
    return text.replace(cut, "\n", 1)


def without_v1_909(text):
    """`text` with v1.908's words where v1.909 named a procedure's `fn` reading the time left in the deadline sentence
    and dropped the scope paragraph's sliced-call clause for room (row DOC89, SWAPS_V1_909); on the README, v1.908's
    bytes (README_SHA256_V1_908). A text without the new words is returned as it is. From v1.919 with v1.918's bytes
    first (without_v1_919, row DOC91)."""
    text = without_v1_919(text)  # v1.919 (row DOC91): v1.918's bytes first
    for old, new in reversed(SWAPS_V1_909):
        assert text.count(new) <= 1
        if new in text:
            text = text.replace(new, old, 1)
    return text


def without_v1_907(text):
    """`text` with v1.906's words where v1.907 named the shed shadow and the strong leg and procedure call not made
    in the deadline sentence and dropped two clauses for room (row DOC84, SWAPS_V1_907); on the README, v1.906's bytes
    (README_SHA256_V1_906). A text without the new words is returned as it is. From v1.909 with v1.908's words
    first (without_v1_909, row DOC89)."""
    text = without_v1_909(text)  # v1.909 (row DOC89): v1.908's words first
    for old, new in reversed(SWAPS_V1_907):
        assert text.count(new) <= 1
        if new in text:
            text = text.replace(new, old, 1)
    return text


def without_v1_902(text):
    """`text` with v1.898's deadline sentence where v1.902 named `.call_pair` and a pair harness (row DOC83,
    SWAPS_V1_902); on the README, v1.901's bytes (README_SHA256_V1_901). A text without the new words is returned as
    it is. From v1.907 with v1.906's words first (without_v1_907, row DOC84)."""
    text = without_v1_907(text)  # v1.907 (row DOC84): v1.906's words first
    for old, new in reversed(SWAPS_V1_902):
        assert text.count(new) <= 1
        if new in text:
            text = text.replace(new, old, 1)
    return text


def without_v1_900(text):
    """`text` with v1.899's package line where v1.900 restated it (row DEADLINE6b); on the README, v1.899's bytes
    (README_SHA256_V1_899). A text without the new line is returned as it is. From v1.902 with v1.898's
    deadline sentence first (without_v1_902, row DOC83)."""
    text = without_v1_902(text)  # v1.902 (row DOC83): v1.898's deadline sentence first
    assert text.count(PACKAGE_LINE_V1_900) <= 1
    return text.replace(PACKAGE_LINE_V1_900, PACKAGE_LINE_V1_850, 1)


def without_v1_898(text):
    """`text` with v1.897's words where v1.898 named `.call_delegated` in the deadline sentence and dropped two
    clauses for room (row DOC82, SWAPS_V1_898); on the README, v1.897's bytes (README_SHA256_V1_897). A text without
    the new words is returned as it is."""
    text = without_v1_900(text)  # v1.900 (row DEADLINE6b): v1.899's package line first
    for old, new in reversed(SWAPS_V1_898):
        assert text.count(new) <= 1
        if new in text:
            text = text.replace(new, old, 1)
    return text


def without_v1_897(text):
    """`text` less v1.897's paragraph on `.call_workflow`'s deadline and the blank line before it (row DOC81), right
    after v1.737's paragraph in WORKFLOWS; on the README, v1.896's bytes (README_SHA256_V1_896), which are v1.895's.
    A text without the paragraph is returned as it is. From v1.898 with v1.897's words first (without_v1_898, row
    DOC82)."""
    text = without_v1_898(text)  # v1.898 (row DOC82): v1.897's words first
    cut = "\n\n" + WORKFLOW_DEADLINE_V1_897 + "\n\n"
    assert text.count(cut) <= 1
    return text.replace(cut, "\n\n", 1)


def without_v1_895(text):
    """`text` with v1.894's words where v1.895 named the count `report(..., deadline_cut=True)` reads from the
    deadline record and dropped two clauses for room (row DOC80, SWAPS_V1_895); on the README, v1.894's bytes
    (README_SHA256_V1_894), which are v1.889's. A text without the new words is returned as it is. From v1.897
    less v1.897's paragraph first (without_v1_897, row DOC81)."""
    text = without_v1_897(text)  # v1.897 (row DOC81): v1.896's bytes first
    for old, new in reversed(SWAPS_V1_895):
        assert text.count(new) <= 1
        if new in text:
            text = text.replace(new, old, 1)
    return text


def without_v1_889(text):
    """`text` with v1.888's words where v1.889 added one bullet on the adapter's redaction to `## Use it in code`
    (row DOC79, SWAPS_V1_889); on the README, v1.888's bytes (README_SHA256_V1_888). A text without the new words is
    returned as it is. From v1.895 with v1.894's words first (without_v1_895, row DOC80)."""
    text = without_v1_895(text)  # v1.895 (row DOC80): v1.894's words first
    for old, new in reversed(SWAPS_V1_889):
        assert text.count(new) <= 1
        if new in text:
            text = text.replace(new, old, 1)
    return text


def without_v1_888(text):
    """`text` with v1.887's words where v1.888 said the deadline stops none started and tied the record to the cut
    (row T131, SWAPS_V1_888); on the README, v1.887's bytes (README_SHA256_V1_887). A text without the new words is
    returned as it is. From v1.889 with v1.888's words first (without_v1_889, row DOC79)."""
    text = without_v1_889(text)  # v1.889 (row DOC79): v1.888's words first
    for old, new in reversed(SWAPS_V1_888):
        assert text.count(new) <= 1
        if new in text:
            text = text.replace(new, old, 1)
    return text


def without_v1_887(text):
    """`text` with v1.886's words where v1.887 said a monitor gets the deadline record and named those not started
    (row T130, SWAPS_V1_887); on the README, v1.886's bytes (README_SHA256_V1_886). A text without the new words is
    returned as it is. From v1.888 with v1.887's words first (without_v1_888, row T131)."""
    text = without_v1_888(text)  # v1.888 (row T131): v1.887's words first
    for old, new in reversed(SWAPS_V1_887):
        assert text.count(new) <= 1
        if new in text:
            text = text.replace(new, old, 1)
    return text


def without_v1_886(text):
    """`text` with v1.885's words where v1.886 named bar 0.8 `cost_effective` beside the model v1.885's sentence takes
    down and followed it with one sentence on `.call`'s whole-call `deadline_s` (row DOC78, SWAPS_V1_886); on the
    README, v1.885's bytes (README_SHA256_V1_885). A text without the new words is returned as it is. From v1.887
    with v1.886's words first (without_v1_887, row T130)."""
    text = without_v1_887(text)  # v1.887 (row T130): v1.886's words first
    for old, new in reversed(SWAPS_V1_886):
        assert text.count(new) <= 1
        if new in text:
            text = text.replace(new, old, 1)
    return text


def without_v1_885(text):
    """`text` with v1.884's words where v1.885 ended the paragraph on the health rule with one reading of RouterBench's
    public outage replay (row DOC77, SWAPS_V1_885); on the README, v1.884's bytes (README_SHA256_V1_884), which are
    v1.875's. A text without the new words is returned as it is. From v1.886 with v1.885's words first (without_v1_886,
    row DOC78)."""
    text = without_v1_886(text)  # v1.886 (row DOC78): v1.885's words first
    for old, new in reversed(SWAPS_V1_885):
        assert text.count(new) <= 1
        if new in text:
            text = text.replace(new, old, 1)
    return text


def without_v1_875(text):
    """`text` with v1.874's words where v1.875 named a limiter of your own over a shared store in the paragraph on
    rate limits and the Limitations line (row BUDGET7b, SWAPS_V1_875); on the README, v1.874's bytes
    (README_SHA256_V1_874), which are v1.872's. A text without the new words is returned as it is. From v1.885 with
    v1.884's words first (without_v1_885, row DOC77)."""
    text = without_v1_885(text)  # v1.885 (row DOC77): v1.884's words first
    for old, new in reversed(SWAPS_V1_875):
        assert text.count(new) <= 1
        if new in text:
            assert old not in text
            text = text.replace(new, old, 1)
    return text


def without_v1_872(text):
    """`text` with v1.871's words where v1.872 named a 503's close in the paragraph on rate limits (row DOC76,
    SWAPS_V1_872); on the README, v1.871's bytes (README_SHA256_V1_871), which are v1.870's. A text without the new
    words is returned as it is. From v1.875 with v1.874's words first (without_v1_875, row BUDGET7b)."""
    text = without_v1_875(text)  # v1.875 (row BUDGET7b): v1.874's words first
    for old, new in reversed(SWAPS_V1_872):
        assert text.count(new) <= 1
        if new in text:
            text = text.replace(new, old, 1)
    return text


def without_v1_870(text):
    """`text` with v1.869's words where v1.870 ended the paragraph on rate limits with one sentence on the two public
    request-limit replays (row DOC73, SWAPS_V1_870); on the README, v1.869's bytes (README_SHA256_V1_869). A text
    without the new words is returned as it is. From v1.872 with v1.871's words first (without_v1_872, row DOC76)."""
    text = without_v1_872(text)  # v1.872 (row DOC76): v1.871's words first
    for old, new in reversed(SWAPS_V1_870):
        assert text.count(new) <= 1
        if new in text:
            text = text.replace(new, old, 1)
    return text


def without_v1_869(text):
    """`text` with v1.868's words where v1.869 dropped, for room, clauses DESIGN states from five paragraphs of the
    production section (row DOC72, SWAPS_V1_869); on the README, v1.868's bytes (README_SHA256_V1_868), which are
    v1.852's. A text without the new words is returned as it is. From v1.870 with v1.869's words first
    (without_v1_870, row DOC73)."""
    text = without_v1_870(text)  # v1.870 (row DOC73): v1.869's words first
    for old, new in reversed(SWAPS_V1_869):
        assert text.count(new) <= 1
        if new in text:
            assert old not in text
            text = text.replace(new, old, 1)
    return text


def without_v1_852(text):
    """`text` with v1.851's words where v1.852 said the pair harness is given `reserve(side, tokens)` and must call it
    and put the trial's give-back clause in parentheses (row T116, SWAPS_V1_852); on the README, v1.851's bytes
    (README_SHA256_V1_851). A text without the new words is returned as it is. From v1.869 with v1.868's words first
    (without_v1_869, row DOC72)."""
    text = without_v1_869(text)  # v1.869 (row DOC72): v1.868's words first
    for old, new in reversed(SWAPS_V1_852):
        assert text.count(new) <= 1
        if new in text:
            assert old not in text
            text = text.replace(new, old, 1)
    return text


def without_v1_851(text):
    """`text` with v1.850's words where v1.851 trimmed the paragraph on rate limits and said the health rule holds for
    that executor alone and when a call's trial goes back (row T115, SWAPS_V1_851); on the README, v1.850's bytes
    (README_SHA256_V1_850). A text without the new words is returned as it is. From v1.852 with v1.851's words first
    (without_v1_852, row T116)."""
    text = without_v1_852(text)  # v1.852 (row T116): v1.851's words first
    for old, new in reversed(SWAPS_V1_851):
        assert text.count(new) <= 1
        if new in text:
            assert old not in text
            text = text.replace(new, old, 1)
    return text


def without_v1_850(text):
    """`text` with v1.849's bytes where v1.850 added the paragraph on the health rule and its blank line, right after
    the paragraph on rate limits, and restated the package line (row DOC70); on the README, v1.849's bytes
    (README_SHA256_V1_849), which are v1.832's. A text without either is returned as it is. From v1.851 with
    v1.850's words first (without_v1_851, row T115)."""
    text = without_v1_851(text)  # v1.851 (row T115): v1.850's words first
    assert text.count(PACKAGE_LINE_V1_850) <= 1
    if PACKAGE_LINE_V1_850 in text:
        assert PACKAGE_LINE_V1_765 not in text
        text = text.replace(PACKAGE_LINE_V1_850, PACKAGE_LINE_V1_765, 1)
    found = [p for p in text.split("\n\n") if p.startswith(HEALTH_LEAD)]
    assert len(found) <= 1
    if not found:
        return text
    [health] = found
    assert len(health.encode("utf-8")) + 2 == ADDED_V1_850 and text.count("\n\n" + health + "\n\n") == 1
    return text.replace("\n\n" + health + "\n\n", "\n\n", 1)


def without_v1_832(text):
    """`text` with v1.831's words where v1.832 named RouterBench among the `evidence` workflow's reruns and gave its
    evaluate step about 11 seconds (row E28d, SWAPS_V1_832); on the README, v1.831's bytes (README_SHA256_V1_831),
    which are v1.824's. A text without the new words is returned as it is. From v1.850 with v1.849's bytes first
    (without_v1_850, row DOC70)."""
    text = without_v1_850(text)  # v1.850 (row DOC70): v1.849's bytes first
    for old, new in SWAPS_V1_832:
        assert text.count(new) <= 1
        if new in text:
            assert old not in text
            text = text.replace(new, old, 1)
    return text


def without_v1_824(text):
    """`text` less v1.824's sentence on the RouterBench replay under a request limit and its blank line (row E28b),
    right after `### RouterBench`'s baselines table; on the README, v1.823's bytes (README_SHA256_V1_823), which
    are v1.820's. A text without the sentence is returned as it is. From v1.832 with v1.831's words first
    (without_v1_832, row E28d)."""
    text = without_v1_832(text)  # v1.832 (row E28d): v1.831's bytes first
    found = [p for p in text.split("\n\n") if p.startswith(ROUTERBENCH_LIMIT_LEAD)]
    assert len(found) <= 1
    if not found:
        return text
    [line] = found
    assert len(line.encode("utf-8")) + 2 == ADDED_V1_824 and text.count("\n\n" + line + "\n\n") == 1
    return text.replace("\n\n" + line + "\n\n", "\n\n", 1)


def without_v1_820(text):
    """`text` with v1.804's words where v1.820 restated the paragraph on the rate limits (row DOC67,
    SWAP_V1_820); on the README, v1.819's bytes (README_SHA256_V1_819). A text without the restated words is
    returned as it is. From v1.824 less the RouterBench sentence first (without_v1_824, row E28b)."""
    text = without_v1_824(text)  # v1.824 (row E28b): v1.823's bytes first
    old, new = SWAP_V1_820
    assert text.count(new) <= 1
    if new not in text:
        return text
    assert old not in text
    return text.replace(new, old, 1)


def without_v1_807(text):
    """`text` less v1.807's paragraph on the four rows' cache prices and its blank line (row CACHE6b), right after the
    capability table's Sources line; on the README, v1.806's bytes (README_SHA256_V1_806), which are v1.804's. A part
    of the README that lacks the paragraph is returned as it is; on the whole README the hash shows it was taken out.
    From v1.820 with v1.804's words on the rate limits first (without_v1_820, row DOC67)."""
    text = without_v1_820(text)  # v1.820 (row DOC67): v1.819's bytes first
    found = [p for p in text.split("\n\n") if p.startswith(CACHE_PRICES_LEAD)]
    assert len(found) <= 1
    if not found:
        return text
    [cache] = found
    assert len(cache.encode("utf-8")) + 2 == ADDED_V1_807 and text.count("\n\n" + cache + "\n\n") == 1
    return text.replace("\n\n" + cache + "\n\n", "\n\n", 1)


def without_v1_804(text):
    """`text` less v1.804's paragraph on the rate limits and its blank line (row BUDGET2d2), right after the
    paragraph on a budget's estimate in the production section; on the README, v1.803's bytes
    (README_SHA256_V1_803), which are v1.783's. A part of the README that lacks the paragraph is returned as it is,
    as without_v1_783 undoes only the swaps it finds; on the whole README the hash shows it was taken out. From v1.807
    less the paragraph on the cache prices first (without_v1_807, row CACHE6b)."""
    text = without_v1_807(text)  # v1.807 (row CACHE6b): v1.806's bytes first
    found = [p for p in text.split("\n\n") if p.startswith(RATE_LEAD)]
    assert len(found) <= 1
    if not found:
        return text
    [rate] = found
    assert len(rate.encode("utf-8")) + 2 == ADDED_V1_804 and text.count("\n\n" + rate + "\n\n") == 1
    return text.replace("\n\n" + rate + "\n\n", "\n\n", 1)


def without_v1_783(text):
    """`text` with v1.782's bytes where v1.783 restated them or added the GPT-6.2 Astra and GPT-6.1 Terra rows (row
    P3h, SWAPS_V1_783); on the README, v1.782's bytes (README_SHA256_V1_782). A part of the README, such as one
    paragraph, holds only some of the swaps, so each is undone where it is found, once at most; on the whole README the
    hash shows all seven were. From v1.804 less the paragraph on the rate limits first (without_v1_804, row
    BUDGET2d2)."""
    text = without_v1_804(text)  # v1.804 (row BUDGET2d2): v1.803's bytes first
    for old, new in SWAPS_V1_783:
        assert text.count(new) <= 1, new
        if new in text:
            assert text.count(old) == (1 if new.startswith(old) else 0), new
            text = text.replace(new, old, 1)
    return text


def without_v1_782(text):
    """`text` with v1.781's bytes where v1.782 restated them or added the GPT-6.2 Sol rows (row P3g, SWAPS_V1_782); on
    the README, v1.781's bytes (README_SHA256_V1_781). A part of the README, such as one paragraph, holds only some of
    the swaps, so each is undone where it is found, once at most; on the whole README the hash shows all six were.
    From v1.783 with v1.782's bytes first (without_v1_783, row P3h)."""
    text = without_v1_783(text)  # v1.783 (row P3h): v1.782's bytes first
    for old, new in SWAPS_V1_782:
        assert text.count(new) <= 1, new
        if new in text:
            assert text.count(old) == (1 if new.startswith(old) else 0), new
            text = text.replace(new, old, 1)
    return text


def without_v1_781(text):
    """`text` with v1.780's bytes where v1.781 restated them or added the Fable 5.2 rows (row P3f, SWAPS_V1_781); on
    the README, v1.780's bytes (README_SHA256_V1_780). A part of the README, such as one paragraph, holds only some of
    the swaps, so each is undone where it is found, once at most; on the whole README the hash shows all five were.
    From v1.782 with v1.781's bytes first (without_v1_782, row P3g)."""
    text = without_v1_782(text)  # v1.782 (row P3g): v1.781's bytes first
    for old, new in SWAPS_V1_781:
        assert text.count(new) <= 1, new
        if new in text:
            assert text.count(old) == (1 if new.startswith(old) else 0), new
            text = text.replace(new, old, 1)
    return text


def without_v1_780(text):
    """`text` with v1.779's bytes where v1.780 restated them in their bytes (row BATCH1j, SWAPS_V1_780); on the README,
    v1.779's bytes (README_SHA256_V1_779); from v1.781 with v1.780's bytes first (without_v1_781, row P3f)."""
    text = without_v1_781(text)  # v1.781 (row P3f): v1.780's bytes first
    for old, new in SWAPS_V1_780:
        assert len(old.encode("utf-8")) == len(new.encode("utf-8")), new
        assert text.count(new) == 1 and old not in text, new
        text = text.replace(new, old, 1)
    return text


def without_v1_779(text):
    """`text` with v1.778's bytes where v1.779 restated them in their bytes (row BATCH1h, SWAPS_V1_779); on the README,
    v1.778's bytes (README_SHA256_V1_778); from v1.780 with v1.779's bytes first (without_v1_780, row BATCH1j)."""
    text = without_v1_780(text)  # v1.780 (row BATCH1j): v1.779's bytes first
    for old, new in SWAPS_V1_779:
        assert len(old.encode("utf-8")) == len(new.encode("utf-8")), new
        assert text.count(new) == 1 and old not in text, new
        text = text.replace(new, old, 1)
    return text


def without_v1_777(text):
    """`text` with v1.776's bytes where v1.777 restated them in their bytes (row P3d, SWAPS_V1_777); on the README,
    v1.776's bytes (README_SHA256_V1_776); from v1.779 with v1.778's bytes first (without_v1_779, row BATCH1h)."""
    text = without_v1_779(text)  # v1.779 (row BATCH1h): v1.778's bytes first
    for old, new in SWAPS_V1_777:
        assert len(old.encode("utf-8")) == len(new.encode("utf-8")), new
        assert text.count(new) == 1 and old not in text, new
        text = text.replace(new, old, 1)
    return text


def without_v1_776(text):
    """`text` with v1.775's bytes where v1.776 added the two pricing notes (row PRICE2b, SWAPS_V1_776); on the README,
    v1.775's bytes (README_SHA256_V1_775); from v1.777 with v1.776's bytes first (without_v1_777, row P3d)."""
    text = without_v1_777(text)  # v1.777 (row P3d): v1.776's bytes first
    for old, new in SWAPS_V1_776:
        assert text.count(new) == 1 and old not in text, new
        text = text.replace(new, old, 1)
    return text


def without_v1_774(text):
    """`text` with v1.773's bytes where v1.774 added the four pricing notes (row PRICE2a, SWAPS_V1_774); on the README,
    v1.773's bytes (README_SHA256_V1_773); from v1.776 with v1.775's bytes first (without_v1_776, row PRICE2b)."""
    text = without_v1_776(text)  # v1.776 (row PRICE2b): v1.775's bytes first
    for old, new in SWAPS_V1_774:
        assert text.count(new) == 1 and old not in text, new
        text = text.replace(new, old, 1)
    return text


def without_v1_773(text):
    """`text` with v1.772's bytes where v1.773 restated them (row P2c3, SWAPS_V1_773): the `prices --check` clause and
    transcript day, the cost table's shared row, the capability cell, the two dating sentences and the gpt-5.6-sol
    pricing note; on the README, v1.772's bytes (README_SHA256_V1_772); from v1.774 with v1.773's bytes first
    (without_v1_774, row PRICE2a)."""
    text = without_v1_774(text)  # v1.774 (row PRICE2a): v1.773's bytes first
    for old, new in SWAPS_V1_773:
        assert text.count(new) == 1 and old not in text, new
        text = text.replace(new, old, 1)
    return text


# v1.762 (row DEL3a): one paragraph on the depth cap, between the pair (v1.680) and delegation-follow (v1.690) ones, a
# LATER entry, so the section less LATER keeps its bytes and each pin of the whole section adds it back
ADDED_V1_762 = 243 + 2


def ends_with_the_prices_check(found):
    """True when `found`, a section's paragraphs, ends with the v1.731 sentence and its one transcript, the
    delegation-follow paragraph (v1.690), which ended the section from v1.727, right before them (row PRICE1d)."""
    at = [i for i, p in enumerate(found) if p.startswith(PRICES_LEAD_V1_731)]
    if len(at) != 1 or at[0] == 0:
        return False
    tail = "\n\n".join(found[at[0] + 1:])
    return (found[at[0] - 1].startswith(FOLLOW_LEAD) and found[at[0]].endswith(":")
            and tail.startswith("```text\n" + PRICES_COMMAND_V1_777 + "\n") and tail.endswith("\n```")  # _V1_773 until v1.777
            and tail.count("```") == 2)


LATER = [
    (SAVINGS_LEAD, 714),  # v1.654, row OPP1c: 712 bytes and the blank line
    (MONITOR_LEAD, 370),  # v1.656, row PROD1b: 368 bytes and the blank line
    (COROUTINE_LEAD, 445),  # v1.657, row PROD1e: 443 bytes and the blank line
    (FORMAT_LEAD, 340),  # v1.658, row LOG1: 338 bytes and the blank line
    (WALK_LEAD, 117),  # v1.659, row PROD1: the walk-through's sentence, after the lead; 115 bytes from v1.664
    (STEPS_LEAD, 3090),  # v1.659, row PROD1: its ten steps, before the seven of v1.604; 3,088 bytes from v1.664
    (CONSENSUS_LEAD, 596),  # v1.663, row JUDGE1bbb: 594 bytes and the blank line
    (CONSISTENCY_LEAD, 829),  # v1.675, row JUDGE2c: 827 bytes and the blank line
    (PAIR_LEAD, 602),  # v1.680, row PROD1j: 587 bytes and the blank line; 600 from v1.682
    (FOLLOW_LEAD, 600),  # v1.690, row DEL2c: 598 bytes and the blank line, the section's last until v1.724
    (CACHE_MISS_LEAD, 297),  # v1.694, row CACHE2c: 295 bytes and the blank line, after the prompt-cache one
    (SESSION_LEAD, 298),  # v1.703, row CACHE3d: 296 bytes and the blank line, after the cache-miss one
    (WORKFLOW_LEAD, ADDED_V1_724),  # v1.724, row CHAIN1g: 595 bytes and the blank line, the section's last
    (DEPTH_LEAD, ADDED_V1_762),  # v1.762, row DEL3a: 243 bytes and the blank line, between the pair and follow ones
    (BATCH_LEAD, ADDED_V1_771),  # v1.771, row BATCH1g: 632 bytes and the blank line, between the scope and cache ones
    (RATE_LEAD, ADDED_V1_804),  # v1.804, row BUDGET2d2: 1,204 bytes and the blank line, after the budget estimate one
]


def without_later(text):
    """`text` less each LATER paragraph and its blank line, wherever in the section it sits (row T30), less the
    ones v1.727 moved out of the section (row DOC55). From v1.820 with v1.804's words on the rate limits first
    (without_v1_820, row DOC67), so each entry keeps the bytes it was added with."""
    text = without_v1_820(text)
    for lead, size_with_blank in LATER:
        if lead in MOVED_LEADS_V1_727:
            continue
        [later] = [p for p in paragraphs(text, PRODUCTION) if p.startswith(lead)]
        assert len(later.encode("utf-8")) + 2 == size_with_blank, lead
        assert text.count("\n\n" + later + "\n\n") == 1, lead
        text = text.replace("\n\n" + later + "\n\n", "\n\n", 1)
    return text


def subsection(design, heading):
    start = design.index("\n" + heading)
    return design[start:design.index(ENDS[heading], start)]


def test_the_two_paragraphs_are_shorter_and_the_section_under_its_cap():
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES}
    # v1.652 (row PROD1gbbbbb) cuts both again, so each is at most the bytes v1.647 left it
    assert all(found[lead] <= left for lead, left in {PROMOTE_LEAD: 1_902, DRIFT_LEAD: 2_032}.items())
    assert sum(OLD_BYTES.values()) - sum(found.values()) >= 1_959
    assert size(read("README.md"), PRODUCTION) <= PRODUCTION_CAP and PRODUCTION_CAP_V1_629 == 30_000


def test_each_keeps_its_lead_its_names_its_quote_and_its_links():
    for lead in OLD_BYTES:
        text = paragraph(lead)
        names = []
        for name in text.split("`")[1::2]:
            if name not in names:
                names.append(name)
        assert [n for n in NAMES[lead] if n not in names] == [], lead
        for link in LINKS[lead]:
            assert text.count(link) == 1, link
        assert "\u2014" not in text and "\u2013" not in text


def test_each_dropped_clause_is_gone_and_its_design_subsection_states_it():
    design = read("DESIGN.md")
    assert len(DROPPED) == 29  # v1.653 takes one back
    for lead, clause, heading, phrase in DROPPED:
        assert clause not in paragraph(lead), clause
        assert phrase in subsection(design, heading), (heading, phrase)


def test_the_check_fails_on_a_clause_still_there_or_a_phrase_design_lacks():
    design = read("DESIGN.md")
    # v1.652 drops "so the check complements the bar and never replaces it" (DROPPED_V1_652); the exit stays
    # v1.666 (row PROD1ibba) says the exit in a shorter form (DROPPED_V1_666)
    assert "The bar must admit the challenger first, or it exits 3. " in paragraph(PROMOTE_LEAD)
    assert "k times M against the first route" not in subsection(design, "## 10. ")
    assert "-0.0866" not in subsection(design, "## 10. ") and "-0.0866" in subsection(design, "### 4.7 ")


def test_design_states_the_trim_the_two_new_clauses_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = design[design.index("\n### 5.2 "):design.index("\n### 5.3 ")]
    [mine] = [line for line in five2.splitlines() if line.startswith("- v1.647 README trim (row PROD1g, first part; ")]
    for kept in ("is cut from 2,847 to 1,902 bytes and the one on `drift` (v1.635) from 3,046 to 2,032",
                 "under v1.629's 30,000-byte cap, which stays",
                 "each clause it drops is stated in 4.7, 8.3 or 10",
                 "tests/test_readme_trim.py pins each dropped clause to its subsection and a phrase found there",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    four7 = subsection(design, "### 4.7 ")
    [new] = [line for line in four7.splitlines() if line.startswith("- v1.647 (row PROD1g, 5.2 v1.647: ")]
    # before v1.601's Not-in-this-version line, which tests/test_promote_docs.py pins as 4.7's last
    assert four7.index(new) < four7.index("\n- Not in this version: the labeled file's hash")
    assert len(new.encode("utf-8")) <= 6_000 and len(mine.encode("utf-8")) <= 6_000
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.647 (")]
    assert line.startswith("- v1.647 (2026-11-25): docs and tests (4.7, 5.2, row PROD1g). ")
    assert len(line.encode("utf-8")) <= 600


# --- v1.648 (row PROD1gb, second part) ------------------------------------------------------------

def test_the_three_paragraphs_are_shorter_and_the_section_under_its_cap():
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES_V1_648}
    # v1.652 (row PROD1gbbbbb) cuts some of them again, so each is at most the bytes v1.648 left it
    # review iter-507 should-fix 2: one v1.652 left alone keeps its v1.648 bytes exactly
    assert all(found[lead] <= NEW_BYTES_V1_648[lead] if lead in NEW_BYTES_V1_652
               else found[lead] == NEW_BYTES_V1_648[lead] for lead in found)
    assert sum(OLD_BYTES_V1_648.values()) - sum(found.values()) >= 1_081
    assert size(read("README.md"), PRODUCTION) <= PRODUCTION_CAP and PRODUCTION_CAP_V1_629 == 30_000


def test_the_three_keep_their_leads_their_names_their_quotes_and_their_links():
    # v1.673 (row PROD1ibbba): the cache one is a pointer paragraph, which the v1.673 tests hold, and v1.674 (row
    # PROD1ibbbb) the self-hosted one, which the v1.674 tests hold
    for lead in [lead for lead in OLD_BYTES_V1_648 if lead not in {**POINTERS_V1_673, **POINTERS_V1_674}]:
        text = paragraph(lead)
        names = []
        for name in text.split("`")[1::2]:
            if name not in names:
                names.append(name)
        assert [n for n in NAMES_V1_648[lead] if n not in names] == [], lead
        for link in LINKS_V1_648[lead]:
            assert text.count(link) == 1, link
        assert "\u2014" not in text and "\u2013" not in text


def test_each_clause_the_three_dropped_is_gone_and_its_design_subsection_states_it():
    design = read("DESIGN.md")
    assert len(DROPPED_V1_648) == 18
    for lead, clause, heading, phrase in DROPPED_V1_648:
        assert clause not in paragraph(lead), clause
        assert phrase in subsection(design, heading), (heading, phrase)
        # a behavioural subsection, never a 5.2 history bullet of the README
        [owner] = [line for line in subsection(design, heading).splitlines() if phrase in line]
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)


def test_the_v1_648_check_fails_on_a_clause_still_there_or_a_phrase_elsewhere():
    design = read("DESIGN.md")
    # kept on purpose: no behavioural subsection states it as the paragraph does
    assert "has no shadow record and gives no pair" in paragraph(SHADOW_LEAD)
    assert "so at a `shadow_rate` of 0.05 about one call in twenty is paid twice" in paragraph(SHADOW_LEAD)
    assert "has no one price per token of each" not in subsection(design, "## 7. ")
    assert "A write premium can make caching lose" not in subsection(design, "### 5.2 ")


def test_design_states_the_v1_648_trim_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines() if line.startswith("- v1.648 README trim (row PROD1gb, second part): ")]
    for kept in ("paragraph on self-hosted rows is cut from 2,002 to 1,568 bytes, the one on the prompt cache "
                 "from 2,133 to 1,798 and the first on shadows from 2,040 to 1,728",
                 "under v1.629's 30,000-byte cap, which stays",
                 "each clause it drops is stated in 4.1, 5.2, 6, 7 or 11, so no subsection gains one",
                 "tests/test_readme_production.py checks the two of the v1.604 move it trims",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert five2.index("\n- v1.647 README trim (") < five2.index("\n" + mine)
    assert len(mine.encode("utf-8")) <= 6_000
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.648 (")]
    assert line.startswith("- v1.648 (2026-11-25): docs and tests (5.2, row PROD1g, second part). ")
    assert len(line.encode("utf-8")) <= 600


# --- v1.649 (row PROD1gbb, third part) ------------------------------------------------------------

def test_the_v1_649_three_are_shorter_and_the_section_under_its_cap():
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES_V1_649}
    # v1.652 (row PROD1gbbbbb) cuts some of them again, so each is at most the bytes v1.649 left it
    # review iter-507 should-fix 2: one v1.652 left alone keeps its v1.649 bytes exactly, until v1.717 (row DOC53a)
    # makes the one on procedures a pointer paragraph
    assert all(found[lead] <= NEW_BYTES_V1_649[lead] if lead in NEW_BYTES_V1_652 or lead in NEW_BYTES_V1_717
               else found[lead] == NEW_BYTES_V1_649[lead] for lead in found)
    assert sum(OLD_BYTES_V1_649.values()) - sum(found.values()) >= 768
    assert size(read("README.md"), PRODUCTION) <= PRODUCTION_CAP and PRODUCTION_CAP_V1_629 == 30_000


def test_the_v1_649_three_keep_their_leads_their_names_their_quotes_and_their_links():
    # v1.717 (row DOC53a) leaves the one on procedures, a pointer paragraph from then, to its own tests
    for lead in [k for k in OLD_BYTES_V1_649 if k not in NEW_BYTES_V1_717]:
        text = paragraph(lead)
        names = []
        for name in text.split("`")[1::2]:
            if name not in names:
                names.append(name)
        assert [n for n in NAMES_V1_649[lead] if n not in names] == [], lead
        for link in LINKS_V1_649[lead]:
            assert text.count(link) == 1, link
        assert "\u2014" not in text and "\u2013" not in text


def test_each_clause_the_v1_649_three_dropped_is_gone_and_its_design_subsection_states_it():
    design = read("DESIGN.md")
    assert len(DROPPED_V1_649) == 19
    for lead, clause, heading, phrase in DROPPED_V1_649:
        assert clause not in paragraph(lead), clause
        # a behavioural subsection, never a 5.2 history bullet of the README
        [owner] = [line for line in subsection(design, heading).splitlines() if phrase in line]
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)


def test_the_v1_649_check_fails_on_a_clause_still_there_or_a_phrase_elsewhere():
    design = read("DESIGN.md")
    # kept on purpose: no behavioural subsection states them as the paragraph does
    assert "once the outcomes file holds the two routes' outcomes from another file too" in paragraph(RECORDS_LEAD)
    # v1.652 drops "as it needs rows of the cascade's two models too", which 8.3's Use line states (DROPPED_V1_652)
    assert "which `calibrate` reads, while `evaluate` refuses them (`DESIGN.md` 8.3 and 10)." in paragraph(RECORDS_LEAD)
    assert "the post gives no count of what its checks caught" in paragraph(RECORDS_LEAD)
    assert "An option never replaces a key the adapter sets" not in subsection(design, "## 7. ")
    assert "each turn's input the context so far" not in subsection(design, "### 4.5 ")
    # review iter-504 must-fix 1: the `calls_results` Keys line names a call's own ID, never the pair's item
    [calls] = [line for line in subsection(design, "### 8.3 ").splitlines()
               if "`item`, the call ID, so `item_outcomes` (4.3 v1.602) reads the rows" in line]
    assert calls.startswith("  - Keys, in order: ") and "The item is the `pair_id`" not in calls


def test_design_states_the_v1_649_trim_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines() if line.startswith("- v1.649 README trim (row PROD1gbb, third part): ")]
    for kept in ("paragraph on variants is cut from 1,825 to 1,506 bytes, the one on procedures from 1,735 to 1,429 "
                 "and the second on shadows, on their records and pairs, from 1,750 to 1,607",
                 "so the section is 26,188 bytes by the 12.8 measure, under v1.629's 30,000-byte cap, which stays",
                 "each clause it drops is stated in 4.1, 4.3, 4.5, 5.2, 6, 7, 8.3 or 11, so no subsection gains one",
                 "tests/test_readme_production.py checks the two more of the v1.604 move it trims",
                 "tests/test_pin_docs.py reads each hard check's words in it (review iter-495 must-fix 1)",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert five2.index("\n- v1.648 README trim (") < five2.index("\n" + mine)
    assert len(mine.encode("utf-8")) <= 6_000
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.649 (")]
    assert line.startswith("- v1.649 (2026-11-25): docs and tests (5.2, row PROD1g, third part). ")
    assert len(line.encode("utf-8")) <= 600


# --- v1.650 (row PROD1gbbb, fourth part) ----------------------------------------------------------

def test_the_v1_650_three_are_shorter_and_the_section_under_its_cap():
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES_V1_650}
    # v1.652 (row PROD1gbbbbb) cuts some of them again, so each is at most the bytes v1.650 left it
    # review iter-507 should-fix 2: one v1.652 left alone keeps its v1.650 bytes exactly; v1.719 (row DOC53b) makes the
    # latency one and the first on budgets pointer paragraphs, which NEW_BYTES_V1_719 holds
    assert all(found[lead] <= NEW_BYTES_V1_650[lead] if lead in NEW_BYTES_V1_652 or lead in NEW_BYTES_V1_719
               else found[lead] == NEW_BYTES_V1_650[lead] for lead in found)
    assert sum(OLD_BYTES_V1_650.values()) - sum(found.values()) >= 631
    assert size(read("README.md"), PRODUCTION) <= PRODUCTION_CAP and PRODUCTION_CAP_V1_629 == 30_000


def test_the_v1_650_three_keep_their_leads_their_names_their_quotes_and_their_links():
    # v1.673 (row PROD1ibbba): the second on budgets is a pointer paragraph, which the v1.673 tests hold; v1.719 (row
    # DOC53b): so are the other two, which the v1.719 tests hold, each name v1.650 kept in the pointer or in a clause of
    # DROPPED_V1_719 (test_each_name_v1_650_kept_is_in_the_v1_719_pointer_or_a_clause_it_dropped)
    assert [lead for lead in OLD_BYTES_V1_650 if lead not in POINTERS_V1_673 and lead not in POINTERS_V1_719] == []
    for lead in OLD_BYTES_V1_650:
        text = paragraph(lead)
        assert text.startswith(lead) and "\u2014" not in text and "\u2013" not in text, lead
        # the links v1.650 kept: none in the two, and the estimate one's left with v1.673 (QUOTES_V1_673)
        assert text.count("](") == 0, lead


def test_each_clause_the_v1_650_three_dropped_is_gone_and_its_design_subsection_states_it():
    design = read("DESIGN.md")
    assert len(DROPPED_V1_650) == 15
    for lead, clause, heading, phrase in DROPPED_V1_650:
        assert clause not in paragraph(lead), clause
        # a behavioural subsection, never a 5.2 history bullet of the README
        [owner] = [line for line in subsection(design, heading).splitlines() if phrase in line]
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)


def test_the_v1_650_check_fails_on_a_clause_still_there_or_a_phrase_elsewhere():
    design = read("DESIGN.md")
    # kept on purpose: the only place the paragraph names `report`, the slice's output size (review
    # iter-448 must-fix 3), what a strict budget promises, and what the Uber quote is not
    # v1.719 (row DOC53b): the latency one and the first on budgets are pointer paragraphs, so their kept clauses leave
    # for the DESIGN lines DROPPED_V1_719 pins them to
    kept_v1_650 = ["by default `report` puts a shadow attempt's time in its group's percentiles",
                   "and its output the slice's or the task's `expected_output_tokens`",
                   "a parent whose own time on the task is above the bar, or unknown under `deny`, may not work inline"]
    assert set(kept_v1_650) <= {clause for _, clause, *_ in DROPPED_V1_719}
    assert [c for c in kept_v1_650 if c in paragraph(LAT_LEAD) or c in paragraph(BUDGET_LEAD)] == []
    assert "so its spend stays under its limit while providers bill within the bound" in paragraph(EST_LEAD)
    # v1.673 (row PROD1ibbba): the Uber quotes leave with their caveat, which the note's lesson states
    assert "its policy, for which it gives no saving" not in paragraph(EST_LEAD)
    assert "neither source gives a saving for its policy" in read("research/production-lessons.md")
    assert "so tokens a provider bills for a failed call are in no budget" not in subsection(design, "### 4.6 ")
    assert "Why after 5d" not in subsection(design, "## 7. ")
    assert "releases the hold of a call whose cost is not known" not in subsection(design, "## 7. ")


def test_design_states_the_v1_650_trim_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.650 README trim (row PROD1gbbb, fourth part): ")]
    for kept in ("paragraph on the latency bar is cut from 1,709 to 1,473 bytes, the first on budgets from 1,566 to "
                 "1,268 and the second, on the estimate and strict budgets, from 1,659 to 1,562",
                 "so the section is 25,557 bytes by the 12.8 measure, under v1.629's 30,000-byte cap, which stays",
                 "each clause it drops is stated in 4.3, 4.6, 5.2, 7 or 8.3, so no subsection gains one",
                 "so only the one on task scopes keeps its v1.604 bytes and sha256",
                 "tests/test_pin_docs.py reads each hard check's words in it (review iter-495 must-fix 1)",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert five2.index("\n- v1.649 README trim (") < five2.index("\n" + mine)
    assert len(mine.encode("utf-8")) <= 6_000
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.650 (")]
    assert line.startswith("- v1.650 (2026-11-25): docs and tests (5.2, row PROD1g, fourth part). ")
    assert len(line.encode("utf-8")) <= 600


# --- v1.651 (row PROD1gbbbb, fifth part) ----------------------------------------------------------

def test_the_v1_651_three_are_shorter_and_the_section_under_its_cap():
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES_V1_651}
    # v1.666 (row PROD1ibba) cuts the pinned-call one again, which NEW_BYTES_V1_666 holds, and v1.675 (row JUDGE2c)
    # adds its clause on 5.2 rules 5g and 5h, which GROWN_V1_675 holds
    assert found == {k: NEW_BYTES_V1_666.get(k, v) + GROWN_V1_675.get(k, 0) for k, v in NEW_BYTES_V1_651.items()}
    assert sum(OLD_BYTES_V1_651.values()) - sum(NEW_BYTES_V1_651.values()) == 399
    assert size(read("README.md"), PRODUCTION) <= PRODUCTION_CAP and PRODUCTION_CAP_V1_629 == 30_000


def test_the_v1_651_three_keep_their_leads_their_names_their_quotes_and_their_links():
    for lead in OLD_BYTES_V1_651:
        text = paragraph(lead)
        names = []
        for name in text.split("`")[1::2]:
            if name not in names:
                names.append(name)
        assert [n for n in NAMES_V1_651[lead] if n not in names] == [], lead
        for link in LINKS_V1_651[lead]:
            assert text.count(link) == 1, link
        assert "\u2014" not in text and "\u2013" not in text


def test_each_clause_the_v1_651_three_dropped_is_gone_and_its_design_subsection_states_it():
    design = read("DESIGN.md")
    assert len(DROPPED_V1_651) == 9
    for lead, clause, heading, phrase in DROPPED_V1_651:
        assert clause not in paragraph(lead), clause
        # a behavioural subsection, never a 5.2 history bullet of the README
        [owner] = [line for line in subsection(design, heading).splitlines() if phrase in line]
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)


def test_the_v1_651_check_fails_on_a_clause_still_there_or_a_phrase_elsewhere():
    design = read("DESIGN.md")
    # kept on purpose: what a scope does, the tenant's set and what a row's values are not, and where a pin sits
    assert "makes the model a candidate only on a task one of them matches" in paragraph(SCOPE_LEAD)
    assert ("On a task none of them matches, its candidate is `out_of_scope` and not eligible, so it gets no calls "
            "there. ") in paragraph(SCOPE_LEAD)  # review iter-506 should-fix 3
    assert ("so the primary, each fallback, a shadow call and a delegate stay inside the allowed set, and a parent "
            "the policy rules out does not work inline. ") in paragraph(POLICY_LEAD)  # should-fix 1 and 2
    assert "On any other task" not in paragraph(SCOPE_LEAD)
    assert "not a certification: the library checks only that the row states them. " in paragraph(POLICY_LEAD)
    assert "a pin is a choice the caller makes for one call before it runs" in paragraph(PIN_LEAD)
    assert "the ranking of 5.3 is skipped" not in subsection(design, "## 7. ")
    assert "a move goes along that route only" not in subsection(design, "### 5.2 ")
    assert "with a cascade's cheap and strong models and a procedure's named model" not in subsection(design, "### 5.2 ")


def test_design_states_the_v1_651_trim_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.651 README trim (row PROD1gbbbb, fifth part): ")]
    for kept in ("paragraph on task scopes is cut from 1,176 to 909 bytes, the one on a tenant's policy from 1,316 to "
                 "1,212 and the one on pinned calls from 1,779 to 1,751",
                 "so the section is 25,158 bytes by the 12.8 measure, under v1.629's 30,000-byte cap, which stays",
                 "each clause it drops is stated in 5.2 or 7, so no subsection gains one",
                 "(review iter-506 should-fix 1 to 3)",
                 "so none of the seven paragraphs of the v1.604 move keeps its v1.604 bytes",
                 "which tests/test_pin_docs.py reads (review iter-495 must-fix 1)",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert five2.index("\n- v1.650 README trim (") < five2.index("\n" + mine)
    assert len(mine.encode("utf-8")) <= 6_000
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.651 (")]
    assert line.startswith("- v1.651 (2026-11-25): docs and tests (5.2, row PROD1g, fifth part). ")
    assert len(line.encode("utf-8")) <= 600


# --- v1.652 (row PROD1gbbbbb, sixth part) ---------------------------------------------------------

def test_the_v1_652_nine_are_shorter_and_the_section_at_most_24000_bytes():
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES_V1_652}
    # v1.653 (row PROD1h) changes five of the nine again, which NEW_BYTES_V1_653 holds; the four it left keep their
    # v1.652 bytes (review iter-508 nit 1); v1.665 (row PROD1iba) cuts two again, which NEW_BYTES_V1_665 holds,
    # and v1.666 (row PROD1ibba) the `promote` one, which NEW_BYTES_V1_666 holds; v1.673 (row PROD1ibbba) makes the
    # second on budgets and the cache one pointer paragraphs, which NEW_BYTES_V1_673 holds, and v1.674 (row PROD1ibbbb)
    # the self-hosted one, which NEW_BYTES_V1_674 holds, and v1.719 (row DOC53b) the latency one, which NEW_BYTES_V1_719
    # holds
    later = {**NEW_BYTES_V1_653, **NEW_BYTES_V1_665, **NEW_BYTES_V1_666, **NEW_BYTES_V1_673, **NEW_BYTES_V1_674,
             **NEW_BYTES_V1_719}
    assert {k: v for k, v in found.items() if k not in later} == {
        k: v for k, v in NEW_BYTES_V1_652.items() if k not in later}
    assert all(found[k] == later[k] for k in found if k in later)
    assert sum(OLD_BYTES_V1_652.values()) - sum(NEW_BYTES_V1_652.values()) == 1_166
    # v1.654 (row OPP1c) adds a sentence in the room under the cap; the section less LATER (v1.655, row T30)
    # stays at most TARGET
    assert size(without_later(read("README.md")), PRODUCTION) <= TARGET < PRODUCTION_CAP_V1_629 == 30_000


def test_the_v1_652_nine_keep_their_quotes_and_links_and_no_dash():
    for lead in OLD_BYTES_V1_652:
        text = paragraph(lead)
        assert text.startswith(lead), lead
        # v1.673 (row PROD1ibbba): the second on budgets keeps no link, and the cache one its lesson's; v1.674 (row
        # PROD1ibbbb): the self-hosted one keeps none, since step 5 and the scope paragraph link its lesson
        assert text.count("](") == {PROMOTE_LEAD: 2, EST_LEAD: 0, SHADOW_LEAD: 0, LAT_LEAD: 0,
                                    SELF_LEAD: 0}.get(lead, 1), lead
        assert "\u2014" not in text and "\u2013" not in text


def test_each_clause_the_v1_652_nine_dropped_is_gone_and_its_design_subsection_states_it():
    design = read("DESIGN.md")
    assert len(DROPPED_V1_652) == 14  # v1.653 takes three back
    for lead, clause, heading, phrase in DROPPED_V1_652:
        assert clause not in paragraph(lead), clause
        # a behavioural subsection, never a 5.2 history bullet of the README
        [owner] = [line for line in subsection(design, heading).splitlines() if phrase in line]
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)


def test_the_v1_652_check_fails_on_a_clause_still_there_or_a_phrase_elsewhere():
    design = read("DESIGN.md")
    readme = read("README.md")
    # kept on purpose: what each paragraph's claim rests on stays in it
    assert "a named one need not clear the bar. Once the routed call has returned" in paragraph(SHADOW_LEAD)
    assert "With no `shadow_runner` the shadow runs before `.call` returns. " in paragraph(SHADOW_LEAD)
    # v1.673 (row PROD1ibbba): the cache one is a pointer paragraph, and DESIGN 4.1 states it (DROPPED_V1_673)
    assert "Only reported counts are priced as hits" not in paragraph(CACHE_LEAD)
    assert "a repeated prompt is never assumed to hit" in subsection(design, "### 4.1 ")
    assert "so a flag is a reason to audit more calls, not proof of a change (" in paragraph(DRIFT_LEAD)
    # the one-process ledger leaves the section but not the README: Limitations still says it
    limits = readme[readme.index("\n## Limitations and non-goals (v1)\n"):readme.index("\n## Layout\n")]
    assert limits.count("a limit shared by many processes needs a gateway or the provider's own") == 1
    assert "never hits the cache can cost more per call" not in subsection(design, "## 7. ")
    assert "so which calls to audit stays the caller's" not in subsection(design, "## 10. ")


def test_design_states_the_v1_652_trim_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.652 README trim (row PROD1gbbbbb, sixth part): ")]
    for kept in ("the one on `promote` from 1,902 to 1,693 bytes, the one on `drift` from 2,032 to 1,921",
                 "so the section is 23,992 bytes by the 12.8 measure, at most the 24,000 that row PROD1g set and "
                 "under v1.629's 30,000-byte cap, which stays",
                 "each clause it drops is stated in 4.1, 4.3, 4.6, 4.7, 5.2, 7, 8.1, 8.3 or 11, so no subsection gains one",
                 "the tests of v1.647 to v1.650 hold each paragraph they trimmed to at most the bytes they left it and "
                 "the two they did not touch again to those bytes",
                 "README `## Limitations and non-goals (v1)` still says a limit shared by many processes needs a "
                 "gateway or the provider's own",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert five2.index("\n- v1.651 README trim (") < five2.index("\n" + mine)
    assert len(mine.encode("utf-8")) <= 6_000
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.652 (")]
    assert line.startswith("- v1.652 (2026-11-25): docs and tests (5.2, row PROD1g, sixth part). ")
    assert len(line.encode("utf-8")) <= 600


# --- v1.653 (row PROD1h): two caveats back, eight clauses traded out --------------------------------------

THREADS_LEAD = "One `Executor`, with its `Monitor` and `BudgetLedger`, can serve every request thread of a process: "
EXAMPLE_LEAD = "`demo/atlas-max` clears the bar and measures 0.953 against 0.913 on the same 300 items, "
# the seven paragraphs v1.653 changes, as v1.652 (f6d28c2) left them and as v1.653 leaves them
OLD_BYTES_V1_653 = {VAR_LEAD: 1_468, SELF_LEAD: 1_382, PROMOTE_LEAD: 1_693, EXAMPLE_LEAD: 490, SHADOW_LEAD: 1_641,
                    THREADS_LEAD: 632, LAT_LEAD: 1_389}
NEW_BYTES_V1_653 = {VAR_LEAD: 1_486, SELF_LEAD: 1_450, PROMOTE_LEAD: 1_708, EXAMPLE_LEAD: 427, SHADOW_LEAD: 1_610,
                    THREADS_LEAD: 578, LAT_LEAD: 1_420}
# what comes back, each with the behavioural DESIGN subsection and the phrase of the line that states it
BACK_V1_653 = [
    (LAT_LEAD, "A trial's time, from your call to the route's answer, is a results row's `latency_ms`", "### 4.3 ",
     "so a route's time is what the caller measured from its call to its answer"),  # review iter-507 should-fix 1
    (LAT_LEAD, "while a monitor record's `latency_ms` is one attempt's. To read a bar off a log", "### 4.3 ",
     "an attempt record's `latency_ms` (8.1) is one attempt's"),
    (SELF_LEAD, "Its throughputs describe one workload, and its split of the hour between input and output is an "
     "approximation you choose. ", "### 4.1 ",
     "The throughputs describe one workload, and the split of an hour between input and output is an approximation "
     "the caller chooses"),  # review iter-507 should-fix 3
    (PROMOTE_LEAD, "for a challenger cheaper per item at list prices, on a paired lower bound", "## 10. ",
     "so at list prices in either flavor and per item"),  # review iter-502 nit 3
    (VAR_LEAD, "so once measured with token counts the route is priced per item", "### 5.2 ",
     "for a route whose `items_per_call` k is above 1 (4.1), `list_cost`"),  # review iter-507 nit 1
    # review iter-508 must-fix 1: `report` reads a call's first record before its last, so the order stays
    (THREADS_LEAD, "once per log (rotated files oldest first), refusing", "### 8.2 ",
     "give such files in the order they were written"),
    (SHADOW_LEAD, "A task's `shadow_rate`, 0 by default, is the share", "### 4.2 ",  # review iter-508 should-fix 1
     "`shadow_rate: float = 0.0`, the share of the task's `.call`s also sent to a shadow route"),
]
# what leaves to pay for it, as v1.652 (f6d28c2) wrote it, each pinned the same way
DROPPED_V1_653 = [
    (SELF_LEAD, "In place of list prices, ", "### 4.1 ",
     "prices derived from what an hour of the caller's own serving costs"),
    (SELF_LEAD, "unmeasured it is not routed, ", "## 11. ",
     "they give reasons `insufficient_samples`, `passes`, `passes` and `generator_family`"),
    (SHADOW_LEAD, ", from 0, the default, to 1,", "### 4.2 ", "a finite `int` or `float` in [0, 1] that is not a `bool`"),
    (SHADOW_LEAD, ", with no fallback,", "## 7. ",
     "the executor makes one provider call of the shadow route on the same `messages`, by step 2 with no fallback"),
    (LAT_LEAD, ", in milliseconds,", "### 4.2 ", "the highest 95th-percentile time in milliseconds a route may take"),
    (LAT_LEAD, ", so below 20 trials it is the slowest of them", "### 4.3 ", "the slowest of them while `n` is below 20"),
    # the transcript above it prints `cheaper: false` and `basis: n/a`, and 4.7 states when the margin is read
    (EXAMPLE_LEAD, " The margin is not read, since `demo/atlas-max` is not cheaper.", "### 4.7 ",
     "`cheaper` and `lower_bound > -margin` gives `promote` with basis `non_inferior`"),
    (THREADS_LEAD, ", since a log given twice would count it twice", "### 8.2 ",
     "which would count its calls and its spend twice"),
]
NAMES_V1_653 = {THREADS_LEAD: ["Executor", "Monitor", "BudgetLedger", "id_factory", "random", "now", "clock",
                               "report", "pairs", "--log PATH"]}


def test_the_v1_653_seven_and_the_section_at_most_24000_bytes():
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES_V1_653}
    # v1.665 (row PROD1iba) cuts the first on shadows again, which NEW_BYTES_V1_665 holds, and v1.666 (row
    # PROD1ibba) the `promote` one, which NEW_BYTES_V1_666 holds, and v1.674 (row PROD1ibbbb) the self-hosted one,
    # which NEW_BYTES_V1_674 holds, and v1.719 (row DOC53b) the latency one, which NEW_BYTES_V1_719 holds
    later = {**NEW_BYTES_V1_665, **NEW_BYTES_V1_666, **NEW_BYTES_V1_674, **NEW_BYTES_V1_719}
    assert found == {k: later.get(k, v) for k, v in NEW_BYTES_V1_653.items()}
    assert sum(OLD_BYTES_V1_653.values()) - sum(NEW_BYTES_V1_653.values()) == 16
    # v1.654 (row OPP1c) adds a sentence in the room under the cap; the section less LATER (v1.655, row T30)
    # keeps v1.653's bytes, less what v1.665 (row PROD1iba), v1.666 (row PROD1ibba), v1.673 (row PROD1ibbba) and
    # v1.674 (row PROD1ibbbb) cut, and more the clause v1.675 (row JUDGE2c) adds to the pin paragraph, less what
    # v1.717 (row DOC53a) and v1.719 (row DOC53b) cut, and LATER's entries are the rest
    text = read("README.md")
    assert (size(without_later(text), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 + MOVED_EXAMPLE_V1_727 - ADDED_V1_725 - GROWN_V1_726
            == 23_976 - CUT_V1_665 - CUT_V1_666 - CUT_V1_673 - CUT_V1_674 + sum(GROWN_V1_675.values()) - CUT_V1_717
            - CUT_V1_719 == WITHOUT_LATER_V1_719 == WITHOUT_LATER_V1_717 - CUT_V1_719 == 20_343 - CUT_V1_717 - CUT_V1_719
            <= TARGET < PRODUCTION_CAP_V1_629 == 30_000)
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - size(without_later(text), PRODUCTION) == sum(b for l, b in LATER if l not in MOVED_LEADS_V1_727)
    assert LATER[0] == (SAVINGS_LEAD, 714)  # v1.654's paragraph, its own 712 bytes and the blank line


def test_the_v1_653_caveats_and_qualifiers_are_back_where_design_states_them():
    design = read("DESIGN.md")
    assert len(BACK_V1_653) == 7
    for lead, text, heading, phrase in BACK_V1_653:
        # v1.674 (row PROD1ibbbb): the self-hosted one is a pointer paragraph, so its one-workload caveat is 4.1's
        # alone (DROPPED_V1_674); v1.719 (row DOC53b): so is the latency one, which keeps the caveat's first half as
        # "from your call to its answer" and leaves the rest to 4.3 (DROPPED_V1_719)
        assert paragraph(lead).count(text) == (0 if lead in POINTERS_V1_674 or lead in POINTERS_V1_719 else 1), text
        [owner] = [line for line in subsection(design, heading).splitlines() if phrase in line]
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)


def test_each_clause_v1_653_traded_out_is_gone_and_its_design_subsection_states_it():
    design = read("DESIGN.md")
    assert len(DROPPED_V1_653) == 8
    for lead, clause, heading, phrase in DROPPED_V1_653:
        assert clause not in paragraph(lead), clause
        # a behavioural subsection, never a 5.2 history bullet of the README
        [owner] = [line for line in subsection(design, heading).splitlines() if phrase in line]
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)


def test_the_v1_653_seven_keep_their_names_quotes_and_links_and_no_dash():
    for lead in OLD_BYTES_V1_653:
        text = paragraph(lead)
        assert text.startswith(lead), lead
        assert "\u2014" not in text and "\u2013" not in text
    names = paragraph(THREADS_LEAD).split("`")[1::2]
    assert [n for n in NAMES_V1_653[THREADS_LEAD] if n not in names] == []
    # v1.674 (row PROD1ibbbb): the self-hosted one is a pointer paragraph with no link
    assert paragraph(SELF_LEAD).count("](") == 0 and paragraph(PROMOTE_LEAD).count("](") == 2
    assert paragraph(VAR_LEAD).count("](") == 1 and paragraph(THREADS_LEAD).count("](") == 0
    assert paragraph(EXAMPLE_LEAD).count("`demo/atlas-max`") == 2 and paragraph(EXAMPLE_LEAD).count("](") == 0


def test_the_v1_653_check_fails_on_a_clause_still_there_or_a_phrase_elsewhere():
    design = read("DESIGN.md")
    # a mutant: the paragraph with a traded clause put back fails the check
    lat = paragraph(LAT_LEAD)
    # v1.719 (row DOC53b): the paragraph is a pointer paragraph, so the clause goes back before its pointer
    mutant = lat.replace(" (`DESIGN.md` 4.2,", ", so below 20 trials it is the slowest of them (`DESIGN.md` 4.2,")
    assert mutant != lat
    assert [c for lead, c, _, _ in DROPPED_V1_653 if lead == LAT_LEAD and c in mutant] == [
        ", so below 20 trials it is the slowest of them"]
    # kept on purpose: a named shadow route need not clear the bar, and a record found in two logs is refused; from
    # v1.719 (row DOC53b) that a task with no bar routes as before is 5.2's line alone (DROPPED_V1_719)
    assert "A task with no bar routes as before." not in lat
    assert "a named one need not clear the bar. Once the routed call has returned" in paragraph(SHADOW_LEAD)
    assert "refusing a record found in two of them." in paragraph(THREADS_LEAD)
    # each owner is the behavioural line, not a line of another subsection
    assert "give such files in the order they were written" not in subsection(design, "### 8.3 ")
    assert "`cheaper: false`" not in paragraph(EXAMPLE_LEAD)
    assert "cheaper:              false\nalpha:" in read("README.md")  # the transcript still shows it
    assert "the slowest of them while `n` is below 20" not in subsection(design, "### 4.2 ")
    assert "by step 2 with no fallback" not in subsection(design, "### 4.2 ")
    assert "so at list prices in either flavor and per item" not in subsection(design, "### 4.7 ")


def test_design_states_the_v1_653_change_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.653 README caveats (row PROD1h, review iter-507 should-fix 1 and 3): ")]
    for kept in ("gets back, in short form where each claim is made, two caveats v1.652 dropped",
                 "a trial's time runs from your call to the route's answer while a monitor record's `latency_ms` is "
                 "one attempt's (4.3 v1.626)",
                 "its throughputs describe one workload and its split of the hour between input and output is an "
                 "approximation you choose (4.1 v1.581)",
                 "each stated on a line of 4.1, 4.2, 4.3, 4.7, 7, 8.2 or 11, so no subsection gains one",
                 "so the section is 23,976 bytes by the 12.8 measure, at most row PROD1g's 24,000 and under v1.629's "
                 "30,000-byte cap, which stays",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert five2.index("\n- v1.652 README trim (") < five2.index("\n" + mine)
    assert len(mine.encode("utf-8")) <= 6_000
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.653 (")]
    assert line.startswith("- v1.653 (2026-11-25): docs and tests (5.2, row PROD1h). ")
    assert len(line.encode("utf-8")) <= 600


# --- v1.655 (row T30) -----------------------------------------------------------------------------

def test_the_section_ends_with_its_later_paragraphs_in_the_order_added():
    # the one test that names the section's last paragraph; a slice that adds one after it restates this alone
    # (named for the record format sentence, v1.658's last, until review iter-549 nit 2)
    # (v1.656, row PROD1b: the sentence on `keep_records` follows the savings sentence, v1.654's last;
    # v1.657, row PROD1e: the sentence on calls from a coroutine follows it; v1.658, row LOG1: the sentence on the
    # record format follows that; v1.663, row JUDGE1bbb: the paragraph on consensus labels follows that; v1.675,
    # row JUDGE2c: the paragraph on the self-consistency minimum follows that; v1.680, row PROD1j: the paragraph
    # on the pair route follows that; v1.690, row DEL2c: the paragraph on following delegation advice follows that;
    # v1.724, row CHAIN1g: the paragraph on workflows follows that)
    # v1.725, row CHAIN1h: the sentence on the demo's workflow runs follows the v1.724 paragraph, and its two
    # transcripts, the select-workflow one last, end the section
    # v1.727, row DOC55: the v1.724 paragraph, the v1.725 sentence and its transcripts move to WORKFLOWS, in their
    # order, so the paragraph on following delegation advice ends the section again and the moved text opens WORKFLOWS
    # v1.737, row CHAIN2b: the paragraph on `Executor.call_workflow` follows the select-workflow transcript and
    # ends WORKFLOWS
    # v1.746, row CHAIN4d: the paragraph on paired whole runs follows it and ends WORKFLOWS
    # v1.748, row CHAIN6b: the paragraph on `checks` follows that one and ends WORKFLOWS
    # v1.752, row DOC59b: a sentence and its transcript follow that one and end WORKFLOWS (workflow_paragraphs
    # reads the section less them)
    moved = workflow_paragraphs(read("README.md"))
    at = moved.index(moved_paragraph(EXAMPLE_LEAD_V1_725))
    assert moved[-3].startswith(EXECUTOR_LEAD_V1_737) and moved[-2].startswith(PAIRED_LEAD_V1_746)
    assert moved[-1].startswith(CHECKS_LEAD_V1_748)
    tail = "\n\n".join(moved[at + 1:-3])
    assert tail.startswith("```text\n$ model-routing calibrate --results demo-run/workflow-runs.jsonl ")
    assert tail.count("```text\n") == 2 and tail.endswith("\n```")
    assert tail.count("\n```\n\n```text\n$ model-routing select-workflow demo_review ") == 1
    assert at == 1 and moved[0].startswith(WORKFLOW_LEAD)
    # v1.895 (row DOC80): the README less v1.895's words, so each paragraph is as `paragraph` reads it
    found = paragraphs(without_v1_895(read("README.md")), PRODUCTION)
    # v1.731, row PRICE1d: the sentence on `prices --check` and its transcript follow the delegation-follow one and
    # end the section
    assert ends_with_the_prices_check(found) and found[-4] == paragraph(FOLLOW_LEAD)
    # v1.762, row DEL3a: the paragraph on the depth cap sits between the pair one and the delegation-follow one
    assert found[found.index(paragraph(FOLLOW_LEAD)) - 1].startswith(DEPTH_LEAD)
    assert found[found.index(paragraph(DEPTH_LEAD)) - 1].startswith(PAIR_LEAD)
    assert found[found.index(paragraph(PAIR_LEAD)) - 1].startswith(CONSISTENCY_LEAD)
    assert found[found.index(paragraph(CONSISTENCY_LEAD)) - 1].startswith(CONSENSUS_LEAD)
    assert found[found.index(paragraph(CONSENSUS_LEAD)) - 1].startswith(FORMAT_LEAD)
    assert found[found.index(paragraph(FORMAT_LEAD)) - 1].startswith(COROUTINE_LEAD)
    assert found[found.index(paragraph(COROUTINE_LEAD)) - 1].startswith(MONITOR_LEAD)
    assert found[found.index(paragraph(MONITOR_LEAD)) - 1].startswith(SAVINGS_LEAD)


def test_later_takes_out_a_paragraph_wherever_it_sits_and_only_its_bytes():
    text = read("README.md")
    found = paragraphs(text, PRODUCTION)
    # appended to, never rewritten: v1.654's entry stays first whatever a later slice adds
    assert LATER[0] == (SAVINGS_LEAD, 714) and sum(p.startswith(SAVINGS_LEAD) for p in found) == 1
    # a hand case: one more paragraph after the savings sentence leaves the section less LATER that paragraph more
    extra = "A hand case puts this paragraph directly after the savings sentence."
    savings = next(p for p in found if p.startswith(SAVINGS_LEAD))  # from v1.1010 (row CAL7c) README's own words
    grown = text.replace("\n\n" + savings + "\n\n", "\n\n" + savings + "\n\n" + extra + "\n\n", 1)
    after = paragraphs(grown, PRODUCTION)
    assert grown.count(extra) == 1 and after[after.index(savings) + 1] == extra
    assert size(without_later(grown), PRODUCTION) == size(without_later(text), PRODUCTION) + len(extra) + 2
    # a mutant: an entry whose bytes are not its paragraph's own and its blank line's fails the check
    LATER[0] = (SAVINGS_LEAD, 712)
    try:
        with pytest.raises(AssertionError, match="A log also shows"):
            without_later(text)
    finally:
        LATER[0] = (SAVINGS_LEAD, 714)
    assert LATER[0] == (SAVINGS_LEAD, 714)


def test_design_states_v1_655_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines() if line.startswith("- v1.655 README paragraph places (row T30): ")]
    for kept in ("a test places a paragraph of `## Running it in production` by the paragraph directly before or "
                 "after it, never by a count from the section's end",
                 "in place of v1.654's third last, second last and last",
                 "One test alone, in tests/test_readme_trim.py, names the section's last paragraph",
                 "take out one list, `LATER`, of the paragraphs added after v1.653",
                 "a slice that adds a paragraph appends its entry",
                 "No package module, evidence file, README text or transcript changes."):
        assert mine.count(kept) == 1, kept
    assert five2.index("\n- v1.654 README savings report (") < five2.index("\n" + mine)
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.655 (")]
    assert line.startswith("- v1.655 (2026-11-25): tests (5.2, row T30). ")
    assert line.endswith(" README.md and every transcript keep their bytes.")
    assert len(line.encode("utf-8")) <= 600


# --- v1.664 (row PROD1ia, the first part of row PROD1i) ---------------------------------------------

STEPS_V1_659, STEPS_V1_664, INTRO_V1_659, INTRO_V1_664 = 3_364, 3_088, 143, 115
SECTION_V1_663, SECTION_V1_664 = 29_952, 29_648
# each step's lesson anchor in research/production-lessons.md, as v1.659 linked it
ANCHORS_V1_659 = [
    "benchmark-the-real-work-then-take-the-cheapest-setup-that-holds-quality",
    "a-catalogue-of-models-does-not-pick-one-and-a-stand-in-model-must-clear-the-same-bar",
    "effort-harness-and-batch-size-are-part-of-the-measured-setup",
    "keep-tool-schemas-and-polling-out-of-the-models-context",
    "your-own-trained-model-is-a-candidate-kept-to-the-tasks-it-was-measured-on",
    "keep-the-prompt-prefix-the-same-byte-for-byte",
    "spend-tiers-and-nudges-not-strict-caps",
    "switch-models-only-on-locked-data-and-a-significant-result",
    "the-price-of-a-given-score-falls-fast-and-unevenly-date-the-prices-and-re-run-the-choice",
    "price-cache-writes-and-set-the-caches-life-by-how-the-work-pauses",
]
# (where: 0 the sentence, else the step's number; the clause as v1.663 wrote it; a phrase of DESIGN 5.2 that states it)
DROPPED_V1_664 = [
    (0, "in order, ", "a numbered list of ten steps in this order"),
    (0, "in the paragraphs below", "The paragraphs after the list are the steps' detail"),
    (1, "so a wrong answer is an `invalid` attempt and the call moves to its fallback",
     "whose rejection is an `invalid` attempt that falls back (7)"),
    (2, "must clear the same bar](", "admitted only once its own bound clears the bar (rule 7"),
    (3, "a route, a `variants` entry per effort or harness, and", "a route for each setup by `variants` (4.1)"),
    (5, "at its real price", "a self-hosted row priced from its hour"),
    (5, "kept to the tasks it was measured on](", "kept to its tasks by `scope_tasks` (4.1)"),
    (8, "with a task's `shadow_rate`", "a share of calls shadowed by `shadow_rate`"),
    (8, "switches models only on locked data", "a switch made only on `promote`'s decision"),
    (9, "once a row's `price_valid_until` has passed", "`select` warns past a row's `price_valid_until`, v1.411"),
    (10, "[sets the cache's life by how the work pauses](", "a cache life set by how the traffic pauses"),
]


def walk_parts(text):
    found = paragraphs(text, PRODUCTION)
    [at] = [k for k, p in enumerate(found) if p.startswith(WALK_LEAD)]
    return found[at], found[at + 1].split("\n")


def test_the_v1_664_walkthrough_is_shorter_and_the_section_under_its_cap():
    intro, steps = walk_parts(without_v1_1010(read("README.md")))  # from v1.1010 (row CAL7c) step 9 less its lock sentence
    assert len(intro.encode("utf-8")) == INTRO_V1_664 and len("\n".join(steps).encode("utf-8")) == STEPS_V1_664
    assert (INTRO_V1_659 + STEPS_V1_659) - (INTRO_V1_664 + STEPS_V1_664) == SECTION_V1_663 - SECTION_V1_664 == 304
    # from v1.850 (row DOC70) the section less its health-rule paragraph, which the cap still holds
    assert size(read("README.md"), PRODUCTION) - ADDED_V1_850 <= SECTION_V1_664 < PRODUCTION_CAP_V1_629 == 30_000
    assert size(read("README.md"), PRODUCTION) <= PRODUCTION_CAP


def test_the_v1_664_steps_keep_their_lesson_anchors_in_order():
    _, steps = walk_parts(read("README.md"))
    found = [step.split("](research/production-lessons.md#", 1)[1].split(")", 1)[0] for step in steps]
    assert found == ANCHORS_V1_659


def clauses_still_there(readme):
    """Each DROPPED_V1_664 clause still in the sentence or the step it was dropped from."""
    intro, steps = walk_parts(readme)
    return [clause for where, clause, _ in DROPPED_V1_664 if clause in (intro if where == 0 else steps[where - 1])]


def test_each_clause_v1_664_dropped_is_gone_and_design_5_2_states_it():
    five2 = subsection(read("DESIGN.md"), "### 5.2 ")
    assert len(DROPPED_V1_664) == 11
    assert clauses_still_there(read("README.md")) == []
    for _, clause, phrase in DROPPED_V1_664:
        assert five2.count(phrase) >= 1, (clause, phrase)


def test_the_v1_664_check_names_a_clause_put_back():
    # review iter-521 should-fix 1: put v1.663's words back into a step, the walk-through's sentence intact
    readme = read("README.md")
    _, steps = walk_parts(readme)
    # the reworded clauses keep their content in the step itself
    assert "whose rejection is an `invalid` attempt" in steps[0]
    assert "a cache life set by how the traffic pauses" in steps[9]
    fallback = "so a wrong answer is an `invalid` attempt and the call moves to its fallback"
    one = steps[0].replace(" a check whose rejection is an `invalid` attempt:", " a check, " + fallback + ":")
    two = steps[1].replace("like [a stand-in model](", "as [a stand-in model must clear the same bar](")
    assert one != steps[0] and two != steps[1]
    worse = readme.replace(steps[0], one, 1).replace(steps[1], two, 1)
    assert clauses_still_there(worse) == [fallback, "must clear the same bar]("]


def test_design_states_v1_664_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.664 README walk-through trim (row PROD1ia, the first part of row PROD1i): ")]
    for kept in ("its ten steps are cut from 3,364 to 3,088 bytes",
                 "Each step keeps every name v1.659 gives it (tests/test_readme_walkthrough.py `TOPICS`)",
                 "its one link to a lesson of research/production-lessons.md by the same anchor",
                 "So the section is 29,648 bytes by the 12.8 measure, 352 under v1.629's 30,000-byte cap, which stays.",
                 "row PROD1ib cuts the paragraphs after the list to reach 26,000",
                 "restates the two v1.659 entries to 117 and 3,090 bytes with their blank lines",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert five2.index("\n- v1.659 README walk-through (row PROD1): ") < five2.index("\n" + mine)
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.664 (")]
    assert line.startswith("- v1.664 (2026-11-26): docs and tests (5.2, row PROD1i, first part). ")
    assert len(line.encode("utf-8")) <= 600


# --- v1.665 (row PROD1iba, the first part of row PROD1ib) -------------------------------------------

# the paragraph on `drift` and the first on shadows, as v1.664 (76aa0e3) left them and as v1.665 leaves them
OLD_BYTES_V1_665 = {DRIFT_LEAD: 1_921, SHADOW_LEAD: 1_610}
NEW_BYTES_V1_665 = {DRIFT_LEAD: 1_741, SHADOW_LEAD: 1_527}
CUT_V1_665, SECTION_V1_665 = 263, 29_385
# each clause v1.665 drops or rewords, as v1.664 wrote it, the behavioural DESIGN subsection that states it, and a
# phrase of the line there that says it
DROPPED_V1_665 = [
    (DRIFT_LEAD, "twice: on the audited calls of the last N UTC days", "### 8.3 ",
     "`window_trials`, `window_lb`, each bound `wilson_lower_bound` (4.3) of its counts"),
    (DRIFT_LEAD, "the stats file you route on when you pass it as", "## 10. ",
     "`all_time` is `Stats.load(PATH)` with `--stats`, the stats a route is admitted on"),
    (DRIFT_LEAD, "each answer the task's check rejected as a failure", "### 8.3 ",
     "since the task's check rejected that answer whatever the audit says"),
    (DRIFT_LEAD, "Wilson bounds, the bar, `min_samples` and a flag", "### 8.3 ",
     "then `bar`, `min_samples`, `confidence` and `flag`"),
    (DRIFT_LEAD, "when the window clears it and the all-time side does not", "### 8.3 ",
     "`rose_above` when the all-time side does not clear"),
    (DRIFT_LEAD, "and alerts on a flag", "## 10. ", "so a scheduled job reads `--json` and alerts on a flag"),
    (DRIFT_LEAD, "to route on the window alone,", "## 10. ", "reads the window's stats instead of `--stats`"),
    (SHADOW_LEAD, "a shadowed call sends the same messages to the shadow route once", "## 7. ",
     "the executor makes one provider call of the shadow route on the same `messages`"),
    (SHADOW_LEAD, "A call answered by the shadow route's own model sends no shadow", "## 7. ",
     "its pair would compare that model with itself"),
    (SHADOW_LEAD, "is the shadow route is still shadowed", "## 7. ",
     "so a procedure whose `model` is the shadow route is still shadowed on the call's `messages`"),
    (SHADOW_LEAD, "it is held and settled under the call's tags", "## 7. ",
     "it holds and settles that call as v1.595 does, under the call's task and its tags plus `shadow: \"true\"`"),
    (SHADOW_LEAD, "The default `report` counts a shadow", "### 8.3 ", "so a shadow call counts as a call of its own"),
]
# what each rewording keeps, in the paragraph itself
KEPT_V1_665 = {DRIFT_LEAD: ["each `invalid` answer as a failure", "`rose_above` when only the window clears it",
                            "or on the stats you route on (`--stats FILE`)",
                            "`select --window 30d --log PATH --audits PATH` routes on the window's stats"],
               SHADOW_LEAD: ["the same messages go to the shadow route once",
                             "a procedure whose `model` is that route still does",
                             "its tags are the call's plus `shadow: \"true\"`",
                             "`report` counts a shadow as a call of its own, while `report --shadow`"]}


def v1_665_still_there(readme):
    """Each DROPPED_V1_665 clause still in the paragraph it was dropped from."""
    found = paragraphs(readme, PRODUCTION)
    return [clause for lead, clause, _, _ in DROPPED_V1_665
            if any(p.startswith(lead) and clause in p for p in found)]


def test_the_v1_665_two_are_shorter_and_the_section_under_its_cap():
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES_V1_665}
    assert found == NEW_BYTES_V1_665
    assert sum(OLD_BYTES_V1_665.values()) - sum(found.values()) == CUT_V1_665 == SECTION_V1_664 - SECTION_V1_665
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    assert size(read("README.md"), PRODUCTION) - GROWN_V1_820 <= SECTION_V1_665 < PRODUCTION_CAP_V1_629 == 30_000


def test_the_v1_665_two_keep_their_leads_names_quote_and_links():
    for lead, names in ((DRIFT_LEAD, NAMES[DRIFT_LEAD]), (SHADOW_LEAD, NAMES_V1_648[SHADOW_LEAD])):
        text = paragraph(lead)
        assert text.startswith(lead) and [n for n in names if n not in text.split("`")[1::2]] == [], lead
        assert all(text.count(kept) == 1 for kept in KEPT_V1_665[lead]), lead
        assert "\u2014" not in text and "\u2013" not in text
    assert all(paragraph(DRIFT_LEAD).count(link) == 1 for link in LINKS[DRIFT_LEAD])
    assert paragraph(DRIFT_LEAD).count("](") == 1 and paragraph(SHADOW_LEAD).count("](") == 0


def test_each_clause_v1_665_dropped_is_gone_and_its_design_subsection_states_it():
    design = read("DESIGN.md")
    assert len(DROPPED_V1_665) == 12
    assert v1_665_still_there(read("README.md")) == []
    for lead, clause, heading, phrase in DROPPED_V1_665:
        # a behavioural subsection, never a 5.2 history bullet of the README
        [owner] = [line for line in subsection(design, heading).splitlines() if phrase in line]
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)


def test_the_v1_665_check_names_a_clause_put_back():
    # v1.869 (row DOC72): on v1.868's words, as `paragraph` reads them
    readme = without_v1_869(read("README.md"))
    drift, shadow = paragraph(DRIFT_LEAD), paragraph(SHADOW_LEAD)
    one = drift.replace("so a scheduled job reads its `--json`;", "so a scheduled job reads its `--json` and alerts on a flag;")
    two = shadow.replace("its tags are the call's plus", "it is held and settled under the call's tags plus")
    assert one != drift and two != shadow
    worse = readme.replace(drift, one, 1).replace(shadow, two, 1)
    assert v1_665_still_there(worse) == ["and alerts on a flag", "it is held and settled under the call's tags"]
    # a clause in another paragraph is not the dropped one's (review iter-522 should-fix 1: the hand case holds it)
    other = "It reads its `--json` and alerts on a flag."
    elsewhere = readme.replace("\n\n" + drift + "\n\n", "\n\n" + drift + "\n\n" + other + "\n\n", 1)
    assert elsewhere.count(other) == 1 and "and alerts on a flag" in other
    assert v1_665_still_there(elsewhere) == []


def test_design_states_v1_665_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.665 README trim (row PROD1iba, the first part of row PROD1ib): ")]
    for kept in ("the paragraph on `drift` (v1.635) is cut from 1,921 to 1,741 bytes and the first on shadows (v1.619) "
                 "from 1,610 to 1,527",
                 "Each clause it drops or rewords is stated in 7, 8.3 or 10, so no subsection gains one",
                 "So the section is 29,385 bytes by the 12.8 measure, 615 under v1.629's 30,000-byte cap, which stays.",
                 "row PROD1ibb cuts the rest to reach 26,000",
                 # review iter-522 should-fix 2: the number the v1.653 test now holds
                 "and the section less `LATER` at 23,713, v1.653's 23,976 less 263",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    # review iter-522 nit 4: right after v1.664's bullet
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.664 README walk-through trim (")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.665 (")]
    assert line.startswith("- v1.665 (2026-11-26): docs and tests (5.2, row PROD1i, second part). ")
    assert len(line.encode("utf-8")) <= 600


# --- v1.666 (row PROD1ibba, the first part of row PROD1ibb) -----------------------------------------

# the paragraph on `promote` and the one on pinned calls, as v1.665 (48a41e9) left them and as v1.666 leaves them
OLD_BYTES_V1_666 = {PROMOTE_LEAD: 1_708, PIN_LEAD: 1_751}
NEW_BYTES_V1_666 = {PROMOTE_LEAD: 1_628, PIN_LEAD: 1_724}
CUT_V1_666, SECTION_V1_666 = 107, 29_278
# each clause v1.666 drops or rewords, as v1.665 wrote it, the behavioural DESIGN subsection that states it, and a
# phrase of the line there that says it
DROPPED_V1_666 = [
    (PROMOTE_LEAD, "with the sha256 of the results file, to FILE", "## 10. ",
     "the command computes the sha256 of the results file's bytes"),
    (PROMOTE_LEAD, "It requires the bar to admit the challenger first and exits 3 when it does not", "## 10. ",
     "the command exits 3 with one line, `error: challenger ROUTE is not admitted on task T: REASON`"),
    (PROMOTE_LEAD, "4.7, with the pairs a margin needs, and 10", "### 4.7 ",
     "gives `promote` from 91 pairs with no discordant pair"),
    (PROMOTE_LEAD, "to check k challengers on one file pass `--alpha` 0.05 divided by k", "## 10. ",
     "passes `--alpha` A / k (Bonferroni)"),
    (PIN_LEAD, "a tag that names who or what pinned the call, a contract or a ticket for example", "## 7. ",
     "`pinned_by=None`, the tag that names who or what pinned the call"),
    (PIN_LEAD, "and it gives up the fallback that bullet names", "### 5.2 ",
     "the ranking of 5.3 is skipped: the pin is the decision's only entry"),
]
# what each rewording keeps, in the paragraph itself
KEPT_V1_666 = {PROMOTE_LEAD: ["appends to FILE each labeled row's outcome with the results file's sha256, and ",
                              "The bar must admit the challenger first, or it exits 3. Then it prints ",
                              "It is advisory and changes no route or file (`DESIGN.md` 4.7 and 10). ",
                              "for k challengers on one file pass `--alpha` 0.05/k. "],
               PIN_LEAD: ["a tag naming who or what pinned the call (a contract or a ticket), which each attempt",
                          "; it gives up that bullet's fallback, while a cascade pin keeps its hand-up."]}


def v1_666_still_there(readme):
    """Each DROPPED_V1_666 clause still in the paragraph it was dropped from."""
    found = paragraphs(readme, PRODUCTION)
    return [clause for lead, clause, _, _ in DROPPED_V1_666
            if any(p.startswith(lead) and clause in p for p in found)]


def test_the_v1_666_two_are_shorter_and_the_section_under_its_cap():
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES_V1_666}
    # v1.675 (row JUDGE2c) adds its clause on 5.2 rules 5g and 5h to the pin paragraph, which GROWN_V1_675 holds
    found = {lead: n - GROWN_V1_675.get(lead, 0) for lead, n in found.items()}
    assert found == NEW_BYTES_V1_666
    assert sum(OLD_BYTES_V1_666.values()) - sum(found.values()) == CUT_V1_666 == SECTION_V1_665 - SECTION_V1_666
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    assert size(read("README.md"), PRODUCTION) - GROWN_V1_820 - ADDED_V1_850 <= SECTION_V1_666 < PRODUCTION_CAP_V1_629 == 30_000


def test_the_v1_666_two_keep_their_leads_names_quote_and_links():
    for lead, names in ((PROMOTE_LEAD, NAMES[PROMOTE_LEAD]), (PIN_LEAD, NAMES_V1_651[PIN_LEAD])):
        text = paragraph(lead)
        assert text.startswith(lead) and [n for n in names if n not in text.split("`")[1::2]] == [], lead
        assert all(text.count(kept) == 1 for kept in KEPT_V1_666[lead]), lead
        assert "\u2014" not in text and "\u2013" not in text
    assert all(paragraph(PROMOTE_LEAD).count(link) == 1 for link in LINKS[PROMOTE_LEAD])
    assert all(paragraph(PIN_LEAD).count(link) == 1 for link in LINKS_V1_651[PIN_LEAD])
    assert paragraph(PROMOTE_LEAD).count("](") == 2 and paragraph(PIN_LEAD).count("](") == 1


def test_each_clause_v1_666_dropped_is_gone_and_its_design_subsection_states_it():
    design = read("DESIGN.md")
    assert len(DROPPED_V1_666) == 6
    assert v1_666_still_there(read("README.md")) == []
    for lead, clause, heading, phrase in DROPPED_V1_666:
        # a behavioural subsection, never a 5.2 history bullet of the README
        [owner] = [line for line in subsection(design, heading).splitlines() if phrase in line]
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)


def test_the_v1_666_check_names_a_clause_put_back():
    # v1.869 (row DOC72): on v1.868's words, as `paragraph` reads them
    readme = without_v1_869(read("README.md"))
    promote, pin = paragraph(PROMOTE_LEAD), paragraph(PIN_LEAD)
    one = promote.replace("(`DESIGN.md` 4.7 and 10)", "(`DESIGN.md` 4.7, with the pairs a margin needs, and 10)")
    two = pin.replace("; it gives up that bullet's fallback,", ", and it gives up the fallback that bullet names,")
    assert one != promote and two != pin
    worse = readme.replace(promote, one, 1).replace(pin, two, 1)
    assert v1_666_still_there(worse) == ["4.7, with the pairs a margin needs, and 10",
                                         "and it gives up the fallback that bullet names"]
    # a clause in another paragraph is not the dropped one's
    other = "So a pin is the caller's, and it gives up the fallback that bullet names."
    elsewhere = readme.replace("\n\n" + pin + "\n\n", "\n\n" + pin + "\n\n" + other + "\n\n", 1)
    assert elsewhere.count(other) == 1 and "and it gives up the fallback that bullet names" in other
    assert v1_666_still_there(elsewhere) == []


def test_design_states_v1_666_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.666 README trim (row PROD1ibba, the first part of row PROD1ibb): ")]
    for kept in ("the paragraph on `promote` (v1.605) is cut from 1,708 to 1,628 bytes and the one on pinned calls "
                 "(v1.641) from 1,751 to 1,724",
                 "Each clause it drops or rewords is stated in 4.7, 5.2, 7 or 10, so no subsection gains one",
                 "So the section is 29,278 bytes by the 12.8 measure, 722 under v1.629's 30,000-byte cap, which stays.",
                 "and the section less `LATER` at 23,606, v1.665's 23,713 less 107",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.665 README trim (")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.666 (")]
    assert line.startswith("- v1.666 (2026-11-26): docs and tests (5.2, row PROD1i, third part). ")
    assert len(line.encode("utf-8")) <= 600


# --- v1.673 (row PROD1ibbba, the first part of row PROD1ibbb): two pointer paragraphs ---------------

# the second on budgets and the one on the prompt cache, as v1.666 (def0b69) left them and as v1.673 leaves them
OLD_BYTES_V1_673 = {EST_LEAD: 1_455, CACHE_LEAD: 1_586}
NEW_BYTES_V1_673 = {EST_LEAD: 397, CACHE_LEAD: 394}
CUT_V1_673, SECTION_V1_673, POINTER_CAP = 2_250, 27_028, 400
# row PROD1ibbb's rule (SCOUT iter 530): a pointer paragraph keeps its lead sentence, the names in backticks of the
# option it introduces and its one pointer to DESIGN, and is at most POINTER_CAP bytes; review iter-531 should-fix 2:
# the cache one's lead is its first two sentences, the second naming the option, and nit 1: the names are the
# option's alone, the pointer holding `DESIGN.md` and the lead `refuse`
CACHE_SECOND = ("A `models.json` row may give `price_cached_in` and `price_cache_write`, and a results line its "
                "`cached_input_tokens` and `cache_write_tokens` ")
POINTERS_V1_673 = {
    EST_LEAD: ("The estimate is no bound: a call that reads or writes more than its estimate costs more than its hold, "
               "so a `refuse` budget can end past its limit by the overrun of the calls in flight. ",
               ["strict=True", "billing_bound"],
               "(`DESIGN.md` 4.6, 7, 8.1, 8.3, 10 and 11)."),
    CACHE_LEAD: (CACHE_LEAD + CACHE_SECOND, ["models.json", "price_cached_in", "price_cache_write",
                                            "cached_input_tokens", "cache_write_tokens"],
                 "(`DESIGN.md` 4.1, 4.3, 5.1, 5.2, 6, 7, 8.3 and 10). "),
}
# what each keeps besides: a strict budget's promise, and the cache lesson's link by its heading
# review iter-531 should-fix 1: "an unbounded call", where "one" could be read as the bound
KEPT_V1_673 = {EST_LEAD: ["A `strict=True` budget holds each call's `billing_bound` instead and refuses an unbounded "
                          "call, so its spend stays under its limit while providers bill within the bound "],
               CACHE_LEAD: ["[The cache hit rate is a cost number](research/production-lessons.md#the-cache-hit-rate-is-a-"
                            "cost-number)."]}
# each clause and name v1.673 drops, as v1.666 wrote it, the behavioural DESIGN subsection that states it, and a phrase
# of the line there that says it
DROPPED_V1_673 = [
    (EST_LEAD, "the most it can cost given a `max_tokens`, `max_completion_tokens` or `max_output_tokens` in its route's "
     "`provider_options` and its model's context window", "### 4.6 ",
     "its `provider_options` hold at least one of `max_tokens`, `max_completion_tokens` and `max_output_tokens`"),
    # review iter-531 must-fix 1: the charge is 4.6's `.settle_unpriced`, and the calls it is charged for are 7's
    (EST_LEAD, "it charges that bound", "### 4.6 ", "a strict budget adds the bound it held"),
    (EST_LEAD, "for a call that raised anything but a provider error", "## 7. ",
     "releases with `.settle_unpriced`, not `.settle` at 0.0, a hold whose provider call raised"),
    (EST_LEAD, "With a monitor the executor writes each warn crossing and each refusal to the log as a budget record",
     "## 7. ", "with a ledger and a monitor, the executor writes a budget record (8.1 v1.598)"),
    (EST_LEAD, "which `report` skips", "### 8.3 ",
     "`report` drops every record with a `budget_event` key (8.1 v1.598) before it reads any"),
    (EST_LEAD, "`budget_report(records, budgets)` gives each budget's `budget_used_pct`", "### 8.3 ",
     "gives each budget's spend in each window as a percent of its limit, the row's `budget_used_pct`"),
    (EST_LEAD, "as the example at the end of [Monitoring and cost attribution](#monitoring-and-cost-attribution) shows",
     "## 3. ", "a fourth block, at the end of `## Monitoring and cost attribution`"),
    (EST_LEAD, "`model-routing demo --budgets FILE` runs the demo under a file of budgets and exits 4 when a call is "
     "refused", "## 10. ", "the demo ends at that call and the command exits 4 with one line on stderr"),
    (CACHE_LEAD, "USD per 1M input tokens its provider reads from and writes to the prompt cache", "### 4.1 ",
     "USD per 1M input tokens that the provider serves from its prompt cache (a cached read) and that it writes to the "
     "cache (a cache write)"),
    (CACHE_LEAD, "except a row with `price_tiers` or a self-hosted one, which may hold neither", "### 4.1 ",
     "A model with `price_tiers` holding either raises `ValueError`"),
    (CACHE_LEAD, "an absent one is the input price", "### 4.1 ",
     "the `price_cached_in` and `price_cache_write`, each `p_in` when `None`"),
    (CACHE_LEAD, "names the absent field in `cache_price_unknown`", "### 5.1 ",
     "that are `None` on the model while its own measured count is above 0, so those tokens were priced at the call's "
     "input price"),
    (CACHE_LEAD, "beside its `input_tokens` and `output_tokens`", "### 4.3 ",
     "`calibrate_from_results`: a row may carry `cached_input_tokens` and `cache_write_tokens`, either or both, only "
     "beside its `input_tokens` and `output_tokens`"),
    (CACHE_LEAD, "counted inside its `input_tokens`", "### 4.3 ",
     "since a call's cached reads and cache writes are input tokens of it (4.1 v1.587)"),
    (CACHE_LEAD, "and once a model has them on a task it is priced there at their means", "### 5.2 ",
     "`cached` and `write` are `stats.mean_cache_tokens` (4.3 v1.588)"),
    (CACHE_LEAD, "the four parts in its candidate's `cost_breakdown`", "### 5.1 ",
     "the USD parts of its `list_cost` (uncached input, cached reads, cache writes, output)"),
    (CACHE_LEAD, "Only reported counts are priced as hits, never a repeated prompt.", "### 4.1 ",
     "a repeated prompt is never assumed to hit"),
    (CACHE_LEAD, "The inline-or-sub-agent decision reads only `--cached-read-ratio`.", "## 6. ",
     "the delegation costs of 13.2 read no measured cache count"),
    (CACHE_LEAD, "`OpenAICompatibleProvider` maps `usage.prompt_tokens_details.cached_tokens`", "## 6. ",
     "`OpenAICompatibleProvider.complete` reads `usage.prompt_tokens_details.cached_tokens`"),
    (CACHE_LEAD, "`report --cache` gives each group's `cache_hit_rate`", "### 8.3 ",
     "and `cache_hit_rate`, the first over the second"),
    (CACHE_LEAD, "An adapter for another API keeps `input_tokens` inclusive", "## 6. ",
     "an adapter of another API fills `Completion` by 4.1 v1.587's inclusive rule"),
    (CACHE_LEAD, "Anthropic's Messages API counts cache reads and writes outside its `usage.input_tokens`", "## 6. ",
     "Anthropic's Messages API gives `usage.input_tokens` as the"),
    (CACHE_LEAD, "so its adapter returns the sum of `input_tokens`, `cache_read_input_tokens` and "
     "`cache_creation_input_tokens` as the input", "## 6. ", "so its adapter returns the sum of the three as `input_tokens`"),
]
# each quote v1.673 drops, as v1.666 wrote it, and the lesson of research/production-lessons.md that keeps it word for
# word; the 5.2 bullet names the lesson (no behavioural subsection quotes a source)
UBER_CAPS = '"To avoid imposing strict caps, we implemented real-time spend tracking and automated nudges"'
UBER_ALERTS = '"Alerts at 50/80/100% of expected spend so engineers have time to plan."'
MANUS_V1_673 = ("\"If I had to choose just one metric, I'd argue that the KV-cache hit rate is the single most "
                "important metric for a production-stage AI agent.\"")
QUOTES_V1_673 = [(EST_LEAD, UBER_CAPS, "Spend tiers and nudges, not strict caps"),
                 (EST_LEAD, UBER_ALERTS, "Spend tiers and nudges, not strict caps"),
                 (CACHE_LEAD, MANUS_V1_673, "The cache hit rate is a cost number")]


def v1_673_still_there(readme):
    """Each DROPPED_V1_673 clause and QUOTES_V1_673 quote still in the paragraph it was dropped from."""
    found = paragraphs(readme, PRODUCTION)
    return [clause for lead, clause, *_ in DROPPED_V1_673 + QUOTES_V1_673
            if any(p.startswith(lead) and clause in p for p in found)]


def pointer_problems(text, first, names, pointer, cap=POINTER_CAP):
    """What a pointer paragraph lacks by row PROD1ibbb's rule, in a fixed order; [] when it has all."""
    problems = []
    if len(text.encode("utf-8")) > cap:
        problems.append(f"{len(text.encode('utf-8'))} bytes, over {cap}")
    if not text.startswith(first):
        problems.append("no lead sentence")
    problems += [f"no `{n}`" for n in names if n not in text.split("`")[1::2]]
    if text.count(pointer) != 1:
        problems.append("no pointer")
    if "\u2014" in text or "\u2013" in text:
        problems.append("a dash")
    return problems


def test_the_v1_673_two_are_pointer_paragraphs_and_the_section_under_its_cap():
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES_V1_673}
    assert found == NEW_BYTES_V1_673 and all(n <= POINTER_CAP for n in found.values())
    assert sum(OLD_BYTES_V1_673.values()) - sum(found.values()) == CUT_V1_673 == SECTION_V1_666 - SECTION_V1_673
    # v1.680 (row PROD1j) adds its paragraph in the room v1.673 and v1.674 made, so the section less it is at most
    # v1.673's bytes; v1.682 (row PROD1k) grows it, so the section less it subtracts the growth too, and v1.690
    # (row DEL2c) adds its paragraph after it, so the section less both, and v1.694 (row CACHE2c) adds its
    # paragraph after the v1.673 prompt-cache one, so the section less that too, and v1.703 (row CACHE3d) its
    # paragraph after v1.694's, so the section less that as well; v1.726 (row CHAIN1i) grows two sentences, so
    # the section less that growth too (DOC53's cuts had left room for v1.724 and v1.725)
    assert (size(read("README.md"), PRODUCTION) - ADDED_V1_680 - GROWN_V1_682 - ADDED_V1_690 - ADDED_V1_694
            - ADDED_V1_703 - GROWN_V1_726 - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771
            <= SECTION_V1_673
            < PRODUCTION_CAP_V1_629 == 30_000)
    for lead, (first, names, pointer) in POINTERS_V1_673.items():
        assert pointer_problems(paragraph(lead), first, names, pointer) == [], lead
        assert all(paragraph(lead).count(kept) == 1 for kept in KEPT_V1_673[lead]), lead
    # the budget one keeps no link and the cache one only its lesson's
    assert paragraph(EST_LEAD).count("](") == 0 and paragraph(CACHE_LEAD).count("](") == 1


def test_the_pointer_check_names_what_a_paragraph_lacks():
    first, names, pointer = POINTERS_V1_673[CACHE_LEAD]
    text = paragraph(CACHE_LEAD)
    assert pointer_problems(text, first, names, pointer) == []
    assert pointer_problems(text, first, names, pointer, cap=len(text.encode("utf-8")) - 1) == [
        f"{len(text.encode('utf-8'))} bytes, over {len(text.encode('utf-8')) - 1}"]
    # the cache one's names sit in its lead, so a bare one breaks both (review iter-531 should-fix 2)
    assert pointer_problems(text.replace("`price_cache_write`", "price_cache_write"), first, names, pointer) == [
        "no lead sentence", "no `price_cache_write`"]
    assert pointer_problems(text.replace(pointer, "(`DESIGN.md` 4.1). "), first, names, pointer) == ["no pointer"]
    assert pointer_problems(text.replace("A prompt cache", "The prompt cache", 1), first, names, pointer) == [
        "no lead sentence"]
    # the second sentence is the cache one's lead too, and a bare name is no name (review iter-531 should-fix 2, nit 1)
    assert pointer_problems(text.replace("and a results line its", "and a results row its"), first, names,
                            pointer) == ["no lead sentence"]
    est_first, est_names, est_pointer = POINTERS_V1_673[EST_LEAD]
    assert pointer_problems(paragraph(EST_LEAD).replace("`billing_bound`", "billing_bound"), est_first, est_names,
                            est_pointer) == ["no `billing_bound`"]
    assert pointer_problems(text.replace(" (`DESIGN.md`", " \u2014 (`DESIGN.md`"), first, names, pointer) == [
        "a dash"]


def test_each_clause_and_quote_v1_673_dropped_is_gone_and_stated_where_it_lives():
    design = read("DESIGN.md")
    assert len(DROPPED_V1_673) == 23 and len(QUOTES_V1_673) == 3
    assert v1_673_still_there(read("README.md")) == []
    for lead, clause, heading, phrase in DROPPED_V1_673:
        # a behavioural subsection, never a 5.2 history bullet of the README
        [owner] = [line for line in subsection(design, heading).splitlines() if phrase in line]
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)
    note = read("research/production-lessons.md")
    for lead, quote, lesson in QUOTES_V1_673:
        body = note.split(f"\n### {lesson}\n", 1)[1].split("\n### ", 1)[0]
        assert body.count(quote) == 1, quote
    # the section still links both lessons: step 7 the spend tiers, the cache pointer its own
    section = "\n\n".join(paragraphs(read("README.md"), PRODUCTION))
    assert section.count("(research/production-lessons.md#spend-tiers-and-nudges-not-strict-caps)") == 1
    assert section.count("(research/production-lessons.md#the-cache-hit-rate-is-a-cost-number)") == 1
    assert "neither source gives a saving for its policy" in note


def test_the_v1_673_check_names_a_clause_put_back():
    readme = read("README.md")
    est, cache = paragraph(EST_LEAD), paragraph(CACHE_LEAD)
    one = est.replace(" (`DESIGN.md` 4.6,", "; `budget_report(records, budgets)` gives each budget's `budget_used_pct` "
                      "(`DESIGN.md` 4.6,")
    two = cache.replace("[The cache hit rate", "Manus: " + MANUS_V1_673 + " [The cache hit rate")
    assert one != est and two != cache
    worse = readme.replace(est, one, 1).replace(cache, two, 1)
    assert v1_673_still_there(worse) == ["`budget_report(records, budgets)` gives each budget's `budget_used_pct`",
                                         MANUS_V1_673]
    # a clause in another paragraph is not the dropped one's
    other = "So `budget_report(records, budgets)` gives each budget's `budget_used_pct` from the log."
    elsewhere = readme.replace("\n\n" + est + "\n\n", "\n\n" + est + "\n\n" + other + "\n\n", 1)
    assert elsewhere.count(other) == 1 and v1_673_still_there(elsewhere) == []


def test_design_states_v1_673_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.673 README pointer paragraphs (row PROD1ibbba, the first part of row PROD1ibbb): ")]
    for kept in ("the second paragraph on budgets, on the estimate and strict budgets (v1.600), is cut from 1,455 to 397 "
                 "bytes and the one on the prompt cache (v1.594) from 1,586 to 394",
                 "each a pointer paragraph of at most 400 bytes by row PROD1ibbb's rule",
                 "is stated in 3, 4.1, 4.3, 4.6, 5.1, 5.2, 6, 7, 8.3 or 10, so no subsection gains one",
                 "Uber's two under `Spend tiers and nudges, not strict caps`, which step 7 of the walk-through still links",
                 "Manus's under `The cache hit rate is a cost number`, which the cache one links by that heading",
                 "So the section is 27,028 bytes by the 12.8 measure, 2,972 under v1.629's 30,000-byte cap, which stays",
                 # review iter-531 must-fix 1: the bound is 4.6's charge, for the raised calls 7 names
                 "the bound a strict budget charges a call whose cost is not known (4.6), which 7 limits to a provider "
                 "call that raised by a bug or with cache counts `Model.cost` refuses",
                 "it keeps its lead sentence (the cache one its first two, the second naming the option)",
                 "row PROD1ibbbb makes the paragraph on self-hosted rows (1,450 bytes) a pointer paragraph",
                 "and the section less `LATER` at 21,356, v1.666's 23,606 less 2,250",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.666 README trim (")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.673 (")]
    assert line.startswith("- v1.673 (2026-11-26): docs and tests (5.2, row PROD1i, fourth part). ")
    assert len(line.encode("utf-8")) <= 600


# --- v1.674 (row PROD1ibbbb, the second part of row PROD1ibbb): the self-hosted one a pointer paragraph ---------

# as v1.673 (23b02ba) left it and as v1.674 leaves it; the section by the 12.8 measure and row PROD1i's target
OLD_BYTES_V1_674 = {SELF_LEAD: 1_450}
NEW_BYTES_V1_674 = {SELF_LEAD: 368}
CUT_V1_674, SECTION_V1_674, TARGET_V1_674 = 1_082, 25_946, 26_000
# its lead is its first two sentences, the second naming the option and its five keys, as the cache one's (v1.673)
SELF_SECOND = ('A `models.json` row with `"pricing_basis": "self_hosted"` gives `usd_per_hour`, `tokens_per_hour_in`, '
               '`tokens_per_hour_out`, `utilization` and `input_cost_share`. ')
POINTERS_V1_674 = {
    SELF_LEAD: (SELF_LEAD + SELF_SECOND,
                ["models.json", '"pricing_basis": "self_hosted"', "usd_per_hour", "tokens_per_hour_in",
                 "tokens_per_hour_out", "utilization", "input_cost_share", '"base_model"', '"deployment"'],
                "(`DESIGN.md` 4.1, 5.1, 8.1, 8.3, 10 and 11)."),
}
# what it keeps besides: the fine-tune's two keys, which no other README paragraph names
KEPT_V1_674 = {SELF_LEAD: ['A fine-tune names its base with `"base_model"`, and `"deployment"` records where a model '
                           'runs ']}
# each clause and name v1.674 drops, as v1.673 wrote it, the behavioural DESIGN subsection that states it, and a phrase
# of the line there that says it
DROPPED_V1_674 = [
    (SELF_LEAD, "The loader derives its prices per million tokens from them", "### 4.1 ",
     "since its prices are derived: they are `self_hosted_prices` of the five"),
    (SELF_LEAD, "so it is routed like any model", "### 4.1 ",
     "so a self-hosted model is routed by its measured success at its derived price"),
    # v1.653's caveat (review iter-507 should-fix 3), now 4.1's alone
    (SELF_LEAD, "Its throughputs describe one workload, and its split of the hour between input and output is an "
     "approximation you choose.", "### 4.1 ",
     "The throughputs describe one workload, and the split of an hour between input and output is an approximation "
     "the caller chooses"),
    (SELF_LEAD, "and has its base's family", "### 4.1 ", "So a fine-tune is its base's family"),
    (SELF_LEAD, "so with generator isolation on it never judges its base's output", "### 5.2 ",
     "So with `independent_of_generator` a fine-tune has reason `generator_family` when the generator is its base"),
    (SELF_LEAD, "`api` or `self_hosted`", "### 4.1 ",
     "`deployment` says where the model runs: `\"api\"`, a vendor's endpoint, or `\"self_hosted\"`, weights the caller "
     "serves"),
    (SELF_LEAD, "Decisions, attempt records and the `select` table name a self-hosted model's `pricing_basis`",
     "### 5.1 ", "a registry model's candidate holds that model's `pricing_basis`"),
    (SELF_LEAD, "attempt records", "### 8.1 ",
     "only on an attempt whose `model` is a registry model with `pricing_basis` `\"self_hosted\"`"),
    (SELF_LEAD, "the `select` table", "## 10. ", "gains a `pricing_basis` column right before `list_cost`"),
    (SELF_LEAD, "`report --by pricing_basis` splits a log's spend into that part and the rest", "### 8.3 ",
     "so a log's spend splits into what self-hosted models cost by their hour and the rest"),
    (SELF_LEAD, "`model_routing.demo.run_self_hosted_demo()` routes a fictional fine-tune", "## 11. ",
     "`run_self_hosted_demo() -> dict`, in `demo.py` and not in `__all__`"),
    # review iter-532 should-fix 1: the hour and the list-priced rival each by the line that states it
    (SELF_LEAD, "served at 2 USD an hour", "## 11. ", "`usd_per_hour` 2.0"),
    (SELF_LEAD, "against a list-priced model", "## 11. ", "against a list-priced model by measured success"),
    (SELF_LEAD, "once its own runs clear the bar it is the primary at a twelfth of the list model's cost a call",
     "## 11. ", "one whose own runs clear the bar is the primary at a twelfth of the list model's cost a call"),
    # review iter-532 must-fix 1 and 2: the link and the qualifier, which no DESIGN line stated, are the Why of 4.1's
    # v1.581 line from v1.674
    (SELF_LEAD, "([production lessons](research/production-lessons.md#your-own-trained-model-is-a-candidate-kept-to-the-"
     "tasks-it-was-measured-on))", "### 4.1 ",
     "which is the lesson on your own trained model of `research/production-lessons.md`"),
    (SELF_LEAD, "its own number, with no hourly cost given, not a measurement of this library", "### 4.1 ",
     "for its Firm Knowledge model: its own number, with no hourly cost given, not a measurement of this library"),
]
# the quote v1.674 drops, as v1.673 wrote it, and the lesson of research/production-lessons.md that keeps it
SELF_LESSON = "Your own trained model is a candidate, kept to the tasks it was measured on"
HARVEY_V1_674 = '"completes tasks competitively with leading frontier models while reducing cost per query by 90%."'
QUOTES_V1_674 = [(SELF_LEAD, HARVEY_V1_674, SELF_LESSON)]
SELF_LINK = "(research/production-lessons.md#your-own-trained-model-is-a-candidate-kept-to-the-tasks-it-was-measured-on)"


def v1_674_still_there(readme):
    """Each DROPPED_V1_674 clause and QUOTES_V1_674 quote still in the paragraph it left."""
    found = paragraphs(readme, PRODUCTION)
    return [clause for lead, clause, *_ in DROPPED_V1_674 + QUOTES_V1_674
            if any(p.startswith(lead) and clause in p for p in found)]


def test_the_v1_674_one_is_a_pointer_paragraph_and_the_section_at_most_26000_bytes():
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES_V1_674}
    assert found == NEW_BYTES_V1_674 and all(n <= POINTER_CAP for n in found.values())
    assert sum(OLD_BYTES_V1_674.values()) - sum(found.values()) == CUT_V1_674 == SECTION_V1_673 - SECTION_V1_674
    # review iter-531 nit 2: the section is pinned to its bytes, so a later change to it restates this test;
    # v1.675 (row JUDGE2c) spends some of the room v1.674 made, by its paragraph and the pin paragraph's clause,
    # and v1.680 (row PROD1j) more, by its paragraph, and v1.682 (row PROD1k) more, by that paragraph's clause,
    # and v1.690 (row DEL2c) more, by its paragraph, and v1.694 (row CACHE2c) more, by its paragraph
    assert SECTION_V1_674 <= TARGET_V1_674 < PRODUCTION_CAP_V1_629 == 30_000 and PRODUCTION_CAP_V1_629 - SECTION_V1_674 == 4_054
    assert SECTION_V1_674 + ADDED_V1_675 == SECTION_V1_675
    assert SECTION_V1_675 + ADDED_V1_680 == SECTION_V1_680
    assert SECTION_V1_680 + GROWN_V1_682 == SECTION_V1_682
    assert SECTION_V1_682 + ADDED_V1_690 == SECTION_V1_690
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(read("README.md"), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + MOVED_V1_727 - ADDED_V1_725 - GROWN_V1_726 - ADDED_V1_724 + CUT_V1_717 + CUT_V1_719 == SECTION_V1_690 + ADDED_V1_694 + ADDED_V1_703 == SECTION_V1_703


def test_the_v1_674_one_keeps_its_lead_its_names_and_its_pointer():
    readme = read("README.md")
    for lead, (first, names, pointer) in POINTERS_V1_674.items():
        text = paragraph(lead)
        assert pointer_problems(text, first, names, pointer) == [], lead
        assert all(text.count(kept) == 1 for kept in KEPT_V1_674[lead]), lead
        assert text.endswith(KEPT_V1_674[lead][0] + pointer), lead
        assert text.count("](") == 0, lead
    # the fine-tune's two keys are named nowhere else in README.md, so the pointer keeps them
    assert readme.count('`"base_model"`') == 1 and readme.count('`"deployment"`') == 1


def test_the_v1_674_pointer_check_names_what_it_lacks():
    first, names, pointer = POINTERS_V1_674[SELF_LEAD]
    text = paragraph(SELF_LEAD)
    assert pointer_problems(text, first, names, pointer, cap=len(text.encode("utf-8")) - 1) == [
        f"{len(text.encode('utf-8'))} bytes, over {len(text.encode('utf-8')) - 1}"]
    # a key of the second sentence is the lead's too, while the fine-tune's are names alone
    assert pointer_problems(text.replace("`utilization`", "utilization"), first, names, pointer) == [
        "no lead sentence", "no `utilization`"]
    assert pointer_problems(text.replace('`"base_model"`', '"base_model"'), first, names, pointer) == [
        'no `"base_model"`']
    assert pointer_problems(text.replace(" 10 and 11).", " 10).", 1), first, names, pointer) == ["no pointer"]
    assert pointer_problems(text.replace("is a row priced from its hour", "is priced from its hour"), first, names,
                            pointer) == ["no lead sentence"]


def test_each_clause_and_quote_v1_674_dropped_is_gone_and_stated_where_it_lives():
    design = read("DESIGN.md")
    assert len(DROPPED_V1_674) == 16 and len(QUOTES_V1_674) == 1
    assert v1_674_still_there(read("README.md")) == []
    for lead, clause, heading, phrase in DROPPED_V1_674:
        # a behavioural subsection, never a 5.2 history bullet of the README
        [owner] = [line for line in subsection(design, heading).splitlines() if phrase in line]
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)
    note = read("research/production-lessons.md")
    lesson = note.split(f"\n### {SELF_LESSON}\n", 1)[1].split("\n### ", 1)[0]
    for lead, quote, _ in QUOTES_V1_674:
        assert lesson.count(quote) == 1, quote
    # the quote is the Firm Knowledge model's, as 4.1's Why says
    [result] = [line for line in lesson.splitlines() if line.startswith("- Result: ")]
    assert result.startswith("- Result: its Firm Knowledge model " + HARVEY_V1_674)
    # review iter-532 must-fix 1 and 2: the Why that states the link and the qualifier closes 4.1's v1.581 line
    [owner] = [line for line in subsection(design, "### 4.1 ").splitlines()
               if "which is the lesson on your own trained model of" in line]
    assert owner.startswith("- v1.581 self-hosted pricing (row SELF1a): ")
    assert owner.endswith(". Why (v1.674, row PROD1ibbbb): a model a team trains or serves itself is a route like any "
                          "other, which is the lesson on your own trained model of `research/production-lessons.md`, "
                          "where Harvey reports a 90% cut in cost per query for its Firm Knowledge model: its own number, "
                          "with no hourly cost given, not a measurement of this library.")
    # the section still links the lesson twice: step 5 of the walk-through and the paragraph on task scope
    section = "\n\n".join(paragraphs(read("README.md"), PRODUCTION))
    assert section.count(SELF_LINK) == 2
    assert SELF_LINK in walk_parts(read("README.md"))[1][4] and SELF_LINK in paragraph(SCOPE_LEAD)


def test_the_v1_674_check_names_a_clause_put_back():
    readme = read("README.md")
    text = paragraph(SELF_LEAD)
    back = text.replace(" (`DESIGN.md` 4.1,", "; `report --by pricing_basis` splits a log's spend into that part and the "
                        "rest (`DESIGN.md` 4.1,")
    assert back != text
    assert v1_674_still_there(readme.replace(text, back, 1)) == [
        "`report --by pricing_basis` splits a log's spend into that part and the rest"]
    # a clause in another paragraph is not the dropped one's
    other = "So `report --by pricing_basis` splits a log's spend into that part and the rest."
    elsewhere = readme.replace("\n\n" + text + "\n\n", "\n\n" + text + "\n\n" + other + "\n\n", 1)
    assert elsewhere.count(other) == 1 and v1_674_still_there(elsewhere) == []


def test_design_states_v1_674_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.674 README pointer paragraph (row PROD1ibbbb, the second part of row PROD1ibbb): ")]
    for kept in ("the paragraph on self-hosted rows (v1.585) is cut from 1,450 to 368 bytes, a pointer paragraph by row "
                 "PROD1ibbb's rule (SCOUT iter 530)",
                 "it keeps its lead sentence and the one after it, which names the option",
                 "a fine-tune's `\"base_model\"` and `\"deployment\"`, which no other README paragraph names",
                 "and its one pointer to this file (4.1, 5.1, 8.1, 8.3, 10 and 11)",
                 "is stated in 4.1, 5.1, 5.2, 8.1, 8.3, 10 or 11, and `DROPPED_V1_674` pins it",
                 # review iter-532 must-fix 1 and 2
                 "the link and the qualifier of the Harvey sentence, which no line stated, are 4.1's from this version, "
                 "a Why on its v1.581 line",
                 "the caveat v1.653 brought back that its throughputs describe one workload",
                 "which step 5 of the walk-through and the paragraph on task scope still link",
                 "under `Your own trained model is a candidate, kept to the tasks it was measured on` (`QUOTES_V1_674`)",
                 "So the section is 25,946 bytes by the 12.8 measure, at most row PROD1i's 26,000 and 4,054 under "
                 "v1.629's 30,000-byte cap, which stays",
                 "the section less `LATER` is 20,274, v1.673's 21,356 less 1,082",
                 "with this part rows PROD1ibbb, PROD1ibb, PROD1ib and PROD1i close",
                 "tests/test_self_hosted_demo.py restates its pins of it",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.673 README pointer paragraphs (")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.674 (")]
    assert line.startswith("- v1.674 (2026-11-26): docs and tests (5.2, row PROD1i, fifth part). ")
    assert line.count("4.1 gaining a Why with the link's lesson and the Harvey number's qualifier") == 1
    assert len(line.encode("utf-8")) <= 600


# --- v1.675 (row JUDGE2c, the third part of row JUDGE2): the self-consistency minimum -----------------------------

# the new paragraph's own bytes, LATER's eighth entry less its blank line, and the pin paragraph's clause on 5.2
# rules 5g and 5h (v1.668), which tests/test_pin_docs.py's HARD reads; tests/test_self_consistency_docs.py checks
# the paragraph's claims
CONSISTENCY_BYTES_V1_675 = 827
PIN_CLAUSE_V1_675 = ", inconsistent or of unknown consistency under `min_self_consistency`"
GROWN_V1_675 = {PIN_LEAD: 69}
ADDED_V1_675 = CONSISTENCY_BYTES_V1_675 + 2 + sum(GROWN_V1_675.values())
SECTION_V1_675 = 26_844


def test_the_v1_675_paragraph_and_clause_and_the_section_at_its_bytes():
    text = read("README.md")
    assert LATER[7] == (CONSISTENCY_LEAD, CONSISTENCY_BYTES_V1_675 + 2)  # the eighth entry; v1.680's follows it
    assert len(paragraph(CONSISTENCY_LEAD).encode("utf-8")) == CONSISTENCY_BYTES_V1_675
    pin = paragraph(PIN_LEAD)
    assert pin.count(PIN_CLAUSE_V1_675) == 1 and len(PIN_CLAUSE_V1_675.encode("utf-8")) == GROWN_V1_675[PIN_LEAD]
    assert len(pin.encode("utf-8")) == NEW_BYTES_V1_666[PIN_LEAD] + GROWN_V1_675[PIN_LEAD] == 1_793
    assert pin.count("rules 1 to 5h of `DESIGN.md` 5.2") == 1 and "5f" not in pin
    # the section is pinned to its bytes, so a later change to it restates this test (review iter-531 nit 2):
    # v1.680 (row PROD1j) adds its paragraph after this one, v1.682 (row PROD1k) grows that paragraph, v1.690
    # (row DEL2c) adds its paragraph after that one, and v1.694 (row CACHE2c) one after the prompt-cache one
    assert SECTION_V1_675 == SECTION_V1_674 + ADDED_V1_675 < PRODUCTION_CAP_V1_629 == 30_000
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_675 == 3_156
    assert SECTION_V1_675 + ADDED_V1_680 + GROWN_V1_682 == SECTION_V1_682
    assert SECTION_V1_682 + ADDED_V1_690 == SECTION_V1_690
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + MOVED_V1_727 - ADDED_V1_725 - GROWN_V1_726 - ADDED_V1_724 + CUT_V1_717 + CUT_V1_719 == SECTION_V1_690 + ADDED_V1_694 + ADDED_V1_703 == SECTION_V1_703
    assert size(without_later(text), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 + MOVED_EXAMPLE_V1_727 - ADDED_V1_725 - GROWN_V1_726 + CUT_V1_717 + CUT_V1_719 == 20_343


def test_design_states_v1_675_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.675 README self-consistency minimum (row JUDGE2c, the third part of JUDGE2; ")]
    for kept in ("The new paragraph is 827 bytes, the eighth entry of tests/test_readme_trim.py's `LATER`",
                 "the pin paragraph grows from 1,724 to 1,793 bytes",
                 "so the section is 26,844 bytes by the 12.8 measure, 3,156 under v1.629's 30,000-byte cap, which stays",
                 "the section less `LATER` is 20,343, v1.674's 20,274 and the clause's 69 bytes",
                 "says the hard checks a pin keeps are rules 1 to 5h, where it said 1 to 5f",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.674 README pointer paragraph (")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.675 (")]
    assert line.startswith("- v1.675 (2026-11-26): docs and tests (5.2, row JUDGE2, third part). ")
    assert line.count("so the section is 26,844 bytes, 3,156 under the 30,000-byte cap") == 1
    assert len(line.encode("utf-8")) <= 600


# --- v1.680 (row PROD1j): the pair route ----------------------------------------------------------------------------

# the new paragraph's own bytes, LATER's ninth entry less its blank line; tests/test_pair_route_docs.py checks its
# claims, its names and its link
PAIR_BYTES_V1_680, PAIR_CAP_V1_680 = 587, 600
ADDED_V1_680 = PAIR_BYTES_V1_680 + 2
SECTION_V1_680 = 27_433


def test_the_v1_680_paragraph_and_the_section_at_its_bytes():
    text = read("README.md")
    # v1.682 (row PROD1k) grows the paragraph by its budgets clause, so LATER's ninth entry and the section add it;
    # v1.690 (row DEL2c) appends the tenth entry, the section's last, v1.694 (row CACHE2c) the eleventh and
    # v1.703 (row CACHE3d) the twelfth
    assert LATER[8] == (PAIR_LEAD, ADDED_V1_680 + GROWN_V1_682) and len(LATER) == 16  # v1.762 (row DEL3a) appends the fourteenth, v1.771 (row BATCH1g) the fifteenth, v1.804 (row BUDGET2d2) the sixteenth
    assert len(paragraph(PAIR_LEAD).encode("utf-8")) == PAIR_BYTES_V1_680 + GROWN_V1_682 <= PAIR_CAP_V1_680
    # the section is pinned to its bytes, so a later change to it restates this test (review iter-531 nit 2)
    assert SECTION_V1_680 == SECTION_V1_675 + ADDED_V1_680 < PRODUCTION_CAP_V1_629 == 30_000
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_680 == 2_567
    assert SECTION_V1_680 + GROWN_V1_682 == SECTION_V1_682
    assert SECTION_V1_682 + ADDED_V1_690 == SECTION_V1_690
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + MOVED_V1_727 - ADDED_V1_725 - GROWN_V1_726 - ADDED_V1_724 + CUT_V1_717 + CUT_V1_719 == SECTION_V1_690 + ADDED_V1_694 + ADDED_V1_703 == SECTION_V1_703
    # the paragraph is in LATER, so the section less LATER keeps v1.675's bytes
    assert size(without_later(text), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 + MOVED_EXAMPLE_V1_727 - ADDED_V1_725 - GROWN_V1_726 + CUT_V1_717 + CUT_V1_719 == 20_343


def test_design_states_v1_680_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines() if line.startswith("- v1.680 README pair route (row PROD1j; ")]
    for kept in ("ends with one paragraph of at most 600 bytes on routing a delegating harness's root and sub-agent "
                 "models as a pair, right after the one on the self-consistency minimum (v1.675)",
                 "The new paragraph is 587 bytes, the ninth entry of tests/test_readme_trim.py's `LATER`",
                 "so the section is 27,433 bytes by the 12.8 measure, 2,567 under v1.629's 30,000-byte cap, which stays",
                 "the section less `LATER` stays 20,343",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.675 README self-consistency minimum (")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.680 (")]
    assert line.startswith("- v1.680 (2026-11-27): docs and tests (5.2, row PROD1j). ")
    assert line.count(", so the section is 27,433 bytes, 2,567 under the 30,000-byte cap. ") == 1
    assert line.endswith(" README.md transcripts and every evidence file keep their bytes.")
    assert len(line.encode("utf-8")) <= 600


# --- v1.682 (row PROD1k, review iter-538 should-fix 1): the pair paragraph and budgets --------------------------

# the paragraph's growth: `, held and settled on your budgets` (34 bytes) less `at its tokens there ` (20) and
# `your` for `the` (1); tests/test_pair_route_docs.py checks the new words on the library
CLAUSE_V1_682 = ", held and settled on your budgets"
CUT_V1_682 = ("each side priced at its tokens there from a results row's", "each side priced from a results row's")
GROWN_V1_682 = 13
PAIR_BYTES_V1_682 = 600
SECTION_V1_682 = 27_446


def test_the_v1_682_paragraph_and_the_section_at_its_bytes():
    text = read("README.md")
    pair = paragraph(PAIR_LEAD)
    assert pair.count("`Executor.call_pair` runs the harness on the pair" + CLAUSE_V1_682 + " (`DESIGN.md` ") == 1
    old, new = CUT_V1_682
    assert pair.count(new) == 1 and old not in pair and "your harness" not in pair
    assert len(CLAUSE_V1_682.encode("utf-8")) - (len(old) - len(new)) - 1 == GROWN_V1_682
    assert len(pair.encode("utf-8")) == PAIR_BYTES_V1_682 == PAIR_BYTES_V1_680 + GROWN_V1_682 <= PAIR_CAP_V1_680
    assert LATER[8] == (PAIR_LEAD, PAIR_BYTES_V1_682 + 2)
    # the section is pinned to its bytes, so a later change to it restates this test (review iter-531 nit 2):
    # v1.690 (row DEL2c) adds its paragraph after this one, and v1.694 (row CACHE2c) one after the prompt-cache one
    assert SECTION_V1_682 == SECTION_V1_680 + GROWN_V1_682 < PRODUCTION_CAP_V1_629 == 30_000
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_682 == 2_554
    assert SECTION_V1_682 + ADDED_V1_690 == SECTION_V1_690
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + MOVED_V1_727 - ADDED_V1_725 - GROWN_V1_726 - ADDED_V1_724 + CUT_V1_717 + CUT_V1_719 == SECTION_V1_690 + ADDED_V1_694 + ADDED_V1_703 == SECTION_V1_703
    # the paragraph is in LATER, so the section less LATER keeps v1.675's bytes
    assert size(without_later(text), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 + MOVED_EXAMPLE_V1_727 - ADDED_V1_725 - GROWN_V1_726 + CUT_V1_717 + CUT_V1_719 == 20_343
    # README names no DESIGN version, so the clause names none either
    assert "v1." not in text


def test_design_states_v1_682_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.682 README pair paragraph and budgets (row PROD1k, review iter-538 should-fix 1; ")]
    for kept in ("says that `Executor.call_pair` runs the harness on the pair, held and settled on your budgets",
                 "`each side priced at its tokens there from a results row's` becomes `each side priced from a results "
                 "row's`, and `your harness` becomes `the harness`",
                 "So the paragraph grows from 587 to 600 bytes and the ninth entry of tests/test_readme_trim.py's "
                 "`LATER` from 589 to 602",
                 "the section from 27,433 to 27,446 bytes by the 12.8 measure, 2,554 under v1.629's 30,000-byte cap, "
                 "which stays; the section less `LATER` stays 20,343",
                 "that a strict budget that applies refuses every pair, as unbounded (7 v1.681; row DEL1j)",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.680 README pair route (row PROD1j; ")
    assert lines[lines.index(mine) - 1].count("(7 v1.678; row DEL1g, after which 7 v1.681 runs it on one and v1.682 "
                                              "says so).") == 1
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.682 (")]
    assert line.startswith("- v1.682 (2026-11-27): docs and tests (5.2, row PROD1k). ")
    assert line.count(", so the section is 27,446 bytes, 2,554 under the 30,000-byte cap. ") == 1
    assert line.endswith(" README.md transcripts and every evidence file keep their bytes.")
    assert len(line.encode("utf-8")) <= 600


# --- v1.690 (row DEL2c, the remainder of row DEL2b): following delegation advice -----------------------------

# the new paragraph's own bytes, LATER's tenth entry less its blank line; tests/test_delegation_follow_docs.py
# checks its claims, its names and its link
FOLLOW_BYTES_V1_690, FOLLOW_CAP_V1_690 = 598, 600
ADDED_V1_690 = FOLLOW_BYTES_V1_690 + 2
SECTION_V1_690 = 28_046


def test_the_v1_690_paragraph_and_the_section_at_its_bytes():
    text = read("README.md")
    # v1.694 (row CACHE2c) appends the eleventh entry, a paragraph after the prompt-cache one, and v1.703
    # (row CACHE3d) the twelfth, one after that, so this one stayed the section's last until v1.724 (row CHAIN1g)
    # put the workflow paragraph after it (test_the_section_ends_with_its_later_paragraphs_in_the_order_added)
    assert LATER[9] == (FOLLOW_LEAD, ADDED_V1_690) and len(LATER) == 16  # v1.762 (row DEL3a) appends the fourteenth, v1.771 (row BATCH1g) the fifteenth, v1.804 (row BUDGET2d2) the sixteenth
    assert len(paragraph(FOLLOW_LEAD).encode("utf-8")) == FOLLOW_BYTES_V1_690 <= FOLLOW_CAP_V1_690
    # the section is pinned to its bytes, so a later change to it restates this test (review iter-531 nit 2):
    # v1.694 (row CACHE2c) adds its paragraph after the prompt-cache one
    assert SECTION_V1_690 == SECTION_V1_682 + ADDED_V1_690 < PRODUCTION_CAP_V1_629 == 30_000
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + MOVED_V1_727 - ADDED_V1_725 - GROWN_V1_726 - ADDED_V1_724 + CUT_V1_717 + CUT_V1_719 == SECTION_V1_690 + ADDED_V1_694 + ADDED_V1_703 == SECTION_V1_703
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_690 == 1_954
    # the paragraph is in LATER, so the section less LATER keeps v1.675's bytes
    assert size(without_later(text), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 + MOVED_EXAMPLE_V1_727 - ADDED_V1_725 - GROWN_V1_726 + CUT_V1_717 + CUT_V1_719 == 20_343
    # README names no DESIGN version, so the paragraph names none either
    assert "v1." not in text


def test_design_states_v1_690_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.690 README delegation follow (row DEL2c, the remainder of row DEL2b; ")]
    for kept in ("ends with one paragraph of at most 600 bytes on checking whether an agent takes the hand-offs it "
                 "is advised to, right after the one on the pair route (v1.680, v1.682)",
                 "The new paragraph is 598 bytes, the tenth entry of tests/test_readme_trim.py's `LATER`",
                 "so the section is 28,046 bytes by the 12.8 measure, 1,954 under v1.629's 30,000-byte cap, which stays",
                 "the section less `LATER` stays 20,343",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.682 README pair paragraph and budgets (row PROD1k, ")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.690 (")]
    assert line.startswith("- v1.690 (2026-11-27): docs and tests (5.2, row DEL2c). ")
    assert line.count(", so the section is 28,046 bytes, 1,954 under the 30,000-byte cap. ") == 1
    assert line.endswith(" README.md transcripts and every evidence file keep their bytes.")
    assert len(line.encode("utf-8")) <= 600


# --- v1.694 (row CACHE2c, the remainder of row CACHE2): the cache-miss check ----------------------------------

# the new paragraph's own bytes, LATER's eleventh entry less its blank line; tests/test_cache_miss_docs.py checks
# its claims, its names and its pointer
CACHE_MISS_BYTES_V1_694, CACHE_MISS_CAP_V1_694 = 295, 300
ADDED_V1_694 = CACHE_MISS_BYTES_V1_694 + 2
SECTION_V1_694 = 28_343


def test_the_v1_694_paragraph_and_the_section_at_its_bytes():
    text = read("README.md")
    # v1.703 (row CACHE3d) appends LATER's twelfth entry, its paragraph right after this one
    assert LATER[10] == (CACHE_MISS_LEAD, ADDED_V1_694) and len(LATER) == 16  # v1.762 (row DEL3a) appends the fourteenth, v1.771 (row BATCH1g) the fifteenth, v1.804 (row BUDGET2d2) the sixteenth
    assert len(paragraph(CACHE_MISS_LEAD).encode("utf-8")) == CACHE_MISS_BYTES_V1_694 <= CACHE_MISS_CAP_V1_694
    # LATER's eleventh entry, not the section's last paragraph: it sits right after the prompt-cache one, and from
    # v1.727 (row DOC55) the delegation-follow one ends the section again (review iter-593 nit 2)
    found = paragraphs(text, PRODUCTION)
    at = found.index(paragraph(CACHE_MISS_LEAD))
    assert found[at - 1].startswith(CACHE_LEAD) and ends_with_the_prices_check(found)   # v1.731 (row PRICE1d)
    # the section is pinned to its bytes, so a later change to it restates this test (review iter-531 nit 2):
    # v1.703 (row CACHE3d) adds its paragraph after this one
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + MOVED_V1_727 - ADDED_V1_725 - GROWN_V1_726 - ADDED_V1_724 + CUT_V1_717 + CUT_V1_719 - ADDED_V1_703 == SECTION_V1_694 == SECTION_V1_690 + ADDED_V1_694 < PRODUCTION_CAP_V1_629
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_694 == 1_657
    # the paragraph is in LATER, so the section less LATER keeps v1.675's bytes
    assert size(without_later(text), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 + MOVED_EXAMPLE_V1_727 - ADDED_V1_725 - GROWN_V1_726 + CUT_V1_717 + CUT_V1_719 == 20_343
    # README names no DESIGN version, so the paragraph names none either
    assert "v1." not in text


def test_design_states_v1_694_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.694 README cache-miss check (row CACHE2c, the remainder of row CACHE2; ")]
    for kept in ("gains one paragraph of at most 300 bytes on the cache-miss check, right after the one on the "
                 "prompt cache (v1.673), before the first on budgets",
                 "The new paragraph is 295 bytes, the eleventh entry of tests/test_readme_trim.py's `LATER`",
                 "so the section is 28,343 bytes by the 12.8 measure, 1,657 under v1.629's 30,000-byte cap, which stays",
                 "the section less `LATER` stays 20,343",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.690 README delegation follow (row DEL2c, ")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.694 (")]
    assert line.startswith("- v1.694 (2026-11-27): docs and tests (5.2, row CACHE2c). ")
    assert line.count(", so the section is 28,343 bytes, 1,657 under the 30,000-byte cap. ") == 1
    assert line.endswith(" README.md transcripts and every evidence file keep their bytes.")
    assert len(line.encode("utf-8")) <= 600


# --- v1.703 (row CACHE3d, the remainder of row CACHE3): a session's switch ------------------------------------

# the new paragraph's own bytes, LATER's twelfth entry less its blank line; tests/test_session_cli.py checks its
# claims, its command, its place and its pointer, and the DESIGN and changelog lines that state it
SESSION_BYTES_V1_703, SESSION_CAP_V1_703 = 296, 300
ADDED_V1_703 = SESSION_BYTES_V1_703 + 2
SECTION_V1_703 = 28_641


def test_the_v1_703_paragraph_and_the_section_at_its_bytes():
    text = read("README.md")
    assert LATER[11] == LATER[-5] == (SESSION_LEAD, ADDED_V1_703) and len(LATER) == 16  # v1.762 (row DEL3a) appends the fourteenth, v1.771 (row BATCH1g) the fifteenth, v1.804 (row BUDGET2d2) the sixteenth
    assert len(paragraph(SESSION_LEAD).encode("utf-8")) == SESSION_BYTES_V1_703 <= SESSION_CAP_V1_703
    # LATER's last entry until v1.724 (row CHAIN1g), at LATER[-2] since, and never the section's last paragraph: it
    # sits right after the cache-miss one
    found = paragraphs(text, PRODUCTION)
    at = found.index(paragraph(SESSION_LEAD))
    assert found[at - 1].startswith(CACHE_MISS_LEAD) and found[at + 1].startswith(BUDGET_LEAD)
    # from v1.727 (row DOC55) it ended the section again (review iter-593 nit 2), and from v1.731 (row PRICE1d) the
    # sentence on `prices --check` and its transcript follow it
    assert ends_with_the_prices_check(found)
    # the section is pinned to its bytes, so a later change to it restates this test (review iter-531 nit 2)
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + MOVED_V1_727 - ADDED_V1_725 - GROWN_V1_726 - ADDED_V1_724 + CUT_V1_717 + CUT_V1_719 == SECTION_V1_703 == SECTION_V1_694 + ADDED_V1_703 < PRODUCTION_CAP_V1_629 == 30_000
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_703 == 1_359
    # the paragraph is in LATER, so the section less LATER keeps v1.675's bytes
    assert size(without_later(text), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 + MOVED_EXAMPLE_V1_727 - ADDED_V1_725 - GROWN_V1_726 + CUT_V1_717 + CUT_V1_719 == 20_343
    # README names no DESIGN version, so the paragraph names none either
    assert "v1." not in text


# --- v1.717 (row DOC53a, the first part of row DOC53): the one on procedures a pointer paragraph --------------------

# as v1.716 (2df26f8) left it and as v1.717 leaves it; the section and the section less LATER by the 12.8 measure
OLD_BYTES_V1_717 = {PROC_LEAD: 1_429}
NEW_BYTES_V1_717 = {PROC_LEAD: 400}
CUT_V1_717, SECTION_V1_717, WITHOUT_LATER_V1_717 = 1_029, 27_612, 19_314
# its lead sentence, the option's names in backticks and its one pointer, by row PROD1ibbb's rule (v1.673)
POINTERS_V1_717 = {
    PROC_LEAD: (PROC_LEAD,
                ["Procedure(name, version, fn, max_model_calls=..., max_tool_calls=..., model=...)",
                 "proc:<name>@<version>+<model>", "select(..., procedures=[...])", "Executor.call(..., procedures=[...])",
                 "model_routing.demo.run_procedure_demo()"],
                "(`DESIGN.md` 4.3, 4.5, 5.2, 7, 8.1 and 11)."),
}
# each clause and name v1.717 drops, as v1.716 wrote it, the behavioural DESIGN subsection that states it, and a phrase
# of the line there that says it, or a tuple of phrases, each on its own line, when two lines state it between them
# (v1.718, row T42: each phrase states its clause, none only locates the line)
DROPPED_V1_717 = [
    (PROC_LEAD, "is your code for a job's fixed steps", "### 4.5 ",
     "a recurring job's fixed steps (submit, poll, batch, shape a result) can run as code instead of model turns"),
    (PROC_LEAD, "with a declared bound on the model calls and tool calls one run makes", "### 4.5 ",
     "A procedure is that code with a declared bound on its model calls and tool calls"),
    (PROC_LEAD, "it is a candidate beside the models", "### 5.2 ",
     "Each procedure is a candidate after the registry models and any cascades, in the order given"),
    # the v1.577 line's example: rules 6 to 8 judge a procedure against the task's bar, as a model is judged
    (PROC_LEAD, "against the task's bar", "### 5.2 ", "at 80 of 100 (0.711171) the procedure is `below_bar`"),
    # 5.2 states that the route is priced at its mean; 4.3 defines `mean_cost`, so the pointer keeps 4.3 (review
    # iter-581 should-fix 1)
    (PROC_LEAD, "priced at its measured mean cost per run", "### 5.2 ",
     "Its `list_cost` is its `mean_cost` (4.3 v1.577) once it has trials"),
    (PROC_LEAD, "In the executor a run that raises or fails `validate` falls back to the next route", "## 7. ",
     "an `error` or `invalid` one moves on to the next route entry as a model's does"),
    (PROC_LEAD, "and its records carry `procedure`, `procedure_version`, `model_calls`, `tool_calls` and `tool_cost_usd`",
     "### 8.1 ", "`tool_cost_usd` (number, or null when it raised), in that order"),
    (PROC_LEAD, "runs a submit, poll and fetch job both ways on fictional models, by model turns and in code", "## 11. ",
     "between an agent route that does it by model turns and a procedure that does it in code"),
    # `@1` fetches early (the calibration line) and its stage is `below_bar` (the Stages line); the next entry pins that
    # stage's primary, the model
    (PROC_LEAD, "A version that fetches too early stays under the bar and is never routed", "## 11. ",
     ("(it fetches early on every job that needs 4 or 5 polls)", "`below_bar`, on the agent's and `@1`'s rows, `p` = `@1`")),
    (PROC_LEAD, "and the fixed version is the primary once its own runs clear it", "## 11. ",
     "they give `insufficient_samples`, `below_bar` and `passes`, with primary `demo/atlas-mid`, `demo/atlas-mid` and "
     "`@2`'s ID"),
    # no DESIGN line stated Uber's cuts or their qualifier, so 4.5's Why states them from v1.717
    (PROC_LEAD, "and reports that this cut tokens by more than 50% on small SQL results and by more than 90% on bulk work",
     "### 4.5 ", "more than 50% on small SQL results and more than 90% on bulk work"),
    (PROC_LEAD, "its own token counts, with no quality figure for the scripts, not a measurement of this library", "### 4.5 ",
     "its own token counts, with no quality figure for the scripts, not a measurement of this library"),
]
# what v1.717 drops on Uber's write-up, as v1.716 wrote it, and a phrase of the note's lesson that states it
PROC_LESSON = "Keep tool schemas and polling out of the model's context"
UBER_V1_717 = '"the loop runs in a subprocess, and only the summary comes back."'
NOTE_V1_717 = [
    (PROC_LEAD, "Uber runs such work as scripts", "runs recurring tool work in scripts"),
    (PROC_LEAD, "by more than 50% on small SQL results", "code-mode reduces token usage by more than 50%."),
    (PROC_LEAD, "by more than 90% on bulk work", "the savings compound to more than 90%."),
    (PROC_LEAD, "with no quality figure for the scripts",
     "The counts are tokens, not dollars, and the post gives no quality figure for the scripts."),
]
QUOTES_V1_717 = [(PROC_LEAD, UBER_V1_717, PROC_LESSON)]
PROC_LINK = "(research/production-lessons.md#keep-tool-schemas-and-polling-out-of-the-models-context)"
# row DOC53: the link targets `## Running it in production` held at b7b2d24 (`git show b7b2d24:README.md`), in their
# first order; each stays in README.md, or in the file a later part moves its text to, which restates this list
LINKS_B7B2D24 = [
    "#how-a-model-is-chosen",
    "research/production-lessons.md#benchmark-the-real-work-then-take-the-cheapest-setup-that-holds-quality",
    "research/production-lessons.md#a-catalogue-of-models-does-not-pick-one-and-a-stand-in-model-must-clear-the-same-bar",
    "research/production-lessons.md#effort-harness-and-batch-size-are-part-of-the-measured-setup",
    "research/production-lessons.md#keep-tool-schemas-and-polling-out-of-the-models-context",
    "research/production-lessons.md#your-own-trained-model-is-a-candidate-kept-to-the-tasks-it-was-measured-on",
    "research/production-lessons.md#keep-the-prompt-prefix-the-same-byte-for-byte",
    "research/production-lessons.md#spend-tiers-and-nudges-not-strict-caps",
    "research/production-lessons.md#switch-models-only-on-locked-data-and-a-significant-result",
    "research/production-lessons.md#the-price-of-a-given-score-falls-fast-and-unevenly-date-the-prices-and-re-run-the-choice",
    "research/production-lessons.md#price-cache-writes-and-set-the-caches-life-by-how-the-work-pauses",
    "evidence/livecodebench-variants/RESULTS.md",
    "research/production-lessons.md#the-cache-hit-rate-is-a-cost-number",
    "https://doi.org/10.3102/1076998611411915",
    "research/production-lessons.md#test-a-model-before-the-switch-and-re-run-the-tests-on-the-models-in-production-every-day",
    "#limitations-and-non-goals-v1",
    "research/production-lessons.md#choose-a-cheap-judge-by-agreement-with-strong-judges-then-batch-its-criteria",
    "research/production-lessons.md#the-orchestrator-gets-the-strong-model-the-readers-can-be-cheap",
    "research/production-lessons.md#under-delegation-is-a-failure-you-can-measure-and-depth-needs-a-cap",
]
# v1.718 (row T42): the five record keys the v1.717 clause drops, each in backticks on 8.1's v1.578 line (review
# iter-581 should-fix 2)
RECORD_CLAUSE_V1_717 = "and its records carry `procedure`, `procedure_version`, `model_calls`, `tool_calls` and `tool_cost_usd`"
RECORD_KEYS_V1_717 = ["procedure", "procedure_version", "model_calls", "tool_calls", "tool_cost_usd"]


def phrases_of(phrase):
    """A DROPPED_V1_717 entry's phrases: the one string, or each of its tuple."""
    return (phrase,) if isinstance(phrase, str) else phrase


def keys_missing(line, keys=RECORD_KEYS_V1_717):
    """Each key the line does not hold in backticks, in the list's order; [] when it holds them all."""
    return [k for k in keys if f"`{k}`" not in line]


def unresolved_links(targets=LINKS_B7B2D24, root=ROOT):
    """Each target that does not resolve, with why: a `#anchor` to a heading of README.md, a `path#anchor` to a heading
    of that file, a path to a file and a URL to the `https://doi.org/10.<registrant>/<suffix>` form, which no test
    fetches; [] when all resolve (review iter-581 nit 7, review iter-582 nit 3)."""
    problems = []
    for target in targets:
        if "://" in target:
            if not re.fullmatch(r"https://doi\.org/10\.\d{4,9}/\S+", target):
                problems.append(f"{target}: not a DOI URL")
            continue
        path, _, anchor = target.partition("#")
        file = root / (path or "README.md")
        if not file.is_file():
            problems.append(f"{target}: no such file")
        elif anchor and anchor not in anchors(file.read_text(encoding="utf-8")):
            problems.append(f"{target}: no such heading")
    return problems


def v1_717_still_there(readme):
    """Each DROPPED_V1_717 and NOTE_V1_717 clause and QUOTES_V1_717 quote still in the paragraph it left."""
    found = paragraphs(readme, PRODUCTION)
    return [clause for lead, clause, *_ in DROPPED_V1_717 + NOTE_V1_717 + QUOTES_V1_717
            if any(p.startswith(lead) and clause in p for p in found)]


def lost_links(readme, targets=LINKS_B7B2D24):
    """Each target no Markdown link of `readme` names, in the list's order; [] when README keeps them all."""
    return [t for t in targets if f"]({t})" not in readme]


def test_the_v1_717_one_is_a_pointer_paragraph_and_the_section_at_its_bytes():
    text = read("README.md")
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES_V1_717}
    assert found == NEW_BYTES_V1_717 and all(n <= POINTER_CAP for n in found.values())
    assert sum(OLD_BYTES_V1_717.values()) - sum(found.values()) == CUT_V1_717 == SECTION_V1_703 - SECTION_V1_717
    # the section is pinned to its bytes, so a later change to it restates this test (review iter-531 nit 2); row
    # DOC53's done line asks for 26,000 or less, so row DOC53b makes the rest, which v1.719 cuts
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + MOVED_V1_727 - ADDED_V1_725 - GROWN_V1_726 - ADDED_V1_724 + CUT_V1_719 == SECTION_V1_717 < PRODUCTION_CAP_V1_629 == 30_000
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_717 == 2_388 and SECTION_V1_717 - 26_000 == 1_612
    assert size(without_later(text), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 + MOVED_EXAMPLE_V1_727 - ADDED_V1_725 - GROWN_V1_726 + CUT_V1_719 == WITHOUT_LATER_V1_717
    # the paragraph is not in LATER, so LATER keeps its twelve entries and their bytes (thirteen from v1.724)
    # (fourteen from v1.762, row DEL3a)
    assert len(LATER) == 16 and PROC_LEAD not in [lead for lead, _ in LATER]
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - size(without_later(text), PRODUCTION) == sum(b for l, b in LATER if l not in MOVED_LEADS_V1_727)


def test_the_v1_717_one_keeps_its_lead_its_names_and_its_pointer():
    for lead, (first, names, pointer) in POINTERS_V1_717.items():
        text = paragraph(lead)
        assert pointer_problems(text, first, names, pointer) == [], lead
        assert text.endswith(pointer) and text.count("](") == 0, lead
    # it stays in its place, after the one on variants and before the self-hosted pointer
    found = paragraphs(read("README.md"), PRODUCTION)
    at = found.index(paragraph(PROC_LEAD))
    assert found[at - 1].startswith(VAR_LEAD) and found[at + 1].startswith(SELF_LEAD)


def test_the_v1_717_pointer_check_names_what_it_lacks():
    first, names, pointer = POINTERS_V1_717[PROC_LEAD]
    text = paragraph(PROC_LEAD)
    assert pointer_problems(text, first, names, pointer, cap=399) == ["400 bytes, over 399"]
    assert pointer_problems(text.replace("`proc:<name>@<version>+<model>`", "proc:<name>@<version>+<model>"), first,
                            names, pointer) == ["no `proc:<name>@<version>+<model>`"]
    assert pointer_problems(text.replace(" 8.1 and 11).", " 8.1).", 1), first, names, pointer) == ["no pointer"]
    assert pointer_problems(text.replace("can be a route of its own", "is a route"), first, names, pointer) == [
        "no lead sentence"]


def test_each_clause_and_quote_v1_717_dropped_is_gone_and_stated_where_it_lives():
    design = read("DESIGN.md")
    assert len(DROPPED_V1_717) == 12 and len(NOTE_V1_717) == 4 and len(QUOTES_V1_717) == 1
    assert v1_717_still_there(read("README.md")) == []
    for lead, clause, heading, phrase in DROPPED_V1_717:
        # a tuple pins at least one phrase (review iter-582 nit 2)
        assert phrases_of(phrase), clause
        for one in phrases_of(phrase):
            # a behavioural subsection, never a 5.2 history bullet of the README
            [owner] = [line for line in subsection(design, heading).splitlines() if one in line]
            assert "README" not in owner.split(":", 1)[0], (heading, one)
    note = read("research/production-lessons.md")
    lesson = note.split(f"\n### {PROC_LESSON}\n", 1)[1].split("\n### ", 1)[0]
    for lead, clause, phrase in NOTE_V1_717:
        assert lesson.count(phrase) == 1, phrase
    for lead, quote, _ in QUOTES_V1_717:
        assert lesson.count(quote) == 1, quote
    # 4.5's Why states the cuts and their qualifier from v1.717
    [why] = [line for line in subsection(design, "### 4.5 ").splitlines() if line.startswith("- Why: ")]
    # v1.718 (row T42, review iter-581 nit 3): README cites them through the lesson alone
    assert why.endswith(" From v1.717 (row DOC53a) README cites the token cuts Uber reports for its scripts, more than 50% "
                        "on small SQL results and more than 90% on bulk work, through the lesson on tool schemas and "
                        "polling of `research/production-lessons.md` alone: its own token counts, with no quality figure "
                        "for the scripts, not a measurement of this library")
    # the section still links the lesson once, from step 4 of the walk-through
    section = "\n\n".join(paragraphs(read("README.md"), PRODUCTION))
    assert section.count(PROC_LINK) == 1 and PROC_LINK in walk_parts(read("README.md"))[1][3]


def test_the_v1_717_check_names_a_clause_put_back():
    readme = read("README.md")
    text = paragraph(PROC_LEAD)
    back = text.replace(" (`DESIGN.md` 4.3,", "; Uber runs such work as scripts (`DESIGN.md` 4.3,")
    assert back != text
    assert v1_717_still_there(readme.replace(text, back, 1)) == ["Uber runs such work as scripts"]
    # a clause in another paragraph is not the dropped one's
    other = "Uber runs such work as scripts."
    elsewhere = readme.replace("\n\n" + text + "\n\n", "\n\n" + text + "\n\n" + other + "\n\n", 1)
    assert elsewhere.count(other) == 1 and v1_717_still_there(elsewhere) == []


def test_every_link_target_the_section_held_at_b7b2d24_is_still_in_readme():
    readme = read("README.md")
    assert len(LINKS_B7B2D24) == len(set(LINKS_B7B2D24)) == 19
    assert lost_links(readme) == []
    # at v1.717 each is still in the section itself
    section = "\n\n".join(paragraphs(readme, PRODUCTION))
    assert [t for t in LINKS_B7B2D24 if f"]({t})" not in section] == []


def test_the_link_check_names_a_lost_target():
    readme = read("README.md")
    gone = readme.replace("](https://doi.org/10.3102/1076998611411915)", "]", 1)
    assert lost_links(gone) == ["https://doi.org/10.3102/1076998611411915"]
    # a target named only as text, as `## Layout` names the variants file, is no link
    target = "evidence/livecodebench-variants/RESULTS.md"
    plain = readme.replace(f"]({target})", "]", 1)
    assert target in plain and lost_links(plain) == [target]


def test_design_states_v1_717_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.717 README pointer paragraph (row DOC53a, the first part of row DOC53): ")]
    for kept in ("the paragraph on procedures (v1.580) is cut from 1,429 to 400 bytes, a pointer paragraph by row "
                 "PROD1ibbb's rule (SCOUT iter 530)",
                 "and its one pointer to this file (4.3, 4.5, 5.2, 7, 8.1 and 11)",
                 "is stated in 4.3, 4.5, 5.2, 7, 8.1 or 11, and `DROPPED_V1_717` pins it",
                 # v1.718 (row T42, review iter-581 nit 2): the cuts are `NOTE_V1_717`'s, and the last clause of the
                 # qualifier 4.5's alone
                 "Uber's quote is the note's (`QUOTES_V1_717`), and so are its token cuts and \"no quality figure for "
                 "the scripts\" (`NOTE_V1_717`), under `Keep tool schemas and polling out of the model's context`",
                 "from this version 4.5's Why line states the cuts and the whole qualifier, its \"not a measurement of "
                 "this library\" 4.5's alone",
                 "the lesson's link stays in step 4 of the walk-through",
                 "So the section is 27,612 bytes by the 12.8 measure, 2,388 under v1.629's 30,000-byte cap, which stays",
                 "the section less `LATER` is 19,314, v1.703's 20,343 less 1,029",
                 "row DOC53b makes the rest of row DOC53's room",
                 "A test pins each of the 19 link targets the section held at b7b2d24 to README.",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.703 README session pricing (")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.717 (")]
    # v1.718 (row T42, review iter-581 nit 4): the head names 4.5 too, since 4.5 gains a sentence
    assert line.startswith("- v1.717 (2026-11-28): docs and tests (4.5, 5.2, row DOC53a). ")
    assert line.count("4.5 gaining the qualifier of Uber's token cuts") == 1
    assert len(line.encode("utf-8")) <= 600


# --- v1.718 (row T42, review iter-581): the v1.717 pins state what they pin -------------------------------------------

def test_the_record_keys_clause_names_five_keys_and_8_1_s_line_holds_each():
    [entry] = [e for e in DROPPED_V1_717 if e[1] == RECORD_CLAUSE_V1_717]
    assert entry[2] == "### 8.1 " and re.findall(r"`([^`]+)`", RECORD_CLAUSE_V1_717) == RECORD_KEYS_V1_717
    [owner] = [line for line in subsection(read("DESIGN.md"), "### 8.1 ").splitlines() if entry[3] in line]
    assert owner.startswith("- v1.578 procedure keys (row PROC1c, 7 v1.578): ")
    assert keys_missing(owner) == []


def test_the_key_check_names_a_key_the_line_lost():
    [owner] = [line for line in subsection(read("DESIGN.md"), "### 8.1 ").splitlines()
               if line.startswith("- v1.578 procedure keys (row PROC1c, 7 v1.578): ")]
    assert keys_missing(owner.replace("`tool_calls`", "tool_calls")) == ["tool_calls"]
    # `procedure` is not found inside `procedure_version`, since each key is matched with its backticks
    assert keys_missing(owner.replace("`procedure` (str", "procedure (str", 1)) == ["procedure"]


def test_each_dropped_phrase_states_its_clause_on_its_own_line():
    design = read("DESIGN.md")
    for lead, clause, heading, phrase in DROPPED_V1_717:
        assert phrases_of(phrase), clause
        found = [[line for line in subsection(design, heading).splitlines() if one in line] for one in phrases_of(phrase)]
        assert all(len(lines) == 1 for lines in found), clause
        # a tuple's phrases are on lines of their own
        assert len({lines[0] for lines in found}) == len(found), clause
    # no phrase is v1.717's locator any more
    gone = ("then rules 6 to 8 on its own counts under its own `.id`",
            "per trial its model calls at list price plus its `tool_cost_usd`, as the caller measured them")
    assert not [p for *_, phrase in DROPPED_V1_717 for p in phrases_of(phrase) if p in gone]
    # from v1.718 no entry is 4.3's, though the pointer names 4.3, which defines `mean_cost` (review iter-582 nit 5)
    assert "### 4.3 " not in {heading for _, _, heading, _ in DROPPED_V1_717}


def test_every_link_target_the_section_held_at_b7b2d24_resolves():
    assert unresolved_links() == []
    kinds = [("url" if "://" in t else "heading" if "#" in t else "file") for t in LINKS_B7B2D24]
    assert (kinds.count("heading"), kinds.count("file"), kinds.count("url")) == (17, 1, 1)


def test_the_resolve_check_names_a_missing_file_heading_or_scheme(tmp_path):
    (tmp_path / "README.md").write_text("# Top\n\n## A part\n\n```\n## not a heading\n```\n", encoding="utf-8")
    (tmp_path / "note.md").write_text("# Note\n\n## Its lesson\n", encoding="utf-8")
    good = ["#a-part", "note.md#its-lesson", "note.md", "https://doi.org/10.1234/x.5"]
    assert unresolved_links(good, root=tmp_path) == []
    bad = ["#gone", "#not-a-heading", "note.md#gone", "missing.md#x", "missing.md", "http://doi.org/10.1234/x",
           "https://example.com/x"]
    assert unresolved_links(bad, root=tmp_path) == [
        "#gone: no such heading", "#not-a-heading: no such heading", "note.md#gone: no such heading",
        "missing.md#x: no such file", "missing.md: no such file", "http://doi.org/10.1234/x: not a DOI URL",
        "https://example.com/x: not a DOI URL"]


def test_design_states_v1_718_and_the_changelog_the_version():
    five2 = subsection(read("DESIGN.md"), "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.718 README pointer pins (row T42, review iter-581): ")]
    # the bullet quotes no pinned phrase, since each must be on one line of its subsection
    for kept in ("`DROPPED_V1_717` pins \"priced at its measured mean cost per run\" to the v1.577 line above, the one "
                 "that makes a procedure's `list_cost` its `mean_cost` once it has trials",
                 "(so no entry is 4.3's now; 4.3 still defines `mean_cost`, so the pointer keeps it)",
                 "holds each of `procedure`, `procedure_version`, `model_calls`, `tool_calls` and `tool_cost_usd` in "
                 "backticks",
                 "\"against the task's bar\" to that v1.577 line's example of a procedure `below_bar`",
                 "the early version's clause to 11's calibration line and its Stages line's `below_bar` stage",
                 "A test resolves each of the 19 `LINKS_B7B2D24` targets",
                 "the DOI to the `https://doi.org/10.` form, which no test fetches",
                 "No README byte, package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.717 README pointer paragraph (row DOC53a, ")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.718 (")]
    assert line.startswith("- v1.718 (2026-11-28): docs and tests (4.5, 5.2, row T42). ")
    assert line.count("each of 8.1's five record keys") == 1 and line.count("the 19 link targets") == 1


# --- v1.719 (row DOC53b, the rest of row DOC53): the latency one and the first on budgets pointer paragraphs ----------

# as v1.718 (172209d) left them and as v1.719 leaves them; the section and the section less LATER by the 12.8 measure
OLD_BYTES_V1_719 = {LAT_LEAD: 1_420, BUDGET_LEAD: 1_268}
NEW_BYTES_V1_719 = {LAT_LEAD: 400, BUDGET_LEAD: 399}
CUT_V1_719, SECTION_V1_719, WITHOUT_LATER_V1_719 = 1_889, 25_723, 17_425
DOC53_TARGET = 26_000  # row DOC53: the section at least 4,000 bytes under PRODUCTION_CAP_V1_629, which stays
# each one's lead sentence, the option's names in backticks and its one pointer, by row PROD1ibbb's rule (v1.673)
POINTERS_V1_719 = {
    LAT_LEAD: (LAT_LEAD,
               ["tasks.json", '"max_p95_ms"', "too_slow", '"latency_unknown": "deny"', "select --json", "delegate --json",
                "p95_latency_ms"],
               "(`DESIGN.md` 4.2, 4.3, 5.2, 8.3, 10, 13.4 and 13.7)."),
    BUDGET_LEAD: (BUDGET_LEAD,
                  ['Budget(name, limit_usd, mode, window="total", task=None, tags={})', "load_budgets(path)",
                   "Executor(..., ledger=BudgetLedger(budgets))", "refuse", "BudgetExceeded", "downgrade"],
                  "(`DESIGN.md` 4.6 and 7)."),
}
# each clause and name v1.719 drops, as v1.718 wrote it, the behavioural DESIGN subsection that states it, and a phrase
# of the line there that says it
DROPPED_V1_719 = [
    # the rule and where it sits, so the phrase says the latency rule comes before the success bar (review iter-583 nit 2)
    (LAT_LEAD, "before the success bar", "### 5.2 ",
     "two rules follow rule 5d and come before rule 6, for every route: 5e, `too_slow`, when the route's time is known and "
     "above the bar"),
    (LAT_LEAD, "and a cascade or a procedure is held to it on its own times", "### 5.2 ",
     "since a cascade's time holds its hand-ups and a procedure's its tool calls"),
    (LAT_LEAD, "A route's time is known once it has as many timed trials on the task as the task's `min_samples`",
     "### 5.2 ", "it is known only when that key holds at least `min_samples` times"),
    (LAT_LEAD, "until then the bar lets it through", "### 5.2 ", "while `\"allow\"` lets the route go on to rule 6"),
    (LAT_LEAD, "rules it out as `latency_unknown`", "### 5.2 ",
     "5f, `latency_unknown`, when its time is unknown and the task's `latency_unknown` is `\"deny\"`"),
    (LAT_LEAD, "The p95 is by nearest rank, the time at index `ceil(0.95 * n) - 1` of the `n` sorted times", "### 4.3 ",
     "of the `n` sorted times, the one at index `max(0, ceil(0.95 * n) - 1)`"),
    (LAT_LEAD, "is a results row's `latency_ms`, which `model-routing calibrate` keeps in the stats file", "## 10. ",
     "`calibrate --results` keeps a row's `latency_ms` in the stats file it writes"),
    (LAT_LEAD, "or one passed to `Stats.add(..., latencies_ms=[...])`", "### 4.3 ",
     "`.add(task, model_id, successes, trials, *, ..., latencies_ms=None)`"),
    # the second half of v1.653's caveat (BACK_V1_653); the pointer keeps its first, as "from your call to its answer"
    (LAT_LEAD, "while a monitor record's `latency_ms` is one attempt's", "### 4.3 ",
     "an attempt record's `latency_ms` (8.1) is one attempt's"),
    (LAT_LEAD, "To read a bar off a log, use `report(records, shadow=True)` or `model-routing report --shadow`, whose p50 "
     "and p95 leave shadow calls out", "### 8.3 ",
     "a latency bar read off `report`'s percentiles reads routed calls alone only with `shadow=True`"),
    # 8.3 says it from v1.719, as tests/test_report_shadow.py's test of the log without its shadow records shows; 5.2's
    # v1.630 line is a README bullet (review iter-583 must-fix 1)
    (LAT_LEAD, "or drop the records whose `shadow` is JSON `true`", "### 8.3 ",
     "or from a log whose shadow records, those whose `shadow` is JSON `true`, are dropped"),
    # kept on purpose at v1.650 as the only place the paragraph named `report`
    (LAT_LEAD, "by default `report` puts a shadow attempt's time in its group's percentiles", "### 8.3 ",
     "since the default still mixes a shadow's latency into its group's"),
    (LAT_LEAD, "print it as `max_p95_ms`", "## 10. ", "Under a bar `select --json` prints `max_p95_ms` right before `candidates`"),
    (LAT_LEAD, "`null` when unknown", "## 10. ", "each candidate's `p95_latency_ms`, a number or `null`, as its last key"),
    # kept on purpose at v1.650
    (LAT_LEAD, "a parent whose own time on the task is above the bar, or unknown under `deny`, may not work inline",
     "### 13.4 ", "is above the bar: `parent_too_slow` (5e); or that time is unknown and the task's `latency_unknown` is "
     "`\"deny\"`"),
    (LAT_LEAD, "and `delegate` names `parent_too_slow` or `parent_latency_unknown`", "### 13.7 ",
     "a parent the latency bar rules out prints `parent_too_slow` or `parent_latency_unknown` on the `reason:` line"),
    # kept on purpose at v1.653
    (LAT_LEAD, "A task with no bar routes as before.", "### 5.2 ", "With no bar every decision is v1.627's bit for bit"),
    (BUDGET_LEAD, "takes the calls of its `task`, the calls whose tags hold every pair of its `tags`, the calls that match "
     "both", "### 4.6 ", "True when `task` is None or the call's task and the call's tags hold every pair of `tags`"),
    (BUDGET_LEAD, "or every call when it names neither", "### 4.6 ", "So a budget with neither takes every call"),
    (BUDGET_LEAD, "so the calls of one run share a budget when you tag each with the run's ID", "### 4.6 ",
     "a run's calls share one when the caller tags each with the run's root ID"),
    (BUDGET_LEAD, "Its `window` is the ledger's whole life (`total`), a UTC `day` or a UTC `month`", "### 4.6 ",
     "`window` `\"total\"`, the ledger's whole life, or, from v1.596, `\"day\"` or `\"month\"`, a UTC calendar day or "
     "month"),
    (BUDGET_LEAD, "reads a list of them from a JSON file", "### 4.6 ",
     "`load_budgets(path) -> tuple[Budget, ...]` reads `{\"budgets\": [ {field: value, ...}, ... ]}`"),
    (BUDGET_LEAD, "before each provider call the executor holds the call's list-price estimate", "## 7. ",
     "an estimate, `registry.get(model).cost(p, o)` at list price with no cache price"),
    (BUDGET_LEAD, "on every budget that applies", "### 4.6 ", "else it holds `estimate_usd` on every budget that applies"),
    (BUDGET_LEAD, "its input from `prompt_tokens` or the messages", "## 7. ",
     "`p` is the call's `prompt_tokens` (v1.507) for `.call`'s plain and cascade entries, else `estimate_prompt_tokens` of "
     "the messages sent"),
    # kept on purpose at v1.650 (review iter-448 must-fix 3)
    (BUDGET_LEAD, "and its output the slice's or the task's `expected_output_tokens`", "## 7. ",
     "`o` is the slice's `expected_output_tokens` when the call names a slice that gives one, else the task's (4.2)"),
    (BUDGET_LEAD, "and after the call it settles the measured cost, 0.0 for a call that failed with a provider error",
     "## 7. ", "After the call it settles the hold at the attempt's `cost_usd`, 0.0 on a `ProviderError`"),
    (BUDGET_LEAD, "A `warn` budget notes the first time its spend reaches 50, 80 and 100 percent of its limit in a window",
     "### 4.6 ", "when an add first takes a `warn` budget's spend to at least 0.5, 0.8 or 1.0 times its limit"),
    (BUDGET_LEAD, "before the call whose hold would pass its limit", "### 4.6 ",
     "is over its limit, it raises `BudgetExceeded` for the first such budget and holds nothing"),
    # the move, where it ends and the next hold, all on one line (review iter-583 should-fix 2)
    (BUDGET_LEAD, "moves that call on along its route to the next entry that clears the bar and fits", "## 7. ",
     ("the call moves on along the route", "An entry that clears the bar runs, which ends the move",
      "a hold of its own refused by a `downgrade` budget moves the call on again")),
    (BUDGET_LEAD, "and refuses when none does", "## 7. ", "the end of the route while moving does the same"),
    (BUDGET_LEAD, "so no call goes below the bar to fit a budget", "## 7. ",
     "An entry the call reaches while moving is not run when it is under the bar"),
]


def v1_719_still_there(readme):
    """Each DROPPED_V1_719 clause still in the paragraph it left, in the list's order; [] when none is."""
    found = paragraphs(readme, PRODUCTION)
    return [clause for lead, clause, *_ in DROPPED_V1_719 if any(p.startswith(lead) and clause in p for p in found)]


def test_the_v1_719_two_are_pointer_paragraphs_and_the_section_at_most_26000_bytes():
    text = read("README.md")
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in OLD_BYTES_V1_719}
    assert found == NEW_BYTES_V1_719 and all(n <= POINTER_CAP for n in found.values())
    # v1.718 (row T42) changed no README byte, so v1.719 cuts from v1.717's section
    assert sum(OLD_BYTES_V1_719.values()) - sum(found.values()) == CUT_V1_719 == SECTION_V1_717 - SECTION_V1_719
    # the bytes they start from: the latency one's since v1.653, the budget one's since v1.650
    assert OLD_BYTES_V1_719 == {LAT_LEAD: NEW_BYTES_V1_653[LAT_LEAD], BUDGET_LEAD: NEW_BYTES_V1_650[BUDGET_LEAD]}
    # the section is pinned to its bytes, so a later change to it restates this test (review iter-531 nit 2); row
    # DOC53's done line: at least 4,000 bytes under the cap, which stays 30,000
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + MOVED_V1_727 - ADDED_V1_725 - GROWN_V1_726 - ADDED_V1_724 == SECTION_V1_719 <= DOC53_TARGET < PRODUCTION_CAP_V1_629 == 30_000
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_719 == 4_277 and DOC53_TARGET - SECTION_V1_719 == 277
    assert size(without_later(text), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 + MOVED_EXAMPLE_V1_727 - ADDED_V1_725 - GROWN_V1_726 == WITHOUT_LATER_V1_719 == WITHOUT_LATER_V1_717 - CUT_V1_719
    # neither is in LATER, so LATER keeps its twelve entries and their bytes (thirteen from v1.724)
    # (fourteen from v1.762, row DEL3a)
    assert len(LATER) == 16 and not set(OLD_BYTES_V1_719) & {lead for lead, _ in LATER}
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - size(without_later(text), PRODUCTION) == sum(b for l, b in LATER if l not in MOVED_LEADS_V1_727)
    assert "v1." not in paragraph(LAT_LEAD) + paragraph(BUDGET_LEAD)


def test_the_v1_719_two_keep_their_leads_their_names_and_their_pointers():
    for lead, (first, names, pointer) in POINTERS_V1_719.items():
        text = paragraph(lead)
        assert pointer_problems(text, first, names, pointer) == [], lead
        assert text.endswith(pointer) and text.count("](") == 0, lead
    # neither held a link at v1.650 or since, so the section still holds all 19 LINKS_B7B2D24 targets
    assert LINKS_V1_650[LAT_LEAD] == LINKS_V1_650[BUDGET_LEAD] == []
    section = "\n\n".join(paragraphs(read("README.md"), PRODUCTION))
    assert [t for t in LINKS_B7B2D24 if f"]({t})" not in section] == []
    # v1.653's caveat on where a time runs from stays where the time is named (review iter-507 should-fix 1), and the
    # `--json` keys are printed only under a bar (DESIGN 10 v1.630)
    assert paragraph(LAT_LEAD).count("time on the task, from your call to its answer, is above it") == 1
    assert paragraph(LAT_LEAD).count("; under a bar `select --json` and `delegate --json` print") == 1
    # the hold stays named, since the next paragraph opens "The estimate is no bound"
    assert paragraph(BUDGET_LEAD).count("which holds each call's estimate;") == 1
    # each stays in its place
    found = paragraphs(read("README.md"), PRODUCTION)
    at = found.index(paragraph(LAT_LEAD))
    assert found[at - 1].startswith(POLICY_LEAD) and found[at + 1].startswith(DRIFT_LEAD)
    at = found.index(paragraph(BUDGET_LEAD))
    assert found[at - 1].startswith(SESSION_LEAD) and found[at + 1].startswith(EST_LEAD)


def test_the_v1_719_pointer_check_names_what_it_lacks():
    first, names, pointer = POINTERS_V1_719[LAT_LEAD]
    text = paragraph(LAT_LEAD)
    assert pointer_problems(text, first, names, pointer, cap=399) == ["400 bytes, over 399"]
    assert pointer_problems(text.replace("`too_slow`", "too_slow"), first, names, pointer) == ["no `too_slow`"]
    assert pointer_problems(text.replace(", 13.4 and 13.7).", " and 13.4).", 1), first, names, pointer) == ["no pointer"]
    first, names, pointer = POINTERS_V1_719[BUDGET_LEAD]
    text = paragraph(BUDGET_LEAD)
    assert pointer_problems(text.replace("`BudgetExceeded`", "BudgetExceeded"), first, names, pointer) == [
        "no `BudgetExceeded`"]
    assert pointer_problems(text.replace("can warn, refuse or move", "can refuse or move"), first, names, pointer) == [
        "no lead sentence"]


def v1_719_owners(design, heading, phrase):
    """The lines of the subsection that hold each of the entry's phrases, each once: one line when they share it."""
    owners = []
    for one in phrases_of(phrase):
        [owner] = [line for line in subsection(design, heading).splitlines() if one in line]
        assert owner.count(one) == 1, (heading, one)
        owners += [owner] if owner not in owners else []
    return owners


def test_each_clause_v1_719_dropped_is_gone_and_stated_where_it_lives():
    design = read("DESIGN.md")
    assert len(DROPPED_V1_719) == 32 and len({clause for _, clause, *_ in DROPPED_V1_719}) == 32
    assert v1_719_still_there(read("README.md")) == []
    for lead, clause, heading, phrase in DROPPED_V1_719:
        assert phrases_of(phrase), clause
        # a behavioural subsection, never a 5.2 history bullet of the README, and a tuple's phrases on one line
        [owner] = v1_719_owners(design, heading, phrase)
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)
    # every heading is one the pointer names
    for lead, (_, _, pointer) in POINTERS_V1_719.items():
        named = re.findall(r"\d+(?:\.\d+)?", pointer)
        assert {h.strip("# ").rstrip(".") for l, _, h, _ in DROPPED_V1_719 if l == lead} <= set(named), lead


def test_each_name_v1_650_kept_is_in_the_v1_719_pointer_or_a_clause_it_dropped():
    for lead in OLD_BYTES_V1_719:
        kept = paragraph(lead).split("`")[1::2]
        clauses = [clause for l, clause, *_ in DROPPED_V1_719 if l == lead]
        assert all(clause.count("`") % 2 == 0 for clause in clauses), lead
        dropped = {name for clause in clauses for name in clause.split("`")[1::2]}
        assert [n for n in NAMES_V1_650[lead] if n not in kept and n not in dropped] == [], lead


def test_the_v1_719_owners_name_a_tuple_split_over_two_lines():
    design = read("DESIGN.md")
    [(heading, phrase)] = [(h, p) for _, _, h, p in DROPPED_V1_719 if not isinstance(p, str)]
    assert len(v1_719_owners(design, heading, phrase)) == 1
    ends = "An entry that clears the bar runs, which ends the move"
    split = design.replace(" " + ends, "\n" + ends, 1)
    assert split != design and len(v1_719_owners(split, heading, phrase)) == 2


def test_the_v1_719_check_names_a_clause_put_back():
    readme = read("README.md")
    text = paragraph(BUDGET_LEAD)
    back = text.replace(" (`DESIGN.md` 4.6 and 7).", ", so no call goes below the bar to fit a budget (`DESIGN.md` 4.6 and 7).")
    assert back != text
    assert v1_719_still_there(readme.replace(text, back, 1)) == ["so no call goes below the bar to fit a budget"]
    # a clause in another paragraph is not the dropped one's
    lat = paragraph(LAT_LEAD)
    other = "A task with no bar routes as before."
    elsewhere = readme.replace("\n\n" + lat + "\n\n", "\n\n" + lat + "\n\n" + other + "\n\n", 1)
    assert elsewhere.count(other) == 1 and v1_719_still_there(elsewhere) == []


def test_design_states_v1_719_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.719 README pointer paragraphs (row DOC53b, the rest of row DOC53): ")]
    for kept in ("the paragraph on the latency bar (v1.630) is cut from 1,420 to 400 bytes and the first on budgets "
                 "(v1.600) from 1,268 to 399, each a pointer paragraph by row PROD1ibbb's rule (SCOUT iter 530)",
                 "and its one pointer to this file (4.2, 4.3, 5.2, 8.3, 10, 13.4 and 13.7), 4.2 defining the two keys",
                 "and its one pointer (4.6 and 7), while the next paragraph keeps its own",
                 "is stated in 4.3, 4.6, 5.2, 7, 8.3, 10, 13.4 or 13.7, and `DROPPED_V1_719` pins it",
                 "the clauses v1.650 and v1.653 kept on purpose",
                 "So the section is 25,723 bytes by the 12.8 measure, 4,277 under v1.629's 30,000-byte cap, which stays",
                 "the section less `LATER` is 17,425, v1.717's 19,314 less 1,889",
                 "so row DOC53's room is made and the row is done",
                 "the 19 link targets the section held at b7b2d24 are all still in it",
                 "No package module, evidence file or README transcript changes.",
                 # review iter-583 must-fix 1 and nit 3
                 "8.3's routed-keys line now says a bar read off a log whose shadow records are dropped reads routed calls",
                 "so the clause on dropping them is pinned there (review iter-583 must-fix 1)",
                 "the first half of v1.653's caveat, that a trial's time runs from your call to its answer, its second, a "
                 "monitor record's one attempt, being 4.3's"):
        assert mine.count(kept) == 1, kept
    assert "v1.653's caveat that a trial's time" not in mine
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.718 README pointer pins (row T42, ")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    # v1.719 or a later version tops the Status line (it pinned v1.719 until v1.720, row T43, came next);
    # tests/test_design_status.py checks which five versions the parenthesis names
    assert int(re.match(r"Status: v1\.(\d+), ", design.splitlines()[2])[1]) >= 719
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.719 (")]
    assert line.startswith("- v1.719 (2026-11-28): docs and tests (5.2, row DOC53b). ")
    assert line.count("so `## Running it in production` is 25,723 bytes, 4,277 under its 30,000-byte cap") == 1
    assert len(line.encode("utf-8")) <= 600


# --- v1.720 (row T43, review iter-583 should-fix 1 and nit 1): the v1.719 pointers say the default and the refusal ---

# each pointer's v1.720 wording, as one phrase, and the v1.719 wording it replaces
SAID_V1_720 = {
    LAT_LEAD: "and one with too few timed trials, only under `\"latency_unknown\": \"deny\"`;",
    BUDGET_LEAD: "; `refuse` raises `BudgetExceeded`, `downgrade` moves the call on, never below the bar, or refuses it "
                 "(`DESIGN.md` 4.6 and 7).",
}
OLD_V1_720 = {
    LAT_LEAD: "and `\"latency_unknown\": \"deny\"` one with too few timed trials;",
    BUDGET_LEAD: "; a `refuse` budget raises `BudgetExceeded`, a `downgrade` one moves the call on, never below the bar "
                 "(`DESIGN.md` 4.6 and 7).",
}
# the behavioural DESIGN lines that state what each new word says: the `"allow"` default and what it does (4.2 and
# 5.2's v1.628 line), "p95" as the 95th-percentile time the bar bounds (4.2), and the refusal at a route's end (7)
OWNERS_V1_720 = [
    (LAT_LEAD, "### 4.2 ", "`latency_unknown: str = \"allow\"`, what 5.2 rule 5f does with a route whose time is unknown"),
    (LAT_LEAD, "### 5.2 ", "while `\"allow\"` lets the route go on to rule 6"),
    (LAT_LEAD, "### 4.2 ", "the highest 95th-percentile time in milliseconds a route may take"),
    (BUDGET_LEAD, "## 7. ", ("the call ends by raising the last such `BudgetExceeded`",
                             "the end of the route while moving does the same")),
]


def v1_720_unsaid(readme):
    """Each lead whose pointer lacks its SAID_V1_720 phrase or still holds its OLD_V1_720 one; [] when none does."""
    found = paragraphs(readme, PRODUCTION)
    return [lead for lead in SAID_V1_720
            if not any(p.startswith(lead) and p.count(SAID_V1_720[lead]) == 1 and OLD_V1_720[lead] not in p
                       for p in found)]


def test_the_v1_720_pointers_say_the_default_and_the_refusal():
    readme = read("README.md")
    assert v1_720_unsaid(readme) == []
    lat = paragraph(LAT_LEAD)
    assert lat.count("rules out a route whose p95 time on the task, from your call to its answer,") == 1
    assert "95th-percentile" not in lat
    # the v1.719 wording put back is named, one paragraph at a time (review iter-583 should-fix 1 and nit 1)
    for lead in SAID_V1_720:
        text = paragraph(lead)
        back = text.replace(SAID_V1_720[lead], OLD_V1_720[lead], 1)
        assert back != text and v1_720_unsaid(readme.replace(text, back, 1)) == [lead], lead


def test_each_v1_720_word_is_stated_where_it_lives():
    design = read("DESIGN.md")
    for lead, heading, phrase in OWNERS_V1_720:
        [owner] = v1_719_owners(design, heading, phrase)
        assert "README" not in owner.split(":", 1)[0], (heading, phrase)
        assert heading.strip("# ").rstrip(".") in re.findall(r"\d+(?:\.\d+)?", POINTERS_V1_719[lead][2]), heading
    # 4.2 gives `"allow"` as the default, so "only under" `"deny"` names the case the bar rules a route out
    assert subsection(design, "### 4.2 ").count('`latency_unknown: str = "allow"`') == 1


def test_the_v1_720_pointers_keep_the_v1_719_bytes_so_every_byte_pin_holds():
    text = read("README.md")
    found = {lead: len(paragraph(lead).encode("utf-8")) for lead in SAID_V1_720}
    assert found == NEW_BYTES_V1_719 == {LAT_LEAD: 400, BUDGET_LEAD: 399} and max(found.values()) <= POINTER_CAP
    # the swap of each phrase is what changes the bytes, with "p95" for "95th-percentile" in the latency one
    assert {lead: len(SAID_V1_720[lead].encode("utf-8")) - len(OLD_V1_720[lead].encode("utf-8"))
            for lead in SAID_V1_720} == {LAT_LEAD: 12, BUDGET_LEAD: 0}
    assert len("95th-percentile") - len("p95") == 12
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + MOVED_V1_727 - ADDED_V1_725 - GROWN_V1_726 - ADDED_V1_724 == SECTION_V1_719 == 25_723 <= DOC53_TARGET < PRODUCTION_CAP_V1_629 == 30_000
    assert size(without_later(text), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 + MOVED_EXAMPLE_V1_727 - ADDED_V1_725 - GROWN_V1_726 == WITHOUT_LATER_V1_719
    for lead, (first, names, pointer) in POINTERS_V1_719.items():
        assert pointer_problems(paragraph(lead), first, names, pointer) == [], lead
    assert "v1." not in paragraph(LAT_LEAD) + paragraph(BUDGET_LEAD)


def test_design_states_v1_720_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines()
              if line.startswith("- v1.720 README pointer wording (row T43, review iter-583 should-fix 1 and nit 1): ")]
    for kept in ("is ruled out \"only under `\"latency_unknown\": \"deny\"`\"",
                 "`latency_unknown` defaults to `\"allow\"` (4.2), which lets the route go on to rule 6",
                 "it writes \"p95 time\" for \"95th-percentile time\"",
                 "\"moves the call on, never below the bar, or refuses it\"",
                 "which review iter-448 must-fix 2 asked to be visible",
                 "Each keeps its v1.719 bytes, 400 and 399, so the section stays 25,723 bytes by the 12.8 measure",
                 "(`POINTERS_V1_719`)",
                 "No package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.719 README pointer paragraphs (row DOC53b, ")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    # v1.720 or a later version tops the Status line; tests/test_design_status.py checks the five it names
    assert int(re.match(r"Status: v1\.(\d+), ", design.splitlines()[2])[1]) >= 720
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.720 (")]
    assert line.startswith("- v1.720 (2026-11-28): docs and tests (5.2, row T43). ")
    assert line.count("so `## Running it in production` stays 25,723 bytes.") == 1
    assert len(line.encode("utf-8")) <= 600


# --- v1.724 (row CHAIN1g, the third part of row CHAIN1d): a workflow's whole-run bar ----------------------------

SECTION_V1_724 = 26_320


def test_the_v1_724_paragraph_and_the_section_at_its_bytes():
    text = read("README.md")
    assert LATER[12] == LATER[-4] == (WORKFLOW_LEAD, ADDED_V1_724) and len(LATER) == 16  # v1.762 (row DEL3a) appends the fourteenth, v1.771 (row BATCH1g) the fifteenth, v1.804 (row BUDGET2d2) the sixteenth
    found = len(moved_paragraph(WORKFLOW_LEAD).encode("utf-8"))
    assert found - GROWN_V1_739 == WORKFLOW_BYTES_V1_724 and found <= WORKFLOW_CAP_V1_724  # v1.739 (row CHAIN3a)
    # the section is pinned to its bytes, so a later change to it restates this test (review iter-531 nit 2); row
    # DOC53's 26,000 was its done line, and the cap stays 30,000
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + MOVED_V1_727 - ADDED_V1_725 - GROWN_V1_726 == SECTION_V1_724 == SECTION_V1_719 + ADDED_V1_724 < PRODUCTION_CAP_V1_629 == 30_000
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_724 == 3_680
    # the paragraph is in LATER, so the section less LATER keeps v1.719's bytes
    assert size(without_later(text), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 + MOVED_EXAMPLE_V1_727 - ADDED_V1_725 - GROWN_V1_726 == WITHOUT_LATER_V1_719 == 17_425
    assert "v1." not in moved_paragraph(WORKFLOW_LEAD)


# --- v1.725 (row CHAIN1h, the last part of row CHAIN1d): the demo's workflow runs and two transcripts --------------

SECTION_V1_725 = 28_746


def test_the_v1_725_example_at_its_bytes_then_the_v1_737_paragraph_end_the_workflow_section():
    text = read("README.md")
    found = workflow_paragraphs(text)   # from v1.727 (row DOC55); from v1.752 (row DOC59b) less what ends it
    lead = moved_paragraph(EXAMPLE_LEAD_V1_725)
    at = found.index(lead)
    # v1.737 (row CHAIN2b): the paragraph on `Executor.call_workflow` follows the two transcripts
    # v1.746 (row CHAIN4d): the paragraph on paired whole runs follows it and ends the section
    # v1.748 (row CHAIN6b): the paragraph on `checks` follows that one and ends the section
    last, paired, checks = found[-3], found[-2], found[-1]
    assert checks.startswith(CHECKS_LEAD_V1_748) and len(checks.encode("utf-8")) + 2 == ADDED_V1_748
    assert last.startswith(EXECUTOR_LEAD_V1_737) and len(last.encode("utf-8")) + 2 == ADDED_V1_737 + GROWN_V1_738
    assert paired.startswith(PAIRED_LEAD_V1_746) and len(paired.encode("utf-8")) + 2 == ADDED_V1_746
    tail = "\n\n".join(found[at + 1:-3])
    # the sentence and its blank line, the two transcripts and theirs, as LATER counts a paragraph
    # v1.726 grows the sentence by WORKFLOW_GROWN_V1_726 and the promote one by PROMOTE_GROWN_V1_726
    # v1.750 (row DEMO1) grows the sentence by LEAD_GROWN_V1_750 and the select-workflow transcript by SELECT_GROWN_V1_750
    assert len(lead.encode("utf-8")) + 2 + len(tail.encode("utf-8")) + 2 == ADDED_V1_725 + WORKFLOW_GROWN_V1_726 + GROWN_V1_750
    assert lead.endswith(CLAUSE_V1_750 + ":") and len(CLAUSE_V1_750.encode("utf-8")) == LEAD_GROWN_V1_750
    assert len(REGISTRY_V1_750) + len("generator") - len("admitted") == SELECT_GROWN_V1_750
    # v1.752 (row DOC59b): a sentence and its transcript follow `checks`
    # v1.753 (row DOC60): the paragraph on the rules a run takes follows them and ends the section
    assert without_v1_752(text).count("\n\n" + lead + "\n\n" + tail + "\n\n" + last + "\n\n" + paired + "\n\n" + checks + "\n\n## ") == 1
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 + MOVED_V1_727 - GROWN_V1_726 == SECTION_V1_725 == SECTION_V1_724 + ADDED_V1_725 < PRODUCTION_CAP_V1_629 == 30_000
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_725 == 1_254
    # no LATER entry, so the section less LATER is v1.719's bytes and this example
    assert size(without_later(text), PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 + MOVED_EXAMPLE_V1_727 - GROWN_V1_726 == WITHOUT_LATER_V1_719 + ADDED_V1_725 == 19_851
    assert lead.isascii() and tail.isascii() and "v1." not in lead


# --- v1.727 (row DOC55, review iter-589 should-fix 2, nits 3 and 7): the workflow paragraph and example move out ----

SECTION_V1_727, WORKFLOWS_V1_727 = 25_851, 3_164
# the moved text with its blank lines, as v1.726 (275b20a) ended the section with it
MOVED_SHA256_V1_727 = "80fd57b80ff296dad8ebf20e2c612961af7751bbedcc6e1eb4d85de5fcf4a1d3"
MOVED_SHA256_V1_739 = "9794ad6e5b14f4df6dc755c025c74560e525ada962748fc97fcfb57aa6d7c3cf"  # row CHAIN3a: the v1.724 clause restated
MOVED_SHA256_V1_740 = "90bffb12029dcf57c8c0a2926802606d77e49d645f8cdd3f876df86eb654969f"  # row CHAIN3b: restated again
MOVED_SHA256_V1_750 = "fde3cea309fd4d0484128f6bee099587e6016db797405399be35767634e30038"  # row DEMO1: the demo's check
EVIDENCE_HEADING = "## Evidence: held-out results on public data\n"


def moved_text(text):
    """WORKFLOWS less its heading line and its blank line, and from v1.737 (row CHAIN2b) less the paragraph on
    `Executor.call_workflow` that ended it, and from v1.746 (row CHAIN4d) less the paragraph on paired whole runs
    after that one, and from v1.748 (row CHAIN6b) less the paragraph on `checks` after that, and from v1.752 (row
    DOC59b) less the sentence and transcript that end it, so the text v1.727 moved, which opens the section."""
    lines = section_lines(without_v1_752(text), WORKFLOWS)
    assert lines[0] == WORKFLOWS + "\n" and lines[1] == "\n"
    body = "".join(lines[2:])
    checks = workflow_paragraphs(text)[-1]
    assert checks.startswith(CHECKS_LEAD_V1_748)
    last = executor_paragraph(text) + "\n\n" + paired_paragraph(text) + "\n\n" + checks
    assert body.endswith("\n\n" + last + "\n\n")
    return body[:-len(last + "\n\n")]


def as_at_v1_740(body):
    """v1.727's moved text with v1.750's clause, option and two `generator` reasons taken back out (row DEMO1)."""
    for old, new in [(CLAUSE_V1_750 + ":\n", ":\n"), (REGISTRY_V1_750 + "\n", "\n")] + [
            ("\n" + row + now + "\n", "\n" + row + was + "\n") for row, was, now in ROWS_V1_750]:
        assert body.count(old) == 1, old
        body = body.replace(old, new)
    return body


def executor_paragraph(text):
    """v1.737 (row CHAIN2b): the paragraph on `Executor.call_workflow`, the last of WORKFLOWS to v1.745 and from
    v1.746 (row CHAIN4d) the one before the last, and from v1.748 (row CHAIN6b) the third from the end, before
    v1.752's sentence and transcript (row DOC59b), which workflow_paragraphs leaves out."""
    found = workflow_paragraphs(text)
    assert found[-3].startswith(EXECUTOR_LEAD_V1_737) and found[-2].startswith(PAIRED_LEAD_V1_746)
    assert found[-1].startswith(CHECKS_LEAD_V1_748)
    return found[-3]


def paired_paragraph(text):
    """v1.746 (row CHAIN4d): the paragraph on `run.run_line(correct, item=ID)` and `promote --workflow`, the last
    of WORKFLOWS until v1.748 (row CHAIN6b) and the one before the last from then, before v1.752's sentence and
    transcript (row DOC59b), which workflow_paragraphs leaves out."""
    found = workflow_paragraphs(text)
    assert found[-2].startswith(PAIRED_LEAD_V1_746) and found[-1].startswith(CHECKS_LEAD_V1_748)
    return found[-2]


def test_the_v1_727_move_leaves_the_section_within_26000_bytes():
    text = read("README.md")
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_727 == SECTION_V1_719 + PROMOTE_GROWN_V1_726 <= DOC53_TARGET
    assert SECTION_V1_725 + GROWN_V1_726 - MOVED_V1_727 == SECTION_V1_727 and MOVED_V1_727 == 3_130
    assert PRODUCTION_CAP_V1_629 - SECTION_V1_727 == 4_149 and DOC53_TARGET - SECTION_V1_727 == 149 and PRODUCTION_CAP_V1_629 == 30_000
    # v1.737 (row CHAIN2b): the paragraph on `Executor.call_workflow` comes after the moved text
    # v1.738 (row DOC57): it grew by GROWN_V1_738
    # v1.739 (row CHAIN3a): its clause restated, GROWN_V1_739 bytes
    # v1.746 (row CHAIN4d): the paragraph on paired whole runs follows, ADDED_V1_746 bytes
    # v1.748 (row CHAIN6b): the paragraph on `checks` follows that one, ADDED_V1_748 bytes
    # v1.750 (row DEMO1): the moved sentence and select-workflow transcript grow in place, GROWN_V1_750 bytes
    # v1.752 (row DOC59b): a sentence and its transcript add ADDED_V1_752, under the cap 5.2 v1.752 raises
    # v1.753 (row DOC60): the paragraph on the rules a run takes follows them and ends the section, ADDED_V1_753 bytes
    # v1.754 (row DOC61): v1.748's paragraph on `checks` grows in place by GROWN_V1_754 (tests/test_promote_workflow_checks_docs.py)
    assert size(text, WORKFLOWS) - ADDED_V1_737 - GROWN_V1_738 - GROWN_V1_739 - ADDED_V1_746 - ADDED_V1_748 - GROWN_V1_750 - ADDED_V1_752 - ADDED_V1_753 - GROWN_V1_754 - ADDED_V1_757 - ADDED_V1_758 - ADDED_V1_897 == WORKFLOWS_V1_727 == len(WORKFLOWS) + 2 + MOVED_V1_727
    # 4,319 from v1.746 to v1.747, 4,797 to v1.749, 4,936 to v1.751, under WORKFLOWS_CAP_V1_727 to then, 6,099 at v1.752,
    # 6,539 at v1.753
    assert size(text, WORKFLOWS) - ADDED_V1_757 - ADDED_V1_758 - ADDED_V1_897 == 6_662 == 6_539 + GROWN_V1_754 == 6_099 + ADDED_V1_753 + GROWN_V1_754 <= WORKFLOWS_CAP == 9_000
    assert 6_099 == 4_936 + ADDED_V1_752 and GROWN_V1_754 == 123


def test_the_v1_727_text_moved_byte_for_byte_right_after_the_section():
    text = read("README.md")
    body = moved_text(text)
    # v1.739 (row CHAIN3a): the clause restated; with v1.724's put back it is the text v1.727 moved
    # v1.740 (row CHAIN3b): restated again in as many bytes; with v1.739's put back it is v1.739's text
    # v1.750 (row DEMO1): the sentence and the select-workflow transcript grow; with v1.740's put back it is v1.740's
    assert hashlib.sha256(body.encode("utf-8")).hexdigest() == MOVED_SHA256_V1_750
    assert len(body.encode("utf-8")) == MOVED_V1_727 + GROWN_V1_739 + GROWN_V1_750
    body = as_at_v1_740(body)
    assert hashlib.sha256(body.encode("utf-8")).hexdigest() == MOVED_SHA256_V1_740
    assert body.count(CLAUSE_V1_740) == 1 and CLAUSE_V1_739 not in body and CLAUSE_V1_724 not in body
    assert len(CLAUSE_V1_740.encode("utf-8")) == len(CLAUSE_V1_739.encode("utf-8"))
    v1_739 = body.replace(CLAUSE_V1_740, CLAUSE_V1_739)
    assert hashlib.sha256(v1_739.encode("utf-8")).hexdigest() == MOVED_SHA256_V1_739
    assert hashlib.sha256(v1_739.replace(CLAUSE_V1_739, CLAUSE_V1_724).encode("utf-8")).hexdigest() == MOVED_SHA256_V1_727
    assert len(body.encode("utf-8")) == MOVED_V1_727 + GROWN_V1_739 and body.startswith(WORKFLOW_LEAD) and body.endswith("```\n\n")
    # v1.731 (row PRICE1d): the sentence on `prices --check` and its transcript come between them
    # from v1.950 (row DOC103) on v1.949's words, since paragraph reads through without_v1_869 and so without_v1_950
    assert without_v1_950(text).count("\n\n" + paragraph(FOLLOW_LEAD) + "\n\n" + paragraph(PRICES_LEAD_V1_731)
                                      + "\n\n```text\n" + PRICES_COMMAND_V1_777 + "\n") == 1  # _V1_733 until v1.773 (row P2c3), _V1_773 until v1.777
    # v1.737 (row CHAIN2b): the paragraph on `Executor.call_workflow` comes between it and the next heading
    # v1.746 (row CHAIN4d): and the paragraph on paired whole runs after that one
    # v1.748 (row CHAIN6b): and the paragraph on `checks` after that one
    # v1.752 (row DOC59b): and its sentence and transcript, and from v1.753 (row DOC60) the paragraph after them,
    # the last three paragraphs of the section, which workflow_paragraphs leaves out
    body = moved_text(text)
    # v1.754 (row DOC61): v1.748's paragraph is read as v1.753 left it, so the count is on the README less its growth
    # v1.757 (row DOC62): and less the paragraph after v1.753's, which without_v1_754 reads through without_v1_757
    assert without_v1_754(text).count("\n```\n\n" + WORKFLOWS + "\n\n" + body + executor_paragraph(text) + "\n\n"
                      + paired_paragraph(text) + "\n\n" + workflow_paragraphs(text)[-1] + "\n\n"
                      + "\n\n".join(paragraphs(without_v1_757(text), WORKFLOWS)[-3:]) + "\n\n" + EVIDENCE_HEADING) == 1
    # the README's transcripts keep their order: the two moved are its thirteenth and fourteenth, and from v1.731
    # (row PRICE1d) its fourteenth and fifteenth, the `prices --check` one thirteenth, and from v1.752 (row DOC59b)
    # the sixteenth, `select-workflow --exclude`, ends the section after them
    firsts = re.findall(r"^```text\n\$ model-routing [^\n]*", text, re.M)
    # the sixteenth, `select-workflow --exclude`, and from v1.758 (row DEMO2) the seventeenth, `promote --workflow`
    assert len(firsts) == 17 and [f for f in firsts if f in body] == firsts[13:15]
    assert firsts[15] == "```text\n" + EXCLUDE_COMMAND_V1_752
    assert firsts[16] == "```text\n" + DEMO_PROMOTE_COMMAND_V1_758
    assert firsts[12] == "```text\n" + PRICES_COMMAND_V1_777  # _V1_733 until v1.773 (row P2c3), _V1_773 until v1.777
    # the Quickstart links the new section for the demo's workflow files
    assert text.count("(used in [Route each step of a workflow](#route-each-step-of-a-workflow)).") == 1
    assert slug(WORKFLOWS[3:]) == "route-each-step-of-a-workflow"


def test_the_v1_727_checks_fail_on_the_v1_726_readme():
    text = read("README.md")
    old = text.replace(WORKFLOWS + "\n\n", "", 1)
    # from v1.737 (row CHAIN2b) the folded-back section holds the paragraph on `Executor.call_workflow` too
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    # v1.897 (row DOC81): ADDED_V1_897, its paragraph on `.call_workflow`'s deadline (tests/test_readme_workflow_deadline_v1_897.py)
    assert old != text and size(old, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - ADDED_V1_737 - GROWN_V1_738 - GROWN_V1_739 - ADDED_V1_746 - ADDED_V1_748 - GROWN_V1_750 - ADDED_V1_752 - ADDED_V1_753 - GROWN_V1_754 - ADDED_V1_757 - ADDED_V1_758 - ADDED_V1_897 == SECTION_V1_725 + GROWN_V1_726 == 28_981
    with pytest.raises(ValueError):
        section_lines(old, WORKFLOWS)
    # the Quickstart's new link is checked against its heading (review iter-593 nit 4)
    assert [p for p in link_problems(old) if p not in link_problems(text)] == [
        "#route-each-step-of-a-workflow: no such heading"]
    assert "#route-each-step-of-a-workflow: no such heading" not in link_problems(text)
    # a byte more in the moved text changes its hash and its section's bytes
    more = text.replace("\n\n" + WORKFLOW_LEAD, "\n\n" + WORKFLOW_LEAD + " ", 1)
    assert hashlib.sha256(moved_text(more).encode("utf-8")).hexdigest() != MOVED_SHA256_V1_750
    assert size(more, WORKFLOWS) == WORKFLOWS_V1_727 + ADDED_V1_737 + GROWN_V1_738 + GROWN_V1_739 + ADDED_V1_746 + ADDED_V1_748 + GROWN_V1_750 + ADDED_V1_752 + ADDED_V1_753 + GROWN_V1_754 + ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_897 + 1


def test_design_states_v1_727_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines() if line.startswith("- v1.727 README workflow section (row DOC55, ")]
    for kept in ("leave `## Running it in production` for a section of their own, `## Route each step of a workflow`, "
                 "right after it and before `## Evidence: held-out results on public data`, byte for byte and in their order",
                 "so it is 25,851 bytes by the 12.8 measure",
                 "within row DOC53's 26,000 again and 4,149 under v1.629's 30,000-byte cap, which stays",
                 "the new section is 3,164 bytes", "under a cap of its own of 5,000 bytes",
                 "Moving them kept every clause, so there is no pointer paragraph and no dropped-clause list",
                 "(review iter-589 nit 7)", "No package module, evidence file or README transcript changes.",
                 # v1.728 (row DOC55a, review iter-593 nit 6 and should-fix 2)
                 "The v1.724 paragraph goes with the example the row names, since the example alone, 2,533 bytes "
                 "with its blank lines, would leave the section at 26,448 bytes, over row DOC53's 26,000.",
                 "(tests/test_readme_trim.py `WORKFLOWS_CAP`; what its room holds, v1.728)"):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.726 README examples calibrate once (row CHAIN1i, ")
    assert len(mine.encode("utf-8")) <= 6_000 and "\u2014" not in mine and "\u2013" not in mine
    # review iter-589 nit 3: v1.725's bullet gives the cost in the sentence's words and says what its room meant
    [v1_725] = [line for line in five2.splitlines() if line.startswith("- v1.725 README workflow example (row CHAIN1h, ")]
    assert v1_725.count("at about half the cost per run of `demo/atlas-mid` at both, as the sentence words it.") == 1
    assert "0.004200 USD a run" not in v1_725 and v1_725.count("so v1.727 (row DOC55) moves this example") == 1
    assert int(re.match(r"Status: v1\.(\d+), ", design.splitlines()[2])[1]) >= 727
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.727 (")]
    assert line.startswith("- v1.727 (2026-11-29): docs and tests (5.2, row DOC55, ")
    assert line.count("so that section is 25,851 bytes, 4,149 under its 30,000-byte cap") == 1
    # v1.728 (review iter-593 should-fix 1): the new section's bytes are a size, not room
    assert line.count(", and the new one is 3,164 bytes, under a cap of 5,000; ") == 1
    assert "3,164 under" not in line
    assert len(line.encode("utf-8")) <= 600


# --- v1.728 (row DOC55a, review iter-593 should-fix 1 and 2, nits 1 to 6): the workflow section's room -------------

# what the cap's room holds: one paragraph of at most v1.724's cap, with its blank line, for each of CHAIN2, CHAIN3 and
# CHAIN4, but not a fourth, nor a second example of v1.725's size, so a row that adds a transcript raises the cap first
WORKFLOWS_ROOM_V1_728, LATER_ROWS_V1_728 = 1_836, 3


def test_the_v1_728_room_holds_three_paragraphs_and_no_second_example():
    text = read("README.md")
    # from v1.737 (row CHAIN2b) CHAIN2's paragraph takes ADDED_V1_737 of the room, and CHAIN3's and CHAIN4's still fit
    # from v1.738 (row DOC57) it takes GROWN_V1_738 more, and CHAIN3's and CHAIN4's still fit
    # from v1.739 (row CHAIN3a) the v1.724 clause restated gives back 2 bytes (GROWN_V1_739)
    # from v1.746 (row CHAIN4d) CHAIN4's paragraph takes ADDED_V1_746, and one more of 602 still fits (CHAIN3 wrote
    # no paragraph), but no transcript: row DOC59's states a higher cap in 5.2 first
    # from v1.748 (row CHAIN6b) CHAIN6's paragraph takes ADDED_V1_748 of the 681, so 203 are left: no paragraph
    # of 602 and no transcript (5.2 v1.748)
    # from v1.750 (row DEMO1) the moved sentence and transcript take GROWN_V1_750 of the 203, so 64 are left
    # from v1.752 (row DOC59b) the sentence and transcript that end the section take ADDED_V1_752, over the 64, so
    # 5.2 v1.752 first raises the cap to WORKFLOWS_CAP (tests/test_select_workflow_exclude_docs.py): each line below
    # reads the room v1.728 counted, under WORKFLOWS_CAP_V1_727, with ADDED_V1_752 put back
    # from v1.753 (row DOC60) the paragraph that ends the section takes ADDED_V1_753 more, also put back below
    # from v1.754 (row DOC61) v1.748's paragraph grows in place by GROWN_V1_754, also put back below
    back = WORKFLOWS_CAP_V1_727 - size(text, WORKFLOWS) + ADDED_V1_752 + ADDED_V1_753 + GROWN_V1_754 + ADDED_V1_757 + ADDED_V1_758 + ADDED_V1_897
    assert (back + ADDED_V1_737 + GROWN_V1_738 + GROWN_V1_739 + ADDED_V1_746
            + ADDED_V1_748 + GROWN_V1_750 == WORKFLOWS_CAP_V1_727 - WORKFLOWS_V1_727 == WORKFLOWS_ROOM_V1_728)
    assert back + ADDED_V1_748 + GROWN_V1_750 == 681 >= (LATER_ROWS_V1_728 - 2) * (WORKFLOW_CAP_V1_724 + 2)
    assert back + GROWN_V1_750 == 203 and back == 64 < WORKFLOW_CAP_V1_724 + 2 and back < ADDED_V1_752
    one = WORKFLOW_CAP_V1_724 + 2
    assert LATER_ROWS_V1_728 * one == 1_806 <= WORKFLOWS_ROOM_V1_728 < (LATER_ROWS_V1_728 + 1) * one
    assert MOVED_EXAMPLE_V1_727 == 2_533 > WORKFLOWS_ROOM_V1_728
    # review iter-593 nit 6: the example alone would have left the production section over row DOC53's target
    assert SECTION_V1_725 + GROWN_V1_726 - MOVED_EXAMPLE_V1_727 == 26_448 > DOC53_TARGET
    # v1.820 (row DOC67): GROWN_V1_820, its restated rate-limit paragraph (tests/test_rate_limit_readme_v1_820.py)
    # v1.850 (row DOC70): ADDED_V1_850, its health-rule paragraph (tests/test_health_readme.py)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): ADDED_V1_875, its words on a limiter of your own (tests/test_readme_limiter_v1_875.py)
    # v1.885 (row DOC77): ADDED_V1_885, its sentence on the outage replay (tests/test_readme_outage_replay_v1_885.py)
    # v1.886 (row DOC78): GROWN_V1_886, its sentence on the whole-call deadline and the reworded outage one (tests/test_readme_deadline_v1_886.py)
    # v1.887 (row T130): GROWN_V1_887, its deadline sentence's record a monitor's (tests/test_readme_deadline_record_v1_887.py)
    # v1.888 (row T131): GROWN_V1_888, its deadline sentence's started entries running on (tests/test_readme_deadline_runs_on_v1_888.py)
    # v1.898 (row DOC82): GROWN_V1_898, its deadline sentence naming `.call_delegated` and the two clauses it drops for room (tests/test_readme_delegated_deadline_v1_898.py)
    # v1.902 (row DOC83): GROWN_V1_902, its deadline sentence naming `.call_pair` and a pair harness's time left (tests/test_readme_pair_deadline_v1_902.py)
    # v1.907 (row DOC84): GROWN_V1_907, its deadline sentence naming the shed shadow and the strong leg and procedure call not made, and the two clauses it drops for room (tests/test_readme_later_calls_deadline_v1_907.py)
    # v1.909 (row DOC89): GROWN_V1_909, its deadline sentence naming a procedure's `fn` reading the time left, and the sliced-call clause it drops for room (tests/test_readme_procedure_time_left_v1_909.py)
    # v1.927 (row DEL1ic, part DEL1ic2): GROWN_V1_927, its pair-paragraph clause on `report --sides` and the two clauses it drops for room (tests/test_readme_report_sides_v1_927.py)
    # v1.928 (row DOC99): GROWN_V1_928, the `--sides` clause naming `--current-prices REGISTRY` (tests/test_readme_current_prices_v1_928.py)
    # v1.953 (row LOG3b): GROWN_V1_953, the write-errors sentence less the three clauses dropped for room (tests/test_readme_write_errors_v1_953.py)
    # v1.956 (row LOG2b): GROWN_V1_956, the keep_records sentence naming `load_logs([path])` (tests/test_readme_live_log_v1_956.py)
    # v1.1010 (row CAL7c): GROWN_V1_1010, step 9's lock sentence less the pin sentence and the promote lead-in dropped for room (tests/test_readme_stale_lock_v1_1010.py)
    # v1.1023 (row OUT4b): GROWN_V1_1023, the promote paragraph's rotated-FILE sentence less the cheaper-challenger clause dropped for room (tests/test_readme_promote_rotated_v1_1023.py)
    # v1.1032 (row DOC114): GROWN_V1_1032, step 9's lock sentence restated with the cost of a left lock, any host's lock by age and the margin's pointer (tests/test_readme_stale_lock_words_v1_1032.py)
    # v1.1035 (row DOC116): GROWN_V1_1035, the savings clause before build cost and the record-format clause 9 bytes shorter (tests/test_readme_savings_caveat_v1_1035.py)
    assert size(text, PRODUCTION) - ADDED_V1_731 - GROWN_V1_733 - ADDED_V1_762 - ADDED_V1_771 - ADDED_V1_804 - GROWN_V1_820 - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - ADDED_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 == SECTION_V1_727 == 25_851


def test_the_workflow_cap_fails_one_byte_over():
    # review iter-593 nit 5: as tests/test_readme_production.py does for the production cap
    text = read("README.md")
    at = padded(text, WORKFLOWS, WORKFLOWS_CAP - size(text, WORKFLOWS))
    assert size(at, WORKFLOWS) == WORKFLOWS_CAP and cap_problems(at, WORKFLOWS_CAP, WORKFLOWS) == []
    over = padded(at, WORKFLOWS, 1)
    assert size(over, WORKFLOWS) == WORKFLOWS_CAP + 1
    assert cap_problems(over, WORKFLOWS_CAP, WORKFLOWS) == [
        f"`{WORKFLOWS}` is {WORKFLOWS_CAP + 1:,} bytes, over its {WORKFLOWS_CAP:,}-byte cap"]
    # the padding lands in the workflow section only
    assert size(over, PRODUCTION) == size(text, PRODUCTION) and moved_text(over).endswith(moved_text(text))


def test_design_states_v1_728_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    [mine] = [line for line in five2.splitlines() if line.startswith("- v1.728 README workflow section's room (row DOC55a, ")]
    for kept in ("the 5,000-byte cap of `## Route each step of a workflow` (v1.727) is the 3,164 bytes the move left there "
                 "and 1,836 bytes of room",
                 "which holds a paragraph of at most v1.724's 600 bytes, with its blank line, for each of the three later "
                 "rows on workflows v1.727 names (CHAIN2, CHAIN3 and CHAIN4; 3 x 602 = 1,806), but not a fourth, nor a "
                 "second example of v1.725's size (2,533 bytes with v1.726's clause)",
                 "so a row that puts a transcript in the section states a higher cap in this subsection first",
                 "\"the new one is 3,164 bytes, under a cap of 5,000\"",
                 "the Status line says the production section is within 26,000 bytes again",
                 "No README byte, package module, evidence file or README transcript changes."):
        assert mine.count(kept) == 1, kept
    lines = five2.splitlines()
    assert lines[lines.index(mine) - 1].startswith("- v1.727 README workflow section (row DOC55, ")
    assert len(mine.encode("utf-8")) <= 6_000 and mine.isascii()
    # review iter-593 nit 1: the Status clause says what v1.727's bullet says
    status = design.splitlines()[2]
    assert int(re.match(r"Status: v1\.(\d+), ", status)[1]) >= 728
    if status.startswith("Status: v1.728, "):
        assert status.count("right after `## Running it in production`, which is within 26,000 bytes again (row DOC55); ") == 1
        assert "25,851 bytes again" not in status
    [line] = [x for x in read("CHANGELOG.md").splitlines() if x.startswith("- v1.728 (")]
    assert line.startswith("- v1.728 (2026-11-29): docs and tests (5.2, row DOC55a, review iter-593 should-fix 1 and 2, ")
    assert line.count("states what its 1,836 bytes of room hold") == 1
    assert line.endswith(" README.md and every evidence file keep their bytes.")
    assert len(line.encode("utf-8")) <= 600
