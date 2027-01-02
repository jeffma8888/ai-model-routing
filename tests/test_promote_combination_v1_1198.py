"""DESIGN 10 v1.1198 (row PROMCOMB1, 10 v1.1197's Not in this version item; 10 v1.745, 4.8 v1.1196, 4.1 v1.1193):
``promote --workflow`` refuses a ``--current`` or ``--challenger`` step route with white space at either end on one
``error:`` line, exit 2, naming the option, the step and the route, once both options pass v1.745's form check and
before any file is read, where to v1.1197 the route was read as given and refused as ``generator_unknown`` or on a
missing run line. The demo's run lines, items, stats file and a workflows file whose ``demo_verify`` checks
``demo_extract`` are built as tests/test_promote_exclude_v1_1197.py builds them. Committed ahead of the code (v1.1198
red commit).
"""
import inspect
import json

import pytest

from test_promote_exclude_v1_1197 import BOTH_MID, CEDAR, MID, NANO, NANO_MID, base, demo, refused, run  # noqa: F401
from test_readme import package_lines

import model_routing
from model_routing import cli
from test_promote_exclude_v1_1197 import CHANGELOG, DESIGN, END, NO_DASH, README, ROOT

LEAD = "- v1.1198 `promote --workflow`'s `--current` and `--challenger` step routes with white space at either end "
MARK = "restated at v1.1198, row PROMCOMB1"
ADDED_V1_1198 = 5  # the lines v1.1198's code adds to model_routing/*.py, all in cli.py
PADS = [NANO + " ", " " + NANO, " " + NANO + " ", NANO + "\t", "\t" + NANO, NANO + "\n", "\u00a0" + NANO,
        NANO + "\u3000", " ", "\t"]  # review iter-1202 nit 2: white space alone
PAD_IDS = ["trailing", "leading", "both", "trailing-tab", "leading-tab", "trailing-newline", "leading-nbsp",
           "trailing-ideographic", "space-alone", "tab-alone"]


def padded(option, step, route):
    return 2, "", f"error: {option} route {route!r} of step {step!r} has white space at either end\n"


def form(option, text):
    return 2, "", f"error: {option} must be STEP=ROUTE pairs joined by commas, got {text!r}\n"


# --- each padded route refused, naming the option, the step and the route ----------------------------------------

@pytest.mark.parametrize("route", PADS, ids=PAD_IDS)
def test_a_padded_challenger_route_is_refused_on_one_line(demo, capsys, route):
    assert run(capsys, base(demo, challenger=f"demo_extract={route},demo_verify={MID}")) == \
        padded("--challenger", "demo_extract", route)


@pytest.mark.parametrize("route", PADS, ids=PAD_IDS)
def test_a_padded_current_route_is_refused_on_one_line(demo, capsys, route):
    current = f"demo_extract={route.replace(NANO, MID)},demo_verify={MID}"
    assert run(capsys, base(demo, current=current)) == padded("--current", "demo_extract", route.replace(NANO, MID))


def test_a_padded_last_route_is_refused_in_either_option(demo, capsys):
    assert run(capsys, base(demo, challenger=f"demo_extract={NANO},demo_verify={MID}\u00a0")) == \
        padded("--challenger", "demo_verify", MID + "\u00a0")
    assert run(capsys, base(demo, current=f"demo_extract={MID},demo_verify= {MID}")) == \
        padded("--current", "demo_verify", " " + MID)


def test_current_is_named_before_challenger_and_the_first_padded_pair_in_order(demo, capsys):
    both = base(demo, current=f"demo_extract={MID} ,demo_verify={MID}", challenger=f"demo_extract={NANO} ,demo_verify={MID}")
    assert run(capsys, both) == padded("--current", "demo_extract", MID + " ")  # at v1.1197 generator_unknown, exit 3
    two = base(demo, challenger=f"demo_extract={NANO} ,demo_verify={MID} ")
    assert run(capsys, two) == padded("--challenger", "demo_extract", NANO + " ")
    last = base(demo, current=f"demo_extract={MID},demo_verify={MID}\t", challenger=f"demo_extract= {NANO},demo_verify={MID}")
    assert run(capsys, last) == padded("--current", "demo_verify", MID + "\t")


def test_a_route_with_an_equals_sign_is_split_at_the_first_as_at_v1_745(demo, capsys):
    assert run(capsys, base(demo, challenger=f"demo_extract={NANO}=x ,demo_verify={MID}")) == \
        padded("--challenger", "demo_extract", NANO + "=x ")


# --- the order of checks -----------------------------------------------------------------------------------------

def test_v1_745_s_form_line_is_kept_beside_a_padded_route(demo, capsys):
    text = f"demo_extract={NANO} ,demo_verify"
    assert run(capsys, base(demo, challenger=text)) == form("--challenger", text)
    assert run(capsys, base(demo, current=f"demo_extract={MID} ,demo_verify={MID}", challenger=text)) == \
        form("--challenger", text)  # both options' form checks come first
    bad = f"demo_extract,demo_verify={MID} "
    assert run(capsys, base(demo, current=bad, challenger=f"demo_extract={NANO} ,demo_verify={MID}")) == \
        form("--current", bad)
    assert run(capsys, base(demo, challenger=f"demo_extract={NANO} ,")) == form("--challenger", f"demo_extract={NANO} ,")
    padded_argv = base(demo, challenger=f"demo_extract={NANO} ,demo_verify={MID}")  # review iter-1202 nit 3
    assert run(capsys, padded_argv + ["--slice", "s"]) == (2, "", "error: --workflow pairs whole runs, so it takes no --slice\n")
    at = padded_argv.index("--results")
    assert run(capsys, padded_argv[:at] + padded_argv[at + 2:]) == (
        2, "", "error: --workflow needs --workflows FILE, --results RESULTS and --current STEP=ROUTE,...\n")


def test_a_padded_route_is_named_before_any_file_and_before_the_exclude_check(demo, capsys):
    challenger = f"demo_extract={NANO} ,demo_verify={MID}"
    line = padded("--challenger", "demo_extract", NANO + " ")
    argv = base(demo, challenger=challenger)
    for flag in ("--workflows", "--results", "--tasks", "--registry"):
        at = argv.index(flag) + 1
        assert run(capsys, argv[:at] + [str(demo / "missing.json")] + argv[at + 1:]) == line, flag
    assert run(capsys, argv + ["--policy", str(demo / "missing.json")]) == line
    assert run(capsys, argv + ["--exclude", NANO + " "]) == line  # at v1.1197 the ID's line, exit 2
    assert run(capsys, argv + ["--exclude", ""]) == line
    assert run(capsys, argv + ["--exclude", NANO]) == line
    wrong = argv[:argv.index("--workflow") + 1] + ["nope"] + argv[argv.index("--workflow") + 2:]
    assert run(capsys, wrong) == line  # before the workflow is looked up


# --- what the rule takes -----------------------------------------------------------------------------------------

def test_routes_of_the_form_keep_the_bytes_of_v1_1197(demo, capsys):
    code, out, err = run(capsys, base(demo))
    assert (code, err) == (0, "") and len(out.encode("utf-8")) == 709 and "decision:             promote\n" in out
    assert run(capsys, base(demo) + ["--exclude", NANO]) == (
        3, "", "error: challenger demo_extract=demo/birch-nano, demo_verify=demo/atlas-mid is not admitted on "
               "workflow demo_review: excluded_model\n")


def test_a_route_with_white_space_inside_is_still_taken(demo, capsys):
    assert run(capsys, base(demo, challenger=f"demo_extract=demo/ birch-nano,demo_verify={MID}")) == (
        3, "", "error: challenger demo_extract=demo/ birch-nano, demo_verify=demo/atlas-mid is not admitted on "
               "workflow demo_review: generator_unknown\n")


def test_not_in_this_version_a_padded_step_ends_on_v1_745_s_combination_line(demo, capsys):
    assert run(capsys, base(demo, challenger=f"demo_extract ={NANO},demo_verify={MID}")) == (
        2, "", "error: challenger must name each step of workflow 'demo_review' once, in its order ['demo_extract', "
               "'demo_verify'], got (('demo_extract ', 'demo/birch-nano'), ('demo_verify', 'demo/atlas-mid'))\n")
    assert run(capsys, base(demo, challenger=f"demo_extract ={NANO} ,demo_verify={MID}")) == \
        padded("--challenger", "demo_extract ", NANO + " ")  # review iter-1202 nit 1: the route's line first


def test_a_refused_run_writes_no_file(demo, capsys):
    before = sorted((p.name, p.stat().st_size) for p in demo.iterdir())
    assert run(capsys, base(demo, challenger=f"demo_extract={NANO} ,demo_verify={MID}")) == \
        padded("--challenger", "demo_extract", NANO + " ")
    assert sorted((p.name, p.stat().st_size) for p in demo.iterdir()) == before


# --- the code, the docstring and the package line ----------------------------------------------------------------

def test_the_check_follows_both_form_checks_and_comes_before_any_file():
    source = inspect.getsource(cli._promote_workflow)
    check = source.index('    for option, pairs in (("--current", current), ("--challenger", challenger)):')
    assert source.index('    challenger = _combination_text("--challenger", args.challenger)') < check \
        < source.index("    tasks = load_tasks(args.tasks)")
    assert "            if route != route.strip():" in source
    assert "strip" not in inspect.getsource(cli._combination_text)  # v1.745's reader is unchanged


def test_the_docstring_names_the_rule():
    doc = " ".join(cli._promote_workflow.__doc__.split())
    assert ("From v1.1198 a ``--current`` or ``--challenger`` route with white space at either end is refused, naming "
            "the option, the step and the route, once both options are read and before any file is.") in doc


def test_the_package_keeps_its_names_and_readme_s_package_line_stays():
    assert len(model_routing.__all__) == 93
    from test_rate_limiter_model_v1_1199 import ADDED_V1_1199  # v1.1199 (row RL2): 5 lines, all budget.py
    from test_stats_model_keys_v1_1200 import ADDED_V1_1200  # v1.1200 (row STATSKEY1): 12 lines, all stats.py
    from test_session_route_v1_1201 import ADDED_V1_1201  # v1.1201 (row SESS4): 5 lines, all router.py
    from test_price_ceiling_v1_1202 import ADDED_V1_1202  # v1.1202 (row REG4): 16 lines, all registry.py
    from test_calibrate_row_keys_v1_1203 import ADDED_V1_1203  # v1.1203 (row CAL2): 8 lines, all stats.py
    from test_consensus_judges_v1_1204 import ADDED_V1_1204  # v1.1204 (row CL1): 8 lines, all stats.py
    assert package_lines(ROOT / "model_routing") - ADDED_V1_1199 - ADDED_V1_1200 - ADDED_V1_1201 - ADDED_V1_1202 - ADDED_V1_1203 - ADDED_V1_1204 == 15_589 + ADDED_V1_1198 == 15_594  # from v1.1199 (row RL2), v1.1200 (row STATSKEY1), v1.1201 (row SESS4), v1.1202 (row REG4), v1.1203 (row CAL2) and v1.1204 (row CL1), the count less their lines (row L44)
    assert (ROOT / "model_routing" / "cli.py").read_bytes().count(b"\n") == 2635 + ADDED_V1_1198
    assert "about 16,000 lines" in README.read_text(encoding="utf-8").split("\n")[4]


# --- the spec ----------------------------------------------------------------------------------------------------

def _no_dash(text):
    return text.isascii() and not any(d in text for d in NO_DASH)


def _lines():
    return DESIGN.read_text(encoding="utf-8").split("\n")


def _block():
    lines = _lines()
    at = [i for i, x in enumerate(lines) if x.startswith(LEAD)]
    assert len(at) == 1
    at = at[0]
    end = next(i for i in range(at + 1, len(lines)) if not lines[i].startswith("  - "))
    return lines, at, end


def test_the_block_ends_10_after_v1_1197s():
    lines, at, end = _block()
    assert lines[at - 1].startswith("  - Tests (tests/test_promote_exclude_v1_1197.py): ")
    assert lines[end] == "" and lines[end + 1] == "## 11. Demo (`demo.py`)"
    head = max(i for i in range(at) if lines[i].startswith("## "))
    assert lines[head].startswith("## 10. CLI (`model-routing`, ")
    assert [x.split(":", 1)[0] for x in lines[at + 1:end]] == [
        "  - Rule", "  - Taken", "  - Messages", "  - Order of checks", "  - Not in this version",
        "  - No major version", "  - Unchanged", "  - Restated in place", "  - Code",
        "  - Tests (tests/test_promote_combination_v1_1198.py)"]
    for x in lines[at:end]:
        assert _no_dash(x) and len(x.encode("utf-8")) <= 6000 and "``" not in x


def test_the_block_states_the_probe_and_the_words_the_code_gives(demo, capsys):
    lines, at, end = _block()
    text = "\n".join(lines[at:end])
    shown = "`error: --challenger route 'demo/birch-nano ' of step 'demo_extract' has white space at either end`"
    current = "`error: --current route 'demo/atlas-mid ' of step 'demo_extract' has white space at either end`"
    for words in ("to v1.1197 `_combination_text` (model_routing/cli.py) read each `STEP=ROUTE` pair's route as given",
                  "(repo venv, 3.10.20)", "gave the decision `promote`, exit 0, in 709 stdout bytes",
                  "`--challenger \"demo_extract=demo/birch-nano ,demo_verify=demo/atlas-mid\"` was refused with "
                  "`generator_unknown`, exit 3", "has no run line of workflow 'demo_review'`", shown, current,
                  "a route that does not equal its own `str.strip()` exits 2 naming the option, the step and the route",
                  "`demo/ birch-nano`", "so the check runs after M and A and before any file is read",
                  "still gets the `--challenger` form line", "whose line named the ID at v1.1197, names the route",
                  "`--challenger \"demo_extract =demo/birch-nano,demo_verify=demo/atlas-mid\"` exited 2",
                  "every refusal a padded route reached after v1.745's form check now gets this line",
                  "the probe shows four such changes", "with both options padded, the `--challenger` route's "
                  "`generator_unknown`, exit 3, becomes the `--current` route's line, exit 2",
                  "keeps its 93 names", "; no row.", "of step 'demo_extract ' has white space at either end`"):
        assert words in text, words
    assert run(capsys, base(demo, challenger=f"demo_extract={NANO} ,demo_verify={MID}")) == (2, "", shown[1:-1] + "\n")
    assert run(capsys, base(demo, current=f"demo_extract={MID} ,demo_verify={MID}")) == (2, "", current[1:-1] + "\n")


def test_the_restated_clauses_are_marked():
    lines = _lines()
    [n745] = [x for x in lines if x.startswith("  - Combinations: under `--workflow`, `--current` and `--challenger` ")]
    assert n745.endswith("after M and A and before any file is read (from 10 v1.1198 a route with white space at "
                         "either end exits 2 too, once both options pass this check, naming the option, the step and "
                         "the route; " + MARK + ").")
    [n97] = [x for x in lines if x.startswith("  - Not in this version: a `--current` or `--challenger` step route ")]
    assert n97.endswith("neither is refused in the form's own words, row PROMCOMB1 (to v1.1197; from 10 v1.1198 each "
                        "is refused before any file is read, exit 2, naming the option, the step and the route; "
                        + MARK + ").")
    [n97t] = [x for x in lines if x.startswith("  - Tests (tests/test_promote_exclude_v1_1197.py): ")]
    assert ("and the Not in this version cases pinned (to v1.1197; from 10 v1.1198 the two tests of a padded route "
            "pin its line, each renamed; " + MARK + ");") in n97t  # review iter-1202 should-fix 2
    assert DESIGN.read_text(encoding="utf-8").count(MARK) == 4  # the three clauses and the block's Restated item


LINE = ("- v1.1198 (2027-01-02): spec, code and tests (10, row PROMCOMB1). `promote --workflow` refuses a `--current` "
        "or `--challenger` step route with white space at either end on one `error:` line, exit 2, naming the option, "
        "the step and the route, after v1.745's form check and before any file is read, where it was read as given "
        "and refused as `generator_unknown` or a missing run line.")
CLAUSE = ("v1.1198, spec, code and tests: `promote --workflow` refuses a `--current` or `--challenger` step route "
          "with white space at either end, naming the option, the step and the route, before any file is read, where "
          "it read the route as given and refused it as an unknown generator or a missing run line (row PROMCOMB1)")


def test_the_changelog_holds_v1_1198_and_its_clause_has_left_the_status_line():
    # named test_the_changelog_ends_with_v1_1198_and_the_status_line_leads_with_it until v1.1199 (row RL2),
    # whose line follows it and whose clause leads,
    # test_the_changelog_holds_v1_1198_and_its_clause_comes_second_in_the_status_line until v1.1202 (row REG4),
    # whose clause made v1.1198's the line's last, and
    # test_the_changelog_holds_v1_1198_and_its_clause_ends_the_status_line until v1.1203 (row CAL2),
    # whose clause pushed v1.1198's off
    line = CHANGELOG.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert line[-7] == LINE
    assert line[-8].startswith("- v1.1197 (2027-01-01): ")
    assert line[-6].startswith("- v1.1199 (2027-01-02): ")  # from v1.1199 (row RL2)
    assert line[-5].startswith("- v1.1200 (2027-01-02): ")  # from v1.1200 (row STATSKEY1)
    assert line[-4].startswith("- v1.1201 (2027-01-02): ")  # from v1.1201 (row SESS4)
    assert line[-3].startswith("- v1.1202 (2027-01-02): ")  # from v1.1202 (row REG4)
    assert line[-2].startswith("- v1.1203 (2027-01-02): ")  # from v1.1203 (row CAL2)
    assert line[-1].startswith("- v1.1204 (2027-01-02): ")  # from v1.1204 (row CL1)
    assert sum(x.startswith("- v1.1198 ") for x in line) == 1
    assert _no_dash(LINE) and len(LINE.encode("utf-8")) <= 600 and " bytes" not in LINE
    status = _lines()[2]
    assert status.startswith("Status: v1.1204, 2027-01-02 (v1.1204, ")  # the newest version leads (each version moves this pin)
    assert "(row RL2); v1.1198, " not in status and CLAUSE not in status  # from v1.1203 (row CAL2), whose clause pushed v1.1198's off
    assert status.endswith("(row STATSKEY1)" + END) and "(row REG2)" not in status and "; v1.1193, " not in status  # from v1.1204 (row CL1)
    assert "; v1.1194, " not in status and "(row EXCL2)" not in status  # from v1.1199 (row RL2)
    assert "; v1.1195, " not in status and "(row RL1)" not in status  # from v1.1200 (row STATSKEY1)
    assert "; v1.1196, " not in status and "(row WFSTEP1)" not in status  # from v1.1201 (row SESS4)
    assert "; v1.1197, " not in status and "(row PROMEX1)" not in status  # from v1.1202 (row REG4)
    assert "; v1.1198, " not in status and "(row PROMCOMB1)" not in status  # from v1.1203 (row CAL2)
    assert "; v1.1199, " not in status and "(row RL2)" not in status  # from v1.1204 (row CL1)
    assert status.count("; v1.") == 4 and _no_dash(status) and len(status.encode("utf-8")) <= 6000
