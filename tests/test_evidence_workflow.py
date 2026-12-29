"""The `evidence` workflow reruns the README regenerate commands of the AutoBench-based
subsections, from v1.55 the tau2-bench one, from v1.65 the LiveCodeBench one, from v1.80 the tau2-bench
delegation one, from v1.84 its pooled run, from v1.168 the LLMRouterBench one, from v1.200 the
LLMRouterBench delegation one and from v1.299 the LLM Routing Response Bank one on GitHub (from
v1.215 running a repeated line once), from v1.397 last the one regenerate line of
evidence/ledger-handoff/RESULTS.md (DESIGN 13.15), which has no README subsection, from v1.443
after it the `## Regenerate` block of evidence/registry-pair/RESULTS.md (DESIGN 12.24), which has
none yet either, from v1.472 that of evidence/registry-pair-delegation/RESULTS.md (DESIGN 13.17) and
from v1.489 that of evidence/longtail-swe/RESULTS.md (DESIGN 12.26), with `pyarrow` installed for
it, from v1.525 the `## Slices` block of evidence/autobench-2026/RESULTS.md (DESIGN 12.27), from v1.530 that
of evidence/livecodebench/RESULTS.md (DESIGN 12.28), from v1.544 the `## Cascades` block of
evidence/tau2-bench/RESULTS.md (DESIGN 12.29), from v1.561 directly after it the one line of its
`## Cascades by domain`, from v1.559 last the `## Cascades` block of evidence/livecodebench/RESULTS.md
(DESIGN 12.30), and fails when a committed results file changes (DESIGN
12.13, v1.30),
and both workflows run on one pinned runner image with a dated comment (v1.49), and the job
has a time limit of ten times its slowest run (from v1.846 the slowest of its newest 60 runs),
rounded up to whole five minutes, with no download
retry until v1.406 (v1.152; 25 minutes, restated as 30 at v1.170, as 40 at v1.217, whose basis was the
slowest run on the `Regenerate` lines in force, as 50 at v1.225, as 55 at v1.268, as 40 at
v1.301, on the first run of the v1.299 lines, as 50 at v1.302, on the slower of the first
two, as 35 at v1.321, on the slower of the first two runs of the v1.317 lines, as 50 at
v1.374, on the slowest of the first eight, as 60 at v1.395, on the slowest of the first
eleven, as 25 at v1.398, on the first run of the v1.397 lines, as 30 at v1.399, on the slower
of the first two, as 60 at v1.401, on the slowest run on main whatever its lines, as 65 at
v1.407, on a rerun, counted by its latest attempt, as 105 at v1.442, on a run whose
LLMRouterBench converter line took 429 s, and as 120 at v1.846, on the slowest of the newest 60). From v1.278
the top comment names the rerun subsections (eight, nine from v1.299) in README heading order, on
lines under 100 columns. From v1.547 `paths` names each file outside `evidence/` and
`model_routing/` that the job's code loads by path, at any depth, found by a fail-closed `ast` read.

The workflow is read with a line parser for its own shape (no YAML library, so this runs in
CI); the run itself is checked on GitHub, not here."""

import ast
import datetime
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_readme_trim import GROWN_V1_898, GROWN_V1_902, GROWN_V1_907, GROWN_V1_909, GROWN_V1_927, GROWN_V1_928, GROWN_V1_953, GROWN_V1_956, GROWN_V1_1010, GROWN_V1_1023, GROWN_V1_1032, GROWN_V1_1035, ADDED_V1_980, ADDED_V1_919, GROWN_V1_922  # v1.898 (row DOC82)
from test_readme_trim import GROWN_V1_851  # v1.851 (row T115)
from test_readme_trim import GROWN_V1_852  # v1.852 (row T116)
from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
from test_readme_trim import GROWN_V1_875  # v1.875 (row BUDGET7b)
from test_readme_trim import ADDED_V1_885  # v1.885 (row DOC77)
from test_readme_trim import GROWN_V1_886  # v1.886 (row DOC78)
from test_readme_trim import GROWN_V1_887  # v1.887 (row T130)
from test_readme_trim import GROWN_V1_888  # v1.888 (row T131)
from test_readme_trim import ADDED_V1_889  # v1.889 (row DOC79)
from test_readme_trim import ADDED_V1_897  # v1.897 (row DOC81)
from test_readme_trim import ADDED_V1_1077  # v1.1077 (row TAG2): the tag:delegated sentence

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "evidence.yml"
CI = ROOT / ".github" / "workflows" / "ci.yml"
README = ROOT / "README.md"
DESIGN = ROOT / "DESIGN.md"
CHANGELOG = ROOT / "CHANGELOG.md"
LLMROUTERBENCH = ROOT / "evidence" / "llmrouterbench" / "convert.py"
ROUTERBENCH_CONVERT = ROOT / "evidence" / "routerbench" / "convert.py"
# v1.397 (row E23c): the ledger hand-off results have no README subsection; their one regenerate
# line, read from their RESULTS.md, runs after the README commands (DESIGN 13.15 Workflow bullet).
LEDGER_NOTES = "evidence/ledger-handoff/RESULTS.md"
LEDGER_LINE = "python evidence/ledger-handoff/results.py --out evidence/ledger-handoff/results.json"
# v1.443 (row E24e): the registry-pair `## Regenerate` block, read from their RESULTS.md, runs after the
# ledger line (DESIGN 12.13); from v1.452 (row E24c) the README `### Registry pair` block is the same block.
REGISTRY_NOTES = "evidence/registry-pair/RESULTS.md"
REGISTRY_LINES = [
    "python evidence/registry-pair/convert.py --out registry-pair-matrix.jsonl",
    "model-routing evaluate --outcomes registry-pair-matrix.jsonl --bar 0.6 0.7 0.8 0.9 --seeds 50 --json "
    "> registry-pair-evaluate.json",
    "python evidence/routerbench/results.py --evaluate registry-pair-evaluate.json "
    "--out evidence/registry-pair/results.json",
    "python evidence/routerbench/results.py --table evidence/registry-pair/results.json"]
# v1.472 (row E25c): the registry-pair delegation results have no README subsection yet (row E25e);
# their `## Regenerate` block, read from their RESULTS.md, runs after the registry-pair lines, and the
# v1.215 rule leaves out its first line, the 12.23 converter line those lines already ran (DESIGN 12.34,
# 13.17 Workflow bullet).
REGISTRY_DELEGATION_NOTES = "evidence/registry-pair-delegation/RESULTS.md"
REGISTRY_DELEGATION_LINES = [
    "python evidence/registry-pair/convert.py --out registry-pair-matrix.jsonl",
    "python evidence/registry-pair-delegation/results.py --matrix registry-pair-matrix.jsonl "
    "--out evidence/registry-pair-delegation/results.json",
    "python evidence/delegation/results.py --table evidence/registry-pair-delegation/results.json",
    "python evidence/delegation/results.py --table evidence/registry-pair-delegation/results.json "
    "--bar 0.8 --point 0"]
REGISTRY_DELEGATION_RUN = REGISTRY_DELEGATION_LINES[1:]
# v1.489 (row E26d): the Longtail-SWE results have no README subsection yet (row E26e); their `## Regenerate`
# block, read from their RESULTS.md, runs last. It opens with the `evidence` extra's install line, and the
# `Install` step adds that extra's `pyarrow` pin, the 12.25 parquet reader, to the package (DESIGN 12.13).
LONGTAIL_NOTES = "evidence/longtail-swe/RESULTS.md"
LONGTAIL_INSTALL = 'python -m pip install -e ".[evidence]"'
LONGTAIL_LINES = [
    "python evidence/longtail-swe/convert.py --out longtail-swe-matrix.jsonl",
    "model-routing evaluate --outcomes longtail-swe-matrix.jsonl --bar 0.6 0.7 0.8 0.9 --seeds 50 --json "
    "> longtail-swe-evaluate.json",
    "python evidence/routerbench/results.py --evaluate longtail-swe-evaluate.json "
    "--out evidence/longtail-swe/results.json",
    "python evidence/routerbench/results.py --table evidence/longtail-swe/results.json"]
# v1.825 (row E28c): the RouterBench rate-limit block (DESIGN 12.33), the one `bash` block of `## Under a request
# limit` in RouterBench's RESULTS.md, runs after the Longtail-SWE one; it opens with the `evidence` extra's install
# line too, and from v1.825 the `Install` step is that line, so the 12.6 converter has its pandas. The README sentence
# does not count its file; `### RouterBench`'s own block stayed out until v1.832 (row E28d).
ROUTERBENCH_NOTES = "evidence/routerbench/RESULTS.md"
ROUTERBENCH_LIMIT_HEADING = "Under a request limit"
ROUTERBENCH_LIMIT_FILE = "evidence/routerbench/rate-limits.json"
ROUTERBENCH_LIMIT_LINES = [
    "python evidence/routerbench/convert.py --out routerbench-matrix.jsonl",
    "python evidence/routerbench/rate_limits.py --matrix routerbench-matrix.jsonl "
    "--out evidence/routerbench/rate-limits.json",
    "python evidence/routerbench/rate_limits.py --table evidence/routerbench/rate-limits.json"]
# v1.832 (row E28d): the `### RouterBench` README block runs first, so the 12.34 rule leaves out the rate-limit block's
# converter line, byte for byte its first, and the step runs that block's two replay lines alone.
ROUTERBENCH_LIMIT_RUN = ROUTERBENCH_LIMIT_LINES[1:]
# v1.861 (row E29c): the LLMRouterBench rate-limit block of DESIGN 12.7, the one `bash` block of `## Under a request limit`
# in its RESULTS.md, runs after RouterBench's; it opens with the plain install line, and its converter line is the
# `### LLMRouterBench` one, which the 12.34 rule leaves out, so the step runs its two replay lines alone.
LLMROUTERBENCH_NOTES = "evidence/llmrouterbench/RESULTS.md"
LLMROUTERBENCH_LIMIT_FILE = "evidence/llmrouterbench/rate-limits.json"
LLMROUTERBENCH_LIMIT_LINES = [
    "python evidence/llmrouterbench/convert.py --out llmrouterbench-matrix.jsonl",
    "python evidence/llmrouterbench/rate_limits.py --matrix llmrouterbench-matrix.jsonl "
    "--out evidence/llmrouterbench/rate-limits.json",
    "python evidence/llmrouterbench/rate_limits.py --table evidence/llmrouterbench/rate-limits.json"]
LLMROUTERBENCH_LIMIT_RUN = LLMROUTERBENCH_LIMIT_LINES[1:]
# v1.868 (row E30c): the RouterBench outage block of DESIGN 12.36, the one `bash` block of `## While one model is down`
# in RouterBench's RESULTS.md, runs after LLMRouterBench's rate-limit block; it opens with the `evidence` extra's install
# line, and its converter line is the `### RouterBench` one, which the 12.34 rule leaves out, so the step runs its two
# replay lines alone, which read the matrix that line wrote.
OUTAGE_HEADING = "While one model is down"
OUTAGE_FILE = "evidence/routerbench/outage.json"
OUTAGE_LINES = [
    "python evidence/routerbench/convert.py --out routerbench-matrix.jsonl",
    "python evidence/routerbench/outage.py --matrix routerbench-matrix.jsonl --out evidence/routerbench/outage.json",
    "python evidence/routerbench/outage.py --table evidence/routerbench/outage.json"]
OUTAGE_RUN = OUTAGE_LINES[1:]
# v1.915 (row ENSEMBLE3b): the RouterBench panel block of DESIGN 12.4 (v1.913, v1.914), the one `bash` block of
# `## Panel bound` in RouterBench's RESULTS.md, runs after the outage block; it opens with the `evidence` extra's install
# line, and its converter line is the `### RouterBench` one, which the 12.34 rule leaves out, so the step runs its
# `evaluate` line and the script's two, each reading the matrix that line wrote.
PANEL_HEADING = "Panel bound"
PANEL_FILE = "evidence/routerbench/panel.json"
PANEL_LINES = [
    "python evidence/routerbench/convert.py --out routerbench-matrix.jsonl",
    "model-routing evaluate --outcomes routerbench-matrix.jsonl --bar 0.6 0.7 0.8 0.9 --seeds 50 --panel-oracle-k 3",
    "python evidence/routerbench/panel.py --matrix routerbench-matrix.jsonl --out evidence/routerbench/panel.json",
    "python evidence/routerbench/panel.py --table evidence/routerbench/panel.json"]
PANEL_RUN = PANEL_LINES[1:]
# v1.921 (row ENSEMBLE4b): the LLMRouterBench panel block of DESIGN 12.4 (v1.920), the one `bash` block of
# `## Panel bound` in LLMRouterBench's RESULTS.md, runs after RouterBench's; it opens with the plain install line, and
# its converter line is the `### LLMRouterBench` one, which the 12.34 rule leaves out, so the step runs its `evaluate`
# line and the script's two, each reading the matrix that line wrote.
LLMROUTERBENCH_PANEL_FILE = "evidence/llmrouterbench/panel.json"
LLMROUTERBENCH_PANEL_LINES = [
    "python evidence/llmrouterbench/convert.py --out llmrouterbench-matrix.jsonl",
    "model-routing evaluate --outcomes llmrouterbench-matrix.jsonl --bar 0.1 0.2 0.3 0.4 0.5 0.6 0.7 0.8 --seeds 50 "
    "--panel-oracle-k 3",
    "python evidence/llmrouterbench/panel.py --matrix llmrouterbench-matrix.jsonl --out "
    "evidence/llmrouterbench/panel.json",
    "python evidence/llmrouterbench/panel.py --table evidence/llmrouterbench/panel.json"]
LLMROUTERBENCH_PANEL_RUN = LLMROUTERBENCH_PANEL_LINES[1:]
ROUTERBENCH_FILE = "evidence/routerbench/results.json"
ROUTERBENCH_LINES = [
    "python evidence/routerbench/convert.py --out routerbench-matrix.jsonl",
    "model-routing evaluate --outcomes routerbench-matrix.jsonl --bar 0.6 0.7 0.8 0.9 --seeds 50 --json "
    "> routerbench-evaluate.json",
    "python evidence/routerbench/results.py --evaluate routerbench-evaluate.json "
    "--out evidence/routerbench/results.json",
    "python evidence/routerbench/results.py --table evidence/routerbench/results.json"]
# v1.525 (row STRAT3g): the README part on slices (row STRAT4, v1.531) holds none of it; the one `bash` block of
# `## Slices` in their RESULTS.md (DESIGN 12.27), which has no install line, runs last, and its four files end Compare.
SLICES_NOTES = "evidence/autobench-2026/RESULTS.md"
SLICE_FILES = ["evidence/autobench-2026/slices-difficulty.json", "evidence/autobench-2026/slices-skill.json",
               "evidence/autobench-2026/slices-difficulty-min10.json", "evidence/autobench-2026/slices-skill-min10.json"]
SLICES_LINES = [
    "python evidence/autobench-2026/convert.py --out autobench-labels.jsonl --task-by all --labels",
    "model-routing evaluate --outcomes autobench-labels.jsonl --bar 0.6 0.7 0.8 0.9 --seeds 50 --slice-by difficulty "
    "--json > autobench-slices-difficulty.json",
    "python evidence/routerbench/results.py --evaluate autobench-slices-difficulty.json "
    "--out evidence/autobench-2026/slices-difficulty.json",
    "model-routing evaluate --outcomes autobench-labels.jsonl --bar 0.6 0.7 0.8 0.9 --seeds 50 --slice-by skill "
    "--json > autobench-slices-skill.json",
    "python evidence/routerbench/results.py --evaluate autobench-slices-skill.json "
    "--out evidence/autobench-2026/slices-skill.json",
    "model-routing evaluate --outcomes autobench-labels.jsonl --bar 0.6 0.7 0.8 0.9 --seeds 50 --slice-by difficulty "
    "--min-samples 10 --json > autobench-slices-difficulty-min10.json",
    "python evidence/routerbench/results.py --evaluate autobench-slices-difficulty-min10.json "
    "--out evidence/autobench-2026/slices-difficulty-min10.json",
    "model-routing evaluate --outcomes autobench-labels.jsonl --bar 0.6 0.7 0.8 0.9 --seeds 50 --slice-by skill "
    "--min-samples 10 --json > autobench-slices-skill-min10.json",
    "python evidence/routerbench/results.py --evaluate autobench-slices-skill-min10.json "
    "--out evidence/autobench-2026/slices-skill-min10.json"]
SLICES_COMPARE = "".join(f" {path}" for path in SLICE_FILES)
# v1.530 (row STRAT3i): the README part on slices (row STRAT4, v1.531) holds none of this either; the one
# `bash` block of `## Slices` in their RESULTS.md (DESIGN 12.28) runs after the AutoBench one, and its file ends Compare.
LCB_SLICES_NOTES = "evidence/livecodebench/RESULTS.md"
LCB_SLICE_FILE = "evidence/livecodebench/slices-difficulty.json"
LCB_SLICES_LINES = [
    "python evidence/livecodebench/convert.py --out livecodebench-labels.jsonl --labels",
    "model-routing evaluate --outcomes livecodebench-labels.jsonl --bar 0.1 0.2 0.3 0.4 0.5 0.6 0.7 0.8 0.9 "
    "--seeds 50 --flavor cost_blind --slice-by difficulty --json > livecodebench-slices-difficulty.json",
    "python evidence/routerbench/results.py --evaluate livecodebench-slices-difficulty.json "
    "--out evidence/livecodebench/slices-difficulty.json"]
# v1.544 (row ESC3e): the README part on cascades (DESIGN 7 v1.543, row ESC3d) holds no block either; the one
# `bash` block of `## Cascades` in the tau2-bench RESULTS.md (DESIGN 12.29) runs after the slices ones, and its
# file ends Compare.
CASCADE_NOTES = "evidence/tau2-bench/RESULTS.md"
CASCADE_FILE = "evidence/tau2-bench/cascades.json"
CASCADE_LINES = [
    "python evidence/tau2-bench/cascades.py --out tau2-cascades.jsonl",
    "model-routing evaluate --outcomes tau2-cascades.jsonl --bar 0.3 0.4 0.5 0.6 0.7 0.8 --seeds 50 --json "
    "> tau2-cascades-evaluate.json",
    "python evidence/routerbench/results.py --evaluate tau2-cascades-evaluate.json "
    "--out evidence/tau2-bench/cascades.json"]
# v1.561 (row ESC3s): the one `bash` block of `## Cascades by domain` in the tau2-bench RESULTS.md (DESIGN 12.29),
# one line that reads the evaluate output of the `## Cascades` lines, runs directly after them, and its file follows
# theirs in Compare.
DOMAIN_HEADING = "Cascades by domain"
DOMAIN_FILE = "evidence/tau2-bench/cascades-domains.json"
DOMAIN_LINES = [
    "python evidence/tau2-bench/domains.py --evaluate tau2-cascades-evaluate.json "
    "--out evidence/tau2-bench/cascades-domains.json"]
# v1.559 (row ESC3i): the one `bash` block of `## Cascades` in the LiveCodeBench RESULTS.md (DESIGN 12.30) runs
# after the tau2-bench one, and its file ends Compare.
LCB_CASCADE_NOTES = "evidence/livecodebench/RESULTS.md"
LCB_CASCADE_FILE = "evidence/livecodebench/cascades.json"
LCB_CASCADE_LINES = [
    "python evidence/livecodebench/cascades.py --out livecodebench-cascades.jsonl",
    "model-routing evaluate --outcomes livecodebench-cascades.jsonl --bar 0.1 0.2 0.3 0.4 0.5 0.6 0.7 0.8 0.9 "
    "--seeds 50 --flavor cost_blind --json > livecodebench-cascades-evaluate.json",
    "python evidence/routerbench/results.py --evaluate livecodebench-cascades-evaluate.json "
    "--out evidence/livecodebench/cascades.json"]
# What follows the Longtail-SWE file in Compare: from v1.825 the RouterBench rate-limit file, from v1.861 (row E29c) the
# LLMRouterBench one, from v1.868 (row E30c) the RouterBench outage one, from v1.915 (row ENSEMBLE3b) the RouterBench
# panel one, from v1.921 (row ENSEMBLE4b) the LLMRouterBench panel one, then the four AutoBench slice files, then the
# LiveCodeBench one (v1.530), then the tau2-bench cascades one (v1.544), its per-domain one (v1.561) and the
# LiveCodeBench cascades one (v1.559).
TAIL_COMPARE = (f" {ROUTERBENCH_LIMIT_FILE} {LLMROUTERBENCH_LIMIT_FILE} {OUTAGE_FILE} {PANEL_FILE}"
                f" {LLMROUTERBENCH_PANEL_FILE}" + SLICES_COMPARE
                + f" {LCB_SLICE_FILE} {CASCADE_FILE} {DOMAIN_FILE} {LCB_CASCADE_FILE}")
EVIDENCE = "## Evidence: held-out results on public data\n"
# v1.832 (row E28d): RouterBench, the first heading, is rerun too
SUBSECTIONS = ("RouterBench", "AutoBench", "AutoBench judges", "tau2-bench", "LiveCodeBench", "LLMRouterBench",
               "LLM Routing Response Bank", "Delegation on AutoBench", "Delegation on tau2-bench",
               "Delegation on LLMRouterBench", "Delegation on the LLM Routing Response Bank")
INSTALL = "python -m pip install -e ."


def pyarrow_pin():
    """The one `pyarrow` item of the `pyproject.toml` `evidence` extra (v1.489), read by a regex, since
    Python 3.10 has no `tomllib`."""
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    extra = re.findall(r"^evidence = \[(.*)\]$", text, re.M)
    assert len(extra) == 1
    pins = [item for item in re.findall(r'"([^"]+)"', extra[0]) if re.match(r"pyarrow(?![\w.-])", item)]
    assert len(pins) == 1
    return pins[0]


# v1.489 (row E26d): the `Install` line, the README blocks' install line with the `pyarrow` pin added; from v1.825
# (row E28c) the `evidence` extra's install line, which adds its pandas too
PYARROW_INSTALL = f'{INSTALL} "{pyarrow_pin()}"'
WORKFLOW_INSTALL = LONGTAIL_INSTALL
ON = (
    "on:\n"
    "  workflow_dispatch:\n"
    "  push:\n"
    "    branches: [main]\n"
    "    paths:\n"
    "      - \"evidence/**\"\n"
    "      - \"model_routing/**\"\n"
    "      - \"research/escalation_public_tests.py\"\n"  # v1.559 (row ESC3i)
    "      - \"research/escalation_signals.py\"\n"  # v1.547 (row CI28)
    "      - \"research/livecodebench_cost.py\"\n"  # v1.559 (row ESC3i)
    "      - \"pyproject.toml\"\n"
    "      - \".github/workflows/evidence.yml\"\n")
STEP_NAMES = [None, None, "Install", "Regenerate", "Compare"]
# v1.842 (row CI40): `Regenerate` opens with the timer line, and each later line is `timed ` and one command, so
# the step's log holds `seconds: <s> <command>` after each command (DESIGN 12.13 seconds bullet). STEP_SHELL is
# GitHub's command for `shell: bash`, `bash --noprofile --norc -eo pipefail {0}` with `{0}` the step's script file
# (https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax, read 2026-12-06).
TIMED = "timed "
TIMER = 'timed() { local TIMEFORMAT="seconds: %R ${*//%/%%}" status=0; time "$@" || status=$?; return "$status"; }'
TIMER_PROBLEM = "Regenerate does not open with the timer line"
TIMED_PROBLEM = "a Regenerate command does not run through timed"
# v1.843 (row T110, review iter-747 should-fix 2): a `2>`, `&>` or `>&` on a `timed` line redirects the function
# call, so bash's `time` writes the seconds line into that file, not the log; no line may hold one
STDERR_PROBLEM = "a Regenerate line redirects stderr"
STDERR_REDIRECT = re.compile(r"2>|&>|>&")
ORDER_PROBLEM = "Regenerate is not the README commands in order"
STEP_SHELL = ["bash", "--noprofile", "--norc", "-eo", "pipefail"]
SECONDS_LINE = re.compile(r"^seconds: ([0-9]+[.][0-9]{3}) (.+)$")
# The job's time limit, by the v1.152 rule: ten times the slowest run, rounded up to a whole
# five minutes. The v1.846 value (row CI25): the slowest of the newest 60 runs (BASIS_WINDOW), all
# on main and all successful by their latest attempt, is run 47807206366 on ecc6697, 709 s on attempt
# 1, so 120; by its
# `seconds:` lines (v1.842) its 80 timed commands took 680.248 s, 352.508 s of them the RouterBench
# rate-limit replay (12.33). Older runs took up to 3,097 s (44989232878 on 3c073e7, row CI30), ten
# times which is 520 minutes by the rule, over GitHub's 360. The v1.442 value (row CI24): the
# slowest successful run of the workflow on main,
# whatever its Regenerate lines, a run that was rerun counting by its latest attempt from that
# attempt's start, is run 43988047634 on 73538b7 among the 105 to 2026-11-17 (all on main, all
# successful by their latest attempt, 43751236072 the one rerun), 601 s on attempt 1, so 105; by
# its log the first lines of its six converters took 524.9 s, 225.2 s more than in the v1.407
# basis run, 205.1 s more on the LLMRouterBench line (428.96 s against 223.85; 55.29 s in the
# next run, 44001799439 on fbcf6ff), most likely its download, and the ledger line 1.5 s. At
# v1.407 (row CI22), run 43751236072 on 937399a among the 97 to 2026-11-15, 371 s on attempt 2,
# a rerun, so 65; by its log the first lines of its six converters took 299.7 s, 30.9 s more
# than in the v1.401 basis run, 65.0 s more on the LLMRouterBench line, and the ledger line
# 1.5 s. At v1.401 (row CI21), with a line change
# keeping the value, run 43689201551 on 2c31a98 among the 93 then (all on main, all
# successful), 338 s, so 60; by its log the first lines of its six converters took 268.8 s (it
# ran before the ledger line). At v1.399, the
# slowest run on the Regenerate lines in force, from v1.397 those with the ledger hand-off line
# last, was the slower of the two such runs among the 92 to
# 2026-11-15 (149 and 178 s from start to last update), run 43707930726, 178 s, so 30; by its
# log the first lines of its six converters took 114.6 s, 34.3 s more than in the v1.398 basis
# run, 26.3 s of it the LiveCodeBench line, most likely the downloads, and the ledger line 1.3 s.
# At v1.398, the one such run then, run 43702821166, 149 s, so 25; by its log the first lines of
# its six converters took 80.3 s, 188.5 s less than in the v1.395 basis run, 119.0 s of it the
# LLMRouterBench line, and the ledger line 0.9 s. At v1.395, the
# slowest of the eleven runs of the v1.317 lines (those with the three response-bank delegation
# lines) among the 88 to 2026-11-14 (151 to 338 s), run 43689201551, 338 s,
# so 60; by its log the first lines of its six converters took 268.8 s, 47.3 s more than in the
# v1.374 basis run, 33.3 s of it the LiveCodeBench line and 9.4 s the tau2-bench line, most
# likely their downloads. At v1.374, the slowest of the first eight such runs (151 to 291 s),
# run 43608998651, 291 s, so 50; by its log its two converter lines took 179.7 s, 105.4 s more
# than in the v1.321 basis run, most likely the LLMRouterBench download. At v1.321, the slower
# of the first two such runs (204 and 206 s), run 43439800863, 206 s, so 35, the second value
# the rule lowered; by the logs the new lines took 9.4 and 10.6 s. At v1.302,
# on the v1.299 lines (the four response-bank lines), the slower of the two such runs among the
# 74 to 2026-11-12 (213 and 281 s), run 43363202337, 281 s, so 50; by the log its two converter
# lines took 76.5 and 32.5 s more than in the first run, most likely the downloads. At v1.301,
# the one such run then, 213 s (run 43357001972), so 40, the first value
# the rule lowered (a change of the lines then started the basis again, v1.218). At v1.268, the
# slowest of the 11 runs of the v1.215 lines (121 to 312 s), 312 s (run 43054947572), so 55; its
# converter line took 178.7 s by the log, most likely the LLMRouterBench download again. At
# v1.225, the slowest of the four such runs then (213, 219, 290 and 275 s), 290 s (run
# 42904515973), so 50, its extra time most likely the same download. At v1.217, the one such run
# then, 213 s, so 40; the four runs of v1.200 to v1.214 (up to 278 s) also ran the converter
# line twice. At v1.170, 158 s over 45 runs, so 30; at v1.152, 140 s over 40 runs, so 25.
SLOWEST_RUN_SECONDS = 709
SLOWEST_RUN_ID = 47807206366
SLOWEST_RUN_SHA = "ecc6697"  # review iter-254 nit 3
# v1.846 (row CI25): the runs the basis reads, the newest that `gh run list --limit N` returns, and the
# older run whose tenfold passes GitHub's 360 minutes
BASIS_WINDOW = 60
OLDER_SLOWEST_SECONDS = 3_097
# v1.847 (row T112, review iter-752 should-fix 1): why the window, and what it leaves out. At v1.846 the 60 runs
# ran from 2026-12-02 (46895062709, the oldest) to 2026-12-07, five days; by `gh run list --workflow evidence.yml
# --limit 1000` at v1.847, 351 runs, all on main and all successful, the runs over 709 s are the four below, all
# older. Their logs (`gh run view --log`) show where the time went: in each of three, one or two silent gaps of
# 1,114 to 1,392 s, a stalled download (row CI30); in 45259864392, five gaps of 67 to 240 s.
WINDOW_FROM, BASIS_DATE = "2026-12-02", "2026-12-07"
OLDER_RUNS = {44989232878: 3_097, 44980304706: 2_803, 45304385907: 1_455, 45259864392: 904}
STALL_GAPS = {44989232878: (1_392, 1_286), 44980304706: (1_365, 1_114), 45304385907: (1_131,)}
SPREAD_RUN = (45259864392, "2026-11-23", 240)  # its longest gap, in seconds
# v1.848 (row T113, review iter-753 nit 5): 2,803, 1,455 and the gaps between the least and the most (1,286,
# 1,365 and 1,131) are in no repo text, a record of what was read; DESIGN 12.13 states 3,097, 904, 240, the
# least and the most gap and the counts. Nit 1: the older runs' creation dates (UTC, `gh run list --limit
# 1000` at v1.848, 352 runs, all on main and all successful), so any window from the day after the last
# reads the same basis; from v1.849 (row T114, review iter-754 nit 3) a window of the newest runs, one that
# starts on or after that day, since a window that ends before the basis run lacks it
OLDER_RUN_DATES = {44989232878: "2026-11-22", 44980304706: "2026-11-22", 45304385907: "2026-11-24",
                   45259864392: "2026-11-23"}
LAST_SLOWER_DATE, SAME_BASIS_FROM = "2026-11-24", "2026-11-25"
# v1.407 (row CI22): the attempt of the basis run whose time counts, its latest; above 1, a rerun.
SLOWEST_RUN_ATTEMPT = 1
# v1.391 (row DOC26): the versions of the DESIGN 12.13 time-limit bullet's history pointer, whose
# CHANGELOG.md lines hold the earlier bases, and those bases' runs, which the bullet no longer names.
TIME_LIMIT_HISTORY = ("v1.152, v1.168, v1.170, v1.215, v1.217, v1.218, v1.225, v1.226, v1.268, v1.299, v1.301, "
                      "v1.302, v1.317, v1.321, v1.374, v1.395, v1.398, v1.399, v1.401, v1.407, v1.442, v1.846")
# v1.401 (row CI21): 43689201551, the v1.395 basis, was the basis again and left this list; v1.407
# (row CI22) replaces it, so it comes back; v1.442 (row CI24) replaces 43751236072, and v1.846 (row
# CI25) 43988047634, now first.
EARLIER_BASIS_RUNS = ("43988047634", "43751236072", "43689201551", "43707930726", "43702821166", "43608998651", "43439800863",
                      "43433217023", "43363202337", "43357001972", "43054947572", "42904515973",
                      "42883099079", "42717985363", "42445989566")
# Review iter-249 nit 4 (v1.395, row CI16): the CHANGELOG.md half of the v1.391 rule. The restating
# version ends the history pointer, and its line names the new basis run and the one it replaces,
# each with its seconds; the replaced run is the first of EARLIER_BASIS_RUNS.
RESTATING_VERSION = "v1.846"
REPLACED_BASIS = ("v1.442", 43988047634, 601, "73538b7")
TIMEOUT_MINUTES = 120
LIMIT_LINE = f"    timeout-minutes: {TIMEOUT_MINUTES}"
# v1.847 (row T112, review iter-752 nit 1): the sentence names the window, as 120 minutes is ten times the
# slowest of the newest 60 runs, not of all of them
LIMIT_SENTENCE = (f"The job's time limit of {TIMEOUT_MINUTES} minutes is about ten times the slowest of its newest "
                  f"{BASIS_WINDOW} runs, and a failed download is retried by rerunning the job (DESIGN.md 12.13).")
LIMIT_PROBLEM = f"the job's time limit is not {TIMEOUT_MINUTES} minutes"
SENTENCE_PROBLEM = "the comment above jobs: does not end with the time-limit sentence"


def readme():
    return README.read_text(encoding="utf-8")


def subsection(text, heading):
    section = text.split(EVIDENCE, 1)[1].split("\n## ", 1)[0]
    marker = f"\n### {heading}\n"
    assert section.count(marker) == 1, heading
    return section.split(marker, 1)[1].split("\n### ", 1)[0]


# v1.84: the tau2-bench delegation subsection holds two regenerate blocks, the per-domain one and
# the pooled one; every other rerun subsection holds one.
BLOCKS = {"Delegation on tau2-bench": 2}


def readme_blocks(text):
    """Each rerun subsection's regenerate blocks, in README heading order, joined in order into
    one list of lines per subsection."""
    blocks = []
    for heading in SUBSECTIONS:
        found = re.findall(r"```bash\n(.*?)```", subsection(text, heading), re.S)
        assert len(found) == BLOCKS.get(heading, 1), heading
        blocks.append([line for block in found for line in block.rstrip("\n").split("\n")])
    return blocks


def expected_commands(text):
    commands = []
    for heading, block in zip(SUBSECTIONS, readme_blocks(text)):
        # v1.832 (row E28d): `### RouterBench` alone opens with the `evidence` extra's line, which `Install` runs
        assert block[0] == (LONGTAIL_INSTALL if heading == "RouterBench" else INSTALL), heading
        assert INSTALL not in block[1:]
        commands += block[1:]
    return commands


# v1.215 (row CI8): `Regenerate` leaves out a README line identical to one it has already run when
# the line names a .json or .jsonl file, names each once, appends to none, and no line run since
# its last run names a file of the same base name other than right after a flag that only reads.
# The README blocks stay whole.
READ_FLAGS = ("--outcomes", "--matrix", "--evaluate", "--table")
DATA_FILE = re.compile(r"[^\s=<>|;&'\"]+\.jsonl?(?![\w.])")
REPEATED = "python evidence/llmrouterbench/convert.py --out llmrouterbench-matrix.jsonl"
# v1.316: the response-bank converter line, repeated in the response-bank delegation block
RB_REPEATED = "python evidence/response-bank/convert.py --out response-bank-matrix.jsonl"
# v1.828 (row DOC69b): the sentence names the rule's own subsection, 12.34, out of 12.13
REPEAT_SENTENCE = ("A README line identical to one already run in the step is not run again when no line "
                   "between them names one of its files except to read it (DESIGN.md 12.34).")
REPEAT_PROBLEM = "the top comment does not give the repeated-line rule"
# v1.278 (row T4): the top comment names the rerun subsections in README heading order, and every
# line above `on:` is under 100 columns; the comment checks join its lines, so a reflow is safe.
SUBSECTION_LIST = ("Reruns the regenerate commands of the README subsections "
                   + ", ".join(SUBSECTIONS[:-1]) + f" and {SUBSECTIONS[-1]}, and those of {LEDGER_NOTES}, "
                   f"{REGISTRY_NOTES}, {REGISTRY_DELEGATION_NOTES}, {LONGTAIL_NOTES}, the Slices sections of {SLICES_NOTES} "
                   f"and {LCB_SLICES_NOTES}, the Cascades and Cascades by domain sections of {CASCADE_NOTES}, the "
                   f"Cascades section of {LCB_CASCADE_NOTES}, the {ROUTERBENCH_LIMIT_HEADING} sections of "
                   f"{ROUTERBENCH_NOTES} and {LLMROUTERBENCH_NOTES}, the {OUTAGE_HEADING} and {PANEL_HEADING} "
                   f"sections of {ROUTERBENCH_NOTES} and the {PANEL_HEADING} section of {LLMROUTERBENCH_NOTES}, which")
# v1.489, v1.525, v1.530, v1.544, v1.559, v1.561, v1.825, v1.861 (row E29c: `sections`, RouterBench's and LLMRouterBench's)
# v1.868 (row E30c): `, the` before the request-limit sections and RouterBench's outage section after them
# v1.915 (row ENSEMBLE3b): `and Panel bound sections` after the outage heading, `section` until then
# v1.921 (row ENSEMBLE4b): `, the` before the outage heading, ` and the` until then, and LLMRouterBench's Panel bound
# section after RouterBench's
SUBSECTION_PROBLEM = "the top comment does not name the rerun subsections in README heading order"
WIDTH = 100
WIDTH_PROBLEM = f"a line above on: is {WIDTH} columns or wider"


def data_files(line):
    """The base names of the .json and .jsonl files a line names, in order, repeats kept."""
    return [Path(found).name for found in DATA_FILE.findall(line)]


def unread(line):
    """The line without each flag that only reads a file and the argument after it."""
    args = line.split()
    return " ".join(a for i, a in enumerate(args)
                    if a not in READ_FLAGS and not (i and args[i - 1] in READ_FLAGS))


def run_once(commands):
    """The commands in order, without each repeat the v1.215 rule leaves out."""
    run = []
    for line in commands:
        files = data_files(line)
        if line in run and files and len(set(files)) == len(files) and ">>" not in line:
            last = len(run) - 1 - run[::-1].index(line)
            if not any(set(files) & set(data_files(unread(between))) for between in run[last + 1:]):
                continue
        run.append(line)
    return run


def ledger_command():
    """The command of the one `- Regenerate (...)` bullet of the ledger hand-off RESULTS.md (v1.397)."""
    found = re.findall(r"^- Regenerate \(.*\): `([^`]+)`$", (ROOT / LEDGER_NOTES).read_text(encoding="utf-8"), re.M)
    assert len(found) == 1
    return found[0]


def block_commands(notes, install=INSTALL):
    """The lines of the one `bash` block of a RESULTS.md `## Regenerate`, without its install line
    `install` (v1.443, the registry pair; v1.472, its delegation; v1.489, Longtail-SWE, whose block
    opens with the `evidence` extra's install line)."""
    text = (ROOT / notes).read_text(encoding="utf-8")
    section = text.split("\n## Regenerate\n", 1)[1].split("\n## ", 1)[0]
    found = re.findall(r"```bash\n(.*?)```", section, re.S)
    assert len(found) == 1
    block = found[0].rstrip("\n").split("\n")
    assert block[0] == install and not any(line.startswith(INSTALL) for line in block[1:])
    return block[1:]


def registry_commands():
    return block_commands(REGISTRY_NOTES)


def registry_delegation_commands():
    return block_commands(REGISTRY_DELEGATION_NOTES)


def longtail_commands():
    return block_commands(LONGTAIL_NOTES, LONGTAIL_INSTALL)


def slices_commands(notes=SLICES_NOTES, heading="Slices"):
    """The lines of the one `bash` block of the AutoBench RESULTS.md `## Slices` (v1.525, DESIGN 12.27), or from
    v1.530 of the LiveCodeBench one (DESIGN 12.28), or from v1.544 of the tau2-bench `## Cascades` (DESIGN 12.29),
    which, unlike a `## Regenerate` block, opens with no install line."""
    text = (ROOT / notes).read_text(encoding="utf-8")
    assert text.count(f"\n## {heading}\n") == 1
    section = text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    found = re.findall(r"```bash\n(.*?)```", section, re.S)
    assert len(found) == 1
    block = found[0].rstrip("\n").split("\n")
    assert not any(line.startswith(INSTALL) for line in block)
    return block


def routerbench_limit_commands(notes=ROUTERBENCH_NOTES, install=LONGTAIL_INSTALL, heading=ROUTERBENCH_LIMIT_HEADING):
    """The lines of the one `bash` block of RouterBench's RESULTS.md `## Under a request limit` (v1.825, DESIGN 12.33),
    without its install line, the `evidence` extra's, which the `Install` step runs from v1.825 (row E28c); from v1.861
    (row E29c) also of LLMRouterBench's (DESIGN 12.7), whose install line is the plain one, and from v1.868 (row E30c)
    of RouterBench's `## While one model is down` (DESIGN 12.36)."""
    text = (ROOT / notes).read_text(encoding="utf-8")
    assert text.count(f"\n## {heading}\n") == 1
    section = text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    found = re.findall(r"```bash\n(.*?)```", section, re.S)
    assert len(found) == 1
    block = found[0].rstrip("\n").split("\n")
    assert block[0] == install and not any(line.startswith(INSTALL) for line in block[1:])
    return block[1:]


def llmrouterbench_limit_commands():
    """The lines of the one `bash` block of LLMRouterBench's RESULTS.md `## Under a request limit` (v1.861, DESIGN 12.7),
    without its install line, `python -m pip install -e .`, which the `Install` step's extra line covers."""
    return routerbench_limit_commands(LLMROUTERBENCH_NOTES, INSTALL)


def outage_commands():
    """The lines of the one `bash` block of RouterBench's RESULTS.md `## While one model is down` (v1.868, DESIGN
    12.36), without its install line, the `evidence` extra's, which the `Install` step runs."""
    return routerbench_limit_commands(ROUTERBENCH_NOTES, LONGTAIL_INSTALL, OUTAGE_HEADING)


def panel_commands():
    """The lines of the one `bash` block of RouterBench's RESULTS.md `## Panel bound` (v1.915, DESIGN 12.4 v1.913 and
    v1.914), without its install line, the `evidence` extra's, which the `Install` step runs."""
    return routerbench_limit_commands(ROUTERBENCH_NOTES, LONGTAIL_INSTALL, PANEL_HEADING)


def llmrouterbench_panel_commands():
    """The lines of the one `bash` block of LLMRouterBench's RESULTS.md `## Panel bound` (v1.921, DESIGN 12.4 v1.920),
    without its install line, `python -m pip install -e .`, which the `Install` step's extra line covers."""
    return routerbench_limit_commands(LLMROUTERBENCH_NOTES, INSTALL, PANEL_HEADING)


def cascade_commands():
    """The lines of the one `bash` block of the tau2-bench RESULTS.md `## Cascades` (v1.544, DESIGN 12.29)."""
    return slices_commands(CASCADE_NOTES, "Cascades")


def domain_commands():
    """The one line of the `bash` block of the tau2-bench RESULTS.md `## Cascades by domain` (v1.561, DESIGN 12.29)."""
    return slices_commands(CASCADE_NOTES, DOMAIN_HEADING)


def lcb_cascade_commands():
    """The lines of the one `bash` block of the LiveCodeBench RESULTS.md `## Cascades` (v1.559, DESIGN 12.30)."""
    return slices_commands(LCB_CASCADE_NOTES, "Cascades")


def before_slices(run):
    """The `Regenerate` lines before the slices blocks, the AutoBench one (v1.525) and then the LiveCodeBench
    one (v1.530), and the cascades blocks, the tau2-bench one (v1.544) with its per-domain line (v1.561) and the
    LiveCodeBench one (v1.559), which end them; from v1.825 (row E28c) also before the RouterBench rate-limit block,
    which comes directly before the slices, from v1.832 (row E28d) its two replay lines alone, and from v1.861 (row
    E29c) before the LLMRouterBench one's two replay lines, which follow it, and from v1.868 (row E30c) the
    RouterBench outage block's two, which follow those, and from v1.915 (row ENSEMBLE3b) the RouterBench panel block's
    three, which follow those, and from v1.921 (row ENSEMBLE4b) the LLMRouterBench panel block's three after them."""
    tail = (ROUTERBENCH_LIMIT_RUN + LLMROUTERBENCH_LIMIT_RUN + OUTAGE_RUN + PANEL_RUN + LLMROUTERBENCH_PANEL_RUN
            + SLICES_LINES + LCB_SLICES_LINES + CASCADE_LINES
            + DOMAIN_LINES + LCB_CASCADE_LINES)
    assert run[-len(tail):] == tail
    return run[:-len(tail)]


def results_md_commands():
    """The RESULTS.md lines the step takes, in order: the ledger one (v1.397), the registry-pair block
    (v1.443), the registry-pair delegation one (v1.472) and the Longtail-SWE one (v1.489)."""
    return [ledger_command()] + registry_commands() + registry_delegation_commands() + longtail_commands()


def readme_commands(text):
    """The lines the README evidence sentence speaks for: the README commands, the ledger line and the
    registry-pair block, whose README subsection holds it (v1.452). The 13.17 and 12.26 blocks join them
    with their own subsections (rows E25e and E26e), so the sentence does not count their results files
    yet (v1.472, v1.489)."""
    return run_once(expected_commands(text) + [ledger_command()] + registry_commands())


def regenerate_commands(text):
    """The lines the workflow reruns: the README commands, the ledger line (v1.397), from v1.452 (row E24c)
    the registry-pair block, which its README subsection holds too (its test requires the two blocks equal),
    from v1.472 (row E25c) the registry-pair delegation block and from v1.489 (row E26d) the Longtail-SWE
    block, then from v1.525 (row STRAT3g) the AutoBench `## Slices` block, from v1.530 (row STRAT3i) the
    LiveCodeBench one, from v1.544 (row ESC3e) the tau2-bench `## Cascades` block, from v1.561 (row ESC3s) the one
    line of its `## Cascades by domain` and from v1.559 (row ESC3i) the LiveCodeBench `## Cascades` block, run
    last, and from v1.825 (row E28c) the RouterBench `## Under a request limit` block between the Longtail-SWE and
    slices ones, and from v1.861 (row E29c) the LLMRouterBench one after it, and from v1.868 (row E30c) the
    RouterBench `## While one model is down` block after that, and from v1.915 (row ENSEMBLE3b) its `## Panel bound`
    block after that, and from v1.921 (row ENSEMBLE4b) LLMRouterBench's after that. `readme_commands` is the part
    the README evidence sentence speaks for (v1.464, row DOC39b, review iter-314 nit 6; again from v1.472)."""
    return run_once(expected_commands(text) + results_md_commands() + routerbench_limit_commands()
                    + llmrouterbench_limit_commands() + outage_commands() + panel_commands()
                    + llmrouterbench_panel_commands() + slices_commands() + slices_commands(LCB_SLICES_NOTES) + cascade_commands() + domain_commands()
                    + lcb_cascade_commands())


def out_paths(commands):
    paths = []
    for line in commands:
        args = line.split()
        paths += [args[i + 1] for i, a in enumerate(args[:-1])
                  if a == "--out" and args[i + 1].startswith("evidence/")]
    return paths


def routerbench_size():
    found = re.findall(r"^SIZE = (\d+)$", ROUTERBENCH_CONVERT.read_text(encoding="utf-8"), re.M)
    assert len(found) == 1
    return int(found[0])


def readme_sentence(text):
    # v1.445 (row DOC28b): the sentence counts the results files of the commands it speaks for, which it
    # named one by one to v1.444, so a command that adds or drops an `--out` file changes the count.
    count = len(out_paths(readme_commands(text)))
    return (
        "On GitHub, the `evidence` workflow "
        "([.github/workflows/evidence.yml](.github/workflows/evidence.yml)) reruns the "
        "regenerate commands of the RouterBench, AutoBench, AutoBench judges, tau2-bench, LiveCodeBench, "
        "LLMRouterBench, LLM Routing Response Bank, registry pair and "
        "delegation "
        "subsections and of the ledger hand-off results below, "
        f"downloading the pinned files, and fails if one of the {count} results files those commands write "
        "changes by a byte.")  # v1.832 (row E28d): RouterBench is named above, with no reason clause


def top_blocks(text):
    """Top-level keys in file order, each with its text. Only top-level comment lines and the
    blank lines that end a block are dropped, so a comment or blank line inside a block is part
    of it and an exact comparison fails on it."""
    blocks = []
    for line in text.split("\n"):
        if line.startswith("#") or (not blocks and not line):
            continue
        if line and not line.startswith(" "):
            blocks.append([line.split(":", 1)[0], ""])
        blocks[-1][1] += line + "\n"
    return [[key, body.rstrip("\n") + "\n"] for key, body in blocks]


def parse_steps(job):
    """The job's header lines (before `steps:`) and its steps as dicts: `keys` (every key of
    the step, in order), `name`, `uses`, `with` (dict) and `run` (list of lines). A line this
    file's shape does not have, a blank line outside a `run` block included, raises."""
    lines = job.rstrip("\n").split("\n")
    start = lines.index("    steps:")
    steps, block = [], None
    for line in lines[start + 1:]:
        if line.startswith("      - "):
            steps.append({"keys": [], "with": {}, "run": []})
            line = "        " + line[len("      - "):]
        assert steps, line
        step = steps[-1]
        if block == "run" and (not line or line.startswith(" " * 10)):
            step["run"].append(line[10:])
            continue
        if block == "with" and line.startswith(" " * 10):
            key, value = line.strip().split(": ", 1)
            step["with"][key] = value
            continue
        block = None
        assert line.startswith("        ") and not line.startswith("         "), repr(line)
        key, _, value = line.strip().partition(":")
        value = value.strip()
        assert key not in step["keys"], key
        step["keys"].append(key)
        if key == "with" and not value:
            block = "with"
        elif key == "run" and value == "|":
            block = "run"
        elif key == "run":
            step["run"] = [value]
        else:
            step[key] = value
    return lines[:start], steps


def ci_uses(ci_text):
    return re.findall(r"^\s+- uses: (\S+)$", ci_text, re.M)


def problems(text, readme_text, ci_text):
    """Every way the workflow text breaks DESIGN 12.13 (an empty list when it holds)."""
    found = []
    # Substring checks, so they fail closed: a comment that says "secrets" or ": write" fails too.
    if re.search(r"secrets", text, re.I):
        found.append("names a secret")
    if "pull_request_target" in text:
        found.append("has a pull_request_target trigger")
    if re.search(r":\s*write\b", text):
        found.append("grants a write permission")
    head = text.split("\n\non:\n", 1)[0].split("\n")
    comment = " ".join(line[2:] for line in head if line.startswith("# "))
    if REPEAT_SENTENCE not in comment:
        found.append(REPEAT_PROBLEM)
    if SUBSECTION_LIST not in comment:
        found.append(SUBSECTION_PROBLEM)
    if any(len(line) >= WIDTH for line in head):
        found.append(WIDTH_PROBLEM)
    blocks = top_blocks(text)
    keys = [k for k, _ in blocks]
    if keys != ["name", "on", "permissions", "defaults", "jobs"]:
        return found + [f"top-level keys {keys}"]
    block = dict(blocks)
    if block["name"] != "name: evidence\n":
        found.append("name is not evidence")
    if block["on"] != ON:
        found.append("triggers or paths differ")
    if block["permissions"] != "permissions:\n  contents: read\n":
        found.append("permissions are not contents: read")
    if block["defaults"] != "defaults:\n  run:\n    shell: bash\n":
        found.append("default shell is not bash")
    job = block["jobs"]
    jobs = re.findall(r"^  (\S[^:]*):$", job, re.M)
    if jobs != ["regenerate"]:
        return found + [f"jobs {jobs}"]
    ci_runs_on = re.findall(r"^    runs-on: (\S+)$", ci_text, re.M)
    try:
        header, steps = parse_steps(job)
    except (AssertionError, ValueError) as error:
        return found + [f"steps do not parse: {error}"]
    if [line for line in header if "timeout" in line] != [LIMIT_LINE]:
        found.append(LIMIT_PROBLEM)
    if not comment_above_jobs(text).endswith(" " + LIMIT_SENTENCE):
        found.append(SENTENCE_PROBLEM)
    if len(ci_runs_on) != 1 or header != ["jobs:", "  regenerate:", f"    runs-on: {ci_runs_on[0]}", LIMIT_LINE]:
        found.append("the job holds more than runs-on, its time limit and steps, or runs-on differs from ci.yml")
    if [s.get("name") for s in steps] != STEP_NAMES:
        return found + [f"step names {[s.get('name') for s in steps]}"]
    if [s["keys"] for s in steps] != [["uses", "with"]] * 2 + [["name", "run"]] * 3:
        found.append(f"step keys {[s['keys'] for s in steps]}")
    checkout, python, install, regenerate, compare = steps
    if [checkout.get("uses"), python.get("uses")] != ci_uses(ci_text):
        found.append("actions differ from ci.yml")
    if checkout["with"] != {"persist-credentials": "false"} or checkout["run"]:
        found.append("checkout keeps credentials")
    versions = re.findall(r'"(\d+\.\d+)"', ci_text.split("python-version: [", 1)[1].split("]")[0])
    version = python["with"].get("python-version", "").strip('"')
    if set(python["with"]) != {"python-version"} or version not in versions or python["run"]:
        found.append("setup-python is not one ci.yml Python")
    if install["run"] != [WORKFLOW_INSTALL] or "uses" in install:
        found.append("install line differs")
    commands = regenerate_commands(readme_text)
    # v1.842 (row CI40): the first line is read as the timer unless it is a command behind `timed `, so the timer
    # line, each command's `timed ` and the commands are three checks, each failing alone
    run = regenerate["run"]
    timer, run = (run[0], run[1:]) if run and not run[0].startswith(TIMED) else ("", run)
    if timer != TIMER:
        found.append(TIMER_PROBLEM)
    # v1.843 (row T110, review iter-747 should-fix 1 and 2): a comment line is the README-order check's alone, and a
    # stderr redirect, which would take a line's seconds out of the log, fails a check of its own
    if not all(line.startswith(TIMED) or line.lstrip().startswith("#") for line in run):
        found.append(TIMED_PROBLEM)
    if any(STDERR_REDIRECT.search(line) for line in run):
        found.append(STDERR_PROBLEM)
    if [line.removeprefix(TIMED) for line in run] != commands or "uses" in regenerate:
        found.append(ORDER_PROBLEM)
    diff = "git diff --exit-code -- " + " ".join(out_paths(commands))
    if compare["run"] != [diff] or "uses" in compare:
        found.append("Compare is not the diff of the committed results")
    return found


def subsection_of(text, heading):
    """The README part under the `## ` heading `heading`, to the next `## ` heading (v1.544)."""
    assert text.count(f"\n{heading}\n") == 1
    return text.split(f"\n{heading}\n", 1)[1].split("\n## ", 1)[0]


def workflow_text():
    assert WORKFLOW.is_file(), "the evidence workflow is missing"
    return WORKFLOW.read_text(encoding="utf-8")


def test_workflow_reruns_the_readme_commands_and_compares_the_results():
    assert problems(workflow_text(), readme(), CI.read_text(encoding="utf-8")) == []


def test_readme_commands_are_the_eleven_rerun_subsections():
    # named test_readme_commands_are_the_ten_rerun_subsections until v1.832 (row E28d), which reruns RouterBench
    commands = expected_commands(readme())
    assert len(commands) == 4 + 4 + 4 + 4 + 4 + 4 + 4 + 6 + 4 + 3 + 4 + 4
    assert out_paths(commands) == [ROUTERBENCH_FILE,
                                   "evidence/autobench-2026/results.json",
                                   "evidence/autobench-judges/results.json",
                                   "evidence/tau2-bench/results.json",
                                   "evidence/livecodebench/results.json",
                                   "evidence/llmrouterbench/results.json",
                                   "evidence/response-bank/results.json",
                                   "evidence/delegation/results.json",
                                   "evidence/delegation/variants.json",
                                   "evidence/tau2-bench-delegation/results.json",
                                   "evidence/tau2-bench-delegation/pooled.json",
                                   "evidence/llmrouterbench-delegation/results.json",
                                   "evidence/response-bank-delegation/results.json"]
    assert all((ROOT / p).is_file() for p in out_paths(commands))
    # v1.168: RouterBench stayed out until v1.832 (row E28d); `llmrouterbench-matrix.jsonl` holds its matrix name as
    # a substring. From v1.832 its four lines lead, and no other README command names its matrix or converter.
    assert commands[:4] == ROUTERBENCH_LINES
    assert not any(re.search(r"\brouterbench-matrix", c) for c in commands[4:])
    assert not any("evidence/routerbench/convert.py" in c for c in commands[4:])
    assert any("llmrouterbench-matrix.jsonl" in c for c in commands)
    # v1.299: the response-bank lines come right after the LLMRouterBench ones.
    at = commands.index("python evidence/response-bank/convert.py --out response-bank-matrix.jsonl")
    assert commands[at - 1] == "python evidence/routerbench/results.py --table evidence/llmrouterbench/results.json"


RUN_ONCE_CASES = [
    # (commands, the commands run): a file only read between the two copies leaves the repeat out
    (["a --out x.jsonl", "b --outcomes x.jsonl --out y.json", "a --out x.jsonl"],
     ["a --out x.jsonl", "b --outcomes x.jsonl --out y.json"]),
    (["a --out x.jsonl", "b --out x.jsonl", "a --out x.jsonl"],
     ["a --out x.jsonl", "b --out x.jsonl", "a --out x.jsonl"]),
    (["a --out x.jsonl", "b --out=x.jsonl", "a --out x.jsonl"],
     ["a --out x.jsonl", "b --out=x.jsonl", "a --out x.jsonl"]),
    (["a --out x.jsonl", "b --matrix y.jsonl >x.jsonl", "a --out x.jsonl"],
     ["a --out x.jsonl", "b --matrix y.jsonl >x.jsonl", "a --out x.jsonl"]),
    (["a --out x.jsonl", "b --registry x.jsonl", "a --out x.jsonl"],
     ["a --out x.jsonl", "b --registry x.jsonl", "a --out x.jsonl"]),
    (["a --out x.jsonl", "b --out tmp/x.jsonl", "a --out x.jsonl"],
     ["a --out x.jsonl", "b --out tmp/x.jsonl", "a --out x.jsonl"]),
    (["echo x", "echo x"], ["echo x", "echo x"]),
    (["a --matrix x.jsonl --out x.jsonl", "a --matrix x.jsonl --out x.jsonl"],
     ["a --matrix x.jsonl --out x.jsonl", "a --matrix x.jsonl --out x.jsonl"]),
    (["a >> x.jsonl", "a >> x.jsonl"], ["a >> x.jsonl", "a >> x.jsonl"]),
    # v1.216 (review): a read flag joined to its file by `=` is a mention, and `x.json.bak` names no file
    (["a --out x.jsonl", "b --outcomes=x.jsonl", "a --out x.jsonl"],
     ["a --out x.jsonl", "b --outcomes=x.jsonl", "a --out x.jsonl"]),
    (["a --out x.json.bak", "a --out x.json.bak"], ["a --out x.json.bak", "a --out x.json.bak"]),
    # a third copy is compared with the last copy run, not the first
    (["a --out x.jsonl", "w --out x.jsonl", "a --out x.jsonl", "r --table x.jsonl", "a --out x.jsonl"],
     ["a --out x.jsonl", "w --out x.jsonl", "a --out x.jsonl", "r --table x.jsonl"]),
]


@pytest.mark.parametrize("commands, run", RUN_ONCE_CASES)
def test_a_repeat_is_left_out_only_when_nothing_between_names_its_files_but_to_read(commands, run):
    assert run_once(commands) == run


def test_the_hand_built_list_count_is_the_one_design_states():
    assert len(RUN_ONCE_CASES) == 12


def test_regenerate_leaves_out_the_eight_repeated_converter_lines():
    # named test_regenerate_leaves_out_the_three_repeated_converter_lines until v1.832 (row E28d), then
    # ..._the_four_repeated_converter_lines until v1.861 (row E29c, review iter-768 nit 2), then
    # ..._the_five_repeated_converter_lines until v1.868 (row E30c), then
    # ..._the_six_repeated_converter_lines until v1.916 (row DOC92, review iter-852 nit 2), then
    # ..._the_seven_repeated_converter_lines until v1.921 (row ENSEMBLE4b)
    commands = expected_commands(readme())
    full = regenerate_commands(readme())
    run = before_slices(full)  # v1.525, v1.530, v1.544, v1.559, v1.561: the twelve slices lines and the seven cascade
    # lines end the step, none of them a repeat
    assert slices_commands() == SLICES_LINES and slices_commands(LCB_SLICES_NOTES) == LCB_SLICES_LINES
    # v1.825: the RouterBench rate-limit lines before the slices, which before_slices takes off too, from v1.832 two
    # v1.861 (row E29c): and the LLMRouterBench one's two replay lines after them, so the step runs 82 lines, 80 before
    # v1.868 (row E30c): and the RouterBench outage block's two after those, 84
    # v1.915 (row ENSEMBLE3b): and the RouterBench panel block's three after those, 87
    # v1.921 (row ENSEMBLE4b): and the LLMRouterBench panel block's three after those, 90
    assert cascade_commands() == CASCADE_LINES and lcb_cascade_commands() == LCB_CASCADE_LINES and len(full) == 90
    assert domain_commands() == DOMAIN_LINES  # v1.561
    assert len(commands) == 49 and len(run) == 59 and run[-12] == ledger_command()
    # v1.832 (row E28d): the fourth repeat is the 12.6 converter line, the `### RouterBench` block's first, which
    # opens the 12.33 block too; it runs once, first, and the 12.33 block's replay lines follow the Longtail-SWE
    # ones, so of the 3 lines of the 12.33 block the step runs 2 (12.34)
    limit = routerbench_limit_commands()
    assert limit[0] == ROUTERBENCH_LINES[0] and full.count(ROUTERBENCH_LINES[0]) == 1
    assert full[:4] == ROUTERBENCH_LINES and full[len(run):len(run) + 2] == ROUTERBENCH_LIMIT_RUN
    assert len(limit) == 3 and sum(full[len(run):].count(line) for line in set(limit)) == 2
    # v1.861 (row E29c): the fifth is the 12.18 converter line, the `### LLMRouterBench` block's first, which opens the
    # 12.7 block too, so of its 3 lines the step runs 2, directly after the 12.33 block's
    other = llmrouterbench_limit_commands()
    assert other[0] == REPEATED and full.count(REPEATED) == 1 and commands.index(REPEATED) < len(commands) // 2
    assert full[len(run) + 2:len(run) + 4] == LLMROUTERBENCH_LIMIT_RUN
    assert len(other) == 3 and sum(full[len(run):].count(line) for line in set(other)) == 2
    # v1.868 (row E30c): the sixth is the 12.6 converter line again, which opens the 12.36 block too, so of its 3 lines
    # the step runs 2, directly after the 12.7 block's
    outage = outage_commands()
    assert outage[0] == ROUTERBENCH_LINES[0] and full.count(ROUTERBENCH_LINES[0]) == 1
    assert full[len(run) + 4:len(run) + 6] == OUTAGE_RUN
    assert len(outage) == 3 and sum(full[len(run):].count(line) for line in set(outage)) == 2
    # v1.915 (row ENSEMBLE3b): the seventh is the 12.6 converter line once more, which opens the 12.4 panel block too,
    # so of its 4 lines the step runs 3, directly after the 12.36 block's (asserted from v1.916, row DOC92)
    panel = panel_commands()
    assert panel[0] == ROUTERBENCH_LINES[0] and full.count(ROUTERBENCH_LINES[0]) == 1
    assert full[len(run) + 6:len(run) + 9] == PANEL_RUN
    assert len(panel) == 4 and sum(full[len(run):].count(line) for line in set(panel)) == 3
    # v1.921 (row ENSEMBLE4b): the eighth is the 12.18 converter line again, which opens LLMRouterBench's 12.4 panel
    # block too, so of its 4 lines the step runs 3, directly after RouterBench's
    llm_panel = llmrouterbench_panel_commands()
    assert llm_panel[0] == REPEATED and full.count(REPEATED) == 1
    assert full[len(run) + 9:len(run) + 12] == LLMROUTERBENCH_PANEL_RUN
    assert len(llm_panel) == 4 and sum(full[len(run):].count(line) for line in set(llm_panel)) == 3
    assert run[-11:-7] == registry_commands() == REGISTRY_LINES  # v1.443
    # v1.472: the third repeat is the 12.23 converter line, which opens the 13.17 block too
    assert registry_delegation_commands() == REGISTRY_DELEGATION_LINES
    assert REGISTRY_DELEGATION_LINES[0] == REGISTRY_LINES[0] and run.count(REGISTRY_LINES[0]) == 1
    assert run[-7:-4] == REGISTRY_DELEGATION_RUN
    assert run[-4:] == longtail_commands() == LONGTAIL_LINES  # v1.489, no repeat
    left_out = []
    for repeated, script in ((REPEATED, "llmrouterbench-delegation"), (RB_REPEATED, "response-bank-delegation")):
        assert commands.count(repeated) == 2 and run.count(repeated) == 1
        second = len(commands) - 1 - commands[::-1].index(repeated)
        assert commands[second + 1].startswith(f"python evidence/{script}/results.py --matrix")
        left_out.append(second)
    assert run == ([c for k, c in enumerate(commands) if k not in left_out] + [ledger_command()]
                   + REGISTRY_LINES + REGISTRY_DELEGATION_RUN + LONGTAIL_LINES)
    # The 12.34 count of the lines it takes from `## Regenerate` blocks, and how many it runs (12.13's until v1.828,
    # row DOC69b, review iter-732 must-fix 1)
    taken = results_md_commands()
    assert len(taken) == 13 and sum(run.count(line) for line in set(taken)) == 12


def test_the_rerun_subsections_are_in_readme_heading_order():
    # v1.278: SUBSECTIONS, which the top comment check and readme_blocks read, is the order of the
    # rerun subsections within the README headings (RouterBench, not rerun until v1.832, is among them).
    section = readme().split(EVIDENCE, 1)[1].split("\n## ", 1)[0]
    headings = re.findall(r"^### (.+)$", section, re.M)
    assert [h for h in headings if h in SUBSECTIONS] == list(SUBSECTIONS)


def test_readme_evidence_intro_names_the_workflow():
    text = readme()
    intro = text.split(EVIDENCE, 1)[1].strip("\n").split("\n\n", 1)[0]
    assert intro.startswith("Each dataset here already holds")
    assert intro.endswith(" " + readme_sentence(text))
    assert text.count("(.github/workflows/evidence.yml)") == 1


def swap(lines, i, j):
    lines = list(lines)
    lines[i], lines[j] = lines[j], lines[i]
    return lines


def regenerate_lines(text):
    head, rest = text.split("        run: |\n", 1)
    body = rest.split("      - name: Compare\n", 1)
    return head, body[0].rstrip("\n").split("\n"), body[1]


def run_commands(text):
    """The commands `Regenerate` runs, in order, each stripped and without its `timed `, the timer line left out
    (v1.842, row CI40)."""
    lines = [raw.strip() for raw in regenerate_lines(text)[1]]
    assert lines[0] == TIMER and all(line.startswith(TIMED) for line in lines[1:])
    return [line[len(TIMED):] for line in lines[1:]]


def with_lines(text, change):
    head, lines, tail = regenerate_lines(text)
    return head + "        run: |\n" + "\n".join(change(lines)) + "\n      - name: Compare\n" + tail


def llmrouterbench_sha256():
    """The LLMRouterBench converter's pinned `SHA256`, read from its source (standard library only)."""
    found = re.findall(r'^SHA256 = "([0-9a-f]{64})"$', LLMROUTERBENCH.read_text(encoding="utf-8"), re.M)
    assert len(found) == 1
    return found[0]


def with_repeat(lines):
    """The Regenerate lines with the repeated converter line run again before the 13.13 script."""
    at = [k for k, line in enumerate(lines) if "llmrouterbench-delegation/results.py --matrix" in line]
    assert len(at) == 1
    return lines[:at[0]] + ["          " + TIMED + REPEATED] + lines[at[0]:]  # behind `timed ` from v1.842


MUTANTS = {
    "a command dropped": lambda t: with_lines(t, lambda ls: ls[:3] + ls[4:]),
    "two commands swapped": lambda t: with_lines(t, lambda ls: swap(ls, 1, 5)),  # the timer line kept (v1.842)
    # behind `timed ` from v1.843 (row T110, review iter-747 should-fix 1), so it fails the README-order check alone
    "an extra command": lambda t: with_lines(t, lambda ls: ls + ["          timed echo extra"]),
    "a path filter dropped": lambda t: t.replace('      - "pyproject.toml"\n', "", 1),
    "a write permission": lambda t: t.replace("  contents: read\n", "  contents: write\n", 1),
    "a secret": lambda t: t.replace(f"run: {WORKFLOW_INSTALL}\n",
                                    f"run: {WORKFLOW_INSTALL}\n"
                                    "        env:\n          TOKEN: ${{ secrets.TOKEN }}\n", 1),
    "the compare step without variants.json": lambda t: t.replace(
        "evidence/delegation/variants.json evidence/tau2-bench-delegation/results.json",
        "evidence/tau2-bench-delegation/results.json", 1),
    "the compare step without llmrouterbench": lambda t: t.replace(
        "evidence/livecodebench/results.json evidence/llmrouterbench/results.json",
        "evidence/livecodebench/results.json", 1),
    "the compare step without pooled.json": lambda t: t.replace(
        "evidence/tau2-bench-delegation/results.json evidence/tau2-bench-delegation/pooled.json ",
        "evidence/tau2-bench-delegation/results.json ", 1),
    # v1.200: the LLMRouterBench delegation file, last in command order
    "the compare step without llmrouterbench delegation": lambda t: t.replace(
        "evidence/tau2-bench-delegation/pooled.json evidence/llmrouterbench-delegation/results.json ",
        "evidence/tau2-bench-delegation/pooled.json ", 1),
    # v1.316: the response-bank delegation file, now last in command order
    "the compare step without the response-bank delegation": lambda t: t.replace(
        "evidence/llmrouterbench-delegation/results.json evidence/response-bank-delegation/results.json ",
        "evidence/llmrouterbench-delegation/results.json ", 1),
    # v1.397: the ledger hand-off file and its line, after the README ones
    "the compare step without the ledger hand-off": lambda t: t.replace(
        "evidence/response-bank-delegation/results.json evidence/ledger-handoff/results.json ",
        "evidence/response-bank-delegation/results.json ", 1),
    "the ledger line dropped": lambda t: with_lines(t, lambda ls: [line for line in ls if line.strip() != TIMED + LEDGER_LINE]),
    # v1.443: the registry-pair file and its evaluate line
    "the compare step without the registry pair": lambda t: t.replace(
        " evidence/ledger-handoff/results.json evidence/registry-pair/results.json ",
        " evidence/ledger-handoff/results.json ", 1),
    "a registry-pair line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + REGISTRY_LINES[1]]),
    # v1.472: the registry-pair delegation file, last in command order, and its script line
    "the compare step without the registry-pair delegation": lambda t: t.replace(
        " evidence/registry-pair/results.json evidence/registry-pair-delegation/results.json ",
        " evidence/registry-pair/results.json ", 1),
    "a registry-pair delegation line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + REGISTRY_DELEGATION_RUN[0]]),
    # v1.489: the Longtail-SWE file, last in command order, its converter line and the `pyarrow` install
    "the compare step without the Longtail-SWE file": lambda t: t.replace(
        " evidence/registry-pair-delegation/results.json evidence/longtail-swe/results.json ",
        " evidence/registry-pair-delegation/results.json ", 1),
    "a Longtail-SWE line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + LONGTAIL_LINES[0]]),
    "the install line without pyarrow": lambda t: t.replace(f"run: {WORKFLOW_INSTALL}\n", f"run: {INSTALL}\n", 1),
    # v1.825: the RouterBench rate-limit file, after the Longtail-SWE one, its replay line and the extra's pandas
    "the compare step without the RouterBench rate-limit file": lambda t: t.replace(
        " evidence/longtail-swe/results.json evidence/routerbench/rate-limits.json ",
        " evidence/longtail-swe/results.json ", 1),
    "a RouterBench rate-limit line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + ROUTERBENCH_LIMIT_LINES[1]]),
    "the install line without pandas": lambda t: t.replace(f"run: {WORKFLOW_INSTALL}\n", f"run: {PYARROW_INSTALL}\n", 1),
    # v1.861 (row E29c): the LLMRouterBench rate-limit file, after RouterBench's, and its replay line
    "the compare step without the LLMRouterBench rate-limit file": lambda t: t.replace(
        " evidence/routerbench/rate-limits.json evidence/llmrouterbench/rate-limits.json ",
        " evidence/routerbench/rate-limits.json ", 1),
    "an LLMRouterBench rate-limit line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + LLMROUTERBENCH_LIMIT_LINES[1]]),
    # v1.868 (row E30c): the RouterBench outage file, after LLMRouterBench's rate-limit one, and its replay line
    "the compare step without the RouterBench outage file": lambda t: t.replace(
        " evidence/llmrouterbench/rate-limits.json evidence/routerbench/outage.json ",
        " evidence/llmrouterbench/rate-limits.json ", 1),
    "a RouterBench outage line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + OUTAGE_LINES[1]]),
    # v1.915 (row ENSEMBLE3b): the RouterBench panel file, after the outage one, and its script line
    "the compare step without the RouterBench panel file": lambda t: t.replace(
        " evidence/routerbench/outage.json evidence/routerbench/panel.json ",
        " evidence/routerbench/outage.json ", 1),
    "a RouterBench panel line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + PANEL_LINES[2]]),
    # v1.921 (row ENSEMBLE4b): the LLMRouterBench panel file, after RouterBench's, and its script line
    "the compare step without the LLMRouterBench panel file": lambda t: t.replace(
        " evidence/routerbench/panel.json evidence/llmrouterbench/panel.json ",
        " evidence/routerbench/panel.json ", 1),
    "an LLMRouterBench panel line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + LLMROUTERBENCH_PANEL_LINES[2]]),
    # v1.832 (row E28d): the RouterBench results file, first in command order, and its evaluate line
    "the compare step without the RouterBench results file": lambda t: t.replace(
        " -- evidence/routerbench/results.json evidence/autobench-2026/results.json ",
        " -- evidence/autobench-2026/results.json ", 1),
    # v1.525: the last AutoBench slice file, last in command order, and the slices converter line
    "the compare step without a slice file": lambda t: t.replace(
        " evidence/autobench-2026/slices-skill.json evidence/autobench-2026/slices-difficulty-min10.json "
        "evidence/autobench-2026/slices-skill-min10.json ",
        " evidence/autobench-2026/slices-skill.json evidence/autobench-2026/slices-difficulty-min10.json ", 1),
    "the slices converter line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + SLICES_LINES[0]]),
    # v1.530: the LiveCodeBench slice file, last in command order, and its converter line
    "the compare step without the LiveCodeBench slice file": lambda t: t.replace(
        " evidence/autobench-2026/slices-skill-min10.json evidence/livecodebench/slices-difficulty.json ",
        " evidence/autobench-2026/slices-skill-min10.json ", 1),
    "the LiveCodeBench slices converter line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + LCB_SLICES_LINES[0]]),
    # v1.544: the cascades file, last in command order, and the replay line
    "the compare step without the cascades file": lambda t: t.replace(
        " evidence/livecodebench/slices-difficulty.json evidence/tau2-bench/cascades.json ",
        " evidence/livecodebench/slices-difficulty.json ", 1),
    "the cascade replay line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + CASCADE_LINES[0]]),
    # v1.559: the LiveCodeBench cascades file, last in command order, and its replay line
    "the compare step without the LiveCodeBench cascades file": lambda t: t.replace(
        " evidence/tau2-bench/cascades-domains.json evidence/livecodebench/cascades.json\n",
        " evidence/tau2-bench/cascades-domains.json\n", 1),  # v1.561: the per-domain file comes before it
    # v1.561: the tau2-bench per-domain file, between the two cascades files, and its line
    "the compare step without the tau2-bench per-domain file": lambda t: t.replace(
        " evidence/tau2-bench/cascades.json evidence/tau2-bench/cascades-domains.json ",
        " evidence/tau2-bench/cascades.json ", 1),
    "the tau2-bench per-domain line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + DOMAIN_LINES[0]]),
    "the LiveCodeBench cascade replay line dropped": lambda t: with_lines(
        t, lambda ls: [line for line in ls if line.strip() != TIMED + LCB_CASCADE_LINES[0]]),
    # v1.299: the response-bank file, directly after the LLMRouterBench one
    "the compare step without the response bank": lambda t: t.replace(
        "evidence/llmrouterbench/results.json evidence/response-bank/results.json ",
        "evidence/llmrouterbench/results.json ", 1),
    "checkout with credentials": lambda t: t.replace("persist-credentials: false",
                                                     "persist-credentials: true", 1),
    "a job shell without pipefail": lambda t: t.replace(
        "    runs-on: ubuntu-24.04\n",
        "    runs-on: ubuntu-24.04\n    defaults:\n      run:\n        shell: bash -e\n", 1),
    "a skipped Regenerate": lambda t: t.replace(
        "      - name: Regenerate\n", "      - name: Regenerate\n        if: false\n", 1),
    "a Compare that may fail": lambda t: t.replace(
        "      - name: Compare\n", "      - name: Compare\n        continue-on-error: true\n", 1),
    "Regenerate in another folder": lambda t: t.replace(
        "      - name: Regenerate\n",
        "      - name: Regenerate\n        working-directory: elsewhere\n", 1),
    "a step shell override": lambda t: t.replace(
        "      - name: Compare\n", "      - name: Compare\n        shell: sh\n", 1),
    "a comment in Regenerate": lambda t: with_lines(t, lambda ls: ls[:1] + ["          # x"] + ls[1:]),
    "a job after the steps": lambda t: t + "  other:\n    runs-on: ubuntu-24.04\n",
    "the time limit dropped": lambda t: t.replace(LIMIT_LINE + "\n", "", 1),
    "the time limit raised by a minute": lambda t: t.replace(
        LIMIT_LINE + "\n", f"    timeout-minutes: {TIMEOUT_MINUTES + 1}\n", 1),
    "the time limit at GitHub's default": lambda t: t.replace(
        LIMIT_LINE + "\n", "    timeout-minutes: 360\n", 1),
    "the time limit on Regenerate instead": lambda t: t.replace(LIMIT_LINE + "\n", "", 1).replace(
        "      - name: Regenerate\n", f"      - name: Regenerate\n        timeout-minutes: {TIMEOUT_MINUTES}\n", 1),
    "the time-limit sentence dropped": lambda t: t.replace(
        f"# The job's time limit of {TIMEOUT_MINUTES} minutes", "# The job's limit", 1),
    # v1.215: the repeated-line rule
    "the repeated converter line kept": lambda t: with_lines(t, with_repeat),
    "the repeated-line sentence dropped": lambda t: t.replace(
        "# A README line identical to one already run in the step is not run again when no line\n"
        "# between them names one of its files except to read it (DESIGN.md 12.34).\n", "", 1),
    # v1.251: no cache between runs, so each run checks that the sources still serve the pinned files
    "a cache step before Install": lambda t: t.replace(
        "      - name: Install\n",
        "      - uses: actions/cache@v5\n        with:\n"
        "          path: ~/.cache/ai-model-routing-evidence/llmrouterbench\n"
        f"          key: llmrouterbench-{llmrouterbench_sha256()}\n"
        "      - name: Install\n", 1),
    "a pip cache on setup-python": lambda t: t.replace(
        '          python-version: "3.12"\n', '          python-version: "3.12"\n          cache: pip\n', 1),
    # v1.278: the top comment's list of the rerun subsections, and its width
    # v1.832 (row E28d): the comment's lines reflowed for RouterBench, the first name
    "a subsection dropped from the top comment": lambda t: t.replace(
        "# AutoBench judges, tau2-bench, LiveCodeBench,", "# AutoBench judges, tau2-bench,", 1),
    "two top comment lines joined": lambda t: t.replace(
        "RouterBench, AutoBench,\n# AutoBench judges,", "RouterBench, AutoBench, AutoBench judges,", 1),
    # v1.842 (row CI40): the timer line, a command behind it, and the failing status it returns
    "the timer line dropped": lambda t: with_lines(t, lambda ls: ls[1:]),
    "a command not behind the timer": lambda t: with_lines(
        t, lambda ls: ls[:2] + [ls[2].replace(TIMED, "", 1)] + ls[3:]),
    "a timer that drops a failing status": lambda t: t.replace(' return "$status"; }\n', " return 0; }\n", 1),
    # v1.843 (row T110): a command's stderr redirected, which takes its seconds line out of the log
    "a command's stderr redirected": lambda t: with_lines(t, lambda ls: ls[:1] + [ls[1] + " 2> err.txt"] + ls[2:]),
}
# v1.843 (row T110, review iter-747 should-fix 1): each mutant that edits only `Regenerate` command lines, with its
# full problem list, so a comment line or an extra command fails the README-order check alone and the timer checks
# fire on no mutant but their own (the timer mutants are TIMER_MUTANTS, the repeated line REPEAT_MUTANTS)
REGENERATE_MUTANTS = {
    "a command dropped": [ORDER_PROBLEM],
    "two commands swapped": [ORDER_PROBLEM],
    "an extra command": [ORDER_PROBLEM],
    "a comment in Regenerate": [ORDER_PROBLEM],
    "the ledger line dropped": [ORDER_PROBLEM],
    "a registry-pair line dropped": [ORDER_PROBLEM],
    "a registry-pair delegation line dropped": [ORDER_PROBLEM],
    "a Longtail-SWE line dropped": [ORDER_PROBLEM],
    "a RouterBench rate-limit line dropped": [ORDER_PROBLEM],
    "an LLMRouterBench rate-limit line dropped": [ORDER_PROBLEM],  # v1.861 (row E29c)
    "a RouterBench outage line dropped": [ORDER_PROBLEM],  # v1.868 (row E30c)
    "a RouterBench panel line dropped": [ORDER_PROBLEM],  # v1.915 (row ENSEMBLE3b)
    "an LLMRouterBench panel line dropped": [ORDER_PROBLEM],  # v1.921 (row ENSEMBLE4b)
    "the slices converter line dropped": [ORDER_PROBLEM],
    "the LiveCodeBench slices converter line dropped": [ORDER_PROBLEM],
    "the cascade replay line dropped": [ORDER_PROBLEM],
    "the tau2-bench per-domain line dropped": [ORDER_PROBLEM],
    "the LiveCodeBench cascade replay line dropped": [ORDER_PROBLEM],
    "a command's stderr redirected": [STDERR_PROBLEM, ORDER_PROBLEM],
}
TIMER_MUTANTS = {
    "the timer line dropped": TIMER_PROBLEM,
    "a command not behind the timer": TIMED_PROBLEM,
    "a timer that drops a failing status": TIMER_PROBLEM,
}
CACHE_MUTANTS = {
    "a cache step before Install": f"step names {[None, None, None] + STEP_NAMES[2:]}",
    "a pip cache on setup-python": "setup-python is not one ci.yml Python",
}
REPEAT_MUTANTS = {
    "the repeated converter line kept": "Regenerate is not the README commands in order",
    "the repeated-line sentence dropped": REPEAT_PROBLEM,
}
COMMENT_MUTANTS = {
    "a subsection dropped from the top comment": SUBSECTION_PROBLEM,
    "two top comment lines joined": WIDTH_PROBLEM,
}
TIME_LIMIT_MUTANTS = {
    "the time limit dropped": LIMIT_PROBLEM,
    "the time limit raised by a minute": LIMIT_PROBLEM,
    "the time limit at GitHub's default": LIMIT_PROBLEM,
    "the time limit on Regenerate instead": LIMIT_PROBLEM,
    "the time-limit sentence dropped": SENTENCE_PROBLEM,
}


def test_the_mutant_count_is_the_one_design_states():
    assert len(MUTANTS) == 66  # v1.921 (row ENSEMBLE4b): the LLMRouterBench panel file and its script line, 64 before;
    # v1.915 (row ENSEMBLE3b): the RouterBench panel file and its script line, 62 before;
    # v1.868 (row E30c): the RouterBench outage file and its replay line, 60 before;
    # v1.861 (row E29c): the LLMRouterBench rate-limit file and its replay line, 58 before;
    # v1.843 (row T110): the stderr mutant, 57 before;
    # v1.842 (row CI40): the three timer mutants, 54 before;
    # v1.489: the Longtail-SWE Compare file, its converter line and the pyarrow pin;
    # v1.525: a slice file in Compare and the slices converter line; v1.530: the LiveCodeBench ones; v1.544: the
    # cascades file and the replay line; v1.559: the LiveCodeBench ones; v1.561: the per-domain file and its line;
    # v1.825: the RouterBench rate-limit file, its replay line and the extra's pandas; v1.832: the RouterBench
    # results file in Compare, for the RouterBench reason dropped from the top comment
    assert len(CACHE_MUTANTS) == 2 and set(CACHE_MUTANTS) <= set(MUTANTS)
    assert len(TIME_LIMIT_MUTANTS) == 5 and set(TIME_LIMIT_MUTANTS) <= set(MUTANTS)
    assert len(REPEAT_MUTANTS) == 2 and set(REPEAT_MUTANTS) <= set(MUTANTS)
    assert len(COMMENT_MUTANTS) == 2 and set(COMMENT_MUTANTS) <= set(MUTANTS)
    assert len(TIMER_MUTANTS) == 3 and set(TIMER_MUTANTS) <= set(MUTANTS)
    assert len(REGENERATE_MUTANTS) == 19 and set(REGENERATE_MUTANTS) <= set(MUTANTS)  # v1.843 (row T110), 15 until v1.861,
    # 16 until v1.868 (row E30c), 17 until v1.915 (row ENSEMBLE3b), 18 until v1.921 (row ENSEMBLE4b)
    assert not set(REGENERATE_MUTANTS) & (set(TIMER_MUTANTS) | set(REPEAT_MUTANTS))


@pytest.mark.parametrize("name", sorted(REPEAT_MUTANTS))
def test_a_repeat_mutant_fails_on_the_one_check_it_names(name):
    text = workflow_text()
    mutant = MUTANTS[name](text)
    assert mutant != text, name
    assert problems(mutant, readme(), CI.read_text(encoding="utf-8")) == [REPEAT_MUTANTS[name]], name


@pytest.mark.parametrize("name", sorted(COMMENT_MUTANTS))
def test_a_comment_mutant_fails_on_the_one_check_it_names(name):
    # v1.278 (row T4): the joined lines leave the joined comment as it was, so width alone fails.
    text = workflow_text()
    mutant = MUTANTS[name](text)
    assert mutant != text, name
    assert problems(mutant, readme(), CI.read_text(encoding="utf-8")) == [COMMENT_MUTANTS[name]], name


@pytest.mark.parametrize("name", sorted(CACHE_MUTANTS))
def test_a_cache_mutant_fails_on_the_one_check_it_names(name):
    # v1.251 (row CI9): the workflow keeps no cache between runs, and the step checks hold it.
    text = workflow_text()
    mutant = MUTANTS[name](text)
    assert mutant != text, name
    assert problems(mutant, readme(), CI.read_text(encoding="utf-8")) == [CACHE_MUTANTS[name]], name


def test_the_design_no_cache_bullet_names_the_converter_sha256_constant():
    bullets = [line for line in DESIGN.read_text(encoding="utf-8").split("\n")
               if line.startswith("- No cache between runs (v1.251, row CI9): ")]
    assert len(bullets) == 1
    assert "the workflow keeps no cache, by choice" in bullets[0]
    assert "keyed on the LLMRouterBench converter's pinned `SHA256`" in bullets[0]
    # v1.252 (review iter-173 nit 2): the committed workflow holds no key on the pinned file.
    assert llmrouterbench_sha256() not in workflow_text()


def test_the_time_limit_is_ten_times_the_slowest_run_in_whole_five_minutes():
    assert TIMEOUT_MINUTES == 5 * math.ceil(10 * SLOWEST_RUN_SECONDS / 60 / 5)
    assert TIMEOUT_MINUTES < 360


def test_the_design_time_limit_bullet_gives_the_value_and_its_basis_run():
    bullets = [line for line in DESIGN.read_text(encoding="utf-8").split("\n")
               if line.startswith("- Time limit and retries (")]
    assert len(bullets) == 1
    bullet = bullets[0]
    assert f"sets `timeout-minutes: {TIMEOUT_MINUTES}`" in bullet
    # v1.374 (review iter-238 must-fix 1): the Tests sentence names the same limit line.
    assert f"the `runs-on` line and `{LIMIT_LINE}`, in that order" in bullet
    _, marker, rest = bullet.partition(
        "Basis (v1.217, row E17h; restated v1.225, row E17i, v1.268, row CI10, v1.301, row CI11, "
        "v1.302, row CI12, v1.321, row CI14, v1.374, row CI15, v1.395, row CI16, v1.398, row CI18, "
        "v1.399, row CI19, v1.401, row CI21, v1.407, row CI22, v1.442, row CI24, and v1.846, row CI25): ")
    assert marker
    # v1.391 (row DOC26): the basis ends at the one history pointer; the earlier bases, their runs and
    # where their time went are in CHANGELOG.md, so the bullet holds no history sentence and none of
    # the earlier basis runs (v1.152 to v1.321), and a restatement moves the basis it replaces there.
    basis, pointer, _ = rest.partition(f" (history: CHANGELOG.md {TIME_LIMIT_HISTORY}). ")
    assert pointer and bullet.count("(history: CHANGELOG.md ") == 1
    assert not re.search(r"The v1\.\d+ basis (?:was|is)|Where the time went", bullet)
    for run in EARLIER_BASIS_RUNS:
        assert run not in bullet, run
    assert ("A change of the value states its new basis in this bullet in the same commit, and the basis it "
            "replaces goes to that commit's CHANGELOG.md line, its version joining this bullet's history pointer, "
            "never to a history sentence here (v1.391, row DOC26)") in basis
    assert len(bullet.encode("utf-8")) <= 6_000
    # v1.401 (row CI21): the basis is the slowest run on main whatever its lines, so the bullet names no
    # line set, a change of the lines keeps the value, and the bullet says why an overstated limit is cheap.
    # Review iter-261 should-fix 2: a failed or cancelled run is no basis, so the limit stays under 360.
    assert basis.startswith("the slowest successful run of this workflow on `main`, whatever `Regenerate` lines it ran "
                            "(v1.401, row CI21). ")
    assert "a change of the lines keeps the value and its basis" in basis
    assert "it only bounds a stalled download, far under GitHub's 360-minute default" in basis
    for gone in ("lines in force", "on these lines", "starts the basis again", "`### "):
        assert gone not in bullet, gone
    assert re.search(rf"run {SLOWEST_RUN_ID} on `{SLOWEST_RUN_SHA}`, which took {SLOWEST_RUN_SECONDS} seconds "
                     "from its start to its last update", basis)
    # v1.407 (row CI22): a run that was rerun counts by its latest attempt, timed from that attempt's
    # start, and the basis names the attempt when it is a rerun.
    assert ("(v1.401, row CI21). A run that was rerun counts by its latest attempt, the one `gh run list` "
            "reports, from that attempt's start, since a rerun downloads every file again (v1.407, row CI22). "
            ) in basis
    assert "all on `main` and all successful by their latest attempt, the slowest is " in basis
    # v1.846 (row CI25): the basis reads the newest BASIS_WINDOW runs, since ten times an older one passes
    # GitHub's 360 minutes; the Why sentence names no count, as its run is older
    # v1.847 (row T112): the run of 3,097 seconds is the slowest of all, so the next sentences can say the
    # window ends no run that passed
    assert (f"(v1.407, row CI22). From v1.846 (row CI25) the basis is the slowest of the {BASIS_WINDOW} runs that "
            f"`gh run list --limit {BASIS_WINDOW}` returns, since ten times the slowest of all, "
            f"{OLDER_SLOWEST_SECONDS:,} seconds, passes 360 minutes. Every such run counts, ") in basis
    assert 5 * math.ceil(10 * OLDER_SLOWEST_SECONDS / 60 / 5) == 520 > 360
    assert OLDER_SLOWEST_SECONDS > SLOWEST_RUN_SECONDS
    assert f"Of the {BASIS_WINDOW} runs of this workflow that `gh run list --limit {BASIS_WINDOW}` returned at " in basis
    # v1.847 (row T112, review iter-752 should-fix 1): what the window held and what it leaves out, and that the
    # limit ends none of the runs it leaves out; stalls stay row CI30's
    days = (datetime.date.fromisoformat(BASIS_DATE) - datetime.date.fromisoformat(WINDOW_FROM)).days
    # v1.848 (row T113, review iter-753 nit 1): the window's length is no reason for its count, so it left the
    # bullet; every run over the basis is from LAST_SLOWER_DATE or before, so any window from the day after reads
    # the same basis
    assert days == 5 and f"returned at v1.846 ({BASIS_DATE}), all on " in basis and "five days of runs" not in bullet
    assert set(OLDER_RUN_DATES) == set(OLDER_RUNS) and max(OLDER_RUN_DATES.values()) == LAST_SLOWER_DATE
    assert LAST_SLOWER_DATE < SAME_BASIS_FROM <= WINDOW_FROM and OLDER_RUN_DATES[SPREAD_RUN[0]] == SPREAD_RUN[1]
    last_slower = datetime.date.fromisoformat(LAST_SLOWER_DATE)
    assert datetime.date.fromisoformat(SAME_BASIS_FROM) - last_slower == datetime.timedelta(days=1)
    gaps = [gap for run in STALL_GAPS.values() for gap in run]
    assert set(STALL_GAPS) | {SPREAD_RUN[0]} == set(OLDER_RUNS) and len(STALL_GAPS) == 3
    assert sorted(len(run) for run in STALL_GAPS.values()) == [1, 2, 2] and SPREAD_RUN[2] < min(gaps)
    assert min(OLDER_RUNS.values()) > SLOWEST_RUN_SECONDS and max(OLDER_RUNS.values()) == OLDER_SLOWEST_SECONDS
    assert TIMEOUT_MINUTES * 60 > 2 * OLDER_SLOWEST_SECONDS
    # v1.848 (row T113, review iter-753 nits 1 and 2): the older runs' last date and the gap's unit; v1.849 (row
    # T114, review iter-754 nit 3): the window is one of the newest runs, and (for room) the sentence on the basis
    # run's replay seconds left 12.13 for 12.33's seeds bullet, which states them
    assert (f"so {TIMEOUT_MINUTES}. The older runs over {SLOWEST_RUN_SECONDS} seconds, all by {LAST_SLOWER_DATE}, so "
            f"any window of the newest runs that starts on or after {SAME_BASIS_FROM} reads this basis, are three "
            f"slowed by one or two "
            f"stalled downloads of {min(gaps):,} to {max(gaps):,} seconds each (row CI30) and run {SPREAD_RUN[0]} "
            f"({OLDER_RUNS[SPREAD_RUN[0]]} seconds, {SPREAD_RUN[1]}), whose longest log gap was {SPREAD_RUN[2]} "
            f"seconds; {TIMEOUT_MINUTES} minutes ends none of them (v1.847, row T112). By the rule ") in basis
    assert "(attempt 1; its" not in basis and "header line directly after" not in bullet
    assert f"so any window from {SAME_BASIS_FROM} " not in bullet and "352.508" not in bullet
    assert "By its `seconds:` lines (v1.842)" not in bullet
    assert DESIGN.read_text(encoding="utf-8").count(
        f"the first five-seed run, {SLOWEST_RUN_ID}, took {SLOWEST_RUN_SECONDS} s, 352.508 s of it the replay's "
        "line, row E28f") == 1
    assert "the first of this workflow's runs to fail on a download" in bullet and " runs above" not in bullet
    # v1.848 (row T113, review iter-753 should-fix 2): the trimmed form, which names the attempt and no job or
    # step seconds, pinned whether or not the basis run was rerun
    if SLOWEST_RUN_ATTEMPT > 1:
        assert f"to its last update (attempt {SLOWEST_RUN_ATTEMPT}, a rerun); the limit is ten times " in basis
    else:
        assert "to its last update (attempt 1); the limit is ten times " in basis and "a rerun)" not in basis
    assert "a rerun; its" not in basis and "jobs API" not in bullet
    tenfold = 10 * SLOWEST_RUN_SECONDS
    assert f"{tenfold:,} seconds is {tenfold / 60:.1f} minutes, so {TIMEOUT_MINUTES}." in basis
    # v1.225: the run length past which the rule gives more than the value in force, six times
    # the value in seconds, so the next restatement is named in step with the value.
    assert f"so a run over {6 * TIMEOUT_MINUTES} seconds restates the value (v1.225), and no run lowers it" in basis
    assert 5 * math.ceil(10 * 6 * TIMEOUT_MINUTES / 60 / 5) == TIMEOUT_MINUTES
    assert 5 * math.ceil(10 * (6 * TIMEOUT_MINUTES + 1) / 60 / 5) == TIMEOUT_MINUTES + 5
    # v1.400 (row T9, review iter-258 should-fix 1): the seconds, runs and minutes of the Tests, band and
    # comment sentences are the constants', so a restatement that leaves one stale fails, and the basis
    # names one count of the runs it read in both places it gives it.
    assert (f"By the rule {6 * TIMEOUT_MINUTES + 1} to {6 * (TIMEOUT_MINUTES + 5)} seconds gives "
            f"{TIMEOUT_MINUTES + 5}, so a run over {6 * TIMEOUT_MINUTES} seconds") in basis
    assert f"ends, after the runner sentences, with the sentence `{LIMIT_SENTENCE}` Tests in " in bullet
    tests = bullet.split(" Tests in `tests/test_evidence_workflow.py` require ", 1)[1]
    for pinned in (f"ten times the recorded {SLOWEST_RUN_SECONDS} seconds rounded up to whole five minutes "
                   "and under 360,",
                   f"the run {SLOWEST_RUN_ID} and its {SLOWEST_RUN_SECONDS} seconds in one clause (v1.218), "
                   f"the arithmetic to {TIMEOUT_MINUTES} and",
                   f"six times the value in seconds ({6 * TIMEOUT_MINUTES}),",
                   f"each of {len(TIME_LIMIT_MUTANTS)} broken workflows fails the time-limit check it names",
                   f"raised by a minute (to {TIMEOUT_MINUTES + 1}), set to 360,",
                   "(v1.401, row CI21) the rule to name no line set, a line change to keep the value and the "
                   "replaced basis run to be the faster, and (v1.407, row CI22) a rerun to count by its latest "
                   "attempt, and (v1.846, row CI25; v1.847, row T112) the basis to read the newest 60 runs, and why;"):
        assert pinned in tests, pinned
    counts = re.findall(r"\b[Oo]f the ([\d,]+) runs\b", bullet)
    assert len(counts) == 2 and counts[0] == counts[1] == str(BASIS_WINDOW), counts
    assert f"(v1.846, row CI25; v1.847, row T112) the basis to read the newest {BASIS_WINDOW} runs, and why;" in tests
    # v1.847 (row T112, review iter-752 nit 1): about ten times the slowest of the window, not of every run
    assert round(TIMEOUT_MINUTES * 60 / SLOWEST_RUN_SECONDS) == 10 and TIMEOUT_MINUTES * 60 / OLDER_SLOWEST_SECONDS < 3
    assert "about ten times its slowest run" not in bullet and "about ten times its slowest run" not in workflow_text()


def test_the_restating_changelog_line_names_the_new_basis_and_the_one_it_replaces():
    versions = TIME_LIMIT_HISTORY.split(", ")
    version, run, seconds, sha = REPLACED_BASIS
    assert versions[-1] == RESTATING_VERSION and version in versions[:-1]
    assert EARLIER_BASIS_RUNS[0] == str(run) and str(SLOWEST_RUN_ID) not in EARLIER_BASIS_RUNS
    assert seconds < SLOWEST_RUN_SECONDS  # v1.401 (row CI21): no run lowers the value
    lines = [line for line in CHANGELOG.read_text(encoding="utf-8").split("\n")
             if line.startswith(f"- {RESTATING_VERSION} (")]
    assert len(lines) == 1
    line = lines[0]
    old_minutes = 5 * math.ceil(10 * seconds / 60 / 5)
    assert f"`timeout-minutes` goes from {old_minutes} to {TIMEOUT_MINUTES}, " in line
    assert f"ten times the {SLOWEST_RUN_SECONDS} seconds of run {SLOWEST_RUN_ID} on `{SLOWEST_RUN_SHA}`, " in line
    assert f"The {version} basis it replaces is the {seconds} seconds of run {run} on `{sha}`, " in line
    assert f"over {6 * TIMEOUT_MINUTES} seconds restates it" in line


@pytest.mark.parametrize("name", sorted(TIME_LIMIT_MUTANTS))
def test_a_time_limit_mutant_fails_on_the_check_it_names(name):
    text = workflow_text()
    mutant = MUTANTS[name](text)
    assert mutant != text, name
    assert TIME_LIMIT_MUTANTS[name] in problems(mutant, readme(), CI.read_text(encoding="utf-8")), name


@pytest.mark.parametrize("name", ["the compare step without llmrouterbench",
                                  "the compare step without llmrouterbench delegation",
                                  "the compare step without pooled.json",
                                  "the compare step without the response bank",
                                  "the compare step without the ledger hand-off",  # v1.397, row E23c
                                  "the compare step without the registry pair",  # v1.443, row E24e
                                  "the compare step without the registry-pair delegation",  # v1.472, row E25c
                                  "the compare step without the Longtail-SWE file",  # v1.489, row E26d
                                  "the compare step without the RouterBench rate-limit file",  # v1.825, row E28c
                                  "the compare step without the RouterBench results file",  # v1.832, row E28d
                                  "the compare step without the LLMRouterBench rate-limit file",  # v1.861, row E29c
                                  "the compare step without the RouterBench outage file",  # v1.868, row E30c
                                  "the compare step without the RouterBench panel file",  # v1.915, row ENSEMBLE3b
                                  "the compare step without the LLMRouterBench panel file",  # v1.921, row ENSEMBLE4b
                                  "the compare step without a slice file",  # v1.525, row STRAT3g
                                  "the compare step without the LiveCodeBench slice file",  # v1.530, row STRAT3i
                                  "the compare step without the cascades file",  # v1.544, row ESC3e
                                  "the compare step without the LiveCodeBench cascades file",  # v1.559, row ESC3i
                                  "the compare step without the tau2-bench per-domain file",  # v1.561, row ESC3s
                                  "the compare step without the response-bank delegation",  # v1.392, row DOC21c
                                  "the compare step without variants.json"])
def test_a_compare_mutant_fails_on_the_compare_line_alone(name):
    # v1.85 review: a mutant that broke a Regenerate line instead would pass the test below.
    mutant = MUTANTS[name](workflow_text())
    assert problems(mutant, readme(), CI.read_text(encoding="utf-8")) == [
        "Compare is not the diff of the committed results"], name


@pytest.mark.parametrize("name", sorted(MUTANTS))
def test_a_broken_workflow_fails_the_check(name):
    text = workflow_text()
    mutant = MUTANTS[name](text)
    assert mutant != text, name
    assert problems(mutant, readme(), CI.read_text(encoding="utf-8")), name


# --- v1.49: one pinned runner image for both workflows --------------------------------------

PINNED = re.compile(r"^    runs-on: (ubuntu-\d\d\.\d\d)$", re.M)


def comment_above_jobs(text):
    """The column-0 `# ` comment lines directly above `jobs:`, joined with spaces."""
    lines = []
    for line in reversed(text.split("\njobs:\n", 1)[0].split("\n")):
        if not line.startswith("# "):
            break
        lines.insert(0, line[2:])
    return " ".join(lines)


def is_date(text):
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def runner_problems(ci_text, text):
    """Every way the two workflows break the v1.49 runner clause of DESIGN 12.13."""
    found, labels = [], []
    for name, body in (("ci.yml", ci_text), ("evidence.yml", text)):
        runs_on = re.findall(r"^\s*runs-on:.*$", body, re.M)
        pinned = PINNED.findall(body)
        if len(runs_on) != 1 or len(pinned) != 1:
            found.append(f"{name} does not run on one versioned ubuntu image")
            continue
        labels.append(pinned[0])
        dated = re.search(rf"pinned to the {re.escape(pinned[0])} image \((\d{{4}}-\d\d-\d\d), ",
                          comment_above_jobs(body))
        if not dated or not is_date(dated.group(1)):
            found.append(f"{name} has no dated comment above jobs: naming {pinned[0]}")
    if len(set(labels)) > 1:
        found.append("the two workflows run on different images")
    return found


def test_both_workflows_run_on_one_pinned_image():
    ci_text = CI.read_text(encoding="utf-8")
    assert runner_problems(ci_text, workflow_text()) == []
    assert PINNED.findall(ci_text) == PINNED.findall(workflow_text()) == ["ubuntu-24.04"]
    assert "ubuntu-latest" in comment_above_jobs(ci_text)


def pin(label):
    return lambda t: t.replace("    runs-on: ubuntu-24.04\n", f"    runs-on: {label}\n", 1)


RUNNER_MUTANTS = {
    "ci.yml back on ubuntu-latest": ("ci", pin("ubuntu-latest")),
    "evidence.yml back on ubuntu-latest": ("evidence", pin("ubuntu-latest")),
    "the two files on different images": ("evidence", pin("ubuntu-26.04")),
    "the ci.yml comment dropped": ("ci", lambda t: re.sub(
        r"(?m)^# .*\n(?=(?:# .*\n)*jobs:\n)", "", t)),
    "the evidence.yml comment without its date": ("evidence", lambda t: t.replace(
        "image (2026-11-06, ", "image (", 1)),
    "the ci.yml comment with a date that does not exist": ("ci", lambda t: t.replace(
        "image (2026-11-06, ", "image (2026-99-99, ", 1)),
}


@pytest.mark.parametrize("name", sorted(RUNNER_MUTANTS))
def test_a_runner_left_unpinned_or_undated_fails_the_check(name):
    texts = {"ci": CI.read_text(encoding="utf-8"), "evidence": workflow_text()}
    which, change = RUNNER_MUTANTS[name]
    mutant = dict(texts, **{which: change(texts[which])})
    assert mutant[which] != texts[which], name
    assert runner_problems(mutant["ci"], mutant["evidence"]), name


# v1.316 (row E21d): the response-bank delegation block is rerun after the LLMRouterBench delegation one
RB_DELEGATION_LINE = ("python evidence/response-bank-delegation/results.py --matrix response-bank-matrix.jsonl "
                      "--registry evidence/response-bank-delegation/registry.json "
                      "--out evidence/response-bank-delegation/results.json")
RB_TABLES = ["python evidence/delegation/results.py --table evidence/response-bank-delegation/results.json",
             "python evidence/delegation/results.py --table evidence/response-bank-delegation/results.json "
             "--bar 0.8 --point 0"]


def test_the_workflow_reruns_the_response_bank_delegation_block():
    assert SUBSECTIONS[-1] == "Delegation on the LLM Routing Response Bank"
    text = workflow_text()
    run = run_commands(text)
    assert RB_DELEGATION_LINE in run
    at = run.index(RB_DELEGATION_LINE)
    assert run[at - 1] == ("python evidence/delegation/results.py --table "
                           "evidence/llmrouterbench-delegation/results.json --bar 0.1 --point 0")
    assert run[at + 1:at + 3] == RB_TABLES
    assert run.count("python evidence/response-bank/convert.py --out response-bank-matrix.jsonl") == 1
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    assert compare.endswith(" evidence/llmrouterbench-delegation/results.json "
                            "evidence/response-bank-delegation/results.json evidence/ledger-handoff/results.json "
                            "evidence/registry-pair/results.json "
                            "evidence/registry-pair-delegation/results.json evidence/longtail-swe/results.json"
                            + TAIL_COMPARE)


def test_the_workflow_reruns_the_ledger_handoff_line_after_the_readme_commands():
    # v1.397 (row E23c, DESIGN 13.15 Workflow bullet); from v1.443 the registry-pair block follows it
    assert ledger_command() == LEDGER_LINE
    text = workflow_text()
    run = before_slices(run_commands(text))  # v1.525, v1.530
    assert run[-12] == LEDGER_LINE and run[-14:-12] == RB_TABLES and run.count(LEDGER_LINE) == 1
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    assert compare.endswith(" evidence/response-bank-delegation/results.json evidence/ledger-handoff/results.json "
                            "evidence/registry-pair/results.json evidence/registry-pair-delegation/results.json "
                            "evidence/longtail-swe/results.json" + TAIL_COMPARE)
    assert (ROOT / "evidence" / "ledger-handoff" / "results.json").is_file()
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["the ledger line dropped"](text), readme(), ci_text) == [
        "Regenerate is not the README commands in order"]
    design = DESIGN.read_text(encoding="utf-8")
    section = design.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0]
    # the seventeen from v1.832 (row E28d), with the RouterBench results file; eighteen from v1.861 (row E29c),
    # nineteen from v1.868 (row E30c), twenty from v1.915 (row ENSEMBLE3b), twenty-one from v1.921 (row ENSEMBLE4b)
    assert f"each of {len(MUTANTS)} broken workflows fails the check, the twenty-one `Compare` mutants" in section
    assert "then (v1.397) the regenerate line of `evidence/ledger-handoff/RESULTS.md` (13.15)" in section
    assert ("thirty files from `evidence/routerbench/results.json` to "  # v1.832 (row E28d), v1.861, v1.868, v1.915, v1.921
            "`evidence/livecodebench/cascades.json`") in section  # v1.544, v1.559, v1.561, v1.825
    # v1.401 (row CI21): the basis is the slowest run on main, whatever its lines; v1.407 (row CI22),
    # by its latest attempt.
    assert (f"all on `main` and all successful by their latest attempt, the slowest is run {SLOWEST_RUN_ID} on "
            f"`{SLOWEST_RUN_SHA}`, "
            in section)
    spec = design.split("\n### 13.15 ", 1)[1].split("\n## ", 1)[0].split("\n### ", 1)[0]
    bullets = [line for line in spec.split("\n") if line.startswith("- Workflow (v1.397, row E23c): ")]
    assert len(bullets) == 1 and f"`{LEDGER_LINE}`" in bullets[0]
    # Review iter-304 must-fix 1 (v1.443): the ledger file is no longer last in Compare.
    assert ("`Compare` names `evidence/ledger-handoff/results.json` after the files of the README commands, "
            "and from v1.443 the registry-pair file after it (12.13, row E24e);") in bullets[0]
    assert "`evidence/ledger-handoff/results.json` last" not in design
    # Review iter-257 must-fix 1: the sentence states the rule in force, in the present tense (v1.401).
    assert ("The line keeps the time limit and its basis, the slowest successful run of the workflow on `main` "
            "whatever its lines (12.13, v1.401)") in bullets[0]
    # v1.846 (row CI25): of the newest 60
    # Review iter-267 nit (v1.442, row CI24): the sentence also names the v1.407 rerun rule.
    assert bullets[0].endswith("whatever its lines (12.13, v1.401), a run that was rerun counting by its latest "
                               "attempt from that attempt's start (12.13, v1.407), of the newest 60 (12.13, v1.846)")


def test_the_workflow_reruns_the_registry_pair_block_after_the_ledger_line():
    # v1.443 (row E24e, DESIGN 12.13 Registry pair bullet): the four lines of the RESULTS.md block, after
    # the ledger line; from v1.472 the registry-pair delegation block follows them.
    assert registry_commands() == REGISTRY_LINES
    text = workflow_text()
    run = before_slices(run_commands(text))  # v1.525, v1.530
    assert run[-11:-7] == REGISTRY_LINES and run[-12] == LEDGER_LINE
    assert all(run.count(line) == 1 for line in REGISTRY_LINES)
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    assert (" evidence/ledger-handoff/results.json evidence/registry-pair/results.json "
            "evidence/registry-pair-delegation/results.json") in compare
    assert (ROOT / "evidence" / "registry-pair" / "results.json").is_file()
    assert out_paths(readme_commands(readme()))[-1] == "evidence/registry-pair/results.json"
    # v1.452 (row E24c): the README intro counts it, and the README block is the RESULTS.md one.
    assert len(out_paths(readme_commands(readme()))) == 15  # 14 until v1.832 (row E28d), which adds RouterBench's
    block = re.findall(r"```bash\n(.*?)```", subsection(readme(), "Registry pair"), re.S)
    assert block == ["\n".join([INSTALL] + REGISTRY_LINES) + "\n"]
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["a registry-pair line dropped"](text), readme(), ci_text) == [
        "Regenerate is not the README commands in order"]
    section = DESIGN.read_text(encoding="utf-8").split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0]
    bullets = [line for line in section.split("\n") if line.startswith("- Registry pair is rerun (v1.443, row E24e): ")]
    assert len(bullets) == 1
    assert ("and (v1.443) the four lines of the `## Regenerate` block of `evidence/registry-pair/RESULTS.md` "
            "without its install line (12.24)") in section


def test_the_workflow_reruns_the_registry_pair_delegation_block_after_the_registry_pair_lines():
    # v1.472 (row E25c, DESIGN 13.17 Workflow bullet): the three lines of its RESULTS.md block the v1.215
    # rule keeps, after the registry-pair lines, and its results file after theirs in Compare (last until
    # v1.489, when the Longtail-SWE block follows it); the README sentence counts that file only once row
    # E25e gives the block a subsection.
    assert registry_delegation_commands() == REGISTRY_DELEGATION_LINES
    assert REGISTRY_DELEGATION_LINES[0] == REGISTRY_LINES[0]  # the 12.23 converter line, left out
    text = workflow_text()
    run = before_slices(run_commands(text))  # v1.525, v1.530
    assert run[-7:-4] == REGISTRY_DELEGATION_RUN and run[-8] == REGISTRY_LINES[-1]
    assert all(run.count(line) == 1 for line in REGISTRY_DELEGATION_RUN)
    assert run.count(REGISTRY_LINES[0]) == 1
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    assert compare.endswith(" evidence/registry-pair/results.json "
                            "evidence/registry-pair-delegation/results.json evidence/longtail-swe/results.json"
                            + TAIL_COMPARE)
    assert (ROOT / "evidence" / "registry-pair-delegation" / "results.json").is_file()
    at = -11 - len(SLICE_FILES)  # v1.525, v1.530, v1.544, v1.559, v1.561: the four AutoBench slice files, the
    # LiveCodeBench one, the two cascades ones and the per-domain one follow it, and from v1.825 the RouterBench
    # rate-limit one, and from v1.861 (row E29c) the LLMRouterBench one, and from v1.868 (row E30c) the outage one,
    # and from v1.915 (row ENSEMBLE3b) the panel one, and from v1.921 (row ENSEMBLE4b) LLMRouterBench's panel one
    assert out_paths(regenerate_commands(readme()))[at] == "evidence/registry-pair-delegation/results.json"
    assert "evidence/registry-pair-delegation/results.json" not in out_paths(readme_commands(readme()))
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["a registry-pair delegation line dropped"](text), readme(), ci_text) == [
        "Regenerate is not the README commands in order"]
    design = DESIGN.read_text(encoding="utf-8")
    section = design.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0]
    bullets = [line for line in section.split("\n")
               if line.startswith("- Registry-pair delegation is rerun (v1.472, row E25c): ")]
    # `downloads nothing and takes about 3 seconds` until v1.868 (row E30c), which made 12.13's room
    assert len(bullets) == 1 and "about 3 seconds" not in bullets[0] and "row E25e" in bullets[0]
    assert "the script downloads nothing, and the 13.17 RESULTS.md download line says" in bullets[0]
    spec = design.split("\n### 13.17 ", 1)[1].split("\n## ", 1)[0].split("\n### ", 1)[0]
    workflow_bullets = [line for line in spec.split("\n") if line.startswith("- Workflow (v1.472, row E25c): ")]
    assert len(workflow_bullets) == 1
    # v1.489 (row E26d): the file is no longer last in Compare, the Longtail-SWE file after it.
    assert ("`Compare` names `evidence/registry-pair-delegation/results.json` after the registry-pair file, and "
            "from v1.489 the Longtail-SWE file after it (12.13, row E26d).") in workflow_bullets[0]
    assert "`evidence/registry-pair-delegation/results.json` last" not in design
    assert "row E25e" in workflow_bullets[0] and "unchanged" in workflow_bullets[0]
    # The RESULTS.md download line says the workflow reruns the block (12.13, 13.17).
    notes = (ROOT / REGISTRY_DELEGATION_NOTES).read_text(encoding="utf-8")
    before = notes.split("\n## Regenerate\n", 1)[1].split("```bash", 1)[0]
    assert ("The `evidence` workflow reruns these commands on GitHub and fails if `results.json` changes "
            "by a byte (`DESIGN.md` 12.13, v1.472).") in before


def test_the_workflow_installs_pyarrow_and_reruns_the_longtail_swe_block_before_the_slices():
    # v1.489 (row E26d, DESIGN 12.13 Longtail-SWE bullet): the four lines of its RESULTS.md block after the
    # registry-pair delegation lines, its results file last in Compare until v1.525, and the `pyarrow` pin of the
    # `evidence` extra in the `Install` line, without the extra's pandas, which RouterBench's reason names, until
    # v1.825 (row E28c), from which the line is the extra's own, pandas too, for the RouterBench rate-limit block;
    # the README sentence counts the file only once row E26e gives the block a subsection.
    assert longtail_commands() == LONGTAIL_LINES
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert pyarrow_pin() == "pyarrow>=14" and '"pyarrow>=14"' in pyproject.split("evidence = [", 1)[1].split("]", 1)[0]
    assert PYARROW_INSTALL == 'python -m pip install -e . "pyarrow>=14"' and WORKFLOW_INSTALL == LONGTAIL_INSTALL
    text = workflow_text()
    assert text.count(f"        run: {WORKFLOW_INSTALL}\n") == 1 and PYARROW_INSTALL not in text
    run = before_slices(run_commands(text))  # v1.525, v1.530
    assert run[-4:] == LONGTAIL_LINES and run[-5] == REGISTRY_DELEGATION_RUN[-1]
    assert all(run.count(line) == 1 for line in LONGTAIL_LINES)
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    assert compare.endswith(" evidence/registry-pair-delegation/results.json evidence/longtail-swe/results.json"
                            + TAIL_COMPARE)
    assert compare.count(" evidence/") == 16 + 1 + len(SLICE_FILES) + 4 + 1 + 1 + 1 + 1 + 1  # v1.559, v1.561: the
    # LiveCodeBench cascades and the per-domain file; v1.825: the RouterBench rate-limit file; v1.832: the RouterBench
    # results file; v1.861 (row E29c): the LLMRouterBench rate-limit file; v1.868 (row E30c): the RouterBench outage
    # file; v1.915 (row ENSEMBLE3b): the RouterBench panel file; v1.921 (row ENSEMBLE4b): the LLMRouterBench panel file
    assert (ROOT / "evidence" / "longtail-swe" / "results.json").is_file()
    # v1.861 (row E29c): `-7`, the LLMRouterBench rate-limit file after RouterBench's; v1.868 (row E30c): `-8`;
    # v1.915 (row ENSEMBLE3b): `-9`; v1.921 (row ENSEMBLE4b): `-10`
    assert out_paths(regenerate_commands(readme()))[-10 - len(SLICE_FILES)] == "evidence/longtail-swe/results.json"
    assert "evidence/longtail-swe/results.json" not in out_paths(readme_commands(readme()))
    assert len(out_paths(readme_commands(readme()))) == 15  # 14 until v1.832 (row E28d)
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["a Longtail-SWE line dropped"](text), readme(), ci_text) == [
        "Regenerate is not the README commands in order"]
    assert problems(MUTANTS["the install line without pyarrow"](text), readme(), ci_text) == ["install line differs"]
    design = DESIGN.read_text(encoding="utf-8")
    section = design.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0]
    bullets = [line for line in section.split("\n") if line.startswith("- Longtail-SWE is rerun (v1.489, row E26d): ")]
    assert len(bullets) == 1 and "236,605,401 bytes (the 12.25 `FILES`)" in bullets[0] and "row E26e" in bullets[0]
    assert f"`Install` (`{WORKFLOW_INSTALL}`, " in section
    assert ("then (v1.489) that block of `evidence/longtail-swe/RESULTS.md` (12.26) without its install line, "
            "then (v1.825)" in section)  # v1.825: the RouterBench rate-limit block follows it, then the slices
    # The RESULTS.md download line says the workflow reruns the block (12.13, 12.26).
    notes = (ROOT / LONGTAIL_NOTES).read_text(encoding="utf-8")
    before = notes.split("\n## Regenerate\n", 1)[1]
    assert ("The `evidence` workflow reruns these commands on GitHub and fails if `results.json` changes "
            "by a byte (`DESIGN.md` 12.13, v1.489)") in before
    assert "does not rerun" not in notes


def test_the_workflow_installs_the_evidence_extra_and_reruns_the_routerbench_rate_limit_block_after_longtail_swe():
    # v1.825 (row E28c, DESIGN 12.13 RouterBench rate-limit bullet, 12.33 Rate limits bullet): the three lines of the
    # RouterBench `## Under a request limit` block after the Longtail-SWE lines and before the slices, none a repeat,
    # its file after the Longtail-SWE one in Compare, and `Install` the `evidence` extra's line, so the converter has
    # pandas; the README sentence does not count the file. From v1.832 (row E28d) the block's converter line is the
    # `### RouterBench` one, which runs first, so the step runs its two replay lines alone.
    assert routerbench_limit_commands() == ROUTERBENCH_LIMIT_LINES
    assert out_paths(ROUTERBENCH_LIMIT_LINES) == [ROUTERBENCH_LIMIT_FILE]
    committed = json.loads((ROOT / ROUTERBENCH_LIMIT_FILE).read_text(encoding="utf-8"))
    assert committed["source"]["regenerate"] == ROUTERBENCH_LIMIT_LINES[:2]
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    extra = pyproject.split("\nevidence = [", 1)[1].split("]", 1)[0]
    assert re.findall(r'"([^"]+)"', extra) == ["pandas>=2,<3", pyarrow_pin()]
    text = workflow_text()
    assert WORKFLOW_INSTALL == LONGTAIL_INSTALL and text.count(f"        run: {WORKFLOW_INSTALL}\n") == 1
    run = run_commands(text)
    at = run.index(ROUTERBENCH_LIMIT_RUN[0])
    assert run[at:at + 2] == ROUTERBENCH_LIMIT_RUN and run[at - 1] == LONGTAIL_LINES[-1]
    # v1.861 (row E29c): LLMRouterBench's two replay lines come between it and the slices, `run[at + 2]` the slices'
    # first until then
    # v1.868 (row E30c): the RouterBench outage block's two after them, `run[at + 4]` the slices' first until then
    assert run[at + 2:at + 4] == LLMROUTERBENCH_LIMIT_RUN and run[at + 4:at + 6] == OUTAGE_RUN
    # v1.915 (row ENSEMBLE3b): the RouterBench panel block's three after those, `run[at + 6]` the slices' first until then
    # v1.921 (row ENSEMBLE4b): the LLMRouterBench panel block's three after those, `run[at + 9]` the slices' first until
    # then
    assert run[at + 6:at + 9] == PANEL_RUN and run[at + 9:at + 12] == LLMROUTERBENCH_PANEL_RUN
    assert run[at + 12] == SLICES_LINES[0]
    assert all(run.count(line) == 1 for line in ROUTERBENCH_LIMIT_LINES)
    assert run.index(ROUTERBENCH_LIMIT_LINES[0]) == 0  # v1.832: the `### RouterBench` block's first line
    assert before_slices(run)[-4:] == LONGTAIL_LINES
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    # v1.861 (row E29c): LLMRouterBench's file between it and the slices, 27 files; v1.868 (row E30c): the outage
    # file after that, 28; v1.915 (row ENSEMBLE3b): the panel file after that, 29; v1.921 (row ENSEMBLE4b):
    # LLMRouterBench's panel file after that, 30
    assert (" evidence/longtail-swe/results.json evidence/routerbench/rate-limits.json "
            "evidence/llmrouterbench/rate-limits.json evidence/routerbench/outage.json evidence/routerbench/panel.json "
            "evidence/llmrouterbench/panel.json evidence/autobench-2026/slices-difficulty.json ") in compare
    assert compare.count(" evidence/") == 30
    assert ROUTERBENCH_LIMIT_FILE not in out_paths(readme_commands(readme()))
    assert len(out_paths(readme_commands(readme()))) == 15  # 14 until v1.832 (row E28d), which adds RouterBench's
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["a RouterBench rate-limit line dropped"](text), readme(), ci_text) == [
        "Regenerate is not the README commands in order"]
    assert problems(MUTANTS["the compare step without the RouterBench rate-limit file"](text), readme(), ci_text) == [
        "Compare is not the diff of the committed results"]
    assert problems(MUTANTS["the install line without pandas"](text), readme(), ci_text) == ["install line differs"]
    design = DESIGN.read_text(encoding="utf-8")
    heading = [line for line in design.split("\n") if line.startswith("### 12.13 ")]
    assert len(heading) == 1 and heading[0].endswith("; tau2-bench cascades by domain v1.561; RouterBench rate limits "
                                                     "v1.825; RouterBench v1.832; LLMRouterBench rate limits v1.861; "
                                                     "RouterBench outage v1.868; RouterBench panel bound v1.915; "
                                                     "LLMRouterBench panel bound v1.921)")
    section = design.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0]
    bullets = [line for line in section.split("\n")
               if line.startswith("- RouterBench rate limits are rerun (v1.825, row E28c): ")]
    assert len(bullets) == 1
    # `about 40 seconds on Python 3.12, ` after `the Longtail-SWE ones, ` until v1.868 (row E30c), which made 12.13's room
    assert "40 seconds" not in bullets[0]
    for phrase in ("`Regenerate` runs the 12.33 block's lines after the Longtail-SWE ones, "
                   "from v1.832 its two replay lines alone, as its converter line is the "
                   "`### RouterBench` one, which the 12.34 rule leaves out (row E28d)",
                   "the 12.33 RESULTS.md line before the block says the workflow reruns it"):
        assert phrase in bullets[0], phrase
    assert section.split("\n").index(bullets[0]) == 1 + [line.startswith("- Longtail-SWE is rerun (v1.489, ")
                                                          for line in section.split("\n")].index(True)
    # v1.861 (row E29c): LLMRouterBench's block between it and the slices
    assert ("then (v1.825) that of `## Under a request limit` of `evidence/routerbench/RESULTS.md` (12.33) without its "
            "install line or (v1.832) the line the 12.34 rule leaves out, then (v1.861) that of "
            "`evidence/llmrouterbench/RESULTS.md` (12.7) likewise, then (v1.868) the 12.36 block likewise, then "
            "(v1.915) the 12.4 block likewise, then (v1.921) LLMRouterBench's 12.4 block likewise, then (v1.525)"
            ) in section  # v1.868 (row E30c): the outage block after LLMRouterBench's; v1.921 (row ENSEMBLE4b)
    assert ("`Install` (`python -m pip install -e \".[evidence]\"`, from v1.825 the 12.26 and 12.33 blocks' install "
            "line, ") in section
    # the downloads: the v1.559 total and the 12.6 pickle (v1.825), each source's pinned size
    nocache = [line for line in section.split("\n") if line.startswith("- No cache between runs (v1.251, row CI9): ")]
    assert len(nocache) == 1 and f"{7_883_018_161 + routerbench_size():,} bytes in all" in nocache[0]
    assert "its ten sources (" in nocache[0] and "from v1.825 the 12.6 pickle)" in nocache[0]
    spec = design.split("\n### 12.33 ", 1)[1].split("\n## ", 1)[0]  # 12.7's rate-limit bullet is 12.33's from v1.827
    assert spec.count("the `evidence` workflow reruns it from v1.825 (12.13)") == 1
    assert "does not run it yet" not in spec and "until row E28c" not in spec
    # The RESULTS.md line before the block says the workflow reruns it (12.13, 12.33).
    notes = (ROOT / ROUTERBENCH_NOTES).read_text(encoding="utf-8")
    limit = notes.split(f"\n## {ROUTERBENCH_LIMIT_HEADING}\n", 1)[1]
    before = limit.split("```bash", 1)[0].rstrip("\n").split("\n")[-1]
    assert before == ("Regenerate (the `evidence` workflow reruns these commands on GitHub and fails if "
                      "`rate-limits.json` changes by a byte, `DESIGN.md` 12.13, v1.825):")
    assert "does not run" not in limit


def test_the_changelog_holds_v1_825_and_its_clause_left_the_status_line():
    # named test_the_changelog_ends_with_v1_825_and_the_status_line_leads_with_it until v1.826 (row DOC68), whose
    # CHANGELOG line follows it and whose Status clause leads; test_the_changelog_holds_v1_825_and_the_status_line_
    # keeps_its_clause until v1.830 (row T102), whose clause pushed v1.825's off the line
    # v1.825 (row E28c): the CHANGELOG line under DOC24's 600 bytes, and the Status clause, which pushes v1.820's out
    # one further from the end from v1.827 (row DOC69a), whose CHANGELOG line ends the file
    # one further from the end from v1.828 (row DOC69b), whose CHANGELOG line ends the file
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
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-336]
    assert last.startswith("- v1.825 (2026-12-05): CI, spec, code, docs and tests (12.6, 12.7, 12.13, row E28c). "
                           "The `evidence` workflow installs the `evidence` extra, runs RouterBench's ")
    assert last.endswith(" and the `### RouterBench` block stays out (row E28d). No package module, README byte or "
                         "results file changes.")
    assert "11.6 and 24.9 s on Python 3.12" in last and len(last.encode("utf-8")) <= 600
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # from v1.829 (row DOC69c) v1.825's clause ended the line; from v1.830 (row T102), whose clause led, it has left
    # the line and v1.826's ended it; the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert "; v1.825, " not in status and "and the RouterBench `fetch` retries (row E28c)" not in status
    assert status.endswith("(row TASKTOK1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "; v1.820, " not in status and "; v1.821, " not in status


def test_the_workflow_reruns_the_autobench_slices_block_before_the_livecodebench_one():
    # v1.525 (row STRAT3g, DESIGN 12.13 slices bullet, 12.27 Workflow bullet): the nine lines of the
    # `## Slices` block after the Longtail-SWE lines, none a repeat, and its four files after the Longtail-SWE one
    # in Compare, last until v1.530; the README sentence does not count them: the README part on slices links them.
    assert slices_commands() == SLICES_LINES
    assert out_paths(SLICES_LINES) == SLICE_FILES
    text = workflow_text()
    run = run_commands(text)
    lcb = len(LCB_SLICES_LINES) + len(CASCADE_LINES) + len(DOMAIN_LINES) + len(LCB_CASCADE_LINES)  # v1.544, v1.559,
    # v1.561: the cascade lines follow the LiveCodeBench ones
    # v1.825 (row E28c): the RouterBench rate-limit block comes between the Longtail-SWE one and the slices
    # v1.861 (row E29c): the LLMRouterBench one after it, so its `--table` line is the one before the slices
    # v1.868 (row E30c): the RouterBench outage block after that, so its `--table` line is the one before the slices
    # v1.915 (row ENSEMBLE3b): the RouterBench panel block after that, so its `--table` line is, `OUTAGE_LINES[-1]` until
    # then
    # v1.921 (row ENSEMBLE4b): the LLMRouterBench panel block after that, so its `--table` line is, `PANEL_LINES[-1]`
    # until then
    assert run[-9 - lcb:-lcb] == SLICES_LINES and run[-10 - lcb] == LLMROUTERBENCH_PANEL_LINES[-1]
    assert all(run.count(line) == 1 for line in SLICES_LINES)
    assert regenerate_commands(readme())[-9 - lcb:-lcb] == SLICES_LINES
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    assert compare.endswith(" evidence/longtail-swe/results.json" + TAIL_COMPARE)
    # v1.825 (row E28c): the RouterBench rate-limit file too; v1.861 (row E29c): the LLMRouterBench one; v1.868 (row
    # E30c): the RouterBench outage one; v1.915 (row ENSEMBLE3b): the RouterBench panel one; v1.921 (row ENSEMBLE4b):
    # the LLMRouterBench panel one
    assert compare.count(" evidence/") == 30
    assert all((ROOT / path).is_file() for path in SLICE_FILES)
    assert out_paths(regenerate_commands(readme()))[-8:-4] == SLICE_FILES
    assert not set(SLICE_FILES) & set(out_paths(readme_commands(readme())))
    assert len(out_paths(readme_commands(readme()))) == 15  # 14 until v1.832 (row E28d)
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["the slices converter line dropped"](text), readme(), ci_text) == [
        "Regenerate is not the README commands in order"]
    assert problems(MUTANTS["the compare step without a slice file"](text), readme(), ci_text) == [
        "Compare is not the diff of the committed results"]
    design = DESIGN.read_text(encoding="utf-8")
    section = design.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0]
    bullets = [line for line in section.split("\n")
               if line.startswith("- Slices are rerun (AutoBench v1.525, row STRAT3g; LiveCodeBench v1.530, row STRAT3i): ")]
    assert len(bullets) == 1 and "nine lines of the 12.27 block, then the three of the 12.28 block, none a repeat" \
        in bullets[0]  # v1.544: no longer last
    assert "row STRAT4" in bullets[0] and "does not count their five files" in bullets[0]
    assert ("then (v1.525) the one `bash` block of `## Slices` of `evidence/autobench-2026/RESULTS.md` (12.27), "
            "which has none, then (v1.530) that of `evidence/livecodebench/RESULTS.md` (12.28), then (v1.544)") in section
    spec = design.split("\n### 12.27 ", 1)[1].split("\n## ", 1)[0].split("\n### ", 1)[0]  # 12.28 follows (v1.528)
    workflow_bullets = [line for line in spec.split("\n") if line.startswith("- Workflow (v1.525, row STRAT3g): ")]
    assert len(workflow_bullets) == 1 and "block last" not in workflow_bullets[0]  # v1.530: no longer last
    assert "12.13 workflow lines" not in spec
    # The RESULTS.md line before the block says the workflow reruns it (12.13, 12.27).
    notes = (ROOT / SLICES_NOTES).read_text(encoding="utf-8")
    before = notes.split("\n## Slices\n", 1)[1].split("```bash", 1)[0].rstrip("\n").split("\n")[-1]
    assert ("the `evidence` workflow reruns them on GitHub and fails if one of the four files changes by a byte "
            "(`DESIGN.md` 12.13, v1.525):") in before


def test_the_workflow_reruns_the_livecodebench_slices_block_before_the_cascades_one():
    # v1.530 (row STRAT3i, DESIGN 12.13 slices bullet, 12.28 Workflow bullet): the three lines of the LiveCodeBench
    # `## Slices` block after the AutoBench slices lines, none a repeat (its converter line is not the v1.65 one),
    # and its file after the AutoBench ones in Compare, last until v1.544; the README sentence does not count it:
    # the README part on slices links it.
    assert slices_commands(LCB_SLICES_NOTES) == LCB_SLICES_LINES
    assert out_paths(LCB_SLICES_LINES) == [LCB_SLICE_FILE]
    text = workflow_text()
    run = run_commands(text)
    tail = len(CASCADE_LINES) + len(DOMAIN_LINES) + len(LCB_CASCADE_LINES)  # v1.544, v1.559, v1.561: the cascade
    # lines follow it
    assert run[-3 - tail:-tail] == LCB_SLICES_LINES and run[-4 - tail] == SLICES_LINES[-1]
    assert all(run.count(line) == 1 for line in LCB_SLICES_LINES)
    assert run.count("python evidence/livecodebench/convert.py --out livecodebench-matrix.jsonl") == 1
    assert regenerate_commands(readme())[-3 - tail:-tail] == LCB_SLICES_LINES
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    assert compare.endswith(SLICES_COMPARE + f" {LCB_SLICE_FILE} {CASCADE_FILE} {DOMAIN_FILE} {LCB_CASCADE_FILE}")
    # v1.825 (row E28c): the RouterBench rate-limit file too; v1.861 (row E29c): the LLMRouterBench one; v1.868 (row
    # E30c): the RouterBench outage one; v1.915 (row ENSEMBLE3b): the RouterBench panel one; v1.921 (row ENSEMBLE4b):
    # the LLMRouterBench panel one
    assert compare.count(" evidence/") == 30
    assert (ROOT / LCB_SLICE_FILE).is_file()
    assert out_paths(regenerate_commands(readme()))[-4] == LCB_SLICE_FILE
    assert LCB_SLICE_FILE not in out_paths(readme_commands(readme()))
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["the LiveCodeBench slices converter line dropped"](text), readme(), ci_text) == [
        "Regenerate is not the README commands in order"]
    assert problems(MUTANTS["the compare step without the LiveCodeBench slice file"](text), readme(), ci_text) == [
        "Compare is not the diff of the committed results"]
    design = DESIGN.read_text(encoding="utf-8")
    spec = design.split("\n### 12.28 ", 1)[1].split("\n## ", 1)[0].split("\n### ", 1)[0]
    workflow_bullets = [line for line in spec.split("\n") if line.startswith("- Workflow (v1.530, row STRAT3i): ")]
    assert len(workflow_bullets) == 1 and "block last" not in workflow_bullets[0]  # v1.544: no longer last
    assert "12.13 workflow lines" not in spec and "(row STRAT3i) and" not in spec
    # The RESULTS.md line before the block says the workflow reruns it (12.13, 12.28).
    notes = (ROOT / LCB_SLICES_NOTES).read_text(encoding="utf-8")
    before = notes.split("\n## Slices\n", 1)[1].split("```bash", 1)[0].rstrip("\n").split("\n")[-1]
    assert ("the `evidence` workflow reruns them on GitHub and fails if the file changes by a byte "
            "(`DESIGN.md` 12.13, v1.530):") in before


def test_the_workflow_reruns_the_tau2_cascades_block_before_the_livecodebench_one():
    # v1.544 (row ESC3e, DESIGN 12.13 cascades bullet, 12.29 Workflow bullet): the three lines of the tau2-bench
    # `## Cascades` block after the LiveCodeBench slices lines, none a repeat, and its file in Compare after theirs,
    # last until v1.559, and from v1.561 the per-domain line and file directly after them; the
    # README sentence does not count it: the README part on cascades holds no block.
    assert cascade_commands() == CASCADE_LINES
    assert out_paths(CASCADE_LINES) == [CASCADE_FILE]
    text = workflow_text()
    run = run_commands(text)
    tail = len(DOMAIN_LINES) + len(LCB_CASCADE_LINES)  # v1.559, v1.561: the per-domain line and the LiveCodeBench
    # cascade lines follow it
    assert run[-3 - tail:-tail] == CASCADE_LINES and run[-4 - tail] == LCB_SLICES_LINES[-1]
    assert all(run.count(line) == 1 for line in CASCADE_LINES)
    assert run.count("python evidence/tau2-bench/convert.py --out tau2-matrix.jsonl") == 1
    assert regenerate_commands(readme())[-3 - tail:-tail] == CASCADE_LINES
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    assert compare.endswith(TAIL_COMPARE) and compare.endswith(f" {CASCADE_FILE} {DOMAIN_FILE} {LCB_CASCADE_FILE}")
    # v1.825 (row E28c): the RouterBench rate-limit file too; v1.861 (row E29c): the LLMRouterBench one; v1.868 (row
    # E30c): the RouterBench outage one; v1.915 (row ENSEMBLE3b): the RouterBench panel one; v1.921 (row ENSEMBLE4b):
    # the LLMRouterBench panel one
    assert compare.count(" evidence/") == 30
    assert (ROOT / CASCADE_FILE).is_file()
    assert out_paths(regenerate_commands(readme()))[-3] == CASCADE_FILE
    assert CASCADE_FILE not in out_paths(readme_commands(readme()))
    assert "```bash" not in subsection_of(readme(), "## Start cheap, escalate on a signal")
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["the cascade replay line dropped"](text), readme(), ci_text) == [
        "Regenerate is not the README commands in order"]
    assert problems(MUTANTS["the compare step without the cascades file"](text), readme(), ci_text) == [
        "Compare is not the diff of the committed results"]
    # The top comment names the section, on lines under 100 columns (the RouterBench bullet of 12.13).
    # v1.825 (row E28c): the RouterBench rate-limit section ends the list; v1.861 (row E29c): with LLMRouterBench's
    assert ("the Cascades and Cascades by domain sections of evidence/tau2-bench/RESULTS.md, the Cascades section "
            "of evidence/livecodebench/RESULTS.md, the Under a request limit sections of "
            "evidence/routerbench/RESULTS.md and evidence/llmrouterbench/RESULTS.md, the While one model is down "
            "and Panel bound sections of evidence/routerbench/RESULTS.md and the Panel bound section of "
            "evidence/llmrouterbench/RESULTS.md, which") in " ".join(  # v1.561
        line[2:] for line in text.split("\non:\n", 1)[0].split("\n") if line.startswith("# "))
    design = DESIGN.read_text(encoding="utf-8")
    section = design.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0]
    bullets = [line for line in section.split("\n") if line.startswith("- tau2-bench cascades are rerun (v1.544, row ESC3e): ")]
    assert len(bullets) == 1 and "runs the three lines of the 12.29 block after the slices lines, none a repeat" \
        in bullets[0]  # v1.559: no longer last
    # the replay reads the run files the 12.14 converter line downloaded and downloads the three tools.py files
    import importlib.util
    spec_ = importlib.util.spec_from_file_location("wf_escalation_signals", ROOT / "research" / "escalation_signals.py")
    signals = importlib.util.module_from_spec(spec_)
    spec_.loader.exec_module(signals)
    size = sum(entry[0] for entry in signals.TOOL_FILES.values())
    assert len(signals.TOOL_FILES) == 3 and f"at the 12.14 revision, {size:,} bytes. " in bullets[0]
    # v1.545 (row ESC3h): fetch_tools retries as the converters do (the time-limit bullet and
    # tests/test_evidence_download_retries.py), so the bullet no longer says one attempt each
    assert "one attempt" not in bullets[0] and "rerunning the job" not in bullets[0] and signals.ATTEMPTS == 3
    assert "does not count its file" in bullets[0] and "(7 v1.543)" in bullets[0]
    assert ("then (v1.530) that of `evidence/livecodebench/RESULTS.md` (12.28), then (v1.544) that of `## Cascades` "
            "of `evidence/tau2-bench/RESULTS.md` (12.29) and (v1.561)") in section
    spec = design.split("\n### 12.29 ", 1)[1].split("\n## ", 1)[0].split("\n### ", 1)[0]
    workflow_bullets = [line for line in spec.split("\n") if line.startswith("- Workflow (v1.544, row ESC3e): ")]
    assert len(workflow_bullets) == 1 and "block last" not in workflow_bullets[0]  # v1.559: no longer last
    assert "12.13 workflow lines" not in spec and "(row ESC3e);" not in spec
    # The RESULTS.md line before the block says the workflow reruns it (12.13, 12.29).
    notes = (ROOT / CASCADE_NOTES).read_text(encoding="utf-8")
    before = notes.split("\n## Cascades\n", 1)[1].split("```bash", 1)[0].rstrip("\n").split("\n")[-1]
    assert before.endswith("the `evidence` workflow reruns them on GitHub and fails if the file changes by a byte "
                           "(`DESIGN.md` 12.13, v1.544):")


def test_the_workflow_reruns_the_livecodebench_cascades_block_last():
    # v1.559 (row ESC3i, DESIGN 12.13 LiveCodeBench cascades bullet, 12.30 Workflow bullet): the three lines of the
    # LiveCodeBench `## Cascades` block after the tau2-bench cascade lines, none a repeat, and its file last in
    # Compare; the README sentence does not count it: the README part on cascades holds no block.
    assert lcb_cascade_commands() == LCB_CASCADE_LINES
    assert out_paths(LCB_CASCADE_LINES) == [LCB_CASCADE_FILE]
    text = workflow_text()
    run = run_commands(text)
    assert run[-3:] == LCB_CASCADE_LINES and run[-4] == DOMAIN_LINES[-1]  # v1.561: the per-domain line before it
    assert all(run.count(line) == 1 for line in LCB_CASCADE_LINES)
    assert run.count("python evidence/livecodebench/convert.py --out livecodebench-matrix.jsonl") == 1
    assert regenerate_commands(readme())[-3:] == LCB_CASCADE_LINES
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    assert compare.endswith(TAIL_COMPARE) and compare.endswith(f" {LCB_CASCADE_FILE}") and compare.count(" evidence/") == 30  # 27 until v1.868, 28 until v1.915, 29 until v1.921
    assert (ROOT / LCB_CASCADE_FILE).is_file()
    assert out_paths(regenerate_commands(readme()))[-1] == LCB_CASCADE_FILE
    assert LCB_CASCADE_FILE not in out_paths(readme_commands(readme()))
    assert len(out_paths(readme_commands(readme()))) == 15  # 14 until v1.832 (row E28d)
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["the LiveCodeBench cascade replay line dropped"](text), readme(), ci_text) == [
        "Regenerate is not the README commands in order"]
    assert problems(MUTANTS["the compare step without the LiveCodeBench cascades file"](text), readme(), ci_text) == [
        "Compare is not the diff of the committed results"]
    design = DESIGN.read_text(encoding="utf-8")
    section = design.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0]
    bullets = [line for line in section.split("\n")
               if line.startswith("- LiveCodeBench cascades are rerun (v1.559, row ESC3i): ")]
    assert len(bullets) == 1 and "runs the three lines of the 12.30 block last, none a repeat" in bullets[0]
    # the replay reads the kept files the 12.16 converter line downloaded and downloads the four release files,
    # each tried up to three times by the retry rule from v1.560 (row ESC3t)
    import importlib.util
    spec_ = importlib.util.spec_from_file_location("wf_public_tests", ROOT / "research" / "escalation_public_tests.py")
    public_tests = importlib.util.module_from_spec(spec_)
    spec_.loader.exec_module(public_tests)
    names = ("test.jsonl", "test2.jsonl", "test3.jsonl", "test4.jsonl")  # the replay's RELEASE, of the six pinned
    lcb = (ROOT / "evidence" / "livecodebench" / "cascades.py").read_text(encoding="utf-8")
    assert f"\nRELEASE = {names!r}\n".replace("'", '"') in lcb
    size = sum(public_tests.RELEASE_FILES[name][0] for name in names)
    assert size == 3_793_992_284
    # v1.843 (row T110): the size ends its sentence, as the clause after it, which DESIGN 7 states, left 12.13
    assert f"downloads the four `release_v4` files of the problem release (7 v1.551), {size:,} bytes. " in bullets[0]
    assert public_tests.ATTEMPTS == 3
    assert ("`fetch_release` tries each missing file up to three times by the retry rule above (v1.560, "
            "row ESC3t). ") in bullets[0]
    # v1.861 (row E29c): the v1.559 forecast of the run's seconds (run 44903881279's 256, the release files' 125 at the
    # LLMRouterBench line's rate, a run of about 400) left the bullet, since the time-limit basis reads measured runs
    # (v1.846), so 12.13 has room for the LLMRouterBench rate-limit bullet; the bullet goes on from the retry sentence to
    # the downloads
    assert "44903881279" not in bullets[0] and "about 125 seconds" not in bullets[0] and "Seconds: " not in bullets[0]
    assert "a run of about 400 seconds" not in bullets[0] and "that restate the limit" not in bullets[0]
    assert "(v1.560, row ESC3t). The job downloads " in bullets[0]  # review iter-768 nit 1
    limit = int(re.search(r"^    timeout-minutes: (\d+)$", text, re.M).group(1))  # 120: 720 restates it (v1.225)
    # v1.848 (row T113): the clause that a run as slow as the basis would pass 720 left
    assert SLOWEST_RUN_SECONDS < limit * 6 and "would pass" not in bullets[0] and "-second basis" not in bullets[0]
    nocache = [line for line in section.split("\n") if line.startswith("- No cache between runs (v1.251, row CI9): ")]
    total = re.search(r"(\d[\d,]+) bytes in all", nocache[0]).group(1)
    # review iter-404 nit 1: the total is the v1.544 one plus the release files, and from v1.825 (row E28c) the 12.6
    # pickle
    assert f"The job downloads {total} bytes" in bullets[0] and total == f"{4_089_025_877 + size + routerbench_size():,}"
    assert "does not count its file" in bullets[0] and "(7 v1.543)" in bullets[0]
    assert ("then (v1.544) that of `## Cascades` of `evidence/tau2-bench/RESULTS.md` (12.29) and (v1.561) that of its "
            "`## Cascades by domain` (12.29), then (v1.559) that of `## Cascades` of `evidence/livecodebench/RESULTS.md` "
            "(12.30);") in section
    spec = design.split("\n### 12.30 ", 1)[1].split("\n## ", 1)[0].split("\n### ", 1)[0]
    workflow_bullets = [line for line in spec.split("\n") if line.startswith("- Workflow (v1.559, row ESC3i): ")]
    assert len(workflow_bullets) == 1 and "block last" in workflow_bullets[0]
    assert "12.13 workflow lines" not in spec
    # The RESULTS.md line before the block says the workflow reruns it (12.13, 12.30).
    notes = (ROOT / LCB_CASCADE_NOTES).read_text(encoding="utf-8")
    before = notes.split("\n## Cascades\n", 1)[1].split("```bash", 1)[0].rstrip("\n").split("\n")[-1]
    assert before.endswith("the `evidence` workflow reruns them on GitHub and fails if the file changes by a byte "
                           "(`DESIGN.md` 12.13, v1.559):")


def test_the_workflow_reruns_the_tau2_domain_line_between_the_cascades_blocks():
    # v1.561 (row ESC3s, DESIGN 12.13 per-domain bullet, 12.29 Workflow and Per domain bullets): the one line of the
    # tau2-bench `## Cascades by domain` block directly after the three of its `## Cascades` block, whose evaluate
    # output it reads, and before the LiveCodeBench cascade lines, not a repeat, and its file in Compare between the
    # two cascades files; the README sentence does not count it: the README part on cascades holds no block.
    assert domain_commands() == DOMAIN_LINES
    assert out_paths(DOMAIN_LINES) == [DOMAIN_FILE]
    written = CASCADE_LINES[1].split(" > ", 1)[1]
    assert written == "tau2-cascades-evaluate.json" and f" --evaluate {written} " in DOMAIN_LINES[0]
    text = workflow_text()
    run = run_commands(text)
    tail = len(LCB_CASCADE_LINES)
    assert run[-1 - tail:-tail] == DOMAIN_LINES and run[-2 - tail] == CASCADE_LINES[-1]
    assert run.count(DOMAIN_LINES[0]) == 1 and not any(written in line for line in run[-tail:])
    assert regenerate_commands(readme())[-1 - tail:-tail] == DOMAIN_LINES
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    # v1.825 (row E28c): the RouterBench rate-limit file too; v1.861 (row E29c): the LLMRouterBench one
    assert compare.endswith(f" {CASCADE_FILE} {DOMAIN_FILE} {LCB_CASCADE_FILE}") and compare.count(" evidence/") == 30  # 27 until v1.868, 28 until v1.915, 29 until v1.921
    assert compare.split().count(DOMAIN_FILE) == 1
    assert (ROOT / DOMAIN_FILE).is_file()
    assert out_paths(regenerate_commands(readme()))[-2] == DOMAIN_FILE
    assert DOMAIN_FILE not in out_paths(readme_commands(readme()))
    assert len(out_paths(readme_commands(readme()))) == 15  # 14 until v1.832 (row E28d)
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["the tau2-bench per-domain line dropped"](text), readme(), ci_text) == [
        "Regenerate is not the README commands in order"]
    assert problems(MUTANTS["the compare step without the tau2-bench per-domain file"](text), readme(), ci_text) == [
        "Compare is not the diff of the committed results"]
    # review iter-406 should-fix 1: the line moved after the LiveCodeBench cascade lines, or its file moved to the end
    # of Compare, each fails on its one check
    moved_line = with_lines(text, lambda ls: [line for line in ls if line.strip() != TIMED + DOMAIN_LINES[0]]
                            + [line for line in ls if line.strip() == TIMED + DOMAIN_LINES[0]])
    assert moved_line != text and problems(moved_line, readme(), ci_text) == [
        "Regenerate is not the README commands in order"]
    moved_file = text.replace(f" {DOMAIN_FILE} {LCB_CASCADE_FILE}\n", f" {LCB_CASCADE_FILE} {DOMAIN_FILE}\n", 1)
    assert moved_file != text and problems(moved_file, readme(), ci_text) == [
        "Compare is not the diff of the committed results"]
    # The top comment names the section, on lines under 100 columns (the RouterBench bullet of 12.13).
    comment = " ".join(line[2:] for line in text.split("\non:\n", 1)[0].split("\n") if line.startswith("# "))
    # v1.825 (row E28c): the RouterBench rate-limit section ends the list; v1.861 (row E29c): with LLMRouterBench's
    assert ("the Cascades and Cascades by domain sections of evidence/tau2-bench/RESULTS.md, the Cascades section "
            "of evidence/livecodebench/RESULTS.md, the Under a request limit sections of "
            "evidence/routerbench/RESULTS.md and evidence/llmrouterbench/RESULTS.md, the While one model is down "
            "and Panel bound sections of evidence/routerbench/RESULTS.md and the Panel bound section of "
            "evidence/llmrouterbench/RESULTS.md, which") in comment
    design = DESIGN.read_text(encoding="utf-8")
    heading = [line for line in design.splitlines() if line.startswith("### 12.13 ")]
    # v1.825 (row E28c): the RouterBench rate limits follow it
    assert len(heading) == 1 and heading[0].endswith("; tau2-bench cascades by domain v1.561; RouterBench rate limits "
                                                     "v1.825; RouterBench v1.832; LLMRouterBench rate limits v1.861; "
                                                     "RouterBench outage v1.868; RouterBench panel bound v1.915; "
                                                     "LLMRouterBench panel bound v1.921)")
    section = design.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0]
    bullets = [line for line in section.split("\n")
               if line.startswith("- tau2-bench cascades by domain are rerun (v1.561, row ESC3s): ")]
    assert len(bullets) == 1
    # `writes, downloads nothing and took 0.07 seconds on that output cached` until v1.861 (row E29c)
    for words in ("`Regenerate` runs the one line of the 12.29 `## Cascades by domain` block directly after the three "
                  "of its `## Cascades` block, none a repeat; it reads the `evaluate` output the second of them writes "
                  "and downloads nothing.", "does not count its file", "(7 v1.543)"):
        assert words in bullets[0], words
    assert ("then (v1.544) that of `## Cascades` of `evidence/tau2-bench/RESULTS.md` (12.29) and (v1.561) that of its "
            "`## Cascades by domain` (12.29), then (v1.559)") in section
    spec = design.split("\n### 12.29 ", 1)[1].split("\n## ", 1)[0].split("\n### ", 1)[0]
    workflow_bullets = [line for line in spec.split("\n") if line.startswith("- Workflow (v1.544, row ESC3e): ")]
    assert len(workflow_bullets) == 1 and ("; from v1.561 (row ESC3s) it runs the one line of `## Cascades by domain` "
                                           "directly after that block and compares `cascades-domains.json` after the "
                                           "file") in workflow_bullets[0]
    per_domain = [line for line in spec.split("\n") if line.startswith("- Per domain (v1.555, row ESC3g): ")]
    assert len(per_domain) == 1 and "from v1.561 (row ESC3s), that the `evidence` workflow reruns it;" in per_domain[0]
    assert "does not rerun it yet" not in spec and "workflow lines for `cascades-domains.json`" not in spec
    # The RESULTS.md line before the block says the workflow reruns it (12.13, 12.29).
    notes = (ROOT / CASCADE_NOTES).read_text(encoding="utf-8")
    before = notes.split(f"\n## {DOMAIN_HEADING}\n", 1)[1].split("```bash", 1)[0].rstrip("\n").split("\n")[-1]
    assert before.endswith("the `evidence` workflow reruns it on GitHub after the three of `## Cascades` and fails if "
                           "the file changes by a byte (`DESIGN.md` 12.13, v1.561):")  # review iter-406 nit 4
    assert "does not rerun it yet" not in notes


# v1.547 (row CI28, the 12.13 first bullet): `paths` names `evidence/**`, `model_routing/**`, then each file
# outside those two that the job's code loads by path, at any depth, then `pyproject.toml` and the workflow.
# The job's code is each script a `Regenerate` line runs with `python` and the package (`model-routing`).
INSIDE = ("evidence/", "model_routing/")
# v1.559 (row ESC3i): the LiveCodeBench cascade replay loads two more
LOADED_OUTSIDE = ["research/escalation_public_tests.py", "research/escalation_signals.py", "research/livecodebench_cost.py"]
PATHS = ["evidence/**", "model_routing/**", *LOADED_OUTSIDE, "pyproject.toml", ".github/workflows/evidence.yml"]
# review iter-393 should-fix 2b: the loader styles that take no `spec_from_file_location`
DYNAMIC = {"run_path", "import_module", "__import__", "exec", "eval", "SourceFileLoader", "spec_from_loader",
           "load_module", "load_source"}
PATH_CALLS = {"join", "joinpath", "with_name", "Path", "spec_from_file_location"}


def path_of(node, names, here):
    """The path an expression builds from `__file__` with `Path(...)`, `.resolve()`, `.parent`, `.parents[k]`,
    `.with_name("x")`, `/ "x"` and names bound to such paths; None for any other expression."""
    if isinstance(node, ast.Name):
        return here if node.id == "__file__" else names.get(node.id)
    if isinstance(node, ast.Call) and not node.keywords:
        func = node.func
        if isinstance(func, ast.Name) and func.id == "Path" and len(node.args) == 1:
            return path_of(node.args[0], names, here)
        if isinstance(func, ast.Attribute) and func.attr == "resolve" and not node.args:
            return path_of(func.value, names, here)
        if (isinstance(func, ast.Attribute) and func.attr == "with_name" and len(node.args) == 1
                and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
            base = path_of(func.value, names, here)
            return base.with_name(node.args[0].value) if base else None
    if isinstance(node, ast.Attribute) and node.attr == "parent":
        base = path_of(node.value, names, here)
        return base.parent if base else None
    if (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute) and node.value.attr == "parents"
            and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, int)):
        base = path_of(node.value.value, names, here)
        return base.parents[node.slice.value] if base else None
    if (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and isinstance(node.right, ast.Constant)
            and isinstance(node.right.value, str)):
        base = path_of(node.left, names, here)
        return base / node.right.value if base else None
    return None


def _name(func):
    return func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None


def built_paths(source, here):
    """(files, unresolved) for the module `source` at repo path `here`: the repo files other than itself it
    builds a path to, and, failing closed, each load the read cannot follow: a `.py` string it cannot resolve
    used as a path part (a `/` operand or an argument of a PATH_CALLS call; a downloaded file's name, as
    research/escalation_signals.py builds for each `tools.py` it parses, is neither), a `spec_from_file_location`
    whose path is neither resolved nor the parameter of the helper it sits in, a call of such a helper whose
    path is not resolved (called by name, or through an attribute of anything but an imported name), a DYNAMIC
    call, a `sys.path` entry other than the repo root, or an `import` of a top-level repo folder other than the
    package. A name resolves only when the file binds it once, and a path is normalized before it is placed
    (review iter-393 should-fix 1 and 2, nits 2 and 3)."""
    tree = ast.parse(source)
    bound = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            bound[node.id] = bound.get(node.id, 0) + 1
        if isinstance(node, ast.arg):
            bound[node.arg] = bound.get(node.arg, 0) + 1
    names = {}
    for _ in range(3):  # a name bound from a name bound later in the file resolves on a later pass
        for node in ast.walk(tree):
            if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                    and bound[node.targets[0].id] == 1):
                value = path_of(node.value, names, here)
                if value is not None:
                    names[node.targets[0].id] = value
    files, unresolved, used = set(), [], set()
    for node in ast.walk(tree):
        value = path_of(node, names, here)
        if value is not None:
            used.update(id(n) for n in ast.walk(node))
            value = Path(os.path.normpath(value))
            if value != here and ROOT in value.parents and value.is_file():
                files.add(value.relative_to(ROOT).as_posix())
    parents = {id(child): node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    folders = {p.name for p in ROOT.iterdir() if p.is_dir() and p.name != "model_routing"}
    imported = {(a.asname or a.name).split(".")[0] for n in ast.walk(tree)
                if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    helpers, inside = {}, set()
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef):
            params = [a.arg for a in fn.args.args]
            for call in ast.walk(fn):
                if isinstance(call, ast.Call) and _name(call.func) == "spec_from_file_location":
                    arg = call.args[1] if len(call.args) > 1 else None
                    if isinstance(arg, ast.Name) and arg.id in params:
                        helpers[fn.name] = (params.index(arg.id), arg.id)
                        inside.add(id(call))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith(".py"):
            parent = parents.get(id(node))
            part = (isinstance(parent, ast.BinOp) and isinstance(parent.op, ast.Div)) or (
                isinstance(parent, ast.Call) and node in parent.args and _name(parent.func) in PATH_CALLS)
            if part and id(node) not in used:
                unresolved.append(f"a .py string it cannot resolve: {node.value!r}")
        if isinstance(node, ast.Call):
            name = _name(node.func)
            if name in DYNAMIC:
                unresolved.append(f"a {name} call")
            if name == "spec_from_file_location":
                arg = node.args[1] if len(node.args) > 1 else None
                if path_of(arg, names, here) is None and id(node) not in inside:
                    unresolved.append(f"a load it cannot resolve: {ast.unparse(node)}")
            via = node.func.value if isinstance(node.func, ast.Attribute) else None
            if name in helpers and not (isinstance(via, ast.Name) and via.id in imported):
                index, param = helpers[name]
                given = [k.value for k in node.keywords if k.arg == param]
                given += node.args[index:index + 1]
                if len(given) != 1 or path_of(given[0], names, here) is None:
                    unresolved.append(f"a {name} call it cannot resolve: {ast.unparse(node)}")
            func = node.func
            if (isinstance(func, ast.Attribute) and func.attr in ("insert", "append", "extend")
                    and isinstance(func.value, ast.Attribute) and func.value.attr == "path"
                    and isinstance(func.value.value, ast.Name) and func.value.value.id == "sys"):
                entry = node.args[-1] if node.args else None
                if isinstance(entry, ast.Call) and _name(entry.func) == "str" and len(entry.args) == 1:
                    entry = entry.args[0]
                value = path_of(entry, names, here)
                if value is None or Path(os.path.normpath(value)) != ROOT:
                    unresolved.append(f"a sys.path entry other than the repo root: {ast.unparse(node)}")
        if isinstance(node, (ast.Import, ast.ImportFrom)) and not getattr(node, "level", 0):
            modules = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            unresolved += [f"an import of {m}" for m in modules if m.split(".")[0] in folders]
    return files, unresolved


def load_closure(seeds):
    """(files, unresolved): each repo file the seed modules build a path to, followed through every `.py` file
    found, at any depth, with the unresolved loads of every module read, each as (module, what)."""
    todo, seen, files, unresolved = list(seeds), set(), {}, []
    while todo:
        module = todo.pop()
        if module in seen:
            continue
        seen.add(module)
        found, missed = built_paths((ROOT / module).read_text(encoding="utf-8"), ROOT / module)
        unresolved += [(module, what) for what in missed]
        for path in found:
            files.setdefault(path, set()).add(module)
            if path.endswith(".py"):
                todo.append(path)
    return files, unresolved


def job_seeds(text):
    scripts = [line.split()[1] for line in run_commands(text) if line.startswith("python ")]  # v1.842: past `timed `
    package = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "model_routing").rglob("*.py"))
    return sorted(set(scripts)) + package


def paths_entries(text):
    block = dict(top_blocks(text))["on"]
    return re.findall(r'^      - "([^"]+)"$', block.split("    paths:\n", 1)[1], re.M)


def test_paths_name_each_file_outside_evidence_and_the_package_that_the_job_loads():
    text = workflow_text()
    files, unresolved = load_closure(job_seeds(text))
    assert unresolved == []
    outside = sorted(f for f in files if not f.startswith(INSIDE))
    assert outside == LOADED_OUTSIDE
    assert files["research/escalation_signals.py"] == {"evidence/tau2-bench/cascades.py"}
    assert files["research/escalation_public_tests.py"] == {"evidence/livecodebench/cascades.py"}
    assert files["research/livecodebench_cost.py"] == {"evidence/livecodebench/cascades.py"}
    assert paths_entries(text) == PATHS
    for path in LOADED_OUTSIDE:  # v1.559: each of them dropped fails
        assert problems(text.replace(f'      - "{path}"\n', ""), readme(),
                        CI.read_text(encoding="utf-8")) == ["triggers or paths differ"], path


def test_the_load_read_follows_loads_at_depth_two_and_fails_closed():
    # The Longtail-SWE delegation script (row CI27, not yet in Regenerate) loads research/longtail_per_call.py,
    # which loads research/longtail_delegation.py, so its lines need both in `paths`.
    files, unresolved = load_closure(["evidence/longtail-swe-delegation/results.py"])
    assert unresolved == []
    assert sorted(f for f in files if not f.startswith(INSIDE)) == [
        "research/longtail_delegation.py", "research/longtail_per_call.py"]
    here = ROOT / "evidence" / "fake" / "script.py"
    root = "import sys\nfrom pathlib import Path\nROOT = Path(__file__).resolve().parents[2]\n"
    target = 'Path(__file__).resolve().parents[2] / "research" / "escalation_signals.py"'
    helper = ("import importlib.util\nfrom pathlib import Path\n"
              "def _load(name, path):\n    spec = importlib.util.spec_from_file_location(name, path)\n    return spec\n")
    found, missed = built_paths(helper + 'm = _load("m", Path(__file__).resolve().parents[2] / "research" / '
                                '"escalation_signals.py")\n', here)
    assert found == {"research/escalation_signals.py"} and missed == []
    mutants = {
        "an os.path.join": ('import os\nX = os.path.join("research", "escalation_signals.py")\n',
                            "a .py string it cannot resolve: 'escalation_signals.py'"),
        "a helper given an unresolved path": (helper + 'm = _load("m", some_path)\n',
                                              "a _load call it cannot resolve: _load('m', some_path)"),
        "a direct load of an unresolved path": (
            "import importlib.util\ns = importlib.util.spec_from_file_location('m', where)\n",
            "a load it cannot resolve: importlib.util.spec_from_file_location('m', where)"),
        "an import of research": ("import research.escalation_signals\n", "an import of research.escalation_signals"),
        "an import_module": ('import importlib\nm = importlib.import_module("research")\n', "a import_module call"),
        # review iter-393 should-fix 1 and 2a, nit 2: a subfolder on sys.path, a helper called through an
        # attribute, a name bound twice
        "a subfolder on sys.path": (
            root + 'sys.path.insert(0, str(ROOT / "research"))\nimport escalation_signals\n',
            "a sys.path entry other than the repo root: sys.path.insert(0, str(ROOT / 'research'))"),
        "a helper through an attribute": (helper + 'm = obj._load("m", where)\n',
                                          "a _load call it cannot resolve: obj._load('m', where)"),
        "a name bound twice": (
            helper + f"path = {target}\nfor path in where:\n    s = importlib.util.spec_from_file_location('m', path)\n",
            "a load it cannot resolve: importlib.util.spec_from_file_location('m', path)"),
    }
    for source, problem in mutants.values():
        assert built_paths(source, here)[1] == [problem]
    # should-fix 2b: a loader that takes no spec_from_file_location fails on each of its calls
    assert built_paths('from importlib.machinery import SourceFileLoader\nm = SourceFileLoader("m", where).load_module()\n',
                       here)[1] == ["a load_module call", "a SourceFileLoader call"]
    # the repo root on sys.path is the one entry allowed (the Longtail-SWE scripts add it)
    assert built_paths(root + "sys.path.insert(0, str(ROOT))\n", here) == (set(), [])
    # nit 3: a path with `..` parts is placed by where it points, here outside evidence/
    dotdot = 'from pathlib import Path\nP = Path(__file__).resolve().parent / ".." / ".." / "research" / "escalation_signals.py"\n'
    assert built_paths(dotdot, here) == ({"research/escalation_signals.py"}, [])


# --- v1.832 (row E28d): README's `### RouterBench` block in the workflow ------------------------------------------------


def test_the_workflow_reruns_the_routerbench_readme_block_first_and_compares_its_file_first():
    # DESIGN 12.13 RouterBench bullet: the four lines after its install line, the `evidence` extra's, lead `Regenerate`,
    # its file leads `Compare`, and the README sentence counts it; the top comment gives no reason for leaving one out
    section = subsection(readme(), "RouterBench")
    found = re.findall(r"```bash\n(.*?)```", section, re.S)
    assert len(found) == 1 and found[0].rstrip("\n").split("\n") == [LONGTAIL_INSTALL] + ROUTERBENCH_LINES
    text = workflow_text()
    run = run_commands(text)
    assert run[:4] == ROUTERBENCH_LINES and run[4] == "python evidence/autobench-2026/convert.py --out " \
        "autobench-matrix.jsonl --task-by all"
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    assert compare.startswith(f"        run: git diff --exit-code -- {ROUTERBENCH_FILE} evidence/autobench-2026/results.json ")
    assert out_paths(readme_commands(readme()))[0] == ROUTERBENCH_FILE
    head = text.split("\n\non:\n", 1)[0].split("\n")
    comment = " ".join(line[2:] for line in head if line.startswith("# "))
    assert comment.startswith("Reruns the regenerate commands of the README subsections RouterBench, AutoBench, ")
    for gone in ("left out", "stays out", "70 seconds", "pandas", "That is its README block"):
        assert gone not in comment, gone
    sentence = readme_sentence(readme())
    assert "of the RouterBench, AutoBench, " in sentence and sentence.endswith(" changes by a byte.")
    assert "; RouterBench" not in sentence and "70 seconds" not in sentence
    assert ("Regenerate (about 11 seconds for the evaluate step on one laptop core; the dataset downloads into a cache "
            "folder outside the repo):\n\n```bash\n") in section
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["the compare step without the RouterBench results file"](text), readme(), ci_text) == [
        "Compare is not the diff of the committed results"]
    assert problems(with_lines(text, lambda ls: ls[:2] + ls[3:]), readme(), ci_text) == [
        "Regenerate is not the README commands in order"]  # its evaluate line dropped, the timer line first (v1.842)
    design = DESIGN.read_text(encoding="utf-8").split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0]
    [bullet] = [x for x in design.split("\n") if x.startswith("- RouterBench is rerun (v1.832, row E28d; ")]
    # v1.868 (row E30c): the pre-v1.832 reason (`that needs pandas, and its evaluate step took about 70 seconds`) and
    # the v1.832 local seconds (1.22, 10.84 and 0.07 on Python 3.12.7) left the bullet for 12.13's room
    assert "70 seconds" not in bullet and "10.84" not in bullet and "Python 3.12.7" not in bullet
    for phrase in ("(v1.832, row E28d; left out to v1.831): its source is a 99,567,659-byte pickle, the 12.6 "
                   "`SIZE`, which from v1.825 the job downloads, checks and unpickles for the 12.33 block with "
                   "the pandas `Install` adds. Its block alone",
                   "the 12.33 block's converter line, the same line, is the one the 12.34 rule leaves out",
                   "names the eleven subsections whose commands it reruns and gives no reason for leaving one out",
                   "then the eleven names in README heading order"):
        assert phrase in bullet, phrase
    assert f"a {routerbench_size():,}-byte pickle" in bullet
    assert "RouterBench stays out" not in design and "thirty results files of the `Compare` step" in design  # v1.861, v1.868, v1.915, v1.921
    # DESIGN 12.8's README bullet: the sentence names RouterBench among the reruns and gives no reason
    evidence_spec = DESIGN.read_text(encoding="utf-8").split("\n### 12.8 ", 1)[1].split("\n### ", 1)[0]
    assert evidence_spec.count("names the subsections the workflow reruns, RouterBench too from v1.832 (row E28d), "
                               "and the count of results files those commands write (12.13) (history: ") == 1
    assert "all but RouterBench" not in evidence_spec and "why RouterBench is left out" not in evidence_spec
    # DESIGN 13.15's workflow bullet names no count of the subsections, which v1.832 made eleven
    ledger = DESIGN.read_text(encoding="utf-8").split("\n### 13.15 ", 1)[1].split("\n### ", 1)[0]
    assert "the top comment names that RESULTS.md after the README subsections, " in ledger
    assert "after the ten subsections" not in ledger
    assert "in command order, thirty files from `evidence/routerbench/results.json` to " in design  # v1.868, v1.915, v1.921
    assert "with a test that the README holds those eleven `### ` headings in that order" in design
    # eighteen from v1.861 (row E29c), nineteen from v1.868 (row E30c), twenty from v1.915 (row ENSEMBLE3b), twenty-one
    # from v1.921 (row ENSEMBLE4b)
    assert "the twenty-one `Compare` mutants (" in design and "or the RouterBench (v1.832), LLMRouterBench," in design
    rule = DESIGN.read_text(encoding="utf-8").split("\n### 12.34 ", 1)[1].split("\n### ", 1)[0]
    # from v1.861 (row E29c) the 12.7 block's count follows, from v1.868 (row E30c) the 12.36 block's and from v1.915
    # (row ENSEMBLE3b) the 12.4 block's, and from v1.921 (row ENSEMBLE4b) LLMRouterBench's 12.4 block's
    assert ("so the README holds 49 rerun commands and `Regenerate` runs 47 of them, of the 13 lines it takes from "
            "`## Regenerate` blocks, 12, and of the 3 of the 12.33 block, 2, of the 3 of the 12.7 block, 2, of the "
            "3 of the 12.36 block, 2, of the 4 of the 12.4 block, 3, and of the 4 of LLMRouterBench's 12.4 block, "
            "3.") in rule
    assert len(expected_commands(readme())) == 49 and len(run) == len(regenerate_commands(readme())) == 90  # 82 to v1.867, 84 to v1.914, 87 to v1.920
    notes = (ROOT / ROUTERBENCH_NOTES).read_text(encoding="utf-8")
    assert notes.count("The evaluate step takes about 11 seconds on one laptop core and its output is about 2.7 MB,") == 1
    assert "70 seconds" not in notes


def test_the_changelog_holds_v1_832_and_its_clause_left_the_status_line():
    # v1.832 (row E28d): the CHANGELOG line under DOC24's 600 bytes, and the Status clause, which pushed v1.827's out;
    # named test_the_changelog_ends_with_v1_832_and_the_status_line_leads_with_it until v1.833 (row CI39), whose
    # line ends the file and whose clause leads, and test_the_changelog_holds_v1_832_and_the_status_line_keeps_its_clause
    # until v1.837 (row T107), whose clause pushed v1.832's out of the line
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
    last = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")[-329]
    assert last.startswith("- v1.832 (2026-12-06): CI, docs and tests (12.8, 12.13, 12.33, 12.34, 13.15, row E28d). ")
    assert ("The `evidence` workflow reruns README's `### RouterBench` block first, whose evaluate step took 10.84 s on "
            "Python 3.12, and `Compare` adds `evidence/routerbench/results.json`, 26 files; ") in last
    assert "; the 12.34 rule leaves out the 12.33 block's converter line, the README sentence counts 15 files and" in last
    assert last.endswith(" No package module or results file changes.")
    assert len(last.encode("utf-8")) <= 600 and last.isascii()
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # its clause ended the line from v1.836 (row HEALTH1a) and left it at v1.837 (row T107), so v1.833's ended it;
    # from v1.838 (row T108), whose clause pushed v1.833's off, v1.834's ended it; from v1.839 (row HEALTH1b), whose
    # clause pushed v1.834's off, v1.835's ended it; from v1.840 (row HEALTH1c), whose clause pushed v1.835's off,
    # v1.836's ends it
    assert "; v1.832, " not in status and "comment give no reason for leaving it out (row E28d)" not in status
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
    assert status.endswith("`10**400` built and `select` ended in `OverflowError` "
                           "(row TASKTOK1); earlier versions are in CHANGELOG.md)")
    assert status.count("; v1.") == 4 and "; v1.827, " not in status and "; v1.828, " not in status


def test_the_readme_less_v1_832_s_words_is_v1_831_s():
    # v1.832 (row E28d): the three README swaps, undone, give 253dd57's README byte for byte, and the chain that
    # reads through without_v1_824 starts from them
    import hashlib
    from test_readme_trim import ADDED_V1_850  # v1.850 (row DOC70)
    from test_readme_trim import GROWN_V1_851  # v1.851 (row T115)
    from test_readme_trim import GROWN_V1_852  # v1.852 (row T116)
    from test_readme_trim import GROWN_V1_869  # v1.869 (row DOC72)
    from test_readme_trim import ADDED_V1_870  # v1.870 (row DOC73)
    from test_readme_trim import ADDED_V1_872  # v1.872 (row DOC76)
    from test_readme_trim import GROWN_V1_875  # v1.875 (row BUDGET7b)
    from test_readme_trim import GROWN_V1_832, README_SHA256_V1_823, README_SHA256_V1_831, without_v1_824, \
        without_v1_832
    text = readme()
    old = without_v1_832(text)
    assert hashlib.sha256(old.encode("utf-8")).hexdigest() == README_SHA256_V1_831
    # from v1.850 (row DOC70) without_v1_832 takes out the health-rule paragraph first (ADDED_V1_850)
    # v1.851 (row T115): GROWN_V1_851, its two restated paragraphs (tests/test_health_readme_v1_851.py)
    # v1.852 (row T116): GROWN_V1_852, its two restated clauses (tests/test_health_readme_v1_852.py)
    # v1.869 (row DOC72): GROWN_V1_869, its five trimmed paragraphs (tests/test_readme_room_v1_869.py)
    # v1.870 (row DOC73): ADDED_V1_870, its sentence on the request-limit replays (tests/test_readme_rate_limit_replays_v1_870.py)
    # v1.872 (row DOC76): ADDED_V1_872, its words on a 503's close (tests/test_readme_503_close_v1_872.py)
    # v1.875 (row BUDGET7b): GROWN_V1_875, its words on a limiter of your own in the rate-limit paragraph and the Limitations line (tests/test_readme_limiter_v1_875.py)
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
    # v1.889 (row DOC79): ADDED_V1_889, its bullet on the adapter's redaction (tests/test_readme_redaction_v1_889.py)
    # v1.897 (row DOC81): ADDED_V1_897, its paragraph on the run's deadline (tests/test_readme_workflow_deadline_v1_897.py)
    # v1.919 (row DOC91): ADDED_V1_919, its `--panel-oracle-k` bullet in the evaluate subsection (tests/test_readme_panel_bound_v1_919.py)
    # v1.922 (row ENSEMBLE4c): GROWN_V1_922, the `--panel-oracle-k` bullet's LLMRouterBench words (tests/test_readme_panel_bound_v1_922.py)
    assert len(text.encode("utf-8")) - len(old.encode("utf-8")) - ADDED_V1_850 - GROWN_V1_851 - GROWN_V1_852 - GROWN_V1_869 - ADDED_V1_870 - ADDED_V1_872 - GROWN_V1_875 - ADDED_V1_885 - GROWN_V1_886 - GROWN_V1_887 - GROWN_V1_888 - GROWN_V1_898 - GROWN_V1_902 - GROWN_V1_907 - GROWN_V1_909 - GROWN_V1_927 - GROWN_V1_928 - GROWN_V1_953 - GROWN_V1_956 - GROWN_V1_1010 - GROWN_V1_1023 - GROWN_V1_1032 - GROWN_V1_1035 - ADDED_V1_1077 - ADDED_V1_980 - ADDED_V1_919 - GROWN_V1_922 - ADDED_V1_889 - ADDED_V1_897 == GROWN_V1_832 == -127
    assert without_v1_832(old) == old and old.count("RouterBench is left out of it") == 1
    assert hashlib.sha256(without_v1_824(text).encode("utf-8")).hexdigest() == README_SHA256_V1_823


# --- v1.842 (row CI40): each `Regenerate` command runs through `timed`, which prints its seconds ----------------------

@pytest.mark.parametrize("name", sorted(TIMER_MUTANTS))
def test_a_timer_mutant_fails_on_the_one_check_it_names(name):
    text = workflow_text()
    mutant = MUTANTS[name](text)
    assert mutant != text, name
    assert problems(mutant, readme(), CI.read_text(encoding="utf-8")) == [TIMER_MUTANTS[name]], name


def test_every_regenerate_command_runs_through_the_timer():
    text = workflow_text()
    lines = [line.strip() for line in regenerate_lines(text)[1]]
    commands = regenerate_commands(readme())
    assert lines[0] == TIMER and len(lines) == len(commands) + 1 == 91  # 81 until v1.861 (row E29c), 83 until v1.868
    # (row E30c), 85 until v1.915 (row ENSEMBLE3b), 88 until v1.921 (row ENSEMBLE4b)
    assert all(line.startswith(TIMED) and not line[len(TIMED):].startswith(TIMED) for line in lines[1:])
    assert [line[len(TIMED):] for line in lines[1:]] == commands == run_commands(text)
    # the name is the timer's and its commands' alone: no other step and no comment names it
    assert text.count("timed") == len(lines) and "TIMEFORMAT" not in text.replace(TIMER, "")


def test_the_workflows_timer_prints_each_commands_seconds_and_keeps_its_output_and_failing_status(tmp_path):
    # The workflow's own first `Regenerate` line, run as GitHub runs a `shell: bash` step: a redirect takes the
    # command's stdout alone, a `%` in a command is printed as written, and a failing command ends the script with its
    # status after its seconds line, so no later line runs
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("no bash on this machine")
    timer = regenerate_lines(workflow_text())[1][0].strip()
    assert timer == TIMER
    script = tmp_path / "step.sh"
    script.write_text("\n".join([timer, "timed echo out > out.txt", "timed printf '%s\\n' 'a%b' > percent.txt",
                                 "timed sh -c 'echo err >&2; exit 3'", "echo after > after.txt", ""]),
                      encoding="utf-8")
    done = subprocess.run([bash, *STEP_SHELL[1:], str(script)], cwd=tmp_path,
                          capture_output=True, text=True, timeout=60, env={**os.environ, "LC_ALL": "C"})
    assert done.returncode == 3 and done.stdout == ""
    assert (tmp_path / "out.txt").read_text(encoding="utf-8") == "out\n"
    assert (tmp_path / "percent.txt").read_text(encoding="utf-8") == "a%b\n"
    assert not (tmp_path / "after.txt").exists()
    err = done.stderr.splitlines()
    found = [SECONDS_LINE.match(line) for line in err]
    assert [m[2] for m in found if m] == ["echo out", "printf %s\\n a%b", "sh -c echo err >&2; exit 3"]
    assert [line for line, m in zip(err, found) if not m] == ["err"]
    assert all(float(m[1]) < 30 for m in found if m)


def test_design_12_13_states_the_timer_in_a_bullet_after_the_steps_one():
    # review iter-747 must-fix 1: the bullet is short, so 12.13 stays at least 1,500 bytes under its cap
    # (tests/test_design_budget.py); the Steps bullet keeps its words but `commands` for `lines`, and the Tests
    # bullet only its count
    section = DESIGN.read_text(encoding="utf-8").split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0].split("\n")
    [at] = [n for n, line in enumerate(section) if line.startswith("- Steps, in this order: ")]
    assert ("`Regenerate` (one `run` block whose commands are, in order, the README regenerate commands of "
            "`### RouterBench` (v1.832), ") in section[at]
    # v1.843 (row T110): the bullet's opening shortened and the stderr sentence added
    assert section[at + 1] == (
        "- Seconds per command (v1.842, row CI40): `Regenerate` opens by defining the bash function `timed`; each "
        "later line is `timed ` and one command, which prints `seconds: <s> <command>` to stderr when it ends and "
        "keeps its output and exit status. No line holds `2>`, `&>` or `>&`, as a stderr redirect would take its "
        "seconds (v1.843, row T110). A slice adding `Regenerate` lines states their seconds from it")
    assert section[at + 2].startswith("- RouterBench is rerun (v1.832, row E28d; ")
    [tests] = [line for line in section if line.startswith("- Tests, in `tests/test_evidence_workflow.py` ")]
    # eighteen from v1.861 (row E29c), nineteen from v1.868 (row E30c), twenty from v1.915 (row ENSEMBLE3b), twenty-one
    # from v1.921 (row ENSEMBLE4b)
    assert f"and each of {len(MUTANTS)} broken workflows fails the check, the twenty-one `Compare` mutants" in tests
    assert "timed" not in tests and "timer" not in tests

def test_the_changelog_holds_v1_842_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_842_and_the_status_line_leads_with_it until v1.843 (row T110), whose
    # CHANGELOG line ends the file and whose clause leads the Status line
    # named test_the_changelog_holds_v1_842_and_its_clause_comes_second_in_the_status_line until row T131 (at v1.1134,
    # review iter-944 nit 1)
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-319].startswith("- v1.842 (2026-12-06): CI, docs and tests (12.13, row CI40). The `evidence` "
                                    "workflow's `Regenerate` step opens with a bash function `timed` and runs each "
                                    "command through it, which prints `seconds: <s> <command>` to the step's log ")
    assert changelog[-319].endswith(" `Compare`, the commands and every results file are unchanged.")
    assert changelog[-319].isascii() and len(changelog[-319].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.842 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # its clause ended the line from v1.846 (row CI25) and leaves it from v1.847 (row T112)
    assert "; v1.842, " not in status and "runs through `timed`, which prints its seconds" not in status
    assert status.endswith("(row TASKTOK1); earlier versions are in CHANGELOG.md)") and status.count("; v1.") == 4
    assert "; v1.837, " not in status and status.isascii()


# --- v1.843 (row T110): the timer checks fire on their own mutants alone, and no line redirects stderr ----------------

@pytest.mark.parametrize("name", sorted(REGENERATE_MUTANTS))
def test_a_regenerate_line_mutant_fails_on_its_full_problem_list(name):
    # review iter-747 should-fix 1: at 1fc8435 the extra command (a bare `echo extra`) and the comment (`# x`) also
    # failed the prefix check
    text = workflow_text()
    mutant = MUTANTS[name](text)
    assert mutant != text, name
    assert problems(mutant, readme(), CI.read_text(encoding="utf-8")) == REGENERATE_MUTANTS[name], name


def test_no_regenerate_line_redirects_stderr_and_each_redirect_is_a_plain_one_of_stdout():
    lines = [line.strip() for line in regenerate_lines(workflow_text())[1]]
    assert not [line for line in lines if STDERR_REDIRECT.search(line)]
    redirects = [line for line in lines if ">" in line]
    assert len(redirects) == 16 and all(line.count(">") == 1 and " > " in line for line in redirects)
    for probe in ("x 2> e", "x 2>&1", "x &> e", "x &>> e", "x >& e", "x > o 2>> e"):
        assert STDERR_REDIRECT.search(probe), probe
    for probe in ("x > o", "x >> o", "x --out a.json"):
        assert not STDERR_REDIRECT.search(probe), probe


def test_a_stderr_redirect_on_a_timed_line_takes_its_seconds_line_out_of_the_log(tmp_path):
    # review iter-747 should-fix 2, the reason for the rule: the redirect is the function call's, so `time` writes
    # into the file
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("no bash on this machine")
    timer = regenerate_lines(workflow_text())[1][0].strip()
    assert timer == TIMER
    script = tmp_path / "step.sh"
    script.write_text("\n".join([timer, "timed echo out > out.txt 2> err.txt", "timed echo kept > kept.txt", ""]),
                      encoding="utf-8")
    done = subprocess.run([bash, *STEP_SHELL[1:], str(script)], cwd=tmp_path,
                          capture_output=True, text=True, timeout=60, env={**os.environ, "LC_ALL": "C"})
    assert done.returncode == 0 and done.stdout == ""
    assert [SECONDS_LINE.match(line)[2] for line in done.stderr.splitlines()] == ["echo kept"]
    err = (tmp_path / "err.txt").read_text(encoding="utf-8").splitlines()
    assert len(err) == 1 and SECONDS_LINE.match(err[0])[2] == "echo out"
    assert (tmp_path / "out.txt").read_text(encoding="utf-8") == "out\n"


def test_design_12_13_drops_the_cascades_clause_design_7_states():
    text = DESIGN.read_text(encoding="utf-8")
    section = text.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0]
    assert "all of which the committed file needs, its 713 problems being those of the four together" not in section
    assert ("downloads the four `release_v4` files of the problem release (7 v1.551), 3,793,992,284 bytes. "
            "`fetch_release` tries each missing file up to three times") in section
    seven = text.split("\n## 7. ", 1)[1].split("\n## 8. ", 1)[0]  # its v1.550 Items sub-bullet
    assert seven.count("the files of the dataset's `release_v4`, which hold the 713 kept problems of 12.16 ") == 1


def test_the_changelog_holds_v1_843_and_its_clause_leaves_the_status_line():
    # named test_the_changelog_ends_with_v1_843_and_the_status_line_leads_with_it until v1.844 (row E28e), whose
    # CHANGELOG line follows it and whose Status clause leads, then test_the_changelog_holds_v1_843_and_the_status_
    # line_keeps_its_clause until v1.848 (row T113), whose clause pushes v1.843's off the line
    changelog = CHANGELOG.read_text(encoding="utf-8").splitlines()
    assert changelog[-318].startswith("- v1.843 (2026-12-06): docs and tests (12.13, row T110, review iter-747 "
                                    "should-fix 1 and 2, nits 1 and 2). No `Regenerate` line may hold `2>`, `&>` or "
                                    "`>&`, ")
    assert changelog[-318].endswith("; 12.13 drops a LiveCodeBench cascades clause that DESIGN 7 states. The workflow is "
                                  "unchanged.")
    assert changelog[-318].isascii() and len(changelog[-318].encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.843 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # its clause ended the line from v1.847 (row T112) and leaves it from v1.848 (row T113)
    assert "; v1.843, " not in status and "no `Regenerate` line holds a stderr redirect" not in status
    assert status.endswith("(row TASKTOK1); earlier versions are in CHANGELOG.md)") and status.count("; v1.") == 4
    assert "; v1.838, " not in status and status.isascii()


def test_the_changelog_holds_v1_847_and_its_clause_left_the_status_line():
    # v1.847 (row T112, review iter-752 should-fix 1, nits 1 and 2); named test_the_changelog_ends_with_v1_847_and_
    # the_status_line_leads_with_it until v1.848 (row T113), whose CHANGELOG line follows it and whose clause leads,
    # then test_the_changelog_holds_v1_847_and_its_clause_comes_second_in_the_status_line until v1.849 (row T114),
    # then ..._comes_third_in_the_status_line until v1.850 (row DOC70), then ..._comes_fourth_in_the_status_line until
    # v1.851 (row T115), then ..._comes_fifth_in_the_status_line until v1.852 (row T116), whose clause pushed it off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-314]
    # review iter-753 nit 6: the clause on the runs it leaves out, and one line of this version
    assert "and the 904 s run 45259864392, whose longest log gap was 240 s, and that 120 minutes ends none;" in last
    assert sum(line.startswith("- v1.847 ") for line in changelog) == 1
    assert last.startswith("- v1.847 (2026-12-07): CI, docs and tests (12.13, row T112, review iter-752 should-fix 1, "
                           "nits 1 and 2). 12.13 says the newest 60 runs were five days of runs at v1.846, ")
    assert "(row CI30) and the 904 s run 45259864392, whose longest log gap was 240 s," in last
    assert "the workflow comment says `the slowest of its newest 60 runs`." in last
    # nit 2: the v1.846 line is history, so this line says what its rounding clause rounds
    assert last.endswith(" In v1.846's line `rounded up to whole five minutes` is of ten times the 709 seconds, "
                         "and the job is unchanged.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # from v1.851 (row T115) its clause ended the Status line, v1.846's having left it; from v1.852 (row T116) it has
    # left it too, and v1.848's ends it; from v1.853 (row T117) v1.849's, and from v1.854 (row E28f) v1.850's, and
    # from v1.855 (row T119) v1.851's, and from v1.856 (row T120) v1.852's
    assert "; v1.847, " not in status and "workflow comment names the window (row T112)" not in status
    # from v1.857 (row E29a) v1.852's clause has left the line too, and v1.853's ends it
    # from v1.858 (row E29b) v1.853's clause has left the line too, and v1.854's ends it
    # from v1.859 (row T121) v1.854's clause has left the line too, and v1.855's ends it
    # from v1.860 (row T122) v1.855's clause has left the line too, and v1.856's ends it
    # from v1.861 (row E29c) v1.856's clause has left the line too, and v1.857's ends it
    # from v1.862 (row DOC71) v1.857's clause has left the line too, and v1.858's ends it
    # from v1.863 (row E30a) v1.858's clause has left the line too, and v1.859's ends it
    # from v1.864 (row T124) v1.859's clause has left the line too, and v1.860's ends it
    # from v1.865 (row DOC75) v1.860's clause has left the line too, and v1.861's ends it
    # from v1.866 (row T125) v1.861's clause has left the line too, and v1.862's ends it
    # later versions pushed more off; the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert status.endswith("`10**400` built and `select` ended in `OverflowError` (row TASKTOK1); earlier versions are in "
                           "CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()


def test_the_changelog_holds_v1_848_and_its_clause_left_the_status_line():
    # v1.848 (row T113, review iter-753 should-fix 1, nits 1 and 3): the line names what v1.847 cut from 12.13,
    # since v1.847's line is history, and what this version adds and drops; named test_the_changelog_ends_with_
    # v1_848_and_the_status_line_leads_with_it until v1.849 (row T114), whose line follows it and whose clause leads,
    # then ..._comes_second_in_the_status_line until v1.850 (row DOC70), then ..._comes_third_in_the_status_line until
    # v1.851 (row T115), then ..._comes_fourth_in_the_status_line until v1.852 (row T116), then
    # ..._comes_fifth_in_the_status_line until v1.853 (row T117), whose clause pushed it off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-313]
    assert last.startswith("- v1.848 (2026-12-07): docs and tests (12.13, row T113, review iter-753 should-fix 1 and "
                           "2, nits 1 to 6). v1.847 cut from 12.13 ")
    for cut in ("the header-order and `workflow_dispatch` asides,", "the basis run's job and step seconds (705 and 680),",
                "the 89 s of `Regenerate` before the `937399a` run failed,",
                "the reasons for retrying at once and for a stall under `timeout=60`, now back;",
                "its `a stalled download` is one or two each.",
                "12.13 says any window from 2026-11-25 reads the 709 s basis, for `five days of runs`,",
                "and drops its socket-timeout opening and a cascades clause counting the basis run's lines twice."):
        assert last.count(cut) == 1, cut
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.848 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # from v1.852 (row T116) its clause ended the Status line, v1.847's having left it; from v1.853 (row T117) it has
    # left it too, and v1.849's ends it; from v1.854 (row E28f) v1.850's, and from v1.855 (row T119) v1.851's, and
    # from v1.856 (row T120) v1.852's
    assert "; v1.848, " not in status and "the CHANGELOG line names what v1.847 cut (row T113)" not in status
    # from v1.857 (row E29a) v1.852's clause has left the line too, and v1.853's ends it
    # from v1.858 (row E29b) v1.853's clause has left the line too, and v1.854's ends it
    # from v1.859 (row T121) v1.854's clause has left the line too, and v1.855's ends it
    # from v1.860 (row T122) v1.855's clause has left the line too, and v1.856's ends it
    # from v1.861 (row E29c) v1.856's clause has left the line too, and v1.857's ends it
    # from v1.862 (row DOC71) v1.857's clause has left the line too, and v1.858's ends it
    # from v1.863 (row E30a) v1.858's clause has left the line too, and v1.859's ends it
    # from v1.864 (row T124) v1.859's clause has left the line too, and v1.860's ends it
    # from v1.865 (row DOC75) v1.860's clause has left the line too, and v1.861's ends it
    # from v1.866 (row T125) v1.861's clause has left the line too, and v1.862's ends it
    # later versions pushed more off; the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert status.endswith("`10**400` built and `select` ended in `OverflowError` (row TASKTOK1); earlier versions are in "
                           "CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()


def test_the_changelog_holds_v1_849_and_its_clause_left_the_status_line():
    # v1.849 (row T114, review iter-754 nits 1 to 3): the three phrases, and the trim that made their room; named
    # test_the_changelog_ends_with_v1_849_and_the_status_line_leads_with_it until v1.850 (row DOC70), whose line
    # follows it and whose clause leads, then ..._comes_second_in_the_status_line until v1.851 (row T115), then
    # ..._comes_third_in_the_status_line until v1.852 (row T116), then ..._comes_fourth_in_the_status_line until
    # v1.853 (row T117), then ..._comes_fifth_in_the_status_line until v1.854 (row E28f), whose clause pushed it off
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-312]
    assert last.startswith("- v1.849 (2026-12-07): docs and tests (12.13, row T114, review iter-754 nits 1 to 3). "
                           "12.13 says a server sending a few bytes a minute `keeps the attempt open`, ")
    for words in ("a timed-out attempt has waited `at least` 60 seconds,",
                  "and `any window of the newest runs that starts on or after 2026-11-25` reads the 709 s basis.",
                  " For room it drops the sentence that 352.508 s of the basis run were the rate-limit replay, "):
        assert last.count(words) == 1, words
    assert last.endswith(", which 12.33's seeds bullet states.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600
    assert sum(line.startswith("- v1.849 ") for line in changelog) == 1
    status = next(line for line in DESIGN.read_text(encoding="utf-8").splitlines() if line.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    # from v1.853 (row T117) its clause ended the Status line; from v1.854 (row E28f) it has left it, and v1.850's
    # ends it; from v1.855 (row T119) v1.851's, and from v1.856 (row T120) v1.852's
    assert "; v1.849, " not in status and "and drops a replay clause 12.33 states (row T114)" not in status
    # from v1.857 (row E29a) v1.852's clause has left the line too, and v1.853's ends it
    # from v1.858 (row E29b) v1.853's clause has left the line too, and v1.854's ends it
    # from v1.859 (row T121) v1.854's clause has left the line too, and v1.855's ends it
    # from v1.860 (row T122) v1.855's clause has left the line too, and v1.856's ends it
    # from v1.861 (row E29c) v1.856's clause has left the line too, and v1.857's ends it
    # from v1.862 (row DOC71) v1.857's clause has left the line too, and v1.858's ends it
    # from v1.863 (row E30a) v1.858's clause has left the line too, and v1.859's ends it
    # from v1.864 (row T124) v1.859's clause has left the line too, and v1.860's ends it
    # from v1.865 (row DOC75) v1.860's clause has left the line too, and v1.861's ends it
    # from v1.866 (row T125) v1.861's clause has left the line too, and v1.862's ends it
    # later versions pushed more off; the oldest clause kept ends it (v1.891's at v1.895, row T134)
    assert status.endswith("`10**400` built and `select` ended in `OverflowError` (row TASKTOK1); earlier versions are in "
                           "CHANGELOG.md)")
    assert status.count("; v1.") == 4 and status.isascii()


# --- v1.861 (row E29c): the LLMRouterBench rate-limit block in `Regenerate` -------------------------------------------

LLMROUTERBENCH_DELEGATION_LINE = ("python evidence/llmrouterbench-delegation/results.py --matrix llmrouterbench-matrix.jsonl "
                                  "--registry evidence/llmrouterbench-delegation/registry.json "
                                  "--out evidence/llmrouterbench-delegation/results.json")


def test_the_workflow_reruns_the_llmrouterbench_rate_limit_block_after_the_routerbench_one():
    # v1.861 (row E29c, DESIGN 12.13 LLMRouterBench rate-limit bullet, 12.7, 12.34): the 12.7 block's two replay lines
    # directly after the 12.33 block's and before the slices, its converter line the `### LLMRouterBench` one, which the
    # 12.34 rule leaves out, and its file after RouterBench's in Compare; the README sentence does not count it
    assert llmrouterbench_limit_commands() == LLMROUTERBENCH_LIMIT_LINES and LLMROUTERBENCH_LIMIT_LINES[0] == REPEATED
    assert out_paths(LLMROUTERBENCH_LIMIT_LINES) == [LLMROUTERBENCH_LIMIT_FILE]
    committed = json.loads((ROOT / LLMROUTERBENCH_LIMIT_FILE).read_text(encoding="utf-8"))
    assert committed["source"]["regenerate"] == LLMROUTERBENCH_LIMIT_LINES[:2]
    text = workflow_text()
    run = run_commands(text)
    at = run.index(LLMROUTERBENCH_LIMIT_RUN[0])
    assert run[at:at + 2] == LLMROUTERBENCH_LIMIT_RUN and run[at - 2:at] == ROUTERBENCH_LIMIT_RUN
    # v1.868 (row E30c): the RouterBench outage block's two replay lines follow, `run[at + 2]` the slices' first until then
    assert run[at + 2:at + 4] == OUTAGE_RUN and all(run.count(line) == 1 for line in LLMROUTERBENCH_LIMIT_LINES)
    # the matrix is written once, by the `### LLMRouterBench` block's first line, and only read after it
    assert run.index(REPEATED) < run.index(LLMROUTERBENCH_DELEGATION_LINE) < at
    assert [line for line in run if "llmrouterbench-matrix.jsonl" in line and "--matrix llmrouterbench" not in line
            and "--outcomes llmrouterbench" not in line] == [REPEATED]
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    assert (" evidence/routerbench/rate-limits.json evidence/llmrouterbench/rate-limits.json "
            "evidence/routerbench/outage.json ") in compare and compare.count(" evidence/") == 30  # v1.868, v1.915, v1.921
    paths = out_paths(regenerate_commands(readme()))
    assert paths.index(LLMROUTERBENCH_LIMIT_FILE) == paths.index(ROUTERBENCH_LIMIT_FILE) + 1 and len(paths) == 30
    assert LLMROUTERBENCH_LIMIT_FILE not in out_paths(readme_commands(readme()))
    assert len(out_paths(readme_commands(readme()))) == 15
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["an LLMRouterBench rate-limit line dropped"](text), readme(), ci_text) == [ORDER_PROBLEM]
    assert problems(MUTANTS["the compare step without the LLMRouterBench rate-limit file"](text), readme(), ci_text) == [
        "Compare is not the diff of the committed results"]
    # the top comment names both `## Under a request limit` sections
    head = text.split("\n\non:\n", 1)[0]
    comment = " ".join(line[2:] for line in head.split("\n") if line.startswith("# "))
    assert ("the Under a request limit sections of evidence/routerbench/RESULTS.md and "
            "evidence/llmrouterbench/RESULTS.md, the While one model is down and Panel bound sections of "
            "evidence/routerbench/RESULTS.md and the Panel bound section of evidence/llmrouterbench/RESULTS.md, "
            "which download") in comment  # from v1.868 (row E30c) with the outage,
    # from v1.915 (row ENSEMBLE3b) with the panel bound, from v1.921 (row ENSEMBLE4b) with LLMRouterBench's
    # DESIGN 12.13: the bullet directly after RouterBench's, the Steps clause and the Tests list
    design = DESIGN.read_text(encoding="utf-8")
    section = design.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0].split("\n")
    [rb] = [n for n, line in enumerate(section) if line.startswith("- RouterBench rate limits are rerun (v1.825, ")]
    assert section[rb + 1] == ("- LLMRouterBench rate limits are rerun (v1.861, row E29c): `Regenerate` runs the 12.7 "
                               "block's two replay lines after the 12.33 ones, the 12.34 rule leaving out its converter "
                               "line, and LLMRouterBench's RESULTS.md line before the block says the workflow reruns "
                               "it")  # by name: until v1.827 the number 12.7 named RouterBench's line
    joined = "\n".join(section)
    assert ("(v1.832) the line the 12.34 rule leaves out, then (v1.861) that of `evidence/llmrouterbench/RESULTS.md` "
            "(12.7) likewise, then (v1.868) the 12.36 block likewise, then (v1.915) the 12.4 block likewise, then (v1.921) "
            "LLMRouterBench's 12.4 block likewise, then (v1.525) the one") in joined
    # from v1.868 (row E30c) with the 12.36 block, from v1.915 (row ENSEMBLE3b) with the 12.4 one, from v1.921 (row
    # ENSEMBLE4b) with LLMRouterBench's
    assert ("the 12.24, 13.17, 12.26, 12.33, 12.7, 12.36 and both 12.4 blocks and the 12.27 to 12.30 ones (v1.397 to "
            "v1.561, v1.825, v1.861, v1.868, v1.915, v1.921; ") in joined
    assert ("Longtail-SWE, RouterBench rate-limit, LLMRouterBench rate-limit, RouterBench outage, RouterBench panel, "
            "LLMRouterBench panel, LiveCodeBench slice,") in joined
    assert ("then (v1.397 to v1.561, v1.825, v1.861, v1.868, v1.915, v1.921) `, and those of "
            "evidence/ledger-handoff/RESULTS.md," in joined)  # v1.915 (row ENSEMBLE3b), v1.921 (row ENSEMBLE4b)
    # 12.34: the lines it leaves out, and their place
    rule = design.split("\n### 12.34 ", 1)[1].split("\n### ", 1)[0]
    # from v1.868 (row E30c) six, the 12.36 block's the sixth; from v1.915 (row ENSEMBLE3b) seven, the 12.4 block's the
    # seventh, directly before its `evaluate` line; from v1.921 (row ENSEMBLE4b) eight, LLMRouterBench's the eighth
    for phrase in ("It leaves out eight lines, ",
                   "(v1.832) the `## Under a request limit` block of `evidence/routerbench/RESULTS.md` (12.33), "
                   "(v1.861) that of `evidence/llmrouterbench/RESULTS.md` (12.7), (v1.868) the `## While one "
                   "model is down` block of `evidence/routerbench/RESULTS.md` (12.36), (v1.915) its `## Panel "
                   "bound` block (12.4) and (v1.921) that of `evidence/llmrouterbench/RESULTS.md` (12.4), byte for "
                   "byte those of "
                   "`### LLMRouterBench`, `### LLM Routing Response Bank`, `evidence/registry-pair/RESULTS.md`, "
                   "`### RouterBench`, `### LLMRouterBench`, `### RouterBench`, `### RouterBench` and "
                   "`### LLMRouterBench`, so",
                   "and (v1.832) the 12.33 block the fourth, (v1.861) the 12.7 block the fifth and (v1.868) the 12.36 "
                   "block the sixth, each directly before its replay line, and (v1.915) the 12.4 block the seventh "
                   "and (v1.921) LLMRouterBench's 12.4 block the eighth, each directly before its `evaluate` line, "
                   "and require"):
        assert phrase in rule, phrase
    # 12.7's v1.858 bullet, amended in place, and the RESULTS.md line before the block say the workflow reruns it
    spec = design.split("\n### 12.7 ", 1)[1].split("\n### ", 1)[0]
    assert spec.count("which the `evidence` workflow reruns from v1.861, 12.13)") == 1 and "not rerun yet" not in spec
    notes = (ROOT / LLMROUTERBENCH_NOTES).read_text(encoding="utf-8")
    limit = notes.split(f"\n## {ROUTERBENCH_LIMIT_HEADING}\n", 1)[1]
    before = limit.split("```bash", 1)[0].rstrip("\n").split("\n")[-1]
    assert before == ("Regenerate (the `evidence` workflow reruns these commands on GitHub and fails if "
                      "`rate-limits.json` changes by a byte, `DESIGN.md` 12.13, v1.861; with the pinned file cached and "
                      "`LLMROUTERBENCH_RATE_LIMITS` set, a test regenerates it byte for byte, 12.7, v1.857):")
    assert "does not rerun" not in limit


def test_the_changelog_holds_v1_861_and_its_clause_left_the_status_line():
    # named ..._ends_the_status_line until v1.866 (row T125), whose clause pushed this one off
    # named ..._comes_second_in_the_status_line until v1.865 (row DOC75), whose clause pushed v1.860's off, so this
    # one ended the line
    # named test_the_changelog_ends_with_v1_861_and_the_status_line_leads_with_it until v1.862 (row DOC71), whose line
    # follows it and whose clause leads
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-300]
    assert last.startswith("- v1.861 (2026-12-08): CI, docs and tests (12.7, 12.13, 12.34, row E29c). ")
    for phrase in ("The `evidence` workflow runs evidence/llmrouterbench/rate_limits.py's replay and `--table` lines "
                   "after RouterBench's, the 12.34 rule leaving out their converter line, and `Compare` adds "
                   "evidence/llmrouterbench/rate-limits.json, 27 files;",
                   "that RESULTS.md's line before the block and 12.7's v1.858 bullet, amended in place, say the workflow "
                   "reruns it.",
                   "12.13's LiveCodeBench cascades bullet drops its v1.559 forecast of the run's seconds, and the "
                   "by-domain one its 0.07 s;",
                   "no package module, results file or README changes."):
        assert phrase in last, phrase
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and sum(x.startswith("- v1.861 ") for x in changelog) == 1
    # the two trims that made 12.13's room (tests/test_design_budget.py holds it 1,500 bytes under its cap)
    section = DESIGN.read_text(encoding="utf-8").split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0].split("\n")
    [domain] = [x for x in section if x.startswith("- tau2-bench cascades by domain are rerun (v1.561, row ESC3s): ")]
    assert "it reads the `evaluate` output the second of them writes and downloads nothing. " in domain
    assert "0.07" not in domain
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    assert status.startswith("Status: v1.1160, 2026-12-29 (v1.1160, ")
    assert "; v1.861, " not in status and "(row E29c)" not in status  # from v1.866 (row T125)
    assert "; v1.860, " not in status  # from v1.865 (row DOC75)
    # v1.861's clause pushed v1.856's off, so v1.857's ended the line; v1.862's (row DOC71) pushed v1.857's off
    assert status.count("; v1.") == 4 and status.isascii() and "; v1.856, " not in status and "; v1.857, " not in status
    assert status.endswith(" (row TASKTOK1); earlier versions are in CHANGELOG.md)")


# --- v1.868 (row E30c): the RouterBench outage block in `Regenerate` --------------------------------------------------


def test_the_workflow_reruns_the_routerbench_outage_block_after_the_llmrouterbench_rate_limit_one():
    # v1.868 (row E30c, DESIGN 12.13 outage bullet, 12.34, 12.36): the 12.36 block's two replay lines directly after
    # the 12.7 block's and before the slices, its converter line the `### RouterBench` one, which the 12.34 rule leaves
    # out, so the replay reads the matrix that line wrote, and its file after LLMRouterBench's rate-limit one in
    # Compare; the README sentence does not count it
    assert outage_commands() == OUTAGE_LINES and OUTAGE_LINES[0] == ROUTERBENCH_LINES[0]
    assert out_paths(OUTAGE_LINES) == [OUTAGE_FILE]
    committed = json.loads((ROOT / OUTAGE_FILE).read_text(encoding="utf-8"))
    assert committed["source"]["regenerate"] == OUTAGE_LINES[:2]
    text = workflow_text()
    run = run_commands(text)
    at = run.index(OUTAGE_RUN[0])
    assert run[at:at + 2] == OUTAGE_RUN and run[at - 2:at] == LLMROUTERBENCH_LIMIT_RUN
    # v1.915 (row ENSEMBLE3b): the panel block's three lines follow, `run[at + 2]` the slices' first until then
    assert run[at + 2:at + 5] == PANEL_RUN and all(run.count(line) == 1 for line in OUTAGE_LINES)
    # the matrix is written once, by the step's first line, and only read after it
    assert run.index(ROUTERBENCH_LINES[0]) == 0
    assert [line for line in run if "routerbench-matrix.jsonl" in line and "llmrouterbench-matrix" not in line
            and "--matrix routerbench" not in line and "--outcomes routerbench" not in line] == [ROUTERBENCH_LINES[0]]
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    # v1.915 (row ENSEMBLE3b): the panel file follows it, the first slice file until then, 29 files; v1.921 (row
    # ENSEMBLE4b): 30
    assert (" evidence/llmrouterbench/rate-limits.json evidence/routerbench/outage.json "
            "evidence/routerbench/panel.json ") in compare and compare.count(" evidence/") == 30
    paths = out_paths(regenerate_commands(readme()))
    assert paths.index(OUTAGE_FILE) == paths.index(LLMROUTERBENCH_LIMIT_FILE) + 1 and len(paths) == 30
    assert OUTAGE_FILE not in out_paths(readme_commands(readme()))
    assert len(out_paths(readme_commands(readme()))) == 15
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["a RouterBench outage line dropped"](text), readme(), ci_text) == [ORDER_PROBLEM]
    assert problems(MUTANTS["the compare step without the RouterBench outage file"](text), readme(), ci_text) == [
        "Compare is not the diff of the committed results"]
    # the top comment names the section after both `## Under a request limit` ones
    head = text.split("\n\non:\n", 1)[0]
    comment = " ".join(line[2:] for line in head.split("\n") if line.startswith("# "))
    # v1.915 (row ENSEMBLE3b): `and Panel bound sections` after it, `section` until then; v1.921 (row ENSEMBLE4b): a
    # comma before it, `and` until then, and LLMRouterBench's Panel bound section after
    assert ("evidence/llmrouterbench/RESULTS.md, the While one model is down and Panel bound sections of "
            "evidence/routerbench/RESULTS.md and the Panel bound section of evidence/llmrouterbench/RESULTS.md, "
            "which download") in comment
    # DESIGN 12.13: the bullet directly after LLMRouterBench's rate-limit one, and the heading names it
    design = DESIGN.read_text(encoding="utf-8")
    section = design.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0].split("\n")
    [llm] = [n for n, line in enumerate(section) if line.startswith("- LLMRouterBench rate limits are rerun (v1.861, ")]
    assert section[llm + 1] == ("- RouterBench outage is rerun (v1.868, row E30c): `Regenerate` runs the 12.36 block's "
                                "two replay lines after the 12.7 ones, the 12.34 rule leaving out its converter line, "
                                "and its RESULTS.md line before the block says the workflow reruns it")
    assert section[0].endswith("; LLMRouterBench rate limits v1.861; RouterBench outage v1.868; RouterBench panel bound "
                               "v1.915; LLMRouterBench panel bound v1.921)")  # v1.915 (row ENSEMBLE3b): `RouterBench
    # outage v1.868)` ended it until then, and v1.915's until v1.921 (row ENSEMBLE4b)
    # 12.36's v1.867 bullet, amended in place, and the RESULTS.md line before the block say the workflow reruns it
    spec = design.split("\n### 12.36 ", 1)[1].split("\n## ", 1)[0]
    assert spec.count("which the `evidence` workflow reruns from v1.868 (12.13)") == 1 and "not rerun yet" not in spec
    notes = (ROOT / ROUTERBENCH_NOTES).read_text(encoding="utf-8")
    outage = notes.split(f"\n## {OUTAGE_HEADING}\n", 1)[1]
    before = outage.split("```bash", 1)[0].rstrip("\n").split("\n")[-1]
    assert before == ("Regenerate (the `evidence` workflow reruns these commands on GitHub and fails if "
                      "`outage.json` changes by a byte, `DESIGN.md` 12.13, v1.868):")
    assert "does not rerun" not in outage


# --- v1.915 (row ENSEMBLE3b): the RouterBench panel block in `Regenerate` ---------------------------------------------


def test_the_workflow_reruns_the_routerbench_panel_block_after_the_outage_one():
    # v1.915 (row ENSEMBLE3b, DESIGN 12.4 v1.915, 12.13 panel bullet, 12.34): the `## Panel bound` block's three lines
    # directly after the 12.36 block's and before the slices, its converter line the `### RouterBench` one, which the
    # 12.34 rule leaves out, so its `evaluate` line and the script's two read the matrix that line wrote, and its file
    # after the outage one in Compare; the README sentence does not count it
    assert panel_commands() == PANEL_LINES and PANEL_LINES[0] == ROUTERBENCH_LINES[0]
    assert out_paths(PANEL_LINES) == [PANEL_FILE]
    committed = json.loads((ROOT / PANEL_FILE).read_text(encoding="utf-8"))
    assert committed["source"]["regenerate"] == [PANEL_LINES[0], PANEL_LINES[2]]
    assert committed["source"]["command"] == PANEL_LINES[1]
    text = workflow_text()
    run = run_commands(text)
    at = run.index(PANEL_RUN[0])
    # v1.921 (row ENSEMBLE4b): LLMRouterBench's panel block follows, the slices' first line until then
    assert run[at:at + 3] == PANEL_RUN and run[at - 2:at] == OUTAGE_RUN and run[at + 3] == LLMROUTERBENCH_PANEL_RUN[0]
    assert all(run.count(line) == 1 for line in PANEL_LINES)
    # the matrix is written once, by the step's first line, and only read after it
    assert run.index(ROUTERBENCH_LINES[0]) == 0
    assert [line for line in run if "routerbench-matrix.jsonl" in line and "llmrouterbench-matrix" not in line
            and "--matrix routerbench" not in line and "--outcomes routerbench" not in line] == [ROUTERBENCH_LINES[0]]
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    # v1.921 (row ENSEMBLE4b): LLMRouterBench's panel file follows, the first slice file until then, 30 files
    assert (" evidence/routerbench/outage.json evidence/routerbench/panel.json "
            "evidence/llmrouterbench/panel.json ") in compare and compare.count(" evidence/") == 30
    paths = out_paths(regenerate_commands(readme()))
    assert paths.index(PANEL_FILE) == paths.index(OUTAGE_FILE) + 1 and len(paths) == 30
    assert PANEL_FILE not in out_paths(readme_commands(readme()))
    assert len(out_paths(readme_commands(readme()))) == 15
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["a RouterBench panel line dropped"](text), readme(), ci_text) == [ORDER_PROBLEM]
    assert problems(MUTANTS["the compare step without the RouterBench panel file"](text), readme(), ci_text) == [
        "Compare is not the diff of the committed results"]
    # the `evaluate` line is a block line too: dropping it alone fails the order check
    no_evaluate = with_lines(text, lambda ls: [line for line in ls if line.strip() != TIMED + PANEL_LINES[1]])
    assert no_evaluate != text and problems(no_evaluate, readme(), ci_text) == [ORDER_PROBLEM]
    # the top comment names the section after the outage one
    head = text.split("\n\non:\n", 1)[0]
    comment = " ".join(line[2:] for line in head.split("\n") if line.startswith("# "))
    # v1.921 (row ENSEMBLE4b): LLMRouterBench's Panel bound section after it, `which` directly until then
    assert ("the While one model is down and Panel bound sections of evidence/routerbench/RESULTS.md and the Panel "
            "bound section of evidence/llmrouterbench/RESULTS.md, which download") in comment
    # DESIGN 12.13: the bullet directly after the outage one, and the heading names it
    design = DESIGN.read_text(encoding="utf-8")
    section = design.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0].split("\n")
    [outage] = [n for n, line in enumerate(section) if line.startswith("- RouterBench outage is rerun (v1.868, ")]
    # v1.921 (row ENSEMBLE4b): one bullet for both 12.4 blocks; to v1.920 `- RouterBench panel bound is rerun (v1.915,
    # row ENSEMBLE3b): `Regenerate` runs the 12.4 block's three lines after the 12.36 ones, the 12.34 rule leaving out
    # its converter line, and its RESULTS.md line after the blocks says the workflow reruns it`
    assert section[outage + 1] == ("- Panel bounds are rerun (RouterBench v1.915, row ENSEMBLE3b; LLMRouterBench v1.921, "
                                   "row ENSEMBLE4b): `Regenerate` runs each 12.4 block's three lines, RouterBench's "
                                   "after the 12.36 ones and LLMRouterBench's after those, the 12.34 rule leaving out "
                                   "their converter lines, and each RESULTS.md line after the blocks says the workflow "
                                   "reruns them")
    assert section[0].endswith("; RouterBench outage v1.868; RouterBench panel bound v1.915; LLMRouterBench panel bound "
                               "v1.921)")
    # DESIGN 12.4: v1.913's bullet, restated in place (review iter-851 nit 1), v1.914's, and v1.915's, last until
    # v1.919 (row DOC91), whose bullet follows it, as v1.920's (row ENSEMBLE4a) follows v1.919's, with the pointer
    # 12.7's checks bullet lacks (review iter-849 nit 1)
    spec = design.split("\n### 12.4 ", 1)[1].split("\n### ", 1)[0].rstrip("\n").split("\n")
    assert spec[-3].startswith("- v1.915 RouterBench panel rerun (row ENSEMBLE3b, the last part of row ENSEMBLE3, "
                               "review iter-849 nit 1, review iter-851 nit 1): the `evidence` workflow runs the "
                               "`## Panel bound` block's `evaluate` line and the script's two lines after the 12.36 "
                               "ones, its install line and its converter line left out (12.13, 12.34), and `Compare` "
                               "adds `panel.json` after `outage.json`, ")
    for phrase in ("where to v1.914 only the `ROUTERBENCH_PKL` rebuilds of v1.913 and v1.914 caught it, and no "
                   "workflow sets that variable.",
                   "The `evaluate` line runs as every block line but those two does, and prints the blocks beside "
                   "their tables in the log;",
                   "12.7's `Checks on the pinned file` bullet (v1.18) does not name those two rebuilds: they are "
                   "stated here, beside the clauses they check, since 12.7 is 7 bytes under its 13,500-byte hold "
                   "(v1.827)"):
        assert spec[-3].count(phrase) == 1, phrase
    assert spec[-4].startswith("- v1.914 RouterBench panel file (row ENSEMBLE3a, ")
    assert spec[-4].count("Its `evidence` workflow lines and Compare entry are v1.915's. ") == 1
    assert spec[-5].startswith("- v1.913 RouterBench panel bound (row ENSEMBLE2, ")
    assert spec[-5].count("From v1.914 `panel.json` holds the blocks' rows and from v1.915 the `evidence` workflow "
                          "reruns them (12.13). ") == 1
    assert "does not rerun" not in "\n".join(spec[-5:-2]) and "are row ENSEMBLE3b" not in "\n".join(spec[-5:-2])
    # 12.7 is held where v1.827 put it, and its checks bullet is unchanged
    twelve_seven = design.split("\n### 12.7 ", 1)[1].split("\n### ", 1)[0]
    assert "panel" not in twelve_seven.lower()
    # the RESULTS.md line after the blocks says the workflow reruns them
    notes = (ROOT / ROUTERBENCH_NOTES).read_text(encoding="utf-8")
    panel = notes.split(f"\n## {PANEL_HEADING}\n", 1)[1].split("\n## ", 1)[0]
    after = panel.split("```bash", 1)[0].rstrip("\n").split("\n")[-1]
    assert after.startswith("[panel.json](panel.json) holds the 8 rows these blocks print, and its `--table` line below "
                            "prints them byte for byte; the `evidence` workflow reruns these commands on GitHub and "
                            "fails if `panel.json` changes by a byte (`DESIGN.md` 12.13, v1.915). ")
    assert "does not rerun" not in panel


def test_the_changelog_holds_v1_915_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_915_and_the_status_line_leads_with_it until v1.916 (row DOC92)
    # named test_the_changelog_holds_v1_915_and_its_clause_comes_second_in_the_status_line until row T131 (at v1.1134,
    # review iter-944 nit 1)
    # v1.915 (row ENSEMBLE3b): the `evidence` workflow reruns RouterBench's panel bound (DESIGN 12.4, 12.13, 12.34)
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-246]
    assert last.startswith("- v1.915 (2026-12-12): CI, docs and tests (12.4, 12.13, 12.34, row ENSEMBLE3b, review "
                           "iter-849 nit 1, review iter-851 nit 1). ")
    for phrase in ("The `evidence` workflow runs the three lines of RouterBench's `## Panel bound` block after the "
                   "outage ones, the 12.34 rule leaving out their converter line, and `Compare` adds "
                   "evidence/routerbench/panel.json, 29 files;",
                   "RESULTS.md's line after the blocks and 12.4 say so, and for room 12.13's no-cache bullet drops "
                   "GitHub's caching reference, whose 7-day rule v1.251 states, and its sentence on when to weigh a "
                   "cache again.",  # restated in place at v1.916 (row DOC92, review iter-852 nit 1)
                   "No package module, results file or README changes."):
        assert last.count(phrase) == 1, phrase
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and sum(x.startswith("- v1.915 ") for x in changelog) == 1
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    # from v1.916 (row DOC92) v1.915's clause was the Status line's second, from v1.919 (row DOC91) its fifth and
    # last, and from v1.920 (row ENSEMBLE4a) it is off the line
    assert "; v1.915, " not in status and "(row ENSEMBLE3b)" not in status
    # v1.915's clause pushed v1.910's (row ENSEMBLE1a) off, v1.916's v1.911's (row DOC90), v1.917's v1.912's
    # (row ENSEMBLE1b), v1.918's v1.913's (row ENSEMBLE2), v1.919's v1.914's (row ENSEMBLE3a) and v1.920's v1.915's
    # (row ENSEMBLE3b); v1.921's pushed v1.916's (row DOC92) off; the line's last clause is the one the endswith
    # below names
    assert status.count("; v1.") == 4 and "; v1.910, " not in status and "(row ENSEMBLE1a)" not in status
    assert status.isascii() and status.endswith(" (row TASKTOK1); earlier versions are in CHANGELOG.md)")
    # 12.13's no-cache bullet: the decision, its reason and its checks stay; the caching reference left for room
    nocache = [line for line in DESIGN.read_text(encoding="utf-8").split("\n")
               if line.startswith("- No cache between runs (v1.251, row CI9): ")]
    assert len(nocache) == 1 and "the workflow keeps no cache, by choice" in nocache[0]
    assert "a cache hit would skip that check for as long as its entry lives." in nocache[0]
    assert "dependency-caching" not in nocache[0] and "weigh a cache again" not in nocache[0]
    # v1.251's line states the 7-day rule but not the reference's URL (review iter-852 nit 1)
    v1_251 = next(x for x in changelog if x.startswith("- v1.251 "))
    assert "over 7 days" in v1_251 and "dependency-caching" not in v1_251 and "https://" not in v1_251
    assert "which v1.251 holds" not in last


# opened "From v1.916" until v1.917 (row DOC93, review iter-853 nit 1): the repeat holds from v1.915, so the sentence
# says when it was stated
V1_916_SENTENCE = ("Stated at v1.916 (row DOC92, review iter-852 should-fix 1): the `evaluate` line repeats the run "
                   "`panel.py --matrix` makes in-process (its `run` calls `evaluate` at the same `BARS`, `SEEDS` and "
                   "`K`), and `Compare` checks the numbers through `panel.json` alone, so the line adds no numeric "
                   "check; what it adds is that the CLI's `--panel-oracle-k` path, its text output included, exits 0 on "
                   "the converted matrix, and the blocks in the log. In `evidence` run 48963165776, on c6761f7, the "
                   "three lines took 19.296 s (`evaluate`), 19.462 s (`--matrix`) and 0.086 s (`--table`) by their "
                   "`seconds:` lines")


def _panel_script():
    """evidence/routerbench/panel.py's module-level constants and its `run` function, read with `ast`, not imported."""
    tree = ast.parse((ROOT / "evidence" / "routerbench" / "panel.py").read_text(encoding="utf-8"))
    names = {"BARS", "SEEDS", "K", "COMMAND"}
    constants = {node.targets[0].id: ast.literal_eval(node.value) for node in tree.body
                 if isinstance(node, ast.Assign) and len(node.targets) == 1
                 and isinstance(node.targets[0], ast.Name) and node.targets[0].id in names}
    [run] = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "run"]
    return constants, run


def test_design_12_4_says_the_panel_evaluate_line_repeats_panel_py_with_its_seconds():
    # v1.916 (row DOC92, review iter-852 should-fix 1): the 12.4 v1.915 bullet ends with the sentence
    design = DESIGN.read_text(encoding="utf-8")
    spec = design.split("\n### 12.4 ", 1)[1].split("\n### ", 1)[0].rstrip("\n").split("\n")
    assert spec[-3].startswith("- v1.915 RouterBench panel rerun (row ENSEMBLE3b, ")
    assert spec[-3].endswith(" hold (v1.827). " + V1_916_SENTENCE) and design.count(V1_916_SENTENCE) == 1
    assert V1_916_SENTENCE.isascii() and "From v1.916 (row DOC92" not in design
    # the repeat holds: the workflow's `evaluate` line is panel.py's COMMAND, at the script's own bars, seeds and k
    constants, run = _panel_script()
    assert constants["COMMAND"] == PANEL_RUN[0] == (
        "model-routing evaluate --outcomes routerbench-matrix.jsonl --bar "
        + " ".join(str(bar) for bar in constants["BARS"])
        + f" --seeds {constants['SEEDS']} --panel-oracle-k {constants['K']}")
    calls = [node for node in ast.walk(run) if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "evaluate"]
    assert len(calls) == 1 and [k.arg for k in calls[0].keywords] == ["bars", "seeds", "panel_oracle_k"]
    # from v1.917 (row DOC93, review iter-853 nit 3) the values too: the call passes run's own arguments
    assert [ast.unparse(a) for a in calls[0].args] == ["outcomes"]
    assert [ast.unparse(k.value) for k in calls[0].keywords] == ["list(bars)", "range(seeds)", "k"]
    assert [a.arg for a in run.args.args] == ["outcomes", "bars", "seeds", "k"]
    assert [ast.unparse(d) for d in run.args.defaults] == ["BARS", "SEEDS", "K"]
    steps = run_commands(workflow_text())
    assert [steps.count(line) for line in PANEL_RUN] == [1, 1, 1]
    # the `evaluate` line writes no file, so `Compare` reads nothing of it: only `panel.json` carries the numbers
    assert ">" not in PANEL_RUN[0] and "--json" not in PANEL_RUN[0] and out_paths([PANEL_RUN[0]]) == []
    assert out_paths(PANEL_RUN) == [PANEL_FILE]


def test_the_changelog_holds_v1_916_and_its_clause_left_the_status_line():
    # named ..._comes_second_in_the_status_line until v1.921 (row ENSEMBLE4b), whose clause pushed this one off
    # named test_the_changelog_ends_with_v1_916_and_the_status_line_leads_with_it until v1.917 (row DOC93)
    # v1.916 (row DOC92, review iter-852 should-fix 1 and nits 1 and 2): DESIGN 12.4 and v1.915's line (15)
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-245]
    assert last.startswith("- v1.916 (2026-12-12): docs and tests (12.4, 15, row DOC92, review iter-852 should-fix 1 "
                           "and nits 1 and 2). ")
    for phrase in ("DESIGN 12.4's v1.915 bullet says the `evidence` workflow's panel `evaluate` line repeats the call "
                   "`panel.py --matrix` makes,",
                   "with the three panel lines' seconds in run 48963165776,",
                   "v1.915's line, restated in place, says v1.251 states GitHub's 7-day cache rule, where it said "
                   "v1.251 holds the caching reference.",
                   "No package module, workflow, results file or README changes."):
        assert last.count(phrase) == 1, phrase
    assert last.endswith(" No package module, workflow, results file or README changes.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and sum(x.startswith("- v1.916 ") for x in changelog) == 1
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    # from v1.917 (row DOC93) v1.916's clause was the Status line's second, from v1.920 (row ENSEMBLE4a) its fifth
    # and last, and from v1.921 (row ENSEMBLE4b) it is off the line
    assert "; v1.916, " not in status and "(row DOC92)" not in status
    # v1.916's clause pushed v1.911's (row DOC90) off, and v1.921's v1.916's; the line's last clause is the one the
    # endswith below names
    assert status.count("; v1.") == 4 and "; v1.911, " not in status and "(row DOC90)" not in status
    assert status.isascii() and status.endswith(" (row TASKTOK1); earlier versions are in CHANGELOG.md)")


def test_the_changelog_holds_v1_917_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_917_and_the_status_line_leads_with_it until v1.918 (row DOC94)
    # named test_the_changelog_holds_v1_917_and_its_clause_comes_second_in_the_status_line until row T131 (at v1.1134,
    # review iter-944 nit 1)
    # v1.917 (row DOC93, review iter-853 should-fix 1 and nits 1 and 3): CHANGELOG.md's header (15) and DESIGN 12.4
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-244]
    assert last.startswith("- v1.917 (2026-12-12): docs and tests (12.4, 15, row DOC93, review iter-853 should-fix 1 "
                           "and nits 1 and 3). ")
    for phrase in ("The header says a past line is restated in place only to correct a false statement, and the new "
                   "line that does so names its version, what it said and what it says now, as v1.916 does for "
                   "v1.915's line,",
                   "DESIGN 12.4's v1.916 sentence opens `Stated at v1.916`, where it opened `From v1.916`, since the "
                   "repeat it states holds from v1.915."):
        assert last.count(phrase) == 1, phrase
    assert last.endswith(" No package module, workflow, results file or README changes.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and sum(x.startswith("- v1.917 ") for x in changelog) == 1
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    # from v1.918 (row DOC94) v1.917's clause was the Status line's second, from v1.919 (row DOC91) its third, from
    # v1.921 (row ENSEMBLE4b) its fifth and last, and from v1.922 (row ENSEMBLE4c) it is off the line
    assert "; v1.917, " not in status and "(row DOC93)" not in status
    # v1.917's clause pushed v1.912's (row ENSEMBLE1b) off, v1.918's v1.913's (row ENSEMBLE2) and v1.919's v1.914's
    # (row ENSEMBLE3a); the line's last clause is the one the endswith below names
    assert status.count("; v1.") == 4 and "; v1.912, " not in status and "(row ENSEMBLE1b)" not in status
    assert status.isascii() and status.endswith(" (row TASKTOK1); earlier versions are in CHANGELOG.md)")


def test_the_changelog_holds_v1_918_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_918_and_the_status_line_leads_with_it until v1.919 (row DOC91)
    # named test_the_changelog_holds_v1_918_and_its_clause_comes_second_in_the_status_line until row T131 (at v1.1134,
    # review iter-944 nit 1)
    # v1.918 (row DOC94, review iter-854 should-fix 1 to 3 and nit 1): CHANGELOG.md's header (15), restated in place
    # by its own rule: the line gives the sentence's old and new wording and why
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-243]
    assert last.startswith("- v1.918 (2026-12-12): docs and tests (15, row DOC94, review iter-854 should-fix 1 to 3 "
                           "and nit 1). ")
    for phrase in ("The header's restatement sentence opens `From v1.917 a past line of this file` and says `names "
                   "that line's version`, where it opened `A past line` and said `names its version`,",
                   "since of the 108 past lines rewritten in place through v1.917, five (v1.717's, v1.727's, "
                   "v1.773's, v1.837's and v1.915's) had reached GitHub first.",
                   "Its check reads the phrase `vX.Y's line, restated in place, ` alone, and each match's old wording "
                   "up to the line's next match."):
        assert last.count(phrase) == 1, phrase
    # the new wording it names is the header's, and the old wording is gone from the header
    header = CHANGELOG.read_text(encoding="utf-8").split("\n")[2]
    assert "From v1.917 a past line of this file is restated in place " in header
    assert "names that line's version, " in header and "names its version" not in header
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and sum(x.startswith("- v1.918 ") for x in changelog) == 1
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    # from v1.919 (row DOC91) v1.918's clause was the Status line's second, from v1.922 (row ENSEMBLE4c) its fifth and
    # last, and from v1.923 (row DEL1ia) it is off the line
    assert "; v1.918, " not in status and "(row DOC94)" not in status
    # v1.918's clause pushed v1.913's (row ENSEMBLE2) off and v1.919's v1.914's (row ENSEMBLE3a); the line's last
    # clause is the one the endswith below names
    assert status.count("; v1.") == 4 and "; v1.913, " not in status and "(row ENSEMBLE2)" not in status
    assert status.isascii() and status.endswith(" (row TASKTOK1); earlier versions are in CHANGELOG.md)")


# --- v1.921 (row ENSEMBLE4b): the LLMRouterBench panel block in `Regenerate` ------------------------------------------


def test_the_workflow_reruns_the_llmrouterbench_panel_block_after_routerbench_s():
    # v1.921 (row ENSEMBLE4b, DESIGN 12.4 v1.920 bullet, 12.13 panel bullet, 12.34): the `## Panel bound` block of
    # LLMRouterBench's RESULTS.md, its three lines directly after RouterBench's and before the slices, its converter line
    # the `### LLMRouterBench` one, which the 12.34 rule leaves out, so its `evaluate` line and the script's two read
    # the matrix that line wrote, and its file after RouterBench's panel file in Compare; the README sentence does not
    # count it
    assert llmrouterbench_panel_commands() == LLMROUTERBENCH_PANEL_LINES and LLMROUTERBENCH_PANEL_LINES[0] == REPEATED
    assert out_paths(LLMROUTERBENCH_PANEL_LINES) == [LLMROUTERBENCH_PANEL_FILE]
    committed = json.loads((ROOT / LLMROUTERBENCH_PANEL_FILE).read_text(encoding="utf-8"))
    assert committed["source"]["regenerate"] == [LLMROUTERBENCH_PANEL_LINES[0], LLMROUTERBENCH_PANEL_LINES[2]]
    assert committed["source"]["command"] == LLMROUTERBENCH_PANEL_LINES[1]
    text = workflow_text()
    run = run_commands(text)
    at = run.index(LLMROUTERBENCH_PANEL_RUN[0])
    assert run[at:at + 3] == LLMROUTERBENCH_PANEL_RUN and run[at - 3:at] == PANEL_RUN and run[at + 3] == SLICES_LINES[0]
    assert all(run.count(line) == 1 for line in LLMROUTERBENCH_PANEL_LINES)
    # the matrix is written once, by the `### LLMRouterBench` block's first line, and only read after it
    assert run.index(REPEATED) < at
    assert [line for line in run if "llmrouterbench-matrix.jsonl" in line and "--matrix llmrouterbench" not in line
            and "--outcomes llmrouterbench" not in line] == [REPEATED]
    compare = text.split("      - name: Compare\n", 1)[1].split("\n", 1)[0]
    assert (" evidence/routerbench/panel.json evidence/llmrouterbench/panel.json "
            "evidence/autobench-2026/slices-difficulty.json ") in compare and compare.count(" evidence/") == 30
    paths = out_paths(regenerate_commands(readme()))
    assert paths.index(LLMROUTERBENCH_PANEL_FILE) == paths.index(PANEL_FILE) + 1 and len(paths) == 30
    assert LLMROUTERBENCH_PANEL_FILE not in out_paths(readme_commands(readme()))
    assert len(out_paths(readme_commands(readme()))) == 15
    ci_text = CI.read_text(encoding="utf-8")
    assert problems(MUTANTS["an LLMRouterBench panel line dropped"](text), readme(), ci_text) == [ORDER_PROBLEM]
    assert problems(MUTANTS["the compare step without the LLMRouterBench panel file"](text), readme(), ci_text) == [
        "Compare is not the diff of the committed results"]
    # the `evaluate` line is a block line too: dropping it alone fails the order check
    no_evaluate = with_lines(text, lambda ls: [line for line in ls
                                               if line.strip() != TIMED + LLMROUTERBENCH_PANEL_LINES[1]])
    assert no_evaluate != text and problems(no_evaluate, readme(), ci_text) == [ORDER_PROBLEM]
    # the top comment names the section last, on lines under 100 columns
    head = text.split("\n\non:\n", 1)[0]
    comment = " ".join(line[2:] for line in head.split("\n") if line.startswith("# "))
    assert ("Panel bound sections of evidence/routerbench/RESULTS.md and the Panel bound section of "
            "evidence/llmrouterbench/RESULTS.md, which download") in comment
    assert all(len(line) < 100 for line in head.split("\n"))
    # DESIGN 12.13: one bullet for both 12.4 blocks, directly after the outage one, and the heading names it last
    design = DESIGN.read_text(encoding="utf-8")
    section = design.split("\n### 12.13 ", 1)[1].split("\n### ", 1)[0].split("\n")
    [panel] = [n for n, line in enumerate(section) if line.startswith("- Panel bounds are rerun (")]
    assert section[panel - 1].startswith("- RouterBench outage is rerun (v1.868, ")
    assert section[panel].startswith("- Panel bounds are rerun (RouterBench v1.915, row ENSEMBLE3b; LLMRouterBench "
                                     "v1.921, row ENSEMBLE4b): ")
    assert section[0].endswith("; RouterBench panel bound v1.915; LLMRouterBench panel bound v1.921)")
    # DESIGN 12.4: v1.920's bullet, amended in place, says the workflow runs the lines
    spec = design.split("\n### 12.4 ", 1)[1].split("\n### ", 1)[0].rstrip("\n").split("\n")
    assert spec[-1].startswith("- v1.920 LLMRouterBench panel file (row ENSEMBLE4a, ")
    assert spec[-1].count("From v1.921 (row ENSEMBLE4b) the `evidence` workflow runs the section's `evaluate` line "
                          "and the script's two after RouterBench's and `Compare` checks `panel.json` (12.13). ") == 1
    assert "Compare entry are row ENSEMBLE4b" not in spec[-1]
    # the RESULTS.md line after the blocks says the workflow reruns them
    notes = (ROOT / LLMROUTERBENCH_NOTES).read_text(encoding="utf-8")
    section_md = notes.split(f"\n## {PANEL_HEADING}\n", 1)[1].split("\n## ", 1)[0]
    after = section_md.split("```bash", 1)[0].rstrip("\n").split("\n")[-1]
    assert after.startswith("[panel.json](panel.json) holds the 16 rows these blocks print, and its `--table` line "
                            "below prints them byte for byte; the `evidence` workflow reruns these commands on GitHub "
                            "and fails if `panel.json` changes by a byte (`DESIGN.md` 12.13, v1.921). ")
    assert "does not rerun" not in section_md


def test_the_changelog_holds_v1_921_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_921_and_the_status_line_leads_with_it until v1.922 (row ENSEMBLE4c)
    # named test_the_changelog_holds_v1_921_and_its_clause_comes_second_in_the_status_line until row T131 (at v1.1134,
    # review iter-944 nit 1)
    # v1.921 (row ENSEMBLE4b): the `evidence` workflow reruns LLMRouterBench's panel bound (DESIGN 12.4, 12.13, 12.34)
    changelog = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    last = changelog[-240]
    assert last.startswith("- v1.921 (2026-12-12): CI, docs and tests (12.4, 12.13, 12.34, row ENSEMBLE4b). ")
    for phrase in ("The `evidence` workflow runs the three lines of LLMRouterBench's `## Panel bound` block after "
                   "RouterBench's, the 12.34 rule leaving out their converter line, and `Compare` adds "
                   "evidence/llmrouterbench/panel.json, 30 files;",
                   "RESULTS.md's line after the blocks and 12.4 say so, and for room 12.13 drops four reasons its "
                   "contract does not need and its sentence that the suite does not check the run.",
                   "No package module, results file or README changes."):
        assert last.count(phrase) == 1, phrase
    assert last.endswith(" No package module, results file or README changes.")
    assert last.isascii() and len(last.encode("utf-8")) <= 600 and sum(x.startswith("- v1.921 ") for x in changelog) == 1
    status = next(x for x in DESIGN.read_text(encoding="utf-8").split("\n") if x.startswith("Status: "))
    # from v1.922 (row ENSEMBLE4c) v1.921's clause was the Status line's second, from v1.925 (row DEL1ib), which
    # pushed v1.920's off, the fifth and last, and v1.926's (row DEL1ic1) pushed it off
    assert "; v1.921, " not in status and "(row ENSEMBLE4b)" not in status
    assert status.endswith(" (row TASKTOK1); earlier versions are in CHANGELOG.md)")
    # v1.921's clause pushed v1.916's (row DOC92) off and v1.922's v1.917's (row DOC93); the line's last clause is
    # the one the endswith below names
    assert status.count("; v1.") == 4 and "; v1.916, " not in status and "(row DOC92)" not in status
    assert "; v1.917, " not in status and "(row DOC93)" not in status
    assert status.isascii() and status.endswith(" (row TASKTOK1); earlier versions are in CHANGELOG.md)")
