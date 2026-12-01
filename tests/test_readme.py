"""The README matches the repo: every transcript matches a fresh run line for line
(DESIGN 12.5, v1.5; its exit code shown by `$ echo $?`, v1.751), and its claims about the package hold
(DESIGN 3, v1.13)."""

import argparse
import re
from pathlib import Path

import pytest

from model_routing import main

README = Path(__file__).resolve().parent.parent / "README.md"
BLOCK = re.compile(r"```text\n(\$ model-routing [^\n]*\n.*?)```", re.S)


def transcripts():
    if not README.exists():
        pytest.skip("README.md is not next to the tests")
    return BLOCK.findall(README.read_text(encoding="utf-8"))


def test_readme_shows_the_demo_report_and_evaluate_transcripts():
    commands = [block.split("\n", 1)[0].split()[2] for block in transcripts()]
    assert {"demo", "report", "evaluate"} <= set(commands)
    assert commands.index("demo") < commands.index("report")
    assert commands.index("demo") < commands.index("evaluate")


ECHO = "$ echo $?"  # DESIGN 12.5 v1.751: the line before the exit code a block shows


def block_parts(block):
    """DESIGN 12.5 v1.751: a block's argv after ``model-routing``, the exit code it shows after `$ echo $?`
    (None without the two lines) and its output lines; a misplaced `$ echo $?` or a code that is not ASCII
    digits is a ``ValueError`` naming the command."""
    lines = block.rstrip("\n").split("\n")
    argv = lines[0].split()[2:]
    if ECHO not in lines[1:]:
        return argv, None, lines[1:]
    if lines.index(ECHO, 1) != len(lines) - 2 or not re.fullmatch(r"[0-9]+", lines[-1]):
        raise ValueError(f"{lines[0]}: `{ECHO}` must be the block's second last line, an exit code in digits after it")
    return argv, int(lines[-1]), lines[1:-2]


def block_problems(block, run):
    """DESIGN 12.5 v1.751: ``run(argv) -> (code, stdout, stderr)`` on the block's command; without `$ echo $?`
    the code must be 0 and stdout alone the output (v1.5), with it the code shown and stdout followed by
    stderr. Empty output, or only newlines, is no lines."""
    argv, shown, want = block_parts(block)
    code, out, err = run(argv)
    text = (out if shown is None else out + err).rstrip("\n")
    got = text.split("\n") if text else []
    problems = []
    if code != (0 if shown is None else shown):
        problems.append(f"exit code {code}, not {0 if shown is None else shown}")
    if got != want:
        problems.append(f"output {got!r}, not {want!r}")
    return problems


def runner(capsys):
    """``main`` in this process, its exit code (an argparse ``SystemExit`` too) and what it printed."""
    def run(argv):
        try:
            code = main(argv)
        except SystemExit as exc:
            code = exc.code
        captured = capsys.readouterr()
        return code, captured.out, captured.err
    return run


def test_readme_transcripts_match_a_fresh_run(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    capsys.readouterr()
    run = runner(capsys)
    for block in transcripts():
        assert block_problems(block, run) == [], block.split("\n", 1)[0]



# DESIGN 12.5 v1.751 (row DOC59a): a transcript may end with `$ echo $?` and the exit code the command must give;
# its lines are then stdout followed by stderr, and a block without the two lines keeps v1.5's rule.

REFUSAL = "$ model-routing select no_such_task\nerror: unknown task: 'no_such_task'\n$ echo $?\n2\n"


def fake(code, out="", err=""):
    """A stated runner: every command gives ``code``, ``out`` on stdout and ``err`` on stderr."""
    return lambda argv: (code, out, err)


def test_block_parts_reads_the_command_the_code_and_the_lines():
    assert block_parts("$ model-routing plan --bar 0.8\na\nb\n") == (["plan", "--bar", "0.8"], None, ["a", "b"])
    assert block_parts(REFUSAL) == (["select", "no_such_task"], 2, ["error: unknown task: 'no_such_task'"])
    assert block_parts("$ model-routing x\n$ echo $?\n3\n") == (["x"], 3, [])
    assert block_parts("$ model-routing x\n") == (["x"], None, [])


@pytest.mark.parametrize("block", [
    "$ model-routing x\n$ echo $?\na\n3\n",          # not the second last line
    "$ model-routing x\na\n$ echo $?\n",              # no code after it
    "$ model-routing x\na\n$ echo $?\nthree\n",
    "$ model-routing x\na\n$ echo $?\n-1\n",
    "$ model-routing x\na\n$ echo $?\n3 \n",
    "$ model-routing x\na\n$ echo $?\n\u0663\n",      # a digit int() reads that is not ASCII
    "$ model-routing x\n$ echo $?\n3\n$ echo $?\n3\n",
])
def test_a_misplaced_or_malformed_echo_line_is_refused_naming_the_command(block):
    with pytest.raises(ValueError, match=r"^\$ model-routing x: "):
        block_parts(block)


def test_a_block_without_the_echo_line_needs_exit_0_and_stdout_alone():
    block = "$ model-routing x\na\nb\n"
    assert block_problems(block, fake(0, "a\nb\n", "warning\n")) == []
    assert block_problems(block, fake(3, "a\nb\n")) == ["exit code 3, not 0"]
    [problem] = block_problems(block, fake(0, "a\n", "b\n"))
    assert problem.startswith("output ")
    [problem] = block_problems(block, fake(0, "a\nb\nc\n"))
    assert problem.startswith("output ")


def test_a_block_with_the_echo_line_needs_its_code_and_stdout_then_stderr():
    block = "$ model-routing x\nout\nerror: y\n$ echo $?\n3\n"
    assert block_problems(block, fake(3, "out\n", "error: y\n")) == []
    assert block_problems(block, fake(0, "out\n", "error: y\n")) == ["exit code 0, not 3"]
    for out, err in (("error: y\n", "out\n"), ("", "error: y\n"), ("out\n", "")):
        [problem] = block_problems(block, fake(3, out, err))
        assert problem.startswith("output "), (out, err)
    exit_code, output = block_problems(block, fake(2))
    assert exit_code == "exit code 2, not 3" and output.startswith("output ")


def test_empty_output_is_no_lines():
    assert block_problems("$ model-routing x\n", fake(0, "", "noise\n")) == []
    assert block_problems("$ model-routing x\n", fake(0, "\n\n")) == []
    assert block_problems("$ model-routing x\n$ echo $?\n3\n", fake(3)) == []
    [problem] = block_problems("$ model-routing x\n$ echo $?\n3\n", fake(3, "", "e\n"))
    assert problem.startswith("output ")


def test_a_real_refusal_passes_with_its_code_and_fails_with_another(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    run = runner(capsys)
    assert block_problems(REFUSAL, run) == []
    assert block_problems(REFUSAL.replace("\n2\n", "\n3\n"), run) == ["exit code 2, not 3"]
    exit_code, output = block_problems(REFUSAL.replace("\n$ echo $?\n2\n", "\n"), run)
    assert exit_code == "exit code 2, not 0" and output.startswith("output ")


def test_design_and_changelog_state_v1_751():
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    section = design.split("\n### 12.5 Exports and test status\n", 1)[1].split("\n### ", 1)[0]
    [bullet] = [line for line in section.splitlines() if line.startswith("- v1.751 (row DOC59a, ")]
    for words in ("`$ echo $?`", "stdout followed by its stderr", "exit code 0 and stdout alone", "ASCII digits",
                  "`block_parts` and `block_problems`", "`model-routing select no_such_task` (exit 2", "row DOC59b"):
        assert words in bullet, words
    assert int(re.match(r"Status: v1\.(\d+), ", design.splitlines()[2])[1]) >= 751
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    [line] = [line for line in changelog.splitlines()
              if line.startswith("- v1.751 (2026-11-30): spec and tests (12.5, row DOC59a). ")]
    assert "`$ echo $?`" in line and "stdout followed by its stderr" in line


# DESIGN 3, v1.13: the README's claims about the package match the repo.

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "model_routing"
SIZE = re.compile(r"about ([0-9][0-9,]*) lines")
LAYOUT = re.compile(r"^## Layout\n\s*```[\w-]*\n(.*?)^```", re.S | re.M)


def package_lines(package):
    """Total line count of package/*.py as wc -l counts it: newline characters."""
    return sum(p.read_bytes().count(b"\n") for p in package.glob("*.py"))


def package_entries(block):
    """(name, description) for each line indented two spaces under model_routing/."""
    entries, inside = [], False
    for line in block.split("\n"):
        if line == "model_routing/":
            inside = True
        elif inside and re.match(r"  \S", line):
            name, _, rest = line[2:].partition(" ")
            entries.append((name, rest.strip()))
        elif inside and line.startswith("   "):
            continue
        elif inside:
            break
    return entries


def parser_subcommands():
    from model_routing.cli import _build_parser

    for action in _build_parser()._actions:
        if isinstance(action, argparse._SubParsersAction):
            return list(action.choices)
    raise AssertionError("cli.py defines no subcommands")


def claim_problems(text, line_count, modules, data_files, commands):
    """Every way the README's claims about the package disagree with the repo."""
    problems = []
    sizes = SIZE.findall(text)
    if len(sizes) != 1:
        problems.append(f"expected one 'about N lines' claim, found {len(sizes)}")
    else:
        stated = int(sizes[0].replace(",", ""))
        if abs(stated - line_count) > 0.10 * line_count:
            problems.append(f"README says about {stated} lines, model_routing/*.py has {line_count}")
    blocks = LAYOUT.findall(text)
    if len(blocks) != 1:
        problems.append(f"expected one Layout block, found {len(blocks)}")
        return problems
    entries = package_entries(blocks[0])
    named = [name for name, _ in entries if name.endswith(".py")]
    problems += [f"module {n} missing from the Layout block" for n in sorted(set(modules) - set(named))]
    problems += [f"Layout block names {n}, not a model_routing/*.py file"
                 for n in sorted(set(named) - set(modules))]
    problems += [f"Layout block names {n} more than once"
                 for n in sorted({n for n in named if named.count(n) > 1})]
    data_entries = [rest for name, rest in entries if name == "data/"]
    if len(data_entries) != 1:
        problems.append(f"expected one data/ entry in the Layout block, found {len(data_entries)}")
    else:
        listed = [n.strip() for n in data_entries[0].split(",") if n.strip()]
        problems += [f"data file {n} missing from the data/ entry"
                     for n in sorted(set(data_files) - set(listed))]
        problems += [f"data/ entry names {n}, not a file in model_routing/data/"
                     for n in sorted(set(listed) - set(data_files))]
        problems += [f"data/ entry names {n} more than once"
                     for n in sorted({n for n in listed if listed.count(n) > 1})]
    described = dict(entries)
    head, sep, tail = described.get("cli.py", "").partition("model-routing ")
    if not sep:
        problems.append("the cli.py entry does not list the subcommands after 'model-routing'")
        return problems
    shown = [word.strip() for word in tail.split("|")]
    problems += [f"subcommand {c} missing from the cli.py entry" for c in commands if c not in shown]
    problems += [f"cli.py entry names {c}, not a subcommand" for c in shown if c not in commands]
    problems += [f"cli.py entry names {c} more than once"
                 for c in sorted({c for c in shown if shown.count(c) > 1})]
    return problems


def test_readme_claims_about_the_package_match_the_repo():
    if not README.exists() or not PACKAGE.is_dir():
        pytest.skip("README.md and model_routing/ are not next to the tests")
    modules = sorted(p.name for p in PACKAGE.glob("*.py"))
    data_files = sorted(p.name for p in (PACKAGE / "data").iterdir()
                        if p.is_file() and not p.name.startswith("."))
    assert {"__init__.py", "cli.py", "delegation.py"} <= set(modules)
    assert {"models.json", "example_tasks.json"} <= set(data_files)
    problems = claim_problems(README.read_text(encoding="utf-8"), package_lines(PACKAGE),
                              modules, data_files, parser_subcommands())
    assert problems == []


def test_parser_subcommands_are_the_shipped_fourteen():
    # v1.603 (row GATE1c) adds promote, v1.612 (row CANARY1k) pairs, v1.634 (row M1c) drift,
    # v1.661 (row JUDGE1ba) consensus-labels, v1.676 (row DEL1c) select-pair, v1.721 (row CHAIN1e)
    # select-workflow, v1.730 (row PRICE1c) prices
    assert parser_subcommands() == ["select", "calibrate", "report", "demo", "evaluate", "delegate",
                                    "plan", "promote", "pairs", "drift", "consensus-labels", "select-pair",
                                    "select-workflow", "prices"]


def test_package_lines_counts_newlines_as_wc_does(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("z = 3\nlast line, no newline", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not counted\n" * 50, encoding="utf-8")
    assert package_lines(tmp_path) == 3


SAMPLE = """# pkg

- standard library only, about 2,000 lines you can read in an afternoon

## Layout

```
model_routing/
  __init__.py   public names
  cli.py        model-routing select | demo
  data/         models.json, tasks.json
tests/          the suite
```
"""
SAMPLE_ARGS = (2000, ["__init__.py", "cli.py"], ["models.json", "tasks.json"], ["select", "demo"])


def test_claim_problems_passes_a_matching_readme():
    assert claim_problems(SAMPLE, *SAMPLE_ARGS) == []


@pytest.mark.parametrize("stated, ok", [
    ("1,800", True), ("1,799", False), ("2,200", True), ("2,201", False), ("1,000", False),
])
def test_claim_problems_allows_ten_percent_on_the_line_count(stated, ok):
    text = SAMPLE.replace("about 2,000 lines", f"about {stated} lines")
    problems = claim_problems(text, *SAMPLE_ARGS)
    assert problems == ([] if ok else [f"README says about {int(stated.replace(',', ''))} lines, "
                                       "model_routing/*.py has 2000"])


def test_claim_problems_needs_exactly_one_line_count_claim():
    twice = SAMPLE.replace("## Layout", "Still about 2,000 lines.\n\n## Layout")
    assert claim_problems(twice, *SAMPLE_ARGS) == ["expected one 'about N lines' claim, found 2"]
    none = SAMPLE.replace("about 2,000 lines", "short")
    assert claim_problems(none, *SAMPLE_ARGS) == ["expected one 'about N lines' claim, found 0"]


def test_claim_problems_catches_missing_stale_and_repeated_modules():
    line_count, modules, data_files, commands = SAMPLE_ARGS
    assert claim_problems(SAMPLE, line_count, modules + ["router.py"], data_files, commands) == [
        "module router.py missing from the Layout block"]
    stale = SAMPLE.replace("  cli.py", "  old.py        gone\n  cli.py")
    assert claim_problems(stale, *SAMPLE_ARGS) == [
        "Layout block names old.py, not a model_routing/*.py file"]
    twice = SAMPLE.replace("  cli.py", "  __init__.py   again\n  cli.py")
    assert claim_problems(twice, *SAMPLE_ARGS) == ["Layout block names __init__.py more than once"]


def test_claim_problems_reads_only_the_model_routing_entries():
    elsewhere = SAMPLE.replace("tests/          the suite", "tests/          the suite\n  router.py     not here")
    line_count, modules, data_files, commands = SAMPLE_ARGS
    assert claim_problems(elsewhere, line_count, modules + ["router.py"], data_files, commands) == [
        "module router.py missing from the Layout block"]
    continued = SAMPLE.replace("  cli.py", "                more about __init__\n  cli.py")
    assert claim_problems(continued, *SAMPLE_ARGS) == []


def test_claim_problems_catches_missing_and_stale_data_files():
    line_count, modules, data_files, commands = SAMPLE_ARGS
    assert claim_problems(SAMPLE, line_count, modules, data_files + ["priors.json"], commands) == [
        "data file priors.json missing from the data/ entry"]
    assert claim_problems(SAMPLE, line_count, modules, ["models.json"], commands) == [
        "data/ entry names tasks.json, not a file in model_routing/data/"]


def test_claim_problems_reads_data_names_without_a_dot():
    line_count, modules, data_files, commands = SAMPLE_ARGS
    stale = SAMPLE.replace("models.json, tasks.json", "models.json, tasks.json, LICENSE")
    assert claim_problems(stale, *SAMPLE_ARGS) == [
        "data/ entry names LICENSE, not a file in model_routing/data/"]
    assert claim_problems(stale, line_count, modules, data_files + ["LICENSE"], commands) == []


def test_claim_problems_catches_a_repeated_data_name_and_extra_data_entries():
    twice = SAMPLE.replace("models.json, tasks.json", "models.json, tasks.json, models.json")
    assert claim_problems(twice, *SAMPLE_ARGS) == ["data/ entry names models.json more than once"]
    extra = SAMPLE.replace("  data/ ", "  data/         old.json\n  data/ ")
    assert claim_problems(extra, *SAMPLE_ARGS) == [
        "expected one data/ entry in the Layout block, found 2"]
    gone = SAMPLE.replace("  data/         models.json, tasks.json\n", "")
    assert claim_problems(gone, *SAMPLE_ARGS) == [
        "expected one data/ entry in the Layout block, found 0"]


def test_claim_problems_allows_a_fence_tag_and_blank_lines_before_the_layout_block():
    tagged = SAMPLE.replace("## Layout\n\n```\n", "## Layout\n\n```text\n")
    assert claim_problems(tagged, *SAMPLE_ARGS) == []
    spaced = SAMPLE.replace("## Layout\n\n```\n", "## Layout\n\n\n```\n")
    assert claim_problems(spaced, *SAMPLE_ARGS) == []


def test_claim_problems_catches_missing_stale_and_repeated_subcommands():
    line_count, modules, data_files, commands = SAMPLE_ARGS
    assert claim_problems(SAMPLE, line_count, modules, data_files, commands + ["delegate"]) == [
        "subcommand delegate missing from the cli.py entry"]
    assert claim_problems(SAMPLE, line_count, modules, data_files, ["select"]) == [
        "cli.py entry names demo, not a subcommand"]
    twice = SAMPLE.replace("select | demo", "select | demo | select")
    assert claim_problems(twice, *SAMPLE_ARGS) == ["cli.py entry names select more than once"]
    bare = SAMPLE.replace("model-routing select | demo", "the command line")
    assert claim_problems(bare, *SAMPLE_ARGS) == [
        "the cli.py entry does not list the subcommands after 'model-routing'"]


def test_claim_problems_needs_one_layout_block():
    assert claim_problems(SAMPLE.replace("## Layout", "## Files"), *SAMPLE_ARGS) == [
        "expected one Layout block, found 0"]


# DESIGN 3, v1.116: the Layout block names the package's other files, today py.typed.

def other_file_problems(text, files):
    """Every way the Layout block's entries that are neither a .py file nor data/ differ from
    the other files at the top of model_routing/."""
    blocks = LAYOUT.findall(text)
    if len(blocks) != 1:
        return [f"expected one Layout block, found {len(blocks)}"]
    named = [name for name, _ in package_entries(blocks[0])
             if not name.endswith(".py") and name != "data/"]
    problems = [f"file {n} missing from the Layout block" for n in sorted(set(files) - set(named))]
    problems += [f"Layout block names {n}, not a file in model_routing/"
                 for n in sorted(set(named) - set(files))]
    problems += [f"Layout block names {n} more than once"
                 for n in sorted({n for n in named if named.count(n) > 1})]
    return problems


def test_readme_layout_names_the_other_package_files():
    if not README.exists() or not PACKAGE.is_dir():
        pytest.skip("README.md and model_routing/ are not next to the tests")
    files = sorted(p.name for p in PACKAGE.iterdir()
                   if p.is_file() and p.suffix != ".py" and not p.name.startswith("."))
    assert files == ["py.typed"]
    assert other_file_problems(README.read_text(encoding="utf-8"), files) == []


def test_other_file_problems_catches_a_missing_stale_or_repeated_file():
    marker = SAMPLE.replace("  data/ ", "  py.typed      marker\n  data/ ")
    assert other_file_problems(marker, ["py.typed"]) == []
    assert other_file_problems(SAMPLE, ["py.typed"]) == ["file py.typed missing from the Layout block"]
    assert other_file_problems(marker, []) == [
        "Layout block names py.typed, not a file in model_routing/"]
    twice = marker.replace("  data/ ", "  py.typed      again\n  data/ ")
    assert other_file_problems(twice, ["py.typed"]) == ["Layout block names py.typed more than once"]
    assert other_file_problems(SAMPLE.replace("## Layout", "## Files"), []) == [
        "expected one Layout block, found 0"]


# DESIGN 3, v1.494 (row DOC45): the Layout block's evidence/ entry names every committed RESULTS.md.

RESULTS_LINE = re.compile(r" {16}\(([^():]+): ([^()\s]+)\)")


def results_lines(block):
    """The lines indented under the block's evidence/ entry, in order."""
    lines, inside = [], False
    for line in block.split("\n"):
        if line.startswith("evidence/ "):
            inside = True
        elif inside and line.startswith(" "):
            lines.append(line)
        elif inside:
            break
    return lines


def results_problems(text, paths):
    """Every way the evidence/ entry's lines differ from one `(<label>: <path>)` line per path."""
    blocks = LAYOUT.findall(text)
    if len(blocks) != 1:
        return [f"expected one Layout block, found {len(blocks)}"]
    entries = [line for line in blocks[0].split("\n") if line.startswith("evidence/ ")]
    if len(entries) != 1:
        return [f"expected one evidence/ entry in the Layout block, found {len(entries)}"]
    named, problems = [], []
    for line in results_lines(blocks[0]):
        match = RESULTS_LINE.fullmatch(line)
        if match is None:
            problems.append(f"evidence/ entry line {line.strip()!r} is not (<label>: <path>)")
        else:
            named.append(match.group(2))
    problems += [f"{p} missing from the evidence/ entry" for p in sorted(set(paths) - set(named))]
    problems += [f"evidence/ entry names {p}, not a RESULTS.md of the checkout"
                 for p in sorted(set(named) - set(paths))]
    problems += [f"evidence/ entry names {p} more than once"
                 for p in sorted({p for p in named if named.count(p) > 1})]
    return problems


def test_readme_layout_names_every_committed_results_md():
    if not README.exists() or not (ROOT / "evidence").is_dir():
        pytest.skip("README.md and evidence/ are not next to the tests")
    paths = sorted(p.relative_to(ROOT).as_posix() for p in ROOT.glob("evidence/*/RESULTS.md"))
    assert {"evidence/longtail-swe/RESULTS.md", "evidence/registry-pair-delegation/RESULTS.md",
            "evidence/longtail-swe-delegation/RESULTS.md"} <= set(paths)  # the last from v1.499 (row E27b)
    assert results_problems(README.read_text(encoding="utf-8"), paths) == []


RESULTS_SAMPLE = SAMPLE.replace("tests/          the suite\n", (
    "evidence/       committed results\n"
    "                (A: evidence/a/RESULTS.md)\n"
    "                (delegation on B: evidence/b/RESULTS.md)\n"
    "tests/          the suite\n"))
RESULTS_PATHS = ["evidence/a/RESULTS.md", "evidence/b/RESULTS.md"]


def test_results_problems_passes_a_matching_block_and_reads_only_the_evidence_entry():
    assert results_problems(RESULTS_SAMPLE, RESULTS_PATHS) == []
    assert claim_problems(RESULTS_SAMPLE, *SAMPLE_ARGS) == []
    after = RESULTS_SAMPLE.replace("tests/          the suite\n",
                                   "tests/          the suite\n                (C: evidence/c/RESULTS.md)\n")
    assert results_problems(after, RESULTS_PATHS) == []


def test_results_problems_catches_a_missing_stale_repeated_or_malformed_line():
    gone = RESULTS_SAMPLE.replace("                (A: evidence/a/RESULTS.md)\n", "")
    assert results_problems(gone, RESULTS_PATHS) == ["evidence/a/RESULTS.md missing from the evidence/ entry"]
    stale = RESULTS_SAMPLE.replace("(A: evidence/a/RESULTS.md)\n",
                                   "(A: evidence/a/RESULTS.md)\n                (C: evidence/c/RESULTS.md)\n")
    assert results_problems(stale, RESULTS_PATHS) == [
        "evidence/ entry names evidence/c/RESULTS.md, not a RESULTS.md of the checkout"]
    twice = RESULTS_SAMPLE.replace("(A: evidence/a/RESULTS.md)\n",
                                   "(A: evidence/a/RESULTS.md)\n                (A again: evidence/a/RESULTS.md)\n")
    assert results_problems(twice, RESULTS_PATHS) == ["evidence/ entry names evidence/a/RESULTS.md more than once"]
    bare = RESULTS_SAMPLE.replace("(A: evidence/a/RESULTS.md)", "evidence/a/RESULTS.md")
    assert results_problems(bare, RESULTS_PATHS) == [
        "evidence/ entry line 'evidence/a/RESULTS.md' is not (<label>: <path>)",
        "evidence/a/RESULTS.md missing from the evidence/ entry"]
    colon = RESULTS_SAMPLE.replace("(A: evidence", "(A: B: evidence")
    assert results_problems(colon, RESULTS_PATHS)[0].startswith("evidence/ entry line '(A: B: ")
    shallow = RESULTS_SAMPLE.replace("                (A: ", "               (A: ")
    assert results_problems(shallow, RESULTS_PATHS)[0].startswith("evidence/ entry line '(A: ")
    assert results_problems(RESULTS_SAMPLE.replace("## Layout", "## Files"), RESULTS_PATHS) == [
        "expected one Layout block, found 0"]
    assert results_problems(SAMPLE, RESULTS_PATHS) == ["expected one evidence/ entry in the Layout block, found 0"]
