"""The size budget of DESIGN.md sections 12 and 13 (DESIGN 12 v1.386, row DOC21; added by v1.387,
row DOC21a).

Measure, as the 12.8 size budget (v1.335): a subsection is the UTF-8 bytes from its ``### 12.N ``
or ``### 13.N `` heading line, included, through the line before the next ``#``, ``##`` or ``###``
heading (or the end of the text), each line with its newline, so a ``####`` line stays inside it and
the blank line before the next heading counts; a section runs from its ``## 12. `` or ``## 13. `` line
to the next ``#`` or ``##`` line (DESIGN.md's one ``# `` line is its title, so this is the next ``##``
line); a line is measured without its newline. On 12.8 this is tests/test_readme_evidence_budget.py
``design_12_8``.

Each subsection number has a class in CLASS, and each class a cap in CAPS; a number CLASS lacks
fails, as does a ``###`` line of a section that is no ``### 12.N`` or ``### 13.N`` heading of that
section. A subsection in PENDING, the eleven over their caps at v1.386, is held at most its size when
DOC21a landed (the sizes at 6c79574 that v1.386 lists, which v1.386 and v1.387 leave unchanged)
or the smaller size a part of its trim leaves (v1.388),
never required at most its cap, and must stay over its cap: the row that trims it removes its number.
Each line of the two sections is at most LINE_CAP bytes but the ones PENDING_LINES names by their
opening text, each held at most its size and required to stay over LINE_CAP; an opening must open
exactly one line. The section totals, SECTION_CAPS, bind each section as measured once PENDING is empty,
and until then each section with every PENDING subsection cut to its cap (v1.456).

History pointers (v1.388, row DOC21m): each ``(history: CHANGELOG.md ...)`` pointer of the two sections
lists ``vX.Y`` and ``vX.Y to vX.Z`` items joined by ``, ``, each version (both ends of a range) with a
CHANGELOG.md line, and POINTERS names, by the opening of its line, each pointer a trim wrote with the list
it gives, so a pointer that is moved, changed or added without an entry fails.

Research notes out of 12.8 (v1.390, row DOC21o): the seven research-note bullets of 12.8, with the README
sub-bullet of the first, are 12.22, a research-notes spec with a cap of 40,000 bytes, in the same order
(RESEARCH_NOTES); 12.8 holds none of them and leaves PENDING, and the `## 12.` total is 300,000 bytes
(330,000 from v1.456, 345,000 from v1.478, 360,000 from v1.481, 375,000 from v1.523, 390,000 from v1.528, 405,000 from v1.541,
420,000 from v1.553, 445,000 from v1.558, 460,000 from v1.575, 475,000 from v1.827, 500,000 from v1.828, 550,000 from v1.829,
565,000 from v1.865, 581,000 from v1.903).

The time-limit line (v1.391, row DOC26): the 12.13 time-limit bullet keeps its contract and puts its earlier
bases behind one history pointer (POINTERS), so it is at most LINE_CAP and PENDING_LINES is empty; 12.13
stayed in PENDING at the smaller size the trim left, for DOC21c.

The rest of 12.13 (v1.392, row DOC21c): each changed line of 12.13 keeps its contract in force, stated from
the workflow and the tests as they are, and its history behind one pointer (POINTERS), so 12.13 is at most
its workflow cap and leaves PENDING; the heading keeps one tag per clause, and the restatements of the time
limit it dropped are in the time-limit bullet's pointer.

The ledger runs (v1.394, row E23): 13.15, the ledger hand-off converter, is a converter.

Room in 12.22 (v1.421, row DOC34): the eight research-note lines of v1.124 to v1.191 drop the scope
sentences of the slices that added them (`No change under ...`), their explanatory clauses and the
definitions they restated from 12.3, each keeping its contract with one history pointer (POINTERS).
v1.422 (row DOC34b): the same lines restate their contract in fewer words; each rule several of them repeated
is stated once and the others name the line that holds it (BORROWED).
v1.457 (row DOC38a): 12.22 drops its explanatory clauses (why a rule holds, what another section
defines, what a later slice would do), each contract item staying; the seed by seed line takes the
best single model from the where-routing-pays line (BORROWED), and the versions the dropped clauses
named have their CHANGELOG.md lines (DOC38A_DROPPED).
v1.460 (row DOC38b): the per-task ceiling, seed by seed, check fallback and below-bar lines restate their
contract in fewer words, and the where-routing-pays and no-model-clears lines their test and output
sentences, each contract item staying (DOC38B_DROPPED); the seed by seed exit list names a best single
model that differs between bars or flavors (review iter-321 nit 3, BORROWED).

The registry pair (v1.431, row E24): 12.23, the registry-pair converter, is a converter.
Delegation research notes (v1.461, row DOC38c): the four 12.22 lines that specify delegation research notes,
or the README paragraph that links two, are 13.16, word for word and in the same order (DELEGATION_NOTES), a
research-notes subsection with 12.22's cap, which raises the `## 13.` total by 40,000 to 240,000; the tests of
the eight lines of v1.124 to v1.191 (DOC34_LINES) and of the wordings v1.457 and v1.460 dropped read both.
12.24, the registry-pair results (v1.433, row E24b), is a routing results subsection; 13.17, the registry-pair
delegation results (v1.468, row E25a), a delegation results subsection, which raises the `## 13.` total by 22,000.
Longtail-SWE (v1.478, row E26a): 12.25, the Longtail-SWE converter, is a converter, which raises the `## 12.`
total by 15,000 to 345,000; 12.26, the Longtail-SWE results (v1.481, row E26c), is a routing results
subsection, which raises it by 15,000 to 360,000; 12.27, the AutoBench slice results (v1.523, row
STRAT3f), is a routing results subsection, which raises it by 15,000 to 375,000; 12.28, the LiveCodeBench
slice results (v1.528, row STRAT3h), is a routing results subsection, which raises it by 15,000 to 390,000;
12.29, the tau2-bench cascade results (v1.541, row ESC3c), is a routing results subsection, which raises it by
15,000 to 405,000; 12.30, the LiveCodeBench cascade results (v1.553, row ESC3m), is a routing results
subsection, which raises it by 15,000 to 420,000; 12.31, the token permissions and Python versions of both
workflows (v1.558, row DOC47), is a workflow subsection, which raises it by 25,000 to 445,000; 12.32, the
LiveCodeBench variant results (v1.575, row VAR1b), is a routing results subsection, which raises it by 15,000
to 460,000; 12.33, the RouterBench rate-limit results (v1.827, row DOC69a), is a routing results subsection, which
raises it by 15,000 to 475,000; 12.34, the repeated-line rule of the `evidence` workflow (v1.828, row DOC69b), is a
workflow subsection, which raises it by 25,000 to 500,000; 12.35, the Results at a glance rule of the README
evidence section (v1.829, row DOC69c), is a README evidence subsection, which raises it by 50,000 to 550,000;
12.36, the RouterBench outage results (v1.865, row DOC75), is a routing results subsection, which raises it by
15,000 to 565,000; 12.37, the evaluator's reasons, readings and history (v1.903, row DOC49), is a contract
subsection, which raises it by 16,000 to 581,000.
Longtail-SWE delegation (v1.498, row E27a): 13.18, the Longtail-SWE delegation results, is a delegation results
subsection, which raises the `## 13.` total by 22,000 to 284,000.

The registry pair in the workflow (v1.443, row E24e): three `is rerun` lines of 12.13 drop what the Steps,
RouterBench and Tests lines already state for every rerun block (its place in `Regenerate`, `Compare` and the
top comment, and the test reading it), so 12.13 has room for the registry pair's lines.
The registry-pair delegation in the workflow (v1.472, row E25c): the no-cache, repeated-line and two delegation
`is rerun` lines of 12.13 drop the reasons they gave against a cache, the restatements of the repeated-line
rule and what that rule and the Steps line state, so 12.13 has room for the delegation block's bullet.
Longtail-SWE in the workflow (v1.489, row E26d): the runner, token-permissions, no-cache, Steps and three
`is rerun` lines of 12.13 drop asides, the reasons against a cache that are not the purpose, the tau2-bench
run-file detail and what the Steps line states of each block's lines, so 12.13 has room for the Longtail-SWE
bullet and the `pyarrow` install.
The AutoBench slices in the workflow (v1.525, row STRAT3g): the runner, token-permissions, no-cache, Steps,
repeated-line and two `is rerun` lines of 12.13 drop asides and reasons that are not the contract, so 12.13 has
room for the slices bullet and grows by 16 bytes, leaving rows CI27 and T21 the room they had.
The LiveCodeBench slices in the workflow (v1.530, row STRAT3i): the workflow, no-cache, RouterBench and
registry-pair delegation lines of 12.13 drop asides, the growth history of their lists and what the Steps line
states, so 12.13 has room for the LiveCodeBench block in the slices bullet and grows by 9 bytes.
The tau2-bench cascades in the workflow (v1.544, row ESC3e): the runner line drops the reason the workflow's
runner comment gives, the repeated-line, RouterBench and Python-versions lines an aside each and the no-cache
line restates the caching reference in fewer words, so 12.13 has room for the cascades bullet and grows by 198
bytes.
The token permissions and Python versions out of 12.13 (v1.558, row DOC47): the two 12.13 bullets that bind
`ci.yml` as much as the `evidence` workflow are 12.31, in the same order, word for word but for the two `this
workflow`, each now `evidence.yml`, a workflow subsection with 12.13's cap (SHARED_CI), so 12.13 has room for the
queued workflow lines; 12.13's job bullet names 12.31 for the `ci.yml` matrix.
Notes out of 13.2 (v1.683, row DOC51): the two items of 13.2 that state no cost, the D = P difference for work
of one call and the v1.242 bullet on why the parent's own output in a shared call stays uncharged, are 13.19,
in the same order, word for word but for the v1.242 opening and its `above` and `this section`, each now 13.2
(COST_NOTES), a contract subsection with 13.2's cap, which raises the `## 13.` total by 16,000 to 300,000, so
13.2 has room for the pair's delegate cost.
More notes out of 13.2 (v1.705, row DOC52): the inline minus delegating differences of its v1.38 and v1.41 bullets,
the v1.41 list of what is not modelled and the bullet on what its costs assume, none a cost, are 13.19's too, after
a v1.705 bullet, in their 13.2 order, word for word, each sub-bullet under a bullet naming its 13.2 bullet, but for the
last's `This`, now 13.2 (COST_NOTES_V1_704), so 13.2 has room for its contract with no class, cap or total raised, and
13.2 points to them in one bullet (COST_NOTES_V1_705_POINTER); the conditions 13.8 v1.253 and the research notes work
from a difference, 13.5 v1.31's saving, 14's list and README's three citations of the moved items name 13.19.
Five more notes out of 13.2 (v1.708, row DOC54): the v1.212 bullet's sentence on the delegate's `select` before
v1.219, the v1.33 bullet's on the 12.3 evaluator and the 13.9 harness, the v1.684 and v1.686 stated limits and the
v1.706 bullet's closing sentence, none a cost, are 13.19's after a v1.708 bullet, in their 13.2 order, word for word,
each under a bullet naming its 13.2 bullet, but for the v1.212 one's full stop (COST_NOTES_V1_707), and 13.2's
pointer names them, so 13.2 is at least 1,000 bytes under its cap with no class, cap or total raised.
The RouterBench rate limits out of 12.7 (v1.827, row DOC69a): the 12.7 rate-limit and rate-limit table bullets
(v1.822 to v1.826) are 12.33, in the same order, word for word (RATE_LIMIT_BULLETS), a routing results subsection
with 12.7's cap, which raises the `## 12.` total by 15,000 to 475,000, so 12.7 is at least 1,500 bytes under its
cap; 12.7 points to them in one bullet, and no file but CHANGELOG.md names either by its old place
(RATE_LIMIT_STALE).
The repeated-line rule out of 12.13 (v1.828, row DOC69b): the 12.13 bullet on one run of a repeated line (v1.215)
is 12.34, word for word but for the section its quoted comment sentence names, now 12.34 in that sentence of the
workflow's top comment too (REPEATED_LINE_BULLET), a workflow subsection with 12.13's cap, which raises the `## 12.`
total by 25,000 to 500,000, so 12.13 is at least 1,500 bytes under its cap; 12.13 points to it in one bullet in its
place, and no file but CHANGELOG.md names it by its old place (REPEATED_LINE_STALE).
The Results at a glance rule out of 12.8 (v1.829, row DOC69c): the 12.8 bullet on what follows the README evidence
section's opening paragraph before its first `###` (v1.23) is 12.35, word for word (GLANCE_BULLET), a README
evidence subsection with 12.8's cap, which raises the `## 12.` total by 50,000 to 550,000, so 12.8 is at least
1,000 bytes under its v1.344 ceiling, which stays; 12.8 points to it in one bullet in its place, and no file but
CHANGELOG.md names it by its old place (GLANCE_STALE).
The LLMRouterBench rate limits in the workflow (v1.861, row E29c): the LiveCodeBench cascades line of 12.13 drops its
v1.559 forecast of the run's seconds, which the measured runs of the time-limit basis replace (v1.846), and the
cascades-by-domain line its 0.07 seconds, so 12.13 has room for the LLMRouterBench rate-limit bullet and stays at
least 1,500 bytes under its cap. As 12.13 and 12.34 now name LLMRouterBench's block as the 12.7 one (12.7 v1.858),
RATE_LIMIT_STALE keeps of the two block forms only the words that named RouterBench's, and 12.13 names that
RESULTS.md's line by its dataset.
The RouterBench outage replay out of 12.33 (v1.865, row DOC75): the 12.33 outage-replay bullet (v1.863, as v1.864
amended it) is 12.36, word for word (OUTAGE_BULLET), a routing results subsection with 12.33's cap, which raises the
`## 12.` total by 15,000 to 565,000, so the rows that add the outage table and reading have room; 12.33 points to it
in one bullet in its place, and no file but CHANGELOG.md names it by its old place (OUTAGE_STALE).
The evaluator's reasons, readings and history out of 12.3 (v1.903, row DOC49): 12.3's empty-split, granularity and
slice-reading bullets and its clauses on what a v1.261 check, the v1.263 registry and the v1.135 sums replaced are
12.37, word for word (READING_LINES, READING_CLAUSES), a contract subsection with 12.3's cap, which raises the
`## 12.` total by 16,000 to 581,000, so 12.3 is at least 1,500 bytes under its cap; 12.3 points to them in one
bullet, its Reading the numbers bullet stays, and no file but CHANGELOG.md names one by its old place
(READING_STALE).

The section totals (v1.456, row DOC37): each total is the one last set with the subsections it counted,
`## 12.` 300,000 at v1.390 with 12.1 to 12.22 and `## 13.` 185,000 at v1.386 with 13.1 to 13.14
(TOTAL_BASES), raised by the cap of each subsection added after them (12.23 and 12.24, 13.15, from v1.461,
13.16, from v1.468, 13.17, from v1.478, 12.25, from v1.481, 12.26, from v1.498, 13.18, from v1.523, 12.27,
from v1.528, 12.28, from v1.541, 12.29, from v1.553, 12.30, from v1.558, 12.31, from v1.575, 12.32, from
v1.683, 13.19, from v1.827, 12.33, from v1.828, 12.34, from v1.829, 12.35, from v1.865, 12.36 and, from v1.903,
12.37), so 581,000 and
300,000. While PENDING is not empty, each section with every PENDING subsection cut to its cap
(`projected`) must fit its total; the DESIGN 12 Caps bullet names each subsection of GROUPS in its class,
with that class's cap, and states the totals (CAPS_CLAUSES, `caps_bullet_problems`). So a subsection
added without a class, a Caps clause or a raised total fails in its own slice, not at the last trim.
"""
import hashlib
import re
from pathlib import Path

import pytest

from test_readme_evidence_budget import DESIGN_12_8_CEILINGS, PENDING as PENDING_12_8, design_12_8

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
SECTIONS = ("12", "13")
SECTION_CAPS = {"12": 581_000, "13": 300_000}  # v1.456, 12 v1.903 (565,000 at v1.865, 550,000 at v1.829, 500,000 at v1.828, 475,000 at v1.827, 460,000 at v1.575, 445,000 at v1.558, 420,000 at v1.553, 405,000 at v1.541, 390,000 at v1.528, 375,000 at v1.523, 360,000 at v1.481, 345,000 at v1.478, 330,000 at v1.456), 13 v1.683 (284,000 at v1.498, 262,000 at v1.468, 240,000 at v1.461); 12 300,000 at v1.390 and 260,000 at v1.386, 13 185,000
# The total each section had when it last counted its subsections, the version that set it, and the last
# subsection number it counted (12 v1.390 with 12.1 to 12.22, 13 v1.386 with 13.1 to 13.14); each
# subsection numbered after it raises its section's total by the cap of its class (v1.456, row DOC37).
TOTAL_BASES = {"12": (300_000, "v1.390", 22), "13": (185_000, "v1.386", 14)}
LINE_CAP = 6_000
# The class of each subsection number (DESIGN 12 v1.386 Caps bullet; research notes v1.390) and the cap of each class.
GROUPS = {
    "contract": ("12.1", "12.2", "12.3", "12.4", "12.5", "13.1", "13.2", "13.3", "13.4", "13.5", "13.6", "13.7",
                 "13.19", "12.37"),
    "converter": ("12.6", "12.9", "12.11", "12.14", "12.16", "12.18", "12.20", "12.23", "12.25", "13.11", "13.15"),
    "routing results": ("12.7", "12.10", "12.12", "12.15", "12.17", "12.19", "12.21", "12.24", "12.26", "12.27",
                        "12.28", "12.29", "12.30", "12.32", "12.33", "12.36"),
    "delegation results": ("13.10", "13.12", "13.13", "13.14", "13.17", "13.18"),
    "README evidence": ("12.8", "12.35"),
    "workflow": ("12.13", "12.31", "12.34"),
    "limits and test status": ("13.8",),
    "delegation evaluator": ("13.9",),
    "research notes": ("12.22", "13.16"),
}
CAPS = {
    "contract": 16_000,
    "converter": 15_000,
    "routing results": 15_000,
    "delegation results": 22_000,
    "README evidence": 50_000,
    "workflow": 25_000,
    "limits and test status": 20_000,
    "delegation evaluator": 25_000,
    "research notes": 40_000,
}
CLASS = {number: kind for kind, numbers in GROUPS.items() for number in numbers}
# The subsections over their caps and their sizes when DOC21a landed; each trim row removes its number
# (12.8 DOC21b, split into DOC21m to DOC21o, the last of which, v1.390, removed it at 45,002 bytes, 12.13 DOC26
# then DOC21c, which removed it, v1.392, 13.8 DOC21d, 13.10 DOC21e, 13.9 DOC21f, 12.21 DOC21g, 12.17 DOC21h,
# 12.14 DOC21i, 13.12 DOC21j, 13.14 DOC21k, 13.11 DOC21l).
PENDING = {
    "13.8": 40_244,
    "13.10": 37_657,
    "13.9": 39_997,
    "12.21": 28_793,
    "12.17": 23_987,
    "12.14": 22_463,
    "13.12": 28_327,
    "13.14": 25_202,
    "13.11": 16_853,
}
# The lines over LINE_CAP, by their opening text, and their sizes when DOC21a landed: none left. DOC21m
# (v1.388) brought the two 12.8 bullets, 8,660 and 6,027 bytes, under LINE_CAP, and DOC26 (v1.391) the
# 12.13 time-limit bullet, 17,019 bytes.
PENDING_LINES = {}
SECTION_END = re.compile(r"#{1,2} ")
HEADING = re.compile(r"#{1,3} ")
SUBSECTION = re.compile(r"### (\d+)\.(\d+) ")


def size(lines):
    return sum(len(line.encode("utf-8")) for line in lines)


def measure(text):
    """Sections 12 and 13 of DESIGN.md `text` as (sections, subsections, lines, strays): sections maps
    "12" and "13" to their bytes; subsections lists (number, bytes) in text order; lines lists
    (line number, bytes without its newline, the line) for each line of the two sections; strays lists
    (line number, the line) for each `###` line of a section that is no `### N.M ` heading of it."""
    lines = text.splitlines(keepends=True)
    sections, subsections, measured, strays = {}, [], [], []
    for number in SECTIONS:
        starts = [i for i, line in enumerate(lines) if line.startswith(f"## {number}. ")]
        if len(starts) != 1:
            raise ValueError(f"DESIGN.md has {len(starts)} `## {number}.` lines, not one")
        start = starts[0]
        end = next((i for i in range(start + 1, len(lines)) if SECTION_END.match(lines[i])), len(lines))
        sections[number] = size(lines[start:end])
        for i in range(start, end):
            line = lines[i]
            measured.append((i + 1, len(line.rstrip("\r\n").encode("utf-8")), line))
            if not line.startswith("### "):
                continue
            found = SUBSECTION.match(line)
            if found is None or found[1] != number:
                strays.append((i + 1, line.rstrip("\r\n")))
                continue
            upto = next((j for j in range(i + 1, len(lines)) if HEADING.match(lines[j])), len(lines))
            subsections.append((f"{found[1]}.{found[2]}", size(lines[i:upto])))
    return sections, subsections, measured, strays


def projected(sections, subsections, classes=CLASS, pending=PENDING):
    """Each section's bytes with every `pending` subsection cut to exactly its cap and the rest as measured
    (v1.456, row DOC37), from the `sections` and `subsections` that `measure` gives; a pending subsection
    at or under its cap, or with no class, takes nothing off."""
    totals = dict(sections)
    for number, got in subsections:
        if number in pending and number in classes:
            totals[number.split(".")[0]] -= max(0, got - CAPS[classes[number]])
    return totals


def problems(text, classes=CLASS, pending=PENDING, pending_lines=PENDING_LINES, section_caps=SECTION_CAPS):
    """Every way DESIGN.md `text` breaks the budget of sections 12 and 13, as messages; empty when it
    keeps it."""
    sections, subsections, lines, strays = measure(text)
    found = [f"line {at} is a `###` line of its section but no `### N.M ` heading of it: {line[:60]!r}"
             for at, line in strays]
    numbers = [number for number, _ in subsections]
    for number in sorted(set(numbers)):
        if numbers.count(number) > 1:
            found.append(f"`### {number}` appears {numbers.count(number)} times")
    for number in pending:
        if number not in numbers:
            found.append(f"PENDING names `{number}`, which is no `###` heading of sections 12 and 13")
    for number, got in subsections:
        if number not in classes:
            found.append(f"`### {number}` has no class in CLASS")
            continue
        kind = classes[number]
        cap = CAPS[kind]
        if number in pending:
            if got > pending[number]:
                found.append(f"`### {number}` is {got:,} bytes, over its pending size {pending[number]:,}")
            elif got <= cap:
                found.append(f"`### {number}` is {got:,} bytes, at or under its {kind} cap {cap:,}: "
                             f"remove it from PENDING")
        elif got > cap:
            found.append(f"`### {number}` is {got:,} bytes, over its {kind} cap {cap:,}")
    for opening in pending_lines:
        count = sum(1 for _, _, line in lines if line.startswith(opening))
        if count != 1:
            found.append(f"PENDING_LINES names `{opening.strip()}`, which opens {count} lines of sections "
                         f"12 and 13, not one")
    for at, got, line in lines:
        opening = next((o for o in pending_lines if line.startswith(o)), None)
        if opening is None:
            if got > LINE_CAP:
                found.append(f"line {at} is {got:,} bytes, over the line cap {LINE_CAP:,}: {line[:60]!r}")
        elif got > pending_lines[opening]:
            found.append(f"line {at}, `{opening.strip()}`, is {got:,} bytes, over its pending size "
                         f"{pending_lines[opening]:,}")
        elif got <= LINE_CAP:
            found.append(f"line {at}, `{opening.strip()}`, is {got:,} bytes, at or under the line cap "
                         f"{LINE_CAP:,}: remove it from PENDING_LINES")
    if not pending:
        for number in SECTIONS:
            if sections[number] > section_caps[number]:
                found.append(f"`## {number}.` is {sections[number]:,} bytes, over {section_caps[number]:,}")
    else:
        # v1.456 (row DOC37): until then, each section with every pending subsection cut to its cap.
        totals = projected(sections, subsections, classes, pending)
        for number in SECTIONS:
            if totals[number] > section_caps[number]:
                found.append(f"`## {number}.` would be {totals[number]:,} bytes with each PENDING subsection "
                             f"at its cap, over {section_caps[number]:,}")
    return found


def test_design_keeps_the_budget():
    assert problems(DESIGN.read_text(encoding="utf-8")) == []


def test_the_class_table_names_every_heading_once_in_order():
    _, subsections, _, strays = measure(DESIGN.read_text(encoding="utf-8"))
    numbers = [number for number, _ in subsections]
    by_number = sorted(CLASS, key=lambda n: tuple(int(part) for part in n.split(".")))
    assert numbers == by_number
    assert len(CLASS) == sum(len(group) for group in GROUPS.values()) == 56  # 55 before 12.37 (v1.903), 54 before 12.36 (v1.865), 53 before 12.35 (v1.829), 52 before 12.34 (v1.828), 51 before 12.33 (v1.827), 36 before 13.15 (v1.394), 37 before 12.23 (v1.431), 38 before 12.24 (v1.433), 39 before 13.16 (v1.461), 40 before 13.17 (v1.468), 41 before 12.25 (v1.478), 42 before 12.26 (v1.481), 43 before 13.18 (v1.498), 44 before 12.27 (v1.523), 45 before 12.28 (v1.528), 46 before 12.29 (v1.541), 47 before 12.30 (v1.553), 48 before 12.31 (v1.558), 49 before 12.32 (v1.575), 50 before 13.19 (v1.683)
    assert set(GROUPS) == set(CAPS)
    assert strays == []


def test_pending_holds_exactly_the_subsections_and_lines_over_their_caps():
    _, subsections, lines, _ = measure(DESIGN.read_text(encoding="utf-8"))
    over = {number for number, got in subsections if got > CAPS[CLASS[number]]}
    assert over == set(PENDING)
    long_lines = {line[:200] for _, got, line in lines if got > LINE_CAP}
    assert len(long_lines) == len(PENDING_LINES)
    assert all(any(line.startswith(o) for o in PENDING_LINES) for line in long_lines)


LISTED = re.compile(r"(1[23]\.\d+) ([\d,]+)(?: bytes)?, ([\d,]+) over \(")
# How the v1.386 bullet names each long line's size (review iter-245 nit 2: tied to the line). PENDING_LINES
# is empty from v1.391, so these are read for no entry now; they stay as the form a pending line's listed
# size takes, and a line over LINE_CAP later is a new problem, never a PENDING_LINES entry (v1.392).
LINE_LISTED = {
    "- Time limit and retries (v1.152, ": re.compile(r"its time-limit bullet, a line of ([\d,]+) bytes"),
    "- Where routing pays (v1.124): ": re.compile(r"`Where routing pays` bullet, ([\d,]+) bytes"),
    "- Where delegation pays at a glance (v1.258, row DOC15): ": re.compile(
        r"`Where delegation pays at a glance`, ([\d,]+), "),
}


def number_of(shown):
    return int(shown.replace(",", ""))


def test_pending_sizes_are_at_most_the_ones_v1_386_lists():
    # The DESIGN 12 `Over a cap at v1.386` bullet gives each subsection over its cap with its size and
    # excess at 6c79574, and the three long lines' sizes. Each PENDING entry is at most its listed size,
    # whose excess over the CAPS value of its class is the listed one, and each PENDING_LINES entry at
    # most its listed size; so an entry is never raised, and a partial trim (DOC26 in 12.13) may lower
    # one (review iter-245 should-fix 1).
    bullets = [line for line in DESIGN.read_text(encoding="utf-8").splitlines()
               if line.startswith("- Over a cap at v1.386")]
    assert len(bullets) == 1
    listed = {number: (number_of(held), number_of(excess)) for number, held, excess in LISTED.findall(bullets[0])}
    assert len(listed) == 11
    for number, held in PENDING.items():
        listed_size, listed_excess = listed[number]
        assert held <= listed_size
        assert listed_excess == listed_size - CAPS[CLASS[number]]
    assert set(PENDING_LINES) <= set(LINE_LISTED)
    for opening, held in PENDING_LINES.items():
        found = LINE_LISTED[opening].findall(bullets[0])
        assert len(found) == 1 and held <= number_of(found[0])


def test_the_measure_is_design_12_8_on_12_8():
    text = DESIGN.read_text(encoding="utf-8")
    assert dict(measure(text)[1])["12.8"] == design_12_8(text)
    small_text = "# T\n## 12. S\n### 12.7 A\na\n### 12.8 B\nb\u00e9\n#### C\nc\n\n### 12.9 D\nd\n## 13. U\n"
    assert dict(measure(small_text)[1])["12.8"] == design_12_8(small_text) == len(
        "### 12.8 B\nb\u00e9\n#### C\nc\n\n".encode())


def test_each_measure_runs_from_its_heading_to_the_next_of_its_level_or_higher():
    text = ("# T\n## 11. Before\nx\n## 12. Twelve\no\n### 12.1 A\na\n#### deeper\n\n### 12.2 B\nb\u00e9\n"
            "## 13. Thirteen\n### 13.1 C\nc\n")
    sections, subsections, lines, strays = measure(text)
    assert sections == {
        "12": len("## 12. Twelve\no\n### 12.1 A\na\n#### deeper\n\n### 12.2 B\nb\u00e9\n".encode()),
        "13": len("## 13. Thirteen\n### 13.1 C\nc\n"),  # the last section runs to the end of the text
    }
    assert subsections == [("12.1", len("### 12.1 A\na\n#### deeper\n\n")), ("12.2", 15), ("13.1", 13)]
    # Lines are numbered from 1 in the whole text and measured without their newline; e-acute is 2 bytes.
    assert [(at, got) for at, got, _ in lines] == [(4, 13), (5, 1), (6, 10), (7, 1), (8, 11), (9, 0), (10, 10),
                                                    (11, 3), (12, 15), (13, 10), (14, 1)]
    assert strays == []
    # A `#` line ends a section and a subsection too, as in `design_12_8`.
    appendix = text + "# Appendix\nq\n"
    assert measure(appendix)[0] == sections and measure(appendix)[1] == subsections
    assert dict(measure(appendix)[1])["13.1"] == len("### 13.1 C\nc\n")


def pad(count):
    """`count` bytes of `x` lines, each at most 5,000 bytes with its newline."""
    assert count >= 1
    full, rest = divmod(count, 5_000)
    return ("x" * 4_999 + "\n") * full + ("x" * (rest - 1) + "\n" if rest else "")


def sub(number, total, name="S"):
    """A `### number` subsection of exactly `total` bytes."""
    head = f"### {number} {name}\n"
    return head + pad(total - len(head))


def small(twelve="", thirteen="", opening=""):
    """Sections 12 and 13 between an 11 and a 14; `opening` is the 12 text before its first `###` line,
    from line 5."""
    return (f"# T\n## 11. Before\nx\n## 12. Twelve\n{opening}{twelve}## 13. Thirteen\n{thirteen}"
            f"## 14. After\nz\n")


SMALL = {"12.1": "contract", "12.2": "converter", "12.3": "README evidence",
         **{f"12.{n}": "contract" for n in range(4, 23)},
         **{f"13.{n}": "delegation results" for n in range(1, 10)}}
LONG = "- Long (v1.1): "
HELD = {"12.3": 50_001}


def long_line(total, opening=LONG):
    return opening + "y" * (total - len(opening)) + "\n"


@pytest.mark.parametrize("text, pending, pending_lines, message", [
    # One byte over a cap, for two classes.
    (small(sub("12.1", 16_001), sub("13.1", 1_000)), {}, {}, "`### 12.1` is 16,001 bytes, over its contract cap 16,000"),
    (small(sub("12.1", 100), sub("13.1", 22_001)), {}, {},
     "`### 13.1` is 22,001 bytes, over its delegation results cap 22,000"),
    # One byte over a pending size, and a pending one no longer over its cap.
    (small(sub("12.3", 50_002), sub("13.1", 100)), HELD, {}, "`### 12.3` is 50,002 bytes, over its pending size 50,001"),
    (small(sub("12.3", 50_000), sub("13.1", 100)), HELD, {},
     "`### 12.3` is 50,000 bytes, at or under its README evidence cap 50,000: remove it from PENDING"),
    # A pending number that is no heading, a number with no class, one heading twice, a stray `###` line.
    (small(sub("12.1", 100), sub("13.1", 100)), {"12.9": 10}, {},
     "PENDING names `12.9`, which is no `###` heading of sections 12 and 13"),
    (small(sub("12.1", 100), sub("13.20", 100)), {}, {}, "`### 13.20` has no class in CLASS"),
    (small(sub("12.1", 100) + sub("12.1", 100), sub("13.1", 100)), {}, {}, "`### 12.1` appears 2 times"),
    (small(sub("12.1", 100) + "### Notes\n", sub("13.1", 100)), {}, {},
     "line 7 is a `###` line of its section but no `### N.M ` heading of it: '### Notes'"),
    (small(sub("12.1", 100), sub("12.2", 100)), {}, {},
     "line 8 is a `###` line of its section but no `### N.M ` heading of it: '### 12.2 S'"),
    # One byte over the line cap, over a pending line's size, a pending line at the cap, an opening
    # that opens no line.
    (small(sub("12.1", 100), sub("13.1", 100), opening="y" * 6_001 + "\n"), {}, {},
     "line 5 is 6,001 bytes, over the line cap 6,000: '" + "y" * 60 + "'"),
    (small(sub("12.1", 100), sub("13.1", 100), opening=long_line(7_001)), {}, {LONG: 7_000},
     "line 5, `- Long (v1.1):`, is 7,001 bytes, over its pending size 7,000"),
    (small(sub("12.1", 100), sub("13.1", 100), opening=long_line(6_000)), {}, {LONG: 7_000},
     "line 5, `- Long (v1.1):`, is 6,000 bytes, at or under the line cap 6,000: remove it from PENDING_LINES"),
    (small(sub("12.1", 100), sub("13.1", 100)), {}, {LONG: 7_000},
     "PENDING_LINES names `- Long (v1.1):`, which opens 0 lines of sections 12 and 13, not one"),
    (small(sub("12.1", 100), sub("13.1", 100), opening=long_line(6_500) + long_line(6_500)), {}, {LONG: 7_000},
     "PENDING_LINES names `- Long (v1.1):`, which opens 2 lines of sections 12 and 13, not one"),
])
def test_a_broken_budget_is_named(text, pending, pending_lines, message):
    assert message in problems(text, classes=SMALL, pending=pending, pending_lines=pending_lines)


def test_at_each_cap_and_size_the_budget_holds():
    text = small(sub("12.1", 16_000) + sub("12.2", 15_000) + sub("12.3", 50_001), sub("13.1", 22_000),
                 opening=long_line(7_000) + "y" * 6_000 + "\n")
    assert measure(text)[1] == [("12.1", 16_000), ("12.2", 15_000), ("12.3", 50_001), ("13.1", 22_000)]
    assert problems(text, classes=SMALL, pending=HELD, pending_lines={LONG: 7_000}) == []


def test_the_section_totals_bind_the_projection_until_pending_is_empty():
    # Eighteen 16,000-byte contract subsections and one of 11,986 make `## 12.` 14 + 288,000 + 11,986 =
    # 300,000 bytes, at a total of 300,000; one byte more is over it.
    twelve = "".join(sub(f"12.{n}", 16_000) for n in range(4, 22)) + sub("12.22", 11_986)
    # Eight 22,000-byte delegation results subsections and one of 8,984 make `## 13.` 16 + 176,000 +
    # 8,984 = 185,000 bytes, at a total of 185,000.
    thirteen = "".join(sub(f"13.{n}", 22_000) for n in range(1, 9)) + sub("13.9", 8_984)
    totals = {"12": 300_000, "13": 185_000}
    at_caps = small(twelve, thirteen)
    assert measure(at_caps)[0] == totals
    assert problems(at_caps, classes=SMALL, pending={}, pending_lines={}, section_caps=totals) == []
    over = small(twelve + "\n", thirteen + "\n")
    assert problems(over, classes=SMALL, pending={}, pending_lines={}, section_caps=totals) == [
        "`## 12.` is 300,001 bytes, over 300,000", "`## 13.` is 185,001 bytes, over 185,000"]
    # v1.456 (row DOC37): while PENDING is not empty a total binds its section with each pending subsection
    # cut to its cap. 12.3, held at 50,001 of its 50,000, counts 50,000, so beside it fifteen contract
    # subsections and one of 9,986 make 14 + 50,000 + 240,000 + 9,986 = 300,000, though 300,001 are measured.
    room = sub("12.3", 50_001) + "".join(sub(f"12.{n}", 16_000) for n in range(4, 19)) + sub("12.22", 9_986)
    held = small(room, thirteen)
    sections, subsections, _, _ = measure(held)
    assert sections == {"12": 300_001, "13": 185_000}
    assert projected(sections, subsections, classes=SMALL, pending=HELD) == totals
    assert projected(sections, subsections, classes=SMALL, pending={}) == sections
    assert problems(held, classes=SMALL, pending=HELD, pending_lines={}, section_caps=totals) == []
    assert problems(small(room + "\n", thirteen + "\n"), classes=SMALL, pending=HELD, pending_lines={},
                    section_caps=totals) == [
        "`## 12.` would be 300,001 bytes with each PENDING subsection at its cap, over 300,000",
        "`## 13.` would be 185,001 bytes with each PENDING subsection at its cap, over 185,000"]
    # With nothing pending, the same text has 12.3 over its cap and `## 12.` over its total as measured.
    assert problems(held, classes=SMALL, pending={}, pending_lines={}, section_caps=totals) == [
        "`### 12.3` is 50,001 bytes, over its README evidence cap 50,000", "`## 12.` is 300,001 bytes, over 300,000"]


def test_a_text_without_one_section_line_each_is_an_error():
    with pytest.raises(ValueError, match="has 0 `## 12.` lines, not one"):
        measure("# T\n## 13. U\n")
    with pytest.raises(ValueError, match="has 2 `## 13.` lines, not one"):
        measure("# T\n## 12. S\n## 13. U\n## 13. U\n")


# --- history pointers (DESIGN 12 v1.388, row DOC21m) ----------------------------------------------

CHANGELOG = ROOT / "CHANGELOG.md"
POINTER = re.compile(r"\(history: CHANGELOG\.md (v\d[^)]*)\)")
POINTER_ITEM = re.compile(r"v(\d+\.\d+)(?: to v(\d+\.\d+))?")
CHANGELOG_LINE = re.compile(r"^- v(\d+\.\d+) \(", re.M)
# Each pointer a trim wrote, by the opening of the line that holds it, and the list it gives: the
# versions the sentences it dropped name (DOC21m: four of the seven research-note bullets of 12.8, in 12.22
# from v1.390; DOC21n: thirteen lines of its dataset-subsection bullets; DOC21o: two lines of its size budget clause;
# DOC26: the 12.13 time-limit bullet, tests/test_evidence_workflow.py TIME_LIMIT_HISTORY; DOC21c: the
# other sixteen lines of 12.13 it changed, its heading holding no pointer; DOC34, v1.421: the other four
# research-note lines of v1.124 to v1.177 gain one, and the four that had one extend it).
POINTERS = {
    "- Where routing pays (v1.124): ": "v1.124, v1.305",
    "  - README.md and research/README.md (v1.124, v1.166, v1.303): ": "v1.124, v1.164, v1.166, v1.296, v1.303",
    "- Where delegation pays at a glance (v1.258, row DOC15): ": "v1.258, v1.260, v1.315, v1.316, v1.322, v1.323, v1.328",
    "- When no model clears (v1.144; six datasets from v1.341, row R32, seven from v1.459, row R44): ": "v1.144, v1.341",
    "- Per-task ceiling on RouterBench (v1.146): ": "v1.146",
    "- Seed by seed on LLMRouterBench (v1.177): ": "v1.177, v1.179",
    "- Fallback on a failed check, on LLMRouterBench (v1.181): ": "v1.181 to v1.185",
    "- Below-bar fallback, on LLMRouterBench (v1.191): ": "v1.182, v1.191, v1.201",
    "- README.md has a section `## Evidence: held-out results on public data`, ":
        "v1.17, v1.22, v1.28, v1.30, v1.48, v1.55, v1.65, v1.80, v1.84",
    "- Results at a glance (v1.23): ": "v1.28, v1.32, v1.55, v1.65, v1.80",
    "- LLMRouterBench (v1.164, row E16e): ": "v1.164, v1.168",
    "  - Limits: none from v1.446 (to v1.445 the seventh RESULTS.md bullet), ": "v1.167, v1.168",
    "  - Results at a glance: a bullet, after LiveCodeBench, ": "v1.164, v1.166",
    "  - Tests: `tests/test_evidence_llmrouterbench_results.py` ": "v1.164, v1.166",
    "- Delegation on tau2-bench (v1.80): ": "v1.92, v1.336, v1.337",
    "- Delegation on LLMRouterBench (v1.200, row E17d): ": "v1.200, v1.316",
    "- LLM Routing Response Bank (v1.296, row E20e): ": "v1.296, v1.299",
    "  - Limits: none from v1.447 (to v1.446 the sixth RESULTS.md bullet, the billed cost), ": "v1.296, v1.299",
    "  - Results at a glance: a seventh bullet, ": "v1.166, v1.303",
    "  - Tests: `tests/test_evidence_response_bank_results.py` ": "v1.296",
    "- Delegation on the LLM Routing Response Bank (v1.316, row E21d): ": "v1.258, v1.316, v1.317, v1.323, v1.324",
    "- Size budget (v1.334, row DOC19): ": "v1.334 to v1.373",
    "  - 12.8 shrinks with each trim (v1.344, row DOC20): ": "v1.344 to v1.372, v1.386, v1.388, v1.389",
    "- Time limit and retries (v1.152, ": ("v1.152, v1.168, v1.170, v1.215, v1.217, v1.218, v1.225, v1.226, v1.268, "
                                           "v1.299, v1.301, v1.302, v1.317, v1.321, v1.374, v1.395, v1.398, "
                                           "v1.399, v1.401, v1.407, v1.442, v1.846"),  # v1.846 (row CI25)
    # twenty-six from v1.832, twenty-seven from v1.861 (row E29c), twenty-eight from v1.868 (row E30c), twenty-nine from
    # v1.915 (row ENSEMBLE3b), thirty from v1.921 (row ENSEMBLE4b)
    "Purpose: a reader can see the thirty results files of the `Compare` step below ":
        "v1.55, v1.65, v1.80, v1.84, v1.168, v1.200, v1.299",
    "- The workflow `.github/workflows/evidence.yml`, `name: evidence`, ":
        "v1.54, v1.55, v1.65, v1.80, v1.84, v1.168, v1.200, v1.299",
    "- Runner (v1.49): ": "v1.48, v1.49",
    "- No cache between runs (v1.251, row CI9): ": "v1.225, v1.226, v1.268, v1.301, v1.302, v1.317, v1.321",
    "- Token permissions (v1.137): ": "v1.138, v1.139",
    "- Python versions (v1.118): ": "v1.117, v1.118, v1.119",
    "- Steps, in this order: ": "v1.48, v1.54, v1.55, v1.64, v1.65, v1.80, v1.84, v1.168, v1.200, v1.299",
    # review iter-251 must-fix 1; `- RouterBench stays out: ` until v1.832 (row E28d), whose bullet says it is rerun
    "- RouterBench is rerun (v1.832, row E28d; ": "v1.55, v1.65, v1.80, v1.168, v1.200, v1.299",
    "- LiveCodeBench is rerun (v1.65) ": "v1.65",
    "- LLMRouterBench is rerun (v1.168, row E16d): ": "v1.152, v1.167, v1.168, v1.169, v1.170",
    "- LLMRouterBench delegation is rerun (v1.200, row E17d): ": (
        "v1.168, v1.170, v1.200, v1.214, v1.215, v1.217, v1.225, v1.268, v1.299, v1.301, v1.302, v1.317, v1.321"),
    "- LLM Routing Response Bank is rerun (v1.298, row E20f; the lines v1.299): ":
        "v1.297, v1.299, v1.301, v1.302, v1.317, v1.321",
    "- Response-bank delegation is rerun (v1.316, row E21d; the 13.14 Workflow bullet): ": "v1.218, v1.316, v1.321",
    "- One run of a repeated line (v1.215, row CI8): ":
        "v1.200, v1.217, v1.225, v1.268, v1.299, v1.301, v1.302, v1.317, v1.321",  # review iter-251 must-fix 2
    "- README: the evidence section's opening paragraph (12.8) ":
        "v1.47, v1.48, v1.55, v1.65, v1.80, v1.84, v1.168, v1.200, v1.298, v1.299",
    "- Tests, in `tests/test_evidence_workflow.py` (standard library only, so they run in CI): ":
        "v1.84, v1.85, v1.152, v1.168, v1.200, v1.215, v1.251, v1.278, v1.299",
}


def pointer_problems(text, changelog, pointers=POINTERS):
    """What breaks the history pointers of sections 12 and 13 of `text` against `changelog`."""
    _, _, lines, _ = measure(text)
    logged = set(CHANGELOG_LINE.findall(changelog))
    found, held = [], {}
    for number, _, line in lines:
        for listed in POINTER.findall(line):
            held.setdefault(number, []).append(listed)
            for item in listed.split(", "):
                parts = POINTER_ITEM.fullmatch(item)
                if parts is None:
                    found.append(f"line {number}: history pointer item `{item}` is no `vX.Y` or `vX.Y to vX.Z`")
                    continue
                low, high = parts.groups()
                if high is not None and tuple(map(int, high.split("."))) <= tuple(map(int, low.split("."))):
                    found.append(f"line {number}: history pointer range `{item}` does not rise")
                for version in parts.groups():
                    if version is not None and version not in logged:
                        found.append(f"line {number}: history pointer names v{version}, which has no CHANGELOG.md line")
    named = set()
    for opening, listed in pointers.items():
        at = [number for number, _, line in lines if line.startswith(opening)]
        if len(at) != 1:
            found.append(f"POINTERS names `{opening.strip()}`, which opens {len(at)} lines of sections 12 and 13, "
                         "not one")
            continue
        named.add(at[0])
        if held.get(at[0]) != [listed]:
            found.append(f"line {at[0]}, `{opening.strip()}`, holds the history pointers {held.get(at[0], [])}, "
                         f"not [{listed!r}]")
    for number in sorted(set(held) - named):
        found.append(f"line {number} holds a history pointer that POINTERS lacks")
    return found


def test_each_history_pointer_names_logged_versions_where_its_trim_put_it():
    assert pointer_problems(DESIGN.read_text(encoding="utf-8"), CHANGELOG.read_text(encoding="utf-8")) == []


def test_each_pointer_version_has_its_own_changelog_line():
    # By hand, without the parser: each version the trimmed sentences named opens a CHANGELOG.md line.
    changelog = CHANGELOG.read_text(encoding="utf-8")
    for version in ("1.124", "1.164", "1.166", "1.296", "1.303", "1.258", "1.315", "1.316", "1.322", "1.323",
                    "1.328", "1.181", "1.184", "1.191", "1.201", "1.17", "1.22", "1.28", "1.30", "1.48", "1.55",
                    "1.65", "1.80", "1.84", "1.32", "1.167", "1.168", "1.92", "1.336", "1.337", "1.200", "1.299",
                    "1.317", "1.324", "1.334", "1.335", "1.344", "1.345", "1.346", "1.347", "1.348", "1.350", "1.352",
                    "1.353", "1.355", "1.357", "1.358", "1.362", "1.365", "1.368", "1.370", "1.372", "1.373", "1.386",
                    "1.388", "1.389",  # 1.388: review iter-248 nit 2
                    # DOC26 (v1.391): every version the 12.13 time-limit bullet named through v1.390.
                    "1.152", "1.170", "1.214", "1.215", "1.217", "1.218", "1.225", "1.226", "1.251", "1.268",
                    "1.301", "1.302", "1.321", "1.374",
                    # DOC21c (v1.392): the versions the other changed lines of 12.13 named, not listed above.
                    "1.47", "1.49", "1.54", "1.64", "1.85", "1.117", "1.118", "1.119", "1.138", "1.139", "1.169",
                    "1.278", "1.297", "1.298",
                    # DOC34 (v1.421): the versions the eight 12.22 lines it trimmed name, not listed above.
                    "1.144", "1.146", "1.177", "1.179", "1.182", "1.185", "1.260", "1.305", "1.341"):
        assert f"\n- v{version} (" in changelog, version


def test_the_time_limit_bullet_is_under_the_line_cap_with_one_pointer():
    # DOC26 (v1.391): the 12.13 time-limit bullet, 17,019 bytes at v1.386, is at most LINE_CAP and out of
    # PENDING_LINES, with one history pointer, the one POINTERS gives it.
    opening = "- Time limit and retries (v1.152, "
    found = [(got, line) for _, got, line in measure(DESIGN.read_text(encoding="utf-8"))[2] if line.startswith(opening)]
    assert len(found) == 1
    got, line = found[0]
    assert got <= LINE_CAP and opening not in PENDING_LINES  # review iter-249 nit 3
    assert POINTER.findall(line) == [POINTERS[opening]]


TINY_LOG = "- v1.1 (2026-01-01): a\n- v1.2 (2026-01-02): b\n- v1.4 (2026-01-04): d\n"
TINY = ("# T\n## 12. S\n### 12.1 A\n- A (v1.1): a (history: CHANGELOG.md v1.1, v1.2)\n"
         "- B (v1.4): b (history: CHANGELOG.md v1.1 to v1.4)\n## 13. D\n### 13.1 E\ne\n## 14. N\n")
TINY_POINTERS = {"- A (v1.1): ": "v1.1, v1.2", "- B (v1.4): ": "v1.1 to v1.4"}


@pytest.mark.parametrize("old, new, pointers, message", [
    ("", "", TINY_POINTERS, None),
    ("\ne\n", "\n- T (v1.4): the form `(history: CHANGELOG.md vX.Y to vX.Z)`\n", TINY_POINTERS, None),
    ("v1.1, v1.2)", "v1.1, v1.3)", {**TINY_POINTERS, "- A (v1.1): ": "v1.1, v1.3"},
     "line 4: history pointer names v1.3, which has no CHANGELOG.md line"),
    ("v1.1 to v1.4)", "v1.1 to v1.5)", {**TINY_POINTERS, "- B (v1.4): ": "v1.1 to v1.5"},
     "line 5: history pointer names v1.5, which has no CHANGELOG.md line"),
    ("v1.1 to v1.4)", "v1.3 to v1.4)", {**TINY_POINTERS, "- B (v1.4): ": "v1.3 to v1.4"},
     "line 5: history pointer names v1.3, which has no CHANGELOG.md line"),
    ("v1.1, v1.2)", "v1.1 and v1.2)", {**TINY_POINTERS, "- A (v1.1): ": "v1.1 and v1.2"},
     "line 4: history pointer item `v1.1 and v1.2` is no `vX.Y` or `vX.Y to vX.Z`"),
    ("v1.1, v1.2)", "v1.1)", TINY_POINTERS,
     "line 4, `- A (v1.1):`, holds the history pointers ['v1.1'], not ['v1.1, v1.2']"),
    (" (history: CHANGELOG.md v1.1, v1.2)", "", TINY_POINTERS,
     "line 4, `- A (v1.1):`, holds the history pointers [], not ['v1.1, v1.2']"),
    ("\ne\n", "\n- C (v1.2): c (history: CHANGELOG.md v1.2)\n", TINY_POINTERS,
     "line 8 holds a history pointer that POINTERS lacks"),
    ("v1.1 to v1.4)", "v1.4 to v1.1)", {**TINY_POINTERS, "- B (v1.4): ": "v1.4 to v1.1"},
     "line 5: history pointer range `v1.4 to v1.1` does not rise"),
    ("\ne\n", "\n- A (v1.1): again\n", TINY_POINTERS,
     ("POINTERS names `- A (v1.1):`, which opens 2 lines of sections 12 and 13, not one",
      "line 4 holds a history pointer that POINTERS lacks")),
    ("", "", {**TINY_POINTERS, "- Z (v1.9): ": "v1.9"},
     "POINTERS names `- Z (v1.9):`, which opens 0 lines of sections 12 and 13, not one"),
])
def test_a_broken_history_pointer_is_named(old, new, pointers, message):
    text = TINY.replace(old, new, 1) if old else TINY
    assert old == "" or TINY.count(old) == 1
    expected = [] if message is None else list(message) if isinstance(message, tuple) else [message]
    assert pointer_problems(text, TINY_LOG, pointers) == expected


# --- research notes out of 12.8 (DESIGN 12 v1.390, row DOC21o) ------------------------------------

# The opening of each line of the research-note bullets, the first with its README sub-bullet, in
# their order in 12.22.
RESEARCH_NOTES = (
    "- Where routing pays (v1.124): ",
    "  - README.md and research/README.md (v1.124, v1.166, v1.303): ",
    "- When no model clears (v1.144; six datasets from v1.341, row R32, seven from v1.459, row R44): ",
    "- Per-task ceiling on RouterBench (v1.146): ",
    "- Seed by seed on LLMRouterBench (v1.177): ",
    "- Fallback on a failed check, on LLMRouterBench (v1.181): ",
    "- Below-bar fallback, on LLMRouterBench (v1.191): ",
    "- A price error, on LLMRouterBench (v1.403, row R35): ",
    "- The registry's own pair, on superlinked/train-a-router-reasoning (v1.430, row R40): ",
    "  - Training split (v1.467, row R41): ",
    "- Longtail-SWE runs 0, 1 and 2 (v1.490, row E26h): ",  # v1.490
    "- Longtail-SWE's other configs at their vendors' list prices (v1.497, row R53): ",  # v1.497
)
# v1.461 (row DOC38c): the four 12.22 lines that specify delegation research notes are 13.16, in this order.
DELEGATION_NOTES = (
    "- Where delegation pays at a glance (v1.258, row DOC15): ",
    "- The 13.2 re-read rule against measured tokens (v1.402, row R37): ",
    "- The re-read share and the brief's output, on AutoBench, LLMRouterBench, the response bank and tau2-bench (v1.413, row R38): ",
    "- A price error in a delegation decision, on AutoBench (v1.424, row R39): ",
)
# v1.466 (row R42): the bullets of later delegation research notes follow the four, in the order they land.
LATER_DELEGATION_NOTES = (
    "- The registry's own pair as delegation evidence, on superlinked/train-a-router-reasoning (v1.466, row R42): ",
    "- Longtail-SWE as delegation evidence, on nebius/Longtail-SWE-trajectories (v1.495, row R50): ",
    "- Longtail-SWE per call, under a stated split of each run's totals (v1.496, row R50b): ",
)
# The eight lines of v1.124 to v1.191 that DOC34 (v1.421) trimmed, seven in 12.22 and one in 13.16 from v1.461.
DOC34_LINES = RESEARCH_NOTES[:7] + DELEGATION_NOTES[:1]


def subsection_body(text, number):
    """The lines of `### number` after its heading line, through the line before the next heading."""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith(f"### {number} ")]
    assert len(starts) == 1, number
    upto = next((j for j in range(starts[0] + 1, len(lines)) if HEADING.match(lines[j])), len(lines))
    return lines[starts[0] + 1:upto]


def notes_body(text):
    """The lines of 12.22 and 13.16 after their headings: the research-note lines (v1.461, row DOC38c)."""
    return subsection_body(text, "12.22") + subsection_body(text, "13.16")


def test_the_research_notes_are_12_22_and_12_8_holds_none():
    text = DESIGN.read_text(encoding="utf-8")
    body = subsection_body(text, "12.22")
    assert body[0].startswith("Purpose: the research-note bullets 12.8 held through v1.389, in the same order "
                              "(12 v1.390): ")
    assert body[0].endswith(" A reference to one of them as 12.8, `12.8 vX.Y` or `12.8` alone, in this file, a "
                            "test or a research note, names its bullet here or, for the four, in 13.16.")
    # review iter-248 nit 1; v1.465 (row DOC43, review iter-325 nit 2): `for the four`
    assert len(body) == len(RESEARCH_NOTES) + 2 and body[-1] == ""
    for line, opening in zip(body[1:-1], RESEARCH_NOTES):
        assert line.startswith(opening), (line[:60], opening)
    twelve_eight = subsection_body(text, "12.8")
    assert [line[:60] for line in twelve_eight if line.startswith(RESEARCH_NOTES)] == []
    # v1.829 (row DOC69c): the glance bullet is 12.35's
    glance = [line for line in subsection_body(text, "12.35") if line.startswith("- Results at a glance (v1.23): ")]
    assert len(glance) == 1
    assert ("then (v1.124) a blank line and the one paragraph of the where-routing-pays bullet of 12.22, then "
            "(v1.258) a blank line and the one paragraph of the where-delegation-pays-at-a-glance bullet of 13.16, "
            "then (v1.396) a blank line and the 13.15 README paragraph, and by nothing else.") in glance[0]
    assert "12.8" not in PENDING and dict(measure(text)[1])["12.8"] <= CAPS["README evidence"]


def test_the_delegation_notes_are_13_16_and_12_22_holds_none():
    # v1.461 (row DOC38c)
    text = DESIGN.read_text(encoding="utf-8")
    assert text.count("\n### 13.16 Research notes on delegation (`research/`, out of 12.22 v1.461)\n") == 1
    body = subsection_body(text, "13.16")
    assert body[0].startswith("Purpose: the four 12.22 lines that specify delegation research notes, or the README "
                              "paragraph that links two of them, word for word and in the same order (13 v1.461, "
                              "row DOC38c): ")
    assert body[0].endswith(" A reference to one of them as 12.8 or 12.22, with or without a version, in this file, "
                            "a test, a script or a research note, names its bullet here.")
    assert (" From v1.466 (row R42) the bullets of later delegation research notes follow the four, in the order "
            "they land. ") in body[0]
    assert len(body) == len(DELEGATION_NOTES) + len(LATER_DELEGATION_NOTES) + 2 and body[-1] == ""
    for line, opening in zip(body[1:-1], DELEGATION_NOTES + LATER_DELEGATION_NOTES):
        assert line.startswith(opening), (line[:60], opening)
    assert [line[:60] for line in subsection_body(text, "12.22") if line.startswith(DELEGATION_NOTES)] == []
    assert (" From v1.461 (row DOC38c) the four that specify delegation notes, or the README paragraph that links "
            "two, are 13.16. ") in subsection_body(text, "12.22")[0]
    # 13.16 follows 13.15, the last subsection of 13 before it, and closes section 13
    assert text.index("\n### 13.15 ") < text.index("\n### 13.16 ") < text.index("\n## 14. ")
    assert CLASS["13.16"] == CLASS["12.22"] == "research notes"
    sizes = dict(measure(text)[1])
    assert sizes["13.16"] <= CAPS["research notes"] and sizes["12.22"] <= CAPS["research notes"]


def test_the_references_to_the_13_16_lines_name_13_16():
    """v1.465 (row DOC43, review iter-325 nits 1 and 2): DESIGN, the research scripts and notes refer to the four
    13.16 lines as 13.16, never as the 12.8 or 12.22 they were before v1.390 or v1.461; the redirects of the 12.22
    and 13.16 Purpose lines stay for references elsewhere."""
    stale = re.compile(r"(?:12\.8|12\.22) v1\.(?:258|402|413|424)\b")
    research = ROOT / "research"
    for path in [DESIGN, *sorted(research.glob("*.py")), *sorted(research.glob("*.md"))]:
        assert not stale.search(path.read_text(encoding="utf-8")), path.name
    pointers = {"reread_sensitivity.py": "(DESIGN 13.16 v1.413, row R38)",
                "delegation_price_sensitivity.py": "(DESIGN 13.16 v1.424, row R39)",
                "ledger_cost_model.py": "(DESIGN 13.16 v1.402)"}
    for name, pointer in pointers.items():
        docstring = (research / name).read_text(encoding="utf-8").split('"""', 2)[1]
        assert pointer in docstring and "DESIGN 12.22" not in docstring, name
    note = (research / "delegation-price-sensitivity.md").read_text(encoding="utf-8")
    assert "([DESIGN.md](../DESIGN.md) 13.16)" in note and "([DESIGN.md](../DESIGN.md) 12.22)" not in note
    text = DESIGN.read_text(encoding="utf-8")
    v1328 = [line for line in subsection_body(text, "13.8")
             if line.startswith("- v1.328, per-item delegation paths on the response bank (row R29): ")]
    assert len(v1328) == 1 and "the Where delegation pays at a glance paragraph (13.16 v1.258) " in v1328[0]


def test_the_12_opening_gives_the_research_notes_cap_and_the_12_total():
    opening = DESIGN.read_text(encoding="utf-8").split("\n## 12. ", 1)[1].split("\n### ", 1)[0].splitlines()
    caps = [line for line in opening if line.startswith("- Caps, each a ceiling ")]
    assert len(caps) == 1
    assert "; the research notes 12.22 (v1.390, row DOC21o) and 13.16 (v1.461, row DOC38c), 40,000 each;" in caps[0]
    assert ("; and the totals `## 12.` 581,000 and `## 13.` 300,000 (v1.456, row DOC37, v1.461, row DOC38c, v1.468, "
            "row E25a, v1.478, row E26a, v1.481, row E26c, v1.498, row E27a, v1.523, row STRAT3f, v1.528, row "
            "STRAT3h, v1.541, row ESC3c, v1.553, row ESC3m, v1.558, row DOC47, v1.575, row VAR1b, v1.683, row DOC51, v1.827, "
            "row DOC69a, v1.828, row DOC69b, v1.829, row DOC69c, v1.865, row DOC75, and v1.903, row DOC49), "
            in caps[0])
    assert (CAPS["research notes"], SECTION_CAPS["12"], SECTION_CAPS["13"]) == (40_000, 581_000, 300_000)
    moved = [line for line in opening if line.startswith("- Research notes out of 12.8 (v1.390, row DOC21o): ")]
    assert len(moved) == 1
    for words in ("are 12.22, a research-notes spec with a cap of 40,000 bytes, in the same order",
                  # review iter-325 should-fix 1 (v1.461)
                  "in the same order (the at-a-glance one 13.16 from v1.461, row DOC38c), since",
                  "The `## 12.` total was 300,000 bytes from v1.390 to v1.455: the 260,000 of v1.386 counted these "
                  "bullets inside the "
                  "50,000 of 12.8, and they now have a cap of their own, 40,000"):
        assert words in moved[0], words


# --- the section totals (DESIGN 12 v1.456, row DOC37) ---------------------------------------------

CAPS_OPENING = ("- Caps, each a ceiling that stops a subsection from growing back, while the keep rules below "
                "set its size: ")
# The opening of each class's clause in the Caps bullet, whose clauses are joined by `; `.
CAPS_CLAUSES = {
    "contract": "the contract, ",
    "converter": "a converter spec, ",
    "routing results": "a routing results spec, ",
    "delegation results": "a delegation results spec, ",
    "README evidence": "the README evidence spec ",
    "research notes": "the research notes ",
    "workflow": "the workflow ",
    "limits and test status": "the limits and test status ",
    "delegation evaluator": "the delegation evaluator ",
}
NAMED = re.compile(r"(?<![\d.])(1[23])\.(\d+)(?: to \1\.(\d+))?(?!\d)")
# An amount ends before a digit or a comma and a digit, so `50,000, with` gives 50,000.
AMOUNT = re.compile(r"(?<![\d.,])\d{1,3}(?:,\d{3})+(?!,?\d)")
TOTAL = re.compile(r"`## (1[23])\.` (\d{1,3}(?:,\d{3})+)")


def by_number(number):
    return tuple(int(part) for part in number.split("."))


def caps_bullet(text):
    """The one Caps bullet of the DESIGN 12 opening in `text`."""
    opening = text.split("\n## 12. ", 1)[1].split("\n### ", 1)[0].splitlines()
    caps = [line for line in opening if line.startswith(CAPS_OPENING)]
    assert len(caps) == 1
    return caps[0]


def caps_bullet_problems(bullet, groups=GROUPS, caps=CAPS, section_caps=SECTION_CAPS):
    """Every way the Caps bullet disagrees with `groups`, `caps` and `section_caps`, as messages: each class
    has one clause, which names exactly the subsections of its class (`12.1 to 12.5` names five) and gives
    its cap as its first amount, and the bullet gives each section total once, as `## N.` and the amount."""
    if not bullet.startswith(CAPS_OPENING):
        return ["the Caps bullet does not open with its opening"]
    parts = bullet[len(CAPS_OPENING):].split("; ")
    found = []
    for kind, opening in CAPS_CLAUSES.items():
        clauses = [part for part in parts if part.startswith(opening)]
        if len(clauses) != 1:
            found.append(f"the Caps bullet has {len(clauses)} clauses opening `{opening.strip()}`, not one")
            continue
        named = set()
        for section, first, last in NAMED.findall(clauses[0]):
            named.update(f"{section}.{n}" for n in range(int(first), int(last or first) + 1))
        missing = sorted(set(groups[kind]) - named, key=by_number)
        extra = sorted(named - set(groups[kind]), key=by_number)
        if missing:
            found.append(f"the {kind} clause lacks {', '.join(missing)}")
        if extra:
            found.append(f"the {kind} clause names {', '.join(extra)}, not of its class")
        amounts = AMOUNT.findall(clauses[0])
        if not amounts or number_of(amounts[0]) != caps[kind]:
            found.append(f"the {kind} clause gives {amounts[0] if amounts else 'no amount'}, not its cap "
                         f"{caps[kind]:,}")
    # Review iter-319 nit 3: the line cap's clause too, which no class clause holds.
    if [part for part in parts if part.startswith("any line of 12 or 13 ")] != [f"any line of 12 or 13 {LINE_CAP:,}"]:
        found.append(f"the Caps bullet does not give the line cap once as `any line of 12 or 13 {LINE_CAP:,}`")
    for section in SECTIONS:
        given = [amount for number, amount in TOTAL.findall(bullet) if number == section]
        if len(given) != 1:
            found.append(f"the Caps bullet gives `## {section}.` {len(given)} times, not once")
        elif number_of(given[0]) != section_caps[section]:
            found.append(f"the Caps bullet gives `## {section}.` {given[0]}, not {section_caps[section]:,}")
    return found


def test_the_caps_bullet_names_each_subsection_in_its_class_and_the_totals():
    assert set(CAPS_CLAUSES) == set(GROUPS)
    assert caps_bullet_problems(caps_bullet(DESIGN.read_text(encoding="utf-8"))) == []


@pytest.mark.parametrize("old, new, message", [
    (", the registry-pair converter 12.23 (v1.431)", "", ["the converter clause lacks 12.23"]),
    (" and the ledger hand-off converter 13.15 (v1.394)", "", ["the converter clause lacks 13.15"]),
    ("12.21, the registry-pair results 12.24 (v1.433), the Longtail-SWE results 12.26 (v1.481), the AutoBench slice "
     "results 12.27 (v1.523), the LiveCodeBench slice results 12.28 (v1.528), the tau2-bench cascade results 12.29 "
     "(v1.541), the LiveCodeBench cascade results 12.30 (v1.553), the LiveCodeBench variant results 12.32 (v1.575), "
     "the RouterBench rate-limit results 12.33 (v1.827) and the RouterBench outage results 12.36 (v1.865)",
     "12.21, 12.24, 12.25, 12.26, 12.27, 12.28, 12.29, 12.30, 12.32, 12.33 and 12.36",
     ["the routing results clause names 12.25, not of its class"]),
    ("the contract, 12.1 to 12.5,", "the contract, 12.1 to 12.4,",
     ["the contract clause lacks 12.5"]),
    ("16,000 bytes each", "15,000 bytes each", ["the contract clause gives 15,000, not its cap 16,000"]),
    ("; the workflow 12.13, the token permissions and Python versions of both workflows 12.31 (v1.558, row DOC47) "
     "and the repeated-line rule 12.34 (v1.828, row DOC69b), 25,000 each", "",
     ["the Caps bullet has 0 clauses opening `the workflow`, not one"]),
    ("`## 12.` 581,000", "`## 12.` 565,000", ["the Caps bullet gives `## 12.` 565,000, not 581,000"]),
    # v1.829 (row DOC69c)
    (" and the Results at a glance rule 12.35 (v1.829, row DOC69c)", "", ["the README evidence clause lacks 12.35"]),
    ("12.35 (v1.829, row DOC69c), 50,000 each", "12.35 (v1.829, row DOC69c), 40,000 each",
     ["the README evidence clause gives 40,000, not its cap 50,000"]),
    # v1.558 (row DOC47)
    (", the token permissions and Python versions of both workflows 12.31 (v1.558, row DOC47)", "",
     ["the workflow clause lacks 12.31"]),
    # v1.828 (row DOC69b)
    (" and the repeated-line rule 12.34 (v1.828, row DOC69b)", "", ["the workflow clause lacks 12.34"]),
    ("12.34 (v1.828, row DOC69b), 25,000 each", "12.34 (v1.828, row DOC69b), 22,000 each",
     ["the workflow clause gives 22,000, not its cap 25,000"]),
    # v1.478 (row E26a)
    (", the Longtail-SWE converter 12.25 (v1.478)", "", ["the converter clause lacks 12.25"]),
    # v1.481 (row E26c)
    (", the Longtail-SWE results 12.26 (v1.481)", "", ["the routing results clause lacks 12.26"]),
    # v1.523 (row STRAT3f)
    (", the AutoBench slice results 12.27 (v1.523)", "", ["the routing results clause lacks 12.27"]),
    # v1.528 (row STRAT3h)
    (", the LiveCodeBench slice results 12.28 (v1.528)", "", ["the routing results clause lacks 12.28"]),
    # v1.541 (row ESC3c)
    (", the tau2-bench cascade results 12.29 (v1.541)", "", ["the routing results clause lacks 12.29"]),
    # v1.553 (row ESC3m)
    (", the LiveCodeBench cascade results 12.30 (v1.553)", "", ["the routing results clause lacks 12.30"]),
    # v1.575 (row VAR1b)
    (", the LiveCodeBench variant results 12.32 (v1.575)", "", ["the routing results clause lacks 12.32"]),
    # v1.827 (row DOC69a)
    (", the RouterBench rate-limit results 12.33 (v1.827)", "", ["the routing results clause lacks 12.33"]),
    # v1.865 (row DOC75)
    (" and the RouterBench outage results 12.36 (v1.865)", "", ["the routing results clause lacks 12.36"]),
    ("`## 13.` 300,000", "`## 13.` 284,000", ["the Caps bullet gives `## 13.` 284,000, not 300,000"]),
    (" and `## 13.` 300,000", "", ["the Caps bullet gives `## 13.` 0 times, not once"]),
    # v1.683 (row DOC51)
    (", the notes on the cost of each path 13.19 (v1.683, row DOC51)", "", ["the contract clause lacks 13.19"]),
    # v1.903 (row DOC49)
    (" and the evaluator's reasons, readings and history 12.37 (v1.903, row DOC49)", "",
     ["the contract clause lacks 12.37"]),
    # v1.468 (row E25a)
    (", the registry-pair delegation results 13.17 (v1.468)", "", ["the delegation results clause lacks 13.17"]),
    # v1.498 (row E27a)
    (" and the Longtail-SWE delegation results 13.18 (v1.498)", "", ["the delegation results clause lacks 13.18"]),
    # v1.461 (row DOC38c)
    (" and 13.16 (v1.461, row DOC38c)", "", ["the research notes clause lacks 13.16"]),
    ("; any line of 12 or 13 6,000", "",
     ["the Caps bullet does not give the line cap once as `any line of 12 or 13 6,000`"]),
    ("any line of 12 or 13 6,000", "any line of 12 or 13 8,000",
     ["the Caps bullet does not give the line cap once as `any line of 12 or 13 6,000`"]),
])
def test_a_broken_caps_bullet_is_named(old, new, message):
    bullet = caps_bullet(DESIGN.read_text(encoding="utf-8"))
    assert bullet.count(old) == 1, old
    assert caps_bullet_problems(bullet.replace(old, new, 1)) == message


def test_each_total_is_its_base_raised_by_the_cap_of_each_subsection_added_after_it():
    raised, added = {}, []
    for section, (base, _, last) in TOTAL_BASES.items():
        later = [number for number in CLASS if number.split(".")[0] == section and by_number(number)[1] > last]
        added += later
        raised[section] = base + sum(CAPS[CLASS[number]] for number in later)
    assert sorted(added, key=by_number) == ["12.23", "12.24", "12.25", "12.26", "12.27", "12.28", "12.29", "12.30", "12.31",
                                                "12.32", "12.33", "12.34", "12.35", "12.36", "12.37", "13.15", "13.16",
                                                "13.17",
                                                "13.18", "13.19"]
    assert raised == SECTION_CAPS == {"12": 581_000, "13": 300_000}


def test_the_projected_totals_fit_the_totals_the_caps_bullet_states():
    # v1.456 (row DOC37): before it, the 12.23, 12.24 and 13.15 growth left the projected totals over the
    # stated 300,000 and 185,000, which only the last trim would have found.
    text = DESIGN.read_text(encoding="utf-8")
    stated = {number: number_of(amount) for number, amount in TOTAL.findall(caps_bullet(text))}
    assert PENDING and stated == SECTION_CAPS
    sections, subsections, _, _ = measure(text)
    totals = projected(sections, subsections)
    assert {number: (totals[number], stated[number]) for number in SECTIONS if totals[number] > stated[number]} == {}


def test_the_section_totals_bullet_gives_each_base_and_each_raise():
    opening = DESIGN.read_text(encoding="utf-8").split("\n## 12. ", 1)[1].split("\n### ", 1)[0].splitlines()
    bullets = [line for line in opening if line.startswith("- Section totals (v1.456, row DOC37): ")]
    assert len(bullets) == 1
    (base12, set12, last12), (base13, set13, last13) = TOTAL_BASES["12"], TOTAL_BASES["13"]
    for words in (f"`## 12.` the {base12:,} of {set12}, which counts 12.1 to 12.{last12}, plus 15,000 for each of "
                  f"12.23 (v1.431), 12.24 (v1.433), 12.25 (v1.478), 12.26 (v1.481), 12.27 (v1.523), 12.28 (v1.528), "
                  f"12.29 (v1.541), 12.30 (v1.553), 12.32 (v1.575), 12.33 (v1.827) and 12.36 (v1.865), "
                  f"{CAPS['workflow']:,} for "
                  f"each of 12.31 (v1.558) and 12.34 (v1.828), {CAPS['README evidence']:,} for 12.35 (v1.829) "
                  f"and {CAPS['contract']:,} for 12.37 (v1.903), so {SECTION_CAPS['12']:,}",
                  f"`## 13.` the {base13:,} of {set13}, which counts 13.1 to 13.{last13}, plus 15,000 for 13.15 "
                  f"(v1.394), 40,000 for 13.16 (v1.461), 22,000 for each of 13.17 (v1.468) and 13.18 (v1.498) and "
                  f"{CAPS['contract']:,} for 13.19 (v1.683), "
                  f"so {SECTION_CAPS['13']:,}",
                  "once `PENDING` is empty and, until then, the section with each `PENDING` subsection cut to "
                  "exactly its cap and the rest as measured"):
        assert words in bullets[0], words
    assert (CAPS["converter"], CAPS["routing results"], CAPS["workflow"], CAPS["contract"]) == (15_000, 15_000, 25_000,
                                                                                       16_000)


def test_the_12_8_size_budget_clause_holds_no_history():
    # v1.390: the 0b3e142 sizes, the DOC19a to DOC19k plan and the ceilings' history are in CHANGELOG.md,
    # behind the clause's two pointers (POINTERS).
    body = subsection_body(DESIGN.read_text(encoding="utf-8"), "12.8")
    start = [i for i, line in enumerate(body) if line.startswith("- Size budget (v1.334, row DOC19): ")]
    assert len(start) == 1
    clause = body[start[0]:]
    # Ten lines to v1.443; v1.444 (row DOC28a) adds the room bullet, and v1.473 (row DOC44a) the plan bullet.
    assert clause[-1] == "" and all(line.startswith("  - ") for line in clause[1:-1]) and len(clause) == 12
    for words in ("0b3e142", "DOC19a to DOC19k", "from review", "This clause changes no README text",
                  "for 10 names", "v1.346 and v1.347"):
        assert not [line[:60] for line in clause if words in line], words


def test_the_12_22_lines_of_v1_124_to_v1_191_hold_no_scope_or_restated_history():
    # DOC34 (v1.421): what the trim dropped stays out, and each of the eight lines keeps one pointer.
    body = notes_body(DESIGN.read_text(encoding="utf-8"))
    trimmed = [line for line in body if line.startswith(DOC34_LINES)]
    assert len(trimmed) == 8
    for words in ("No change under", "no transcript changes", "the bound the router uses", "hash split varies",
                  "review iter-", "the mean over seeds of each seed's pooled success", "two middle gaps",
                  "the cost ratios rest", "no committed row measures", "confidence cascade",
                  "So the 5.3 route is always", "as on the pooled line", "every attempt's recorded cost spent",
                  "and from v1.341", "`, from v1.341 `", "no committed file holds a seed's value",
                  "five of v1.124", "seven in all", "round(success * half)",
                  "as does a `cost_blind` `better` row"):  # the last four: review iter-282 nit 2
        assert not [line[:60] for line in trimmed if words in line], words
    for line in trimmed:
        assert len(POINTER.findall(line)) == 1, line[:60]


# DOC34b (v1.422): each phrase a 12.22 line uses for a rule another line states, with the opening of
# the line that states it and the words that state it, which that line alone holds among the eight.
BORROWED = (
    ("its prose numbers obey the per-task ceiling bullet's rule", "- Per-task ceiling on RouterBench (v1.146): ",
     "every number of its prose outside the block, a link target and a code span is in that output or is a "
     "DESIGN section number"),
    ("compared as in the seed by seed bullet", "- Seed by seed on LLMRouterBench (v1.177): ",
     "compared byte for byte with the script's lines on the matrix that the 12.19 session fixture "
     "`llmrouterbench_pinned` writes when the pinned file is cached, skipped otherwise"),
    # v1.460 (row DOC38b, review iter-321 nit 3): the exit list names the best single model's error
    ("on what stops the seed by seed script", "- Seed by seed on LLMRouterBench (v1.177): ",
     "Exit 0, or 2 with one `error: ` line on a missing or unreadable file, a row `load_outcomes` refuses, a "
     "missing key, a best single model that differs between bars or flavors or a row that differs from the "
     "committed one."),
    ("`max_fallbacks` M as there", "- Fallback on a failed check, on LLMRouterBench (v1.181): ",
     "`max_fallbacks` of 0, 2 and M, the number of pool models minus one, M giving the whole list that 5.3 sorts"),
    ("pass that bullet's checks against the committed rows", "- Fallback on a failed check, on LLMRouterBench (v1.181): ",
     "It stops unless, at both bars and in each flavor, `max_fallbacks` 0's success and cost are the committed "
     "summary's `routed` row and each task's are the committed `per_task` `routed` row, and the oracle's (12.3) "
     "the committed `oracle` row, each within a relative 1e-12."),
    # v1.457 (row DOC38a)
    ("The best single model is the where-routing-pays bullet's", "- Where routing pays (v1.124): ",
     "the best single model of 12.7 (highest held-out success, then lower cost, then ID; a file where it differs "
     "between bars or flavors is an error)"),
)


def test_the_12_22_lines_that_borrow_a_rule_find_it_in_the_line_they_name():
    body = notes_body(DESIGN.read_text(encoding="utf-8"))
    trimmed = [line for line in body if line.startswith(DOC34_LINES)]
    assert len(trimmed) == 8
    for phrase, lender, rule in BORROWED:
        borrowers = [line[:40] for line in trimmed if phrase in line]
        assert borrowers and all(not b.startswith(lender[:40]) for b in borrowers), phrase
        # v1.457: by the whole opening, since the where-routing-pays one is shorter than 40 characters
        holders = [line for line in trimmed if rule in line]
        assert len(holders) == 1 and holders[0].startswith(lender), rule[:60]
    # the words v1.422 dropped: explanations, a restated 12.3 seed value, and the rules now borrowed
    for words in ("its script `research/", "so a file added later moves the range", "the note's main claim",
                  "a code span holds a model ID", "instead of being skipped", "so the README test runs in CI",
                  "The second finding names", "checked reader", "with the whole list", "whole-list route",
                  "and so is the attempts per held-out item", "correct held-out items over held-out items"):
        assert not [line[:60] for line in trimmed if words in line], words


# --- room in 12.22 again (v1.457, row DOC38a) ------------------------------------------------------

# Each clause v1.457 dropped from 12.22, with the versions it named (each must keep its CHANGELOG.md line):
# explanations of why a rule holds, definitions another section owns, and what a later slice would do.
DOC38A_DROPPED = (
    ("a note the script does not read", ()),
    ("(the highest calibration bound)", ()),
    ("(size and sha256)", ()),
    ("(the restricted unpickler)", ()),
    ("so the matrix is the 12.6 default one", ()),
    ("from which the shortfall at that success is within the margin", ()),
    ("the one of the committed routing files (the v1.166 clauses", ("v1.166",)),
    ("(the `model:` row with the highest held-out success, then lower cost, then ID; a file where it differs", ()),
    ("(the same at every one, 12.3 v1.135)", ("v1.135",)),
    ("which the README's LLMRouterBench lines rest on", ()),
    ("since LLMRouterBench records every pool model on every item", ()),
    ("`split_items` halves of the matrix, then 12.3's registry and `Task`", ()),
    ("(every passing model when one passes, else every eligible measured one)", ()),
    ("which 5.3 does not do by default", ()),
    ("come from the passing list alone", ()),  # review iter-321 nit 1
    ("whose 5.2 `routing_cost` is 0.0", ()),
    ("so that decision is one it makes anyway", ()),
    ("since 13.2 prices both paths at the parent's and the primary's prices alone", ()),
    ("policies frozen before the final answers", ()),
)


def test_12_22_holds_none_of_the_clauses_v1_457_dropped():
    text = DESIGN.read_text(encoding="utf-8")
    body = "\n".join(notes_body(text))  # 13.16 too from v1.461 (row DOC38c)
    logged = set(CHANGELOG_LINE.findall(CHANGELOG.read_text(encoding="utf-8")))
    for words, versions in DOC38A_DROPPED:
        assert words not in body, words
        for version in versions:
            assert version[1:] in logged, version
    # what stays of the clauses it shortened
    for words in ("which 5.3 does only with the task's `fallback_below_bar` (4.2, v1.201) on.",
                  "The best single model is the where-routing-pays bullet's, read from the committed summary.",
                  "the release's own protocol (each question family in one split, which the script counts)"):
        assert body.count(words) == 1, words
    assert dict(measure(text)[1])["12.22"] <= CAPS["research notes"]


# --- room in 12.22, second part (v1.460, row DOC38b) ----------------------------------------------

# Each wording v1.460 replaced with a shorter one stating the same contract (none names a version).
DOC38B_DROPPED = (
    "(the `model:` summary row with the highest held-out success, then lower cost, then ID)",
    "one line with the file, its revision",
    "the matrix of the 12.19 commands",
    "the repository root that holds",
    "replaying a check as good as the record's score",
    "one line saying what a route and an attempt are",
    "whose first bullet says, as the check fallback note's does,",
    "(its success minus the 5.3 route's) over (the oracle's minus the 5.3 route's)",
    "A second test checks that on LLMRouterBench",
    "A fourth test checks that the registry pair",
    "in option order with a blank line between datasets",
    # review iter-324 must-fix 1: the script prints the cells' held-out items in all, and per task the cells
    "with their held-out items per task",
)


def test_12_22_holds_none_of_the_wordings_v1_460_replaced():
    text = DESIGN.read_text(encoding="utf-8")
    body = "\n".join(notes_body(text))  # 13.16 too from v1.461 (row DOC38c)
    for words in DOC38B_DROPPED:
        assert words not in body, words
    # what replaced them, each once
    for words in ("and runs `evaluate` (12.3) on `cost_blind` alone at the first bar",
                  "whose best single model is 12.7's.",
                  "the 12.18 converter's output that the 12.19 commands write",
                  "buys on public data, for a check as good as the record's score.",
                  "`## Facts` (its first bullet: every number is an upper bound, as in the check fallback note)",
                  "and tests check: (v1.126) on the first five files (v1.166) and the eighth (v1.458), that no routed",
                  "Per dataset, in option order, a blank line between, it prints",
                  "with their held-out items in all and their count by task for at most five tasks, else the count "
                  "of tasks with such a cell"):
        assert body.count(words) == 1, words
    assert dict(measure(text)[1])["12.22"] <= CAPS["research notes"]


# --- the rest of 12.13 (DESIGN 12 v1.392, row DOC21c) ---------------------------------------------

def test_12_13_states_its_contract_as_it_is_and_holds_no_growth_history():
    import test_evidence_workflow as workflow
    text = DESIGN.read_text(encoding="utf-8")
    body = subsection_body(text, "12.13")
    joined = "\n".join(body)
    rule = "\n".join(subsection_body(text, "12.34"))  # v1.828 (row DOC69b): the repeated-line bullet is 12.34's
    assert "12.13" not in PENDING and dict(measure(text)[1])["12.13"] <= CAPS["workflow"]
    # The counts are the ones the workflow and its tests hold now.
    compare = [line for line in workflow.workflow_text().splitlines() if "git diff --exit-code --" in line]
    # ledger v1.397, registry pair v1.443, its delegation v1.472, Longtail-SWE v1.489, AutoBench slices v1.525,
    # LiveCodeBench slices v1.530, tau2-bench cascades v1.544, LiveCodeBench cascades v1.559, tau2-bench cascades by
    # domain v1.561
    # v1.825 (row E28c): the RouterBench rate-limit file; v1.832 (row E28d): the RouterBench results file; v1.861 (row
    # E29c): the LLMRouterBench rate-limit file; v1.868 (row E30c): the RouterBench outage file; v1.915 (row
    # ENSEMBLE3b): the RouterBench panel file; v1.921 (row ENSEMBLE4b): the LLMRouterBench panel file
    assert len(compare) == 1 and compare[0].count(" evidence/") == 30
    assert body[0].startswith("Purpose: a reader can see the thirty results files of the `Compare` step below ")
    assert f"each of {len(workflow.MUTANTS)} broken workflows fails the check" in joined
    commands, run = workflow.expected_commands(workflow.readme()), workflow.regenerate_commands(workflow.readme())
    # v1.397 (row E23c): after the README commands it runs, the ledger RESULTS.md line, from v1.443
    # (row E24e) the registry-pair RESULTS.md block, from v1.472 (row E25c) its delegation one and from
    # v1.489 (row E26d) the Longtail-SWE one
    taken = workflow.results_md_commands()
    registry, delegation = workflow.registry_commands(), workflow.registry_delegation_commands()
    longtail = workflow.longtail_commands()
    assert taken == [workflow.ledger_command()] + registry + delegation + longtail and len(taken) == 13
    # the 13.17 block opens with the 12.23 converter line the registry-pair lines already ran
    kept = [workflow.ledger_command()] + registry + delegation[1:] + longtail
    # v1.525 (row STRAT3g): the 12.27 `## Slices` block, no `## Regenerate` block, all nine lines, and from v1.530
    # (row STRAT3i) the three of the 12.28 one, then from v1.544 (row ESC3e) the three of the 12.29 `## Cascades`
    # block with from v1.561 (row ESC3s) the one line of its `## Cascades by domain`, and from v1.559 (row ESC3i) the
    # three of the 12.30 one, run last
    slices = (workflow.slices_commands() + workflow.slices_commands(workflow.LCB_SLICES_NOTES)
              + workflow.cascade_commands() + workflow.domain_commands() + workflow.lcb_cascade_commands())
    # v1.825 (row E28c): the RouterBench rate-limit block's three lines between the Longtail-SWE ones and the slices;
    # from v1.832 (row E28d) less its converter line, which the `### RouterBench` block runs first
    block, limits = workflow.routerbench_limit_commands(), workflow.ROUTERBENCH_LIMIT_RUN
    # v1.861 (row E29c): the 12.7 block's three after them, less its converter line, the `### LLMRouterBench` one
    block_12_7, limits_12_7 = workflow.llmrouterbench_limit_commands(), workflow.LLMROUTERBENCH_LIMIT_RUN
    assert block_12_7[1:] == limits_12_7 and block_12_7[0] in commands
    # v1.868 (row E30c): the 12.36 block's two after those, less its converter line, the `### RouterBench` one
    block_12_36, outage = workflow.outage_commands(), workflow.OUTAGE_RUN
    assert block_12_36[1:] == outage and block_12_36[0] in commands
    # v1.915 (row ENSEMBLE3b): the 12.4 `## Panel bound` block's three after those, less its converter line, the
    # `### RouterBench` one
    block_12_4, panel = workflow.panel_commands(), workflow.PANEL_RUN
    assert block_12_4[1:] == panel and block_12_4[0] in commands
    # v1.921 (row ENSEMBLE4b): LLMRouterBench's 12.4 block's three after those, less its converter line, the
    # `### LLMRouterBench` one
    llm_block_12_4, llm_panel = workflow.llmrouterbench_panel_commands(), workflow.LLMROUTERBENCH_PANEL_RUN
    assert llm_block_12_4[1:] == llm_panel and llm_block_12_4[0] in commands
    tail = kept + limits + limits_12_7 + outage + panel + llm_panel + slices
    assert run[-len(tail):] == tail and block[1:] == limits
    assert not set(taken + limits + limits_12_7 + outage + panel + llm_panel + slices) & set(commands)
    assert block[0] in commands
    readme_run = len(run) - len(tail)
    assert f"so the README holds {len(commands)} rerun commands and `Regenerate` runs {readme_run} of them, " \
           f"of the {len(taken)} lines it takes from `## Regenerate` blocks, {len(kept)}, and of the {len(block)} of " \
           f"the 12.33 block, {len(limits)}, of the {len(block_12_7)} of the 12.7 block, {len(limits_12_7)}, of " \
           f"the {len(block_12_36)} of the 12.36 block, {len(outage)}, of the {len(block_12_4)} of the 12.4 " \
           f"block, {len(panel)}, and of the {len(llm_block_12_4)} of LLMRouterBench's 12.4 block, " \
           f"{len(llm_panel)}." in rule
    # Review iter-251 should-fix 2: the other counts, each from the list or file it counts.
    import test_ci_permissions as permissions
    import test_ci_pythons as pythons
    words = {6: "6", 10: "ten", 11: "eleven", 12: "12", 14: "14"}
    blocks = sum(workflow.BLOCKS.get(name, 1) for name in workflow.SUBSECTIONS)
    assert blocks == len(workflow.SUBSECTIONS) + 1  # two blocks in `### Delegation on tau2-bench`
    # v1.832 (row E28d): twelve blocks, though 12.34 counts its 12 hand-built lists in digits
    for shown in (f"a command in one of the {({**words, 12: 'twelve'})[blocks]} README regenerate blocks the workflow reruns",
                  f"names the {words[len(workflow.SUBSECTIONS)]} subsections whose commands it reruns",
                  f"then the {words[len(workflow.SUBSECTIONS)]} names in README heading order",
                  f"the README holds those {words[len(workflow.SUBSECTIONS)]} `### ` headings in that order",
                  f"each of {words[len(workflow.RUNNER_MUTANTS)]} broken pairs fails it"):
        assert shown in joined, shown
    assert f"check it on {words[len(workflow.RUN_ONCE_CASES)]} hand-built lists" in rule  # 12.34's from v1.828
    # v1.558 (row DOC47): the two bullets that bind `ci.yml` as much as the workflow are 12.31.
    shared = "\n".join(subsection_body(text, "12.31"))
    for shown in (f"each of {words[len(pythons.MUTANTS)]} broken variants of those four files fails the check",
                  f"each of {len(permissions.MUTANTS)} broken pairs fails with the one problem it names"):
        assert shown in shared and shown not in joined, shown
    # The steps bullet names every rerun subsection, in order, the response-bank delegation one too.
    steps = [line for line in body if line.startswith("- Steps, in this order: ")]
    assert len(steps) == 1
    at = [steps[0].index(f"`### {name}`") for name in workflow.SUBSECTIONS]
    assert at == sorted(at)
    # The history sentences the trim dropped (v1.391 text) are behind the pointers.
    for words in ("When v1.65 was written", "On one laptop", "Expected time", "Measured (v1.301", "(10 to v1.119)",
                  "(11 from v1.139)", "In run 42814244636", "In run 43008722362", "three to v1.54"):
        assert words not in joined and words not in shared, words
    heading = [line for line in text.splitlines() if line.startswith("### 12.13 ")]
    # v1.397 (row E23c): the heading names no entry a bullet of 12.13 opens with, and ends with the ledger
    # line; from v1.443 (row E24e) with the registry pair, from v1.472 (row E25c) with its delegation and
    # from v1.489 (row E26d) with Longtail-SWE
    assert len(heading) == 1 and heading[0].endswith(
        "; ledger hand-off v1.397; registry pair v1.443; registry-pair delegation v1.472; Longtail-SWE v1.489"
        "; AutoBench slices v1.525; LiveCodeBench slices v1.530; tau2-bench cascades v1.544"
        "; LiveCodeBench cascades v1.559; tau2-bench cascades by domain v1.561"
        "; RouterBench rate limits v1.825; RouterBench v1.832; LLMRouterBench rate limits v1.861"
        "; RouterBench outage v1.868; RouterBench panel bound v1.915; LLMRouterBench panel bound v1.921)")  # v1.559
    # (row ESC3i), v1.561 (ESC3s), v1.825 (E28c), v1.832 (E28d), v1.861 (E29c), v1.868 (E30c), v1.915 (ENSEMBLE3b),
    # v1.921 (ENSEMBLE4b)
    # v1.921 (row ENSEMBLE4b): the reasons and the sentence on what the suite checks, dropped for room, stay out
    for words in ("so the log shows the regenerated tables",
                  "so the run fails when a regenerated file differs by one byte from the committed one",
                  "The run itself is checked on GitHub, not by the suite", "an overstated limit costs little",
                  "so the regenerate commands still work for a reader"):
        assert words not in joined, words
    # v1.544 (row ESC3e): the reason and the aside two lines dropped stay out
    for words in ("which GitHub moves to Ubuntu 26.04", "so leaving it out changes only the log",
                  "which a reflow keeps", "the same manifest lists 3.15.2", "would go unseen until a run missed"):
        assert words not in joined and words not in shared, words
    # v1.530 (row STRAT3i): the asides and growth history four lines dropped stay out
    for words in ("(so a failing command stops the step)", "(one per rerun subsection and two in",
                  "from v1.299 12.20", "the registry pair v1.443, its delegation v1.472",
                  "after the registry-pair lines, `Regenerate`", "reads the matrix those lines write"):
        assert words not in joined, words
    # v1.443: the restatements the three `is rerun` lines dropped stay out
    for words in ("directly after `pooled.json`", "names it next to last", "after the four `### LLMRouterBench` lines",
                  "`SUBSECTIONS` holds it after"):
        assert words not in joined, words
    for words in ("pinned runner v1.49", "Python versions v1.118", "token permissions v1.137", "time limit v1.152",
                  "one run of a repeated line v1.215", "no cache between runs v1.251"):
        assert words not in heading[0], words
    assert "restated" not in heading[0] and "(history: " not in heading[0]


# --- the token permissions and Python versions out of 12.13 (DESIGN 12 v1.558, row DOC47) -------------

SHARED_CI_HEADING = ("### 12.31 Token permissions and Python versions of both workflows (`.github/workflows/ci.yml` "
                     "and `.github/workflows/evidence.yml`, out of 12.13 v1.558)")
# The openings of the two bullets, in their 12.13 order, and the test module that checks each.
SHARED_CI = (("- Token permissions (v1.137): ", "test_ci_permissions.py"),
             ("- Python versions (v1.118): ", "test_ci_pythons.py"))


def test_12_31_holds_the_two_bullets_that_bind_both_workflows_and_12_13_neither():
    text = DESIGN.read_text(encoding="utf-8")
    body, workflow_body = subsection_body(text, "12.31"), subsection_body(text, "12.13")
    assert [line for line in text.splitlines() if line.startswith("### 12.31 ")] == [SHARED_CI_HEADING]
    # A Purpose line, the two bullets in their 12.13 order, then the blank line before `## 13.`.
    assert len(body) == 4 and body[0].startswith("Purpose: ") and body[3] == ""
    for line, (opening, _) in zip(body[1:3], SHARED_CI):
        assert line.startswith(opening), opening
        assert sum(other.startswith(opening) for other in text.splitlines()) == 1, opening
        assert not [other for other in workflow_body if other.startswith(opening)], opening
    for words in ("Purpose: the two 12.13 bullets that bind `ci.yml` as much as the `evidence` workflow, the token "
                  "permissions and the Python versions, in the same order (12 v1.558, row DOC47): ",
                  "word for word but for the two `this workflow`, each now `evidence.yml`.",
                  "Its class is workflow, with 12.13's cap (the 12 Caps bullet).",
                  "A reference to one of them as 12.13, with or without a version, in this file, a test or a script, "
                  "names its bullet here."):
        assert words in body[0], words
    # Word for word but for the two `this workflow`, which in 12.13 named the `evidence` workflow.
    assert "this workflow" not in "\n".join(body[1:])
    assert body[1].startswith("- Token permissions (v1.137): `ci.yml`, like `evidence.yml` (12.13), sets one top-level ")
    assert body[1].count("as the `secrets` check of `evidence.yml` fails closed") == 1
    # 12.13's job bullet names the subsection that states the matrix its setup-python picks from.
    job = [line for line in workflow_body if line.startswith("- One job, `regenerate`, ")]
    assert len(job) == 1 and job[0].endswith("setup-python installs one Python version, one of those in the `ci.yml` "
                                             "matrix (12.31)")
    # A reference to one of them names 12.31: the two test modules that check them open with it, and no
    # script, test, note, workflow, README or DESIGN.md line names either bullet's version as 12.13, in the
    # `12.13 vX.Y` or `12.13, vX.Y` form (review iter-403 nit 1; CHANGELOG.md lines are history and stay).
    files = [ROOT / "DESIGN.md", ROOT / "README.md"] + sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    for folder in ("evidence", "model_routing", "research", "tests"):
        files += sorted(path for path in (ROOT / folder).rglob("*") if path.suffix in (".py", ".md"))
    texts = {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8") for path in files}
    assert "DESIGN.md" in texts and "tests/test_ci_pythons.py" in texts and len(texts) > 100
    for (opening, module), version in zip(SHARED_CI, ("v1.137", "v1.118")):
        assert opening.endswith(f"({version}): ")
        first = (ROOT / "tests" / module).read_text(encoding="utf-8").splitlines()[0]
        assert first.startswith(f'"""DESIGN 12.31 {version}: '), module
        for stale in ("12.13 " + version, "12.13, " + version):
            assert not [name for name, text in texts.items() if stale in text], stale
    sizes = dict(measure(text)[1])
    assert CLASS["12.31"] == CLASS["12.13"] == "workflow" and sizes["12.31"] <= CAPS["workflow"]


# --- the notes on the cost of each path out of 13.2 (DESIGN 13 v1.683, row DOC51) --------------------

COST_NOTES_HEADING = "### 13.19 Notes on the cost of each path (out of 13.2 v1.683)"
# The two items as 13.2 held them at v1.682 (6960bbe), in their 13.2 order.
COST_NOTES_V1_682 = (
    (
    '- With K = 1, C appears only in the separate inline call. With a separate call, inline minus '
    "delegating to the parent's own model (D = P) is, in exact arithmetic, `P.cost(C, 0) - P.cost(B, W) "
    '+ (1 + T) * (P.cost(S_in + S_out, 0) - P.cost(B + R, 0))`, so delegating even to its own model can '
    "save in two ways: the separate call's re-read of a large context C (the context-isolation case), "
    "and later calls that re-read a short brief and result instead of the work's input and output. When "
    "the work folds into the next call, C cancels, and delegating to the parent's own model is cheaper "
    'only when `T * P.cost(S_in + S_out, 0)` exceeds `P.cost(B, W) + (1 + T) * P.cost(B + R, 0)`, so '
    'never with T = 0'
    ),
    (
    '  - v1.242 why that output stays uncharged (row P1d): no input gives it a size. Of the shared '
    'calls, only the 1 + T calls after the work can be at a tier that differs between the paths: the '
    'decision turn reads C on both paths, A = 0, so it pays in(C) and out(C) on both, and its brief on '
    'the delegated path is the `W * out(C)` above. What each of the 1 + T calls writes besides the work, '
    "the parent's own next step (in a folded next call, besides its S_out), is the size of no 13.1 "
    'input: W is what the decision turn writes, R what the next call reads back and S_out what each work '
    'call writes, and each is charged where this section charges it. So a call of those 1 + T that reads '
    "C + A on one path and C + A' on the other leaves out o * (out(C + A) - out(C + A')) of the "
    "difference between the paths, o that call's own output, which no input states: 0 on a parent "
    'without tiers and wherever both reads are in one tier, else an under-statement of the path whose '
    "read is in the dearer tier. Pricing it would need a new input, the size of the parent's own output "
    "in each later call, which v1.242 does not add: the 13.9 rows record only the work's calls, so no "
    'committed delegation result could set it. No cost, reason, check or committed result changes'
    ),
)
# What 13.19 changes in the v1.242 bullet, its opening and its two pointers to 13.2; the D = P item none.
COST_NOTES_CHANGES = (
    ("  - v1.242 why that output stays uncharged (row P1d): ",
     "- v1.242 why the parent's own output in a shared call stays uncharged (row P1d): "),
    ("its brief on the delegated path is the `W * out(C)` above.",
     "its brief on the delegated path is the `W * out(C)` of 13.2."),
    ("and each is charged where this section charges it.", "and each is charged where 13.2 charges it."),
)


def test_13_19_holds_the_two_13_2_items_that_state_no_cost_word_for_word_and_13_2_neither():
    text = DESIGN.read_text(encoding="utf-8")
    body, contract = subsection_body(text, "13.19"), subsection_body(text, "13.2")
    assert [line for line in text.splitlines() if line.startswith("### 13.19 ")] == [COST_NOTES_HEADING]
    # A Purpose line, the two items in their 13.2 order, then from v1.705 (row DOC52) its seven lines and from
    # v1.708 (row DOC54) its eleven (the tests below), from v1.1172 (row DELOVF2) its block's nine
    # (tests/test_delegation_tier_bands_v1_1172.py), then the blank line before `## 14.`.
    assert len(body) == 31 and body[0].startswith("Purpose: ") and body[30] == ""  # 22 before v1.1172
    assert text.split("\n### 13.19 ", 1)[1].split("\n", 31)[31].startswith("\n## 14. ")  # from v1.1172 (row DELOVF2)
    moved_dp, moved_242 = COST_NOTES_V1_682
    for old, new in COST_NOTES_CHANGES:
        assert moved_242.count(old) == 1 and moved_dp.count(old) == 0, old
        moved_242 = moved_242.replace(old, new)
    assert body[1:3] == [moved_dp, moved_242]
    assert "this section" not in "\n".join(body[1:]) and " above" not in body[2]
    # 13.2 holds neither, and nothing of them: no line of the file but these two opens as either did.
    for line in COST_NOTES_V1_682:
        assert line not in contract and line[:60] not in "\n".join(contract), line[:60]
    assert sum(line == COST_NOTES_V1_682[0] for line in text.splitlines()) == 1
    assert COST_NOTES_V1_682[1] not in text.splitlines()
    assert sum("- v1.242 why " in line for line in text.splitlines()) == 1
    for words in ("Purpose: the two items of 13.2 that state no cost, the D = P difference for work of one call and "
                  "the v1.242 reason the parent's own output in a shared call stays uncharged, in their 13.2 order (13 "
                  "v1.683, row DOC51), so 13.2 has room for its contract: ",
                  "word for word but for the v1.242 bullet's level, its `that output`, now the parent's own output in a "
                  "shared call, which 13.2's v1.219 `Not charged` sub-bullet names, and its `above` and `this "
                  "section`, each now 13.2.",
                  "Its class is contract, with 13.2's cap (the 12 Caps bullet).",
                  "A reference to one of them as 13.2, with or without a version, in this file, a test or a script, "
                  "names its item here."):
        assert words in body[0], words
    # 13.2 points to each: the v1.33 bullet to the D = P item, the `Not charged` sub-bullet to v1.242.
    assert sum("so the 13.19 D = P difference holds with S_in(P) and S_out(P)" in line for line in contract) == 1
    assert sum(line.startswith("  - Not charged, as before: ") and "README Limitations states (why: 13.19 v1.242). "
               in line for line in contract) == 1
    assert "the D = P difference above" not in text
    # No script, test, note, workflow, README or DESIGN.md line names v1.242 as 13.2, in either form the loop
    # builds (CHANGELOG.md lines are history and stay), and 13.9 names 13.19 for it twice.
    files = [ROOT / "DESIGN.md", ROOT / "README.md"] + sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    for folder in ("evidence", "model_routing", "research", "tests"):
        files += sorted(path for path in (ROOT / folder).rglob("*") if path.suffix in (".py", ".md"))
    texts = {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8") for path in files}
    assert "DESIGN.md" in texts and "tests/test_delegation_tiers.py" in texts and len(texts) > 100
    for stale in ("13.2 " + "v1.242", "13.2, " + "v1.242"):
        assert not [name for name, content in texts.items() if stale in content], stale
    assert "\n".join(subsection_body(text, "13.9")).count("(13.19 v1.242)") == 2
    sizes = dict(measure(text)[1])
    assert CLASS["13.19"] == CLASS["13.2"] == "contract" and sizes["13.19"] <= CAPS["contract"]
    # 13.2 had the room DOC51 asked for, at least 1,500 bytes under its cap, with the cap unchanged, until
    # v1.684 (row DEL1h) spent it on the pair delegate's cost: from then on 13.2 is within its cap.
    assert CAPS["contract"] == 16_000 and sizes["13.2"] <= CAPS["contract"]
    assert sum(line.startswith("- v1.684 a pair delegate (row DEL1h, ") for line in contract) == 1


# --- more notes out of 13.2 (DESIGN 13 v1.705, row DOC52) -------------------------------------------

# The four items as 13.2 held them at v1.704 (1d0136d), in their 13.2 order: the v1.38 difference, the v1.41
# difference and its `Not modelled` list, then the bullet on what the costs assume.
COST_NOTES_V1_704 = (
    (
    "  - With a separate call, inline minus delegating to the parent's own model is, in exact arithmetic, "
    '`P.cost(K * C, 0) - P.cost(K * B, W) + (1 + T) * (P.cost(K * (S_in + S_out), 0) - P.cost(B '
    '+ R, 0))`: each inline call re-reads C where each delegated one re-reads B, which is where '
    'context isolation pays most. Folded it is `P.cost((K - 1) * C, 0) - P.cost(K * B, W) + T * '
    'P.cost(K * (S_in + S_out), 0) - (1 + T) * P.cost(B + R, 0)`, so from K = 2 a large C can make '
    'delegating to its own model cheaper even with T = 0'
    ),
    (
    '  - In exact arithmetic rho scales the C term of each inline minus delegating difference in '
    'the v1.38 bullet. With a separate call it is `P.cost(K * C * rho, 0) - P.cost(K * B, W) + (1 '
    "+ T) * (P.cost(K * (S_in + S_out), 0) - P.cost(B + R, 0))`, so at rho = 0 the parent's context "
    'no longer favours delegating to its own model, and only later calls that re-read a short brief '
    'and result instead of the work can; folded, the C term is `P.cost((K - 1) * C * rho, 0)`'
    ),
    (
    '  - Not modelled: a surcharge for writing the cache, a cache that expires between calls, a '
    'discount on any other re-read on either path, and a cached price for the delegate. rho is one '
    'number the caller states for the parent; the AutoBench pool (13.9) has no cached prices, so '
    'evidence with rho < 1 states it as an assumption'
    ),
    (
    "- This is still an approximation. It assumes that each of the K work calls reads its path's "
    'base context and every earlier work call in full (each earlier S_out at sigma from v1.404), '
    'with nothing summarised between calls (13.8), no prompt caching beyond the v1.41 ratio on the '
    "parent's reads of C, the same parent output after the work on both paths (checking a delegate's "
    "result may take more), and that the parent's later calls fit its context on both paths: C + "
    'K * (S_in + S_out) is checked for inline (13.4) but C + B + R is not checked for delegate'
    ),
)
# What 13.19 changes in them: the last one's opening; each sub-bullet keeps its level under a bullet of its own.
COST_NOTES_V1_705_OPENING = ("- This is still an approximation. ", "- 13.2 is still an approximation. ")
COST_NOTES_V1_705_PARENTS = ("- v1.38, K work calls (13.2 v1.38):", "- v1.41, cached context reads (13.2 v1.41):")
# 13.2's one line pointing to them, where the last of them stood (review iter-566 should-fix 4); from v1.708 (row
# DOC54) it names the five notes that version moves too.
COST_NOTES_V1_705_POINTER = ("- What these costs assume and leave out, the inline minus delegating differences and notes on "
                             "the v1.212, v1.33, v1.684, v1.686 and v1.706 bullets: 13.19 (v1.705, row DOC52; v1.708, "
                             "row DOC54)")
# The references a slice before v1.705 wrote to these items or to a condition worked from a difference, by
# pattern, so this file's own text is no match: the last two (review iter-566 must-fix 2 and 3, should-fix 1 to
# 3 and 5) any of the moved items' phrases cited to 13.2 alone, or to 13.2 and 13.8, and 14's list unplaced.
COST_NOTES_V1_705_STALE = (r"condition from 13\.2(?!\d)", r"a 13\.2 condition", r"13\.2 shows delegating",
                           r"13\.2 v1\.38: folded, inline minus",
                           r"(?:not modelled|summarised between calls|re-read of C|calls together) "
                           r"\((?:`DESIGN\.md` )?13\.2(?:\)| and 13\.8\))",
                           r"other re-reads, and[ ]latency")


def test_13_19_holds_the_four_13_2_items_of_v1_705_word_for_word_and_13_2_none():
    text = DESIGN.read_text(encoding="utf-8")
    body, contract = subsection_body(text, "13.19"), subsection_body(text, "13.2")
    d38, d41, not_modelled, assumes = COST_NOTES_V1_704
    old, new = COST_NOTES_V1_705_OPENING
    assert assumes.count(old) == 1 and assumes.startswith(old)
    assert body[4:10] == [COST_NOTES_V1_705_PARENTS[0], d38, COST_NOTES_V1_705_PARENTS[1], d41, not_modelled,
                          assumes.replace(old, new)]
    assert body[3].startswith("- v1.705 (row DOC52): four more items of 13.2 that state no cost, in their 13.2 order, "
                              "so 13.2 has room for its contract: ")
    for words in ("the inline minus delegating differences of its v1.38 and v1.41 bullets, the v1.41 list of what is "
                  "not modelled and the bullet on what its costs assume, word for word, each sub-bullet under a bullet "
                  "that names its 13.2 bullet, but for the last's `This`, now 13.2.",
                  "13.2 keeps every cost they are worked from and points to them, so a reference to a 13.2 cost stays "
                  "one; a reference to one of these items, or to a condition worked from one of the differences, names "
                  "13.19."):
        assert body[3].count(words) == 1, words
    # Each sub-bullet sits under its parent, and the v1.41 one's `the v1.38 bullet` is the bullet above it here.
    assert [line[:4] for line in body[4:10]] == ["- v1", "  - ", "- v1", "  - ", "  - ", "- 13"]
    # 13.2 holds none of them, nor any line that opens as one did; each is in the file once, the last as 13.19's.
    joined = "\n".join(contract)
    for line in COST_NOTES_V1_704:
        assert line not in contract and line[:60] not in joined, line[:60]
    for line in (d38, d41, not_modelled, assumes.replace(old, new)):
        assert sum(item == line for item in text.splitlines()) == 1, line[:60]
    assert assumes not in text.splitlines() and "This is still an approximation" not in text
    assert "inline minus delegating" not in joined.replace(COST_NOTES_V1_705_POINTER, "")
    assert "Not modelled:" not in joined
    # 13.2's pointer to them, once, where the bullet on what its costs assume stood: after v1.404, before v1.684.
    assert sum(line == COST_NOTES_V1_705_POINTER for line in contract) == 1
    at = contract.index(COST_NOTES_V1_705_POINTER)
    assert contract[at - 1].startswith("- v1.404, output re-reads ") and contract[at + 1].startswith("- v1.684 a pair ")
    # 13.2 keeps the costs the differences are worked from, each once.
    for cost in ("- `delegate_cost_usd = P.cost(0, W) + D.cost(K * B + w_in * S_in + w_out * S_out, K * S_out) + (1 + T) "
                 "* P.cost(B + R, 0)`",
                 "- `inline_cost_usd = P.cost(K * C * rho + w_in * S_in + w_out * S_out, K * S_out) + (1 + T) * "
                 "P.cost(K * (S_in + S_out), 0)` when `inline_separate_call` is True"):
        assert sum(line.lstrip(" ").startswith(cost) for line in contract) == 1, cost
    # The references to a difference or a condition worked from one name 13.19, and no older form is left in any
    # script, test, note, workflow, README or DESIGN.md line (CHANGELOG.md lines are history and stay).
    assert text.count("states, before any count, a condition from 13.19 under which a separate inline call costs "
                      "more than delegating.") == 1
    pays = (ROOT / "research" / "where-delegation-pays.md").read_text(encoding="utf-8")
    assert pays.count("as a condition from 13.19 on the parent's prices") == 1
    assert pays.count("- The condition, from 13.19 and stated before the counts. ") == 1
    hand_off = (ROOT / "research" / "hand-off-data.md").read_text(encoding="utf-8")
    assert hand_off.count("`DESIGN.md` 13.19 shows delegating to the parent's own model can save the re-reads") == 1
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for cited in ("and nothing is summarised between calls (`DESIGN.md` 13.2 and 13.19)\n",
                  "Cache writes, cache expiry and discounts on other re-reads are not modelled (`DESIGN.md` 13.19)\n",
                  "and the bar is held per call, not for the calls together (`DESIGN.md` 13.19 and 13.8). "):
        assert readme.count(cited) == 1, cited
    assert text.count("delegating saves the separate inline call's re-read of C (13.2, 13.19). ") == 1
    assert text.count("cache expiry and discounts on other re-reads, listed in 13.19, and latency, ") == 1
    files = [ROOT / "DESIGN.md", ROOT / "README.md"] + sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    for folder in ("evidence", "model_routing", "research", "tests"):
        files += sorted(path for path in (ROOT / folder).rglob("*") if path.suffix in (".py", ".md"))
    texts = {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8") for path in files}
    assert "research/delegation_reasons.py" in texts and "tests/test_work_calls.py" in texts and len(texts) > 100
    for stale in COST_NOTES_V1_705_STALE:
        assert not [name for name, content in texts.items() if re.search(stale, content)], stale
    # 13.2 was at least 1,500 bytes under its cap, with no class, cap or total raised for it; v1.706 (row CACHE4a)
    # and v1.707 (row CACHE4b) spend the room, as v1.684 did DOC51's, so 13.2 is that far under without their two
    # bullets and under its cap with them.
    sizes = dict(measure(text)[1])
    assert CLASS["13.19"] == CLASS["13.2"] == "contract" and CAPS["contract"] == 16_000
    assert sizes["13.2"] <= CAPS["contract"] and sizes["13.19"] <= CAPS["contract"]
    spent = [line for line in text.splitlines() if line.startswith(("- v1.706 the parent's measured cache counts (row CACHE4a)",
                                                                     "- v1.707 the delegate's measured cache counts (row CACHE4b, 13.3 v1.707)"))]
    assert len(spent) == 2
    unspent = text.replace(spent[0] + "\n", "", 1).replace(spent[1] + "\n", "", 1)
    assert dict(measure(unspent)[1])["13.2"] <= CAPS["contract"] - 1_500
    assert SECTION_CAPS["13"] == 300_000 and len(CLASS) == 56  # 55 before 12.37 (v1.903), 54 before 12.36 (v1.865), 53 before 12.35 (v1.829), 52 before 12.34 (v1.828), 51 before 12.33 (v1.827)


# --- five more notes out of 13.2 (DESIGN 13 v1.708, row DOC54) ---------------------------------------

# The five items as 13.2 held them at v1.707 (513bddf), in their 13.2 order: the v1.212 bullet's sentence on the
# delegate's `select` before v1.219 (inside its bullet, with its full stop), the v1.33 bullet's sentence on the
# 12.3 evaluator and the 13.9 harness, the v1.684 and v1.686 stated limits and the v1.706 bullet's closing
# sentence (each the end of its line, after a `. `).
COST_NOTES_V1_707 = (
    (
    "With K = 1 the delegate's `select` (13.3) is a 5.2 select over one call of the briefed sizes and keeps "
    "`Model.cost`, so on a tiered model it ranked the delegates at that call's tier while `delegate_cost_usd` "
    "charged the base prices; with K > 1 its candidates were priced at their K calls' total with "
    '`Model.base_cost`, as 13.3 v1.38 states (v1.214).'
    ),
    (
    'The 12.3 evaluator builds its stats from counts alone, so its results do not move; from v1.35 the 13.9 '
    "harness adds each model's calibration-half token totals to its stats, so its decisions price each path at "
    'these per-model sizes (13.9)'
    ),
    (
    'Stated limit: with no side tokens the leaf is charged the B input tokens of a brief it may never read, at '
    'its price at the tier of its read'
    ),
    (
    'Stated limits: a leaf that starts each call afresh, or reads less of its earlier calls than this history, '
    "is over-charged; with no side tokens no side reads the other's outputs, so a root that reads its leaf's K "
    'outputs is under-charged by at least those K * S_out input tokens, as at K = 1'
    ),
    (
    "So v1.41's `everything else stays at list price` (the work's input), the `prompt caching beyond` the v1.41 "
    "ratio or one ratio of 13.8, 13.19 and 14, 13.19's write surcharge and README's `Cache writes ... are not "
    "modelled` each leave out these counts, and from v1.707 the delegate's"
    ),
)
# The bullet each sits under in 13.19, naming its 13.2 bullet, in the same order.
COST_NOTES_V1_708_PARENTS = (
    "- v1.212, every `Model.cost` a `Model.base_cost` (13.2 v1.212):",
    "- v1.33, the 5.2 sizes of the model doing the work (13.2 v1.33):",
    "- v1.684 a pair delegate (13.2 v1.684):",
    "- v1.686 K calls of a pair delegate, each side a history of its own (13.2 v1.686):",
    "- v1.706 the parent's measured cache counts (13.2 v1.706):",
)
# How each 13.2 bullet now ends, or for v1.212 what it holds where the sentence stood.
COST_NOTES_V1_708_KEPT = (
    ("- v1.212 every `Model.cost` that 13.2 and 13.9 name is `Model.base_cost` (4.1): ",
     "both paths stayed at the base prices from v1.212 to v1.218. From v1.219 (below) a term a tiered model pays"),
    ("- v1.33: S_in and S_out in these expressions are the 5.2 sizes ",
     "With D = P both paths use the same sizes, so the 13.19 D = P difference holds with S_in(P) and S_out(P)"),
    ("- v1.684 a pair delegate (row DEL1h, 13.3 v1.684): ",
     "W, the 1 + T re-reads of B + R and `inline_cost_usd` are as without a pair"),
    ("- v1.686 K calls of a pair delegate (row DEL1m, 13.3 v1.686): ",
     "W, the 1 + T re-reads of B + R and `inline_cost_usd` are as without a pair"),
    ("- v1.706 the parent's measured cache counts (row CACHE4a): ",
     "every cost is v1.705's bit for bit and `inline_cache_counts` (13.6) is None"),
)


def test_13_19_holds_the_five_13_2_items_of_v1_708_word_for_word_and_13_2_none():
    text = DESIGN.read_text(encoding="utf-8")
    body, contract = subsection_body(text, "13.19"), subsection_body(text, "13.2")
    moved = [COST_NOTES_V1_707[0][:-1]] + list(COST_NOTES_V1_707[1:])
    assert COST_NOTES_V1_707[0].endswith("(v1.214).") and not any(item.endswith(".") for item in moved)
    # After the v1.705 block: the v1.708 bullet, then each item under the bullet naming its 13.2 bullet, word for
    # word but for the v1.212 one's full stop, then the blank line before `## 14.`.
    assert body[10].startswith("- v1.708 (row DOC54): five more items of 13.2 that state no cost, in their 13.2 order, "
                               "so 13.2 has room for its contract: ")
    for words in ("the v1.212 bullet's sentence on how the delegate's `select` ranked a tiered delegate before v1.219, "
                  "the v1.33 bullet's sentence on the 12.3 evaluator and the 13.9 harness, the stated limits of the "
                  "v1.684 and v1.686 bullets on a pair delegate and the v1.706 bullet's closing sentence on the text "
                  "that leaves out the counts, word for word, each under a bullet that names its 13.2 bullet, but for "
                  "the v1.212 one's closing full stop.",
                  "13.2 keeps every cost and points to them; a reference to one of them names 13.19."):
        assert body[10].count(words) == 1, words
    expected = []
    for parent, item in zip(COST_NOTES_V1_708_PARENTS, moved):
        expected += [parent, "  - " + item]
    assert body[11:21] == expected and body[30:] == [""]  # body[21:] == [""] until v1.1172 (row DELOVF2), whose
    assert body[21].startswith("- v1.1172 a tiered model's K work calls ")  # block of nine lines follows them
    # 13.2 holds none of them, and each is in DESIGN.md once, as 13.19's.
    joined = "\n".join(contract)
    for item in moved:  # each tail as 13.19 holds it, so the v1.212 one's check is live (review iter-571 nit 1)
        assert item[:60] not in joined and item[-60:] not in joined, item[:60]
    for item in moved:
        assert text.count(item) == 1 and sum(line == "  - " + item for line in body) == 1, item[:60]
    # Each 13.2 bullet keeps the rest of its text: it ends where its item began, the v1.212 one goes on after it.
    for opening, kept in COST_NOTES_V1_708_KEPT:
        lines = [line for line in contract if line.startswith(opening)]
        assert len(lines) == 1, opening
        if opening.startswith("- v1.212 "):
            assert lines[0].count(kept) == 1
        else:
            assert lines[0].endswith(kept), opening
    # 13.2's one pointer names them, where v1.705 put it: after v1.404, before v1.684.
    assert sum(line == COST_NOTES_V1_705_POINTER for line in contract) == 1
    assert "v1.212, v1.33, v1.684, v1.686 and v1.706 bullets: 13.19 (v1.705, row DOC52; v1.708, row DOC54)" in (
        COST_NOTES_V1_705_POINTER)
    # No other file quotes an item (CHANGELOG.md lines are history and stay), and none cites a stated limit of a
    # pair delegate, or the v1.214 ranking, as 13.2's.
    files = [ROOT / "README.md"] + sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    for folder in ("evidence", "model_routing", "research", "tests"):
        files += sorted(path for path in (ROOT / folder).rglob("*") if path.suffix in (".py", ".md"))
    texts = {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8") for path in files}
    assert "tests/test_delegation_pair_calls.py" in texts and len(texts) > 100
    here = Path(__file__).resolve().relative_to(ROOT).as_posix()
    for item in moved:
        assert not [name for name, content in texts.items() if name != here and item[:60] in content], item[:60]
    for stale in (r"13\.2 v1\.68[46](?:'s)? stated limit", r"stated limits? (?:of|in) 13\.2(?!\d)",
                  r"13\.2 v1\.212(?:'s)? (?:sentence|ranking)"):
        assert not [name for name, content in {**texts, "DESIGN.md": text}.items() if re.search(stale, content)], stale
    # 13.2 is at least 1,000 bytes under its cap, with no class, cap or total raised.
    sizes = dict(measure(text)[1])
    assert CLASS["13.19"] == CLASS["13.2"] == "contract" and CAPS["contract"] == 16_000
    assert sizes["13.2"] <= CAPS["contract"] - 1_000 and sizes["13.19"] <= CAPS["contract"]
    assert SECTION_CAPS["13"] == 300_000 and len(CLASS) == 56  # 55 before 12.37 (v1.903), 54 before 12.36 (v1.865), 53 before 12.35 (v1.829), 52 before 12.34 (v1.828), 51 before 12.33 (v1.827)


# --- the RouterBench rate limits out of 12.7 (DESIGN 12 v1.827, row DOC69a) ----------------------------------

RATE_LIMITS_HEADING = ("### 12.33 RouterBench rate-limit results (`evidence/routerbench/rate-limits.json`, v1.822; "
                       "table v1.824; out of 12.7 v1.827)")
# The two bullets as 12.7 held them at v1.826 (bc5148c), in their 12.7 order: the opening, the UTF-8 bytes and the
# sha256 of the line, so a word changed in the move fails.
RATE_LIMIT_BULLETS = (
    ("- Rate limits (v1.822, row E28a): ", 3952, "049b14a8cfa5c3307f2098aa180c9ab811b27441709b1eb87bb88c3deef0d1e4"),
    ("- Rate-limit table (v1.824, row E28b): ", 764,
     "f76e754910a6e109026f7c9783e806f09317813fb477ebad7984f0caf3e8fffc"),
)
# What a later version added at a moved bullet's end, so the word-for-word check reads the bullet as moved: v1.830
# (row T102) ends the rate-limit bullet with its Tests clause, which v1.831 (row T103) rewords and follows with its
# own (tests/test_evidence_routerbench_rate_limits.py pins both).
RATE_LIMIT_ADDED = {
    "- Rate limits (v1.822, row E28a): ": (
        "; the gated test also checks that routes with no fallback hold 2,841 of the bar 0.7 calls, a third check "
        "that only a `ROUTERBENCH_PKL` run makes, a test finds by call node that the gated test is the only function "
        "taking the `convert` fixture and calling `evaluate`, with `ROUTERBENCH_PKL` in its `skipif`, and another "
        "that the `Regenerate` lines naming `routerbench-matrix.jsonl`, not `llmrouterbench-matrix.jsonl`, are the "
        "converter and replay lines alone (v1.830, row T102) and from v1.832 the `### RouterBench` evaluate line, "
        "whose 50 seeds feed `results.json` and no check of this file (row E28d); the call-node test also counts a "
        "function whose source "
        "names `ROUTERBENCH_PKL` as one taking that path, and a call of `evaluate` by an import alias or as an "
        "attribute, such as `mr.evaluate(...)`, and its failure names a second such function (v1.831, row T103)"),
    # v1.867 (row E30b): the request-limit section is no longer RESULTS.md's last
    "- Rate-limit table (v1.824, row E28b): ": (
        "; from v1.867 (row E30b) 12.36's `## While one model is down` follows it and is the file's last section"),
}
RATE_LIMITS_POINTER = ('- Rate limits (v1.822 to v1.826): the RouterBench replay under a request limit, `evidence/routerbench/rate_limits.py`, its committed `rate-limits.json` and its table, is 12.33 (out of 12.7 v1.827, row DOC69a)')
# A reference to a moved bullet by its old place: `12.7` with one of the bullets' versions, or one of the forms that
# named them without one, built here from parts so this file holds none of them.
OLD_PLACE = "12" + ".7"
RATE_LIMIT_VERSIONS = ("v1.822", "v1.823", "v1.824", "v1.825", "v1.826")
RATE_LIMIT_STALE = ([OLD_PLACE + " " + v for v in RATE_LIMIT_VERSIONS] + [OLD_PLACE + ", " + v for v in RATE_LIMIT_VERSIONS]
                    + ["DESIGN " + OLD_PLACE + " and 12.8 v1.824", OLD_PLACE + " Rate limits bullet",
                       # from v1.861 (row E29c) `12.7 block` and `and 12.7 blocks` name LLMRouterBench's block (12.7
                       # v1.858) in 12.13 and 12.34, so the stale forms are those that named RouterBench's
                       "the " + OLD_PLACE + " block's three lines", "12.26 and " + OLD_PLACE + " blocks",
                       "DESIGN " + OLD_PLACE + "): each eval",
                       "RESULTS.md` (" + OLD_PLACE + ") without", "under a request limit (DESIGN " + OLD_PLACE,
                       # review iter-731 should-fix 1 and nit 2
                       "rate-limit block (DESIGN " + OLD_PLACE + ")", "request limit` (v1.825, DESIGN " + OLD_PLACE + ")",
                       "the " + OLD_PLACE + " RESULTS.md line", "reruns it (12.13, " + OLD_PLACE + ")"])


def test_12_33_holds_the_two_rate_limit_bullets_of_12_7_word_for_word_and_12_7_neither():
    text = DESIGN.read_text(encoding="utf-8")
    body, results_body = subsection_body(text, "12.33"), subsection_body(text, "12.7")
    assert [line for line in text.splitlines() if line.startswith("### 12.33 ")] == [RATE_LIMITS_HEADING]
    # A Purpose line, the two bullets in their 12.7 order, then the blank line before `## 13.`; from v1.844 (row
    # E28e) the seeds bullet follows the two, and from v1.845 (row T111) the readings bullet follows it, and from v1.854
    # (row E28f) the workers bullet follows that, its head naming v1.855 (row T119) too, and from v1.863 (row E30a)
    # the outage bullet follows the workers bullet, and from v1.865 (row DOC75) the pointer to 12.36 in its place
    assert len(body) == 8 and body[0].startswith("Purpose: ") and body[7] == ""
    assert body[6] == OUTAGE_POINTER
    assert body[5].startswith("- Rate-limit workers (v1.854, row E28f, review iter-751 nit 1; v1.855, row T119, ")
    assert body[3].startswith("- Rate-limit seeds (v1.844, row E28e, review iter-725 nit 7): ")
    assert body[4].startswith("- Rate-limit readings (v1.845, row T111, review iter-749 should-fix 1 to 3, ")
    for line, (opening, size, digest) in zip(body[1:3], RATE_LIMIT_BULLETS):
        later = RATE_LIMIT_ADDED.get(opening, "")
        assert not later or (line.endswith(later) and line.count(later) == 1), opening
        moved = line[:len(line) - len(later)]
        assert moved.startswith(opening) and len(moved.encode("utf-8")) == size, opening
        assert hashlib.sha256(moved.encode("utf-8")).hexdigest() == digest, opening
        assert sum(other.startswith(opening) for other in text.splitlines()) == 1, opening
        assert not [other for other in results_body if other.startswith(opening)], opening
    for words in ("Purpose: the two 12.7 bullets on RouterBench's held-out prompts replayed through the executor under "
                  "a request limit, the script with its committed file and its table, in the same order (12 v1.827, "
                  "row DOC69a), word for word, so 12.7 has room for the rows that edit them.",
                  "Its class is routing results, with 12.7's cap (the 12 Caps bullet).",
                  "A reference to one of them as 12.7, with or without a version, in this file, a test, a script or a "
                  "results note, names its bullet here; `results.py`'s layout (12.7 v1.7) stays 12.7's."):
        assert words in body[0], words
    # 12.7 points to them in one bullet, its last, and is at least 1,500 bytes under its cap.
    assert [line for line in results_body if line.startswith("- Rate limit")] == [RATE_LIMITS_POINTER]
    assert results_body[-2:] == [RATE_LIMITS_POINTER, ""]
    sizes = dict(measure(text)[1])
    assert CLASS["12.33"] == CLASS["12.7"] == "routing results"
    assert sizes["12.7"] <= CAPS["routing results"] - 1_500 and sizes["12.33"] <= CAPS["routing results"]
    # No script, test, note, workflow, README or DESIGN.md line names a moved bullet by its old place (CHANGELOG.md
    # lines and the Status line's clauses are history and stay).
    files = [ROOT / "DESIGN.md", ROOT / "README.md"] + sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    for folder in ("evidence", "model_routing", "research", "tests"):
        files += sorted(path for path in (ROOT / folder).rglob("*") if path.suffix in (".py", ".md"))
    texts = {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8") for path in files}
    assert "evidence/routerbench/RESULTS.md" in texts and "tests/test_evidence_workflow.py" in texts and len(texts) > 100
    texts["DESIGN.md"] = text  # the text read above, so the check reads the DESIGN the rest of the test reads
    for stale in RATE_LIMIT_STALE:
        assert not [name for name, body_text in texts.items() if stale in body_text], stale
    # The places that named them now name 12.33.
    for name, words in (("evidence/routerbench/rate_limits.py", "under a request limit (DESIGN 12.33 v1.822)."),
                        ("evidence/routerbench/RESULTS.md", "(`Executor.call`, DESIGN 12.33): each eval"),
                        ("tests/test_evidence_routerbench_rate_limits.py", '"""DESIGN 12.33 v1.822 (row E28a): '),
                        # v1.832 (row E28d): its lines, as the `### RouterBench` block runs its converter line
                        ("DESIGN.md", "`Regenerate` runs the 12.33 block's lines after the Longtail-SWE ones"),
                        ("DESIGN.md", "from v1.825 the 12.26 and 12.33 blocks' install line"),
                        ("DESIGN.md", "of `evidence/routerbench/RESULTS.md` (12.33) without its install line"),
                        # v1.861 (row E29c): `12.26 and 12.33 blocks` until LLMRouterBench's 12.7 block joined;
                        # v1.868 (row E30c): `12.33 and 12.7 blocks` until RouterBench's 12.36 block joined;
                        # v1.915 (row ENSEMBLE3b): `12.7 and 12.36 blocks` until RouterBench's 12.4 block joined;
                        # v1.921 (row ENSEMBLE4b): `12.36 and 12.4 blocks` until LLMRouterBench's 12.4 block joined
                        ("DESIGN.md", "the 12.24, 13.17, 12.26, 12.33, 12.7, 12.36 and both 12.4 blocks and the 12.27 "
                                      "to 12.30 ones")):
        assert texts[name].count(words) == 1, (name, words)


def test_the_stale_forms_catch_each_old_reference():
    # Each stale form matches the reference it replaced, as it read at v1.826 (review the move, not the words).
    for old in ("(DESIGN " + OLD_PLACE + " v1.822).", "DESIGN " + OLD_PLACE + " v1.823 (row T101,",
                "DESIGN " + OLD_PLACE + " and 12.8 v1.824 (row E28b,", "DESIGN " + OLD_PLACE + " v1.826 (row DOC68,",
                "the " + OLD_PLACE + " block's three lines", "12.26 and " + OLD_PLACE + " blocks' install line",
                "12.26 and " + OLD_PLACE + " blocks and the 12.27", "(`Executor.call`, DESIGN " + OLD_PLACE + "): each eval",
                "RESULTS.md` (" + OLD_PLACE + ") without its install line",
                "bullet, " + OLD_PLACE + " Rate limits bullet): the three",
                # review iter-731 should-fix 1 and nit 2
                "the RouterBench rate-limit block (DESIGN " + OLD_PLACE + "), the one",
                "`## Under a request limit` (v1.825, DESIGN " + OLD_PLACE + "),",
                "and the " + OLD_PLACE + " RESULTS.md line before the block",
                "says the workflow reruns it (12.13, " + OLD_PLACE + ")."):
        assert [stale for stale in RATE_LIMIT_STALE if stale in old], old
    # and none matches a reference that stays 12.7's
    for kept in ("`results.py`'s layout (" + OLD_PLACE + " v1.7)", "best single model (" + OLD_PLACE + "):",
                 "evidence/routerbench/results.py` (" + OLD_PLACE + ") is reused unchanged",
                 "(DESIGN " + OLD_PLACE + "), written before the script existed"):
        assert not [stale for stale in RATE_LIMIT_STALE if stale in kept], kept


def test_the_changelog_holds_v1_827_and_its_clause_left_the_status_line():
    # v1.827 (row DOC69a, review iter-731 should-fix 2): the CHANGELOG line under DOC24's 600 bytes, and the Status
    # clause, which pushed v1.822's out; from v1.828 (row DOC69b) v1.828's line ended the file and its clause led;
    # named test_the_changelog_holds_v1_827_and_the_status_line_keeps_its_clause until v1.832 (row E28d), whose
    # clause pushed v1.827's out of the line
    # one further from the end from v1.829 (row DOC69c), whose CHANGELOG line ends the file
    # one further from the end from v1.830 (row T102), whose CHANGELOG line ends the file
    # one further from the end from v1.831 (row T103), whose CHANGELOG line ends the file
    # one further from the end from v1.832 (row E28d), whose CHANGELOG line ends the file
    # one further from the end from v1.833 (row CI39), whose CHANGELOG line ends the file
    # one further from the end from v1.834 (row T104), whose CHANGELOG line ends the file
    # one further from the end from v1.835 (row T105), whose CHANGELOG line ends the file
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-349]
    assert last.startswith("- v1.827 (2026-12-06): docs and tests (12, 12.7, 12.13, 12.33, row DOC69a, review iter-729 "
                           "nit 2). ")
    assert ("DESIGN 12.7's rate-limit and rate-limit table bullets (v1.822 to v1.826) move word for word to 12.33, a "
            "routing results subsection with 12.7's cap, which raises the `## 12.` total by 15,000 to 475,000;") in last
    sizes = dict(measure(DESIGN.read_text(encoding="utf-8"))[1])
    # from v1.857 (row E29a) 12.7 also holds the LLMRouterBench rate-limit bullet, so v1.827's size is 12.7's less
    # that line and its newline
    # that line and its newline, and from v1.858 (row E29b) less its table bullet too, and from v1.859 (row T121) its
    # module-check bullet
    added = [x for x in DESIGN.read_text(encoding="utf-8").split("\n")
             if x.startswith(("- LLMRouterBench rate limits (v1.857, row E29a): ",
                              "- LLMRouterBench rate-limit table (v1.858, row E29b): ",
                              "- LLMRouterBench module check (v1.859, row T121): "))]
    assert len(added) == 3
    assert f"and is {sizes['12.7'] - sum(len(x.encode('utf-8')) + 1 for x in added):,} of its 15,000 bytes" in last
    assert "and is 10,476 of its 15,000 bytes" in last
    assert last.endswith(" No package module, results file, README byte or workflow changes.")
    assert len(last.encode("utf-8")) <= 600 and last.isascii()
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1175, 2026-12-30 (v1.1175, ")
    # from v1.832 (row E28d), whose clause led the line, v1.827's has left it and v1.828's ended it; the oldest
    # clause kept ends it (v1.891's at v1.895, row T134)
    assert "; v1.827, " not in status and "two RouterBench rate-limit bullets move word for word" not in status
    assert status.endswith("(row PROCOVF1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "; v1.822, " not in status and "; v1.826, " not in status


# --- the repeated-line rule out of 12.13 (DESIGN 12 v1.828, row DOC69b) --------------------------------------

REPEATED_LINE_HEADING = ("### 12.34 One run of a repeated line in the `evidence` workflow "
                         "(`.github/workflows/evidence.yml`, v1.215; out of 12.13 v1.828)")
# The bullet as 12.13 held it at v1.827 (fbe79bc): its opening, UTF-8 bytes and sha256, so a word changed in the move
# fails. 12.34 holds it with the one `12.13` it named, in its quoted comment sentence, as `12.34`.
REPEATED_LINE_BULLET = ("- One run of a repeated line (v1.215, row CI8): ", 2631,
                        "8554bf72f618bf6b5927334099a03051ae0b0c7e854eec4e7ea1d172314deaaf")
# v1.832 (row E28d): the words 12.34's bullet gained when the `### RouterBench` block joined `Regenerate`, each (v1.827's,
# v1.832's), so the test puts v1.827's back before it counts the bytes
REPEATED_LINE_V1_832 = (
    ("It leaves out three lines, ", "It leaves out four lines, "),
    ("`### Delegation on the LLM Routing Response Bank` and (v1.472) `evidence/registry-pair-delegation/RESULTS.md`, "
     "byte", "`### Delegation on the LLM Routing Response Bank`, (v1.472) `evidence/registry-pair-delegation/RESULTS.md` "
     "and (v1.832) the `## Under a request limit` block of `evidence/routerbench/RESULTS.md` (12.33), byte"),
    ("`### LLM Routing Response Bank` and `evidence/registry-pair/RESULTS.md`, so the README holds 45 rerun commands "
     "and `Regenerate` runs 43 of them, and of the 13 lines it takes from `## Regenerate` blocks, 12.",
     "`### LLM Routing Response Bank`, `evidence/registry-pair/RESULTS.md` and `### RouterBench`, so the README holds "
     "49 rerun commands and `Regenerate` runs 47 of them, of the 13 lines it takes from `## Regenerate` blocks, 12, "
     "and of the 3 of the 12.33 block, 2."),
    ("gives the rule, after the RouterBench reason, in the sentence",
     "gives the rule, after the sentences naming what it reruns (and to v1.831 the RouterBench reason), in the sentence"),
    ("each directly before its delegation script line, and require",
     "each directly before its delegation script line, and (v1.832) the 12.33 block the fourth, directly before its "
     "replay line, and require"))
# v1.861 (row E29c): the words 12.34's bullet gained when the LLMRouterBench rate-limit block joined `Regenerate`, each
# (v1.832's, v1.861's), put back before REPEATED_LINE_V1_832's
REPEATED_LINE_V1_861 = (
    ("It leaves out four lines, ", "It leaves out five lines, "),
    ("(v1.472) `evidence/registry-pair-delegation/RESULTS.md` and (v1.832) the `## Under a request limit` block of "
     "`evidence/routerbench/RESULTS.md` (12.33), byte for byte those of `### LLMRouterBench`, `### LLM Routing Response "
     "Bank`, `evidence/registry-pair/RESULTS.md` and `### RouterBench`, so",
     "(v1.472) `evidence/registry-pair-delegation/RESULTS.md`, (v1.832) the `## Under a request limit` block of "
     "`evidence/routerbench/RESULTS.md` (12.33) and (v1.861) that of `evidence/llmrouterbench/RESULTS.md` (12.7), byte "
     "for byte those of `### LLMRouterBench`, `### LLM Routing Response Bank`, `evidence/registry-pair/RESULTS.md`, "
     "`### RouterBench` and `### LLMRouterBench`, so"),
    ("and of the 3 of the 12.33 block, 2. The column-0 comment",
     "and of the 3 of the 12.33 block, 2, and of the 3 of the 12.7 block, 2. The column-0 comment"),
    ("and (v1.832) the 12.33 block the fourth, directly before its replay line, and require",
     "and (v1.832) the 12.33 block the fourth and (v1.861) the 12.7 block the fifth, each directly before its replay "
     "line, and require"))
# v1.868 (row E30c): the words 12.34's bullet gained when RouterBench's outage block joined `Regenerate`, each
# (v1.861's, v1.868's), put back before REPEATED_LINE_V1_861's
REPEATED_LINE_V1_868 = (
    ("It leaves out five lines, ", "It leaves out six lines, "),
    ("(v1.832) the `## Under a request limit` block of `evidence/routerbench/RESULTS.md` (12.33) and (v1.861) that of "
     "`evidence/llmrouterbench/RESULTS.md` (12.7), byte for byte those of `### LLMRouterBench`, `### LLM Routing "
     "Response Bank`, `evidence/registry-pair/RESULTS.md`, `### RouterBench` and `### LLMRouterBench`, so",
     "(v1.832) the `## Under a request limit` block of `evidence/routerbench/RESULTS.md` (12.33), (v1.861) that of "
     "`evidence/llmrouterbench/RESULTS.md` (12.7) and (v1.868) the `## While one model is down` block of "
     "`evidence/routerbench/RESULTS.md` (12.36), byte for byte those of `### LLMRouterBench`, `### LLM Routing "
     "Response Bank`, `evidence/registry-pair/RESULTS.md`, `### RouterBench`, `### LLMRouterBench` and "
     "`### RouterBench`, so"),
    ("and of the 3 of the 12.33 block, 2, and of the 3 of the 12.7 block, 2. The column-0 comment",
     "and of the 3 of the 12.33 block, 2, of the 3 of the 12.7 block, 2, and of the 3 of the 12.36 block, 2. The "
     "column-0 comment"),
    ("and (v1.832) the 12.33 block the fourth and (v1.861) the 12.7 block the fifth, each directly before its replay "
     "line, and require",
     "and (v1.832) the 12.33 block the fourth, (v1.861) the 12.7 block the fifth and (v1.868) the 12.36 block the "
     "sixth, each directly before its replay line, and require"))
# v1.915 (row ENSEMBLE3b): the words 12.34's bullet gained when RouterBench's panel block joined `Regenerate`, each
# (v1.868's, v1.915's), put back before REPEATED_LINE_V1_868's
REPEATED_LINE_V1_915 = (
    ("It leaves out six lines, ", "It leaves out seven lines, "),
    ("(v1.861) that of `evidence/llmrouterbench/RESULTS.md` (12.7) and (v1.868) the `## While one model is down` block "
     "of `evidence/routerbench/RESULTS.md` (12.36), byte for byte those of `### LLMRouterBench`, `### LLM Routing "
     "Response Bank`, `evidence/registry-pair/RESULTS.md`, `### RouterBench`, `### LLMRouterBench` and "
     "`### RouterBench`, so",
     "(v1.861) that of `evidence/llmrouterbench/RESULTS.md` (12.7), (v1.868) the `## While one model is down` block "
     "of `evidence/routerbench/RESULTS.md` (12.36) and (v1.915) its `## Panel bound` block (12.4), byte for byte those "
     "of `### LLMRouterBench`, `### LLM Routing Response Bank`, `evidence/registry-pair/RESULTS.md`, "
     "`### RouterBench`, `### LLMRouterBench`, `### RouterBench` and `### RouterBench`, so"),
    ("of the 3 of the 12.7 block, 2, and of the 3 of the 12.36 block, 2. The column-0 comment",
     "of the 3 of the 12.7 block, 2, of the 3 of the 12.36 block, 2, and of the 4 of the 12.4 block, 3. The column-0 "
     "comment"),
    ("(v1.868) the 12.36 block the sixth, each directly before its replay line, and require",
     "(v1.868) the 12.36 block the sixth, each directly before its replay line, and (v1.915) the 12.4 block the "
     "seventh, directly before its `evaluate` line, and require"))
# v1.921 (row ENSEMBLE4b): the words 12.34's bullet gained when LLMRouterBench's panel block joined `Regenerate`, each
# (v1.915's, v1.921's), put back before REPEATED_LINE_V1_915's
REPEATED_LINE_V1_921 = (
    ("It leaves out seven lines, ", "It leaves out eight lines, "),
    ("(v1.868) the `## While one model is down` block of `evidence/routerbench/RESULTS.md` (12.36) and (v1.915) its "
     "`## Panel bound` block (12.4), byte for byte those of `### LLMRouterBench`, `### LLM Routing Response Bank`, "
     "`evidence/registry-pair/RESULTS.md`, `### RouterBench`, `### LLMRouterBench`, `### RouterBench` and "
     "`### RouterBench`, so",
     "(v1.868) the `## While one model is down` block of `evidence/routerbench/RESULTS.md` (12.36), (v1.915) its "
     "`## Panel bound` block (12.4) and (v1.921) that of `evidence/llmrouterbench/RESULTS.md` (12.4), byte for byte "
     "those of `### LLMRouterBench`, `### LLM Routing Response Bank`, `evidence/registry-pair/RESULTS.md`, "
     "`### RouterBench`, `### LLMRouterBench`, `### RouterBench`, `### RouterBench` and `### LLMRouterBench`, so"),
    ("of the 3 of the 12.36 block, 2, and of the 4 of the 12.4 block, 3. The column-0 comment",
     "of the 3 of the 12.36 block, 2, of the 4 of the 12.4 block, 3, and of the 4 of LLMRouterBench's 12.4 block, 3. "
     "The column-0 comment"),
    ("(v1.915) the 12.4 block the seventh, directly before its `evaluate` line, and require",
     "(v1.915) the 12.4 block the seventh and (v1.921) LLMRouterBench's 12.4 block the eighth, each directly before "
     "its `evaluate` line, and require"))
OLD_SECTION = "12" + ".13"
REPEATED_LINE_SENTENCE = ("A README line identical to one already run in the step is not run again when no line between "
                          "them names one of its files except to read it (DESIGN.md {}).")
REPEATED_LINE_POINTER = ('- Repeated lines (v1.215 to v1.827): the rule by which `Regenerate` runs a repeated README line once, with its comment sentence and its tests, is 12.34 (out of 12.13 v1.828, row DOC69b)')
# A reference to the moved bullet by its old place, built here from parts so this file holds none of them: the 12.13
# lines that called it the bullet below or the rule above, the workflow comment sentence and its test copies, and the
# workflow test comment that named it as 12.13.
REPEATED_LINE_STALE = ("repeated-line " + "bullet below", "repeated-line " + "rule above",
                       "except to read it (DESIGN.md " + OLD_SECTION + ")", "already ran (DESIGN " + OLD_SECTION + ",",
                       # review iter-732 must-fix 1: the workflow test's comment on the bullet's counts
                       "The " + OLD_SECTION + " count of the lines")


def test_12_34_holds_the_repeated_line_bullet_of_12_13_and_12_13_a_pointer_in_its_place():
    text = DESIGN.read_text(encoding="utf-8")
    body, workflow_body = subsection_body(text, "12.34"), subsection_body(text, "12.13")
    assert [line for line in text.splitlines() if line.startswith("### 12.34 ")] == [REPEATED_LINE_HEADING]
    # A Purpose line, the bullet, then the blank line before `## 13.`.
    assert len(body) == 3 and body[0].startswith("Purpose: ") and body[2] == ""
    opening, size, digest = REPEATED_LINE_BULLET
    new, old = REPEATED_LINE_SENTENCE.format("12.34"), REPEATED_LINE_SENTENCE.format(OLD_SECTION)
    assert body[1].count(new) == 1 and OLD_SECTION not in body[1]
    was = body[1].replace(new, old)
    # v1.868 (row E30c): v1.861's words back first
    # v1.915 (row ENSEMBLE3b): v1.868's words back first, then v1.861's
    # v1.921 (row ENSEMBLE4b): v1.915's words back first, then v1.868's and v1.861's
    for before, after in (REPEATED_LINE_V1_921 + REPEATED_LINE_V1_915 + REPEATED_LINE_V1_868 + REPEATED_LINE_V1_861
                          + REPEATED_LINE_V1_832):  # v1.861 (row E29c): v1.832's words back, then
        # v1.832 (row E28d): v1.827's
        assert was.count(after) == 1 and before not in was, after
        was = was.replace(after, before, 1)
    assert was.startswith(opening) and len(was.encode("utf-8")) == size
    assert hashlib.sha256(was.encode("utf-8")).hexdigest() == digest
    assert sum(line.startswith(opening) for line in text.splitlines()) == 1
    for words in ("Purpose: the 12.13 bullet on the rule by which `Regenerate` leaves out a README line it has already "
                  "run (12 v1.828, row DOC69b), word for word but for its quoted comment sentence's `DESIGN.md "
                  + OLD_SECTION + "`, now `DESIGN.md 12.34` as in the workflow's top comment, so 12.13 has room for the "
                  "rows that edit it.",
                  "Its class is workflow, with 12.13's cap (the 12 Caps bullet).",
                  "A reference to the rule as 12.13 in this file, a test or the workflow names it here; the rest of "
                  "`Regenerate` stays 12.13's."):
        assert words in body[0], words
    # 12.13 points to it in one bullet, in its place, after the LiveCodeBench cascades bullet and before README's.
    assert workflow_body.count(REPEATED_LINE_POINTER) == 1
    at = workflow_body.index(REPEATED_LINE_POINTER)
    assert workflow_body[at - 1].startswith("- LiveCodeBench cascades are rerun (v1.559, row ESC3i): ")
    assert workflow_body[at + 1].startswith("- README: the evidence section's opening paragraph (12.8) ")
    # Each 12.13 reference to it names 12.34.
    joined = "\n".join(workflow_body)
    for words, times in (("each block without its install line and without a line the 12.34 rule leaves out (v1.215)", 1),
                         ("(13.17) without its install line or the line the 12.34 rule leaves out, then (v1.489)", 1),
                         ("whose converter line the 12.34 rule leaves out (history: CHANGELOG.md v1.", 2),
                         ("whose converter line, the 12.23 one, the 12.34 rule leaves out;", 1),
                         ("(v1.397 to v1.561, v1.825, v1.861, v1.868, v1.915, v1.921; by the 12.34 rule; one `bash` "
                          "block", 1)):  # v1.868, v1.915, v1.921
        assert joined.count(words) == times, words
    workflow = (ROOT / ".github" / "workflows" / "evidence.yml").read_text(encoding="utf-8")
    assert workflow.count("# between them names one of its files except to read it (DESIGN.md 12.34).\n") == 1
    # 12.13 is at least 1,500 bytes under its cap, 12.34 under the same cap, a workflow subsection.
    sizes = dict(measure(text)[1])
    assert CLASS["12.34"] == CLASS["12.13"] == "workflow"
    assert sizes["12.13"] <= CAPS["workflow"] - 1_500 and sizes["12.34"] <= CAPS["workflow"]
    # No script, test, note, workflow, README or DESIGN.md line names the rule by its old place (CHANGELOG.md lines
    # are history and stay).
    files = [ROOT / "DESIGN.md", ROOT / "README.md"] + sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    for folder in ("evidence", "model_routing", "research", "tests"):
        files += sorted(path for path in (ROOT / folder).rglob("*") if path.suffix in (".py", ".md"))
    texts = {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8") for path in files}
    assert "tests/test_evidence_workflow.py" in texts and ".github/workflows/evidence.yml" in texts and len(texts) > 100
    for stale in REPEATED_LINE_STALE:
        assert not [name for name, content in texts.items() if stale in content], stale


def test_the_repeated_line_stale_forms_catch_each_old_reference():
    # Each stale form matches a reference it replaced, as it read at v1.827, and none a 12.13 reference that stays.
    for old in ("and without a line the repeated-line " + "bullet below leaves out (v1.215), then",
                "whose converter line, the 12.23 one, the repeated-line " + "bullet below leaves out;",
                "(v1.397 to v1.561, v1.825; by the repeated-line " + "rule above; one `bash` block",
                "# between them names one of its files except to read it (DESIGN.md " + OLD_SECTION + ").",
                "the 12.23 converter line those lines already ran (DESIGN " + OLD_SECTION + ",",
                "# The " + OLD_SECTION + " count of the lines it takes from `## Regenerate` blocks, and how many it runs"):
        assert [stale for stale in REPEATED_LINE_STALE if stale in old], old
    for kept in ("# (DESIGN.md " + OLD_SECTION + ").", "# evidence extra (DESIGN.md " + OLD_SECTION + ").",
                 "# download is retried by rerunning the job (DESIGN.md " + OLD_SECTION + ").",
                 "# The runner is pinned to the ubuntu-24.04 image (2026-11-06, DESIGN.md " + OLD_SECTION + "): GitHub",
                 "by the retry rule above (v1.560, row ESC3t)"):
        assert not [stale for stale in REPEATED_LINE_STALE if stale in kept], kept


def test_the_changelog_holds_v1_828_and_its_clause_left_the_status_line():
    # v1.828 (row DOC69b): the CHANGELOG line under DOC24's 600 bytes, and the Status clause, which pushed v1.823's
    # out; from v1.829 (row DOC69c) v1.829's line ended the file and its clause led; named
    # test_the_changelog_holds_v1_828_and_the_status_line_keeps_its_clause until v1.833 (row CI39), whose clause
    # pushed v1.828's out of the line
    # one further from the end from v1.830 (row T102), whose CHANGELOG line ends the file
    # one further from the end from v1.831 (row T103), whose CHANGELOG line ends the file
    # one further from the end from v1.832 (row E28d), whose CHANGELOG line ends the file
    # one further from the end from v1.833 (row CI39), whose CHANGELOG line ends the file
    # one further from the end from v1.834 (row T104), whose CHANGELOG line ends the file
    # one further from the end from v1.835 (row T105), whose CHANGELOG line ends the file
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-348]
    assert last.startswith("- v1.828 (2026-12-06): docs and tests (12, 12.13, 12.34, row DOC69b, review iter-729 "
                           "nit 2). ")
    assert ("DESIGN 12.13's repeated-line bullet (v1.215 to v1.827) moves to 12.34, a workflow subsection with 12.13's "
            "cap, which raises the `## 12.` total by 25,000 to 500,000, word for word but for its quoted comment "
            "sentence, whose `DESIGN.md " + OLD_SECTION + "` the workflow's top comment now gives as `DESIGN.md "
            "12.34`;") in last
    assert last.endswith(" No package module, results file or README byte changes.")
    assert len(last.encode("utf-8")) <= 600 and last.isascii()
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1175, 2026-12-30 (v1.1175, ")
    # from v1.833 (row CI39), whose clause pushed v1.828's off the line, v1.829's ended it; from v1.834 (row T104),
    # whose clause pushed v1.829's off, v1.830's ended it; from v1.835 (row T105), whose clause pushed v1.830's off,
    # v1.831's ended it; from v1.836 (row HEALTH1a), whose clause pushed v1.831's off, v1.832's ended it; from v1.837
    # (row T107), whose clause pushed v1.832's off, v1.833's ended it; from v1.838 (row T108), whose clause pushed
    # v1.833's off, v1.834's ended it; from v1.839 (row HEALTH1b), whose clause pushed v1.834's off, v1.835's ended
    # it; from v1.840 (row HEALTH1c), whose clause pushed v1.835's off, v1.836's ends it
    assert "; v1.828, " not in status and "12.13 has room (row DOC69b)" not in status
    # from v1.841 (row T109), whose clause pushed v1.836's off, v1.837's ends it
    # from v1.843 (row T110), whose clause pushed v1.838's off, v1.839's ends it
    # from v1.844 (row E28e), whose clause pushed v1.839's off, v1.840's ends it; from v1.845 (row T111) v1.841's;
    # from v1.846 (row CI25) v1.842's; from v1.847 (row T112) v1.843's; from v1.848 (row T113) v1.844's; from
    # v1.849 (row T114) v1.845's; from v1.850 (row DOC70) v1.846's
    # from v1.851 (row T115), whose clause pushed v1.846's off, v1.847's ends it
    # from v1.852 (row T116), whose clause pushed v1.847's off, v1.848's ends it
    # from v1.853 (row T117), whose clause pushed v1.848's off, v1.849's ends it
    # from v1.854 (row E28f), whose clause pushed v1.849's off, v1.850's ends it
    # from v1.855 (row T119), whose clause pushed v1.850's off, v1.851's ends it
    # from v1.856 (row T120), whose clause pushed v1.851's off, v1.852's ends it
    # from v1.857 (row E29a), whose clause pushed v1.852's off, v1.853's ends it
    # from v1.858 (row E29b), whose clause pushed v1.853's off, v1.854's ends it
    # from v1.859 (row T121), whose clause pushed v1.854's off, v1.855's ends it
    # from v1.860 (row T122), whose clause pushed v1.855's off, v1.856's ends it
    # from v1.861 (row E29c), whose clause pushed v1.856's off, v1.857's ends it
    # from v1.862 (row DOC71), whose clause pushed v1.857's off, v1.858's ends it
    # from v1.863 (row E30a), whose clause pushed v1.858's off, v1.859's ends it
    # from v1.864 (row T124), whose clause pushed v1.859's off, v1.860's ends it
    # from v1.865 (row DOC75), whose clause pushed v1.860's off, v1.861's ends it
    # from v1.866 (row T125), whose clause pushed v1.861's off, v1.862's ends it
    # from v1.867 (row E30b), whose clause pushed v1.862's off, v1.863's ends it
    # from v1.868 (row E30c), whose clause pushed v1.863's off, v1.864's ends it
    # from v1.869 (row DOC72), whose clause pushed v1.864's off, v1.865's ends it
    # from v1.870 (row DOC73), whose clause pushed v1.865's off, v1.866's ends it
    # from v1.871 (row HEALTH2), whose clause pushed v1.866's off, v1.867's ends it
    # from v1.872 (row DOC76), whose clause pushed v1.867's off, v1.868's ends it
    # from v1.873 (row BUDGET7a), whose clause pushed v1.868's off, v1.869's ends it
    # from v1.874 (row T126), whose clause pushed v1.869's off, v1.870's ends it
    # from v1.912 (row ENSEMBLE1b), whose clause pushed v1.907's off, v1.908's ends it
    assert status.endswith("`10**400` trials where they ended in `OverflowError` "
                           "(row PROCOVF1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "; v1.823, " not in status


# --- the Results at a glance rule out of 12.8 (DESIGN 12 v1.829, row DOC69c) ----------------------------------

GLANCE_HEADING = ("### 12.35 Results at a glance in the README evidence section (`README.md`, v1.23; out of 12.8 "
                  "v1.829)")
# The bullet as 12.8 held it at v1.828 (1ddc891): its opening, UTF-8 bytes and sha256, so a word changed in the move
# fails.
GLANCE_BULLET = ("- Results at a glance (v1.23): ", 4636,
                 "56d718cb482d01dfaa5a70090bf71f9ca2be3eca8953a688f246fc04f5770ba6")
GLANCE_POINTER = ('- Results at a glance (v1.23 to v1.828): the rule for what follows the opening paragraph before the first `###`, with its tests, is 12.35 (out of 12.8 v1.829, row DOC69c)')
OLD_PLACE_8 = "12" + ".8"
# A reference to the moved bullet by its old place, built here from parts so this file holds none of them: the
# docstrings and comments that cited it or a clause only it holds (tau2-bench v1.55, LiveCodeBench v1.65, the v1.40
# claim) by its old place, 13.15's place of its README paragraph in the order the bullet sets, and the 12.15, 12.17
# and 12.24 lines that named the glance bullet of tau2-bench, LiveCodeBench or the registry pair as 12.8's (review
# iter-733 must-fix 1 and should-fix 1). A test that reads the bullet's sentence from 12.8 fails on its own, as 12.8
# no longer holds it, so the bare 12.8 section read is no stale form (review iter-733 should-fix 2).
GLANCE_STALE = ("(DESIGN " + OLD_PLACE_8 + ", v1.23)", "(DESIGN " + OLD_PLACE_8 + "), written before",
                "the sixth and last before the first `###` (" + OLD_PLACE_8 + ")",
                '"""v1.55 (DESIGN ' + OLD_PLACE_8 + '): no routed row', '"""v1.65 (DESIGN ' + OLD_PLACE_8 + '): no cost recorded',
                "# v1.40 (DESIGN " + OLD_PLACE_8 + "): the claim", "its at-a-glance bullet (" + OLD_PLACE_8 + ")",
                "Its Results at a glance bullet, its label in the opening and the workflow sentence are "
                + OLD_PLACE_8 + "'s", "its at-a-glance bullet and the 12.13 workflow lines, specified in " + OLD_PLACE_8
                + " and 12.13")


def test_12_35_holds_the_glance_bullet_of_12_8_and_12_8_a_pointer_in_its_place():
    text = DESIGN.read_text(encoding="utf-8")
    body, readme_body = subsection_body(text, "12.35"), subsection_body(text, "12.8")
    assert [line for line in text.splitlines() if line.startswith("### 12.35 ")] == [GLANCE_HEADING]
    # A Purpose line, the bullet, then the blank line before the next heading; 12.35 was the last subsection of 12
    # until v1.865 (row DOC75), whose 12.36 follows it
    assert len(body) == 3 and body[0].startswith("Purpose: ") and body[2] == ""
    assert text.split("\n### 12.35 ", 1)[1].split("\n", 4)[4].startswith("### 12.36 ")
    opening, size, digest = GLANCE_BULLET
    assert body[1].startswith(opening) and len(body[1].encode("utf-8")) == size
    assert hashlib.sha256(body[1].encode("utf-8")).hexdigest() == digest
    assert sum(line.startswith(opening) for line in text.splitlines()) == 1
    for words in ("Purpose: the 12.8 bullet on what follows the README evidence section's opening paragraph before "
                  "its first `###`, the Results at a glance list and the paragraphs after it (12 v1.829, row DOC69c), "
                  "word for word, so 12.8 has room under its v1.344 ceiling for the rows that edit it.",
                  "Its class is README evidence, with 12.8's cap (the 12 Caps bullet).",
                  "A reference to the bullet as 12.8 in this file or a test names it here; a subsection's own glance "
                  "bullet, where its 12.8 bullet has one, stays 12.8's."):  # review iter-733 nit 2
        assert words in body[0], words
    # 12.8 points to it in one bullet, in its place, after the source-lines bullet and before the RouterBench tables.
    assert readme_body.count(GLANCE_POINTER) == 1
    at = readme_body.index(GLANCE_POINTER)
    assert readme_body[at - 1].startswith("- Each subsection links the dataset page ")
    assert readme_body[at + 1].startswith("- RouterBench tables, from the committed ")
    assert not [line for line in readme_body if "(v1.23)" in line]
    # 12.8 is at least 1,000 bytes under its v1.344 ceiling for 0 PENDING names, the ceiling unchanged; 12.35 is
    # under the README evidence cap, 12.8's class.
    assert PENDING_12_8 == {} and DESIGN_12_8_CEILINGS[0] == 49_097
    assert design_12_8(text) <= DESIGN_12_8_CEILINGS[0] - 1_000
    sizes = dict(measure(text)[1])
    assert CLASS["12.35"] == CLASS["12.8"] == "README evidence" and sizes["12.35"] <= CAPS["README evidence"]
    # No script, test, note, workflow, README or DESIGN.md line names the bullet by its old place (CHANGELOG.md lines
    # are history and stay).
    files = [ROOT / "DESIGN.md", ROOT / "README.md"] + sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    for folder in ("evidence", "model_routing", "research", "tests"):
        files += sorted(path for path in (ROOT / folder).rglob("*") if path.suffix in (".py", ".md"))
    texts = {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8") for path in files}
    assert "tests/test_evidence_at_a_glance.py" in texts and len(texts) > 100
    for stale in GLANCE_STALE:
        assert not [name for name, content in texts.items() if stale in content], stale


def test_the_glance_stale_forms_catch_each_old_reference():
    # Each stale form matches a reference it replaced, as it read at v1.828, and none a 12.8 reference that stays.
    for old in ('    """GitHub\'s anchor for a heading (DESIGN ' + OLD_PLACE_8 + ', v1.23)."""',
                '"""v1.23 README evidence at a glance (DESIGN ' + OLD_PLACE_8 + '), written before the README list.',
                "with one more paragraph, the sixth and last before the first `###` (" + OLD_PLACE_8 + "), built from",
                '    """v1.55 (DESIGN ' + OLD_PLACE_8 + '): no routed row beats a single agent on both counts',
                '    """v1.65 (DESIGN ' + OLD_PLACE_8 + '): no cost recorded, so cost_blind only;',
                "    # v1.40 (DESIGN " + OLD_PLACE_8 + "): the claim is made on the points with inline work",
                "the README `### tau2-bench` subsection and its at-a-glance bullet (" + OLD_PLACE_8 + "), and the",
                "Its Results at a glance bullet, its label in the opening and the workflow sentence are " + OLD_PLACE_8
                + "'s.",
                "its at-a-glance bullet and the 12.13 workflow lines, specified in " + OLD_PLACE_8 + " and 12.13 by v1.65 "
                "and added by v1.66;"):
        assert [stale for stale in GLANCE_STALE if stale in old], old
    for kept in ("its at-a-glance bullet (" + OLD_PLACE_8 + ", v1.164)",
                 "the README subsection and its at-a-glance bullet (" + OLD_PLACE_8 + ", row E20e)",
                 "(1) The " + OLD_PLACE_8 + " Results at a glance bullet ends",
                 "From v1.65 (DESIGN " + OLD_PLACE_8 + ") the README `### LiveCodeBench` subsection is checked against",
                 "the README subsection and the 12.13 workflow lines, specified in " + OLD_PLACE_8 + " and 12.13 by v1.65",
                 '    """v1.164 (DESIGN ' + OLD_PLACE_8 + '): cost_blind has one held-out success at every bar',
                 '    """v1.296 (DESIGN ' + OLD_PLACE_8 + '): at the lowest bar cost_effective reaches',
                 '    [start] = [i for i, x in enumerate(lines) if x.startswith("### ' + OLD_PLACE_8 + ' ")]',
                 '    section = text.split("\\n### ' + OLD_PLACE_8 + ' ", 1)[1].split("\\n### ", 1)[0]'):
        assert not [stale for stale in GLANCE_STALE if stale in kept], kept


CUT_12_8_V1_832 = len("all but RouterBench, and the count of results files those commands write (12.13), and says "
                      "why RouterBench is left out") - len("RouterBench too from v1.832 (row E28d), and the count of "
                      "results files those commands write (12.13)")  # v1.832 (row E28d)


def test_the_changelog_holds_v1_829_and_its_clause_left_the_status_line():
    # v1.829 (row DOC69c): the CHANGELOG line under DOC24's 600 bytes, and the Status clause, which pushed v1.824's
    # out; named test_the_changelog_ends_with_v1_829_and_the_status_line_leads_with_it until v1.830 (row T102), whose
    # CHANGELOG line follows it and whose Status clause leads; named
    # test_the_changelog_holds_v1_829_and_the_status_line_keeps_its_clause until v1.834 (row T104), whose clause
    # pushed v1.829's out of the line
    # one further from the end from v1.830 (row T102), whose CHANGELOG line ends the file
    # one further from the end from v1.831 (row T103), whose CHANGELOG line ends the file
    # one further from the end from v1.832 (row E28d), whose CHANGELOG line ends the file
    # one further from the end from v1.833 (row CI39), whose CHANGELOG line ends the file
    # one further from the end from v1.834 (row T104), whose CHANGELOG line ends the file
    # one further from the end from v1.835 (row T105), whose CHANGELOG line ends the file
    # one further from the end from v1.836 (row HEALTH1a), whose CHANGELOG line ends the file
    # one further from the end from v1.837 (row T107), whose CHANGELOG line ends the file
    # one further from the end from v1.838 (row T108), whose CHANGELOG line ends the file
    # one further from the end from v1.839 (row HEALTH1b), whose CHANGELOG line ends the file
    # one further from the end from v1.840 (row HEALTH1c), whose CHANGELOG line ends the file
    # one further from the end from v1.841 (row T109), whose CHANGELOG line ends the file
    # one further from the end from v1.842 (row CI40), whose CHANGELOG line ends the file
    # one further from the end from v1.843 (row T110), whose CHANGELOG line ends the file
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-347]
    assert last.startswith("- v1.829 (2026-12-06): docs and tests (12, 12.8, 12.35, row DOC69c, review iter-729 "
                           "nit 2). ")
    assert ("DESIGN 12.8's Results at a glance bullet (v1.23 to v1.828) moves word for word to 12.35, a README evidence "
            "subsection with 12.8's cap, which raises the `## 12.` total by 50,000 to 550,000, so 12.8 is ") in last
    text = DESIGN.read_text(encoding="utf-8")
    # from v1.832 (row E28d), whose README bullet names RouterBench among the reruns and drops why it was left out,
    # CUT_12_8_V1_832 bytes fewer than v1.829's 12.8
    was = design_12_8(text) + CUT_12_8_V1_832
    assert (f"so 12.8 is {was:,} bytes, {DESIGN_12_8_CEILINGS[0] - was:,} under its v1.344 "
            f"ceiling of {DESIGN_12_8_CEILINGS[0]:,}; ") in last
    assert last.endswith(" No package module, results file or README byte changes.")
    assert len(last.encode("utf-8")) <= 600 and last.isascii()
    status = next(x for x in text.split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1175, 2026-12-30 (v1.1175, ")
    # from v1.833 (row CI39), whose clause pushed v1.828's off the line, v1.829's clause ended it; from v1.834 (row
    # T104), whose clause pushed v1.829's off, v1.830's ended it; the oldest clause kept ends it (v1.891's at
    # v1.895, row T134)
    assert "; v1.829, " not in status and "12.8 has room (row DOC69c)" not in status
    assert status.endswith("(row PROCOVF1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "; v1.824, " not in status and "; v1.828, " not in status


# --- the RouterBench outage replay out of 12.33 (DESIGN 12 v1.865, row DOC75) ---------------------------------------

OUTAGE_HEADING = ("### 12.36 RouterBench outage results (`evidence/routerbench/outage.json`, v1.863; out of 12.33 "
                  "v1.865)")
# The bullet as 12.33 held it at v1.864 (2891c36): its opening, UTF-8 bytes and sha256, so a word changed in the move
# fails.
OUTAGE_BULLET = ("- Outage replay (v1.863, row E30a; Harvey, ", 1551,
                 "064b8c1c188a783171532ba9d21fc41bddcd223749cded88a5e9754391e6af93")
OUTAGE_POINTER = ("- Outage replay (v1.863 and v1.864): RouterBench's held-out prompts replayed while their most-used "
                  "model is down, `evidence/routerbench/outage.py` and its committed `outage.json`, is 12.36 (out of "
                  "12.33 v1.865, row DOC75)")
OLD_PLACE_33 = "12" + ".33"
# A reference to the moved bullet by its old place, built here from parts so this file holds none of them: the
# script's and the test file's docstrings cited it with its version, and two outage tests named it in their names.
# The version forms are bare, the old place then v1.863 or v1.864, as DESIGN cites a bullet and as 12.36's Purpose
# line names it, so they also catch the `DESIGN `-prefixed citations, the forms until v1.866 (row T125, review
# iter-773 should-fix 1). 12.33's own references (the rate-limit script and tests, `_design_12_33` in the rate-limit
# tests, the pointer and 12.36's heading, which name v1.865) stay.
OUTAGE_STALE = (OLD_PLACE_33 + " v1.863", OLD_PLACE_33 + " v1.864",
                "test_design_" + OLD_PLACE_33.replace(".", "_") + "_ends_with_the_outage_bullet",
                "test_design_" + OLD_PLACE_33.replace(".", "_") + "_s_outage_bullet")


def test_12_36_holds_the_outage_bullet_of_12_33_word_for_word_and_12_33_a_pointer_in_its_place():
    text = DESIGN.read_text(encoding="utf-8")
    body, rate_body = subsection_body(text, "12.36"), subsection_body(text, "12.33")
    assert [line for line in text.splitlines() if line.startswith("### 12.36 ")] == [OUTAGE_HEADING]
    # A Purpose line, the bullet, then the blank line before the next heading; 12.36 was the last subsection of 12
    # until v1.903 (row DOC49), whose 12.37 follows it. From v1.867 (row E30b) the table bullet follows the moved one,
    # so the next heading is a line further on.
    assert len(body) == 4 and body[0].startswith("Purpose: ") and body[3] == ""
    assert body[2].startswith("- Outage table (v1.867, row E30b): ")
    assert text.split("\n### 12.36 ", 1)[1].split("\n", 5)[5].startswith("### 12.37 ")
    opening, size, digest = OUTAGE_BULLET
    assert body[1].startswith(opening) and len(body[1].encode("utf-8")) == size
    assert hashlib.sha256(body[1].encode("utf-8")).hexdigest() == digest
    assert sum(line.startswith(opening) for line in text.splitlines()) == 1
    for words in ("Purpose: the 12.33 bullet on RouterBench's held-out prompts replayed while their most-used model is "
                  "down, the script with its committed file (12 v1.865, row DOC75), word for word, so the rows that "
                  "add its table and reading (E30b) and its workflow step (E30c) have room.",
                  "Its class is routing results, with 12.33's cap (the 12 Caps bullet).",
                  "A reference to it as 12.33 with v1.863 or v1.864, in this file, a test, a script or a results note, "
                  "names it here; the rate-limit bullets (v1.822 to v1.856) stay 12.33's."):
        assert body[0].count(words) == 1, words
    # 12.33 points to it in one bullet in its place, its last, after the workers bullet.
    assert [line for line in rate_body if line.startswith("- Outage replay")] == [OUTAGE_POINTER]
    assert rate_body[-2:] == [OUTAGE_POINTER, ""]
    assert rate_body[-3].startswith("- Rate-limit workers (v1.854, row E28f, ")
    sizes = dict(measure(text)[1])
    assert CLASS["12.36"] == CLASS["12.33"] == "routing results" and len(CLASS) == 56  # 55 before 12.37 (v1.903), 54 before 12.36 (v1.865)
    # 12.33 was 14,903 bytes at v1.864 and is 13,573 at v1.865: it loses the bullet and its newline and gains the
    # pointer and its newline
    assert 14_903 - (size + 1) + len(OUTAGE_POINTER.encode("utf-8")) + 1 == 13_573
    # 12.33 is held to its cap, not 1,400 bytes under it, which until v1.866 (row T125, review iter-773 nit 1) left it
    # 27 bytes to grow: the room the move made is 12.36's, for the outage table and reading (E30b) and its workflow
    # step (E30c), not 12.33's
    assert sizes["12.33"] <= CAPS["routing results"] and sizes["12.36"] <= CAPS["routing results"]
    # No script, test, note, workflow, README or DESIGN.md line names the moved bullet by its old place (CHANGELOG.md
    # lines and the Status line's clauses are history and stay).
    files = [ROOT / "DESIGN.md", ROOT / "README.md"] + sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    for folder in ("evidence", "model_routing", "research", "tests"):
        files += sorted(path for path in (ROOT / folder).rglob("*") if path.suffix in (".py", ".md"))
    texts = {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8") for path in files}
    assert "evidence/routerbench/outage.py" in texts and "tests/test_evidence_routerbench_outage.py" in texts
    texts["DESIGN.md"] = text
    for stale in OUTAGE_STALE:
        assert not [name for name, body_text in texts.items() if stale in body_text], stale
    # The places that named it now name 12.36.
    for name, words in (("evidence/routerbench/outage.py", "executor's health rule (DESIGN 12.36 v1.863)."),
                        ("tests/test_evidence_routerbench_outage.py", '"""DESIGN 12.36 v1.863 (row E30a): '),
                        ("tests/test_evidence_routerbench_outage.py",
                         "def test_design_12_36_opens_with_the_outage_bullet():"),  # ends_with until v1.867 (E30b)
                        ("tests/test_evidence_routerbench_outage.py",
                         "def test_design_12_36_s_outage_bullet_states_v1_864s_loader_check_cost_and_hand_blocks():")):
        assert texts[name].count(words) == 1, (name, words)


def test_the_outage_stale_forms_catch_each_old_reference():
    # Each stale form matches the reference it replaced, as it read at v1.864 (review the move, not the words), and,
    # from v1.866 (row T125, review iter-773 nit 2), a cross-reference in DESIGN's own form for each version, as a
    # later line might cite the bullet; every form catches at least one of them, so none is dead.
    old_test = "test_design_" + OLD_PLACE_33.replace(".", "_")
    olds = ('"""DESIGN ' + OLD_PLACE_33 + " v1.863 (row E30a): RouterBench's held-out prompts",
            "executor's health rule (DESIGN " + OLD_PLACE_33 + " v1.863).",
            "def " + old_test + "_ends_with_the_outage_bullet():",
            "def " + old_test + "_s_outage_bullet_states_v1_864s_loader_check_cost_and_hand_blocks():",
            "RouterBench's outage replay (" + OLD_PLACE_33 + " v1.863) fails the most-used model over the middle half",
            "the outage script's loader check (" + OLD_PLACE_33 + " v1.864) resolves both paths")
    for old in olds:
        assert [stale for stale in OUTAGE_STALE if stale in old], old
    for stale in OUTAGE_STALE:
        assert [old for old in olds if stale in old], stale
    # and none matches a reference that stays 12.33's: the move's own version names 12.33 in the pointer and in
    # 12.36's heading, and 12.36's Purpose line names the old place with the words between
    pointer_ref, heading_ref = "(out of " + OLD_PLACE_33 + " v1.865, row DOC75)", "; out of " + OLD_PLACE_33 + " v1.865)"
    assert OUTAGE_POINTER.endswith(pointer_ref) and OUTAGE_HEADING.endswith(heading_ref)
    for kept in ("through the executor under a request limit (DESIGN " + OLD_PLACE_33 + " v1.822).",
                 '"""DESIGN ' + OLD_PLACE_33 + " v1.822 (row E28a): ",
                 "``evidence/routerbench/rate_limits.py``'s (DESIGN " + OLD_PLACE_33 + " v1.822), loaded by file path",
                 "def _design_" + OLD_PLACE_33.replace(".", "_") + "():",
                 "def test_design_" + OLD_PLACE_33.replace(".", "_") + "_states_v1_854s_workers_bullet():",
                 pointer_ref, heading_ref,
                 "A reference to it as " + OLD_PLACE_33 + " with v1.863 or v1.864, in this file, a test, a script or a "
                 "results note, names it here"):
        assert not [stale for stale in OUTAGE_STALE if stale in kept], kept


def test_the_changelog_holds_v1_866_and_its_clause_left_the_status_line():
    # ..._ends_the_status_line until v1.871 (row HEALTH2), whose clause pushed this one off
    # named test_the_changelog_ends_with_v1_866_and_the_status_line_leads_with_it until v1.867 (row E30b), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.870 (row DOC73), whose
    # clause pushed v1.865's off, so this one ended the line
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-310]
    assert last.startswith("- v1.866 (2026-12-08): tests (12.33, 12.36, row T125, review iter-773 should-fix 1 and "
                           "nits 1 to 3). ")
    for words in ("tests/test_design_budget.py's outage stale-form scan names 12.33 then v1.863 or v1.864 alone, which "
                  "also covers the `DESIGN `-prefixed forms it replaces,",
                  "and its catch test shows each form catching a reference and none a kept 12.33 one;",
                  "the move test holds 12.33 to its cap, the move's room being 12.36's,",
                  "and a rate-limit test comment no longer calls 12.33 the last subsection of 12."):
        assert last.count(words) == 1, words
    assert last.endswith(" DESIGN changes only in its Status line; no package module, results file, README byte or "
                         "workflow changes.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.866 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1175, 2026-12-30 (v1.1175, ")
    assert "; v1.866, " not in status and "(row T125)" not in status  # from v1.871 (row HEALTH2)
    assert "; v1.865, " not in status  # from v1.870 (row DOC73)
    # v1.866's clause pushed v1.861's off, and v1.867's (row E30b) v1.862's, so v1.863's then ended the line; the
    # oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert status.count("; v1.") == 4 and "; v1.861, " not in status and "; v1.862, " not in status
    assert status.isascii()
    assert status.endswith(" (row PROCOVF1); earlier versions are in CHANGELOG.md)")


def test_the_changelog_holds_v1_865_and_its_clause_left_the_status_line():
    # ..._ends_the_status_line until v1.870 (row DOC73), whose clause pushed this one off
    # ..._comes_third_in_the_status_line until v1.869 (row DOC72), whose clause pushed v1.864's off
    # named test_the_changelog_ends_with_v1_865_and_the_status_line_leads_with_it until v1.866 (row T125), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.867 (row E30b)
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-311]
    assert last.startswith("- v1.865 (2026-12-08): docs and tests (12, 12.33, 12.36, row DOC75). ")
    for words in ("DESIGN 12.33's outage-replay bullet (v1.863 and v1.864) moves word for word to 12.36, a routing "
                  "results subsection with 12.33's cap, which raises the `## 12.` total by 15,000 to 565,000,",
                  "and 12.33 keeps a one-line pointer in its place, so rows E30b and E30c have room.",
                  "Each reference to the bullet as 12.33 names 12.36, in outage.py's docstring too;"):
        assert last.count(words) == 1, words
    assert last.endswith("; no package module, results file, README byte or workflow changes.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.865 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1175, 2026-12-30 (v1.1175, ")
    assert "; v1.865, " not in status and "so the outage table and reading have room (row DOC75)" not in status
    assert "; v1.864, " not in status  # from v1.869 (row DOC72)
    # v1.865's clause pushed v1.860's off, v1.866's (row T125) v1.861's and v1.867's (row E30b) v1.862's, so v1.863's
    # then ended the line; the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert status.count("; v1.") == 4 and "; v1.860, " not in status and "; v1.861, " not in status
    assert "; v1.862, " not in status
    assert status.isascii()
    assert status.endswith(" (row PROCOVF1); earlier versions are in CHANGELOG.md)")


# --- the evaluator's reasons, readings and history out of 12.3 (DESIGN 12 v1.903, row DOC49) -------------------------

READING_HEADING = "### 12.37 Reasons, readings and history of the evaluator (`evaluate`, 12.3; out of 12.3 v1.903)"
# The three whole lines as 12.3 held them at v1.902 (7e3a0dd): opening, UTF-8 bytes and sha256, so a word changed in
# the move fails; each is a 12.37 line as it was.
READING_LINES = (
    ("- The empty-split rule is deliberately strict: ", 262,
     "0c2a3e99eea605b8dd41cbd61e740886c028d5b598a9b47a730e1531bf3cbf61"),
    ("- Granularity: in `summary`, ", 337, "bf84342aa1c58fe2d59c37fcbbdfe01aab68c34b6bcd5c40d18ea080a5439f3b"),
    ("  - Reading them: a slice is calibrated on its own items only, ", 303,
     "88bbeca8777061c7a787f20c4b66bf73b4712ae37cf90b9b3087add696c59ffe"),
)
# The clauses on what a rule replaced, each with the 12.3 text that led it at v1.902 and the label of its 12.37
# sub-bullet; the v1.263 one by opening, bytes and sha256, as it is 488 bytes.
READING_CLAUSES = (
    ("(v1.261; ", "before it `True` passed as 1 and a float such as 2.5 was taken", "`min_samples`: "),
    ("(v1.261; ", "before it a string or `None` raised `TypeError`", "`confidence`: "),
    ("(v1.261; ", "before it the last of them replaced the others, so Outcomes given to `evaluate` without "
                  "`outcomes_from_rows` were never checked for a repeat", "a repeated (task, item, model): "),
    (", ", "where the v1.134 code made 2M + 3 and 2M + 4 per cell", ""),
    (". ", "Every cell, summary row and per-task row is the v1.134 one bit for bit", ""),
)
REGISTRY_CLAUSE = ("before it each model was priced at its mean times 1,000,000 ", 488,
                   "ed049a55ecce91c9bc70fc7e60b04518ef716e9bb772c63228ab8d4ebdf856cf")
READING_POINTER = ("- Reasons, readings and history (v1.903, row DOC49): why the empty-split rule is strict, what "
                   "`summary`'s rates weigh, how to read a slice, and what the v1.261 checks, the v1.263 registry and "
                   "the v1.135 sums replaced, are 12.37")
READING_PARENTS = ("- Checks (v1.261), what three of them replaced:", "- `routed` (v1.263), what its registry replaced:",
                   "- v1.135, computed once per split, against the v1.134 code:", "- v1.514 slices (row STRAT2):")
# v1.911 (row DOC90, review iter-846 should-fix 4): 12.3's v1.910 Why sub-bullet as it was at v1.910 (f1676fa), by
# bytes and sha256, which moves to 12.37 under a bullet naming its 12.3 bullet, its ceiling scoped to picking a
# member's own answer; 12.3 keeps a pointer in its place
PANEL_WHY_V1_910 = ("  - Why: OpenRouter's budget panel came within 1% of the best single model at half its cost ",
                    341, "296ba1f60f3c97fc90739c65ba22c2ec4f15f9cea526b1cfc19ac23ff79b1e7b")
PANEL_CEILING = ("so it is a ceiling, never a panel to deploy.",
                 "so it is a ceiling on picking a member's own answer, which a fused answer can beat (v1.911, row "
                 "DOC90), never a panel to deploy.")
PANEL_PARENT = "- v1.910 panel bound (row ENSEMBLE1a):"
PANEL_POINTER = "  - Why: 12.37 (v1.911, row DOC90)"
OLD_PLACE_3 = "12" + ".3"
# A reference to a moved item by its old place: the old place, then within 60 characters a word of one moved item
# (its label or a phrase only it holds), or that word, then the old place. Built from parts, so this file holds none.
# The Reading the numbers bullet stays 12.3's, and so do the empty-split rule itself (12.6 cites
# `12.3's empty-split rule`) and the v1.263 registry rule (two research tests cite `12.3's registry` beside the
# one-ulp case), so none of those forms is stale. From row T140 (review iter-829 should-fix 1) the words also hold
# `v1.134` bare, `looser Wilson bound`, `before it` and `rule is strict`, and the lower-case granularity forms name the
# bullet or the note, since a bare lower-case `granularity` would match this file's docstring and the v1.903 CHANGELOG
# words, which name the move; a word ending in a digit must not run on into a longer number (`v1.134` is not `v1.1340`).
READING_WORDS = ("Granularity", "granularity bullet", "granularity note", "deliberately strict", "rule is strict",
                 "Reading them", "v1.134", "one-token task", "passed as 1", "raised `TypeError`",
                 "never checked for a repeat", "looser Wilson bound", "before it")
READING_ALTERNATIVES = "|".join(re.escape(w) + (r"(?!\d)" if w[-1].isdigit() else "") for w in READING_WORDS)
READING_STALE = re.compile(r"(?<![\d.])" + re.escape(OLD_PLACE_3) + r"(?![\d])[^\n]{0,60}?(?:" + READING_ALTERNATIVES
                           + r")|(?:" + READING_ALTERNATIVES + r")[^\n]{0,60}?(?<![\d.])" + re.escape(OLD_PLACE_3)
                           + r"(?![\d])")


def test_12_37_holds_12_3_s_reasons_readings_and_history_word_for_word_and_12_3_a_pointer():
    text = DESIGN.read_text(encoding="utf-8")
    body, contract = subsection_body(text, "12.37"), subsection_body(text, "12.3")
    assert [line for line in text.splitlines() if line.startswith("### 12.37 ")] == [READING_HEADING]
    # A Purpose line, thirteen item lines (fifteen from v1.911, row DOC90), then the blank line before `## 13.`; 12.37
    # is the last subsection of 12.
    assert len(body) == 17 and body[0].startswith("Purpose: ") and body[16] == ""
    assert text.split("\n### 12.37 ", 1)[1].split("\n", 18)[18].startswith("## 13. ")
    for words in ("Purpose: the items of 12.3 that state no part of `evaluate`'s contract (12 v1.903, row DOC49),",
                  "word for word, in their 12.3 order, each clause under a bullet naming its 12.3 bullet,",
                  "Its class is contract, with 12.3's cap (the 12 Caps bullet).",
                  "the rules they explain, and the Reading the numbers bullet, which README and the results notes "
                  "cite as 12.3, stay 12.3's."):
        assert body[0].count(words) == 1, words
    whole = {}
    for opening, size, digest in READING_LINES:
        found = [line for line in body if line.startswith(opening)]
        assert len(found) == 1 and len(found[0].encode("utf-8")) == size, opening
        assert hashlib.sha256(found[0].encode("utf-8")).hexdigest() == digest
        assert sum(line.startswith(opening) for line in text.splitlines()) == 1
        whole[opening] = body.index(found[0])
    for lead, clause, label in READING_CLAUSES:
        assert body.count("  - " + label + clause) == 1, clause
        assert text.count(clause) == 1 and not [line for line in contract if clause in line]
        assert lead + clause not in text
    opening, size, digest = REGISTRY_CLAUSE
    registry = [line[4:] for line in body if line.startswith("  - " + opening)]
    assert len(registry) == 1 and len(registry[0].encode("utf-8")) == size
    assert hashlib.sha256(registry[0].encode("utf-8")).hexdigest() == digest
    assert text.count(opening) == 1
    # In their 12.3 order, each clause under the bullet that names its 12.3 bullet
    assert [body.index(parent) for parent in READING_PARENTS] == [1, 6, 8, 12]
    assert (whole["- The empty-split rule is deliberately strict: "], whole["- Granularity: in `summary`, "],
            whole["  - Reading them: a slice is calibrated on its own items only, "]) == (5, 11, 13)
    # and each clause by its index (row T140, review iter-829 nit 3): the three v1.261 ones under Checks in their 12.3
    # order, the registry one under `routed` and the two v1.134 ones under v1.135, so a swap between parents fails
    assert tuple(body.index("  - " + label + clause) for _, clause, label in READING_CLAUSES) == (2, 3, 4, 9, 10)
    assert body.index("  - " + registry[0]) == 7
    # From v1.911 (row DOC90) the v1.910 panel bound's Why follows them, last, as its 12.3 bullet is 12.3's last, under
    # a bullet naming it, word for word but its ceiling's scope; 12.3 holds a pointer in its place and no other copy
    assert body[0].count("and, from v1.911 (row DOC90), the v1.910 panel bound's Why (its ceiling scoped there), word "
                         "for word, in their 12.3 order,") == 1
    assert body[14] == PANEL_PARENT and text.count(PANEL_PARENT + "\n") == 1
    opening, size, digest = PANEL_WHY_V1_910
    old, new = PANEL_CEILING
    assert body[15].startswith(opening) and body[15].count(new) == 1 and old not in body[15]
    was = body[15].replace(new, old)
    assert len(was.encode("utf-8")) == size and hashlib.sha256(was.encode("utf-8")).hexdigest() == digest
    assert text.count(opening) == 1 and "charges no judge" not in "\n".join(contract)
    v1_910 = [line for line in contract if line.startswith("- v1.910 panel bound (row ENSEMBLE1a): ")]
    assert len(v1_910) == 1 and contract[contract.index(v1_910[0]) + 1] == PANEL_POINTER
    # 12.3 keeps the rules, one pointer in the empty-split bullet's place, and its Reading the numbers bullet.
    assert contract.count(READING_POINTER) == 1
    checks = [line for line in contract if line.startswith("- Checked before any work, each a `ValueError`: ")]
    assert len(checks) == 1 and checks[0].count("(v1.261)") == 3 and "(v1.261; " not in checks[0]
    assert contract[contract.index(checks[0]) + 1] == READING_POINTER
    assert sum(line.startswith("- Reading the numbers: ") for line in contract) == 1
    assert [line for line in contract if line.startswith("  - `routed`: ")][0].endswith(
        "the two scripts that import it live in this repo and change with it)")
    assert [line for line in contract if line.startswith("  - v1.135, computed once per split: ")][0].endswith(
        "each cell has its own `models`, `success` and `cost_usd` dicts")
    sizes = dict(measure(text)[1])
    assert CLASS["12.37"] == CLASS["12.3"] == "contract" and len(CLASS) == 56  # 55 before 12.37 (v1.903)
    # 12.3 was 15,971 bytes at v1.902: it loses the three lines and their newlines and the six clauses, each with the
    # `; `, `, ` or `. ` before it (a v1.261 tag stays as `(v1.261)`), and gains the pointer and its newline
    lost = sum(size + 1 for _, size, _ in READING_LINES) + sum(len((lead[-2:] + clause).encode("utf-8"))
                                                                for lead, clause, _ in READING_CLAUSES)
    lost += len("; ".encode("utf-8")) + REGISTRY_CLAUSE[1]
    assert 15_971 - lost + len(READING_POINTER.encode("utf-8")) + 1 == 14_422
    # from v1.910 (row ENSEMBLE1a) 12.3 is 14,422 bytes plus v1.910's heading keyword `, panel_oracle_k=None` and
    # its panel bound bullet with two sub-bullets, each line with its newline, under its 16,000-byte cap: 15,991 at
    # v1.910, 15,953 from v1.911 (row DOC90), whose pair ID and recording clauses cost 269 bytes and whose Why moved to
    # 12.37 for a pointer, 35 bytes with its newline for the 342 of PANEL_WHY_V1_910's, 38 less in all
    v1_910 = [line for line in contract if line.startswith("- v1.910 panel bound (row ENSEMBLE1a): ")]
    assert len(v1_910) == 1
    at = contract.index(v1_910[0])
    grown = len(", panel_oracle_k=None".encode("utf-8")) + sum(len(line.encode("utf-8")) + 1
                                                              for line in contract[at:at + 3])
    assert contract[at + 1].startswith("  - Why: ") and contract[at + 2] == CLI_POINTER
    assert sizes["12.3"] == 14_422 + grown == 15_918 and sizes["12.3"] <= 16_000
    # from v1.912 (row ENSEMBLE1b) the Not-in-this-version sub-bullet, 94 bytes, is the 59-byte CLI pointer
    assert 15_953 - len(CLI_WAS.encode("utf-8")) + len(CLI_POINTER.encode("utf-8")) == 15_918
    assert 15_991 + 269 - (PANEL_WHY_V1_910[1] + 1) + len(PANEL_POINTER.encode("utf-8")) + 1 == 15_953
    # v1.903 left 12.3 at least 1,500 bytes under its cap, room v1.910 (row ENSEMBLE1a) spends on its panel bound
    assert 14_422 <= CAPS["contract"] - 1_500 and sizes["12.3"] <= CAPS["contract"]
    assert sizes["12.37"] <= CAPS["contract"]


CLI_WAS = "  - Not in this version: the CLI option and the run on the RouterBench matrix (row ENSEMBLE1b)"
CLI_POINTER = "  - CLI: `--panel-oracle-k K`, 12.4 v1.912 (row ENSEMBLE1b)"  # v1.912 (row ENSEMBLE1b)


def test_no_file_names_a_moved_item_by_its_old_place():
    files = [ROOT / "DESIGN.md", ROOT / "README.md"] + sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    for folder in ("evidence", "model_routing", "research", "tests"):
        files += sorted(path for path in (ROOT / folder).rglob("*") if path.suffix in (".py", ".md"))
    texts = {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8") for path in files}
    assert "tests/test_design_budget.py" in texts and "evidence/routerbench/RESULTS.md" in texts
    found = [(name, m.group(0)) for name, body in texts.items() for m in READING_STALE.finditer(body)]
    assert found == []


def test_the_reading_stale_form_catches_an_old_reference_and_no_kept_one():
    for old in (OLD_PLACE_3 + " (Granularity) names it", "DESIGN " + OLD_PLACE_3 + ', "Reading them"',
                "the rule " + OLD_PLACE_3 + " says is deliberately strict", "the " + OLD_PLACE_3 + " v1.134 code",
                "Granularity, as in " + OLD_PLACE_3, "priced for a one-token task (" + OLD_PLACE_3 + " v1.263)",
                # the five forms review iter-829 probed, which the v1.903 words missed (row T140)
                OLD_PLACE_3 + "'s granularity bullet",
                OLD_PLACE_3 + " (v1.135: every cell is the v1.134 one bit for bit)",
                OLD_PLACE_3 + "'s note that a small slice gets a looser Wilson bound",
                OLD_PLACE_3 + " explains why the empty-split rule is strict",
                OLD_PLACE_3 + " (v1.263; before it each model was priced per token)",
                "the granularity note of " + OLD_PLACE_3, "the v1.134 sums, as " + OLD_PLACE_3 + " had them"):
        assert READING_STALE.search(old), old
    for kept in ('(DESIGN ' + OLD_PLACE_3 + ', "Reading the numbers")', "so in practice " + OLD_PLACE_3
                 + "'s empty-split rule does not trip", "the re-split correlation that " + OLD_PLACE_3
                 + " (Reading the numbers) names", READING_HEADING, READING_POINTER,
                 "Granularity: in `summary` (" + OLD_PLACE_3 + "7)", "the 1" + OLD_PLACE_3 + " Granularity",
                 # the two fallback scripts' tests cite the registry rule, which stays, beside the case it fixed
                 "the script rebuilds a cell's router over " + OLD_PLACE_3 + "'s registry, so of two means one ulp",
                 # this file's docstring names the move in lower case, DESIGN 12 cites 12.3 beside a strict xfail,
                 # and a longer version number is not v1.134 (row T140)
                 OLD_PLACE_3 + "'s empty-split, granularity and slice-reading bullets",
                 "(12.1, " + OLD_PLACE_3 + ", 12.4), written under strict xfail with guards",
                 "the v1.1340 code, as " + OLD_PLACE_3 + " had it"):
        assert not READING_STALE.search(kept), kept


def test_the_changelog_holds_v1_903_before_v1_904_and_its_clause_left_the_status_line():
    # named ..._and_its_clause_comes_second until v1.908 (row DEADLINE10), whose clause leads, pushing this one off
    # named test_the_changelog_ends_with_v1_903_and_the_status_line_leads_with_it until v1.904 (row DEADLINE8), whose
    # line follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-273]
    assert changelog[-272].startswith("- v1.904 (2026-12-11): ")  # from v1.904 (row DEADLINE8)
    assert last.startswith("- v1.903 (2026-12-11): docs and tests (12, 12.3, 12.37, row DOC49). ")
    for words in ("DESIGN 12.3's reason and reading bullets (the empty split, granularity, a slice) and its clauses on "
                  "what a v1.261 check, the v1.263 registry and the v1.135 sums replaced move word for word to 12.37,",
                  "a contract subsection with 12.3's cap, which raises the `## 12.` total by 16,000 to 581,000,",
                  "so 12.3 is 14,422 of its 16,000 bytes;",
                  "12.3 keeps one pointer, and its Reading the numbers bullet, which README and the results notes "
                  "cite, stays."):
        assert last.count(words) == 1, words
    assert last.endswith(" No package module, results file, README byte or workflow changes.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.903 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1175, 2026-12-30 (v1.1175, ")  # from v1.913 (row ENSEMBLE2), whose clause leads
    assert "; v1.903, " not in status and "(row DOC49)" not in status  # from v1.908 (row DEADLINE10)
    assert status.count("; v1.") == 4 and "; v1.898, " not in status and status.isascii()
    assert "; v1.899, " not in status  # from v1.904 (row DEADLINE8)
    assert status.endswith("(row PROCOVF1); earlier versions are in CHANGELOG.md)")
