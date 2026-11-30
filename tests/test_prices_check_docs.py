"""DESIGN 5.2 v1.731 (row PRICE1d): README `## Running it in production` ends with one sentence on
`model-routing prices --check` (10 v1.730) and its transcript on the packaged prices, right after the paragraph on
following delegation advice (v1.690). Each claim of the sentence is checked on the command line beside the words that
state it, with tests/test_prices_check.py's fiction files: `old.json` dates v/a by its file's `as_of`, 2026-10-01,
91 days before 2026-12-31; v/b states its own `price_as_of`, 2026-11-25, 36 days before; v/c states no date; and
`current.json` lowers v/b's price, so t1's `cost_effective` primary moves from v/a to v/b.
"""

import re
from datetime import date
from pathlib import Path

from test_prices_check import DAY, files, routes, run  # noqa: F401  (files is a fixture)
from test_readme_production import PRODUCTION, PRODUCTION_CAP, cap_problems, paragraphs, size
from test_prices_check import current_registry, write
from test_readme_trim import (ADDED_V1_731, FOLLOW_LEAD, PRICES_BLOCK_V1_731, PRICES_BYTES_V1_731,
                              PRICES_COMMAND_V1_731, PRICES_LEAD_V1_731, SECTION_V1_727, ends_with_the_prices_check,
                              subsection, without_later)

from model_routing import DATA_DIR, Registry

ROOT = Path(__file__).resolve().parents[1]
BLOCK = re.compile(r"```text\n(\$ model-routing [^\n]*\n.*?)```", re.S)
# review iter-598 should-fix 1 and 2: the sentence names `--registry PATH`, so a job checks its own file, and says
# from which day the packaged prices are listed, so it makes no claim the clock ends
SENTENCE = (
    "A scheduled job can check the prices themselves: `model-routing prices --check --registry PATH` lists, at "
    "`--today DAY` or the clock, each row of that `models.json`, the packaged one by default, whose `price_as_of`, "
    "else the file's `as_of`, is more than `--max-age-days` (default 90) days old, or that has no date, and with "
    "`--current FILE` each task whose `select` primary differs at that file's prices, exiting 3 when it lists any and "
    "0 otherwise; at the default age the packaged prices, read on 2026-10-29, are listed from 2027-01-28 (`DESIGN.md` "
    "4.1 and 10):")
TRANSCRIPT = (PRICES_COMMAND_V1_731 + "\n"
              "registry: the packaged models.json\n"
              "today:    2026-11-29\n"
              "max_age:  90 days\n"
              "\n"
              "no stale or undated price\n")
SECTION_V1_731, WITHOUT_LATER_V1_731 = 26_579, 18_281


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


# --- the sentence and its place ------------------------------------------------------------------

def test_the_sentence_is_in_the_section_once_at_its_bytes():
    text = read("README.md")
    found = paragraphs(text, PRODUCTION)
    assert text.count(SENTENCE) == 1 and found.count(SENTENCE) == 1 and SENTENCE.startswith(PRICES_LEAD_V1_731)
    assert len(SENTENCE.encode("utf-8")) == PRICES_BYTES_V1_731 == 562
    assert SENTENCE.isascii() and "\u2014" not in SENTENCE and "\u2013" not in SENTENCE and "v1." not in SENTENCE
    # one sentence: no full stop before its closing colon
    assert SENTENCE.endswith(":") and ". " not in SENTENCE and SENTENCE.count(";") == 1


def test_the_transcript_follows_it_and_ends_the_section():
    text = read("README.md")
    found = paragraphs(text, PRODUCTION)
    assert ends_with_the_prices_check(found)
    at = found.index(SENTENCE)
    assert found[at - 1].startswith(FOLLOW_LEAD)
    block = "```text\n" + TRANSCRIPT + "```"
    assert "\n\n".join(found[at + 1:]) == block and len(block.encode("utf-8")) == PRICES_BLOCK_V1_731 == 162
    assert text.count("\n\n" + SENTENCE + "\n\n" + block + "\n\n## Route each step of a workflow\n") == 1
    # the README's thirteenth of fifteen transcripts, before the two of the workflow section
    every = BLOCK.findall(text)
    assert len(every) == 15 and every[12] == TRANSCRIPT and every.count(TRANSCRIPT) == 1


def test_the_transcript_is_a_fresh_run_that_exits_0_whatever_the_clock_says():
    argv = PRICES_COMMAND_V1_731.split()[2:]
    want = TRANSCRIPT.split("\n", 1)[1]
    # DESIGN 12.5 v1.5: every README transcript exits 0; `--today` holds the day, so no clock moves its bytes
    for clock in (None, date(2026, 11, 29), date(2027, 1, 28), date(2030, 1, 1)):
        assert run(argv, today=clock) == (0, want, "")
    # the same command on a day 91 days after the packaged date would list every model and exit 3
    code, out, _ = run(["prices", "--check", "--today", "2027-01-28"])
    assert code == 3 and "no stale or undated price" not in out


def test_the_section_takes_the_two_and_stays_under_its_cap():
    text = read("README.md")
    block = "```text\n" + TRANSCRIPT + "```"
    before = text.replace("\n\n" + SENTENCE + "\n\n" + block, "", 1)
    assert before != text
    assert size(text, PRODUCTION) - size(before, PRODUCTION) == ADDED_V1_731 == 562 + 2 + 162 + 2 == 728
    assert size(before, PRODUCTION) == SECTION_V1_727 == 25_851
    assert size(text, PRODUCTION) == SECTION_V1_731 == SECTION_V1_727 + ADDED_V1_731 <= PRODUCTION_CAP == 30_000
    assert PRODUCTION_CAP - SECTION_V1_731 == 3_421 and cap_problems(text, PRODUCTION_CAP, PRODUCTION) == []
    # review iter-598 nit 3: the section less LATER, which 5.2 v1.731 states, by `without_later`
    assert size(without_later(text), PRODUCTION) == WITHOUT_LATER_V1_731 == size(without_later(before), PRODUCTION) + ADDED_V1_731


# --- each claim on the command line --------------------------------------------------------------

def test_it_reads_the_registry_option_else_the_packaged_file(files):
    # "`model-routing prices --check --registry PATH` lists ... each row of that `models.json`, the packaged one by
    # default" (review iter-598 should-fix 1)
    code, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY])
    assert out.startswith(f"registry: {files['old']}\n") and code == 3 and "v/a " in out
    packaged = str(DATA_DIR / "models.json")
    code, out, _ = run(["prices", "--check", "--today", "2026-11-29"])
    named = run(["prices", "--check", "--registry", packaged, "--today", "2026-11-29"])
    assert out.startswith("registry: the packaged models.json\n") and code == 0
    assert named == (0, out.replace("the packaged models.json", packaged, 1), "")


def test_it_reads_the_day_from_today_or_the_clock(files):
    # "lists, at `--today DAY` or the clock"
    code, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY], today=date(2026, 1, 1))
    assert "today:    2026-12-31\n" in out and code == 3
    code, out, _ = run(["prices", "--check", "--registry", files["old"]], today=date(2026, 10, 2))
    assert "today:    2026-10-02\n" in out


def test_a_row_takes_its_own_date_else_the_files_and_more_than_the_age_is_stale(files):
    # "each `models.json` row whose `price_as_of`, else the file's `as_of`, is more than `--max-age-days`
    # (default 90) days old, or that has no date"
    code, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY])
    assert code == 3 and "max_age:  90 days\n" in out
    rows = out.split("\n\n", 1)[1].splitlines()
    assert rows[2:] == ["v/a    2026-10-01   91        stale", "v/c    -            -         undated"]
    # v/b's own date, 36 days old, is listed only once the age is under 36
    _, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY, "--max-age-days", "35"])
    assert "v/b    2026-11-25   36        stale" in out
    _, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY, "--max-age-days", "36"])
    assert "v/b" not in out
    # more than the age, not as old as it: v/a at 91 days is not stale at an age of 91
    _, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY, "--max-age-days", "91"])
    assert "v/a" not in out and "v/c" in out


def test_with_current_it_lists_each_task_whose_primary_differs(files):
    # "and with `--current FILE` each task whose `select` primary differs at that file's prices"
    code, out, _ = run(["prices", "--check", "--registry", files["old"], "--today", DAY] + routes(files))
    table = out.rsplit("\n\n", 1)[1].splitlines()
    assert code == 3 and table[0].split() == ["task", "primary", "current_primary"]
    assert [line.split() for line in table[2:]] == [["t1", "v/a", "v/b"]]


def test_it_exits_3_when_it_lists_any_and_0_otherwise(files):
    # "exiting 3 when it lists any and 0 otherwise"
    assert run(["prices", "--check", "--registry", files["old"], "--today", DAY])[0] == 3
    assert run(["prices", "--check", "--registry", files["current"], "--today", DAY])[0] == 0
    same = routes(files, current=files["current"])
    assert run(["prices", "--check", "--registry", files["current"], "--today", DAY] + same)[0] == 0
    # review iter-598 nit 2: a listed task alone exits 3, on a fresh, fully dated registry (as row T49's test)
    fresh = write(files["dir"] / "fresh.json", current_registry(b_in=2.0, b_out=8.0))
    code, out, _ = run(["prices", "--check", "--registry", fresh, "--today", DAY] + routes(files))
    assert code == 3 and "no stale or undated price\n" in out and out.endswith("t1    v/a      v/b\n")


def test_the_packaged_prices_were_read_on_2026_10_29():
    # "as for the packaged prices, read on 2026-10-29": every packaged model takes the file's `as_of`
    registry = Registry.load(DATA_DIR / "models.json")
    assert {m.price_as_of for m in registry.models} == {"2026-10-29"}
    assert '"as_of": "2026-10-29"' in (DATA_DIR / "models.json").read_text(encoding="utf-8")
    assert "price_as_of" not in (DATA_DIR / "models.json").read_text(encoding="utf-8")
    # "at the default age the packaged prices ... are listed from 2027-01-28" (review iter-598 should-fix 2): their
    # 90th day lists none, their 91st every packaged model, variants included
    assert run(["prices", "--check", "--today", "2027-01-27"])[0] == 0
    code, out, _ = run(["prices", "--check", "--today", "2027-01-28"])
    rows = out.split("\n\n", 1)[1].splitlines()[2:]
    assert code == 3 and [row.split()[0] for row in rows] == [m.id for m in registry.models]
    assert all(row.split()[1:] == ["2026-10-29", "91", "stale"] for row in rows)


def test_the_pointer_names_the_subsections_that_state_it():
    # "(`DESIGN.md` 4.1 and 10)"
    design = read("DESIGN.md")
    four1 = subsection(design, "### 4.1 ")
    ten = design[design.index("\n## 10. "):design.index("\n## 11. ")]
    assert four1.count("\n- v1.716 price dates (row PRICE1a): ") == 1
    assert ten.count("\n- v1.730 `prices --check [--registry PATH] [--max-age-days N] [--today DAY] [--current PATH ") == 1


# --- the spec ------------------------------------------------------------------------------------

def test_design_states_v1_731_in_5_2_and_10_and_the_changelog_the_version():
    design = read("DESIGN.md")
    five2 = subsection(design, "### 5.2 ")
    lines = five2.splitlines()
    [mine] = [line for line in lines if line.startswith("- v1.731 README price check (row PRICE1d, ")]
    assert lines[lines.index(mine) - 1].startswith("- v1.728 README workflow section's room (row DOC55a, ")
    for kept in ("`## Running it in production` ends with one sentence on `model-routing prices --check` and its "
                 "transcript, right after the paragraph on following delegation advice (v1.690)",
                 "`model-routing prices --check --today 2026-11-29` on the packaged registry, which lists no model, 31 "
                 "days being under 90, and exits 0, as 12.5 v1.5 requires of every README transcript",
                 "the packaged one without `--registry`, so a job names its own file (review iter-598 should-fix 1)",
                 "are listed from 2027-01-28, their 91st day, so no clause says they pass for good (review iter-598 "
                 "should-fix 2)",
                 "so the README holds fifteen, the new one thirteenth",
                 "The sentence is 562 bytes and the transcript 162, so with their blank lines they add 728 bytes "
                 "(tests/test_readme_trim.py `ADDED_V1_731`) and the section is 26,579 bytes by the 12.8 measure, "
                 "3,421 under v1.629's 30,000-byte cap, which stays",
                 "the section less `LATER` is 18,281 by `without_later`",
                 "so the two are no `LATER` entry, as v1.725's were not",
                 "(review iter-597 nit 1)",
                 "No package module, evidence file or other README transcript changes."):
        assert mine.count(kept) == 1, kept
    assert len(mine.encode("utf-8")) <= 6_000 and mine.isascii()
    ten = design[design.index("\n## 10. "):design.index("\n## 11. ")].splitlines()
    [tests] = [line for line in ten if line.startswith("  - Tests (tests/test_prices_check.py): ")]
    assert tests.count("; and, stated at v1.731 (row T49, review iter-597 nit 1), a route change alone exiting 3 at a "
                       "fresh, fully dated registry with `no stale or undated price` and the task's row, a task no model "
                       "clears at the registry listed as `none` and then the model the current file adds, and a "
                       "`--stats` or `--priors` file of bad JSON exiting 2 with nothing on stdout.") == 1
    [later] = [line for line in ten if line.startswith("  - Not in this version: `--json`; ")]
    assert later.count("README's sentence and transcript, which v1.731 adds (5.2, row PRICE1d); ") == 1
    for line in (tests, later):
        assert len(line.encode("utf-8")) <= 6_000 and line.isascii()
    changelog = read("CHANGELOG.md").rstrip("\n").splitlines()
    # v1.732 (row CHAIN2) adds the next line and leads the Status line; tests/test_call_workflow.py pins both
    [entry] = [line for line in changelog
               if line.startswith("- v1.731 (2026-11-29): docs and tests (5.2, 10, row PRICE1d, review iter-597 nit 1). ")]
    assert entry.count("728 bytes with their blank lines, so the section is 26,579 bytes, 3,421 under its "
                               "30,000-byte cap") == 1
    assert len(entry.encode("utf-8")) <= 600 and entry.isascii()
    status = design.splitlines()[2]
    assert ("; v1.731, docs and tests: `## Running it in production` ends "
            "with a sentence on `prices --check` and its transcript on the packaged prices, so the "
            "section is 26,579 of its 30,000 bytes (row PRICE1d); v1.730, ") in status
    assert "(row CHAIN1i)" not in status and status.endswith("; earlier versions are in CHANGELOG.md)")
    # review iter-598 nit 4: five clauses, v1.731 to v1.727, so v1.726's left; from v1.732 (row CHAIN2) v1.732
    # to v1.728, so v1.727's left too
    clauses = re.findall(r"(?:\(|; )(v1\.\d+), ", status)
    assert clauses == ["v1.732", "v1.731", "v1.730", "v1.729", "v1.728"]
